# Trường hợp cơ sở, bước đệ quy và điều kiện kết thúc

Một hàm gọi lại chính nó có thể rất dễ viết nhưng lại **không bao giờ kết thúc**. Ngược lại, một hàm đệ quy đúng thường có cấu trúc rất dễ hiểu: giải ngay những trường hợp đủ đơn giản, rồi chuyển trường hợp còn lại thành **một hoặc nhiều bài toán nhỏ hơn** mà vẫn giữ nguyên ý nghĩa.

Đệ quy (*recursion*) là kỹ thuật định nghĩa một phép tính bằng chính phép tính ấy trên những đầu vào đơn giản hơn. Trong **Functional Programming**, đệ quy đặc biệt hữu ích khi mô tả danh sách, cây, biểu thức và các phép biến đổi dữ liệu bất biến. Tuy nhiên, “có lời gọi lại” không chứng minh tính đúng. Để có một chương trình có thể tin cậy, cần trả lời ba câu hỏi riêng:

1. **Trường hợp cơ sở (*base case*)**: Khi nào bài toán đã đủ đơn giản để trả kết quả mà không gọi đệ quy?
2. **Bước đệ quy (*recursive step*)**: Với trường hợp chưa cơ sở, ta biến đầu vào thành bài toán con nào và kết hợp kết quả ra sao?
3. **Điều kiện kết thúc (*termination condition*)**: Vì sao sau hữu hạn bước, **mọi đường đệ quy hợp lệ** đều đến trường hợp cơ sở?

Ba câu hỏi liên quan nhưng **không thay thế nhau**. Một hàm có `if (n == 0) return ...` chưa chắc dừng nếu bước đệ quy đi xa khỏi số 0, hoặc có đường gọi không bao giờ chạm điều kiện đó.

Bài học thuộc chương **Đệ quy** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu của module là hình thành tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đánh giá tác dụng phụ và các mô hình suy luận. Ở đây ta tập trung vào **suy luận về base case, bước gọi lại, tiến triển và chứng minh dừng**; dùng Java 8 để quan sát call stack, độ phức tạp và giới hạn thực tế. Một chương trình Java 8 hoàn chỉnh có ví dụ tính giai thừa, tổng mảng, tìm kiếm nhị phân và duyệt cây được trình bày ở phần 12.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đệ quy trực tiếp**, **đệ quy tương hỗ**, **đệ quy tuyến tính** và **đệ quy phân nhánh**.
2. Nhận diện đúng **trường hợp cơ sở** và viết kết quả cơ sở phù hợp với ý nghĩa bài toán.
3. Thiết kế **bước đệ quy** giữ nguyên quan hệ giữa bài toán gốc và bài toán con.
4. Phân biệt việc “có `if`” với một **lập luận kết thúc hợp lệ**.
5. Chọn một **độ đo tiến triển** (*variant/ranking function*) không âm và giảm trên mỗi lời gọi cần xét.
6. Chứng minh một thuật toán đệ quy đúng bằng **trường hợp cơ sở và bước quy nạp**.
7. Đọc và vẽ call stack, phân biệt **độ sâu đệ quy**, **số lời gọi** và **chi phí tính toán**.
8. Tránh các lỗi lệch một đơn vị, input âm, khoảng tìm kiếm không thu hẹp, nhầm kiểu số và tràn stack.
9. Biết khi nào nên dùng đệ quy và khi nào vòng lặp, fold hoặc thuật toán khác thực tế hơn trên JVM.
10. Viết test cho base case, tiến triển, biên số học, trường hợp không tìm thấy và cấu trúc dữ liệu rỗng.

## 1. Đệ quy là một cách chia bài toán thành bài toán con

Hãy bắt đầu bằng tổng các số nguyên không âm từ 1 đến `n`:

\[
S(n)=1+2+\cdots+n.
\]

Ta có thể định nghĩa:

\[
S(0)=0,
\qquad
S(n)=n+S(n-1)\quad\text{với }n>0.
\]

Điểm đáng chú ý:

- `S(0)` trả ngay **không gọi lại**: trường hợp cơ sở.
- `S(n)` với `n>0` trả `n` cộng với kết quả bài toán **nhỏ hơn một đơn vị**: bước đệ quy.
- Nếu `n` là số nguyên không âm, chuỗi `n,n-1,\ldots,0` có hữu hạn bước: **lập luận kết thúc**.

Mã Java:

```java
static long sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be >= 0");
    }
    if (n == 0) {
        return 0L;
    }
    return Math.addExact((long) n, sumTo(n - 1));
}
```

Hàm minh họa đúng về mặt công thức trên miền `n>=0` và dùng `Math.addExact` để báo tràn số nếu tổng vượt `long`. Tuy vậy, với `n` rất lớn, JVM có thể ném `StackOverflowError` **trước khi tới cơ sở** vì mỗi lời gọi cần một stack frame; phần sau sẽ thảo luận tại sao chứng minh dừng không bảo đảm không tràn stack.

### 1.1. Đệ quy không bắt buộc là một hàm tự gọi bằng tên

Đệ quy có thể xuất hiện qua nhiều hàm:

```text
isEven(n) -> isOdd(n - 1)
isOdd(n)  -> isEven(n - 1)
```

Đây là **đệ quy tương hỗ** (*mutual recursion*). Điều kiện kết thúc phải đúng trên **toàn bộ chu trình lời gọi**, không chỉ kiểm tra riêng một hàm.

### 1.2. Đệ quy có thể gọi một hoặc nhiều bài toán con

**Đệ quy tuyến tính**:

```java
return n + sumTo(n - 1);
```

Mỗi bước cần một lời gọi đệ quy.

**Đệ quy phân nhánh**:

```java
return fibonacci(n - 1) + fibonacci(n - 2);
```

Mỗi bước gọi **hai bài toán con**, có thể gây lặp công việc và số lời gọi tăng nhanh. Mọi nhánh vẫn cần tiến triển về base case.

### 1.3. Đệ quy không đồng nghĩa tính thuần khiết

```java
static int impureCountdown(int n) {
    System.out.println(n); // Tác dụng phụ.
    if (n <= 0) return 0;
    return impureCountdown(n - 1);
}
```

Đây là đệ quy có thể dừng nhưng **không thuần khiết** do in console. Ngược lại, một vòng lặp dùng biến tích lũy cục bộ có thể có hành vi xác định theo input và không tạo hiệu ứng quan sát bên ngoài. Đệ quy là **cấu trúc điều khiển/suy luận**, không phải bảo chứng tự động về purity.

## 2. Ba thành phần không thể thay thế lẫn nhau

Một sơ đồ đệ quy cơ bản:

```text
f(input)
   |
   v
input thuộc miền hợp lệ?
   | không
   +----> báo lỗi đầu vào (không cố đệ quy)
   |
   v
đã là trường hợp cơ sở?
   | có
   +----> trả kết quả trực tiếp
   |
   v
chọn bài toán con nhỏ hơn
   |
   v
f(smallerInput)
   |
   v
kết hợp kết quả và trả ra
```

### 2.1. Trường hợp cơ sở là câu trả lời, không chỉ là phép kiểm tra

```java
if (n == 0) return 1L;  // factorial(0) = 1.
```

Với giai thừa, base case `0! = 1` là **đơn vị của phép nhân**. Nếu trả `0`, thuật toán kết thúc nhưng **sai kết quả** ở mọi `n>0` vì mọi tích đi qua cơ sở 0.

### 2.2. Bước đệ quy phải giải đúng bài toán gốc từ bài toán con

```java
return Math.multiplyExact((long) n, factorial(n - 1));
```

Bước này phản ánh:

\[
n!=n\cdot(n-1)!.
\]

Nếu viết `factorial(n-1) + n`, thuật toán có thể dừng nhưng không còn tính giai thừa. **Tiến triển và kết quả đúng là hai nghĩa vụ khác nhau.**

### 2.3. Điều kiện kết thúc cần một lập luận về mọi đường gọi

```java
if (n == 0) return 1L;
return factorial(n + 1); // SAI: n>0 đi xa khỏi 0.
```

Với `n=3`, dãy đầu vào là `3,4,5,\ldots` chứ không tiến đến base case. Có base case không đủ: **bước đệ quy phải tiếp cận nó**.

### 2.4. Đúng với một input không có nghĩa đúng với cả miền

```java
static long brokenFactorial(int n) {
    if (n == 0) return 1L;
    return n * brokenFactorial(n - 1);
}
```

Với `n=3`, phép tính cho 6. Nhưng `n=-1` dẫn đến `-1,-2,-3,\ldots` cho đến khi có lỗi stack hoặc tràn số nguyên của tham số. Chứng minh dừng **chỉ đúng nếu định nghĩa miền đầu vào** và bảo vệ invariant đó.

## 3. Thiết kế trường hợp cơ sở từ ý nghĩa bài toán

Không có một base case chung cho mọi hàm. Cần suy từ **cấu trúc và phép toán**:

| Bài toán | Trường hợp cơ sở tự nhiên | Giá trị trả về |
|---|---|---|
| Giai thừa `n!` | `n=0` | `1` |
| Tổng `1+\cdots+n` | `n=0` | `0` |
| Lũy thừa `x^n`, `n>=0` | `n=0` | `1` |
| Tổng mảng từ vị trí `i` | `i == length` | `0` |
| Tích mảng từ `i` | `i == length` | `1` |
| Đếm node của cây | Node bằng `null` | `0` |
| Độ cao cây (đếm node) | Node bằng `null` | `0` |
| Tìm kiếm nhị phân `[lo,hi)` | `lo>=hi` | `-1` (không tìm thấy) |
| ƯCLN của hai số không âm | `b=0` | `a` |
| Chuỗi rỗng có đúng ngoặc cân bằng? | Hết ký tự, balance `0` | `true` |

### 3.1. Base case phụ thuộc quy ước

Độ cao của cây rỗng có thể được định nghĩa là:

- `0` khi **đếm số node** trên đường dài nhất.
- `-1` khi **đếm số cạnh** trên đường dài nhất.

Hai cách đều có thể nhất quán. Vấn đề là **quy ước được phát biểu rõ**, và bước đệ quy tương thích. Không mặc định một giá trị duy nhất mà bỏ qua bài toán.

### 3.2. Base case đôi khi là một tập tình huống

Fibonacci theo định nghĩa:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\;(n\ge 2).
\]

Cần **hai trường hợp cơ sở** cho phiên bản gọi cả `n-1` và `n-2`. Nếu chỉ có `F(0)`, một nhánh có thể tiếp tục đi qua `F(1)` sang `F(-1)` và không kết thúc đúng.

### 3.3. Phần tử đơn vị thường gợi ý kết quả cơ sở

Khi gộp bằng một phép toán:

- Tổng dùng `0`.
- Tích dùng `1`.
- Ghép chuỗi dùng chuỗi rỗng.
- Ghép danh sách dùng danh sách rỗng.

Những giá trị này là **phần tử đơn vị** của phép gộp tương ứng. Chọn đúng base case giúp bước đệ quy nhất quán với phép kết hợp.

### 3.4. Đầu vào không hợp lệ không phải base case tùy tiện

Một thiết kế kém:

```java
if (n <= 0) return 1L; // Im lặng coi -10! là 1.
```

Nếu hợp đồng chỉ định nghĩa `n!` cho `n>=0`, nên tách:

```java
if (n < 0) throw new IllegalArgumentException("n < 0");
if (n == 0) return 1L;
```

**Input validation** quyết định dữ liệu có thuộc miền hay không. **Base case** quyết định trường hợp hợp lệ nào được giải trực tiếp. Hai việc khác nhau.

### 3.5. Base case phải được xử lý trước lời gọi đệ quy

Một lỗi:

```java
long next = factorial(n - 1);
if (n == 0) return 1L;
return n * next;
```

Hàm đã gọi `factorial(-1)` **trước khi kiểm tra `n==0`**. Cấu trúc nên đặt điều kiện cơ sở **trước** phép xây bài toán con có thể vượt biên.

## 4. Bước đệ quy: giữ quan hệ giữa bài toán và bài toán con

Một bước đệ quy thường có dạng:

\[
f(x)=\operatorname{combine}\big(x,f(\operatorname{smaller}(x))\big).
\]

Với hàm phân nhánh:

\[
f(x)=\operatorname{combine}\big(f(x_1),f(x_2),\ldots\big).
\]

Trong cả hai, phải trả lời:

1. **Bài toán con có cùng ý nghĩa với bài toán gốc không?**
2. **Đầu vào nhỏ hơn theo tiêu chí nào?**
3. **Kết quả con được kết hợp như thế nào để ra kết quả gốc?**
4. **Có giữ invariant của miền và tránh bỏ sót/trùng lặp phần dữ liệu không?**

### 4.1. Ví dụ phân rã danh sách

Tổng từ chỉ số `i` đến cuối mảng `a`:

\[
\operatorname{sumFrom}(a,i)=
\begin{cases}
0,&i=|a|,\\
a_i+\operatorname{sumFrom}(a,i+1),&0\le i<|a|.
\end{cases}
\]

Bước đệ quy làm phần chưa xử lý giảm từ `length-i` xuống `length-(i+1)`.

### 4.2. Ví dụ phân rã cây

Số node của một **cây nhị phân hữu hạn, không có chu trình**:

\[
\operatorname{size}(\varnothing)=0,
\qquad
\operatorname{size}(\operatorname{Node}(l,r))
=1+\operatorname{size}(l)+\operatorname{size}(r).
\]

Mỗi lời gọi xử lý **cây con thực sự nhỏ hơn** cây gốc nếu dữ liệu là cây hữu hạn đúng nghĩa. Cần xác định liệu cấu trúc có chia sẻ cùng node giữa các nhánh hay không; nếu đó là đồ thị có cycle hoặc shared reference, việc gọi như trên có thể **đếm lặp** hoặc không kết thúc.

### 4.3. Không nhất thiết giảm một đơn vị

Tìm kiếm nhị phân chia khoảng:

```text
[lo, hi)
    |
    v
mid = lo + (hi-lo)/2
    |
    +-- x < a[mid] --> [lo, mid)
    |
    +-- x > a[mid] --> [mid+1, hi)
```

Phép đo tiến triển là **độ dài khoảng `hi-lo`**, không phải riêng `lo` hay `hi`. Mỗi nhánh bỏ qua ít nhất một vị trí khi khoảng không rỗng.

### 4.4. Bước đệ quy phải giảm trên tất cả nhánh

Ví dụ:

```java
if (n % 2 == 0) return f(n / 2);
return f(n); // Sai: nhánh lẻ giữ nguyên n.
```

Hàm có thể dừng với nhiều `n` chẵn, nhưng bị kẹt khi gặp số lẻ. Trong thuật toán phân nhánh, chỉ cần **một nhánh không tiến triển** cũng có thể làm lời gọi gốc không kết thúc.

## 5. Điều kiện kết thúc: lập luận về tiến triển, không phải “hy vọng”

Một cách thường dùng để chứng minh dừng là chọn một **hàm xếp hạng/biến thể**:

\[
\mu:\mathrm{State}\rightarrow\mathbb N
\]

sao cho:

1. `\mu(s)` luôn là số nguyên **không âm** trên những trạng thái hợp lệ.
2. Mỗi lời gọi đệ quy thực sự tiếp diễn làm `\mu` **giảm nghiêm ngặt**.
3. Khi không còn trạng thái nhỏ hơn theo điều kiện, một base case trả kết quả.

Vì không có chuỗi số tự nhiên giảm nghiêm ngặt vô hạn, lời gọi phải đạt base case sau hữu hạn bước **nếu mỗi bước thực thi hữu hạn và không có hành vi khác gây treo**.

### 5.1. Độ đo cho `factorial(n)`

Chọn:

\[
\mu(n)=n,\qquad n\in\mathbb N.
\]

Với `n>0`, lời gọi con là `n-1` và:

\[
\mu(n-1)=n-1<n=\mu(n).
\]

Khi `n=0`, trả ngay. Như vậy thuật toán **kết thúc về mặt logic** với `n>=0`, nếu bỏ qua giới hạn tài nguyên thực thi.

### 5.2. Độ đo cho tổng mảng

Chọn:

\[
\mu(a,i)=|a|-i
\quad \text{với }0\le i\le |a|.
\]

Nếu `i<length`, gọi `i+1`, độ đo giảm đúng 1. Khi `i==length`, trả 0.

### 5.3. Độ đo cho tìm kiếm nhị phân

Chọn:

\[
\mu(lo,hi)=hi-lo.
\]

Khi `lo<hi`, vị trí `mid` được xác định trong `[lo,hi)`; bước tiếp theo chọn `[lo,mid)` hoặc `[mid+1,hi)`, cả hai đều có độ dài nhỏ hơn khoảng ban đầu. Nếu `lo>=hi`, kết thúc không tìm thấy.

### 5.4. Độ đo cho đệ quy cây

Với **cây hữu hạn**, chọn số node của cây đang xét hoặc chiều cao theo cấu trúc; mỗi cây con có độ đo nhỏ hơn cây cha. Khi gặp `null`, trả base case. Giả thiết “cây hữu hạn, không có chu trình” là **một phần chứng minh**, không thể bỏ qua nếu input đến từ object graph tùy ý.

### 5.5. Không phải lúc nào cũng có một số nguyên đơn giản

Một thuật toán có trạng thái hai chiều có thể dùng thứ tự **từ điển** trên cặp số tự nhiên `(a,b)`: giảm `a`, hoặc giữ `a` và giảm `b`. Có thể dùng một **quan hệ well-founded** khác, miễn không có chuỗi tiến triển vô hạn.

Nhưng trong đa số bài nhập môn, một độ đo `n`, `length-index`, `hi-lo` hoặc kích thước cấu trúc đã đủ để kiểm tra cơ sở và bước đệ quy.

### 5.6. Kết thúc không đồng nghĩa thành công

Một hàm có thể kết thúc bằng:

- Giá trị đúng.
- Giá trị sai do base case hoặc combine sai.
- Exception xác định cho input không hợp lệ.
- Exception tràn số.

Và một hàm có thể **đúng theo định nghĩa toán học** nhưng không chạy xong trong giới hạn stack/CPU. Cần phân biệt **termination**, **partial correctness**, **total correctness** và **khả thi về tài nguyên**.

## 6. Hai nghĩa vụ: đúng kết quả và dừng

Với một thuật toán đệ quy trên miền `D`:

**Đúng một phần (*partial correctness*)**: Nếu thuật toán kết thúc bình thường, kết quả thỏa đặc tả.

**Tính kết thúc (*termination*)**: Với mọi đầu vào thuộc miền đã cam kết, thuật toán thực hiện hữu hạn bước.

**Đúng toàn phần (*total correctness*)**: Kết quả đúng **và** thuật toán kết thúc trong mô hình tính toán đang xét.

Đối với một chương trình Java thực tế, cần thêm yêu cầu **không vượt giới hạn tài nguyên** và xử lý các lỗi số học theo hợp đồng.

### 6.1. Chứng minh bằng quy nạp cho tổng `S(n)`

Muốn chứng minh `sumTo(n)` tính `1+2+...+n` trên `n>=0`:

**Cơ sở `n=0`:** Hàm trả 0, bằng tổng rỗng.

**Giả thiết quy nạp:** Giả sử `sumTo(n-1)` trả đúng tổng `1+...+(n-1)`.

**Bước quy nạp:** Hàm trả `n + sumTo(n-1)`, nên bằng `1+...+(n-1)+n`.

**Kết thúc:** Độ đo `\mu(n)=n` giảm 1 đến 0.

Đây là cấu trúc chứng minh vừa cho **giá trị** vừa cho **đường gọi**.

### 6.2. Một hàm dừng nhưng sai: giai thừa có base case sai

```java
static long wrongFactorial(int n) {
    if (n < 0) throw new IllegalArgumentException();
    if (n == 0) return 0L;  // Sai: phải là 1.
    return n * wrongFactorial(n - 1);
}
```

Mỗi input không âm tiến về 0, nhưng `wrongFactorial(3)` là 0 thay vì 6. Test chỉ kiểm tra “không treo” sẽ không phát hiện bug.

### 6.3. Một hàm đúng với vài input nhưng có thể không dừng

```java
static int wrongCountdown(int n) {
    if (n == 0) return 0;
    return wrongCountdown(n + 1);
}
```

Với `n=0`, trả 0. Với `n>0`, dãy tăng và không chạm cơ sở theo số tự nhiên, dù `int` Java có thể tràn vòng; chương trình vẫn không có lập luận giảm hợp lệ. Với `n<0`, nhiều đầu vào có thể tiến đến 0, nhưng **không có hợp đồng miền rõ ràng** và cách tăng lại sai cho phía dương.

### 6.4. Kiểm tra termination độc lập với giá trị combine

Một hàm:

```java
static long brokenSum(int n) {
    if (n == 0) return 0;
    return n + brokenSum(n - 2);
}
```

có thể đến cơ sở với các `n` chẵn không âm, nhưng với `n` lẻ sẽ đi qua `1,-1,-3,...` và không chạm 0. **Bước giảm `n` chưa đủ** nếu nó có thể **vượt qua cơ sở**; ta còn cần invariant của miền và điều kiện cơ sở phù hợp.

## 7. Truy vết lời gọi: đi xuống đến cơ sở rồi trả kết quả ngược lên

Một lỗi suy luận phổ biến là tưởng hàm đệ quy “chạy từ dưới lên”. Trên thực tế, khi gọi `factorial(4)`, các lời gọi **đi xuống** đến cơ sở trước, sau đó **trả giá trị ngược lên** theo thứ tự các stack frame.

### 7.1. Lời gọi và kết quả

```text
factorial(4)
  cần 4 * factorial(3)
             cần 3 * factorial(2)
                        cần 2 * factorial(1)
                                   cần 1 * factorial(0)
                                              trả 1
                                   trả 1 * 1 = 1
                        trả 2 * 1 = 2
             trả 3 * 2 = 6
  trả 4 * 6 = 24
```

Ta có thể chia hình dung thành hai pha:

- **Đi xuống (descent):** Mỗi frame chờ kết quả của bài toán con.
- **Đi lên (unwinding):** Base case trả giá trị, các frame lần lượt hoàn thành phép kết hợp.

### 7.2. Bảng diễn biến

| Thứ tự | Sự kiện | Giá trị đang biết |
|---:|---|---|
| 1 | Gọi `factorial(4)` | Chưa có kết quả |
| 2 | Gọi `factorial(3)` | Frame 4 chờ |
| 3 | Gọi `factorial(2)` | Frame 3 chờ |
| 4 | Gọi `factorial(1)` | Frame 2 chờ |
| 5 | Gọi `factorial(0)` | Frame 1 chờ |
| 6 | Base case trả `1` | `0! = 1` |
| 7 | Frame `n=1` trả `1` | `1 × 1` |
| 8 | Frame `n=2` trả `2` | `2 × 1` |
| 9 | Frame `n=3` trả `6` | `3 × 2` |
| 10 | Frame `n=4` trả `24` | `4 × 6` |

### 7.3. Call stack giữ thông tin gì?

Với phép tính `return n * factorial(n-1)`, mỗi frame cần ghi nhớ **giá trị `n`** và vị trí sẽ tiếp tục nhân khi lời gọi con trả về. JVM giữ trạng thái thực thi này trên **stack của thread** theo cơ chế call stack.

```text
Stack khi chưa tới factorial(0):

| factorial(1): cần nhân 1 với kết quả con |
| factorial(2): cần nhân 2 với kết quả con |
| factorial(3): cần nhân 3 với kết quả con |
| factorial(4): cần nhân 4 với kết quả con |
--------------------------------------------
```

Số frame đồng thời tăng theo độ sâu. **Heap** có thể được dùng cho object/collection được tạo, nhưng việc đưa một object lên heap không loại bỏ các frame gọi hàm đang chờ.

### 7.4. In log để học nhưng không dùng log làm thuật toán

```java
static long traceFactorial(int n) {
    System.out.println("enter " + n);
    if (n == 0) {
        System.out.println("base 0");
        return 1L;
    }
    long sub = traceFactorial(n - 1);
    long result = Math.multiplyExact((long) n, sub);
    System.out.println("leave " + n + " = " + result);
    return result;
}
```

Đây là hàm **có tác dụng phụ** vì ghi console và **thiếu validation input âm**; chỉ dùng minh họa với `0<=n<=20`. Khi cần xây pure core, hãy xóa logging khỏi hàm tính, hoặc đưa trace thành một cấu trúc dữ liệu kết quả có kiểu/để shell quản lý.

### 7.5. Nhiều nhánh và call tree

Với Fibonacci ngây thơ:

```text
F(4)
├── F(3)
│   ├── F(2)
│   │   ├── F(1)
│   │   └── F(0)
│   └── F(1)
└── F(2)
    ├── F(1)
    └── F(0)
```

`F(2)` được tính **hai lần**, nhiều nhánh lặp lại khi `n` lớn. Đệ quy có base case đúng vẫn có thể **không hiệu quả** nếu số lượng bài toán con chồng lấp.

## 8. Ví dụ giai thừa: từ công thức đến hợp đồng API

Giai thừa định nghĩa trên các số nguyên không âm:

\[
0!=1,\qquad
n!=n(n-1)!\quad(n\ge 1).
\]

Một implementation Java 8 trên kiểu `long`:

```java
static long factorial(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException(
                "factorial supports 0 <= n <= 20");
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact((long) n, factorial(n - 1));
}
```

### 8.1. Vì sao giới hạn `n<=20`?

`20! = 2.432.902.008.176.640.000` nằm trong miền `long` có dấu, còn `21! = 51.090.942.171.709.440.000` vượt `Long.MAX_VALUE`.

Chọn kiểm tra input giúp API có **miền định nghĩa rõ ràng** và không tạo tràn số âm thầm. `Math.multiplyExact` là lớp bảo vệ bổ sung cho phép nhân thực thi.

### 8.2. Bước quy nạp

Nếu giả sử `factorial(n-1)` trả đúng `(n-1)!`, thì:

\[
n\cdot \operatorname{factorial}(n-1)=n!,
\]

theo định nghĩa. Base case đúng và n giảm đến 0.

### 8.3. Lỗi base case thường gặp

```java
if (n == 1) return 1L;
return n * factorial(n - 1);
```

