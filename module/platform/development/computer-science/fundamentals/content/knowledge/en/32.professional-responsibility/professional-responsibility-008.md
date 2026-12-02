# Trung thực với số đo, giới hạn bằng chứng và mức độ chắc chắn của kết luận

Trong khoa học máy tính, chúng ta thường đánh giá một giải pháp bằng số: thuật toán chạy trong bao lâu, bộ nhớ dùng bao nhiêu, API phục vụ được bao nhiêu yêu cầu, bao nhiêu lỗi xảy ra, tỷ lệ người học hoàn thành bài là bao nhiêu, mô hình dự đoán đúng bao nhiêu lần. Con số giúp đưa ra quyết định có cơ sở, nhưng cũng dễ tạo **cảm giác chính xác giả** nếu cách đo không rõ, dữ liệu bị chọn lọc hoặc kết luận vượt quá bằng chứng.

Một kết quả như “nhanh hơn 30%” chưa đủ thông tin để tin cậy: nhanh hơn ở đâu, đối với dữ liệu nào, trên máy nào, so với phiên bản nào, bằng thước đo gì, chạy bao nhiêu lần và mức dao động lớn đến đâu? Tương tự, “mô hình đạt độ chính xác 98%” chưa nói được mô hình có bỏ sót các trường hợp quan trọng hoặc gây hại cho người dùng hay không.

Bài học thuộc chủ đề **Trách nhiệm nghề nghiệp** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với việc đo lường trên hệ điều hành, mạng, cơ sở dữ liệu, sản phẩm phần mềm và các bài toán thực tế. Người làm kỹ thuật có trách nhiệm cần **đo đúng điều cần đo, công khai điều kiện đo, diễn giải đúng giới hạn và không biến giả thuyết thành sự thật chắc chắn**.

Sau bài học, người học có thể:

- Phân biệt dữ kiện đo được, ước lượng, giả định, suy luận và kết luận.
- Xác định chính xác định nghĩa chỉ số, đơn vị, mẫu số, thời gian, đối tượng và phương pháp thu thập.
- Nhận diện sai số, thiên lệch chọn mẫu, dữ liệu thiếu, yếu tố gây nhiễu và cách số tổng hợp che khuất khác biệt.
- Hiểu mức cơ bản về khoảng tin cậy, ý nghĩa thống kê, ý nghĩa thực tế và sự khác nhau giữa tương quan với nhân quả.
- Thiết kế và báo cáo benchmark thuật toán, hiệu năng hệ thống hoặc thử nghiệm sản phẩm trung thực, có khả năng tái kiểm tra.
- Viết kết luận đúng mức bằng chứng và nêu rõ việc chưa biết, điều kiện áp dụng và bước kiểm chứng tiếp theo.

## 1. Số đo không tự nói lên sự thật

Một tuyên bố kỹ thuật thường có bốn tầng:

| Tầng | Ví dụ với hệ thống học trực tuyến | Cần kiểm tra |
| --- | --- | --- |
| **Quan sát thô** | Một yêu cầu API mất 120 ms theo bộ đo ở máy khách. | Bộ đo đặt ở đâu? Độ chính xác đồng hồ? Trạng thái mạng? |
| **Số đo hoặc thống kê** | Trung vị thời gian phản hồi của tám yêu cầu là 120 ms. | Tám yêu cầu nào? Cách tính trung vị? Có trường hợp bị bỏ không? |
| **Diễn giải** | Trong tám lần đo này, phiên bản mới có trung vị thấp hơn phiên bản cũ. | Điều kiện thử có so sánh được không? Có biến nhiễu không? |
| **Kết luận hành động** | Nên triển khai phiên bản mới cho mọi người. | Có thêm bằng chứng về lỗi, tải thực, chi phí và ảnh hưởng người dùng không? |

Sai lầm xuất hiện khi chuyển quá nhanh từ một tầng sang tầng sau. Từ “trung vị tám lần đo thấp hơn” chưa đủ để khẳng định “luôn nhanh hơn”, càng chưa đủ để khẳng định “người dùng chắc chắn hài lòng hơn”.

**Bằng chứng (evidence)** là quan sát, số liệu, phép tính hoặc tài liệu có thể dùng để hỗ trợ hay phản bác một nhận định. **Kết luận (claim)** là điều chúng ta phát biểu về hệ thống hoặc thế giới. Một kết luận tốt cần tương xứng với **chất lượng, độ bao phủ và giới hạn** của bằng chứng.

### 1.1. Các tầng chắc chắn không giống nhau

- **Định nghĩa hoặc suy diễn toán học:** nếu tiền đề đúng, kết luận được suy ra bằng logic. Ví dụ, một vòng lặp duyệt từng phần tử của mảng độ dài n đúng một lần có số lần lặp là n trong mô hình mô tả.
- **Kết quả kiểm thử:** chương trình trả ra đầu ra mong đợi với những đầu vào đã kiểm tra. Điều này không chứng minh chương trình đúng với mọi đầu vào có thể có.
- **Quan sát thực nghiệm:** thời gian, lỗi hoặc hành vi được đo trong một môi trường và khoảng thời gian. Có thể bị ảnh hưởng bởi trạng thái hệ thống và cách lấy mẫu.
- **Ước lượng thống kê:** dùng mẫu để suy luận về quần thể hoặc hành vi tương lai, kèm sự không chắc chắn theo mô hình và cách lấy mẫu.
- **Giả thuyết nhân quả:** một thay đổi gây ra kết quả quan sát. Cần thiết kế kiểm chứng và loại trừ các giải thích thay thế ở mức phù hợp.

Câu “thuật toán có độ phức tạp O(n log n)” là khẳng định về **mức tăng tiệm cận của chi phí theo mô hình**, không trực tiếp chứng minh thời gian thực thi trên mọi máy đều thấp hơn thuật toán O(n²). Với dữ liệu nhỏ, hằng số, cấp phát bộ nhớ, bộ nhớ đệm và triển khai có thể tạo kết quả ngược lại.

## 2. Xác định thước đo trước khi xem kết quả

Một chỉ số chỉ có ý nghĩa khi có **định nghĩa vận hành**: quy tắc cụ thể để biến khái niệm cần đánh giá thành phép đo có thể lặp lại.

Ví dụ, “hệ thống nhanh” là mục tiêu mơ hồ. Một thước đo cụ thể hơn là: “thời gian từ khi ứng dụng gửi yêu cầu GET lấy tiến độ đến khi nhận đủ phản hồi, tính bằng mili giây, đo ở phía máy khách, cho các yêu cầu hợp lệ trong khung giờ kiểm thử”.

### 2.1. Sáu câu hỏi bắt buộc

