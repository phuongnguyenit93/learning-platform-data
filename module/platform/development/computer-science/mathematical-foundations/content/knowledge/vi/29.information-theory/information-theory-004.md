# Thông tin tương hỗ và mức độ phụ thuộc

Biết một yêu cầu đã trúng bộ nhớ đệm có giúp dự đoán thời gian xử lý hay không? Biết một thuộc tính của đầu vào có làm giảm bất định về nhánh thuật toán sẽ chạy hay không? Những câu hỏi này liên quan đến mức độ hai biến ngẫu nhiên cung cấp thông tin về nhau.

**Thông tin tương hỗ**, hay mutual information, đo mức giảm bất định trung bình về một biến khi biết biến kia. Nó nhìn thấy những dạng phụ thuộc mà hiệp phương sai hoặc tương quan tuyến tính có thể bỏ sót.

Bài học tập trung vào hai biến rời rạc có miền giá trị hữu hạn. Ta sẽ xây dựng công thức từ phân phối chung, chứng minh các tính chất cơ bản và phân biệt phụ thuộc thống kê với khả năng dự báo, tính nhân quả và những gì có thể suy ra từ dữ liệu hữu hạn.

## 1. Điểm xuất phát: phân phối chung và độc lập

Cho hai biến ngẫu nhiên \(X,Y\), có:

\[
p_{X,Y}(x,y)=P(X=x,Y=y).
\]

Hai phân phối biên là:

\[
p_X(x)=\sum_y p_{X,Y}(x,y),
\qquad
p_Y(y)=\sum_x p_{X,Y}(x,y).
\]

Hai biến độc lập khi và chỉ khi:

\[
p_{X,Y}(x,y)=p_X(x)p_Y(y)
\qquad\text{với mọi cặp }(x,y).
\]

Vì vậy, một cách đo phụ thuộc là so sánh phân phối chung thật với phân phối tích \(p_Xp_Y\) mà ta sẽ có nếu hai biến độc lập nhưng vẫn giữ các phân phối biên đó.

Chỉ biết hai biên chưa xác định được mức phụ thuộc. Hai bit đều có xác suất 0 và 1 bằng nhau có thể độc lập, luôn giống nhau hoặc luôn khác nhau, tùy phân phối chung.

## 2. Ôn lại entropy và entropy có điều kiện

Với logarit cơ số 2, entropy của biến rời rạc hữu hạn \(X\) là:

\[
H(X)=-\sum_{x:p_X(x)>0}p_X(x)\log_2p_X(x).
\]

Đơn vị là bit. Entropy đo trung bình tự thông tin, tức mức bất định trước khi biết kết quả của \(X\).

Entropy chung:

\[
H(X,Y)
=-\sum_{x,y:p_{X,Y}(x,y)>0}
p_{X,Y}(x,y)\log_2p_{X,Y}(x,y).
\]

Nếu \(p_Y(y)>0\), phân phối có điều kiện của \(X\) là:

\[
p_{X\mid Y}(x\mid y)
=\frac{p_{X,Y}(x,y)}{p_Y(y)}.
\]

Entropy có điều kiện lấy trung bình entropy trong từng nhóm:

\[
\boxed{
H(X\mid Y)=\sum_{y:p_Y(y)>0}p_Y(y)H(X\mid Y=y).
}
\]

Không lấy trung bình cộng tùy ý các nhóm. Trọng số của nhóm \(y\) phải bằng \(p_Y(y)\).

Quy tắc chuỗi entropy:

\[
H(X,Y)=H(Y)+H(X\mid Y)
=H(X)+H(Y\mid X).
\]

Những công thức hữu hạn trên tránh các tình huống hiệu giữa các đại lượng vô hạn; khi mở rộng sang miền vô hạn, cần xem thêm điều kiện tồn tại.

## 3. Định nghĩa thông tin tương hỗ

Thông tin tương hỗ giữa \(X\) và \(Y\) là:

\[
\boxed{
I(X;Y)
=\sum_{x,y:p_{X,Y}(x,y)>0}
p_{X,Y}(x,y)
\log_2\frac{p_{X,Y}(x,y)}{p_X(x)p_Y(y)}.
}
\]

Khi \(p_{X,Y}(x,y)>0\), cả hai xác suất biên đều dương, nên tỷ số trong công thức có nghĩa. Những ô có xác suất chung bằng 0 không đóng góp vào tổng.

