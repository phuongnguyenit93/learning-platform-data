# Thứ tự chờ theo thời điểm và diện ưu tiên

> **Trọng tâm:** xác định đúng người được xét trước trong hàng chờ của một lớp học phần bằng diện ưu tiên, thời điểm tiếp nhận và khóa phá hòa. **Nguyên tắc cốt lõi:** chỉ xếp các ứng viên đủ điều kiện cho chỗ đang xét theo đúng phiên bản chính sách; thứ hạng không thay thế việc giữ chỗ và kiểm tra lại điều kiện khi xác nhận đăng ký.

## Mục tiêu học tập

- Phân biệt điều kiện vào hàng, căn cứ ưu tiên và điều kiện nhận chỗ của một lớp học phần.
- Tính thứ tự từ bộ khóa diện ưu tiên, thời điểm tiếp nhận và số tiếp nhận duy nhất.
- Đối chiếu căn cứ ưu tiên với cơ sở đào tạo, khóa, chương trình và chính sách có hiệu lực.
- Xử lý thay đổi diện, mất điều kiện, hết hạn lời mời và tranh chấp chỗ cuối mà không đảo ngược quyết định hợp lệ.
- Lập kết quả xét chỗ đầu-cuối, liên kết yêu cầu chờ với lời mời và đúng lần đăng ký.
- Kiểm chứng dấu vết giải trình mà không tiết lộ hồ sơ ưu tiên của sinh viên khác.

## 1. Mục tiêu và giới hạn của bài học

Danh sách chờ giúp phân bổ chỗ trong **một lớp học phần** khi nhu cầu vượt số chỗ được phép nhận. Câu hỏi nghiệp vụ không chỉ là “ai vào trước?” mà là:

> Tại thời điểm một chỗ có thể được cấp, trong những yêu cầu còn hiệu lực và đủ điều kiện, ai được quyền nhận chỗ đó trước theo đúng chính sách đang áp dụng?

Sau bài này, người học cần mô tả được khóa sắp thứ tự, xác định thời điểm được ghi nhận, xử lý người thuộc nhiều diện ưu tiên và giải thích vì sao một sinh viên được hoặc chưa được gọi. Thứ tự phải có thể tính lại từ dữ liệu và giải trình khi có khiếu nại.

Các mã cơ sở đào tạo, chương trình và chính sách bên dưới đều là **dữ liệu giả định phục vụ học tập**. Không xem quy tắc ưu tiên, thời hạn hay cách xử lý ngoại lệ trong ví dụ là quy định chung của các trường. Khi áp dụng thật, phải xác định cơ sở đào tạo, đối tượng, học kỳ, phiên bản chính sách và thẩm quyền ban hành.

## 2. Đặt danh sách chờ đúng vào mô hình đào tạo

### 2.1. Những đối tượng không được dùng thay nhau

| Đối tượng | Ý nghĩa trong nghiệp vụ | Ví dụ minh họa |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình | CS240, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần, có lịch và sức chứa | CS240-L01 của HK1-2026 |
| Kỳ học | Khoảng tổ chức đào tạo và áp dụng các mốc đăng ký | HK1-2026 |
| Chương trình áp dụng cho khóa | Căn cứ xác định học phần bắt buộc, điều kiện tiên quyết, công nhận tương đương | CT-CNTT-K2024-v2 |
| Yêu cầu vào danh sách chờ | Nguyện vọng chờ một lớp, chưa phải kết quả đăng ký thành công | WL-041 chờ CS240-L01 |
| Lần đăng ký học phần | Hồ sơ một lần sinh viên đăng ký học, có trạng thái và lịch sử riêng | REG-206 sau khi nhận chỗ thành công |
| Lần thi | Một lần dự đánh giá của một lần học theo quy định | EXAM-206-01; không phải mục xếp hàng |

Một học phần có thể có nhiều lớp trong cùng kỳ. Chờ CS240-L01 không đương nhiên có quyền nhận chỗ của CS240-L02. Nếu trường tổ chức hàng chờ chung cho nhiều lớp, chính sách phải định nghĩa thêm phạm vi chỗ, thứ tự nguyện vọng và điều kiện phù hợp lịch.

Học lại có thể phát sinh một lần đăng ký mới của cùng học phần ở kỳ khác. Thi lại có thể thuộc một lần đăng ký đã tồn tại. Không suy ra quyền ưu tiên vào lớp từ số lần thi nếu chính sách không quy định điều đó.

### 2.2. Ba phép kiểm tra khác nhau

1. **Được vào hàng chờ:** yêu cầu có đúng kỳ, đúng lớp, đúng thời gian mở chờ và đúng đối tượng không?
2. **Được xếp vào diện ưu tiên:** bằng chứng có đáp ứng tiêu chí của phiên bản chính sách không?
3. **Được nhận chỗ lúc này:** tiên quyết, lịch, giới hạn tín chỉ và các ràng buộc đăng ký có còn thỏa mãn không?

Sinh viên có thể đứng đầu hàng nhưng chưa được nhận một chỗ cụ thể vì không thuộc nhóm được dùng chỗ đó. Ngược lại, đủ điều kiện học không có nghĩa là được xếp vào diện ưu tiên cao nhất.

## 3. Khung chính sách dùng xuyên suốt ví dụ

Cơ sở giả định **EDU-MH** ban hành chính sách **WL-2026.2**, áp dụng cho đợt chờ của kỳ **HK1-2026**, từ 08:00 ngày 10/08/2026 đến trước 17:00 ngày 20/08/2026, múi giờ **UTC+07:00**.

Phạm vi ví dụ là hàng chờ lớp **CS240-L01**, sức chứa phê duyệt 40 người. Các chỗ trong ví dụ chính là chỗ chung, không dành riêng cho một khóa. Mọi thời điểm trong bài đều theo múi giờ trên.

### 3.1. Điều kiện và các diện ưu tiên

| Nội dung | Quy tắc giả định của WL-2026.2 |
|---|---|
| Điều kiện vào hàng | Sinh viên đang được phép đăng ký, đúng đối tượng lớp; đáp ứng tiên quyết và không trùng lịch đã đăng ký tại thời điểm vào hàng |
| P0 | Có xác nhận hợp lệ của đơn vị đào tạo rằng CS240 là học phần còn thiếu theo chương trình áp dụng và cần học trong kỳ này để hoàn tất lộ trình tốt nghiệp đã được duyệt |
| P1 | CS240 là học phần bắt buộc được bố trí trong kỳ này theo chương trình áp dụng cho khóa của sinh viên; không thuộc P0 |
| P2 | Các trường hợp đủ điều kiện khác được phép học lớp này |
| Trường hợp thuộc nhiều diện | Chọn diện có thứ tự cao nhất đang có hiệu lực; không cộng điểm giữa các diện |
| Thứ tự giữa các diện | P0 trước P1, P1 trước P2 |
| Thứ tự trong cùng diện | Thời điểm tiếp nhận yêu cầu hợp lệ, sau đó số tiếp nhận để phá hòa |
| Chứng minh diện ưu tiên | Chỉ dùng bằng chứng đã được xác nhận và còn hiệu lực tại thời điểm xét; hồ sơ đang chờ duyệt chưa tạo ra quyền ưu tiên |
| Giữ chỗ | Một lời mời giữ một chỗ trong 30 phút, nhưng không quá thời điểm đóng đợt chờ |
| Xác nhận | Sinh viên phải xác nhận trước hạn; thông báo được gửi chưa có nghĩa là đăng ký thành công |

