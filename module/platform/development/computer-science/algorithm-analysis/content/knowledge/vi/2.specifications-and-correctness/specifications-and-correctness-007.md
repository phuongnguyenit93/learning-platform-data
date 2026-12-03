# Điều kiện cơ sở và tiến triển về bài toán nhỏ hơn

Nhiều thuật toán giải một bài toán bằng cách gọi lại chính nó trên một hoặc nhiều bài toán con. Cách tiếp cận này chỉ đáng tin cậy khi có hai điều kiện: thuật toán xử lý đúng những trường hợp đơn giản nhất mà không cần gọi đệ quy, và mỗi lần gọi tiếp theo đều tiến gần hơn đến một trường hợp đơn giản như vậy. Hai ý tưởng đó lần lượt là **điều kiện cơ sở** (*base case*) và **sự tiến triển về bài toán nhỏ hơn** (*progress toward a smaller subproblem*).

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta cần đánh giá cả tính đúng đắn lẫn thời gian và bộ nhớ của thuật toán. Với thuật toán đệ quy, điều kiện cơ sở và tiến triển giúp chứng minh thuật toán trả về kết quả đúng và kết thúc; kích thước các bài toán con đồng thời là dữ liệu để lập hệ thức truy hồi và phân tích chi phí.

## 1. Cấu trúc của một thuật toán đệ quy

Một thuật toán đệ quy giải bài toán hiện tại bằng cách chia nó thành những trường hợp nhỏ hơn. Cấu trúc tổng quát thường có ba phần:

1. **Kiểm tra điều kiện cơ sở:** Nếu bài toán đã đủ đơn giản, trả lời trực tiếp.
2. **Thu nhỏ bài toán:** Tạo một hoặc nhiều bài toán con có kích thước nhỏ hơn.
3. **Kết hợp kết quả:** Gọi thuật toán trên các bài toán con rồi dùng kết quả nhận được để giải bài toán ban đầu.

Mã giả minh họa:

```text
SOLVE(P):
    if BASE_CASE(P):
        return DIRECT_ANSWER(P)

    P1, P2, ..., Pk = REDUCE(P)
    r1 = SOLVE(P1)
    r2 = SOLVE(P2)
    ...
    rk = SOLVE(Pk)
    return COMBINE(P, r1, r2, ..., rk)
```

`P` biểu diễn một trường hợp của bài toán. Một thuật toán cụ thể có thể chỉ tạo một bài toán con, tạo nhiều bài toán con hoặc xử lý một phần dữ liệu trước khi đệ quy. Dù cấu trúc nào được dùng, mỗi lời gọi phải có trường hợp dừng và phải tiến triển theo một tiêu chí có thể chứng minh.

Không phải mọi thuật toán đệ quy đều chia dữ liệu thành các phần có kích thước bằng nhau. Tìm kiếm nhị phân thường giữ lại một nửa phạm vi; thuật toán Euclid thay một cặp số bằng cặp số mới; duyệt cấu trúc cây chuyển từ một nút sang các cây con. Vì vậy, trước khi chứng minh, cần xác định rõ thế nào là “nhỏ hơn” đối với bài toán đang xét.

## 2. Điều kiện cơ sở

**Điều kiện cơ sở** mô tả những trường hợp mà thuật toán có thể giải trực tiếp mà không cần gọi lại chính nó. Đây là điểm kết thúc của một nhánh đệ quy.

Ví dụ:

- Tổng của dãy rỗng bằng `0`.
- Giai thừa của `0` bằng `1`.
- Một dãy có không hoặc một phần tử đã được sắp xếp.
- Trong tìm kiếm nhị phân trên đoạn nửa mở `[lo, hi)`, đoạn rỗng (`lo = hi`) không chứa phần tử cần tìm.
- Trong thuật toán Euclid, `gcd(a, 0) = a` với `a` không âm.

### 2.1. Cơ sở phải đúng theo đặc tả

Điều kiện cơ sở không chỉ là một điều kiện giúp chương trình dừng. Kết quả trả về tại đó phải thỏa mãn đặc tả của bài toán đối với chính đầu vào cơ sở.

Xét bài toán tính giai thừa trên số nguyên không âm:

\[
n! = \begin{cases}
1 & \text{khi } n=0,\\
n\cdot(n-1)! & \text{khi } n>0.
\end{cases}
\]

