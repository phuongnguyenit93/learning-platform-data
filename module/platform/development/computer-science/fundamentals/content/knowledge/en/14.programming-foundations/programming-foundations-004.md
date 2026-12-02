# Vòng lặp, điều kiện dừng và các dạng duyệt dữ liệu

Một chương trình cần duyệt từng bài học để tính điểm trung bình, tìm bài chưa hoàn thành, kiểm tra dữ liệu đầu vào hoặc đọc các trang kết quả từ một API. Cách giải thường có cùng cấu trúc: **lặp một thao tác**, **cập nhật trạng thái**, **kiểm tra điều kiện** và **dừng khi đạt mục tiêu**. Tuy nhiên, một lỗi nhỏ như duyệt thiếu phần tử cuối, quên cập nhật biến điều khiển hoặc sửa danh sách ngay trong lúc duyệt có thể làm chương trình trả kết quả sai hay không bao giờ kết thúc.

**Vòng lặp** (*loop/iteration*) là cấu trúc điều khiển cho phép thực hiện một khối lệnh nhiều lần. Để dùng vòng lặp đúng, ta cần hiểu không chỉ cú pháp `for` và `while`, mà cả **bất biến**, **điều kiện dừng**, **thứ tự duyệt**, **chi phí xử lý** và **mối quan hệ giữa trạng thái đang duyệt với dữ liệu được cập nhật**.

Bài thuộc chương **Nền tảng lập trình** của **COMPUTER_SCIENCE_FUNDAMENTALS**, chương trình xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối kiến thức với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Các ví dụ chính sử dụng **Python 3.10+**; ý tưởng cốt lõi có thể chuyển sang những ngôn ngữ khác với cú pháp tương ứng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt việc lặp theo **các phần tử đã biết** với việc lặp **đến khi đạt điều kiện**; chọn `for` hoặc `while` phù hợp.
2. Giải thích ba phần của một vòng lặp: **khởi tạo**, **điều kiện/nguồn phần tử** và **cập nhật tiến triển**.
3. Viết và kiểm tra **bất biến vòng lặp** (*loop invariant*) cùng **độ đo giảm** (*loop variant/ranking function*) để lập luận về tính đúng và tính dừng.
4. Dùng `range` với khoảng nửa mở `[start, stop)`, xử lý chỉ số bắt đầu từ 0 và tránh lỗi **off-by-one**.
5. Duyệt danh sách, tuple, chuỗi, từ điển, tập hợp, ma trận và iterator bằng cách phù hợp với ngữ nghĩa dữ liệu.
6. Vận dụng `enumerate`, `zip`, `break`, `continue`, `for...else`, phép tổng hợp và **phát hiện sớm**.
7. Nhận ra mô hình **hai con trỏ**, **cửa sổ trượt**, **lọc/ánh xạ**, **duyệt ngược** và **vòng lặp lồng nhau**.
8. Đánh giá thời gian, bộ nhớ, thao tác I/O, tính an toàn khi sửa dữ liệu và rủi ro của luồng dữ liệu **có thể không kết thúc**.
9. Thiết kế kiểm thử cho tập rỗng, một phần tử, phần tử trùng, điều kiện không bao giờ đạt và yêu cầu dừng/cancel.

## 2. Mô hình chung của một vòng lặp

Một vòng lặp có thể được mô tả bằng bốn thành phần:

```text
Trạng thái ban đầu
       |
       v
Kiểm tra điều kiện / lấy phần tử tiếp theo
       |
       +-- Không còn việc --> Kết thúc
       |
       v
Thực hiện thân vòng lặp
       |
       v
Cập nhật trạng thái tiến triển
       |
       +---------------------> Quay lại bước kiểm tra
```

**Trạng thái vòng lặp** có thể bao gồm chỉ số `i`, tổng tích lũy, tập phần tử đã thăm, số lần thử hoặc vị trí của một con trỏ đọc dữ liệu. Vòng lặp có thể có tác dụng phụ lên các đối tượng, tệp hoặc hệ thống bên ngoài.

Ba câu hỏi quan trọng trước khi viết:

- **Mỗi lượt đang xử lý điều gì?** Một phần tử, một chỉ số, một cặp, một trang dữ liệu hay một sự kiện?
- **Sau lượt đó, điều gì chắc chắn đã tiến triển?** Chỉ số tăng, số phần tử chưa xử lý giảm, con trỏ đọc tiến lên hay trạng thái hệ thống thay đổi?
- **Khi nào được phép dừng?** Đã xử lý hết, tìm thấy đáp án, đạt ngưỡng, hết dữ liệu, nhận tín hiệu hủy hoặc vượt giới hạn thử?

### 2.1. Lặp không đồng nghĩa với chỉ “chạy nhiều lần”

Một vòng lặp đúng phải thực hiện **công việc có nghĩa theo đặc tả**. Chẳng hạn, một chương trình lặp 100 lần rồi trả 0 luôn kết thúc, nhưng không giải đúng bài toán tính tổng. Ngược lại, một chương trình tính tổng chính xác với các đầu vào nhỏ vẫn có thể bị **vòng lặp vô hạn** ở trường hợp biên.

Độ đúng của vòng lặp cần cả hai yếu tố:

1. **Đúng bộ phận:** nếu kết thúc, trạng thái cuối đáp ứng hậu điều kiện.
2. **Tính dừng:** chương trình kết thúc trên các đầu vào thuộc miền đã cam kết dừng.

## 3. `for` và `while`: chọn theo điều khiển vòng lặp

Trong Python, `for` đi qua lần lượt các phần tử của một **iterable**; `while` kiểm tra một **biểu thức điều kiện** trước mỗi lượt.

### 3.1. `for` khi có tập phần tử cần duyệt

```python
lessons = ["logic", "algorithms", "data-structures"]

for lesson in lessons:
    print("Đang xét:", lesson)
```

Khi danh sách không bị thay đổi theo cách ảnh hưởng đến iterator trong lúc chạy, mỗi phần tử được cung cấp theo thứ tự của danh sách. Không cần tự quản lý chỉ số khi mục tiêu chỉ là đọc từng phần tử.

`for` cũng có thể đi qua `range`, file, tuple, dict, tập hợp và iterator sinh dữ liệu theo yêu cầu. **Không phải iterable nào cũng có số phần tử biết trước hoặc hữu hạn.** Một iterator được thiết kế để sinh vô hạn vẫn có thể khiến `for` không tự kết thúc.

### 3.2. `while` khi số lượt phụ thuộc điều kiện

```python
remaining = 5
while remaining > 0:
    print("Còn:", remaining)
    remaining -= 1

assert remaining == 0
```

Ở đây:

- **Khởi tạo:** `remaining=5`.
- **Điều kiện duy trì:** `remaining>0`.
- **Tiến triển:** `remaining-=1` ở mỗi lượt.
- **Kết thúc:** khi `remaining=0`, điều kiện sai.

Nếu quên lệnh giảm `remaining`, điều kiện vẫn đúng và chương trình có thể lặp vô hạn.

### 3.3. So sánh

| Tiêu chí | `for` | `while` |
| --- | --- | --- |
| Cơ chế điều khiển | Lấy phần tử tiếp theo từ iterable | Kiểm tra điều kiện trước mỗi lượt |
| Thích hợp | Duyệt phần tử, `range`, iterator | Thử đến khi đạt điều kiện, tìm ranh giới, đọc theo tín hiệu |
| Số lượt | Do iterable quyết định; có thể chưa biết trước | Do trạng thái và điều kiện quyết định |
| Rủi ro phổ biến | Duyệt nhầm, sửa container khi duyệt, iterator vô hạn | Quên tiến triển, sai điều kiện dừng |
| Kết thúc thông thường | Iterable hết phần tử | Điều kiện trở thành sai |

Không nên xem `for` “luôn an toàn” hoặc `while` “luôn nguy hiểm”. Đúng hay sai phụ thuộc **nguồn dữ liệu, điều kiện và bất biến**.

## 4. `range`, chỉ số bắt đầu từ 0 và khoảng nửa mở

Trong Python, `range(start, stop, step)` tạo dãy số nguyên cách đều; **bao gồm start nhưng không bao gồm stop**. `step` mặc định là 1 và không được bằng 0.

```python
assert list(range(5)) == [0, 1, 2, 3, 4]
assert list(range(2, 7)) == [2, 3, 4, 5, 6]
assert list(range(1, 8, 2)) == [1, 3, 5, 7]
assert list(range(5, 0, -2)) == [5, 3, 1]
assert list(range(0)) == []
```

Mảng có `n` phần tử có các chỉ số hợp lệ `0,1,...,n-1`; đây là lý do:

```python
items = [10, 20, 30]
for i in range(len(items)):
    assert items[i] == (i + 1) * 10
```

Không được dùng `range(len(items)+1)` rồi truy cập `items[i]` ở mọi lượt vì lượt cuối có `i=len(items)`, vượt giới hạn.

### 4.1. Tại sao khoảng nửa mở `[lo, hi)` hữu ích?

Với `0 ≤ lo ≤ hi ≤ n`:

- Đoạn chứa `hi - lo` phần tử.
- Đoạn rỗng khi `lo==hi`.
- Có thể chia tại `mid` thành `[lo,mid)` và `[mid,hi)` không trùng, không thiếu.
- Phù hợp trực tiếp với `items[lo:hi]` và nhiều thuật toán chia để trị.

Ví dụ:

```python
data = ["A", "B", "C", "D", "E"]
lo, mid, hi = 0, 2, len(data)

assert data[lo:mid] == ["A", "B"]
assert data[mid:hi] == ["C", "D", "E"]
assert data[lo:mid] + data[mid:hi] == data
```

### 4.2. Bảng những lỗi biên thường gặp

