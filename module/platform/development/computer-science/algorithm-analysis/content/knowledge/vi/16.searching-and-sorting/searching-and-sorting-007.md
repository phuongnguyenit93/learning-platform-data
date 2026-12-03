# Sắp xếp trộn: truy hồi thời gian và bộ nhớ phụ

Sắp xếp trộn (merge sort) là thuật toán chia để trị: chia dãy thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn hai nửa đã có thứ tự. Phần chia thường chỉ cần thời gian hằng số, còn thao tác trộn phải xem mỗi phần tử trong hai nửa để tạo ra dãy kết quả, nên có chi phí tuyến tính theo kích thước đoạn đang xử lý.

Vì mỗi lời gọi tạo hai bài toán con có kích thước gần bằng một nửa và thực hiện thêm `Θ(n)` công việc để trộn, hệ thức truy hồi thời gian có dạng `T(n)=2T(n/2)+Θ(n)`. Giải hệ thức cho kết quả `Θ(n log n)`. Về bộ nhớ, merge sort chuẩn dùng một vùng đệm phụ kích thước `Θ(n)` để trộn và một ngăn xếp lời gọi đệ quy có độ sâu `Θ(log n)`. Vì vậy, bộ nhớ phụ tổng thể là `Θ(n)` trong cách cài đặt dùng chung vùng đệm.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá thuật toán theo kích thước đầu vào bằng hệ thức truy hồi, cây đệ quy, ký pháp tiệm cận và phân tích bộ nhớ. Bài học này đi từ thao tác chia và trộn đến hệ thức thời gian, sau đó phân biệt bộ nhớ lưu dữ liệu tạm với bộ nhớ ngăn xếp và các biến thể cài đặt.

## 1. Ý tưởng của merge sort

Cho một mảng `A` có `n` phần tử. Merge sort thực hiện ba bước:

1. **Chia:** tách đoạn đang xét thành hai đoạn con có kích thước gần bằng nhau.
2. **Sắp xếp:** gọi đệ quy để sắp xếp từng đoạn con.
3. **Trộn:** ghép hai đoạn con đã sắp xếp thành một đoạn có thứ tự.

Nếu đoạn có không quá một phần tử, đoạn đó đã được sắp xếp và là trường hợp cơ sở. Với `n` lớn hơn một, thuật toán tiếp tục chia cho đến khi mọi đoạn con đạt kích thước cơ sở, rồi trộn kết quả theo chiều ngược lại.

Ví dụ với dãy:

```text
[8, 3, 6, 2, 7, 1, 5, 4]
```

Quá trình chia:

```text
                 [8 3 6 2 7 1 5 4]
                  /             \
             [8 3 6 2]        [7 1 5 4]
              /    \           /    \
           [8 3]  [6 2]      [7 1]  [5 4]
            /\      /\        /\      /\
           [8][3]  [6][2]    [7][1]  [5][4]
```

Sau đó trộn từ dưới lên:

```text
           [3 8]  [2 6]      [1 7]  [4 5]
              \    /           \    /
             [2 3 6 8]        [1 4 5 7]
                  \             /
                [1 2 3 4 5 6 7 8]
```

Mỗi phần tử được đưa qua một số tầng trộn tỷ lệ với chiều cao cây, xấp xỉ `log₂ n` tầng.

## 2. Phân tích chi phí của một lời gọi

Xét một lời gọi xử lý đoạn có `n` phần tử:

- Tính điểm giữa và chia đoạn: `Θ(1)` nếu dùng chỉ số trên mảng.
- Sắp xếp nửa trái: xử lý khoảng `n/2` phần tử.
- Sắp xếp nửa phải: xử lý khoảng `n/2` phần tử.
- Trộn hai nửa đã sắp xếp: `Θ(n)`.

Trong bước trộn, ta duy trì hai chỉ số trỏ đến phần tử chưa lấy tiếp theo của mỗi nửa. Mỗi lần so sánh, lấy phần tử nhỏ hơn vào vùng kết quả và tăng chỉ số tương ứng. Khi một nửa đã hết, sao chép phần còn lại của nửa kia. Mỗi phần tử được đưa vào kết quả đúng một lần, nên thời gian trộn là tuyến tính theo tổng độ dài hai nửa.

