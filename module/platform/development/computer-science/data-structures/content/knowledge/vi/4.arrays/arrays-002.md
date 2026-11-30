# Độ dài, chỉ số hợp lệ và quy ước khoảng nửa kín

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Mảng

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **độ dài mảng** và miền **chỉ số hợp lệ** khi đánh chỉ số từ 0.
2. Phân biệt **chỉ số phần tử** với **vị trí ranh giới** dùng để chèn hoặc cắt mảng; nhận biết ngoại lệ của từng ngôn ngữ.
3. Đọc và viết chính xác khoảng **nửa kín [left, right)** với điều kiện **0 ≤ left ≤ right ≤ n**.
4. Suy ra độ dài đoạn, đoạn rỗng, điểm chia, phép ghép các đoạn liền nhau và vòng lặp an toàn.
5. Nhận diện lỗi **off-by-one**, thiết lập bất biến chỉ số và hiểu chi phí thời gian, bộ nhớ của các thao tác trên mảng.

## 1. Độ dài mảng và chỉ số bắt đầu từ 0

Xét một mảng gồm năm phần tử:

~~~text
Chỉ số (index):      0       1       2       3       4
                  +-------+-------+-------+-------+-------+
Giá trị:           |  12   |  25   |  40   |  51   |  68   |
                  +-------+-------+-------+-------+-------+
Ranh giới:         0       1       2       3       4       5
~~~

Mảng trên có **độ dài n = 5**, nhưng phần tử cuối ở chỉ số **n − 1 = 4**. Theo quy ước đánh chỉ số từ 0, với một mảng có n phần tử:

- Miền chỉ số phần tử hợp lệ là **0, 1, ..., n − 1** nếu **n > 0**.
- Điều kiện để đọc hoặc ghi một phần tử ở chỉ số **i** là **0 ≤ i < n**.
- **n** là vị trí **ngay sau phần tử cuối**, không phải chỉ số của phần tử thứ n + 1.
- Nếu **n = 0**, mảng rỗng: **không có chỉ số phần tử hợp lệ**, nhưng vẫn có ranh giới 0 để mô tả đoạn rỗng.

Ví dụ với Python:

~~~python
values = [12, 25, 40, 51, 68]
n = len(values)               # 5

print(values[0])              # 12: phần tử đầu
print(values[n - 1])          # 68: phần tử cuối
# print(values[n])            # IndexError: chỉ số 5 không tồn tại
~~~

**Độ dài** cho biết số phần tử đang thuộc mảng; nó không đồng nghĩa với **chỉ số lớn nhất**. Với đánh chỉ số từ 0 và mảng không rỗng, chỉ số lớn nhất luôn là **n − 1**.

### Độ dài, dung lượng và số ô đã cấp phát

Với **mảng có kích thước cố định**, số vị trí phần tử được xác định theo cách khai báo hoặc cấp phát. Với **mảng động**, cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Length/size (n)** | Số phần tử logic đang tồn tại | 5 phần tử |
| **Capacity (c)** | Số chỗ chứa mà vùng lưu trữ hiện tại có thể hỗ trợ trước khi cần mở rộng | Có thể đã dự trữ 8 chỗ |
| **Chỉ số phần tử hợp lệ** | Chỉ số của phần tử đang tồn tại | 0, 1, 2, 3, 4 |
| **Ranh giới cuối** | Vị trí ngay sau phần tử cuối | 5 |

Nếu một mảng động có **size = 5, capacity = 8**, không vì thế mà phần tử ở chỉ số 5, 6, 7 đã tồn tại. Ví dụ trong **std::vector** của C++, việc dùng **v[5]** khi **v.size() == 5** là truy cập ngoài miền phần tử hợp lệ, ngay cả khi **v.capacity() >= 8**.

Trong Python, **list** là mảng động nhưng không công khai capacity như một phần của giao diện list thường dùng. **len(list)** là số phần tử logic, không phải một phép đo trực tiếp bộ nhớ đã dự trữ.

