# Khảo sát phân phối bằng histogram, density plot và quantile

## Mục tiêu học tập

Trong chương **Khám phá dữ liệu** của module **DATA_ANALYTICS**, nhiệm vụ đầu tiên không phải chọn ngay một phép kiểm định hay mô hình dự báo, mà là hiểu **dữ liệu thực sự phân bố như thế nào**. Hai tập booking có cùng trung bình vẫn có thể rất khác về mức độ phân tán, lệch phải, nhiều giá trị bằng 0 hoặc một số giao dịch rất lớn.

Sau bài học, bạn có thể:

1. Xác định **biến số, đơn vị quan sát, đơn vị tiền và tập dữ liệu đủ điều kiện** trước khi vẽ phân phối.
2. Đọc và xây dựng **histogram**; phân biệt tần số, tần suất, mật độ, độ rộng bin và tác động của việc đổi bin.
3. Giải thích **density plot / kernel density estimation (KDE)**, băng thông làm mượt, ưu điểm và giới hạn với dữ liệu nhỏ, lệch hoặc có ranh giới bằng 0.
4. Tính và diễn giải **quantile**: median (P50), Q1 (P25), Q3 (P75), P90, P95 và khoảng tứ phân vị (IQR).
5. Đối chiếu biểu đồ với số liệu bằng **Python (NumPy, pandas, Matplotlib, SciPy)** và **R**, xử lý thiếu dữ liệu, giá trị ngoại lệ, nhóm nhỏ và lựa chọn phép biến đổi.
6. Chuyển phát hiện EDA thành câu hỏi phân tích tiếp theo và khuyến nghị có **giới hạn diễn giải rõ ràng**.

> Bài này dùng **dữ liệu giảng dạy giả lập**. Mọi phát hiện chỉ mô tả tập mẫu được tạo trong bài, không phải số liệu của doanh nghiệp hoặc bằng chứng nhân quả.

## 1. Đặt câu hỏi kinh doanh trước khi vẽ

Giả sử nền tảng cho thuê muốn trả lời:

> “Giá trị booking đã hoàn tất thường ở mức nào? Có một vài booking rất lớn làm trung bình tăng lên không? Phân phối có khác giữa kênh Web và App không?”

Để phép phân tích có nghĩa, chốt trước:

| Thành phần | Quy ước dùng trong bài |
| --- | --- |
| Đơn vị quan sát | **Một booking** có booking_id duy nhất |
| Phạm vi | 20 booking hoàn tất giả lập trong một kỳ đã xác định |
| Đại lượng | **amount_thousand_vnd**: giá trị booking, đơn vị **nghìn VND** |
| Điều kiện đủ dữ liệu | Giá trị số hữu hạn, không âm, không thiếu trong bộ mẫu chính |
| Biến nhóm | **channel**: Web hoặc App |
| Câu hỏi EDA | Hình dạng phân phối, trung tâm, mức phân tán và đuôi phải |
| Giới hạn | Không suy ra doanh thu kế toán, lợi nhuận hay hiệu quả nhân quả từ giá trị booking |

Giá trị booking **0 nghìn VND** được giữ trong bộ mẫu để luyện nhận diện giá trị sát ranh giới. Trong thực tế, cần kiểm tra đó là một booking có khuyến mãi 100%, giao dịch không thu tiền hay lỗi nhập liệu trước khi quyết định giữ hoặc loại.

Nếu dữ liệu gốc ở cấp **dòng sản phẩm trong đơn**, mỗi booking có thể xuất hiện nhiều dòng. Cần tổng hợp đúng cấp booking trước khi khảo sát **giá trị trên một booking**; nếu không histogram sẽ mô tả **dòng hàng**, không phải booking.

## 2. Bộ dữ liệu giả lập có thể kiểm tra bằng tay

Có 20 booking với giá trị đã xếp theo thứ tự tăng dần. Các kênh được gán xen kẽ chỉ để minh họa so sánh nhóm.

| booking_id | channel | Giá trị (nghìn VND) | booking_id | channel | Giá trị (nghìn VND) |
| --- | --- | ---: | --- | --- | ---: |
| B01 | Web | 0 | B11 | Web | 200 |
| B02 | App | 50 | B12 | App | 220 |
| B03 | Web | 80 | B13 | Web | 240 |
| B04 | App | 100 | B14 | App | 260 |
| B05 | Web | 120 | B15 | Web | 300 |
| B06 | App | 120 | B16 | App | 340 |
| B07 | Web | 140 | B17 | Web | 380 |
| B08 | App | 150 | B18 | App | 420 |
| B09 | Web | 160 | B19 | Web | 500 |
| B10 | App | 180 | B20 | App | 2.000 |

Dãy số sau khi xếp tăng dần, đơn vị **nghìn VND**:

\[
0,\ 50,\ 80,\ 100,\ 120,\ 120,\ 140,\ 150,\ 160,\ 180,\\
200,\ 220,\ 240,\ 260,\ 300,\ 340,\ 380,\ 420,\ 500,\ 2000.
\]

Giá trị **2.000** ở B20 là một điểm cực lớn so với phần lớn mẫu; không được mặc định nó là lỗi chỉ vì khác thường.

### 2.1. Tạo dữ liệu trong Python

~~~python
import numpy as np
import pandas as pd

amounts = [
    0, 50, 80, 100, 120, 120, 140, 150, 160, 180,
    200, 220, 240, 260, 300, 340, 380, 420, 500, 2000
]

bookings = pd.DataFrame({
    "booking_id": [f"B{i:02d}" for i in range(1, 21)],
    "channel": ["Web", "App"] * 10,
    "amount_thousand_vnd": amounts,
})

assert bookings["booking_id"].is_unique
assert bookings["amount_thousand_vnd"].notna().all()
assert np.isfinite(bookings["amount_thousand_vnd"]).all()
assert (bookings["amount_thousand_vnd"] >= 0).all()
assert len(bookings) == 20

x = bookings["amount_thousand_vnd"].to_numpy(dtype=float)

