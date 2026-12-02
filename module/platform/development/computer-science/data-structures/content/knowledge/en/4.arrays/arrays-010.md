# Tìm kiếm tuyến tính và nhị phân nhìn từ yêu cầu biểu diễn

Giả sử ta đang lưu danh sách mã sản phẩm và cần trả lời câu hỏi: “Mã X có trong danh sách không, và ở vị trí nào?”. Có thể kiểm tra từng phần tử theo thứ tự, hoặc liên tục loại bỏ một nửa phạm vi cần xét. Cách thứ hai có vẻ nhanh hơn, nhưng chỉ đúng khi dữ liệu đáp ứng những điều kiện rất cụ thể về **thứ tự** và **cách truy cập**.

Bài học thuộc chương **Mảng** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách sử dụng bất biến, phép toán và phân tích thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Ở đây, mục tiêu không chỉ là thuộc độ phức tạp của hai thuật toán tìm kiếm, mà còn là hiểu **vì sao cách biểu diễn dữ liệu quyết định độ phức tạp ấy**.

Sau bài này, bạn có thể:

- Mô tả điều kiện để tìm kiếm tuyến tính và tìm kiếm nhị phân hoạt động đúng.
- Phân biệt **mảng truy cập ngẫu nhiên** với danh sách liên kết chỉ hỗ trợ truy cập tuần tự hiệu quả.
- Viết tìm kiếm tuyến tính, tìm kiếm nhị phân và các biến thể tìm vị trí đầu tiên/cuối cùng.
- Dùng **bất biến vòng lặp** để chứng minh thuật toán nhị phân đúng và kết thúc.
- So sánh chi phí tìm kiếm, sắp xếp, chèn, xóa và bộ nhớ theo tần suất thao tác thực tế.
- Nhận ra các tình huống nhị phân tìm nhanh nhưng vẫn **không phù hợp với toàn hệ thống**.

## 1. Mảng cung cấp những gì cho thuật toán tìm kiếm?

Mảng (*array*) biểu diễn dãy phần tử có thể truy cập bằng chỉ số. Với mảng đánh số từ `0`, phần tử thứ `i` được ký hiệu `A[i]`, với `0 <= i < n` và `n` là số phần tử.

Đặc tính quan trọng của mảng theo mô hình RAM/word-RAM là **truy cập ngẫu nhiên theo chỉ số trong thời gian `O(1)`**: muốn đọc `A[500]`, thuật toán không cần đi lần lượt qua `A[0], A[1], ..., A[499]`.

Ở mức biểu diễn máy, một mảng phần tử kích thước cố định thường cho phép tính địa chỉ bằng công thức:

```text
address(A[i]) = base_address + i * element_size
```

Giả định địa chỉ và chỉ số vừa trong một từ máy, phép tính địa chỉ và đọc ô nhớ có chi phí hằng số, ta được `O(1)` cho truy cập `A[i]`. Nếu phần tử là đối tượng lớn hoặc dữ liệu nằm trên thiết bị lưu trữ chậm, chi phí thực tế có thể khác; khi đó phải xác định lại mô hình.

**Mảng động** (*dynamic array*) giữ khả năng truy cập theo chỉ số `O(1)`, nhưng có thể cấp phát lại khi tăng dung lượng. **Python `list`** là mảng động lưu các *tham chiếu tới đối tượng*; vì vậy bản thân các ô tham chiếu được lưu liên tiếp, chứ các đối tượng được tham chiếu không nhất thiết nằm liên tiếp. **C++ `std::vector<T>`** thường lưu các đối tượng `T` trực tiếp trong vùng liên tiếp. Khác biệt biểu diễn có thể ảnh hưởng cache, kích thước bộ nhớ và chi phí so sánh, nhưng cả hai đều hỗ trợ truy cập theo chỉ số hiệu quả.

### 1.1. Truy cập nhanh chưa đồng nghĩa tìm nhanh

Mảng có `O(1)` để **đọc một vị trí đã biết**, nhưng khi được hỏi “phần tử có khóa `x` nằm ở đâu?”, ta chưa biết chỉ số nào cần đọc. Cần một quy tắc để chọn vị trí thử tiếp theo:

- **Không có thông tin về thứ tự:** kiểm tra lần lượt các phần tử; trong trường hợp xấu phải đọc cả `n` phần tử.
- **Đã sắp xếp theo một thứ tự phù hợp:** đọc phần tử giữa, so sánh với khóa cần tìm rồi loại bỏ một nửa phạm vi.
- **Có cấu trúc chỉ mục khác:** bảng băm, cây tìm kiếm hoặc chỉ mục phụ có thể định vị khóa theo cách khác, nhưng phải trả chi phí xây dựng và duy trì cấu trúc đó.

Như vậy, thuật toán nhị phân cần **hai điều kiện độc lập**: khả năng biết nhanh một phần tử ở giữa và khả năng suy ra nửa nào không thể chứa kết quả.

## 2. Tìm kiếm tuyến tính: ít giả định về biểu diễn

