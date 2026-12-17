# Phân tích mô tả, chẩn đoán và giới hạn diễn giải kết quả

Trong **Business Intelligence (BI)**, số liệu chỉ hỗ trợ quyết định tốt khi người phân tích phân biệt được ba việc: **mô tả điều đã xảy ra**, **tìm hiểu những yếu tố có thể giải thích sự thay đổi** và **xác định điều chưa thể kết luận**. Bài học này đặt trong phạm vi xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, mô hình hóa dữ liệu, kiểm tra số liệu, thiết kế bảng tính và dashboard, sau đó tổ chức cập nhật trên Excel, Power BI, Tableau hoặc Looker.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt câu hỏi mô tả với câu hỏi chẩn đoán; nhận ra khi nào một kết luận đã vượt quá bằng chứng.
2. Tính và đọc đúng các chỉ số đếm, tỷ lệ, mức thay đổi tuyệt đối, phần trăm và **điểm phần trăm**.
3. Dùng phân khúc, phễu, đối chiếu thời gian và phân rã chỉ số để khoanh vùng nguyên nhân khả dĩ.
4. Nhận biết sai lệch do dữ liệu thiếu, định nghĩa KPI khác nhau, cơ cấu nhóm thay đổi, yếu tố nhiễu và thiên lệch chọn mẫu.
5. Trình bày phát hiện BI thành nhận định kiểm chứng được, cùng hành động kiểm tra tiếp theo.

## 1. Phân tích mô tả và chẩn đoán khác nhau thế nào?

| Cấp độ phân tích | Câu hỏi chính | Đầu ra phù hợp | Giới hạn |
|---|---|---|---|
| **Mô tả** (*descriptive*) | Chuyện gì đã xảy ra? Khi nào, ở đâu, với nhóm nào? | Tổng hợp KPI, biểu đồ xu hướng, bảng phân khúc, chênh lệch so với mục tiêu | Không tự giải thích nguyên nhân |
| **Chẩn đoán** (*diagnostic*) | Biến động tập trung ở khâu nào? Yếu tố nào có thể liên quan? | Phân rã KPI, drill-down, so sánh nhóm, giả thuyết và bằng chứng đối chiếu | Thường chỉ cho thấy mối liên hệ hoặc giả thuyết |
| **Dự báo** (*predictive*) | Điều gì có thể xảy ra tiếp theo? | Dự báo và khoảng bất định | Phụ thuộc dữ liệu, mô hình và giả định |
| **Khuyến nghị/tối ưu** (*prescriptive*) | Nên chọn hành động nào theo mục tiêu và ràng buộc? | Kịch bản, phương án phân bổ nguồn lực | Phụ thuộc đánh giá tác động và chi phí |

Ví dụ: “Tỷ lệ chuyển đổi giảm từ 3,0% xuống 2,5%” là **mô tả**. “Sự sụt giảm chủ yếu tập trung ở kênh Paid, đồng thời tỷ trọng phiên từ Paid tăng” là **chẩn đoán dựa trên phân rã dữ liệu**. “Quảng cáo làm tỷ lệ chuyển đổi giảm” là **kết luận nhân quả**, cần thiết kế kiểm chứng mạnh hơn mới có thể đưa ra.

Một quy trình BI thường đi từ mô tả đến chẩn đoán rồi kiểm chứng quyết định. Không phải dashboard càng nhiều biểu đồ thì kết luận càng đáng tin; chất lượng phụ thuộc định nghĩa chỉ số, mẫu so sánh và dữ liệu gốc.

## 2. Chuẩn hóa phép đo trước khi diễn giải

### 2.1. Xác định đơn vị phân tích và mẫu số

Một số KPI thương mại điện tử thông dụng:

| Chỉ số | Công thức | Đơn vị và lưu ý |
|---|---|---|
| Phiên truy cập (*sessions*) | Đếm số phiên theo quy tắc tracking | **Phiên**, không đồng nghĩa số người dùng |
| Đơn hàng hợp lệ | Đếm đơn đáp ứng trạng thái quy định | **Đơn**; phải thống nhất cách loại hủy, hoàn |
| Tỷ lệ chuyển đổi phiên | Đơn hàng hợp lệ ÷ phiên truy cập × 100% | **%**; tử số và mẫu số phải cùng phạm vi, kỳ và quy ước gán kênh |
| Giá trị đơn trung bình (*AOV*) | Doanh thu đơn hàng ÷ số đơn hàng hợp lệ | VND/đơn; phụ thuộc quy định doanh thu |
| Doanh thu theo kỳ | Tổng giá trị đơn theo định nghĩa được chốt | VND; phân biệt doanh thu gộp, thuần, ghi nhận |
| ROAS của quảng cáo | Doanh thu được quy gán cho quảng cáo ÷ chi phí quảng cáo | Lần; phải ghi rõ quy tắc và cửa sổ quy gán |

Ở một hệ thống thực, “đơn hàng/phiên” chỉ hợp lý khi cách ghi nhận đơn và phiên đã nhất quán: một đơn có thể xảy ra sau phiên truy cập, một khách có thể tạo nhiều phiên, và hệ thống quảng cáo có thể dùng cách quy gán khác hệ thống bán hàng. Vì vậy, **công thức đúng chưa đủ nếu định nghĩa và độ hạt dữ liệu sai**.

Cần có *từ điển chỉ số* tối thiểu gồm: tên KPI, ý nghĩa kinh doanh, công thức, tử số, mẫu số, bộ lọc, múi giờ, thời điểm ghi nhận, nguồn dữ liệu, người phụ trách và nhịp cập nhật. Nếu các nhóm dùng định nghĩa “đơn thành công” khác nhau, cùng một dashboard vẫn có thể tạo ra hai “sự thật”.

### 2.2. Đọc đúng mức tăng giảm

- **Chênh lệch tuyệt đối:** số kỳ B trừ số kỳ A, ví dụ 1.250 − 1.200 = **50 đơn**.
- **Mức thay đổi tương đối:** (B − A) ÷ A × 100%, ví dụ 50 ÷ 1.200 ≈ **4,17%**.
- **Điểm phần trăm:** tỷ lệ B trừ tỷ lệ A, ví dụ 2,5% − 3,0% = **−0,5 điểm phần trăm**.
- **Mức thay đổi tương đối của tỷ lệ:** (2,5% − 3,0%) ÷ 3,0% ≈ **−16,67%**.

Không viết “giảm 0,5%” khi ý cần nói là “giảm 0,5 điểm phần trăm”. Với các tỷ lệ, hai cách diễn đạt này khác nhau đáng kể.

**Quy tắc tổng hợp:** tỷ lệ chuyển đổi chung = **tổng đơn ÷ tổng phiên**, không lấy trung bình đơn giản các tỷ lệ của từng kênh nếu quy mô phiên khác nhau. Trung bình không trọng số có thể làm sai diễn giải.

### 2.3. Chọn mốc so sánh có ý nghĩa

Đặt câu hỏi trước khi vẽ biểu đồ: so với kỳ trước, cùng kỳ năm trước, ngân sách hay mục tiêu? Cần ghi rõ độ dài kỳ, số ngày trong tuần, lịch khuyến mãi, ngày nghỉ, mùa vụ và thay đổi tracking. Một tháng 31 ngày có thể nhiều đơn hơn tháng 28 ngày dù số đơn/ngày không tăng. Khi phù hợp, bổ sung chỉ số chuẩn hóa như **đơn/ngày**, **doanh thu/phiên**, hoặc so sánh hai kỳ gồm cùng số tuần.

## 3. Phân tích mô tả: làm rõ “đã xảy ra điều gì”

Một chuỗi thao tác thực tế:

1. **Chốt phạm vi:** kỳ báo cáo, đơn vị kinh doanh, địa lý, sản phẩm, kênh, định nghĩa dữ liệu hợp lệ.
2. **Đo bức tranh chung:** KPI hiện tại, giá trị kỳ gốc, chênh lệch, mục tiêu và mức hoàn thành.
3. **Vẽ xu hướng:** chuỗi ngày/tuần để phát hiện điểm gãy, tính mùa vụ và biến động bất thường; không chỉ so hai con số đầu/cuối.
4. **Phân đoạn:** nhóm theo kênh, sản phẩm, khu vực, thiết bị hoặc nhóm khách, nhưng phải giữ nguyên công thức và bộ lọc.
5. **Kiểm tra dữ liệu:** tổng các nhóm có đối soát với tổng toàn hệ thống không? Có giá trị rỗng, trùng lặp, ghi nhận trễ, ngày bị thiếu hay thay đổi hệ thống đo không?

Ví dụ, phát hiện “doanh thu tăng 4,17% nhưng tỷ lệ chuyển đổi giảm 0,5 điểm phần trăm” không mâu thuẫn. Doanh thu còn chịu ảnh hưởng của lượng phiên, tỷ lệ chuyển đổi và giá trị đơn hàng. Cần phân tích thành phần trước khi đánh giá hiệu quả.

### Đọc dashboard đúng cách

Một dashboard mô tả có thể gồm:

- Dải KPI có kỳ hiện tại, kỳ so sánh, mức biến động và ghi chú định nghĩa.
- Biểu đồ xu hướng theo ngày/tuần, có mốc thay đổi chiến dịch hoặc quy trình nếu biết.
- Bảng phân rã theo kênh/sản phẩm với cả **số lượng** và **tỷ lệ** để tránh đọc tỷ lệ tách khỏi quy mô.
- Bộ lọc có trạng thái hiển thị rõ, thời điểm làm mới dữ liệu và cảnh báo chất lượng dữ liệu.

Biểu đồ chỉ cho thấy dạng biến động; tiêu đề nên mô tả điều nhìn thấy, tránh dùng động từ nhân quả khi chưa được kiểm chứng.

## 4. Phân tích chẩn đoán: từ biến động tới giả thuyết

### 4.1. Bắt đầu bằng cây chỉ số

Với quy ước đơn giản hóa rằng đơn, phiên và doanh thu cùng phạm vi:

**Doanh thu = Phiên truy cập × Tỷ lệ chuyển đổi × Giá trị đơn trung bình.**

Nếu doanh thu đổi, hãy xác định thành phần nào đổi. Với từng thành phần, tiếp tục phân đoạn theo kênh, thiết bị hoặc nhóm khách. Đây là một **đẳng thức phân rã chỉ số**, không phải bằng chứng rằng thay đổi một thành phần sẽ tự động gây ra thay đổi doanh thu khi can thiệp.

Quy trình chẩn đoán hữu ích:

1. **Xác nhận tín hiệu:** biến động có vượt dao động thường gặp không; đã đủ dữ liệu kỳ chưa?
2. **Khoanh vùng:** nhóm nào đóng góp nhiều nhất cho mức thay đổi tổng thể, bằng số tuyệt đối và theo tỷ lệ?
3. **Phân rã:** thay đổi do **cơ cấu nhóm** (*mix*) hay do **hiệu suất trong nhóm**?
4. **Đối chiếu bằng chứng:** chiến dịch, thay đổi trang đích, lỗi thanh toán, tồn kho, giá, ưu đãi, sự cố tracking, nguồn traffic.
5. **Đặt giả thuyết có thể bác bỏ:** dự kiến dấu hiệu nào phải xuất hiện nếu giả thuyết đúng?
6. **Ưu tiên kiểm chứng:** độ lớn tác động tiềm năng, tính khả thi và độ tin cậy dữ liệu.

