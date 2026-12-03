# Bài tập tổng hợp từ đặc tả bài toán đến lập luận hiệu năng hoàn chỉnh

Bài thực hành này mô phỏng một nhiệm vụ xử lý dữ liệu thường gặp: nhận một dãy số nguyên, thống kê tần suất xuất hiện của từng giá trị và xuất kết quả theo thứ tự tăng dần. Từ một yêu cầu tưởng như đơn giản, ta sẽ đi qua toàn bộ quy trình phân tích thuật toán: làm rõ đặc tả, chọn biểu diễn, thiết kế thuật toán, chứng minh tính đúng đắn, phân tích thời gian và bộ nhớ, xác định cận dưới, xem xét lựa chọn ngẫu nhiên và song song, rồi thiết kế thí nghiệm kiểm chứng triển khai.

Mục tiêu không chỉ là tìm một thuật toán chạy nhanh. Một lời giải hoàn chỉnh phải nêu rõ mô hình tính toán, giả định về dữ liệu, điều kiện đúng, chi phí theo kích thước đầu vào và giới hạn của kết luận. Cùng một nhiệm vụ có thể có nhiều lời giải phù hợp: sắp xếp so sánh cho bảo đảm worst-case rõ ràng, bảng băm cho thời gian kỳ vọng tốt khi số giá trị phân biệt nhỏ, hoặc radix sort khi khóa có độ rộng cố định.

## 1. Tình huống và đặc tả bài toán

Một hệ thống thu thập các mã đo dạng số nguyên có dấu. Sau mỗi đợt thu thập, hệ thống cần tạo báo cáo gồm từng mã khác nhau và số lần mã đó xuất hiện. Báo cáo phải sắp xếp mã theo thứ tự tăng dần để các lần chạy có cùng dữ liệu luôn tạo cùng thứ tự đầu ra.

### Đầu vào

- Một số nguyên `n`, là số lượng bản ghi, với `n ≥ 0`.
- Một dãy `A` gồm `n` số nguyên có dấu 64 bit.
- Các giá trị có thể âm, bằng `0`, dương hoặc lặp lại tùy ý.

### Đầu ra

Một dãy các cặp `(value, count)`:

- Mỗi giá trị phân biệt trong `A` xuất hiện đúng một lần.
- `count` là số lần giá trị đó xuất hiện trong `A`.
- Các cặp được sắp theo `value` tăng nghiêm ngặt.
- Tổng tất cả `count` bằng `n`.
- Nếu `n=0`, đầu ra là dãy rỗng.

Gọi `u` là số giá trị phân biệt trong đầu vào. Khi đó `0 ≤ u ≤ n`, và đầu ra có đúng `u` cặp.

### Ví dụ

```text
Input:
n = 9
A = [5, -2, 5, 0, -2, 7, 5, 0, -2]

Output:
[(-2, 3), (0, 2), (5, 3), (7, 1)]
```

Kiểm tra nhanh:

- Có `u=4` giá trị phân biệt.
- Các giá trị `-2, 0, 5, 7` được sắp tăng dần.
- Tần suất là `3, 2, 3, 1`.
- Tổng tần suất `3+2+3+1=9=n`.

### Những điều cần làm rõ trước khi lập trình

Đặc tả cần trả lời được các câu hỏi sau:

1. Có cho phép số âm không? Có: khóa là số nguyên có dấu 64 bit.
2. Có cho phép dữ liệu trùng không? Có; phải gộp thành một cặp và cộng tần suất.
3. Thứ tự đầu ra là gì? Tăng dần theo giá trị số nguyên.
4. Có yêu cầu giữ thứ tự xuất hiện ban đầu không? Không; chỉ thứ tự theo giá trị.
5. `n=0` có hợp lệ không? Có; kết quả rỗng.
6. Bộ đếm tần suất có thể đạt tối đa bao nhiêu? Tối đa `n`; kiểu lưu trữ phải đủ chứa `n`.
7. Có giới hạn bộ nhớ hoặc yêu cầu xử lý luồng không? Bài cơ sở giả định có thể lưu toàn bộ đầu vào trong RAM; phần mở rộng sẽ xem xét streaming/external memory.

Đặc tả rõ giúp tránh những lỗi như bỏ qua số âm, đếm thiếu giá trị cuối cùng, xuất trùng khóa hoặc xử lý sai mảng rỗng.

