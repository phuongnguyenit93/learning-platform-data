# Cách mô tả dãy bằng công thức và quy tắc truy hồi

Một dãy có thể được mô tả bằng cách tính trực tiếp số hạng từ chỉ số, hoặc bằng cách tạo số hạng mới từ những số hạng đã biết. Hai cách này phục vụ những mục đích khác nhau: công thức trực tiếp thuận tiện khi cần một số hạng riêng lẻ, còn truy hồi thường phản ánh tự nhiên một quá trình cập nhật hoặc một thuật toán.

Để dùng đúng cả hai, cần xác định miền chỉ số, điều kiện ban đầu, quy tắc tạo số hạng và cách chứng minh rằng hai mô tả thật sự cho cùng một dãy.

## 1. Dãy là một hàm có miền chỉ số

Trong bài, một dãy vô hạn bắt đầu từ $0$ là một hàm

$$
a:\mathbb N_0\longrightarrow S,
$$

với $\mathbb N_0=\{0,1,2,\ldots\}$ và $S$ là tập giá trị. Ta viết $a_n$ thay cho $a(n)$.

Nếu bắt đầu từ $1$, miền chỉ số là $\{1,2,3,\ldots\}$. Dãy hữu hạn có thể dùng miền $\{0,1,\ldots,N-1\}$ với $N$ số hạng.

Các số hạng có thứ tự và được phép lặp. Ví dụ:

$$
a_n=(-1)^n,\qquad n\ge0,
$$

cho dãy

$$
1,-1,1,-1,\ldots.
$$

Tập các giá trị chỉ là $\{1,-1\}$, nhưng tập ấy không giữ thông tin về thứ tự hay vị trí xuất hiện. Vì vậy dãy không đồng nhất với tập các số hạng của nó.

### Miền giá trị cũng cần được nói rõ

Dãy có thể nhận giá trị nguyên, thực, vectơ, tập hợp hoặc các trạng thái khác. Một công thức chỉ hợp lệ khi phép tính được xác định và kết quả thuộc miền giá trị đã chọn.

Ví dụ, $a_n=1/(n+1)$ xác định trên mọi $n\ge0$ với giá trị hữu tỉ, nhưng không phải một dãy giá trị nguyên.

## 2. Mô tả bằng công thức tường minh

Một công thức tường minh cho $a_n$ từ chỉ số $n$ mà không cần biết trước các số hạng khác.

Ví dụ:

$$
a_n=2n+1,\qquad n\ge0.
$$

Ta có:

| $n$ | $0$ | $1$ | $2$ | $3$ | $4$ |
|---|---|---|---|---|---|
| $a_n$ | $1$ | $3$ | $5$ | $7$ | $9$ |

Muốn tìm $a_{100}$, thay trực tiếp $n=100$:

$$
a_{100}=201.
$$

Một số ví dụ khác:

$$
b_n=3\cdot2^n,\qquad n\ge0,
$$

$$
c_n=n^2,\qquad n\ge0,
$$

$$
d_n=\frac1{n+1},\qquad n\ge0.
$$

Công thức tường minh không nhất thiết chỉ gồm vài phép toán đơn giản. Một mô tả trực tiếp theo $n$ vẫn có thể chứa lũy thừa, tổng hoặc những hàm cần chi phí tính đáng kể. Không nên suy ra “thời gian hằng số” chỉ từ việc không viết các số hạng trước đó.

## 3. Mô tả bằng truy hồi

Một mô tả truy hồi gồm:

1. Các giá trị ban đầu.
2. Quy tắc tạo những số hạng tiếp theo từ các số hạng đã biết.
3. Phạm vi chỉ số mà quy tắc được áp dụng.

Ví dụ:

$$
a_0=1,\qquad a_{n+1}=a_n+2\quad(n\ge0).
$$

Từ $a_0$, lần lượt có:

$$
a_1=1+2=3,
$$

