# Độ phức tạp thời gian và không gian phụ trợ

Khi chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap hay đồ thị, câu hỏi quan trọng không chỉ là “chạy được không?” mà còn là: **chi phí sẽ tăng thế nào khi dữ liệu lớn lên, và thuật toán cần thêm bao nhiêu bộ nhớ?** Hai thước đo nền tảng là **độ phức tạp thời gian** (*time complexity*) và **độ phức tạp không gian phụ trợ** (*auxiliary space complexity*).

Bài học thuộc chương **Đặc tả và chi phí** của học phần cấu trúc dữ liệu. Sau khi học, bạn có thể:

- Chọn đúng biến mô tả kích thước đầu vào; diễn giải các ký hiệu O, Ω, Θ mà không nhầm với thời gian tính bằng giây.
- Phân biệt chi phí xấu nhất, tốt nhất, trung bình/kỳ vọng và chi phí khấu hao.
- Phân biệt bộ nhớ chứa đầu vào, đầu ra, cấu trúc dữ liệu và **bộ nhớ phụ trợ phát sinh trong khi xử lý**.
- Tính chi phí của vòng lặp, đệ quy, thao tác trên mảng, bảng băm, cây/heap và thuật toán duyệt đồ thị.
- Đánh giá sự đánh đổi thời gian–bộ nhớ để chọn cấu trúc phù hợp với một yêu cầu cụ thể.

## 1. Chi phí là hàm của kích thước đầu vào

Giả sử `n` là số phần tử đầu vào. Ta ký hiệu:

- **`T(n)`**: lượng công việc cần thực hiện, thường đo bằng số thao tác cơ bản theo một mô hình tính toán đã chọn.
- **`S_aux(n)`**: lượng bộ nhớ *phát sinh thêm trong khi tính toán*, theo quy ước sẽ được nêu rõ tại mục 4.

Ví dụ, tìm giá trị lớn nhất trong một danh sách `n` số bằng cách duyệt một lượt:

```python
def find_max(values: list[int]) -> int:
    if not values:
        raise ValueError("Danh sách rỗng")

    current = values[0]
    for value in values[1:]:
        if value > current:
            current = value
    return current
```

Vòng lặp xét mỗi phần tử còn lại một lần nên thời gian **O(n)**. Tuy nhiên, biểu thức `values[1:]` trong Python **tạo một bản sao lát cắt O(n) phần tử**, khiến bộ nhớ phụ trợ của *đúng đoạn mã này* là **O(n)**, không phải O(1). Để thật sự duyệt với bộ nhớ phụ trợ O(1), ta nên tránh tạo lát cắt:

```python
def find_max_constant_space(values: list[int]) -> int:
    if not values:
        raise ValueError("Danh sách rỗng")

    current = values[0]
    for i in range(1, len(values)):
        if values[i] > current:
            current = values[i]
    return current
```

Lần này `T(n) = Θ(n)` và `S_aux(n) = Θ(1)`, theo mô hình mỗi phép truy cập/so sánh số nguyên có kích thước cố định là O(1). Hai hàm có cùng **bậc thời gian** nhưng khác **bậc không gian phụ trợ**. Đó là lý do phải phân tích **mã thực tế** chứ không chỉ ý tưởng của thuật toán.

### Kích thước đầu vào không phải lúc nào cũng chỉ có n

| Bài toán | Biến phù hợp | Vì sao cần xác định rõ? |
|---|---|---|
| Tìm kiếm trong mảng | `n` = số phần tử | Chi phí tăng theo chiều dài mảng. |
| So sánh hai danh sách | `n`, `m` = số phần tử mỗi danh sách | Một thuật toán có thể tốn O(n + m) hoặc O(nm). |
| Duyệt đồ thị | `V` = số đỉnh, `E` = số cạnh | Duyệt danh sách kề thường tốn O(V + E); ma trận kề có thể tốn O(V²). |
| Xử lý chuỗi | `L` = số ký tự hoặc số byte | Với Unicode, “số ký tự” và “số byte lưu trữ” có thể khác nhau. |
| Tính trên số nguyên rất lớn | `b` = số bit biểu diễn | Phép cộng/nhân số nguyên lớn không nhất thiết O(1) theo `b`. |

