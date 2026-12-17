# Kiểm tra tỷ lệ trả lời theo câu và theo nhóm trên đúng tập đủ điều kiện

> **Chương:** Xác suất và lấy mẫu  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao “bao nhiêu phần trăm trả lời?” không có một mẫu số duy nhất?

Một nền tảng cho thuê khảo sát khách hàng và báo cáo ba kết quả:

- “70% trả lời câu về trải nghiệm ứng dụng.”
- “71,43% trả lời câu về trải nghiệm thuê.”
- “50% trả lời câu về hỗ trợ.”

Ba tỷ lệ này **chỉ có thể hiểu đúng khi biết ai được phép và có cơ hội trả lời từng câu**. Câu trải nghiệm thuê chỉ dành cho khách đã hoàn tất ít nhất một đơn đủ điều kiện; câu đánh giá hỗ trợ chỉ dành cho khách đã liên hệ hỗ trợ. Nếu chia tất cả số câu trả lời cho **tổng người được mời khảo sát**, hai câu hỏi có điều kiện sẽ bị đánh giá thấp không có căn cứ.

Mặt khác, nếu dùng **chỉ những người thực sự đã điền câu đó** làm mẫu số, tỷ lệ sẽ luôn là 100% và không còn đo việc bỏ trả lời. Nếu bảng phân tích chỉ lưu **các câu có câu trả lời**, người chưa trả lời sẽ biến mất khỏi dữ liệu, khiến việc tính tỷ lệ đúng **không thể thực hiện**.

Bài học giải quyết hai cấp độ:

1. **Theo câu hỏi:** Trong những người **đủ điều kiện cho câu ấy**, có bao nhiêu người có câu trả lời được ghi nhận hợp lệ?
2. **Theo nhóm:** Trong từng kênh hoặc phân khúc **thuộc tập đủ điều kiện của chính câu ấy**, bao nhiêu người trả lời? Tổng theo nhóm có khớp tổng theo câu không?

Khái niệm then chốt là **đúng tập đủ điều kiện (eligible set)**. Một ô trống vì **không được hỏi theo nhánh khảo sát** khác hẳn ô trống vì **được hỏi nhưng không trả lời**.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **khung khảo sát**, người đủ điều kiện, câu áp dụng được, câu đã hiển thị và câu đã trả lời.
- Định nghĩa tử số/mẫu số cho **tỷ lệ theo câu**, **tỷ lệ theo phân khúc**, **tỷ lệ toàn bộ cơ hội hỏi**, và **tỷ lệ người có ít nhất một câu trả lời**.
- Tạo bảng dữ liệu **người × câu hỏi** mà vẫn giữ các dòng không trả lời.
- Phân biệt thiếu do **skip logic** với **item nonresponse**, từ chối trả lời, dữ liệu lỗi và câu không được hiển thị.
- Tính toán/đối soát bằng Python/pandas hoặc R, kiểm tra mã nhóm thiếu và trường hợp mẫu số bằng 0.
- Nhận diện thiên lệch không trả lời, hạn chế khi so sánh nhóm và vai trò của xác suất lấy mẫu/trọng số.

## 2. Phân biệt năm tầng quần thể trong quy trình khảo sát

Cùng một câu Q2 nhưng số lượng ở mỗi tầng có thể khác nhau:

| Tầng | Câu hỏi kiểm soát | Ví dụ |
| --- | --- | --- |
| **Khung nguồn (frame)** | Những hồ sơ nào đã được đưa vào danh sách xử lý? | 12 dòng dữ liệu mời khảo sát |
| **Đủ điều kiện khảo sát (survey eligible)** | Ai thuộc cohort, không phải test và đủ điều kiện được mời? | 10 khách hợp lệ |
| **Câu hỏi áp dụng (question applicable)** | Ai thuộc đúng nhánh có thể trả lời Q2? | 7 khách đã hoàn tất thuê |
| **Câu đã được hiển thị/đề nghị trả lời (shown/offered)** | Với người đủ điều kiện, giao diện thực sự đã hiển thị Q2 chưa? | Giả định cả 7 đã được hiển thị |
| **Câu có trả lời hợp lệ (answered)** | Bao nhiêu người gửi giá trị có thể dùng theo hợp đồng câu hỏi? | 5 khách |

Điều kiện đủ ở từng tầng được **xác định bằng bằng chứng độc lập**:

- Tư cách khách thuộc cohort lấy từ bảng khách hoặc sự kiện thuê đã chốt.
- Điều kiện “đã hoàn tất thuê” lấy từ hệ thống giao dịch, không tự suy từ việc có điền Q2.
- Điều kiện “đã liên hệ hỗ trợ” lấy từ lịch sử liên hệ, không tự suy từ việc có điền Q3.
- Trạng thái hiển thị câu lấy từ quy trình khảo sát hoặc log giao diện nếu có.
- Trạng thái trả lời dựa trên bản ghi câu trả lời đã kiểm tra hợp lệ, không dựa trên cột có tồn tại trong bảng.

### Ba khoảng trống cần gọi đúng tên

1. **Structural missing / not applicable:** người không thuộc nhánh câu hỏi; không đưa vào mẫu số tỷ lệ trả lời theo câu.
2. **Item nonresponse:** người đủ điều kiện, câu đã được hiển thị nhưng không có trả lời được chấp nhận; **đưa vào mẫu số**, không đưa vào tử số.
3. **Unknown eligibility / not shown:** chưa biết có đủ điều kiện hay chưa, hoặc đủ điều kiện nhưng log cho thấy câu không được hiển thị. Phải báo riêng để không biến lỗi thiết kế/kỹ thuật thành “khách không hợp tác”.

Trong một số thiết kế, có thể tính **tỷ lệ trên mọi người đủ điều kiện** và **tỷ lệ có điều kiện đã thấy câu**; chúng trả lời hai câu hỏi khác nhau. Không được đổi mẫu số giữa các kỳ mà vẫn giữ nguyên tên KPI.

## 3. Chốt định nghĩa metric trước khi tính

Bài sử dụng quy ước minh họa cho **một khảo sát khách thuê**, không mặc định là chuẩn duy nhất cho mọi hệ thống khảo sát.

| Thành phần | Quy ước của bài |
| --- | --- |
| Đơn vị của tỷ lệ theo câu | **Một người × một câu** trong một đợt khảo sát |
| Đơn vị của tỷ lệ trả lời ít nhất một câu | **Một người** |
| Khung nguồn | 12 khách/mã phản hồi duy nhất |
| Khảo sát đủ điều kiện | Đã được mời, thuộc cohort thuê tháng 6/2026 và không phải dữ liệu test |
| Q1 — trải nghiệm ứng dụng | Mọi người đủ điều kiện khảo sát |
| Q2 — trải nghiệm thuê | Chỉ người đủ điều kiện khảo sát **và đã hoàn tất thuê** |
| Q3 — trải nghiệm hỗ trợ | Chỉ người đủ điều kiện khảo sát **và đã liên hệ hỗ trợ** |
| Thang trả lời Q1/Q2/Q3 | Số nguyên **1–5**, một câu có tối đa một trả lời cuối hợp lệ/người |
| Ô trống/NA trong giá trị câu trả lời | Chưa có trả lời ghi nhận cho câu đó |
| Câu đủ điều kiện được hiển thị | Trong **bộ mẫu**, giả định tất cả câu đủ điều kiện đều đã hiển thị |
| Kênh phân tích | **organic**, **paid**, hoặc **MISSING_KEY** nếu không có mã nguồn |
| Trọng số | Chưa áp dụng trọng số khảo sát; mỗi người đủ điều kiện cho câu đóng góp 1 vào mẫu số |
| Nguồn dữ liệu | Một bản snapshot giả định nhất quán của khách, trạng thái nhánh và câu trả lời |

**Toàn bộ dữ liệu dưới đây là giả định phục vụ học tập.** Không phải hành vi thực của bất kỳ khách hàng nào.

Trong ví dụ, câu trả lời số **1** vẫn là **một câu đã trả lời hợp lệ**, dù người tham gia đánh giá tiêu cực. “Có trả lời” không đồng nghĩa “đánh giá cao”.

Nếu hệ thống cho phép giá trị **“không muốn trả lời”**, phải tách ít nhất hai metric: **đã đưa ra lựa chọn/hoàn thành tương tác** và **có trả lời nội dung (substantive response)**. Tùy mục đích, lời từ chối có thể được tính là một phản hồi đối với form nhưng **không** là điểm đánh giá hợp lệ 1–5. Bài này chỉ tính điểm 1–5 là **answered**.

## 4. Bộ dữ liệu giả định: 12 khách, 3 câu và những nhánh khác nhau

### 4.1. Khung người được mời

Hai hàng S11, S12 được giữ trong **khung dữ liệu thô** để kiểm tra phạm vi; chúng **không** được tính vào KPI vì không thuộc tập đủ điều kiện của khảo sát.

