# Chèn, xóa và chi phí dịch chuyển phần tử

Mảng cho phép truy cập phần tử ở vị trí bất kỳ bằng chỉ số trong **O(1)** (với mô hình truy cập bộ nhớ thông thường). Nhưng nếu muốn **chèn** một phần tử vào giữa hoặc **xóa** một phần tử mà vẫn giữ thứ tự của các phần tử còn lại, ta thường phải dịch chuyển cả một đoạn dữ liệu. Đây là nguyên nhân khiến việc thêm/xóa tại đầu mảng có thể tốn **O(n)**, dù đọc phần tử đầu chỉ mất O(1).

Trong chương **Mảng** của học phần cấu trúc dữ liệu, hiểu chi phí dịch chuyển giúp chọn cách biểu diễn phù hợp cho stack, queue, heap và các bài toán quản lý danh sách. Bài này tập trung vào **bất biến của mảng, thuật toán chèn/xóa, cách đếm số phần tử phải dịch, chi phí thời gian và bộ nhớ**, sau đó xét cách tối ưu khi yêu cầu thứ tự thay đổi.

Sau bài học, bạn có thể:

- Minh họa chính xác cách dịch các phần tử khi chèn/xóa ở đầu, giữa và cuối mảng.
- Chứng minh công thức số phần tử dịch khi thao tác tại chỉ số `k`.
- Phân biệt **dịch chuyển trong mảng** với **cấp phát lại mảng động** và sao chép sâu đối tượng.
- Phân tích trường hợp xấu nhất, tốt nhất và chi phí khấu hao cho `append`, `insert`, `pop`.
- Nhận biết khi nào có thể xóa bằng cách thay với phần tử cuối, lọc tại chỗ hoặc dùng cấu trúc dữ liệu khác.

## 1. Mô hình mảng: số phần tử, sức chứa và thứ tự

Xét mảng logic có `n` phần tử, đánh chỉ số từ `0` đến `n - 1`:

```text
Chỉ số:     0    1    2    3    4
Giá trị:   [A]  [B]  [C]  [D]  [E]
            ^                  ^
          đầu mảng           cuối mảng
```

Với **mảng kích thước cố định**, số ô có sẵn bị giới hạn bởi sức chứa đã cấp phát. Với **mảng động**, ta phân biệt:

- **Length/size (`n`):** số phần tử hiện đang hợp lệ.
- **Capacity (`c`):** số vị trí bộ lưu trữ hiện có thể chứa trước khi phải mở rộng, với `0 ≤ n ≤ c`.
- **Bất biến biểu diễn:** các phần tử đang sử dụng chiếm các vị trí logic liên tiếp `[0, n)`; thao tác giữ thứ tự phải duy trì quan hệ trước–sau của các phần tử không bị xóa.

Ví dụ, mảng động có `n = 5` và `c = 8` có thể hình dung như sau:

```text
Chỉ số:    0    1    2    3    4    5    6    7
Dữ liệu:  [A]  [B]  [C]  [D]  [E]  [ ]  [ ]  [ ]
          <------ 5 phần tử -----> <3 ô dự trữ>
```

Ở các ngôn ngữ quản lý bộ nhớ cấp thấp, mảng lưu các ô dữ liệu liên tiếp; địa chỉ phần tử kiểu kích thước cố định thường tính bằng `base + i × element_size`. Trong Python, `list` ở các triển khai phổ biến như CPython là **mảng động chứa các tham chiếu đối tượng**. “Dịch một phần tử” thường là **di chuyển tham chiếu**, không phải sao chép sâu toàn bộ nội dung của đối tượng.

**Phân biệt thay thế với chèn:** lệnh `a[k] = x` ghi đè phần tử tại vị trí `k`, không tăng `n` và không dịch đuôi mảng. **Chèn** phải tăng `n` và tạo vị trí mới để những phần tử cũ phía sau vẫn còn nguyên theo thứ tự.

## 2. Chèn tại chỉ số k: vì sao phải dịch sang phải?

Giả sử đang có `n` phần tử và cần chèn `X` **trước phần tử đang ở chỉ số `k`**, với `0 ≤ k ≤ n`. Để giữ thứ tự, các phần tử từ chỉ số `k` đến `n - 1` phải chuyển sang phải một ô:

```text
Ban đầu, n = 5, chèn X tại k = 2:

Chỉ số:      0    1    2    3    4    5
Trước:      [A]  [B]  [C]  [D]  [E]  [ ]
                           |    |    |
Dịch từ phải sang trái: E: 4→5, D: 3→4, C: 2→3

Sau chèn:   [A]  [B]  [X]  [C]  [D]  [E]
```

Số phần tử phải dịch là:

**`n - k` phần tử**, nếu vùng lưu trữ đã có đủ sức chứa.

Giải thích: các chỉ số ban đầu cần dịch là `k, k + 1, ..., n - 1`, tổng cộng đúng `n - k` vị trí. Mỗi phần tử dịch một ô, sau đó ghi `X` vào `a[k]` và tăng size.

### Phải dịch từ phải sang trái

Khi thao tác trong cùng vùng nhớ, thứ tự sao chép **rất quan trọng**. Nếu ghi `a[k + 1] = a[k]` trước, ta có thể ghi đè dữ liệu ở `a[k + 1]` khi chưa kịp chuyển nó đi. Vì vậy, thao tác chèn tại chỗ phải bắt đầu ở phần tử cuối:

```text
Điều kiện: 0 ≤ k ≤ n và capacity ≥ n + 1

for j = n - 1 downto k:
    a[j + 1] = a[j]

a[k] = X
n = n + 1
```

**Bất biến vòng lặp:** trước mỗi lần chuyển `a[j]` sang `a[j + 1]`, tất cả các phần tử gốc nằm **sau vị trí `j`** đã được dịch sang phải đúng một ô và giữ đúng thứ tự. Do đó, `a[j]` chưa bị ghi đè.

### Chi phí chèn tại từng vị trí

| Vị trí chèn | `k` | Số phần tử dịch | Thời gian nếu còn sức chứa |
|---|---:|---:|---|
| Đầu mảng | `0` | `n` | Θ(n) |
| Giữa mảng | `⌊n/2⌋` | `n - ⌊n/2⌋` | Θ(n) |
| Trước phần tử cuối | `n - 1` (với `n > 0`) | `1` | Θ(1) cho phần dịch |
| Cuối mảng | `n` | `0` | Θ(1) |

Bảng giả định thao tác di chuyển một ô có chi phí O(1). Nếu mảng **đầy**, trước khi chèn còn phải xử lý mở rộng vùng lưu trữ; chi phí đó được phân tích riêng ở mục 5.

## 3. Xóa tại chỉ số k: vì sao phải dịch sang trái?

Giả sử mảng có `n > 0` phần tử và cần xóa phần tử tại chỉ số `k`, với `0 ≤ k < n`. Để duy trì thứ tự, các phần tử sau `k` phải dịch sang trái một ô.

```text
Ban đầu, n = 6, xóa phần tử ở k = 2:

Chỉ số:     0    1    2    3    4    5
Trước:     [A]  [B]  [X]  [C]  [D]  [E]

Dịch từ trái sang phải: C: 3→2, D: 4→3, E: 5→4

Sau xóa:   [A]  [B]  [C]  [D]  [E]  [ ]
```

Số phần tử cần dịch là:

**`n - k - 1` phần tử.**

Đó chính là số chỉ số sau phần tử bị xóa: `k + 1, ..., n - 1`. Ở đây phải dịch **từ trái sang phải** để không ghi đè phần tử nguồn của bước tiếp theo.

```text
Điều kiện: 0 ≤ k < n

removed = a[k]

for j = k to n - 2:
    a[j] = a[j + 1]

n = n - 1
giải phóng hoặc bỏ tham chiếu ở ô a[n] nếu cần
return removed
```

**Bất biến vòng lặp:** trước khi xử lý `j`, mọi phần tử gốc từ `k + 1` đến `j` đã được đưa về trái một ô theo đúng thứ tự; các phần tử phía sau `j` còn nguyên để đọc.

