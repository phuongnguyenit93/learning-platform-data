# Biến đổi log, tỷ lệ, chỉ số chuẩn hóa và các phép đổi thang

Trong **Data Analytics**, cùng một bảng số liệu có thể được biểu diễn dưới nhiều dạng: doanh thu bằng nghìn VND hoặc triệu VND, tỷ lệ chuyển đổi bằng số thập phân hoặc phần trăm, doanh thu sau phép log, hay điểm chuẩn hóa để so sánh các nhóm. Những phép biến đổi này giúp khám phá phân phối, giảm ảnh hưởng của độ lệch, đưa các biến về thang đo phù hợp và chuẩn bị dữ liệu cho mô hình. Tuy nhiên, **đổi thang đúng về mặt toán học chưa chắc đúng về mặt nghiệp vụ**.

Ví dụ, kênh có 80 đơn từ 400 phiên truy cập đạt tỷ lệ 20%, trong khi kênh có 10 đơn từ 100 phiên đạt 10%. So sánh số đơn thô và tỷ lệ cho hai câu trả lời khác nhau. Nếu tính trung bình đơn giản của tỷ lệ giữa các kênh thay vì tỷ lệ gộp theo phiên, KPI lại có thể sai. Tương tự, lấy log một giá trị doanh thu âm, chuẩn hóa dùng dữ liệu tương lai, hoặc điền 0 vào mẫu số chưa biết đều có thể làm hỏng kết luận phân tích.

Bài thuộc chương **Làm sạch và biến đổi** này hướng dẫn **khi nào dùng log, tỷ lệ, chỉ số chuẩn hóa và đổi đơn vị/thang đo**, cách tính bằng **Python với NumPy và pandas**, cách kiểm tra kết quả và cách diễn giải trước khi đưa ra khuyến nghị kinh doanh.

> **Dữ liệu và quy tắc trong bài đều là giả định học tập.** Các giá trị tiền có đơn vị **nghìn VND**; bốn kênh được đo trong cùng một kỳ đã chốt và không chồng lấn phiên truy cập. Ở tình huống này, mỗi phiên truy cập đủ điều kiện có nhiều nhất một đơn thanh toán thành công. Vì vậy số đơn có thể dùng làm tử số của tỷ lệ chuyển đổi theo phiên. Quy tắc đó không được mặc nhiên áp dụng cho mọi hệ thống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **đổi đơn vị**, **tạo tỷ lệ**, **biến đổi log**, **chuẩn hóa z-score** và **đưa về thang min–max**.
2. Chọn mẫu số và đơn vị phù hợp; xử lý **mẫu số bằng 0 hoặc chưa biết**, tránh nhầm tỷ lệ gộp với trung bình tỷ lệ nhóm.
3. Áp dụng `log()`, `log1p()`, `expm1()` đúng miền giá trị và giải thích kết quả trên thang ban đầu.
4. Tính z-score, min–max, chỉ số cơ sở 100 và nhận diện vấn đề khi độ lệch chuẩn hoặc khoảng biến thiên bằng 0.
5. Giữ lại tham số biến đổi để áp dụng nhất quán cho dữ liệu mới, không làm rò rỉ thông tin từ tập kiểm tra vào tập huấn luyện.
6. Kiểm chứng công thức, đơn vị, tổng đối chứng và tác động của phép biến đổi lên KPI, phân khúc và dự báo.

## 2. Chọn phép biến đổi từ câu hỏi kinh doanh

Trước tiên phải biết **đơn vị quan sát (grain)**, đơn vị đo và đại lượng cần trả lời. Mỗi phép biến đổi giải quyết một nhu cầu khác nhau.

| Phép biến đổi | Ví dụ | Mục đích | Điều cần bảo vệ |
| --- | --- | --- | --- |
| **Đổi đơn vị tuyến tính** | VND → nghìn VND bằng chia 1.000 | Dễ đọc và tính toán, không đổi bản chất số liệu | Gắn rõ đơn vị; không trộn các cột đã/ chưa đổi |
| **Tỷ lệ** | Đơn thành công / phiên đủ điều kiện | So sánh giữa nhóm có quy mô khác nhau | Tử số, mẫu số cùng định nghĩa, cùng kỳ |
| **Chỉ số cơ sở 100** | KPI hiện tại / KPI kỳ gốc × 100 | Theo dõi biến động so với mức tham chiếu | Kỳ gốc cố định, mẫu số gốc khác 0 |
| **Log / log1p** | `log1p(revenue_kvnd)` | Nén dải giá trị lớn, mô tả biến động nhân | Miền giá trị, đơn vị, phép đảo ngược |
| **Z-score** | (giá trị − trung bình)/độ lệch chuẩn | So mức lệch tương đối với một nhóm tham chiếu | Nhóm chuẩn, công thức độ lệch chuẩn |
| **Min–max** | (giá trị − min)/(max − min) | Đặt biến vào thang tham chiếu, thường 0–1 trên tập fit | Min/max được cố định, xử lý mẫu không biến thiên |
| **Robust scaling** | (giá trị − trung vị)/IQR | Giảm độ nhạy của tâm/thang đo với giá trị cực trị | IQR khác 0, không coi giá trị là bất thường chỉ vì điểm cao |

**Không phép nào tự sửa lỗi nguồn.** Nếu 80 đơn bị đếm đôi do sự kiện đồng bộ trùng, chia cho 400 phiên không tạo được tỷ lệ đúng; nếu doanh thu sai đơn vị, lấy log chỉ che bớt độ lớn của sai lệch.

## 3. Bộ dữ liệu minh họa: bốn kênh, một kỳ đã chốt

Mỗi dòng là **một kênh trong cùng kỳ**. Các phiên truy cập thuộc đúng một kênh, đơn hàng thanh toán thành công được gán vào kênh của phiên và dữ liệu đã chốt đầy đủ.

