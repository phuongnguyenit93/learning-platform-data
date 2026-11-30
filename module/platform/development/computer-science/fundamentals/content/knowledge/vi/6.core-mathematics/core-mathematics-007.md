# Quy nạp toán học và quy nạp theo cấu trúc

Một chương trình có thể chạy đúng với mười bộ dữ liệu mà vẫn sai ở bộ thứ mười một. Khi khẳng định thuật toán đúng với **mọi đầu vào hợp lệ**, ta cần một lập luận vượt ra ngoài việc thử từng trường hợp. **Quy nạp toán học** (*mathematical induction*) và **quy nạp theo cấu trúc** (*structural induction*) là hai phương pháp chứng minh giúp bao quát những tập đối tượng rất lớn, thậm chí vô hạn, bằng một số bước suy luận hữu hạn.

Quy nạp toán học thường đi theo **kích thước hoặc chỉ số số nguyên**: đúng ở điểm bắt đầu và đúng ở bước kế tiếp thì đúng với toàn bộ dãy chỉ số. Quy nạp theo cấu trúc đi theo **cách xây đối tượng**: đúng với những đối tượng cơ bản và được bảo toàn khi ghép các đối tượng nhỏ thành đối tượng lớn thì đúng với mọi đối tượng được xây dựng theo quy tắc ấy.

Đây là phần nền tảng của khoa học máy tính. Nó giúp chứng minh tính đúng của vòng lặp, hàm đệ quy, thao tác trên danh sách/cây, bộ tối ưu biểu thức, thuật toán trên đồ thị và các quy tắc xử lý dữ liệu trong hệ thống thực tế.

## 1. Vì sao phải dùng quy nạp?

Xét phát biểu:

\[
1+2+\cdots+n=\frac{n(n+1)}2,\qquad n\ge1.
\]

Thử \(n=1,2,3\) chỉ xác nhận ba trường hợp. Vì số nguyên dương là vô hạn, không thể xem việc thử một số hữu hạn trường hợp là chứng minh tổng quát. Quy nạp giải quyết vấn đề bằng cách xác lập:

1. **Điểm bắt đầu:** phát biểu đúng tại giá trị nhỏ nhất.
2. **Khả năng truyền tính đúng:** nếu phát biểu đúng tại một giá trị tùy ý thì nó đúng ở giá trị tiếp theo.

Ví dụ trực giác giống một hàng quân cờ domino: quân đầu tiên đổ, và khi quân thứ \(k\) đổ thì quân thứ \(k+1\) cũng đổ. Tuy nhiên, đây chỉ là hình dung; **chứng minh** phải thực sự chỉ ra điều kiện cơ sở và bước chuyển hợp lệ.

Không nên nhầm **quy nạp toán học** với **suy luận quy nạp từ quan sát** trong đời thường. Từ một loạt lần thử thành công, ta chỉ có bằng chứng thực nghiệm; trong quy nạp toán học, ta có một quy tắc suy diễn chặt chẽ bao quát mọi trường hợp thuộc miền đã nêu.

## 2. Nguyên lý quy nạp toán học

Giả sử \(P(n)\) là một mệnh đề xác định cho mỗi số nguyên \(n\ge n_0\). Muốn chứng minh:

\[
\forall n\in\mathbb Z,\ n\ge n_0:\ P(n),
\]

ta thực hiện hai phần.

**Bước cơ sở (base case):** chứng minh \(P(n_0)\) đúng.

**Bước quy nạp (inductive step):** với một số nguyên **tùy ý** \(k\ge n_0\), giả sử \(P(k)\) đúng (đây là **giả thiết quy nạp**) và từ đó chứng minh \(P(k+1)\) đúng:

\[
P(k)\Longrightarrow P(k+1).
\]

Khi cả hai bước được chứng minh, nguyên lý quy nạp cho phép kết luận \(P(n)\) đúng với **mọi** \(n\ge n_0\).

~~~text
P(n0) đúng
   |
   v
P(n0+1) đúng
   |
   v
P(n0+2) đúng
   |
  ...
   |
   v
P(n) đúng với mọi n >= n0
~~~

Điểm cần phân biệt: trong bước quy nạp, ta **được phép giả sử** \(P(k)\) đúng để chứng minh một mệnh đề kéo theo. Ta **không được** đơn giản tuyên bố \(P(k+1)\) đúng hoặc ngầm dùng kết luận cần chứng minh mà chưa có lập luận.

### 2.1. Ví dụ: tổng các số lẻ đầu tiên

**Mệnh đề:** Với mọi số nguyên \(n\ge1\):

\[
1+3+5+\cdots+(2n-1)=n^2.
\]

**Cơ sở:** \(n=1\), vế trái là \(1\), vế phải là \(1^2=1\). Mệnh đề đúng.

**Giả thiết quy nạp:** với \(k\ge1\) tùy ý, giả sử:

\[
1+3+\cdots+(2k-1)=k^2.
\]

**Bước quy nạp:** tổng \(k+1\) số lẻ đầu tiên bằng tổng \(k\) số lẻ đầu cộng với số lẻ kế tiếp:

\[
\begin{aligned}
1+3+\cdots+(2k-1)+(2(k+1)-1)
&=k^2+(2k+1)\\
&=(k+1)^2.
\end{aligned}
\]

Đây chính là \(P(k+1)\). Vậy theo nguyên lý quy nạp, công thức đúng với mọi \(n\ge1\).

**Tại sao lập luận này hợp lệ?** Vì trong bước quy nạp, ta chỉ thay **đoạn tổng đã được giả sử đúng** bằng \(k^2\), rồi biến đổi đại số để thu được biểu thức của trường hợp kế tiếp.

### 2.2. Ví dụ: tính chia hết

**Mệnh đề:** Với mọi số nguyên \(n\ge1\), số \(7^n-1\) chia hết cho \(6\).

**Cơ sở:** \(7^1-1=6\), chia hết cho \(6\).

**Giả thiết quy nạp:** giả sử \(7^k-1=6m\) với \(m\in\mathbb Z\).

**Bước quy nạp:**

\[
\begin{aligned}
7^{k+1}-1
&=7\cdot7^k-1\\
&=7(7^k-1)+6\\
&=7\cdot6m+6\\
&=6(7m+1).
\end{aligned}
\]

