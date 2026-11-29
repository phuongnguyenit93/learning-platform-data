# Quy nạp theo độ dài chuỗi và kích thước cây

Một chuỗi có thể được xử lý bằng cách tách một ký tự khỏi phần còn lại. Một cây có thể được xử lý bằng cách giải quyết các cây con rồi kết hợp kết quả. Khi chứng minh tính chất của những cấu trúc này, ta cần một đại lượng giảm sau mỗi lần phân rã: độ dài của chuỗi hoặc số nút của cây.

Bài học thuộc chương **Quy nạp và bất biến**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là phát biểu đúng mệnh đề quy nạp trên một họ cấu trúc, kiểm tra trường hợp cơ sở và dùng kết quả trên các phần nhỏ hơn để chứng minh tính chất của toàn bộ cấu trúc. Những kỹ năng này là cơ sở để lập luận về xử lý văn bản, duyệt cây và thuật toán đệ quy.

## 1. Từ quy nạp trên số đến quy nạp trên cấu trúc

Quy nạp toán học áp dụng trên số tự nhiên. Để dùng nó cho chuỗi hoặc cây, ta gắn mỗi đối tượng \(x\) với một kích thước nguyên không âm:

\[
\mu(x)\in\mathbb N,
\qquad \mathbb N=\{0,1,2,\ldots\}.
\]

Mệnh đề theo kích thước thường có dạng:

\[
P(n):\quad
\text{mọi đối tượng }x\text{ với }\mu(x)=n\text{ đều có tính chất cần chứng minh}.
\]

Từ “mọi” rất quan trọng. Có nhiều chuỗi cùng độ dài và nhiều cây cùng số nút. Chứng minh cho một đại diện ở mỗi kích thước chưa đủ để suy ra tính chất cho tất cả.

| Cấu trúc | Thước đo thường dùng | Phần nhỏ hơn |
|---|---|---|
| Chuỗi hữu hạn | Số ký tự | Chuỗi sau khi bỏ một ký tự |
| Cây hữu hạn | Số nút | Các cây con |
| Cây có gốc | Chiều cao | Các cây con có chiều cao nhỏ hơn |

Bài học chủ yếu dùng độ dài chuỗi và số nút cây. Mỗi lần áp dụng giả thiết quy nạp, phải xác nhận cấu trúc con vẫn thuộc đúng loại và có kích thước nhỏ hơn.

## 2. Chuỗi: định nghĩa và cách phân rã

Cho \(\Sigma\) là một bảng chữ cái. Một chuỗi hữu hạn trên \(\Sigma\) là một dãy hữu hạn các ký tự thuộc \(\Sigma\).

Ký hiệu:

- \(\varepsilon\): chuỗi rỗng.
- \(\Sigma^*\): tập mọi chuỗi hữu hạn trên \(\Sigma\).
- \(|w|\): độ dài chuỗi \(w\).
- \(uv\): phép nối chuỗi \(u\) với chuỗi \(v\).
- \(aw\): chuỗi gồm ký tự \(a\in\Sigma\) đứng trước chuỗi \(w\).

Ta có:

\[
|\varepsilon|=0,
\qquad
|aw|=1+|w|.
\]

Mọi chuỗi không rỗng \(s\) đều viết được dưới dạng:

\[
s=aw,
\]

với \(a\) là ký tự đầu và \(w\) là phần còn lại. Khi đó:

\[
|w|=|s|-1<|s|.
\]

Đây là bước giảm kích thước cần cho quy nạp.

### 2.1. Khung quy nạp theo độ dài chuỗi

Muốn chứng minh mọi chuỗi hữu hạn có tính chất \(R\):

1. Chứng minh \(R(\varepsilon)\).
2. Xét \(a\in\Sigma\) và chuỗi \(w\) tùy ý.
3. Giả sử \(R(w)\) đúng, rồi chứng minh \(R(aw)\).

Nếu tính chất có thêm tham số, phải lượng hóa chúng đủ rộng trong giả thiết quy nạp. Ví dụ, một tính chất về nối chuỗi thường cần đúng với mọi chuỗi thứ hai, không chỉ một chuỗi cố định được chọn trước.