Với sinh viên khóa 2024 trong ví dụ, dùng **CT-CNTT-K2024-v2**. Chương trình này coi CS240 là học phần bắt buộc trong HK1-2026; điều kiện tiên quyết là đã đạt CS120 hoặc đã có quyết định công nhận tương đương còn hiệu lực. Sinh viên khóa khác phải được đối chiếu với chương trình riêng của họ, không lấy chương trình khóa 2024 làm mặc định.

### 3.2. Những lựa chọn bổ sung phải công khai

Trong chính sách giả định này:

- Một sinh viên chỉ có một yêu cầu chờ còn hiệu lực cho một lớp trong một kỳ.
- Hủy yêu cầu rồi nộp lại tạo yêu cầu mới, lấy thời điểm mới. Yêu cầu cũ không bị xóa khỏi lịch sử.
- Gửi lại cùng một yêu cầu do bấm hai lần hoặc thử lại sau mất kết nối không tạo thêm lượt và không đổi thời điểm.
- Khi diện ưu tiên được xác nhận thay đổi, yêu cầu giữ thời điểm vào hàng gốc nhưng được chuyển sang diện mới kể từ thời điểm quyết định có hiệu lực. Không sửa lại những lần cấp chỗ đã hoàn tất trước đó.
- Nếu không còn đủ điều kiện lúc gọi chỗ, yêu cầu chuyển sang trạng thái tạm chưa đủ điều kiện, không chặn những người đủ điều kiện phía sau. Khi điều kiện được khôi phục, yêu cầu trở lại hàng với thời điểm gốc.
- Lời mời đã phát hành hợp lệ không bị người mới vào diện ưu tiên cao hơn lấy lại. Người mới chỉ được xét cho các chỗ chưa có người giữ.
- Hết hạn một lời mời thì yêu cầu đó kết thúc. Muốn chờ lại phải tạo yêu cầu mới nếu đợt chờ còn mở.
- Khi đăng ký thành công một lớp CS240, các yêu cầu chờ CS240 ở lớp khác trong cùng kỳ được kết thúc theo chính sách chống đăng ký trùng.

Đây là các quyết định riêng của EDU-MH. Một trường khác có thể dùng thời điểm hoàn tất hồ sơ ưu tiên thay cho thời điểm vào hàng gốc, hoặc không giữ thứ tự sau khi mất điều kiện. Hai cách không được trộn ngầm trong một đợt xét.

## 4. Thời điểm nào được dùng để xếp hàng?

### 4.1. Không lấy thời gian trên máy sinh viên

Thời điểm tiếp nhận dùng cho xếp hàng phải do hệ thống có thẩm quyền ghi khi chấp nhận **yêu cầu hợp lệ**. Không dùng:

- Thời gian sinh viên bấm nút trên trình duyệt.
- Thời gian email hoặc tin nhắn đến thiết bị.
- Thời gian cán bộ mở hồ sơ ra xem.
- Thời gian tác vụ nền cuối cùng chạy xong.
- Thời gian trong tệp sinh viên tự tải lên.

Nếu thông tin chưa đủ để yêu cầu được tiếp nhận, việc lưu bản nháp không tạo thứ tự chờ. Nếu mất kết nối sau khi yêu cầu đã được tiếp nhận, lần thử lại phải trả về cùng mã yêu cầu và cùng thời điểm gốc.

Cần tách ít nhất ba thời điểm:

| Trường dữ liệu | Trả lời câu hỏi |
|---|---|
| received_at | Yêu cầu hợp lệ được tiếp nhận khi nào? |
| priority_effective_from | Diện ưu tiên hiện tại bắt đầu có hiệu lực khi nào? |
| evaluated_at | Lần xét thứ tự hoặc cấp chỗ này dùng ảnh chụp dữ liệu tại thời điểm nào? |

Không ghi đè received_at bằng thời gian duyệt ưu tiên, trừ khi chính sách đã chọn rõ cách xếp theo thời điểm duyệt đó.

### 4.2. Phá hòa phải cho ra đúng một thứ tự

Hai yêu cầu có thể cùng thời điểm lưu, kể cả khi hiển thị đến mili giây. Bởi vậy “sắp theo thời gian tăng dần” chưa đủ thành đặc tả hoàn chỉnh.

Ví dụ hai yêu cầu cùng ghi 08:01:00.000:

| Yêu cầu | Diện | received_at | receipt_sequence |
|---|---|---|---:|
| WL-041 | P1 | 10/08/2026 08:01:00.000 | 1041 |
| WL-042 | P1 | 10/08/2026 08:01:00.000 | 1042 |

WL-041 đứng trước WL-042. Số tiếp nhận phải được cấp duy nhất trong phạm vi hàng chờ và phản ánh thứ tự hệ thống chấp nhận yêu cầu. Không tự dùng mã sinh viên, tên theo bảng chữ cái hay số ngẫu nhiên để phá hòa khi chính sách không nói vậy.

Nếu hệ thống dùng nhiều điểm tiếp nhận, cần thống nhất nguồn thời gian và cơ chế cấp thứ tự. Đồng hồ lệch giữa các máy chủ không được làm sinh viên nộp sau có dấu thời gian sớm hơn. Đây là yêu cầu về tính nhất quán nghiệp vụ, không chỉ là cách hiển thị ngày giờ.

### 4.3. Nêu rõ ranh giới thời gian

“Đóng lúc 17:00” có thể gây tranh luận nếu không rõ có nhận đúng 17:00:00 hay không. Trong ví dụ, đợt chờ là khoảng **[08:00 ngày 10/08, 17:00 ngày 20/08)**: nhận tại đầu khoảng, không nhận tại cuối khoảng.

Tương tự, lời mời có hạn 09:30 thì hệ thống chỉ chấp nhận trước 09:30:00. Thời điểm xác nhận do hệ thống ghi nhận, không phải thời điểm người dùng bắt đầu mở trang. Nếu cần gia hạn vì sự cố, phải có quyết định và lịch sử riêng, không sửa âm thầm dấu thời gian gốc.

## 5. Xác định diện ưu tiên từ dữ liệu học vụ

### 5.1. Không lấy nhãn tự khai làm kết quả xét

Để xác định một sinh viên có thuộc P0 hoặc P1, cần truy nguyên:

- Sinh viên thuộc khóa nào, chương trình và phiên bản nào đang áp dụng.
- CS240 là bắt buộc hay tự chọn trong chương trình đó.
- Lộ trình kỳ này có được đơn vị đào tạo xác nhận không.
- Hồ sơ kết quả học tập đã chốt đến thời điểm nào.
- Quyết định công nhận tín chỉ hoặc thay thế học phần có hiệu lực chưa.
- Có quyết định điều chỉnh chương trình cá nhân nào liên quan không.
- Ai có thẩm quyền xác nhận diện ưu tiên và hiệu lực đến lúc nào.

Một sinh viên tự khai “sắp tốt nghiệp” chưa đủ để được P0. Cũng không thể suy ra mọi sinh viên năm cuối đều có quyền ưu tiên như nhau.

### 5.2. Học lại, phúc khảo và công nhận tín chỉ

| Tình huống | Phân tích cần thực hiện |
|---|---|
| Đăng ký học lại CS240 | Kiểm tra lần đăng ký cũ, kết quả đã chốt và quy tắc học lại. Học lại không tự động tạo P0 |
| Có đơn phúc khảo CS120 | Đơn đang xử lý chưa phải kết quả đạt tiên quyết. Dùng kết quả chính thức đang có hiệu lực theo chính sách |
| Phúc khảo đã làm thay đổi kết quả CS120 | Tính lại điều kiện từ thời điểm kết quả mới có hiệu lực; lưu nguồn quyết định và lần đánh giá lại |
| Được công nhận CS120 tương đương | Chỉ coi là đạt tiên quyết khi quyết định đáp ứng phạm vi, chương trình và hiệu lực theo quy định |
| Được công nhận luôn CS240 | Kiểm tra còn cần học CS240 không, có được đăng ký cải thiện không; có thể mất căn cứ P0 hoặc không còn được chờ |
| Chuyển chương trình | Không dùng chương trình mới cho mọi sự kiện quá khứ. Xác định chương trình có hiệu lực cho lần xét hiện tại và lưu lịch sử thay đổi |