| user_id | channel | in_cohort | is_test | completed_rental | contacted_support |
| --- | --- | --- | --- | --- | --- |
| S01 | organic | True | False | True | False |
| S02 | organic | True | False | True | True |
| S03 | organic | True | False | True | False |
| S04 | organic | True | False | False | True |
| S05 | paid | True | False | True | True |
| S06 | paid | True | False | True | False |
| S07 | paid | True | False | True | True |
| S08 | paid | True | False | False | True |
| S09 | **thiếu** | True | False | True | False |
| S10 | **thiếu** | True | False | False | True |
| S11 | organic | **False** | False | True | False |
| S12 | paid | True | **True** | True | True |

Giả sử **cả 12 hồ sơ đều có invited=True** trong dữ liệu nguồn, nhưng chỉ **10 người S01–S10** đáp ứng các điều kiện tham gia. Việc S11 có trả lời không biến người này thành một thành viên của cohort; việc S12 là dữ liệu test phải được loại trước khi tính KPI.

Kênh **thiếu** được giữ lại là nhóm kỹ thuật **MISSING_KEY** trong báo cáo. Không tự gán S09/S10 về organic hoặc paid.

### 4.2. Điểm khảo sát ghi nhận

Dấu “—” tương ứng với **NA/chưa có điểm hợp lệ**. Các ô có câu trả lời ở S11/S12 tồn tại trong bảng thô nhưng không được đưa vào KPI của cohort đúng phạm vi.

| user_id | Q1 — ứng dụng | Q2 — trải nghiệm thuê | Q3 — hỗ trợ |
| --- | ---: | ---: | ---: |
| S01 | 5 | 5 | — |
| S02 | 4 | — | 5 |
| S03 | — | 4 | — |
| S04 | 3 | — | — |
| S05 | 2 | 2 | 4 |
| S06 | 4 | 3 | — |
| S07 | — | — | 1 |
| S08 | 5 | — | — |
| S09 | 4 | 4 | — |
| S10 | — | — | — |
| S11 | 5 | 4 | — |
| S12 | 1 | 1 | 1 |

**Kiểm tra phạm vi:**

- Có **12** hàng khung, **10** khách đủ điều kiện khảo sát: S01–S10.
- Q1 áp dụng cho **10** người.
- Q2 chỉ áp dụng cho những người có completed_rental=True trong S01–S10: **S01, S02, S03, S05, S06, S07, S09**, tổng **7**.
- Q3 chỉ áp dụng cho những người có contacted_support=True trong S01–S10: **S02, S04, S05, S07, S08, S10**, tổng **6**.
- Trong dữ liệu thô có **5 ô có điểm hợp lệ nhưng không nằm trong tập đủ điều kiện khảo sát**: 2 ô của S11 và 3 ô của S12. Chúng phải được cảnh báo/cách ly khỏi KPI, không âm thầm tính vào.

### 4.3. Bảng trạng thái chi tiết theo câu

Đọc bảng sau như một **ma trận áp dụng và trả lời**, không phải bảng điểm trung bình:

| user_id | Q1 áp dụng/trả lời? | Q2 áp dụng/trả lời? | Q3 áp dụng/trả lời? |
| --- | --- | --- | --- |
| S01 | Có / Có | Có / Có | Không áp dụng |
| S02 | Có / Có | Có / **Không** | Có / Có |
| S03 | Có / **Không** | Có / Có | Không áp dụng |
| S04 | Có / Có | Không áp dụng | Có / **Không** |
| S05 | Có / Có | Có / Có | Có / Có |
| S06 | Có / Có | Có / Có | Không áp dụng |
| S07 | Có / **Không** | Có / **Không** | Có / Có |
| S08 | Có / Có | Không áp dụng | Có / **Không** |
| S09 | Có / Có | Có / Có | Không áp dụng |
| S10 | Có / **Không** | Không áp dụng | Có / **Không** |

Ở S04, Q2 trống **vì không áp dụng**; ở S02, Q2 trống **vì người đủ điều kiện không trả lời**. Hai ô trống giống nhau trong Excel nhưng phải được xử lý **khác nhau** về mẫu số.

## 5. Công thức đúng cho tỷ lệ trả lời từng câu

Ký hiệu:

- \(U\): tập người trong khung khảo sát đã chốt.
- \(E_{iq}\in\{0,1\}\): người \(i\) **đủ điều kiện** cho câu \(q\).
- \(S_{iq}\in\{0,1\}\): câu \(q\) đã **hiển thị** với người \(i\).
- \(A_{iq}\in\{0,1\}\): người \(i\) có **câu trả lời hợp lệ** cho câu \(q\).

Trong một luồng ghi nhận đáng tin, nếu một câu trả lời thuộc phạm vi khảo sát chính thức thì thông thường \(A_{iq}=1\) phải kéo theo \(E_{iq}=1\) và \(S_{iq}=1\). Dòng có câu trả lời ngoài phạm vi phải được đưa vào danh sách ngoại lệ, không tự biến điều kiện eligibility thành TRUE.

### 5.1. Tỷ lệ trên mọi người đủ điều kiện cho câu

\[
r_q^{\text{eligible}}
=\frac{\sum_{i\in U} E_{iq}S_{iq}A_{iq}}
       {\sum_{i\in U} E_{iq}},
\qquad \sum_i E_{iq}>0.
\]

Đây là tỷ lệ **người đủ điều kiện có câu trả lời hợp lệ được ghi nhận**. Nó gồm cả tổn thất do không hiển thị nếu hệ thống có lỗi, nên cũng là một chỉ số **hoàn thành từ tập đủ điều kiện**, không chỉ hành vi tự nguyện trả lời.

Trong bộ mẫu, **mọi câu đủ điều kiện đều được giả định hiển thị** (\(S_{iq}=E_{iq}\)), do đó:

\[
r_q^{\text{eligible}}
=\frac{\text{số trả lời hợp lệ cho }q}
       {\text{số người đủ điều kiện cho }q}.
\]

### 5.2. Tỷ lệ trên những người thực sự thấy câu

\[
r_q^{\text{shown}}
=\frac{\sum_i E_{iq}S_{iq}A_{iq}}
       {\sum_i E_{iq}S_{iq}},
\qquad \sum_i E_{iq}S_{iq}>0.
\]

Hai tỷ lệ **bằng nhau trong bộ mẫu** vì \(S=E\). Trong dữ liệu thật, nếu câu đủ điều kiện bị ẩn do lỗi giao diện, tỷ lệ trên **eligible** và trên **shown** khác nhau; phải trình bày rõ lựa chọn mẫu số.

### 5.3. Độ bao phủ hiển thị

\[
\text{display coverage}_q
=\frac{\sum_i E_{iq}S_{iq}}{\sum_i E_{iq}}.
\]

Nếu cả ba tỷ lệ được tính trên cùng định nghĩa và các trạng thái hợp lệ, ta có:

\[
r_q^{\text{eligible}}
=\text{display coverage}_q\times r_q^{\text{shown}}.
\]

**Tách coverage và response** giúp không quy lỗi sản phẩm khảo sát cho sự thiếu hợp tác của người trả lời. Đối với bài, coverage là **100% theo giả định có chủ ý**, không phải một kết quả đo được từ log thật.

## 6. Tính tay tỷ lệ theo câu: 7/10, 5/7 và 3/6

### Q1 — Đánh giá ứng dụng

- **Mẫu số:** toàn bộ 10 khách đủ điều kiện khảo sát S01–S10.
- **Tử số:** S01, S02, S04, S05, S06, S08, S09 có điểm hợp lệ: **7**.
- **Tỷ lệ:** \(7/10=\boxed{70\%}\).

S03, S07, S10 đủ điều kiện và giả định đã thấy Q1 nhưng không có điểm. Chúng **phải nằm trong mẫu số**.

### Q2 — Đánh giá trải nghiệm thuê

- **Mẫu số:** 7 khách đã hoàn tất thuê và đủ điều kiện khảo sát.
- **Tử số:** S01, S03, S05, S06, S09: **5**.
- **Tỷ lệ:** \(5/7\approx\boxed{71{,}43\%}\).

S02 và S07 đủ điều kiện nhưng không trả lời. S04, S08, S10 **không hoàn tất thuê** nên Q2 không áp dụng: **không** đưa họ vào mẫu số. Hai trường hợp S11/S12 không thuộc cohort phân tích dù có ô Q2 chứa điểm.

### Q3 — Đánh giá hỗ trợ

- **Mẫu số:** 6 khách đã liên hệ hỗ trợ trong tập khảo sát hợp lệ.
- **Tử số:** S02, S05, S07: **3**.
- **Tỷ lệ:** \(3/6=\boxed{50\%}\).

S04, S08, S10 đủ điều kiện nhưng không trả lời Q3.

| Câu | Đủ điều kiện | Đã hiển thị (giả định) | Có trả lời | Không trả lời trong nhóm đủ điều kiện | Tỷ lệ trên đủ điều kiện |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q1 | **10** | 10 | **7** | 3 | **70,00%** |
| Q2 | **7** | 7 | **5** | 2 | **71,43%** |
| Q3 | **6** | 6 | **3** | 3 | **50,00%** |
| **Tổng cơ hội hỏi** | **23** | 23 | **15** | 8 | **65,22%** |

