# Điểm bất động và mô hình lặp để đạt trạng thái ổn định

Nhiều thuật toán không tính kết quả bằng một công thức duy nhất. Chúng bắt đầu từ một trạng thái, áp dụng quy tắc cập nhật, rồi tiếp tục cho đến khi không còn thay đổi. Duyệt các đỉnh có thể đến trong đồ thị, suy diễn sự kiện từ một tập luật và phân tích luồng dữ liệu của chương trình đều có dạng này.

Để lập luận về các thuật toán ấy, ta cần trả lời ba câu hỏi khác nhau: trạng thái ổn định có tồn tại không, phép lặp có đi tới nó không, và trạng thái đạt được có đúng là kết quả mong muốn không? Lý thuyết thứ tự và dàn cung cấp các điều kiện rõ ràng cho từng câu hỏi.

## 1. Điểm bất động là gì?

Cho một tập trạng thái $P$ và một hàm cập nhật

$$
f:P\longrightarrow P.
$$

Một phần tử $p\in P$ được gọi là **điểm bất động** của $f$ nếu

$$
f(p)=p.
$$

Áp dụng quy tắc cập nhật lên $p$ không tạo ra trạng thái mới. Tập tất cả điểm bất động được ký hiệu

$$
\operatorname{Fix}(f)=\{p\in P\mid f(p)=p\}.
$$

Ví dụ:

- Với $f(x)=x^2$ trên $\mathbb R$, các điểm bất động là $0$ và $1$ vì $x^2=x$ tương đương $x(x-1)=0$.
- Với $f(x)=x+1$ trên $\mathbb Z$, không có điểm bất động.
- Với $f(X)=X\cup\{a\}$ trên tập các tập con của một vũ trụ chứa $a$, các điểm bất động là những tập có chứa $a$.

Điểm bất động có thể không tồn tại, có một, hoặc có nhiều. Định nghĩa riêng lẻ chưa bảo đảm điều nào trong số đó.

### Điểm bất động nhỏ nhất và lớn nhất

Nếu $(P,\preceq)$ là một tập có thứ tự bộ phận, ta có thể so sánh các điểm bất động bằng chính quan hệ này.

- Điểm bất động **nhỏ nhất** là $\ell\in\operatorname{Fix}(f)$ thỏa $\ell\preceq p$ với mọi $p\in\operatorname{Fix}(f)$.
- Điểm bất động **lớn nhất** là $g\in\operatorname{Fix}(f)$ thỏa $p\preceq g$ với mọi $p\in\operatorname{Fix}(f)$.

Ta viết $\operatorname{lfp}(f)$ và $\operatorname{gfp}(f)$ khi các phần tử này tồn tại. Đây là nhỏ nhất và lớn nhất **trong tập điểm bất động**, không nhất thiết là phần tử đáy hoặc đỉnh của toàn bộ $P$.

Ví dụ, với $f(X)=X\cup\{a\}$ trên $\mathcal P(\{a,b\})$, điểm bất động nhỏ nhất là $\{a\}$, còn điểm bất động lớn nhất là $\{a,b\}$.

## 2. Mô hình lặp cơ bản

Chọn trạng thái ban đầu $x_0\in P$ rồi định nghĩa

$$
x_{n+1}=f(x_n),\qquad n=0,1,2,\ldots
$$

Dãy trạng thái là

$$
x_0,\ f(x_0),\ f(f(x_0)),\ \ldots
$$

Nếu tại một bước có $x_{k+1}=x_k$ thì $x_k$ là điểm bất động. Mọi bước tiếp theo đều giữ nguyên giá trị ấy.

```text
iterateUntilStable(f, initial):
    current = initial
    loop:
        next = f(current)
        if next == current:
            return current
        current = next
```

Mã giả này diễn tả đúng điều kiện dừng, nhưng **chưa có bảo đảm kết thúc**. Sự tồn tại của một điểm bất động cũng chưa bảo đảm vòng lặp từ một trạng thái tùy ý sẽ gặp nó.

Về mặt mô hình, $f$ là một hàm xác định: cùng đầu vào phải cho cùng đầu ra. Nếu phép cập nhật phụ thuộc dữ liệu bên ngoài đang thay đổi, thời gian hoặc ngẫu nhiên, cần đưa các yếu tố đó vào mô hình trước khi sử dụng lập luận về một hàm cố định.