## 2. Các bất biến và điều kiện đúng cần bảo đảm

Một đầu ra hợp lệ phải thỏa bốn thuộc tính:

- **Đầy đủ:** mọi giá trị xuất hiện trong đầu vào đều có trong đầu ra.
- **Không trùng:** mỗi giá trị phân biệt chỉ có một bản ghi.
- **Đúng tần suất:** tần suất của mỗi giá trị bằng số lần xuất hiện của nó trong đầu vào.
- **Đúng thứ tự:** các giá trị đầu ra tăng nghiêm ngặt.

Ngoài ra, tổng tần suất phải bằng `n`. Điều kiện tổng này là một phép kiểm tra hữu ích, nhưng tự nó chưa đủ chứng minh đầu ra đúng: một giá trị có thể bị đếm thừa trong khi giá trị khác bị đếm thiếu mà tổng vẫn bằng `n`.

## 3. Lời giải cơ sở: sắp xếp rồi gom các giá trị bằng nhau

Ý tưởng:

1. Sao chép hoặc nhận quyền sở hữu dãy đầu vào.
2. Sắp xếp dãy theo thứ tự tăng dần.
3. Quét một lần từ trái sang phải.
4. Với mỗi nhóm phần tử bằng nhau liên tiếp, đếm số phần tử và xuất một cặp `(value, count)`.

Sau khi sắp xếp, mọi phần tử có cùng giá trị nằm cạnh nhau. Vì thế, một lượt quét đủ để tìm tất cả nhóm và đếm tần suất.

### Mã giả

```text
FREQUENCY-REPORT(A, n):
    if n = 0:
        return []

    B = MERGE-SORT(A)
    result = empty list
    i = 0

    while i < n:
        value = B[i]
        count = 0

        while i < n and B[i] = value:
            count = count + 1
            i = i + 1

        append (value, count) to result

    return result
```

Trong mã giả, `MERGE-SORT` là một phép sắp xếp so sánh có thời gian worst-case `Θ(n log n)` và bộ nhớ phụ `Θ(n)`. Có thể thay bằng heapsort nếu muốn giảm bộ nhớ phụ xuống `O(1)` nhưng cần dùng một thuật toán khác có cùng bảo đảm thời gian worst-case.

### Cài đặt Python minh họa

```python
def frequency_report(values):
    ordered = sorted(values)
    result = []
    i = 0

    while i < len(ordered):
        value = ordered[i]
        count = 0

        while i < len(ordered) and ordered[i] == value:
            count += 1
            i += 1

        result.append((value, count))

    return result
```

Ví dụ:

```python
assert frequency_report([5, -2, 5, 0, -2, 7, 5, 0, -2]) == [
    (-2, 3), (0, 2), (5, 3), (7, 1)
]
assert frequency_report([]) == []
assert frequency_report([4, 4, 4]) == [(4, 3)]
assert frequency_report([-3, 8, 0]) == [(-3, 1), (0, 1), (8, 1)]
```

`sorted` trong Python dùng Timsort, một thuật toán sắp xếp so sánh ổn định với worst-case `O(n log n)` và có thể tận dụng các đoạn đã có thứ tự. Phân tích tổng quát ở các phần sau dùng cận worst-case của một comparison sort.

## 4. Chứng minh tính đúng đắn

Ta tách chứng minh thành hai phần: sắp xếp tạo ra một hoán vị không làm mất hoặc thêm phần tử; bước gom nhóm đếm chính xác từng giá trị trong dãy đã sắp.

### Bổ đề 1: sắp xếp bảo toàn đa tập phần tử

Một thuật toán sắp xếp đúng trả về dãy `B` thỏa:

1. `B` có đúng `n` phần tử.
2. Mỗi phần tử trong `A` xuất hiện trong `B` với cùng số lần.
3. `B` không giảm: `B[i] ≤ B[i+1]` với mọi chỉ số hợp lệ.

Vì vậy, số lần xuất hiện của mỗi giá trị trong `A` và `B` là như nhau.

### Bất biến vòng lặp của bước gom nhóm

Ở đầu mỗi vòng lặp ngoài với chỉ số `i`, bất biến là:

- `result` chứa chính xác một cặp cho mỗi giá trị phân biệt trong đoạn `B[0..i-1]`.
- Mỗi cặp đã ghi có tần suất chính xác trong đoạn đó.
- Các giá trị trong `result` tăng nghiêm ngặt.
- Mọi phần tử trong `B[i..n-1]` chưa được xử lý.

