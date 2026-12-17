# Biến ngẫu nhiên, phân phối và kỳ vọng trong phân tích dữ liệu

## Mục tiêu học tập

Trong chương **Xác suất và lấy mẫu** của module **DATA_ANALYTICS**, hiểu xác suất không chỉ để giải bài toán tung đồng xu. Xác suất giúp người phân tích mô tả điều chưa chắc chắn: một người dùng có hoàn tất booking không, một khách tạo bao nhiêu booking, thời gian phục vụ dài bao lâu, hay một chương trình khuyến mãi có thể tạo ra bao nhiêu giá trị kỳ vọng.

Khi chuyển câu hỏi kinh doanh thành kế hoạch phân tích bằng Python hoặc R, cần phân biệt **điều đã quan sát trong mẫu** với **mô hình xác suất cho một quan sát tương lai**. Sự phân biệt này đặt nền tảng cho khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và khuyến nghị có căn cứ.

Sau bài học, bạn có thể:

1. Định nghĩa **phép thử ngẫu nhiên, không gian kết quả, biến ngẫu nhiên và biến cố** trong bối cảnh dữ liệu kinh doanh.
2. Phân biệt **biến rời rạc** và **biến liên tục**; đọc **PMF**, **PDF**, **CDF** cùng các xác suất liên quan.
3. Tính **kỳ vọng, phương sai, độ lệch chuẩn** và giải thích đơn vị của từng đại lượng.
4. Dùng **xác suất có điều kiện**, **định lý xác suất toàn phần** và **kỳ vọng toàn phần** để so sánh các nhóm khách hàng.
5. Biết điều kiện áp dụng các phân phối **Bernoulli, Binomial, Poisson, Uniform, Normal** và một số phân phối lệch phải.
6. Phân biệt **phân phối của biến trên từng người dùng** với **phân phối của ước lượng lấy mẫu**; nhận biết các sai lệch do chọn mẫu hoặc giả định độc lập sai.
7. Tự kiểm tra phép tính bằng Python/NumPy/pandas và R, rồi diễn giải kết quả thành một quyết định có giới hạn rõ ràng.

> **Quy ước:** Dữ liệu, phí và các kịch bản trong bài đều là **giả lập**, không đại diện cho một doanh nghiệp cụ thể. “Giá trị kỳ vọng” là một phép tổng hợp theo mô hình xác suất, không phải kết quả chắc chắn sẽ xảy ra với từng người.

## 1. Từ câu hỏi kinh doanh đến một phép thử ngẫu nhiên

Giả sử một nền tảng cho thuê muốn dự báo:

**“Một người dùng đủ điều kiện thường tạo bao nhiêu booking hoàn tất trong 7 ngày, và mức phí kỳ vọng trên mỗi người là bao nhiêu?”**

Trước hết cần định nghĩa *một lần quan sát*:

- **Đơn vị quan sát:** một **user_id duy nhất** đã có lần truy cập đủ điều kiện đầu tiên trong kỳ.
- **Thời điểm gốc t0:** thời điểm truy cập đủ điều kiện đầu tiên.
- **Cửa sổ kết quả:** từ t0 đến **trước t0 + 7 ngày**, dùng cùng định nghĩa múi giờ và trạng thái booking.
- **X:** số **booking hoàn tất** của người đó trong cửa sổ, nên X nhận các giá trị nguyên không âm 0, 1, 2, ...
- **C:** cờ chuyển đổi, C = 1 nếu X ≥ 1; ngược lại C = 0.
- **G:** nhóm khách hàng tại t0, ở đây là **new** hoặc **returning**, xác định bằng thông tin có trước t0.
- **F:** tổng phí giả lập tính từ booking hoàn tất, với giả định **40.000 VND phí trên mỗi booking**, nên F = 40.000 × X.

**Phép thử ngẫu nhiên** trong ví dụ là: chọn một người dùng đủ điều kiện theo cơ chế lấy mẫu đã xác định rồi quan sát kết quả 7 ngày của người đó. **Biến ngẫu nhiên** là quy tắc gắn một con số vào mỗi kết quả có thể xảy ra.

Không gian kết quả chi tiết có thể gồm chuỗi hành động, thời điểm và booking của người đó; không cần liệt kê hết để định nghĩa X. Biến X rút các kết quả phức tạp về **số booking** cần phân tích.

### 1.1. Cùng một dữ liệu có thể tạo nhiều biến ngẫu nhiên

| Biến | Định nghĩa | Kiểu | Đơn vị |
| --- | --- | --- | --- |
| **X** | Số booking hoàn tất/người trong 7 ngày | Rời rạc | booking/người |
| **C = 1[X ≥ 1]** | Có hoàn tất ít nhất một booking hay không | Bernoulli, rời rạc | Không thứ nguyên, nhận 0 hoặc 1 |
| **F = 40.000X** | Phí trên một người đủ điều kiện | Rời rạc theo giả định phí cố định | VND/người |
| **T** | Thời gian hoàn tất một tác vụ | Liên tục trong mô hình lý tưởng | phút |
| **A** | Giá trị của một booking | Có thể mô hình liên tục hoặc rời rạc theo đơn vị tiền | VND/booking |

Một người **không có booking** vẫn phải nằm trong mẫu số khi hỏi **số booking kỳ vọng trên người dùng đủ điều kiện** hoặc tỷ lệ người dùng chuyển đổi. Nếu chỉ đọc bảng booking thành công, ta sẽ đánh mất những người có X = 0 và ước lượng bị lệch.

## 2. Bộ dữ liệu giả lập 100 người dùng có thể kiểm tra bằng tay

Giả sử có đúng **100 người dùng đủ điều kiện**, được theo dõi đủ 7 ngày; một người chỉ xuất hiện một lần trong bảng người dùng. Số booking hoàn tất chỉ nhận 0, 1 hoặc 2 trong bộ dữ liệu nhỏ này.

| Nhóm G | X = 0 booking | X = 1 booking | X = 2 booking | Tổng người |
| --- | ---: | ---: | ---: | ---: |
| **new** | 55 | 20 | 5 | **80** |
| **returning** | 5 | 10 | 5 | **20** |
| **Tổng** | **60** | **30** | **10** | **100** |

Các con số suy ra trực tiếp:

- **60 người** không hoàn tất booking; **40 người** hoàn tất ít nhất một booking.
- **30 người** hoàn tất đúng một booking; **10 người** hoàn tất đúng hai.
- Tổng booking hoàn tất: **30 × 1 + 10 × 2 = 50 booking**.
- Nếu phí cố định 40.000 VND/booking thì tổng phí của tập quan sát là **50 × 40.000 = 2.000.000 VND**.
- Tập này gồm **80 người new và 20 người returning**.

Đây là **phân phối tần suất thực nghiệm** của 100 người trong dữ liệu giảng dạy. Muốn dùng các tỷ lệ đó làm xác suất của **người dùng tương lai**, cần một giả định hoặc thiết kế lấy mẫu phù hợp. Không mặc định 100 người này đại diện ngẫu nhiên cho tất cả người dùng ngoài đời.

## 3. Biến ngẫu nhiên rời rạc: PMF và xác suất biến cố

Với biến đếm X, ta có thể viết **probability mass function (PMF)**:

\[
p_X(x)=P(X=x).
\]

Nếu tạm sử dụng **tần suất thực nghiệm** của 100 người làm mô hình xác suất cho một người được chọn ngẫu nhiên *từ chính tập này*, ta có:

| Giá trị x | Số người | Xác suất thực nghiệm \(p_X(x)\) |
| ---: | ---: | ---: |
| 0 | 60 | **0,60** |
| 1 | 30 | **0,30** |
| 2 | 10 | **0,10** |
| **Tổng** | **100** | **1,00** |

Một PMF hợp lệ phải thỏa:

\[
p_X(x)\ge0\quad\text{và}\quad\sum_xp_X(x)=1.
\]

Các biến cố kinh doanh có thể tính ngay từ PMF:

\[
P(X=0)=0{,}60,
\]

\[
P(X\ge1)=P(X=1)+P(X=2)
=0{,}30+0{,}10=0{,}40,
\]

\[
P(X=2)=0{,}10,
\qquad
P(X<2)=0{,}90.
\]

**40%** ở đây là tỷ lệ **người dùng có ít nhất một booking**, không phải số booking kỳ vọng/người. Một người có hai booking vẫn đóng góp **một người chuyển đổi** cho C.

### 3.1. Hàm phân phối tích lũy CDF

**Cumulative distribution function (CDF)** được định nghĩa cho cả biến rời rạc và liên tục:

\[
F_X(t)=P(X\le t).
\]

Ở biến X của bài:

\[
F_X(t)=
\begin{cases}
0, & t<0,\\
0{,}60, & 0\le t<1,\\
0{,}90, & 1\le t<2,\\
1, & t\ge2.
\end{cases}
\]

Ví dụ:

- **F(0) = 0,60:** 60% người dùng có tối đa 0 booking.
- **F(1) = 0,90:** 90% có tối đa 1 booking.
- **1 − F(0) = 0,40:** 40% có ít nhất 1 booking.

CDF là hàm **không giảm**, có giá trị từ 0 đến 1. Với biến rời rạc, đường CDF có những **bước nhảy** ở các giá trị nhận xác suất dương.

### 3.2. Vẽ PMF và CDF bằng Python

~~~python
import numpy as np
import matplotlib.pyplot as plt

values = np.array([0, 1, 2])
probabilities = np.array([0.60, 0.30, 0.10])

assert np.isclose(probabilities.sum(), 1.0)

fig, ax = plt.subplots(figsize=(7, 4))
ax.bar(values, probabilities, width=0.6, edgecolor="black")
ax.set(
    title="PMF thực nghiệm: số booking hoàn tất / người",
    xlabel="Số booking X",
    ylabel="Xác suất thực nghiệm",
    xticks=values
)
plt.show()

cdf = np.cumsum(probabilities)

fig, ax = plt.subplots(figsize=(7, 4))
ax.step(values, cdf, where="post")
ax.scatter(values, cdf)
ax.set(
    title="CDF thực nghiệm của X",
    xlabel="Số booking X",
    ylabel="P(X ≤ x)",
    xticks=values,
    ylim=(0, 1.05)
)
plt.show()
~~~

**Bar chart** theo từng giá trị phù hợp để thể hiện PMF của một biến rời rạc chỉ có ba giá trị. Nếu dùng histogram, cần chọn cạnh bin phù hợp để các cột không gây hiểu nhầm rằng X có thể nhận giá trị 0,5 hoặc 1,5 booking.

## 4. Kỳ vọng: trung bình có trọng số theo xác suất

**Expected value (kỳ vọng)** của biến rời rạc được tính bằng:

\[
E[X]=\sum_x x\,p_X(x),
\]

với điều kiện tổng hội tụ và kỳ vọng tồn tại.

Thay bảng xác suất ví dụ:

\[
E[X]=0\times0{,}60
+1\times0{,}30
+2\times0{,}10
=\boxed{0{,}50\ \text{booking/người}}.
\]

**Ý nghĩa:** nếu mô hình xác suất mô tả đúng quần thể và ta quan sát nhiều người theo điều kiện tương tự, số booking bình quân kỳ vọng là **0,5 booking trên một người đủ điều kiện**.

**Không có ai phải hoàn tất đúng 0,5 booking.** Kỳ vọng không nhất thiết là một giá trị có thể xuất hiện ở một cá thể; nó là tâm theo trọng số xác suất.

Trong 100 người đã quan sát, trung bình mẫu cũng là:

\[
\bar x=\frac{50\ \text{booking}}{100\ \text{người}}
=0{,}5\ \text{booking/người}.
\]

Hai con số bằng nhau vì chúng ta **dùng chính tỷ lệ mẫu để dựng PMF thực nghiệm**. Điều đó không chứng minh kỳ vọng của toàn bộ người dùng thực tế là 0,5.

### 4.1. Kỳ vọng của biến đổi tuyến tính

Nếu F = 40.000 × X (VND phí trên người dùng), tính chất tuyến tính của kỳ vọng cho:

\[
E[F]=E[40.000X]=40.000\,E[X]
=40.000\times0{,}5
=\boxed{20.000\ \text{VND/người đủ điều kiện}}.
\]

Tương ứng, trong 100 người mẫu, **2.000.000 VND / 100 = 20.000 VND/người**.

Kỳ vọng là **phí trung bình trên mọi người đủ điều kiện**, bao gồm những người có X = 0. Không nhầm với:

- **Phí trên một booking:** 40.000 VND/booking, theo giả định.
- **Phí trên người đã chuyển đổi:** 2.000.000 / 40 = **50.000 VND/người chuyển đổi**.
- **Phí trên người đủ điều kiện:** 2.000.000 / 100 = **20.000 VND/người đủ điều kiện**.

Ba mẫu số trả lời ba câu hỏi kinh doanh khác nhau.

### 4.2. Tuyến tính không cần độc lập

Với các biến ngẫu nhiên U, V có kỳ vọng hữu hạn:

\[
E[aU+bV]=aE[U]+bE[V].
\]

Tính chất này **không yêu cầu U và V độc lập**. Ngược lại, nói chung **không đúng** rằng:

\[
E[UV]=E[U]E[V]
\]

nếu hai biến có phụ thuộc; và không được mặc định rằng **E[U/V] = E[U]/E[V]**.

Trong dashboard, đặc biệt lưu ý:

- **Trung bình tỷ lệ theo người** khác **tổng tử số / tổng mẫu số**.
- **Giá trị trung bình booking** không tự bằng **giá trị kỳ vọng trên người đủ điều kiện**.
- Phép tính kỳ vọng cần gắn với **đơn vị quan sát và mẫu số đã xác định**.

## 5. Phương sai và độ lệch chuẩn: kỳ vọng không đủ để mô tả rủi ro

Hai nhóm có cùng số booking kỳ vọng vẫn có thể khác đáng kể về độ biến động. Một nhóm gồm tất cả người có đúng một booking rất khác nhóm mà phần lớn người không có booking nhưng vài người có nhiều booking.

**Phương sai** là kỳ vọng bình phương độ lệch khỏi kỳ vọng:

\[
\operatorname{Var}(X)
=E[(X-E[X])^2]
=E[X^2]-(E[X])^2.
\]

Trong ví dụ:

\[
E[X^2]
=0^2(0{,}60)+1^2(0{,}30)+2^2(0{,}10)
=0{,}70.
\]

\[
\operatorname{Var}(X)
=0{,}70-(0{,}50)^2
=\boxed{0{,}45\ (\text{booking/người})^2}.
\]

**Độ lệch chuẩn**:

\[
\sigma_X=\sqrt{0{,}45}
\approx\boxed{0{,}671\ \text{booking/người}}.
\]

| Đại lượng | Kết quả | Đơn vị |
| --- | ---: | --- |
| E[X] | **0,50** | booking/người |
| E[X²] | **0,70** | (booking/người)² |
| Var(X) | **0,45** | (booking/người)² |
| SD(X) | **0,671** | booking/người |