Do đó, nếu gọi `T(n)` là thời gian sắp xếp `n` phần tử:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)
\]

Với `n` là lũy thừa của `2`, có thể viết gọn:

\[
T(n)=2T(n/2)+\Theta(n),\qquad T(1)=\Theta(1)
\]

Hai lời gọi đệ quy xử lý hai nửa; chi phí `Θ(n)` là tổng công việc ngoài đệ quy tại lời gọi hiện tại, chủ yếu là trộn.

## 3. Giải truy hồi bằng cây đệ quy

Với hệ thức `T(n)=2T(n/2)+cn`, cây đệ quy có các mức sau:

| Mức `i` | Số nút | Kích thước mỗi nút | Chi phí mỗi nút | Tổng chi phí mức |
|---:|---:|---:|---:|---:|
| 0 | 1 | `n` | `cn` | `cn` |
| 1 | 2 | `n/2` | `cn/2` | `cn` |
| 2 | 4 | `n/4` | `cn/4` | `cn` |
| `i` | `2^i` | `n/2^i` | `cn/2^i` | `cn` |
| `log₂ n` | `n` lá | 1 | `Θ(1)` | `Θ(n)` |

Ở mức `i`, có `2^i` bài toán con. Mỗi bài toán có kích thước `n/2^i`, nên tổng chi phí trộn của mức đó là:

\[
C_i=2^i\cdot\Theta(n/2^i)=\Theta(n)
\]

Kích thước giảm một nửa sau mỗi mức. Cây có khoảng `log₂ n` mức trong trước khi chạm các lá kích thước một. Vì chi phí mỗi mức là `Θ(n)`, tổng chi phí các mức trong là:

\[
\sum_{i=0}^{\log_2 n-1}\Theta(n)
 =\Theta(n\log n)
\]

Có `n` lá, mỗi lá có chi phí hằng số, nên tổng chi phí lá là `Θ(n)`. Thành phần này không làm thay đổi bậc chi phối. Do đó:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

Trực giác quan trọng: ở mức cao có ít đoạn nhưng mỗi đoạn lớn; ở mức thấp có nhiều đoạn nhưng mỗi đoạn nhỏ. Tổng số phần tử được trộn ở mỗi mức vẫn là `n`, nên mỗi mức đóng góp cùng bậc tuyến tính.

## 4. Giải bằng định lý Master

Hệ thức chuẩn:

\[
T(n)=aT(n/b)+f(n)
\]

Với merge sort:

\[
a=2,\qquad b=2,\qquad f(n)=\Theta(n)
\]

Hàm chuẩn của định lý Master là:

\[
n^{\log_b a}=n^{\log_2 2}=n
\]

Ta có `f(n)=Θ(n)`, cùng bậc với hàm chuẩn. Đây là trường hợp 2 của định lý Master, nên:

\[
T(n)=\Theta(n\log n)
\]

Kết quả trùng với cách cộng chi phí từng mức. Cây đệ quy giúp hiểu vì sao kết quả đúng; định lý Master cho một cách suy ra nhanh khi hệ thức thỏa đúng dạng và điều kiện của định lý.

## 5. Vì sao merge sort có thời gian Θ(n log n) trong mọi trường hợp?

Merge sort luôn chia đoạn thành hai nửa có kích thước xác định bởi `n`, không phụ thuộc thứ tự giá trị trong mảng. Ở mỗi nút, thao tác trộn phải xử lý toàn bộ phần tử của hai nửa. Số tầng chia cũng chỉ phụ thuộc vào kích thước mảng.

Vì thế, đầu vào đã tăng, giảm hoặc xáo trộn đều tạo ra cùng cấu trúc chia và cùng bậc công việc:

| Loại đầu vào | Số tầng | Công việc trộn mỗi tầng | Thời gian |
|---|---:|---:|---:|
| Đã tăng dần | `Θ(log n)` | `Θ(n)` | `Θ(n log n)` |
| Đã giảm dần | `Θ(log n)` | `Θ(n)` | `Θ(n log n)` |
| Thứ tự bất kỳ | `Θ(log n)` | `Θ(n)` | `Θ(n log n)` |

Số phép so sánh cụ thể có thể thay đổi theo dữ liệu, nhưng vẫn có bậc `Θ(n log n)` trong các trường hợp thông thường của merge sort chuẩn. Đây là điểm khác với quicksort, nơi chất lượng phân hoạch có thể làm độ sâu cây thay đổi đáng kể.