**Tổng 23** là **23 cơ hội người × câu**, **không phải 23 người khác nhau**. Cùng một khách có thể đóng góp tới ba cơ hội; vì vậy đây là một tỷ lệ mô tả về **cơ hội hỏi**, không thể giả định 23 quan sát độc lập khi tính sai số chuẩn.

## 7. Tỷ lệ theo nhóm: mỗi hàng phải có đúng mẫu số của câu đó

Giả sử muốn xem tỷ lệ trả lời theo **kênh thu hút ban đầu**. Đơn vị nhóm là người, không phải lượt thuê; S09/S10 có channel thiếu nên vẫn thuộc nhóm **MISSING_KEY**.

### 7.1. Q1 theo nhóm

| Kênh | Người đủ điều kiện Q1 | Người trả lời Q1 | Tỷ lệ |
| --- | ---: | ---: | ---: |
| organic | 4 | 3 | 75,00% |
| paid | 4 | 3 | 75,00% |
| MISSING_KEY | 2 | 1 | 50,00% |
| **Tổng** | **10** | **7** | **70,00%** |

### 7.2. Q2 theo nhóm

| Kênh | Người đủ điều kiện Q2 | Người trả lời Q2 | Tỷ lệ |
| --- | ---: | ---: | ---: |
| organic | 3 | 2 | 66,67% |
| paid | 3 | 2 | 66,67% |
| MISSING_KEY | 1 | 1 | 100,00% |
| **Tổng** | **7** | **5** | **71,43%** |

**Không được** lấy 2/4 để báo tỷ lệ trả lời Q2 của organic nếu **một người organic không đủ điều kiện Q2**. Dù cả hai công thức đều có thể xuất hiện trong dashboard, chúng đo hai thứ khác nhau:

- \(2/3\): trả lời **trong số những khách organic được phép trả lời Q2**.
- \(2/4\): khách organic **trong toàn bộ tập khảo sát** có trả lời Q2; đây là **tỷ lệ bao phủ câu Q2 trên tập organic**, chịu ảnh hưởng cả điều kiện hoàn tất thuê.

### 7.3. Q3 theo nhóm

| Kênh | Người đủ điều kiện Q3 | Người trả lời Q3 | Tỷ lệ |
| --- | ---: | ---: | ---: |
| organic | 2 | 1 | 50,00% |
| paid | 3 | 2 | 66,67% |
| MISSING_KEY | 1 | 0 | 0,00% |
| **Tổng** | **6** | **3** | **50,00%** |

Tỷ lệ **0/1 = 0%** cho MISSING_KEY ở Q3 là xác định vì có **một người đủ điều kiện thực sự** nhưng không có trả lời. Nếu một kênh không có bất kỳ người nào đủ điều kiện Q3, mẫu số là **0** và tỷ lệ phải là **NA/không xác định**, không phải 0%.

### 7.4. Quy tắc đối soát theo câu

Với mỗi câu \(q\):

\[
\sum_g n_{q,g}=n_q,\qquad
\sum_g a_{q,g}=a_q,
\]

trong đó:

- \(n_{q,g}\) là số **đủ điều kiện** của câu \(q\) tại nhóm \(g\).
- \(a_{q,g}\) là số **trả lời hợp lệ** của câu \(q\) tại nhóm \(g\).

Để đúng, mỗi người thuộc **đúng một nhóm ở chiều phân tích đang chọn**, gồm cả nhóm khóa thiếu hoặc chưa ánh xạ. Nếu một người nằm ở nhiều nhóm do JOIN hoặc phân khúc chồng lấn, tổng nhóm không còn bằng tổng chung; phải xây quy tắc phân bổ hoặc báo rõ nhóm không loại trừ nhau.

## 8. Đừng nhầm “tỷ lệ cơ hội hỏi” với “tỷ lệ người trả lời khảo sát”

Trong ví dụ có **10 người đủ điều kiện**, nhưng tổng 23 cơ hội vì các câu có điều kiện áp dụng khác nhau.

### 8.1. Tỷ lệ trả lời trên tất cả cơ hội đủ điều kiện

\[
r_{\text{opportunity}}
=\frac{\text{tổng ô trả lời hợp lệ trên các cặp đủ điều kiện}}
       {\text{tổng cặp người × câu đủ điều kiện}}
=\frac{15}{23}
\approx\boxed{65{,}22\%}.
\]

Có thể xem đây là weighted average các tỷ lệ Q1–Q3, với trọng số **số cơ hội đủ điều kiện của từng câu**:

\[
\frac{10(7/10)+7(5/7)+6(3/6)}{10+7+6}
=\frac{15}{23}.
\]

Trung bình cộng của ba tỷ lệ theo câu:

\[
\frac{70\%+71{,}43\%+50\%}{3}
\approx\boxed{63{,}81\%}
\]

là một metric khác, cho **mỗi câu trọng số bằng nhau**. Nó không đại diện cho một cơ hội hỏi được chọn ngẫu nhiên từ 23 cơ hội.

### 8.2. Tỷ lệ khách có ít nhất một câu trả lời

Những khách có ít nhất một câu trả lời thuộc phạm vi khảo sát: **S01–S09**, ngoại trừ **không có ngoại lệ trong khoảng ấy**; S10 không trả lời câu nào.

\[
r_{\text{any response}}
=\frac{9\ \text{khách có ít nhất một câu hợp lệ}}
       {10\ \text{khách đủ điều kiện khảo sát}}
=\boxed{90\%}.
\]

**90% không phải 65,22%** vì tử số và mẫu số đo **người** thay vì **cơ hội hỏi**. Nó cũng chưa chắc là “response rate” theo tiêu chuẩn phân loại hoàn thành khảo sát của tổ chức: có nơi cần hoàn thành tối thiểu số câu, đạt các trang bắt buộc hoặc có kết quả tiếp cận/invitation disposition xác thực.

Nên đặt tên metric rõ, ví dụ:

- `item_answer_rate_eligible`: answered/eligible theo câu.
- `item_answer_rate_shown`: answered/shown theo câu.
- `eligible_opportunity_completion`: tổng answered/tổng eligible opportunities.
- `at_least_one_answer_rate`: số người có ít nhất một điểm hợp lệ/tổng người đủ điều kiện khảo sát.
- `survey_completion_rate`: chỉ dùng sau khi có **quy tắc hoàn tất khảo sát cụ thể**, không mặc nhiên bằng các metric trên.

## 9. Bảng dữ liệu đúng: một dòng người × câu, giữ cả ô trống

Một bảng chỉ có các câu trả lời đã gửi như sau **không đủ** để tính mẫu số:

~~~text
respondent_id | question | answer
S01           | Q1       | 5
S01           | Q2       | 5
...
~~~

Bảng này biết **ai trả lời**, nhưng không biết **ai không trả lời**, ai không thuộc nhánh Q2/Q3 hoặc ai bị loại khỏi khảo sát. Cần kết hợp với **khung khách đã mời** và **metadata quy tắc câu hỏi**.

Cấu trúc chuẩn hóa nên có:

| Trường | Ý nghĩa |
| --- | --- |
| `survey_wave_id` | Đợt khảo sát/phiên bản form |
| `respondent_id` | Khóa người trong đợt; phải duy nhất theo quy tắc |
| `question_id` | Mã câu hỏi ổn định |
| `channel_raw`, `channel_group` | Mã nguồn và nhóm phân tích |
| `survey_eligible` | Người thuộc tập đủ điều kiện chung |
| `question_applicable` | Điều kiện nhánh của riêng câu |
| `eligible` | Survey eligible **AND** applicable |
| `shown` | Có bản ghi câu đã hiển thị thực sự |
| `answer_raw` | Giá trị nguồn, chưa tự đổi nghĩa |
| `answer_valid` | Có giá trị thuộc thang trả lời sau kiểm tra |
| `answered` | Eligible **AND** shown **AND** valid answer |
| `missing_reason` | Not applicable, unanswered, not shown, invalid, unknown eligibility... |
| `extract_as_of` | Mốc dữ liệu đã chốt |
| `questionnaire_version` | Phiên bản câu hỏi và skip logic |

**Độ hạt** của bảng phân tích là một dòng cho mỗi cặp `(survey_wave_id, respondent_id, question_id)`, sau khi đã xác định bản ghi cuối. Nếu một câu có **nhiều lần chỉnh sửa**, không được JOIN rồi đếm các event cập nhật thành nhiều người trả lời.

### Phân loại trạng thái ô trả lời

| Đủ điều kiện | Đã hiển thị | Giá trị hợp lệ | Nhãn gợi ý |
| --- | --- | --- | --- |
| Không | Không liên quan | Không có | `NOT_APPLICABLE` |
| Có | Không | Không có | `NOT_SHOWN` |
| Có | Có | Không có | `ITEM_NONRESPONSE` |
| Có | Có | Có | `ANSWERED` |
| Có | Có | Có giá trị nhưng sai thang/mã | `INVALID_ANSWER` |
| Không | Bất kỳ | Có điểm | `OUT_OF_SCOPE_ANSWER`, cần kiểm tra |
| Không rõ | Không rõ | Bất kỳ | `UNKNOWN_ELIGIBILITY`, chưa đưa vào tỷ lệ xác định |