Vì \(7m+1\) là số nguyên, \(7^{k+1}-1\) chia hết cho \(6\). Kết luận đúng với mọi \(n\ge1\).

Ví dụ này minh họa một thao tác phổ biến: **biến đổi biểu thức ở bước \(k+1\)** sao cho xuất hiện đúng biểu thức đã biết từ giả thiết quy nạp.

### 2.3. Ví dụ: chứng minh một bất đẳng thức

**Mệnh đề:** Với mọi số nguyên \(n\ge0\):

\[
2^n\ge n+1.
\]

**Cơ sở:** \(n=0\), \(2^0=1=0+1\).

**Giả thiết quy nạp:** \(2^k\ge k+1\) với \(k\ge0\).

**Bước quy nạp:** từ giả thiết:

\[
2^{k+1}=2\cdot2^k\ge2(k+1)\ge k+2.
\]

Bất đẳng thức cuối đúng vì \(2k+2\ge k+2\) khi \(k\ge0\). Suy ra \(P(k+1)\).

Ở chứng minh bất đẳng thức, cần giải thích tại sao **mỗi phép nhân hoặc so sánh bảo toàn chiều**. Nếu nhân một bất đẳng thức với số âm mà không đổi chiều, bước suy luận sẽ sai.

## 3. Quy nạp mạnh: dùng tất cả trường hợp nhỏ hơn

**Quy nạp mạnh** (*strong induction*) có bước quy nạp khác về cách đặt giả thiết. Để chứng minh \(P(n)\) cho mọi \(n\ge n_0\), ta:

1. Chứng minh các trường hợp cơ sở cần thiết.
2. Với \(n>n_0\), giả sử **mọi** phát biểu \(P(m)\) đã đúng cho \(n_0\le m<n\).
3. Dùng các giả thiết ấy để chứng minh \(P(n)\).

Ta viết:

\[
\left(\forall m\in\mathbb Z,\ n_0\le m<n:\ P(m)\right)\Longrightarrow P(n).
\]

Quy nạp mạnh **không mạnh hơn về khả năng chứng minh** so với quy nạp thường trên số nguyên không âm: hai nguyên lý tương đương. Từ “mạnh” chỉ cho biết **giả thiết quy nạp được dùng ở bước chuyển có nhiều trường hợp hơn**, nên thường diễn đạt tự nhiên hơn khi một bài toán phụ thuộc vào nhiều kích thước nhỏ.

### 3.1. Ví dụ: mọi số nguyên từ 2 trở lên phân tích được thành tích số nguyên tố

**Mệnh đề:** Mọi số nguyên \(n\ge2\) hoặc là số nguyên tố, hoặc là tích của một số hữu hạn các số nguyên tố.

**Cơ sở:** \(n=2\) là số nguyên tố.

**Bước quy nạp mạnh:** xét \(n>2\). Giả sử mệnh đề đúng với **mọi** số nguyên \(m\) thỏa \(2\le m<n\).

- Nếu \(n\) là số nguyên tố, mệnh đề đúng ngay.
- Nếu \(n\) là hợp số, tồn tại \(a,b\in\mathbb Z\) với \(n=ab\) và \(2\le a<n,\ 2\le b<n\).
- Theo giả thiết quy nạp mạnh, cả \(a\) và \(b\) đều phân tích được thành tích các số nguyên tố.
- Ghép hai tích ấy thu được một phân tích của \(n\) thành tích các số nguyên tố.

Vậy mệnh đề đúng với \(n\), và do đó đúng cho mọi số nguyên \(n\ge2\).

Chứng minh này xác lập **sự tồn tại** của phân tích thành thừa số nguyên tố; nó **chưa chứng minh tính duy nhất** của phân tích ấy. Hai kết luận không nên được đánh đồng.

### 3.2. Vì sao quy nạp thường ở đây bất tiện?

Khi \(n\) là hợp số, bài toán con có kích thước \(a\) và \(b\), chứ không nhất thiết là \(n-1\). Giả thiết chỉ biết \(P(n-1)\) không trực tiếp áp dụng cho cả hai thừa số. Quy nạp mạnh cho phép sử dụng **mọi kích thước nhỏ hơn \(n\)**, đúng với cấu trúc của phép phân tích.

Tương tự, để chứng minh thuật toán đệ quy đúng khi nó gọi lại trên những đầu vào có kích thước nhỏ tùy ý, quy nạp mạnh theo kích thước đầu vào thường là cách diễn đạt phù hợp.

### 3.3. Khi công thức phụ thuộc vào nhiều chỉ số trước đó

Dãy Fibonacci được định nghĩa bởi:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)\ (n\ge2).
\]

Nếu chứng minh một tính chất thông qua **hai** số hạng trước đó, ta cần giả thiết cho cả \(F(k)\) và \(F(k-1)\). Có thể dùng quy nạp mạnh, hoặc dùng quy nạp thường với **hai trường hợp cơ sở** và giả thiết được mở rộng thành cặp tính chất. Chọn phương pháp nào rõ ràng hơn phụ thuộc phát biểu cần chứng minh.

Không có quy tắc rằng “quy nạp luôn chỉ cần một cơ sở”. Cơ sở phải đủ để các bước chuyển **thực sự bao phủ** mọi đối tượng thuộc miền.

## 4. Vì sao quy nạp đúng? Liên hệ nguyên lý thứ tự tốt

Tập số nguyên không âm có tính chất **thứ tự tốt** (*well-ordering*): mọi tập con **không rỗng** của nó đều có phần tử nhỏ nhất. Từ đó có thể hiểu tại sao quy nạp cho một kết luận tổng quát.

Giả sử ta đã chứng minh \(P(n_0)\) và \(P(k)\Rightarrow P(k+1)\) với mọi \(k\ge n_0\), nhưng vẫn tồn tại một số \(n\ge n_0\) làm \(P(n)\) sai.

Xét tập các **phản ví dụ**. Vì tập này không rỗng và được chặn dưới bởi \(n_0\), nó có phần tử nhỏ nhất \(m\).

- \(m\) không thể bằng \(n_0\), vì cơ sở đã đúng.
- Do đó \(m>n_0\), và \(m-1\ge n_0\).
- Vì \(m\) là phản ví dụ **nhỏ nhất**, \(P(m-1)\) đúng.
- Theo bước quy nạp, \(P(m)\) phải đúng, mâu thuẫn với việc \(m\) là phản ví dụ.

