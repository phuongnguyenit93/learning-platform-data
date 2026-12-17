# Kỳ vọng, phương sai, hiệp phương sai và tương quan

Trong học máy, các con số như “số giờ học trung bình”, “mức độ phân tán của điểm kiểm tra”, “hai đặc trưng thường tăng cùng nhau” xuất hiện ngay từ lúc khám phá và chuẩn bị dữ liệu. Bốn khái niệm **kỳ vọng, phương sai, hiệp phương sai và tương quan** giúp biến những nhận xét này thành đại lượng có định nghĩa toán học, tính được trên dữ liệu và diễn giải được trong bối cảnh thực tế.

Trong module **AI_MACHINE_LEARNING**, chúng là nền tảng để chuẩn hóa đặc trưng, phân tích quan hệ giữa biến đầu vào và biến đích, hiểu độ bất định của dữ liệu, xây dựng một số mô hình học máy cổ điển và đánh giá khả năng khái quát hóa. Chúng cũng giúp tránh một lỗi suy luận phổ biến: thấy hai biến biến thiên cùng nhau rồi kết luận biến này gây ra biến kia.

Sau bài học, người học có thể:

- Tính và diễn giải kỳ vọng, phương sai, độ lệch chuẩn, hiệp phương sai và hệ số tương quan Pearson.
- Phân biệt đại lượng của **phân phối/tổng thể** với đại lượng **ước lượng từ mẫu**, đặc biệt mẫu số `n` và `n - 1`.
- Giải thích dấu, độ lớn, đơn vị đo và giới hạn của từng đại lượng.
- Sử dụng các đại lượng để khảo sát dữ liệu và xây dựng đặc trưng mà không nhầm tương quan với quan hệ nhân quả.

## 1. Trước hết: biến ngẫu nhiên, phân phối và mẫu dữ liệu

**Biến ngẫu nhiên** là đại lượng nhận các giá trị khác nhau tùy kết quả của một hiện tượng chưa biết trước. Ví dụ, `X` là số yêu cầu hỗ trợ phát sinh trong một giờ; `Y` là số yêu cầu xử lý trễ trong giờ đó. Hai biến có thể có phân phối xác suất và có quan hệ với nhau.

- **Phân phối xác suất** mô tả giá trị nào có thể xảy ra và khả năng xảy ra của chúng.
- **Tham số tổng thể** như \(\mathbb{E}[X]\), \(\operatorname{Var}(X)\) mô tả phân phối lý thuyết hoặc tổng thể được quan tâm.
- **Mẫu quan sát** \((x_1,\ldots,x_n)\) là các giá trị đã thu thập; từ mẫu ta tính trung bình \(\bar{x}\), phương sai mẫu \(s_x^2\), v.v. để mô tả mẫu hoặc ước lượng tham số.
- **Một cặp quan sát** \((x_i,y_i)\) phải nói về cùng đơn vị và thời điểm/điều kiện quan sát. Nếu ghép sai hàng, hiệp phương sai và tương quan không còn đáng tin cậy.

Ký hiệu dùng trong bài:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| \(X,Y\) | Hai biến ngẫu nhiên |
| \(x_i,y_i\) | Giá trị quan sát thứ \(i\) của hai biến |
| \(n\) | Số cặp quan sát |
| \(\mu_X=\mathbb{E}[X]\) | Kỳ vọng của \(X\) |
| \(\sigma_X^2=\operatorname{Var}(X)\) | Phương sai tổng thể của \(X\) |
| \(\sigma_X=\sqrt{\operatorname{Var}(X)}\) | Độ lệch chuẩn tổng thể |
| \(\bar{x},s_x^2,s_x\) | Trung bình, phương sai mẫu và độ lệch chuẩn mẫu |
| \(\rho_{X,Y}\), \(r_{x,y}\) | Tương quan tổng thể và tương quan Pearson tính trên mẫu |

Các công thức tổng thể giả định kỳ vọng và phương sai liên quan tồn tại, hữu hạn. Trong dữ liệu thật, cần kiểm tra giá trị thiếu, lỗi đo, phần tử ngoại lai và cách chọn mẫu trước khi diễn giải.

## 2. Kỳ vọng: mức trung bình có trọng số xác suất