## 3. Ví dụ 1: độ dài của phép nối chuỗi

**Mệnh đề.** Với mọi \(u,v\in\Sigma^*\):

\[
|uv|=|u|+|v|.
\]

Ta dùng các quy tắc định nghĩa phép nối:

\[
\varepsilon v=v,
\qquad
(aw)v=a(wv).
\]

### 3.1. Chọn mệnh đề quy nạp

Quy nạp theo \(|u|\). Đặt:

\[
P(n):\quad
\forall u\in\Sigma^*,\ |u|=n\to
\bigl(\forall v\in\Sigma^*,\ |uv|=|u|+|v|\bigr).
\]

Giả thiết cho chuỗi ngắn hơn sẽ dùng được với bất kỳ \(v\) nào.

### 3.2. Cơ sở

Nếu \(|u|=0\), thì \(u=\varepsilon\). Với mọi \(v\):

\[
|\varepsilon v|=|v|=0+|v|=|\varepsilon|+|v|.
\]

Vậy \(P(0)\) đúng.

### 3.3. Bước quy nạp

Giả sử \(P(k)\) đúng. Lấy một chuỗi \(u\) độ dài \(k+1\) và một chuỗi \(v\) tùy ý. Vì \(u\) không rỗng, viết:

\[
u=aw,
\qquad |w|=k.
\]

Áp dụng giả thiết quy nạp cho \(w\) và \(v\):

\[
|wv|=|w|+|v|.
\]

Do đó:

\[
\begin{aligned}
|uv|
&=|(aw)v|\\
&=|a(wv)|\\
&=1+|wv|\\
&=1+|w|+|v|\\
&=|u|+|v|.
\end{aligned}
\]

Vậy \(P(k+1)\) đúng. Theo quy nạp, đẳng thức đúng với mọi \(u,v\). \(\square\)

### 3.4. Vai trò của việc chọn đối tượng tùy ý

Trong bước quy nạp, ta không chỉ xét một chuỗi như `aaa...a`. Ký tự \(a\) và phần đuôi \(w\) là bất kỳ, nên cách phân rã bao phủ mọi chuỗi độ dài \(k+1\).

## 4. Ví dụ 2: đảo chuỗi bảo toàn độ dài

Định nghĩa đệ quy phép đảo chuỗi \(rev\):

\[
rev(\varepsilon)=\varepsilon,
\]

\[
rev(aw)=rev(w)a.
\]

Ở vế phải, \(a\) được xem là chuỗi có một ký tự.

**Mệnh đề.** Với mọi \(w\in\Sigma^*\):

\[
|rev(w)|=|w|.
\]

**Cơ sở:**

\[
|rev(\varepsilon)|=|\varepsilon|=0.
\]

**Bước quy nạp:** giả sử \(|rev(w)|=|w|\). Với \(a\in\Sigma\), dùng định nghĩa đảo và kết quả về độ dài phép nối:

\[
\begin{aligned}
|rev(aw)|
&=|rev(w)a|\\
&=|rev(w)|+|a|\\
&=|w|+1\\
&=|aw|.
\end{aligned}
\]

Theo quy nạp, phép đảo bảo toàn độ dài. \(\square\)

Chứng minh bám sát định nghĩa đệ quy: mỗi lời gọi `rev(w)` làm việc trên chuỗi ngắn hơn một ký tự. Tuy nhiên, tính chất bảo toàn độ dài chỉ nói về kết quả, chưa tự chứng minh một chặn thời gian chạy. Chi phí nối chuỗi cần được phân tích riêng theo mô hình biểu diễn đang dùng.

## 5. Cây: phải thống nhất mô hình trước khi đếm

Trong phần tiếp theo, **cây nhị phân hữu hạn có nhãn** được định nghĩa bằng hai dạng:

\[
T=Empty
\]

hoặc:

\[
T=Node(a,L,R),
\]

trong đó \(a\) là nhãn ở gốc, \(L\) là cây con trái và \(R\) là cây con phải. Một hoặc cả hai cây con có thể là `Empty`.