Định nghĩa này tính đúng với `n>=1` nhưng **không xử lý `0!`**. Nếu API cam kết nhận 0, phải có thêm trường hợp cơ sở hoặc chọn `n==0`.

### 8.4. Lỗi “một đơn vị” ở bước đệ quy

```java
return n * factorial(n); // Không tiến triển.
```

Một lời gọi không đổi đầu vào; với `n>0`, độ đo `n` không giảm, lời gọi lại lặp vô hạn về logic và thực tế sẽ hết stack.

### 8.5. Chứng minh đúng không bảo đảm mọi giá trị lớn chạy được

Giới hạn `n<=20` khiến độ sâu tối đa của ví dụ nhỏ và dễ kiểm soát. Nếu đổi sang `BigInteger` để tính giai thừa của `n` hàng trăm nghìn, phép toán không tràn `long` nhưng **độ sâu recursion và tài nguyên tính toán** vẫn phải được xét riêng.

## 9. Đệ quy theo chỉ số: tổng mảng và điều kiện biên

Mảng là một cấu trúc tuyến tính, nên ta có thể xử lý phần tử đầu rồi phần còn lại. Thay vì cắt/copy mảng mỗi lần, dùng **chỉ số hiện tại**.

```java
static long sumArray(int[] values) {
    Objects.requireNonNull(values, "values");
    return sumFrom(values, 0);
}

private static long sumFrom(int[] values, int index) {
    if (index == values.length) {
        return 0L;
    }
    return Math.addExact(
            (long) values[index],
            sumFrom(values, index + 1));
}
```

`Objects` cần được import từ `java.util.Objects` nếu dùng snippet độc lập.

### 9.1. Base case `index == length`

Với mảng có chiều dài `3`:

```text
index = 0 -> cộng values[0] rồi gọi 1
index = 1 -> cộng values[1] rồi gọi 2
index = 2 -> cộng values[2] rồi gọi 3
index = 3 -> return 0
```

Không bao giờ truy cập `values[3]` vì base case **được kiểm tra trước**.

### 9.2. Hàm public thiết lập invariant cho helper private

Helper `sumFrom` giả định:

\[
0\le index\le values.length.
\]

`sumArray` gọi nó với `index=0`, rồi mỗi bước chỉ tăng một lần khi chưa bằng `length`. Vì vậy mọi lời gọi được tạo từ API public đều hợp lệ.

Nếu biến `sumFrom` thành API public nhận `index=-1` hoặc `index>length` mà không validate, có thể gây lỗi array hoặc không dừng theo hợp đồng mong muốn. **Ranh giới public/private góp phần giữ invariant của đệ quy.**

### 9.3. Mảng rỗng

Với `values.length==0`, `sumFrom(values,0)` khớp cơ sở ngay và trả `0`. Đây là một test quan trọng vì nó xác nhận **không cần một phần tử để bắt đầu**.

### 9.4. Độ phức tạp

Với `n` phần tử:

- **Thời gian:** `O(n)`, vì xử lý mỗi phần tử một lần.
- **Độ sâu lời gọi:** `O(n)`.
- **Bộ nhớ stack bổ sung:** `O(n)`.

Phiên bản vòng lặp có thể tính cùng tổng với **stack `O(1)`**, nên thường thực tế hơn với mảng rất lớn.

### 9.5. Lỗi cơ sở sớm

```java
if (index == values.length - 1) return 0L;
```

Đoạn này **bỏ phần tử cuối**; với mảng rỗng, điều kiện trở thành `index == -1` và không giải quyết cơ sở. Đừng chỉ test mảng nhiều phần tử; hãy test rỗng, một phần tử, hai phần tử và kết quả có số âm.

## 10. Đệ quy trên khoảng: tìm kiếm nhị phân

Giả sử một mảng `int[]` đã được **sắp xếp tăng dần**. Ta cần trả chỉ số một phần tử bằng `target`, hoặc `-1` nếu không có.

Ta chọn khoảng **nửa mở** `[lo,hi)`:

- `lo` là chỉ số đầu **bao gồm**.
- `hi` là chỉ số sau cuối **không bao gồm**.
- Độ dài khoảng bằng `hi-lo`.

### 10.1. Mã Java 8

```java
static int binarySearch(int[] sorted, int target) {
    Objects.requireNonNull(sorted, "sorted");
    return find(sorted, target, 0, sorted.length);
}

private static int find(
        int[] a, int target, int lo, int hi) {
    if (lo >= hi) {
        return -1; // Khoảng rỗng.
    }
    int mid = lo + (hi - lo) / 2;

    if (a[mid] == target) {
        return mid;
    }
    if (target < a[mid]) {
        return find(a, target, lo, mid);
    }
    return find(a, target, mid + 1, hi);
}
```

### 10.2. Ba điều kiện đúng

1. **Tiền điều kiện:** `sorted` tăng dần, không phải mảng bất kỳ.
2. **Cơ sở:** `lo>=hi` nghĩa là không còn phần tử để tìm.
3. **Tiến triển:** Mỗi nhánh bỏ ít nhất một chỉ số; khoảng mới **nhỏ hơn** khoảng ban đầu.

### 10.3. Vì sao tính `mid` như vậy?

```java
int mid = lo + (hi - lo) / 2;
```

Khác với `(lo+hi)/2`, biểu thức này tránh tràn do tổng hai chỉ số trong những trường hợp có `lo` và `hi` lớn. Với invariant `0<=lo<=hi<=a.length` của mảng Java, `hi-lo` không âm, `mid` nằm trong khoảng hợp lệ khi khoảng không rỗng.

### 10.4. Lỗi khoảng không thu hẹp

Một triển khai sai:

```java
// Sai khi mid không bị loại:
return find(a, target, mid, hi);
```

Với khoảng độ dài `1`, `mid==lo`. Nếu `target>a[mid]` mà gọi lại `[mid,hi)`, khoảng **không thay đổi** và recursion lặp mãi. Cần `mid+1` khi đã xác định phần tử tại `mid` không đúng.

### 10.5. Trường hợp trùng nhau

Nếu có nhiều phần tử bằng `target`, implementation có thể trả **một vị trí hợp lệ** bất kỳ theo đường tìm kiếm. Nó **không cam kết** trả vị trí đầu tiên/cuối cùng. Muốn tìm **lower bound** hoặc **upper bound**, phải thiết kế lại invariant và điều kiện kết thúc.

### 10.6. Độ phức tạp

Mỗi bước giảm độ dài khoảng khoảng một nửa, nên:

\[
T(n)=T(\lfloor n/2\rfloor)+O(1)
=O(\log n).
\]

Số frame bổ sung là `O(\log n)`. Điều kiện **mảng đã sắp xếp** không được bỏ qua: nếu không, việc loại một nửa khoảng có thể vứt đi phần tử cần tìm.

## 11. Đệ quy theo cấu trúc: cây nhị phân bất biến

Không phải mọi bài toán có một tham số `n`. Đệ quy trên **kiểu dữ liệu tự lặp** đặc biệt tự nhiên:

```text
Tree =
    Empty
  | Node(value, leftTree, rightTree)
```

Ta có thể biểu diễn cây rỗng bằng `null` ở một ví dụ Java đơn giản (hoặc dùng kiểu `Empty/Node` để chặn null ở API miền). Với một cây hữu hạn, từng cây con lại là một cây.

### 11.1. Đếm số node

```java
static int countNodes(Node node) {
    if (node == null) return 0;
    return Math.addExact(
            1,
            Math.addExact(
                    countNodes(node.left()),
                    countNodes(node.right())));
}
```

`Node` được định nghĩa trong chương trình ở phần 12. Cơ sở là **cây rỗng có 0 node**; bước đệ quy là **1 node hiện tại + hai cây con**.

### 11.2. Độ cao tính theo số node

```java
static int height(Node node) {
    if (node == null) return 0;
    return Math.addExact(
            1,
            Math.max(height(node.left()), height(node.right())));
}
```

Cây rỗng có độ cao 0, lá có độ cao 1. Nếu định nghĩa chiều cao bằng số **cạnh**, phải đổi công thức/giá trị cơ sở phù hợp.

### 11.3. Chứng minh kết thúc trên cây

Chọn `\mu(node)=số node của cây con đang xét`. Với node không rỗng, `left` và `right` có ít node hơn cây cha. Mỗi nhánh giảm cho đến `null`. Giả thiết quan trọng: đầu vào thực sự là **cây hữu hạn không có chu trình**, không phải một object graph có liên kết quay lại cha.

### 11.4. Đồ thị có chu trình không phải cây

```text
A.left -> B
B.right -> A
```

Nếu một hàm duyệt gọi đệ quy qua mọi liên kết mà không nhận diện node đã thăm, nó có thể lặp `A → B → A → ...`. Để duyệt **đồ thị**, cần `visited` hoặc chiến lược phát hiện chu trình, cùng định nghĩa có đếm node được chia sẻ một lần hay nhiều lần.

### 11.5. Đệ quy trên cây có thể phân nhánh nhưng vẫn tuyến tính theo số node

Hàm `countNodes` gọi hai nhánh, nhưng nếu là cây **không chia sẻ cùng node** và mỗi node được thăm đúng một lần:

- **Thời gian:** `O(N)` với `N` node.
- **Stack:** `O(h)` với `h` độ cao cây.

Không phải “có hai lời gọi đệ quy” đồng nghĩa thời gian `O(2^N)`. Fibonacci ngây thơ lặp bài toán con; duyệt một cây thực sự không lặp node như vậy.

## 12. Chương trình Java 8 hoàn chỉnh: sáu bài toán, sáu độ đo tiến triển

Lưu toàn bộ đoạn mã sau trong một tệp **`RecursionTerminationDemo.java`**. Chương trình dùng Java 8, không cần thư viện bên ngoài; có các ca kiểm tra cơ sở, input sai, kết quả cụ thể và tính kết thúc trên những đầu vào nhỏ được chọn.

Mỗi hàm có hợp đồng riêng:

| Hàm | Base case | Độ đo giảm |
|---|---|---|
| `factorial` | `n=0` | `n` |
| `sumArray` | `index=length` | `length-index` |
| `binarySearch` | khoảng `[lo,hi)` rỗng | `hi-lo` |
| `gcdNonNegative` | `b=0` | `b` trong lời gọi với `b>0` |
| `powExact` | `exponent=0` | `exponent` |
| `countNodes`/`height` | node rỗng | kích thước cây con |

