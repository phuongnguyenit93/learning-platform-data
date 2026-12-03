# Chi phí thích nghi theo số nghịch thế hoặc các đoạn đã có thứ tự

Hai đầu vào có cùng `n` phần tử có thể cần lượng công việc rất khác nhau để sắp xếp. Một dãy đã gần có thứ tự thường dễ xử lý hơn dãy bị xáo trộn mạnh. Phân tích thích nghi (*adaptive analysis*) mô tả chi phí theo mức độ có thứ tự của đầu vào, thay vì chỉ theo kích thước `n`.

Hai thước đo quan trọng là **số nghịch thế** `I` và **số đoạn tăng liên tiếp** `r` (*ascending runs*). Số nghịch thế đo tổng lượng đảo thứ tự giữa các cặp phần tử; số đoạn tăng đo cách dãy được chia thành những vùng đã có thứ tự. Insertion Sort thích nghi tốt với `I`, trong khi các thuật toán trộn tự nhiên (*natural merge sorts*) khai thác `r`.

Các cận tiêu biểu là:

\[
T_{insertion}(n,I)=\Theta(n+I),
\qquad
T_{natural\ merge}(n,r)=O(n\log r)
\]

với cách tổ chức trộn cân bằng. Khi `I` hoặc `r` nhỏ, chi phí có thể thấp hơn đáng kể so với `Θ(n²)` hoặc `Θ(n log n)` của các thuật toán không khai thác thứ tự sẵn có. Hai thước đo không thay thế nhau: một dãy có ít đoạn tăng vẫn có thể chứa rất nhiều nghịch thế.

## 1. Kích thước đầu vào chưa mô tả hết công việc

Phân tích thông thường biểu diễn thời gian bằng `T(n)`. Cách viết này hữu ích khi mọi đầu vào kích thước `n` có chi phí cùng bậc, nhưng có thể che khuất lợi thế của dữ liệu gần được sắp xếp.

Ví dụ, Insertion Sort chạy tuyến tính trên dãy đã tăng dần, nhưng chạy bậc hai trên dãy đảo ngược. Cả hai dãy đều có `n` phần tử. Vì vậy, ta có thể bổ sung tham số mô tả cấu trúc đầu vào:

- `I`: số nghịch thế.
- `r`: số đoạn tăng liên tiếp cực đại.
- `n`: tổng số phần tử.

Một cận thích nghi có dạng `T(n,I)` hoặc `T(n,r)`. Đây vẫn là phân tích worst-case trên lớp đầu vào có tham số tương ứng; nó không nhất thiết là phân tích trung bình hay xác suất.

## 2. Số nghịch thế (inversion count)

Với dãy `A[1..n]`, một nghịch thế là cặp chỉ số `(i,j)` thỏa:

\[
1\le i<j\le n,\qquad A[i]>A[j].
\]

Số nghịch thế của dãy là:

\[
\boxed{I(A)=\left|\{(i,j):i<j,\ A[i]>A[j]\}\right|.}
\]

Nếu các khóa phân biệt:

- `I=0` khi và chỉ khi dãy đã tăng dần.
- `I=n(n-1)/2` khi dãy giảm dần hoàn toàn.
- Mỗi nghịch thế biểu thị một cặp phần tử đang ở thứ tự ngược với thứ tự tăng cần đạt.

Với khóa trùng nhau, định nghĩa trên dùng bất đẳng thức nghiêm ngặt `>`; hai phần tử bằng nhau không tạo nghịch thế. Điều này phù hợp với sắp xếp ổn định vì các khóa bằng nhau không cần đổi thứ tự tương đối.

### 2.1. Ví dụ tính số nghịch thế

Xét:

```text
A = [3, 1, 2, 5, 4]
```

Các nghịch thế là:

- `(3,1)` tại vị trí `(1,2)`.
- `(3,2)` tại vị trí `(1,3)`.
- `(5,4)` tại vị trí `(4,5)`.

Do đó `I=3`. Dãy chỉ cần xử lý ba cặp đang sai thứ tự để trở thành tăng dần.

Với dãy `[1,2,3,4,5]`, `I=0`. Với dãy `[5,4,3,2,1]`, mọi cặp đều là nghịch thế:

\[
I=\binom n2=\frac{n(n-1)}2.
\]

## 3. Insertion Sort có chi phí `Θ(n+I)`

Insertion Sort xây dựng một tiền tố đã sắp xếp. Ở bước `i`, thuật toán lấy `A[i]` và dịch các phần tử lớn hơn nó sang phải cho đến khi tìm được vị trí chèn.