**Drill-down** nghĩa là đi từ tổng thể xuống chi tiết, ví dụ doanh thu → kênh → thiết bị → trang đích. Tuy nhiên, chia càng nhiều nhóm càng dễ gặp nhóm mẫu nhỏ hoặc phát hiện tình cờ; cần công bố số quan sát và tránh diễn giải một lát cắt rất nhỏ như xu hướng chung.

### 4.2. Bài toán thực hành xuyên suốt: thương mại điện tử

Giả sử doanh nghiệp theo dõi **hai kỳ liên tiếp, mỗi kỳ 28 ngày**, cùng quy tắc ghi nhận. Dữ liệu sau là **minh họa giả định**, không phải số liệu doanh nghiệp thực. Mỗi đơn hợp lệ được quy gán đúng một kênh; mỗi đơn trong ví dụ có giá trị 500.000 VND, chưa xét hoàn trả, thuế hoặc phí vận chuyển. Chi phí quảng cáo chỉ phát sinh ở kênh Paid.

| Kỳ | Kênh | Phiên | Đơn hợp lệ | Doanh thu (triệu VND) | Chi quảng cáo (triệu VND) |
|---|---|---:|---:|---:|---:|
| A | Organic | 20.000 | 800 | 400 | 0 |
| A | Paid | 20.000 | 400 | 200 | 120 |
| **A tổng** |  | **40.000** | **1.200** | **600** | **120** |
| B | Organic | 20.000 | 800 | 400 | 0 |
| B | Paid | 30.000 | 450 | 225 | 165 |
| **B tổng** |  | **50.000** | **1.250** | **625** | **165** |

**Bước mô tả:**

- Phiên tăng từ 40.000 lên 50.000: **+25%**.
- Đơn tăng từ 1.200 lên 1.250: **+50 đơn**, tương đương **+4,17%**.
- Doanh thu tăng từ 600 lên 625 triệu VND: **+4,17%**; AOV giữ ở **500.000 VND/đơn**.
- Chuyển đổi tổng giảm từ 1.200/40.000 = **3,0%** xuống 1.250/50.000 = **2,5%**, tức **−0,5 điểm phần trăm** hay **−16,67% tương đối**.

Doanh thu vẫn tăng vì lượng phiên tăng đủ bù cho tỷ lệ chuyển đổi thấp hơn. Chỉ nhìn doanh thu sẽ bỏ sót dấu hiệu về hiệu suất chuyển đổi.

**Bước chẩn đoán theo kênh:**

| Chỉ số | Organic A → B | Paid A → B |
|---|---|---|
| Phiên | 20.000 → 20.000 (**0%**) | 20.000 → 30.000 (**+50%**) |
| Đơn | 800 → 800 (**0%**) | 400 → 450 (**+12,5%**) |
| Chuyển đổi | 4,0% → 4,0% (**không đổi**) | 2,0% → 1,5% (**−0,5 điểm phần trăm**) |
| Tỷ trọng phiên toàn hệ thống | 50% → 40% | 50% → 60% |

Ta thấy đồng thời hai hiện tượng: **tỷ trọng phiên Paid tăng**, và **tỷ lệ chuyển đổi ngay trong Paid giảm**. Nếu chỉ báo cáo “Paid có nhiều đơn hơn”, ta dễ bỏ qua hiệu suất chuyển đổi giảm.

### 4.3. Phân rã tác động của cơ cấu nhóm và hiệu suất nhóm

Tỷ lệ chung là trung bình có trọng số của các tỷ lệ kênh:

- Tỷ lệ A = 50% × 4,0% + 50% × 2,0% = **3,0%**.
- Tỷ lệ B = 40% × 4,0% + 60% × 1,5% = **2,5%**.

Có nhiều cách phân rã. Chọn cách giữ **tỷ lệ từng kênh của A** khi tính hiệu ứng cơ cấu, sau đó dùng **tỷ trọng phiên B** khi tính hiệu ứng hiệu suất:

| Thành phần | Phép tính | Đóng góp vào biến động chuyển đổi chung |
|---|---|---:|
| **Thay đổi cơ cấu phiên** | (40% − 50%) × 4,0% + (60% − 50%) × 2,0% | **−0,2 điểm phần trăm** |
| **Thay đổi chuyển đổi trong kênh** | 40% × (4,0% − 4,0%) + 60% × (1,5% − 2,0%) | **−0,3 điểm phần trăm** |
| **Tổng** | −0,2 + (−0,3) | **−0,5 điểm phần trăm** |

Tính theo quy ước phân rã này, **0,2/0,5 = 40%** mức giảm tỷ lệ chung gắn với thay đổi cơ cấu phiên; **0,3/0,5 = 60%** gắn với thay đổi tỷ lệ trong từng kênh. Đây là **phân bổ số học** của biến động quan sát được; không thể diễn giải thành “40% do ngân sách quảng cáo gây ra”. Nếu chọn trọng số gốc/đích khác, phần phân bổ chi tiết có thể khác dù tổng chênh lệch không đổi; vì thế phải công bố quy ước tính.

Đồng thời, chi phí quảng cáo tăng 120 → 165 triệu VND (**+37,5%**). Theo số liệu minh họa và quy ước toàn bộ doanh thu Paid là doanh thu quy gán, **ROAS Paid** lần lượt bằng 200/120 ≈ **1,67 lần** và 225/165 ≈ **1,36 lần**. Chỉ số này mô tả doanh thu quy gán trên chi quảng cáo, **không đo lợi nhuận hay tác động tăng thêm** và chỉ so sánh được khi cửa sổ quy gán, mô hình attribution và phương pháp ghi chi phí nhất quán.

### 4.4. Từ quan sát sang kiểm tra có mục tiêu

Các giả thuyết **cần kiểm tra**, không phải kết luận, gồm:

| Giả thuyết | Dấu hiệu cần tìm | Cách kiểm tra |
|---|---|---|
| Paid mở rộng tới nhóm truy cập ít phù hợp hơn | Tỷ lệ chuyển đổi giảm chủ yếu ở chiến dịch/nhóm khách mới | So sánh chiến dịch, nguồn, thiết bị, khách mới/cũ với cùng định nghĩa |
| Trang đích hoặc thanh toán phát sinh vấn đề | Rơi mạnh ở một bước trong phễu hoặc một thiết bị | Kiểm tra sự kiện trang đích → sản phẩm → giỏ → thanh toán; đối chiếu log lỗi |
| Khuyến mãi/giá/tồn kho thay đổi | Tỷ lệ giảm tập trung ở SKU hoặc thời điểm có thay đổi | Đối soát lịch sử giá, tồn kho, ưu đãi và ngày triển khai |
| Quy tắc đo lường thay đổi | Lượng phiên tăng bất thường, phân bổ nguồn đổi, tracking bị trùng | So sánh bản phát hành tracking, định nghĩa session, mẫu sự kiện, hệ thống đối soát |

Ngay cả khi thấy sự trùng khớp về thời điểm, không được mặc nhiên kết luận một yếu tố đã gây ra biến động.

## 5. Những giới hạn phải nêu khi diễn giải BI

### 5.1. Tương quan, phân rã và nhân quả là ba mức bằng chứng khác nhau

Nếu ngân sách Paid tăng cùng lúc tỷ lệ chuyển đổi Paid giảm, có thể có nhiều cách giải thích: chiến dịch mở rộng sang tệp khách ít phù hợp, nhu cầu thị trường thay đổi, ưu đãi kết thúc, lỗi trải nghiệm hoặc cách đo thay đổi. Dữ liệu tổng hợp hai kỳ **không xác định được nguyên nhân thực**.

Để đánh giá tác động của một thay đổi, cần thiết kế phù hợp, chẳng hạn:

- **Thử nghiệm A/B ngẫu nhiên**, với đơn vị phân nhóm, chỉ số chính, thời gian và cách xử lý trường hợp chồng chéo được xác định trước.
- **So sánh nhóm đối chứng phù hợp** hoặc phân tích trước/sau có kiểm soát các yếu tố nhiễu; các phương pháp quan sát vẫn cần giả định rõ và kiểm tra độ nhạy.

