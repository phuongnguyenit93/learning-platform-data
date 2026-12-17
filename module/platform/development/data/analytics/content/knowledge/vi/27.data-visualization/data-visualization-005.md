# Thiết kế trục, thang đo, đơn vị và baseline phù hợp

Một biểu đồ có thể hiển thị số liệu **hoàn toàn đúng** nhưng tạo ra một kết luận **không đúng mức độ**. Cùng chênh lệch tỷ lệ hoàn tất giữa hai kênh từ **11,05% lên 13,97%**, cột bắt đầu tại 0% cho thấy hai mức khá gần nhau, nhưng nếu cắt đáy cột tại 10% thì cột thứ hai có thể trông cao gần **ba lần** cột thứ nhất. Tương tự, đường xu hướng dùng trục tung 11%–14% sẽ trông dốc hơn nhiều so với đường dùng trục 0%–16%, dù dữ liệu không thay đổi.

Trong **DATA_ANALYTICS**, thiết kế trực quan hóa không chỉ là lựa chọn màu và loại biểu đồ. Người phân tích phải chốt **đơn vị**, **mẫu số**, **mốc bắt đầu của trục**, **thang tuyến tính hay log**, **phạm vi hiển thị**, **kỳ gốc (baseline)** và **đường tham chiếu** trước khi kể câu chuyện bằng dữ liệu. Thiếu một trong những yếu tố đó, thông điệp về tăng trưởng, chênh lệch hay việc đạt mục tiêu có thể bị hiểu sai.

Bài thuộc chương **Trực quan hóa dữ liệu**. Nội dung hướng dẫn thiết kế các trục có ý nghĩa, chọn thang đo phù hợp với câu hỏi, phân biệt **điểm phần trăm và phần trăm tương đối**, phân biệt **zero baseline trên trục** với **baseline lịch sử/đối chứng**, chuẩn hóa chỉ số khi cần, và dùng **Python/pandas/Matplotlib** dựng biểu đồ có thể tái lập. Ví dụ và bài tập nối trực quan hóa với kiểm tra dữ liệu, suy luận thống kê, chất lượng phân tích và khuyến nghị kinh doanh.

> **Dữ liệu học tập:** toàn bộ số lượng người dùng, chuyển đổi, mốc lịch sử, mục tiêu và chỉ số tăng trưởng trong bài là **giả định**, không phải dữ liệu doanh nghiệp thực. Các ví dụ riêng về trung bình có trọng số, log scale, chỉ số gốc 100 và hiệu ứng cơ cấu được ghi rõ là **tình huống độc lập**, không cộng số liệu vào bảng chính.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **đại lượng cần đo**, đối tượng, tử số, mẫu số, grain, cửa sổ thời gian và **đơn vị hiển thị** trước khi dựng trục.
2. Giải thích mốc **0 của trục giá trị** khác với **baseline kỳ trước, nhóm đối chứng, benchmark hay target**.
3. Chọn điểm xuất phát và phạm vi trục phù hợp với **cột, đường, dot plot, biểu đồ chênh lệch** mà không gây ấn tượng thị giác sai.
4. Phân biệt **linear, logarithmic, indexed-to-100 và tỷ lệ phần trăm**, hiểu điều kiện không thể dùng log cho 0/số âm.
5. Hiển thị đúng **%, điểm phần trăm (pp), phần trăm thay đổi tương đối, số người, nghìn/triệu đồng và chỉ số không có đơn vị**.
6. Dùng đường tham chiếu **lịch sử, mục tiêu hoặc đối chứng** nhưng ghi rõ nguồn, kỳ, quần thể, tính tương đương và giới hạn nhân quả.
7. Giải thích vì sao chuẩn hóa về **cùng mẫu số/cơ cấu** quan trọng khi so các nhóm hoặc giai đoạn.
8. Thiết kế trục thời gian đúng **kiểu datetime, thứ tự, khoảng cách thời gian**, phân biệt **kỳ thiếu** với **giá trị 0**.
9. Nhận diện bẫy của **trục kép, thang không nhất quán giữa nhiều hình, trục bị cắt, màu và chú giải gây ngộ nhận**.
10. Viết mã Python vẽ biểu đồ có nhãn, tick, baseline và kiểm tra số liệu; báo cáo phát hiện cùng **bất định và điều kiện áp dụng**.

## 2. Một quyết định thiết kế bắt đầu từ câu hỏi, không từ kiểu biểu đồ

Giả sử một ứng dụng có câu hỏi kinh doanh:

- **So nhóm:** Kênh nào có tỷ lệ người dùng hoàn tất onboarding trong 7 ngày cao nhất?
- **Theo thời gian:** Tỷ lệ hoàn tất chung có tiến gần mục tiêu 13% qua các cohort tuần không?
- **So mức cải thiện:** Tỷ lệ hoàn tất hiện tại cao hơn baseline lịch sử 11,5% bao nhiêu?
- **Đánh giá quy mô:** Kênh có tỷ lệ cao nhất có đồng thời tạo số lượng hoàn tất nhiều nhất không?

Bốn câu hỏi có thể lấy từ **một bảng nguồn** nhưng cần những trục và tham chiếu khác nhau:

| Câu hỏi | Biểu đồ/phép so phù hợp | Trục/đơn vị quan trọng |
| --- | --- | --- |
| Kênh nào có tỷ lệ cao hơn? | Cột ngang hoặc dot plot theo kênh | **Tỷ lệ hoàn tất (%)**, kênh là nhóm rời rạc. |
| Tỷ lệ biến động qua tuần? | Đường theo thời gian | **Ngày đầu cohort tuần** và **tỷ lệ (%)**. |
| Cao hơn baseline lịch sử bao nhiêu? | Đường/cột với đường chuẩn hoặc biểu đồ chênh lệch | **Điểm phần trăm** và tên kỳ baseline. |
| Kênh nào đóng góp số chuyển đổi nhiều nhất? | Cột tổng số | **Số người hoàn tất**, không phải %. |
| Kênh nào tăng nhanh hơn từ mức gốc khác nhau? | Chỉ số gốc 100 kèm mức tuyệt đối | **Index (baseline=100)**, không gọi là số người. |

**Quy tắc cốt lõi:** trục phải mã hóa chính **đại lượng mà tiêu đề biểu đồ nói đang so sánh**. Nếu nhãn tiêu đề là “tỷ lệ”, trục không được chứa số lượng. Nếu tiêu đề là “tăng trưởng”, phải chỉ rõ **so với mốc nào**.

## 3. Bộ dữ liệu chính: ba kênh qua bốn cohort tuần

Ví dụ giả định gồm **8.500 người dùng đủ điều kiện**, mỗi người xuất hiện **đúng một lần** trong một cohort theo tuần đầu tiên họ đủ điều kiện onboarding. Mỗi người được gán một kênh ban đầu duy nhất: **Web, Ứng dụng hoặc Đối tác**. Kết quả \(Y=1\) nếu họ hoàn tất onboarding **trong bảy ngày kể từ thời điểm đủ điều kiện**, ngược lại \(Y=0\) sau khi đã có đủ bảy ngày quan sát.

Kỳ cuối bắt đầu ngày **28/09/2026** và dữ liệu chỉ được đọc sau khi toàn bộ cohort cuối **đủ bảy ngày theo dõi**. Việc này tránh so kỳ chưa trưởng thành với kỳ đã hoàn tất.

| Tuần bắt đầu | Web đủ điều kiện | Web hoàn tất | Ứng dụng đủ điều kiện | Ứng dụng hoàn tất | Đối tác đủ điều kiện | Đối tác hoàn tất |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **07/09/2026** | 1.000 | 110 | 600 | 84 | 400 | 52 |
| **14/09/2026** | 1.200 | 132 | 800 | 104 | 300 | 33 |
| **21/09/2026** | 800 | 80 | 700 | 105 | 500 | 55 |
| **28/09/2026** | 1.000 | 120 | 900 | 126 | 300 | 39 |
| **Tổng** | **4.000** | **442** | **3.000** | **419** | **1.500** | **179** |

Tổng các kênh:

\[
N=4000+3000+1500=\boxed{8500},
\]

\[
X=442+419+179=\boxed{1040}.
\]

Định nghĩa tỷ lệ hoàn tất:

\[
\widehat{\mathrm{CompletionRate}}
=\frac{\text{số người hoàn tất trong 7 ngày}}
{\text{số người đủ điều kiện ở cohort}}
\quad \text{khi mẫu số}>0.
\]

Tỷ lệ toàn bộ giai đoạn:

\[
\widehat p_{\mathrm{all}}
=\frac{1040}{8500}
\approx\boxed{12{,}24\%}.
\]

**Lưu ý:** mỗi người dùng chỉ có một dòng kết quả trong toàn giai đoạn, nhưng các kênh là **nhóm quan sát**, không phải nhóm ngẫu nhiên hóa. Khác biệt giữa kênh chưa xác định được tác động nhân quả của việc đưa một người sang kênh khác.

### 3.1. Tử số và mẫu số là một phần của thiết kế trục

Trong dữ liệu này:

- **442** là số người hoàn tất ở Web, không phải 442 đơn hàng.
- **4.000** là số người đủ điều kiện ở Web, không phải 4.000 phiên.
- **11,05%** của Web là tỷ lệ **442/4.000** trên cohort đủ điều kiện.
- **13,97%** của Ứng dụng là tỷ lệ **419/3.000**, không phải 419/4.000.

Thay đổi grain từ **người dùng** sang **session** hoặc từ cohort đầu đủ điều kiện sang “mọi lượt truy cập” sẽ thay đổi mẫu số và **thay đổi KPI**, kể cả khi loại biểu đồ giữ nguyên.

## 4. Hai biểu đồ cột khác nhau cho hai câu hỏi khác nhau

Từ bảng chính, tỷ lệ hoàn tất theo kênh trong bốn tuần:

| Kênh | Số người đủ điều kiện | Người hoàn tất | Tỷ lệ hoàn tất |
| --- | ---: | ---: | ---: |
| **Web** | **4.000** | **442** | **11,05%** |
| **Ứng dụng** | **3.000** | **419** | **13,97%** |
| **Đối tác** | **1.500** | **179** | **11,93%** |
| **Tổng** | **8.500** | **1.040** | **12,24%** |

Nếu hỏi **“Kênh nào đem lại nhiều người hoàn tất nhất?”**, biểu đồ cột **số người hoàn tất** xếp Web (442) trên Ứng dụng (419).

Nếu hỏi **“Một người đủ điều kiện ở kênh nào có tỷ lệ hoàn tất quan sát cao nhất?”**, biểu đồ cột **tỷ lệ hoàn tất** xếp Ứng dụng (13,97%) trên Web (11,05%).

Vì vậy biểu đồ không thể chỉ có tiêu đề mơ hồ **“Hiệu quả kênh”**. Cần ghi **“Số người hoàn tất”** hoặc **“Tỷ lệ người hoàn tất trên người đủ điều kiện”**.

### 4.1. Chênh tuyệt đối và tương đối

Ứng dụng so với Web:

\[
\Delta_{\mathrm{App-Web}}
=\frac{419}{3000}-\frac{442}{4000}
\]

\[
=0{,}1396667-0{,}1105
=\boxed{+0{,}0291667},
\]

hay:

\[
\boxed{+2{,}92\text{ điểm phần trăm (pp)}}.
\]

Thay đổi tương đối so với Web:

\[
\mathrm{Uplift}_{\mathrm{rel}}
=\frac{419/3000}{442/4000}-1
\approx\boxed{+26{,}40\%}.
\]

**+2,92 điểm phần trăm** và **+26,40% tương đối** cùng mô tả một khác biệt, nhưng **không có cùng đơn vị**. Đừng viết “Ứng dụng cao hơn 2,92%” mà không nêu **pp hay relative %**.

## 5. Điểm xuất phát của trục cột: mốc 0 có ý nghĩa gì?

Đối với **bar chart**, độ dài cột tính từ **đáy của trục giá trị**. Khi người đọc so độ dài cột, một biểu đồ có đáy **0%** thường giữ đúng trực giác về tỷ lệ quy mô.

Trong ví dụ:

- Web: **11,05%**.
- Ứng dụng: **13,97%**.
- Chênh thật: khoảng **2,92 điểm phần trăm**.

Nếu cắt đáy trục ở **10%**, độ dài phần nhìn thấy của hai cột sẽ là:

\[
\mathrm{Web}=11{,}05-10=\boxed{1{,}05},
\]

\[
\mathrm{App}=13{,}9667-10\approx\boxed{3{,}9667}
\]

tính bằng điểm phần trăm tính từ đáy đã cắt. Tỷ số chiều dài hiển thị:

\[
\frac{3{,}9667}{1{,}05}
\approx\boxed{3{,}78}.
\]

Người xem có thể nhìn thấy **cột Ứng dụng dài gần 3,78 lần**, dù tỷ số tỷ lệ thực:

\[
\frac{13{,}9667}{11{,}05}\approx\boxed{1{,}26}.
\]

**Trục cắt đã phóng đại khác biệt thị giác**, không làm dữ liệu sai về mặt số học nhưng dễ làm người xem hiểu sai.

### 5.1. Thiết kế khuyến nghị cho cột

- Bắt đầu trục độ dài ở **0**.
- Dùng **cùng đơn vị** cho các cột.
- Giữ chiều rộng cột giống nhau và khoảng cách hợp lý.
- Ghi nhãn số **11,05%; 13,97%; 11,93%** kèm `n` nếu cần đánh giá độ tin cậy.
- Khi mục tiêu là thứ hạng, sắp xếp nhóm theo giá trị; khi mục tiêu là theo quy trình nghiệp vụ, giữ thứ tự logic.
- Không dùng khối **3D** khiến chiều cao hoặc diện tích mặt cột bị nhìn sai.

### 5.2. Nếu rất cần phóng đại chênh nhỏ thì sao?

Nếu mục tiêu là thấy **chênh tuyệt đối vài điểm phần trăm**, thay vì cắt đáy cột ngầm:

1. Vẽ **dot plot** có trục được ghi rõ là vùng phóng đại.
2. Vẽ **biểu đồ chênh so với mốc chuẩn**, các thanh bắt đầu tại **0 điểm phần trăm chênh lệch**, có giá trị dương và âm.
3. Giữ biểu đồ cột trục 0 làm **hình tổng quan**, thêm bảng hoặc hình phụ thể hiện hiệu số chính xác.

Trường hợp biểu đồ cột buộc phải **không bắt đầu từ 0** vì một quy ước chuyên ngành đặc biệt, cần thể hiện điểm cắt **rõ ràng và nổi bật**, không giấu.

## 6. Biểu đồ đường: có bắt buộc trục y bắt đầu từ 0?

Biểu đồ đường mã hóa **vị trí của điểm theo thời gian và thay đổi giữa điểm**, không mã hóa chiều dài một cột từ đáy trục. Vì vậy, một trục y thu hẹp **có thể phù hợp** để đọc biến động nhỏ — nếu người xem thấy rõ phạm vi trục và không bị dẫn dắt về quy mô.

Từ bảng dữ liệu chính, gộp theo **tuần**:

| Tuần bắt đầu | Người đủ điều kiện | Người hoàn tất | Tỷ lệ hoàn tất |
| --- | ---: | ---: | ---: |
| **07/09** | **2.000** | **246** | **12,30%** |
| **14/09** | **2.300** | **269** | **11,70%** |
| **21/09** | **2.000** | **240** | **12,00%** |
| **28/09** | **2.200** | **285** | **12,95%** |
| **Cả kỳ** | **8.500** | **1.040** | **12,24%** |

Mức đầu tuần và cuối tuần:

\[
p_{\mathrm{first}}=246/2000=\boxed{12{,}30\%},
\]

\[
p_{\mathrm{last}}=285/2200
\approx\boxed{12{,}95\%}.
\]

Chênh theo điểm phần trăm:

\[
p_{\mathrm{last}}-p_{\mathrm{first}}
\approx\boxed{+0{,}65\text{ điểm phần trăm}}.
\]

Thay đổi tương đối trên tỷ lệ tuần đầu:

\[
\frac{285/2200}{246/2000}-1
\approx\boxed{+5{,}32\%}.
\]

Đường **không tăng liên tục**: tỷ lệ giảm từ **12,30%** ở tuần 07/09 xuống **11,70%** ở tuần 14/09, rồi mới tăng ở hai tuần kế tiếp.

### 6.1. Hai lựa chọn trục cho cùng dữ liệu

| Thiết kế | Trục y | Phù hợp khi | Cần cảnh báo gì? |
| --- | --- | --- | --- |
| **Tổng quan** | **0%–16%** | Muốn thấy quy mô CVR trong dải 0–100%. | Chênh tuần nhỏ có thể khó thấy. |
| **Phóng đại có chú thích** | **10%–14,5%** | Muốn kiểm tra biến động tuần hoặc lệch so target. | Độ dốc nhìn mạnh hơn, phải ghi rõ trục thu hẹp. |

Hai hình dùng **cùng một bộ số**. Nếu trục phóng đại được dùng, nên thêm số liệu **12,30%, 11,70%, 12,00%, 12,95%** hoặc bảng bên cạnh; không tuyên bố “tăng vọt” chỉ dựa độ dốc hình học.

### 6.2. Không nối các điểm chỉ vì chúng đứng cạnh nhau trong bảng

Ngày bắt đầu tuần phải được chuyển thành **kiểu ngày**, sắp theo thời gian và dùng khoảng cách đúng. Nếu thiếu tuần 21/09 vì pipeline lỗi, không được coi 14/09 và 28/09 là **hai tuần liên tiếp có dữ liệu**, hoặc tự điền tỷ lệ tuần thiếu bằng 0%.

Đường nối các tuần chỉ là **hướng biến động giữa các mốc đã đo**, không chứng minh hệ thống đã đo tỷ lệ từng phút ở giữa.

## 7. “Baseline” có ít nhất bốn nghĩa khác nhau

Từ **baseline** dễ gây mơ hồ nếu không gắn với đại lượng và mục tiêu:

| Loại baseline | Câu hỏi nó trả lời | Cách thể hiện | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Zero baseline của trục** | Độ dài cột bắt đầu từ **giá trị bao nhiêu**? | Mốc **0** trên trục giá trị. | Cột nên bắt đầu từ 0 để không phóng đại chiều dài. |
| **Kỳ gốc lịch sử** | Hiện tại thay đổi so **trước đây** bao nhiêu? | Đường **CVR trước kỳ** hoặc chỉ số gốc 100. | Cohort, mẫu số, thời gian, mùa vụ có tương đương? |
| **Nhóm đối chứng/điều kiện không can thiệp** | Hiệu ứng so với **được phân bổ A** là bao nhiêu? | Hai nhóm A/B hoặc chênh B−A. | Có **ngẫu nhiên hóa**, contamination, đúng đơn vị và thời gian? |
| **Benchmark/target** | Đã đạt **mục tiêu kinh doanh** chưa? | Đường mục tiêu, ví dụ **13%**. | Mục tiêu đặt trước, áp dụng cho cùng KPI và quần thể không? |
| **Mốc chuẩn hóa chỉ số** | Mỗi chuỗi đã tăng/giảm bao nhiêu so **giá trị ban đầu của chính nó**? | Đặt **index=100** ở kỳ gốc. | Giá trị gốc khác 0, kỳ gốc giống nhau và có thể so được? |

**Không hoán đổi** các nghĩa này. Một đường **mục tiêu 13%** không phải **mốc 0% của trục**. Một baseline lịch sử **không tự là nhóm đối chứng nhân quả**. Một chỉ số gốc 100 **không có nghĩa doanh thu bằng 100 đồng**.

### 7.1. Đường baseline lịch sử và đường mục tiêu

Giả định có baseline lịch sử **11,5%** từ cohort tháng 8 theo **cùng quy tắc hoàn tất 7 ngày**; target được lãnh đạo chốt trước là **13,0%**.