Đơn vị là bit khi dùng \(\log_2\), nat khi dùng \(\ln\). Không trộn các đơn vị trong cùng một phép so sánh số.

### 3.1. Đọc tỷ số bên trong logarit

So sánh:

\[
p_{X,Y}(x,y)
\qquad\text{với}\qquad
p_X(x)p_Y(y).
\]

- Tỷ số lớn hơn 1: cặp đó xuất hiện nhiều hơn mức mô hình độc lập dự đoán.
- Tỷ số nhỏ hơn 1: cặp đó xuất hiện ít hơn mức mô hình độc lập dự đoán.
- Tỷ số bằng 1: tại riêng cặp đó, xác suất trùng mức dự đoán độc lập.

Thông tin tương hỗ là trung bình log tỷ số, có trọng số theo phân phối chung thật. Một vài ô bằng tích chưa chứng minh độc lập; điều kiện độc lập phải đúng ở mọi cặp.

## 4. Dạng giảm bất định

Từ công thức định nghĩa, dùng:

\[
\log_2\frac{p_{X,Y}(x,y)}{p_X(x)p_Y(y)}
=\log_2p_{X,Y}(x,y)-\log_2p_X(x)-\log_2p_Y(y).
\]

Lấy tổng theo phân phối chung và cộng qua các biên cho:

\[
\boxed{I(X;Y)=H(X)+H(Y)-H(X,Y).}
\]

Kết hợp quy tắc chuỗi:

\[
\boxed{I(X;Y)=H(X)-H(X\mid Y),}
\]

\[
\boxed{I(X;Y)=H(Y)-H(Y\mid X).}
\]

Đây là ý nghĩa giảm bất định trung bình: biết \(Y\) làm entropy trung bình còn lại về \(X\) giảm một lượng \(I(X;Y)\).

Công thức đối xứng ngay lập tức cho:

\[
\boxed{I(X;Y)=I(Y;X).}
\]

Thông tin tương hỗ không tự xác định chiều ảnh hưởng. Hai biến cung cấp bao nhiêu bit về nhau là một câu hỏi khác với biến nào gây ra biến nào.

### 4.1. Giảm trung bình không có nghĩa mọi điều kiện riêng đều giảm entropy

Có thể có một giá trị cụ thể \(y\) khiến \(H(X\mid Y=y)>H(X)\). Việc biết giá trị đó đưa ta vào một nhóm mà \(X\) khó dự đoán hơn bình thường.

Tính không âm của thông tin tương hỗ sẽ bảo đảm:

\[
H(X\mid Y)\le H(X),
\]

với \(H(X\mid Y)\) là trung bình có trọng số trên mọi nhóm. Không thay phát biểu trung bình này bằng một bất đẳng thức cho từng giá trị \(y\).

## 5. Vì sao thông tin tương hỗ không âm?

Với hai phân phối hữu hạn \(P,Q\) trên cùng miền, độ phân kỳ KL được định nghĩa bởi:

\[
D_{\mathrm{KL}}(P\Vert Q)
=\sum_{z:P(z)>0}P(z)\log_2\frac{P(z)}{Q(z)},
\]

với giá trị \(+\infty\) nếu \(P(z)>0\) nhưng \(Q(z)=0\) ở một điểm.

Thông tin tương hỗ chính là:

\[
\boxed{
I(X;Y)=D_{\mathrm{KL}}(P_{X,Y}\Vert P_XP_Y).
}
\]

Bất đẳng thức Gibbs cho \(D_{\mathrm{KL}}(P\Vert Q)\ge0\), với dấu bằng khi hai phân phối trùng nhau.

### 5.1. Một chứng minh ngắn bằng logarit

Dùng \(\ln u\le u-1\), với \(u>0\). Khi \(Q\) dương trên hỗ trợ của \(P\):

\[
\begin{aligned}
\sum_{z:P(z)>0}P(z)\ln\frac{Q(z)}{P(z)}
&\le\sum_{z:P(z)>0}(Q(z)-P(z))\\
&\le0.
\end{aligned}
\]

Đổi dấu và chia cho \(\ln2>0\) cho tính không âm của KL. Dấu bằng đòi hỏi hai phân phối bằng nhau, kể cả khối xác suất ngoài hỗ trợ đang cộng.

Trong trường hợp thông tin tương hỗ, mẫu số luôn dương tại mọi ô có xác suất chung dương. Do đó:

\[
\boxed{I(X;Y)\ge0,}
\]

và:

\[
\boxed{I(X;Y)=0\quad\Longleftrightarrow\quad X,Y\text{ độc lập}.}
\]

Đây là đặc điểm mạnh hơn hiệp phương sai bằng 0, vốn không loại trừ mọi dạng phụ thuộc.

## 6. Cận trên: không thể học nhiều hơn bất định vốn có

Entropy có điều kiện của biến rời rạc không âm. Vì vậy:

\[
I(X;Y)=H(X)-H(X\mid Y)\le H(X).
\]

Tương tự:

\[
\boxed{0\le I(X;Y)\le\min(H(X),H(Y)).}
\]

Nếu \(X\) là hằng với xác suất 1, \(H(X)=0\), nên \(I(X;Y)=0\) với mọi \(Y\). Không còn bất định nào về \(X\) để biến khác giúp loại bỏ.

Nếu \(X\) được xác định hoàn toàn từ \(Y\), thì:

\[
H(X\mid Y)=0,
\qquad I(X;Y)=H(X).
\]

Nếu \(Y=g(X)\), ta có \(H(Y\mid X)=0\), nên:

\[
I(X;Y)=H(Y).
\]

Một phép gộp xác định có thể giữ lại ít hơn toàn bộ thông tin của \(X\). Hai entropy chỉ chắc chắn bằng nhau khi phép biến đổi bảo toàn thông tin trên miền giá trị có xác suất dương, chẳng hạn một phép đổi nhãn một–một.

Thông tin tương hỗ tính bằng bit không bị giới hạn trong đoạn \([0,1]\). Hai biến giống nhau và đều trên 256 giá trị có thông tin tương hỗ bằng 8 bit.

## 7. Ví dụ đầy đủ bằng bảng hai chiều

Cho \(X,Y\in\{0,1\}\), với phân phối chung:

| | \(Y=0\) | \(Y=1\) | Biên của \(X\) |
|---|---:|---:|---:|
| \(X=0\) | 0,4 | 0,1 | 0,5 |
| \(X=1\) | 0,1 | 0,4 | 0,5 |
| Biên của \(Y\) | 0,5 | 0,5 | 1 |

Hai biên đều công bằng, nên:

\[
H(X)=H(Y)=1\text{ bit}.
\]

Mô hình độc lập với hai biên này sẽ cho mỗi ô xác suất \(0{,}25\).

### 7.1. Tính trực tiếp từ tỷ số

Hai ô đường chéo có tỷ số \(0{,}4/0{,}25=1{,}6\). Hai ô còn lại có tỷ số \(0{,}1/0{,}25=0{,}4\). Vì vậy:

\[
\begin{aligned}
I(X;Y)
&=2(0{,}4)\log_2(1{,}6)+2(0{,}1)\log_2(0{,}4)\\
&\approx0{,}2781\text{ bit}.
\end{aligned}
\]

Dù có các số hạng logarit âm, tổng có trọng số vẫn không âm.

### 7.2. Tính qua entropy có điều kiện

Khi biết \(Y=0\), xác suất \(X=0\) là \(0{,}4/0{,}5=0{,}8\). Khi biết \(Y=1\), xác suất \(X=1\) cũng là \(0{,}8\).

Đặt entropy nhị phân:

\[
h_2(p)=-p\log_2p-(1-p)\log_2(1-p),
\]

với quy ước giới hạn tại \(p=0,1\). Cả hai nhóm điều kiện có entropy \(h_2(0{,}2)\), nên:

\[
H(X\mid Y)=h_2(0{,}2)\approx0{,}7219\text{ bit}.
\]

Suy ra:

\[
I(X;Y)=1-0{,}7219\approx0{,}2781\text{ bit}.
\]

Biết \(Y\) làm giảm bất định trung bình về \(X\), nhưng không xác định được \(X\) hoàn toàn.

## 8. Thông tin tương hỗ điểm có thể âm

Với một cặp có xác suất chung dương, định nghĩa thông tin tương hỗ điểm:

\[
i(x;y)=\log_2\frac{p_{X,Y}(x,y)}{p_X(x)p_Y(y)}.
\]

Khi đó:

\[
I(X;Y)=\mathbb E[i(X;Y)].
\]

Trong bảng ví dụ:

\[
i(0;0)=\log_2(1{,}6)\approx0{,}6781,
\]

