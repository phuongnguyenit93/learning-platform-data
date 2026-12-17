# Mô hình hóa bất định bằng phân phối xác suất trên các biến

Trong mô-đun **AI_MACHINE_LEARNING**, ta chuyển vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện, so sánh mô hình cổ điển và đánh giá khả năng khái quát hóa. Trong các bước đó, dữ liệu thường có nhiễu, kết quả tương lai chưa biết và các quan hệ giữa biến không hoàn toàn chắc chắn. Một cách biểu diễn có hệ thống là **mô hình hóa bất định bằng phân phối xác suất trên các biến**.

Bài thuộc chương **Mô hình xác suất**. Mục tiêu là biết cách xác định biến ngẫu nhiên, chọn phân phối thích hợp, kết nối nhiều biến qua xác suất đồng thời và có điều kiện, cập nhật thông tin khi có bằng chứng, rồi kiểm tra xem xác suất mà mô hình đưa ra có đáng tin để hỗ trợ quyết định hay không.

Các ví dụ trong bài là tình huống và số liệu giả định nhằm minh họa phương pháp.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Xác định **biến ngẫu nhiên**, giá trị quan sát, không gian giá trị và đơn vị đo trong một bài toán thực tế.
2. Phân biệt **phân phối rời rạc** và **phân phối liên tục**, sử dụng PMF, PDF và CDF đúng ý nghĩa.
3. Tính xác suất đồng thời, xác suất biên, xác suất có điều kiện và áp dụng quy tắc Bayes.
4. Chọn và giải thích một số họ phân phối quen thuộc trong mô hình học máy: Bernoulli, categorical, binomial, Poisson, normal và một số phân phối cho biến dương hoặc xác suất.
5. Phân biệt biến động vốn có của hiện tượng với bất định do thiếu dữ liệu hoặc chưa biết tham số.
6. Xây dựng một mô hình xác suất đơn giản, đánh giá calibration, hiểu hạn chế của giả định độc lập và cách dùng phân phối để ra quyết định.

## 2. Từ câu hỏi thực tế đến biến ngẫu nhiên

Xét một dây chuyền kiểm tra sản phẩm. Một sản phẩm có thể lỗi hoặc không, cảm biến phát cảnh báo hoặc không, và thời gian kiểm tra có thể thay đổi giữa các sản phẩm.

Thay vì chỉ ghi một kết luận, ta định nghĩa các biến:

| Biến | Ý nghĩa | Giá trị có thể có | Loại |
|---|---|---|---|
| \(D\) | Sản phẩm có lỗi thật hay không | \(0\): không lỗi; \(1\): lỗi | Nhị phân |
| \(A\) | Cảm biến phát cảnh báo hay không | \(0\): không; \(1\): có | Nhị phân |
| \(T\) | Thời gian kiểm tra một sản phẩm | Số thực không âm, đơn vị giây | Liên tục theo mô hình gần đúng |
| \(K\) | Số sản phẩm lỗi trong một lô | \(0,1,\ldots,n\) | Đếm, rời rạc |
| \(C\) | Loại lỗi nếu có | Ví dụ: bề mặt, kích thước, điện | Phân loại nhiều giá trị |

**Biến ngẫu nhiên** là một hàm gán giá trị cho mỗi kết quả có thể của một phép thử hoặc hiện tượng chưa biết trước. Ký hiệu chữ hoa \(X\) cho biến và chữ thường \(x\) cho một giá trị cụ thể của biến. Ví dụ, \(D\) là biến ngẫu nhiên, còn \(D=1\) là sự kiện một sản phẩm bị lỗi.

Một mô hình xác suất phải trả lời đồng thời:

- **Biến đại diện cho điều gì?** Lỗi sản phẩm, thời gian chờ, nhu cầu tuần tới hay điểm số của khách hàng?
- **Miền giá trị và đơn vị là gì?** Nhị phân, loại rời rạc, số nguyên không âm, số thực dương hay số thực bất kỳ?
- **Xác suất đang có điều kiện theo thông tin nào?** Chẳng hạn \(P(D=1\mid A=1)\) khác \(P(D=1)\).
- **Thông tin được biết vào thời điểm nào?** Không được sử dụng dữ liệu xuất hiện sau khi phải đưa ra dự đoán.
- **Quyết định nào dùng phân phối ấy?** Ưu tiên kiểm tra, đặt hàng tồn kho, cảnh báo hay đo độ rủi ro?

Việc ghi rõ định nghĩa nhãn, mốc thời gian và đơn vị là một phần của **mô hình hóa bài toán**, không phải chi tiết chỉ xử lý sau khi huấn luyện.

### Kết quả của mô hình không nhất thiết là một con số duy nhất

Câu trả lời dạng điểm: “Thời gian kiểm tra dự kiến là 20 giây.”

Câu trả lời có bất định: “Thời gian kiểm tra được mô hình bằng một phân phối có trung bình 20 giây, độ lệch chuẩn 2 giây; theo các giả định đang dùng, xác suất vượt 23 giây khoảng 6,68%.”

Phân phối cung cấp thêm thông tin về **độ phân tán và các trường hợp hiếm**. Tuy nhiên, việc phân phối đó có khớp thực tế hay không phải được kiểm tra bằng dữ liệu.

## 3. Nền tảng xác suất: biến cố và phân phối

Cho không gian mẫu \(\Omega\) gồm các kết quả có thể xảy ra. Một **biến cố** \(B\subseteq\Omega\) là tập kết quả có cùng một thuộc tính, chẳng hạn “sản phẩm bị lỗi”. Xác suất \(P(B)\) thỏa:

\[
0\le P(B)\le1,\qquad P(\Omega)=1.
\]

Với các biến cố rời nhau \(B_1,B_2,\ldots\), xác suất hợp bằng tổng xác suất của từng biến cố.

Phân phối xác suất là quy tắc gán xác suất cho những vùng hoặc tập giá trị của một biến ngẫu nhiên.

### 3.1. Biến rời rạc: hàm khối xác suất (PMF)

Với biến rời rạc \(X\), **probability mass function** là:

\[
p_X(x)=P(X=x),\qquad
p_X(x)\ge0,\qquad
\sum_{x\in\mathcal X}p_X(x)=1.
\]