| Vị trí xóa | `k` | Số phần tử dịch | Thời gian |
|---|---:|---:|---|
| Đầu mảng | `0` | `n - 1` | Θ(n) |
| Giữa mảng | `⌊n/2⌋` | `n - ⌊n/2⌋ - 1` | Θ(n) |
| Cuối mảng | `n - 1` | `0` | Θ(1) nếu không cần tái cấp phát lớn |
| Theo giá trị, chưa biết vị trí | Phải tìm `k` trước | Tùy vị trí tìm thấy | O(n) để tìm tuyến tính và dịch |

Một ô không còn thuộc vùng `[0, n)` sau khi giảm size có thể vẫn chứa **giá trị/tham chiếu cũ** trong các cài đặt thủ công. Nếu ngôn ngữ quản lý bộ nhớ bằng tham chiếu, cần xóa liên kết dư thừa khi thích hợp để đối tượng không bị giữ lại ngoài ý muốn. Việc xóa logic không đồng nghĩa vùng bộ nhớ được trả ngay về hệ điều hành.

## 4. Cài đặt bằng Python: quan sát từng bước dịch chuyển

Trong ứng dụng Python, thông thường dùng `list.insert`, `list.pop` hoặc `del`. Dưới đây ta **tự mô phỏng dịch chuyển** để thấy thuật toán và công thức ở hai mục trước.

### Chèn: dịch đuôi sang phải

```python
def insert_at(a: list[int], k: int, value: int) -> None:
    n = len(a)
    if not 0 <= k <= n:
        raise IndexError("insert index out of range")

    # Tạo thêm một vị trí ở cuối; đây cũng có thể là lần mở rộng
    # sức chứa nội bộ của Python list.
    a.append(value)

    # n là chiều dài CŨ, chỉ số mới cuối cùng là n.
    for j in range(n, k, -1):
        a[j] = a[j - 1]

    a[k] = value


data = [10, 20, 30, 40]
insert_at(data, 1, 99)
assert data == [10, 99, 20, 30, 40]

insert_at(data, len(data), 50)
assert data == [10, 99, 20, 30, 40, 50]
```

Với `n` phần tử trước khi chèn, vòng `for` chạy đúng **`n - k` lần**. `append` có thể cấp phát lại và chép thêm các tham chiếu khi cần tăng capacity, nhưng không thay đổi quy tắc thứ tự của vòng dịch chuyển.

### Xóa: dịch đuôi sang trái

```python
def delete_at(a: list[int], k: int) -> int:
    n = len(a)
    if not 0 <= k < n:
        raise IndexError("delete index out of range")

    removed = a[k]

    for j in range(k, n - 1):
        a[j] = a[j + 1]

    # Bỏ phần tử cuối, hiện đang bị trùng sau khi dịch sang trái.
    a.pop()
    return removed


data = [10, 20, 30, 40, 50]
removed = delete_at(data, 2)

assert removed == 30
assert data == [10, 20, 40, 50]
```

Vòng `for` ở đây chạy đúng **`n - k - 1` lần**. Hàm trả về giá trị vừa xóa, đồng thời giảm độ dài danh sách đúng một phần tử.

**Chú ý về API:** hai hàm minh họa **bắt buộc chỉ số hợp lệ theo khoảng xác định**. `list.insert(k, x)` của Python có quy tắc điều chỉnh chỉ số âm và chỉ số vượt phạm vi; `list.pop(k)` chấp nhận chỉ số âm hợp lệ. Khi so sánh mã giả với thư viện, cần phân biệt **đặc tả API** và **thuật toán bên dưới**.

### Dùng sẵn các thao tác chuẩn

```python
a = [10, 20, 30]
a.insert(1, 99)          # [10, 99, 20, 30]
removed = a.pop(2)       # xóa giá trị 20
assert removed == 20
assert a == [10, 99, 30]

a.append(40)             # thêm cuối, O(1) khấu hao
last = a.pop()           # xóa cuối, O(1) khấu hao
assert last == 40
assert a == [10, 99, 30]

a.remove(99)             # tìm giá trị 99 rồi xóa lần xuất hiện đầu
assert a == [10, 30]
```

Lệnh `remove(x)` phải **tìm theo giá trị** trước khi xóa; với list, việc tìm là O(n) trong trường hợp xấu nhất, rồi có thể phải dịch đuôi. Nếu biết sẵn chỉ số, `pop(k)` hoặc `del a[k]` tránh được bước tìm giá trị nhưng vẫn phải dịch phần tử phía sau.