Không áp dụng thử nghiệm hay hồi quy chỉ để có một con số “tác động” khi dữ liệu, giả định hoặc năng lực đo chưa đáp ứng.

### 5.2. Bẫy dữ liệu tổng hợp và cơ cấu nhóm

**Nghịch lý Simpson** xảy ra khi xu hướng ở dữ liệu tổng có thể khác hoặc ngược xu hướng trong các nhóm, do tỷ trọng các nhóm thay đổi. Ví dụ ở trên minh họa **hiệu ứng cơ cấu** nhưng không phải trường hợp đảo chiều hoàn toàn: Organic giữ nguyên tỷ lệ, Paid giảm, tổng cũng giảm. Khi đọc tỷ lệ chung, luôn xem đồng thời **trọng số và tỷ lệ từng nhóm**.

Tránh lấy trung bình các tỷ lệ mà không có trọng số, hoặc kết luận rằng một kênh “kém hiệu quả” chỉ từ tỷ lệ thấp hơn khi vai trò của các kênh trong hành trình khách hàng khác nhau.

### 5.3. Các nguồn sai lệch thường gặp

| Rủi ro | Vì sao làm lệch kết luận | Biện pháp |
|---|---|---|
| **Thiếu dữ liệu, ghi nhận trễ** | Kỳ gần nhất thấp giả tạo, dữ liệu chưa chốt | Thể hiện ngày khóa sổ, độ trễ cập nhật; so cùng trạng thái hoàn tất |
| **Trùng đơn/trùng phiên** | Phình tử số hoặc mẫu số | Kiểm tra khóa duy nhất, idempotency và quy tắc deduplicate |
| **Đổi định nghĩa KPI/tracking** | Hai kỳ dùng hệ đo khác nhau | Phiên bản hóa metric, ghi changelog, kiểm tra tính tương thích |
| **Thiên lệch chọn mẫu** | Chỉ phân tích khách có phát sinh mua hàng hoặc khách được ghi nhận | Xác định quần thể đủ điều kiện và tỷ lệ thiếu quan sát |
| **Biến nhiễu/mùa vụ** | Ngày lễ, giá, tồn kho, chiến dịch đồng thời thay đổi | So kỳ tương đồng, phân đoạn và dùng đối chứng khi có thể |
| **Nhóm quá nhỏ** | Tỷ lệ dao động lớn, kết quả kém ổn định | Hiển thị số mẫu; cân nhắc khoảng tin cậy và quy tắc ngưỡng |
| **Sai cấp độ kết hợp bảng** | Join phiên theo ngày với từng dòng đơn có thể nhân đôi số phiên | Chốt grain từng fact, tổng hợp đúng grain trước khi kết hợp |
| **Quy gán kênh khác nhau** | Đơn có thể bị gán Paid/Organic khác theo công cụ | Chốt cửa sổ và mô hình attribution, đối soát nguồn |

Phân tích chỉ một nhóm còn sống sót hoặc được quan sát đầy đủ cũng dễ dẫn tới **thiên lệch sống sót**. Ví dụ chỉ khảo sát khách còn hoạt động có thể bỏ qua lý do rời bỏ của khách đã ngừng mua.

### 5.4. Không nhầm “ý nghĩa thống kê” với “giá trị kinh doanh”

Một chênh lệch có thể xuất hiện do dao động ngẫu nhiên, hoặc đủ bằng chứng thống kê nhưng tác động kinh tế nhỏ. Khi báo cáo cần cân nhắc **quy mô mẫu, độ lớn hiệu ứng, khoảng bất định, chi phí can thiệp và rủi ro triển khai**. Đừng đưa ra phát biểu có độ chắc chắn cao hơn phương pháp phân tích cho phép.

## 6. Chuyển phân tích thành bảng tính và dashboard có thể vận hành