## 3. Thứ tự biểu diễn mức thông tin

Trong nhiều bài toán, trạng thái là tập sự kiện đã biết. Khi ấy ta đặt

$$
X\preceq Y\quad\Longleftrightarrow\quad X\subseteq Y.
$$

Trạng thái lớn hơn chứa nhiều thông tin đã xác nhận hơn. Với một vũ trụ sự kiện $U$, không gian trạng thái là dàn lũy thừa $\mathcal P(U)$:

- Đáy $\bot=\varnothing$ biểu diễn chưa biết sự kiện nào.
- Đỉnh $\top=U$ chứa toàn bộ sự kiện có thể xét.
- Cận trên nhỏ nhất của một họ tập hợp là hợp của chúng.
- Cận dưới lớn nhất là giao của chúng.

Trong mô hình khác, trạng thái có thể biểu diễn các khả năng còn lại. Khi đó tăng thông tin có thể tương ứng với việc loại bớt khả năng, và người thiết kế có thể dùng thứ tự bao hàm ngược. Vì thế, phải ghi rõ quan hệ $\preceq$ trước khi dùng các từ “tăng”, “nhỏ nhất” hay “đáy”.

Lập luận về điểm bất động phụ thuộc vào thứ tự được chọn, không phụ thuộc cách trạng thái được in ra hoặc độ lớn số học của dữ liệu.

## 4. Tính đơn điệu và tính mở rộng

### 4.1. Hàm đơn điệu

Hàm $f:P\to P$ là **đơn điệu** nếu

$$
x\preceq y\quad\Longrightarrow\quad f(x)\preceq f(y).
$$

Nói cách khác, tăng đầu vào theo thứ tự đã chọn không làm đầu ra giảm theo thứ tự đó.

Với trạng thái là tập sự kiện, tính đơn điệu có nghĩa: bổ sung sự kiện đầu vào không làm mất một sự kiện mà quy tắc cập nhật trước đó đã suy ra.

### 4.2. Hàm có tính mở rộng

Ta gọi $f$ có **tính mở rộng** nếu

$$
\forall x\in P,\quad x\preceq f(x).
$$

Với quan hệ bao hàm, phép cập nhật giữ lại tất cả thông tin cũ và có thể bổ sung thông tin mới.

Hai tính chất có nội dung khác nhau:

| Tính chất | So sánh những gì? | Ý nghĩa |
|---|---|---|
| Đơn điệu | $f(x)$ với $f(y)$ khi $x\preceq y$ | Bảo toàn quan hệ giữa hai đầu vào |
| Mở rộng | $x$ với $f(x)$ | Một bước không làm trạng thái đi xuống |

Một hàm đơn điệu không nhất thiết mở rộng. Chẳng hạn, hàm hằng $f(X)=\varnothing$ trên một dàn lũy thừa là đơn điệu, nhưng không giữ lại các phần tử của một tập $X$ khác rỗng.

Ngược lại, tính mở rộng không tự bảo đảm đơn điệu. Trên $\mathcal P(\{a,b\})$, đặt

$$
f(\varnothing)=\{a\},\quad f(\{a\})=\{a\},\quad
f(\{b\})=\{b\},\quad f(\{a,b\})=\{a,b\}.
$$

Ta luôn có $X\subseteq f(X)$, nhưng $\varnothing\subseteq\{b\}$ trong khi $f(\varnothing)=\{a\}\nsubseteq\{b\}=f(\{b\})$.

Phân biệt hai tính chất này giúp xác định đúng giả thiết đang được dùng trong một chứng minh kết thúc hoặc chứng minh tính nhỏ nhất.

## 5. Vì sao bắt đầu từ đáy tạo ra một dãy tăng?

Giả sử $(P,\preceq)$ có phần tử đáy $\bot$ và $f$ đơn điệu. Đặt

$$
x_0=\bot,\qquad x_{n+1}=f(x_n).
$$

Do $\bot$ nhỏ hơn hoặc bằng mọi phần tử, ta có

$$
x_0=\bot\preceq f(\bot)=x_1.
$$

Nếu $x_n\preceq x_{n+1}$, tính đơn điệu cho

$$
x_{n+1}=f(x_n)\preceq f(x_{n+1})=x_{n+2}.
$$

Theo quy nạp,