Thông thường, khi minh họa cấu trúc dữ liệu, ta dùng **mô hình chi phí đơn vị**: so sánh, gán, truy cập chỉ số hoặc phép toán số nguyên kích thước giới hạn được tính là O(1). Với đối tượng lớn, khóa chuỗi dài hay phép băm phức tạp, phải cộng thêm chi phí xử lý chính những đối tượng đó.

## 2. Các ký hiệu tiệm cận: O, Ω và Θ

Phân tích tiệm cận mô tả tốc độ tăng của hàm chi phí khi `n` đủ lớn, bỏ qua hệ số nhân hằng và các hạng bậc thấp hơn.

| Ký hiệu | Cách đọc | Ý nghĩa toán học |
|---|---|---|
| **O(g(n))** | Giới hạn **trên** | `f(n)` không tăng nhanh hơn hằng số nhân với `g(n)` kể từ một ngưỡng. |
| **Ω(g(n))** | Giới hạn **dưới** | `f(n)` tăng ít nhất nhanh bằng hằng số nhân với `g(n)` kể từ một ngưỡng. |
| **Θ(g(n))** | Giới hạn **chặt** | Cùng lúc có O(g(n)) và Ω(g(n)). |

Với `f(n)`, `g(n)` không âm kể từ một ngưỡng:

- `f(n) = O(g(n))` nếu tồn tại `c > 0`, `n₀` sao cho `f(n) ≤ c·g(n)` với mọi `n ≥ n₀`.
- `f(n) = Ω(g(n))` nếu tồn tại `c > 0`, `n₀` sao cho `f(n) ≥ c·g(n)` với mọi `n ≥ n₀`.
- `f(n) = Θ(g(n))` nếu cả hai điều kiện trên đều đúng.

Ví dụ, `f(n) = 3n² + 7n + 10` thuộc **Θ(n²)** vì hạng `n²` chi phối khi `n` đủ lớn. Nó cũng thuộc O(n³), nhưng O(n³) là giới hạn trên lỏng hơn; khi biết chính xác bậc tăng, Θ(n²) truyền đạt tốt hơn.

**Big-O chỉ là giới hạn trên**; tự nó không đồng nghĩa “xấu nhất”. Ta có thể mô tả thời gian tốt nhất bằng O(1), thời gian xấu nhất bằng O(n), hoặc thời gian kỳ vọng bằng O(n) tùy đại lượng đang được phân tích.

### Thứ tự tăng trưởng thường gặp

| Bậc | Dạng công việc điển hình | Ví dụ |
|---|---|---|
| **O(1)** | Số bước không phụ thuộc `n` | Đọc `array[i]` khi chỉ số hợp lệ; đọc đỉnh heap. |
| **O(log n)** | Mỗi bước giảm bài toán theo một tỉ lệ không đổi | Tìm kiếm nhị phân trên mảng đã sắp xếp. |
| **O(n)** | Quét lần lượt các phần tử | Tìm giá trị lớn nhất trong mảng. |
| **O(n log n)** | Chia để trị kết hợp xử lý theo từng mức | Merge sort. |
| **O(n²)** | Xét tất cả cặp phần tử theo hai vòng lặp | So sánh từng phần tử với mọi phần tử còn lại. |
| **O(2ⁿ)** | Số trường hợp tăng theo hàm mũ | Liệt kê mọi tập con của một tập `n` phần tử. |

Đây là **bậc tăng**, không phải số mili giây. Với đầu vào nhỏ, cách O(n²) đôi khi vẫn nhanh hơn cách O(n log n) vì hệ số hằng và chi phí khởi tạo. Khi `n` tăng rất lớn, sự khác biệt bậc tăng thường trở nên quyết định.

## 3. Cách suy ra độ phức tạp thời gian từ mã nguồn

### 3.1. Một vòng lặp

```python
def total(values: list[int]) -> int:
    result = 0
    for x in values:
        result += x
    return result
```