Khi `n = 0`, trả về `1` là đúng theo định nghĩa giai thừa. Nếu chọn trả về `0`, chương trình vẫn có thể dừng, nhưng không giải đúng bài toán. Do đó, phải kiểm tra cả hai điều: điều kiện cơ sở có được nhận diện hay không và câu trả lời cơ sở có đúng hay không.

### 2.2. Phải bao phủ mọi trường hợp nhỏ nhất có thể xảy ra

Một bài toán có thể có nhiều trường hợp cơ sở. Chẳng hạn, một thuật toán đệ quy xử lý cây cần xác định cách xử lý cây rỗng và nút lá; một thuật toán trên dãy có thể cần phân biệt dãy rỗng với dãy chỉ có một phần tử.

Nếu chỉ kiểm tra một trường hợp mà thuật toán vẫn có thể đi đến một trường hợp nhỏ khác chưa được xử lý, chương trình có thể gọi đệ quy mãi hoặc truy cập dữ liệu không hợp lệ. Ngược lại, điều kiện cơ sở quá rộng có thể trả kết quả trực tiếp cho một đầu vào chưa thực sự thỏa mãn yêu cầu.

Hãy đối chiếu điều kiện cơ sở với miền đầu vào và đặc tả đầu ra. Nếu bài toán cho phép đầu vào rỗng, cần nói rõ kết quả của trường hợp đó. Nếu bài toán cấm đầu vào rỗng, điều kiện hợp lệ phải được kiểm tra hoặc được bảo đảm bởi bên gọi.

## 3. Tiến triển về bài toán nhỏ hơn

Sau khi loại trừ trường hợp cơ sở, thuật toán phải biến bài toán hiện tại thành bài toán con gần cơ sở hơn. Để chứng minh điều đó, ta thường định nghĩa một **thước đo tiến triển** (*progress measure*) hay **hàm biến thiên** (*variant*).

Gọi `μ(P)` là số đo của trường hợp bài toán `P`. Thước đo cần thỏa mãn:

- Có giá trị trong một tập được sắp thứ tự tốt, thường là các số nguyên không âm `0, 1, 2, ...`.
- Có giá trị dương hoặc lớn hơn ngưỡng cơ sở khi bài toán chưa thuộc trường hợp cơ sở.
- Mỗi lời gọi đệ quy tạo ra một bài toán con có thước đo nhỏ hơn nghiêm ngặt.

Với thước đo là số nguyên không âm, điều kiện tiến triển có dạng:

\[
\mu(P_i) < \mu(P), \qquad \mu(P)\in\mathbb{N}_0.
\]

Nếu mọi nhánh đệ quy đều làm giảm một thước đo như vậy, không thể có một nhánh gọi đệ quy vô hạn: một dãy số nguyên không âm không thể giảm nghiêm ngặt mãi mãi. Vì vậy, mỗi nhánh cuối cùng phải đi đến một trường hợp cơ sở, miễn là mỗi bước chỉ sinh ra hữu hạn lời gọi con.

### 3.1. Vì sao “nhỏ hơn” phải được định nghĩa rõ?

Không phải lúc nào cũng có thể dùng một biến đếm đơn giản. Một số ví dụ về thước đo:

| Bài toán | Thước đo phù hợp | Tiến triển |
|---|---|---|
| Xử lý một đoạn mảng | Độ dài đoạn | Đoạn con ngắn hơn đoạn hiện tại |
| Tìm kiếm nhị phân | `hi - lo` | Độ dài phạm vi tìm kiếm giảm ít nhất một nửa |
| Giai thừa | `n` | Chuyển từ `n` sang `n - 1` |
| Euclid | Số thứ hai `b` | Chuyển từ `b` sang `a mod b`, nhỏ hơn `b` khi `b > 0` |
| Duyệt cây | Số nút trong cây con | Mỗi cây con thực sự có ít nút hơn cây ban đầu |

Một phép biến đổi có thể làm một tham số tăng nhưng vẫn tiến triển nếu thước đo tổng thể giảm. Khi có nhiều tham số, đôi khi cần dùng thứ tự từ điển hoặc một hàm kết hợp chúng. Ví dụ, có thể so sánh cặp `(a, b)` theo thứ tự từ điển: thành phần thứ nhất quyết định trước; nếu bằng nhau mới xét thành phần thứ hai. Cách dùng này phải được định nghĩa chính xác và chứng minh rằng không có chuỗi giảm vô hạn.

