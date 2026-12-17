# Phân tích Pareto để ưu tiên nhóm vấn đề đóng góp lớn

> **Chương:** Vận hành và hiệu suất  
> **Ngữ cảnh dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bài toán: nên sửa lỗi xuất hiện nhiều hay lỗi gây chi phí lớn?

Một nền tảng kết nối người có nhu cầu thuê tài sản với đối tác cung cấp đang nhận nhiều khiếu nại: thanh toán thất bại, giao trễ, hủy vì không còn tài sản, hoàn tiền toàn bộ do tài sản lỗi, tranh chấp tiền cọc và nhiều sự cố khác.

Nhóm chăm sóc khách hàng đề nghị sửa **thanh toán thất bại** vì đây là nhóm xuất hiện nhiều nhất. Nhóm tài chính đề nghị xử lý **hoàn tiền toàn bộ do tài sản lỗi** vì số tiền khắc phục rất cao. Cả hai cách nhìn đều có giá trị, nhưng câu trả lời phụ thuộc mục tiêu:

- **Giảm khối lượng sự cố** để giảm công việc hỗ trợ và nâng trải nghiệm?
- **Giảm tổng chi phí xử lý** mà doanh nghiệp phải chịu?
- **Giảm rủi ro nghiêm trọng** về an toàn, quyền lợi khách hàng, đối tác hoặc tuân thủ?
- **Ưu tiên hành động có hiệu quả biên** cao sau tính chi phí triển khai?
- **Dự đoán và kiểm chứng** mức giảm thật sự, thay vì chỉ chọn danh mục có tổng chi phí lớn trong lịch sử?

Phân tích Pareto giúp **sắp xếp các nhóm vấn đề theo mức đóng góp**, tính tỷ trọng và tỷ trọng tích lũy, rồi xác định các nhóm nên điều tra trước. Tuy nhiên, **biểu đồ Pareto không phải bằng chứng nhân quả**, cũng không tự đưa ra quyết định về đầu tư hay trách nhiệm xử lý.

**Toàn bộ số liệu, tên danh mục, mốc thời gian, chi phí và phương án cải tiến sau đây là tình huống hư cấu phục vụ học tập; không phải dữ liệu thực của bất kỳ doanh nghiệp nào.**

## 2. Người học cần làm được gì?

Sau bài học, bạn có thể:

1. Xác định **đối tượng đo, cửa sổ thời gian, đơn vị và metric mục tiêu** trước khi lập Pareto.
2. Xây taxonomy nguyên nhân/vấn đề đủ **loại trừ nhau đối với nhãn chính**, có cơ chế lưu nhãn phụ riêng.
3. Tính Pareto theo **số sự cố** và theo **chi phí trực tiếp**, thấy được hai cách xếp hạng khác nhau.
4. Tính **tỷ trọng, phần trăm tích lũy** và **ngưỡng 80%** theo đúng mẫu số; hiểu 80/20 là gợi ý kiểm tra chứ không phải định luật.
5. Nhận ra **rủi ro trùng khóa, mất dữ liệu, một sự cố nhiều nhãn, chi phí tới muộn, chi phí bị nhân qua join**.
6. Đặt đúng **mẫu số cơ hội phát sinh** khi so tỷ lệ lỗi giữa các khâu.
7. Phân biệt **nhóm đóng góp lớn**, **nguyên nhân gốc**, **mức độ nghiêm trọng**, **khả năng kiểm soát** và **lợi ích can thiệp kỳ vọng**.
8. Tạo bảng phương án gồm giảm lỗi dự kiến, tiết kiệm gộp, chi phí can thiệp, lợi ích ròng và điều kiện hòa vốn.
9. Thiết kế **đối chứng, thời gian theo dõi, guardrails** để kiểm tra cải tiến thật sự.
10. Tái lập phép tính bằng **Python/pandas, base R và PostgreSQL**; dựng bảng dữ liệu sẵn sàng vẽ Pareto.
11. Viết memo ra quyết định, luyện bài tập, kiểm tra đáp án và sử dụng checklist trước khi publish.

## 3. Quy ước nguồn dữ liệu: cohort 12.000 yêu cầu, 1.000 sự cố

Bộ dữ liệu minh họa được chốt như sau:

| Thành phần | Định nghĩa |
| --- | --- |
| **Cohort** | **12.000 `booking_request_id` đủ điều kiện**, tạo trong **[01/10/2026 00:00+07, 01/11/2026 00:00+07)** |
| **Timezone** | `Asia/Ho_Chi_Minh`; cửa sổ thời gian dạng nửa mở `[start,end)` |
| **Follow-up** | Theo dõi sự cố liên quan tới mỗi yêu cầu trong **30×24 giờ kể từ lúc tạo yêu cầu** |
| **Độ trễ chi phí/ingestion** | Giả định mọi cost/incident adjustment cần tối đa **7×24 giờ** sau hết follow-up |
| **Snapshot đủ maturity** | **08/12/2026 00:00+07** hoặc muộn hơn nếu đã reconcile; ngày này thuộc quá khứ nhưng **dữ liệu vẫn là hư cấu** |
| **Đơn vị sự cố Pareto** | Một `booking_request_id` có **tối đa một sự cố chính** được phân loại trong bảng Pareto |
| **Số yêu cầu có sự cố chính** | **1.000 yêu cầu**, mỗi yêu cầu một primary incident |
| **Yêu cầu không có primary incident** | **11.000**, vẫn nằm trong mẫu số tỷ lệ lỗi tổng |
| **Nhóm vấn đề** | 10 category ổn định với mã riêng; nhãn phụ được ghi bảng khác |
| **Chi phí** | **Chi phí trực tiếp ròng của việc xử lý sự cố do nền tảng chịu**, VND, không trừ lặp và không nhân qua join |
| **Tổng chi phí trong bảng Pareto** | **116.500.000 VND** cho 1.000 primary incidents |
| **Ngoài phạm vi cost** | Giá trị thuê gộp thu hộ đối tác, fixed overhead, opportunity cost chưa kiểm chứng, toàn bộ platform P&L |
| **Số liệu giả định** | Mỗi category có chi phí bình quân nguyên VND được chọn để phép tính có thể tự đối chiếu |

Mốc **08/12** được lựa chọn vì yêu cầu cuối cùng ngày **31/10** có thể có sự cố trong 30 ngày tiếp theo và cần thêm 7 ngày hoàn chỉnh chi phí. **Không kết luận dữ liệu thật đã mature chỉ vì qua ngày này**; phải kiểm nguồn thực.

Đặt biến:

\[
N=12.000\text{ eligible booking requests},\qquad
I=1.000\text{ primary incidents}.
\]

\[
\boxed{\mathrm{OverallIssueRate}=\frac{1.000}{12.000}
\approx 8,33\%.}
\]

Tỷ lệ tổng **8,33%** dùng mẫu số **booking requests**, không phải “số ticket chia số người dùng”. Một account có thể nhiều yêu cầu, một yêu cầu có thể nhiều ticket, nên cần ghi **grain**.

## 4. Pareto là gì? 80/20 là câu hỏi kiểm tra, không phải công thức

Phân tích Pareto là cách:

1. Chọn một **metric đóng góp** \(x_j\) cho mỗi nhóm vấn đề \(j\).
2. Sắp xếp nhóm theo \(x_j\) **giảm dần**.
3. Tính tỷ trọng \(p_j=x_j/\sum_kx_k\).
4. Tính tỷ trọng tích lũy \(P_j=\sum_{k\le j}p_k\).
5. Tìm số nhóm ít nhất cần để vượt **một ngưỡng cụ thể** như 80% hoặc 90%.
6. Dùng danh sách ấy để **đặt giả thuyết ưu tiên**, tiếp tục phân tích tác động và khả năng can thiệp.

Nguyên lý “80/20” chỉ mô tả một mẫu hình **tập trung thường gặp trong một số hệ thống**, không bảo đảm:

- 20% nhóm **luôn** giải thích 80% sự cố;
- 20% **khách hàng** luôn giải thích 80% chi phí;
- 80% chi phí trong lịch sử **có thể tránh được**;
- nhóm đứng đầu sẽ mang lại **ROI tốt nhất** nếu được xử lý;
- ngưỡng 80% là một **mức ý nghĩa thống kê**.

**Không ép dữ liệu phải thành 80/20**. Nếu 5/10 nhóm mới bao phủ 80% chi phí, kết luận đúng là **50% nhóm tạo trên 80% chi phí trong ca này**, chứ không được viết “hai nhóm đã giải thích 80%” cho đẹp báo cáo.

## 5. Chọn metric trước khi sắp hạng

Có ít nhất ba Pareto hợp lệ nhưng trả lời ba câu hỏi khác nhau:

| Mục tiêu | Trục cột \(x_j\) | Người ra quyết định |
| --- | --- | --- |
| **Giảm tần suất vấn đề** | Số primary incidents (lần/yêu cầu) | Operations, Customer Support |
| **Giảm chi phí trực tiếp** | Tổng chi phí xử lý sự cố (VND) | Finance, Operations |
| **Giảm thời gian gián đoạn** | Tổng giờ chậm hoặc giờ người xử lý (giờ) | Fulfillment, Service Quality |
| **Giảm tổn hại nghiêm trọng** | Số vụ mức độ nghiêm trọng/vi phạm và thang đánh giá rủi ro có căn cứ | Trust/Safety/Compliance |
| **Tối ưu nỗ lực cải tiến** | Expected incremental **avoidable net benefit** theo phương án | Product/Operations/Finance |

Bài này lập **hai Pareto độc lập** theo *count* và *direct cost*. Không gộp count, VND và severity points thành một phép cộng nếu chưa định nghĩa trọng số, mục tiêu, thẩm quyền và ý nghĩa thống kê.

Một nhóm có số lần ít vẫn có thể là **ưu tiên tuyệt đối** nếu liên quan đến an toàn hoặc quyền lợi pháp lý, bất kể nó có lọt ngưỡng 80% hay không.

## 6. Taxonomy 10 nhóm: mỗi yêu cầu chỉ một “primary issue”

Một nhóm vận hành cần **mã lỗi chuẩn**, không chỉ tên tiếng Việt nhập tay tùy người:

| Mã | Tên nhóm | Khi nào gắn nhãn primary |
| --- | --- | --- |
| `PAYMENT_FAILURE` | Thanh toán thất bại | Payment không hoàn tất đúng quy trình; đây là vấn đề chính được xác minh |
| `LATE_DELIVERY` | Giao tài sản trễ | Vượt thời hạn/SLA giao nhận đã quy định |
| `NO_STOCK_CANCEL` | Hủy vì tài sản không sẵn | Không thể cung cấp tài sản đã được yêu cầu đúng thời điểm |
| `DEFECT_FULL_RETURN` | Hoàn tiền toàn bộ do tài sản lỗi | Tài sản có lỗi khiến dịch vụ bị đảo và phải xử lý hoàn |
| `PRICE_FEE_MISMATCH` | Sai giá hoặc phí thuê | Giá/phí hiển thị và giá/phí thanh toán không khớp |
| `WRONG_DELIVERY_ADDRESS` | Sai địa chỉ giao | Địa điểm giao sai so với địa chỉ đã xác nhận |
| `DEPOSIT_DISPUTE` | Tranh chấp tiền cọc | Không thống nhất lý do/mức xử lý tiền cọc |
| `REFUND_DELAY` | Hoàn tiền trễ | Refund thuộc nghĩa vụ đã xác nhận nhưng vượt SLA |
| `MISSING_ACCESSORY` | Thiếu phụ kiện | Phụ kiện bắt buộc không đi cùng tài sản |
| `APP_POSTBOOK_ERROR` | Lỗi ứng dụng sau đặt | Lỗi chức năng app sau bước tạo yêu cầu |

**Quy tắc primary có thể audit:** nếu một yêu cầu vừa giao trễ vừa phát sinh refund delay, hệ thống lưu **cả hai tags**, nhưng chọn **một primary issue theo quy tắc trách nhiệm/root-cause đã phê duyệt trước**. Đừng đếm thành hai “primary cases” trong bảng mà vẫn lấy 12.000 requests làm mẫu số.

**Giới hạn của cách gán một nhãn chính:** nó đơn giản hóa quy trình phức tạp. Cần phân tích *secondary issues* riêng để không bỏ qua chuỗi nguyên nhân giao trễ → hủy → refund delay; không cộng số primary và secondary vào cùng một Pareto nếu chưa đổi grain và mẫu số.

## 7. Bảng dữ liệu gốc: 10 nhóm, 1.000 sự cố, 116,5 triệu VND

Đây là toàn bộ dữ kiện đầu vào cần để tái lập. Các chi phí/incident là **mức trung bình cố định được thiết kế cho bài học**, không phải bảng giá thực:

| Nhóm vấn đề | Primary incidents | Chi phí trực tiếp bình quân/sự cố (VND) | **Tổng chi phí (triệu VND)** |
| --- | ---: | ---: | ---: |
| **Thanh toán thất bại** | **260** | **30.000** | **7,80** |
| **Giao tài sản trễ** | **220** | **50.000** | **11,00** |
| **Hủy vì tài sản không sẵn** | **160** | **180.000** | **28,80** |
| **Hoàn toàn bộ do tài sản lỗi** | **100** | **400.000** | **40,00** |
| **Sai giá/phí thuê** | **90** | **70.000** | **6,30** |
| **Sai địa chỉ giao** | **70** | **80.000** | **5,60** |
| **Tranh chấp tiền cọc** | **45** | **240.000** | **10,80** |
| **Hoàn tiền trễ** | **30** | **100.000** | **3,00** |
| **Thiếu phụ kiện** | **15** | **200.000** | **3,00** |
| **Lỗi ứng dụng sau đặt** | **10** | **20.000** | **0,20** |
| **Tổng** | **1.000** | **Không áp dụng** | **116,50** |

Công thức:

\[
\mathrm{DirectIssueCost}_j
=N_j\times \overline{C}_j.
\]

Ví dụ:

\[
\mathrm{Cost}_{\mathrm{defect}}=100(400.000)
=\boxed{40.000.000\ \mathrm{VND}}.
\]

\[
\mathrm{Cost}_{\mathrm{noStock}}=160(180.000)
=\boxed{28.800.000\ \mathrm{VND}}.
\]

**Đừng nhầm 400.000 cost/defective return với toàn bộ tiền thuê được hoàn cho khách.** Trong mô hình agent, tiền thuê có thể là khoản thu hộ đối tác, không tự là chi phí nền tảng. Khoản **400.000 ở đây là chi phí khắc phục trực tiếp ròng do nền tảng chịu** sau khi đã đối trừ khoản hoàn trả/thu hồi từ đối tác thích hợp, gồm ví dụ logistics, hỗ trợ và phần bồi hoàn thực sự thuộc trách nhiệm nền tảng. Không bao gồm một lần nữa tiền thuê thu hộ hoặc mất contribution chưa được lượng hóa.

Số liệu đang là **tổng hợp giả định hoàn chỉnh**. Với hệ thống thật, tổng theo cost items phải được tính từ **actual ledger** từng case, không nhân trung bình được làm tròn rồi coi là số kế toán cuối.

## 8. Pareto theo số lượng: nhóm nào tạo nhiều sự cố nhất?

Sắp xếp **giảm dần theo số primary incidents**:

| Thứ hạng | Nhóm | Sự cố | Tỷ trọng count | Lũy kế count | Lũy kế % |
| ---: | --- | ---: | ---: | ---: | ---: |
| **1** | Thanh toán thất bại | **260** | **26,00%** | **260** | **26,00%** |
| **2** | Giao tài sản trễ | **220** | **22,00%** | **480** | **48,00%** |
| **3** | Hủy vì tài sản không sẵn | **160** | **16,00%** | **640** | **64,00%** |
| **4** | Hoàn toàn bộ do tài sản lỗi | **100** | **10,00%** | **740** | **74,00%** |
| **5** | Sai giá/phí thuê | **90** | **9,00%** | **830** | **83,00%** |
| **6** | Sai địa chỉ giao | **70** | **7,00%** | **900** | **90,00%** |
| **7** | Tranh chấp tiền cọc | **45** | **4,50%** | **945** | **94,50%** |
| **8** | Hoàn tiền trễ | **30** | **3,00%** | **975** | **97,50%** |
| **9** | Thiếu phụ kiện | **15** | **1,50%** | **990** | **99,00%** |
| **10** | Lỗi ứng dụng sau đặt | **10** | **1,00%** | **1.000** | **100,00%** |

\[
\mathrm{CountShare}_j
=\frac{N_j}{1.000}\times100\%.
\]

Ngưỡng **80% số primary incidents** được **vượt lần đầu ở nhóm thứ 5**:

\[
\boxed{\frac{830}{1.000}=83,00\%}.
\]

Bốn nhóm đầu mới đạt **74,00%**. Vậy cần **5/10 nhóm**, không phải “top 20% nhóm”, để bao phủ ít nhất 80% sự cố.

### Trả lời bài toán giảm ticket

Nếu mục tiêu là giảm **volume primary incidents**, nên điều tra nhóm thanh toán, giao trễ, hủy vì thiếu tài sản, return do lỗi, sai giá/phí trước. Tuy nhiên, **không kết luận mọi sự cố có cùng mức độ nghiêm trọng** hoặc mọi nhóm có cùng khả năng ngăn ngừa.

## 9. Pareto theo tổng chi phí: thứ hạng thay đổi ra sao?

Sắp xếp **giảm dần theo tổng chi phí trực tiếp** thay vì count:

| Thứ hạng | Nhóm | Sự cố | Tổng chi phí (triệu VND) | Tỷ trọng cost | Lũy kế (triệu) | Lũy kế % |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| **1** | Hoàn toàn bộ do tài sản lỗi | 100 | **40,00** | **34,33%** | **40,00** | **34,33%** |
| **2** | Hủy vì tài sản không sẵn | 160 | **28,80** | **24,72%** | **68,80** | **59,06%** |
| **3** | Giao tài sản trễ | 220 | **11,00** | **9,44%** | **79,80** | **68,50%** |
| **4** | Tranh chấp tiền cọc | 45 | **10,80** | **9,27%** | **90,60** | **77,77%** |
| **5** | Thanh toán thất bại | 260 | **7,80** | **6,70%** | **98,40** | **84,46%** |
| **6** | Sai giá/phí thuê | 90 | **6,30** | **5,41%** | **104,70** | **89,87%** |
| **7** | Sai địa chỉ giao | 70 | **5,60** | **4,81%** | **110,30** | **94,68%** |
| **8** | Thiếu phụ kiện | 15 | **3,00** | **2,58%** | **113,30** | **97,25%** |
| **9** | Hoàn tiền trễ | 30 | **3,00** | **2,58%** | **116,30** | **99,83%** |
| **10** | Lỗi ứng dụng sau đặt | 10 | **0,20** | **0,17%** | **116,50** | **100,00%** |

\[
\mathrm{CostShare}_j=\frac{C_j}{116.500.000}\times100\%.
\]

Nhóm **hoàn toàn bộ do lỗi tài sản** chỉ chiếm **10% số sự cố** nhưng tạo **40/116,5≈34,33% chi phí**. Ngược lại, **thanh toán thất bại** đứng thứ nhất theo count (26%) nhưng chỉ đứng **thứ 5 theo cost** (7,8 triệu).

Ngưỡng 80% chi phí chỉ được **vượt sau nhóm thứ 5**:

\[
\frac{90,60}{116,50}\approx77,77\%<80\%,
\]

\[
\boxed{\frac{98,40}{116,50}\approx84,46\%}.
\]

Nếu đội có đủ nguồn lực nghiên cứu **hai nhóm chi phí lớn nhất**, chúng đã giải thích:

\[
\boxed{\frac{40,0+28,8}{116,5}
=\frac{68,8}{116,5}\approx59,06\%}
\]

trên tổng cost, dù hai nhóm chỉ gồm **260/1.000=26%** incidents. **Đây là lợi ích của phân tích concentration**, không phải kết luận “ngăn được toàn bộ 68,8 triệu”.

### Hai nhóm có cost bằng nhau

**Thiếu phụ kiện** và **hoàn tiền trễ** cùng **3 triệu VND**, nên thứ tự 8–9 là **tie**. Để xuất bảng tái lập, có thể dùng **mã category tăng dần** làm khóa phụ. Nếu ngưỡng nằm đúng ở một nhóm có tie, hãy công bố tie và cân nhắc bao gồm tất cả nhóm đồng hạng, không giả rằng một nhóm có chi phí cao hơn.

## 10. So Pareto count và Pareto cost: một câu hỏi, hai danh sách

| Nhóm | Hạng theo count | Hạng theo cost | Tín hiệu |
| --- | ---: | ---: | --- |
| **Thanh toán thất bại** | **1** | **5** | Nhiều sự cố, mỗi case rẻ hơn |
| **Giao tài sản trễ** | **2** | **3** | Khối lượng lớn, cost đáng kể |
| **Hủy vì không còn tài sản** | **3** | **2** | Cả volume và cost đều cao |
| **Hoàn toàn bộ do tài sản lỗi** | **4** | **1** | Ít hơn nhưng cost/case rất cao |
| **Sai giá/phí thuê** | **5** | **6** | Quan trọng trong volume Pareto |
| **Sai địa chỉ giao** | **6** | **7** | Trung bình ở cả hai |
| **Tranh chấp tiền cọc** | **7** | **4** | Đáng xem vì cost/case và quyền lợi khách |
| **Hoàn tiền trễ** | **8** | **9** | Có thể liên quan SLA/tuân thủ dù volume nhỏ |
| **Thiếu phụ kiện** | **9** | **8** | Cost/case cao hơn tần suất gợi ý |
| **Lỗi ứng dụng sau đặt** | **10** | **10** | Nhóm nhỏ nhất của hai bảng trong ca |

Giả sử chọn **hai nhóm số lượng lớn nhất**: thanh toán + giao trễ.

\[
\mathrm{IncidentShare}=\frac{260+220}{1.000}
=\boxed{48,00\%}.
\]

\[
\mathrm{CostShare}
=\frac{7,8+11,0}{116,5}
\approx\boxed{16,14\%}.
\]

Vậy chỉ xử lý hai nhóm có số lần nhiều nhất **không đồng nghĩa** đang tập trung vào hai nhóm tạo chi phí cao nhất.

Ngược lại, hai nhóm **chi phí lớn nhất** là lỗi tài sản và thiếu tài sản, chiếm **26,00% số sự cố** nhưng **59,06% tổng cost**.

## 11. Nhóm đứng đầu có thể là **triệu chứng**, chưa phải nguyên nhân gốc

Ví dụ “hoàn toàn bộ do tài sản lỗi” là một **outcome nghiệp vụ** có thể phát sinh do:

- Thông tin tình trạng tài sản không chính xác.
- Thiếu kiểm định trước bàn giao.
- Hư hại trong quá trình vận chuyển.
- Hướng dẫn dùng sai hoặc thiếu phụ kiện.
- Partner lặp lại vi phạm chất lượng.
- Sự cố của một model tài sản hoặc một cụm kho.

Muốn ưu tiên **hành động**, cần drill-down theo partner, asset type, thị trường, ca giao, nguyên nhân đã được kiểm định và chuỗi sự kiện. Đừng đặt tên root cause là “không kiểm tra chất lượng” chỉ vì Pareto có nhiều returns; đó vẫn là **giả thuyết**.

Tương tự, “thanh toán thất bại” có thể do issuer decline, lỗi kết nối cổng thanh toán, dữ liệu thẻ, mất mạng, fraud controls hoặc thay đổi UX. Can thiệp cho từng cơ chế có **chi phí, quyền kiểm soát và rủi ro** khác nhau.

## 12. Công thức và cách đọc ngưỡng 80% đúng

Với các nhóm đã sort theo chỉ số \(x\ge0\):

\[
T=\sum_{j=1}^{K}x_j,\quad
s_j=\frac{x_j}{T},\quad
S_k=\frac{\sum_{j=1}^kx_j}{T}.
\]

\[
\boxed{k_{80}=\min\{k:S_k\ge0,80\}}
\]

nếu \(T>0\). Áp cho số liệu:

- **Theo count:** \(k_{80}=5\), đạt **83,00%**.
- **Theo cost:** \(k_{80}=5\), đạt **84,46%**.
- Nếu đặt ngưỡng **90% count**, cần **6 nhóm**, đạt **90,00%**.
- Nếu đặt ngưỡng **90% cost**, phải tới **7 nhóm**, đạt **94,68%**, vì 6 nhóm mới **89,87%**.

Nếu \(\sum_jx_j=0\), tỷ trọng không xác định; kết quả đúng là **N/A / không có phát sinh**, không chia cho 0. Nếu có **chi phí âm do credit/thu hồi**, cần quy định chuyển từ net signed cost sang **nonnegative avoidable gross cost** hoặc mô hình khác phù hợp; không mặc định Pareto cộng dồn chi phí âm sẽ có đường lũy tích đơn điệu.

**Điểm kết luận:** ngưỡng 80% là **quy tắc phân bổ sự chú ý do người dùng lựa chọn**, không phải một phép kiểm định thống kê hay bảo đảm lợi ích can thiệp.
## 13. Đừng nhầm tỷ trọng trong sự cố với **tỷ lệ lỗi trên cơ hội**

Pareto theo count đo:

\[
\frac{\text{payment incidents}}{\text{all primary incidents}}
=\frac{260}{1.000}=\boxed{26\%}.
\]

Đây **không phải** “26% các lần thanh toán thất bại”. Mẫu số ở trên là **tất cả sự cố thuộc 10 nhóm**. Muốn đo tỷ lệ lỗi thanh toán, mẫu số phải là **cơ hội thanh toán đủ điều kiện**, không phải tổng incidents.

Một bộ exposure counts độc lập **cũng là giả định của cùng ca**, được dùng để minh họa:

| Metric nghiệp vụ | Số sự cố primary | Cơ hội phát sinh đủ điều kiện | **Tỷ lệ lỗi riêng** |
| --- | ---: | ---: | ---: |
| Payment failure rate | 260 | **10.000 yêu cầu có payment attempt hợp lệ** | **2,60%** |
| Late-delivery rate | 220 | **8.000 lượt giao theo SLA** | **2,75%** |
| No-stock cancellation rate | 160 | **9.000 yêu cầu kiểm xác nhận tồn kho** | **1,78%** |
| Defect full-return rate | 100 | **7.500 đơn có giao tài sản** | **1,33%** |
| Deposit dispute rate | 45 | **4.500 booking có tiền cọc** | **1,00%** |
| Delayed-refund rate | 30 | **600 nghĩa vụ hoàn tiền đã đến hạn** | **5,00%** |

**Các mẫu số exposure không cộng lại thành 12.000**, vì cùng một booking request có thể đi qua nhiều công đoạn (payment, inventory, delivery, deposit, refund). Chúng mô tả **cơ hội phát sinh của từng loại sự cố**, không phải 10 phần của một tổng thể.

Ví dụ `REFUND_DELAY` chỉ có **30 primary incidents**, tức **3% trong tổng 1.000 sự cố**, nhưng nếu có **600 nghĩa vụ refund đã đến hạn**, tỷ lệ chậm trong quy trình này là **5%**. Không thể xếp nó “ít rủi ro” chỉ vì Pareto count hạng 8.

### Cẩn trọng với định nghĩa tử số/mẫu số

Các exposure counts trong bảng cần được lấy theo một cách nhất quán và phù hợp với sự kiện:

- Payment failure: dùng **unique eligible booking/payment attempts** theo policy, không gộp mọi retry thành nhiều đối tượng trừ khi metric thực sự đo attempts.
- Late delivery: so với **lượt giao được cam kết SLA**, không chia cho tất cả 12.000 booking requests.
- Full return: chỉ trên đơn **đã giao và đủ return follow-up**, không trên mọi booking request.
- Refund delay: chỉ trên nghĩa vụ **đã đến hạn theo SLA**, tránh coi refund chưa đến hạn là “không chậm”.
- Tranh chấp cọc: chỉ trên các booking **có yêu cầu cọc**.

Pareto count vẫn có ích để phân bổ nhân lực xử lý, còn **tỷ lệ lỗi theo exposure** giúp đánh giá chất lượng quy trình và so vùng/đối tác có quy mô khác nhau.

## 14. Chi phí phải đúng phạm vi: không trộn tiền thu hộ, khoản bồi hoàn và công xử lý

Trong ca này, tổng **116,5 triệu VND** đại diện **direct incident-handling cost ròng mà nền tảng chịu**, ví dụ:

- Chi phí hỗ trợ biến đổi theo case đã xử lý.
- Phí giao lại, điều phối thay thế hoặc thu hồi tài sản do sự cố.
- Chi phí kiểm định, sửa lỗi hoặc bồi hoàn thuộc trách nhiệm nền tảng.
- Phí giao dịch/refund phát sinh thêm vì incident.
- Khoản nền tảng ứng/đền thật sự sau khi đối trừ phần thu hồi từ đối tác.
- Phí thuê ngoài cho điều tra, xác minh và xử lý dispute phát sinh theo case.

**Loại khỏi cost trong bảng này** trừ khi có contract và phương pháp ghi nhận rõ:

- **Giá trị thuê gộp (GBV)** khách trả để đối tác phục vụ.
- Tiền cọc giữ hộ mà nền tảng phải hoàn trả theo nghĩa vụ.
- Phần partner payout là tiền thu hộ.
- Fixed salary/overhead đã nằm trong một khoản phân bổ riêng.
- Mất doanh thu dự phóng do khách có thể rời bỏ, nếu chưa có phương pháp ước lượng hợp lý.
- Chi phí marketing toàn bộ không phát sinh riêng do case.
- Khoản hoàn tiền từ nhà cung cấp đã net lại và vô tình trừ lần thứ hai.

Một case full return có thể có **refund 1.000.000 VND tiền thuê**, nhưng nếu tiền thuê là pass-through và đã hoàn cho khách từ khoản phải trả đối tác, không tự ghi **1 triệu cost** của nền tảng rồi cộng thêm **400.000 cost xử lý**. Ngược lại, nếu nền tảng phải **chịu thực sự** một phần refund/bồi thường, ghi đúng phần phải chịu theo ledger.

### Khác nhau giữa gross cost và net cost

Giả sử case có:

- Chi phí trực tiếp trả ngoài **500.000 VND**.
- Đối tác reimburse **100.000 VND**, đã được ghi giảm chi phí.
- Chi phí ròng của nền tảng **400.000 VND**.

Công thức:

\[
\boxed{C_{\mathrm{net}}=500.000-100.000=400.000}.
\]

Nếu ledger đã có `cost_vnd = 400.000` **net**, không tiếp tục trừ reimbursement 100.000. Trong dữ liệu thật cần thống nhất **signed ledger, chargeback, reversal, cost responsibility** trước khi so.

**Không suy từ việc một nhóm cost cao rằng xử lý nó sẽ tiết kiệm đúng tổng cost**. Có những khoản bắt buộc chi dù có cải thiện quy trình; khả năng tránh được là câu hỏi khác.

## 15. Một primary issue/request: cần cả quy tắc nhãn phụ và logic dedup

Dữ liệu thực dễ có nhiều hàng cho cùng một request:

| Raw event | `booking_request_id` | Incident ID | Có là primary? |
| --- | --- | --- | --- |
| Attempt thẻ lần 1 bị decline | B001 | E101 | Có thể là tín hiệu payment |
| Retry thẻ lần 2 thành công | B001 | E102 | Không tự trở thành 2 primary incidents |
| Đối tác hết tồn kho và phải hủy | B001 | E103 | Có thể là **primary** theo policy root cause |
| Ticket khách phản ánh đã chờ lâu | B001 | T001 | Nhãn phụ hoặc ticket riêng |
| CS mở case mới vì cùng vấn đề | B001 | T002 | Tránh đếm thành một sự cố chính khác |

**Trong ca 12.000 requests**, `primary_issue_category` là outcome cuối cùng đã canonicalize: một giá trị hoặc NULL cho từng request. `NULL` ở đây chỉ được hiểu “không có primary issue” nếu hệ thống đã quan sát đủ window và xử lý các pending cases. Nếu còn missing tracking, NULL có thể chỉ **chưa biết**.

Kiểm bất biến:

\[
\mathrm{COUNT(primary\ incident\ rows)}=1.000,
\]

\[
\mathrm{COUNT(DISTINCT\ request\_id\ among\ primary)}=1.000,
\]

\[
12.000=11.000\ \mathrm{withoutPrimary}+1.000\ \mathrm{withPrimary}.
\]

Nếu một request bị lặp hai hàng primary, **phải dừng Pareto** và điều tra quy tắc ưu tiên nhãn. Không chỉ `COUNT(DISTINCT request_id)` rồi vẫn `SUM(cost)` của hai hàng.

### Tách số lượt tương tác và số sự cố

Một incident có thể tạo **4 ticket** hoặc **6 cuộc gọi**. Nếu KPI mục tiêu là workload contact center, có thể lập Pareto theo **tickets/handling minutes** ở grain ticket. Nhưng phải đặt tên đúng **“ticket Pareto”**, không báo đó là “số booking requests bị lỗi”.

## 16. Thời gian và dữ liệu trưởng thành: đếm cùng tuổi cohort

Kỳ dữ liệu được định nghĩa theo `booking_created_at` tháng 10/2026, nhưng một incident có thể xảy ra sau booking:

1. Request được tạo **30/10**.
2. Tài sản được giao **01/11**.
3. Lỗi tài sản được ghi nhận **15/11**.
4. Quy trình hoàn/thu hồi kết thúc **24/11**.
5. Phí logistics hoặc support được post **29/11**.
6. Warehouse nhận invoice cuối **02/12**.

Nếu đếm theo **ngày sự cố**, case trên thuộc tháng 11; nếu phân tích **cohort requests tháng 10**, case vẫn thuộc cohort tháng 10. Cả hai cách có thể đúng **nếu có nhãn rõ**; không được đổi cách chọn mẫu âm thầm.

Quy ước bài học: incident phải được phát hiện **trong 30×24 giờ từ booking_created_at**, ledger cost cần mature thêm **7×24 giờ**. Snapshot không sớm hơn **08/12/2026 00:00+07**, dưới giả định mọi source đã ghi đủ.

**Một snapshot đúng ngày chưa chắc đủ dữ liệu.** Cần kiểm:

- `detected_at`, `resolved_at`, `cost_posted_at`, `ingested_at`.
- Số case `PENDING`, `COST_PENDING`, `REOPENED`.
- Tỷ lệ cost actual vs estimated theo nhóm/đối tác.
- Các file hóa đơn logistics/refund/bồi thường đến muộn.
- Phần incident ngoài 30-day window được theo dõi ở báo cáo dài hạn khác.

So một cohort còn non-mature với cohort đã đủ refund/cost là nguồn sai lệch lớn: nhóm full-return có **cost late** dễ trông “rẻ” giả ở kỳ mới.

## 17. Nếu taxonomy đổi giữa hai kỳ, Pareto có thể đổi mà thực tế không đổi

Giả sử tháng trước nhóm `DELIVERY_PROBLEM` chứa cả giao trễ và sai địa chỉ; tháng này tách:

- `LATE_DELIVERY`,
- `WRONG_DELIVERY_ADDRESS`.

Số lần của hai nhóm mới có thể **tổng vẫn như cũ**, nhưng thứ hạng riêng thay đổi do **định nghĩa**, không do hiệu suất thực. Một báo cáo xu hướng phải lưu:

`taxonomy_version, category_code, effective_date, mapping_to_prior_version, primary_rule_version`.

Có ba cách so:

1. **Recast lịch sử** sang taxonomy mới nếu event đủ chi tiết.
2. Gộp nhóm tháng mới theo taxonomy cũ để so apples-to-apples.
3. Giữ hai phiên bản riêng và **đánh dấu không so trực tiếp**.

**Không tự mapping một category mơ hồ vào nhóm có Pareto đứng đầu**. Nếu không đủ thông tin, để `UNKNOWN` và báo mức độ ảnh hưởng lên ranking.

## 18. Thiết kế biểu đồ Pareto dễ đọc và khó bị hiểu sai

Một biểu đồ Pareto theo cost nên có:

- **Trục X:** 10 nhóm đã sort giảm dần theo **tổng cost**; dùng mã ngắn và bảng tên đầy đủ bên dưới.
- **Cột:** cost theo **triệu VND**, cùng một trục Y bên trái.
- **Đường tích lũy:** 100×\(\sum C_j/\sum C\), dùng trục Y phải **0–100%**.
- **Đường tham chiếu 80%** và chấm đánh dấu nơi tích lũy vượt ngưỡng lần đầu.
- **Nhãn:** chi phí và %/cumulative ở những vị trí cần thiết, không nhồi mọi số lên cột.
- **Phụ đề:** cohort 12.000 booking requests tháng 10/2026, primary incident 1.000, snapshot 08/12/2026, metric direct incident-handling cost.
- **Footnote:** cost đã net đúng trách nhiệm, không là giá trị giao dịch thuê; loại `PENDING` cần nêu riêng.

Một biểu đồ theo **count** dùng cột count, **không** lấy đường cost cumulative đè lên cột count mà không nói hai đại lượng khác nhau. Nếu muốn so hai góc nhìn, đặt **hai biểu đồ riêng** với cùng 10 nhóm nhưng **thứ tự riêng** của từng metric, hoặc bảng side-by-side thứ hạng.

### Vì sao đường 80% nên là tham chiếu, không là mục tiêu cố định?

Nếu top 2 cost chỉ đạt 59%, không vẽ đường cumulative nhảy thẳng lên 80% để minh họa 80/20. Người đọc phải thấy **59,06% ở top 2** và **84,46% ở top 5**. Đây là insight từ dữ liệu, không phải lỗi của Pareto.

## 19. Đọc kết quả đúng bằng ba câu hỏi

Khi thấy bảng cost Pareto:

1. **“Phần nào của tổng?”** Hai nhóm defect return + no-stock cancel chiếm **68,8/116,5≈59,06% chi phí trực tiếp** trong cohort.
2. **“Vì sao phần này lớn?”** Cost cao vì **nhiều cases**, **cost/case cao**, hoặc cả hai? Defect return chỉ có 100 cases nhưng cost/case **400.000**, còn no-stock có 160 cases, cost/case **180.000**.
3. **“Can thiệp nào tránh được bao nhiêu?”** Chưa trả lời được nếu chỉ có bảng Pareto. Cần root-cause, mức giảm có thể đạt, cost triển khai, ảnh hưởng đến những nhóm khác và thiết kế kiểm chứng.

**Ba câu hỏi này không được gộp thành một kết luận “sửa nhóm top 1 sẽ tiết kiệm 40 triệu”.** Muốn khẳng định tiết kiệm, phải chứng minh một phần nhất định của 40 triệu **tránh được do thay đổi quy trình**, không chỉ quan sát chi phí lịch sử.

## 20. Chọn ưu tiên theo nhiều mục tiêu mà không tạo “điểm tổng hợp” võ đoán

Bảng thảo luận trước khi đề xuất đầu tư:

| Nhóm vấn đề | Count | Total direct cost | Severity/obligation | Khả năng chủ động xử lý |
| --- | ---: | ---: | --- | --- |
| **Defect full return** | 100 | **40m** | Trải nghiệm thuê, an toàn tài sản có thể liên quan | Quality check, partner qualification, packaging |
| **No-stock cancel** | 160 | **28,8m** | Mất khả năng cung cấp dịch vụ | Đồng bộ inventory, xác nhận slot |
| **Late delivery** | 220 | **11m** | SLA và trải nghiệm người thuê | Route planning, carrier SLA |
| **Deposit dispute** | 45 | **10,8m** | Quyền lợi tài chính khách/đối tác, dispute | Deposit ledger, minh bạch điều kiện |
| **Payment failure** | 260 | **7,8m** | Conversion, payment UX và gian lận | Retry UX, routing/PSP, issuer diagnostics |

Bảng không gán điểm severity 1–5 như thể mọi điểm có thể đem cộng VND. **Severity** phải dựa vào chính sách risk được phê duyệt, khả năng xảy ra tổn hại và hậu quả pháp lý/khách hàng. Những trường hợp liên quan an toàn, tài sản hoặc quyền lợi phải đi **luồng xử lý ưu tiên riêng**, không phụ thuộc ROI.

Nếu doanh nghiệp cần một priority score, hãy trình bày **trọng số và cách chuẩn hóa** công khai, thử sensitivity khi thay trọng số, và giữ **hard constraints** về an toàn/tuân thủ thay vì để tổng điểm “bù trừ” tổn hại không được phép.

## 21. Pareto thường dùng để **chọn nơi điều tra**, không chốt root cause

Quy trình đề xuất từ bảng cost Pareto:

1. Chọn **hai nhóm chi phí lớn** để phân tích sâu trước: `DEFECT_FULL_RETURN` và `NO_STOCK_CANCEL`.
2. Chia từng nhóm theo **partner, asset type, market, fulfillment phase** và giá trị đơn.
3. Dùng **event timelines**, 5 Whys, fishbone hoặc fault-tree để tạo giả thuyết root cause.
4. Kiểm tra cùng một partner có volume lớn hay **rate lỗi cao thật** sau chia exposure.
5. Xem liệu thay chính sách một nhóm có đẩy incident sang nhóm khác không; ví dụ cancel được mã hóa lại thành late delivery.
6. Ước lượng **phần cost thực tế có thể tránh** và chi phí can thiệp.
7. Đề xuất thử nghiệm/rollout có đối chứng và guardrails.
8. Chỉ mở rộng khi có bằng chứng về **total incremental net benefit**.

**Tránh root-cause narrative ngược kết quả:** thấy lỗi tài sản cost cao rồi kết luận nhân viên kiểm định lười mà chưa xem nguồn, đối tác, logistic damage hoặc volume mix.

## 22. Đừng bỏ qua nhóm thấp trong Pareto nếu rủi ro là nghiêm trọng

Một tình huống khác có thể phát sinh dù không xuất hiện ở 10 nhóm của bảng giả định:

- Hành vi không an toàn đe dọa người thuê hoặc đối tác.
- Gian lận/giữ cọc sai điều kiện hoặc truy cập dữ liệu nhạy cảm.
- Thanh toán hoặc hoàn tiền bị chặn có hệ thống.
- Vi phạm nghĩa vụ giải quyết khiếu nại của doanh nghiệp.
- Sự cố an ninh dữ liệu chỉ xảy ra **một lần**.

**Không chờ nhóm đó đạt 80% cost mới xử lý.** Với sự cố có mức độ nghiêm trọng cao, quy trình incident response/safety/privacy có thể yêu cầu **dừng ngay**, không cần thống kê Pareto.

Tương tự, `REFUND_DELAY` có thể chỉ tốn **3 triệu direct cost** nhưng một nhóm khách bị chậm hoàn tiền kéo dài có thể cần xử lý theo SLA hoặc nghĩa vụ hợp đồng, không chỉ ưu tiên sau cost.

### Hai hàng đợi ưu tiên

- **Bắt buộc và an toàn:** mức nghiêm trọng cao, tuân thủ, mất tiền khách, bảo mật — có owner và SLA riêng.
- **Cải thiện có chọn lọc:** dựa Pareto cùng business impact, feasibility, expected incremental benefit và chứng cứ.

Hai hàng đợi này **cùng tồn tại**. Không dùng Pareto làm lý do trì hoãn yêu cầu bắt buộc.

## 23. Từ nhóm đóng góp lớn đến phương án cụ thể

Bảng dưới là **đề xuất để khảo sát**, chưa có bằng chứng các hành động thật sẽ tạo ra mức giảm nào:

| Vấn đề | Giả thuyết nguyên nhân | Hành động thử nghiệm | Primary đo tác động | Guardrails |
| --- | --- | --- | --- | --- |
| **Defect return** | Chất lượng tài sản/ghi nhận trạng thái không nhất quán | Kiểm định trước giao và chuẩn hóa hình ảnh, partner checklist | Direct incident cost trên eligible booking request | Thời gian giao, conversion, partner burden, safety |
| **No-stock cancel** | Tồn kho/slot đặt không đồng bộ | Reservation lock và xác nhận availability theo thời gian thực | Cost do no-stock per eligible request và **total direct incident cost** | Availability, booking latency, cancel khác |
| **Late delivery** | Khả năng giao/route chưa phù hợp | Cutoff SLA và tối ưu phân phối | Total direct handling cost và late-delivery rate per scheduled delivery | Giao thất bại, giá vận chuyển, fill rate |
| **Deposit dispute** | Điều khoản/ledger cọc thiếu minh bạch | Contract preview + deposit ledger có đối soát | Deposit dispute rate và cost per deposit-eligible booking | Consent, appeal resolution, refund accuracy |
| **Payment failure** | Lỗi PSP/UX hoặc retry không rõ | Kiểm PSP routing, error taxonomy và retry policy | Payment failure rate per eligible attempt, successful bookings | Fraud, duplicate charge, payment latency |

Nếu can thiệp **giảm một loại incident nhưng tăng loại khác**, metric tổng tốt hơn để quyết định vẫn là **total direct incident cost trên toàn eligible booking cohort** với thời gian maturity đủ. Xếp hạng category chỉ là công cụ tìm cơ hội, không phải chỉ số “thắng” duy nhất.
## 24. Công thức lợi ích can thiệp: tổng cost cao không tự bằng tiền tiết kiệm

Với category \(j\):

- \(N_j\): số primary incidents trong cohort baseline.
- \(c_j\): chi phí trực tiếp bình quân/case (VND/incident) trong ca giả định.
- \(r_j\): **mức giảm có thể đạt thật sự do can thiệp**, ở cùng exposure và cửa sổ đo, biểu diễn từ 0 đến 1.
- \(K_j\): **chi phí tăng thêm để triển khai can thiệp** trên cùng quy mô và khoảng thời gian, không trùng với baseline incident-handling cost.
- \(H_j\): các thay đổi chi phí/giá trị ở nhóm khác, bao gồm cannibalization, tác động khách/đối tác, nếu được lượng hóa.

Trong mô hình đơn giản, không có \(H_j\):

\[
\boxed{
\mathrm{ExpectedAvoidedIncidents}_j=N_jr_j.
}
\]

\[
\boxed{
\mathrm{ExpectedGrossSavings}_j=N_jr_jc_j.
}
\]

\[
\boxed{
\mathrm{ExpectedNetBenefit}_j=N_jr_jc_j-K_j.
}
\]

**Không gọi \(r_j\) là “tỷ lệ sự cố hiện tại”.** Ở đây \(r_j\) là **tỷ lệ giảm sự cố do một giải pháp so với trạng thái phản thực tế**, và hiện **chưa được đo**.

