# Hàm đơn điệu giữa các tập có thứ tự

Một phép biến đổi thường cần giữ lại quan hệ giữa các đầu vào. Nếu một tập dữ liệu được mở rộng, kết quả phân tích có mở rộng theo không? Nếu ta nới một ràng buộc, tập nghiệm có thể nhỏ đi không? Nếu trạng thái chương trình chứa nhiều khả năng hơn, bước tính tiếp theo có tôn trọng cách so sánh đó không?

**Hàm đơn điệu giữa các tập có thứ tự** mô tả chính xác yêu cầu bảo toàn thứ tự. Khái niệm này mở rộng hàm không giảm trên trục số sang các miền như tập hợp, quan hệ, vector, dàn và trạng thái trừu tượng của chương trình. Nó cũng cung cấp cơ sở để chứng minh thuật toán lặp tiến triển có hệ thống và tìm điểm bất động.

## 1. Từ hàm số không giảm đến hàm bảo toàn thứ tự

Trên số thực, ta quen với điều kiện:

\[
x\leq y\Longrightarrow f(x)\leq f(y).
\]

Chẳng hạn \(f(x)=2x+1\) thỏa điều kiện này. Tuy nhiên, trong khoa học máy tính, đầu vào và đầu ra không nhất thiết là số:

- Với các tập hợp, có thể dùng thứ tự bao hàm \(\subseteq\).
- Với các số nguyên dương, có thể dùng thứ tự chia hết \(\mid\).
- Với các vector, có thể so sánh theo từng tọa độ.
- Với các trạng thái phân tích, thứ tự có thể biểu diễn mức bao phủ hoặc độ chính xác của thông tin.

Vì vậy, trước khi nói một hàm đơn điệu, ta phải xác định **miền đầu vào, miền đầu ra và thứ tự trên từng miền**.

### 1.1. Nhắc lại về thứ tự bộ phận

Một tập có thứ tự bộ phận \((P,\leq_P)\) có quan hệ phản xạ, phản đối xứng và bắc cầu. Hai phần tử trong \(P\) có thể không so sánh được: không có \(x\leq_P y\), cũng không có \(y\leq_P x\).

Đây là khác biệt quan trọng với thứ tự thông thường trên số thực. Chẳng hạn \(\{a\}\) và \(\{b\}\) không so sánh được theo bao hàm nếu \(a\ne b\).

## 2. Định nghĩa chính xác

Cho hai tập có thứ tự bộ phận \((P,\leq_P)\) và \((Q,\leq_Q)\). Hàm:

\[
f:P\longrightarrow Q
\]

được gọi là **đơn điệu**, **đồng biến theo thứ tự** hoặc **bảo toàn thứ tự** nếu:

\[
\forall x,y\in P,\quad
x\leq_P y\Longrightarrow f(x)\leq_Q f(y).
\]

Trong bài học này, “đơn điệu” được dùng theo nghĩa bảo toàn thứ tự, với bất đẳng thức không nghiêm ngặt.

Định nghĩa là một mệnh đề kéo theo: chỉ những cặp thỏa \(x\leq_P y\) mới tạo ra nghĩa vụ phải kiểm tra ở đầu ra.

Nếu \(x,y\) không so sánh được, tính đơn điệu **không bắt buộc** \(f(x),f(y)\) phải không so sánh được. Hai ảnh có thể bằng nhau, có thể so sánh được hoặc vẫn không so sánh được, miễn là không vi phạm những cặp có thứ tự khác.

### 2.1. Hàm hằng luôn đơn điệu

Với \(c\in Q\), đặt \(f(x)=c\) cho mọi \(x\in P\). Khi \(x\leq_P y\), ta có:

\[
f(x)=c\leq_Q c=f(y)
\]

do tính phản xạ. Vì vậy, hàm đơn điệu có thể gộp nhiều đầu vào thành một đầu ra; không có yêu cầu đơn ánh.

### 2.2. Hàm đồng nhất luôn đơn điệu

Hàm \(\operatorname{id}_P:P\to P\), với \(\operatorname{id}_P(x)=x\), bảo toàn thứ tự ngay từ định nghĩa.

Hai ví dụ này cho thấy tính đơn điệu nói về cách hàm xử lý quan hệ, không nói rằng giá trị đầu ra nhất thiết phải lớn hơn đầu vào.

## 3. Không nhầm đơn điệu với các tính chất khác

### 3.1. Bảo toàn thứ tự không có nghĩa là luôn tăng giá trị

