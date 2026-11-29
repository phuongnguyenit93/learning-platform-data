# Quan hệ tương đương và các lớp tương đương

Nhiều bài toán cần xem những đối tượng khác nhau là cùng một loại theo một tiêu chí. Hai số nguyên có thể khác giá trị nhưng có cùng số dư khi chia cho 3. Hai chuỗi có thể khác nội dung nhưng có cùng độ dài. Tiêu chí “cùng loại” có thể được mô hình hóa bằng quan hệ tương đương.

Quan hệ tương đương chia miền thành những nhóm không chồng lấn, gọi là các lớp tương đương. Mọi đối tượng thuộc đúng một lớp; hai lớp có phần tử chung thì thực ra là cùng một lớp.

Bài học thuộc chương **Quan hệ**, phát triển cách chuyển từ điều kiện trên từng cặp sang cấu trúc phân nhóm của toàn miền, đồng thời làm rõ vai trò của khóa nhóm và phần tử đại diện trong khoa học máy tính.

## 1. Định nghĩa quan hệ tương đương

Cho \(R\subseteq A\times A\). Quan hệ \(R\) là một **quan hệ tương đương trên \(A\)** nếu có đủ ba tính chất:

### Phản xạ

\[
\forall a\in A,\ aRa.
\]

Mỗi đối tượng tương đương với chính nó.

### Đối xứng

\[
\forall a,b\in A,\ aRb\rightarrow bRa.
\]

Nếu \(a\) tương đương với \(b\), thì \(b\) tương đương với \(a\).

### Bắc cầu

\[
\forall a,b,c\in A,
\bigl(aRb\land bRc\bigr)\rightarrow aRc.
\]

Nếu \(a\) cùng loại với \(b\), và \(b\) cùng loại với \(c\), thì \(a\) phải cùng loại với \(c\).

Thường dùng ký hiệu \(a\sim b\) thay cho \(aRb\) khi đã biết quan hệ đang xét là tương đương.

Cần kiểm tra cả ba tính chất trên đúng miền. Một tên gọi mang ý nghĩa gần gũi như “giống nhau” chưa tự bảo đảm ba điều kiện này.

## 2. Ví dụ nền tảng: Cùng giá trị của một khóa

Cho một hàm \(f:A\rightarrow K\), gán cho mỗi đối tượng một khóa đã xác định. Định nghĩa:

\[
a\sim b
\quad\Longleftrightarrow\quad
f(a)=f(b).
\]

Đây là quan hệ tương đương:

- Phản xạ vì \(f(a)=f(a)\).
- Đối xứng vì từ \(f(a)=f(b)\) suy ra \(f(b)=f(a)\).
- Bắc cầu vì \(f(a)=f(b)\) và \(f(b)=f(c)\) suy ra \(f(a)=f(c)\).

Ví dụ, lấy \(f(s)\) là độ dài chuỗi \(s\). Hai chuỗi tương đương khi có cùng độ dài.

Với miền:

\[
A=\{\texttt{""},\texttt{"a"},\texttt{"b"},
\texttt{"aa"},\texttt{"ab"},\texttt{"bbb"}\},
\]

các nhóm theo khóa độ dài là:

| Khóa độ dài | Các chuỗi trong nhóm |
|---|---|
| 0 | `""` |
| 1 | `"a"`, `"b"` |
| 2 | `"aa"`, `"ab"` |
| 3 | `"bbb"` |

Tiêu chí tương đương phụ thuộc vào \(f\). Nhóm theo độ dài và nhóm theo nội dung sau một phép chuẩn hóa có thể tạo những nhóm khác nhau. Phải xác định khóa phù hợp với điều bài toán muốn xem là cùng loại.

## 3. Một quan hệ gần giống có thể không tương đương

Trên \(\mathbb R\), định nghĩa:

\[
x\approx y\quad\Longleftrightarrow\quad |x-y|\le1.
\]

Quan hệ này phản xạ và đối xứng. Nhưng:

\[
0\approx1,
\qquad 1\approx2,
\qquad 0\not\approx2.
\]

