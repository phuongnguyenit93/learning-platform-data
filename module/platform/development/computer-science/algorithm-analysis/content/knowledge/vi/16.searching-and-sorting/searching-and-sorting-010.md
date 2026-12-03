# Counting sort theo số phần tử và miền giá trị

Counting sort sắp xếp các khóa nguyên trong một miền giá trị hữu hạn bằng cách đếm số lần xuất hiện của từng giá trị. Thay vì so sánh từng cặp phần tử, thuật toán tạo một mảng đếm có một ô cho mỗi giá trị có thể xuất hiện, rồi dùng tần suất hoặc tổng tích lũy để dựng dãy đã sắp xếp.

Thời gian chạy của counting sort phụ thuộc vào cả số phần tử `n` và độ rộng miền giá trị `U`. Với `U=max-min+1`, cận thời gian thường là `Θ(n+U)`. Vì vậy, thuật toán có thể tuyến tính khi miền giá trị hẹp so với số phần tử, nhưng có thể tốn nhiều thời gian và bộ nhớ nếu miền giá trị rất rộng. Bài học này giải thích hai phiên bản counting sort, cách tính chi phí theo `n` và `U`, cách xử lý khóa âm, tính ổn định và các điều kiện khiến thuật toán phù hợp.

## 1. Ý tưởng đếm tần suất

Giả sử đầu vào gồm `n` số nguyên nằm trong miền từ `min` đến `max`. Độ rộng miền là:

\[
U=max-min+1.
\]

Ta tạo mảng `count` có `U` ô. Giá trị `x` được ánh xạ vào chỉ số:

\[
index(x)=x-min.
\]

Khi duyệt đầu vào, mỗi lần gặp `x`, tăng `count[x-min]` lên một. Sau khi đếm xong, `count[k]` cho biết số lần giá trị `min+k` xuất hiện.

Ví dụ, với:

```text
A = [4, 2, 2, 8, 3, 3, 1]
```

Ta có `min=1`, `max=8`, `U=8`. Bảng tần suất:

| Giá trị | Chỉ số trong count | Số lần xuất hiện |
|---:|---:|---:|
| 1 | 0 | 1 |
| 2 | 1 | 2 |
| 3 | 2 | 2 |
| 4 | 3 | 1 |
| 5 | 4 | 0 |
| 6 | 5 | 0 |
| 7 | 6 | 0 |
| 8 | 7 | 1 |

Chỉ cần đọc mảng đếm theo thứ tự chỉ số tăng dần và ghi lại mỗi giá trị đúng số lần xuất hiện, ta thu được:

```text
[1, 2, 2, 3, 3, 4, 8]
```

Phiên bản dựa trên tần suất này đủ để sắp xếp các giá trị đơn giản. Nếu mỗi phần tử là một bản ghi và cần giữ thứ tự tương đối của các bản ghi có khóa bằng nhau, ta dùng phiên bản ổn định với tổng tích lũy.

## 2. Counting sort bằng mảng tần suất

Phiên bản cơ bản gồm ba bước: khởi tạo mảng đếm, đếm tần suất và ghi các giá trị trở lại đầu ra theo thứ tự tăng dần.

```text
COUNTING-SORT-VALUES(A, n, min, max):
    U = max - min + 1
    count = array[0 .. U - 1] filled with 0

    for i = 0 to n - 1:
        count[A[i] - min] = count[A[i] - min] + 1

    output = empty array
    for k = 0 to U - 1:
        value = min + k
        repeat count[k] times:
            append value to output

    return output
```

### 2.1. Vì sao thuật toán đúng?

Sau vòng đếm, `count[k]` bằng chính xác số phần tử đầu vào có giá trị `min+k`, vì mỗi phần tử làm tăng đúng một ô tương ứng. Vòng ghi kết quả duyệt `k` từ nhỏ đến lớn và ghi giá trị `min+k` đúng `count[k]` lần. Do đó:

- Mọi giá trị đầu vào xuất hiện trong đầu ra đúng số lần.
- Không có giá trị mới được thêm vào.
- Các giá trị trong đầu ra không giảm.

Vì vậy, đầu ra là một hoán vị đã sắp xếp của đầu vào.

### 2.2. Độ phức tạp

Gọi `U=max-min+1`:

- Khởi tạo `count`: `Θ(U)`.
- Đếm `n` phần tử: `Θ(n)`.
- Duyệt `U` giá trị: `Θ(U)`.
- Ghi tổng cộng `n` phần tử: `Θ(n)`.