```java
import java.util.Arrays;
import java.util.Objects;

public final class RecursionTerminationDemo {
    private RecursionTerminationDemo() {}

    // 1) Giai thừa: n thuộc [0, 20].
    static long factorial(int n) {
        if (n < 0 || n > 20) {
            throw new IllegalArgumentException(
                    "factorial supports 0..20");
        }
        if (n == 0) {
            return 1L;
        }
        return Math.multiplyExact(
                (long) n, factorial(n - 1));
    }

    // 2) Tổng mảng: kiểm tra null, duyệt bằng index.
    // Mảng phải ổn định khi đang được duyệt.
    static long sumArray(int[] values) {
        Objects.requireNonNull(values, "values");
        return sumFrom(values, 0);
    }

    private static long sumFrom(int[] a, int index) {
        if (index == a.length) {
            return 0L;
        }
        return Math.addExact(
                (long) a[index],
                sumFrom(a, index + 1));
    }

    // 3) Tìm kiếm nhị phân: mảng tăng dần và ổn định
    // trong khi tìm. Trả một vị trí phù hợp hoặc -1.
    static int binarySearch(int[] sorted, int target) {
        Objects.requireNonNull(sorted, "sorted");
        return find(sorted, target, 0, sorted.length);
    }

    private static int find(
            int[] a, int target, int lo, int hi
    ) {
        if (lo >= hi) {
            return -1;
        }
        int mid = lo + (hi - lo) / 2;
        if (a[mid] == target) {
            return mid;
        }
        if (target < a[mid]) {
            return find(a, target, lo, mid);
        }
        return find(a, target, mid + 1, hi);
    }

    // 4) Euclid: miền a,b >= 0; loại (0,0)
    // vì ƯCLN(0,0) không được định nghĩa trong API này.
    static long gcdNonNegative(long a, long b) {
        if (a < 0L || b < 0L || (a == 0L && b == 0L)) {
            throw new IllegalArgumentException(
                    "gcd requires non-negative, not both zero");
        }
        return gcdStep(a, b);
    }

    private static long gcdStep(long a, long b) {
        if (b == 0L) {
            return a;
        }
        return gcdStep(b, a % b);
    }

    // 5) Lũy thừa theo bình phương liên tiếp:
    // exponent >= 0; tràn long thì báo lỗi.
    // Quy ước lập trình: base^0 = 1, kể cả 0^0.
    static long powExact(long base, int exponent) {
        if (exponent < 0) {
            throw new IllegalArgumentException(
                    "Negative exponent");
        }
        if (exponent == 0) {
            return 1L;
        }

        long half = powExact(base, exponent / 2);
        long squared = Math.multiplyExact(half, half);

        if ((exponent & 1) == 0) {
            return squared;
        }
        return Math.multiplyExact(base, squared);
    }

    // 6) Cây nhị phân bất biến.
    static final class Node {
        private final int value;
        private final Node left;
        private final Node right;

        Node(int value, Node left, Node right) {
            this.value = value;
            this.left = left;
            this.right = right;
        }

        int value() { return value; }
        Node left() { return left; }
        Node right() { return right; }
    }

    static int countNodes(Node root) {
        if (root == null) {
            return 0;
        }
        int left = countNodes(root.left());
        int right = countNodes(root.right());
        return Math.addExact(1, Math.addExact(left, right));
    }

    static int height(Node root) {
        if (root == null) {
            return 0;
        }
        return Math.addExact(
                1,
                Math.max(
                        height(root.left()),
                        height(root.right())));
    }

    static long sumTree(Node root) {
        if (root == null) {
            return 0L;
        }
        return Math.addExact(
                (long) root.value(),
                Math.addExact(
                        sumTree(root.left()),
                        sumTree(root.right())));
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void checkEquals(
            long expected, long actual, String label
    ) {
        if (expected != actual) {
            throw new AssertionError(
                    label + ": expected " + expected
                            + ", actual " + actual);
        }
    }

    public static void main(String[] args) {
        // Factorial base case và các giá trị đã biết.
        checkEquals(1L, factorial(0), "0!");
        checkEquals(1L, factorial(1), "1!");
        checkEquals(120L, factorial(5), "5!");
        checkEquals(2_432_902_008_176_640_000L,
                factorial(20), "20!");

        boolean invalidFactorial = false;
        try {
            factorial(-1);
        } catch (IllegalArgumentException expected) {
            invalidFactorial = true;
        }
        check(invalidFactorial, "Reject negative n");

        boolean factorialOutOfRange = false;
        try {
            factorial(21);
        } catch (IllegalArgumentException expected) {
            factorialOutOfRange = true;
        }
        check(factorialOutOfRange, "Reject 21!");

        // SumArray: rỗng, một phần tử, có số âm.
        checkEquals(0L, sumArray(new int[0]), "Empty sum");
        checkEquals(7L, sumArray(new int[] {7}), "Singleton sum");
        int[] values = {3, -8, 12, 5};
        int[] original = values.clone();
        checkEquals(12L, sumArray(values), "Mixed sum");
        check(Arrays.equals(values, original),
                "No input mutation");

        // Binary search: khoảng rỗng, có/không có.
        checkEquals(-1L, binarySearch(new int[0], 8),
                "Empty search");
        int[] sorted = {1, 3, 5, 7, 9};
        checkEquals(2L, binarySearch(sorted, 5),
                "Found middle");
        checkEquals(0L, binarySearch(sorted, 1),
                "Found first");
        checkEquals(4L, binarySearch(sorted, 9),
                "Found last");
        checkEquals(-1L, binarySearch(sorted, 6),
                "Missing value");
        int[] duplicates = {1, 2, 2, 2, 3};
        int found = binarySearch(duplicates, 2);
        check(found >= 0 && found < duplicates.length
                        && duplicates[found] == 2,
                "Find one matching duplicate");

        // ƯCLN: base case b=0, bước Euclid.
        checkEquals(6L, gcdNonNegative(54L, 24L),
                "gcd 54,24");
        checkEquals(54L, gcdNonNegative(54L, 0L),
                "gcd 54,0");
        checkEquals(24L, gcdNonNegative(0L, 24L),
                "gcd 0,24");
        boolean invalidGcd = false;
        try {
            gcdNonNegative(0L, 0L);
        } catch (IllegalArgumentException expected) {
            invalidGcd = true;
        }
        check(invalidGcd, "Reject gcd(0,0) policy");

        // Lũy thừa: nhánh chẵn/lẻ, âm base.
        checkEquals(1L, powExact(9L, 0), "Power base case");
        checkEquals(1L, powExact(0L, 0), "0^0 convention");
        checkEquals(1_024L, powExact(2L, 10), "2^10");
        checkEquals(-8L, powExact(-2L, 3), "(-2)^3");
        boolean overflow = false;
        try {
            powExact(Long.MAX_VALUE, 2);
        } catch (ArithmeticException expected) {
            overflow = true;
        }
        check(overflow, "Power overflow");

        // Cây hữu hạn:       7
        //                   / \
        //                  3  11
        //                    /
        //                   9
        Node tree = new Node(
                7,
                new Node(3, null, null),
                new Node(11,
                        new Node(9, null, null),
                        null)
        );
        checkEquals(0L, countNodes(null), "Empty tree size");
        checkEquals(0L, height(null), "Empty tree height");
        checkEquals(4L, countNodes(tree), "Tree size");
        checkEquals(3L, height(tree), "Tree height");
        checkEquals(30L, sumTree(tree), "Tree sum");

        // Tính lặp lại với cùng input có nội dung ổn định.
        checkEquals(countNodes(tree), countNodes(tree),
                "Repeatable tree traversal");
        checkEquals(sumArray(values), sumArray(values),
                "Repeatable sum on unchanged input");

        System.out.println(
                "PASS: base cases, recursive steps, termination");
    }
}
```

### 12.1. Cách biên dịch và chạy

```bash
javac -encoding UTF-8 RecursionTerminationDemo.java
java RecursionTerminationDemo
```

Nếu tất cả kiểm tra đều đạt:

```text
PASS: base cases, recursive steps, termination
```

### 12.2. Vì sao dùng `private` cho lời gọi có chỉ số?

`sumFrom` và `find` mang invariant **do hàm public thiết lập**: khoảng và chỉ số hợp lệ. Caller không cần (và không nên) tự cung cấp `lo=-10` hay `index>length`. Cách tổ chức API đóng một phần không gian trạng thái sai.

### 12.3. Không tự coi mảng là bất biến

`int[]` là dữ liệu mutable. Bài mẫu **không sửa mảng**, nhưng yêu cầu caller không sửa nó **trong lúc đang duyệt**. Nếu cần một snapshot ổn định trước thay đổi đồng thời, phải thiết kế ownership, cơ chế đồng bộ hoặc copy có nguồn ổn định; `clone()` không tự tạo một bản chụp nguyên tử khi nguồn bị sửa không đồng bộ.

### 12.4. Vì sao `gcdNonNegative` dùng nonnegative input?

`Math.abs(Long.MIN_VALUE)` không thể biểu diễn thành số `long` dương; việc dùng `Math.abs` một cách máy móc có thể làm kết quả âm hoặc sai. Giới hạn rõ miền `a,b>=0` tránh lỗi này, và `a%b` với `b>0` cho số dư `0<=r<b`.

### 12.5. Quy ước `0^0=1` ở đây

Trong nhiều phép tính lập trình và đại số rời rạc, người ta chọn **`base^0=1` với mọi base, kể cả 0**, để giữ phần tử đơn vị của phép nhân và quy tắc exponentiation. Các ngữ cảnh giải tích có thể xem `0^0` là không xác định hoặc cần xét giới hạn; API phải **công bố quy ước** thay vì giả định tất cả lĩnh vực đồng ý.

### 12.6. Dùng `Math.multiplyExact`/`Math.addExact`

Hai phương thức báo `ArithmeticException` khi phép toán `long`/`int` bị tràn trong những chỗ được dùng. Đệ quy kết thúc không có nghĩa phép tính với kiểu số hữu hạn cho đúng kết quả toán học ngoài miền; đây là một **hợp đồng số học riêng**.

### 12.7. Test chứng minh điều gì?

Các kiểm tra khẳng định đầu ra của **một tập ví dụ xác định**, bao gồm base case và nhiều biên. Chúng **không tự là một chứng minh toán học** rằng mọi input hợp lệ kết thúc. Lập luận bằng độ đo giảm và quy nạp bổ sung cho test; ngược lại, test trên JVM phát hiện các vấn đề thực thi như overflow/môi trường mà chứng minh trong mô hình trừu tượng có thể không xét.

## 13. Đệ quy đuôi: lời gọi cuối cùng có giúp tránh tràn stack?

Một hàm có **đệ quy đuôi** (*tail recursion*) khi lời gọi đệ quy là thao tác cuối cùng trên đường thực thi liên quan; sau khi bài toán con trả về, **không còn phép tính nào khác trong frame hiện tại**.

So sánh:

```java
// Không ở dạng đuôi: còn phải nhân sau khi lời gọi con trả.
static long factorialRegular(int n) {
    if (n == 0) return 1L;
    return n * factorialRegular(n - 1);
}

// Dạng đuôi: tích đã được truyền vào accumulator.
static long factorialTail(int n, long acc) {
    if (n == 0) return acc;
    return factorialTail(n - 1, acc * n);
}
```

Cả hai snippet đều **giả định miền `n>=0`** và chưa xử lý overflow; chúng chỉ minh họa vị trí lời gọi. API public đầy đủ phải validate input và chính sách số học như `factorial` ở phần 12.

### 13.1. Ý tưởng của accumulator

Với `factorialTail(4,1)`:

```text
factorialTail(4, 1)
 -> factorialTail(3, 4)
 -> factorialTail(2, 12)
 -> factorialTail(1, 24)
 -> factorialTail(0, 24)
 -> 24
```

Thay vì lưu `n` trong frame để nhân lúc đi lên, ta chuyển **tích đã tính** vào tham số `acc`. Điều này thường giúp thấy rõ invariant:

> `acc` chứa phần tích đã xử lý, còn `n` cho biết phần chưa xử lý.

### 13.2. Java 8 **không bảo đảm tail-call optimization**

Điểm thực tế rất quan trọng: Java/JVM thông dụng không có bảo đảm ngôn ngữ rằng lời gọi đệ quy ở vị trí đuôi sẽ được thay bằng vòng lặp hay **tái sử dụng stack frame**. Do đó, trên Java 8:

```java
return factorialTail(n - 1, nextAcc);
```

vẫn có thể tăng call stack theo `n` và ném `StackOverflowError` với đầu vào đủ sâu. Chuyển sang đệ quy đuôi **không phải cách sửa chắc chắn** cho stack overflow trong Java.

### 13.3. Chuyển đệ quy đuôi thành vòng lặp

```java
static long factorialLoop(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("n out of range");
    }
    long acc = 1L;
    for (int i = n; i > 0; i--) {
        acc = Math.multiplyExact(acc, (long) i);
    }
    return acc;
}
```

Hàm lặp thể hiện đúng invariant của accumulator nhưng dùng **O(1) stack bổ sung**, phù hợp hơn nếu độ sâu có thể lớn.

### 13.4. Đệ quy đuôi giúp suy luận dù không được tối ưu

Đưa trạng thái tích lũy thành tham số khiến luồng dữ liệu và invariant tường minh. Tuy nhiên, trên JVM nên **chọn cơ chế thực thi phù hợp**: vòng lặp, cấu trúc dữ liệu có stack riêng, fold hoặc một biểu diễn trampoline được thiết kế đúng.

### 13.5. Trampoline là gì?

Một *trampoline* biến nhiều lời gọi đệ quy liên tiếp thành chuỗi **bước tính toán được trả dưới dạng dữ liệu**, rồi chạy chúng trong một vòng lặp ngoài. Ví dụ khái niệm:

```text
Step<A> =
    Done(A)
  | More(() -> Step<A>)

while current is More:
    current = thunk.get()

return Done.value
```

Đây là **mô hình** chứ không phải mã Java 8 chạy trực tiếp. Nó có thể tránh call stack tuyến tính nếu mọi lời gọi đệ quy được **trì hoãn thành thunk**, không gọi ngay. Đổi lại có cấp phát, chi phí điều phối và nhu cầu xử lý lỗi/hủy; đừng mặc định trampoline nhanh hoặc cần thiết cho mọi hàm đệ quy.

## 14. Fibonacci: có đủ base case vẫn có thể quá chậm

Fibonacci:

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\ (n\ge2).
\]

Một phiên bản ngây thơ:

```java
static long fibNaive(int n) {
    if (n < 0 || n > 30) {
        throw new IllegalArgumentException("demo n in 0..30");
    }
    if (n == 0) return 0L;
    if (n == 1) return 1L;
    return Math.addExact(
            fibNaive(n - 1), fibNaive(n - 2));
}
```

### 14.1. Base case và độ đo vẫn đúng

Mỗi nhánh gọi với `n-1` hoặc `n-2` khi `n>=2`. Cả hai đều nhỏ hơn `n` và không âm, nên recursion kết thúc trong mô hình toán học.

### 14.2. Vấn đề là bài toán con chồng lấp

`F(40)` liên tục tính lại `F(38)`, `F(37)` và nhiều giá trị nhỏ hơn. Số lời gọi của phiên bản ngây thơ tăng theo cấp số nhân:

\[
T(n)=T(n-1)+T(n-2)+O(1)
=\Theta(\varphi^n),
\]

với `\varphi=(1+\sqrt5)/2`. Trong khi đó, **độ sâu lớn nhất** chỉ `O(n)`. Cần phân biệt **số lời gọi** với **độ sâu stack**.

### 14.3. Memoization làm giảm lặp công việc

```java
static long fibMemo(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n in 0..92");
    }
    long[] memo = new long[n + 1];
    java.util.Arrays.fill(memo, -1L);
    return fibMemoStep(n, memo);
}

private static long fibMemoStep(int n, long[] memo) {
    if (memo[n] != -1L) {
        return memo[n];
    }
    if (n <= 1) {
        memo[n] = n;
        return memo[n];
    }
    memo[n] = Math.addExact(
            fibMemoStep(n - 1, memo),
            fibMemoStep(n - 2, memo));
    return memo[n];
}
```

