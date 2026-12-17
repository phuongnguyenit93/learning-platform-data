# Lập sổ rủi ro theo khả năng xảy ra, tác động và người chịu trách nhiệm

Khi phân tích chênh lệch và chuẩn bị To-Be, BA không chỉ ghi những gì cần thay đổi. Cần nhìn cả điều có thể làm thay đổi không đạt mục tiêu: quy tắc vẫn sai, dữ liệu mất lịch sử, việc giao nhận bị lặp hoặc nguồn lực không đủ phục vụ. Sổ rủi ro giúp biến những lo ngại đó thành nội dung có phạm vi, căn cứ, người theo dõi và hành động kiểm chứng.

Một sổ rủi ro hữu ích không chỉ gồm tên rủi ro và điểm cao/thấp. Nó cần cho biết điều kiện nào có thể dẫn tới sự kiện nào, tác động tới kết quả gì, vì sao đánh giá như vậy và ai chịu trách nhiệm làm rõ/xử lý. Mức rủi ro còn lại phải được xem lại khi có bằng chứng, không tự giảm vì công việc đã được đánh dấu hoàn tất.

Bài học sử dụng quy trình phân luồng phiếu giả lập. Thang đánh giá, vai trò theo dõi và mốc công việc bổ sung là giả định học tập, không phải chính sách quản trị rủi ro hoặc phân quyền thực tế của một tổ chức.

## 1. Phân biệt rủi ro, sự cố và giả định

| Loại nội dung | Ý nghĩa | Ví dụ |
|---|---|---|
| Rủi ro | Sự kiện chưa chắc chắn trong tương lai có thể ảnh hưởng mục tiêu | Quy tắc sai biên có thể tiếp tục phân sai các lượt 20 triệu trong kỳ tới |
| Sự cố/vấn đề đã xảy ra | Hành vi hoặc kết quả đã được quan sát | Một lượt 20 triệu đã bị đưa cho trưởng bộ phận |
| Giả định | Điều đang được dùng làm cơ sở nhưng cần xác nhận | Nguồn lực có đủ 60 phút/giờ cho loại việc |
| Phụ thuộc | Điều kiện hoặc đầu ra cần từ nơi khác | Cần nguồn dữ liệu chứng từ đã xác nhận trước khi hoàn thiện kiểm tra |
| Hành động xử lý | Công việc để giảm bất định hoặc tác động | Kiểm chứng biên, sửa cấu hình và đối chiếu phiên bản áp dụng |

Một sự cố có thể là bằng chứng cho rủi ro tái diễn. Cần quản lý việc khắc phục trường hợp đã xảy ra và kiểm soát tái diễn trong tương lai, không đổi tên sự cố thành rủi ro để trì hoãn xử lý.

“Thiếu dữ liệu” cũng cần viết rõ: dữ liệu nào đang thiếu, làm quyết định nào chưa đủ căn cứ và sự kiện bất lợi nào có thể phát sinh. Chỉ ghi “rủi ro dữ liệu” chưa đủ để hành động.

## 2. Viết rủi ro theo nguyên nhân, sự kiện và hậu quả

Một cấu trúc thực hành là:

> Do **điều kiện/nguyên nhân**, có khả năng **sự kiện** xảy ra trong **phạm vi/thời gian**, dẫn tới **hậu quả đối với mục tiêu**.

Ví dụ:

> Nếu bản triển khai tiếp tục dùng điều kiện cho trưởng bộ phận bao gồm cả mốc 20 triệu, các lượt đúng 20 triệu, hợp lệ và đủ chứng từ có thể tiếp tục được phân sai cấp trong kỳ tiếp theo, gây vi phạm phân luồng và công việc chuyển lại.

Câu này chỉ rõ điều gì cần kiểm tra và phạm vi nguy cơ. Nó không tự kết luận đã có phê duyệt hoặc thanh toán sai khi dữ liệu chỉ cho thấy phân công.

Một số cách viết cần sửa:

| Cách viết mơ hồ | Cách làm rõ |
|---|---|
| Người dùng sai | Thao tác nào có thể sai, trong điều kiện nào và kiểm soát nào cho phép đi qua? |
| Hệ thống lỗi | Thành phần/hành vi nào chưa đạt và hậu quả cụ thể là gì? |
| Không đủ thời gian | Nhu cầu, thời lượng và thời gian sẵn có nào làm thiếu năng lực? |
| Dữ liệu không tốt | Thiếu/trùng/sai thứ tự ở định danh hoặc mốc nào, ảnh hưởng phép đo nào? |
| Triển khai trễ | Phụ thuộc nào có thể chậm và mục tiêu/mốc nào bị ảnh hưởng? |

Nếu nguyên nhân mới là giả thuyết, ghi như vậy. Không dùng một câu rủi ro để khẳng định nguyên nhân chưa được kiểm chứng là sự thật.

## 3. Giữ ràng buộc nghiệp vụ ngoài phép bù trừ điểm

Quy tắc giả lập của bài:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, tiêu chí duyệt cuối cùng hoặc người có quyền chấp nhận rủi ro trong thực tế.

Không dùng điểm rủi ro thấp để cho phép một hành vi trái quy tắc đã biết. Ví dụ giảm hàng đợi bằng cách chuyển phiếu từ 20 triệu cho trưởng bộ phận không trở thành phù hợp chỉ vì nhóm chấm tác động thấp.

Tương tự, người được giao theo dõi rủi ro không tự có quyền bỏ qua chứng từ, sửa ngưỡng hoặc cấp quyền duyệt thay. Thẩm quyền quyết định cần được xác nhận theo cơ cấu thực tế.

## 4. Thiết kế cấu trúc sổ rủi ro

Một cấu trúc có thể gồm:

| Nhóm trường | Nội dung |
|---|---|
| Định danh/phạm vi | Mã, tên, quy trình/gap/yêu cầu liên quan, thời gian xem xét |
| Mô tả | Điều kiện, sự kiện có thể xảy ra và hậu quả |
| Bằng chứng | Dữ liệu, quan sát, kiểm chứng và phần chưa chắc chắn |
| Đánh giá hiện tại | Khả năng, tác động, mức ưu tiên và lý do |
| Kiểm soát đang có | Điều gì đã ngăn/phát hiện/khắc phục, hiệu lực đã được chứng minh đến đâu |
| Trách nhiệm | Người theo dõi rủi ro, người thực hiện từng hành động, thẩm quyền quyết định cần xác nhận |
| Kế hoạch | Hành động, mốc hoàn tất/xem lại, bằng chứng cần có |
| Dấu hiệu kích hoạt | Thông tin/sự kiện nào khiến phải phản ứng hoặc đánh giá lại |
| Rủi ro còn lại | Đánh giá sau khi kiểm soát thực sự có hiệu lực; phân biệt dự kiến với đã xác minh |
| Trạng thái/lịch sử | Đang đánh giá, đang xử lý, đang theo dõi, kết luận trong phạm vi và các lần cập nhật |

Không cần đưa tất cả vào một bảng quá rộng. Có thể dùng bảng tổng hợp và trang chi tiết cho từng rủi ro. Điều quan trọng là truy được từ mức ưu tiên tới căn cứ và hành động.

## 5. Đánh giá khả năng xảy ra mà không tạo xác suất giả

Khả năng phải gắn với sự kiện, điều kiện và khoảng thời gian. “Cao” cho nguy cơ một ca đúng 20 triệu tiếp tục dùng biểu thức sai khác với “cao” cho toàn bộ phiếu ở mọi số tiền.

Thang ba mức minh họa cho bài tập:

| Mức | Ý nghĩa làm việc |
|---|---|
| P1 — thấp | Cơ chế có thể xảy ra nhưng trong phạm vi xem xét chưa thấy điều kiện thường xuyên; còn kiểm soát có bằng chứng phù hợp |
| P2 — vừa | Có điều kiện hoặc dấu hiệu liên quan, nhưng mức lặp/độ bao phủ còn hạn chế hoặc bất định |
| P3 — cao | Cơ chế đã tái hiện hoặc điều kiện gây sự kiện đang hiện hữu rõ trong phạm vi và chưa được kiểm soát hiệu quả |
| Chưa đủ căn cứ | Không đủ dữ liệu để chấm đáng tin; cần hành động xác minh và người theo dõi |

Đây là thang quy ước, không phải P1=10%, P2=50%, P3=90%. Nếu muốn dùng xác suất số, phải có mô hình và căn cứ phù hợp. Không lấy một tỷ lệ sai từ tập nhỏ làm ngay xác suất tái diễn của mọi lượt tương lai.

Không mặc định dữ liệu ít thì rủi ro thấp. Một nguy cơ chưa rõ cần được quản lý bất định, không bị biến thành điểm 0. Có thể ghi đánh giá tạm thời kèm lý do hoặc giữ chưa chấm, miễn có hành động và mốc xem lại rõ.

## 6. Đánh giá tác động theo hậu quả có căn cứ

Tác động nên xem kết quả nghiệp vụ, làm lại, thời gian, dữ liệu và khả năng vận hành trong phạm vi thực tế. Không cần tưởng tượng hậu quả lớn nhất không có căn cứ chỉ để điểm cao.

Thang ba mức minh họa:

| Mức | Ý nghĩa làm việc |
|---|---|
| I1 — hạn chế | Ảnh hưởng cục bộ, có thể xử lý trong phạm vi nhỏ và chưa làm sai điều kiện nghiệp vụ bắt buộc |
| I2 — đáng kể | Tạo tồn việc/làm lại, giảm khả năng đo hoặc ảnh hưởng nhiều trường hợp trong phạm vi |
| I3 — lớn trong phạm vi | Có thể làm sai quy tắc bắt buộc hoặc gây hậu quả nghiêm trọng đối với mục tiêu đang đánh giá |

Các mô tả cần được thống nhất theo tình huống; không tự coi đây là chính sách phân loại toàn tổ chức. Nếu có nhiều chiều tác động, ghi từng chiều hoặc lý do chọn mức đại diện để người khác kiểm tra được.

Ví dụ phân sai cấp là vi phạm quy tắc của bài. Nhưng nếu chỉ có bằng chứng phân công, chưa được ghi hậu quả “đã chi sai tiền” như một sự kiện đã xác nhận.

## 7. Dùng ma trận để ưu tiên, không coi điểm là giá trị tiền

Trong bài tập, dùng điểm minh họa P×I:

| Khả năng \ Tác động | I1 | I2 | I3 |
|---|---:|---:|---:|
| P1 | 1 | 2 | 3 |
| P2 | 2 | 4 | 6 |
| P3 | 3 | 6 | 9 |

Giả định nhóm học tập dùng 1–2 để theo dõi, 3–4 để có kế hoạch xử lý/xem lại và 6–9 để ưu tiên xử lý trước mốc thử nghiệm liên quan. Các dải này chỉ là quy ước của bài, không phải ngưỡng chấp nhận rủi ro thực tế.

Hai rủi ro cùng điểm 3 có thể rất khác nhau: P3/I1 và P1/I3 cần cách nhìn khác về hậu quả và kiểm soát. Không tự cho rằng điểm 6 nguy hiểm đúng gấp đôi điểm 3. Không cộng các điểm thành một “tổng tổn thất” hoặc nhân điểm P2 với một số tiền để tính thiệt hại kỳ vọng.

Thứ tự còn cần xét quy tắc bắt buộc, thời điểm phơi nhiễm, khả năng phát hiện, phụ thuộc và bằng chứng. Điểm hỗ trợ trao đổi, không thay thế các điều kiện đó.

## 8. Phân định người theo dõi, người hành động và người quyết định

