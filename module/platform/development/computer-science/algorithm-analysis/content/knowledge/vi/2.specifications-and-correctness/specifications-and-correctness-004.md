# Bất biến vòng lặp: khởi tạo, duy trì và kết thúc

Khi chứng minh một thuật toán có vòng lặp là đúng, ta cần giải thích vì sao những lần lặp không làm mất thông tin cần thiết và vì sao trạng thái cuối cùng cho ra kết quả theo yêu cầu. **Bất biến vòng lặp** là công cụ giúp thực hiện lập luận đó. Đây là một mệnh đề về trạng thái của chương trình luôn đúng tại một điểm xác định trong mỗi lượt lặp.

Phương pháp chứng minh kinh điển gồm ba bước: **khởi tạo**, **duy trì** và **kết thúc**. Khởi tạo xác nhận mệnh đề đúng trước lượt đầu tiên; duy trì chứng minh mỗi lượt lặp bảo toàn mệnh đề; kết thúc kết hợp mệnh đề với điều kiện dừng để suy ra hậu điều kiện. Cần phân biệt bước kết thúc trong chứng minh bất biến với việc chứng minh vòng lặp thực sự dừng: để chứng minh chương trình luôn kết thúc, ta còn cần một lập luận về tính dừng, thường dùng một đại lượng biến thiên giảm nghiêm ngặt.

Bài học này thuộc module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi rộng hơn còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Trong bài này, ta tập trung vào một nền tảng của việc chứng minh tính đúng đắn: xây dựng bất biến từ đặc tả, chứng minh từng nghĩa vụ, áp dụng vào tính tổng và tìm kiếm, rồi nhận diện các lỗi thường gặp.

## 1. Bất biến vòng lặp là gì?

Một bất biến vòng lặp là một mệnh đề logic về các biến và dữ liệu của chương trình, được chọn sao cho nó đúng tại một điểm cố định trong cấu trúc lặp và tiếp tục đúng ở những lần lặp kế tiếp.

Điểm cố định thường được chọn là **đầu mỗi lượt lặp**, ngay trước khi kiểm tra điều kiện hoặc ngay sau khi điều kiện được xác nhận là đúng. Cũng có thể chọn cuối lượt lặp, miễn là xác định rõ thời điểm và dùng nhất quán trong cả ba bước chứng minh.

Ví dụ, xét đoạn mã giả:

~~~text
i = 0
while i < n:
    process(A[i])
    i = i + 1
~~~

Một bất biến phù hợp ở đầu mỗi lượt lặp là:

- `0 ≤ i ≤ n`;
- mọi phần tử có chỉ số nhỏ hơn `i` đã được xử lý.

Mệnh đề này diễn đạt nhiều thông tin hơn câu “i tăng dần”. Nó liên hệ trạng thái điều khiển với phần công việc đã hoàn thành. Khi vòng lặp dừng, điều kiện `i < n` sai; kết hợp với `i ≤ n`, ta suy ra `i = n`. Vì mọi phần tử có chỉ số nhỏ hơn `i` đã được xử lý, toàn bộ `n` phần tử đã được xử lý.

Một bất biến tốt thường kết nối ba điều:

1. Trạng thái hiện tại của các biến.
2. Phần dữ liệu hoặc công việc đã xử lý.
3. Phần dữ liệu hoặc công việc còn lại.

Bất biến không nhất thiết là một biến có tên riêng trong chương trình. Nó là một mệnh đề được người phân tích phát biểu và chứng minh.

## 2. Ba bước chứng minh bất biến

Giả sử vòng lặp có dạng:

~~~text
while B:
    S
~~~

Trong đó `B` là điều kiện lặp và `S` là thân vòng lặp. Ta chọn một mệnh đề `I` làm bất biến tại đầu mỗi lượt lặp.

### 2.1. Khởi tạo (Initialization)

Chứng minh rằng `I` đúng trước lượt lặp đầu tiên.

Ở thời điểm này, chương trình vừa thực hiện phần khởi tạo các biến. Ta thay các giá trị ban đầu vào mệnh đề `I` và kiểm tra xem mệnh đề có đúng hay không.

Ví dụ, với:

~~~text
i = 0
count = 0
while i < n:
    count = count + 1
    i = i + 1
~~~

Mệnh đề “`count = i` và `0 ≤ i ≤ n`” đúng ngay trước lượt đầu tiên nếu `n ≥ 0`, bởi `count = 0`, `i = 0`.

