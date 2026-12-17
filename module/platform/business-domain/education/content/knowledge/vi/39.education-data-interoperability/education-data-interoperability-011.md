# Lịch sử truy cập hồ sơ và thời hạn lưu theo chính sách áp dụng

> **Trọng tâm bài học:** Truy vết đúng sự kiện cung cấp hồ sơ giữa các cơ sở và tính hạn riêng cho log, bản xuất cùng các lớp dữ liệu liên quan. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi bằng chứng quan sát được, còn đủ hạn lưu chỉ mở bước kiểm tra điều kiện xử lý chứ không tự chứng minh dữ liệu đã bị xóa.

## Mục tiêu học tập

- Phân biệt lịch sử truy cập, lịch sử thay đổi nghiệp vụ và bằng chứng xử lý vòng đời.
- Thiết kế sự kiện liên thông có đúng đối tượng đào tạo, mục đích, phạm vi và phiên bản căn cứ.
- Tính mốc đủ hạn của từng lớp dữ liệu theo thời gian nguồn và quy tắc đã được phê duyệt.
- Kiểm chứng yêu cầu giữ chồng lấn, chuyển chính sách và xử lý một phần mà không ghi đè lịch sử.
- Lập kết quả đối soát giữa hai cơ sở, nêu rõ điều đã xác nhận và phần chưa thể khẳng định.

## 1. Phạm vi và kết quả cần đạt

Trong liên thông dữ liệu giáo dục, một hồ sơ có thể đi qua cổng tuyển sinh, hệ thống quản lý đào tạo, LMS, tài chính, khảo thí và cơ sở nhận chuyển đổi tín chỉ. Câu hỏi không chỉ là “ai được xem?” mà còn là:

- Ai đã yêu cầu, được phép hay bị từ chối, và dữ liệu thực sự đã được cung cấp đến đâu?
- Người đó thao tác trong vai trò nào, thay mặt đơn vị nào, với mục đích gì?
- Quyết định dựa trên chính sách nào có hiệu lực tại thời điểm đó?
- Hồ sơ gốc, bản xuất, lịch sử truy cập và bằng chứng xử lý phải được giữ đến khi nào?
- Khi hết hạn hoặc đang có phúc khảo, đối soát, tranh chấp, hệ thống được làm gì và chưa được làm gì?

Bài học tập trung vào các quyết định nghiệp vụ này, không lặp lại kỹ thuật BA nền tảng. Sau bài học, người học cần mô hình hóa được lịch sử truy cập xuyên hệ thống, chọn đúng quy tắc lưu theo từng loại đối tượng và giải thích được vì sao một dữ liệu đã bị xóa, vẫn còn được giữ hoặc đang chờ xử lý.

Các cơ sở, mã chính sách, thời hạn và ngày tháng trong ví dụ dưới đây đều là **giả định phục vụ học tập**, không phải thời hạn pháp lý hay quy chế dùng chung. Khi triển khai, phải dùng quy định đã được phê duyệt của cơ sở cụ thể và phiên bản chính sách tương ứng.

## 2. Không gộp “hồ sơ sinh viên” thành một đối tượng duy nhất

Một sinh viên có nhiều nhóm hồ sơ, với chủ sở hữu nghiệp vụ và vòng đời khác nhau. Cần định danh đủ chi tiết trước khi ghi nhận truy cập hay tính thời hạn lưu.

| Đối tượng | Ví dụ định danh | Điều không được đánh đồng |
|---|---|---|
| Hồ sơ tuyển sinh, nhập học | Hồ sơ TS-742, quyết định nhập học NH-81 | Người dự tuyển chưa chắc đã trở thành sinh viên |
| Chương trình áp dụng cho khóa | CT-CNTT-K2030-v2 | Không thay bằng chương trình mới nhất khi kiểm tra quyết định cũ |
| Học phần | HP-CSDL | Là đơn vị trong chương trình, không phải một lớp được mở |
| Kỳ học | HK-2030-1 | Là phạm vi thời gian đào tạo, không phải lần đăng ký |
| Lớp học phần | LHP-CSDL-07 trong HK-2030-1 | Có lịch, sức chứa và giảng viên riêng |
| Lần đăng ký | DK-901 vào LHP-CSDL-07 | Học lại tạo lần đăng ký khác; không sửa lịch sử cũ thành lần mới |
| Lần thi | THI-901-1, THI-901-2 | Thi lại không đồng nghĩa đăng ký học lại |
| Hồ sơ phúc khảo | PK-118 gắn THI-901-1 | Không mặc định bao trùm mọi lần thi của sinh viên |
| Hồ sơ công nhận tín chỉ | CN-57 gắn kết quả từ cơ sở khác | Có quyết định đối sánh, không chỉ có điểm được nhập |
| Học phí, công nợ | Khoản thu PT-304, công nợ theo kỳ | Không suy quyền xem tài chính từ quyền xem kết quả học tập |
| Xét tốt nghiệp | XTN-42 theo chương trình áp dụng | Có thể tham chiếu nhiều nhóm hồ sơ, không hợp nhất thời hạn của chúng |

Định danh liên thông cần kèm không gian mã của cơ sở hoặc hệ thống phát hành. Mã sinh viên “20300123” ở hai cơ sở không tự động chỉ cùng một người. Khi đã có ánh xạ danh tính, lịch sử vẫn phải chỉ ra dữ liệu ban đầu thuộc cơ sở nào và ánh xạ nào được dùng.

Một truy cập “xem kết quả học tập” có thể trả về nhiều phần. Phân tích phải xác định người xem được nhận những nhóm trường nào, ví dụ điểm tổng kết và số tín chỉ, nhưng không nhận nhận xét phúc khảo hay công nợ.

## 3. Ba loại dấu vết có mục đích khác nhau

### 3.1. Lịch sử truy cập

Trả lời ai đã yêu cầu hoặc nhận dữ liệu, bằng kênh nào, với mục đích và phạm vi nào. Ví dụ: cán bộ cơ sở B tra cứu kết quả học tập tại cơ sở A để xử lý hồ sơ CN-57.

### 3.2. Lịch sử thay đổi nghiệp vụ

Trả lời nội dung đã thay đổi thế nào, ai phê duyệt và căn cứ gì. Ví dụ: điểm của THI-901-1 được sửa sau quyết định PK-118. Lịch sử này có thể cần giá trị trước/sau và tài liệu phê duyệt trong khu vực được bảo vệ riêng.

### 3.3. Bằng chứng xử lý vòng đời dữ liệu

Trả lời quy tắc lưu nào đã được áp dụng, thời hạn tính ra sao, có yêu cầu giữ lại nào đang hiệu lực, và việc xóa hoặc ẩn danh đã thực sự hoàn tất chưa.

Không dùng một loại thay cho tất cả:

- Có log truy cập không chứng minh điểm đúng hoặc sinh viên đã đủ điều kiện tiên quyết.
- Có log “đã gửi yêu cầu xuất” không chứng minh tệp đã được tạo hoặc tải xuống.
- Có quyết định xóa không chứng minh các bản sao, bản chỉ mục và dữ liệu tại bên nhận đã được xử lý.
- Có lịch sử thay đổi điểm không chứng minh chỉ người có thẩm quyền đã đọc điểm.

Liên kết các dấu vết bằng mã tham chiếu, thay vì chép toàn bộ nội dung hồ sơ vào mọi log.

