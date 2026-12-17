# Trình bày mô hình, dữ liệu và kiến nghị theo đối tượng đọc

## 1. Mục tiêu của bài học

Một kết quả phân tích đúng vẫn có thể không dẫn đến quyết định đúng nếu người đọc không hiểu mình cần làm gì. Trong công việc Business Analysis (BA), cùng một quy trình, tập dữ liệu và kiến nghị thường phải phục vụ nhiều nhóm: lãnh đạo cần quyết định, nhân viên cần vận hành, đội phát triển cần triển khai và người kiểm thử cần chứng minh hệ thống làm đúng.

Sau bài học, bạn có thể:

- Xác định người đọc cần biết gì và cần quyết định hoặc thực hiện điều gì.
- Chọn mức chi tiết thích hợp khi trình bày quy trình, quy tắc và số liệu.
- Tạo nhiều bản trình bày từ một nguồn phân tích mà không làm sai lệch nội dung.
- Phân biệt bằng chứng, diễn giải, giả thuyết và kiến nghị.
- Kết thúc trao đổi bằng quyết định, trách nhiệm và việc còn phải xác minh.

Nguyên tắc cốt lõi: **thay đổi cách trình bày, không thay đổi sự thật hoặc quy tắc theo người nghe**.

## 2. Bắt đầu từ việc người đọc phải làm

Đừng mở đầu bằng câu hỏi “nên dùng sơ đồ nào?”. Hãy trả lời năm câu hỏi trước:

1. **Ai sử dụng thông tin?** Người phê duyệt thay đổi, người thực hiện nghiệp vụ, người xây hệ thống hay người kiểm tra?
2. **Họ cần làm gì sau khi đọc?** Phê duyệt thử nghiệm, xác nhận quy tắc, sửa cấu hình hay bổ sung bằng chứng?
3. **Họ đã biết gì?** Có hiểu ký hiệu BPMN, DMN, cách tính chỉ số hoặc thuật ngữ nội bộ không?
4. **Nếu hiểu sai thì điều gì xảy ra?** Chọn sai cấp duyệt, lập trình sai điều kiện, diễn giải sai hiệu quả hay bỏ sót ngoại lệ?
5. **Thông tin nào bắt buộc phải xuất hiện ngay?** Điều kiện chặn, ranh giới số tiền, mẫu số của tỷ lệ hoặc giới hạn của kết luận.

Một bản mô tả ngắn trước khi soạn tài liệu có thể là:

> Người đọc: trưởng vận hành. Việc cần quyết định: có đồng ý thử nghiệm cách định tuyến đã sửa hay không. Họ biết quy trình hiện tại nhưng không dùng DMN. Rủi ro hiểu sai: chỉ sửa ngưỡng tiền và bỏ qua bước kiểm tra chứng từ. Đầu ra cần có: phạm vi thử nghiệm, chủ trì, điều kiện dừng và cách đo.

Nếu có nhiều nhóm cùng dự họp, hãy xác định một quyết định chính. Đừng cố biến một trang thành tài liệu đầy đủ cho cả lãnh đạo, lập trình viên và kiểm toán.

## 3. Một nguồn nội dung, nhiều góc nhìn

BA nên giữ một nguồn phân tích được quản lý phiên bản, rồi tạo các góc nhìn phù hợp.

| Thành phần | Nội dung cần giữ nhất quán | Cách trình bày có thể thay đổi |
|---|---|---|
| Quy tắc | Thứ tự kiểm tra, ngưỡng, điều kiện, kết quả | Câu ngắn, bảng quyết định, ví dụ |
| Quy trình | Điểm bắt đầu/kết thúc, nhánh ngoại lệ, trách nhiệm | Sơ đồ tổng quan hoặc mô hình chi tiết |
| Dữ liệu | Phạm vi, thời điểm, đơn vị, công thức, mẫu số | Thẻ chỉ số, bảng, biểu đồ |
| Kiến nghị | Phương án, lý do, đánh đổi, việc cần xác nhận | Bản ghi nhớ, trang quyết định, thuyết trình |
| Trạng thái | Đã thống nhất, đang đề xuất hay chưa biết | Nhãn trạng thái hoặc mục riêng |