Bảng trên là **quy tắc kiểm tra**, không tự suy rằng một ô trống nguồn nhất định thuộc nhóm nào trước khi có eligibility và shown.

## 10. Python/pandas: tạo dữ liệu và định nghĩa eligibility

Ví dụ sau **tự chứa**, không cần file CSV hoặc kết nối dịch vụ. Mọi số liệu xuất phát từ đúng bộ 12 người ở mục 4.

~~~python
import pandas as pd
import numpy as np

rows = [
    # id, channel, in_cohort, is_test, completed, support, Q1, Q2, Q3
    ("S01", "organic", True, False, True, False, 5, 5, None),
    ("S02", "organic", True, False, True, True, 4, None, 5),
    ("S03", "organic", True, False, True, False, None, 4, None),
    ("S04", "organic", True, False, False, True, 3, None, None),
    ("S05", "paid", True, False, True, True, 2, 2, 4),
    ("S06", "paid", True, False, True, False, 4, 3, None),
    ("S07", "paid", True, False, True, True, None, None, 1),
    ("S08", "paid", True, False, False, True, 5, None, None),
    ("S09", None, True, False, True, False, 4, 4, None),
    ("S10", None, True, False, False, True, None, None, None),
    # Có điểm khảo sát trong raw nhưng KHÔNG thuộc cohort đủ điều kiện.
    ("S11", "organic", False, False, True, False, 5, 4, None),
    ("S12", "paid", True, True, True, True, 1, 1, 1),
]

columns = [
    "respondent_id", "channel_raw", "in_cohort", "is_test",
    "completed_rental", "contacted_support",
    "q1_answer", "q2_answer", "q3_answer"
]

survey = pd.DataFrame(rows, columns=columns)
survey["invited"] = True  # Giả định bộ mẫu, không suy từ answered.
for col in ["q1_answer", "q2_answer", "q3_answer"]:
    survey[col] = pd.array(survey[col], dtype="Int64")

assert len(survey) == 12
assert survey["respondent_id"].is_unique
assert survey["respondent_id"].notna().all()

survey["survey_eligible"] = (
    survey["invited"]
    & survey["in_cohort"]
    & ~survey["is_test"]
)
survey["channel_group"] = (
    survey["channel_raw"].fillna("MISSING_KEY")
)

assert int(survey["survey_eligible"].sum()) == 10
assert survey.loc[
    survey["survey_eligible"], "respondent_id"
].tolist() == [f"S{i:02d}" for i in range(1, 11)]
~~~

**Điểm quan trọng:** `survey_eligible` được tính từ **bảng khung**, không từ `q1_answer.notna()`. Nếu sử dụng `notna` của câu trả lời để tạo eligibility, mọi người không trả lời sẽ bị loại khỏi mẫu số và tỷ lệ có thể bị thổi lên 100%.

Trong dữ liệu sản xuất, `in_cohort`, `is_test`, `completed_rental` hoặc `contacted_support` có thể có NA. **Không mặc định NA=False** rồi biến trạng thái “chưa biết đủ điều kiện” thành “không áp dụng”. Hãy kiểm tra/đối soát nguồn hoặc giữ nhóm **UNKNOWN_ELIGIBILITY** trước khi tính KPI.

## 11. Python: chuyển sang dạng long và tính bảng theo câu

Để giữ cả các **ô chưa trả lời**, ta tạo ba dòng cho mỗi người và gắn điều kiện của từng câu. Trong bộ mẫu, `shown` được **giả định bằng eligible** nhằm tập trung vào logic mẫu số; khi có log thật phải thay bằng kết quả ghép log giao diện.

~~~python
question_rules = {
    "Q1": None,                 # Mọi người survey eligible.
    "Q2": "completed_rental",   # Chỉ người hoàn tất thuê.
    "Q3": "contacted_support",  # Chỉ người liên hệ hỗ trợ.
}

parts = []
for question, branch_col in question_rules.items():
    applicable = (
        pd.Series(True, index=survey.index)
        if branch_col is None
        else survey[branch_col]
    )

    part = survey[
        ["respondent_id", "channel_raw", "channel_group",
         "survey_eligible"]
    ].copy()

    part["question_id"] = question
    part["question_applicable"] = applicable
    part["eligible"] = (
        part["survey_eligible"] & part["question_applicable"]
    )

    # CHỈ LÀ GIẢ ĐỊNH CỦA VÍ DỤ: tất cả câu áp dụng đã hiển thị.
    part["shown"] = part["eligible"]

    answer_col = f"{question.lower()}_answer"
    part["answer_raw"] = survey[answer_col]
    part["answer_valid"] = (
        part["answer_raw"].between(1, 5).fillna(False)
    )
    part["answered"] = (
        part["eligible"]
        & part["shown"]
        & part["answer_valid"]
    )
    part["out_of_scope_answer"] = (
        ~part["eligible"] & part["answer_valid"]
    )
    parts.append(part)

long = pd.concat(parts, ignore_index=True)

assert len(long) == 36  # 12 người x 3 câu.
assert not long.duplicated(
    ["respondent_id", "question_id"]
).any()

assert int(long["eligible"].sum()) == 23
assert int(long["shown"].sum()) == 23
assert int(long["answered"].sum()) == 15
assert int(long["out_of_scope_answer"].sum()) == 5
~~~

Một số nguyên tắc nghiệp vụ được thực hiện trực tiếp trong code:

- **Tập đủ điều kiện của từng câu** được lập trước khi nhìn câu trả lời.
- **Giá trị NA** không được coi là một điểm hợp lệ.
- **Giá trị 1** có điểm hợp lệ, dù đánh giá thấp.
- **Các ô có điểm của S11/S12** vẫn tồn tại trong dữ liệu thô/dòng long, nhưng đánh dấu `out_of_scope_answer`, **không cộng vào answered** của cohort.
- **Không nhân bản người** khi ghép form events hoặc cập nhật câu trả lời.

### 11.1. Tính tỷ lệ theo câu

~~~python
by_question = (
    long.groupby("question_id", as_index=False)
    .agg(
        eligible_n=("eligible", "sum"),
        shown_n=("shown", "sum"),
        answered_n=("answered", "sum"),
    )
    .sort_values("question_id")
)

by_question["not_answered_n"] = (
    by_question["eligible_n"] - by_question["answered_n"]
)
by_question["answer_rate_eligible"] = (
    by_question["answered_n"]
    / by_question["eligible_n"].where(
        by_question["eligible_n"].gt(0)
    )
)
by_question["answer_rate_shown"] = (
    by_question["answered_n"]
    / by_question["shown_n"].where(
        by_question["shown_n"].gt(0)
    )
)
by_question["display_coverage"] = (
    by_question["shown_n"]
    / by_question["eligible_n"].where(
        by_question["eligible_n"].gt(0)
    )
)

assert by_question["eligible_n"].tolist() == [10, 7, 6]
assert by_question["answered_n"].tolist() == [7, 5, 3]
assert by_question["not_answered_n"].tolist() == [3, 2, 3]
assert np.allclose(
    by_question["answer_rate_eligible"].to_numpy(dtype=float),
    [0.70, 5 / 7, 0.50],
)
assert by_question["display_coverage"].eq(1.0).all()

print(by_question)
~~~

**`not_answered_n = eligible_n - answered_n` trong ví dụ** đúng là số chưa trả lời vì **tất cả eligible đều đã hiển thị** và không có mã trả lời sai thang. Trong môi trường thật, cần tách `NOT_SHOWN`, `INVALID_ANSWER`, `ITEM_NONRESPONSE` thay vì gộp chúng thành một lỗi hành vi.

Nếu `eligible_n=0`, `where(eligible_n > 0)` cho mẫu số `NaN` và tỷ lệ sẽ không xác định. **Không tự thay 0/0 bằng 0%**.

## 12. Python: tính theo nhóm và đối soát 9 ô câu × kênh

Dùng cùng bảng `long`, không tạo cohort khác cho từng phân khúc.

~~~python
by_question_group = (
    long.loc[long["eligible"]]
    .groupby(
        ["question_id", "channel_group"],
        dropna=False,
        as_index=False,
    )
    .agg(
        eligible_n=("eligible", "sum"),
        shown_n=("shown", "sum"),
        answered_n=("answered", "sum"),
    )
    .sort_values(["question_id", "channel_group"])
)

by_question_group["answer_rate"] = (
    by_question_group["answered_n"]
    / by_question_group["eligible_n"].where(
        by_question_group["eligible_n"].gt(0)
    )
)

assert len(by_question_group) == 9
assert int(by_question_group["eligible_n"].sum()) == 23
assert int(by_question_group["answered_n"].sum()) == 15

