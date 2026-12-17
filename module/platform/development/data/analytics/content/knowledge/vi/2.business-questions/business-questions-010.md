# Viết problem statement cùng điều kiện và giới hạn phân tích

Trong **DATA_ANALYTICS**, bước đầu của một dự án không phải mở Python, R hay dựng dashboard, mà là xác định **vấn đề kinh doanh thực sự cần giải quyết**. Một *problem statement* (phát biểu vấn đề) tốt chuyển nhu cầu của người ra quyết định thành một câu hỏi có thể kiểm chứng bằng dữ liệu, đồng thời chỉ rõ điều kiện áp dụng, phạm vi và giới hạn của kết luận.

Bài học thuộc chương **Câu hỏi kinh doanh** này hướng dẫn viết problem statement để phục vụ toàn bộ quy trình: khám phá dữ liệu (EDA), kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ. Các ví dụ là **tình huống giả định phục vụ học tập**, không phải dữ liệu vận hành thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt *business concern*, *problem statement*, câu hỏi phân tích, giả thuyết và giải pháp dự kiến.
2. Viết một phát biểu vấn đề có đối tượng, chỉ số, mức nền, khoảng thời gian, tác động kinh doanh, quyết định và tiêu chí thành công.
3. Chỉ rõ **điều kiện tiên quyết**, **giả định**, **ràng buộc**, **phạm vi bao gồm/loại trừ** và **giới hạn suy luận**.
4. Kiểm tra tính khả thi của dữ liệu trước khi cam kết phương pháp phân tích.
5. Tạo bản mô tả ngắn đủ rõ để nhà phân tích, kỹ sư dữ liệu và chủ sở hữu quyết định cùng thực hiện.

## 2. Problem statement là gì?

**Problem statement** là phát biểu ngắn, cụ thể về **khoảng cách giữa hiện trạng đo được và trạng thái mong muốn**, vì sao khoảng cách ấy đáng quan tâm, cần tìm hiểu điều gì và kết quả phân tích sẽ giúp ai quyết định việc gì.

Ví dụ, yêu cầu ban đầu:

> “Đơn hủy nhiều quá, hãy dùng AI tìm nguyên nhân và sửa ngay.”

Yêu cầu trên chưa chỉ ra “nhiều” là bao nhiêu, loại đơn nào, khoảng thời gian nào, định nghĩa hủy ra sao, ai có quyền xử lý và “sửa” bằng cách nào. Một problem statement có thể là:

> “Trong các lượt đặt thuê đủ điều kiện được xác nhận từ 01–28/10/2026, tỷ lệ hủy trong vòng 7 ngày sau xác nhận là 13% (585/4.500), tăng 3 điểm phần trăm so với nhóm lượt đặt được xác nhận từ 01–28/09/2026 (400/4.000, tương ứng 10%). Bộ phận vận hành cần xác định nhóm và giai đoạn quy trình gắn với mức tăng này, đánh giá chất lượng dữ liệu và đề xuất có nên thử nghiệm cải tiến xác nhận lịch thuê trong chu kỳ tiếp theo hay không. Thành công của phân tích là cung cấp nguyên nhân/giả thuyết có mức độ bằng chứng rõ ràng, quy mô tác động ước lượng, rủi ro và thiết kế kiểm chứng trước khi triển khai.”

Đây là **phát biểu vấn đề**, chưa phải kết luận rằng bước xác nhận lịch thuê gây ra hủy đơn. Cụm “có nên thử nghiệm” mô tả **quyết định cần hỗ trợ**, không khẳng định sẵn giải pháp đúng.

### Phân biệt năm khái niệm

| Khái niệm | Câu hỏi | Ví dụ đặt thuê |
| --- | --- | --- |
| **Mối quan ngại kinh doanh** (*business concern*) | Điều gì khiến doanh nghiệp lo lắng? | “Tỷ lệ hủy có vẻ tăng.” |
| **Problem statement** | Biến động nào, của ai, khi nào, mức độ ra sao, cần quyết định gì? | “Hủy trong 7 ngày tăng từ 10% lên 13% ở hai nhóm đặt thuê được định nghĩa rõ.” |
| **Câu hỏi phân tích** | Dữ liệu cần trả lời những câu hỏi cụ thể nào? | “Tăng ở nhóm tài sản/kênh nào? Có biến động ở bước xác nhận lịch?” |
| **Giả thuyết** | Giải thích nào cần kiểm tra? | “Thông tin lịch nhận thuê không rõ làm tăng nguy cơ hủy.” |
| **Phương án hành động** | Có thể thay đổi gì nếu đủ bằng chứng? | “Thử bước xác nhận lịch thuê mới bằng A/B.” |

