# Sử dụng ký hiệu tiệm cận và nhận diện thành phần chi phối

Khi một lời giải có nhiều bước, bạn cần biết bước nào quyết định quy mô thời gian hoặc bộ nhớ khi dữ liệu lớn lên. Ký hiệu tiệm cận giúp mô tả tốc độ tăng ấy mà không bị phân tán bởi hằng số và các thành phần bậc thấp.

Ví dụ, nếu số thao tác là `3n² + 5n + 7`, thành phần `n²` quyết định tốc độ tăng khi `n` đủ lớn. Tuy nhiên, viết đúng ký hiệu còn đòi hỏi phân biệt **cận trên, cận dưới và cận chặt**, xác định tham số nào thay đổi và hiểu chi phí của thao tác đang được đếm.

Trong lập trình thi đấu, phân tích này giúp loại phương án không phù hợp với ràng buộc trước khi cài đặt, xác định chỗ đáng tối ưu và giải thích một phần nguyên nhân khi chương trình vượt giới hạn thời gian hoặc bộ nhớ.

Sau bài học, bạn cần có khả năng:

- Dùng đúng ý nghĩa của `O`, `Ω` và `Θ`.
- Rút gọn biểu thức chi phí mà không bỏ sai một tham số.
- Phân tích tổng chi phí của các bước nối tiếp, lồng nhau và các vòng lặp phụ thuộc.
- Nhận diện thao tác ẩn, chi phí khởi tạo và bộ nhớ đạt đỉnh.
- Kết hợp tốc độ tăng với quy mô đầu vào thay vì coi ký hiệu là số giây chạy.

## 1. Trước khi viết O, hãy xác định hàm đang mô tả

### 1.1. Kích thước đầu vào là gì?

Ký hiệu `n` không có một ý nghĩa cố định cho mọi bài. Nó có thể là số phần tử, độ dài chuỗi, số đỉnh hoặc số thao tác.

Một bài cũng có thể có nhiều tham số độc lập:

- `n` phần tử và `q` truy vấn.
- `V` đỉnh và `E` cạnh.
- `h` hàng và `w` cột.
- `k` chuỗi có tổng độ dài `L`.

Phải ghi rõ chúng trước khi rút gọn. Nếu bài có `n` phần tử và `q` truy vấn, việc chỉ nói `O(n)` có thể che mất toàn bộ chi phí trả lời truy vấn.

### 1.2. Đếm loại chi phí nào?

Có thể phân tích:

- Số phép so sánh.
- Số lần truy cập hoặc cập nhật một cấu trúc dữ liệu.
- Tổng thời gian trong một mô hình thao tác cơ bản.
- Số ô nhớ hoặc số byte được sử dụng đồng thời.

Trong mô hình thường dùng ở mức nhập môn, phép cộng, so sánh và truy cập một phần tử số nguyên có kích thước phù hợp với kiểu máy được coi là `O(1)`. Giả thiết đó không tự áp dụng cho số nguyên lớn có nhiều chữ số, chuỗi dài hay các hàm thư viện làm nhiều việc bên trong.

Hãy diễn đạt như “thời gian xấu nhất theo `n`” hoặc “bộ nhớ phụ theo `n`”. Một ký hiệu đứng riêng chưa nói đầy đủ điều đang được phân tích.

## 2. Ba ký hiệu chính: O, Ω và Θ

Giả sử `f(n)` là chi phí không âm và `g(n)` là một hàm dương khi `n` đủ lớn.

### 2.1. O mô tả một cận trên tiệm cận

Viết `f(n) = O(g(n))` khi tồn tại hằng số `c > 0` và một ngưỡng `n₀` sao cho:

```text
f(n) ≤ c × g(n), với mọi n ≥ n₀.
```

Hằng số `c` và ngưỡng `n₀` không được thay đổi theo `n`.

Ý nghĩa: kể từ một kích thước đủ lớn, `f` không tăng vượt một bội hằng của `g`.

Ví dụ, `5n + 3 = O(n)` vì với `n ≥ 1`:

```text
5n + 3 ≤ 8n.
```

Cũng đúng khi viết `5n + 3 = O(n²)`. Đây là một cận trên rộng hơn, ít mô tả chính xác tốc độ tăng hơn. Vì vậy, **O không nhất thiết là cận chặt**.

### 2.2. Ω mô tả một cận dưới tiệm cận