| Trách nhiệm | Cần làm gì? | Không tự suy ra |
|---|---|---|
| Người chịu trách nhiệm theo dõi rủi ro | Giữ mô tả/căn cứ cập nhật, bảo đảm có hành động và đưa vấn đề tới nơi có thẩm quyền | Có quyền duyệt mọi thay đổi hoặc chấp nhận vi phạm |
| Người thực hiện hành động | Tạo đầu ra cụ thể, cung cấp bằng chứng hoàn tất | Tự đóng toàn bộ rủi ro chỉ vì tác vụ xong |
| Người quyết định chấp nhận/xử lý | Kết luận trong phạm vi thẩm quyền được xác nhận | Quyền này thuộc người chấm điểm hoặc người viết sổ |
| Người cung cấp bằng chứng | Cung cấp dữ liệu, xác nhận ý nghĩa và giới hạn | Bảo đảm mọi kết luận ngoài dữ liệu |

Một nhóm có nhiều người tham gia nhưng mỗi rủi ro nên có đầu mối theo dõi rõ, tránh ghi “tất cả cùng chịu trách nhiệm” mà không ai cập nhật. Khi chưa xác định được người cụ thể, cần ghi vai trò cần ánh xạ và mốc làm rõ; chưa thể gọi phân công đã hoàn tất.

Trong ví dụ tiếp theo, các tên vai trò là giả định thiết kế cho học tập: đầu mối quy tắc, đầu mối vận hành, đầu mối dữ liệu và đầu mối tích hợp. Chúng chỉ được giao điều phối rủi ro trong mô phỏng, không tự có quyền duyệt phiếu hoặc thay chính sách.

## 9. Sổ rủi ro giả lập cho thay đổi phân luồng

### 9.1. Bằng chứng nền

Một kỳ giả lập có mười lượt khác nhau:

- Hai lượt tiền không hợp lệ được chặn trước đi tiếp.
- Hai lượt tiền hợp lệ nhưng thiếu chứng từ; một lượt đã chọn cấp rồi mới trả.
- Sáu lượt hợp lệ, đủ chứng từ có phân công đầu tiên; hai lượt đúng 20 triệu bị đưa tới trưởng bộ phận.
- Bốn trong sáu lượt đủ điều kiện đã bắt đầu ở người nhận lần đầu, có chờ 5, 15, 20 và 40 phút.
- Hai lượt còn chưa bắt đầu tại mốc chốt có tuổi chờ 30 và 80 phút.

Nguồn được giả định đầy đủ cho các nhận định này, cùng cơ sở thời gian và liên kết đúng lần phân công. Giả định kiểm tra cùng phiên bản đang áp dụng đã xác nhận biểu thức trưởng bộ phận gồm `<= 20.000.000`, tái hiện sai đúng mốc. Chưa có dữ liệu để tính mọi trường hợp tới khi đúng cấp bắt đầu sau chuyển lại.

Một kế hoạch chuyển đổi đang được thảo luận có phần đưa dữ liệu sang cách lưu mới; việc giữ lịch sử lần đầu chưa được kiểm chứng. Đường giao việc mới cũng chưa kiểm chứng hành vi khi cùng thông điệp được gửi lại. Hai nội dung này là nguy cơ trong kế hoạch, chưa phải sự cố đã xảy ra.

### 9.2. Mô tả và đánh giá hiện tại

