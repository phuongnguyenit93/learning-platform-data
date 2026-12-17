# Thiết lập baseline, mục tiêu và ngưỡng cần điều tra

Trong **Data Analytics**, việc tính đúng một chỉ số chưa đủ để điều hành hoạt động kinh doanh. Nếu tỷ lệ chuyển đổi tuần này là 9,4%, người quản lý còn cần biết: **9,4% có thấp bất thường so với trạng thái bình thường không?** Mục tiêu cần đạt là bao nhiêu? Và **khi nào nhóm phân tích phải điều tra**, thay vì phản ứng với mọi dao động nhỏ?

Ba thành phần hỗ trợ trả lời là:

- **Baseline (mức nền):** mức tham chiếu mô tả kết quả thường thấy trong một phạm vi và điều kiện xác định.
- **Mục tiêu (target):** mức hiệu quả tổ chức *muốn* đạt trong một thời hạn, gắn với năng lực và ưu tiên kinh doanh.
- **Ngưỡng cần điều tra (investigation threshold):** điều kiện định trước để xem xét một biến động vì nó có thể mang ý nghĩa vận hành, thống kê hoặc kinh doanh.

Ba con số này có thể khác nhau. **Thấp hơn mục tiêu chưa chắc bất thường; vượt baseline chưa chắc đã đạt mục tiêu; vượt ngưỡng cảnh báo chưa chắc chứng minh nguyên nhân.** Bài học thuộc chương **Chỉ số và KPI** này hướng dẫn thiết kế cả ba trong một kế hoạch phân tích: từ câu hỏi kinh doanh, định nghĩa phép đo, khám phá dữ liệu bằng Python hoặc R, đến đưa ra khuyến nghị có căn cứ.

> Tất cả số liệu tình huống bên dưới là **giả định phục vụ học tập**, không phải dữ liệu của một doanh nghiệp thực tế. Ngưỡng minh họa không được áp dụng nguyên xi cho hệ thống sản xuất.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích đúng vai trò của baseline, mục tiêu, ngưỡng cảnh báo và ngưỡng hành động.
2. Thiết lập baseline từ dữ liệu lịch sử có kiểm tra phạm vi, mùa vụ, quy tắc ghi nhận và độ ổn định.
3. Xác định mục tiêu KPI có định nghĩa, thời hạn, người chịu trách nhiệm, mức cải thiện và chỉ số bảo vệ.
4. Thiết kế ngưỡng điều tra dựa trên biến động tự nhiên, mức độ ảnh hưởng kinh doanh, cỡ mẫu và mức độ khẩn cấp.
5. Thực hiện phép tính minh họa bằng Python, giải thích mức chênh lệch theo **điểm phần trăm** và **phần trăm tương đối**.
6. Viết một quy tắc giám sát nêu rõ điều kiện kích hoạt, người xử lý, bước xác minh và khi nào đóng cảnh báo.

## 2. Phân biệt bốn khái niệm thường bị trộn lẫn

| Thành phần | Câu hỏi trả lời | Ví dụ với tỷ lệ chuyển đổi |
| --- | --- | --- |
| **Baseline** | “Trong điều kiện đang xét, kết quả thường ở mức nào?” | 10% lượt truy cập đủ điều kiện có giao dịch thành công trong kỳ nền. |
| **Target** | “Tổ chức muốn đạt mức nào, vào khi nào?” | Đạt ít nhất 11% vào cuối quý tới. |
| **Ngưỡng điều tra** | “Điều kiện nào khiến ta cần kiểm tra nguyên nhân?” | Tỷ lệ tuần dưới 9,5% với đủ lượt quan sát và dữ liệu hợp lệ. |
| **Ngưỡng hành động khẩn / guardrail** | “Khi nào phải ưu tiên xử lý hoặc dừng thay đổi?” | Tỷ lệ rơi qua giới hạn bất thường, hoặc lỗi thanh toán vượt mức an toàn đã phê duyệt. |

**Baseline không phải cam kết hiệu suất.** Một hệ thống có nền 10% không đồng nghĩa 10% là tốt hay đủ để đạt lợi nhuận. **Target không phải một giá trị kỳ vọng thống kê:** có thể cao hơn hẳn mức thông thường và đòi hỏi thay đổi quy trình. **Ngưỡng điều tra không phải ngưỡng kết luận:** nó chỉ đánh dấu thời điểm phải làm rõ nguyên nhân và độ tin cậy.

Ngưỡng cũng có **hướng**. Với tỷ lệ chuyển đổi hoặc tỷ lệ giao hàng đúng hẹn, giá trị **giảm** là tín hiệu xấu; với tỷ lệ lỗi hoặc chi phí xử lý một giao dịch, giá trị **tăng** mới là tín hiệu xấu. Một KPI có thể cần cả ngưỡng trên và ngưỡng dưới, ví dụ số đơn tăng đột biến nhưng hệ thống không đủ năng lực phục vụ.

### 2.1. Một chỉ số khác KPI ở đâu?

**Metric** là đại lượng được đo, như số lượt truy cập, thời gian tải trang hoặc số đơn hàng. **KPI** là metric được lựa chọn để theo dõi thành công đối với một mục tiêu cụ thể và có chủ thể chịu trách nhiệm. Một KPI tốt gắn với quyết định: nếu nó lệch khỏi mức mong muốn thì nhóm phụ trách có thể làm gì.