Nếu can thiệp đồng thời làm thay đổi chi phí xử lý mỗi case còn lại, volume booking requests, giá thuê, đơn hoàn tất hoặc chi phí thuộc nhóm khác, công thức phải mở rộng; không ấn định \(c_j\) bất biến như một định luật. Mục tiêu ra quyết định cuối cùng nên đo **tổng chi phí và giá trị ròng trên cùng quần thể đủ điều kiện**, không chỉ \(\Delta N_j\).

## 25. Bảng phương án giả định: ưu tiên điều tra hai nhóm chi phí lớn nhất

Để luyện lập business case, đặt các giả định hiệu quả sau cho **cùng một quy mô cohort 12.000 eligible requests**. Chúng là **ước lượng đầu vào mô phỏng, chưa có đối chứng thực nghiệm**, không phải kết quả thử nghiệm:

| Phương án | Baseline incidents | Cost/case | Giảm incident **giả định** | Cases tránh được **kỳ vọng** | Savings gộp (triệu) | Cost can thiệp (triệu) | **Net benefit dự kiến (triệu VND)** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Kiểm định tài sản trước giao** cho defect full return | 100 | **400.000** | **25%** | **25** | **10,00** | **3,00** | **+7,00** |
| **Khóa tồn kho/xác nhận slot** cho no-stock cancel | 160 | **180.000** | **20%** | **32** | **5,76** | **1,50** | **+4,26** |
| **Kiểm soát SLA giao hàng** cho late delivery | 220 | **50.000** | **15%** | **33** | **1,65** | **0,80** | **+0,85** |
| **Minh bạch ledger cọc** cho deposit dispute | 45 | **240.000** | **10%** | **4,5** | **1,08** | **0,50** | **+0,58** |

Các chi phí can thiệp là **chi phí tăng thêm áp dụng cho một cohort cùng quy mô**, bao gồm giả định nhân lực/quy trình/công cụ; không tự gọi là fixed subscription fee hay chia cho một tháng nếu thời gian áp dụng khác.

Ví dụ đầy đủ cho **defect full return**:

\[
100\times25\%=25\text{ expected prevented cases}.
\]

\[
\mathrm{Savings}=25\times400.000
=\boxed{10.000.000}.
\]

\[
\mathrm{Net}=10.000.000-3.000.000
=\boxed{+7.000.000\ \mathrm{VND}}.
\]

Ví dụ cho **no-stock cancel**:

\[
160\times20\%=32,\quad
32(180.000)=5.760.000.
\]

\[
\boxed{5.760.000-1.500.000=+4.260.000}.
\]

Hai phương án đầu có **modeled gross savings**:

\[
10,00+5,76=\boxed{15,76\ \text{triệu}}.
\]

Tổng modeled incremental cost:

\[
3,00+1,50=\boxed{4,50\ \text{triệu}}.
\]

Tổng **net benefit kỳ vọng theo giả định**:

\[
\boxed{15,76-4,50=+11,26\ \text{triệu VND}}.
\]

**+11,26 triệu là projection, không phải tiết kiệm thực đã đo**, không phải CI và không chứng minh hai phương án có thể triển khai đồng thời mà không ảnh hưởng nhau.

## 26. Điều kiện hòa vốn: bao nhiêu sự cố phải tránh **thật**?

Đối với một giải pháp với chi phí \(K\) và savings trực tiếp cố định \(c\) trên một incident tránh được:

\[
N_{\mathrm{avoided,BE}}=\frac{K}{c}.
\]

Nếu muốn **lợi ích ròng dương nghiêm ngặt** và số incidents tránh được là số nguyên:

\[
\boxed{
N_{\mathrm{min\ for\ positive\ net}}
=\left\lfloor \frac Kc\right\rfloor+1.
}
\]

| Phương án | Intervention cost \(K\) | Savings/case \(c\) | Hòa vốn kỳ vọng \(K/c\) cases | **Số case nguyên cần để net > 0** |
| --- | ---: | ---: | ---: | ---: |
| Defect pre-check | **3.000.000** | **400.000** | **7,50** | **8** |
| Inventory lock | **1.500.000** | **180.000** | **8,33** | **9** |
| Late-delivery SLA | **800.000** | **50.000** | **16,00** | **17** |
| Deposit ledger | **500.000** | **240.000** | **2,08** | **3** |

Ở late delivery, **tránh đúng 16 cases** cho savings \(16\times50.000=800.000\), tức **net = 0**. Cần **17** cases mới dương. Không làm tròn \(16,00\) lên 16 rồi gọi là lời.

Bảng này giả sử **giữ nguyên incident cost/case và total opportunity**, chưa có spillovers, opportunity cost hoặc thời gian hoàn vốn. Nếu số case tránh được tính bằng **hiệu giữa hai tỷ lệ ước lượng**, giá trị \(\mathrm{expected}\) có thể là số không nguyên; không diễn giải “tránh 4,5 sự cố thực” là một case nửa chừng.

## 27. Ba kịch bản cho **hai phương án đầu**: projection không phải CI

Một người ra quyết định không nên chỉ xem giả định “defect giảm 25%, thiếu tồn kho giảm 20%”. Xét biến động của giả định hiệu quả:

| Giả định tác động | **Thận trọng** | **Cơ sở** | **Thuận lợi** |
| --- | ---: | ---: | ---: |
| Giảm defect return | **5%** | **25%** | **35%** |
| Gross savings defect | **2,00m** | **10,00m** | **14,00m** |
| Cost pre-check | **3,00m** | **3,00m** | **3,00m** |
| **Net defect** | **−1,00m** | **+7,00m** | **+11,00m** |
| Giảm no-stock cancel | **5%** | **20%** | **30%** |
| Gross savings stock | **1,44m** | **5,76m** | **8,64m** |
| Cost inventory lock | **1,50m** | **1,50m** | **1,50m** |
| **Net stock** | **−0,06m** | **+4,26m** | **+7,14m** |
| **Tổng net hai phương án** | **−1,06m** | **+11,26m** | **+18,14m** |

Kịch bản thận trọng **âm**; do đó không có căn cứ triển khai vô điều kiện cả hai phương án chỉ vì Pareto cost đứng đầu.

\[
\mathrm{Net}_{\mathrm{cautious}}
=(40,0\times0,05-3,0)
+(28,8\times0,05-1,5)
=\boxed{-1,06\ \text{triệu}}.
\]

\[
\mathrm{Net}_{\mathrm{optimistic}}
=(40,0\times0,35-3,0)
+(28,8\times0,30-1,5)
=\boxed{+18,14\ \text{triệu}}.
\]

**Dải −1,06 đến +18,14 triệu chỉ là sensitivity scenarios**, **không** là khoảng tin cậy thống kê 95%, không cung cấp xác suất cho các tình huống.

Nếu hai can thiệp tác động cùng một request, không tự cộng savings theo từng category. Khi đo, dùng **total eligible-request outcome** để tránh cộng trùng cùng một lỗi được “cứu” hai lần.

## 28. Độ nhạy với cost/case và mix của sự cố

Mức **400.000 VND/defect case** trong bài là trung bình giả định. Trong dữ liệu thật, cost có thể:

- Thấp ở case sửa nhanh không cần thu hồi.
- Cao ở case bồi thường/đền tài sản, giao hai chiều nhiều lần.
- Phụ thuộc giá trị tài sản, hợp đồng bảo hiểm và trách nhiệm partner.
- Lệch do một số **outlier rất lớn** hoặc recoveries đến muộn.
- Có mức cost khác nhau giữa thị trường, khu vực và partner.

Nếu dự báo giảm 25 defects với unit savings **400.000/case**, thì gross savings là 10 triệu. Nhưng nếu 25 defects được ngăn thuộc **nhóm dễ xử lý chỉ 100.000/case**, gross savings chỉ **2,5 triệu**, trừ 3 triệu intervention cost trở thành **−0,5 triệu**.

**Sai lầm:** dùng chi phí **bình quân của tất cả defect incidents** làm savings/case của **những case thực sự có thể ngăn** mà không kiểm phân phối cost trong subset đó.

Cần ít nhất kiểm theo phân khúc và lý do:

\[
E[\mathrm{AvoidedCost}\mid \mathrm{PreventableCase}]
\]

chứ không tự coi bằng

\[
E[\mathrm{Cost}\mid \mathrm{AllDefectCases}].
\]

Hai kỳ vọng có thể khác nhau lớn. Nếu lựa chọn can thiệp tập trung vào cases đắt nhất hoặc rẻ nhất, hiệu ứng sẽ rất khác average.

## 29. Thiết kế kiểm chứng: randomize **cơ hội xảy ra sự cố**, không randomize incident đã phát sinh

Muốn đánh giá “kiểm định trước giao giúp giảm chi phí”, phải gán treatment **trước khi biết một đơn có bị lỗi hay không**. Nếu chỉ lấy 100 defect incidents đã xảy ra rồi so “có/không kiểm định”, sẽ gặp sai lệch selection và không có đối tượng counterfactual phù hợp.

Thiết kế minh họa:

1. Xác định **eligible bookings/partners/assets** trước giao, có trạng thái và thị trường rõ.
2. Nếu các đơn của một partner dùng chung quy trình kiểm định và kiểm soát tồn kho, có thể randomize ở **partner hoặc partner×market cluster**, không randomize ticket sau lỗi.
3. **Treatment:** áp kiểm định trước giao hoặc inventory lock theo protocol.
4. **Control:** quy trình hiện tại, cùng điều kiện kinh doanh ngoại trừ can thiệp.
5. Theo dõi toàn bộ **eligible booking requests được gán** (ITT), bao gồm những yêu cầu **không sinh incident**.
6. Primary metric đề xuất: **total direct incident cost phát sinh trong cửa sổ đo / eligible booking requests**, nếu phù hợp mục tiêu; trừ incremental implementation costs trên cùng scope để có **net benefit**.
7. Secondary: rate defect/no-stock trên đúng exposure, count, cost per case, SLA và customer outcomes.
8. Tính power từ variance/cluster structure, MDE kinh doanh, số cụm, intra-cluster correlation; bảng tổng 10 categories **không đủ để tính power đúng**.
9. Chờ **30 ngày outcome window + 7 ngày cost lag** theo policy minh họa, rồi phân tích đã chốt.
10. Nếu có spillovers hoặc contamination giữa treatment và control, đánh dấu giới hạn nhận dạng, không tự gọi chênh lệch là nhân quả chắc chắn.

Không thay population giữa chừng bằng **“chỉ các booking đã hoàn tất”** nếu fulfillment là hậu quả của can thiệp. Những booking bị hủy vì inventory thiếu **chính là một phần outcome cần đo**.

### Đo hiệu quả trên cùng mẫu số

Gọi \(Z=1\) là nhóm được gán policy mới, \(Z=0\) là đối chứng:

\[
Y_i=\mathrm{TotalDirectIssueCost}_i
+\mathrm{IncrementalImplementationCost}_i
\]

trên mỗi eligible booking request (có thể 0 nếu không phát sinh). Khi mục tiêu giảm chi phí:

\[
\boxed{\Delta=E[Y\mid Z=1]-E[Y\mid Z=0]}.
\]

\(\Delta<0\) gợi ý **giảm cost ròng** nếu randomization, consistency và assumptions hợp lệ. Nên đo thêm **service quality và business outcomes**, vì policy tiết kiệm cost bằng cách từ chối bookings có thể gây hại lớn nhưng làm chỉ số cost đẹp lên.

**Khác biệt tổng cost có thể bị lệch do size thị trường** nếu random theo partner/market: cần estimator và sai số chuẩn **ở cấp cluster** hoặc weighting đã pre-register; không dùng số incidents làm số đơn vị random độc lập.

## 30. Guardrails và điều kiện tạm dừng khi thử cải thiện vận hành

Pareto giúp ưu tiên nhưng **không được tối ưu chi phí bằng cách hy sinh khách hàng**. Với pre-check và inventory lock, ví dụ các guardrails cần pre-register:

| Guardrail | Vì sao cần | Hành động khi xấu bất thường |
| --- | --- | --- |
| Booking conversion/acceptance | Quy trình mới có thể chặn đơn hợp lệ | Review/rollback nếu chặn quá nhiều |
| On-time delivery | Pre-check có thể làm giao trễ | Rà soát bottleneck trước khi mở rộng |
| Asset safety/quality | Không tiết kiệm bằng cách bỏ chuẩn an toàn | Dừng can thiệp rủi ro theo quy trình nghiêm trọng |
| Partner fulfillment/complaints | Đối tác có thể chịu chi phí kiểm định và rút listing | Đánh giá sustainability và partner feedback |
| Refund correctness & latency | Giảm count ticket bằng cách né refund là hành vi không chấp nhận | Dừng/sửa ngay khi có vấn đề nghĩa vụ |
| Deposit dispute & complaint burden | Có thể chuyển vấn đề từ no-stock sang tranh chấp cọc | Theo dõi các nhóm liên quan |
| Cost ledger completeness | Thiếu invoice làm measured cost giảm giả | Pause readout, backfill/reconcile |
| Taxonomy stability | Renaming category làm count giảm ảo | Kiểm mapping và reclassify theo version |

**Không có ngưỡng hard stop phổ quát.** Trước pilot có thể đặt trigger vận hành cụ thể (ví dụ tỷ lệ refund đúng hạn, fill rate, trường hợp tài sản không an toàn, missing-cost rate) dựa lịch sử và mức độ rủi ro. Sự cố nghiêm trọng về an toàn, dữ liệu hoặc tiền khách phải được xử lý **ngay**, không đợi mẫu đủ lớn hay p-value.

Giám sát safety thường xuyên không đồng nghĩa được **peeking hiệu quả thống kê** rồi dừng ở lần đầu \(p<0,05\). Nếu có nhiều lần kiểm primary outcome, cần định trước sequential/always-valid methods hoặc dùng fixed final analysis để tránh phóng đại false positives.

## 31. Lộ trình vận hành: từ xếp hạng đến quyết định mở rộng

Một kế hoạch có thể phê duyệt cần có **gates**:

| Gate | Người chịu trách nhiệm | Điều kiện để đi tiếp |
| --- | --- | --- |
| **G0 — định nghĩa** | Data + Finance + Operations | Taxonomy, cost scope, denominator, maturity, direct cost ledger đã thống nhất |
| **G1 — xác minh Pareto** | Data Quality | 12.000 request IDs, 1.000 primary incidents, 116,5m direct cost cùng snapshot; không duplicate/unknown |
| **G2 — root cause** | Fulfillment + Partner Quality | Có căn cứ để nhắm nhóm lỗi: đối tác, asset type, stage, root-cause data |
| **G3 — business case** | Finance + Product | Giảm dự kiến, cost intervention, BE thresholds, cautious/base/optimistic, guardrails |
| **G4 — thiết kế pilot** | Data/Experiment + Operations | Randomization unit, sample size/power, contamination plan, owner, fixed analysis |
| **G5 — chạy và maturity** | Operations + Trust + Finance | Kiểm safety; chờ 30d follow-up + 7d lag/actual costs complete |
| **G6 — quyết định** | Product + Finance + Operations | CI/estimated net impact, guardrails, thay đổi category khác và chi phí triển khai |
| **G7 — monitor rollout** | Operations + Analytics | Phân tích Pareto mới sau triển khai, segment rates, chi phí biên, chống metric gaming |

Không hứa sẽ “xóa 59,06% cost” chỉ vì xử lý hai category đầu. **59,06% là tỷ trọng lịch sử**, còn **11,26 triệu net savings trong kịch bản cơ sở** là dự báo điều kiện chưa được xác nhận.
## 32. Python/pandas: tái lập đúng bảng 10 category từ dữ liệu giả định