Nếu mệnh đề không đúng ở trạng thái ban đầu, nó không thể là bất biến theo điểm kiểm tra đã chọn. Cần điều chỉnh mệnh đề, thay đổi điểm kiểm tra hoặc xem lại phần khởi tạo của thuật toán.

### 2.2. Duy trì (Maintenance)

Chứng minh rằng nếu `I` đúng ở đầu một lượt lặp và điều kiện `B` đúng, thì sau khi thực hiện thân `S`, `I` vẫn đúng ở đầu lượt kế tiếp.

Có thể viết nghĩa vụ chứng minh dưới dạng:

\[
I \land B \land \text{thân lặp thực hiện}
\quad\Longrightarrow\quad
I'
\]

Trong đó `I'` là mệnh đề `I` sau khi các biến được cập nhật. Khi chứng minh, cần dùng đúng thứ tự thực hiện câu lệnh và chú ý giá trị cũ, giá trị mới của từng biến.

Ví dụ, với vòng lặp đếm ở trên, giả sử đầu lượt hiện tại có `count = i` và `i < n`. Thân lặp tăng cả `count` và `i` thêm 1. Sau cập nhật:

\[
count' = count + 1 = i + 1 = i'.
\]

Do đó `count' = i'`. Đồng thời vì `i < n` và `i` là số nguyên, `i' = i + 1 ≤ n`; cận dưới vẫn đúng. Bất biến được duy trì.

Không cần chứng minh rằng mọi biến giữ nguyên giá trị. Bất biến thường cho phép trạng thái thay đổi, miễn là quan hệ đã nêu giữa chúng vẫn đúng.

### 2.3. Kết thúc (Termination condition)

Trong cách trình bày ba bước của chứng minh bất biến, “kết thúc” có nghĩa là: **nếu vòng lặp đã dừng, bất biến kết hợp với điều kiện dừng phải đủ để suy ra hậu điều kiện cần chứng minh**.

Khi vòng lặp `while B` dừng, điều kiện `B` sai, tức là `¬B` đúng. Ta có:

\[
I \land \neg B \quad\Longrightarrow\quad Q,
\]

trong đó `Q` là hậu điều kiện của thuật toán.

Ví dụ, nếu bất biến nói rằng mọi phần tử trước chỉ số `i` đã được xử lý và `0 ≤ i ≤ n`, còn điều kiện lặp là `i < n`, thì khi vòng lặp dừng ta có `i ≥ n`. Hai quan hệ `i ≤ n` và `i ≥ n` cho ta `i = n`. Như vậy, mọi phần tử từ `0` đến `n - 1` đã được xử lý.

Bước này chỉ suy luận về trạng thái khi vòng lặp dừng. Nó chưa tự chứng minh rằng vòng lặp chắc chắn dừng sau hữu hạn lượt. Ta cần lập luận tính dừng riêng, trình bày ở mục 4.

## 3. Cách xây dựng một bất biến hữu ích

Việc khó nhất thường không phải kiểm tra ba bước, mà là tìm được mệnh đề đủ mạnh. Có thể bắt đầu từ hậu điều kiện rồi hỏi: “Ở giữa quá trình, phần nào của kết quả cuối cùng đã đúng?”

Một quy trình thực tế:

1. **Viết hậu điều kiện trước.** Nêu chính xác điều gì phải đúng khi thuật toán kết thúc.
2. **Xác định phần đã xử lý.** Ví dụ, một tiền tố của mảng, một đoạn của dãy, một số phần tử đã chọn hoặc một phần của tổng.
3. **Diễn đạt quan hệ với trạng thái hiện tại.** Dùng chỉ số, biến đếm, tổng tạm, tập phần tử hoặc cấu trúc dữ liệu để mô tả phần đã xử lý.
4. **Kiểm tra trạng thái ban đầu.** Bất biến phải đúng ngay sau khởi tạo.
5. **Kiểm tra một lượt tổng quát.** Giả sử bất biến đúng và điều kiện lặp đúng; sau thân lặp, mệnh đề có còn đúng không?
6. **Kiểm tra lúc dừng.** Kết hợp bất biến với điều kiện lặp sai có đủ để suy ra hậu điều kiện không?
7. **Bổ sung miền giá trị và điều kiện biên.** Chú ý đầu vào rỗng, chỉ có một phần tử, chỉ số đầu/cuối và các trường hợp trả về sớm.