Vì thiếu bắc cầu, nó không phải quan hệ tương đương.

Nếu gom tất cả các đối tượng nối nhau bằng những bước “gần nhau” vào một nhóm, ta đang tạo một quy tắc nhóm khác: có thể có một chuỗi liên hệ qua các đối tượng trung gian. Điều đó không giữ nguyên ý nghĩa “mọi cặp trong nhóm cách nhau không quá 1”.

Một ví dụ khác là quan hệ \(\le\) trên số nguyên. Nó phản xạ và bắc cầu nhưng không đối xứng, nên cũng không phải quan hệ tương đương.

## 4. Định nghĩa lớp tương đương

Cho \(R\) là quan hệ tương đương trên \(A\), và \(a\in A\). **Lớp tương đương của \(a\)** là:

\[
\boxed{[a]_R=\{x\in A:xRa\}.}
\]

Nếu quan hệ đã rõ, viết gọn \([a]\).

Do đối xứng, có thể viết tương đương \([a]=\{x\in A:aRx\}\). Tuy nhiên, khi chứng minh vẫn nên giữ một định nghĩa nhất quán để theo dõi hướng suy luận.

Với ví dụ chuỗi cùng độ dài:

\[
[\texttt{"a"}]=\{\texttt{"a"},\texttt{"b"}\},
\]

\[
[\texttt{"aa"}]=\{\texttt{"aa"},\texttt{"ab"}\}.
\]

Lớp chứa đúng các đối tượng trong miền \(A\) tương đương với đại diện. Nếu miền chỉ có sáu chuỗi đã liệt kê, những chuỗi khác không tự thuộc lớp, dù chúng có cùng độ dài.

### Mỗi lớp không rỗng

Vì \(aRa\), ta có:

\[
a\in[a].
\]

Do đó lớp của một phần tử trong miền luôn không rỗng. Chữ \(a\) là một phần tử, còn \([a]\) là một tập gồm các phần tử; không được đồng nhất hai vai trò đó.

## 5. Hai phần tử tương đương khi và chỉ khi có cùng lớp

**Định lý.** Với \(a,b\in A\):

\[
\boxed{aRb\quad\Longleftrightarrow\quad[a]=[b].}
\]

### Chiều thuận

Giả sử \(aRb\). Ta chứng minh hai bao hàm.

Nếu \(x\in[a]\), thì \(xRa\). Kết hợp \(aRb\) và tính bắc cầu, suy ra \(xRb\), nên \(x\in[b]\). Vậy \([a]\subseteq[b]\).

Ngược lại, nếu \(x\in[b]\), thì \(xRb\). Từ \(aRb\), tính đối xứng cho \(bRa\). Do đó \(xRa\), nên \(x\in[a]\). Vậy \([b]\subseteq[a]\).

Suy ra hai lớp bằng nhau.

### Chiều ngược

Giả sử \([a]=[b]\). Do phản xạ, \(a\in[a]\). Vì hai lớp bằng nhau, \(a\in[b]\), tức \(aRb\). \(\square\)

Định lý cho thấy nhiều phần tử có thể là đại diện của cùng một lớp. Đổi đại diện trong lớp không làm thay đổi tập phần tử của lớp đó.

## 6. Hai lớp hoặc bằng nhau, hoặc rời nhau

Giả sử \([a]\cap[b]\ne\varnothing\). Chọn \(z\) thuộc giao. Khi đó:

\[
zRa,
\qquad zRb.
\]

Từ \(zRa\), đối xứng cho \(aRz\). Kết hợp \(aRz\) và \(zRb\), bắc cầu cho \(aRb\). Theo định lý trước:

\[
[a]=[b].
\]

Vậy:

\[
\boxed{[a]\cap[b]\ne\varnothing
\quad\Longleftrightarrow\quad[a]=[b].}
\]

Chiều từ phải sang trái còn dùng việc lớp không rỗng.

