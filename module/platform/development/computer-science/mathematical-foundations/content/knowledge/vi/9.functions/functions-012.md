# Phân biệt một hàm toán học với chương trình tính hàm đó

Hàm toán học mô tả đầu vào nào tương ứng với đầu ra nào. Chương trình mô tả một quá trình thực hiện: đọc biểu diễn đầu vào, chạy các lệnh, dùng tài nguyên và có thể tạo kết quả hoặc không kết thúc.

Hai chương trình khác nhau có thể tính cùng một hàm. Một chương trình có tên là “hàm” trong ngôn ngữ lập trình cũng có thể đọc trạng thái ngoài, thay đổi dữ liệu hoặc chạy mãi, nên chưa chắc trực tiếp là một hàm toán học toàn phần trên các tham số được viết ra.

Phân biệt hai mức này giúp viết đặc tả chính xác, chứng minh tính đúng đắn và phân tích chi phí mà không nhầm giá trị kết quả với thời gian tính kết quả.

## 1. Hàm toán học là một quy tắc tương ứng

Một hàm toàn phần:

$$
f:A\to B
$$

gán cho mỗi $x\in A$ đúng một giá trị $f(x)\in B$.

Có thể mô tả hàm bằng đồ thị:

$$
F=\{(x,f(x))\mid x\in A\}\subseteq A\times B,
$$

với điều kiện:

$$
\forall x\in A\;\exists!y\in B:\quad(x,y)\in F.
$$

Định nghĩa này nói về sự tương ứng, chưa quy định:

- Dùng công thức, bảng tra hay vòng lặp nào.
- Cần bao nhiêu bước để tìm đầu ra.
- Dùng bao nhiêu bộ nhớ.
- Có chương trình tổng quát nào tính được mọi giá trị hay không.

Ví dụ:

$$
f:\mathbb N\to\mathbb N,
\qquad
f(n)=\frac{n(n+1)}2,
$$

với $\mathbb N=\{0,1,2,\ldots\}$, xác định rõ một giá trị cho mỗi $n$. Nó chưa chọn một cài đặt duy nhất.

## 2. Chương trình là một quá trình thực hiện

Một chương trình bao gồm những thao tác như:

- Gán giá trị cho biến.
- Rẽ nhánh theo điều kiện.
- Lặp hoặc gọi đệ quy.
- Đọc và ghi dữ liệu.
- Trả kết quả hoặc phát sinh một hành vi khác đã được mô hình hóa.

Để nói chương trình $C$ tính hàm $f$, cần nối hành vi của $C$ với sự tương ứng của $f$.

Trong mô hình đơn giản với biểu diễn đầu vào và đầu ra chính xác, yêu cầu là:

$$
\forall x\in A:\quad
C\text{ kết thúc trên }x
\text{ và trả }f(x).
$$

Đó là yêu cầu đúng toàn phần trên miền $A$.

Nếu chỉ biết “khi $C$ kết thúc thì nó trả $f(x)$”, ta mới có bảo đảm đúng bộ phận. Có thể còn đầu vào mà chương trình chạy mãi.

### Tên gọi trong ngôn ngữ lập trình

Một khai báo được gọi là `function` hoặc `method` là một cấu trúc cú pháp của ngôn ngữ. Tên gọi đó không tự bảo đảm nó thuần túy, kết thúc trên mọi đầu vào hoặc khớp với một đặc tả toán học đã chọn.

Muốn đưa nó vào mô hình hàm, phải xác định đầy đủ đầu vào, đầu ra và hành vi được quan sát.

## 3. Hai chương trình có thể tính cùng một hàm

Xét hàm:

$$
f(n)=\frac{n(n+1)}2
$$

trên số tự nhiên.

### 3.1. Chương trình cộng dần

Dùng phép toán số nguyên chính xác:

```text
triangularByLoop(n):
    require n is a nonnegative integer

    total = 0
    i = 0

    while i < n:
        i = i + 1
        total = total + i

    return total
```

### 3.2. Chương trình dùng công thức