Ví dụ với \(D\) là biến lỗi nhị phân, giả sử:

\[
P(D=1)=0{,}02,\qquad P(D=0)=0{,}98.
\]

Bảng PMF đầy đủ:

| \(d\) | \(0\) (không lỗi) | \(1\) (lỗi) |
|---|---:|---:|
| \(p_D(d)\) | 0,98 | 0,02 |

Ta có thể hỏi trực tiếp xác suất tại một giá trị, chẳng hạn \(P(D=1)=0{,}02\).

### 3.2. Biến liên tục: hàm mật độ (PDF)

Với biến liên tục \(T\), **probability density function** \(f_T(t)\) được dùng để tính xác suất trên một khoảng:

\[
f_T(t)\ge0,\qquad
\int_{-\infty}^{+\infty}f_T(t)\,dt=1,
\]

\[
P(a<T\le b)=\int_a^b f_T(t)\,dt.
\]

**Mật độ tại một điểm không phải là xác suất tại điểm đó.** Với biến liên tục có mật độ, \(P(T=t)=0\) cho mọi giá trị đơn lẻ \(t\), dù \(f_T(t)\) có thể lớn hơn 1 nếu đơn vị đo và độ phân tán phù hợp.

Ví dụ: phân phối đều trên khoảng \([0,0{,}5]\) có mật độ bằng \(2\) trên khoảng đó. Xác suất \(P(0{,}1\le T\le0{,}2)=2\cdot0{,}1=0{,}2\), chứ không phải “xác suất 2”.

### 3.3. Hàm phân phối tích lũy (CDF)

Với cả biến rời rạc lẫn liên tục:

\[
F_X(x)=P(X\le x).
\]

Các CDF không giảm, có giá trị trong \([0,1]\). Ta tính xác suất một khoảng thông qua hiệu:

\[
P(a<X\le b)=F_X(b)-F_X(a).
\]

**Phân vị** mức \(q\) thường được định nghĩa là \(Q(q)=\inf\{x:F_X(x)\ge q\}\). Ví dụ, phân vị 95% của thời gian xử lý là một mốc \(t\) sao cho xác suất xử lý không quá \(t\) đạt ít nhất 95% theo mô hình. Phân vị có ích hơn số trung bình khi phải cam kết mức phục vụ hoặc dự trữ năng lực.

## 4. Những họ phân phối thường gặp

Lựa chọn phân phối phải dựa trên **miền giá trị**, cách dữ liệu được tạo ra và mục tiêu dự đoán. Không chọn phân phối chỉ vì tên quen thuộc.

| Phân phối | Loại biến, tham số | Trường hợp minh họa | Lưu ý |
|---|---|---|---|
| **Bernoulli** | \(X\in\{0,1\}\), \(p\) | Một giao dịch có gian lận hay không | Mô hình **một** kết quả nhị phân |
| **Categorical** | \(X\in\{1,\ldots,K\}\), \(\pi_1,\ldots,\pi_K\) | Loại lỗi A/B/C | Mọi \(\pi_k\ge0\), tổng bằng 1 |
| **Binomial** | \(K\in\{0,\ldots,n\}\), \(n,p\) | Số lỗi trong \(n\) sản phẩm | Giả định \(n\) thử Bernoulli độc lập, cùng \(p\) |
| **Poisson** | \(K\in\{0,1,\ldots\}\), \(\lambda>0\) | Số yêu cầu mỗi phút | Số đếm theo một khoảng; có giả định về cơ chế phát sinh |
| **Normal (Gaussian)** | \(X\in\mathbb R\), \(\mu,\sigma>0\) | Sai số đo quanh mức chuẩn | Có thể sinh số âm; không phù hợp mọi biến không âm |
| **Exponential** | \(T\ge0\), tốc độ \(\lambda>0\) | Thời gian chờ đến sự kiện tiếp theo | Mô hình thời gian chờ không nhớ, chỉ phù hợp trong một số cơ chế |
| **Beta** | \(p\in(0,1)\), \(\alpha,\beta>0\) | Bất định về một tỷ lệ lỗi chưa biết | Phân phối trên **tham số xác suất**, không trực tiếp trên nhãn 0/1 |

Một số công thức cơ bản:

**Bernoulli:**

\[
P(X=x)=p^x(1-p)^{1-x},\quad x\in\{0,1\},
\]
\[
E[X]=p,\qquad \operatorname{Var}(X)=p(1-p).
\]

**Binomial:**

\[
P(K=k)=\binom nkp^k(1-p)^{n-k},\quad k=0,\ldots,n.
\]

**Poisson:**

\[
P(K=k)=\frac{e^{-\lambda}\lambda^k}{k!},\quad k=0,1,\ldots,\qquad
E[K]=\operatorname{Var}(K)=\lambda.
\]

**Normal:**

\[
f_X(x)=\frac{1}{\sigma\sqrt{2\pi}}\exp\!\left(
-\frac{(x-\mu)^2}{2\sigma^2}
\right),\quad X\sim\mathcal N(\mu,\sigma^2).
\]

**Exponential:**

\[
f_T(t)=\lambda e^{-\lambda t},\quad t\ge0,\qquad E[T]=\frac1\lambda.
\]

Đặc biệt, tham số thứ hai của ký hiệu \(\mathcal N(\mu,\sigma^2)\) là **phương sai** \(\sigma^2\), không phải độ lệch chuẩn \(\sigma\).

### Ví dụ chọn họ phân phối

Nếu hỏi **một sản phẩm có lỗi hay không**, chọn Bernoulli làm mô hình bắt đầu hợp lý. Nếu hỏi **số sản phẩm lỗi trong 100 sản phẩm**, có thể bắt đầu với Binomial nhưng phải xem giả định các sản phẩm độc lập, cùng xác suất lỗi có hợp lý không: các lỗi trong cùng lô có thể cùng chịu ảnh hưởng của một máy hoặc một ca sản xuất.

Nếu hỏi **số cuộc gọi đến trong một phút**, Poisson là mô hình nền thường dùng khi tốc độ đến ổn định và sự kiện có cơ chế phù hợp. Nếu quan sát thấy phương sai lớn hơn trung bình nhiều lần hoặc lượng cuộc gọi biến động theo giờ, mô hình Poisson với \(\lambda\) cố định có thể không đủ.