print(len(x))          # 20
print(x.min())         # 0.0
print(x.max())         # 2000.0
print(x.sum())         # 5960.0 (nghìn VND)
print(x.mean())        # 298.0 (nghìn VND)
print(np.median(x))    # 190.0 (nghìn VND)
~~~

**Kiểm tra đơn vị:** tổng 5.960 **nghìn VND** tương đương **5.960.000 VND**. Khi lập báo cáo hoặc vẽ biểu đồ, không ghi nhãn đơn vị VND cho các giá trị 0–2.000 nếu chưa nhân 1.000.

### 2.2. Điều gì có thể thấy ngay trước khi vẽ?

- **Giá trị nhỏ nhất:** 0 nghìn VND; **lớn nhất:** 2.000 nghìn VND.
- **Median:** 190 nghìn VND; **mean:** 298 nghìn VND.
- **Một booking lớn** đẩy mean cao hơn median đáng kể.
- Phần lớn giá trị nằm dưới 500 nghìn VND nhưng có một điểm ở 2.000 nghìn VND.

Những nhận xét này là **mô tả mẫu**. Không đủ cơ sở để tuyên bố phân phối của **toàn bộ khách hàng** có cùng đặc điểm, cũng chưa đủ để kết luận nhóm App hiệu quả hơn Web.

## 3. Histogram: xem dữ liệu tập trung ở khoảng nào

**Histogram** chia trục giá trị thành các khoảng liên tiếp gọi là **bin** rồi đếm số quan sát rơi vào mỗi khoảng. Với một biến liên tục hoặc số đo có nhiều mức, hình dạng các cột giúp thấy nơi tập trung và những khoảng thưa dữ liệu.

Histogram khác **bar chart danh mục**: histogram dùng các khoảng số liên tiếp; các cột có ý nghĩa về **độ rộng trục số**, không chỉ là các tên nhóm không có thứ tự.

### 3.1. Chọn các bin bằng nhau

Với ví dụ, chọn độ rộng **250 nghìn VND**, các mốc:

\[
[0,250),\ [250,500),\ [500,750),\ldots,[2000,2250).
\]

Theo quy ước **đầu đóng, cuối mở** của ví dụ, một giá trị đúng **500** nằm trong bin **[500,750)** chứ không phải bin [250,500).

| Bin (nghìn VND) | Số booking |
| --- | ---: |
| [0, 250) | **13** |
| [250, 500) | **5** |
| [500, 750) | **1** |
| [750, 1.000) | 0 |
| [1.000, 1.250) | 0 |
| [1.250, 1.500) | 0 |
| [1.500, 1.750) | 0 |
| [1.750, 2.000) | 0 |
| [2.000, 2.250) | **1** |
| **Tổng** | **20** |

**Đọc kết quả:** 13/20 booking (65%) nhỏ hơn 250 nghìn VND; 19/20 (95%) nhỏ hơn 750 nghìn VND. Có một booking 2.000 nghìn VND nằm xa nhóm còn lại.

### 3.2. Vẽ histogram bằng Matplotlib

~~~python
import matplotlib.pyplot as plt

bins = np.arange(0, 2251, 250)
counts, edges = np.histogram(x, bins=bins)

print(counts.tolist())
# [13, 5, 1, 0, 0, 0, 0, 0, 1]

assert counts.sum() == 20

fig, ax = plt.subplots(figsize=(9, 4))
ax.hist(x, bins=bins, edgecolor="black")
ax.set(
    title="Giá trị booking giả lập — histogram tần số",
    xlabel="Giá trị booking (nghìn VND)",
    ylabel="Số booking"
)
plt.show()
~~~

Không được tự coi biểu đồ này là **đường phân phối xác suất lý thuyết**. Mỗi cột chỉ mô tả **số booking trong một khoảng giá trị**, phụ thuộc vào cách đặt bin.

### 3.3. Đổi độ rộng bin có thể làm thay đổi câu chuyện

Nếu bin quá rộng, những mức giá trị khác nhau bị gộp chung, có thể che các cụm nhỏ. Nếu bin quá hẹp, histogram có nhiều cột thưa hoặc rỗng và trông “lởm chởm” như có những đỉnh không bền vững.

~~~python
fig, axes = plt.subplots(1, 3, figsize=(13, 3.5), sharey=False)

for ax, width in zip(axes, [100, 250, 500]):
    edges = np.arange(0, 2000 + width + 1, width)
    ax.hist(x, bins=edges, edgecolor="black")
    ax.set(
        title=f"Độ rộng bin = {width} nghìn VND",
        xlabel="Nghìn VND",
        ylabel="Số booking"
    )

plt.tight_layout()
plt.show()
~~~

Trong code, mọi đồ thị đều dùng cùng **tập 20 booking**, nhưng hình dáng cột khác nhau. Vì vậy:

- Nêu **độ rộng bin** và đơn vị khi diễn giải.
- So sánh cùng một tập trên **vài lựa chọn bin hợp lý**.
- Không chọn bin chỉ để làm một kết luận trông hấp dẫn.
- Với hai nhóm cần so sánh, cố gắng dùng **cùng mốc bin**.

Các quy tắc gợi ý như **Sturges**, **Scott** hoặc **Freedman–Diaconis** có thể giúp chọn bin ban đầu, nhưng không thay thế kiểm tra theo mục tiêu phân tích. Với n=20 và một giá trị lớn, cần đặc biệt thận trọng: bin do phần đuôi kéo giãn có thể làm vùng 0–500 bị nén về vài cột.

### 3.4. Đếm số lượng khác với mật độ

Hai cách đặt trục tung thường gặp:

| Kiểu trục tung | Điều được biểu diễn | Kiểm tra hợp lý |
| --- | --- | --- |
| **Count / frequency** | Số booking rơi vào bin | Tổng count các bin = n |
| **Relative frequency** | Count/n của mỗi bin | Tổng các tần suất = 1 |
| **Density** | Count/(n × độ rộng bin) | **Tổng diện tích cột** bằng 1 |