Viết `f(n) = Ω(g(n))` khi tồn tại `c > 0` và `n₀` sao cho:

```text
f(n) ≥ c × g(n), với mọi n ≥ n₀.
```

Ví dụ, `5n + 3 = Ω(n)` vì `5n + 3 ≥ 5n` với mọi `n ≥ 1`.

Đây là cận dưới của hàm chi phí đang xét. Nó không tự động nói về trường hợp tốt nhất của thuật toán, cũng không tự động là cận dưới cho mọi thuật toán có thể giải bài toán đó.

### 2.3. Θ mô tả một cận chặt

Viết `f(n) = Θ(g(n))` khi tồn tại các hằng số dương `c₁`, `c₂` và `n₀` sao cho:

```text
c₁ × g(n) ≤ f(n) ≤ c₂ × g(n), với mọi n ≥ n₀.
```

Nói cách khác, `f` vừa là `O(g)` vừa là `Ω(g)`.

Với `5n + 3`, ta có:

```text
5n ≤ 5n + 3 ≤ 8n, khi n ≥ 1.
```

Do đó `5n + 3 = Θ(n)`.

| Ký hiệu | Nội dung khẳng định |
|---|---|
| `O(g(n))` | Có một cận trên theo bội hằng của `g(n)` |
| `Ω(g(n))` | Có một cận dưới theo bội hằng của `g(n)` |
| `Θ(g(n))` | Tốc độ tăng được kẹp trên và dưới theo `g(n)` |

Trong mô tả lời giải thi đấu, `O` thường được dùng để nêu cận trên hữu ích. Khi đã biết cận chặt và muốn nói rõ tốc độ tăng, `Θ` là cách diễn đạt chính xác hơn.

### 2.4. Ký hiệu không phải con số thời gian

`O(n)` không có nghĩa là “đúng `n` thao tác” hay “chạy trong một giây”. Nó cho biết một quan hệ tăng trưởng dưới mô hình đã chọn.

Hai chương trình cùng `Θ(n)` có thể chênh lệch thời gian đáng kể do thao tác mỗi lượt, cách lưu dữ liệu, ngôn ngữ và môi trường chạy. Phân tích tiệm cận không xóa các khác biệt ấy; nó chỉ không dùng chúng để phân biệt lớp tốc độ tăng.

## 3. Nhận diện thành phần chi phối

### 3.1. Ví dụ một đa thức

Xét:

```text
T(n) = 3n² + 5n + 7.
```

Với `n ≥ 1`:

```text
3n² ≤ T(n)
T(n) ≤ 3n² + 5n² + 7n² = 15n².
```

Suy ra `T(n) = Θ(n²)`. Ta bỏ hệ số 3, các thành phần `5n` và 7 khi mô tả lớp tăng trưởng.

Cách rút gọn này không nói rằng các thành phần nhỏ bằng 0. Nó nói rằng chúng có thể được chặn bởi một bội hằng của thành phần chi phối khi `n` đủ lớn.

### 3.2. Một số biểu thức thường gặp

| Biểu thức chi phí | Cận chặt | Thành phần quyết định |
|---|---|---|
| `8n + 100` | `Θ(n)` | `n` |
| `n² + 1000n` | `Θ(n²)` | `n²` |
| `4n log n + 9n` | `Θ(n log n)` | `n log n` |
| `n³ + n² log n` | `Θ(n³)` | `n³` |
| `2ⁿ + n⁵` | `Θ(2ⁿ)` | `2ⁿ` |
| `log n + 100` | `Θ(log n)` | `log n`, khi n đủ lớn |

Các biểu thức có log được xét khi `n` đủ lớn để log dương. Cơ số của log trong các so sánh này là một hằng số lớn hơn 1.

Thứ tự tăng thường dùng, xét về lâu dài, là:

```text
1 < log n < √n < n < n log n < n² < n³ < 2ⁿ < n!
```

Đây là so sánh tốc độ tăng khi `n` lớn, không phải khẳng định mọi bất đẳng thức đều đúng tại mọi `n` nhỏ.

### 3.3. Không bỏ hằng số ở sai vị trí

Hệ số nhân hằng có thể bỏ trong lớp tiệm cận, nhưng một thay đổi trong số mũ có thể làm đổi lớp:

| Biểu thức | Quan hệ đúng |
|---|---|
| `2^(n+1)` | `Θ(2ⁿ)`, vì chỉ nhân thêm 2 |
| `2^(2n)` | Bằng `4ⁿ`, không phải `Θ(2ⁿ)` |
| `log(n²)` | Bằng `2 log n`, nên là `Θ(log n)` |
| `(log n)²` | Không phải `Θ(log n)` |
| `n² + n` | `Θ(n²)` |
| `(n² + n)²` | `Θ(n⁴)` |

Trước khi rút gọn, phải giữ đúng dấu ngoặc và vị trí của phép lũy thừa.

### 3.4. Vì sao không cần ghi cơ số log trong O thông thường?

Với hai cơ số cố định `a,b > 1`:

```text
log_a n = log_b n / log_b a.
```

Hai hàm chỉ khác nhau một hệ số hằng, nên thuộc cùng lớp `Θ(log n)`.

Điều này giả định cơ số không thay đổi theo đầu vào. Không áp dụng máy móc quy tắc bỏ cơ số nếu bản thân cơ số là một tham số đang thay đổi.

## 4. Cộng hay nhân chi phí?

### 4.1. Các giai đoạn nối tiếp: cộng

Giả sử một chương trình:

1. Đọc và khởi tạo `n` phần tử: `Θ(n)`.
2. Sắp xếp bằng một phương pháp có chi phí xấu nhất `Θ(n log n)`.
3. Duyệt một lần: `Θ(n)`.

Tổng thời gian xấu nhất:

```text
Θ(n + n log n + n) = Θ(n log n).
```

Không nhân ba giai đoạn với nhau chỉ vì chúng đều xuất hiện trong cùng chương trình. Chúng được thực hiện nối tiếp.

Với các chi phí không âm và số lượng giai đoạn cố định, tổng thường có cùng lớp với thành phần lớn nhất. Tuy nhiên, phải giữ các tham số độc lập trước khi quyết định thành phần nào lớn hơn.

### 4.2. Lặp một thao tác nhiều lần: nhân với số lần thực hiện

Nếu một thao tác `Θ(log n)` được thực hiện đúng `q` lần, phần đó có chi phí `Θ(q log n)`.

Nếu với mỗi phần tử trong `n` phần tử, ta duyệt toàn bộ `m` phần tử khác và mỗi lần làm `Θ(1)` việc, tổng là `Θ(nm)`.

Không coi một hàm là một thao tác hằng chỉ vì nó nằm trên một dòng mã. Nếu hàm duyệt mảng độ dài `m`, gọi nó `n` lần có thể tốn `Θ(nm)`.

### 4.3. Giới hạn vòng trong phụ thuộc vòng ngoài: dùng tổng

Xét mã giả:

```text
for i = 1 .. n:
    for j = 1 .. i:
        thực hiện một thao tác Θ(1)
```

Số lượt vòng trong:

```text
1 + 2 + ... + n = n(n+1)/2 = Θ(n²).
```

Không có chính xác `n²` lượt, nhưng vẫn cùng lớp bậc hai. Phân biệt số đếm chính xác với lớp tiệm cận giúp bạn không nhầm rằng “chỉ duyệt nửa tam giác” sẽ đổi `Θ(n²)` thành `Θ(n)`.

Một ví dụ khác:

```text
for i = 1 .. n:
    for j = i+1 .. n:
        thực hiện một thao tác Θ(1)
```

Tổng số lượt là `n(n-1)/2`, vẫn là `Θ(n²)`.

## 5. Hình thức vòng lặp có thể gây nhầm

### 5.1. Hai vòng lặp lồng nhau vẫn có thể tuyến tính

Xét khung hai con trỏ:

```text
right = 0
for left = 0 .. n-1:
    while right < n và điều_kiện:
        right tăng 1
    thực hiện Θ(1) việc cho left
```

Giả sử việc kiểm tra điều kiện và mỗi lần tăng con trỏ đều `Θ(1)`, đồng thời `right` không bao giờ giảm hoặc bị đặt lại.

Trên toàn bộ chương trình:

- `left` có `n` lượt.
- `right` tăng nhiều nhất `n` lần.
- Có thêm nhiều nhất cỡ `n` lần kiểm tra kết thúc vòng trong gắn với các lượt ngoài.

Vì vậy tổng là `Θ(n)` dưới các giả thiết này. Không được kết luận `O(n²)` chỉ từ việc nhìn thấy hai vòng lặp lồng nhau.