## 4. Một sự kiện truy cập cần nói được điều gì?

### 4.1. Từ điển thông tin tối thiểu

| Nhóm | Thông tin cần phân tích | Ý nghĩa trong giáo dục |
|---|---|---|
| Định danh sự kiện | Mã sự kiện, mã nguồn, mã truy vết liên thông | Ghép dấu vết giữa cổng tra cứu, hệ thống đào tạo và bên nhận |
| Chủ thể thao tác | Người dùng hoặc tài khoản dịch vụ, cơ sở, đơn vị, vai trò đang dùng | Phân biệt cán bộ khảo thí, cố vấn học tập, nhân viên thu phí |
| Thay mặt ai | Tài khoản gốc, người được đại diện, phạm vi ủy quyền nếu có | Không biến thao tác hỗ trợ thành thao tác của sinh viên |
| Mục đích | Mã mục đích, mã hồ sơ công việc | Ví dụ xử lý CN-57, không chỉ chuỗi tự do “phục vụ công tác” |
| Đối tượng | Loại hồ sơ, mã tham chiếu, cơ sở sở hữu, nhóm trường | Chỉ đúng lần thi/lần đăng ký hoặc tập kết quả được cung cấp |
| Hành động | Yêu cầu xem, cung cấp dữ liệu, tạo bản xuất, tải tệp, chia sẻ | Phân biệt đọc trên màn hình với tạo thêm bản sao |
| Kết quả | Cho phép/từ chối; thành công/thất bại/một phần | Phê duyệt quyền và kết quả giao dữ liệu là hai việc khác nhau |
| Thời gian | Thời điểm phát sinh, thời điểm nguồn ghi nhận, thời điểm nơi tập trung tiếp nhận, múi giờ | Xử lý log đến muộn và tránh sắp sai trình tự |
| Căn cứ quyết định | Mã, phiên bản chính sách truy cập; tham chiếu phê duyệt hoặc cơ sở cho phép | Giải thích quyết định khi chính sách về sau đã đổi |
| Bên nhận | Cơ sở/hệ thống nhận, người nhận được xác thực nếu có | Theo dõi việc cung cấp ra ngoài ranh giới cơ sở |
| Vòng đời | Nhóm thời hạn lưu, phiên bản quy tắc, mốc tính hạn, trạng thái giữ lại | Tránh tính một ngày xóa chung cho mọi dữ liệu |
| Tính toàn vẹn | Phiên bản cấu trúc sự kiện, dấu kiểm tra hoặc cơ chế phát hiện sửa đổi | Hỗ trợ kiểm tra log có bị thay đổi hoặc mất mát |

Không phải mọi sự kiện đều cần đầy đủ mọi trường. Ví dụ yêu cầu bị từ chối vì chưa xác thực có thể chưa có mã sinh viên đáng tin cậy. Đánh dấu “chưa xác định” kèm lý do, không gán nhầm người để làm đủ trường.

### 4.2. Mức chi tiết phải đủ để giải thích nhưng không sao chép hồ sơ

Log truy cập thông thường nên giữ mã đối tượng và mã nhóm trường, không chứa toàn bộ điểm, thông tin thanh toán, giấy tờ định danh, nội dung đơn phúc khảo hoặc tệp đính kèm. Không ghi mật khẩu, mã xác thực, khóa truy cập, đường dẫn tải có bí mật truy cập hay dữ liệu nhạy cảm vào tham số lỗi.

Nếu yêu cầu kiểm toán cần xác định tập hồ sơ của một lần xuất lớn, có thể dùng một bảng kê được bảo vệ riêng, có thời hạn lưu và quyền truy cập riêng. Một giá trị băm của tệp giúp kiểm tra tính toàn vẹn khi còn tệp để đối chiếu, nhưng không tự cho biết tệp chứa những ai. Không coi giá trị băm là bằng chứng đủ cho mọi câu hỏi về phạm vi tiết lộ.

Dữ liệu giả danh hóa vẫn có thể liên kết về cá nhân qua bảng ánh xạ. Không gọi đó là ẩn danh hoàn toàn chỉ vì đã bỏ họ tên.

## 5. Theo dõi xuyên hệ thống và xử lý khoảng trống bằng chứng

Xét cơ sở A cung cấp dữ liệu cho cơ sở B để xét CN-57:

1. Cán bộ B mở hồ sơ công nhận tín chỉ và gửi yêu cầu với mục đích được chọn.
2. B ghi nhận người yêu cầu, vai trò, phạm vi và mã yêu cầu R-57.
3. A xác thực bên nhận, kiểm tra quyền, mục đích và phạm vi dữ liệu theo chính sách của A.
4. A ghi nhận quyết định truy cập. Nếu được phép, A tiếp tục ghi kết quả thực tế của việc cung cấp.
5. B ghi nhận tiếp nhận và việc dùng dữ liệu trong CN-57 theo chính sách của B.
6. Các sự kiện được liên kết qua R-57 và các mã sự kiện nguồn, nhưng A và B vẫn chịu trách nhiệm với bản ghi của mình.

### Các điểm phải làm rõ

- **Tài khoản dịch vụ không thay thế danh tính người khởi tạo.** Nếu A chỉ biết dịch vụ B, ghi đúng mức biết được; hợp đồng liên thông phải xác định cách truy vết người yêu cầu tại B. Không tự khẳng định A đã xác thực trực tiếp người đó.
- **Đã gửi không đồng nghĩa đã đọc.** A có thể chứng minh đã cung cấp cho B, còn việc một cán bộ cụ thể đã mở tại B cần bằng chứng của B.
- **Đọc từ bộ nhớ đệm vẫn là cung cấp dữ liệu.** Không bỏ log chỉ vì lần đọc đó không truy vấn cơ sở dữ liệu gốc.
- **Yêu cầu lặp cần được phân biệt.** Một thông điệp sự kiện bị chuyển lại không nên tạo hai sự kiện nghiệp vụ độc lập. Nhưng hai lần tải thực sự không được gộp thành một chỉ vì dùng cùng mã hồ sơ.
- **Log đến muộn không được giả làm phát sinh mới.** Giữ cả thời điểm phát sinh và tiếp nhận, đánh dấu độ trễ; không sửa lịch sử để trông như hệ thống luôn ghi kịp.
- **Thiếu log không chứng minh không có truy cập.** Phải phân biệt không phát sinh, không được thu thập, chưa nhận được và không còn lưu do hết hạn.

Nếu bộ phận lưu log gặp sự cố, cơ sở cần có quyết định theo loại thao tác. Chẳng hạn, bản xuất hàng loạt chỉ được cấp khi đã có xác nhận ghi nhận đáng tin cậy; tra cứu phục vụ vận hành có thể dùng hàng đợi an toàn nếu chính sách cho phép. Không tự chọn “luôn chặn” hoặc “luôn tiếp tục” cho mọi hệ thống, vì cả hai có thể gây hậu quả nghiệp vụ. Cần quy định cảnh báo, thời gian khắc phục và cách đối soát sự kiện thiếu.

## 6. Phiên bản chính sách: gắn đúng cơ sở, đối tượng và thời điểm

Trong một giao dịch có thể đồng thời xuất hiện nhiều phiên bản chính sách:

| Loại chính sách | Câu hỏi được giải quyết |
|---|---|
| Chính sách học vụ | Điểm, điều kiện tiên quyết, lần học lại hay kết quả chuyển đổi được xử lý theo quy định nào? |
| Chính sách truy cập/chia sẻ | Tại thời điểm yêu cầu, chủ thể này được nhận nhóm dữ liệu nào cho mục đích nào? |
| Chính sách lưu giữ | Đối tượng này được giữ đến khi nào, theo mốc nào, có ngoại lệ giữ lại hay không? |

Không lấy phiên bản chương trình đào tạo làm phiên bản chính sách lưu log. Ngược lại, log truy cập vẫn cần tham chiếu đúng hồ sơ và phiên bản học vụ khi đó là điều kiện để hiểu quyết định đang được xem.

Ví dụ: cán bộ kiểm tra điều kiện học HP-CSDL của sinh viên khóa 2030. Truy cập tháng 9/2031 được xét theo chính sách truy cập đang áp dụng cho cán bộ đó; quyết định điều kiện tiên quyết lại phải theo chương trình áp dụng cho khóa 2030 và các điều chỉnh đã được phê duyệt cho sinh viên. Hai căn cứ không nhất thiết có cùng ngày hiệu lực.

Mỗi chính sách tối thiểu cần xác định:

- Cơ sở ban hành, mã và phiên bản; trạng thái phê duyệt.
- Khoảng hiệu lực, múi giờ và phạm vi đối tượng.
- Loại dữ liệu, hoạt động hoặc mục đích được điều chỉnh.
- Mốc bắt đầu tính hạn, cách tính, ngoại lệ và cơ chế xử lý chuyển tiếp.
- Vai trò chịu trách nhiệm, nơi lưu quyết định phê duyệt và lịch sử thay thế.

Khi ban hành phiên bản mới, phải trả lời phiên bản đó áp dụng cho dữ liệu phát sinh mới, dữ liệu còn giữ hay cả hai. **Không tự động kéo dài hoặc rút ngắn mọi dữ liệu cũ chỉ vì có một phiên bản mới.** Nếu có chuyển đổi, lưu quyết định chuyển đổi, tập đối tượng bị ảnh hưởng, quy tắc cũ/mới và kết quả tính lại. Những gì đã xóa hợp lệ không tự xuất hiện lại sau khi kéo dài thời hạn.

Khi điều tra một truy cập cũ, cần tái dựng căn cứ đã dùng lúc đó. Nếu phát hiện hệ thống dùng nhầm phiên bản, ghi nhận sai lệch và cách xử lý; không thay nhãn phiên bản trong log để che quyết định ban đầu.

## 7. Tính thời hạn lưu theo từng lớp dữ liệu

### 7.1. Mô hình quy tắc

Một quy tắc lưu nên có dạng:

> Với loại đối tượng X thuộc cơ sở A, thuộc phạm vi Y, áp dụng phiên bản R, tính hạn từ mốc T theo cách C; khi đủ điều kiện thì thực hiện hành động H, trừ khi có căn cứ giữ lại đang hiệu lực.

Các mốc có thể khác nhau: thời điểm ghi nhận log, kết thúc kỳ học, đóng hồ sơ phúc khảo, ra quyết định công nhận tín chỉ hoặc hoàn thành quyết toán. Phải chọn mốc trong chính sách, không tự lấy ngày cập nhật cuối làm mốc cho tất cả.

| Lớp dữ liệu | Mốc và hành động cần xác định |
|---|---|
| Hồ sơ đào tạo gốc | Quy tắc riêng theo loại hồ sơ; có thể lưu trữ dài hạn thay vì xóa |
| Lịch sử truy cập | Thời điểm bắt đầu tính, thời gian phục vụ kiểm tra và hành động cuối kỳ |
| Bản xuất/bản tạm | Hạn của tệp, liên kết tải và bản trên hệ thống nhận có thể khác nhau |
| Bảng kê đối tượng đã cung cấp | Có cần giữ để chứng minh phạm vi cung cấp không, trong bao lâu? |
| Chỉ mục tìm kiếm, bộ nhớ đệm | Cách loại bỏ hoặc làm mất hiệu lực khi nguồn đổi trạng thái |
| Bản sao lưu | Chu kỳ quay vòng, kiểm soát truy cập và xử lý khi khôi phục |
| Bằng chứng xóa/giữ lại | Phạm vi thông tin tối thiểu và quy tắc lưu độc lập |

Hạn tệp xuất kết thúc không có nghĩa hồ sơ gốc phải xóa. Hồ sơ gốc được giữ lâu cũng không có nghĩa mọi bản xuất được tồn tại vô thời hạn. Lịch sử truy cập có thể hết hạn trước hồ sơ gốc; khi đó cần nói rõ giới hạn truy vết thay vì hứa có đầy đủ lịch sử suốt đời sinh viên.

### 7.2. Ví dụ quy tắc được phê duyệt trong tình huống giả định

Cơ sở A áp dụng bộ quy tắc A-DATA-v3 cho nhóm dữ liệu được chỉ định:

| Mã quy tắc | Đối tượng và mốc | Thời hạn giả định | Hành động khi đủ điều kiện |
|---|---|---|---|
| LOG-24 | Log truy cập thông thường, từ thời điểm hệ thống nguồn ghi nhận bền vững | 24 tháng lịch | Xóa theo quy trình có bằng chứng |
| EXPORT-30 | Bản xuất phục vụ xét CN-57, từ lúc tệp sẵn sàng | 30 ngày, mỗi ngày 24 giờ | Thu hồi khả năng tải và xóa bản tệp do A quản lý |
| PK-60 | Hồ sơ phúc khảo, từ lúc hồ sơ được đóng chính thức | 60 tháng lịch | Thẩm định đủ điều kiện trước hành động cuối vòng đời |

Những con số này chỉ minh họa cách tính, không khuyến nghị dùng làm chính sách thực tế. Hồ sơ điểm chính thức không nằm trong ba quy tắc trên, phải có quy tắc khác được xác định trước khi xử lý.

Quy ước của ví dụ: dùng UTC+07:00; khoảng lưu là từ mốc bắt đầu, bao gồm mốc đầu và không bao gồm mốc hết hạn; tháng được cộng theo lịch. Chính sách thực tế còn phải nêu cách xử lý ngày cuối tháng, ngày nghỉ và chu kỳ chạy tác vụ.

- Log được nguồn ghi nhận lúc 09:00 ngày 02/09/2030 sẽ đủ hạn theo LOG-24 lúc 09:00 ngày 02/09/2032.
- Nếu hệ thống tập trung nhận log ngày 04/09/2030, không tự chuyển hạn sang 04/09/2032 vì mốc quy định là ghi nhận tại nguồn.
- Tệp sẵn sàng lúc 10:00 ngày 05/11/2030 sẽ hết hạn theo EXPORT-30 lúc 10:00 ngày 05/12/2030.
- Nếu log thiếu mốc nguồn đáng tin cậy hoặc chưa biết quy tắc áp dụng, đưa vào danh sách cần xử lý, không tính ngày xóa bằng giá trị mặc định.

### 7.3. Đủ hạn không đồng nghĩa đã xóa

Một vòng đời có thể biểu diễn như sau:

```mermaid
flowchart TD
    A["Đang lưu với quy tắc và mốc đã xác định"] --> B{"Đã đến mốc đủ hạn?"}
    B -->|Chưa| A
    B -->|Đã đến| C["Kiểm tra phạm vi, phiên bản và mọi yêu cầu giữ"]
    C --> D{"Còn căn cứ giữ có hiệu lực?"}
    D -->|Có| E["Tạm giữ, ghi căn cứ và lịch xem xét"]
    E -->|Có quyết định kết thúc giữ| C
    D -->|Không| F{"Đủ căn cứ để cho phép xử lý?"}
    F -->|Chưa đủ| G["Chờ xác minh, không tự xóa hay gia hạn"]
    G -->|Đã bổ sung| C
    F -->|Đủ| H["Phê duyệt hành động đúng từng lớp dữ liệu"]
    H --> I["Xử lý và thu bằng chứng từ các vị trí thuộc phạm vi"]
    I --> J{"Toàn bộ phần việc được giao đã hoàn tất?"}
    J -->|Chưa| K["Ghi xử lý một phần, giao người và hạn xử lý tiếp"]
    K --> I
    J -->|Đã đủ| L["Đóng phần việc có bằng chứng, nêu ranh giới còn lại"]
```

Thao tác thất bại hoặc hoàn tất một phần phải có trạng thái riêng và trách nhiệm xử lý tiếp. “Đã xử lý” phải nói rõ đã xóa, chuyển lưu trữ hạn chế hay ẩn danh; không dùng một nhãn chung làm người tra cứu hiểu sai.

Tác vụ chạy cuối ngày có thể xử lý sau mốc đủ hạn. Cần phân biệt thời điểm đủ hạn, thời điểm duyệt và thời điểm xử lý thực tế, đồng thời xác định mức chậm trễ được chấp nhận. Không ghi lùi ngày xóa để khớp với lịch dự kiến.

## 8. Giữ lại có căn cứ, không giữ vô hạn theo thói quen

Một hồ sơ phúc khảo, vụ việc kiểm tra hoặc tranh chấp có thể làm phát sinh yêu cầu giữ lại. Cần ghi:

- Mã yêu cầu, người/cơ quan nội bộ có thẩm quyền và căn cứ được phê duyệt.
- Phạm vi: đối tượng, khoảng thời gian, nhóm log và bản sao cần giữ.
- Thời điểm bắt đầu, điều kiện kết thúc, ngày xem xét lại.
- Cách tạm dừng xử lý hết hạn và cách thông báo tới các bên giữ bản sao.
- Quyết định kết thúc và kết quả đánh giá lại từng đối tượng.

Ví dụ PK-118 chỉ liên quan THI-901-1. Phạm vi giữ có thể gồm hồ sơ bài thi, dấu vết chấm/sửa điểm và truy cập của nhóm liên quan. Không mặc định đóng băng toàn bộ dữ liệu tuyển sinh, công nợ, các kỳ học khác và mọi lần thi của sinh viên.

Khi yêu cầu giữ kết thúc:

1. Kiểm tra có yêu cầu giữ khác còn hiệu lực trên cùng đối tượng hay không.
2. Tính lại tính đủ điều kiện theo quy tắc được chỉ định và hướng dẫn chuyển tiếp.
3. Không tự bắt đầu lại toàn bộ thời hạn lưu từ ngày gỡ giữ.
4. Nếu đã đủ hạn và không còn ràng buộc, đưa vào xử lý theo quy trình.

Trong chính sách giả định ở mục 7, thời hạn thông thường vẫn được tính trong lúc tạm giữ; yêu cầu giữ chỉ chặn hành động cuối vòng đời. Nếu một cơ sở dùng cơ chế khác, ví dụ tạm dừng đồng hồ tính hạn, phải quy định rõ, không suy diễn.

## 9. Quyền xem log cũng là quyền nhạy cảm

Lịch sử truy cập có thể tiết lộ một sinh viên đang có phúc khảo, công nợ, học lại hoặc chuyển trường, ngay cả khi không chứa điểm số. Vì vậy không cho mọi cán bộ xem toàn bộ log.

| Nhóm vai trò | Phạm vi cần cân nhắc |
|---|---|
| Cán bộ đào tạo | Dấu vết liên quan công việc được giao, không mặc nhiên được truy vấn mọi hồ sơ |
| Khảo thí/phúc khảo | Hồ sơ, lần thi và khoảng thời gian thuộc vụ việc được phân công |
| Nhân viên tài chính | Dấu vết liên quan học phí, không mở rộng sang nội dung bài thi |
| Bộ phận kiểm tra được ủy quyền | Truy vấn theo vụ việc và phạm vi được duyệt |
| Đơn vị vận hành | Thông tin cần cho vận hành, hạn chế nội dung nghiệp vụ và định danh trực tiếp |
| Sinh viên | Phần thông tin được cung cấp theo chính sách của cơ sở, không mặc định là toàn bộ log thô |

Việc tra cứu hoặc xuất log phải được ghi nhận vào dấu vết kiểm toán phù hợp. Thiết kế tránh vòng lặp vô hạn: không phải cứ ghi một sự kiện kỹ thuật vào kho là sinh thêm một sự kiện “đã ghi log”; cần quy định rõ thao tác con người, dịch vụ và thao tác nội bộ nào thuộc phạm vi kiểm toán.

Đính chính sự kiện không nên xóa dấu vết gốc trong kỳ còn phải giữ. Có thể thêm bản đính chính liên kết, nêu lý do và người phê duyệt. Khi hết hạn theo chính sách, việc xử lý xóa vẫn phải thực hiện được; “không sửa tùy tiện” không có nghĩa “không bao giờ được xóa”.

## 10. Sản phẩm mẫu: từ truy cập hồ sơ đến xử lý hết hạn có bằng chứng

### 10.1. Dữ kiện

Cơ sở A đào tạo sinh viên SV-A-2030 theo CT-CNTT-K2030-v2. Trong HK-2030-1:

- Sinh viên học HP-CSDL tại LHP-CSDL-07 bằng lần đăng ký DK-901.
- Lần thi THI-901-1 có hồ sơ phúc khảo PK-118.
- Cơ sở B đang xem xét CN-57, cần điểm tổng kết đã được xác nhận và số tín chỉ được công nhận; không cần công nợ hay nội dung đơn phúc khảo.
- Yêu cầu R-57 đi từ B sang A lúc 09:00 ngày 02/09/2030.
- A cho phép cung cấp đúng nhóm dữ liệu đã thỏa thuận, ghi nhận bền vững sự kiện L-1 tại nguồn lúc 09:00 cùng ngày.
- B ghi nhận đã nhận dữ liệu; chưa có bằng chứng cán bộ B đã mở màn hình.
- Theo A-DATA-v3, L-1 thuộc LOG-24, đủ hạn lúc 09:00 ngày 02/09/2032.
- Một yêu cầu giữ H-118 được phê duyệt trước mốc đủ hạn, bao gồm L-1 và một số dấu vết phục vụ PK-118.
- H-118 kết thúc ngày 20/10/2032. Không có yêu cầu giữ khác cho L-1.

### 10.2. Phân tích

**Cung cấp phạm vi nào?** Chỉ nhóm kết quả được phép cho CN-57. Việc A biết có PK-118 không tự cho phép gửi nội dung phúc khảo sang B. Nếu điểm chưa ở trạng thái đủ điều kiện cung cấp theo chính sách học vụ, phải trả trạng thái thích hợp hoặc chuyển xử lý; không lấy số điểm tạm làm điểm đã xác nhận.

