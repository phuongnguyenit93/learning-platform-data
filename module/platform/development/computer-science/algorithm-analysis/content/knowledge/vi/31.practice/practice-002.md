# Viết hàm chi phí trước khi rút gọn bằng ký hiệu tiệm cận

Một lỗi phổ biến khi phân tích thuật toán là nhìn vào mã rồi kết luận ngay `O(n)`, `O(n²)` hoặc `O(log n)` mà chưa xác định rõ thao tác nào đang được đếm. Cách làm chắc chắn hơn là xây dựng **hàm chi phí** từ mã giả hoặc cấu trúc thuật toán trước, sau đó mới rút gọn hàm bằng ký hiệu tiệm cận.

Hàm chi phí giữ lại các hạng cần thiết để giải thích thuật toán thực hiện bao nhiêu công việc theo kích thước đầu vào. Nó cũng làm lộ các giả định: vòng lặp chạy bao nhiêu lần, nhánh nào được xét, thao tác thư viện có giá bao nhiêu, các tham số có quan hệ gì và đang phân tích worst-case hay expected-case.

Bài học này đưa ra quy trình từ mô hình chi phí đến hàm `T`, thực hành đếm vòng lặp độc lập và phụ thuộc, xử lý điều kiện, đệ quy, cấu trúc dữ liệu và API thư viện, rồi mới kết luận `O`, `Ω` hoặc `Θ`. Ta cũng tách riêng thời gian, bộ nhớ và I/O để tránh gộp các loại chi phí khác nhau.

## 1. Bắt đầu bằng mô hình chi phí

Trước khi đếm, hãy xác định đơn vị công việc đang dùng. Một mô hình đơn giản có thể xem các thao tác sau có chi phí hằng số:

- Gán hoặc đọc một biến có kích thước từ máy.
- Cộng, trừ hoặc so sánh hai số nguyên có độ rộng cố định.
- Truy cập một phần tử mảng bằng chỉ số.
- Kiểm tra một điều kiện có chi phí hằng số.

Đây là cách đếm trong RAM model với giả định từ máy có độ rộng cố định. Nếu một phép toán xử lý số nguyên rất lớn, chuỗi dài, bản ghi lớn hoặc dữ liệu ngoài RAM, chi phí của nó có thể phụ thuộc kích thước dữ liệu và cần được phân tích riêng.

Một hàm chi phí có thể đếm:

\[
T(n)=\text{số thao tác cơ bản trên đầu vào kích thước }n.
\]

Với đầu vào có nhiều tham số, dùng:

\[
T(n,m,U,\ldots).
\]

Không nên gộp các tham số thành một `n` trước khi biết quan hệ giữa chúng.

## 2. Quy trình từ mã đến hàm T

Một quy trình thực hành gồm các bước:

1. Xác định đầu vào và các tham số kích thước.
2. Chọn thao tác cơ bản cần đếm, chẳng hạn phép so sánh hoặc lần truy cập mảng.
3. Xác định số lần mỗi câu lệnh được thực hiện.
4. Cộng chi phí của các phần tuần tự.
5. Với vòng lặp lồng nhau, viết tổng theo cận vòng lặp thực tế.
6. Với điều kiện, phân biệt nhánh tốt nhất, xấu nhất hoặc kỳ vọng.
7. Với lời gọi đệ quy, lập truy hồi từ các bài toán con.
8. Thay chi phí của thao tác thư viện bằng cận đã biết hoặc hợp đồng API.
9. Viết hàm chi phí chưa rút gọn.
10. Rút gọn các hạng và nêu loại cận cùng giả định.

Việc viết hàm trước giúp phát hiện các tham số bị bỏ quên và tránh suy luận chỉ từ hình dạng cú pháp.

## 3. Đếm một vòng lặp đơn

Xét:

```text
for i = 1 to n:
    doConstantWork()
```

Giả sử thân vòng lặp thực hiện `c` thao tác cơ bản mỗi lần. Thân được thực hiện đúng `n` lần:

\[
T(n)=cn.
\]

Nếu tính thêm khởi tạo, kiểm tra điều kiện và cập nhật biến lặp, ta có thể viết chi tiết hơn:

\[
T(n)=c_{init}+c_{body}n+c_{update}n+c_{test}(n+1),
\]