Với `n` phần tử, vòng lặp chạy `n` lần: thời gian Θ(n); `result` và `x` chỉ cần số lượng biến cố định, nên bộ nhớ phụ trợ Θ(1) theo mô hình chi phí đơn vị. Python có số nguyên độ chính xác tùy ý; khi cộng các số rất lớn, chi phí số học và lưu kết quả còn phụ thuộc độ dài bit.

### 3.2. Các vòng lặp nối tiếp: cộng chi phí

```python
for x in a:               # n lần
    process_a(x)

for y in b:               # m lần
    process_b(y)
```

Nếu `process_a` và `process_b` đều O(1), tổng thời gian là **O(n + m)**. Khi `m = n`, viết gọn là O(n). Không nhân số vòng lặp vì chúng **không lồng nhau**.

### 3.3. Các vòng lặp lồng nhau: xem số lần thực chạy

```python
for x in a:               # n lần
    for y in b:           # m lần cho mỗi x
        compare(x, y)
```

Nếu `compare` là O(1), thời gian **Θ(nm)**. Với `m = n`, đây là Θ(n²). Nếu vòng lặp trong chỉ chạy 10 lần, thời gian lại là Θ(n), không phải Θ(n²).

Đôi khi vòng lặp trong phụ thuộc vòng ngoài:

```python
for i in range(n):
    for j in range(i):
        visit(i, j)
```

Số lượt gọi `visit` là `0 + 1 + 2 + ... + (n - 1) = n(n - 1)/2`, nên thời gian **Θ(n²)**. Có thể đếm bằng tổng thay vì chỉ nhìn thấy “hai vòng for”.

### 3.4. Giảm đôi kích thước: logarit

```python
def binary_search(a: list[int], target: int) -> int:
    """Trả về vị trí tìm thấy hoặc -1; a phải được sắp xếp tăng dần."""
    left, right = 0, len(a) - 1
    while left <= right:
        mid = left + (right - left) // 2
        if a[mid] == target:
            return mid
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1
```

Sau mỗi vòng lặp không tìm thấy, khoảng tìm kiếm giảm tối thiểu xấp xỉ một nửa. Sau `k` bước, số phần tử còn lại vào khoảng `n/2ᵏ`; do đó số bước lớn nhất là **Θ(log n)** với `n ≥ 2`. Hàm chỉ duy trì `left`, `right`, `mid`, nên bộ nhớ phụ trợ **Θ(1)**. Điều kiện tiên quyết: mảng đã **sắp xếp**; nếu phải sắp xếp trước, hãy cộng cả chi phí của công đoạn đó.

### 3.5. Đệ quy: tính cả số lần gọi và ngăn xếp

Ví dụ tìm kiếm nhị phân bằng đệ quy giữ nguyên một mảng, chỉ truyền các chỉ số:

```python
def binary_search_recursive(a: list[int], target: int) -> int:
    def search(left: int, right: int) -> int:
        if left > right:
            return -1
        mid = (left + right) // 2
        if a[mid] == target:
            return mid
        if a[mid] < target:
            return search(mid + 1, right)
        return search(left, mid - 1)

    return search(0, len(a) - 1)
```

Cả hai phiên bản tìm kiếm nhị phân đều tốn **O(log n) thời gian trong trường hợp xấu nhất**. Tuy nhiên, phiên bản đệ quy giữ khoảng **O(log n) khung lời gọi** đồng thời, nên bộ nhớ phụ trợ tính cả *call stack* là O(log n). Phiên bản dùng `while` chỉ cần O(1) bộ nhớ phụ trợ.

Cách trình bày chi phí đệ quy thường bắt đầu từ hệ thức truy hồi. Ví dụ:

- Một lời gọi trên nửa dữ liệu: `T(n) = T(n/2) + O(1)` ⇒ `T(n) = O(log n)`.
- Hai lời gọi trên hai nửa, cộng bước gộp O(n): `T(n) = 2T(n/2) + O(n)` ⇒ `T(n) = O(n log n)`.
- Đệ quy theo một chuỗi dài `n` phần tử, mỗi lời gọi O(1): `T(n) = T(n-1) + O(1)` ⇒ `T(n) = O(n)`, với chiều sâu ngăn xếp O(n).