Nếu đặt lại `right = 0` trong mỗi lượt ngoài và cho phép nó duyệt lại toàn bộ dãy, phân tích thay đổi. Điểm quyết định là tổng số lần mỗi thao tác xảy ra, không phải số từ khóa vòng lặp.

### 5.2. Số lượt logarit nhưng công việc mỗi lượt không hằng

Xét:

```text
size = n
while size >= 1:
    xử lý đúng size phần tử
    size = floor(size / 2)
```

Vòng ngoài có `Θ(log n)` lượt, nhưng tổng công việc là:

```text
n + floor(n/2) + floor(n/4) + ...
```

Tổng không nhỏ hơn `n` và không lớn hơn `2n`, nên là `Θ(n)`.

Nếu mỗi lượt thay vào đó luôn xử lý lại đúng `n` phần tử, tổng mới là `Θ(n log n)`. Không nhân kích thước lớn nhất với số lượt rồi coi đó là cận chặt khi kích thước thực tế giảm theo cấp số nhân.

### 5.3. Tăng gấp đôi tạo số lượt logarit

Mã giả:

```text
value = 1
while value < n:
    thực hiện Θ(1) việc
    value = value * 2
```

Sau `t` lượt, `value = 2ᵗ`. Số lượt để đạt tới `n` là cỡ `log₂ n`, nên thời gian là `Θ(log n)` khi `n` tăng.

Trong cài đặt thật vẫn cần kiểu số và điều kiện tránh tràn khi nhân đôi. Phân tích toán học không bảo đảm một phép nhân trong kiểu máy luôn hợp lệ.

## 6. Không đánh đồng O với trường hợp xấu nhất

### 6.1. Loại trường hợp và loại cận là hai lựa chọn riêng

Xét tìm một giá trị bằng cách duyệt tuần tự dãy:

- Nếu thấy ngay phần tử đầu, thời gian là `Θ(1)`.
- Nếu giá trị nằm cuối hoặc không có, thời gian là `Θ(n)`.

Có thể nói “thời gian tốt nhất `Θ(1)`, xấu nhất `Θ(n)`”. Cũng có thể nêu cận trên cho từng hàm chi phí đó. Bản thân ký hiệu `O` không tự chọn trường hợp xấu nhất, và `Ω` không tự chọn trường hợp tốt nhất.

Khi đề hoặc lời giải yêu cầu bảo đảm chạy được với mọi dữ liệu hợp lệ, thời gian xấu nhất thường là thông tin quan trọng. Nếu dùng một bảo đảm kỳ vọng hay khấu hao, phải ghi rõ.

### 6.2. Kỳ vọng và khấu hao không phải cùng một ý

**Kỳ vọng** dựa trên một mô hình xác suất, chẳng hạn lựa chọn ngẫu nhiên của thuật toán hoặc giả thiết về phân bố. Không thể gọi một chi phí là “trung bình” mà không chỉ ra đang lấy trung bình theo điều gì.

**Khấu hao** phân tích tổng chi phí trên một chuỗi thao tác. Ví dụ, với mảng động tăng gấp đôi sức chứa, một lần thêm phần tử có thể phải chép `Θ(n)` phần tử, nhưng tổng chi phí của `n` lần thêm là `Θ(n)`, tức chi phí khấu hao mỗi lần là `Θ(1)`.

Khấu hao không cần giả định dữ liệu đầu vào ngẫu nhiên. Một thao tác riêng lẻ tốn lớn vẫn có thể phù hợp với bảo đảm tổng của cả chuỗi.

Các nhãn này làm rõ ý nghĩa của cận; không phải lý do để bỏ qua phân tích khi dùng một cấu trúc dữ liệu quen thuộc.

## 7. Giữ đúng các tham số độc lập

### 7.1. Không phải lúc nào cũng có một thành phần chi phối duy nhất theo n

Xét:

```text
T(n,q) = n² + q.
```

Nếu chưa biết quan hệ giữa `n` và `q`, hãy giữ `Θ(n² + q)`:

- Khi `q = 1`, phần `n²` chi phối.
- Khi `q = n²`, hai phần cùng lớp.
- Khi `q = n³`, phần `q` chi phối.

Viết ngay `Θ(n²)` trong trường hợp tổng quát sẽ bỏ mất khả năng `q` lớn hơn nhiều.

