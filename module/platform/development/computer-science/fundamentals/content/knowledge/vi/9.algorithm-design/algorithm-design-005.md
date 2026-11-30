# Quy hoạch động, trạng thái và bài toán con chồng lặp

> **Chương:** Thiết kế thuật toán  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính từ tư duy tính toán, biểu diễn thông tin, logic và thuật toán đến cấu trúc dữ liệu, độ phức tạp; liên hệ với chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Giả sử cần tính số cách leo một cầu thang 40 bậc khi mỗi lần được bước lên 1 hoặc 2 bậc. Ta có thể dùng đệ quy: số cách lên bậc thứ 40 bằng số cách lên bậc 39 cộng số cách lên bậc 38. Nhưng nếu triển khai trực tiếp, máy sẽ tính lại số cách lên bậc 38, 37, 36… rất nhiều lần. **Quy hoạch động** (*dynamic programming*, DP) khai thác một quan sát quan trọng: nhiều nhánh của lời giải thực chất hỏi lại **cùng một bài toán con**.

Quy hoạch động không đơn giản là “dùng mảng” hay “thay đệ quy bằng vòng lặp”. Đây là **phương pháp thiết kế thuật toán**: chọn trạng thái biểu diễn chính xác bài toán con, xác định quan hệ giữa các trạng thái, giải mỗi trạng thái cần thiết một lần và dùng lại kết quả. Mức độ hiệu quả phụ thuộc vào **số trạng thái phân biệt**, **chi phí chuyển trạng thái** và **thứ tự giải các phụ thuộc**.

Sau bài này, bạn có thể:

1. Phân biệt **bài toán con chồng lặp** (*overlapping subproblems*) và **cấu trúc con tối ưu** (*optimal substructure*).
2. Thiết kế **trạng thái DP**, công thức chuyển, điều kiện cơ sở, thứ tự tính và vị trí chứa đáp án.
3. Dùng hai kỹ thuật **ghi nhớ kết quả đệ quy** (*memoization*) và **điền bảng từ dưới lên** (*tabulation*).
4. Giải thích vì sao Fibonacci, bài toán đổi tiền tối thiểu, ba lô 0/1 và dãy con chung dài nhất thích hợp với DP.
5. Chứng minh tính đúng đắn bằng quy nạp hoặc bất biến của quá trình điền bảng.
6. Phân tích độ phức tạp từ không gian trạng thái, số chuyển trạng thái và bộ nhớ lưu kết quả.
7. Nhận diện các lỗi thường gặp: trạng thái thiếu thông tin, nhầm bài toán 0/1 với không giới hạn, sai chiều duyệt và đếm trùng.

## 1. Từ đệ quy đến bài toán con chồng lặp

Xét dãy Fibonacci:

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\ \text{khi }n\ge2.
\]

Các số hạng đầu là **0, 1, 1, 2, 3, 5, 8, 13…**. Một cài đặt đệ quy trực tiếp:

~~~python
def fib_naive(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n < 2:
        return n
    return fib_naive(n - 1) + fib_naive(n - 2)
~~~

Để tính `fib_naive(5)`, các lời gọi chính tạo cây:

~~~text
                          F(5)
                   /                 \
                F(4)                 F(3)
              /      \              /    \
           F(3)      F(2)         F(2)  F(1)
          /    \     /    \       /    \
       F(2)   F(1) F(1) F(0)   F(1)  F(0)
      /    \
   F(1)   F(0)
~~~

Những lời gọi **F(3)**, **F(2)** và các trạng thái nhỏ hơn xuất hiện ở nhiều nhánh. Chúng không phải các bài toán khác nhau chỉ vì được gọi từ những vị trí khác nhau: với cùng đối số `n`, kết quả Fibonacci là như nhau.

### 1.1. Bài toán con chồng lặp là gì?

Một bài toán có **bài toán con chồng lặp** khi quá trình phân rã có thể yêu cầu giải **cùng một bài toán con nhiều lần**. Mỗi bài toán con cần được nhận diện bằng thông tin đủ xác định kết quả của nó, gọi là **trạng thái**.

Trong Fibonacci:

- Trạng thái: một số nguyên `n`.
- Đầu ra của trạng thái: `F(n)`.
- Phụ thuộc: `n-1` và `n-2`.
- Tổng số trạng thái phân biệt để tính `F(N)`: **N+1** trạng thái `0..N`.

Một cây lời gọi có thể chứa rất nhiều **lần xuất hiện**, trong khi số trạng thái **khác nhau** chỉ tuyến tính theo N. DP tận dụng chính sự chênh lệch ấy.

### 1.2. Không phải đệ quy nào cũng cần quy hoạch động

Một thuật toán duyệt cây mà mỗi nút chỉ được ghé đúng một lần không nhất thiết tính lại bài toán con nào. Nếu các bài toán con **không chồng lặp**, lưu kết quả có thể không mang lại lợi ích tương xứng với chi phí bộ nhớ.

Ví dụ, merge sort phân chia một dãy thành các phần con không giao nhau ở mỗi mức; trong cách cài đặt chuẩn, mỗi đoạn được xử lý theo cấu trúc chia để trị đã định, không tự động có nhiều lời gọi cho **cùng một đoạn**. Bởi vậy, “có đệ quy” không phải tiêu chí đủ để chọn DP.

## 2. Hai đặc điểm cần nhận diện: chồng lặp và cấu trúc con

**Chồng lặp** trả lời: “Có đang giải lại cùng một câu hỏi không?”.

**Cấu trúc con tối ưu** trả lời: “Nếu đang tìm lời giải tối ưu, có thể tạo lời giải tối ưu của bài toán lớn từ lời giải tối ưu của các bài toán con được định nghĩa phù hợp không?”.

Ví dụ, muốn tìm **số đồng xu ít nhất** để tạo số tiền `A`, nếu đồng xu cuối cùng có mệnh giá `c`, phần tiền `A-c` cần được giải bằng **số xu ít nhất**. Nếu không, ta có thể thay phần đó bằng lời giải tốt hơn và cải thiện toàn bộ lời giải, mâu thuẫn với tính tối ưu. Đây là cơ sở để viết quan hệ truy hồi của bài toán đổi tiền.

Tuy nhiên, không phải DP chỉ dùng cho bài toán **tối ưu hóa**. DP còn dùng để:

- **Đếm** số phương án: số cách leo cầu thang, số đường đi.
- **Kiểm tra tồn tại:** có thể chọn một số phần tử đạt tổng cần thiết không?
- **Tính giá trị tối ưu:** ít đồng xu nhất, lợi ích ba lô lớn nhất.
- **Xây dựng lời giải:** truy vết lựa chọn dẫn đến một phương án cụ thể.
- **Tổng hợp xác suất hoặc giá trị kỳ vọng** khi trạng thái và quan hệ phụ thuộc phù hợp.

Với bài toán đếm, điều cốt lõi không phải “cấu trúc con tối ưu” theo nghĩa cực trị, mà là **phân rã kết quả thành các bài toán con, không đếm trùng và có thể tái sử dụng kết quả**.

### 2.1. Một trạng thái phải giữ đủ thông tin

Không thể lấy kết quả từ cache chỉ vì hai lời gọi “trông gần giống nhau”. Nếu kết quả phụ thuộc vào **vị trí đang xét**, **dung lượng còn lại** và **các vật đã dùng**, nhưng khóa cache chỉ chứa dung lượng, hai bài toán khác nhau có thể bị nhầm làm một.

Thiết kế DP tốt cần trả lời:

1. **Hai tình huống nào được coi là cùng một trạng thái?**
2. **Với trạng thái đó, kết quả có được xác định hoàn toàn không?**
3. **Từ trạng thái này, có thể chuyển sang những trạng thái nhỏ hơn hoặc đã được tính nào?**
4. **Các chuyển trạng thái đã bao phủ hết phương án hợp lệ và tránh đếm trùng chưa?**

## 3. Quy trình thiết kế một thuật toán DP

Thay vì đoán ngay một công thức, hãy đi theo các bước có thể kiểm tra:

| Bước | Câu hỏi | Sản phẩm |
|---|---|---|
| 1. Đặc tả | Đầu vào hợp lệ và kết quả cần trả là gì? | Tiền/hậu điều kiện, ca biên |
| 2. Trạng thái | Bài toán con cần biết những tham số nào? | Ví dụ `dp[i]`, `dp[i][w]` |
| 3. Ý nghĩa | Mỗi ô trong bảng biểu diễn **chính xác** điều gì? | Một câu định nghĩa không mơ hồ |
| 4. Lựa chọn | Bước cuối hoặc quyết định hiện tại có những khả năng nào? | Nhánh lấy/bỏ, bước 1/2, đồng xu cuối |
| 5. Chuyển trạng thái | Kết quả hiện tại được tổ hợp từ những trạng thái nào? | Công thức truy hồi |
| 6. Cơ sở | Bài toán con nhỏ nhất có đáp án gì? | `dp[0]`, hàng/cột đầu |
| 7. Thứ tự | Trạng thái phụ thuộc đã có kết quả trước chưa? | Đệ quy có cache hoặc thứ tự vòng lặp |
| 8. Kết quả | Đáp án cuối nằm ở ô nào? | `dp[n]`, `dp[n][W]`… |
| 9. Chứng minh | Các phương án được xét đủ và đúng không? | Quy nạp/bất biến |
| 10. Chi phí | Có bao nhiêu trạng thái và bao nhiêu chuyển cho mỗi trạng thái? | Thời gian, bộ nhớ, phạm vi khả thi |

**Câu quan trọng nhất** là bước 3. Nếu không thể diễn đạt `dp[i][j]` bằng một câu có đầy đủ điều kiện, công thức chuyển có nguy cơ đang giải một bài toán khác với yêu cầu.

### 3.1. Hình dung như đồ thị phụ thuộc trạng thái

Một trạng thái là một đỉnh; nếu giá trị trạng thái A cần giá trị B, ta vẽ mũi tên từ A đến B. Với Fibonacci:

~~~text
F(5) ──→ F(4) ──→ F(3) ──→ F(2) ──→ F(1)
  │         │         │         └────→ F(0)
  │         │         └────────────────→ F(1), F(2)
  │         └──────────────────────────→ F(2), F(3)
  └────────────────────────────────────→ F(3)
~~~

Đây là **đồ thị phụ thuộc**, không phải cây lời gọi: mỗi trạng thái phân biệt chỉ cần xuất hiện một lần. Các mũi tên hướng đến trạng thái nhỏ hơn, nên có thể tính chúng từ nhỏ lên lớn hoặc dùng đệ quy có nhớ. Trong các bài DP thông dụng, các phụ thuộc cần được tổ chức theo thứ tự **không tạo vòng lặp phụ thuộc chưa giải**, thường tương ứng một đồ thị có hướng không chu trình (DAG).

## 4. Hai cách thực hiện DP: memoization và tabulation

### 4.1. Top-down: đệ quy có ghi nhớ (*memoization*)

~~~python
from functools import lru_cache


def fibonacci_memo(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    @lru_cache(maxsize=None)
    def solve(k: int) -> int:
        if k < 2:
            return k
        return solve(k - 1) + solve(k - 2)

    return solve(n)


assert fibonacci_memo(10) == 55
~~~

Khi `solve(8)` đã được tính, một lần gọi khác cho `solve(8)` có thể lấy trực tiếp từ cache. Với N không âm:

- Có **N+1** trạng thái có thể cần tính.
- Mỗi trạng thái thực hiện số phép cộng và tra cache hằng số trong mô hình số học đơn giản.
- Thời gian **O(N)**, bộ nhớ cache **O(N)**, chưa tính độ lớn số Fibonacci.
- Ngăn xếp đệ quy có thể sâu **O(N)**, nên N lớn có thể vượt giới hạn đệ quy của Python dù kết quả toán học hoàn toàn xác định.

**Lưu ý:** cache cần khóa phản ánh đầy đủ trạng thái; nếu trạng thái phụ thuộc dữ liệu có thể thay đổi bên ngoài, việc tái sử dụng kết quả cũ không còn hiển nhiên đúng.

### 4.2. Bottom-up: điền bảng (*tabulation*)

~~~python
def fibonacci_table(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n < 2:
        return n

    dp = [0] * (n + 1)
    dp[1] = 1
    for i in range(2, n + 1):
        dp[i] = dp[i - 1] + dp[i - 2]
    return dp[n]


assert fibonacci_table(0) == 0
assert fibonacci_table(1) == 1
assert fibonacci_table(10) == 55
~~~

Ở lượt `i`, hai kết quả `dp[i-1]` và `dp[i-2]` đã được tính. Đây là **thứ tự tô pô** của các phụ thuộc. Độ phức tạp theo số phép toán cơ bản là **O(N)** thời gian, **O(N)** bộ nhớ để lưu cả bảng.

### 4.3. Tối ưu bộ nhớ khi chỉ cần hai trạng thái trước

~~~python
def fibonacci_rolling(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


assert fibonacci_rolling(0) == 0
assert fibonacci_rolling(1) == 1
assert fibonacci_rolling(10) == 55
~~~

Chỉ giữ `a=F(k)` và `b=F(k+1)` ở mỗi lượt nên dùng **O(1) biến số nguyên phụ trợ**. Điều đó không có nghĩa bộ nhớ tính theo **bit** luôn O(1): với N lớn, số Fibonacci chứa ngày càng nhiều chữ số.

### 4.4. Chọn top-down hay bottom-up?

| Tiêu chí | Top-down có cache | Bottom-up |
|---|---|---|
| Cách bắt đầu | Từ câu hỏi cần giải, gọi bài toán con | Từ điều kiện cơ sở, điền theo thứ tự |
| Trạng thái được tính | Thường chỉ trạng thái **được truy cập** | Có thể tính toàn bộ bảng được thiết kế |
| Cách viết | Gần công thức đệ quy | Cần xác định thứ tự phụ thuộc |
| Bộ nhớ | Cache + ngăn xếp lời gọi | Bảng; có thể dùng rolling array |
| Rủi ro | Vượt độ sâu đệ quy, khóa cache sai | Lỗi thứ tự duyệt, khởi tạo sai |
| Tính đúng đắn | Dựa trên cùng quan hệ truy hồi | Dựa trên cùng quan hệ truy hồi |

Không có quy tắc “top-down luôn chậm hơn” hoặc “bottom-up luôn tốt hơn”. Điều cần đánh giá là **số trạng thái thực sự dùng**, chi phí lời gọi và cấu trúc phụ thuộc của bài toán.

## 5. Ví dụ đếm cách leo cầu thang: trạng thái và phương án cuối

**Bài toán:** có N bậc; mỗi bước đi lên **1 hoặc 2 bậc**, không vượt quá bậc N. Hỏi có bao nhiêu **dãy bước đi** khác nhau để đến đúng bậc N? Cho phép N=0, khi đó quy ước có **một dãy rỗng**.

### 5.1. Chọn trạng thái

\[
dp[i]=\text{số dãy bước hợp lệ để đến đúng bậc }i.
\]

Bước cuối để đến bậc i, khi \(i\ge2\), chỉ có thể là:

- Đi từ bậc \(i-1\) lên bằng **1 bước**.
- Đi từ bậc \(i-2\) lên bằng **2 bước**.

Hai nhóm **rời nhau** vì độ dài bước cuối khác nhau, và bao phủ mọi dãy bước hợp lệ. Vì vậy:

\[
dp[0]=1,\quad dp[1]=1,\quad
dp[i]=dp[i-1]+dp[i-2]\quad(i\ge2).
\]

| Bậc i | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| Số cách `dp[i]` | 1 | 1 | 2 | 3 | 5 | 8 |

Với N=3, ba dãy bước là **[1,1,1]**, **[1,2]** và **[2,1]**. Hai dãy `[1,2]` và `[2,1]` là **hai cách khác nhau** vì thứ tự các bước khác nhau.

### 5.2. Mã Python

~~~python
def count_stair_ways(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be non-negative")

    dp = [0] * (n + 1)
    dp[0] = 1
    for i in range(1, n + 1):
        dp[i] += dp[i - 1]
        if i >= 2:
            dp[i] += dp[i - 2]
    return dp[n]


assert count_stair_ways(0) == 1
assert count_stair_ways(1) == 1
assert count_stair_ways(3) == 3
assert count_stair_ways(5) == 8
~~~

Thời gian **O(N)**, bảng **O(N)** số nguyên. Nếu chỉ cần số cách ở bậc cuối và không cần truy vết, có thể giữ hai giá trị trước tương tự Fibonacci.

### 5.3. Khi nào công thức phải đổi?

Nếu một bậc bị **cấm đặt chân**, `dp[i]` phải bằng 0 ở bậc cấm; nếu một lần có thể bước **1, 2 hoặc 3**, công thức có thêm `dp[i-3]` cho i đủ lớn. Nếu câu hỏi chuyển thành “**ít bước nhất**” thay vì “**có bao nhiêu cách**”, phép cộng số phương án không còn đúng: ta phải dùng phép **lấy giá trị nhỏ nhất**.

**Chọn được đúng phép tổng hợp** là phần cốt lõi của việc xây dựng quan hệ DP.

## 6. Đổi tiền tối thiểu: bài toán con tối ưu và phản ví dụ cho tham lam

**Đặc tả:** cho các mệnh giá nguyên **dương** `coins`, mỗi mệnh giá có thể dùng **không giới hạn lần**, và số tiền nguyên không âm `amount`. Hãy tìm **số đồng xu ít nhất** để tạo đúng `amount`; nếu không tạo được, trả về `None`. Không xét giới hạn số lượng từng loại tiền.

### 6.1. Vì sao chọn tham lam có thể sai?

Giả sử các mệnh giá là **[1, 3, 4]**, cần tạo **6**:

- Chọn đồng lớn nhất trước: 4, rồi 1, rồi 1 → **3 đồng**.
- Chọn 3 và 3 → **2 đồng**, tốt hơn.

Chiến lược “luôn lấy đồng lớn nhất còn dùng được” **không tối ưu với mọi bộ mệnh giá**. Đây là phản ví dụ để thấy ta cần xét nhiều lựa chọn.

### 6.2. Thiết kế trạng thái và truy hồi

\[
dp[a]=\text{số xu ít nhất để tạo số tiền }a.
\]

Đặt `dp[0]=0`. Nếu không thể tạo số tiền a thì biểu diễn `dp[a]=+\infty`. Với \(a\ge1\):

\[
\boxed{
dp[a]=1+\min_{\substack{c\in coins\\c\le a}}dp[a-c].
}
\]

Quy ước \(\min\) trên tập không có lựa chọn khả thi là \(+\infty\); \(1+\infty=\infty\). Mỗi phương án tạo a đều có một đồng xu cuối cùng c, phần còn lại phải tạo a−c. Nếu phần còn lại chưa tối ưu, thay bằng phương án ít xu hơn sẽ cải thiện cả phương án, nên có thể sử dụng lời giải tối ưu của bài toán con.

Một vài trạng thái với `coins=[1,3,4]`:

| Số tiền a | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Số xu tối thiểu | 0 | 1 | 2 | 1 | 1 | 2 | 2 |

Ở a=6, nhánh chọn c=3 cho `1+dp[3]=2`, tốt hơn nhánh chọn c=4 cho `1+dp[2]=3`.

### 6.3. Cài đặt và truy vết phương án

~~~python
def min_coins(coins: list[int], amount: int):
    """Trả về (số xu tối thiểu, danh sách xu) hoặc None nếu bất khả thi."""
    if type(amount) is not int or amount < 0:
        raise ValueError("amount must be a non-negative integer")
    if any(type(c) is not int or c <= 0 for c in coins):
        raise ValueError("coin denominations must be positive integers")

    inf = amount + 1  # Lớn hơn mọi số xu hữu hạn có thể dùng.
    dp = [inf] * (amount + 1)
    chosen = [None] * (amount + 1)
    dp[0] = 0

    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and dp[a - c] != inf:
                candidate = dp[a - c] + 1
                if candidate < dp[a]:
                    dp[a] = candidate
                    chosen[a] = c

    if dp[amount] == inf:
        return None

    used = []
    left = amount
    while left > 0:
        c = chosen[left]
        used.append(c)
        left -= c
    return dp[amount], used


assert min_coins([1, 3, 4], 6) == (2, [3, 3])
assert min_coins([4, 6], 7) is None
assert min_coins([], 0) == (0, [])
~~~

**Vì sao `inf=amount+1` an toàn ở đây?** Mọi đồng xu đều có mệnh giá nguyên dương, nên một phương án hợp lệ tạo số tiền a>0 dùng không quá a đồng; một nghiệm hữu hạn không cần tới `amount+1` đồng. Đây là giá trị canh gác lớn hơn mọi số xu tối ưu hợp lệ, không phải vô cực toán học thật.

**Độ phức tạp:** nếu \(A=\text{amount}\), \(C=|\text{coins}|\), có **A+1** trạng thái và mỗi trạng thái xét tối đa C mệnh giá, nên thời gian \(O(AC)\), bộ nhớ \(O(A)\) cho bảng và truy vết. Chú ý đây là **độ phức tạp giả đa thức** (*pseudo-polynomial*) theo giá trị số A: độ dài đầu vào để ghi A bằng nhị phân chỉ là \(O(\log A)\) bit. Không nên kết luận thuật toán chạy đa thức theo độ dài bit của toàn bộ đầu vào.

### 6.4. Vì sao yêu cầu mệnh giá dương?

Nếu cho phép mệnh giá **0**, chuyển trạng thái `a -> a-0` có thể phụ thuộc vào chính trạng thái đang tính; mệnh giá **âm** còn tạo các phụ thuộc ngoài phạm vi bảng. Với đặc tả bài toán ở đây, ta **từ chối** những mệnh giá ấy. Điều kiện đầu vào không phải chi tiết phụ: nó bảo đảm quan hệ truy hồi tiến về trạng thái nhỏ hơn và có thứ tự tính hợp lệ.

## 7. Đổi tiền để đếm cách: phải xác định có phân biệt thứ tự hay không

Đổi tiền tối thiểu hỏi **giá trị nhỏ nhất**. Một biến thể khác hỏi **có bao nhiêu cách** tạo số tiền A. Câu hỏi này vẫn chưa đủ rõ vì:

- **Có thứ tự**: `[1,2]` và `[2,1]` là **hai cách**.
- **Không phân biệt thứ tự**: hai danh sách đó biểu diễn **một tổ hợp xu**.

Với mệnh giá `[1,2]` và số tiền 3:

| Quy ước | Các cách | Kết quả |
|---|---|---:|
| Có thứ tự | `[1,1,1]`, `[1,2]`, `[2,1]` | 3 |
| Không phân biệt thứ tự | 3 đồng 1; 1 đồng 1 và 1 đồng 2 | 2 |

### 7.1. Đếm dãy xu có thứ tự

~~~python
def count_ordered(coins: list[int], amount: int) -> int:
    dp = [0] * (amount + 1)
    dp[0] = 1
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a:
                dp[a] += dp[a - c]
    return dp[amount]


assert count_ordered([1, 2], 3) == 3
~~~

Ở mỗi a, ta xét **đồng xu cuối** là c, nên các dãy có thứ tự được đếm riêng. Hàm minh họa giả định `amount` là số nguyên không âm và `coins` là các mệnh giá **nguyên dương, phân biệt**; nếu dữ liệu không thỏa, cần xác thực trước khi sử dụng.

### 7.2. Đếm tổ hợp xu không phân biệt thứ tự

~~~python
def count_combinations(coins: list[int], amount: int) -> int:
    dp = [0] * (amount + 1)
    dp[0] = 1
    for c in coins:
        for a in range(c, amount + 1):
            dp[a] += dp[a - c]
    return dp[amount]


assert count_combinations([1, 2], 3) == 2
~~~

Ở đây, mỗi loại xu được xử lý **theo một thứ tự cố định** ở vòng ngoài. Khi cập nhật, `dp[a]` biểu diễn số tổ hợp dùng **những loại xu đã xét**. Đặt vòng ngoài theo loại xu tránh đếm lại cùng một tổ hợp dưới các thứ tự khác nhau.

Hai đoạn mã đều có vẻ chỉ thay vị trí vòng `for`, nhưng **ý nghĩa DP khác nhau**. Không được đổi thứ tự vòng lặp mà quên kiểm tra lại định nghĩa trạng thái và yêu cầu bài toán.

## 8. Bài toán ba lô 0/1: trạng thái cần thêm chiều lựa chọn

**Bài toán:** có N món đồ, món i có trọng lượng dương `weights[i]` và giá trị không âm `values[i]`. Ba lô chịu tối đa W đơn vị trọng lượng. Mỗi món được chọn **tối đa một lần**. Tìm tổng giá trị lớn nhất có thể đạt.

Ví dụ:

| Món | Trọng lượng | Giá trị |
|---|---:|---:|
| A | 2 | 4 |
| B | 3 | 5 |
| C | 4 | 7 |

Với W=5, chọn **A+B** có trọng lượng 5 và giá trị **9**. Chọn C có giá trị 7; không được lấy A hai lần.

### 8.1. Vì sao chỉ lưu `dp[w]` là chưa đủ để mô tả bài toán con?

Khi xét một món, cần biết **những món nào vẫn còn được phép dùng**. Nếu chỉ hỏi “giá trị tốt nhất với dung lượng w” mà không cố định tập món có sẵn, ta có thể vô tình dùng lại một món nhiều lần.

Trạng thái hai chiều làm rõ giới hạn:

\[
dp[i][w]=\text{giá trị lớn nhất khi chỉ dùng }i
\text{ món đầu tiên, với sức chứa tối đa }w.
\]

Các trường hợp:

- **Không chọn món thứ i:** giá trị `dp[i-1][w]`.
- **Chọn món thứ i**, nếu trọng lượng \(weight_i\le w\): giá trị \(dp[i-1][w-weight_i]+value_i\).

Suy ra:

\[
dp[i][w]=
\begin{cases}
dp[i-1][w],&weight_i>w,\\
\max\!\left(dp[i-1][w],\ dp[i-1][w-weight_i]+value_i\right),
&weight_i\le w.
\end{cases}
\]

Điều kiện cơ sở: **`dp[0][w]=0`** với mọi w từ 0 đến W; **`dp[i][0]=0`** nếu mọi món đều có trọng lượng dương. Đáp án là **`dp[N][W]`**.

Chỉ dùng hàng **i−1** trong cả hai phương án bảo đảm món i **không được lấy lại**.

### 8.2. Cài đặt bảng hai chiều

~~~python
def knapsack_01(weights: list[int], values: list[int], capacity: int) -> int:
    if len(weights) != len(values):
        raise ValueError("weights and values must have equal lengths")
    if type(capacity) is not int or capacity < 0:
        raise ValueError("capacity must be non-negative")
    if any(type(w) is not int or w <= 0 for w in weights):
        raise ValueError("weights must be positive integers")
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError("values must be non-negative integers")

    n = len(weights)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        w_i = weights[i - 1]
        v_i = values[i - 1]
        for w in range(capacity + 1):
            dp[i][w] = dp[i - 1][w]
            if w_i <= w:
                dp[i][w] = max(
                    dp[i][w],
                    dp[i - 1][w - w_i] + v_i,
                )
    return dp[n][capacity]


assert knapsack_01([2, 3, 4], [4, 5, 7], 5) == 9
assert knapsack_01([], [], 10) == 0
assert knapsack_01([2], [4], 1) == 0
~~~

Với \(N\) món và dung lượng nguyên W, có \((N+1)(W+1)\) trạng thái; mỗi trạng thái xử lý tối đa hai lựa chọn, nên thời gian **O(NW)** và bộ nhớ **O(NW)**. Đây cũng là thuật toán **giả đa thức theo W**.

### 8.3. Tối ưu còn một chiều và bẫy thứ tự duyệt

~~~python
def knapsack_01_compact(weights, values, capacity):
    dp = [0] * (capacity + 1)
    for item_weight, item_value in zip(weights, values):
        for w in range(capacity, item_weight - 1, -1):
            dp[w] = max(
                dp[w],
                dp[w - item_weight] + item_value,
            )
    return dp[capacity]


assert knapsack_01_compact([2, 3, 4], [4, 5, 7], 5) == 9
~~~

Hàm rút gọn minh họa giả định dữ liệu hợp lệ theo hợp đồng phần trước. **Duyệt w giảm dần** bảo đảm `dp[w-item_weight]` còn là giá trị từ trạng thái **trước khi xử lý món hiện tại**; vì vậy mỗi món chỉ được dùng tối đa một lần.

Nếu duyệt `w` **tăng dần** trong cùng một mảng, các ô vừa cập nhật từ món hiện tại có thể được dùng lại, biến bài toán thành biến thể **ba lô không giới hạn** (*unbounded knapsack*) đối với trọng lượng dương. Một thay đổi tưởng nhỏ trong vòng lặp có thể làm sai toàn bộ ý nghĩa trạng thái.

## 9. Dãy con chung dài nhất: DP trên hai tiền tố

**Bài toán:** cho hai chuỗi X và Y. Tìm độ dài của **dãy con chung dài nhất** (*longest common subsequence*, LCS). Một **dãy con** giữ nguyên thứ tự xuất hiện nhưng **không bắt buộc liền nhau**.

Ví dụ:

- X = `"ABCDEF"`.
- Y = `"ACE"`.
- LCS = `"ACE"`, có độ dài **3**.

Không được nhầm **subsequence** với **substring** (chuỗi con liên tiếp): trong X, các ký tự A, C, E không đứng sát nhau, nhưng vẫn tạo một subsequence.

### 9.1. Định nghĩa trạng thái

\[
dp[i][j]=\text{độ dài LCS của }X[:i]\text{ và }Y[:j].
\]

Nếu một tiền tố rỗng, không có dãy con chung khác rỗng:

\[
dp[0][j]=0,\qquad dp[i][0]=0.
\]

Nếu hai ký tự cuối của các tiền tố bằng nhau, một LCS có thể sử dụng ký tự chung ấy; quan hệ chuẩn là:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,&X[i-1]=Y[j-1],\\
\max(dp[i-1][j],dp[i][j-1]),&X[i-1]\ne Y[j-1].
\end{cases}
\]

Trường hợp hai ký tự cuối khác nhau, một dãy con chung không thể cùng chứa **cả hai ký tự ấy như hai ký tự cuối được ghép với nhau**. Do đó, ít nhất một trong hai ký tự cuối bị bỏ, và ta xét hai trạng thái tiền tố nhỏ hơn.

### 9.2. Mã Python và truy vết một LCS

~~~python
def lcs(x: str, y: str) -> str:
    m, n = len(x), len(y)
    dp = [[0] * (n + 1) for _ in range(m + 1)]

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if x[i - 1] == y[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    result = []
    i, j = m, n
    while i > 0 and j > 0:
        if x[i - 1] == y[j - 1]:
            result.append(x[i - 1])
            i -= 1
            j -= 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            i -= 1
        else:
            j -= 1

    return "".join(reversed(result))


assert lcs("ABCDEF", "ACE") == "ACE"
assert lcs("", "ABC") == ""
assert len(lcs("ABCD", "ACBD")) == 3
~~~

**Độ phức tạp:** bảng chứa \((m+1)(n+1)\) ô, điền mỗi ô bằng công việc hằng số trong mô hình so sánh ký tự nên thời gian **O(mn)** và bộ nhớ **O(mn)**. Nếu chỉ cần **độ dài** chứ không cần dựng dãy, có thể giữ hai hàng và giảm bộ nhớ xuống **O(min(m,n))** khi chọn chiều phù hợp.

**Truy vết không phải lúc nào cũng duy nhất.** Với X=`"ABCD"`, Y=`"ACBD"`, có thể có nhiều LCS độ dài 3; không được ép mọi cài đặt hợp lệ trả đúng cùng một chuỗi nếu đặc tả chỉ yêu cầu **một** LCS.

## 10. Đường đi trên lưới: DP như một phép đếm trên DAG

**Bài toán:** có một lưới gồm R hàng và C cột, ô có thể bị chặn. Từ ô góc trên trái, chỉ đi **sang phải** hoặc **xuống dưới**, hỏi có bao nhiêu đường đi đến góc dưới phải, không bước qua ô bị chặn.

Chọn trạng thái:

\[
dp[r][c]=\text{số đường đi hợp lệ từ điểm bắt đầu tới ô }(r,c).
\]

Một đường tới ô \((r,c)\) phải đến từ **ô trên** hoặc **ô trái**, và hai lựa chọn cuối cùng này không trùng nhau. Nếu ô bị chặn, `dp[r][c]=0`; nếu ô đầu không bị chặn, `dp[0][0]=1`. Với các ô còn lại:

\[
dp[r][c]=dp[r-1][c]+dp[r][c-1],
\]

trong đó xem đường đến từ ngoài lưới là 0.

~~~python
def count_grid_paths(blocked: list[list[bool]]) -> int:
    if not blocked or not blocked[0]:
        return 0
    rows, cols = len(blocked), len(blocked[0])
    if any(len(row) != cols for row in blocked):
        raise ValueError("grid must be rectangular")

    dp = [[0] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            if blocked[r][c]:
                continue
            if r == 0 and c == 0:
                dp[r][c] = 1
            else:
                above = dp[r - 1][c] if r > 0 else 0
                left = dp[r][c - 1] if c > 0 else 0
                dp[r][c] = above + left
    return dp[rows - 1][cols - 1]


grid = [
    [False, False, False],
    [False, True,  False],
    [False, False, False],
]
assert count_grid_paths(grid) == 2
assert count_grid_paths([[True]]) == 0
assert count_grid_paths([[False]]) == 1
~~~

Với lưới 3×3 và ô giữa bị chặn, chỉ còn hai đường đi quanh rìa: đi hết sang phải rồi xuống, hoặc đi hết xuống rồi sang phải. Các trạng thái chỉ phụ thuộc ô phía trên/trái, nên duyệt từ trên xuống, trái sang phải là thứ tự hợp lệ.

Nếu cho phép di chuyển **lên, xuống, trái, phải** và có thể quay lại ô, đồ thị trạng thái có thể xuất hiện chu trình. Công thức đếm đường đi lúc đó không thể áp dụng nguyên xi: số lộ trình có thể vô hạn nếu cho phép lặp vòng, hoặc cần bổ sung **tập ô đã đi qua** nếu cấm thăm lại. **Thay đổi quy tắc di chuyển là thay đổi bài toán và trạng thái cần có**.

## 11. Chứng minh DP đúng: quy nạp theo trạng thái phụ thuộc

Một thuật toán DP không đúng chỉ vì bảng đã được điền hết. Cần chứng minh **công thức truy hồi phản ánh chính xác lời giải** và **thứ tự tính không dùng trạng thái chưa xác định**.

Ví dụ chứng minh `dp[a]` cho bài toán **đổi tiền tối thiểu**:

**Bước cơ sở:** với a=0, dùng 0 đồng xu là hợp lệ và tối ưu, nên `dp[0]=0`. Không có phương án dùng số xu âm.

**Giả thiết quy nạp:** giả sử bảng đã tính đúng kết quả tối ưu hoặc biết trạng thái bất khả thi cho mọi số tiền **nhỏ hơn a**.

**Bước quy nạp:** mọi lời giải hợp lệ tạo a>0 có một đồng cuối cùng mệnh giá c>0. Bỏ đồng đó đi để lại một lời giải tạo a−c. Theo giả thiết, `dp[a-c]` là số xu ít nhất tạo a−c. Bất kỳ lời giải dùng đồng cuối c cũng cần ít nhất `dp[a-c]+1` xu; ngược lại, nếu a−c đạt được, ghép một đồng c vào lời giải tối ưu cho a−c tạo một lời giải đúng có `dp[a-c]+1` xu. Lấy min qua tất cả c hợp lệ thu được chính xác tối ưu cho a. Nếu không nhánh nào đạt được, a bất khả thi.

Vì `a-c<a` với c dương, mọi trạng thái phụ thuộc đã được tính khi duyệt a tăng dần. Do quy nạp, bảng đúng cho tất cả `0..A`, và `dp[A]` là kết quả cần trả.

### 11.1. Mẫu lập luận đúng đắn cho DP

1. **Cơ sở:** trạng thái nhỏ nhất có kết quả đúng theo định nghĩa.
2. **Bao phủ:** mọi phương án hợp lệ của trạng thái hiện tại thuộc ít nhất một trường hợp được xét.
3. **Không đếm trùng (khi cần):** các nhóm phương án dùng phép cộng phải **rời nhau** nếu đang đếm.
4. **Tối ưu cục bộ theo bài toán con:** phép min/max thật sự lấy các kết quả cần thiết từ bài toán con.
5. **Thứ tự phụ thuộc:** các trạng thái được dùng đã đúng trước khi cập nhật trạng thái hiện tại.
6. **Kết quả cuối:** ô được trả đúng với câu hỏi của đặc tả.

Trên đồ thị phụ thuộc không chu trình, có thể chứng minh theo **thứ tự tô pô** thay cho quy nạp theo một chỉ số đơn giản. Với bảng hai chiều, thường có thể quy nạp theo `i+j`, theo số phần tử đã xét hoặc theo thứ tự duyệt hàng/cột phù hợp.

## 12. Phân tích độ phức tạp bằng số trạng thái và số chuyển

Một nguyên tắc ước lượng hữu ích:

\[
\boxed{
\text{Thời gian DP}\ \approx\
\sum_{\text{trạng thái }s\text{ được tính}}
\text{chi phí xử lý các chuyển từ }s.
}
\]

Nếu có S trạng thái, mỗi trạng thái xét tối đa K chuyển với chi phí hằng số, thời gian có chặn **O(SK)**. Bộ nhớ thường dựa trên số kết quả hoặc thông tin truy vết cần giữ. Công thức này phải được điều chỉnh nếu một chuyển trạng thái thực hiện phép toán tốn kém, chẳng hạn sao chép chuỗi dài hoặc xử lý số nguyên rất lớn.

| Bài toán | Trạng thái | Số trạng thái | Chuyển/trạng thái | Thời gian | Bộ nhớ điển hình |
|---|---|---:|---:|---|---|
| Fibonacci | `dp[i]` | O(N) | Hằng số | O(N) | O(N), hoặc O(1) biến phụ |
| Leo cầu thang 1/2 | `dp[i]` | O(N) | 2 | O(N) | O(N), có thể O(1) |
| Đổi tiền tối thiểu | `dp[a]` | O(A) | C mệnh giá | O(AC) | O(A) |
| Ba lô 0/1 | `dp[i][w]` | O(NW) | 2 | O(NW) | O(NW), có thể O(W) |
| LCS | `dp[i][j]` | O(mn) | ≤2 | O(mn) | O(mn) để truy vết trực tiếp |
| Đường đi lưới | `dp[r][c]` | O(RC) | ≤2 | O(RC) | O(RC), có thể O(C) nếu chỉ đếm |

### 12.1. Số trạng thái khác với kích thước đầu vào đo bằng bit

Một bảng có A hàng theo số tiền **A** là lớn nếu A có hàng tỷ đơn vị, dù chỉ cần khoảng 30 bit để ghi A ở dạng nhị phân. Tương tự, ba lô O(NW) có thể không khả thi khi W cực lớn.

Đừng gọi mọi thuật toán \(O(NW)\) là “đa thức theo kích thước đầu vào” mà bỏ qua **cách mã hóa W**. Khi các giá trị số được viết nhị phân, các thuật toán này thường là **giả đa thức**.

### 12.2. Tối ưu bộ nhớ không phải lúc nào cũng miễn phí

Giữ một vài hàng của bảng có thể làm giảm bộ nhớ mà vẫn tính được **độ dài hoặc giá trị tối ưu**, nhưng nếu người dùng cần **truy vết phương án**, ta có thể phải:

- Lưu lại **quyết định** cho từng trạng thái.
- Chấp nhận **tính lại** một phần bảng.
- Dùng kỹ thuật chia để trị/truy vết ít bộ nhớ cho một số bài toán cụ thể.

Vì vậy, “O(1) hoặc O(W) bộ nhớ” chỉ đúng khi nêu rõ **đang lưu thông tin gì** và **đầu ra cần gì**.

## 13. Khi nào DP không phải công cụ thích hợp?

Trước khi viết bảng, hãy kiểm tra có phương án đơn giản hoặc hiệu quả hơn:

- **Công thức đóng:** Fibonacci có thể tính bằng phương pháp nhân ma trận/nhân đôi nhanh, đạt số phép toán số học theo \(O(\log N)\) với giả định tương ứng; DP O(N) không phải cách duy nhất.
- **Tham lam được chứng minh đúng:** với một số bộ mệnh giá hoặc cấu trúc bài toán, chọn lựa cục bộ có thể dẫn tới tối ưu; DP không cần thiết nếu đã có cách tốt hơn và được chứng minh.
- **Chia để trị không chồng lặp:** tránh cache những bài toán con chỉ xuất hiện một lần.
- **Dữ liệu quá lớn để cấp bảng:** cần thuật toán khác, tối ưu trạng thái, xấp xỉ hoặc giải pháp theo cấu trúc bài toán.
- **Trạng thái không đầy đủ:** lưu kết quả có thể làm sai; phải sửa định nghĩa trạng thái trước khi áp dụng memoization.
- **Phụ thuộc có chu trình:** cần phân tích lại thứ tự, định nghĩa trạng thái hoặc dùng thuật toán giải quan hệ có chu trình tương ứng, không điền bảng theo thứ tự tùy ý.

DP là **một họ phương pháp**, không phải một cấu trúc dữ liệu duy nhất hoặc giải pháp bắt buộc cho mọi bài toán tối ưu.

## 14. Lỗi thiết kế và lỗi cài đặt DP phổ biến

| Lỗi | Hậu quả | Cách tự kiểm tra |
|---|---|---|
| Trạng thái thiếu tham số | Tái sử dụng lời giải của bài toán khác | Viết một câu định nghĩa chính xác `dp[...]` |
| Bỏ qua tiền điều kiện | Phụ thuộc không giảm hoặc bảng không hợp lệ | Kiểm tra miền và đơn vị đầu vào |
| Sai `dp[0]` | Hỏng toàn bộ kết quả xuất phát từ cơ sở | Thử N=0, A=0, chuỗi rỗng |
| Dùng min thay vì cộng | Giải bài toán tối thiểu thay vì đếm cách | Xác định loại kết quả: min/max/count/existence |
| Đếm trùng | Hai nhánh đại diện cùng một phương án | Phân hoạch bằng lựa chọn cuối có rời nhau không? |
| Nhầm thứ tự với tổ hợp | Đếm `[1,2]` và `[2,1]` sai theo hợp đồng | Xác định có quan tâm thứ tự không |
| Dùng vòng trong sai chiều | Lấy lại món trong ba lô 0/1 | Với một mảng, duyệt dung lượng **giảm** |
| Dùng trạng thái chưa được tính | Kết quả phụ thuộc giá trị khởi tạo giả | Vẽ mũi tên phụ thuộc, chọn thứ tự topo |
| Không đánh dấu bất khả thi | Dùng 0 như một nghiệm tối ưu hợp lệ | Dùng sentinel rõ nghĩa, ví dụ `None` hoặc `inf` |
| Lấy kết quả từ sai ô | Tính đúng bảng nhưng trả nhầm trạng thái | Viết rõ ô đáp án ngay lúc thiết kế |
| Dùng memo cho dữ liệu thay đổi | Cache trả kết quả cũ | Đưa dữ liệu liên quan vào khóa hoặc vô hiệu hóa cache |
| Đánh giá sai độ phức tạp | Tưởng O(1) mỗi ô khi đang sao chép chuỗi dài | Phân tích chi phí **thực** của từng chuyển |

### 14.1. Phân biệt `0`, `None` và `inf`

Trong bài toán tối ưu/đếm, ba giá trị có ý nghĩa khác nhau:

- **0** có thể là đáp án hợp lệ: số xu ít nhất để tạo số tiền 0 là 0; số đường tới ô bị chặn là 0.
- **`None`** có thể biểu diễn “không có phương án” ở lớp giao diện hàm.
- **\(+\infty\)** hoặc sentinel lớn có thể được dùng ở bảng DP lấy min để chỉ trạng thái chưa đạt được.

Không được dùng `0` làm “chưa giải” khi **0 là kết quả hợp lệ** mà không kèm cờ phân biệt; đặc biệt trong memoization, điều đó dẫn đến tính lại không cần thiết hoặc suy luận sai.

### 14.2. Lưu câu hỏi, không chỉ lưu con số

Nhìn vào `dp[3][5]=9` mà không biết hai chỉ số nghĩa là gì sẽ không giúp kiểm tra đúng sai. Trong ví dụ ba lô, câu đầy đủ phải là:

> Dùng tối đa **3 món đầu tiên** và có sức chứa tối đa **5**, tổng giá trị lớn nhất là **9**.

Mỗi khi nghi ngờ công thức, hãy giải thích bằng tiếng Việt trạng thái ở **vế trái** và từng trạng thái ở **vế phải**. Nếu hai bên không còn cùng loại câu hỏi, công thức đang nhầm lẫn bài toán.

## 15. Kết nối DP với hệ điều hành, mạng và cơ sở dữ liệu

### 15.1. Cấu trúc dữ liệu và bộ nhớ đệm

Memoization lưu cặp **(khóa trạng thái, kết quả)** trong một bảng băm hoặc cấu trúc tương đương. Đây là một ứng dụng của **lưu kết quả để tránh tính lặp**, nhưng không phải mọi bộ đệm của ứng dụng đều là quy hoạch động. Cache HTTP hoặc cache truy vấn có thể lưu các lần thực hiện trước mà không có **quan hệ truy hồi của một bài toán tối ưu/đếm**.

Chọn cấu trúc dữ liệu để lưu cache ảnh hưởng chi phí tra cứu và bộ nhớ. Với trạng thái là số nguyên trong miền nhỏ, mảng thường đơn giản; với trạng thái là bộ nhiều tham số và tập trạng thái thưa, từ điển có thể phù hợp hơn.

### 15.2. Hệ điều hành và quản lý tài nguyên

Một hệ thống lập lịch có thể dùng DP cho **một biến thể cụ thể** như chọn tập công việc không chồng thời gian để tối đa hóa lợi ích (*weighted interval scheduling*). Trạng thái có thể là lợi ích tốt nhất khi xét những công việc đầu tiên được sắp theo thời điểm kết thúc; quan hệ chọn/bỏ dẫn tới DP.

Nhưng **không phải mọi bài toán lập lịch của hệ điều hành đều giải bằng DP**: lập lịch thời gian thực, đa lõi, ưu tiên và các ràng buộc vận hành có thể cần thuật toán và mô hình khác. Muốn áp dụng DP phải xác định trước bài toán và trạng thái chính xác.

### 15.3. Mạng máy tính và đường đi

Trên một **đồ thị có hướng không chu trình**, có thể tìm đường đi ngắn nhất bằng cách duyệt các đỉnh theo thứ tự tô pô, cập nhật khoảng cách từ những đỉnh trước. Mỗi đỉnh là một trạng thái; các cạnh tạo quan hệ phụ thuộc. Đây là một cách nhìn DP trên DAG.

Đối với đồ thị tổng quát có chu trình, không được giả định tồn tại một thứ tự tô pô. Những thuật toán đường đi như Dijkstra hoặc Bellman–Ford dựa trên các giả định và kỹ thuật riêng. Ví dụ, một cách diễn giải Bellman–Ford theo số cạnh cho trạng thái “đường đi tốt nhất dùng tối đa k cạnh” có tính chất DP, nhưng điều kiện về cạnh âm, chu trình âm và số lượt cập nhật vẫn phải được xét đúng.

### 15.4. Cơ sở dữ liệu và tối ưu truy vấn

Bộ tối ưu truy vấn có thể dùng DP để chọn **thứ tự kết nối bảng** (*join order*). Một trạng thái có thể đại diện cho một tập bảng đã được kết nối và chi phí ước lượng tốt nhất đối với tập đó; các lựa chọn tách tập tạo bài toán con.

Số tập con của N bảng có thể lên tới **\(2^N\)**, nên việc lưu lời giải giúp tránh tính lặp nhưng **không tự làm bài toán trở nên nhỏ**. Hệ quản trị thực tế dùng những giới hạn tìm kiếm, mô hình chi phí, thống kê và chiến lược tối ưu tùy sản phẩm. Đáp án của DP phụ thuộc vào **độ chính xác của mô hình chi phí**, không tự bảo đảm truy vấn chạy nhanh nhất trên mọi thiết bị.

## 16. Bài tập tự luyện

**Bài 1 — Nhận diện bài toán con chồng lặp.** Vẽ các lời gọi để tính `F(4)` bằng đệ quy trực tiếp. Trạng thái nào xuất hiện nhiều lần? Cần lưu bao nhiêu kết quả phân biệt nếu memoization lưu đủ các trạng thái từ 0 đến 4?

**Bài 2 — Hai hướng triển khai.** Viết công thức truy hồi và điều kiện cơ sở của Fibonacci, rồi giải thích vì sao bottom-up có thể dùng hai biến thay vì cả bảng.

**Bài 3 — Leo cầu thang.** Có bao nhiêu dãy bước để lên đúng 4 bậc bằng bước 1 hoặc 2? Liệt kê các dãy để xác nhận kết quả. Nếu N=0, vì sao bài quy ước một cách?

**Bài 4 — Đổi tiền tối thiểu.** Với mệnh giá `[1,3,4]` và số tiền 6, so sánh cách tham lam với DP. Trạng thái `dp[6]` là gì và chọn đồng cuối nào cho đáp án tốt nhất?

**Bài 5 — Trạng thái bất khả thi.** Với mệnh giá `[4,6]`, số tiền 7 có tạo được không? Vì sao `dp[7]` không nên được coi bằng 0?

**Bài 6 — Thứ tự và tổ hợp.** Với `coins=[1,2]`, `amount=4`, hãy tính số dãy xu **có thứ tự** và số **tổ hợp không phân biệt thứ tự**. Giải thích vì sao hai số khác nhau.

**Bài 7 — Ba lô 0/1.** Với các món `(weight,value)=(2,4),(3,5),(4,7)`, W=5, phương án tối ưu là gì? Vì sao không được chọn món trọng lượng 2 hai lần?

**Bài 8 — Lỗi duyệt mảng.** Trong tối ưu ba lô 0/1 còn một chiều, vì sao duyệt dung lượng **tăng dần** có thể dẫn đến tái sử dụng món vừa xét?

**Bài 9 — LCS.** Tìm độ dài LCS của `"ABCDEF"` và `"ACE"`; nêu một LCS. Vì sao đó không phải nhất thiết một substring của chuỗi thứ nhất?

**Bài 10 — Chứng minh đúng.** Nêu cơ sở, giả thiết quy nạp và bước quy nạp cho công thức `dp[a] = 1 + min(dp[a-c])` trong bài đổi tiền tối thiểu.

**Bài 11 — Độ phức tạp giả đa thức.** Bài toán ba lô 0/1 có N=30 và W=1.000.000. Số trạng thái O(NW) gợi ý điều gì về chi phí bộ nhớ, dù cách ghi W trong hệ nhị phân chỉ cần khoảng 20 bit?

**Bài 12 — Hệ thống thực tế.** Một bộ tối ưu SQL muốn chọn thứ tự kết nối nhiều bảng. Hãy đề xuất ý nghĩa của một trạng thái DP, phép chuyển khái quát và một giới hạn khiến bài toán khó trong thực tế.

**Bài 13 — Đi theo công thức, không đoán.** Trong bài đếm đường đi lưới, nếu ô xuất phát bị chặn thì số đường là bao nhiêu? Nếu cho phép quay lại ô đã qua vô hạn lần, tại sao công thức chỉ xét ô trên và ô trái không còn đúng?

**Bài 14 — Tìm lỗi trạng thái.** Một bạn dùng `dp[w]` trong ba lô 0/1, duyệt w tăng dần, rồi thấy giá trị lớn hơn lời giải tối ưu. Hãy giải thích sai ở ý nghĩa nào và đề xuất sửa.

### Đáp án và gợi ý đối chiếu

1. `F(4)` gọi `F(3)` và `F(2)`; `F(3)` lại gọi `F(2)`, nên `F(2)` xuất hiện ít nhất hai lần. Các trạng thái phân biệt từ `F(0)` đến `F(4)` là **5**.
2. \(F(0)=0,F(1)=1,F(n)=F(n-1)+F(n-2)\). Mỗi giá trị mới chỉ cần hai giá trị liền trước, nên có thể cập nhật cặp biến `(a,b)` mà không lưu toàn bộ lịch sử.
3. **5** dãy: `[1,1,1,1]`, `[1,1,2]`, `[1,2,1]`, `[2,1,1]`, `[2,2]`. Với N=0, **một dãy rỗng** đóng vai trò cơ sở của phép đếm.
4. Tham lam có thể chọn `4+1+1` (3 xu); DP chọn `3+3` (2 xu). Do đó `dp[6]=2`, có thể chọn đồng cuối là 3.
5. **Không tạo được 7** bằng các tổng của 4 và 6. Trạng thái phải đánh dấu **bất khả thi**, ví dụ `inf`, không phải 0 vì 0 xu là kết quả hợp lệ cho số tiền 0.
6. Có thứ tự: **5** dãy (`1111`, `112`, `121`, `211`, `22`). Không phân biệt thứ tự: **3** tổ hợp (bốn đồng 1; hai đồng 1 và một đồng 2; hai đồng 2).
7. Chọn hai món trọng lượng 2 và 3, giá trị **4+5=9**. Bài toán 0/1 quy định mỗi món tối đa một lần, nên chọn cùng món hai lần là vi phạm tiền điều kiện lựa chọn.
8. Khi duyệt tăng, `dp[w-weight]` có thể đã được cập nhật bằng chính món hiện tại, khiến món đó xuất hiện lần nữa. Duyệt **giảm** bảo toàn trạng thái từ hàng trước.
9. LCS là **`ACE`**, dài **3**. Nó là subsequence của `ABCDEF` vì A, C, E giữ thứ tự nhưng không nằm liền kề.
10. Cơ sở `dp[0]=0`; giả sử mọi số tiền nhỏ hơn a đã giải đúng hoặc được đánh dấu bất khả thi; với mọi lời giải tạo a, chọn đồng cuối c và dùng tối ưu cho a−c. Lấy min trên c hợp lệ cho kết quả tối ưu, không có nhánh nào thì bất khả thi.
11. Bảng hai chiều có thể chứa khoảng **31×1.000.001 ≈ 31 triệu ô**, gây chi phí bộ nhớ lớn. Đây là dấu hiệu giả đa thức: thời gian/bộ nhớ phụ thuộc trực tiếp vào **giá trị W**, không chỉ số bit để ghi W.
12. Có thể dùng trạng thái là **tập các bảng đã được kết nối**, lưu chi phí ước lượng nhỏ nhất và kế hoạch tương ứng; chuyển từ kế hoạch con khi thêm hoặc ghép một bảng/tập bảng. Có tới \(2^N\) tập con và nhiều cách kết nối, nên không gian tìm kiếm tăng rất nhanh; kết quả còn phụ thuộc thống kê và mô hình chi phí.
13. **0 đường** khi ô xuất phát bị chặn. Khi có thể quay lại, đường đi có thể tạo chu trình; một ô có thể phụ thuộc ngược vào chính nó hoặc số lộ trình có thể vô hạn, nên mô hình DP trên DAG không còn áp dụng trực tiếp.
14. Vòng tăng dần đã vô tình giải **ba lô dùng lặp vật** thay vì **ba lô 0/1**. Sửa bằng duyệt `w` **từ W xuống trọng lượng món** hoặc giữ bảng hai chiều `dp[i][w]`.

## 17. Checklist tự đánh giá

- [ ] Tôi nhận biết được khi **cùng một bài toán con** bị giải lặp lại.
- [ ] Tôi phân biệt được **chồng lặp**, **cấu trúc con tối ưu** và **đệ quy thông thường**.
- [ ] Tôi mô tả được ý nghĩa chính xác của mỗi trạng thái `dp[...]`.
- [ ] Tôi đã xác định các **lựa chọn** và lập quan hệ truy hồi không bỏ sót trường hợp.
- [ ] Tôi xác định rõ kết quả dùng **min**, **max**, **cộng**, hay kiểm tra **tồn tại**.
- [ ] Tôi biết cơ sở của trạng thái rỗng/0 và cách biểu diễn trạng thái bất khả thi.
- [ ] Tôi chọn được thứ tự giải phụ thuộc đúng, hoặc dùng memoization với khóa đầy đủ.
- [ ] Tôi hiểu sự khác biệt giữa **đếm dãy có thứ tự** và **đếm tổ hợp**.
- [ ] Tôi biết vì sao ba lô 0/1 tối ưu một chiều phải duyệt dung lượng giảm.
- [ ] Tôi có thể chứng minh công thức DP bằng quy nạp và giải thích đáp án nằm ở ô nào.
- [ ] Tôi ước lượng được số trạng thái, số chuyển, bộ nhớ và nhận biết trường hợp **giả đa thức**.
- [ ] Tôi biết khi nào nên tối ưu bộ nhớ, khi nào cần giữ bảng để truy vết.
- [ ] Tôi không đồng nhất DP với cache thông thường, tham lam hay chia để trị bất kỳ.

**Điểm cốt lõi:** Quy hoạch động biến việc giải lặp đi lặp lại các bài toán con thành quá trình **xác định trạng thái – viết chuyển trạng thái – tính mỗi trạng thái cần thiết – tái sử dụng kết quả**. Cách thiết kế này chỉ đúng khi **trạng thái đủ thông tin**, các chuyển **phản ánh đúng phương án hợp lệ**, cơ sở và thứ tự tính **nhất quán**. Khi nắm được những yếu tố ấy, ta có thể giải và phân tích nhiều bài toán đếm, tối ưu và xử lý dữ liệu, từ thuật toán cơ bản đến các mô hình lập lịch, đường đi và tối ưu truy vấn trong hệ thống thực tế.
