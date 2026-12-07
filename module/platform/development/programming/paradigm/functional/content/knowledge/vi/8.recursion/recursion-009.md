# Chia để trị, cây lời gọi và chi phí lặp lại phép tính

Giả sử cần tính số Fibonacci thứ 40. Một hàm đệ quy có vỏn vẹn vài dòng có thể trả đúng kết quả, nhưng thực hiện hàng trăm triệu lời gọi. Trong khi đó, cũng bài toán ấy, một phiên bản nhớ lại kết quả đã tính chỉ cần số lượng trạng thái tỷ lệ thuận với 40. Ngược lại, một thuật toán như **merge sort** chia đầu vào thành hai nửa rồi xử lý độc lập, không nhất thiết bị lặp tính toán; độ phức tạp của nó là \(O(n\log n)\), không phải hàm mũ chỉ vì mỗi nút đệ quy gọi hai lần.

Điểm quyết định không phải “có bao nhiêu dòng code đệ quy”, mà là:

- Một bài toán được **chia thành những bài toán con nào**?
- Các lời gọi có tái tính **cùng một trạng thái** không?
- Mỗi nút của **cây lời gọi** thực hiện bao nhiêu công việc ngoài những lời gọi con?
- Cây có độ sâu bao nhiêu, tổng số nút bao nhiêu và có thể rút lại thành **đồ thị trạng thái** hay không?
- Khi đổi sang ghi nhớ kết quả, vòng lặp hoặc chia để trị cân bằng, ta đánh đổi thời gian lấy bộ nhớ, độ sâu stack và các ràng buộc gì?

Bài thuộc chương **Đệ quy** của module **FUNCTIONAL_PROGRAMMING**. Nó kết nối tư duy lập trình hàm — hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, lazy evaluation và kiểm soát tác dụng phụ — với phân tích thuật toán: **chia để trị (*divide and conquer*)**, **cây đệ quy (*recursion tree*)**, **quan hệ truy hồi (*recurrence relation*)**, **bài toán con trùng lặp (*overlapping subproblems*)** và **ghi nhớ kết quả (*memoization*)**. Mục tiêu không phải coi mọi đệ quy là chậm, hay mọi memoization là tốt, mà là biết chọn **mô hình chi phí phù hợp**.

Các ví dụ chính dùng **Java 17**, với những chương trình độc lập có thể lưu theo đúng tên class được chỉ ra và thực thi bằng `javac`/`java`. Các phép đếm và công thức được ghi kèm điều kiện, tránh dựa vào thời gian chạy máy cụ thể. Một số đoạn code là *phản mẫu* hoặc *mã giả* để phân tích và được đánh dấu rõ.

## Mục tiêu học tập

Học xong bài này, bạn có thể:

1. Mô tả ba giai đoạn **chia — giải — kết hợp** của thuật toán chia để trị.
2. Phân biệt **recursion**, **divide and conquer**, **dynamic programming**, **memoization** và **tabulation**.
3. Vẽ **cây lời gọi**, xác định nút, cạnh, lá, độ sâu, nhánh, công việc mỗi nút và các trạng thái lặp lại.
4. Thiết lập quan hệ truy hồi như \(T(n)=2T(n/2)+\Theta(n)\) và giải thích ý nghĩa từng hạng.
5. Phân tích tổng công việc **theo từng tầng cây**, không chỉ đếm độ sâu hoặc số lời gọi.
6. Dùng trực giác của **Master theorem** đúng phạm vi, biết các trường hợp không áp dụng trực tiếp.
7. Giải thích vì sao Fibonacci đệ quy ngây thơ có **số lời gọi tăng theo hàm mũ**, còn memoized Fibonacci có \(O(n)\) trạng thái.
8. Nhận diện sự khác biệt giữa **cây lời gọi có lặp trạng thái** và **DAG trạng thái** khi cache kết quả.
9. Phân tích merge sort \(O(n\log n)\), binary search \(O(\log n)\), quicksort với các trường hợp và lũy thừa chia đôi \(O(\log n)\).
10. Phân biệt **kết quả bài toán con giống nhau** với **bài toán con độc lập không chồng lấp**, tránh cache vô ích.
11. Chọn **memoization top-down**, **tabulation bottom-up**, **iteration**, hoặc **đệ quy thuần** theo cấu trúc phụ thuộc.
12. Đánh giá chi phí **stack**, heap/cache, allocation, hashing, khả năng song song và tính locality.
13. Giải thích tại sao memoization đòi **key đầy đủ, kết quả ổn định và kiểm soát mutation**.
14. Chứng minh tính đúng bằng invariant/induction ở mức phù hợp, không chỉ dựa vào vài ví dụ thành công.
15. Thực hành với Java 17, phép toán exact khi overflow quan trọng, bộ đếm lời gọi, kiểm thử và bài tập thiết kế.

## 1. Đệ quy và chia để trị: quan hệ nhưng không đồng nhất

**Đệ quy** là kỹ thuật một hàm định nghĩa lời giải bằng cách gọi lại chính nó (trực tiếp hoặc gián tiếp) trên đầu vào nhỏ hơn, đến một hay nhiều **base cases**.

**Chia để trị** là chiến lược thuật toán:

1. **Divide:** chia bài toán lớn thành các bài toán con nhỏ hơn.
2. **Conquer:** giải các bài toán con, thường bằng đệ quy.
3. **Combine:** ghép các kết quả con thành kết quả của bài toán ban đầu.

```text
                   Bài toán kích thước n
                           |
                    Chia (divide)
                       /       \
                      /         \
              Bài toán A     Bài toán B
                 n/2            n/2
                 |               |
               Giải            Giải
                 |               |
              Kết quả A      Kết quả B
                      \         /
                       \       /
                    Ghép (combine)
                           |
                       Kết quả
```

Không phải mọi thuật toán đệ quy đều là chia để trị theo nghĩa có nhiều phần độc lập. Một hàm tính giai thừa:

```java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("Negative n");
    }
    if (n <= 1) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
```

chỉ gọi một bài toán `factorial(n-1)`. Nó có dạng **giảm kích thước một bước**; quan hệ chi phí là \(T(n)=T(n-1)+\Theta(1)\), thời gian \(\Theta(n)\) với thao tác `long` hằng số và input chưa overflow. `long` không chứa được \(21!\); `Math.multiplyExact` báo lỗi thay vì cho kết quả sai. Độ sâu call stack là \(\Theta(n)\), tách biệt với thời gian.

### 1.1. Một thuật toán chia để trị không nhất thiết cần recursive syntax

Binary search có thể triển khai bằng vòng lặp và vẫn **loại bỏ một nửa miền tìm kiếm** sau mỗi bước. Bản iterative có thể dùng \(O(1)\) bộ nhớ phụ trong khi bản recursive dùng \(O(\log n)\) stack. Chiến lược chia để trị được xác định bởi **cách thu hẹp/giải bài toán**, không bởi việc có xuất hiện keyword `return search(...)` hay không.

### 1.2. Chia đều không tự bảo đảm nhanh

Ví dụ tính cùng một nửa **hai lần**:

```java
// Phản mẫu: gọi lại cùng subproblem.
static long wastefulPower(long base, int exponent) {
    if (exponent < 0) {
        throw new IllegalArgumentException("Negative exponent");
    }
    if (exponent == 0) {
        return 1L;
    }

    long left = wastefulPower(base, exponent / 2);
    long right = wastefulPower(base, exponent / 2);
    long square = Math.multiplyExact(left, right);
    return exponent % 2 == 0
        ? square
        : Math.multiplyExact(square, base);
}
```

Hai lời gọi con có **cùng** `(base, exponent/2)` nên tính trùng. Một sửa đổi nhỏ — tính một lần và dùng lại local — làm thay đổi mạnh độ phức tạp. Mục 10 sẽ phân tích cụ thể.

### 1.3. Những câu hỏi nên đặt trước khi viết đệ quy

Với một trạng thái `s`, hãy hỏi:

- Có thước đo nào **giảm nghiêm ngặt** ở từng lời gọi con không? Nếu không, có nguy cơ không dừng.
- Base case có thật sự bao phủ trạng thái nhỏ nhất và đầu vào rỗng không?
- Có bao nhiêu lời gọi con **được thực hiện**, không chỉ có bao nhiêu loại nhánh trong source code?
- Các lời gọi con có **cùng key trạng thái** không?
- Phần “combine” có chi phí \(\Theta(1)\), \(\Theta(n)\) hay lớn hơn?
- Đầu ra có phụ thuộc vào state mutable/IO khiến cache không còn đúng không?

## 2. Cây lời gọi và các đại lượng cần đếm

**Cây lời gọi** (*call tree*) là mô hình mỗi lần thực thi hàm đệ quy thành **một nút riêng**, mỗi lời gọi con thành một cạnh.

Nếu một trạng thái được gọi ba lần, cây có **ba nút**, dù ba nút mang cùng giá trị đối số. Đó chính là nơi chi phí lặp lại bộc lộ.

### 2.1. Cây lời gọi cho một hàm chia đôi

Giả sử mỗi bài toán kích thước \(n\) tạo **hai** bài toán con kích thước \(n/2\), cho đến kích thước 1:

```text
                         n              Tầng 0: 1 nút
                    /         \
                  n/2         n/2        Tầng 1: 2 nút
                 /   \       /   \
               n/4   n/4  n/4   n/4     Tầng 2: 4 nút
                ...   ...   ...   ...
                        ...
              1  1  1  1  ...  1        Tầng log2(n)
```

Với \(n=2^k\) và chia đều:

- Số nút tầng \(i\): \(2^i\).
- Kích thước bài toán mỗi nút tầng \(i\): \(n/2^i\).
- Số tầng (nếu đếm từ 0): \(k+1=\log_2 n+1\).
- Số lá: \(2^k=n\).
- Tổng số nút của **cây nhị phân đầy đủ**: \(2n-1\).

Nhưng **tổng thời gian không chỉ là tổng nút** nếu mỗi nút tốn \(\Theta(n/2^i)\) công việc. Merge sort là ví dụ: một tầng có \(2^i\) nút và mỗi nút ghép \(\Theta(n/2^i)\), nên **mỗi tầng có tổng việc \(\Theta(n)\)**.

### 2.2. Đếm công việc tại nút khác đếm công việc hậu duệ

Quan hệ:

\[
T(n)=2T(n/2)+cn
\]

được hiểu:

- `2T(n/2)`: **toàn bộ chi phí các nhánh con**.
- `cn`: **chi phí riêng của nút hiện tại**, như chia/copy/merge, **không** tính lại chi phí của con.

Nếu khi cộng từng tầng lại cộng thêm `T(n/2)` cho mỗi nút thì đã **đếm trùng phần dưới cây**. Phân tích cây chuẩn cộng **local work** ở mỗi nút một lần.

### 2.3. Chiều cao cây và số nút có thể rất khác nhau

Một chuỗi đệ quy chỉ có **một con** mỗi bước:

```text
n -> n-1 -> n-2 -> ... -> 1
```

có độ sâu \(\Theta(n)\) và số nút \(\Theta(n)\).

Một cây nhị phân đầy đủ có \(\Theta(\log n)\) tầng nhưng \(\Theta(n)\) lá/nút khi kích thước giảm một nửa tới 1. Vì vậy **độ sâu log không có nghĩa thời gian log**.

## 3. Quan hệ truy hồi: mô tả chi phí chứ không phải kết quả

Ta thường dùng \(T(n)\) cho **thời gian** xử lý bài toán kích thước \(n\), còn \(S(n)\) cho **bộ nhớ phụ** hoặc số frame stack. Trước khi giải, cần xác định:

1. \(n\) là gì: số phần tử, độ dài chuỗi, số chữ số, hay kích thước miền tìm kiếm?
2. Base case xảy ra tại điều kiện nào?
3. Bao nhiêu bài toán con được gọi và kích thước từng bài?
4. Công việc ngoài lời gọi con là bao nhiêu?
5. Có dữ liệu đầu vào nào ảnh hưởng tới dạng cây (ví dụ pivot của quicksort)?

### 3.1. Một vài quan hệ điển hình

| Thuật toán/mẫu | Quan hệ thời gian | Tổng thời gian điển hình |
| --- | --- | --- |
| Giảm đi 1 mỗi bước | \(T(n)=T(n-1)+\Theta(1)\) | \(\Theta(n)\) |
| Binary search | \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\) |
| Merge sort | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Hai nhánh nửa kích thước, combine hằng số | \(T(n)=2T(n/2)+\Theta(1)\) | \(\Theta(n)\) |
| Hai nhánh nửa kích thước, combine \(n^2\) | \(T(n)=2T(n/2)+\Theta(n^2)\) | \(\Theta(n^2)\) |
| Fibonacci ngây thơ | \(T(n)=T(n-1)+T(n-2)+\Theta(1)\) | \(\Theta(\varphi^n)\) |
| Quicksort pivot cân bằng | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Quicksort pivot cực lệch | \(T(n)=T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) |

Các công thức có thể được phát biểu với \(n\) chia hết cho 2 và base case \(T(1)=\Theta(1)\) để dễ tính; với \(n\) bất kỳ cần dùng floor/ceil nhưng thường **không đổi bậc tiệm cận** của những ví dụ trên.

### 3.2. Vì sao không được đo độ phức tạp chỉ bằng số dấu `return`?

```java
static long fib(int n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}
```

Source code chỉ có một dòng `return fib(n-1)+fib(n-2)` nhưng **hai lời gọi**, mỗi lời gọi lại sinh thêm nhánh. Độ phức tạp phải dựa vào **cây lời gọi động**, không dựa vào số dòng code hay số method declarations.

### 3.3. Đừng đồng nhất thời gian và stack

Với Fibonacci naive:

- Tổng số lời gọi **tăng theo hàm mũ**.
- Độ sâu trên một nhánh là \(\Theta(n)\), không phải hàm mũ.
- Nếu cộng trên call stack, chỉ những frame **đang hoạt động đồng thời theo một nhánh** chiếm stack.

Với merge sort tuần tự:

- Tổng thời gian \(\Theta(n\log n)\).
- Độ sâu stack \(\Theta(\log n)\).
- Buffer phụ thường \(\Theta(n)\).