Không được biến “chưa có bằng chứng” thành “không có vấn đề”, biến “đề xuất” thành “đã phê duyệt”, hoặc giấu một ngoại lệ vì muốn trang trình bày gọn hơn.

Một cấu trúc ba lớp thường hữu ích:

- **Lớp 1: kết luận và quyết định cần xin.** Vài câu đủ để người quyết định nắm vấn đề.
- **Lớp 2: bằng chứng và cách vận hành.** Sơ đồ, bảng số liệu, ví dụ và đánh đổi.
- **Lớp 3: chi tiết có thể kiểm tra.** Định nghĩa trường, phiên bản quy tắc, công thức, trường hợp kiểm thử và dữ liệu nguồn.

Ba lớp không nhất thiết là ba tài liệu riêng. Có thể là một trang chính và phần phụ lục. Người đọc phải tìm được đường từ nhận định tổng hợp về đến bằng chứng.

## 4. Chọn góc nhìn theo đối tượng

| Đối tượng | Câu hỏi họ cần trả lời | Nội dung nên đưa lên trước | Chi tiết hỗ trợ |
|---|---|---|---|
| Người bảo trợ/lãnh đạo | Vấn đề có đáng xử lý, cần quyết định gì? | Ảnh hưởng, bằng chứng chính, kiến nghị, đánh đổi | Cách đo, phạm vi và độ chắc chắn |
| Chủ quy trình/nhân viên vận hành | Ai làm gì khi gặp từng tình huống? | Luồng chính, ngoại lệ, bàn giao, trách nhiệm | Hướng dẫn xử lý và điểm liên hệ |
| Phát triển/kiến trúc | Hệ thống phải xử lý điều kiện nào? | Hợp đồng dữ liệu, thứ tự quy tắc, kết quả | Mã quy tắc, ví dụ biên, phiên bản |
| Kiểm thử/nghiệm thu | Dựa vào đâu để kết luận đúng? | Điều kiện kiểm tra và kết quả mong đợi | Bộ dữ liệu, truy vết yêu cầu, bằng chứng chạy |
| Kiểm soát/kiểm toán | Có thể chứng minh quyết định và trách nhiệm không? | Thẩm quyền, dấu vết, thay đổi được duyệt | Nguồn, lịch sử phiên bản và nhật ký |

Không nên suy mức hiểu biết chỉ từ chức danh. Một lãnh đạo có thể muốn xem dữ liệu chi tiết; một chuyên gia kỹ thuật mới vào dự án vẫn cần giải thích nghiệp vụ. Hãy hỏi họ muốn dùng thông tin để quyết định điều gì.

## 5. Chọn cách trình bày mô hình

### 5.1. Quy trình và quyết định trả lời hai câu hỏi khác nhau

- **Quy trình** trả lời: công việc diễn ra theo trình tự nào, ai thực hiện, chuyển giao ở đâu?
- **Quy tắc quyết định** trả lời: với những điều kiện đầu vào này, kết quả phải là gì?

BPMN phù hợp khi cần làm rõ quy trình, vai trò và sự kiện. DMN phù hợp khi cần diễn đạt logic quyết định để nghiệp vụ và kỹ thuật cùng đối chiếu. Không cần nhét mọi điều kiện vào một sơ đồ quy trình đến mức không ai đọc được.

Khi trình bày:

- Với lãnh đạo, dùng một luồng tổng quan và làm nổi điểm gây ra rủi ro.
- Với vận hành, giữ các nhánh trả lại, từ chối và nơi tiếp nhận tiếp theo.
- Với phát triển, liên kết bước ra quyết định với bảng quy tắc và định nghĩa đầu vào.
- Với kiểm thử, thêm các ví dụ biên và kết quả mong đợi.