reconcile = (
    by_question_group
    .groupby("question_id")
    .agg(
        eligible_n=("eligible_n", "sum"),
        answered_n=("answered_n", "sum"),
    )
    .sort_index()
)

expected = by_question.set_index("question_id")[
    ["eligible_n", "answered_n"]
].sort_index()

pd.testing.assert_frame_equal(
    reconcile.astype("int64"),
    expected.astype("int64"),
    check_names=True,
)
print(by_question_group)
~~~

**Bảng kết quả mong đợi:**

| question_id | channel_group | eligible_n | answered_n | answer_rate |
| --- | --- | ---: | ---: | ---: |
| Q1 | organic | 4 | 3 | 75,00% |
| Q1 | paid | 4 | 3 | 75,00% |
| Q1 | MISSING_KEY | 2 | 1 | 50,00% |
| Q2 | organic | 3 | 2 | 66,67% |
| Q2 | paid | 3 | 2 | 66,67% |
| Q2 | MISSING_KEY | 1 | 1 | 100,00% |
| Q3 | organic | 2 | 1 | 50,00% |
| Q3 | paid | 3 | 2 | 66,67% |
| Q3 | MISSING_KEY | 1 | 0 | 0,00% |
| **Tổng cơ hội** | | **23** | **15** | **65,22%** |

**Không tính tỷ lệ tổng bằng trung bình số học của chín tỷ lệ ở bảng.** Một ô Q2/MISSING_KEY có mẫu số 1 và Q1/organic có mẫu số 4; gộp đúng phải cộng **tử số và mẫu số**, rồi chia.

### 12.1. Kết quả khi gộp toàn bộ câu theo kênh

| Kênh | Cơ hội đủ điều kiện Q1+Q2+Q3 | Cơ hội có trả lời | Tỷ lệ |
| --- | ---: | ---: | ---: |
| organic | 4 + 3 + 2 = **9** | 3 + 2 + 1 = **6** | 66,67% |
| paid | 4 + 3 + 3 = **10** | 3 + 2 + 2 = **7** | 70,00% |
| MISSING_KEY | 2 + 1 + 1 = **4** | 1 + 1 + 0 = **2** | 50,00% |
| **Tổng** | **23** | **15** | **65,22%** |

Đây là tỷ lệ **theo cơ hội trả lời**, không phải tỷ lệ **người đã trả lời khảo sát theo kênh**. Nếu muốn tỷ lệ theo người, hãy đếm unique respondent_id đủ điều kiện trong từng kênh và so với người có ít nhất một câu trả lời.

### 12.2. Tỷ lệ người trả lời ít nhất một câu

~~~python
base = survey.loc[
    survey["survey_eligible"],
    ["respondent_id", "channel_group"]
].copy()

people_with_any_answer = set(
    long.loc[long["answered"], "respondent_id"]
)

base["answered_any"] = (
    base["respondent_id"].isin(people_with_any_answer)
)

assert len(base) == 10
assert int(base["answered_any"].sum()) == 9

by_people = (
    base.groupby("channel_group", as_index=False)
    .agg(
        eligible_people=("respondent_id", "nunique"),
        answered_any_people=("answered_any", "sum"),
    )
)
by_people["answered_any_rate"] = (
    by_people["answered_any_people"]
    / by_people["eligible_people"]
)
print(by_people)
~~~

Kết quả: **organic 4/4 = 100%**, **paid 4/4 = 100%**, **MISSING_KEY 1/2 = 50%**, tổng **9/10 = 90%**. Đây là một metric khác với organic **6/9 cơ hội** và paid **7/10 cơ hội**.

## 13. R: tái tạo kết quả bằng tidyr/dplyr

Đoạn sau dùng **R**, `tibble`, `dplyr`, `tidyr` và dữ liệu giả định độc lập. Không dùng bảng Python đã tạo, nên người học R có thể tự kiểm tra.

~~~r
library(tibble)
library(dplyr)
library(tidyr)

users <- tibble(
  respondent_id = sprintf("S%02d", 1:12),
  channel_raw = c(
    rep("organic", 4), rep("paid", 4),
    NA_character_, NA_character_, "organic", "paid"
  ),
  in_cohort = c(rep(TRUE, 10), FALSE, TRUE),
  is_test = c(rep(FALSE, 11), TRUE),
  invited = rep(TRUE, 12),
  completed_rental = c(
    TRUE, TRUE, TRUE, FALSE, TRUE, TRUE,
    TRUE, FALSE, TRUE, FALSE, TRUE, TRUE
  ),
  contacted_support = c(
    FALSE, TRUE, FALSE, TRUE, TRUE, FALSE,
    TRUE, TRUE, FALSE, TRUE, FALSE, TRUE
  ),
  q1 = c(5L, 4L, NA, 3L, 2L, 4L, NA, 5L,
         4L, NA, 5L, 1L),
  q2 = c(5L, NA, 4L, NA, 2L, 3L, NA, NA,
         4L, NA, 4L, 1L),
  q3 = c(NA, 5L, NA, NA, 4L, NA, 1L, NA,
         NA, NA, NA, 1L)
)

stopifnot(nrow(users) == 12L)
stopifnot(!anyDuplicated(users$respondent_id))

long_r <- users %>%
  mutate(
    survey_eligible = invited & in_cohort & !is_test,
    channel_group = coalesce(
      channel_raw, "MISSING_KEY"
    )
  ) %>%
  pivot_longer(
    cols = c(q1, q2, q3),
    names_to = "question_id",
    values_to = "answer_raw"
  ) %>%
  mutate(
    applicable = case_when(
      question_id == "q1" ~ TRUE,
      question_id == "q2" ~ completed_rental,
      question_id == "q3" ~ contacted_support
    ),
    eligible = survey_eligible & applicable,
    shown = eligible,  # Chỉ là giả định của bộ mẫu.
    answer_valid = !is.na(answer_raw) &
      answer_raw >= 1 & answer_raw <= 5,
    answered = eligible & shown & answer_valid,
    out_of_scope_answer = !eligible & answer_valid
  )

by_q_r <- long_r %>%
  group_by(question_id) %>%
  summarise(
    eligible_n = sum(eligible),
    answered_n = sum(answered),
    .groups = "drop"
  ) %>%
  mutate(
    answer_rate = if_else(
      eligible_n > 0,
      answered_n / eligible_n,
      NA_real_
    )
  )

stopifnot(
  nrow(long_r) == 36L,
  sum(long_r$eligible) == 23L,
  sum(long_r$answered) == 15L,
  sum(long_r$out_of_scope_answer) == 5L,
  identical(by_q_r$eligible_n, c(10L, 7L, 6L)),
  identical(by_q_r$answered_n, c(7L, 5L, 3L))
)

by_q_group_r <- long_r %>%
  filter(eligible) %>%
  group_by(question_id, channel_group) %>%
  summarise(
    eligible_n = n(),
    answered_n = sum(answered),
    .groups = "drop"
  ) %>%
  mutate(answer_rate = answered_n / eligible_n)

stopifnot(
  nrow(by_q_group_r) == 9L,
  sum(by_q_group_r$eligible_n) == 23L,
  sum(by_q_group_r$answered_n) == 15L
)

print(by_q_r)
print(by_q_group_r)
~~~

**Không tự dùng `na.omit(users)` trước khi tính:** điều đó sẽ xóa những người chưa trả lời một hoặc nhiều câu, khiến tập đủ điều kiện bị thay đổi. Trong `tidyr::pivot_longer`, giữ mặc định **không bỏ các giá trị NA của cột trả lời**; nếu dùng `values_drop_na=TRUE`, các ô chưa trả lời sẽ bị loại khỏi bảng long và không còn đủ dữ liệu cho mẫu số.

Ở dữ liệu thật có **NA trong các cờ applicability**, code cần có kiểm tra riêng. Bài mẫu thiết kế các cờ nhánh đầy đủ để phân biệt rõ **bỏ qua đúng nhánh** và **không trả lời**.

## 14. SQL: giữ khung người đủ điều kiện khi ghép câu trả lời

Trong hệ thống thật, dữ liệu thường tách thành:

- `survey_frame(wave_id, respondent_id, invited, in_cohort, is_test, channel, completed_rental, contacted_support)`;
- `question_answers(wave_id, respondent_id, question_id, answer_value, submitted_at)`;
- có thể thêm `question_shown_events` hoặc log giao diện.

Nếu **INNER JOIN** bảng frame với answers ngay từ đầu, toàn bộ người không trả lời biến mất. Muốn lấy đúng tỷ lệ, cần **tạo tập người × câu đủ điều kiện trước**, rồi **LEFT JOIN** câu trả lời.

Ví dụ PostgreSQL có tính minh họa cấu trúc (cần thay bằng bảng thực đã chốt và chuẩn hóa):