**Khởi tạo:** Khi `i=0`, đoạn đã xử lý rỗng và `result=[]`. Cả bốn mệnh đề đều đúng.

**Duy trì:** Lấy `value=B[i]`. Do `B` đã không giảm, tất cả phần tử bằng `value` liên tiếp bắt đầu tại `i`. Vòng lặp trong đếm đến phần tử đầu tiên lớn hơn `value` hoặc hết dãy. Nó tăng `count` đúng một lần cho mỗi phần tử bằng `value`, sau đó đặt `i` ngay sau nhóm đó. Nhóm vừa xử lý chưa xuất hiện trong phần đã xử lý trước đó, nên việc thêm `(value,count)` tạo đúng một bản ghi. Mọi giá trị trong nhóm không lớn hơn giá trị ở nhóm tiếp theo, và vì nhóm tiếp theo khác giá trị nên thứ tự tăng nghiêm ngặt được giữ.

**Kết thúc:** Chỉ số `i` tăng ít nhất một sau mỗi vòng lặp ngoài và không vượt quá `n`, nên vòng lặp kết thúc. Khi `i=n`, toàn bộ `B` đã được xử lý. Theo bất biến, `result` có đúng một cặp cho mỗi giá trị phân biệt và tần suất chính xác. Bổ đề 1 cho biết các tần suất đó cũng chính là tần suất trong `A`.

Do đó, thuật toán trả về đúng báo cáo được đặc tả.

## 5. Phân tích thời gian theo n và u

Gọi `n` là số phần tử đầu vào và `u` là số giá trị phân biệt.

### Chi phí sắp xếp

Merge sort thực hiện:

\[
T_{sort}(n)=\Theta(n\log n)
\]

trong worst-case, best-case theo mô hình merge sort chuẩn và average-case đều có cùng bậc.

### Chi phí gom nhóm

Chỉ số `i` bắt đầu từ `0` và tăng đúng một lần cho mỗi phần tử. Tổng số lần thực hiện thân vòng lặp trong trên toàn bộ các nhóm là `n`; vòng lặp ngoài chạy đúng `u` lần. Vì vậy:

\[
T_{scan}(n,u)=\Theta(n+u)=\Theta(n)
\]

do `u≤n`.

### Tổng thời gian

\[
T(n,u)=\Theta(n\log n)+\Theta(n+u)
\]

Với `n≥2`, số hạng sắp xếp chi phối:

\[
\boxed{T(n,u)=\Theta(n\log n)}
\]

Kết quả không phụ thuộc đáng kể vào `u` đối với lời giải cơ sở: ngay cả khi tất cả phần tử giống nhau (`u=1`), thuật toán vẫn sắp xếp toàn bộ `n` phần tử.

## 6. Phân tích bộ nhớ

Với merge sort chuẩn trên mảng:

- Dãy đầu vào hoặc bản sao: `Θ(n)` từ máy.
- Vùng đệm khi trộn: `Θ(n)` từ máy.
- Kết quả: `Θ(u)` cặp.
- Biến vòng lặp và biến đếm: `O(1)` từ máy, nếu bộ đếm vừa một từ.

Tổng bộ nhớ phụ ngoài dữ liệu đầu vào là `Θ(n+u)=Θ(n)` nếu phải giữ vùng đệm và kết quả. Nếu đầu ra được ghi tuần tự ra tệp hoặc stream, có thể không cần giữ toàn bộ `u` cặp trong RAM; khi đó vùng đệm đầu ra có thể được giới hạn, nhưng merge sort vẫn cần vùng đệm `Θ(n)`.

Nếu dùng heapsort tại chỗ, bộ nhớ phụ của thuật toán sắp xếp là `O(1)` (không tính đầu vào), nhưng nếu vẫn giữ toàn bộ kết quả trong danh sách thì cần `Θ(u)` bộ nhớ. Nếu xuất từng nhóm ra stream, có thể giảm phần bộ nhớ kết quả.

## 7. Cận dưới và khi nào lời giải cơ sở là tối ưu

Trong mô hình sắp xếp so sánh, xét trường hợp mọi `n` giá trị đều phân biệt. Đầu ra khi đó chứa toàn bộ `n` giá trị theo thứ tự tăng. Có `n!` hoán vị đầu vào khác nhau; một thuật toán đúng phải phân biệt được chúng.

