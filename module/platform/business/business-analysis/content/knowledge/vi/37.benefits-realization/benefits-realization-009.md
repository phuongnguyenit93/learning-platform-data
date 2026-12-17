# Duy trì cải tiến liên tục khi sáng kiến đã kết thúc

## 1. Đóng sáng kiến không có nghĩa là đóng trách nhiệm về lợi ích

Một sáng kiến có thể đã bàn giao hệ thống, hoàn thành nghiệm thu và giải thể nhóm dự án, nhưng lợi ích vẫn có thể tăng, giảm hoặc biến mất trong vận hành. Quy trình bị bỏ qua, dữ liệu đo sai, khối lượng thay đổi, nhân sự mới chưa được hướng dẫn hoặc một thay đổi ở hệ thống liên quan đều có thể làm kết quả khác kỳ vọng.

Trong BUSINESS_ANALYSIS, công việc của BA không dừng ở việc chứng minh rằng tính năng đã được giao. BA còn giúp tổ chức chuyển từ **quản lý thay đổi có thời hạn** sang **quản lý kết quả thường xuyên**: ai chịu trách nhiệm, đo điều gì, phát hiện lệch bằng cách nào và khi nào cần điều chỉnh.

Bài này tập trung vào cơ chế duy trì cải tiến sau khi sáng kiến kết thúc. Nó không yêu cầu giữ nguyên nhóm dự án mãi mãi hay mở lại một dự án cho mọi lỗi nhỏ.

Sau bài học, bạn có thể:

- Phân biệt đóng dự án, bàn giao vận hành và kết thúc theo dõi một lợi ích.
- Thiết kế vòng phản hồi có chủ sở hữu, dữ liệu, nhịp xem xét và quyền quyết định rõ ràng.
- Chuyển phát hiện sau triển khai thành giả thuyết cải tiến và tiêu chí kiểm chứng.
- Đọc kết quả mà không nhầm tương quan với quan hệ nhân quả, thời gian chờ với thời gian lao động hoặc sản lượng với giá trị.
- Chuẩn bị một gói bàn giao đủ để người vận hành tiếp tục cải tiến khi BA không còn tham gia thường xuyên.

## 2. Phân biệt ba mốc thường bị gộp làm một

| Mốc | Câu hỏi cần trả lời | Điều chưa được mặc nhiên kết luận |
|---|---|---|
| Đóng sáng kiến | Phạm vi đã nghiệm thu, việc còn tồn đọng đã có nơi tiếp nhận chưa? | Lợi ích đã bền vững |
| Bàn giao vận hành | Người nhận có quyền, năng lực, dữ liệu và nguồn lực để duy trì kết quả không? | Chỉ cần gửi tài liệu là xong |
| Chuyển lợi ích sang quản lý thường xuyên | Chỉ số đã đủ ổn định và có cơ chế phát hiện suy giảm chưa? | Không bao giờ cần xem lại |

Ví dụ, việc tự động chọn cấp duyệt đã nghiệm thu theo các ca kiểm thử không đồng nghĩa tỷ lệ sai cấp trong vận hành bằng không. Cấu hình có thể bị đổi, người dùng có thể đi đường vòng hoặc dữ liệu đầu vào có thể khác môi trường kiểm thử.

Một lợi ích không còn cần báo cáo riêng ở cấp dự án vẫn có thể cần được theo dõi bằng chỉ số của bộ phận. **Dừng báo cáo dự án là chuyển cơ chế quản lý, không phải xóa trách nhiệm.**

## 3. Tình huống xuyên suốt: duyệt phiếu đề nghị chi

Một doanh nghiệp đã kết thúc sáng kiến cải tiến luồng duyệt phiếu. Mục tiêu là giảm thời gian chờ nhưng không đánh đổi tính đúng cấp duyệt.

Quy tắc nghiệp vụ được giữ nguyên:

1. Trước tiên, kiểm tra số tiền là **số nguyên dương** tính bằng đồng. Số tiền bằng không, số âm, không phải số nguyên hoặc không đọc được đều không hợp lệ; yêu cầu sửa số tiền và chưa chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ khi phiếu hợp lệ và đủ chứng từ mới xác định cấp duyệt:
   - Dưới 20.000.000 đồng: trưởng bộ phận.
   - Từ 20.000.000 đồng trở lên: giám đốc.