| Mã | Rủi ro tương lai | Bằng chứng/lý do | P | I | Điểm |
|---|---|---|---:|---:|---:|
| R1 | Các lượt đúng 20 triệu tiếp tục dùng biểu thức hiện tại có thể phân sai trưởng bộ phận, tạo vi phạm và chuyển lại | Sai đã xảy ra; cơ chế sai biên đã tái hiện, chưa sửa trong phạm vi mô phỏng | 3 | 3 | 9 |
| R2 | Lượt thiếu chứng từ có thể tiếp tục được chọn cấp trước khi trả nếu đường đi sớm còn tồn tại | Một trong hai lượt thiếu đã đi sai thứ tự; cần kiểm tra toàn bộ đường vào | 2 | 3 | 6 |
| R3 | Chuyển dữ liệu chỉ giữ bản cuối có thể mất lịch sử phân công/trạng thái, làm sai đo lần đầu và việc còn mở | Kế hoạch lưu mới chưa chứng minh giữ được các mốc/lịch sử cần thiết | 2 | 2 | 4 |
| R4 | Gửi lại cùng thông điệp giao việc có thể tạo tác động lặp nếu chưa có cơ chế định danh/xử lý phù hợp | Chưa có ca kiểm chứng đường mới; chưa đủ căn cứ chấm khả năng | Chưa chấm | 2 | Chưa chấm |
| R5 | Nhu cầu đúng cấp có thể vượt thời gian phục vụ, làm tồn và tuổi chờ tăng sau thay đổi | Có lượt còn chờ; tải và lịch sẵn có chưa được xác minh đủ | 2 | 2 | 4 |

R1 có P3 trong phạm vi các lượt đúng 20 triệu tiếp tục dùng cơ chế sai đã xác nhận, không có nghĩa mọi phiếu có xác suất sai như nhau. R2/R5 có mức tạm thời dựa vào bằng chứng hạn chế; cần cập nhật khi kiểm chứng. R4 không bị coi là thấp chỉ vì chưa chấm.

Các trường hợp đã phân sai/chọn sớm ở kỳ nền vẫn cần được quản lý như vấn đề đã xảy ra. Sổ này theo dõi nguy cơ tái diễn hoặc phát sinh trong chuyển đổi, không thay thế việc xử lý các trường hợp đó.

### 9.3. Người theo dõi và kế hoạch

| Mã | Đầu mối theo dõi giả lập | Hành động xử lý/giảm bất định | Mốc xem lại trong mô phỏng | Bằng chứng cần có |
|---|---|---|---|---|
| R1 | Đầu mối quy tắc | Sửa biên; kiểm chứng 19.999.999/20.000.000/20.000.001 sau khi đủ điều kiện; đối chiếu phiên bản áp dụng | Trước thử nghiệm bản sửa | Kết quả đúng cấp và dấu vết phiên bản |
| R2 | Đầu mối vận hành | Xác định đường cho chọn sớm; chặn trước khi đủ chứng từ; kiểm chứng tiền sai, thiếu và chưa xác minh | Trước thử nghiệm luồng tương ứng | Không có chọn cấp trước trả thiếu; mọi đường trong phạm vi được kiểm chứng |
| R3 | Đầu mối dữ liệu | Xác định định danh/lịch sử cần giữ; chạy chuyển dữ liệu mẫu và đối soát trước/sau | Trước quyết định dùng cách lưu mới | Không mất lần đầu, trạng thái mở và mốc; số lượng/trạng thái giải thích được |
| R4 | Đầu mối tích hợp | Làm rõ khóa thông điệp/lượt/lần giao; thử gửi lại và cùng khóa khác nội dung | Trước kích hoạt đường giao mới | Hành vi có căn cứ, không tạo tác động ngoài ý muốn, giữ dấu đối soát |
| R5 | Đầu mối vận hành | Đo nhu cầu theo nhánh, thời lượng và thời gian sẵn có; kiểm tra nguồn lực chia sẻ | Khi có dữ liệu đại diện cho kỳ thử nghiệm | Ước lượng tải/năng lực, tồn và tuổi chờ cùng định nghĩa |

Các mốc là điểm kiểm tra trong bài tập, không phải ngày cam kết hoặc SLA. Khi áp dụng thực tế, cần ánh xạ người cụ thể và thẩm quyền quyết định theo tổ chức.

