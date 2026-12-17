# Variance, standard deviation, IQR và độ phân tán

Hai nhóm khách có thể có **thời lượng thuê trung bình bằng nhau** nhưng mức độ ổn định khác nhau hoàn toàn. Nhóm A chủ yếu thuê 4–6 ngày, nhóm B có người thuê 1 ngày và người thuê 9 ngày; cả hai đều có trung bình 5 ngày. Nếu chỉ báo một con số trung bình, người quản lý khó đánh giá năng lực dự phòng thiết bị, chính sách đặt cọc hay mức độ rủi ro khi dự báo nhu cầu.

Bài này thuộc chương **Thống kê mô tả cơ bản** trong học phần **DATA_ANALYTICS**. Học phần hướng tới việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trọng tâm ở đây là **variance (phương sai)**, **standard deviation (độ lệch chuẩn)** và **IQR (khoảng tứ phân vị)**: ba cách mô tả độ phân tán, cách tính đúng trên dữ liệu có giá trị thiếu và cách diễn giải mà không biến thống kê mô tả thành kết luận nhân quả.

**Ý chính:** trung bình cho biết *vị trí điển hình theo phép cộng*, còn độ phân tán cho biết *các giá trị khác nhau đến mức nào*. Không có một thước đo phân tán tốt nhất cho mọi trường hợp; lựa chọn phụ thuộc vào thang đo, phân phối, ngoại lệ và mục tiêu nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa **range**, **variance**, **standard deviation** và **IQR**.
2. Tính phương sai **tổng thể** (chia cho `N`) và phương sai **mẫu** (chia cho `n-1`) và chọn đúng `ddof` trong NumPy/pandas.
3. Hiểu vì sao phương sai có **đơn vị bình phương**, còn độ lệch chuẩn và IQR có **cùng đơn vị với biến gốc**.
4. Tính Q1, Q3 và IQR; nhận biết **quy tắc 1,5 × IQR** chỉ gắn cờ giá trị cần xem lại, không tự xác định dữ liệu lỗi.
5. Đọc kết quả từ một phân phối lệch hoặc có giá trị cực đoan; so sánh thống kê **có và không có** một điểm ngoại lệ.
6. Xử lý đúng **missing**, cỡ mẫu nhỏ, trọng số, khác biệt giữa các phân khúc và thay đổi phạm vi dữ liệu.
7. Tính toán, đối soát và trình bày các chỉ số bằng **pandas/NumPy** để phục vụ EDA, kiểm định giả thuyết và dự báo.

## 2. Bắt đầu từ hai phân phối có cùng trung bình

Xét hai nhóm thuê thiết bị độc lập về mặt ví dụ (dữ liệu **giả định**, không phải dữ liệu công ty):

| Nhóm | Số ngày thuê của ba đơn | Trung bình | Nhận xét |
|---|---|---:|---|
| **A** | 4, 5, 6 | **5 ngày** | Các giá trị gần trung bình |
| **B** | 1, 5, 9 | **5 ngày** | Các giá trị cách xa trung bình |

Cả hai nhóm có:

\[
\bar{x}=\frac{x_1+x_2+x_3}{3}=5.
\]

Nhưng nếu đo bằng **phương sai mẫu**:

- Nhóm A: các độ lệch so với 5 là −1, 0, 1; tổng bình phương độ lệch là 2; phương sai mẫu là `2 / (3 − 1) = 1` ngày²; độ lệch chuẩn mẫu là **1 ngày**.
- Nhóm B: các độ lệch là −4, 0, 4; tổng bình phương độ lệch là 32; phương sai mẫu là `32 / (3 − 1) = 16` ngày²; độ lệch chuẩn mẫu là **4 ngày**.

Vậy **cùng trung bình không đồng nghĩa cùng độ phân tán**. Nhóm B đòi hỏi chú ý hơn nếu dự báo số ngày thiết bị bị chiếm dụng hoặc lập kế hoạch công suất. Tuy nhiên, ba quan sát mỗi nhóm là quá ít để kết luận nhóm B nói chung luôn biến động hơn: đây chỉ là một minh họa về cách đọc thống kê.

### 2.1. Các thước đo vị trí và độ phân tán đi cùng nhau

| Họ thước đo | Ví dụ | Cho biết điều gì? |
|---|---|---|
| **Vị trí** | Mean, median, mode | Giá trị trung tâm/điển hình của phân phối |
| **Phân tán** | Range, variance, standard deviation, IQR | Giá trị trải rộng hay tập trung đến đâu |
| **Hình dạng** | Độ lệch (*skewness*), đuôi dài, nhiều đỉnh | Phân phối có cân đối, có nhiều nhóm hay có giá trị cực đoan không |
| **Cỡ và độ phủ** | Số quan sát không thiếu `n`, tỷ lệ missing | Chỉ số được tính trên bao nhiêu đơn, có bị thiếu nhóm quan trọng không |

Một báo cáo “thời lượng thuê trung bình 5 ngày” nên có thêm **n, median và một hoặc nhiều chỉ số phân tán**, cùng định nghĩa những đơn nào được đưa vào phép tính.

## 3. Dữ liệu thực hành: chín đơn thuê, một giá trị chưa biết

Dữ liệu sau **hoàn toàn giả định để học thống kê**, không phản ánh một hệ thống kinh doanh thực tế. Mỗi dòng là **một đơn thuê**; mỗi mã `booking_id` duy nhất. `rental_days` là số ngày thuê theo quy ước minh họa, không phải số ngày lưu kho hay thời gian đã thanh toán.

| booking_id | channel | created_at (UTC) | rental_days |
|---|---|---|---:|
| BK-001 | app | 01/11/2026 09:00 | 1 |
| BK-002 | app | 02/11/2026 09:00 | 2 |
| BK-003 | web | 03/11/2026 09:00 | 2 |
| BK-004 | web | 04/11/2026 09:00 | 3 |
| BK-005 | app | 05/11/2026 09:00 | 3 |
| BK-006 | partner | 06/11/2026 09:00 | 4 |
| BK-007 | web | 07/11/2026 09:00 | 5 |
| BK-008 | partner | 08/11/2026 09:00 | **20** |
| BK-009 | app | 09/11/2026 09:00 | **thiếu** |

Bảng có **9 dòng nhưng chỉ 8 giá trị ngày thuê được quan sát**. Tám số dùng để tính thống kê mô tả là:

\[
x=(1,2,2,3,3,4,5,20).
\]

Một giá trị 20 ngày có thể là **gói thuê dài hạn hợp lệ** hoặc lỗi ghi nhận. Chỉ từ thống kê mô tả không thể kết luận nó là sai.

Các giả định của bài:

- Biến `rental_days` là **định lượng rời rạc**, đơn vị **ngày**, lớn hơn 0 khi có giá trị.
- Missing ở BK-009 được coi là **chưa biết**, không phải 0 ngày.
- Ba kênh `app`, `web`, `partner` là **nhãn nhóm**, không phải đại lượng để lấy trung bình.
- Một người có thể đặt nhiều đơn; vì dữ liệu không có `customer_id`, không suy ra số khách hoặc phân phối ở **cấp khách** từ chín dòng này.
- Dữ liệu chỉ gồm chín đơn mẫu nên các thống kê chỉ mô tả **chín dòng ví dụ**, không đại diện cho tất cả đơn thuê tháng 11.

## 4. Phương sai (variance): trung bình của **bình phương** các độ lệch