Do đó, phiếu đúng 20.000.000 đồng thuộc giám đốc; phiếu 25.000.000 đồng thiếu chứng từ chưa được chuyển giám đốc. Tối ưu thời gian không cho phép bỏ qua hai bước kiểm tra đầu.

Trong giai đoạn vận hành, đội ngũ có thể điều chỉnh hướng dẫn nhập liệu, thông báo hoặc cơ chế phân công. Thay đổi ngưỡng hay thẩm quyền duyệt là thay đổi chính sách, phải được người có thẩm quyền phê duyệt, cập nhật mô hình quy trình và bảng quyết định, rồi kiểm thử lại.

## 4. Bàn giao một cơ chế vận hành, không chỉ một bộ tài liệu

### 4.1. Bốn vai trò tối thiểu

Một người có thể kiêm nhiều vai trò, nhưng không được để trách nhiệm trống.

| Vai trò | Chịu trách nhiệm chính | Đầu ra có thể kiểm tra |
|---|---|---|
| Chủ sở hữu lợi ích | Kết quả kinh doanh và quyết định ưu tiên duy trì lợi ích | Mục tiêu, quyết định chấp nhận kết quả hoặc điều chỉnh |
| Chủ quy trình | Cách làm hằng ngày, xử lý lệch và hướng dẫn nhân sự | Hành động khắc phục, quy trình cập nhật |
| Chủ dữ liệu/chỉ số | Định nghĩa, nguồn, chất lượng và khả năng tái tính chỉ số | Bộ số đã đối soát, danh sách lỗi dữ liệu |
| Chủ hệ thống | Cấu hình, tích hợp, phân quyền và thay đổi kỹ thuật được duyệt | Thay đổi đã kiểm thử, nhật ký phiên bản |

BA hỗ trợ làm rõ mối nối giữa những vai trò này: quy tắc nào tạo ra hành vi nào, dữ liệu nào chứng minh kết quả và quyết định nào cần ai phê duyệt. BA không mặc nhiên trở thành người chịu trách nhiệm vĩnh viễn cho mọi chỉ số.

Nhà cung cấp có thể thực hiện thay đổi kỹ thuật, nhưng người trong tổ chức vẫn phải sở hữu lợi ích và quyết định nghiệp vụ.

### 4.2. Gói bàn giao tối thiểu

Trước khi nhóm sáng kiến rời đi, cần bàn giao và được người nhận xác nhận:

- Mục tiêu lợi ích, đường cơ sở, cách tính và giả định.
- Quy trình hiện hành, bảng quy tắc, phiên bản được phê duyệt và nơi tra cứu.
- Nguồn dữ liệu, thời điểm chốt số, quyền truy cập và cách kiểm tra chất lượng.
- Danh sách tồn đọng, rủi ro, hạn chế đã biết, người nhận và hạn xử lý.
- Ngưỡng cảnh báo, người nhận cảnh báo, quyền xử lý và tuyến chuyển cấp.
- Nhịp xem xét, nơi lưu quyết định, nguồn lực dành cho cải tiến nhỏ.
- Cách khôi phục khi một thay đổi vận hành làm kết quả xấu đi.
- Người thay thế khi chủ sở hữu nghỉ hoặc chuyển vị trí.

Không nên coi “đã gửi tài liệu” là bằng chứng hoàn tất bàn giao. Một phép thử hữu ích là yêu cầu người nhận tự tính lại một chỉ số, giải thích một tình huống ngoại lệ và thực hiện một vòng tiếp nhận cải tiến nhỏ.

## 5. Thiết kế phép đo đủ để ra quyết định

### 5.1. Chốt định nghĩa trước khi so sánh

Với tình huống duyệt phiếu, có thể dùng bộ định nghĩa sau:

| Chỉ số | Định nghĩa trong tình huống |
|---|---|
| Thời gian chờ của một phiếu | Tổng thời gian phiếu nằm trong các hàng đợi duyệt, từ lần chuyển duyệt đầu tiên khi đã đủ điều kiện đến quyết định hợp lệ; không tính thời gian người duyệt đang xử lý |
| Thời gian chờ trung bình | Tổng phút chờ của các phiếu đã có quyết định hợp lệ trong nhóm theo dõi chia số phiếu đó |
| Tỷ lệ sai cấp | Số phiếu đủ điều kiện có ít nhất một lần được chuyển sai cấp chia tổng số phiếu đủ điều kiện đã được chuyển duyệt trong nhóm theo dõi |
| Tỷ lệ trả bổ sung chứng từ | Số phiếu có số tiền hợp lệ nhưng thiếu chứng từ ở lần nộp đầu chia tổng số phiếu nộp lần đầu |
| Tuổi hàng đợi đang mở | Thời gian đã chờ của các phiếu chưa hoàn tất tại thời điểm quan sát |

Để tính thời gian chờ đúng nghĩa, phải có sự kiện vào và ra hàng đợi. Chỉ có giờ gửi phiếu và giờ duyệt thì mới đo được thời gian trôi qua giữa hai mốc, có thể bao gồm cả thời gian xử lý; không nên đặt tên nó là thời gian chờ thuần.

Trong ví dụ này, dùng cùng một lịch làm việc để tính phút chờ ở cả hai giai đoạn; thời gian chờ do chuyển sai cấp vẫn được cộng. Một phiếu sai cấp ba lần chỉ tính là **một phiếu sai cấp** ở tử số, không phải ba phiếu.

Quy tắc lấy nhóm theo dõi cũng phải cố định, chẳng hạn các phiếu chuyển duyệt lần đầu trong bốn tuần. Nếu một số phiếu chưa có quyết định hợp lệ ở ngày chốt:

- Công bố số còn mở và cách xử lý dữ liệu chưa hoàn tất.
- Không gán thời gian chờ bằng không cho phiếu đang mở.
- Không tuyên bố toàn bộ nhóm đã cải thiện chỉ từ phần phiếu đóng nhanh.
- Theo dõi tuổi hàng đợi và cập nhật kết quả khi đủ dữ liệu.

### 5.2. Tối thiểu hóa dữ liệu nhưng giữ được khả năng truy vết

Dữ liệu cần thiết gồm mã phiếu, lần nộp, kết quả kiểm tra số tiền, trạng thái chứng từ, thời điểm đủ điều kiện, phiên bản quy tắc, cấp đã chọn, cấp đúng và các mốc vào/ra hàng đợi. Cần phân biệt mã phiếu với mã bản ghi sự kiện để tránh đếm một phiếu nhiều lần khi trích xuất.

Khi dùng SQL để tổng hợp, BA cần kiểm tra đơn vị phân tích: một dòng kết quả là một phiếu hay một sự kiện? Phép nối một phiếu với nhiều bản ghi chứng từ có thể nhân số dòng, khiến số lượng và tổng thời gian bị tăng giả.

Đối soát ít nhất:

- Mã phiếu duy nhất và phạm vi thời gian có đúng không?
- Các nhóm loại trừ có chồng lấn hoặc bị bỏ sót không?
- Thời điểm, múi giờ và lịch làm việc có nhất quán không?
- Có sự kiện thiếu, lặp hoặc khoảng chờ âm không?
- Có thể truy từ chỉ số tổng hợp về một số phiếu mẫu không?

Bảng tổng hợp nên giới hạn quyền truy cập phù hợp; thường không cần sao chép nội dung chứng từ nhạy cảm chỉ để theo dõi thời gian chờ.

### 5.3. Kết hợp chỉ số kết quả và chỉ số bảo vệ

Chỉ theo dõi thời gian chờ dễ tạo động cơ duyệt nhanh bằng cách đi sai luồng. Chỉ theo dõi tỷ lệ sai cấp có thể bỏ qua hàng đợi đang ùn lại.

Một bộ theo dõi gọn có thể gồm:

- **Kết quả mong muốn:** thời gian chờ giảm.
- **Điều kiện không được đánh đổi:** chọn đúng cấp, không bỏ qua kiểm tra số tiền/chứng từ.
- **Tín hiệu sớm:** tuổi hàng đợi, tỷ lệ thiếu chứng từ, mức sử dụng luồng chuẩn.
- **Sức khỏe phép đo:** dữ liệu thiếu, sự kiện trùng, chênh lệch giữa nguồn và báo cáo.