## 6. Phân tích bộ nhớ: vùng đệm trộn

Để trộn hai nửa, cách cài đặt mảng phổ biến dùng một mảng phụ `aux` có đủ chỗ cho `n` phần tử. Khi trộn đoạn `[lo, hi]`, thuật toán sao chép đoạn đó vào vùng đệm rồi đọc hai nửa từ `aux` và ghi kết quả trở lại mảng ban đầu.

Vùng đệm được cấp phát một lần và tái sử dụng cho mọi lời gọi. Vì nó có `n` ô, bộ nhớ phụ cho trộn là:

\[
M_{buffer}(n)=\Theta(n)
\]

Đây là phần bộ nhớ phụ chi phối của merge sort mảng chuẩn. Việc cấp phát một vùng đệm dùng chung tránh phải tạo một mảng mới cho từng nút của cây đệ quy.

## 7. Bộ nhớ ngăn xếp đệ quy

Mỗi lời gọi đệ quy cần một stack frame để lưu các tham số, biến cục bộ và vị trí tiếp tục thực thi. Merge sort chia đôi kích thước bài toán ở mỗi mức, nên độ sâu đệ quy thỏa:

\[
D(n)=D(n/2)+\Theta(1)
\]

Suy ra:

\[
D(n)=\Theta(\log n)
\]

Vì vậy, stack frame dùng `Θ(log n)` bộ nhớ. Đây là số lời gọi đang hoạt động trên một đường đi từ gốc đến lá, không phải tổng số lời gọi trong toàn bộ cây. Tổng số lời gọi có thể là `Θ(n)`, nhưng các nhánh trái/phải được xử lý tuần tự nên không tồn tại đồng thời tất cả các frame của mọi nhánh.

Kết hợp vùng đệm và stack:

\[
M_{aux}(n)=\Theta(n)+\Theta(\log n)=\Theta(n)
\]

Kết luận này tính bộ nhớ phụ ngoài mảng đầu vào. Nếu tính cả đầu vào và vùng đệm, tổng không gian lưu trữ vẫn là `Θ(n)`.

## 8. Cài đặt dùng chung vùng đệm

Ví dụ dưới đây sắp xếp trực tiếp mảng đầu vào và chỉ cấp phát một vùng đệm có `n` phần tử. Hàm `merge` sao chép đoạn hiện tại vào vùng đệm rồi trộn trở lại. Điều kiện `<=` giúp giữ tính ổn định khi hai phần tử có khóa bằng nhau.

```python
def merge_sort(values):
    n = len(values)
    aux = [None] * n

    def sort(lo, hi):
        if lo >= hi:
            return

        mid = (lo + hi) // 2
        sort(lo, mid)
        sort(mid + 1, hi)
        merge(lo, mid, hi)

    def merge(lo, mid, hi):
        for k in range(lo, hi + 1):
            aux[k] = values[k]

        i = lo
        j = mid + 1
        for k in range(lo, hi + 1):
            if i > mid:
                values[k] = aux[j]
                j += 1
            elif j > hi:
                values[k] = aux[i]
                i += 1
            elif aux[i] <= aux[j]:
                values[k] = aux[i]
                i += 1
            else:
                values[k] = aux[j]
                j += 1

    if n > 1:
        sort(0, n - 1)
    return values
```

Trong mỗi lần `merge(lo, mid, hi)`, vòng sao chép và vòng trộn đều duyệt đoạn có độ dài `hi-lo+1`. Tổng chi phí của hai vòng là `Θ(hi-lo+1)`. Mảng `aux` được tái sử dụng ở mọi lần trộn, nên không cần cấp phát `Θ(n)` bộ nhớ mới tại từng nút.

## 9. Điều gì thay đổi nếu tạo mảng mới ở mỗi lần gọi?

Một cách viết dễ hiểu khác là dùng lát cắt và trả về mảng mới:

```python
def merge_sort_new(values):
    if len(values) <= 1:
        return values

    mid = len(values) // 2
    left = merge_sort_new(values[:mid])
    right = merge_sort_new(values[mid:])
    return merge_new(left, right)
```