Mã giả:

```text
INSERTION-SORT(A):
    for i = 2 to n:
        key = A[i]
        j = i - 1
        while j >= 1 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1
        A[j + 1] = key
```

Mỗi lần dịch một phần tử lớn hơn `key` xử lý một nghịch thế giữa `key` và phần tử đó. Mỗi nghịch thế của dãy ban đầu được xử lý đúng một lần trong quá trình chèn phần tử ở vị trí phải hơn vào tiền tố.

Vì vậy, tổng số lần dịch phần tử là chính xác `I` (theo cách đếm mỗi dịch chuyển một phần tử sang phải là một lần dịch). Ngoài các lần so sánh thành công tương ứng với dịch chuyển, mỗi vòng chèn có nhiều nhất một phép so sánh kết thúc vòng lặp hoặc một kiểm tra biên. Có `n-1` lần chèn.

Do đó:

\[
\begin{aligned}
\text{số lần dịch}&=I,\\
\text{số phép so sánh}&=O(n+I),\\
T(n,I)&=\boxed{\Theta(n+I)}.
\end{aligned}
\]

Cận dưới `Ω(n)` xuất hiện vì thuật toán phải đọc hoặc ít nhất xét qua dãy trong mô hình chuẩn. Cận trên `O(n+I)` đến từ `n-1` lần chèn và `I` lần dịch. Vì thế biểu thức `Θ(n+I)` mô tả đúng chi phí theo số nghịch thế.

### 3.1. Các trường hợp đặc biệt

| Dạng đầu vào | Số nghịch thế | Chi phí Insertion Sort |
|---|---:|---:|
| Đã tăng dần | `0` | `Θ(n)` |
| Chỉ có một nghịch thế | `1` | `Θ(n)` |
| Có `I=O(n)` nghịch thế | `O(n)` | `Θ(n)` |
| Đảo ngược hoàn toàn | `n(n-1)/2` | `Θ(n²)` |

Điều này cho thấy Insertion Sort đặc biệt phù hợp với dãy đã gần được sắp xếp theo thước đo số nghịch thế.

## 4. Tính số nghịch thế trong `O(n log n)`

Đếm nghịch thế trực tiếp bằng cách xét mọi cặp cần `Θ(n²)` thời gian. Có thể giảm thời gian bằng cách kết hợp đếm với Merge Sort.

Khi trộn hai nửa đã được sắp xếp:

- Nếu phần tử bên trái `L[i]` nhỏ hơn hoặc bằng phần tử bên phải `R[j]`, lấy `L[i]`; nó không tạo nghịch thế mới với các phần tử còn lại ở `R`.
- Nếu `R[j] < L[i]`, lấy `R[j]`. Vì `L` đã sắp xếp, mọi phần tử còn lại từ `L[i]` đến cuối đều lớn hơn `R[j]`. Số nghịch thế mới được cộng là số phần tử còn lại ở `L`.

Mã giả cho bước trộn:

```text
MERGE-AND-COUNT(L, R):
    i = 1
    j = 1
    count = 0

    while i <= length(L) and j <= length(R):
        if L[i] <= R[j]:
            emit L[i]
            i = i + 1
        else:
            emit R[j]
            count = count + length(L) - i + 1
            j = j + 1

    emit remaining elements
    return merged sequence, count
```

Đệ quy đếm nghịch thế trong nửa trái, nửa phải và nghịch thế băng qua hai nửa. Mỗi mức đệ quy tốn `O(n)` để trộn và đếm; có `O(log n)` mức:

\[
T_{count}(n)=2T_{count}(n/2)+O(n)
=O(n\log n).
\]

Thuật toán này hữu ích khi cần đo tham số `I` cho mục đích phân tích, giám sát hoặc chọn chiến lược sắp xếp. Tuy nhiên, nếu mục tiêu chỉ là sắp xếp, việc đếm chính xác `I` trước có thể làm tăng chi phí; Insertion Sort tự khai thác thứ tự mà không cần tính `I` trước.

## 5. Số đoạn tăng liên tiếp (ascending runs)

Một đoạn tăng liên tiếp cực đại là một đoạn con liên tiếp không giảm và không thể mở rộng sang trái hoặc phải mà vẫn giữ tính không giảm.

Ví dụ:

```text
A = [1, 3, 5, 2, 4, 7, 0, 6]
```

Các đoạn tăng liên tiếp cực đại là:

```text
[1, 3, 5] | [2, 4, 7] | [0, 6]
```

Vậy `r=3`.

Với định nghĩa đoạn tăng không giảm, số đoạn `r` bằng một cộng số vị trí giảm liên tiếp (*descents*):

\[
\boxed{r=1+\left|\{i:1\le i<n,\ A[i]>A[i+1]\}\right|.}
\]

Nếu `r=1`, toàn bộ dãy đã không giảm. Nếu `r=n`, mỗi phần tử là một đoạn riêng; đây là trường hợp không có cặp kề nhau nào tăng hoặc bằng.

### 5.1. Phát hiện các đoạn tăng

Có thể quét dãy một lần, bắt đầu đoạn mới tại mỗi vị trí `i` mà `A[i]>A[i+1]`:

```text
FIND-RUNS(A):
    runs = empty list
    start = 1

    for i = 1 to n - 1:
        if A[i] > A[i + 1]:
            append A[start..i] to runs
            start = i + 1

    append A[start..n] to runs
    return runs
```

Phép quét thực hiện `n-1` phép so sánh, nên tốn `Θ(n)` thời gian. Việc phát hiện run không cần sắp xếp lại dữ liệu.

## 6. Natural Merge Sort khai thác số đoạn tăng

Merge Sort thông thường chia mảng theo vị trí thành các nửa, bất kể đầu vào đã có những vùng tăng sẵn hay chưa. Natural Merge Sort bắt đầu bằng việc phát hiện các đoạn tăng tự nhiên, sau đó trộn các đoạn kề nhau cho đến khi chỉ còn một đoạn.

Nếu đầu vào có `r` đoạn tăng:

1. Quét mảng để xác định `r` đoạn, tốn `O(n)`.
2. Trộn các đoạn kề nhau theo từng vòng.
3. Dùng lịch trộn cân bằng để số tầng trộn là `O(log r)`.
4. Ở mỗi tầng, mỗi phần tử được đưa qua một số phép trộn có tổng chi phí `O(n)`.

Do đó:

\[
\boxed{T(n,r)=O(n+n\log r)=O(n\log(r+1)).}
\]

Viết `O(n log r)` khi `r≥2`; dạng `O(n log(r+1))` thể hiện rõ trường hợp `r=1`, khi chi phí vẫn là `Θ(n)` để đọc và nhận diện dãy.

### 6.1. Vì sao lịch trộn phải cân bằng?

Nếu trộn tuần tự từng đoạn mới vào một đoạn tích lũy lớn, một số phần tử có thể bị sao chép qua nhiều vòng, làm tổng chi phí tăng lên `O(nr)` trong trường hợp xấu.

Thay vào đó, ta trộn các đoạn theo vòng cân bằng:

```text
while number_of_runs > 1:
    merge adjacent pairs of runs
    carry an unpaired final run to the next round
```

Mỗi vòng giảm số đoạn còn khoảng một nửa. Vì ban đầu có `r` đoạn, số vòng là `O(log r)`. Mỗi vòng xử lý tổng cộng `O(n)` phần tử, nên tổng chi phí trộn là `O(n log r)`.

### 6.2. Ví dụ

Với:

```text
A = [1, 3, 5, 2, 4, 7, 0, 6]
```

Ta có ba run:

```text
[1, 3, 5] | [2, 4, 7] | [0, 6]
```

Vòng đầu trộn hai run đầu thành `[1,2,3,4,5,7]`, còn run `[0,6]` được chuyển tiếp. Vòng sau trộn hai run còn lại thành dãy tăng hoàn chỉnh. Thuật toán tận dụng thứ tự có sẵn trong mỗi đoạn để không phải sắp xếp lại từ đầu.

## 7. Run giảm và các thuật toán sắp xếp tự nhiên

Một số triển khai sắp xếp thích nghi phát hiện cả đoạn tăng lẫn đoạn giảm. Nếu một đoạn giảm nghiêm ngặt, có thể đảo ngược đoạn đó để biến nó thành đoạn tăng.

Ví dụ:

```text
[9, 7, 5, 3]  ->  [3, 5, 7, 9]
```

Điều kiện giảm nghiêm ngặt quan trọng khi cần sắp xếp ổn định: nếu đảo một đoạn có các khóa bằng nhau, thứ tự tương đối của các phần tử bằng nhau sẽ bị đảo. Một triển khai ổn định chỉ đảo đoạn giảm nghiêm ngặt hoặc xử lý riêng nhóm khóa bằng nhau.