Không “sửa điểm” trong hàng chờ. Danh sách chờ dùng kết quả và quyết định học vụ đã được nguồn có thẩm quyền xác nhận.

### 5.3. Một sinh viên thuộc nhiều diện

Giả sử Lan thỏa cả P0 và P1. Với WL-2026.2, kết quả là P0, kèm bằng chứng của cả hai diện nếu cần kiểm toán; không tạo hai dòng chờ và không nhân đôi cơ hội.

Cần phân biệt hai loại chính sách:

- **Ưu tiên theo thứ bậc:** chọn nhóm cao nhất, rồi xếp thời gian trong nhóm.
- **Ưu tiên theo điểm:** tính điểm từ những tiêu chí có trọng số và quy tắc hòa điểm.

Bài này dùng loại thứ nhất. Nếu sau này đổi sang tính điểm, đó là thay đổi chính sách cần phiên bản và phương án chuyển tiếp, không chỉ thêm một cột điểm vào màn hình.

## 6. Khóa sắp thứ tự và điều kiện trước khi sắp

### 6.1. Thứ tự được xác định trong một phạm vi

Với một chỗ chung của CS240-L01, tại thời điểm xét T:

1. Chọn các yêu cầu cùng lớp, cùng kỳ, thuộc đợt chờ đang áp dụng.
2. Chỉ lấy yêu cầu còn chờ, chưa hủy, chưa kết thúc, chưa có lời mời giữ chỗ đang hoạt động.
3. Xác nhận dữ liệu điều kiện đăng ký và diện ưu tiên có hiệu lực tại T.
4. Loại khỏi tập ứng viên của lần xét những yêu cầu hiện không đủ điều kiện.
5. Sắp tập ứng viên theo khóa đã công bố.

Khóa sắp tăng dần của ví dụ:

```text
(priority_rank_at_T, received_at, receipt_sequence)

P0 -> 0
P1 -> 1
P2 -> 2
```

Các tiêu chí được so sánh **lần lượt**, không cộng chung. Do đó người P0 nộp sau vẫn đứng trước người P1 nộp trước. Chỉ khi cùng diện mới so thời điểm.

Không đặt điều kiện kiểu “không trùng lịch” vào cuối khóa xếp hạng để rồi vẫn mời người không đủ điều kiện. Điều kiện nhận chỗ và thứ tự trong các ứng viên là hai bước riêng.

### 6.2. Chỗ dành riêng không phải diện ưu tiên

Giả sử một chính sách khác giữ hai chỗ cho khóa 2024. Khi xét một chỗ còn được bảo lưu cho khóa đó:

- Xác định ai được dùng chỗ này trước.
- Chỉ sắp thứ tự các ứng viên thuộc phạm vi đó.
- Áp dụng thời điểm chuyển chỗ dành riêng thành chỗ chung nếu chính sách có quy định.

Không cho một sinh viên P0 của khóa khác chiếm chỗ dành riêng chỉ vì P0 cao hơn. Cũng không suy ra rằng người được dùng chỗ dành riêng luôn đứng đầu mọi hàng chờ.

Nếu một sinh viên đủ điều kiện cho nhiều quỹ chỗ, cần quy tắc chọn quỹ để không dùng hết chỗ chung trong khi còn chỗ dành riêng có thể cấp cho họ. Quy tắc này phải được định nghĩa trong chính sách phân bổ; không suy ra từ phép sắp P0/P1/P2. Ví dụ WL-2026.2 của bài không có quỹ chỗ riêng nên tránh được sự nhập nhằng đó.

### 6.3. Thứ hạng hiển thị không phải cam kết nhận chỗ

“Đang đứng thứ 2” cần được hiểu là thứ 2 trong tập nào và tại thời điểm nào. Thứ hạng có thể thay đổi khi:

- Có người mới thuộc diện cao hơn được tiếp nhận.
- Có quyết định đổi diện ưu tiên.
- Có người hủy yêu cầu hoặc hết hạn lời mời.
- Điều kiện tiên quyết, lịch hoặc tình trạng đăng ký của một người thay đổi.
- Có thay đổi quỹ chỗ hợp lệ theo chính sách.

Nên hiển thị thời điểm cập nhật, phạm vi thứ hạng và ghi rõ rằng đây chưa phải kết quả đăng ký. Không công khai danh tính hay lý do ưu tiên của những người khác để giải thích số thứ tự.

## 7. Sản phẩm mẫu: từ xếp hàng đến đăng ký thành công

Tại **09:00 ngày 10/08/2026**, có một chỗ chung trống ở CS240-L01. Năm yêu cầu dưới đây đều còn hiệu lực, đủ điều kiện đăng ký và chưa giữ chỗ. Diện đã được xác nhận trước lúc xét.

| Yêu cầu | Sinh viên giả định | Diện | received_at cùng ngày | Số tiếp nhận |
|---|---|---|---|---:|
| WL-101 | An | P2 | 08:00:05.000 | 1101 |
| WL-102 | Bình | P1 | 08:01:00.000 | 1102 |
| WL-103 | Chi | P0 | 08:05:00.000 | 1104 |
| WL-104 | Dũng | P1 | 08:01:00.000 | 1103 |
| WL-105 | Hà | P0 | 08:06:00.000 | 1105 |

Kết quả:

| Thứ tự xét | Yêu cầu | Lý do |
|---:|---|---|
| 1 | WL-103 | P0; vào trước WL-105 trong cùng diện |
| 2 | WL-105 | P0; ưu tiên hơn toàn bộ P1 và P2 |
| 3 | WL-102 | P1; cùng thời điểm WL-104 nhưng số tiếp nhận nhỏ hơn |
| 4 | WL-104 | P1 |
| 5 | WL-101 | P2 dù đã nộp sớm nhất |

Một chỗ trống tạo lời mời cho Chi, không tạo đồng thời năm lời mời cho năm người tranh xác nhận.

### 7.1. Có người ưu tiên cao hơn sau khi đã mời

Lúc 09:00:01, Chi đã có lời mời giữ chỗ đến 09:30. Lúc 09:02, một yêu cầu P0 khác được tiếp nhận. Yêu cầu mới chỉ được xếp trong hàng đang chờ, không thu hồi chỗ Chi đang giữ hợp lệ.

Nếu người mới có thời điểm gốc sớm hơn do vừa được xác nhận chuyển từ P2 lên P0, họ có thể đứng trước Hà trong hàng còn chờ theo WL-2026.2. Tuy nhiên, điều đó vẫn không đảo lại lời mời đã phát hành cho Chi.

### 7.2. Điều kiện của người đứng đầu thay đổi

Trong một lần xét khác, Chi đang chờ nhưng vừa đăng ký thành công lớp học phần khác trùng lịch CS240-L01. Khi có chỗ mới:

1. Lần xét ghi nhận Chi hiện không đủ điều kiện do trùng lịch.
2. Yêu cầu của Chi chuyển tạm chưa đủ điều kiện theo chính sách giả định.
3. Hà trở thành ứng viên đầu tiên đủ điều kiện và được mời.
4. Nếu Chi giải quyết trùng lịch và được đánh giá lại, Chi trở lại hàng với thời điểm gốc; không thu hồi chỗ Hà đã nhận hợp lệ.