Với bin rộng **250 nghìn VND** và 13 booking trong bin đầu:

\[
\text{Density}_{[0,250)}
=\frac{13}{20\times250}
=0{,}0026\ \text{trên một nghìn VND}.
\]

Lúc này **chiều cao cột là 0,0026**, chứ không phải 13 hoặc 65%. Diện tích cột đầu mới là:

\[
0{,}0026 \times 250 = 0{,}65 = 65\%.
\]

**Với các bin không cùng độ rộng, chiều cao count không nên được so sánh như mật độ**; một khoảng rộng đếm nhiều hơn phần nào chỉ vì nó rộng hơn. Nếu cần so sánh diện tích trên những bin rộng hẹp khác nhau, chọn thang **density=True**.

~~~python
# Dùng các bin KHÔNG đều: 100, 100, 100, 100, 100, 500, 1500...
unequal_bins = [0, 100, 200, 300, 400, 500, 1000, 2500]

fig, ax = plt.subplots(figsize=(9, 4))
ax.hist(x, bins=unequal_bins, density=True, edgecolor="black")
ax.set(
    title="Histogram mật độ với độ rộng bin khác nhau",
    xlabel="Giá trị booking (nghìn VND)",
    ylabel="Mật độ (trên một nghìn VND)"
)
plt.show()
~~~

Biểu đồ density **không có tổng chiều cao cột bằng 1**; điều cần kiểm tra là **tổng diện tích** các cột bằng 1 (nếu mọi quan sát nằm trong các khoảng).

## 4. Density plot: ước lượng phân phối liên tục từ dữ liệu

**Density plot** thường biểu diễn **ước lượng mật độ bằng kernel (KDE — kernel density estimation)**: từ từng quan sát, thuật toán tạo một “gò” trơn rồi cộng lại thành đường cong. KDE giúp nhìn xu hướng hình dạng phân phối mà không cần chọn các cạnh bin rõ như histogram.

Với kernel Gaussian, có thể viết:

\[
\hat f_h(t)=\frac{1}{nh}
\sum_{i=1}^{n} K\left(\frac{t-x_i}{h}\right),
\]

trong đó:

- \(x_i\): giá trị booking thứ \(i\).
- \(n\): số giá trị được dùng, không tính dữ liệu thiếu đã loại.
- \(K\): kernel, ví dụ Gaussian.
- \(h>0\): **băng thông** (*bandwidth*), điều khiển mức độ làm mượt.
- \(\hat f_h(t)\): mật độ **ước lượng**, đơn vị nghịch đảo với đơn vị của trục giá trị.

Nếu tích phân trên toàn trục số, đường KDE được chuẩn hóa có **diện tích 1**. **Chiều cao đường cong tại một điểm không phải xác suất booking có đúng giá trị đó.** Muốn ước lượng tỷ lệ trong một khoảng cần xét **diện tích dưới đường cong** trong khoảng đó.

### 4.1. Vẽ KDE bằng SciPy và so với histogram

~~~python
import numpy as np
import matplotlib.pyplot as plt
from scipy.stats import gaussian_kde

# x đã được tạo từ 20 booking ở mục 2.
grid = np.linspace(-200, 2250, 650)

kde_narrow = gaussian_kde(x, bw_method=0.25)
kde_wide = gaussian_kde(x, bw_method=0.90)

fig, ax = plt.subplots(figsize=(10, 4.5))

# Histogram mật độ: có cùng đơn vị trục tung với KDE.
ax.hist(
    x, bins=np.arange(0, 2251, 250),
    density=True, alpha=0.3, edgecolor="black",
    label="Histogram mật độ"
)

ax.plot(grid, kde_narrow(grid), label="KDE: bandwidth factor 0.25")
ax.plot(grid, kde_wide(grid), label="KDE: bandwidth factor 0.90")
ax.axvline(np.median(x), linestyle="--", label="Median = 190")

ax.set(
    title="So sánh histogram và đường KDE trên cùng đơn vị mật độ",
    xlabel="Giá trị booking (nghìn VND)",
    ylabel="Mật độ (trên một nghìn VND)"
)
ax.legend()
plt.show()
~~~

**Lưu ý API:** trong SciPy, khi **bw_method** là một số vô hướng, nó đặt **hệ số tỷ lệ của độ lệch chuẩn kernel** theo cách mà gaussian_kde triển khai; không nên diễn giải 0,25 là “băng thông đúng 0,25 nghìn VND”. Dùng các hệ số này để **so sánh độ mượt** trên cùng bộ dữ liệu, không để gán trực tiếp một đơn vị vật lý cho tham số.

### 4.2. Chọn băng thông: nhỏ và lớn khác nhau thế nào?

- **Băng thông nhỏ:** đường có thể xuất hiện nhiều đỉnh nhỏ, phản ánh dao động mẫu hoặc cả nhiễu.
- **Băng thông lớn:** đường mượt hơn nhưng có thể che cụm thật và kéo giãn ảnh hưởng của điểm cực lớn.
- **Điểm 2.000 nghìn VND** có thể khiến thuật toán chọn băng thông tự động quá rộng cho vùng tập trung 0–500.

Với dữ liệu nhỏ như n=20, **không coi số đỉnh KDE là số phân khúc khách hàng**. Một đỉnh có thể chỉ là tác động của băng thông, không phải một nhóm kinh doanh thực sự.

### 4.3. Giới hạn ở ranh giới bằng 0

Giá trị booking trong bài là **không âm**, nhưng kernel Gaussian có đuôi về cả hai hướng. Đường KDE đôi khi xuất hiện mật độ **bên trái 0**, mặc dù không có booking âm trong dữ liệu.

Đó là **hiệu ứng biên**, không có nghĩa nền tảng có giá trị booking âm. Cách xử lý tùy mục tiêu:

- Giữ histogram làm mô tả chính cho dữ liệu rời rạc hoặc có điểm 0.
- Dùng phương pháp KDE có điều chỉnh biên khi thật sự cần ước lượng mật độ trên miền không âm.
- Khảo sát riêng tỷ lệ bằng 0 và phân phối của **những giá trị dương**.
- Dùng biến đổi log cho phần dương với cách diễn giải thận trọng; nếu có 0, cân nhắc **log1p** và hiểu rõ đơn vị biến đổi.

Việc chỉ **cắt trục x từ 0** có thể giúp người xem tránh nhìn vùng âm, nhưng **không loại bỏ thiên lệch biên của ước lượng**. Đừng trình bày KDE trơn như một sự thật chắc chắn khi có nhiều giá trị trùng hoặc bằng 0.

## 5. Quantile: các mốc phân phối dễ diễn giải

**Phân vị \(q_p\)** cho biết một ngưỡng phân phối ở tỷ lệ tích lũy \(p\). Trong dữ liệu mẫu, **quantile** là một thống kê tính từ các giá trị sau khi xếp thứ tự; các phần mềm có thể dùng **phương pháp nội suy khác nhau**, nhất là với mẫu nhỏ.

Những mốc thường dùng:

| Tên | Phân vị | Câu hỏi tương ứng |
| --- | ---: | --- |
| Min | P0 | Giá trị nhỏ nhất quan sát được |
| Q1 | P25 | Mốc 25% của phân phối mẫu |
| Median / Q2 | P50 | Mốc trung vị |
| Q3 | P75 | Mốc 75% |
| P90 | P90 | Ngưỡng tham chiếu cho phần đuôi 10% cao hơn |
| P95 | P95 | Ngưỡng cao của phân phối mẫu |
| Max | P100 | Giá trị lớn nhất quan sát được |

### 5.1. Công thức vị trí và nội suy tuyến tính

Với 20 giá trị đã xếp tăng dần:

\[
x_{(1)} \le x_{(2)} \le \cdots \le x_{(20)}.
\]

Một quy ước phổ biến (mặc định trong pandas với interpolation linear, trong NumPy với method linear và trong R với type=7) dùng vị trí **đánh chỉ số từ 0**:

\[
h=(n-1)p.
\]

Nếu \(h=k+d\), với \(k\) là phần nguyên và \(0\le d<1\), nội suy giữa \(x_k\) và \(x_{k+1}\) theo **chỉ số bắt đầu từ 0**:

\[
q_p=(1-d)x_k+d\,x_{k+1}.
\]

Đây là **quy ước tính toán**; không phải mọi hệ thống SQL hoặc thư viện đều mặc định dùng đúng công thức này. Khi đối chiếu nhiều công cụ, phải chỉ định cùng cách tính.

Ví dụ P90 với n=20:

\[
h=19\times0{,}90=17{,}1.
\]

Hai giá trị ở vị trí 17 và 18 (đánh số từ 0) là **420** và **500** nghìn VND:

\[
P90=420+0{,}1(500-420)=428\ \text{nghìn VND}.
\]

**428 không nhất thiết là giá trị một booking thật**; nó là kết quả nội suy.

### 5.2. Kết quả các phân vị trên bộ 20 booking

~~~python
probabilities = [0, 0.25, 0.50, 0.75, 0.90, 0.95, 1.00]

quantiles = np.quantile(x, probabilities, method="linear")

for p, value in zip(probabilities, quantiles):
    print(f"P{p * 100:05.1f}: {value:.2f} nghìn VND")

np.testing.assert_allclose(
    quantiles, [0, 120, 190, 310, 428, 575, 2000]
)
~~~

| Phân vị | Giá trị (nghìn VND) | Cách đọc |
| --- | ---: | --- |
| P0 | **0** | Giá trị nhỏ nhất |
| P25 / Q1 | **120** | Mốc tứ phân vị dưới |
| P50 / Median | **190** | Trung vị |
| P75 / Q3 | **310** | Mốc tứ phân vị trên |
| P90 | **428** | Mốc phân vị 90 |
| P95 | **575** | Mốc phân vị 95 |
| P100 | **2.000** | Giá trị lớn nhất |

Các câu nói kiểu **“90% booking nằm dưới hoặc bằng 428 nghìn VND”** nên hiểu là **diễn giải phân vị mẫu theo phương pháp nội suy**, không phải khẳng định tỷ lệ chính xác ở mọi ngưỡng hay bảo đảm xác suất ngoài tổng thể. Với n=20, số phần tử đếm được theo từng ngưỡng là hữu hạn và có thể thay đổi bậc thang.

### 5.3. IQR và hàng rào phát hiện giá trị ngoại lệ

**Interquartile range (IQR)** là:

\[
\mathrm{IQR}=Q3-Q1=310-120=190\ \text{nghìn VND}.
\]

Một quy tắc kiểm tra phổ biến dùng hàng rào Tukey:

\[
\mathrm{Lower}=Q1-1{,}5\,\mathrm{IQR}=120-285=-165,
\]

\[
\mathrm{Upper}=Q3+1{,}5\,\mathrm{IQR}=310+285=595.
\]

Giá trị trên **595 nghìn VND** bị gắn cờ để **kiểm tra**, nên booking **B20 = 2.000 nghìn VND** là một điểm ngoại lệ theo quy tắc này. Không có booking nào dưới -165 nghìn VND.

~~~python
q1, median, q3 = np.quantile(
    x, [0.25, 0.50, 0.75], method="linear"
)
iqr = q3 - q1
lower = q1 - 1.5 * iqr
upper = q3 + 1.5 * iqr

flagged = bookings[
    (bookings["amount_thousand_vnd"] < lower)
    | (bookings["amount_thousand_vnd"] > upper)
]

print(q1, median, q3, iqr, lower, upper)
# 120.0 190.0 310.0 190.0 -165.0 595.0

print(flagged[["booking_id", "amount_thousand_vnd"]])
# B20, 2000
~~~

**Ngoại lệ thống kê không đồng nghĩa lỗi dữ liệu.** Booking B20 có thể là đơn hàng hợp lệ thuộc một sản phẩm cao cấp. Quy trình phù hợp là kiểm tra trạng thái giao dịch, đơn vị tiền, số lượng, định danh, chiết khấu và dữ liệu nguồn; không xóa B20 chỉ để biểu đồ đẹp.