1. **Đo điều gì?** Tên chỉ số, định nghĩa chính xác, cách ghi nhận thành công và thất bại.
2. **Đo trên đối tượng nào?** Người dùng, phiên, request, bài kiểm tra, thiết bị, địa điểm hay nhóm dữ liệu.
3. **Đơn vị và mức chi tiết?** ms, giây, MiB, yêu cầu/giây, phần trăm hay điểm phần trăm; độ chính xác dụng cụ.
4. **Mẫu số là gì?** Tính trên tất cả yêu cầu hay chỉ yêu cầu thành công? Trên người học đã đăng ký hay chỉ người hoạt động?
5. **Khi nào và ở đâu?** Khoảng đo, múi giờ, hệ điều hành, mạng, tải, cấu hình máy, phiên bản chương trình.
6. **Xử lý trường hợp thiếu hoặc bất thường ra sao?** Timeout, null, lần thử thất bại, dữ liệu trùng, ngoại lệ và cách loại bỏ được quyết định trước.

| Mục tiêu | Định nghĩa dễ gây hiểu nhầm | Định nghĩa có thể kiểm tra |
| --- | --- | --- |
| Tăng hiệu năng API | “API rất nhanh” | Trung vị và p95 thời gian phản hồi phía client của endpoint đã nêu, trên tập request và tải xác định. |
| Giảm lỗi | “Hầu như không có lỗi” | Số yêu cầu trả mã 5xx chia cho tổng số yêu cầu hợp lệ trong cửa sổ quan sát, nêu rõ timeout và retry. |
| Tăng hoàn thành bài | “Tỷ lệ hoàn thành cao” | Số người học được phân bổ vào nhóm và hoàn thành trong 7 ngày chia cho tổng số người được phân bổ đủ điều kiện; theo quy tắc thí nghiệm. |
| Giảm dùng bộ nhớ | “Ít RAM hơn” | Bộ nhớ resident set size hoặc peak heap theo định nghĩa công cụ, chạy cùng đầu vào và môi trường. |
| Đo tính chính xác mô hình | “Đúng 98%” | Chỉ số, lớp dự đoán, tập kiểm tra độc lập, phân bố nhãn và cách xử lý trường hợp không kết luận. |

Không được đánh tráo **tỷ lệ**, **điểm phần trăm** và **số tuyệt đối**. Tỷ lệ hoàn thành từ 40% lên 44% là tăng **4 điểm phần trăm**, tương đương **tăng tương đối 10%** so với mốc 40%. Viết “tăng 10 điểm phần trăm” là sai.

### 2.2. Mẫu số có thể làm thay đổi cả câu chuyện

Giả sử ứng dụng nhận 1.000 yêu cầu, trong đó 950 thành công, 30 trả lỗi và 20 timeout.

- Tỷ lệ thành công tính trên **toàn bộ yêu cầu**: 950/1.000 = 95%.
- Tỷ lệ thành công tính trên **yêu cầu có phản hồi**: 950/980 ≈ 96,94%.

Hai con số không mâu thuẫn về phép tính, nhưng trả lời **hai câu hỏi khác nhau**. Nếu báo cáo “thành công 96,94%” mà không nêu đã loại 20 timeout, người đọc dễ đánh giá hệ thống tốt hơn thực tế trải nghiệm.

Đối với thời gian phản hồi, nếu chỉ tính request thành công và bỏ timeout, trung bình có thể giảm ngay cả khi người dùng gặp lỗi nhiều hơn. Cần báo cáo **thời gian phản hồi cùng với tỷ lệ lỗi và timeout**.

## 3. Độ chính xác, độ chụm và sai số

Trong đo lường, **độ chính xác (accuracy)** chỉ mức gần với giá trị đúng hoặc chuẩn tham chiếu, còn **độ chụm (precision)** chỉ mức gần nhau của những lần đo lặp lại. Chúng không giống nhau.

Ví dụ, một công cụ đo latency nhiều lần đều cho kết quả quanh 100 ms (độ chụm cao), trong khi công cụ âm thầm cộng thêm 20 ms chi phí đo vào mỗi lần ghi nhận (độ chính xác thấp). Ngược lại, phép đo nhiễu mạnh có thể dao động rộng dù trung bình gần giá trị thực.

Các nguồn sai số thường gặp:

| Nguồn | Biểu hiện | Cách giảm hoặc mô tả |
| --- | --- | --- |
| **Sai số hệ thống (bias)** | Công cụ luôn cộng thời gian khởi tạo hoặc bỏ một đoạn xử lý. | Kiểm tra phạm vi đo, hiệu chuẩn và so với công cụ tham chiếu. |
| **Nhiễu ngẫu nhiên** | Thời gian thay đổi theo lịch CPU, mạng, cache. | Lặp lại, dùng phân phối, ghi điều kiện và khoảng bất định. |
| **Giới hạn độ phân giải** | Đồng hồ chỉ phân biệt đến một mức thời gian nhất định. | Dùng đồng hồ monotonic phù hợp cho đo khoảng thời gian; không công bố quá nhiều chữ số. |
| **Sai lệch ghi nhận** | Bỏ mất log, ghi trùng retry hoặc sai múi giờ. | Định danh sự kiện, giám sát dữ liệu thiếu, đồng bộ và đối chiếu. |
| **Thiên lệch do công cụ đo** | Profiler hoặc tracing làm tăng chi phí chạy. | Đánh giá overhead, tách phép đo chẩn đoán và benchmark. |
| **Thay đổi môi trường** | Khác phần cứng, tải, phiên bản thư viện hoặc trạng thái cache. | Kiểm soát hoặc ghi rõ biến thay đổi; thử nhiều môi trường nếu cần khái quát. |

### 3.1. Không báo cáo độ chính xác giả

Nếu thiết bị chỉ đo chính xác đến khoảng 1 ms, con số “123,456789 ms” có thể tạo cảm giác chính xác không có thật. Dù phần mềm định dạng nhiều chữ số, **không chắc những chữ số đó phản ánh độ tin cậy của đo lường**.

Phân biệt:

- **Độ phân giải:** bước nhỏ nhất công cụ hiển thị hoặc phát hiện.
- **Độ chính xác:** khoảng cách tới giá trị đúng; cần có chuẩn hoặc cách đánh giá phù hợp.
- **Độ biến thiên:** mức dao động giữa các lần hoặc các đối tượng.
- **Độ bất định:** phạm vi hợp lý của giá trị hoặc kết luận theo giả định và phương pháp đã chọn.

