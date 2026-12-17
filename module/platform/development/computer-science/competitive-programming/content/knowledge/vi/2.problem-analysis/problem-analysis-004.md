# Phân tích ví dụ và tự tạo tình huống nhỏ để kiểm chứng hiểu biết

Ví dụ mẫu là nơi thử cách hiểu đề trước khi viết thuật toán. Thay vì chỉ chạy chương trình để xem có in đúng con số cuối hay không, bạn nên giải thích được **mỗi phần của đầu vào biểu diễn gì, những đối tượng nào tạo nên đáp án và vì sao các đối tượng còn lại không được tính**.

Một ví dụ mẫu thường chưa đủ để phân biệt mọi cách hiểu sai. Vì vậy, bước tiếp theo là tự tạo những tình huống rất nhỏ, mỗi tình huống nhắm vào một điều khoản: liên tiếp hay không, đúng bằng hay không vượt, tính theo vị trí hay giá trị, có cho phép số 0 hay không.

Công việc này giúp phát hiện sớm hai lớp lỗi khác nhau:

- **Hiểu sai đề:** chương trình giải một bài toán khác với yêu cầu.
- **Thực hiện sai ý tưởng:** mô hình đã đúng nhưng thuật toán hoặc cài đặt bỏ sót, đếm trùng hay xử lý sai trạng thái.

Sau bài học, bạn cần có khả năng phân tích một ví dụ bằng tay, tạo ca phân biệt hai giả thuyết, xác định đáp án độc lập với chương trình đang kiểm tra và thu nhỏ một đầu vào gây sai. Các kỹ năng này hỗ trợ trực tiếp việc chọn thuật toán, cài đặt, kiểm thử và đọc kết quả từ hệ thống chấm.

## 1. Ví dụ mẫu cung cấp bằng chứng gì?

### 1.1. Ba việc có thể làm với một ví dụ

Một ví dụ mẫu giúp bạn:

1. **Kiểm tra cấu trúc dữ liệu:** số đầu tiên là số phần tử hay số bộ kiểm thử, chỉ số được đánh từ đâu, đầu ra gồm giá trị hay phương án.
2. **Kiểm tra ngữ nghĩa:** đối tượng nào được chọn, điều kiện nào khiến chúng hợp lệ, các trường hợp bằng nhau có được chấp nhận không.
3. **Truy vết thuật toán:** nếu thử một phương án giải, trạng thái phải biến đổi ra sao để tạo đáp án.

Ba việc này nên được thực hiện theo thứ tự. Nếu chưa hiểu tại sao đáp án mẫu là 4, việc sửa vòng lặp cho đến khi chương trình cũng in 4 có thể che giấu một mô hình sai.

### 1.2. Những điều không được suy từ mẫu

Nếu ví dụ mẫu chỉ chứa số dương, không thể kết luận đầu vào không có số 0. Nếu mẫu có ba phần tử, không thể kết luận độ phức tạp bậc hai là đủ nhanh. Nếu một đáp án mẫu có chỉ số bắt đầu nhỏ nhất, không thể tự suy rằng đề bắt buộc chọn phương án ấy khi hòa.

Nguồn xác định miền đầu vào và yêu cầu là phát biểu, định dạng cùng các ràng buộc của đề. Mẫu minh họa chúng, không tự bổ sung những bảo đảm chưa được nêu.

Một thuật toán đúng phải xử lý toàn bộ miền đầu vào hợp lệ. Chạy đúng mẫu chỉ xác nhận một số trường hợp; một phản ví dụ hợp lệ duy nhất đã đủ bác bỏ một thuật toán.

## 2. Ví dụ xuyên suốt: đếm đoạn có tổng đúng bằng K

### 2.1. Đề bài minh họa đầy đủ

Cho dãy `n` số nguyên không âm `a₁, a₂, …, aₙ` và số nguyên không âm `K`. Hãy đếm số **đoạn liên tiếp không rỗng** có tổng **đúng bằng** `K`.

Hai đoạn khác nhau nếu cặp chỉ số đầu và cuối khác nhau, kể cả khi các giá trị bên trong giống hệt nhau.

Giới hạn dùng trong bài học:

- `1 ≤ n ≤ 200 000`.
- `0 ≤ aᵢ ≤ 10⁹`.
- `0 ≤ K ≤ 10¹⁴`.
- Đầu vào có đúng một bộ dữ liệu.
- Dãy được giữ nguyên thứ tự; không được sắp xếp rồi xem đó là dãy ban đầu.