Lỗi thường gặp là viết giải pháp vào vị trí vấn đề: “Cần xây mô hình máy học giảm hủy đơn.” Mô hình chỉ là một lựa chọn kỹ thuật; problem statement cần được xác định độc lập với công cụ.

## 3. Cấu trúc của một problem statement có thể phân tích

Nên đảm bảo chín thành phần dưới đây. Không phải tất cả đều nằm trong một câu; có thể viết một đoạn chính và một bảng đặc tả đi kèm.

| Thành phần | Điều phải làm rõ | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Bối cảnh** | Quy trình hoặc mục tiêu kinh doanh nào bị ảnh hưởng | Vì sao vấn đề đáng giải quyết vào lúc này? |
| **Đối tượng** | Khách hàng, đơn, lượt truy cập, tài sản hoặc phân khúc | Đơn vị phân tích là gì? |
| **Hiện trạng/mức nền** | Chỉ số được định nghĩa, số liệu ban đầu, xu hướng | Tử số, mẫu số, nguồn và kỳ gốc là gì? |
| **Khoảng cách** | Mức mong muốn, biến động tuyệt đối và tương đối | Chênh lệch có ý nghĩa kinh doanh đến đâu? |
| **Tác động** | Doanh thu, chi phí, rủi ro, trải nghiệm hoặc vận hành | Nếu không làm gì, ai bị ảnh hưởng? |
| **Câu hỏi chưa biết** | Giả thuyết cần kiểm tra hoặc dự báo cần ước lượng | Phân tích có thể bổ sung bằng chứng gì? |
| **Quyết định** | Người sở hữu và những lựa chọn thực tế | Ai cần dùng kết quả để làm gì? |
| **Tiêu chí thành công** | Sản phẩm phân tích và điều kiện đưa ra khuyến nghị | Khi nào kết quả đủ hữu ích để quyết định? |
| **Phạm vi/giới hạn** | Dữ liệu, thời gian, quyền truy cập, nguồn lực, khả năng suy luận | Kết luận được phép khẳng định đến đâu? |

Một công thức viết nhanh:

> Trong **[nhóm đối tượng]** thuộc **[phạm vi]** ở **[kỳ hiện tại]**, **[KPI có định nghĩa]** đạt **[mức hiện tại]**, so với **[mức nền ở kỳ đối chứng]**. Biến động này liên quan đến **[mục tiêu/tác động kinh doanh]**. **[Người ra quyết định]** cần biết **[câu hỏi có thể phân tích]** để lựa chọn giữa **[các hành động khả thi]** trước **[mốc ra quyết định]**. Phân tích sẽ thành công khi có **[đầu ra, chất lượng bằng chứng, ngưỡng hoặc điều kiện hành động]**, trong giới hạn **[dữ liệu, thời gian, rủi ro]**.

Không có mức nền đáng tin? Viết “chưa có mức nền hợp lệ; nhiệm vụ đầu tiên là thống nhất phép đo và xác nhận hiện trạng” thay vì tự điền một tỷ lệ ước đoán.

## 4. Tình huống thực hành: tỷ lệ hủy trong bảy ngày

Một nền tảng cho thuê muốn giảm hủy sau khi người dùng xác nhận đặt thuê. **Tất cả số liệu, thời điểm và chi phí dưới đây là giả định minh họa.**

**Định nghĩa chỉ số:** một *lượt đặt thuê hợp lệ* được tính một lần ở thời điểm xác nhận đầu tiên. Tử số là số lượt trong tập này có sự kiện hủy hợp lệ xảy ra trong **7 × 24 giờ** kể từ thời điểm xác nhận đầu tiên. Mẫu số chỉ gồm các lượt đã có **đủ bảy ngày theo dõi**; loại lượt thử nghiệm nội bộ, spam đã xác định *trước khi phân tích*, nhưng không loại một lượt chỉ vì lượt ấy bị hủy.