```text
triangularByFormula(n):
    require n is a nonnegative integer
    return n * (n + 1) / 2
```

Tích $n(n+1)$ luôn chẵn vì có một trong hai số nguyên liên tiếp là chẵn, nên phép chia 2 cho kết quả nguyên.

Hai chương trình khác về cách thực hiện. Nếu được chứng minh đúng trên cùng miền và cùng mô hình phép toán, chúng có cùng sự tương ứng đầu vào–đầu ra, tức tính cùng một hàm.

Điều đó không nói chúng có cùng thời gian chạy, bộ nhớ hoặc các hành vi quan sát khác ngoài giá trị trả về.

## 4. Chứng minh chương trình cộng dần tính đúng hàm

Một vài kết quả tại $n=0,1,2$ chưa đủ. Ta cần lập luận cho một đầu vào $n\in\mathbb N$ tùy ý.

Chọn bất biến tại đầu vòng lặp:

$$
0\le i\le n,
\qquad
 total=\frac{i(i+1)}2.
$$

### 4.1. Khởi tạo

Ban đầu $i=0$, `total = 0`, nên:

$$
total=0=\frac{0\cdot1}{2}.
$$

Bất biến đúng.

### 4.2. Duy trì

Giả sử trước lượt tiếp theo $i=k<n$ và:

$$
total=\frac{k(k+1)}2.
$$

Sau hai lệnh:

$$
i'=k+1,
$$

$$
\begin{aligned}
total'
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
$$

Vì $k<n$, ta có $i'=k+1\le n$. Bất biến được duy trì.

### 4.3. Kết thúc và hậu điều kiện

Đại lượng $n-i$ là số nguyên không âm và giảm đúng 1 mỗi lượt. Do đó vòng lặp kết thúc.

Khi thoát, bất biến cùng điều kiện $i\not<n$ cho $i=n$. Vậy:

$$
total=\frac{n(n+1)}2=f(n).
$$

Chứng minh đã nối các lệnh của chương trình với định nghĩa hàm: chương trình kết thúc và tạo đúng giá trị cho mọi đầu vào hợp lệ.

## 5. Giá trị của hàm khác với chi phí tính hàm

Hàm:

$$
f(n)=\frac{n(n+1)}2
$$

có giá trị tăng theo bậc hai của $n$. Nhưng điều đó không có nghĩa mọi chương trình tính $f$ đều mất thời gian bậc hai.

- Chương trình cộng dần thực hiện $n$ lượt lặp.
- Chương trình công thức dùng một số lượng cố định phép toán số học.

Nếu dùng mô hình coi mỗi phép toán số học là một đơn vị chi phí, chương trình thứ nhất có thời gian $\Theta(n)$ còn chương trình thứ hai dùng $O(1)$ phép toán.

Với số nguyên có độ dài tùy ý, một phép nhân không có chi phí độc lập với số bit của toán hạng. Khi đó phải xét kích thước biểu diễn và chi phí số học; không thể tự coi công thức là thời gian hằng số trong mọi mô hình.

Cần tách ba đối tượng:

| Đối tượng | Ý nghĩa |
|---|---|
| $f(n)$ | Giá trị toán học cần trả |
| $T_C(n)$ | Chi phí của chương trình $C$ theo thước đo đã chọn |
| Kích thước mã hóa của $n$ | Số ký hiệu hoặc bit dùng để biểu diễn đầu vào |

Cùng một hàm kết quả có thể có nhiều thuật toán với chi phí khác nhau. Phân tích tăng trưởng của đầu ra và phân tích thời gian thực thi là hai công việc riêng.

## 6. Biểu diễn dữ liệu là cầu nối giữa hàm và chương trình

Máy tính nhận các biểu diễn như chuỗi, dãy byte hoặc giá trị kiểu máy. Đặc tả toán học có thể nói về số nguyên, cây hoặc đồ thị trừu tượng.

Giả sử:

- $E_A$ là tập biểu diễn đầu vào hợp lệ.
- $decode_A:E_A\to A$ giải thích mỗi biểu diễn thành đối tượng toán học.
- $E_B$ là tập biểu diễn đầu ra hợp lệ.
- $decode_B:E_B\to B$ giải thích kết quả.