Đầu vào gồm `n K`, tiếp theo là `n` số của dãy. Đầu ra là một số nguyên: số đoạn thỏa điều kiện. Nếu không có đoạn nào, in `0`.

Một đoạn được biểu diễn bằng `(l,r)` và phải thỏa:

```text
1 ≤ l ≤ r ≤ n
a[l] + a[l+1] + ... + a[r] = K
```

Số cần in là số cặp `(l,r)` thỏa hai điều kiện này. Đề không yêu cầu in các đoạn, không yêu cầu tìm đoạn dài nhất và không cho phép chọn các phần tử rời rạc.

### 2.2. Ví dụ mẫu

```text
Input
5 3
1 2 1 2 0

Output
4
```

Trước khi nghĩ đến thuật toán nhanh, hãy liệt kê các đoạn có tổng 3:

| Cặp chỉ số | Các giá trị | Tổng |
|---|---|---:|
| `(1,2)` | `1,2` | 3 |
| `(2,3)` | `2,1` | 3 |
| `(3,4)` | `1,2` | 3 |
| `(3,5)` | `1,2,0` | 3 |

Đáp án bằng 4. Hai đoạn `(1,2)` và `(3,4)` có cùng dãy giá trị `1,2` nhưng là hai đoạn khác nhau vì ở các vị trí khác nhau.

Đoạn `(3,5)` cho thấy thêm phần tử 0 có thể tạo một đoạn mới mà không thay đổi tổng. Nếu chỉ tìm được ba đoạn đầu, bạn đã bỏ sót một trường hợp quan trọng.

### 2.3. Kiểm tra rằng danh sách đã đầy đủ

Liệt kê vài đoạn đúng chưa đủ để khẳng định không còn đoạn khác. Với dữ liệu nhỏ, có thể cố định đầu trái rồi tăng đầu phải đến cuối dãy:

| Đầu trái `l` | Các tổng khi `r` lần lượt từ `l` đến 5 | Đầu phải cho tổng 3 |
|---:|---|---|
| 1 | `1, 3, 4, 6, 6` | 2 |
| 2 | `2, 3, 5, 5` | 3 |
| 3 | `1, 3, 3` | 4 và 5 |
| 4 | `2, 2` | Không có |
| 5 | `0` | Không có |

Bảng xét mọi cặp `1 ≤ l ≤ r ≤ 5`, nên không bỏ sót đoạn. Tổng số đoạn không rỗng là `5 × 6 / 2 = 15`; trong đó có bốn đoạn đạt tổng yêu cầu.

Đây là cách dùng ví dụ để xác nhận ý nghĩa phép đếm. Nó chưa phải bằng chứng rằng một thuật toán tối ưu bất kỳ sẽ đếm đúng trên mọi dữ liệu.

## 3. Một quy trình đọc mẫu có thể lặp lại

### 3.1. Tách đầu vào thành các trường có nghĩa

Với mẫu trên, ghi rõ:

```text
n = 5                 → số phần tử
K = 3                 → tổng cần đạt
a = [1, 2, 1, 2, 0]  → dãy theo đúng thứ tự
```

Không đọc số 5 thành số bộ kiểm thử. Không coi số 3 là độ dài đoạn cần chọn. Nếu đề có nhiều bộ dữ liệu, tách mỗi bộ và chỉ rõ trạng thái phải khởi tạo lại ở đâu.

### 3.2. Tự tính kết quả trước khi xem chương trình

Dùng một cách trực tiếp, dễ giải thích: liệt kê, vẽ hình, lập bảng hoặc mô phỏng từng thao tác.

Với bài đếm đoạn, bảng các đầu trái đủ đơn giản để kiểm tra bằng tay. Với bài đường đi, có thể vẽ đồ thị nhỏ và liệt kê đường hợp lệ. Với bài xử lý truy vấn, có thể viết trạng thái sau từng thao tác.

Điểm chung là không dùng chính công thức hoặc chương trình đang bị nghi ngờ làm căn cứ duy nhất cho đáp án mong đợi.

### 3.3. Gắn mỗi chi tiết với một điều khoản

Sau khi có đáp án mẫu, hỏi:

- Đoạn `(3,5)` được tính vì điều khoản nào? Vì số 0 hợp lệ và tổng vẫn bằng `K`.
- Đoạn `(1,2)` và `(3,4)` có bị gộp không? Không, đề phân biệt theo chỉ số.
- Có tính đoạn rỗng không? Không, ứng viên phải có `l ≤ r` và chứa ít nhất một phần tử.
- Có thể chọn vị trí 1 và 4 rồi bỏ vị trí 2, 3 không? Không, đó không phải đoạn liên tiếp.

Nếu một chi tiết chưa được mẫu thể hiện, tìm lại điều khoản và tạo thêm ca. Đừng chờ hệ thống chấm mới phát hiện cách hiểu còn thiếu.

### 3.4. Sau đó mới truy vết một thuật toán dự kiến

Viết tên và ý nghĩa của trạng thái, chẳng hạn:

```text
right: vị trí vừa đưa vào xử lý
left: đầu trái đang được xét
total: tổng của phạm vi nào?
answer: số đoạn đã được đếm, thuộc phạm vi nào?
```

Nếu không nói được `answer` đã bao gồm những đoạn nào sau mỗi bước, rất khó xác định thuật toán có đếm sót hay đếm lại.

Không chỉ ghi “biến tổng bằng 3”. Hãy ghi tổng đó thuộc đoạn nào, tại sao đoạn ấy được chấp nhận và cùng đầu phải có còn đoạn khác cần đếm không.

## 4. Tạo ca nhỏ để phân biệt hai cách hiểu

Một ca kiểm thử tốt thường bắt đầu bằng một câu hỏi cụ thể. Mục tiêu không phải tạo dữ liệu thật dài, mà là làm hai cách hiểu cho ra kết quả khác nhau.

### 4.1. Đúng bằng hay không vượt?

Đầu vào một phần tử `a = [1]`, `K = 1` không phân biệt được hai cách hiểu: cả tổng đúng bằng 1 và tổng không vượt 1 đều cho một đoạn.

Thay `K` thành 2:

```text
Input
1 2
1

Output đúng
0
```

Nếu đếm các đoạn có tổng không vượt 2, kết quả sẽ là 1. Ca mới nhỏ hơn một dòng suy luận dài và phân biệt trực tiếp hai giả thuyết.

### 4.2. Liên tiếp hay được bỏ phần tử ở giữa?

Chọn:

```text
Input
3 3
1 4 2

Output đúng
0
```

Không có đoạn liên tiếp nào có tổng 3. Nếu được chọn vị trí 1 và 3 rồi bỏ vị trí 2, ta có tổng `1+2=3`; nhưng đó là một đối tượng khác với đề bài.

Ca này kiểm tra việc giữ quan hệ kề nhau. Sắp xếp dữ liệu hoặc chọn các phần tử rời rạc sẽ làm đổi không gian đáp án.

### 4.3. Đếm theo vị trí hay theo giá trị?

Chọn `a = [1,1]`, `K = 1`. Đáp án là 2, gồm `(1,1)` và `(2,2)`.

Nếu chỉ đếm các dãy giá trị khác nhau, bạn có thể trả lời 1 vì cả hai cùng chứa giá trị `1`. Ca này giúp phát hiện việc dùng tập hợp để gộp những đoạn mà đề yêu cầu tính riêng.

### 4.4. Không rỗng có nghĩa gì khi K bằng 0?

Chọn `a = [0]`, `K = 0`. Đáp án là 1 vì đoạn một phần tử `(1,1)` hợp lệ.

Giá trị tổng bằng 0 không có nghĩa đoạn rỗng. Không được loại mọi trường hợp `K = 0`, và cũng không được tự cộng thêm một trường hợp “không chọn gì”.

Với `a = [1]`, `K = 0`, đáp án lại là 0. Hai ca này phân biệt điều kiện về tổng với điều kiện về số phần tử.

### 4.5. Một đầu phải có thể ứng với nhiều đoạn đúng không?

Chọn `a = [0,0]`, `K = 0`. Các đoạn đúng là:

```text
(1,1)
(1,2)
(2,2)
```

Đáp án bằng 3. Riêng đầu phải 2 có hai đầu trái hợp lệ là 1 và 2.

Đây là ca rất nhỏ để bác bỏ một cách đếm luôn cộng tối đa 1 cho mỗi đầu phải. Số 0 không chỉ là một giá trị biên của đầu vào; nó làm thay đổi số lượng ứng viên cùng đạt một tổng.

