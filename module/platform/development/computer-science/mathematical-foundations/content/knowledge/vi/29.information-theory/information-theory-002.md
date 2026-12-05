# Entropy và mức độ bất định của phân phối

Khi một hệ thống có nhiều kết quả có thể xảy ra, ta thường muốn biết trước khi quan sát thì kết quả còn bất định đến mức nào. Một phân phối tập trung gần như toàn bộ xác suất vào một kết quả cho ta khả năng dự đoán cao; một phân phối trải đều xác suất trên nhiều kết quả khiến việc dự đoán khó hơn. **Entropy Shannon** là đại lượng đo mức độ bất định trung bình của một phân phối xác suất.

Entropy không chỉ đếm số kết quả có thể. Nó còn tính đến xác suất của từng kết quả: những kết quả hiếm mang nhiều thông tin hơn khi xuất hiện, còn kết quả gần như chắc chắn mang ít thông tin hơn. Ý tưởng này liên kết xác suất với nén dữ liệu, mã hóa, học máy và phân tích các hệ thống ngẫu nhiên.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Hiểu entropy giúp định lượng sự bất định của dữ liệu, đánh giá độ khó dự đoán và giải thích vì sao một số biểu diễn có thể được nén hiệu quả hơn biểu diễn khác.

## 1. Lượng thông tin của một kết quả

Giả sử một biến ngẫu nhiên rời rạc \(X\) có thể nhận giá trị \(x\) với xác suất \(p(x)>0\). **Lượng thông tin riêng** (self-information) của kết quả \(x\) được định nghĩa:

\[
\boxed{I(x)=-\log_2 p(x).}
\]

Đơn vị của lượng thông tin khi dùng logarit cơ số 2 là **bit**.

Một kết quả càng hiếm thì lượng thông tin khi quan sát nó càng lớn:

- Nếu \(p(x)=1\), thì \(I(x)=0\) bit: kết quả đã chắc chắn, quan sát không đem lại thông tin bất ngờ.
- Nếu \(p(x)=1/2\), thì \(I(x)=1\) bit.
- Nếu \(p(x)=1/8\), thì \(I(x)=3\) bit.

Ví dụ, nếu một thông báo lỗi chỉ xuất hiện trong 1 trên 16 lần chạy, lượng thông tin riêng khi thông báo đó xuất hiện là:

\[
I(\text{lỗi})=-\log_2(1/16)=4\text{ bit}.
\]

Lượng thông tin riêng là đại lượng gắn với một kết quả cụ thể. Entropy ở phần tiếp theo là trung bình của lượng thông tin riêng trên tất cả kết quả có thể.

## 2. Định nghĩa entropy Shannon

Cho biến ngẫu nhiên rời rạc \(X\) có các giá trị \(x_1,\ldots,x_n\) với xác suất \(p_1,\ldots,p_n\), trong đó:

\[
p_i\geq0,\qquad \sum_{i=1}^{n}p_i=1.
\]

**Entropy Shannon** của phân phối \(X\) là:

\[
\boxed{
H(X)=-\sum_{i=1}^{n}p_i\log_2 p_i.
}
\]

Quy ước:

\[
0\log_2 0=0,
\]

theo giới hạn \(\lim_{p\to0^+}p\log_2p=0\).

Ta cũng có thể viết entropy dưới dạng kỳ vọng của lượng thông tin riêng:

\[
\boxed{H(X)=E[I(X)]=E[-\log_2 p(X)].}
\]

Vì vậy, entropy đo lượng thông tin trung bình nhận được khi quan sát một kết quả được sinh theo phân phối đó.

### Đổi cơ số logarit

- Dùng \(\log_2\): entropy tính bằng bit.
- Dùng \(\ln\): entropy tính bằng nat.
- Dùng \(\log_{10}\): entropy tính bằng hartley hoặc dit.

Đổi cơ số chỉ làm thay đổi đơn vị:

\[
H_{\ln}(X)=H_2(X)\ln2.
\]

Trong khoa học máy tính và lý thuyết mã hóa nhị phân, bit thường là đơn vị thuận tiện nhất.

## 3. Ví dụ tính entropy

### Ví dụ 1: đồng xu cân đối

Một đồng xu cân đối có hai kết quả ngửa và sấp, mỗi kết quả xác suất \(1/2\):

\[
\begin{aligned}
H(X)
&=-\frac12\log_2\frac12
-\frac12\log_2\frac12\\
&=\frac12+\frac12\\
&=1\text{ bit}.
\end{aligned}
\]

Trước khi tung, ta có đúng 1 bit bất định về kết quả.

### Ví dụ 2: đồng xu lệch

Giả sử xác suất ngửa là \(0,9\), xác suất sấp là \(0,1\):

\[
\begin{aligned}
H(X)
&=-0,9\log_2(0,9)-0,1\log_2(0,1)\\
&\approx0,469\text{ bit}.
\end{aligned}
\]

Entropy thấp hơn 1 bit vì kết quả ngửa có khả năng xuất hiện cao hơn nhiều. Ta dự đoán kết quả dễ hơn so với đồng xu cân đối.

### Ví dụ 3: ba loại trạng thái

Một dịch vụ phân loại yêu cầu thành ba trạng thái:

| Trạng thái | Xác suất |
|---|---:|
| Thành công | 0,7 |
| Lỗi xác thực | 0,2 |
| Lỗi máy chủ | 0,1 |

Entropy là:

\[
\begin{aligned}
H(X)
&=-0,7\log_2(0,7)
-0,2\log_2(0,2)
-0,1\log_2(0,1)\\
&\approx1,157\text{ bit}.
\end{aligned}
\]

Nếu ba trạng thái có xác suất bằng nhau, entropy sẽ là:

\[
H(X)=\log_2 3\approx1,585\text{ bit}.
\]

Phân phối đều có entropy cao hơn vì khó đoán trạng thái tiếp theo hơn.

### Ví dụ 4: bốn kết quả không đồng khả năng

Cho phân phối:

\[
(p_1,p_2,p_3,p_4)
=\left(\frac12,\frac14,\frac18,\frac18\right).
\]

Ta có:

\[
\begin{aligned}
H(X)
&=-\frac12\log_2\frac12
-\frac14\log_2\frac14\\
&\quad-\frac18\log_2\frac18
-\frac18\log_2\frac18\\
&=\frac12+\frac12+\frac38+\frac38\\
&=1,75\text{ bit}.
\end{aligned}
\]

## 4. Entropy đo mức độ bất định như thế nào?

Entropy là trung bình có trọng số của lượng thông tin riêng. Một phân phối có entropy thấp thường có một hoặc vài kết quả chiếm phần lớn xác suất. Một phân phối có entropy cao phân bổ xác suất đều hơn trên nhiều kết quả.

~~~text
Phân phối tập trung                 Phân phối đều

Kết quả A: 0,90                    A: 0,25
Kết quả B: 0,05                    B: 0,25
Kết quả C: 0,03                    C: 0,25
Kết quả D: 0,02                    D: 0,25

Dễ dự đoán hơn                     Khó dự đoán hơn
Entropy thấp hơn                   Entropy cao hơn
~~~

Entropy không nói kết quả nào có giá trị hay quan trọng hơn về mặt ngữ nghĩa. Nó chỉ mô tả sự phân tán xác suất theo mô hình đã chọn.

### Entropy bằng 0

Nếu một kết quả có xác suất 1 và mọi kết quả khác có xác suất 0, thì:

\[
H(X)=-1\log_2 1=0.
\]

Không còn bất định về kết quả.

### Entropy lớn nhất khi phân phối đều

Nếu \(X\) có \(n\) kết quả có thể và tất cả đồng xác suất:

\[
p_i=\frac1n,
\]