$$
a_2=3+2=5,
$$

$$
a_3=5+2=7.
$$

Đây là cùng dãy với công thức $a_n=2n+1$.

### Truy hồi mô tả sự thay đổi

Công thức tường minh nói số hạng tại vị trí $n$ bằng bao nhiêu. Truy hồi nói từ một trạng thái đã biết cần làm gì để có trạng thái tiếp theo.

Với nhiều bài toán tính toán, quy tắc cập nhật xuất hiện trước một công thức trực tiếp: số lượng sau một vòng, trạng thái sau một bước hoặc chi phí bài toán con được xác định từ những bước trước.

## 4. Điều kiện ban đầu quyết định dãy cụ thể

Quy tắc

$$
a_{n+1}=a_n+2
$$

chưa xác định một dãy duy nhất. Mỗi lựa chọn $a_0$ cho một dãy khác:

- $a_0=1$ cho $1,3,5,7,\ldots$.
- $a_0=0$ cho $0,2,4,6,\ldots$.
- $a_0=-3$ cho $-3,-1,1,3,\ldots$.

Với truy hồi bậc hai quen thuộc:

$$
a_{n+2}=a_{n+1}+a_n\quad(n\ge0),
$$

cần hai giá trị ban đầu để tiến hành cập nhật theo quy tắc ấy.

Ví dụ, dãy Fibonacci được xác định bởi

$$
F_0=0,\qquad F_1=1,
$$

$$
F_{n+2}=F_{n+1}+F_n\quad(n\ge0).
$$

Các số hạng đầu là

$$
0,1,1,2,3,5,8,13,\ldots.
$$

Nếu thay hai giá trị đầu bằng $1,1$, cùng quy tắc lại cho $1,1,2,3,5,8,\ldots$. Chúng liên hệ với nhau nhưng không phải cùng một dãy nếu giữ nguyên chỉ số.

## 5. Vì sao truy hồi tiến xác định duy nhất một dãy?

Giả sử $S$ là tập giá trị và có một hàm cập nhật xác định với mọi đầu vào cần dùng:

$$
\Phi:\mathbb N_0\times S\to S.
$$

Với $a_0=A$, đặt

$$
a_{n+1}=\Phi(n,a_n).
$$

Ta có thể lần lượt xác định $a_1,a_2,\ldots$, nên các số hạng tồn tại.

Để chứng minh duy nhất, giả sử hai dãy $(a_n)$ và $(b_n)$ cùng thỏa điều kiện đầu và cùng quy tắc:

- Ban đầu, $a_0=b_0=A$.
- Nếu $a_n=b_n$, thì
  $$
  a_{n+1}=\Phi(n,a_n)=\Phi(n,b_n)=b_{n+1}.
  $$

Theo quy nạp, hai dãy bằng nhau tại mọi chỉ số.

### Tổng quát cho truy hồi bậc $k$

Nếu

$$
a_{n+k}=\Phi(n,a_n,a_{n+1},\ldots,a_{n+k-1})
$$

là một quy tắc xác định luôn cho giá trị hợp lệ, thì $k$ giá trị ban đầu $a_0,\ldots,a_{k-1}$ xác định duy nhất dãy theo cách tiến này.

Điểm quan trọng là không chỉ đếm số điều kiện đầu. Quy tắc phải cho phép tính số hạng mới từ những dữ liệu đã biết và phải được xác định trên quá trình tạo dãy.

## 6. Một quan hệ giữa các số hạng chưa chắc là một định nghĩa đầy đủ

### 6.1. Quy tắc có thể không xác định được

Nếu đặt

$$
a_0=0,\qquad a_{n+1}=\frac1{a_n},
$$

trong số thực, không thể tạo $a_1$ vì phải chia cho $0$. Việc viết được một phương trình truy hồi không bảo đảm dãy tồn tại.

### 6.2. Quy tắc có thể cho nhiều lựa chọn