**Cần lưu căn cứ nào?** L-1 tham chiếu chính sách truy cập của A, phạm vi chia sẻ, R-57 và nhóm đối tượng được cung cấp. Hồ sơ quyết định CN-57 tại B giữ căn cứ công nhận theo chính sách của B. CT-CNTT-K2030-v2 giúp hiểu ngữ cảnh đào tạo của A, không thay thế quy tắc đối sánh tín chỉ của B.

**Đã có thể nói ai đã đọc chưa?** Có thể nói A đã cung cấp cho B và B đã ghi nhận tiếp nhận. Chưa thể kết luận một cán bộ cụ thể đã đọc nếu thiếu sự kiện tại B.

**Tại mốc đủ hạn làm gì?** Không xóa L-1 vì H-118 còn hiệu lực. Ghi rõ hạn thông thường đã đến nhưng bị chặn bởi yêu cầu giữ, không thay ngày hết hạn thành một ngày xa tùy ý.

**Ngày 20/10/2032 làm gì?** Kiểm tra quyết định kết thúc H-118, quy tắc áp dụng, các giữ lại khác và tình trạng đối tượng. Nếu đủ điều kiện, chuyển L-1 vào quy trình xử lý hết hạn. Không cộng thêm 24 tháng từ ngày này.

**Xóa L-1 có làm mất điểm không?** Không. Điểm chính thức thuộc hồ sơ nghiệp vụ có quy tắc riêng. Nhưng sau khi log bị xử lý đúng chính sách, cơ sở không còn hứa truy vết đầy đủ sự kiện L-1 như trước; bằng chứng xử lý chỉ giữ lượng thông tin được quy định.

### 10.3. Phiếu đầu ra hoàn chỉnh và đường kết thúc có điều kiện

Để kiểm chứng đầu-cuối, bổ sung giả định rằng quyết định cho phép R-57 của A đã được phê duyệt theo **A-ACCESS-v2**; nhóm kết quả được cung cấp đã đáp ứng điều kiện học vụ để chia sẻ cho CN-57. Mã này là căn cứ truy cập minh họa, không thay **A-DATA-v3** là căn cứ lưu giữ, và không có nghĩa PK-118 đã đóng.

Chuyên viên lập phiếu **A-LIFE-R57-01** từ các dữ kiện tại mục 10.1–10.2. Phiếu chứa tham chiếu bằng chứng được bảo vệ; không sao chép điểm hoặc nội dung phúc khảo vào bản kê log.

| Thành phần phiếu | Kết quả có thể kiểm chứng |
|---|---|
| Định danh và phạm vi | A → B; SV-A-2030; CT-CNTT-K2030-v2; HP-CSDL; LHP-CSDL-07; HK-2030-1; DK-901; THI-901-1; PK-118; CN-57 |
| Yêu cầu và căn cứ cung cấp | R-57; A-ACCESS-v2; chỉ nhóm điểm tổng kết đã xác nhận và số tín chỉ theo thỏa thuận, không kèm công nợ hoặc nội dung đơn |
| Sự kiện nguồn và giới hạn kết luận | L-1 ghi bền vững ở A lúc 09:00 ngày 02/09/2030, UTC+07:00; B xác nhận nhận dữ liệu; chưa có bằng chứng một cán bộ B đã mở |
| Hạn thông thường | A-DATA-v3 / LOG-24; 02/09/2030 09:00 + 24 tháng lịch = 02/09/2032 09:00 |
| Tại mốc đủ hạn | Đã đủ hạn, tạm giữ bởi H-118; không được xóa L-1, không sửa hạn thông thường |
| Tại ngày kết thúc H-118 | Xác minh quyết định kết thúc ngày 20/10/2032 và không còn giữ khác; đưa vào kiểm tra/phê duyệt xử lý, không cộng lại 24 tháng |
| Ranh giới hồ sơ nghiệp vụ | Không xóa điểm chính thức hay hồ sơ CN-57 theo LOG-24; các đối tượng đó cần căn cứ vòng đời riêng |
| Trách nhiệm bên nhận | Kết quả tại A không khẳng định dữ liệu B đã xóa; B phải cung cấp xác nhận trong phạm vi trách nhiệm đã thỏa thuận |

**Nhánh hoàn tất để nghiệm thu:** giả sử ngày 21/10/2032 người có thẩm quyền cho phép xử lý L-1, đơn vị vận hành xác nhận đã xóa bản log và các bản sao/chỉ mục L-1 thuộc phạm vi phải xử lý tại A, đồng thời đã ghi nhận biện pháp cho bản sao lưu khi khôi phục theo A-DATA-v3. Khi đó phiếu ghi hoàn tất phần xử lý tại A lúc thực tế được xác nhận và tham chiếu bằng chứng tối thiểu theo quy tắc lưu của chính bằng chứng đó. Không suy L-1 vẫn còn để tra nội dung, không ghi “đã xóa ở B” nếu chưa nhận xác nhận, không ghi hồ sơ CN-57 đã đóng hay bị xóa. Đoạn này là nhánh giả định sau mục 10.1, không phải dữ kiện đã xảy ra tại ngày gỡ giữ.

Ba lựa chọn thiết kế có chủ đích:

1. **Tách căn cứ truy cập và căn cứ lưu.** A-ACCESS-v2 giải thích vì sao cung cấp được nhóm trường, còn LOG-24 tính tuổi của L-1. Kéo dài hoặc kết thúc một trong hai không tự thay điều kiện của bên còn lại.
2. **Giữ hạn thông thường cạnh trạng thái tạm giữ.** Chuyên viên nhìn được L-1 đã đủ hạn nhưng chưa được xử lý, và biết đúng H-118 cần rà soát; không dùng một ngày xóa giả để che việc giữ.
3. **Chia kết luận theo chủ thể và lớp dữ liệu.** A chỉ ký xác nhận phần mình kiểm soát, điểm chính thức không bị xóa theo hạn log, còn việc nhận không bị biến thành bằng chứng đã đọc tại B. Nhờ vậy yêu cầu kiểm tra về sau không được hứa quá phạm vi còn quan sát.

**Các nhánh ngoại lệ:** Nếu xuất hiện H-204 còn hiệu lực trên L-1, giữ L-1 dù H-118 đã kết thúc. Nếu xóa kho chính thành công nhưng một chỉ mục thuộc phạm vi còn dữ liệu, ghi xử lý một phần và tiếp tục theo dõi thay vì đóng phiếu. Nếu thiếu thời điểm nguồn đáng tin cậy, chuyển xác minh mốc tính và người chịu trách nhiệm; không lấy ngày kho tập trung nhận làm mốc thay thế.

### 10.4. Mở rộng sang các tình huống đào tạo khác