## 2. Chỉ số phần tử khác với ranh giới giữa các phần tử

Đối với n phần tử đánh chỉ số từ 0, có **n chỉ số phần tử** nhưng có **n + 1 vị trí ranh giới**:

~~~text
         R0     R1     R2     R3     R4     R5
          |  A   |  B   |  C   |  D   |  E   |
               ^           ^               ^
         phần tử 0     phần tử 2      ranh giới n=5
~~~

Ranh giới **i** nằm trước phần tử ở chỉ số i, khi **i < n**; ranh giới **n** nằm sau phần tử cuối. Đây là cơ sở của cách mô tả phép **chèn**, **chia đoạn** và **duyệt một đoạn con**.

### Quy tắc chỉ số theo thao tác

| Thao tác | Miền hợp lệ thông thường | Giải thích |
| --- | --- | --- |
| Đọc phần tử **a[i]** | **0 ≤ i < n** | Phần tử phải thực sự tồn tại |
| Ghi đè phần tử **a[i] = x** | **0 ≤ i < n** | Ghi vào vị trí đã có phần tử |
| Chèn tại vị trí ranh giới **i** | **0 ≤ i ≤ n** | i = n có nghĩa thêm vào cuối |
| Chọn đoạn con **[left, right)** | **0 ≤ left ≤ right ≤ n** | right có thể bằng n |
| Chọn ranh giới để chia mảng | **0 ≤ mid ≤ n** | Cho phép một bên rỗng |

Ví dụ:

~~~python
items = ["A", "B", "C"]       # n = 3

items[2] = "X"                # Hợp lệ: ghi đè C thành X
# items[3] = "D"              # IndexError: chỉ số 3 chưa có phần tử

items.insert(3, "D")          # Hợp lệ: chèn tại ranh giới cuối
print(items)                  # ['A', 'B', 'X', 'D']
~~~

**Lưu ý API Python:** **list.insert(i, x)** chấp nhận cả i âm và i lớn hơn độ dài, rồi điều chỉnh vị trí chèn theo quy tắc của Python. Bảng trên mô tả **miền chỉ số chuẩn trong đặc tả thuật toán**, giúp viết chương trình có điều kiện rõ ràng. Đừng suy diễn rằng mọi ngôn ngữ đều tự kiểm tra ranh giới hoặc tự điều chỉnh chỉ số giống Python.

### Chỉ số âm: quy ước riêng cần nhận biết

Python cho phép truy cập phần tử bằng chỉ số âm: **a[-1]** là phần tử cuối, **a[-2]** là phần tử áp cuối. Khi đó chỉ số âm tương ứng được tính từ cuối danh sách, nhưng **không làm thay đổi định nghĩa miền chỉ số không âm 0 ≤ i < n** đang dùng để chứng minh thuật toán.

~~~python
a = [10, 20, 30]
print(a[-1])                   # 30 trong Python
# print(a[-4])                 # IndexError
~~~

Trong C++ với mảng hoặc **std::vector**, chỉ số âm không có ý nghĩa “đếm ngược từ cuối” theo cùng quy tắc. Vì vậy, khi diễn giải thuật toán độc lập ngôn ngữ, nên quy định rõ đang dùng **chỉ số không âm**.

## 3. Quy ước khoảng nửa kín [left, right)

Ký hiệu **[left, right)** mô tả đoạn chỉ gồm các chỉ số:

**left, left + 1, ..., right − 1**.

Dấu **[** nghĩa là **lấy đầu trái**; dấu **)** nghĩa là **không lấy đầu phải**. Còn được gọi là **khoảng đóng trái, mở phải** hay **half-open interval**.

Với mảng dài n, đoạn chuẩn có các điều kiện:

~~~text
0 <= left <= right <= n

Chỉ số thuộc đoạn:    left <= i < right
Số phần tử trong đoạn: right - left
~~~

Ví dụ:

~~~text
Mảng:           [ 12, 25, 40, 51, 68 ]
Chỉ số:             0   1   2   3   4
Ranh giới:       0   1   2   3   4   5