Kích thước là số nút có nhãn:

\[
size(Empty)=0,
\]

\[
size(Node(a,L,R))=1+size(L)+size(R).
\]

`Empty` không được tính là một nút. Một cây chỉ có gốc là:

\[
Node(a,Empty,Empty),
\]

và có kích thước \(1\).

| Cây | Kích thước |
|---|---|
| `Empty` | \(0\) |
| `Node(a, Empty, Empty)` | \(1\) |
| Gốc có một cây con một nút | \(2\) |
| Gốc có hai cây con, mỗi cây một nút | \(3\) |

Cần nêu rõ quy ước này vì một số cách biểu diễn khác coi lá là một dạng cấu trúc riêng hoặc không cho phép cây rỗng. Đổi mô hình có thể đổi trường hợp cơ sở và công thức đếm.

## 6. Vì sao quy nạp mạnh theo số nút phù hợp với cây?

Nếu:

\[
T=Node(a,L,R),
\qquad size(T)=n>0,
\]

thì:

\[
size(L)<n,
\qquad
size(R)<n.
\]

Nhưng hai kích thước này không nhất thiết bằng \(n-1\), cũng không nhất thiết bằng nhau.

Ví dụ, một cây \(10\) nút có thể có hai cây con kích thước \(3\) và \(6\). Giả thiết chỉ nói về cây \(9\) nút không trực tiếp cho kết quả trên hai cây con đó.

Vì vậy, thường đặt:

\[
P(n):\quad
\text{mọi cây }T\text{ với }size(T)=n\text{ đều thỏa }R(T),
\]

rồi dùng quy nạp mạnh:

- Cơ sở \(n=0\): xét `Empty`.
- Bước: giả sử tính chất đúng cho mọi cây có ít hơn \(n\) nút.
- Với cây \(n\) nút không rỗng, phân rã thành gốc và hai cây con.
- Áp dụng giả thiết cho cả \(L\) và \(R\), rồi kết hợp.

Cách viết theo cấu trúc tương ứng là: chứng minh tính chất cho `Empty`, và từ tính chất của \(L,R\) suy ra tính chất của `Node(a,L,R)`.

## 7. Ví dụ 3: phản chiếu cây bảo toàn số nút

Định nghĩa phép phản chiếu \(mirror\):

\[
mirror(Empty)=Empty,
\]

\[
mirror(Node(a,L,R))
=Node(a,mirror(R),mirror(L)).
\]

Phép này đổi vai trò trái–phải tại mọi nút.

**Mệnh đề.** Với mọi cây hữu hạn \(T\):

\[
size(mirror(T))=size(T).
\]

**Cơ sở:** với \(T=Empty\), hai vế đều bằng \(0\).

**Bước quy nạp mạnh:** xét cây \(T\) có \(n>0\) nút và giả sử mệnh đề đúng với mọi cây có ít hơn \(n\) nút. Viết \(T=Node(a,L,R)\). Vì cả hai cây con nhỏ hơn \(T\):

\[
size(mirror(L))=size(L),
\]

\[
size(mirror(R))=size(R).
\]

Khi đó:

\[
\begin{aligned}
size(mirror(T))
&=size(Node(a,mirror(R),mirror(L)))\\
&=1+size(mirror(R))+size(mirror(L))\\
&=1+size(R)+size(L)\\
&=size(T).
\end{aligned}
\]

Theo quy nạp mạnh, mệnh đề đúng với mọi cây hữu hạn. \(\square\)

Cả hai giả thiết về cây con đều có vai trò. Chỉ có kết quả cho cây con trái chưa đủ thay thế hai số hạng trong công thức kích thước.

## 8. Ví dụ 4: số nhãn khi duyệt trung thứ tự bằng số nút

Giả sử mỗi nhãn nút là một ký tự của \(\Sigma\). Định nghĩa chuỗi duyệt trung thứ tự \(inorder\):

\[
inorder(Empty)=\varepsilon,
\]

\[
inorder(Node(a,L,R))=inorder(L)\,a\,inorder(R).
\]

**Mệnh đề.** Với mọi cây \(T\):