~~~sql
WITH questions AS (
    SELECT 'Q1'::text AS question_id
    UNION ALL SELECT 'Q2'
    UNION ALL SELECT 'Q3'
),
eligible_pairs AS (
    SELECT
        f.wave_id,
        f.respondent_id,
        COALESCE(f.channel, 'MISSING_KEY') AS channel_group,
        q.question_id
    FROM survey_frame AS f
    CROSS JOIN questions AS q
    WHERE f.invited = TRUE
      AND f.in_cohort = TRUE
      AND f.is_test = FALSE
      AND CASE q.question_id
            WHEN 'Q1' THEN TRUE
            WHEN 'Q2' THEN f.completed_rental
            WHEN 'Q3' THEN f.contacted_support
          END = TRUE
),
-- Giả định answers đã xử lý nhiều lần submit về
-- một dòng/cuối mỗi (wave, respondent, question).
validated_answers AS (
    SELECT
        wave_id, respondent_id, question_id,
        answer_value
    FROM question_answers_final
    WHERE answer_value BETWEEN 1 AND 5
)
SELECT
    e.question_id,
    e.channel_group,
    COUNT(*) AS eligible_n,
    COUNT(a.respondent_id) AS answered_n,
    ROUND(
        100.0 * COUNT(a.respondent_id) / NULLIF(COUNT(*), 0),
        2
    ) AS answer_rate_pct
FROM eligible_pairs AS e
LEFT JOIN validated_answers AS a
  ON a.wave_id = e.wave_id
 AND a.respondent_id = e.respondent_id
 AND a.question_id = e.question_id
GROUP BY e.question_id, e.channel_group
ORDER BY e.question_id, e.channel_group;
~~~

**Điều kiện để truy vấn đúng:**

1. `survey_frame` có **một hàng trên mỗi (wave_id, respondent_id)**; nếu không, phải sửa grain trước.
2. `question_answers_final` có **tối đa một hàng trên mỗi (wave_id, respondent_id, question_id)** sau khi giải quyết các lần submit; nếu có hai hàng, LEFT JOIN sẽ **nhân mẫu số**.
3. `wave_id` được ghép ở cả hai phía; không lấy nhầm câu trả lời của một đợt khác.
4. `completed_rental` và `contacted_support` phải đến từ cùng snapshot nghiệp vụ, không lấy ngầm trạng thái hiện tại nếu khảo sát ở kỳ trước.
5. Nếu có log hiển thị, thêm chiều `shown` và đối soát độ bao phủ; truy vấn trên đo trên **eligible** với giả định mọi câu hợp lệ đã được đưa ra.
6. `CASE` chỉ trả TRUE khi điều kiện nhánh được chứng minh; nếu cờ nhánh NULL phải đưa vào **báo cáo eligibility unknown** ngoài truy vấn, không âm thầm kết luận người ấy không đủ điều kiện.

**Lưu ý:** `question_answers_final` trong ví dụ là **tên mô hình nguồn giả định**, không phải bảng đã tồn tại. Câu SQL trình bày nguyên tắc đúng grain/LEFT JOIN chứ không tự chạy độc lập khi chưa có schema dữ liệu.

## 15. Lỗi phổ biến: sai mẫu số theo câu, nhóm và nhánh

| Cách làm dễ sai | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Dùng tổng 12 khách khung cho mọi câu | Bao gồm test và người ngoài cohort | Chốt **10** khách khảo sát đủ điều kiện trước |
| Dùng 10 cho mẫu số Q2 và Q3 | Khách không thuộc nhánh bị tính là không trả lời | Q2 **7**, Q3 **6** theo điều kiện áp dụng |
| Lấy `COUNT(answer)` làm cả tử và mẫu | Tỷ lệ luôn 100% trên bảng câu đã trả lời | Mẫu số lấy từ **eligible set** độc lập |
| Xem Q2 trống ở S04 là bỏ trả lời | Phạt khách vì câu không áp dụng | Phân biệt **NOT_APPLICABLE** và **ITEM_NONRESPONSE** |
| Dùng hoàn thành Q1 để quyết định ai đủ điều kiện Q2 | Tập đủ điều kiện phụ thuộc hành vi trả lời | Dùng quy tắc nhánh nghiệp vụ và ghi nhận unknown |
| Xóa mọi dòng có câu trả lời NA | Mất người không trả lời, thiên lệch tỷ lệ | Giữ khung người × câu, lọc theo flag eligible |
| Dùng INNER JOIN frame → answers | Chỉ thấy người đã trả lời | Tạo eligible trước, rồi LEFT JOIN answer |
| Không giải quyết submit trùng | Một người bị đếm nhiều lần | Chốt một câu trả lời cuối cho mỗi người × câu |
| Không ghép `wave_id` | Lẫn câu trả lời các đợt | Khóa theo đợt, người và câu |
| Dùng `groupby` bỏ channel NULL | Tổng theo nhóm nhỏ hơn tổng chung | Giữ **MISSING_KEY** và kiểm tra mã lạ riêng |
| Trộn “không muốn trả lời” với điểm 1 | Sai giá trị đánh giá và answered | Theo định nghĩa phân biệt refusal và substantive answer |
| Gán NA của nhánh thành False | Đánh đồng không rõ eligibility với không áp dụng | Tách **UNKNOWN_ELIGIBILITY** và kiểm tra nguồn |
| Đếm “câu không thấy” thành nonresponse | Lẫn lỗi giao diện với người bỏ qua | Tính display coverage và response conditional shown |
| Gán tỷ lệ 0% khi mẫu số 0 | Phát biểu sai về nhóm không có người đủ điều kiện | Để **NA** hoặc “không có mẫu số” |
| Trung bình cộng tỷ lệ từng nhóm | Bỏ qua độ lớn mẫu số | Gộp bằng tổng answered/tổng eligible |
| Gọi 23 cơ hội là 23 người độc lập | Sai mức bất định | Phân biệt unit: người, câu và cụm người |
| So sánh tỷ lệ nhóm rồi kết luận nguyên nhân | Vượt khả năng thống kê mô tả | Điều tra lựa chọn mẫu, nonresponse và nhiễu |

## 16. Các tình huống biên: không hiển thị, câu bị sửa và eligibility chưa biết

### 16.1. Người đủ điều kiện nhưng không được hiển thị câu

Giả sử Q3 có **6 người đủ điều kiện**, nhưng do lỗi triển khai chỉ **5** người thực sự thấy câu, trong đó **3** người trả lời hợp lệ:

- `display coverage = 5/6 = 83,33%`.
- `answered/eligible = 3/6 = 50%`.
- `answered/shown = 3/5 = 60%`.

Nếu chỉ báo 50% rồi diễn giải thành “nửa số người đã thấy câu không muốn trả lời”, kết luận **sai**: thực tế có 3/5 đã thấy và trả lời. Ngược lại, chỉ báo 60% mà che mất việc một người không được hiển thị cũng che lỗi vận hành.

**Đây là tình huống biên độc lập**, không cộng một người không hiển thị vào bộ dữ liệu 12 người của các mục trước.

### 16.2. Điều kiện nhánh lấy từ một câu screener bị bỏ trống

Giả sử Q2 chỉ hiển thị nếu người dùng trả lời **“đã thuê”** ở một câu lọc trong survey. Người bỏ trống screener không nên tự được xem là “chưa thuê”:

- Nếu có **nguồn giao dịch độc lập** xác định hoàn tất thuê, có thể khôi phục eligibility theo quy tắc đã phê duyệt, nhưng phải báo **Q2 có được hiển thị hay không**.
- Nếu **không biết** người đó đã thuê hay chưa, eligibility của Q2 là **UNKNOWN**, không phải FALSE.
- Nếu hình thức khảo sát quy định Q2 chỉ áp dụng khi **screener đã được trả lời “có”**, đây là một định nghĩa **áp dụng theo đường đi của form**; hãy báo rõ thay vì gọi nó là toàn bộ người thuê thực tế.

Một cột `eligible` nhị phân mà không có trạng thái unknown thường che khuất loại sai lệch này.

### 16.3. Một người gửi nhiều lần

Nếu người tham gia sửa điểm Q1 từ 2 thành 4:

- Chỉ đếm **một người đã trả lời** cho Q1.
- Muốn tính điểm trung bình, chọn bản trả lời có hiệu lực theo quy tắc, ví dụ bản submit cuối trước thời điểm khóa khảo sát.
- Giữ lịch sử có thể kiểm toán, gồm submit timestamp, revision ID và thời điểm pipeline tiếp nhận.

Nếu hai bản ghi có cùng thời điểm và không có thứ tự tin cậy, cần **quy tắc giải quyết xung đột**, không tùy tiện dùng thứ tự dòng trong CSV.

### 16.4. Mẫu số bằng 0 hoặc kênh chưa xuất hiện

Kênh **partner** có thể là danh mục được phê duyệt nhưng không có người đủ điều kiện Q3 trong kỳ. Dashboard có thể hiển thị:

| Kênh | Eligible Q3 | Answered Q3 | Rate |
| --- | ---: | ---: | --- |
| partner | 0 | 0 | **NA** |

Không đổi `0/0` thành 0%. Dùng `CategoricalDtype`/reindex (pandas), `factor`/complete (R) hoặc bảng dimension đầy đủ để giữ các danh mục chưa xuất hiện, nhưng phải bảo đảm **kỳ dữ liệu đủ hoàn chỉnh** trước khi ghi “0 cơ hội”.