\[
\text{Tỷ lệ hủy trong 7 ngày}
=\frac{\text{Lượt đặt thuê hợp lệ có hủy trong 7 ngày}}{\text{Tổng lượt đặt thuê hợp lệ có đủ 7 ngày theo dõi}}\times100\%.
\]

**Dữ liệu giả định:** thời gian được quy về múi giờ **Asia/Ho_Chi_Minh** để xác định nhóm theo ngày xác nhận; phép tính khoảng 7 × 24 giờ dựa trên timestamp chính xác của từng sự kiện. Dữ liệu được chốt vào ngày **05/11/2026**, sau khi cohort cuối ngày 28/10 đã đủ thời gian theo dõi.

| Cohort theo ngày xác nhận | Lượt hợp lệ đủ theo dõi | Hủy trong 7 ngày | Tỷ lệ hủy |
| --- | ---: | ---: | ---: |
| 01–28/09/2026 (kỳ gốc) | 4.000 | 400 | 10,0% |
| 01–28/10/2026 (kỳ hiện tại) | 4.500 | 585 | 13,0% |

Từ bảng số liệu:

- **Mức chênh tuyệt đối:** 13% − 10% = **+3 điểm phần trăm**.
- **Mức thay đổi tương đối:** \((13\%-10\%)/10\% = +30\%\).
- **Quy mô hủy kỳ hiện tại:** 585 lượt; nếu 4.500 lượt chỉ có tỷ lệ 10% như kỳ gốc, sẽ có **450** lượt hủy. Khoảng cách **135 lượt** là **so sánh số học theo mức nền**, **không phải** số lượt hủy do một nguyên nhân đã được chứng minh.

Phải tách **đếm lượt hủy** khỏi **đếm yêu cầu hỗ trợ** và **đếm người dùng**. Một người có nhiều lượt đặt; một lượt có nhiều sự kiện trạng thái. Dùng sai đơn vị sẽ làm tỷ lệ sai hoặc dẫn đến kiểm định thiếu độc lập.

### Problem statement hoàn chỉnh cho tình huống

> Tỷ lệ hủy trong 7 ngày của các lượt đặt thuê hợp lệ tăng từ 10,0% (400/4.000) ở cohort xác nhận 01–28/09/2026 lên 13,0% (585/4.500) ở cohort 01–28/10/2026, tức tăng 3 điểm phần trăm. Bộ phận vận hành cần biết biến động tập trung ở phân khúc nào, bước nào trong hành trình đặt thuê có tín hiệu bất thường và liệu có cơ sở để thử nghiệm cải tiến xác nhận lịch thuê. Trong phạm vi dữ liệu sự kiện đặt thuê, hủy và thông tin phân khúc đã được kiểm tra chất lượng, nhóm phân tích sẽ phân rã mức tăng, đánh giá các giả thuyết cùng giới hạn nhân quả và đề xuất phương án đo tác động. Kết quả phục vụ quyết định **có triển khai thử nghiệm hay cần thu thập thêm bằng chứng**, đồng thời bảo vệ tỷ lệ hoàn tất thuê và trải nghiệm người dùng.

Đoạn này gồm **vấn đề đã quan sát**, **điều chưa biết**, **công việc phân tích** và **quyết định sau phân tích**. Nó không hứa trước rằng nguyên nhân đã tìm được hay một thay đổi chắc chắn sẽ mang lại hiệu quả.

## 5. Xác lập phạm vi: làm gì, không làm gì?

Phạm vi xác định kết luận được áp dụng cho **ai, khi nào và trong điều kiện nào**. Cần thống nhất trước khi khám phá dữ liệu để hạn chế chọn thời kỳ/nhóm thuận lợi sau khi nhìn kết quả.