Thay vì chỉ viết “trung bình 127,321 ms”, nên nêu số mẫu, cách lấy mẫu, độ phân tán và phạm vi áp dụng. Với phép đo hiệu năng, phân phối latency thường lệch về phía giá trị lớn; **trung vị và các phân vị** có thể hữu ích hơn chỉ một số trung bình.

## 4. Hiểu phân phối trước khi tóm tắt

Giả sử latency của 8 yêu cầu (ms) là:

~~~text
60, 62, 64, 65, 66, 68, 70, 300
~~~

Ta có:

- **Trung bình số học:** 755/8 = 94,375 ms.
- **Trung vị:** (65 + 66)/2 = 65,5 ms.
- **Giá trị lớn nhất:** 300 ms.

Nếu chỉ công bố trung vị, người đọc có thể không biết một yêu cầu mất 300 ms. Nếu chỉ công bố trung bình, họ cũng không hình dung đúng phần lớn yêu cầu nằm gần 60–70 ms. Hãy chọn **một bộ thống kê phù hợp với mục đích**, không tùy tiện chọn con số làm sản phẩm trông đẹp nhất.

**Phân vị p95** thường được hiểu là một ngưỡng mà khoảng 95% giá trị quan sát không vượt quá theo phương pháp định nghĩa phân vị được chọn. Cách nội suy phân vị của các thư viện có thể khác nhau, đặc biệt khi cỡ mẫu nhỏ; với chỉ 8 mẫu, p95 rất thiếu ổn định và không đủ để phát biểu chắc chắn về đuôi phân phối. Khi báo cáo p95/p99, cần nêu cỡ mẫu và cách tính; để nghiên cứu latency đuôi, phải thu thập dữ liệu đủ đại diện.

### 4.1. Không xóa ngoại lệ tùy tiện

Giá trị 300 ms có thể là:

- Lỗi đo đã được chứng minh, chẳng hạn đồng hồ sai hoặc sự kiện ghi trùng.
- Một yêu cầu thực sự gặp tắc nghẽn, GC, truy vấn chậm hoặc mạng yếu.
- Một trường hợp thuộc nhóm người dùng mà benchmark hiện tại đang bỏ sót.

Chỉ trường hợp đầu có thể có lý do hợp lệ để loại theo **quy tắc chất lượng dữ liệu**, và vẫn nên báo cáo số mẫu bị loại. Hai trường hợp còn lại là thông tin có giá trị về hệ thống. Không nên âm thầm bỏ “outlier” chỉ vì nó làm kết quả xấu đi.

### 4.2. Hình ảnh và biểu đồ cũng phải trung thực

Biểu đồ có thể khiến dữ liệu chênh lệch ít trông như chênh lệch lớn nếu trục tung bị cắt; ngược lại có thể che khuất thay đổi quan trọng bằng thang quá rộng. Biểu đồ cần ghi rõ đơn vị, trục, thời gian, số mẫu và phương pháp gộp dữ liệu. Với biểu đồ cột biểu diễn độ lớn tuyệt đối, trục gốc 0 thường giúp tránh bóp méo; với biểu đồ thời gian hoặc phân tích sai khác nhỏ, trục rút gọn có thể hữu ích **nếu được ghi rõ và giải thích**.

## 5. Mẫu đo và tính đại diện

**Mẫu** là phần dữ liệu thực sự được quan sát; **quần thể mục tiêu** là tập đối tượng ta muốn kết luận đến. Khó khăn không chỉ là mẫu ít hay nhiều, mà là mẫu có đại diện cho quần thể không.

Những sai lệch quan trọng:

- **Thiên lệch chọn mẫu:** chỉ đo trên người dùng có thiết bị mạnh nhưng khái quát đến tất cả người dùng.
- **Thiên lệch sống sót (survivorship bias):** chỉ phân tích các phiên học hoàn tất, bỏ qua người dùng rời ứng dụng vì chậm hoặc lỗi.
- **Thiên lệch không phản hồi:** chỉ người hài lòng trả lời khảo sát; kết quả không đại diện cho toàn bộ người học.
- **Thiên lệch thời gian:** benchmark lúc ít tải nhưng kết luận cho giờ cao điểm.
- **Thiên lệch gán nhóm:** bản mới được thử ở người dùng mới, bản cũ dùng ở người dùng lâu năm.
- **Thiếu dữ liệu có hệ thống:** thiết bị mạng yếu dễ mất sự kiện hơn, khiến dữ liệu ghi nhận trông “nhanh” một cách giả tạo.

**Lặp lại nhiều lần không tự sửa được thiên lệch.** Chạy 1 triệu phép đo trên một máy chủ nhàn rỗi không chứng minh hệ thống sẽ đáp ứng giống vậy khi nhiều người truy cập cùng lúc.

### 5.1. Số tổng hợp có thể che khuất nhóm khác nhau: nghịch lý Simpson

Giả sử hai cách dạy A và B được thử trên nhóm bài dễ và bài khó:

| Cách dạy | Bài dễ: hoàn thành | Bài khó: hoàn thành | Tổng cộng |
| --- | --- | --- | --- |
| A | 81/90 = **90%** | 3/10 = **30%** | 84/100 = **84%** |
| B | 19/20 = **95%** | 32/80 = **40%** | 51/100 = **51%** |

B có tỷ lệ hoàn thành cao hơn **trong từng nhóm bài dễ và khó**, nhưng tỷ lệ chung lại thấp hơn vì B có nhiều người học nhóm khó hơn. Đây là ví dụ về **nghịch lý Simpson**: xu hướng trong các nhóm có thể khác hoặc đảo chiều khi gộp dữ liệu do cấu trúc phân bố nhóm.

Bảng này **không chứng minh** B tốt hơn về nhân quả vì cách gán nhóm, năng lực người học và những yếu tố khác chưa được kiểm soát. Nó chứng minh rằng **mẫu số và thành phần nhóm** phải được nêu rõ trước khi so sánh một con số tổng hợp.

Khi tổng hợp dữ liệu, nên kiểm tra các lát cắt liên quan đến mục đích: loại bài, thiết bị, khu vực mạng, nhóm tải, phiên bản phần mềm hoặc điều kiện tiếp cận. Tuy nhiên, tránh tùy tiện chia rất nhiều nhóm rồi chỉ công bố nhóm có kết quả đẹp; điều đó lại tạo vấn đề chọn lọc.

## 6. Tương quan không đồng nghĩa quan hệ nhân quả

Nếu dữ liệu cho thấy người học xem nhiều video thường có điểm cao hơn, ta có thể nói **hai đại lượng có mối liên hệ trong tập quan sát**. Không thể lập tức kết luận **xem video làm tăng điểm**.

Các cách giải thích khác gồm:

- Người có động lực học tốt hơn vừa xem video nhiều hơn vừa đạt điểm cao hơn.
- Người đã có nền tảng kiến thức tốt có xu hướng xem video theo cách khác.
- Nền tảng đề xuất video khác nhau cho nhóm người học khác nhau.
- Chỉ những người học tích cực được ghi đủ dữ liệu.

Những yếu tố ảnh hưởng đồng thời đến biến quan tâm và kết quả gọi là **yếu tố gây nhiễu (confounders)**. Muốn đánh giá tác động của một thay đổi, cần lựa chọn thiết kế phù hợp: thí nghiệm phân nhóm ngẫu nhiên khi có thể và có đạo đức, kiểm soát điều kiện, phân tích các yếu tố gây nhiễu, hoặc phương pháp nhân quả quan sát với giả định rõ ràng.

~~~mermaid
flowchart LR
    M["Động lực học tập"] --> V["Số video đã xem"]
    M --> S["Điểm kiểm tra"]
    V -. "Có thể có tác động cần kiểm chứng" .-> S
~~~

Mũi tên nét đứt chỉ **giả thuyết cần kiểm chứng**, không khẳng định đã chứng minh. Biểu đồ nhắc ta rằng quan sát V tăng cùng S chưa đủ để tách tác động của V khỏi M.

### 6.1. Phân biệt mô tả, dự đoán và nhân quả

| Loại câu hỏi | Ví dụ | Dạng bằng chứng |
| --- | --- | --- |
| **Mô tả** | Trong tháng qua, bao nhiêu người hoàn thành bài? | Dữ liệu quan sát đã kiểm tra và định nghĩa chỉ số. |
| **Dự đoán** | Những người nào có khả năng hoàn thành bài tuần tới? | Mô hình được đánh giá trên dữ liệu tương ứng, có chỉ số sai số. |
| **Nhân quả** | Thay giao diện có làm tăng tỷ lệ hoàn thành không? | Thí nghiệm hoặc thiết kế nhân quả có giả định và kiểm chứng phù hợp. |

Một mô hình có khả năng **dự đoán** tốt không tự cho biết nên **can thiệp** thế nào để thay đổi kết quả. Những đặc trưng dự đoán mạnh có thể không phải nguyên nhân hoặc không thể thay đổi một cách thích hợp.

## 7. Mức độ chắc chắn và khoảng tin cậy

Với một mẫu hữu hạn, kết quả thống kê có **độ không chắc chắn do lấy mẫu**. Khi thay đổi mẫu nhưng giữ cùng quy trình, số đo có thể thay đổi. Để diễn đạt độ bất định, có thể dùng khoảng tin cậy hoặc phương pháp khác tùy mô hình.

### 7.1. Ví dụ một thử nghiệm A/B nhỏ

Giả sử hai nhóm được gán độc lập vào giao diện A và B, mỗi nhóm có 100 người đủ điều kiện và tất cả đều được theo dõi đúng kỳ hạn.

- Nhóm A: 51/100 người hoàn thành, tỷ lệ **51%**.
- Nhóm B: 55/100 người hoàn thành, tỷ lệ **55%**.
- Chênh lệch B trừ A: **4 điểm phần trăm**.
- Mức tăng tương đối so với A: \(4/51 \approx 7{,}84\%\).

Có thể phát biểu chắc chắn rằng **trong mẫu quan sát**, B đạt tỷ lệ cao hơn A 4 điểm phần trăm. Nhưng chưa nên kết luận B chắc chắn tốt hơn cho quần thể người dùng.

Dưới giả định mẫu độc lập và ước lượng gần đúng chuẩn cho chênh lệch hai tỷ lệ, sai số chuẩn được tính:

\[
SE \approx \sqrt{\frac{0.51(1-0.51)}{100}+\frac{0.55(1-0.55)}{100}}
\approx 0.0705.
\]

Khoảng tin cậy hai phía 95% theo xấp xỉ này cho chênh lệch \(p_B-p_A\) là:

\[
0.04\ \pm\ 1.96\times 0.0705
\approx [-0.098,\ 0.178].
\]

Nghĩa là **khoảng ước lượng từ -9,8 đến +17,8 điểm phần trăm**. Khoảng chứa cả giá trị 0 và giá trị âm, cho thấy bằng chứng từ mẫu này **chưa đủ mạnh để kết luận B cải thiện tỷ lệ hoàn thành** theo cách đánh giá vừa nêu. Đây chỉ là phép xấp xỉ minh họa, không thay thế thiết kế phân tích thực nghiệm với quy tắc lấy mẫu, kiểm định và xử lý dữ liệu đúng.

### 7.2. Hiểu đúng câu “khoảng tin cậy 95%”

Trong cách hiểu tần suất (frequentist), một **quy trình tạo khoảng tin cậy 95%**, khi được lặp lại trên nhiều mẫu theo các giả định, sẽ tạo ra các khoảng chứa tham số quần thể thật khoảng 95% số lần trong dài hạn. Không nên diễn đạt máy móc rằng “sau khi đã tính khoảng này, có xác suất 95% tham số cố định nằm trong chính khoảng đó” nếu đang dùng định nghĩa tần suất. Diễn giải xác suất trực tiếp cho tham số thuộc một khuôn khổ khác, chẳng hạn khoảng hậu nghiệm Bayesian với giả định của mô hình được nêu rõ.

Độ tin cậy của khoảng còn phụ thuộc vào cách lấy mẫu, tính độc lập, mô hình, tính đầy đủ của dữ liệu và việc có chọn phân tích sau khi nhìn kết quả không. **Khoảng hẹp nhưng dựa trên mẫu thiên lệch không trở thành bằng chứng tốt chỉ vì nó hẹp.**

### 7.3. P-value, ý nghĩa thống kê và ý nghĩa thực tế

- **P-value** trong một kiểm định là xác suất, theo mô hình và giả thuyết không đang xét, quan sát được thống kê kiểm định ít nhất cực đoan như kết quả đã thấy. Nó **không** phải xác suất giả thuyết không đúng.
- **Ý nghĩa thống kê** là kết quả của một quy tắc kiểm định dưới giả định và ngưỡng đã định. Nó **không** nói kích thước tác động lớn hay đáng triển khai.
- **Ý nghĩa thực tế** hỏi liệu tác động có đủ lớn, đủ ổn định và đủ lợi ích để thay đổi quyết định, tính đến chi phí, rủi ro và trải nghiệm người dùng.
- **Thiếu bằng chứng về khác biệt** không đồng nghĩa đã chứng minh hai phương án tương đương. Muốn kết luận tương đương hoặc không thua kém, phải thiết kế phép thử và biên tương đương phù hợp.