Việc bỏ qua phải có mã lý do và có thể tra cứu. Không chỉ giảm thứ hạng của Chi mà không giải thích điều kiện nào đã thay đổi.

### 7.3. Kết quả đầu-cuối và tiêu chí đối chiếu

Hoàn tất chuỗi ở mục 7.1, **không cộng dồn với nhánh độc lập 7.2**. Tại 09:00 ngày 10/08/2026, lớp có 39 đăng ký chiếm chỗ, không có giữ chỗ; cả năm ứng viên trong bảng đủ điều kiện. Lời mời OF-103 cho WL-103 được ghi thành công lúc 09:00, hạn 09:30. Chi xác nhận lúc 09:12; tại lúc đó vẫn đạt CS120 theo CT-CNTT-K2024-v2, không trùng lịch, không vượt tín chỉ và chưa đăng ký CS240 ở lớp khác. Ngoài yêu cầu P0 mới vào lúc 09:02 đã nêu ở mục 7.1, không có thay đổi nào khác.

**Sổ kết quả nghiệp vụ hoàn chỉnh** dùng EDU-MH, HK1-2026, CS240-L01 và WL-2026.2 cho mọi dòng:

| Mốc | Quyết định và liên kết cần ghi | Đăng ký / giữ chỗ / khả dụng sau quyết định |
|---|---|---|
| 09:00 | Xét theo khóa đã công bố, chọn WL-103; tạo OF-103, hạn 09:30, lưu diện P0 và căn cứ tại lúc xét | 39 / 1 / 0 |
| 09:02 | Tiếp nhận P0 mới, chỉ cập nhật hàng còn chờ; OF-103 vẫn có hiệu lực, không phát thêm lời mời | 39 / 1 / 0 |
| 09:12 | Chấp nhận xác nhận đúng người, trước hạn, điều kiện còn đạt; chuyển chỗ giữ thành đăng ký REG-103 liên kết WL-103 và OF-103 | 40 / 0 / 0 |
| Sau 09:12 | WL-103 kết thúc bằng kết quả đã đăng ký; kết thúc yêu cầu chờ CS240 ở lớp khác của Chi nếu có; các sinh viên khác tiếp tục chờ | 40 / 0 / 0 |

Ba tiêu chí nghiệm thu cho chuỗi này:

1. **Cho trước** năm ứng viên và một chỗ khả dụng như bảng, **khi** xét lúc 09:00, **thì** chỉ WL-103 được giữ chỗ, dù WL-101 nộp sớm nhất.
2. **Cho trước** OF-103 còn hạn và một P0 mới được tiếp nhận, **khi** cập nhật hàng, **thì** không thu hồi OF-103 và không cấp chỗ đang giữ cho người mới.
3. **Cho trước** OF-103 hợp lệ và Chi còn đủ điều kiện, **khi** xác nhận lúc 09:12, **thì** tạo đúng một REG-103, giải phóng trạng thái giữ chỗ tương ứng và không vượt sức chứa 40.

**Vì sao chọn thiết kế này?** (1) Bộ khóa có số tiếp nhận giúp giải thích cả trường hợp cùng thời điểm, không phụ thuộc thứ tự hiển thị. (2) Tách hàng đang chờ khỏi chỗ đã giữ bảo vệ lời mời hợp lệ trước biến động ưu tiên. (3) Liên kết yêu cầu – lời mời – lần đăng ký và chuyển số chỗ nhất quán giúp ngăn đăng ký kép, đồng thời tái dựng được quyết định quá khứ.

**Nhánh ngoại lệ độc lập:** nếu xác nhận của Chi chỉ được tiếp nhận đúng 09:30:00, không tạo REG-103; OF-103 hết hạn, WL-103 kết thúc và chỗ được giải phóng, thành 39 / 0 / 1 trước lần xét tiếp theo. Phải đánh giá lại hàng hiện tại, gồm cả P0 mới nếu còn hợp lệ; không lấy nguyên thứ tự 09:00 để tự động mời Hà. Nhánh này thay thế kết quả xác nhận 09:12, không diễn ra sau đăng ký thành công.

## 8. Từ thứ tự chờ đến cấp chỗ: tránh cuộc đua cho suất cuối

### 8.1. Phải giữ chỗ trước khi gửi lời mời

Ví dụ lớp có sức chứa 40, đã đăng ký 39 người và chưa có chỗ đang giữ:

```text
Chỗ khả dụng = sức chứa phê duyệt
              - số đăng ký đang chiếm chỗ
              - số chỗ đang giữ bằng lời mời còn hiệu lực

40 - 39 - 0 = 1
```

Khi tạo một lời mời, trạng thái trở thành 39 đăng ký và 1 chỗ đang giữ; chỗ khả dụng bằng 0. Sau khi xác nhận thành công, có 40 đăng ký và 0 chỗ đang giữ. Một chỗ không được tính vừa là đang giữ vừa là đăng ký chính thức.

Nếu hai tiến trình cùng nhìn thấy một chỗ cuối, hệ thống phải chỉ cho phép một quyết định giữ chỗ có hiệu lực. Sắp danh sách đúng nhưng không kiểm soát cấp chỗ đồng thời vẫn dẫn đến vượt sĩ số hoặc tranh chỗ bằng tốc độ bấm nút.

### 8.2. Một chu kỳ xét chỗ

```mermaid
flowchart TD
    A["Có sự kiện mở chỗ chung"] --> B["Chốt lớp, kỳ, chính sách và thời điểm xét"]
    B --> C["Lấy yêu cầu còn hiệu lực và kiểm tra lại điều kiện"]
    C --> D{"Còn ứng viên hợp lệ?"}
    D -->|Không| E["Chưa cấp chỗ; ghi lý do và chờ sự kiện mới"]
    D -->|Có| F["Xếp diện, thời điểm, số tiếp nhận; chọn người đầu"]
    F --> G{"Chỗ còn khả dụng và yêu cầu chưa xử lý?"}
    G -->|Không| B
    G -->|Có| H["Ghi nhất quán giữ chỗ, lời mời và hạn xác nhận"]
    H --> I["Lưu dấu vết xét; gửi thông báo"]
    I --> M["Chờ phản hồi hoặc đến hạn xác nhận"]
    M --> J{"Xác nhận trước hạn và còn đủ điều kiện?"}
    J -->|Có| K["Chuyển chỗ giữ thành một lần đăng ký"]
    J -->|Không| L["Kết thúc lời mời và giải phóng chỗ theo lý do"]
    L --> B
```

Nếu bước kiểm tra chỗ phát hiện chỗ đã được cấp bởi một quyết định khác, phải xét lại với dữ liệu mới; không phát lời mời dựa vào danh sách cũ. Nhánh không xác nhận bao gồm hết hạn, từ chối hoặc không còn đủ điều kiện; trạng thái yêu cầu sau đó phải theo đúng từng lý do ở mục 9, không mặc định mọi trường hợp đều được trở lại hàng.

Khi sinh viên xác nhận, tiếp tục kiểm tra lời mời đúng người, còn hạn, còn giữ chỗ và điều kiện đăng ký vẫn hợp lệ. Việc sinh viên đổi lịch trong khoảng giữ chỗ có thể khiến xác nhận không thành công. Theo chính sách ví dụ, khi phát hiện điều kiện không còn thỏa mãn, lời mời được kết thúc, chỗ được giải phóng và yêu cầu chuyển tạm chưa đủ điều kiện.

### 8.3. Tách lỗi thông báo khỏi kết quả học vụ

Gửi email thất bại không đồng nghĩa quyết định giữ chỗ chưa tồn tại. Gửi thông báo lại cũng không được tạo thêm một lời mời khác.