Đặc biệt, hai lớp khác nhau không thể chồng lấn một phần. Chúng phải rời nhau hoàn toàn. Nếu trong một cách phân nhóm ta thấy một đối tượng nằm ở hai nhóm khác nhau có phần tử không giống nhau, các nhóm đó chưa phải những lớp tương đương của cùng một quan hệ tương đương.

## 7. Tập thương

Tập gồm các lớp tương đương được gọi là **tập thương**:

\[
\boxed{A/R=\{[a]_R:a\in A\}.}
\]

Mỗi phần tử của \(A/R\) là một tập con của \(A\).

Trong ví dụ chuỗi:

\[
A/R=
\bigl\{
\{\texttt{""}\},
\{\texttt{"a"},\texttt{"b"}\},
\{\texttt{"aa"},\texttt{"ab"}\},
\{\texttt{"bbb"}\}
\bigr\}.
\]

Tập thương có bốn phần tử, không phải sáu. Khi cho \(a\) chạy qua mọi chuỗi, một số lớp được mô tả lặp lại, nhưng tập hợp chỉ giữ mỗi lớp một lần.

Với quan hệ sinh bởi khóa \(f\), mỗi lớp ứng với một giá trị khóa thực sự xuất hiện. Một khóa trong \(K\) không được đối tượng nào nhận không tạo một lớp rỗng trong tập thương.

### Đại diện không phải bản thân lớp

Có thể dùng `"a"` để đặt tên cho lớp \([\texttt{"a"}]\), nhưng lớp đó vẫn là \(\{\texttt{"a"},\texttt{"b"}\}\), không phải chỉ chuỗi `"a"`.

Việc chọn một đại diện cụ thể là một quyết định thêm. Quan hệ tương đương tự nó không chỉ định phần tử nào phải được chọn làm đại diện chuẩn.

## 8. Ví dụ số học: Đồng dư modulo m

Cho số nguyên \(m\ge1\). Trên \(\mathbb Z\), định nghĩa:

\[
a\equiv b\pmod m
\quad\Longleftrightarrow\quad
m\mid(a-b).
\]

Nghĩa là \(a,b\) có cùng số dư không âm khi chia cho \(m\).

### Kiểm tra ba tính chất

- Phản xạ: \(a-a=0=m\cdot0\).
- Đối xứng: nếu \(a-b=mk\), thì \(b-a=m(-k)\).
- Bắc cầu: nếu \(a-b=mk\) và \(b-c=mt\), thì \(a-c=m(k+t)\).

Các hệ số đều là số nguyên, nên quan hệ là tương đương.

Lớp của \(r\) có dạng:

\[
[r]=\{r+km:k\in\mathbb Z\}.
\]

Với \(m=3\):

\[
[0]=\{\ldots,-6,-3,0,3,6,\ldots\},
\]

\[
[1]=\{\ldots,-5,-2,1,4,7,\ldots\},
\]

\[
[2]=\{\ldots,-4,-1,2,5,8,\ldots\}.
\]

Định lý chia có dư bảo đảm mỗi số nguyên thuộc đúng một trong ba lớp. Vì thế:

\[
\mathbb Z/R=\{[0],[1],[2]\}.
\]

Có vô hạn số nguyên nhưng chỉ có ba lớp theo quan hệ này. Chẳng hạn:

\[
[1]=[4]=[-2].
\]

Tổng quát, modulo \(m\) có đúng \(m\) lớp, với các đại diện thường chọn là \(0,1,\ldots,m-1\). Khi \(m=1\), chỉ có một lớp là toàn bộ \(\mathbb Z\).

## 9. Quan hệ tương đương tạo một phân hoạch

Một **phân hoạch** \(\mathcal P\) của \(A\) là một họ các tập thỏa:

1. Mỗi khối \(C\in\mathcal P\) không rỗng.
2. Hợp của các khối bằng \(A\).
3. Hai khối khác nhau rời nhau.

Các lớp tương đương tạo một phân hoạch:

- Mỗi \([a]\) không rỗng vì chứa \(a\).
- Mỗi \(a\in A\) thuộc \([a]\), nên các lớp phủ hết \(A\).
- Hai lớp khác nhau rời nhau theo định lý đã chứng minh.