Suy ra không tồn tại phản ví dụ, nên phát biểu đúng với mọi \(n\ge n_0\).

Đây là **chứng minh bằng phản ví dụ nhỏ nhất**, liên kết nguyên lý quy nạp với **chứng minh phản chứng**. Trong khoa học máy tính, cùng ý tưởng xuất hiện khi ta chứng minh rằng không thể có một đầu vào nhỏ nhất làm thuật toán sai nếu mọi bài toán con nhỏ hơn đều đã được xử lý đúng.

## 5. Từ quy nạp trên số đến quy nạp theo cấu trúc

Không phải mọi dữ liệu đều được mô tả tự nhiên bằng một số nguyên \(n\). Cấu trúc chương trình thường có dạng **lồng nhau**:

- Danh sách gồm danh sách rỗng hoặc một phần tử gắn với một danh sách còn lại.
- Cây gồm nút cơ sở hoặc nút chứa các cây con.
- Biểu thức gồm hằng số, biến hoặc toán tử kết hợp các biểu thức con.
- Tài liệu cú pháp, lệnh chương trình và cấu trúc dữ liệu khác được xây theo **quy tắc sinh**.

Đối với những đối tượng như vậy, **quy nạp theo cấu trúc** chứng minh tính chất \(P(x)\) bằng cách bám sát **cách tạo ra \(x\)**.

Giả sử một kiểu dữ liệu được định nghĩa bởi các **constructor** (quy tắc tạo đối tượng). Phương pháp chung:

1. **Cơ sở:** chứng minh tính chất cho mọi đối tượng tạo bởi constructor **không có thành phần đệ quy**.
2. **Bước cấu trúc:** với mỗi constructor có các thành phần con cùng kiểu, **giả sử tính chất đúng trên tất cả thành phần con đó**, rồi chứng minh nó đúng cho đối tượng được ghép.
3. Kết luận tính chất đúng trên **mọi đối tượng hữu hạn** được tạo ra bởi các quy tắc định nghĩa.

~~~text
Các constructor cơ bản
      |
      v
Thuộc tính P đúng cho đối tượng nhỏ nhất
      |
      v
Với mỗi constructor ghép:
  giả sử P đúng cho các cấu trúc con
  chứng minh P đúng cho cấu trúc mới
      |
      v
P đúng cho mọi cấu trúc hữu hạn hợp lệ
~~~

Điểm cốt lõi là **giả thiết quy nạp được gắn với các cấu trúc con**, không đơn thuần với “chỉ số \(k\)” như ở quy nạp thường. Quy nạp theo cấu trúc có thể xem là một dạng quy nạp trên quan hệ “được xây từ cấu trúc con nhỏ hơn”.

## 6. Quy nạp trên danh sách: chứng minh phép nối bảo toàn độ dài

Xét các danh sách hữu hạn tạo bởi hai constructor:

\[
\operatorname{List}(A) ::= \operatorname{Nil}\mid
\operatorname{Cons}(x,xs),
\]

trong đó \(x\in A\) và \(xs\) là một danh sách cùng kiểu.

- \(\operatorname{Nil}\) là danh sách rỗng.
- \(\operatorname{Cons}(x,xs)\) là danh sách có phần tử đầu \(x\), phần còn lại là \(xs\).

Các thao tác được định nghĩa đệ quy:

\[
\begin{aligned}
\operatorname{len}(\operatorname{Nil})&=0,\\
\operatorname{len}(\operatorname{Cons}(x,xs))&=1+\operatorname{len}(xs),\\
\operatorname{append}(\operatorname{Nil},ys)&=ys,\\
\operatorname{append}(\operatorname{Cons}(x,xs),ys)
&=\operatorname{Cons}(x,\operatorname{append}(xs,ys)).
\end{aligned}
\]

**Mệnh đề cần chứng minh:** Với mọi danh sách hữu hạn \(xs\) và \(ys\):

\[
\boxed{\operatorname{len}(\operatorname{append}(xs,ys))
=\operatorname{len}(xs)+\operatorname{len}(ys).}
\]

Ta **quy nạp theo cấu trúc của \(xs\)**, trong khi \(ys\) là một danh sách **tùy ý nhưng cố định**.

### 6.1. Trường hợp cơ sở: danh sách rỗng

Với \(xs=\operatorname{Nil}\):

\[
\begin{aligned}
\operatorname{len}(\operatorname{append}(\operatorname{Nil},ys))
&=\operatorname{len}(ys)\\
&=0+\operatorname{len}(ys)\\
&=\operatorname{len}(\operatorname{Nil})+\operatorname{len}(ys).
\end{aligned}
\]

Vậy tính chất đúng ở cơ sở.

### 6.2. Bước cấu trúc: thêm một phần tử ở đầu

Giả sử \(xs\) là một danh sách bất kỳ, và **giả thiết quy nạp** nói rằng:

\[
\operatorname{len}(\operatorname{append}(xs,ys))
=\operatorname{len}(xs)+\operatorname{len}(ys).
\]

Ta cần chứng minh tính chất cho \(\operatorname{Cons}(x,xs)\):

\[
\begin{aligned}
&\operatorname{len}(
  \operatorname{append}(\operatorname{Cons}(x,xs),ys))\\
&=\operatorname{len}(
  \operatorname{Cons}(x,\operatorname{append}(xs,ys)))\\
&=1+\operatorname{len}(\operatorname{append}(xs,ys))\\
&=1+\operatorname{len}(xs)+\operatorname{len}(ys)\\
&=\operatorname{len}(\operatorname{Cons}(x,xs))+\operatorname{len}(ys).
\end{aligned}
\]

Dòng thứ ba sử dụng **giả thiết quy nạp**. Mệnh đề đúng cho danh sách mới. Vì mọi danh sách hữu hạn được tạo bởi `Nil` và `Cons`, tính chất đúng cho tất cả chúng.

### 6.3. Cài đặt minh họa bằng Python

Trong Python, danh sách thường được lưu bằng cấu trúc `list`, nhưng có thể biểu diễn ý tưởng constructor bằng **tuple**:

~~~python
NIL = None


def cons(head, tail):
    return (head, tail)


