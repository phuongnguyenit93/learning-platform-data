# Hàm của biến ngẫu nhiên và phân phối kết quả

Một chương trình thường không dùng trực tiếp giá trị ngẫu nhiên ban đầu. Nó có thể lấy phần dư, bình phương sai số, đổi đơn vị thời gian, làm tròn kết quả hoặc giới hạn một đại lượng vào một khoảng. Mỗi phép biến đổi như vậy tạo ra một biến ngẫu nhiên mới với phân phối có thể khác đáng kể.

Nếu \(X\) là biến ngẫu nhiên và \(g\) là một hàm xác định phù hợp, đặt

\[
Y=g(X).
\]

Muốn biết phân phối của \(Y\), không chỉ thay tên \(x\) thành \(y\) trong công thức của \(X\). Ta phải xác định những giá trị đầu vào nào dẫn tới từng giá trị hoặc từng vùng đầu ra, rồi chuyển đúng lượng xác suất sang đó.

Bài học trình bày một nguyên tắc chung, cách tính cho biến rời rạc, phương pháp dùng CDF và các công thức đổi mật độ trong trường hợp liên tục.

## 1. Biến đổi là xác định, kết quả vẫn ngẫu nhiên

Biến ngẫu nhiên \(X\) là hàm từ không gian mẫu tới các giá trị số. Khi áp dụng thêm \(g\), ta có phép hợp hàm:

\[
\Omega\xrightarrow{X}\mathbb R\xrightarrow{g}\mathbb R.
\]

Với mỗi kết quả cơ bản \(\omega\):

\[
Y(\omega)=g(X(\omega)).
\]

Không cần thêm một lần chọn ngẫu nhiên mới để \(Y\) là biến ngẫu nhiên. Sự ngẫu nhiên của \(Y\) đến từ sự ngẫu nhiên của \(X\).

Ví dụ:

| Biến đầu vào \(X\) | Hàm \(g\) | Biến kết quả \(Y\) |
|---|---|---|
| Thời gian tính bằng giây | \(g(x)=1000x\) | Thời gian tính bằng mili giây |
| Sai số có dấu | \(g(x)=x^2\) | Bình phương sai số |
| Số nguyên được chọn | \(g(x)=x\bmod m\) | Nhãn trong \(m\) nhóm |
| Một giá trị đo | \(g(x)=\lfloor x\rfloor\) | Giá trị sau khi lấy phần nguyên |
| Thời gian chờ tính toán | \(g(x)=\max(0,x)\) | Giá trị không âm sau khi chặn dưới |

Trong các công thức cơ sở, ta giả sử \(g\) đủ thích hợp để các tập điều kiện cần dùng là biến cố, chẳng hạn các hàm liên tục hoặc hàm từng đoạn thông thường. Cũng phải bảo đảm \(g(X)\) được xác định trong mô hình; ví dụ, không tùy ý dùng \(\log X\) khi \(X\) có thể âm với xác suất dương.

## 2. Nguyên tắc chung: tìm tiền ảnh của vùng đầu ra

Với một tập giá trị \(B\), ta có:

\[
\{Y\in B\}=\{g(X)\in B\}
=\{X\in g^{-1}(B)\},
\]

trong đó

\[
g^{-1}(B)=\{x:g(x)\in B\}
\]

là **tiền ảnh** của \(B\).

Do đó:

\[
\boxed{P(Y\in B)=P(X\in g^{-1}(B)).}
\]

Ký hiệu \(g^{-1}(B)\) không đòi hỏi \(g\) có hàm ngược. Nó chỉ là tập tất cả đầu vào tạo ra đầu ra nằm trong \(B\).

Ví dụ, với \(g(x)=x^2\), tiền ảnh của đoạn \([0,4]\) là \([-2,2]\). Hàm bình phương không một–một trên toàn trục, nhưng tiền ảnh vẫn được xác định rõ.

Nguyên tắc này dùng được cho cả biến rời rạc, liên tục và các phân phối có phần điểm lẫn phần liên tục.

## 3. Biến rời rạc: cộng xác suất của các đầu vào cùng kết quả

Giả sử \(X\) rời rạc với hàm khối xác suất

\[
p_X(x)=P(X=x).
\]

Với \(Y=g(X)\):

\[
\boxed{
p_Y(y)=P(Y=y)
=\sum_{x:g(x)=y}p_X(x).
}
\]