Nếu chỉ yêu cầu

$$
a_0=1,\qquad a_{n+1}^2=a_n^2,
$$

thì mỗi số hạng tiếp theo có thể là $1$ hoặc $-1$. Có nhiều dãy cùng thỏa quan hệ này.

Muốn một dãy duy nhất, cần thêm quy tắc chọn dấu hoặc một công thức cập nhật xác định.

### 6.3. Phạm vi áp dụng có thể xung đột điều kiện đầu

Với Fibonacci, quy tắc $F_n=F_{n-1}+F_{n-2}$ thường được áp dụng cho $n\ge2$. Nếu ghi $n\ge0$ mà không định nghĩa chỉ số âm, biểu thức chưa hợp lệ ở các chỉ số đầu.

Một mô tả chính xác phải ghi cả điều kiện đầu lẫn miền áp dụng của truy hồi.

## 7. Các kiểu truy hồi thường gặp

### 7.1. Phụ thuộc số hạng ngay trước

$$
a_0=3,\qquad a_{n+1}=2a_n+1.
$$

Các số hạng đầu:

$$
3,7,15,31,63,\ldots.
$$

### 7.2. Phụ thuộc nhiều số hạng trước

Fibonacci dùng hai số hạng trước. Những quy tắc khác có thể cần ba hoặc nhiều số hạng, nên trạng thái tính toán phải giữ đủ thông tin quá khứ cần thiết.

### 7.3. Phụ thuộc cả chỉ số

$$
t_0=0,\qquad t_{n+1}=t_n+(n+1).
$$

Số tăng thêm không cố định mà phụ thuộc $n$. Các số hạng là

$$
0,1,3,6,10,15,\ldots.
$$

### 7.4. Truy hồi phi tuyến

$$
u_0=0,\qquad u_{n+1}=u_n^2+1.
$$

Các số hạng đầu là

$$
0,1,2,5,26,\ldots.
$$

Bình phương tạo ra một quy tắc phi tuyến. Truy hồi không chỉ giới hạn ở việc cộng hoặc nhân với các hằng số.

### 7.5. Phụ thuộc một chỉ số nhỏ hơn nhưng không liền trước

Đặt

$$
B(0)=0,\qquad B(n)=1+B(\lfloor n/2\rfloor)\quad(n\ge1).
$$

Quy tắc đếm số lần chia nguyên liên tiếp cho $2$ để đưa một số dương về $0$. Vì $\lfloor n/2\rfloor<n$ với $n\ge1$, mỗi lần truy về một chỉ số nhỏ hơn.

Với $n>0$:

$$
B(n)=\lfloor\log_2 n\rfloor+1.
$$

Đó cũng là số bit của biểu diễn nhị phân chuẩn của số dương $n$. Giá trị $B(0)=0$ ở đây là quy ước đếm số bước, không phải số chữ số trong cách viết `0`.

Ví dụ này cho thấy một truy hồi có thể dựa trên thứ tự giảm của chỉ số, thay vì chỉ dựa trên một số lượng cố định các số hạng liền trước.

## 8. Từ công thức tường minh sang truy hồi bằng sai phân

Giả sử biết

$$
a_n=f(n).
$$

Nếu làm việc trong một miền có phép trừ phù hợp, ta có thể tính sai phân

$$
a_{n+1}-a_n=f(n+1)-f(n).
$$

Từ đó xây dựng quy tắc cập nhật cùng giá trị ban đầu $a_0=f(0)$.

### Ví dụ: dãy bình phương

Với $a_n=n^2$:

$$
a_{n+1}-a_n=(n+1)^2-n^2=2n+1.
$$

Do đó có mô tả tương đương:

$$
a_0=0,\qquad a_{n+1}=a_n+2n+1\quad(n\ge0).
$$

Các bước đầu:

$$
0\xrightarrow{+1}1\xrightarrow{+3}4\xrightarrow{+5}9\xrightarrow{+7}16.
$$