Tương tự, không rút `O(V+E)` thành `O(V)` nếu chưa có điều kiện chặn `E` theo `V`. Nếu đồ thị có nhiều cạnh, phần duyệt cạnh có thể quyết định thời gian.

### 7.2. Một tham số chỉ được bỏ khi thực sự được coi là hằng

Thuật toán xét `n` phần tử và thử `k` lựa chọn cho mỗi phần tử có chi phí `Θ(nk)`.

Nếu `k` là một số cố định không thay đổi theo mô hình đầu vào, có thể xem đây là tuyến tính theo `n`. Nếu `k` là một tham số có thể tăng, phải giữ nó.

Một giới hạn cụ thể trong đề giúp ước lượng số thao tác thực tế. Nó không phải lý do để che tham số quan trọng khi trình bày phương pháp tổng quát. Có thể viết rõ: “`O(nk)`, với `k ≤ 50` trong bài này”, thay vì chỉ viết `O(n)` rồi không giải thích.

## 8. Ví dụ hoàn chỉnh: tiền xử lý hay duyệt lại từng truy vấn?

### 8.1. Mô hình bài toán

Cho `n` số nguyên và `q` truy vấn. Mỗi truy vấn cho số `x`; cần in số phần tử của dãy không lớn hơn `x`. Không có thao tác cập nhật dãy.

Giả sử `n,q ≥ 1`. Ta so sánh hai hướng trong mô hình các phép so sánh số nguyên có chi phí hằng.

**Hướng A:** với mỗi truy vấn, duyệt toàn bộ dãy và đếm.

**Hướng B:** sắp xếp dãy một lần, sau đó dùng tìm kiếm nhị phân để tìm ranh giới giữa phần tử `≤ x` và phần tử `> x`.

Việc sắp xếp không làm đổi số lượng phần tử thỏa một ngưỡng vì bài không yêu cầu giữ quan hệ liên tiếp của dãy gốc. Đây là một tính chất của mô hình cần xác nhận trước khi phân tích tốc độ.

### 8.2. Phân tích hướng A

| Thành phần | Chi phí |
|---|---|
| Đọc và lưu dãy | `Θ(n)` |
| `q` lần duyệt đủ `n` phần tử | `Θ(qn)` |
| Đọc truy vấn và in q kết quả | `Θ(q)` trong mô hình mỗi số có kích thước giới hạn |

Vì `n,q ≥ 1`, `nq` chặn được cả `n` và `q`. Tổng là:

```text
Θ(n + qn + q) = Θ(nq).
```

### 8.3. Phân tích hướng B

Giả sử bước sắp xếp có thời gian xấu nhất `Θ(n log(n+1))`, và mỗi lần tìm ranh giới nhị phân có `Θ(log(n+1))` phép so sánh.

Dùng `log(n+1)` để biểu thức vẫn mô tả chi phí hằng khi `n = 1`:

```text
T(n,q) = Θ(n + n log(n+1) + q log(n+1) + q)
       = Θ((n+q) log(n+1)).
```

Phải tính cả tiền xử lý. Chỉ nói “mỗi truy vấn `O(log n)`” chưa mô tả thời gian toàn chương trình.

### 8.4. Chọn thành phần chi phối theo quy mô truy vấn

| Quan hệ giữa q và n | Hướng A | Hướng B | Điều cần chú ý |
|---|---|---|---|
| `q = 1` | `Θ(n)` | `Θ(n log n)` khi n tăng | Sắp xếp để trả một câu hỏi có thể không đáng |
| `q = n` | `Θ(n²)` | `Θ(n log n)` | Tiền xử lý được dùng lại nhiều lần |
| `q = n²` | `Θ(n³)` | `Θ(n² log n)` | Phần truy vấn chi phối hướng B |

Không có quy tắc “dùng tìm kiếm nhị phân luôn tốt hơn duyệt”. So sánh phải dựa vào tổng chi phí và ràng buộc.

Nếu `n = q = 200 000`, hướng A có khoảng 40 tỷ lượt xét phần tử. Biểu thức của hướng B có quy mô khoảng 7 triệu khi lấy log cơ số 2. Con số thứ hai chỉ là ước lượng theo biểu thức, không phải số lệnh máy chính xác hay thời gian đã đo.

