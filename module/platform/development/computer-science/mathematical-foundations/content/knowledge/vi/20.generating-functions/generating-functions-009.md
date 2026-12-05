# Hàm sinh mũ cho các đối tượng có nhãn

## 1. Vì sao cần hàm sinh mũ?

Trong tổ hợp và khoa học máy tính, nhiều đối tượng được tạo từ các phần tử có nhãn riêng biệt. Ví dụ, ta đếm số hoán vị của tập người dùng \(\{1,2,\ldots,n\}\), số cách chia một tập tác vụ có mã định danh thành các nhóm, hoặc số đồ thị có các đỉnh được đánh số. Hai cấu trúc chỉ khác nhãn của một phần tử vẫn được xem là hai cấu trúc khác nhau.

Khi số lượng phần tử thay đổi theo \(n\), ta cần một cách lưu toàn bộ dãy số đếm \(a_0,a_1,a_2,\ldots\) trong một biểu thức đại số. **Hàm sinh mũ** (*exponential generating function*, viết tắt EGF) phù hợp với các bài toán có nhãn vì hệ số của nó được chia cho giai thừa \(n!\).

Nếu \(a_n\) là số cấu trúc có thể tạo trên một tập gồm đúng \(n\) nhãn đã cho, hàm sinh mũ của dãy đó là

\[
\boxed{A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}}.
\]

Ngược lại, nếu đã biết \(A(x)\), ta khôi phục số cấu trúc bằng

\[
\boxed{a_n=n!\,[x^n]A(x)},
\]

trong đó \([x^n]A(x)\) là hệ số đứng trước \(x^n\) trong khai triển của \(A(x)\).

Hàm sinh mũ là công cụ biểu diễn và thao tác trên dãy số đếm. Nó đặc biệt hữu ích khi một cấu trúc được ghép từ những cấu trúc nhỏ hơn trên các tập nhãn rời nhau.

## 2. Ý nghĩa của nhãn và hệ số \(n!\)

Ta quy ước tập nhãn chuẩn có \(n\) phần tử là

\[
[n]=\{1,2,\ldots,n\}.
\]

Số \(a_n\) đếm các cấu trúc trên chính tập nhãn này. Vì nhãn là phân biệt, việc đổi nhãn có thể tạo ra một cấu trúc khác. Chẳng hạn, trên tập \(\{1,2,3\}\), hai hoán vị \(1\mapsto2\mapsto3\mapsto1\) và \(1\mapsto3\mapsto2\mapsto1\) là hai hoán vị khác nhau.

Trong EGF, ta ghi \(a_n\) dưới dạng hệ số \(a_n/n!\). Giai thừa xuất hiện tự nhiên khi phân chia nhãn giữa các thành phần. Nếu chọn \(k\) nhãn trong \(n\) nhãn để tạo thành phần thứ nhất, có \(\binom nk\) cách chọn. Vì thế, phép nhân hai EGF sẽ tự động sinh ra hệ số nhị thức cần thiết.

Điểm này tạo nên khác biệt quan trọng giữa hai loại hàm sinh:

| Loại | Dạng biểu diễn | Thường dùng khi |
|---|---|---|
| Hàm sinh thường (OGF) | \(\displaystyle A(x)=\sum_{n\ge0}a_nx^n\) | Đếm cấu hình không phụ thuộc nhãn, hoặc các bài toán phân phối theo số lượng |
| Hàm sinh mũ (EGF) | \(\displaystyle A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}\) | Đếm cấu trúc trên các tập phần tử có nhãn phân biệt |

Không nên chọn EGF chỉ vì bài toán có biến \(n\). Cần xác định ý nghĩa của nhãn: nếu các phần tử là những đối tượng riêng biệt và đổi nhãn làm thay đổi cấu trúc được đếm, EGF thường là lựa chọn tự nhiên.

## 3. Các ví dụ cơ bản

### 3.1. Hoán vị của các phần tử có nhãn

