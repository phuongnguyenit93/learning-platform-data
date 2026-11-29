# Chứng minh bằng phản đảo

Có những mệnh đề dạng “nếu $P$ thì $Q$” mà việc đi thẳng từ $P$ đến $Q$ không thuận tiện. Khi đó, ta có thể bắt đầu từ việc $Q$ không xảy ra và chứng minh rằng $P$ cũng không thể xảy ra.

Ví dụ, muốn chứng minh “nếu bình phương một số nguyên là số chẵn thì số đó chẵn”, ta có thể chứng minh “nếu số đó lẻ thì bình phương của nó lẻ”. Hai phát biểu tương đương về mặt logic. Cách đi qua phát biểu thứ hai được gọi là **chứng minh bằng phản đảo**.

Phương pháp này hữu ích khi phủ định của kết luận cho ta một cấu trúc dễ sử dụng: số lẻ có dạng $2k+1$, một hàm không đơn ánh có hai đầu vào cụ thể trùng đầu ra, hoặc một chỉ số không nằm bên phải thì nằm ở bên trái hay đúng tại mốc đang xét.

## 1. Mệnh đề phản đảo là gì?

Với mệnh đề:

$$
P\rightarrow Q,
$$

mệnh đề phản đảo là:

$$
\neg Q\rightarrow\neg P.
$$

Nó được tạo bằng hai thao tác cùng lúc:

1. Đổi vị trí tiền đề và kết luận.
2. Phủ định cả hai.

Ví dụ:

| Mệnh đề ban đầu | Mệnh đề phản đảo |
|---|---|
| Nếu $n^2$ chẵn thì $n$ chẵn | Nếu $n$ không chẵn thì $n^2$ không chẵn |
| Nếu tổng hai số ít nhất là 10 thì có một số ít nhất là 5 | Nếu cả hai số đều nhỏ hơn 5 thì tổng nhỏ hơn 10 |
| Nếu một phép ghép hàm đơn ánh thì hàm đầu tiên đơn ánh | Nếu hàm đầu tiên không đơn ánh thì phép ghép không đơn ánh |

Trong ví dụ số nguyên, “không chẵn” có thể viết thành “lẻ”. Việc thay bằng một khái niệm cụ thể phải dựa vào miền đang xét, không chỉ dựa vào cách dùng từ.

## 2. Vì sao phép phản đảo bảo toàn ý nghĩa?

Trong logic cổ điển:

$$
P\rightarrow Q
\equiv
\neg P\lor Q.
$$

Mặt khác:

$$
\neg Q\rightarrow\neg P
\equiv
\neg(\neg Q)\lor\neg P
\equiv
Q\lor\neg P.
$$

Hai phép tuyển cuối giống nhau theo tính giao hoán. Do đó:

$$
(P\rightarrow Q)
\equiv
(\neg Q\rightarrow\neg P).
$$

Có thể kiểm tra bằng bảng chân lý:

| $P$ | $Q$ | $P\rightarrow Q$ | $\neg Q\rightarrow\neg P$ |
|:---:|:---:|:---:|:---:|
| Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Sai |
| Sai | Đúng | Đúng | Đúng |
| Sai | Sai | Đúng | Đúng |

Cả hai chỉ sai khi $P$ đúng nhưng $Q$ sai. Phản đảo không thay đổi những trường hợp vi phạm; nó chỉ đổi hướng trình bày lập luận.

Vì vậy, khi đã chứng minh mệnh đề phản đảo, ta có thể kết luận mệnh đề ban đầu đúng mà không cần thêm một chứng minh độc lập theo chiều ban đầu.

## 3. Phân biệt với mệnh đề đảo, phủ định và phản chứng

### 3.1. Mệnh đề đảo không phải mệnh đề phản đảo

Các biểu thức sau có vai trò khác nhau:

| Biểu thức | Vai trò | Có luôn tương đương $P\rightarrow Q$ không? |
|---|---|:---:|
| $P\rightarrow Q$ | Mệnh đề ban đầu | Có |
| $\neg Q\rightarrow\neg P$ | Mệnh đề phản đảo | Có |
| $Q\rightarrow P$ | Mệnh đề đảo | Không |
| $\neg P\rightarrow\neg Q$ | Phủ định tiền đề rồi kéo theo phủ định kết luận | Không |
| $P\land\neg Q$ | Phủ định của mệnh đề ban đầu | Không |