Ví dụ, một cải thiện 1 ms có thể có ý nghĩa với một tác vụ chạy hàng tỷ lần mỗi ngày, nhưng ít quan trọng với thao tác người dùng vốn mất vài giây. Ngược lại, giảm 0,1% lỗi có thể rất giá trị nếu hệ thống phục vụ hàng triệu yêu cầu quan trọng.

### 7.4. Kiểm tra nhiều lần làm tăng nguy cơ nhận nhầm

Nếu nhóm phát triển thử 30 biến thể, liên tục xem kết quả rồi chỉ công bố phép thử có vẻ thành công, khả năng gặp khác biệt do ngẫu nhiên tăng. Những thực hành cần tránh gồm:

- Chọn ngưỡng hoặc mốc dừng sau khi xem kết quả mà vẫn báo như đã chọn trước.
- Thử nhiều chỉ số, nhiều phân nhóm rồi chỉ đưa ra chỉ số đẹp.
- Chỉ công bố lần benchmark nhanh nhất.
- Đổi cách tính hoặc loại các bản ghi bất lợi mà không nói rõ.

Nên xác định trước **chỉ số chính, giả thuyết, cỡ mẫu hoặc quy tắc dừng, quy tắc loại dữ liệu và phân tích dự kiến**. Nếu phát hiện mới xuất hiện khi khám phá dữ liệu, hãy gọi đó là **phân tích thăm dò** và kiểm chứng lại với dữ liệu độc lập khi cần.

## 8. Đọc đúng các chỉ số đánh giá mô hình

Một mô hình phân loại có thể công bố “accuracy 98%” nhưng vẫn đưa ra nhiều cảnh báo sai hoặc bỏ lọt trường hợp quan trọng. Ta cần biết phân bố nhãn và loại sai sót nào có hậu quả lớn hơn.

Giả sử trong 1.000 yêu cầu, có 50 yêu cầu thật sự cần xem xét thêm và 950 yêu cầu bình thường. Mô hình có kết quả:

| | Thực sự cần xem xét | Thực sự bình thường |
| --- | ---: | ---: |
| **Mô hình cảnh báo** | TP = 45 | FP = 15 |
| **Mô hình không cảnh báo** | FN = 5 | TN = 935 |

Khi đó:

\[
\text{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}=\frac{980}{1000}=98\%.
\]

\[
\text{Precision}=\frac{TP}{TP+FP}=\frac{45}{60}=75\%.
\]

\[
\text{Recall}=\frac{TP}{TP+FN}=\frac{45}{50}=90\%.
\]

**Diễn giải:** mô hình đúng 98% trên tập kiểm thử, nhưng **một phần tư cảnh báo là sai** (15/60), và **bỏ sót 10% trường hợp thật sự cần xem xét** (5/50). Con số nào quan trọng hơn phụ thuộc mục đích và chi phí của FP/FN. Trong hệ thống xử lý người dùng, sai cảnh báo còn có thể dẫn đến phiền hà hoặc đối xử không công bằng.

Một bộ phân loại luôn dự đoán “bình thường” trong cùng tập này sẽ đạt **accuracy 95%** nhưng **recall bằng 0%** cho lớp cần xem xét. Vì vậy, chỉ số accuracy riêng lẻ không mô tả đầy đủ chất lượng.

Cần kiểm tra thêm dữ liệu huấn luyện và kiểm thử có tách biệt đúng không, tập kiểm thử có đại diện không, thay đổi tỷ lệ lớp sẽ ảnh hưởng precision ra sao, ngưỡng dự đoán được chọn thế nào, và sai lệch có tập trung vào nhóm người dùng cụ thể không.

## 9. Benchmark thuật toán và hệ thống một cách trung thực

Benchmark là thí nghiệm có quy tắc để so sánh hiệu năng. Cần tách **mức tăng độ phức tạp tiệm cận**, **thời gian thực thi thực nghiệm**, **mức dùng tài nguyên** và **chất lượng kết quả**.

### 9.1. Đo theo một quy trình có thể lặp lại

1. **Xác định câu hỏi.** Ví dụ: một tối ưu truy vấn có làm giảm thời gian phản hồi trên bộ dữ liệu thực tế hay không?
2. **Chọn thước đo.** Latency phía client hoặc server, p50/p95, throughput, lỗi, bộ nhớ, CPU; chỉ số nào là chính?
3. **Xác định workload.** Kích thước dữ liệu, phân bố khóa, tỷ lệ đọc/ghi, số người dùng đồng thời và tỷ lệ cache hit.
4. **Ghi điều kiện.** CPU, RAM, hệ điều hành, database, cấu hình, phiên bản mã, kết nối mạng, lịch chạy.
5. **Kiểm soát biến.** Chạy so sánh dưới tải tương đương, xử lý warm-up và cache theo quy tắc công bố; nếu có thể, đảo thứ tự chạy để giảm ảnh hưởng thời gian.
6. **Lặp lại hợp lý.** Thu đủ lần và đủ thời điểm để thấy biến thiên; không chọn lần nhanh nhất.
7. **Phân tích kết quả.** Đưa phân phối, kích thước tác động, chi phí tài nguyên và mức không chắc chắn, kiểm tra lỗi.
8. **Ghi nhận ngoại lệ.** Mọi lần bị loại, lỗi công cụ, timeout, thay đổi môi trường và hạn chế cần được ghi rõ.

Ví dụ, tối ưu thuật toán từ O(n²) xuống O(n log n) thường hứa hẹn giảm tốc độ tăng chi phí với n đủ lớn, nhưng benchmark phải xác định phạm vi n, cấu trúc dữ liệu, hằng số và bộ nhớ. Một bảng kết quả trên n = 10 không đủ để xác nhận hành vi với n = 10⁶.

### 9.2. Ví dụ đo hai phiên bản API

Giả sử nhóm kỹ thuật ghi thời gian phản hồi (ms) của 8 yêu cầu với bản cũ và bản mới:

| Lần đo | Cũ (ms) | Mới (ms) |
| ---: | ---: | ---: |
| 1 | 180 | 120 |
| 2 | 170 | 115 |
| 3 | 160 | 125 |
| 4 | 155 | 110 |
| 5 | 165 | 130 |
| 6 | 170 | 120 |
| 7 | 175 | 115 |
| 8 | 185 | 125 |

Trung vị bản cũ là **170 ms**; bản mới là **120 ms**. Mức giảm trung vị quan sát là **50 ms**, tương đương khoảng **29,4%** so với bản cũ. Có thể tính lại bằng Python:

~~~python
from statistics import median