Số hoán vị của \(n\) phần tử phân biệt là \(a_n=n!\). Do đó

\[
A(x)=\sum_{n\ge0}n!\frac{x^n}{n!}
=\sum_{n\ge0}x^n
=\boxed{\frac{1}{1-x}}.
\]

Số hạng \(n=0\) tương ứng với hoán vị rỗng, gồm không phần tử nào. Nếu bài toán chỉ xét \(n\ge1\), ta bỏ số hạng hằng và nhận \(x/(1-x)\).

### 3.2. Một chu trình trên tập nhãn

Một chu trình chứa đúng \(k\) nhãn phân biệt có \((k-1)!\) cách sắp xếp theo vòng tròn. Ta cố định một nhãn làm điểm bắt đầu, rồi sắp xếp \(k-1\) nhãn còn lại quanh vòng. Vì vậy EGF của một chu trình không rỗng là

\[
C(x)=\sum_{k\ge1}(k-1)!\frac{x^k}{k!}
=\sum_{k\ge1}\frac{x^k}{k}
=\boxed{\log\frac{1}{1-x}}.
\]

### 3.3. Phân hoạch một tập có nhãn

Một phân hoạch của tập nhãn là cách chia tập thành các khối không rỗng, không xét thứ tự giữa các khối. Với một khối không rỗng gồm các nhãn, EGF là

\[
B(x)=\sum_{n\ge1}\frac{x^n}{n!}=e^x-1.
\]

Một phân hoạch là một tập không thứ tự gồm các khối như vậy, trong đó các khối dùng những tập nhãn rời nhau và phủ toàn bộ nhãn. EGF của tập các khối là

\[
P(x)=\exp(B(x))=\boxed{\exp(e^x-1)}.
\]

Nếu \(B_n\) ký hiệu số phân hoạch của một tập có \(n\) phần tử (số Bell thứ \(n\)), ta có

\[
\exp(e^x-1)=\sum_{n\ge0}B_n\frac{x^n}{n!}.
\]

Ví dụ, tập \(\{1,2,3\}\) có 5 phân hoạch:

- \(\{\{1,2,3\}\}\)
- \(\{\{1\},\{2,3\}\}\)
- \(\{\{2\},\{1,3\}\}\)
- \(\{\{3\},\{1,2\}\}\)
- \(\{\{1\},\{2\},\{3\}\}\)

Vì vậy \(B_3=5\), đúng với hệ số của \(x^3/3!\) trong EGF trên.

## 4. Các phép toán trên hàm sinh mũ

Những phép toán sau tương ứng với các cách kết hợp cấu trúc có nhãn. Khi sử dụng, cần xác định rõ các thành phần có dùng chung nhãn hay phải dùng những tập nhãn rời nhau.

### 4.1. Hợp rời của hai lớp cấu trúc

Giả sử hai lớp cấu trúc \(A\) và \(B\) không giao nhau, có EGF lần lượt là \(A(x)\) và \(B(x)\). Mỗi đối tượng thuộc đúng một trong hai lớp, nên EGF của hợp rời là

\[
A(x)+B(x).
\]

Ở mức số đếm, nếu hai lớp có \(a_n\) và \(b_n\) cấu trúc trên cùng tập \(n\) nhãn, lớp hợp có \(a_n+b_n\) cấu trúc.

### 4.2. Tích: ghép hai cấu trúc trên các tập nhãn rời nhau

Giả sử cấu trúc mới gồm một thành phần loại \(A\) và một thành phần loại \(B\), hai thành phần sử dụng hai tập nhãn rời nhau và cùng phủ tập nhãn ban đầu. Nếu EGF của chúng là \(A(x)\), \(B(x)\), EGF của cấu trúc ghép là

\[
\boxed{A(x)B(x)}.
\]

Để thấy lý do, gọi \(a_k\) là số cấu trúc loại \(A\) trên \(k\) nhãn và \(b_{n-k}\) là số cấu trúc loại \(B\) trên \(n-k\) nhãn. Ta chọn \(k\) trong \(n\) nhãn cho thành phần \(A\), rồi tạo hai cấu trúc. Số cách là