thì:

\[
\begin{aligned}
H(X)
&=-\sum_{i=1}^{n}\frac1n\log_2\frac1n\\
&=\log_2 n.
\end{aligned}
\]

Với một tập hỗ trợ gồm \(n\) kết quả, entropy không vượt quá \(\log_2n\). Dấu bằng xảy ra khi phân phối đều trên các kết quả đó.

## 5. Các tính chất cơ bản của entropy

Với biến ngẫu nhiên rời rạc có số giá trị hữu hạn, entropy có các tính chất quan trọng sau.

### Không âm

\[
\boxed{H(X)\geq0.}
\]

Vì \(0\leq p_i\leq1\), ta có \(\log_2p_i\leq0\), nên mỗi số hạng \(-p_i\log_2p_i\) không âm.

### Không vượt quá logarit số kết quả

Nếu \(X\) có tối đa \(n\) kết quả:

\[
\boxed{0\leq H(X)\leq\log_2 n.}
\]

Giới hạn dưới đạt được với phân phối xác định; giới hạn trên đạt được khi phân phối đều trên \(n\) kết quả.

### Tính đối xứng

Entropy chỉ phụ thuộc vào các xác suất, không phụ thuộc tên hoặc thứ tự gán cho các kết quả. Hoán đổi nhãn các kết quả không làm thay đổi entropy.

### Tính liên tục

Entropy thay đổi liên tục khi các xác suất thay đổi. Một kết quả có xác suất tiến về 0 đóng góp một lượng tiến về 0 vào tổng entropy.

### Tính lõm

Hàm entropy là hàm lõm theo vector xác suất. Trực giác: trộn các phân phối có thể làm phân phối kết quả bất định hơn. Với cùng tập kết quả, phân phối đều là điểm đạt cực đại.

## 6. Entropy của biến nhị phân

Với biến Bernoulli \(X\), xác suất thành công là \(p\) và xác suất thất bại là \(1-p\). Entropy được viết:

\[
\boxed{
H_b(p)=-p\log_2p-(1-p)\log_2(1-p).
}
\]

Một số giá trị:

| \(p\) | \(H_b(p)\) |
|---:|---:|
| 0 | 0 bit |
| 0,1 | khoảng 0,469 bit |
| 0,25 | khoảng 0,811 bit |
| 0,5 | 1 bit |
| 0,75 | khoảng 0,811 bit |
| 0,9 | khoảng 0,469 bit |
| 1 | 0 bit |

Hàm đối xứng:

\[
H_b(p)=H_b(1-p).
\]

Entropy đạt cực đại tại \(p=1/2\), khi hai kết quả cân bằng. Nếu \(p\) tiến về 0 hoặc 1, kết quả gần như chắc chắn và entropy tiến về 0.

## 7. Entropy chung của hai biến

Với hai biến ngẫu nhiên rời rạc \(X,Y\), phân phối chung là:

\[
p(x,y)=P(X=x,Y=y).
\]

**Entropy chung** (joint entropy) được định nghĩa:

\[
\boxed{
H(X,Y)=-\sum_x\sum_y p(x,y)\log_2p(x,y).
}
\]

Nó đo mức độ bất định trung bình khi cần biết đồng thời cả \(X\) và \(Y\).

Nếu \(X,Y\) độc lập:

\[
p(x,y)=p_X(x)p_Y(y),
\]

thì:

\[
\boxed{H(X,Y)=H(X)+H(Y).}
\]

### Ví dụ hai phép tung đồng xu độc lập

Hai đồng xu cân đối được tung độc lập. Mỗi đồng xu có entropy 1 bit. Có bốn cặp kết quả đồng khả năng, nên:

\[
H(X,Y)=\log_2 4=2\text{ bit}.
\]

Kết quả này bằng:

\[
H(X)+H(Y)=1+1=2\text{ bit}.
\]