Đây là ba số đo khác nhau.

## 4. Phân tích cây theo tầng: từ recurrence đến tổng

Xét:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d.
\]

Giả sử \(n=2^k\).

| Tầng \(i\) | Số nút | Kích thước mỗi nút | Local work mỗi nút | Tổng local work |
| --- | ---: | ---: | ---: | ---: |
| 0 | 1 | \(n\) | \(cn\) | \(cn\) |
| 1 | 2 | \(n/2\) | \(cn/2\) | \(cn\) |
| 2 | 4 | \(n/4\) | \(cn/4\) | \(cn\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(cn/2^i\) | \(cn\) |
| \(k\) (lá) | \(n\) | 1 | \(d\) | \(dn\) |

Có \(k=\log_2 n\) tầng nội bộ, mỗi tầng tốn \(cn\), và lá tốn \(dn\):

\[
T(n)=cn\log_2 n+dn=\Theta(n\log n).
\]

Điều quan trọng: **số nút tăng gấp đôi, nhưng kích thước và việc mỗi nút giảm một nửa**. Hai hiệu ứng cân bằng nhau trên từng tầng.

### 4.1. Khi công việc mỗi nút là hằng số

Với:

\[
T(n)=2T(n/2)+c,
\]

local work tầng \(i\) là \(c2^i\), tăng dần theo i. Tổng:

\[
c(1+2+\cdots+2^{k-1})+dn
=c(n-1)+dn=\Theta(n).
\]

Độ sâu cây vẫn là \(\log n\), nhưng **số nút** là \(\Theta(n)\).

### 4.2. Khi công việc mỗi nút là \(cn^2\)

Với:

\[
T(n)=2T(n/2)+cn^2,
\]

local work tầng \(i\):

\[
2^i\cdot c(n/2^i)^2
=\frac{cn^2}{2^i}.
\]

Tổng việc giảm theo cấp số nhân:

\[
cn^2(1+1/2+1/4+\cdots)=\Theta(n^2).
\]

Ở đây **tầng gốc** chi phối; thêm nhiều tầng không làm tổng vượt bậc \(\Theta(n^2)\).

### 4.3. Ba hình dạng tổng việc cần ghi nhớ

```text
T(n)=2T(n/2)+1
   Tầng sâu: nhiều nút -> chi phí lớn nhất gần lá.
   Tổng Θ(n).

T(n)=2T(n/2)+n
   Mỗi tầng: tổng Θ(n).
   Tổng Θ(n log n).

T(n)=2T(n/2)+n²
   Tầng gốc lớn nhất; mỗi tầng sau bằng một nửa.
   Tổng Θ(n²).
```

Phân tích bằng **tổng theo tầng** giúp tránh suy sai rằng “cứ hai nhánh là \(O(2^n)\)”. Quan trọng là **mức giảm kích thước** và **chi phí combine**, không chỉ số nhánh.

## 5. Master theorem: một công cụ, không phải công thức cho mọi truy hồi

Một dạng quen thuộc:

\[
T(n)=aT(n/b)+f(n),
\]

với \(a\geq1\), \(b>1\) là các hằng số, và các nhánh con có cùng kích thước xấp xỉ \(n/b\). Xét:

\[
p=\log_b a,\qquad n^p.
\]

So sánh \(f(n)\) (local work) với \(n^p\) (số lá ở mức tiệm cận) cho trực giác ba trường hợp:

| Quan hệ trong dạng chuẩn | Đóng góp trội | Kết quả tiêu biểu |
| --- | --- | --- |
| \(f(n)=O(n^{p-\varepsilon})\) với \(\varepsilon>0\) | Càng xuống lá càng nhiều việc | \(T(n)=\Theta(n^p)\) |
| \(f(n)=\Theta(n^p)\) | Mỗi tầng cùng bậc | \(T(n)=\Theta(n^p\log n)\) |
| \(f(n)=\Omega(n^{p+\varepsilon})\), cùng điều kiện regularity thích hợp | Công việc gần gốc chi phối | \(T(n)=\Theta(f(n))\) |

Đây là phiên bản thường dùng của **Master theorem cơ bản**; những trường hợp \(f(n)=\Theta(n^p\log^k n)\), khoảng cách không phải đa thức, hay nhánh không cùng kích thước cần các mở rộng hoặc cách phân tích riêng. Trường hợp thứ ba cần điều kiện regularity như \(af(n/b)\leq cf(n)\) với \(c<1\) đủ lớn để bảo đảm các tầng thấp không phá kết luận.

### 5.1. Áp dụng đúng

**Binary search:** \(a=1,b=2,f(n)=\Theta(1)\), \(p=\log_2 1=0\). Trường hợp cân bằng \(f(n)=\Theta(n^0)\), cho \(\Theta(\log n)\).

**Merge sort:** \(a=2,b=2,f(n)=\Theta(n)\), \(p=1\). Trường hợp cân bằng, cho \(\Theta(n\log n)\).

**Hai nửa, chỉ kết hợp hằng số:** \(a=2,b=2,f(n)=\Theta(1)\), \(p=1\). Công việc mỗi nút nhỏ hơn \(n^1\) một khoảng đa thức, cho \(\Theta(n)\).

**Hai nửa, combine bậc hai:** \(a=2,b=2,f(n)=\Theta(n^2)\), \(p=1\). Công việc tại gốc trội, điều kiện regularity đúng trong mô hình chuẩn, cho \(\Theta(n^2)\).

### 5.2. Những trường hợp không được “nhét” vào Master theorem cơ bản

```text
Fibonacci:
T(n) = T(n-1) + T(n-2) + Θ(1)

Quicksort với pivot lệch:
T(n) = T(k) + T(n-k-1) + Θ(n)

Một số recurrence có log factors / không regular:
T(n) = aT(n/b) + f(n) ở trường hợp biên đặc biệt
```

Fibonacci có các nhánh giảm 1 và 2, **không** có dạng \(aT(n/b)\) với \(b>1\) cố định. Quicksort có kích thước nhánh phụ thuộc pivot. Hãy dùng **cây lời gọi, thế, lập luận quy nạp hoặc mô hình xác suất** phù hợp thay vì áp Master theorem sai dạng.

### 5.3. Nhớ kiểm tra kích thước bài toán có thực sự giảm một nửa

Việc code gọi `solve(n/2)` mới cho một loại recurrence. Nếu hàm gọi `solve(n-1)` hoặc xử lý một đoạn rất lệch, không được vẽ cây cân bằng \(n/2\) chỉ vì tên thuật toán nghe như “chia”.

## 6. Fibonacci ngây thơ: cây lời gọi lặp cùng trạng thái

Định nghĩa:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\;\; (n\geq2).
\]

Phiên bản đệ quy:

```java
static long fibonacciNaive(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "Expected 0 <= n <= 92"
        );
    }
    if (n < 2) return n;
    return Math.addExact(
        fibonacciNaive(n - 1),
        fibonacciNaive(n - 2)
    );
}
```

Với \(n\leq92\), giá trị Fibonacci vừa `long` (F(92) = 7 540 113 804 746 346 429, còn F(93) vượt Long.MAX_VALUE). Nhưng **đúng về số học không đồng nghĩa khả thi về thời gian**: cách ngây thơ gần như không thể dùng cho \(n\) lớn dù n chỉ vài chục.

### 6.1. Vẽ cây cho `fibonacciNaive(5)`

```text
                              fib(5)
                            /        \
                        fib(4)       fib(3)
                       /     \       /    \
                   fib(3)   fib(2) fib(2) fib(1)
                   /  \      / \      / \
               fib(2) fib(1) 1  0    1   0
                / \
                1  0
```

Trong sơ đồ, các lá `1` và `0` viết tắt cho `fib(1)` và `fib(0)`; **mỗi lần xuất hiện là một lời gọi riêng**. Hãy nhận diện:

- `fib(3)` xuất hiện **hai lần**.
- `fib(2)` xuất hiện **ba lần**.
- `fib(1)` xuất hiện **năm lần**.
- `fib(0)` xuất hiện **ba lần**.
- Tổng số nút/lời gọi: \(1+1+2+3+5+3=15\).

Kiểm tra đúng phép cộng theo trạng thái: `fib(5)` 1, `fib(4)` 1, `fib(3)` 2, `fib(2)` 3, `fib(1)` 5, `fib(0)` 3; tổng 15. Có **6 trạng thái phân biệt** từ 0 đến 5 nhưng **15 lần gọi**.

**Chính các nút mang nhãn giống nhau** là chi phí lặp lại phép tính. Một lời gọi `fib(3)` lần thứ hai không được kết quả từ lần trước nếu không có bộ nhớ cache.

### 6.2. Phân tích số lời gọi chính xác

Đặt \(C(n)\) là **tổng số lần hàm được gọi**, bao gồm lời gọi gốc:

\[
C(0)=C(1)=1,
\]

\[
C(n)=1+C(n-1)+C(n-2) \quad (n\geq2).
\]

Số \(1\) ở vế phải là **chính lời gọi hiện tại**, hai hạng tiếp là số lời gọi của các cây con.

Đặt \(D(n)=C(n)+1\). Khi đó:

\[
D(n)=D(n-1)+D(n-2),\qquad
D(0)=D(1)=2.
\]

Suy ra:

\[
\boxed{C(n)=2F(n+1)-1}.
\]

Với \(F(n)\) tăng theo \(\Theta(\varphi^n)\), \(\varphi=(1+\sqrt5)/2\approx1{,}618\), số lời gọi cũng tăng \(\Theta(\varphi^n)\).

| \(n\) | \(F(n)\) | Số lời gọi \(C(n)\) |
| ---: | ---: | ---: |
| 0 | 0 | 1 |
| 1 | 1 | 1 |
| 2 | 1 | 3 |
| 3 | 2 | 5 |
| 4 | 3 | 9 |
| 5 | 5 | 15 |
| 6 | 8 | 25 |
| 10 | 55 | 177 |
| 20 | 6 765 | 21 891 |
| 30 | 832 040 | 2 692 537 |
| 40 | 102 334 155 | 331 160 281 |

Các số trên là **số lời gọi theo thuật toán**, không phải thời gian mili-giây ước đoán trên một máy cụ thể.

### 6.3. Độ phức tạp thời gian và bộ nhớ

Với mỗi nút có công việc riêng hằng số và lời gọi tuần tự:

- **Thời gian:** \(\Theta(\varphi^n)\), thường có thể viết upper bound \(O(2^n)\) nhưng đó là bound **lỏng hơn**.
- **Độ sâu stack:** \(\Theta(n)\), vì nhánh dài nhất đi \(n,n-1,\ldots,1\).
- **Bộ nhớ heap phụ để cache:** không có; chỉ dùng các frame stack.

Nguyên nhân chậm không phải “đệ quy có stack”, mà là **rất nhiều cây con giống nhau bị mở lại**.

### 6.4. Không vội quy mọi thuật toán hai lời gọi con là \(O(2^n)\)

Fibonacci gọi `n-1` và `n-2`, nên chiều cao cây là tuyến tính theo n; cây đủ nhiều nút tạo tăng trưởng hàm mũ. Merge sort gọi `n/2` hai lần **trên hai nửa khác nhau**: chiều cao chỉ log n, tổng thời gian nlogn. **Hình dạng và tính độc lập của subproblems** mới là điều quyết định.

## 7. Từ cây lời gọi sang đồ thị trạng thái (DAG)

Đối với một hàm thuần, hai lời gọi có **cùng input state** sẽ cho **cùng output**. Thay vì vẽ chúng thành hai cây độc lập, ta có thể **gộp nút theo key trạng thái**.

```text
Cây lời gọi (lặp):

             F(5)
           /      \
         F(4)     F(3)
        /   \     /   \
      F(3)  F(2) F(2) F(1)
      ...

Đồ thị phụ thuộc theo trạng thái:

F(5) --> F(4) --> F(3) --> F(2) --> F(1)
  |        |        |        |
  +------> F(3)     +------> F(1)
                    F(2) --> F(0)

Các cạnh khác nhau có thể cùng trỏ đến MỘT trạng thái.
```

Đồ thị này **không có chu trình** vì mỗi cạnh dẫn từ `n` xuống `n-1` hoặc `n-2`, đều nhỏ hơn n cho n≥2: đó là **DAG** (*directed acyclic graph*). Một trạng thái đã tính xong có thể được dùng lại cho các trạng thái cha khác.

### 7.1. Số nút phân biệt và số cạnh

Với Fibonacci từ `0` đến `n`:

- Số trạng thái phân biệt tối đa \(n+1\).
- Mỗi trạng thái nội bộ \(k\geq2\) phụ thuộc tối đa hai trạng thái con.
- Số cạnh phụ thuộc trong DAG là \(O(n)\).
- Nếu mỗi trạng thái chỉ được tính đúng một lần, tổng công việc tính giá trị là \(O(n)\) cho số học primitive với miền n được giới hạn và thao tác hằng số.

**Số trạng thái nhỏ** là cơ sở để memoization chuyển từ cây nhiều lời gọi sang một bảng kết quả nhỏ.

### 7.2. Lặp kết quả và lặp trạng thái không hoàn toàn giống nhau

Hai bài toán con có thể tình cờ có **cùng giá trị kết quả** nhưng **khác trạng thái**. Ví dụ `F(1)=F(2)=1` nhưng recurrence/key khác nhau. Cache theo **result** không phải cách tổng quát để nhận ra overlap; phải dùng **key mô tả input state**.

### 7.3. Một DAG có thể xuất hiện sau khi gộp state, không phải do dữ liệu nguồn dùng chung object

Ở Fibonacci, hai lời gọi `fib(3)` có cùng giá trị đối số nguyên, không cần cùng một object input. Chúng là **cùng bài toán** về mặt ngữ nghĩa nên cache được. Ngược lại, hai mảng khác nhau cùng độ dài n không có nghĩa merge sort trên chúng là cùng bài toán con — **n chỉ là kích thước chi phí**, không đủ làm key trạng thái.

### 7.4. Vì sao key cache phải đầy đủ?