Để chương trình $C$ tính hàm $f$ trên các đối tượng được biểu diễn, cần:

$$
\forall s\in E_A:\quad
C(s)\text{ kết thúc, }C(s)\in E_B,
$$

và:

$$
decode_B(C(s))=f(decode_A(s)).
$$

Nếu muốn bao phủ toàn miền $A$, cũng phải có biểu diễn hợp lệ cho mọi đối tượng của $A$ đang được yêu cầu.

### 6.1. Nhiều biểu diễn có thể cùng một giá trị

Chuỗi `"7"` và `"007"` có thể cùng biểu diễn số nguyên 7. Một chương trình tính hàm trên giá trị số phải được đặc tả rõ về các biểu diễn được chấp nhận và ý nghĩa của chúng.

Nếu đầu ra được chuẩn hóa thành `"7"`, giá trị số có thể đúng dù chuỗi không giữ nguyên định dạng đầu vào.

### 6.2. Kiểu dữ liệu không tự là toàn bộ miền toán học

Kiểu `int` của Java có miền hữu hạn. Nó không chứa mọi số nguyên toán học.

Một chương trình nhận `int` chỉ có thể trực tiếp nhận các giá trị của miền kiểu đó. Muốn nói nó tính một hàm trên toàn $\mathbb N$, phải có cách biểu diễn khác phù hợp với miền không bị chặn trong mô hình tính toán đang xét.

## 7. Công thức đúng có thể được cài đặt sai do số học kiểu máy

Với số nguyên toán học:

$$
\frac{n(n+1)}2
$$

là công thức đúng. Nhưng cài đặt Java:

```java
int result = n * (n + 1) / 2;
```

có thể tràn ở phép nhân trước khi chia.

Tại $n=50.000$:

$$
n(n+1)=2.500.050.000,
$$

vượt giá trị lớn nhất của `int`, trong khi:

$$
\frac{n(n+1)}2=1.250.025.000
$$

vẫn nằm trong miền `int`.

Vì vậy không thể chỉ nhìn kết quả toán học cuối cùng vừa kiểu dữ liệu rồi kết luận mọi phép tính trung gian đều hợp lệ theo mô hình số nguyên không bị chặn.

### Một cài đặt cho miền đầu vào int không âm

```java
static long triangular(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    long value = n;
    return value * (value + 1) / 2;
}
```

Ở đây, phép chuyển sang `long` xảy ra trước cả phép cộng và nhân.

Với $0\le n\le2^{31}-1$, tích lớn nhất không vượt:

$$
(2^{31}-1)2^{31}<2^{63}-1,
$$

nên các phép tính trung gian trong đoạn mã này nằm trong miền `long`.

Chương trình tính đúng **hạn chế của hàm** trên miền đầu vào `int` không âm. Nó không mở rộng kiểu đầu vào thành mọi số tự nhiên chỉ vì dùng kiểu lớn hơn ở bước tính.

## 8. Chương trình không kết thúc và hàm bộ phận

Một hàm bộ phận:

$$
f:A\rightharpoonup B
$$

chỉ được xác định trên một tập con của $A$. Với mỗi đầu vào nơi nó được xác định, vẫn có đúng một đầu ra.

Một chương trình xác định có thể được mô hình hóa bằng hàm bộ phận: đầu vào mà chương trình kết thúc cho một giá trị, còn đầu vào mà nó không kết thúc chưa có giá trị theo cách mô hình đó.

### Ví dụ tìm căn nguyên bằng thử dần

Dùng số nguyên toán học:

```text
integerRoot(n):
    require n is a nonnegative integer
    x = 0

    while x * x != n:
        x = x + 1

    return x
```

- Với $n=9$, chương trình đến $x=3$ và trả 3.
- Với $n=2$, không có số nguyên không âm nào có bình phương bằng 2, nên chương trình tăng $x$ mãi.