Chính sách phải xác định khi nào hạn xác nhận bắt đầu, kênh nào là kênh chính thức và xử lý sự cố diện rộng ra sao. Trong ví dụ, hạn bắt đầu tại thời điểm lời mời được ghi thành công và hiển thị trong cổng đào tạo; email chỉ là thông báo hỗ trợ. Nếu cổng đào tạo gặp sự cố đã được xác nhận, gia hạn phải theo quyết định có thẩm quyền, không tự kéo dài cho riêng người gọi điện sớm nhất.

## 9. Các trạng thái cần để giải thích thứ tự

| Trạng thái nghiệp vụ | Có trong tập chờ để xét chỗ mới không? | Ghi chú |
|---|---|---|
| Đang chờ, đủ điều kiện | Có | Xếp theo khóa hiện hành |
| Tạm chưa đủ điều kiện | Không | Có lý do và điều kiện được đánh giá lại |
| Đang được giữ chỗ | Không | Đã có một lời mời còn hiệu lực |
| Đã đăng ký thành công | Không | Có tham chiếu đến lần đăng ký được tạo |
| Đã tự hủy hoặc từ chối lời mời | Không | Lưu người thực hiện và thời điểm |
| Lời mời đã hết hạn | Không | Kết thúc yêu cầu theo WL-2026.2 |
| Kết thúc do đợt chờ đóng | Không | Không tiếp tục gọi dù trước đó đứng đầu |
| Kết thúc vì đã học lớp thay thế | Không | Liên kết với kết quả đăng ký liên quan |

Tên trạng thái có thể khác giữa các hệ thống, nhưng phải phân biệt được đang chờ, đang giữ chỗ và đã đăng ký. “Bị bỏ qua” chỉ là kết quả một lần xét, không đủ thay thế mô hình trạng thái.

Tại 17:00 ngày 20/08/2026, các yêu cầu còn chờ kết thúc. Lời mời được phát trước đó cũng không được giữ chỗ sau thời điểm này vì chính sách đã giới hạn hạn cuối. Chỗ trống sau khi đợt đóng phải xử lý bằng quy trình khác được trường cho phép, không kéo dài hàng chờ ngầm.

## 10. Dữ liệu và dấu vết tối thiểu

### 10.1. Dữ liệu của yêu cầu chờ

| Nhóm | Dữ liệu gợi ý | Mục đích |
|---|---|---|
| Định danh | request_id, student_id, institution_id | Phân biệt yêu cầu và cơ sở đào tạo |
| Phạm vi học tập | course_id, section_id, term_id | Không trộn học phần, lớp và kỳ |
| Chương trình | cohort_id, curriculum_version_id | Kiểm chứng học phần bắt buộc và tiên quyết |
| Tiếp nhận | received_at, receipt_sequence, khóa chống tạo trùng | Giữ thứ tự và tránh nhân đôi khi thử lại |
| Chính sách | policy_id, policy_version, phạm vi hiệu lực | Tái hiện quy tắc đã dùng |
| Ưu tiên | diện, nguồn bằng chứng, người xác nhận, khoảng hiệu lực | Giải thích P0/P1/P2 |
| Điều kiện | kết quả, thời điểm kiểm tra, mã lý do, tham chiếu nguồn | Phát hiện mất tiên quyết hoặc trùng lịch |
| Trạng thái | trạng thái hiện tại và lịch sử chuyển | Xác định còn được xét không |
| Cấp chỗ | offer_id, thời hạn, trạng thái giữ chỗ | Tránh cấp một chỗ cho nhiều người |
| Kết quả | registration_id nếu thành công | Liên kết sang đúng lần đăng ký |

Không cần sao chép toàn bộ hồ sơ học tập hay hồ sơ cá nhân vào hàng chờ. Lưu tham chiếu và dữ kiện cần thiết, có kiểm soát truy cập. Người học chỉ xem thông tin của mình; cán bộ xử lý được xem trong phạm vi trách nhiệm.

### 10.2. Dữ liệu của một lần xét

Nên tái hiện được:

- Sự kiện nào làm phát sinh xét chỗ: hủy đăng ký, tăng sức chứa đã duyệt, hết hạn giữ chỗ.
- Lớp, kỳ, loại chỗ và lượng chỗ khả dụng tại lúc ra quyết định.
- Phiên bản chính sách và phiên bản chương trình đã dùng.
- Diện, thời điểm, số tiếp nhận và trạng thái điều kiện của ứng viên được chọn.
- Vì sao những người có thứ tự cao hơn nhưng không được chọn không thuộc tập ứng viên hợp lệ.
- Mã lời mời, thời điểm giữ chỗ, hạn xác nhận và kết quả sau đó.
- Ngoại lệ nào đã được ai phê duyệt.

Không nhất thiết lưu toàn bộ danh sách dưới dạng một bản sao lớn ở mỗi lần xét, nhưng phải có dữ liệu lịch sử đủ để tái dựng lý do quyết định. Chỉ lưu “xếp hạng 1” sẽ không đủ khi diện ưu tiên hoặc kết quả học tập thay đổi sau đó.

## 11. Thay đổi chính sách và điều chỉnh thủ công

### 11.1. Chính sách mới không tự áp dụng hồi tố

Giả sử EDU-MH ban hành WL-2026.3 giữa đợt, bổ sung ưu tiên cho một nhóm học lại. Cần quyết định rõ:

1. Chính sách mới chỉ áp dụng cho đợt chờ sau hay cả yêu cầu đang chờ?
2. Nếu áp dụng cho hàng hiện tại, mốc hiệu lực nào và cách chuyển diện ra sao?
3. Có giữ thời điểm gốc và các lời mời đang có hiệu lực không?
4. Sinh viên được thông báo thay đổi bằng cách nào?
5. Khiếu nại các quyết định trước mốc chuyển tiếp được xét theo phiên bản nào?

Không sửa các bản ghi cũ để tất cả trông như đã dùng WL-2026.3 từ đầu. Phải phân biệt **thời điểm quy định có hiệu lực** và **thời điểm hệ thống ghi nhận thay đổi**.

Trong ví dụ xuyên suốt bài, giả định không có thay đổi phiên bản trong đợt; toàn bộ quyết định dùng WL-2026.2.

### 11.2. Không dùng thao tác kéo thả để vượt quy tắc

Nếu cán bộ cần xử lý ngoại lệ, nên ghi một quyết định nghiệp vụ có lý do, căn cứ, người duyệt, phạm vi và hiệu lực. Không đổi received_at thành ngày cũ hoặc sửa số tiếp nhận để đưa ai đó lên đầu.

Tăng sức chứa lớp cũng phải có phê duyệt phù hợp, không phải cách hợp thức hóa việc lỡ nhận quá người. Sau khi tăng hợp lệ, chỗ mới được cấp theo hàng chờ hiện hành, trừ khi quyết định chỉ rõ một cơ chế khác được phép.

## 12. Các tình huống kiểm chứng yêu cầu

Những tình huống sau đều sử dụng WL-2026.2. Mỗi dòng là một ca độc lập, trừ khi ghi rõ cùng chuỗi.