Nếu hai biến phụ thuộc, entropy chung nói chung không bằng tổng entropy riêng.

## 8. Entropy có điều kiện

**Entropy có điều kiện** của \(Y\) khi biết \(X\), ký hiệu \(H(Y\mid X)\), đo mức độ bất định còn lại về \(Y\) sau khi đã quan sát \(X\).

Định nghĩa:

\[
\boxed{
H(Y\mid X)=\sum_x p_X(x)H(Y\mid X=x).
}
\]

Trong đó:

\[
H(Y\mid X=x)
=-\sum_y p(y\mid x)\log_2p(y\mid x).
\]

Nói cách khác, ta tính entropy của \(Y\) trong từng nhóm có điều kiện \(X=x\), rồi lấy trung bình theo xác suất của từng giá trị \(x\).

### Ví dụ

Giả sử \(X\) là trạng thái cảm biến và \(Y\) là trạng thái cảnh báo. Nếu biết chính xác \(X\), hệ thống có thể dự đoán \(Y\) tốt hơn. Khi đó entropy có điều kiện \(H(Y\mid X)\) có thể nhỏ hơn entropy ban đầu \(H(Y)\).

Nếu \(Y\) được xác định hoàn toàn bởi \(X\), thì:

\[
H(Y\mid X)=0.
\]

Nếu \(X\) và \(Y\) độc lập, biết \(X\) không giúp dự đoán \(Y\), nên:

\[
H(Y\mid X)=H(Y).
\]

## 9. Quy tắc chuỗi của entropy

Entropy chung có thể phân rã thành entropy của một biến cộng entropy có điều kiện của biến còn lại:

\[
\boxed{H(X,Y)=H(X)+H(Y\mid X).}
\]

Tương tự:

\[
H(X,Y)=H(Y)+H(X\mid Y).
\]

Đây là **quy tắc chuỗi** (chain rule).

### Diễn giải

Để mô tả đầy đủ cặp \((X,Y)\), ta có thể:

1. Mô tả \(X\), cần trung bình \(H(X)\) bit.
2. Sau khi biết \(X\), mô tả phần bất định còn lại của \(Y\), cần trung bình \(H(Y\mid X)\) bit.

Tổng hai phần bằng entropy chung.

### Ví dụ

Một hệ thống có \(X\) là loại yêu cầu và \(Y\) là trạng thái xử lý. Nếu loại yêu cầu đã biết, trạng thái xử lý có thể dễ dự đoán hơn. Quy tắc chuỗi cho:

\[
H(X,Y)=H(X)+H(Y\mid X).
\]

Ta không cần giả định \(X\) và \(Y\) độc lập để dùng quy tắc này.

## 10. Biết thêm thông tin không làm tăng entropy có điều kiện trung bình

Với các biến rời rạc có entropy hữu hạn:

\[
\boxed{H(Y\mid X)\leq H(Y).}
\]

Trung bình, quan sát \(X\) không làm tăng mức bất định còn lại về \(Y\). Dấu bằng xảy ra khi \(X\) và \(Y\) độc lập.

Kết quả này không có nghĩa rằng mọi quan sát cụ thể đều làm entropy giảm. Với một giá trị \(x\) nhất định, entropy \(H(Y\mid X=x)\) có thể lớn hơn hoặc nhỏ hơn \(H(Y)\). Bất đẳng thức nói về trung bình theo tất cả giá trị của \(X\).

## 11. Thông tin tương hỗ

**Thông tin tương hỗ** (mutual information) giữa \(X\) và \(Y\) đo lượng thông tin trung bình mà biết một biến cung cấp về biến còn lại:

\[
\boxed{
I(X;Y)=H(Y)-H(Y\mid X).
}
\]

Theo quy tắc chuỗi:

\[
I(X;Y)=H(X)+H(Y)-H(X,Y).
\]

Ta cũng có:

\[
I(X;Y)=I(Y;X).
\]

Với các biến rời rạc:

\[
I(X;Y)\geq0.
\]

Nếu \(X,Y\) độc lập thì \(I(X;Y)=0\). Ngược lại, với phân phối rời rạc, thông tin tương hỗ bằng 0 khi và chỉ khi hai biến độc lập.

### Ví dụ

Nếu \(Y=X\), tức hai biến chứa cùng một thông tin, thì:

\[
H(Y\mid X)=0
\]

và:

\[
I(X;Y)=H(Y).
\]

Biết \(X\) cho phép xác định hoàn toàn \(Y\).

Thông tin tương hỗ được dùng trong lựa chọn đặc trưng, phân tích phụ thuộc giữa biến đầu vào và nhãn phân loại, cũng như đánh giá lượng thông tin một quan sát cung cấp.

## 12. Entropy và mã hóa dữ liệu

Entropy có liên hệ trực tiếp với giới hạn nén dữ liệu.

Giả sử nguồn phát sinh các ký hiệu rời rạc với xác suất \(p_i\). Nếu mã hóa các ký hiệu bằng mã nhị phân, một ký hiệu thường gặp có thể được gán chuỗi bit ngắn hơn, còn ký hiệu hiếm có thể dùng chuỗi bit dài hơn.

Entropy:

\[
H(X)=-\sum_i p_i\log_2p_i
\]

là cận dưới cho độ dài mã trung bình của mã nhị phân giải mã duy nhất, đặc biệt là mã tiền tố:

\[
\boxed{H(X)\leq L,}
\]

trong đó \(L\) là số bit trung bình trên mỗi ký hiệu.

Với một mã tiền tố tối ưu, có thể đạt:

\[
H(X)\leq L<H(X)+1.
\]

Mã Huffman là một phương pháp xây dựng mã tiền tố có độ dài trung bình tối ưu trong lớp mã nhị phân tiền tố cho một phân phối ký hiệu đã biết.

### Ví dụ trực giác

Giả sử một nguồn phát ký hiệu A với xác suất 0,9 và B với xác suất 0,1. Với đúng hai ký hiệu, mã tiền tố cho từng ký hiệu riêng lẻ cần ít nhất một bit, trong khi entropy của nguồn chỉ khoảng 0,469 bit mỗi ký hiệu. Để tiến gần giới hạn entropy, ta mã hóa các khối ký hiệu thay vì mã hóa riêng lẻ từng ký hiệu.

Điều này cho thấy entropy đặt giới hạn lý thuyết cho nén trung bình trên các chuỗi dài, chứ không có nghĩa mọi ký hiệu đơn lẻ đều có thể dùng ít hơn một bit trong mã nhị phân tiền tố.

## 13. Entropy của biến liên tục và entropy vi phân

Với biến ngẫu nhiên liên tục \(X\) có mật độ \(f_X(x)\), đại lượng tương ứng được gọi là **entropy vi phân** (differential entropy):

\[
\boxed{
h(X)=-\int_{-\infty}^{\infty}
f_X(x)\log_2 f_X(x)\,dx.
}
\]

Entropy vi phân có hình thức giống entropy rời rạc nhưng có những khác biệt quan trọng:

- Nó có thể âm.
- Giá trị phụ thuộc vào đơn vị đo và phép biến đổi tỷ lệ.
- Không thể diễn giải trực tiếp như số bit cần để mã hóa một giá trị liên tục chính xác.
- Không nên so sánh trực tiếp với entropy rời rạc nếu chưa xác định cách lượng tử hóa hoặc mô hình mã hóa.

### Ví dụ: phân phối đều liên tục

Nếu \(X\) phân phối đều trên đoạn \([a,b]\), với \(b>a\), thì:

\[
f_X(x)=\frac1{b-a},\qquad a\leq x\leq b.
\]

Entropy vi phân:

\[
\begin{aligned}
h(X)
&=-\int_a^b\frac1{b-a}
\log_2\frac1{b-a}\,dx\\
&=\log_2(b-a).
\end{aligned}
\]

