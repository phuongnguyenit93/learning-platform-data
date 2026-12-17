# Thể hiện mục tiêu, ngưỡng cảnh báo và mức độ không chắc chắn

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **mục tiêu kinh doanh (target)**, **ngưỡng cảnh báo (alert threshold)**, **giới hạn kiểm soát thống kê** và **mức thực hiện (actual)**; chọn chiều tốt/xấu phù hợp với từng KPI.
2. Chọn biểu đồ thể hiện rõ giá trị thực tế, mục tiêu, vùng cảnh báo và kỳ dữ liệu mà không gây hiểu lầm về trục, màu hoặc đơn vị.
3. Diễn giải riêng **dữ liệu chưa đầy đủ**, **khoảng tin cậy của ước lượng**, **khoảng dự báo** và **kịch bản**, thay vì gộp tất cả thành một “sai số”.
4. Tính toán kết quả tổng hợp, khoảng biến động do dữ liệu còn thiếu và trạng thái cảnh báo trên bộ dữ liệu mẫu có thể tự đối soát.
5. Viết quy tắc triển khai và kiểm thử trong Excel, Power BI, Tableau hoặc Looker để dashboard BI hỗ trợ quyết định có trách nhiệm.

## 1. Trực quan hóa không chỉ là vẽ một con số đẹp

Trong **BUSINESS_INTELLIGENCE**, báo cáo phục vụ quyết định kinh doanh phải cho người đọc biết **kết quả hiện tại**, **mốc mong muốn**, **khi nào cần hành động** và **mức độ tin cậy của thông tin**. Một thẻ chỉ hiển thị “94%” chưa giúp người quản lý trả lời:

- Đây là tỷ lệ gì, trong kỳ nào, trên bao nhiêu trường hợp?
- Mục tiêu là 90%, 94% hay 96%? Tăng là tốt hay xấu?
- 94% đang ở vùng bình thường, cần theo dõi hay phải xử lý khẩn?
- Dữ liệu đã chốt chưa? Có các trường hợp chưa xác minh không?
- Nếu 94% là **dự báo**, phạm vi kết quả có thể xảy ra rộng tới đâu?

Một dashboard có trách nhiệm không dùng một màu xanh cho cả **đạt mục tiêu**, **dữ liệu chưa cập nhật** và **dự báo có điểm ước lượng cao**. Ba trạng thái ấy mang ý nghĩa ra quyết định hoàn toàn khác nhau.

### Bốn lớp thông tin nên xuất hiện cùng nhau

| Lớp | Câu hỏi người xem | Ví dụ |
|---|---|---|
| **Giá trị thực hiện** | Kết quả đo được là bao nhiêu? | Tỷ lệ giao đúng hạn **92,89%** |
| **Mục tiêu** | Mức kết quả cần đạt? | Tối thiểu **96,00%** |
| **Ngưỡng và hành động** | Khoảng nào cần theo dõi, khoảng nào phải xử lý? | Dưới **93%** là cảnh báo nghiêm trọng |
| **Độ tin cậy và độ mới** | Dữ liệu đã đủ chưa; giá trị là thực tế hay ước lượng? | **450 lượt đã xác minh**, kỳ báo cáo đã chốt |

**Nguyên tắc:** biểu đồ phải phân biệt rõ **dữ liệu thực tế**, **đường mục tiêu**, **ranh giới trạng thái** và **thông tin bất định**. Nếu một yếu tố chưa biết, hãy trình bày “chưa xác định” thay vì tự tô màu như thể kết quả đã chắc chắn.

## 2. Định nghĩa đúng trước khi chọn màu và ngưỡng

### 2.1. Mục tiêu không đồng nghĩa với ngưỡng cảnh báo

**Mục tiêu (target)** là kết quả doanh nghiệp mong muốn đạt trong một kỳ, gắn với trách nhiệm và quyết định nghiệp vụ. **Ngưỡng cảnh báo (threshold)** là ranh giới kích hoạt chú ý hoặc hành động. Hai giá trị có thể trùng nhau nhưng không nhất thiết phải giống nhau.

Ví dụ doanh nghiệp muốn **ít nhất 96% lượt giao hàng đúng hạn**. Nhóm vận hành có thể định nghĩa:

| Trạng thái | Điều kiện theo tỷ lệ giao đúng hạn | Phản ứng minh họa |
|---|---|---|
| **ĐẠT MỤC TIÊU** | Tỷ lệ **≥ 96%** | Duy trì theo dõi thông thường |
| **CẦN THEO DÕI** | **93% ≤ tỷ lệ < 96%** | Phân tích theo vùng/đơn vị vận chuyển và đề xuất xử lý |
| **NGHIÊM TRỌNG** | Tỷ lệ **< 93%** | Ưu tiên điều tra và báo đầu mối chịu trách nhiệm |
| **CHƯA ĐỦ DỮ LIỆU** | Thiếu trạng thái giao hoặc nguồn chưa hoàn chỉnh | Xác minh dữ liệu trước khi kết luận đạt/chưa đạt |

Ở ví dụ này, **96%** vừa là mục tiêu, vừa là ranh giới vào vùng đạt; **93%** là ranh giới cảnh báo nghiêm trọng. Các mốc chỉ dùng để học, **không phải tiêu chuẩn ngành**. Khi triển khai thực tế, cần người chịu trách nhiệm KPI phê duyệt ngưỡng, lý do, thời gian hiệu lực và hành động đi kèm.

**Quy tắc biên phải rõ:** đúng **93,00%** thuộc vùng **CẦN THEO DÕI**, không thuộc **NGHIÊM TRỌNG**; đúng **96,00%** là **ĐẠT MỤC TIÊU**. Nếu biểu thức và chú giải dùng quy tắc khác nhau, người dùng sẽ thấy màu và nhãn mâu thuẫn.

### 2.2. Có KPI càng cao càng tốt và KPI càng thấp càng tốt