Ở đây, các lát cắt như `values[:mid]` tạo danh sách mới trong Python. Mỗi lần trộn cũng tạo danh sách kết quả mới. Thời gian vẫn là `Θ(n log n)` vì ở mỗi mức, tổng lượng phần tử được sao chép/trộn là `Θ(n)`.

Cần phân biệt **tổng lượng cấp phát trong suốt quá trình chạy** với **bộ nhớ cực đại đang còn sống cùng lúc**:

- Qua mỗi mức, tổng số phần tử được đưa vào các lát cắt và kết quả có thể là `Θ(n)`. Có `Θ(log n)` mức, nên tổng lượng cấp phát tích lũy có thể là `Θ(n log n)` phần tử.
- Khi các lời gọi con được xử lý tuần tự và các đối tượng tạm không còn được tham chiếu sẽ được giải phóng, lượng bộ nhớ đang sống cực đại thường vẫn là `Θ(n)` do tổng kích thước các mảng trên đường đệ quy và các kết quả đang giữ tạo thành một cấp số nhân.
- Nếu chương trình giữ lại mọi mảng trung gian, lưu lịch sử kết quả hoặc không giải phóng các đối tượng, bộ nhớ thực tế có thể tăng cao hơn.

Vì vậy, khi báo cáo bộ nhớ, hãy nói rõ đang đo peak auxiliary space hay tổng lượng bộ nhớ đã cấp phát qua toàn bộ thời gian chạy. Cách dùng một vùng đệm chung cho phép phân tích bộ nhớ phụ rõ ràng hơn và tránh nhiều lần cấp phát.

## 10. Sắp xếp trộn từ dưới lên

Merge sort cũng có thể được cài đặt không dùng đệ quy. Bắt đầu với các đoạn đã sắp xếp có độ dài `1`, rồi trộn từng cặp đoạn để tạo các đoạn độ dài `2`, `4`, `8` và tiếp tục cho đến khi toàn bộ mảng nằm trong một đoạn.

```text
Độ dài run ban đầu: 1
Lượt 1: trộn các run 1 phần tử  -> run dài tối đa 2
Lượt 2: trộn các run 2 phần tử -> run dài tối đa 4
Lượt 3: trộn các run 4 phần tử -> run dài tối đa 8
...
Lượt cuối: run bao phủ toàn mảng
```

Ở mỗi lượt, các đoạn không chồng lấn và tổng số phần tử được xử lý là `n`. Có `Θ(log n)` lượt, nên thời gian vẫn là `Θ(n log n)`. Cài đặt bottom-up không cần stack đệ quy; nếu dùng một vùng đệm phụ, bộ nhớ vẫn là `Θ(n)`. Phần biến điều khiển vòng lặp chỉ cần `O(1)` bộ nhớ.

## 11. Tính ổn định của merge sort

Một thuật toán sắp xếp ổn định giữ nguyên thứ tự tương đối của các phần tử có khóa bằng nhau. Khi trộn hai nửa, nếu khóa của hai phần tử đang xét bằng nhau, chọn phần tử ở nửa trái trước:

```python
if left[i].key <= right[j].key:
    output.append(left[i])
    i += 1
else:
    output.append(right[j])
    j += 1
```

Do các phần tử ở nửa trái vốn đứng trước các phần tử ở nửa phải trong mảng ban đầu, quy tắc ưu tiên nửa trái khi bằng khóa giúp giữ tính ổn định. Tính ổn định không làm thay đổi bậc thời gian hoặc bộ nhớ của merge sort, nhưng là thuộc tính quan trọng khi sắp xếp bản ghi theo nhiều khóa.

## 12. So sánh thời gian và bộ nhớ của các biến thể

| Biến thể | Thời gian | Bộ nhớ phụ điển hình | Ghi chú |
|---|---:|---:|---|
| Đệ quy, dùng chung buffer | `Θ(n log n)` | `Θ(n)` | Buffer `Θ(n)` và stack `Θ(log n)` |
| Đệ quy, tạo lát cắt/kết quả mới | `Θ(n log n)` | Peak thường `Θ(n)` nếu xử lý tuần tự; cấp phát tích lũy có thể `Θ(n log n)` | Phụ thuộc thời gian sống đối tượng và runtime |
| Bottom-up, dùng buffer | `Θ(n log n)` | `Θ(n)` | Không có stack đệ quy |
| Merge in-place chuyên biệt | Tùy thuật toán | Có thể thấp hơn `Θ(n)` | Cài đặt phức tạp và có thể đổi hằng số/thời gian |