IQR chỉ là **một cách gắn cờ**; với biến có nhiều số 0, phân phối rất lệch hoặc giá trị chịu giới hạn, cần xem phân phối và ngữ cảnh trước khi dựa vào hàng rào 1,5 IQR.

## 6. Mean, median và quantile trả lời câu hỏi khác nhau

Với bộ số liệu:

\[
\text{Tổng}=5.960\ \text{nghìn VND},\quad n=20.
\]

\[
\mathrm{Mean}=\frac{5.960}{20}=298\ \text{nghìn VND}.
\]

\[
\mathrm{Median}=\frac{180+200}{2}=190\ \text{nghìn VND}.
\]

| Chỉ số | Giá trị (nghìn VND) | Phù hợp để trả lời |
| --- | ---: | --- |
| Mean | **298** | Trung bình số học của mỗi booking trong tập |
| Median / P50 | **190** | Mức giữa của phân phối, ít nhạy với giá trị cực lớn hơn mean |
| P75 | **310** | Mốc tham chiếu của vùng giá trị cao hơn phần giữa |
| P90 | **428** | Mốc tham chiếu của đuôi cao |
| Max | **2.000** | Giá trị lớn nhất, nhạy với một booking cực lớn |

Nếu chỉ nhìn mean=298, người quản lý dễ nghĩ booking “điển hình” khoảng 300 nghìn VND, dù **median chỉ 190** và có một booking 2.000. Trong báo cáo EDA, nên **đặt mean bên cạnh median, IQR, cỡ mẫu và biểu đồ**.

Nếu loại booking B20 để **khảo sát độ nhạy** (không phải để thay báo cáo chính), mean của 19 booking còn lại là:

\[
\frac{5.960-2.000}{19}
=\frac{3.960}{19}
\approx208{,}42\ \text{nghìn VND}.
\]

Chênh lệch **298 so với 208,42** cho thấy một quan sát cực lớn ảnh hưởng mạnh đến mean. Kết luận kinh doanh **không phải** “phải xóa booking này”, mà là “cần xác minh và trình bày rõ đóng góp của đuôi phân phối”.

### Quantile khi chia nhóm

Dữ liệu gán 10 booking cho Web và 10 cho App, với các giá trị:

- **Web:** 0, 80, 120, 140, 160, 200, 240, 300, 380, 500.
- **App:** 50, 100, 120, 150, 180, 220, 260, 340, 420, 2.000.

~~~python
by_channel = (
    bookings.groupby("channel")
    .agg(
        n=("booking_id", "size"),
        mean_thousand_vnd=("amount_thousand_vnd", "mean"),
        median_thousand_vnd=("amount_thousand_vnd", "median"),
        p90_thousand_vnd=(
            "amount_thousand_vnd", lambda s: s.quantile(0.90)
        ),
    )
)

print(by_channel)
~~~

| Kênh | n | Mean (nghìn VND) | Median (nghìn VND) |
| --- | ---: | ---: | ---: |
| Web | 10 | **212** | **180** |
| App | 10 | **384** | **200** |

App có mean cao hơn đáng kể, nhưng median chỉ cao hơn 20 nghìn VND. B20 ở App giải thích phần lớn khoảng cách mean. Vì n=10 mỗi nhóm và cách gán kênh hoàn toàn giả lập, **không suy luận hiệu quả của App** từ khác biệt này.

**Nguyên tắc so sánh nhóm:** giữ cùng đơn vị, cùng điều kiện đủ dữ liệu, cùng cửa sổ thời gian và cùng bin/khoảng trục; báo **n của từng nhóm** để người xem biết mức độ ổn định. Khi xem tỷ trọng, chú ý mẫu số là toàn tập hay riêng nhóm.

## 7. Hai biểu đồ cho cùng một phân phối có thể đánh lừa ra sao?

### 7.1. Histogram count của các nhóm có kích thước khác nhau

Giả sử một nhóm có 1.000 booking, nhóm kia chỉ có 100. Histogram **count** của nhóm lớn thường cao hơn vì có nhiều quan sát, ngay cả khi **hình dạng tỷ lệ** giống nhau.

Nếu câu hỏi là **quy mô tuyệt đối**, count có ích. Nếu câu hỏi là **so sánh hình dạng**, có thể chuẩn hóa mật độ hoặc tần suất, nhưng phải hiển thị **n** kèm theo để không làm mất thông tin quy mô.

Ví dụ với bộ mẫu Web và App n=10 mỗi bên:

~~~python
fig, ax = plt.subplots(figsize=(9, 4))

edges = np.arange(0, 2251, 250)

for channel in ["Web", "App"]:
    values = bookings.loc[
        bookings["channel"] == channel, "amount_thousand_vnd"
    ]
    ax.hist(
        values, bins=edges, density=True,
        histtype="step", linewidth=2,
        label=f"{channel} (n={len(values)})"
    )

ax.set(
    title="So sánh phân phối theo kênh",
    xlabel="Giá trị booking (nghìn VND)",
    ylabel="Mật độ (trên một nghìn VND)"
)
ax.legend()
plt.show()
~~~

Bản thân hình vẽ chưa nói có **khác biệt có ý nghĩa thống kê** hay không. EDA chỉ gợi ý giả thuyết cần kiểm chứng bằng thiết kế và phép kiểm định thích hợp.

### 7.2. KDE với cỡ mẫu nhỏ

Khi mỗi nhóm chỉ có 10 booking, KDE có thể rất nhạy với băng thông và một giá trị cực lớn. Không nên kết luận “App có hai phân khúc khách rõ rệt” chỉ vì đường KDE có hai đỉnh.

Đối với dữ liệu nhỏ, các cách xem bổ sung là **strip plot** (các điểm), **ECDF** (hàm phân phối tích lũy thực nghiệm), bảng quantile và danh sách quan sát. Việc hiển thị điểm thực giúp phân biệt đỉnh do dữ liệu với đỉnh do làm mượt.