Nếu kết thúc, kết quả đúng là một căn nguyên không âm. Nhưng chương trình không tính một hàm toàn phần trên mọi số tự nhiên theo đặc tả “luôn trả kết quả”.

Có thể xem nó tính hàm bộ phận có miền xác định là các số chính phương không âm. Hoặc có thể sửa đặc tả để trả một kiểu kết quả biểu diễn cả “không có căn nguyên”, rồi thiết kế thuật toán luôn kết thúc cho đặc tả mới.

Không được tự dùng chương trình trên như một phép tính sàn căn bậc hai: với 2, nó không trả 1 mà không kết thúc.

## 9. Trạng thái ngoài có thể là một phần đầu vào bị ẩn

Xét một chương trình có biến trạng thái `counter`:

```text
nextId():
    counter = counter + 1
    return counter
```

Hai lần gọi không có tham số tường minh vẫn có thể trả 1 rồi 2. Nếu chỉ nhìn danh sách tham số rỗng, nó không giống một hàm toán học từ một đầu vào duy nhất đến một giá trị cố định.

Nhưng khi đưa trạng thái vào mô hình, ta có thể viết:

$$
Next:\mathbb N\to\mathbb N\times\mathbb N,
$$

$$
Next(c)=(c+1,c+1),
$$

trong đó thành phần thứ nhất là giá trị trả về, thành phần thứ hai là trạng thái bộ đếm mới.

Chương trình vẫn được mô tả bằng một hàm xác định khi đầu vào được mở rộng đầy đủ trong mô hình này.

### Dữ liệu thời gian, ngẫu nhiên và môi trường

Nếu chương trình đọc đồng hồ, nguồn ngẫu nhiên hoặc dữ liệu ngoài, các yếu tố đó ảnh hưởng kết quả. Có thể mô hình hóa chúng thành đầu vào hoặc trạng thái bổ sung, hoặc dùng một quan hệ biểu diễn nhiều kết quả được phép.

Điều cần tránh là bỏ các yếu tố ảnh hưởng kết quả rồi yêu cầu cùng tham số tường minh luôn cho cùng giá trị như một hàm thuần túy.

### Cùng giá trị trả về chưa chắc cùng toàn bộ hành vi

Hai chương trình có thể cùng trả $2x$, nhưng một chương trình còn ghi nhật ký hoặc sửa trạng thái ngoài. Nếu mô hình quan sát chỉ gồm giá trị trả về, chúng tính cùng hàm giá trị. Nếu còn quan sát nhật ký và trạng thái, hành vi của chúng khác nhau.

Muốn thay thế một chương trình bằng chương trình khác, phải xác định những hành vi nào là một phần của đặc tả.

## 10. Tính gần đúng cần một đặc tả khác tính chính xác

Hàm toán học có thể dùng số thực chính xác, còn chương trình dùng số dấu phẩy động với quy tắc làm tròn.

Nếu yêu cầu đầu ra $r$ gần $f(x)$, có thể viết một điều kiện như:

$$
|r-f(x)|\le\varepsilon,
$$

với miền đầu vào và sai số cho phép được nêu rõ.

Điều kiện này có thể cho phép nhiều giá trị $r$ cho cùng $x$, nên ở mức đặc tả nó là một quan hệ đầu vào–đầu ra. Một cài đặt cụ thể có thể chọn một kết quả theo quy tắc xác định.

Nếu muốn mô tả chính xác phép tính kiểu máy như một hàm toán học, có thể định nghĩa hàm trên các biểu diễn kiểu máy với quy tắc làm tròn và các kết quả đặc biệt được chỉ rõ. Đó là mô hình khác với phép toán số thực chính xác ban đầu.

Chứng minh một công thức trên $\mathbb R$ không tự giải quyết sai số của một cài đặt gần đúng. Cần nối mô hình tính toán với điều kiện sai số trong đặc tả.

## 11. Không phải mọi hàm toán học đều có chương trình tính tổng quát

Một hàm có thể được định nghĩa rõ ràng nhưng không tồn tại chương trình luôn kết thúc và tính đúng mọi giá trị của nó.