**Phương sai có đơn vị bình phương**; độ lệch chuẩn có cùng đơn vị với biến gốc. Vì thế khi trình bày cho người quản lý, độ lệch chuẩn thường trực quan hơn phương sai.

Nếu F = 40.000X, ta có:

\[
\operatorname{Var}(F)=40.000^2\operatorname{Var}(X),
\]

\[
SD(F)=40.000\,SD(X)\approx26.833\ \text{VND/người}.
\]

Phép nhân với 40.000 là **phí VND/booking** theo hợp đồng bài học; phải cân đối đơn vị để kết quả F là VND/người. Không ghi đơn vị phương sai F đơn thuần là VND.

### 5.1. Variance trong một tập hữu hạn khác ước lượng phương sai mẫu

Trong bộ **100 người đầy đủ đang được mô tả như một tập hữu hạn**, phương sai phân phối thực nghiệm dùng mẫu số **100** cho kết quả **0,45**.

Nếu coi 100 người là **mẫu ngẫu nhiên từ quần thể lớn** và muốn ước lượng phương sai quần thể không chệch theo giả định lấy mẫu độc lập, phương sai mẫu thông dụng dùng mẫu số **n − 1**:

\[
s^2=\frac{n}{n-1}\times0{,}45
=\frac{100}{99}\times0{,}45
\approx0{,}4545.
\]

Hai con số **không mâu thuẫn**: chúng mô tả **hai mục tiêu và hai quy ước khác nhau**. Trong Python, NumPy **np.var(..., ddof=0)** dùng mẫu số n; **ddof=1** dùng n−1. Trong R, **var()** dùng n−1.

## 6. Biến Bernoulli: xác suất chuyển đổi không phải số booking

Đặt:

\[
C=\mathbf{1}(X\ge1)
=
\begin{cases}
1, & \text{có ít nhất một booking},\\
0, & \text{không có booking}.
\end{cases}
\]

C là **biến Bernoulli** với xác suất thành công:

\[
p=P(C=1)=P(X\ge1)=0{,}40.
\]

Các tính chất:

\[
E[C]=p=0{,}40,
\qquad
\operatorname{Var}(C)=p(1-p)=0{,}24.
\]

Giải thích:

- **E[C] = 0,40** là **tỷ lệ chuyển đổi kỳ vọng** theo mô hình, cũng là tỷ lệ quan sát 40/100.
- **E[X] = 0,50** là **số booking kỳ vọng trên người**.
- Hai số khác nhau vì có người tạo **hai booking**.
- **C và X không độc lập**: C được tính trực tiếp từ X. Không áp dụng công thức đòi hỏi độc lập giữa chúng.

Nếu doanh nghiệp thưởng cho mỗi **người chuyển đổi** chứ không phải mỗi **booking**, phải dùng C làm cơ sở tính chi phí thưởng.

### 6.1. Kỳ vọng có điều kiện theo người đã chuyển đổi

Trong 40 người có C=1:

- 30 người có X=1.
- 10 người có X=2.

Vì vậy:

\[
E[X\mid C=1]
=\frac{1\times30+2\times10}{40}
=\boxed{1{,}25\ \text{booking/người chuyển đổi}}.
\]

Có quan hệ:

\[
E[X]=P(C=1)\,E[X\mid C=1]
=0{,}40\times1{,}25
=0{,}50,
\]

vì X = 0 khi C = 0.

Đây là ví dụ hữu ích để tách **tỷ lệ người chuyển đổi** khỏi **cường độ booking của người đã chuyển đổi**. Một chiến dịch có thể làm tăng một đại lượng nhưng giảm đại lượng còn lại.

## 7. Xác suất có điều kiện, Bayes và kỳ vọng toàn phần

Một phát hiện EDA thường cho thấy hai nhóm khách có tỷ lệ khác nhau. Trước khi diễn giải mức trung bình toàn tập, cần xem **xác suất nhóm và hành vi trong nhóm**.

### 7.1. Xác suất có điều kiện

Với hai biến cố A và B, nếu P(B) > 0:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

Đặt G là nhóm người dùng, ta có:

\[
P(G=new)=80/100=0{,}80,\qquad
P(G=returning)=20/100=0{,}20.
\]

Từ bảng 100 người:

| Nhóm | Người | Người chuyển đổi | \(P(C=1\mid G)\) | Số booking | \(E[X\mid G]\) |
| --- | ---: | ---: | ---: | ---: | ---: |
| new | 80 | 25 | **31,25%** | 30 | **0,375** |
| returning | 20 | 15 | **75,00%** | 20 | **1,000** |
| Tổng | 100 | 40 | **40,00%** | 50 | **0,500** |

Tỷ lệ chuyển đổi của người quay lại cao hơn trong **tập giả lập**, nhưng chưa chứng minh rằng việc “trở thành người quay lại” *gây ra* tỷ lệ cao hơn. Định nghĩa nhóm phản ánh lịch sử hành vi và có thể liên quan nhiều biến khác.

### 7.2. Định lý xác suất toàn phần

Vì new và returning chia toàn bộ 100 người thành hai nhóm không chồng lấn:

\[
P(C=1)=
P(C=1\mid new)P(new)
+
P(C=1\mid returning)P(returning).
\]

\[
=0{,}3125\times0{,}80
+0{,}75\times0{,}20
=0{,}25+0{,}15
=\boxed{0{,}40}.
\]

**Không** lấy trung bình không trọng số \((31,25\%+75\%)/2=53,125\%\) rồi gọi là tỷ lệ chuyển đổi toàn bộ: hai nhóm có **quy mô 80 và 20**, không phải 50/50.

### 7.3. Quy tắc kỳ vọng toàn phần

**Law of total expectation**:

\[
E[X]=
E[X\mid new]P(new)
+
E[X\mid returning]P(returning).
\]

\[
=0{,}375\times0{,}80
+1{,}000\times0{,}20
=0{,}30+0{,}20
=\boxed{0{,}50}.
\]

Quy tắc này là cơ sở của nhiều KPI theo phân khúc: để tính trung bình toàn tập, phải dùng **trọng số thực tế hoặc trọng số của quần thể mục tiêu**, không tự cho mỗi nhóm trọng số bằng nhau.

Nếu dự báo tuần tới có **60% new và 40% returning**, còn kỳ vọng trong từng nhóm giữ nguyên (một giả định mạnh cần kiểm tra), số booking kỳ vọng/người sẽ là:

\[
0{,}60\times0{,}375
+0{,}40\times1
=\boxed{0{,}625}.
\]

Như vậy **trung bình gộp có thể thay đổi chỉ do cơ cấu nhóm thay đổi**, ngay cả khi hành vi trong mỗi nhóm không đổi.

### 7.4. Bayes: đổi chiều điều kiện

Một câu hỏi khác là: **“Trong số người đã chuyển đổi, bao nhiêu phần trăm thuộc nhóm returning?”**

Áp dụng Bayes:

\[
P(returning\mid C=1)
=
\frac{P(C=1\mid returning)P(returning)}
{P(C=1)}
=
\frac{0{,}75\times0{,}20}{0{,}40}
=\boxed{0{,}375=37{,}5\%}.
\]

Có thể kiểm tra bằng đếm trực tiếp: **15/40 = 37,5%**.

**75%** là xác suất chuyển đổi **khi biết người đó returning**, còn **37,5%** là xác suất người đó returning **khi biết đã chuyển đổi**. Không hoán đổi \(P(A\mid B)\) và \(P(B\mid A)\).