### 3.2. Giảm nghiêm ngặt nhưng chưa chắc đã đủ

Chỉ nói “mỗi lần gọi làm tham số giảm” là chưa đủ. Miền giá trị của thước đo phải ngăn được việc giảm vô hạn.

Ví dụ, nếu `n` là số nguyên bất kỳ và lời gọi đệ quy chuyển từ `n` sang `n - 1`, giá trị luôn giảm nhưng có thể đi qua `5, 4, 3, 2, 1, 0, -1, -2, ...` mà không gặp cơ sở `n = 0` khi bắt đầu từ một số âm. Nếu đặc tả yêu cầu `n ≥ 0`, miền số nguyên không âm cùng điều kiện cơ sở sẽ loại bỏ vấn đề này. Một cách khác là quy định rõ hành vi với `n < 0`.

Khái niệm tổng quát đứng sau lập luận này là **quan hệ có thứ tự tốt** (*well-founded order*): không tồn tại một chuỗi vô hạn mà mỗi phần tử đứng sau nhỏ hơn phần tử đứng trước. Số nguyên không âm với thứ tự thông thường là một ví dụ. Trong chứng minh thuật toán, ta thường chọn một thước đo dễ hiểu để đưa bài toán về tập có thứ tự tốt.

## 4. Cơ sở và bước đệ quy trong chứng minh tính đúng đắn

Ta có thể chứng minh thuật toán đệ quy đúng bằng quy nạp toán học trên thước đo kích thước bài toán. Lập luận gồm hai phần tương ứng với cấu trúc của thuật toán.

**Bước cơ sở:** Chứng minh kết quả mà thuật toán trả về là đúng với mọi trường hợp cơ sở.

**Bước quy nạp:** Giả sử thuật toán trả lời đúng cho những bài toán con nhỏ hơn mà nó gọi. Dựa trên giả thiết đó, chứng minh thao tác kết hợp tạo ra kết quả đúng cho bài toán hiện tại.

Nếu thước đo là số nguyên không âm và mỗi bài toán con có thước đo nhỏ hơn, quy nạp mạnh (*strong induction*) thường phù hợp. Ta giả sử tính đúng đã được chứng minh cho mọi kích thước nhỏ hơn `n`, vì một lời gọi có thể giảm kích thước nhiều hơn một đơn vị.

Có thể diễn đạt khuôn mẫu chứng minh như sau:

1. Gọi `P(n)` là mệnh đề “thuật toán trả kết quả đúng cho mọi đầu vào hợp lệ có kích thước `n`”.
2. Chứng minh `P(n)` đúng với các kích thước thuộc trường hợp cơ sở.
3. Với kích thước `n` ngoài cơ sở, giả sử `P(k)` đúng với mọi `k < n`.
4. Chứng minh từng lời gọi đệ quy có đầu vào hợp lệ và kích thước nhỏ hơn `n`.
5. Dùng giả thiết quy nạp để kết luận các kết quả con đúng, rồi chứng minh bước kết hợp tạo ra kết quả đúng cho kích thước `n`.

Lưu ý rằng giả thiết quy nạp chỉ áp dụng cho bài toán con thỏa mãn điều kiện đầu vào của đặc tả. Nếu bước thu nhỏ tạo ra dữ liệu không hợp lệ, ta không thể viện dẫn giả thiết quy nạp để kết luận kết quả con đúng.

## 5. Chứng minh thuật toán kết thúc

Tính đúng đắn của kết quả và tính kết thúc là hai nghĩa vụ chứng minh khác nhau. Một thuật toán có thể tính toán các giá trị trung gian theo quy tắc đúng nhưng không bao giờ trả về kết quả.

Để chứng minh kết thúc, hãy chọn một thước đo `μ` và xác nhận:

1. `μ` luôn thuộc một tập có thứ tự tốt, chẳng hạn số nguyên không âm.
2. Khi chưa ở trường hợp cơ sở, thuật toán thực hiện một số hữu hạn thao tác trước khi gọi đệ quy.
3. Mỗi lời gọi con có thước đo nhỏ hơn nghiêm ngặt.
4. Mỗi bước chỉ tạo ra hữu hạn lời gọi con.