\[
i(0;1)=\log_2(0{,}4)\approx-1{,}3219.
\]

Cặp \((0,1)\) xuất hiện ít hơn mức mô hình độc lập dự đoán, nên thông tin điểm âm. Điều này không vi phạm tính không âm của thông tin tương hỗ, vì định lý nói về trung bình trên toàn bộ phân phối chung.

Cũng có thể viết:

\[
i(x;y)
=\log_2\frac{p_{X\mid Y}(x\mid y)}{p_X(x)}.
\]

Nếu biết \(y\) làm kết quả \(x\) có xác suất cao hơn trước, biểu thức dương; nếu làm \(x\) ít có khả năng hơn trước, biểu thức âm.

Không đồng nhất một giá trị thông tin điểm với thông tin tương hỗ của hai biến.

## 9. Phụ thuộc phi tuyến mà hiệp phương sai bỏ sót

Cho \(X\) nhận \(-1,0,1\) đều, và đặt:

\[
Y=X^2.
\]

Ta có:

\[
\mathbb E[X]=0,
\qquad
\mathbb E[Y]=\frac23,
\]

\[
\mathbb E[XY]=\mathbb E[X^3]=0.
\]

Vì vậy:

\[
\operatorname{Cov}(X,Y)=0.
\]

Nhưng \(Y\) được xác định hoàn toàn từ \(X\). Chẳng hạn, nếu \(Y=0\), biết chắc \(X=0\), khác phân phối biên của \(X\).

Thông tin tương hỗ:

\[
I(X;Y)=H(Y)-H(Y\mid X)=H(Y).
\]

Vì \(P(Y=0)=1/3\), \(P(Y=1)=2/3\):

\[
\boxed{I(X;Y)=h_2(1/3)\approx0{,}9183\text{ bit}.}
\]

Hiệp phương sai bằng 0 nhưng thông tin tương hỗ dương, phản ánh một quan hệ phụ thuộc phi tuyến.

Thông tin tương hỗ không cho dấu “cùng tăng” hay “ngược chiều” như hệ số tương quan. Hai bit công bằng với \(Y=X\) và với \(Y=1-X\) đều có thông tin tương hỗ bằng 1 bit: trong cả hai trường hợp, biết một biến xác định được biến kia.

## 10. Một biến quan sát qua nhiễu

Cho \(X\) là bit công bằng. Một bit nhiễu \(N\sim\operatorname{Bernoulli}(\varepsilon)\) độc lập với \(X\). Quan sát:

\[
Y=X\oplus N,
\]

trong đó \(\oplus\) là phép XOR. Mỗi lần, bit bị đảo với xác suất \(\varepsilon\).

Do đối xứng, \(Y\) vẫn là bit công bằng:

\[
H(Y)=1.
\]

Biết \(X\), sự bất định còn lại của \(Y\) chính là sự bất định về bit nhiễu:

\[
H(Y\mid X)=h_2(\varepsilon).
\]

Vì vậy:

\[
\boxed{I(X;Y)=1-h_2(\varepsilon).}
\]

| Xác suất đảo bit | Thông tin tương hỗ |
|---:|---:|
| 0 | 1 bit |
| 0,1 | Khoảng 0,5310 bit |
| 0,5 | 0 bit |
| 1 | 1 bit |

Tại \(\varepsilon=1/2\), đầu ra độc lập với đầu vào. Tại \(\varepsilon=1\), bit luôn bị đảo nhưng quan hệ vẫn xác định, nên thông tin không mất: biết quy tắc đảo là có thể khôi phục đầu vào.

“Nhiều lỗi theo cách so sánh trực tiếp hai nhãn” và “ít thông tin về nguồn” không luôn đồng nghĩa. Cần xét cả quy tắc mã hóa và quan hệ có thể suy ra giữa hai biến.

## 11. Thông tin tương hỗ có điều kiện

Với biến thứ ba \(Z\), định nghĩa:

\[
\boxed{
I(X;Y\mid Z)
=\sum_{z:p_Z(z)>0}p_Z(z)I(X;Y\mid Z=z).
}
\]

Trong mỗi nhóm \(Z=z\), ta tính thông tin tương hỗ bằng phân phối chung có điều kiện của \(X,Y\). Vì từng nhóm có thông tin tương hỗ không âm:

\[
I(X;Y\mid Z)\ge0.
\]

Dạng entropy:

\[
I(X;Y\mid Z)=H(X\mid Z)-H(X\mid Y,Z).
\]

Quy tắc chuỗi:

\[
\boxed{I(X;Y,Z)=I(X;Z)+I(X;Y\mid Z).}
\]

Thông tin có điều kiện hỏi về quan hệ còn lại sau khi đã biết \(Z\). Không có bất đẳng thức chung nói nó luôn nhỏ hơn thông tin không điều kiện \(I(X;Y)\).

### 11.1. XOR: hai biến riêng không có thông tin, kết hợp lại có

Cho \(X,Y\) là hai bit công bằng độc lập, đặt:

\[
Z=X\oplus Y.
\]

Mỗi cặp \((X,Y)\), \((X,Z)\), \((Y,Z)\) đều độc lập. Vì vậy:

\[
I(X;Y)=I(X;Z)=I(Y;Z)=0.
\]

Nhưng nếu biết cả \(Y,Z\), ta xác định được \(X=Y\oplus Z\), nên:

\[
I(X;Y,Z)=H(X)=1.
\]

Từ quy tắc chuỗi:

\[
I(X;Y\mid Z)=1.
\]

Độc lập từng đôi không có nghĩa cả ba độc lập đồng thời. Trong lựa chọn thuộc tính, từng thuộc tính riêng có thể không cung cấp thông tin về nhãn nhưng một cặp thuộc tính lại xác định nhãn hoàn toàn.

## 12. Xử lý dữ liệu không tự tạo thêm thông tin về nguồn

Giả sử \(X\to Y\to Z\) tạo thành chuỗi Markov theo nghĩa: sau khi biết \(Y\), phân phối của \(Z\) không còn phụ thuộc thêm vào \(X\).

Một trường hợp quen thuộc là:

\[
Z=g(Y),
\]

với \(g\) là phép xử lý xác định. Khi ấy:

\[
\boxed{I(X;Z)\le I(X;Y).}
\]

Đây là bất đẳng thức xử lý dữ liệu.

### 12.1. Ý tưởng chứng minh

Viết quy tắc chuỗi theo hai thứ tự:

\[
I(X;Y,Z)=I(X;Y)+I(X;Z\mid Y),
\]

\[
I(X;Y,Z)=I(X;Z)+I(X;Y\mid Z).
\]

Giả thiết Markov cho \(I(X;Z\mid Y)=0\). Vì số hạng có điều kiện còn lại không âm:

\[
I(X;Y)=I(X;Z)+I(X;Y\mid Z)\ge I(X;Z).
\]

### 12.2. Cách đọc trong phần mềm

Nếu \(Y\) là một số đo và \(Z\) là số đo đã chia thành các khoảng, việc gộp khoảng không thể làm tăng thông tin thật của dữ liệu đó về \(X\) trong cùng mô hình.

Điều này không nói mọi cách gộp đều làm giảm hiệu quả của một thuật toán học từ mẫu hữu hạn. Gộp có thể giảm độ phức tạp hoặc giúp ước lượng ổn định hơn. Thông tin của phân phối và khả năng khai thác thông tin với dữ liệu, mô hình, chi phí tính toán hạn chế là các vấn đề khác nhau.

Một phép đổi nhãn một–một ở từng biến giữ nguyên thông tin tương hỗ, vì không làm mất khả năng khôi phục giá trị gốc.

## 13. Diễn giải mức độ phụ thuộc cần giữ thang đo

Thông tin tương hỗ có cùng đơn vị với entropy, nhưng không phải một hệ số chuẩn hóa nằm trong \([-1,1]\).

Giá trị 0,5 bit có thể là:

- Một nửa entropy của một bit công bằng.
- Một phần rất nhỏ entropy của một biến có rất nhiều giá trị.

Vì vậy nên báo cả entropy hoặc cấu trúc biến khi so sánh mức độ phụ thuộc giữa những bài toán khác nhau.

Có nhiều cách chuẩn hóa, chẳng hạn chia cho \(\min(H(X),H(Y))\) khi mẫu số dương. Chúng trả lời những câu hỏi tỷ lệ khác nhau và không phải tất cả đều trùng nhau. Nếu một entropy bằng 0, những tỷ số đó có thể không được định nghĩa.

Không tự đọc “0,5 bit” thành “tương quan 50%”, “dự báo đúng 50%” hoặc “giải thích 50% phương sai”. Không có phép đổi chung như vậy cho mọi phân phối.