| channel | sessions (phiên) | paid_orders (đơn) | revenue_kvnd (nghìn VND) |
| --- | ---: | ---: | ---: |
| web | 100 | 10 | 200 |
| app | 200 | 10 | 300 |
| partner | 100 | 0 | 0 |
| direct | 400 | 80 | 2.000 |
| **Tổng** | **800** | **100** | **2.500** |

Trong ví dụ này:

- **web:** 10 đơn từ 100 phiên, tỷ lệ chuyển đổi 10%.
- **app:** 10 đơn từ 200 phiên, tỷ lệ 5%.
- **partner:** có 100 phiên nhưng **0 đơn thực sự**; tỷ lệ 0% là có nghĩa.
- **direct:** có 80 đơn từ 400 phiên, tỷ lệ 20%.
- Các số tiền không âm; **partner = 0** là doanh thu bằng 0 đã xác nhận, không phải dữ liệu thiếu.

Tổng **2.500 nghìn VND = 2.500.000 VND = 2,5 triệu VND**. Phải tách đổi **đơn vị hiển thị** khỏi thay đổi **định nghĩa chỉ số**: số này là tổng giá trị được gán cho những đơn thành công theo quy tắc giả định, chưa tự chứng minh là doanh thu thuần kế toán.

### 3.1. Tạo dữ liệu bằng pandas

~~~python
import numpy as np
import pandas as pd

df = pd.DataFrame({
    "channel": ["web", "app", "partner", "direct"],
    "sessions": [100, 200, 100, 400],
    "paid_orders": [10, 10, 0, 80],
    "revenue_kvnd": [200.0, 300.0, 0.0, 2000.0],
})

assert df["channel"].is_unique
assert df[["sessions", "paid_orders"]].notna().all().all()
assert (df["sessions"] >= 0).all()
assert (df["paid_orders"] >= 0).all()
# Hợp đồng tình huống: mỗi phiên đủ điều kiện có tối đa một đơn.
assert (df["paid_orders"] <= df["sessions"]).all()
assert (df["revenue_kvnd"] >= 0).all()
assert df["sessions"].sum() == 800
assert df["paid_orders"].sum() == 100
assert df["revenue_kvnd"].sum() == 2500
~~~

Trong hệ thống thật, số đơn có thể **lớn hơn số phiên có chuyển đổi** nếu một phiên mua nhiều lần. Khi đó tỷ lệ chuyển đổi theo phiên phải dùng **số phiên có ít nhất một chuyển đổi** làm tử số, không được dùng bừa số đơn. Việc kiểm tra `paid_orders <= sessions` trong mã chỉ đúng vì **hợp đồng cụ thể của dữ liệu giả định này**.

## 4. Biến đổi tỷ lệ: phải chọn đúng tử số và mẫu số

### 4.1. Các tỷ lệ phục vụ câu hỏi khác nhau

Với mỗi kênh \(c\), ta định nghĩa:

\[
\text{conversion\_rate}_c
=\frac{\text{paid\_orders}_c}{\text{sessions}_c},
\qquad
\text{orders\_per\_1000}_c
=1000\times\text{conversion\_rate}_c.
\]

Và hai chỉ số giá trị:

\[
\text{revenue\_per\_session}_c
=\frac{\text{revenue\_kvnd}_c}{\text{sessions}_c},
\qquad
\text{AOV}_c
=\frac{\text{revenue\_kvnd}_c}{\text{paid\_orders}_c}.
\]

`revenue_per_session` có đơn vị **nghìn VND/phiên**; AOV ở đây có đơn vị **nghìn VND/đơn**. Hai chỉ số hoàn toàn khác nhau, dù đều lấy doanh thu làm tử số.

| Kênh | Conversion rate | Đơn / 1.000 phiên | Nghìn VND/phiên | AOV (nghìn VND/đơn) |
| --- | ---: | ---: | ---: | ---: |
| web | 10% | 100 | 2,00 | 20 |
| app | 5% | 50 | 1,50 | 30 |
| partner | 0% | 0 | 0,00 | **Không xác định** |
| direct | 20% | 200 | 5,00 | 25 |

**AOV của partner không phải 0:** tỷ số \(0/0\) không xác định. Điều đúng là kênh có **0 đơn**, nên không có giá trị trung bình mỗi đơn để đo. Dùng 0 ở đây sẽ ngụ ý đã quan sát một mức AOV bằng 0, khác với thực tế **không có đơn**.

### 4.2. Mẫu số bằng 0 và mẫu số chưa biết

Phân biệt:

1. **0 đơn / 100 phiên = 0%:** hợp lệ, vì mẫu số khác 0 và nguồn đã chốt.
2. **0 đơn / 0 phiên:** chưa xác định tỷ lệ chuyển đổi; không tự là 0%.
3. **10 đơn / số phiên NA:** chưa thể xác định tỷ lệ, không được giả định mẫu số là 0 hay lấy số khác thay thế không có căn cứ.
4. **Giá trị thiếu do đồng bộ:** số 0 được quan sát và NA chưa biết phải được giữ khác nhau.

Khi phân tích nhóm có ít phiên, tỷ lệ như **1/2 = 50%** có độ bất định cao hơn **500/1.000 = 50%**, dù cùng tỷ lệ điểm. Chuẩn hóa quy mô bằng tỷ lệ **không xóa được sai số lấy mẫu**; cân nhắc khoảng tin cậy hoặc mô hình phù hợp trước khi xếp hạng.

### 4.3. Tỷ lệ gộp không bằng trung bình đơn giản các tỷ lệ nhóm

Tỷ lệ chuyển đổi toàn bộ dữ liệu:

\[
\text{CR}_{\text{gộp}}
=\frac{10+10+0+80}{100+200+100+400}
=\frac{100}{800}=\mathbf{12{,}5\%}.
\]