Ví dụ, tỷ lệ chuyển đổi có thể là KPI của nhóm sản phẩm; doanh thu thuần trên mỗi lượt, lợi nhuận đóng góp và tỷ lệ hoàn tiền là các chỉ số bảo vệ cần nhìn cùng để tránh “tăng chuyển đổi” bằng chiết khấu gây lỗ.

## 3. Thiết lập baseline có thể tái lập

### 3.1. Chốt định nghĩa đo lường trước khi lấy mức nền

Giả sử câu hỏi là: *“Tỷ lệ chuyển đổi trên website có đang xấu đi và cần điều tra không?”* Trước hết hãy ghi rõ một định nghĩa nhất quán:

\[
\text{Tỷ lệ chuyển đổi}
=\frac{\text{Số lượt truy cập hợp lệ có ít nhất một giao dịch thành công}}{\text{Tổng số lượt truy cập hợp lệ}}\times100\%.
\]

Đơn vị quan sát ở đây là **lượt truy cập**, không phải người dùng hay đơn hàng. Cần làm rõ:

- Lượt truy cập bắt đầu/kết thúc theo quy tắc nào; có loại bot, thử nghiệm nội bộ và lượt thiếu định danh không?
- Một lượt có nhiều giao dịch được tính **một** lượt chuyển đổi hay nhiều đơn?
- “Thành công” là lúc đặt hàng, thanh toán thành công hay sau khi loại đơn bị hủy?
- Ngày và tuần nghiệp vụ dùng múi giờ nào; dữ liệu có thể đến muộn bao lâu?
- Có đổi mã sự kiện, quy tắc gắn nguồn, cách đo lượt hoặc hệ thống thanh toán trong kỳ không?

Nếu mẫu số tuần sau chứa thêm nhiều khách từ kênh quảng cáo mới còn mẫu số tuần trước không có, thay đổi tỷ lệ tổng có thể chủ yếu do **cơ cấu lưu lượng**. Baseline nên đủ nhất quán để so sánh hoặc cần phân tích theo các nhóm liên quan.

### 3.2. Chọn kỳ nền theo chu kỳ kinh doanh

Các lựa chọn thường dùng gồm:

| Cách lấy nền | Thích hợp khi | Cần kiểm tra |
| --- | --- | --- |
| Trung bình/trung vị một số kỳ gần nhất | Chỉ số có hành vi ổn định, nhu cầu giám sát vận hành ngắn hạn | Độ dài cửa sổ, ngoại lệ, sự thay đổi cách đo, ngày trong tuần |
| Cùng kỳ tuần/tháng/năm trước | Có mùa vụ hoặc ngày lễ ảnh hưởng rõ | Chiến dịch và mô hình kinh doanh có còn tương đồng không? |
| Nền theo từng phân khúc | Nhóm khách/thiết bị/kênh có hành vi rất khác | Đủ mẫu cho từng nhóm và cơ cấu phân khúc có thay đổi không? |
| Nền dự báo có điều chỉnh | Có xu hướng, mùa vụ và yếu tố giải thích ổn định | Sai số dự báo ngoài mẫu, biến cố ngoài dự kiến, rò rỉ dữ liệu |
| Nền đối chứng đồng thời | Đang đánh giá thay đổi sản phẩm hoặc thử nghiệm | Tính tương đồng, cơ chế chọn nhóm và giả định nhân quả |

**Không có số kỳ cố định phù hợp cho mọi KPI.** Bốn tuần có thể đủ để minh họa phép tính, nhưng thường là ít để hiểu mùa vụ và thiết lập giới hạn kiểm soát đáng tin. Trong thực tế nên đánh giá đủ chu kỳ ngày–tuần–tháng, biến động lịch sử, lượng mẫu và thay đổi vận hành trước khi khóa baseline.

Với KPI là **tỷ lệ**, cách gộp an toàn khi cùng định nghĩa là:

\[
\text{Baseline gộp}
=\frac{\sum_t \text{số lượt chuyển đổi}_t}
{\sum_t \text{số lượt hợp lệ}_t}.
\]

Đừng lấy trung bình đơn giản các tỷ lệ tuần có lượng truy cập rất khác nhau, trừ khi mục tiêu thực sự là **trung bình của tỷ lệ mỗi tuần** và đã giải thích rõ trọng số. Với chỉ số **doanh thu trên đơn hàng**, cần gộp đúng tổng doanh thu và tổng số đơn; với **độ trễ p95**, không thể lấy trung bình các p95 từng ngày rồi coi là p95 toàn kỳ.

### 3.3. Kiểm tra xem baseline có đáng tin

Trước khi công bố “baseline = 10%”, nên trả lời:

1. **Độ đầy đủ:** có thiếu bản ghi, lịch đồng bộ hay sự cố công cụ theo dõi không?
2. **Độ ổn định:** chỉ số có xu hướng tăng/giảm rõ hoặc phân phối theo ngày trong tuần khác biệt không?
3. **Tác động bất thường:** đợt khuyến mại, outage, thay đổi giá hoặc chiến dịch có làm một kỳ khó đại diện không?
4. **Khác biệt cơ cấu:** tỷ lệ khách mới, khu vực, thiết bị hoặc kênh có đổi mạnh không?
5. **Tính tái lập:** có lưu câu truy vấn, bộ lọc, phiên bản định nghĩa, ngày trích xuất và người phụ trách không?