$$
x_0\preceq x_1\preceq x_2\preceq\cdots.
$$

Điểm đáng chú ý là ta không cần giả sử $x\preceq f(x)$ với mọi $x$. Đáy cung cấp bất đẳng thức khởi đầu; tính đơn điệu truyền nó qua các bước.

Tổng quát hơn, nếu chọn $x_0$ thỏa $x_0\preceq f(x_0)$ thì cùng lập luận cho một dãy tăng từ $x_0$. Một trạng thái ban đầu tùy ý có thể không thỏa điều kiện này.

## 6. Hữu hạn chiều cao: kết thúc và đạt điểm bất động nhỏ nhất

### 6.1. Chiều cao hữu hạn

Một tập có thứ tự được gọi là có chiều cao hữu hạn nếu có một số nguyên $h$ chặn số bước tăng nghiêm ngặt trong mọi chuỗi:

$$
y_0\prec y_1\prec\cdots\prec y_k\quad\Longrightarrow\quad k\le h.
$$

Ở đây $h$ đếm số lần tăng nghiêm ngặt, không phải số phần tử trong chuỗi. Mọi tập hữu hạn đều có chiều cao hữu hạn, nhưng một tập vô hạn cũng có thể có chiều cao hữu hạn.

Nếu dãy lặp từ đáy chưa ổn định ở bước $n$, ta có $x_n\prec x_{n+1}$. Vì không thể có quá $h$ bước tăng nghiêm ngặt, sớm muộn sẽ có

$$
x_k=x_{k+1}=f(x_k).
$$

Do đó, phép lặp kết thúc tại một điểm bất động. Sau nhiều nhất $h$ lần cập nhật làm trạng thái tăng nghiêm ngặt, chỉ cần thêm một lần tính để phát hiện trạng thái không đổi.

### 6.2. Vì sao kết quả là nhỏ nhất?

Cho $p$ là một điểm bất động bất kỳ của $f$. Ta chứng minh $x_n\preceq p$ với mọi $n$:

- Ban đầu, $x_0=\bot\preceq p$.
- Nếu $x_n\preceq p$ thì
  $$
  x_{n+1}=f(x_n)\preceq f(p)=p.
  $$

Vì thế, khi dãy dừng tại $x_k$, ta có $x_k\preceq p$ với mọi điểm bất động $p$. Vậy

$$
x_k=\operatorname{lfp}(f).
$$

Lập luận tách thành hai phần độc lập: chiều cao hữu hạn cho **kết thúc**, còn bất biến $x_n\preceq p$ cho **tính nhỏ nhất**.

### 6.3. Chi phí theo chiều cao

Nếu một lần tính $f$ tốn $C_f$ thời gian và một lần kiểm tra bằng nhau tốn $C_{=}$, cách lặp trực tiếp có thời gian bị chặn bởi

$$
O\big((h+1)(C_f+C_{=})\big).
$$

Với $P=\mathcal P(U)$ và $|U|=N$, mỗi bước tăng nghiêm ngặt bổ sung ít nhất một phần tử, nên $h=N$. Không gian trạng thái có $2^N$ phần tử nhưng một chuỗi tăng chỉ có tối đa $N$ bước tăng nghiêm ngặt.

Điều này không có nghĩa mọi thuật toán xử lý tập con đều chạy trong thời gian tuyến tính theo $N$: chi phí tính $f$ và chi phí biểu diễn trạng thái vẫn phải được tính riêng.

### 6.4. Lặp từ đỉnh

Nếu $P$ có đỉnh $\top$ và $f$ đơn điệu, dãy bắt đầu từ $y_0=\top$ thỏa

$$
y_0\succeq y_1\succeq y_2\succeq\cdots.
$$

Nếu chiều cao hữu hạn, nó dừng tại $\operatorname{gfp}(f)$. Chứng minh đối ngẫu với trường hợp từ đáy.

Chọn đáy hay đỉnh phải xuất phát từ ngữ nghĩa kết quả cần tìm: tích lũy các sự kiện bắt buộc thường hướng tới điểm bất động nhỏ nhất; giữ lại các khả năng thỏa điều kiện có thể dẫn đến điểm bất động lớn nhất trong một mô hình phù hợp.

## 7. Ví dụ đầy đủ: tập đỉnh có thể đến trong đồ thị