### 7.5. Phương sai toàn phần — mở rộng

Độ biến động của X đến từ **khác biệt trong nhóm** và **khác biệt giữa trung bình nhóm**:

\[
\operatorname{Var}(X)
=E[\operatorname{Var}(X\mid G)]
+\operatorname{Var}(E[X\mid G]).
\]

Trong ví dụ:

- Nhóm new: \(E[X]=0,375\), \(E[X^2]=0,5\), phương sai **0,359375**.
- Nhóm returning: \(E[X]=1\), \(E[X^2]=1,5\), phương sai **0,5**.
- Thành phần trong nhóm: \(0,8\times0,359375+0,2\times0,5=0,3875\).
- Thành phần giữa nhóm: \(0,8(0,375-0,5)^2+0,2(1-0,5)^2=0,0625\).
- Tổng: \(0,3875+0,0625=\boxed{0,45}\), khớp mục 5.

Đây là một cách thấy rằng **khác biệt phân khúc** có thể đóng góp vào biến động tổng thể, nhưng phần lớn biến động ở ví dụ vẫn nằm **bên trong từng nhóm**.

## 8. Biến liên tục: PDF, CDF và kỳ vọng bằng tích phân

Không phải đại lượng nào cũng là số đếm. **Thời gian xử lý booking**, khoảng cách giao nhận hoặc nhiệt độ cảm biến thường được mô hình bằng biến liên tục khi độ phân giải đo đủ mịn.

Một biến liên tục lý tưởng T có **hàm mật độ xác suất (PDF)** \(f_T(t)\), với:

\[
f_T(t)\ge0,\qquad
\int_{-\infty}^{+\infty}f_T(t)\,dt=1.
\]

Xác suất T nằm trong một khoảng bằng **diện tích dưới đường PDF**, không phải chiều cao tại một điểm:

\[
P(a\le T\le b)=\int_a^b f_T(t)\,dt.
\]

Với biến liên tục:

\[
P(T=t)=0
\]

cho một điểm chính xác \(t\) bất kỳ. Điều này không có nghĩa “thời gian đúng 20 phút là không thể xảy ra trong dữ liệu đo bằng phút”: dữ liệu làm tròn phút là một biến **rời rạc do đo lường**, khác với mô hình liên tục lý tưởng.

### 8.1. Ví dụ Uniform(10, 30) phút

Giả sử để luyện tập, **thời gian hoàn tất một tác vụ** được mô hình đều trong khoảng từ **10 đến 30 phút**:

\[
T\sim Uniform(10,30).
\]

Hàm mật độ:

\[
f_T(t)=
\begin{cases}
1/20, & 10\le t\le30,\\
0, & \text{ngoài khoảng}.
\end{cases}
\]

Với giả định này:

\[
P(T>25)=\frac{30-25}{30-10}
=\boxed{0{,}25=25\%}.
\]

Kỳ vọng:

\[
E[T]=\int_{10}^{30}t\frac{1}{20}\,dt
=\frac{10+30}{2}
=\boxed{20\ \text{phút}}.
\]

Phương sai:

\[
\operatorname{Var}(T)
=\frac{(30-10)^2}{12}
=\frac{400}{12}
\approx33{,}33\ \text{phút}^2,
\]

và độ lệch chuẩn khoảng **5,77 phút**.

**Đây là mô hình giả định** để hiểu PDF và tích phân, không phải tuyên bố thời gian vận hành thật phân bố đều. Trong thực tế, thời gian không âm có thể lệch phải, có đỉnh vào giờ cao điểm hoặc nhiều cơ chế khác nhau.

### 8.2. CDF và phân vị của biến liên tục

CDF vẫn là:

\[
F_T(t)=P(T\le t)=\int_{-\infty}^{t}f_T(u)\,du.
\]

Với Uniform(10,30):

\[
F_T(t)=
\begin{cases}
0, & t<10,\\
(t-10)/20, & 10\le t\le30,\\
1, & t>30.
\end{cases}
\]

Do đó:

\[
F_T(25)=15/20=0{,}75.
\]

**P75 = 25 phút**; nếu mô hình đúng thì 75% tác vụ có thời gian tối đa 25 phút. Lưu ý **P75** và **E[T] = 20 phút** là hai mô tả khác nhau.

### 8.3. Kỳ vọng cho hàm biến đổi

Với biến liên tục có PDF phù hợp:

\[
E[g(T)]=\int_{-\infty}^{+\infty}g(t)f_T(t)\,dt.
\]

Ví dụ chi phí vận hành là một hàm phi tuyến của thời gian, như **phụ phí nếu T > 25 phút**. Khi đó không thể luôn lấy **chi phí tại E[T]** thay cho **E[chi phí(T)]**.

Nếu phụ phí là **8.000 VND khi T > 25** và bằng 0 nếu không:

\[
E[\mathrm{phụ\ phí}]
=8.000\times P(T>25)
=8.000\times0{,}25
=\boxed{2.000\ \text{VND/tác vụ}}.
\]

Nhưng chi phí tính tại thời gian trung bình 20 phút là **0 VND**, cho kết quả khác. Đây là ví dụ rõ rằng **E[g(T)] thường khác g(E[T])**.

## 9. Chọn phân phối xác suất theo cơ chế kinh doanh

Đừng chọn phân phối chỉ vì phần mềm có sẵn một hàm cho nó. Hãy xem **kiểu biến, giới hạn giá trị và cơ chế sinh dữ liệu**.

| Phân phối | Biến được mô hình | Tham số và kỳ vọng | Khi nào có thể phù hợp | Cảnh báo |
| --- | --- | --- | --- | --- |
| **Bernoulli(p)** | Chuyển đổi 0/1 của một người | E = p; Var = p(1−p) | Có/không có booking trong kỳ | Mẫu số, cửa sổ, đơn vị người phải đúng |
| **Binomial(n, p)** | Số người chuyển đổi trong n phép thử | E = np; Var = np(1−p) | n thử Bernoulli độc lập, cùng p | Người dùng không đồng nhất hoặc phụ thuộc làm mô hình sai |
| **Poisson(λ)** | Số sự kiện trong một khoảng cố định | E = λ; Var = λ | Sự kiện hiếm, tốc độ tương đối ổn định, độc lập theo mô hình | Bùng nổ theo chiến dịch hoặc overdispersion cần mô hình khác |
| **Uniform(a, b)** | Giá trị liên tục trong khoảng với mật độ đều | E = (a+b)/2 | Mô hình đơn giản hoặc giả định mô phỏng | Thực tế hiếm khi đều chính xác |
| **Normal(μ, σ²)** | Sai số hoặc đại lượng cộng nhiều ảnh hưởng nhỏ | E = μ; Var = σ² | Sai số đo lường hoặc trung bình trong điều kiện phù hợp | Miền giá trị toàn trục số, có thể sinh số âm |
| **Lognormal** | Đại lượng dương lệch phải | E phụ thuộc cả tham số log-mean và log-variance | Thời gian/giá trị dương lệch phải theo cơ chế nhân | Không mô hình đúng giá trị bằng 0 nếu không có thành phần bổ sung |

### 9.1. Không phải cứ thấy 40% chuyển đổi là dùng Binomial ngay

Giả sử mô hình **mỗi người là một phép thử Bernoulli độc lập với cùng p = 0,4** và chọn ngẫu nhiên 100 người:

\[
K\sim Binomial(100,0{,}4).
\]

Khi đó:

\[
E[K]=100\times0{,}4=40\ \text{người},
\]

\[
\operatorname{Var}(K)=100\times0{,}4\times0{,}6=24\ \text{người}^2.
\]

Nhưng bộ 100 người ở mục 2 có hai nhóm với tỷ lệ chuyển đổi thực nghiệm **31,25% và 75%**. Nếu thiết kế thực tế cố định **80 new, 20 returning**, và các người độc lập nhưng khác p theo nhóm, số người chuyển đổi là **tổng của hai biến Binomial khác tham số**, không đúng phân phối Binomial(100, 0,4) đơn giản.

Theo mô hình minh họa đó, kỳ vọng tổng vẫn là:

\[
80\times0{,}3125+20\times0{,}75=40,
\]

nhưng phương sai bằng:

\[
80\times0{,}3125\times0{,}6875
+20\times0{,}75\times0{,}25
=\boxed{20{,}9375},
\]

khác **24**.

Điểm mấu chốt: **cùng kỳ vọng chưa đủ để kết luận cùng phân phối hoặc cùng độ bất định**. Phải kiểm tra giả định độc lập, đồng nhất xác suất, tương quan theo khách hàng, cụm, khu vực hoặc ngày.

### 9.2. Khi Poisson không phù hợp

Số booking phát sinh theo giờ có thể được thử mô hình Poisson khi các sự kiện xuất hiện tương đối ngẫu nhiên với tốc độ ổn định trong khoảng xét. Tuy nhiên, quảng cáo, giờ cao điểm hoặc các đợt khuyến mãi thường khiến các sự kiện **cụm lại**. Nếu phương sai số booking theo giờ lớn hơn mean rất nhiều (**overdispersion**), mô hình Poisson đơn giản có thể dự báo quá ít xác suất ở phần đuôi.

Khi ấy nên kiểm tra dữ liệu theo giờ, ngày, kênh và cân nhắc mô hình khác như Negative Binomial hoặc mô hình có hiệu ứng thời gian/cụm. Không dùng Poisson cho một biến **thời gian liên tục** như số phút xử lý.

### 9.3. Vì sao phân phối Normal không phải mặc định của mọi KPI?

Một biến Normal có thể nhận cả giá trị âm. Điều đó thường không phù hợp cho **số booking/người** hoặc **thời gian giao nhận** nếu mô hình hóa trực tiếp và không có điều chỉnh. Một phân phối Normal có thể xuất hiện như mô hình **sai số đo** hoặc **xấp xỉ phân phối của trung bình lấy mẫu** trong điều kiện thích hợp; không được kết luận biến gốc phân bố chuẩn chỉ vì trung bình của mẫu lớn gần chuẩn.

## 10. Phân phối trong quần thể khác phân phối lấy mẫu

Đây là một phân biệt quan trọng trong phân tích dữ liệu.

### 10.1. Phân phối của người dùng đơn lẻ

Biến X trên một người dùng có PMF:

\[
P(X=0)=0{,}6,\quad
P(X=1)=0{,}3,\quad
P(X=2)=0{,}1.
\]

Theo mô hình này, kỳ vọng **0,5** và độ lệch chuẩn **0,671 booking/người** mô tả **độ biến thiên giữa các cá thể**.

### 10.2. Phân phối của trung bình trên một mẫu

Giả sử **mỗi mẫu mới gồm n người được chọn độc lập, cùng phân phối X như trên**. Đặt:

\[
\bar X=\frac1n\sum_{i=1}^{n}X_i.
\]

Khi đó:

\[
E[\bar X]=E[X]=0{,}5,
\]

\[
\operatorname{Var}(\bar X)
=\frac{\operatorname{Var}(X)}{n}
=\frac{0{,}45}{n}.
\]

Nếu n = 100:

\[
SD(\bar X)=\sqrt{0{,}45/100}
\approx\boxed{0{,}0671\ \text{booking/người}}.
\]

**0,671** là độ lệch chuẩn **giữa các người dùng**. **0,0671** là độ lệch chuẩn **giữa các trung bình của mẫu 100 người** dưới mô hình iid; không được tráo hai số.

Với n đủ lớn và các điều kiện phù hợp, **định lý giới hạn trung tâm (CLT)** cho phép phân phối của trung bình lấy mẫu xấp xỉ Normal dù X gốc rời rạc và lệch. Nhưng:

- CLT không sửa được **mẫu chọn lệch**.
- CLT không tự loại được **phụ thuộc giữa người dùng**.
- CLT không bảo đảm mọi n đều đủ lớn cho mọi phân phối.
- Nếu tỷ lệ new/returning **được cố định chính xác** trong từng mẫu, công thức phương sai của mô hình iid hỗn hợp ở trên có thể không phù hợp; cần dùng thiết kế phân tầng.

### 10.3. Xác suất mô hình khác tần suất quan sát

Có ít nhất ba tầng cần ghi rõ:

1. **Tập dữ liệu:** 40/100 người trong mẫu đã chuyển đổi.
2. **Ước lượng:** \(\hat p=0,40\) là ước lượng từ mẫu cho một quần thể mục tiêu.
3. **Mô hình:** giả định một người tương lai có xác suất chuyển đổi p, với p có thể khác 0,40 và mang bất định ước lượng.

Nếu một tập người dùng được lấy thuận tiện từ chiến dịch khuyến mãi, các ước lượng có thể lệch so với quần thể người dùng thông thường. **Không có phép kiểm định hay bootstrap nào tự sửa được việc quần thể được chọn sai.**

## 11. Thực hành Python: tính PMF, kỳ vọng và xác suất có điều kiện

Toàn bộ đoạn Python dưới đây dùng chính bảng **100 người giả lập** ở mục 2. Mỗi dòng là một loại người dùng với số đếm; không giả vờ rằng sáu dòng tổng hợp là sáu cá thể.

~~~python
import numpy as np
import pandas as pd

counts = pd.DataFrame({
    "user_type": [
        "new", "new", "new",
        "returning", "returning", "returning"
    ],
    "bookings": [0, 1, 2, 0, 1, 2],
    "users": [55, 20, 5, 5, 10, 5],
})

n_users = int(counts["users"].sum())

counts["booking_total"] = counts["bookings"] * counts["users"]
counts["converted_users"] = np.where(
    counts["bookings"] >= 1, counts["users"], 0
)

n_bookings = int(counts["booking_total"].sum())
n_converted = int(counts["converted_users"].sum())

assert n_users == 100
assert n_bookings == 50
assert n_converted == 40

# PMF thực nghiệm theo số booking.
pmf = (
    counts.groupby("bookings")["users"]
    .sum()
    .sort_index() / n_users
)
cdf = pmf.cumsum()

assert np.isclose(pmf.sum(), 1)
assert np.isclose(pmf.loc[0], 0.60)
assert np.isclose(pmf.loc[1], 0.30)
assert np.isclose(pmf.loc[2], 0.10)

values = pmf.index.to_numpy(dtype=float)
probs = pmf.to_numpy(dtype=float)

expected_x = float(np.sum(values * probs))
expected_x_squared = float(np.sum(values**2 * probs))
variance_x = expected_x_squared - expected_x**2
sd_x = float(np.sqrt(variance_x))

conversion_probability = n_converted / n_users
bookings_per_converter = n_bookings / n_converted

print("PMF:", pmf.to_dict())
print("CDF:", cdf.to_dict())
print("E[X]:", expected_x)             # 0.5
print("Var(X):", variance_x)          # ~0.45
print("SD(X):", sd_x)                 # ~0.67082
print("P(converted):", conversion_probability)  # 0.4
print("E[X | converted]:", bookings_per_converter)  # 1.25