\[
|inorder(T)|=size(T).
\]

**Cơ sở:** với cây rỗng:

\[
|inorder(Empty)|=|\varepsilon|=0=size(Empty).
\]

**Bước quy nạp:** xét \(T=Node(a,L,R)\). Theo giả thiết trên các cây con:

\[
|inorder(L)|=size(L),
\qquad
|inorder(R)|=size(R).
\]

Áp dụng tính cộng độ dài phép nối chuỗi và \(|a|=1\):

\[
\begin{aligned}
|inorder(T)|
&=|inorder(L)\,a\,inorder(R)|\\
&=|inorder(L)|+1+|inorder(R)|\\
&=size(L)+1+size(R)\\
&=size(T).
\end{aligned}
\]

Vậy mệnh đề đúng. \(\square\)

Chứng minh này liên kết hai loại quy nạp: bổ đề về chuỗi được chứng minh theo độ dài, rồi dùng trong chứng minh về cây theo số nút.

Nếu nhãn là một chuỗi có độ dài tùy ý, đẳng thức với số nút không còn đúng theo nguyên dạng. Khi ấy, độ dài đầu ra bằng tổng độ dài các nhãn. Điều kiện “mỗi nhãn là một ký tự” là một phần của phát biểu đang được chứng minh.

## 9. Ví dụ 5: chiều cao không vượt quá số nút

Quy ước chiều cao đếm số nút trên một đường đi dài nhất từ gốc xuống lá:

\[
h(Empty)=0,
\]

\[
h(Node(a,L,R))=1+\max(h(L),h(R)).
\]

Vì vậy, cây một nút có chiều cao \(1\).

**Mệnh đề.** Với mọi cây nhị phân hữu hạn \(T\):

\[
h(T)\le size(T).
\]

**Cơ sở:** với `Empty`, \(0\le0\).

**Bước quy nạp mạnh:** xét \(T=Node(a,L,R)\). Giả thiết cho các cây con cho:

\[
h(L)\le size(L),
\qquad
h(R)\le size(R).
\]

Do đó:

\[
\begin{aligned}
h(T)
&=1+\max(h(L),h(R))\\
&\le1+\max(size(L),size(R))\\
&\le1+size(L)+size(R)\\
&=size(T).
\end{aligned}
\]

Bất đẳng thức thứ hai dùng việc hai kích thước đều không âm. Theo quy nạp mạnh, kết luận đúng với mọi cây. \(\square\)

Ở cây chỉ có một nhánh kéo dài, chiều cao có thể bằng số nút. Vì vậy, không được tự giả sử mọi cây có chiều cao nhỏ hơn nhiều so với kích thước; các kết luận mạnh hơn cần điều kiện về hình dạng hoặc sự cân bằng.

## 10. Một tính chất cần giới hạn đúng loại cây

Xét **cây nhị phân đầy đủ không rỗng**: mỗi nút hoặc không có cây con không rỗng, hoặc có đúng hai cây con không rỗng. Nút không có con là lá; nút có hai con là nút trong.

Đặt:

- \(L(T)\): số lá.
- \(I(T)\): số nút trong.

**Mệnh đề.** Với mọi cây thuộc loại trên:

\[
L(T)=I(T)+1.
\]

### 10.1. Cơ sở

Nếu cây chỉ có một nút, đó là một lá:

\[
L(T)=1,
\qquad I(T)=0.
\]

Đẳng thức đúng.

### 10.2. Bước quy nạp theo kích thước

Nếu cây có nhiều hơn một nút, gốc có đúng hai cây con \(A,B\), đều không rỗng và đầy đủ. Hai cây con có ít nút hơn, nên theo giả thiết quy nạp:

\[
L(A)=I(A)+1,
\qquad
L(B)=I(B)+1.
\]

Lá của cây nằm trong hai cây con, còn gốc là một nút trong:

\[
L(T)=L(A)+L(B),
\]

\[
I(T)=1+I(A)+I(B).
\]

Vì thế:

\[
\begin{aligned}
L(T)
&=I(A)+1+I(B)+1\\
&=I(T)+1.
\end{aligned}
\]