Hành động có thể do các vai trò thực hiện khác với đầu mối theo dõi, nhưng phải được giao rõ. Ví dụ đầu mối quy tắc điều phối R1, còn người cấu hình và người kiểm chứng cung cấp đầu ra tương ứng; không vì vậy mà người cấu hình tự có quyền duyệt phiếu.

## 10. Chọn cách xử lý phù hợp với nguyên nhân

Có thể tránh điều kiện gây rủi ro, giảm khả năng/tác động, phối hợp chia sẻ hành động với bên liên quan hoặc theo dõi/chấp nhận trong phạm vi quyền đã xác nhận. Không phải mọi rủi ro đều có cùng cách xử lý.

Trong ví dụ:

- R1/R2 cần đưa hành vi về đúng quy tắc, không chỉ viết một ghi chú theo dõi.
- R3 cần bằng chứng chuyển dữ liệu và đối soát, không chỉ một lời khẳng định “dữ liệu đã sao chép”.
- R4 cần làm rõ định danh và hành vi lặp, không chỉ thêm một mũi tên message trên BPMN.
- R5 cần kiểm tra tải/năng lực, không dùng nhắc việc để thay phút phục vụ hoặc chuyển trái cấp.

Nếu dữ liệu chưa rõ, một hành động khảo sát có thể là xử lý đúng trước khi quyết định giải pháp lớn. Nhưng phải có đầu ra và mốc xem lại để tránh rủi ro bị treo vô hạn ở trạng thái “cần nghiên cứu”.

### Hai ví dụ độc lập về thông điệp

**Hoàn tiền:** đơn hàng 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu không kiểm soát tác động lặp, có nguy cơ thực hiện thêm 200.000 đồng cho cùng yêu cầu. Giả định hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác, tổng hoàn đúng là 500.000 đồng, còn 400.000 đồng. Số tiền tác động tiềm năng không phải xác suất và không được nhân với điểm P1/P2/P3 như một tỷ lệ để tính tổn thất kỳ vọng.

**API giao hàng:** sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn + mã sự kiện. Nguy cơ là áp dụng trùng, ghép nhầm vận đơn hoặc coi bản tin đến muộn là trạng thái mới nhất. Cùng cặp khóa khác nội dung cần đối soát; thiếu bản tin chưa chứng minh hoạt động nghiệp vụ không xảy ra. Các ví dụ này độc lập với số liệu phân luồng, không cộng vào cùng mẫu số rủi ro vận hành phiếu.

## 11. Theo dõi dấu hiệu và rủi ro còn lại

### Dấu hiệu cần xem lại

Có thể gồm:

- Phát hiện một lần phân sai cấp hoặc chọn cấp trước điều kiện.
- Đường tiếp nhận, phiên bản quy tắc hoặc cấu hình thay đổi.
- Chênh lệch không giải thích được khi chuyển dữ liệu.
- Thông điệp cùng khóa tạo tác động lần hai hoặc có nội dung bất nhất.
- Nhu cầu/tồn tăng so với năng lực đã xác minh.
- Mất mốc thời gian hoặc tăng số trường hợp chưa đủ dữ liệu.

Dấu hiệu cần phù hợp rủi ro và hành động được phép. Không tự đặt một hạn 24 giờ hoặc quyền chuyển cấp trong lúc viết sổ.

### Đánh giá còn lại phải dựa vào kiểm soát có hiệu lực

Giả sử R1 được sửa đúng, các ca biên trong phạm vi đều đạt và xác nhận bản sửa đang được dùng. Có thể đề xuất giảm khả năng từ P3 xuống P1 trong phạm vi ấy; tác động nếu sự kiện vẫn xảy ra vẫn có thể là I3. Điểm còn lại minh họa là 1×3 = 3.

Đây là đánh giá cần được xác nhận theo bằng chứng và tiếp tục theo dõi, không có nghĩa sai cấp đã trở thành chấp nhận được hoặc xác suất bằng 0. Nếu chỉ có kế hoạch sửa, mức thấp mới là **dự kiến sau xử lý**, chưa phải rủi ro còn lại đã kiểm chứng.