Tỷ lệ toàn bộ bốn tuần:

\[
\frac{1040}{8500}\approx12{,}2353\%.
\]

Chênh so baseline lịch sử:

\[
12{,}2353\%-11{,}5\%
\approx\boxed{+0{,}74\text{ điểm phần trăm}}.
\]

Gap so target:

\[
12{,}2353\%-13{,}0\%
\approx\boxed{-0{,}76\text{ điểm phần trăm}}.
\]

**Cách nói rõ ràng:** “CVR bốn tuần cao hơn baseline lịch sử giả định **0,74 pp** nhưng vẫn thấp hơn target **0,76 pp**.” Không nói “đạt 94% target” nếu không có định nghĩa target achievement chính thức.

Đường baseline và target đều có thể dùng nét đứt, nhưng **màu, kiểu nét và nhãn phải khác nhau**, ví dụ “Baseline lịch sử 11,5% (tháng 8)” và “Target 13,0% (kế hoạch)”.

### 7.2. Tại sao baseline lịch sử không chứng minh cải thiện do sản phẩm?

Tỷ lệ tăng so với tháng trước có thể do:

- Khác **cơ cấu người dùng hoặc kênh**.
- Khuyến mãi, thay đổi nhu cầu hoặc mùa vụ.
- Thay đổi **định nghĩa completion** hay lỗi tracking đã được sửa.
- Các cohort đủ điều kiện khác nhau về tuổi tài khoản, thị trường, thiết bị.
- Một biến cố doanh nghiệp diễn ra cùng thời điểm với thay đổi sản phẩm.

Nếu mục tiêu là **tác động nhân quả**, cần thiết kế phù hợp như **A/B randomization**, nhóm so sánh đáng tin hoặc phương pháp nhân quả với giả định rõ. **Đường lịch sử chỉ là đường tham chiếu mô tả**, không phải phản thực tế mặc định.

## 8. Thang tuyến tính: chênh lệch bằng nhau có khoảng cách bằng nhau

Trên **thang tuyến tính**:

\[
\text{vị trí y}=a+b\cdot x.
\]

Hai thay đổi bằng nhau về **đơn vị gốc** tạo ra hai khoảng cách hình học bằng nhau. Ví dụ từ **10% lên 12%** và từ **12% lên 14%** đều là **+2 điểm phần trăm**, nên được vẽ bằng bước cao như nhau.

Thang tuyến tính thích hợp cho:

- **Số lượng** người dùng, đơn hàng, doanh thu cùng đơn vị khi cần so chênh tuyệt đối.
- **Tỷ lệ** 0–1, khi sự khác biệt điểm phần trăm quan trọng.
- **Thay đổi tuyệt đối** có thể âm/dương, ví dụ lợi nhuận ròng thay đổi.
- Hầu hết biểu đồ cột so sánh mức.

### 8.1. Đừng nhầm khoảng cách bằng nhau với tỷ lệ tăng bằng nhau

Trên trục tuyến tính:

- 10 → 20: tăng **10 đơn vị**, tăng **100% tương đối**.
- 100 → 110: tăng **10 đơn vị**, tăng **10% tương đối**.

Hai bước có cùng chiều dài hình học vì đều tăng 10 đơn vị, nhưng tăng trưởng tương đối khác nhau rất nhiều.

Vì vậy khi câu hỏi là “**tăng nhanh theo tỷ lệ**” cho các nhóm có quy mô nền khác nhau, hãy cân nhắc **chỉ số gốc 100** hoặc **log scale** nếu thực sự phù hợp, thay vì tự điều chỉnh trục để mọi chuỗi “trông tương tự”.

## 9. Log scale: chênh tỷ lệ nhân bằng nhau có khoảng cách bằng nhau

Trên **thang log**, tọa độ y tỷ lệ với \(\log(x)\). Khoảng cách giữa 100 và 1.000 bằng khoảng cách giữa 1.000 và 10.000 vì đều nhân **10 lần**:

\[
\log(1000)-\log(100)=\log(10),
\]

\[
\log(10000)-\log(1000)=\log(10).
\]

Log scale hữu ích khi:

- Dữ liệu **dương** kéo dài qua nhiều bậc độ lớn (100; 1.000; 10.000).
- Người dùng cần nhìn **mức tăng theo tỷ lệ** hơn là chênh tuyệt đối.
- Nhiều chuỗi tăng trưởng theo cấp số nhân và cần so độ dốc log.

**Nhưng log scale làm người đọc ít trực giác về khoảng cách tuyệt đối.** Tăng từ 100 lên 200 được vẽ bằng cùng khoảng log như tăng từ 1.000 lên 2.000, dù chênh thực là 100 so với 1.000.

### 9.1. Không dùng trục log thông thường cho 0 hoặc số âm

\[
\log(0)\ \text{không xác định},\qquad
\log(x)\ \text{không có giá trị thực khi }x<0.
\]

Nếu dữ liệu có 0 hoặc lợi nhuận âm, **không âm thầm bỏ các điểm đó khỏi biểu đồ** vì thư viện báo lỗi log. Phải chọn thang khác hoặc giải thích một phép biến đổi có căn cứ như **symmetric log** (với tham số riêng), đồng thời ghi rõ rằng hình không còn là log scale thông thường.

Đừng dùng `log(x+1)` tùy tiện rồi gắn nhãn “giá trị gốc”; phép biến đổi này làm ý nghĩa khoảng cách và tỷ lệ nhân thay đổi, nhất là vùng gần 0.

### 9.2. Trục log có bao gồm baseline 0 không?

**Không.** Với log scale, trục **không thể** bắt đầu tại 0. Điều này không có nghĩa mọi biểu đồ cột đều nên chuyển sang log để bỏ quy tắc zero baseline. Bar chart so chiều dài tuyệt đối trên log scale dễ gây hiểu nhầm; có thể dùng **dot plot/line** và nhãn log khi mục tiêu thật là tỷ số, không phải chiều dài cột từ 0.

## 10. Chỉ số gốc 100: so tăng trưởng mà không nhầm quy mô

Giả sử **tình huống độc lập** về doanh thu của hai nhóm:

| Kỳ | Nhóm X (triệu VND) | Nhóm Y (triệu VND) |
| --- | ---: | ---: |
| 1 | 100 | 20 |
| 2 | 105 | 22 |
| 3 | 95 | 23 |
| 4 | 120 | 25 |

Doanh thu nhóm X **lớn hơn Y về mức tuyệt đối** ở cả bốn kỳ. Nhưng nếu muốn so **mức tăng so chính kỳ 1 của mỗi nhóm**, đặt:

\[
\mathrm{Index}_{g,t}
=100\times\frac{V_{g,t}}{V_{g,1}},
\quad V_{g,1}\ne0.
\]

Kết quả:

| Kỳ | Index X (gốc 100) | Index Y (gốc 100) |
| --- | ---: | ---: |
| 1 | **100** | **100** |
| 2 | **105** | **110** |
| 3 | **95** | **115** |
| 4 | **120** | **125** |

Ở cuối kỳ:

- X tăng từ **100 lên 120 triệu VND**, tức **+20% tương đối**.
- Y tăng từ **20 lên 25 triệu VND**, tức **+25% tương đối**.
- Index X là **120**, index Y là **125**: **Y tăng nhanh hơn tương đối**, nhưng **doanh thu tuyệt đối của X vẫn cao hơn**.

**Một biểu đồ index gốc 100 không thể trả lời “nhóm nào tạo doanh thu nhiều hơn?”.** Nó trả lời “nhóm nào tăng/giảm theo tỷ lệ so với mức gốc của chính mình?”.

### 10.1. Điều kiện chọn baseline của chỉ số

- Kỳ gốc phải là **cùng thời điểm và cùng phương pháp đo** cho những chuỗi được so.
- Kỳ gốc bằng 0 thì **index dạng tỷ số không xác định**.
- Nếu kỳ gốc là thời điểm có sự cố bất thường, tốc độ tăng sau đó có thể gây hiểu nhầm; cần đánh giá **độ ổn định của mốc**.
- Nếu doanh thu có **giá, tỷ giá hoặc lạm phát** thay đổi, tăng trưởng danh nghĩa không tự là tăng trưởng thực.
- Luôn ghi nhãn **“Index, kỳ 1 = 100”**, không đặt trục “Doanh thu (triệu VND)” cho các giá trị index.

## 11. Chuyển đổi đơn vị: %, pp, nghìn, triệu, tỷ và tỷ lệ

### 11.1. Quy tắc tỷ lệ 0–1 và phần trăm 0–100

Trong mã nguồn, nên lưu tỷ lệ dưới dạng:

\[
p=0{,}1396667.
\]

Hiển thị cho người đọc:

\[
100p\approx\boxed{13{,}97\%}.
\]

Thư viện vẽ có thể dùng formatter biến **0,1397** thành **13,97%**. Nếu dữ liệu đã nhân thành **13,97** rồi tiếp tục formatter kỳ vọng số **0–1**, nhãn có thể thành **1.397%** — lỗi gấp 100 lần.

Vì vậy hãy đặt tên biến rõ:

| Tên biến gợi ý | Giá trị mẫu | Ý nghĩa |
| --- | ---: | --- |
| `completion_rate` | `0.1396667` | Tỷ lệ ở thang 0–1. |
| `completion_rate_pct` | `13.96667` | Tỷ lệ ở thang 0–100. |
| `app_minus_web_pp` | `2.91667` | Chênh **điểm phần trăm**, không phải %. |
| `app_vs_web_relative_pct` | `26.39517` | Tăng **% tương đối so với Web**. |
| `converted_users` | `419` | **Người**, không phải số phiên. |

### 11.2. Chọn số chữ số thập phân theo quyết định

“Ứng dụng 13,97%” đủ rõ cho một dashboard vận hành. “Ứng dụng 13,9666666667%” tạo **độ chính xác hiển thị giả**, không giúp đưa ra quyết định.

Quy tắc khả dụng:

- Tỷ lệ phổ biến: **1–2 chữ số thập phân** tùy độ lớn biến động.
- Chênh gần ngưỡng: có thể dùng **2 chữ số pp**, kèm tử số/mẫu số và khoảng bất định.
- Số người: hiển thị **số nguyên**, không viết 419,0 người.
- Tiền: chuẩn hóa **VND, nghìn VND, triệu VND, tỷ VND** theo một hệ thống duy nhất trong biểu đồ.

**Chú thích đơn vị ngay trục:** “Doanh thu (triệu VND)” hoặc “Lợi nhuận ròng (tỷ VND)”, không viết mỗi chữ “Doanh thu”.

### 11.3. Thang đo giữa nhiều hình

Nếu biểu đồ doanh thu nhóm A dùng **triệu VND** còn hình B dùng **tỷ VND** nhưng trục không ghi rõ, hình B có thể trông nhỏ hơn chỉ vì đổi đơn vị. Khi xếp nhiều biểu đồ cạnh nhau để so, nên:

1. Dùng **cùng đơn vị và cùng trục** nếu mục tiêu là so mức trực tiếp.
2. Nếu cần hai thang, ghi rõ **không so trực tiếp chiều cao/độ dốc**.
3. Đưa số trong **bảng đối chứng** khi tỷ lệ và mức tuyệt đối đều quan trọng.

## 12. Hai trục y: vì sao dễ tạo tương quan thị giác giả?

Ví dụ muốn vẽ **số người đủ điều kiện (người)** và **tỷ lệ hoàn tất (%)** cùng một biểu đồ theo tuần. Vì hai đại lượng có đơn vị khác nhau, người làm dashboard đôi khi đặt:

- Trục trái: người dùng, khoảng 1.800–2.500.
- Trục phải: CVR, khoảng 10%–14%.

Bằng cách **chọn tùy ý min/max hai trục**, hai đường có thể được làm cho **gần như trùng nhau**, hoặc ngược lại trông rất khác. Việc đường có hình dạng tương tự trên hai trục **không chứng minh tương quan hay quan hệ nhân quả**.

### 12.1. Lựa chọn an toàn hơn

- **Hai hình riêng** chia sẻ trục thời gian: một hình số người, một hình CVR.
- Một **hình đường CVR** và một **bảng nhỏ** chứa mẫu số từng tuần.
- Chuyển cả hai chuỗi về **index gốc 100** chỉ khi câu hỏi là so **thay đổi tương đối** và ghi rõ điều đó.
- Nếu phải dùng trục kép vì quy ước chuyên môn, phân biệt tên trục, màu/nét, đơn vị; giải thích vì sao hai thang và **không dùng độ dốc để suy quan hệ**.

**Ngoại lệ hợp lý:** một trục thứ hai thể hiện **phép chuyển đổi đơn vị chính xác, đơn điệu** của cùng đại lượng, ví dụ °C và °F, có thể giúp hai nhóm người đọc khác nhau. Nó khác về bản chất với hai đại lượng độc lập tùy ý đặt chung trục.

## 13. Trục giá trị âm, thay đổi ròng và mốc 0 của chênh lệch

Một số KPI là **thay đổi**, không phải **mức**. Ví dụ ba sản phẩm có thay đổi lợi nhuận ròng so với kỳ chuẩn:

| Sản phẩm | Chênh lợi nhuận (triệu VND) |
| --- | ---: |
| A | **+8** |
| B | **−15** |
| C | **+4** |

Với biểu đồ **thanh hai phía (*diverging bar*)**, mốc 0 là nơi **không đổi**:

- Thanh dương kéo sang phải/lên trên từ **0**.
- Thanh âm kéo sang trái/xuống dưới từ **0**.
- Đơn vị là **triệu VND thay đổi**, không phải doanh thu hiện tại.

Đừng cắt phần âm hoặc đặt cả ba thanh bắt đầu tại một mốc âm lạ khiến mức mất của B bị che. Nếu tô màu theo dấu, dùng màu với chú giải rõ và **không chỉ dựa vào màu**: gắn nhãn `+8`, `−15`, `+4`.

### 13.1. Mốc 0 khi biểu đồ là chênh pp

Nếu biểu đồ thể hiện:

\[
\Delta_g=\mathrm{CVR}_g-\mathrm{CVR}_{\mathrm{baseline}},
\]

thì thanh bắt đầu tại **0 pp** là một mã hóa tốt, bất kể CVR nền là **11,5%** hay **13%**. Giá trị 0 pp nghĩa là **bằng baseline** chứ **không phải** CVR bằng 0%.

Đây là cách hữu ích để **phóng đại mức chênh một cách trung thực**: trục chênh có gốc 0 pp và tên KPI nêu rõ cơ sở so sánh.

## 14. Quy tắc chọn baseline khi phân tích có nhiều nhóm và thời điểm

Chọn baseline là **quyết định phân tích**, không phải tùy chọn trang trí. Một baseline tốt cần **phù hợp đối tượng, cửa sổ thời gian, định nghĩa KPI và mục tiêu quyết định**.

### 14.1. Các câu hỏi cần khóa

1. **Đối tượng:** baseline của **mọi người dùng**, khách mới hay đúng cohort đủ điều kiện?
2. **Định nghĩa:** tỷ lệ hoàn tất trong **7 ngày** hay 30 ngày? Sự kiện hoàn tất đã đổi tracking không?
3. **Thời gian:** baseline là tuần trước, 4 tuần trước, cùng mùa năm ngoái hay nhóm đối chứng đồng thời?
4. **Cơ cấu:** các tỷ trọng Web/Ứng dụng/Đối tác có khác nhiều không?
5. **Dữ liệu thiếu:** nguồn lịch sử có đầy đủ, cùng múi giờ và cùng quy tắc loại trừ không?
6. **Mục tiêu:** cần mô tả mức thay đổi hay **ước lượng tác động nhân quả**?
7. **Cam kết:** baseline/target có được chọn **trước khi nhìn kết quả** hay chỉnh lại sau khi có dữ liệu?

### 14.2. Đừng đổi baseline khi thấy xu hướng

Nếu ban đầu thống nhất target 13% rồi sau khi nhìn bảng lại đổi target thành 12% để báo “vượt mục tiêu”, dashboard có thể đúng số nhưng **sai tính chính trực của quyết định**. Mọi thay đổi benchmark cần có lý do, người phê duyệt và dấu thời gian, thay vì chỉ sửa đường tham chiếu không lưu vết.

Trong A/B test, **đối chứng A** thường có tính xác nhận nhân quả mạnh hơn một đường lịch sử khi randomization thực sự hợp lệ, nhưng vẫn cần kiểm tra **SRM, mất dữ liệu, nhiễm chéo, đơn vị phân bổ và phương pháp suy luận**.

## 15. Một bẫy khác: tỷ lệ gộp thay đổi do cơ cấu nhóm

Tỷ lệ gộp theo nhóm \(g\) là:

\[
\widehat p_{\mathrm{total},t}
=\frac{\sum_g x_{g,t}}{\sum_g n_{g,t}}
=\sum_g
\underbrace{\frac{n_{g,t}}{\sum_h n_{h,t}}}_{w_{g,t}}
\widehat p_{g,t}.
\]

Nếu \(w_{g,t}\) đổi theo thời gian, **tỷ lệ gộp có thể thay đổi dù tỷ lệ riêng từng nhóm không đổi**.

### 15.1. Tình huống độc lập: hiệu ứng cơ cấu

Giả sử hai kênh H và L có tỷ lệ hoàn tất bất biến:

- Kênh H: **20%**.
- Kênh L: **5%**.

| Kỳ | Người H | H hoàn tất | Người L | L hoàn tất | Tỷ lệ gộp |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Kỳ 1** | 800 | 160 | 200 | 10 | **170/1.000 = 17%** |
| **Kỳ 2** | 200 | 40 | 800 | 40 | **80/1.000 = 8%** |

Đường CVR gộp giảm từ **17% xuống 8%** (−9 pp), dù **không kênh nào giảm tỷ lệ riêng**. Nguyên nhân số học ở đây là **cơ cấu mẫu số dịch chuyển**.

Vì vậy nếu muốn vẽ một đường phản ánh **hiệu suất trong cơ cấu cố định**, có thể chuẩn hóa theo trọng số nhóm nền:

\[
\widehat p^{\mathrm{std}}_t
=\sum_g w_g^{\mathrm{ref}}\widehat p_{g,t},
\qquad \sum_g w_g^{\mathrm{ref}}=1.
\]

Với trọng số kỳ 1 (H 80%, L 20%), ở cả hai kỳ:

\[
0{,}8(20\%)+0{,}2(5\%)=\boxed{17\%}.
\]

**CVR chuẩn hóa vẫn 17%**, còn CVR gộp thực tế giảm xuống 8%. Hai đường trả lời **hai câu hỏi khác nhau**: chất lượng hoàn tất theo cơ cấu chuẩn và trải nghiệm tổng thể của traffic thực.

### 15.2. Áp dụng trở lại bảng chính

Trong bảng bốn tuần chính, số người theo kênh **thay đổi**, nên cần cân nhắc kiểm tra tỷ trọng kênh qua tuần. Không khẳng định xu hướng tổng chỉ do hiệu quả nội tại kênh trước khi kiểm tra cơ cấu. Tuy nhiên cũng không được tự cho rằng cơ cấu là **nguyên nhân duy nhất** nếu chưa phân rã đầy đủ.

## 16. Trục thời gian, kỳ không đều và dữ liệu missing

Biểu đồ đường cần một **trục x phản ánh ngày thật**, không chỉ nhãn “T1, T2, T3” khi khoảng cách giữa quan sát khác nhau.

### 16.1. Tốc độ tăng có phụ thuộc chiều dài kỳ?

Tăng **+2 pp trong một tuần** và **+2 pp trong sáu tháng** không có tốc độ giống nhau. Nếu các kỳ **không đều độ dài**, phải:

- Gắn ngày thực trên x-axis.
- Tránh vẽ mọi điểm cách đều rồi kết luận “tốc độ tăng tương đương”.
- Khi cần tốc độ, chuẩn hóa theo **đơn vị thời gian** phù hợp, không chia tự động mọi tỷ lệ cho số ngày nếu không có lý do KPI.

### 16.2. Phân biệt zero, missing và chưa chốt

| Trạng thái | Ví dụ | Trên biểu đồ |
| --- | --- | --- |
| **0 thật** | 0 người hoàn tất / 200 đủ điều kiện | Hiển thị **0%**. |
| **Không có người đủ điều kiện** | 0/0 | **Tỷ lệ không xác định**, không gọi 0%. |
| **Dữ liệu thiếu** | Pipeline không gửi tuần 21/09 | Để **NA/khoảng trống** và gắn lý do. |
| **Dữ liệu chưa trưởng thành** | Cohort chưa qua đủ 7 ngày | Đánh dấu **chưa chốt**, không so như cohort hoàn chỉnh. |
| **Tử số lớn hơn mẫu số** | 220 hoàn tất / 200 đủ điều kiện | **Lỗi dữ liệu hoặc định nghĩa**, không vẽ trực tiếp. |

Không dùng `fillna(0)` cho tỷ lệ khi không biết dữ liệu; hành động đó tạo ra một **điểm sụt giảm giả** và có thể kích hoạt cảnh báo sai.

## 17. Bất định: khoảng tin cậy có phải một phần của trục?

Hai kênh có tỷ lệ 11% và 14% nhưng khác nhau về cỡ mẫu có thể có **mức bất định khác nhau**. Với tỷ lệ từ \(x\) người hoàn tất trong \(n\) người đủ điều kiện, dưới giả định Bernoulli độc lập đơn giản:

\[
\widehat{SE}(\hat p)
=\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Khoảng Wald xấp xỉ 95%:

\[
\hat p\pm1{,}96\,\widehat{SE}(\hat p).
\]

Từ bảng chính, so **Ứng dụng − Web**:

\[
\hat p_{\mathrm{App}}=419/3000\approx0{,}13967,
\]

\[
\hat p_{\mathrm{Web}}=442/4000=0{,}1105.
\]

Với giả định người dùng độc lập giữa hai kênh, SE chênh tỷ lệ:

\[
\widehat{SE}(\hat p_{\mathrm{App}}-\hat p_{\mathrm{Web}})
=\sqrt{
\frac{\hat p_{\mathrm{App}}(1-\hat p_{\mathrm{App}})}{3000}
+
\frac{\hat p_{\mathrm{Web}}(1-\hat p_{\mathrm{Web}})}{4000}
}
\approx\boxed{0{,}00804}.
\]

CI Wald xấp xỉ:

\[
\boxed{
\hat p_{\mathrm{App}}-\hat p_{\mathrm{Web}}
\approx+2{,}92\text{ pp},
\quad CI_{95\%}\approx[+1{,}34;+4{,}49]\text{ pp}.
}
\]

**Bất định chọn mẫu không đồng nghĩa tác động nhân quả.** Đây là so kênh **quan sát**, có thể khác nhau về người dùng, thiết bị, nhu cầu và chất lượng nguồn khách. Một CI cho chênh **không loại trừ confounding**. Hơn nữa, nếu có phụ thuộc người dùng/cụm hoặc sai số đo, phải dùng phương pháp SE/CI phù hợp thay vì áp máy móc Wald.

### 17.1. Vẽ CI theo đúng thang của điểm ước lượng

- Với trục **tỷ lệ (%)**, chuyển cả điểm lẫn hai cận CI cùng chuẩn 0–1 hoặc 0–100.
- Với trục **chênh (pp)**, điểm không tác động là **0 pp** và error bar nằm trên cùng trục chênh.
- Với trục **risk ratio**, mốc không tác động là **RR=1**, không phải 0.
- Với index, một CI nếu có phải dành cho **ước lượng index đã biến đổi**, không tự lấy CI mức tuyệt đối rồi ghi thành CI tăng trưởng.

Nếu cần **so chênh giữa hai kênh**, CI của **chính chênh** thường hữu ích hơn việc chỉ nhìn hai error bar riêng rồi đoán xem chúng có chồng lên nhau không.

## 18. Thiết kế màu, tick, grid và nhãn để trục dễ đọc

### 18.1. Tick là trợ giúp đọc giá trị, không phải trang trí

Một biểu đồ CVR 0–16% có thể có tick **0%, 4%, 8%, 12%, 16%**. Đặt các mốc đều nhau trên **linear scale**. Nếu trục là log scale, tick hợp lý có thể là **100, 1.000, 10.000** với khoảng cách hình học bằng nhau.

**Không đặt tick 0%, 5%, 10%, 13%, 14% cách đều nhau** trên trục tuyến tính rồi giả rằng mọi khoảng tick tương đương. Nếu thay đổi thang không tuyến tính, phải **nêu rõ phép biến đổi**.

### 18.2. Màu và ký hiệu của baseline

- **Đường giá trị chính**: nổi bật vừa phải.
- **Baseline lịch sử**: nét đứt, tên kỳ rõ.
- **Target**: nét chấm hoặc màu khác, nhãn **“Mục tiêu 13,0%”**.
- **Khoảng bất định**: error bar hoặc dải mờ có chú thích **“CI 95%”**, không tự gọi là “vùng dự báo”.
- **Giá trị âm/dương**: trục 0 và nhãn dấu rõ.

Màu nên đủ tương phản, đồng thời dùng **marker/kiểu nét/nhãn trực tiếp** để người xem không phải phân biệt chỉ bằng màu.

### 18.3. Trục, chú thích và accessibility

Khi bàn giao dashboard:

- Tên trục có **đại lượng và đơn vị**, ví dụ “Tỷ lệ hoàn tất onboarding trong 7 ngày (%)”.
- Độ dài thời gian và trạng thái dữ liệu **đã chốt/chưa chốt** được ghi.
- Có **mô tả bằng chữ hoặc bảng số** giúp người không xem hình vẫn hiểu điểm chính.
- Tránh nhồi nhãn lên từng điểm; chọn nhãn đầu/cuối, cực trị, mục tiêu và số chênh chính.
- Tránh dùng màu đỏ/xanh theo nghĩa “xấu/tốt” khi KPI có thể phụ thuộc bối cảnh.

## 19. Python: tạo bảng, khóa grain và kiểm tra mẫu số

Các đoạn mã sau dùng **pandas, NumPy và Matplotlib**. Dữ liệu ví dụ được nhúng vào mã, không cần file ngoài. Các khối có thể chạy **tuần tự trong cùng môi trường Python** có những thư viện tương ứng. Kết quả là hình minh họa, **không phải báo cáo đã QA dữ liệu thực**.

### 19.1. Tạo dữ liệu bốn cohort tuần

~~~python
import numpy as np
import pandas as pd

weekly_input = [
    ("2026-09-07", 1000, 110, 600,  84, 400, 52),
    ("2026-09-14", 1200, 132, 800, 104, 300, 33),
    ("2026-09-21",  800,  80, 700, 105, 500, 55),
    ("2026-09-28", 1000, 120, 900, 126, 300, 39),
]

rows = []
for week, wn, wx, an, ax, pn, px in weekly_input:
    rows.extend([
        (week, "Web", wn, wx),
        (week, "Ứng dụng", an, ax),
        (week, "Đối tác", pn, px),
    ])

df = pd.DataFrame(
    rows, columns=["week_start", "channel", "eligible", "completed"]
)
df["week_start"] = pd.to_datetime(
    df["week_start"], format="%Y-%m-%d"
)
df = df.sort_values(
    ["week_start", "channel"]
).reset_index(drop=True)

# Một cohort tuần × một kênh / dòng.
assert len(df) == 12
assert not df.duplicated(["week_start", "channel"]).any()
assert df["week_start"].nunique() == 4
assert df["channel"].nunique() == 3
assert df[["eligible", "completed"]].notna().all().all()
assert (df["eligible"] > 0).all()
assert (df["completed"] >= 0).all()
assert (df["completed"] <= df["eligible"]).all()

df["rate"] = df["completed"] / df["eligible"]
assert df["rate"].between(0, 1).all()
print(df.to_string(index=False))
~~~

**Kiểm tra grain** quan trọng hơn vẻ ngoài của hình. Nếu một JOIN nhân đôi người dùng trong kênh Web, tỷ lệ hoặc số lượng có thể bị méo dù biểu đồ vẫn vẽ được. Đối với dữ liệu thật, các `assert` chỉ là kiểm tra số học, không thay thế đối soát upstream.

### 19.2. Gộp đúng theo kênh và tuần

~~~python
by_channel = (
    df.groupby("channel", as_index=False)
      .agg(n=("eligible", "sum"), x=("completed", "sum"))
)
by_channel["rate"] = by_channel["x"] / by_channel["n"]

by_week = (
    df.groupby("week_start", as_index=False)
      .agg(n=("eligible", "sum"), x=("completed", "sum"))
      .sort_values("week_start")
      .reset_index(drop=True)
)
by_week["rate"] = by_week["x"] / by_week["n"]

expected_channel = {
    "Web": (4000, 442),
    "Ứng dụng": (3000, 419),
    "Đối tác": (1500, 179),
}
as_index = by_channel.set_index("channel")
for name, (n, x) in expected_channel.items():
    assert int(as_index.loc[name, "n"]) == n
    assert int(as_index.loc[name, "x"]) == x

np.testing.assert_array_equal(
    by_week["n"].to_numpy(), [2000, 2300, 2000, 2200]
)
np.testing.assert_array_equal(
    by_week["x"].to_numpy(), [246, 269, 240, 285]
)
assert int(by_week["n"].sum()) == 8500
assert int(by_week["x"].sum()) == 1040

overall_rate = by_week["x"].sum() / by_week["n"].sum()
assert np.isclose(overall_rate, 1040 / 8500)
print(by_channel.to_string(index=False))
print(by_week.to_string(index=False))
print("Overall completion rate:", f"{overall_rate:.2%}")
~~~

**Không** lấy `df.groupby("channel")["rate"].mean()` làm tỷ lệ gộp mặc định: mẫu số mỗi tuần trong bảng chính khác nhau, nên phải dùng **tổng tử số/tổng mẫu số**.

## 20. Python: cột bắt đầu tại 0 và biểu đồ chênh có gốc 0 pp

### 20.1. Biểu đồ cột so tỷ lệ từng kênh

~~~python
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

bars = by_channel.sort_values("rate").reset_index(drop=True)
fig, ax = plt.subplots(figsize=(9, 4))

ax.barh(bars["channel"], bars["rate"])
ax.set_xlim(0, 0.18)  # Zero baseline cho chiều dài cột.
ax.xaxis.set_major_formatter(PercentFormatter(xmax=1.0))
ax.set_xlabel("Tỷ lệ hoàn tất trong 7 ngày")
ax.set_title("Tỷ lệ hoàn tất theo kênh — bốn cohort tuần")
ax.grid(axis="x", alpha=0.20)
ax.set_axisbelow(True)

for y, row in enumerate(bars.itertuples(index=False)):
    label = f"{row.rate:.2%} ({row.x:,}/{row.n:,})"
    ax.text(row.rate + 0.002, y, label, va="center")

fig.tight_layout()
plt.show()
~~~

Trục lưu tỷ lệ theo thang **0–1**; `PercentFormatter(xmax=1.0)` chỉ đổi cách in nhãn. Không cần nhân tỷ lệ lên 100 trước khi đưa vào `barh`.

### 20.2. Biểu đồ chênh so Web có mốc 0 pp

~~~python
web_rate = float(as_index.loc["Web", "rate"])
delta = by_channel.copy()
delta["diff_pp"] = (delta["rate"] - web_rate) * 100
delta = delta.sort_values("diff_pp")

fig, ax = plt.subplots(figsize=(9, 4))
ax.barh(delta["channel"], delta["diff_pp"])
ax.axvline(0, linestyle="--", linewidth=1)
ax.set_xlabel("Chênh lệch so với Web (điểm phần trăm)")
ax.set_title("Khác biệt CVR theo kênh — Web = 0 pp")
ax.grid(axis="x", alpha=0.20)
ax.set_axisbelow(True)

for y, row in enumerate(delta.itertuples(index=False)):
    ax.text(
        row.diff_pp + 0.05, y,
        f"{row.diff_pp:+.2f} pp", va="center",
    )

app_pp = float(delta.set_index("channel").loc["Ứng dụng", "diff_pp"])
assert np.isclose(app_pp, 2.9166666667)
fig.tight_layout()
plt.show()
~~~

Ở biểu đồ thứ hai, **0 pp** là mức **bằng Web**, không phải tỷ lệ hoàn tất 0%. Biểu đồ này giúp đọc **khoảng cách** giữa kênh, nhưng không thể thay biểu đồ tỷ lệ khi cần thấy **mức tuyệt đối** của từng kênh.

## 21. Python: một đường hai cách đặt thang và đường baseline lịch sử

Giả định **baseline lịch sử 11,5%** và **target 13,0%** là hai tham chiếu đã chốt ngoài bộ dữ liệu chính. Mã sau gắn nhãn trực tiếp để người xem không nhầm chúng với **CVR 0%**.

~~~python
import matplotlib.dates as mdates
from matplotlib.ticker import PercentFormatter

historical_baseline = 0.115
business_target = 0.13

def plot_weekly_rate(ymin, ymax, title):
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(
        by_week["week_start"], by_week["rate"],
        marker="o", linewidth=2, label="Cohort tuần",
    )
    ax.axhline(
        historical_baseline,
        linestyle="--",
        label="Baseline lịch sử 11,5% (giả định)",
    )
    ax.axhline(
        business_target,
        linestyle=":",
        label="Target 13,0% (giả định)",
    )
    ax.set_ylim(ymin, ymax)
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.set_xlabel("Cohort bắt đầu tuần")
    ax.set_ylabel("Tỷ lệ hoàn tất trong 7 ngày")
    ax.set_title(title)
    ax.grid(axis="y", alpha=0.20)
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig, ax

plot_weekly_rate(
    0, 0.16,
    "CVR theo tuần — thang tổng quan 0–16%",
)
plt.show()

plot_weekly_rate(
    0.10, 0.145,
    "CVR theo tuần — thang phóng đại 10–14,5%",
)
plt.show()
~~~

**Hai hình dùng cùng dữ liệu.** Hình thứ hai phóng đại vùng biến động để người xem đánh giá các mốc 11,5% và 13%, chứ không làm tăng mức tác động thực.

### 21.1. Kiểm tra chênh so mốc

~~~python
first = float(by_week["rate"].iloc[0])
last = float(by_week["rate"].iloc[-1])
delta_first_last_pp = 100 * (last - first)
relative_change_pct = 100 * (last / first - 1)

gap_vs_history_pp = 100 * (
    overall_rate - historical_baseline
)
gap_vs_target_pp = 100 * (
    overall_rate - business_target
)

assert np.isclose(delta_first_last_pp, 0.65454545)
assert np.isclose(relative_change_pct, 5.32150776)
assert np.isclose(gap_vs_history_pp, 0.73529412)
assert np.isclose(gap_vs_target_pp, -0.76470588)
assert by_week.loc[1, "rate"] < by_week.loc[0, "rate"]

print("Cuối - đầu (pp):", delta_first_last_pp)
print("Cuối / đầu - 1 (%):", relative_change_pct)
print("Toàn kỳ - baseline lịch sử (pp):", gap_vs_history_pp)
print("Toàn kỳ - target (pp):", gap_vs_target_pp)
~~~

Chênh so **baseline lịch sử** và **target** ở đây chỉ là **mô tả**. Không gắn chữ “hiệu quả cải tiến” hoặc “tác động sản phẩm” nếu chưa có thiết kế nhận diện nguyên nhân.

## 22. Python: log scale và index gốc 100 — tách khỏi bảng chính

Hai đoạn sau là **tình huống độc lập**, giúp người học chọn thang khi dữ liệu có nhiều bậc độ lớn hoặc khi cần so tăng trưởng tương đối.

### 22.1. Log scale cho ba giá trị dương

~~~python
import matplotlib.pyplot as plt
import numpy as np

months = np.array([1, 2, 3])
positive_counts = np.array([100, 1000, 10000])
assert (positive_counts > 0).all()

fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(months, positive_counts, marker="o")
ax.set_yscale("log", base=10)
ax.set_xticks(months, ["Kỳ 1", "Kỳ 2", "Kỳ 3"])
ax.set_yticks([100, 1000, 10000])
ax.set_yticklabels(["100", "1.000", "10.000"])
ax.set_ylabel("Số lượt (thang log cơ số 10)")
ax.set_title("Ba mức cách nhau 10 lần trên trục log")
fig.tight_layout()
plt.show()
~~~

Mỗi bước **×10** có khoảng cách bằng nhau trên trục log. Trục này **không bắt đầu từ 0**, cũng không phù hợp để vẽ **giá trị âm hoặc 0** bằng log thông thường.

### 22.2. Chỉ số gốc 100 cho hai chuỗi doanh thu

~~~python
independent_revenue = pd.DataFrame({
    "period": [1, 2, 3, 4],
    "X_million_vnd": [100, 105, 95, 120],
    "Y_million_vnd": [20, 22, 23, 25],
})

for col in ["X_million_vnd", "Y_million_vnd"]:
    assert independent_revenue[col].iloc[0] != 0
    index_col = col.replace("_million_vnd", "_index")
    independent_revenue[index_col] = (
        100 * independent_revenue[col]
        / independent_revenue[col].iloc[0]
    )

assert independent_revenue["X_index"].tolist() == [
    100, 105, 95, 120
]
assert independent_revenue["Y_index"].tolist() == [
    100, 110, 115, 125
]

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(
    independent_revenue["period"],
    independent_revenue["X_index"],
    marker="o", label="Nhóm X",
)
ax.plot(
    independent_revenue["period"],
    independent_revenue["Y_index"],
    marker="s", label="Nhóm Y",
)
ax.axhline(100, linestyle="--", label="Kỳ gốc = 100")
ax.set_xticks([1, 2, 3, 4])
ax.set_xlabel("Kỳ")
ax.set_ylabel("Chỉ số doanh thu (kỳ 1 = 100)")
ax.set_title("So tăng trưởng tương đối, không so mức doanh thu")
ax.legend()
fig.tight_layout()
plt.show()
~~~

**Đừng đổi nhãn trục thành “triệu VND” cho index.** Nhóm Y có index 125 so với X 120, nhưng **X vẫn có doanh thu 120 triệu VND so với Y 25 triệu VND** ở kỳ cuối.

## 23. Python: kiểm tra lịch và phân biệt missing với zero

Với dữ liệu thật, bước QA đầu tiên không phải vẽ đường; đó là kiểm tra các **cohort tuần được mong đợi** có đủ bản ghi không. Mã sau chỉ kiểm tra đúng bảng bốn tuần đã có.

~~~python
expected_weeks = pd.date_range(
    start="2026-09-07",
    end="2026-09-28",
    freq="W-MON",
)
expected_channels = ["Web", "Ứng dụng", "Đối tác"]

expected_grid = pd.MultiIndex.from_product(
    [expected_weeks, expected_channels],
    names=["week_start", "channel"],
)
actual_grid = pd.MultiIndex.from_frame(
    df[["week_start", "channel"]]
)

missing_pairs = expected_grid.difference(actual_grid)
extra_pairs = actual_grid.difference(expected_grid)

assert len(expected_grid) == 12
assert len(missing_pairs) == 0
assert len(extra_pairs) == 0
assert not actual_grid.has_duplicates

# Tất cả cohort trong báo cáo đã đủ 7 ngày, theo GIẢ ĐỊNH.
assert df["completed"].sum() == 1040
assert df["eligible"].sum() == 8500
print("Calendar × channel QA: PASS")
~~~

Nếu cặp tuần–kênh thiếu, cần tra upstream để phân biệt:

- **0 người đủ điều kiện thật**, làm tỷ lệ không xác định;
- **Pipeline thiếu bản ghi**, cần để `NA`;
- **Cohort chưa đủ 7 ngày**, chưa được phép coi không hoàn tất;
- **Lỗi join hoặc nhầm múi giờ**, cần sửa trước khi lập biểu đồ.

Không tự biến toàn bộ trường hợp trên thành **0%** hoặc **điểm ở tuần liền trước**.

## 24. Một checklist thiết kế trục và baseline có thể tái dùng

| Nội dung | Câu hỏi trước khi publish | Ví dụ đáp án đúng |
| --- | --- | --- |
| **Câu hỏi nghiệp vụ** | So mức, so chênh, so tốc độ hay theo dõi xu hướng? | So CVR theo kênh, không so count. |
| **Đơn vị quan sát** | User, session, đơn, cửa hàng hay tuần? | Một người đủ điều kiện thuộc một cohort. |
| **Tử/mẫu** | Cả hai cùng điều kiện và cửa sổ? | Người hoàn tất trong 7 ngày / người đủ điều kiện. |
| **Trục x** | Nhóm rời rạc hay ngày thật? | Kênh với cột; datetime với đường. |
| **Trục y** | KPI nào, 0–1 hay 0–100? | Completion rate (%) từ tỷ lệ 0–1. |
| **Zero baseline** | Độ dài cột có cần xuất phát từ 0? | Có, với cột biểu thị mức CVR. |
| **Thang đo** | Linear/log/index có đáp ứng câu hỏi? | Linear cho CVR; log cho số dương qua bậc độ lớn. |
| **Trục phụ** | Có đang ghép hai đại lượng khác đơn vị tùy ý? | Tách hai hình số người và CVR. |
| **Đơn vị hiển thị** | %, pp, người, triệu VND hay chỉ số? | Chênh App-Web +2,92 pp. |
| **Baseline lịch sử** | Định nghĩa, quần thể và kỳ có tương đương? | 11,5% tháng 8, giả định tương đương. |
| **Target** | Mục tiêu được đặt khi nào, cho KPI nào? | 13,0% cùng KPI 7 ngày. |
| **Thời gian** | Có đủ kỳ và dữ liệu đã trưởng thành? | Bốn tuần bắt đầu 07/09–28/09. |
| **Missing** | Zero thật khác pipeline missing như thế nào? | Không tự fill missing thành 0. |
| **Bất định** | Có cần CI/SE và đúng cấu trúc độc lập? | Chú thích CI minh họa, không suy nhân quả. |
| **Truy cập được** | Có bảng/nhãn cho người khó đọc màu hoặc biểu đồ? | Nhãn giá trị, mẫu số và mô tả bằng chữ. |
| **Ra quyết định** | Kết luận mô tả hay nhân quả? | Đề xuất kiểm tra thêm, không quy nguyên nhân. |

### 24.1. Mẫu chú thích đặt ngay dưới hình

> **Nguồn:** dữ liệu giả định phục vụ học tập, bốn cohort tuần từ **07/09 đến 28/09/2026**; chỉ bao gồm người dùng đủ điều kiện đã có **đủ 7 ngày** theo dõi. **KPI:** tỷ lệ người hoàn tất onboarding trong bảy ngày trên người đủ điều kiện. **Đơn vị hiển thị:** %, chênh lệch báo bằng **điểm phần trăm**. **Tham chiếu:** baseline lịch sử giả định **11,5%** và target giả định **13,0%**. So sánh giữa kênh là **quan sát**, chưa xác định tác động nhân quả.

Chú thích ngắn như vậy giúp người xem hiểu **đường nào là số liệu, đường nào là mốc tham chiếu**, tránh đọc nhầm một đường mục tiêu thành kết quả thực tế.

## 25. Từ biểu đồ đến khuyến nghị có căn cứ

**Phát hiện thứ nhất — mức giữa nhóm:** Ứng dụng đạt **13,97%**, cao hơn Web **11,05%** khoảng **+2,92 pp**. Tuy nhiên Web có **442 người hoàn tất**, nhiều hơn **419** người ở Ứng dụng do Web có nhiều người đủ điều kiện hơn (**4.000 so với 3.000**). Vì vậy “kênh tốt nhất” phụ thuộc KPI: **tỷ lệ** hay **khối lượng**.

**Phát hiện thứ hai — xu hướng:** CVR theo cohort tuần lần lượt là **12,30%; 11,70%; 12,00%; 12,95%**. Cuối kỳ cao hơn đầu kỳ **+0,65 pp**, nhưng có một tuần giảm, nên không mô tả “tăng liên tục”.

**Phát hiện thứ ba — so baseline/target:** CVR cả bốn tuần **12,24%** cao hơn baseline lịch sử **11,5%** khoảng **+0,74 pp**, nhưng dưới target **13,0%** khoảng **−0,76 pp**.

**Những giới hạn phải nói cùng biểu đồ:** khác biệt theo kênh là quan sát, không có randomization; tỷ lệ có thể bị ảnh hưởng bởi cơ cấu người dùng và khác biệt nhu cầu; chuỗi bốn tuần ngắn và có thể chịu mùa vụ; baseline lịch sử phải được kiểm tra về tính tương đương. Khoảng tin cậy tính theo giả định độc lập không xử lý các rủi ro đó.

**Hành động hợp lý:** kiểm tra cùng định nghĩa KPI và tracking, đối soát cohort trưởng thành, xem phân khúc/quy mô từng kênh, bổ sung dữ liệu nhiều kỳ, và nếu doanh nghiệp định chuyển nguồn lực hoặc áp dụng tính năng mới, thiết kế **thử nghiệm có đối chứng** hoặc kế hoạch nhận diện nhân quả phù hợp trước khi gắn nhãn “tác động”.

## 26. Những sai lầm thường gặp

1. **Cắt đáy cột ở 10%** và để người xem suy rằng Ứng dụng cao gấp nhiều lần Web.
2. **Gọi baseline lịch sử là zero baseline của trục.** Một đường chuẩn 11,5% khác hoàn toàn mốc 0% trong mã hóa chiều dài.
3. **Gọi đường target là nhóm đối chứng.** Mục tiêu 13% là chuẩn kế hoạch, không phải một phản thực tế quan sát được.
4. **Lấy tỷ lệ của một kỳ chưa đủ 7 ngày** để so với kỳ đã trưởng thành.
5. **Đổi 0,1397 thành 13,97 rồi formatter phần trăm thêm lần nữa**, khiến nhãn sai 100 lần.
6. **Nhầm +2,92 pp với +2,92% tương đối.** Mức tương đối so Web là +26,40%.
7. **So số người hoàn tất và kết luận hiệu quả tỷ lệ.** Web cao về count nhưng thấp hơn Ứng dụng về rate.
8. **Dùng log scale với 0 hoặc số âm** mà không nói đã loại hay biến đổi các điểm đó.
9. **Dùng index gốc 100 để khẳng định chuỗi có chỉ số cao tạo nhiều doanh thu hơn.** Index so tốc độ tương đối, không phản ánh mức.
10. **Dùng trục kép không giải thích**, rồi nhìn hai đường trùng nhau mà suy tương quan hoặc quan hệ nhân quả.
11. **Dùng thang y khác nhau cho hai small multiples** nhưng mời người xem so chiều cao trực tiếp.
12. **Lấy trung bình tỷ lệ không trọng số** khi mẫu số các kỳ khác nhau.
13. **Điền `missing` thành 0%** và tạo điểm rơi giả trên đường.
14. **Gộp nhóm khác cơ cấu rồi quy mọi biến động cho hiệu suất trong nhóm.** Có thể xuất hiện hiệu ứng cơ cấu/Simpson.
15. **Lấy CI của một nhóm để suy CI của chênh** mà không tính phương sai phù hợp.
16. **Dùng p-value hoặc CI hẹp để gọi so kênh quan sát là nhân quả.** Bất định chọn mẫu không xóa confounding.
17. **Đổi target sau khi có kết quả mà không lưu vết.** Trục đúng số nhưng kết luận ra quyết định bị bóp méo.
18. **Không gắn nhãn đơn vị, kỳ, quần thể**, khiến hình chỉ có các con số trôi nổi.
19. **Dùng màu làm tín hiệu duy nhất** cho mức âm/dương hoặc đạt/chưa đạt mục tiêu.
20. **Đọc đường xu hướng có bốn điểm như dự báo dài hạn**, dù chưa có mô hình xu hướng, chu kỳ hay đánh giá sai số dự báo.

## 27. Bài tập vận dụng

**Bài 1–12** dùng đúng **bảng ba kênh × bốn cohort tuần** ở mục 3, cùng baseline lịch sử giả định 11,5% và target 13,0% nếu cần. **Bài 13–18** là những tình huống độc lập được nêu rõ; không cộng các tình huống đó vào bảng chính.

1. Vì sao câu hỏi “kênh nào có số người hoàn tất lớn nhất?” và “kênh nào có tỷ lệ hoàn tất lớn nhất?” cần hai trục giá trị khác nhau?
2. Tính tỷ lệ hoàn tất của Web, Ứng dụng, Đối tác và toàn bộ bốn tuần. Nêu tử số và mẫu số từng phép tính.
3. Tính chênh **Ứng dụng − Web** theo điểm phần trăm và tăng **% tương đối** lấy Web làm chuẩn.
4. Nếu biểu đồ cột cắt đáy tại **10%**, phần cột Web và Ứng dụng dài bao nhiêu pp? Tỷ số chiều dài nhìn thấy và tỷ số mức tỷ lệ thật là bao nhiêu?
5. Với bảng chính, gộp số người đủ điều kiện và hoàn tất theo từng tuần; tính CVR tuần đầu và tuần cuối. Xu hướng có tăng liên tục không?
6. Tính chênh theo **pp** và tương đối của CVR tuần cuối so với tuần đầu.
7. Tỷ lệ hoàn tất gộp 12,24% cao/thấp hơn baseline lịch sử 11,5% và target 13% bao nhiêu **pp**? Có thể suy tác động nhân quả từ chênh baseline không?
8. Một chart bar biểu diễn CVR cần bắt đầu trục nào ở 0? Có được sử dụng line chart trục 10%–14,5% không? Nếu có, cần thể hiện gì?
9. Giả sử dữ liệu lưu `0.1396667`, formatter phần trăm kỳ vọng thang 0–1. Giá trị nhãn đúng xấp xỉ là bao nhiêu? Nếu đã nhân giá trị lên 100 trước formatter, điều gì xảy ra?
10. Nêu khác biệt giữa **zero baseline của trục**, **baseline lịch sử**, **target**, **đối chứng A/B** và **index gốc 100**.
11. Nếu một người dùng có ba session nhưng chỉ một sự kiện onboarding hoàn tất, người đó đóng góp bao nhiêu vào KPI **theo người dùng** của bảng chính? Vì sao không được lấy session làm mẫu số?
12. Trong phép CI Wald minh họa cho Ứng dụng − Web, cận khoảng **[+1,34; +4,49] pp** có thể chứng minh đưa người dùng Web sang Ứng dụng sẽ tạo ra +2,92 pp không? Vì sao?
13. **Tình huống riêng:** tuần A có 10/100 người hoàn tất, tuần B có 180/900. Trung bình hai tỷ lệ là bao nhiêu, tỷ lệ gộp đúng cho một người bất kỳ là bao nhiêu?
14. **Tình huống riêng:** giá trị theo ba kỳ là 100, 1.000, 10.000. Trên thang tuyến tính và log, các khoảng cách được hiểu khác thế nào? Dùng log khi có giá trị 0 được không?
15. **Tình huống riêng:** doanh thu X từ 100 lên 120 triệu VND, Y từ 20 lên 25 triệu VND. Chỉ số cuối kỳ gốc 100 của mỗi nhóm là bao nhiêu? Nhóm nào tăng nhanh hơn theo % và nhóm nào lớn hơn theo mức doanh thu?
16. **Tình huống riêng:** sản phẩm A +8 triệu, B −15 triệu, C +4 triệu lợi nhuận so với baseline. Thiết kế trục nào phù hợp và ý nghĩa của 0 là gì?
17. **Tình huống riêng:** kênh H luôn 20%, L luôn 5%; cơ cấu từ 800 H/200 L chuyển thành 200 H/800 L. Tính CVR gộp hai kỳ; có thể nói từng kênh giảm hiệu suất không?
18. **Tình huống riêng:** kỳ 21/09 không có bản ghi do pipeline chậm. Có được điền tỷ lệ 0% và nối đường không? Nêu cách biểu diễn trung thực.
19. Nêu ba rủi ro khi đặt **người dùng đủ điều kiện** và **CVR** trên hai trục y với phạm vi tùy ý. Đề xuất cách hiển thị dễ đọc hơn.
20. Viết một đoạn báo cáo gồm **phát hiện so nhóm, xu hướng, so baseline/target, giới hạn, bước hành động tiếp theo**, không phóng đại độ dốc hoặc suy nguyên nhân.

### Tự đối chiếu

1. **Count** dùng trục “người hoàn tất”, cho Web **442** cao nhất; **rate** dùng trục tỷ lệ **người hoàn tất / người đủ điều kiện**, cho Ứng dụng **13,97%** cao nhất. Hai câu hỏi khác nhau.
2. Web **442/4.000 = 11,05%**; Ứng dụng **419/3.000 ≈ 13,97%**; Đối tác **179/1.500 ≈ 11,93%**; chung **1.040/8.500 ≈ 12,24%**.
3. Chênh \((419/3000)-(442/4000)\approx\mathbf{+2,9167\text{ pp}}\), làm tròn **+2,92 pp**. Tăng tương đối \([(419/3000)/(442/4000)-1]\times100\approx\mathbf{+26,40\%}\).
4. Nếu đáy 10%, phần hiển thị Web **1,05 pp**, App khoảng **3,9667 pp**, tỷ số chiều dài **3,78**. Nhưng tỷ số mức thật \(13,9667/11,05\approx\mathbf{1,26}\), nên trục bị cắt dễ phóng đại khác biệt thị giác.
5. Bốn tuần lần lượt **246/2.000 = 12,30%**, **269/2.300 ≈ 11,70%**, **240/2.000 = 12,00%**, **285/2.200 ≈ 12,95%**. Không tăng đều: tuần thứ hai **giảm** so tuần đầu.
6. Chênh cuối − đầu \((285/2200-246/2000)\times100\approx\mathbf{+0,65\text{ pp}}\); thay đổi tương đối \((285/2200)/(246/2000)-1\approx\mathbf{+5,32\%}\).
7. Toàn kỳ **12,2353%**; hơn baseline 11,5% khoảng **+0,74 pp**; thấp hơn target 13% khoảng **−0,76 pp**. Đây là chênh mô tả; baseline lịch sử **không tự là đối chứng nhân quả**.
8. Trục **giá trị mã hóa chiều dài cột** nên bắt đầu tại 0%. Với **đường**, có thể dùng 10%–14,5% nếu ghi rõ **trục được phóng đại**, cùng tỷ lệ điểm và chú thích mục tiêu/baseline, không nói mức biến động tăng do hình trông dốc.
9. `0.1396667` hiển thị khoảng **13,97%** với formatter `xmax=1`. Nếu đưa `13.96667` vào formatter đó, nhãn sẽ khoảng **1.396,67%**, sai gấp 100 lần.
10. Zero baseline là **gốc mã hóa trục**; baseline lịch sử là **mức đo kỳ trước**; target là **ngưỡng kế hoạch**; đối chứng A/B là **nhóm phân bổ/so sánh đồng thời theo thiết kế**; index gốc 100 là **chuẩn hóa từng chuỗi theo giá trị kỳ gốc**.
11. Một người dùng đã hoàn tất trong cửa sổ 7 ngày đóng góp **1 ở tử số và 1 ở mẫu số** của KPI theo người. Ba session không tạo ra ba người dùng độc lập hoặc ba mẫu số.
12. **Không.** Đây là CI của **chênh quan sát giữa kênh** theo giả định Bernoulli độc lập; cơ cấu người dùng/kênh có thể gây confounding và không có randomization cho thao tác chuyển kênh.
13. Trung bình tỷ lệ không trọng số \((10\%+20\%)/2=\mathbf{15\%}\); tỷ lệ gộp \((10+180)/(100+900)=\mathbf{19\%}\). **19%** trả lời câu hỏi về một người bất kỳ trong 1.000 người.
14. Thang tuyến tính cho chênh **900** và **9.000**, nên khoảng thứ hai lớn gấp 10; log cơ số 10 cho hai khoảng bằng nhau vì đều nhân **10 lần**. Log thông thường **không định nghĩa ở 0**.
15. Index X \(120/100\times100=\mathbf{120}\); Y \(25/20\times100=\mathbf{125}\). Y tăng **25%**, X tăng **20%**, nhưng X có mức **120 triệu VND** lớn hơn Y **25 triệu VND**.
16. Dùng **diverging bar** với mốc **0 triệu VND thay đổi**: A và C dương, B âm; gốc 0 nghĩa **không tăng/giảm so baseline**, không phải lợi nhuận tuyệt đối bằng 0.
17. Kỳ 1: \( (160+10)/1000=\mathbf{17\%}\); kỳ 2: \( (40+40)/1000=\mathbf{8\%}\). Mỗi kênh vẫn giữ **20%** và **5%**; tỷ lệ gộp giảm do **thay cơ cấu**.
18. Không. Trạng thái là **missing/chưa đủ dữ liệu**, không phải tỷ lệ thật 0%. Cần đánh dấu NA, kiểm tra pipeline, giữ khoảng trống hoặc ghi chú rõ nếu nội suy phục vụ mục tiêu riêng.
19. Ví dụ: có thể chọn hai thang cho đường **trùng nhau giả**, người xem nhầm độ dốc là tương quan, hoặc quên mẫu số và đơn vị. Nên tách **hai biểu đồ chia sẻ trục thời gian**, hoặc một biểu đồ CVR kèm bảng số người.
20. Ví dụ: “Trong 8.500 người đủ điều kiện thuộc bốn cohort tuần giả định, Ứng dụng có tỷ lệ hoàn tất **13,97%**, cao hơn Web **11,05%** khoảng **+2,92 pp**, nhưng Web có nhiều người hoàn tất hơn (**442 so với 419**). CVR chung theo tuần là **12,30%; 11,70%; 12,00%; 12,95%**, nên cuối kỳ cao hơn đầu kỳ nhưng không tăng liên tục. CVR tổng **12,24%** cao hơn baseline lịch sử giả định **11,5%** khoảng **+0,74 pp**, vẫn dưới target **13%** khoảng **−0,76 pp**. Đây là so sánh mô tả, chưa chứng minh nhân quả; cần đối soát tracking, cohort, cơ cấu kênh và theo dõi thêm trước khi điều chỉnh chiến lược.”

## Ghi nhớ

**Trục, thang đo, đơn vị và baseline là một phần của lập luận phân tích, không chỉ là trang trí biểu đồ.** Với **cột biểu thị mức**, bắt đầu trục giá trị tại **0** để chiều dài không phóng đại; với **đường**, có thể phóng đại trục để đọc biến động nhưng phải ghi rõ phạm vi. Dùng **linear** khi quan tâm chênh tuyệt đối, **log** khi quan tâm tỷ số trên dữ liệu dương nhiều bậc độ lớn, và **index gốc 100** khi so tăng trưởng tương đối chứ không so quy mô. Phân biệt **zero baseline, baseline lịch sử, đối chứng, target**, tính tỷ lệ bằng **tổng tử số/tổng mẫu số**, ghi rõ **%, pp, người, tiền** và không điền **missing thành 0**. Một biểu đồ đáng tin giúp người xem thấy đúng mức độ dữ liệu, đọc được giới hạn và đưa ra quyết định dựa trên căn cứ thay vì độ dốc hay chiều dài bị điều chỉnh.