| Tình huống | Kết quả cần quan sát |
|---|---|
| P2 vào 08:00, P1 vào 08:10 | P1 đứng trước P2 dù vào sau |
| Hai P1 cùng thời điểm | Số tiếp nhận nhỏ hơn đứng trước |
| Một người đủ cả P0 và P1 | Có một yêu cầu, lấy P0; không tạo hai vị trí |
| Hồ sơ xin P0 chưa được duyệt | Chưa được dùng P0; dùng diện đã xác nhận hợp lệ khác |
| Cùng yêu cầu bị gửi lại do mất mạng | Trả lại cùng mã, cùng thời điểm; không thêm dòng chờ |
| Hủy rồi tạo yêu cầu mới | Có mã và thời điểm mới; không lấy lại thứ tự cũ |
| Đứng đầu nhưng vừa bị trùng lịch | Không được giữ chỗ; có lý do và chuyển trạng thái theo chính sách |
| Người đầu đang giữ chỗ; có P0 mới đến | Không thu hồi lời mời hợp lệ; chỉ xếp hàng còn chờ |
| Hai tác vụ cùng xử lý một chỗ cuối | Chỉ một giữ chỗ có hiệu lực; không vượt sức chứa |
| Gửi email lời mời bị lỗi và thử lại | Không nhân đôi lời mời hoặc khởi động lại hạn giữ chỗ |
| Xác nhận đúng bằng thời điểm hết hạn | Không được chấp nhận theo quy tắc trước hạn của ví dụ |
| Đã đăng ký CS240-L02 rồi được gọi L01 | Không tự tạo đăng ký CS240 thứ hai; đánh giá quy tắc chống trùng |
| Kết quả tiên quyết thay đổi sau phúc khảo | Đánh giá lại từ dữ liệu chính thức có hiệu lực, có dấu vết |
| Quyết định công nhận CS240 có hiệu lực | Kiểm tra lại nhu cầu học và căn cứ ưu tiên, không giữ P0 máy móc |

Khi chuyển thành tiêu chí nghiệm thu, cần bổ sung dữ liệu đầu vào cụ thể: mã lớp, kỳ, chương trình, thời điểm, trạng thái chỗ và chính sách. Một câu như “hệ thống xếp đúng người ưu tiên” không đủ để xác định kết quả mong đợi.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ai nộp sớm nhất luôn được mời trước | Dùng hàng FIFO toàn cục, bỏ qua thứ bậc ưu tiên; P2 có thể chiếm lượt P0 | So lần lượt diện rồi thời điểm rồi số tiếp nhận. Trong bảng mục 7: WL-101 sớm nhất nhưng WL-103 được xét trước |
| Hồ sơ tự khai sắp tốt nghiệp lập tức được P0 | Đồng nhất nguyện vọng với bằng chứng đã duyệt; gây ưu tiên sai và khó giải trình | Dùng diện đã xác nhận còn hiệu lực; hồ sơ chưa duyệt vẫn dùng diện hợp lệ khác, lưu riêng mốc P0 có hiệu lực |
| Hai người cùng thời gian đổi chỗ mỗi lần tải trang | Thiếu khóa phá hòa duy nhất; thứ tự phụ thuộc lần đọc dữ liệu | Cấp receipt_sequence duy nhất trong hàng và dùng sau received_at; 1041 đứng trước 1042 khi cùng diện, cùng thời điểm |
| Đứng đầu nhưng trùng lịch vẫn được gửi lời mời | Chỉ tính thứ hạng, không kiểm tra điều kiện tại lúc xét; giữ chỗ vô ích và chặn người đủ điều kiện | Kiểm tra lại lịch, tiên quyết và giới hạn đăng ký trước giữ chỗ; chuyển tạm chưa đủ điều kiện với mã lý do, xét người kế tiếp |
| Chỉ trừ số đã đăng ký khi tính chỗ trống | Không tính lời mời còn hiệu lực; hai lần xét có thể cùng cấp suất cuối | Tính cả chỗ đang giữ và xác nhận khả dụng tại lúc quyết định; 39 đăng ký + 1 giữ chỗ nghĩa là không còn chỗ ở lớp 40 |
| Đổi received_at thành ngày cũ để đưa người vừa được duyệt lên đầu | Sửa lịch sử thay vì áp dụng chuyển diện; không tái hiện được quyết định trước đó | Giữ thời điểm gốc, ghi mốc hiệu lực diện mới và mốc ghi nhận; chỉ xếp lại hàng còn chờ, không thu hồi lời mời hợp lệ |
| Gửi email lại tạo lời mời mới hoặc gia hạn thêm 30 phút | Nhầm thông báo với quyết định học vụ; có nhiều chỗ giữ hoặc hạn tùy tiện | Gửi lại thông báo của cùng offer_id, giữ hạn gốc; sự cố cần gia hạn phải có quyết định có thẩm quyền và dấu vết |

## Bài thực hành

Các bài 1–4 là **bốn ca độc lập**, tăng dần từ tính thứ tự đến kiểm chứng cạnh tranh và tổng hợp điều kiện học vụ. Không cộng dồn chỗ, yêu cầu hoặc kết quả giữa các bài.

### Bài 1 (A): tính thứ tự và cấp chỗ

Dùng nguyên chính sách WL-2026.2 và CT-CNTT-K2024-v2. Tại 10:00 ngày 11/08/2026, CS240-L01 có sức chứa 40, đang có 38 đăng ký chiếm chỗ, không có chỗ đang giữ. Các yêu cầu đều thuộc lớp này, kỳ này; diện ưu tiên đã xác nhận.

| Yêu cầu | Diện | received_at ngày 11/08 | Số tiếp nhận | Điều kiện tại 10:00 |
|---|---|---|---:|---|
| WL-A | P1 | 08:00:00.000 | 2001 | Đủ |
| WL-B | P0 | 08:05:00.000 | 2003 | Vừa đăng ký lớp khác gây trùng lịch |
| WL-C | P1 | 08:00:00.000 | 2002 | Đủ |
| WL-D | P2 | 07:59:00.000 | 2000 | Đủ |
| WL-E | P0 | 08:06:00.000 | 2004 | Đủ |

Yêu cầu:

1. Xếp thứ tự theo khóa khi chưa lọc điều kiện.
2. Xác định ai được mời cho hai chỗ thực tế và vì sao.
3. Sau khi tạo đủ lời mời, tính số chỗ khả dụng.
4. Lúc 10:10, WL-B giải quyết xong trùng lịch và trở lại hàng. Có lấy lại chỗ đang giữ của người khác không?
5. Giả sử lúc 10:20 một người từ chối lời mời, không có sự kiện nào khác. Ai được xét đầu tiên cho chỗ vừa giải phóng?

### Bài 2 (B): thay đổi diện ưu tiên

Đây là ca độc lập với A. Tất cả yêu cầu đều đủ điều kiện, cùng chờ CS240-L01 ngày 12/08/2026:

| Yêu cầu | Thời điểm vào hàng | Diện lúc 09:00 |
|---|---|---|
| WL-M | 08:00 | P2; hồ sơ P0 chưa duyệt |
| WL-N | 08:05 | P1 |
| WL-P | 08:10 | P0 |

Lúc 09:00 có một chỗ và hệ thống tạo lời mời cho người đứng đầu. Lúc 09:03, hồ sơ của WL-M được xác nhận P0, có hiệu lực ngay; thời điểm vào hàng gốc vẫn giữ theo chính sách.

Hãy xác định:

- Người nhận lời mời lúc 09:00.
- Thứ tự hàng còn chờ lúc 09:04.
- Có được sửa lịch sử để coi WL-M đã là P0 từ 08:00 không?
- Nếu cần giải thích cho WL-M, nên cung cấp dữ kiện gì mà không lộ hồ sơ của sinh viên khác?

### Bài 3 (C): kiểm chứng hai lần xét tranh chỗ cuối

Ca độc lập ngày 19/08/2026, dùng EDU-MH, CS240-L01, HK1-2026 và WL-2026.2. Lúc 10:00 có 39 đăng ký, 0 giữ chỗ trên sức chứa 40. WL-R và WL-S đều là P1 đã xác nhận, còn chờ, đủ điều kiện theo CT-CNTT-K2024-v2; R vào 08:00 với số 2201, S vào 08:01 với số 2202 cùng ngày. Hai lần xét đồng thời cùng đọc các dữ kiện này; quyết định hợp lệ đầu tiên tạo OF-R lúc 10:00. Email cho OF-R bị lỗi, được gửi lại lúc 10:02. R xác nhận hợp lệ lúc 10:04; không có thay đổi điều kiện hoặc sức chứa.