**Tìm kiếm tuyến tính** (*linear search*, *sequential search*) lần lượt kiểm tra các phần tử cho đến khi gặp khóa cần tìm hoặc đã đi hết dữ liệu.

Ví dụ:

```text
Mảng:       [18, 7, 25, 9, 14]
Tìm x = 9:

index 0 -> 18 != 9
index 1 ->  7 != 9
index 2 -> 25 != 9
index 3 ->  9 == 9  => trả về 3
```

Tìm kiếm tuyến tính **không yêu cầu mảng đã sắp xếp**. Nó chỉ yêu cầu có thể duyệt các phần tử và kiểm tra quan hệ bằng nhau phù hợp với khóa.

### 2.1. Cài đặt Python

```python
def linear_search(values: list[int], target: int) -> int:
    """Trả chỉ số đầu tiên có giá trị bằng target; -1 nếu không tìm thấy."""
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1


data = [18, 7, 25, 9, 14, 9]
assert linear_search(data, 9) == 3
assert linear_search(data, 100) == -1
assert linear_search([], 9) == -1
```

Đặc tả “trả chỉ số đầu tiên” quan trọng khi dữ liệu có phần tử trùng. Nếu chỉ cần xác định **có hay không**, có thể trả `True/False`. Nếu cần *tất cả vị trí*, phải duyệt tiếp sau lần khớp đầu tiên; đầu ra nhiều phần tử cũng tiêu tốn bộ nhớ tương ứng.

### 2.2. Bất biến và tính đúng

Ngay trước khi xét phần tử ở chỉ số `i`, nếu thuật toán chưa kết thúc thì **mọi vị trí `j < i` đã được kiểm tra và đều không bằng `target`**.

- **Khởi tạo:** tại `i = 0`, chưa có chỉ số nhỏ hơn `0`, nên bất biến đúng.
- **Duy trì:** nếu `A[i] != target`, ta đã loại thêm vị trí `i` rồi tăng `i`; bất biến tiếp tục đúng.
- **Kết thúc:** nếu thấy giá trị bằng, đó là vị trí đầu tiên; nếu `i = n`, tất cả vị trí đã được kiểm tra và không có kết quả.

Đó là lý do phương pháp này hoạt động với cả dữ liệu chưa sắp xếp.

### 2.3. Chi phí

| Trường hợp | Số phép so sánh khóa | Thời gian với phép so sánh `O(1)` |
| --- | --- | --- |
| Thấy ngay ở vị trí đầu | `1` | `Θ(1)` |
| Thấy ở vị trí `i` | `i + 1` | `Θ(i+1)` |
| Không tìm thấy | `n` | `Θ(n)` |
| Thấy ở vị trí cuối | `n` | `Θ(n)` |

Bộ nhớ phụ của cài đặt trên là `O(1)` ngoài mảng đầu vào. Nếu phép so sánh hai khóa cần thời gian `C`, chẳng hạn chuỗi dài phải so sánh nhiều ký tự, cận trên tổng thời gian tìm kiếm là `O(nC)`.

Tìm kiếm tuyến tính cũng phù hợp với **danh sách liên kết**, dòng dữ liệu (*stream*) và bộ duyệt một chiều: chỉ cần đi tới phần tử kế tiếp mà không cần truy cập một chỉ số bất kỳ. Đối với một tập nhỏ hoặc truy vấn hiếm, đây thường là lựa chọn đơn giản và dễ bảo trì.

## 3. Tìm kiếm nhị phân: thứ tự dữ liệu là một phần của hợp đồng

**Tìm kiếm nhị phân** (*binary search*) sử dụng đặc tính của một dãy đã sắp xếp để loại bỏ một nửa các vị trí sau mỗi bước.

Giả sử mảng được sắp **không giảm**:

```text
Chỉ số:    0   1   2   3   4   5   6
Giá trị:  [2,  4,  4,  4,  7,  9, 12]
```

Nếu đang tìm `7` và đọc vị trí giữa `mid = 3` có giá trị `4`, ta biết **mọi vị trí từ `0` đến `3` đều không thể là `7`**. Vì vậy chỉ cần tiếp tục trong nửa bên phải. Khả năng loại trừ này hoàn toàn dựa vào điều kiện đã sắp xếp.

### 3.1. Các điều kiện phải thỏa

1. **Trật tự phù hợp:** dãy được sắp theo cùng quy tắc so sánh mà thuật toán dùng; nếu sắp giảm thì điều kiện rẽ nhánh phải được sửa tương ứng.
2. **Truy cập vị trí giữa hiệu quả:** với mảng truy cập `A[mid]` trong `O(1)`, giúp mỗi bước chỉ cần số thao tác hằng số.
3. **Khoảng chỉ số xác định:** `0 <= mid < n`; biên trái/phải được cập nhật để khoảng còn lại thu hẹp ở mọi vòng.
4. **Dữ liệu không bị cập nhật phá thứ tự trong lúc tìm:** nếu có luồng khác sửa mảng mà không đồng bộ, các giả định có thể bị vi phạm.
5. **Quan hệ so sánh nhất quán:** khóa có trật tự thích hợp; ví dụ phải quy định cách xử lý giá trị `NaN` hoặc khóa chứa giá trị `null`.