Xét đồ thị có các cạnh có hướng

$$
s\to a,\quad s\to b,\quad a\to c,\quad b\to c,
\quad c\to d,\quad d\to b,
$$

và một đỉnh $z$ đứng riêng. Ta muốn tìm các đỉnh có thể đến từ $s$, cho phép đường đi độ dài $0$, nên $s$ cũng thuộc kết quả.

```mermaid
graph LR
    s --> a
    s --> b
    a --> c
    b --> c
    c --> d
    d --> b
    z
```

Đặt $V=\{s,a,b,c,d,z\}$. Với $R\subseteq V$, ký hiệu

$$
\operatorname{Post}(R)=\{v\in V\mid \exists u\in R:\ u\to v\}.
$$

Định nghĩa hàm cập nhật

$$
F(R)=R\cup\{s\}\cup\operatorname{Post}(R).
$$

### 7.1. Kiểm tra các tính chất

Không gian trạng thái $\mathcal P(V)$ có đáy $\varnothing$ và chiều cao $|V|=6$.

Hàm $F$ mở rộng vì $R\subseteq F(R)$.

Hàm $F$ cũng đơn điệu: nếu $R\subseteq S$ thì mọi đỉnh kề sau một đỉnh trong $R$ cũng kề sau một đỉnh trong $S$. Do đó $\operatorname{Post}(R)\subseteq\operatorname{Post}(S)$, suy ra $F(R)\subseteq F(S)$.

### 7.2. Các vòng lặp từ đáy

| $n$ | $R_n$ | Thông tin mới |
|---|---|---|
| $0$ | $\varnothing$ | Chưa có |
| $1$ | $\{s\}$ | Thêm đỉnh xuất phát |
| $2$ | $\{s,a,b\}$ | Đi thêm một cạnh từ $s$ |
| $3$ | $\{s,a,b,c\}$ | Phát hiện $c$ |
| $4$ | $\{s,a,b,c,d\}$ | Phát hiện $d$ |
| $5$ | $\{s,a,b,c,d\}$ | Không thay đổi |

Vì $R_5=R_4$, kết quả là

$$
R_* = \{s,a,b,c,d\}.
$$

Chu trình $b\to c\to d\to b$ không gây tăng vô hạn: sau khi cả ba đỉnh đã được thêm, đi qua chu trình không tạo thông tin mới.

### 7.3. Ổn định chưa đủ để chọn đúng kết quả

Tập $V$ cũng là điểm bất động của $F$. Nó chứa $s$ và đã đóng dưới việc đi theo cạnh, nhưng có cả $z$, một đỉnh không thể đến từ $s$.

Vì vậy, chỉ yêu cầu $F(R)=R$ chưa diễn tả đầy đủ bài toán tìm đúng tập đỉnh có thể đến. Ta cần **điểm bất động nhỏ nhất**.

Để thấy tính đúng đắn, đặt $T$ là tập các đỉnh có đường đi từ $s$:

1. $T$ chứa $s$ và đóng dưới cạnh đi ra, nên $F(T)=T$.
2. Mỗi $R_n$ chỉ chứa những đỉnh có thể đến, vì bước mới chỉ thêm $s$ hoặc đi thêm một cạnh từ đỉnh đã biết.
3. Bất kỳ điểm bất động nào của $F$ cũng phải chứa $s$ và mọi đỉnh có thể đến từ $s$, bằng quy nạp theo độ dài đường đi.

Do đó $R_*=T=\operatorname{lfp}(F)$. Định nghĩa hàm cập nhật, trạng thái khởi đầu và ý nghĩa “nhỏ nhất” phối hợp để xác định đúng kết quả.

## 8. Tăng tốc bằng danh sách công việc

Cách lặp đồng bộ ở trên tính lại $F$ trên toàn bộ trạng thái ở mỗi vòng. Trong bài toán đồ thị, ta có thể chỉ xử lý các đỉnh mới phát hiện.

```text
reachableFrom(graph, s):
    reached = {s}
    worklist = queue(s)

    while worklist is not empty:
        u = worklist.remove()
        for v in graph.outNeighbors(u):
            if v not in reached:
                reached.add(v)
                worklist.add(v)

    return reached
```

Ở đây có hai ý nghĩa khác nhau:

- `reached` là trạng thái kiến thức đã tích lũy.
- `worklist` chứa công việc còn phải xử lý để truyền kiến thức mới qua các cạnh.

Mỗi đỉnh được thêm vào `reached` và đưa vào hàng đợi nhiều nhất một lần. Khi một đỉnh được lấy ra, thuật toán xét mọi cạnh đi ra từ nó. Với biểu diễn danh sách kề, tổng thời gian là $O(|V|+|E|)$ và bộ nhớ phụ là $O(|V|)$ trên đồ thị hữu hạn.

Thuật toán không tạo ra đúng cùng một dãy tập theo từng bước như phép lặp đồng bộ, nhưng kết quả cuối vẫn là điểm bất động nhỏ nhất của $F$:

- Mọi đỉnh đã thêm đều có đường đi từ $s$.
- Khi hàng đợi rỗng, mọi đỉnh kề sau một đỉnh đã biết cũng đã biết.
- Trạng thái cuối chứa $s$ và đóng dưới cạnh đi ra, nên là một điểm bất động.

Trong các hệ thống truyền thông tin tổng quát, danh sách công việc phải đưa lại những thành phần có thể bị ảnh hưởng khi trạng thái thay đổi. Việc bỏ sót quan hệ phụ thuộc có thể khiến danh sách rỗng trong khi toàn bộ hệ chưa đạt điểm bất động.

## 9. Dàn đầy đủ bảo đảm tồn tại: định lý Knaster–Tarski

Một dàn đầy đủ $(L,\preceq)$ có cận dưới lớn nhất và cận trên nhỏ nhất cho mọi tập con, kể cả tập rỗng. Nó đặc biệt có đáy $\bot$ và đỉnh $\top$.

**Định lý Knaster–Tarski:** Nếu $L$ là dàn đầy đủ và $f:L\to L$ đơn điệu thì $f$ có điểm bất động nhỏ nhất và điểm bất động lớn nhất. Hơn nữa, tập các điểm bất động với thứ tự thừa hưởng cũng là một dàn đầy đủ.

Hai mô tả quan trọng là

$$
\operatorname{lfp}(f)
=\bigwedge\{x\in L\mid f(x)\preceq x\},
$$

và

$$
\operatorname{gfp}(f)
=\bigvee\{x\in L\mid x\preceq f(x)\}.
$$

Trong đó $\bigwedge$ là cận dưới lớn nhất, còn $\bigvee$ là cận trên nhỏ nhất tính trong $L$.

### 9.1. Ý tưởng chứng minh cho điểm bất động nhỏ nhất

Đặt

$$
B=\{x\in L\mid f(x)\preceq x\},\qquad a=\bigwedge B.
$$

Tập $B$ không rỗng vì $f(\top)\preceq\top$.

Với mọi $b\in B$, từ $a\preceq b$ và tính đơn điệu ta có

$$
f(a)\preceq f(b)\preceq b.
$$

Vậy $f(a)$ là một cận dưới của $B$, suy ra $f(a)\preceq a$.

Áp dụng tính đơn điệu lên bất đẳng thức này:

$$
f(f(a))\preceq f(a).
$$

Do đó $f(a)\in B$. Vì $a$ là cận dưới của $B$, ta có $a\preceq f(a)$. Kết hợp hai chiều bằng tính phản đối xứng:

$$
f(a)=a.
$$

Cuối cùng, mọi điểm bất động $p$ đều thuộc $B$, nên $a\preceq p$. Vì vậy $a$ là điểm bất động nhỏ nhất.

Định lý giải quyết vấn đề **tồn tại** trong không gian có thể vô hạn. Nó chưa nói rằng một chương trình lặp số hữu hạn bước sẽ tính được điểm bất động ấy.

## 10. Vì sao đơn điệu và tồn tại vẫn chưa đủ cho mọi phép lặp?

### 10.1. Bắt đầu tùy ý có thể tạo chu kỳ dù hàm đơn điệu

Xét $L=\mathcal P(\{a,b\})$ và hàm $f$ đổi tên $a$ thành $b$, $b$ thành $a$ trong mỗi tập:

$$
f(\varnothing)=\varnothing,\quad
f(\{a\})=\{b\},\quad
f(\{b\})=\{a\},\quad
f(\{a,b\})=\{a,b\}.
$$