Ví dụ, với $n\in\mathbb Z$:

$$
4\mid n\rightarrow 2\mid n
$$

đúng, vì số chia hết cho 4 thì chia hết cho 2.

Phản đảo là:

$$
2\nmid n\rightarrow 4\nmid n,
$$

cũng đúng.

Nhưng mệnh đề đảo:

$$
2\mid n\rightarrow 4\mid n
$$

sai tại $n=2$.

Tương tự, $4\nmid n\rightarrow 2\nmid n$ cũng sai tại $n=2$. Không được chỉ đổi chiều hoặc chỉ phủ định hai vế rồi coi đó là phép biến đổi tương đương.

### 3.2. Phản đảo và phản chứng

Để chứng minh $P\rightarrow Q$:

- **Phản đảo:** giả sử $\neg Q$, rồi chứng minh $\neg P$.
- **Phản chứng:** giả sử đồng thời $P$ và $\neg Q$, rồi suy ra mâu thuẫn.

Hai cách có quan hệ gần gũi nhưng mục tiêu trực tiếp khác nhau. Một chứng minh phản đảo có thể chứa một bước phản chứng bên trong, chẳng hạn muốn chứng minh $\neg P$ thì tạm giả sử $P$ và dẫn đến mâu thuẫn.

Khi trình bày bài giải, nên ghi rõ mệnh đề đang chứng minh để người đọc biết giả thiết nào được giữ và kết luận nào cần đạt.

## 4. Quy trình thực hiện một chứng minh phản đảo

Với định lý:

$$
\forall x\in D\;(P(x)\rightarrow Q(x)),
$$

ta có thể làm theo các bước:

1. **Ghi miền và giả thiết chung.** Ví dụ $x$ là số nguyên, hoặc $f$ là hàm từ $A$ đến $B$.
2. **Tách $P(x)$ và $Q(x)$.** Tránh để một phần của kết luận bị lẫn vào giả thiết chung.
3. **Viết đúng phủ định.** Chuyển mục tiêu thành $\neg Q(x)\rightarrow\neg P(x)$.
4. **Lấy $x$ tùy ý trong miền và giả sử $\neg Q(x)$.**
5. **Dùng định nghĩa và giả thiết chung để suy ra $\neg P(x)$.**
6. **Kết luận mệnh đề phản đảo, rồi suy ra định lý ban đầu.**

Mẫu trình bày:

> Ta chứng minh bằng phản đảo. Giữ các giả thiết chung và giả sử $\neg Q(x)$. Từ đó, theo …, suy ra …, tức $\neg P(x)$. Vậy $\neg Q(x)\rightarrow\neg P(x)$. Do tương đương phản đảo, $P(x)\rightarrow Q(x)$.

Biến $x$ phải được chọn tùy ý. Một vài giá trị thỏa phản đảo chỉ là ví dụ, chưa phải chứng minh cho mọi phần tử của miền.

## 5. Ví dụ số học: bình phương chẵn thì số ban đầu chẵn

### 5.1. Phát biểu và phân tích

Cần chứng minh:

$$
\forall n\in\mathbb Z\;(n^2\text{ chẵn}\rightarrow n\text{ chẵn}).
$$

Đặt:

$$
P(n): n^2\text{ chẵn},
\qquad
Q(n): n\text{ chẵn}.
$$

Trên miền số nguyên, phủ định của “chẵn” là “lẻ”. Mệnh đề phản đảo là:

$$
n\text{ lẻ}\rightarrow n^2\text{ lẻ}.
$$

### 5.2. Chứng minh

Giả sử $n$ là số nguyên lẻ. Theo định nghĩa, tồn tại $k\in\mathbb Z$ sao cho:

$$
n=2k+1.
$$

Khi đó:

$$
\begin{aligned}
n^2
&=(2k+1)^2\\
&=4k^2+4k+1\\
&=2(2k^2+2k)+1.
\end{aligned}
$$

Vì $2k^2+2k\in\mathbb Z$, biểu thức cuối có dạng $2m+1$ với $m$ nguyên. Do đó $n^2$ lẻ.

Ta đã chứng minh “$n$ lẻ thì $n^2$ lẻ”. Theo phép phản đảo, nếu $n^2$ chẵn thì $n$ chẵn.