| Ý định | Cách viết đúng | Lỗi dễ mắc |
| --- | --- | --- |
| Duyệt n phần tử theo chỉ số | `range(n)` | `range(n+1)` |
| Duyệt các chỉ số từ a đến b, **có** b | `range(a,b+1)` nếu bước 1 | Dùng `range(a,b)` |
| Duyệt ngược các chỉ số n−1 đến 0 | `range(n-1,-1,-1)` | `range(n-1,0,-1)` bỏ chỉ số 0 |
| Duyệt đoạn `[lo,hi)` | `range(lo,hi)` | Dùng điều kiện `i<=hi` |
| Duyệt các số chẵn không âm nhỏ hơn n | `range(0,n,2)` | Không xét biên `n=0` hoặc n lẻ |

Điều kiện đúng nhất nên được xuất phát từ **đặc tả miền chỉ số**, không chỉ thử bằng vài dữ liệu có kích thước quen thuộc.

## 5. Trạng thái, bất biến và hậu điều kiện của vòng lặp

**Bất biến vòng lặp** (*loop invariant*) là tính chất phải đúng **trước khi bắt đầu mỗi lượt**, kể cả trước lượt đầu và khi thoát vòng theo điều kiện bình thường. Đây là công cụ để chứng minh thuật toán không bỏ sót dữ liệu hoặc cộng sai.

Ví dụ tính tổng `a[0]+...+a[n-1]`:

```python
def sum_items(a: list[int]) -> int:
    total = 0
    i = 0

    while i < len(a):
        total += a[i]
        i += 1

    return total


assert sum_items([]) == 0
assert sum_items([2, -1, 5]) == 6
```

### 5.1. Đặt bất biến

Với `n=len(a)` được giữ nguyên trong suốt vòng lặp:

```text
I(i,total):
    0 <= i <= n
    total = tổng các phần tử a[0], a[1], ..., a[i-1].
```

Khi `i=0`, tiền tố rỗng có tổng 0. Khi thực hiện một lượt, ta thêm đúng `a[i]` rồi tăng i; bất biến tiếp tục đúng cho tiền tố dài hơn.

### 5.2. Chứng minh ba bước

1. **Khởi tạo:** `i=0,total=0`, nên bất biến đúng.
2. **Duy trì:** nếu bất biến đúng và `i<n`, thao tác cộng `a[i]` rồi tăng i làm tổng đúng bằng tổng tiền tố dài `i+1`.
3. **Kết thúc:** điều kiện `i<n` sai, cùng `0≤i≤n` suy ra `i=n`. Bất biến cho `total=sum(a[0:n])`, đúng hậu điều kiện.

Đây là chứng minh **tính đúng bộ phận**. Để có **tính đúng hoàn toàn**, còn cần chứng minh vòng lặp dừng.

### 5.3. Một mệnh đề “đúng” nhưng quá yếu

“`total` luôn là số nguyên” có thể là bất biến hợp lệ khi mọi phần tử là số nguyên, nhưng **không đủ** để suy ra tổng cuối đúng. Bất biến phải liên kết được **trạng thái hiện tại với kết quả mong muốn**.

## 6. Chứng minh dừng bằng độ đo tiến triển

Một cách chứng minh vòng lặp dừng là chỉ ra **độ đo** (*variant/ranking function*) nhận giá trị trong tập không có chuỗi giảm vô hạn, và **giảm nghiêm ngặt sau mỗi lượt** khi vòng còn chạy.

Trong `sum_items`:

```text
V(i) = n - i.
```

Ở mỗi lượt có `i<n` nên `V(i)>0`; sau khi tăng i, V giảm đúng 1. Vì n không đổi, không có chuỗi giảm vô hạn trong số nguyên không âm. Vòng lặp dừng sau n lượt.

### 6.1. Các độ đo thường dùng

| Dạng vòng lặp | Độ đo phù hợp |
| --- | --- |
| `i` tăng đến n | `n - i` |
| `remaining` giảm về 0 | `remaining` |
| Khoảng `[lo,hi)` thu hẹp | `hi - lo` |
| Hai con trỏ tiến vào giữa | `right - left + 1` khi còn khoảng hợp lệ |
| Hàng công việc hữu hạn, không thêm công việc mới | Số phần tử chưa xử lý |
| Thuật toán xử lý từng đỉnh chưa thăm trong đồ thị hữu hạn | Số đỉnh chưa được đánh dấu |

Đối với vòng lặp có **nguồn dữ liệu bên ngoài liên tục phát sinh**, không phải lúc nào cũng có một độ đo hữu hạn. Khi đó hợp đồng phải nêu rõ **điều kiện dừng do bên ngoài**, `timeout`, tín hiệu hủy hoặc giới hạn công việc.

### 6.2. Sai lầm: cập nhật không tiến tới điều kiện dừng

```python
# Sai nếu muốn đếm lên tới 10:
# i = 0
# while i < 10:
#     i -= 1        # i càng nhỏ, điều kiện càng đúng.
```

Vòng lặp này không tự kết thúc trên số nguyên toán học. Kiểm thử với vài lượt đầu không thể biến một điều kiện sai thành đúng.

### 6.3. Tránh điều kiện dừng bằng so sánh số thực chính xác

```python
# Dễ gây lỗi do biểu diễn số thực:
# x = 0.0
# while x != 1.0:
#     x += 0.1
```

Các số thập phân như `0.1` không được biểu diễn chính xác bằng số thực nhị phân thông thường; chương trình có thể không bao giờ có `x==1.0`. Nếu muốn lặp đúng 10 lượt, hãy dùng **bộ đếm nguyên**:

```python
values = [i / 10 for i in range(11)]
assert len(values) == 11
assert values[0] == 0.0
assert values[-1] == 1.0
```

Nếu bài toán thật sự cần kiểm tra đạt ngưỡng số thực, hãy phát biểu sai số cho phép, chiều tiến triển và giới hạn số lượt phù hợp. Một ngưỡng `epsilon` **không thay** được bằng chứng tiến triển hoặc giới hạn tài nguyên.

## 7. Duyệt trực tiếp hay duyệt bằng chỉ số?

Với dữ liệu tuần tự, không nhất thiết phải truy cập từng phần tử bằng vị trí:

```python
scores = [70, 85, 90]

for score in scores:
    print(score)
```

Kiểu duyệt trực tiếp rõ ý định “xử lý từng giá trị” và phù hợp với **các iterable không hỗ trợ chỉ số**.

### 7.1. Dùng chỉ số khi cần vị trí

```python
scores = [70, 85, 90]
for i in range(len(scores)):
    print(i, scores[i])
```

Dùng `range(len(...))` hữu ích khi cần truy cập phần tử lân cận, đồng bộ với một mảng khác hoặc sửa phần tử tại vị trí cụ thể.

### 7.2. `enumerate` vừa có vị trí vừa có giá trị

```python
lessons = ["logic", "algorithms", "data-structures"]

numbered = list(enumerate(lessons, start=1))
assert numbered == [
    (1, "logic"),
    (2, "algorithms"),
    (3, "data-structures"),
]
```

`enumerate` tránh phải tự tăng một biến đếm:

```python
for order, lesson in enumerate(lessons, start=1):
    print(f"Bài {order}: {lesson}")
```

**Tham số `start=1` chỉ thay số thứ tự hiển thị**, không làm thay đổi chỉ số thật của danh sách trong bộ nhớ. Nếu cần truy cập `lessons[index]`, dùng start=0 hoặc chuyển đổi phù hợp.

### 7.3. Duyệt chuỗi và ký tự

```python
text = "A🙂B"
assert list(text) == ["A", "🙂", "B"]
assert len(text) == 3
```

Trong Python, một lượt trên `str` thường trả một **điểm mã Unicode** (*code point*), không bảo đảm tương ứng với một **ký tự hiển thị hoàn chỉnh** (*grapheme cluster*). Một dấu kết hợp hoặc chuỗi emoji phức hợp có thể gồm nhiều code point. Nếu yêu cầu đếm ký tự người dùng nhìn thấy, cần công cụ phân đoạn grapheme phù hợp, không chỉ `len(str)`.

## 8. Duyệt nhiều dãy bằng `zip` và xử lý độ dài không khớp

Giả sử có mã học viên và điểm tương ứng:

```python
ids = ["sv-01", "sv-02", "sv-03"]
scores = [8, 7, 9]

pairs = list(zip(ids, scores))
assert pairs == [
    ("sv-01", 8),
    ("sv-02", 7),
    ("sv-03", 9),
]
```

Theo mặc định, `zip` **dừng tại iterable ngắn nhất**:

```python
assert list(zip(["a", "b", "c"], [1, 2])) == [
    ("a", 1), ("b", 2)
]
```

Nếu dữ liệu **bắt buộc khớp số phần tử**, việc dừng âm thầm có thể che giấu lỗi. Với Python 3.10+:

```python
try:
    list(zip(["a", "b", "c"], [1, 2], strict=True))
except ValueError:
    pass  # Đúng như mong đợi: số phần tử không khớp.
else:
    raise AssertionError("Phải phát hiện độ dài không khớp")
```

`zip(strict=True)` sẽ phát hiện bất đồng độ dài **khi các iterator được tiêu thụ đủ để kiểm tra**. Nếu người gọi dừng sớm trước khi đi đến phần không khớp, ngoại lệ có thể chưa xuất hiện; vì vậy cần tiêu thụ kết quả theo hợp đồng khi muốn kiểm tra toàn bộ.

### 8.1. Duyệt song song không có nghĩa xử lý song song

`zip` ghép phần tử ở **cùng vị trí** của nhiều iterable theo lượt. Nó **không** chạy công việc đồng thời trên nhiều CPU hay nhiều luồng. Thuật ngữ “duyệt đồng thời hai mảng” trong bài toán nhập môn thường chỉ việc tiến hai iterator cùng nhịp, không phải **parallel execution**.