Nếu đo **nhiệt độ hoặc sai số đo** quanh một mức, Normal có thể phù hợp trong miền thực tế, nhưng cần kiểm tra histogram, đuôi phân phối và trường hợp bất thường. Dùng Normal cho số lần phát sinh sự kiện hoặc thời gian chờ không âm có thể tạo ra kết quả âm vô nghĩa.

## 5. Trung bình, phương sai và rủi ro ở đuôi phân phối

Phân phối chứa nhiều thông tin hơn một điểm dự đoán. Các đại lượng thường dùng:

**Kỳ vọng:**

\[
E[X]=\sum_x x\,p_X(x)\quad\text{(rời rạc)},
\qquad
E[X]=\int x f_X(x)\,dx\quad\text{(liên tục)},
\]

khi các biểu thức tương ứng tồn tại.

**Phương sai:**

\[
\operatorname{Var}(X)=E[(X-E[X])^2],\qquad
\operatorname{SD}(X)=\sqrt{\operatorname{Var}(X)}.
\]

**Hiệp phương sai:**

\[
\operatorname{Cov}(X,Y)=E[(X-E[X])(Y-E[Y])].
\]

Hiệp phương sai đo mức biến thiên tuyến tính cùng nhau khi các kỳ vọng liên quan tồn tại. **Không tương quan** (\(\operatorname{Cov}(X,Y)=0\)) không đồng nghĩa hai biến độc lập, trừ một số trường hợp có giả định bổ sung, chẳng hạn một cặp biến cùng tuân theo phân phối chuẩn hai chiều.

Kỳ vọng có thể che rủi ro: hai cách vận hành đều mất trung bình 100.000 VND mỗi ngày, nhưng một cách luôn mất gần mức đó, còn cách kia có những ngày tổn thất rất lớn. Khi hậu quả cực đoan quan trọng, phải xem thêm **phân vị, xác suất vượt ngưỡng, khoảng dự đoán và hình dạng đuôi**.

Ví dụ giả định \(T\sim\mathcal N(20,2^2)\), đơn vị giây. Thời gian kiểm tra trung bình là 20 giây và độ lệch chuẩn là 2 giây. Xác suất vượt 23 giây:

\[
P(T>23)=P\!\left(Z>\frac{23-20}{2}\right)
=P(Z>1{,}5)\approx0{,}0668,
\]

với \(Z\sim\mathcal N(0,1)\). Đây là kết quả **dưới giả định Normal**; không nên coi 6,68% là tần suất thực tế nếu chưa kiểm chứng.

## 6. Phân phối đồng thời: mô hình hóa nhiều biến liên quan

Một hiện tượng thực tế hiếm khi chỉ phụ thuộc vào một biến. Ví dụ, trời mưa có thể liên quan đến giao hàng trễ.

Định nghĩa:

- \(R=1\): có mưa; \(R=0\): không mưa.
- \(L=1\): giao hàng trễ; \(L=0\): không trễ.

Giả sử mô hình có **bảng phân phối đồng thời** \(P(R=r,L=l)\):

| | \(L=1\): trễ | \(L=0\): không trễ | Tổng theo hàng |
|---|---:|---:|---:|
| \(R=1\): mưa | 0,12 | 0,08 | 0,20 |
| \(R=0\): không mưa | 0,16 | 0,64 | 0,80 |
| Tổng theo cột | 0,28 | 0,72 | **1,00** |

Mỗi ô là xác suất **hai sự kiện cùng xảy ra**, ví dụ:

\[
P(R=1,L=1)=0{,}12.
\]

### 6.1. Phân phối biên (marginal)

Muốn biết \(P(L=1)\), ta cộng qua mọi giá trị của \(R\):

\[
P(L=1)=\sum_r P(R=r,L=1)=0{,}12+0{,}16=0{,}28.
\]

Tương tự \(P(R=1)=0{,}20\). Đây là thao tác **lấy biên** (*marginalization*), thường dùng để loại bỏ biến chưa quan sát hoặc biến không phải đầu ra cần quan tâm.

Với biến liên tục \(X,Y\) có mật độ đồng thời \(f_{X,Y}(x,y)\), lấy biên bằng tích phân:

\[
f_X(x)=\int_{-\infty}^{+\infty}f_{X,Y}(x,y)\,dy.
\]

### 6.2. Phân phối có điều kiện (conditional)

Trong những ngày mưa, xác suất giao hàng trễ là:

\[
P(L=1\mid R=1)
=\frac{P(L=1,R=1)}{P(R=1)}
=\frac{0{,}12}{0{,}20}
=0{,}60.
\]

Ngày không mưa:

\[
P(L=1\mid R=0)=\frac{0{,}16}{0{,}80}=0{,}20.
\]

Phân phối có điều kiện giúp mô tả kết quả khi **đã biết** thông tin về biến khác, chẳng hạn \(P(\text{trễ}\mid\text{mưa},\text{tuyến đường},\text{giờ giao})\).

### 6.3. Quy tắc tích và tính độc lập

Với \(P(Y=y)>0\):

\[
P(X=x,Y=y)=P(X=x\mid Y=y)P(Y=y).
\]

Hai biến \(X,Y\) **độc lập** nếu với mọi cặp giá trị hợp lệ:

\[
P(X=x,Y=y)=P(X=x)P(Y=y).
\]

Trong bảng ví dụ:

\[
P(R=1,L=1)=0{,}12\ne 0{,}20\cdot0{,}28=0{,}056.
\]

Vì vậy, \(R\) và \(L\) **không độc lập** theo phân phối đã cho. Tuy nhiên, kết quả này mới thể hiện **sự phụ thuộc thống kê**; không tự chứng minh việc mưa gây trễ nếu chưa xem xét tuyến đường, thời gian, mùa vụ và những biến liên quan khác.

### 6.4. Phân tích thành nhiều phân phối nhỏ

Với ba biến \(X_1,X_2,Y\), quy tắc chuỗi luôn cho:

\[
P(X_1,X_2,Y)
=P(Y\mid X_1,X_2)\,P(X_2\mid X_1)\,P(X_1),
\]