Thông tin tương hỗ dương nói có phụ thuộc trong phân phối. Nó không tự cung cấp thuật toán dự báo tối ưu hoặc một xác suất phân loại đúng cụ thể.

## 14. Tính từ bảng xác suất hoặc tần số

Với một bảng chung hữu hạn, quy trình tính là:

1. Kiểm tra các xác suất không âm và tổng bằng 1.
2. Cộng hàng, cột để lấy hai phân phối biên.
3. Bỏ qua những ô có xác suất chung bằng 0.
4. Tính \(p_{x,y}\log_2(p_{x,y}/(p_xp_y))\) ở mỗi ô còn lại.
5. Cộng các đóng góp và kiểm tra cận entropy.

Với dữ liệu phân loại được quan sát, có thể thay xác suất bằng tần suất. Đoạn mã sau tính thông tin tương hỗ của **phân phối thực nghiệm**:

```python
import math
from collections import Counter


def empirical_mutual_information(xs, ys):
    x_values = list(xs)
    y_values = list(ys)
    if len(x_values) != len(y_values) or len(x_values) == 0:
        raise ValueError("Cần hai dãy ghép cặp cùng độ dài và không rỗng")

    # Giả thiết: các nhãn có thể dùng làm khóa từ điển.
    n = len(x_values)
    x_counts = Counter(x_values)
    y_counts = Counter(y_values)
    joint_counts = Counter(zip(x_values, y_values))

    contributions = []
    for (x, y), count in joint_counts.items():
        joint_probability = count / n
        ratio = (count * n) / (x_counts[x] * y_counts[y])
        contributions.append(joint_probability * math.log2(ratio))

    return math.fsum(contributions)


xs = [0] * 5 + [1] * 5
ys = [0, 0, 0, 0, 1, 0, 1, 1, 1, 1]

print(empirical_mutual_information(xs, ys))
# Khoảng 0.2780719051 bit.
```

Hai dãy phải giữ đúng ghép cặp theo cùng một đơn vị quan sát. Nếu sắp xếp từng dãy riêng trước khi ghép, ta đã đổi bảng chung và có thể tạo phụ thuộc giả.

Với giả thiết thao tác bảng băm có thời gian trung bình hằng số, việc đếm và cộng qua các ô quan sát được dùng \(O(n)\) thời gian và bộ nhớ không vượt \(O(n)\). Chi phí thực tế còn phụ thuộc biểu diễn nhãn và số ô khác nhau.

Do làm tròn dấu phẩy động, một kết quả lý thuyết bằng 0 có thể xuất hiện như một số âm rất nhỏ. Cần phân biệt sai số số học với một giá trị âm đáng kể do lỗi tính hoặc dữ liệu xác suất không hợp lệ.

## 15. Ước lượng từ mẫu không giống biết chính xác thông tin tương hỗ thật

Tần suất mẫu là một phân phối hợp lệ, nên có thể tính thông tin tương hỗ của chính phân phối đó. Nhưng muốn suy ra thông tin tương hỗ của quá trình sinh dữ liệu, phải xét bất định và thiên lệch ước lượng.

### 15.1. Mẫu hữu hạn có thể trông phụ thuộc dù nguồn thật độc lập

Hai biến độc lập trong tổng thể vẫn có thể tạo một bảng mẫu không đúng bằng tích các biên mẫu. Ước lượng bằng cách thế tần suất trực tiếp có thể dương ngay dưới mô hình độc lập và thường có thiên lệch dương trong các bài toán phân loại hữu hạn quen thuộc.

Không đặt một ngưỡng tùy ý “lớn hơn 0 thì có phụ thuộc thật” mà bỏ qua cỡ mẫu và số nhãn.

### 15.2. Nhãn hiếm và số nhóm lớn

Nếu số tổ hợp giá trị lớn so với số quan sát, bảng có nhiều ô ít dữ liệu. Phân phối thực nghiệm có thể phản ánh mạnh các ngẫu nhiên của mẫu.

Ví dụ, nếu một mã định danh khác nhau ở mỗi dòng, biết mã trong chính bảng quan sát xác định được nhãn của dòng đó. Thông tin tương hỗ thực nghiệm với nhãn có thể bằng entropy nhãn, dù mã không có giá trị dự báo đáng tin cậy cho những đơn vị mới chưa gặp.