Về bộ nhớ, cả hai có thể lưu dãy trong `O(n)` và đọc từng truy vấn để xử lý, không nhất thiết lưu tất cả truy vấn. Bộ nhớ phụ của bước sắp xếp phụ thuộc phương pháp được chọn; cần phân tích nếu giới hạn bộ nhớ chặt.

## 9. Thao tác ẩn có thể thay đổi thành phần chi phối

### 9.1. So sánh chuỗi không luôn là O(1)

Nếu so sánh hai chuỗi dài tối đa `L`, trường hợp xấu nhất có thể phải xem `Θ(L)` ký tự. Một vòng lặp `n` lần so sánh như vậy có thể tốn `O(nL)`, thay vì chỉ `O(n)`.

Tương tự, sao chép chuỗi hoặc lấy một đoạn bằng thao tác tạo bản sao có thể phụ thuộc độ dài. Hãy kiểm tra ý nghĩa thực tế của thao tác, không suy từ độ ngắn của câu lệnh.

### 9.2. Khởi tạo mảng cũng là công việc

Nếu mỗi trong `n` lượt đều tạo và khởi tạo một mảng độ dài `n`, riêng việc khởi tạo đã tốn `Θ(n²)` thời gian, dù phần xử lý nhìn thấy trong vòng lặp chỉ có vài câu lệnh.

Nếu mảng cũ được giải phóng trước lượt sau, bộ nhớ đạt đỉnh có thể chỉ `Θ(n)`. Nếu giữ lại cả `n` mảng, bộ nhớ thành `Θ(n²)`.

Tổng số ô từng được cấp phát trong suốt chương trình khác với số ô còn tồn tại đồng thời. Thời gian và bộ nhớ vì vậy có thể có thành phần chi phối khác nhau.

### 9.3. Chi phí thư viện phải có giả thiết rõ

Các thao tác như chèn phần tử, tìm kiếm, xóa hoặc nối dữ liệu có chi phí phụ thuộc cấu trúc và cách thực hiện. Khi ghi `O(1)` hoặc `O(log n)`, cần biết cận đó là xấu nhất, khấu hao hay kỳ vọng.

Nếu một thao tác được thực hiện `q` lần, chi phí của nó có thể là thành phần chi phối toàn chương trình. Không bỏ qua chỉ vì đã dùng hàm có sẵn.

## 10. Tiệm cận và hiệu năng thực tế

### 10.1. Hệ số có thể quan trọng trong miền hữu hạn

Xét hai hàm chi phí theo cùng một đơn vị giả định:

```text
A(n) = 1000n
B(n) = n².
```

Tại `n = 100`, `B` nhỏ hơn `A`. Tại `n = 1000`, chúng bằng nhau. Khi `n` vượt xa 1000, `A` tăng chậm hơn và nhỏ hơn `B`.

Điều này không mâu thuẫn với `A = Θ(n)` và `B = Θ(n²)`. Tiệm cận mô tả xu hướng khi kích thước tăng, không bảo đảm một thuật toán có lớp thấp hơn thắng tại mọi kích thước nhỏ.

Trong chương trình thật, các thao tác ở hai hướng còn có thể khác nhau. Cần phân tích để chọn quy mô phù hợp, sau đó đo khi quyết định phụ thuộc hằng số hoặc giới hạn sát.

### 10.2. Tối ưu đúng thành phần

Nếu chương trình có:

```text
T(n) = 100n + n²,
```

giảm `100n` xuống `10n` có thể giúp trên dữ liệu nhỏ, nhưng phần bậc hai vẫn quyết định tốc độ tăng. Nếu `n` lớn khiến `n²` quá nhiều, cần tìm cách giảm phần ấy thay vì chỉ tối ưu nhập xuất.

Ngược lại, khi thuật toán đã có độ phức tạp phù hợp và chỉ sát giới hạn, cách lưu dữ liệu, tránh sao chép và chi phí nhập xuất có thể là bước đáng làm. Ký hiệu tiệm cận giúp định hướng, còn đo lường trả lời chi tiết trong môi trường thực tế.

### 10.3. Phân tích bộ nhớ phải giữ cả kích thước phần tử

Một mảng có `n²` phần tử là `Θ(n²)` bộ nhớ nếu kích thước mỗi phần tử cố định. Nhưng khi đối chiếu giới hạn byte, phải nhân kích thước cụ thể.