## 5. Chi phí dịch chuyển và mở rộng mảng động là hai khoản khác nhau

Mảng động thường giữ sức chứa lớn hơn hoặc bằng kích thước thực tế. Nếu còn ô dự trữ, chèn vào giữa chỉ cần tạo khoảng trống bằng dịch đuôi. Nếu **đã đầy**, việc tăng capacity có thể yêu cầu cấp phát vùng lưu trữ mới và chuyển **toàn bộ n phần tử/tham chiếu** sang vùng đó.

Ví dụ một mảng động ban đầu có `n = c = 4`:

```text
Trước:       [A][B][C][D]         n=4, capacity=4
Mở rộng:     [A][B][C][D][ ][ ][ ][ ]  capacity=8 (ví dụ)
Chèn X tại 1:[A][X][B][C][D][ ][ ][ ]  n=5
```

Một lần chèn có thể gồm:

1. **Mở rộng capacity nếu cần:** sao chép/chuyển tới O(n) ô.
2. **Dịch đuôi để chừa vị trí:** chính xác `n - k` ô nếu giữ thứ tự.
3. **Ghi giá trị mới và cập nhật size:** O(1).

Vì thế, với chèn tại đầu hoặc giữa, **trường hợp xấu nhất là O(n)** ngay cả khi không cấp phát lại. Với chèn vào cuối, không có phần tử đuôi phải dịch, nên chi phí chủ yếu đến từ chiến lược mở rộng.

### Vì sao thêm cuối được gọi là O(1) khấu hao?

Giả sử chiến lược của một mảng động là **nhân đôi capacity khi đầy**:

- Các lần thêm còn ô trống chỉ ghi vào vị trí cuối: O(1).
- Lần thêm khi đầy có thể di chuyển O(n) ô để mở rộng: O(n) cho **một thao tác riêng lẻ**.
- Qua `m` lần thêm từ mảng rỗng, tổng số phần tử đã chuyển trong các lần nhân đôi được chặn bởi `1 + 2 + 4 + ... < 2m`.
- Do đó, tổng chi phí `m` lần thêm là O(m), tương ứng **O(1) khấu hao cho mỗi lần thêm cuối**.

“Khấu hao” phân bổ những lần mở rộng hiếm gặp lên cả chuỗi thao tác; **không** có nghĩa mọi `append` đều có thời gian chạy cố định. Đây là lập luận cho chiến lược tăng capacity theo hệ số lớn hơn 1. Một thư viện cụ thể có thể dùng chính sách tăng trưởng khác, và cần xem bảo đảm của thư viện khi yêu cầu độ trễ chặt chẽ.

### Bảng tổng hợp thao tác

| Thao tác với mảng động có `n` phần tử | Số ô cần dịch vì giữ thứ tự | Thời gian thông thường | Bộ nhớ phụ trợ |
|---|---:|---|---|
| Đọc/ghi đè tại chỉ số hợp lệ `k` | 0 | O(1) | O(1) |
| Thêm cuối (`append`) | 0 | O(1) **khấu hao**, O(n) khi cấp phát lại | Thường O(1) ngoài vùng lưu trữ tăng thêm; lần mở rộng có thể cần O(n) vùng tạm |
| Chèn tại `k` | `n - k` | O(n) trường hợp xấu nhất | O(1) khi còn capacity; cấp phát lại có thể cần thêm O(n) |
| Xóa tại `k`, giữ thứ tự | `n - k - 1` | O(n) trường hợp xấu nhất | O(1) trong thao tác dịch tại chỗ; cơ chế co capacity tùy thư viện |
| Xóa cuối (`pop()`) | 0 | Thường O(1) khấu hao | O(1) nếu không phải tái cấp phát |
| Tìm phần tử theo giá trị | Không áp dụng | O(n) trường hợp xấu nhất | O(1) |