| Trục phạm vi | Bao gồm (*in scope*) | Ngoài phạm vi (*out of scope*) |
| --- | --- | --- |
| **Đối tượng** | Lượt đặt thuê hợp lệ có timestamp xác nhận đầu tiên và đủ 7 ngày theo dõi | Phiên xem trang chưa đặt, lượt thử nghiệm nội bộ, bản ghi thiếu định danh không thể đối soát |
| **Thời gian** | Hai cohort xác nhận 01–28/09 và 01–28/10/2026; dữ liệu theo dõi tới 05/11/2026 | Các tháng khác khi chưa có cùng cách ghi nhận; kết luận dài hạn về mùa vụ |
| **Kênh, khu vực, nhóm tài sản** | Các phân khúc có định nghĩa nhất quán và cỡ mẫu đủ để báo cáo | Nhóm quá nhỏ để suy luận hoặc có nguy cơ tiết lộ thông tin cá nhân |
| **KPI chính** | Tỷ lệ hủy trong 7 ngày theo lượt đặt được xác nhận | Tỷ lệ hủy mọi thời điểm; doanh thu thực thu chưa đối soát |
| **Mục tiêu phân tích** | Xác minh biến động, phân rã nhóm, kiểm tra chất lượng, đánh giá giả thuyết và thiết kế thử nghiệm | Tự động thay đổi chính sách, tự huấn luyện mô hình dự đoán nếu chưa cần |
| **Đầu ra** | Bản phân tích, giả thuyết có mức bằng chứng, rủi ro và đề xuất đo tác động | Cam kết giảm tỷ lệ hủy khi chưa có kết quả thử nghiệm |

**Điểm cần lưu ý về dữ liệu:** “thiếu định danh không thể đối soát” là vấn đề chất lượng có thể ảnh hưởng kết quả. Không đơn giản xóa các bản ghi này rồi xem mẫu còn lại đại diện cho toàn bộ; phải **báo cáo số lượng, tỷ trọng thiếu, chiều thiếu và độ nhạy của kết luận**. Nếu tỷ lệ thiếu đáng kể, giới hạn suy luận cần được nêu thẳng.

Mọi định nghĩa loại trừ nên được chốt bằng tiêu chí áp dụng **trước khi quan sát kết quả**, tránh loại bản ghi chỉ vì có hủy. Khi hai cohort có cơ cấu kênh, nhóm tài sản hoặc loại khách khác nhau, nên phân rã theo nhóm trước khi suy diễn biến động toàn nền tảng.

## 6. Phân biệt điều kiện, giả định, ràng buộc và giới hạn

Bốn loại thông tin này thường bị gộp thành một dòng “assumptions”, dẫn đến dự án tưởng là khả thi dù dữ liệu chưa hỗ trợ.

| Loại | Ý nghĩa | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| **Điều kiện tiên quyết** (*precondition*) | Điều **phải đúng** để có thể bắt đầu tính hoặc so sánh | Có timestamp xác nhận và hủy; có khóa lượt đặt; hai cohort cùng định nghĩa trạng thái | Kiểm tra trước; không đạt thì dừng phép so sánh hoặc đổi câu hỏi |
| **Giả định** (*assumption*) | Điều **tạm coi là đúng** nhưng có thể sai | Độ trễ đồng bộ sự kiện không khác đáng kể giữa hai cohort | Kiểm chứng bằng đối soát và phân tích độ nhạy |
| **Ràng buộc** (*constraint*) | Giới hạn thực thi về nguồn lực, quyền, thời hạn | Chỉ dùng dữ liệu đã được cấp quyền; báo cáo trong một chu kỳ vận hành; ngân sách thử nghiệm có trần | Thiết kế phương pháp và lộ trình phù hợp |
| **Giới hạn phân tích** (*limitation*) | Điều làm kết quả **khó suy rộng hoặc chưa thể khẳng định** | Dữ liệu quan sát không chứng minh can thiệp làm giảm hủy; hai cohort chưa đủ đánh giá mùa vụ | Viết rõ trong kết luận; đề xuất thiết kế kiểm chứng |

### 6.1. Điều kiện tiên quyết cần xác nhận

Đối với ví dụ đặt thuê, có thể đặt ra năm điều kiện kiểm tra được:

1. **Định danh ổn định:** cùng một lượt đặt phải được nối chính xác giữa bảng xác nhận và bảng sự kiện hủy.
2. **Timestamp đáng tin:** có thời điểm xác nhận đầu tiên, thời điểm hủy đầu tiên và quy ước múi giờ.
3. **Cửa sổ theo dõi đủ:** tất cả lượt đưa vào mẫu số đã có ít nhất 7 × 24 giờ để phát sinh sự kiện hủy; không nhầm “chưa ghi nhận hủy” với “không hủy”.
4. **Định nghĩa nhất quán:** không thay logic tracking, quy tắc hủy, hoặc điều kiện ghi nhận ở hai cohort; nếu có thay đổi thì phải phân tích riêng.
5. **Mẫu có thể đối soát:** tổng lượt xác nhận, lượt bị hủy và tỷ lệ thiếu phải phù hợp giữa các nguồn; các bản ghi trùng hoặc trạng thái đảo ngược được xử lý có quy tắc.