assert np.isclose(expected_x, 0.5)
assert np.isclose(variance_x, 0.45)
assert np.isclose(conversion_probability, 0.4)
assert np.isclose(bookings_per_converter, 1.25)
~~~

### 11.1. Tính theo phân khúc rồi đối chiếu toàn phần

~~~python
segments = (
    counts.groupby("user_type")
    .agg(
        users=("users", "sum"),
        bookings=("booking_total", "sum"),
        converters=("converted_users", "sum"),
    )
)

segments["expected_bookings_per_user"] = (
    segments["bookings"] / segments["users"]
)
segments["conversion_rate"] = (
    segments["converters"] / segments["users"]
)

print(segments)

assert segments.loc["new", "users"] == 80
assert segments.loc["returning", "users"] == 20

assert np.isclose(
    segments.loc["new", "expected_bookings_per_user"], 0.375
)
assert np.isclose(
    segments.loc["returning", "expected_bookings_per_user"], 1.0
)

weighted_expectation = (
    segments["expected_bookings_per_user"] *
    segments["users"] / n_users
).sum()

assert np.isclose(weighted_expectation, expected_x)
~~~

**Tại sao dùng trọng số theo số người?** Vì nếu tính mean của hai kỳ vọng nhóm **0,375** và **1,000** với trọng số bằng nhau, ta được **0,6875**, không phải mức gộp **0,5** của 100 người. Điều này là lỗi mẫu số phổ biến trong báo cáo theo phân khúc.

### 11.2. Mô phỏng để hiểu biến động lấy mẫu

Dùng một PMF giả định giống phân phối thực nghiệm ở trên, ta có thể mô phỏng những mẫu ngẫu nhiên mới:

~~~python
rng = np.random.default_rng(20261215)

# Đây là mô phỏng iid theo PMF đã ấn định, KHÔNG phải dự báo thực.
sample_100 = rng.choice(
    [0, 1, 2], size=100, p=[0.60, 0.30, 0.10]
)

sample_10000 = rng.choice(
    [0, 1, 2], size=10_000, p=[0.60, 0.30, 0.10]
)

print("Mean n=100:", sample_100.mean())
print("Mean n=10000:", sample_10000.mean())
print("Kỳ vọng lý thuyết:", 0.5)

# Không assert các trung bình mô phỏng phải bằng đúng 0.5.
~~~

Không có quy tắc “mẫu càng lớn thì kết quả chắc chắn bằng kỳ vọng”. **Luật số lớn** nói về xu hướng hội tụ trong những điều kiện nhất định, còn từng mẫu hữu hạn vẫn có thể dao động.

### 11.3. So sánh phương sai n và n−1

~~~python
expanded = np.repeat(
    counts["bookings"].to_numpy(),
    counts["users"].to_numpy()
)

assert expanded.size == 100
assert np.isclose(expanded.mean(), 0.5)

print(np.var(expanded, ddof=0))   # 0.45
print(np.var(expanded, ddof=1))   # ~0.454545

# Giữ rõ mục tiêu: PMF thực nghiệm hay ước lượng phương sai quần thể.
~~~

## 12. Thực hành tương đương bằng R

Đoạn code **base R** dưới đây chạy độc lập với Python, trên đúng số đếm 100 người của bài.

~~~r
counts <- data.frame(
  user_type = c(
    "new", "new", "new",
    "returning", "returning", "returning"
  ),
  bookings = c(0L, 1L, 2L, 0L, 1L, 2L),
  users = c(55L, 20L, 5L, 5L, 10L, 5L)
)

n_users <- sum(counts$users)
n_bookings <- sum(counts$bookings * counts$users)
n_converters <- sum(counts$users[counts$bookings >= 1])

stopifnot(
  n_users == 100L,
  n_bookings == 50L,
  n_converters == 40L
)

pmf <- aggregate(
  users ~ bookings, data = counts, FUN = sum
)

pmf$prob <- pmf$users / n_users
pmf <- pmf[order(pmf$bookings), ]

expected_x <- sum(pmf$bookings * pmf$prob)
expected_x2 <- sum((pmf$bookings^2) * pmf$prob)
var_x <- expected_x2 - expected_x^2
sd_x <- sqrt(var_x)

print(pmf)
print(cumsum(pmf$prob))

cat("E[X]:", expected_x, "\n")  # 0.5
cat("Var(X):", var_x, "\n")     # 0.45
cat("SD(X):", sd_x, "\n")       # ~0.67082

stopifnot(
  isTRUE(all.equal(expected_x, 0.5)),
  isTRUE(all.equal(var_x, 0.45))
)
~~~

### 12.1. Kỳ vọng và chuyển đổi theo nhóm

~~~r
counts$booking_total <- counts$bookings * counts$users
counts$converted_users <- ifelse(
  counts$bookings >= 1, counts$users, 0
)

by_group <- aggregate(
  cbind(users, booking_total, converted_users) ~ user_type,
  data = counts,
  FUN = sum
)

by_group$booking_mean <- (
  by_group$booking_total / by_group$users
)
by_group$conversion_rate <- (
  by_group$converted_users / by_group$users
)

print(by_group)

weighted_mean <- sum(
  by_group$booking_mean * by_group$users / sum(by_group$users)
)

stopifnot(isTRUE(all.equal(weighted_mean, 0.5)))
~~~

### 12.2. Kiểm tra quy ước phương sai

~~~r
expanded <- rep(counts$bookings, times = counts$users)

mean(expanded)  # 0.5

mean((expanded - mean(expanded))^2)
# 0.45: phương sai của phân phối thực nghiệm (chia cho n)

var(expanded)
# ~0.454545: phương sai mẫu R (chia cho n-1)
~~~

Đừng lấy **var(expanded)** rồi so với 0,45 và kết luận R tính sai. Trước tiên phải xác định người phân tích đang muốn mô tả **tập 100 người đã quan sát** hay ước lượng phương sai của **quần thể lớn hơn**.

## 13. Dùng kỳ vọng để cân nhắc một quyết định kinh doanh

Kỳ vọng hữu ích khi quyết định liên quan **chi phí và lợi ích trong nhiều tình huống có thể xảy ra**.

Giả định minh họa:

- Phí trên mỗi booking hoàn tất: **40.000 VND**.
- Chi phí phục vụ mỗi booking: **12.000 VND**.
- Chi phí ưu đãi trên **mỗi người chuyển đổi**: **10.000 VND**.
- Bỏ qua các chi phí khác để tập trung vào logic kỳ vọng.

Đặt đóng góp ròng giả lập trên một người:

\[
Z=(40.000-12.000)X-10.000C
=28.000X-10.000C.
\]

Nhờ **tuyến tính của kỳ vọng**:

\[
E[Z]=28.000E[X]-10.000E[C].
\]

\[
=28.000\times0{,}5-10.000\times0{,}4
=14.000-4.000
=\boxed{10.000\ \text{VND/người đủ điều kiện}}.
\]

Đối soát trực tiếp trên 100 người:

| Khoản mục | Phép tính | Tổng VND |
| --- | --- | ---: |
| Phí booking | 50 booking × 40.000 | **2.000.000** |
| Chi phí phục vụ | 50 booking × 12.000 | **600.000** |
| Ưu đãi theo người chuyển đổi | 40 người × 10.000 | **400.000** |
| Đóng góp ròng | 2.000.000 − 600.000 − 400.000 | **1.000.000** |
| Đóng góp bình quân | 1.000.000 / 100 người | **10.000 VND/người** |