Nếu độ dài đoạn nhỏ hơn 1 theo đơn vị đang dùng, giá trị này âm. Điều đó không mâu thuẫn với tính không âm của entropy rời rạc vì đây là đại lượng khác.

### Ví dụ: phân phối chuẩn

Nếu \(X\sim\mathcal N(\mu,\sigma^2)\), entropy vi phân là:

\[
\boxed{
h(X)=\frac12\log_2(2\pi e\sigma^2).
}
\]

Với cùng dạng phân phối chuẩn, phương sai càng lớn thì entropy vi phân càng lớn. Tuy nhiên, việc đổi đơn vị từ giây sang mili giây làm thay đổi giá trị entropy vi phân; vì vậy phải diễn giải cùng đơn vị đo.

### Thay đổi đơn vị

Nếu \(Y=aX+b\) với \(a\neq0\), thì:

\[
h(Y)=h(X)+\log_2|a|.
\]

Phép tịnh tiến \(b\) không đổi entropy vi phân, còn phép co giãn làm entropy thay đổi. Đây là lý do entropy vi phân không bất biến như entropy rời rạc trước mọi phép đổi biến.

## 14. Entropy không giống phương sai

Entropy và phương sai đều mô tả một khía cạnh của phân phối nhưng đo những điều khác nhau:

| Tiêu chí | Entropy | Phương sai |
|---|---|---|
| Đo lường | Bất định trung bình của kết quả | Độ phân tán quanh kỳ vọng |
| Định nghĩa | \(-\sum p_i\log p_i\) | \(E[(X-E[X])^2]\) |
| Phụ thuộc nhãn giá trị | Chỉ phụ thuộc xác suất | Phụ thuộc khoảng cách số học giữa giá trị |
| Đơn vị | Bit hoặc nat với biến rời rạc | Bình phương đơn vị của \(X\) |
| Phân phối xác định | Bằng 0 | Bằng 0 |

Ví dụ, hai biến có cùng các xác suất nhưng gán cho những giá trị số khác nhau sẽ có cùng entropy, trong khi phương sai có thể khác rất lớn. Entropy quan tâm xác suất của các nhãn; phương sai quan tâm khoảng cách giữa các giá trị số.

Do đó, không thể thay entropy bằng phương sai khi đo mức độ bất định của một phân phối phân loại.

## 15. Tính entropy bằng chương trình

Với một vector xác suất rời rạc, ta có thể tính entropy bằng cách cộng các số hạng có xác suất dương.

~~~python
import math