Nếu vi phạm điều kiện thứ nhất, thuật toán có thể trả “không tìm thấy” cho một giá trị thực sự đang có. Nếu vi phạm điều kiện thứ hai, số **phép so sánh** vẫn nhỏ nhưng **thời gian truy cập phần tử** có thể lớn.

### 3.2. Thiết kế theo khoảng nửa mở `[left, right)`

Một phiên bản dễ chứng minh là tìm vị trí **đầu tiên có giá trị lớn hơn hoặc bằng `target`**, thường gọi `lower_bound`. Vị trí trả về có thể là `n` nếu mọi phần tử đều nhỏ hơn khóa cần tìm.

Ta duy trì khoảng ứng viên `[left, right)` và bất biến:

- Mọi vị trí `i < left` đều có `A[i] < target`.
- Mọi vị trí `i >= right` đều có `A[i] >= target` (nếu các vị trí ấy tồn tại).
- Nếu có vị trí đầu tiên thỏa `A[i] >= target`, vị trí ấy nằm trong `[left, right)` hoặc chính là biên khi khoảng rỗng.

Ban đầu `left = 0, right = n`. Khi khoảng còn phần tử:

```text
mid = left + (right - left) // 2

Nếu A[mid] < target:
    left = mid + 1   # Bỏ cả mid và tất cả vị trí trước mid
Ngược lại:
    right = mid      # Giữ mid làm một ứng viên
```

Mỗi vòng làm `right - left` nhỏ đi. Khi `left == right`, đó là điểm chuyển từ các giá trị nhỏ hơn `target` sang các giá trị lớn hơn hoặc bằng `target`.

### 3.3. Cài đặt Python: `lower_bound` và tìm chính xác

```python
def lower_bound(values: list[int], target: int) -> int:
    """Chỉ số nhỏ nhất i mà values[i] >= target, hoặc len(values)."""
    left, right = 0, len(values)

    while left < right:
        mid = left + (right - left) // 2
        if values[mid] < target:
            left = mid + 1
        else:
            right = mid

    return left


def binary_search_first(values: list[int], target: int) -> int:
    """Tìm vị trí xuất hiện đầu tiên; -1 nếu không có."""
    i = lower_bound(values, target)
    if i < len(values) and values[i] == target:
        return i
    return -1


data = [2, 4, 4, 4, 7, 9, 12]
assert lower_bound(data, 4) == 1
assert binary_search_first(data, 4) == 1
assert lower_bound(data, 5) == 4   # Vị trí chèn để giữ thứ tự
assert binary_search_first(data, 5) == -1
assert lower_bound(data, 20) == len(data)
assert binary_search_first([], 4) == -1
```

Biểu thức `left + (right - left) // 2` tránh cộng trực tiếp hai chỉ số lớn, vốn có thể gây **tràn số nguyên** ở một số ngôn ngữ dùng kiểu số nguyên cố định. Python có số nguyên độ dài tùy ý nên không gặp tràn kiểu này, nhưng cách viết vẫn giúp giữ quy tắc nhất quán khi chuyển thuật toán sang ngôn ngữ khác.

### 3.4. Vết chạy từng bước

Với `A = [2,4,4,4,7,9,12]` và `target = 4`:

| Bước | `left` | `right` | `mid` | `A[mid]` | Cập nhật |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 7 | 3 | 4 | `right = 3` |
| 2 | 0 | 3 | 1 | 4 | `right = 1` |
| 3 | 0 | 1 | 0 | 2 | `left = 1` |
| Kết thúc | 1 | 1 | — | — | Vị trí đầu tiên `A[i] >= 4` là `1` |

Thuật toán không dừng ngay khi thấy `4` ở vị trí `3`, bởi đề bài đang yêu cầu **lần xuất hiện đầu tiên**. Muốn trả về một vị trí bất kỳ có giá trị bằng mục tiêu, có thể dùng dạng nhị phân khác dừng khi khớp; tuy nhiên dạng đó không mặc nhiên cho kết quả đầu tiên khi có phần tử trùng.

### 3.5. Vì sao thuật toán đúng và kết thúc?

**Khởi tạo:** trước khi bắt đầu, không có vị trí `i < 0` và cũng không có vị trí `i >= n`; bất biến đúng.

**Duy trì:**

- Nếu `A[mid] < target`, vì mảng đã sắp, mọi `A[i]` với `i <= mid` cũng nhỏ hơn `target`. Gán `left = mid + 1` không bỏ sót vị trí hợp lệ.
- Nếu `A[mid] >= target`, mọi `A[i]` với `i >= mid` đều lớn hơn hoặc bằng `target`. Gán `right = mid` vẫn giữ lại `mid`, vốn có thể là vị trí đầu tiên.