## 9. Các mẫu duyệt và tổng hợp dữ liệu

**Duyệt tích lũy** (*accumulation/fold/reduction*) cập nhật một trạng thái tóm tắt sau mỗi phần tử.

### 9.1. Đếm phần tử thỏa điều kiện

```python
def count_passed(scores: list[int], threshold: int) -> int:
    count = 0
    for score in scores:
        if score >= threshold:
            count += 1
    return count


assert count_passed([50, 70, 90, 45], 60) == 2
assert count_passed([], 60) == 0
```

Bất biến: sau khi xử lý k phần tử đầu, `count` bằng số phần tử của **tiền tố đó** có điểm ít nhất bằng ngưỡng.

### 9.2. Tính trung bình, xử lý danh sách rỗng

```python
def average(scores: list[float]) -> float | None:
    total = 0.0
    count = 0

    for score in scores:
        total += score
        count += 1

    if count == 0:
        return None
    return total / count


assert average([4.0, 6.0, 8.0]) == 6.0
assert average([]) is None
```

Không thể chia `0/0` khi mảng rỗng. Trả `None` là một **lựa chọn hợp đồng**; một API khác có thể chọn ném lỗi hoặc trả đối tượng kết quả có trạng thái thiếu dữ liệu.

### 9.3. Tìm giá trị lớn nhất

```python
def maximum(values: list[int]) -> int | None:
    if not values:
        return None

    best = values[0]
    for value in values[1:]:
        if value > best:
            best = value
    return best


assert maximum([-9, -2, -10]) == -2
assert maximum([]) is None
```

Chọn `best=0` sai trên mảng toàn số âm. Một bản thay thế không tạo lát cắt là duyệt `for value in values` sau khi đã lấy phần tử đầu bằng iterator; với `list`, lát cắt ở đây tạo bản sao tham chiếu các phần tử còn lại `O(n)`, dù thuật toán quét toàn mảng vẫn `O(n)` thời gian.

### 9.4. Độ phức tạp

Với n phần tử và mỗi phép kiểm tra/cập nhật mất `O(1)`:

- Đếm, tính tổng, lấy max: `O(n)` thời gian.
- Biến tích lũy như `count`, `total`, `best`: `O(1)` bộ nhớ phụ.
- Lưu cả danh sách kết quả mới có thể cần `O(n)` bộ nhớ.

Đừng mặc định mỗi phần tử luôn rẻ: duyệt n bản ghi rồi gọi **truy vấn mạng/DB** cho từng bản ghi sẽ có mô hình chi phí khác hoàn toàn.

## 10. Tìm kiếm tuyến tính và dừng sớm

Một phép tìm kiếm thường không cần duyệt hết nếu đã tìm thấy phần tử thỏa yêu cầu.

```python
def find_first(values: list[int], target: int) -> int | None:
    for index, value in enumerate(values):
        if value == target:
            return index
    return None


assert find_first([8, 3, 8, 2], 8) == 0
assert find_first([8, 3, 8, 2], 2) == 3
assert find_first([8, 3, 8, 2], 7) is None
assert find_first([], 3) is None
```

Hàm `return` kết thúc ngay **cả hàm**, không chỉ vòng lặp. Khi không tìm thấy, vòng lặp kết thúc tự nhiên và hàm trả `None`.

### 10.1. Trường hợp tốt nhất và xấu nhất

Nếu phần tử đầu khớp, chỉ cần một phép so sánh: **`Θ(1)`**. Nếu phần tử không có hoặc nằm cuối, phải quét n phần tử: **`Θ(n)`**. Do đó **thời gian trường hợp xấu nhất `Θ(n)`**, còn thời gian cụ thể tùy vị trí phần tử cần tìm.

### 10.2. Tìm mọi vị trí, không dừng sớm

```python
def find_all(values: list[int], target: int) -> list[int]:
    positions: list[int] = []
    for index, value in enumerate(values):
        if value == target:
            positions.append(index)
    return positions


assert find_all([8, 3, 8, 2], 8) == [0, 2]
```

Đổi từ “tìm vị trí đầu tiên” sang “tìm tất cả” làm thay đổi cả **hậu điều kiện**, **khả năng dừng sớm** và **chi phí bộ nhớ đầu ra**.

## 11. `break`, `continue`, `pass` và mệnh đề `else` của vòng lặp

Ba từ khóa có ý nghĩa khác nhau:

- `break`: thoát **vòng lặp gần nhất** ngay lập tức.
- `continue`: bỏ phần còn lại của **lượt hiện tại**, chuyển sang lượt kế tiếp.
- `pass`: câu lệnh không làm gì; **không** chuyển sang lượt tiếp theo hay thoát vòng.

### 11.1. Ví dụ `continue`

```python
values = [3, -1, 5, -4, 2]
total_positive = 0

for value in values:
    if value <= 0:
        continue
    total_positive += value

assert total_positive == 10
```

### 11.2. Ví dụ `break`

```python
events = ["ok", "ok", "error", "ok"]
processed = 0

for event in events:
    if event == "error":
        break
    processed += 1

assert processed == 2
```

### 11.3. `for...else` trong Python

`else` của `for` (và `while`) thực hiện khi vòng lặp **kết thúc bình thường**, không bị `break`. Nó **không** mang nghĩa “nếu điều kiện `if` ở vòng trên là sai”.

```python
def contains(values: list[int], target: int) -> bool:
    for value in values:
        if value == target:
            break
    else:
        return False   # Không có break.
    return True


assert contains([4, 5, 6], 5) is True
assert contains([4, 5, 6], 7) is False
assert contains([], 7) is False
```

`continue` tự nó **không ngăn `else`** chạy. Lệnh `return` làm kết thúc hàm, nên không tiếp tục tới `else`. Ngoại lệ không được xử lý cũng làm luồng điều khiển rời khỏi vòng và không thực hiện `else` của vòng theo cách bình thường.

### 11.4. `break` trong vòng lặp lồng nhau

```python
matrix = [[1, 2], [3, 4]]
for row in matrix:
    for value in row:
        if value == 2:
            break  # Chỉ thoát vòng for value, không thoát for row.
```

Nếu muốn thoát **toàn bộ** hai vòng sau khi tìm thấy, thường nên tách thành **hàm** và `return`, hoặc sử dụng một biến trạng thái với điều kiện điều khiển rõ ràng.

## 12. Duyệt ngược, sửa danh sách và nguy cơ bỏ sót

Một lỗi thường gặp là **xóa phần tử của danh sách ngay trong lúc duyệt tiến**:

```python
# Không nên làm:
# values = [1, 2, 2, 3]
# for value in values:
#     if value == 2:
#         values.remove(value)
#
# Danh sách co lại, các phần tử còn lại dịch chỉ số;
# iterator tiến có thể bỏ qua phần tử cần xử lý.
```

### 12.1. Cách an toàn: tạo danh sách kết quả mới

```python
values = [1, 2, 2, 3]
filtered = [value for value in values if value != 2]

assert values == [1, 2, 2, 3]
assert filtered == [1, 3]
```

Nếu được phép cấp phát danh sách mới, đây thường là cách dễ hiểu nhất. Chi phí thời gian `O(n)` và bộ nhớ đầu ra `O(n)` trong trường hợp giữ phần lớn phần tử.

### 12.2. Nếu phải xóa tại chỗ, duyệt chỉ số từ cuối về đầu

```python
values = [1, 2, 2, 3]

for i in range(len(values) - 1, -1, -1):
    if values[i] == 2:
        del values[i]

assert values == [1, 3]
```

Duyệt ngược tránh **bỏ sót chỉ số chưa xét** vì việc xóa ở vị trí i chỉ dịch chuyển các phần tử **bên phải i**, trong khi các vị trí nhỏ hơn i chưa được xét. Tuy nhiên, mỗi phép `del values[i]` ở giữa mảng có thể dời nhiều phần tử; nếu xóa nhiều lần, tổng thời gian có thể lên tới **`O(n²)`**.

### 12.3. Nén tại chỗ bằng hai chỉ số

Với danh sách cần lọc mà vẫn giữ thứ tự, một kỹ thuật hiệu quả hơn là dùng con trỏ **đọc** và **ghi**:

```python
def remove_all_in_place(values: list[int], banned: int) -> None:
    write = 0
    for read in range(len(values)):
        value = values[read]
        if value != banned:
            values[write] = value
            write += 1
    del values[write:]


data = [1, 2, 2, 3, 2, 4]
remove_all_in_place(data, 2)
assert data == [1, 3, 4]
```

**Bất biến:** sau khi xử lý `read` phần tử đầu, đoạn `values[0:write]` chứa đúng các phần tử **không bị loại** của tiền tố đã đọc, theo thứ tự ban đầu. Mỗi phần tử được đọc một lần, `del` chỉ xóa một **đuôi liên tiếp**, nên tổng thời gian là `O(n)` theo mô hình mảng động Python, bộ nhớ phụ `O(1)`.

Đây là ví dụ cho thấy hiểu **bất biến và chi phí thao tác** quan trọng hơn việc chỉ chọn “duyệt tiến” hay “duyệt ngược”.
## 13. Vòng lặp lồng nhau và duyệt dữ liệu nhiều chiều

Một vòng lặp bên trong vòng khác có thể duyệt **mọi cặp phần tử**, mọi ô ma trận hoặc mọi kết hợp lựa chọn. Cần phân biệt vòng trong chạy **bao nhiêu lần ở mỗi lượt vòng ngoài**.

### 13.1. Duyệt ma trận theo từng hàng

```python
matrix = [
    [1, 2, 3],
    [4, 5, 6],
]

total = 0
for row in matrix:
    for value in row:
        total += value

assert total == 21
```