Nếu rút gọn một mô hình, ghi rõ phạm vi và phần bị lược bỏ. “Sơ đồ tổng quan” không được dùng thay thế mô hình chi tiết để triển khai nếu còn thiếu điều kiện.

### 5.2. Những chi tiết không nên bị lược bỏ

Một nhánh ít xảy ra vẫn phải xuất hiện nếu nó thay đổi kết quả hoặc tạo rủi ro quan trọng. Ví dụ: phiếu thiếu chứng từ phải được trả lại trước khi chọn cấp duyệt. Không được bỏ nhánh này rồi chỉ trình bày “dưới 20 triệu/trên 20 triệu”.

Khi dùng màu, hãy thêm nhãn hoặc ký hiệu; không dùng màu làm cách duy nhất để phân biệt đúng/sai. Với bảng lớn, ưu tiên tên cột rõ nghĩa, đơn vị trong tiêu đề và giải thích thuật ngữ ngay nơi sử dụng.

## 6. Tình huống xuyên suốt: trình bày kết quả rà soát duyệt phiếu

Toàn bộ dữ liệu dưới đây là **giả lập phục vụ học tập**, không phải số liệu của một tổ chức thực tế.

### 6.1. Quy tắc nghiệp vụ chung

Quy trình xử lý phiếu đề nghị có thứ tự bắt buộc:

1. Kiểm tra số tiền phải là **số nguyên dương** tính bằng đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả phiếu để bổ sung; **chưa chọn cấp duyệt**.
3. Chỉ với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.

Bảng dưới đây là bảng giải thích logic theo thứ tự, không phải cấu hình DMN có thể nạp trực tiếp vào công cụ:

| Thứ tự | Điều kiện | Kết quả | Có chọn cấp duyệt không? |
|---|---|---|---|
| 1 | Số tiền không phải số nguyên dương | Báo lỗi số tiền, yêu cầu sửa | Không |
| 2 | Số tiền hợp lệ, thiếu chứng từ | Trả lại để bổ sung | Không |
| 3 | Số tiền hợp lệ, đủ chứng từ, dưới 20.000.000 đồng | Chuyển trưởng bộ phận | Có |
| 4 | Số tiền hợp lệ, đủ chứng từ, từ 20.000.000 đồng | Chuyển giám đốc | Có |

Có thể diễn đạt bằng một sơ đồ tổng quan như sau:

> Nhận phiếu → kiểm tra số tiền → nếu không hợp lệ: yêu cầu sửa. Nếu hợp lệ: kiểm tra chứng từ → nếu thiếu: trả bổ sung. Nếu đủ: xét ngưỡng 20.000.000 đồng → chọn cấp duyệt tương ứng.

Đây là mô tả luồng để trao đổi, không tự nhận là sơ đồ BPMN chuẩn. Nếu cần triển khai bằng BPMN/DMN, phải bổ sung ký hiệu, định nghĩa trường và kiểm tra tính nhất quán của mô hình tương ứng.

### 6.2. Bộ dữ liệu rà soát

“Cấp được gán” là cấp hệ thống thực tế chọn ở lần định tuyến đầu tiên. Dấu “—” nghĩa là phiếu chưa được đưa vào hàng chờ duyệt, không phải thời gian bằng 0.

| Mã phiếu | Số tiền (đồng) | Chứng từ | Cấp được gán | Chờ duyệt (phút) |
|---|---:|---|---|---:|
| P01 | 0 | Đủ | Chưa gán | — |
| P02 | 1.500,5 | Đủ | Chưa gán | — |
| P03 | 10.000.000 | Thiếu | Chưa gán | — |
| P04 | 25.000.000 | Thiếu | Chưa gán | — |
| P05 | 5.000.000 | Đủ | Trưởng bộ phận | 15 |
| P06 | 19.999.999 | Đủ | Giám đốc | 20 |
| P07 | 20.000.000 | Đủ | Giám đốc | 30 |
| P08 | 35.000.000 | Đủ | Giám đốc | 35 |
| P09 | 8.000.000 | Đủ | Trưởng bộ phận | 40 |
| P10 | 12.000.000 | Đủ | Trưởng bộ phận | 50 |
| P11 | 50.000.000 | Đủ | Trưởng bộ phận | 60 |
| P12 | 22.000.000 | Đủ | Giám đốc | 90 |