Không phải hàm đệ quy nào cũng tốn cùng lượng bộ nhớ; cần xem **chiều sâu lớn nhất** của các lời gọi chưa kết thúc, cùng những mảng/danh sách được cấp phát trong từng lời gọi.

## 4. Không gian phụ trợ khác không gian tổng như thế nào?

Các tài liệu có thể dùng từ “space complexity” theo các quy ước hơi khác nhau. Để tránh nhầm, trong bài này ta phân biệt:

1. **Bộ nhớ đầu vào:** vùng lưu dữ liệu được truyền cho thuật toán. Ví dụ mảng ban đầu gồm `n` phần tử thường chiếm O(n).
2. **Bộ nhớ phụ trợ (`auxiliary space`):** vùng phát sinh để tính toán ngoài vùng đầu vào, gồm biến tạm, cấu trúc trung gian, ngăn xếp đệ quy, v.v.
3. **Bộ nhớ đầu ra:** vùng chứa kết quả được tạo mới. Một số giáo trình **tính** đầu ra vào không gian phụ trợ, số khác **tách riêng đầu ra** khỏi phần bộ nhớ làm việc. Luôn nêu rõ quy ước khi so sánh.
4. **Bộ nhớ tổng:** bao gồm bộ nhớ đầu vào cùng các vùng phát sinh; khi cần báo cáo chính xác, tách cả vùng đầu ra.

**Quy ước dùng cho các bảng dưới đây:** `S_aux` là **bộ nhớ bổ sung ngoài đầu vào, kể cả bộ nhớ đầu ra mới được tạo**, trừ khi ô bảng nói rõ “không tính đầu ra”. Với cấu trúc dữ liệu đang lưu `n` phần tử, lượng bộ nhớ để **duy trì chính cấu trúc** sẽ được ghi riêng, tránh nhầm với bộ nhớ tạm cho một thao tác.

### So sánh sao chép và sửa tại chỗ

```python
def reversed_copy(values: list[int]) -> list[int]:
    return values[::-1]

def reverse_in_place(values: list[int]) -> None:
    left, right = 0, len(values) - 1
    while left < right:
        values[left], values[right] = values[right], values[left]
        left += 1
        right -= 1
```

| Cách đảo mảng | Thời gian | Bộ nhớ phụ trợ | Tác động lên đầu vào |
|---|---|---|---|
| `reversed_copy` với lát cắt | Θ(n) | Θ(n) để tạo danh sách kết quả | Không sửa mảng gốc |
| `reverse_in_place` với hai con trỏ | Θ(n) | Θ(1) | Thay đổi thứ tự trong mảng gốc |

Ở đây, `reversed_copy` có bộ nhớ **làm việc tạm** không đáng kể ngoài danh sách kết quả; nếu giáo trình loại trừ đầu ra, có thể ghi O(1) *working space* và O(n) *output space*. Điều đáng nhớ là **tổng bộ nhớ mới cấp phát vẫn tăng theo n**. Với `reverse_in_place`, đầu vào vẫn đã chiếm O(n); gọi nó là “O(1) bộ nhớ phụ trợ” **không** có nghĩa toàn bộ chương trình chỉ dùng O(1) byte.

### Ngăn xếp lời gọi là bộ nhớ

- Duyệt danh sách liên kết bằng vòng lặp chỉ giữ một con trỏ hiện tại: thường O(1) bộ nhớ phụ trợ.
- Duyệt bằng đệ quy tới cuối một danh sách `n` nút: O(n) khung lời gọi.
- Duyệt đệ quy cây nhị phân: O(h) ngăn xếp, với `h` là chiều cao cây; cây cân bằng có `h = O(log n)`, cây lệch có `h = O(n)`.
- Duyệt BFS trên đồ thị với danh sách kề: mảng đánh dấu đỉnh đã thăm và queue có thể cùng cần **O(V)** bộ nhớ phụ trợ.

Khi đánh giá thuật toán đệ quy trong Python, cần nhớ giới hạn độ sâu đệ quy của môi trường chạy. Một hàm đúng về mặt toán học vẫn có thể bị `RecursionError` nếu chiều sâu quá lớn.

## 5. Tốt nhất, xấu nhất, trung bình, kỳ vọng và khấu hao