Một ví dụ nền tảng là hàm quyết định dừng trong một mô hình chương trình tổng quát. Mã hóa chương trình thành dữ liệu, rồi đặt:

$$
H(p,x)=
\begin{cases}
1,&\text{chương trình có mã }p\text{ dừng khi nhận }x,\\
0,&\text{chương trình đó không dừng khi nhận }x.
\end{cases}
$$

Về mặt toán học cổ điển, mỗi cặp chương trình và đầu vào thuộc miền mô hình có một trong hai trường hợp. Nhưng không có chương trình quyết định $H$ đúng cho mọi cặp và luôn kết thúc.

### Ý tưởng phản chứng

Giả sử có chương trình `H` luôn trả đúng 0 hoặc 1 như trên. Ta tạo chương trình `D` nhận một mã chương trình làm dữ liệu:

```text
D(p):
    if H(p, p) == 1:
        loop forever
    else:
        halt
```

Gọi $d$ là mã của chính `D` và xét `D(d)`:

- Nếu `H(d, d)` trả 1, nó dự đoán `D(d)` dừng. Nhưng nhánh của `D` lại chạy mãi.
- Nếu `H(d, d)` trả 0, nó dự đoán `D(d)` không dừng. Nhưng nhánh còn lại của `D` lại dừng.

Cả hai trường hợp đều mâu thuẫn. Vì vậy không có chương trình `H` tổng quát đáp ứng giả sử.

Ví dụ này phân biệt **được xác định như một hàm** với **tính được bằng chương trình luôn kết thúc**.

Ngược lại, trên các tập hữu hạn được mã hóa rõ ràng, một bảng tra đầy đủ có thể tính một hàm đã cho. Khả năng có chương trình, độ lớn của chương trình và tính hiệu quả thực tế vẫn là những câu hỏi cần tách riêng.

## 12. Các mức câu hỏi cần phân biệt

| Câu hỏi | Nội dung cần xác lập |
|---|---|
| Hàm có được định nghĩa tốt không? | Mỗi đầu vào thuộc miền có đúng một đầu ra thuộc tập đích |
| Chương trình trả đúng khi kết thúc không? | Tính đúng bộ phận theo đặc tả |
| Chương trình có kết thúc trên mọi đầu vào hợp lệ không? | Bằng chứng kết thúc |
| Chương trình có tính đúng hàm trên miền yêu cầu không? | Biểu diễn phù hợp, kết thúc và kết quả đúng |
| Chương trình có hiệu quả không? | Chi phí theo mô hình và kích thước đầu vào |
| Hai chương trình có thay thế được không? | Những hành vi được quan sát và đặc tả tương ứng |

Một kết quả ở một hàng không tự giải quyết mọi hàng khác. Chẳng hạn, tìm được công thức không tự bảo đảm cài đặt không tràn; chạy nhanh không tự bảo đảm trả đúng; có mô tả hàm không tự bảo đảm có chương trình tổng quát tính nó.

## 13. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Đồng nhất công thức với một thuật toán duy nhất | Có nhiều cách tính cùng sự tương ứng | Tách đặc tả hàm khỏi cài đặt |
| Lấy tốc độ tăng của $f(n)$ làm thời gian chạy | Giá trị đầu ra khác số bước thực hiện | Định nghĩa riêng hàm chi phí của chương trình |
| Chứng minh bằng số nguyên không bị chặn rồi áp ngay cho kiểu máy | Phép toán trung gian có thể khác | Kiểm tra miền kiểu và quy tắc số học |
| Có kết quả đúng ở các lần dừng rồi kết luận toàn phần | Có thể còn đầu vào không kết thúc | Chứng minh kết thúc trên toàn miền hợp lệ |
| Bỏ trạng thái và môi trường khỏi đầu vào | Cùng tham số có thể tạo hành vi khác | Mở rộng mô hình hoặc dùng quan hệ kết quả phù hợp |
| Khôi phục giá trị rồi khẳng định giữ nguyên biểu diễn | Có thể mất định dạng hoặc thông tin khác | Nêu rõ đối tượng được bảo toàn |
| Coi mọi hàm được định nghĩa đều tính được tổng quát | Có các hàm không tính được theo mô hình chương trình | Tách định nghĩa toán học khỏi tính được |
| Thử nhiều đầu vào để chứng minh hai chương trình bằng nhau | Chưa bao phủ toàn miền | Dùng lập luận tổng quát hoặc kiểm tra đầy đủ một miền hữu hạn |