### 6.1. Mô hình dữ liệu tối thiểu

Trong thực tế, có thể dùng bảng fact phiên theo **ngày × kênh**, bảng fact đơn hàng theo **đơn hàng** hoặc bảng đã tổng hợp theo ngày × kênh; liên kết qua bảng ngày (*date dimension*) và bảng kênh (*channel dimension*). Khi tổng hợp, chọn một grain rõ ràng và tránh nối trực tiếp hai bảng fact ở độ hạt khác nhau gây nhân bản dòng.

Với bảng tổng hợp minh họa gồm các cột **Period, Channel, Sessions, Orders, Revenue, AdCost**, Excel có thể tính chuyển đổi kỳ B bằng:

~~~excel
=SUMIFS(KPI[Orders],KPI[Period],"B") / SUMIFS(KPI[Sessions],KPI[Period],"B")
~~~

Nếu mẫu số có khả năng bằng 0, dùng kiểm tra lỗi hoặc hàm thích hợp (ví dụ IFERROR) và hiển thị **không xác định**, thay vì tự chuyển thành 0% mà không giải thích.

Với Power BI, nếu mô hình đã tránh nhân đôi fact và dùng các bảng đúng grain:

~~~dax
Sessions = SUM(FactSessions[SessionCount])
Orders = SUM(FactOrders[OrderCount])
Revenue = SUM(FactOrders[Revenue])
Conversion Rate = DIVIDE([Orders], [Sessions])
AOV = DIVIDE([Revenue], [Orders])
~~~

Các measure phải chịu cùng bộ lọc thời gian/kênh; cần kiểm tra quan hệ bảng và đường đi filter. Trong Tableau hoặc Looker, định nghĩa measure tương đương trong lớp dữ liệu/chỉ số dùng chung, dùng **SUM(Orders) / SUM(Sessions)** ở đúng mức tổng hợp. Không lấy **AVG** của các tỷ lệ chuyển đổi nhóm.

### 6.2. Cấu trúc báo cáo phục vụ quyết định

Thiết kế một trang tổng quan với KPI và xu hướng; một trang chẩn đoán với bảng kênh, tỷ trọng phiên, tỷ lệ chuyển đổi và đóng góp biến động; một trang chất lượng dữ liệu ghi thời điểm cập nhật, số dòng thiếu và thay đổi định nghĩa. Cần cho phép người đọc truy ngược từ con số tổng đến dữ liệu chi tiết.

Quy trình làm mới nên có **chủ sở hữu KPI**, lịch cập nhật, điều kiện khóa kỳ, đối soát tổng doanh thu/đơn với nguồn vận hành, ngưỡng cảnh báo bất thường và nhật ký thay đổi. Power BI, Tableau, Looker hay Excel chỉ là công cụ thể hiện; tính nhất quán của định nghĩa và dữ liệu mới quyết định khả năng tin cậy.

## 7. Trình bày kết luận và đề xuất bước tiếp theo

Một kết luận tốt tách riêng **số liệu đã xác minh**, **cách phân rã** và **giả thuyết cần kiểm chứng**. Với ví dụ trên, có thể viết:

> Trong kỳ B (28 ngày), doanh thu đơn hợp lệ tăng 4,17% và số phiên tăng 25%, nhưng tỷ lệ chuyển đổi chung giảm từ 3,0% xuống 2,5%. Phân rã theo Organic/Paid cho thấy, theo cách chọn trọng số kỳ A/B đã công bố, 0,2 điểm phần trăm mức giảm đi cùng thay đổi cơ cấu phiên và 0,3 điểm phần trăm đi cùng giảm tỷ lệ trong kênh. Sụt giảm trong nhóm Paid là điểm cần điều tra trước; dữ liệu hiện tại chưa đủ xác định nguyên nhân. Đề xuất kiểm tra chất lượng tracking, phễu Paid theo chiến dịch/thiết bị và những thay đổi về giá, tồn kho hoặc trang đích.