Tổng thời gian:

\[
T(n,U)=\Theta(U)+\Theta(n)+\Theta(U)+\Theta(n)
=\boxed{\Theta(n+U)}.
\]

Mảng đếm cần `Θ(U)` ô. Nếu đầu ra được tạo trong một mảng riêng, bộ nhớ phụ là `Θ(n+U)`; nếu chỉ tính mảng đếm và ghi trực tiếp các giá trị trở lại mảng đầu vào sau khi đã đếm xong, phần bộ nhớ phụ có thể là `Θ(U)`.

## 3. Counting sort ổn định bằng tổng tích lũy

Khi sắp xếp bản ghi theo khóa, ta thường muốn thuật toán ổn định (*stable*): nếu hai bản ghi có khóa bằng nhau, thứ tự tương đối của chúng trong đầu vào phải được giữ nguyên trong đầu ra.

Ví dụ:

```text
[(2, "A"), (1, "B"), (2, "C"), (1, "D")]
```

Sắp xếp ổn định theo khóa phải tạo ra:

```text
[(1, "B"), (1, "D"), (2, "A"), (2, "C")]
```

Hai bản ghi khóa `1` giữ thứ tự `B` trước `D`; hai bản ghi khóa `2` giữ thứ tự `A` trước `C`.

### 3.1. Từ tần suất sang vị trí kết thúc

Sau khi đếm tần suất, ta biến `count` thành tổng tích lũy:

\[
count[k]=\sum_{j=0}^{k}frequency[j].
\]

Khi đó `count[k]` cho biết số phần tử có khóa không lớn hơn `min+k`. Vì vậy, vị trí cuối cùng dành cho khóa đó trong mảng đầu ra là:

\[
position_{last}(k)=count[k]-1.
\]

Sau khi đặt một phần tử khóa `k` vào vị trí này, giảm `count[k]` đi một để phần tử cùng khóa trước đó được đặt vào vị trí ngay bên trái.

### 3.2. Mã giả ổn định

```text
STABLE-COUNTING-SORT(A, n, min, max):
    U = max - min + 1
    count = array[0 .. U - 1] filled with 0
    output = array[0 .. n - 1]

    for i = 0 to n - 1:
        k = A[i].key - min
        count[k] = count[k] + 1

    for k = 1 to U - 1:
        count[k] = count[k] + count[k - 1]

    for i = n - 1 downto 0:
        k = A[i].key - min
        position = count[k] - 1
        output[position] = A[i]
        count[k] = count[k] - 1

    return output
```

Vòng đặt phần tử duyệt đầu vào từ phải sang trái. Với hai bản ghi cùng khóa, bản ghi xuất hiện sau được đặt vào vị trí cuối dành cho khóa trước; bản ghi xuất hiện trước được đặt vào vị trí còn lại ở bên trái. Vì thế thứ tự tương đối được bảo toàn.

### 3.3. Minh họa tổng tích lũy

Với dữ liệu giá trị:

```text
A = [4, 2, 2, 8, 3, 3, 1]
```

Tần suất theo các giá trị từ `1` đến `8`:

```text
frequency = [1, 2, 2, 1, 0, 0, 0, 1]
```

Tổng tích lũy:

```text
count = [1, 3, 5, 6, 6, 6, 6, 7]
```

Ý nghĩa:

- `count[0]=1`: có một phần tử không lớn hơn `1`.
- `count[1]=3`: có ba phần tử không lớn hơn `2`.
- `count[2]=5`: có năm phần tử không lớn hơn `3`.
- `count[7]=7`: có bảy phần tử không lớn hơn `8`.

Khi đặt phần tử từ phải sang trái, ta nhận được dãy tăng dần. Nếu đầu vào chứa bản ghi, thao tác đặt phần tử giữ nguyên toàn bộ bản ghi thay vì chỉ ghi khóa.

## 4. Vì sao phải duyệt ngược để giữ ổn định?

Sau khi tính tổng tích lũy, `count[k]-1` là vị trí trống cuối cùng của nhóm khóa `k`. Duyệt đầu vào từ phải sang trái đảm bảo bản ghi xuất hiện sau được đặt ở vị trí sau bản ghi xuất hiện trước.