**Kỳ vọng (expected value)** của \(X\), ký hiệu \(\mathbb{E}[X]\), là trung bình theo phân phối xác suất của biến. Đây là vị trí trung tâm theo nghĩa trung bình dài hạn, **không nhất thiết** là một giá trị mà \(X\) có thể nhận.

### 2.1. Biến ngẫu nhiên rời rạc

Nếu \(X\) nhận các giá trị \(x_1,x_2,\ldots\) với xác suất \(p_1,p_2,\ldots\), trong đó tổng các xác suất bằng 1:

\[
\mathbb{E}[X]=\sum_i x_i\,P(X=x_i)=\sum_i x_i p_i.
\]

Ví dụ giả định về số yêu cầu hỗ trợ xuất hiện trong một giờ:

| Số yêu cầu \(x\) | 0 | 1 | 2 |
| --- | ---: | ---: | ---: |
| Xác suất \(P(X=x)\) | 0,2 | 0,5 | 0,3 |

Khi đó:

\[
\mathbb{E}[X]=0(0{,}2)+1(0{,}5)+2(0{,}3)=1{,}1.
\]

Kết quả **1,1 yêu cầu/giờ** không có nghĩa sẽ tồn tại một giờ có đúng 1,1 yêu cầu. Nó là mức trung bình dự kiến qua nhiều giờ dưới phân phối đã giả định.

### 2.2. Biến ngẫu nhiên liên tục

Nếu \(X\) liên tục có hàm mật độ xác suất \(f_X(x)\), thì:

\[
\mathbb{E}[X]=\int_{-\infty}^{+\infty}x f_X(x)\,dx.
\]

Ở đây mật độ \(f_X(x)\) không phải xác suất tại đúng một điểm; xác suất trên một khoảng được tính bằng tích phân của mật độ trên khoảng đó.

### 2.3. Kỳ vọng của hàm và tính tuyến tính

Với một hàm \(g\) thích hợp:

\[
\mathbb{E}[g(X)]=\sum_x g(x)P(X=x)
\]

cho biến rời rạc (hoặc tích phân \(g(x)f_X(x)\) với biến liên tục). Tính chất rất thường dùng:

\[
\mathbb{E}[aX+b]=a\mathbb{E}[X]+b,
\]

\[
\mathbb{E}[X+Y]=\mathbb{E}[X]+\mathbb{E}[Y].
\]

**Không cần** \(X\) và \(Y\) độc lập để có tính tuyến tính của kỳ vọng. Chẳng hạn, tổng số yêu cầu trong hai ca làm việc có kỳ vọng bằng tổng kỳ vọng từng ca, ngay cả khi lượng yêu cầu của hai ca có liên hệ.

### 2.4. Kỳ vọng có điều kiện và dự đoán học máy

\(\mathbb{E}[Y\mid X=x]\) là giá trị trung bình dự kiến của \(Y\) trong nhóm có thông tin đầu vào \(X=x\). Hai câu hỏi khác nhau:

- \(\mathbb{E}[Y]\): Nhìn chung dự kiến có bao nhiêu yêu cầu trễ?
- \(\mathbb{E}[Y\mid X=x]\): Với lượng yêu cầu đầu vào, ngày trong tuần và nhân sự cụ thể, dự kiến có bao nhiêu yêu cầu trễ?

Trong **hồi quy với hàm mất mát bình phương**, hàm dự đoán tối ưu về mặt kỳ vọng, khi các điều kiện thích hợp được đáp ứng, là \(f^*(x)=\mathbb{E}[Y\mid X=x]\). Với nhãn nhị phân \(Y\in\{0,1\}\), ta có \(\mathbb{E}[Y\mid X=x]=P(Y=1\mid X=x)\): kỳ vọng có điều kiện chính là xác suất lớp dương.

## 3. Phương sai: mức phân tán quanh kỳ vọng

Hai nhóm có cùng trung bình có thể khác nhau rất nhiều về mức độ ổn định. **Phương sai (variance)** đo bình phương độ lệch quanh kỳ vọng:

\[
\operatorname{Var}(X)=\mathbb{E}[(X-\mu_X)^2].
\]

Khai triển và sử dụng tính tuyến tính của kỳ vọng, ta được công thức tính tương đương:

\[
\operatorname{Var}(X)=\mathbb{E}[X^2]-(\mathbb{E}[X])^2.
\]

Đối với ví dụ ở mục 2:

\[
\mathbb{E}[X^2]=0^2(0{,}2)+1^2(0{,}5)+2^2(0{,}3)=1{,}7,
\]

\[
\operatorname{Var}(X)=1{,}7-1{,}1^2=0{,}49.
\]

**Độ lệch chuẩn (standard deviation)** là căn bậc hai phương sai:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}=\sqrt{0{,}49}=0{,}7.
\]

Ở ví dụ này, độ lệch chuẩn có đơn vị **yêu cầu/giờ**, còn phương sai có đơn vị **(yêu cầu/giờ)\(^2\)**. Độ lệch chuẩn thường dễ giải thích hơn vì có cùng đơn vị với \(X\).

### 3.1. Các tính chất cần nhớ

Nếu \(\operatorname{Var}(X)\) hữu hạn:

\[
\operatorname{Var}(X)\ge 0,\qquad
\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X).
\]

- Cộng một hằng số chỉ dời các giá trị, không thay đổi mức phân tán.
- Nhân toàn bộ giá trị với \(a\) khiến phương sai nhân với \(a^2\).
- Phương sai bằng 0 khi và chỉ khi \(X\) là hằng số với xác suất 1.
- Do dùng **bình phương**, phương sai nhạy với giá trị cực đoan; nếu dữ liệu có ngoại lai nặng, nên xem thêm các đại lượng bền vững như khoảng tứ phân vị (IQR).

Phương sai nhỏ không tự động có nghĩa đặc trưng “không hữu ích”; đôi khi một tín hiệu hiếm, ít biến thiên lại có giá trị dự báo. Việc loại đặc trưng cần dựa trên mục tiêu, dữ liệu và kiểm chứng.

## 4. Hiệp phương sai: hai biến cùng thay đổi như thế nào?

**Hiệp phương sai (covariance)** đo xu hướng đồng biến hoặc nghịch biến **theo nghĩa tuyến tính** quanh kỳ vọng:

\[
\operatorname{Cov}(X,Y)=
\mathbb{E}[(X-\mu_X)(Y-\mu_Y)]
=\mathbb{E}[XY]-\mathbb{E}[X]\mathbb{E}[Y].
\]

Tích \((X-\mu_X)(Y-\mu_Y)\) dương khi cả hai biến cùng ở phía trên hoặc cùng ở phía dưới trung bình; âm khi chúng lệch về hai phía đối nhau.

| Giá trị hiệp phương sai | Diễn giải sơ bộ |
| --- | --- |
| \(\operatorname{Cov}(X,Y)>0\) | \(X\) và \(Y\) có xu hướng biến thiên **cùng chiều** |
| \(\operatorname{Cov}(X,Y)<0\) | \(X\) và \(Y\) có xu hướng biến thiên **ngược chiều** |
| \(\operatorname{Cov}(X,Y)=0\) | Không có hiệp phương sai tuyến tính; **chưa đủ** để nói hai biến độc lập |

Hiệp phương sai **có đơn vị là tích đơn vị** của hai biến. Chẳng hạn nếu \(X\) là số buổi học, \(Y\) là số bài hoàn thành, hiệp phương sai có đơn vị “buổi học × bài”. Do vậy không nên so sánh trực tiếp độ lớn hiệp phương sai của các cặp biến có thang đo khác nhau.

### 4.1. Các tính chất

\[
\operatorname{Cov}(X,Y)=\operatorname{Cov}(Y,X),
\]

\[
\operatorname{Cov}(X,X)=\operatorname{Var}(X),
\]

\[
\operatorname{Cov}(aX+b,cY+d)=ac\,\operatorname{Cov}(X,Y).
\]

Đặc biệt, phương sai của tổng hoặc hiệu hai biến liên quan là:

\[
\operatorname{Var}(X\pm Y)=
\operatorname{Var}(X)+\operatorname{Var}(Y)
\pm 2\operatorname{Cov}(X,Y).
\]

Nếu \(X\) và \(Y\) **độc lập** và có phương sai hữu hạn thì \(\operatorname{Cov}(X,Y)=0\), nên phương sai của tổng bằng tổng các phương sai. Chiều ngược lại **không luôn đúng**: hiệp phương sai bằng 0 vẫn có thể tồn tại quan hệ phi tuyến.

## 5. Tương quan Pearson: hiệp phương sai đã chuẩn hóa