ở những nơi các xác suất có điều kiện được xác định.

Một cách phân tích khác là:

\[
P(Y,X_1,X_2)
=P(Y)\,P(X_1\mid Y)\,P(X_2\mid X_1,Y).
\]

Nếu **giả định** \(X_2\) độc lập có điều kiện với \(X_1\) khi biết \(Y\), ta có:

\[
P(Y,X_1,X_2)=P(Y)\,P(X_1\mid Y)\,P(X_2\mid Y).
\]

Đây là kiểu giả định nền tảng của **Naive Bayes**. Nó giúp giảm lượng tham số cần ước lượng, nhưng cần kiểm tra vì đặc trưng thực tế có thể phụ thuộc nhau ngay trong cùng một lớp.

Một sơ đồ phụ thuộc minh họa:

```mermaid
flowchart TD
    Y[Trạng thái lỗi D] --> A[Cảnh báo A]
    Y --> X[Đặc trưng cảm biến X]
```

Sơ đồ biểu thị một **giả định mô hình hóa** rằng \(A\) và \(X\) có thể độc lập có điều kiện khi đã biết \(D\). Không nên tự hiểu các mũi tên là quan hệ nhân quả đã được chứng minh chỉ nhờ dữ liệu quan sát.

## 7. Định lý Bayes: cập nhật bất định khi có bằng chứng

Nếu có bằng chứng \(A\) và muốn suy luận trạng thái \(D\), dùng:

\[
P(D\mid A)=\frac{P(A\mid D)P(D)}{P(A)},\qquad P(A)>0.
\]

Ba thành phần thường được gọi là:

- **Prior (xác suất tiên nghiệm)** \(P(D)\): mức tin tưởng trước khi biết \(A\).
- **Likelihood (khả năng sinh bằng chứng)** \(P(A\mid D)\): xác suất thấy bằng chứng khi \(D\) đúng.
- **Posterior (xác suất hậu nghiệm)** \(P(D\mid A)\): mức tin tưởng sau khi tính đến bằng chứng.

Mẫu số \(P(A)\) là xác suất của bằng chứng, dùng để chuẩn hóa kết quả. Nó được tính bằng **quy tắc xác suất toàn phần**.

### Ví dụ đầy đủ: cảm biến phát hiện sản phẩm lỗi

Giả sử các đại lượng được ước lượng cho một quần thể sản phẩm cụ thể:

\[
P(D=1)=0{,}02,\quad P(D=0)=0{,}98,
\]

\[
P(A=1\mid D=1)=0{,}90,\qquad
P(A=1\mid D=0)=0{,}05.
\]

Ý nghĩa: 2% sản phẩm thật sự lỗi; cảm biến cảnh báo đúng 90% số sản phẩm lỗi; trong số sản phẩm không lỗi, 5% bị cảnh báo nhầm.

**Bước 1 – Xác suất nhận cảnh báo:**

\[
\begin{aligned}
P(A=1)
&=P(A=1\mid D=1)P(D=1)\\
&\quad +P(A=1\mid D=0)P(D=0)\\
&=0{,}90\cdot0{,}02+0{,}05\cdot0{,}98\\
&=0{,}018+0{,}049=0{,}067.
\end{aligned}
\]

Chỉ 6,7% sản phẩm dự kiến phát cảnh báo.

**Bước 2 – Xác suất lỗi khi đã có cảnh báo:**

\[
P(D=1\mid A=1)
=\frac{0{,}90\cdot0{,}02}{0{,}067}
=\frac{0{,}018}{0{,}067}
\approx0{,}2687.
\]

Tức là **khoảng 26,87%** sản phẩm bị cảnh báo thật sự lỗi, theo giả định đã cho. Dù cảm biến phát hiện 90% lỗi, không được diễn giải rằng “90% cảnh báo là lỗi thật”. Lý do là lớp lỗi hiếm và cảnh báo nhầm trên lớp không lỗi có thể chiếm số lượng lớn.

**Bước 3 – Xác suất lỗi khi không có cảnh báo:**

\[
P(D=1\mid A=0)
=\frac{(1-0{,}90)\cdot0{,}02}
{(1-0{,}90)\cdot0{,}02+(1-0{,}05)\cdot0{,}98}
=\frac{0{,}002}{0{,}933}
\approx0{,}00214.
\]

Tương đương khoảng **0,214%** sản phẩm không bị cảnh báo vẫn có lỗi.

Có thể diễn giải bằng tần suất kỳ vọng trong 10.000 sản phẩm:

| Nhóm thực tế | Có cảnh báo \(A=1\) | Không cảnh báo \(A=0\) | Tổng |
|---|---:|---:|---:|
| Lỗi \(D=1\) | 180 | 20 | 200 |
| Không lỗi \(D=0\) | 490 | 9.310 | 9.800 |
| Tổng | **670** | **9.330** | **10.000** |

Các con số là **kỳ vọng minh họa** từ xác suất, không phải kết quả đã quan sát trên một lô hàng cụ thể.

**Bài học về tỷ lệ nền:** \(P(D\mid A)\) phụ thuộc cả độ nhạy của cảm biến lẫn tỷ lệ lỗi \(P(D)\). Nếu tỷ lệ lỗi thay đổi theo mùa, nhà cung cấp hoặc dây chuyền, độ đáng tin của cảnh báo cũng có thể thay đổi. Khi đánh giá mô hình học máy, không nên suy từ độ nhạy riêng lẻ ra xác suất lỗi sau cảnh báo.

## 8. Hai loại bất định cần phân biệt

Không phải mọi bất định đều có cùng nguyên nhân hoặc cùng cách giảm.

| Loại | Ý nghĩa | Ví dụ | Hướng xử lý |
|---|---|---|---|
| **Aleatoric – bất định ngẫu nhiên vốn có** | Kết quả biến động ngay cả khi đã biết đầy đủ các đặc trưng có thể quan sát và mô hình hóa | Thời gian kiểm tra có dao động tự nhiên; cảm biến có nhiễu | Dự báo bằng phân phối, dự đoán khoảng, tăng chất lượng đo; không giả định sẽ biến mất hoàn toàn |
| **Epistemic – bất định do thiếu hiểu biết** | Chưa biết chính xác mô hình, tham số hoặc quan hệ vì thiếu dữ liệu/thông tin | Chỉ quan sát 20 sản phẩm, chưa chắc tỷ lệ lỗi thật là 2% | Thu thập thêm dữ liệu phù hợp, kiểm tra mô hình, đánh giá độ nhạy, xem xét suy luận Bayesian |