**Kết thúc:** trong mỗi vòng `left < right`, chỉ số `mid` thỏa `left <= mid < right`; cập nhật luôn làm khoảng hẹp hơn ít nhất một phần tử. Vì độ dài khoảng là số nguyên không âm, vòng lặp kết thúc với `left == right`. Bất biến khi ấy cho biết mọi phần tử trước `left` nhỏ hơn mục tiêu, còn mọi phần tử từ `left` trở đi lớn hơn hoặc bằng mục tiêu. Kiểm tra bằng nhau tại chỉ số tìm được sẽ phân biệt **có** hay **không có** khóa.

## 4. Đếm chi phí: tại sao nhị phân là `O(log n)`?

Gọi `m` là số vị trí còn cần xét. Mỗi vòng chọn phần tử giữa và giảm khoảng còn lại xuống không quá khoảng một nửa:

```text
Ban đầu:    n vị trí
Sau 1 vòng: nhiều nhất khoảng n/2 vị trí
Sau 2 vòng: nhiều nhất khoảng n/4 vị trí
...
Sau k vòng: nhiều nhất khoảng n/2^k vị trí
```

Khi khoảng còn rất ít phần tử, vòng lặp kết thúc. Số vòng trong trường hợp xấu tỉ lệ với `log₂(n+1)`, nên:

- **Thời gian trường hợp xấu:** `O(log(n+1))`, thường viết `O(log n)` cho `n >= 2`.
- **Bộ nhớ phụ của bản lặp:** `O(1)`, chỉ cần vài biến chỉ số.
- **Nếu so sánh khóa tốn `C`:** thời gian có thể tăng tới `O(C log(n+1))` trong mô hình giả định truy cập chỉ số `O(1)`.
- **Nếu cài đệ quy:** có thể dùng `O(log n)` ngăn xếp lời gọi; bản lặp tránh phần bộ nhớ này.

Tìm kiếm tuyến tính có thời gian `O(n)` trong trường hợp xấu và có thể dừng ngay ở đầu. Tìm kiếm nhị phân dạng “gặp bằng nhau thì trả về” cũng có thể dừng ở giữa ngay bước đầu; riêng thuật toán `lower_bound` ở trên tiếp tục để xác định **biên đầu tiên**, nên thường cần số vòng theo bậc logarit dù đã gặp một giá trị bằng.

| Tiêu chí | Tuyến tính | Nhị phân trên mảng đã sắp |
| --- | --- | --- |
| Cần sắp xếp trước? | Không | Có, theo đúng quy tắc so sánh |
| Cần truy cập vị trí giữa nhanh? | Không | Có để đạt thời gian logarit |
| Số bước trường hợp xấu | `Θ(n)` | `Θ(log(n+1))` đối với dạng tìm biên |
| Thời gian khi so sánh `O(1)` | `O(n)` | `O(log(n+1))` |
| Bộ nhớ phụ bản lặp | `O(1)` | `O(1)` |
| Dễ dùng trên linked list/stream? | Có | Không hiệu quả nếu chỉ có truy cập tuần tự |
| Khi có phần tử trùng | Dễ trả vị trí đầu tiên theo hướng duyệt | Cần chọn rõ trả bất kỳ, đầu tiên hay cuối cùng |

Các ký hiệu `O` trong bảng là chi phí **tìm kiếm trên dữ liệu đã có**. Chúng chưa bao gồm chi phí phải sắp xếp dữ liệu ban đầu hoặc duy trì thứ tự khi cập nhật.

## 5. Những yêu cầu biểu diễn thường bị bỏ quên

### 5.1. Danh sách liên kết: tìm “giữa” không miễn phí

Danh sách liên kết đơn có dạng:

```text
head -> [2] -> [4] -> [7] -> [9] -> [12] -> null
```

Các nút không được truy cập trực tiếp bằng chỉ số như mảng. Muốn đọc nút thứ `i` từ `head`, có thể cần `Θ(i)` bước đi theo con trỏ. Bởi vậy, dù dữ liệu **đã sắp xếp**, một thuật toán tìm nhị phân “mỗi bước lấy nút giữa” không có thời gian `O(log n)` trên danh sách liên kết thông thường.

Trong một cách triển khai ngây thơ luôn đếm từ đầu danh sách để tìm giữa mỗi khoảng, số bước duyệt con trỏ của trường hợp bất lợi có thể là `Θ(n)` cho cả cuộc tìm. Theo thư viện C++, `std::lower_bound` trên iterator chỉ đi tới kế tiếp có thể dùng `O(log n)` **phép so sánh** nhưng tới `O(n)` **lần tăng iterator**. Nói “ít phép so sánh” không đồng nghĩa “ít thời gian truy cập dữ liệu”.

Nếu bài toán cần tìm kiếm có thứ tự thường xuyên nhưng không cần mảng liên tiếp, **cây tìm kiếm cân bằng** có thể hỗ trợ tìm trong `O(log n)` bước trên các nút. Như vậy, yêu cầu hiệu năng ảnh hưởng cả lựa chọn **cấu trúc biểu diễn**.