Nếu quy trình mới vừa thay đổi hoàn toàn cách đo hoặc sản phẩm, baseline cũ có thể không còn áp dụng. Hãy lập **baseline mới** với ngày hiệu lực rõ ràng và giữ dấu vết lịch sử; không âm thầm thay mốc nền trên báo cáo cũ khiến mọi chênh lệch bị diễn giải lại.

## 4. Đặt mục tiêu KPI dựa trên giá trị kinh doanh và khả năng thực hiện

Một mục tiêu “tăng chuyển đổi” quá chung chung. Hãy viết theo cấu trúc:

> Tăng **tỷ lệ lượt truy cập hợp lệ có giao dịch thành công** từ **baseline 10%** lên **ít nhất 11%** trong **quý tới**, trên **phạm vi website đã định nghĩa**, do **nhóm sản phẩm phối hợp vận hành thanh toán** chịu trách nhiệm, đồng thời giữ **tỷ lệ lỗi thanh toán và tỷ lệ hoàn tiền** dưới các ngưỡng an toàn đã thống nhất.

### 4.1. Chuyển mục tiêu thành khoảng cách cần lấp

Với baseline 10% và target 11%:

- **Mức tăng tuyệt đối:** \(11\%-10\%=+1\) **điểm phần trăm** (percentage point, pp).
- **Mức tăng tương đối:** \((11\%-10\%)/10\%=+10\%\).
- Nếu lưu lượng giữ nguyên **40.000 lượt đủ điều kiện**, đạt 11% tương ứng khoảng **4.400 lượt chuyển đổi** thay vì **4.000 lượt** ở mức 10%, tức thêm **400 lượt trong cùng điều kiện giả định**.

400 là **phép tính kịch bản**, chưa phải dự báo doanh thu hoặc hiệu quả nhân quả: lưu lượng, giá trị đơn, chiết khấu, hoàn tiền và thành phần khách hàng có thể thay đổi.

### 4.2. Kiểm tra tính khả thi và mức độ ưu tiên

Mục tiêu cần được thương lượng với người sở hữu nghiệp vụ và cân đối:

- **Năng lực thay đổi:** có giải pháp sản phẩm, chiến dịch, nguồn lực và thời gian thực thi không?
- **Ý nghĩa kinh tế:** quy mô tăng dự kiến có bù chi phí triển khai, vận hành và rủi ro không?
- **Tốc độ đạt mục tiêu:** có các mốc trung gian khả thi hay chỉ một con số cuối kỳ?
- **Tác dụng phụ:** tỷ lệ chuyển đổi có thể tăng nhưng tỷ lệ hoàn tiền, gian lận, chi phí hỗ trợ hoặc lãi gộp xấu đi.
- **Độ chắc của baseline:** nếu mức nền biến động mạnh hoặc vừa đổi định nghĩa, đặt mục tiêu quá chính xác có thể gây hiểu nhầm.

Đối với chỉ số càng **thấp càng tốt** (ví dụ tỷ lệ thanh toán lỗi), mục tiêu có thể là giảm từ 1,0% xuống tối đa 0,8%. Phải ghi rõ hướng so sánh (**≥, ≤**) và khoảng thời gian áp dụng.

### 4.3. Phân biệt mức mục tiêu và kỳ vọng không can thiệp

Target 11% là **đích quản trị**; baseline 10% là **trạng thái tham chiếu**. Nếu cần biết thay đổi sản phẩm có *gây ra* mức tăng hay không, phải có thiết kế phù hợp như A/B test ngẫu nhiên hoặc phương pháp nhân quả quan sát với giả định được kiểm tra. Việc đạt 11% sau triển khai **không tự chứng minh** tác động là +1 pp, vì mùa vụ và cơ cấu khách có thể đổi.

## 5. Thiết lập ngưỡng cần điều tra: tránh bỏ sót và báo động giả

Ngưỡng cần điều tra nên kết hợp **mức biến động đo được**, **sai số/biến động thông thường**, **tác động kinh doanh** và **chi phí phản ứng**. Một hệ thống cảnh báo quá nhạy khiến nhóm vận hành mệt mỏi; quá lỏng khiến lỗi nghiêm trọng bị bỏ qua.

### 5.1. Ba cấp độ giám sát

| Cấp độ | Ý nghĩa | Ví dụ hành động |
| --- | --- | --- |
| **Bình thường** | KPI còn trong phạm vi theo dõi đã định nghĩa; dữ liệu hợp lệ. | Cập nhật dashboard theo lịch. |
| **Cần xem xét** | Có dấu hiệu lệch nền, hụt mục tiêu đáng kể hoặc xuất hiện xu hướng xấu cần kiểm tra. | Xác minh dữ liệu, phân tích theo kênh/thiết bị, ghi nhận sự kiện kinh doanh và chủ trì kiểm tra. |
| **Ưu tiên điều tra/khẩn cấp** | Có tín hiệu lớn, kéo dài hoặc vượt giới hạn rủi ro được phê duyệt. | Mở sự cố hoặc chuyển người chịu trách nhiệm, xem xét biện pháp giảm thiểu theo quy trình vận hành. |