Không dùng kết quả đó như bằng chứng rằng một thuộc tính đã học được quy luật khái quát.

### 15.3. Chia khoảng cho dữ liệu số

Muốn dùng công thức bảng cho thời gian liên tục, có thể chia khoảng rồi tạo biến nhãn khoảng. Khi đó đang đo thông tin giữa các biến đã chia khoảng, không phải tự động đo thông tin tương hỗ liên tục ban đầu.

Ranh giới khoảng, số khoảng và cỡ mẫu đều ảnh hưởng ước lượng. Chia quá nhỏ có thể làm bảng thưa; chia quá lớn có thể bỏ mất cấu trúc phụ thuộc.

### 15.4. Kiểm tra phụ thuộc cần một quy trình suy luận

Có thể đánh giá mức thông tin thực nghiệm dưới mô hình không phụ thuộc bằng một phép hoán vị phù hợp, nhưng cần giả thiết trao đổi hoặc thiết kế biện minh việc hoán vị. Không trộn tùy ý dữ liệu có cụm hoặc thứ tự thời gian rồi coi mọi nhãn có thể đổi chỗ độc lập.

Nếu khảo sát nhiều thuộc tính rồi chỉ báo thuộc tính có thông tin cao nhất, phải tính đến quá trình lựa chọn và nhiều phép so sánh. Giá trị lớn nhất quan sát trong nhiều cơ hội không có cùng ý nghĩa với một giá trị được kiểm tra theo kế hoạch từ trước.

## 16. Phụ thuộc không chứng minh nhân quả

Nếu \(I(X;Y)>0\), phân phối chung không phân tích được thành tích các biên. Kết luận này không phân biệt được những khả năng như:

- \(X\) ảnh hưởng tới \(Y\).
- \(Y\) ảnh hưởng tới \(X\).
- Một yếu tố chung ảnh hưởng cả hai.
- Cách thu thập hoặc lọc mẫu tạo ra quan hệ quan sát.

Ví dụ, tải hệ thống cao có thể đồng thời làm tăng độ trễ và số lần thử lại. Thông tin tương hỗ giữa độ trễ và số lần thử lại không tự chứng minh thao tác thử lại là nguyên nhân duy nhất làm chậm.

Đối xứng \(I(X;Y)=I(Y;X)\) cũng cho thấy đại lượng này tự nó không chọn chiều nguyên nhân. Muốn suy luận tác động cần thiết kế thí nghiệm hoặc những giả thiết nhân quả bổ sung.

Thông tin tương hỗ có điều kiện giúp mô tả quan hệ trong những nhóm đã biết một biến khác, nhưng không phải một phép tự động loại bỏ mọi yếu tố gây nhiễu. Điều kiện hóa có thể làm giảm hoặc tăng phụ thuộc, như ví dụ XOR đã cho thấy về mặt toán học.

## 17. Lưu ý khi mở rộng sang biến liên tục

Nếu cặp \((X,Y)\) có mật độ chung phù hợp, thông tin tương hỗ có thể viết bằng tích phân:

\[
I(X;Y)
=\iint f_{X,Y}(x,y)
\log_2\frac{f_{X,Y}(x,y)}{f_X(x)f_Y(y)}\,dx\,dy,
\]

khi được hiểu với các điều kiện tích phân cần thiết. Nó vẫn là một độ phân kỳ KL và không âm, nhưng có thể vô hạn.

Không thay máy móc entropy rời rạc bằng các biểu thức mật độ rồi giữ mọi cận theo cùng cách. Entropy vi phân có những tính chất khác, gồm khả năng âm và thay đổi theo đơn vị đo; các hiệu entropy chỉ được sử dụng khi điều kiện tồn tại cho phép.

Một quan hệ xác định liên tục có thể không có mật độ chung hai chiều. Ví dụ, \(Y=X\) với \(X\) liên tục làm mọi cặp nằm trên đường chéo; không được tự giả sử có một mật độ thông thường trên cả mặt phẳng. Với một biến liên tục không có khối xác suất tại điểm, quan hệ sao chép chính xác có thể cho thông tin tương hỗ vô hạn trong định nghĩa tổng quát.

Những lưu ý này không cần để tính các bảng hữu hạn của bài, nhưng giúp tránh mở rộng công thức vượt giả thiết của nó.

## 18. Quy trình sử dụng thông tin tương hỗ