Đoạn code dưới đây **tự chứa**, không truy cập kho dữ liệu thật. Cần Python 3, `pandas` và `numpy`. Tên mã category được giữ cố định để có thể join từ ledger và so qua các kỳ.

~~~python
import numpy as np
import pandas as pd

rows = [
    # code, Vietnamese label, primary incidents, avg direct cost VND/case
    ("PAYMENT_FAILURE", "Thanh toán thất bại", 260, 30_000),
    ("LATE_DELIVERY", "Giao tài sản trễ", 220, 50_000),
    ("NO_STOCK_CANCEL", "Hủy vì tài sản không sẵn", 160, 180_000),
    ("DEFECT_FULL_RETURN", "Hoàn toàn bộ do tài sản lỗi", 100, 400_000),
    ("PRICE_FEE_MISMATCH", "Sai giá/phí thuê", 90, 70_000),
    ("WRONG_DELIVERY_ADDRESS", "Sai địa chỉ giao", 70, 80_000),
    ("DEPOSIT_DISPUTE", "Tranh chấp tiền cọc", 45, 240_000),
    ("REFUND_DELAY", "Hoàn tiền trễ", 30, 100_000),
    ("MISSING_ACCESSORY", "Thiếu phụ kiện", 15, 200_000),
    ("APP_POSTBOOK_ERROR", "Lỗi ứng dụng sau đặt", 10, 20_000),
]
df = pd.DataFrame(rows, columns=[
    "category_code", "category_label", "primary_incidents",
    "avg_direct_cost_vnd_per_incident"
])

N_ELIGIBLE_REQUESTS = 12_000
EXPECTED_PRIMARY_INCIDENTS = 1_000
EXPECTED_COST_VND = 116_500_000

assert len(df) == 10
assert df["category_code"].is_unique
assert df["category_label"].is_unique
assert df["primary_incidents"].dtype.kind in "iu"
assert (df["primary_incidents"] >= 0).all()
assert (df["avg_direct_cost_vnd_per_incident"] >= 0).all()

df["total_direct_cost_vnd"] = (
    df["primary_incidents"]
    * df["avg_direct_cost_vnd_per_incident"]
)
assert int(df["primary_incidents"].sum()) == EXPECTED_PRIMARY_INCIDENTS
assert int(df["total_direct_cost_vnd"].sum()) == EXPECTED_COST_VND

n_without_primary = N_ELIGIBLE_REQUESTS - EXPECTED_PRIMARY_INCIDENTS
overall_rate = EXPECTED_PRIMARY_INCIDENTS / N_ELIGIBLE_REQUESTS

assert n_without_primary == 11_000
assert np.isclose(overall_rate, 1 / 12)
assert dict(zip(df["category_code"], df["total_direct_cost_vnd"]))[
    "DEFECT_FULL_RETURN"
] == 40_000_000

print(df.to_string(index=False))
print("Primary incident rate per eligible request:", overall_rate)
~~~

**Hàm tính `cost=count×cost_per` chỉ đúng với dữ liệu giả lập có mean chính xác.** Dữ liệu production nên `SUM(actual_direct_cost_vnd)` sau khi aggregate cost items về một dòng/case; nếu mean được làm tròn thì phép nhân không khớp sổ.

## 33. Python: Pareto theo count, tính tỷ trọng và điểm vượt ngưỡng

~~~python
def build_pareto(data, value_col, threshold=0.80):
    """
    Input: 1 row/category, value_col nonnegative.
    Output: sorted 1 row/category with share and cumulative share.
    Threshold uses >=, and a stable secondary sort by category_code.
    """
    assert 0 < threshold <= 1
    assert data["category_code"].is_unique
    assert data[value_col].notna().all()
    assert np.isfinite(data[value_col].to_numpy(dtype=float)).all()
    assert (data[value_col] >= 0).all()

    p = data.sort_values(
        by=[value_col, "category_code"],
        ascending=[False, True],
        kind="mergesort"
    ).reset_index(drop=True).copy()

    total = float(p[value_col].sum())
    if total <= 0:
        # No incidents/cost: shares are not defined.
        p["share"] = np.nan
        p["cumulative_share"] = np.nan
        p["rank"] = np.arange(1, len(p) + 1)
        return p, None

    p["rank"] = np.arange(1, len(p) + 1)
    p["share"] = p[value_col] / total
    p["cumulative_share"] = p[value_col].cumsum() / total

    # Floating-point tolerance only for numerical boundary cases.
    cross = p.index[
        p["cumulative_share"] >= threshold - 1e-12
    ]
    k = int(cross[0]) + 1 if len(cross) else None

    assert np.isclose(p["share"].sum(), 1.0)
    assert np.isclose(p["cumulative_share"].iloc[-1], 1.0)
    return p, k

by_count, k80_count = build_pareto(
    df, "primary_incidents", threshold=0.80
)
assert k80_count == 5
assert by_count["primary_incidents"].iloc[:5].sum() == 830
assert np.isclose(by_count["cumulative_share"].iloc[3], .74)
assert np.isclose(by_count["cumulative_share"].iloc[4], .83)
assert by_count["category_code"].iloc[0] == "PAYMENT_FAILURE"

by_count90, k90_count = build_pareto(
    df, "primary_incidents", threshold=0.90
)
assert k90_count == 6
assert np.isclose(by_count90["cumulative_share"].iloc[5], .9)

print("Count Pareto: k80 =", k80_count)
print(by_count[[
    "rank", "category_code", "primary_incidents",
    "share", "cumulative_share"
]].to_string(index=False))
~~~

**Chú ý:** `k80_count` là số **nhóm trong bảng đã sắp**, không phải số partner, số người dùng hay số root causes. Nếu cùng một category bị tách/ghép lại do taxonomy version khác, số nhóm cần vượt 80% sẽ đổi dù outcome thực có thể không đổi.

## 34. Python: Pareto theo direct cost và đối chiếu hai thứ hạng

~~~python
by_cost, k80_cost = build_pareto(
    df, "total_direct_cost_vnd", threshold=0.80
)
by_cost90, k90_cost = build_pareto(
    df, "total_direct_cost_vnd", threshold=0.90
)

assert k80_cost == 5
assert k90_cost == 7
assert by_cost["total_direct_cost_vnd"].iloc[:2].sum() == 68_800_000
assert by_cost["total_direct_cost_vnd"].iloc[:5].sum() == 98_400_000
assert np.isclose(
    by_cost["cumulative_share"].iloc[1], 68.8 / 116.5
)
assert np.isclose(
    by_cost["cumulative_share"].iloc[4], 98.4 / 116.5
)
assert np.isclose(
    by_cost90["cumulative_share"].iloc[5], 104.7 / 116.5
)
assert np.isclose(
    by_cost90["cumulative_share"].iloc[6], 110.3 / 116.5
)

expected_top5_cost = [
    "DEFECT_FULL_RETURN",
    "NO_STOCK_CANCEL",
    "LATE_DELIVERY",
    "DEPOSIT_DISPUTE",
    "PAYMENT_FAILURE",
]
assert by_cost["category_code"].iloc[:5].tolist() == expected_top5_cost

# Two most frequent categories cover 48% incidents but only 16.14% cost.
top2_count_codes = by_count["category_code"].iloc[:2].tolist()
top2_count_cost = int(df.loc[
    df["category_code"].isin(top2_count_codes),
    "total_direct_cost_vnd"
].sum())
assert top2_count_cost == 18_800_000

# Two most costly categories cover 26% incidents but 59.06% cost.
top2_cost_codes = by_cost["category_code"].iloc[:2].tolist()
top2_cost_count = int(df.loc[
    df["category_code"].isin(top2_cost_codes),
    "primary_incidents"
].sum())
assert top2_cost_count == 260

print("Cost Pareto: k80 =", k80_cost, "k90 =", k90_cost)
print(by_cost[[
    "rank", "category_code", "total_direct_cost_vnd",
    "share", "cumulative_share"
]])
print("Top 2 by count: cost share", top2_count_cost/EXPECTED_COST_VND)
print("Top 2 by cost: incident share",
      top2_cost_count/EXPECTED_PRIMARY_INCIDENTS)
~~~

### Nếu có hai cost categories bằng nhau

Trong dữ liệu này `MISSING_ACCESSORY` và `REFUND_DELAY` cùng **3.000.000 VND**. Hàm sort theo `category_code` khi cost bằng nhau để bản báo cáo **deterministic**. Nhãn hạng không ngụ ý thiếu phụ kiện có mức impact lớn hơn refund chậm. Nếu threshold nằm trong một **tie block**, hãy giải thích tie và cân nhắc nhóm tất cả categories đồng hạng để tránh thứ tự tùy tiện.

## 35. Python/matplotlib: vẽ **hai biểu đồ Pareto riêng**

Đoạn code sau sử dụng `matplotlib` để minh họa cách truyền dữ liệu đã sorted. Trong bài học, code này chỉ định nghĩa cách dựng hình; **không chạy trên dữ liệu thật và không tạo chứng cứ nhân quả**.

~~~python
import matplotlib.pyplot as plt

def plot_pareto(p, value_col, title, scaling=1, unit=""):
    if p["cumulative_share"].isna().all():
        raise ValueError("No positive total: Pareto chart not defined.")

    x = np.arange(len(p))
    fig, ax1 = plt.subplots(figsize=(12, 5))
    ax1.bar(x, p[value_col].to_numpy() / scaling)
    ax1.set_xlabel("Primary issue category, sorted descending")
    ax1.set_ylabel(f"Contribution ({unit})")
    ax1.set_xticks(x)
    ax1.set_xticklabels(
        p["category_code"].tolist(), rotation=50, ha="right"
    )
    ax1.set_title(title)

    ax2 = ax1.twinx()
    ax2.plot(
        x, p["cumulative_share"].to_numpy() * 100, marker="o"
    )
    ax2.axhline(80, linestyle="--", linewidth=1)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Cumulative share (%)")
    ax2.set_yticks([0, 20, 40, 60, 80, 100])
    fig.tight_layout()
    return fig

# HAI hình riêng, vì cột count và cột VND là đại lượng khác nhau.
fig_count = plot_pareto(
    by_count, "primary_incidents",
    "Count Pareto — fictional October 2026 booking cohort",
    scaling=1, unit="primary incidents"
)
fig_cost = plot_pareto(
    by_cost, "total_direct_cost_vnd",
    "Cost Pareto — fictional October 2026 booking cohort",
    scaling=1_000_000, unit="million VND"
)
plt.show()
~~~

Lưu ý trục thứ hai **phải ghi %** và nằm trong 0–100% (code nới 105% để nhãn không sát mép), không dùng giá trị tích lũy chia theo count nhưng vẽ trên cost Pareto. Dòng 80% chỉ là **reference**, không phải ranh giới có ý nghĩa thống kê.

## 36. Python: mô hình phương án và các điều kiện break-even

~~~python
# Assumptions only — these reductions have NOT been measured.
plan_rows = [
    # target issue, assumed fractional reduction, incremental cost VND
    ("DEFECT_FULL_RETURN", .25, 3_000_000),
    ("NO_STOCK_CANCEL", .20, 1_500_000),
    ("LATE_DELIVERY", .15, 800_000),
    ("DEPOSIT_DISPUTE", .10, 500_000),
]
plans = pd.DataFrame(plan_rows, columns=[
    "category_code", "assumed_fractional_reduction",
    "incremental_intervention_cost_vnd"
])

plans = plans.merge(
    df[[
        "category_code", "primary_incidents",
        "avg_direct_cost_vnd_per_incident", "total_direct_cost_vnd"
    ]],
    on="category_code", how="left", validate="one_to_one"
)
assert plans["primary_incidents"].notna().all()
assert plans["assumed_fractional_reduction"].between(0, 1).all()

plans["expected_avoided_incidents"] = (
    plans["primary_incidents"] *
    plans["assumed_fractional_reduction"]
)
plans["modeled_gross_savings_vnd"] = (
    plans["total_direct_cost_vnd"] *
    plans["assumed_fractional_reduction"]
)
plans["modeled_net_benefit_vnd"] = (
    plans["modeled_gross_savings_vnd"] -
    plans["incremental_intervention_cost_vnd"]
)
plans["breakeven_expected_cases"] = (
    plans["incremental_intervention_cost_vnd"] /
    plans["avg_direct_cost_vnd_per_incident"]
)
plans["minimum_integer_cases_for_positive_net"] = (
    np.floor(plans["breakeven_expected_cases"]).astype("int64") + 1
)

expected_net = {
    "DEFECT_FULL_RETURN": 7_000_000,
    "NO_STOCK_CANCEL": 4_260_000,
    "LATE_DELIVERY": 850_000,
    "DEPOSIT_DISPUTE": 580_000,
}
observed_net = dict(zip(
    plans["category_code"], plans["modeled_net_benefit_vnd"]
))
assert observed_net == expected_net
assert plans["minimum_integer_cases_for_positive_net"].tolist() == [
    8, 9, 17, 3
]
assert np.isclose(
    plans.loc[
        plans["category_code"].eq("DEPOSIT_DISPUTE"),
        "expected_avoided_incidents"
    ].iloc[0], 4.5
)

print("Modeled intervention outcomes — NOT measured/causal:")
print(plans.to_string(index=False))
~~~

**Khi thấy 4,5 expected cases ở deposit disputes, không được nói “đã tránh được nửa case”**. Kỳ vọng là số thực trong mô hình xác suất; số realized cases trong một cohort là số nguyên.

## 37. Python: tính nhạy cảm cho hai phương án chi phí lớn nhất

~~~python
sensitivity = pd.DataFrame([
    ("cautious", .05, .05),
    ("base", .25, .20),
    ("optimistic", .35, .30),
], columns=[
    "scenario", "assumed_defect_reduction",
    "assumed_no_stock_reduction"
])

DEFECT_BASE_COST = 40_000_000
STOCK_BASE_COST = 28_800_000
DEFECT_INTERVENTION_COST = 3_000_000
STOCK_INTERVENTION_COST = 1_500_000

sensitivity["defect_net_vnd"] = (
    sensitivity["assumed_defect_reduction"] * DEFECT_BASE_COST
    - DEFECT_INTERVENTION_COST
)
sensitivity["stock_net_vnd"] = (
    sensitivity["assumed_no_stock_reduction"] * STOCK_BASE_COST
    - STOCK_INTERVENTION_COST
)
sensitivity["combined_net_vnd"] = (
    sensitivity["defect_net_vnd"]
    + sensitivity["stock_net_vnd"]
)

assert np.allclose(
    sensitivity["defect_net_vnd"], [-1_000_000, 7_000_000, 11_000_000]
)
assert np.allclose(
    sensitivity["stock_net_vnd"], [-60_000, 4_260_000, 7_140_000]
)
assert np.allclose(
    sensitivity["combined_net_vnd"], [
        -1_060_000, 11_260_000, 18_140_000
    ]
)

print("Independent scenario assumptions, not CI:")
print(sensitivity)
~~~

### Điều không nên làm với bảng `sensitivity`

- Không gọi giá trị *base* **11,26 triệu** là “kết quả pilot”.
- Không gọi dải \([-1,06;\,+18,14]\) triệu là “CI 95%”.
- Không tính p-value từ ba scenario giả định.
- Không suy hiệu ứng can thiệp từ tương quan baseline incidents và cost.
- Không cộng tiết kiệm của hai giải pháp nếu cùng một thay đổi quy trình gây cùng một incident được ngăn hai lần.
- Không mặc định \(r=25\%\) của defect là “tỷ lệ return hiện tại”; đó là tỷ lệ **giảm** trên 100 incidents baseline.
## 38. R (base R): xác minh count Pareto và cost Pareto độc lập

Mã R dưới đây **tự chứa**, không cần package ngoài:

~~~r
category_code <- c(
  "PAYMENT_FAILURE", "LATE_DELIVERY", "NO_STOCK_CANCEL",
  "DEFECT_FULL_RETURN", "PRICE_FEE_MISMATCH",
  "WRONG_DELIVERY_ADDRESS", "DEPOSIT_DISPUTE",
  "REFUND_DELAY", "MISSING_ACCESSORY", "APP_POSTBOOK_ERROR"
)
primary_incidents <- c(
  260, 220, 160, 100, 90, 70, 45, 30, 15, 10
)
avg_direct_cost <- c(
  30000, 50000, 180000, 400000, 70000,
  80000, 240000, 100000, 200000, 20000
)

d <- data.frame(
  category_code = category_code,
  incidents = primary_incidents,
  avg_cost_vnd = avg_direct_cost,
  stringsAsFactors = FALSE
)
d$cost_vnd <- d$incidents * d$avg_cost_vnd

stopifnot(
  nrow(d) == 10L,
  !anyDuplicated(d$category_code),
  sum(d$incidents) == 1000,
  sum(d$cost_vnd) == 116500000
)

# Reproducible stable tie-breaker by category_code.
count_pareto <- d[
  order(-d$incidents, d$category_code),
]
count_pareto$count_share <- (
  count_pareto$incidents / sum(d$incidents)
)
count_pareto$cum_count_share <- cumsum(
  count_pareto$count_share
)

cost_pareto <- d[
  order(-d$cost_vnd, d$category_code),
]
cost_pareto$cost_share <- (
  cost_pareto$cost_vnd / sum(d$cost_vnd)
)
cost_pareto$cum_cost_share <- cumsum(
  cost_pareto$cost_share
)

k80_count <- which(count_pareto$cum_count_share >= .80-1e-12)[1]
k80_cost <- which(cost_pareto$cum_cost_share >= .80-1e-12)[1]
k90_count <- which(count_pareto$cum_count_share >= .90-1e-12)[1]
k90_cost <- which(cost_pareto$cum_cost_share >= .90-1e-12)[1]

stopifnot(
  k80_count == 5L,
  k80_cost == 5L,
  k90_count == 6L,
  k90_cost == 7L,
  sum(count_pareto$incidents[1:5]) == 830,
  sum(cost_pareto$cost_vnd[1:5]) == 98400000,
  sum(cost_pareto$cost_vnd[1:2]) == 68800000,
  isTRUE(all.equal(
    cost_pareto$cum_cost_share[2], 68.8/116.5
  ))
)
print(count_pareto)
print(cost_pareto)
cat("k80 count / cost:", k80_count, "/", k80_cost, "\n")
cat("k90 count / cost:", k90_count, "/", k90_cost, "\n")
~~~

**Dấu `1:5` là năm category đã sort, không phải năm booking requests.** Nếu trong nguồn production có category `UNKNOWN`, `NA` hoặc số cost âm, cần xử lý theo policy trước khi dùng công thức này.

## 39. R: tính break-even và mô hình savings để kiểm với Python

~~~r
programs <- data.frame(
  category_code = c(
    "DEFECT_FULL_RETURN", "NO_STOCK_CANCEL",
    "LATE_DELIVERY", "DEPOSIT_DISPUTE"
  ),
  baseline_incidents = c(100, 160, 220, 45),
  cost_per_incident = c(400000, 180000, 50000, 240000),
  assumed_reduction = c(.25, .20, .15, .10),
  intervention_cost = c(3000000, 1500000, 800000, 500000),
  stringsAsFactors = FALSE
)
programs$expected_avoided <- (
  programs$baseline_incidents * programs$assumed_reduction
)
programs$gross_savings <- (
  programs$expected_avoided * programs$cost_per_incident
)
programs$modeled_net <- (
  programs$gross_savings - programs$intervention_cost
)
programs$min_integer_avoided_for_positive <- (
  floor(programs$intervention_cost /
          programs$cost_per_incident) + 1
)

stopifnot(
  isTRUE(all.equal(
    programs$expected_avoided, c(25,32,33,4.5)
  )),
  isTRUE(all.equal(
    programs$gross_savings, c(10000000,5760000,1650000,1080000)
  )),
  isTRUE(all.equal(
    programs$modeled_net, c(7000000,4260000,850000,580000)
  )),
  isTRUE(all.equal(
    programs$min_integer_avoided_for_positive, c(8,9,17,3)
  ))
)

cautious <- (
  40000000*.05-3000000
  +28800000*.05-1500000
)
base <- (
  40000000*.25-3000000
  +28800000*.20-1500000
)
optimistic <- (
  40000000*.35-3000000
  +28800000*.30-1500000
)
stopifnot(
  isTRUE(all.equal(cautious, -1060000)),
  isTRUE(all.equal(base, 11260000)),
  isTRUE(all.equal(optimistic, 18140000))
)
print(programs)
cat("Modeled net scenarios:", cautious, base, optimistic, "\n")
~~~

R chỉ xác minh **phép tính của giả định**; không xác minh tỷ lệ giảm sự cố sẽ xảy ra sau can thiệp. Lợi ích thật phải đến từ thiết kế đo lường phù hợp và chi phí triển khai đã đối soát.

## 40. SQL PostgreSQL: xây Pareto từ booking cohort và ledger sự cố

Giả sử có **ba bảng đã chuẩn hóa hư cấu**. Tên bảng chỉ là **mẫu thiết kế**, không khẳng định tồn tại:

- `canonical_booking_requests(snapshot_id, booking_request_id, created_at, is_test)`: **một hàng/request/snapshot**.
- `canonical_primary_incidents(snapshot_id, incident_id, booking_request_id, primary_category_code, detected_at, case_status, cost_status)`: **tối đa một primary incident/request/snapshot**; `case_status='FINALIZED'`, `cost_status='COMPLETE'` nếu đủ điều kiện báo final.
- `canonical_incident_cost_lines(snapshot_id, cost_item_id, incident_id, cost_type, signed_cost_vnd, posted_at)`: **một hàng/cost item**, actual charges dương và partner reimbursements/reversals âm (net xử lý sau đối soát).

Mỗi cost item thuộc **một incident**. Trong ca dữ liệu tổng hợp, **net cost của từng category không âm**. Với nguồn thật, một incident có net âm do recoveries vượt charges phải được review, không dùng trực tiếp làm cột Pareto nonnegative.

Truy vấn sau **aggregate cost items trước khi join incident** để tránh nhân cost theo ticket/shipment rows. Nó không chạy trên hệ thống thật vì chưa có các bảng đó:

~~~sql
WITH
p AS (
    SELECT
      '2026-12-08T00:00:00+07'::text AS snapshot_id,
      TIMESTAMPTZ '2026-10-01 00:00:00+07' AS cohort_start,
      TIMESTAMPTZ '2026-11-01 00:00:00+07' AS cohort_end
),
cohort AS (
    SELECT
      b.booking_request_id, b.created_at
    FROM canonical_booking_requests AS b
    CROSS JOIN p
    WHERE b.snapshot_id = p.snapshot_id
      AND b.created_at >= p.cohort_start
      AND b.created_at < p.cohort_end
      AND b.is_test = FALSE
),
primary_incidents AS (
    SELECT
      i.incident_id,
      i.booking_request_id,
      i.primary_category_code,
      i.cost_status
    FROM canonical_primary_incidents AS i
    JOIN cohort AS b
      ON b.booking_request_id = i.booking_request_id
    CROSS JOIN p
    WHERE i.snapshot_id = p.snapshot_id
      AND i.case_status = 'FINALIZED'
      AND i.detected_at >= b.created_at
      AND i.detected_at < b.created_at + INTERVAL '30 days'
),
cost_by_incident AS (
    SELECT
      c.incident_id,
      SUM(c.signed_cost_vnd) AS net_direct_cost_vnd,
      COUNT(*) AS cost_item_count
    FROM canonical_incident_cost_lines AS c
    CROSS JOIN p
    WHERE c.snapshot_id = p.snapshot_id
    GROUP BY c.incident_id
),
one_incident_row AS (
    SELECT
      i.incident_id, i.booking_request_id,
      i.primary_category_code, i.cost_status,
      COALESCE(c.net_direct_cost_vnd, 0)
          AS net_direct_cost_vnd,
      COALESCE(c.cost_item_count, 0)
          AS cost_item_count
    FROM primary_incidents AS i
    LEFT JOIN cost_by_incident AS c
      ON c.incident_id = i.incident_id
)
SELECT
    primary_category_code,
    COUNT(*) AS primary_incident_count,
    SUM(net_direct_cost_vnd) AS total_direct_cost_vnd,
    COUNT(*) FILTER (
      WHERE cost_status <> 'COMPLETE'
         OR cost_status IS NULL
    ) AS pending_cost_incidents,
    SUM(cost_item_count) AS contributing_cost_items
FROM one_incident_row
GROUP BY primary_category_code
ORDER BY total_direct_cost_vnd DESC, primary_category_code ASC;
~~~

**BẮT BUỘC kiểm QA trước khi công bố bảng trên**:

- `cohort` thực sự có **12.000 unique requests**.
- `primary_incidents` thực sự có **1.000 primary cases** và không có nhiều hơn một `incident_id` cho một request.
- Không có `PENDING` incidents nằm ngoài SELECT mà vẫn bị tính là “không có sự cố”.
- Chi phí ở **`COMPLETE`** và đã đối soát; `COALESCE(...,0)` trong query chỉ là cách biểu diễn kỹ thuật, **không hợp thức hóa missing cost**.
- Cost item có `cost_item_id` duy nhất; reversal/reimbursement đã được net đúng một lần.
- Tổng trong ca phải **116.500.000 VND**, không phải total gross booking.

**Nếu QA bất kỳ điều kiện nào fail, đánh dấu DATA_INCOMPLETE và không kết luận cost Pareto final.** Chỉ đọc category rank khi cùng snapshot và đủ dữ liệu.

## 41. SQL: tỷ trọng và lũy tích bằng window functions

Để có query **độc lập** dễ chạy khi không có bảng production, dùng chính 10 hàng tổng hợp giả định như một `VALUES` input:

~~~sql
WITH category_totals (
    category_code, primary_incidents, direct_cost_vnd
) AS (
    VALUES
      ('PAYMENT_FAILURE',         260,  7800000::bigint),
      ('LATE_DELIVERY',           220, 11000000::bigint),
      ('NO_STOCK_CANCEL',         160, 28800000::bigint),
      ('DEFECT_FULL_RETURN',      100, 40000000::bigint),
      ('PRICE_FEE_MISMATCH',       90,  6300000::bigint),
      ('WRONG_DELIVERY_ADDRESS',   70,  5600000::bigint),
      ('DEPOSIT_DISPUTE',          45, 10800000::bigint),
      ('REFUND_DELAY',             30,  3000000::bigint),
      ('MISSING_ACCESSORY',        15,  3000000::bigint),
      ('APP_POSTBOOK_ERROR',       10,   200000::bigint)
),
ranked AS (
    SELECT
      category_code,
      primary_incidents,
      direct_cost_vnd,
      ROW_NUMBER() OVER (
        ORDER BY direct_cost_vnd DESC, category_code ASC
      ) AS cost_rank,
      SUM(primary_incidents) OVER () AS total_incidents,
      SUM(direct_cost_vnd) OVER () AS total_cost_vnd,
      SUM(direct_cost_vnd) OVER (
        ORDER BY direct_cost_vnd DESC, category_code ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS cumulative_cost_vnd
    FROM category_totals
)
SELECT
    cost_rank,
    category_code,
    primary_incidents,
    direct_cost_vnd,
    ROUND(
      100.0 * direct_cost_vnd / NULLIF(total_cost_vnd, 0), 2
    ) AS cost_share_pct,
    cumulative_cost_vnd,
    ROUND(
      100.0 * cumulative_cost_vnd / NULLIF(total_cost_vnd, 0), 2
    ) AS cumulative_cost_pct,
    CASE
      WHEN cumulative_cost_vnd - direct_cost_vnd <
           total_cost_vnd * 0.80
      THEN TRUE ELSE FALSE
    END AS belongs_to_initial_80pct_boundary_set
FROM ranked
ORDER BY cost_rank;
~~~

`ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` rất quan trọng khi có tie cost **3.000.000**: window với `RANGE` mặc định và `ORDER BY cost` chưa có tie-breaker có thể gộp cùng giá trị trong cumulative window, khiến biểu đồ nhảy không theo từng category. Đây là lý do chọn **sort ổn định bằng `category_code`**.

**Cột `belongs_to_initial_80pct_boundary_set`:** `TRUE` cho các nhóm có cumulative **trước khi cộng chính nhóm đó** còn dưới 80%. Nó bao gồm **nhóm làm vượt ngưỡng**, đúng mục tiêu chọn số nhóm tối thiểu đến khi đạt ít nhất 80%. Nếu ties nằm ở ranh giới, cần thảo luận việc bao gồm các nhóm đồng hạng.

Để làm Pareto theo **count**, thay sort và cumulative window từ `direct_cost_vnd` sang `primary_incidents`, giữ trục tỷ trọng chia cho **1.000**, không cho **116,5 triệu**.

## 42. SQL QA: cờ bảo vệ khỏi double count và incomplete cases

Truy vấn minh họa kiểm **một primary incident/request** trong đúng snapshot. Nếu có kết quả trả về, nguồn vi phạm uniqueness:

~~~sql
SELECT
  snapshot_id,
  booking_request_id,
  COUNT(*) AS primary_rows,
  COUNT(DISTINCT incident_id) AS distinct_incidents
FROM canonical_primary_incidents
WHERE snapshot_id = '2026-12-08T00:00:00+07'
GROUP BY snapshot_id, booking_request_id
HAVING COUNT(*) > 1 OR COUNT(DISTINCT incident_id) > 1;
~~~

Kiểm `cost_item_id` trùng (mỗi cost item ở một snapshot chỉ được có một bản canonical):

~~~sql
SELECT
    snapshot_id, cost_item_id, COUNT(*) AS copies
FROM canonical_incident_cost_lines
WHERE snapshot_id = '2026-12-08T00:00:00+07'
GROUP BY snapshot_id, cost_item_id
HAVING COUNT(*) > 1;
~~~

Dữ liệu thiếu trạng thái/hồ sơ chi phí:

~~~sql
SELECT
    case_status,
    cost_status,
    COUNT(*) AS incident_rows
FROM canonical_primary_incidents
WHERE snapshot_id = '2026-12-08T00:00:00+07'
GROUP BY case_status, cost_status
ORDER BY case_status, cost_status;
~~~

**Không mặc định có `PENDING` là lỗi cần xóa.** Cần báo trạng thái đang mở và đánh giá cohort đã đủ follow-up chưa. Nếu số cost chưa post do đối tác/bưu vận, công bố **provisional count Pareto** có thể hữu ích nhưng **cost Pareto final** phải chờ/được restate có nhãn.
## 43. Pareto theo phân khúc: quy mô và tỷ lệ lỗi có thể kể hai câu chuyện khác nhau

Tổng Pareto toàn nền tảng đôi khi che khuất nhóm đối tác, thị trường hoặc loại tài sản gây rủi ro cao. Nhưng **không được so số incident giữa hai phân khúc mà bỏ mẫu số hoạt động**.

Một cách chia **giả định bổ sung, nằm ngay trong 100 defect returns và 7.500 deliveries đã nêu**, không cộng thêm incidents:

| Nhóm partner | Deliveries đủ return follow-up | Defect full-return incidents | **Tỷ lệ defect** | Cost defect nếu 400.000/case |
| --- | ---: | ---: | ---: | ---: |
| **Nhóm partner A** | **600** | **60** | **10,00%** | **24.000.000 VND** |
| **Nhóm partner B** | **6.900** | **40** | **0,58%** | **16.000.000 VND** |
| **Tổng** | **7.500** | **100** | **1,33%** | **40.000.000 VND** |

Nhóm A chỉ có \(600/7500=\boxed{8\%}\) deliveries, nhưng chiếm \(60/100=\boxed{60\%}\) defect returns trong ca.

\[
\mathrm{DefectRate}_A=60/600=\boxed{10,00\%}.
\]

\[
\mathrm{DefectRate}_B=40/6900\approx\boxed{0,58\%}.
\]

Đây là một tín hiệu **đáng điều tra sâu** về quy trình/loại tài sản/cấu hình giao nhận của nhóm A. **Không phải bằng chứng partner A gây ra lỗi**: A có thể phục vụ loại tài sản khó hơn hoặc các thị trường có logistics phức tạp hơn.

### Khai thác Pareto theo segment đúng cách

- Tạo Pareto toàn portfolio trước để biết **ngân sách nỗ lực** nên tập trung vào đâu.
- Với nhóm top, tách **partner × asset type × market × service stage**.
- Báo **count, exposure, rate và direct cost** cùng nhau.
- Áp điều kiện **số mẫu tối thiểu/độ bất định** trước khi gọi một subgroup “bất thường”.
- Tránh chia quá nhiều subgroup rồi chỉ kể nhóm có rate cao nhất (multiple comparisons).
- Chuẩn hóa theo **mix asset/market** nếu cần, và nêu giới hạn dữ liệu quan sát.
- Kiểm trường hợp một partner xuất hiện ở nhiều thị trường để không tính delivery hai lần.

**Cảnh báo Simpson/mix confounding:** tỷ lệ return toàn danh mục có thể tăng chỉ vì tỷ trọng khách thuê tài sản phức tạp tăng, ngay cả khi tỷ lệ riêng trong từng loại tài sản giảm. Không dùng kết luận tổng hợp thay cho phân tích có kiểm soát về composition.

## 44. Những lỗi khiến biểu đồ Pareto dẫn tới quyết định sai

| Cách làm sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Top 20% nhóm chắc chắn gây 80% vấn đề” | 80/20 không phải định luật | Tính cumulative thực; ca này 5/10 nhóm để vượt 80% |
| Chỉ sort theo count dù mục tiêu giảm chi phí | Không đo đúng metric mục tiêu | Có Pareto count **và** cost riêng |
| Xếp theo cost/case nhưng gọi total cost | Bỏ yếu tố frequency | Total cost = incident count × unit cost hoặc actual sum |
| Lấy top 2 count làm top 2 cost | Hai danh sách khác nhau | Top 2 count cost 16,14%; top 2 cost 59,06% |
| Chọn “80% chi phí” từ hai nhóm đầu trong ca | Dữ liệu top 2 chỉ 59,06% | Top 5 cost mới 84,46% |
| Xem tổng cost 40m là số tiền tiết kiệm chắc chắn | Không biết phần avoidable và effect | Giả thuyết giảm, pilot/holdout, tính net incremental |
| Coi 400k cost/case bằng số tiền thuê refund | Agent revenue và pass-through khác cost | Ghi net platform-borne handling cost |
| Đếm ticket, retries và primary incident cùng một thứ | Sai grain, trùng sự cố | Canonical một primary/request, ticket tách riêng |
| Một request có 2 primary labels nhưng giữ tổng 12k làm mẫu số | Hai lần tính cùng booking | Quy tắc primary + lưu secondary riêng |
| Lấy 260/1000 làm payment failure rate | Tử số sai mẫu số công đoạn | 260/10.000 eligible payment attempts |
| Lấy 20% raw refunds làm return rate | Refund và vật phẩm lỗi/return là trạng thái khác | Taxonomy tình huống + đúng eligible denominator |
| Gộp refund obligations chưa đến hạn vào “không chậm” | Chưa đủ maturity | Theo due time và SLA |
| Dùng tỷ lệ lỗi giữa partner mà không chia exposure | Partner lớn có nhiều issues hơn dù rate thấp | Count và opportunity rate cùng nhau |
| Join incidents×cost lines×tickets trực tiếp rồi `SUM` | Một case bị nhân tiền nhiều lần | Aggregate cost về incident trước join |
| Dùng `COUNT(DISTINCT request_id)` để sửa `SUM(cost)` nhân | Count đúng nhưng cost vẫn sai | Chống join many-to-many |
| Thay NULL cost bằng 0 rồi gọi complete | Chi phí đến muộn gây Pareto thấp giả | `cost_status`, completeness và finance reconcile |
| So tháng này non-mature với tháng trước mature | Return và invoice late chưa đến | Same cohort age và snapshot |
| Đổi taxonomy mà không recast kỳ cũ | Category shift giả | Taxonomy version/crosswalk |
| Dùng chi phí âm không xử lý vào Pareto nonnegative | Đường cumulative có thể giảm | Policy net/gross, xử lý recovery |
| Không công bố tie cost 3m | Xếp hạng tùy code tạo ý nghĩa giả | Stable sort và ghi tie |
| Dùng cohort last month rồi gọi forecast causal | Historical pattern không là hiệu ứng chính sách | Test đúng assignment/eligibility |
| Randomize incidents đã xảy ra | Lựa chọn sau outcome gây bias | Randomize opportunity trước issue |
| Chỉ so treatment cases đã hoàn tất | Hủy/booking bị chặn là hậu treatment | ITT eligible booking requests |
| Giảm defect count bằng đổi tên thành late delivery | Metric gaming | Tổng direct cost và taxonomy QA |
| Loại những case khó khỏi nhóm đo | Selection bias, undercount harm | Gắn status pending/quarantine, báo denominator |
| Coi một case an toàn thấp cost nên bỏ qua | Risk/cần tuân thủ không thể bù bằng ROI | Safety/Trust hard priority riêng |
| Cộng net benefits của các chương trình trùng tác động | Savings double count | Total policy effect và kiểm spillover |
| Gọi kịch bản −1,06..+18,14 triệu là CI95% | Dải do giả định, không phải sampling distribution | Tách sensitivity và CI từ dữ liệu |
| Chỉ tăng mean savings nhưng không theo p95 cost | Tail risk bị che | Phân phối/quantiles và tail QA |
| Một kết quả test tốt nên rollout không giới hạn | Saturation, workload, unit cost thay đổi | Staged rollout và đo marginal impact |
| Tuyên bố chi phí giảm nhưng bookings hoàn tất cũng giảm | Mục tiêu bị đánh tráo | Guardrails conversion, fulfilment, quality |
| Lấy bảng Pareto làm “root-cause analysis” | Category là outcome được mã hóa | Điều tra cơ chế và kiểm giả thuyết |

## 45. Mẫu memo đề xuất ưu tiên dựa trên Pareto

> **Đề xuất:** Chạy điều tra nguyên nhân gốc và thiết kế pilot cho **(1) hoàn tiền toàn bộ do tài sản lỗi** và **(2) hủy vì không còn tài sản** trước khi mở rộng can thiệp trên toàn hệ thống. Giữ hàng đợi **safety/compliance** độc lập, không trì hoãn refund obligations hay an ninh khách hàng vì Pareto.  
> **Dữ liệu học tập:** Cohort tháng 10/2026 gồm **12.000 eligible booking requests**, **1.000 primary incidents**, direct handling cost **116,5 triệu VND** sau follow-up 30 ngày và lag 7 ngày (toàn bộ là **số giả định**). Payment failures đứng đầu theo count (**260**), nhưng chỉ **7,8 triệu** cost. Defect returns (**100**, **40 triệu**) và no-stock cancellation (**160**, **28,8 triệu**) cộng **68,8 triệu**, chiếm **59,06%** total cost nhưng chỉ **26%** incidents.  
> **Ngưỡng Pareto:** Count cần **5 nhóm** để vượt 80% (**83%**); cost cũng cần **5 nhóm** (**84,46%**). Không có bằng chứng cho câu khẳng định “20% nhóm đóng góp 80%” ở ca này.  
> **Giả định lợi ích:** Nếu pre-check giảm defects **25%** với cost **3 triệu**, net modeled **+7 triệu**; inventory lock giảm no-stock cancels **20%** với cost **1,5 triệu**, net modeled **+4,26 triệu**. Tổng cơ sở **+11,26 triệu**, nhưng kịch bản thận trọng **−1,06 triệu**, nên **chưa thể coi là savings realized**.  
> **Kiểm chứng:** Đưa vào thử nghiệm ở cấp eligible booking/partner-market **trước khi incident xảy ra**; giữ đối chứng, theo dõi **total direct incident cost per eligible request** và đầy đủ cost intervention, mature 30+7 ngày. Guardrails về booking conversion, chất lượng tài sản, on-time delivery, refund timeliness, partner impact.  
> **Điều kiện mở rộng:** Số liệu đối soát/taxonomy PASS, kết quả có ý nghĩa kinh doanh và bất định hợp lý, không gây harm/contamination. Finance, Operations, Product và Data cùng ký decision memo.  
> **Giới hạn:** Cost/case là mean giả định; không có variance vi mô, root cause đã chứng minh hoặc kết quả causal lift. Cần xác minh cost preventable, phân khúc và exposure trước khi quyết định chi tiền thật.

### Mẫu một câu kết luận cho bảng điều hành

**“Hai nhóm hàng hoàn vì lỗi tài sản và hủy do thiếu tồn kho đóng góp 59,06% chi phí trực tiếp trong dữ liệu minh họa; chúng là ứng viên ưu tiên điều tra và kiểm chứng, không phải nguồn tiết kiệm 59,06% đã được bảo đảm.”**
## 46. Bài tập thực hành: từ bảng Pareto đến quyết định ưu tiên

**Quy tắc:** Dùng đúng ca dữ liệu tháng 10/2026 **12.000 booking requests**, **1.000 primary incidents**, **116,5 triệu VND** chi phí trực tiếp trong 10 nhóm ở mục 7. Đọc đề trước khi xem đáp án ở mục 47. Các bài về lợi ích can thiệp dùng **giả định trong mục 25–27**, không có kết quả pilot thật.

### A. Khái niệm, scope, grain và chi phí

1. Pareto giúp trả lời câu hỏi nào và **không** tự trả lời câu hỏi nhân quả nào?
2. Tại sao nguyên lý “80/20” không được coi là điều luật bắt buộc đối với mọi bộ dữ liệu?
3. Nêu thời gian cohort, follow-up, data-as-of và grain của primary incident.
4. Có bao nhiêu requests **không** có primary incident? Tỷ lệ primary incident trên 12.000 requests là bao nhiêu?
5. Khi một request vừa giao trễ vừa hoàn tiền chậm, nên quản lý primary/secondary tags thế nào để không đếm hai lần?
6. Tỷ trọng trong **tổng số sự cố** khác tỷ lệ lỗi trên **cơ hội phát sinh** như thế nào?
7. Chi phí trực tiếp trong ca này có phải toàn bộ GBV hoặc tiền thuê hoàn cho khách không? Vì sao?
8. Một request có ba tickets và hai cost rows: tại sao join raw rồi sum có thể sai?
9. Phân biệt cost **gross**, partner reimbursement và cost **net**; với gross 500.000 và recovery 100.000 thì net bao nhiêu?
10. Vì sao cần chờ đủ follow-up 30 ngày và lag 7 ngày trước khi kết luận cost Pareto final?

### B. Đếm, xếp hạng và tính tỷ trọng lũy tích

11. Tổng số primary incidents và tổng direct cost của bảng 10 nhóm là bao nhiêu?
12. Thanh toán thất bại có bao nhiêu incident và chiếm bao nhiêu phần trăm **tổng 1.000 incidents**?
13. Giao trễ đứng thứ mấy theo count, có bao nhiêu incidents và tạo cumulative count bao nhiêu khi cộng với thanh toán?
14. Cộng **bốn nhóm đầu** theo count: tổng incidents và cumulative % là bao nhiêu?
15. Cần bao nhiêu category tối thiểu để vượt 80% **count**, và coverage tại điểm vượt?
16. Cần bao nhiêu category để đạt ít nhất 90% **count**, và cumulative % tại điểm đó?
17. Defect full return có bao nhiêu incidents, cost/case, total cost và % tổng cost?
18. No-stock cancellation có bao nhiêu incidents, cost/case, total cost và % tổng cost?
19. **Hai nhóm cost lớn nhất** cộng bao nhiêu triệu VND, chiếm bao nhiêu % tổng cost và bao nhiêu % số incidents?
20. Cumulative cost của **bốn nhóm đầu theo cost** là bao nhiêu triệu và bao nhiêu %?
21. Cần bao nhiêu nhóm để vượt 80% **cost**, cumulative cost/percentage tại điểm vượt?
22. Cần bao nhiêu nhóm để vượt 90% **cost**, cumulative cost/percentage tại điểm vượt?
23. Vì sao hai nhóm `MISSING_ACCESSORY` và `REFUND_DELAY` có thể đổi vị trí mà không đổi insight về tổng cost?
24. **Hai nhóm count lớn nhất** chiếm bao nhiêu % số incidents và bao nhiêu % cost? So với hai nhóm cost lớn nhất.
25. Đặt một câu kết luận chính xác về ca dữ liệu mà **không** nói “80% chi phí do đúng 20% category tạo”.

### C. Tỷ lệ lỗi theo exposure, phân khúc và chất lượng nguồn

26. Nếu có 10.000 payment opportunities đủ điều kiện, payment failure rate là bao nhiêu?
27. Nếu có 8.000 deliveries có SLA, late-delivery rate bằng bao nhiêu?
28. Nếu có 9.000 inventory confirmations, no-stock cancellation rate bằng bao nhiêu?
29. Nếu có 7.500 deliveries đủ return follow-up, defect full-return rate bằng bao nhiêu?
30. Nếu có 600 refund obligations đến hạn, 30 delayed refunds tương ứng bao nhiêu %? Nó có phải 30/1.000 không?
31. Nếu có 4.500 bookings có cọc, deposit dispute rate bằng bao nhiêu?
32. Nhóm partner A có 60 defects/600 deliveries, B có 40 defects/6.900; tính hai rate, cost và tỷ trọng delivery của A. Có thể kết luận A **gây ra** lỗi không?
33. Nếu cost lines hoặc final case status của nhóm defect đến muộn, xếp hạng cost có thể bị lệch hướng nào? Cần thêm kiểm nào?

### D. Kỳ vọng hiệu quả và điều kiện hòa vốn

34. Pre-check với defect baseline 100, giảm giả định 25%, cost/case 400k và cost intervention 3m: tránh kỳ vọng bao nhiêu incidents, gross/net savings?
35. Inventory lock với 160 no-stock cases, giảm giả định 20%, cost/case 180k, chi phí triển khai 1,5m: tính expected avoided, gross/net.
36. Late-delivery SLA với 220 cases, giảm giả định 15%, cost/case 50k, cost intervention 0,8m: tính gross/net.
37. Deposit ledger với 45 cases, giảm giả định 10%, cost/case 240k, cost intervention 0,5m: tính expected avoided và net. “4,5 cases” có là số incident đã quan sát không?
38. Để net > 0, pre-check và inventory lock cần tránh **tối thiểu bao nhiêu cases nguyên** mỗi phương án?
39. Vì sao late delivery tránh 16 cases mới chỉ hòa vốn, còn 17 mới dương?
40. Hai phương án lớn nhất cùng triển khai: tổng gross savings, cost triển khai và modeled net kịch bản cơ sở? Nếu giả định thận trọng/cơ sở/thuận lợi theo mục 27, kết quả tổng là bao nhiêu?
41. Nếu pre-check ngăn 25 defects nhưng 25 cases ấy có cost bình quân **100k** thay vì 400k, net savings còn bao nhiêu khi intervention cost 3m?

### E. Kiểm chứng, trách nhiệm và truyền đạt

42. Vì sao không được randomize **chỉ những incidents đã xảy ra** rồi gọi đó là test giảm sự cố? Nên randomize đối tượng nào trước treatment?
43. Đề xuất một primary metric và ít nhất ba guardrails để đánh giá policy pre-check hoặc inventory lock.
44. Liệt kê ít nhất ba lỗi dữ liệu khiến một Pareto cost bị **underestimate hoặc double count**; nêu cách khắc phục.
45. Viết một memo **120–180 từ** gồm: mục tiêu, bảng count vs cost, top 2 cost, lý do không áp 80/20 máy móc, hai phương án và lợi ích kịch bản, kiểm chứng và rủi ro an toàn.

## 47. Tự đối chiếu 45 bài tập

1. Pareto xếp **nhóm đóng góp lớn** theo metric và cumulative %, giúp xác định nơi điều tra; **không chứng minh** nhóm đứng đầu có thể ngăn được chi phí hoặc giải pháp thật gây giảm incidents.
2. 80/20 là một mẫu hình thường gặp, **không có bảo đảm phân bố**; ca này phải dùng 5/10 nhóm để vượt 80% count lẫn cost.
3. Booking requests tạo trong **[01/10/2026, 01/11/2026)** theo `Asia/Ho_Chi_Minh`; theo dõi **30×24h** mỗi request và giả định **7×24h** lag cost, snapshot không sớm hơn **08/12/2026 00:00+07**. Grain primary: tối đa **một primary issue/request**.
4. Không primary **11.000**; tỷ lệ tổng \(1.000/12.000=\boxed{8,33\%}\).
5. Một primary label đã canonicalize cho một request theo policy root-cause, lưu tag còn lại ở bảng **secondary**; không cộng cả hai vào Pareto primary.
6. \(\mathrm{ShareWithinIssues}=N_j/1.000\); \(\mathrm{ProcessErrorRate}=N_j/\text{eligible opportunities at process}\). Mẫu số khác nhau và phục vụ câu hỏi khác.
7. **Không.** Direct handling cost là khoản nền tảng chịu ròng, không tự gồm tiền thuê thu hộ/GBV. Cần hợp đồng và ledger để xử lý refund/cost trách nhiệm.
8. Join 3 tickets × 2 cost rows có thể thành **6 hàng**, nhân tiền nhiều lần; aggregate/khử trùng ở `incident_id` trước, tách ticket grain.
9. \(500.000-100.000=\boxed{400.000\ \mathrm{VND}}\); nếu cost nguồn đã net thì không trừ recovery lần nữa.
10. Defect/return, refund, shipping cost có thể đến muộn; chốt non-mature làm count và cost thấp giả, đặc biệt category có lifecycle dài.
11. **1.000** primary incidents, **116.500.000 VND** direct cost.
12. **260** cases, \(260/1.000=\boxed{26,00\%}\).
13. Hạng **2**, **220** cases; tích lũy \(260+220=\boxed{480}\) cases, **48,00%**.
14. \(260+220+160+100=\boxed{740}\), **74,00%**.
15. **5 categories**, cumul **830/1.000=83,00%**.
16. **6 categories**, cumul **900/1.000=90,00%**.
17. **100** cases, **400.000 VND/case**, cost **40 triệu VND**; cost share \(40/116,5\approx\boxed{34,33\%}\).
18. **160** cases, **180.000 VND/case**, cost **28,8 triệu**; cost share \(28,8/116,5\approx\boxed{24,72\%}\).
19. Cost \(\boxed{68,8\ \text{triệu}}\), \(68,8/116,5\approx\boxed{59,06\%}\) cost; count \((100+160)/1.000=\boxed{26,00\%}\).
20. \(40+28,8+11+10,8=\boxed{90,6\ \text{triệu}}\), \(90,6/116,5\approx\boxed{77,77\%}\).
21. **5 categories**, cumul \(\boxed{98,4\ \text{triệu}}\) và \(98,4/116,5\approx\boxed{84,46\%}\).
22. **7 categories**, cumul \(\boxed{110,3\ \text{triệu}}\), \(110,3/116,5\approx\boxed{94,68\%}\); 6 categories mới **89,87%**.
23. Hai nhóm có **cùng 3,0 triệu cost**; tie-breaker để báo cáo deterministic không chứng minh ưu tiên khác nhau. Có thể dùng `category_code` hoặc gắn tie.
24. Payment + late = **480/1.000=48,00%** incidents, cost \(7,8+11,0=18,8\) triệu, \(18,8/116,5\approx\boxed{16,14\%}\). Top 2 cost = **59,06% cost**, nhưng **26,00% incidents**.
25. Ví dụ: **“Trong ca này, 5/10 nhóm đóng góp 84,46% direct issue cost; hai nhóm lớn nhất đóng góp 59,06%, chưa thể coi là tỷ lệ cost tránh được.”**
26. \(260/10.000=\boxed{2,60\%}\), không phải 26%.
27. \(220/8.000=\boxed{2,75\%}\).
28. \(160/9.000\approx\boxed{1,78\%}\).
29. \(100/7.500\approx\boxed{1,33\%}\).
30. \(30/600=\boxed{5,00\%}\); \(30/1.000=3,00\%\) chỉ là tỷ trọng refund-delay trong các primary issues.
31. \(45/4.500=\boxed{1,00\%}\).
32. Nhóm A \(60/600=\boxed{10,00\%}\), cost \(60(400.000)=\boxed{24m}\), delivery share \(600/7500=\boxed{8\%}\). B \(40/6900\approx\boxed{0,58\%}\), cost \(40(400.000)=\boxed{16m}\). **Không** suy nhân quả; cần kiểm mix tài sản, vùng, partner procedures và reporting.
33. Missing/late costs làm **understate cost** của defect và có thể hạ thứ hạng giả; case missing cũng có thể hạ count. Kiểm cost_status, maturity, invoice lag, source completeness, refunds/credits, snapshot version, taxonomies và joins.
34. Expected avoided \(100(0,25)=\boxed{25}\); gross \(25(400.000)=\boxed{10m}\); net \(10-3=\boxed{+7m}\), **projection**.
35. Expected avoided \(160(0,20)=\boxed{32}\); gross \(32(180.000)=\boxed{5,76m}\); net \(5,76-1,5=\boxed{+4,26m}\).
36. Expected avoided \(220(0,15)=\boxed{33}\); gross \(33(50.000)=\boxed{1,65m}\); net \(1,65-0,8=\boxed{+0,85m}\).
37. Expected avoided \(45(0,10)=\boxed{4,5}\); savings \(4,5(240.000)=\boxed{1,08m}\); net \(1,08-0,5=\boxed{+0,58m}\). **4,5 là kỳ vọng**, không phải số incident nguyên đã xảy ra.
38. Defect: \(3.000.000/400.000=7,5\) → **ít nhất 8 cases**. Inventory: \(1.500.000/180.000\approx8,33\) → **ít nhất 9 cases**.
39. \(16(50.000)=\boxed{800.000}\) bằng cost can thiệp → net **0**; \(17(50.000)-800.000=\boxed{+50.000}\).
40. Base gross \(10+5,76=\boxed{15,76m}\), cost \(3+1,5=\boxed{4,50m}\), net **+11,26m**. Cautious **−1,06m**, base **+11,26m**, optimistic **+18,14m** (tất cả là scenarios).
41. \(25(100.000)-3.000.000=\boxed{-500.000\ \mathrm{VND}}\). Savings/case ở những incident tránh được có thể khác cost/case trung bình baseline.
42. Incidents đã xảy ra là outcome **hậu treatment**, không chứa booking không lỗi và không có đối chứng hợp lệ. Randomize **eligible booking requests/partners/markets trước khi có sự cố**, phù hợp spillover và quy trình thực.
43. Ví dụ primary **total direct issue cost + incremental intervention cost trên mỗi eligible booking request (ITT)**; guardrails gồm **booking acceptance/conversion, on-time delivery, refund timeliness, asset safety, partner satisfaction, complaint rate**.
44. Ví dụ (1) thiếu cost invoices đến muộn → `cost_status` + backfill; (2) cost lines join tickets nhân tiền → aggregate per incident; (3) trùng request/primary label → constraint + QA; (4) taxonomy đổi → version/crosswalk; (5) hoàn thu phí double counted → signed net ledger reconcile.
45. Memo đạt nếu nêu **12.000 requests/1.000 primary incidents/116,5m cost**, count top payment260 nhưng cost top defect40m và no-stock28,8m, 2 cost groups 59,06% cost, count và cost cần 5 nhóm vượt 80%, net modeled base top2 **+11,26m** vs cautious **−1,06m**, chi phí/risk, thử nghiệm được gán trước sự cố, cost+quality guardrails, không gọi forecast là measured savings.

## 48. Checklist trước khi công bố một biểu đồ Pareto vận hành

~~~text
MỤC TIÊU / KHÁI NIỆM
[ ] Mục tiêu là count, direct cost, time lost, severity hay incremental net benefit?
[ ] Không coi 80/20 là quy luật bắt buộc.
[ ] Có định nghĩa phần đóng góp: x_j, share, cumulative share, threshold.
[ ] Không đồng nhất nhóm lỗi phổ biến với nguyên nhân gốc.
[ ] Có hard priority cho safety/compliance nếu liên quan.

COHORT / GRAIN / MẪU SỐ
[ ] Cohort 12,000 booking requests theo [2026-10-01, 2026-11-01) +07.
[ ] Follow-up incident 30x24h và cost/ingestion lag 7x24h đã mature.
[ ] Snapshot data_as_of >= 2026-12-08 00:00+07 (giả định nguồn đủ).
[ ] 1 booking_request_id tối đa 1 primary issue; secondary tags riêng.
[ ] Không đồng nhất ticket/call/payment retries với primary incident.
[ ] 1,000 with-primary + 11,000 without-primary = 12,000 eligible.
[ ] Overall primary issue rate 1,000/12,000=8.33%.
[ ] Tỷ lệ lỗi từng process chia đúng eligible opportunity, không chia 1,000.

CHI PHÍ / RECONCILIATION
[ ] Tổng 10 nhóm là 116.5m VND net direct handling costs.
[ ] Refund pass-through, GBV, partner payout không bị coi toàn bộ là platform cost.
[ ] Gross charges, reimbursements, reversals được net đúng một lần.
[ ] Cost items dedup và aggregate về incident trước join tickets/bookings.
[ ] Không dùng COUNT(DISTINCT) như thuốc chữa SUM bị nhân do join.
[ ] Cost_status COMPLETE/ESTIMATED/PENDING rõ cho mọi case.
[ ] Actual net cost vs forecast vs opportunity cost không bị trộn.
[ ] Có pending cases, finance late invoices và restatement version.
[ ] Chi phí đơn vị tính bằng VND/case, total bằng VND/triệu VND.

COUNT PARETO
[ ] Payment 260, Late 220, No-stock 160, Defect 100, Price 90.
[ ] Count total 1,000.
[ ] Top 4 count 740 (74%); top 5 830 (83%).
[ ] 80% count threshold first crossed at 5 groups.
[ ] 90% count threshold first reached at 6 groups (900 incidents).
[ ] Payment+Late 480 incidents (48% count) but only 18.8m cost.

COST PARETO
[ ] Defect 40m, No-stock 28.8m, Late 11m, Deposit 10.8m.
[ ] Top 2 cost 68.8m / 116.5m = 59.06%.
[ ] Top 4 cost 90.6m (77.77%).
[ ] Top 5 cost 98.4m (84.46%), first crossing 80%.
[ ] 6 cost groups 89.87%, 7 groups 94.68% first cross 90%.
[ ] Cost tie 3m MISSING_ACCESSORY/REFUND_DELAY được nêu.
[ ] Sort, tie-breaker và graph secondary cumulative axis đúng.
[ ] Không nói 20% categories tạo đúng 80% ở ca này.

ACTION / BUSINESS CASE
[ ] Tìm nguyên nhân gốc theo partner/asset/market, tránh overclaim.
[ ] Đo exposure và mix trước khi gọi partner lỗi cao.
[ ] Estimate phần preventable, không lấy 100% historical cost làm savings.
[ ] Defect base: 25 prevented x400k=10m gross -3m=+7m net.
[ ] Stock base: 32 prevented x180k=5.76m gross -1.5m=+4.26m net.
[ ] Combined modeled base top2 +11.26m, cautious -1.06m.
[ ] Dải giả định KHÔNG được gọi CI 95% hoặc realized savings.
[ ] Break-even integer cases và shared intervention effects được kiểm.
[ ] Phương án có owners, feasibility và chi phí triển khai cùng horizon.

ĐO LƯỜNG / QUYẾT ĐỊNH
[ ] Gán treatment trước khi incident, không randomize cases sau hậu quả.
[ ] ITT trên eligible requests, bao gồm zero-incident requests.
[ ] Nếu cluster partner/market thì suy luận theo randomization unit.
[ ] Có power/MDE, outcome follow-up và cost maturity trước final.
[ ] Primary total direct incident cost/eligible + cost intervention.
[ ] Guardrails conversion, fulfilment, refund, safety, partner quality.
[ ] Không tối ưu bằng cách reclassify incidents hoặc từ chối khách.
[ ] Fixed final/valid sequential testing, không peeking p-value tùy ý.
[ ] Data/Finance/Operations/Product ký cùng định nghĩa metric và memo.
[ ] Staged rollout và đo Pareto mới; không ngầm coi hiệu quả tuyến tính.
~~~

## 49. Kết luận: Pareto tìm nơi đáng điều tra, kiểm chứng quyết định nơi đáng đầu tư

Trong cohort **12.000 booking requests giả định**, có **1.000 sự cố chính** thuộc 10 nhóm và **116,5 triệu VND** chi phí xử lý trực tiếp. Nếu xếp theo **count**, thanh toán thất bại đứng đầu với **260 cases** và hai nhóm nhiều nhất chiếm **48% số sự cố**. Nếu xếp theo **cost**, hoàn toàn bộ do tài sản lỗi và hủy vì thiếu tài sản đứng đầu với **40 triệu + 28,8 triệu = 68,8 triệu**, chiếm **59,06% tổng cost** dù chỉ có **260 cases =26% incidents**.

Không có quy luật “top 20% luôn chiếm 80%” trong bộ số này: cần **5 trên 10 category** mới vượt **80% count (83%)** và **80% cost (84,46%)**. Do đó, ưu tiên phải dựa trên **metric mục tiêu**, không ép kết quả vào một tỷ lệ nhớ sẵn. Cần lưu riêng các vấn đề **an toàn/tuân thủ** ngay cả khi chi phí hoặc tần suất thấp.

Business case giả định cho **kiểm định trước giao** và **khóa tồn kho** tạo net benefit mô phỏng **+11,26 triệu VND** trong kịch bản cơ sở nhưng **−1,06 triệu** trong kịch bản thận trọng. Pareto **không chứng minh** mức tiết kiệm ấy xảy ra: cần kiểm root cause, exposure, cost preventable, phương sai và triển khai **đối chứng trước khi sự cố xảy ra**, đo **total incremental cost per eligible booking request** cùng guardrails về khách/đối tác và độ hoàn chỉnh nguồn.

**Ghi nhớ:** Làm Pareto đáng tin bằng cách **chốt grain → chọn metric → chống trùng → đối soát cost → sort giảm dần → tính tỷ trọng lũy tích → so count với cost → phân tích nguyên nhân → dự phóng có giả định → kiểm chứng hiệu quả tăng thêm**. Một biểu đồ đẹp là **điểm bắt đầu của quyết định**, không phải bằng chứng cuối cùng.