Một KPI có thể kích hoạt theo **nhiều quy tắc độc lập**:

- **Ngưỡng tuyệt đối:** “tỷ lệ lỗi thanh toán vượt 2% trong 15 phút” khi dữ liệu đủ và đồng bộ.
- **Ngưỡng so với baseline:** “tỷ lệ chuyển đổi tuần thấp hơn nền 0,5 pp”.
- **Ngưỡng thống kê:** “tỷ lệ vượt giới hạn kiểm soát tính từ biến động của quá trình ổn định”.
- **Ngưỡng liên tiếp:** “ba kỳ liên tục thấp hơn đường tham chiếu”, với quy tắc đã định trước.
- **Ngưỡng bảo vệ kinh doanh:** “doanh thu thực nhận giảm quá mức thiệt hại cho phép”, kể cả khi KPI chính chưa vượt ngưỡng thống kê.

Các điều kiện này không nhất thiết phải trùng nhau. Một tổ chức có thể chọn ngưỡng kinh doanh để **xem xét sớm**, và ngưỡng thống kê để **ưu tiên điều tra**. Cũng có lỗi nghiêm trọng cần xử lý ngay không phụ thuộc tỷ lệ chuyển đổi, chẳng hạn khách không thể thanh toán hoặc hệ thống thất thoát dữ liệu.

### 5.2. Cỡ mẫu ảnh hưởng trực tiếp đến tín hiệu

Giả sử trong trạng thái ổn định, mỗi lượt đủ điều kiện độc lập có xác suất chuyển đổi gần như nhau \(p_0=0{,}10\). Với \(n\) lượt, sai số chuẩn **xấp xỉ** của tỷ lệ quan sát là:

\[
\mathrm{SE}(\hat p)\approx
\sqrt{\frac{p_0(1-p_0)}{n}}.
\]

Đây là giả định nhị thức đơn giản dùng để **minh họa**. Nếu nhiều lượt thuộc cùng một người dùng, tỷ lệ khác nhau theo kênh hoặc có biến động theo thời gian, công thức có thể **đánh giá thấp độ bất định**.

Với \(n=10.000\):

\[
\mathrm{SE}\approx
\sqrt{\frac{0{,}10\times0{,}90}{10.000}}
=0{,}003=0{,}3\text{ pp}.
\]

Giới hạn **3 lần sai số chuẩn** quanh baseline 10% tương ứng:

\[
10\%\pm3\times0{,}3\text{ pp}
= [9{,}1\%;\,10{,}9\%].
\]

Nếu cỡ mẫu chỉ 1.000, sai số chuẩn xấp xỉ **0,95 pp**, giới hạn ba sai số chuẩn khoảng **7,15%–12,85%**; cùng một biến động sẽ ít bất thường hơn khi mẫu nhỏ. Vì vậy, ngưỡng cố định không xét mẫu số dễ báo động sai.

Các giới hạn trên là cách **minh họa ý tưởng biểu đồ kiểm soát tỷ lệ (p-chart)**, không phải ngưỡng chuẩn áp dụng cho mọi quy trình. Để dùng thực tế cần đủ giai đoạn nền ổn định, kiểm tra biến động quá mức (overdispersion), sự phụ thuộc giữa các lượt, cách lấy mẫu, tính mùa vụ và việc liên tục nhìn nhiều cửa sổ. Một “vượt ba sigma” là **tín hiệu kiểm tra**, không tự chứng minh tác động nhân quả hoặc xác suất một giả thuyết là đúng.

### 5.3. Định nghĩa ngưỡng bằng một quy tắc vận hành hoàn chỉnh

Ví dụ **quy ước minh họa** cho tỷ lệ chuyển đổi tuần:

- **Đo lường:** tỷ lệ chuyển đổi của **7 ngày đã chốt**, theo múi giờ nghiệp vụ, từ ít nhất **10.000 lượt hợp lệ** sau khi đủ thời gian ghi nhận giao dịch.
- **Cần xem xét:** thấp hơn **9,5%** (thấp hơn baseline 10% ít nhất 0,5 pp); kiểm tra dữ liệu và phân khúc vào kỳ rà soát kế tiếp.
- **Ưu tiên điều tra:** thấp hơn **giới hạn 3 SE phía dưới**, với \(p_0=10\%\) và mẫu số thực tế của kỳ. Tại \(n=10.000\), giới hạn bằng **9,1%**.
- **Chất lượng dữ liệu:** nếu thiếu mẫu, chưa chốt cửa sổ quy đổi hoặc phát hiện sai sự kiện đo, đánh dấu **“chưa đủ điều kiện đánh giá”**, không tô xanh vì KPI trông đẹp.
- **Chỉ số bảo vệ:** lỗi thanh toán hay sự cố bảo mật nghiêm trọng kích hoạt quy trình riêng **kể cả khi tỷ lệ chuyển đổi nằm trong khoảng bình thường**.

Ở đây 9,5% là **ngưỡng nghiệp vụ được chọn để xem xét sớm**, còn 9,1% minh họa **giới hạn kiểm soát từ giả định thống kê**; cả hai phải được hiệu chỉnh bằng dữ liệu thật, khả năng chịu rủi ro và độ trễ xử lý. Quy tắc cần nêu rõ **dưới** hay **bằng hoặc dưới** ngưỡng; trong bài này dùng phép so sánh **nhỏ hơn** (<).