## 5. Phân biệt kiểm tra hiểu đề với kiểm tra thuật toán

### 5.1. Một cách hiểu đúng vẫn có thể dẫn đến thuật toán sai

Giả sử một thuật toán thử dùng cửa sổ và làm như sau:

```text
left = 0
total = 0
answer = 0

Với mỗi right tăng từ trái sang phải:
    thêm a[right] vào total
    trong khi left <= right và total > K:
        trừ a[left] khỏi total
        tăng left
    nếu left <= right và total == K:
        tăng answer đúng 1
```

Thuật toán này có thể cho kết quả đúng trên một số dãy dương, nhưng chưa đếm đúng mọi dãy không âm.

Truy vết trên `a = [0,0]`, `K = 0`, với chỉ số nội bộ từ 0:

| `right` | `left` | `total` | Số cộng thêm | `answer` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 2 |

Đáp án đúng là 3. Ở lượt thứ hai, có hai đoạn kết thúc tại vị trí đó, nhưng thuật toán chỉ cộng 1.

Phản ví dụ xác định một bước sai cụ thể: cách đếm số đầu trái cho cùng đầu phải. Nó không có nghĩa mọi thuật toán cửa sổ đều sai, cũng không có nghĩa đề không cho phép số 0.

### 5.2. Không sửa dữ kiện để cứu thuật toán

Sau khi gặp phản ví dụ, không được tự đổi “không âm” thành “dương” trong cách hiểu đề. Cần sửa thuật toán hoặc chọn phương án khác để xử lý đúng toàn bộ miền đã nêu.

Tương tự, không thể bỏ những đoạn giống giá trị nhau chỉ để khớp với một cấu trúc dữ liệu dễ cài đặt. Cấu trúc dữ liệu phải phục vụ mô hình; mô hình không thay đổi theo thuận tiện của mã nguồn.

### 5.3. Kiểm thử không thay thế chứng minh

Một ca nhỏ có thể bác bỏ thuật toán. Hàng nghìn ca không phát hiện lỗi vẫn chưa chứng minh thuật toán đúng trên toàn miền.

Sau khi sửa hướng giải, cần giải thích vì sao mọi đoạn hợp lệ được tính đúng một lần và không có đoạn không hợp lệ được tính. Kiểm thử và chứng minh có vai trò khác nhau: kiểm thử tìm trường hợp cụ thể gây sai; chứng minh bảo đảm lập luận áp dụng cho mọi đầu vào hợp lệ.

## 6. Xây bộ ca nhỏ có chủ đích

### 6.1. Lập bảng theo đặc điểm dữ liệu

Các dòng sau là những ca độc lập của bài đếm đoạn:

| Dãy `a` | `K` | Đáp án | Điểm cần kiểm tra |
|---|---:|---:|---|
| `[3]` | 3 | 1 | Đoạn một phần tử |
| `[3]` | 2 | 0 | Không có đáp án |
| `[0]` | 0 | 1 | Tổng 0 nhưng đoạn không rỗng |
| `[1]` | 0 | 0 | Không tự tính đoạn rỗng |
| `[1,1]` | 1 | 2 | Phân biệt theo vị trí |
| `[0,0]` | 0 | 3 | Nhiều đầu trái cùng hợp lệ |
| `[3,0,0]` | 3 | 3 | Các số 0 ở cuối mở rộng một đoạn |
| `[0,0,3]` | 3 | 3 | Các số 0 ở đầu tạo nhiều đầu trái |
| `[0,3,0]` | 3 | 4 | Cả hai phía đều có số 0 |
| `[1,2,3]` | 3 | 2 | Một đoạn dài và một đoạn một phần tử |
| `[1,4,2]` | 3 | 0 | Không được chọn rời rạc |
| `[1,1,1]` | 2 | 2 | Các đoạn đúng có thể chồng lấn |

Mỗi ca cần có lý do tồn tại. Mười ca đều là dãy tăng và có một đáp án có thể kém hữu ích hơn bốn ca đánh vào các điều kiện khác nhau.

### 6.2. Kiểm tra góc thay vì chỉ giá trị “điển hình”

Các ranh giới thường hữu ích gồm:

- Số phần tử nhỏ nhất.
- Không có đáp án, đúng một đáp án, nhiều đáp án.
- Phần tử bằng 0 và ngưỡng bằng 0.
- Tổng đúng bằng ngưỡng.
- Giá trị lặp.
- Đáp án nằm ở đầu, ở cuối hoặc phủ toàn bộ dãy.
- Các đối tượng hợp lệ chồng lấn nhau.

Nếu bài khác có số âm, đồ thị không liên thông hoặc cạnh trùng, chỉ tạo những ca đó khi miền đầu vào cho phép. Một đầu vào trái ràng buộc không phải phản ví dụ hợp lệ cho lời giải của bài đang xét.

### 6.3. Tách các ca độc lập khi chạy

Đề minh họa chỉ có một bộ dữ liệu. Muốn thử ba ca, hãy chạy chương trình ba lần với ba đầu vào riêng, trừ khi đã viết một công cụ bọc để thực hiện việc đó.

Không dán liên tiếp ba ca rồi cho rằng chương trình phải tự biết cách phân tách. Điều đó tạo một hợp đồng đầu vào khác với đề và có thể khiến bạn gán lỗi sai cho chương trình.

## 7. Viết lời giải đối chứng bằng định nghĩa

### 7.1. Liệt kê mọi ứng viên cho dữ liệu nhỏ

Để tránh sai sót khi tính tay nhiều ca, có thể viết một công cụ liệt kê trực tiếp các đoạn:

```python
def matching_segments(a, target):
    hits = []
    for left in range(len(a)):
        total = 0
        for right in range(left, len(a)):
            total += a[right]
            if total == target:
                hits.append((left + 1, right + 1))
    return hits

# Ví dụ đối chiếu cục bộ:
a = [1, 2, 1, 2, 0]
hits = matching_segments(a, 3)
print(len(hits))
print(hits)
```

Kết quả:

```text
4
[(1, 2), (2, 3), (3, 4), (3, 5)]
```

Dòng in danh sách chỉ phục vụ quan sát khi tự kiểm tra. Đề bài thật chỉ yêu cầu số lượng; không nộp thêm dòng danh sách này vào đầu ra.

Công cụ có `O(n²)` thời gian. Vì lưu mọi đoạn đúng, bộ nhớ phụ có thể lên tới `O(n²)`. Chỉ dùng với dữ liệu nhỏ; nếu chỉ cần số lượng, có thể thay danh sách bằng biến đếm để giảm bộ nhớ phụ xuống `O(1)`.

### 7.2. Vì sao lời giải đối chứng cần đơn giản?

Một lời giải đối chứng nên gần định nghĩa hơn lời giải tối ưu:

- Duyệt mọi cặp đầu mút nên dễ kiểm tra tính đầy đủ.
- Cộng tổng của từng đoạn rõ ràng.
- So sánh trực tiếp với `K`.
- Không dùng lại bước tối ưu đang bị nghi ngờ.

Nếu hai chương trình dùng cùng một quy tắc đếm sai, chúng có thể đồng ý trên mọi dữ liệu bạn thử. Sự đồng ý chỉ hữu ích khi có cơ sở tin rằng chương trình đối chứng thể hiện đúng định nghĩa.

Cũng cần kiểm tra chính công cụ đối chứng bằng vài ca tính tay. Lời giải chậm không tự động là lời giải đúng.

### 7.3. Liệt kê có hệ thống một miền nhỏ

Có thể kiểm tra mọi dãy có:

- Độ dài từ 1 đến 5.
- Mỗi phần tử thuộc `{0,1,2}`.
- `K` thuộc `{0,1,2,3,4,5,6}`.

Có `3 + 9 + 27 + 81 + 243 = 363` dãy. Với bảy lựa chọn `K`, tổng cộng có `2 541` đầu vào độc lập.

Khung kiểm tra có thể viết như sau:

```python
from itertools import product

for n in range(1, 6):
    for values in product(range(3), repeat=n):
        for target in range(7):
            a = list(values)
            expected = len(matching_segments(a, target))
            actual = candidate(a, target)
            if actual != expected:
                print(a, target, expected, actual)
                raise SystemExit
```

Ở đây `candidate` là hàm của thuật toán đang cần kiểm tra, phải do bạn bổ sung. Khung này minh họa cách đối chiếu, không phải mã nộp hoàn chỉnh.

Miền nhỏ bao phủ nhiều tổ hợp của số 0, giá trị lặp và đoạn chồng lấn. Tuy nhiên, nó chưa kiểm tra giá trị rất lớn, tràn số hay thời gian chạy ở `n` tối đa.