Nếu duyệt đầu vào từ trái sang phải nhưng vẫn dùng `count[k]-1` rồi giảm dần, bản ghi xuất hiện trước sẽ được đặt ở vị trí cuối, còn bản ghi xuất hiện sau được đặt ở vị trí trước nó. Thứ tự tương đối của các khóa bằng nhau bị đảo.

Có những biến thể ổn định khác với cách tính vị trí đầu và tăng con trỏ, nhưng cần chứng minh rõ thứ tự ghi. Với cách dùng tổng tích lũy ở trên, quy tắc đơn giản và an toàn là duyệt đầu vào từ phải sang trái.

## 5. Xử lý số nguyên âm

Counting sort không yêu cầu khóa phải không âm. Điều kiện là các khóa nguyên nằm trong một miền hữu hạn đủ nhỏ để cấp phát mảng đếm.

Giả sử:

```text
A = [-3, 2, -1, 2, 0, -3]
```

Ta có `min=-3`, `max=2`, nên `U=6`. Ánh xạ chỉ số:

\[
index(x)=x-(-3)=x+3.
\]

| Giá trị | Chỉ số đếm |
|---:|---:|
| -3 | 0 |
| -2 | 1 |
| -1 | 2 |
| 0 | 3 |
| 1 | 4 |
| 2 | 5 |

Kết quả là:

```text
[-3, -3, -1, 0, 2, 2]
```

Việc dịch miền bằng `min` giúp dùng mảng chỉ số không âm. Phép tính `max-min+1` phải được thực hiện bằng kiểu số đủ rộng để tránh tràn số khi hai đầu miền rất xa nhau.

## 6. Chi phí theo số phần tử và miền giá trị

Hai đại lượng quyết định chi phí của counting sort là:

- `n`: số phần tử đầu vào.
- `U`: số giá trị nguyên có thể xuất hiện trong miền từ `min` đến `max`.

Thời gian `Θ(n+U)` có thể được diễn giải theo quan hệ giữa hai đại lượng:

| Quan hệ | Thời gian | Nhận xét |
|---|---|---|
| `U=Θ(1)` | `Θ(n)` | Miền giá trị rất hẹp |
| `U=Θ(n)` | `Θ(n)` | Thời gian tuyến tính theo số phần tử |
| `U=Θ(n log n)` | `Θ(n log n)` | Chi phí khởi tạo/duyệt miền chi phối |
| `U=Θ(n²)` | `Θ(n²)` | Mảng đếm lớn hơn nhiều so với đầu vào |
| `U≫n` | `Θ(U)` | Không gian miền giá trị chi phối |

Ví dụ:

- Nếu có một triệu điểm số trong miền `0..100`, `U=101` nhỏ so với `n`; counting sort có thể rất hiệu quả.
- Nếu có một nghìn số nguyên 32-bit rải trên miền rộng gần `2^32`, mảng đếm trực tiếp có thể cần hàng tỷ ô dù đầu vào chỉ có một nghìn phần tử.

Do đó, không thể đánh giá counting sort chỉ bằng `n`. Cần xem miền giá trị thực tế và khả năng cấp phát `U` ô.

## 7. So sánh với sắp xếp dựa trên so sánh

Các thuật toán sắp xếp dựa trên so sánh có cận dưới worst-case `Ω(n log n)` trong mô hình comparison sort tổng quát. Counting sort không mâu thuẫn với cận dưới đó vì nó khai thác cấu trúc bổ sung: khóa là số nguyên trong miền hữu hạn và có thể dùng giá trị khóa làm chỉ số mảng.

Nếu `U=O(n)`, thời gian `Θ(n+U)` là `Θ(n)`, nhanh hơn bậc `n log n` của các comparison sort tổng quát. Nhưng khi `U` lớn, chi phí mảng đếm có thể khiến counting sort kém phù hợp.

| Thuật toán | Cơ sở sắp xếp | Thời gian điển hình | Điều kiện chính |
|---|---|---|---|
| Counting sort | Đếm từng khóa nguyên trong miền | `Θ(n+U)` | Miền giá trị hữu hạn, đủ nhỏ |
| Merge sort | So sánh và trộn | `Θ(n log n)` | Cần thứ tự so sánh |
| Heap sort | So sánh qua heap | `Θ(n log n)` worst-case | Cần thứ tự so sánh |
| Quick sort | Phân hoạch bằng so sánh | `Θ(n log n)` kỳ vọng với pivot phù hợp; `Θ(n²)` worst-case ở phiên bản cơ bản | Cần thứ tự so sánh |