Hàm này đơn điệu theo bao hàm: việc đổi tên bằng một song ánh bảo toàn quan hệ tập con. Nó có hai điểm bất động là $\varnothing$ và $\{a,b\}$.

Tuy nhiên, khởi đầu từ $\{a\}$ cho dãy

$$
\{a\},\ \{b\},\ \{a\},\ \{b\},\ldots
$$

Hai trạng thái trong chu kỳ không so sánh được. Vì vậy tính đơn điệu không ngăn chu kỳ trên các phần tử không so sánh được khi trạng thái ban đầu tùy ý.

Khởi đầu từ đáy $\varnothing$ thì dãy ổn định ngay. Đây là lý do giả thiết về trạng thái khởi đầu có vai trò thiết yếu trong định lý lặp hữu hạn.

### 10.2. Không đơn điệu có thể dao động ngay trên một chuỗi

Trên $\{0,1\}$ với $0\le1$, hàm $f(x)=1-x$ tạo dãy $0,1,0,1,\ldots$ từ đáy. Hàm này không đơn điệu và không có điểm bất động trong tập đang xét.

### 10.3. Dãy tăng có thể không ổn định sau hữu hạn bước

Trên dàn đầy đủ $[0,1]$ với thứ tự thông thường, xét

$$
f(x)=\frac{x+1}{2}.
$$

Hàm đơn điệu và có điểm bất động duy nhất là $1$. Từ $x_0=0$, ta có

$$
x_n=1-2^{-n}.
$$

Dãy tăng và hội tụ đến $1$, nhưng không có số tự nhiên hữu hạn $n$ nào cho $x_n=1$. Điều kiện dừng bằng đẳng thức chính xác không được bảo đảm thành công sau hữu hạn bước trong mô hình số thực.

Nếu dùng số dấu phẩy động, việc hai giá trị liên tiếp bằng nhau có thể là hệ quả của làm tròn. Nếu dùng ngưỡng sai số, đó là tiêu chí xấp xỉ cần được phân tích riêng; nó không tự chứng minh đã đạt điểm bất động chính xác.

## 11. Lặp vô hạn và tính liên tục theo thứ tự

Giả sử $L$ là dàn đầy đủ, $f$ đơn điệu và $x_n=f^n(\bot)$. Dãy tăng luôn có cận trên nhỏ nhất

$$
x_\omega=\bigvee_{n\ge0}x_n.
$$

Để khẳng định $x_\omega$ là điểm bất động bằng công thức quen thuộc, cần một điều kiện cho phép trao đổi $f$ với cận trên này. Một điều kiện đủ là $f$ bảo toàn cận trên của mọi dãy tăng đếm được:

$$
f\left(\bigvee_{n\ge0}y_n\right)
=\bigvee_{n\ge0}f(y_n)
\quad\text{khi }y_0\preceq y_1\preceq\cdots.
$$

Tính chất này thường được gọi là **liên tục theo chuỗi tăng đếm được** hoặc $\omega$-liên tục. Nó là tính chất theo thứ tự, không nên đồng nhất một cách tự động với liên tục của hàm số thực.

Khi điều kiện trên đúng,

$$
f(x_\omega)
=\bigvee_{n\ge0}f(x_n)
=\bigvee_{n\ge0}x_{n+1}
=x_\omega.
$$

Hơn nữa, bất biến $x_n\preceq p$ với mọi điểm bất động $p$ cho $x_\omega\preceq p$, nên

$$
\operatorname{lfp}(f)=\bigvee_{n\ge0}f^n(\bot).
$$

Công thức này vẫn là một mô tả toán học; nó không tự tạo ra một thuật toán kết thúc hữu hạn khi không gian có chiều cao vô hạn.

### Một ví dụ cho thấy tính đơn điệu chưa đủ cho công thức sau đếm được bước

Lấy $U=\mathbb N_0\cup\{\star\}$, trong đó $\star$ là một phần tử mới. Trên $\mathcal P(U)$, đặt

$$
F(X)=\{0\}\cup\{n+1\mid n\in X\cap\mathbb N_0\}\cup B(X),
$$

với

$$
B(X)=
\begin{cases}
\{\star\},&\text{nếu }\mathbb N_0\subseteq X,\\
\varnothing,&\text{nếu không.}
\end{cases}
$$

Hàm $F$ đơn điệu. Từ $X_0=\varnothing$, các bước hữu hạn cho