## 17. Tỷ lệ trả lời mô tả khác với đại diện quần thể và độ chính xác

Chương “Xác suất và lấy mẫu” cần phân biệt **kiểm tra tỷ lệ trả lời** với **ước lượng kết quả của dân số**.

### 17.1. Tỷ lệ trả lời cao không tự bảo đảm đại diện

Nếu 90% người đủ điều kiện trả lời ít nhất một câu, kết quả điểm hài lòng vẫn có thể bị lệch nếu 10% còn lại là nhóm có trải nghiệm xấu rõ rệt. Ngược lại, tỷ lệ trả lời thấp không tự xác định mức thiên lệch nếu chưa biết cơ chế không trả lời.

**Nonresponse bias** liên quan tới khác biệt giữa người trả lời và không trả lời đối với biến cần ước lượng, không chỉ độ lớn của response rate. Cần so sánh đặc điểm **biết được cho cả hai nhóm**: kênh, vùng, lịch sử thuê, thời điểm tham gia, loại sản phẩm, hành vi hỗ trợ... với điều kiện quyền riêng tư và chất lượng đo lường cho phép.

Không thể đo trực tiếp điểm hài lòng của người không trả lời mà không có phương pháp/bằng chứng bổ sung. Vì vậy nên làm **phân tích độ nhạy** hoặc khảo sát bổ sung, không mặc nhiên coi missing at random.

### 17.2. Cơ chế thiếu dữ liệu

Ba mô hình khái niệm thường được nhắc tới:

- **MCAR:** xác suất thiếu không phụ thuộc dữ liệu quan sát hoặc chưa quan sát theo mô hình.
- **MAR:** sau khi điều kiện hóa trên các biến quan sát phù hợp, cơ chế thiếu không phụ thuộc giá trị thiếu.
- **MNAR:** ngay cả khi đã xét biến quan sát, việc thiếu vẫn có thể liên quan tới giá trị chưa thấy.

Đây là **giả định về cơ chế sinh dữ liệu**, không thể kết luận chỉ bằng việc nhìn một cột `NA`. Mẫu số đúng giúp đo **đầy đủ quy trình trả lời**, nhưng không tự sửa bias của điểm đánh giá.

### 17.3. Trọng số lấy mẫu và tỷ lệ trả lời có trọng số

Nếu khảo sát lấy mẫu theo xác suất không đồng đều, có thể cần **trọng số thiết kế** `w_i` để mô tả quần thể mục tiêu. Một tỷ lệ trả lời có trọng số theo câu được định nghĩa, khi có phương pháp được duyệt:

\[
r_q^{(w)}
=\frac{\sum_i w_i E_{iq} S_{iq} A_{iq}}
       {\sum_i w_i E_{iq}},
\qquad w_i>0,\quad\sum_i w_iE_{iq}>0.
\]

Trọng số phải cùng cấp **người** và thuộc đúng tập đủ điều kiện của câu; không nhân tùy tiện với số câu trả lời hay số lượt thuê.

**Không dùng weighted response rate thay cho số đếm thật.** Nên cùng báo `eligible_n`, `answered_n`, tỷ lệ chưa trọng số, tỷ lệ có trọng số (nếu hợp lệ), phương pháp xây weight và độ nhạy. Không tự gán trọng số chỉ vì muốn tỷ lệ một kênh “đẹp hơn”.

Nếu cần khoảng tin cậy cho **điểm hài lòng có trọng số** hoặc sự khác biệt giữa các nhóm, phải xét thiết kế lấy mẫu, phân tầng/cụm và nonresponse; không dùng phép tính Bernoulli iid trên **23 cơ hội lặp người** như 23 người độc lập.

### 17.4. Cỡ nhóm nhỏ và giới hạn so sánh

Trong mẫu Q2/MISSING_KEY, `1/1=100%` là phép chia đúng, nhưng chỉ dựa trên **một người**. Một nhóm có `1/1` không chứng minh chất lượng khảo sát tốt hơn organic `2/3`. Khi so sánh các nhóm:

1. Hiển thị **tử số/mẫu số**, không chỉ phần trăm.
2. Ghi chú nhóm rất nhỏ, giới hạn quyền riêng tư và ngưỡng công bố.
3. Kiểm tra sự khác nhau về **điều kiện áp dụng câu hỏi** giữa nhóm.
4. Nếu cần suy luận, chọn phương pháp khoảng tin cậy/kiểm định theo **đơn vị độc lập và thiết kế**, cân nhắc nhiều phép so sánh.
5. Không diễn giải khác biệt mô tả như **tác động nhân quả của kênh**.

## 18. Kế hoạch kiểm thử và đối soát trước khi phát hành dashboard

Một dashboard tỷ lệ trả lời đáng tin cần tối thiểu các kiểm tra sau:

| Kiểm tra | Kỳ vọng trong bộ mẫu | Nếu sai cần hỏi gì? |
| --- | ---: | --- |
| Khung người nguồn | **12** unique respondent_id | Có trùng ID hay thiếu hàng không trả lời không? |
| Survey eligible | **10** | Có loại đúng test/out-of-cohort không? |
| Nhóm organic/paid/MISSING_KEY trên survey eligible | **4 / 4 / 2** | Có bỏ mất người thiếu kênh không? |
| Số dòng long sau mở ba câu | **36** | Có đúng 1 dòng/người/câu không? |
| Q1: eligible/answered | **10 / 7** | Có đếm người không trả lời vào mẫu số không? |
| Q2: eligible/answered | **7 / 5** | Điều kiện completed đã xác nhận chưa? |
| Q3: eligible/answered | **6 / 3** | Điều kiện liên hệ hỗ trợ đã xác nhận chưa? |
| Tổng cơ hội hợp lệ | **23** | Có tính cả câu không áp dụng không? |
| Tổng cơ hội đã trả lời | **15** | Có tính cả test/out-of-scope không? |
| Cơ hội chưa trả lời | **8** | Có phân biệt not shown/invalid thực tế không? |
| Ô có điểm hợp lệ ngoài phạm vi | **5** | S11/S12 có bị cộng vào KPI không? |
| Người có ít nhất một câu hợp lệ | **9/10** | Có đếm mỗi người đúng một lần không? |
| Tổng theo nhóm Q1/Q2/Q3 | **Khớp lần lượt 10/7, 7/5, 6/3** | Channel NULL hoặc JOIN có bị loại/nhân không? |
| Coverage hiển thị | **100% giả định** | Khi có log thật, có đủ exposure evidence không? |
| Tổng opportunity response | **15/23 = 65,22%** | Có lấy trung bình giản đơn 3 tỷ lệ không? |

### 18.1. Kiểm tra bất biến trong pandas

Tiếp tục từ các biến `survey`, `long`, `by_question` và `by_question_group` đã tạo ở trên:

~~~python
# Không có bản ghi vượt quyền eligibility được đếm thành trả lời.
assert not (
    long["answered"] & ~long["eligible"]
).any()

# Một câu có answered thì phải có shown và answer_valid.
assert not (
    long["answered"] & ~long["shown"]
).any()
assert not (
    long["answered"] & ~long["answer_valid"]
).any()

# Tổng nhóm khớp tổng câu và tổng toàn bộ cơ hội.
assert int(by_question["eligible_n"].sum()) == 23
assert int(by_question["answered_n"].sum()) == 15
assert int(by_question_group["eligible_n"].sum()) == 23
assert int(by_question_group["answered_n"].sum()) == 15

# Không tự bỏ người có channel thiếu khỏi cohort.
assert int(
    survey.loc[
        survey["survey_eligible"], "channel_raw"
    ].isna().sum()
) == 2

# S10 không trả lời; S11/S12 không thuộc cohort.
assert "S10" not in people_with_any_answer
assert not {"S11", "S12"} & people_with_any_answer

# Các mẫu số theo câu thuộc đúng nhánh nghiệp vụ.
assert int(
    survey["survey_eligible"]
    .mul(survey["completed_rental"]).sum()
) == 7
assert int(
    survey["survey_eligible"]
    .mul(survey["contacted_support"]).sum()
) == 6
~~~

**Lưu ý:** Các câu `assert` ở bài kiểm tra bộ ví dụ cố định. Trong dữ liệu sản xuất, còn cần kiểm tra `unknown eligibility`, câu không được hiển thị, điểm ngoài thang, submit trùng, drift danh mục, phiên bản khảo sát, dữ liệu cập nhật muộn và nguồn không đủ mốc trích xuất.

### 18.2. Bảng đối soát cần lưu cùng KPI

Để một báo cáo theo nhóm có thể kiểm toán, nên lưu:

~~~text
survey_wave_id
questionnaire_version
question_id
segment_type
segment_value
frame_n
survey_eligible_n
question_eligible_n
shown_n
valid_answer_n
item_nonresponse_n
not_shown_n
unknown_eligibility_n
invalid_answer_n
out_of_scope_answer_n
response_rate_eligible
response_rate_shown
data_as_of
metric_version
quality_status
~~~