Hiệp phương sai phụ thuộc đơn vị đo. **Hệ số tương quan Pearson** chia hiệp phương sai cho tích độ lệch chuẩn:

\[
\rho_{X,Y}=
\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y}.
\]

Công thức chỉ xác định khi cả \(\sigma_X>0\) và \(\sigma_Y>0\). Vì bất đẳng thức Cauchy–Schwarz, khi có nghĩa thì:

\[
-1\le \rho_{X,Y}\le 1.
\]

| Giá trị | Cách hiểu |
| --- | --- |
| Gần \(+1\) | Quan hệ **tuyến tính cùng chiều** mạnh |
| Gần \(-1\) | Quan hệ **tuyến tính ngược chiều** mạnh |
| Gần \(0\) | Quan hệ tuyến tính yếu hoặc không có, **không loại trừ quan hệ phi tuyến** |
| Chính xác \(+1\) hoặc \(-1\) | Hai biến có quan hệ tuyến tính chính xác, với xác suất 1, khi phương sai khác 0 |

\(\rho\) **không có đơn vị**, không đổi khi đổi đơn vị đo bằng phép nhân hệ số dương (ví dụ phút sang giờ); nếu nhân đúng một biến với hệ số âm, dấu tương quan đảo chiều.

Tương quan Pearson là độ mạnh của **liên hệ tuyến tính**; không đo mức độ nhân quả, cũng không phải một xác suất. Vì thế “\(\rho=0{,}8\)” không được diễn giải thành “80% khả năng \(X\) gây ra \(Y\)”.

### Phân biệt nhanh

| Đại lượng | Trả lời câu hỏi | Đơn vị | Phạm vi |
| --- | --- | --- | --- |
| Kỳ vọng \(\mathbb{E}[X]\) | Giá trị trung bình dự kiến là bao nhiêu? | Như \(X\) | Phụ thuộc miền giá trị |
| Phương sai \(\operatorname{Var}(X)\) | Một biến phân tán đến mức nào? | Bình phương đơn vị \(X\) | \([0,+\infty)\) nếu hữu hạn |
| Hiệp phương sai \(\operatorname{Cov}(X,Y)\) | Hai biến có xu hướng tăng giảm cùng nhau không? | Đơn vị \(X\) × đơn vị \(Y\) | Có thể âm, 0 hoặc dương |
| Tương quan \(\rho_{X,Y}\) | Liên hệ tuyến tính mạnh và theo chiều nào? | Không có | \([-1,1]\) khi xác định |

## 6. Ví dụ tính đầy đủ trên cùng một tập dữ liệu

Một nhóm có bốn học viên; ghi nhận số **buổi học trong tuần** \(X\) và số **bài hoàn thành trong tuần** \(Y\). Đây là ví dụ giả lập để luyện phép tính, không phải dữ liệu thực nghiệm.

| Học viên | \(x_i\): buổi học | \(y_i\): bài hoàn thành |
| --- | ---: | ---: |
| A | 1 | 2 |
| B | 2 | 4 |
| C | 3 | 4 |
| D | 4 | 6 |
| **Tổng** | **10** | **16** |

Trung bình quan sát:

\[
\bar{x}=\frac{1+2+3+4}{4}=2{,}5,\qquad
\bar{y}=\frac{2+4+4+6}{4}=4.
\]

Ta lập bảng các giá trị lệch trung bình:

| Học viên | \(x_i-\bar{x}\) | \(y_i-\bar{y}\) | \((x_i-\bar{x})^2\) | \((y_i-\bar{y})^2\) | \((x_i-\bar{x})(y_i-\bar{y})\) |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | \(-1{,}5\) | \(-2\) | 2,25 | 4 | 3 |
| B | \(-0{,}5\) | 0 | 0,25 | 0 | 0 |
| C | \(0{,}5\) | 0 | 0,25 | 0 | 0 |
| D | \(1{,}5\) | 2 | 2,25 | 4 | 3 |
| **Tổng** | **0** | **0** | **5** | **8** | **6** |

**Nếu coi bốn học viên là toàn bộ tổng thể đang mô tả**, chia cho \(N=4\):

\[
\sigma_X^2=\frac{5}{4}=1{,}25,\qquad
\sigma_Y^2=\frac{8}{4}=2,\qquad
\operatorname{Cov}_{\text{population}}(X,Y)=\frac{6}{4}=1{,}5.
\]