def length(xs):
    if xs is NIL:
        return 0
    head, tail = xs
    return 1 + length(tail)


def append(xs, ys):
    if xs is NIL:
        return ys
    head, tail = xs
    return cons(head, append(tail, ys))


xs = cons(4, cons(7, NIL))
ys = cons(2, NIL)

assert length(append(xs, ys)) == length(xs) + length(ys) == 3
~~~

Đoạn mã thể hiện trực tiếp hai trường hợp trong chứng minh. Nó phù hợp với danh sách nhỏ để học khái niệm; đệ quy tuyến tính rất sâu có thể chạm giới hạn ngăn xếp của Python. Trong ứng dụng thực tế, vòng lặp và cấu trúc dữ liệu chuẩn thường phù hợp hơn nếu chỉ cần nối hoặc duyệt danh sách dài.

## 7. Quy nạp trên cây: mỗi nhánh đều cần giả thiết

Một **cây nhị phân đầy đủ** (*full binary tree*, theo nghĩa mỗi nút trong có **đúng hai** con) có thể được xây bởi:

\[
\operatorname{Tree}::=
\operatorname{Leaf}(v)\ \mid\
\operatorname{Fork}(left,right).
\]

Ở đây mỗi đối tượng là một cây **hữu hạn và không rỗng**. Có hai loại nút:

- **Leaf:** nút lá, không có con.
- **Fork:** nút trong, có đúng hai cây con.

Gọi \(L(T)\) là **số lá**, \(I(T)\) là **số nút trong** của cây \(T\). Ta muốn chứng minh:

\[
\boxed{L(T)=I(T)+1.}
\]

### 7.1. Cơ sở: cây chỉ gồm một lá

Với \(T=\operatorname{Leaf}(v)\), ta có:

\[
L(T)=1,\qquad I(T)=0.
\]

Suy ra \(L(T)=I(T)+1\). Cơ sở đúng.

### 7.2. Bước cấu trúc: ghép hai cây con

Giả sử mệnh đề đúng với **cả hai** cây con \(A,B\):

\[
L(A)=I(A)+1,\qquad L(B)=I(B)+1.
\]

Xét \(T=\operatorname{Fork}(A,B)\). Số lá và số nút trong lần lượt là:

\[
L(T)=L(A)+L(B),
\]

\[
I(T)=1+I(A)+I(B).
\]

Áp dụng hai giả thiết quy nạp:

\[
\begin{aligned}
L(T)&=I(A)+1+I(B)+1\\
&=I(A)+I(B)+2\\
&=[1+I(A)+I(B)]+1\\
&=I(T)+1.
\end{aligned}
\]

Vậy tính chất đúng cho constructor `Fork`, và theo quy nạp cấu trúc, đúng với mọi cây hữu hạn được định nghĩa như trên.

### 7.3. Vì sao phải ghi chính xác định nghĩa cây?

Nếu cho phép nút trong chỉ có **một** con, công thức \(L=I+1\) có thể sai. Ví dụ cây gồm một nút gốc có một lá con thì \(L=1\), \(I=1\), nhưng \(1\ne1+1\).

Phản ví dụ này không bác bỏ chứng minh vừa làm: nó **nằm ngoài miền của mệnh đề**, vì không thỏa định nghĩa cây nhị phân đầy đủ. Do vậy, đặc tả miền đối tượng là một phần của chứng minh, không phải chi tiết phụ.

### 7.4. Trực quan bằng sơ đồ

~~~text
               Fork              Nút trong: 3
              /    \             Nút lá:    4
           Fork     Leaf(D)
          /    \
       Leaf(A)  Fork
               /   \
           Leaf(B) Leaf(C)

L = 4; I = 3; L = I + 1
~~~

Trong một nền tảng học tập, cây có thể biểu diễn menu bài học hoặc cú pháp một biểu thức. Quy nạp theo cấu trúc giúp chứng minh các quy tắc **duyệt, đếm, chuyển đổi** đúng với mọi cây hợp lệ, thay vì phải liệt kê từng hình dạng cây.

## 8. Quy nạp theo cấu trúc của biểu thức: bộ tối ưu có giữ nguyên kết quả?

Trình biên dịch và bộ xử lý công thức thường nhận **cây cú pháp trừu tượng** (*abstract syntax tree – AST*). Xét ngôn ngữ biểu thức số nguyên thuần túy:

\[
e ::= \operatorname{Num}(n)\mid\operatorname{Add}(e_1,e_2),
\]

trong đó \(n\in\mathbb Z\). Ngữ nghĩa tính giá trị được định nghĩa:

\[
\begin{aligned}
\operatorname{eval}(\operatorname{Num}(n))&=n,\\
\operatorname{eval}(\operatorname{Add}(a,b))
&=\operatorname{eval}(a)+\operatorname{eval}(b).
\end{aligned}
\]

Giả sử một phép **tối ưu biểu thức** xóa các phép cộng với 0. Nó làm việc từ các biểu thức con lên, có thể áp dụng các luật:

\[
\operatorname{Add}(\operatorname{Num}(0),x)\to x,
\]

\[
\operatorname{Add}(x,\operatorname{Num}(0))\to x.
\]

Với những trường hợp còn lại, giữ nút `Add` sau khi tối ưu hai nhánh. Điều phải chứng minh là:

\[
\boxed{\forall e:\ \operatorname{eval}(\operatorname{simplify}(e))
=\operatorname{eval}(e).}
\]

Đây là mệnh đề **bảo toàn ngữ nghĩa**: biến đổi cấu trúc bên trong mà không đổi giá trị quan sát được.

### 8.1. Chứng minh theo các constructor

**Cơ sở — `Num(n)`:** hàm tối ưu giữ nguyên hằng số. Vì vậy hai vế của đẳng thức cùng bằng \(n\).

**Bước — `Add(a,b)`:** giả sử:

\[
\operatorname{eval}(\operatorname{simplify}(a))
=\operatorname{eval}(a),
\]

\[
\operatorname{eval}(\operatorname{simplify}(b))
=\operatorname{eval}(b).
\]

Đặt \(a'=\operatorname{simplify}(a)\), \(b'=\operatorname{simplify}(b)\).