Nếu chỉ lấy trung bình bốn tỷ lệ kênh:

\[
\text{CR}_{\text{bình quân kênh}}
=\frac{10\%+5\%+0\%+20\%}{4}
=\mathbf{8{,}75\%}.
\]

**Hai con số không có nghĩa giống nhau.** Bình quân kênh cho mỗi kênh **trọng số bằng nhau**; tỷ lệ gộp cho mỗi **phiên đủ điều kiện** trọng số bằng nhau. Nếu mục đích là “trong 800 phiên, bao nhiêu phần trăm chuyển đổi?”, dùng **12,5%**. Nếu mục đích là “kênh trung bình có tỷ lệ bao nhiêu?”, **8,75%** có thể hữu ích nếu định nghĩa các kênh như những đơn vị ngang hàng.

Không dùng trung bình tỷ lệ nhóm để thay tỷ lệ gộp nếu nhóm có mẫu số khác nhau. Tương tự, tỷ lệ hủy chung phải dựa trên **tổng số hủy/tổng đơn đủ điều kiện**, không phải trung bình không trọng số của các tỷ lệ ngày hay phân khúc.

### 4.4. Phần trăm và điểm phần trăm

Từ tỷ lệ 5% lên 10% là:

- **Tăng 5 điểm phần trăm**: \(10\%-5\%=5\) điểm phần trăm.
- **Tăng 100% tương đối** so với mức cũ: \((10\%-5\%)/5\%=100\%\).

Nói “tăng 5%” trong trường hợp này là mơ hồ và có thể sai. Khi so KPI tỷ lệ, hãy nêu rõ **điểm phần trăm (percentage points)** hay **phần trăm thay đổi tương đối**.

## 5. Biến đổi log: nén độ lệch nhưng không xóa bản chất phân phối

### 5.1. Miền xác định và ý nghĩa

Log tự nhiên \(\ln(x)\) chỉ có giá trị hữu hạn trong số thực khi **\(x>0\)**. Với \(x=0\), \(\ln(0)\) không hữu hạn; với \(x<0\), log thực không xác định.

Với dữ liệu không âm có thể chứa 0, một phép biến đổi thường dùng là:

\[
y=\ln(1+x)=\operatorname{log1p}(x),\qquad x\ge 0.
\]

Phép đảo tương ứng:

\[
x=e^y-1=\operatorname{expm1}(y).
\]

`log1p()` có ý nghĩa số học ổn định hơn `log(1+x)` cho giá trị \(x\) rất nhỏ, và cho **0 khi \(x=0\)**. Nó không tự xử lý dữ liệu **âm dưới −1**, và với giá trị âm trong khoảng \((-1,0)\) phép log1p vẫn có thể tính được về toán học nhưng cần ý nghĩa nghiệp vụ riêng; **bài này chỉ áp dụng cho tiền không âm**.

| Giá trị `revenue_kvnd` | `log1p(revenue_kvnd)` (xấp xỉ) | Giải thích |
| ---: | ---: | --- |
| 0 | 0,0000 | Số 0 hợp lệ vẫn được giữ. |
| 200 | 5,3033 | Nén khác biệt về độ lớn. |
| 300 | 5,7071 | Kênh có nhiều tiền hơn vẫn có giá trị log cao hơn. |
| 2.000 | 7,6014 | Giá trị cao được nén đáng kể so với thang tiền gốc. |

Log là phép biến đổi **đơn điệu tăng** trên miền áp dụng: nếu \(x_a<x_b\) thì \(\operatorname{log1p}(x_a)<\operatorname{log1p}(x_b)\). Nó **không đổi thứ tự** các giá trị hợp lệ, nhưng thay đổi **khoảng cách**, độ lệch, trung bình và cách diễn giải hệ số trong mô hình.

### 5.2. Không áp log bừa lên doanh thu âm

Doanh thu thuần có thể âm vì hoàn tiền hoặc điều chỉnh. Không nên tự đổi dấu, lấy trị tuyệt đối, hoặc cộng một hằng số cho mọi giao dịch chỉ để phép log chạy:

- `log(abs(x))` làm mất **dấu kinh tế** của hoàn tiền.
- `log(x + C)` phụ thuộc hằng số \(C\), thay đổi kết quả khi đơn vị tiền đổi.
- `log1p(x)` không phải một công thức thay thế phổ quát cho mọi giá trị tiền âm.

Nếu dữ liệu có âm, cần xác định mục đích: phân tích **giá trị giao dịch dương**, tách **thu/hoàn**, dùng biến đổi phù hợp cho số có dấu (ví dụ biến đổi có dấu được định nghĩa rõ), hoặc dùng một họ biến đổi hỗ trợ giá trị âm trong mô hình với giả định thích hợp. Không âm thầm xóa bản ghi thật để được một phân phối dễ mô hình hóa.

### 5.3. Đơn vị trước khi log là một phần của định nghĩa

`log1p(200)` khi 200 là **nghìn VND** không bằng `log1p(200000)` khi 200.000 là **VND**. Bởi phép **+1**, thay đổi đơn vị làm thay đổi giá trị log không chỉ bằng một hằng số cố định trên toàn dải, đặc biệt gần 0.

Vì vậy, phải cố định **đơn vị, định nghĩa x và phép biến đổi** trong tài liệu mô hình. Với `log(x)` của số dương, đổi đơn vị theo một hệ số tạo ra một hằng số cộng trong log; với `log1p(x)`, tác động phức tạp hơn do số 1. Không so trực tiếp điểm log của hai nguồn dùng đơn vị khác nhau.

### 5.4. Đảo log không biến trung bình trên log thành trung bình tiền

Giả sử hai quan sát độc lập \(x=[0,200]\) nghìn VND. Trung bình theo thang gốc là:

\[
\bar{x}=(0+200)/2=\mathbf{100}.
\]

Nhưng đảo **trung bình của hai giá trị log1p** cho:

\[
\operatorname{expm1}\left(
\frac{\ln(1+0)+\ln(1+200)}{2}
\right)=\sqrt{201}-1\approx\mathbf{13{,}18}.
\]

Đây **không** phải trung bình cộng 100. Nói chung, vì phép mũ là phi tuyến, **đảo biến đổi của giá trị dự báo trung bình trên thang log không tự cho giá trị kỳ vọng trên thang gốc**. Khi dùng mô hình hồi quy trên `log1p(y)`, nếu muốn ước lượng kỳ vọng số tiền trên thang gốc, cần xem xét cách hiệu chỉnh bias khi biến đổi ngược và phân phối phần dư; không chỉ gọi `expm1()` rồi gắn nhãn “doanh thu kỳ vọng”.

## 6. Chuẩn hóa z-score: đo khoảng cách so với một nhóm tham chiếu

Với một bộ số liệu \(x_1,\ldots,x_n\), chuẩn hóa z-score theo **trung bình** \(\mu\) và **độ lệch chuẩn** \(\sigma\):

\[
z_i=\frac{x_i-\mu}{\sigma},
\quad
\mu=\frac{1}{n}\sum_i x_i,
\quad
\sigma=\sqrt{\frac{1}{n}\sum_i(x_i-\mu)^2}.
\]

Ở đây dùng **độ lệch chuẩn quần thể của bốn kênh** (`ddof=0`) để minh họa. Một số công cụ, như `pandas.Series.std()` mặc định, dùng `ddof=1` — **độ lệch chuẩn mẫu** — và sẽ cho z-score khác. Phải ghi rõ quy ước để tái lập.

Đối với tỷ lệ chuyển đổi \([10\%,5\%,0\%,20\%]\):

- Trung bình **không trọng số theo kênh**: \(\mu=8{,}75\%\).
- Độ lệch chuẩn quần thể: \(\sigma\approx7{,}3951\) **điểm phần trăm**.
- Các z-score xấp xỉ lần lượt là **0,169; −0,507; −1,183; 1,521**.

| Kênh | Conversion rate | Z-score, `ddof=0` | Diễn giải |
| --- | ---: | ---: | --- |
| web | 10% | 0,169 | Cao hơn mức bình quân của bốn kênh khoảng 0,169 độ lệch chuẩn. |
| app | 5% | −0,507 | Dưới mức bình quân. |
| partner | 0% | −1,183 | Dưới mức bình quân. |
| direct | 20% | 1,521 | Cao hơn mức bình quân. |

**Không được hiểu z-score là “mức tin cậy thống kê” hoặc “xác suất xảy ra”** nếu chưa có mô hình phân phối và thiết kế lấy mẫu thích hợp. Bốn kênh là một bộ ví dụ rất nhỏ, tỷ lệ còn có mẫu số khác nhau. Z-score ở đây chỉ **đổi thang để mô tả vị trí tương đối giữa bốn kênh**, không chứng minh direct hoạt động tốt hơn do một nguyên nhân cụ thể.

### 6.1. Độ lệch chuẩn bằng 0

Nếu mọi kênh cùng tỷ lệ 10%, \(\sigma=0\) và công thức z-score có phép chia 0. **Không tự gán 0 cho mọi quan sát nếu hợp đồng không quy định như vậy**: điểm chuẩn hóa không xác định do không có biến thiên. Trong mã có thể trả NA hoặc xử lý theo quy ước của pipeline được công bố.

### 6.2. Chuẩn hóa theo nhóm có thể thay đổi mục tiêu so sánh

Nếu chuẩn hóa **trong từng vùng**, mỗi điểm z cho biết một kênh lệch bao nhiêu so với **các kênh trong vùng đó**, không còn là độ lệch so với tất cả kênh toàn doanh nghiệp. Một kênh đứng đầu vùng yếu có thể có z-score cao nhưng tỷ lệ tuyệt đối thấp hơn kênh đứng giữa vùng mạnh.

Vì vậy, luôn ghi **nhóm tham chiếu, giai đoạn tham chiếu và cách tính độ lệch chuẩn**. Không dùng z-score theo nhóm để xếp hạng mức hiệu quả tuyệt đối khi các nhóm có phân phối khác nhau.

## 7. Min–max và chỉ số cơ sở 100

### 7.1. Min–max đưa dữ liệu về khoảng tham chiếu

Với giá trị nhỏ nhất \(x_{\min}\) và lớn nhất \(x_{\max}\) của **tập dùng để fit**, phép chuẩn hóa min–max:

\[
x_i'=\frac{x_i-x_{\min}}{x_{\max}-x_{\min}},
\qquad x_{\max}>x_{\min}.
\]

Với bốn tỷ lệ chuyển đổi, \(x_{\min}=0\%\), \(x_{\max}=20\%\), kết quả:

| Kênh | Tỷ lệ | Min–max |
| --- | ---: | ---: |
| web | 10% | **0,50** |
| app | 5% | **0,25** |
| partner | 0% | **0,00** |
| direct | 20% | **1,00** |

**0 và 1 là mốc tương đối trong tập đã fit**, không có nghĩa tỷ lệ chuyển đổi đạt 0% và 100%. Kênh direct có min–max bằng 1 nhưng tỷ lệ gốc chỉ là 20%.

Nếu áp cùng \(x_{\min}=0\%, x_{\max}=20\%\) cho dữ liệu mới có tỷ lệ 30%, giá trị min–max sẽ là **1,50**, nằm ngoài khoảng 0–1. Điều này **có thể đúng**, vì điểm mới vượt phạm vi lịch sử. Nếu muốn cắt điểm về 1 (*clipping*), cần chọn và công bố chính sách đó — clipping làm mất thông tin độ vượt.