old_ms = [180, 170, 160, 155, 165, 170, 175, 185]
new_ms = [120, 115, 125, 110, 130, 120, 115, 125]

old_median = median(old_ms)
new_median = median(new_ms)
relative_reduction = (old_median - new_median) / old_median * 100

print(f"Cu: {old_median:.1f} ms")
print(f"Moi: {new_median:.1f} ms")
print(f"Giam: {old_median - new_median:.1f} ms")
print(f"Giam tuong doi: {relative_reduction:.1f}%")
~~~

Đây là **bộ dữ liệu minh họa**, không phải kết quả benchmark thực tế. Tám lần đo chưa đủ để kết luận bản mới sẽ nhanh hơn 29,4% trên mọi điều kiện. Chưa biết tải đồng thời, warm-up, cache, kết nối, kích thước đáp ứng, tỷ lệ lỗi và số lần chạy lặp giữa các đợt thử. Cũng không nên lấy mức giảm của hai **trung vị** làm “mức giảm ở từng request”; đó là hai khái niệm khác nhau.

**Cách viết phù hợp:** “Trong tám yêu cầu minh họa, trung vị latency giảm từ 170 ms xuống 120 ms (khoảng 29,4%). Cần đo trên workload đại diện, nhiều lần và kiểm tra p95, lỗi, CPU, bộ nhớ trước khi khái quát.”

**Cách viết vượt bằng chứng:** “Tối ưu bảo đảm mọi người dùng có tốc độ nhanh hơn 29,4%.”

### 9.3. Throughput và latency không thay thế nhau

- **Latency:** thời gian một yêu cầu trải qua.
- **Throughput:** lượng công việc hoàn tất trong một đơn vị thời gian, ví dụ request/giây.
- **Concurrency:** số công việc cùng đang xử lý hoặc đang chờ trong hệ thống.
- **Tỷ lệ lỗi/timeout:** phần tác vụ không hoàn tất theo điều kiện định nghĩa.

Một phiên bản có throughput cao hơn vẫn có thể khiến nhiều người dùng chờ lâu hơn nếu hàng đợi kéo dài. Khi hệ thống tiệm cận giới hạn tài nguyên, p95/p99 có thể tăng mạnh dù thời gian trung bình chưa thay đổi nhiều. Vì vậy, kết luận hiệu năng phải nêu **mục tiêu, tải và ràng buộc**, không chỉ tuyên bố “nhanh hơn”.

## 10. Truy nguyên bằng chứng và khả năng tái kiểm tra

Dữ liệu và phép tính nên có **nguồn gốc** để người khác có thể kiểm tra lại kết luận. Đây là một phần của trách nhiệm nghề nghiệp, đặc biệt khi báo cáo được dùng để quyết định triển khai, đánh giá nhân sự, phân loại người dùng hoặc ưu tiên nguồn lực.

Một hồ sơ đo lường nên chứa:

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Câu hỏi và giả thuyết | Điều muốn kiểm tra; kết quả thế nào được coi là cải thiện. |
| Đối tượng và cách lấy mẫu | Ai/cái gì được đo; thời gian; phạm vi; phân bổ nhóm; dữ liệu bị thiếu. |
| Định nghĩa chỉ số | Tử số, mẫu số, đơn vị, cách tính, cửa sổ và điều kiện loại trừ. |
| Phiên bản | Commit, cấu hình, dữ liệu, schema, công cụ, môi trường liên quan. |
| Bản ghi gốc hoặc tham chiếu | Dữ liệu đủ để xác minh trong giới hạn quyền riêng tư và lưu giữ. |
| Cách xử lý | Làm sạch, gộp nhóm, chuẩn hóa, xử lý timeout, dữ liệu trùng và ngoại lệ. |
| Kết quả | Số mẫu, thống kê, chênh lệch, phân phối, khoảng bất định khi phù hợp. |
| Hạn chế | Những điều không đo được, thiên lệch chưa giải quyết, độ bao phủ. |
| Kết luận và quyết định | Chính xác bằng chứng hỗ trợ điều gì, ai phê duyệt và sẽ kiểm chứng ra sao. |

Một bản tóm tắt dạng máy đọc được có thể như sau:

~~~yaml
experiment_id: lesson-cache-benchmark
goal: So sánh latency API đọc tiến độ sau thay đổi cache
primary_metric: median_client_latency_ms
sample_size_per_variant: 8
scope: Workload minh họa, không phải dữ liệu sản xuất
old_median_ms: 170
new_median_ms: 120
observed_relative_reduction_percent: 29.4
uncertainty: Chưa ước lượng khoảng tin cậy; mẫu nhỏ
limitations:
  - Chưa đo p95 có độ tin cậy đủ
  - Chưa đánh giá tải đồng thời và lỗi
  - Chưa kiểm tra nhiều môi trường mạng
claim: Trung vị thấp hơn trong 8 phép đo minh họa
~~~

Bản tóm tắt trên **không đủ** để tái lập một benchmark thực tế vì chưa chứa cấu hình và dữ liệu nguồn; nó minh họa cách viết kết luận có giới hạn, không che việc chưa kiểm chứng.

### 10.1. Giữ bằng chứng không đồng nghĩa giữ mọi dữ liệu cá nhân

Khi cần số liệu người học, nhóm kỹ thuật phải cân bằng việc truy nguyên với quyền riêng tư:

- Chỉ lấy trường dữ liệu cần cho mục đích đo; ưu tiên tập hợp hoặc giảm định danh khi phù hợp.
- Phân quyền truy cập, đặt thời hạn lưu và bảo vệ tập dữ liệu phân tích.
- Không tự động đưa email, token, bài làm đầy đủ hoặc lịch sử thao tác nhạy cảm vào báo cáo.
- Bảo vệ bí mật hệ thống khi chia sẻ benchmark, đồng thời công khai đủ **phương pháp và điều kiện** để người khác đánh giá.
- Nếu phân tích nhóm nhỏ, cân nhắc nguy cơ suy ra thông tin của từng người từ thống kê tổng hợp.

Việc lưu toàn bộ log vô thời hạn “cho minh bạch” có thể tạo rủi ro lớn hơn lợi ích. Hồ sơ chứng minh có thể dùng tham chiếu, phiên bản, thống kê và dữ liệu có thời hạn, tùy mức rủi ro và yêu cầu pháp lý áp dụng.

## 11. Những biểu hiện thiếu trung thực trong báo cáo kỹ thuật