### 4.1. Công thức phương sai tổng thể

Nếu dữ liệu chứa **toàn bộ tổng thể cần mô tả**, ký hiệu có `N` quan sát không thiếu, trung bình tổng thể là:

\[
\mu=\frac{1}{N}\sum_{i=1}^{N}x_i.
\]

**Phương sai tổng thể** (*population variance*) là:

\[
\sigma^2=\frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2.
\]

Giải thích từng bước:

1. Lấy trung bình \(\mu\).
2. Tính độ lệch của từng giá trị \(x_i-\mu\).
3. **Bình phương** độ lệch để các dấu âm/dương không triệt tiêu lẫn nhau.
4. Cộng các độ lệch bình phương rồi **chia cho số quan sát \(N\)**.

Vì độ lệch được bình phương, đơn vị của phương sai cũng được bình phương: nếu \(x\) đo bằng **ngày**, phương sai đo bằng **ngày²**. Đây là một điểm làm phương sai khó diễn giải trực tiếp bằng ngôn ngữ vận hành.

### 4.2. Công thức phương sai mẫu

Nếu dữ liệu là **mẫu** để ước lượng phương sai của một tổng thể rộng hơn, công thức thông dụng là:

\[
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2,
\quad n\geq 2.
\]

Ở đây:

- \(n\) là số **giá trị không thiếu** trong mẫu.
- \(\bar{x}\) là trung bình mẫu.
- Mẫu số \(n-1\) là **hiệu chỉnh Bessel**, dùng để giảm độ chệch của ước lượng phương sai tổng thể trong điều kiện lấy mẫu ngẫu nhiên phù hợp.

**Cần phân biệt:** \(s^2\) là một ước lượng không chệch của \(\sigma^2\) theo những giả định chuẩn về lấy mẫu độc lập, cùng phân phối và phương sai hữu hạn; nhưng \(s=\sqrt{s^2}\) **không tự trở thành ước lượng không chệch** của độ lệch chuẩn tổng thể chỉ vì đã chia cho \(n-1\).

Nếu chỉ có một quan sát không thiếu, phương sai mẫu với `ddof=1` không xác định vì mẫu số bằng 0. Không ghi bằng 0 theo thói quen.

### 4.3. Tính tay trên tám ngày thuê quan sát được

Tám giá trị có tổng:

\[
1+2+2+3+3+4+5+20=40.
\]

Do đó:

\[
\bar{x}=\frac{40}{8}=5\ \text{ngày}.
\]

Bảng độ lệch:

| \(x_i\) (ngày) | \(x_i-\bar{x}\) | \((x_i-\bar{x})^2\) (ngày²) |
|---:|---:|---:|
| 1 | −4 | 16 |
| 2 | −3 | 9 |
| 2 | −3 | 9 |
| 3 | −2 | 4 |
| 3 | −2 | 4 |
| 4 | −1 | 1 |
| 5 | 0 | 0 |
| 20 | 15 | **225** |
| **Tổng** | **0** | **268** |

**Bình phương độ lệch 225 của đơn 20 ngày chiếm 225/268 ≈ 83,96%** tổng bình phương độ lệch. Đây là lý do phương sai rất nhạy với giá trị cực đoan.

Nếu coi **tám giá trị đã quan sát** là toàn bộ quần thể cần mô tả:

\[
\sigma^2=\frac{268}{8}=\boxed{33{,}5\ \text{ngày}^2}.
\]

Nếu dùng tám giá trị làm **mẫu** để ước lượng phương sai của một tổng thể lớn hơn:

\[
s^2=\frac{268}{8-1}
=\boxed{\frac{268}{7}\approx38{,}29\ \text{ngày}^2}.
\]

**Hai con số khác nhau không phải do pandas/NumPy tính sai**. Chúng dùng mẫu số và mục đích khác nhau. Khi báo cáo, ghi rõ đang mô tả toàn bộ tập quan sát hay ước lượng từ một mẫu.

### 4.4. Tại sao không cộng độ lệch chưa bình phương?

Với bất kỳ dãy số nào, tổng độ lệch so với trung bình của chính dãy đó bằng **0** (bỏ sai số làm tròn máy). Do đó lấy trung bình của các độ lệch có dấu không đo được độ phân tán. Phương sai **bình phương độ lệch** để tránh âm/dương triệt tiêu; đồng thời nó ưu tiên rất mạnh các độ lệch lớn.

Một lựa chọn khác như **độ lệch tuyệt đối trung bình quanh trung vị** có ưu điểm riêng về độ bền vững, nhưng không đồng nghĩa phương sai hoặc IQR. Khi nói “độ phân tán”, luôn gọi **tên thước đo** thay vì dùng một từ chung không xác định.

## 5. Độ lệch chuẩn (standard deviation): căn bậc hai của phương sai

**Độ lệch chuẩn tổng thể** và **độ lệch chuẩn mẫu** lần lượt là:

\[
\sigma=\sqrt{\sigma^2},
\qquad s=\sqrt{s^2}.
\]

Với dữ liệu tám ngày thuê:

\[
\sigma=\sqrt{33{,}5}\approx\boxed{5{,}79\ \text{ngày}},
\]

\[
s=\sqrt{268/7}\approx\boxed{6{,}19\ \text{ngày}}.
\]

Độ lệch chuẩn quay về **cùng đơn vị với dữ liệu gốc**, dễ nói trong thảo luận hơn phương sai ngày². Tuy vậy, nó không phải khẳng định “mỗi đơn lệch trung bình đúng 6,19 ngày”; đó là **căn của trung bình bình phương độ lệch theo mẫu số đã chọn**.

### 5.1. SD lớn, nhỏ nghĩa là gì?

- **SD = 0** nếu mọi giá trị quan sát được giống hệt nhau (với thống kê tổng thể có ít nhất một giá trị; với SD mẫu vẫn cần ít nhất hai quan sát).
- **SD lớn hơn** nghĩa là bình phương độ lệch quanh trung bình lớn hơn, khi so **cùng loại biến, cùng đơn vị, cùng quy tắc tính và phạm vi phù hợp**.
- SD không bị chặn ở một giá trị tối đa chung cho mọi đại lượng; độ lớn tuyệt đối chỉ có ý nghĩa khi biết **đơn vị** và mức độ của biến.

Ví dụ SD **6 ngày** của thời lượng thuê và SD **6.000 VND** của tiền giao hàng không thể so bằng cách nhìn hai con số 6 và 6.000. Chúng đo **hai thứ và hai đơn vị khác nhau**.

### 5.2. Không biến “mean ± 1 SD” thành quy tắc cứng

Ở phân phối gần chuẩn, khoảng mean ± 1 SD liên quan đến tỷ lệ quan sát lý thuyết khoảng 68% dưới những giả định cụ thể. **Dữ liệu thuê trong bài lệch phải rất rõ** vì có đơn 20 ngày; không được tự khẳng định 68% đơn thuê nằm trong khoảng \(5\pm6{,}19\) ngày.

Đặc biệt, cận dưới của khoảng này âm, trong khi ngày thuê thực tế phải dương. Đó là tín hiệu rằng cách tóm tắt bằng trung bình và SD **không đủ** để mô tả dạng phân phối hoặc giới hạn miền.

### 5.3. SD khác standard error

Hai khái niệm dễ nhầm:

| Chỉ số | Đo điều gì? | Trả lời câu hỏi nào? |
|---|---|---|
| **Standard deviation (SD)** | Độ phân tán của **các quan sát** | “Thời lượng đơn thuê khác nhau đến mức nào?” |
| **Standard error of the mean (SE)** | Mức dao động của **ước lượng mean giữa các mẫu giả định** | “Ước lượng mean không chắc chắn đến mức nào?” |

Trong trường hợp mẫu độc lập, cùng phân phối và có phương sai hữu hạn, ước lượng phổ biến:

\[
\widehat{\mathrm{SE}}(\bar{x})=\frac{s}{\sqrt{n}}.
\]

Với dữ liệu ví dụ, \(s\approx6{,}19\) ngày và \(n=8\), nên SE ước lượng khoảng **2,19 ngày** nếu các giả định lấy mẫu phù hợp. **Không trình bày SE thay cho độ phân tán giữa các đơn**. Nếu nhiều đơn cùng khách, cùng nhóm thiết bị hoặc có phụ thuộc theo thời gian, công thức đơn giản trên có thể không phản ánh đúng độ bất định; cần xét thiết kế mẫu và cấu trúc phụ thuộc.

## 6. IQR: độ rộng của 50% dữ liệu ở giữa

IQR (*interquartile range*, khoảng tứ phân vị) dựa trên **phân vị**, không dựa trên bình phương độ lệch.

\[
\mathrm{IQR}=Q_3-Q_1,
\]

trong đó:

- \(Q_1\): phân vị thứ **25%**.
- \(Q_2\): phân vị **50%**, còn gọi là median.
- \(Q_3\): phân vị thứ **75%**.

IQR diễn đạt **khoảng cách từ Q1 đến Q3**, thường được hiểu là độ rộng của phần trung tâm khoảng 50% phân phối. Nó **cùng đơn vị với dữ liệu gốc** và thường **ít bị một hoặc vài giá trị cực đoan chi phối hơn SD**.

### 6.1. Tính IQR trên tám ngày thuê

Dãy đã sắp:

\[
(1,\;2,\;2,\;3,\;3,\;4,\;5,\;20).
\]

Trong bài dùng quy ước **nội suy tuyến tính mặc định của `pandas.Series.quantile`**: vị trí phân vị \(q\) trong dãy sắp tăng là \(q(n-1)\), nội suy giữa hai giá trị kề nếu vị trí không nguyên.

Với \(n=8\):

- Q1: vị trí \(.25\times(8-1)=1{,}75\), nằm giữa giá trị thứ 2 và thứ 3 đều bằng **2**, nên **Q1 = 2 ngày**.
- Q2: vị trí \(3{,}5\), giữa giá trị thứ 4 và thứ 5 đều bằng 3, nên **median = 3 ngày**.
- Q3: vị trí \(.75\times7=5{,}25\), giữa giá trị thứ 6 là **4** và thứ 7 là **5**, nên **Q3 = 4,25 ngày**.

Vậy:

\[
\boxed{\mathrm{IQR}=4{,}25-2=2{,}25\ \text{ngày}}.
\]

**Vì sao ghi rõ phương pháp phân vị?** Có nhiều quy ước Q1/Q3 như phương pháp chia dãy thành hai nửa, nội suy kiểu khác hoặc thống kê dùng trong phần mềm khác nhau. Với dữ liệu ít quan sát, chúng có thể cho kết quả khác nhau mà không phải lỗi số học. Khi so sánh nhiều nguồn/phần mềm, phải thống nhất **cách xác định quantile**.

### 6.2. Dùng quy tắc 1,5 × IQR để gắn cờ giá trị cực đoan

Một quy tắc khám phá phổ biến đặt hai “hàng rào”:

\[
L=Q_1-1{,}5\times\mathrm{IQR},
\qquad
U=Q_3+1{,}5\times\mathrm{IQR}.
\]

Thay số:

\[
L=2-1{,}5\times2{,}25=-1{,}375\ \text{ngày},
\]

\[
U=4{,}25+1{,}5\times2{,}25=7{,}625\ \text{ngày}.
\]

Đơn **BK-008 = 20 ngày** vượt cận trên **7,625 ngày** nên được **gắn cờ cần xem xét**.

**Đây không phải quyết định xóa đơn.** Nếu BK-008 là hợp đồng thuê dài hạn hợp lệ, loại nó có thể làm thay đổi chính tập khách và loại sản phẩm cần phân tích. Quy tắc 1,5 × IQR cũng không bảo đảm đánh dấu mọi lỗi; nhiều giá trị sai vẫn có thể nằm trong khoảng thường gặp.

### 6.3. IQR không tiết lộ toàn bộ đuôi phân phối

Hai tập dữ liệu có thể có Q1/Q3 giống nhau nhưng giá trị cực đại rất khác. Vì IQR tập trung vào phần giữa, nó không thay thế việc xem **min/max, phân vị cao hơn, histogram và số quan sát**. Nếu mục tiêu là chuẩn bị thiết bị cho nhu cầu rất dài ngày, cần quan tâm cả **đuôi phải** chứ không chỉ IQR.

Khi có dữ liệu nhiều đỉnh (ví dụ gói thuê theo giờ và gói thuê theo tháng cùng một bảng), tính một IQR chung có thể che giấu hai nhóm nghiệp vụ khác nhau. Nên kiểm tra phân khúc trước khi xây dựng một ngưỡng cảnh báo thống nhất.

## 7. So sánh variance, SD và IQR

| Khía cạnh | Variance | Standard deviation | IQR |
|---|---|---|---|
| Công thức | Trung bình bình phương độ lệch quanh mean, theo mẫu số đã chọn | Căn bậc hai của variance | \(Q_3-Q_1\) |
| Đơn vị | **Đơn vị bình phương** | Cùng đơn vị với biến | Cùng đơn vị với biến |
| Nhạy với giá trị rất lớn/nhỏ | **Rất nhạy** | **Nhạy** | **Ít nhạy hơn** với một số ít điểm cực đoan |
| Hữu ích trong | Mô hình hóa, phân rã biến thiên, nhiều phương pháp thống kê | Diễn giải độ biến thiên, đánh giá độ ổn định | Mô tả độ rộng phần giữa, phân phối lệch, boxplot |
| Điều cần cẩn trọng | Mẫu số \(N\) hoặc \(n-1\), đơn vị bình phương | Đừng nhầm với SE hoặc coi ±SD là khoảng chắc chắn | Phụ thuộc quy ước tính quantile, không mô tả hết đuôi |
| Khi n rất nhỏ | Ước lượng dễ biến động | Cũng dễ biến động | Q1/Q3 phụ thuộc mạnh cách nội suy |

**Một cách đọc thực tế:** nếu phân phối khá cân đối và quan tâm biến động quanh mean, SD thường dễ trình bày. Nếu phân phối có đuôi dài và người dùng muốn biết mức biến động của nhóm điển hình, dùng **median + IQR**, nhưng vẫn báo các giá trị cực đoan và tác động của chúng.

### 7.1. Range là gì?

**Range (khoảng biến thiên)** = max − min. Trong ví dụ:

\[
\mathrm{Range}=20-1=19\ \text{ngày}.
\]

Range đơn giản và dễ hiểu nhưng chỉ dựa vào **hai quan sát biên**, nên rất nhạy với lỗi hoặc giá trị hiếm. Nó không có thông tin về mật độ các giá trị ở giữa.

### 7.2. Khi nào dùng hệ số biến thiên (CV)?

**Coefficient of variation** có dạng:

\[
\mathrm{CV}=\frac{s}{|\bar{x}|}\times100\%
\]