Đoạn [1, 4):            25, 40, 51
Chỉ số được lấy:          1,  2,  3
Số phần tử:            4 - 1 = 3
Phần tử ở chỉ số 4 (68) KHÔNG thuộc đoạn.
~~~

Như vậy **right** không phải chỉ số cuối đã lấy. Nó là **ranh giới ngay sau chỉ số cuối**.

### Những dạng đoạn thường dùng

| Đoạn | Ý nghĩa | Số phần tử |
| --- | --- | ---: |
| **[0, n)** | Toàn bộ mảng | n |
| **[0, k)** | k phần tử đầu, với 0 ≤ k ≤ n | k |
| **[k, n)** | Các phần tử từ chỉ số k đến hết | n − k |
| **[i, i + 1)** | Một phần tử ở chỉ số i, với 0 ≤ i < n | 1 |
| **[k, k)** | Đoạn rỗng tại ranh giới k | 0 |
| **[n, n)** | Đoạn rỗng ở cuối mảng | 0 |

**Đoạn rỗng là hợp lệ**, và không cần tạo điều kiện ngoại lệ. Khi **left = right**, độ dài đoạn bằng 0; khi **n = 0**, toàn bộ mảng chính là **[0, 0)**.

## 4. Vì sao khoảng nửa kín dễ dùng?

### 4.1. Công thức độ dài không cần cộng một

Với khoảng nửa kín hợp lệ, độ dài chính xác là **right − left**.

So sánh với đoạn đóng **[left, right]** lấy cả hai đầu: nếu **left ≤ right**, số phần tử sẽ là **right − left + 1**. Riêng biểu diễn đoạn rỗng bằng khoảng đóng phải có quy ước bổ sung; còn **[k, k)** diễn đạt đoạn rỗng trực tiếp.

Ví dụ, đoạn từ chỉ số 2 đến 6 theo cách **lấy cả hai đầu** có 5 phần tử. Khi đổi sang khoảng nửa kín, ta ghi **[2, 7)** và vẫn có 7 − 2 = 5 phần tử.

### 4.2. Hai đoạn liền nhau ghép khít

Chia toàn bộ mảng tại ranh giới k:

~~~text
[0, k)             [k, n)
|------------------|------------------|
0                  k                  n
~~~

Hai đoạn **không chồng lặp** và **không bỏ sót** phần tử. Mỗi chỉ số i hợp lệ thuộc đúng một trong hai đoạn.

~~~python
data = [5, 10, 15, 20, 25, 30]
k = 2

left_part = data[0:k]          # [5, 10]
right_part = data[k:len(data)] # [15, 20, 25, 30]
assert left_part + right_part == data
~~~

Trường hợp **k = 0** hoặc **k = n** vẫn đúng: một bên chỉ đơn giản là đoạn rỗng.

### 4.3. Phép ghép đoạn có công thức đơn giản

Với **0 ≤ a ≤ b ≤ c ≤ n**:

- Đoạn **[a, b)** chứa b − a phần tử.
- Đoạn **[b, c)** chứa c − b phần tử.
- Ghép hai đoạn kề nhau cho đúng **[a, c)** với tổng số phần tử **(b − a) + (c − b) = c − a**.

Đây là tính chất thuận lợi khi chia việc thành các đoạn độc lập, xử lý dữ liệu theo lô, và chứng minh rằng mỗi phần tử được xử lý đúng một lần.

### 4.4. Dùng được cả với điểm cuối bằng n

Không cần biểu diễn “phần tử ở chỉ số n”; ta chỉ cần **ranh giới n**. Vì vậy, đoạn toàn bộ mảng **[0, n)** luôn có nghĩa, kể cả mảng rỗng.

## 5. Viết vòng lặp theo giới hạn nửa kín

Quy tắc quan trọng là: **duyệt mọi chỉ số thuộc [left, right) bằng điều kiện i < right**.