Một hàm `compute(n, policy)` không thể được cache theo `n` nếu kết quả còn phụ thuộc vào `policy`. Trong FP, việc đưa dependency vào tham số tường minh và dùng immutable values làm memo key giúp kiểm chứng cache đúng; nếu hàm đọc global mutable state, cùng key có thể cho nhiều output theo thời gian.

## 8. Memoization top-down: tính mỗi trạng thái một lần

**Memoization** (*ghi nhớ kết quả*) giữ một map/bảng từ **đầu vào trạng thái** tới **đầu ra đã tính**. Khi hàm được gọi lại với cùng key, nó trả kết quả cũ thay vì mở cây con.

### 8.1. Mã Fibonacci memoized dùng mảng

```java
import java.util.Arrays;

static long fibonacciMemo(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "Expected 0 <= n <= 92"
        );
    }
    long[] cache = new long[n + 1];
    Arrays.fill(cache, -1L);
    return fibonacciMemoRec(n, cache);
}

private static long fibonacciMemoRec(
    int n,
    long[] cache
) {
    if (cache[n] >= 0L) {
        return cache[n];
    }

    long result = n < 2
        ? n
        : Math.addExact(
            fibonacciMemoRec(n - 1, cache),
            fibonacciMemoRec(n - 2, cache)
        );

    cache[n] = result;
    return result;
}
```

Giá trị sentinel `-1L` an toàn **trong miền Fibonacci không âm** vì mọi \(F(n)\geq0\); không thể áp dụng sentinel này máy móc cho một hàm có kết quả âm hợp lệ. Nếu kết quả có thể là null/âm, dùng cờ visited riêng hoặc `Map<Key,Value>` có chính sách phân biệt “chưa tính” rõ ràng.

### 8.2. Phân tích thời gian đúng cách

Mỗi trạng thái từ 0 đến n:

1. Trước khi tính, kiểm tra cache \(O(1)\).
2. Nếu chưa có, tính giá trị bằng tối đa hai lời gọi phụ thuộc.
3. Lưu một kết quả và không **tính lại** nó.

Mỗi trạng thái thực sự có thể được mở rộng tối đa một lần; số trạng thái \(n+1\). Vì vậy:

\[
\text{thời gian }O(n),\quad
\text{cache }O(n),\quad
\text{stack }O(n).
\]

Độ phức tạp tổng bộ nhớ phụ là \(O(n)\) vì cả cache lẫn stack đều tuyến tính; nhưng cần nhớ **hai nguồn chi phí khác nhau**.

### 8.3. Memoization không nhất thiết giảm số lần **gọi method** xuống đúng n+1

Các cạnh phụ thuộc vẫn gọi method rồi **trúng cache**. Do đó:

- Số lần **mở rộng/tính mới** trạng thái không quá \(n+1\).
- Số lần **kiểm tra cache** có thể lớn hơn \(n+1\), nhưng vẫn \(O(n)\) vì mỗi state mới tạo tối đa hai cạnh phụ thuộc.

Khi đo hiệu quả memoization, hãy phân biệt **cache hits**, **cache misses**, **số function calls** và **thời gian**; chúng không đồng nhất.

### 8.4. Scope của cache

Trong ví dụ, cache được tạo **mới cho mỗi lần gọi `fibonacciMemo(n)`**, phù hợp một tính toán độc lập. Nếu dùng `static Map<Integer,Long>` chia sẻ toàn hệ thống:

- Cần chính sách kích thước/eviction.
- Cần thread safety khi nhiều thread truy cập.
- Có thể giữ nhiều dữ liệu không còn cần.
- Cần định nghĩa version nếu kết quả phụ thuộc vào cấu hình.

Cache toàn cục không tự tốt hơn cache local. Chọn phạm vi cache theo **vòng đời của trạng thái** cần tái sử dụng.

## 9. Tabulation bottom-up: tránh call stack đệ quy

**Tabulation** tính các trạng thái theo thứ tự phụ thuộc, thường là từ nhỏ lên lớn. Với Fibonacci, chỉ cần hai giá trị trước:

```java
static long fibonacciIterative(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "Expected 0 <= n <= 92"
        );
    }
    if (n < 2) return n;

    long previous = 0L; // F(0).
    long current = 1L;  // F(1).

    for (int k = 2; k <= n; k++) {
        long next = Math.addExact(previous, current);
        previous = current;
        current = next;
    }
    return current;
}
```

**Thời gian:** \(\Theta(n)\). **Bộ nhớ phụ:** \(\Theta(1)\) nếu chỉ cần giá trị cuối, vì ta giữ hai giá trị và vài biến đếm.

### 9.1. So sánh ba cách Fibonacci

| Cách | Thời gian với số học `long` | Bộ nhớ phụ | Hành vi đáng chú ý |
| --- | --- | --- | --- |
| Đệ quy ngây thơ | \(\Theta(\varphi^n)\) | Stack \(\Theta(n)\) | Tính lại nhiều trạng thái |
| Đệ quy + memo | \(\Theta(n)\) | Cache \(\Theta(n)\), stack \(\Theta(n)\) | Gần với công thức truy hồi |
| Iterative bottom-up | \(\Theta(n)\) | \(\Theta(1)\) | Ít stack, chỉ giữ state cần thiết |

Giới hạn `n≤92` trong các ví dụ là để kết quả vừa `long`; nếu dùng `BigInteger` có thể xử lý n lớn hơn nhưng chi phí cộng số lớn không còn hằng số theo số bit.

### 9.2. Tại sao tabulation không luôn dễ hơn?

Với nhiều bài toán, không phải mọi trạng thái đều cần tính hoặc thứ tự phụ thuộc không là một dãy đơn giản. Ví dụ một state `(i,j,flags)` có thể chỉ truy cập một phần rất nhỏ của không gian. Top-down memoization dễ biểu đạt từ mục tiêu, chỉ tính những state reachable. Bottom-up có thể dễ tối ưu bộ nhớ/cache locality nhưng đòi xác định **thứ tự tính hợp lệ**.

### 9.3. Đổi từ đệ quy sang vòng lặp không biến một thuật toán sai thành đúng

Nếu recurrence sai base case, tính sai điều kiện biên hoặc chỉ giữ trạng thái chưa đủ, vòng lặp vẫn sai. Cả memoization và tabulation phải dựa vào một **quan hệ phụ thuộc đúng** và một **invariant** bảo đảm trạng thái đang dùng đã được tính.

## 10. Lũy thừa chia đôi: tính cùng bài toán hai lần là lãng phí

Với số mũ nguyên không âm \(e\):

\[
x^e =
\begin{cases}
1 & e=0,\\
(x^{e/2})^2 & e>0,\;e\text{ chẵn},\\
(x^{\lfloor e/2\rfloor})^2 x & e>0,\;e\text{ lẻ}.
\end{cases}
\]

Đây là **exponentiation by squaring** — lũy thừa bằng bình phương lặp. Điều quan trọng: giá trị \(x^{\lfloor e/2\rfloor}\) chỉ cần **tính một lần** ở mỗi nút.

### 10.1. Phản mẫu: mở hai nhánh giống hệt nhau

```java
// Chỉ dùng để phân tích độ phức tạp, không khuyên áp dụng.
static long badPower(long base, int exponent) {
    if (exponent < 0) {
        throw new IllegalArgumentException("Negative exponent");
    }
    if (exponent == 0) return 1L;

    long a = badPower(base, exponent / 2);
    long b = badPower(base, exponent / 2);

    long square = Math.multiplyExact(a, b);
    return (exponent & 1) == 0
        ? square
        : Math.multiplyExact(square, base);
}
```

Hai lời gọi con có **cùng key `(base, exponent/2)`**. Với \(e\) lớn hơn 0, quan hệ:

\[
T(e)=2T(\lfloor e/2\rfloor)+\Theta(1)=\Theta(e)
\]

trong mô hình mỗi phép nhân `long` tốn hằng số và mọi phép tính chưa overflow. Dù độ sâu là \(\Theta(\log e)\), số node lời gọi là \(\Theta(e)\). Trường hợp \(e=0\) cần được xử lý riêng để kết thúc.

### 10.2. Phiên bản đúng: lưu kết quả con vào một local

```java
static long powerExact(long base, int exponent) {
    if (exponent < 0) {
        throw new IllegalArgumentException("Negative exponent");
    }
    if (exponent == 0) return 1L;

    long half = powerExact(base, exponent / 2);
    long square = Math.multiplyExact(half, half);

    return (exponent & 1) == 0
        ? square
        : Math.multiplyExact(square, base);
}
```

Bây giờ mỗi nút chỉ tạo **một** lời gọi con:

\[
T(e)=T(\lfloor e/2\rfloor)+\Theta(1)
=\Theta(\log(e+1)).
\]

Không cần `HashMap` memoization: chỉ cần **đừng lặp lại cùng phép tính trong một node**. Việc lưu `half` vào local đã đủ chuyển từ cây nhị phân nhân đôi sang một đường đi.

```text
Tính 3^13:

power(3,13)
   |
power(3,6)
   |
power(3,3)
   |
power(3,1)
   |
power(3,0)

Tính ngược:
3^0 = 1
3^1 = 1^2 * 3 = 3
3^3 = 3^2 * 3 = 27
3^6 = 27^2 = 729
3^13 = 729^2 * 3 = 1 594 323
```

### 10.3. Những ràng buộc cần công bố

- `exponent < 0` không được hỗ trợ; muốn số mũ âm phải đổi miền kết quả (ví dụ số hữu tỉ hoặc floating-point).
- `0^0` được định nghĩa là 1 **theo quy ước thuật toán** của đoạn code; có ứng dụng muốn từ chối trường hợp đó.
- `Math.multiplyExact` ném `ArithmeticException` khi `long` overflow, tránh trả kết quả sai.
- Nếu dùng `BigInteger`, chi phí nhân hai số dài nhiều bit **không hằng số**; cách phân tích \(\Theta(\log e)\) chỉ đếm số phép nhân/calls, không phải độ phức tạp bit đầy đủ.
- Mỗi frame đệ quy có vài biến local; độ sâu stack \(\Theta(\log(e+1))\). Một bản vòng lặp có thể giữ stack phụ \(\Theta(1)\).

### 10.4. Một quy tắc tối ưu phổ quát

Trước khi dùng cache toàn cục, hãy tìm **lời gọi con bị lặp ngay trong cùng expression**:

```java
// Phản mẫu:
// return f(n / 2) * f(n / 2);

// Tốt hơn nếu f là thuần và kết quả ổn định:
// var half = f(n / 2);
// return half * half;
```

Kết quả chỉ được dùng lại khi **hai lời gọi thật sự tương đương**. Nếu `f` đọc random, clock hoặc thay đổi state, việc tính một lần thay hai lần là **thay đổi ngữ nghĩa**. FP quan tâm đến purity chính vì nó tạo điều kiện suy luận và tái sử dụng kết quả an toàn.

## 11. Binary search: mỗi nút chỉ giải một nửa cần thiết

Giả sử một mảng đã được sắp xếp tăng dần. Tìm vị trí đầu tiên có giá trị **không nhỏ hơn** `target` (lower bound).

```java
static int lowerBound(int[] sorted, int target) {
    int low = 0;
    int high = sorted.length;

    while (low < high) {
        int mid = low + (high - low) / 2;

        if (sorted[mid] < target) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return low;
}
```

Với `sorted = [1,3,3,7]`:

| Target | Trả về | Ý nghĩa |
| ---: | ---: | --- |
| 0 | 0 | Chèn trước phần tử đầu |
| 3 | 1 | Vị trí của số 3 đầu tiên |
| 4 | 3 | Chèn trước số 7 |
| 9 | 4 | Chèn sau phần tử cuối |

Với input rỗng, trả 0. Nếu `target` có mặt, kết quả là chỉ số xuất hiện **đầu tiên** của nó; nếu không, đó là vị trí chèn giữ thứ tự.

### 11.1. Phân tích bằng cây/đường lời gọi

Ở mỗi bước, **chỉ một** nửa tiếp tục được xử lý. Nửa còn lại **được loại bỏ bằng lập luận thứ tự**:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1)
=\Theta(\log n)
\]

với \(n\) đủ lớn, và nên hiểu chặt hơn là \(O(\log(n+1))\) để bao gồm input rỗng.

```text
Mảng 16 phần tử:

16 --> 8 --> 4 --> 2 --> 1 --> kết thúc

Không có hai nhánh con cùng được thực thi.
```

### 11.2. Chứng minh invariant cho lower bound

Trong vòng lặp:

- Mọi chỉ số **nhỏ hơn `low`** đã được xác định có giá trị `< target`.
- Mọi chỉ số **từ `high` trở đi** đã được xác định có giá trị `>= target`.
- Vị trí lower bound phải nằm trong khoảng `[low, high]`.

Nếu `sorted[mid] < target` thì lower bound nằm sau `mid` → `low=mid+1`. Ngược lại, `mid` có thể là vị trí cần tìm hoặc có vị trí nhỏ hơn → `high=mid`. Khi `low==high`, khoảng ứng viên đã thu về một chỉ số duy nhất.

### 11.3. Vì sao dùng `low + (high-low)/2`?

Tính `(low+high)/2` có thể overflow `int` khi chỉ số lớn (dù mảng Java bị giới hạn kích thước thực tế). Công thức `low+(high-low)/2` tránh cộng hai chỉ số lớn trước khi chia, trong điều kiện invariant \(0\leq low\leq high\leq sorted.length\).

### 11.4. Điều kiện tiên quyết và giới hạn

- **Mảng phải được sắp tăng dần**. Generics hay recursion không thể sửa một input không đáp ứng contract.
- Bản iterative có **bộ nhớ stack phụ \(O(1)\)**, trong khi đệ quy chia đôi sẽ dùng \(O(\log n)\) frame.
- `lowerBound` không gọi hàm trên cả hai nửa, nên không có lý do dùng memoization cho các nửa bị loại bỏ.
- Binary search trên linked list không có random access \(O(1)\) như array; chi phí truy cập trung điểm có thể làm phân tích khác.

## 12. Merge sort: chia hai nửa độc lập, combine tuyến tính

**Merge sort** chia một dãy thành hai phần, sắp xếp riêng, rồi **trộn** hai phần đã sắp thành dãy kết quả.

