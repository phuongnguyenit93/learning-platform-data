# Nhóm giao hoán và vai trò của phép cộng

Phép cộng số nguyên cho phép làm nhiều việc quen thuộc: đổi thứ tự các số hạng, đổi cách đặt ngoặc, thêm số 0 và khử một số hạng bằng số đối của nó. Những thao tác này không chỉ thuộc về số nguyên. Chúng xuất hiện trong cộng vectơ, cộng theo modulo, gộp các thay đổi có dấu và nhiều cấu trúc dữ liệu.

Nhóm giao hoán trừu tượng hóa chính những quy tắc đó. Khi xác định một mô hình là nhóm giao hoán, ta biết rõ những phép biến đổi tổng nào hợp lệ, vì sao có thể tính hiệu của hai tổng tiền tố, và vì sao “cộng theo thứ tự bất kỳ” không đồng nghĩa “bỏ qua phần tử lặp”.

## 1. Định nghĩa nhóm giao hoán

Một **nhóm giao hoán**, còn gọi là **nhóm Abel**, là một tập không rỗng \(G\) cùng phép toán hai ngôi \(+\) thỏa các điều kiện sau.

### 1.1. Tính đóng

\[
\forall a,b\in G,\qquad a+b\in G.
\]

Phép toán phải xác định duy nhất với mọi cặp. Đây là yêu cầu để \(+\) thực sự là một hàm \(G\times G\to G\).

### 1.2. Tính kết hợp

\[
\forall a,b,c\in G,\qquad(a+b)+c=a+(b+c).
\]

### 1.3. Phần tử đơn vị

Tồn tại \(0_G\in G\) sao cho với mọi \(a\in G\):

\[
0_G+a=a+0_G=a.
\]

### 1.4. Phần tử đối

Với mỗi \(a\in G\), tồn tại \(-a\in G\) sao cho:

\[
a+(-a)=(-a)+a=0_G.
\]

### 1.5. Tính giao hoán

\[
\forall a,b\in G,\qquad a+b=b+a.
\]

Bốn yêu cầu đầu tạo nên một nhóm, khi tính đóng được xem là một phần của định nghĩa phép toán. Thêm giao hoán tạo nên nhóm giao hoán.

Ta thường viết \(0\) thay \(0_G\) khi không gây nhầm lẫn. Ký hiệu này chỉ phần tử đơn vị của nhóm, không bắt buộc là số nguyên 0.

## 2. Vì sao dùng ký hiệu cộng?

Với nhóm giao hoán, ký hiệu cộng nhấn mạnh các quy tắc quen thuộc của tổng:

- Đơn vị được viết là \(0\).
- Nghịch đảo của \(a\) được viết là \(-a\), gọi là phần tử đối.
- \(a+(-b)\) được viết gọn là \(a-b\).
- Cộng lặp một phần tử được viết là \(na\), với \(n\) nguyên.

Tuy nhiên, ký hiệu không thay thế tiên đề. Việc đặt tên một hàm là `add` hoặc dùng dấu \(+\) không tự chứng minh rằng phép toán kết hợp, giao hoán hoặc có phần tử đối.

Ngược lại, một nhóm giao hoán có thể được viết bằng ký hiệu nhân. Ví dụ \((\mathbb Q\setminus\{0\},\cdot)\) là nhóm giao hoán với đơn vị 1 và nghịch đảo \(1/a\). Nó không trở thành nhóm cộng chỉ vì có cùng các tính chất trừu tượng.

Điều quyết định cấu trúc là tập và phép toán cùng các luật của chúng; cách ký hiệu giúp ta làm việc thuận tiện với cấu trúc đó.

## 3. Ví dụ nền tảng: số nguyên, số hữu tỉ và số thực

Các cấu trúc sau đều là nhóm giao hoán:

\[
(\mathbb Z,+),\qquad(\mathbb Q,+),\qquad(\mathbb R,+).
\]

Trong mỗi trường hợp:

- Tổng vẫn thuộc tập.
- Cộng kết hợp và giao hoán.
- Đơn vị là 0.
- Phần tử đối của \(a\) là \(-a\).

Không cần phép chia để có một nhóm cộng. Chẳng hạn, \(\mathbb Z\) là nhóm giao hoán theo cộng dù phương trình \(2x=1\) không có nghiệm nguyên.