Mỗi đối tượng do đó thuộc đúng một lớp. Một lớp có thể có một phần tử, hữu hạn nhiều phần tử hoặc vô hạn phần tử, tùy miền và quan hệ.

### Chiều ngược: Phân hoạch tạo quan hệ tương đương

Cho một phân hoạch \(\mathcal P\) của \(A\). Định nghĩa:

\[
a\sim b
\quad\Longleftrightarrow\quad
\exists C\in\mathcal P,\ a\in C\land b\in C.
\]

Quan hệ này:

- Phản xạ vì mỗi \(a\) thuộc một khối.
- Đối xứng vì “cùng thuộc một khối” không phụ thuộc thứ tự.
- Bắc cầu vì nếu \(a,b\) cùng thuộc khối \(C\), còn \(b,c\) cùng thuộc khối \(D\), thì \(b\in C\cap D\). Các khối phân hoạch không thể giao nhau khi khác nhau, nên \(C=D\), từ đó \(a,c\) cùng một khối.

Các lớp của quan hệ này chính là các khối của phân hoạch. Vì vậy, mô tả theo cặp tương đương và mô tả theo các khối là hai cách nhìn của cùng một cấu trúc.

## 10. Đọc cấu trúc lớp trong ma trận và đồ thị

Với quan hệ tương đương trên một miền hữu hạn, các phần tử trong cùng lớp có quan hệ với nhau theo mọi cặp có thứ tự, kể cả cặp tự thân. Giữa hai lớp khác nhau không có cặp nào thuộc quan hệ.

Ví dụ, với:

\[
A=\{a,b,c,d\},
\qquad \mathcal P=\{\{a,c\},\{b,d\}\},
\]

ma trận theo thứ tự \(a,b,c,d\) là:

\[
\begin{pmatrix}
1&0&1&0\\
0&1&0&1\\
1&0&1&0\\
0&1&0&1
\end{pmatrix}.
\]

Nếu đổi thứ tự thành \(a,c,b,d\), ma trận có hai khối toàn 1 trên đường chéo và các ô ngoài khối bằng 0:

\[
\begin{pmatrix}
1&1&0&0\\
1&1&0&0\\
0&0&1&1\\
0&0&1&1
\end{pmatrix}.
\]

Trong đồ thị có hướng, mỗi lớp là một nhóm mà mọi đỉnh nối đến mọi đỉnh trong nhóm, có đủ khuyên; không có cạnh giữa các nhóm.

Nếu các lớp hữu hạn có kích thước \(n_1,\ldots,n_k\), thì:

\[
|A|=n_1+\cdots+n_k,
\]

và:

\[
|R|=n_1^2+\cdots+n_k^2,
\]

vì một lớp \(n_i\) phần tử tạo \(n_i^2\) cặp có thứ tự. Trong ví dụ hai lớp kích thước 2, quan hệ có \(4+4=8\) cặp.

## 11. Dùng đại diện: Điều kiện độc lập với cách chọn

Giả sử muốn định nghĩa một giá trị trên lớp bằng công thức:

\[
F([a])=g(a).
\]

Vì một lớp có nhiều đại diện, cần chứng minh:

\[
aRb\rightarrow g(a)=g(b).
\]

Nếu không, cùng một lớp có thể bị gán hai giá trị khác nhau tùy phần tử được chọn để viết tên lớp. Khi đó \(F\) chưa được định nghĩa tốt.

### Ví dụ đúng

Với quan hệ chuỗi cùng độ dài, gán cho lớp giá trị độ dài là hợp lệ. Mọi đại diện trong lớp có cùng độ dài theo định nghĩa.

### Ví dụ không hợp lệ

Với quan hệ đồng dư modulo 3, thử đặt \(F([a])\) bằng tính chẵn lẻ của \(a\). Ta có \([0]=[3]\), nhưng 0 chẵn và 3 lẻ. Công thức cho hai giá trị khác nhau trên cùng một lớp, nên không hợp lệ.