Phiên bản này lưu kết quả mỗi `F(k)` trong một mảng cục bộ để không tính lại:

- **Thời gian:** `O(n)` trên miền đã chặn.
- **Bộ nhớ:** `O(n)` cho memo và `O(n)` stack sâu nhất.
- **Giá trị:** `F(92)` vừa `long` có dấu; `F(93)` vượt miền `long`.

### 14.4. Mutation cục bộ có nhất thiết phá purity?

Mảng `memo` là mutable, nhưng nó được **tạo riêng bên trong mỗi lời gọi `fibMemo`** và không được trả ra hay chia sẻ; với cùng `n` hợp lệ, hàm trả cùng kết quả, không có hiệu ứng ngoài. Đây là ví dụ **local mutation được bao kín** để giảm chi phí tính toán.

Tuy nhiên, nếu `memo` trở thành một static mutable cache chia sẻ giữa nhiều luồng, ta phải xét ownership, concurrency và chính sách invalidation riêng. Không suy rằng một helper dùng `Map`/array mutable ở bên trong tự động vô hiệu hóa mọi lập luận FP ở tầng API.

### 14.5. Vòng lặp còn giảm stack

```java
static long fibIterative(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n in 0..92");
    }
    long a = 0L;
    long b = 1L;
    for (int i = 0; i < n; i++) {
        long next = Math.addExact(a, b);
        a = b;
        b = next;
    }
    return a;
}
```

**Cẩn trọng:** phiên bản vòng lặp trên với `n=92` có lỗi biên do tính thêm `F(93)` ở **lần cập nhật cuối** và có thể tràn, dù `F(92)` vẫn vừa `long`. Đây là một ví dụ về việc chỉ chọn **điều kiện kết thúc vòng lặp đúng** là chưa đủ: invariant và giá trị trung gian cần nằm trong miền số. Phiên bản sửa:

```java
static long fibIterativeSafe(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n in 0..92");
    }
    if (n == 0) return 0L;
    long prev = 0L;
    long current = 1L;
    for (int i = 2; i <= n; i++) {
        long next = Math.addExact(prev, current);
        prev = current;
        current = next;
    }
    return current;
}
```

Hàm cuối có **thời gian `O(n)`, stack `O(1)`**, chỉ tạo đến `F(n)`. Việc minh họa cả lỗi biên giúp nhớ rằng **kết thúc, kết quả và overflow phải được kiểm tra độc lập**.

## 15. Đệ quy tương hỗ: điều kiện kết thúc của cả chu trình

Hai hàm có thể gọi nhau:

```java
static boolean isEven(int n) {
    if (n < 0) throw new IllegalArgumentException();
    if (n == 0) return true;
    return isOdd(n - 1);
}

static boolean isOdd(int n) {
    if (n < 0) throw new IllegalArgumentException();
    if (n == 0) return false;
    return isEven(n - 1);
}
```

### 15.1. Lập luận về độ đo chung

Chọn `\mu(n)=n` cho **cả hai hàm**. Mỗi bước luân phiên chuyển từ `isEven(n)` sang `isOdd(n-1)` hoặc ngược lại; `n` giảm và có cơ sở 0 ở **cả hai phía**.

```text
isEven(3)
 -> isOdd(2)
 -> isEven(1)
 -> isOdd(0)
 -> false
```

### 15.2. Nếu một hàm không giảm

```java
static boolean badEven(int n) {
    if (n == 0) return true;
    return badOdd(n);
}

static boolean badOdd(int n) {
    if (n == 0) return false;
    return badEven(n);
}
```

Với `n>0`, cặp lời gọi quay lại trạng thái ban đầu: `badEven(n) → badOdd(n) → badEven(n)`. Dù **mỗi hàm** có base case, không có độ đo giảm qua chu trình. Đây là ví dụ về **lỗi termination của hệ nhiều hàm**.

### 15.3. Có nên dùng hai hàm đệ quy để kiểm tra chẵn lẻ?

Trong production Java, `n % 2 == 0` thường đơn giản hơn, không có overhead recursion và hoạt động cho cả số âm theo điều kiện chẵn lẻ toán học. Đệ quy tương hỗ ở đây nhằm dạy **lập luận chung cho nhiều hàm**, không phải khuyến nghị dùng nó thay toán tử số học.

## 16. Đệ quy trên cấu trúc dữ liệu bất biến và fold

Một danh sách có thể được định nghĩa đệ quy:

```text
List<A> = Empty | Cons(head:A, tail:List<A>)
```

Tổng một danh sách:

\[
\operatorname{sum}(Empty)=0,
\]

\[
\operatorname{sum}(Cons(x,xs))
=x+\operatorname{sum}(xs).
\]

Hàm này có ba yếu tố rất rõ:

- **Cơ sở:** Empty → 0.
- **Bước:** cộng head vào tổng tail.
- **Độ đo:** số phần tử trong danh sách giảm 1 qua tail.

### 16.1. Mẫu đệ quy trở thành fold

Thay tổng bằng phép kết hợp tổng quát:

\[
\operatorname{foldRight}(Empty,z,f)=z,
\]

\[
\operatorname{foldRight}(Cons(x,xs),z,f)
=f\big(x,\operatorname{foldRight}(xs,z,f)\big).
\]

`z` là giá trị cơ sở; `f` là hàm kết hợp. Nhiều thuật toán đệ quy trên danh sách có thể được nhìn như một dạng **fold**. Điều này cho phép **tái sử dụng khung duyệt** thay vì viết lại base/step cho từng phép tính.

### 16.2. Fold không loại bỏ mọi điều kiện kết thúc

Một implementation `foldRight` đệ quy vẫn có thể tiêu tốn `O(n)` stack, tùy cách hiện thực. Trong Java 8, `Stream.reduce` hoặc vòng lặp duyệt collection có thể phù hợp hơn với List rất lớn. Tên `fold` không tự bảo đảm không tràn stack, không tự tạo lazy evaluation và không cho phép phép toán không kết hợp được dùng trong parallel reduction.

### 16.3. Kết hợp với hàm bậc cao

```java
static <A, R> R foldRight(
        java.util.List<A> list,
        int index,
        R base,
        java.util.function.BiFunction<A, R, R> combine
) {
    if (index == list.size()) return base;
    return combine.apply(
            list.get(index),
            foldRight(list, index + 1, base, combine));
}
```

Đây là một **khung học thuật** cho List có random access hiệu quả (ví dụ `ArrayList`). Nếu gọi với index sai hoặc List bị sửa trong lúc duyệt thì hợp đồng không bảo đảm; với `LinkedList`, `get(index)` có thể mất `O(n)` mỗi bước, làm tổng thời gian `O(n^2)`. Stack vẫn `O(n)`.

Ví dụ:

```java
java.util.List<Integer> nums =
        java.util.Arrays.asList(2, 3, 4);

int sum = foldRight(nums, 0, 0, Integer::sum);
int product = foldRight(nums, 0, 1, (x, acc) -> x * acc);
// sum=9, product=24 trên các số nhỏ này.
```

**Cảnh báo:** generic fold trên `Integer` có semantics overflow `int` Java; nếu số học chính xác là yêu cầu, dùng kiểu phù hợp hoặc `Math.addExact`/`Math.multiplyExact`. Một mẫu trừu tượng không tự chọn chính sách số học cho domain.

### 16.4. Đệ quy và dữ liệu bất biến

Một cây/list bất biến giúp bài toán con không bị sửa bất ngờ từ nơi khác trong lúc xử lý. Tuy vậy, một lời gọi `foldRight` vẫn có thể chứa callback `combine` đọc global state hoặc làm I/O. **Bất biến của input** và **tính thuần khiết của callback** là hai giả thiết riêng.

## 17. Độ sâu stack khác số lời gọi và thời gian chạy

Khi phân tích recursion, cần đo ít nhất ba đại lượng:

1. **Số lời gọi:** Tổng số lần một hàm hoặc các hàm con được kích hoạt.
2. **Độ sâu cực đại:** Số lời gọi chưa trả kết quả đồng thời trên một đường từ gốc xuống lá.
3. **Công việc trên mỗi lời gọi:** Số phép tính, cấp phát, sao chép, I/O hoặc duyệt thêm.

Chúng không luôn tăng giống nhau.

### 17.1. Bảng so sánh

| Thuật toán | Số lời gọi / thời gian | Độ sâu stack | Ghi chú |
|---|---|---|---|
| Giai thừa giảm 1 | `O(n)` | `O(n)` | Mỗi bước một bài toán con |
| Tổng mảng theo index | `O(n)` | `O(n)` | Mỗi phần tử một bước |
| Tìm kiếm nhị phân | `O(log n)` | `O(log n)` | Chỉ gọi một nửa khoảng |
| ƯCLN Euclid | `O(log M)` trong giới hạn thông thường, `M=max(a,b)` | `O(log M)` | Số dư giảm nhanh, không nhất thiết giảm một đơn vị |
| Fibonacci ngây thơ | `\Theta(\varphi^n)` | `O(n)` | Nhiều bài toán con trùng |
| Fibonacci memoization | `O(n)` | `O(n)` | Có bảng nhớ kết quả |
| Đếm node cây không chia sẻ | `O(N)` | `O(h)` | `N` node, `h` độ cao |
| Duyệt cây lệch hoàn toàn | `O(N)` | `O(N)` | Một chuỗi node dài |
| Lũy thừa bình phương liên tiếp | `O(log e)` với `e>0` | `O(log e)` | Một lời gọi với `e/2` |

Đối với `gcd`, cách phát biểu chặt là số bước Euclid có chặn logarit theo **độ lớn các số dương**; bảng dùng ký hiệu `M` để so sánh đơn giản. Nếu input `(0,0)`, bài học chọn từ chối trước khi gọi đệ quy.

### 17.2. Một cây có hai nhánh không tự có độ phức tạp mũ

`countNodes(left)+countNodes(right)` có hai lời gọi đệ quy, nhưng nếu hai cây con **không chia sẻ node** thì tổng số node được thăm chỉ `N`. Ngược lại, Fibonacci ngây thơ tính `F(k)` nhiều lần ở các nhánh khác nhau, nên số lời gọi có thể tăng theo cấp số nhân.

### 17.3. Chi phí tạo cấu trúc ở mỗi lời gọi

Một thuật toán:

```java
// Pseudocode, cắt mảng tại mỗi bước:
return first(array) + sum(copyOfRange(array, 1, length));
```

có thể tiêu tốn `O(n^2)` thời gian **do copy**, dù chỉ có `n` lời gọi đệ quy. Sử dụng **index** hoặc cấu trúc có thao tác lấy tail phù hợp giúp tránh copy không cần thiết. Độ phức tạp phải tính cả công việc tạo bài toán con, không chỉ số lần gọi.

## 18. StackOverflowError: giới hạn tài nguyên khác tính không kết thúc

Một chương trình có thể có độ đo giảm hoàn hảo nhưng vẫn ném `StackOverflowError` trên JVM:

```java
static int countdown(int n) {
    if (n == 0) return 0;
    return countdown(n - 1);
}
```

Với `n>=0`, thuật toán giảm đến 0 sau hữu hạn bước về mặt toán học. Nhưng nếu n đủ lớn, số frame có thể vượt giới hạn stack của thread **trước khi đến base case**.

### 18.1. Tại sao không thể nói “đã có base case thì an toàn”?

Giới hạn stack phụ thuộc:

- Cấu hình JVM và kích thước stack mỗi thread.
- Mức tối ưu của compiler/JIT.
- Kiểu/cấu trúc frame và chuỗi lời gọi hiện tại.
- Thư viện/thành phần được gọi bên trong recursion.

**Không có một ngưỡng độ sâu duy nhất** đúng cho mọi máy, JDK, nền tảng hoặc call stack hiện có.

### 18.2. Đừng dùng `StackOverflowError` làm cơ chế kết thúc

Một anti-pattern:

```java
try {
    infiniteRecursion();
} catch (StackOverflowError error) {
    // Coi như đã xử lý hết dữ liệu: SAI.
}
```

`StackOverflowError` là lỗi tài nguyên nghiêm trọng, không chứng minh bài toán đã được xử lý xong. Nó có thể làm chương trình mất trạng thái/độ tin cậy và không phải một tín hiệu nghiệp vụ hợp lệ.

### 18.3. Phân biệt vòng lặp vô hạn và tràn stack

- **Không kết thúc logic:** Không có chứng minh độ đo giảm; một trạng thái có thể lặp mãi hoặc đi xa khỏi cơ sở.
- **Kết thúc logic nhưng tràn stack:** Có hữu hạn lời gọi theo toán học, nhưng quá sâu với JVM hiện tại.
- **Kết thúc logic nhưng quá chậm:** Fibonacci ngây thơ có thời gian theo hàm mũ và không xử lý xong trong thời gian chấp nhận được.
- **Kết thúc nhưng sai:** Base case hoặc phép kết hợp sai.

Mỗi lỗi cần giải pháp khác nhau.

### 18.4. Chọn cách triển khai theo độ sâu dự kiến

Nếu chiều dài đầu vào có thể hàng triệu phần tử:

```java
static long sumLoop(int[] values) {
    Objects.requireNonNull(values, "values");
    long total = 0L;
    for (int value : values) {
        total = Math.addExact(total, (long) value);
    }
    return total;
}
```

Vòng lặp có `O(n)` thời gian và `O(1)` stack bổ sung. Nó vẫn có chính sách số học rõ, không làm I/O, không sửa mảng và có hành vi xác định với một mảng ổn định.

### 18.5. Duyệt cây sâu bằng stack tường minh

Với cây nhị phân rất sâu, có thể dùng `Deque<Node>` ở heap để quản lý các node chờ xử lý. Điều này chuyển trách nhiệm quản lý từ **call stack ngầm của JVM** sang **cấu trúc dữ liệu tường minh**; nó không tự giảm tổng bộ nhớ xuống 0, nhưng tránh giới hạn độ sâu lời gọi theo stack thread.

Một ví dụ duyệt node:

```java
static int countNodesIterative(Node root) {
    if (root == null) return 0;
    java.util.Deque<Node> stack =
            new java.util.ArrayDeque<>();
    stack.push(root);
    int count = 0;

    while (!stack.isEmpty()) {
        Node node = stack.pop();
        count = Math.addExact(count, 1);
        if (node.right() != null) {
            stack.push(node.right());
        }
        if (node.left() != null) {
            stack.push(node.left());
        }
    }
    return count;
}
```

Đây là ví dụ dùng `Node` trong chương trình ở phần 12. Với một cây thật không chia sẻ node/cycle, kết quả bằng `countNodes`. Với đồ thị có cycle, kể cả stack tường minh vẫn phải có `visited` phù hợp.

## 19. Những lỗi thường gặp trong điều kiện dừng

| Phản mẫu | Vì sao nguy hiểm? | Cách sửa |
|---|---|---|
| Không có base case | Không có nhánh trả trực tiếp | Xác định trường hợp nhỏ nhất theo đặc tả |
| Base case không thể đạt tới | Bước đệ quy đi sai hướng | Chọn độ đo giảm |
| Base case sai giá trị | Kết thúc nhưng kết quả sai | Suy từ phần tử đơn vị/định nghĩa |
| Chỉ xử lý `n==1` | Bỏ sót `n=0` hoặc số âm | Rõ miền đầu vào và các trường hợp cơ sở |
| `return f(n)` | Không giảm độ đo | Biến đổi sang trạng thái nhỏ hơn |
| `return f(n-2)` với cơ sở `n==0` | `n` lẻ có thể vượt qua 0 | Thêm cơ sở phù hợp hoặc đổi bước |
| `index > length` thay vì `==length` | Có thể đọc phần tử ngoài biên | Giữ invariant `0<=index<=length` |
| Binary search dùng `mid` ở nhánh phải | Khoảng có thể không thu hẹp | Dùng `mid+1` khi đã loại `a[mid]` |
| Bài toán có hai nhánh nhưng một nhánh không giảm | Lời gọi gốc có thể treo | Chứng minh giảm cho **mọi nhánh** |
| Duyệt object graph có cycle như cây | Quay lại node cũ vô hạn | Kiểm tra cấu trúc/visited |
| Input âm không validate | Độ đo `n>=0` không áp dụng | Xác định miền và báo lỗi |
| Phép nhân bị tràn | Trả giá trị sai dù dừng | Kiểu số/chính sách overflow phù hợp |
| Đệ quy đuôi được coi đã tối ưu | Java có thể vẫn tràn stack | Dùng vòng lặp/trampoline khi cần |
| Fibonacci ngây thơ với n lớn | Tính trùng bài toán con mũ | Memoization/iteration |
| “Bắt” `StackOverflowError` làm kết quả | Không xử lý xong thuật toán | Chọn thuật toán phù hợp trước |

### 19.1. Khi có lỗi, hãy tìm **độ đo** đầu tiên

Nếu một hàm lặp vô hạn, đừng vội thêm `if` “phòng thân”. Hãy ghi một dãy lời gọi cụ thể:

```text
f(5) -> f(3) -> f(1) -> f(-1) -> ...
```

Sau đó hỏi:

1. Độ đo nào đáng ra phải giảm?
2. Nó có luôn không âm không?
3. Base case nào đáng lẽ phải chặn ở `n=1` hoặc trước khi vượt 0?
4. Có input ngoài miền chưa bị từ chối không?

Một điều kiện chặn được **một ví dụ lỗi** chưa chắc là chứng minh đúng cho toàn miền.

### 19.2. Kiểm tra “đúng trước khi gọi”

Nếu lời gọi đệ quy xử lý `a[index]`, bảo đảm rằng:

- `index` nằm trong miền hợp lệ khi đọc.
- Base case xử lý vùng rỗng trước phép đọc.
- Giá trị index được cập nhật không tràn/giảm sai.
- Lời gọi con vẫn giữ invariant.

Các lỗi ở vùng ranh giới thường xuất hiện trước tiên với input rỗng hoặc một phần tử.

## 20. Quy trình chứng minh kết thúc có thể áp dụng lại

Với một hàm đệ quy mới, hãy thực hiện các bước sau.

### Bước 1 — Xác định miền dữ liệu

Ví dụ:

```text
n thuộc N0
0 <= index <= array.length
0 <= lo <= hi <= array.length
Tree hữu hạn, không có cycle
```

Nếu dữ liệu đầu vào có thể không thỏa miền, quyết định **validate hay trả lỗi**, không bí mật giả định luôn hợp lệ.

### Bước 2 — Viết base case và kết quả trực tiếp

```text
factorial(0) -> 1
sumFrom(a, length) -> 0
search(a, lo, hi) khi lo >= hi -> -1
countNodes(null) -> 0
```

Đặt câu hỏi: “Đây có đúng là kết quả theo đặc tả khi **không còn gì để xử lý** không?”

### Bước 3 — Chọn bài toán con nhỏ hơn

```text
n       -> n - 1
index   -> index + 1
[lo,hi) -> [lo,mid) hoặc [mid+1,hi)
tree    -> tree.left và tree.right
```

Từ “nhỏ hơn” cần một **định nghĩa**, không chỉ là cảm giác.

### Bước 4 — Chọn hàm xếp hạng

```text
mu(n)          = n
mu(array,index)= length - index
mu(lo,hi)      = hi - lo
mu(tree)       = số node trong cây
```

Nêu rõ `mu>=0` trên miền hợp lệ.

### Bước 5 — Chứng minh giảm nghiêm ngặt

Với mỗi lời gọi con chưa thuộc cơ sở, chứng minh:

\[
0\le \mu(child)<\mu(parent).
\]

Nếu có nhiều nhánh, cần kiểm tra **từng nhánh**. Nếu một nhánh giữ nguyên độ đo, phải tìm độ đo khác có nghĩa hoặc sửa thuật toán.

### Bước 6 — Chứng minh kết quả khi đi lên

Giả sử các lời gọi con trả kết quả đúng. Kiểm tra `combine` có tạo đúng kết quả cha không. Đây là phần **quy nạp về tính đúng**, không thể thay bằng chứng minh độ đo giảm.

### Bước 7 — Kiểm tra giới hạn của mô hình thực thi

Trong Java:

- Độ sâu có vượt giới hạn call stack không?
- Số lời gọi có quá lớn về thời gian không?
- Có overflow `int/long` không?
- Có copy collection ở mỗi frame gây tốn bộ nhớ không?
- Có nguồn dữ liệu mutable/concurrent làm invariant mất ổn định không?

Nếu bài toán chạy trên dữ liệu lớn, cân nhắc vòng lặp hoặc cấu trúc dữ liệu có độ sâu thấp hơn. **Chứng minh dừng là cần thiết nhưng không đủ cho tính khả thi.**

## 21. Kiểm thử base case và tiến triển có hệ thống

Test cần **phân loại trường hợp**, thay vì chỉ thử đầu vào “đẹp”.

### 21.1. Ma trận test

| Nhóm | Ca thử | Điều cần xác nhận |
|---|---|---|
| Base case trực tiếp | `factorial(0)` | Trả đúng 1, không gọi tiếp |
| Ngay sau base | `factorial(1)` | Bước nhân đúng |
| Giá trị nhỏ | `factorial(5)` | 120 |
| Biên số học | `factorial(20)`, `factorial(21)` | 20! đúng, 21 bị từ chối |
| Ngoài miền | `factorial(-1)` | Báo lỗi đầu vào |
| Cấu trúc rỗng | Mảng rỗng, cây rỗng | Tổng/đếm/chiều cao cơ sở |
| Một phần tử | `sumArray([7])` | Không bỏ sót cuối |
| Có số âm | `sumArray([3,-8,12,5])` | 12 |
| Khoảng rỗng | Binary search mảng rỗng | -1 |
| Một phần tử tìm thấy | `binarySearch([5],5)` | 0 |
| Một phần tử không thấy | `binarySearch([5],4)` | -1 |
| Phần tử đầu/cuối | Tìm 1 hoặc 9 trong `[1,3,5,7,9]` | Đúng index |
| Khóa trùng | `[1,2,2,2,3]` | Vị trí trả về chứa 2 |
| ƯCLN cơ sở | `gcd(54,0)` | 54 |
| ƯCLN input 0 | `gcd(0,24)` | 24 |
| ƯCLN không định nghĩa | `gcd(0,0)` | Chính sách từ chối |
| Cây lệch | Chuỗi node về một phía | Count/height đúng |
| Cây cân bằng | Hai nhánh có nhiều node | Không bỏ sót nhánh |

### 21.2. Test “cơ sở có thể đạt được” bằng ví dụ đối xứng

Với tổng mảng theo index, nên test:

```text
[]        -> 0
[7]       -> 7
[7, 8]    -> 15
[-3, 3]   -> 0
```

Nếu base case dùng `index == length-1`, test rỗng/một phần tử sẽ dễ phát hiện lỗi. Nếu bước dùng `index+2`, test hai phần tử/ba phần tử có thể phơi bày lỗi bỏ qua.

### 21.3. Test độ đo bằng instrumentation trong môi trường thử nghiệm

Để kiểm tra một trường hợp cụ thể, có thể ghi dãy input:

```text
binarySearch:
  [0, 9) length 9
  [5, 9) length 4
  [5, 7) length 2
  [5, 6) length 1
  base / found
```

Kiểm tra `length` giảm. Tuy nhiên, ghi log cho vài input **không chứng minh** mọi đường sẽ giảm; vẫn cần lập luận trên bất đẳng thức của `lo,mid,hi`.

### 21.4. Test với expected độc lập

`sumArray([3,-8,12,5])` mong đợi 12 phải được tính từ phép cộng tay hoặc một implementation độc lập đơn giản, không dùng chính `sumArray` để tạo expected. Tương tự, `factorial(5)=120`, `gcd(54,24)=6` và số node cây phải được xác nhận độc lập.

### 21.5. Property-based testing

Trên các miền có chặn và không tràn:

- `factorial(n) = n × factorial(n-1)` với `1<=n<=20`.
- `sumArray(concat(a,b)) = sumArray(a)+sumArray(b)` khi số học chính xác trong miền.
- Nếu `binarySearch(a,x)` trả `i>=0` thì `a[i]==x`.
- Nếu `binarySearch` trả `-1` trên mảng đã sắp xếp, không có phần tử bằng `x`.
- `gcd(a,b)` chia hết cả hai với `a,b>=0`, không đồng thời 0; tính chất lớn nhất được test thêm với oracle phù hợp.
- `countNodes(new Node(v,l,r)) = 1+countNodes(l)+countNodes(r)` với cây hữu hạn.
- `height(root)>=0` và với node không rỗng, `height(root)>height(left/right)` theo định nghĩa đếm node.

**Không dùng property trên input ngoài miền** mà không dự kiến exception; nếu dùng số học hữu hạn, test cần tính đến overflow của phía expected cũng như phía actual.

### 21.6. Kiểm thử không thể chứng minh không tràn stack trên mọi JVM

Một test `sumArray` với 100 phần tử pass không có nghĩa phiên bản đệ quy an toàn cho 10 triệu phần tử. Tài nguyên JVM, độ sâu thread stack và cấu trúc lời gọi thay đổi. Cần phân tích `O(depth)` và chọn giải pháp có chặn thực tế.

## 22. Bài thực hành có hướng dẫn: kiểm tra chuỗi đối xứng

**Đề bài.** Cho một chuỗi chỉ gồm ký tự ASCII. Hãy kiểm tra chuỗi có đọc giống nhau từ trái sang phải và từ phải sang trái không, ví dụ `"abba"` và `"racecar"`. Chấp nhận chuỗi rỗng là đối xứng; **phân biệt chữ hoa/thường** và không bỏ khoảng trắng. Hạn chế thứ nhất là một quyết định đơn giản hóa để tập trung vào điều kiện kết thúc.

### 22.1. Chặng A — Định nghĩa miền và kết quả

Đầu vào `text`:

- Không được null.
- Chỉ gồm ký tự ASCII (mỗi ký tự có mã từ `0` đến `127`).
- Không cần normalize case hoặc Unicode.

Kết quả là `boolean`:

```text
""         -> true
"a"        -> true
"abba"     -> true
"abcba"    -> true
"abca"     -> false
"Aa"       -> false
"a b a"    -> true (vì các vị trí đối xứng bằng nhau)
```