Thời gian chờ giảm không tự động tạo ra số giờ lao động tiết kiệm. Muốn quy đổi thành lợi ích tài chính phải có thêm dữ liệu về thời gian thao tác thực sự, chi phí phù hợp và khả năng sử dụng năng lực được giải phóng. Nếu chưa có, báo cáo là cải thiện tốc độ phục vụ, không gọi là tiền tiết kiệm đã hiện thực hóa.

## 6. Biến phản hồi thành một vòng cải tiến khép kín

### 6.1. Phát hiện và xác minh tín hiệu

Mỗi tín hiệu cần một mô tả cụ thể: chỉ số nào lệch, trong thời gian nào, ở nhóm nào, so với mốc nào.

Ví dụ tốt: “Trong nhóm phiếu đủ điều kiện chuyển duyệt bốn tuần gần nhất, còn bốn phiếu sai cấp; cần kiểm tra các phiếu ở ngưỡng 20 triệu và phiên bản quy tắc đã áp dụng.”

Ví dụ kém: “Người dùng vẫn chưa quen hệ thống.”

Trước khi yêu cầu thay đổi sản phẩm, xác minh rằng tín hiệu không do lỗi báo cáo hoặc đổi mẫu số. Nếu dữ liệu không đáng tin, việc sửa phép đo là một hạng mục cải tiến riêng; không được tự coi lợi ích đã đạt.

### 6.2. Tìm nguyên nhân có bằng chứng

Phân biệt bốn nhóm nguyên nhân:

| Nhóm nguyên nhân | Bằng chứng cần tìm | Hướng xử lý có thể phù hợp |
|---|---|---|
| Quy tắc | Bảng quyết định mơ hồ, thiếu trường hợp biên | Làm rõ quy tắc, duyệt phiên bản mới |
| Thực thi hệ thống | Quy tắc đúng nhưng cấu hình hoặc mã xử lý sai | Sửa lỗi, kiểm thử hồi quy |
| Cách làm vận hành | Nhân viên đi đường vòng hoặc giao việc không rõ | Chỉnh phân công, hướng dẫn, kiểm soát |
| Bối cảnh thay đổi | Khối lượng hoặc cơ cấu phiếu khác trước | Phân tích năng lực và điều chỉnh cách vận hành |

Có thể dùng sơ đồ BPMN để tìm điểm phát sinh hàng đợi, chuyển trả hoặc giao trách nhiệm không rõ. Dùng bảng quyết định theo cách tiếp cận DMN để kiểm tra việc chọn cấp có thống nhất với điều kiện đầu vào không. Mô hình là công cụ tìm nguyên nhân, không phải tài liệu chỉ dùng lúc dự án còn hoạt động.

Không mặc định rằng mọi lỗi đều do người dùng thiếu đào tạo. Nếu hệ thống cho phép chọn cấp trước khi kiểm tra chứng từ, bổ sung hướng dẫn có thể không đủ.

### 6.3. Lập giả thuyết và chọn thay đổi nhỏ

Một giả thuyết tốt có dạng:

> Nếu thay đổi X cho nhóm Y trong khoảng Z, kết quả A sẽ cải thiện, trong khi điều kiện bảo vệ B không xấu đi, vì bằng chứng C chỉ ra nguyên nhân phù hợp.

Ví dụ: nếu kiểm tra tính đầy đủ chứng từ ngay lúc gửi phiếu và nêu rõ phần còn thiếu, tỷ lệ trả bổ sung ở lần nộp đầu có thể giảm. Cần kiểm chứng bằng dữ liệu; đây chưa phải kết luận rằng tính năng đó chắc chắn hiệu quả.

Trước khi thử, ghi rõ:

- Phạm vi áp dụng và người bị ảnh hưởng.
- Mốc trước thay đổi, mục tiêu, cách đo và thời gian quan sát.
- Người phê duyệt, người triển khai, người kiểm chứng.
- Điều kiện dừng hoặc khôi phục.
- Ảnh hưởng tới hệ thống liên quan và tài liệu cần cập nhật.

Không thử nghiệm bằng cách bỏ kiểm tra số tiền, cho phiếu thiếu chứng từ đi tiếp hoặc nới thẩm quyền duyệt để làm đẹp số liệu.

### 6.4. Kiểm chứng rồi chuẩn hóa, điều chỉnh hoặc dừng

Sau kỳ quan sát:

1. Kiểm tra chất lượng dữ liệu và mức thực hiện thay đổi.
2. So sánh kết quả với mục tiêu và điều kiện bảo vệ.
3. Xem xét khối lượng, cơ cấu phiếu, nhân sự và các thay đổi đồng thời.
4. Quyết định giữ, điều chỉnh, kéo dài quan sát hoặc khôi phục.
5. Cập nhật quy trình, bảng quyết định, hướng dẫn, kiểm thử và hồ sơ lợi ích theo quyết định.

Một hành động “đã triển khai” chưa thể đóng dưới trạng thái “đã tạo lợi ích”. Có thể tách hai trạng thái: **hoàn thành triển khai** và **đã kiểm chứng kết quả**. Nếu kết quả chưa rõ, giữ trạng thái chờ kiểm chứng với ngày xem xét tiếp theo.

## 7. Nhịp quản lý và quyền xử lý sau đóng sáng kiến

Một thiết kế khả thi cho tình huống này là:

| Nhịp hoặc sự kiện | Việc cần làm | Người dẫn dắt |
|---|---|---|
| Khi phát hiện phiếu sai cấp | Xử lý phiếu theo quy trình được phê duyệt, kiểm tra phạm vi ảnh hưởng và lưu dấu vết | Chủ quy trình phối hợp chủ hệ thống |
| Hằng tuần trong giai đoạn ổn định ban đầu | Kiểm tra hàng đợi, ngoại lệ và chất lượng dữ liệu | Chủ quy trình |
| Hằng tháng | Xem lợi ích, chọn hạng mục cải tiến, kiểm chứng hành động đến hạn | Chủ sở hữu lợi ích |
| Khi đổi chính sách, tích hợp hoặc cơ cấu tổ chức | Đánh giá lại quy tắc, trách nhiệm, phép đo và kiểm thử liên quan | Chủ sở hữu nghiệp vụ có thẩm quyền |
| Định kỳ theo thỏa thuận sau khi đã ổn định | Xác nhận lợi ích còn phù hợp và cơ chế theo dõi còn hoạt động | Chủ sở hữu lợi ích |

Đây là nhịp gợi ý, không phải tần suất bắt buộc cho mọi tổ chức. Quy mô, mức rủi ro và tốc độ thay đổi quyết định nhịp phù hợp.

### 7.1. Quy định ngưỡng đi kèm hành động

Ngưỡng cảnh báo chỉ hữu ích khi có người nhận và hành động tương ứng. Ví dụ trong tình huống:

- Mục tiêu chờ trung bình không quá 120 phút theo lịch làm việc đã thống nhất.
- Mục tiêu sai cấp là 0%; bất kỳ phiếu sai cấp nào cũng cần được kiểm tra, không đợi tỷ lệ đủ lớn.
- Nếu thời gian chờ vượt mục tiêu, kiểm tra nhóm phiếu, hàng đợi và dữ liệu trước khi đề xuất thay đổi.
- Nếu số liệu không đủ tin cậy, gắn cờ chưa thể kết luận và giao người sửa nguồn đo.

Mục tiêu không nhất thiết là ngưỡng cho mọi quyết định. Một sai cấp nghiêm trọng không trở nên chấp nhận được chỉ vì tỷ lệ toàn tháng thấp.

### 7.2. Phân luồng công việc để không biến mọi việc thành dự án

- **Sự cố hoặc sai lệch đang ảnh hưởng vận hành:** đi theo cơ chế xử lý sự cố/khắc phục đã được duyệt.
- **Cải tiến nhỏ trong phạm vi và ngân sách vận hành:** đưa vào danh sách cải tiến có chủ sở hữu.
- **Thay đổi chính sách, nhiều hệ thống hoặc đầu tư vượt thẩm quyền:** lập đề xuất thay đổi và trình đúng cấp.
- **Ý tưởng chưa có bằng chứng:** ghi giả thuyết và bước tìm hiểu, chưa cam kết lợi ích.

Cần có năng lực dành cho cải tiến nhỏ. Một danh sách dài mà không có người hoặc quỹ thời gian chỉ là nơi lưu mong muốn.

## 8. Hồ sơ cải tiến tối giản nhưng dùng được

Mỗi hạng mục nên trả lời được những câu hỏi sau:

| Trường | Nội dung cần ghi |
|---|---|
| Phát hiện | Vấn đề quan sát được, kỳ đo, nhóm bị ảnh hưởng |
| Bằng chứng | Nguồn dữ liệu, phiên bản cách tính, liên kết tới phiếu mẫu có quyền truy cập phù hợp |
| Giả thuyết nguyên nhân | Điều đã biết và điều còn cần xác minh |
| Lợi ích mong đợi | Chỉ số sẽ thay đổi theo hướng nào; không khẳng định số tiền khi chưa đủ cơ sở |
| Điều kiện bảo vệ | Quy tắc hoặc kết quả không được làm xấu |
| Hành động và phạm vi | Làm gì, cho ai, phần nào không thay đổi |
| Chủ sở hữu và thẩm quyền | Ai quyết định, ai làm, ai kiểm chứng |
| Hạn và ngày xem xét | Khi nào xong triển khai, khi nào đủ dữ liệu đánh giá |
| Kết quả | Số trước/sau, giới hạn kết luận, quyết định tiếp theo |

Biên bản xem xét lợi ích không cần dài. Cần ghi được quyết định, lý do, người nhận và ngày kiểm tra lại. Không nên chỉ ghi “tiếp tục theo dõi”.

Khi cách đo thay đổi, giữ lại định nghĩa cũ và mới, lý do đổi và kỳ áp dụng. Nếu có thể, tính song song một giai đoạn để hiểu ảnh hưởng. Không nối hai chuỗi số khác định nghĩa rồi gọi đó là xu hướng cải thiện.

## 9. Bài thực hành: bàn giao cải tiến sau khi nhóm dự án rút đi

### 9.1. Dữ kiện

Doanh nghiệp áp dụng đúng các quy tắc số tiền, chứng từ và cấp duyệt ở mục 3. Nhóm dự án đã kết thúc; chủ quy trình đang xem xét hai nhóm dữ liệu giả lập:

- Nhóm tham chiếu: phiếu nộp lần đầu trong bốn tuần trước triển khai.
- Nhóm sau thay đổi: phiếu nộp lần đầu trong bốn tuần vận hành sau đóng sáng kiến.
- Mỗi phiếu được phân loại theo kết quả kiểm tra ở lần nộp đầu. Kiểm tra số tiền trước; chỉ khi hợp lệ mới kiểm tra chứng từ. Các nhóm ở bảng dưới không chồng lấn.
- Để phép tính minh họa khép kín, 400 phiếu đủ điều kiện trong mỗi nhóm đều được chuyển duyệt trong cùng kỳ và đã có quyết định hợp lệ ở ngày chốt số. Phiếu bị trả từ lần nộp đầu không đi vào mẫu đo duyệt của bài tập này, kể cả nếu được bổ sung về sau.
- Tổng phút chờ được tính từ các khoảng nằm trong hàng đợi theo cùng lịch làm việc; đã bao gồm chờ do chuyển lại cấp. Các kiểm tra nguồn dữ liệu của bảng đã đạt.
- Mục tiêu vận hành: chờ trung bình không quá 120 phút; sai cấp 0%.

| Dữ liệu | Nhóm tham chiếu | Nhóm sau thay đổi |
|---|---:|---:|
| Tổng phiếu nộp lần đầu | 480 | 500 |
| Số tiền không hợp lệ ở lần kiểm tra đầu | 32 | 40 |
| Số tiền hợp lệ nhưng thiếu chứng từ | 48 | 60 |
| Đủ điều kiện và đã chuyển duyệt | 400 | 400 |
| Tổng phút chờ của 400 phiếu | 60.000 | 43.200 |
| Số phiếu có ít nhất một lần sai cấp | 16 | 4 |

Chưa có dữ liệu thời gian thao tác, chi phí nhân sự hoặc cơ cấu phiếu theo cấp duyệt. Vì vậy không đủ cơ sở tính tiết kiệm lao động hay tách riêng tác động của sáng kiến khỏi mọi thay đổi bối cảnh.

Một phiếu trong bốn phiếu sai cấp của nhóm sau thay đổi có số tiền 20.000.000 đồng, đủ chứng từ nhưng được chuyển trưởng bộ phận. Chưa có bằng chứng xác định lỗi nằm ở cấu hình, thao tác thủ công hay dữ liệu nguồn.