| Tình huống | Điều phải liên kết đúng | Log truy cập không thay thế được |
|---|---|---|
| Kiểm tra tiên quyết | Chương trình áp dụng cho khóa, học phần, kết quả đủ điều kiện | Quyết định đáp ứng tiên quyết và căn cứ học vụ |
| Trùng lịch | Lần đăng ký, lớp học phần, kỳ học, phiên bản lịch | Kết quả kiểm tra xung đột theo quy tắc được áp dụng |
| Tranh suất cuối | Từng yêu cầu đăng ký và quyết định nhận/từ chối | Cơ chế cấp suất, kết quả chốt đăng ký |
| Danh sách chờ | Yêu cầu vào hàng chờ, lần mời, phản hồi, lần đăng ký tạo sau đó | Thứ tự và quy tắc chuyển từ chờ sang đăng ký |
| Học lại | Lần đăng ký mới và kết quả cũ được tham chiếu | Chính sách tính điểm/tín chỉ cho khóa tương ứng |
| Phúc khảo | Lần thi, hồ sơ phúc khảo, quyết định điều chỉnh | Lịch sử chấm và phê duyệt thay đổi điểm |
| Công nhận tín chỉ | Nguồn kết quả, chương trình đích, quyết định đối sánh | Quyết định công nhận của cơ sở nhận |

Các sự kiện nghiệp vụ trên có thể có thời hạn riêng. Không buộc tất cả theo LOG-24 chỉ vì đều được thể hiện trong màn hình lịch sử.

## 11. Yêu cầu kiểm chứng được và các ca nghiệm thu

### 11.1. Một số quy tắc nghiệp vụ mẫu

1. Mỗi quyết định truy cập hồ sơ đào tạo phải có cơ sở sở hữu, phạm vi dữ liệu và phiên bản căn cứ truy cập; thiếu căn cứ thì xử lý theo chính sách lỗi đã phê duyệt.
2. Mỗi hành động xuất phải phân biệt yêu cầu tạo, kết quả tạo, cấp khả năng tải và tải thực tế nếu hệ thống quan sát được.
3. Không cho xóa đối tượng thuộc một yêu cầu giữ còn hiệu lực.
4. Không tính hạn khi thiếu mốc bắt đầu đáng tin cậy hoặc chưa xác định được quy tắc; phải có người chịu trách nhiệm giải quyết.
5. Việc đổi chính sách không sửa ngầm căn cứ của sự kiện cũ.
6. Báo cáo lịch sử phải nêu phạm vi thời gian còn dữ liệu và các khoảng thiếu đã biết.
7. Việc hết hạn tại A không tự chứng minh bản sao ở B đã bị xóa. Cần quy định trách nhiệm, thông báo và xác nhận của từng bên.
8. Khi khôi phục bản sao lưu, phải áp dụng lại các quyết định xóa/hạn chế còn hiệu lực trước khi mở dữ liệu cho sử dụng bình thường; không để bản khôi phục vô tình làm dữ liệu đã xử lý xuất hiện lại.

### 11.2. Bảng ca kiểm thử nghiệp vụ

| Ca | Dữ kiện chính | Kết quả mong đợi |
|---|---|---|
| Từ chối xem điểm | Nhân viên thu phí chỉ có mục đích đối soát công nợ | Không trả điểm; có sự kiện từ chối với lý do phù hợp, không kèm điểm trong lỗi |
| Xuất bất đồng bộ | Yêu cầu được nhận nhưng tạo tệp thất bại | Không báo “đã tải”; ghi riêng thất bại tạo tệp |
| Tải từ bộ nhớ đệm | Người có quyền mở lại kết quả đã lưu đệm | Có dấu vết cung cấp trong phạm vi chính sách; không bỏ qua do không truy vấn nguồn |
| Sự kiện chuyển lại | Cùng mã sự kiện nguồn được gửi lại hai lần | Không đếm thành hai hành động truy cập độc lập |
| Hai lần tải thật | Hai lần tải có dấu vết hành động riêng | Giữ được cả hai, không gộp bằng mã hồ sơ |
| Chính sách đổi | Phiên bản mới chưa có điều khoản chuyển dữ liệu cũ | Không tự tính lại hạn cũ |
| Đến hạn khi có giữ | LOG-24 đã đủ hạn, H-118 còn hiệu lực | Không xóa; thể hiện căn cứ chặn và lịch xem xét |
| Gỡ giữ sau đủ hạn | Không còn yêu cầu giữ khác | Đánh giá đủ điều kiện xử lý; không khởi động lại 24 tháng |
| Liên thông thiếu log B | A có sự kiện cung cấp, B chỉ có xác nhận nhận | Không kết luận cán bộ cụ thể đã mở |
| Khôi phục bản sao | Bản sao cũ chứa đối tượng đã bị xóa hợp lệ | Kiểm tra và áp dụng quyết định vòng đời trước khi cấp quyền truy cập lại |
| Xóa một phần thất bại | Đã xóa tệp, còn chỉ mục hoặc bản sao thuộc phạm vi xử lý | Không báo hoàn tất toàn phần; theo dõi phần còn lại |
| Xem log trái phạm vi | Cán bộ khảo thí tra hồ sơ kỳ khác ngoài vụ việc | Bị từ chối theo chính sách và có dấu vết tương ứng |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng một hạn xóa cho toàn bộ “hồ sơ sinh viên” | Tệp tạm, điểm chính thức và lịch sử truy cập có mục đích khác nhau; có thể xóa sai căn cứ học vụ | Gắn từng đối tượng với lớp dữ liệu, chủ quản và quy tắc riêng; loại chưa có quy tắc phải chờ xác định |
| Lấy ngày kho tập trung nhận log làm mốc LOG-24 | Sự kiện đến muộn được giữ sai lâu hơn và trình tự bị hiểu nhầm | Giữ thời gian nguồn cùng thời gian tiếp nhận; tính theo mốc được A-DATA-v3 chỉ định, thiếu mốc thì xác minh |
| Nói cán bộ B đã đọc vì A gửi thành công | Biên nhận dịch vụ chỉ chứng minh cung cấp/tiếp nhận, không chứng minh hành động của người cụ thể | Tách kết luận đã gửi, đã nhận và đã mở; yêu cầu bằng chứng B cho điều A không quan sát |
| Xóa ngay khi đến hạn dù có yêu cầu giữ | Bỏ mất dấu vết đang cần cho phúc khảo hoặc kiểm tra có căn cứ | Kiểm mọi yêu cầu giữ đúng phạm vi trước hành động; chỉ xét tiếp khi mọi căn cứ giữ đã kết thúc hợp lệ |
| Khởi động lại 24 tháng sau mỗi lần gỡ giữ | Nhầm chặn xử lý với dừng đồng hồ, khiến dữ liệu bị giữ quá quy tắc | Giữ mốc hết hạn thông thường; gỡ giữ chỉ mở bước đánh giá theo cơ chế đã được phê duyệt |
| Báo đã xóa khi liên kết tải hết hạn | Người dùng không tải được nhưng tệp hoặc chỉ mục vẫn tồn tại; bằng chứng hoàn tất sai | Kiểm tra từng vị trí thuộc phạm vi, ghi xử lý một phần và người phụ trách, chỉ đóng phần có chứng cứ |
| Ghi cả điểm, chứng từ và khóa tải trong log chung | Dấu vết tạo thêm bản sao dữ liệu nhạy cảm, vượt nhu cầu truy vết | Giữ mã tham chiếu/nhóm trường và kết quả tối thiểu; bảo vệ bảng kê riêng, không ghi bí mật vào lỗi hoặc log |

## Bài thực hành

Mỗi bài là một nhánh độc lập, không cộng dồn dữ kiện. Các thời hạn đều là giả định của A-DATA-v3 trừ phần chuyển chính sách được nêu riêng.