| KPI | Chiều mong muốn | Ví dụ mục tiêu | Ví dụ ngưỡng minh họa |
|---|---|---|---|
| Tỷ lệ giao đúng hạn | **Cao hơn tốt hơn** | ≥ 96% | Đạt ≥96%; theo dõi [93%,96%); nghiêm trọng <93% |
| Tỷ lệ đơn trả hàng | **Thấp hơn tốt hơn** | ≤ 3% | Đạt ≤3%; theo dõi (3%,4%]; nghiêm trọng >4% |
| Doanh thu so kế hoạch | Thường **cao hơn tốt hơn**, nhưng phải xét lợi nhuận | ≥100% kế hoạch | Ngưỡng cần theo dõi/điều tra theo chính sách |
| Thời gian xử lý đơn | Thường **thấp hơn tốt hơn** | ≤ 24 giờ | Có thể đặt ngưỡng theo mức độ chậm và tác động khách hàng |

Không áp dụng công thức màu kiểu **“giá trị lớn hơn luôn xanh”**. Với tỷ lệ lỗi, tăng có thể xấu; với chi phí, thấp hơn kế hoạch chưa chắc tốt nếu chất lượng dịch vụ suy giảm. Khi một KPI có **khoảng tối ưu** thay vì một hướng đơn giản, cần đặc tả cả cận dưới và cận trên.

### 2.3. Ngưỡng nghiệp vụ khác giới hạn kiểm soát thống kê

**Ngưỡng nghiệp vụ** dựa trên kỳ vọng/chấp nhận rủi ro: ví dụ hợp đồng yêu cầu 96% đúng hạn. **Giới hạn kiểm soát thống kê** được ước lượng từ biến động lịch sử của một quá trình theo phương pháp phù hợp, nhằm nhận biết dấu hiệu quá trình thay đổi bất thường.

Một chỉ số có thể **nằm trong biến động bình thường của quá trình** nhưng **vẫn không đạt mục tiêu kinh doanh**. Ngược lại, chỉ số có thể vừa đạt mục tiêu nhưng thay đổi bất thường so với quy luật lịch sử, đáng được điều tra. Không gọi đường 93% là “giới hạn kiểm soát 3 sigma” nếu nó chỉ là ngưỡng vận hành do doanh nghiệp chọn.

## 3. Chuẩn hóa KPI trước khi hiển thị

Hãy xác lập **hợp đồng chỉ số** trước khi đặt ngưỡng hoặc vẽ vùng màu:

| Trường định nghĩa | Câu hỏi cần chốt | Ví dụ tình huống giao hàng |
|---|---|---|
| Mục đích | Quyết định nào dùng KPI? | Kiểm soát chất lượng giao hàng của từng vùng |
| Tử số | Sự kiện nào được tính thành công? | Số lượt giao đủ điều kiện, **đúng hạn** |
| Mẫu số | Những trường hợp nào được tính? | Tổng lượt giao đủ điều kiện, đã xác minh trạng thái |
| Mức hạt | Mỗi dòng nguồn biểu thị gì? | **Một lượt giao hợp lệ**, khóa duy nhất |
| Kỳ và múi giờ | Giao trong kỳ nào, lấy thời gian nào? | Tháng 11/2026, Asia/Ho_Chi_Minh |
| Loại trừ | Hủy trước giao, thử nghiệm, yêu cầu ngoại lệ xử lý ra sao? | Theo quy tắc được nghiệp vụ phê duyệt |
| Chiều KPI | Tăng hay giảm là cải thiện? | Càng cao càng tốt |
| Mục tiêu/ngưỡng | Mốc nào và áp dụng từ khi nào? | 96%/93%, có phiên bản |
| Độ đầy đủ | Trường hợp thiếu trạng thái tính ra sao? | Tách **UNKNOWN** và báo chưa hoàn chỉnh |
| Đơn vị và tổng hợp | %, số lượt; cộng nhóm theo cách nào? | **SUM đúng hạn / SUM đủ điều kiện**, không AVG tỷ lệ vùng |
| Người sở hữu và hành động | Ai xử lý từng mức? | Đầu mối vận hành theo phân công thực tế |

Đặc biệt, **mẫu số không được tự thay đổi âm thầm** khi lọc vùng, chọn ngày hoặc loại trạng thái **UNKNOWN**. Nếu hệ thống chỉ có số lượt đã xác minh, phải biết tổng nguồn đã gửi đủ chưa; bỏ các dòng chưa có trạng thái khỏi mẫu số có thể làm tỷ lệ trông cao hơn thực tế.

## 4. Tình huống xuyên suốt: chất lượng giao hàng theo vùng

Giả sử doanh nghiệp có ba vùng **Bắc, Trung, Nam** trong **tháng 11/2026**. Mỗi lượt giao đủ điều kiện chỉ xuất hiện một lần trong dữ liệu đã xác minh, đã phân vùng duy nhất và dùng cùng định nghĩa đúng hạn. Đây là **bộ dữ liệu giả định**, không phải số liệu thực tế.

| Vùng | Giao đúng hạn | Tổng lượt giao đã xác minh | Giao không đúng hạn | Tỷ lệ đúng hạn |
|---|---:|---:|---:|---:|
| Bắc | 190 | 200 | 10 | **95,00%** |
| Trung | 180 | 200 | 20 | **90,00%** |
| Nam | 48 | 50 | 2 | **96,00%** |
| **Toàn công ty** | **418** | **450** | **32** | **92,89%** |

### 4.1. Tính tỷ lệ và đối soát

~~~text
Tỷ lệ đúng hạn vùng Bắc  = 190 / 200 * 100% = 95,00%
Tỷ lệ đúng hạn vùng Trung= 180 / 200 * 100% = 90,00%
Tỷ lệ đúng hạn vùng Nam  =  48 /  50 * 100% = 96,00%

Tổng giao đúng hạn = 190 + 180 + 48 = 418
Tổng lượt giao     = 200 + 200 + 50 = 450
Tỷ lệ toàn công ty = 418 / 450 * 100% ≈ 92,89%

Mục tiêu >= 96% trên 450 lượt tương đương ít nhất 432 lượt đúng hạn
Chênh lệch so số lượt cần đạt = 418 - 432 = -14 lượt
~~~