Điều kiện đầu phải được đưa vào cùng quy tắc. Chỉ công thức sai phân chưa phân biệt được $n^2$ với $n^2+C$.

### Ví dụ: nhân theo tỉ lệ

Nếu $a_n=3\cdot2^n$, ta có

$$
a_{n+1}=2a_n,\qquad a_0=3.
$$

Trong trường hợp này, quy tắc dùng phép nhân thay vì sai phân cộng là cách mô tả gọn hơn.

## 9. Từ truy hồi sang công thức: khai triển và chứng minh

Xét

$$
a_0=3,\qquad a_{n+1}=2a_n+1.
$$

Một vài bước khai triển:

$$
a_1=2\cdot3+1,
$$

$$
a_2=2(2\cdot3+1)+1=2^2\cdot3+2+1,
$$

$$
a_3=2^3\cdot3+2^2+2+1.
$$

Có thể nhận ra công thức

$$
a_n=4\cdot2^n-1.
$$

Một cách suy ra gọn là đổi biến:

$$
b_n=a_n+1.
$$

Khi đó

$$
b_{n+1}=a_{n+1}+1=2a_n+2=2b_n,
$$

và $b_0=4$. Suy ra $b_n=4\cdot2^n$, nên $a_n=4\cdot2^n-1$.

### Chứng minh bằng quy nạp

Cơ sở $n=0$:

$$
4\cdot2^0-1=3=a_0.
$$

Giả sử $a_n=4\cdot2^n-1$. Khi ấy:

$$
a_{n+1}=2a_n+1
=2(4\cdot2^n-1)+1
=4\cdot2^{n+1}-1.
$$

Vậy công thức đúng với mọi $n\ge0$.

Việc nhận mẫu từ một vài số hạng giúp đề xuất công thức. Bước quy nạp mới là phần chứng minh cho mọi chỉ số.

## 10. Kiểm tra một công thức bằng điều kiện đầu và truy hồi

Để chứng minh một công thức $c_n$ mô tả dãy đã cho, có thể kiểm tra:

1. $c_n$ thỏa tất cả điều kiện đầu.
2. $c_n$ thỏa quy tắc truy hồi trên toàn bộ miền áp dụng.
3. Quy tắc và điều kiện đầu xác định duy nhất dãy.

Khi ấy $(c_n)$ phải là chính dãy đang xét.

### Ví dụ: tổng tích lũy các số tự nhiên

Cho

$$
t_0=0,\qquad t_{n+1}=t_n+(n+1).
$$

Đề xuất

$$
c_n=\frac{n(n+1)}2.
$$

Điều kiện đầu: $c_0=0$.

Kiểm tra truy hồi:

$$
\begin{aligned}
c_n+(n+1)
&=\frac{n(n+1)}2+(n+1)\\
&=\frac{(n+1)(n+2)}2\\
&=c_{n+1}.
\end{aligned}
$$

Vậy $t_n=n(n+1)/2$.

### Chỉ khớp điều kiện đầu là chưa đủ

Với dãy $a_0=3,a_{n+1}=2a_n+1$, công thức sai $c_n=3\cdot2^n$ vẫn khớp $c_0=3$.

Nhưng

$$
c_{n+1}=3\cdot2^{n+1}
$$

khác

$$
2c_n+1=3\cdot2^{n+1}+1.
$$

Do đó công thức không thỏa truy hồi. Hai phần kiểm tra có vai trò riêng và đều cần thiết.

## 11. Không thể suy ra duy nhất quy luật từ một đoạn hữu hạn

Bốn số đầu

$$
1,3,5,7
$$

gợi ý công thức $a_n=2n+1$ với $n\ge0$. Nhưng dãy

$$
b_n=2n+1+n(n-1)(n-2)(n-3)
$$

cũng có đúng bốn số đầu ấy, vì tích thêm vào bằng $0$ tại $n=0,1,2,3$.