### 5.3. Vì sao cách này thuận tiện?

Giả thiết “$n$ lẻ” cho ngay biểu diễn $n=2k+1$, rồi bình phương và đưa về dạng lẻ.

Nếu bắt đầu từ $n^2=2k$, ta vẫn cần thêm một lập luận để suy ra $n$ chẵn. Việc chỉ viết $n=\sqrt{2k}$ không giải quyết được tính chẵn lẻ.

Phản đảo giúp chọn một hướng mà định nghĩa của giả thiết cung cấp trực tiếp công cụ cần dùng.

## 6. Phủ định kết luận có “hoặc” và bất đẳng thức

Cần chứng minh với mọi $x,y\in\mathbb R$:

$$
x+y\ge 10
\quad\rightarrow\quad
(x\ge 5\lor y\ge 5).
$$

### 6.1. Viết phản đảo

Phủ định kết luận dùng luật De Morgan:

$$
\neg(x\ge 5\lor y\ge 5)
\equiv
x<5\land y<5.
$$

Phủ định tiền đề là:

$$
\neg(x+y\ge 10)
\equiv
x+y<10.
$$

Mệnh đề phản đảo:

$$
(x<5\land y<5)\rightarrow x+y<10.
$$

### 6.2. Chứng minh

Giả sử $x<5$ và $y<5$. Cộng hai bất đẳng thức, được:

$$
x+y<5+5=10.
$$

Vậy phản đảo đúng, nên mệnh đề ban đầu đúng.

### 6.3. Kiểm tra dấu và phép nối

Phủ định của $x\ge 5$ là $x<5$, không phải $x\le 5$. Giá trị biên $x=5$ giúp phát hiện sự khác biệt.

Phủ định của “$x\ge5$ hoặc $y\ge5$” là “$x<5$ và $y<5$”. Nếu dùng “hoặc” ở giả thiết phản đảo, mệnh đề mới sẽ sai: $x=4$, $y=100$ có ít nhất một số nhỏ hơn 5 nhưng tổng không nhỏ hơn 10.

## 7. Ví dụ chia hết có phân chia trường hợp

Cần chứng minh:

$$
\forall n\in\mathbb Z\;(3\mid n^2\rightarrow 3\mid n).
$$

Ký hiệu $3\mid n$ nghĩa là tồn tại $k\in\mathbb Z$ sao cho $n=3k$.

Phản đảo cần chứng minh là:

$$
3\nmid n\rightarrow 3\nmid n^2.
$$

Theo phép chia có dư cho 3, mọi số nguyên có đúng một trong ba dạng:

$$
3k,\qquad 3k+1,\qquad 3k+2,
\qquad k\in\mathbb Z.
$$

Giả sử $3\nmid n$. Ta còn hai trường hợp.

**Trường hợp 1:** $n=3k+1$. Khi đó:

$$
n^2=9k^2+6k+1=3(3k^2+2k)+1.
$$

Vậy $n^2$ có dư 1 khi chia cho 3, nên không chia hết cho 3.

**Trường hợp 2:** $n=3k+2$. Khi đó:

$$
n^2=9k^2+12k+4=3(3k^2+4k+1)+1.
$$

Một lần nữa, $n^2$ có dư 1 khi chia cho 3.

Cả hai trường hợp đều cho $3\nmid n^2$. Mệnh đề phản đảo đúng, nên $3\mid n^2$ kéo theo $3\mid n$.

Lập luận bao phủ cả số nguyên âm vì số thương $k$ được phép là số nguyên bất kỳ. Chỉ xét dạng $3k+1$ sẽ bỏ sót các số có dư 2; một chứng minh có phân chia trường hợp phải giải quyết hết những trường hợp được giả thiết cho phép.

## 8. Phủ định một tính chất có lượng từ

Khi $P$ hoặc $Q$ chứa lượng từ, không thể chỉ thêm chữ “không” rồi bỏ qua cấu trúc bên trong.

Các quy tắc cơ bản là:

$$
\neg\forall x\,A(x)
\equiv
\exists x\,\neg A(x),
$$

$$
\neg\exists x\,A(x)
\equiv
\forall x\,\neg A(x),
$$

$$
\neg(A\land B)\equiv\neg A\lor\neg B,
\qquad
\neg(A\lor B)\equiv\neg A\land\neg B.
$$