Merge sort mảng chuẩn thường cần `Θ(n)` bộ nhớ phụ để trộn. Có các thuật toán trộn tại chỗ phức tạp hơn nhằm giảm bộ nhớ, nhưng không nên giả định mọi thao tác merge đều có thể đạt `O(1)` bộ nhớ mà vẫn giữ nguyên tính đơn giản và hiệu năng của cách chuẩn.

## 13. Cách phân tích một cài đặt merge sort

Khi đọc mã nguồn, hãy tách các câu hỏi:

1. **Kích thước bài toán con:** mỗi lời gọi chia thành bao nhiêu phần và kích thước mỗi phần là bao nhiêu?
2. **Chi phí ngoài đệ quy:** chia đoạn, sao chép và trộn tốn bao nhiêu theo độ dài đoạn?
3. **Số mức:** mỗi lần chia giảm kích thước theo tỷ lệ nào và độ sâu là bao nhiêu?
4. **Tổng chi phí mức:** tổng kích thước các đoạn được trộn ở cùng mức là bao nhiêu?
5. **Vùng đệm:** cấp phát một lần hay cấp phát mới trong mỗi lời gọi?
6. **Stack:** có đệ quy không, độ sâu tối đa là bao nhiêu và các nhánh chạy tuần tự hay song song?
7. **Đối tượng tạm:** có tạo lát cắt, chuỗi hoặc danh sách mới không; chúng sống trong bao lâu?
8. **Mô hình đầu vào:** phần tử có kích thước cố định hay so sánh hai khóa có chi phí phụ thuộc độ dài dữ liệu?

Nếu so sánh hai khóa là `O(1)`, kết quả thời gian chuẩn là `Θ(n log n)`. Nếu khóa là chuỗi có độ dài biến thiên, chi phí so sánh có thể phụ thuộc số ký tự cần kiểm tra; khi đó, cần cộng chi phí so sánh theo dữ liệu thay vì xem mỗi phép so sánh là hằng số.

## 14. Những lỗi thường gặp

- **Chỉ đếm hai lời gọi đệ quy:** phải cộng thêm chi phí trộn ở mỗi nút.
- **Cho rằng trộn hai nửa là `O(1)`:** mỗi phần tử cần được đưa vào kết quả, nên chi phí là tuyến tính theo đoạn.
- **Nhầm số lời gọi với độ sâu stack:** tổng số lời gọi là `Θ(n)`, nhưng độ sâu tối đa chỉ là `Θ(log n)`.
- **Bỏ qua vùng đệm:** merge sort mảng chuẩn cần không gian phụ để giữ dữ liệu khi trộn.
- **Cộng stack và buffer sai bậc:** `Θ(n)+Θ(log n)=Θ(n)`, buffer chi phối tổng bộ nhớ phụ.
- **Nhầm cấp phát tích lũy với peak memory:** tạo nhiều đối tượng theo thời gian không có nghĩa tất cả cùng tồn tại.
- **Giả định lát cắt chỉ là tham chiếu:** trong Python, slicing danh sách tạo danh sách mới và sao chép tham chiếu phần tử.
- **Kết luận bộ nhớ `O(1)` chỉ vì không dùng đệ quy:** bottom-up vẫn cần buffer nếu dùng cách trộn chuẩn.
- **Bỏ qua chi phí so sánh khóa:** với chuỗi hoặc đối tượng phức tạp, một phép so sánh có thể không hằng số.

Merge sort có hệ thức thời gian `T(n)=2T(n/2)+Θ(n)`, nên chạy trong `Θ(n log n)` nhờ có `Θ(log n)` mức và mỗi mức thực hiện tổng công việc `Θ(n)`. Với cài đặt mảng chuẩn dùng chung vùng đệm, bộ nhớ phụ là `Θ(n)` cho buffer cộng `Θ(log n)` cho stack, tổng vẫn là `Θ(n)`. Khi đánh giá một phiên bản cụ thể, hãy kiểm tra cách cấp phát, sao chép và thời gian sống của dữ liệu tạm để phân biệt đúng bộ nhớ cực đại với lượng cấp phát tích lũy.