Độ phức tạp thay đổi tùy bộ dữ liệu và chuỗi thao tác. Cần nêu rõ **điều kiện đang phân tích**.

### Trường hợp tốt nhất và xấu nhất

Tìm tuyến tính một mục tiêu trong mảng:

```python
def linear_search(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value == x:
            return i
    return -1
```

- **Tốt nhất Θ(1):** phần tử đầu tiên đã bằng `x`.
- **Xấu nhất Θ(n):** `x` ở cuối hoặc không có trong mảng.
- **Trung bình Θ(n)** theo mô hình vị trí xuất hiện phân bố đều, hoặc xác suất không xuất hiện không giảm đáng kể khi n tăng. Nếu phân bố truy vấn lệch mạnh về phần tử đầu, thời gian trung bình có thể khác.

Không thể nói “trung bình O(n)” mà không xét giả thiết về phân bố đầu vào. Trường hợp xấu nhất, ngược lại, nêu giới hạn bảo đảm cho mọi đầu vào hợp lệ có cùng kích thước.

### Kỳ vọng và thao tác bảng băm

Tra cứu trong hash table thường có thời gian **O(1) kỳ vọng/trung bình** nếu hàm băm phân bố khóa tốt và hệ số tải được kiểm soát. Nhưng nhiều khóa va chạm có thể dẫn tới **O(n) trong trường hợp xấu nhất**, tùy cơ chế xử lý va chạm.

Các chữ “kỳ vọng” và “trung bình” dễ bị dùng lẫn nhau: phân tích **kỳ vọng** phải nói rõ biến ngẫu nhiên đến từ đâu (ví dụ bộ chọn hàm băm ngẫu nhiên); phân tích **trung bình** cần giả định phân bố bộ dữ liệu hoặc chuỗi truy vấn.

### Khấu hao với mảng động

Giả sử mảng động có chính sách **nhân đôi sức chứa** mỗi lần đầy:

1. Hầu hết lệnh thêm phần tử vào cuối chỉ ghi vào một ô: O(1).
2. Một số lệnh phải cấp phát mảng lớn hơn và sao chép `k` phần tử cũ: O(k).
3. Qua `n` lần thêm từ mảng rỗng, tổng số phần tử đã sao chép khi sức chứa tăng gần gấp đôi là `1 + 2 + 4 + ... < 2n`.
4. Vì tổng chi phí cho `n` lần thêm là O(n), chi phí **khấu hao của mỗi lần thêm là O(1)**.

Khấu hao khác chi phí kỳ vọng: lập luận này xem **tổng trên chuỗi thao tác**, không yêu cầu đầu vào ngẫu nhiên. Một thao tác đơn lẻ vẫn có thể mất O(n).

## 6. Cùng một yêu cầu, hai cách làm: đánh đổi thời gian và bộ nhớ

Bài toán: kiểm tra danh sách có giá trị lặp lại hay không.

Cách thứ nhất so sánh các cặp, gần như không dùng thêm bộ nhớ:

```python
def has_duplicate_pairs(values: list[int]) -> bool:
    n = len(values)
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] == values[j]:
                return True
    return False
```

Trong trường hợp xấu nhất, thuật toán so sánh `n(n-1)/2` cặp: **Θ(n²) thời gian, Θ(1) bộ nhớ phụ trợ**.

Cách thứ hai dùng `set` để ghi nhớ những giá trị đã thấy:

```python
def has_duplicate_set(values: list[int]) -> bool:
    seen: set[int] = set()
    for value in values:
        if value in seen:
            return True
        seen.add(value)
    return False
```

Nếu mỗi thao tác `set` có chi phí kỳ vọng O(1), tổng là **O(n) thời gian kỳ vọng**; bộ nhớ phụ trợ **O(k)**, trong đó `k ≤ n` là số giá trị phân biệt đã lưu trước khi hàm kết thúc. Trường hợp xấu nhất, va chạm băm bệnh lý có thể khiến thời gian tăng đến O(n²). Cách này còn đòi phần tử có thể băm và phép bằng nhau nhất quán với hàm băm.