trong những trường hợp dùng SD mẫu và mean khác 0. Nó là tỷ lệ không đơn vị, có thể giúp so sánh mức biến thiên **tương đối** khi các biến là đại lượng tỷ lệ (*ratio scale*) có gốc 0 thực sự và trung bình dương, có ý nghĩa.

Trong ví dụ, \(s\approx6{,}19\) và mean = 5, nên CV xấp xỉ **123,75%**. Điều này chủ yếu phản ánh mẫu nhỏ có đuôi phải rất dài; không chứng minh kênh nào “kém chất lượng”. Không dùng CV khi mean gần 0, đại lượng có giá trị âm làm ý nghĩa không ổn định, hoặc dữ liệu chỉ là mã định danh.

## 8. Tính bằng pandas và NumPy: dữ liệu tự chạy

Ví dụ dưới đây tái tạo đúng bảng chín đơn ở mục 3, không yêu cầu tệp bên ngoài. Chỉ cần Python có **pandas** và **NumPy**.

### 8.1. Tạo DataFrame và kiểm tra cấu trúc

~~~python
import numpy as np
import pandas as pd

df = pd.DataFrame({
    "booking_id": pd.Series([
        "BK-001", "BK-002", "BK-003",
        "BK-004", "BK-005", "BK-006",
        "BK-007", "BK-008", "BK-009",
    ], dtype="string"),
    "channel": pd.Series([
        "app", "app", "web",
        "web", "app", "partner",
        "web", "partner", "app",
    ], dtype="string"),
    "created_at": pd.to_datetime([
        "2026-11-01T09:00:00Z",
        "2026-11-02T09:00:00Z",
        "2026-11-03T09:00:00Z",
        "2026-11-04T09:00:00Z",
        "2026-11-05T09:00:00Z",
        "2026-11-06T09:00:00Z",
        "2026-11-07T09:00:00Z",
        "2026-11-08T09:00:00Z",
        "2026-11-09T09:00:00Z",
    ], utc=True),
    "rental_days": pd.Series(
        [1, 2, 2, 3, 3, 4, 5, 20, None],
        dtype="Int64",
    ),
})

assert df.shape == (9, 4)
assert df["booking_id"].is_unique

days = df["rental_days"]
observed = days.dropna().astype("float64")

print("Số dòng:", len(df))              # 9
print("Số ngày thuê không thiếu:", days.count())  # 8
print("Số ngày thuê thiếu:", days.isna().sum())    # 1
print("Dtype:", days.dtype)             # Int64
~~~

Giữ `booking_id` dạng string để không biến mã đơn thành số học. `rental_days` dùng kiểu `Int64` nullable vì BK-009 chưa xác định ngày thuê. **Không `fillna(0)`** chỉ để tính phương sai: số 0 giả sẽ đổi mean, n, phương sai, SD và các phân vị.

### 8.2. Tính toàn bộ chỉ số trên cùng tập quan sát

~~~python
n = observed.count()
mean_days = observed.mean()
median_days = observed.median()

# pandas: var/std mặc định ddof=1 (thống kê mẫu).
sample_variance = observed.var(ddof=1)
sample_std = observed.std(ddof=1)

# Mô tả tổng thể đúng tập tám giá trị quan sát.
population_variance = observed.var(ddof=0)
population_std = observed.std(ddof=0)

q1 = observed.quantile(0.25)
q3 = observed.quantile(0.75)
iqr = q3 - q1

range_days = observed.max() - observed.min()

print("n =", n)                        # 8
print("mean =", mean_days)             # 5.0
print("median =", median_days)         # 3.0
print("population variance =", population_variance)  # 33.5
print("sample variance =", sample_variance)          # 38.285714...
print("population std =", population_std)            # 5.787918...
print("sample std =", sample_std)                    # 6.187...
print("Q1, Q3, IQR =", q1, q3, iqr)  # 2.0, 4.25, 2.25
print("range =", range_days)          # 19.0

assert n == 8
assert mean_days == 5.0
assert median_days == 3.0
assert np.isclose(population_variance, 33.5)
assert np.isclose(sample_variance, 268 / 7)
assert np.isclose(sample_std ** 2, sample_variance)
assert q1 == 2.0
assert q3 == 4.25
assert iqr == 2.25
~~~

Các dấu `...` trong **chú thích** chỉ kết quả làm tròn/trình bày; không phải cú pháp rút gọn của số thực Python.

### 8.3. So sánh trực tiếp với NumPy và `ddof`

~~~python
array = observed.to_numpy(dtype="float64")

print(np.var(array))          # 33.5: NumPy mặc định ddof=0
print(np.std(array))          # sqrt(33.5)
print(np.var(array, ddof=1))  # 268/7
print(np.std(array, ddof=1))  # sqrt(268/7)

assert np.isclose(
    np.var(array, ddof=1),
    observed.var(ddof=1),
)
~~~

**Cạm bẫy dễ gặp:**

- `pandas.Series.var()` và `Series.std()` mặc định dùng **`ddof=1`**.
- `numpy.var()` và `numpy.std()` mặc định dùng **`ddof=0`**.
- Nếu một bên dùng mặc định pandas và một bên mặc định NumPy, kết quả sẽ **khác** dù cùng một dãy số và không có bug.

Về trực giác, `ddof` là phần điều chỉnh mẫu số: với số quan sát hiệu lực \(n\), phương sai thường chia cho \(n-\mathrm{ddof}\). Phải kiểm tra `n > ddof`; nếu không, kết quả không có nghĩa thống kê trong quy ước đó.

### 8.4. Thiếu dữ liệu và loại bỏ từng cột

~~~python
print(df["rental_days"].count())        # 8, không gồm NA
print(df["rental_days"].isna().sum())   # 1
print(df["rental_days"].mean())         # 5.0 (bỏ NA)
print(df["rental_days"].std(ddof=1))    # ≈ 6.19

# Không nên làm điều này nếu chưa có quy tắc nghiệp vụ:
wrong_mean = df["rental_days"].fillna(0).mean()
print(wrong_mean)  # 40/9 ≈ 4.4444; khác câu hỏi
~~~

Điền 0 đã biến “chưa biết” thành “đơn thuê bằng 0 ngày”. Nếu `rental_days` thiếu nhiều ở nhóm thuê dài hạn, thống kê trên các dòng có giá trị có thể bị lệch. **Bỏ NA trong phép tính** không tự chứng minh mẫu quan sát là đại diện cho toàn bộ tập.

Đặc biệt khi tính nhiều cột cùng lúc, mỗi cột có thể có **một mẫu số khác nhau** do missing. Khi so sánh SD giữa hai chỉ số, luôn ghi `n` tương ứng.

## 9. Gắn cờ ngoại lệ bằng IQR, không tự xóa dữ liệu

~~~python
lower_fence = q1 - 1.5 * iqr
upper_fence = q3 + 1.5 * iqr

possible_outlier = (
    days.lt(lower_fence)
    | days.gt(upper_fence)
).fillna(False)

print("Cận dưới:", lower_fence)  # -1.375
print("Cận trên:", upper_fence)  # 7.625

print(df.loc[possible_outlier, [
    "booking_id", "channel", "rental_days",
]])
# BK-008, partner, 20 ngày
~~~

Một quy trình thực tế nên tiếp tục bằng các bước:

1. **Đối soát nguồn** cho BK-008: hợp đồng thuê dài hạn có hợp lệ không, số ngày có bị nhân 10 không?
2. Kiểm tra **mô hình kinh doanh**: thuê ngắn hạn và thuê dài hạn có phải hai phân khúc cần mô tả riêng không?
3. Báo hai kết quả **chính** và **phân tích độ nhạy** thay vì xóa ngầm.
4. Nếu phát hiện lỗi được xác nhận, sửa theo dữ liệu nguồn và lưu lịch sử; nếu hợp lệ, giữ bản ghi và đưa nó vào mô tả đúng phạm vi.

**Không** gọi quy tắc 1,5 × IQR là kiểm định xác suất hay một bộ lọc chống gian lận đã được hiệu chỉnh: với dữ liệu lệch, phân phối đa đỉnh hoặc n nhỏ, nó có thể gắn cờ nhiều hợp đồng hợp lệ.

### 9.1. Phân tích độ nhạy khi không tính một đơn 20 ngày

Để minh họa mức ảnh hưởng, **không sửa DataFrame gốc**:

~~~python
without_20 = observed.loc[observed.ne(20)]

print("n không gồm 20:", len(without_20))  # 7
print("Mean còn lại:", without_20.mean())  # 20/7 ≈ 2.8571
print("Median còn lại:", without_20.median())  # 3.0
print("Variance mẫu còn lại:",
      without_20.var(ddof=1))  # 38/21 ≈ 1.8095
print("SD mẫu còn lại:",
      without_20.std(ddof=1))  # ≈ 1.3452
print("Q1 còn lại:", without_20.quantile(.25))  # 2.0
print("Q3 còn lại:", without_20.quantile(.75))  # 3.5
print("IQR còn lại:",
      without_20.quantile(.75) - without_20.quantile(.25))
# 1.5

assert len(without_20) == 7
assert np.isclose(without_20.var(ddof=1), 38 / 21)
~~~

Bảng so sánh:

| Thống kê | Tám quan sát có đơn 20 ngày | Bảy quan sát không có đơn 20 ngày |
|---|---:|---:|
| **n** | 8 | 7 |
| **Mean** | 5,00 ngày | ≈ 2,86 ngày |
| **Median** | 3 ngày | 3 ngày |
| **Phương sai mẫu** | ≈ 38,29 ngày² | ≈ 1,81 ngày² |
| **SD mẫu** | ≈ 6,19 ngày | ≈ 1,35 ngày |
| **Q1** | 2 ngày | 2 ngày |
| **Q3** | 4,25 ngày | 3,5 ngày |
| **IQR** | 2,25 ngày | 1,5 ngày |

**Kết luận mô tả:** mean và SD thay đổi rất mạnh, median giữ nguyên và IQR thay đổi ít hơn. **Không suy ra** rằng bỏ điểm 20 ngày làm dữ liệu “đúng” hơn; đó chỉ là một phép so sánh có mục đích để nhận biết độ nhạy.

## 10. Phân tích độ phân tán **theo kênh**, không chỉ toàn hệ thống

Phân phối chung có thể trộn nhiều nhóm khác nhau. Ví dụ ngày thuê của **app**, **web** và **partner**:

| channel | Các ngày thuê có giá trị | Số đơn có ngày thuê (n) |
|---|---|---:|
| app | 1, 2, 3 | 3 |
| web | 2, 3, 5 | 3 |
| partner | 4, 20 | 2 |

BK-009 thuộc app nhưng thiếu `rental_days`, nên **số dòng app là 4** còn **n dùng cho SD của app chỉ là 3**.

### 10.1. Kết quả mẫu theo nhóm

| channel | n có giá trị | Mean (ngày) | Median | Phương sai mẫu (ngày²) | SD mẫu (ngày) | IQR (ngày) |
|---|---:|---:|---:|---:|---:|---:|
| **app** | 3 | 2,00 | 2 | 1,00 | 1,00 | 1,00 |
| **web** | 3 | ≈ 3,33 | 3 | ≈ 2,33 | ≈ 1,53 | 1,50 |
| **partner** | 2 | 12,00 | 12 | 128,00 | ≈ 11,31 | 8,00 |

Ở partner, chỉ có **hai giá trị 4 và 20** nên SD mẫu rất lớn. Nhưng với **n = 2**, dữ liệu quá ít để kết luận quy trình của kênh partner thực sự biến động hơn mọi kênh khác. Có thể kênh này tập trung gói thuê dài hạn hoặc phần trích xuất không đầy đủ.

**Đừng so SD theo nhóm mà bỏ qua trung bình, n, dữ liệu thiếu, sản phẩm và thời gian quan sát.** Mỗi nhóm có thể khác cơ cấu hoặc định nghĩa ngày thuê.

### 10.2. Tạo bảng tổng hợp bằng pandas

~~~python
group_stats = (
    df.groupby("channel", dropna=False)["rental_days"]
    .agg(
        n_non_null="count",
        mean="mean",
        median="median",
        sample_var="var",
        sample_std="std",
        min_value="min",
        max_value="max",
    )
)

quartiles = (
    df.groupby("channel", dropna=False)["rental_days"]
    .quantile([0.25, 0.75])
    .unstack(level=-1)
)
quartiles.columns = ["q1", "q3"]

group_stats = group_stats.join(quartiles)
group_stats["iqr"] = group_stats["q3"] - group_stats["q1"]

# Bổ sung số dòng thô để không giấu tình trạng missing.
group_stats["all_rows"] = df.groupby(
    "channel", dropna=False
).size()
group_stats["missing_days"] = (
    group_stats["all_rows"] - group_stats["n_non_null"]
)

print(group_stats.round(2))
~~~

Các chỉ số trên được tính **trong từng kênh** và chỉ dùng ngày thuê không thiếu cho mean/SD/IQR. Nếu nhóm chỉ có **một** quan sát hợp lệ, SD mẫu là `NaN` chứ không phải 0. Nếu nhóm không có quan sát nào, median và quantile cũng không xác định.

### 10.3. Không lấy trung bình đơn giản của SD nhóm làm SD toàn bộ

Giả sử có ba nhóm kênh với SD lần lượt là 1, 1,53 và 11,31 ngày. Trung bình cộng ba số này **không** phải SD chung của tất cả đơn thuê. Lý do:

- Số quan sát của các nhóm khác nhau.
- **Mean từng nhóm** khác mean toàn bộ.
- Phương sai toàn bộ gồm **biến động bên trong nhóm** và **biến động giữa mean của các nhóm**.

Theo đẳng thức phân rã tổng bình phương độ lệch, với các nhóm không chồng lấn:

\[
\sum_i(x_i-\bar{x})^2
=
\sum_g\sum_{i\in g}(x_i-\bar{x}_g)^2
+
\sum_g n_g(\bar{x}_g-\bar{x})^2.
\]

Nếu cần SD của **toàn bộ tám giá trị**, hãy tính trực tiếp trên tám quan sát hoặc dùng công thức gộp phù hợp có tính cả **mean nhóm**, không trung bình SD nhóm. Đây cũng là lý do thay đổi **tỷ trọng nhóm** có thể làm độ phân tán chung thay đổi mà SD nội bộ các nhóm không đổi.

## 11. Missing và mẫu số: một rủi ro lớn cho thống kê phân tán

### 11.1. Số dòng khác số quan sát hợp lệ

Trong ví dụ, có 9 đơn nhưng chỉ 8 giá trị `rental_days`. Tỷ lệ thiếu của biến:

\[
\frac{1}{9}\times100\%\approx11{,}11\%.
\]

Ở nhóm app có **4 dòng, 1 giá trị thiếu**, tức **25% dữ liệu ngày thuê của nhóm này bị thiếu**.

~~~python
print("Số đơn nguồn:", len(df))              # 9
print("n hợp lệ:", days.count())             # 8
print("Số thiếu:", days.isna().sum())        # 1
print("Tỷ lệ thiếu:", days.isna().mean())    # 1/9

missing_by_channel = (
    df.assign(missing_days=df["rental_days"].isna())
    .groupby("channel")
    .agg(
        all_rows=("booking_id", "size"),
        missing=("missing_days", "sum"),
    )
)
missing_by_channel["missing_pct"] = (
    100 * missing_by_channel["missing"] /
    missing_by_channel["all_rows"]
)
print(missing_by_channel)
~~~

Việc `Series.std()` tự bỏ missing không chứng minh phần dữ liệu còn lại là **mẫu ngẫu nhiên**. Nếu các đơn thuê lâu thường thiếu thời lượng vì cách đồng bộ hợp đồng dài hạn, SD và mean trên tập còn lại có thể bị lệch.

### 11.2. Không dùng `fillna(0)` như cách sửa nhanh

Giá trị `pd.NA` là **chưa biết**. Số 0 ngày có thể là **không có thời lượng**, một trạng thái khác. Điền 0 sẽ làm cả trung bình và phương sai thay đổi, đồng thời có thể tạo điểm dưới miền hợp lệ.

Trong dữ liệu thực tế, các lựa chọn gồm:

- Xác minh hoặc khôi phục giá trị từ nguồn có thẩm quyền.
- Báo thiếu và tạm không dùng biến cho phép tính phụ thuộc vào nó.
- Áp dụng phương pháp xử lý missing phù hợp (ví dụ multiple imputation) **khi có thiết kế phân tích và giả định được kiểm tra**, không xem giá trị ước lượng là quan sát thật.
- Báo kết quả theo nhiều giả định hợp lý trong **phân tích độ nhạy**.

### 11.3. Khi có nhiều biến, n có thể khác nhau

Giả sử thêm `daily_rate_vnd` nhưng có hai đơn thiếu đơn giá. SD của ngày thuê có thể dùng 8 đơn, còn SD của đơn giá chỉ dùng 7 đơn. Nếu muốn phân tích tương quan của **hai cột**, tập quan sát có đủ **cả hai giá trị** có thể nhỏ hơn nữa.

Trong báo cáo, ghi **n theo từng thước đo**, không chỉ tổng số dòng dữ liệu ở đầu notebook.

## 12. So sánh độ phân tán giữa các biến và đơn vị

### 12.1. Không so variance trực tiếp khi đơn vị khác nhau

Variance của ngày thuê đo bằng **ngày²**, còn variance của phí giao đo bằng **VND²**. Hai con số không có chung thang đo, nên việc variance số tiền lớn gấp hàng triệu lần variance số ngày **không cho biết** đại lượng nào biến động “nhiều hơn” về ý nghĩa kinh doanh.

Cần xác định:

- Biến và đơn vị có cùng loại không?
- Có đang so **cùng quần thể, kỳ và quy tắc chọn mẫu** không?
- Cỡ mẫu và nhóm thiếu có tương đương không?
- Có giá trị âm, mốc 0 thực hay giá trị nền khác nhau không?
- So độ phân tán để làm gì: mô tả rủi ro công suất, thiết lập ngưỡng, hay đánh giá độ ổn định của chính sách?

### 12.2. Đổi đơn vị ảnh hưởng variance và SD thế nào?

Nếu \(y=ax+b\) với \(a\) là hằng số:

\[
\operatorname{Var}(y)=a^2\operatorname{Var}(x),
\]

\[
\operatorname{SD}(y)=|a|\operatorname{SD}(x),
\]

\[
\operatorname{IQR}(y)=|a|\operatorname{IQR}(x)
\]

với IQR tính theo các phân vị tương ứng và thứ tự được xử lý đúng khi \(a<0\).

Ví dụ chuyển **ngày** sang **giờ** bằng \(y=24x\):

- Variance nhân với \(24^2=576\).
- SD nhân với **24**.
- IQR nhân với **24**.

Không thể lấy variance ngày² rồi **chỉ nhân 24** và gọi là variance giờ². Nếu đơn thuê có cách tính theo **ngày lịch** chứ không theo thời lượng thực 24 giờ, phép đổi ngày → giờ cũng cần xác nhận ngữ nghĩa nghiệp vụ trước khi áp dụng.

### 12.3. Chuẩn hóa biến để so sánh mô hình

Trong mô hình thống kê hoặc machine learning, có thể chuẩn hóa:

\[
z_i=\frac{x_i-\bar{x}}{s},
\]

khi \(s>0\) và được tính trên tập huấn luyện phù hợp. Trên chính tập huấn luyện, \(z\) có trung bình gần 0 và SD mẫu gần 1.

Tuy nhiên, chuyển sang z-score **không làm phân phối lệch thành chuẩn**, không xóa ngoại lệ, không sửa missing và không loại bỏ sự phụ thuộc giữa các bản ghi. Với dữ liệu train/test, học mean và SD từ **tập train**, không lấy thông tin test để biến đổi train rồi đánh giá mô hình.

## 13. Các thước đo phân tán bổ sung cần biết

### 13.1. Median absolute deviation (MAD) — không nhầm với mean absolute deviation

**Median absolute deviation** là trung vị của độ lệch tuyệt đối so với trung vị:

\[
\mathrm{MAD}
=
\mathrm{median}\bigl(|x_i-\mathrm{median}(x)|\bigr).
\]

Trong tám ngày thuê:

- Median = 3.
- Các độ lệch tuyệt đối là **2, 1, 1, 0, 0, 1, 2, 17**.
- Sắp lại: 0, 0, 1, 1, 1, 2, 2, 17.
- **MAD thô = 1 ngày**.

~~~python
raw_mad = (observed - observed.median()).abs().median()
print(raw_mad)  # 1.0
~~~

Một số thư viện nhân MAD với hệ số hiệu chỉnh (xấp xỉ 1,4826 khi muốn ước lượng độ lệch chuẩn dưới giả định phân phối chuẩn). Vì vậy **MAD thô và MAD đã scale khác nhau**. Nêu rõ phiên bản khi so sánh kết quả.

### 13.2. Phân vị cao hơn (P90/P95)

Trong nghiệp vụ vận hành, phân vị cao giúp nhìn phần đuôi:

~~~python
print(observed.quantile([0.50, 0.75, 0.90, 0.95]))
~~~

Nhưng với **n = 8**, P95 chịu ảnh hưởng rất mạnh của một đơn 20 ngày, và cách nội suy cũng ảnh hưởng giá trị. Không suy diễn rằng “95% khách của công ty thuê không quá một mức X” từ tám đơn minh họa. Với mẫu thực, cần kỳ đủ dài, nhóm đúng, dữ liệu đầy đủ và xác định sự bất định.

### 13.3. Range và IQR cho hai mục đích khác nhau

- **Range** nhìn **toàn bộ bề rộng** nhưng rất nhạy với hai biên.
- **IQR** nhìn phần giữa và có khả năng ổn định hơn trước một vài điểm rất xa.
- **SD** tập trung vào độ lệch quanh mean, có vai trò quan trọng trong nhiều mô hình phân tích và ước lượng.