Trong bảng này, P02 có giá trị một nghìn năm trăm phẩy năm đồng, nên không phải số nguyên. Khi trao đổi với kỹ thuật, phải phân biệt cách hiển thị số theo địa phương với giá trị số trong dữ liệu; không tự làm tròn để biến đầu vào sai thành hợp lệ.

### 6.3. Định nghĩa chỉ số trước khi đưa lên trang kết luận

**Tỷ lệ sai cấp** trong bài:

> Số phiếu được gán sai cấp ở lần định tuyến đầu tiên / số phiếu hợp lệ, đủ chứng từ và đã được định tuyến trong bộ rà soát.

Chỉ có P05–P12 thuộc mẫu số: 8 phiếu. P06 đáng lẽ tới trưởng bộ phận; P11 đáng lẽ tới giám đốc. Tỷ lệ sai cấp là **2/8 = 25%**.

P01–P04 không thuộc mẫu số này vì chưa đủ điều kiện chọn cấp duyệt. Nếu có phiếu không hợp lệ hoặc thiếu chứng từ mà vẫn bị định tuyến, cần ghi riêng lỗi vượt điều kiện chặn. Không dùng cách loại khỏi mẫu số để che giấu loại lỗi đó.

**Thời gian chờ duyệt** trong bài:

> Thời gian theo lịch, tính bằng phút, từ lúc hệ thống gán phiếu vào hàng chờ duyệt đầu tiên đến hành động xử lý đầu tiên của người duyệt ở hàng chờ đó.

Đây không phải thời gian xử lý toàn bộ phiếu và không phải thời gian làm việc hành chính. Thời gian sửa số tiền, bổ sung chứng từ hoặc chờ sau khi chuyển cấp không nằm trong chỉ số này.

Tám thời gian đã có thứ tự tăng dần: 15, 20, 30, 35, 40, 50, 60, 90 phút.

- Trung vị = (35 + 40) / 2 = **37,5 phút**.
- Trung bình = 340 / 8 = **42,5 phút**.
- Số quan sát thời gian = **8**, không phải 12.

Cả hai phiếu sai cấp vẫn được đưa vào thống kê chờ vì đều đã vào hàng chờ và có đủ mốc thời gian theo định nghĩa. Cần nói rõ điều này khi so sánh với một báo cáo khác.

Bộ dữ liệu nhỏ cho thấy lỗi định tuyến đã xảy ra trong mẫu; nó chưa chứng minh lỗi đó là nguyên nhân làm tăng thời gian chờ. Cũng chưa có cơ sở suy rộng 25% thành tỷ lệ của toàn tổ chức.

## 7. Cùng một phân tích, bốn cách trình bày

### 7.1. Bản cho người quyết định: kết luận trước, giới hạn đi cùng số liệu

Một bản ghi nhớ ngắn có thể viết:

> **Cần quyết định:** có cho phép chuẩn bị thử nghiệm cách định tuyến được kiểm tra lại hay không.
>
> Trong bộ rà soát giả lập 12 phiếu, 8 phiếu đủ điều kiện chọn cấp duyệt; 2/8 bị gán sai cấp. Trung vị thời gian chờ hàng duyệt đầu tiên là 37,5 phút trên 8 phiếu. Đây là mẫu nhỏ, chưa đại diện cho toàn bộ hoạt động và chưa chứng minh quan hệ nhân quả giữa sai cấp với chờ lâu.
>
> **Kiến nghị:** xác nhận lại quy tắc với chủ quy trình, kiểm thử thứ tự kiểm tra số tiền → chứng từ → ngưỡng tiền, rồi thử nghiệm có kiểm soát. Chưa kiến nghị triển khai rộng.
>
> **Đánh đổi:** cần thời gian chuẩn hóa dữ liệu và kiểm thử trước khi kỳ vọng giảm thao tác chuyển lại. Chủ quy trình cần xác nhận người phụ trách thử nghiệm, phạm vi và tiêu chí dừng trước khi bắt đầu.