### 5.2. Mảng đã sắp xếp: đọc nhanh nhưng cập nhật có thể đắt

Để duy trì mảng luôn sắp xếp tăng:

1. Dùng `lower_bound` tìm chỉ số chèn phù hợp trong `O(log n)` lần so sánh.
2. Dời các phần tử phía sau sang phải để nhường chỗ, thường mất `O(n)` thời gian trong trường hợp xấu.
3. Ghi phần tử mới và tăng kích thước.

Tổng chi phí chèn vào giữa mảng động vẫn là **`O(n)` trường hợp xấu**, bất kể việc tìm vị trí bằng nhị phân nhanh đến đâu. Xóa một phần tử cũng thường cần dịch phần tử về trái trong `O(n)` trường hợp xấu. Mảng động có thể phải cấp phát lại khi chèn làm vượt dung lượng; phép nối cuối mảng có `O(1)` **khấu hao**, nhưng thêm cuối **không giữ thứ tự** nếu giá trị mới nhỏ hơn phần tử cuối.

Ví dụ, mảng `[2, 4, 7, 9]` chèn `5` cần tìm vị trí `2` rồi chuyển `7, 9` sang phải để được `[2, 4, 5, 7, 9]`. Số phần tử bị dời là một phần của chi phí.

### 5.3. Khóa và chỉ số sau khi sắp xếp

Giả sử bản ghi ban đầu là:

```text
Chỉ số gốc:  0          1          2
            (42, "A")  (15, "B")  (30, "C")
```

Sau sắp xếp tăng theo mã:

```text
Chỉ số mới:  0          1          2
            (15, "B")  (30, "C")  (42, "A")
```

Tìm nhị phân trả về **vị trí trong mảng sau sắp xếp**, không tự trả vị trí gốc. Nếu bài toán cần tham chiếu ổn định đến bản ghi ban đầu, hãy lưu thêm `original_index` hoặc một định danh bất biến và tìm lại qua định danh ấy.

```python
records = [(42, "A"), (15, "B"), (30, "C")]
indexed = [
    (key, original_index, payload)
    for original_index, (key, payload) in enumerate(records)
]
indexed.sort(key=lambda item: item[0])

# indexed = [(15, 1, "B"), (30, 2, "C"), (42, 0, "A")]
# Tìm mã 30 trong indexed sẽ cho original_index = 2.
```

**Cẩn thận với số bản sao và định danh:** đối với mảng bản ghi lớn, tạo phiên bản được sắp xếp và giữ thêm chỉ số gốc sẽ tiêu tốn bộ nhớ. Nếu đối tượng được chia sẻ qua tham chiếu, sắp xếp hoặc sao chép danh sách tham chiếu không đồng nghĩa sao chép sâu nội dung các đối tượng.

### 5.4. Dữ liệu trùng và khóa so sánh không thống nhất

Nhị phân có thể trả kết quả sai hoặc thiếu rõ ràng nếu quy tắc thứ tự khác quy tắc truy vấn. Những tình huống cần đặc tả gồm:

- Mảng được sắp **giảm dần** nhưng code giả định tăng dần.
- Sắp theo `name` nhưng tìm theo `id`; thứ tự theo `name` không cho phép loại nửa phạm vi dựa trên `id`.
- Dữ liệu có nhiều phần tử trùng khóa; yêu cầu là lấy **một**, **đầu tiên**, **cuối cùng** hay **toàn bộ**.
- Bộ so sánh thay đổi quy tắc chữ hoa/chữ thường, ngôn ngữ, `null` hoặc số thực đặc biệt.
- Phần tử bị sửa khóa sau khi sắp mà không sắp lại.

Ví dụ, mảng `[3, 8, 2, 10]` chưa sắp xếp. Nhị phân tìm `2` có thể kiểm tra phần tử giữa `8`, bỏ nửa bên phải và bỏ mất vị trí chứa `2`. Trường hợp này không phải lỗi tối ưu hóa, mà là **vi phạm tiền điều kiện của thuật toán**.

## 6. Các biến thể nhị phân thường dùng trên mảng

### 6.1. `lower_bound` và `upper_bound`

Khi mảng sắp không giảm:

- `lower_bound(x)`: chỉ số đầu tiên `i` sao cho `A[i] >= x`.
- `upper_bound(x)`: chỉ số đầu tiên `i` sao cho `A[i] > x`.
- Các chỉ số bằng `x`, nếu có, nằm trong đoạn nửa mở `[lower_bound(x), upper_bound(x))`.
- Số phần tử bằng `x` là `upper_bound(x) - lower_bound(x)`.

```python
def upper_bound(values: list[int], target: int) -> int:
    """Chỉ số nhỏ nhất i mà values[i] > target, hoặc len(values)."""
    left, right = 0, len(values)

    while left < right:
        mid = left + (right - left) // 2
        if values[mid] <= target:
            left = mid + 1
        else:
            right = mid

    return left


data = [2, 4, 4, 4, 7, 9, 12]
first = lower_bound(data, 4)  # 1, dùng định nghĩa ở mục 3
after_last = upper_bound(data, 4)  # 4
assert after_last - first == 3
assert data[first:after_last] == [4, 4, 4]
```