Thuật toán như Timsort phát hiện các run tự nhiên, có thể đảo run giảm, mở rộng run ngắn bằng insertion sort và trộn các run theo những bất biến trên ngăn xếp run. Nhờ đó, nó hoạt động tốt trên dữ liệu có nhiều đoạn đã có thứ tự.

Không nên đồng nhất mọi triển khai natural merge sort với cùng một lịch trộn. Để đạt cận `O(n log r)`, cần một chiến lược trộn cân bằng hoặc một lịch trộn có bảo đảm tương đương; trộn tuần tự tùy tiện có thể kém hơn.

## 8. Số nghịch thế và số đoạn tăng đo hai khía cạnh khác nhau

Với mọi dãy có `r` đoạn tăng không giảm, mỗi ranh giới giữa hai đoạn có một cặp kề nhau giảm. Mỗi cặp kề nhau giảm là một nghịch thế. Vì có `r-1` ranh giới:

\[
\boxed{I\ge r-1.}
\]

Do đó, nếu `I` nhỏ thì `r≤I+1` cũng nhỏ. Nhưng chiều ngược lại không đúng: `r` nhỏ không đảm bảo `I` nhỏ.

Ví dụ:

```text
A = [1, 2, 3, 8, 4, 5, 6, 7]
B = [5, 6, 7, 8, 1, 2, 3, 4]
```

Cả hai dãy đều có `r=2` đoạn tăng. Nhưng:

- Với `A`, chỉ có bốn nghịch thế do `8` đứng trước `4,5,6,7`, nên `I=4`.
- Với `B`, bốn phần tử đầu lớn hơn bốn phần tử cuối, tạo `4×4=16` nghịch thế, nên `I=16`.

Số run cho biết số vùng tăng liên tiếp; số nghịch thế cho biết tổng số cặp sai thứ tự. Chúng không mô tả cùng một cấu trúc.

## 9. Chọn thuật toán theo thước đo presortedness

Hai cận thích nghi tiêu biểu:

\[
T_{insertion}(n,I)=\Theta(n+I),
\]

\[
T_{natural\ merge}(n,r)=O(n\log(r+1)).
\]

| Đặc điểm đầu vào | Thước đo có lợi | Chiến lược phù hợp |
|---|---|---|
| Ít cặp sai thứ tự | `I` nhỏ | Insertion Sort hoặc insertion-based pass |
| Có ít đoạn tăng dài | `r` nhỏ | Natural Merge Sort/Timsort |
| Đã tăng dần | `I=0`, `r=1` | Một lượt kiểm tra tuyến tính |
| Đảo ngược hoàn toàn | `I=Θ(n²)`; một run giảm nếu phát hiện run giảm | Đảo run giảm rồi xử lý tuyến tính hoặc trộn theo chiến lược thích nghi |
| Dữ liệu xáo trộn mạnh | `I` lớn, thường `r` lớn | Merge Sort, Heap Sort hoặc Quicksort phù hợp |

Không có một thước đo presortedness duy nhất tốt nhất cho mọi thuật toán. Chọn tham số theo cấu trúc mà thuật toán có thể khai thác.

## 10. So sánh với cận thông thường `Θ(n log n)`

Merge Sort chuẩn có thời gian `Θ(n log n)` cho mọi thứ tự đầu vào trong mô hình so sánh. Natural Merge Sort thay số tầng trộn theo số run `r`:

\[
O(n\log(r+1)).
\]

Khi `r=n`, cận trở thành `O(n log n)`, tương đương bậc worst-case thông thường. Khi `r=1`, chi phí là `O(n)`, gần với lượng công việc tối thiểu để đọc đầu vào.

Insertion Sort chuẩn có worst-case `Θ(n²)`, nhưng khi `I` nhỏ thì:

\[
\Theta(n+I)=\Theta(n).
\]

Điểm mạnh của phân tích thích nghi là nó không chỉ nói thuật toán có cận worst-case nào, mà còn giải thích đầu vào có cấu trúc tốt sẽ làm chi phí giảm ra sao.

## 11. Cận dưới trực giác theo số đoạn tăng

Trong mô hình so sánh, khi đầu vào được mô tả bằng số run `r`, thông tin cần thiết để xác định thứ tự giữa các phần tử giảm khi `r` nhỏ. Các phân tích thích nghi của bài toán sắp xếp cho cận so sánh cùng bậc `Ω(n log r)` trong mô hình tổng quát với `r>1`, ngoài chi phí tuyến tính để đọc/nhận diện dữ liệu.