**Nếu coi bốn học viên là mẫu để ước lượng phân phối lớn hơn**, các ước lượng phương sai và hiệp phương sai mẫu thông dụng dùng mẫu số \(n-1=3\):

\[
s_X^2=\frac{5}{3}\approx 1{,}6667,\qquad
s_Y^2=\frac{8}{3}\approx 2{,}6667,\qquad
s_{XY}=\frac{6}{3}=2.
\]

Hệ số tương quan Pearson tính từ mẫu là:

\[
r_{XY}
=\frac{\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y})}
{\sqrt{\sum_{i=1}^{n}(x_i-\bar{x})^2\sum_{i=1}^{n}(y_i-\bar{y})^2}}
=\frac{6}{\sqrt{5\cdot 8}}
\approx 0{,}9487.
\]

**Diễn giải:** trong bốn quan sát này, số buổi học và số bài hoàn thành có liên hệ tuyến tính cùng chiều mạnh. Nhưng từ bốn hàng dữ liệu không thể kết luận “tăng một buổi học sẽ làm tăng bao nhiêu bài”, không thể kết luận nhân quả và cũng chưa biết kết quả có ổn định trên tập học viên khác hay không.

### 6.1. Vì sao có hai mẫu số \(n\) và \(n-1\)?

Với dữ liệu cố định đang có, phương sai mô tả chính **n giá trị đó** dùng mẫu số \(n\). Nếu các quan sát là mẫu độc lập cùng phân phối (i.i.d.) và muốn ước lượng phương sai tổng thể chưa biết, việc thay trung bình tổng thể bằng \(\bar{x}\) đã tiêu tốn một bậc tự do; vì thế:

\[
s_X^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2.
\]

Dưới điều kiện lấy mẫu thích hợp, \(s_X^2\) là **ước lượng không chệch** của \(\operatorname{Var}(X)\). Tương tự, mẫu hiệp phương sai dùng \(n-1\) là ước lượng không chệch khi các cặp \((X_i,Y_i)\) độc lập cùng phân phối và có moment bậc hai hữu hạn.

Lưu ý: **hệ số tương quan mẫu không nhìn chung là ước lượng không chệch** của tương quan tổng thể; việc \(n-1\) triệt tiêu trong công thức tương quan không thay đổi sự thật đó. Với \(n=1\), phương sai và hiệp phương sai mẫu dạng \(n-1\) không xác định.

### 6.2. Kiểm chứng bằng Python thuần

Đoạn mã dưới đây dùng các công thức mẫu, không cần cài thư viện ngoài:

```python
from math import sqrt

x = [1, 2, 3, 4]        # Buổi học
y = [2, 4, 4, 6]        # Bài hoàn thành
n = len(x)

assert n == len(y) and n >= 2

x_mean = sum(x) / n
y_mean = sum(y) / n
sum_x2 = sum((xi - x_mean) ** 2 for xi in x)
sum_y2 = sum((yi - y_mean) ** 2 for yi in y)
sum_xy = sum((xi - x_mean) * (yi - y_mean)
             for xi, yi in zip(x, y))

var_x_sample = sum_x2 / (n - 1)
var_y_sample = sum_y2 / (n - 1)
cov_sample = sum_xy / (n - 1)

if sum_x2 == 0 or sum_y2 == 0:
    raise ValueError("Tương quan Pearson không xác định khi biến hằng.")
corr = sum_xy / sqrt(sum_x2 * sum_y2)

print(f"Mean(X) = {x_mean:.4f}")          # 2.5000
print(f"Mean(Y) = {y_mean:.4f}")          # 4.0000
print(f"Sample Var(X) = {var_x_sample:.4f}")  # 1.6667
print(f"Sample Var(Y) = {var_y_sample:.4f}")  # 2.6667
print(f"Sample Cov(X,Y) = {cov_sample:.4f}")  # 2.0000
print(f"Pearson r = {corr:.4f}")         # 0.9487
```

**Chú ý khi dùng thư viện:** nhiều hàm `numpy.var` và `numpy.cov` có mặc định khác nhau về mẫu số. Hãy đọc tham số như `ddof`, kiểm tra định nghĩa tương ứng và ghi rõ lựa chọn khi báo cáo kết quả. Không trộn phương sai tổng thể với hiệp phương sai mẫu trong công thức tương quan.