## 6. Tình huống thực hành: từ baseline 10% đến cảnh báo theo tuần

Một website theo dõi tỷ lệ lượt truy cập có giao dịch thành công. Nhóm phân tích có bốn tuần dùng làm **mức nền thử nghiệm** và hai tuần tiếp theo cần giám sát. Mỗi tuần chứa 10.000 lượt hợp lệ, cùng quy tắc ghi nhận trong tình huống giả định.

| Kỳ | Lượt hợp lệ | Lượt chuyển đổi | Tỷ lệ | Vai trò |
| --- | ---: | ---: | ---: | --- |
| Tuần 1 | 10.000 | 980 | 9,8% | Baseline lịch sử |
| Tuần 2 | 10.000 | 1.020 | 10,2% | Baseline lịch sử |
| Tuần 3 | 10.000 | 1.010 | 10,1% | Baseline lịch sử |
| Tuần 4 | 10.000 | 990 | 9,9% | Baseline lịch sử |
| **Tổng tuần 1–4** | **40.000** | **4.000** | **10,0%** | **Baseline gộp** |
| Tuần 5 | 10.000 | 940 | 9,4% | Theo dõi |
| Tuần 6 | 10.000 | 880 | 8,8% | Theo dõi |

### 6.1. Tính chênh lệch so với baseline và target

Với **baseline = 10%**, **target = 11%**:

| Kỳ | Tỷ lệ thực tế | So với baseline | So với target | Phân loại minh họa |
| --- | ---: | ---: | ---: | --- |
| Tuần 5 | 9,4% | −0,6 pp | −1,6 pp | **Cần xem xét**: dưới 9,5%, nhưng chưa dưới 9,1%. |
| Tuần 6 | 8,8% | −1,2 pp | −2,2 pp | **Ưu tiên điều tra**: dưới giới hạn 9,1% tại 10.000 lượt. |

Đối với Tuần 6, chênh lệch tương đối so baseline là:

\[
\frac{8{,}8\%-10\%}{10\%}=-12\%.
\]

Như vậy, **giảm 1,2 điểm phần trăm** và **giảm 12% tương đối** mô tả cùng một thay đổi theo hai thang đo. Nếu chỉ tính khoảng cách với mục tiêu 11% và bỏ qua baseline, người quản lý khó phân biệt **khoảng cách cần cải thiện thông thường** với **tín hiệu suy giảm bất thường**.

Khi tính theo baseline và cùng mẫu số 10.000, mức 10% tương ứng 1.000 lượt chuyển đổi; Tuần 6 có 880 lượt, tức **ít hơn 120 lượt so với mức nền giả định**. Đây là chênh lệch quan sát với **tham chiếu số học**, không phải 120 khách chắc chắn đã “mất vì lỗi giao diện”.

### 6.2. Từ cảnh báo đến câu hỏi phân tích

Tín hiệu Tuần 6 cần dẫn tới chuỗi kiểm tra có thứ tự:

1. **Xác minh phép đo:** có thiếu sự kiện giao dịch, thay đổi định nghĩa phiên, trùng/mất lượt, chậm đồng bộ hoặc thiếu cửa sổ quy đổi không?
2. **Xác minh thời gian:** số liệu đã chốt chưa; kỳ có đủ bảy ngày và đúng múi giờ không; có ngày lễ hoặc sự cố đúng thời gian giảm?
3. **Phân rã theo nhóm:** tỷ lệ và tỷ trọng của khách mới/quay lại, thiết bị, kênh, khu vực và phiên bản ứng dụng có thay đổi không?
4. **Đối chiếu chỉ số liên quan:** số lỗi thanh toán, tốc độ tải, số lượt vào bước thanh toán, giá, chương trình khuyến mại, hoàn tiền, doanh thu trên lượt.
5. **Kiểm tra giả thuyết:** lập các lời giải thích cạnh tranh, ưu tiên theo bằng chứng và ảnh hưởng thực tế; thiết kế thử nghiệm hoặc kiểm tra nhân quả nếu cần đánh giá một thay đổi sản phẩm.
6. **Ra quyết định có điều kiện:** khắc phục vấn đề đo nếu tìm thấy lỗi dữ liệu; xử lý sự cố nếu ảnh hưởng đã được xác thực; theo dõi lại KPI sau hành động.

Một ngưỡng kích hoạt điều tra **không chỉ ra nhóm nguyên nhân**. Nếu Tuần 6 có tỷ trọng khách mới lớn hơn đáng kể, tỷ lệ tổng có thể giảm dù hiệu suất từng phân khúc không giảm. Nếu hệ thống vừa thay mã sự kiện thanh toán, mức giảm cũng có thể là **ảo giác đo lường**. Vì thế không nên lập tức kết luận “thay giao diện làm mất 120 đơn”.

### 6.3. Kiểm tra tính toán bằng Python

Mã sau dựng lại **dữ liệu giả định trong bảng**, tính baseline có trọng số theo số lượt, target và quy tắc cảnh báo đã nêu. Không cần truy cập dữ liệu thật để chạy phần minh họa.

~~~python
import pandas as pd
from math import sqrt