Điều này khớp với mục tiêu `O(n log r)` của natural merge sort có lịch trộn cân bằng. Khi `r=1`, thứ tự đã được xác định bởi cấu trúc đầu vào; vẫn cần `Ω(n)` thời gian để đọc hoặc kiểm tra toàn bộ dãy trong mô hình RAM chuẩn.

Khi sử dụng cận này, cần nêu rõ giả định:

- Các khóa được sắp xếp theo thứ tự so sánh tổng quát.
- Đầu vào không cung cấp sẵn thông tin bổ sung miễn phí ngoài cấu trúc run được xét.
- Chi phí đang đếm là phép so sánh khóa; chi phí đọc/ghi được xét riêng.
- Thuật toán phải tạo ra dãy kết quả đã sắp xếp.

Không nên áp dụng một cận lower bound thích nghi cho mô hình khác mà không kiểm tra lại giả định về biểu diễn dữ liệu và thao tác được phép.

## 12. Phân tích tham số trong thực nghiệm

Khi đo một thuật toán sắp xếp thích nghi, chỉ ghi `n` là chưa đủ. Nên ghi thêm:

- Số nghịch thế `I` hoặc một ước lượng của nó.
- Số run `r`.
- Số phép so sánh.
- Số lần dịch chuyển hoặc ghi phần tử.
- Số lần trộn và tổng số phần tử được trộn.
- Thời gian thực tế trên các nhóm dữ liệu có mức presortedness khác nhau.

Có thể tạo các bộ dữ liệu thử nghiệm cùng kích thước `n`:

1. Đã sắp xếp: `I=0`, `r=1`.
2. Một vài phần tử bị dịch chuyển: `I` nhỏ.
3. Hai hoặc ba run dài: `r` nhỏ nhưng `I` có thể khác nhau đáng kể.
4. Hoán vị ngẫu nhiên: thường có `I=Θ(n²)` và nhiều run.
5. Đảo ngược: `I=n(n-1)/2`; nếu thuật toán phát hiện run giảm thì có thể khai thác cấu trúc này.

Với hoán vị ngẫu nhiên đều của `n` khóa phân biệt, số nghịch thế kỳ vọng là:

\[
\mathbb{E}[I]=\frac{n(n-1)}4.
\]

Vì vậy Insertion Sort có thời gian kỳ vọng `Θ(n²)` trên mô hình đầu vào này. Thí nghiệm với một vài hoán vị ngẫu nhiên không thay thế được chứng minh; nhưng chúng giúp kiểm tra xem số phép dịch có tương quan với `I` như dự đoán hay không.

## 13. Cẩn thận với chi phí phát hiện tham số

Một tham số presortedness có thể hữu ích về lý thuyết nhưng tốn chi phí để tính chính xác. Nếu phải chạy một thuật toán `O(n log n)` chỉ để đếm `I`, rồi mới chạy Insertion Sort, tổng thời gian không còn là `O(n+I)`.

Các thuật toán thích nghi tốt thường khai thác cấu trúc trong lúc xử lý:

- Insertion Sort tự phát hiện phần tử cần dịch trong từng bước; không cần đếm `I` trước.
- Natural Merge Sort phát hiện run bằng một lượt quét `O(n)`, chi phí này đã nằm trong cận `O(n log(r+1))`.
- Timsort phát hiện run và quản lý việc trộn trong cùng quá trình sắp xếp.

Nếu một hệ thống đã có metadata về thứ tự dữ liệu từ nguồn khác, có thể dùng metadata đó để chọn thuật toán, nhưng chi phí tạo và duy trì metadata phải được tính trong tổng vòng đời hệ thống.

## 14. Phân biệt thích nghi với trung bình và khấu hao

Phân tích thích nghi, phân tích trung bình và phân tích khấu hao là ba cách nhìn khác nhau:

| Phương pháp | Tham số hoặc giả định | Câu hỏi |
|---|---|---|
| Thích nghi | `I`, `r` hoặc thước đo cấu trúc đầu vào | Chi phí thay đổi theo mức có thứ tự ra sao? |
| Trung bình | Phân phối xác suất của đầu vào hoặc lựa chọn ngẫu nhiên | Chi phí kỳ vọng là bao nhiêu? |
| Khấu hao | Chuỗi thao tác và trạng thái cấu trúc | Tổng chi phí trên chuỗi bị chặn thế nào? |