Ở đây, lãnh đạo không cần đọc mọi dòng dữ liệu trước khi hiểu quyết định. Tuy vậy, “2/8”, phạm vi mẫu nhỏ và trạng thái kiến nghị vẫn hiện ngay cạnh kết luận.

Không viết “sửa định tuyến sẽ giảm chờ 50%”: chưa có bằng chứng cho mức giảm hoặc quan hệ nhân quả đó.

### 7.2. Bản cho vận hành: hành động và ngoại lệ

Bản vận hành cần làm rõ:

- Nhân viên tiếp nhận kiểm tra tính hợp lệ của số tiền trước.
- Phiếu số tiền không hợp lệ phải được yêu cầu sửa; không làm tròn hoặc chọn cấp theo ước lượng.
- Phiếu hợp lệ nhưng thiếu chứng từ phải được trả bổ sung, dù số tiền là 10 triệu hay 25 triệu đồng.
- Chỉ phiếu vượt qua hai bước trên mới được gán cấp duyệt.
- Nếu phát hiện gán sai cấp, ghi nhận mã phiếu và cấp đúng theo quy tắc; cách chuyển lại và người có quyền chuyển cần được chủ quy trình xác nhận.

Dùng P04 để kiểm tra hiểu biết: “25.000.000 đồng nhưng thiếu chứng từ thì chuyển giám đốc hay trả bổ sung?”. Câu trả lời đúng là trả bổ sung, chưa chọn cấp duyệt.

Không tự thêm một quyền xử lý khẩn cấp hoặc ngoại lệ “lãnh đạo đồng ý miệng” nếu chưa có quy tắc được phê duyệt.

### 7.3. Bản cho phát triển: đặc tả đủ để không phải đoán

Bản kỹ thuật cần nêu:

| Thành phần | Nội dung cần truyền đạt |
|---|---|
| Đầu vào số tiền | Giá trị số nguyên dương, đơn vị đồng; không tự làm tròn giá trị thập phân |
| Chứng từ | Điều kiện “đủ” do nghiệp vụ xác nhận; không mặc nhiên đồng nhất có tệp đính kèm với đủ chứng từ |
| Thứ tự xử lý | Kiểm tra số tiền trước, chứng từ sau, chọn cấp duyệt cuối cùng |
| Biên phân loại | 19.999.999 đồng thuộc trưởng bộ phận; 20.000.000 đồng thuộc giám đốc |
| Đầu ra | Phân biệt lỗi số tiền, trả bổ sung và cấp duyệt; không dùng một trạng thái mơ hồ cho cả ba |
| Dấu vết cần có | Mã phiếu, giá trị đầu vào, phiên bản quy tắc, cấp gán đầu tiên, thời điểm gán và hành động xử lý đầu tiên |

Không coi bảng trên là đặc tả hoàn tất. Ví dụ, “đủ chứng từ” còn cần danh mục chứng từ và cách xác định. BA phải ghi đây là điểm cần xác nhận, không tự bịa điều kiện vì muốn giao tài liệu sớm.

Để truy vết, có thể gắn nhãn nội bộ cho bốn quy tắc, chẳng hạn Q1–Q4 theo bảng ở mục 6.1, rồi tham chiếu nhãn đó trong đặc tả và kiểm thử. Nhãn hỗ trợ tra cứu, không thay thế nội dung quy tắc.

### 7.4. Bản cho kiểm thử/nghiệm thu: kết quả có thể đối chiếu

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Số tiền 0, đủ chứng từ | Báo lỗi số tiền; không chọn cấp duyệt |
| Số tiền 1.500,5 đồng, đủ chứng từ | Báo lỗi số tiền; không tự làm tròn |
| Số tiền 25.000.000 đồng, thiếu chứng từ | Trả bổ sung; không chọn giám đốc |
| Số tiền 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| Số tiền 20.000.000 đồng, đủ chứng từ | Giám đốc |
| Số tiền không hợp lệ và thiếu chứng từ | Dừng ở kiểm tra số tiền; không định tuyến |