## 8. Thu nhỏ một phản ví dụ để hiểu nguyên nhân

### 8.1. Đầu vào gây sai lớn thường khó đọc

Giả sử một chương trình cho kết quả 3 trên `a = [0,0,1,2,0]`, `K = 0`, trong khi đáp án đúng là 4:

```text
(1,1), (1,2), (2,2), (5,5)
```

Thay vì quan sát cả dãy, thử bỏ những phần tử không cần để lỗi còn xuất hiện. Với thuật toán chỉ cộng tối đa 1 cho mỗi đầu phải đã mô tả ở trên, có thể giữ lại `[0,0]`, `K = 0`: kết quả sai vẫn là 2, đáp án đúng là 3.

Lúc này nguyên nhân dễ thấy hơn: có hai đoạn đúng kết thúc tại vị trí thứ hai.

### 8.2. Cách thu nhỏ có kiểm soát

Có thể thử lần lượt:

1. Bỏ một nhóm phần tử rồi kiểm tra lại sai lệch.
2. Giảm các giá trị nhưng vẫn giữ trong miền hợp lệ.
3. Đơn giản hóa ngưỡng hoặc thuộc tính phụ nếu sai lệch còn tồn tại.
4. Lặp lại đến khi khó bỏ thêm chi tiết mà vẫn giữ lỗi.

Sau mỗi thay đổi, phải tính lại đáp án đúng và xác nhận chương trình còn sai. Không được giả định rằng một ca con tự động giữ nguyên lỗi.

Không nhất thiết tìm được phản ví dụ nhỏ nhất tuyệt đối. Một ca đủ nhỏ để giải thích bằng vài dòng thường đã giúp sửa lỗi chính xác.

### 8.3. Lưu điều cần nhớ từ phản ví dụ

Một bản ghi có ích gồm:

```text
Đầu vào hợp lệ:
Đáp án mong đợi và cách tính:
Kết quả thực tế:
Bước hoặc giả thiết bị vi phạm:
Thay đổi đã thực hiện:
```

Sau khi sửa, giữ ca này trong bộ kiểm tra hồi quy. Nếu chỉ lưu con số “sai ở test 17” mà không có đầu vào và cách giải thích, lần sau bạn khó xác nhận lỗi có quay lại hay không.

## 9. Kiểm tra quan hệ giữa các đầu vào

Đôi khi không muốn liệt kê toàn bộ đáp án nhưng vẫn có thể biết một phép biến đổi phải giữ quan hệ nào giữa kết quả. Các phép kiểm tra này chỉ áp dụng khi đã giải thích được cơ sở.

### 9.1. Đảo ngược dãy giữ nguyên số đoạn có tổng K

Mỗi đoạn `[l,r]` trong dãy gốc tương ứng với đoạn `[n+1-r,n+1-l]` trong dãy đảo. Hai đoạn chứa cùng các phần tử theo thứ tự ngược nên có cùng tổng. Ánh xạ đi và về là một-một, vì vậy số đoạn đúng không thay đổi.

Nếu chương trình trả hai kết quả khác nhau, chắc chắn có lỗi. Nếu kết quả bằng nhau, chưa thể kết luận chương trình đúng.

### 9.2. Nhân đồng thời dãy và K với số nguyên dương

Nếu nhân mọi phần tử và `K` với cùng số nguyên dương `c`, một tổng bằng `K` khi và chỉ khi tổng mới bằng `cK`. Số đoạn đúng phải giữ nguyên, miễn dữ liệu sau biến đổi vẫn thỏa ràng buộc.

Không dùng `c = 0`: khi mọi số và ngưỡng đều trở thành 0, tất cả các đoạn đều có tổng 0, nên tính chất trên không còn giữ ý nghĩa tương đương với đầu vào ban đầu.

### 9.3. Không dùng một phép biến đổi chỉ vì “có vẻ tương đương”

Hoán vị tùy ý không giữ nguyên đáp án của bài này. Với `K = 2`:

- Dãy `[1,1,2]` có hai đoạn đúng: hai số 1 liên tiếp và số 2 đứng riêng.
- Dãy `[1,2,1]` chỉ có một đoạn đúng: số 2 đứng riêng.

