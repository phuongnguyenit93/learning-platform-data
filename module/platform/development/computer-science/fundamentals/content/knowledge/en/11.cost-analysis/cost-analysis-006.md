# Phân tích chuỗi lệnh, nhánh điều kiện và vòng lặp lồng nhau

> **Chương:** Phân tích chi phí  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; liên hệ chương trình chạy trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một chương trình duyệt 10.000 phần tử hai lần liên tiếp không nhất thiết có chi phí giống chương trình duyệt 10.000 phần tử **bên trong mỗi lượt** của một vòng duyệt 10.000 phần tử khác. Chỉ cần thay cách tổ chức lệnh, số lần thực hiện có thể tăng từ khoảng **20.000** lên **100.000.000**. Tương tự, một vòng lặp nằm trong vòng khác không phải lúc nào cũng có chi phí bậc hai: nếu giới hạn vòng trong thay đổi theo một cấp số nhân, tổng chi phí có thể vẫn chỉ tuyến tính.

Muốn phân tích chính xác, ta phải biết **đầu vào có kích thước bao nhiêu**, **mỗi lệnh hay phép toán tốn gì**, **nhánh nào được thực hiện**, và **mỗi thân vòng chạy bao nhiêu lần**. Công cụ chủ yếu là các quy tắc **cộng chi phí chuỗi lệnh**, **phân tích nhánh theo trường hợp** và **viết tổng cho vòng lặp lồng nhau**.

Sau bài này, bạn sẽ:

1. Xây dựng mô hình chi phí và phân biệt số thao tác với thời gian đo trên thiết bị thật.
2. Cộng chi phí của các khối lệnh thực hiện lần lượt và rút ra bậc tăng trưởng.
3. Phân tích `if/elif/else`, biểu thức điều kiện và các trường hợp tốt nhất, xấu nhất, trung bình khi có giả định.
4. Tính số lần thực hiện các vòng `for`/`while` đơn, lồng nhau độc lập và lồng nhau phụ thuộc.
5. Xử lý các tổng hình chữ nhật, hình tam giác, tổng bình phương, tổng điều hòa và cấp số nhân.
6. Phân tích `break`, `continue`, `return`, vòng lặp nhân đôi/chia đôi và vòng lặp có nhiều tham số.
7. Diễn giải được ký hiệu \(O\), \(\Omega\), \(\Theta\) đúng phạm vi, phát hiện các suy luận độ phức tạp sai thường gặp.
8. Vận dụng vào tìm kiếm dữ liệu, xử lý cơ sở dữ liệu, mạng và các đoạn mã có I/O.

## 1. Bước đầu tiên: chọn đại lượng cần đo

**Chi phí thuật toán** có thể là số phép so sánh, phép cộng, lần truy cập phần tử, số byte được truyền, lượng bộ nhớ phụ hoặc một đại lượng tài nguyên khác. Không có một con số “độ phức tạp” duy nhất nếu chưa nêu **đang đếm gì**.

Trong bài này, ta chủ yếu phân tích **thời gian theo số phép toán cơ bản**, với những giả định:

- Đầu vào có kích thước \(n\), thường là số phần tử của một dãy, và \(n\ge0\).
- So sánh, phép toán số học trên các số có độ rộng cố định, gán biến và truy cập một phần tử mảng bằng chỉ số hợp lệ được coi là **\(O(1)\)**.
- Không tính thời gian đợi mạng, đĩa hoặc tranh chấp tài nguyên nếu đoạn mã chỉ chứa tính toán trong bộ nhớ.
- Khi một hàm được gọi có chi phí không hằng số, phải **đưa chi phí ấy vào tổng**, không xem việc gọi hàm mặc nhiên là \(O(1)\).

Các giả định là một **mô hình để suy luận**. Trong Python, số nguyên có độ chính xác tùy ý, thao tác với chuỗi dài, sao chép danh sách và truy cập dữ liệu qua mạng có thể không có chi phí hằng số. Khi áp dụng kết quả vào hệ thống thật, phải điều chỉnh mô hình.

### 1.1. Cách phân tích một đoạn mã

| Bước | Câu hỏi | Ví dụ |
|---|---|---|
| 1. Kích thước | \(n\) là gì, còn tham số nào khác? | \(n=\mathrm{len}(items)\) |
| 2. Thước đo | Đếm phép nào? | Số lần thực hiện `count += 1` |
| 3. Phạm vi | Đầu vào hợp lệ cần thỏa điều kiện nào? | \(n\ge0\), danh sách ổn định |
| 4. Luồng điều khiển | Các khối chạy tuần tự, rẽ nhánh hay lồng nhau? | Hai vòng nối tiếp, hay `for` trong `for` |
| 5. Số lần | Mỗi lệnh hoặc khối được thực hiện bao nhiêu lần? | \(\sum_{i=0}^{n-1}i\) |
| 6. Chi phí | Nhân số lần với chi phí mỗi lần và cộng lại | \(T(n)=c_0+c_1n+c_2n(n-1)/2\) |
| 7. Bậc | Khi \(n\) lớn, thành phần nào chi phối? | \(\Theta(n^2)\) |
| 8. Phạm vi kết luận | Trường hợp nào và theo mô hình gì? | Worst-case, tính theo phép so sánh |

**Nguyên tắc:** trước hết tìm **số lần thực hiện chính xác hoặc một cận có chứng minh**, sau đó mới bỏ hằng số và các hạng bậc thấp nếu mục đích là phân tích tiệm cận.

## 2. Ôn ký hiệu O, Ω và Θ

Với các hàm chi phí không âm \(T(n)\), \(g(n)\) khi \(n\) đủ lớn:

- \(T(n)=O(g(n))\) nghĩa là có \(c>0,n_0\) để \(T(n)\le c\,g(n)\) với mọi \(n\ge n_0\): **chặn trên tiệm cận**.
- \(T(n)=\Omega(g(n))\) nghĩa là có \(c>0,n_0\) để \(T(n)\ge c\,g(n)\) với mọi \(n\ge n_0\): **chặn dưới tiệm cận**.
- \(T(n)=\Theta(g(n))\) nghĩa là có cả chặn trên và dưới theo cùng hàm \(g\): **bậc tăng trưởng chặt**.

Ví dụ:

\[
T(n)=5n^2+7n+12=\Theta(n^2).
\]

Với \(n\ge1\), \(5n^2\le T(n)\le24n^2\), nên hai chặn đúng với các hằng số dương. Còn phát biểu \(T(n)=O(n^3)\) tuy đúng nhưng **yếu hơn**: O không nhất thiết là cận chặt nhất.

### 2.1. Không tự đồng nhất O với “trường hợp xấu nhất”

**Trường hợp xấu nhất** là một cách chọn hàm chi phí: lấy chi phí lớn nhất trên các đầu vào cùng kích thước. **O** là ký hiệu chặn trên của **hàm được chọn**. Ta có thể nghiên cứu:

- \(T_{\text{best}}(n)\): trường hợp tốt nhất.
- \(T_{\text{worst}}(n)\): trường hợp xấu nhất.
- \(E[T(n)]\): chi phí kỳ vọng theo một phân phối đầu vào hoặc nguồn ngẫu nhiên đã mô tả.

Cả ba đều có thể được chặn bằng \(O\) hoặc diễn đạt bậc \(\Theta\). Chẳng hạn tìm tuyến tính có thể có **best-case \(\Theta(1)\)** và **worst-case \(\Theta(n)\)**.

### 2.2. Những bậc tăng trưởng hay gặp