Nếu ma trận có `r` hàng, mỗi hàng có `c` phần tử và phép cộng `O(1)`, tổng thời gian là **`Θ(r·c)`**. Với dữ liệu **không đều độ dài hàng** (*ragged matrix*), chi phí thực là `Θ(Σ len(row))`, chứ không nhất thiết `Θ(r·c)` với một c cố định.

### 13.2. Lấy cả vị trí hàng và cột

```python
positions: list[tuple[int, int, int]] = []

for row_index, row in enumerate(matrix):
    for col_index, value in enumerate(row):
        positions.append((row_index, col_index, value))

assert positions == [
    (0, 0, 1), (0, 1, 2), (0, 2, 3),
    (1, 0, 4), (1, 1, 5), (1, 2, 6),
]
```

Không nên truy cập `matrix[i][j]` với một giá trị `j` giả định chung cho mọi hàng nếu dữ liệu có thể không đều; dùng `enumerate(row)` duyệt đúng các ô tồn tại.

### 13.3. Độ phức tạp không luôn là n²

```python
n = 5
count = 0
for i in range(n):
    for j in range(i):
        count += 1

assert count == 10
```

Vòng trong chạy `0,1,...,n-1` lượt tùy i. Tổng số lượt là:

```text
0 + 1 + 2 + ... + (n-1)
= n(n-1)/2
= Θ(n²).
```

Nhưng nếu vòng trong chỉ chạy **3 lần cố định** cho mỗi i, tổng công việc lại là `Θ(n)`. **Không đếm số dấu `for` để kết luận độ phức tạp; hãy đếm tổng số lượt thực sự.**

### 13.4. Duyệt mọi cặp không trùng

```python
values = ["A", "B", "C", "D"]
pairs = []

for i in range(len(values)):
    for j in range(i + 1, len(values)):
        pairs.append((values[i], values[j]))

assert pairs == [
    ("A", "B"), ("A", "C"), ("A", "D"),
    ("B", "C"), ("B", "D"), ("C", "D"),
]
```

Với n phần tử, số cặp không thứ tự gồm hai vị trí khác nhau là `n(n-1)/2`. Nếu yêu cầu **liệt kê toàn bộ cặp**, riêng kích thước kết quả đã là `Θ(n²)` trong trường hợp tổng quát; không thể tối ưu thời gian liệt kê xuống `O(n)` mà vẫn in ra mọi cặp.

## 14. Hai con trỏ: nhiều bước nhưng tổng vẫn tuyến tính

Kỹ thuật **two pointers** duy trì hai vị trí trong một dãy rồi di chuyển chúng theo quy tắc phụ thuộc dữ liệu. Nhiều bài toán có thể tránh hai vòng lặp lồng nhau xét mọi cặp.

### 14.1. Ví dụ: tìm hai phần tử trong dãy đã sắp xếp có tổng bằng mục tiêu

**Tiền điều kiện:** dãy số nguyên được sắp theo thứ tự tăng không giảm. Cần tìm **hai vị trí khác nhau** có tổng bằng `target`.

```python
from collections.abc import Sequence


def two_sum_sorted(
    values: Sequence[int], target: int
) -> tuple[int, int] | None:
    left = 0
    right = len(values) - 1

    while left < right:
        current = values[left] + values[right]
        if current == target:
            return left, right
        if current < target:
            left += 1
        else:
            right -= 1

    return None


assert two_sum_sorted([1, 2, 4, 7, 11], 9) == (1, 3)
assert two_sum_sorted([1, 1], 2) == (0, 1)
assert two_sum_sorted([2], 4) is None
assert two_sum_sorted([], 0) is None
```

### 14.2. Vì sao được loại một đầu?

Với dãy đã sắp:

- Nếu `values[left]+values[right] < target`, thì ghép `values[left]` với bất kỳ vị trí nào **không vượt right** cũng cho tổng **không lớn hơn tổng hiện tại**. Vị trí left không thể thuộc một nghiệm nằm trong đoạn đang xét, nên có thể tăng left.
- Nếu tổng **lớn hơn target**, ghép `values[right]` với bất kỳ vị trí **không nhỏ hơn left** cũng cho tổng **không nhỏ hơn tổng hiện tại**. Vị trí right không thể thuộc một nghiệm còn lại, nên có thể giảm right.

Mỗi bước loại ít nhất một vị trí khỏi khoảng tìm kiếm, không bỏ sót cặp nghiệm còn có thể tồn tại. Khi `left ≥ right` thì không còn hai vị trí khác nhau.

### 14.3. Phân tích tiến triển

Độ đo:

```text
V = right - left
```

Khi vòng còn chạy `left<right` thì V dương. Mỗi lượt không trả kết quả làm tăng left **hoặc** giảm right, vì vậy V giảm ít nhất 1. Vòng lặp dừng sau nhiều nhất `n-1` lượt. **Thời gian `O(n)`, bộ nhớ phụ `O(1)`.**

**Lưu ý:** chứng minh loại bỏ dựa trên điều kiện **đã sắp xếp**. Nếu đầu vào chưa sắp, quy tắc dịch con trỏ có thể bỏ lỡ nghiệm; phải sắp xếp trước hoặc dùng cách tiếp cận khác.

## 15. Cửa sổ trượt: tái sử dụng kết quả của những đoạn liên tiếp

**Sliding window** dùng các ranh giới để quản lý một đoạn liên tục trong dãy. Thay vì tính lại tất cả phần tử của mọi đoạn, ta thường **loại phần rời cửa sổ** và **thêm phần mới đi vào**.

### 15.1. Cửa sổ cố định k phần tử

**Bài toán:** với mảng số nguyên và `1 ≤ k ≤ n`, tìm tổng lớn nhất của một đoạn liên tục dài đúng k, cùng vị trí bắt đầu sớm nhất nếu có nhiều đoạn bằng nhau.

```python
def max_window_sum(values: list[int], k: int) -> tuple[int, int]:
    if isinstance(k, bool) or not isinstance(k, int):
        raise ValueError("k phải là số nguyên")
    if not 1 <= k <= len(values):
        raise ValueError("k phải trong khoảng 1..len(values)")

    window_sum = sum(values[:k])
    best_sum = window_sum
    best_start = 0

    for right in range(k, len(values)):
        window_sum += values[right]
        window_sum -= values[right - k]

        start = right - k + 1
        if window_sum > best_sum:
            best_sum = window_sum
            best_start = start

    return best_sum, best_start


assert max_window_sum([2, 1, 5, 1, 3, 2], 3) == (9, 2)
assert max_window_sum([-5, -3, -8], 1) == (-3, 1)
assert max_window_sum([4, 4, 4], 2) == (8, 0)
```

Ở ví dụ đầu, các đoạn dài 3 có tổng lần lượt `8,7,9,6`, nên kết quả là tổng 9 bắt đầu ở vị trí 2.

**Bất biến:** trước mỗi lần so sánh với `best_sum`, `window_sum` là tổng **đúng k phần tử của cửa sổ hiện tại**. Để dịch cửa sổ sang phải một vị trí, ta thêm phần tử mới ở `right` và trừ phần tử vừa rời ở `right-k`.

Khởi tạo mất `O(k)`, sau đó duyệt `n-k` lượt với chi phí hằng số mỗi lượt. **Thời gian `O(n)`**, không cần `O(k)` bộ nhớ để lưu từng cửa sổ; phép cắt `values[:k]` trong Python tạo tạm danh sách `O(k)`. Nếu cần bộ nhớ phụ `O(1)` nghiêm ngặt, có thể tính tổng k phần tử bằng chỉ số mà không tạo lát cắt.

### 15.2. Cửa sổ biến độ dài và điều kiện đơn điệu

Một dạng khác là tìm **độ dài ngắn nhất** của đoạn có tổng ít nhất target. Với **các giá trị không âm** và `target > 0`, có thể mở rộng cửa sổ bằng con trỏ phải; khi đạt ngưỡng thì thu hẹp từ trái.

```python
def min_length_sum_at_least(
    values: list[int], target: int
) -> int | None:
    if isinstance(target, bool) or not isinstance(target, int) or target <= 0:
        raise ValueError("target phải là số nguyên dương")
    if any(
        isinstance(x, bool) or not isinstance(x, int) or x < 0
        for x in values
    ):
        raise ValueError("Các phần tử phải là số nguyên không âm")

    left = 0
    current_sum = 0
    best: int | None = None

    for right, value in enumerate(values):
        current_sum += value

        while current_sum >= target:
            length = right - left + 1
            if best is None or length < best:
                best = length

            current_sum -= values[left]
            left += 1

    return best


assert min_length_sum_at_least([2, 1, 5, 2, 3, 2], 7) == 2
assert min_length_sum_at_least([1, 1, 1], 5) is None
assert min_length_sum_at_least([], 1) is None
```

### 15.3. Vì sao vòng `while` bên trong không làm thành `O(n²)`?

Con trỏ `right` đi qua n phần tử đúng một lần. Con trỏ `left` **chỉ tăng**, không bao giờ lùi và tăng nhiều nhất n lần trong **toàn bộ thuật toán**. Vì vậy, mặc dù có `while` lồng bên trong `for`, tổng số vòng của `while` là `O(n)`, không phải n lượt cho mỗi right. **Tổng thời gian `O(n)`, bộ nhớ phụ `O(1)`**, chưa tính cấu trúc đầu vào.

Phân tích này gọi là **phân tích khấu hao**: đếm tổng số lần một con trỏ được di chuyển trong toàn bộ quá trình thay vì nhân số vòng tối đa ở từng vị trí.

**Giả định số không âm là thiết yếu.** Với số âm, mở rộng cửa sổ có thể làm tổng giảm, thu hẹp có thể làm tổng tăng; logic một chiều trên không còn bảo đảm tìm lời giải đúng. Cần thuật toán khác hoặc tiền điều kiện mạnh hơn.