Hai dãy có cùng tập đa trị nhưng quan hệ liên tiếp khác nhau. Ca này đồng thời phát hiện quan niệm sai rằng sắp xếp dãy luôn là một bước tiền xử lý an toàn.

## 10. Từ ca nhỏ đến giới hạn thời gian và bộ nhớ

Ca nhỏ giúp kiểm tra ngữ nghĩa và trạng thái; ca lớn giúp kiểm tra các giới hạn mà ca nhỏ không thể hiện rõ.

Với `n` số 0 và `K = 0`, mọi đoạn không rỗng đều đúng. Đáp án là:

```text
n(n+1)/2
```

Nếu `n = 200 000`, kết quả là:

```text
20000100000
```

Đây là một cách tính đáp án lớn bằng công thức độc lập, không cần liệt kê hơn 20 tỷ đoạn. Ca này kiểm tra kiểu số của biến đếm, vì kết quả vượt miền số nguyên có dấu 32 bit.

Tổng cả dãy cũng có thể đạt `2 × 10¹⁴`, nên phép tính tổng cần kiểu đủ rộng. Trong C++ trên môi trường thi thông dụng, dùng `long long` cho tổng và số lượng là phù hợp với các giới hạn đã nêu.

Tuy nhiên, một chương trình nhận đúng kết quả trên dãy toàn 0 vẫn có thể quá chậm trên dạng khác. Để đánh giá tài nguyên, cần kết hợp phân tích độ phức tạp với đo trên dữ liệu lớn hợp lệ. Không dùng lời giải đối chứng `O(n²)` ở kích thước tối đa rồi quy thời gian chậm cho thuật toán chính.

Nếu hệ thống chấm trả Wrong Answer, ca nhỏ giúp tìm khác biệt ngữ nghĩa. Nếu trả Time Limit Exceeded hoặc Memory Limit Exceeded, cần xem lại độ phức tạp, bộ nhớ, vòng lặp và cấu trúc dữ liệu. Một verdict chỉ cho biết nhóm kết quả, không tự xác định dòng mã gây lỗi.

## 11. Bài tập tự đối chiếu

Hãy tính bằng tay và liệt kê các đoạn trước khi xem gợi ý.

1. Với `a = [1,0,1]`, `K = 1`, có bao nhiêu đoạn đúng?
2. Với `a = [0,0,0]`, `K = 0`, có bao nhiêu đoạn đúng?
3. Với `a = [2,2,2]`, `K = 2`, điều gì khiến đáp án khác với số giá trị phân biệt?
4. Với `a = [1,2,3]`, `K = 3`, hãy chỉ ra một đoạn dài hơn một phần tử và một đoạn một phần tử cùng hợp lệ.
5. Tại sao ca `a = [1]`, `K = 1` chưa phân biệt được “tổng đúng bằng K” và “tổng không vượt K”? Hãy thay đúng một số để phân biệt.
6. Một chương trình sai ở dãy dài 100 phần tử. Vì sao nên thu nhỏ đầu vào trước khi sửa vòng lặp?

### Gợi ý đối chiếu

1. Có 4 đoạn: `(1,1)`, `(1,2)`, `(2,3)`, `(3,3)`.
2. Có `3 × 4 / 2 = 6` đoạn: ba đoạn độ dài 1, hai đoạn độ dài 2 và một đoạn độ dài 3.
3. Có 3 đoạn một phần tử, tương ứng ba vị trí khác nhau. Chỉ có một giá trị phân biệt là 2, nhưng đề không đếm giá trị phân biệt.
4. Hai đoạn là `(1,2)` và `(3,3)`, nên đáp án bằng 2.
5. Cả hai điều kiện đều chấp nhận đoạn duy nhất khi tổng bằng 1. Đổi `K` thành 2 thì điều kiện đúng bằng cho 0, còn không vượt cho 1.
6. Một đầu vào nhỏ làm rõ điều kiện gây lỗi, giúp tính đáp án độc lập và giảm số trạng thái phải truy vết. Chỉ giữ các thay đổi còn tái hiện được sai lệch trên đầu vào hợp lệ.

Trước khi viết lời giải chính, hãy có một lời giải thích đầy đủ cho mẫu và vài ca nhỏ đánh vào những điều khoản dễ nhầm. Khi cài đặt xong, dùng lại các ca ấy để kiểm tra ý nghĩa trạng thái, rồi bổ sung đối chiếu và ca lớn theo những rủi ro cụ thể của thuật toán.