```text
                  [8, 3, 5, 1]
                    /       \
                [8, 3]     [5, 1]
                 /  \       /  \
               [8]  [3]   [5]  [1]
                 \  /       \  /
                [3, 8]     [1, 5]
                    \       /
                  [1, 3, 5, 8]
```

Ở mỗi node:

1. Chia đoạn thành hai đoạn con **không chồng vị trí**.
2. Đệ quy sắp từng đoạn.
3. Trộn bằng cách so sánh phần tử đầu của hai đoạn đã sắp; mỗi phần tử được xử lý số lần hằng số **ở cấp merge hiện tại**.

### 12.1. Chương trình Java 17 độc lập

Tạo file `MergeSortDivideConquerDemo.java`:

```java
import java.util.Arrays;

public final class MergeSortDivideConquerDemo {
    private MergeSortDivideConquerDemo() {}

    // Giữ input nguyên vẹn; trả mảng mới đã sắp.
    public static int[] sortedCopy(int[] input) {
        if (input == null) {
            throw new IllegalArgumentException("Null array");
        }
        int[] result = input.clone();
        int[] buffer = new int[result.length];
        mergeSort(result, buffer, 0, result.length);
        return result;
    }

    // Dùng khoảng nửa mở [low, high).
    private static void mergeSort(
        int[] values,
        int[] buffer,
        int low,
        int high
    ) {
        if (high - low <= 1) {
            return;
        }

        int mid = low + (high - low) / 2;
        mergeSort(values, buffer, low, mid);
        mergeSort(values, buffer, mid, high);

        int left = low;
        int right = mid;
        int output = low;

        while (left < mid && right < high) {
            if (values[left] <= values[right]) {
                buffer[output++] = values[left++];
            } else {
                buffer[output++] = values[right++];
            }
        }

        while (left < mid) {
            buffer[output++] = values[left++];
        }
        while (right < high) {
            buffer[output++] = values[right++];
        }

        System.arraycopy(
            buffer, low, values, low, high - low
        );
    }

    public static void main(String[] args) {
        int[] source = {8, 3, 5, 1, 3, -2};
        int[] result = sortedCopy(source);

        System.out.println(Arrays.toString(result));
        // [-2, 1, 3, 3, 5, 8]

        System.out.println(Arrays.toString(source));
        // [8, 3, 5, 1, 3, -2]

        if (!Arrays.equals(
            result, new int[]{-2, 1, 3, 3, 5, 8}
        )) {
            throw new AssertionError("Incorrect sort");
        }
        if (source[0] != 8 || source[3] != 1) {
            throw new AssertionError("Input was mutated");
        }
        System.out.println("PASS");
    }
}
```

### 12.2. Vì sao thuật toán đúng?

Chứng minh bằng quy nạp theo độ dài đoạn:

**Base:** đoạn có 0 hoặc 1 phần tử đã sắp.

**Bước quy nạp:** giả sử cả hai nửa ngắn hơn được đệ quy sắp đúng. Hàm merge chỉ chọn phần tử nhỏ hơn ở đầu hai nửa rồi chép tiếp phần còn lại. Vì hai nửa đã sắp, phần tử được chọn mỗi bước là nhỏ nhất trong các phần tử chưa xuất, nên kết quả cuối **không giảm** và chứa đúng multiset phần tử ban đầu.

### 12.3. Chi phí

Với \(n>1\):

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+\Theta(n)
=\Theta(n\log n).
\]

- Mỗi mức merge đụng tới tổng cộng \(\Theta(n)\) phần tử.
- Có \(\Theta(\log n)\) mức chia.
- Dùng mảng result clone \(n\) và buffer \(n\) → **bộ nhớ phụ \(\Theta(n)\)**.
- Call stack \(\Theta(\log n)\), nhỏ hơn buffer tuyến tính.

### 12.4. Hai nhánh con giống kích thước **không** có nghĩa trùng trạng thái

Đoạn trái và đoạn phải đều có kích thước \(n/2\), nhưng chứa **những vị trí dữ liệu khác nhau**. Không được cache kết quả merge sort chỉ theo `n/2`. Kích thước chỉ đủ cho **phân tích chi phí**, không đủ làm **định danh bài toán**. Cần phân biệt “cùng kích thước” với “cùng trạng thái và kết quả”.

### 12.5. Độ ổn định và thứ tự

Trong merge, điều kiện `<=` chọn phần tử của **nửa trái trước** khi hai giá trị bằng nhau. Đó là quy tắc bảo toàn thứ tự tương đối của các phần tử bằng khóa (*stable merge*) khi được áp dụng cho item có identity. Với `int[]`, hai số 3 không có identity để quan sát, nhưng nhánh tie-left là nền tảng nếu mở rộng sang cặp `(key, originalPosition)` hoặc record.

### 12.6. “Thuần khiết” nhìn từ ranh giới của hàm

`sortedCopy` dùng mutation trên **mảng mới tự sở hữu**, không sửa input caller. Với cùng một nội dung `int[]` ổn định trong lúc gọi, kết quả có cùng dãy giá trị. Đây là thiết kế **mutable local implementation, immutable-by-contract output behavior** ở cấp toán tử. Tuy nhiên `int[]` trả về vẫn có thể bị caller sửa; nếu cần một value object bất biến lâu dài, phải bảo vệ cả **output ownership/accessor**.

## 13. Quicksort: chia không cân bằng làm đổi hình dạng cây

Quicksort chọn một **pivot**, phân hoạch các phần tử thành hai bên, rồi đệ quy xử lý mỗi phần. Chi phí phân hoạch một đoạn n phần tử thường \(\Theta(n)\) trong mô hình array.

Nếu pivot chia gần đều:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n).
\]

Nếu pivot liên tục là phần tử nhỏ/lớn nhất:

\[
T(n)=T(n-1)+T(0)+\Theta(n)
=\Theta(n^2).
\]

### 13.1. Hình ảnh cây cân bằng và cây lệch

```text
Pivot cân bằng:

            n
          /   \
        n/2   n/2
       /  \   /  \
     n/4 ... ... n/4
    ...

Depth Θ(log n), tổng partition work Θ(n log n).

Pivot luôn cực lệch:

           n
            \
            n-1
              \
              n-2
                \
                ...
                  1

Depth Θ(n), tổng n+(n-1)+...+1 = Θ(n²).
```

### 13.2. “Quicksort luôn nlogn” là một phát biểu sai

Các chiến lược pivot khác nhau làm thay đổi **phân phối kích thước nhánh**. Với pivot ngẫu nhiên thích hợp, có thể có **kỳ vọng** \(O(n\log n)\), nhưng **worst-case** vẫn \(\Theta(n^2)\) đối với quicksort cơ bản. Không được trộn average-case, expected-case và worst-case trong cùng một bảng mà không ghi điều kiện.

### 13.3. Nhánh lệch ảnh hưởng cả stack

Với cách triển khai đệ quy ngây thơ, cây cân bằng cần \(O(\log n)\) stack depth, nhưng worst-case lệch cần \(O(n)\). Một implementation có thể giảm stack bằng cách **đệ quy trên nhánh nhỏ hơn trước, lặp trên nhánh lớn hơn**, nhưng không tự sửa worst-case time nếu pivot vẫn cực lệch.

### 13.4. Không nhầm repeated work với repeated *state*

Trong quicksort xấu, các đoạn kích thước \(n,n-1,n-2,\ldots\) bị phân hoạch và tổng chi phí lớn. Đây là **làm nhiều việc do phân hoạch lệch**, không nhất thiết **tính lại cùng một subproblem** như Fibonacci. Memoization không phải phương thuốc tự nhiên cho pivot xấu. Cần cải thiện pivot, partition, thuật toán hoặc chiến lược hybrid phù hợp.

## 14. Hai chiều trạng thái: bài toán đếm đường đi trên lưới

Fibonacci chỉ có một state `n`. Nhiều bài toán thực tế có nhiều thành phần key, ví dụ vị trí `(row,column)`, dung lượng còn lại, chỉ số phần tử, trạng thái của automaton.

Giả sử đi từ ô \((0,0)\) đến ô \((r,c)\), mỗi bước chỉ được đi **xuống** hoặc **sang phải**. Số đường đi \(P(r,c)\) có recurrence:

\[
P(r,c)=
\begin{cases}
1, & r=0\text{ hoặc }c=0,\\
P(r-1,c)+P(r,c-1), & r,c>0.
\end{cases}
\]

### 14.1. Cây lời gọi ngây thơ lặp trạng thái

```text
                     P(2,2)
                    /      \
                P(1,2)     P(2,1)
                /    \     /    \
            P(0,2) P(1,1) P(1,1) P(2,0)
                     / \     / \
                 P(0,1) P(1,0)  ...

P(1,1) được tính nhiều lần.
```

Với \(r,c\) đủ lớn, số đường đi thực tế là tổ hợp:

\[
P(r,c)=\binom{r+c}{r}.
\]

Đệ quy ngây thơ duyệt một cây có số lá tương ứng với những đường đi, có thể tăng rất nhanh khi cả r và c lớn. Không được chỉ nói “hai nhánh nên \(O(2^{r+c})\)” như một kết quả chặt mà không xét điều kiện biên; đây là một upper bound dễ thấy, còn tăng trưởng chính xác phụ thuộc tỉ lệ r/c.

### 14.2. Đếm số trạng thái

Các state có thể xuất hiện:

\[
(0,0),(0,1),\ldots,(r,c)
\]

với số lượng tối đa:

\[
(r+1)(c+1)=O(rc)
\]

cho r,c lớn. Một memo key phải gồm **cả row và column**. Chỉ cache theo `row` là sai vì `P(row,0)` và `P(row,5)` thường không bằng nhau.

### 14.3. Java 17 top-down memoization theo hai chiều

```java
static long pathsMemo(int rows, int cols) {
    if (rows < 0 || cols < 0) {
        throw new IllegalArgumentException("Negative coordinate");
    }
    long[][] memo = new long[rows + 1][cols + 1];
    return countPaths(rows, cols, memo);
}

private static long countPaths(
    int r,
    int c,
    long[][] memo
) {
    if (r == 0 || c == 0) return 1L;
    if (memo[r][c] != 0L) return memo[r][c];

    long paths = Math.addExact(
        countPaths(r - 1, c, memo),
        countPaths(r, c - 1, memo)
    );
    memo[r][c] = paths;
    return paths;
}
```

Ở đây:

- Mỗi trạng thái nội bộ `(r,c)` được tính không quá một lần.
- `0L` có thể làm sentinel cho **các ô nội bộ** vì số đường đi đến ô hợp lệ dương; các state base trả 1 trực tiếp.
- Số trạng thái \(O((r+1)(c+1))\), thời gian tương ứng nếu phép cộng `long` là hằng số.
- Cache 2D dùng \(O((r+1)(c+1))\) phần tử; call stack có độ sâu \(O(r+c)\).
- `Math.addExact` có thể ném lỗi khi số đường đi vượt `long`.
- Mảng phải cấp phát được theo kích thước được yêu cầu; input quá lớn có thể gây `OutOfMemoryError` hoặc vấn đề kích thước mảng — **trước khi** thuật toán bắt đầu tính.

### 14.4. Bottom-up chỉ cần một hàng

```java
static long pathsIterative(int rows, int cols) {
    if (rows < 0 || cols < 0) {
        throw new IllegalArgumentException("Negative coordinate");
    }

    long[] dp = new long[cols + 1];
    java.util.Arrays.fill(dp, 1L);

    for (int r = 1; r <= rows; r++) {
        for (int c = 1; c <= cols; c++) {
            dp[c] = Math.addExact(dp[c], dp[c - 1]);
        }
    }
    return dp[cols];
}
```

Trước khi cập nhật `dp[c]` ở hàng hiện tại:

- `dp[c]` là số đường đi ở **hàng trước**, cùng cột.
- `dp[c-1]` đã được cập nhật là số đường đi ở **hàng hiện tại**, cột trước.
- Cộng hai giá trị đó đúng theo recurrence.

Thời gian \(O((rows+1)(cols+1))\), bộ nhớ phụ \(O(cols+1)\), không cần stack đệ quy. Với `rows=2, cols=2` cho kết quả 6; với `rows=0` hoặc `cols=0` trả 1 vì chỉ có một cách đi thẳng trên biên.

### 14.5. Khi nào memo vẫn thuận tiện hơn bảng đầy đủ?

Nếu grid có **ô cấm**, trạng thái có thể thay đổi và chỉ một phần nhỏ reachable, top-down memoization có thể tránh tính những ô không cần thiết. Bottom-up thường hợp với grid đều và yêu cầu tính toàn bộ bảng. Không có chiến lược thắng mọi bài toán; đừng chuyển top-down sang bottom-up chỉ vì muốn “không đệ quy” mà bỏ qua vùng trạng thái thực sự được truy cập.

## 15. Chia để trị và quy hoạch động: khác ở sự chồng lấp bài toán con

Hai ý tưởng đều có thể dùng **recurrence**, nhưng nhấn mạnh những đặc điểm khác:

| Tiêu chí | Chia để trị kinh điển | Dynamic programming |
| --- | --- | --- |
| Phần con | Thường tách thành các phần **độc lập/không chồng lấp** | Thường có **trạng thái trùng lặp** qua các nhánh |
| Cách tránh lặp | Chia đúng dữ liệu, giữ kết quả local | Cache/memo table hoặc tính theo dependency order |
| Ví dụ | Merge sort, binary search | Fibonacci, grid paths, knapsack |
| Hợp nhất kết quả | Merge/combine theo cây | Chuyển trạng thái, dùng lại kết quả đã tính |
| Hình dung | **Cây** các phần con | **DAG** các trạng thái phân biệt |
| Rủi ro chính | Mất cân bằng, combine đắt | Quá nhiều state, key/cache sai, memory |

### 15.1. Overlap không phải chỉ “hai nhánh dùng chung vùng nhớ”

Trong Java, hai lời gọi `fib(3)` dùng các primitive `int` riêng cho mỗi frame nhưng cùng **bài toán toán học**. Ngược lại, hai đoạn merge sort có thể cùng dùng một buffer tạm ở các thời điểm khác nhau nhưng không phải cùng input state. **Overlap nghĩa là yêu cầu cùng một kết quả con theo key**, không phải chia sẻ một object mutable.