Mỗi phép so sánh giữa hai khóa phân biệt có tối đa hai kết quả. Cây quyết định nhị phân cần ít nhất `n!` lá, nên chiều cao `h` thỏa:

\[
2^h\geq n!\quad\Longrightarrow\quad
h\geq\log_2(n!)=\Omega(n\log n)
\]

Do đó mọi thuật toán sắp xếp so sánh đều cần `Ω(n log n)` phép so sánh trong worst-case. Lời giải cơ sở dùng `O(n log n)` thời gian, nên:

\[
OPT_{comparison}(n)=\Theta(n\log n)
\]

Lời giải đạt tối ưu tiệm cận trong mô hình so sánh. Cận này không áp dụng nguyên trạng cho mọi mô hình khóa: với số nguyên 64 bit, radix sort có thể khai thác biểu diễn cố định để đạt số lượt tuyến tính theo `n` với số lượt cố định.

Ngoài ra, mọi thuật toán phải đọc dữ liệu đầu vào trong trường hợp tổng quát, nên có cận `Ω(n)` lần đọc; phải xuất `u` cặp nên có cận `Ω(u)` thao tác ghi. Hai cận này hữu ích nhưng yếu hơn cận `Ω(n log n)` của comparison sorting khi mọi khóa phân biệt.

## 8. Phương án thay thế: bảng băm rồi sắp xếp u khóa

Nếu số giá trị phân biệt `u` nhỏ hơn nhiều so với `n`, ta có thể đếm tần suất bằng bảng băm:

1. Duyệt từng giá trị `x` trong đầu vào.
2. Tăng `count[x]` trong bảng băm; nếu chưa có khóa thì thêm khóa với tần suất `1`.
3. Lấy `u` khóa phân biệt từ bảng.
4. Sắp xếp `u` khóa theo thứ tự tăng.
5. Xuất mỗi khóa cùng tần suất tương ứng.

### Mã giả

```text
HASH-FREQUENCY-REPORT(A):
    freq = empty hash map

    for x in A:
        if x is in freq:
            freq[x] = freq[x] + 1
        else:
            freq[x] = 1

    keys = all keys in freq
    SORT(keys)

    result = empty list
    for x in keys:
        append (x, freq[x]) to result

    return result
```

Với giả định hàm băm phân phối tốt và hệ số tải được kiểm soát, thao tác tra cứu/cập nhật có thời gian kỳ vọng `O(1)`. Khi đó:

\[
\mathbb{E}[T(n,u)]=O(n+u\log u)
\]

Trong trường hợp xấu, nếu nhiều khóa va chạm vào cùng một bucket và xử lý bucket tuyến tính, bước đếm có thể tốn `O(n²)`. Tổng worst-case là:

\[
T_{worst}(n,u)=O(n^2+u\log u)
\]

Đây là đánh đổi giữa hiệu năng kỳ vọng và bảo đảm worst-case. Nếu đầu vào do đối thủ kiểm soát, cần dùng hàm băm ngẫu nhiên có bảo đảm phù hợp, cấu trúc chống va chạm hoặc chọn lời giải sắp xếp so sánh có worst-case rõ ràng.

### Khi nào phương án băm có lợi?

Nếu `u≪n`, chi phí `n+u log u` có thể thấp hơn `n log n`. Ví dụ, nếu chỉ có `u=100` mã khác nhau trong hàng triệu bản ghi, ta đếm bằng bảng băm rồi chỉ sắp xếp 100 khóa.

Nếu mọi giá trị đều khác nhau (`u=n`), thời gian kỳ vọng trở thành `O(n+n log n)=O(n log n)`, không cải thiện bậc so với sắp xếp toàn bộ. Với dữ liệu có nhiều trùng, phương án băm có thể tiết kiệm so sánh nhưng sử dụng bộ nhớ cho bảng và phụ thuộc giả định hashing.

## 9. Độ phức tạp bit của bài toán

Đặc tả quy định khóa là số nguyên có dấu 64 bit. Trong mô hình word-RAM có từ đủ chứa 64 bit, một phép so sánh hai khóa, một phép tra cứu khóa cố định độ rộng hoặc tăng bộ đếm vừa từ có thể được mô hình hóa là `O(1)`.

Nếu chuyển sang số nguyên có độ dài tùy ý `b` bit:

- So sánh hai khóa có thể tốn `O(b)` thao tác bit.
- Sao chép hoặc di chuyển một khóa tốn `O(b)` bit.
- Merge sort thực hiện `O(n log n)` phép so sánh và di chuyển, nên một cận bit đơn giản là `O(nb log n)` khi mọi khóa dài tối đa `b` bit.
- Tần suất tối đa là `n`, cần `O(log n)` bit để biểu diễn.

Do đó, không nên mặc định một phép so sánh hoặc sao chép số nguyên tùy ý có chi phí hằng số. Với khóa 64 bit cố định, `64` là hằng số của mô hình; với độ dài khóa thay đổi theo đầu vào, phải giữ tham số `b` trong phân tích.

## 10. Lựa chọn radix sort cho khóa 64 bit

Vì khóa có độ rộng cố định 64 bit, có thể dùng radix sort theo từng byte. Mỗi khóa được xem như 8 chữ số, mỗi chữ số có 256 giá trị. Với số nguyên có dấu, cần ánh xạ thứ tự có dấu sang thứ tự không dấu phù hợp, chẳng hạn đảo bit dấu trước khi xử lý các byte.

Một lượt counting sort ổn định theo một byte tốn `O(n+256)`. Thực hiện 8 lượt:

\[
T(n)=O(8(n+256))=O(n)
\]

Vì số lượt và kích thước bảng đếm đều là hằng số, radix sort có thời gian tuyến tính theo `n` trong mô hình word-RAM cho khóa 64 bit. Bộ nhớ phụ là `O(n+256)=O(n)`.

Sau radix sort, vẫn dùng cùng bước quét gom nhóm `O(n)` để tạo báo cáo. Phương án này không mâu thuẫn với cận dưới `Ω(n log n)` của comparison sorting vì nó khai thác từng byte của biểu diễn khóa thay vì chỉ hỏi thứ tự giữa hai khóa.

Nếu độ rộng khóa là `b` bit và xử lý `r` bit mỗi lượt, số lượt xấp xỉ `ceil(b/r)`, nên chi phí có dạng `O((n+2^r)ceil(b/r))`. Khi `b` thay đổi, số lượt không còn là hằng số; cần đưa `b` vào phân tích.

## 11. Tính khấu hao khi xây dựng danh sách kết quả

Trong bước gom nhóm hoặc xuất khóa, ta thêm `u` cặp vào một mảng động. Nếu mảng động tăng dung lượng bằng cách nhân đôi khi đầy, một lần thêm riêng lẻ có thể phải cấp phát vùng mới và sao chép nhiều phần tử, tốn `Θ(u)` thời gian tại thời điểm resize.

Tuy nhiên, với chiến lược nhân đôi dung lượng, tổng số phần tử được sao chép qua `u` lần append là:

\[
1+2+4+\cdots+2^k<2u
\]

Do đó tổng chi phí append là `O(u)`, tương ứng chi phí khấu hao `O(1)` cho mỗi lần thêm. Điều này giải thích vì sao một lần append có thể đắt nhưng cả chuỗi append vẫn tuyến tính.

Kết luận phụ thuộc chiến lược tăng dung lượng. Nếu mỗi lần append chỉ tăng thêm một ô và phải sao chép toàn bộ mảng, tổng số phần tử sao chép có thể là `Θ(u²)`.

## 12. Khả năng song song hóa

Với lời giải sắp xếp rồi gom nhóm, có thể phân tích song song theo hai giai đoạn:

1. Sắp xếp song song bằng merge sort song song.
2. Sau khi sắp xếp, xác định biên giữa các nhóm giá trị bằng nhau và tính tần suất.

Với một merge sort song song work-efficient dùng phép merge song song:

\[
W(n)=\Theta(n\log n)
\]

và nếu span của phép merge là `Θ(log n)`:

\[
S(n)=S(n/2)+\Theta(\log n)=\Theta(\log^2 n)
\]

Parallelism:

\[
\frac{W}{S}=\Theta\left(\frac{n\log n}{\log^2 n}\right)
 =\Theta\left(\frac{n}{\log n}\right)
\]

Với `P` bộ xử lý, cận dưới thời gian là:

\[
T_P=\Omega\left(\max\left(\frac{n\log n}{P},\log^2 n\right)\right)
\]