Với hàm tự ánh xạ \(F:P\to P\), điều kiện:

\[
x\leq_P F(x)\quad\text{với mọi }x\in P
\]

được gọi là **tính mở rộng** hoặc *inflationary*. Điều kiện này khác tính đơn điệu.

Trên \(\mathbb Z\) theo thứ tự thông thường, \(F(x)=x-1\) là đơn điệu, vì:

\[
x\leq y\Longrightarrow x-1\leq y-1.
\]

Nhưng \(x\leq F(x)\) sai với mọi \(x\).

Chiều ngược lại cũng sai: một hàm có thể mở rộng nhưng không đơn điệu. Trên chuỗi \(0<1<2\), đặt:

\[
F(0)=2,\qquad F(1)=1,\qquad F(2)=2.
\]

Ta có \(x\leq F(x)\) với cả ba đầu vào. Nhưng \(0\leq1\) trong khi \(F(0)=2\nleq1=F(1)\), nên \(F\) không đơn điệu.

### 3.2. Đơn điệu không nghiêm ngặt và đơn điệu nghiêm ngặt

Đặt \(x<_P y\) khi \(x\leq_P y\) và \(x\ne y\). Một hàm bảo toàn thứ tự nghiêm ngặt thỏa:

\[
x<_P y\Longrightarrow f(x)<_Q f(y).
\]

Hàm hằng đơn điệu nhưng không thỏa điều kiện nghiêm ngặt nếu miền có một cặp \(x<_P y\).

Trên tập có thứ tự toàn phần, bảo toàn thứ tự nghiêm ngặt dẫn đến đơn ánh. Với thứ tự bộ phận, điều đó không còn đúng: hai đầu vào không so sánh được vẫn có thể có cùng ảnh.

Ví dụ, trên \(\mathcal P(\{a,b\})\) theo bao hàm, hàm lực lượng:

\[
f(A)=|A|
\]

thỏa \(A\subsetneq B\Rightarrow |A|<|B|\), nhưng:

\[
f(\{a\})=f(\{b\})=1.
\]

### 3.3. Đơn điệu không yêu cầu liên tục

Trên số thực, hàm bậc thang:

\[
f(x)=
\begin{cases}
0,&x<0,\\
1,&x\geq0
\end{cases}
\]

là đơn điệu nhưng gián đoạn tại \(0\). Vì thế, không nên dùng trực giác “đồ thị trơn” để thay thế định nghĩa bằng thứ tự.

## 4. Hàm đảo thứ tự và nguyên lý đối ngẫu

Hàm \(f:P\to Q\) được gọi là **đảo thứ tự**, **nghịch biến theo thứ tự** hoặc *antitone* nếu:

\[
x\leq_P y\Longrightarrow f(y)\leq_Q f(x).
\]

Ví dụ:

- \(f(x)=-x\) trên \(\mathbb R\) theo thứ tự thông thường.
- \(C(A)=S\setminus A\) trên \(\mathcal P(S)\) theo bao hàm, vì \(A\subseteq B\) kéo theo \(S\setminus B\subseteq S\setminus A\).

Một hàm có thể vừa bảo toàn vừa đảo thứ tự; hàm hằng là ví dụ. Do đó “đảo thứ tự” không phải là phủ định logic của “bảo toàn thứ tự”.

Gọi \(P^{\mathrm{op}}\) là tập \(P\) với thứ tự đảo chiều:

\[
x\leq_{P^{\mathrm{op}}}y\iff y\leq_P x.
\]

Một hàm đảo thứ tự \(P\to Q\) có thể được nhìn như hàm đơn điệu \(P\to Q^{\mathrm{op}}\), hoặc như hàm đơn điệu \(P^{\mathrm{op}}\to Q\). Cách nhìn này cho phép tái sử dụng các lập luận bằng cách đảo chiều thứ tự.

## 5. Những ví dụ quan trọng trên tập hợp

Trong phần này, mọi tập con được so sánh bằng bao hàm.

### 5.1. Hợp hoặc giao với một tập cố định

Với \(C\subseteq S\) cố định, xét:

\[
F(A)=A\cup C,
\qquad
G(A)=A\cap C.
\]

Cả hai hàm đều đơn điệu:

\[
A\subseteq B
\Longrightarrow A\cup C\subseteq B\cup C,
\]

\[
A\subseteq B
\Longrightarrow A\cap C\subseteq B\cap C.
\]