Một bất biến quá yếu có thể đúng ở mọi lượt nhưng không đủ để chứng minh kết quả. Ví dụ, mệnh đề “`i` không âm” có thể được duy trì, nhưng khi kết thúc nó không cho biết các phần tử nào đã được xử lý. Bất biến cần ghi lại phần tiến triển có ý nghĩa đối với hậu điều kiện.

Ngược lại, không cần đưa mọi chi tiết của chương trình vào bất biến. Chỉ chọn các quan hệ cần thiết để chứng minh tính đúng đắn.

## 4. Phân biệt chứng minh bất biến và chứng minh vòng lặp dừng

Hai câu hỏi khác nhau cần được trả lời:

- **Tính đúng đắn từng phần (partial correctness):** nếu vòng lặp kết thúc, kết quả có thỏa hậu điều kiện không?
- **Tính đúng đắn toàn phần (total correctness):** vòng lặp có kết thúc với mọi đầu vào hợp lệ và kết quả khi kết thúc có thỏa hậu điều kiện không?

Ba bước khởi tạo, duy trì và suy luận tại thời điểm kết thúc chứng minh tính đúng đắn từng phần. Để có tính đúng đắn toàn phần, còn phải chứng minh vòng lặp kết thúc.

Một cách phổ biến là dùng **đại lượng biến thiên** (variant hoặc loop variant). Đây là đại lượng:

- Có giá trị trong một tập được sắp thứ tự tốt, thường là số nguyên không âm.
- Được xác định ở mỗi lượt lặp.
- Giảm nghiêm ngặt sau mỗi lượt lặp.
- Không thể giảm vô hạn trong tập giá trị đó.

Ví dụ:

~~~text
i = n
while i > 0:
    i = i - 1
~~~

Có thể chọn `i` làm đại lượng biến thiên. Mỗi lượt lặp bắt đầu khi `i > 0`, nên `i` là số nguyên dương. Sau thân lặp, `i` giảm đi 1 và vẫn không âm. Không có chuỗi vô hạn các số nguyên không âm giảm nghiêm ngặt, do đó vòng lặp phải dừng.

Với vòng lặp chia đôi:

~~~text
m = n
while m > 1:
    m = floor(m / 2)
~~~

Nếu `m` là số nguyên dương, mỗi lượt lặp làm `m` giảm nghiêm ngặt khi `m > 1`, và `m` không âm. Vòng lặp dừng sau hữu hạn lượt. Để chứng minh số lượt là \(O(\log n)\), ta tiếp tục phân tích quan hệ giữa `m` và giá trị ban đầu; chỉ chứng minh giảm nghiêm ngặt chưa cho ta cận số lượt.

Một bất biến và một đại lượng biến thiên có thể cùng được dùng trong một chứng minh, nhưng chúng phục vụ hai mục đích khác nhau: bất biến bảo toàn thông tin để chứng minh kết quả; đại lượng biến thiên chứng minh quá trình không chạy mãi.

## 5. Ví dụ đầy đủ: tính tổng từ 1 đến n

Xét bài toán tính:

\[
S = 1 + 2 + \cdots + n
\]

với `n` là số nguyên không âm. Ta dùng vòng lặp:

~~~text
SUM-TO-N(n):
    s = 0
    i = 1
    while i <= n:
        s = s + i
        i = i + 1
    return s
~~~

### 5.1. Đặc tả

- Tiền điều kiện: \(n \ge 0\), `n` là số nguyên.
- Hậu điều kiện: chương trình trả về \(\sum_{k=1}^{n} k\), với tổng rỗng bằng 0 khi `n = 0`.

Ta chọn bất biến ở đầu mỗi lượt lặp:

\[
\boxed{
1 \le i \le n+1
\quad\land\quad
s=\sum_{k=1}^{i-1}k
}
\]

Ý nghĩa: `i` là số tiếp theo cần cộng, còn `s` đã chứa tổng của các số từ 1 đến `i - 1`.

### 5.2. Khởi tạo

Trước lượt lặp đầu tiên, chương trình đặt `s = 0` và `i = 1`.

Ta có:

\[
1 \le 1 \le n+1
\]

vì \(n \ge 0\), và:

\[
s=0=\sum_{k=1}^{0}k.
\]