def shannon_entropy(probabilities):
    if any(p < 0 for p in probabilities):
        raise ValueError("Probabilities must be non-negative")

    total = sum(probabilities)
    if not math.isclose(total, 1.0, rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError("Probabilities must sum to 1")

    return -sum(
        p * math.log2(p)
        for p in probabilities
        if p > 0
    )

print(shannon_entropy([0.5, 0.5]))       # 1.0
print(shannon_entropy([0.9, 0.1]))       # approximately 0.469
print(shannon_entropy([0.7, 0.2, 0.1]))  # approximately 1.157
~~~

Điều kiện xác suất dương tránh tính \(\log_2 0\). Hàm cũng kiểm tra các xác suất không âm và tổng xác suất bằng 1 trong sai số số thực cho phép.

Độ phức tạp thời gian là \(O(n)\) với \(n\) phần tử xác suất; bộ nhớ phụ là \(O(1)\) nếu bỏ qua vùng nhớ của đầu vào và bộ tạo tổng.

## 16. Ứng dụng trong khoa học máy tính

### Độ bất định của nhãn phân loại

Một mô hình phân loại đưa ra vector xác suất cho các lớp. Entropy thấp nghĩa là mô hình tập trung xác suất vào một vài lớp; entropy cao nghĩa là dự đoán phân tán hơn.

Ví dụ:

- \((0,98,0,01,0,01)\): entropy thấp, mô hình nghiêng mạnh về lớp đầu.
- \((1/3,1/3,1/3)\): entropy cao nhất trong ba lớp, mô hình không nghiêng về lớp nào.

Entropy phản ánh độ phân tán của xác suất dự đoán, không tự chứng minh dự đoán có đúng hay đã được hiệu chuẩn tốt.

### Chọn câu hỏi trong cây quyết định

Trong cây quyết định, một thuộc tính có thể chia dữ liệu thành các nhóm. Ta có thể đánh giá mức giảm entropy sau khi chia:

\[
\operatorname{Gain}(Y;A)
=H(Y)-H(Y\mid A).
\]

Đại lượng này là thông tin tương hỗ giữa nhãn \(Y\) và thuộc tính \(A\). Một phép chia có information gain lớn làm giảm nhiều bất định trung bình về nhãn.

### Nén dữ liệu

Tần suất ký hiệu quyết định entropy của nguồn. Các thuật toán mã hóa như Huffman khai thác phân phối để gán mã ngắn cho ký hiệu phổ biến và mã dài cho ký hiệu hiếm, giảm độ dài mã trung bình.

### Phân tích ngẫu nhiên

Entropy có thể mô tả độ bất định của đầu ra một thuật toán ngẫu nhiên, một bộ sinh số hoặc một trạng thái trong hệ thống. Khi phân phối tập trung, đầu ra dễ dự đoán hơn; khi phân phối gần đều, mức bất định cao hơn.

### Bảo mật và độ khó đoán

Nếu một khóa được sinh đều từ \(N\) khả năng, entropy của phân phối là:

\[
H=\log_2N\text{ bit}.
\]

Đây là cách định lượng bất định của khóa theo mô hình sinh. Nếu khóa do con người tự chọn hoặc phân phối không đều, entropy thực tế có thể thấp hơn nhiều so với số bit của chuỗi ký tự. Entropy của phân phối cũng không thay thế việc phân tích các lỗ hổng triển khai hay cách thức tấn công.

## 17. Quy trình đọc và tính entropy

Khi được cho một phân phối, hãy làm theo các bước:

1. Liệt kê các kết quả có thể và xác suất tương ứng.
2. Kiểm tra mọi xác suất không âm và tổng bằng 1.
3. Chọn cơ số logarit phù hợp với đơn vị mong muốn.
4. Bỏ qua các số hạng có xác suất 0 theo quy ước \(0\log 0=0\).
5. Tính từng số hạng \(-p_i\log p_i\).
6. Cộng các số hạng để thu được entropy.
7. So sánh với cận \(\log_2n\), trong đó \(n\) là số kết quả có thể.
8. Diễn giải kết quả như lượng thông tin trung bình hoặc mức bất định của phân phối.

Nếu bài toán có điều kiện, hãy xác định rõ đang tính entropy chung \(H(X,Y)\), entropy có điều kiện \(H(Y\mid X)\), hay thông tin tương hỗ \(I(X;Y)\). Với biến liên tục, cần phân biệt entropy vi phân với entropy rời rạc.

## 18. Những lỗi thường gặp

- **Nhầm lượng thông tin riêng với entropy:** \(-\log_2p(x)\) ứng với một kết quả; entropy là trung bình theo toàn bộ phân phối.
- **Dùng dấu dương trước tổng:** công thức là \(-\sum p_i\log p_i\).
- **Quên cơ số logarit:** cơ số 2 cho bit, logarit tự nhiên cho nat.
- **Không xử lý xác suất bằng 0:** dùng quy ước \(0\log 0=0\), không tính trực tiếp \(\log 0\).
- **Cho rằng entropy bằng số kết quả:** entropy phụ thuộc cả xác suất; chỉ với phân phối đều trên \(n\) kết quả mới bằng \(\log_2n\).
- **Coi entropy cao là mô hình dự đoán tốt:** entropy chỉ đo độ phân tán, không đo độ chính xác.
- **Nhầm entropy với phương sai:** entropy không dùng khoảng cách số học giữa các nhãn.
- **Áp dụng tính không âm của entropy rời rạc cho entropy vi phân:** entropy vi phân có thể âm.
- **Bỏ qua giả định khi diễn giải entropy mã hóa:** giới hạn mã hóa phụ thuộc loại mã và cách biểu diễn nguồn.
- **Coi entropy khóa theo độ dài là entropy thực tế:** cần phân phối sinh khóa, không chỉ số ký tự hoặc số ký hiệu có thể.

## 19. Bài tập tự kiểm tra

**Bài 1.** Một đồng xu cân đối có hai kết quả ngửa và sấp. Tính entropy của kết quả.

**Bài 2.** Một biến có hai kết quả với xác suất \(0,8\) và \(0,2\). Tính entropy gần đúng theo bit.

**Bài 3.** Một biến có bốn kết quả đồng xác suất. Entropy bằng bao nhiêu?

**Bài 4.** Cho phân phối \((1/2,1/4,1/8,1/8)\). Tính entropy.

**Bài 5.** Một biến có tối đa 8 kết quả. Nêu khoảng giá trị có thể của entropy theo bit.

**Bài 6.** Nếu \(Y\) được xác định hoàn toàn bởi \(X\), giá trị của \(H(Y\mid X)\) là bao nhiêu?

**Bài 7.** Nếu \(X,Y\) độc lập và có entropy hữu hạn, viết công thức entropy chung.

**Bài 8.** Với \(H(Y)=2,4\) bit và \(H(Y\mid X)=0,9\) bit, tính \(I(X;Y)\).

**Bài 9.** Vì sao entropy vi phân có thể âm trong khi entropy rời rạc không âm?

**Bài 10.** Một bộ phân loại cho xác suất ba lớp \((1/3,1/3,1/3)\). Phân phối này có entropy cao hay thấp so với các phân phối trên cùng ba lớp?

### Đáp án gợi ý

1. \(H=-2(1/2)\log_2(1/2)=1\) bit.
2. \(H=-0,8\log_2(0,8)-0,2\log_2(0,2)\approx0,722\) bit.
3. \(H=\log_2 4=2\) bit.
4. \(H=1,75\) bit.
5. \(0\leq H(X)\leq\log_2 8=3\) bit.
6. \(H(Y\mid X)=0\), vì biết \(X\) xác định được \(Y\).
7. \(H(X,Y)=H(X)+H(Y)\).
8. \(I(X;Y)=H(Y)-H(Y\mid X)=2,4-0,9=1,5\) bit.
9. Entropy vi phân tích phân mật độ liên tục, phụ thuộc đơn vị đo và không có cùng tính chất không âm như tổng xác suất rời rạc.
10. Cao nhất: phân phối đều đạt entropy \(\log_2 3\), lớn hơn hoặc bằng entropy của mọi phân phối trên ba lớp.

## Kết luận

Entropy Shannon \(H(X)=-\sum_i p_i\log_2p_i\) là lượng thông tin trung bình của một kết quả và là thước đo mức độ bất định của phân phối rời rạc. Entropy bằng 0 khi kết quả đã xác định, đạt cực đại \(\log_2n\) khi phân phối đều trên \(n\) kết quả. Entropy chung, entropy có điều kiện và thông tin tương hỗ mô tả cách thông tin của các biến liên kết với nhau. Trong mã hóa, entropy đặt cận dưới cho độ dài mã trung bình; trong học máy, nó giúp đo độ bất định của dự đoán và mức giảm bất định sau khi chia dữ liệu. Khi làm việc với biến liên tục, cần phân biệt entropy vi phân với entropy rời rạc vì entropy vi phân có thể âm và phụ thuộc đơn vị đo.