## 16. Iterator, generator và dữ liệu được tạo khi cần

Một **iterable** là đối tượng có thể cung cấp iterator. Một **iterator** ghi nhớ vị trí duyệt và trả phần tử tiếp theo khi được yêu cầu; khi hết, nó phát `StopIteration` theo giao thức Python.

```python
items = [10, 20]
iterator = iter(items)

assert next(iterator) == 10
assert next(iterator) == 20
assert next(iterator, "END") == "END"
```

`for` sử dụng giao thức iterator và tự xử lý việc hết phần tử. Khi lấy lại cùng iterator **đã cạn**, không thể kỳ vọng nó tự quay về đầu:

```python
it = iter([2, 4, 6])
assert list(it) == [2, 4, 6]
assert list(it) == []
```

### 16.1. Generator chỉ tạo phần tử khi được yêu cầu

```python
def passing_scores(scores: list[int], threshold: int):
    for score in scores:
        if score >= threshold:
            yield score


it = passing_scores([55, 90, 70, 40], 60)
assert next(it) == 90
assert list(it) == [70]  # Phần tử 90 đã tiêu thụ.
```

Generator tránh tạo toàn bộ danh sách kết quả nếu người gọi chỉ cần vài phần tử đầu. Nhưng nếu người gọi lập tức `list(generator)`, toàn bộ kết quả vẫn được lưu và tốn bộ nhớ theo kích thước đầu ra.

### 16.2. Generator vô hạn

```python
def natural_numbers():
    n = 0
    while True:
        yield n
        n += 1


numbers = natural_numbers()
assert [next(numbers) for _ in range(4)] == [0, 1, 2, 3]
```

Generator `natural_numbers` **không có điểm kết thúc nội tại**. Không gọi `list(natural_numbers())`: chương trình sẽ cố tiếp tục thu thập dữ liệu vô hạn cho đến khi bị ngắt hoặc hết tài nguyên. Hãy đặt **giới hạn tiêu thụ** bằng số lượng, thời gian, tín hiệu hoặc một điều kiện rõ ràng.

## 17. Đọc file và duyệt luồng dữ liệu

Một file có thể được duyệt từng dòng thay vì đọc toàn bộ nội dung vào bộ nhớ:

```python
from io import StringIO

stream = StringIO("cs-01\nlogic-01\n")
lessons = []

for line in stream:
    lessons.append(line.rstrip("\n"))

assert lessons == ["cs-01", "logic-01"]
```

Trong chương trình đọc file thực, nên dùng `with open(...) as f` để tài nguyên được đóng khi rời phạm vi; lưu ý trong thực tế cần chọn encoding, cách xử lý dòng lỗi, giới hạn kích thước và dữ liệu không tin cậy.

### 17.1. Đọc đến dấu kết thúc (*sentinel*)

Một số API đọc có quy ước “trả chuỗi rỗng khi hết dữ liệu”. Với `readline` của đối tượng file văn bản:

```python
from io import StringIO

stream = StringIO("first\nsecond\n")
lines = []

while True:
    line = stream.readline()
    if line == "":
        break
    lines.append(line.rstrip("\n"))

assert lines == ["first", "second"]
```

Python còn cho phép `iter(callable, sentinel)`: gọi callable nhiều lần cho tới khi kết quả **bằng sentinel**.

```python
stream = StringIO("A\nB\n")
lines = [line.rstrip("\n") for line in iter(stream.readline, "")]
assert lines == ["A", "B"]
```

Chọn sentinel phải dựa trên **hợp đồng API**. Nếu `None` hoặc `""` cũng là một giá trị dữ liệu hợp lệ thì không được nhầm nó với dấu kết thúc; có thể cần một trạng thái riêng hoặc một đối tượng sentinel độc nhất.

### 17.2. Streaming không đồng nghĩa bộ nhớ luôn hằng số

Đọc từng dòng giúp tránh giữ **toàn bộ file đầu vào**, nhưng nếu lập tức `append` mọi dòng vào `lines`, bộ nhớ kết quả vẫn tăng theo số dòng.

Nếu chỉ cần đếm:

```python
stream = StringIO("A\nB\nC\n")
count = 0
for _line in stream:
    count += 1

assert count == 3
```

Trường hợp này dùng **`O(1)` bộ nhớ phụ** cho biến đếm ngoài bộ đệm I/O. Sự khác nhau nằm ở **đầu ra và dữ liệu phải giữ**, không phải chỉ ở việc đã dùng `for` hay `while`.

## 18. Duyệt từ điển, tập hợp và sửa dữ liệu khi đang duyệt

Trong Python, một dict được duyệt trực tiếp theo **khóa**; với các phiên bản Python hiện đại, thứ tự duyệt dict phản ánh **thứ tự chèn khóa**. `items()` trả từng cặp khóa/giá trị.

```python
progress = {
    "cs-01": "done",
    "logic-01": "pending",
}

for lesson_id, status in progress.items():
    print(lesson_id, status)
```

### 18.1. Duyệt dict theo ý định

| Cách duyệt | Kết quả mỗi lượt |
| --- | --- |
| `for key in mapping` | Khóa |
| `for key in mapping.keys()` | Khóa |
| `for value in mapping.values()` | Giá trị |
| `for key, value in mapping.items()` | Cặp khóa/giá trị |

Nếu chỉ cần giá trị, không nên phải tra cứu lại bằng khóa mỗi lượt. Nếu cần khóa và giá trị, `items()` trực tiếp thể hiện ý định.

### 18.2. Không thay đổi kích thước dict khi duyệt trực tiếp

```python
# Không nên làm:
# for key in progress:
#     if progress[key] == "pending":
#         del progress[key]
#
# Python có thể báo RuntimeError vì kích thước dict
# thay đổi trong lúc đang duyệt.
```

Một giải pháp là **duyệt bản sao danh sách khóa**:

```python
progress = {
    "cs-01": "done",
    "logic-01": "pending",
    "db-01": "pending",
}

for key in list(progress):
    if progress[key] == "pending":
        del progress[key]

assert progress == {"cs-01": "done"}
```

`list(progress)` tạo bản sao `O(n)` các khóa, tách tập khóa sẽ duyệt khỏi sự thay đổi kích thước dict. Trong một số bài toán, cách rõ hơn là **tạo dict mới** bằng comprehension:

```python
progress = {"cs-01": "done", "logic-01": "pending"}
kept = {key: status for key, status in progress.items()
        if status != "pending"}
assert kept == {"cs-01": "done"}
```

### 18.3. Tập hợp không có thứ tự duyệt mang ý nghĩa nghiệp vụ

```python
completed = {"cs-01", "db-01", "logic-01"}
assert set(completed) == completed
```

Không nên dùng thứ tự duyệt `set` để xác định “bài nào hoàn thành trước”. Tập hợp mô tả **tính thuộc tập**, không phải thứ tự sự kiện. Nếu cần kết quả hiển thị ổn định, có thể duyệt `sorted(completed)` và chấp nhận chi phí sắp xếp; nếu cần thứ tự lịch sử, phải lưu nó trong cấu trúc phù hợp ngay từ đầu.

## 19. Vòng lặp điều khiển trạng thái và sentinel

Đôi khi một `while` được dùng để điều khiển **máy trạng thái** (*state machine*) nhỏ:

```text
CHƯA_SẴN_SÀNG -> ĐANG_CHẠY -> HOÀN_TẤT
                  |
                  +----------> THẤT_BẠI
```

Điểm cần làm rõ:

- Có thể chuyển từ trạng thái nào sang trạng thái nào?
- Trạng thái nào là **kết thúc**?
- Một lượt làm gì nếu **không có chuyển trạng thái**?
- Có cần timeout, giới hạn thử hoặc tín hiệu hủy không?

### 19.1. Ví dụ xử lý tối đa k lần thử

```python
from collections.abc import Callable


def try_up_to(check: Callable[[], bool], max_attempts: int) -> bool:
    if (
        isinstance(max_attempts, bool)
        or not isinstance(max_attempts, int)
        or max_attempts < 0
    ):
        raise ValueError("max_attempts phải là số nguyên không âm")

    attempt = 0
    while attempt < max_attempts:
        attempt += 1
        if check():
            return True
    return False


calls = 0

def succeed_on_third() -> bool:
    global calls
    calls += 1
    return calls >= 3


assert try_up_to(succeed_on_third, 5) is True
assert calls == 3
assert try_up_to(lambda: True, 0) is False
```

`max_attempts - attempt` giảm một đơn vị qua mỗi lượt, nên có **giới hạn số lần gọi `check`**. Nhưng nếu **một lần gọi `check()` tự bị treo**, giới hạn số lượt không tự tạo timeout cho lần gọi đó. Cần timeout ở **tầng thao tác I/O** hoặc cơ chế hủy phù hợp.

### 19.2. Cẩn thận với thử lại không giới hạn

```python
# Nguy hiểm khi lời gọi có thể luôn thất bại:
# while not send_request():
#     pass
```

Vòng lặp như vậy có thể **busy-wait** và tiêu thụ CPU, tạo hàng loạt yêu cầu mạng hoặc không bao giờ thoát. Khi retry, thường cần:

- Giới hạn tổng số lần thử hoặc deadline.
- Phân biệt lỗi **có thể thử lại** với lỗi **không nên thử lại**.
- Khoảng chờ và **backoff** hợp lý.
- Kiểm soát **idempotency** nếu thao tác có tác động bên ngoài.
- Xử lý tín hiệu hủy và ghi nhận lỗi cuối cùng.

## 20. Duyệt dữ liệu phân trang qua API

Nhiều API không trả toàn bộ dữ liệu trong một lần, mà cung cấp các **trang** và **con trỏ trang tiếp theo** (*cursor*). Vòng lặp cần xử lý từng trang cho đến khi API thông báo hết dữ liệu.