Hai phép tìm biên mất `O(log(n+1))` thời gian nếu chỉ tính thao tác tìm biên. **Tạo lát cắt** `data[first:after_last]` tốn thêm thời gian và bộ nhớ tỉ lệ với số phần tử được sao chép; việc chỉ trả hai chỉ số thì không.

Trong Python, thư viện chuẩn `bisect` có `bisect_left` và `bisect_right` với ngữ nghĩa vị trí chèn tương ứng. Ví dụ:

```python
from bisect import bisect_left, bisect_right

data = [2, 4, 4, 4, 7, 9, 12]
assert bisect_left(data, 4) == 1
assert bisect_right(data, 4) == 4
```

Các hàm này **giả định dữ liệu đã được sắp xếp** theo thứ tự mà phép so sánh sử dụng; chúng không tự kiểm tra hoặc khôi phục bất biến sắp xếp.

### 6.2. Tìm vị trí chèn và tìm theo điều kiện đơn điệu

Nếu khóa `x` chưa có, `lower_bound(x)` vẫn hữu ích: đó là nơi có thể chèn `x` để giữ mảng sắp tăng. Một công dụng tổng quát hơn của nhị phân là tìm **ranh giới của một điều kiện đơn điệu**:

```text
Chỉ số:   0  1  2  3  4  5  6
P(i):     F  F  F  T  T  T  T
                    ^
            tìm vị trí True đầu tiên
```

Nếu có thể đánh giá `P(i)` trong `O(1)` và chắc chắn tồn tại một ngưỡng mà các giá trị trước là `False`, các giá trị sau là `True`, ta có thể tìm ngưỡng bằng cách chia đôi phạm vi. Điều quan trọng là **tính đơn điệu của kết quả kiểm tra**, không nhất thiết là “mảng chứa số và đã sắp xếp” theo nghĩa quen thuộc.

Tuy nhiên, nếu một lần kiểm tra `P(mid)` mất `O(f(n))`, tổng chi phí có thể là `O(f(n) log n)`. Không nên suy thời gian logarit chỉ từ số vòng lặp.

## 7. Đánh đổi theo tải công việc: tìm bao nhiêu, sửa bao nhiêu?

Lựa chọn thuật toán cần xét **toàn bộ vòng đời dữ liệu**. Đặt `n` là số phần tử, `q` là số lần tra cứu, và `u` là số lần chèn/xóa trong quá trình sử dụng. Bảng sau giả định khóa so sánh hằng số, không có cập nhật đồng thời và bỏ qua các hệ số triển khai.

| Phương án | Chuẩn bị dữ liệu | Mỗi lần tìm | Chèn/xóa điển hình | Khi nào đáng cân nhắc? |
| --- | --- | --- | --- | --- |
| Mảng chưa sắp + tìm tuyến tính | `O(1)` nếu dữ liệu đã có | `O(n)` xấu nhất | Thêm cuối `O(1)` khấu hao; xóa theo vị trí có thể `O(n)` nếu giữ thứ tự | Dữ liệu nhỏ, truy vấn ít, không muốn chi phí lập chỉ mục |
| Mảng sắp + tìm nhị phân | Sắp xếp thường `O(n log n)` | `O(log n)` | Chèn/xóa `O(n)` xấu nhất do dịch phần tử | Nhiều truy vấn, dữ liệu tương đối tĩnh, cần tìm theo thứ tự |
| Bảng băm | Xây dựng thường `O(n)` kỳ vọng theo giả định hàm băm và tải | `O(1)` kỳ vọng | `O(1)` kỳ vọng; đôi lúc rehash tốn nhiều | Tra cứu chính xác thường xuyên; không cần thứ tự khóa |
| Cây tìm kiếm cân bằng | Xây dựng từ chèn tuần tự `O(n log n)` xấu nhất | `O(log n)` xấu nhất | `O(log n)` xấu nhất | Cần cập nhật và truy vấn theo thứ tự/range thường xuyên |

Nếu dữ liệu **không thay đổi**, chi phí của `q` lần tìm tuyến tính có cận trên `O(qn)`; sắp xếp một lần rồi tìm nhị phân có chi phí thường được ước tính bằng `O(n log n + q log n)`. Khi `q` đủ lớn, chi phí sắp xếp ban đầu có thể được bù đắp. Nhưng **Big-O không cho một ngưỡng truy vấn chính xác**: cần đo với kích thước, phân bố khóa và phần cứng thật.

Nếu cập nhật liên tục, mảng đã sắp có thể phải trả thêm chi phí `O(un)` trong trường hợp xấu để duy trì thứ tự. Khi đó cấu trúc có thứ tự dựa trên cây hoặc một chỉ mục riêng có thể thích hợp hơn. Bảng băm giúp tìm nhanh theo khóa nhưng không mặc định cung cấp truy vấn khoảng `[a,b]` theo thứ tự.