Counting sort thường được dùng như một thành phần trong radix sort, nơi mỗi lượt sắp xếp ổn định theo một chữ số hoặc nhóm bit có miền nhỏ.

## 8. Bộ nhớ của hai phiên bản

### 8.1. Chỉ sắp xếp giá trị bằng tần suất

Nếu chỉ cần sắp xếp các giá trị và có thể ghi lại vào mảng đầu vào sau khi đếm xong, ta chỉ cần mảng `count` có `U` ô phụ. Bộ nhớ phụ là:

\[
S_{aux}(n,U)=\Theta(U).
\]

Việc ghi đè đầu vào an toàn vì toàn bộ tần suất đã được đọc và lưu trước khi bắt đầu ghi lại các giá trị.

### 8.2. Phiên bản ổn định cho bản ghi

Phiên bản ổn định cần:

- Mảng `count`: `Θ(U)` ô.
- Mảng `output`: `Θ(n)` vị trí để đặt các bản ghi.

Do đó bộ nhớ phụ là:

\[
S_{aux}(n,U)=\Theta(n+U).
\]

Nếu các bản ghi lớn, mảng đầu ra có thể lưu tham chiếu hoặc chỉ số thay vì sao chép toàn bộ bản ghi; nhưng vẫn cần `Θ(n)` vị trí để giữ thứ tự đầu ra.

## 9. Counting sort có ổn định không?

Phiên bản ghi lại theo tần suất chỉ xuất giá trị, không giữ thông tin về thứ tự của các bản ghi bằng khóa. Với các giá trị đơn giản, khái niệm ổn định không thể quan sát được nếu các phần tử bằng nhau hoàn toàn giống nhau.

Phiên bản dùng tổng tích lũy và duyệt ngược có thể ổn định cho bản ghi. Tính ổn định hữu ích khi:

- Sắp xếp nhiều khóa theo từng lượt.
- Radix sort cần mỗi lượt giữ thứ tự đã thiết lập ở các chữ số trước.
- Muốn bảo toàn thứ tự ban đầu của bản ghi có cùng khóa.

Ổn định là thuộc tính của cách đặt bản ghi, không chỉ là thuộc tính của mảng tần suất.

## 10. Các trường hợp biên và kiểm tra đầu vào

Một cài đặt đúng cần xử lý:

- **Mảng rỗng:** Không có `min` hoặc `max` để suy ra miền; trả về mảng rỗng ngay.
- **Một phần tử:** `U=1`, đầu ra giống đầu vào.
- **Mọi giá trị bằng nhau:** `min=max`, nên `U=1`; tần suất của ô duy nhất là `n`.
- **Có số âm:** Dùng độ lệch `x-min`.
- **Miền rất rộng:** Kiểm tra khả năng cấp phát và cân nhắc thuật toán khác.
- **Khóa ngoài miền đã khai báo:** Báo lỗi hoặc mở rộng miền theo chính sách rõ ràng; không truy cập ngoài mảng.
- **Tràn số khi tính `U`:** Dùng kiểu số đủ rộng và kiểm tra `max-min+1` trước khi cấp phát.
- **Giá trị đếm:** Mỗi ô đếm có thể đạt `n`, nên kiểu lưu phải biểu diễn được ít nhất `n`.

Nếu `min` và `max` chưa biết, có thể quét đầu vào một lần để tìm chúng. Bước này tốn `Θ(n)`, không làm thay đổi tổng bậc `Θ(n+U)`, nhưng cần lưu ý rằng đầu vào phải có thể duyệt hoặc truy cập lại khi đếm.

## 11. Khi nào counting sort không phù hợp?

Counting sort thường không phù hợp khi:

- Miền giá trị `U` lớn hơn nhiều so với số phần tử `n`.
- Khóa không phải số nguyên hoặc không có ánh xạ trực tiếp sang miền chỉ số hữu hạn.
- Không thể cấp phát mảng đếm đủ lớn.
- Dữ liệu có miền giá trị rộng, thưa và thay đổi khó dự đoán.
- Yêu cầu sắp xếp các đối tượng theo một thứ tự phức tạp không thể biểu diễn bằng khóa nguyên nhỏ.

Trong các trường hợp này, merge sort, heap sort, quick sort hoặc cấu trúc dữ liệu khác có thể phù hợp hơn. Nếu khóa rộng nhưng có cấu trúc chữ số, radix sort có thể chia khóa thành các phần nhỏ và dùng counting sort ổn định cho từng lượt.