Tại $n=4$:

$$
a_4=9,
$$

$$
b_4=9+4\cdot3\cdot2\cdot1=33.
$$

Vậy một đoạn đầu hữu hạn không xác định duy nhất một dãy vô hạn nếu chưa hạn chế lớp quy luật được phép dùng.

Trong bài toán tìm quy luật, cần phân biệt:

- Giả thuyết hợp lý về mẫu dữ liệu.
- Định nghĩa chính thức của dãy.
- Chứng minh một công thức đúng với định nghĩa ấy.

Nếu đề bài đã nói dãy là một cấp số cộng, giả thiết đó thu hẹp lớp mô hình. Nếu chỉ đưa vài số rồi yêu cầu đoán, nhiều cách tiếp tục có thể cùng phù hợp.

## 12. Chuyển chỉ số bắt đầu từ $0$ sang $1$

Giả sử

$$
a_n=2n+1,\qquad n\ge0.
$$

Muốn mô tả cùng thứ tự giá trị nhưng bắt đầu từ chỉ số $1$, đặt

$$
b_n=a_{n-1},\qquad n\ge1.
$$

Khi đó

$$
b_n=2(n-1)+1=2n-1.
$$

Hai cách ghi:

$$
a_0=1,\ a_1=3,\ a_2=5,\ldots,
$$

$$
b_1=1,\ b_2=3,\ b_3=5,\ldots.
$$

Truy hồi tương ứng là

$$
b_1=1,\qquad b_{n+1}=b_n+2\quad(n\ge1).
$$

Không thể chỉ đổi nhãn số hạng đầu rồi giữ nguyên mọi công thức theo $n$. Khi đổi chỉ số, cần đổi cả công thức, điều kiện đầu và miền áp dụng.

Với dãy hữu hạn có $N$ số hạng đánh số từ $0$, các chỉ số là $0$ đến $N-1$. Quy tắc tính $a_{n+1}$ từ $a_n$ chỉ cần áp dụng cho $0\le n<N-1$.

## 13. Tính số hạng bằng lặp

Với truy hồi bậc nhất

$$
a_0=A,\qquad a_{n+1}=\Phi(n,a_n),
$$

có thể tìm số hạng thứ $n$ như sau:

```text
nthTerm(n, initial, next):
    require n >= 0
    current = initial

    for i from 0 to n - 1:
        current = next(i, current)

    return current
```

Bất biến: trước vòng lặp tại chỉ số $i$, `current` bằng $a_i$. Sau cập nhật, nó bằng $a_{i+1}$.

Nếu $n=0$, không có vòng lặp và kết quả là điều kiện đầu. Nếu cần $a_n$, có đúng $n$ lần cập nhật từ $a_0$, không phải $n+1$ lần.

### Sinh $N$ số hạng đầu

Cần phân biệt yêu cầu tìm $a_N$ với yêu cầu trả $N$ số hạng đầu. Nếu bắt đầu từ $0$, $N$ số hạng đầu là

$$
a_0,a_1,\ldots,a_{N-1}.
$$

Với $N=0$, kết quả là dãy rỗng. Với $N=1$, chỉ cần điều kiện đầu và không cần áp dụng truy hồi.

Các trường hợp biên này là nguồn thường gặp của lỗi lệch một đơn vị trong vòng lặp.

## 14. Truy hồi toán học không bắt buộc cài đặt bằng hàm đệ quy

Công thức Fibonacci gợi ý một hàm gọi lại chính nó:

```text
fib(n):
    if n == 0: return 0
    if n == 1: return 1
    return fib(n - 1) + fib(n - 2)
```

Cách viết trực tiếp này tính lặp nhiều bài toán con. Ví dụ `fib(n - 2)` xuất hiện cả trong nhánh đầu lẫn nhánh sau, và sự lặp tiếp tục ở những mức thấp hơn. Số lời gọi tăng theo hàm mũ.