Nếu không có đầu vào khả dĩ nào cho kết quả \(y\), xác suất bằng \(0\).

### 3.1. Quy trình lập bảng

1. Liệt kê các giá trị \(x\) của \(X\) và xác suất của chúng.
2. Tính \(g(x)\) ở mỗi dòng.
3. Gộp các dòng có cùng giá trị \(g(x)\).
4. Cộng xác suất của những dòng được gộp.
5. Kiểm tra phân phối đầu ra không âm và có tổng bằng \(1\).

Không chia đều lại xác suất cho các đầu ra khác nhau. Cơ chế biến đổi quyết định xác suất, không phải số nhãn xuất hiện sau khi biến đổi.

### 3.2. Ví dụ bình phương một biến rời rạc

Cho phân phối của \(X\):

| \(x\) | -2 | -1 | 0 | 1 | 2 |
|---|---:|---:|---:|---:|---:|
| \(p_X(x)\) | 0,1 | 0,2 | 0,1 | 0,3 | 0,3 |
| \(g(x)=x^2\) | 4 | 1 | 0 | 1 | 4 |

Đầu ra chỉ có các giá trị \(0,1,4\). Gộp xác suất:

\[
P(Y=0)=P(X=0)=0{,}1,
\]

\[
P(Y=1)=P(X=-1)+P(X=1)=0{,}2+0{,}3=0{,}5,
\]

\[
P(Y=4)=P(X=-2)+P(X=2)=0{,}1+0{,}3=0{,}4.
\]

Phân phối kết quả:

| \(y\) | 0 | 1 | 4 |
|---|---:|---:|---:|
| \(p_Y(y)\) | 0,1 | 0,5 | 0,4 |

Tổng bằng \(1\). Hàm bình phương đã làm mất thông tin về dấu: từ \(Y=1\) không thể biết chắc \(X=-1\) hay \(X=1\).

## 4. Phép biến đổi không bảo toàn đồng đều

Giả sử \(X\) được chọn đều từ

\[
\{0,1,2,3,4,5,6,7\}.
\]

Đặt \(Y=X\bmod3\). Ta có:

\[
\{x:g(x)=0\}=\{0,3,6\},
\]

\[
\{x:g(x)=1\}=\{1,4,7\},
\]

\[
\{x:g(x)=2\}=\{2,5\}.
\]

Do đó:

\[
P(Y=0)=\frac38,\quad
P(Y=1)=\frac38,\quad
P(Y=2)=\frac28.
\]

Đầu vào đều nhưng đầu ra không đều, vì các tiền ảnh có kích thước khác nhau.

Nếu \(X\) đều trên một tập hữu hạn và \(g\) ánh xạ tới một tập đầu ra hữu hạn, đầu ra đều trên tập ảnh khi mọi giá trị đầu ra có cùng số đầu vào tương ứng. Đây là một tiêu chí có thể kiểm tra bằng phép đếm.

Nếu xác suất các đầu vào không bằng nhau, phải so sánh tổng xác suất trong mỗi tiền ảnh, không chỉ đếm số phần tử.

## 5. Mã minh họa cho phân phối hữu hạn

Đoạn mã dưới đây gộp xác suất bằng một từ điển. Dùng phân số giúp giữ các giá trị chính xác trong ví dụ:

```python
from fractions import Fraction


def transform_pmf(pmf, transform):
    result = {}
    for x, probability in pmf.items():
        y = transform(x)
        result[y] = result.get(y, Fraction(0)) + probability
    return result


pmf_x = {
    -2: Fraction(1, 10),
    -1: Fraction(2, 10),
     0: Fraction(1, 10),
     1: Fraction(3, 10),
     2: Fraction(3, 10),
}

pmf_y = transform_pmf(pmf_x, lambda x: x * x)

for y in sorted(pmf_y):
    print(y, pmf_y[y])

# 0 1/10
# 1 1/2
# 4 2/5
```

Thuật toán giả sử bảng đầu vào đã là phân phối hợp lệ. Với \(k\) giá trị đầu vào, thao tác gộp dùng thời gian trung bình \(O(k)\) theo giả thiết tra cứu từ điển có thời gian trung bình hằng số. Việc sắp xếp đầu ra để hiển thị là bước riêng, có thể tốn \(O(r\log r)\) với \(r\) là số giá trị đầu ra khác nhau.