Ví dụ, nếu \(x\in A\cap C\), thì \(x\in A\subseteq B\) và \(x\in C\), nên \(x\in B\cap C\). Đây là một chứng minh trực tiếp bằng phần tử.

### 5.2. Hiệu với một tập cố định vẫn đơn điệu

Với \(K\) cố định:

\[
H(A)=A\setminus K
\]

là đơn điệu. Nếu \(A\subseteq B\), mọi phần tử thuộc \(A\) và không thuộc \(K\) cũng thuộc \(B\) và không thuộc \(K\).

Cần phân biệt điều này với hàm phần bù \(A\mapsto S\setminus A\), vốn đảo thứ tự. Vị trí của đối số trong phép hiệu quyết định chiều đơn điệu.

### 5.3. Ảnh trực tiếp và ảnh ngược của một hàm

Cho hàm thông thường \(h:S\to T\), không cần giả thiết thứ tự trên \(S,T\).

Hàm lấy ảnh trực tiếp:

\[
h_*:\mathcal P(S)\to\mathcal P(T),
\qquad h_*(A)=\{h(a)\mid a\in A\}
\]

là đơn điệu: \(A\subseteq B\) kéo theo \(h_*(A)\subseteq h_*(B)\).

Hàm lấy ảnh ngược:

\[
h^{-1}:\mathcal P(T)\to\mathcal P(S),
\qquad h^{-1}(B)=\{s\in S\mid h(s)\in B\}
\]

cũng đơn điệu: \(B\subseteq C\) kéo theo \(h^{-1}(B)\subseteq h^{-1}(C)\).

Ký hiệu \(h^{-1}(B)\) ở đây là ảnh ngược của tập hợp; không đòi hỏi \(h\) có hàm ngược hay là song ánh.

### 5.4. Phép suy ra bằng quan hệ

Cho một quan hệ \(R\subseteq S\times T\), định nghĩa:

\[
F_R(A)=\{t\in T\mid \exists s\in A:(s,t)\in R\}.
\]

Nếu mở rộng tập đầu vào từ \(A\) thành \(B\), mọi nhân chứng \(s\in A\) vẫn còn trong \(B\). Do đó:

\[
A\subseteq B\Longrightarrow F_R(A)\subseteq F_R(B).
\]

Đây là cấu trúc thường gặp khi tính các đỉnh đạt tới trong đồ thị hoặc suy ra các sự kiện từ một tập sự kiện đã biết.

## 6. Thứ tự đầu vào và đầu ra có thể khác nhau

### 6.1. Từ bao hàm sang thứ tự số học

Với \(S\) hữu hạn, hàm:

\[
f:(\mathcal P(S),\subseteq)\to(\mathbb N,\leq),
\qquad f(A)=|A|
\]

là đơn điệu vì \(A\subseteq B\Rightarrow |A|\leq|B|\).

Chiều ngược lại không đúng: \(|A|\leq|B|\) không suy ra \(A\subseteq B\). Chẳng hạn \(A=\{1\}\), \(B=\{2,3\}\).

Điều này cho thấy hàm đơn điệu có thể làm mất thông tin về thứ tự.

### 6.2. Từ chia hết sang bao hàm

Với số nguyên dương \(n\), gọi:

\[
D(n)=\{d\in\mathbb N_{>0}\mid d\mid n\}.
\]

Xét \(D\) từ các số nguyên dương theo thứ tự chia hết đến các tập số nguyên dương theo bao hàm.

Nếu \(a\mid b\), mọi ước \(d\) của \(a\) cũng là ước của \(b\), nhờ tính bắc cầu của quan hệ chia hết. Vì vậy:

\[
a\mid b\Longrightarrow D(a)\subseteq D(b).
\]

Hàm \(D\) là đơn điệu. Trong ví dụ này, chiều ngược cũng đúng: nếu \(D(a)\subseteq D(b)\), do \(a\in D(a)\), ta có \(a\in D(b)\), tức \(a\mid b\).

Ví dụ này dẫn đến khái niệm mạnh hơn trong phần tiếp theo.

## 7. Bảo toàn thứ tự, phản ánh thứ tự và đẳng cấu thứ tự

Một hàm \(f:P\to Q\) **phản ánh thứ tự** nếu:

\[
f(x)\leq_Q f(y)\Longrightarrow x\leq_P y.
\]

Nếu thỏa cả hai chiều:

\[
x\leq_P y\iff f(x)\leq_Q f(y),
\]

thì \(f\) được gọi là **phép nhúng thứ tự**.