Nếu bỏ qua người dùng không chuyển đổi khỏi mẫu số, hiệu quả trên **mỗi người đủ điều kiện** sẽ bị phóng đại.

### 13.1. Kịch bản thay đổi tỷ lệ chuyển đổi nhưng chưa chắc có lợi

Giả sử một chiến dịch mới có:

- Tỷ lệ chuyển đổi **tăng từ 40% lên 48%**.
- Số booking kỳ vọng **trên một người đã chuyển đổi vẫn là 1,25**.
- Phí, chi phí phục vụ và ưu đãi mỗi người chuyển đổi không đổi.
- Chiến dịch tốn thêm **3.000 VND cho mỗi người đủ điều kiện**, không phụ thuộc người đó có chuyển đổi hay không.

Khi đó:

\[
E[X]_{\text{mới}}
=0{,}48\times1{,}25
=0{,}60.
\]

\[
E[Z]_{\text{mới, sau chi phí chiến dịch}}
=28.000(0{,}60)-10.000(0{,}48)-3.000.
\]

\[
=16.800-4.800-3.000
=\boxed{9.000\ \text{VND/người}}.
\]

Mức kỳ vọng thấp hơn **1.000 VND/người** so với nền 10.000, **dù tỷ lệ chuyển đổi đã tăng 8 điểm phần trăm**.

Đây là **kịch bản tính toán trên các giả định**, không phải một dự báo đã được kiểm chứng hay lời khuyên triển khai. Trong công việc thật, cần ước lượng hiệu ứng chiến dịch bằng thiết kế phù hợp, kiểm tra phân phối số booking, chi phí đầy đủ, hoàn tiền, tác dụng phụ và độ bất định. Một thay đổi tỷ lệ chuyển đổi có thể làm cường độ booking trong nhóm chuyển đổi thay đổi, nên giả định “1,25 giữ nguyên” cũng phải được xác nhận.

### 13.2. Kỳ vọng không mô tả hết rủi ro

Hai phương án có cùng **E[Z]** có thể có:

- Độ biến động dòng tiền khác nhau.
- Xác suất thua lỗ khác nhau.
- Rủi ro phần đuôi rất lớn.
- Khác biệt theo phân khúc, khu vực hoặc thời gian.

Nếu quyết định cần giới hạn lỗ hoặc bảo vệ chất lượng dịch vụ, nên bổ sung **phân vị, phương sai, khoảng bất định, mô phỏng nhiều kịch bản và chỉ số guardrail**. Không chọn phương án chỉ vì kỳ vọng cao hơn mà bỏ qua phân phối kết quả.

## 14. Các lỗi thường gặp khi áp dụng xác suất vào dữ liệu

| Lỗi | Vì sao sai | Cách tránh |
| --- | --- | --- |
| Gọi **40/100** là xác suất chắc chắn của mọi người dùng tương lai | Tần suất mẫu không tự đại diện quần thể | Chốt sampling frame, thời gian, nhóm người và bất định ước lượng |
| Dùng **bảng booking thành công** để tính tỷ lệ chuyển đổi | Mất người dùng X=0 khỏi mẫu số | Bắt đầu từ bảng người dùng đủ điều kiện rồi nối kết quả |
| Nhầm **E[X]=0,5** với 50% người dùng chuyển đổi | Booking/người khác biến Bernoulli C | Định nghĩa riêng X và C, dùng đúng đơn vị |
| Nhầm kỳ vọng với một giá trị “thường xảy ra” | X có mode 0 nhưng E[X]=0,5 | Xem PMF, median và phân vị bên cạnh mean |
| Dùng trung bình tỷ lệ nhóm **không trọng số** | Nhóm có quy mô khác nhau | Dùng quy tắc kỳ vọng toàn phần hoặc tổng tử/tổng mẫu |
| Đảo **P(A|B)** thành **P(B|A)** | Hai mẫu số khác nhau | Viết công thức Bayes và kiểm tra bảng đếm |
| Coi PDF tại t là xác suất đúng điểm t | Mật độ khác khối xác suất | Tích phân trên khoảng; với biến liên tục, P(T=t)=0 |
| Dùng Binomial dù p không đồng nhất hoặc mẫu phụ thuộc | Phương sai và khoảng bất định sai | Kiểm tra dị biệt, thiết kế phân tầng/cụm và mô hình thích hợp |
| Coi CLT là bằng chứng dữ liệu gốc Normal | CLT nói về trung bình lấy mẫu dưới điều kiện | Kiểm tra phân phối gốc riêng |
| Gọi **p lớn** là “không có hiệu ứng” | Không đủ bằng chứng khác 0 không chứng minh bằng nhau | Báo ước lượng, CI, power và ngưỡng thực tiễn |
| Thay **E[g(X)]** bằng **g(E[X])** | Hàm phi tuyến không hoán đổi với kỳ vọng | Tính kỳ vọng trên phân phối của g(X) |
| Không thống nhất đơn vị VND, nghìn VND và booking | Kết quả sai bội số hoặc sai nghĩa | Ghi đơn vị trên từng biến và đối soát bằng tay |
| Xem nhóm new/returning như quan hệ nhân quả | Người dùng tự khác nhau theo lịch sử | Phân biệt mô tả, dự báo và suy luận nhân quả |
| Dùng giá trị tương lai để xác định phân khúc ở t0 | Gây data leakage | Chỉ dùng thông tin đã biết trước thời điểm gốc |

### Bảng kiểm trước khi dùng phân phối để ra quyết định

1. **Ai được chọn?** Quần thể đích, sampling frame, thời gian và tiêu chuẩn đủ điều kiện đã chốt?
2. **Một dòng là gì?** User, booking hay lượt truy cập? Người có X=0 có bị bỏ sót?
3. **Biến thuộc loại nào?** Đếm rời rạc, nhị phân hay số đo liên tục?
4. **Mô hình có phù hợp?** Miền giá trị, điểm 0, đuôi phải, phụ thuộc theo người/cụm?
5. **Xác suất lấy từ đâu?** Tần suất thực nghiệm, giả định, mô hình dự báo hay thử nghiệm?
6. **Kỳ vọng có đúng đơn vị?** Phí trên booking, trên người chuyển đổi và trên người đủ điều kiện đã phân biệt?
7. **Có phân khúc gây thay đổi kết quả gộp?** Trọng số new/returning phản ánh quần thể mục tiêu chưa?
8. **Bất định được báo chưa?** Phương sai, cỡ mẫu và giả định độc lập?
9. **Câu hỏi là mô tả, dự báo hay nhân quả?** Kết quả thực sự hỗ trợ loại kết luận nào?
10. **Khuyến nghị có điều kiện?** Ngưỡng chi phí, rủi ro, dữ liệu thiếu và các giả định đã ghi rõ?

## 15. Bài tập thực hành

Các bài sau chỉ dùng **bộ 100 người giả lập** và những kịch bản độc lập được nêu ngay trong câu hỏi. Không ghép với dữ liệu từ bài học khác.

### Bài 1 — PMF và biến cố

Từ bảng 100 người, hãy viết PMF của X = số booking hoàn tất trong 7 ngày. Tính:

1. P(X=0).
2. P(X≥1).
3. P(X=2|X≥1).

Giải thích vì sao P(X≥1) khác E[X].

### Bài 2 — Kỳ vọng, phương sai và độ lệch chuẩn

Dùng PMF ở bài 1 để tính E[X], E[X²], Var(X), SD(X). Nêu đơn vị của kỳ vọng và phương sai.