Nếu các giá trị đầu ra là số thực tính gần đúng, cần xác định quy tắc làm tròn hoặc chia nhóm trước khi dùng chúng làm khóa nếu mục tiêu là gộp những giá trị gần nhau. Bình đẳng số học trong mô hình và bình đẳng của các biểu diễn dấu phẩy động không phải lúc nào cũng trùng nhau.

## 6. Phương pháp dùng hàm phân phối tích lũy

Với mọi biến ngẫu nhiên thực \(Y\), CDF được định nghĩa bởi:

\[
F_Y(y)=P(Y\le y).
\]

Nếu \(Y=g(X)\):

\[
\boxed{F_Y(y)=P(g(X)\le y).}
\]

Ta giải bất đẳng thức \(g(x)\le y\) theo \(x\), rồi dùng phân phối đã biết của \(X\).

Phương pháp CDF đặc biệt hữu ích khi:

- Hàm biến đổi không một–một.
- Miền giá trị đầu ra cần chia thành nhiều trường hợp.
- Phép biến đổi tạo ra phần xác suất tại một điểm.
- Muốn suy ra mật độ sau khi đã có CDF.

Nếu \(Y\) có mật độ, có thể lấy đạo hàm CDF ở những điểm thích hợp:

\[
f_Y(y)=F_Y'(y).
\]

Nếu CDF có bước nhảy, phải giữ khối xác suất tại điểm nhảy; không thể mô tả toàn bộ phân phối chỉ bằng đạo hàm thông thường.

## 7. Hàm tăng và hàm giảm cần xử lý chiều bất đẳng thức khác nhau

### 7.1. Hàm tăng nghiêm ngặt

Nếu \(g\) tăng nghiêm ngặt trên miền của \(X\), thì với \(y\) trong miền ảnh:

\[
g(X)\le y
\quad\Longleftrightarrow\quad
X\le g^{-1}(y).
\]

Do đó:

\[
\boxed{F_Y(y)=F_X(g^{-1}(y)).}
\]

Ngoài miền ảnh, CDF bằng \(0\) hoặc \(1\) theo vị trí của \(y\).

### 7.2. Hàm giảm nghiêm ngặt

Nếu \(g\) giảm nghiêm ngặt:

\[
g(X)\le y
\quad\Longleftrightarrow\quad
X\ge g^{-1}(y).
\]

Với \(X\) có phân phối liên tục không có xác suất tại điểm:

\[
F_Y(y)=1-F_X(g^{-1}(y)).
\]

Với một phân phối tổng quát, phải giữ đúng đầu mút:

\[
P(X\ge a)=1-P(X<a),
\]

không mặc nhiên thay \(P(X<a)\) bằng \(F_X(a)\) nếu \(P(X=a)>0\).

Cách an toàn là giải biến cố trước, rồi mới thay công thức CDF phù hợp.

## 8. Biến đổi một–một của biến có mật độ

Giả sử \(X\) có mật độ \(f_X\), và \(g\) đơn điệu nghiêm ngặt, khả vi với đạo hàm không bằng không trên miền đang xét. Khi đó mật độ đầu ra có dạng:

\[
\boxed{
f_Y(y)
=f_X(g^{-1}(y))
\left|\frac{d}{dy}g^{-1}(y)\right|,
}
\]

trên miền ảnh, và bằng \(0\) ngoài miền đó.

Tương đương, nếu \(x=g^{-1}(y)\):