Một phép nhúng thứ tự luôn đơn ánh. Thật vậy, nếu \(f(x)=f(y)\), ta có cả \(f(x)\leq_Q f(y)\) và \(f(y)\leq_Q f(x)\). Phản ánh thứ tự cho \(x\leq_P y\) và \(y\leq_P x\), nên \(x=y\).

Chiều ngược không đúng: **đơn điệu và đơn ánh chưa đủ để là phép nhúng thứ tự**.

Ví dụ, \(P=\{a,b\}\) là một phản xích hai phần tử, tức \(a,b\) khác nhau và không so sánh được. Cho \(Q=\{0,1\}\) với \(0<1\), đặt \(f(a)=0\), \(f(b)=1\).

Hàm này đơn ánh và đơn điệu: trong \(P\), chỉ có các quan hệ phản xạ cần kiểm tra. Nhưng \(f(a)\leq_Q f(b)\) trong khi \(a\nleq_P b\), nên hàm không phản ánh thứ tự.

Một **đẳng cấu thứ tự** là một phép nhúng thứ tự đồng thời là song ánh. Tương đương, đó là một song ánh \(f:P\to Q\) mà cả \(f\) và \(f^{-1}\) đều đơn điệu. Khi đó hai tập có cùng cấu trúc thứ tự, dù tên hoặc cách biểu diễn các phần tử có thể khác nhau.

| Tính chất | Điều được bảo đảm |
|---|---|
| Đơn điệu | Quan hệ có thứ tự ở đầu vào được giữ ở đầu ra |
| Phản ánh thứ tự | Quan hệ có thứ tự giữa các ảnh phải đến từ đầu vào |
| Nhúng thứ tự | Bảo toàn và phản ánh toàn bộ quan hệ thứ tự |
| Đẳng cấu thứ tự | Tương ứng song ánh bảo toàn cấu trúc thứ tự theo cả hai chiều |

## 8. Hợp thành các hàm và thứ tự tích

### 8.1. Hợp thành hai hàm đơn điệu

Cho \(f:P\to Q\), \(g:Q\to R\) đều đơn điệu. Khi \(x\leq_P y\):

\[
f(x)\leq_Q f(y)
\Longrightarrow g(f(x))\leq_R g(f(y)).
\]

Vì vậy \(g\circ f\) đơn điệu.

Điều này cho phép xây một phép biến đổi lớn từ các bước đơn giản, mỗi bước đã được chứng minh bảo toàn thứ tự.

Với các hàm đảo thứ tự, ta có bảng hợp thành:

| Hàm thực hiện trước | Hàm thực hiện sau | Hợp thành |
|---|---|---|
| Bảo toàn | Bảo toàn | Bảo toàn |
| Bảo toàn | Đảo | Đảo |
| Đảo | Bảo toàn | Đảo |
| Đảo | Đảo | Bảo toàn |

Hai lần đảo chiều đưa ta trở lại chiều ban đầu.

### 8.2. Hàm nhiều đối số

Trên tích \(P\times Q\), định nghĩa thứ tự theo từng tọa độ:

\[
(x_1,y_1)\leq(x_2,y_2)
\iff x_1\leq_P x_2\text{ và }y_1\leq_Q y_2.
\]

Một hàm \(F:P\times Q\to R\) đơn điệu nếu tăng các tọa độ theo thứ tự không làm kết quả giảm.

Tương đương, \(F\) phải đơn điệu theo từng đối số khi giữ đối số còn lại cố định. Thật vậy, nếu \(x_1\leq_P x_2\), \(y_1\leq_Q y_2\), thì:

\[
F(x_1,y_1)\leq_R F(x_2,y_1)\leq_R F(x_2,y_2).
\]

Ví dụ, hợp và giao tập hợp đều đơn điệu theo cả hai đối số:

\[
A\subseteq A',\ B\subseteq B'
\Longrightarrow A\cup B\subseteq A'\cup B',
\]

\[
A\subseteq A',\ B\subseteq B'
\Longrightarrow A\cap B\subseteq A'\cap B'.
\]

Ngược lại, \(F(A,B)=A\setminus B\) đơn điệu theo \(A\) nhưng đảo thứ tự theo \(B\). Muốn coi đây là một hàm đơn điệu trên tích, có thể đảo thứ tự ở tọa độ thứ hai.

## 9. Hàm đơn điệu tác động thế nào đến hợp và giao theo thứ tự?

Nhắc lại, trong một dàn:

- \(x\vee y\) là cận trên bé nhất của \(x,y\).
- \(x\wedge y\) là cận dưới lớn nhất của \(x,y\).