Một báo cáo hữu ích thường chọn **một bộ thước đo bổ sung**, ví dụ **median, IQR, P90, n**, chứ không chọn một thước đo thay thế tất cả.

## 14. Lỗi thường gặp khi dùng phương sai, SD và IQR

| Sai lầm | Vì sao có thể làm sai phân tích? | Cách xử lý |
|---|---|---|
| Dùng `np.std(x)` rồi so trực tiếp với `pd.Series(x).std()` | Mặc định `ddof=0` so với `ddof=1` | Chỉ định `ddof` rõ và ghi mục đích |
| Gọi phương sai là “ngày” | Variance có đơn vị **ngày²** | Dùng SD hoặc IQR khi diễn giải bằng ngày |
| Coi SD = 0 khi chỉ có một quan sát | SD mẫu không xác định ở n=1 | Báo n và `NaN` khi không đủ quan sát |
| Bỏ NA rồi nghĩ dữ liệu còn lại chắc chắn đại diện | Missing có thể không ngẫu nhiên | Báo n, tỷ lệ missing và kiểm tra nhóm thiếu |
| Điền missing bằng 0 không có căn cứ | Đổi dữ liệu chưa biết thành giá trị thật | Giữ NA hoặc xử lý theo data contract |
| Xóa đơn 20 ngày vì vượt 1,5 × IQR | Có thể xóa hợp đồng dài hạn hợp lệ | Gắn cờ, đối soát nguồn, phân tích độ nhạy |
| Chỉ báo mean và SD trên phân phối lệch | Che median và phần lớn đơn ngắn hạn | Bổ sung median, IQR, histogram và phân vị |
| Báo SD như SE | Nhầm biến thiên đơn với độ bất định của mean | Ghi đúng tên, giả định và công thức |
| Trung bình SD các kênh thành SD toàn bộ | Bỏ qua n và khác biệt giữa mean nhóm | Tính trực tiếp hoặc dùng công thức gộp hợp lệ |
| So variance của ngày thuê với variance VND | Đơn vị khác nhau, variance bình phương | So cùng loại biến và quy tắc, cân nhắc CV hợp lệ |
| Coi Q1/Q3 luôn giống nhau giữa mọi phần mềm | Quy ước tính phân vị có thể khác | Ghi interpolation/method và thử bộ số nhỏ |
| Dùng CV với mean gần 0 | Tỷ số mất ổn định | Chọn thước đo khác, kiểm tra ý nghĩa gốc 0 |
| Gộp số đơn và số khách vào cùng phân phối | Sai grain, khách mua nhiều lần | Chốt đơn vị quan sát trước khi tính |
| Dùng SD nhóm n=2 để kết luận kênh kém ổn định | Ước lượng rất không chắc chắn | Báo n, thu thập thêm kỳ và xét cơ cấu nhóm |
| Chọn ngưỡng cảnh báo IQR làm quy tắc xử phạt | Quy tắc mô tả không phải chuẩn nghiệp vụ | Kiểm định quy tắc trên dữ liệu thực và chính sách |
| Dùng mean/SD của toàn dataset trước khi chia train/test | Rò rỉ dữ liệu từ tương lai hoặc tập đánh giá | Fit biến đổi trên train theo thiết kế thời gian |

## 15. Cách báo cáo độ phân tán cho người ra quyết định

Một bảng KPI nên hiển thị cả mức độ **trung tâm**, **phân tán**, **độ phủ** và **khả năng giải thích**:

| Trường báo cáo | Giá trị ví dụ | Cách đọc đúng |
|---|---|---|
| Phạm vi | Chín đơn giả định tạo 01–09/11/2026 UTC | Không đại diện toàn tháng hay toàn nền tảng |
| n dùng tính ngày thuê | **8** | Một đơn thiếu thời lượng |
| Mean | **5,00 ngày** | Bị ảnh hưởng mạnh bởi đơn 20 ngày |
| Median | **3,00 ngày** | Mốc giữa của tám giá trị |
| SD mẫu | **≈ 6,19 ngày** | Độ phân tán theo mẫu, `ddof=1` |
| IQR | **2,25 ngày** | Từ Q1 = 2 đến Q3 = 4,25 |
| Range | **19 ngày** | Min 1, max 20 |
| Giá trị gắn cờ bằng 1,5 × IQR | **BK-008: 20 ngày** | Cần xác minh, chưa phải lỗi |
| Missing | **1/9 đơn (11,11%)** | Kiểm tra tác động lên mẫu số |

Ví dụ diễn giải có trách nhiệm:

> “Trong tám đơn có số ngày thuê của bộ dữ liệu minh họa, **trung vị là 3 ngày, IQR là 2,25 ngày**. Trung bình đạt 5 ngày và SD mẫu khoảng 6,19 ngày do một đơn thuê 20 ngày, hiện được gắn cờ để đối soát. Một trong chín đơn thiếu ngày thuê; kết quả chưa phản ánh toàn bộ nhu cầu của nền tảng.”

### 15.1. Từ mô tả tới quyết định

Nếu mục tiêu là **lập kế hoạch thiết bị**, ngoài mean/SD/IQR còn phải xem:

- Số lượng **đơn phát sinh đồng thời**, vì mỗi đơn dài ngắn khác nhau nhưng công suất phụ thuộc thời gian giao nhau.
- Cơ cấu nhóm thiết bị, địa phương và mùa vụ.
- Quy tắc hủy/hoàn và dữ liệu thiếu.
- Các phân vị hoặc dự báo nhu cầu theo ngày/tuần, đánh giá bằng kiểm tra ngoài mẫu.

Nếu mục tiêu là **phân tích hiệu quả chính sách**, variance thấp đi sau thay đổi chính sách **không đủ** chứng minh chính sách gây giảm biến động. Cần so sánh hợp lệ về thời kỳ, quần thể, cách đo, cùng thiết kế thử nghiệm hoặc phương pháp suy luận thích hợp.

## 16. Bài tập tự luyện

### Đề bài

Dùng **chỉ bộ dữ liệu giả định ở mục 3**, trong đó có chín đơn và tám giá trị ngày thuê không thiếu. Nếu tính Q1/Q3, dùng **nội suy tuyến tính mặc định trong pandas**.

1. Hai nhóm A = [4,5,6] và B = [1,5,9] cùng trung bình bao nhiêu? Tính **phương sai mẫu và SD mẫu** để giải thích khác biệt.
2. Trên tám giá trị [1,2,2,3,3,4,5,20], tính `n`, tổng, mean, median, min, max và range.
3. Tính tổng **bình phương độ lệch quanh mean**, phương sai **tổng thể** và phương sai **mẫu**. Giải thích vì sao chúng có hai mẫu số khác nhau.
4. Tính **SD tổng thể**, **SD mẫu** và nêu **đơn vị** của variance so với SD.
5. Tìm **Q1, Q3, IQR**, cận dưới/cận trên 1,5 × IQR; gắn cờ bản ghi nào? Có nên tự xóa không?
6. Tính mean, median, variance mẫu, SD mẫu và IQR nếu **tạm thời không tính đơn 20 ngày**. Đây là thay đổi chính thức của dữ liệu hay phân tích độ nhạy?
7. Phân biệt `np.var(array)`, `np.var(array, ddof=1)` và `pd.Series(array).var()` khi array không có missing.
8. Nếu ngày thuê ở BK-009 thiếu, có nên điền 0? Khi dùng `Series.std()`, mẫu số thực tế liên quan tới bao nhiêu giá trị?
9. Trong mỗi kênh app, web, partner, số quan sát có ngày thuê là bao nhiêu? Vì sao n=2 ở partner hạn chế việc kết luận về biến động dài hạn?
10. Nếu đổi đơn vị ngày sang giờ bằng cách nhân 24 theo hợp đồng được duyệt, SD và phương sai đổi theo hệ số nào?
11. Vì sao **standard error** không thể dùng thay cho **standard deviation** để trả lời câu hỏi “các đơn khác nhau bao nhiêu”?
12. Nếu muốn mô tả **số khách** thay vì số đơn, dữ liệu hiện có thiếu những thông tin gì?
13. Viết Python để tính các chỉ số variance, SD và IQR cho `rental_days` và báo số lượng quan sát thiếu.
14. Tại sao không dùng trung bình cộng của SD ba kênh làm SD toàn bộ tám đơn?
15. Soạn ba câu nhận xét nghiệp vụ: **quan sát**, **giới hạn** và **việc cần xác minh** trước khi đề xuất thay đổi chính sách.