**Lưu ý về bộ nhớ:** với cấu trúc mảng động, vùng lưu trữ nền vốn chiếm O(n) theo chính sách sức chứa hợp lý. Khi nói thao tác chèn/xóa “O(1) bộ nhớ phụ trợ”, ta đang xét các biến/ô tạm **ngoài vùng lưu trữ đã có** trong trường hợp không cần cấp phát lại. Không được suy ra rằng toàn bộ mảng chỉ chiếm O(1) bộ nhớ.

Ở thời điểm tái cấp phát, một số trình cấp phát có thể mở rộng tại chỗ, số khác tạm thời giữ cả vùng cũ lẫn vùng mới. Vì vậy, **đỉnh bộ nhớ sử dụng** thực tế có thể khác nhau. Đối với Python list, di chuyển các tham chiếu không đồng nghĩa deep copy các đối tượng được lưu.

## 6. Giữ thứ tự là yêu cầu quyết định số bước dịch chuyển

Nếu hợp đồng bài toán cho phép **đổi thứ tự**, có thể xóa phần tử tại vị trí `k` bằng cách lấy phần tử cuối lấp vào chỗ trống, sau đó giảm size:

```python
def remove_unordered(a: list[int], k: int) -> int:
    if not 0 <= k < len(a):
        raise IndexError("delete index out of range")

    removed = a[k]
    a[k] = a[-1]   # Lấp lỗ bằng phần tử cuối.
    a.pop()        # Bỏ ô cuối đang thừa.
    return removed


items = [10, 20, 30, 40, 50]
removed = remove_unordered(items, 1)

assert removed == 20
assert items == [10, 50, 30, 40]  # Không còn giữ thứ tự ban đầu.
```

Khi biết `k`, cách này chỉ cần một phép gán và một phép `pop` ở cuối: **O(1) khấu hao thời gian** trong mảng động thông thường, **O(1) bộ nhớ phụ trợ**. Chi phí không phụ thuộc khoảng cách từ `k` tới cuối. Cái giá phải trả là phần tử cuối đổi sang vị trí `k`, nên thứ tự tương đối của các phần tử **không còn được bảo toàn**.

| Tình huống | Có thể xóa không giữ thứ tự? | Lý do |
|---|---|---|
| Tập thực thể trong một mô phỏng, chỉ quan tâm tồn tại | **Có thể** | Không yêu cầu thứ tự các phần tử khi duyệt. |
| Hàng đợi xử lý yêu cầu theo FIFO | **Không** | Vi phạm quy tắc đến trước phục vụ trước. |
| Danh sách điểm sắp xếp theo thời gian | **Không** | Phải giữ thứ tự thời gian. |
| Kho chứa đối tượng có bảng tra cứu chỉ số riêng | **Có điều kiện** | Phải cập nhật bảng chỉ số cho phần tử bị chuyển chỗ. |
| Mảng đã được sắp xếp để tìm kiếm nhị phân | **Thông thường không** | Đưa phần tử cuối vào giữa có thể phá thứ tự sắp xếp. |

Nếu có nhiều thành phần khác đang lưu **chỉ số** của phần tử, đổi vị trí của phần tử cuối cũng có thể làm những chỉ số đó không còn đúng. Giải pháp xóa O(1) chỉ hợp lệ khi **hợp đồng dữ liệu** cho phép, và khi mọi cấu trúc phụ trợ liên quan được cập nhật phù hợp.

## 7. Xóa hàng loạt: tránh lặp lại chi phí O(n)

Giả sử cần xóa tất cả số chẵn khỏi một mảng có `n` phần tử. Một cách viết dễ nhầm là tìm số chẵn rồi gọi `pop(i)` nhiều lần. Nếu nhiều phần tử bị xóa ở đầu, các đoạn đuôi bị dịch lặp đi lặp lại, và tổng chi phí có thể lên tới **Θ(n²)**.

### Lọc tại chỗ bằng hai chỉ số

Nếu phải giữ thứ tự các phần tử còn lại, dùng một chỉ số **đọc** và một chỉ số **ghi**:

```python
def remove_evens_in_place(a: list[int]) -> None:
    write = 0

    for read in range(len(a)):
        value = a[read]
        if value % 2 != 0:
            a[write] = value
            write += 1

    # Bỏ toàn bộ phần đuôi không còn hợp lệ.
    del a[write:]


data = [2, 5, 4, 7, 8, 9]
remove_evens_in_place(data)
assert data == [5, 7, 9]
```