Khi đó, không có nhánh đệ quy vô hạn. Nếu mỗi nhánh kết thúc và thuật toán chỉ chờ một số hữu hạn lời gọi con, lời gọi hiện tại cũng kết thúc.

Trong thuật toán có vòng lặp bên trong mỗi lời gọi đệ quy, còn phải chứng minh vòng lặp đó kết thúc. Chứng minh thước đo của lời gọi đệ quy giảm không tự động chứng minh một vòng lặp nội bộ không bị lặp vô hạn.

## 6. Các ví dụ

### 6.1. Tính giai thừa

Đặc tả: đầu vào là số nguyên `n ≥ 0`; đầu ra là `n!`.

```python
def factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
```

- **Cơ sở:** Khi `n = 0`, hàm trả về `1`, đúng theo định nghĩa `0! = 1`.
- **Bài toán con:** Khi `n > 0`, hàm tính `(n - 1)!` rồi nhân với `n`.
- **Tiến triển:** Chọn `μ(n) = n`. Vì `n > 0`, ta có `0 ≤ n - 1 < n`.
- **Tính đúng:** Giả sử lời gọi với `n - 1` trả về `(n - 1)!`; phép nhân với `n` tạo ra `n!`.
- **Kết thúc:** `n` là số nguyên không âm và giảm một đơn vị sau mỗi lần gọi, nên cuối cùng đạt `0`.

Ví dụ này cho thấy một điều kiện đầu vào như `n ≥ 0` có vai trò trong cả đặc tả lẫn chứng minh kết thúc. Nếu cho phép `n` âm mà không định nghĩa thêm trường hợp xử lý, hàm trên không có bảo đảm dừng.

### 6.2. Tìm kiếm nhị phân

Giả sử mảng `A` đã được sắp xếp không giảm. Ta tìm giá trị `x` trong phạm vi nửa mở `[lo, hi)`, nghĩa là các chỉ số từ `lo` đến `hi - 1`.

```python
def binary_search(A, x):
    lo, hi = 0, len(A)

    while lo < hi:
        mid = (lo + hi) // 2
        if A[mid] < x:
            lo = mid + 1
        elif A[mid] > x:
            hi = mid
        else:
            return mid

    return -1
```

Đây là phiên bản lặp, nhưng cách phân tích phạm vi nhỏ dần cũng minh họa trực tiếp ý tưởng tiến triển. Nếu viết theo đệ quy, lời gọi tiếp theo sẽ xử lý `[mid + 1, hi)` hoặc `[lo, mid)`.

- **Cơ sở:** Khi `lo = hi`, phạm vi rỗng nên không còn phần tử nào để kiểm tra; trả về `-1`.
- **Bất biến:** Nếu `x` có trong mảng, một vị trí chứa `x` vẫn nằm trong phạm vi đang xét.
- **Tiến triển:** Thước đo là `hi - lo`. Mỗi nhánh cập nhật làm phạm vi ngắn hơn; với cách chọn `mid` ở trên, độ dài mới nhỏ hơn độ dài cũ khi `lo < hi`.
- **Tính đúng:** Khi tìm thấy `A[mid] = x`, trả về một chỉ số hợp lệ. Nếu phạm vi trở thành rỗng, bất biến cho biết không còn vị trí nào chứa `x` trong mảng.
- **Kết thúc:** Độ dài phạm vi là số nguyên không âm và giảm nghiêm ngặt ở mỗi vòng lặp.

Ví dụ này nhấn mạnh rằng tiến triển cần được xét cùng bất biến. Thu hẹp phạm vi một cách tùy tiện có thể làm thuật toán dừng nhưng loại bỏ mất vị trí chứa đáp án.

### 6.3. Thuật toán Euclid tìm ước chung lớn nhất

Với hai số nguyên không âm `a` và `b`, thuật toán Euclid dùng tính chất:

\[
\gcd(a,b)=\gcd(b, a\bmod b),\quad b>0.
\]

Trường hợp cơ sở là `gcd(a, 0) = a`.

```python
def gcd(a, b):
    if b == 0:
        return a
    return gcd(b, a % b)
```