| Tiêu chí | So sánh cặp | Dùng tập băm |
|---|---|---|
| Độ phức tạp thời gian xấu nhất | Θ(n²) | Có thể O(n²) với va chạm cực đoan |
| Thời gian kỳ vọng điển hình | O(n²) (nếu không có trùng hoặc trùng xuất hiện muộn) | O(n) với băm tốt |
| Bộ nhớ phụ trợ | Θ(1) | O(k), xấu nhất O(n) |
| Điều kiện dữ liệu | Cần so sánh bằng nhau | Cần băm được, quan hệ bằng nhau và băm tương thích |

**Khi nào chọn cách nào?** Với dữ liệu lớn và có đủ RAM, `set` thường hợp lý. Khi bộ nhớ cực kỳ hạn chế, đầu vào nhỏ hoặc phần tử không thể băm, so sánh cặp có thể phù hợp. Việc chọn phụ thuộc vào ràng buộc của **bài toán thực**, không chỉ vào Big-O.

## 7. Chi phí thao tác trong các cấu trúc dữ liệu thường gặp

Các bảng dưới đây sử dụng mô hình chi phí đơn vị với khóa/giá trị kích thước giới hạn; `n` là số phần tử đang lưu. “Chi phí lưu trữ” là bộ nhớ để **duy trì dữ liệu của cấu trúc**, khác với chi phí phụ trợ cho một thao tác.

| Cấu trúc/cài đặt | Thao tác tiêu biểu | Thời gian | Ghi chú về bộ nhớ |
|---|---|---|---|
| **Mảng động** | Đọc phần tử theo chỉ số | O(1) | Duy trì n phần tử cần O(n) bộ nhớ, có thể có ô dự trữ. |
| Mảng động | Chèn/xóa ở đầu, cần dời phần tử | O(n) | Thao tác dịch chuyển tại chỗ; có thể phát sinh cấp phát khi đổi sức chứa. |
| Mảng động dùng làm **Stack** | Thêm cuối (`push`) | O(1) khấu hao; O(n) ở lần phải cấp phát/copy | Thỉnh thoảng cần vùng chứa lớn hơn. |
| **Danh sách liên kết đơn** | Thêm/xóa đầu khi có `head` | O(1) | Lưu n nút cần O(n) bộ nhớ, mỗi nút có thêm liên kết. |
| Danh sách liên kết đơn | Tìm phần tử thứ i hoặc tìm theo giá trị | O(n) | Không có truy cập ngẫu nhiên O(1) như mảng. |
| **Queue** dùng mảng vòng mở rộng được | Thêm cuối, lấy đầu | O(1) khấu hao | Giữ chỉ số đầu/cuối; có thể phải cấp phát lại. |
| **Queue** dùng danh sách liên kết có `head` và `tail` | Thêm cuối, lấy đầu | O(1) | Nút cần liên kết; bộ nhớ lưu n phần tử O(n). |
| **Map/Set** dùng bảng băm | Tìm, thêm, xóa theo khóa | O(1) kỳ vọng; trường hợp xấu có thể O(n) | Bộ nhớ bảng và khóa/phần tử thường O(n). |
| **Map** dùng cây tìm kiếm cân bằng | Tìm, thêm, xóa khóa | O(log n) trường hợp xấu | Bộ nhớ O(n), có thông tin liên kết/cân bằng. |
| **Priority Queue** dùng binary heap | Xem min/max | O(1) | Heap với n phần tử có bộ nhớ O(n). |
| Binary heap | Thêm phần tử, lấy min/max | O(log n) | Thao tác sàng lên/xuống có thể dùng O(1) bộ nhớ phụ trợ khi viết lặp. |

Phải tách bạch yêu cầu ADT và cách cài đặt: **Queue** có đặc tả FIFO, nhưng `list.pop(0)` trên Python list phải dồn phần tử nên là O(n); `collections.deque.popleft()` được thiết kế để lấy ở đầu hiệu quả (O(1) theo bảo đảm thao tác thông thường). Một ADT không tự quyết định mọi độ phức tạp nếu chưa chọn biểu diễn.

### Đồ thị: cùng BFS, hai cách biểu diễn