\[
f_Y(y)=\frac{f_X(x)}{|g'(x)|}.
\]

Hệ số đạo hàm điều chỉnh độ rộng: phép biến đổi có thể kéo giãn hoặc nén các khoảng, còn lượng xác suất phải được bảo toàn.

### 8.1. Biến đổi tuyến tính

Với

\[
Y=aX+b,\qquad a\ne0,
\]

ta có:

\[
\boxed{
f_Y(y)=\frac1{|a|}f_X\left(\frac{y-b}{a}\right).
}
\]

Nếu \(X\) là giây và \(Y=1000X\) là mili giây, trục giá trị rộng gấp 1.000 lần, nên mật độ thấp đi 1.000 lần.

Nếu \(a=0\), biến đầu ra là hằng \(b\), có xác suất \(1\) tại một điểm. Trường hợp đó không dùng công thức chia cho \(|a|\) và không có mật độ thông thường trên trục số.

### 8.2. Ví dụ hàm mũ

Cho \(X\) đều trên \([0,1]\), đặt \(Y=e^X\). Miền ảnh là \([1,e]\). Hàm ngược là \(\log y\), đạo hàm \(1/y\). Vì vậy:

\[
f_Y(y)=
\begin{cases}
\dfrac1y,&1<y<e,\\
0,&\text{ngoài khoảng đó}.
\end{cases}
\]

Tổng diện tích:

\[
\int_1^e\frac1y\,dy=1.
\]

Đầu ra không đều trên \([1,e]\), dù đầu vào đều. Phép mũ kéo giãn các khoảng ở phía lớn mạnh hơn, nên mật độ bị điều chỉnh theo hệ số \(1/y\).

## 9. Hàm nhiều–một: phải cộng đóng góp từ nhiều nhánh

Với \(g(x)=x^2\), một giá trị \(y>0\) có thể được tạo bởi hai đầu vào:

\[
x=\sqrt y\qquad\text{hoặc}\qquad x=-\sqrt y.
\]

Chỉ chọn một nhánh sẽ làm mất một phần xác suất nếu cả hai đầu vào đều thuộc miền của \(X\).

Trong những trường hợp từng nhánh đơn điệu và khả vi thích hợp, nếu các nghiệm của \(g(x)=y\) là \(x_1,\ldots,x_k\), với đạo hàm khác không, mật độ được tính bằng:

\[
\boxed{
f_Y(y)=\sum_{i=1}^{k}\frac{f_X(x_i)}{|g'(x_i)|}.
}
\]

Chỉ cộng những nghiệm nằm trong miền phân bố của \(X\). Công thức này áp dụng tại các giá trị đều đặn mà các điều kiện biến đổi nhánh được thỏa mãn; các điểm đạo hàm bằng không cần xử lý riêng, thường bằng CDF hoặc xét giới hạn.

Công thức nhiều nhánh là phiên bản mật độ của quy tắc rời rạc: mọi đầu vào dẫn tới cùng đầu ra đều phải đóng góp.

## 10. Ví dụ đầy đủ: bình phương biến đều trên đoạn đối xứng

Cho

\[
X\sim\operatorname{Uniform}[-1,1],
\qquad
Y=X^2.
\]

Mật độ đầu vào bằng \(1/2\) trên \([-1,1]\). Miền giá trị của \(Y\) là \([0,1]\).

### 10.1. Dùng CDF

Nếu \(y<0\), \(F_Y(y)=0\).

Nếu \(0\le y\le1\):

\[
\begin{aligned}
F_Y(y)
&=P(X^2\le y)\\
&=P(-\sqrt y\le X\le\sqrt y)\\
&=\frac{2\sqrt y}{2}\\
&=\sqrt y.
\end{aligned}
\]

Nếu \(y>1\), \(F_Y(y)=1\). Vì vậy:

\[
F_Y(y)=
\begin{cases}
0,&y<0,\\
\sqrt y,&0\le y\le1,\\
1,&y>1.
\end{cases}
\]

### 10.2. Suy ra mật độ

Với \(0<y<1\):

\[
\boxed{f_Y(y)=\frac1{2\sqrt y}.}
\]

Ngoài khoảng đó, có thể lấy mật độ bằng \(0\). Giá trị riêng tại đầu mút không làm thay đổi phân phối.

Mật độ tăng không bị chặn khi \(y\) tiến về 0 từ bên phải, nhưng vẫn có tổng diện tích hữu hạn:

\[
\int_0^1\frac1{2\sqrt y}\,dy
=[\sqrt y]_0^1=1.
\]

Vì vậy, mật độ không bị chặn không đồng nghĩa phân phối không hợp lệ.

### 10.3. Kiểm tra bằng công thức hai nhánh

Với \(0<y<1\), cả \(\sqrt y\) và \(-\sqrt y\) đều ở miền đầu vào. Đạo hàm \(g'(x)=2x\). Do đó:

\[
f_Y(y)
=\frac{1/2}{2\sqrt y}
+\frac{1/2}{2\sqrt y}
=\frac1{2\sqrt y}.
\]

Nếu bỏ nhánh âm, kết quả chỉ có tổng diện tích \(1/2\), báo hiệu thiếu xác suất.

### 10.4. Một xác suất cụ thể

\[
P(Y\le0{,}25)=F_Y(0{,}25)=0{,}5.
\]

Kiểm tra ở đầu vào:

\[
X^2\le0{,}25
\quad\Longleftrightarrow\quad
-0{,}5\le X\le0{,}5.
\]

Khoảng này dài 1 trên tổng độ dài 2, nên xác suất đúng bằng \(1/2\).

## 11. Hàm biến đổi có thể tạo ra xác suất tại một điểm

Không phải biến đầu vào có mật độ thì đầu ra cũng có mật độ thông thường.

Cho \(X\) đều trên \([-1,1]\), đặt

\[
Y=\max(0,X).
\]

Toàn bộ đoạn đầu vào \([-1,0]\) bị gộp về một giá trị \(0\). Vì vậy:

\[
\boxed{P(Y=0)=P(X\le0)=\frac12.}
\]

Trên phần \(0<Y<1\), phép biến đổi giữ nguyên giá trị, nên phần liên tục có mật độ bằng \(1/2\).

CDF đầy đủ là:

\[
F_Y(y)=
\begin{cases}
0,&y<0,\\
\dfrac{1+y}{2},&0\le y<1,\\
1,&y\ge1.
\end{cases}
\]

CDF nhảy từ 0 lên \(1/2\) tại \(0\). Tổng phân phối gồm:

- Khối xác suất \(1/2\) tại điểm 0.
- Phần liên tục có tổng xác suất \(1/2\) trên \((0,1)\).

Chỉ lấy đạo hàm CDF trên \((0,1)\) rồi coi đó là toàn bộ mật độ sẽ bỏ mất một nửa xác suất.

Đây là cấu trúc thường cần lưu ý khi chặn giá trị, áp ngưỡng hoặc gộp cả một vùng về một nhãn đặc biệt.

## 12. Làm tròn có thể biến liên tục thành rời rạc

Cho \(X\) có mật độ \(f_X\), và

\[
Y=\lfloor X\rfloor.
\]

Với mỗi số nguyên \(k\):

\[
Y=k\quad\Longleftrightarrow\quad k\le X<k+1.
\]

Do đó:

\[
\boxed{P(Y=k)=\int_k^{k+1}f_X(x)\,dx.}
\]

Đầu ra là biến rời rạc, dù đầu vào có mật độ.

Ví dụ, nếu \(X\) đều trên \([0,3]\), thì \(Y\) nhận các giá trị 0, 1, 2 với xác suất \(1/3\) mỗi giá trị. Giá trị 3 chỉ xuất hiện khi \(X=3\), một biến cố có xác suất bằng không, nên không mang khối xác suất dương.

Nếu dùng quy tắc làm tròn tới số nguyên gần nhất, các tiền ảnh thường là các khoảng độ rộng 1 quanh số nguyên. Phải mô tả đúng quy tắc, đặc biệt nếu đầu vào có khối xác suất ở những điểm biên.

Việc gọi chung là “làm tròn” mà không phân biệt lấy phần nguyên, làm tròn gần nhất hoặc làm tròn lên có thể tạo ra các phân phối khác nhau.

## 13. Chiều ngược: tạo phân phối bằng biến đổi một biến đều

Biến đổi không chỉ dùng để phân tích đầu ra; nó còn dùng để tạo mẫu có phân phối mong muốn.

Giả sử \(U\) đều trên \([0,1]\), đặt

\[
Y=\sqrt U.
\]

Với \(0\le y\le1\):

\[
\begin{aligned}
P(Y\le y)
&=P(\sqrt U\le y)\\
&=P(U\le y^2)\\
&=y^2.
\end{aligned}
\]

Do đó \(Y\) có CDF \(F_Y(y)=y^2\) trên \([0,1]\), và mật độ

\[
f_Y(y)=2y\qquad(0<y<1).
\]

Một phép lấy căn đã biến đầu vào đều thành phân phối có mật độ tăng tuyến tính.

Đây là một ví dụ của phương pháp biến đổi ngược: nếu một CDF liên tục và tăng nghiêm ngặt trên miền phù hợp có hàm ngược, áp dụng hàm ngược đó lên biến đều sẽ tạo phân phối mong muốn. Với CDF tổng quát, cần dùng khái niệm hàm ngược tổng quát thay vì mặc nhiên giả sử nghịch đảo thông thường luôn tồn tại.

## 14. Biết phân phối đầu ra chưa khôi phục được đầu vào từng lần

Nếu \(g\) không một–một, đầu ra mất một phần thông tin.

Trong ví dụ bình phương, \(Y=1\) có thể đến từ \(X=-1\) hoặc \(X=1\). Với bảng rời rạc ở trên:

\[
P(X=-1\mid Y=1)=\frac{0{,}2}{0{,}5}=0{,}4,
\]

\[
P(X=1\mid Y=1)=\frac{0{,}3}{0{,}5}=0{,}6.
\]

Không được tự chia đều giữa hai nghiệm chỉ vì có hai nghiệm. Xác suất ngược phụ thuộc xác suất ban đầu của chúng.

Ngay cả khi có thể xác định phân phối đầu ra hoàn toàn, điều đó không đồng nghĩa có thể đảo lại từng giá trị đầu vào. Phân phối và khả năng khôi phục thông tin là hai câu hỏi khác nhau.

## 15. Kỳ vọng của kết quả không phải luôn là hàm của kỳ vọng

Nếu kỳ vọng cần dùng tồn tại, có thể tính trực tiếp:

\[
\mathbb E[g(X)]=\sum_xg(x)p_X(x)
\]

trong trường hợp rời rạc, hoặc

\[
\mathbb E[g(X)]=\int_{-\infty}^{\infty}g(x)f_X(x)\,dx
\]

khi \(X\) có mật độ và điều kiện tích phân phù hợp.

Không cần tìm riêng phân phối của \(Y\) nếu mục tiêu chỉ là tính kỳ vọng đó. Tuy nhiên:

\[
\mathbb E[g(X)]\ne g(\mathbb E[X])
\]

nói chung.

Ví dụ, \(X\) nhận \(-1\) và \(1\) với xác suất \(1/2\) mỗi giá trị. Khi đó:

\[
\mathbb E[X]=0,
\qquad
(\mathbb E[X])^2=0,
\]

nhưng \(X^2=1\) trong mọi trường hợp, nên

\[
\mathbb E[X^2]=1.
\]

Với hàm tuyến tính \(g(x)=ax+b\), tính tuyến tính của kỳ vọng cho \(\mathbb E[g(X)]=a\mathbb E[X]+b\). Không mở rộng kết luận đó sang mọi hàm phi tuyến.

## 16. Quy trình chọn phương pháp

| Tình huống | Phương pháp phù hợp |
|---|---|
| Đầu vào rời rạc có bảng hữu hạn | Tính \(g(x)\), gộp các giá trị trùng và cộng xác suất |
| Biến đổi đơn điệu của biến có mật độ | Dùng CDF hoặc công thức đạo hàm của hàm ngược |
| Biến đổi không một–một | Chia nhánh hoặc giải tiền ảnh bằng CDF |
| Hàm gộp cả một khoảng về một điểm | Giữ riêng khối xác suất tại điểm đó |
| Làm tròn hoặc chia khoảng | Tính xác suất trên từng tiền ảnh |
| Chỉ cần xác suất một vùng đầu ra | Chuyển trực tiếp về tiền ảnh, không nhất thiết dựng toàn phân phối |
| Chỉ cần kỳ vọng của hàm | Cộng hoặc tích phân \(g(x)\) theo phân phối đầu vào khi đủ điều kiện |

Dù dùng phương pháp nào, nên kiểm tra:

1. Miền giá trị đầu ra có đúng không?
2. Có bỏ sót nhánh đầu vào nào không?
3. Xác suất hoặc mật độ có không âm không?
4. Tổng xác suất, gồm cả phần tại điểm nếu có, đã bằng \(1\) chưa?
5. Có trường hợp biên mà công thức chia cho 0 hoặc hàm không được định nghĩa không?

## 17. Những lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Thay \(x\) bằng \(y\) trong PMF hoặc PDF | Xác định tiền ảnh của đầu ra trước |
| Đầu vào đều nên đầu ra đều | Kiểm tra tổng xác suất trong từng tiền ảnh |
| Chỉ dùng một nghiệm của \(g(x)=y\) | Cộng đóng góp từ mọi nhánh hợp lệ |
| Quên hệ số đạo hàm khi đổi mật độ | Điều chỉnh độ rộng để bảo toàn diện tích |
| Không lấy giá trị tuyệt đối của đạo hàm | Mật độ không được âm khi hàm giảm |
| Coi đầu ra luôn liên tục nếu đầu vào liên tục | Hàm hằng, làm tròn hoặc chặn có thể tạo khối xác suất tại điểm |
| Lấy đạo hàm CDF rồi bỏ qua bước nhảy | Tách phần điểm và phần liên tục |
| Dùng hàm ngược thông thường khi hàm không một–một | Dùng tiền ảnh, CDF hoặc chia miền thành các nhánh |
| Cho rằng \(\mathbb E[g(X)]=g(\mathbb E[X])\) luôn đúng | Tính kỳ vọng theo phân phối đầu vào hoặc dùng một tính chất đã được chứng minh |

## 18. Bài tập tự kiểm tra

### Bài 1: gộp xác suất rời rạc

Cho \(X\) nhận \(-2,-1,1,2\) với xác suất lần lượt \(0{,}1,0{,}2,0{,}3,0{,}4\). Tìm phân phối của \(Y=|X|\).

**Gợi ý lời giải:** \(P(Y=1)=0{,}2+0{,}3=0{,}5\), \(P(Y=2)=0{,}1+0{,}4=0{,}5\).

### Bài 2: phép chia dư

Chọn đều \(X\in\{0,1,2,3,4,5\}\), đặt \(Y=X\bmod3\). Đầu ra có đều không?

**Gợi ý lời giải:** Có. Mỗi nhãn có đúng hai đầu vào tương ứng, nên mỗi xác suất bằng \(1/3\).

### Bài 3: đổi mật độ tuyến tính

Cho \(X\) đều trên \([0,1]\), \(Y=3X+2\). Tìm mật độ của \(Y\).

**Gợi ý lời giải:** \(Y\) đều trên \([2,5]\), mật độ bằng \(1/3\) trong khoảng và bằng \(0\) ngoài khoảng.

### Bài 4: bình phương trên miền một phía

Cho \(X\) đều trên \([0,1]\), \(Y=X^2\). Tìm CDF và mật độ của \(Y\). Vì sao không cộng thêm nhánh âm?

**Gợi ý lời giải:** Với \(0\le y\le1\), CDF bằng \(\sqrt y\); mật độ bằng \(1/(2\sqrt y)\) khi \(0<y<1\). Không có nhánh âm vì \(X\) không nhận giá trị âm. Phân phối đầu ra trùng với ví dụ đầu vào đều trên \([-1,1]\), dù cơ chế gộp nhánh khác nhau.

### Bài 5: phần nguyên

Cho \(X\) đều trên \([0,2{,}5]\), \(Y=\lfloor X\rfloor\). Tìm phân phối của \(Y\).

**Gợi ý lời giải:** Tiền ảnh của 0 và 1 đều dài 1; tiền ảnh của 2 trong miền đầu vào dài \(0{,}5\). Xác suất tương ứng là \(0{,}4,0{,}4,0{,}2\), nên đầu ra không đều.

### Bài 6: phát hiện phần xác suất tại điểm

Cho \(X\) đều trên \([0,2]\), \(Y=\min(X,1)\). Tính \(P(Y=1)\) và mô tả phần còn lại của phân phối.

**Gợi ý lời giải:** Mọi \(X\in[1,2]\) được gộp về 1, nên \(P(Y=1)=1/2\). Trên \((0,1)\), phần liên tục có mật độ \(1/2\), tổng xác suất \(1/2\).

## 19. Những điều cần nắm vững

Phân phối của \(Y=g(X)\) được xác định bằng cách chuyển xác suất qua tiền ảnh của hàm. Với đầu vào rời rạc, cộng các xác suất cùng đầu ra. Với biến có mật độ, CDF và phép đổi biến cho phép tính đúng cả việc co giãn lẫn gộp nhiều nhánh.

Một phép biến đổi có thể làm mất đồng đều, mất thông tin, tạo khối xác suất tại điểm hoặc biến một đại lượng liên tục thành rời rạc. Xác định miền đầu ra và kiểm tra tổng xác suất là hai bước giúp phát hiện nhanh những nhánh hoặc phần phân phối đã bị bỏ sót.
