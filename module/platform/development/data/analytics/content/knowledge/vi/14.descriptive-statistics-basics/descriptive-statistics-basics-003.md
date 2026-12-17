# Quantile, percentile và cách mô tả phân phối lệch

Trong **DATA_ANALYTICS**, một câu hỏi kinh doanh như “Đơn thuê điển hình có giá trị bao nhiêu?”, “90% đơn có giá trị đến mức nào?” hay “Có phải các đơn rất lớn đang kéo doanh số trung bình lên?” không thể được trả lời đầy đủ bằng một con số trung bình. Người phân tích cần hiểu **phân phối dữ liệu**, xác định **đơn vị quan sát**, rồi lựa chọn các thước đo mô tả phù hợp. Những thống kê này giúp chuẩn bị dữ liệu cho khám phá, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm và dự báo bằng Python hoặc R, từ đó đưa ra khuyến nghị có căn cứ.

Bài thuộc chương **Thống kê mô tả cơ bản**, tập trung vào **quantile (phân vị)**, **percentile (bách phân vị)** và cách mô tả **phân phối lệch**, đặc biệt là phân phối có **đuôi phải dài**. Ví dụ sử dụng **12 đơn thuê hoàn tất trên một nền tảng cho thuê giả định**. Các mã đơn, kênh, giá trị và kết quả chỉ phục vụ học tập, **không phải dữ liệu thật của một doanh nghiệp**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **quantile**, **percentile**, **percentile rank**, **trung vị**, **trung bình** và **tứ phân vị**.
2. Tính và diễn giải `Q1`, `Q2`, `Q3`, `P90` và `P95` từ một mẫu dữ liệu.
3. Giải thích vì sao các phần mềm hoặc cách tính phân vị khác nhau có thể cho kết quả khác nhau, nhất là ở mẫu nhỏ.
4. Mô tả một phân phối lệch bằng các thống kê **có đơn vị, có mẫu số và có ngữ cảnh** thay vì chỉ dùng trung bình.
5. Dùng **IQR**, biểu đồ histogram/boxplot và phân tích độ nhạy để nhận diện, điều tra giá trị lớn bất thường mà không tự động xóa dữ liệu hợp lệ.
6. Tính phân vị bằng **pandas/NumPy** và **R**, ghi rõ phương pháp nội suy và xử lý giá trị thiếu.
7. Tránh các lỗi thường gặp như **lấy trung bình các phân vị nhóm**, nhầm `P90` với “90% giá trị tiền”, hoặc coi percentile nội suy là cam kết bao phủ chính xác 90% quan sát.
8. Viết một đoạn diễn giải phân phối phù hợp cho người ra quyết định kinh doanh.

## 2. Chốt đơn vị quan sát và phạm vi trước khi thống kê

Ví dụ trong bài trả lời câu hỏi:

> **Trong tháng 11/2026 theo UTC, phân phối giá trị gộp của mỗi đơn thuê hoàn tất như thế nào?**

Hợp đồng chỉ số minh họa:

| Thành phần | Quy tắc |
| --- | --- |
| **Đơn vị quan sát (grain)** | **Một đơn thuê hoàn tất**, `order_id` duy nhất |
| **Tập dân số được mô tả** | Các đơn có trạng thái `completed` trong tháng 11/2026 UTC |
| **Cửa sổ kỳ** | `[2026-11-01 00:00, 2026-12-01 00:00)` theo UTC |
| **Giá trị đo** | `gross_value_kvnd`: giá trị gộp mỗi đơn, **nghìn VND** |
| **Phạm vi tiền** | Chưa trừ hoàn tiền, chiết khấu hoặc chi phí; **không đồng nghĩa** doanh thu kế toán |
| **Quy tắc chất lượng** | Chỉ tính đơn đúng trạng thái, duy nhất theo `order_id`, giá trị tiền có đơn vị nhất quán và nguồn đã đủ dữ liệu |
| **Nhóm phụ để so sánh** | `channel` của đơn theo quy ước nguồn; mỗi đơn có **một** kênh |

Grain quan trọng vì một đơn có thể có **nhiều dòng dịch vụ**, **nhiều lần thanh toán** hoặc **nhiều sự kiện trạng thái**. Nếu tính quantile trên bảng dòng sản phẩm, một đơn nhiều dòng được đưa vào phân phối nhiều lần. Nếu tính trên từng giao dịch thanh toán, một đơn chia thành hai lần thu tiền cũng bị biến thành hai quan sát. Muốn mô tả **giá trị mỗi đơn**, phải tổng hợp/khử phiên bản về **một bản ghi có giá trị hợp lệ trên mỗi `order_id`** trước.

Nếu câu hỏi đổi thành “giá trị gộp **mỗi khách** trong tháng”, grain mới phải là **một khách-tháng**, sau khi cộng tất cả đơn đủ điều kiện của khách. Phân vị trên các đơn **không** tự động bằng phân vị trên khách.

## 3. Dữ liệu minh họa: 12 đơn và một giá trị rất lớn

Các giá trị dưới đây đã được chuẩn hóa về **nghìn VND**, sắp tăng dần để dễ tự tính:

| Thứ tự | order_id | channel | gross_value_kvnd | Quy ra VND |
| ---: | --- | --- | ---: | ---: |
| 1 | O01 | organic | 100 | 100.000 |
| 2 | O02 | paid | 120 | 120.000 |
| 3 | O03 | referral | 130 | 130.000 |
| 4 | O04 | organic | 150 | 150.000 |
| 5 | O05 | referral | 160 | 160.000 |
| 6 | O06 | paid | 170 | 170.000 |
| 7 | O07 | referral | 180 | 180.000 |
| 8 | O08 | paid | 200 | 200.000 |
| 9 | O09 | organic | 220 | 220.000 |
| 10 | O10 | referral | 250 | 250.000 |
| 11 | O11 | paid | 300 | 300.000 |
| 12 | O12 | organic | **1.200** | **1.200.000** |

Tập giá trị đã sắp xếp:

`100, 120, 130, 150, 160, 170, 180, 200, 220, 250, 300, 1200`.

**Các tổng có thể đối chiếu:**

- `n = 12` đơn, `12` mã `order_id` duy nhất.
- Tổng giá trị gộp = **3.180 nghìn VND**, tương đương **3.180.000 VND**.
- Giá trị nhỏ nhất = **100 nghìn VND**; lớn nhất = **1.200 nghìn VND**.
- Khoảng biến thiên (`max - min`) = **1.100 nghìn VND**.
- `O12` chiếm `1200 / 3180 ≈ 37,74%` **tổng giá trị gộp**, dù chỉ là **1/12 đơn**.

Một đơn giá trị lớn không mặc nhiên là **lỗi** hay **outlier cần loại**. Nó có thể là đơn thật có gói dịch vụ lớn; cần kiểm tra chứng từ, trạng thái, đơn vị tiền và cách ghi nhận trước khi quyết định xử lý.

## 4. Quantile, percentile và percentile rank khác nhau thế nào?

### 4.1. Quantile: một ngưỡng trên thang của biến

**Quantile mức `p`** với `0 ≤ p ≤ 1` là một giá trị mô tả vị trí của phân phối. Các mốc quen thuộc:

| Ký hiệu | Mức `p` | Tên gọi | Cách đọc |
| --- | ---: | --- | --- |
| `Q1` | 0,25 | Tứ phân vị thứ nhất | Ngưỡng phân vị 25% |
| `Q2` | 0,50 | Trung vị (*median*) | Ngưỡng phân vị 50% |
| `Q3` | 0,75 | Tứ phân vị thứ ba | Ngưỡng phân vị 75% |
| `P90` | 0,90 | Bách phân vị 90 | Ngưỡng phân vị 90% |
| `P95` | 0,95 | Bách phân vị 95 | Ngưỡng phân vị 95% |

Quantile **giữ đơn vị của biến gốc**. Nếu dữ liệu đo bằng **nghìn VND**, `P90 = 295` nghĩa là **ngưỡng 295 nghìn VND theo phương pháp tính đã chọn**, không phải “295%” và không phải “90% doanh thu”.

### 4.2. Percentile: quantile có mức đo bằng phần trăm

**Percentile thứ `k`**, thường viết `Pk`, tương ứng quantile với `p = k/100`. Vì thế `P90` tương ứng **quantile 0,90** và `P50` tương ứng **trung vị** trong quy ước tính đang sử dụng.

Phần trăm ở đây nói về **vị trí trong phân phối số quan sát**, không nói về **tỷ trọng tiền**. Một số ít đơn có giá trị rất lớn có thể chiếm phần lớn tổng tiền, dù nằm trong một phần nhỏ của phân phối số đơn.

### 4.3. Percentile rank: vị trí của một giá trị đã cho

**Percentile rank** hỏi câu ngược lại: “Giá trị `x` nằm ở mức nào so với các quan sát?”. Một định nghĩa thực dụng là tỷ lệ quan sát **nhỏ hơn hoặc bằng `x`**:

\[
\widehat{F}(x)
=\frac{\#\{i:x_i\leq x\}}{n}.
\]

Đây là **hàm phân phối tích lũy thực nghiệm** (*empirical CDF*). Với dữ liệu mẫu, có **11/12 đơn** không vượt **300 nghìn VND**, nên `\widehat{F}(300)=91,67\%`. Nhưng việc **tìm ngưỡng P90** theo thuật toán nội suy là một bài toán khác; không nên nhầm hai phép tính.

Với dữ liệu trùng giá trị, percentile rank có nhiều quy ước xử lý **ties** (nhỏ hơn, nhỏ hơn hoặc bằng, thứ hạng trung bình...). Khi so báo cáo phải ghi cách xác định rank.

## 5. Tính quantile theo nội suy tuyến tính

Để số liệu Python, R và ví dụ tính tay nhất quán, bài chọn **nội suy tuyến tính với vị trí `h=(n-1)p`**, tương đương:

- `pandas.Series.quantile(q=p, interpolation="linear")`.
- `numpy.quantile(..., method="linear")` trong các phiên bản NumPy hỗ trợ tham số `method`.
- `stats::quantile(..., type=7)` trong R.

Gọi các giá trị tăng dần là `x_0, x_1, \ldots, x_{n-1}` với **chỉ số bắt đầu từ 0**. Đặt:

\[
h=(n-1)p,\quad j=\lfloor h\rfloor,\quad g=h-j.
\]

Khi `0 ≤ p ≤ 1` và `j < n-1`:

\[
Q(p)=(1-g)x_j+gx_{j+1}.
\]

Ở hai đầu `p=0` và `p=1`, ngưỡng lần lượt là giá trị nhỏ nhất và lớn nhất. Công thức trên **ước lượng vị trí bằng cách nội suy giữa hai quan sát đã sắp thứ tự**; kết quả có thể **không phải một giá trị xuất hiện trong mẫu**.

### 5.1. Ví dụ tính Q1, Q2, Q3

Vì `n=12`, ta có `n-1=11`:

**Q1 (`p=0,25`):**

\[
h=11\times0{,}25=2{,}75,\quad
Q1=130+0{,}75(150-130)=145.
\]

**Q2 (`p=0,50`), tức trung vị:**

\[
h=11\times0{,}50=5{,}5,\quad
Q2=170+0{,}5(180-170)=175.
\]

**Q3 (`p=0,75`):**

\[
h=11\times0{,}75=8{,}25,\quad
Q3=220+0{,}25(250-220)=227{,}5.
\]

Đơn vị của cả ba số là **nghìn VND/đơn**.

### 5.2. Ví dụ tính P90 và P95

**P90 (`p=0,90`):**

\[
h=11\times0{,}90=9{,}9,\quad
P90=250+0{,}9(300-250)=295.
\]

**P95 (`p=0,95`):**

\[
h=11\times0{,}95=10{,}45,\quad
P95=300+0{,}45(1200-300)=705.
\]

`P95=705` không phải giá trị một đơn cụ thể: nó **nằm giữa 300 và 1.200** do nội suy. Điều này đặc biệt quan trọng với mẫu nhỏ và một giá trị đuôi phải rất lớn.

### 5.3. Bảng phân vị dùng xuyên suốt bài

| Phân vị | `p` | Kết quả (nghìn VND) | Diễn giải |
| --- | ---: | ---: | --- |
| P0 / min | 0,00 | 100 | Giá trị nhỏ nhất quan sát được |
| P10 | 0,10 | 121 | Ngưỡng nội suy phân vị 10 |
| Q1 / P25 | 0,25 | **145** | Tứ phân vị thứ nhất |
| Q2 / P50 | 0,50 | **175** | Trung vị |
| Q3 / P75 | 0,75 | **227,5** | Tứ phân vị thứ ba |
| P90 | 0,90 | **295** | Ngưỡng nội suy phân vị 90 |
| P95 | 0,95 | **705** | Ngưỡng nội suy phân vị 95 |
| P100 / max | 1,00 | 1.200 | Giá trị lớn nhất quan sát được |

Đừng phát biểu rằng **chính xác 90%** đơn có giá trị không vượt 295 nghìn VND. Với 12 đơn mẫu, chỉ **10/12 = 83,33%** quan sát không vượt 295; **11/12 = 91,67%** không vượt 300. Sự chênh lệch xuất hiện vì cách nội suy tính **ngưỡng ước lượng** tại vị trí 90%, không buộc ngưỡng ấy khớp tỷ lệ đếm chính xác của mẫu hữu hạn.

## 6. Vì sao R, pandas, Excel hoặc SQL có thể ra quantile khác nhau?

Có nhiều **định nghĩa quantile mẫu**. Chúng đều nhằm mô tả vị trí phân phối nhưng khác nhau ở cách chọn thứ hạng hoặc nội suy khi `np` không nguyên. **Không kết luận phần mềm nào sai chỉ vì kết quả phân vị khác nhau**.

### 6.1. Quy ước nearest-rank

Một quy ước phổ biến là:

\[
P_k^{\text{nearest-rank}}=x_{\lceil nk/100\rceil},
\]

với `x_1,\ldots,x_n` **đánh số từ 1** và mức `0 < k ≤ 100`. Ví dụ:

- `P90`: `\lceil12\times0{,}90\rceil=11`, chọn **giá trị thứ 11 = 300 nghìn VND**.
- `P95`: `\lceil12\times0{,}95\rceil=12`, chọn **giá trị thứ 12 = 1.200 nghìn VND**.

Trong khi đó, quy tắc **linear/type 7** của bài cho **P90 = 295** và **P95 = 705**. Kết quả khác nhau **rất lớn ở P95** vì mẫu chỉ có 12 quan sát, còn giá trị lớn nhất cách xa phần còn lại.

| Ngưỡng | Linear/type 7 | Nearest-rank | Đơn vị |
| --- | ---: | ---: | --- |
| P90 | 295 | 300 | Nghìn VND |
| P95 | 705 | 1.200 | Nghìn VND |

Khi dùng để đặt ngưỡng cảnh báo hoặc mô tả SLA, hãy ghi rõ **thuật toán, thư viện/phiên bản, phạm vi dân số và thời điểm tính**. Nếu nhà quản lý muốn “ít nhất 90% đơn quan sát có giá trị không vượt ngưỡng”, cách chọn ngưỡng theo phân phối thực nghiệm có thể hữu ích hơn một ngưỡng nội suy — nhưng vẫn cần ghi nhận quy tắc ties, kỳ đo và mức tin cậy của mẫu.

### 6.2. Mẫu nhỏ khiến phân vị đuôi không ổn định

Với `n=12`, chỉ một đơn lớn 1.200 nghìn VND đã tác động mạnh đến P95. Không nên gọi P95 của 12 đơn là “mức điển hình ổn định của 95% thị trường”. Khi phân tích nhóm con chỉ có 3–4 quan sát, P90/P95 càng nhạy với một giá trị.

Tăng số quan sát, phân tích độ nhạy theo kỳ, xem phân phối thực nghiệm và nếu cần dùng **khoảng tin cậy cho quantile** (ví dụ bootstrap phù hợp với cách lấy mẫu) sẽ giúp định lượng bất định. Tuy vậy, bootstrap cũng không tự khắc phục **dữ liệu thiếu, trùng lặp hoặc mẫu không đại diện**.

## 7. Nhận biết phân phối lệch: trung bình không kể hết câu chuyện

**Phân phối lệch phải** (*right-skewed*, hay lệch dương) thường có phần lớn quan sát tập trung ở mức thấp/trung bình và **một đuôi kéo dài về phía các giá trị lớn**.

Với bộ dữ liệu:

1. **11/12 đơn** nằm từ **100 đến 300 nghìn VND**.
2. Có **một đơn 1.200 nghìn VND**, tách khá xa các đơn còn lại.
3. **Trung bình** bị kéo lên mạnh; **trung vị** ít nhạy hơn với giá trị cực lớn.
4. **P95** nằm xa **P90**, phản ánh độ nhạy của phần đuôi trên trong mẫu nhỏ.

### 7.1. So trung bình và trung vị

Trung bình cộng:

\[
\overline{x}
=\frac{3180}{12}
=265\quad\text{(nghìn VND/đơn)}.
\]

Trung vị:

\[
\operatorname{median}(x)
=\frac{170+180}{2}
=175\quad\text{(nghìn VND/đơn)}.
\]

| Thước đo | Kết quả | Trả lời câu hỏi |
| --- | ---: | --- |
| **Mean** | **265 nghìn VND** | Tổng giá trị chia số đơn; hữu ích để đối soát và lập kế hoạch theo tổng |
| **Median** | **175 nghìn VND** | Giá trị giữa phân phối; hữu ích để mô tả một đơn điển hình trong dữ liệu lệch |
| **Mean − median** | **90 nghìn VND** | Dấu hiệu có thể có đuôi phải; **không phải phép kiểm định độ lệch** |
| **Min–max** | **100–1.200 nghìn VND** | Phạm vi quan sát, dễ bị ảnh hưởng bởi cực trị |

**Không có định luật rằng mọi phân phối lệch phải đều bắt buộc mean > median.** Đây là dấu hiệu thường gặp; nên xem thêm biểu đồ, các quantile, đặc tính dữ liệu và phép đo độ lệch nếu mục tiêu phân tích cần.

### 7.2. IQR mô tả phần giữa của phân phối

**Khoảng tứ phân vị** (*interquartile range*, IQR) là:

\[
IQR=Q3-Q1=227{,}5-145=82{,}5
\quad\text{(nghìn VND)}.
\]

IQR mô tả độ trải của **phần giữa phân phối theo quy ước quantile đã chọn**. Nó thường **ít nhạy với giá trị cực đoan** hơn khoảng `max-min`, nên hữu ích khi dữ liệu lệch.

Một mô tả tốt không chỉ ghi “trung bình 265 nghìn” mà có thể ghi:

> “Trung vị **175 nghìn VND/đơn**; khoảng giữa Q1–Q3 là **145–227,5 nghìn VND**. Trung bình **265 nghìn VND**, cao hơn trung vị do có một đơn giá trị lớn.”

### 7.3. Sai lệch độ phân tán và dữ liệu không đối xứng

Trong phân phối đối xứng, trung vị thường gần trung bình và hai phía của phân phối có thể tương tự về độ trải. Trong dữ liệu bài:

- Khoảng giữa `Q1` và median: `175 - 145 = 30` nghìn VND.
- Khoảng giữa median và `Q3`: `227,5 - 175 = 52,5` nghìn VND.
- Khoảng cách từ `Q3` đến max: `1200 - 227,5 = 972,5` nghìn VND.

Phía trên trải xa hơn phía dưới và có một giá trị rất lớn. Có thể mô tả là **phân phối lệch phải rõ rệt trong mẫu giả định**, nhưng không suy ra rằng **mọi đơn tương lai** cũng có dạng phân phối tương tự.

## 8. IQR và quy tắc phát hiện giá trị bất thường

Một cách gắn cờ thường dùng trong boxplot là **“hàng rào” 1,5 × IQR**:

\[
\begin{aligned}
\text{Lower fence} &= Q1 - 1{,}5IQR
=145-123{,}75=21{,}25,\\
\text{Upper fence} &= Q3 + 1{,}5IQR
=227{,}5+123{,}75=351{,}25.
\end{aligned}
\]

Theo quy tắc này, **1.200 nghìn VND** nằm trên upper fence nên được **gắn cờ để kiểm tra**. Các giá trị đến 300 nghìn VND không vượt hàng rào.

**Hàng rào IQR là quy tắc phát hiện ngoại lệ mang tính mô tả, không phải quy tắc dữ liệu hợp lệ/không hợp lệ.** Đặc biệt trong doanh nghiệp, các giao dịch lớn có thể hiếm nhưng là thật và có ý nghĩa kinh tế cao. Không được tự động xóa chúng trước khi tính doanh số, giá trị đơn trung bình hay xây KPI.

Quy trình xử lý hợp lý:

1. Kiểm tra mã đơn, trạng thái hoàn tất, thời điểm, đơn vị tiền, currency và số 0 bị thêm nhầm.
2. Xác minh đơn 1.200 nghìn VND là một giao dịch hợp lệ hay là nhiều đơn bị gộp, trùng hoặc ghi nhầm.
3. Nếu là **lỗi**, sửa hoặc loại theo quy tắc chất lượng có log và người phê duyệt.
4. Nếu là **giao dịch hợp lệ**, giữ trong tổng; có thể báo **mean, median, quantile và độ nhạy** song song.
5. Chỉ cân nhắc **winsorize/capping** khi mục tiêu phân tích cần và được phê duyệt; phải lưu dấu quy tắc, ngưỡng và tác động lên kết luận.

### 8.1. Phân tích độ nhạy khi tạm bỏ giá trị lớn

Đây chỉ là **bài toán minh họa**, không phải chỉ dẫn xóa `O12` khỏi dữ liệu thực.

| Phạm vi | Số đơn | Tổng (nghìn VND) | Mean (nghìn VND) | Median (nghìn VND) |
| --- | ---: | ---: | ---: | ---: |
| **Đủ 12 đơn** | 12 | 3.180 | **265** | **175** |
| **11 đơn còn lại, để đối chiếu độ nhạy** | 11 | 1.980 | **180** | **170** |

Khi bỏ riêng đơn 1.200 nghìn VND, mean giảm **85 nghìn VND**, còn median chỉ giảm **5 nghìn VND**. Đây là ví dụ cho thấy median có thể bền hơn mean trước giá trị rất lớn. Nhưng **tổng tiền cũng giảm 1.200 nghìn VND**, nên tuyệt đối không trình bày bảng 11 đơn là tổng kinh doanh đã xác nhận của tháng.

## 9. Phân phối theo nhóm: quantile không cộng và không lấy trung bình được

Trong ví dụ có **ba kênh**, mỗi kênh bốn đơn:

| channel | Các giá trị (nghìn VND) | n | Tổng (nghìn VND) | Mean | Median | P90 (linear) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| organic | 100, 150, 220, 1.200 | 4 | 1.670 | 417,5 | 185 | 906 |
| paid | 120, 170, 200, 300 | 4 | 790 | 197,5 | 185 | 270 |
| referral | 130, 160, 180, 250 | 4 | 720 | 180 | 170 | 229 |
| **Tất cả** | **12 đơn** | **12** | **3.180** | **265** | **175** | **295** |

**Các đơn vị ở ba cột mean, median và P90 đều là nghìn VND/đơn.** `organic` có trung bình lớn vì đơn `O12`; không đủ căn cứ kết luận kênh organic tạo ra đơn tốt hơn do chỉ có bốn quan sát và chưa kiểm soát các yếu tố khác.

### 9.1. Không lấy trung bình các trung vị

Trung bình ba trung vị kênh:

\[
\frac{185+185+170}{3}=180
\quad\text{(nghìn VND)}.
\]

Nhưng trung vị trên **toàn bộ 12 đơn** là **175 nghìn VND**. Ngay cả khi mỗi nhóm cùng có bốn đơn, **trung bình các trung vị không nhất thiết bằng trung vị gộp**. Tương tự, **trung bình hoặc tổng P90 của các kênh không cho P90 toàn sản phẩm**.

Để tính quantile toàn bộ, phải có **dữ liệu ở grain đơn** hoặc một cách biểu diễn phân phối hỗ trợ gộp đúng theo phương pháp cụ thể. Nếu chỉ lưu mỗi nhóm một con số P90, thường **không đủ thông tin** để khôi phục chính xác P90 của toàn bộ đơn.

### 9.2. Mean có thể gộp nếu còn tổng và số quan sát

Khác với quantile, **mean gộp** có thể tính từ tổng và số đếm:

\[
\overline{x}_{\text{all}}
=\frac{\sum_g n_g\overline{x}_g}{\sum_g n_g}
=\frac{1670+790+720}{4+4+4}
=265.
\]

Nếu số quan sát mỗi nhóm khác nhau, **không** dùng trung bình đơn giản của mean nhóm. Dùng **tổng giá trị chia tổng số đơn** hoặc mean nhóm có trọng số `n_g`. Nhưng cách này **không** áp dụng trực tiếp để gộp median, P90, P95.

### 9.3. Không so sánh P95 của nhóm bốn đơn như chỉ số ổn định

Mỗi kênh chỉ có bốn đơn. Các phân vị rất cao của nhóm nhỏ sẽ phụ thuộc mạnh vào **một hoặc hai quan sát lớn nhất**. Nếu dashboard phân khúc theo hàng chục kênh, thị trường hay người bán, nên hiển thị **n**, số dòng thiếu, cách tính quantile và cân nhắc ngưỡng mẫu tối thiểu trước khi đưa P95 vào quyết định vận hành.

## 10. Python/pandas: tính quantile và mô tả lệch có thể tái lập

Ví dụ sau **tự chứa**, không đọc hay ghi file nào. Đơn vị của mọi số tiền trong cột `gross_value_kvnd` là **nghìn VND**. Cần có `pandas` và `NumPy` trong môi trường Python.

~~~python
import numpy as np
import pandas as pd

# Một dòng duy nhất cho mỗi đơn thuê hoàn tất.
orders = pd.DataFrame(
    [
        ("O01", "organic",  100),
        ("O02", "paid",     120),
        ("O03", "referral", 130),
        ("O04", "organic",  150),
        ("O05", "referral", 160),
        ("O06", "paid",     170),
        ("O07", "referral", 180),
        ("O08", "paid",     200),
        ("O09", "organic",  220),
        ("O10", "referral", 250),
        ("O11", "paid",     300),
        ("O12", "organic", 1200),
    ],
    columns=["order_id", "channel", "gross_value_kvnd"],
)

# 1. Kiểm tra grain, kiểu, đơn vị và dữ liệu thiếu.
assert len(orders) == 12
assert orders["order_id"].notna().all()
assert orders["order_id"].is_unique
assert orders["channel"].notna().all()
assert orders["gross_value_kvnd"].notna().all()
assert pd.api.types.is_numeric_dtype(orders["gross_value_kvnd"])
assert orders["gross_value_kvnd"].ge(0).all()

v = orders["gross_value_kvnd"]
assert int(v.sum()) == 3180

# 2. Các quantile theo nội suy tuyến tính (pandas).
probs = [0.10, 0.25, 0.50, 0.75, 0.90, 0.95]
quantiles = v.quantile(probs, interpolation="linear")
print("QUANTILES - nghìn VND")
print(quantiles)

assert np.isclose(quantiles.loc[0.10], 121.0)
assert np.isclose(quantiles.loc[0.25], 145.0)
assert np.isclose(quantiles.loc[0.50], 175.0)
assert np.isclose(quantiles.loc[0.75], 227.5)
assert np.isclose(quantiles.loc[0.90], 295.0)
assert np.isclose(quantiles.loc[0.95], 705.0)

# 3. Tóm tắt ở grain một đơn.
q1 = float(quantiles.loc[0.25])
q3 = float(quantiles.loc[0.75])
iqr = q3 - q1
lower_fence = q1 - 1.5 * iqr
upper_fence = q3 + 1.5 * iqr

overall = pd.DataFrame([{
    "n_orders": len(v),
    "gross_total_kvnd": int(v.sum()),
    "mean_kvnd": float(v.mean()),
    "median_kvnd": float(v.median()),
    "min_kvnd": int(v.min()),
    "max_kvnd": int(v.max()),
    "q1_kvnd": q1,
    "q3_kvnd": q3,
    "iqr_kvnd": iqr,
    "p90_kvnd": float(quantiles.loc[0.90]),
    "p95_kvnd": float(quantiles.loc[0.95]),
}])
print("\nTOÀN BỘ ĐƠN")
print(overall.to_string(index=False))

assert np.isclose(v.mean(), 265.0)
assert np.isclose(v.median(), 175.0)
assert np.isclose(iqr, 82.5)
assert np.isclose(lower_fence, 21.25)
assert np.isclose(upper_fence, 351.25)

# 4. Chỉ GẮN CỜ ngoại lệ theo IQR, không tự loại khỏi dữ liệu.
orders["iqr_review_flag"] = (
    orders["gross_value_kvnd"].lt(lower_fence)
    | orders["gross_value_kvnd"].gt(upper_fence)
)
flagged = orders.loc[
    orders["iqr_review_flag"],
    ["order_id", "gross_value_kvnd"]
]
assert flagged["order_id"].tolist() == ["O12"]
print("\nCẦN KIỂM TRA")
print(flagged.to_string(index=False))

# 5. Phân vị theo kênh. Mỗi nhóm chỉ có 4 đơn: diễn giải thận trọng.
by_channel = (
    orders.groupby("channel", as_index=False)
    .agg(
        n_orders=("order_id", "nunique"),
        gross_total_kvnd=("gross_value_kvnd", "sum"),
        mean_kvnd=("gross_value_kvnd", "mean"),
        median_kvnd=("gross_value_kvnd", "median"),
        p90_kvnd=(
            "gross_value_kvnd",
            lambda s: s.quantile(0.90, interpolation="linear")
        ),
    )
    .sort_values("channel")
)
assert int(by_channel["n_orders"].sum()) == len(orders)
assert int(by_channel["gross_total_kvnd"].sum()) == int(v.sum())
assert np.isclose(by_channel["median_kvnd"].mean(), 180.0)
assert not np.isclose(by_channel["median_kvnd"].mean(), v.median())
print("\nTHEO KÊNH")
print(by_channel.to_string(index=False))

# 6. Phân biệt percentile nội suy với tỷ lệ quan sát thực nghiệm.
p90_linear = float(quantiles.loc[0.90])  # 295
fraction_le_p90 = float(v.le(p90_linear).mean())  # 10/12
fraction_le_300 = float(v.le(300).mean())         # 11/12

assert np.isclose(fraction_le_p90, 10 / 12)
assert np.isclose(fraction_le_300, 11 / 12)
print("\nP90 linear:", p90_linear)
print("Tỷ lệ đơn <= P90 linear:", fraction_le_p90)
print("Tỷ lệ đơn <= 300:", fraction_le_300)

# 7. Độ nhạy với giá trị cực lớn; CHỈ để minh họa, không xóa KPI thật.
other_orders = v.loc[orders["order_id"].ne("O12")]
assert len(other_orders) == 11
assert int(other_orders.sum()) == 1980
assert np.isclose(other_orders.mean(), 180.0)
assert np.isclose(other_orders.median(), 170.0)
~~~

### 10.1. Vì sao dùng `.quantile()`, `.median()`, `.mean()`?

- `.mean()` tính tổng chia số giá trị hợp lệ, phù hợp đối chiếu tiền bình quân nhưng nhạy với đơn rất lớn.
- `.median()` cho phân vị 50% (với dữ liệu và quy ước đang dùng).
- `.quantile(q, interpolation="linear")` lấy phân vị xác định trước, theo đúng **quy tắc nội suy đã ghi**.
- `.groupby("channel").agg(...)` tạo **một dòng cho mỗi kênh**, nhưng kết quả mỗi nhóm vẫn phải kèm `n_orders` để đánh giá kích thước mẫu.
- `np.isclose()` giúp kiểm tra các giá trị tính toán dạng số thực mà không phụ thuộc phép so sánh chính xác từng bit.

Một kiểm tra quan trọng là **`len(orders) == orders["order_id"].nunique()`**. Nếu sau khi `JOIN` với bảng thanh toán hoặc dòng dịch vụ, một đơn xuất hiện nhiều lần, `quantile` có thể **thay đổi do phân phối trọng số nhân bản** mặc dù bạn vẫn nhìn thấy các mã đơn đúng.

### 10.2. NumPy để tính cùng ngưỡng

Với các phiên bản NumPy hỗ trợ tham số `method`:

~~~python
values = orders["gross_value_kvnd"].to_numpy()
np_result = np.quantile(
    values, q=[0.25, 0.50, 0.75, 0.90, 0.95],
    method="linear"
)
assert np.allclose(np_result, [145.0, 175.0, 227.5, 295.0, 705.0])
~~~

Nếu phiên bản thư viện không hỗ trợ `method`, cần kiểm tra tài liệu của phiên bản đang dùng và chọn tham số tương ứng thay vì tự đoán mặc định. **Ghi rõ phiên bản thư viện trong pipeline tái lập** khi sự khác nhau của quy tắc quantile ảnh hưởng đến quyết định.

## 11. R: `quantile()` với `type = 7`

Trong R cơ bản, `stats::quantile()` hỗ trợ nhiều quy ước, phân biệt qua tham số `type`. Bài sử dụng **`type = 7`**, cho cùng công thức nội suy ở mục 5.

~~~r
# Giá trị theo một đơn hoàn tất, đơn vị nghìn VND.
v <- c(100, 120, 130, 150, 160, 170,
       180, 200, 220, 250, 300, 1200)

stopifnot(length(v) == 12L, all(!is.na(v)), all(v >= 0))

ps <- c(0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
q <- stats::quantile(v, probs = ps, type = 7)

print(q)
print(c(
  n = length(v),
  total_kvnd = sum(v),
  mean_kvnd = mean(v),
  median_kvnd = median(v),
  iqr_kvnd = IQR(v, type = 7)
))

stopifnot(
  isTRUE(all.equal(unname(q), c(121, 145, 175, 227.5, 295, 705))),
  isTRUE(all.equal(mean(v), 265)),
  isTRUE(all.equal(median(v), 175)),
  isTRUE(all.equal(IQR(v, type = 7), 82.5))
)

# Tỷ lệ thực nghiệm các đơn có giá trị <= 295 nghìn VND.
mean(v <= unname(q["90%"]))  # 10/12 = 0.8333333...

# Phân tích độ nhạy minh họa, KHÔNG coi đây là số liệu chính thức.
v_without_largest <- v[v != max(v)]
stopifnot(
  length(v_without_largest) == 11L,
  isTRUE(all.equal(mean(v_without_largest), 180)),
  isTRUE(all.equal(median(v_without_largest), 170))
)
~~~

**Lưu ý:** phép lọc `v[v != max(v)]` chỉ phù hợp với dữ liệu minh họa vì giá trị lớn nhất **xuất hiện một lần**. Nếu dữ liệu thật có nhiều đơn cùng giá trị cực đại, cách lọc đó sẽ bỏ **tất cả** các đơn cùng mức tiền, không phải một đơn được chỉ định. Với dữ liệu kinh doanh, dùng `order_id` và quyết định xử lý dựa trên bằng chứng.

Nếu dữ liệu có `NA`, `quantile(v, na.rm=TRUE)` sẽ bỏ các quan sát thiếu, nhưng bạn cần **báo riêng số dòng thiếu** và xác minh nguyên nhân. `na.rm=TRUE` không tự làm dữ liệu đầy đủ hơn.

## 12. Trực quan hóa: histogram, boxplot và phân phối tích lũy

**Histogram** giúp xem các khoảng giá trị có bao nhiêu đơn. **Boxplot** thể hiện trung vị, tứ phân vị và những điểm bị gắn cờ theo quy ước whisker. **ECDF** thể hiện tỷ trọng quan sát không vượt một ngưỡng.

### 12.1. Ví dụ Python với ba đồ thị riêng

~~~python
import matplotlib.pyplot as plt

# Histogram: lựa chọn bin ảnh hưởng hình dạng người xem nhìn thấy.
plt.figure()
plt.hist(v, bins=[0, 100, 200, 300, 400, 800, 1300],
         edgecolor="black")
plt.xlabel("Giá trị gộp đơn (nghìn VND)")
plt.ylabel("Số đơn")
plt.title("Phân phối giá trị đơn - dữ liệu minh họa")
plt.show()

# Boxplot: quan sát các điểm vượt hàng rào theo cách vẽ của thư viện.
plt.figure()
plt.boxplot(v, vert=False)
plt.xlabel("Giá trị gộp đơn (nghìn VND)")
plt.title("Boxplot giá trị đơn")
plt.show()

# ECDF: tỷ lệ quan sát thực nghiệm dưới mỗi ngưỡng.
sorted_v = np.sort(v.to_numpy())
ecdf_y = np.arange(1, len(sorted_v) + 1) / len(sorted_v)
plt.figure()
plt.step(sorted_v, ecdf_y, where="post")
plt.xlabel("Giá trị gộp đơn (nghìn VND)")
plt.ylabel("Tỷ lệ quan sát <= ngưỡng")
plt.title("ECDF của giá trị đơn")
plt.ylim(0, 1.05)
plt.show()
~~~

**Giới hạn của cách vẽ:** kết quả histogram phụ thuộc số và mép `bins`, còn boxplot phụ thuộc quy ước tứ phân vị/whisker của công cụ. Không nên nói “có chính xác bao nhiêu đơn bất thường” chỉ bằng mắt; hãy lưu giá trị fence và danh sách ID được gắn cờ.

### 12.2. Khi nào nên dùng thang log?

Với dữ liệu **dương và lệch mạnh**, trục log có thể giúp xem phần thân phân phối rõ hơn. Nhưng:

- Log biến đổi **khoảng cách**, không giữ nguyên hiệu số tiền.
- Giá trị **0** hoặc **âm** không thể đưa trực tiếp vào `log(x)` thực.
- Một ngưỡng phân vị của **log(x)** cần được chuyển ngược thang (`exp`) nếu báo bằng VND.
- Không dùng thang log để che giấu các đơn lớn hoặc thay thế việc giải thích đơn vị.

Ví dụ: với `x > 0`, log là biến đổi tăng đơn điệu. Quantile **theo định nghĩa phân phối** tuân theo biến đổi đơn điệu khi chuyển ngược, nhưng **một số ước lượng quantile mẫu có nội suy** có thể không cho kết quả chuyển đổi trùng khít nếu **nội suy trước hay sau log**. Khi so ngưỡng bằng phần mềm, cần ghi rõ thứ tự biến đổi và phương pháp tính.

## 13. Những sai lầm phổ biến khi mô tả phân phối lệch

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ báo `AVG` của đơn | Mean nhạy với giá trị lớn | Báo **mean + median + Q1/Q3 + P90** và n |
| Gọi P90 là “90% giá trị tiền” | Percentile đo **vị trí số quan sát**, không phải tỷ trọng tiền | Nếu cần tỷ trọng tiền của top 10% đơn, xác định phép xếp hạng và tính tổng tiền riêng |
| Mặc định P90 = “đúng 90% dòng dưới ngưỡng” | Phân vị có nội suy và mẫu hữu hạn | Phân biệt `quantile(p)` và `ECDF(x)` |
| So P95 giữa các công cụ không cùng quy ước | Các thuật toán có thể trả ngưỡng khác nhau | Chốt `method="linear"` hoặc phương pháp đã thỏa thuận |
| Gộp median/P90 của ngày hoặc kênh bằng `AVG` | Quantile không gộp tuyến tính | Tính trên **toàn bộ đơn của dân số gộp** |
| Dùng histogram mà không ghi bin và đơn vị | Hình dạng phụ thuộc bin và thang trục | Ghi bin, kỳ, n và đơn vị |
| Loại mọi điểm ngoài fence 1,5×IQR | Giao dịch lớn có thể hợp lệ | Gắn cờ để điều tra; báo độ nhạy và tác động |
| Xem giá trị thiếu là 0 VND | Làm thay đổi mean, median và quantile | Giữ thiếu, đếm thiếu, xác minh nguồn trước khi điền |
| Tính quantile sau JOIN một-nhiều | Đơn nhiều dòng được lặp, làm sai phân phối | Đưa về grain **một dòng/đơn** trước |
| So percentile của nhóm n=4 như chỉ số ổn định | P90/P95 cực kỳ nhạy với n nhỏ | Hiển thị n, chu kỳ, phân phối thô và bất định |
| Dùng giá trị gộp đơn như lợi nhuận | Hai chỉ tiêu không cùng định nghĩa | Ghi rõ gross, net, refunded, recognized revenue theo hợp đồng dữ liệu |
| Suy ra nguyên nhân từ phân phối lệch | Thống kê mô tả không xác lập nhân quả | Điều tra cơ chế, phân khúc, thử nghiệm hoặc mô hình phù hợp |

## 14. Dữ liệu thiếu, bằng 0, âm và trùng lặp

Trước khi công bố các phân vị, một bảng kiểm tra tối thiểu nên có:

| Kiểm tra | Câu hỏi |
| --- | --- |
| Độ đầy đủ nguồn | Toàn bộ đơn trong kỳ đã được nạp tới thời điểm chốt chưa? |
| Khóa đơn | `order_id` có duy nhất trong snapshot đã chuẩn hóa không? |
| Trạng thái nghiệp vụ | Có lẫn đơn pending/cancelled vào tập completed không? |
| Giá trị thiếu | Bao nhiêu đơn có `gross_value_kvnd IS NULL`/`NA`, thuộc nhóm nào? |
| Số 0 | `0` có thể là đơn hợp lệ miễn phí hay là lỗi thiếu dữ liệu được ghi thành 0? |
| Số âm | Có khoản hoàn/điều chỉnh bị trộn vào giá trị đơn gộp không? |
| Tiền tệ và đơn vị | Tất cả là nghìn VND hay có lẫn VND và USD? |
| Cực trị | Đơn lớn có chứng từ hoặc giải thích hợp lệ không? |
| Kỳ đo | Ngày hoàn tất và timezone đã nhất quán chưa? |
| Độ phủ theo nhóm | Có kênh thiếu dữ liệu hoặc số đơn quá nhỏ để diễn giải P95 không? |

**Phân vị trên dữ liệu thiếu không mặc nhiên là phân vị của dân số thực.** Nếu một nhóm có các đơn lớn thường bị lỗi ETL, những đơn bị mất có thể làm P95 và mean **thấp giả tạo**. Ngược lại, nếu giao dịch bị ghi trùng, phần đuôi có thể bị thổi phồng.

Với dữ liệu thời gian, cần xác minh **event time, ingestion time, watermark, as-of snapshot** và chính sách tính lại kỳ cũ khi dữ liệu đến muộn. Không nên khẳng định biến động P90 theo tuần phản ánh hành vi khách hàng nếu một tuần đang nạp dở.

### 14.1. Kiểm tra bằng pandas trước khi tính

~~~python
# Mẫu cho dữ liệu thật; các cột bổ sung phải tồn tại trong nguồn.
# Ví dụ đã chốt một đơn/một hàng và cột tiền là số nguyên nghìn VND:
missing_amount_rows = int(orders["gross_value_kvnd"].isna().sum())
duplicate_ids = int(orders["order_id"].duplicated().sum())
negative_amount_rows = int(orders["gross_value_kvnd"].lt(0).sum())
zero_amount_rows = int(orders["gross_value_kvnd"].eq(0).sum())

print({
    "n_rows": len(orders),
    "missing_amount_rows": missing_amount_rows,
    "duplicate_order_ids": duplicate_ids,
    "negative_amount_rows": negative_amount_rows,
    "zero_amount_rows": zero_amount_rows,
})

assert missing_amount_rows == 0
assert duplicate_ids == 0
assert negative_amount_rows == 0
assert zero_amount_rows == 0  # Đúng với dữ liệu giả định của bài.
~~~

Trong nguồn thật, một giá trị 0 hoặc âm **có thể đúng nghiệp vụ** (ví dụ đơn miễn phí hoặc điều chỉnh), nhưng phải phân tích theo **định nghĩa biến giá trị gộp** đang dùng; không tự gọi tất cả là lỗi.

## 15. Diễn giải phân vị đúng với câu hỏi kinh doanh

### 15.1. Ví dụ báo cáo có ngữ cảnh

> “Trong bộ dữ liệu minh họa gồm **12 đơn thuê hoàn tất** tháng 11/2026 theo UTC, tổng giá trị gộp là **3.180.000 VND**. Giá trị một đơn **trung vị 175.000 VND**, khoảng giữa theo Q1–Q3 là **145.000–227.500 VND**. Mean **265.000 VND** cao hơn trung vị do có **một đơn 1.200.000 VND**, chiếm khoảng **37,7% tổng giá trị**. Theo nội suy tuyến tính, **P90 = 295.000 VND** và **P95 = 705.000 VND**; hai ngưỡng đuôi cần diễn giải thận trọng vì mẫu chỉ có 12 đơn.”

Thông điệp này tốt hơn “đơn trung bình 265.000 VND” vì:

- Người đọc biết **n, đơn vị, trạng thái và kỳ**.
- Có **mean** để đối chiếu tổng tiền và **median** để mô tả mức điển hình.
- Có **Q1–Q3** để hình dung vùng giữa và **P90/P95** để thấy phần đuôi.
- Giải thích **nguồn gốc độ lệch**, đồng thời thừa nhận **bất định của mẫu nhỏ**.

### 15.2. Câu nào chưa đủ căn cứ?

Tránh các kết luận sau nếu chỉ có bảng phân vị:

- “**95% đơn chắc chắn** có giá trị dưới 705.000 VND.” P95 nội suy trong mẫu không phải cam kết chắc chắn cho giao dịch tương lai, cũng không phải tỷ lệ đếm chính xác 95% của 12 quan sát.
- “Chiến dịch organic **tạo ra** đơn lớn hơn.” Phân phối theo kênh không chứng minh tác động nhân quả.
- “Đơn 1.200.000 VND **là lỗi** nên phải xóa.” Fence mô tả không phải bằng chứng sai dữ liệu.
- “Nên tăng giá vì P95 cao.” Cần thêm mục tiêu giá, chi phí, nhu cầu, độ co giãn, phân khúc và thiết kế đánh giá phù hợp.

Nếu mục tiêu là thiết kế ngưỡng cảnh báo giao dịch hoặc phân khúc khách, quantile chỉ là **đầu vào**. Cần xác định tổn thất khi báo sai, độ phủ lịch sử, ngưỡng n tối thiểu, chi phí vận hành và kiểm thử ngưỡng trên dữ liệu chưa dùng để chọn ngưỡng.

## 16. Một quy trình thực hành gọn, có thể đối soát

~~~mermaid
flowchart TD
    Q["Câu hỏi: mô tả giá trị mỗi đơn?"] --> G["Chốt grain: một order_id / kỳ"]
    G --> V["Xác minh trạng thái, tiền tệ, kỳ và dữ liệu thiếu"]
    V --> O["Sắp xếp quan sát / giữ bộ dữ liệu gốc"]
    O --> C["Tính n, tổng, mean, median, Q1/Q3, P90/P95"]
    C --> M["Ghi phương pháp nội suy và phiên bản công cụ"]
    M --> D["Xem histogram, boxplot, ECDF, độ nhạy"]
    D --> R["Báo cáo đơn vị, phần đuôi, ngoại lệ, giới hạn"]
    R --> H["Quyết định phân tích tiếp: phân khúc, thử nghiệm, dự báo"]
~~~

**Thứ tự đặc biệt quan trọng:** nếu grain chưa đúng, mọi quantile phía sau đều có thể sai; nếu nguồn chưa đủ, `p95` có thể thay đổi sau backfill; nếu không ghi phương pháp nội suy, một báo cáo R khác thuật toán với Python có thể bị coi nhầm là lỗi dữ liệu.

## 17. Bài tập thực hành

Các bài tập dưới đây dùng **chính 12 giá trị giả định ở mục 3**, trừ khi nêu tình huống riêng. Hãy giải trước rồi mở phần đáp án.

### Bài 1 — Phân biệt quantile và percentile rank

Với dữ liệu có 12 đơn, hãy giải thích:

1. `P90 = 295 nghìn VND` theo **linear/type 7** nói về đại lượng gì?
2. Có bao nhiêu đơn có giá trị **không vượt 295 nghìn VND**?
3. Có bao nhiêu đơn có giá trị **không vượt 300 nghìn VND**?
4. Vì sao hai tỷ lệ thực nghiệm ở câu 2–3 không nhất thiết bằng đúng 90%?

### Bài 2 — Tính Q1, median và Q3

Không dùng phần mềm, hãy tính `Q1`, `Q2` và `Q3` với công thức `h=(n-1)p`. Tính luôn **IQR** và giải thích nó đo phần nào của phân phối.

### Bài 3 — So hai quy ước P95

Tính `P90` và `P95` theo **nearest-rank** với công thức `ceil(np)`. So với `linear/type 7`. Tại sao chênh lệch P95 đặc biệt lớn trong mẫu này?

### Bài 4 — Mean, median và độ nhạy

Tính mean và median của 12 đơn. Nếu **chỉ để kiểm tra độ nhạy** mà không tính đơn 1.200 nghìn VND, mean và median của 11 đơn còn lại là bao nhiêu? Bạn có nên thay thế KPI chính thức của tháng bằng kết quả sau khi bỏ đơn đó không?

### Bài 5 — Gắn cờ theo IQR

Tính lower/upper fence theo quy tắc 1,5 × IQR. Đơn nào bị gắn cờ? Những bước nào phải làm trước khi quyết định đơn đó là lỗi dữ liệu?

### Bài 6 — Phân vị theo kênh

Tính median của ba kênh organic, paid và referral. Lấy trung bình ba median và so với median của toàn bộ 12 đơn. Có được dùng trung bình các P90 theo kênh để đại diện P90 toàn sản phẩm không?

### Bài 7 — Grain và phép nối

Giả sử đơn `O12` có **3 dòng dịch vụ**, còn 11 đơn khác mỗi đơn 1 dòng. Một người nối bảng đơn với bảng dòng dịch vụ rồi tính `quantile(gross_value_kvnd, 0.95)` ngay trên kết quả, trong đó giá trị **1.200 nghìn VND bị lặp 3 lần**. Họ còn đang mô tả phân phối **mỗi đơn** không? Hãy nêu cách sửa có thể đối soát.

### Bài 8 — Báo cáo cho người quản lý

Viết đoạn tối đa bốn câu gồm **n**, tổng giá trị, **mean**, **median**, **Q1–Q3**, một mốc phân vị đuôi và ít nhất **một giới hạn suy luận**. Không dùng từ “chắc chắn” khi nói về các đơn trong tương lai.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** (1) `P90=295` là **ngưỡng nội suy phân vị 90** theo linear/type 7, đo bằng nghìn VND. (2) Có **10/12 = 83,33%** đơn không vượt 295. (3) Có **11/12 = 91,67%** đơn không vượt 300. (4) Phân vị nội suy nằm giữa quan sát và **không yêu cầu** đúng 90% các điểm mẫu có giá trị nhỏ hơn hoặc bằng ngưỡng. Tỷ lệ đếm là ECDF, khác bài toán ước lượng quantile.

**Bài 2:** `Q1=145`, vì `h=2,75` nội suy giữa 130 và 150. `Q2=175`, vì `h=5,5` nội suy giữa 170 và 180. `Q3=227,5`, vì `h=8,25` nội suy giữa 220 và 250. `IQR = 227,5-145=82,5` nghìn VND; nó tóm tắt độ trải phần giữa của phân phối theo quy ước quantile đang dùng.

**Bài 3:** Nearest-rank: `P90 = x_ceil(12×0,90) = x11 = 300`; `P95 = x_ceil(12×0,95) = x12 = 1200`. Linear: `P90=295`, `P95=705`. Khác biệt P95 lớn do chỉ có **12 quan sát** và khoảng từ **300** đến **1200** rất rộng. Không tự gọi một công thức là sai mà phải chốt chuẩn đo.

**Bài 4:** Với 12 đơn, tổng `3180` và mean `3180/12=265`, median `(170+180)/2=175` nghìn VND. Với 11 đơn còn lại, tổng `1980`, mean `1980/11=180`, median là giá trị giữa thứ 6 = `170`. Không thay số liệu chính thức khi đơn lớn hợp lệ; bảng 11 đơn chỉ là **phân tích độ nhạy**.

**Bài 5:** `IQR=82,5`, `1,5×IQR=123,75`; lower fence `145−123,75=21,25`, upper fence `227,5+123,75=351,25`. Chỉ `O12=1200` nằm ngoài fence. Trước khi xử lý cần kiểm tra **đơn vị, trạng thái, khóa trùng, chứng từ, nguồn tiền, lỗi nhập liệu và mốc thời gian**; nếu hợp lệ phải giữ trong tổng.

**Bài 6:** Median organic `(150+220)/2=185`, paid `(170+200)/2=185`, referral `(160+180)/2=170` nghìn VND. Trung bình ba median `180`, khác median toàn bộ `175`. Không gộp P90 bằng trung bình các P90 nhóm; cần phân phối gốc hoặc biểu diễn phân phối cho phép tính phân vị gộp đúng.

**Bài 7:** Sau nối, `O12` có thể thành ba dòng và phân phối bị **trọng số hóa theo số dòng dịch vụ**, không còn là phân phối mỗi đơn. Phải tạo bảng **một dòng/`order_id`** có giá trị đơn đúng định nghĩa (tổng hợp các dòng dịch vụ hoặc dùng giá trị đơn gốc đã xác nhận), kiểm tra unique `order_id` rồi mới tính quantile. Đối soát **số đơn** và **tổng giá trị** trước/sau biến đổi để phát hiện fan-out.

**Bài 8:** Ví dụ: “Trong **12 đơn hoàn tất** tháng 11/2026 theo UTC, tổng giá trị gộp là **3.180.000 VND**. Mean **265.000 VND**, trung vị **175.000 VND**, Q1–Q3 **145.000–227.500 VND**. Theo linear/type 7, P90 **295.000 VND**; một đơn **1.200.000 VND** tạo đuôi phải mạnh. Vì mẫu chỉ có 12 đơn giả định, không suy rộng ngưỡng đuôi thành cam kết cho những đơn tương lai.”

</details>

## 18. Checklist trước khi công bố phân vị

- [ ] Câu hỏi đã chốt **đơn vị quan sát**, dân số, trạng thái nghiệp vụ, kỳ và timezone.
- [ ] Một đơn chỉ xuất hiện **một lần** khi đo giá trị mỗi đơn; không có fan-out từ dòng hàng/thanh toán.
- [ ] Đơn vị tiền được ghi rõ: **VND**, **nghìn VND** hay đơn vị khác; không trộn giá trị gộp với tiền ròng.
- [ ] Đã đối soát **n**, tổng, min–max, mean, median và số dòng thiếu/trùng/bất thường.
- [ ] Phân biệt **quantile `p`** với **percentile `100p`** và **percentile rank/ECDF**.
- [ ] Đã ghi **quy ước nội suy** (ví dụ pandas linear / R type 7) và phiên bản công cụ nếu cần tái lập.
- [ ] Với phân phối lệch, báo **mean + median + Q1/Q3/IQR** và thêm P90/P95 khi có giá trị sử dụng.
- [ ] Không mặc định percentile nội suy là tỷ lệ đếm chính xác `p×100%` của mẫu hữu hạn.
- [ ] Không lấy trung bình **median/P90/P95** của các nhóm để có phân vị gộp.
- [ ] Mọi nhóm/kỳ có **n**, độ phủ nguồn và trạng thái dữ liệu đủ điều kiện tính, nhất là khi so phân vị đuôi.
- [ ] Giá trị ngoài hàng rào IQR được **gắn cờ kiểm tra**, không tự xóa khi chưa có bằng chứng lỗi.
- [ ] Đã tách phân tích độ nhạy khỏi KPI chính thức, giữ lịch sử quyết định sửa hoặc loại dữ liệu.
- [ ] Biểu đồ có nhãn **đơn vị và trục**, ghi bin/scale khi làm thay đổi cách nhìn phân phối.
- [ ] Không suy luận nhân quả, khả năng dự báo chắc chắn hay chính sách giá chỉ từ thống kê mô tả.

## 19. Ghi nhớ

**Quantile và percentile giúp trả lời “ngưỡng ở vị trí nào của phân phối?”**, còn **percentile rank/ECDF** trả lời “bao nhiêu quan sát không vượt một ngưỡng cụ thể?”. Hai câu hỏi liên quan nhưng không hoàn toàn giống nhau trong mẫu hữu hạn, đặc biệt khi phần mềm dùng **nội suy**.

Với bộ dữ liệu 12 đơn giả định, mean **265 nghìn VND** cao hơn median **175 nghìn VND** do phân phối có **đuôi phải dài**; `Q1=145`, `Q3=227,5`, `P90=295` và `P95=705` nghìn VND theo nội suy tuyến tính. Một đơn **1.200 nghìn VND** chiếm khoảng **37,7% tổng giá trị**, nhưng không mặc nhiên là lỗi. Một bản báo cáo đáng tin cần giữ đồng thời **grain, n, đơn vị, cách tính quantile, phân phối, phần đuôi và giới hạn dữ liệu**, để những phân tích chuyên sâu hơn trong **DATA_ANALYTICS** thực sự có căn cứ.