- **Cơ sở:** Khi `b = 0`, trả về `a`, đúng theo định nghĩa ước chung lớn nhất với số `0`.
- **Bước thu nhỏ:** Thay cặp `(a, b)` bằng `(b, a mod b)`. Tính chất của phép chia có dư bảo đảm ước chung của hai cặp là như nhau.
- **Tiến triển:** Chọn `μ(a, b) = b`. Khi `b > 0`, số dư thỏa mãn `0 ≤ a mod b < b`, nên thước đo giảm.
- **Kết thúc:** `b` là số nguyên không âm và giảm nghiêm ngặt cho đến `0`.

Ở đây, tham số `a` có thể không giảm, nhưng thước đo `b` vẫn giảm. Điều đó cho thấy không nhất thiết mọi tham số đều phải nhỏ đi; điều cần chứng minh là thước đo đã chọn phản ánh đúng tiến triển của toàn bộ trạng thái.

### 6.4. Merge sort

Merge sort sắp xếp một dãy bằng cách chia dãy thành hai nửa, sắp xếp từng nửa rồi trộn hai nửa đã sắp xếp.

- **Cơ sở:** Dãy có không hoặc một phần tử đã được sắp xếp.
- **Bài toán con:** Với dãy có `n > 1` phần tử, chia thành hai dãy có kích thước lần lượt là `⌊n/2⌋` và `⌈n/2⌉`.
- **Tiến triển:** Cả hai kích thước đều nhỏ hơn `n` khi `n > 1`.
- **Tính đúng:** Theo giả thiết quy nạp, hai nửa sau khi gọi đệ quy đều đã sắp xếp. Thao tác trộn chọn phần tử nhỏ hơn ở đầu hai nửa, do đó tạo ra một dãy có thứ tự và chứa đúng các phần tử ban đầu.
- **Kết thúc:** Kích thước mỗi bài toán con là số nguyên không âm nhỏ hơn `n`, nên các nhánh cuối cùng đạt kích thước `0` hoặc `1`.

Kích thước bài toán con còn dẫn đến hệ thức truy hồi thời gian:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n),
\]

với `T(0)` và `T(1)` là các chi phí cơ sở. Khi `n` là lũy thừa của `2`, ta thường viết gọn `T(n)=2T(n/2)+\Theta(n)`, cho kết quả `T(n)=\Theta(n\log n)`. Như vậy, việc mô tả chính xác các bài toán con vừa phục vụ chứng minh kết thúc và tính đúng, vừa là nền tảng để phân tích thời gian.

## 7. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm tra |
|---|---|---|
| Thiếu trường hợp cơ sở | Đệ quy có thể không dừng | Xác định mọi dạng đầu vào nhỏ nhất có thể đạt tới |
| Cơ sở trả kết quả sai | Thuật toán dừng nhưng sai | Đối chiếu kết quả cơ sở với đặc tả |
| Cơ sở không thể đạt tới | Một nhánh có thể gọi mãi | Theo dõi thước đo qua từng lời gọi |
| Bài toán con không nhỏ hơn | Không chứng minh được kết thúc | So sánh thước đo trước và sau mỗi lời gọi |
| Thước đo không có cận dưới phù hợp | Có thể giảm vô hạn | Dùng tập có thứ tự tốt, thường là số nguyên không âm |
| Giảm kích thước nhưng mất đáp án | Kết thúc nhưng không đúng | Duy trì bất biến hoặc chứng minh bước kết hợp |
| Chỉ chứng minh kết thúc | Chưa chứng minh kết quả đúng | Thực hiện riêng bước cơ sở và bước quy nạp |
| Chỉ chứng minh tính đúng từng phần | Có thể bỏ sót vòng lặp vô hạn | Chứng minh thêm tính kết thúc |

Một lỗi tinh vi là dùng kích thước đầu vào ban đầu làm thước đo trong khi lời gọi thực tế có thể không giảm kích thước đó. Ví dụ, một hàm có thể gọi lại chính nó với cùng một đoạn do tính sai chỉ số `mid`, hoặc tạo ra đoạn rỗng rồi lại chuyển về đoạn ban đầu. Hãy viết rõ phạm vi của từng lời gọi và tính độ dài của nó bằng đại số, thay vì chỉ dựa vào trực giác rằng dữ liệu “có vẻ nhỏ hơn”.

## 8. Liên hệ với phân tích độ phức tạp