Số **−14 lượt** là **khoảng cách số học đến mục tiêu trên cùng mẫu 450 lượt**, không có nghĩa có thể làm 14 đơn quá hạn trong quá khứ trở thành đúng hạn. Nó hữu ích để ước lượng mức cải thiện phải đạt ở kỳ tương lai nếu quy mô và định nghĩa không đổi.

**Không lấy trung bình giản đơn ba tỷ lệ**: (95% + 90% + 96%) / 3 = **93,67%**, khác **92,89%** vì Nam chỉ có 50 lượt còn Bắc và Trung mỗi vùng 200 lượt. Trong biểu đồ tổng, KPI phải tính **418/450**, không cộng hoặc trung bình các phần trăm đã gộp.

### 4.2. Đánh giá ngưỡng cảnh báo

Theo mục tiêu và ngưỡng đã định nghĩa:

| Phạm vi | Tỷ lệ | So với mục tiêu 96% | Trạng thái |
|---|---:|---:|---|
| Bắc | 95,00% | **−1,00 điểm phần trăm** | **CẦN THEO DÕI** |
| Trung | 90,00% | **−6,00 điểm phần trăm** | **NGHIÊM TRỌNG** |
| Nam | 96,00% | **0,00 điểm phần trăm** | **ĐẠT MỤC TIÊU** |
| Toàn công ty | 92,89% | **−3,11 điểm phần trăm** | **NGHIÊM TRỌNG** |

Ở đây **điểm phần trăm (percentage point)** là hiệu giữa hai tỷ lệ. Tỷ lệ 92,89% thấp hơn mục tiêu 96% **3,11 điểm phần trăm**; không ghi mơ hồ “giảm 3,11%” vì cách nói ấy có thể bị hiểu là mức giảm tương đối.

**Thông điệp hỗ trợ quyết định:** toàn công ty ở mức nghiêm trọng; vùng Trung là điểm cần điều tra vì có 20 lượt trễ trong 200 lượt và tỷ lệ chỉ 90%. Tuy vậy, biểu đồ chưa đủ để kết luận nguyên nhân do nhà vận chuyển, nhân sự hoặc tuyến đường; cần dữ liệu chi tiết và đánh giá vận hành.

### 4.3. Trực quan phù hợp: giá trị thực tế + đường mục tiêu + vùng ngưỡng

Một cách bố trí:

~~~text
TỶ LỆ GIAO ĐÚNG HẠN — THÁNG 11/2026
Thực tế toàn công ty: 92,89%  |  Mục tiêu: >=96,00%
Trạng thái: NGHIÊM TRỌNG     |  Cỡ mẫu: 450 lượt đã xác minh

Trục phần trăm:     <93%        93% đến dưới 96%       >=96%
Mức trạng thái:  NGHIÊM TRỌNG     CẦN THEO DÕI       ĐẠT MỤC TIÊU
Ngưỡng:                93%--------------------96% (mục tiêu)
Vùng Trung:       ● 90,00%
Toàn công ty:       ● 92,89%
Vùng Bắc:                              ● 95,00%
Vùng Nam:                                        ● 96,00%
~~~

Đây chỉ là **sơ đồ chữ giải thích thứ tự và mốc**, không phải thang đo theo tỷ lệ độ dài. Khi vẽ thực tế, dùng một **trục số chính xác, có nhãn mốc rõ**, hiển thị điểm hoặc thanh ngang cho giá trị, một đường mục tiêu 96% và vùng ngưỡng có chú giải. Nếu biểu đồ chấm tập trung vào khoảng 85–100%, hãy **ghi rõ trục đã thu hẹp**. Nếu dùng độ dài thanh để so tỷ lệ, nên cân nhắc trục 0–100% để không phóng đại khác biệt.

Không nên chỉ tô cả vùng Trung “đỏ” rồi bắt người dùng tự tìm ý nghĩa qua bảng chú giải xa. Viết trực tiếp **“Trung · 90,00% · Nghiêm trọng”** giúp người xem hiểu cả khi in đen trắng hoặc không nhận diện màu.

### 4.4. Khi nhìn theo thời gian

Giả sử dữ liệu cùng tháng có thể nhóm thành bốn khoảng thời gian không trùng nhau:

| Khoảng quan sát | Lượt đúng hạn | Tổng lượt | Tỷ lệ đúng hạn |
|---|---:|---:|---:|
| K1 | 100 | 110 | **90,91%** |
| K2 | 105 | 110 | **95,45%** |
| K3 | 110 | 115 | **95,65%** |
| K4 | 103 | 115 | **89,57%** |
| **Tổng** | **418** | **450** | **92,89%** |

Biểu đồ đường/dấu chấm theo khoảng thời gian có đường ngang **96%** và **93%** sẽ giúp nhận biết K1, K4 dưới ngưỡng nghiêm trọng, K2–K3 trong vùng theo dõi. Tuy nhiên, đừng coi khác biệt vài phần trăm giữa các khoảng là có ý nghĩa thống kê nếu chưa xét số lượt, thay đổi cơ cấu đơn và biến động tự nhiên. Không suy rằng K4 “xấu đi vì chính sách X” chỉ vì có bước giảm.

Nếu các khoảng có số ngày hoặc số lượt rất khác nhau, cần hiển thị **mẫu số n** và tránh so tổng số lượt trễ mà bỏ qua tỷ lệ. Khi tổng hợp toàn tháng, luôn dùng **418/450**, không lấy trung bình đơn giản tỷ lệ của bốn khoảng.

## 5. Chọn biểu đồ theo câu hỏi quyết định