data = pd.DataFrame(
    [
        (1, 10000, 980),
        (2, 10000, 1020),
        (3, 10000, 1010),
        (4, 10000, 990),
        (5, 10000, 940),
        (6, 10000, 880),
    ],
    columns=["tuan", "luot_hop_le", "luot_chuyen_doi"],
)

assert (data["luot_hop_le"] > 0).all()
assert (data["luot_chuyen_doi"] >= 0).all()
assert (data["luot_chuyen_doi"] <= data["luot_hop_le"]).all()
assert data["tuan"].is_unique

nen = data.loc[data["tuan"].between(1, 4)]
p0 = nen["luot_chuyen_doi"].sum() / nen["luot_hop_le"].sum()
target = 0.11
nguong_xem_xet = 0.095  # Quy ước minh họa theo nghiệp vụ

print(f"Baseline: {p0:.1%}")  # 10.0%
print(f"Target: {target:.1%}")  # 11.0%

for row in data.loc[data["tuan"] >= 5].itertuples(index=False):
    n = row.luot_hop_le
    observed = row.luot_chuyen_doi / n
    lower_3se = max(0.0, p0 - 3 * sqrt(p0 * (1 - p0) / n))

    if n < 10000:
        status = "Chua du dieu kien danh gia"
    elif observed < lower_3se:
        status = "Uu tien dieu tra"
    elif observed < nguong_xem_xet:
        status = "Can xem xet"
    else:
        status = "Theo doi binh thuong"

    print(
        f"Tuan {row.tuan}: {observed:.1%}; "
        f"gioi han 3SE {lower_3se:.1%}; "
        f"so baseline {(observed - p0) * 100:+.1f} pp; {status}"
    )

# Tuan 5: 9.4%; gioi han 3SE 9.1%; so baseline -0.6 pp; Can xem xet
# Tuan 6: 8.8%; gioi han 3SE 9.1%; so baseline -1.2 pp; Uu tien dieu tra
~~~

Mã dùng giả định rất đơn giản và số lượt mỗi tuần như nhau. Trong hệ thống thật, phải đánh giá **tính ổn định của baseline**, chất lượng dữ liệu và sự phụ thuộc giữa các quan sát trước khi dùng giới hạn. Nếu lượng mẫu thay đổi theo tuần, giới hạn thống kê phải tính theo \(n\) của **chính tuần đó**. Nếu cần phát cảnh báo với cửa sổ trượt liên tục, phải xét thêm sự chồng lấn giữa các cửa sổ và tỷ lệ báo động giả theo thời gian.

## 7. Điều chỉnh cách đặt ngưỡng theo loại KPI

Một quy tắc tốt cho tỷ lệ chuyển đổi chưa chắc phù hợp với doanh thu, độ trễ hay số khiếu nại. Hãy dựa vào bản chất dữ liệu:

| Loại KPI | Ví dụ | Cách đánh giá đáng cân nhắc | Điều phải tránh |
| --- | --- | --- | --- |
| **Tỷ lệ / proportion** | Tỷ lệ chuyển đổi, tỷ lệ lỗi trên giao dịch | Tử số/mẫu số, cỡ mẫu, giới hạn tỷ lệ phù hợp, phân khúc | So sánh tỷ lệ khi mẫu số ít hoặc định nghĩa thay đổi |
| **Số đếm** | Số lỗi, số yêu cầu hỗ trợ trong giờ | Xét thời gian phơi nhiễm, lưu lượng, quy luật số đếm và mùa vụ | So số lỗi thô khi lưu lượng tăng gấp đôi |
| **Giá trị tiền / lượng liên tục** | Doanh thu/ngày, chi phí/đơn | Xu hướng, ngày trong tuần, trung vị, phân vị, biến động và chi phí tổn thất | Coi mọi giá trị khác trung bình là bất thường |
| **Phân vị** | Thời gian xử lý p95 | Tính từ quan sát gốc; xem phân phối, mẫu, độ ổn định | Lấy trung bình các giá trị p95 rồi nhận là p95 toàn kỳ |
| **Chỉ số có mùa vụ** | Lượt thuê, nhu cầu, doanh thu dịp lễ | Nền theo cùng mùa hoặc dự báo có ngày lễ, xu hướng | So tháng cao điểm với tháng thấp điểm mà không điều chỉnh |
| **Chỉ số an toàn/chất lượng** | Tỷ lệ thanh toán thất bại, lỗi nghiêm trọng | Ngưỡng rủi ro kinh doanh, tín hiệu hệ thống và quy tắc xử lý riêng | Đợi chỉ số chung xuống thấp mới xử lý một sự cố nghiêm trọng |

Với dữ liệu có xu hướng tăng/giảm dài hạn, dùng một đường baseline phẳng có thể báo động giả hoặc che giấu suy giảm thật. Với dữ liệu quá nhiều ngoại lệ, trung vị và khoảng phân vị có thể mô tả mức điển hình tốt hơn trung bình, nhưng vẫn cần quy tắc xác định ngoại lệ và lý do dùng phương pháp. Không bỏ những tuần “xấu” khỏi baseline chỉ vì chúng làm đường nền kém đẹp; chỉ loại khi có lý do đo lường hoặc nghiệp vụ được ghi nhận minh bạch.

### 7.1. Kiểm định và cảnh báo lặp lại không giống nhau