Trong thực tế, hai loại bất định có thể trộn lẫn, và ranh giới phụ thuộc vào những biến nào ta đã quan sát được. Nếu đo thêm đặc trưng hữu ích, một phần biến động từng được xem là “khó giải thích” có thể dự đoán được.

### Phân phối của dữ liệu khác phân phối của tham số

Giả sử mỗi sản phẩm có trạng thái:

\[
D_i\mid p\sim \operatorname{Bernoulli}(p).
\]

Ở đây \(D_i\) nhận giá trị \(0\) hoặc \(1\). Trong khi đó \(p\) là **tỷ lệ lỗi chưa biết**. Nếu dùng mô hình Bayesian, ta có thể biểu diễn mức chưa chắc chắn về \(p\) bằng:

\[
p\sim\operatorname{Beta}(\alpha,\beta),\qquad \alpha,\beta>0.
\]

Với giả định các \(D_i\) độc lập có điều kiện theo cùng \(p\), nếu quan sát \(s\) sản phẩm lỗi trong \(n\) sản phẩm, posterior là:

\[
p\mid D_{1:n}
\sim\operatorname{Beta}(\alpha+s,\,\beta+n-s).
\]

Ví dụ giả định prior \(\operatorname{Beta}(1,1)\), và dữ liệu mới có \(s=2\) lỗi trong \(n=20\) sản phẩm. Posterior là \(\operatorname{Beta}(3,19)\), có trung bình:

\[
E[p\mid D_{1:n}]=\frac{3}{3+19}=\frac3{22}\approx0{,}1364.
\]

Trung bình posterior 13,64% khác tần suất quan sát \(2/20=10\%\) vì prior tác động lên ước lượng khi mẫu nhỏ. Đây là **giả định minh họa**, không phải khuyến nghị một prior dùng trong mọi dây chuyền. Nếu dữ liệu tăng lên, ảnh hưởng của prior thường giảm theo những điều kiện mô hình thích hợp.

Bất định về **tham số** và biến động của **sản phẩm mới** cần được kết hợp khi dự báo: muốn dự báo \(D_{\text{mới}}\), ta tích phân qua các giá trị \(p\) còn chưa chắc chắn. Với mô hình Beta–Bernoulli nêu trên:

\[
P(D_{\text{mới}}=1\mid D_{1:n})
=\int_0^1 p\,p(p\mid D_{1:n})\,dp
=\frac{\alpha+s}{\alpha+\beta+n}.
\]

## 9. Từ phân phối đến mô hình học máy và quyết định

Mô hình xác suất trong học máy có thể tập trung vào hai cách nhìn chính:

- **Mô hình tạo sinh (generative)**: mô hình hóa phân phối đồng thời \(P(X,Y)\), thường phân tích thành \(P(Y)P(X\mid Y)\). Ví dụ cơ bản: Naive Bayes.
- **Mô hình phân biệt (discriminative)**: trực tiếp mô hình hóa \(P(Y\mid X)\) hoặc một ranh giới quyết định. Ví dụ hồi quy logistic có thể xuất ra xác suất có điều kiện nếu mô hình và hiệu chỉnh phù hợp.

Ở đây \(X\) là đặc trưng, \(Y\) là mục tiêu. Cả hai kiểu mô hình đều có thể đưa ra dự đoán sai nếu dữ liệu train không đại diện, giả định không phù hợp hoặc có rò rỉ thông tin.

### 9.1. Dự đoán xác suất không đồng nghĩa hành động

Một mô hình dự đoán \(P(Y=1\mid X=x)=0{,}20\) nghĩa là, **theo mô hình và thông tin đang xét**, xác suất lớp dương là 20%. Quyết định cảnh báo hay bỏ qua còn phụ thuộc hậu quả của từng hành động.

Ký hiệu \(a\) là hành động, \(L(a,y)\) là chi phí khi thực hiện \(a\) và kết quả thật là \(y\). Quy tắc quyết định theo chi phí kỳ vọng:

\[
a^*(x)=\arg\min_a E[L(a,Y)\mid X=x].
\]

Với hai hành động, nếu **không cảnh báo khi lỗi** có chi phí \(C_{\mathrm{FN}}\), **cảnh báo nhầm** có chi phí \(C_{\mathrm{FP}}\), còn hai kết quả đúng có chi phí 0, ta cảnh báo khi:

\[
(1-p)C_{\mathrm{FP}}<pC_{\mathrm{FN}},
\quad p=P(Y=1\mid X=x),
\]

tương đương:

\[
p>\frac{C_{\mathrm{FP}}}{C_{\mathrm{FP}}+C_{\mathrm{FN}}}.
\]

Nếu chi phí bỏ sót cao hơn nhiều chi phí cảnh báo nhầm, ngưỡng hành động tối ưu trong mô hình giả định này có thể thấp hơn 0,5. Công thức không tự giải quyết các hạn chế như ngân sách kiểm tra, rủi ro đặc biệt nghiêm trọng hay điểm xác suất chưa được hiệu chỉnh.

### 9.2. Ước lượng tham số từ dữ liệu

Giả sử quan sát \(n\) nhãn nhị phân \(d_1,\ldots,d_n\) và giả định chúng độc lập, cùng tham số \(p\). **Hàm hợp lý** của Bernoulli là:

\[
\mathcal L(p;d_{1:n})
=\prod_{i=1}^{n}p^{d_i}(1-p)^{1-d_i}.
\]

Tối đa hóa hàm này cho ước lượng **maximum likelihood (MLE)**:

\[
\hat p=\frac{1}{n}\sum_{i=1}^{n}d_i.
\]

Ví dụ 2 lỗi trong 20 sản phẩm cho \(\hat p=0{,}10\). Nhưng không nên suy rằng tỷ lệ lỗi thật **chắc chắn** bằng 10%; số mẫu ít dẫn đến bất định trong ước lượng, và mẫu có thể không đại diện cho quá trình hoạt động sau này.