Có thể giữ hai số hạng gần nhất và tính theo vòng lặp:

```java
import java.math.BigInteger;

static BigInteger fibonacci(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }

    BigInteger a = BigInteger.ZERO;
    BigInteger b = BigInteger.ONE;

    for (int i = 0; i < n; i++) {
        BigInteger next = a.add(b);
        a = b;
        b = next;
    }

    return a;
}
```

Trước vòng lặp thứ $i$, bất biến là

$$
a=F_i,\qquad b=F_{i+1}.
$$

Sau cập nhật, cặp trở thành $(F_{i+1},F_{i+2})$. Sau $n$ vòng, trả $a=F_n$.

Cách này thực hiện $O(n)$ phép cộng và chỉ giữ một số lượng cố định các số nguyên. Không nên gọi đó là bộ nhớ hằng số theo bit: giá trị Fibonacci tăng và số bit của các số đang giữ cũng tăng.

Dùng `BigInteger` giữ phép tính đúng trên số nguyên không bị giới hạn bởi miền `int`. Chẳng hạn $F_{47}=2971215073$ đã vượt giá trị dương lớn nhất của `int`, dù quy tắc toán học vẫn hoàn toàn hợp lệ.

## 15. So sánh hai cách mô tả khi phân tích thuật toán

| Khía cạnh | Công thức tường minh | Quy tắc truy hồi |
|---|---|---|
| Dữ liệu được nêu | Chỉ số và công thức cho số hạng | Điều kiện đầu và quy tắc cập nhật |
| Cách hiểu tự nhiên | Giá trị tại một vị trí | Quá trình tạo ra các giá trị |
| Tính một số hạng riêng | Có thể thuận tiện nếu công thức dễ tính | Có thể cần tính các trạng thái trước hoặc dùng thuật toán khác |
| Sinh liên tiếp nhiều số hạng | Có thể tính lại những phần chung | Thường tận dụng trạng thái đã có |
| Chứng minh tương đương | Kiểm tra điều kiện đầu và truy hồi hoặc biến đổi đại số | Dùng tính duy nhất và quy nạp |
| Chi phí | Phụ thuộc các phép toán thật sự trong công thức | Phụ thuộc thuật toán thực hiện và số trạng thái được tính |

Một công thức có lũy thừa lớn không tự có chi phí cố định. Một truy hồi cũng không tự bắt buộc phải dùng cách đệ quy chậm. Cần phân tích số bước, độ lớn số và dữ liệu trung gian của thuật toán cụ thể.

Công thức tường minh và truy hồi nên được xem là hai cách mô tả cùng một đối tượng khi đã chứng minh được chúng khớp nhau, thay vì hai loại dãy tách biệt hoàn toàn.

## 16. Các lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Không ghi chỉ số bắt đầu | Nêu rõ $n\ge0$, $n\ge1$ hoặc miền hữu hạn. |
| Chỉ đưa truy hồi mà thiếu điều kiện đầu | Bổ sung đủ thông tin để xác định dãy cụ thể. |
| Đếm đủ điều kiện đầu nhưng bỏ qua miền xác định của phép tính | Kiểm tra mọi bước cập nhật đều có nghĩa và thuộc tập giá trị. |
| Khớp vài số hạng rồi coi công thức đã được chứng minh | Dùng quy nạp hoặc kiểm tra điều kiện đầu và truy hồi trên mọi chỉ số. |
| Đổi từ chỉ số $0$ sang $1$ mà giữ nguyên công thức | Thực hiện phép thay chỉ số đầy đủ. |
| Muốn $N$ số hạng nhưng tính đến $a_N$ khi bắt đầu từ $0$ | $N$ số hạng đầu kết thúc tại $a_{N-1}$. |
| Đồng nhất truy hồi với hàm đệ quy trong mã | Có thể dùng vòng lặp, lưu kết quả hoặc phương pháp khác. |
| Coi mọi phép toán trên số lớn là hằng thời gian | Tính thêm chi phí theo độ dài biểu diễn khi cần. |