Ví dụ, “mọi đầu vào đều có đầu ra hợp lệ” có dạng:

$$
\forall x\in D\;Valid(f(x)).
$$

Phủ định của nó là:

$$
\exists x\in D\;\neg Valid(f(x)).
$$

Nó nói có ít nhất một đầu vào vi phạm, không nói mọi đầu vào đều vi phạm.

Với một định lý phổ quát:

$$
\forall x\in D\;(P(x)\rightarrow Q(x)),
$$

dạng phản đảo tương đương là:

$$
\forall x\in D\;(\neg Q(x)\rightarrow\neg P(x)).
$$

Còn phủ định của toàn bộ định lý là:

$$
\exists x\in D\;(P(x)\land\neg Q(x)).
$$

Phản đảo vẫn là một phát biểu tương đương cần chứng minh. Phủ định toàn bộ định lý mô tả cách tìm phản ví dụ để bác bỏ nó.

## 9. Ứng dụng với hàm: tính đơn ánh của phép ghép

### 9.1. Phát biểu

Cho hai hàm:

$$
f:A\to B,
\qquad
g:B\to C.
$$

Phép ghép $g\circ f:A\to C$ được định nghĩa bởi:

$$
(g\circ f)(x)=g(f(x)).
$$

Cần chứng minh:

> Nếu $g\circ f$ đơn ánh thì $f$ đơn ánh.

Một hàm $f$ đơn ánh khi:

$$
\forall a\forall b\in A\;
(f(a)=f(b)\rightarrow a=b).
$$

Phủ định của tính đơn ánh là:

$$
\exists a\exists b\in A\;
(a\ne b\land f(a)=f(b)).
$$

Nghĩa là có hai đầu vào phân biệt bị ánh xạ vào cùng một đầu ra.

### 9.2. Chứng minh bằng phản đảo

Mệnh đề phản đảo:

> Nếu $f$ không đơn ánh thì $g\circ f$ không đơn ánh.

Giả sử $f$ không đơn ánh. Khi đó có $a,b\in A$ sao cho:

$$
a\ne b,
\qquad f(a)=f(b).
$$

Áp dụng cùng hàm $g$ vào hai giá trị bằng nhau:

$$
g(f(a))=g(f(b)).
$$

Theo định nghĩa phép ghép:

$$
(g\circ f)(a)=(g\circ f)(b).
$$

Vì $a\ne b$, đây là hai nhân chứng cho thấy $g\circ f$ không đơn ánh.

Vậy mệnh đề phản đảo đúng. Suy ra nếu $g\circ f$ đơn ánh thì $f$ đơn ánh.

### 9.3. Ý nghĩa trong xử lý dữ liệu

Có thể hình dung $f$ là bước chuyển đổi dữ liệu đầu vào thành một biểu diễn trung gian, còn $g$ là bước xử lý tiếp theo.

Nếu hai đầu vào khác nhau đã bị $f$ gộp thành cùng một giá trị, một hàm $g$ chỉ nhận giá trị trung gian đó sẽ cho cùng kết quả ở cả hai trường hợp. Bước sau không thể phân biệt lại hai đầu vào chỉ từ cùng một giá trị nhận được.

Lập luận này dựa vào giả thiết $g$ thật sự là hàm của đầu vào đã nêu. Nếu một chương trình còn đọc trạng thái ngoài hoặc nhận thêm thông tin, phải đưa các yếu tố đó vào mô hình trước khi áp dụng định lý.

## 10. Ứng dụng vào bước loại bỏ của tìm kiếm nhị phân

Cho mảng $A$ có $n$ phần tử, được sắp tăng không giảm:

$$
\forall i,j\in\{0,\ldots,n-1\}\;
(i\le j\rightarrow A[i]\le A[j]).
$$

Giả sử đang xét chỉ số giữa $m$, và $j$ là một chỉ số chứa giá trị cần tìm $t$:

$$
A[j]=t.
$$

Các chỉ số $j,m$ đều nằm trong miền chỉ số hợp lệ.

### 10.1. Nếu t lớn hơn A[m], vị trí của t phải ở bên phải

Cần chứng minh:

$$
t>A[m]\rightarrow j>m.
$$