## 7. Hiệp phương sai và tương quan trong không gian nhiều đặc trưng

Với vector đặc trưng ngẫu nhiên \(\mathbf{X}=(X_1,\ldots,X_d)^T\), **ma trận hiệp phương sai** là:

\[
\Sigma=\mathbb{E}[(\mathbf{X}-\boldsymbol{\mu})
(\mathbf{X}-\boldsymbol{\mu})^T],
\quad
\Sigma_{ij}=\operatorname{Cov}(X_i,X_j).
\]

Ví dụ chỉ có hai đặc trưng:

\[
\Sigma=
\begin{bmatrix}
\operatorname{Var}(X_1) & \operatorname{Cov}(X_1,X_2)\\
\operatorname{Cov}(X_2,X_1) & \operatorname{Var}(X_2)
\end{bmatrix}.
\]

- Các phần tử **đường chéo** là phương sai từng đặc trưng.
- Các phần tử **ngoài đường chéo** cho biết cách từng cặp đặc trưng cùng biến thiên.
- \(\Sigma\) **đối xứng** và **nửa xác định dương**: với mọi vector \(\mathbf{a}\), \(\mathbf{a}^T\Sigma\mathbf{a}=\operatorname{Var}(\mathbf{a}^T\mathbf{X})\ge0\).

Ma trận hiệp phương sai là đầu vào cốt lõi của **phân tích thành phần chính (PCA)** theo cách xây dựng thông dụng. PCA tìm những hướng có phương sai dữ liệu lớn; vì thế thang đo đặc trưng ảnh hưởng đáng kể đến kết quả. Ma trận tương quan của các đặc trưng đã được chuẩn hóa đưa các biến về cùng thang đo, nhưng không phải lúc nào cũng là lựa chọn đúng: điều đó phụ thuộc ý nghĩa đơn vị và mục đích phân tích.

### Chuẩn hóa z-score

Với đặc trưng có độ lệch chuẩn khác 0, phép chuẩn hóa:

\[
Z=\frac{X-\mu_X}{\sigma_X}
\]

cho kết quả \(\mathbb{E}[Z]=0\), \(\operatorname{Var}(Z)=1\) theo đúng phân phối dùng để tính \(\mu_X,\sigma_X\). Trong pipeline học máy, người ta thường ước lượng trung bình và độ lệch chuẩn **chỉ trên tập huấn luyện**, rồi sử dụng đúng tham số đó cho tập validation, test và dữ liệu suy luận để tránh rò rỉ thông tin.

Đối với một số mô hình nhạy thang đo như k-nearest neighbors, hồi quy có regularization và SVM, chuẩn hóa thường có ích. Các mô hình cây quyết định thông dụng thường ít nhạy với phép đổi thang đo đơn điệu của đặc trưng.

## 8. Giới hạn quan trọng khi diễn giải

### 8.1. Tương quan bằng 0 không có nghĩa độc lập

Cho \(X\) nhận ba giá trị \(-1,0,1\), mỗi giá trị có xác suất \(1/3\), và đặt \(Y=X^2\).

Ta có:

\[
\mathbb{E}[X]=0,\qquad
\mathbb{E}[Y]=\frac{2}{3},\qquad
\mathbb{E}[XY]=\mathbb{E}[X^3]=0,
\]

\[
\operatorname{Cov}(X,Y)=0-\left(0\cdot\frac23\right)=0.
\]

Tuy nhiên, khi biết \(X\) ta xác định **chính xác** \(Y\). Hai biến phụ thuộc hoàn toàn theo quan hệ phi tuyến \(Y=X^2\), dù tương quan Pearson bằng 0. Vì thế khi khám phá dữ liệu, hãy **vẽ scatter plot** hoặc kiểm tra quan hệ phi tuyến thay vì chỉ đọc ma trận tương quan.

### 8.2. Tương quan không chứng minh nhân quả

Số buổi học và số bài hoàn thành có thể cùng tăng vì học viên có nhiều thời gian, khả năng nền tảng tốt hoặc động lực cao. Chưa có bằng chứng rằng buộc mọi học viên học thêm một buổi sẽ khiến họ hoàn thành nhiều bài hơn.

Để đánh giá **tác động của một hành động**, cần một thiết kế nhân quả thích hợp (chẳng hạn thí nghiệm ngẫu nhiên khi khả thi), cùng những giả định được kiểm tra. Hệ số tương quan đơn thuần không giải quyết vấn đề nhiễu.