### 9.2. Nhiệm vụ

1. Tính thời gian chờ trung bình, mức giảm tương đối và tỷ lệ sai cấp của hai nhóm.
2. Tính tỷ lệ trả bổ sung chứng từ theo mẫu số đã quy định. Kết quả này cảnh báo điều gì mà chỉ số chờ duyệt chưa thể hiện?
3. Viết kết luận ngắn: mục tiêu nào đạt, mục tiêu nào chưa đạt và điều gì chưa thể khẳng định?
4. Lập một hạng mục cải tiến cho phiếu đúng ngưỡng 20 triệu, có bước xác minh nguyên nhân và điều kiện bảo vệ.
5. Đề xuất chủ sở hữu, nhịp xem xét và bằng chứng cần có để kết thúc báo cáo riêng của sáng kiến nhưng vẫn duy trì quản lý lợi ích.

Hãy tự giải trước khi đọc phần đối chiếu. Không thay đổi quy tắc duyệt để làm cho dữ liệu trông tốt hơn.

## 10. Tự đối chiếu

### 10.1. Phép tính

- Chờ trung bình tham chiếu: 60.000 / 400 = **150 phút/phiếu**.
- Chờ trung bình sau thay đổi: 43.200 / 400 = **108 phút/phiếu**.
- Giảm tuyệt đối: 150 − 108 = **42 phút/phiếu**.
- Giảm tương đối: 42 / 150 × 100% = **28%**.
- Sai cấp tham chiếu: 16 / 400 × 100% = **4%**.
- Sai cấp sau thay đổi: 4 / 400 × 100% = **1%**.
- Tỷ lệ sai cấp giảm **3 điểm phần trăm**, tương đương giảm tương đối 75%; không diễn đạt là chỉ giảm 3%.
- Trả bổ sung chứng từ: 48 / 480 = **10%**, sau thay đổi 60 / 500 = **12%**, tăng **2 điểm phần trăm**.

Hai bảng phân loại khớp: 32 + 48 + 400 = 480 và 40 + 60 + 400 = 500.

### 10.2. Diễn giải đúng mức

Nhóm sau thay đổi đạt mục tiêu chờ trung bình 120 phút nhưng chưa đạt mục tiêu sai cấp 0%. Kết quả chờ tốt hơn trong mẫu đủ điều kiện, trong khi tỷ lệ thiếu chứng từ ở đầu vào tăng.

Không được kết luận trải nghiệm từ lúc nộp lần đầu đến hoàn tất đã tốt lên cho mọi phiếu. Phần chờ bổ sung chứng từ không nằm trong chỉ số chờ duyệt của bài tập. Cần đo riêng hành trình đầu-cuối, kể cả số lần trả lại và phiếu chưa hoàn tất, để thấy phần việc bị dịch ra ngoài mẫu.

Cũng chưa thể kết luận toàn bộ mức giảm 28% do sáng kiến tạo ra. Cần phân tích thêm cơ cấu phiếu dưới/từ 20 triệu, khối lượng theo ngày, nhân sự và các thay đổi đồng thời. Không đủ dữ liệu tính trung vị hay phân vị 90 từ tổng phút chờ; cần thời gian của từng phiếu.

Không quy đổi 42 phút giảm chờ thành 42 phút lao động tiết kiệm. Đây là hai đại lượng khác nhau.

### 10.3. Hạng mục cải tiến mẫu

| Nội dung | Đề xuất |
|---|---|
| Phát hiện | Có phiếu 20.000.000 đồng, đủ chứng từ, bị chuyển trưởng bộ phận |
| Quy tắc chuẩn | Đúng 20.000.000 đồng thuộc giám đốc |
| Bước xác minh | Truy vết phiên bản quy tắc, cấp do hệ thống chọn và thao tác thay đổi cấp; kiểm tra phạm vi các phiếu tương tự |
| Người chịu trách nhiệm | Chủ quy trình điều phối; chủ hệ thống cung cấp dấu vết; chủ dữ liệu xác nhận cách đếm |
| Hành động ban đầu | Xử lý phiếu sai theo quy trình được duyệt; chưa kết luận nguyên nhân khi chưa có dấu vết |
| Phạm vi sửa | Chỉ xác định sau khi đã chứng minh nguyên nhân và được phê duyệt đúng thẩm quyền |
| Điều kiện bảo vệ | Giữ nguyên kiểm tra số nguyên dương, chứng từ và ngưỡng 20 triệu |
| Kiểm chứng | Kiểm thử 19.999.999, 20.000.000 và 20.000.001 đồng khi đủ chứng từ; kiểm thử thiếu chứng từ và số tiền không hợp lệ; kiểm tra vận hành sau sửa |
| Hoàn tất | Đã triển khai cách xử lý phù hợp, có bằng chứng kiểm thử và kỳ kiểm chứng không còn lỗi thuộc phạm vi sửa; tiếp tục theo dõi sai cấp toàn quy trình |