### 15.2. Optimal substructure không đủ để kết luận memoization hữu ích

Một bài toán có thể giải từ các lời giải con tối ưu nhưng các lời giải con **không bị lặp**. Khi đó cache có thể thêm overhead mà không giảm số lần tính. Để quyết định DP, cần nhận diện cả:

- **Cấu trúc phụ thuộc đúng** (*optimal substructure* hoặc recurrence thích hợp).
- **Bài toán con lặp lại** hoặc cần tái dùng từ nhiều cha.
- **Không gian state** đủ nhỏ để cache có lợi.

### 15.3. Đổi kích thước state có thể đổi toàn bộ độ phức tạp

Fibonacci với key `n` có \(O(n)\) states. Grid paths với key `(r,c)` có \(O(rc)\) states. Một bài toán duyệt tập con có key là **bitmask** có thể có \(2^n\) states: memoization **không tự biến nó thành đa thức**. Nó chỉ đảm bảo mỗi state được mở rộng ít lần theo policy cache, còn tổng thời gian tối thiểu phụ thuộc số state và số transition.

### 15.4. Đếm cạnh trong DAG giúp phân tích chính xác hơn

Nếu có \(V\) trạng thái phân biệt và \(E\) dependency edges, một top-down memoization duyệt mỗi state một lần thường có thời gian:

\[
O(V+E)
\]

**nếu** kiểm tra key, chuyển trạng thái và kết hợp mỗi cạnh là \(O(1)\), cache operations amortized constant và không có chi phí phụ đắt. Nếu mỗi state phải so sánh \(n\) ứng viên hay sao chép danh sách dài, phải cộng chi phí ấy; không được gộp tất cả vào \(O(V)\) vì chỉ có V states.

## 16. Chứng minh tính đúng cho thuật toán đệ quy

Đệ quy ngắn gọn không thay thế **lập luận tại sao nó dừng và trả giá trị đúng**. Một khuôn mẫu:

1. **Định nghĩa rõ input state** và kết quả mong muốn.
2. Chọn một thước đo **hữu hạn giảm nghiêm ngặt** ở mỗi lời gọi.
3. Xác định **base cases** đúng.
4. Giả sử các lời gọi con nhỏ hơn trả đúng kết quả (giả thiết quy nạp).
5. Chứng minh bước **combine** tạo kết quả đúng cho state hiện tại.
6. Xét input biên, null, overflow và invariants tài nguyên.

### 16.1. Ví dụ cho Fibonacci

Base:

\[
F(0)=0,\quad F(1)=1.
\]

Với \(n\geq2\), giả sử hai lời gọi `fib(n-1)` và `fib(n-2)` trả đúng `F(n-1)` và `F(n-2)`. Theo định nghĩa Fibonacci, tổng của chúng là `F(n)`. Thước đo `n` giảm nghiêm ngặt, không đi xuống dưới 0 do có base cases.

Memoization **không đổi recurrence**; nó chỉ thay cách lấy kết quả cho một state đã biết. Nếu key bao trùm đúng state và cache lưu đúng giá trị, proof của thuật toán con vẫn áp dụng.

### 16.2. Ví dụ cho merge sort

Base là đoạn 0 hoặc 1 phần tử. Hai đoạn con có kích thước nhỏ hơn nếu n≥2. Sau khi đệ quy sắp đúng từng nửa, thuật toán merge luôn chọn phần tử nhỏ nhất chưa phát ra, nên dãy tổng có thứ tự và bảo toàn multiset.

### 16.3. Ví dụ cho binary search

Base/điểm dừng khi khoảng ứng viên rỗng theo invariant. Mỗi bước loại bỏ một phần không thể chứa lower bound nhờ input sorted. Độ dài khoảng giảm, nên vòng lặp dừng và trả vị trí đúng.

### 16.4. Phân tích chi phí không chứng minh tính đúng

Một hàm có recurrence `T(n)=2T(n/2)+n` vẫn có thể sắp sai nếu merge bỏ phần tử, đếm trùng hoặc vi phạm invariant. Ngược lại, một thuật toán đúng có thể cực kỳ chậm vì mở lại bài toán con. **Correctness** và **complexity** là hai yêu cầu độc lập cần kiểm chứng.

## 17. Stack, heap, cache và chi phí thực tế

### 17.1. Call stack không phải bộ nhớ cho tất cả nút trong cây

Trong thực thi tuần tự depth-first, khi một lời gọi con kết thúc, frame của nó được pop trước khi nhánh anh em chạy. Vì vậy bộ nhớ stack phụ thuộc **độ sâu tối đa của một nhánh hoạt động**, không bằng tổng số nút/lời gọi của cả cây.

| Mẫu | Độ sâu stack | Heap phụ điển hình |
| --- | --- | --- |
| Fibonacci naïve | \(O(n)\) | \(O(1)\) ngoài stack |
| Fibonacci memo | \(O(n)\) | \(O(n)\) cache |
| Fibonacci iterative | \(O(1)\) | \(O(1)\) |
| Binary search recursive | \(O(\log n)\) | \(O(1)\) ngoài stack |
| Binary search iterative | \(O(1)\) | \(O(1)\) |
| Merge sort hai nửa | \(O(\log n)\) | \(O(n)\) buffer |
| Quicksort cân bằng, triển khai thông thường | \(O(\log n)\) | In-place partition, stack là chi phí chính |
| Quicksort cực lệch, triển khai thông thường | \(O(n)\) | In-place partition, stack là chi phí chính |
| Grid paths memo | \(O(r+c)\) | \(O(rc)\) cache |

Đây là mô hình **bộ nhớ phụ** ngoài input; một implementation cụ thể có thể thêm object, closures, buffer hoặc giá trị lớn làm chi phí tăng.

### 17.2. Java không bảo đảm tail-call optimization

Một hàm đệ quy đuôi (*tail recursive*) có lời gọi đệ quy là thao tác cuối cùng:

```java
static long sumTail(long[] input, int index, long acc) {
    if (index == input.length) return acc;
    return sumTail(
        input,
        index + 1,
        Math.addExact(acc, input[index])
    );
}
```

Về mặt cấu trúc, frame cũ không cần làm thêm phép tính sau lời gọi con. Tuy nhiên **Java/JVM không cam kết tối ưu hóa tail calls**, nên với mảng cực dài bản này vẫn có thể `StackOverflowError`.

Bản vòng lặp:

```java
static long sumIterative(long[] input) {
    long acc = 0L;
    for (long value : input) {
        acc = Math.addExact(acc, value);
    }
    return acc;
}
```

tránh stack đệ quy và có bộ nhớ phụ hằng số. Một vòng lặp rõ ràng thường là lựa chọn tốt cho xử lý tuyến tính lớn trên JVM.

### 17.3. Memoization cần heap và chiến lược giữ bộ nhớ

Một cache có thể biến thời gian từ exponential xuống polynomial, nhưng trả giá bằng bộ nhớ. Nếu state space quá lớn, cache có thể làm tăng GC hoặc OOM. Với tabulation, có thể giữ một hoặc vài hàng thay vì toàn bộ bảng nếu recurrence chỉ cần những lớp trước — như `pathsIterative` ở mục 14.

### 17.4. Chi phí số lớn khác chi phí lời gọi

Fibonacci với `BigInteger` có thể tính n rất lớn, nhưng các phép cộng sau này xử lý số có **số bit tăng theo n**. Đếm \(O(n)\) phép cộng là đúng ở cấp thuật toán trạng thái, nhưng **bit complexity** tổng khác \(O(n)\) khi thao tác với số độ dài tăng. Đừng khẳng định toàn bộ runtime là tuyến tính theo n chỉ bằng số phép cộng.

### 17.5. Cache key và object equality ảnh hưởng chi phí

Với `HashMap<Key,Value>`, phân tích \(O(1)\) trung bình cho lookup đòi giả định về hashing, equality và phân phối key. Key chứa danh sách lớn hoặc mutable object có thể tốn chi phí `hashCode` hoặc làm mất khả năng tìm lại cache entry. Với state là số nguyên dày đặc từ 0 đến n, mảng thường đơn giản và dễ dự đoán hơn.

## 18. Concurrency: nhiều nhánh độc lập chưa chắc nên chạy song song

Divide and conquer thường gợi ý **parallelism**: hai phần độc lập có thể xử lý trên worker khác nhau. Nhưng lợi ích không tự xuất hiện.

### 18.1. Work, span và mức song song lý thuyết

Ta tách hai đại lượng:

- **Work \(W(n)\):** tổng công việc nếu chỉ có một worker.
- **Span \(D(n)\):** độ dài chuỗi công việc phụ thuộc dài nhất, giả sử có đủ worker, không tính overhead thực thi.

Với một phép tính đệ quy chia đôi có hai nhánh độc lập và phần combine \(\Theta(n)\) thực hiện tuần tự:

\[
W(n)=2W(n/2)+\Theta(n)=\Theta(n\log n),
\]

\[
D(n)=D(n/2)+\Theta(n)=\Theta(n)
\]

trong mô hình song song hóa **hai nhánh** nhưng vẫn merge tuần tự. Vì vậy, mặc dù hai nhánh con có thể song song, bước merge lớn ở gốc vẫn tạo critical path \(\Theta(n)\); không được nói “có log tầng nên thời gian song song sẽ log”.

### 18.2. Overhead của tạo task

Nếu n rất nhỏ, tách task có thể **tốn thời gian hơn tự tính**. Một implementation dùng Fork/Join thường có **cutoff**: với đoạn đủ nhỏ, dùng thuật toán tuần tự; chỉ fork khi công việc đủ lớn để bù overhead scheduling.

```java
// Mã giả: minh họa cutoff, không phải ForkJoinTask đầy đủ.
//
// compute(range):
//     if range.size <= THRESHOLD:
//         return sequential(range)
//     (left, right) = split(range)
//     leftTask = fork(compute(left))
//     rightResult = compute(right)
//     leftResult = join(leftTask)
//     return combine(leftResult, rightResult)
```

Để đạt tính đúng:

- Hai task không được **ghi đồng thời vào cùng vùng dữ liệu mutable** trừ khi có synchronization phù hợp.
- Các kết quả được combine phải có **thứ tự và tính kết hợp** đúng theo domain.
- Lỗi/cancellation và tài nguyên phải có cơ chế xử lý rõ.

### 18.3. Parallel hóa Fibonacci naïve thường làm vấn đề tệ hơn

`fib(n-1)` và `fib(n-2)` vốn đã tính lại rất nhiều state. Nếu tạo một task cho mọi nhánh mà **không** memoization, bạn đang phân phối **số lượng công việc hàm mũ** ra nhiều worker, đồng thời thêm overhead. Song song hóa không làm mất sự lặp lại thuật toán.

### 18.4. Cache chia sẻ giữa thread cần đồng bộ

Memoization dùng `HashMap` mutable không đồng bộ **không** an toàn khi nhiều task cùng đọc/ghi. `ConcurrentHashMap` có thể hỗ trợ một số mẫu cache, nhưng:

- Chỉ an toàn với các API/contract mà collection bảo đảm.
- Hai thread có thể cùng **bắt đầu tính** một key nếu thiết kế không phối hợp hiệu quả.
- Với các dependency recursive, cần xét **chu trình chờ/deadlock** nếu dùng future hay khóa.
- Hàm tính có side effects có thể bị gọi lại, nên không đặt hiệu ứng bắt buộc đúng một lần vào callback cache nếu API không cam kết.

Chia để trị độc lập và cache trùng trạng thái có các **mô hình sở hữu dữ liệu khác nhau**; đừng hoán đổi chúng chỉ bằng việc thêm `parallel()`.

### 18.5. Dữ liệu immutable giúp phân nhánh an toàn

Nếu input là value object bất biến hoặc các đoạn input được sở hữu rõ, việc chuyển từng đoạn cho worker độc lập dễ suy luận hơn. Một mảng mutable dùng chung có thể vẫn an toàn nếu mỗi worker chỉ sửa **vùng chỉ số không chồng lấp** và việc combine được đồng bộ, nhưng cần kiểm chứng partition và publication. “Có hai nhánh” không tự chứng minh **không có data race**.

## 19. Memoization là tối ưu hóa đúng khi có thể thay lời gọi bằng kết quả

Điều kiện cốt lõi để lấy cache hit:

\[
f(k)\text{ lần sau}\equiv f(k)\text{ lần trước}
\]

theo **hợp đồng quan sát được** cần bảo toàn. Đây là một phiên bản thực hành của **referential transparency**.

### 19.1. Hàm thuần và key đầy đủ

```java
record PriceRule(long version, int discountBps) {}

static long priceCents(
    long original,
    PriceRule rule
) {
    long product = Math.multiplyExact(
        original, (long) rule.discountBps()
    );
    return Math.subtractExact(
        original, product / 10_000L
    );
}
```

Nếu muốn memoize, key cần chứa **`original` và `rule`** (hoặc một version thật sự xác định đầy đủ rule). Cache chỉ theo `original` có thể trả giá cũ khi phần trăm giảm thay đổi.

### 19.2. Mutable key có thể làm mất entry

```java
// Phản mẫu:
//
// Map<List<String>, Integer> cache = new HashMap<>();
// List<String> key = new ArrayList<>(List.of("A"));
// cache.put(key, 1);
// key.add("B"); // Thay đổi hashCode/equality của key.
// Integer found = cache.get(key); // Không thể dựa vào kết quả.
```

Vì hashCode của List phụ thuộc các phần tử, sửa key sau khi put có thể khiến entry không còn được tìm lại qua bucket mong đợi. Dùng **immutable key** hoặc một bản snapshot, và tránh nested mutable fields có ảnh hưởng equality/hashCode.

### 19.3. Cache kết quả mutable có thể gây aliasing

Nếu cache trả lại cùng một `ArrayList` mutable, caller có thể sửa nó; cache hit sau đó không còn đại diện kết quả tính ban đầu. Cân nhắc **immutable outputs**, defensive copy hoặc một ownership contract rõ. Memoization không chỉ là vấn đề map lookup — nó là vấn đề **giữ giá trị đã tính ổn định**.

### 19.4. Không cache theo tham số quá yếu