| Dạng | Ký hiệu | Trực giác khi nhân đôi n |
|---|---|---|
| Hằng số | \(\Theta(1)\) | Gần như không đổi theo n |
| Logarit | \(\Theta(\log n)\) | Thêm khoảng một mức chia đôi |
| Tuyến tính | \(\Theta(n)\) | Khoảng gấp 2 |
| Tuyến tính nhân logarit | \(\Theta(n\log n)\) | Hơn gấp 2 một chút khi n lớn |
| Bậc hai | \(\Theta(n^2)\) | Khoảng gấp 4 |
| Bậc ba | \(\Theta(n^3)\) | Khoảng gấp 8 |
| Hàm mũ | \(\Theta(2^n)\) | Tăng n thêm 1 thì chi phí gấp 2 |

Thứ tự này mô tả **xu hướng tiệm cận**. Hai chương trình cùng \(\Theta(n)\) vẫn có thể khác lớn về thời gian thật; một chương trình bậc cao hơn vẫn có thể nhanh hơn ở đầu vào nhỏ vì hằng số khác nhau.

## 3. Chuỗi lệnh: chi phí được cộng, không nhân

Nếu hai khối lệnh \(A\), \(B\) chạy **lần lượt**, và không có nhánh nào bỏ qua một trong hai, chi phí tổng là:

\[
\boxed{T_{A;B}(n)=T_A(n)+T_B(n).}
\]

Ví dụ:

~~~python
def two_passes(items: list[int]) -> tuple[int, int]:
    total = 0
    for x in items:             # Lượt duyệt 1
        total += x

    positive = 0
    for x in items:             # Lượt duyệt 2
        if x > 0:
            positive += 1

    return total, positive
~~~

Giả sử phép cộng, so sánh, tăng biến đếm là hằng số. Vòng đầu duyệt \(n\) phần tử, vòng sau cũng duyệt \(n\) phần tử; điều kiện `x > 0` được xét \(n\) lần, còn thân `positive += 1` có thể chạy từ 0 đến n lần.

Ta có:

\[
T(n)=c_0+c_1n+c_2n+c_3k,\qquad 0\le k\le n,
\]

trong đó \(k\) là số phần tử dương. Theo worst-case, \(T(n)=O(n)\); hơn nữa, do cả hai lượt đều duyệt n phần tử, thời gian là **\(\Theta(n)\)** theo mô hình đã nêu.

**Không nhân \(n\times n\)** chỉ vì trong hàm xuất hiện hai vòng `for`: chúng chạy **nối tiếp**, không lồng nhau.

### 3.1. Quy tắc cộng các bậc tiệm cận

Nếu \(T_1(n)=\Theta(f(n))\) và \(T_2(n)=\Theta(g(n))\), với chi phí không âm, thì:

\[
T_1(n)+T_2(n)=\Theta\bigl(\max(f(n),g(n))\bigr)
\]

cho những hàm tăng trưởng đang xét với giới hạn thích hợp.

Ví dụ:

| Khối A | Khối B | Chạy nối tiếp | Bậc tổng |
|---|---|---|---|
| \(\Theta(1)\) | \(\Theta(n)\) | \(1+n\) | \(\Theta(n)\) |
| \(\Theta(n)\) | \(\Theta(n)\) | \(n+n\) | \(\Theta(n)\) |
| \(\Theta(n)\) | \(\Theta(n^2)\) | \(n+n^2\) | \(\Theta(n^2)\) |
| \(\Theta(n\log n)\) | \(\Theta(n^2)\) | \(n\log n+n^2\) | \(\Theta(n^2)\) |

Vì những chi phí này không âm, không có chuyện hạng lớn bị **triệt tiêu số học** bởi một hạng âm. Với công thức tổng quát chứa phép trừ, phải chứng minh chặn thực sự thay vì tự động dùng quy tắc “lấy hạng bậc cao nhất”.

### 3.2. Một lệnh gọi hàm có thể tốn nhiều hơn O(1)

~~~python
def process(items: list[int]) -> int:
    copied = items.copy()       # Sao chép n tham chiếu
    return sum(copied)          # Duyệt n phần tử
~~~

Trong mô hình danh sách Python, sao chép `items` tốn công việc tỷ lệ với n và `sum` cũng duyệt n phần tử. Tổng là \(\Theta(n)+\Theta(n)=\Theta(n)\) nếu phép cộng số được coi là hằng số.

Việc hai dòng mã ngắn không biến chi phí thành O(1). **Đếm lệnh ở cấp mã nguồn** và **đếm công việc thực tế của những lệnh ấy** là hai chuyện khác nhau.

## 4. Nhánh điều kiện: không cộng toàn bộ các nhánh thay thế

Với:

~~~python
if condition:
    block_a()
else:
    block_b()
~~~

mỗi lần thực thi chỉ **một trong hai** khối A và B chạy. Chi phí cho một đầu vào cụ thể:

\[
T(n,x)=T_{\text{condition}}(n,x)+
\begin{cases}
T_A(n,x),&\text{nếu điều kiện đúng},\\
T_B(n,x),&\text{nếu điều kiện sai}.
\end{cases}
\]

Đây là công thức **theo đường thực thi**, không được thay thành tổng \(T_A+T_B\) cho một lần gọi thông thường.

Nếu cả hai nhánh đều **có thể xảy ra** trên đầu vào cùng cỡ n và chi phí kiểm tra điều kiện đã biết, một cách chặn trên là:

\[
T_{\text{worst}}(n)
\le T_{\text{test,worst}}(n)+
\max\{T_{A,\text{worst}}(n),T_{B,\text{worst}}(n)\}.
\]

Dấu bằng với giá trị lớn nhất **không phải luôn đúng** nếu hai chi phí cực đại đòi hỏi các điều kiện đầu vào **không thể đồng thời xảy ra**; khi đó cần xét sự ràng buộc của dữ liệu. Tuy nhiên, biểu thức ở trên vẫn là cận trên hữu ích.

### 4.1. Ví dụ rẽ nhánh giữa hai cách xử lý

~~~python
def analyze(items: list[int], use_pairs: bool) -> int:
    count = 0
    n = len(items)
    if use_pairs:
        for i in range(n):
            for j in range(n):
                count += 1
    else:
        for i in range(n):
            count += 1
    return count
~~~

Nếu `use_pairs=False`, có **n** lần tăng. Nếu `use_pairs=True`, có **\(n^2\)** lần tăng. Vì vậy:

- Nhánh `False`: \(\Theta(n)\) khi \(n\) lớn.
- Nhánh `True`: \(\Theta(n^2)\).
- **Worst-case trên cả hai loại đầu vào:** \(\Theta(n^2)\).
- **Best-case trên cả hai loại đầu vào**, trong phạm vi n đủ lớn và tính cả vòng duyệt: \(\Theta(n)\).

Không thể lấy **\(\Theta(n+n^2)\)** rồi giải thích rằng cả hai nhánh đều chạy. Trong trường hợp này \(\Theta(n+n^2)\) vẫn ra bậc worst-case đúng, nhưng **lý do đếm đường thực thi là sai** và sẽ gây nhầm khi cần chi phí chính xác hoặc kỳ vọng.

### 4.2. Chuỗi `if/elif/else`

~~~python
if mode == "fast":
    fast_path()
elif mode == "safe":
    safe_path()
else:
    fallback()
~~~

Mỗi lần gọi thông thường chạy **một** nhánh được chọn, nhưng có thể đánh giá **một hoặc nhiều điều kiện** trước khi tìm ra nhánh. Nếu các phép so sánh `mode` có chi phí hằng số và số nhánh cố định, phần chọn nhánh là \(O(1)\). Nếu có \(m\) nhánh tuần tự hoặc điều kiện cần duyệt dữ liệu lớn, không được coi việc chọn nhánh luôn là hằng số.

## 5. Chi phí biểu thức điều kiện và short-circuit