**Bất biến vòng lặp:** sau khi xử lý các vị trí `[0, read)`, đoạn `a[0:write]` chứa chính xác những phần tử cần giữ theo thứ tự ban đầu; mọi giá trị thuộc đoạn này đã được đặt vào vị trí cuối cùng của nó. Vì `write ≤ read`, phép ghi không phá hủy phần tử chưa được đọc.

- Duyệt toàn bộ `n` phần tử một lần, mỗi phần tử giữ lại được ghi tối đa một lần.
- Xóa một lần đoạn đuôi dài tối đa `n`.
- Tổng thời gian **Θ(n)** và bộ nhớ phụ trợ **Θ(1)** ngoài vùng lưu trữ mảng hiện có, theo mô hình thao tác phần tử cố định. Cơ chế thu hẹp capacity của thư viện có thể có chi phí cấp phát riêng.

Nếu không cần sửa đầu vào, có thể dùng phép lọc tạo danh sách mới:

```python
data = [2, 5, 4, 7, 8, 9]
odds = [value for value in data if value % 2 != 0]

assert odds == [5, 7, 9]
assert data == [2, 5, 4, 7, 8, 9]
```

Cách này cũng **O(n) thời gian**, nhưng bộ nhớ cho danh sách kết quả có thể **O(n)**; ưu điểm là giữ nguyên mảng gốc. Lựa chọn phụ thuộc hợp đồng hàm có được sửa đầu vào hay không.

### Tránh xóa ngay khi đang duyệt bằng vòng for

```python
values = [2, 4, 6, 7]
for value in values:
    if value % 2 == 0:
        values.remove(value)  # Mã dễ bỏ sót phần tử sau khi danh sách co lại.
```

Khi xóa một phần tử, các phần tử tiếp theo bị dịch sang trái trong lúc bộ lặp đang đi tiếp. Kết quả có thể bỏ qua một số giá trị cần xóa. Ngoài rủi ro logic, `remove` còn phải tìm giá trị và dịch đuôi, nên thao tác lặp có thể tốn O(n²). Nên sử dụng thuật toán hai chỉ số hoặc tạo danh sách mới theo yêu cầu bài toán.

## 8. Tình huống ứng dụng: mảng so với cấu trúc khác

### Queue: lấy ở đầu mảng nhiều lần

Nếu dùng `list.pop(0)` để phục vụ FIFO, mỗi lần lấy đầu phải dịch `n - 1` phần tử. Lấy lần lượt hết `n` công việc bằng cách này cần tổng:

```text
(n - 1) + (n - 2) + ... + 1 + 0
= n(n - 1) / 2
= Θ(n²) bước dịch chuyển.
```

Với hàng đợi FIFO, `collections.deque` hỗ trợ `append` phía cuối và `popleft` phía đầu với **O(1)** cho các thao tác đầu/cuối theo bảo đảm thông thường. Một giải pháp khác là **mảng vòng (circular buffer)**: quản lý chỉ số đầu và cuối, tránh dịch tất cả phần tử mỗi lần lấy ra; thao tác thêm/lấy có thể O(1) (khấu hao nếu cần tự động mở rộng).

```python
from collections import deque

queue = deque(["task-A", "task-B", "task-C"])
queue.append("task-D")
assert queue.popleft() == "task-A"
assert list(queue) == ["task-B", "task-C", "task-D"]
```

### Stack: thao tác ở cuối mảng

Với Stack LIFO, dùng cuối mảng làm đỉnh là lựa chọn tự nhiên: `append` và `pop()` ở cuối không cần dịch đuôi. Do đó, Python list phù hợp cho stack trong nhiều bài toán.

### Danh sách liên kết: O(1) chỉ khi đã biết vị trí nút

Trong danh sách liên kết đơn, nếu đã có tham chiếu tới nút **đứng trước** vị trí cần chèn/xóa, thay liên kết thường cần O(1) thao tác; không phải dời các phần tử liên tiếp. Nhưng để **tìm nút ở chỉ số k** từ đầu danh sách vẫn cần O(k), và mỗi nút có thêm chi phí con trỏ/cấp phát. Vì thế, “chèn vào giữa danh sách liên kết O(1)” chỉ đúng **khi vị trí liên kết cần sửa đã được xác định**.