### 8.3. Ngoại lai, phân nhóm và chọn mẫu có thể đánh lừa

- Một vài điểm ngoại lai có thể thay đổi mạnh \(\bar{x}\), phương sai và Pearson \(r\).
- Tương quan tính chung trên nhiều nhóm có thể khác, thậm chí **đảo dấu**, so với tương quan trong từng nhóm; cần kiểm tra biến gây nhiễu và cấu trúc phân nhóm.
- Các quan sát liên tiếp theo thời gian có thể phụ thuộc nhau; không nên mặc nhiên áp dụng giả định độc lập hay diễn giải tương quan của chuỗi chỉ vì hai biến cùng có xu thế tăng.
- Tương quan ước lượng trên mẫu nhỏ có thể rất không ổn định. Báo cáo nên nêu cỡ mẫu, cách lọc và phương pháp xử lý dữ liệu thiếu, đồng thời dùng khoảng tin cậy nếu phù hợp.

Tương quan cao giữa các đặc trưng đầu vào gợi ý khả năng **đa cộng tuyến** trong hồi quy tuyến tính, có thể khiến ước lượng hệ số riêng lẻ kém ổn định. Nhưng không nên loại biến chỉ vì một ngưỡng tương quan tùy ý: hãy xét mục tiêu dự báo, ý nghĩa của biến, regularization và kết quả kiểm tra trên dữ liệu ngoài mẫu.

## 9. Liên hệ với quy trình học máy cổ điển

Bốn khái niệm này phục vụ những bước khác nhau trong quá trình đưa một vấn đề thực tế về dạng mô hình học máy:

| Giai đoạn | Cách sử dụng | Điều cần tránh |
| --- | --- | --- |
| Xác định bài toán | Kỳ vọng giúp phát biểu giá trị dự báo trung bình hoặc xác suất lớp dương có điều kiện | Nhầm giá trị trung bình với kết quả chắc chắn của từng cá thể |
| Khảo sát dữ liệu | Trung bình, độ lệch chuẩn và bảng tương quan mô tả phân phối/quan hệ sơ bộ | Kết luận nhân quả từ tương quan hoặc bỏ qua scatter plot |
| Xây dựng đặc trưng | Nhận diện biến hằng, thang đo khác nhau và đặc trưng có quan hệ tuyến tính mạnh | Loại biến hữu ích theo một ngưỡng máy móc |
| Huấn luyện | Chuẩn hóa đặc trưng, hiểu ma trận hiệp phương sai và PCA | Fit bước tiền xử lý trên cả train và test |
| Đánh giá | Xem lỗi dự đoán có kỳ vọng hoặc độ phân tán lớn ở nhóm nào | Chỉ nhìn trung bình lỗi và bỏ qua biến thiên, điểm cực đoan |
| Khái quát hóa | So sánh thống kê theo thời gian, nhóm và tập dữ liệu mới | Xem thống kê quá khứ như cam kết cho phân phối tương lai |

Ví dụ, với sai số dự đoán \(E=Y-\hat{Y}\), \(\mathbb{E}[E]\) phản ánh **độ lệch trung bình** và \(\operatorname{Var}(E)\) phản ánh **độ phân tán của sai số** (theo phân phối đang xét):

\[
\mathbb{E}[E^2]=\operatorname{Var}(E)+(\mathbb{E}[E])^2.
\]

Đây là cách hiểu rằng **MSE** gồm phần biến thiên của sai số và bình phương độ lệch trung bình. Không nhầm đồng nhất thức này với phân rã bias–variance của sai số khái quát hóa khi tính cả tính ngẫu nhiên của tập huấn luyện: đó là phân tích có thêm giả định và kỳ vọng tương ứng.

Khi tối ưu mô hình với hàm mất mát \(L(f(X),Y)\), mục tiêu lý tưởng là rủi ro kỳ vọng trên dữ liệu tương lai:

\[
R(f)=\mathbb{E}_{(X,Y)\sim P_{\mathrm{future}}}[L(f(X),Y)].
\]

Vì \(P_{\mathrm{future}}\) chưa biết, ta dùng dữ liệu kiểm tra phù hợp bối cảnh triển khai để **ước lượng** hiệu năng ngoài mẫu. Việc trung bình một hàm mất mát trên tập huấn luyện không đủ để kết luận mô hình khái quát hóa tốt.