Nếu `n = 200 000` và mỗi phần tử chiếm 8 byte, mảng `n × n` cần khoảng 320 tỷ byte, tức 320 GB theo hệ thập phân, chưa tính chi phí quản lý. Một mảng `n` phần tử cùng kiểu chỉ có khoảng 1,6 triệu byte.

Cả lớp tăng trưởng và hệ số byte đều cần thiết để quyết định cấu trúc dữ liệu có dùng được hay không.

## 11. Những kết luận sai thường gặp

| Kết luận vội | Cách sửa |
|---|---|
| “Có hai vòng lặp nên là O(n²)” | Đếm tổng lượt, xem con trỏ có bị đặt lại và giới hạn có phụ thuộc nhau không |
| “O(n) nghĩa là đúng n thao tác” | Đây là cận trên theo bội hằng khi n đủ lớn |
| “Ω là trường hợp tốt nhất” | Ω là loại cận; phải chỉ rõ hàm chi phí đang xét thuộc trường hợp nào |
| “O(n²) chắc chắn không thể viết O(n³)” | Một cận trên rộng hơn vẫn đúng; cận chặt giúp mô tả chính xác hơn |
| “Có n phần tử thì chỉ cần phân tích theo n” | Giữ cả truy vấn, cạnh, độ dài chuỗi hoặc tham số độc lập khác |
| “Mỗi truy vấn logarit nên cả chương trình logarit” | Cộng tiền xử lý và nhân số truy vấn |
| “Số lượt logarit nên tổng luôn logarit” | Chi phí mỗi lượt có thể tăng hoặc giảm; phải tính tổng |
| “Cùng O thì chạy như nhau” | Hệ số, thao tác, bộ nhớ và môi trường vẫn ảnh hưởng |

Một mô tả tốt thường ngắn nhưng có đủ ngữ cảnh, chẳng hạn: “Thời gian xấu nhất `O(n log n + q log n)`, bộ nhớ tổng `O(n)` khi xử lý truy vấn lần lượt”.

## 12. Bài tập tự đối chiếu

1. Tìm cận chặt cho `7n³ + 1000n² + 20`.
2. Rút gọn `4n log₂ n + 9n` khi `n` tăng.
3. Có thể rút `Θ(n² + q)` thành `Θ(n²)` nếu không biết quan hệ của `q` và `n` không?
4. Một vòng ngoài có `Θ(log n)` lượt; mỗi lượt duyệt lại đủ `n` phần tử. Tổng là gì?
5. Một vòng ngoài lần lượt xử lý `n`, `floor(n/2)`, `floor(n/4)`, … phần tử. Tổng là gì?
6. Nếu một hàm là `Θ(n)`, nó có là `O(n²)` không? Có là `Ω(n log n)` không?
7. Nếu duyệt một mảng `n` phần tử cho mỗi trong `q` truy vấn, nhưng mỗi so sánh là so sánh chuỗi dài tối đa `L`, cần tính thêm yếu tố nào?
8. Một chương trình dùng `O(1)` bộ nhớ phụ nhưng giữ toàn bộ dãy đầu vào có `n` phần tử. Bộ nhớ tổng có nhất thiết là `O(1)` không?

### Gợi ý đối chiếu

1. `Θ(n³)`; các thành phần còn lại bị chặn bởi bội hằng của `n³` khi n đủ lớn.
2. `Θ(n log n)`.
3. Không. Nếu `q` lớn hơn `n²` nhiều, q có thể chi phối.
4. `Θ(n log n)` với giả thiết mỗi phần tử được xử lý trong thời gian hằng.
5. `Θ(n)` theo tổng hình học; phần đầu đã là n và tổng nhỏ hơn 2n.
6. Có là `O(n²)`, nhưng không là `Ω(n log n)` khi n tăng không giới hạn.
7. Trường hợp xấu nhất có thể cần `O(nqL)` thời gian; phải xét chi phí so sánh nội dung, không chỉ số lần gọi.
8. Không. Nếu mỗi phần tử có kích thước cố định, riêng dãy đã cần `O(n)`; cần phân biệt bộ nhớ phụ với bộ nhớ tổng.

Khi phân tích một lời giải, hãy bắt đầu từ tham số và phép đếm, cộng hoặc nhân theo cách công việc thật sự diễn ra, rồi mới rút gọn thành ký hiệu tiệm cận. Nhờ vậy, thành phần chi phối trở thành kết quả của lập luận, thay vì một phỏng đoán dựa vào hình thức mã nguồn.