- Nếu \(a'\) là `Num(0)`, `simplify(Add(a,b))` trả \(b'\). Giá trị đó bằng \(\operatorname{eval}(b)=0+\operatorname{eval}(b)=\operatorname{eval}(\operatorname{Add}(a,b))\).
- Nếu \(b'\) là `Num(0)`, lập luận đối xứng: kết quả trả \(a'\) có cùng giá trị với biểu thức ban đầu.
- Nếu không thuộc hai trường hợp trên, kết quả là `Add(a',b')`. Theo hai giả thiết quy nạp, giá trị của nó bằng tổng giá trị của \(a\) và \(b\), đúng với biểu thức ban đầu.

Như vậy phép tối ưu bảo toàn giá trị cho constructor `Add`. Theo quy nạp cấu trúc, nó đúng cho mọi biểu thức hữu hạn của ngôn ngữ đã định nghĩa.

### 8.2. Một cài đặt minh họa

~~~python
# Biểu thức có dạng ("num", n) hoặc ("add", left, right).
def evaluate(expr):
    if expr[0] == "num":
        return expr[1]
    if expr[0] == "add":
        return evaluate(expr[1]) + evaluate(expr[2])
    raise ValueError("Biểu thức không hợp lệ")


def simplify(expr):
    if expr[0] == "num":
        return expr
    if expr[0] != "add":
        raise ValueError("Biểu thức không hợp lệ")

    left = simplify(expr[1])
    right = simplify(expr[2])
    if left == ("num", 0):
        return right
    if right == ("num", 0):
        return left
    return ("add", left, right)


expr = ("add", ("num", 0),
        ("add", ("num", 7), ("num", 0)))
assert evaluate(expr) == 7
assert evaluate(simplify(expr)) == 7
assert simplify(expr) == ("num", 7)
~~~

Chứng minh ở trên giả định **các biểu thức hữu hạn, đúng cú pháp, tính toán trên số nguyên toán học và không có tác dụng phụ**. Nếu mở rộng sang số dấu phẩy động, phép toán có thể chịu quy tắc làm tròn hoặc giá trị đặc biệt; nếu biểu thức có tác dụng phụ, việc xóa hoặc sắp xếp lại thao tác có thể đổi hành vi. Vì vậy, khi áp dụng một quy tắc tối ưu cho ngôn ngữ thật, phải xem xét **ngữ nghĩa thật của ngôn ngữ**, không chỉ luật đại số lý tưởng.

## 9. Quy nạp và tính đúng của chương trình

Quy nạp xuất hiện trực tiếp trong hai mô hình lập trình quen thuộc:

1. **Vòng lặp:** quy nạp trên số lần lặp, thể hiện qua **bất biến vòng lặp**.
2. **Hàm đệ quy:** quy nạp trên kích thước đầu vào hoặc cấu trúc dữ liệu, thể hiện qua **giả thiết rằng các lời gọi trên bài toán con trả đúng kết quả**.

### 9.1. Ví dụ vòng lặp: chứng minh hàm tính tổng

~~~python
def sum_values(values):
    total = 0
    for value in values:
        total += value
    return total
~~~

Giả sử danh sách `values` gồm \(n\) số nguyên và phép cộng được hiểu là phép cộng số nguyên **không tràn**. Đặt:

\[
P(k):\quad total=\sum_{i=0}^{k-1}values[i]
\]

**ngay trước** khi xử lý phần tử thứ \(k\), với \(0\le k\le n\).

- **Cơ sở \(k=0\):** chưa xử lý phần tử nào, `total=0` bằng tổng rỗng.
- **Bước quy nạp:** nếu trước lượt \(k\), `total` bằng tổng \(k\) phần tử đầu, sau phép cập nhật `total += values[k]`, nó bằng tổng \(k+1\) phần tử đầu.
- **Kết thúc:** sau \(n\) lượt, `total` bằng tổng toàn danh sách.

Lập luận này chứng minh **tính đúng một phần** (*partial correctness*) của kết quả khi vòng lặp kết thúc. Với danh sách hữu hạn và vòng lặp `for` duyệt từng phần tử một lần, ta còn có cơ sở để kết luận **tính dừng**.

### 9.2. Ví dụ đệ quy: chứng minh hàm tính tổng trên cây

Với một cây có nút chứa giá trị và các cây con, định nghĩa:

\[
\operatorname{treeSum}(T)=value(T)+
\sum_{C\in children(T)}\operatorname{treeSum}(C).
\]

Chứng minh thuật toán trả đúng tổng của các giá trị nút bằng **quy nạp cấu trúc**:

- **Nút lá:** không có con; hàm trả giá trị của chính nút, đúng.
- **Nút có con:** giả sử lời gọi trên **mỗi cây con** trả đúng tổng của cây con đó. Cộng kết quả các con với giá trị nút hiện tại sẽ cho đúng tổng của toàn cây vì mỗi nút nằm ở đúng một phần.

Tính đúng này giả định đối tượng là **cây hữu hạn**. Nếu đầu vào chứa chu trình hoặc dùng các nút chia sẻ theo ngữ nghĩa đồ thị, hàm có thể lặp vô hạn hoặc đếm lặp nút. Đặc tả và cấu trúc đầu vào quyết định việc chứng minh có áp dụng được không.

### 9.3. Tính đúng kết quả khác với tính dừng

Một chứng minh có thể chỉ cho thấy “**nếu chương trình kết thúc thì kết quả đúng**”. Để chứng minh chương trình **chắc chắn kết thúc**, cần thêm lập luận về **tiến triển**.

Ví dụ đệ quy xử lý danh sách còn \(n\) phần tử: mỗi lần gọi trên phần đuôi dài \(n-1\), nên độ đo \(n\) giảm nghiêm ngặt về 0. Với đệ quy cây, độ đo có thể là **số nút của cây con**, giảm khi đi sang cây con thật sự của cây hữu hạn. Với đồ thị có chu trình, “đi sang nút kề” không tự động là tiến triển.

Tổng hợp:

\[
\text{Tính đúng toàn phần}
=\text{Tính đúng một phần}+\text{Tính dừng}.
\]

Đây là cách diễn đạt hai nghĩa vụ chứng minh cần cùng được đáp ứng, không phải phép cộng số học.

### 9.4. Phân tích độ phức tạp bằng quy nạp

Nếu một hàm xử lý một phần tử rồi đệ quy trên phần còn lại, số bước có thể thỏa:

\[
T(n)=T(n-1)+c,\quad T(0)=d,
\]

với \(c,d\) là các hằng số không âm. Khai triển hoặc chứng minh bằng quy nạp cho thấy:

\[
T(n)=d+cn=\Theta(n)\quad\text{khi }c>0.
\]

Một thuật toán chia đôi và chỉ gọi trên **một nửa** có thể thỏa \(T(n)=T(\lfloor n/2\rfloor)+\Theta(1)\), dẫn đến \(O(\log n)\). Sắp xếp trộn thường có dạng \(T(n)=2T(n/2)+\Theta(n)\), cho \(\Theta(n\log n)\) trong mô hình tiêu chuẩn.

**Hệ thức truy hồi** mô tả chi phí; **quy nạp** có thể chứng minh một công thức hoặc chặn trên của chi phí là đúng. Không nên nhầm công thức đệ quy để **tính giá trị** với hệ thức để **tính số bước**.

## 10. Quy nạp theo kích thước và quy nạp cấu trúc khác nhau thế nào?

Hai phương pháp có mối liên hệ mật thiết nhưng không giống nhau hoàn toàn về cách trình bày.

| Khía cạnh | Quy nạp toán học thường | Quy nạp mạnh | Quy nạp theo cấu trúc |
| --- | --- | --- | --- |
| Đối tượng | Chỉ số \(n\ge n_0\) | Chỉ số \(n\ge n_0\) | Danh sách, cây, biểu thức, cấu trúc sinh đệ quy |
| Cơ sở | \(P(n_0)\) | Các giá trị khởi đầu cần thiết | Mỗi constructor không có cấu trúc con |
| Giả thiết | \(P(k)\) | \(P(m)\) với mọi \(m<k\) thuộc miền | \(P\) của từng cấu trúc con đệ quy |
| Bước chứng minh | \(P(k+1)\) | \(P(k)\) từ các trường hợp nhỏ | \(P\) của đối tượng ghép từ các phần con |
| Phù hợp với | Tổng theo \(n\), vòng lặp tuyến tính | Thuật toán dùng nhiều quy mô nhỏ | Cây, AST, danh sách, biểu thức lồng nhau |

Có thể chứng minh một tính chất của cây bằng **quy nạp mạnh theo số nút**, miễn là mỗi cây con có ít nút hơn cây cha. Ngược lại, quy nạp cấu trúc thường ngắn hơn vì bám trực tiếp vào các constructor `Leaf` và `Fork`, tránh phải xử lý riêng mọi cây có cùng số nút.

Không nên đồng nhất “độ sâu cây” và “số nút cây”. Có nhiều cây khác nhau cùng độ cao, và một lập luận chỉ dựa trên độ cao cần kiểm tra rằng các cây con có độ cao thực sự nhỏ hơn và giả thiết đủ mạnh cho bước ghép.

## 11. Quy nạp trên cấu trúc phụ thuộc và đồ thị

Đồ thị có hướng có thể dùng để mô tả **thứ tự môn tiên quyết**, **phụ thuộc gói phần mềm** hoặc **luồng xử lý công việc**. Tuy nhiên, đồ thị không tự động có cấu trúc cây.

Ví dụ:

~~~text
    A
   / \
  B   C
   \ /
    D
~~~

Nếu các cạnh là “phụ thuộc vào”, nút \(D\) có thể được dùng chung bởi \(B\) và \(C\). Một hàm đệ quy duyệt nhánh từ \(A\) có thể thăm \(D\) **hai lần**. Nếu thêm cạnh tạo chu trình, một hàm đệ quy không có trạng thái duyệt còn có thể không kết thúc.

Đối với **đồ thị có hướng không chu trình (DAG)**, ta có thể chứng minh tính chất theo **thứ tự tô-pô** hoặc theo một thước đo có thứ tự tốt, chẳng hạn số bước tối đa còn có thể đi đến nút đích. Với một nút, giả sử tính chất đúng tại các nút phụ thuộc đã được xử lý, rồi chứng minh cho nút hiện tại.

Đây là sự mở rộng tinh thần quy nạp: **một quan hệ phụ thuộc không có chu trình** cho phép tổ chức phép chứng minh theo những trường hợp đã được xác lập. Nhưng khác với cây, cần đặc biệt quan tâm đến **nút chia sẻ**, định nghĩa “đếm một lần hay đếm theo mỗi đường đi”, và cơ chế phát hiện chu trình.

### 11.1. Ví dụ: thứ tự học thỏa điều kiện tiên quyết

Nếu mọi cạnh \(u\to v\) nghĩa là “bài \(u\) phải học trước bài \(v\)”, một thứ tự tô-pô \(v_1,\ldots,v_n\) thỏa rằng mỗi cạnh đều có đỉnh nguồn trước đỉnh đích.

Có thể chứng minh bằng quy nạp theo số bài đã xếp:

- **Cơ sở:** chưa xếp bài nào; tính chất “mọi cạnh giữa các bài đã xếp đều đúng thứ tự” đúng.
- **Bước:** chọn một bài chưa xếp **không còn tiên quyết chưa xếp**, đặt nó ở vị trí tiếp theo. Mọi bài tiên quyết của nó đã xuất hiện trước, nên tính chất được duy trì.

Muốn chắc chắn chọn được bài như vậy trong mỗi bước khi còn đỉnh, phải dùng thêm tính chất rằng mọi DAG hữu hạn không rỗng có ít nhất một đỉnh bậc vào bằng 0 trong đồ thị con đang xét. Nếu tồn tại chu trình phụ thuộc, quy trình có thể không tìm được bài phù hợp.

Lưu ý cách định hướng cạnh trong đồ thị phải được thống nhất từ đầu; nếu dùng quy ước cạnh ngược lại, cách chọn đỉnh phải thay đổi tương ứng.

## 12. Những lỗi thường gặp khi chứng minh bằng quy nạp