Một phép kiểm định giả thuyết ở mức ý nghĩa 5% trên **một** lần so sánh có cách diễn giải khác việc quét hàng chục KPI, phân khúc và cửa sổ thời gian mỗi ngày. Càng nhiều lần nhìn, khả năng gặp ít nhất một cảnh báo do dao động ngẫu nhiên càng tăng. Cần chọn quy tắc theo mục đích: điều khiển quy trình, giám sát rủi ro, phát hiện điểm gãy hoặc ước lượng hiệu quả thử nghiệm. Với hệ thống quan trọng, cân nhắc phương pháp kiểm soát thống kê quá trình hoặc phương pháp giám sát chuỗi thời gian chuyên biệt, được hiệu chỉnh và đánh giá trên dữ liệu giữ lại.

Vì vậy, không được dùng “đã vượt ngưỡng” đồng nghĩa với “p-value nhỏ”, “chắc chắn do bản phát hành” hay “phải hoàn tác ngay”.

## 8. Viết quy tắc giám sát thành một hợp đồng vận hành

Mỗi KPI quan trọng nên có một **metric specification** và một **runbook** ngắn. Mẫu sau có thể dùng khi lập kế hoạch phân tích hoặc triển khai dashboard:

| Thành phần cần ghi | Câu trả lời phải có |
| --- | --- |
| **Tên và chủ sở hữu KPI** | Ai chịu trách nhiệm về định nghĩa, ai phản hồi cảnh báo? |
| **Ý nghĩa kinh doanh** | KPI liên quan đến doanh thu, trải nghiệm, chi phí hoặc rủi ro nào? |
| **Công thức, đơn vị, chiều tốt** | Tử số, mẫu số, đơn vị quan sát, cách gộp, tăng hay giảm là tốt? |
| **Nguồn và tính hợp lệ dữ liệu** | Bảng/sự kiện nào; quy tắc loại trừ; quyền truy cập; kiểm tra trùng và thiếu? |
| **Baseline và thời hạn hiệu lực** | Lấy từ kỳ nào, phương pháp gộp gì, có yếu tố mùa vụ không, khi nào cần đánh giá lại? |
| **Target** | Mức muốn đạt, hạn đạt, tác động kinh tế kỳ vọng, người sở hữu và guardrail nào? |
| **Ngưỡng và điều kiện kích hoạt** | Cửa sổ 7 ngày hay 15 phút; số quan sát tối thiểu; phép so sánh < hay ≤; một hay nhiều kỳ? |
| **Chất lượng dữ liệu trước khi đánh giá** | Phải chốt dữ liệu trong bao lâu; khi thiếu dữ liệu báo “không đánh giá” hay lỗi hệ thống? |
| **Phản ứng theo cấp độ** | Ai nhận cảnh báo, kiểm tra gì trước, khi nào chuyển cấp, khi nào đóng? |
| **Đánh giá và cập nhật** | Tần suất rà soát cảnh báo giả/bỏ sót, ai duyệt đổi ngưỡng, có ghi phiên bản? |

Với tình huống ở mục 6, có thể viết một quy tắc thực thi như sau:

> **KPI:** Tỷ lệ lượt truy cập hợp lệ có giao dịch thành công. **Kỳ giám sát:** tuần nghiệp vụ bảy ngày đã đủ thời gian ghi nhận, tối thiểu 10.000 lượt. **Baseline minh họa:** 10% từ bốn tuần nền; **target:** ít nhất 11% vào cuối quý. **Cần xem xét:** dưới 9,5%; **ưu tiên điều tra:** dưới giới hạn \(p_0-3\sqrt{p_0(1-p_0)/n}\), tương ứng 9,1% nếu \(n=10.000\). **Xử lý:** nhóm phân tích xác minh định nghĩa và dữ liệu, phân rã theo kênh/thiết bị, đối chiếu sự kiện thay đổi; người phụ trách sản phẩm quyết định can thiệp dựa trên kết quả kiểm tra và chỉ số bảo vệ.

Quy tắc này vẫn cần được **hiệu chỉnh trên dữ liệu thực**, nhất là giả định ổn định, mức rủi ro chấp nhận được và độ trễ đo lường. Khi thay đổi định nghĩa KPI hoặc thời hạn khóa dữ liệu, phải cập nhật **phiên bản quy tắc** và ghi rõ ngày hiệu lực.

## 9. Những ngộ nhận phổ biến

1. **“Chưa đạt target là hệ thống gặp sự cố.”** Không đúng: target là đích cải thiện; có thể cao hơn mức vận hành bình thường trong nhiều kỳ.
2. **“Cao hơn baseline nghĩa là thử nghiệm thành công.”** Không đủ: cải thiện có thể do mùa vụ, tiếp thị hoặc thay đổi cơ cấu khách. Đánh giá nhân quả cần thiết kế phù hợp.
3. **“Baseline là một giá trị mãi mãi.”** Không đúng: khi quy trình, định nghĩa, mùa vụ hoặc sản phẩm thay đổi, cần rà soát và công bố phiên bản baseline mới.
4. **“Một ngưỡng duy nhất cho mọi lượng mẫu.”** Dễ sai với KPI dạng tỷ lệ hoặc số đếm; cần xét mẫu số, tần suất và độ biến động.
5. **“Có thể trung bình mọi tỷ lệ thành một tỷ lệ tổng.”** Chỉ đúng trong trường hợp được định nghĩa rõ; tỷ lệ gộp từ các nhóm có quy mô khác nhau cần gộp đúng tử số và mẫu số.
6. **“Cảnh báo chứng minh nguyên nhân.”** Cảnh báo chỉ là tín hiệu: phải xác minh dữ liệu, bối cảnh, biến gây nhiễu và giả thuyết.
7. **“Chỉ cần nhìn KPI chính.”** Tối ưu chuyển đổi mà bỏ qua gian lận, hoàn tiền, lợi nhuận hoặc lỗi thanh toán có thể làm kết quả kinh doanh xấu hơn.