Giữ các giả thiết mảng đã sắp xếp và $A[j]=t$, ta chứng minh phản đảo:

$$
j\le m\rightarrow t\le A[m].
$$

Thật vậy, nếu $j\le m$, tính sắp xếp cho:

$$
A[j]\le A[m].
$$

Vì $A[j]=t$, suy ra $t\le A[m]$. Đây chính là phủ định của $t>A[m]$.

Vậy nếu $t>A[m]$, không chỉ số nào ở đoạn từ 0 đến $m$ có thể chứa $t$. Thuật toán có thể loại phần ấy khỏi vùng tìm kiếm.

### 10.2. Nếu t nhỏ hơn A[m], vị trí của t phải ở bên trái

Tương tự, cần chứng minh:

$$
t<A[m]\rightarrow j<m.
$$

Phản đảo là:

$$
j\ge m\rightarrow t\ge A[m].
$$

Nếu $j\ge m$, tính sắp xếp cho $A[j]\ge A[m]$, và do $A[j]=t$, ta có kết luận.

Đây là lập luận cục bộ giải thích vì sao mỗi bước loại bỏ giữ lại mọi vị trí có thể chứa giá trị cần tìm. Một chứng minh đầy đủ cho thuật toán còn cần nêu vùng tìm kiếm, bất biến qua vòng lặp và sự thu hẹp dẫn đến kết thúc.

### 10.3. Giả thiết sắp xếp phải được giữ

Nếu bỏ giả thiết sắp xếp, $j\le m$ không còn kéo theo $A[j]\le A[m]$. Ví dụ, với mảng `[9, 2, 5]`, chọn $m=1$ và $t=9$. Ta có $t>A[m]$ nhưng vị trí của $t$ là $j=0<m$.

Phản đảo không cho phép bỏ các giả thiết chung. Nó chỉ thay thế một kéo theo bằng một kéo theo tương đương trong cùng bối cảnh.

## 11. Khi nào nên chọn phản đảo?

Phương pháp thường thuận tiện khi:

- Phủ định kết luận có một dạng biểu diễn rõ, như số nguyên không chẵn thì có dạng $2k+1$.
- Kết luận là một phép “hoặc”, khiến phủ định trở thành hai điều kiện đồng thời dễ kết hợp.
- Phủ định của tính chất phổ quát tạo ra nhân chứng cụ thể, như hai đầu vào vi phạm tính đơn ánh.
- Có một tính chất nền dễ dùng theo chiều ngược với phát biểu cần chứng minh, như tính đơn điệu của mảng đã sắp xếp.

Một cách lựa chọn là viết cả hai mục tiêu:

$$
P\Rightarrow Q
\qquad\text{và}\qquad
\neg Q\Rightarrow\neg P,
$$

rồi xem bên nào cho giả thiết dễ khai thác hơn và cần ít bước phụ hơn.

Nếu chứng minh trực tiếp đã ngắn, không cần chuyển qua phản đảo chỉ để thay hình thức. Giá trị của phương pháp nằm ở việc chọn đúng thông tin khởi đầu cho lập luận.

## 12. Những lỗi cần tránh

| Lỗi | Vì sao không hợp lệ? | Cách sửa |
|---|---|---|
| Chứng minh $Q\rightarrow P$ | Đây là mệnh đề đảo, không tương đương nói chung | Viết rõ $\neg Q\rightarrow\neg P$ |
| Chứng minh $\neg P\rightarrow\neg Q$ | Chỉ phủ định hai vế chưa phải phản đảo | Đổi cả vị trí hai vế |
| Giả sử $\neg Q$ nhưng lại tìm cách suy ra $Q$ | Mục tiêu trực tiếp của phản đảo là $\neg P$ | Ghi mục tiêu trước khi biến đổi |
| Phủ định “hoặc” vẫn giữ “hoặc” | Sai luật De Morgan | Đổi thành phép “và” giữa các phủ định |
| Phủ định $x\ge a$ thành $x\le a$ | Sai ở điểm biên $x=a$ | Dùng $x<a$ |
| Phủ định “mọi” thành “mọi đều không” | Thay đổi lượng từ không đúng | Dùng “có ít nhất một đối tượng không thỏa” |
| Bỏ giả thiết miền hoặc giả thiết chung | Có thể áp dụng một định nghĩa ngoài phạm vi hợp lệ | Giữ toàn bộ bối cảnh khi chuyển sang phản đảo |
| Chỉ xét một vài trường hợp thuận lợi | Chưa bao phủ các đối tượng tùy ý | Chứng minh tổng quát hoặc chia hết mọi trường hợp |