### 22.2. Chặng B — Chọn biểu diễn trạng thái

Thay vì tạo một chuỗi con mới ở mỗi bước, chọn hai chỉ số:

```text
lo: ký tự đầu đang xét (bao gồm)
hi: vị trí sau ký tự cuối đang xét (không bao gồm)
```

Khoảng đang xử lý là `[lo,hi)`, với invariant:

\[
0\le lo\le hi\le text.length().
\]

### 22.3. Chặng C — Trường hợp cơ sở

Nếu khoảng còn 0 hoặc 1 ký tự, không có cặp đối xứng nào phải kiểm tra:

```java
if (hi - lo <= 1) {
    return true;
}
```

Đây là **base case đúng theo đặc tả**: chuỗi rỗng hoặc một ký tự luôn đối xứng.

### 22.4. Chặng D — Bước đệ quy

Nếu có ít nhất hai ký tự:

1. So sánh ký tự `text.charAt(lo)` và `text.charAt(hi-1)`.
2. Nếu khác, trả `false` ngay (không cần gọi đệ quy).
3. Nếu bằng, bài toán con chỉ còn khoảng `[lo+1,hi-1)`.

```java
private static boolean palindromeStep(
        String text, int lo, int hi
) {
    if (hi - lo <= 1) {
        return true;
    }
    if (text.charAt(lo) != text.charAt(hi - 1)) {
        return false;
    }
    return palindromeStep(text, lo + 1, hi - 1);
}
```

### 22.5. Chặng E — Chứng minh kết thúc

Chọn:

\[
\mu(lo,hi)=hi-lo.
\]

Mỗi bước gọi đệ quy chỉ xảy ra khi `hi-lo>=2`. Khoảng mới:

\[
(hi-1)-(lo+1)=(hi-lo)-2.
\]

Vậy độ đo giảm đúng 2, vẫn không âm, và sau hữu hạn bước đạt độ dài 0 hoặc 1. Nếu gặp cặp ký tự khác nhau, hàm còn **kết thúc sớm** bằng `false`.

### 22.6. Chặng F — API Java 8 hoàn chỉnh

```java
public final class AsciiPalindrome {
    private AsciiPalindrome() {}

    public static boolean isPalindrome(String text) {
        java.util.Objects.requireNonNull(text, "text");

        for (int i = 0; i < text.length(); i++) {
            if (text.charAt(i) > 127) {
                throw new IllegalArgumentException(
                        "Only ASCII is supported");
            }
        }
        return check(text, 0, text.length());
    }

    private static boolean check(String text, int lo, int hi) {
        if (hi - lo <= 1) return true;
        if (text.charAt(lo) != text.charAt(hi - 1)) {
            return false;
        }
        return check(text, lo + 1, hi - 1);
    }

    public static void main(String[] args) {
        String[] yes = {"", "a", "abba", "abcba", "a b a"};
        String[] no = {"ab", "abca", "Aa"};

        for (String sample : yes) {
            if (!isPalindrome(sample)) {
                throw new AssertionError(sample);
            }
        }
        for (String sample : no) {
            if (isPalindrome(sample)) {
                throw new AssertionError(sample);
            }
        }
        System.out.println("PASS: ASCII palindrome");
    }
}
```

Lưu trong `AsciiPalindrome.java` nếu muốn chạy riêng:

```bash
javac -encoding UTF-8 AsciiPalindrome.java
java AsciiPalindrome
```

### 22.7. Phân tích hiệu năng và giới hạn

- **Thời gian:** `O(n)` vì duyệt validation `n` ký tự và so sánh tối đa `n/2` cặp.
- **Độ sâu stack:** `O(n)` theo độ dài chuỗi, khoảng `n/2` frame ở trường hợp xấu nhất.
- **Bộ nhớ dữ liệu mới:** `O(1)` ngoài call stack; không tạo substring trung gian.
- **Giới hạn thực tế:** Chuỗi quá dài vẫn có thể tràn stack trên Java. Một vòng lặp hai con trỏ là lựa chọn hiệu quả hơn khi phải xử lý văn bản dài.
- **Unicode:** So sánh `charAt` hoạt động theo **UTF-16 code unit**, không tự nhận biết ký tự ghép, grapheme cluster hoặc canonical equivalence. Bài giới hạn ASCII để không nhầm đệ quy với bài toán chuẩn hóa ngôn ngữ.

### 22.8. Bài mở rộng

1. Viết phiên bản vòng lặp với hai con trỏ, chứng minh tương đương trên ASCII.
2. Cho phép bỏ dấu cách theo chính sách rõ (chỉ dấu cách ASCII hay mọi whitespace?).
3. Thiết kế phiên bản không phân biệt hoa/thường với quy tắc canonical hóa được kiểm thử.
4. Nếu cần Unicode đầy đủ, xác định **đơn vị so sánh** trước khi code (code point, grapheme hay chuỗi đã normalize).
5. Viết property: đảo ngược một chuỗi ASCII và so sánh với chính nó là oracle cho palindrome, nhưng cần bảo vệ các điều kiện về độ dài/chi phí xây chuỗi.

## 23. Đánh giá một lời giải đệ quy trước khi đưa vào hệ thống

Một buổi review không nên dừng ở câu “đã có base case”. Hãy kiểm tra cả ba lớp:

### 23.1. Lớp ngữ nghĩa

- Input hợp lệ là gì?
- Base case trả đúng theo định nghĩa?
- Bước đệ quy giữ đúng quan hệ bài toán gốc/bài toán con?
- Có bỏ sót hoặc đếm lặp dữ liệu không?
- Hàm có phụ thuộc trạng thái ẩn hoặc sửa dữ liệu nguồn không?

### 23.2. Lớp kết thúc

- Có chọn được một độ đo không âm?
- Độ đo giảm **nghiêm ngặt** với mọi lời gọi con?
- Có nhánh nào đi qua base case mà không dừng không?
- Với nhiều hàm gọi lẫn nhau, cả chu trình có tiến triển không?
- Có cấu trúc chứa chu trình hoặc reference trỏ ngược không?

### 23.3. Lớp thực thi Java

- Độ sâu stack tệ nhất là bao nhiêu?
- Có cần chuyển sang vòng lặp hoặc stack tường minh không?
- Có tràn số, cấp phát nhiều, copy cấu trúc hay tính lại bài toán con không?
- Có validation đầu vào và exception policy cụ thể không?
- Nếu dùng `List`/array/graph mutable, có snapshot/ownership và đồng bộ phù hợp không?

### 23.4. Template review rút gọn

```text
BÀI TOÁN:
  Hàm phải tính gì, trên miền dữ liệu nào?

BASE CASE:
  Khi nào trả trực tiếp và trả giá trị nào?

RECURSIVE STEP:
  Bài toán con là gì?
  Kết quả con được kết hợp ra sao?

TERMINATION:
  Độ đo mu(state) là gì?
  Vì sao 0 <= mu(child) < mu(parent)?

CORRECTNESS:
  Nếu bài toán con đúng, vì sao bài toán cha đúng?

RESOURCE:
  Thời gian? Độ sâu stack? Overflow? Memory?

TEST:
  Cơ sở, ngay sau cơ sở, biên, input sai,
  cấu trúc rỗng, một phần tử, nhánh đặc biệt.
```

### 23.5. Một thiết kế tốt có thể chọn **không đệ quy**

Nếu dữ liệu thực tế có hàng triệu phần tử tuyến tính, một vòng lặp hoặc fold theo cách cài đặt không tăng stack thường an toàn và nhanh hơn. Tư duy đệ quy vẫn có ích: nó giúp xác định **trường hợp rỗng, bước xử lý một phần tử và invariant tiến triển**.

### 23.6. Một design có nhiều base case chưa chắc đúng

Người viết có thể thêm hàng loạt:

```java
if (n == 0) return ...
if (n == 1) return ...
if (n < 0) return ...
```

nhưng nếu không giải thích **vì sao mỗi kết quả ấy thuộc định nghĩa** hoặc các đường gọi nào dẫn tới nó, code vẫn có thể sai. Độ đo giảm và đặc tả chính là công cụ để phân biệt **điều kiện dừng có căn cứ** với **miếng vá thử-sai**.

## 24. Bài tập tự kiểm tra

Hãy thử trả lời bằng **trường hợp cơ sở, bước đệ quy và một độ đo giảm cụ thể**; đừng chỉ đoán kết quả. Những đoạn mã rút gọn không có validation được dùng để yêu cầu bạn **phát hiện phần hợp đồng còn thiếu**.

**Câu 1.** Đệ quy là gì? Vì sao một hàm gọi lại chính nó chưa đủ để kết luận chương trình đúng?

**Câu 2.** Phân biệt base case, recursive step và termination condition bằng ví dụ `sumTo(n)`.

**Câu 3.** Với `factorial(0)`, vì sao phải trả `1` chứ không phải `0`?

**Câu 4.** Phân tích:

```java
static int f(int n) {
    if (n == 0) return 0;
    return f(n + 1);
}
```

Với `n=3`, vấn đề về termination là gì?

**Câu 5.** Hàm `factorial(n)` có cơ sở `n==0` và gọi `factorial(n-1)`. Điều gì xảy ra nếu `n=-1` và không có input validation?

**Câu 6.** Phát biểu hai nghĩa vụ riêng: **partial correctness** và **termination**.

**Câu 7.** Nêu một độ đo giảm cho `factorial(n)` trên miền `n>=0`. Vì sao nó dẫn tới base case?

**Câu 8.** Tính `factorial(4)` bằng sơ đồ lời gọi và kết quả trả lên. Có bao nhiêu frame từ `factorial(4)` đến `factorial(0)`?

**Câu 9.** Nếu `factorial(0)` trả `0` nhưng bước đệ quy vẫn nhân `n * factorial(n-1)`, hàm có dừng không? Nó có đúng không?

**Câu 10.** Một hàm dùng `return f(n-2)` với base case chỉ `n==0`. Vì sao `n=5` là phản ví dụ về termination?

**Câu 11.** `sumFrom(array,index)` với base case `index==array.length` cần giữ invariant nào cho `index`?

**Câu 12.** Độ đo giảm của `sumFrom` là gì? Khi gọi `index+1`, độ đo thay đổi thế nào?

**Câu 13.** Vì sao `sumArray([])` nên trả `0` thay vì ném lỗi chỉ vì mảng không có phần tử?

**Câu 14.** Đặt base case `index==length-1` và trả `0` sẽ gây lỗi gì khi tính tổng mảng?

**Câu 15.** Phân biệt số lời gọi, độ sâu call stack và thời gian chạy. Chúng có luôn cùng bậc tăng trưởng không?

**Câu 16.** Trong `binarySearch` trên khoảng `[lo,hi)`, ý nghĩa của base case `lo>=hi` là gì?

**Câu 17.** Vì sao nhánh phải của tìm kiếm nhị phân dùng `mid+1` mà không phải `mid` khi đã xác nhận `a[mid]!=target`?

**Câu 18.** Chọn độ đo giảm cho tìm kiếm nhị phân và giải thích vì sao hai nhánh đều làm nó giảm.

**Câu 19.** Tìm kiếm nhị phân có đúng trên mảng chưa sắp xếp không? Đây là điều kiện kết thúc hay tiền điều kiện tính đúng?

**Câu 20.** Với mảng tăng dần có nhiều phần tử trùng `target`, thuật toán mẫu bảo đảm trả vị trí đầu tiên hay chỉ một vị trí phù hợp?

**Câu 21.** Chỉ ra base case và độ đo của thuật toán Euclid `gcd(a,b) = gcd(b,a%b)` với `a,b>=0`, `b>0`.

**Câu 22.** Tính thủ công `gcd(54,24)` qua các lời gọi. Vì sao `gcd(0,0)` bị từ chối trong API bài học?

**Câu 23.** Đệ quy cây `countNodes(node) = 1 + countNodes(left) + countNodes(right)` có base case nào? Có phải thời gian của nó luôn là hàm mũ do gọi hai nhánh không?

**Câu 24.** Nếu một node của object graph trỏ ngược về tổ tiên, điều gì xảy ra khi dùng `countNodes` như trên? Cần mở rộng thuật toán thế nào?

**Câu 25.** Nếu chiều cao cây được định nghĩa bằng **số node** trên đường dài nhất, cây rỗng và cây một node có chiều cao bao nhiêu?

**Câu 26.** Định nghĩa đệ quy của Fibonacci cần những trường hợp cơ sở nào? Vì sao phiên bản ngây thơ có thể rất chậm dù nó kết thúc?

**Câu 27.** Phân biệt `O(n)` stack và `O(2^n)` số công việc bằng một ví dụ cụ thể.

**Câu 28.** Memoization làm thay đổi điều gì trong Fibonacci? Mảng memo cục bộ có nhất thiết làm API có hiệu ứng ngoài không?

**Câu 29.** Trong Java 8, đệ quy đuôi có được **bảo đảm** chuyển thành vòng lặp để tiết kiệm stack không?

**Câu 30.** Hai cách:

```java
return n * factorial(n - 1);
return factorialTail(n - 1, acc * n);
```

cách nào ở vị trí đuôi? Vì sao?

**Câu 31.** Một thuật toán giảm `n` xuống 0 sau một triệu lời gọi. Có thể khẳng định nó an toàn về tài nguyên trên mọi JVM không?