## 14. Bài tập tự kiểm tra

### Bài 1: Cùng hàm, khác cách tính

Trên số tự nhiên, một chương trình tính $n^2$ bằng phép nhân; chương trình khác cộng $n$ vào bộ đếm đúng $n$ lần. Nếu cả hai kết thúc và dùng số nguyên chính xác, chúng có tính cùng một hàm không? Có bắt buộc cùng số bước không?

**Gợi ý đáp án:** có thể tính cùng hàm $f(n)=n^2$, nhưng không có cùng số phép toán. Trong mô hình đơn vị, một cách dùng một phép nhân còn cách kia dùng $n$ phép cộng.

### Bài 2: Tìm căn nguyên

Vì sao chương trình thử $x=0,1,2,\ldots$ đến khi $x^2=n$ không tính một hàm toàn phần trên mọi số tự nhiên?

**Gợi ý đáp án:** với số không chính phương như 2, không có $x$ phù hợp nên chương trình không kết thúc. Nó có thể được mô hình hóa là hàm bộ phận trên miền các số chính phương.

### Bài 3: Đầu vào ẩn

Hàm `nextId()` không nhận tham số nhưng mỗi lần gọi trả một số mới. Cần bổ sung gì để mô hình hóa nó như một hàm xác định?

**Gợi ý đáp án:** đưa trạng thái bộ đếm vào đầu vào và trạng thái mới vào đầu ra. Trong mô hình đơn giản, $c\mapsto(c+1,c+1)$.

### Bài 4: Công thức đúng, cài đặt sai

Vì sao việc $n(n+1)/2$ nằm trong miền `int` chưa đủ để dùng trực tiếp phép tính `n * (n + 1) / 2` bằng `int`?

**Gợi ý đáp án:** phép nhân được thực hiện trước phép chia, nên giá trị trung gian có thể vượt miền `int`. Cần chọn thứ tự và kiểu tính bảo đảm các bước trung gian phù hợp với chứng minh.

### Bài 5: Một hàm được định nghĩa nhưng không tính được tổng quát

Hàm quyết định dừng được định nghĩa bằng hai trường hợp dừng và không dừng. Vì sao điều đó chưa cung cấp một thuật toán quyết định luôn kết thúc?

**Gợi ý đáp án:** mô tả hai trường hợp cho biết giá trị cần có, nhưng chưa cho quy trình xác định trường hợp. Lập luận chéo cho thấy không có quy trình tổng quát đúng và luôn kết thúc cho mọi chương trình, đầu vào trong mô hình đã xét.

## 15. Quy trình nối đặc tả toán học với chương trình

Có thể thực hiện theo thứ tự:

1. Ghi miền, tập đích và ý nghĩa $f(x)$.
2. Xác định các biểu diễn đầu vào, đầu ra hợp lệ.
3. Nêu trạng thái và tác động ngoài nào thuộc phạm vi quan sát.
4. Chọn thuật toán cụ thể để tạo kết quả.
5. Chứng minh kết quả khớp với hàm khi chương trình kết thúc.
6. Chứng minh kết thúc trên mọi đầu vào được yêu cầu.
7. Đối chiếu phép toán thực thi, miền kiểu và sai số nếu có.
8. Phân tích chi phí bằng một thước đo tách khỏi giá trị hàm.

Hàm toán học xác định mối tương ứng cần đạt. Chương trình là một cách thực hiện mối tương ứng đó trong một mô hình tính toán cụ thể. Giữ rõ hai mức giúp biết điều gì đã được đặc tả, điều gì đã được chứng minh và những chi phí nào thuộc về cách cài đặt.