Nếu \(x_{\max}=x_{\min}\), mẫu số bằng 0. Phải có quy tắc xử lý riêng (ví dụ NA và cờ `constant_feature`); không mặc nhiên coi chuẩn hóa đã thành công.

### 7.2. Chỉ số với kỳ gốc bằng 100

Để so **tỷ lệ chuyển đổi với một mức tham chiếu 5%**, ta có thể tạo chỉ số:

\[
\text{index}_{c}
=100\times\frac{\text{CR}_{c}}{5\%}.
\]

Kết quả: web **200**, app **100**, partner **0**, direct **400**. Chỉ số **200** có nghĩa tỷ lệ gốc của web **gấp 2 lần** mức tham chiếu 5%, **không có nghĩa tỷ lệ chuyển đổi bằng 200%**.

Nếu tỷ lệ tham chiếu bằng 0, tỷ số không xác định. Nếu mốc tham chiếu thay đổi theo từng tháng, điểm chỉ số cũng đổi; cần giữ **base period / base value** cố định và lưu lại trong báo cáo để so được các kỳ.

**Đổi thang không tạo thêm thông tin:** 10%, 0,10, 100 đơn/1.000 phiên và chỉ số 200 trên mốc 5% đều mô tả **cùng tỷ lệ web dưới các đơn vị/tham chiếu khác nhau**. Mỗi cách phù hợp một câu hỏi; không được cộng chúng với nhau như những đại lượng độc lập.

## 8. Robust scaling và cách ứng xử với giá trị cực trị

Doanh thu hoặc giá trị đơn hàng thường lệch phải; một số đơn lớn có thể kéo mạnh trung bình và độ lệch chuẩn. Một cách đổi thang khác dùng **trung vị** và **khoảng tứ phân vị**:

\[
\text{robust}(x)
=\frac{x-\operatorname{median}(x)}
{Q_{0.75}(x)-Q_{0.25}(x)}
=\frac{x-\operatorname{median}(x)}{\mathrm{IQR}}.
\]

Khác z-score theo trung bình và độ lệch chuẩn, tâm/thang đo này **thường ít nhạy hơn** với một vài giá trị cực trị. Nhưng nó vẫn cần \(\mathrm{IQR}>0\) để chia, và **không tự loại bỏ lỗi dữ liệu hay ngoại lệ nghiệp vụ**.

Với bốn tỷ lệ chuyển đổi trong ví dụ, nếu dùng **phân vị linear kiểu pandas**:

- Giá trị đã sắp: \([0\%,5\%,10\%,20\%]\).
- Trung vị: **7,5%**.
- Q1: **3,75%**; Q3: **12,5%**; IQR: **8,75 điểm phần trăm**.

Điểm robust lần lượt là khoảng **0,286; −0,286; −0,857; 1,429** cho web, app, partner, direct. Đây chỉ là cách **đo vị trí tương đối**, không phải mức độ chắc chắn, và bốn quan sát là quá ít để tự đưa ra kết luận bất thường.

Trong mô hình có giá trị thiếu, cần quyết định việc **loại, điền hay giữ thiếu** trước khi fit scaler; thay dữ liệu thiếu bằng 0 khi 0 không phải quan sát thật sẽ làm thay đổi trung vị và phân vị. Scaler không thay thế bước xử lý chất lượng dữ liệu.

## 9. Ví dụ Python đầy đủ: tạo, đổi thang và kiểm tra

Đoạn mã sau nối tiếp DataFrame `df` từ mục 3. Nó ghi rõ quy tắc tính **tỷ lệ**, **log**, **z-score**, **min–max** và **chỉ số tham chiếu**, đồng thời tự kiểm tra các kết quả số học bằng NumPy. Mọi số tiền đều tính theo nghìn VND.

~~~python
import numpy as np
import pandas as pd

# df đã được tạo ở mục 3.
sessions = df["sessions"].to_numpy(dtype=float)
orders = df["paid_orders"].to_numpy(dtype=float)
revenue = df["revenue_kvnd"].to_numpy(dtype=float)

# np.divide(..., where=...) tránh thực hiện chia cho 0.
def safe_ratio(numerator, denominator):
    result = np.full(
        denominator.shape, np.nan, dtype=float
    )
    np.divide(
        numerator, denominator,
        out=result, where=denominator > 0
    )
    return result


df["conversion_rate"] = safe_ratio(orders, sessions)
df["orders_per_1000_sessions"] = 1000 * df["conversion_rate"]
df["revenue_per_session_kvnd"] = safe_ratio(revenue, sessions)
df["aov_kvnd"] = safe_ratio(revenue, orders)

assert pd.isna(
    df.loc[df["channel"] == "partner", "aov_kvnd"]
).all()

# Không dùng log tiền âm nếu hợp đồng chỉ cho phép tiền không âm.
assert (df["revenue_kvnd"] >= 0).all()
df["log1p_revenue"] = np.log1p(revenue)
np.testing.assert_allclose(
    np.expm1(df["log1p_revenue"].to_numpy()),
    revenue
)

rates = df["conversion_rate"].to_numpy(dtype=float)
assert np.isfinite(rates).all()
mean_rate = rates.mean()
std_rate = rates.std(ddof=0)  # Độ lệch chuẩn quần thể.

if std_rate > 0:
    df["conversion_z"] = (rates - mean_rate) / std_rate
else:
    df["conversion_z"] = np.nan

minimum, maximum = rates.min(), rates.max()
if maximum > minimum:
    df["conversion_minmax"] = (
        (rates - minimum) / (maximum - minimum)
    )
else:
    df["conversion_minmax"] = np.nan

base_rate = 0.05  # Mức tham chiếu đã chốt: 5%.
assert base_rate > 0
df["conversion_index_base100"] = 100 * rates / base_rate