trong đó các hạng biểu diễn khởi tạo, công việc thân vòng lặp, cập nhật và kiểm tra điều kiện. Gộp hằng số:

\[
T(n)=\alpha n+\beta.
\]

Nếu `α>0`, hàm này có bậc `Θ(n)`. Cận `O(n)` mô tả tốc độ tăng; nó không phải số thao tác chính xác.

## 4. Vòng lặp tăng theo cấp số nhân

Xét:

```text
i = 1
while i < n:
    doConstantWork()
    i = 2 * i
```

Sau `t` vòng, `i=2^t`. Vòng lặp dừng khi:

\[
2^t\ge n.
\]

Số vòng xấp xỉ:

\[
t=\lceil\log_2 n\rceil.
\]

Do đó:

\[
T(n)=a+b\lceil\log_2 n\rceil
=\Theta(\log n).
\]

Nếu `i` được nhân với hằng số `q>1`, số vòng là `Θ(log_q n)`. Vì cơ số logarit chỉ khác nhau một hằng số nhân, ta có `Θ(log n)`.

## 5. Hai vòng lặp tuần tự

Xét:

```text
for i = 1 to n:
    workA()

for j = 1 to m:
    workB()
```

Hai vòng không lồng nhau. Nếu mỗi thân có chi phí hằng số:

\[
T(n,m)=a n+b m+c.
\]

Giữ nguyên:

\[
\boxed{T(n,m)=\Theta(n+m)}
\]

khi cả hai phần đều có chi phí tuyến tính với hệ số dương.

Chỉ khi có quan hệ như `m=O(n)` mới có thể rút gọn thành `O(n)`. Nếu `m` độc lập và có thể lớn hơn nhiều `n`, viết `O(n)` sẽ bỏ mất chi phí của vòng thứ hai.

## 6. Hai vòng lặp lồng nhau với cận độc lập

Xét:

```text
for i = 1 to n:
    for j = 1 to m:
        compare(A[i], B[j])
```

Vòng trong chạy `m` lần cho mỗi trong `n` giá trị của `i`, nên số phép so sánh là:

\[
T(n,m)=nm.
\]

Nếu `m=n`, ta thu được `Θ(n²)`. Nếu `m` nhỏ hơn nhiều `n`, giữ dạng `Θ(nm)` phản ánh đúng hơn.

Không phải cứ thấy hai vòng lặp lồng nhau là luôn `Θ(n²)`. Cận của mỗi vòng có thể khác nhau và cần được giữ riêng.

## 7. Vòng lặp lồng nhau với cận phụ thuộc

Xét:

```text
for i = 1 to n:
    for j = 1 to i:
        doConstantWork()
```

Vòng trong chạy `i` lần ở lượt ngoài thứ `i`. Tổng số lần thực hiện thân là:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}i\\
&=1+2+\cdots+n\\
&=\frac{n(n+1)}2.
\end{aligned}
\]

Khai triển:

\[
T(n)=\frac12n^2+\frac12n.
\]

Vì hạng bậc hai chi phối:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Đây là ví dụ cho thấy cần viết tổng theo cận thực tế của vòng trong thay vì nhân máy móc `n×n`.

## 8. Ví dụ đếm chính xác số phép so sánh

Xét thuật toán đếm số cặp `(i,j)` với `i<j` và `A[i]<A[j]`:

```text
countPairs(A):
    count = 0
    for i = 0 to n - 1:
        for j = i + 1 to n - 1:
            if A[i] < A[j]:
                count = count + 1
    return count
```

Số lần kiểm tra điều kiện `A[i]<A[j]` không phụ thuộc giá trị phần tử vì chương trình không dừng sớm sau khi tìm thấy một cặp. Với mỗi `i`, vòng trong có `n-i-1` lần. Tổng số phép so sánh:

\[
\begin{aligned}
C(n)
&=\sum_{i=0}^{n-1}(n-i-1)\\
&=(n-1)+(n-2)+\cdots+1+0\\
&=\frac{n(n-1)}2.
\end{aligned}
\]

Số lần tăng `count` phụ thuộc dữ liệu. Trong trường hợp mọi cặp đều thỏa điều kiện, số lần tăng là `n(n-1)/2`; trong trường hợp không cặp nào thỏa điều kiện, số lần tăng bằng `0`. Nhưng số phép so sánh vẫn cố định ở mọi đầu vào có cùng `n`.