### 7.1. Ví dụ thiết kế: tra cứu mã sản phẩm

Hệ thống có 200.000 mã sản phẩm, mỗi ngày thực hiện hàng triệu lượt tra cứu chính xác, nhưng danh mục cập nhật ít lần. Một **mảng bản ghi đã sắp theo mã** có thể là lựa chọn phù hợp nếu cần tiết kiệm cấu trúc chỉ mục và có thể xử lý cập nhật theo lô; tra cứu dùng nhị phân, cập nhật được gom và sắp lại theo lịch.

Nếu hệ thống cần cập nhật khóa liên tục và không cần duyệt thứ tự, **bảng băm** có thể phù hợp hơn. Nếu phải thường xuyên truy vấn tất cả mã trong một khoảng, **cây cân bằng** hoặc mảng đã sắp lại có lợi thế về thứ tự. Quyết định phụ thuộc cả thời gian tìm, chi phí duy trì thứ tự, dung lượng bộ nhớ và yêu cầu nhất quán.

### 7.2. Dữ liệu quá lớn và truy cập bộ nhớ

Theo word-RAM, một lần truy cập `A[mid]` là `O(1)`. Trên máy thực, nhị phân nhảy giữa các vị trí ở xa, có thể tạo nhiều lần trượt cache hoặc truy cập trang nhớ. Tìm tuyến tính trên mảng liên tiếp đọc tuần tự, thường tận dụng cache và cơ chế nạp trước hiệu quả hơn. Vì thế trên **mảng rất nhỏ**, tìm tuyến tính có thể nhanh hơn nhị phân về thời gian chạy thực tế dù có cận tiệm cận xấu hơn.

Nếu dữ liệu nằm trên đĩa hoặc hệ thống lưu trữ theo trang, chi phí I/O cần được phân tích riêng. Các cấu trúc như **B-tree/B+ tree** được thiết kế để giảm số lần truy cập trang khi dữ liệu lớn; chỉ đếm số phép so sánh trong RAM không mô tả đầy đủ chi phí.

## 8. Lỗi phổ biến và cách kiểm tra

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chạy nhị phân trên mảng chưa sắp | Kết luận sai “không có” hoặc trả vị trí không đúng | Xác minh tiền điều kiện sắp xếp theo đúng khóa |
| Dùng `low <= high` nhưng cập nhật sai biên | Lặp vô hạn hoặc bỏ sót phần tử cuối | Chọn nhất quán khoảng đóng hay nửa mở; chứng minh biên giảm |
| Giữ `right = mid - 1` trong thuật toán tìm `lower_bound` | Có thể bỏ mất chỉ số đầu tiên thỏa `A[i] >= x` | Dùng `[left,right)` và `right = mid` khi điều kiện đạt |
| Không kiểm tra kết quả bằng nhau sau `lower_bound` | Nhầm vị trí chèn với vị trí tìm thấy | Kiểm tra `i < n` và `A[i] == target` |
| Quên phần tử trùng | Kết quả “đầu tiên/cuối cùng” không được bảo đảm | Dùng `lower_bound`/`upper_bound` theo yêu cầu |
| Tìm theo khóa khác khóa đã sắp | Nhị phân loại trừ sai nửa mảng | Sắp và tìm với cùng quan hệ thứ tự |
| Sửa mảng khi đang tìm mà không đồng bộ | Bất biến sắp xếp hoặc phạm vi chỉ số có thể bị phá | Dùng snapshot, khóa hoặc cơ chế phiên bản phù hợp |
| Cho rằng linked list “sắp rồi” là tìm `O(log n)` | Bỏ qua thời gian đi tới nút giữa | Phân biệt số so sánh và chi phí truy cập ngẫu nhiên |
| Chỉ tính `O(log n)` mà bỏ tiền xử lý | Đánh giá thấp chi phí tổng thể | Tính xây dựng/sắp xếp, tìm, chèn/xóa và bộ nhớ |

### 8.1. Bộ ca kiểm thử tối thiểu

Một triển khai tìm kiếm nên có ít nhất các trường hợp:

```python
# Dùng linear_search, lower_bound, binary_search_first ở trên.
assert linear_search([], 1) == -1
assert linear_search([5], 5) == 0
assert linear_search([5], 7) == -1

assert binary_search_first([], 5) == -1
assert binary_search_first([5], 5) == 0
assert binary_search_first([5], 7) == -1
assert binary_search_first([1, 3, 5, 7], 1) == 0
assert binary_search_first([1, 3, 5, 7], 7) == 3
assert binary_search_first([1, 3, 5, 7], 4) == -1
assert binary_search_first([2, 2, 2, 2], 2) == 0
assert lower_bound([2, 2, 2, 2], 3) == 4
assert lower_bound([2, 2, 2, 2], 1) == 0
```

Những phép thử này kiểm tra mảng rỗng, mảng một phần tử, biên đầu/cuối, khóa không tồn tại và các khóa trùng. Với thuật toán nhị phân, chỉ kiểm thử mảng ngẫu nhiên có thể bỏ sót lỗi lệch một đơn vị (*off-by-one*) ở các biên.