Cho hai dàn \(P,Q\) và hàm đơn điệu \(f:P\to Q\). Khi đó:

\[
f(x)\vee_Q f(y)\leq_Q f(x\vee_P y),
\]

\[
f(x\wedge_P y)\leq_Q f(x)\wedge_Q f(y).
\]

### 9.1. Chứng minh bất đẳng thức cho join

Vì \(x\leq_P x\vee_P y\) và \(y\leq_P x\vee_P y\), tính đơn điệu cho:

\[
f(x)\leq_Q f(x\vee_P y),
\qquad
f(y)\leq_Q f(x\vee_P y).
\]

Do đó \(f(x\vee_P y)\) là cận trên của \(f(x),f(y)\). Join của chúng là cận trên bé nhất, nên:

\[
f(x)\vee_Q f(y)\leq_Q f(x\vee_P y).
\]

Chứng minh cho meet dùng lập luận đối ngẫu.

### 9.2. Tính đơn điệu không đủ để thay bất đẳng thức bằng đẳng thức

Xét \(P=\mathcal P(\{a,b\})\) theo bao hàm, \(Q=\{0,1\}\) theo thứ tự \(0<1\). Đặt:

\[
f(A)=
\begin{cases}
1,&A=\{a,b\},\\
0,&A\ne\{a,b\}.
\end{cases}
\]

Hàm này đơn điệu. Tuy nhiên:

\[
f(\{a\})\vee_Q f(\{b\})=\max(0,0)=0,
\]

trong khi:

\[
f(\{a\}\vee_P\{b\})=f(\{a,b\})=1.
\]

Vì vậy nó không bảo toàn join.

Một hàm **bảo toàn join** nếu \(f(x\vee y)=f(x)\vee f(y)\); tương tự cho meet. Hàm bảo toàn cả hai phép toán nhị phân được gọi là **đồng cấu dàn**. Đây là điều kiện mạnh hơn tính đơn điệu.

Thực tế, chỉ cần bảo toàn join đã suy ra đơn điệu: nếu \(x\leq y\), thì \(x\vee y=y\), nên:

\[
f(x)\vee f(y)=f(y),
\]

suy ra \(f(x)\leq f(y)\). Bảo toàn meet cũng cho kết luận tương tự. Những phát biểu này nói về phép toán nhị phân; việc bảo toàn đáy, đỉnh hoặc hợp/giao vô hạn cần được nêu riêng nếu cần.

## 10. Kiểm tra hàm đơn điệu trên một tập hữu hạn

Nếu \(P\) hữu hạn và có bảng quan hệ thứ tự, cách trực tiếp là duyệt mọi cặp:

```text
isMonotone(P, leqP, leqQ, f):
    for x in P:
        for y in P:
            if leqP(x, y) and not leqQ(f(x), f(y)):
                return false, (x, y)
    return true
```

Cặp được trả về khi thất bại là một **phản ví dụ**: đầu vào có thứ tự nhưng ảnh không giữ thứ tự đó.

Nếu các giá trị \(f(x)\) được tính trước và mỗi phép tra quan hệ tốn \(O(1)\), kiểm tra cần \(O(|P|^2)\) phép so sánh. Chi phí tạo bảng thứ tự hoặc tính giá trị hàm phải được tính thêm nếu chưa có.

### 10.1. Chỉ kiểm tra các cạnh phủ khi nào là đủ?

Với tập có thứ tự **hữu hạn**, chỉ cần kiểm tra:

\[
x\prec y\Longrightarrow f(x)\leq_Q f(y),
\]

trong đó \(x\prec y\) nghĩa là \(y\) phủ \(x\).

Bởi vì mọi cặp \(x<_P y\) trong tập hữu hạn được nối bằng một chuỗi cạnh phủ:

\[
x=x_0\prec x_1\prec\cdots\prec x_k=y.
\]

Nếu mỗi cạnh giữ thứ tự, tính bắc cầu trong \(Q\) cho \(f(x)\leq_Q f(y)\). Trường hợp \(x=y\) tự đúng nhờ phản xạ.

Không được áp dụng máy móc cho tập vô hạn. Chẳng hạn trong \(\mathbb Q\) theo thứ tự thông thường, giữa hai số khác nhau luôn có một số khác, nên không có cạnh phủ. Kiểm tra tất cả cạnh phủ ở đó không kiểm tra được bất kỳ cặp khác nhau nào, trong khi các hàm không đơn điệu vẫn tồn tại.