Câu “đề xuất kiểm tra” thể hiện sự thận trọng có cơ sở; không cần né tránh quyết định. Nếu bằng chứng đủ tin cậy để thử can thiệp, hãy chọn KPI theo dõi, mốc so sánh và quy tắc đánh giá trước khi triển khai.

### Bài tập tự luyện

Dựa trên bảng dữ liệu hai kỳ ở mục 4:

1. Tính tỷ lệ chuyển đổi Organic và Paid của từng kỳ, và giải thích vì sao trung bình cộng 4,0% và 1,5% **không** phải chuyển đổi chung kỳ B.
2. Giả sử Paid kỳ B vẫn đạt tỷ lệ 2,0% với 30.000 phiên và AOV không đổi. Số đơn và doanh thu **trong kịch bản tính toán** là bao nhiêu? Kịch bản này có chứng minh tăng chuyển đổi sẽ tạo đúng mức doanh thu đó không?
3. Chọn hai giả thuyết có thể giải thích việc Paid giảm chuyển đổi; chỉ ra dữ liệu cần bổ sung và một kết quả có thể bác bỏ mỗi giả thuyết.
4. Viết một tiêu đề dashboard mô tả đúng dữ kiện, không ngầm khẳng định quan hệ nhân quả.

**Tự đối chiếu:**

- Câu 1: Organic **4,0% ở cả hai kỳ**; Paid **2,0% ở A, 1,5% ở B**. Kỳ B có tỷ trọng phiên 40% Organic và 60% Paid nên chuyển đổi chung = 40% × 4,0% + 60% × 1,5% = **2,5%**; trung bình cộng không trọng số 2,75% là sai.
- Câu 2: 30.000 × 2,0% = **600 đơn**; doanh thu 600 × 500.000 = **300 triệu VND**, nhiều hơn quan sát **150 đơn và 75 triệu VND**. Đây là giả định giữ các yếu tố khác cố định, **không** phải bằng chứng tác động thực khi can thiệp.
- Câu 3: Chẳng hạn giả thuyết “traffic từ chiến dịch mới kém phù hợp” cần dữ liệu chiến dịch, phân khúc khách, phiên và đơn theo cùng định nghĩa; bị yếu đi nếu cả nhóm mới và nhóm cũ đều ổn định trong khi dữ liệu tracking thay đổi. Giả thuyết “lỗi checkout trên thiết bị di động” cần tỷ lệ rơi theo bước/thiết bị và log lỗi; bị yếu đi nếu phễu, log và tỷ trọng thiết bị không biến động.
- Câu 4: Ví dụ: **“Kỳ B: doanh thu tăng 4,17%, chuyển đổi giảm 0,5 điểm phần trăm; Paid là nhóm cần phân tích sâu.”**

### Checklist trước khi công bố phân tích BI

- [ ] KPI có định nghĩa, nguồn, bộ lọc, kỳ và chủ sở hữu rõ ràng.
- [ ] Tử số, mẫu số và grain phù hợp; các nhóm cộng lại khớp tổng.
- [ ] Đã kiểm tra thiếu dữ liệu, trùng dữ liệu, độ trễ và thay đổi tracking.
- [ ] Có cả số tuyệt đối, tỷ lệ, chênh lệch và mốc so sánh hợp lý.
- [ ] Đã xem xét cơ cấu nhóm, mùa vụ, quy mô mẫu và yếu tố nhiễu.
- [ ] Phát hiện, giả thuyết và kết luận nhân quả được phân biệt rõ.
- [ ] Hành động đề xuất có cách đo kết quả và kế hoạch kiểm chứng.

**Ghi nhớ:** Phân tích mô tả cho biết **điều gì đã xảy ra**; chẩn đoán giúp xác định **biến động nằm ở đâu và giả thuyết nào đáng kiểm tra**. Một báo cáo BI đáng tin cậy luôn chỉ rõ **giới hạn bằng chứng** trước khi chuyển số liệu thành quyết định.