| Câu hỏi | Cách thể hiện gợi ý | Điều phải giữ rõ |
|---|---|---|
| Hiện tại đạt mục tiêu chưa? | **KPI card** có thực tế, mục tiêu, chênh lệch và nhãn trạng thái | Kỳ, đơn vị, mẫu số và dấu so với mục tiêu |
| Vùng nào cần ưu tiên? | **Dot plot/bullet chart** theo vùng, đường mục tiêu và ngưỡng | Trục đồng nhất; hiển thị nhãn và trạng thái cạnh điểm |
| Có xu hướng tiến gần mục tiêu không? | **Đường theo thời gian** với mục tiêu và khoảng/ngưỡng | Mốc thời gian, độ mới, khoảng có đủ dữ liệu |
| Phân phối các nhóm thế nào? | **Thanh xếp hạng** hoặc bảng có chú giải theo trạng thái | Không để màu thay thế con số hoặc tên nhóm |
| Dự báo kỳ tới có vượt mục tiêu không? | **Điểm/đường dự báo + dải khoảng dự báo**, mục tiêu trên cùng trục | Mức độ bao phủ, kỳ dự báo và ý nghĩa khoảng |
| Ước lượng từ mẫu có chính xác không? | **Điểm + khoảng tin cậy (error bars)** | Phương pháp ước lượng, cỡ mẫu, giả định lấy mẫu |
| Còn dữ liệu chưa biết trạng thái? | **Thẻ chất lượng dữ liệu + phạm vi khả dĩ** hoặc trạng thái “chưa chốt” | Không giả vờ đây là CI thống kê |

### 5.1. Cách đặt mục tiêu để không bị đánh lừa

- Đường mục tiêu phải mang tên **“Mục tiêu ≥96%”** thay vì chỉ dùng một nét đứt không chú giải.
- Mục tiêu phải đúng **kỳ, vùng và loại đối tượng**; nếu vùng có mục tiêu riêng, cần chỉ rõ thay vì dùng một đường chung không phù hợp.
- Nếu mục tiêu là **khoảng chấp nhận được** (ví dụ 18–24 giờ), dùng vùng tối ưu hai cận thay vì mũi tên “càng cao càng tốt”.
- Không ép mọi KPI lên trục 0–100% nếu đại lượng không phải tỷ lệ. Với doanh thu, tốc độ xử lý hoặc số lượng, cần đúng đơn vị gốc và quy tắc trục phù hợp.
- Nếu ngưỡng được thay đổi từ tháng 12, báo cáo lịch sử nên hiển thị **ngưỡng có hiệu lực tại từng kỳ** hoặc ghi rõ đang so lại lịch sử theo tiêu chuẩn mới; đừng âm thầm thay ngưỡng trên toàn đường lịch sử.

### 5.2. Cảnh báo phải gắn với hành động

| Mức | Ý nghĩa | Ví dụ hành động |
|---|---|---|
| **Đạt** | Chưa có vi phạm mục tiêu trong phạm vi đã chốt | Theo dõi lịch |
| **Theo dõi** | Cần xem xu hướng và phân khúc liên quan | Kiểm tra vùng/nhà vận chuyển, giao đầu mối |
| **Nghiêm trọng** | Vi phạm ngưỡng cần ưu tiên xử lý | Điều tra SLA và nguồn trễ, phân công trách nhiệm |
| **Không xác định** | Thiếu dữ liệu, lỗi tải, mẫu quá nhỏ hoặc phép tính không hợp lệ | Xác minh chất lượng trước khi ra kết luận |

Không nên đặt màu “đạt” khi dữ liệu đã cũ hoặc việc làm mới thất bại. Trạng thái **chất lượng dữ liệu** có thể hiển thị riêng song song trạng thái KPI, nhưng khi thiếu thông tin trọng yếu thì kết luận KPI nên được đánh dấu **chưa chốt**.

## 6. Hiểu và thể hiện mức độ không chắc chắn

“Không chắc chắn” không phải một đại lượng duy nhất. Cần biết nó xuất phát từ **việc chưa thấy đủ dữ liệu**, **lấy mẫu**, **dự báo tương lai** hay **thử các giả định**.

### 6.1. Bốn loại cần phân biệt

| Loại | Trả lời câu hỏi | Cách thể hiện | Không được hiểu thành |
|---|---|---|---|
| **Độ đầy đủ/độ tin cậy dữ liệu** | Có đủ nguồn, đủ trạng thái và đối soát được không? | Số bản ghi còn thiếu, mốc làm mới, nhãn “tạm tính”, khoảng cận do chưa biết | Khoảng tin cậy thống kê nếu không có mô hình lấy mẫu |
| **Khoảng tin cậy (confidence interval)** | Ước lượng một tham số của tổng thể từ mẫu có độ chính xác ra sao theo phương pháp thống kê? | Điểm ước lượng + thanh khoảng, cỡ mẫu và mức tin cậy | Xác suất tham số cố định “nằm trong một CI đã tính” theo nghĩa thông thường |
| **Khoảng dự báo (prediction interval)** | Một **kết quả tương lai** có thể nằm trong phạm vi nào theo mô hình? | Đường/điểm dự báo + dải dự báo, kỳ và mức bao phủ | Mức chắc chắn tuyệt đối hoặc khoảng tin cậy của giá trị trung bình |
| **Khoảng kịch bản (scenario range)** | Các giả định tốt/xấu tạo ra những kết quả nào? | Min/base/max có nhãn kịch bản và giả định | Khoảng xác suất khi chưa gắn phân phối, trọng số hoặc mô hình xác suất |

Nếu dữ liệu tháng 11 bao gồm **toàn bộ 450 lượt giao đã chốt, đúng phạm vi và đúng kết quả**, tỷ lệ 418/450 là **thống kê chính xác của 450 lượt đó**. Không bắt buộc gắn CI lấy mẫu cho mô tả **chính tập lượt giao đã quan sát**. Khi muốn suy từ nhóm lượt quan sát sang **hiệu suất dài hạn của quá trình** hoặc tổng thể rộng hơn, phải nêu cách lấy mẫu và giả định (độc lập, phân nhóm, thay đổi theo thời gian...) trước khi tính khoảng thống kê.

### 6.2. Khoảng tin cậy: chỉ vẽ khi có phương pháp phù hợp

Ví dụ một cuộc khảo sát chọn mẫu khách hàng để ước lượng mức hài lòng của **tổng thể khách hàng**. Nếu báo cáo dùng khoảng tin cậy 95%, chú thích nên ghi **phương pháp, cỡ mẫu, tỷ lệ trả lời, trọng số nếu có** và các giới hạn đại diện mẫu.