Sau khi xác định các bài toán con, ta có thể mô tả thời gian chạy bằng hệ thức truy hồi. Hệ thức này phản ánh:

- Số lượng lời gọi đệ quy được tạo ra.
- Kích thước của từng bài toán con.
- Chi phí thực hiện ngoài các lời gọi đệ quy, như chia dữ liệu, kiểm tra điều kiện hoặc kết hợp kết quả.

Ví dụ, nếu một thuật toán tạo hai bài toán con có kích thước gần `n/2` và tốn `Θ(n)` để kết hợp kết quả, ta có dạng `T(n)=2T(n/2)+Θ(n)`. Nếu thuật toán chỉ tạo một bài toán con có kích thước `n-1` và làm `Θ(1)` thao tác khác, ta có dạng `T(n)=T(n-1)+Θ(1)`.

Độ sâu đệ quy cũng ảnh hưởng đến bộ nhớ ngăn xếp. Một thuật toán giảm kích thước một đơn vị ở mỗi lần gọi có thể có độ sâu `Θ(n)`. Thuật toán giảm một nửa kích thước ở mỗi lần gọi thường có độ sâu `Θ(log n)`. Tuy nhiên, số lời gọi trong toàn bộ cây đệ quy và độ sâu của cây là hai đại lượng khác nhau: merge sort có nhiều lời gọi tổng cộng nhưng độ sâu chỉ `Θ(log n)`.

Với thuật toán đệ quy trên dữ liệu lớn, ngoài số phép toán còn cần xét giới hạn ngăn xếp, chi phí cấp phát cấu trúc phụ và cách lưu trữ các bài toán con. Phân tích hệ thức truy hồi cho thời gian cần đi cùng phân tích độ sâu và bộ nhớ phụ để có đánh giá đầy đủ.

## 9. Quy trình kiểm tra một thuật toán đệ quy

Khi đọc hoặc thiết kế một thuật toán đệ quy, hãy lần lượt trả lời các câu hỏi:

1. Đặc tả yêu cầu gì về đầu vào và đầu ra?
2. Những trường hợp nào được giải trực tiếp? Kết quả tại mỗi trường hợp cơ sở có đúng không?
3. Với đầu vào ngoài cơ sở, thuật toán tạo ra chính xác những bài toán con nào?
4. Mỗi bài toán con có thỏa mãn tiền điều kiện của bài toán gốc không?
5. Thước đo nào thể hiện tiến triển? Nó có thuộc một tập có thứ tự tốt không?
6. Có thể chứng minh thước đo giảm nghiêm ngặt ở mọi lời gọi không?
7. Giả thiết quy nạp nào đủ để chứng minh bước kết hợp tạo ra kết quả đúng?
8. Mỗi lời gọi có thực hiện hữu hạn thao tác và tạo hữu hạn lời gọi con không?
9. Hệ thức truy hồi, độ sâu đệ quy và bộ nhớ ngăn xếp là bao nhiêu?

Khi câu trả lời cho các câu hỏi này rõ ràng, ta có cơ sở để chứng minh tính đúng đắn toàn phần: thuật toán trả về kết quả thỏa mãn đặc tả trên mọi đầu vào hợp lệ và luôn kết thúc. Đồng thời, cấu trúc các bài toán con cung cấp dữ liệu cần thiết để phân tích thời gian và bộ nhớ.

## 10. Kết luận

Điều kiện cơ sở xác định nơi một nhánh đệ quy kết thúc và phải trả về kết quả đúng theo đặc tả. Thước đo tiến triển chứng minh rằng mỗi lời gọi đi đến một trường hợp nhỏ hơn trong một tập có thứ tự tốt, nhờ đó loại trừ chuỗi đệ quy vô hạn. Kết hợp bước cơ sở với bước quy nạp giúp chứng minh tính đúng; kết hợp thước đo giảm với tính hữu hạn của từng bước giúp chứng minh kết thúc.

Kích thước và số lượng bài toán con còn quyết định hệ thức truy hồi, độ sâu đệ quy và chi phí bộ nhớ. Vì thế, khi phân tích một thuật toán đệ quy, hãy xác định cơ sở, mô tả chính xác phép thu nhỏ và chứng minh thước đo giảm trước khi kết luận thuật toán đúng và hiệu quả.