Kết luận theo quy nạp mạnh. \(\square\)

### 10.3. Vì sao không áp dụng cho mọi cây nhị phân?

Nếu cây gồm một gốc có đúng một con là lá, ta có \(L(T)=1\) và \(I(T)=1\), nên \(L(T)\ne I(T)+1\). Điều kiện đầy đủ đã bị vi phạm.

Cây rỗng cũng bị loại khỏi miền của định lý: nó có \(L=0,I=0\), không thỏa \(L=I+1\). Đây là ví dụ cho thấy trường hợp cơ sở và phạm vi cấu trúc phải thống nhất với phát biểu.

## 11. Tính giảm kích thước và kết thúc của đệ quy

Những định nghĩa như:

```text
reverse(a + w) = reverse(w) + a
```

và:

```text
mirror(Node(a, L, R)) = Node(a, mirror(R), mirror(L))
```

gọi lại hàm trên cấu trúc nhỏ hơn:

- Với chuỗi, độ dài giảm một đơn vị.
- Với cây, mỗi cây con có ít nút hơn cây cha.

Vì kích thước là số nguyên không âm và không thể giảm nghiêm ngặt vô hạn, chuỗi lời gọi theo mỗi nhánh sẽ đến trường hợp cơ sở. Với cấu trúc hữu hạn và số lời gọi con hữu hạn tại mỗi bước, đây là cơ sở để lập luận thuật toán kết thúc, khi các thao tác kết hợp cũng kết thúc.

Một chứng minh tính đúng đắn thường gồm:

1. Hàm có kết quả đúng ở cấu trúc cơ sở.
2. Giả sử các lời gọi trên cấu trúc nhỏ hơn cho kết quả đúng.
3. Chứng minh thao tác kết hợp tạo kết quả đúng cho cấu trúc hiện tại.
4. Xác nhận việc giảm kích thước và tính kết thúc của các thao tác.

Nếu dữ liệu thực tế có liên kết vòng, nó không còn là cây hữu hạn theo định nghĩa ở đây. Không được dùng chứng minh trên cây để kết luận ngay cho một đồ thị có chu trình.

## 12. Những lỗi thường gặp

### 12.1. Chỉ xét một chuỗi hoặc một hình cây cho mỗi kích thước

Một cây cân bằng ba nút không đại diện cho mọi cây ba nút. Mệnh đề quy nạp phải lượng hóa mọi cấu trúc có kích thước đang xét.

### 12.2. Chỉ khai báo giả thiết ở kích thước n - 1 rồi dùng cho cây con bất kỳ

Một cây con có thể nhỏ hơn nhiều so với \(n-1\). Hãy dùng quy nạp mạnh hoặc phát biểu đúng nguyên lý quy nạp cấu trúc.

### 12.3. Quên cấu trúc rỗng

Nếu loại dữ liệu cho phép chuỗi rỗng hoặc cây rỗng, trường hợp kích thước \(0\) phải được xử lý. Nếu định lý chỉ xét cây không rỗng, cơ sở có thể bắt đầu ở một nút nhưng phải giữ giới hạn ấy trong cả phát biểu.

### 12.4. Nhầm số nút với chiều cao

Hai cây có cùng số nút có thể có chiều cao khác nhau. Thước đo dùng trong quy nạp phải được định nghĩa rõ và thực sự giảm ở các cấu trúc con cần dùng.

### 12.5. Chứng minh cho một loại cây rồi kết luận cho loại rộng hơn

Một bước luôn tạo nút có hai con không rỗng chỉ xây dựng các cây đầy đủ. Nó không bao phủ những cây có nút một con nếu loại cây ban đầu cho phép chúng.

### 12.6. Đổi ý nghĩa của lá giữa chừng

Trong mô hình đã chọn, lá là nút có hai cây con rỗng; `Empty` không phải lá và không phải nút có nhãn. Phải giữ cùng quy ước trong cơ sở và bước quy nạp.

## 13. Bài tập có lời giải

### Bài 1: Chọn mệnh đề quy nạp