Các trường hợp trên minh họa sự chuyển đổi từ quy tắc sang điều kiện kiểm tra; không phải toàn bộ bộ kiểm thử. Giá trị rỗng, sai kiểu dữ liệu và cách xác định chứng từ đủ vẫn phải được làm rõ trong đặc tả đầu vào.

Khi nghiệm thu, không chỉ kiểm tra màn hình hiện đúng tên cấp duyệt. Cần đối chiếu kết quả gán thực tế và dấu vết với quy tắc, vì màn hình đúng không tự chứng minh định tuyến đúng.

## 8. Trình bày dữ liệu mà không dẫn người đọc đến kết luận sai

### 8.1. Đặt số vào đúng câu hỏi

Một chỉ số nên có tối thiểu:

- Tên dễ hiểu và đơn vị.
- Phạm vi dữ liệu, kỳ đo hoặc nhãn dữ liệu giả lập.
- Số quan sát và mẫu số của tỷ lệ.
- Cách tính và cách xử lý dữ liệu thiếu.
- Giới hạn quan trọng đối với kết luận.

Ví dụ tốt: “Sai cấp ở lần định tuyến đầu tiên: 2/8 phiếu đủ điều kiện, bằng 25%, trong bộ dữ liệu giả lập.”

Ví dụ chưa đủ: “25% phiếu bị lỗi.” Người đọc không biết lỗi gì, trên tập nào, thời điểm nào và có phải 25% của toàn bộ 12 phiếu không.

### 8.2. Chọn bảng hay biểu đồ

- Dùng **bảng** khi cần tra từng phiếu, kiểm tra điều kiện biên hoặc đối chiếu dữ liệu.
- Dùng **biểu đồ cột** khi so sánh số lượng giữa nhóm có cùng định nghĩa.
- Dùng **biểu đồ theo thời gian** khi có nhiều kỳ đo nhất quán.
- Dùng **thẻ chỉ số** cho một vài kết quả chính, nhưng vẫn đặt phạm vi và mẫu số gần đó.

Với chỉ 8 thời gian chờ, bảng và trung vị có thể rõ hơn một biểu đồ phức tạp. Không vẽ đường xu hướng theo P05–P12 rồi gọi đó là diễn biến theo ngày: mã phiếu không chứng minh thứ tự thời gian.

Nếu so sánh trước/sau, phải kiểm tra cùng cách tính, loại phiếu, kỳ quan sát và chất lượng dữ liệu. Việc số chờ giảm trong một mẫu khác chưa đủ chứng minh giải pháp tạo ra giá trị.

### 8.3. Tách bốn tầng phát biểu

| Tầng | Ví dụ đúng trong tình huống |
|---|---|
| Dữ kiện | P06 và P11 được gán khác cấp theo quy tắc |
| Diễn giải | Trong mẫu có 2/8 phiếu đủ điều kiện bị sai cấp |
| Giả thuyết | Có thể tồn tại lỗi cấu hình hoặc cách diễn giải quy tắc |
| Kiến nghị | Kiểm tra cấu hình, xác nhận quy tắc và chạy các ca biên trước khi thử nghiệm |

Không đổi giả thuyết “có thể lỗi cấu hình” thành kết luận “đội kỹ thuật cấu hình sai” khi chưa kiểm tra. Cách diễn đạt này vừa giữ tính chính xác, vừa giúp cuộc trao đổi tập trung vào vấn đề thay vì quy trách nhiệm sớm.

## 9. Biến kiến nghị thành một quyết định có thể thực hiện

Một kiến nghị tốt cần trả lời sáu câu:

1. Đề nghị chọn phương án nào?
2. Bằng chứng nào hỗ trợ phương án đó?
3. Vì sao chưa chọn phương án còn lại?
4. Có đánh đổi hoặc rủi ro gì?
5. Ai cần quyết định và ai chủ trì thực hiện?
6. Đo kết quả thế nào, điều kiện nào khiến phải dừng hoặc xem xét lại?

Trong tình huống này, có thể trình bày ba lựa chọn ở mức ngắn:

| Phương án | Lợi ích | Đánh đổi/giới hạn |
|---|---|---|
| Giữ nguyên và tiếp tục ghi nhận | Không phát sinh thay đổi ngay | Lỗi sai cấp đã quan sát có thể tiếp diễn |
| Kiểm thử lại quy tắc, sau đó thử nghiệm hẹp | Có cơ hội kiểm soát rủi ro trước khi mở rộng | Cần người xác nhận nghiệp vụ, dữ liệu và thời gian kiểm thử |
| Thay đổi trên toàn bộ phạm vi ngay | Phạm vi áp dụng nhanh | Chưa đủ bằng chứng về nguyên nhân và độ đúng; rủi ro triển khai rộng |

Kiến nghị phương án thứ hai không có nghĩa phương án đó đã được phê duyệt.

Các tiêu chí như “không có sai cấp trong bộ ca kiểm thử”, “dừng thử nghiệm khi phát hiện vượt điều kiện chặn” và “theo dõi trung vị thời gian chờ theo cùng định nghĩa” là **đề xuất để chủ quy trình xác nhận**, không phải cam kết kết quả. Không có lỗi trong một tập kiểm thử hữu hạn cũng không chứng minh hệ thống sẽ không bao giờ lỗi.

Nếu cần đánh giá giá trị sau thay đổi, phải xác định kỳ đo và tập phiếu so sánh trước khi thử nghiệm. Tách giảm sai cấp với giảm thời gian chờ; đây là hai kết quả khác nhau.

## 10. Điều phối buổi trình bày và ghi nhận kết quả

### Trước buổi trao đổi

- Gửi câu hỏi cần quyết định và tài liệu đủ ngắn để đọc trước.
- Chỉ rõ tài liệu đang ở trạng thái dự thảo hay đã được xác nhận.
- Kiểm tra số liệu và phép tính; ghi ngày phiên bản.
- Tách các điểm thiếu dữ kiện thành danh sách câu hỏi.

### Trong buổi trao đổi

1. Nêu quyết định cần có trước khi đi vào chi tiết.
2. Trình bày một tình huống thông thường và một tình huống ngoại lệ.
3. Kiểm tra hiểu biết bằng cách mời người đọc giải thích cách xử lý, thay vì chỉ hỏi “mọi người hiểu chưa?”.
4. Tách bất đồng về quy tắc, dữ liệu và phương án. Chúng cần các cách giải quyết khác nhau.
5. Nếu chưa đủ bằng chứng, ghi câu hỏi, người phụ trách tìm câu trả lời và thời điểm quay lại; không ép đồng thuận giả.

### Sau buổi trao đổi

Bản ghi quyết định tối thiểu nên có:

| Mục | Nội dung cần ghi |
|---|---|
| Quyết định cần chốt | Vấn đề cụ thể được đưa ra |
| Kết quả | Đồng ý, không đồng ý hoặc chưa quyết định |
| Căn cứ | Phiên bản quy tắc, phạm vi dữ liệu và bằng chứng đã dùng |
| Điều kiện | Giới hạn phạm vi, điều kiện dừng hoặc việc phải làm trước |
| Trách nhiệm | Người quyết định và người chủ trì phần việc tiếp theo |
| Điểm còn mở | Câu hỏi, người xác minh, hạn phản hồi |

Không ghi “đã thống nhất” chỉ vì không ai phản đối trong cuộc họp. Cần xác nhận với người có thẩm quyền. Khi sửa tài liệu sau họp, giữ liên kết tới phiên bản làm căn cứ quyết định để tránh triển khai nhầm bản.