Cũng không thể định nghĩa \(F([a])=a\) như một số nguyên mà không quy định đại diện chuẩn: \([1]=[4]\), nhưng 1 khác 4.

Một quy tắc chọn đại diện chuẩn, chẳng hạn số dư trong \(\{0,1,2\}\), là thông tin bổ sung làm cho cách biểu diễn trở nên xác định.

## 12. Liên hệ với phân nhóm và cấu trúc dữ liệu

Khi nhóm dữ liệu theo một khóa \(f\), hai đối tượng cùng nhóm đúng khi khóa bằng nhau. Các nhóm không rỗng là các lớp tương đương theo khóa đó.

Nếu đầu vào là các yêu cầu “hai phần tử này phải cùng nhóm”, có thể duy trì một phân hoạch và hợp hai khối khi xuất hiện một yêu cầu mới. Cấu trúc thường gọi là *union–find* hỗ trợ cách quản lý các nhóm như vậy.

Về mặt ý nghĩa, khi hợp các nhóm, mọi phần tử trong hai nhóm được xem là cùng lớp. Nếu biết \(a\) phải cùng lớp với \(b\), rồi \(b\) phải cùng lớp với \(c\), tính bắc cầu cũng đặt \(a,c\) cùng lớp.

Điều này phù hợp khi các cặp đầu vào thật sự là ràng buộc tương đương. Nếu cặp đầu vào chỉ mô tả một quan hệ gần nhau không bắc cầu, việc gom theo chuỗi liên hệ sẽ tạo một quan hệ mới và cần được hiểu theo quy tắc mới đó.

Đại diện được một cấu trúc dữ liệu chọn để quản lý khối cũng không tự mang ý nghĩa là phần tử nhỏ nhất hoặc tên chuẩn của cả nhóm. Muốn có tính chất như vậy, cần định nghĩa và duy trì thêm.

## 13. Các trường hợp biên

### Quan hệ bằng nhau

Quan hệ \(aRb\) khi và chỉ khi \(a=b\) là tương đương. Mỗi lớp là một tập một phần tử, nên tập thương có một lớp cho mỗi phần tử ban đầu.

### Quan hệ toàn phần theo nghĩa chứa mọi cặp

Quan hệ \(R=A\times A\) là tương đương. Nếu \(A\ne\varnothing\), mọi phần tử cùng nằm trong một lớp là \(A\), nên:

\[
A/R=\{A\}.
\]

### Miền rỗng

Trên \(A=\varnothing\), quan hệ duy nhất là \(R=\varnothing\). Ba tính chất đều đúng vì không có phần tử nào vi phạm. Tập thương là \(\varnothing\), bởi không có phần tử nào để lấy lớp.

Có thể xem họ rỗng là phân hoạch của tập rỗng: nó không có khối rỗng nào và hợp của họ là rỗng. Không tạo thêm một lớp rỗng vào tập thương, vì các lớp luôn được sinh từ phần tử của miền.

## 14. Những lỗi thường gặp

### Chỉ kiểm tra phản xạ và đối xứng

Một quan hệ có thể thỏa cả hai nhưng thiếu bắc cầu, như quan hệ cách nhau không quá 1. Khi đó những nhóm “các phần tử liên quan đến một đại diện” có thể chồng lấn mà không bằng nhau.

### Nhầm phần tử với lớp

\(a\) là một đối tượng của \(A\); \([a]\) là một tập con của \(A\); \(A/R\) là tập các lớp. Cần giữ đúng mức phần tử khi đếm hoặc dùng quan hệ thuộc.

### Cho rằng mỗi phần tử tạo một lớp khác nhau

Nếu \(aRb\), hai tên \([a],[b]\) chỉ cùng một lớp. Tập thương không giữ bản sao cho mỗi cách đặt tên.

### Quên miền của lớp

Lớp chỉ thu thập phần tử trong miền đã chọn. Cùng tiêu chí độ dài nhưng thay tập chuỗi đầu vào có thể thay các phần tử của lớp.