### 7.3. Trục log và dữ liệu bằng 0

Trục log có thể giúp đọc phần đuôi phải nhưng **log(0) không xác định**. Không loại im lặng booking 0 và nói rằng biểu đồ log vẫn đại diện đủ 20 booking.

Nếu muốn dùng phép biến đổi:

~~~python
transformed = np.log1p(x)  # ln(1 + x), vẫn xác định tại x=0

fig, ax = plt.subplots(figsize=(9, 4))
ax.hist(transformed, bins=10, edgecolor="black")
ax.set(
    title="Histogram của ln(1 + giá trị booking)",
    xlabel="ln(1 + amount_thousand_vnd)",
    ylabel="Số booking"
)
plt.show()
~~~

**log1p** là phép biến đổi **trên con số được biểu diễn bằng đơn vị nghìn VND**. Nếu trước đó chuyển sang VND, giá trị log1p sẽ khác; không diễn giải trục log là nghìn VND gốc. Khi cần đọc ngưỡng kinh doanh, nên dùng nhãn hoặc phép biến đổi ngược hợp lệ, đồng thời công bố số booking bằng 0.

Thực tế, phép biến đổi và cách chuẩn hóa khác nhau có thể thay đổi trực quan; không lựa chọn phép biến đổi chỉ để kết quả trông “gần chuẩn”.

## 8. Phân vị và biểu đồ khi có dữ liệu thiếu hoặc không hợp lệ

Trước khi vẽ histogram/KDE hoặc tính quantile trên dữ liệu thật, kiểm tra ít nhất:

- **Số dòng trước và sau lọc**: có bao nhiêu booking đủ điều kiện?
- **Số tiền thiếu**: NaN và mã trống có bị chuyển nhầm thành 0 không?
- **Kiểu dữ liệu**: chuỗi "200.000" trong CSV có đúng là 200 nghìn VND, hay 200 VND?
- **Giá trị âm**: có phải hoàn tiền/điều chỉnh theo nghiệp vụ hay lỗi?
- **Khóa trùng**: có booking bị nhân bản sau JOIN không?
- **Ranh giới thời gian**: cùng múi giờ và kỳ báo cáo chưa?
- **Đơn vị tiền**: có tiền tệ hoặc đơn vị nghìn/triệu khác nhau chưa chuẩn hóa không?

### 8.1. Ví dụ kiểm tra missing và domain

~~~python
# Dữ liệu này độc lập với bộ 20 booking, chỉ để minh họa lỗi.
raw = pd.Series([100, 200, None, 0, "không rõ"], dtype="object")

numeric = pd.to_numeric(raw, errors="coerce")

print(numeric.tolist())
# [100.0, 200.0, nan, 0.0, nan]

print(numeric.isna().sum())  # 2

valid = numeric.dropna()
print(valid.size)             # 3

# Không dùng fillna(0) khi số tiền chưa được xác nhận là bằng 0.
~~~

Dùng **errors="coerce"** chỉ khi có mục đích theo dõi các giá trị không chuyển được. Nếu tự chuyển mọi chuỗi lỗi sang NaN rồi bỏ khỏi phân tích mà không thống kê nguồn lỗi, kết quả có thể **lệch chọn mẫu**.

Histogram và quantile tính trên **valid** trong ví dụ nhỏ chỉ mô tả **3 giá trị hợp lệ**, không đại diện cho cả 5 dòng. Phải báo **số lượng bị loại 2/5**.

### 8.2. Điểm cực lớn ảnh hưởng đến quantile cao

Với n=20, P95 nội suy **575 nghìn VND**, trong khi max là **2.000**. Chỉ thay đổi một booking ở đuôi có thể làm P95 và độ mượt KDE thay đổi nhiều hơn median. Khi dùng P95 làm ngưỡng SLA, hạn mức cảnh báo hoặc quyết định vận hành:

- Báo **n**, kỳ dữ liệu và phương pháp tính quantile.
- Kiểm tra độ ổn định qua **nhiều kỳ**, bootstrap hoặc các phương pháp phù hợp nếu cần khoảng bất định.
- Kiểm tra những kênh, sản phẩm hoặc chiến dịch chiếm phần đuôi.
- Không coi một phân vị mẫu nhỏ là ngưỡng chắc chắn của tổng thể.

### 8.3. Dữ liệu rời rạc, nhiều số 0 và trọng số

Nếu giá trị booking chỉ nhận vài mức giá cố định, histogram có thể có các cột tập trung; KDE làm trơn có thể tạo cảm giác liên tục không có thật. Khi có nhiều booking bằng 0, hãy nêu **tỷ lệ 0 riêng**.

Nếu mỗi dòng biểu diễn một nhóm booking cùng giá trị kèm **count**, không được xem mỗi dòng có trọng số bằng 1 khi mục tiêu là phân phối **trên từng booking**. Có thể cần histogram có trọng số hoặc dữ liệu ở cấp booking; quy tắc tính quantile có trọng số phải xác định riêng vì API và phương pháp hỗ trợ khác nhau.

Nếu dùng dữ liệu chỉ gồm những booking hoàn tất, phân phối bạn thấy là **phân phối có điều kiện theo việc hoàn tất**, không phản ánh các booking bị hủy hoặc tất cả người dùng truy cập nền tảng.

## 9. Thực hành tương đương bằng R

Ví dụ sau dùng **base R**, có thể chạy riêng mà không cần dữ liệu hoặc mã từ Python. Dữ liệu cũng gồm 20 giá trị giả lập, đơn vị nghìn VND.

~~~r
amount_thousand_vnd <- c(
  0, 50, 80, 100, 120, 120, 140, 150, 160, 180,
  200, 220, 240, 260, 300, 340, 380, 420, 500, 2000
)
channel <- rep(c("Web", "App"), times = 10)

bookings <- data.frame(
  booking_id = sprintf("B%02d", 1:20),
  channel = channel,
  amount_thousand_vnd = amount_thousand_vnd
)