Một CI 95% mô tả một **quy trình tạo khoảng** có độ bao phủ dài hạn khoảng 95% khi giả định phương pháp phù hợp. Nó không có nghĩa “95% khách hàng nằm trong khoảng” và không tự chứng minh dự báo kỳ sau sẽ nằm trong khoảng. Khi mẫu được chọn thiên lệch hoặc thiếu nhóm khách quan trọng, CI hẹp vẫn có thể gây hiểu lầm.

Đối với tỷ lệ, phương pháp tính khoảng như Wilson, bootstrap theo thiết kế mẫu hoặc cách khác phải được chỉ rõ. Không vẽ thanh **±5%** tùy ý rồi gắn nhãn “CI 95%”. Khi so sánh hai vùng, khoảng chồng lặp hay không chồng lặp cũng **không thay thế** một phép kiểm định chênh lệch được thiết kế phù hợp.

### 6.3. Khoảng dự báo: phải cho người xem thấy rủi ro vượt ngưỡng

Giả sử mô hình dự báo riêng cho **kỳ tiếp theo** cho kết quả giả định:

- **Điểm dự báo tỷ lệ giao đúng hạn:** 94,5%.
- **Khoảng dự báo 80% đã được giả định hiệu chỉnh:** từ **91,5% đến 97,0%**.
- **Mục tiêu kỳ tới:** tối thiểu **96,0%**.

Đề xuất biểu đồ:

~~~text
Tỷ lệ đúng hạn kỳ tiếp theo (DỰ BÁO, chưa phải thực tế)
Điểm dự báo                 94,5%
Khoảng dự báo 80%        [91,5% ------------------- 97,0%]
Đường mục tiêu                             96,0%
Kết luận ngắn: Khoảng dự báo cắt qua mục tiêu; chưa chắc đạt.
~~~

Trên biểu đồ thật, dải dự báo và đường mục tiêu phải dùng **cùng trục tỷ lệ**, điểm dự báo ở trong dải, chú giải cho biết mức bao phủ **80%**, đơn vị và kỳ. Không dùng cùng màu/kiểu nét cho thực tế và dự báo; có thể dùng nét đứt cho đoạn dự báo và dải trong suốt cho khoảng bất định.

**Diễn giải cẩn trọng:** 94,5% là điểm dự báo **dưới** mục tiêu, nhưng khoảng dự báo bao gồm cả kết quả thấp hơn và cao hơn 96%. Nếu mô hình có độ bao phủ 80% được kiểm chứng trên các kỳ tương tự, nhiều kết quả tương lai kỳ vọng rơi trong dải theo giả định đó; không bảo đảm kết quả kỳ cụ thể. **Không thể suy ra xác suất đạt mục tiêu chỉ bằng cách nhìn hai đầu dải** nếu chưa có phân phối dự báo được hiệu chỉnh.

Dải nên mở rộng theo kỳ hạn nếu sai số dự báo tăng theo thời gian và kết quả kiểm định xác nhận. Không kéo một dải cố định từ tuần 1 tới tuần 12 chỉ vì thuận tiện thiết kế. Với tỷ lệ, phương pháp dự báo cũng cần giữ các giá trị trong phạm vi hợp lệ **0–100%**.

### 6.4. Dữ liệu thiếu: tính cận thay vì gọi đó là CI

Giả sử sau khi trích xuất **450 lượt đã có trạng thái** ở mục 4, hệ thống phát hiện **thêm 20 lượt giao của cùng kỳ đã xác nhận đủ điều kiện** nhưng chưa có kết quả đúng hạn hay trễ. Đây là **kịch bản dữ liệu chưa hoàn chỉnh** để học; không dùng nó thay thế con số chốt của mục 4.

Lúc này số lượt đủ điều kiện toàn bộ là **470**, trong đó 450 đã biết trạng thái; 20 chưa biết. Trường hợp xấu nhất là cả 20 đều trễ, tốt nhất là cả 20 đều đúng hạn:

~~~text
Tổng đủ điều kiện                  = 450 + 20 = 470 lượt
Đúng hạn đã xác minh               = 418 lượt
Số chưa biết trạng thái            = 20 lượt

Cận thấp có thể xảy ra             = 418 / 470 * 100% ≈ 88,94%
Cận cao có thể xảy ra              = (418+20) / 470 * 100% ≈ 93,19%

Khoảng do trạng thái chưa biết     = [88,94%; 93,19%]
Mức hoàn chỉnh trạng thái          = 450 / 470 * 100% ≈ 95,74%
~~~

**Đây là khoảng cận logic**, không phải khoảng tin cậy thống kê hay dự báo. Không có xác suất nào được gán cho tình huống 20 lượt chưa biết; cũng không nên lấy trung điểm của hai cận và gọi là số KPI chính thức.

Với ngưỡng ở mục 2, **88,94%** thuộc mức nghiêm trọng, còn **93,19%** thuộc mức cần theo dõi. Vì kết luận trạng thái **chưa ổn định khi bổ sung 20 lượt**, dashboard nên hiển thị **CHƯA ĐỦ DỮ LIỆU**, số lượng chưa xác minh và cận có thể xảy ra, thay vì chọn màu nghiêm trọng hoặc theo dõi một cách chắc chắn.

Nếu không biết chính xác còn bao nhiêu lượt chưa đến nguồn, ngay cả cận trên 93,19% cũng chưa được bảo đảm. Cần xác minh **tổng số lượt đủ điều kiện**, độ đầy đủ của pipeline và quy tắc chốt kỳ trước khi dùng cận như trên.

### 6.5. Khi nào phải thay số KPI bằng trạng thái chưa xác định?

Một số tình huống cần phân biệt:

- **Mẫu số bằng 0:** tỷ lệ không xác định, không gán 0% hoặc 100%.
- **Thiếu trạng thái quan trọng:** tỷ lệ “trên bản ghi đã biết” có thể dùng nội bộ để kiểm tra nguồn, nhưng phải gắn nhãn **tạm tính**, không suy là tỷ lệ toàn tập.
- **Nguồn không làm mới đúng lịch:** hiển thị lần cập nhật thành công cuối; không đổi tên dữ liệu cũ thành “hôm nay”.
- **Cỡ mẫu quá nhỏ:** có thể tính tỷ lệ nhưng rất nhạy với một lượt; hiển thị n và quy tắc cảnh báo “cần xem xét” phù hợp. Không nhầm ít quan sát với dữ liệu bị thiếu.
- **Forecast không có kiểm chứng:** chỉ hiển thị như kịch bản giả định, không gắn “80% tin cậy” không có căn cứ.