Không đạt điều kiện số 3 có thể gây **thiên lệch do theo dõi chưa đủ** (*right censoring*): lượt được xác nhận gần ngày trích xuất có ít thời gian để bị hủy hơn lượt cũ, khiến tỷ lệ mới bị đánh giá thấp một cách giả tạo.

### 6.2. Viết giả định theo dạng có thể kiểm tra

Giả định yếu: “Dữ liệu đúng.”

Giả định hữu ích: “Tỷ lệ sự kiện hủy bị đồng bộ muộn quá 24 giờ không thay đổi đáng kể giữa hai cohort; đối soát bản ghi theo ngày và nguồn dữ liệu để kiểm tra.” Nếu không có bằng chứng, ghi **chưa xác minh** và nói biến động có thể bị ảnh hưởng theo hướng nào.

Nên ghi rõ giả định về **quy mô ảnh hưởng**, **cách phát hiện giả định sai** và **hướng điều chỉnh**. Giả định “hai cohort giống hệt nhau” thường không thực tế; hãy nêu những biến gây nhiễu tiềm ẩn như cơ cấu khách hàng, mùa vụ, loại tài sản, giá thuê hoặc thay đổi chính sách.

### 6.3. Giới hạn về suy luận nhân quả và dự báo

Nếu phân tích thấy nhóm đặt gần thời điểm thuê có tỷ lệ hủy cao hơn, đó vẫn là **mối liên hệ quan sát được**. Người đặt gấp có thể khác về nhu cầu hoặc nguồn cung; không thể kết luận chỉ cần đổi thời gian đặt là tỷ lệ hủy sẽ giảm.

Một thí nghiệm A/B ngẫu nhiên đủ chất lượng có thể hỗ trợ đo tác động của một cải tiến xác định. Nhưng nó cần đơn vị phân bổ phù hợp, thời gian đủ để quan sát hủy, cỡ mẫu, mức hiệu ứng tối thiểu có ý nghĩa (*MDE*), chỉ số bảo vệ và xử lý giao thoa giữa người dùng hoặc tài sản. Hai cohort ở ví dụ chưa phải là hai nhánh A/B.

Nếu mục tiêu sau này chuyển sang **dự báo hủy**, problem statement phải bổ sung thời điểm ra dự báo, chân trời dự báo, chi phí sai phân loại và yêu cầu đánh giá ngoài mẫu theo thời gian. Không dùng các trường chỉ xuất hiện sau khi hủy làm đặc trưng dự báo (**rò rỉ dữ liệu**).

## 7. Biến problem statement thành kế hoạch phân tích khả thi

Từ phát biểu vấn đề, ta tạo một chuỗi câu hỏi có thứ tự; mỗi câu phải gắn với đầu ra và quyết định.

| Câu hỏi phân tích | Dữ liệu tối thiểu | Phương pháp đề xuất | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Mức tăng 3 điểm phần trăm có bền vững sau kiểm tra dữ liệu? | ID lượt đặt, timestamp xác nhận/hủy, trạng thái, nhật ký ghi nhận | Đối soát, làm sạch, tổng hợp theo cohort | KPI đáng tin cùng số bản ghi bị loại/thiếu |
| Biến động nằm ở đâu? | Kênh, khu vực, nhóm tài sản, mới/cũ, giá trị đặt thuê | Phân rã tử số/mẫu số, tỷ lệ theo nhóm, chuẩn hóa cơ cấu khi thích hợp | Phân khúc ưu tiên và mức đóng góp mô tả |
| Có tín hiệu gắn với bước xác nhận lịch? | Sự kiện của luồng đặt, thay đổi sản phẩm, thời điểm nhận thuê | Phân tích phễu, so sánh theo hành trình, mô hình điều chỉnh biến gây nhiễu khi phù hợp | Giả thuyết mạnh/yếu và lỗ hổng dữ liệu |
| Can thiệp có khả năng tạo lợi ích ròng không? | Chi phí hủy, chi phí triển khai, chỉ số hoàn tất thuê | Kịch bản, độ nhạy, ước lượng giá trị kỳ vọng | Điều kiện hòa vốn và phương án thử |
| Có thể đo **tác động nhân quả** không? | Định danh đơn vị phân bổ, sự kiện kết quả, khả năng random hóa | Thiết kế A/B hoặc thiết kế nhân quả thay thế có giả định rõ | Đề cương kiểm chứng, không phải lời hứa hiệu quả |