### 3.1. Số tự nhiên không âm chưa tạo thành nhóm cộng

Đặt \(\mathbb N_0=\{0,1,2,\ldots\}\). Phép cộng trên \(\mathbb N_0\) đóng, kết hợp, giao hoán và có đơn vị 0. Nhưng 1 không có phần tử đối trong \(\mathbb N_0\): không có số không âm \(b\) thỏa \(1+b=0\).

Vì vậy \((\mathbb N_0,+)\) không phải nhóm. Khi mô hình hóa số lượng chỉ cho phép không âm, ta không tự có quyền thực hiện mọi phép trừ mà vẫn ở trong miền.

### 3.2. Một tập con vẫn có thể là nhóm cộng

Tập các số nguyên chẵn:

\[
2\mathbb Z=\{2k\mid k\in\mathbb Z\}
\]

là nhóm giao hoán theo cộng: tổng hai số chẵn chẵn, 0 chẵn và số đối của số chẵn cũng chẵn.

Trong khi đó, tập các số nguyên lẻ không đóng theo cộng, vì \(1+1=2\) là chẵn. Việc mọi phần tử là số nguyên không đủ để một tập con tự mang cấu trúc nhóm cộng.

## 4. Nhóm cộng modulo: không cần môđun nguyên tố

Với \(n\ge1\), xét các lớp đồng dư modulo \(n\), ký hiệu \(\mathbb Z_n\). Có thể biểu diễn mỗi lớp bằng một phần dư chuẩn trong \(\{0,\ldots,n-1\}\).

Phép toán:

\[
a\oplus b=(a+b)\bmod n
\]

tạo thành một nhóm giao hoán.

- Đơn vị là lớp dư 0.
- Phần tử đối của \(a\) là \((-a)\bmod n\).
- Kết hợp và giao hoán kế thừa từ cộng số nguyên và tính tương thích của đồng dư với phép cộng.

Ví dụ modulo 4:

| \(\oplus\) | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| 0 | 0 | 1 | 2 | 3 |
| 1 | 1 | 2 | 3 | 0 |
| 2 | 2 | 3 | 0 | 1 |
| 3 | 3 | 0 | 1 | 2 |

Các phần tử đối là:

\[
-0=0,\qquad-1=3,\qquad-2=2,\qquad-3=1
\]

trong nhóm \(\mathbb Z_4\). Dấu trừ ở đây là phần tử đối theo modulo; chẳng hạn lớp 3 biểu diễn cùng lớp với số nguyên \(-1\).

**Không cần \(n\) nguyên tố để nhóm cộng tồn tại.** Điều kiện nguyên tố hoặc nguyên tố cùng nhau thường liên quan đến nghịch đảo của phép nhân, không phải phần tử đối của phép cộng.

Với \(n=1\), nhóm chỉ có một phần tử; đơn vị và phần tử đối đều là phần tử duy nhất đó.

## 5. Cộng vectơ và cộng theo từng thành phần

Trên \(\mathbb R^2\), định nghĩa:

\[
(x_1,x_2)+(y_1,y_2)=(x_1+y_1,x_2+y_2).
\]

Đây là nhóm giao hoán với:

\[
0_G=(0,0),
\qquad
-(x_1,x_2)=(-x_1,-x_2).
\]

Kết hợp và giao hoán đúng vì chúng đúng ở từng tọa độ.

Ví dụ:

\[
(3,-2)+(4,5)=(7,3)=(4,5)+(3,-2).
\]

Tổng quát, nếu \(G,H\) là hai nhóm giao hoán, tích Descartes \(G\times H\) với phép cộng theo thành phần là một nhóm giao hoán. Có thể áp dụng cho nhiều thành phần, chẳng hạn một bản ghi gồm nhiều bộ đếm có dấu.

Nhóm cộng của vectơ chỉ mô tả phép cộng và phần tử đối. Một không gian vectơ còn cần phép nhân vô hướng và các tiên đề tương thích. Không được suy toàn bộ cấu trúc không gian vectơ chỉ từ việc đã có nhóm giao hoán.

## 6. Một ví dụ bằng tập hợp: hiệu đối xứng