# Đối chiếu với kết quả tính tay.
np.testing.assert_allclose(rates, [0.10, 0.05, 0.0, 0.20])
np.testing.assert_allclose(
    df["orders_per_1000_sessions"],
    [100, 50, 0, 200]
)
np.testing.assert_allclose(
    df["revenue_per_session_kvnd"],
    [2.0, 1.5, 0.0, 5.0]
)
np.testing.assert_allclose(
    df["aov_kvnd"].iloc[[0, 1, 3]],
    [20.0, 30.0, 25.0]
)
np.testing.assert_allclose(
    df["conversion_minmax"],
    [0.50, 0.25, 0.0, 1.0]
)
np.testing.assert_allclose(
    df["conversion_index_base100"],
    [200, 100, 0, 400]
)
np.testing.assert_allclose(
    df["conversion_z"],
    [0.169, -0.507, -1.183, 1.521],
    atol=0.001
)

pooled_rate = orders.sum() / sessions.sum()
unweighted_rate = rates.mean()
assert np.isclose(pooled_rate, 0.125)
assert np.isclose(unweighted_rate, 0.0875)
assert not np.isclose(pooled_rate, unweighted_rate)

print(
    df[[
        "channel", "conversion_rate", "aov_kvnd",
        "log1p_revenue", "conversion_z",
        "conversion_minmax", "conversion_index_base100"
    ]].round(3)
)
~~~

### 9.1. Tại sao dùng `safe_ratio()` thay vì chỉ `np.where()`?

Một biểu thức dạng `np.where(denominator > 0, numerator / denominator, np.nan)` có thể vẫn **đánh giá phép chia trước khi chọn nhánh**, gây cảnh báo chia cho 0 hoặc giá trị vô hạn trung gian. `np.divide(..., where=..., out=...)` thực hiện phép chia có điều kiện, giữ NaN tại các phần tử mẫu số không dương.

Trong bài này, mẫu số của một tỷ lệ **được kỳ vọng không âm**. Mẫu số âm hoặc dữ liệu thiếu phải bị **gắn cờ kiểm tra chất lượng nguồn**, chứ không phải chỉ coi như không tính được. Hàm minh họa chỉ là lớp bảo vệ số học **sau khi đã xác thực dữ liệu đầu vào**.

### 9.2. Đổi thang tiền có thể đảo ngược

~~~python
df["revenue_vnd"] = df["revenue_kvnd"] * 1000
df["revenue_million_vnd"] = df["revenue_kvnd"] / 1000

assert df["revenue_vnd"].sum() == 2_500_000
assert np.isclose(
    df["revenue_million_vnd"].sum(), 2.5
)
np.testing.assert_allclose(
    df["revenue_million_vnd"] * 1000,
    df["revenue_kvnd"]
)
~~~

Khi chia hoặc nhân bằng một hệ số cố định, **tỷ lệ chuyển đổi không đổi** vì không dùng tiền; các chỉ số giá trị như AOV và doanh thu/phiên cần đổi đơn vị tương ứng. Nếu hai bảng dùng VND và nghìn VND nhưng không được chuẩn hóa trước JOIN, tổng và dự báo có thể sai gấp 1.000 lần.

## 10. Dữ liệu mới và rò rỉ thông tin khi fit phép chuẩn hóa

Một scaler **học tham số từ dữ liệu**: z-score dùng trung bình và độ lệch chuẩn; min–max dùng giá trị nhỏ nhất và lớn nhất; robust scaler dùng trung vị và phân vị. Khi xây mô hình dự báo, phân khúc bằng thuật toán hoặc phân loại, chỉ nên **fit tham số trên tập huấn luyện đã xác định**, sau đó áp cùng tham số cho validation/test và dữ liệu tương lai.

### 10.1. Vì sao không fit lại trên tập kiểm tra?

Nếu tính min–max trên **cả train và test**, một giá trị cực lớn chỉ xuất hiện trong test sẽ làm thay đổi thang của **toàn bộ train**, tức mô hình đã được hưởng thông tin về phân phối test. Đây là một dạng **data leakage**.

Mẫu minh họa:

~~~python
# Đây là tập minh họa độc lập để giải thích thao tác fit/transform;
# không cộng số liệu của nó vào bốn kênh ở mục 3.
train_rates = np.array([0.05, 0.10, 0.20])
new_rates = np.array([0.30])

train_min = train_rates.min()
train_max = train_rates.max()
assert train_max > train_min

# Áp THAM SỐ CỦA TRAIN cho cả dữ liệu mới.
new_scaled = (new_rates - train_min) / (
    train_max - train_min
)
np.testing.assert_allclose(new_scaled, [5.0 / 3.0])
# 1,667 > 1 không phải lỗi: tỷ lệ mới vượt cực đại train.

train_mu = train_rates.mean()
train_sigma = train_rates.std(ddof=0)
assert train_sigma > 0
new_z = (new_rates - train_mu) / train_sigma
print(new_z)  # Điểm so với phân phối train, không fit lại trên new.
~~~

Đối với **chuỗi thời gian**, chia train/test theo **mốc thời gian** phù hợp, tránh học thống kê chuẩn hóa từ các kỳ tương lai. Nếu mỗi kênh cần một scaler riêng, phải có đủ dữ liệu trong **từng kênh ở tập train**, xác định cách xử lý kênh mới và không để việc groupby dùng cả kỳ kiểm tra lọt vào tham số.

### 10.2. Giữ thông tin để tái lập và đảo phép biến đổi

Tối thiểu lưu:

| Phép biến đổi | Tham số / metadata phải giữ |
| --- | --- |
| Đổi đơn vị | Đơn vị gốc, đơn vị đích, hệ số, quy tắc làm tròn |
| Tỷ lệ | Định nghĩa tử/mẫu, cửa sổ thời gian, điều kiện đủ, xử lý mẫu số 0 |
| Log / log1p | Công thức, đơn vị của x, miền áp dụng, quy tắc xử lý giá trị âm/thiếu |
| Z-score | Mean, std, `ddof`, nhóm tham chiếu, tập/kỳ fit |
| Min–max | Min, max, khoảng đích, chính sách đối với điểm ngoài khoảng |
| Robust scaling | Median, Q1, Q3, phương pháp phân vị và nhóm tham chiếu |
| Chỉ số cơ sở 100 | Mốc gốc, giá trị gốc, phiên bản định nghĩa KPI |

Nếu tính trung bình theo dữ liệu sau biến đổi và muốn báo cáo trở lại thang tiền, phải kiểm tra **ý nghĩa thống kê của phép đảo** (đặc biệt với log) thay vì chỉ kiểm tra rằng công thức có hàm inverse.

## 11. Cách đánh giá tác động của phép biến đổi lên phân phối

Đừng chỉ nhìn một cột kết quả mới. Hãy so **trước–sau** theo đúng câu hỏi phân tích:

| Kiểm tra | Trước/sau mong đợi | Nếu không đúng |
| --- | --- | --- |
| **Khóa và số dòng** | Đổi thang theo phần tử không tự thêm/xóa quan sát. | Có thể có JOIN nhân dòng, lọc thiếu hoặc căn chỉ số sai. |
| **Đơn vị và miền giá trị** | Tỷ lệ phiên hợp lệ nằm trong [0,1] theo hợp đồng ví dụ; log1p tiền không âm hữu hạn. | Kiểm tra mẫu số, đơn vị và bản ghi lỗi. |
| **Thứ tự khi log** | Giá trị x lớn hơn có log1p lớn hơn. | Có thể đã biến đổi sai cột hoặc xử lý giá trị âm bất hợp lý. |
| **Khả năng đảo** | `expm1(log1p(x)) ≈ x` trên miền hợp lệ. | Đơn vị, công thức hoặc làm tròn có thể sai. |
| **Z-score** | Trên tập fit có biến thiên: mean xấp xỉ 0, std với `ddof=0` xấp xỉ 1. | Dùng sai nhóm, sai ddof hoặc dữ liệu thiếu. |
| **Min–max** | Trên tập fit có biến thiên: min=0, max=1. | Áp sai tham số hoặc dữ liệu đã đổi trước khi transform. |
| **Tỷ lệ gộp** | Tính bằng tổng tử số / tổng mẫu số, không bình quân nhóm tùy tiện. | KPI có thể lệch do trọng số. |
| **Thang mới ngoài tập fit** | Điểm có thể <0 hoặc >1 nếu vượt min/max lịch sử. | Đừng tự mặc định phải cắt ở biên. |

### 11.1. Trực quan hóa đúng mục đích

Với dữ liệu nhiều kênh/quan sát, có thể vẽ histogram hoặc boxplot của **giá trị thô** và **giá trị log1p** để xem độ lệch và khoảng biến thiên. Khi làm như vậy:

- Gắn tên trục: tiền ở **nghìn VND** khác điểm **log1p** không đơn vị gốc.
- Không so trực tiếp khoảng cách trên trục log với chênh lệch tiền tuyệt đối.
- Tránh đưa giá trị tiền âm vào phép log1p nếu chưa định nghĩa chính sách xử lý.
- Luôn giữ bảng chỉ số ở thang dễ hiểu cho người ra quyết định, bên cạnh điểm biến đổi dùng cho mô hình.

Một mức tăng 100 nghìn VND từ 100 lên 200 và từ 2.000 lên 2.100 có **chênh lệch tuyệt đối bằng nhau**, nhưng chênh lệch trên thang log không bằng nhau, vì log nhấn mạnh **thay đổi tương đối** hơn ở mức giá trị lớn.

## 12. Những sai lầm thường gặp và hướng khắc phục

1. **“Lấy log thì phân phối sẽ thành chuẩn.”** Không đúng: log có thể làm giảm độ lệch phải, nhưng không bảo đảm phân phối chuẩn hay quan hệ tuyến tính. Cần kiểm tra thực nghiệm và giả định mô hình.
2. **“Log1p dùng được cho mọi số âm.”** Không đúng với dữ liệu tiền có thể âm lớn; phải xác định miền và quy tắc nghiệp vụ.
3. **“Tỷ lệ gộp bằng trung bình tỷ lệ nhóm.”** Sai khi mẫu số khác nhau. Trong ví dụ, **12,5% ≠ 8,75%**.
4. **“Nhóm không có đơn thì AOV = 0.”** Sai: AOV \(0/0\) **không xác định**. 0 đơn là kết luận khác với giá trị trung bình bằng 0.
5. **“Min–max bằng 1 nghĩa KPI đạt 100%.”** Sai: direct có điểm min–max 1 với tỷ lệ gốc 20%.
6. **“Z-score cao chứng minh kênh tốt hơn.”** Sai: đây là vị trí tương đối với nhóm tham chiếu, không phải kết luận nhân quả hoặc kiểm định ý nghĩa thống kê.
7. **“Cứ fit scaler lên toàn bộ dữ liệu để ổn định.”** Sai trong đánh giá mô hình: dùng test/tương lai để tính tham số gây leakage.
8. **“Đảo log của dự báo trung bình là trung bình tiền.”** Không đúng nói chung vì phép biến đổi phi tuyến và bias khi đổi lại thang gốc.
9. **“Đổi đơn vị trước hay sau log1p đều tương đương.”** Không đúng; phải dùng đơn vị và công thức cố định.
10. **“Chỉ cần kết quả số hữu hạn là dữ liệu sạch.”** Sai: bản ghi trùng, mẫu số sai, tiền tệ nhầm, dữ liệu thiếu và hiệu ứng mùa vụ vẫn phải được kiểm tra riêng.