## 10. Bài tập tự luyện

**Bài 1 — Tính toán:** Một nhóm thử nghiệm có ba cặp số liệu giả định về số phiên truy cập \(X\) và số lượt hoàn thành nhiệm vụ \(Y\):

| Lần quan sát | 1 | 2 | 3 |
| --- | ---: | ---: | ---: |
| \(X\) | 1 | 2 | 3 |
| \(Y\) | 3 | 2 | 1 |

Hãy tính \(\bar{x}\), \(\bar{y}\), phương sai mẫu \(s_X^2,s_Y^2\), hiệp phương sai mẫu \(s_{XY}\) và Pearson \(r\). Diễn giải dấu tương quan.

**Bài 2 — Suy luận:** Nếu Pearson \(r\) của số lần nhắc học và số bài hoàn thành là \(0{,}9\), có thể khẳng định lời nhắc **gây ra** việc hoàn thành bài hay không? Nêu ít nhất hai lời giải thích hoặc phép kiểm tra cần làm.

**Bài 3 — Thiết kế dữ liệu:** Bạn chuẩn bị dự đoán điểm kiểm tra tuần tới bằng số phiên học gần đây. Nêu một cách gây rò rỉ dữ liệu khi tính trung bình và độ lệch chuẩn của đặc trưng, và cách sửa.

<details>
<summary>Đáp án và gợi ý đối chiếu</summary>

- **Bài 1:** \(\bar{x}=2,\ \bar{y}=2\). Tổng bình phương độ lệch của mỗi biến bằng 2, nên \(s_X^2=s_Y^2=2/(3-1)=1\). Tổng tích độ lệch bằng \(-2\), nên \(s_{XY}=-2/2=-1\), từ đó \(r=-1\). Trong ba quan sát, hai biến có quan hệ tuyến tính ngược chiều chính xác.
- **Bài 2:** Không. Người có động lực học cao có thể vừa tương tác nhiều với lời nhắc vừa hoàn thành nhiều bài; hệ thống cũng có thể gửi nhiều lời nhắc hơn cho người có hoạt động cao. Cần kiểm tra yếu tố nhiễu, quy tắc gửi nhắc và nếu phù hợp thực hiện thí nghiệm có đối chứng để đo tác động.
- **Bài 3:** Rò rỉ xảy ra khi lấy trung bình và độ lệch chuẩn của toàn bộ dữ liệu, gồm cả tập kiểm tra tương lai, trước khi tách tập. Cần chia tập theo thời gian/đơn vị đúng mục tiêu trước; **fit** bộ chuẩn hóa trên train rồi **transform** validation/test với cùng tham số.

</details>

## 11. Bảng kiểm trước khi áp dụng vào dữ liệu thực

- [ ] Đã xác định rõ đơn vị quan sát, biến, đơn vị đo và khoảng thời gian.
- [ ] Đã phân biệt tham số tổng thể với thống kê mẫu, ghi rõ mẫu số \(n\) hay \(n-1\).
- [ ] Đã kiểm tra dữ liệu thiếu, ngoại lai và độ lệch trong cách lấy mẫu.
- [ ] Đã kiểm tra phương sai khác 0 trước khi tính tương quan Pearson hoặc z-score.
- [ ] Đã dùng biểu đồ và hiểu giới hạn tuyến tính của hiệp phương sai, tương quan.
- [ ] Đã tách diễn giải quan hệ dự báo khỏi kết luận nhân quả.
- [ ] Đã bảo đảm phép chuẩn hóa và thống kê tiền xử lý chỉ được fit trên dữ liệu huấn luyện.
- [ ] Đã kiểm tra hiệu năng ngoài mẫu và thay đổi phân phối khi cần khái quát hóa.

**Ghi nhớ:** Kỳ vọng nói về trung bình; phương sai nói về độ phân tán của **một** biến; hiệp phương sai nói về biến thiên chung của **hai** biến; tương quan Pearson chuẩn hóa hiệp phương sai để so sánh **liên hệ tuyến tính** giữa các cặp biến. Cả bốn là công cụ mô tả và dự báo — cách đưa chúng vào quyết định thực tế còn đòi hỏi kiểm chứng trên dữ liệu phù hợp.