Đây là các **phương pháp khả dĩ**, không phải danh sách công việc bắt buộc làm hết. Một nghiên cứu mô tả có thể đủ để sửa lỗi tracking. Ngược lại, nếu mục tiêu là quyết định triển khai can thiệp tốn ngân sách, chỉ phân rã dashboard thường không đủ.

### Dữ liệu cần lấy và kiểm tra

- **Đặt thuê:** mã lượt đặt, mã người dùng đã được xử lý bảo mật, thời điểm xác nhận, thông tin kênh/nhóm tài sản đã được chuẩn hóa.
- **Sự kiện trạng thái:** thời điểm hủy, loại hủy, nguồn phát sự kiện; quy tắc chọn sự kiện hợp lệ đầu tiên nếu có nhiều bản ghi.
- **Ngữ cảnh:** thay đổi chính sách, thay đổi sản phẩm, ngày nghỉ, nguồn cung và tín hiệu lỗi tracking.
- **Kinh tế đơn vị:** chi phí hủy, lợi nhuận đóng góp, chi phí hỗ trợ, chi phí triển khai với đơn vị và nguồn ước lượng rõ ràng.

Trước khi viết SQL hay script, thống nhất **chủ sở hữu dữ liệu**, quyền truy cập, bảng định nghĩa trường, mức độ nhạy cảm, ngày chốt số liệu và quy tắc xử lý bản ghi thiếu. Chỉ thu thập dữ liệu cá nhân thực sự cần cho câu hỏi.

## 8. Đặt tiêu chí thành công đúng cấp độ

Phải tách **thành công của công việc phân tích** và **thành công của thay đổi kinh doanh**:

- **Phân tích hoàn thành tốt** khi KPI đã được định nghĩa và đối soát, biến động được lượng hóa, các giả thuyết và giới hạn bằng chứng được chỉ rõ, người phụ trách có thể chọn bước tiếp theo.
- **Can thiệp thành công** khi thí nghiệm hoặc phương pháp đánh giá phù hợp cho thấy cải thiện có ý nghĩa thực tế, không làm hỏng chỉ số bảo vệ, và lợi ích kỳ vọng đủ bù chi phí.
- **Không kết luận được** cũng là kết quả hữu ích nếu chỉ ra cụ thể dữ liệu còn thiếu, thiết kế chưa đủ lực thống kê, hoặc kết quả không ổn định; cần chuyển thành quyết định thu thập thêm dữ liệu, thu hẹp phạm vi hay dừng ý tưởng.

Với số liệu giả định, nếu đặt **mục tiêu tham khảo** giảm từ 13% về 10% trên 4.500 lượt đủ điều kiện, chênh lệch là:

\[
4\,500\times(0{,}13-0{,}10) = 135\text{ lượt hủy}.
\]

Giả sử chi phí gia tăng mỗi lượt hủy là **80.000 đồng** và chi phí triển khai giải pháp là **6.000.000 đồng** trong cùng kỳ, lợi ích ròng theo kịch bản là:

\[
135\times80\,000 - 6\,000\,000 = 4\,800\,000\text{ đồng}.
\]

**Các con số 80.000 đồng, 6 triệu đồng và mức giảm 3 điểm phần trăm chỉ là giả định**, không phải tác động ước lượng từ dữ liệu. Nếu các khoản chi phí được xác minh và mức hiệu quả đạt được thật, phép tính có thể dùng để thảo luận tính kinh tế. Trước thử nghiệm, cần cân nhắc cỡ mẫu có đủ phát hiện mức cải thiện cần thiết hay không, cũng như các biến động ngoài dự kiến.