| Cách làm | Vì sao có vấn đề | Cách trình bày có trách nhiệm |
| --- | --- | --- |
| Chỉ chọn lần benchmark nhanh nhất | Loại bỏ biến thiên và che trường hợp chậm | Công bố quy tắc đo, số lần, phân phối và số liệu đầy đủ phù hợp. |
| Bỏ timeout khi tính tỷ lệ thành công mà không nói | Làm mẫu số nhỏ hơn, tăng tỷ lệ biểu kiến | Định nghĩa rõ mẫu số và báo cáo timeout riêng. |
| Viết “A gây ra B” từ dữ liệu tương quan | Có thể tồn tại biến gây nhiễu hoặc chiều tác động ngược | Viết “A liên quan đến B trong dữ liệu quan sát”; đề xuất cách thử nhân quả. |
| Chọn p-value thấp nhất trong nhiều phép thử | Tăng nguy cơ phát hiện giả | Nêu số phép thử, quy tắc đã định và cách xử lý so sánh nhiều lần. |
| Nói “không có khác biệt” khi kiểm định không có ý nghĩa | Không phát hiện khác biệt không phải chứng minh bằng nhau | Báo kích thước tác động, khoảng bất định, lực kiểm định và giới hạn. |
| Công bố accuracy mà giấu các lớp hiếm | Có thể che số lượng FN/FP có hậu quả lớn | Báo confusion matrix, precision, recall và phân bố dữ liệu. |
| Dùng biểu đồ thiếu trục, đơn vị hoặc mẫu số | Dễ gây hiểu sai quy mô thay đổi | Ghi rõ trục, đơn vị, thời gian, kích thước mẫu và cách gộp. |
| Xem cỡ mẫu lớn là bảo đảm đúng | Mẫu lớn vẫn có thể bị thiên lệch hệ thống | Đánh giá cách chọn mẫu và độ bao phủ, ngoài cỡ mẫu. |
| Nêu kết quả tổng thể mà bỏ phân nhóm trọng yếu | Che ảnh hưởng khác nhau giữa nhóm hoặc cấu trúc nhóm | Kiểm tra và báo các phân nhóm có lý do rõ ràng. |
| Phát biểu chắc chắn dù giả định chưa kiểm tra | Người ra quyết định không thấy rủi ro | Ghi giả định, trường hợp ngoại lệ, mức tin cậy và kế hoạch xác nhận. |

**Trung thực với số đo** không đòi hỏi lúc nào cũng có bằng chứng hoàn hảo. Nó đòi hỏi **nói đúng thứ đã biết, chỉ rõ điều chưa biết và không che giấu kết quả bất lợi**.

## 12. Cách diễn đạt kết luận theo mức bằng chứng

Người viết báo cáo nên phân biệt các câu sau:

- **Mô tả chắc chắn trong dữ liệu đã thu:** “Trong 1.000 yêu cầu ghi nhận từ ngày X đến Y, 20 yêu cầu bị timeout theo tiêu chí Z.”
- **So sánh có giới hạn:** “Ở workload thử nghiệm này, trung vị latency của bản mới thấp hơn bản cũ; chưa đánh giá dưới tải cao.”
- **Ước lượng có độ bất định:** “Chênh lệch tỷ lệ hoàn thành ước lượng là 4 điểm phần trăm; khoảng tin cậy xấp xỉ 95% từ -9,8 đến +17,8 điểm phần trăm theo giả định đã nêu.”
- **Giả thuyết cần kiểm chứng:** “Cải thiện cache có thể giải thích phần latency giảm; cần đo cache hit, tải và các thay đổi đồng thời.”
- **Kết luận nhân quả có điều kiện:** “Trong thí nghiệm phân nhóm ngẫu nhiên được thực hiện và phân tích theo kế hoạch, việc bật tính năng X làm thay đổi chỉ số Y trong phạm vi người tham gia và điều kiện thử.” Chỉ dùng khi phương pháp thật sự hỗ trợ tuyên bố đó.

Một kết luận dễ kiểm chứng thường có cấu trúc:

> **Trong [đối tượng, thời gian và môi trường], bằng [thước đo và phương pháp], quan sát được [kết quả và mức biến thiên]; điều này hỗ trợ [kết luận giới hạn], nhưng chưa trả lời [điều chưa biết hoặc giả định].**

Không cần nhồi mọi thông tin kỹ thuật vào một câu cho người dùng cuối; có thể có bản tóm tắt và phụ lục phương pháp. Điều cốt lõi là **bản tóm tắt không mâu thuẫn với bằng chứng chi tiết**.

## 13. Tình huống thực hành: đề xuất triển khai bộ nhớ đệm mới

Một đội phát triển nền tảng học khoa học máy tính đã tối ưu truy vấn lấy tiến độ. Báo cáo đầu tiên ghi:

> “Bản mới nhanh hơn 30%, tăng trải nghiệm học tập và có thể triển khai ngay.”

Dữ liệu kèm theo chỉ gồm tám phép đo trong mục 9.2. Hãy kiểm tra tuyên bố này.

### 13.1. Đánh giá từng phần của kết luận

**“Nhanh hơn 30%”**: cần sửa. Dữ liệu cho thấy trung vị tám phép đo giảm khoảng 29,4%; chưa có bằng chứng hệ thống nhanh hơn cùng tỷ lệ đối với mọi người dùng hoặc mọi phân vị latency.

**“Tăng trải nghiệm học tập”**: chưa được đo trực tiếp. Có thể là giả thuyết hợp lý, nhưng trải nghiệm còn liên quan đến độ ổn định, lỗi, khả năng sử dụng, thời gian hiển thị và chất lượng chức năng.

**“Có thể triển khai ngay”**: là một **quyết định** cần thêm tiêu chí. Chưa biết thay đổi cache có làm trả dữ liệu cũ, sai quyền truy cập, tăng mức dùng bộ nhớ, tăng lỗi hoặc làm xấu p95 khi có nhiều người dùng hay không.

### 13.2. Báo cáo đã chỉnh sửa

> “Trong bộ dữ liệu đo thử gồm tám yêu cầu cho mỗi phiên bản, trung vị thời gian phản hồi giảm từ 170 ms xuống 120 ms, tương đương khoảng 29,4%. Đây là dấu hiệu ban đầu cho thấy tối ưu có triển vọng trong điều kiện thử này. Chưa đánh giá đầy đủ độ biến thiên, tỷ lệ lỗi, p95, tính đúng của dữ liệu cache và hiệu năng ở tải đại diện. Trước quyết định triển khai diện rộng, cần benchmark bổ sung và kiểm tra chức năng, phân quyền, độ nhất quán dữ liệu.”

### 13.3. Một kế hoạch kiểm chứng hợp lý