## 12. Ví dụ phân tích đầy đủ

Giả sử cần sắp xếp `n=12.000` điểm số nguyên từ `0` đến `100`.

Ta có:

\[
U=100-0+1=101.
\]

Thời gian:

\[
T(n,U)=\Theta(12.000+101)=\Theta(12.101)=\Theta(n).
\]

Mảng đếm chỉ cần 101 ô; nếu dùng phiên bản ổn định, mảng đầu ra cần 12.000 vị trí. Counting sort có lợi vì miền điểm số rất hẹp so với số phần tử.

Ngược lại, nếu chỉ có `n=12.000` số nguyên nhưng miền từ `-2.000.000.000` đến `2.000.000.000`, thì:

\[
U=4.000.000.001.
\]

Mảng đếm trực tiếp cần hơn bốn tỷ ô. Chi phí này không hợp lý với đầu vào chỉ có 12.000 phần tử. Một thuật toán so sánh hoặc phương pháp tận dụng cấu trúc khác sẽ phù hợp hơn.

## 13. Quy trình chọn và phân tích counting sort

Khi cân nhắc counting sort, hãy thực hiện:

1. Xác định khóa sắp xếp có phải số nguyên không.
2. Tìm hoặc xác nhận `min` và `max` của miền hợp lệ.
3. Tính `U=max-min+1` bằng kiểu số đủ rộng.
4. So sánh `U` với `n` và ước lượng bộ nhớ mảng đếm.
5. Chọn phiên bản tần suất nếu chỉ cần sắp xếp giá trị; chọn tổng tích lũy nếu cần ổn định cho bản ghi.
6. Tính thời gian khởi tạo, đếm, tích lũy và ghi kết quả.
7. Tính bộ nhớ cho mảng đếm và mảng đầu ra nếu có.
8. Kiểm tra mảng rỗng, giá trị âm, miền rộng, tràn số và khóa ngoài miền.
9. Nêu rõ điều kiện để kết luận `Θ(n+U)` và so sánh với thuật toán thay thế.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng counting sort luôn là `Θ(n)`:** Chỉ đúng khi `U=O(n)`; cận tổng quát là `Θ(n+U)`.
- **Dùng `max` thay cho độ rộng miền:** Với khóa âm hoặc miền không bắt đầu từ `0`, phải tính `U=max-min+1`.
- **Bỏ qua chi phí khởi tạo mảng đếm:** Tạo và điền `U` ô bằng `0` tốn `Θ(U)`.
- **Nói phiên bản tần suất luôn ổn định:** Muốn ổn định cho bản ghi cần tính vị trí bằng tổng tích lũy và đặt phần tử đúng thứ tự.
- **Duyệt xuôi với công thức vị trí cuối rồi khẳng định ổn định:** Cách đó có thể đảo thứ tự các bản ghi cùng khóa.
- **Bỏ qua mảng đầu ra:** Phiên bản ổn định cần `Θ(n)` vị trí phụ.
- **Không kiểm tra miền khóa:** Khóa ngoài miền gây truy cập sai chỉ số.
- **Không kiểm tra tràn số:** `max-min+1` có thể vượt kiểu số đang dùng.
- **So sánh counting sort với comparison sort mà bỏ qua giả định:** Counting sort khai thác miền khóa hữu hạn, không hoạt động trên mọi kiểu khóa tổng quát.

## 15. Kết luận

Counting sort sắp xếp bằng cách đếm số lần xuất hiện của từng giá trị trong một miền nguyên hữu hạn. Nếu có `n` phần tử và miền rộng `U=max-min+1`, thời gian là `Θ(n+U)`, không chỉ phụ thuộc vào số phần tử. Khi `U=O(n)`, thuật toán có thời gian tuyến tính; khi `U` rất lớn, chi phí khởi tạo và lưu mảng đếm có thể khiến thuật toán không phù hợp.

Phiên bản tần suất đơn giản phù hợp khi chỉ cần sắp xếp giá trị. Phiên bản tổng tích lũy dùng mảng đầu ra và duyệt đầu vào từ phải sang trái để giữ ổn định cho bản ghi. Khi chọn counting sort, cần kiểm tra miền giá trị, xử lý khóa âm và biên, tính đủ chi phí khởi tạo cùng bộ nhớ đầu ra, rồi so sánh `n` với `U` trước khi kết luận thuật toán có lợi thế.