## 13. Bài tập vận dụng

Sử dụng **đúng dữ liệu bốn kênh ở mục 3**; không cần tải dữ liệu bên ngoài. Hãy tự giải trước khi xem phần đối chiếu.

1. Tính tỷ lệ chuyển đổi của **web, app, partner, direct**. Chuyển sang **đơn/1.000 phiên** và giải thích tại sao đó chỉ là phép đổi thang của cùng tỷ lệ.
2. Tính tỷ lệ chuyển đổi **gộp toàn bộ** và **trung bình tỷ lệ không trọng số của bốn kênh**. Vì sao hai con số khác nhau? Chỉ số nào phù hợp với câu hỏi “trong 800 phiên có bao nhiêu phần trăm chuyển đổi”?
3. Tính doanh thu/phiên và AOV từng kênh. AOV của partner có bằng 0 không? Vì sao?
4. Đổi tổng `revenue_kvnd = 2.500` sang **VND** và **triệu VND**. Nếu dữ liệu doanh thu âm do hoàn tiền, có được tự động dùng `np.log1p` cho mọi giá trị không?
5. Tính `log1p(revenue_kvnd)` cho **partner = 0** và **web = 200** (làm tròn 4 chữ số). Nếu đảo ngược bằng `expm1()`, có thu được số tiền ban đầu không?
6. Tính mean và độ lệch chuẩn **quần thể** của bốn tỷ lệ, rồi tính z-score cho direct. Nếu `ddof=1`, kết quả có giữ nguyên không?
7. Tính điểm min–max của từng kênh trên khoảng tỷ lệ [0%,20%]. Nếu kênh mới đạt **30%** và ta **giữ nguyên min/max đã fit**, điểm bằng bao nhiêu? Có nhất thiết là lỗi không?
8. Dùng mức tham chiếu **5%** để tạo chỉ số cơ sở 100 cho từng kênh. Giải thích ý nghĩa của chỉ số **200** đối với web.
9. Hai quan sát doanh thu `[0,200]` nghìn VND có mean gốc bao nhiêu? So với `expm1(mean(log1p(x)))`, vì sao khác?
10. Nếu đang dự báo tỷ lệ tháng 12 từ dữ liệu đến tháng 11, có nên dùng tỷ lệ của tháng 12 để fit trung bình và độ lệch chuẩn cho scaler không? Nêu rủi ro và cách làm đúng.

### Tự đối chiếu

1. Tỷ lệ tương ứng **10%, 5%, 0%, 20%**; số đơn trên 1.000 phiên **100, 50, 0, 200**. Cả hai cách chỉ cùng một chỉ số với đơn vị biểu diễn khác nhau.
2. Gộp \(100/800=\mathbf{12{,}5\%}\). Trung bình kênh \((10+5+0+20)/4=\mathbf{8{,}75\%}\). Mẫu số từng kênh khác nhau; với câu hỏi về **toàn bộ 800 phiên**, dùng **12,5%**.
3. Doanh thu/phiên lần lượt **2,0; 1,5; 0; 5,0 nghìn VND/phiên**. AOV web **20**, app **30**, direct **25 nghìn VND/đơn**; partner **không xác định** do \(0/0\).
4. **2.500 nghìn VND = 2.500.000 VND = 2,5 triệu VND**. Không tự log1p tiền âm; phải đánh giá bản chất hoàn tiền và miền công thức.
5. Partner \(\ln(1+0)=\mathbf{0}\); web \(\ln(201)\approx\mathbf{5{,}3033}\). `expm1(log1p(x))` trả lại x trong giới hạn sai số số học.
6. Mean **8,75%**; std quần thể khoảng **7,3951 điểm phần trăm**; z direct \((20-8{,}75)/7{,}3951\approx\mathbf{1{,}521}\). Với `ddof=1` độ lệch chuẩn mẫu lớn hơn, nên z nhỏ hơn về độ lớn.
7. Min–max **web 0,5; app 0,25; partner 0; direct 1**. Kênh mới 30% có \((30-0)/(20-0)=\mathbf{1{,}5}\) trên thang đã fit; không nhất thiết là lỗi.
8. Chỉ số **web 200, app 100, partner 0, direct 400**. Web có tỷ lệ **gấp đôi mức tham chiếu 5%**, chứ không chuyển đổi 200% số phiên.
9. Mean gốc **100 nghìn VND**. Đảo mean-log cho \(\sqrt{201}-1\approx\mathbf{13{,}18}\) nghìn VND. Phép mũ/log phi tuyến nên hai phép tính không thay thế nhau.
10. **Không** dùng thông tin tháng 12 để fit scaler nếu tháng 12 là dữ liệu tương lai/test; phải fit bằng dữ liệu train đến tháng 11, lưu mean/std hoặc min/max và **chỉ transform** dữ liệu tháng 12 bằng tham số đã cố định.

## Ghi nhớ

**Biến đổi dữ liệu là thay đổi cách biểu diễn để phục vụ một câu hỏi, không phải tự động làm dữ liệu đúng hơn.** Tỷ lệ cần tử số, mẫu số và kỳ đo khớp; trung bình tỷ lệ nhóm không thay thế tỷ lệ gộp. `log1p` xử lý số 0 không âm nhưng không xóa được rủi ro giá trị âm hay sai đơn vị. Z-score, min–max và robust scaling chỉ có nghĩa khi **nhóm tham chiếu, tham số và tập fit** được xác định; dữ liệu mới phải dùng lại cùng tham số để tránh leakage. Trước khi kết luận từ KPI, phân khúc, kiểm định hay dự báo, hãy giữ lại số liệu gốc, kiểm tra phép biến đổi có thể đảo khi phù hợp, đối chiếu theo đúng đơn vị và diễn giải chỉ số trên một thang dễ hiểu cho người ra quyết định.