Vì vậy, nếu lấy phép so sánh làm đơn vị chi phí:

\[
T(n)=\Theta(n^2)
\]

trong mọi đầu vào có cùng `n`.

## 9. Điều kiện và nhánh rẽ

Xét:

```text
if condition:
    branchA()
else:
    branchB()
```

Nếu điều kiện tốn `c₀`, nhánh A tốn `T_A(n)` và nhánh B tốn `T_B(n)`, thì:

\[
T_{worst}(n)=c_0+\max(T_A(n),T_B(n)),
\]

và:

\[
T_{best}(n)=c_0+\min(T_A(n),T_B(n)).
\]

Nếu nhánh A xảy ra với xác suất `p` theo một phân phối đầu vào đã xác định, chi phí kỳ vọng là:

\[
\mathbb E[T(n)]
=c_0+pT_A(n)+(1-p)T_B(n).
\]

Không được dùng công thức kỳ vọng nếu chưa nêu nguồn xác suất hoặc phân phối làm cho `p` có ý nghĩa.

## 10. Vòng lặp có điều kiện dừng sớm

Xét tìm kiếm tuyến tính:

```text
linearSearch(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
```

Số phép so sánh phụ thuộc vị trí của `x`:

- Best-case: `x` ở đầu, một phép so sánh, `Θ(1)`.
- Worst-case: `x` ở cuối hoặc không tồn tại, `n` phép so sánh, `Θ(n)`.
- Average-case: cần phân phối vị trí hoặc xác suất khóa không tồn tại.

Nếu `x` chắc chắn xuất hiện và vị trí đồng đều trong `n` vị trí, số phép so sánh kỳ vọng là:

\[
\mathbb E[C(n)]
=\frac1n\sum_{i=1}^{n}i
=\frac{n+1}{2}
=\Theta(n).
\]

Nếu xác suất không xuất hiện là `q`, kỳ vọng còn phải cộng trường hợp tìm thất bại với `n` phép so sánh. Average-case luôn gắn với một phân phối cụ thể.

## 11. Vòng lặp lồng nhau không nhất thiết có tích số vòng

Một số vòng lặp có quan hệ giữa biến ngoài và biến trong, hoặc biến trong không khởi động lại từ đầu.

Ví dụ:

```text
j = 1
for i = 1 to n:
    while j <= n:
        j = j + 1
```

Vòng `while` chỉ tăng `j` từ `1` đến `n` một lần trong toàn bộ chương trình. Tổng số lần thân `while` chạy là `n`, không phải `n` lần cho mỗi lượt của vòng `for`.

Do đó:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

Muốn đếm đúng, hãy theo dõi biến điều khiển qua toàn bộ chương trình, không chỉ nhìn số tầng lặp.

## 12. Hàm chi phí của lời gọi thư viện

Một lời gọi hàm không mặc nhiên có chi phí `O(1)`. Cần thay nó bằng cận của thao tác mà API thực hiện.

Ví dụ:

| Thao tác | Chi phí thường dùng | Giả định cần nêu |
| --- | --- | --- |
| Truy cập phần tử mảng theo chỉ số | `O(1)` | Mảng liên tiếp, RAM model |
| Tìm kiếm tuyến tính trong danh sách | `O(n)` | Không có chỉ mục phụ |
| Binary search | `O(log n)` | Dữ liệu đã sắp xếp và truy cập ngẫu nhiên `O(1)` |
| Heap insert / extract-min | `O(log n)` | Heap nhị phân |
| Hash lookup | Expected `O(1)` | Hàm băm và phân bố khóa phù hợp; chi phí hash khóa được tính riêng |
| Append mảng động | Amortized `O(1)` | Dung lượng tăng hình học; một lần resize vẫn có thể `O(n)` |
| Sort | Thường `O(n log n)` | Phụ thuộc API, comparator và bảo đảm của thư viện |

Nếu API nhận chuỗi dài `L`, phép so sánh hoặc tính hash có thể tốn `O(L)`. Khi đó, không thể coi thao tác này là `O(1)` chỉ vì nó nằm trong một lời gọi hàm.