Với một tập \(X\), xét \(\mathcal P(X)\). Định nghĩa **hiệu đối xứng**:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

Một phần tử thuộc \(A\triangle B\) khi nó thuộc đúng một trong hai tập.

Ví dụ:

\[
\{a,b\}\triangle\{b,c\}=\{a,c\}.
\]

Cấu trúc \((\mathcal P(X),\triangle)\) là nhóm giao hoán:

- Kết quả vẫn là tập con của \(X\).
- Đơn vị là \(\varnothing\).
- Mọi phần tử là đối của chính nó, vì \(A\triangle A=\varnothing\).
- Phép toán giao hoán và kết hợp.

Có thể chứng minh hai tính chất cuối bằng hàm đặc trưng. Với mỗi \(x\in X\), biểu diễn trạng thái thuộc tập bằng bit 0 hoặc 1. Hiệu đối xứng chính là cộng hai bit theo modulo 2. Vì cộng modulo 2 kết hợp và giao hoán ở từng vị trí, phép toán trên toàn bộ tập cũng vậy.

Đây là mô hình của phép XOR trên các chuỗi bit có độ dài cố định: chuỗi toàn 0 là đơn vị và mỗi chuỗi bit là phần tử đối của chính nó.

Không nên nhầm hiệu đối xứng với hợp tập hợp. Phép hợp có tính lũy đẳng \(A\cup A=A\), nhưng nói chung không có phần tử đối; hiệu đối xứng cho \(A\triangle A=\varnothing\).

## 7. Những hệ quả cơ bản của tiên đề

### 7.1. Phần tử đơn vị là duy nhất