Một lần kiểm thử đạt hoặc một kỳ ít lỗi không đủ tự đóng rủi ro cho mọi đường vào. Ngược lại, khi phạm vi hoặc điều kiện phơi nhiễm thực sự kết thúc, có thể kết luận trong phạm vi đó và giữ lý do/lịch sử. Nếu điều kiện trở lại, cần xem lại trạng thái.

## 12. Chỉ số giúp cập nhật sổ rủi ro

Từ dữ liệu nền của phần 9:

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên.

Có hai sai trên sáu lượt, nên tỷ lệ 2/6, xấp xỉ 33,33%. Hai lượt tiền sai và hai lượt thiếu không thuộc mẫu số này. Việc chọn sớm ở nhóm thiếu là phát hiện riêng, không bị bỏ qua vì ngoài mẫu số sai cấp.

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu − lúc phân công lần đầu.

Bốn chờ hoàn tất là 5, 15, 20, 40 phút, trung bình (5+15+20+40)/4 = 20 phút. Hai tuổi chờ mở là 30 và 80 phút, báo riêng tại mốc chốt. Không đặt bằng 0 hoặc đưa vào trung bình như thời gian hoàn tất.

Chưa có SLA để gọi 80 phút là vi phạm thời hạn. Nó là dấu hiệu cần xem tải, giao nhận, lịch sẵn có và trạng thái. Chưa có dữ liệu đầy đủ để đo mọi lượt tới lúc đúng cấp bắt đầu sau chuyển lại.

Các số trên là bằng chứng trong tập giả lập, không tự là xác suất tái diễn của từng rủi ro. Khi cập nhật sổ, cần xét cơ chế, độ bao phủ, thay đổi kiểm soát và điều kiện vận hành, không chỉ thay điểm theo một phần trăm.

## 13. Bài thực hành

### Đề bài

Dùng sổ giả lập và quy tắc của bài. Thực hiện:

1. Phân biệt vấn đề đã xảy ra, nguy cơ tái diễn và giả định trong R1/R5.
2. Viết lại rủi ro “người dùng có thể làm sai” thành nguyên nhân/điều kiện, sự kiện và hậu quả có phạm vi.
3. Giải thích P3 của R1 áp dụng cho phạm vi nào và vì sao không lấy ngay 2/6 làm xác suất tương lai chung.
4. Tính điểm của R1–R3/R5; giải thích cách quản lý R4 chưa có điểm mà vẫn có người chịu trách nhiệm.
5. Với R2, nêu kiểm soát ngăn ngừa, ca kiểm chứng và bằng chứng cho việc không chọn cấp trước trả bổ sung.
6. Với R3, nêu những dữ liệu/lịch sử phải đối soát khi chuyển, đặc biệt trường hợp đang mở hoặc đã sửa sau phân sai.
7. Giải thích sự khác nhau giữa người theo dõi rủi ro, người thực hiện hành động và người có quyền quyết định chấp nhận.
8. Tính sai cấp và chờ nền, báo hai trường hợp còn mở. Có thể kết luận đã có duyệt/chi sai tiền từ dữ liệu này không?
9. Nếu R1 chỉ mới lên kế hoạch sửa nhưng chưa kiểm chứng, có được thay điểm hiện tại bằng điểm còn lại dự kiến 3 không?
10. Nêu dữ liệu cần để đánh giá lại R5 mà không chuyển trái quyền duyệt.

### Gợi ý tự đối chiếu

**Phân loại.** Hai lượt 20 triệu phân sai là vấn đề đã xảy ra. Các lượt tương lai tiếp tục dùng cơ chế sai là rủi ro tái diễn. Với R5, có lượt đang chờ là quan sát; việc tải vượt phút phục vụ là giả thuyết cần nhu cầu, thời lượng và thời gian sẵn có để kiểm chứng.