~~~python
def print_segment(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("invalid half-open interval")

    for i in range(left, right):
        print(a[i])


print_segment([10, 20, 30, 40], 1, 3)
# 20
# 30
~~~

Trong Python, **range(left, right)** mặc định có bước +1 và tạo dãy chỉ số **left, ..., right − 1**; nó **không** bao gồm right. Nếu các điều kiện **0 ≤ left ≤ right ≤ n** được giữ, mọi truy cập **a[i]** trong vòng lặp đều hợp lệ.

### Dùng bất biến để chứng minh không vượt biên

Trước mỗi lần truy cập trong vòng lặp:

~~~text
0 <= left <= i < right <= n
~~~

Suy ra ngay **0 ≤ i < n**. Đây là điều kiện cần cho truy cập theo chỉ số.

Nếu dùng vòng **while**:

~~~python
def sum_segment(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("invalid half-open interval")

    total = 0
    i = left
    while i < right:
        total += a[i]
        i += 1
    return total


assert sum_segment([2, 4, 6, 8], 1, 3) == 10   # 4 + 6
assert sum_segment([2, 4, 6, 8], 4, 4) == 0    # đoạn rỗng
~~~

**Bất biến vòng lặp** có thể diễn đạt như sau: trước mỗi lần kiểm tra điều kiện, **left ≤ i ≤ right**, và **total** bằng tổng các phần tử có chỉ số thuộc **[left, i)**. Khi dừng, **i = right** nên total đúng bằng tổng trên **[left, right)**.

Thao tác truy cập từng phần tử là **O(1)** trong mô hình mảng truy cập ngẫu nhiên; thuật toán tính tổng đoạn dài k = right − left phần tử mất **O(k)** thời gian và **O(1)** bộ nhớ phụ.

## 6. Slicing trong Python và ranh giới của đặc tả

Python hỗ trợ **a[left:right]** theo quy ước đầu trái có mặt, đầu phải không có mặt:

~~~python
a = ["A", "B", "C", "D", "E"]

assert a[0:5] == a             # [0, n): toàn bộ
assert a[1:4] == ["B", "C", "D"]
assert a[2:2] == []            # đoạn rỗng
assert a[:3] == ["A", "B", "C"]
assert a[3:] == ["D", "E"]
assert a[:] == a               # cùng giá trị phần tử
~~~

Đối với **list**, phép cắt dạng **a[left:right]** thường tạo một **list mới** chứa các tham chiếu đến phần tử được chọn; nó không tự nhân bản sâu từng đối tượng. Vì thế:

- Truy cập một phần tử **a[i]** thường là **O(1)**.
- Tạo bản sao một đoạn k phần tử bằng **a[left:right]** tốn **O(k)** thời gian và **O(k)** bộ nhớ cho danh sách mới (chưa tính bộ nhớ đối tượng được tham chiếu).
- Sửa cấu trúc danh sách mới không tự đổi cấu trúc danh sách cũ, nhưng nếu hai list chứa tham chiếu đến **cùng đối tượng có thể thay đổi**, sửa nội dung của đối tượng đó có thể được quan sát từ cả hai.

**Quan trọng:** Slicing của Python có cơ chế **chuẩn hóa/chặn (clamp)** nhiều đầu mút ngoài phạm vi thay vì báo lỗi giống truy cập một phần tử:

~~~python
a = [10, 20, 30]

assert a[0:100] == [10, 20, 30] # Python chặn điểm cuối vượt n
assert a[100:100] == []         # Hai ranh giới vượt n cũng cho đoạn rỗng
# a[100]                       # Truy cập phần tử báo IndexError
~~~

Nhưng trong một API thiết kế để nhận **đoạn hợp lệ của mảng**, ta nên tự kiểm tra **0 ≤ left ≤ right ≤ n** nếu muốn **từ chối đầu vào sai**. Nếu chỉ dựa vào cú pháp slicing, lỗi tính toán right có thể bị che giấu.

Ngoài ra, Python có lát cắt với bước nhảy và chỉ số âm, chẳng hạn **a[::-1]**, với các quy tắc riêng. Bài này tập trung vào **đoạn nửa kín có bước +1 và đầu mút không âm** để các bất biến và công thức độ dài áp dụng trực tiếp.

## 7. Phân biệt thao tác trên mảng với tính toán ranh giới

Khoảng nửa kín quy định **đoạn nào được chọn**, nhưng không tự quyết định chi phí cập nhật dữ liệu.

| Thao tác với mảng động thông thường | Thời gian điển hình | Ghi chú |
| --- | --- | --- |
| Lấy độ dài đã quản lý sẵn | **O(1)** | Ví dụ **len(list)**, **vector.size()** |
| Đọc/ghi phần tử theo chỉ số hợp lệ | **O(1)** | Truy cập vị trí đã biết |
| Duyệt đoạn **[left, right)** | **O(right − left)** | Thăm từng phần tử một lần |
| Cắt và sao chép đoạn k phần tử | **O(k)** | Với list slicing tạo danh sách mới |
| Chèn/xóa ở đầu hoặc giữa | **O(n)** trong trường hợp chung | Có thể phải dịch chuyển các phần tử phía sau |
| Thêm cuối mảng động | **O(1) trung bình phân bổ** | Có lần phải mở rộng và sao chép, tốn O(n) |
| Xóa đoạn **[left, right)** trong mảng động | Có thể **O(n)** | Phải dịch chuyển phần tử còn lại |

Ví dụ:

~~~python
numbers = [10, 20, 30, 40]
n = len(numbers)               # 4

numbers.insert(n, 50)          # Chèn tại ranh giới cuối: [10, 20, 30, 40, 50]
numbers[1:3] = [21, 31]        # Thay đoạn [1, 3): [10, 21, 31, 40, 50]
del numbers[2:4]               # Xóa chỉ số 2, 3: [10, 21, 50]
~~~

**Chú ý:** Gán lát cắt trong Python cho phép số phần tử thay thế khác số phần tử đã xóa, khiến độ dài danh sách thay đổi. Sau một thao tác thêm/xóa, phải **cập nhật n = len(a)** hoặc lấy độ dài mới trực tiếp, tránh dùng ranh giới được suy ra từ độ dài cũ.

Với mảng có kích thước cố định, thao tác thêm/xóa có thể không được hỗ trợ trực tiếp; thuật toán phải dùng vùng chứa khác hoặc dịch chuyển dữ liệu trong bộ nhớ được cấp phát trước.

## 8. Ứng dụng: tổng đoạn bằng mảng tổng tiền tố

Giả sử có n phần tử **a[0], ..., a[n − 1]**, cần trả lời nhiều truy vấn tổng của đoạn **[left, right)**. Tính tổng bằng duyệt mất **O(right − left)** cho mỗi truy vấn. Có thể đánh đổi bộ nhớ để truy vấn nhanh hơn bằng **mảng tổng tiền tố (prefix sum)**.

Định nghĩa:

~~~text
prefix[0] = 0
prefix[k] = a[0] + a[1] + ... + a[k-1]    với 1 <= k <= n

len(prefix) = n + 1
sum([left, right)) = prefix[right] - prefix[left]
~~~

Mảng prefix có **n + 1 phần tử**, vì cần lưu kết quả tại cả **n + 1 ranh giới** của mảng gốc. Đây là ví dụ quan trọng cho thấy **n là chỉ số không hợp lệ ở a** nhưng **là chỉ số hợp lệ ở prefix**.

~~~python
def build_prefix(a):
    prefix = [0]
    for x in a:
        prefix.append(prefix[-1] + x)
    return prefix


def range_sum(prefix, left, right):
    n = len(prefix) - 1
    if not (0 <= left <= right <= n):
        raise ValueError("invalid half-open interval")
    return prefix[right] - prefix[left]


a = [3, 1, 4, 1, 5]
prefix = build_prefix(a)        # [0, 3, 4, 8, 9, 14]

assert range_sum(prefix, 1, 4) == 6  # 1 + 4 + 1
assert range_sum(prefix, 0, 5) == 14 # toàn bộ
assert range_sum(prefix, 3, 3) == 0  # đoạn rỗng
~~~

**Giải thích phép trừ:** prefix[right] là tổng **[0, right)**; prefix[left] là tổng **[0, left)**. Lấy hiệu sẽ bỏ phần đầu, chỉ còn **[left, right)**.

**Chi phí:** Xây prefix từ n phần tử tốn **O(n)** thời gian và **O(n)** bộ nhớ phụ. Mỗi truy vấn hợp lệ sau đó tốn **O(1)** thời gian. Cách này phù hợp khi có **nhiều truy vấn** và mảng ít thay đổi. Nếu phần tử gốc thường xuyên bị cập nhật, mảng prefix đơn giản có thể phải tính lại các tổng phía sau; nên cân nhắc cấu trúc hỗ trợ cập nhật/truy vấn khác như Fenwick tree hoặc segment tree ở giai đoạn học nâng cao.

## 9. Ứng dụng: ranh giới trong tìm kiếm nhị phân

Khoảng nửa kín còn giúp biểu diễn **vùng tìm kiếm chưa xử lý**. Giả sử mảng **đã sắp xếp tăng dần** và cần tìm **chỉ số đầu tiên có giá trị ≥ target** (lower bound). Nếu không có giá trị nào thỏa, trả về **n**.

~~~python
def lower_bound(a, target):
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo


arr = [2, 4, 4, 7, 9]
assert lower_bound(arr, 4) == 1
assert lower_bound(arr, 6) == 3
assert lower_bound(arr, 10) == len(arr)  # không có giá trị >= 10
assert lower_bound([], 5) == 0
~~~

Trong mỗi vòng lặp, **[lo, hi)** là vùng còn có thể chứa đáp án. Khi **lo < hi**, ta có **0 ≤ lo ≤ mid < hi ≤ n**, nên truy cập **a[mid]** là hợp lệ. Sau mỗi lần so sánh, khoảng thu hẹp mà vẫn giữ ứng viên đáp án; khi **lo = hi**, đó là ranh giới cần tìm.

Thuật toán mất **O(log n)** thời gian với mảng hỗ trợ truy cập chỉ số O(1), và **O(1)** bộ nhớ phụ. Ví dụ này nhấn mạnh rằng **n có thể là kết quả ranh giới hợp lệ**, nhưng nếu hàm trả n thì không được đọc **a[n]**.

## 10. Những lỗi off-by-one thường gặp

**Off-by-one** là lỗi giới hạn lệch đúng một đơn vị: bỏ sót phần tử cuối, đọc vượt biên hoặc đếm sai số phần tử.

### Lỗi 1 — Dùng i ≤ n để duyệt n phần tử

~~~python
a = [7, 8, 9]
n = len(a)

# Sai: khi i == 3, a[3] không tồn tại.
# for i in range(n + 1):
#     print(a[i])

# Đúng:
for i in range(n):
    print(a[i])
~~~

### Lỗi 2 — Quên rằng đầu phải không được lấy

~~~python
a = [10, 20, 30, 40]

print(a[1:3])                  # [20, 30], KHÔNG chứa 40
print(a[1:4])                  # [20, 30, 40]
~~~

Nếu yêu cầu “lấy từ chỉ số 1 đến **hết chỉ số 3**”, khoảng nửa kín tương ứng là **[1, 4)**. Đừng cộng một lần nữa nếu chỉ số đầu phải đã được xác định là **exclusive**.

### Lỗi 3 — Dùng a[n] làm phần tử cuối

~~~python
a = [5, 6, 7]

last = a[len(a) - 1]           # 7, chỉ an toàn khi a không rỗng
# end = a[len(a)]              # Sai: n là ranh giới cuối, không là phần tử
~~~

Nếu mảng có thể rỗng, cần kiểm tra trước:

~~~python
def last_or_none(a):
    if len(a) == 0:
        return None
    return a[len(a) - 1]
~~~

Trong ví dụ này, trả **None** khi rỗng là quy ước của hàm tự định nghĩa; nếu danh sách cho phép lưu None như dữ liệu thật, người gọi nên chọn một cách biểu diễn kết quả khác để phân biệt rõ hai trường hợp.

### Lỗi 4 — Trộn quy ước đoạn đóng và nửa kín

~~~text
Đoạn đóng:       [left, right]  => chứa cả right, đếm right-left+1
Đoạn nửa kín:    [left, right)  => loại right, đếm right-left
~~~

Chọn **một quy ước nhất quán** trong API, mô tả bằng tên tham số như **start_inclusive**, **end_exclusive** khi cần, và chỉ chuyển đổi một lần tại ranh giới giữa các API khác quy ước.

### Lỗi 5 — Tin rằng slicing đã kiểm tra đầu vào

~~~python
a = [1, 2, 3]

print(a[0:999])                # [1, 2, 3], Python không báo lỗi
~~~

Nếu 999 là kết quả tính sai, đoạn trả về vẫn có vẻ hợp lý. Đối với các hàm cần hợp đồng chặt chẽ, nên kiểm tra **0 ≤ left ≤ right ≤ n** trước khi slicing.

### Lỗi 6 — Quên cập nhật độ dài khi thay đổi mảng

~~~python
a = ["A", "B"]
n = len(a)                    # 2
a.append("C")

# n cũ không còn bằng len(a) và có thể làm bỏ sót C.
for i in range(len(a)):
    print(a[i])
~~~

Trong những thuật toán phức tạp có chèn/xóa ngay khi đang duyệt, cần thiết kế lại điều kiện lặp và bất biến. Không mặc định mọi chỉ số cũ vẫn trỏ đúng phần tử sau khi dịch chuyển mảng.

## 11. Quy trình chọn ranh giới khi giải bài tập

1. **Xác định n:** Mảng đang có bao nhiêu phần tử? n có thay đổi trong thuật toán không?
2. **Xác định hệ chỉ số:** Dùng chỉ số từ 0 hay từ 1? Có dùng chỉ số âm theo ngôn ngữ không?
3. **Viết điều kiện hợp lệ:** Với đọc/ghi là **0 ≤ i < n**; với đoạn là **0 ≤ left ≤ right ≤ n**; với chèn ranh giới là **0 ≤ i ≤ n**.
4. **Viết rõ ý nghĩa hai đầu:** Đoạn chứa left, không chứa right; số phần tử là **right − left**.
5. **Xét biên:** n = 0, n = 1, left = right, left = 0, right = n; với tìm kiếm còn kiểm tra trường hợp đáp án là n.
6. **Kiểm tra chi phí:** Duyệt k phần tử là O(k); slicing có thể sao chép O(k); chèn/xóa mảng động ở giữa có thể O(n).

### Ví dụ thực tế: phân trang theo offset

Giả sử có n bản ghi và mỗi trang hiển thị k bản ghi (k > 0), với số trang **page** bắt đầu từ 0:

~~~text
left  = page * k
right = min(left + k, n)
Trang hợp lệ không rỗng khi 0 <= left < n.
Đoạn trang là [left, right).
~~~

~~~python
def get_page(items, page, page_size):
    if page < 0 or page_size <= 0:
        raise ValueError("invalid page or page size")

    n = len(items)
    left = page * page_size
    if left >= n:
        return []              # trang ngoài vùng dữ liệu
    right = min(left + page_size, n)
    return items[left:right]


data = list(range(11))
assert get_page(data, 0, 4) == [0, 1, 2, 3]
assert get_page(data, 1, 4) == [4, 5, 6, 7]
assert get_page(data, 2, 4) == [8, 9, 10]
assert get_page(data, 3, 4) == []
~~~

Công thức **[page × k, min((page + 1) × k, n))** tránh việc các trang chồng lặp hoặc bỏ sót bản ghi. Phần cuối có thể ngắn hơn k, và với page ngoài vùng dữ liệu hàm ví dụ trả về danh sách rỗng theo hợp đồng đã chọn.

## 12. Tự kiểm tra

**Câu 1.** Một mảng có n = 7 phần tử, đánh chỉ số từ 0. Chỉ số phần tử hợp lệ nhỏ nhất, lớn nhất là bao nhiêu? Ranh giới cuối có giá trị mấy?

**Câu 2.** Với a = [10, 20, 30, 40, 50, 60], đoạn **[2, 5)** chứa những phần tử nào, dài bao nhiêu?

**Câu 3.** Với n = 5, những đoạn nào hợp lệ trong các đoạn **[0, 5)**, **[3, 3)**, **[4, 6)**, **[5, 5)**, **[3, 2)**?

**Câu 4.** Vì sao **a[n]** không hợp lệ khi đọc phần tử, nhưng **a.insert(n, x)** có thể hợp lệ và **prefix[n]** lại hợp lệ?

**Câu 5.** Chia mảng dài n = 9 tại k = 4. Hãy ghi hai đoạn nửa kín và số phần tử của mỗi đoạn.

**Câu 6.** Vòng lặp **for i in range(left, right)** được bảo đảm không đọc vượt biên khi thỏa bất biến nào?

**Câu 7.** Một mảng có 100 phần tử. Nếu cần lấy 10 phần tử bắt đầu tại chỉ số 30, khoảng nửa kín cần dùng là gì?

**Câu 8.** Một danh sách có size = 5 và capacity = 12. Có được truy cập phần tử ở chỉ số 9 không? Nếu muốn thêm vào cuối, ranh giới chèn là bao nhiêu?

**Câu 9.** Nếu prefix[k] là tổng của **[0, k)**, hãy viết công thức tổng **[left, right)** và giải thích tại sao prefix phải có n + 1 phần tử.

<details>
<summary>Gợi ý đáp án</summary>

1. Nhỏ nhất là **0**, lớn nhất là **6**; ranh giới cuối là **7**.
2. Các chỉ số 2, 3, 4 tương ứng giá trị **30, 40, 50**; độ dài **5 − 2 = 3**.
3. Hợp lệ: **[0, 5)**, **[3, 3)**, **[5, 5)**. Không hợp lệ: **[4, 6)** vì right > n, **[3, 2)** vì left > right.
4. **a[n]** cố đọc phần tử không tồn tại. **insert(n, x)** chèn tại ranh giới cuối. Mảng **prefix** có **n + 1** phần tử được tạo thật, nên chỉ số n của prefix nằm trong miền hợp lệ **0..n**.
5. **[0, 4)** có 4 phần tử; **[4, 9)** có 5 phần tử.
6. **0 ≤ left ≤ right ≤ n**. Khi lặp với **left ≤ i < right**, suy ra **0 ≤ i < n**.
7. **[30, 40)**, chứa chỉ số 30 đến 39.
8. Không. Size = 5 chỉ có phần tử tại chỉ số 0..4; capacity không biến ô chưa sử dụng thành phần tử. Vị trí chèn cuối là **5**.
9. **prefix[right] − prefix[left]**. Prefix cần lưu tổng tại cả các ranh giới **0, 1, ..., n**, gồm **n + 1** giá trị.

</details>

## Ghi nhớ

Với mảng có **n** phần tử và chỉ số không âm bắt đầu từ 0, **chỉ số phần tử hợp lệ** thỏa **0 ≤ i < n**, còn **ranh giới đoạn** có thể nhận giá trị **n**. Khoảng nửa kín **[left, right)** chứa left nhưng không chứa right, dài **right − left**, cho phép đoạn rỗng và chia/ghép các đoạn không chồng lặp.

Quy ước này xuất hiện thường xuyên khi duyệt mảng, slicing, tính tổng tiền tố, tìm kiếm nhị phân và phân trang. Luôn kiểm tra **bất biến ranh giới**, phân biệt **length/size** với **capacity**, và tính cả chi phí thao tác trên mảng để lựa chọn cách tổ chức dữ liệu phù hợp với bài toán.