Giả sử duyệt BFS trên đồ thị có `V` đỉnh và `E` cạnh.

- **Danh sách kề:** mỗi đỉnh được đưa vào queue tối đa một lần và mỗi mục cạnh kề được xét một số lần hằng → **O(V + E)** thời gian để duyệt toàn bộ đồ thị (bắt đầu BFS từ mọi thành phần chưa thăm nếu đồ thị không liên thông). Bộ nhớ của *biểu diễn đồ thị* O(V + E); BFS cần thêm O(V) cho tập đánh dấu và queue.
- **Ma trận kề:** để tìm tất cả láng giềng của một đỉnh, cách triển khai thông thường phải quét một hàng dài `V` → **O(V²)** thời gian duyệt toàn bộ. Ma trận lưu trữ O(V²); BFS vẫn cần O(V) bộ nhớ phụ trợ.

Nếu chỉ gọi BFS từ một đỉnh, độ phức tạp theo số đỉnh và cạnh **đến được** có thể nhỏ hơn; trong ma trận kề, việc quét hàng thường vẫn tốn O(V) cho mỗi đỉnh được thăm. Đây là ví dụ điển hình cho việc **biểu diễn dữ liệu ảnh hưởng trực tiếp đến chi phí thuật toán**, dù hành vi duyệt về mặt logic không đổi.

## 8. Quy trình 6 bước để phân tích bài toán mới

1. **Chỉ rõ đầu vào và kích thước:** `n` là số phần tử, hay cần `V, E`, `n, m`? Khóa có kích thước biến đổi không?
2. **Xác định thao tác chủ đạo:** tìm kiếm, chèn/xóa, duyệt, sắp xếp, xử lý ưu tiên hay kiểm tra quan hệ kề?
3. **Chọn mô hình và trường hợp đo:** đơn vị chi phí là gì? Cần bảo đảm xấu nhất, hay chấp nhận kỳ vọng/khấu hao?
4. **Đếm công việc:** vòng lặp chạy bao nhiêu lần; lồng nhau hay nối tiếp; lời gọi đệ quy chia kích thước theo tỉ lệ nào?
5. **Đếm vùng nhớ mới:** biến tạm, bản sao, hash set/map, queue, output mới và ngăn xếp đệ quy; tách bộ nhớ đã có của đầu vào.
6. **So sánh phương án theo yêu cầu:** xét giới hạn RAM, độ trễ xấu nhất, quy mô thường gặp, tác dụng phụ lên dữ liệu và tính đơn giản của cài đặt.

Có thể ghi phân tích thành một đặc tả ngắn:

> **Đầu vào:** mảng `n` số nguyên đã sắp xếp. **Thao tác:** tìm chỉ số của khóa. **Giải pháp:** tìm kiếm nhị phân lặp. **Thời gian:** O(log n) xấu nhất, Ω(1) tốt nhất. **Bộ nhớ phụ trợ:** O(1). **Điều kiện:** thứ tự tăng dần phải được bảo đảm; phần tử trùng có thể khiến hàm trả về một trong các vị trí hợp lệ.

### Những nhầm lẫn thường gặp

- **“Có hai vòng lặp là O(n²).”** Chưa đủ: hai vòng lặp nối tiếp trên cùng n phần tử là O(n); vòng trong cố định 10 lần cũng chỉ cho O(n).
- **“O(1) bộ nhớ tức đầu vào không tốn bộ nhớ.”** Sai: O(1) *phụ trợ* có thể đi cùng một mảng đầu vào O(n).
- **“Hàm chỉ tạo vài biến nên chắc chắn O(1) bộ nhớ.”** Sai nếu gọi đệ quy sâu, cắt mảng, hoặc tạo đối tượng mới bên trong.
- **“O(1) tra cứu hash luôn được bảo đảm.”** Sai: phải nói rõ giả thiết băm, hệ số tải và trường hợp phân tích.
- **“O(n log n) luôn nhanh hơn O(n²) trên mọi đầu vào.”** Sai với n nhỏ hoặc hệ số hằng khác nhau; Big-O chủ yếu mô tả tăng trưởng tiệm cận.
- **“Hàm có thể kết thúc sớm nên độ phức tạp xấu nhất là O(1).”** Sai: phải xem dữ liệu khó nhất, không chỉ dữ liệu may mắn nhất.
- **“Bộ nhớ đầu ra luôn bị bỏ qua.”** Không có quy ước tuyệt đối; hãy nói rõ có tính đầu ra trong auxiliary space hay không.