## 13. Tính chi phí của nhiều lời gọi API

Giả sử:

```text
for each query q in Q:
    result = hashMap.lookup(q)
    output(result)
```

Nếu có `m` truy vấn và mỗi lookup có expected cost `O(1)` theo mô hình băm đã nêu, tổng chi phí kỳ vọng của phần lookup là `O(m)`. Nếu khóa có độ dài tối đa `L` và phải tính hash từ đầu mỗi lần, có thể cần:

\[
T(m,L)=O(mL)
\]

cho phần hash, cộng chi phí xử lý bucket.

Nếu bảng băm thỉnh thoảng resize, có thể cần phân tích amortized trên toàn chuỗi thao tác. Khi đó, không nhân worst-case `O(n)` của một lần resize với số lần append; phải dùng cận tổng đã chứng minh.

## 14. Đệ quy: viết truy hồi trước khi giải

Với thuật toán đệ quy, xác định:

- Số bài toán con.
- Kích thước mỗi bài toán con.
- Công việc ngoài các lời gọi đệ quy.
- Điều kiện cơ sở.

Ví dụ merge sort chia mảng thành hai nửa, sắp xếp đệ quy rồi trộn trong `Θ(n)`:

\[
T(n)=2T(n/2)+cn,
\qquad T(1)=d.
\]

Ở bước này, mục tiêu là viết truy hồi chính xác theo cấu trúc thuật toán. Sau đó mới dùng cây đệ quy, định lý Master hoặc phép thế để giải.

Nếu hai bài toán con không bằng nhau, chẳng hạn kích thước `n/3` và `2n/3`, phải giữ đúng các kích thước đó:

\[
T(n)=T(n/3)+T(2n/3)+cn.
\]

Không thay mọi bài toán chia để trị bằng `2T(n/2)`.

## 15. Cộng chi phí qua các thành phần

Nếu chương trình thực hiện tuần tự các phần A, B, C, tổng chi phí là:

\[
T(n)=T_A(n)+T_B(n)+T_C(n).
\]

Ví dụ:

- Đọc dữ liệu: `Θ(n)`.
- Sắp xếp: `Θ(n log n)`.
- Quét kết quả: `Θ(n)`.

Tổng:

\[
T(n)=a n+b n\log n+c n+d.
\]

Nếu `b>0`, hạng `n log n` chi phối và `T(n)=Θ(n log n)`. Tuy nhiên, vẫn nên giữ các hạng trước khi rút gọn để thấy phần nào tạo chi phí và để so sánh với một triển khai khác.

## 16. Rút gọn bằng O, Ω và Θ

Giả sử đã đếm được:

\[
T(n)=4n^2+7n+12.
\]

Khi `n` đủ lớn, hạng `n²` chi phối:

\[
T(n)\in\Theta(n^2).
\]

Do đó cũng đúng rằng `T(n)∈O(n²)` và `T(n)∈Ω(n²)`. Nhưng hai cận riêng lẻ không có cùng ý nghĩa:

- `O(n²)`: cận trên theo bậc.
- `Ω(n²)`: cận dưới theo bậc.
- `Θ(n²)`: hai phía cùng bậc.

Nếu chỉ chứng minh được `T(n)≤cn²`, ta chỉ có cận `O(n²)`, chưa đủ để kết luận `Θ(n²)`. Cần thêm cận dưới.

## 17. Best-case, worst-case, expected và amortized

Một hàm chi phí phải ghi rõ đang mô tả loại bảo đảm nào.

Với thuật toán `A` và đầu vào kích thước `n`:

- Best-case: chi phí nhỏ nhất trên các đầu vào kích thước `n`.
- Worst-case: chi phí lớn nhất trên các đầu vào kích thước `n`.
- Average-case: kỳ vọng theo một phân phối đầu vào đã nêu.
- Expected runtime: kỳ vọng theo ngẫu nhiên nội bộ, hoặc theo cả đầu vào và thuật toán nếu mô hình quy định.
- Amortized cost: cận tổng trên mọi chuỗi thao tác hợp lệ, chia theo số thao tác; không cần phân phối xác suất.

Ví dụ, append của mảng động có worst-case `O(n)` khi resize nhưng amortized `O(1)` qua chuỗi append. Quickselect với pivot ngẫu nhiên có expected `O(n)` nhưng worst-case vẫn có thể `O(n²)`.