Nếu phí mỗi booking là 40.000 VND, tính E[F] của phí trên một người đủ điều kiện.

### Bài 3 — Tỷ lệ chuyển đổi và cường độ booking

Tạo biến C = 1 nếu X≥1. Tính E[C], Var(C), E[X|C=1]. Đối chiếu công thức:

\[
E[X]=P(C=1)E[X\mid C=1].
\]

### Bài 4 — Kỳ vọng theo phân khúc

Nhóm new có 80 người: 55 người có 0 booking, 20 người có 1 booking, 5 người có 2 booking. Nhóm returning có 20 người: 5 người có 0, 10 người có 1 và 5 người có 2.

Tính E[X|new], E[X|returning], tỷ lệ chuyển đổi từng nhóm. Dùng trọng số để khôi phục E[X] của toàn tập. Vì sao \((E[X|new]+E[X|returning])/2\) không phải kỳ vọng gộp đúng?

### Bài 5 — Bayes và đổi chiều điều kiện

Trong 100 người có 20 người returning; 15 trong số đó chuyển đổi; toàn bộ có 40 người chuyển đổi. Tính:

1. P(converted|returning).
2. P(returning|converted).

Giải thích vì sao hai xác suất không bằng nhau.

### Bài 6 — Biến liên tục và chi phí ngưỡng

Giả sử độc lập với bảng người dùng, thời gian T của một tác vụ theo Uniform(10,30) phút.

1. Tính P(T>25) và E[T].
2. Nếu tốn thêm 8.000 VND khi T>25, tính **chi phí phụ kỳ vọng**.
3. Vì sao dùng “chi phí tại E[T]” sẽ cho kết quả sai?

### Bài 7 — Phân phối lấy mẫu

Giả sử n=100 người được lấy **độc lập, cùng PMF như mục 3**. Tính E[\(\bar X\)] và SD(\(\bar X\)). Phân biệt SD của **biến X một người** với SD của **trung bình 100 người**.

Điều gì có thể sai nếu 100 bản ghi được lấy từ 10 người, mỗi người lặp 10 lần?

### Bài 8 — Chọn mô hình

Hãy chọn một phân phối khởi đầu có thể cân nhắc cho từng biến, rồi nêu một giả định phải kiểm tra:

- Một người dùng có chuyển đổi trong 7 ngày hay không.
- Số người chuyển đổi trong 200 người độc lập có cùng xác suất p.
- Số cuộc gọi hỗ trợ trong một giờ nếu tốc độ sự kiện ổn định.
- Thời gian xử lý không âm, lệch phải và có một số tác vụ rất dài.

Có nên dùng Normal trực tiếp cho số booking 0,1,2 không? Vì sao?

### Bài 9 — Kịch bản kinh tế

Với dữ liệu nền E[X]=0,5, E[C]=0,4, phí 40.000 VND/booking, chi phí phục vụ 12.000 VND/booking và ưu đãi 10.000 VND/người chuyển đổi:

1. Tính đóng góp kỳ vọng trên người đủ điều kiện.
2. Nếu chiến dịch làm p(converted) tăng từ 0,4 lên 0,48, số booking/người chuyển đổi giữ 1,25, chi phí chiến dịch thêm 3.000 VND/người đủ điều kiện, tính đóng góp kỳ vọng mới.
3. Từ kết quả tính toán, có thể khẳng định triển khai chắc chắn không có lợi trong thực tế không?

### Gợi ý tự đối chiếu

1. **Bài 1:** PMF **P(0)=0,6; P(1)=0,3; P(2)=0,1**. P(X≥1)=0,4; P(X=2|X≥1)=0,1/0,4=**0,25**. E[X]=0,5 **booking/người**; 0,4 là **xác suất một người có ít nhất một booking**.
2. **Bài 2:** E[X]=**0,5**, E[X²]=**0,7**, Var(X)=**0,45**, SD(X)≈**0,671**. Kỳ vọng đơn vị booking/người, phương sai là bình phương đơn vị. E[F]=40.000×0,5=**20.000 VND/người**.
3. **Bài 3:** E[C]=**0,4**, Var(C)=0,4×0,6=**0,24**, E[X|C=1]=50/40=**1,25**; kiểm tra 0,4×1,25=**0,5**.
4. **Bài 4:** New: E[X|new]=(20+2×5)/80=**0,375**, tỷ lệ chuyển đổi **25/80=31,25%**. Returning: E[X|returning]=(10+2×5)/20=**1,0**, tỷ lệ chuyển đổi **15/20=75%**. Toàn phần: 0,8×0,375+0,2×1=**0,5**; trung bình không trọng số **0,6875** sai do quy mô nhóm khác nhau.
5. **Bài 5:** P(converted|returning)=15/20=**75%**; P(returning|converted)=15/40=**37,5%**. Mẫu số khác nhau.
6. **Bài 6:** P(T>25)=5/20=**25%**; E[T]=**20 phút**; phụ phí kỳ vọng 8.000×0,25=**2.000 VND/tác vụ**. Chi phí tại E[T]=20 phút là 0, nhưng E[chi phí(T)] là 2.000 vì hàm phụ phí có ngưỡng.
7. **Bài 7:** E[\(\bar X\)]=**0,5** booking/người; SD(\(\bar X\))=\(\sqrt{0,45/100}\)≈**0,0671**. SD(X)≈**0,671** là biến động giữa cá thể. Mười bản ghi của cùng một người không phải mười người độc lập; giả định iid thất bại và độ bất định có thể bị đánh giá quá nhỏ.
8. **Bài 8:** Bernoulli(p); Binomial(n,p) nếu các phép thử độc lập cùng p; Poisson(λ) nếu cơ chế đếm sự kiện phù hợp; một mô hình dương lệch phải như Lognormal cho thời gian dương **nếu không có giá trị bằng 0** và kiểm tra thực nghiệm ủng hộ. Normal không tự phù hợp biến đếm nguyên không âm vì có thể dự báo số âm/số thập phân.
9. **Bài 9:** Nền: (40.000−12.000)×0,5−10.000×0,4=**10.000 VND/người**. Chiến dịch: E[X]=0,48×1,25=**0,6**; đóng góp 28.000×0,6−10.000×0,48−3.000=**9.000 VND/người**, thấp hơn **1.000 VND/người** dưới giả định cho trước. Không kết luận chắc chắn cho thực tế trước khi xác nhận hiệu ứng, chi phí và phân phối kết quả.

## Kết luận

**Biến ngẫu nhiên** biến những kết quả kinh doanh chưa chắc chắn thành đại lượng có thể phân tích; **phân phối xác suất** cho biết những giá trị nào có thể xảy ra và mức độ thường gặp; **kỳ vọng** tóm tắt trung tâm có trọng số xác suất, trong khi phương sai, phân vị và xác suất biến cố giúp hiểu thêm độ biến động và rủi ro. Những đại lượng này chỉ có ý nghĩa khi **quần thể, đơn vị quan sát, mẫu số, thời gian và giả định mô hình** được xác định rõ.

Trong DATA_ANALYTICS, hãy kết hợp mô tả xác suất với quy tắc kỳ vọng toàn phần, kiểm tra cơ cấu phân khúc và phân biệt dữ liệu mẫu với mô hình quần thể. Đó là nền tảng để sử dụng Python hoặc R một cách đáng tin cậy trong khám phá dữ liệu, kiểm định, phân tích thử nghiệm, phân khúc, dự báo và xây dựng **khuyến nghị kinh doanh có căn cứ**.