### Coi phần tử đại diện là duy nhất

Quan hệ xác định lớp, không mặc nhiên chỉ định một đại diện chuẩn. Mọi quy tắc chọn đại diện cần được nêu riêng.

### Định nghĩa trên lớp mà không kiểm tra đại diện

Nếu công thức thay đổi khi đổi \(a\) sang một \(b\) tương đương, nó chưa cho một giá trị xác định trên tập thương.

## 15. Bài tập có lời giải

### Bài 1: Cùng tính chẵn lẻ

Trên \(\mathbb Z\), định nghĩa \(a\sim b\) nếu \(a,b\) có cùng tính chẵn lẻ. Các lớp là gì?

**Lời giải:** Có hai lớp: tập số nguyên chẵn và tập số nguyên lẻ. Đây là quan hệ đồng dư modulo 2, nên phản xạ, đối xứng và bắc cầu. Mỗi số nguyên thuộc đúng một lớp.

### Bài 2: Cùng lớp modulo 3

Các lớp \([-1]\), \([2]\), \([5]\) có khác nhau không khi xét modulo 3?

**Lời giải:** Không. Hiệu giữa mỗi cặp số chia hết cho 3, nên chúng tương đương và có cùng lớp. Các ký hiệu đó là ba tên đại diện cho cùng một phần tử của tập thương.

### Bài 3: Thiếu bắc cầu

Trên \(A=\{1,2,3\}\), quan hệ chứa mọi cặp tự thân cùng \((1,2),(2,1),(2,3),(3,2)\). Nó có phải tương đương không?

**Lời giải:** Không. Nó phản xạ và đối xứng nhưng có \(1R2\), \(2R3\) mà thiếu \(1R3\). Muốn cả ba phần tử cùng một lớp tương đương, còn phải có \((1,3)\) và \((3,1)\).

### Bài 4: Từ phân hoạch sang quan hệ

Cho phân hoạch \(\{\{1,3,5\},\{2,4\}\}\) của \(A=\{1,2,3,4,5\}\). Quan hệ cùng khối có bao nhiêu cặp?

**Lời giải:** Khối ba phần tử tạo \(3^2=9\) cặp, khối hai phần tử tạo \(2^2=4\) cặp. Tổng cộng 13 cặp. Tập thương có hai phần tử là hai khối.

### Bài 5: Hai lớp có giao

Biết \([a]\cap[b]\) chứa một phần tử \(z\). Có thể hai lớp chỉ giao nhau ở riêng \(z\) và còn có những phần riêng khác không?

**Lời giải:** Không đối với lớp của một quan hệ tương đương. Từ \(zRa,zRb\), suy ra \(aRb\), nên \([a]=[b]\). Hai lớp hoặc hoàn toàn bằng nhau, hoặc rời nhau.

### Bài 6: Công thức trên tập thương

Với quan hệ chuỗi cùng độ dài, có thể gán cho mỗi lớp ký tự đầu của một đại diện tùy ý không?

**Lời giải:** Không nói chung. Lớp chứa `"a"` và `"b"` có các đại diện với ký tự đầu khác nhau. Ngoài ra, lớp chuỗi rỗng không có ký tự đầu. Cần một quy tắc có miền xác định phù hợp và không thay đổi khi đổi đại diện.

## 16. Cách sử dụng quan hệ tương đương trong mô hình

Trước hết, xác định điều gì làm hai đối tượng được xem là cùng loại và chứng minh đủ phản xạ, đối xứng, bắc cầu. Sau đó lập lớp, nhận ra các tên lớp trùng nhau và mô tả tập thương như một tập các nhóm rời nhau phủ hết miền.

Nếu chọn đại diện hoặc tính một giá trị từ đại diện, hãy kiểm tra kết quả có độc lập với cách chọn hay không. Những bước này giữ cho việc phân nhóm dựa trên một cấu trúc toán học nhất quán và làm rõ thông tin nào được giữ lại khi chuyển từ đối tượng riêng lẻ sang lớp tương đương.