Không được thay các loại bảo đảm cho nhau chỉ vì chúng cùng được gọi là “trung bình”.

## 18. Thời gian, bộ nhớ và I/O là các hàm riêng

Một chương trình có thể có:

\[
T(n)=\text{thời gian},\qquad
S(n)=\text{bộ nhớ phụ trợ},\qquad
Q(N;M,B)=\text{số I/O}.
\]

Ví dụ merge sort trên RAM có thời gian `Θ(n log n)` và bộ nhớ phụ trợ `Θ(n)`. External merge sort còn cần phân tích số lượt truyền khối theo `N`, `M`, `B`.

Không nên gộp `S(n)` hoặc `Q` vào `T(n)` nếu chưa định nghĩa mô hình thời gian quy đổi. Một thuật toán có thể nhanh về CPU nhưng vượt giới hạn bộ nhớ hoặc gây quá nhiều I/O.

## 19. Kích thước số và chi phí biểu diễn

Trong RAM model, số nguyên có độ rộng cố định thường được xử lý như một từ máy. Nhưng nếu đầu vào chứa số nguyên có `b` bit, phép cộng, nhân hoặc so sánh có thể phụ thuộc `b`.

Nếu `x` là một số nguyên lớn, kích thước biểu diễn của nó xấp xỉ:

\[
b=\Theta(\log_2(|x|+1)).
\]

Khi thuật toán xử lý số có độ dài bit tăng theo đầu vào, cần nêu rõ đang đếm phép toán trên từ máy hay phép toán bit. Tương tự, so sánh hai chuỗi dài `L` không mặc nhiên là `O(1)`.

## 20. Ví dụ tổng hợp: viết T trước rồi rút gọn

Xét thuật toán nhận hai mảng `A` dài `n` và `B` dài `m`, tìm xem có cặp phần tử bằng nhau không bằng cách:

```text
hasCommon(A, B):
    for i = 0 to n - 1:
        for j = 0 to m - 1:
            if A[i] == B[j]:
                return true
    return false
```

Mỗi lần kiểm tra cặp tốn chi phí hằng số `c`.

Worst-case xảy ra khi không có cặp bằng nhau hoặc chỉ phát hiện ở cặp cuối. Số phép so sánh là:

\[
C_{worst}(n,m)=nm.
\]

Do đó:

\[
T_{worst}(n,m)=a+cnm=\Theta(nm)
\]

khi cả `n,m` tăng và `c>0`.

Best-case có thể kết thúc ngay ở cặp đầu:

\[
T_{best}(n,m)=\Theta(1).
\]

Nếu dữ liệu ngẫu nhiên, average-case cần xác định xác suất các phần tử trùng và vị trí cặp trùng. Không thể lấy trung bình giữa hai cận mà không có mô hình xác suất.

## 21. Bảng thao tác nhanh khi đọc mã

| Cấu trúc | Cách viết chi phí ban đầu | Lưu ý |
| --- | --- | --- |
| Một vòng `n` lượt | `cn+d` | Thân vòng lặp có chi phí gì? |
| Hai vòng độc lập | `c nm + ...` | Giữ riêng `n` và `m` |
| Vòng trong chạy đến `i` | `Σᵢ i` hoặc tổng tương ứng | Dùng cận phụ thuộc thực tế |
| Biến nhân `q>1` mỗi vòng | `Θ(log_q n)` lượt | Kiểm tra điều kiện dừng |
| Nhánh if/else | `c₀+max(T_A,T_B)` worst-case | Expected cần xác suất nhánh |
| Đệ quy | Viết truy hồi | Đếm số bài toán con và công việc ngoài đệ quy |
| API thư viện | Thay bằng cận thao tác | Kiểm tra expected/amortized và kích thước khóa |
| Chuỗi thao tác | Tổng `Σcᵢ` | Có thể cần amortized analysis |

## 22. Quy trình kiểm tra lại kết quả

Sau khi có hàm chi phí, hãy kiểm tra:

1. Đơn vị thao tác có được định nghĩa rõ không?
2. Tất cả vòng lặp đã được đếm theo số lần thực hiện thực tế chưa?
3. Vòng lặp lồng nhau có cận phụ thuộc không?
4. Biến điều khiển có tiếp tục qua nhiều vòng hay được đặt lại?
5. Nhánh điều kiện đang xét best, worst hay expected?
6. Lời gọi API có chi phí phụ thuộc kích thước dữ liệu không?
7. Đệ quy có đúng số bài toán con và kích thước từng bài toán không?
8. Các tham số độc lập có được giữ riêng không?
9. Đã phân biệt thời gian, bộ nhớ và I/O chưa?
10. Kết luận `O`, `Ω` hoặc `Θ` có đúng với điều đã chứng minh không?

```mermaid
flowchart TD
    A[Đọc mã giả và xác định tham số] --> B[Chọn thao tác cơ bản]
    B --> C[Đếm vòng lặp, nhánh và lời gọi]
    C --> D[Viết tổng hoặc truy hồi T]
    D --> E{Loại bảo đảm?}
    E -->|Worst / Best| F[Chọn max hoặc min theo đầu vào]
    E -->|Expected| G[Nêu phân phối và lấy kỳ vọng]
    E -->|Amortized| H[Cộng chi phí trên chuỗi thao tác]
    F --> I[Rút gọn O, Omega hoặc Theta]
    G --> I
    H --> I
    I --> J[Kiểm tra giả định và báo cáo riêng S, I/O]
```

## 23. Những lỗi thường gặp

- **Rút gọn trước khi đếm:** kết luận `O(n²)` mà không biết vòng trong chạy bao nhiêu lần.
- **Nhầm hai vòng tuần tự với vòng lồng nhau:** `n+m` khác `nm`.
- **Giả định mọi vòng lặp lồng nhau đều chạy `n²`:** cận trong có thể phụ thuộc biến ngoài.
- **Không theo dõi trạng thái biến lặp:** một vòng `while` có thể chỉ chạy tổng cộng `n` lần dù nằm trong vòng ngoài.
- **Coi lời gọi hàm là hằng số:** API có thể tìm kiếm, sao chép, băm hoặc sắp xếp dữ liệu.
- **Nhầm expected với amortized:** expected cần xác suất; amortized chặn tổng chi phí chuỗi.
- **Dùng cận trên để kết luận Theta:** cần cả cận dưới cùng bậc.
- **Bỏ tham số thứ hai:** `O(n+m)` không tự động là `O(n)`.
- **Gộp thời gian và bộ nhớ:** `T(n)` và `S(n)` đo các tài nguyên khác nhau.
- **Bỏ qua kích thước biểu diễn:** thao tác trên số lớn hoặc chuỗi dài có thể không hằng số.
- **Không nêu trường hợp phân tích:** best-case, worst-case, average-case và expected có thể khác nhau.

## 24. Danh sách kiểm tra

Trước khi công bố độ phức tạp của một đoạn mã, hãy tự hỏi:

- Đầu vào có những tham số kích thước nào?
- Đang đếm phép so sánh, truy cập, phép toán số học hay I/O?
- Mỗi vòng lặp chạy chính xác bao nhiêu lần?
- Các vòng lặp độc lập, lồng nhau hay phụ thuộc nhau?
- Có điều kiện dừng sớm hoặc nhánh phụ thuộc dữ liệu không?
- Chi phí của API và cấu trúc dữ liệu đã được thay bằng cận phù hợp chưa?
- Có truy hồi cho lời gọi đệ quy không?
- Cần worst-case, best-case, expected hay amortized?
- Hàm chi phí nhiều tham số đã được giữ đúng trước khi rút gọn chưa?
- Cận `O`, `Ω`, `Θ` có đúng với bằng chứng hiện có không?
- Bộ nhớ và I/O có được báo cáo riêng khi cần không?

Phân tích đáng tin cậy bắt đầu bằng một hàm chi phí có thể giải thích được. Hãy xác định mô hình, đếm số lần thực hiện của từng thành phần, giữ các tham số độc lập và nêu rõ loại bảo đảm. Chỉ sau khi có tổng hoặc truy hồi mới rút gọn bằng ký hiệu tiệm cận. Cách làm này giúp người đọc kiểm tra được từng bước, hiểu giả định và biết kết luận áp dụng cho trường hợp nào.