## 7. Bố cục trang dashboard có cả mục tiêu, cảnh báo và bất định

Một wireframe minh họa cho trưởng bộ phận vận hành:

~~~text
CHẤT LƯỢNG GIAO HÀNG — THÁNG 11/2026
Phạm vi: Bắc / Trung / Nam | Kỳ đã chốt | Múi giờ: Asia/Ho_Chi_Minh
Nguồn + thời gian làm mới: lấy từ log thực tế của hệ thống

[Đúng hạn: 92,89%] [Mục tiêu: >=96,00%] [Chênh: -3,11 điểm %]
[NGHIÊM TRỌNG]    [418/450 lượt]         [Đã đối soát trạng thái]

Chọn: [Kỳ] [Vùng] [Đơn vị vận chuyển nếu có dữ liệu] [Đặt lại]

BIỂU ĐỒ THEO VÙNG                XU HƯỚNG THEO KHOẢNG
Bắc   95,00%  Theo dõi            K1 90,91% ... K4 89,57%
Trung 90,00%  Nghiêm trọng        Đường mục tiêu 96%, ngưỡng 93%
Nam   96,00%  Đạt                Hiện n cho từng điểm

CHI TIẾT: Vùng | Đúng hạn | Tổng lượt | Tỷ lệ | Trạng thái
Ghi chú: Định nghĩa đúng hạn; phạm vi; nguồn; thời gian chốt;
         ngưỡng có hiệu lực; xử lý dữ liệu thiếu; phương pháp dự báo.
~~~

Khi thay dữ liệu thực tế bằng dự báo kỳ tới, cần **chuyển tiêu đề và nhãn**, không để người dùng nghĩ điểm 94,5% là kết quả đã quan sát. Một biểu đồ dự báo riêng có thể có dải 80%; một bảng chất lượng dữ liệu riêng có số lượt thiếu; hai thứ không dùng chung một vùng tô như thể cùng loại bất định.

### Nguyên tắc thẩm mỹ và khả năng truy cập

1. **Không chỉ dùng màu:** viết “Đạt”, “Theo dõi”, “Nghiêm trọng”, “Chưa đủ dữ liệu”; dùng cả biểu tượng hoặc mẫu nét nếu phù hợp, nhưng không chỉ trông vào chúng.
2. **Dùng chú giải cố định và ít mức:** cùng KPI, cùng quy tắc màu/nhãn giữa các trang và kỳ có cùng phiên bản ngưỡng.
3. **Giữ thang đo trung thực:** trình bày cùng đơn vị; điểm, khoảng và mục tiêu cùng trục; nếu trục bị thu hẹp phải công bố rõ.
4. **Không làm các vùng cảnh báo lấn át số liệu:** nền nhạt, đường tham chiếu và nhãn rõ thường dễ đọc hơn khối màu bão hòa toàn trang.
5. **Giữ phương án đọc không cần hover:** bảng chi tiết, nhãn trực tiếp, nguồn và ghi chú phải truy cập được trên điện thoại/PDF/in.
6. **Thứ tự đọc hợp lý:** kỳ và độ mới → thực tế và mục tiêu → trạng thái → vùng có vấn đề → xu hướng/chi tiết → giải thích bất định.
7. **Số liệu và cảnh báo cùng ngữ cảnh lọc:** chọn vùng Trung phải đổi tử số, mẫu số, nhãn và trạng thái về Trung; không dùng 180/200 để so với một mục tiêu dành riêng vùng khác nếu chưa xác nhận.

## 8. Quy tắc tính toán và trạng thái cảnh báo trong SQL

Để báo cáo đúng, nên tính từ các **thành phần cộng được** thay vì lưu tỷ lệ đã làm tròn rồi lấy trung bình. Giả sử bảng minh họa **fact_delivery** có một dòng trên mỗi lượt giao đủ điều kiện, trường **on_time_flag** bằng 1 nếu đúng hạn, 0 nếu trễ, và **NULL** nếu chưa xác minh; các khóa duy nhất và vùng đã ánh xạ đúng.

~~~sql
-- SQL minh họa: nêu rõ UNKNOWN thay vì tự loại khỏi mẫu số.
WITH counts AS (
    SELECT
        region,
        COUNT(*) AS eligible_total,
        SUM(CASE WHEN on_time_flag = 1 THEN 1 ELSE 0 END)
            AS on_time_count,
        SUM(CASE WHEN on_time_flag IS NULL THEN 1 ELSE 0 END)
            AS unknown_count
    FROM fact_delivery
    WHERE report_month = '2026-11'
      AND eligible_flag = 1
    GROUP BY region
),
measures AS (
    SELECT
        region, eligible_total, on_time_count, unknown_count,
        CASE
            WHEN unknown_count = 0
            THEN 100.0 * on_time_count / NULLIF(eligible_total, 0)
        END AS on_time_pct
    FROM counts
)
SELECT
    region, eligible_total, on_time_count, unknown_count, on_time_pct,
    CASE
        WHEN eligible_total = 0 THEN 'NO_DATA'
        WHEN unknown_count > 0 THEN 'INCOMPLETE'
        WHEN eligible_total < 30 THEN 'LOW_VOLUME_REVIEW'
        WHEN on_time_pct >= 96.0 THEN 'ON_TARGET'
        WHEN on_time_pct >= 93.0 THEN 'WARNING'
        ELSE 'CRITICAL'
    END AS display_status
FROM measures;
~~~

Đây chỉ là quy tắc minh họa với ngưỡng **n < 30** dùng để nhắc xem xét tính ổn định của tỷ lệ ở nhóm ít lượt, **không phải chuẩn thống kê phổ quát**. Doanh nghiệp có thể chọn cách hiển thị tỷ lệ cùng cảnh báo cỡ mẫu thay vì thay thế trạng thái cảnh báo bằng LOW_VOLUME_REVIEW; cần thống nhất với người sở hữu KPI.