## 9. Tự kiểm tra và đáp án

**Câu 1.** Hàm duyệt n phần tử và lưu toàn bộ các phần tử thỏa điều kiện vào danh sách mới. Thời gian và không gian phụ trợ nhiều nhất là bao nhiêu nếu kiểm tra điều kiện O(1)?

**Câu 2.** Có hai vòng lặp nối tiếp: vòng đầu `n` lần, vòng sau `n²` lần. Nếu mỗi lượt O(1), tổng là bậc nào?

**Câu 3.** Vì sao `binary_search_recursive` và `binary_search` có cùng bậc thời gian nhưng khác bậc bộ nhớ phụ trợ?

**Câu 4.** Mảng động có một lệnh thêm cuối mất O(n) vì phải mở rộng. Tại sao ta vẫn nói thao tác thêm cuối là O(1) khấu hao?

**Câu 5.** Với đồ thị thưa có `V` đỉnh, `E` cạnh và `E` nhỏ hơn nhiều so với `V²`, nên cân nhắc danh sách kề hay ma trận kề nếu thao tác chủ đạo là BFS? Nêu thời gian duyệt toàn bộ và bộ nhớ biểu diễn.

**Câu 6.** Một thuật toán phải xuất danh sách đảo ngược có độ dài `n` mà không được sửa đầu vào. Có thể kỳ vọng toàn bộ bộ nhớ **mới cấp phát** chỉ O(1) không, nếu kết quả là danh sách vật lý mới?

### Đáp án tham khảo

1. **O(n) thời gian**, **O(n) bộ nhớ phụ trợ** theo quy ước bài này vì danh sách kết quả có thể chứa n phần tử; nếu tách riêng đầu ra, bộ nhớ làm việc có thể O(1) và đầu ra O(n).
2. **Θ(n²)** vì `n + n² = Θ(n²)`.
3. Phiên bản đệ quy dùng khoảng O(log n) khung lời gọi; phiên bản lặp dùng O(1) biến tạm, mặc dù cả hai tìm trong O(log n) bước xấu nhất.
4. Các lần sao chép do mở rộng không xảy ra ở mọi lệnh; với sức chứa tăng theo hệ số cố định lớn hơn 1, tổng số phần tử sao chép qua n lần thêm là O(n).
5. **Danh sách kề** thường phù hợp với đồ thị thưa: biểu diễn O(V + E), duyệt BFS toàn bộ O(V + E), thêm O(V) bộ nhớ phụ trợ. Ma trận kề tốn O(V²) lưu trữ và duyệt kiểu quét hàng O(V²).
6. **Không**, nếu bắt buộc materialize danh sách kết quả n phần tử mới, bộ nhớ cấp phát cho đầu ra là Ω(n). Chỉ có thể gọi “O(1) không gian phụ trợ” khi **quy ước loại trừ bộ nhớ đầu ra**, và phải ghi kèm chi phí đầu ra O(n).

## Ghi nhớ

- **Thời gian** đo tốc độ tăng lượng công việc theo kích thước đầu vào; **không gian phụ trợ** đo bộ nhớ bổ sung phát sinh trong tính toán.
- **O** là giới hạn trên, **Ω** là giới hạn dưới, **Θ** là giới hạn chặt; luôn nói rõ đang xét trường hợp xấu nhất, tốt nhất, kỳ vọng hay khấu hao.
- **Phân tích đúng mã và biểu diễn dữ liệu**: một lát cắt, bản sao, hàng đợi, bảng băm hay ngăn xếp đệ quy có thể đổi hoàn toàn chi phí bộ nhớ.
- **Chọn cấu trúc theo yêu cầu thao tác, bất biến và ràng buộc tài nguyên**; Big-O là công cụ so sánh, không thay thế đo hiệu năng trên dữ liệu và môi trường thực.