$$
X_1=\{0\},\quad X_2=\{0,1\},\quad\ldots,\quad
X_n=\{0,1,\ldots,n-1\}.
$$

Hợp của tất cả các trạng thái hữu hạn là $\mathbb N_0$. Nhưng

$$
F(\mathbb N_0)=\mathbb N_0\cup\{\star\}\ne\mathbb N_0.
$$

Do đó cận trên sau các bước hữu hạn chưa là điểm bất động. Định lý Knaster–Tarski vẫn áp dụng; điểm bất động nhỏ nhất ở đây là toàn bộ $U$. Ví dụ chỉ ra ranh giới giữa bảo đảm tồn tại điểm bất động và việc tìm nó bằng một kiểu lặp cụ thể.

## 12. Mô hình suy diễn bằng tập luật

Cho một vũ trụ sự kiện hữu hạn $U$, tập sự kiện ban đầu $I\subseteq U$ và các luật dạng

$$
\{p_1,\ldots,p_k\}\Rightarrow q.
$$

Một bước suy diễn được mô hình hóa bởi

$$
F(S)=S\cup I\cup
\{q\mid\text{có luật }\{p_1,\ldots,p_k\}\Rightarrow q
\text{ với }\{p_1,\ldots,p_k\}\subseteq S\}.
$$

Hàm này đơn điệu và mở rộng. Lặp từ $\varnothing$ sẽ dừng vì chỉ có hữu hạn sự kiện có thể thêm. Kết quả là tập nhỏ nhất chứa $I$ và đóng dưới tất cả luật.

Ví dụ:

$$
I=\{\text{hasAccount}\},
$$

với hai luật

$$
\{\text{hasAccount}\}\Rightarrow\text{canLogin},
$$

$$
\{\text{canLogin}\}\Rightarrow\text{canOpenDashboard}.
$$

Các vòng đồng bộ lần lượt thêm `hasAccount`, `canLogin`, `canOpenDashboard`, rồi ổn định.

Tuy nhiên, nếu một luật biểu diễn sai yêu cầu nghiệp vụ, thuật toán vẫn có thể hội tụ hoàn hảo đến một kết quả sai về ý nghĩa. Lý thuyết điểm bất động chứng minh tính chất của mô hình đã cho; để chứng minh chương trình đúng, cần chứng minh thêm rằng sự kiện ban đầu và các luật phản ánh đúng bài toán.

## 13. Những điều cần kiểm tra khi xây dựng phép lặp

| Câu hỏi | Vai trò trong lập luận |
|---|---|
| Trạng thái thuộc tập nào? | Xác định miền của hàm cập nhật và điều kiện bằng nhau |
| Quan hệ thứ tự có nghĩa gì? | Xác định hướng tích lũy hoặc thu hẹp thông tin |
| Hàm cập nhật có đơn điệu không? | Cho phép truyền bất đẳng thức qua các bước |
| Trạng thái đầu có tạo dãy tăng hoặc giảm không? | Ngăn việc mặc nhiên áp dụng định lý từ đáy cho khởi tạo tùy ý |
| Có chiều cao hữu hạn hoặc điều kiện kết thúc khác không? | Bảo đảm thực thi hữu hạn |
| Điểm bất động nào là kết quả mong muốn? | Phân biệt điểm bất động nhỏ nhất, lớn nhất và một nghiệm tùy ý |
| Các quy tắc có đúng ngữ nghĩa không? | Nối kết quả toán học với yêu cầu thực tế |

Khi cài đặt, còn cần bảo đảm phép kiểm tra thay đổi phản ánh **giá trị trạng thái**. Nếu `current` và `next` cùng trỏ đến một đối tượng bị sửa tại chỗ, so sánh tham chiếu hoặc so sánh đối tượng với chính nó có thể báo ổn định sai. Có thể dùng trạng thái bất biến, bản sao thích hợp, hoặc một cờ thay đổi được cập nhật chính xác.

Giới hạn số vòng lặp là một cơ chế kiểm soát tài nguyên. Chạm giới hạn chỉ cho biết thuật toán chưa chứng minh hoặc chưa quan sát thấy ổn định trong ngân sách ấy; nó không đủ để kết luận không có điểm bất động.

## 14. Bài tập tự kiểm tra

### Bài 1: Tìm tất cả điểm bất động