Ví dụ mô hình:

```text
GET trang đầu  -> items [A,B], next="page-2"
GET page-2     -> items [C],   next="page-3"
GET page-3     -> items [],    next=None
Hết dữ liệu.
```

Không nên dựa vào giả định “trang rỗng nghĩa là kết thúc” nếu API có hợp đồng khác; có API trả một trang rỗng nhưng vẫn cấp cursor hợp lệ để tiếp tục. Tương tự, không được coi việc lặp lại cùng cursor là tiến triển.

### 20.1. Bộ duyệt có giới hạn trang và phát hiện cursor lặp

```python
from collections.abc import Callable


def collect_pages(
    fetch_page: Callable[[str | None], tuple[list[str], str | None]],
    max_pages: int = 100,
) -> list[str]:
    """Minh họa phân trang; không tự thực hiện truy cập mạng."""
    if (
        isinstance(max_pages, bool)
        or not isinstance(max_pages, int)
        or max_pages <= 0
    ):
        raise ValueError("max_pages phải là số nguyên dương")

    results: list[str] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()

    for _ in range(max_pages):
        items, next_cursor = fetch_page(cursor)
        results.extend(items)

        if next_cursor is None:
            return results

        if next_cursor == cursor or next_cursor in seen_cursors:
            raise RuntimeError("Cursor phân trang bị lặp")

        seen_cursors.add(next_cursor)
        cursor = next_cursor

    raise RuntimeError("Vượt giới hạn số trang được phép duyệt")


pages: dict[str | None, tuple[list[str], str | None]] = {
    None: (["A", "B"], "page-2"),
    "page-2": (["C"], "page-3"),
    "page-3": ([], None),
}

def mock_fetch(cursor: str | None) -> tuple[list[str], str | None]:
    return pages[cursor]


assert collect_pages(mock_fetch) == ["A", "B", "C"]
```

### 20.2. Trạng thái và điều kiện dừng

Trạng thái gồm `cursor`, tập cursor đã thấy, số trang đã duyệt và phần dữ liệu tích lũy. Có ba cách kết thúc:

1. **Thành công:** `next_cursor is None` theo hợp đồng API.
2. **Lỗi cấu trúc:** cursor lặp lại; không có dấu hiệu tiến triển đúng.
3. **Giới hạn an toàn:** đã dùng hết `max_pages` mà chưa có dấu kết thúc.

Giới hạn trang bảo đảm **không lặp vô hạn ở cấp vòng lặp**, nhưng không bảo đảm từng lần `fetch_page` có thể hoàn thành: lời gọi I/O vẫn cần **timeout**. Cũng cần kiểm tra quy tắc cursor của API thật: nếu cursor có thể hợp pháp lặp lại, phải chọn độ đo tiến triển hoặc cơ chế phát hiện bế tắc khác.

### 20.3. Tính nhất quán dữ liệu khi phân trang

Nếu bản ghi được thêm/xóa giữa các trang, có thể gặp dữ liệu bị lặp, bị bỏ qua hoặc thấy nhiều phiên bản không nhất quán. Việc sử dụng iterator đúng **không tự giải quyết** vấn đề này.

Khi nghiệp vụ cần một tập dữ liệu nhất quán, có thể cần **snapshot**, phiên bản dữ liệu, phân trang theo khóa với quy tắc rõ ràng hoặc transaction phù hợp. Còn nếu chỉ cần hiển thị dữ liệu gần đúng theo thời gian thực, hợp đồng có thể cho phép thay đổi trong lúc duyệt.

## 21. Vòng lặp, hủy công việc và hệ thống xử lý sự kiện

Một server hoặc consumer sự kiện có thể có vòng lặp được thiết kế để **chạy liên tục**:

```text
while service_is_running:
    nhận sự kiện hoặc chờ có công việc
    xử lý một đơn vị công việc
    xác nhận / cập nhật trạng thái
```

Đây không nhất thiết là “lỗi vòng lặp vô hạn”. Nếu đặc tả nói dịch vụ chạy cho tới khi được yêu cầu dừng, điều kiện kết thúc là **tín hiệu bên ngoài**.

### 21.1. Dừng có kiểm soát

Một chương trình xử lý công việc thực tế cần xác định:

1. **Dừng nhận việc mới** khi có yêu cầu tắt.
2. **Hoàn tất hoặc hủy** những công việc đang xử lý theo chính sách.
3. **Xác nhận công việc** sau khi đạt kết quả hợp lệ.
4. **Giải phóng tài nguyên** như kết nối, tệp, khóa.
5. **Không ghi nhận thành công giả** nếu một thao tác thực sự thất bại.

Ví dụ, một consumer đọc từ queue nhưng không có cơ chế dừng có thể bị chặn mãi ở thao tác đợi dữ liệu. Có thể dùng timeout, sentinel, tín hiệu hủy hoặc API đóng hàng đợi, tùy thư viện và môi trường.

### 21.2. Vòng lặp bất đồng bộ

Trong Python `asyncio`, việc chờ I/O thường dùng `await`:

```python
# Phác thảo, giả sử async_queue và handle đã được định nghĩa.
# async def consume(async_queue):
#     while True:
#         item = await async_queue.get()
#         try:
#             await handle(item)
#         finally:
#             async_queue.task_done()
```

Đây **chưa phải consumer sản xuất hoàn chỉnh**: nếu `handle` thất bại cần quyết định retry, báo lỗi hay đẩy vào hàng chết (*dead-letter queue*); nếu coroutine bị hủy cũng cần xử lý phù hợp. `asyncio.Queue` dùng để phối hợp coroutine trong event loop, không tự là message broker bền vững.

### 21.3. Tải hệ thống và vòng lặp bận

Một vòng `while True` kiểm tra điều kiện rất nhanh nhưng không chờ có thể chiếm CPU đáng kể. Với sự kiện ngoài, ưu tiên cơ chế **blocking wait/await**, tín hiệu hoặc bộ lập lịch phù hợp thay vì liên tục hỏi “đã có dữ liệu chưa?”.

Nếu tốc độ sự kiện đến vượt tốc độ xử lý, cần có chính sách **backpressure**, giới hạn queue, từ chối hoặc phân bổ thêm tài nguyên. Cú pháp vòng lặp không tự giải quyết sự quá tải.

## 22. Vòng lặp và đệ quy: hai cách diễn tả lặp lại

Một số bài toán có thể được viết bằng vòng lặp hoặc đệ quy. Chẳng hạn tính tổng từ 1 tới n:

```python
def sum_iterative(n: int) -> int:
    total = 0
    for value in range(1, n + 1):
        total += value
    return total


def sum_recursive(n: int) -> int:
    if n == 0:
        return 0
    return n + sum_recursive(n - 1)


assert sum_iterative(5) == 15
assert sum_recursive(5) == 15
```

**Tiền điều kiện:** n là số nguyên không âm; mã minh họa không tự kiểm tra. Trong mô hình số học đơn vị chi phí:

- Cả hai thực hiện `Θ(n)` bước cơ bản.
- Bản dùng `for` cần `Θ(1)` bộ nhớ phụ cho biến tích lũy.
- Bản đệ quy trực tiếp dùng `Θ(n)` khung gọi trong runtime không tối ưu hóa lời gọi đuôi.

Python có giới hạn độ sâu đệ quy, nên phiên bản đệ quy trực tiếp có thể gặp `RecursionError` cho n lớn; vòng lặp thường thích hợp hơn với tác vụ tuyến tính đơn giản.

### 22.1. Không phải mọi đệ quy đều nên đổi thành một vòng `for`

Đệ quy trên cây, thuật toán chia để trị và duyệt trạng thái có thể có **nhiều nhánh con**. Để mô phỏng bằng vòng lặp, đôi khi cần **stack hoặc queue tường minh** để giữ những bài toán chưa xử lý.

Vì vậy, việc “đổi đệ quy sang vòng lặp” có thể giảm ngăn xếp lời gọi của runtime nhưng **không xóa nhu cầu lưu trạng thái** của thuật toán.

## 23. Phân tích thời gian và bộ nhớ của các kiểu duyệt

Để phân tích đúng, trước hết xác định `n` là số phần tử đầu vào, `m` là chiều khác (nếu có), và giả định mỗi phép so sánh/cập nhật dữ liệu có chi phí hằng số.

| Kiểu duyệt | Thời gian thường gặp | Bộ nhớ phụ nếu không lưu đầu ra |
| --- | --- | --- |
| Duyệt lần lượt n phần tử | `Θ(n)` | `O(1)` |
| Tìm tuyến tính, dừng ngay khi thấy | Tốt nhất `Θ(1)`, xấu nhất `Θ(n)` | `O(1)` |
| Hai vòng độc lập, mỗi vòng n lượt | `Θ(n)` | `O(1)` |
| Hai vòng lồng, mỗi vòng n lượt | `Θ(n²)` | `O(1)` |
| Duyệt ma trận r × c | `Θ(rc)` | `O(1)` |
| Duyệt một dãy đã sắp bằng hai con trỏ tiến đơn điệu | `O(n)` | `O(1)` |
| Cửa sổ trượt với mỗi biên chỉ tiến | `O(n)` | `O(1)` với thiết kế không tạo lát cắt |
| Lọc vào danh sách mới | `O(n)` | `O(n)` cho kết quả |
| Sắp xếp rồi duyệt | Thường `O(n log n)` với thuật toán sắp xếp phù hợp | Phụ thuộc thuật toán sắp |
| Duyệt iterator vô hạn không có giới hạn | Không có thời gian kết thúc hữu hạn | Có thể `O(1)` hoặc tăng tùy trạng thái |