| Lỗi | Biểu hiện | Vì sao sai? | Cách khắc phục |
| --- | --- | --- | --- |
| Thiếu cơ sở | Chỉ chứng minh \(P(k)\Rightarrow P(k+1)\). | Không có điểm bắt đầu để suy ra một trường hợp thực sự đúng. | Chứng minh \(P(n_0)\) và mọi cơ sở cần thiết. |
| Bước quy nạp không cho \(k\) tùy ý | Chỉ tính từ \(n=3\) đến \(n=4\). | Chưa chứng minh quy tắc cho mọi \(k\) thuộc miền. | Viết rõ “với \(k\ge n_0\) tùy ý”. |
| Dùng luôn kết luận cần chứng minh | Tự thay \(P(k+1)\) vào phép biến đổi. | Lập luận vòng tròn. | Chỉ dùng giả thiết quy nạp và kết quả đã có. |
| Cơ sở không khớp miền | Mệnh đề bắt đầu ở 0 nhưng chỉ xét \(n=1\). | Trường hợp \(n=0\) chưa được chứng minh. | Ghi rõ \(n_0\) trước khi bắt đầu. |
| Thiếu nhiều cơ sở | Truy hồi cần \(P(n-1),P(n-2)\) nhưng chỉ có một giá trị. | Bước chuyển đầu tiên có thể thiếu giả thiết. | Thêm đủ cơ sở hoặc dùng quy nạp mạnh. |
| Sai ở bước biến đổi | Nhân bất đẳng thức với số âm mà giữ nguyên chiều. | Phép toán không bảo toàn tính đúng như đã dùng. | Giải thích từng biến đổi và điều kiện dấu. |
| Bỏ qua constructor | Chỉ chứng minh tính chất cho lá mà bỏ qua nút có hai con. | Chưa bao phủ mọi cách tạo cấu trúc. | Liệt kê toàn bộ constructor của kiểu dữ liệu. |
| Thiếu giả thiết ở một nhánh | Với cây có hai con, chỉ dùng \(P(left)\). | Không có cơ sở suy ra kết quả trên nhánh phải. | Nêu giả thiết cho **mọi thành phần đệ quy**. |
| Dùng sai miền cấu trúc | Chứng minh cho cây đầy đủ rồi áp dụng cho cây có nút một con. | Đã thay đổi định nghĩa đối tượng giữa chừng. | Giữ nhất quán định nghĩa hoặc chứng minh mệnh đề mới. |
| Nhầm cây với đồ thị | Gặp lại cùng nút hoặc chu trình khi duyệt. | Quan hệ “con” có thể không tạo cấu trúc nhỏ hơn. | Xử lý nút chia sẻ, chu trình, chọn độ đo tiến triển phù hợp. |
| Nhầm kiểm thử với chứng minh | Kiểm tra 1.000 ví dụ rồi kết luận “mọi trường hợp”. | Ví dụ hữu hạn không bao trùm miền vô hạn. | Dùng chứng minh; kiểm thử để bổ sung bằng chứng triển khai. |

### 12.1. Một “chứng minh” sai nổi tiếng: mọi con ngựa cùng màu

Giả sử ta muốn chứng minh “trong mọi nhóm \(n\ge1\) con ngựa, tất cả đều cùng màu”.

- Với \(n=1\), khẳng định đúng.
- Giả sử trong mọi nhóm \(n\) con ngựa đều cùng màu.
- Với nhóm \(n+1\) con ngựa, xét \(n\) con đầu và \(n\) con cuối. Cả hai nhóm đều cùng màu theo giả thiết. Người chứng minh **sai** lập luận rằng hai nhóm có chung ít nhất một con, nên màu của hai nhóm là như nhau.

Khi chuyển từ \(n=1\) sang \(n=2\), “nhóm 1 con đầu” và “nhóm 1 con cuối” **không có con nào chung**. Vì vậy, bước suy luận dựa vào phần giao **không đúng cho mọi \(n\ge1\)**. Bước quy nạp thất bại chính tại điểm nối từ cơ sở.

Bài học: một bước quy nạp phải đúng ở **mọi trường hợp thuộc miền**, đặc biệt ở ranh giới sát cơ sở. Hình thức có “cơ sở + giả thiết + bước chuyển” chưa đủ nếu một giả định ẩn trong bước chuyển là sai.

### 12.2. Khi phải tăng cường mệnh đề quy nạp

Đôi khi phát biểu gốc quá yếu để giả thiết quy nạp hỗ trợ bước ghép. Ví dụ, muốn chứng minh phép `reverse` đảo thứ tự danh sách và hai lần đảo trả lại danh sách ban đầu, ta thường cần bổ đề:

\[
\operatorname{reverse}(\operatorname{append}(xs,ys))
=\operatorname{append}(\operatorname{reverse}(ys),
\operatorname{reverse}(xs)).
\]

Bổ đề này nói về **hai danh sách**, mạnh và hữu ích hơn việc chỉ giả sử `reverse(reverse(xs)) = xs` cho một danh sách. Khi chứng minh đệ quy bị kẹt, hãy xem có thể **phát biểu bổ đề tổng quát hơn hoặc tăng cường bất biến** hay không, thay vì gán kết quả chưa chứng minh vào giữa phép biến đổi.

## 13. Bài tập tự luyện có hướng dẫn giải

### Bài 1 — Công thức tổng số tự nhiên

**Đề:** Chứng minh bằng quy nạp:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}\quad(n\ge1).
\]

**Gợi ý giải:** cơ sở \(n=1\) có hai vế bằng 1. Giả sử tổng đến \(k\) là \(k(k+1)/2\). Khi đó:

\[
\begin{aligned}
\sum_{i=1}^{k+1}i
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

Đây là phát biểu tại \(k+1\).

### Bài 2 — Số chuỗi bit dài \(n\)

**Đề:** Chứng minh tập các chuỗi bit độ dài \(n\) có \(2^n\) phần tử, với \(n\ge0\).

**Gợi ý giải:** với \(n=0\), có đúng một chuỗi rỗng, bằng \(2^0\). Giả sử có \(2^k\) chuỗi dài \(k\). Mỗi chuỗi dài \(k+1\) được tạo duy nhất bằng cách thêm bit cuối là 0 hoặc 1 vào một chuỗi dài \(k\). Có \(2\cdot2^k=2^{k+1}\) chuỗi. Đây cũng là một ví dụ cho liên hệ giữa quy nạp và **biểu diễn thông tin bằng bit**.

### Bài 3 — Quy nạp mạnh: đổi tiền bằng đồng 3 và 5

**Đề:** Chứng minh mọi số nguyên \(n\ge8\) đều viết được thành \(3a+5b\) với \(a,b\) nguyên không âm.

**Gợi ý giải:** cần nhiều cơ sở: \(8=3+5\), \(9=3+3+3\), \(10=5+5\). Với \(n\ge11\), số \(n-3\ge8\) nhỏ hơn \(n\); theo giả thiết quy nạp mạnh, \(n-3=3a+5b\). Khi đó \(n=3(a+1)+5b\). Ba cơ sở liên tiếp là cần thiết để bước cộng 3 bao phủ mọi số từ 8 trở đi.

### Bài 4 — Quy nạp cấu trúc trên danh sách

**Đề:** Với thao tác `map(f,xs)` áp dụng hàm `f` lên từng phần tử của danh sách hữu hạn \(xs\), chứng minh:

\[
\operatorname{len}(\operatorname{map}(f,xs))
=\operatorname{len}(xs).
\]

**Gợi ý giải:** với danh sách rỗng, hai độ dài đều 0. Với `Cons(x,xs)`, phép `map` tạo `Cons(f(x),map(f,xs))`; lấy độ dài được \(1+\operatorname{len}(\operatorname{map}(f,xs))\), bằng \(1+\operatorname{len}(xs)\) theo giả thiết quy nạp. Giả sử `f` xác định trên mọi phần tử thuộc miền và không làm thay đổi cấu trúc danh sách.

### Bài 5 — Quy nạp cấu trúc trên cây

**Đề:** Với cây `Leaf(v) | Fork(left,right)` như phần 7, chứng minh tổng số nút \(N(T)\) luôn là số lẻ.

**Gợi ý giải:** cơ sở `Leaf` có một nút, là số lẻ. Với `Fork(A,B)`, hai cây con có số nút lẻ theo giả thiết quy nạp; tổng số nút là \(1+N(A)+N(B)\). Vì tổng hai số lẻ là số chẵn, cộng 1 được số lẻ. Điều này cũng suy ra từ \(N=I+L=2I+1\) khi \(L=I+1\).

### Bài 6 — Tìm lỗi trong một chứng minh

**Đề:** Một người viết: “\(P(1)\) đúng; giả sử \(P(k)\) đúng; vì \(k+1>k\) nên \(P(k+1)\) cũng đúng. Vậy \(P(n)\) đúng với mọi \(n\).” Có hợp lệ không?

**Gợi ý giải:** không. Chỉ từ \(k+1>k\) **không thể suy ra** tính chất \(P\) được bảo toàn. Cần chứng minh một quan hệ cụ thể \(P(k)\Rightarrow P(k+1)\) dựa trên định nghĩa của \(P\).

### Bài 7 — Tính đúng và tính dừng

**Đề:** Hàm đệ quy trả \(0\) khi \(n=0\), còn lại trả \(n+f(n+1)\). Có thể dùng quy nạp để khẳng định hàm tính tổng từ 1 đến \(n\) không?

**Gợi ý giải:** với \(n>0\), bài toán con \(n+1\) **lớn hơn**, không tiến về cơ sở \(0\). Hàm không dừng trên các đầu vào dương trong mô hình số nguyên không giới hạn. Công thức đúng phải gọi trên \(n-1\), với miền \(n\ge0\): \(f(0)=0,\ f(n)=n+f(n-1)\).

### Bài 8 — Chứng minh giới hạn của một phép tối ưu

**Đề:** Vì sao chứng minh `eval(simplify(e))=eval(e)` ở phần 8 **chưa tự động** áp dụng cho ngôn ngữ có phép in ra màn hình?

**Gợi ý giải:** định nghĩa `eval` chỉ trả một số nguyên, không mô hình hóa dấu vết tác dụng phụ. Nếu một biểu thức con có thao tác in và bộ tối ưu xóa nó, giá trị cuối có thể giống nhau nhưng **hành vi quan sát được** khác. Muốn chứng minh bảo toàn ngữ nghĩa với ngôn ngữ mới, phải mở rộng đặc tả và chứng minh cả tác dụng phụ.

## 14. Quy trình chọn phương pháp quy nạp

Khi bắt đầu một chứng minh, có thể tự hỏi:

~~~text
1. Tôi đang chứng minh P cho những đối tượng nào?
   - Số nguyên n?        -> Quy nạp toán học.
   - Mọi kích thước < n? -> Có thể dùng quy nạp mạnh.
   - Cấu trúc sinh đệ quy? -> Quy nạp theo cấu trúc.

2. Miền hợp lệ và các trường hợp nhỏ nhất là gì?
   - n0, n0+1, ...?
   - Nil, Leaf, Num, ...?

3. Bước chuyển cần những giả thiết nào?
   - P(k)?
   - Mọi P(m) với m < k?
   - P cho tất cả cây/danh sách/biểu thức con?

4. Bước ghép sử dụng giả thiết ở dòng nào?
   - Có chứng minh tính chất cho MỌI constructor/nhánh không?

5. Kết luận đã bao phủ toàn miền chưa?
   - Có trường hợp rỗng, một phần tử, nhiều nhánh, trùng lặp?

6. Nếu đây là một thuật toán:
   - Kết quả đúng khi kết thúc?
   - Chắc chắn dừng?
   - Có giới hạn số học, stack, bộ nhớ, đồng thời hay I/O?
~~~

Quy nạp toán học cho phép đi từ một giá trị khởi đầu tới vô hạn chỉ số; quy nạp mạnh cho phép dùng toàn bộ các trường hợp nhỏ hơn; quy nạp theo cấu trúc cho phép đi từ các **constructor cơ bản** tới mọi dữ liệu lồng nhau hữu hạn. Cả ba đều là công cụ để **biến một lập luận cục bộ thành bảo đảm tổng quát**, với điều kiện các giả thiết, trường hợp cơ sở và bước chuyển được phát biểu chính xác.

Trong thực hành khoa học máy tính, chúng tạo cầu nối giữa **logic và toán học**, **đệ quy và cấu trúc dữ liệu**, **chứng minh tính đúng và phân tích độ phức tạp**, và cuối cùng là **giới hạn của hệ thống thực thi**. Ta không chỉ muốn chương trình từng trả kết quả đúng; ta muốn biết **vì sao** nó đúng với toàn bộ đầu vào được phép, và những điều kiện nào cần được duy trì khi đưa thuật toán vào môi trường thật.