## 11. Ứng dụng: hàm chuyển trạng thái trong phân tích chương trình

Một bộ phân tích có thể theo dõi tập các sự kiện **có thể đúng** ở một điểm chương trình. Miền trạng thái là \(\mathcal P(S)\), thứ tự là bao hàm.

Một lệnh loại bỏ các sự kiện trong tập cố định \(K\), sau đó sinh các sự kiện trong tập cố định \(G\), có hàm chuyển:

\[
F(X)=G\cup(X\setminus K).
\]

Hàm này đơn điệu. Nếu \(X\subseteq Y\), thì:

\[
X\setminus K\subseteq Y\setminus K,
\]

nên:

\[
G\cup(X\setminus K)\subseteq G\cup(Y\setminus K).
\]

Tính đơn điệu cho biết khi đầu vào chứa thêm các khả năng, bước chuyển không làm mất những khả năng đầu ra đã suy ra từ đầu vào nhỏ hơn.

Tuy nhiên, **đơn điệu chưa đủ để bảo đảm mô hình phân tích đúng với chương trình thực**. Tính đúng còn cần chứng minh rằng hàm chuyển mô tả an toàn ngữ nghĩa của lệnh. Đơn điệu là một thuộc tính cấu trúc giúp lập luận và lặp tính kết quả.

### 11.1. Minh họa bằng Java và tập bit

Với ba sự kiện \(a,b,c\), mã hóa một tập bằng ba bit. Thứ tự là quan hệ tập con trên bit, không phải phép so sánh số nguyên `<=`.

```java
public class MonotoneTransfer {
    private static final int ALL = 0b111;
    private static final int GEN = 0b100;
    private static final int KILL = 0b001;

    static boolean subsetOf(int x, int y) {
        return (x & y) == x;
    }

    static int transfer(int x) {
        return GEN | (x & ~KILL);
    }

    static boolean isMonotone() {
        for (int x = 0; x <= ALL; x++) {
            for (int y = 0; y <= ALL; y++) {
                if (subsetOf(x, y)
                        && !subsetOf(transfer(x), transfer(y))) {
                    return false;
                }
            }
        }
        return true;
    }

    public static void main(String[] args) {
        System.out.println(isMonotone()); // true
    }
}
```

Miền đầu vào của ví dụ là toàn bộ mask từ `0` đến `7`. Các phép toán ở đây giữ kết quả trong miền này. Dù `~KILL` có các bit cao bằng `1`, phép `x & ~KILL` chỉ có thể giữ lại những bit vốn nằm trong `x`.

Kiểm tra bằng duyệt hết thích hợp vì miền chỉ có tám phần tử. Với miền lớn hoặc vô hạn, chứng minh bằng định nghĩa có thể bao quát hơn nhiều so với lấy một số mẫu đầu vào.

## 12. Từ tính đơn điệu đến lặp điểm bất động

Cho hàm tự ánh xạ \(F:P\to P\). Phần tử \(p\in P\) là **điểm bất động** nếu:

\[
F(p)=p.
\]

Giả sử \(P\) hữu hạn, có phần tử đáy \(\bot\), và \(F\) đơn điệu. Xét dãy:

\[
x_0=\bot,\qquad x_{n+1}=F(x_n).
\]

### 12.1. Vì sao dãy không giảm?

Vì \(\bot\) nhỏ hơn hoặc bằng mọi phần tử:

\[
x_0=\bot\leq F(\bot)=x_1.
\]

Nếu \(x_n\leq x_{n+1}\), tính đơn điệu cho:

\[
x_{n+1}=F(x_n)\leq F(x_{n+1})=x_{n+2}.
\]

Theo quy nạp:

\[
x_0\leq x_1\leq x_2\leq\cdots.
\]

Chứng minh không cần \(F\) là hàm mở rộng trên toàn bộ \(P\). Đáy cung cấp bước khởi đầu, rồi tính đơn điệu duy trì chiều tăng trên chính dãy lặp này.

### 12.2. Vì sao dừng và kết quả là điểm bất động bé nhất?

Vì \(P\) hữu hạn, dãy không thể tăng nghiêm ngặt mãi. Có \(k\) sao cho \(x_k=x_{k+1}\). Khi đó:

\[
F(x_k)=x_{k+1}=x_k,
\]

nên \(x_k\) là điểm bất động.

Nếu \(p\) là điểm bất động bất kỳ, ta có \(x_0=\bot\leq p\). Giả sử \(x_n\leq p\), tính đơn điệu cho:

\[
x_{n+1}=F(x_n)\leq F(p)=p.
\]

Theo quy nạp, mọi \(x_n\leq p\), đặc biệt \(x_k\leq p\). Vì thế kết quả là **điểm bất động bé nhất**, không chỉ là một điểm bất động bất kỳ.

Số lần tăng nghiêm ngặt bị chặn bởi chiều cao của tập có thứ tự. Nếu chiều cao được định nghĩa là số phần tử lớn nhất trong một chuỗi, dãy có nhiều nhất \(h-1\) lần tăng nghiêm ngặt. Cần thêm lần tính tiếp theo để nhận biết hai giá trị liên tiếp đã bằng nhau.

### 12.3. Ví dụ tìm đỉnh đạt tới

Cho đồ thị có các cạnh \(a\to b\), \(b\to c\), tập đỉnh xuất phát là \(\{a\}\). Trên \(\mathcal P(\{a,b,c\})\), đặt:

\[
F(X)=\{a\}\cup\operatorname{succ}(X),
\]

trong đó \(\operatorname{succ}(X)\) gồm các đỉnh có cạnh đi tới từ một đỉnh trong \(X\).

Hàm lấy đỉnh kế tiếp là đơn điệu, hợp với tập cố định cũng đơn điệu, nên \(F\) đơn điệu. Bắt đầu từ đáy:

| Bước | Tập \(X_n\) |
|---|---|
| \(0\) | \(\varnothing\) |
| \(1\) | \(\{a\}\) |
| \(2\) | \(\{a,b\}\) |
| \(3\) | \(\{a,b,c\}\) |
| \(4\) | \(\{a,b,c\}\) |

Kết quả là tập các đỉnh đạt tới từ \(a\), tính cả \(a\). Chứng minh điểm bất động bé nhất giúp giải thích vì sao thuật toán không chỉ dừng mà còn không đưa thêm những đỉnh không cần thiết.

### 12.4. Giới hạn của lập luận

Tính đơn điệu một mình không bảo đảm lặp hội tụ từ đầu vào bất kỳ. Trên dàn tập con \(\mathcal P(\{a,b\})\), hàm hoán đổi tên \(a\) và \(b\) là đơn điệu. Nhưng bắt đầu tại \(\{a\}\), dãy lặp luân phiên \(\{a\},\{b\},\{a\},\ldots\), không ổn định.

Tính hữu hạn cũng có vai trò thiết yếu trong chứng minh dừng trên. Trên tập vô hạn, dãy tăng có thể kéo dài không có bước ổn định hữu hạn. Các định lý điểm bất động cho dàn đầy đủ cho kết quả rộng hơn về sự tồn tại, nhưng việc tìm điểm đó bằng lặp hữu hạn còn cần điều kiện bổ sung.

## 13. Quy trình chứng minh hoặc bác bỏ tính đơn điệu

Một cách làm có hệ thống là:

1. **Ghi rõ hai miền và hai thứ tự.** Đừng mặc định thứ tự số học khi phần tử là tập hợp hoặc cấu trúc khác.
2. **Lấy cặp tùy ý có thứ tự.** Giả sử \(x\leq_P y\).
3. **Khai triển định nghĩa hàm.** Với tập hợp, thường chọn một phần tử tùy ý của \(f(x)\); với vector, xét từng tọa độ.
4. **Suy ra quan hệ ở đầu ra.** Mục tiêu là \(f(x)\leq_Q f(y)\).
5. **Nếu muốn bác bỏ, tìm đúng một cặp vi phạm.** Cần \(x\leq_P y\) nhưng \(f(x)\nleq_Q f(y)\).

Một cặp đầu vào không so sánh được không thể tự nó là phản ví dụ cho tính đơn điệu, vì tiền đề của định nghĩa không thỏa.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần kiểm tra lại |
|---|---|
| Đơn điệu nghĩa là \(x\leq f(x)\) | Đây là tính mở rộng của một hàm tự ánh xạ, khác bảo toàn thứ tự giữa hai đầu vào |
| Đơn điệu phải đơn ánh | Hàm hằng vẫn đơn điệu |
| Hai đầu vào không so sánh được phải có hai ảnh không so sánh được | Tính đơn điệu không có yêu cầu này |
| Đơn điệu và đơn ánh đủ để khôi phục thứ tự | Cần thêm điều kiện phản ánh thứ tự |
| Có phép hiệu tập hợp thì không đơn điệu | \(A\mapsto A\setminus K\) đơn điệu khi \(K\) cố định |
| Hàm đơn điệu tự động bảo toàn join và meet | Chỉ bảo đảm các bất đẳng thức thích hợp; đẳng thức là điều kiện mạnh hơn |
| Kiểm tra cạnh phủ luôn đủ | Lập luận này dùng được cho tập hữu hạn; tập vô hạn có thể không có cạnh phủ |
| Hàm đơn điệu luôn lặp đến một giá trị ổn định | Cần xét điểm bắt đầu, cấu trúc miền và điều kiện dừng |