Trong Python, `and` và `or` dùng **đánh giá ngắn mạch** (*short-circuit*):

- `A and B`: nếu A sai theo ngữ nghĩa truthiness thì B **không được đánh giá**.
- `A or B`: nếu A đúng theo truthiness thì B **không được đánh giá**.

Do đó chi phí điều kiện phụ thuộc cả **chi phí đánh giá từng vế** lẫn **thứ tự/giá trị đầu vào**.

~~~python
def all_positive(items: list[int]) -> bool:
    for x in items:
        if x <= 0:
            return False
    return True


def should_process(items: list[int], enabled: bool) -> bool:
    return enabled and all_positive(items)
~~~

Giả sử `enabled` là Boolean:

| Trường hợp | Chi phí đánh giá `should_process` |
|---|---|
| `enabled=False` | \(\Theta(1)\): không gọi `all_positive` |
| `enabled=True`, phần tử đầu \(\le0\) | \(\Theta(1)\) với n không rỗng |
| `enabled=True`, mọi phần tử dương | \(\Theta(n)\): duyệt hết |

Với mọi đầu vào n phần tử, chặn trên là \(O(n)\). Với n lớn và nhánh `enabled=True`, mọi phần tử dương, worst-case là \(\Theta(n)\).

**Không chỉ nhìn thân `if`.** Nếu điều kiện là `expensive_check(items)` với chi phí \(\Theta(n)\), thì kể cả thân `if` chỉ có một lệnh, chi phí lần thực thi vẫn có thể là \(\Theta(n)\).

### 5.1. Trường hợp trung bình cần phân phối đầu vào

Ví dụ một nhánh có chi phí \(\Theta(n)\) khi một cờ đúng và \(\Theta(1)\) khi cờ sai. Nếu xác suất cờ đúng là \(p\), độc lập với cách đo chi phí đã quy định, kỳ vọng có dạng:

\[
E[T(n)]=p\,T_{\text{true}}(n)+(1-p)\,T_{\text{false}}(n).
\]

Khi \(p\) là hằng số dương không đổi theo n, chi phí kỳ vọng có thể là \(\Theta(n)\). Nếu \(p\) giảm theo n, kết quả có thể khác. **Không có phân phối đầu vào thì không thể tự tuyên bố “trung bình là O(1)”** chỉ dựa vào trực giác “thường nhánh ngắn chạy”.

Tương tự, nếu mỗi phần tử có xác suất thỏa điều kiện là p thì số lần thân nhánh chạy có kỳ vọng np theo tính tuyến tính của kỳ vọng, miễn là các xác suất của từng phần tử được quy định phù hợp. Không nhất thiết phải giả định độc lập để cộng kỳ vọng của từng biến chỉ báo, nhưng việc tính thời điểm dừng sớm có thể cần giả định mạnh hơn.

## 6. Vòng lặp đơn: đếm số lượt trước khi kết luận

Ví dụ:

~~~python
def count_items(n: int) -> int:
    count = 0
    for i in range(n):
        count += 1
    return count
~~~

Với số nguyên \(n\ge0\), `range(n)` gồm \(0,1,\dots,n-1\), có n giá trị. Số lần tăng `count` đúng bằng n.

\[
T_{\text{body}}(n)=\sum_{i=0}^{n-1}1=n.
\]

Thời gian toàn đoạn trong mô hình đã chọn là \(\Theta(n)\) khi n lớn. Với n=0, thân vòng không chạy. Nếu phân tích chính xác cả chi phí khởi tạo và kiểm tra vòng, công thức có thể là \(an+b\) với các hệ số phụ thuộc mô hình.

### 6.1. Bước nhảy cố định

~~~python
for i in range(0, n, 3):
    do_constant_work()
~~~

Với \(n>0\), số lượt là \(\lceil n/3\rceil\); với n=0 là 0. Vì bước nhảy **3 cố định**, số lượt vẫn tăng tuyến tính:

\[
T(n)=\Theta(n).
\]

Không được kết luận \(\Theta(n/3)\) là một **lớp độ phức tạp khác** \(\Theta(n)\): nhân hoặc chia bởi hằng số dương không đổi bậc tăng trưởng.

### 6.2. Vòng `while` có điều kiện phụ thuộc trạng thái

~~~python
i = 1
while i < n:
    do_constant_work()
    i *= 2
~~~

Sau k vòng, \(i=2^k\). Với \(n\ge2\), số vòng bằng \(\lceil\log_2 n\rceil\), nên \(\Theta(\log n)\). Với n=0 hoặc n=1, số vòng là 0; phải tách trường hợp này vì \(\log 0\) không xác định.

**Câu hỏi trọng tâm:** chỉ số tăng **cộng một lượng cố định** hay **nhân một tỷ lệ**? Từ đó suy ra tuyến tính hay logarit trong các trường hợp cơ bản.

## 7. Vòng lặp lồng nhau độc lập: quy tắc nhân

Xét hai vòng:

~~~python
def rectangular_count(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(n):
            count += 1
    return count
~~~

Với mỗi một trong n lượt của vòng ngoài, vòng trong thực hiện đúng n lượt. Do đó:

\[
T(n)=\sum_{i=0}^{n-1}\sum_{j=0}^{n-1}1
=\sum_{i=0}^{n-1}n=n^2.
\]

Nếu mỗi thân vòng chỉ làm một công việc hằng số, độ phức tạp là \(\Theta(n^2)\).

### 7.1. Hai kích thước khác nhau

~~~python
def all_pairs(a, b):
    result = 0
    for x in a:
        for y in b:
            result += 1
    return result
~~~

Nếu \(|a|=n\), \(|b|=m\), số lần tăng là:

\[
T(n,m)=nm.
\]

Không được thay bằng \(n^2\) nếu **không có điều kiện \(m=n\)**. Nếu cả hai kích thước độc lập, mô tả đúng là \(\Theta(nm)\) trong mô hình mỗi lượt hằng số; phần khởi tạo và điều khiển vòng có thể thêm \(O(n+1)\) lượt kiểm tra, điều này sẽ cần xét ở các trường hợp m=0 khi muốn diễn đạt **thời gian toàn chương trình** thật chính xác.

### 7.2. Ba vòng độc lập

~~~python
for i in range(n):
    for j in range(n):
        for k in range(n):
            do_constant_work()
~~~

Số lượt thân trong cùng là \(n\times n\times n=n^3\). Nhưng đây là vì **các miền lặp độc lập và đều có n giá trị**. Không được suy ra mọi bộ ba vòng lặp lồng nhau đều có \(\Theta(n^3)\).

## 8. Vòng lặp phụ thuộc: tổng hình tam giác

Xét:

~~~python
def triangular_count(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i):
            count += 1
    return count
~~~

Ở mỗi chỉ số ngoài i, vòng trong chạy i lượt:

| i | 0 | 1 | 2 | 3 | 4 | Tổng khi n=5 |
|---:|---:|---:|---:|---:|---:|---:|
| Số lượt j | 0 | 1 | 2 | 3 | 4 | **10** |

Số lượt thân trong:

\[
\begin{aligned}
T(n)&=\sum_{i=0}^{n-1}i\\
&=0+1+\cdots+(n-1)\\
&=\frac{n(n-1)}2
=\Theta(n^2)\quad(n\to\infty).
\end{aligned}
\]

Vì giới hạn `range(i)` thay đổi theo i, ta **không được nhân “n nhân n”** để tìm đúng số lượt. Nhưng sau khi lấy tổng, bậc vẫn là \(\Theta(n^2)\).

### 8.1. Nếu vòng trong chạy từ i đến n−1

~~~python
for i in range(n):
    for j in range(i, n):
        do_constant_work()
~~~

Ở i=0 có n lượt; i=1 có n−1 lượt; cuối cùng i=n−1 có 1 lượt:

\[
T(n)=n+(n-1)+\cdots+1
=\frac{n(n+1)}2=\Theta(n^2).
\]

Hai chương trình đều là bậc hai, nhưng **đếm chính xác khác nhau**:

| Cách viết vòng trong | Số lượt khi n=5 |
|---|---:|
| `range(i)` | \(0+1+2+3+4=10\) |
| `range(i, n)` | \(5+4+3+2+1=15\) |
| `range(n)` | \(5+5+5+5+5=25\) |

Phân tích số lượt cụ thể giúp tránh lỗi *off-by-one* và giải thích chênh lệch thực tế giữa các cách duyệt cặp.

### 8.2. Đếm cặp phần tử không thứ tự

~~~python
def count_unordered_pairs(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            count += 1
    return count


assert count_unordered_pairs(5) == 10
~~~

Ở chỉ số i, còn \(n-i-1\) chỉ số j lớn hơn i. Vì thế:

\[
T(n)=\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}2.
\]

Đây chính là số cặp \(i<j\) phân biệt trong n phần tử. Công thức liên hệ trực tiếp với việc so sánh mọi cặp phần tử, tính số cạnh của đồ thị vô hướng đầy đủ hoặc xét mọi cặp bản ghi không lặp ngược.

## 9. Vòng trong tăng theo bình phương hoặc có nhiều tầng phụ thuộc

Một vòng trong có giới hạn **i²** làm thay đổi số lượt:

~~~python
def sum_of_squares_count(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i * i):
            count += 1
    return count
~~~

Số lượt:

\[
\begin{aligned}
T(n)&=\sum_{i=0}^{n-1}i^2\\
&=\frac{(n-1)n(2n-1)}6
=\Theta(n^3).
\end{aligned}
\]

Mặc dù chỉ có **hai vòng lặp**, chi phí đạt **bậc ba**. Độ sâu lồng nhau không quyết định bậc tăng trưởng; **phạm vi của vòng trong** mới quyết định.

### 9.1. Ba vòng phụ thuộc kiểu tam giác ba chiều

~~~python
def count_triples(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i):
            for k in range(j):
                count += 1
    return count
~~~

Ở mỗi i, tổng lượt k là \(\sum_{j=0}^{i-1}j=i(i-1)/2\). Tổng trên i:

\[
\begin{aligned}
T(n)
&=\sum_{i=0}^{n-1}\sum_{j=0}^{i-1}j\\
&=\binom{n}{3}
=\frac{n(n-1)(n-2)}6
=\Theta(n^3).
\end{aligned}
\]

Giải thích tổ hợp: mỗi lượt thân trong cùng tương ứng bộ **ba chỉ số phân biệt** \(0\le k<j<i<n\). Có \(\binom n3\) bộ như vậy. Với n=3, chỉ có bộ \((k,j,i)=(0,1,2)\), nên thân chạy đúng 1 lần.

**Chú ý trường hợp n nhỏ:** công thức tổ hợp \(\binom n3=0\) khi \(n<3\); các chặn \(\Theta(n^3)\) là nhận định khi n lớn, không khẳng định mọi n đều có chi phí dương.

## 10. Vòng trong logarit: tổng \(\sum\log i\)

Xét đoạn mã:

~~~python
def logarithmic_inner(n: int) -> int:
    count = 0
    for i in range(1, n + 1):
        j = 1
        while j <= i:
            count += 1
            j *= 2
    return count
~~~

Với i cố định, j nhận các giá trị \(1,2,4,\dots,2^{\lfloor\log_2 i\rfloor}\). Do đó có:

\[
\lfloor\log_2 i\rfloor+1
\]

lượt thân trong. Tổng là:

\[
T(n)=\sum_{i=1}^{n}\bigl(\lfloor\log_2 i\rfloor+1\bigr).
\]

**Chặn trên:** mỗi số hạng không quá \(\lfloor\log_2 n\rfloor+1\), nên:

\[
T(n)\le n(\lfloor\log_2 n\rfloor+1)=O(n\log n)
\]

khi \(n\ge2\).

**Chặn dưới:** xét khoảng từ \(\lceil n/2\rceil\) đến n. Có ít nhất một phần tỷ lệ hằng số của n chỉ số i, và mỗi số hạng trong khoảng ấy lớn cỡ \(\log n\). Vì vậy \(T(n)=\Omega(n\log n)\).

Kết luận:

\[
\boxed{T(n)=\Theta(n\log n)\quad(n\to\infty).}
\]

Ở đây chi phí không phải \(n^2\), dù có hai vòng. Vòng trong nhân đôi j và chỉ thực hiện **logarit theo i** lượt.

### 10.1. Cẩn thận với n=0 và n=1

Khi n=0, vòng ngoài không chạy; khi n=1, vòng trong chạy 1 lần. Ta dùng ký hiệu \(\Theta(n\log n)\) cho hành vi **tiệm cận khi n lớn**, không thế \(\log0\) vào công thức.

## 11. Hai vòng lồng nhau nhưng tổng chỉ tuyến tính

Một ví dụ quan trọng:

~~~python
def geometric_blocks(n: int) -> int:
    count = 0
    size = 1
    while size < n:
        for j in range(size):
            count += 1
        size *= 2
    return count
~~~

Các giá trị `size` lần lượt là \(1,2,4,8,\dots\) **nhỏ hơn n**. Vòng trong vì thế có 1, 2, 4, 8, ... lượt. Nếu kích thước cuối được dùng là \(2^{k-1}\), số lượt tăng biến là:

\[
T(n)=1+2+\cdots+2^{k-1}=2^k-1<2n.
\]

Với \(n\ge2\), khối cuối được duyệt có kích thước ít nhất \(n/2\) trong mô hình làm tròn theo lũy thừa của 2, nên có \(T(n)=\Omega(n)\). Kết hợp:

\[
\boxed{T(n)=\Theta(n)\quad(n\to\infty).}
\]

Ví dụ cụ thể:

| n | Các kích thước `size` được duyệt | Tổng lượt |
|---:|---|---:|
| 1 | Không có | 0 |
| 8 | 1, 2, 4 | 7 |
| 9 | 1, 2, 4, 8 | 15 |
| 16 | 1, 2, 4, 8 | 15 |
| 17 | 1, 2, 4, 8, 16 | 31 |

Nhìn riêng vòng ngoài thấy \(\Theta(\log n)\) lượt, nhìn riêng lượt lớn nhất của vòng trong thấy \(O(n)\), rồi nhân máy móc thành \(O(n\log n)\) sẽ cho **cận trên đúng nhưng không chặt**. Tổng cấp số nhân cho kết quả chính xác hơn: \(\Theta(n)\).

### 11.1. Khi vòng trong luôn chạy n lần

Đổi đoạn trên thành:

~~~python
size = 1
while size < n:
    for j in range(n):
        do_constant_work()
    size *= 2
~~~

Lúc này vòng trong **luôn** chạy n lượt cho mỗi lần nhân đôi. Tổng là:

\[
T(n)=n\lceil\log_2 n\rceil=\Theta(n\log n)
\quad(n\ge2).
\]

Hai đoạn mã đều có cấu trúc “`while` chứa `for`”, nhưng phụ thuộc khác nhau:

- `range(size)`: \(\sum 2^k\) → **tuyến tính**.
- `range(n)`: \(\sum n\) với khoảng \(\log n\) lượt → **\(n\log n\)**.

## 12. Nhánh điều kiện nằm trong vòng lặp

Trong vòng lặp, một điều kiện được kiểm tra **nhiều lần**. Chi phí của mỗi lượt có thể khác nhau.

~~~python
def count_by_sign(items: list[int]) -> int:
    count = 0
    for x in items:
        if x >= 0:
            count += 1
        else:
            count += 2
    return count
~~~

Với n phần tử, giả sử có k phần tử không âm:

\[
\text{count}=k+2(n-k)=2n-k.
\]

Vì \(0\le k\le n\), kết quả trả về nằm trong \([n,2n]\). Thời gian chạy cũng là \(\Theta(n)\) nếu mỗi phép kiểm tra và cập nhật chi phí hằng số.

### 12.1. Nhánh có vòng lặp chi phí khác nhau

~~~python
def mixed_nested(n: int) -> int:
    count = 0
    for i in range(n):
        if i % 2 == 0:
            for j in range(n):
                count += 1
        else:
            for j in range(i):
                count += 1
    return count
~~~

Với i chẵn, vòng trong chạy n lần. Có \(\lceil n/2\rceil\) chỉ số chẵn trong \([0,n)\). Với i lẻ, vòng trong chạy i lượt; nếu \(m=\lfloor n/2\rfloor\), các chỉ số lẻ là \(1,3,\dots,2m-1\), có tổng \(m^2\).

Vì thế:

\[
T(n)=n\left\lceil\frac n2\right\rceil+
\left\lfloor\frac n2\right\rfloor^2
=\Theta(n^2).
\]

**Không được cộng cả hai nhánh cho mỗi i**. Muốn số lượt đúng, phải **chia tập các chỉ số i** thành nhóm chẵn và lẻ, rồi cộng chi phí của nhánh thực sự chạy trên từng nhóm.

### 12.2. Trường hợp nhánh phụ thuộc giá trị đầu vào

~~~python
for row in rows:
    if row.is_large:
        for item in row.items:
            process(item)
    else:
        process_summary(row)
~~~

Nếu `row.items` có độ dài \(m_i\) và `process(item)` tốn hằng số, tổng chi phí của những hàng đi nhánh lớn có dạng \(\sum_{i\in L} m_i\), cộng chi phí của phần còn lại. Không thể kết luận bậc theo riêng số hàng n nếu chưa biết **giới hạn của \(m_i\)** hoặc tổng số phần tử.

Đó là lý do những bài toán xử lý dữ liệu nhiều tầng thường cần **nhiều tham số kích thước**, chẳng hạn tổng số bản ghi M và số nhóm n.

## 13. `break`, `continue` và `return` làm thay đổi số lượt

Không phải mọi vòng `for j in range(n)` đều chạy đủ n lượt trong mọi lần gọi. Lệnh `break` thoát sớm, `return` kết thúc hàm, còn `continue` bỏ qua phần thân còn lại của lượt hiện tại nhưng **không tự bỏ luôn những lượt sau**.

### 13.1. Tìm kiếm tuyến tính dừng sớm

~~~python
def find_first(items: list[int], target: int) -> int | None:
    for i, value in enumerate(items):
        if value == target:
            return i
    return None
~~~

Giả sử so sánh `value == target` là hằng số:

- Nếu n>0 và phần tử đầu tiên bằng target: **1** phép so sánh.
- Nếu target xuất hiện lần đầu ở chỉ số k: **k+1** phép so sánh.
- Nếu không xuất hiện: **n** phép so sánh.
- Nếu n=0: **0** phép so sánh; hàm trả `None`.

Vì vậy, với n lớn và phạm vi cho phép cả tìm thấy sớm lẫn không tìm thấy:

\[
T_{\text{best}}(n)=\Theta(1),\qquad
T_{\text{worst}}(n)=\Theta(n).
\]

Không thể kết luận trường hợp trung bình là n/2 lần kiểm tra nếu chưa chỉ rõ phân phối về vị trí xuất hiện hoặc khả năng không tìm thấy.

### 13.2. Vòng lồng nhau có `break`

~~~python
def has_equal_pair(a: list[int], b: list[int]) -> bool:
    for x in a:
        for y in b:
            if x == y:
                return True
    return False
~~~

Với n phần tử ở a và m phần tử ở b, nếu không có cặp bằng nhau, thân trong thực hiện **nm lần so sánh**. Nếu cặp đầu tiên đã bằng nhau, hàm có thể dừng sau một phép so sánh.

**Worst-case số so sánh** là \(\Theta(nm)\) khi cả n,m dương và có thể chọn đầu vào không có phần tử bằng nhau. **Best-case số so sánh** là \(\Theta(1)\) nếu có thể tìm thấy ngay cặp đầu; nếu một danh sách rỗng, không có phép so sánh nào.

Không nên lấy \(\Theta(nm)\) cho **mọi** lần chạy chỉ vì có hai vòng lặp. Cần nói rõ trường hợp hoặc giới hạn.

### 13.3. `continue` không làm mất chi phí kiểm tra điều kiện

~~~python
for x in items:
    if x < 0:
        continue
    do_constant_work()
~~~

Với n phần tử, phép kiểm tra `x < 0` vẫn chạy n lần. `do_constant_work()` có thể chạy từ 0 đến n lần. Thời gian toàn vòng trong mô hình mỗi phép kiểm tra là hằng số vẫn là **\(\Theta(n)\)**.

Muốn tính chi phí chính xác, cần đếm **bao nhiêu lượt đi qua điều kiện** và **bao nhiêu lượt đến từng lệnh**.

## 14. Hai tham số kích thước và chi phí của dữ liệu lồng

Trong hệ thống thật, thường không có một n duy nhất:

- Dữ liệu gồm n nhóm, nhóm i chứa \(m_i\) phần tử.
- Hai bảng dữ liệu có n và m hàng.
- Một đồ thị có V đỉnh và E cạnh.
- Dịch vụ xử lý R yêu cầu, mỗi yêu cầu chứa một tải dữ liệu khác nhau.

Ví dụ duyệt mọi phần tử của danh sách các nhóm:

~~~python
def total_elements(groups: list[list[int]]) -> int:
    total = 0
    for group in groups:
        for _ in group:
            total += 1
    return total
~~~

Nếu số nhóm là g và độ dài từng nhóm là \(m_1,\dots,m_g\), số lượt thân trong đúng:

\[
M=\sum_{i=1}^{g}m_i.
\]

Chi phí xử lý **thân trong** là \(\Theta(M)\) khi M lớn. Nếu tính cả việc duyệt và kiểm tra g nhóm, chi phí toàn quá trình là **\(\Theta(g+M)\)** theo mô hình mỗi nhóm và mỗi phần tử có chi phí hằng số. Không nên gán \(\Theta(g^2)\) chỉ vì có hai vòng lồng nhau.

### 14.1. Ví dụ với cơ sở dữ liệu

Nếu mỗi hàng của bảng A có thể được ghép với mọi hàng của bảng B bằng một phép kiểm tra:

\[
T(n,m)=\Theta(nm)
\]

đối với **thuật toán lặp lồng dạng đơn giản** trong mô hình so sánh hằng số. Nhưng bộ tối ưu cơ sở dữ liệu có thể chọn **hash join**, **merge join** hoặc dùng chỉ mục, với những giả định và chi phí khác. Vì vậy không được suy rằng mọi câu SQL `JOIN` luôn có độ phức tạp \(\Theta(nm)\).

### 14.2. Đếm cạnh trong đồ thị

Với biểu diễn đồ thị bằng **danh sách kề**, duyệt các đỉnh và tất cả mục trong từng danh sách kề có tổng số lượt tỷ lệ với tổng bậc của các đỉnh:

- Đồ thị có hướng: tổng độ dài danh sách kề bằng E nếu mỗi cạnh được lưu một lần ở đỉnh nguồn.
- Đồ thị vô hướng: tổng độ dài danh sách kề bằng \(2E\) nếu mỗi cạnh được lưu ở cả hai đầu.

Cộng thêm chi phí duyệt V đỉnh, ta thường nhận **\(\Theta(V+E)\)**, không phải tự động \(\Theta(V^2)\). Với **ma trận kề** V×V và cách duyệt mọi ô, chi phí lại là \(\Theta(V^2)\). **Cấu trúc dữ liệu** có thể thay đổi phạm vi vòng trong và từ đó thay đổi chi phí.

## 15. Bất biến, điều kiện dừng và độ phức tạp

Phân tích chi phí không được tách khỏi câu hỏi **vòng lặp có kết thúc hay không**. Muốn đếm số lượt của một vòng `while`, cần hiểu quy luật biến đổi trạng thái.

### 15.1. Chứng minh số lượt bằng đại lượng tiến triển

Với:

~~~python
i = 0
while i < n:
    do_constant_work()
    i += 1
~~~

Chọn **đại lượng giảm** \(V=n-i\). Khi điều kiện còn đúng, \(V>0\); sau mỗi vòng, \(V\) giảm đúng 1. Vì ban đầu \(V=n\), có đúng n vòng và vòng dừng.

Nếu quên `i += 1`, đại lượng không giảm, và việc khẳng định “chạy n vòng” là **không có căn cứ**.

### 15.2. Vòng lặp phụ thuộc dữ liệu và biến đổi khó dự báo

~~~python
while not done(state):
    state = update(state)
~~~

Chỉ từ ba dòng này, ta **không thể** suy ra số lượt. Cần biết:

- `state` thay đổi theo quy luật nào?
- Có đại lượng nào tiến gần ngưỡng và bảo đảm dừng?
- Có giới hạn số vòng, vòng có thể lặp vô hạn hoặc phụ thuộc dữ liệu ngoài không?
- Chi phí `done(state)` và `update(state)` là bao nhiêu?

Trong các thuật toán có chứng minh, một **bất biến** mô tả điều đúng về trạng thái, còn **đại lượng tiến triển** giúp chặn số vòng. Hai công cụ kết hợp để phân tích cả **tính đúng** và **chi phí**.

## 16. Cách giải bài phân tích chi phí theo một quy trình nhất quán

Khi gặp một đoạn mã mới, dùng quy trình sau:

**Bước 1 — Ghi kích thước và điều kiện đầu vào.** Ví dụ \(n=\mathrm{len}(a)\), n không âm, a không bị thay đổi trong khi chạy.

**Bước 2 — Tách khối điều khiển.** Tìm chuỗi lệnh, nhánh thay thế, vòng độc lập, vòng phụ thuộc, `break`/`return` và lời gọi hàm.

**Bước 3 — Chọn một phép toán cốt lõi để đếm.** Thường là phép so sánh hoặc cập nhật bên trong vòng sâu nhất. Ghi rõ khi còn chi phí khác không được bỏ qua.

**Bước 4 — Lập số lượt theo từng trạng thái ngoài.** Nếu vòng ngoài mang chỉ số i và thân trong chạy \(f(i)\) lần:

\[
T(n)=\sum_{i\in I(n)} f(i)\cdot c(i),
\]

trong đó \(c(i)\) là chi phí mỗi lượt thân trong nếu không phải hằng số.

**Bước 5 — Rút gọn tổng.** Dùng các công thức:

| Tổng | Kết quả | Bậc tăng trưởng |
|---|---|---|
| \(\sum_{i=1}^{n}1\) | \(n\) | \(\Theta(n)\) |
| \(\sum_{i=1}^{n}i\) | \(n(n+1)/2\) | \(\Theta(n^2)\) |
| \(\sum_{i=1}^{n}i^2\) | \(n(n+1)(2n+1)/6\) | \(\Theta(n^3)\) |
| \(\sum_{i=1}^{n}1/i\) | \(H_n\) | \(\Theta(\log n)\) |
| \(\sum_{k=0}^{r-1}2^k\) | \(2^r-1\) | \(\Theta(2^r)\) với r lớn |
| \(\sum_{i=1}^{n}\log_2 i\) | \(\log_2(n!)\) | \(\Theta(n\log n)\) |

**Bước 6 — Chọn trường hợp phân tích.** Với nhánh hoặc dừng sớm, nói rõ best, worst, kỳ vọng hoặc đường thực thi cụ thể.

**Bước 7 — Cộng các khối nối tiếp, không cộng các nhánh loại trừ như thể chạy cùng lúc.**

**Bước 8 — Phân biệt `O` với `Theta`.** Muốn kết luận chặt, tìm được cả chặn trên và chặn dưới phù hợp.

**Bước 9 — Kiểm tra n nhỏ và ranh giới.** Thử n=0,1,2,5 bằng tay để phát hiện sai lệch chỉ số hoặc công thức; các kiểm tra này **không thay thế chứng minh tổng quát**.

**Bước 10 — Ghi giới hạn mô hình.** Nếu thân vòng truy cập đĩa, gọi API hoặc xử lý chuỗi lớn, chi phí một lượt có thể không hằng số.

## 17. Hai ví dụ tổng hợp

### 17.1. Quét dãy, rồi xét các cặp nếu cần

~~~python
def aggregate_then_compare(items: list[int], need_pairs: bool):
    total = 0
    n = len(items)

    for value in items:                # A
        total += value

    pairs = 0
    if need_pairs:                      # B1
        for i in range(n):
            for j in range(i + 1, n):
                pairs += 1
    else:                               # B2
        pairs = 0

    return total, pairs
~~~

Phân tích:

1. Khối A có **n** lượt, \(\Theta(n)\).
2. Khối B1 (nếu chạy) có **\(n(n-1)/2\)** lượt, \(\Theta(n^2)\).
3. Khối B2 chỉ gán một biến, \(\Theta(1)\).
4. A chạy **trước** B, nên cộng chi phí A với nhánh thực sự chọn.

Vì vậy:

\[
T(n,\text{False})=\Theta(n),\qquad
T(n,\text{True})=\Theta(n^2)
\]

cho n đủ lớn. Worst-case trên cờ là \(\Theta(n^2)\); best-case trên cờ là \(\Theta(n)\) vì A luôn quét toàn bộ dãy.

**Không được bỏ khối A** khi phân tích nhánh False: dù không xét cặp nào, hàm vẫn tính tổng trước khi gặp `if`.

### 17.2. Tạo vùng dữ liệu theo kích thước tăng gấp đôi

~~~python
def initialize_levels(n: int) -> int:
    writes = 0
    size = 1
    while size < n:
        for j in range(size):
            writes += 1
        size *= 2
    return writes
~~~

Với n=9, những mức được tạo là \(1,2,4,8\), tổng **15 lần ghi**. Với n=16, những mức \(1,2,4,8\) cho **15 lần ghi**; không phải n nào cũng tạo đúng n lần ghi.

Khi n lớn, tổng lượt ghi dưới \(2n\), đồng thời lượt lớn nhất có kích thước ít nhất tỷ lệ hằng số với n; do đó \(\Theta(n)\). Bài toán này có dạng tương tự một số phép phân tích tăng dung lượng theo cấp số nhân trong cấu trúc dữ liệu.

**Cảnh báo về diễn giải thực tế:** tổng lượt ghi trong mô hình là tuyến tính, nhưng thời gian cấp phát hoặc sao chép bộ nhớ trên hệ điều hành còn chịu chi phí khác, chẳng hạn quản lý vùng nhớ và bộ nhớ đệm.

## 18. Liên hệ với hệ điều hành, mạng và cơ sở dữ liệu

### 18.1. Xử lý nhiều yêu cầu mạng

Nếu server nhận R yêu cầu và mỗi yêu cầu i có \(m_i\) phần tử dữ liệu cần kiểm tra, tổng số lần kiểm tra là:

\[
\sum_{i=1}^{R}m_i=M.
\]

Nếu có thêm chi phí thiết lập hằng số mỗi yêu cầu, phần công việc tính toán có dạng \(\Theta(R+M)\). Tuy nhiên, **thời gian phản hồi** còn phụ thuộc độ trễ mạng, truyền dữ liệu, chờ hàng đợi, số yêu cầu đồng thời và cách điều phối của hệ điều hành. Không thể suy ra độ trễ end-to-end chỉ từ số vòng `for`.

### 18.2. Duyệt bản ghi trong cơ sở dữ liệu

Đoạn xử lý quét n bản ghi, mỗi bản ghi làm một phép kiểm tra hằng số, có chi phí phép toán \(\Theta(n)\). Nhưng nếu **mỗi lượt còn chạy một truy vấn CSDL**, chi phí có thể gồm n lần gọi mạng/đĩa, tạo hiệu ứng **N+1 queries**. Thay vì chỉ đếm n phép kiểm tra, phải tính tổng chi phí truy vấn:

\[
T(n)=\sum_{i=1}^{n}
\bigl(T_{\text{local}}(i)+T_{\text{query}}(i)\bigr).
\]

Hai đoạn mã cùng \(\Theta(n)\) **số lần gọi** có thể có thời gian rất khác nếu một đoạn dùng truy vấn gộp còn đoạn kia tạo nhiều truy vấn nhỏ.

### 18.3. Vòng lặp và bộ nhớ đệm

Hai cách duyệt cùng \(n^2\) phần tử trong ma trận có thể có cùng bậc thao tác nhưng khác đáng kể về thời gian do thứ tự truy cập **tuần tự** hay **nhảy xa trong bộ nhớ**. Phân tích tiệm cận theo số lượt không phản ánh đầy đủ chi phí bộ nhớ đệm, bộ nhớ ảo và băng thông.

Khi đo đạc hoặc tối ưu hiệu năng, cần kết hợp **phân tích hình thức** để hiểu xu hướng với **profiling/benchmark** để tìm nút thắt thực tế.

## 19. Những sai lầm thường gặp

| Nhầm lẫn | Vì sao sai | Cách sửa |
|---|---|---|
| Hai vòng nối tiếp → \(n^2\) | Chúng chạy lần lượt | Cộng \(n+n=2n\), không nhân |
| Mọi vòng lồng hai tầng → \(n^2\) | Giới hạn trong có thể là \(i^2\), \(\log i\) hoặc \(2^k\) | Viết tổng theo số lượt thực |
| Mỗi nhánh `if` đều được tính vào một lần chạy | Nhánh loại trừ chỉ chọn một | Tính theo đường đi, worst-case dùng cận lớn nhất hợp lệ |
| `if` tốn O(1) vì chỉ có một từ khóa | Biểu thức điều kiện có thể gọi hàm tốn O(n) | Đếm cả chi phí kiểm tra |
| Có `break` → worst-case O(1) | Có thể không gặp điều kiện thoát | Xét đầu vào khiến vòng duyệt hết |
| Có `continue` → vòng chạy ít lượt hơn | Vòng vẫn đi qua các chỉ số, chỉ bỏ vài lệnh thân | Tách chi phí điều kiện và phần bị bỏ |
| Gọi `sum`, `copy`, `sort` là một dòng nên O(1) | Chi phí hàm phụ thuộc độ dài dữ liệu | Tính chi phí lời gọi |
| `range(i)` luôn có n lượt | Nó có **i** lượt | Viết \(\sum_i i\) |
| Nhân log n với n để phân tích mọi vòng nhân đôi lồng vòng | Vòng trong có thể có độ dài biến thiên | Dùng tổng cấp số nhân khi phù hợp |
| Thấy ký hiệu O là đã có bậc chính xác | O chỉ là chặn trên | Tìm chặn dưới để kết luận Θ |
| Bỏ qua n=0 | Công thức log hoặc truy cập phần tử có thể không xác định | Phân tích ca rỗng riêng |
| Một n cho mọi bài | Dữ liệu có thể gồm n nhóm, m hàng hoặc E cạnh | Dùng n,m hoặc tổng kích thước thực |
| Đếm được số lượt là biết mili giây chạy | I/O, cache, tải máy và chi phí phép toán còn ảnh hưởng | Nêu mô hình và đo trên môi trường mục tiêu |

## 20. Bài tập tự luyện

Hãy **đếm số lần thân trong cùng chạy** trước, rồi kết luận bậc tăng trưởng theo n khi n đủ lớn. Nếu có nhánh hoặc dừng sớm, hãy nói rõ trường hợp đang xét.

**Bài 1 — Hai vòng nối tiếp.**

~~~python
for i in range(n):
    work()
for j in range(n):
    work()
~~~

Giả sử `work()` tốn hằng số. Tổng số lượt và bậc thời gian?

**Bài 2 — Hình chữ nhật.**

~~~python
for i in range(n):
    for j in range(n):
        work()
~~~

Tính số lượt khi n=5 và theo công thức tổng quát.

**Bài 3 — Hình tam giác dưới.**

~~~python
for i in range(n):
    for j in range(i):
        work()
~~~

Tính số lượt và so sánh với Bài 2.

**Bài 4 — Hình tam giác trên.**

~~~python
for i in range(n):
    for j in range(i, n):
        work()
~~~

Viết công thức chính xác và giá trị khi n=5.

**Bài 5 — Giới hạn bình phương.**

~~~python
for i in range(n):
    for j in range(i * i):
        work()
~~~

Tại sao chỉ có hai vòng nhưng bậc thời gian là bậc ba?

**Bài 6 — Ba vòng có quan hệ.**

~~~python
for i in range(n):
    for j in range(i):
        for k in range(j):
            work()
~~~

Tính số lượt theo tổ hợp và kiểm tra với n=3.

**Bài 7 — Vòng trong nhân đôi.**

~~~python
for i in range(1, n + 1):
    j = 1
    while j <= i:
        work()
        j *= 2
~~~

Viết tổng chính xác theo \(\lfloor\log_2 i\rfloor\) và cho bậc tiệm cận.

**Bài 8 — Hai tầng nhưng tuyến tính.**

~~~python
size = 1
while size < n:
    for j in range(size):
        work()
    size *= 2
~~~

Với n=9, có bao nhiêu lượt? Vì sao bậc là tuyến tính?

**Bài 9 — Nhánh trong vòng ngoài.**

~~~python
for i in range(n):
    if i % 2 == 0:
        for j in range(n):
            work()
    else:
        for j in range(i):
            work()
~~~

Viết công thức theo \(\lceil n/2\rceil\) và \(\lfloor n/2\rfloor\).

**Bài 10 — Tìm tuyến tính.** Trong danh sách n phần tử, mục tiêu xuất hiện ngay phần tử đầu, ở chỉ số k hoặc không xuất hiện. Đếm số phép so sánh và nêu best/worst-case.

**Bài 11 — Biểu thức điều kiện tốn n.**

~~~python
if all_positive(items):
    result = 1
else:
    result = 0
~~~

`all_positive` dừng ở phần tử đầu không dương hoặc quét toàn bộ nếu tất cả dương. Worst-case của toàn khối là gì?

**Bài 12 — Hai kích thước độc lập.**

~~~python
for x in a:
    for y in b:
        work()
~~~

Nếu \(|a|=n\), \(|b|=m\), số lượt là bao nhiêu? Vì sao không thể tự viết \(n^2\)?

**Bài 13 — Danh sách các nhóm.** Có g nhóm, nhóm i chứa \(m_i\) phần tử. Phân tích chi phí duyệt **tất cả các nhóm** và **tất cả phần tử**, theo g và \(M=\sum_i m_i\).

**Bài 14 — Lời gọi không hằng số.**

~~~python
for i in range(n):
    copy = items.copy()
~~~

Nếu `items` dài n, chi phí sao chép mỗi lượt là \(\Theta(n)\). Chi phí tổng là bao nhiêu?

**Bài 15 — Nhánh thay thế.**

~~~python
if flag:
    for i in range(n):
        work()
else:
    for i in range(n):
        for j in range(n):
            work()
~~~

Phân tích chi phí theo từng giá trị cờ và worst-case.

**Bài 16 — `continue` và điều kiện.**

~~~python
for x in items:
    if x < 0:
        continue
    work()
~~~

Nếu có k phần tử không âm trong tổng n phần tử, điều kiện được xét bao nhiêu lần, `work` chạy bao nhiêu lần và độ phức tạp toàn đoạn là gì?

**Bài 17 — Quy trình gồm hai giai đoạn.** Quét toàn bộ n phần tử để tính tổng, sau đó (nếu có cờ) so sánh mọi cặp \(i<j\). Nêu chi phí theo cờ và worst-case.

**Bài 18 — Đồ thị.** Trong danh sách kề của đồ thị vô hướng có V đỉnh và E cạnh, tổng số lượt duyệt phần tử trong tất cả danh sách kề là bao nhiêu nếu mỗi cạnh lưu ở hai đầu? Chi phí toàn lượt duyệt đỉnh và cạnh là gì?

### Đáp án và lời giải ngắn

1. **2n** lượt, \(\Theta(n)\); chạy nối tiếp nên cộng chi phí.
2. **\(n^2\)** lượt, với n=5 là **25**, \(\Theta(n^2)\).
3. \(\sum_{i=0}^{n-1}i=n(n-1)/2\); n=5 là **10**, \(\Theta(n^2)\), ít lượt hơn hình chữ nhật.
4. \(\sum_{i=0}^{n-1}(n-i)=n(n+1)/2\); n=5 là **15**, \(\Theta(n^2)\).
5. \(\sum_{i=0}^{n-1}i^2=(n-1)n(2n-1)/6=\Theta(n^3)\); số lượt trong một vòng ngoài có thể lớn cỡ i².
6. \(\binom n3=n(n-1)(n-2)/6\); n=3 có **1** lượt; \(\Theta(n^3)\) khi n lớn.
7. Tổng \(\sum_{i=1}^n(\lfloor\log_2 i\rfloor+1)\), có bậc **\(\Theta(n\log n)\)**.
8. Với n=9, kích thước **1,2,4,8**, tổng **15**. Tổng cấp số nhân nhỏ hơn \(2n\), đồng thời có lượt lớn nhất tỷ lệ với n, nên \(\Theta(n)\).
9. Có \(\lceil n/2\rceil\) chỉ số chẵn; mỗi chỉ số chẵn đóng góp n. Tổng các chỉ số lẻ là \(\lfloor n/2\rfloor^2\). Kết quả \(n\lceil n/2\rceil+\lfloor n/2\rfloor^2=\Theta(n^2)\).
10. Mục tiêu ở đầu: **1** phép so sánh nếu n>0; ở chỉ số k đầu tiên: **k+1**; không thấy: **n**. Best-case \(\Theta(1)\), worst-case \(\Theta(n)\) cho n lớn khi cho phép các trường hợp đó.
11. Worst-case **\(\Theta(n)\)** vì `all_positive` phải quét hết khi mọi phần tử dương; gán kết quả là hằng số.
12. Số lượt **nm**. Nếu m độc lập với n, không thể thay m bằng n; cần giữ hai tham số.
13. Duyệt các nhóm và các phần tử có chi phí **\(\Theta(g+M)\)** trong mô hình mỗi nhóm/mỗi phần tử hằng số. Nếu chỉ đếm thân vòng trong, có đúng **M** lượt.
14. Có n lần sao chép, mỗi lần \(\Theta(n)\): tổng **\(\Theta(n^2)\)**, không phải \(\Theta(n)\).
15. Cờ đúng: **\(\Theta(n)\)**; cờ sai: **\(\Theta(n^2)\)**; worst-case theo cờ là **\(\Theta(n^2)\)**.
16. Điều kiện `x<0` chạy **n** lần; `work` chạy **k** lần. Nếu so sánh và work đều hằng số, tổng thời gian **\(\Theta(n)\)**.
17. Nếu cờ sai: chỉ quét tổng, **\(\Theta(n)\)**. Nếu cờ đúng: cộng \(n+n(n-1)/2=\Theta(n^2)\) khi n lớn. Worst-case \(\Theta(n^2)\).
18. Tổng chiều dài các danh sách kề là **2E**. Cộng duyệt **V** đỉnh, chi phí **\(\Theta(V+E)\)** trong mô hình lưu cạnh như đã cho.

## 21. Checklist tự đánh giá

- [ ] Tôi xác định được **kích thước đầu vào** và phép toán đang đếm.
- [ ] Tôi phân biệt chuỗi lệnh **nối tiếp** với các vòng lặp **lồng nhau**.
- [ ] Tôi biết cộng chi phí khối lệnh và xác định hạng chi phối khi n lớn.
- [ ] Tôi tính chi phí nhánh `if/elif/else` theo **đường thực thi**, không giả định mọi nhánh chạy.
- [ ] Tôi đưa **chi phí đánh giá điều kiện** và quy tắc short-circuit vào phân tích.
- [ ] Tôi nêu rõ best-case, worst-case hoặc giả định phân phối khi nói chi phí trung bình.
- [ ] Tôi tính được số lượt `range(n)`, `range(i)`, `range(i,n)`, `range(i*i)`.
- [ ] Tôi dùng được ký hiệu \(\sum\) để phân tích vòng lặp phụ thuộc.
- [ ] Tôi hiểu các tổng hình tam giác, tổng bình phương, tổng logarit và cấp số nhân.
- [ ] Tôi biết vì sao có vòng lồng nhau **\(\Theta(n)\)**, **\(\Theta(n\log n)\)** và **\(\Theta(n^3)\)**.
- [ ] Tôi xem xét tác động của `break`, `return` và `continue` đúng theo từng trường hợp.
- [ ] Tôi không tự gộp các kích thước n, m, V, E thành một biến khi không có quan hệ rõ ràng.
- [ ] Tôi phân biệt chặn \(O\) với bậc chặt \(\Theta\), và xét trường hợp n=0 khi cần.
- [ ] Tôi kiểm tra tính dừng và giả định công việc mỗi lượt là hằng số.
- [ ] Tôi hiểu giới hạn của mô hình khi chương trình truy cập mạng, cơ sở dữ liệu, bộ nhớ hoặc tài nguyên hệ điều hành.

**Điểm cốt lõi:** muốn phân tích một chương trình, đừng chỉ **đếm số vòng `for` xuất hiện trong mã**. Hãy xác định **khối nào thực sự chạy**, **chạy bao nhiêu lần theo các chỉ số hoặc dữ liệu**, rồi **cộng chi phí** theo luồng điều khiển. Chuỗi lệnh nối tiếp dẫn đến phép cộng; nhánh điều kiện dẫn đến các trường hợp khác nhau; vòng lặp lồng nhau dẫn đến **tổng hoặc tích phụ thuộc vào phạm vi lặp**. Các lập luận đó là nền tảng để đánh giá thuật toán và hiểu giới hạn hiệu năng khi triển khai trên hệ thống thực.