**Câu 32.** Có nên dùng `catch (StackOverflowError)` để coi như đệ quy đã hoàn thành hoặc trả một kết quả mặc định không?

**Câu 33.** Một hàm đệ quy trên mảng tạo `Arrays.copyOfRange` ở mỗi bước. Vì sao độ phức tạp có thể là `O(n^2)` thay vì `O(n)`?

**Câu 34.** Đệ quy tương hỗ `isEven(n) → isOdd(n-1) → isEven(n-2)` cần chứng minh dừng trên từng hàm hay toàn chu trình?

**Câu 35.** Với lũy thừa `powExact(base,e)`, base case và độ đo là gì? Vì sao thuật toán bình phương liên tiếp có độ sâu logarit?

**Câu 36.** Trong bài palindrome, base case khi `hi-lo<=1` trả `true` có hợp lý không? Chọn độ đo và giải thích bước giảm.

**Câu 37.** Vì sao phiên bản palindrome dùng `charAt` trong Java không tự xử lý đúng mọi quan niệm về **ký tự Unicode/ngôn ngữ**?

**Câu 38.** Một hàm đệ quy gọi `System.out.println` tại mỗi bước. Nó có còn là đệ quy không? Có là pure function không?

**Câu 39.** `foldRight` trên List có thể diễn đạt base case và bước đệ quy ra sao? Nó có tự bảo đảm `O(1)` stack trong Java 8 không?

**Câu 40.** Hãy lập một checklist **5–7 mục** để đánh giá một hàm đệ quy mới trước khi merge, bao gồm hợp đồng đầu vào, kết thúc, giá trị đúng và tài nguyên.

<details>
<summary>Đáp án và giải thích gợi ý</summary>

1. Đệ quy là định nghĩa/giải một bài toán bằng những lời gọi cho bài toán con cùng bản chất. Tự gọi không chứng minh base case đúng, bước con nhỏ hơn, lời gọi kết thúc hoặc kết quả đúng.
2. Với `sumTo(n)` trên `n>=0`: base `sumTo(0)=0`; step `sumTo(n)=n+sumTo(n-1)`; termination vì `n` giảm 1, luôn không âm, đến 0 sau hữu hạn bước.
3. Giai thừa là tích rỗng bằng đơn vị nhân `1`; `0!=1` theo định nghĩa. Trả 0 khiến mọi phép nhân của `n>0` đều trả 0.
4. Với `n=3`, lời gọi đi `3→4→5→...` chứ không tiến về 0 trong miền số tự nhiên. Không có hàm xếp hạng không âm giảm ở bước ấy; trên JVM với `int` còn có tràn giá trị, nhưng call stack thường lỗi trước.
5. Dãy `-1,-2,-3,...` đi xa khỏi base case 0, không có chứng minh dừng cho input âm. Nên từ chối `n<0` ở boundary theo hợp đồng giai thừa.
6. Partial correctness: nếu hàm hoàn thành, kết quả thỏa đặc tả. Termination: với input thuộc miền, phép tính có hữu hạn bước. Total correctness kết hợp cả hai trong mô hình xét.
7. `\mu(n)=n` trên số tự nhiên. Bước `n→n-1` khi `n>0` làm độ đo giảm nghiêm ngặt mà không âm; không thể có chuỗi giảm vô hạn.
8. `factorial(4)→factorial(3)→factorial(2)→factorial(1)→factorial(0)`, rồi trả `1,1,2,6,24`. Có **5 frame** trên đường sâu nhất nếu tính cả frame `n=0`.
9. Nó vẫn giảm n đến 0 nhưng trả sai; với mọi `n>0`, kết quả bị nhân với 0 nên bằng 0. Kết thúc khác tính đúng.
10. `5→3→1→-1→-3→...` không bao giờ khớp `n==0`. Dù `n` đang giảm, nó đã vượt miền không âm; cần cơ sở/step phù hợp và invariant.
11. `0<=index<=length`; hàm public bắt đầu từ 0, helper chỉ tăng 1 khi index nhỏ hơn length, base case chặn trước truy cập ngoài mảng.
12. `\mu=length-index`. Khi `index→index+1`, độ đo giảm đúng 1, đến 0 ở index bằng length.
13. Tổng của tập phần tử rỗng bằng đơn vị cộng 0. Đây là base case tự nhiên của thao tác gộp tổng.
14. Nó bỏ phần tử cuối vì trả 0 trước khi cộng `a[length-1]`; mảng rỗng còn không khớp base case nếu bắt đầu index 0.
15. Không. Fibonacci ngây thơ có độ sâu `O(n)` nhưng thời gian theo cấp số nhân; binary search có `O(log n)` cho cả độ sâu và thời gian; thời gian còn phụ thuộc công việc mỗi frame.
16. Khoảng tìm kiếm rỗng, không còn ứng viên; trả `-1` theo hợp đồng not-found. Khoảng `[lo,hi)` có độ dài `hi-lo`.
17. `mid` đã được kiểm tra và không khớp target. Giữ nó trong `[mid,hi)` có thể khiến khoảng độ dài 1 lặp lại chính nó; `mid+1` loại vị trí đã xét và làm khoảng nhỏ đi.
18. `\mu=hi-lo`. Nếu `lo<hi` thì `mid` thuộc khoảng; nhánh trái chọn `[lo,mid)` và nhánh phải `[mid+1,hi)`, đều loại ít nhất một phần tử, nên giảm.
19. Không được bảo đảm đúng vì phép loại nửa mảng dựa trên giả thiết sorted ascending. Đó là **tiền điều kiện tính đúng**; thuật toán vẫn có thể dừng nhưng trả sai trên mảng chưa sắp xếp.
20. Chỉ bảo đảm **một vị trí** có `a[index]==target`, hoặc `-1` nếu không có. Muốn first/last occurrence cần thuật toán lower/upper bound riêng.
21. Base `b==0` trả `a`. Nếu `b>0`, gọi `gcd(b,a%b)` với `0<=a%b<b`; độ đo là `b` ở trạng thái hiện tại, giảm nghiêm ngặt.
22. `gcd(54,24)→gcd(24,6)→gcd(6,0)=6`. API bài học coi `gcd(0,0)` không có một giá trị được định nghĩa thống nhất theo lựa chọn miền nên báo lỗi.
23. Base `node==null` trả 0. Với cây thật hữu hạn không chia sẻ node, mỗi node được thăm một lần, thời gian `O(N)` và stack `O(h)`; hai lời gọi con không tự dẫn tới số lời gọi mũ.
24. Duyệt có thể quay lại node cũ và không dừng. Phải chuyển sang thuật toán đồ thị với `visited`/phát hiện cycle, đồng thời định nghĩa node chia sẻ được đếm một lần hay theo số đường đi.
25. Cây rỗng có độ cao 0, cây một node có độ cao 1. Nếu định nghĩa theo số cạnh, quy ước có thể khác; phải ghi rõ trong API.
26. Base `F(0)=0` và `F(1)=1`. Phiên bản ngây thơ tính lại nhiều `F(k)`, dẫn tới thời gian tăng cấp số nhân dù mỗi nhánh giảm và dừng.
27. Fibonacci ngây thơ có `O(n)` độ sâu nhưng `\Theta(\varphi^n)` số công việc; số nhánh tổng cộng tăng mũ do bài toán con chồng lấp.
28. Memoization lưu mỗi `F(k)` đã tính để tránh lặp, làm thời gian `O(n)` với bộ nhớ `O(n)`. Nếu mảng memo cục bộ không rò ra ngoài và không đọc state ẩn, API vẫn có hành vi theo giá trị dù có mutation nội bộ.
29. Không. Java 8 không bảo đảm tail-call elimination; lời gọi đuôi vẫn có thể tăng stack và gây `StackOverflowError`. Dùng vòng lặp hoặc mô hình trampoline khi có lý do.
30. `return factorialTail(n-1,acc*n)` là tail call vì không cần xử lý thêm sau khi lời gọi con trả về; `return n*factorial(n-1)` không tail vì còn phép nhân với n sau đó.
31. Không. Một triệu frame có thể vượt call stack trên JVM/đường gọi cụ thể. Chứng minh dừng không bảo đảm khả thi về stack/CPU; cần vòng lặp hoặc stack tường minh nếu độ sâu lớn.
32. Không. `StackOverflowError` là lỗi tài nguyên, không biểu thị kết quả đã được tính. Nên thiết kế giảm độ sâu/đổi thuật toán; không nuốt Error để coi là thành công.
33. Mỗi bước copy mảng độ dài khoảng `n,n-1,...,1`, tổng công việc sao chép là `O(n^2)`. Duyệt bằng chỉ số tránh copy cấu trúc ở mỗi lời gọi.
34. Trên **toàn chu trình**, vì `isEven` và `isOdd` gọi qua lại. Một độ đo chung `n` giảm ở cả hai cạnh lời gọi là lập luận đơn giản.
35. Base `exponent==0` trả 1 theo quy ước; độ đo `\mu=exponent`. Mỗi bước gọi với `exponent/2` nên độ sâu `O(log exponent)` khi exponent dương; `Math.multiplyExact` xử lý overflow riêng.
36. Có. Khoảng có 0/1 ký tự luôn đối xứng. Độ đo `hi-lo` giảm 2 mỗi khi hai ký tự đầu/cuối bằng nhau và gọi `[lo+1,hi-1)`; nếu khác nhau trả false ngay.
37. `String.charAt` so sánh UTF-16 code units, không tự chuẩn hóa Unicode hoặc phân tách grapheme; một kí tự người đọc thấy có thể là nhiều code units/code points. Bài giới hạn ASCII để có hợp đồng rõ.
38. Vẫn là đệ quy vì có lời gọi lại, nhưng không pure do in console là side effect. Tính đệ quy và purity là hai trục khác nhau.
39. `foldRight(Empty,z,f)=z`; `foldRight(Cons(x,xs),z,f)=f(x,foldRight(xs,z,f))`. Một implementation Java đệ quy vẫn dùng `O(n)` stack; tên fold không cam kết tail-call optimization.
40. Ví dụ: “(1) Xác định miền/validation. (2) Base case và giá trị đúng. (3) Bước đệ quy giữ đặc tả. (4) Chọn độ đo không âm giảm trên mọi nhánh. (5) Chứng minh kết quả bằng quy nạp. (6) Phân tích độ sâu stack, thời gian và overflow. (7) Test rỗng, một phần tử, biên và input lỗi.”

</details>

## 25. Ghi nhớ

- **Trường hợp cơ sở** trả kết quả trực tiếp, không tiếp tục đệ quy; kết quả ấy phải đúng theo định nghĩa bài toán, không chỉ nhằm “chặn lời gọi”.
- **Bước đệ quy** giải bài toán lớn bằng một hoặc nhiều bài toán con **cùng ý nghĩa nhưng nhỏ hơn**, rồi kết hợp kết quả đúng cách.
- **Điều kiện kết thúc** cần lập luận về **mọi nhánh**. Một `if` cơ sở không đủ nếu đầu vào có thể đi xa khỏi điều kiện hoặc bị kẹt ở trạng thái cũ.
- **Xác định miền hợp lệ** trước. Số âm, chỉ số ngoài khoảng, mảng chưa sắp xếp và đồ thị có cycle có thể phá invariant dù code trông có vẻ đệ quy hợp lý.
- **Độ đo tiến triển** giúp chứng minh dừng: `n`, `length-index`, `hi-lo`, số node cây con hoặc thứ tự well-founded phù hợp. Nó không âm và giảm nghiêm ngặt ở mỗi lời gọi tiếp diễn.
- **Đúng kết quả và kết thúc là hai nghĩa vụ khác nhau**. Chứng minh bằng quy nạp cho giá trị; dùng độ đo giảm cho termination; kiểm thử các trường hợp biên và lỗi số học.
- **Call stack khác tổng số lời gọi**. Fibonacci ngây thơ có nhiều phép tính lặp, còn duyệt cây thật thường thăm mỗi node một lần; cả hai có thể dùng stack sâu theo cấu trúc.
- **Java 8 không bảo đảm tối ưu đệ quy đuôi**. Một hàm kết thúc về mặt logic vẫn có thể tràn stack; vòng lặp, fold phù hợp, memoization hoặc stack tường minh đôi khi thực tế hơn.
- **Dữ liệu bất biến và pure functions** làm lập luận đệ quy dễ kiểm chứng, nhưng đệ quy vẫn có thể chứa I/O hoặc mutable state; phải kiểm soát phụ thuộc và ownership.
- **Không chọn đệ quy vì phong cách**. Chọn cách diễn đạt rõ bài toán, có điều kiện dừng chứng minh được và đáp ứng giới hạn tài nguyên của hệ thống.

Khi gặp một hàm đệ quy mới, hãy luôn hỏi ba câu liên tiếp: **“Trường hợp nhỏ nhất trả gì?”, “Mỗi lời gọi tiến đến trường hợp đó bằng cách nào?”, “Nếu các lời gọi con đúng, tại sao kết quả của lời gọi hiện tại đúng?”**. Trả lời đầy đủ cả ba, cùng với phân tích stack và số học trên môi trường thực thi, là nền tảng để dùng đệ quy một cách có trách nhiệm trong lập trình hàm.