## 15. Bài tập tự kiểm tra

### Bài 1. Chứng minh một hàm đơn điệu

Với \(C\subseteq S\) cố định, chứng minh \(F(A)=A\cup C\) đơn điệu theo bao hàm.

**Lời giải:** Nếu \(A\subseteq B\), một phần tử của \(A\cup C\) hoặc thuộc \(A\), khi đó thuộc \(B\), hoặc thuộc \(C\). Trong cả hai trường hợp, nó thuộc \(B\cup C\). Do đó \(F(A)\subseteq F(B)\).

### Bài 2. Tìm phản ví dụ

Trên \(\mathbb Z\) theo thứ tự thông thường, hàm \(f(x)=x^2\) có đơn điệu không?

**Đáp án:** Không. Ta có \(-2\leq-1\), nhưng \(f(-2)=4>1=f(-1)\). Nếu thu hẹp miền thành các số nguyên không âm, hàm lại đơn điệu. Miền xác định là một phần của phát biểu.

### Bài 3. Hàm chỉ báo một phần tử

Cho \(s\in S\), đặt \(I_s(A)=1\) nếu \(s\in A\), ngược lại bằng \(0\). Miền đầu vào theo bao hàm, miền đầu ra theo \(0<1\). Hàm có đơn điệu không?

**Đáp án:** Có. Nếu \(A\subseteq B\) và \(s\in A\), thì \(s\in B\), nên giá trị \(1\) không thể giảm xuống \(0\). Nếu \(s\notin A\), đầu ra đầu tiên bằng \(0\), nhỏ hơn hoặc bằng cả hai giá trị có thể có ở đầu ra sau.

### Bài 4. Phản ánh thứ tự

Cho \(S=\{a,b,c\}\). Hàm \(A\mapsto|A|\) từ \(\mathcal P(S)\) sang \(\mathbb N\) có phản ánh thứ tự không?

**Đáp án:** Không. Với \(A=\{a\}\), \(B=\{b,c\}\), ta có \(|A|\leq|B|\), nhưng \(A\nsubseteq B\).

### Bài 5. Lặp từ đáy

Trên \(\mathcal P(\{a,b\})\), đặt \(F(X)=\{a\}\cup X\). Tìm dãy lặp từ \(\varnothing\) và điểm bất động bé nhất.

**Đáp án:** \(X_0=\varnothing\), \(X_1=\{a\}\), \(X_2=\{a\}\). Điểm bất động bé nhất là \(\{a\}\). Tập \(\{a,b\}\) cũng là điểm bất động, nhưng không bé nhất.

### Bài 6. Hợp thành hai hàm đảo thứ tự

Cho \(f:P\to Q\) và \(g:Q\to R\) đều đảo thứ tự. Chứng minh \(g\circ f\) đơn điệu.

**Lời giải:** Nếu \(x\leq_P y\), thì \(f(y)\leq_Q f(x)\). Áp dụng tính đảo thứ tự của \(g\), ta có \(g(f(x))\leq_R g(f(y))\), đúng với yêu cầu bảo toàn thứ tự.

## 16. Các mốc cần nắm

Hàm đơn điệu bảo toàn thứ tự: \(x\leq_P y\) kéo theo \(f(x)\leq_Q f(y)\). Khái niệm này phụ thuộc vào cả hai miền và hai thứ tự, cho phép các phần tử khác nhau hoặc không so sánh được có cùng ảnh.

Các hàm đơn điệu hợp thành được, mở rộng tự nhiên sang thứ tự tích và hỗ trợ lập luận về cận trên, cận dưới. Trên một miền hữu hạn có đáy, lặp một hàm đơn điệu từ đáy cho dãy không giảm và dừng tại điểm bất động bé nhất. Đây là cầu nối giữa định nghĩa thứ tự trừu tượng và các thuật toán suy diễn, đồ thị, phân tích chương trình trong khoa học máy tính.