Truy vấn trên giả định **mọi lượt giao đủ điều kiện đã được đưa vào bảng**. Nếu cả một phần dữ liệu chưa được nạp, đếm **NULL** trong bảng cũng không thể phát hiện phần thiếu đó; phải kiểm tra đối soát số lượt nguồn với số lượt nạp, lịch tải và chốt kỳ. Để tính **toàn công ty**, cần tổng hợp lại **tử số và mẫu số trên toàn bộ lượt**, không lấy AVG của ba tỷ lệ theo vùng.

### 8.1. Khi chuyển vào Power BI, Tableau, Looker hoặc Excel

| Công cụ | Cách thực hiện có thể dùng | Kiểm tra quan trọng |
|---|---|---|
| **Excel / PivotTable** | Cột 1/0/thiếu, Pivot SUM số lượt đúng hạn và tổng lượt đủ điều kiện; tính tỷ lệ từ hai tổng; định dạng điều kiện theo ngưỡng | Đừng AVERAGE tỷ lệ vùng; phân biệt ô trống, 0 và dữ liệu chưa tải; giữ mốc chốt |
| **Power BI** | Measure tử số/mẫu số, dùng DIVIDE và điều kiện trạng thái; đường mục tiêu, conditional formatting, tooltip/chi tiết; dải forecast từ nguồn có phương pháp | Quan hệ bảng, filter context, cách tính tổng, RLS; đường ngưỡng đúng phiên bản |
| **Tableau** | Calculated field cho thành phần KPI, reference line/band, mark và tooltip, dashboard filter; dải khoảng nếu dữ liệu đầu vào có | Aggregate của tỷ lệ, mức chi tiết LOD, phạm vi filter của từng worksheet, ý nghĩa error bars |
| **Looker** | Measure COUNT/SUM phù hợp, dimension trạng thái, dashboard tile với ngưỡng/bộ lọc, metadata và cảnh báo khi có hỗ trợ | Join fanout, ngữ nghĩa measure, filter mapping từng tile, lịch cập nhật và phân quyền |

Tính năng cảnh báo tự động hoặc dải dự báo có thể khác nhau theo phiên bản, quyền sử dụng, hình thức kết nối và thiết lập từng nền tảng. **Hợp đồng KPI và bộ số nghiệm thu** cần được kiểm tra trực tiếp, không giả định chỉ vì cùng màu trên hai công cụ thì logic giống nhau.

### 8.2. Giảm cảnh báo nhiễu mà không giấu sự cố

Nếu KPI dao động sát ngưỡng theo từng giờ, cảnh báo lặp nhiều lần có thể làm người vận hành bỏ qua thông báo. Có thể dùng **quy tắc duy trì qua hai kỳ**, **khoảng đệm (hysteresis)** hoặc mức độ ưu tiên theo quy mô, nhưng chúng phải được viết rõ:

- Ví dụ: cảnh báo **theo dõi** khi tỷ lệ dưới 96% trong **hai lần chốt liên tiếp**; cảnh báo nghiêm trọng dưới 93% được chuyển ngay.
- Quy tắc thời gian phản ứng và mốc chốt phải được công bố: “Hai kỳ liên tiếp” khác “Hai lần refresh của cùng kỳ”.
- Không trì hoãn cảnh báo chất lượng dữ liệu trọng yếu chỉ để giảm số lần gửi.
- Ghi nhận trạng thái mới, trạng thái cũ, lúc thay đổi, người nhận và hành động xử lý; cho phép truy vết lý do một cảnh báo xuất hiện.

Ngưỡng và phương pháp làm mượt cần được phê duyệt dựa trên hậu quả thực tế của bỏ sót hay báo động nhầm, không chọn chỉ vì biểu đồ trông ổn định hơn.

## 9. Kiểm tra nghiệm thu trước khi công bố

| Kiểm tra | Kết quả kỳ vọng trong bộ dữ liệu mẫu |
|---|---|
| Định nghĩa KPI | Đúng hạn / đủ điều kiện, số lượt và kỳ rõ ràng |
| Vùng Bắc | **190/200 = 95,00%**, **CẦN THEO DÕI** |
| Vùng Trung | **180/200 = 90,00%**, **NGHIÊM TRỌNG** |
| Vùng Nam | **48/50 = 96,00%**, **ĐẠT MỤC TIÊU** |
| Toàn công ty | **418/450 = 92,89%**, **NGHIÊM TRỌNG** |
| Đối soát nhóm | Tổng đúng hạn **418**, tổng đủ điều kiện **450**, tổng trễ **32** |
| Khoảng cách mục tiêu | **−3,11 điểm %**, thiếu **14 lượt** theo mục tiêu 96% trên 450 lượt |
| Vùng biên ngưỡng | **93,00%** là theo dõi; **96,00%** là đạt |
| Thử dữ liệu chưa đầy đủ | 20 lượt chưa biết → **[88,94%; 93,19%]**, trạng thái **CHƯA ĐỦ DỮ LIỆU** |
| Dự báo kỳ tới | Điểm **94,5%**, khoảng dự báo **80% [91,5%; 97,0%]**, cắt qua 96% |
| Bộ lọc vùng | Khi chọn Nam, thẻ và biểu đồ dùng **48/50**, không lấy 48 chia 450 |
| Khả năng truy cập | Có nhãn trạng thái, số và đơn vị; không chỉ dùng màu |
| Độ mới và nguồn | Hiển thị thời điểm chốt/thời điểm cập nhật từ thực tế; lỗi nguồn có cảnh báo |

Những sai sót cần tránh:

1. **Vẽ màu cảnh báo mà không có ngưỡng bằng số:** người đọc không biết mức nào kích hoạt hành động.
2. **Nhầm tỷ lệ với điểm phần trăm:** 92,89% thấp hơn 96% là **3,11 điểm %**, không phải “3,11% thấp hơn”.
3. **Cộng hoặc trung bình tỷ lệ vùng:** mẫu số khác nhau làm lệch tổng.
4. **Gộp nhóm dữ liệu chưa xác minh vào nhóm đạt hoặc không đạt:** vô tình biến trạng thái thiếu thành kết quả nghiệp vụ.
5. **Tô xanh vì dự báo điểm cao:** bỏ qua khoảng dự báo cắt qua ngưỡng.
6. **Gắn CI 95% không rõ phương pháp:** truyền thông sự chắc chắn không có căn cứ.
7. **Dùng ngưỡng 2026 cho dữ liệu 2025 mà không ghi rõ:** phá vỡ so sánh lịch sử.
8. **Coi vượt giới hạn thống kê là vi phạm mục tiêu:** hai loại đường tham chiếu giải đáp hai câu hỏi khác nhau.
9. **Ẩn cỡ mẫu nhỏ:** 48/50 = 96% không có nghĩa cùng mức ổn định 960/1.000 = 96% khi suy rộng sang kỳ tới.
10. **Không thử giao diện khi lọc:** target, tỷ lệ, nhãn ngưỡng và tooltip có thể dùng các phạm vi khác nhau.

## 10. Bài thực hành: thiết kế một biểu đồ KPI có cảnh báo và bất định

Một hệ thống giao hàng **giả định khác** dùng cùng quy tắc mức cảnh báo của mục 2: **đạt khi tỷ lệ ≥96%**, **theo dõi khi từ 93% đến dưới 96%**, **nghiêm trọng khi dưới 93%**. Mỗi lượt là một đơn vị độc lập, đúng định nghĩa và đã xác minh. Dữ liệu thuộc cùng kỳ, ba nhóm **X, Y, Z** không trùng:

| Nhóm | Lượt đúng hạn | Tổng lượt đã xác minh |
|---|---:|---:|
| X | 92 | 100 |
| Y | 188 | 200 |
| Z | 141 | 150 |

Yêu cầu:

1. Tính tỷ lệ đúng hạn của X, Y, Z, toàn bộ và phân loại từng nhóm vào trạng thái phù hợp. Có được lấy trung bình ba tỷ lệ không?
2. Tính tổng số lượt cần đúng hạn để đạt mục tiêu **96%** trên tổng lượt đã xác minh; nêu chênh lệch giữa số đã đạt và số yêu cầu.
3. Vẽ một wireframe cho trang BI: tiêu đề, điểm thực tế, đường mục tiêu, vùng cảnh báo, cỡ mẫu, bộ lọc, ghi chú nguồn và trạng thái độ mới.
4. Giả sử xuất hiện **10 lượt giao khác thuộc cùng kỳ đã biết đủ điều kiện nhưng thiếu trạng thái**. Tính hai cận tỷ lệ toàn kỳ nếu cả 10 đều trễ hoặc cả 10 đều đúng hạn; giải thích trạng thái KPI nên hiển thị ra sao.
5. Phân biệt cách hiển thị ba thông tin: **đã quan sát 421/450**, **ước lượng từ mẫu có CI** và **dự báo kỳ tới kèm khoảng dự báo 80%**. Có thể dùng một chú giải “độ tin cậy” cho cả ba không?
6. Đưa ra ít nhất ba phép kiểm thử trước khi phát hành dashboard, trong đó có một kiểm tra về bộ lọc, một kiểm tra về ngưỡng biên và một kiểm tra về dữ liệu thiếu.

### Gợi ý tự đối chiếu

- X = **92/100 = 92,00%**, **NGHIÊM TRỌNG**; Y = **188/200 = 94,00%**, **CẦN THEO DÕI**; Z = **141/150 = 94,00%**, **CẦN THEO DÕI**. Tổng = **421/450 ≈ 93,56%**, **CẦN THEO DÕI**. Không dùng trung bình đơn giản 92%, 94%, 94% vì quy mô nhóm khác nhau.
- Muốn đạt ít nhất 96% trong 450 lượt, cần **0,96 × 450 = 432 lượt đúng hạn**. Chênh lệch là **421 − 432 = −11 lượt** trên cùng mẫu.
- Wireframe nên hiển thị **“Tỷ lệ đúng hạn 93,56% · Mục tiêu ≥96% · Theo dõi · 421/450 lượt”**; biểu đồ chấm theo X/Y/Z có đường ngưỡng 93% và mục tiêu 96%, cùng trạng thái và nguồn cập nhật.
- Khi thêm 10 lượt đã xác nhận đủ điều kiện nhưng chưa biết kết quả: tổng lượt **460**; cận thấp **421/460 ≈ 91,52%**, cận cao **431/460 ≈ 93,70%**. Khoảng này cắt qua ranh giới 93%; phải hiển thị **CHƯA ĐỦ DỮ LIỆU**, không tự quyết nghiêm trọng hay theo dõi.
- Tỷ lệ đã quan sát là mô tả của tập 450 lượt xác minh; CI chỉ có ý nghĩa với mục tiêu suy luận và phương pháp lấy mẫu phù hợp; prediction interval liên quan kết quả tương lai. Ba loại phải có nhãn và giải thích riêng.
- Kiểm tra bộ lọc X phải cho **92/100**, không chia 92 cho 450; đúng **93%** phải thuộc theo dõi; khi có lượt thiếu trạng thái phải hiện cảnh báo chưa chốt và số lượng thiếu thay vì tô nhãn đạt.

## Ghi nhớ

**Mục tiêu cho biết cần đạt đâu; ngưỡng cảnh báo cho biết khi nào cần hành động; mức độ không chắc chắn cho biết ta có thể tin và sử dụng kết quả đến đâu.** Biểu đồ BI đáng tin phải thể hiện cả ba trên cùng ngữ cảnh dữ liệu, đúng chiều KPI, có cỡ mẫu, kỳ, nguồn và quy tắc tính minh bạch. Không nhầm tỷ lệ thực tế với dự báo, khoảng cận do dữ liệu thiếu với khoảng thống kê, hay màu trạng thái với bằng chứng kết luận. Khi kết hợp biểu đồ rõ ràng với đối soát số liệu, cảnh báo có chủ sở hữu và ghi chú trung thực, dashboard trên Excel, Power BI, Tableau hoặc Looker sẽ hỗ trợ quyết định kinh doanh chính xác hơn.