### Gợi ý tự đối chiếu

1. Cả hai mean **5 ngày**. A: variance mẫu **1 ngày²**, SD mẫu **1 ngày**. B: variance mẫu **16 ngày²**, SD mẫu **4 ngày**. Cùng mean, độ phân tán khác.
2. `n = 8`, tổng = **40**, mean = **5**, median = **3**, min = **1**, max = **20**, range = **19 ngày**.
3. Tổng bình phương độ lệch = **268 ngày²**. Phương sai tổng thể = **268/8 = 33,5 ngày²**; phương sai mẫu = **268/7 ≈ 38,29 ngày²**. Mẫu số \(n-1\) là hiệu chỉnh Bessel cho ước lượng phương sai tổng thể theo giả định lấy mẫu phù hợp.
4. SD tổng thể **≈ 5,79 ngày**, SD mẫu **≈ 6,19 ngày**. Variance đo bằng **ngày²**, SD bằng **ngày**.
5. Q1 = **2**, Q3 = **4,25**, IQR = **2,25**. Cận \([-1{,}375;\ 7{,}625]\); **BK-008 = 20 ngày** bị gắn cờ. Không tự xóa khi chưa đối soát nguồn.
6. Tập còn [1,2,2,3,3,4,5] có n=7, mean = **20/7 ≈ 2,86**, median = **3**, variance mẫu = **38/21 ≈ 1,81**, SD mẫu ≈ **1,35**, Q1 = **2**, Q3 = **3,5**, IQR = **1,5**. Đây là **phân tích độ nhạy**.
7. `np.var(array)` mặc định chia cho **n** (`ddof=0`); hai lệnh còn lại dùng **n−1** (`ddof=1`) nên bằng nhau khi cùng đầu vào.
8. Không: missing không có nghĩa 0 ngày. Có **8** giá trị không thiếu; phương sai/SD mẫu dùng mẫu số **8−1 = 7**.
9. App có **3**, web có **3**, partner có **2** quan sát không thiếu. n nhỏ khiến SD/IQR theo nhóm kém ổn định và rất nhạy với một quan sát.
10. SD nhân **24**; variance nhân **576** (\(24^2\)). Đơn vị ngày đổi thành giờ phải phù hợp cách tính thời lượng nghiệp vụ.
11. SD mô tả biến động **giữa các đơn**, SE mô tả độ bất định **của ước lượng mean giữa các mẫu** dưới các giả định lấy mẫu.
12. Thiếu `customer_id`, quy tắc một khách có nhiều tài khoản, độ phủ và nguyên tắc gộp khách duy nhất. Dữ liệu chín đơn không tự suy ra số người.
13. Một cách làm:

   ~~~python
   days = df["rental_days"]
   print(days.count(), days.isna().sum())
   print(days.var(ddof=0), days.var(ddof=1))
   print(days.std(ddof=0), days.std(ddof=1))
   print(days.quantile(.75) - days.quantile(.25))
   ~~~

14. Các nhóm có **n và mean khác nhau**; phương sai chung còn có biến động **giữa các nhóm**, không chỉ bên trong nhóm. Phải tính trên toàn tám quan sát hoặc dùng phép gộp đúng.
15. Ví dụ: “Tám đơn có ngày thuê, median 3 ngày và SD mẫu khoảng 6,19 ngày”; “mẫu nhỏ, một đơn 20 ngày và một đơn thiếu thời lượng ảnh hưởng tới độ ổn định của kết luận”; “đối soát hợp đồng BK-008, nguyên nhân thiếu BK-009 và thu thập dữ liệu nhiều kỳ trước khi đổi quy tắc vận hành”.

## 17. Checklist trước khi công bố thống kê độ phân tán

- [ ] Đã xác định **một dòng đại diện cho gì** và phạm vi dữ liệu.
- [ ] Đã chọn đúng **biến định lượng** và đơn vị, không lấy mean/SD của mã định danh.
- [ ] Có **n quan sát không thiếu** cùng số dòng nguồn và tỷ lệ missing.
- [ ] Đã kiểm tra min/max, phân phối, giá trị hiếm và dữ liệu bị lỗi.
- [ ] Khi tính variance/SD, đã chọn rõ **tổng thể hay mẫu** và `ddof`.
- [ ] Đã ghi đúng **đơn vị bình phương** cho phương sai và đơn vị gốc cho SD/IQR.
- [ ] Đã kiểm tra Q1/Q3 theo **quy ước phân vị nhất quán**.
- [ ] Không xem điểm vượt hàng rào 1,5 × IQR là lỗi đã xác nhận.
- [ ] Không tự `fillna(0)` để có đủ số quan sát.
- [ ] Khi dữ liệu lệch, cân nhắc **median + IQR** bên cạnh mean + SD.
- [ ] Báo **n theo từng kênh/phân khúc**, không so SD nhóm nhỏ như kết luận chắc chắn.
- [ ] Không lấy trung bình SD nhóm thành SD toàn bộ.
- [ ] Không so trực tiếp variance khác đơn vị; chuyển đơn vị đúng hệ số bình phương.
- [ ] Đã phân biệt **SD** với **SE** và không gán ý nghĩa xác suất 68% một cách máy móc.
- [ ] Có **đối soát tính tay** ở một bộ số nhỏ để phát hiện khác biệt mặc định thư viện.
- [ ] Khi trình bày quyết định, tách **quan sát**, **giới hạn**, **giả thuyết** và **bước kiểm tra tiếp theo**.
- [ ] Nếu đưa thống kê vào dự báo, không dùng thông tin tương lai/tập test để xây biến đổi.
- [ ] Có khả năng tái lập từ dữ liệu, phiên bản thư viện, cách xử lý missing và công thức đã ghi.

**Ghi nhớ:** **variance** đo bình phương độ lệch quanh mean; **standard deviation** là căn bậc hai của variance và có cùng đơn vị với dữ liệu; **IQR** đo bề rộng từ Q1 đến Q3, tập trung vào phần giữa của phân phối. Chọn đúng công thức và `ddof`, báo cỡ mẫu cùng missing, kiểm tra ảnh hưởng của điểm cực đoan và đọc kết quả theo ý nghĩa nghiệp vụ. Độ phân tán giúp đặt câu hỏi và quản lý bất định tốt hơn, nhưng không tự chứng minh nguyên nhân hay cho phép loại bỏ dữ liệu bất thường.