### Mảng vẫn hữu ích khi chèn/xóa ít xảy ra

Mảng có ưu điểm về truy cập ngẫu nhiên O(1) và tính cục bộ bộ nhớ: dữ liệu hoặc các tham chiếu tới dữ liệu được lưu liên tiếp, thường có lợi cho CPU cache. Nếu hệ thống chủ yếu **duyệt, đọc theo chỉ số**, còn chèn/xóa ở giữa rất hiếm, mảng động vẫn có thể là lựa chọn tốt hơn danh sách liên kết mặc dù một số thao tác cập nhật tốn O(n).

### Mảng đã sắp xếp: tìm nhanh nhưng chèn vẫn phải dịch

Với mảng sắp xếp, tìm vị trí chèn bằng tìm kiếm nhị phân có thể tốn **O(log n)**, nhưng để chèn vào đó và giữ thứ tự vẫn phải dịch **O(n)** phần tử trong trường hợp xấu nhất. Vì vậy, tổng chi phí chèn vẫn **O(n)**. Đây là ví dụ cho thấy cần tính **toàn bộ các bước** của thao tác, không chỉ bước tìm vị trí.

## 9. Những lỗi và góc cạnh cần kiểm tra

| Tình huống | Chèn đúng | Xóa đúng |
|---|---|---|
| Mảng rỗng (`n = 0`) | Chỉ số `k = 0` hợp lệ; không dịch ô nào. | Không có chỉ số hợp lệ; phải báo lỗi hoặc trả kết quả theo hợp đồng API. |
| Thao tác ở đầu | Dịch `n` phần tử sang phải. | Dịch `n - 1` phần tử sang trái nếu `n > 0`. |
| Thao tác ở cuối | Chèn tại `k = n`, không dịch đuôi. | Xóa tại `k = n - 1`, không dịch đuôi. |
| Chỉ số âm hoặc vượt biên | Phải xác định quy tắc API; bản cài đặt thủ công trong bài báo lỗi. | Tương tự; không được truy cập ngoài mảng. |
| Mảng cố định đã đầy | Cần từ chối chèn hoặc cấp vùng mới theo thiết kế. | Sau xóa phải cập nhật size; dung lượng cấp phát có thể giữ nguyên. |
| Có phần tử trùng nhau | Chèn theo chỉ số không bị ảnh hưởng. | Xóa theo chỉ số xác định rõ phần tử; xóa theo giá trị phải quy định xóa lần xuất hiện nào. |
| Có đối tượng mutable làm phần tử | Chèn di chuyển tham chiếu, có thể vẫn cùng đối tượng. | Dịch và xóa ô không tự động deep copy hoặc hủy đối tượng khi còn tham chiếu khác. |

Trong mã C/C++ thao tác trực tiếp trên vùng nhớ, khi **dời một đoạn có vùng nguồn và đích chồng lấp**, cần dùng vòng lặp theo đúng hướng hoặc API có ngữ nghĩa xử lý overlap. Chẳng hạn, `memmove` có hỗ trợ vùng nhớ chồng lấp đối với dữ liệu phù hợp, còn `memcpy` không bảo đảm khi hai vùng chồng nhau. Đồng thời, cần bảo đảm đủ capacity và tránh truy cập ngoài vùng được cấp phát. Với đối tượng C++ không thể di chuyển bằng cách sao chép byte tùy tiện, phải dùng thao tác dịch/chèn phù hợp với kiểu đối tượng và thư viện container.

## 10. Bài tập tự kiểm tra

**Câu 1.** Mảng có `n = 12` phần tử. Chèn một phần tử vào chỉ số `k = 3` khi còn capacity. Có bao nhiêu phần tử phải dịch? Xóa tại chỉ số `k = 3` của mảng 12 phần tử có bao nhiêu phần tử phải dịch?

**Câu 2.** Mảng ban đầu là `[4, 8, 12, 16, 20]`. Chèn `10` tại chỉ số `2`, sau đó xóa phần tử ở chỉ số `4`. Hãy viết mảng sau từng bước và đếm số lần dịch đuôi của mỗi thao tác.