\[
c_n=\sum_{k=0}^{n}\binom nk a_kb_{n-k}.
\]

Khi nhân hai EGF, ta thu được đúng phép chập có hệ số nhị thức này:

\[
\begin{aligned}
A(x)B(x)
&=\left(\sum_{k\ge0}a_k\frac{x^k}{k!}\right)
\left(\sum_{j\ge0}b_j\frac{x^j}{j!}\right)\\
&=\sum_{n\ge0}\left(
\sum_{k=0}^{n}\binom nk a_kb_{n-k}
\right)\frac{x^n}{n!}.
\end{aligned}
\]

Ví dụ, một đối tượng có nhãn gồm một hoán vị trên một tập con và một chu trình trên phần nhãn còn lại được đếm bằng tích EGF của hoán vị và chu trình, nếu hai vai trò thành phần được xác định rõ.

### 4.3. Tập không thứ tự các thành phần

Giả sử mỗi đối tượng là một tập không thứ tự gồm các thành phần loại \(A\), mỗi thành phần không rỗng và các thành phần sử dụng các tập nhãn rời nhau. Nếu \(A(x)\) là EGF của một thành phần, EGF của tập các thành phần là

\[
\boxed{\exp(A(x))}.
\]

Khai triển

\[
\exp(A(x))=1+A(x)+\frac{A(x)^2}{2!}
+\frac{A(x)^3}{3!}+\cdots
\]

cho thấy ta lần lượt chọn 0, 1, 2, 3, ... thành phần. Phép chia cho \(r!\) loại bỏ thứ tự của \(r\) thành phần. Các nhãn vẫn được phân chia giữa những thành phần theo quy tắc của phép nhân EGF.

Điều kiện mỗi thành phần không rỗng bảo đảm một tập nhãn không bị chia thành vô hạn thành phần rỗng. Trong thực hành, ta thường kiểm tra \(A(0)=0\) trước khi dùng công thức này.

### 4.4. Thành phần có một nhãn được đánh dấu

Nếu một cấu trúc có \(a_n\) cách tạo trên tập \(n\) nhãn và ta chọn thêm một nhãn trong số \(n\) nhãn để đánh dấu, số cấu trúc có đánh dấu là \(n a_n\). EGF của lớp cấu trúc có một nhãn được đánh dấu là