Yêu cầu: lập bảng ba mốc 10:00, 10:02, 10:04, chỉ rõ số lời mời có hiệu lực và số đăng ký / giữ chỗ / khả dụng; nêu kết quả phải có của lần xét thứ hai, hạn OF-R, khả năng mời S và hai điều kiện nghiệm thu ngăn cấp trùng. Chỉ đặc tả kết quả nghiệp vụ, không cần chọn cơ chế kỹ thuật.

### Bài 4 (D): tổng hợp học vụ sát giờ đóng đợt

Ca độc lập lúc 16:45 ngày 20/08/2026, cùng cơ sở, lớp, kỳ và WL-2026.2; lớp có 39 đăng ký, 0 giữ chỗ, sức chứa 40. Ba yêu cầu thuộc CT-CNTT-K2024-v2, đã hợp lệ lúc tiếp nhận ngày 18/08, không trùng lịch và không vượt tín chỉ:

| Yêu cầu | Diện đã xác nhận / thời điểm gốc ngày 18/08 | Dữ kiện mới chính thức trước lần xét 16:45 |
|---|---|---|
| WL-H | P0 / 08:00 | CS120 từng đạt nhưng kết quả chính thức được sửa thành không đạt lúc 16:30 ngày 20/08; đơn phúc khảo đang xử lý, chưa có kết quả mới |
| WL-I | P1 / 08:05 | Đủ tiên quyết nhờ quyết định công nhận tương đương CS120 có hiệu lực từ 07:00 ngày 18/08; còn cần học CS240 |
| WL-J | P0 / 08:10 | Được công nhận CS240 lúc 16:40 ngày 20/08; đơn vị đào tạo xác nhận không còn cần học và không được đăng ký cải thiện trong trường hợp này |

Yêu cầu: xác định trạng thái và lý do của cả ba yêu cầu sau xét, người được mời và hạn giữ chỗ. Xét riêng nhánh người được mời xác nhận đúng 17:00:00: tính đăng ký / giữ chỗ / khả dụng sau đóng đợt, có được mời tiếp không; liệt kê tối thiểu bốn căn cứ phải lưu để giải trình, không công khai hồ sơ sinh viên khác.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1 (A)

1. Trước khi lọc điều kiện, thứ tự là **WL-B, WL-E, WL-A, WL-C, WL-D**. WL-A đứng trước WL-C do cùng P1, cùng thời điểm nhưng số tiếp nhận nhỏ hơn.
2. Có **40 - 38 - 0 = 2** chỗ. WL-B không đủ điều kiện tại lúc xét nên được ghi nhận tạm chưa đủ điều kiện. Hai người được mời là **WL-E và WL-A**.
3. Sau khi giữ hai chỗ: **40 - 38 - 2 = 0** chỗ khả dụng. Chưa có thêm đăng ký chính thức chỉ vì đã phát lời mời.
4. WL-B trở lại hàng với P0 và thời điểm gốc. Không được lấy chỗ đang giữ hợp lệ của WL-E hoặc WL-A.
5. Khi một lời mời bị từ chối lúc 10:20 và chỗ được giải phóng, **WL-B** là ứng viên đầu tiên để xét. Phải kiểm tra lại điều kiện và trạng thái thực tế tại 10:20 trước khi phát lời mời, không chỉ dùng kết quả kiểm tra 10:10.

### Bài 2 (B)

- Lúc 09:00, **WL-P** được mời vì là P0 đã xác nhận. WL-M chưa được hưởng P0 từ hồ sơ đang chờ duyệt.
- Lúc 09:04, WL-P đã nằm ngoài hàng đang chờ vì đang được giữ chỗ. Hàng còn chờ xếp **WL-M rồi WL-N** do WL-M đã có P0 hiệu lực.
- Không sửa lịch sử thành WL-M đã có P0 lúc 08:00. Giữ riêng thời điểm vào hàng, thời điểm P0 có hiệu lực và thời điểm hệ thống ghi nhận quyết định.
- Có thể cho WL-M xem thời điểm yêu cầu của mình được tiếp nhận, diện được áp dụng ở mỗi lần xét, mốc xác nhận P0, điều khoản không thu hồi lời mời đã phát hành và vị trí hiện tại có thời điểm cập nhật. Không cần nêu tên, lý do tốt nghiệp hay hồ sơ ưu tiên của người nhận lời mời trước.

### Bài 3 (C)

| Mốc | Lời mời còn hiệu lực | Đăng ký / giữ chỗ / khả dụng | Giải thích |
|---|---:|---|---|
| 10:00 | 1: OF-R | 39 / 1 / 0 | R đứng trước S; chỉ một quyết định giữ chỗ được ghi, lần xét thứ hai phải nhận ra chỗ đã giữ hoặc yêu cầu đã xử lý, không tạo thêm lời mời |
| 10:02 | 1: vẫn OF-R | 39 / 1 / 0 | Thử lại thông báo không phải cấp chỗ mới; hạn vẫn 10:30, không thành 10:32 |
| 10:04 | 0 | 40 / 0 / 0 | Xác nhận đủ điều kiện chuyển chỗ đang giữ sang đúng một lần đăng ký, không cộng cả giữ chỗ lẫn đăng ký |

Không mời S vì không còn chỗ khả dụng ở cả ba mốc. Hai điều kiện nghiệm thu: (1) khi hai lần xét cùng đọc một suất cuối, tổng đăng ký đang chiếm chỗ cộng giữ chỗ không vượt 40 và chỉ một OF-R hợp lệ tồn tại; (2) khi gửi lại thông báo hoặc nhận lại xác nhận của R, không tạo thêm lời mời, thêm lần đăng ký hay thay đổi hạn gốc. Đó là các kết quả kiểm chứng được, không phụ thuộc lựa chọn công nghệ.

### Bài 4 (D)