Muốn chứng minh mọi chuỗi \(w\) có tính chất \(R(w)\) bằng độ dài. Hãy viết \(P(n)\).

**Lời giải:**

\[
P(n):\quad
\forall w\in\Sigma^*,\quad |w|=n\to R(w).
\]

Không dùng “tồn tại chuỗi độ dài \(n\) thỏa \(R\)” vì đó là phát biểu yếu hơn mục tiêu.

### Bài 2: Kiểm tra sự giảm

Nếu \(T=Node(a,L,R)\) và \(size(T)=8\), có cần \(size(L)=size(R)\) để áp dụng quy nạp mạnh không?

**Lời giải:** không. Chỉ cần hai cây con thuộc đúng loại và có kích thước nhỏ hơn \(8\). Chẳng hạn, kích thước \(2\) và \(5\) vẫn hợp lệ vì \(1+2+5=8\).

### Bài 3: Đếm ký tự cố định

Với một ký tự \(c\), đặt \(count_c(w)\) là số lần \(c\) xuất hiện trong \(w\). Chứng minh \(count_c(w)\le|w|\).

**Lời giải:** cơ sở chuỗi rỗng có hai vế bằng \(0\). Nếu \(w=av\), thì \(count_c(w)=count_c(v)+\delta\), trong đó \(\delta=1\) khi \(a=c\), và \(\delta=0\) khi \(a\ne c\). Theo giả thiết, \(count_c(v)\le|v|\), nên \(count_c(w)\le|v|+1=|w|\).

### Bài 4: Cây một nút

Theo các quy ước trong bài, tính kích thước, chiều cao và độ dài chuỗi duyệt trung thứ tự của \(Node(a,Empty,Empty)\).

**Lời giải:** kích thước bằng \(1\), chiều cao bằng \(1\), chuỗi duyệt là `a` và có độ dài \(1\).

### Bài 5: Tìm giả thiết thiếu

Một phát biểu nói “mọi cây nhị phân có số lá bằng số nút trong cộng một”. Tìm phản ví dụ và sửa phạm vi.

**Lời giải:** cây một gốc có đúng một con là lá có một lá và một nút trong, nên không thỏa công thức. Phạm vi phù hợp là cây nhị phân đầy đủ không rỗng, trong đó mỗi nút trong có đúng hai con không rỗng.

### Bài 6: Nhãn dài hơn một ký tự

Nếu một nút duy nhất có nhãn là chuỗi `Java`, công thức \(|inorder(T)|=size(T)\) còn đúng không khi phép duyệt nối toàn bộ nội dung nhãn?

**Lời giải:** không. Độ dài đầu ra bằng \(4\), trong khi số nút bằng \(1\). Công thức tổng quát cần dùng tổng độ dài các nhãn; phiên bản bằng số nút đòi mỗi nhãn có đúng một ký tự.

### Bài 7: Phân biệt đúng kết quả và kết thúc

Một hàm trên cây gọi lại chính nó với nguyên cây đầu vào rồi mới thực hiện kết hợp. Có thể dùng ngay giả thiết quy nạp theo số nút không?

**Lời giải:** không. Lời gọi giữ nguyên kích thước, nên nằm ngoài phạm vi “cây có ít nút hơn”. Cần sửa cách phân rã hoặc xác định một đại lượng khác giảm hợp lệ; đồng thời phải chứng minh hàm thực sự kết thúc.

## 14. Điều cần giữ khi thực hành

Quy nạp theo độ dài hoặc kích thước bắt đầu bằng một định nghĩa cấu trúc rõ ràng và một mệnh đề nói về mọi đối tượng ở kích thước đó. Chuỗi thường giảm một ký tự; cây thường phân thành nhiều cây con có kích thước khác nhau, nên quy nạp mạnh là cách trình bày thuận tiện.

Hãy kiểm tra cấu trúc cơ sở, phạm vi của giả thiết và điều kiện giảm trước khi dùng kết quả cho phần nhỏ hơn. Khi các thành phần này thống nhất, chứng minh sẽ bám sát thuật toán đệ quy và giải thích rõ vì sao thao tác kết hợp đúng cho toàn bộ dữ liệu.