Không phải mọi cột đều có thể suy ra từ một bảng câu trả lời đơn giản. Nếu thiếu log hiển thị hoặc bảng khung, hãy nêu rõ **chưa đo được** thay vì chế tạo `shown_n` từ `answered_n` hoặc tự gọi mọi NA là nonresponse.

## 19. Bài tập thực hành và tự đối chiếu

### Đề bài

Sử dụng đúng **12 người và ba câu Q1/Q2/Q3** ở mục 4. Các điều kiện áp dụng giữ nguyên; không thêm người khảo sát mới. Tách rõ **đề** khỏi phần tự đối chiếu trước khi xem lời giải.

1. Có bao nhiêu người trong khung nguồn? Có bao nhiêu người đủ điều kiện khảo sát? Vì sao S11/S12 không được tính dù có điểm?
2. Viết tập đủ điều kiện cho từng câu Q1, Q2, Q3. Mỗi tập có bao nhiêu người?
3. Tính tử số/mẫu số và tỷ lệ trả lời của từng câu.
4. Với S02 và S04, cả hai có ô Q2 trống. Trường hợp nào là item nonresponse, trường hợp nào là not applicable?
5. Tính Q2 theo kênh organic và paid. Vì sao không lấy mẫu số 4 ở cả hai kênh?
6. Với Q3/MISSING_KEY, tỷ lệ là 0% hay NA? Điều kiện gì làm kết luận thay đổi?
7. Tính tổng số cơ hội người × câu đủ điều kiện và tổng có trả lời hợp lệ. Có được gọi đây là số người trả lời không?
8. Tính tỷ lệ toàn bộ cơ hội hỏi; so với trung bình cộng tỷ lệ theo ba câu và giải thích sự khác nhau.
9. Tính tỷ lệ **người có ít nhất một câu trả lời hợp lệ**, cả tổng và theo kênh.
10. Có bao nhiêu ô có điểm ở những người không thuộc phạm vi khảo sát? Phải xử lý thế nào?
11. Nếu một người đủ điều kiện Q3 không nhìn thấy câu vì lỗi giao diện, cần báo thêm metric nào?
12. Nếu một người có hai bản ghi Q1 trong cùng đợt, điều gì cần xác định trước khi JOIN?
13. Nếu không có thông tin `completed_rental` của S03, có nên mặc định S03 không thuộc tập đủ điều kiện Q2 không? Vì sao?
14. Một nhóm có một người đủ điều kiện và người đó trả lời, tỷ lệ 100%. Có thể kết luận nhóm này phản hồi tốt hơn một nhóm 66,67% không?
15. Nếu khảo sát lấy mẫu theo xác suất khác nhau giữa organic/paid, điều gì cần bổ sung trước khi ước lượng đại diện cho quần thể?

### Tự đối chiếu

1. **12** người nguồn; **10** người survey eligible, S01–S10. S11 ngoài cohort, S12 là test; điểm của họ ở raw chỉ dùng để kiểm tra chất lượng/ngoại lệ.
2. Q1: toàn bộ **10** người; Q2: **7** người có completed_rental; Q3: **6** người có contacted_support.
3. Q1 **7/10=70%**; Q2 **5/7≈71,43%**; Q3 **3/6=50%**.
4. S02 **đủ điều kiện Q2 nhưng bỏ trả lời**; S04 **không hoàn tất thuê, Q2 không áp dụng**.
5. Organic **2/3≈66,67%**, paid **2/3≈66,67%**; mỗi kênh có một người không thuộc nhánh Q2. Mẫu số 4 sẽ đo mức bao phủ câu trên toàn nhóm thay vì tỷ lệ trong nhóm đủ điều kiện.
6. **0/1=0%**, vì có một người MISSING_KEY đủ điều kiện Q3 (S10), nhưng không trả lời. Nếu mẫu số thực bằng 0 thì tỷ lệ **NA**.
7. **23** cơ hội đủ điều kiện, **15** cơ hội có trả lời. Một người có thể đóng góp nhiều cơ hội, không phải 23/15 người khác nhau.
8. **15/23≈65,22%**; trung bình giản đơn ba tỷ lệ **≈63,81%** vì nó cho mỗi **câu** trọng số ngang nhau, còn metric cơ hội cho mỗi **cặp đủ điều kiện** trọng số ngang nhau.
9. **9/10=90%**; organic **4/4=100%**, paid **4/4=100%**, MISSING_KEY **1/2=50%**.
10. **5** ô: S11 có 2, S12 có 3. Giữ trong raw/ngoại lệ, **không** tính vào KPI đúng cohort.
11. Báo `display_coverage=shown/eligible` và `answered/shown` bên cạnh `answered/eligible`; không coi lỗi không hiển thị là thiếu hợp tác.
12. Chọn bản có hiệu lực theo **quy tắc revision/submit timestamp/cutoff đáng tin**, giữ một dòng cuối trên mỗi `(wave, respondent, question)`; không nhân mẫu số do JOIN.
13. **Không.** Eligibility là **chưa biết**, không mặc định FALSE. Cần đối soát nguồn hoặc báo `UNKNOWN_ELIGIBILITY` và phân tích giới hạn.
14. **Không đủ căn cứ.** 1/1=100% mô tả đúng mẫu nhỏ nhưng độ bất định lớn; phải xem n, cấu trúc nhóm, cơ chế chọn mẫu và phương pháp suy luận.
15. Cần thiết kế mẫu, xác suất chọn và **trọng số phù hợp**, có thể thêm hiệu chỉnh/đánh giá nonresponse; đồng thời báo số đếm thật, phương sai theo thiết kế và giới hạn đại diện.

## 20. Checklist kiểm tra tỷ lệ trả lời trước khi công bố

~~~text
ĐỊNH NGHĨA
[ ] Đã chốt khảo sát/wave, phiên bản form, kỳ và data as-of.
[ ] Biết tỷ lệ đang đo theo NGƯỜI hay theo NGƯỜI × CÂU.
[ ] Định nghĩa “answered” rõ: điểm 1–5, mọi lựa chọn hay hoàn tất form?
[ ] Mỗi câu có skip logic/điều kiện áp dụng được phê duyệt.
[ ] Eligibility được xác định độc lập với bản ghi trả lời.

KHUNG VÀ NHÁNH
[ ] Có đủ người được mời, kể cả người không trả lời.
[ ] Có quy tắc loại test/out-of-cohort, không lấy mẫu từ responders.
[ ] Phân biệt NOT_APPLICABLE, ITEM_NONRESPONSE và NOT_SHOWN.
[ ] UNKNOWN_ELIGIBILITY được kiểm tra, không tự đổi thành False.
[ ] Có log hiển thị nếu cần báo response conditional shown.
[ ] Không tính điểm ngoài phạm vi thành câu trả lời của cohort.

ĐỘ HẠT VÀ PHÂN KHÚC
[ ] Một dòng/người/câu/wave sau giải quyết submit trùng.
[ ] LEFT JOIN answers vào eligible frame, không INNER JOIN làm mất nonresponders.
[ ] Mã nhóm thiếu có nhãn MISSING_KEY; mã lạ phân biệt UNMAPPED_CODE.
[ ] Tổng eligible/answered theo nhóm khớp tổng từng câu.
[ ] Nhóm không có eligible dùng tỷ lệ NA, không gán 0%.
[ ] Nhóm nhỏ hiển thị tử số/mẫu số và áp dụng ngưỡng riêng tư.

TÍNH TOÁN VÀ SUY LUẬN
[ ] Mỗi câu có n eligible, n shown, n answered.
[ ] Tỷ lệ trên eligible khác tỷ lệ trên shown được gọi đúng tên.
[ ] Tổng cơ hội = tổng eligible theo câu; không gọi là số người.
[ ] Gộp tỷ lệ bằng tổng tử/mẫu, không mean giản đơn nếu n khác nhau.
[ ] Tỷ lệ người có ít nhất một trả lời được tính bằng unique respondent.
[ ] Có phân tích missingness/nonresponse theo nhóm quan sát được.
[ ] Nếu dùng trọng số khảo sát, thiết kế và phương sai được xử lý phù hợp.
[ ] Không kết luận đại diện hoặc nhân quả chỉ từ tỷ lệ trả lời cao.
[ ] Đã ghi metric_version, nguồn, snapshot, kiểm tra và giới hạn.
~~~

**Ghi nhớ:** **Mẫu số của tỷ lệ trả lời là tập người thật sự đủ điều kiện cho đúng câu hỏi và đúng nhóm**, không phải tổng người có trong bảng, cũng không phải chỉ người đã trả lời. Trong ví dụ, Q1 là **7/10**, Q2 là **5/7**, Q3 là **3/6**; tổng cơ hội hỏi **15/23** khác tỷ lệ người có ít nhất một trả lời **9/10**. Hãy giữ cả người không trả lời, kiểm tra nhánh áp dụng và log hiển thị, phân biệt NA theo nguyên nhân, đối soát theo nhóm và chỉ suy luận trong giới hạn thiết kế mẫu.