- **WL-H:** chuyển tạm chưa đủ điều kiện do tiên quyết CS120 hiện không đạt. P0 không miễn tiên quyết; đơn phúc khảo đang xử lý không thay kết quả chính thức. Nếu có kết quả mới khi đợt còn mở thì đánh giá lại, không tự sửa điểm trong hàng chờ.
- **WL-J:** kết thúc yêu cầu vì quyết định công nhận CS240 cùng xác nhận học vụ đã loại nhu cầu và quyền đăng ký ở tình huống này; không giữ P0 chỉ vì nhãn cũ. Ghi lý do riêng với trường hợp tạm mất tiên quyết của H.
- **WL-I:** ứng viên hợp lệ được mời; quyết định công nhận CS120 đáp ứng tiên quyết trong đúng chương trình, không có nghĩa đã hoàn thành CS240. Hạn là **17:00**, bằng thời điểm sớm hơn giữa 16:45 + 30 phút và đóng đợt, không phải 17:15. Sau giữ chỗ là 39 / 1 / 0.
- Trong nhánh xác nhận đúng **17:00:00**, xác nhận không đạt điều kiện trước hạn. Lời mời hết hạn, yêu cầu kết thúc và chỗ được giải phóng: **39 / 0 / 1**. Đợt đã đóng nên không mời H hay người khác; WL-H còn tạm chưa đủ điều kiện cũng kết thúc theo mốc đóng đợt. Chỗ còn trống phải sang quy trình khác được phép, không kéo dài hàng ngầm.
- Căn cứ giải trình gồm: lớp/kỳ/cơ sở và sức chứa tại 16:45; CT-CNTT-K2024-v2, WL-2026.2 cùng hiệu lực; thời điểm gốc và diện từng người tại lần xét; quyết định sửa kết quả CS120 và tình trạng phúc khảo của H; quyết định công nhận CS120 của I; quyết định công nhận CS240 cùng xác nhận học vụ của J; mã lời mời, mốc tạo và hạn 17:00. Cán bộ có quyền dùng các căn cứ này để tái dựng quyết định; trả lời từng sinh viên chỉ bằng dữ kiện hồ sơ của họ và quy tắc liên quan.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao yêu cầu chờ, lần đăng ký và lần thi phải có định danh và trạng thái riêng?
2. Một sinh viên thuộc P0 và P1 có được cộng hai quyền ưu tiên trong mô hình của bài không? Khi nào mới so thời điểm tiếp nhận?
3. Vì sao received_at không thể thay thế priority_effective_from hoặc evaluated_at?
4. Một vị trí hiển thị có thể thay đổi mà không có lỗi không? Cần kèm thông tin gì để tránh coi vị trí là cam kết?
5. Vì sao người P0 không đương nhiên được lấy chỗ dành riêng cho một khóa khác?
6. Khi chính sách ưu tiên đổi giữa đợt, vì sao không chỉ ghi đè policy_version trên mọi bản ghi cũ?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Yêu cầu chờ ghi nguyện vọng, lần đăng ký ghi kết quả được nhận học, lần thi ghi một lần đánh giá của lần học. Một yêu cầu có thể hết hạn mà chưa có đăng ký, còn một lần học có thể có nhiều lần thi; gộp chung sẽ làm sai sĩ số, lịch sử học lại và kết quả học vụ.
2. Không cộng trong WL-2026.2: chọn diện cao nhất có hiệu lực là P0 và vẫn chỉ có một yêu cầu chờ. Chỉ so thời điểm khi cùng diện, rồi mới dùng số tiếp nhận phá hòa; mô hình cộng điểm là một chính sách khác.
3. received_at trả lời lúc yêu cầu hợp lệ được tiếp nhận, priority_effective_from xác định khi diện mới bắt đầu áp dụng, evaluated_at xác định dữ liệu dùng cho một quyết định. Gộp chúng sẽ không giải thích được vì sao lúc trước chưa có P0 nhưng lúc sau có, dù thời điểm vào hàng không đổi.
4. Có: diện thay đổi, ứng viên mới hoặc điều kiện học vụ thay đổi đều có thể làm vị trí đổi. Phải kèm phạm vi lớp/kỳ, tập ứng viên, thời điểm cập nhật và chú thích chưa phải đăng ký thành công; không cần công khai hồ sơ người đứng trước.
5. Điều kiện được dùng một quỹ chỗ phải được xét trước thứ tự trong quỹ đó. P0 chỉ tạo ưu thế trong tập người hợp lệ, không mở quyền dùng mọi chỗ; cần quy tắc chuyển quỹ nếu sau này chỗ được giải phóng thành chỗ chung.
6. Ghi đè làm quyết định quá khứ trông như đã dùng quy tắc chưa có hiệu lực. Phải lưu phiên bản cũ, mốc hiệu lực chính sách mới, phạm vi chuyển tiếp và quyết định áp dụng cho hàng hiện tại; không tự đảo các lời mời hợp lệ đã phát hành.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Ghi rõ phạm vi hàng chờ là học phần, lớp hay nhóm lớp, kèm mã kỳ và cơ sở; không lấy chỗ ngoài phạm vi.
- [ ] Chốt mã chính sách, phiên bản, khoảng hiệu lực và quy tắc chuyển tiếp; tái hiện được phiên bản dùng cho từng lần xét.
- [ ] Tách ba phép kiểm tra: được vào hàng, được hưởng diện ưu tiên, được nhận chỗ tại thời điểm xét.
- [ ] Đối chiếu đúng chương trình theo khóa và phiên bản của sinh viên, gồm tiên quyết, học lại và công nhận tín chỉ liên quan.
- [ ] Công bố thứ tự giữa các diện và kết quả cho người thuộc nhiều diện; kiểm thử không nhân đôi yêu cầu hoặc cộng ưu tiên sai.
- [ ] Xác định bước tiếp nhận hợp lệ, nguồn thời gian và số tiếp nhận duy nhất; hai yêu cầu cùng thời điểm vẫn cho một thứ tự xác định.
- [ ] Kiểm thử riêng việc thử lại, hủy rồi nộp lại và đổi diện; kết quả giữ hoặc đổi thời điểm đúng chính sách, không sửa lịch sử.
- [ ] Kiểm thử người tạm mất điều kiện không chặn hàng; khi khôi phục, thứ tự và trạng thái trở lại đúng quy tắc công bố.
- [ ] Phân biệt quyền dùng chỗ chung/chỗ dành riêng với diện ưu tiên; không cấp chỗ cho người ngoài quỹ được phép.
- [ ] Tính lời mời còn hiệu lực vào số chỗ đang giữ; chuyển sang đăng ký không đếm cùng chỗ hai lần.
- [ ] Kiểm thử hai lần xét tranh chỗ cuối và đăng ký CS240 ở lớp khác; không vượt sức chứa hoặc tạo đăng ký trùng.
- [ ] Chốt hạn xác nhận, ranh giới đúng bằng hạn và giờ đóng đợt; thử lại thông báo không tự gia hạn hoặc tạo lời mời mới.
- [ ] Tái dựng được một quyết định quá khứ từ dữ liệu lịch sử; phần giải thích cho sinh viên không lộ hồ sơ ưu tiên của người khác.
- [ ] Ghi căn cứ, người duyệt, phạm vi và hiệu lực cho ngoại lệ; không dùng sửa tay thời điểm hoặc thứ hạng để vượt quy tắc.

**Điểm cốt lõi:** thứ tự chờ là kết quả của phạm vi xét, điều kiện nhận chỗ, diện ưu tiên, thời điểm tiếp nhận và quy tắc phá hòa theo một phiên bản chính sách. Con số thứ hạng chỉ có ý nghĩa khi các căn cứ đó được xác định rõ và quyết định cấp chỗ vẫn tôn trọng sức chứa thực tế.

## Tài liệu tham khảo

Các tài liệu dưới đây là nguồn chính thức để **so sánh cách thiết kế nghiệp vụ**, không phải căn cứ áp dụng P0/P1/P2, hạn 30 phút hay quy tắc kết thúc yêu cầu của EDU-MH. Điều kiện vào hàng, cơ chế chọn người và cách nhận chỗ khác nhau giữa từng hệ thống và trường; phải xác định chính sách sở tại trước khi áp dụng.

1. [Oracle PeopleSoft Campus Solutions 9.2 — Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html).
   Tra cứu cách phân biệt số thứ tự tiếp nhận với vị trí chờ hiện tại, quá trình chuyển người đủ điều kiện sang đăng ký và ảnh hưởng của lớp có nhiều thành phần liên quan.
2. [UBC Okanagan Student Services — Joining, viewing, and registering from course waitlists](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/).
   Tra cứu các bước vào hàng theo lớp, xem yêu cầu theo kỳ và phản hồi lời mời; dùng để đối chiếu sự khác biệt giữa còn chờ, nhận chỗ và hoàn tất đăng ký.
3. [Fordham University Academic Records — Course Registration Waitlist Instructions](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/).
   Tra cứu một cách tổ chức ưu tiên theo thâm niên và lựa chọn ngẫu nhiên, thời hạn nhận chỗ và kiểm tra xung đột khi đăng ký; minh họa vì sao không được mặc định mọi trường dùng FIFO hay cùng quy tắc của ví dụ.