stopifnot(nrow(bookings) == 20L)
stopifnot(!anyNA(bookings$amount_thousand_vnd))
stopifnot(sum(bookings$amount_thousand_vnd) == 5960)

mean(bookings$amount_thousand_vnd)       # 298
median(bookings$amount_thousand_vnd)     # 190

quantile(
  bookings$amount_thousand_vnd,
  probs = c(0, .25, .5, .75, .9, .95, 1),
  type = 7
)
# 0, 120, 190, 310, 428, 575, 2000
~~~

Ở đây **type = 7** cùng quy tắc nội suy tuyến tính với ví dụ pandas/NumPy. Nếu dùng một type khác, phân vị ở mẫu nhỏ có thể thay đổi; cần tài liệu hóa lựa chọn khi kết quả đi vào báo cáo định kỳ.

### 9.1. Histogram trong base R

~~~r
h <- hist(
  bookings$amount_thousand_vnd,
  breaks = seq(0, 2250, by = 250),
  right = FALSE,
  include.lowest = TRUE,
  main = "Histogram giá trị booking giả lập",
  xlab = "Giá trị booking (nghìn VND)",
  ylab = "Số booking"
)

print(h$counts)
# 13 5 1 0 0 0 0 0 1

stopifnot(sum(h$counts) == 20)
~~~

Trong R, tham số **right = FALSE** yêu cầu khoảng bên trái đóng, bên phải mở theo quy tắc đang dùng, giúp đối chiếu bảng bin ở mục 3. **include.lowest = TRUE** hỗ trợ xử lý điểm biên thấp phù hợp.

### 9.2. Density plot trong base R

~~~r
hist(
  bookings$amount_thousand_vnd,
  breaks = seq(0, 2250, by = 250),
  right = FALSE,
  include.lowest = TRUE,
  freq = FALSE,
  main = "Histogram mật độ và KDE",
  xlab = "Giá trị booking (nghìn VND)",
  ylab = "Mật độ"
)

lines(
  density(bookings$amount_thousand_vnd),
  lwd = 2
)
~~~

Hàm **density()** dùng phương pháp làm mượt do tham số bandwidth quyết định; nó có thể ước lượng mật độ ở phía âm dù toàn bộ giá trị gốc không âm, tương tự cảnh báo hiệu ứng biên của KDE.

Nếu cài **ggplot2**, cũng có thể dùng **geom_histogram()** và **geom_density()**. Khi chồng hai đường/cột, phải dùng cùng thang **density** nếu muốn so sánh trực tiếp trục tung, ví dụ **aes(y = after_stat(density))** cho histogram. Không đặt một đường mật độ (diện tích bằng 1) lên cùng trục với cột số lượng rồi so trực tiếp độ cao.

### 9.3. Thống kê theo kênh trong base R

~~~r
aggregate(
  amount_thousand_vnd ~ channel,
  data = bookings,
  FUN = median
)
# App: 200; Web: 180

aggregate(
  amount_thousand_vnd ~ channel,
  data = bookings,
  FUN = mean
)
# App: 384; Web: 212
~~~

Các phép tính trên không đưa ra **p-value** hoặc khoảng tin cậy. Nếu cần kiểm định khác biệt giữa kênh, trước hết phải chốt **đơn vị lấy mẫu**, mức độ phụ thuộc giữa các booking (một khách có nhiều booking), phương pháp và cách xử lý ngoại lệ.

## 10. Kết nối EDA với quyết định phân tích tiếp theo

Mô tả dữ liệu bằng histogram, KDE và quantile giúp quyết định câu hỏi tiếp theo nhưng **không tự kiểm định giả thuyết**:

| Phát hiện EDA | Câu hỏi cần kiểm tra | Hành động tiếp theo có căn cứ |
| --- | --- | --- |
| Mean cao hơn median | Có giá trị cực lớn kéo trung bình lên không? | Xem các booking đuôi cao, kiểm tra dữ liệu nguồn; báo median và phân vị |
| Histogram có khoảng trống lớn | Có sản phẩm hoặc phân khúc khác biệt? | Chia theo nhóm có định nghĩa trước, xem quy mô mẫu |
| KDE có nhiều đỉnh | Cụm này có ổn định theo bandwidth/kỳ không? | So nhiều bandwidth, xem điểm gốc; chưa kết luận số phân khúc |
| P95 thay đổi mạnh theo kỳ | Có biến động thực hay do số booking ít? | Xem n, mẫu số, độ bất định và tính ổn định |
| Phân phối Web/App khác hình dạng | Do cơ cấu giá, sản phẩm hay khách hàng? | Chuẩn hóa và kiểm tra yếu tố gây nhiễu; thiết kế phân tích phù hợp |
| Có nhiều booking 0 | Do ưu đãi, lỗi hoặc quy tắc nghiệp vụ? | Đo tỷ lệ 0, xác minh nguồn, tách quá trình có/không có giao dịch |

**Ví dụ diễn giải tốt:**

> Trong 20 booking giả lập, median là 190 nghìn VND và mean là 298 nghìn VND. Histogram cho thấy 13/20 booking có giá trị dưới 250 nghìn VND, còn một booking 2.000 nghìn VND nằm xa phần lớn mẫu. Nên kiểm tra nguồn và cơ cấu của booking cực lớn, đồng thời báo mean, median và P90 thay vì chỉ dùng mean.

**Ví dụ kết luận không được hỗ trợ:**

> Vì App có mean lớn hơn Web nên chuyển toàn bộ ngân sách sang App.

Dữ liệu chỉ có 10 booking/kênh, không có thông tin người dùng đủ điều kiện, chi phí, tỷ lệ chuyển đổi, sản phẩm hay phân nhóm thử nghiệm. Khác biệt quan sát chưa chứng minh quan hệ nhân quả hoặc hiệu quả đầu tư.

### Bảng kiểm trước khi gửi báo cáo EDA