Phương pháp cũng không biến một phát biểu sai thành đúng. Chẳng hạn, trên số thực:

$$
x^2\ge 1\rightarrow x\ge 1
$$

sai tại $x=-1$. Phản đảo của nó là:

$$
x<1\rightarrow x^2<1,
$$

cũng sai tại $x=-1$. Tính tương đương bảo đảm cả hai cùng đúng hoặc cùng sai, không bảo đảm một phát biểu bất kỳ sẽ chứng minh được.

## 13. Bài tập tự kiểm tra

### Bài 1: Viết đúng phản đảo

Với $n\in\mathbb Z$, hãy viết phản đảo của:

> Nếu $n^2$ lẻ thì $n$ lẻ.

**Gợi ý đáp án:** nếu $n$ chẵn thì $n^2$ chẵn. Giả sử $n=2k$; khi đó $n^2=4k^2=2(2k^2)$ là số chẵn.

### Bài 2: Tích hai số nguyên lẻ

Chứng minh bằng phản đảo:

> Nếu $ab$ lẻ thì cả $a$ và $b$ đều lẻ.

**Gợi ý đáp án:** phủ định của “cả $a$ và $b$ lẻ” là “$a$ chẵn hoặc $b$ chẵn”. Nếu $a=2k$, thì $ab=2(kb)$ chẵn. Nếu $b=2k$, thì $ab=2(ak)$ chẵn. Vậy nếu có một thừa số chẵn thì tích không lẻ; suy ra phát biểu ban đầu.

### Bài 3: Tổng của ba số thực

Chứng minh:

$$
x+y+z\ge 12
\rightarrow
(x\ge 4\lor y\ge 4\lor z\ge 4).
$$

**Gợi ý đáp án:** giả sử $x<4$, $y<4$, $z<4$. Cộng ba bất đẳng thức được $x+y+z<12$. Đây là phản đảo cần chứng minh.

### Bài 4: Phân biệt phản đảo với mệnh đề đảo

Một người muốn chứng minh “nếu $n$ chia hết cho 6 thì $n$ chia hết cho 3” nhưng lại bắt đầu bằng “giả sử $n=3k$, ta chứng minh $n$ chia hết cho 6”. Người đó đang chứng minh mệnh đề nào?

**Gợi ý đáp án:** đó là mệnh đề đảo, và nó sai tại $n=3$. Phản đảo đúng phải là: nếu $n$ không chia hết cho 3 thì $n$ không chia hết cho 6.

### Bài 5: Bảo toàn khác biệt qua một hàm

Cho một hàm $f:A\to B$. Chứng minh:

$$
f(a)\ne f(b)\rightarrow a\ne b.
$$

**Gợi ý đáp án:** phản đảo là $a=b\rightarrow f(a)=f(b)$, đúng vì cùng một đầu vào của hàm cho cùng một đầu ra. Phát biểu này không yêu cầu $f$ đơn ánh. Chiều $a\ne b\rightarrow f(a)\ne f(b)$ mới là tính chất cần giả thiết đơn ánh.

## 14. Cách tự đọc lại một chứng minh phản đảo

Trước khi kết luận, có thể đối chiếu bốn câu hỏi:

1. Mệnh đề đang chứng minh có đúng dạng $\neg Q\rightarrow\neg P$ của phát biểu gốc không?
2. Các phủ định, lượng từ và dấu bất đẳng thức đã được chuyển chính xác chưa?
3. Lập luận có dùng một đối tượng tùy ý và bao phủ mọi trường hợp mà giả thiết cho phép không?
4. Mọi giả thiết chung, như miền số nguyên, kiểu hàm hoặc tính sắp xếp, có được giữ nguyên không?

Chứng minh phản đảo chuyển câu hỏi “vì sao $P$ bảo đảm $Q$?” thành “vì sao không có $Q$ thì không thể có $P$?”. Sự tương đương logic cho phép chọn hướng thuận tiện, còn tính chặt chẽ phụ thuộc vào cách viết phủ định và cách sử dụng đầy đủ các giả thiết.