## 17. Bài tập tự kiểm tra

### Bài 1: Chuyển sang truy hồi

Cho $a_n=5n-2$ với $n\ge0$. Hãy viết điều kiện đầu và truy hồi bậc nhất.

**Lời giải:**

$$
a_0=-2,\qquad a_{n+1}=a_n+5\quad(n\ge0).
$$

### Bài 2: Tìm công thức và chứng minh

Cho $b_0=4$, $b_{n+1}=b_n+3$. Tìm công thức tường minh.

**Lời giải:** $b_n=4+3n$. Cơ sở $n=0$ đúng. Nếu đúng tại $n$ thì $b_{n+1}=4+3n+3=4+3(n+1)$, nên đúng với mọi $n\ge0$.

### Bài 3: Kiểm tra điều kiện đầu

Quy tắc $c_{n+2}=c_{n+1}+c_n$ với chỉ $c_0=1$ có xác định duy nhất dãy không?

**Lời giải:** Không. Chưa biết $c_1$. Chọn $c_1=0$ hoặc $c_1=1$ cho hai dãy khác nhau cùng thỏa thông tin đã nêu.

### Bài 4: Tính một truy hồi phụ thuộc chỉ số

Cho $t_0=0$, $t_{n+1}=t_n+2n+1$. Tính $t_1,t_2,t_3,t_4$ và nêu công thức.

**Lời giải:** Các giá trị là $1,4,9,16$. Công thức là $t_n=n^2$, có thể kiểm tra bằng sai phân $(n+1)^2-n^2=2n+1$ và điều kiện đầu.

### Bài 5: Đổi chỉ số

Dãy $a_n=3n+2$ bắt đầu từ $n=0$. Đặt $b_n=a_{n-1}$ với $n\ge1$. Tìm $b_n$.

**Lời giải:**

$$
b_n=3(n-1)+2=3n-1.
$$

Số hạng đầu $b_1=2$ khớp với $a_0$.

### Bài 6: Phân biệt yêu cầu số lượng

Một dãy bắt đầu tại $a_0$. Muốn trả $6$ số hạng đầu cần những chỉ số nào? Muốn tính $a_6$ bằng truy hồi bậc nhất từ $a_0$ cần bao nhiêu lần cập nhật?

**Lời giải:** Sáu số hạng đầu có chỉ số $0$ đến $5$. Để đạt $a_6$ từ $a_0$ cần sáu lần cập nhật.

### Bài 7: Bác bỏ việc suy ra duy nhất từ dữ liệu

Hai công thức $a_n=2n+1$ và $b_n=2n+1+n(n-1)(n-2)(n-3)$ có cùng bốn số hạng đầu khi bắt đầu từ $0$. Chúng có xác định cùng dãy không?

**Lời giải:** Không. Tại $n=4$, hai giá trị là $9$ và $33$. Khớp đoạn đầu chưa đủ chứng minh bằng nhau với mọi chỉ số.

## 18. Cách chọn và kiểm chứng một mô tả dãy

Trước hết ghi rõ tập chỉ số và tập giá trị. Nếu dùng công thức tường minh, kiểm tra miền xác định và cách gắn chỉ số với số hạng đầu. Nếu dùng truy hồi, nêu điều kiện đầu, phạm vi áp dụng và lý do mỗi bước tạo được duy nhất một giá trị tiếp theo.

Khi có hai mô tả, hãy chứng minh chúng khớp bằng điều kiện đầu và quy tắc truy hồi hoặc bằng quy nạp. Khi chuyển sang thuật toán, tiếp tục xác định số lần cập nhật, thông tin cần lưu và độ lớn của các số. Những bước ấy nối định nghĩa toán học với một cách tính có thể kiểm tra tính đúng đắn một cách rõ ràng.