Một thuật toán gắn với một vùng array cần mô tả đủ nguồn/vùng/version. Cache key chỉ là `length` rất dễ sai vì hai đoạn cùng độ dài có dữ liệu khác nhau. Với một hàm như `countPaths(row,col)` và grid obstacle map, key có thể cần cả **grid identity/content version** ngoài row/col, tùy phạm vi cache.

### 19.5. Memoization có lợi khi tiết kiệm tính toán lớn hơn overhead

Nếu mỗi state chỉ tốn một phép cộng rẻ và rất ít state lặp, chi phí hashing, allocation, memory retention có thể lớn hơn lượng tính lặp tránh được. Nếu mỗi state cần parse/transform tốn nhiều CPU và được yêu cầu hàng nghìn lần, cache có thể rất giá trị.

Một quyết định tốt dựa trên:

- **Số trạng thái phân biệt**.
- **Tần suất mỗi trạng thái được hỏi lại**.
- **Chi phí tính một state**.
- **Chi phí và độ ổn định của key**.
- **Bộ nhớ cache giữ lâu đến đâu**.
- **Concurrency/consistency requirements**.

## 20. Chương trình Java 17: đo cây lời gọi Fibonacci thay vì đoán

Tạo file `RecursionCallCounterDemo.java`. Chương trình dùng **counter riêng cho từng phép tính** (không có global mutable state), so sánh số lời gọi ngây thơ với số lời gọi memoized và kiểm tra kết quả bằng bản iterative.

```java
import java.util.Arrays;

public final class RecursionCallCounterDemo {
    private RecursionCallCounterDemo() {}

    static final class Metrics {
        long calls;
        long computedStates;
        long cacheHits;
    }

    static long naive(int n, Metrics metrics) {
        metrics.calls++;
        if (n < 2) return n;

        long left = naive(n - 1, metrics);
        long right = naive(n - 2, metrics);
        return Math.addExact(left, right);
    }

    static long memoized(
        int n,
        long[] cache,
        Metrics metrics
    ) {
        metrics.calls++;

        if (cache[n] >= 0L) {
            metrics.cacheHits++;
            return cache[n];
        }

        metrics.computedStates++;
        long result;
        if (n < 2) {
            result = n;
        } else {
            result = Math.addExact(
                memoized(n - 1, cache, metrics),
                memoized(n - 2, cache, metrics)
            );
        }

        cache[n] = result;
        return result;
    }

    static long iterative(int n) {
        if (n < 2) return n;
        long previous = 0L;
        long current = 1L;

        for (int i = 2; i <= n; i++) {
            long next = Math.addExact(previous, current);
            previous = current;
            current = next;
        }
        return current;
    }

    static void compare(int n) {
        // Giới hạn demo để bản naive không gây hàng tỷ
        // lời gọi; kết quả n<=30 đều vừa long.
        if (n < 0 || n > 30) {
            throw new IllegalArgumentException("Expected 0..30");
        }

        Metrics naiveMetrics = new Metrics();
        long naiveValue = naive(n, naiveMetrics);

        Metrics memoMetrics = new Metrics();
        long[] cache = new long[n + 1];
        Arrays.fill(cache, -1L);
        long memoValue = memoized(n, cache, memoMetrics);

        long iterValue = iterative(n);
        if (naiveValue != memoValue ||
            memoValue != iterValue) {
            throw new AssertionError("Fibonacci mismatch");
        }

        System.out.printf(
            "n=%d F=%d naiveCalls=%d memoCalls=%d " +
            "computedStates=%d cacheHits=%d%n",
            n,
            naiveValue,
            naiveMetrics.calls,
            memoMetrics.calls,
            memoMetrics.computedStates,
            memoMetrics.cacheHits
        );
    }

    public static void main(String[] args) {
        compare(5);
        compare(10);
        System.out.println("PASS");
    }
}
```

### 20.1. Chạy chương trình

```bash
javac RecursionCallCounterDemo.java
java RecursionCallCounterDemo
```

Output mong đợi:

```text
n=5 F=5 naiveCalls=15 memoCalls=9 computedStates=6 cacheHits=3
n=10 F=55 naiveCalls=177 memoCalls=19 computedStates=11 cacheHits=8
PASS
```

### 20.2. Hiểu từng cột

**`naiveCalls`:** mọi nút trong cây ngây thơ, kể cả những lời gọi con tính lại cùng `fib(k)`.

**`memoCalls`:** mọi lần method memo được gọi, bao gồm cả những lần trả từ cache.

**`computedStates`:** số state chưa có trong cache và được tính lần đầu. Với `n=10`, từ 0 đến 10 có 11 state.

**`cacheHits`:** số lần method memo tìm thấy kết quả có sẵn, không mở tiếp các nhánh.

Trong implementation này, `memoCalls = computedStates + cacheHits` vì mỗi lần vào method được phân loại thành **hit** hoặc **miss**. Chú ý lần gọi base case 0/1 vẫn được lưu vào cache sau lần đầu.

### 20.3. Vì sao ví dụ giới hạn n<=30?

Đây là **chương trình giảng dạy phép đếm lời gọi**, nên tránh chạy phiên bản ngây thơ với \(n=40\) gây hơn 331 triệu calls. Trình đo thời gian không cần gây tốn tài nguyên để chứng minh tăng trưởng; recurrence và counter ở n nhỏ đã minh họa đủ xu hướng. Giới hạn demo khác với giới hạn `long≤92` của Fibonacci.

### 20.4. Số lời gọi là metric kiến trúc, không phải benchmark hiệu năng

Hai chương trình có thể có **cùng số lời gọi** nhưng thời gian khác vì allocation, dữ liệu, JIT, branch prediction và memory. Ngược lại, một phiên bản có ít lời gọi hơn có thể tạo chi phí hash/copy đắt hơn. Để đo hiệu năng thật cần workload, warm-up, môi trường và công cụ benchmark thích hợp; bài này **không khẳng định thời gian milliseconds**.

### 20.5. Độc lập số liệu giữa các lần chạy

`Metrics` được tạo mới cho từng phép tính; vì thế không có `static long calls` dùng chung làm rò dữ liệu giữa các lần đo hoặc tạo data race nếu code được gọi đồng thời. Nếu đưa counter vào chính hàm pure, việc cập nhật nó làm hàm có side effect; ở đây counter là công cụ giảng dạy được **tách phạm vi** khỏi giá trị toán học.

## 21. Kỹ thuật nhận diện lặp tính toán bằng một sơ đồ

```text
    Có đệ quy?
        |
        v
    Tìm đúng state key
        |
        v
    Vẽ vài tầng cây lời gọi
        |
        +---- Có node cùng key?
        |        |
        |       Có --> Có trùng kết quả khi gọi lại?
        |                  |
        |                  +-- Có --> Memo / tabulation / local reuse
        |                  |
        |                  +-- Không --> Phụ thuộc side effect,
        |                               cần sửa hợp đồng/key trước
        |
        +---- Không --> Xem branch sizes và combine work
                         |
                         +-- Cân bằng? --> Tree-level analysis
                         |
                         +-- Lệch? --> Recurrence theo kích thước thực
        |
        v
    Xét stack, cache, overflow, mutation,
    parallelism và test
```

### 21.1. Đầu tiên phải xác định state key

Với:

- Fibonacci: key là `n`.
- Grid paths: key là `(r,c)` và **phiên bản grid** nếu có chướng ngại.
- Lũy thừa: key là `(base,exponent)`, nhưng chia đôi có thể dùng lại **local half** ngay trong một node.
- Merge sort: key không thể chỉ là `size`, vì content/range khác nhau.
- Quicksort: key là vùng dữ liệu và trạng thái phân hoạch; repeated computation không phải vấn đề cốt lõi trong worst-case pivot lệch.

### 21.2. Sau đó phân biệt ba loại “tốn kém”

| Loại chi phí | Biểu hiện | Can thiệp hợp lý |
| --- | --- | --- |
| **Lặp state** | Fibonacci cùng `fib(k)` tính lại | Memoization, tabulation |
| **Nhánh chia lệch** | Quicksort n → n−1 → ... | Pivot/partition/hybrid |
| **Combine quá nặng** | Mỗi nút làm `n²` việc | Cải thiện thao tác combine |
| **Stack quá sâu** | Tail recursion trên list rất dài | Vòng lặp/trampoline nếu phù hợp |
| **Cache quá lớn** | Nhiều state ít được dùng lại | Giới hạn key/state, tabulation theo lớp, eviction |
| **Overhead task** | Fork quá nhiều bài toán nhỏ | Cutoff/chọn mức song song |

Một thuật toán có thể gặp **nhiều loại cùng lúc**. Muốn tối ưu đúng, phải biết đang giảm loại chi phí nào, thay vì chỉ thêm một `HashMap`.

## 22. Những ngộ nhận dễ gặp khi phân tích đệ quy

| Ngộ nhận | Vì sao chưa đúng? | Cách sửa suy luận |
| --- | --- | --- |
| “Hễ có đệ quy là chậm.” | Binary search recursive vẫn \(O(\log n)\). | Xem recurrence và local work. |
| “Hễ chia đôi là \(O(\log n)\).” | Hai nhánh n/2 có tổng \(\Theta(n)\) nút; merge sort nlogn. | Đếm **số nhánh được thực thi**, không chỉ depth. |
| “Hai lời gọi con là \(O(2^n)\).” | Nếu mỗi lần giảm n/2, tổng nút có thể \(O(n)\). | Xét cả branching và mức giảm kích thước. |
| “Có hai nhánh nên chắc chắn có overlap.” | Hai nửa merge sort không cùng dữ liệu. | So state key, không so kích thước. |
| “Hai input cùng n thì cache được.” | Hai mảng cùng chiều dài có thể chứa dữ liệu khác. | Key phải mô tả bài toán thực sự. |
| “Memo làm mọi thuật toán thành đa thức.” | State space có thể là \(2^n\). | Đếm số state và transitions. |
| “Memo làm mỗi method chỉ được gọi một lần.” | Cache hit vẫn là một lần gọi kiểm tra. | Đếm misses, hits và calls riêng. |
| “Memo luôn nhanh hơn.” | Lookup/hash/allocation có overhead. | Đánh giá overlap và giá tính mỗi state. |
| “Cache theo kết quả như cache theo trạng thái.” | Nhiều state có thể cho cùng kết quả; cần tra theo input. | Dùng key của state. |
| “`fib(1)` và `fib(2)` cùng kết quả nên là cùng subproblem.” | Hai recurrence state khác nhau. | Phân biệt output equality với state identity. |
| “Fibonacci naïve có stack hàm mũ.” | Stack chỉ giữ một đường DFS; depth \(O(n)\). | Tách total work và live frames. |
| “Memoized Fibonacci có stack \(O(1)\).” | Top-down vẫn đi theo nhánh dài tới base. | Dùng iterative nếu cần bỏ stack. |
| “Bất kỳ recursion nào cũng được JVM tối ưu tail call.” | Java không cam kết TCO. | Dùng vòng lặp với depth lớn. |
| “Cứ dùng `long` là không overflow.” | Fibonacci F(93) vượt long; nhân trung gian có thể tràn. | Kiểm tra miền và dùng `Math.*Exact` hoặc BigInteger. |
| “Đếm \(O(n)\) phép cộng BigInteger nghĩa tổng thời gian \(O(n)\).” | Mỗi phép cộng số dài có chi phí theo bit length. | Nêu rõ mô hình chi phí. |
| “Master theorem áp được cho Fibonacci.” | Nhánh giảm n−1 và n−2, không phải n/b. | Dùng cách phân tích khác. |
| “Master theorem không cần kiểm điều kiện.” | Trường hợp thứ ba có regularity; dạng recurrence phải phù hợp. | Kiểm tra a, b, f và giả định. |
| “Quicksort luôn nlogn.” | Pivot lệch gây worst-case \(\Theta(n^2)\). | Ghi rõ expected/best/worst cases. |
| “Quicksort xấu do tính lặp cùng state.” | Chi phí lớn do các partition lệch và combine tuyến tính. | Chọn pivot/algorithm phù hợp. |
| “Merge sort có depth log nên time log.” | Mỗi tầng tổng việc n. | Cộng work qua log tầng. |
| “Merge sort cần \(O(n\log n)\) buffer.” | Buffer dùng lại thường \(O(n)\), stack log n. | Tách heap storage và total work. |
| “Bottom-up luôn tính ít state hơn.” | Có thể tính cả bảng dù mục tiêu chỉ cần một phần. | Chọn top-down khi sparse reachable. |
| “Lưu kết quả bằng mảng luôn an toàn.” | Sentinel có thể trùng giá trị hợp lệ; chỉ số quá lớn gây OOM. | Dùng visited flags/key range rõ. |
| “Truy hồi đúng là chắc chắn dừng.” | Thiếu measure giảm/base có thể lặp vô hạn. | Chứng minh termination riêng. |
| “Có cost recurrence đúng thì thuật toán trả đúng.” | Một merge sai vẫn có nlogn. | Chứng minh correctness và complexity riêng. |
| “Cứ fork mọi nhánh là tăng tốc.” | Task overhead và lặp state có thể tệ hơn. | Cutoff, work/span, independence. |
| “ConcurrentHashMap tự khiến memoized recursion không trùng tính.” | Cần hợp đồng atomic computation, có thể contention/cycle. | Thiết kế in-flight computation rõ. |
| “Memoize hàm có side effect luôn bảo toàn behavior.” | Cache hit bỏ qua lần gọi và hiệu ứng. | Chỉ cache theo hợp đồng tương đương thích hợp. |
| “`final` làm cache key object bất biến.” | Field reference cuối nhưng nested object có thể sửa. | Immutable key/value, ownership. |
| “Số calls là benchmark runtime.” | Một call có thể có work/alloc khác. | Đo workload thật ngoài phép đếm lý thuyết. |
| “Recursion tree chỉ dùng để vẽ, không cần định lượng.” | Tổng work theo tầng là cách phân tích rất mạnh. | Đếm nodes × local work ở mỗi tầng. |
| “Một DAG có V nút thì thuật toán luôn O(V).” | Mỗi nút có thể duyệt nhiều transitions. | Cộng cả E và work per node. |
| “Snapshot cache giải quyết transaction.” | Key/version và commit vẫn cần nhất quán. | Kiểm tra version/atomic operation ở boundary. |
| “Thêm cache vào một thuật toán sai sẽ làm nó đúng.” | Cache giữ lại kết quả sai. | Xác lập recurrence, base, invariant trước. |
| “Cùng tên hàm nghĩa cùng đầu vào.” | Function có thể đọc global state, time, random. | Bao gồm mọi dependency vào key hoặc tách pure core. |