1. Chốt định nghĩa latency, lỗi, timeout, workload, chỉ số chính và mức thay đổi có ý nghĩa thực tế.
2. Kiểm thử tính đúng của tiến độ đọc từ cache sau cập nhật và thu hồi quyền, ngoài phép đo tốc độ.
3. Chuẩn bị tập dữ liệu và tải đại diện cho thiết bị, kích thước lớp học, giờ cao điểm.
4. Đo bản cũ và bản mới trong điều kiện so sánh được; ghi số lần chạy, cấu hình, warm-up, thứ tự chạy và ngoại lệ.
5. Phân tích phân phối và khoảng bất định phù hợp; đưa cả tỷ lệ lỗi, p95 và tài nguyên.
6. Triển khai theo phạm vi có kiểm soát nếu điều kiện chấp nhận đạt, theo dõi phản hồi thực tế và có phương án quay lui khi cần.

Kết quả mong đợi là **một báo cáo làm rõ điều đã kiểm chứng để người chịu trách nhiệm có thể ra quyết định**, không phải bằng mọi giá tạo ra câu chuyện lạc quan.

## 14. Bài tập tự kiểm tra

**Câu 1.** Một benchmark chạy 1.000.000 lần trên cùng một máy khi không có tải và luôn cho thời gian thấp. Có thể khẳng định API nhanh với mọi người dùng không?

**Gợi ý đáp án:** Không. Số lần đo lớn có thể giảm một phần nhiễu ngẫu nhiên ở môi trường đó, nhưng không giải quyết tính đại diện của thiết bị, mạng, tải hay dữ liệu thực tế. Cần định nghĩa quần thể mục tiêu và điều kiện đo.

**Câu 2.** Tỷ lệ lỗi tháng trước là 2%, tháng này là 1%. Mức giảm là bao nhiêu?

**Gợi ý đáp án:** Giảm **1 điểm phần trăm**; giảm tương đối **50%** so với mốc 2%. Cần kiểm tra mẫu số, tổng số request, loại lỗi và khác biệt về lưu lượng trước khi kết luận về nguyên nhân.

**Câu 3.** Một mô hình đạt accuracy 98% nhưng precision 75% với lớp cần cảnh báo. Có mâu thuẫn không?

**Gợi ý đáp án:** Không. Accuracy xét toàn bộ dự đoán; precision xét trong các dự đoán được cảnh báo có bao nhiêu cảnh báo đúng. Khi lớp cần cảnh báo hiếm, hai chỉ số có thể khác nhau lớn.

**Câu 4.** Khoảng tin cậy cho chênh lệch B trừ A là từ -9,8 đến +17,8 điểm phần trăm. Có chứng minh B tốt hơn A không?

**Gợi ý đáp án:** Chưa. Khoảng bao gồm mức giảm, không thay đổi và mức tăng. Kết luận còn tùy cách thiết kế, giả định và phương pháp tính; không được phát biểu “B chắc chắn tốt hơn”.

**Câu 5.** Thử 20 cách tính, chọn một cách cho kết quả đẹp nhất rồi chỉ báo cáo cách đó có gì sai?

**Gợi ý đáp án:** Đây là chọn lọc sau khi xem dữ liệu, có thể tăng nguy cơ nhận nhầm biến thiên ngẫu nhiên thành hiệu quả. Nên công khai quá trình khám phá, quy tắc chọn và kiểm chứng lại trên dữ liệu độc lập hoặc dùng phương pháp phù hợp cho nhiều phép so sánh.

**Câu 6.** Trong từng nhóm bài dễ và khó, B có tỷ lệ hoàn thành tốt hơn A, nhưng tỷ lệ chung của B lại thấp hơn. Có bất khả thi không?

**Gợi ý đáp án:** Không. Tỷ trọng người học mỗi nhóm khác nhau có thể gây nghịch lý Simpson. Cần kiểm tra thành phần mẫu và điều kiện gán nhóm; từ tỷ lệ này không tự suy ra tác động nhân quả.

**Câu 7.** Tại sao phải báo cả timeout khi đánh giá latency?

**Gợi ý đáp án:** Nếu các yêu cầu chậm nhất đều timeout và bị bỏ khỏi phép tính thời gian, hệ thống có thể trông nhanh hơn trong khi trải nghiệm tệ hơn. Cần nêu phạm vi tính latency và báo thất bại, timeout riêng.

## 15. Checklist dành cho người viết và người duyệt báo cáo kỹ thuật

- [ ] Câu hỏi nghiên cứu, mục tiêu sản phẩm và kết luận dự kiến được phát biểu rõ.
- [ ] Mỗi chỉ số có định nghĩa, đơn vị, tử số, mẫu số và quy tắc xử lý dữ liệu thiếu.
- [ ] Nêu đối tượng, cách chọn mẫu, số lượng mẫu, khoảng thời gian và môi trường đo.
- [ ] Có dấu vết dữ liệu, phiên bản mã, công cụ, cấu hình và các bước xử lý cần thiết để kiểm tra.
- [ ] Đã xem phân phối, biến thiên, ngoại lệ, lỗi và timeout; không chỉ chọn con số thuận lợi.
- [ ] Khi sử dụng thống kê suy luận, phương pháp và giả định được nêu; khoảng bất định được diễn giải đúng.
- [ ] Kích thước tác động được phân biệt với p-value, ý nghĩa thống kê và lợi ích thực tế.
- [ ] Không suy nhân quả từ tương quan khi thiếu thiết kế chứng minh phù hợp.
- [ ] Đã kiểm tra các phân nhóm hoặc nguồn thiên lệch quan trọng; nêu hạn chế khái quát.
- [ ] Các phân tích thăm dò, lần thử thất bại và thay đổi quy tắc được trình bày trung thực.
- [ ] Bảng và biểu đồ ghi rõ trục, đơn vị, thời gian, cách tính, số mẫu và nguồn.
- [ ] Dữ liệu cá nhân hoặc bí mật kỹ thuật được bảo vệ; không giữ thừa chỉ để có thêm số liệu.
- [ ] Kết luận chỉ khẳng định điều bằng chứng hỗ trợ, ghi rõ điều chưa biết và bước xác minh.
- [ ] Đề xuất triển khai cân nhắc cả tính đúng, lỗi, tác động người dùng, chi phí và phương án kiểm soát.

**Ghi nhớ:** Số đo là công cụ hỗ trợ lý luận chứ không thay thế lý luận. Trách nhiệm nghề nghiệp của kỹ sư khoa học máy tính là làm cho **phép đo có định nghĩa, bằng chứng có nguồn gốc và kết luận có giới hạn rõ ràng**. Khi còn chưa chắc chắn, cách làm có trách nhiệm là mô tả mức bất định và tiếp tục kiểm chứng, thay vì trình bày một con số như chân lý tuyệt đối.