**Bộ nhớ của kết quả** phải được tính nếu chương trình cần giữ toàn bộ kết quả. Một generator chỉ tạo từng phần tử theo yêu cầu có thể tiết kiệm bộ nhớ, nhưng chuyển nó thành list lớn lại tiêu tốn bộ nhớ tương ứng.

### 23.1. Chi phí I/O lớn hơn chi phí cú pháp

Xét:

```python
# Phác thảo:
# for learner in learners:
#     score = db.query_score(learner.id)
#     report.append(score)
```

Dù chỉ có một `for`, chương trình có thể phát sinh **n truy vấn DB**, mỗi truy vấn có độ trễ đáng kể. Với khối lượng lớn, có thể nên **batch**, dùng phép nối (*join*) hoặc phép tổng hợp trong DB. Phân tích hiệu năng phải tính **công việc mỗi lượt**, không chỉ số lượt.

### 23.2. Cẩn thận với phép nối chuỗi/lặp tạo bản sao

```python
# Không nên chọn cách này cho dữ liệu văn bản lớn:
# text = ""
# for part in parts:
#     text = text + part
```

Nếu mỗi bước tạo chuỗi mới và sao chép toàn bộ tiền tố, chi phí có thể tăng theo tổng độ dài tiền tố và dẫn đến bậc hai với nhiều đoạn nhỏ. Cách thông thường là thu thập các phần rồi dùng `"".join(parts)` khi cần tạo kết quả.

## 24. Kiểm thử vòng lặp bằng biên, bất biến và mô hình tham chiếu

**Kiểm thử** là cách phát hiện sai sót trên những đầu vào cụ thể; nó không thay thế chứng minh tổng quát, nhưng rất hữu ích để xác nhận mã đúng với hợp đồng.

### 24.1. Các loại ca kiểm thử bắt buộc cân nhắc

| Ca thử | Mục đích |
| --- | --- |
| Không phần tử | Không truy cập `a[0]` sai; hàm xử lý đầu vào rỗng theo hợp đồng |
| Một phần tử | Phát hiện sai lệch `<` và `<=` ở ranh giới |
| Phần tử lặp lại | Kiểm tra điều kiện tìm **đầu tiên**, **tất cả**, hay lọc trùng |
| Mọi phần tử không đạt điều kiện | Kiểm tra đường thoát tự nhiên, `for...else` hoặc trả `None` |
| Đáp án ở đầu/cuối | Kiểm tra dừng sớm và phần tử cuối không bị bỏ |
| Toàn số âm, toàn số 0 | Phát hiện khởi tạo tổng/max sai |
| Đầu vào rất dài | Kiểm tra hiệu năng, bộ nhớ và tiến triển |
| Điều kiện dừng không thể đạt | Kiểm tra giới hạn lượt, timeout và hủy |
| Dữ liệu thay đổi khi duyệt | Phát hiện aliasing, bỏ sót, lệch chỉ số |
| Iterator chỉ dùng một lần | Phát hiện việc vô tình duyệt lại sau khi đã cạn |

### 24.2. Kiểm thử theo thuộc tính (*property-based thinking*)

Với hàm `remove_all_in_place`, không chỉ so sánh một đầu ra cụ thể; có thể kiểm tra:

```python
cases = [
    [],
    [2],
    [1, 2, 2, 3],
    [2, 2, 2],
    [-1, 0, 2, 4, 2],
]

for case in cases:
    actual = case.copy()
    remove_all_in_place(actual, 2)

    expected = [value for value in case if value != 2]
    assert actual == expected
    assert 2 not in actual
```

`expected` là một **mô hình tham chiếu đơn giản** để đối chiếu với cách làm tại chỗ. Hai cách cho cùng kết quả trên nhiều dữ liệu thử làm tăng độ tin cậy, nhưng chưa chứng minh mọi đầu vào đều đúng; bất biến ở mục 12.3 mới giải thích vì sao cách làm bảo toàn thứ tự.

### 24.3. Kiểm tra tính dừng

Với vòng lặp dựa vào chỉ số, có thể viết assertions trong giai đoạn phát triển:

```python
def count_down(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    turns = 0
    remaining = n
    while remaining > 0:
        old = remaining
        remaining -= 1
        assert 0 <= remaining < old
        turns += 1

    return turns


assert count_down(0) == 0
assert count_down(4) == 4
```

Assertions giúp bộc lộ vi phạm khi chương trình chạy, nhưng **không nên dùng assertion có thể bị tắt** làm cơ chế duy nhất kiểm tra đầu vào không tin cậy. Kiểm tra hợp đồng ở ranh giới API nên được thực hiện bằng xử lý lỗi phù hợp.

## 25. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| `range(n+1)` rồi truy cập `a[i]` | Truy cập quá chỉ số cuối | Nhớ `[0,n)` |
| Quên cập nhật biến điều khiển `while` | Có thể lặp vô hạn | Xác định độ đo giảm |
| So sánh số thực bằng `==` để dừng | Dễ không đạt chính xác ngưỡng | Dùng bộ đếm, so sánh ngưỡng và giới hạn |
| Dùng `for` trên iterator vô hạn rồi mong hết | Chương trình không tự kết thúc | Đặt giới hạn tiêu thụ |
| Gộp `break` với `continue` | Bỏ toàn bộ vòng thay vì bỏ một lượt, hoặc ngược lại | Nêu rõ luồng điều khiển |
| Hiểu `for...else` là “else của if” | Dự đoán sai nhánh xử lý | `else` chạy khi không có `break` |
| Xóa phần tử khi đang duyệt tiến list | Có thể bỏ qua phần tử hoặc sai vị trí | Tạo kết quả mới, duyệt ngược hoặc nén hai chỉ số |
| Thêm/xóa khóa dict trong lúc duyệt | Có thể phát sinh lỗi hoặc duyệt không ổn định | Duyệt snapshot khóa hoặc tạo dict mới |
| Giả định set có thứ tự | Hiển thị hoặc xử lý nghiệp vụ không ổn định | Dùng list/tuple hoặc sắp xếp |
| `zip` dừng ở dãy ngắn nhất mà không kiểm tra | Âm thầm bỏ dữ liệu của dãy dài | `zip(strict=True)` khi cần hợp đồng khớp |
| Dùng hai vòng lồng là mặc định `O(n²)` | Đánh giá sai thuật toán có con trỏ tiến đơn điệu | Đếm tổng số lần cập nhật |
| Dùng two pointers trên dữ liệu chưa sắp | Có thể bỏ sót nghiệm | Kiểm tra tiền điều kiện hoặc đổi thuật toán |
| Dùng cửa sổ biến đổi trên số âm mà không xét lại | Sai lập luận đơn điệu | Nêu tiền điều kiện hoặc dùng thuật toán khác |
| Duyệt phân trang nhưng cursor không tiến | Lặp trang vô hạn | Phát hiện lặp, giới hạn lượt |
| Thêm `timeout` cho vòng ngoài nhưng thao tác I/O treo | Deadline không kiểm soát được từng lần gọi | Đặt timeout cho thao tác chặn |
| Dùng n truy vấn DB cho n phần tử mà bỏ qua chi phí | Chậm dù code chỉ có một vòng `for` | Batch/aggregate, phân tích I/O |
| Chỉ kiểm tra kết quả, không kiểm tra đầu vào bị sửa | Lỗi tác động phụ hoặc aliasing | Thử cả bất biến trạng thái |

## 26. Bài tập thực hành có đáp án

### Bài 1 — Biên của `range`

**Đề:** Cho `values=[10,20,30,40]`. Hãy viết vòng lặp in ra chỉ số `0,1,2,3` và giá trị tương ứng. Giải thích vì sao `range(len(values)+1)` sai khi truy cập mảng.

**Đáp án:**

```python
values = [10, 20, 30, 40]
for i in range(len(values)):
    print(i, values[i])
```

`len(values)=4`, nên chỉ số hợp lệ là `0..3`. `range(5)` còn sinh chỉ số 4, gây `IndexError` khi đọc `values[4]`.

### Bài 2 — Bất biến tính tổng

**Đề:** Với `a=[3,5,7]`, một vòng `while` dùng `i=0,total=0`, mỗi lượt cộng `a[i]` rồi tăng i. Hãy viết bất biến.

**Đáp án:** Trước mỗi lượt, `0≤i≤len(a)` và `total` bằng tổng của `a[0:i]`. Ở cơ sở i=0, tổng bằng 0. Mỗi lượt thêm đúng phần tử i, nên bất biến được duy trì. Khi i=len(a), total=15.

### Bài 3 — Chứng minh dừng

**Đề:** Xét `while remaining > 0: remaining -= 2` với remaining ban đầu là số nguyên không âm. Có dừng không? Độ đo nào phù hợp?

**Đáp án:** Có, vì remaining giảm 2 mỗi lượt khi điều kiện đúng, cuối cùng nhỏ hơn hoặc bằng 0. Một độ đo phù hợp khi vòng còn chạy là `max(remaining,0)` hoặc số lượt còn lại `ceil(remaining/2)`. Không được mặc định trạng thái cuối luôn bằng 0: nếu remaining ban đầu lẻ, cuối cùng có thể là −1.

### Bài 4 — `continue` và `break`

**Đề:** Với `[1,2,3,4,5]`, chỉ cộng các số lẻ và dừng trước khi xét bất kỳ số nào lớn hơn 4. Kết quả là gì?

**Đáp án tham khảo:**

```python
total = 0
for x in [1, 2, 3, 4, 5]:
    if x > 4:
        break
    if x % 2 == 0:
        continue
    total += x

assert total == 4  # 1 + 3
```

### Bài 5 — Duyệt ngược

**Đề:** Viết `range` sinh các chỉ số `4,3,2,1,0`.

**Đáp án:** `range(4,-1,-1)`. Giá trị stop `-1` bị loại nên 0 vẫn được sinh.

### Bài 6 — `enumerate` và vị trí