1. **Đại lượng và đơn vị:** tên cột, nghìn VND hay VND, mỗi dòng là gì?
2. **Phạm vi:** kỳ thời gian, trạng thái giao dịch, nguồn dữ liệu và ngày chốt?
3. **Chất lượng:** số dòng ban đầu, số thiếu, số bị loại, số 0, âm và ngoại lệ?
4. **Histogram:** độ rộng bin, điểm biên, count hay density, cùng bin khi so nhóm?
5. **KDE:** băng thông, cỡ mẫu, hiệu ứng biên và các đỉnh có ổn định không?
6. **Quantile:** phương pháp nội suy, n, Q1/P50/Q3/P90/P95 và ảnh hưởng phần đuôi?
7. **So sánh:** mỗi nhóm có bao nhiêu booking, có lệch chọn mẫu hoặc mẫu số khác không?
8. **Diễn giải:** điều gì là mô tả, điều gì chỉ là giả thuyết và điều gì cần kiểm định tiếp?
9. **Tái lập:** có mã nguồn, bộ lọc, phiên bản dữ liệu và quy tắc xử lý đã lưu?

## 11. Bài tập thực hành

Các bài dùng **duy nhất 20 booking giả lập** của mục 2, trừ khi câu hỏi ghi rõ một tập độc lập. Không dùng dữ liệu doanh nghiệp thật hoặc cộng số của ví dụ khác.

### Bài 1 — Đọc histogram

Với bin rộng 250 nghìn VND và quy ước khoảng đầu đóng, cuối mở, hãy đếm số booking thuộc mỗi bin từ 0 đến 2.250. Có bao nhiêu booking dưới 250 nghìn VND và tỷ lệ tương ứng là bao nhiêu?

### Bài 2 — Đếm khác mật độ

Bin [0,250) có 13 booking, toàn mẫu có 20. Hãy tính tần suất và chiều cao **density** của bin khi dùng đơn vị nghìn VND. Vì sao chiều cao density không bằng tần suất 65%?

### Bài 3 — Phân vị P90

Sắp 20 giá trị theo thứ tự tăng dần và tính P90 bằng phương pháp nội suy tuyến tính với \(h=(n-1)p\). Tại sao kết quả không nhất thiết trùng giá trị một booking?

### Bài 4 — IQR và ngoại lệ

Từ Q1=120 và Q3=310, tính IQR và hai hàng rào 1,5 IQR. Giá trị nào bị gắn cờ? Vì sao việc bị gắn cờ không đủ để xóa booking khỏi dữ liệu?

### Bài 5 — Trung bình và trung vị

So mean, median trên đủ 20 booking, sau đó tính mean của 19 booking khi chỉ tạm bỏ B20 để **kiểm tra độ nhạy**. Nêu ít nhất hai cách báo cáo bảo toàn thông tin đuôi cao.

### Bài 6 — Histogram và KDE

Một người vẽ KDE Gaussian và thấy đường có mật độ bên trái 0, dù mọi booking đều không âm. Giải thích vì sao hiện tượng này xuất hiện. Nếu giảm mạnh bandwidth làm đường xuất hiện thêm đỉnh, có được kết luận số nhóm khách tăng không?

### Bài 7 — So sánh kênh

Web và App đều có 10 booking. Mean và median của từng kênh là bao nhiêu? Liệu dữ liệu trên đủ để khuyên chuyển ngân sách quảng cáo từ Web sang App không? Nếu chưa, cần thu thập những dữ liệu nào?

### Gợi ý tự đối chiếu

1. **Bài 1:** Counts theo chín bin là **[13, 5, 1, 0, 0, 0, 0, 0, 1]**, tổng 20; dưới 250 có **13/20 = 65%**.
2. **Bài 2:** Tần suất **13/20=0,65**; mật độ **13/(20×250)=0,0026 trên một nghìn VND**. Diện tích cột **0,0026×250=0,65**.
3. **Bài 3:** \(h=19×0,9=17,1\); các giá trị ở chỉ số 17 và 18 là 420 và 500, nên **P90 = 428 nghìn VND**. Đây là giá trị nội suy.
4. **Bài 4:** IQR **190**; hàng rào dưới **-165**, trên **595 nghìn VND**; chỉ **B20=2.000** bị gắn cờ. Đó có thể là booking giá trị cao hợp lệ.
5. **Bài 5:** Mean **298**, median **190**, mean bỏ B20 **3.960/19≈208,42 nghìn VND**. Giữ báo cáo đầy đủ kèm median/IQR/P90 và khảo sát đuôi cao hoặc tách bảng kiểm tra độ nhạy, không tự xóa giao dịch.
6. **Bài 6:** Kernel Gaussian làm mượt qua ranh giới 0; bandwidth nhỏ có thể tạo đỉnh do dao động mẫu. **Không** kết luận số phân khúc từ số đỉnh KDE.
7. **Bài 7:** Web mean **212**, median **180**; App mean **384**, median **200**, đơn vị nghìn VND. Chưa đủ cơ sở quyết định ngân sách; cần quy mô người dùng đủ điều kiện, tỷ lệ chuyển đổi, sản phẩm, chi phí/biên lợi nhuận, thời gian và thiết kế so sánh phù hợp.

## Kết luận

Để khảo sát phân phối đúng trong DATA_ANALYTICS, hãy bắt đầu từ **đơn vị quan sát và dữ liệu hợp lệ**, dùng **histogram** để xem tần số theo khoảng, **density plot** để tham khảo hình dạng mượt với băng thông được kiểm soát, và **quantile** để diễn giải các ngưỡng P25/P50/P75/P90/P95. Kết hợp các công cụ này với kiểm tra missing, ngoại lệ, đơn vị đo, cỡ mẫu và các phép đối soát; đừng để cách chọn bin hoặc KDE thay thế dữ liệu gốc. EDA đáng tin cậy giúp hình thành giả thuyết, lựa chọn phương pháp kiểm định, phân khúc và dự báo phù hợp, từ đó đưa ra khuyến nghị kinh doanh có căn cứ.