## 23. Bài tập thực hành có lời giải

Các bài tập tập trung vào **số nút, độ sâu, local work, state overlap, điều kiện đúng, thiết kế cache và kiểm thử**. Một số đoạn chỉ là mô tả thuật toán để tự lập recurrence; không cần chạy thử phiên bản hàm mũ với n lớn.

### Bài 1 — chỉ một nhánh đệ quy

```java
static int countDown(int n) {
    if (n <= 0) return 0;
    return 1 + countDown(n - 1);
}
```

**Hỏi:** Với n≥0, số lời gọi và độ sâu stack tăng ra sao?

**Đáp án:** Có \(n+1\) lời gọi nếu tính cả `countDown(0)`. Thời gian \(\Theta(n+1)\), stack \(\Theta(n+1)\). Mỗi bước chỉ có một nhánh và mỗi nút có công việc hằng số. Không có lặp lại state trong một lần chạy theo n giảm.

### Bài 2 — độ sâu không phải tổng số nút

Một cây đầy đủ có 2 nhánh mỗi lần, kích thước giảm n/2, dừng ở n=1, n=16. **Hỏi:** có bao nhiêu tầng, lá và nút?

**Đáp án:** 5 tầng nếu đếm 0–4, 16 lá và \(2\cdot16-1=31\) nút. Độ sâu theo cạnh từ gốc tới lá là 4. Nếu mỗi nút làm \(O(1)\), tổng work \(\Theta(16)\), không phải \(\Theta(\log16)\).

### Bài 3 — recurrence merge sort

**Hỏi:** tại sao merge sort không phải \(2T(n/2)+O(1)\)?

**Đáp án:** Vì bước merge phải xử lý tất cả phần tử của hai nửa, có local work \(\Theta(n)\) tại đoạn n phần tử. Quan hệ đúng dạng \(2T(n/2)+\Theta(n)\), cho \(\Theta(n\log n)\) ở chia cân bằng.

### Bài 4 — tổng việc theo tầng

Với \(T(n)=2T(n/2)+n\), \(n=2^k\), mỗi tầng nội bộ có tổng bao nhiêu local work?

**Đáp án:** Tầng i có \(2^i\) nút, mỗi nút work \(n/2^i\), tổng \(n\). Có k tầng nội bộ nên tổng \(\Theta(n\log n)\) cộng \(\Theta(n)\) của lá.

### Bài 5 — hai nhánh nhưng không nlogn

Với \(T(n)=2T(n/2)+1\), kết quả là gì?

**Đáp án:** \(\Theta(n)\), vì tổng số nút của cây đầy đủ tới đơn vị là \(2n-1\). Work mỗi nút chỉ hằng số, không có bước merge tuyến tính.

### Bài 6 — root work chi phối

Với \(T(n)=2T(n/2)+n^2\), bậc tổng thời gian?

**Đáp án:** \(\Theta(n^2)\). Work tầng i là \(n^2/2^i\), tổng cấp số nhân bị chặn bởi một hằng số nhân \(n^2\).

### Bài 7 — recurrence binary search

**Hỏi:** binary search trên array đã sắp tăng dần chỉ tìm trong một nửa mỗi bước, recurrence là gì và dùng bao nhiêu stack nếu iterative?

**Đáp án:** \(T(n)=T(n/2)+\Theta(1)\), thời gian \(O(\log(n+1))\); iterative dùng \(O(1)\) bộ nhớ phụ. Không cần memo vì nửa bị loại bỏ không tiếp tục tính.

### Bài 8 — lower bound với phần tử lặp

```text
sorted = [1, 3, 3, 7]
target = 3
```

**Hỏi:** thuật toán `lowerBound` trong bài trả gì?

**Đáp án:** Trả 1, chỉ số đầu tiên có giá trị ≥ 3. Một binary search chỉ trả bất kỳ vị trí matching chưa chắc là lower bound; cần invariant đúng nếu yêu cầu vị trí đầu tiên.

### Bài 9 — Master theorem có áp được cho Fibonacci không?

**Đáp án:** Không theo dạng cơ bản \(aT(n/b)+f(n)\), vì Fibonacci dùng `T(n-1)` và `T(n-2)`. Phân tích riêng dựa trên recurrence giống Fibonacci cho \(\Theta(\varphi^n)\) trong mô hình cost hằng số mỗi nút.

### Bài 10 — Fibonacci n=5 bao nhiêu calls?

**Đáp án:** 15 calls, đếm từ recurrence \(C(0)=C(1)=1\), \(C(n)=1+C(n-1)+C(n-2)\). Có 6 state phân biệt (0..5), chứng tỏ tính lại cùng state nhiều lần.

### Bài 11 — chứng minh công thức số lời gọi

Cho \(C(n)=1+C(n-1)+C(n-2)\) với \(C(0)=C(1)=1\). **Hỏi:** liên hệ nó với F(n).

**Đáp án:** Đặt \(D(n)=C(n)+1\); khi đó \(D(n)=D(n-1)+D(n-2)\), \(D(0)=D(1)=2\). Suy ra \(D(n)=2F(n+1)\), nên \(C(n)=2F(n+1)-1\). Ví dụ n=10: \(2F(11)-1=2\cdot89-1=177\).

### Bài 12 — số trạng thái khi memo Fibonacci

**Hỏi:** tính `F(20)` từ memo ban đầu rỗng cần tối đa bao nhiêu state phân biệt?

**Đáp án:** 21 state từ 0 đến 20. Mỗi state được **mở rộng/tính kết quả một lần**, thời gian \(O(n)\) trong mô hình phép cộng `long` hằng số. Số **method calls** có thể lớn hơn 21 do cache hits.

### Bài 13 — memoization và call stack

**Hỏi:** memoized Fibonacci có bộ nhớ phụ \(O(1)\) không vì kết quả đã cache?

**Đáp án:** Không. Với top-down recursion, cache \(O(n)\) và call stack tối đa \(O(n)\). Nếu chỉ cần F(n), bản iterative dùng hai biến và \(O(1)\) bộ nhớ phụ trong miền số học tương ứng.

### Bài 14 — chọn sentinel hợp lệ

```java
long[] cache = new long[n + 1];
java.util.Arrays.fill(cache, -1L);
```

**Hỏi:** vì sao `-1L` hợp lệ cho Fibonacci không âm, nhưng không tự dùng cho một hàm trả cả giá trị âm?

**Đáp án:** Fibonacci có kết quả ≥0 nên `-1` không thể là kết quả hợp lệ. Với một hàm có thể trả `-1` thật, cache không phân biệt “chưa tính” với “đã tính ra -1”, làm giảm hiệu quả hoặc gây lỗi nếu logic phụ thuộc visited. Dùng cờ initialized riêng hoặc Map với key-existence.

### Bài 15 — pow bị lặp

```java
long a = power(x, n / 2);
long b = power(x, n / 2);
return a * b;
```

**Hỏi:** hai lời gọi có đáng cache toàn cục không?

**Đáp án:** Trước hết tính **một lần trong local** `long half = power(x,n/2)` rồi dùng `half*half`. Khi n giảm một nửa, phiên bản một nhánh có \(O(\log(n+1))\) calls, trong khi bản hai nhánh có \(\Theta(n)\) calls. Cache toàn cục phức tạp hơn mà không cần thiết.

### Bài 16 — lũy thừa với số mũ lẻ

**Hỏi:** từ `powerExact(3,13)`, nhánh đệ quy gọi các số mũ nào và kết quả là gì?

**Đáp án:** `13 -> 6 -> 3 -> 1 -> 0`. Tính ngược `3^1=3`, `3^3=27`, `3^6=729`, `3^13=1 594 323`. Chỉ cần \(O(\log 13)\) bước gọi vì mỗi bước chia đôi số mũ.

### Bài 17 — quy tắc 0^0

**Hỏi:** `powerExact(0,0)` trả gì? Điều này có luôn được chấp nhận trong toán học/ứng dụng không?

**Đáp án:** Code trả `1L` theo base case số mũ 0. Đây là **quy ước implementation**, không phải điều kiện bắt buộc cho mọi domain. Nếu hệ thống cần từ chối `0^0`, phải thêm validation và test trước base case.

### Bài 18 — chi phí merge sort

**Hỏi:** một merge sort cho mảng dài 64 có bao nhiêu tầng chia nửa (nếu tính cả tầng lá), và tại sao không làm việc \(O(64^2)\)?

**Đáp án:** Có 7 tầng từ 0 đến 6 (lá kích thước 1). Mỗi tầng merge xử lý tổng cộng khoảng 64 phần tử; có 6 tầng nội bộ nên tổng \(\Theta(64\log_2 64)\), không bình phương. Đó là \(n\log n\) tổng quát.

### Bài 19 — input có bị sửa bởi `sortedCopy` không?

```java
int[] source = {3, 1, 2};
int[] result =
    MergeSortDivideConquerDemo.sortedCopy(source);
```

**Đáp án:** Không, theo code `sortedCopy` clone mảng nguồn và chỉ sửa clone/buffer. Sau lời gọi `source` vẫn `[3,1,2]`, `result` là `[1,2,3]`. Tuy nhiên `result` vẫn là **mảng mutable** do caller sở hữu; thuật toán không tự tạo immutable collection.

### Bài 20 — quicksort pivot xấu

**Hỏi:** với mỗi lần partition tạo đoạn 0 và n−1, cost ngoài con là cn, tổng bao nhiêu?

**Đáp án:** \(T(n)=T(n-1)+\Theta(n)\), tổng \(n+(n-1)+\cdots+1=\Theta(n^2)\). Đây là do cây lệch/pivot không tốt, không nhất thiết do lặp trạng thái.

### Bài 21 — quicksort worst-case và stack

**Hỏi:** vì sao quicksort có thể gây `StackOverflowError` khi sắp một mảng cực lớn nếu pivot liên tục lệch?

**Đáp án:** Độ sâu nhánh có thể \(\Theta(n)\); một cách triển khai recursive ngây thơ giữ \(\Theta(n)\) frames. Có thể giảm stack bằng partition/pivot phù hợp hoặc đệ quy nhánh nhỏ rồi lặp nhánh lớn, tùy implementation, nhưng thời gian worst-case vẫn cần phân tích riêng.

### Bài 22 — grid paths có bao nhiêu state?

**Hỏi:** `countPaths(3,4)` với key `(row,col)` có tối đa bao nhiêu state trong hình chữ nhật bao quanh?

**Đáp án:** \((3+1)(4+1)=20\) state khả dĩ, gồm cả biên. Một triển khai chỉ memo các trạng thái nội bộ có thể **lưu ít entry hơn**; công thức 20 là upper bound số vị trí trong miền. Memo theo riêng `row` là sai vì các `col` khác nhau có kết quả khác.

### Bài 23 — số đường đi trong lưới nhỏ

**Hỏi:** có bao nhiêu đường đi từ (0,0) tới (2,2) nếu chỉ được đi phải hoặc xuống?

**Đáp án:** \(\binom42=6\) đường. Cả `pathsMemo(2,2)` và `pathsIterative(2,2)` đều trả 6. Với `(0,3)` chỉ có một đường đi trên biên, nên trả 1.

### Bài 24 — vì sao bottom-up lưới dùng một hàng?

**Hỏi:** trong vòng lặp cập nhật `dp[c] += dp[c-1]`, hai giá trị ở thời điểm đọc lần lượt đại diện cho gì?

**Đáp án:** `dp[c]` còn là số đường đi của **hàng trước cùng cột**; `dp[c-1]` đã là số đường đi của **hàng hiện tại cột trước**. Bởi vậy, cập nhật tại chỗ một mảng từ trái qua phải bảo toàn recurrence. Nếu đảo hướng cập nhật mà không đổi invariant, kết quả có thể sai.

### Bài 25 — cache theo kích thước là đủ chưa?

Hai đoạn mảng đều dài 4:

```text
left  = [5, 1, 4, 3]
right = [9, 0, 8, 2]
```

**Hỏi:** có thể cache `mergeSort(segment)` theo key `segment.length` không?

**Đáp án:** Không. Hai đoạn cùng kích thước nhưng chứa **dữ liệu khác**, nên kết quả khác. `n` chỉ mô tả kích thước để phân tích thời gian; memo key phải mã hóa trạng thái/đầu vào ảnh hưởng kết quả, cùng version nếu cần.

### Bài 26 — work và span

Một thuật toán chia hai nửa độc lập, rồi merge **tuần tự** \(\Theta(n)\). **Hỏi:** nếu fork được hai nhánh, time lý tưởng của critical path có nhất thiết \(O(\log n)\) không?

**Đáp án:** Không. Với \(D(n)=D(n/2)+\Theta(n)\), span \(\Theta(n)\) do chuỗi merge tại các mức trên một đường phụ thuộc. Work vẫn \(\Theta(n\log n)\). Fork hai nhánh không làm bước merge tuần tự biến mất.

### Bài 27 — memoization cho callback không thuần

```java
// Hàm giả định:
// int f(int n) { return n + currentBonus.get(); }
```

**Hỏi:** cache theo n có đúng khi `currentBonus` thay đổi không?

**Đáp án:** Không, vì cùng n có thể cho output khác. Đưa bonus snapshot/version vào key hoặc làm một phép tính thuần với tham số `(n,bonus)`; cache local theo phiên nếu cần. `AtomicInteger` chỉ làm access có concurrency semantics, không tạo purity.

### Bài 28 — key mutable

```java
Map<List<String>, Long> cache = new HashMap<>();
List<String> key = new ArrayList<>(List.of("A"));
cache.put(key, 1L);
key.add("B");
```

**Hỏi:** tại sao một `cache.get(key)` sau đó có thể không tìm thấy value?