Lịch greedy trong mô hình work-span có cận trên `O(n log n/P + log² n)`. Sau khi sắp xếp, bước gom nhóm có thể được song song hóa bằng cách tìm các vị trí đầu/cuối của từng đoạn bằng nhau; cần xử lý cẩn thận trường hợp một nhóm cắt qua ranh giới phân vùng.

Nếu phép merge ở mỗi nút vẫn chạy tuần tự, span của merge sort có thể là `Θ(n)`, dù hai lời gọi đệ quy chạy song song. Vì vậy, muốn đạt span thấp phải song song hóa cả thao tác kết hợp, không chỉ các lời gọi con.

Trong triển khai thực tế, tạo task, đồng bộ, di chuyển dữ liệu và ghi kết quả có thể làm mất lợi ích lý thuyết. Cần đo trên số lõi khác nhau và so sánh work cùng span với thời gian thực.

## 13. Thiết kế benchmark cho ba phương án

So sánh ít nhất ba cách:

- Merge sort rồi quét nhóm: bảo đảm worst-case `O(n log n)` trong mô hình so sánh.
- Hash map đếm rồi sắp xếp `u` khóa: kỳ vọng `O(n+u log u)` dưới giả định hashing.
- Radix sort 64 bit rồi quét nhóm: `O(n)` với số lượt cố định trong mô hình word-RAM.

### Bộ dữ liệu cần thử

| Bộ dữ liệu | Đặc điểm | Điều cần quan sát |
|---|---|---|
| Tất cả khác nhau | `u=n` | Chi phí sắp xếp khóa và overhead hashing |
| Tất cả giống nhau | `u=1` | Lợi ích của gom tần suất trước khi sắp xếp khóa |
| Ít giá trị | `u≪n` | Hiệu quả của hash map rồi sort `u` khóa |
| Phân bố đều | Nhiều khóa, tần suất tương đối cân bằng | Hiệu năng trung bình trên dữ liệu đa dạng |
| Phân bố lệch | Một vài khóa chiếm phần lớn dữ liệu | Chi phí đếm và kích thước đầu ra nhỏ |
| Đã có thứ tự | Dữ liệu tăng dần | Khả năng tận dụng run có sẵn của một số sort |
| Đảo ngược | Dữ liệu giảm dần | Hành vi trên cấu trúc đối nghịch với thứ tự đầu ra |

Với bảng băm, nên thêm kiểm thử va chạm hoặc đầu vào có chủ đích nếu mô hình đe dọa cho phép đối thủ chọn khóa. Với radix sort, cần kiểm thử số âm, số dương lớn và giá trị biên của kiểu 64 bit để xác nhận phép biến đổi thứ tự đúng.

### Quy trình đo

1. Sinh dữ liệu trước benchmark nếu mục tiêu là đo riêng thuật toán.
2. Dùng cùng một bản sao đầu vào cho từng thuật toán.
3. Chạy warm-up nếu runtime có JIT hoặc cache ảnh hưởng lớn.
4. Lặp lại nhiều lần và báo cáo trung vị cùng độ phân tán.
5. Đo riêng thời gian, peak memory và nếu có thể số phép so sánh/va chạm.
6. Xác minh mọi đầu ra bằng một bộ kiểm tra độc lập.
7. Ghi rõ CPU, RAM, compiler/interpreter, phiên bản thư viện và cờ tối ưu.
8. Thay đổi `n` và `u` độc lập khi có thể, để tách ảnh hưởng kích thước khỏi mức độ trùng lặp.

Benchmark cho biết triển khai chạy ra sao trong miền đo. Nó không chứng minh cận tiệm cận; kết luận về `O`, `Ω`, `Θ` vẫn cần lập luận toán học trong mô hình đã nêu.

## 14. Kiểm tra đầu ra độc lập

Một bộ kiểm tra có thể xác minh các điều kiện sau:

```python
def verify_report(values, report):
    expected = {}
    for x in values:
        expected[x] = expected.get(x, 0) + 1

    expected_report = sorted(expected.items())
    return report == expected_report
```

Bộ kiểm tra trên dùng dictionary và sort để tạo đáp án tham chiếu. Với dữ liệu kiểm thử vừa phải, cách này đơn giản và dễ kiểm tra. Khi đánh giá thuật toán chính, không tính chi phí của bộ kiểm tra vào thời gian benchmark nếu mục tiêu là đo riêng lời giải; nhưng phải chạy nó ngoài vùng đo để xác nhận tính đúng.

Các ca biên nên có:

- `n=0`.
- `n=1`.
- Tất cả phần tử bằng nhau.
- Tất cả phần tử khác nhau.
- Có số âm, `0`, số dương.
- Giá trị nhỏ nhất và lớn nhất của số nguyên có dấu 64 bit.
- Một giá trị xuất hiện `n` lần.
- Số lượng phần tử đủ lớn để kiểm tra tràn bộ đếm hoặc chỉ số trong ngôn ngữ có kiểu giới hạn.

## 15. Bài tập cho người học

Hãy hoàn thành các nhiệm vụ sau trước khi xem phần gợi ý:

1. Viết lại đặc tả đầu vào/đầu ra theo dạng tiền điều kiện và hậu điều kiện.
2. Chứng minh thuật toán sắp xếp rồi gom nhóm đúng bằng bất biến vòng lặp.
3. Tính thời gian worst-case và bộ nhớ phụ theo `n` và `u`.
4. Chứng minh cận dưới `Ω(n log n)` trong mô hình so sánh khi mọi khóa phân biệt.
5. So sánh merge sort, hash map rồi sort khóa, và radix sort 64 bit; ghi rõ mô hình và giả định của từng phương án.
6. Nếu chỉ có `u=10` giá trị phân biệt trong `n=10^7` bản ghi, giải thích vì sao bảng băm có thể giảm chi phí sắp xếp.
7. Giải thích vì sao bảng băm có thời gian kỳ vọng tốt nhưng vẫn có worst-case xấu nếu va chạm tập trung.
8. Phân tích chi phí append amortized khi lưu `u` cặp vào mảng động nhân đôi dung lượng.
9. Đề xuất work và span cho phiên bản merge sort song song; giải thích vai trò của phép merge.
10. Thiết kế benchmark tách ảnh hưởng của `n` và `u`, nêu các phép đo và ca kiểm thử bắt buộc.
11. Nếu khóa là số nguyên tùy ý `b` bit thay vì 64 bit, sửa phân tích bit complexity.
12. Nêu điều gì có thể kết luận từ benchmark và điều gì cần chứng minh toán học.

## 16. Gợi ý đáp án và lập luận kỳ vọng

### Tiền điều kiện và hậu điều kiện

Tiền điều kiện: `n≥0`, `A` có đúng `n` phần tử, mỗi phần tử thuộc miền số nguyên có dấu 64 bit. Hậu điều kiện: kết quả là dãy `(v_i,c_i)` có `v_1<...<v_u`, mỗi giá trị phân biệt trong `A` xuất hiện đúng một lần, `c_i` bằng số lần xuất hiện của `v_i`, và `Σc_i=n`.

### Độ phức tạp lời giải cơ sở

Sắp xếp tốn `Θ(n log n)`, quét và gom nhóm tốn `Θ(n)`, nên tổng là `Θ(n log n)` worst-case. Merge sort cần `Θ(n)` bộ nhớ phụ; danh sách kết quả cần `Θ(u)` phần tử. Với `u≤n`, tổng phụ là `Θ(n)`.

### Cận dưới

Khi mọi giá trị phân biệt, đầu ra yêu cầu thứ tự đầy đủ. Cây quyết định so sánh có ít nhất `n!` lá, nên worst-case cần `Ω(log(n!))=Ω(n log n)` phép so sánh. Vì merge sort đạt `O(n log n)`, lời giải tối ưu tiệm cận trong mô hình comparison sorting.

### Phương án băm

Đếm tần suất kỳ vọng `O(n)` nếu thao tác hash có kỳ vọng `O(1)` và giả định phân phối phù hợp. Sắp xếp `u` khóa tốn `O(u log u)`. Tổng kỳ vọng `O(n+u log u)`. Nếu mọi khóa khác nhau, `u=n`; nếu chỉ có ít khóa, chi phí sort nhỏ. Worst-case của bảng băm có thể là `O(n²)` với va chạm tập trung trong cách cài đặt chaining đơn giản.

### Radix sort

Với khóa cố định 64 bit, 8 lượt xử lý byte (mỗi lượt bảng đếm 256 phần tử) có thời gian `O(n)` và bộ nhớ `O(n)`. Phải ánh xạ số có dấu sao cho thứ tự byte tương ứng với thứ tự số; một cách là đảo bit dấu trước khi radix sort theo biểu diễn unsigned.

### Song song