\[
\boxed{xA'(x)}.
\]

Thật vậy,

\[
xA'(x)=\sum_{n\ge1}n a_n\frac{x^n}{n!}.
\]

Phép đánh dấu này hữu ích khi phân tích cấu trúc quanh một phần tử được chọn, chẳng hạn đỉnh gốc trong cây có nhãn hoặc một tác vụ được chọn trong hệ thống.

Đạo hàm \(A'(x)\) có ý nghĩa hơi khác: hệ số \(a_{n+1}\) của nó đếm cấu trúc trên \(n+1\) nhãn khi dành sẵn một nhãn cố định làm nhãn đặc biệt. Cần phân biệt nhãn đặc biệt cố định với việc chọn tùy ý một trong \(n\) nhãn; trường hợp sau mới có hệ số \(n\) và tương ứng với \(xA'(x)\).

### 4.5. Thế hàm: thay mỗi nhãn bằng một cấu trúc có nhãn

Giả sử một cấu trúc loại \(F\) có các vị trí hoặc thành phần con, và mỗi vị trí được thay bằng một cấu trúc loại \(G\). Các cấu trúc \(G\) sử dụng những tập nhãn không rỗng, rời nhau. Nếu EGF của hai lớp là \(F(x)\), \(G(x)\), EGF của cấu trúc thay thế là

\[
\boxed{F(G(x))},
\]

với điều kiện \(G(0)=0\) để mỗi vị trí được thay bằng một cấu trúc có ít nhất một nhãn.

Đây là phép hợp thành có nhãn. Nó thường xuất hiện trong cấu trúc phân cấp: một đối tượng cấp cao chứa nhiều nhóm con, mỗi nhóm con lại được xây từ các nhãn riêng.

## 5. Phân tích cấu trúc bằng phân rã thành thành phần liên thông

Một ứng dụng quan trọng của EGF là đếm các cấu trúc được phân rã duy nhất thành một tập các thành phần liên thông. Nếu \(C(x)\) là EGF của thành phần liên thông, EGF của toàn bộ cấu trúc là

\[
\boxed{G(x)=\exp(C(x))}.
\]

Đây là nguyên lý hàm mũ (*exponential formula*). Mỗi đối tượng được xem như một tập không thứ tự các thành phần liên thông, các thành phần có những tập nhãn rời nhau.

### Ví dụ: Phân rã hoán vị thành các chu trình

Mọi hoán vị phân rã duy nhất thành các chu trình rời nhau. EGF của một chu trình là

\[
C(x)=\log\frac{1}{1-x}.
\]

Theo nguyên lý hàm mũ, EGF của tập các chu trình là

\[
G(x)=\exp\left(\log\frac{1}{1-x}\right)
=\frac{1}{1-x}.
\]

Hệ số của \(x^n/n!\) là \(n!\), đúng bằng số hoán vị của \(n\) nhãn. Cách suy luận này cho thấy vì sao phép phân rã thành chu trình dẫn đến hàm sinh của hoán vị.

### Ví dụ: Đồ thị có nhãn

Một đồ thị đơn có nhãn gồm \(n\) đỉnh có \(\binom n2\) cặp đỉnh có thể có cạnh. Mỗi cặp hoặc có cạnh hoặc không, nên số đồ thị là

\[
g_n=2^{\binom n2}.
\]

Gọi \(c_n\) là số đồ thị liên thông có nhãn trên \(n\) đỉnh. Mọi đồ thị phân rã duy nhất thành một tập các thành phần liên thông, do đó nếu

\[
G(x)=\sum_{n\ge0}2^{\binom n2}\frac{x^n}{n!},
\qquad
C(x)=\sum_{n\ge1}c_n\frac{x^n}{n!},
\]

ta có

\[
G(x)=\exp(C(x)).
\]

Ta có thể suy ra một truy hồi để tính \(c_n\). Xét thành phần liên thông chứa đỉnh mang nhãn 1. Nếu thành phần này có \(k\) đỉnh, ta chọn thêm \(k-1\) đỉnh từ \(n-1\) đỉnh còn lại, tạo một đồ thị liên thông trên \(k\) đỉnh, rồi tạo đồ thị tùy ý trên \(n-k\) đỉnh còn lại. Vì thế

\[
2^{\binom n2}
=\sum_{k=1}^{n}\binom{n-1}{k-1}c_k
2^{\binom{n-k}{2}},
\]

với quy ước \(2^{\binom02}=1\). Tách số hạng \(k=n\), ta nhận được

\[
\boxed{
c_n=2^{\binom n2}
-\sum_{k=1}^{n-1}\binom{n-1}{k-1}c_k
2^{\binom{n-k}{2}}
}.
\]

Truy hồi này cho phép tính lần lượt số đồ thị liên thông từ số đồ thị đơn tổng cộng. Nó cũng minh họa cách EGF biến một phép phân rã cấu trúc thành quan hệ đại số.

## 6. Quy trình xây dựng EGF cho một bài toán

Khi giải bài toán đếm đối tượng có nhãn, hãy thực hiện lần lượt:

1. **Xác định nhãn.** Nêu rõ tập nhãn có \(n\) phần tử là gì và khi nào hai cấu trúc được xem là khác nhau.
2. **Định nghĩa \(a_n\).** \(a_n\) phải đếm số cấu trúc trên một tập nhãn cố định gồm \(n\) phần tử, chẳng hạn \([n]\).
3. **Viết EGF.** Dùng \(A(x)=\sum a_nx^n/n!\). Kiểm tra các trường hợp nhỏ để xác định số hạng đầu.
4. **Phân rã cấu trúc.** Tìm xem đối tượng là hợp rời, tích các thành phần trên nhãn rời nhau, tập các thành phần, hay phép thay thế.
5. **Chuyển phân rã thành phép toán.** Dùng cộng, nhân, hàm mũ hoặc hợp thành tương ứng với cách ghép đã xác định.
6. **Trích hệ số.** Nếu \(A(x)\) là EGF cuối cùng, kết quả cần tìm là \(a_n=n![x^n]A(x)\).
7. **Kiểm tra bằng trường hợp nhỏ.** Liệt kê trực tiếp với \(n=0,1,2\) hoặc \(n=3\) nếu có thể, rồi so sánh với các hệ số đầu của EGF.

## 7. Những lỗi thường gặp

- **Quên giai thừa.** Nếu \(A(x)=\sum a_nx^n/n!\), số đếm là \(n!\) nhân hệ số của \(x^n\), không phải chính hệ số đó.
- **Dùng EGF cho một bài toán không có nhãn.** Cần xác định xem việc đổi nhãn có tạo ra đối tượng khác hay không. Với các vật giống nhau hoặc cấu hình không phân biệt nhãn, OGF có thể phù hợp hơn.
- **Nhân EGF khi các thành phần dùng chung nhãn.** Phép nhân biểu diễn việc phân chia tập nhãn thành các phần rời nhau. Nếu các thành phần có thể dùng chung một nhãn, cần mô hình khác.
- **Quên thứ tự hoặc tính đối xứng.** Phải xác định các thành phần là có thứ tự hay không. Công thức \(\exp(A(x))\) dành cho tập thành phần không thứ tự; một dãy có thứ tự cần phép xây dựng khác.
- **Dùng hàm mũ khi thành phần rỗng được phép tùy ý.** Cần kiểm tra điều kiện \(A(0)=0\) trong phép tạo tập các thành phần để tránh việc thêm thành phần rỗng không giới hạn.
- **Thế hàm mà không kiểm tra cấu trúc.** \(F(G(x))\) chỉ phù hợp khi mỗi vị trí của cấu trúc ngoài được thay bằng một cấu trúc trong trên tập nhãn không rỗng, rời nhau.

## 8. Bài tập tự kiểm tra

**Bài 1.** Số hoán vị của 5 nhãn phân biệt được suy ra từ EGF \(A(x)=1/(1-x)\) như thế nào?

Ta có

\[
\frac{1}{1-x}=\sum_{n\ge0}x^n
=\sum_{n\ge0}n!\frac{x^n}{n!}.
\]

Vì vậy \(a_5=5!=120\).

**Bài 2.** Có bao nhiêu cách phân hoạch tập \(\{1,2,3\}\) thành các khối không rỗng?

EGF là \(P(x)=\exp(e^x-1)\). Hệ số của \(x^3/3!\) là số Bell \(B_3\). Liệt kê theo số khối: có 1 phân hoạch với một khối, 3 phân hoạch với hai khối và 1 phân hoạch với ba khối. Tổng cộng \(B_3=1+3+1=5\).

**Bài 3.** Có bao nhiêu chu trình khác nhau trên 4 nhãn phân biệt?

EGF của một chu trình là \(C(x)=\log(1/(1-x))=\sum_{n\ge1}x^n/n\). Hệ số của \(x^4/4!\) là \(1/4\), do đó số chu trình là \(4!\cdot(1/4)=6\), cũng bằng \((4-1)!\).

Các bài tập này kiểm tra ba thao tác cơ bản: trích hệ số từ EGF, nhận diện cấu trúc tập các khối và đếm một thành phần có nhãn. Khi áp dụng vào bài toán mới, việc mô tả đúng cách các nhãn được phân chia giữa những thành phần là bước quyết định để chọn phép toán hàm sinh phù hợp.