## 9. Bài tập vận dụng

**Bài 1 — Chọn cách tìm.** Một chương trình nhận các sự kiện theo thứ tự đến, chưa có chỉ mục và chỉ thỉnh thoảng cần kiểm tra một mã. Tìm tuyến tính hay nhị phân có thể áp dụng ngay? Nếu muốn tìm nhị phân, cần thay đổi điều gì về biểu diễn?

**Bài 2 — Vết chạy.** Với mảng `[1, 3, 3, 3, 8, 11]`, hãy ghi các cặp `(left,right)` sau mỗi vòng `lower_bound(A, 3)` và trả chỉ số cuối.

**Bài 3 — Phần tử trùng.** Với cùng mảng trên, tính `lower_bound(3)`, `upper_bound(3)` và số phần tử có giá trị `3`.

**Bài 4 — Linked list đã sắp.** Vì sao không thể khẳng định tìm nhị phân chạy `O(log n)` thời gian trên linked list đơn chỉ có con trỏ `next`? Nếu vẫn dùng thuật toán `lower_bound` trên iterator chỉ đi tới, hãy phân biệt số so sánh và số lần dịch iterator.

**Bài 5 — Chi phí chèn.** Mảng động đã sắp có một triệu phần tử. Vì sao dùng nhị phân để tìm vị trí chèn không khiến toàn bộ phép chèn có thời gian `O(log n)`? Nêu trường hợp số phần tử cần dịch chuyển lớn.

**Bài 6 — Lưu chỉ số gốc.** Bạn muốn tìm theo điểm số bằng nhị phân nhưng vẫn báo vị trí bản ghi trước khi sắp xếp. Hãy đề xuất cách biểu diễn dữ liệu và chỉ ra phần chi phí bộ nhớ phát sinh.

**Bài 7 — Truy vấn theo khoảng.** Hãy mô tả cách trả số phần tử trong mảng sắp tăng có giá trị thuộc đoạn đóng `[a,b]` bằng hai lần tìm biên nhị phân, trong giả định `a <= b`.

<details>
<summary>Gợi ý đáp án</summary>

1. Tìm tuyến tính áp dụng ngay vì chỉ cần duyệt và so sánh. Để dùng nhị phân, cần dữ liệu được sắp theo đúng khóa truy vấn và có truy cập phần tử giữa hiệu quả (chẳng hạn lưu trong mảng có thứ tự hoặc xây dựng một chỉ mục phù hợp).
2. Ban đầu `(0,6)`; `mid=3` có giá trị `3` nên thành `(0,3)`; `mid=1` có giá trị `3` nên thành `(0,1)`; `mid=0` có giá trị `1` nên thành `(1,1)`. Trả `1`.
3. `lower_bound(3)=1`, `upper_bound(3)=4`, số lần xuất hiện là `4-1=3`.
4. Tìm nút giữa cần đi theo các liên kết nên không có truy cập ngẫu nhiên `O(1)`. Có thể chỉ cần `O(log n)` phép so sánh nhưng vẫn mất tới `O(n)` lần dịch iterator để tìm các vị trí giữa trong một cài đặt thông dụng.
5. Khi chèn gần đầu, có thể phải dời gần một triệu phần tử sang phải, tốn `Θ(n)` thời gian; nếu thiếu dung lượng còn có thể phải cấp phát lại.
6. Sắp các bản ghi dạng `(key, original_index, payload)` hoặc sắp mảng chỉ mục tham chiếu bản ghi gốc; tìm xong đọc `original_index`. Cần thêm vùng nhớ lưu chỉ mục và có thể cả mảng sắp phụ.
7. Tính `L=lower_bound(a)` và `R=upper_bound(b)`; số lượng là `R-L`. Hai tìm kiếm trên mảng có chỉ số `O(1)` cho tổng `O(log(n+1))`, nếu không sao chép các phần tử trong đoạn.

</details>

## 10. Ghi nhớ

**Tìm kiếm tuyến tính cần khả năng duyệt; tìm kiếm nhị phân cần cả thứ tự đã sắp và truy cập vị trí giữa hiệu quả.** Mảng cho phép đọc `A[i]` trong `O(1)` nên nhị phân có `O(log n)` bước so sánh với khóa nguyên thủy, trong khi linked list chỉ hỗ trợ di chuyển tuần tự nên không đạt cùng thời gian chỉ từ việc đã sắp xếp.

Khi chọn cách biểu diễn, hãy xem **dữ liệu có thường xuyên thay đổi không, có cần giữ vị trí gốc không, có khóa trùng không, bao nhiêu lần tra cứu, mỗi phép so sánh tốn bao nhiêu, và việc duy trì thứ tự phải trả giá gì**. Thuật toán tốt là thuật toán đáp ứng hợp đồng dữ liệu và tối ưu **tổng tải công việc**, chứ không chỉ có bước tìm kiếm nhanh nhất trên giấy.