1. Xác định hai biến, đơn vị quan sát và cùng một mô hình xác suất.
2. Xây phân phối chung, không chỉ hai biên riêng lẻ.
3. Chọn cơ số logarit và ghi đơn vị.
4. Tính bằng tỷ số phân phối hoặc hiệu entropy với điều kiện hữu hạn phù hợp.
5. Kiểm tra không âm, đối xứng và cận trên bởi hai entropy trong trường hợp rời rạc hữu hạn.
6. Nếu dùng dữ liệu mẫu, tách giá trị thực nghiệm khỏi tham số của tổng thể và đánh giá ảnh hưởng số nhóm, cỡ mẫu, lựa chọn thuộc tính.
7. Khi xét nhiều biến, kiểm tra vai trò thông tin có điều kiện và tương tác giữa các thuộc tính.
8. Diễn giải là phụ thuộc thống kê hoặc giảm bất định trung bình, không tự đổi thành dấu tương quan, tỷ lệ dự báo đúng hoặc chiều nhân quả.

## 19. Bài tập tự kiểm tra

### Bài 1: hai bit độc lập

Hai bit công bằng độc lập có mỗi cặp xác suất \(1/4\). Tính \(I(X;Y)\).

**Gợi ý lời giải:** Mọi tỷ số \(p_{x,y}/(p_xp_y)\) bằng 1, nên mọi logarit bằng 0. Thông tin tương hỗ bằng 0.

### Bài 2: bản sao xác định

\(X\) đều trên tám giá trị và \(Y=X\). Tính thông tin tương hỗ theo bit.

**Gợi ý lời giải:** \(H(X)=3\), \(H(X\mid Y)=0\), nên \(I(X;Y)=3\) bit. Nó không bị chặn bởi 1.

### Bài 3: phép gộp

\(X\) đều trên \(\{1,2,3,4\}\), \(Y\) chỉ báo \(X\) chẵn. Tính \(I(X;Y)\).

**Gợi ý lời giải:** \(Y\) là hàm của \(X\) và là bit công bằng. Do đó \(I(X;Y)=H(Y)=1\) bit, trong khi \(H(X)=2\) bit.

### Bài 4: thông tin điểm âm

Trong bảng có các ô đường chéo 0,4 và ngoài đường chéo 0,1, vì sao thông tin điểm ở một ô ngoài đường chéo âm nhưng thông tin tương hỗ vẫn dương?

**Gợi ý lời giải:** Tỷ số của ô là \(0{,}1/0{,}25=0{,}4<1\), nên logarit âm. Thông tin tương hỗ là trung bình trên mọi ô; các đóng góp tổng hợp cho khoảng 0,2781 bit và không âm theo bất đẳng thức KL.

### Bài 5: không tương quan

Cho \(X\) đều trên \(\{-1,0,1\}\), \(Y=X^2\). Hiệp phương sai bằng 0 có đủ để suy ra thông tin tương hỗ bằng 0 không?

**Gợi ý lời giải:** Không. \(Y\) được xác định từ \(X\), nên thông tin tương hỗ bằng \(H(Y)=h_2(1/3)>0\).

### Bài 6: lựa chọn thuộc tính theo từng biến

Nhãn \(Z=X\oplus Y\), trong đó \(X,Y\) là hai bit công bằng độc lập. Nếu chỉ giữ thuộc tính có thông tin tương hỗ riêng với nhãn lớn hơn 0, điều gì xảy ra?

**Gợi ý lời giải:** Cả hai thuộc tính có thể bị loại vì \(I(X;Z)=I(Y;Z)=0\). Nhưng cặp \((X,Y)\) xác định nhãn hoàn toàn. Lọc từng biến có thể bỏ sót tương tác.

## 20. Những điều cần nắm vững

Thông tin tương hỗ so sánh phân phối chung với tích các biên và cũng bằng mức giảm entropy trung bình khi biết biến còn lại. Với hai biến rời rạc hữu hạn, nó không âm, đối xứng, bằng 0 đúng khi độc lập và không vượt entropy của từng biến.

Đại lượng này phát hiện được phụ thuộc phi tuyến nhưng không cho dấu hoặc chiều nhân quả. Khi tính từ dữ liệu, cần giữ ghép cặp, phân biệt giá trị thực nghiệm với quan hệ tổng thể và xem xét tác động của số nhóm, mẫu hữu hạn cũng như sự kết hợp giữa nhiều thuộc tính.