**Guardrail cần quan sát:** tỷ lệ đặt thuê thành công từ lượt truy cập/người dùng đủ điều kiện, tỷ lệ thuê thực sự hoàn tất, trải nghiệm khách hàng, chi phí hỗ trợ và khiếu nại. Giảm hủy bằng cách gây khó cho người dùng đặt thuê có thể làm KPI hủy đẹp hơn nhưng hiệu quả kinh doanh xấu đi.

## 9. Kiểm tra phép tính bằng Python

Đoạn mã sau chỉ tính lại bảng **giả định đã cho**; không tạo ra kết luận thống kê hay nhân quả. Một nhóm dùng R cũng có thể làm cùng phép tính với bảng dữ liệu tương đương.

~~~python
cohorts = {
    "2026-09": {"eligible": 4_000, "cancelled_7d": 400},
    "2026-10": {"eligible": 4_500, "cancelled_7d": 585},
}

rates = {}
for month, row in cohorts.items():
    assert 0 <= row["cancelled_7d"] <= row["eligible"]
    rates[month] = row["cancelled_7d"] / row["eligible"]

baseline = rates["2026-09"]
current = rates["2026-10"]
diff_pp = (current - baseline) * 100
relative_change = (current / baseline - 1) * 100

# Kịch bản: trở về mức nền 10% tại quy mô hiện tại.
eligible_now = cohorts["2026-10"]["eligible"]
target_rate = baseline
avoided_if_target = eligible_now * (current - target_rate)
net_value_if_target = avoided_if_target * 80_000 - 6_000_000

print(f"Ty le ky goc: {baseline:.1%}")       # 10.0%
print(f"Ty le ky hien tai: {current:.1%}")    # 13.0%
print(f"Chenh lech: {diff_pp:.1f} diem %")    # 3.0
print(f"Thay doi tuong doi: {relative_change:.0f}%")  # 30%
print(f"So huy giam neu dat muc tieu: {avoided_if_target:.0f}")  # 135
print(f"Gia tri rong gia dinh: {net_value_if_target:,.0f} VND")   # 4,800,000
~~~

Với dữ liệu ở mức sự kiện, phần chuẩn bị dữ liệu phải giải quyết **chính xác điều kiện eligibility và bảy ngày theo dõi trước khi tổng hợp**. Nếu dùng dữ liệu mới hơn nhưng chưa đủ thời gian theo dõi, đoạn mã tính tỷ lệ từ bảng tổng hợp ở trên không thể tự phát hiện sai lệch ấy.

## 10. Mẫu problem statement dùng lại cho dự án thực tế

Điền vào bản đặc tả sau trước khi phân tích; ghi **“chưa xác minh”** ở bất kỳ ô nào chưa có bằng chứng.

~~~text
TÊN VẤN ĐỀ:
CHỦ SỞ HỮU QUYẾT ĐỊNH / CÁC BÊN LIÊN QUAN:
BỐI CẢNH VÀ TÁC ĐỘNG KINH DOANH:

PROBLEM STATEMENT (3–6 câu):
Trong [đối tượng/phạm vi] tại [khoảng thời gian],
[KPI, công thức và đơn vị] thay đổi từ [mức nền] sang [mức hiện tại].
Điều này liên quan đến [tác động/mục tiêu kinh doanh].
Cần trả lời [câu hỏi chưa biết] để [người ra quyết định]
chọn [hành động/nhóm lựa chọn] trước [mốc quyết định].
Một kết quả hữu ích phải cung cấp [bằng chứng và tiêu chí thành công].

CÂU HỎI PHÂN TÍCH VÀ GIẢ THUYẾT CẦN KIỂM TRA:
ĐỊNH NGHĨA KPI: TỬ SỐ / MẪU SỐ / ĐƠN VỊ / CỬA SỔ / MÚI GIỜ:
MỨC NỀN, NGUỒN DỮ LIỆU VÀ NGÀY CHỐT:
PHẠM VI BAO GỒM:
PHẠM VI LOẠI TRỪ, LÝ DO VÀ TÁC ĐỘNG ĐẾN MẪU:
ĐIỀU KIỆN TIÊN QUYẾT VÀ CÁCH KIỂM TRA:
GIẢ ĐỊNH CHƯA XÁC MINH VÀ PHÂN TÍCH ĐỘ NHẠY:
RÀNG BUỘC NGUỒN LỰC, QUYỀN TRUY CẬP VÀ THỜI HẠN:
GIỚI HẠN SUY LUẬN, CỠ MẪU VÀ KHẢ NĂNG NHÂN QUẢ:
ĐẦU RA / NGƯỜI PHÊ DUYỆT / MỐC BÀN GIAO:
TIÊU CHÍ HÀNH ĐỘNG VÀ CHỈ SỐ BẢO VỆ:
ĐIỀU KIỆN DỪNG / THU THẬP THÊM DỮ LIỆU:
~~~