Một thuật toán có thể đồng thời có cận thích nghi và cận kỳ vọng, nhưng phải nêu rõ từng giả định. Ví dụ `Θ(n+I)` của Insertion Sort là cận theo chính số nghịch thế của đầu vào, không cần giả định đầu vào được lấy ngẫu nhiên.

## 15. Những lỗi thường gặp

- **Chỉ dùng `n` để mô tả dữ liệu gần có thứ tự:** Cần bổ sung tham số như `I` hoặc `r`.
- **Nhầm số nghịch thế với số run:** `I` đếm cặp sai thứ tự; `r` đếm các đoạn tăng liên tiếp.
- **Cho rằng `r` nhỏ luôn đồng nghĩa `I` nhỏ:** Hai dãy có cùng `r` có thể có số nghịch thế rất khác.
- **Quên chi phí đọc dữ liệu:** Ngay cả khi `I=0` hoặc `r=1`, thuật toán chuẩn vẫn cần `Ω(n)` để đọc/kiểm tra đầu vào.
- **Khẳng định Insertion Sort có thời gian `O(I)` khi `I=0`:** Vẫn có chi phí tuyến tính để quét dãy; cận đúng là `Θ(n+I)`.
- **Đếm một nghịch thế nhiều lần:** Mỗi lần dịch trong Insertion Sort xử lý một cặp nghịch thế; tổng số lần dịch bằng `I`.
- **Trộn run theo thứ tự tùy tiện:** Lịch trộn không cân bằng có thể làm tăng tổng chi phí vượt `O(n log r)`.
- **Đảo run giảm có phần tử bằng nhau mà không xét tính ổn định:** Đảo đoạn không nghiêm ngặt có thể đổi thứ tự tương đối của khóa bằng nhau.
- **Tính tham số trước rồi bỏ qua chi phí tính nó:** Chi phí phát hiện hoặc duy trì metadata phải nằm trong tổng thời gian.
- **Nhầm cận thích nghi với expected-case:** Cận theo `I` hoặc `r` không tự giả định một phân phối xác suất.
- **Suy rộng một thước đo cho mọi thuật toán:** Thuật toán chỉ hưởng lợi từ cấu trúc mà nó thực sự khai thác.

## 16. Quy trình phân tích chi phí thích nghi

Khi đánh giá một thuật toán sắp xếp trên dữ liệu có thể đã có thứ tự, hãy làm theo:

1. Xác định kích thước `n` và đặc tả đầu ra.
2. Chọn thước đo presortedness phù hợp, chẳng hạn số nghịch thế `I` hoặc số run `r`.
3. Định nghĩa chính xác thước đo, đặc biệt cách xử lý khóa trùng nhau và đoạn giảm.
4. Xác định thao tác của thuật toán có tương ứng trực tiếp với tham số đó không.
5. Đếm chi phí đọc, so sánh, dịch chuyển, ghi và trộn riêng biệt.
6. Tính chi phí phát hiện cấu trúc; không coi việc biết `I` hoặc `r` là miễn phí nếu thực tế phải tính nó.
7. Dùng tham số để suy ra cận `T(n,I)` hoặc `T(n,r)`.
8. Kiểm tra các trường hợp biên: dãy đã sắp xếp, chỉ một nghịch thế, một run, nhiều run và dãy đảo ngược.
9. So sánh cận thích nghi với worst-case theo `n`.
10. Khi đo thực nghiệm, ghi cả `n`, `I`, `r` và số thao tác để kiểm tra mô hình.

## 17. Kết luận

Chi phí thích nghi mô tả cách thuật toán tận dụng thứ tự sẵn có trong đầu vào. Số nghịch thế `I` đo số cặp phần tử sai thứ tự; Insertion Sort xử lý mỗi nghịch thế bằng một lần dịch và có thời gian `Θ(n+I)`. Số đoạn tăng `r` đo số vùng tăng liên tiếp; Natural Merge Sort phát hiện các run rồi trộn cân bằng với chi phí `O(n log(r+1))`.

Hai thước đo này bổ sung cho nhau. Ta luôn có `I≥r-1` với định nghĩa run tăng không giảm, nhưng `r` nhỏ không đảm bảo `I` nhỏ. Khi phân tích hoặc chọn thuật toán, cần xác định rõ cấu trúc đầu vào, chi phí phát hiện cấu trúc và lịch trộn. Một cận thích nghi chỉ có ý nghĩa khi tham số được định nghĩa chính xác và chi phí thực tế để khai thác nó đã được tính vào mô hình.