Vậy bất biến đúng trước lượt lặp đầu tiên, kể cả khi `n = 0`.

### 5.3. Duy trì

Giả sử bất biến đúng ở đầu một lượt lặp và điều kiện `i <= n` đúng.

Theo bất biến:

\[
s=\sum_{k=1}^{i-1}k.
\]

Thân lặp thực hiện hai cập nhật theo thứ tự:

\[
s'=s+i
=\sum_{k=1}^{i-1}k+i
=\sum_{k=1}^{i}k,
\]

sau đó:

\[
i'=i+1.
\]

Thay \(i=i'-1\) vào biểu thức của `s'`:

\[
s'=\sum_{k=1}^{i'-1}k.
\]

Vì lượt lặp được thực hiện khi `i <= n`, ta có \(i'=i+1\le n+1\). Đồng thời \(i'\ge2\), nên \(1\le i'\le n+1\).

Do đó bất biến đúng ở đầu lượt kế tiếp.

### 5.4. Suy ra hậu điều kiện khi vòng lặp dừng

Vòng lặp dừng khi điều kiện `i <= n` sai, tức là \(i>n\). Bất biến vẫn cho \(i\le n+1\). Vì `i` và `n` là số nguyên:

\[
i=n+1.
\]

Thay vào phần tổng của bất biến:

\[
s=\sum_{k=1}^{i-1}k
=\sum_{k=1}^{n}k.
\]

Đây chính là hậu điều kiện. Khi `n = 0`, vòng lặp không chạy, `i = 1 = n + 1` và `s = 0`, nên trường hợp tổng rỗng cũng đúng.

### 5.5. Chứng minh vòng lặp dừng

Chọn đại lượng biến thiên:

\[
V=n-i+1.
\]

Ở đầu một lượt lặp, điều kiện `i <= n` cho \(V\ge1\). Sau thân lặp, `i` tăng thêm 1 nên:

\[
V'=n-(i+1)+1=V-1.
\]

Đại lượng biến thiên là số nguyên không âm khi vòng lặp đang chạy và giảm đi 1 sau mỗi lượt. Vì vậy vòng lặp dừng sau hữu hạn lượt.

### 5.6. Phân tích chi phí

Vòng lặp thực hiện đúng `n` lượt khi `n > 0`, và 0 lượt khi `n = 0`. Mỗi lượt có số thao tác hằng số, nên thời gian là \(\Theta(n+1)\), thường viết \(\Theta(n)\) khi xét `n` tăng. Thuật toán chỉ dùng một số biến phụ, nên bộ nhớ phụ là \(\Theta(1)\).

Ví dụ này cho thấy một chứng minh đầy đủ có thể gồm ba phần tách biệt: chứng minh bất biến, dùng bất biến để suy ra hậu điều kiện, và chứng minh tính dừng.

## 6. Ví dụ: tìm kiếm tuyến tính

Cho mảng `A` có `n` phần tử và giá trị cần tìm `x`. Thuật toán trả về vị trí đầu tiên chứa `x`, hoặc `-1` nếu không có:

~~~text
LINEAR-SEARCH(A, x):
    i = 0
    while i < n:
        if A[i] == x:
            return i
        i = i + 1
    return -1
~~~

Chọn bất biến ở đầu mỗi lượt lặp:

\[
0\le i\le n
\quad\land\quad
\forall j,\ 0\le j<i \Rightarrow A[j]\ne x.
\]

Mệnh đề nói rằng mọi vị trí đứng trước `i` đều đã được kiểm tra và không chứa `x`.

**Khởi tạo:** trước lượt đầu, `i = 0`. Không có chỉ số nào thỏa \(0\le j<0\), nên mệnh đề về tiền tố đã kiểm tra đúng một cách hiển nhiên; đồng thời \(0\le i\le n\).

**Duy trì:** giả sử bất biến đúng và `i < n`. Nếu `A[i] == x`, chương trình trả về `i`; vì mọi vị trí trước `i` đều không chứa `x`, đây là vị trí đầu tiên. Nếu `A[i] != x`, chương trình tăng `i` lên 1. Khi đó mọi vị trí nhỏ hơn chỉ số mới đều đã được kiểm tra và khác `x`, nên bất biến được duy trì.

**Kết thúc:** nếu vòng lặp kết thúc bình thường, điều kiện `i < n` sai. Kết hợp với `i <= n` trong bất biến, ta có `i = n`. Mệnh đề về tiền tố cho biết mọi phần tử từ `0` đến `n - 1` đều khác `x`; do đó trả về `-1` là đúng.

**Tính dừng:** đại lượng biến thiên có thể chọn là `n - i`. Khi vòng lặp chạy, đại lượng này là số nguyên dương; mỗi lượt không trả về làm nó giảm 1. Vì vậy vòng lặp dừng hoặc trả kết quả sớm.

Cần chú ý rằng nhánh trả về sớm cũng phải được chứng minh đúng. Không thể chỉ chứng minh trường hợp vòng lặp chạy đến cuối mà bỏ qua đường đi trả về bên trong thân lặp.

## 7. Ví dụ nâng cao: bất biến của tìm kiếm nhị phân

Tìm kiếm nhị phân minh họa cách một bất biến có thể mô tả vùng ứng viên còn lại. Giả sử mảng `A` được sắp xếp không giảm và ta muốn tìm vị trí của `x`.

Dùng đoạn chỉ số nửa mở `[lo, hi)`, nghĩa là `lo` được tính còn `hi` không được tính:

~~~text
BINARY-SEARCH(A, x):
    lo = 0
    hi = length(A)
    while lo < hi:
        mid = floor((lo + hi) / 2)
        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    if lo < length(A) and A[lo] == x:
        return lo
    return -1
~~~

Một bất biến mạnh, phù hợp với mục tiêu tìm vị trí đầu tiên có giá trị không nhỏ hơn `x`, là:

- Mọi chỉ số `j < lo` đều có `A[j] < x`.
- Mọi chỉ số `j >= hi` đều có `A[j] >= x`.
- \(0\le lo\le hi\le n\).

**Khởi tạo:** `lo = 0`, `hi = n`. Hai miền đã biết ở hai phía đều rỗng, nên các mệnh đề về chúng đúng; các cận chỉ số cũng đúng.

**Duy trì:** giả sử `lo < hi`, chọn `mid` nằm trong đoạn `[lo, hi)`. Vì mảng đã sắp xếp:

- Nếu `A[mid] < x`, mọi phần tử ở chỉ số không lớn hơn `mid` cũng nhỏ hơn `x`. Có thể đặt `lo = mid + 1`, và miền bên trái mới vẫn thỏa bất biến.
- Nếu `A[mid] >= x`, mọi phần tử ở chỉ số không nhỏ hơn `mid` đều ít nhất bằng `x`. Có thể đặt `hi = mid`, và miền bên phải mới vẫn thỏa bất biến.

Trong cả hai trường hợp, khoảng `[lo, hi)` ngắn đi.

**Kết thúc:** khi `lo < hi` sai, ta có `lo = hi`. Kết hợp hai mệnh đề về hai phía, `lo` là vị trí đầu tiên mà từ đó các phần tử đều không nhỏ hơn `x`, nếu vị trí đó tồn tại. Kiểm tra `A[lo] == x` xác định xem có phần tử bằng `x` hay không. Nếu có, `lo` là vị trí đầu tiên; nếu không, `x` không xuất hiện.

**Tính dừng:** chọn độ dài khoảng `hi - lo` làm đại lượng biến thiên. Đây là số nguyên không âm và giảm nghiêm ngặt ở mỗi lượt lặp khi `lo < hi`. Vì thế vòng lặp dừng.

Ví dụ này cho thấy bất biến cần phản ánh đúng cấu trúc của thuật toán. Nếu chỉ ghi “`lo` và `hi` nằm trong mảng”, ta không thể chứng minh kết quả là vị trí đầu tiên hoặc chứng minh rằng không tồn tại `x`.

## 8. Bất biến trong các dạng vòng lặp khác

### 8.1. Vòng lặp `for`

Vòng lặp `for` thường có thể được chuyển thành vòng `while` tương đương để áp dụng cùng phương pháp chứng minh. Ví dụ:

~~~text
for i = 0 to n - 1:
    body(i)
~~~

có thể hiểu là khởi tạo `i`, kiểm tra điều kiện, thực hiện thân và cập nhật `i`. Bất biến thường được phát biểu tại đầu mỗi lần kiểm tra điều kiện. Cần xác định chính xác ngữ nghĩa cận trên của vòng lặp trong ngôn ngữ đang dùng: có ngôn ngữ lấy cận cuối, có cấu trúc loại trừ cận cuối.

### 8.2. Vòng lặp lồng nhau

Với vòng lặp lồng nhau, có thể chứng minh bất biến cho vòng trong dưới giả định trạng thái của vòng ngoài đã cố định. Sau đó chứng minh vòng trong hoàn thành đúng một phần công việc của vòng ngoài, rồi dùng bất biến của vòng ngoài để theo dõi tiến trình tổng thể.

Ví dụ, khi duyệt mọi cặp chỉ số `(i, j)` với `i < j`, bất biến của vòng ngoài có thể mô tả rằng mọi cặp thuộc các hàng trước `i` đã được xét. Bất biến của vòng trong mô tả những cặp đã xét trong hàng hiện tại. Việc tách hai mức giúp tránh một mệnh đề quá dài và khó kiểm tra.

### 8.3. Vòng lặp có nhiều nhánh

Nếu thân vòng lặp có nhiều nhánh điều kiện, phải chứng minh duy trì cho từng nhánh có thể xảy ra. Cấu trúc chứng minh thường là:

- Giả sử bất biến và điều kiện lặp đúng.
- Phân tích nhánh thứ nhất, chứng minh bất biến sau nhánh vẫn đúng.
- Phân tích nhánh thứ hai và các nhánh còn lại tương tự.
- Kết luận bất biến được duy trì trong mọi trường hợp.

Nếu một nhánh trả về hoặc phát sinh lỗi, cần chứng minh riêng hành vi đó phù hợp với đặc tả.

## 9. Các lỗi thường gặp khi chứng minh

### 9.1. Chọn mệnh đề đúng nhưng quá yếu

Mệnh đề “chỉ số `i` không âm” có thể đúng trong suốt vòng lặp, nhưng không cho biết phần tử nào đã được xử lý. Khi kết thúc, nó không đủ để suy ra kết quả. Hãy bổ sung quan hệ giữa `i` và phần dữ liệu đã hoàn thành.

### 9.2. Không nói rõ thời điểm bất biến được xét

Một mệnh đề có thể đúng ở cuối thân lặp nhưng chưa đúng ở đầu lượt đầu tiên. Nếu chuyển điểm kiểm tra mà không điều chỉnh bước khởi tạo và duy trì, chứng minh sẽ có khoảng trống. Luôn ghi rõ bất biến được xét ở đầu lượt, cuối lượt hay tại một điểm cụ thể.

### 9.3. Dùng điều kiện lặp thay cho bất biến

Điều kiện `i < n` chỉ nói vòng lặp còn được phép chạy. Nó không nói công việc nào đã hoàn thành. Điều kiện lặp và bất biến là hai mệnh đề khác nhau, dù có thể cùng xuất hiện trong suy luận.

### 9.4. Bỏ sót trường hợp biên

Cần kiểm tra `n = 0`, `n = 1`, mảng rỗng, phần tử ở đầu hoặc cuối, và trường hợp không tìm thấy. Một chứng minh chỉ đúng khi `n > 0` không thể tự động áp dụng cho `n = 0`.

### 9.5. Nhầm duy trì với tính dừng

Chứng minh bất biến được duy trì không có nghĩa vòng lặp sẽ dừng. Ví dụ, vòng lặp tăng biến vô hạn vẫn có thể duy trì mệnh đề `i >= 0`. Cần một đại lượng biến thiên hoặc lập luận khác để chứng minh tính dừng.

### 9.6. Chứng minh đường đi bình thường nhưng quên trả về sớm

Khi thân lặp có `return`, `break`, ngoại lệ hoặc nhiều nhánh thoát, mỗi đường thoát cần được đối chiếu với hậu điều kiện. Chỉ xét trường hợp điều kiện lặp trở thành sai là chưa đủ.

### 9.7. Không xét tràn số hoặc miền giá trị

Một phép cập nhật có thể đúng trên số nguyên toán học nhưng sai trên kiểu số có giới hạn. Khi chỉ số, tổng hoặc tích có thể vượt miền biểu diễn, cần đưa giới hạn kiểu dữ liệu vào tiền điều kiện hoặc chọn cách cài đặt an toàn.

## 10. Mẫu trình bày một chứng minh

Khi viết lời giải hoặc tài liệu kỹ thuật, có thể dùng cấu trúc sau:

**Đặc tả**

- Tiền điều kiện: ...
- Hậu điều kiện: ...

**Bất biến tại đầu mỗi lượt lặp**

\[
I:\quad \text{mệnh đề mô tả trạng thái và phần công việc đã hoàn thành.}
\]

**Khởi tạo:** Thay trạng thái ban đầu vào `I`; chứng minh `I` đúng.

**Duy trì:** Giả sử `I` đúng và điều kiện lặp đúng. Xét từng câu lệnh trong thân lặp; chứng minh trạng thái mới vẫn thỏa `I`.

**Kết thúc:** Khi vòng lặp dừng, điều kiện lặp sai. Kết hợp với `I` để suy ra hậu điều kiện.

**Tính dừng:** Chọn đại lượng biến thiên có giá trị trong tập được sắp thứ tự tốt; chứng minh nó giảm nghiêm ngặt sau mỗi lượt và không thể giảm vô hạn.

**Kết luận:** Thuật toán dừng và trả kết quả thỏa đặc tả với mọi đầu vào hợp lệ.

Mẫu này giúp người đọc kiểm tra được từng nghĩa vụ chứng minh. Nếu chỉ viết “rõ ràng vòng lặp đúng”, người đọc không thể biết bất biến nào được dùng, bước nào bảo toàn nó hoặc điều kiện dừng tạo ra kết quả như thế nào.

## 11. Bài tập tự kiểm tra

1. Với vòng lặp tăng `i` từ 0 đến `n`, bất biến nào có thể mô tả rằng đã xử lý đúng `i` phần tử đầu tiên?
2. Trong thuật toán tính tổng từ 1 đến `n`, vì sao bất biến cần liên hệ cả `s` và `i`?
3. Nếu một mệnh đề đúng trước lượt đầu và được duy trì sau mỗi lượt, điều đó có tự động chứng minh vòng lặp kết thúc không? Vì sao?
4. Với tìm kiếm tuyến tính, hãy phát biểu bất biến tại đầu lượt lặp và giải thích vì sao khi `i = n` có thể trả về `-1`.
5. Trong tìm kiếm nhị phân dùng đoạn nửa mở `[lo, hi)`, đại lượng biến thiên nào chứng minh vòng lặp dừng?
6. Nếu vòng lặp có hai nhánh cập nhật khác nhau, cần làm gì để chứng minh bất biến được duy trì?

**Đáp án gợi ý**

1. Có thể dùng mệnh đề `0 ≤ i ≤ n` và “mọi phần tử có chỉ số nhỏ hơn `i` đã được xử lý”.
2. `i` cho biết phần tử tiếp theo cần cộng; `s` phải bằng tổng các phần tử đã đi qua. Chỉ một trong hai biến không đủ mô tả tiến độ và giá trị kết quả.
3. Không. Điều đó chứng minh tính đúng đắn từng phần; vòng lặp vẫn có thể chạy vô hạn. Cần chứng minh tính dừng riêng.
4. Mọi phần tử ở vị trí nhỏ hơn `i` đều khác `x`, đồng thời `0 ≤ i ≤ n`. Khi `i = n`, toàn bộ mảng đã được kiểm tra và không có phần tử bằng `x`.
5. Độ dài khoảng `hi - lo`; nó là số nguyên không âm và giảm nghiêm ngặt ở mỗi lượt lặp.
6. Phân tích từng nhánh có thể xảy ra và chứng minh sau mỗi nhánh, trạng thái mới vẫn thỏa bất biến.

## 12. Ghi nhớ

Bất biến vòng lặp là cầu nối giữa trạng thái trung gian và kết quả cuối cùng. Một chứng minh tốt xác định rõ thời điểm bất biến được xét, chứng minh nó đúng lúc khởi tạo, được bảo toàn qua mọi lượt lặp và đủ mạnh để suy ra hậu điều kiện khi điều kiện lặp sai. Muốn chứng minh thuật toán luôn hoàn tất, cần bổ sung lập luận tính dừng, thường bằng một đại lượng biến thiên giảm nghiêm ngặt.

Khi phân tích thuật toán, hãy bắt đầu từ điều cần chứng minh ở đầu ra rồi truy ngược để tìm mệnh đề mô tả tiến trình. Cách làm này biến việc kiểm tra vòng lặp từ phỏng đoán thành một lập luận có thể kiểm tra từng bước.