Khi số quan sát lớn, tích nhiều xác suất nhỏ có thể **tràn xuống 0** trên máy. Thực hành thường tối đa hóa **log-likelihood**:

\[
\ell(p)=\sum_{i=1}^n
\left[d_i\log p+(1-d_i)\log(1-p)\right],
\]

với quy ước xử lý biên \(p=0,1\) cẩn thận. Đây cũng là nền tảng của các hàm mất mát log loss/cross-entropy trong phân loại xác suất. Tối đa hóa likelihood trên train không bảo đảm dự báo tốt trên dữ liệu mới; vẫn cần kiểm tra khả năng khái quát hóa.

### 9.3. Dữ liệu, đặc trưng và cấu trúc điều kiện

Một quy trình điển hình:

```mermaid
flowchart TD
    A[Định nghĩa biến mục tiêu Y] --> B[Chọn đặc trưng X có sẵn khi dự đoán]
    B --> C[Giả định và ước lượng phân phối]
    C --> D[Dự đoán P(Y cho trước X)]
    D --> E[Hiệu chỉnh và kiểm định trên dữ liệu độc lập]
    E --> F[Chọn hành động theo lợi ích và rủi ro]
    F --> G[Theo dõi drift và cập nhật]
```

Trong bài toán học máy, cần tách tập **train**, **validation** và **test** hợp lý. Những phép biến đổi dữ liệu (điền giá trị thiếu, chuẩn hóa, chọn đặc trưng, chọn ngưỡng, hiệu chỉnh xác suất) phải được học trên phần dữ liệu được phép trước khi đánh giá trên test độc lập. Nếu dự đoán tương lai, cách chia theo thời gian thường phản ánh vận hành tốt hơn chia ngẫu nhiên.

## 10. Làm sao biết phân phối dự đoán đáng tin?

Một mô hình luôn xuất ra xác suất không đồng nghĩa rằng các xác suất ấy đúng với tần suất thực tế. Cần kiểm tra **độ phù hợp phân phối**, **calibration** và **chất lượng dự đoán trên dữ liệu mới**.

### 10.1. Calibration cho biến nhị phân

Ví dụ, trong một nhóm sản phẩm mà mô hình dự báo xác suất lỗi xấp xỉ 20%, nếu mô hình được hiệu chỉnh tốt thì về lâu dài, tỷ lệ lỗi quan sát trong nhóm tương tự nên gần 20%.

Có thể chia dự đoán thành các khoảng xác suất và so sánh **xác suất trung bình** với **tần suất thực tế** theo từng khoảng. Các khoảng ít mẫu cần được diễn giải thận trọng vì sai số thống kê lớn.

**Brier score** cho nhãn \(y_i\in\{0,1\}\) và dự đoán \(p_i\in[0,1]\):

\[
\operatorname{Brier}
=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)^2.
\]

Với bài toán nhị phân, Brier score càng nhỏ càng tốt. **Log loss** là:

\[
\operatorname{LogLoss}
=-\frac1n\sum_{i=1}^n
\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right].
\]

Log loss phạt mạnh dự đoán cực kỳ tự tin nhưng sai; trong phần mềm cần dùng công thức số ổn định, xử lý \(p_i\) sát 0 hoặc 1. Các thước đo này đánh giá xác suất dưới những khía cạnh khác nhau; **chỉ một metric không chứng minh calibration hoàn hảo**.

### 10.2. Kiểm tra dự đoán liên tục

Với biến liên tục, có thể kiểm tra:

- Dữ liệu thật có rơi trong **khoảng dự đoán 90%** xấp xỉ 90% số lần trên các trường hợp tương đương hay không?
- Sai số có lớn bất thường ở một nhóm, một thời điểm hoặc một vùng giá trị không?
- Phân phối dự đoán có tái hiện được số liệu đuôi, các lần vượt ngưỡng và mức phân tán hay không?
- Điểm số xác suất như **negative log-likelihood** hoặc **CRPS** có phù hợp với mục tiêu đánh giá và giả định không?

**Khoảng dự đoán** của một quan sát tương lai khác **khoảng tin cậy của tham số** và khác **khoảng tin cậy/có xác suất hậu nghiệm cho giá trị trung bình**. Khoảng dự đoán thường cần phản ánh cả biến động của quan sát mới và bất định do ước lượng mô hình.

### 10.3. Phân phối thay đổi theo môi trường

Ví dụ tỷ lệ lỗi \(P(D=1)\) tăng từ 2% lên 8% sau khi đổi nguyên liệu. Xác suất \(P(D=1\mid A=1)\) có thể đổi ngay cả khi độ nhạy và tỷ lệ cảnh báo nhầm của cảm biến được giữ nguyên. Khi có **distribution shift**, một mô hình đã hiệu chỉnh tốt trước đây có thể trở nên thiếu chính xác.

Theo dõi phân phối đầu vào \(P(X)\), tỷ lệ lớp \(P(Y)\), mối liên hệ \(P(Y\mid X)\), calibration, khả năng xử lý và độ trễ có nhãn để phát hiện vấn đề. Chỉ dựa vào accuracy trên dữ liệu cũ không đủ để chứng minh chất lượng xác suất trong vận hành.

## 11. Ví dụ mã Python: tính xác suất và kiểm tra đơn giản

Ví dụ sau chỉ dùng thư viện chuẩn Python. Nó tính hậu nghiệm lỗi sau tín hiệu cảnh báo, xác suất đuôi của phân phối Normal, và Brier score trên một tập dự đoán nhỏ. Dữ liệu được đặt cố định để người học dễ đối chiếu; đây **không phải bài đánh giá mô hình trên dữ liệu thật**.