Trên $\mathcal P(\{a,b,c\})$, cho $f(X)=X\cup\{a,b\}$. Tìm tập điểm bất động, điểm bất động nhỏ nhất và lớn nhất.

**Lời giải:** Các điểm bất động là $\{a,b\}$ và $\{a,b,c\}$. Điểm bất động nhỏ nhất là $\{a,b\}$, lớn nhất là $\{a,b,c\}$. Từ đáy, chỉ một bước thay đổi đã đạt điểm bất động nhỏ nhất; cần một lần áp dụng tiếp để phát hiện không đổi.

### Bài 2: Lặp suy diễn

Cho $U=\{a,b,c,d\}$, $I=\{a\}$ và các luật $a\Rightarrow b$, $b\Rightarrow c$, $c\Rightarrow b$. Dùng mô hình $F$ ở mục 12, tính các vòng từ $\varnothing$.

**Lời giải:**

$$
\varnothing\to\{a\}\to\{a,b\}\to\{a,b,c\}\to\{a,b,c\}.
$$

Chu trình giữa $b$ và $c$ không làm lặp vô hạn vì chúng chỉ được bổ sung, không bị xóa rồi thêm lại. Sự kiện $d$ không được suy ra. Tập $U$ cũng đóng dưới luật nhưng không phải nghiệm nhỏ nhất cần tìm.

### Bài 3: Phân tích một khẳng định

“Một hàm đơn điệu trên một dàn hữu hạn luôn hội tụ từ mọi trạng thái ban đầu.” Khẳng định này đúng hay sai?

**Lời giải:** Sai. Hàm đổi tên $a$ và $b$ trên $\mathcal P(\{a,b\})$ ở mục 10 tạo chu kỳ từ $\{a\}$. Muốn áp dụng chứng minh dãy tăng, cần một trạng thái đầu như đáy hoặc một $x_0$ thỏa $x_0\preceq f(x_0)$.

### Bài 4: Chứng minh bất biến từ một khởi tạo khác đáy

Giả sử $f$ đơn điệu, $x_0\preceq f(x_0)$ và dãy từ $x_0$ dừng tại $q$. Chứng minh $q$ là điểm bất động nhỏ nhất trong số các điểm bất động $p$ thỏa $x_0\preceq p$.

**Lời giải:** Điều kiện dừng cho $f(q)=q$. Dãy tăng nên $x_0\preceq q$. Với mọi điểm bất động $p$ thỏa $x_0\preceq p$, quy nạp cho $x_n\preceq p$, vì $x_{n+1}=f(x_n)\preceq f(p)=p$. Tại bước dừng, $q\preceq p$, đúng như yêu cầu.

### Bài 5: Phân biệt hội tụ và kết thúc

Với $x_{n+1}=(x_n+1)/2$ và $x_0=0$, thuật toán dừng khi hai trạng thái liên tiếp bằng nhau có kết thúc sau hữu hạn bước trong số thực chính xác không?

**Lời giải:** Không. Công thức $x_n=1-2^{-n}$ cho $x_{n+1}-x_n=2^{-(n+1)}>0$ ở mọi bước hữu hạn. Dãy hội tụ đến điểm bất động $1$ nhưng không đạt nó ở một bước hữu hạn.

## 15. Cách sử dụng mô hình trong lập luận thuật toán

Một chứng minh tốt về thuật toán lặp cần nêu rõ trạng thái, thứ tự, hàm cập nhật và điểm bắt đầu. Sau đó chứng minh dãy đi đúng hướng, chỉ ra điều kiện khiến quá trình dừng hoặc có giới hạn, rồi xác định vì sao kết quả là điểm bất động mong muốn.

Trong không gian có đáy và chiều cao hữu hạn, tính đơn điệu cho một kết quả đặc biệt hữu ích: lặp từ đáy kết thúc tại điểm bất động nhỏ nhất. Trên dàn đầy đủ vô hạn, tính đơn điệu vẫn cho tồn tại điểm bất động qua định lý Knaster–Tarski, nhưng cách tính bằng lặp cần thêm phân tích về số bước và việc bảo toàn các cận trên. Giữ rõ các lớp lập luận ấy giúp tránh nhầm trạng thái không đổi với kết quả đúng, và tránh nhầm tồn tại toán học với khả năng tính xong sau hữu hạn bước.