**Câu 3.** Vì sao bắt đầu vòng dịch **từ trái sang phải** khi chèn tại chỗ có thể làm mất dữ liệu? Ngược lại, vì sao xóa thường phải dịch từ trái sang phải?

**Câu 4.** Một hệ thống thực hiện `n` lần `pop(0)` để lấy hết dữ liệu từ list có `n` phần tử. Hãy chứng minh tổng số bước dịch là Θ(n²). Nên thay cấu trúc nào nếu đây là hàng đợi FIFO?

**Câu 5.** Khi nào có thể dùng kỹ thuật lấy phần tử cuối lấp vào vị trí cần xóa? Nêu một yêu cầu bài toán khiến kỹ thuật này **không hợp lệ**.

**Câu 6.** Một mảng đã sắp xếp có `n` phần tử. Tìm vị trí của phần tử mới bằng tìm kiếm nhị phân mất O(log n). Có được kết luận toàn bộ thao tác chèn là O(log n) không? Vì sao?

**Câu 7.** Chỉ ra chi phí thời gian và bộ nhớ phụ trợ của thuật toán hai chỉ số giữ lại số lẻ trong mục 7. Vì sao nó thường tốt hơn việc gọi `remove` nhiều lần?

### Gợi ý đáp án

1. Chèn dịch `n - k = 12 - 3 = 9` phần tử; xóa dịch `n - k - 1 = 12 - 3 - 1 = 8` phần tử.
2. Sau chèn: `[4, 8, 10, 12, 16, 20]`, dịch `5 - 2 = 3` phần tử. Sau xóa chỉ số 4 (giá trị 16): `[4, 8, 10, 12, 20]`, dịch `6 - 4 - 1 = 1` phần tử.
3. Khi chèn, dịch trái sang phải ghi đè phần tử nguồn kế tiếp; phải dịch phải sang trái. Khi xóa, dịch trái sang phải sẽ đọc phần tử ở bên phải vẫn chưa bị ghi đè.
4. Tổng số phần tử dịch là `(n - 1) + ... + 0 = n(n - 1)/2 = Θ(n²)`. Dùng `deque` hoặc queue cài bằng mảng vòng.
5. Chỉ dùng khi không cần giữ thứ tự; không phù hợp cho hàng đợi FIFO, danh sách có thứ tự thời gian hoặc mảng phải giữ sắp xếp.
6. Không. Tìm vị trí O(log n) nhưng dịch đuôi O(n), nên thao tác chèn có trường hợp xấu nhất O(n).
7. Duyệt mỗi phần tử một lượt, xóa đuôi một lần: **Θ(n) thời gian**, **Θ(1) bộ nhớ phụ trợ** khi chỉ dùng biến/chỉ số ngoài list hiện có. Gọi `remove` lặp lại có thể quét tìm và dịch đuôi nhiều lần, làm tổng chi phí lên O(n²).

## Ghi nhớ

- Với mảng có `n` phần tử và chỉ số `k`, **chèn giữ thứ tự** cần dịch `n - k` phần tử sang phải; **xóa giữ thứ tự** cần dịch `n - k - 1` phần tử sang trái.
- **Chèn dịch từ phải sang trái; xóa dịch từ trái sang phải** để không làm mất dữ liệu nguồn.
- **Thêm/xóa cuối** tránh dịch đuôi; thêm cuối mảng động thường **O(1) khấu hao**, nhưng có thể có lần **O(n)** do mở rộng sức chứa.
- Nếu **không phải giữ thứ tự**, xóa bằng cách đổi với phần tử cuối có thể đạt **O(1) khấu hao**, đổi lại vị trí các phần tử bị thay đổi.
- Khi có **nhiều lần xóa**, dùng lọc tại chỗ trong một lượt để tránh tổng chi phí dịch chuyển có thể lên Θ(n²).
- Hãy chọn mảng hay cấu trúc khác dựa trên **bất biến, thứ tự cần bảo toàn, thao tác thường xuyên và chi phí thời gian/bộ nhớ** của toàn bộ quy trình.