Nếu \(0\) và \(0'\) đều là đơn vị:

\[
0=0+0'=0'.
\]

### 7.2. Phần tử đối là duy nhất

Nếu \(b,c\) đều là phần tử đối của \(a\):

\[
b=b+0=b+(a+c)=(b+a)+c=0+c=c.
\]

Tính kết hợp hợp thức hóa bước đổi ngoặc.

### 7.3. Luật khử

Nếu:

\[
a+c=b+c,
\]

cộng \(-c\) vào hai vế và dùng kết hợp:

\[
(a+c)+(-c)=(b+c)+(-c)
\quad\Longrightarrow\quad a=b.
\]

Tương tự có thể khử một số hạng chung ở bên trái. Trong nhóm giao hoán, ta còn có thể đổi vị trí các số hạng trước khi khử.

### 7.4. Phương trình cộng có nghiệm duy nhất

Với mọi \(a,b\in G\), phương trình:

\[
a+x=b
\]

có nghiệm duy nhất:

\[
\boxed{x=b-a}.
\]

Sự tồn tại do \(a+(b-a)=b\). Tính duy nhất do luật khử.

Đây là cơ sở của việc “chuyển một số hạng sang vế kia và đổi dấu”: thao tác chính xác là cộng phần tử đối vào hai vế.

### 7.5. Các quy tắc dấu

Trong nhóm giao hoán:

\[
-0=0,\qquad-(-a)=a,
\]

\[
\boxed{-(a+b)=(-a)+(-b)}.
\]

Để chứng minh công thức cuối, cộng hai vế ứng viên với \(a+b\), dùng kết hợp và giao hoán để ghép \(a+(-a)\), \(b+(-b)\), thu được 0. Tính duy nhất của phần tử đối cho kết luận.

Vì vậy:

\[
a-(b+c)=a-b-c.
\]

Phép trừ là ký hiệu rút gọn của cộng phần tử đối; bản thân phép trừ không trở thành kết hợp. Chẳng hạn trong số nguyên, \((8-3)-2=3\) nhưng \(8-(3-2)=7\).

## 8. Tổng hữu hạn và thứ tự thực hiện

Nhờ tính kết hợp, tổng:

\[
a_1+\cdots+a_n
\]

không phụ thuộc cách đặt ngoặc. Nhờ giao hoán, nó không phụ thuộc thứ tự các số hạng.

Có thể chứng minh bất kỳ hoán vị hữu hạn nào cũng giữ nguyên tổng bằng cách đổi chỗ các phần tử kề nhau, dùng giao hoán, và dùng kết hợp để nhóm lại các phần phù hợp.

Ta định nghĩa tổng rỗng bằng đơn vị:

\[
\sum_{i\in\varnothing}a_i=0_G.
\]

Nhờ đó, quy tắc gộp hai phần rời nhau hoạt động cả khi một phần rỗng:

\[
\sum_{i\in I\cup J}a_i
=\sum_{i\in I}a_i+\sum_{i\in J}a_i,
\qquad I\cap J=\varnothing,
\]

với các tập chỉ số hữu hạn.

Tính giao hoán cho phép đổi thứ tự, nhưng không cho phép tự ý xóa một số hạng hoặc đếm một số hạng nhiều lần. Đó là sự thay đổi danh sách phần tử, không chỉ thay đổi cách thực hiện tổng.

Các quy tắc này đang nói về tổng hữu hạn. Muốn xử lý tổng vô hạn trên số thực, còn cần các khái niệm hội tụ và điều kiện tương ứng; không suy mọi phép đổi thứ tự vô hạn chỉ từ tiên đề nhóm giao hoán.

## 9. Nhân một phần tử với số nguyên

Với \(a\in G\), định nghĩa:

\[
na=\underbrace{a+\cdots+a}_{n\text{ lần}},\qquad n>0,
\]

\[
0a=0_G,
\]

\[
na=-((-n)a),\qquad n<0.
\]

Đây là phép cộng lặp, không yêu cầu có một phép nhân giữa hai phần tử của \(G\).

Các quy tắc:

\[
(m+n)a=ma+na,
\]

\[
m(na)=(mn)a,
\]

\[
n(a+b)=na+nb.
\]

Với số nguyên dương, có thể chứng minh bằng cách khai triển các tổng hữu hạn, đổi ngoặc và sắp xếp lại. Các trường hợp 0 và âm theo định nghĩa phần tử đối.

### Không tự có phép chia cho số nguyên

Trong một nhóm cộng, phương trình \(a+x=b\) luôn có nghiệm duy nhất. Nhưng phương trình:

\[
nx=a
\]

có thể không có nghiệm hoặc có nhiều nghiệm.

Trong \(\mathbb Z\), \(2x=1\) không có nghiệm. Trong \(\mathbb Z_6\):

\[
2x=2
\]

có hai nghiệm là lớp 1 và lớp 4, vì \(2\cdot1\equiv2\cdot4\equiv2\pmod6\). Còn \(2x=1\) không có nghiệm.

Việc mọi phần tử có đối cộng không có nghĩa mọi hệ số nguyên đều có thể được chia hoặc khử như một số vô hướng khả nghịch.

### Một phần tử có thể bằng phần tử đối của nó

Trong \(\mathbb Z_2\):

\[
1+1=0,
\]

nên \(-1=1\). Vì vậy \(a=-a\) không luôn suy ra \(a=0\); nó chỉ suy ra \(2a=0\). Kết luận tiếp theo phụ thuộc nhóm cụ thể.

## 10. Nhóm giao hoán và nhóm cyclic

Một nhóm cộng gọi là **cyclic** nếu có phần tử \(g\) sao cho mọi phần tử đều có dạng \(ng\), với \(n\in\mathbb Z\).

Mọi nhóm cyclic đều giao hoán, vì:

\[
mg+ng=(m+n)g=(n+m)g=ng+mg.
\]

Ví dụ:

- \((\mathbb Z,+)\) được sinh bởi 1.
- \((\mathbb Z_n,+)\) được sinh bởi lớp 1.

Nhưng không phải mọi nhóm giao hoán đều cyclic.

Xét:

\[
G=\mathbb Z_2\times\mathbb Z_2.
\]

Nó có bốn phần tử:

\[
(0,0),(1,0),(0,1),(1,1).
\]

Mỗi phần tử cộng với chính nó đều bằng \((0,0)\). Vì vậy cộng lặp một phần tử chỉ tạo được tối đa hai phần tử, không thể tạo toàn bộ nhóm bốn phần tử. Nhóm này giao hoán nhưng không cyclic.

Tính giao hoán nói về việc đổi thứ tự hai phần tử; tính cyclic nói về việc cả nhóm có được sinh bởi một phần tử duy nhất hay không. Hai khái niệm cần được phân biệt.

## 11. Một nhóm có thể không giao hoán

Xét các hoán vị của \(\{1,2,3\}\) với phép hợp thành. Chúng tạo thành một nhóm: hợp thành kết hợp, có hoán vị đồng nhất và mỗi hoán vị có hoán vị ngược.

Nhưng nhóm này không giao hoán. Gọi:

- \(f\) đổi chỗ 1 và 2, giữ 3.
- \(g\) đổi chỗ 2 và 3, giữ 1.

Theo quy ước \((f\circ g)(x)=f(g(x))\):

\[
(f\circ g)(1)=2,
\]

\[
(g\circ f)(1)=3.
\]

Hai hợp thành khác nhau. Do đó, việc một tập các thao tác có thể đảo ngược không tự cho phép đổi thứ tự chúng.

Ngược lại, các phép tịnh tiến vectơ \(T_v(x)=x+v\) giao hoán:

\[
T_u\circ T_v=T_{u+v}=T_{v+u}=T_v\circ T_u.
\]

Tính giao hoán ở đây đến từ nhóm cộng của các vectơ dịch chuyển, không phải từ mọi phép biến đổi nói chung.

## 12. Ứng dụng: tổng tiền tố và truy vấn đoạn

Cho dãy \(a_0,\ldots,a_{n-1}\) trong một nhóm giao hoán. Định nghĩa:

\[
P_0=0_G,
\qquad
P_k=\sum_{i=0}^{k-1}a_i.
\]

Với đoạn nửa mở \([l,r)\), ta có:

\[
P_r=P_l+\sum_{i=l}^{r-1}a_i.
\]

Do đó:

\[
\boxed{\sum_{i=l}^{r-1}a_i=P_r-P_l}.
\]

Phần tử đối là lý do có thể loại bỏ tổng của tiền tố đứng trước đoạn. Nếu chỉ có một phép gộp kết hợp nhưng không có nghịch đảo, không được mặc định luôn trích xuất kết quả đoạn bằng “trừ hai tiền tố”.

Ví dụ với dãy số nguyên:

\[
[3,-2,5,4],
\]

các tổng tiền tố là:

\[
[0,3,1,6,10].
\]

Tổng đoạn \([1,4)\) bằng:

\[
P_4-P_1=10-3=7=-2+5+4.
\]

### Ví dụ Java với số nguyên chính xác

```java
import java.math.BigInteger;

static BigInteger[] prefixSums(BigInteger[] values) {
    BigInteger[] prefix = new BigInteger[values.length + 1];
    prefix[0] = BigInteger.ZERO;
    for (int i = 0; i < values.length; i++) {
        prefix[i + 1] = prefix[i].add(values[i]);
    }
    return prefix;
}

static BigInteger rangeSum(BigInteger[] prefix, int left, int right) {
    if (left < 0 || right < left || right >= prefix.length) {
        throw new IllegalArgumentException("invalid half-open range");
    }
    return prefix[right].subtract(prefix[left]);
}
```

Các phương thức được đặt trong một lớp Java; mảng đầu vào và các phần tử được giả sử khác `null`. Tiền xử lý cần \(O(n)\) phép cộng nhóm, mỗi truy vấn cần một phép trừ nhóm. Khi dùng `BigInteger`, thời gian thực của phép toán còn phụ thuộc độ dài số.

Cùng ý tưởng áp dụng cho vectơ số nguyên theo thành phần hoặc XOR trên chuỗi bit, với phần tử đối và đơn vị tương ứng.

## 13. Ứng dụng: cập nhật đoạn bằng mảng hiệu

Giả sử ban đầu có \(n\) vị trí mang giá trị 0, và cần cộng \(\delta\) vào mọi vị trí trong đoạn \([l,r)\).

Trên một mảng hiệu có thêm vị trí biên, thực hiện:

\[
D_l\mathrel{+}=\delta,
\qquad
D_r\mathrel{+}=-\delta.
\]

Khi lấy tổng tiền tố của mảng hiệu:

- Từ vị trí \(l\), phần tăng \(\delta\) bắt đầu xuất hiện.
- Từ vị trí \(r\), \(\delta+(-\delta)=0\), nên phần tăng đó bị triệt tiêu.

Ví dụ \(n=5\), cộng 3 vào \([1,4)\):

\[
D=[0,3,0,0,-3,0].
\]

Lấy tổng tiền tố trên năm vị trí dữ liệu được:

\[
[0,3,3,3,0].
\]

Các cập nhật cộng có thể gộp theo thứ tự bất kỳ nhờ giao hoán; các dấu mốc triệt tiêu được nhờ phần tử đối. Đây là hai vai trò khác nhau của tiên đề nhóm giao hoán.

Nếu phép cập nhật là gán giá trị hoặc một thao tác phụ thuộc trạng thái hiện tại, nó không tự có cùng mô hình. Cần xác định lại phép toán thay vì áp dụng công thức mảng hiệu theo thói quen.

## 14. Cộng các thay đổi và vấn đề phần tử lặp

Giả sử trạng thái được mô hình hóa bởi một số nguyên và các cập nhật chỉ là cộng các lượng có dấu \(\delta_1,\ldots,\delta_k\). Trạng thái cuối:

\[
s_{\mathrm{final}}=s_0+\delta_1+\cdots+\delta_k.
\]

Vì phép cộng số nguyên kết hợp và giao hoán, kết quả không phụ thuộc thứ tự áp dụng các cập nhật đó, nếu mỗi cập nhật được áp dụng đúng một lần.

Một cập nhật \(+\delta\) có thể được triệt tiêu trong mô hình bằng \(-\delta\). Điều này mô tả phần trạng thái cộng đang xét; nó không tự chứng minh các tác dụng phụ khác của một ứng dụng cũng được hoàn tác.

### Giao hoán không đồng nghĩa lũy đẳng

Lũy đẳng yêu cầu:

\[
a+a=a.
\]

Trong một nhóm cộng, nếu một phần tử thỏa đẳng thức này, khử \(a\) được \(a=0\). Vì vậy một nhóm không tầm thường không thể có phép cộng lũy đẳng với mọi phần tử.

Một cập nhật bị áp dụng hai lần thường tạo hiệu ứng khác một lần. Với số nguyên, \(\delta+\delta=2\delta\); với XOR, \(\delta+\delta=0\), cũng không phải \(\delta\) khi \(\delta\ne0\).

Tính không phụ thuộc thứ tự và tính chịu được bản sao lặp là hai yêu cầu riêng. Cần mô hình hóa cả hai khi thiết kế một phép gộp cập nhật.

## 15. Giới hạn khi chuyển sang số học máy

Nhóm cộng số nguyên toán học chứa mọi số nguyên, không có giới hạn độ lớn. Một miền cố định \([-B,B]\) không đóng theo phép cộng thông thường khi \(B>0\), vì \(B+B\) nằm ngoài miền.

Số nguyên máy có thể được xử lý bằng các ngữ nghĩa khác nhau: báo lỗi khi tràn, cuộn theo số bit hoặc dùng số nguyên lớn. Phải xác định ngữ nghĩa trước khi đồng nhất với \((\mathbb Z,+)\).

Cộng số dấu phẩy động còn có làm tròn, nên không kết hợp chính xác nói chung. Ví dụ cộng \(10^{16}\), \(-10^{16}\), 1 theo hai cách nhóm có thể cho 1 hoặc 0. Vì vậy các phép đổi nhóm dựa trên tiên đề nhóm cộng của số thực không tự giữ nguyên từng bit kết quả của chương trình dấu phẩy động.

Một chứng minh đại số cho thuật toán cần gắn với phép toán thực sự được triển khai. Dùng số nguyên chính xác, modulo được xác định rõ hoặc chấp nhận một tiêu chuẩn sai số phù hợp là những mô hình khác nhau.

## 16. Phân biệt các cấu trúc thường bị nhầm

| Cấu trúc hoặc tính chất | Điều nó bảo đảm | Điều chưa được suy ra |
|---|---|---|
| Phép cộng kết hợp, có 0 | Gộp và xử lý tổng rỗng | Mọi phần tử có đối |
| Nhóm | Có đơn vị, nghịch đảo, kết hợp | Giao hoán |
| Nhóm giao hoán | Thêm khả năng đổi thứ tự tổng | Có phép nhân hoặc chia vô hướng |
| Nhóm cyclic | Được sinh bởi một phần tử | Không phải mọi nhóm giao hoán đều có dạng này |
| Nhóm cộng modulo \(n\) | Mọi lớp có đối cộng | Mọi lớp khác 0 có nghịch đảo nhân |
| Nhóm cộng của vectơ | Cộng và lấy vectơ đối | Đủ toàn bộ tiên đề không gian vectơ nếu chưa có phép nhân vô hướng |

Vai trò của phép cộng trong các cấu trúc lớn hơn như vành, trường và không gian vectơ bắt đầu từ nhóm giao hoán. Các phép toán bổ sung còn phải thỏa những luật tương thích riêng, chẳng hạn phân phối; không được bỏ qua chúng.

## 17. Bài tập tự luyện có hướng dẫn

### Bài 1: Kiểm tra một miền

Tập \(3\mathbb Z\) với phép cộng có phải nhóm giao hoán không?

**Hướng dẫn:** Có. Tổng hai bội của 3 là bội của 3, chứa 0, có phần tử đối và kế thừa kết hợp, giao hoán của số nguyên.

### Bài 2: Phần tử đối theo modulo

Tìm phần tử đối của lớp 7 trong \(\mathbb Z_{12}\), rồi giải \(7+x=3\) trong nhóm đó.

**Hướng dẫn:** Đối của 7 là 5. Nghiệm là \(x=3-7\equiv8\pmod{12}\). Kiểm tra \(7+8\equiv3\pmod{12}\).

### Bài 3: Không chia tùy ý

Giải \(2x=0\) trong \(\mathbb Z_6\). Có thể khử hệ số 2 để kết luận \(x=0\) không?

**Hướng dẫn:** Có hai nghiệm là 0 và 3. Không thể khử hệ số 2; đây là cộng lặp, không phải khử cùng một số hạng ở hai vế.

### Bài 4: Tính một hiệu đối xứng

Với \(A=\{1,2,4\}\), \(B=\{2,3\}\), tìm \(A\triangle B\), rồi tìm \((A\triangle B)\triangle B\).

**Hướng dẫn:** Kết quả lần lượt là \(\{1,3,4\}\) và \(A\), vì \(B\triangle B=\varnothing\) và phép toán kết hợp.

### Bài 5: Nhóm giao hoán có luôn cyclic không?

Trong \(\mathbb Z_2\times\mathbb Z_2\), một phần tử có thể sinh cả bốn phần tử không?

**Hướng dẫn:** Không. Mỗi phần tử cộng với chính nó đều bằng 0, nên các bội nguyên của nó chỉ tạo được nhiều nhất hai phần tử.

### Bài 6: Tổng tiền tố

Cho dãy \([4,-1,6,-3,2]\). Dùng tổng tiền tố để tính tổng đoạn \([2,5)\).

**Hướng dẫn:** Các tổng tiền tố là \([0,4,3,9,6,8]\). Kết quả \(P_5-P_2=8-3=5\), đúng bằng \(6-3+2\).

### Bài 7: Phân biệt đảo thứ tự với bỏ bản sao

Một tập cập nhật số nguyên gồm \(+5,-2,+5\). Có thể đổi thứ tự không? Có thể bỏ một cập nhật \(+5\) vì bị lặp giá trị không?

**Hướng dẫn:** Có thể đổi thứ tự vì cộng giao hoán. Không thể bỏ bản sao chỉ vì cùng giá trị: tổng ba cập nhật là 8, còn sau khi bỏ một \(+5\) là 3.

### Bài 8: Chứng minh bằng khử

Trong nhóm giao hoán, chứng minh rằng nếu \(a+b=a+c\) thì \(b=c\).

**Hướng dẫn:** Cộng \(-a\) vào hai vế, dùng kết hợp và \((-a)+a=0\). Không cần biểu diễn các phần tử thành số cụ thể.

Nhóm giao hoán cho phép đưa các quy tắc của tổng từ số học sang nhiều miền dữ liệu khác. Giá trị thực tế của cấu trúc nằm ở khả năng giải thích chính xác thao tác nào được phép: đổi ngoặc nhờ kết hợp, đổi thứ tự nhờ giao hoán và triệt tiêu một phần nhờ phần tử đối.