**Đề:** Với `lessons=["A","B","C"]`, lập danh sách `[(1,"A"),(2,"B"),(3,"C")]` mà không tự tăng biến đếm.

**Đáp án:** `list(enumerate(lessons,start=1))`. `start=1` thay số thứ tự hiển thị, không thay chỉ số gốc.

### Bài 7 — Dữ liệu không khớp khi `zip`

**Đề:** Hai mảng mã và điểm có số phần tử khác nhau. Vì sao `zip(ids,scores)` mặc định có thể che giấu lỗi dữ liệu? Nên dùng gì với Python 3.10+?

**Đáp án:** `zip` dừng khi iterable ngắn nhất cạn; phần dư ở mảng dài không được ghép. Dùng `zip(ids,scores,strict=True)` và **tiêu thụ đủ iterator** để phát hiện `ValueError` nếu không khớp.

### Bài 8 — Tìm kiếm tuyến tính

**Đề:** Viết hàm trả **vị trí cuối cùng** có giá trị bằng target, hoặc `None` nếu không có.

**Đáp án tham khảo:**

```python
def find_last(values: list[int], target: int) -> int | None:
    for i in range(len(values) - 1, -1, -1):
        if values[i] == target:
            return i
    return None


assert find_last([5, 1, 5, 2], 5) == 2
assert find_last([], 5) is None
```

Trường hợp xấu nhất vẫn `O(n)`, bộ nhớ phụ `O(1)`.

### Bài 9 — Hai con trỏ

**Đề:** Với dãy đã sắp `[1,2,4,7,11]` và target=9, mô phỏng con trỏ trái/phải cho đến khi tìm nghiệm.

**Đáp án:** Bắt đầu `left=0,right=4`: `1+11=12>9` nên giảm right xuống 3. Tiếp theo `1+7=8<9` nên tăng left lên 1. `2+7=9`, trả vị trí `(1,3)`. Cả hai con trỏ chỉ đi một chiều nên thời gian `O(n)`.

### Bài 10 — Cửa sổ cố định

**Đề:** Với `[2,1,5,1,3,2]` và k=3, các tổng cửa sổ là gì? Vì sao không cần cộng lại ba số mỗi lần?

**Đáp án:** Các tổng là `8,7,9,6`. Khi dịch một vị trí, lấy tổng cũ **trừ phần tử rời** và **cộng phần tử mới**; do đó tính mỗi cửa sổ mới chỉ cần `O(1)` phép toán, tổng `O(n)`.

### Bài 11 — Vòng lặp lồng và độ phức tạp

**Đề:** Có n vòng ngoài; với mỗi i, vòng trong chạy đúng i lần. Tổng số lượt trong là bao nhiêu?

**Đáp án:** `Σ(i=0..n−1)i=n(n−1)/2=Θ(n²)`. Nếu thay vòng trong bằng con trỏ chỉ tăng trên **toàn thuật toán**, cần tính tổng số tăng thật sự; không mặc định bậc hai chỉ vì có `while` lồng `for`.

### Bài 12 — Sửa dữ liệu khi duyệt

**Đề:** Tại sao dùng `for x in values` và `values.remove(x)` khi `x==2` có thể bỏ sót số 2 liên tiếp?

**Đáp án:** Xóa một phần tử làm các phần tử phía sau dịch sang trái, nhưng vị trí tiếp theo của iterator có thể đã tăng; phần tử vừa dịch vào vị trí cũ sẽ không được xét. Có thể dùng **comprehension để tạo list mới** hoặc kỹ thuật **hai chỉ số đọc/ghi**.

### Bài 13 — Iterator bị cạn

**Đề:** Giải thích kết quả của `it=iter([1,2]); a=list(it); b=list(it)`.

**Đáp án:** `a=[1,2]`, `b=[]` vì `it` là cùng một iterator đã được tiêu thụ hết sau lần đầu. Muốn duyệt lại, tạo iterator mới từ một **iterable có thể duyệt lại** như list.

### Bài 14 — Điều kiện dừng ở phân trang

**Đề:** API trả liên tục `next_cursor="page-2"` sau khi đã đọc `"page-2"`. Nếu mã chỉ kiểm tra `next_cursor is None`, chuyện gì xảy ra?

**Đáp án:** Có thể lặp mãi một trang, gây nhiều yêu cầu mạng, trùng dữ liệu và tăng bộ nhớ. Cần phát hiện cursor lặp, giới hạn trang/lượt, timeout I/O và hợp đồng dữ liệu phù hợp.

### Bài 15 — Dừng và hủy một consumer

**Đề:** Một consumer đợi công việc trong queue suốt đời dịch vụ. Nó không có số lượt cố định. Đây có phải luôn là lỗi vòng lặp vô hạn?

**Đáp án:** Không. Nếu đặc tả yêu cầu dịch vụ hoạt động liên tục, vòng lặp chỉ cần dừng khi có **tín hiệu tắt** hoặc lỗi chính sách. Cần thiết kế **cancellation, shutdown, timeout**, xử lý công việc đang dở và giải phóng tài nguyên để dừng có kiểm soát.

## 27. Quy trình thiết kế vòng lặp đáng tin cậy

Trước khi viết và sau khi sửa một vòng lặp, hãy lần lượt kiểm tra:

1. **Đầu vào là gì?** Dãy cố định, tập hợp, iterator một lần, file, API phân trang hay sự kiện liên tục?
2. **Cần duyệt theo thứ tự nào?** Từ trái sang phải, ngược lại, theo chỉ số, theo cặp, theo lớp hay không có thứ tự?
3. **Hậu điều kiện là gì?** Một kết quả, mọi kết quả, số đếm, tổng, hay cập nhật trạng thái?
4. **Vì sao chọn `for` hoặc `while`?** Nguồn phần tử quyết định hay điều kiện động quyết định?
5. **Trạng thái cần lưu gì?** Chỉ số, giá trị tích lũy, tập đã thăm, hai con trỏ, cursor trang?
6. **Bất biến nào giữ đúng trước mỗi lượt?** Liên hệ nó với hậu điều kiện cần chứng minh.
7. **Điều gì tiến triển?** Độ đo nào giảm hoặc số phần tử đã xử lý nào tăng?
8. **Khi nào kết thúc bình thường?** Hết dữ liệu, tìm thấy, chạm ngưỡng, hết lượt hay nhận tín hiệu?
9. **Các ca biên?** Rỗng, một phần tử, trùng, âm, số 0, phần tử cuối, lỗi đầu vào?
10. **Có tác động phụ lên dữ liệu đang duyệt không?** Có chia sẻ trạng thái hoặc chạy đồng thời không?
11. **Chi phí mỗi lượt là gì?** Truy cập `O(1)`, sao chép, nối chuỗi, cấp phát, truy vấn DB hoặc I/O?
12. **Nếu không thể dừng?** Cần timeout, giới hạn, hủy và backpressure như thế nào?

### Bảng ghi nhớ nhanh

| Khái niệm | Ý cốt lõi |
| --- | --- |
| `for` | Lấy từng phần tử từ iterable theo giao thức iterator |
| `while` | Lặp khi điều kiện còn đúng |
| `range` | Dãy số nguyên với stop **không bao gồm** |
| `enumerate` | Sinh cặp số thứ tự và phần tử |
| `zip` | Ghép các iterable theo vị trí; mặc định dừng ở dãy ngắn nhất |
| `break` | Thoát vòng gần nhất |
| `continue` | Bỏ phần còn lại của lượt đang chạy |
| `for...else` | `else` chạy nếu vòng kết thúc bình thường, không có `break` |
| Bất biến vòng lặp | Tính chất được duy trì qua mỗi lượt |
| Độ đo dừng | Một đại lượng giảm trong miền không có chuỗi giảm vô hạn |
| Two pointers | Hai chỉ số được di chuyển có quy tắc để giảm không gian xét |
| Sliding window | Cập nhật trạng thái của đoạn liên tiếp khi ranh giới di chuyển |
| Iterator | Cung cấp phần tử kế tiếp, có thể chỉ dùng được một lần |
| Sentinel | Giá trị/trạng thái đặc biệt báo hết dữ liệu hoặc dừng |
| Backpressure | Giới hạn tốc độ tạo việc khi bên xử lý không theo kịp |

## 28. Kết luận

**Vòng lặp** là một trong những công cụ cơ bản nhất để xử lý dữ liệu, nhưng viết đúng không chỉ là lựa chọn `for` hay `while`. Một vòng lặp đáng tin cậy cần có **trạng thái ban đầu rõ ràng, bất biến liên hệ với kết quả, tiến triển có thể chứng minh và điều kiện dừng phù hợp**. Những quy tắc này giúp tránh cả lỗi trả sai kết quả lẫn lỗi chạy không kết thúc.

Duyệt trực tiếp, theo chỉ số, bằng `enumerate`/`zip`, qua iterator, theo hai con trỏ hoặc cửa sổ trượt là những **mô hình xử lý khác nhau**. Mỗi mô hình có tiền điều kiện và chi phí riêng: dãy đã sắp mới dùng được một số quy tắc loại bỏ trong two pointers; số không âm mới bảo đảm một số cửa sổ biến độ dài; iterator vô hạn cần giới hạn tiêu thụ; dữ liệu thay đổi khi duyệt có thể làm mất phần tử hoặc vi phạm bất biến.

Trong hệ thống thực tế, vòng lặp còn tương tác với **bộ nhớ, truy vấn DB, phân trang API, hàng đợi, timeout, hủy và trạng thái đồng thời**. Khi xác định đúng điều phải xử lý mỗi lượt, phạm vi bảo đảm, cách tiến triển và chi phí thật, người học có thể xây dựng chương trình vừa **đúng**, vừa **dễ kiểm thử**, vừa **phù hợp với giới hạn tài nguyên** của môi trường vận hành.