Ở ca thiếu chứng từ với số tiền hợp lệ, kết quả đúng là trả bổ sung và không chọn cấp. Ở ca số tiền bằng không hoặc không phải số nguyên, kết quả đúng là yêu cầu sửa số tiền trước, kể cả khi đồng thời thiếu chứng từ.

Kiểm thử đạt không thay thế việc theo dõi vận hành. Một kỳ không có lỗi thuộc phạm vi sửa cũng không chứng minh rằng lỗi không bao giờ tái diễn.

### 10.4. Điều kiện chuyển sang quản lý thường xuyên

Một đề xuất có thể chấp nhận là chủ sở hữu lợi ích phê duyệt việc dừng báo cáo dự án khi:

- Người vận hành đã nhận và thực hiện được cơ chế theo dõi.
- Các vấn đề còn lại, gồm sai cấp, có người nhận, hạn xử lý và mức ưu tiên rõ.
- Dữ liệu đủ tin cậy và có cách phát hiện mất tín hiệu.
- Đã thống nhất số kỳ quan sát cần thiết phù hợp rủi ro, không tự chọn một kỳ đẹp để kết thúc.
- Chỉ số, cảnh báo và danh sách cải tiến tiếp tục thuộc trách nhiệm của bộ phận.
- Có điều kiện mở đánh giá lại khi kết quả suy giảm hoặc chính sách thay đổi.

Nếu còn sai cấp chưa được xử lý và chưa có người tiếp nhận, không nên coi bàn giao lợi ích là hoàn tất chỉ vì dự án đã đến ngày đóng.

## 11. Những lỗi làm cải tiến liên tục mất tác dụng

| Lỗi | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Đo nhiều nhưng không ai quyết định | Báo cáo không tạo hành động | Gắn mỗi tín hiệu với chủ sở hữu và quyền xử lý |
| Chỉ giữ số trung bình | Có thể che nhóm phiếu chờ rất lâu | Xem phân bố, nhóm nghiệp vụ và tuổi phiếu mở |
| Loại phiếu khó rồi công bố cải thiện | Làm đẹp mẫu thay vì cải thiện hành trình | Công bố tiêu chí loại trừ, theo dõi toàn bộ đầu vào |
| Đếm số việc đã làm là lợi ích | Hoạt động không đồng nghĩa kết quả | Tách triển khai khỏi kiểm chứng |
| Sửa cấu hình mà không cập nhật mô hình | Tài liệu, kiểm thử và hành vi thực tế lệch nhau | Quản lý phiên bản quy trình, quy tắc và thay đổi |
| Giữ BA làm đầu mối duy nhất | Cơ chế dừng khi BA rời đi | Bàn giao cho vai trò vận hành có người thay thế |
| Tuyên bố tiết kiệm tiền từ thời gian chờ | Phóng đại giá trị | Chỉ quy đổi khi có mô hình chi phí và bằng chứng phù hợp |

## 12. Ghi nhớ

Cải tiến liên tục sau đóng sáng kiến là một vòng có trách nhiệm rõ ràng:

**Đo đáng tin → phát hiện lệch → xác minh nguyên nhân → chọn thay đổi được phép → kiểm chứng kết quả → chuẩn hóa và tiếp tục theo dõi.**

Giá trị của BA ở giai đoạn này nằm ở khả năng giữ liền mạch giữa mục tiêu kinh doanh, quy trình, quy tắc, yêu cầu hệ thống và bằng chứng vận hành. Sáng kiến có thể kết thúc; cơ chế học từ kết quả thì phải có người tiếp tục sở hữu.