Với merge sort song song có merge work `Θ(n)`, span `Θ(log n)`: `W=Θ(n log n)`, `S=Θ(log² n)`. Cận thời gian với `P` bộ xử lý là `Ω(max(n log n/P, log² n))` và lịch greedy có cận `O(n log n/P+log² n)` trong mô hình work-span lý tưởng.

### Benchmark

Phải thay đổi `n` và `u` độc lập, kiểm soát phân bố, lặp phép đo, báo cáo median/dispersion, kiểm tra đầu ra và ghi môi trường. Một mô hình khớp tốt chỉ mô tả dữ liệu trong miền đo; nó không chứng minh cận tiệm cận.

## 17. Tiêu chí tự đánh giá

| Tiêu chí | Đạt yêu cầu khi |
|---|---|
| Đặc tả | Nêu rõ miền dữ liệu, trường hợp rỗng, trùng lặp và thứ tự đầu ra |
| Tính đúng | Có chứng minh bảo toàn phần tử và đếm đúng từng nhóm |
| Thời gian | Phân tích riêng sort, scan và tổng theo `n,u` |
| Bộ nhớ | Nêu vùng đệm, đầu ra và giả định lưu trữ |
| Cận dưới | Nêu đúng mô hình comparison sorting và điều kiện mọi khóa phân biệt |
| Xác suất | Phân biệt kỳ vọng của hashing với worst-case |
| Độ phức tạp bit | Nêu rõ khác biệt giữa khóa 64 bit và số nguyên tùy ý |
| Khấu hao | Giải thích tổng chi phí resize và phí append amortized |
| Song song | Tính work/span, không cộng span của các nhánh độc lập |
| Thực nghiệm | Có bộ dữ liệu, phép đo lặp, kiểm tra đúng và giới hạn kết luận |

## 18. Những lỗi thường gặp

- **Không định nghĩa rõ đầu ra:** dễ bỏ sót thứ tự tăng, giá trị trùng hoặc trường hợp rỗng.
- **Chỉ kiểm tra tổng tần suất:** tổng đúng chưa bảo đảm từng khóa được đếm đúng.
- **Quên số âm khi dùng radix sort:** thứ tự unsigned thô không trùng thứ tự signed.
- **Khẳng định hash map luôn `O(1)`:** đó thường là thời gian kỳ vọng dưới giả định hashing, không phải worst-case vô điều kiện.
- **Áp dụng cận comparison sorting cho radix sort:** radix khai thác biểu diễn khóa và thuộc mô hình khác.
- **Bỏ qua `u`:** có thể bỏ lỡ lợi ích của việc chỉ sắp xếp các khóa phân biệt.
- **Coi một lần append luôn `O(1)` worst-case:** resize có thể tốn tuyến tính, dù chi phí amortized là hằng số.
- **Chỉ song song hóa lời gọi đệ quy:** phép merge tuần tự có thể giữ span ở mức tuyến tính.
- **Đọc benchmark như chứng minh:** dữ liệu thực nghiệm hữu hạn không chứng minh cận tiệm cận.
- **Không xác minh kết quả:** tốc độ không có ý nghĩa nếu đầu ra sai.

## 19. Kết luận thực hành

Một lời giải phân tích hoàn chỉnh bắt đầu từ đặc tả có thể kiểm tra, tiếp tục bằng thuật toán có chứng minh đúng, rồi phân tích riêng thời gian, bộ nhớ và mô hình số học. Với bài toán báo cáo tần suất, sắp xếp rồi gom nhóm cho bảo đảm worst-case `Θ(n log n)` trong mô hình so sánh; bảng băm rồi sắp xếp `u` khóa có thời gian kỳ vọng `O(n+u log u)` dưới giả định hashing; radix sort có thể đạt `O(n)` khi khóa có độ rộng cố định và mô hình cho phép khai thác từng chữ số.

Không có một lựa chọn tốt nhất cho mọi ràng buộc. Cần chọn theo miền khóa, tỷ lệ trùng lặp, yêu cầu worst-case, bộ nhớ, khả năng song song và môi trường triển khai. Phân tích lý thuyết giải thích giới hạn tăng trưởng; benchmark kiểm tra hằng số và overhead trong thực tế. Một báo cáo tốt nêu rõ giả định của từng kết luận và không biến kết quả kỳ vọng, cận worst-case hay quan sát thực nghiệm thành cùng một loại bảo đảm.