**Đáp án:** `List.hashCode` thay đổi theo phần tử; HashMap có thể đang giữ entry ở bucket được chọn từ hash lúc `put`. Key mutable vi phạm giả định về hash/equality ổn định. Dùng immutable key snapshot hoặc value object rõ ràng.

### Bài 29 — memoization và số cạnh

Một DAG có 100 state phân biệt nhưng mỗi state thử 1000 transition, mỗi transition \(O(1)\). Có thể kết luận memoization tổng thời gian \(O(100)\) không?

**Đáp án:** Không. Phải tính cả transitions: khoảng \(100\times1000=100\,000\) bước ngoài overhead state lookup. Tùy mô hình, phân tích \(O(V+E)\) với \(V=100\) và \(E\) tới 100 000. Memo hóa mỗi state một lần **không làm miễn phí công việc tại state**.

### Bài 30 — chọn hướng giải cho ba workload

Cho ba bài toán:

1. Tính Fibonacci thứ 90 theo `long`.
2. Sắp xếp một mảng primitive lớn nhưng memory phụ bị giới hạn.
3. Tính một recurrence trên grid nhiều chướng ngại, chỉ vài state reachable.

**Đáp án tham khảo:**

1. Chọn iterative Fibonacci \(O(n)\) time, \(O(1)\) extra space; `F(90)` còn vừa long. Nếu cần n rất lớn, chọn BigInteger/thuật toán khác và phân tích bit complexity.
2. Xem lại hợp đồng sorting và bộ nhớ: merge sort bản dùng buffer \(O(n)\) có thể không phù hợp; cân nhắc thuật toán in-place hoặc thư viện chuẩn theo yêu cầu ổn định, worst-case và mutation. Không suy quicksort luôn tốt nếu worst-case quan trọng.
3. Top-down memo theo key chứa vị trí và grid version/obstacle state thích hợp, chỉ tính state reachable; cần tránh recursion sâu và kiểm tra số state nếu dữ liệu lớn.

Điểm chung là **nhìn vào cấu trúc bài toán và yêu cầu đầu ra trước**, rồi mới chọn kỹ thuật đệ quy, cache hay vòng lặp.

## 24. Checklist phân tích một thuật toán đệ quy hoặc chia để trị

### 24.1. Tính đúng và điểm dừng

1. **State của bài toán được định nghĩa đủ chưa?** Chỉ số, đoạn dữ liệu, cấu hình, version?
2. **Có một thước đo giảm nghiêm ngặt ở mỗi lời gọi con không?** Tránh recursion vô hạn.
3. **Base case có xử lý input rỗng/nhỏ nhất không?** Không chỉ trường hợp n=1 nếu n=0 có thể đến.
4. **Mỗi nhánh con có nhỏ hơn bài toán cha không?** Xét cả input lẻ, floor/ceil.
5. **Combine có bảo toàn invariant không?** Sắp xếp, tổng, số đường đi, thứ tự.
6. **Có lập luận quy nạp cho kết quả không?** Không chỉ dựa vào vài test.
7. **Có tách lỗi domain và lỗi overflow không?** Tránh trả giá trị sai lặng lẽ.
8. **Input có tiền điều kiện gì?** Binary search cần dữ liệu sorted, comparator cần thứ tự phù hợp.
9. **Kết quả cần giữ nguyên input không?** Chọn mutation local/clone hay ownership rõ.
10. **Đầu ra mutable hay immutable theo hợp đồng?** Không suy từ việc dùng `final`.

### 24.2. Recurrence và recursion tree

11. **\(n\) đo cái gì?** Số phần tử, số bit, chiều dài, số state?
12. **Có bao nhiêu lời gọi con thực sự chạy?** Đừng đếm số nhánh không được thực thi.
13. **Kích thước mỗi nhánh là bao nhiêu?** `n-1`, `n/2`, hay phụ thuộc pivot?
14. **Local work mỗi node đã loại trừ chi phí con chưa?** Tránh đếm trùng.
15. **Cây cân bằng hay lệch?** Độ sâu không tự suy từ số nhánh.
16. **Có bao nhiêu nút mỗi tầng?** Với hai nửa, tầng i có khoảng \(2^i\) nút.
17. **Local work mỗi node mỗi tầng là bao nhiêu?** Ví dụ \(n/2^i\) cho merge.
18. **Tổng việc mỗi tầng có hằng số, tăng hay giảm?** Xác định tầng chi phối.
19. **Có tính cả chi phí lá không?** Đặc biệt khi leaf work lớn hơn internal work.
20. **Có áp Master theorem đúng dạng không?** Kiểm tra a, b, f, regularity và các trường hợp biên.
21. **Có nhầm Fibonacci với \(aT(n/b)\) không?** Tránh dùng định lý sai tiền đề.
22. **Đã phân biệt tight bound \(\Theta\) với upper bound \(O\) chưa?** Ví dụ Fibonacci \(\Theta(\varphi^n)\) chặt hơn \(O(2^n)\).
23. **Có phân biệt worst-case, expected và average-case không?** Quicksort cần nói rõ.

### 24.3. Lặp trạng thái và memoization

24. **Có vẽ vài tầng cây và đánh dấu key trùng không?** Fibonacci lặp `fib(3)`, `fib(2)`.
25. **Key cache mô tả đủ toàn bộ dependency không?** Không chỉ dùng kích thước nếu content khác.
26. **Có phân biệt state equality và result equality không?** `F(1)=F(2)` không cùng state.
27. **Số state phân biệt là bao nhiêu?** \(O(n)\), \(O(rc)\), \(O(2^n)\) hay hơn?
28. **Mỗi state thử bao nhiêu transition?** Tổng thời gian thường gồm cả \(E\)/local work.
29. **Có cache hits thực sự đủ nhiều để bù overhead không?** Tránh memoization máy móc.
30. **Có lời gọi trùng ngay trong một node để lưu local không?** Ví dụ lũy thừa chia đôi.
31. **Cache có sentinel không trùng kết quả hợp lệ không?** Nếu không, dùng visited flag.
32. **Cache key có immutable/stable equality/hashCode không?** Không dùng key mutable tùy tiện.
33. **Cached value có bị caller sửa qua alias không?** Cân nhắc immutable result/ownership.
34. **Scope cache đúng chưa?** Per-call, per-request, per-version hay toàn cục.
35. **Có memory limit/eviction không?** Tránh giữ mọi state vô thời hạn.
36. **Hàm có đủ thuần để cache không?** Global state, clock, random và I/O có thể phá tương đương.
37. **Có cần ghi version/policy trong key không?** Tránh stale results.

### 24.4. Chi phí bộ nhớ và concurrency

38. **Đã phân biệt total calls, depth stack và heap chưa?** Ba đại lượng khác nhau.
39. **JVM có chắc tối ưu tail recursion không?** Không được dựa vào TCO.
40. **Tabulation có thể giữ một hoặc hai hàng không?** Tối ưu bộ nhớ khi recurrence cho phép.
41. **Giá trị toán học có vượt `int`/`long` không?** Dùng exact arithmetic/BigInteger theo domain.
42. **Có tính chi phí bit của BigInteger khi n lớn không?** Số phép cộng không phải toàn bộ runtime.
43. **Có khả năng `StackOverflowError`/`OutOfMemoryError` không?** Xét input và state space.
44. **Các nhánh có thật sự độc lập để chạy song song không?** Không cùng ghi mutable state ngoài contract.
45. **Có cutoff để tránh tạo task quá nhỏ không?** Fork/Join có scheduling overhead.
46. **Có đánh giá work/span không?** Merge tuần tự có thể là critical path lớn.
47. **Cache chia sẻ thread có protocol đồng bộ không?** Không nhầm ConcurrentHashMap với computation exactly-once.

### 24.5. Kiểm thử và vận hành

48. **Có test base, singleton và số lẻ không?** Tránh off-by-one ở split.
49. **Có test các bản naive/memo/iterative cho cùng kết quả không?** Kiểm chứng recurrence.
50. **Có test số calls/state ở input nhỏ không?** Dễ nhận ra lặp tính.
51. **Có test sorted order và giữ multiset với merge sort không?** Không chỉ nhìn ba phần tử.
52. **Có test lower bound với duplicate, target thiếu, target ở hai đầu không?** Đúng invariant.
53. **Có test quy tắc số học \(0^0\), exponent âm và overflow không?** Làm rõ contract.
54. **Có test cache key mutable/version không?** Ngăn regression sai khó tìm.
55. **Có dùng dữ liệu đo thật cho tối ưu hiệu năng không?** Không chỉ dựa trên số lời gọi.
56. **Có đo đúng cùng semantics/validation khi so giải pháp không?** Không hy sinh correctness để “nhanh”.
57. **Có tách metrics/benchmark khỏi pure core không?** Giảm side effects ẩn.
58. **Có nêu rõ áp dụng top-down hay bottom-up vì lý do gì không?** Chọn theo state reachability, stack, memory.
59. **Có giải thích chính xác loại chi phí đang tối ưu không?** Repeated state, unbalanced partition, combine work hay cache overhead.
60. **Có tài liệu về giới hạn input và tài nguyên không?** Ghi domain, complexity và failure modes để người dùng API quyết định.

## 25. Tóm tắt và mô hình tư duy cuối bài

### 25.1. Một sơ đồ để ra quyết định

```text
                          Bài toán
                             |
                      Có recurrence?
                             |
                             v
                   Xác định state key
                             |
                             v
                   Chứng minh base/step
                             |
                             v
                   Vẽ cây lời gọi nhỏ
                             |
                 +-----------+-----------+
                 |                       |
           Trùng key nhiều?         Không trùng key?
                 |                       |
                Có                       |
                 v                       v
          Pure + key ổn định?    Đếm branch sizes,
                 |               combine work, levels
                 v                       |
       Memoization / tabulation           |
                 |                       |
                 +-----------+-----------+
                             |
                             v
                 Tính tổng thời gian
                 + stack + heap + I/O
                             |
                             v
                Kiểm thử tính đúng / lỗi
                             |
                             v
                  Chọn cách triển khai
```

### 25.2. Năm phép so sánh cần nhớ

| Tình huống | Cách suy luận đúng |
| --- | --- |
| Fibonacci naïve | State trùng lặp → cây lớn → \(\Theta(\varphi^n)\) |
| Fibonacci memoized | Mỗi n tính một lần → \(O(n)\) state, \(O(n)\) stack |
| Fibonacci iterative | Cùng recurrence nhưng chỉ giữ hai giá trị → \(O(n)\) time, \(O(1)\) space |
| Binary search | Một nửa được chọn mỗi bước → \(O(\log n)\) time |
| Merge sort | Hai nửa không chồng lấp, merge \(O(n)\) mỗi tầng → \(O(n\log n)\) |
| Quicksort pivot lệch | Nhánh n−1, partition tuyến tính → \(O(n^2)\) worst case |
| Power by squaring | Một lời gọi `e/2` được dùng hai lần trong biểu thức → \(O(\log e)\) calls |

### 25.3. “Chi phí lặp lại phép tính” phải được định nghĩa bằng state

Cùng một subproblem nghĩa là **cùng đầu vào có ý nghĩa về kết quả**, không phải:

- Hai biến cùng tên.
- Hai đoạn có cùng độ dài.
- Hai lời gọi cùng trả kết quả trùng ngẫu nhiên.
- Hai callback cùng đọc một vùng bộ nhớ mutable ở những thời điểm khác nhau.

Ngược lại, hai lời gọi `fib(3)` thật sự là cùng một subproblem vì Fibonacci là một hàm toán học xác định theo `n`. Đây là nơi lưu kết quả có thể an toàn và hiệu quả.

### 25.4. Kết nối trực tiếp với tư duy lập trình hàm

**Hàm thuần** giúp cache một trạng thái mà không sợ kết quả đổi theo clock/global state; **dữ liệu bất biến** giữ key và value ổn định; **hàm bậc cao** cho phép cung cấp comparator, reducer và policy biến đổi mà thuật toán chia để trị không cần biết kiểu dữ liệu cụ thể; **hợp thành** cho phép xây pipeline gồm những bước độc lập; **đệ quy** diễn đạt cấu trúc phân rã; **lazy evaluation** và tối ưu runtime đòi không dựa vào số lần callback được gọi để thực hiện hiệu ứng bắt buộc.

Nhưng một phiên bản pure theo hành vi quan sát vẫn có thể sử dụng buffer mutable cục bộ để tối ưu — như merge sort clone input rồi chỉ sửa các buffer nội bộ. Điều quan trọng là **quyền sở hữu dữ liệu và tính đúng của hợp đồng đầu ra**, không phải một mệnh lệnh tuyệt đối “không bao giờ dùng biến mutable”.

### 25.5. Kết luận

**Cây lời gọi** cho thấy một thuật toán đang thực hiện **bao nhiêu công việc**, còn **đồ thị trạng thái** cho thấy bao nhiêu **kết quả phân biệt** thật sự cần tính. Sự khác biệt giữa hai hình ảnh ấy lý giải tại sao một công thức đệ quy rất ngắn có thể chạy chậm, tại sao memoization đôi khi tạo thay đổi lớn, và tại sao các thuật toán chia để trị có hai nhánh như merge sort vẫn hiệu quả.

Để phân tích một hàm đệ quy, hãy viết **recurrence từ công việc thực tế**, cộng **local work theo từng tầng**, đánh dấu **trạng thái bị tính lặp**, rồi xem **stack, heap, overflow, concurrency và side effects**. Nếu các subproblems độc lập, chọn chia để trị cân bằng và combine hợp lý. Nếu cùng trạng thái xuất hiện ở nhiều nhánh, cân nhắc memoization hoặc tabulation. Nếu chỉ cần kết quả của một state con hai lần, đôi khi chỉ một biến local là đủ.

**Điểm cốt lõi:** đệ quy không tự nhanh hay chậm; hiệu năng xuất phát từ **hình dạng cây, chi phí mỗi nút và mức tái sử dụng trạng thái**. Khi hiểu ba yếu tố ấy, bạn có thể chuyển từ “code chạy đúng cho n nhỏ” sang một thiết kế **đúng về ngữ nghĩa, dự đoán được chi phí và có thể mở rộng trong giới hạn tài nguyên thực tế**.