### Sáu câu hỏi rà soát trước khi chốt

1. **Người ngoài nhóm có tính lại được KPI không?** Có tử số, mẫu số, đơn vị và cửa sổ quan sát không?
2. **Phạm vi có nhất quán không?** Hai nhóm so sánh có cùng định nghĩa và đủ thời gian theo dõi không?
3. **Câu hỏi có tạo ra quyết định không?** Có người ra quyết định và các lựa chọn thực tế không?
4. **Đã tách quan sát khỏi suy đoán chưa?** Có câu nào đang trình bày giả thuyết như sự thật không?
5. **Đã nói rõ điều kiện để kết luận hợp lệ chưa?** Thiếu dữ liệu hoặc vi phạm giả định thì xử lý thế nào?
6. **Thành công được đo đúng cấp chưa?** Có phân biệt kết quả phân tích, tác động can thiệp và chỉ số bảo vệ không?

Nếu thiếu một trong các yếu tố thiết yếu, quay lại làm rõ vấn đề **trước khi lựa chọn thuật toán hoặc kiểm định**.

## 11. Bài tập tự thực hành

**Tình huống A.** Giám đốc kinh doanh yêu cầu: “Doanh thu khách mới đang kém; cần mô hình AI tăng doanh thu ngay.” Hãy viết lại thành problem statement, nhưng chưa có số liệu mức nền. Nêu ít nhất ba thông tin cần thu thập trước khi tính hoặc cam kết cải thiện.

**Tình huống B.** Một báo cáo cho biết tỷ lệ hủy 7 ngày của cohort tháng 10 là 13%, nhưng dữ liệu được trích vào ngày 30/10, dù cohort bao gồm lượt xác nhận đến hết ngày 28/10. Có thể so sánh trực tiếp với cohort tháng 9 đã đủ thời gian theo dõi không? Cần sửa gì?

**Tình huống C.** Giả sử một giải pháp đặt mục tiêu giảm tỷ lệ hủy 3 điểm phần trăm trên 4.500 lượt; chi phí tránh được mỗi lượt hủy là 80.000 đồng và chi phí triển khai là 6 triệu đồng. Tính lợi ích ròng *nếu mục tiêu đạt được* và cho biết vì sao phép tính chưa đủ để quyết định triển khai.

### Gợi ý tự đối chiếu

- **A:** Không bịa mức nền. Cần định nghĩa “doanh thu khách mới”, kỳ so sánh, nguồn dữ liệu, đối tượng/kênh và quyết định cụ thể; chỉ chọn mô hình nếu bài toán và dữ liệu thực sự cần.
- **B:** **Không.** Các lượt xác nhận cuối tháng 10 mới có khoảng hai ngày theo dõi; hủy xảy ra sau đó chưa xuất hiện. Phải chờ đủ bảy ngày cho cohort hoặc chốt cohort sớm hơn theo cùng quy tắc.
- **C:** \(4\,500\times0{,}03\times80\,000-6\,000\,000=4\,800\,000\) đồng. Đây là phép tính điều kiện; cần chứng minh tác động thực tế, xem độ bất định, chi phí đầy đủ và chỉ số bảo vệ.

## Ghi nhớ

Một problem statement tốt xác định rõ **vấn đề đo được**, **vấn đề chưa biết**, **quyết định cần hỗ trợ** và **giới hạn của bằng chứng**. Điều kiện tiên quyết kiểm tra khả năng tính toán; giả định cho biết điểm chưa chắc; ràng buộc quyết định cách triển khai; giới hạn suy luận giữ cho khuyến nghị không vượt quá dữ liệu.

Chỉ khi thống nhất những nội dung đó, việc dùng Python hoặc R cho EDA, kiểm định, phân khúc, thí nghiệm hay dự báo mới có mục tiêu rõ ràng và tạo ra kết quả người ra quyết định thực sự sử dụng được.