## 10. Bài tập vận dụng

**Đề bài:** Sử dụng **đúng dữ liệu giả định ở mục 6**; giả sử quy tắc đo và chất lượng dữ liệu nhất quán, mỗi tuần có 10.000 lượt. Trả lời trước khi xem phần tự đối chiếu.

1. Tính baseline gộp từ Tuần 1–4. Vì sao lấy **tổng số lượt chuyển đổi chia tổng lượt** là cách định nghĩa thích hợp cho tỷ lệ gộp?
2. Target 11% cao hơn baseline bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối? Nếu kỳ mục tiêu có 40.000 lượt đủ điều kiện, cần bao nhiêu lượt chuyển đổi để đạt đúng 11%?
3. Tính chênh lệch so với baseline và target cho Tuần 5, Tuần 6. Phân loại theo quy tắc **dưới 9,5% là cần xem xét**, **dưới 9,1% là ưu tiên điều tra** khi \(n=10.000\).
4. Viết hai giả thuyết **khác nhau** có thể giải thích Tuần 6 giảm, và nêu dữ liệu cần kiểm tra để phân biệt chúng.
5. Tại sao một tuần chỉ có 1.000 lượt và tỷ lệ 9,0% chưa nên áp dụng máy móc ngưỡng thống kê 9,1% tính cho 10.000 lượt?
6. Viết một thông báo điều tra tối đa ba câu gồm **số liệu quan sát**, **giới hạn kết luận** và **hành động tiếp theo**.

### Tự đối chiếu

1. \( (980+1.020+1.010+990)/(4\times10.000)=4.000/40.000=\mathbf{10\%}\). Gộp tử và mẫu giữ đúng trọng số lượt truy cập; trường hợp bốn tuần có mẫu bằng nhau, trung bình bốn tỷ lệ cũng bằng 10% nhưng chỉ là sự trùng hợp do trọng số bằng nhau.
2. \(11\%-10\%=\mathbf{1\ pp}\); \((11-10)/10=\mathbf{10\%}\) tương đối. Với 40.000 lượt, target 11% đòi hỏi **4.400 lượt chuyển đổi**; chỉ số này không phải dự báo doanh thu.
3. Tuần 5: **9,4%**, thấp hơn baseline **0,6 pp**, thấp hơn target **1,6 pp** → **Cần xem xét**. Tuần 6: **8,8%**, thấp hơn baseline **1,2 pp**, thấp hơn target **2,2 pp** → **Ưu tiên điều tra**.
4. Ví dụ: thay đổi cơ cấu khách mới/quay lại → kiểm tra tỷ lệ và số lượt theo nhóm; lỗi phát sự kiện thanh toán → đối chiếu sự kiện phân tích với log giao dịch; sự cố sản phẩm → kiểm tra log lỗi, thời gian tải và lịch phát hành. Cần phân biệt **giả thuyết** với **kết luận đã được chứng minh**.
5. Sai số chuẩn phụ thuộc \(n\). Khi \(n=1.000\), \(SE\approx0,95\) pp, giới hạn dưới ba SE khoảng **7,15%** theo giả định nhị thức, thấp hơn 9,1%. Theo quy tắc minh họa, kỳ không đạt mẫu tối thiểu 10.000 còn phải đánh dấu **“chưa đủ điều kiện đánh giá”** thay vì tô xanh hoặc đỏ tùy tiện.
6. Ví dụ: “Tỷ lệ chuyển đổi Tuần 6 là **8,8%**, thấp hơn baseline **1,2 pp** và dưới ngưỡng điều tra ưu tiên minh họa **9,1%**. Đây là tín hiệu cần xác minh, chưa chứng minh nguyên nhân giảm hoặc số đơn mất do thay đổi sản phẩm. Nhóm phân tích cần đối chiếu dữ liệu thanh toán, phân rã khách/kênh và rà soát thay đổi vận hành trước khi đề xuất biện pháp.”

## Ghi nhớ

**Baseline** mô tả mức tham chiếu có điều kiện; **target** là đích kinh doanh có thời hạn; **ngưỡng cần điều tra** là tín hiệu gọi hành động kiểm tra theo quy tắc đã thống nhất. Thiết kế ba thành phần tốt đòi hỏi định nghĩa KPI có thể tái lập, dữ liệu nền đủ tin cậy, hiểu biết nghiệp vụ, đánh giá biến động và cỡ mẫu, cùng quy trình phản hồi minh bạch. Kết quả giám sát chỉ trở thành **khuyến nghị có căn cứ** khi người phân tích tách rõ **điều đã quan sát**, **điều chưa biết** và **quyết định cần kiểm chứng**.