### Phạm vi dữ kiện

Tiếp tục dùng cơ sở A và A-DATA-v3 ở mục 7; không suy thêm thời hạn cho các loại hồ sơ chưa có quy tắc.

### Bài 1. Bản xuất và lịch sử truy cập

Tệp E-57 cho CN-57 sẵn sàng lúc 10:00 ngày 05/11/2030. Cán bộ được phép tải lúc 14:00 cùng ngày. Hệ thống ghi nhận sự kiện tải L-2 bền vững tại nguồn cũng lúc 14:00. Không có yêu cầu giữ. Ngày 06/12/2030, kiểm tra thấy liên kết tải đã bị thu hồi nhưng tệp vẫn còn trong vùng tạm của A.

Hãy xác định:
1. Mốc đủ hạn của E-57 và L-2.
2. Có được báo đã xử lý xong E-57 không?
3. Việc E-57 hết hạn có khiến L-2 và hồ sơ CN-57 cùng bị xóa không?
4. Bằng chứng nào cần bổ sung để đóng việc xử lý E-57?

### Bài 2. Yêu cầu giữ chồng lấn

L-1 có hạn thông thường lúc 09:00 ngày 02/09/2032. H-118 kết thúc ngày 20/10/2032 như mục 10, nhưng có thêm H-204 được phê duyệt trước đó, cũng bao gồm L-1 và vẫn còn hiệu lực. Chính sách không quy định tạm dừng đồng hồ tính hạn.

Hãy xác định:
1. L-1 có được xóa khi H-118 kết thúc không?
2. Trạng thái nào phải thể hiện cho cán bộ kiểm tra?
3. Ngày kết thúc H-118 có trở thành mốc bắt đầu mới của LOG-24 không?

### Bài 3. Chuyển chính sách và log đến muộn

Nhánh độc lập tại A: L-301 được nguồn ghi bền vững lúc 09:00 ngày 15/12/2030, kho tập trung nhận ngày 20/12/2030; áp dụng A-DATA-v3 / LOG-24. A-DATA-v4 được duyệt với LOG-12, lưu 12 tháng lịch, **chỉ áp dụng cho log được nguồn ghi từ 00:00 ngày 01/01/2031**, không tính lại dữ liệu cũ. L-302 được nguồn ghi lúc 09:00 ngày 15/01/2031. Cả hai dùng UTC+07:00 và không có giữ.

Yêu cầu: lập bảng mã log, căn cứ, mốc tính và mốc đủ hạn; giải thích vì sao không đổi hạn L-301 theo bản mới hoặc theo ngày 20/12. Xét thêm ca độc lập L-303 không có thời điểm nguồn đáng tin cậy: nêu trạng thái, người cần xử lý và dữ kiện phải bổ sung trước tính hạn, không tự đặt ngày xóa.

### Bài 4. Thiết kế nghiệm thu xử lý hết hạn và bản khôi phục

Nhánh độc lập: E-401 thuộc EXPORT-30, sẵn sàng lúc 08:00 ngày 01/03/2031; L-401 thuộc LOG-24, được nguồn ghi lúc 09:00 cùng ngày. Tại 02/04/2031, không còn giữ; A đã phê duyệt xử lý E-401. Liên kết đã thu hồi và tệp chính đã xóa, nhưng còn bản sao E-401 trong vùng tạm do A quản lý. B đã nhận bản xuất trước đó, chưa xác nhận xử lý bản bên B. LOG-24 của L-401 không thay đổi. A-DATA-v3 yêu cầu quyết định vòng đời có hiệu lực phải được áp dụng trước khi đưa bản khôi phục trở lại sử dụng.

Yêu cầu: tính riêng hai mốc đủ hạn; lập kết luận hiện tại và phạm vi chưa xác nhận; thiết kế ít nhất ba tiêu chí Given–When–Then cho bản tạm còn sót, khôi phục sao lưu và xác nhận bên B. Nêu dấu vết tối thiểu cần giữ mà không sao chép toàn bộ tệp vào bằng chứng xử lý.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.**

- E-57 đủ hạn lúc 10:00 ngày 05/12/2030. L-2 đủ hạn lúc 14:00 ngày 05/11/2032.
- Chưa thể báo hoàn tất: khả năng tải đã bị thu hồi nhưng tệp thuộc phạm vi EXPORT-30 vẫn còn. Phải ghi trạng thái xử lý một phần, xác định người chịu trách nhiệm và hoàn tất phần còn lại.
- L-2 theo LOG-24 nên không bị xóa cùng E-57. CN-57 thuộc hồ sơ nghiệp vụ riêng; chưa có quy tắc của loại đó thì không được suy hạn từ bản xuất.
- Cần kết quả xử lý tệp thực tế và xác nhận các vị trí thuộc phạm vi do A quản lý đã được xử lý, kèm thời gian và căn cứ. Không dùng thông báo “liên kết hết hạn” làm bằng chứng duy nhất. Với bản đã cung cấp cho B, chỉ báo điều gì có bằng chứng từ B hoặc được xác định rõ là chưa xác nhận.

**Bài 2.**

- Chưa được xóa L-1 vì H-204 vẫn còn hiệu lực.
- Trạng thái cần thể hiện đã đủ hạn thông thường, đang bị giữ bởi H-204, H-118 đã kết thúc, cùng trách nhiệm và điều kiện xem xét tiếp.
- Không bắt đầu lại LOG-24 từ ngày kết thúc H-118. Sau khi mọi yêu cầu giữ liên quan kết thúc, đánh giá theo quy tắc và hướng dẫn chuyển tiếp được phê duyệt.

**Bài 3.** L-301 giữ A-DATA-v3 / LOG-24, mốc nguồn 15/12/2030 09:00, đủ hạn 15/12/2032 09:00. L-302 dùng A-DATA-v4 / LOG-12 vì mốc nguồn nằm sau thời điểm chuyển, đủ hạn 15/01/2032 09:00. Quy tắc mới đã loại dữ liệu cũ khỏi phạm vi chuyển nên không rút L-301 còn 12 tháng; nhận muộn ngày 20/12 cũng không thay mốc nguồn. L-303 chờ xác minh mốc, chưa tính được hạn; giao đơn vị sở hữu nguồn xác nhận thời điểm bền vững và căn cứ chính sách được người phụ trách chấp thuận. Không coi chưa tính được hạn là quyền giữ vô hạn, phải có đầu mối và lịch xử lý.

**Bài 4.** E-401 đủ hạn 31/03/2031 08:00 vì EXPORT-30 dùng 30 ngày, mỗi ngày 24 giờ; L-401 đủ hạn 01/03/2033 09:00 theo 24 tháng lịch. Hiện E-401 mới xử lý một phần ở A, chưa hoàn tất vì vùng tạm còn bản thuộc phạm vi; chưa được xác nhận phần B. L-401 vẫn được lưu theo quy tắc riêng, không xóa cùng tệp.

Ba tiêu chí mẫu:

1. **Given** tệp chính đã xóa nhưng vùng tạm còn E-401, **When** đối soát kết quả, **Then** giữ trạng thái xử lý một phần, ghi vị trí/người phụ trách và chỉ đóng phần A sau xác nhận bản tạm đã được xử lý theo phạm vi duyệt.
2. **Given** sao lưu chứa E-401 trước quyết định xử lý, **When** khôi phục, **Then** áp dụng lại quyết định vòng đời còn hiệu lực trước cho phép sử dụng, không vô tình cung cấp lại E-401 từ bản cũ; giữ bằng chứng kiểm tra và xử lý theo chính sách của A.
3. **Given** A hoàn tất phần được giao và B chưa xác nhận, **When** lập báo cáo liên thông, **Then** tách “A đã hoàn tất có bằng chứng” khỏi “B chưa xác nhận”, giao theo dõi B theo thỏa thuận; không tự báo xóa toàn bộ liên thông.

Bằng chứng tối thiểu gồm mã E-401, phạm vi vị trí được xử lý, A-DATA-v3 / EXPORT-30, quyết định duyệt, kết quả từng vị trí, thời điểm thực tế, người hoặc dịch vụ có trách nhiệm và trạng thái xác nhận của B. Chính bằng chứng có quyền và quy tắc lưu riêng; không giữ lại nội dung tệp đã xử lý trong trường ghi chú.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao log truy cập không thể thay lịch sử sửa điểm hoặc quyết định công nhận tín chỉ?
2. “A đã cung cấp cho B” và “một cán bộ B đã đọc” cần những bằng chứng khác nhau nào?
3. Tại sao thời gian nguồn ghi bền vững và thời gian kho tập trung tiếp nhận cần được giữ riêng?
4. Hết hạn của một bản xuất có làm log truy cập và điểm chính thức cùng hết hạn không?
5. Vì sao gỡ một yêu cầu giữ chưa chắc cho phép xóa và không tự tạo mốc lưu mới?
6. Chính sách “không sửa tùy tiện log” có đồng nghĩa phải giữ mọi log mãi mãi không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Log phản ánh hành động yêu cầu/cung cấp trong phạm vi quan sát; lịch sử sửa điểm và quyết định công nhận phản ánh căn cứ, nội dung và thẩm quyền học vụ. Cần liên kết mã nhưng không dùng log làm kết luận kết quả học tập.
2. A cần bằng chứng kết quả cung cấp, B cần bằng chứng nhận; hành động của cán bộ cần dấu vết người đó tại B theo phạm vi được xác minh. Không dùng biên nhận dịch vụ để gán một người đã mở.
3. Thời gian nguồn phục vụ trình tự và phép tính khi quy tắc chọn mốc đó, còn thời gian tiếp nhận thể hiện độ trễ và phạm vi hệ thống đã biết. Trộn hai mốc có thể làm sai hạn hoặc che khoảng thiếu.
4. Không. Mỗi lớp có đối tượng, mục đích và quy tắc riêng; thu hồi liên kết cũng chưa chứng minh tệp bị xóa. Phải đối chiếu đúng hạn và hành động của từng lớp.
5. Có thể còn giữ khác chồng phạm vi hoặc thiếu điều kiện xử lý. Trong A-DATA-v3, giữ chỉ chặn hành động, không dừng đồng hồ; do đó gỡ giữ mở bước kiểm tra chứ không cộng lại thời hạn.
6. Không. Bảo toàn trong thời gian phải giữ và xử lý đúng hạn đều là yêu cầu; khi đủ điều kiện, thực hiện hành động theo thẩm quyền với bằng chứng tối thiểu có vòng đời riêng. Không xóa sớm để che dấu vết, cũng không lấy tính toàn vẹn làm lý do giữ vô hạn.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Đã định danh cơ sở, hệ thống nguồn và đối tượng chi tiết, không chỉ ghi chung “hồ sơ sinh viên”.
- [ ] Đã phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi trong các liên kết.
- [ ] Đã tách lịch sử truy cập, lịch sử thay đổi nghiệp vụ và bằng chứng xử lý dữ liệu.
- [ ] Đã mô tả người dùng, tài khoản dịch vụ, đại diện, mục đích và phạm vi thực tế được cung cấp.
- [ ] Đã tách quyết định cho phép với kết quả cung cấp, tiếp nhận và tải/xem mà từng hệ thống quan sát được.
- [ ] Đã chỉ định phiên bản chính sách của từng cơ sở, quy tắc hiệu lực và chuyển tiếp.
- [ ] Đã xác định mốc tính, cách tính, múi giờ và hành động cuối vòng đời cho từng lớp dữ liệu.
- [ ] Đã có cách xử lý thiếu mốc, thiếu quy tắc, log đến muộn, log trùng và khoảng trống bằng chứng.
- [ ] Đã xác định giữ lại theo phạm vi, giữ chồng lấn và cách xử lý khi kết thúc giữ.
- [ ] Đã bao quát bản xuất, bộ nhớ đệm, chỉ mục, sao lưu và bản sao ở bên nhận theo ranh giới trách nhiệm.
- [ ] Đã hạn chế dữ liệu trong log và quyền tra cứu/xuất log.
- [ ] Đã phân biệt đủ hạn, được phép xử lý, xử lý một phần và hoàn tất có bằng chứng.

**Điểm cốt lõi:** Một lịch sử đáng tin phải chỉ ra ai đã làm gì với đúng đối tượng, trong phạm vi quan sát được và theo căn cứ nào. Một thời hạn lưu đáng tin phải chỉ ra vì sao đối tượng còn tồn tại hoặc đã được xử lý. Cả hai phải gắn với cơ sở đào tạo, phiên bản chính sách và vòng đời nghiệp vụ cụ thể, không dựa vào một con số dùng chung cho mọi hồ sơ.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ phân tích dấu vết và kiểm soát vòng đời, không đặt thời hạn lưu pháp lý cho hồ sơ giáo dục Việt Nam. A-DATA-v3, A-DATA-v4 và các mốc trong bài là giả định; khi áp dụng phải đối chiếu loại hồ sơ, quy định hiện hành, phiên bản chính sách và thẩm quyền của đúng cơ sở.

1. **NIST SP 800-92, Guide to Computer Security Log Management.** Tra cách tổ chức trách nhiệm, thu thập và quản lý log để xây quy trình đối soát nguồn, phạm vi và thời hạn được phê duyệt; dùng như hướng dẫn quản trị, không lấy một kỳ lưu mặc định thay chính sách cơ sở. [Hồ sơ xuất bản chính thức NIST](https://csrc.nist.gov/pubs/sp/800/92/final).
2. **NIST SP 800-53 Rev. 5, Security and Privacy Controls for Information Systems and Organizations.** Tra họ Audit and Accountability, đặc biệt nội dung lưu bản ghi kiểm toán và bảo vệ dấu vết; đối chiếu các bản cập nhật trong hồ sơ xuất bản trước dùng. Đây là danh mục kiểm soát tham khảo, không phải quy chế đào tạo hoặc thời hạn lưu bắt buộc cho mọi trường. [Hồ sơ chính thức NIST](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
3. **W3C, PROV-DM: The PROV Data Model.** Tra thực thể, hoạt động, chủ thể chịu trách nhiệm và quan hệ nguồn/phiên bản để mô hình hóa liên kết R-57, L-1, căn cứ giữ và kết quả xử lý. Mô hình nguồn gốc dữ liệu không tự chứng minh một người đã đọc hay một bản sao đã xóa. [Khuyến nghị W3C](https://www.w3.org/TR/prov-dm/).