```python
import math


def posterior_after_alert(prior_defect, sensitivity, false_positive_rate):
    values = (prior_defect, sensitivity, false_positive_rate)
    if not all(0.0 <= value <= 1.0 for value in values):
        raise ValueError("Cac xac suat phai nam trong [0, 1]")

    p_alert = (
        sensitivity * prior_defect
        + false_positive_rate * (1.0 - prior_defect)
    )
    if p_alert == 0.0:
        raise ValueError("Su kien can dieu kien co xac suat bang 0")

    return {
        "p_alert": p_alert,
        "p_defect_given_alert": sensitivity * prior_defect / p_alert,
    }


def posterior_after_no_alert(prior_defect, sensitivity, false_positive_rate):
    p_no_alert = (
        (1.0 - sensitivity) * prior_defect
        + (1.0 - false_positive_rate) * (1.0 - prior_defect)
    )
    if p_no_alert == 0.0:
        raise ValueError("Su kien can dieu kien co xac suat bang 0")
    return (1.0 - sensitivity) * prior_defect / p_no_alert


def normal_upper_tail(threshold, mean, standard_deviation):
    if standard_deviation <= 0.0:
        raise ValueError("Do lech chuan phai duong")
    z = (threshold - mean) / standard_deviation
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def brier_score(y_true, p_pred):
    if len(y_true) != len(p_pred) or len(y_true) == 0:
        raise ValueError("Hai danh sach phai cung do dai va khong rong")
    if not all(y in (0, 1) for y in y_true):
        raise ValueError("Nhan phai bang 0 hoac 1")
    if not all(0.0 <= p <= 1.0 for p in p_pred):
        raise ValueError("Xac suat du doan phai nam trong [0, 1]")
    return sum((p - y) ** 2 for y, p in zip(y_true, p_pred)) / len(y_true)


result = posterior_after_alert(
    prior_defect=0.02,
    sensitivity=0.90,
    false_positive_rate=0.05,
)
print(result)
# {'p_alert': 0.067, 'p_defect_given_alert': 0.2686567...}

print(posterior_after_no_alert(0.02, 0.90, 0.05))
# 0.00214362...

print(normal_upper_tail(threshold=23.0, mean=20.0, standard_deviation=2.0))
# 0.0668072...

print(brier_score(
    y_true=[0, 1, 0, 0],
    p_pred=[0.2, 0.8, 0.7, 0.1],
))
# 0.145
```

Trong mô hình thực tế, điều quan trọng hơn việc chạy đúng đoạn mã là kiểm tra **dữ liệu từ đâu đến**, giả định nào cho phép dùng phân phối đó, **các tham số có đổi theo thời gian không** và dự đoán có được xác nhận trên tập dữ liệu độc lập hay không.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mật độ \(f(x)=2\) nghĩa là xác suất 200%.” | PDF là mật độ theo đơn vị của \(x\); xác suất là **diện tích dưới đường mật độ** trên một khoảng. |
| “Cảm biến có recall 90% nên 90% cảnh báo là lỗi thật.” | \(P(A=1\mid D=1)\) khác \(P(D=1\mid A=1)\); phải kết hợp prior và tỷ lệ cảnh báo nhầm. |
| “Hai biến không tương quan thì độc lập.” | Không tương quan chỉ loại bỏ quan hệ tuyến tính theo hiệp phương sai, không đủ chứng minh độc lập tổng quát. |
| “Có xác suất 20% thì chắc chắn 20% sản phẩm trong bất kỳ nhóm nhỏ nào cũng lỗi.” | 20% là mô tả tần suất kỳ vọng hoặc mức tin tưởng dưới mô hình; nhóm nhỏ vẫn biến động và mô hình có thể sai. |
| “Dùng Normal cho mọi dữ liệu liên tục.” | Phải đối chiếu miền giá trị, hình dạng và đuôi; nhiều biến không âm hoặc lệch phải cần mô hình khác. |
| “Thêm dữ liệu sẽ làm hết bất định.” | Nhiều dữ liệu thường giảm bất định về tham số, nhưng không xóa hoàn toàn biến động ngẫu nhiên vốn có. |
| “Mô hình đã khớp train thì xác suất dự báo đáng tin.” | Cần test độc lập, calibration, kiểm tra drift và sai số trên các nhóm dữ liệu. |
| “Xác suất cao đồng nghĩa phải hành động.” | Quyết định còn cần chi phí, lợi ích, khả năng xử lý và rủi ro hậu quả. |

## 13. Bài tập tự luyện

### Bài 1 – Kiểm tra phân phối và tính biên

Cho bảng xác suất đồng thời của hai biến nhị phân \(U\) và \(V\):

| | \(V=1\) | \(V=0\) |
|---|---:|---:|
| \(U=1\) | 0,10 | 0,20 |
| \(U=0\) | 0,15 | 0,55 |

1. Bảng có phải phân phối đồng thời hợp lệ không?
2. Tính \(P(U=1)\), \(P(V=1)\) và \(P(V=1\mid U=1)\).
3. \(U\) và \(V\) có độc lập không? Giải thích bằng một phép so sánh xác suất.

### Bài 2 – Tỷ lệ nền và phép thử

Trong một hộp thư, 10% thư là spam. Bộ phát hiện đánh dấu spam với xác suất 80% khi thư thật sự spam, và đánh dấu nhầm với xác suất 15% khi thư không phải spam.

1. Tính xác suất một thư bất kỳ bị đánh dấu spam.
2. Tính xác suất thư thật sự spam khi đã bị đánh dấu.
3. Nếu xử lý 2.000 thư có tỷ lệ và đặc tính như giả định, kỳ vọng có bao nhiêu cảnh báo đúng và bao nhiêu cảnh báo nhầm?
4. Nếu tỷ lệ spam giảm mà hai tỷ lệ phát hiện/đánh dấu nhầm giữ nguyên, xác suất ở câu 2 tăng hay giảm? Giải thích.

### Bài 3 – Phân phối đếm và liên tục

1. Nếu số sự cố mỗi giờ được mô hình bằng \(\operatorname{Poisson}(3)\), tính xác suất **không có** sự cố trong một giờ.
2. Nếu \(T\sim\mathcal N(20,2^2)\) (giây), tính \(P(T>23)\) gần đúng.
3. Nêu ít nhất một tình huống thực tế khiến mỗi giả định phân phối ở trên kém phù hợp.

### Bài 4 – Phân phối trên tham số

Xét dữ liệu \(n=20\) sản phẩm, có \(s=2\) lỗi; giả sử \(D_i\mid p\) độc lập có điều kiện với \(p\), và prior \(p\sim\operatorname{Beta}(1,1)\).