**Mô tả.** Có thể viết: khi điều kiện chứng từ chưa được chặn trên một đường tiếp nhận, lượt tiền hợp lệ nhưng thiếu hồ sơ có thể được chọn cấp trước khi trả, dẫn tới vi phạm thứ tự và làm lại. Không kết luận do cá nhân thiếu cẩn thận khi chưa có bằng chứng cơ chế.

**Khả năng và điểm.** R1: 3×3=9; R2: 2×3=6; R3/R5: 2×2=4. P3 của R1 gắn với ca đúng 20 triệu tiếp tục dùng biểu thức sai đã tái hiện. Tỷ lệ 2/6 là số đo tập quan sát, chưa là mô hình xác suất tương lai. R4 vẫn cần đầu mối, hành động làm rõ khóa/hành vi lặp và mốc trước kích hoạt đường mới; chưa chấm không có nghĩa không xử lý.

**Kiểm soát.** R2 cần tiền hợp lệ trước, chứng từ đủ trước chọn cấp; ca 25 triệu thiếu phải trả mà không có lựa chọn cấp trước đó. Chỉ nhìn trạng thái cuối chưa đủ. R3 cần giữ mã lượt/lần phân công, cấp đầu tiên và sửa sau, mốc, trạng thái mở và căn cứ dữ liệu/quy tắc phù hợp. Không sửa lịch sử thành đúng hoặc tự đóng việc đang chờ.

**Trách nhiệm.** Người theo dõi bảo đảm rủi ro có dữ liệu/hành động và được đưa tới đúng nơi quyết định. Người làm hành động tạo đầu ra. Quyền chấp nhận/xử lý phải được xác nhận, không tự thuộc người viết sổ. Trong bài, các vai trò chỉ là phân công giả lập để điều phối, không cấp quyền duyệt phiếu.

**Chỉ số và giới hạn.** Sai cấp 2/6 ≈ 33,33%; chờ hoàn tất trung bình 20 phút; tuổi chờ mở 30/80 phút báo riêng. Dữ liệu phân công/bắt đầu chưa chứng minh ai đã duyệt cuối cùng hoặc đã chi sai tiền. Chưa có SLA hoặc mốc tới đúng cấp sau mọi lần chuyển lại để kết luận thêm.

**Rủi ro còn lại.** Khi mới có kế hoạch sửa, mức 3 là dự kiến nếu kiểm soát đạt, không thay mức hiện tại như đã kiểm chứng. Cần kết quả ca biên, phiên bản thực dùng và theo dõi trong phạm vi phù hợp. R5 cần tải theo nhánh, thời gian phục vụ, lịch sẵn có, nguồn lực chia sẻ và tồn theo thời gian; không giải bằng cách chuyển phiếu từ 20 triệu cho trưởng bộ phận khi quy tắc chưa thay đổi hợp lệ.

## 14. Giữ sổ rủi ro như một phần của hồ sơ thay đổi

Sổ nên liên kết gap, yêu cầu, mô hình, ca kiểm chứng và hành động chuyển đổi. Khi có thay đổi phiên bản, dữ liệu, phạm vi hoặc bằng chứng mới, cập nhật mô tả/điểm/lý do và giữ lịch sử, thay vì chỉ thay màu ô.

Trước mỗi mốc liên quan, xem lại rủi ro nào còn phơi nhiễm, hành động nào chưa có bằng chứng, đầu mối nào chưa được ánh xạ và quyết định nào cần thẩm quyền thực tế. Một rủi ro điểm cao không tự được xử lý chỉ vì nhiều người đã đọc báo cáo; một rủi ro điểm thấp cũng không tự được chấp nhận.

Sổ rủi ro có ích khi giúp nhóm biết điều gì có thể làm mục tiêu không đạt, dựa vào đâu để ưu tiên và ai bảo đảm các bước tiếp theo xảy ra. Giữ rõ phạm vi, bằng chứng, trách nhiệm và rủi ro còn lại giúp BA đưa bất định vào quyết định thay đổi theo cách có thể kiểm tra lại.