Với dữ liệu thực, mỗi nhóm chỉ nên thấy thông tin cần thiết. Ví dụ minh họa có thể dùng mã phiếu thay tên người yêu cầu; không đưa dữ liệu cá nhân hoặc chứng từ nhạy cảm vào bản trình bày rộng nếu không cần.

## 11. Thực hành

### Đề bài

Dùng đúng quy tắc và bộ 12 phiếu ở mục 6. Không giả định có thêm dữ liệu, không đổi ngưỡng duyệt và không tự thêm ngoại lệ.

Tạo ba đầu ra:

1. **Bản cho người quyết định, tối đa 150 từ:** nêu vấn đề, hai chỉ số chính, giới hạn bằng chứng, kiến nghị và quyết định cần xin.
2. **Bản cho vận hành:** mô tả không quá sáu bước, giữ đủ nhánh lỗi số tiền và thiếu chứng từ; dùng P04 làm ví dụ kiểm tra hiểu biết.
3. **Bản cho phát triển/kiểm thử:** bảng ít nhất sáu trường hợp, gồm số tiền không hợp lệ, chứng từ thiếu và hai phía của ngưỡng 20.000.000 đồng.

Sau đó ghi riêng:

- Một kết luận có thể khẳng định từ dữ liệu.
- Một giả thuyết chưa thể khẳng định.
- Một thông tin còn thiếu cần xác minh trước khi triển khai.
- Một quyết định và người có vai trò phù hợp để xác nhận.

### Tự đối chiếu

Các đầu ra đạt yêu cầu phải giữ được những điểm sau:

- P01 và P02 không hợp lệ về số tiền; P03 và P04 phải bổ sung chứng từ.
- P04 không được chuyển giám đốc chỉ vì số tiền từ 20 triệu đồng.
- P06 sai cấp, đúng ra trưởng bộ phận; P11 sai cấp, đúng ra giám đốc.
- Tỷ lệ sai cấp là 2/8 = 25%, không phải 2/12.
- Trung vị chờ là 37,5 phút trên 8 phiếu; không gọi đây là thời gian hoàn tất toàn bộ quy trình.
- Không khẳng định nguyên nhân của sai cấp hoặc mức giảm chờ khi chưa có bằng chứng.
- Quyết định thử nghiệm vẫn là việc cần xin; chủ quy trình là vai trò phù hợp để xác nhận quy tắc và điều kiện thử nghiệm theo thẩm quyền của tổ chức.

Ví dụ thông tin còn thiếu: danh mục chứng từ đủ, cấu hình định tuyến thực tế, tính đại diện của mẫu hoặc dữ liệu thời gian của một kỳ vận hành đầy đủ.

Tự chấm theo bốn tiêu chí: đúng nội dung; phù hợp người đọc; đủ căn cứ và giới hạn; có quyết định hoặc hành động rõ. Một bản rất đẹp nhưng đổi “từ 20 triệu” thành “trên 20 triệu” vẫn không đạt.

## 12. Checklist trước khi gửi

- Người đọc và việc họ cần làm đã rõ chưa?
- Các bản trình bày có dùng cùng quy tắc, dữ liệu và phiên bản không?
- Điều kiện chặn, ngoại lệ và giá trị biên có bị mất khi rút gọn không?
- Mỗi con số có đơn vị, phạm vi và mẫu số cần thiết không?
- Đã tách dữ kiện, giả thuyết và kiến nghị chưa?
- Có vô tình biến một đề xuất thành quyết định được duyệt không?
- Người đọc tìm được bằng chứng chi tiết khi cần không?
- Đã nêu người quyết định, trách nhiệm tiếp theo và điểm còn mở chưa?
- Nội dung chia sẻ có phù hợp quyền xem và mức nhạy cảm của dữ liệu không?

Trình bày tốt trong BA không phải nói ít nhất hoặc dùng mô hình phức tạp nhất. Đó là giúp đúng người hiểu đúng vấn đề, thấy đủ bằng chứng và thực hiện đúng quyết định tiếp theo.