1. Ước lượng MLE của \(p\) là bao nhiêu?
2. Viết phân phối posterior của \(p\).
3. Tính xác suất dự báo một sản phẩm tiếp theo bị lỗi theo posterior.
4. Vì sao MLE và xác suất dự báo ở câu 3 không nhất thiết giống nhau?

### Bài 5 – Thiết kế mô hình

Một hệ thống cần dự báo **số yêu cầu hỗ trợ mỗi giờ** để phân bổ nhân viên.

1. Xác định biến mục tiêu, đơn vị đo, thời điểm dự đoán và ít nhất ba đặc trưng chỉ sử dụng được **trước** giờ dự đoán.
2. Đề xuất một phân phối ban đầu và giải thích giả định.
3. Nêu cách kiểm tra phân phối có đánh giá thấp các giờ cao điểm hay không.
4. Nếu hệ thống thường gặp đột biến vào giờ mở bán, bạn sẽ kiểm tra/chỉnh giả định nào trước khi đưa kết quả vào vận hành?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** Tổng bốn ô là \(0{,}10+0{,}20+0{,}15+0{,}55=1\), tất cả không âm nên bảng hợp lệ. \(P(U=1)=0{,}30\), \(P(V=1)=0{,}25\), \(P(V=1\mid U=1)=0{,}10/0{,}30=1/3\approx0{,}3333\). Không độc lập vì \(P(U=1,V=1)=0{,}10\ne0{,}30\cdot0{,}25=0{,}075\).

**Bài 2:** \(P(A=1)=0{,}80\cdot0{,}10+0{,}15\cdot0{,}90=0{,}215\), tức 21,5%. \(P(S=1\mid A=1)=0{,}08/0{,}215\approx0{,}3721\), tức 37,21%. Với 2.000 thư, kỳ vọng 200 spam, 1.800 không spam; cảnh báo đúng \(200\cdot0{,}8=160\), cảnh báo nhầm \(1.800\cdot0{,}15=270\). Khi tỷ lệ spam giảm mà các tỷ lệ điều kiện giữ nguyên, xác suất thật sự spam trong nhóm bị đánh dấu thường giảm.

**Bài 3:** Với Poisson, \(P(K=0)=e^{-3}\approx0{,}0498\) (4,98%). Với Normal, chuẩn hóa \(Z=(T-20)/2\), nên \(P(T>23)=P(Z>1{,}5)\approx0{,}0668\) (6,68%). Poisson với tốc độ cố định có thể không phù hợp nếu các sự cố đến thành cụm hoặc thay đổi mạnh theo ca. Normal có thể không phù hợp nếu thời gian bị chặn ở 0, phân phối lệch phải mạnh hoặc có nhiều đuôi dài.

**Bài 4:** MLE \(\hat p=s/n=2/20=0{,}10\). Posterior là \(\operatorname{Beta}(1+2,1+20-2)=\operatorname{Beta}(3,19)\). Xác suất dự báo lỗi tiếp theo bằng trung bình posterior \(3/22\approx0{,}1364\). Sự khác biệt đến từ việc mô hình Bayesian tính thêm prior và bất định của tham số; mức khác biệt phụ thuộc prior và số quan sát.

**Bài 5:** Ví dụ \(Y=\) số yêu cầu mở trong khung 13–14 giờ ngày mai; đơn vị là yêu cầu/giờ. Đặc trưng hợp lệ: ngày trong tuần, lịch chiến dịch đã công bố trước giờ dự báo, số yêu cầu cùng khung giờ các tuần trước, lượng người dùng hoạt động tính tới thời điểm dự báo. Có thể thử Poisson với \(\lambda\) phụ thuộc đặc trưng; kiểm tra giả định phương sai so với kỳ vọng, chất lượng dự báo ở từng giờ và tần suất vượt phân vị 95%. Nếu mở bán tạo các cụm cao điểm, cần kiểm tra biến thời điểm sự kiện, sự thay đổi tốc độ yêu cầu, overdispersion và các mô hình đếm linh hoạt hơn. Không đưa vào đặc trưng số yêu cầu **thực tế trong chính giờ cần dự báo**.

</details>

## 14. Mẫu đặc tả ngắn cho một mô hình xác suất

Trước khi huấn luyện, có thể dùng bảng sau để kiểm tra giả định và nhu cầu đánh giá:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Biến mục tiêu | \(Y\) biểu diễn gì, thuộc loại nào, có đơn vị gì, và nhãn biết sau bao lâu? |
| Đặc trưng và thời điểm | \(X\) gồm gì? Biến nào có sẵn **trước** lúc đưa ra dự đoán? |
| Phân phối | Chọn họ phân phối nào? Miền giá trị và tổng xác suất có hợp lệ? |
| Quan hệ giữa các biến | Đang giả định độc lập, độc lập có điều kiện hay cấu trúc phụ thuộc khác? |
| Tham số | Ước lượng tham số bằng MLE hay Bayesian? Có đủ mẫu và prior phù hợp? |
| Bất định | Thành phần ngẫu nhiên vốn có và thành phần do thiếu dữ liệu được thể hiện thế nào? |
| Kiểm chứng | Calibration, log loss/Brier, kiểm tra khoảng dự đoán, tần suất sự kiện hiếm và kết quả theo nhóm có ổn định? |
| Quyết định | Phân phối được chuyển thành hành động qua lợi ích, chi phí, giới hạn vận hành như thế nào? |
| Theo dõi | Khi nào dữ liệu thay đổi đủ để cần kiểm tra hoặc huấn luyện/hiệu chỉnh lại? |

**Kết luận:** Mô hình xác suất không chỉ gán một nhãn cho một quan sát. Nó mô tả các giá trị có thể xảy ra, mối liên hệ giữa các biến và mức bất định còn lại khi có thêm thông tin. Để áp dụng có trách nhiệm vào học máy, hãy **định nghĩa biến đúng, chọn phân phối có căn cứ, kiểm tra giả định và đánh giá xác suất dự đoán trên dữ liệu chưa thấy**, rồi mới dùng các xác suất đó để hỗ trợ quyết định theo chi phí và rủi ro.
