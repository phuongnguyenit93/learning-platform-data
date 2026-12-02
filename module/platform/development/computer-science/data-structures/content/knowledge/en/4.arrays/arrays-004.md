# Truy cập theo chỉ số và giới hạn của tìm kiếm theo giá trị

Mảng cho phép đọc phần tử tại một **vị trí đã biết** rất nhanh. Nhưng khi chỉ biết **giá trị cần tìm** mà không biết nó nằm ở đâu, chương trình thường phải lần lượt kiểm tra các phần tử. Hai yêu cầu “lấy phần tử ở chỉ số 4” và “tìm phần tử có giá trị 4” trông giống nhau trong cách diễn đạt, nhưng là hai bài toán khác nhau về thông tin đầu vào, thuật toán và độ phức tạp.

Bài học thuộc chương **Mảng** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng cấu trúc dữ liệu qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; đồng thời nghiên cứu bất biến, các thao tác cùng độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài này tập trung vào ưu thế truy cập theo chỉ số của mảng, giới hạn khi tìm theo giá trị và điều kiện để các cách tìm kiếm khác trở nên hiệu quả.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt **chỉ số**, **giá trị**, **khóa định danh** và **địa chỉ bộ nhớ**; không đồng nhất “giá trị x” với “vị trí x”.
2. Giải thích vì sao lấy `a[i]` ở chỉ số hợp lệ có chi phí **O(1)** trong mô hình mảng truy cập ngẫu nhiên.
3. Viết tìm kiếm tuyến tính; phân tích trường hợp tốt nhất, xấu nhất và bộ nhớ bổ sung.
4. Nhận biết giá trị trùng lặp, giá trị không tồn tại và điều kiện biên làm thay đổi kết quả của việc tìm kiếm.
5. Nêu đúng tiền điều kiện để dùng tìm kiếm nhị phân và vì sao việc sắp xếp cũng có chi phí.
6. Lựa chọn giữa quét tuyến tính, mảng đã sắp và chỉ mục theo khóa khi tần suất tìm kiếm hoặc cập nhật thay đổi.

## 2. Truy cập theo chỉ số: đã biết vị trí cần lấy

### 2.1. Chỉ số là một vị trí trong mảng

Một mảng gồm n phần tử có các vị trí thường được đánh số từ **0** tới **n − 1**. Trong Python và nhiều ngôn ngữ phổ biến, biểu thức `a[i]` yêu cầu phần tử tại chỉ số `i`:

~~~python
values = [12, 35, 18, 35, 42]

assert values[0] == 12  # Phần tử đầu tiên
assert values[3] == 35  # Phần tử thứ tư
assert len(values) == 5
~~~

Sơ đồ:

~~~text
Chỉ số:    0    1    2    3    4
         +----+----+----+----+----+
Giá trị: | 12 | 35 | 18 | 35 | 42 |
         +----+----+----+----+----+
                         ^
                         |
                       a[3] = 35
~~~

**Chỉ số** là vị trí; **giá trị** là nội dung ở vị trí đó. Việc `a[3] == 35` không nói gì về `a[35]`, và cũng không có nghĩa 35 chỉ xuất hiện một lần. Với mảng minh họa, giá trị 35 còn nằm ở chỉ số 1.

Giả sử ứng dụng có một danh sách điểm số. Câu hỏi “Điểm của phần tử thứ tư?” đã cho vị trí và chỉ cần truy cập `a[3]`. Câu hỏi “Có điểm số 35 không?” chưa cho vị trí; chương trình cần tìm vị trí nào có giá trị ấy.

### 2.2. Vì sao `a[i]` thường O(1)?

Với **mảng kiểu phần tử cố định, được lưu liên tiếp trong bộ nhớ**, địa chỉ của phần tử thứ i có thể tính theo:

\[
\text{address}(a[i]) = \text{base} + i \times \text{sizeOfElement}
\]

Trong đó `base` là địa chỉ phần tử đầu và `sizeOfElement` là kích thước mỗi phần tử tính bằng byte. Chương trình không cần đi qua các phần tử `a[0]`, `a[1]`, ... trước khi tới `a[i]`.

Ví dụ C:

~~~c
#include <assert.h>
#include <stddef.h>

int main(void) {
    int a[] = {12, 35, 18, 35, 42};
    size_t n = sizeof(a) / sizeof(a[0]);
    size_t i = 3;

    if (i < n) {
        assert(a[i] == 35);
        assert(&a[i] == a + i);
    }
    return 0;
}
~~~

Đây là **truy cập ngẫu nhiên (random access)** theo nghĩa có thể lấy phần tử ở một chỉ số bất kỳ mà không phải tuần tự đi qua các phần tử trước đó. Từ “ngẫu nhiên” ở đây **không** có nghĩa phần tử hoặc chỉ số được chọn bằng thuật toán tạo số ngẫu nhiên.

Trong phân tích thông thường, việc tính địa chỉ và đọc/ghi một phần tử có kích thước cố định gồm số bước không tăng theo n, nên được xem là **O(1)**.

> **Điều kiện quan trọng:** O(1) là chi phí thao tác truy cập khi chỉ số đã biết và hợp lệ. Nó không bao gồm việc *tìm ra chỉ số* từ một giá trị chưa biết vị trí, tải dữ liệu từ đĩa, chi phí mạng hoặc một phép toán tùy ý bên trong đối tượng.

### 2.3. Mảng động và mảng tham chiếu

Kiểu `list` của Python là **mảng động các tham chiếu đối tượng**. Các ô chứa tham chiếu được tổ chức để truy cập theo vị trí O(1), dù chính các đối tượng như chuỗi hay danh sách con có thể ở những vùng nhớ riêng.

~~~python
items = ["mảng", "stack", "đồ thị"]

assert items[1] == "stack"
items.append("cây")  # Thêm cuối thường O(1) khấu hao
assert items[3] == "cây"
~~~

Mảng động còn lưu dung lượng dự phòng và đôi lúc phải cấp phát lại khi mở rộng. Vì vậy, **thêm cuối O(1) khấu hao** không đồng nghĩa từng lần thêm đều mất thời gian O(1). Mặc dù vậy, lấy `items[i]` ở chỉ số hợp lệ vẫn O(1) theo mô hình độ phức tạp của danh sách Python.

### 2.4. Chỉ số hợp lệ và chỉ số âm

Với mảng n phần tử được đánh số từ 0, chỉ số không âm hợp lệ phải thỏa:

\[
0 \le i < n
\]

Với n = 5, `a[5]` **không** phải phần tử thứ sáu có thể đọc được. Python ném `IndexError` khi chỉ số vượt phạm vi; trong C, đọc `a[5]` với mảng chỉ có năm phần tử là truy cập ngoài biên và có thể gây **hành vi không xác định (undefined behavior)**.

~~~python
values = [12, 35, 18, 35, 42]
i = 5

if 0 <= i < len(values):
    print(values[i])
else:
    print("Chỉ số nằm ngoài mảng")
~~~

**Riêng Python**, chỉ số âm cho phép đếm từ cuối: `values[-1]` trả về 42, `values[-2]` trả về 35. Đây là quy ước của Python; không nên áp dụng nó cho mảng C. Trong C, `a[-1]` không có nghĩa là phần tử cuối mảng, và với `a` ở trên việc truy cập đó là không hợp lệ.

Bất biến hữu ích khi duyệt mảng trong ngôn ngữ đánh số từ 0: **trước mỗi lần đọc `a[i]`, i phải nằm trong phạm vi phần tử được phép truy cập**.

## 3. Tìm theo giá trị: chưa biết vị trí cần lấy

### 3.1. “Tìm giá trị x” có thể mang nhiều nghĩa

Cho mảng:

~~~text
Chỉ số:      0   1   2   3   4   5
Giá trị:     8   3   8   5   1   8
~~~

Các câu hỏi khác nhau:

| Câu hỏi | Kết quả ví dụ | Thao tác cần làm |
| --- | --- | --- |
| `a[2]` là gì? | `8` | Lấy theo chỉ số đã biết |
| Có giá trị `8` không? | `True` | Kiểm tra sự tồn tại |
| Chỉ số đầu tiên có `8` là gì? | `0` | Tìm lần xuất hiện đầu |
| Những chỉ số nào chứa `8`? | `[0, 2, 5]` | Tìm mọi lần xuất hiện |
| Có bao nhiêu phần tử bằng `8`? | `3` | Đếm số lần xuất hiện |
| Vị trí cuối cùng có `8` là gì? | `5` | Tìm lần xuất hiện cuối |

Cùng một mảng nhưng **loại kết quả** và **khi nào thuật toán được dừng** sẽ khác nhau. Nếu cần chỉ biết *có hay không*, ta có thể dừng ngay khi gặp một giá trị trùng. Nếu cần *mọi vị trí*, thường phải xét toàn bộ mảng.

### 3.2. Giá trị không quyết định được chỉ số

Chẳng hạn:

~~~python
a = [8, 3, 8, 5, 1, 8]

assert a[3] == 5
assert a.index(8) == 0
assert a.index(3) == 1
~~~

Không có công thức tổng quát dạng “chỉ số bằng giá trị” hoặc “chỉ số bằng giá trị chia cho một hằng số” đối với một mảng tùy ý. Mảng có thể có **giá trị trùng lặp**, **giá trị âm**, chuỗi, đối tượng phức tạp và khoảng trống bất kỳ trong miền giá trị.

Ngay cả khi giá trị là số nguyên, việc lấy `a[x]` chỉ hỏi về **vị trí x**; nó không có nghĩa “hãy tìm phần tử có giá trị x”. Ngoại lệ chỉ xuất hiện khi bài toán cho thêm một bất biến đặc biệt, ví dụ mảng được thiết kế sao cho `a[i] == i`; không thể suy ra bất biến đó từ khái niệm mảng.

## 4. Tìm kiếm tuyến tính trên mảng chưa sắp

### 4.1. Thuật toán tìm phần tử đầu tiên

**Tìm kiếm tuyến tính (linear search)** đi qua lần lượt các phần tử từ trái qua phải cho tới khi gặp giá trị cần tìm hoặc hết mảng.

~~~python
def find_first(values, target):
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1

scores = [7, 9, 6, 9, 8]

assert find_first(scores, 9) == 1
assert find_first(scores, 8) == 4
assert find_first(scores, 10) == -1
assert find_first([], 9) == -1
~~~

Hàm trả `-1` khi không tìm thấy, vì `-1` nằm ngoài miền **chỉ số không âm** 0..n−1 mà hàm quy ước trả về. Nếu dùng Python, hãy chú ý: `values[-1]` vốn là truy cập phần tử cuối, nên **không dùng trực tiếp `values[find_first(...)]` trước khi kiểm tra kết quả**.

Diễn tiến khi tìm giá trị 6:

~~~text
Mảng:       [7, 9, 6, 9, 8]
Chỉ số:      0  1  2  3  4
So sánh:    7? 9? 6?
             x  x  ✓
Kết quả: chỉ số 2, sau 3 phép so sánh.
~~~

Nếu giá trị cần tìm không có mặt, chẳng hạn 10, thuật toán phải kiểm tra đủ năm vị trí mới có thể kết luận không tìm thấy.

### 4.2. Độ phức tạp thời gian

Gọi n là số phần tử của mảng.

- **Tốt nhất: O(1)** — phần tử đầu tiên đã khớp, chỉ cần một phép so sánh.
- **Xấu nhất: O(n)** — phần tử ở cuối hoặc hoàn toàn không tồn tại, phải kiểm tra n phần tử.
- **Trung bình: O(n)** dưới giả định thông dụng rằng vị trí cần tìm phân bố tương đối đều trên n vị trí. Nếu đích xuất hiện đúng một lần với vị trí đồng đều, số phép so sánh trung bình là \((n+1)/2\).
- **Bộ nhớ phụ: O(1)** — chỉ cần chỉ số và một số biến tạm, ngoài bộ nhớ đầu vào.

Những kết luận trên xét **chi phí so sánh một phần tử với target là O(1)**. Với so sánh chuỗi dài hay đối tượng có phép `==` phức tạp, chi phí mỗi lần so sánh còn phụ thuộc kích thước và quy tắc của giá trị.

### 4.3. Nếu cần tất cả vị trí hoặc số lần xuất hiện

Một lần xuất hiện đầu tiên không đồng nghĩa chỉ có một lần xuất hiện:

~~~python
def find_all(values, target):
    return [
        i
        for i, value in enumerate(values)
        if value == target
    ]

values = [8, 3, 8, 5, 1, 8]

assert find_all(values, 8) == [0, 2, 5]
assert find_all(values, 9) == []
assert sum(value == 8 for value in values) == 3
~~~

Hàm `find_all` **luôn duyệt toàn bộ mảng O(n)**, và trả về k vị trí nên cần **O(k)** bộ nhớ cho kết quả. Trong trường hợp mọi phần tử đều khớp, k = n và bộ nhớ kết quả là O(n). Nếu chỉ cần đếm, ta có thể duyệt với một biến đếm O(1) bộ nhớ phụ.

### 4.4. Bất biến vòng lặp của tìm kiếm tuyến tính

Tại đầu vòng lặp có chỉ số i trong hàm `find_first`, ta đã kiểm tra mọi vị trí từ 0 tới i−1 và chưa gặp giá trị cần tìm. Đây là **bất biến vòng lặp**.

- **Khởi tạo:** trước lần đầu, i = 0; chưa có phần tử nào cần chứng minh.
- **Duy trì:** nếu `a[i]` không bằng target, vùng đã kiểm tra được mở rộng thêm phần tử i mà vẫn không chứa target.
- **Kết thúc:** nếu gặp target thì i là **chỉ số khớp đầu tiên**; nếu hết mảng thì không có chỉ số nào khớp.

Bất biến giải thích **tính đúng đắn**, trong khi Big-O giải thích **chi phí**. Một thuật toán nhanh nhưng trả vị trí sai khi có giá trị trùng vẫn không giải quyết đúng yêu cầu.

## 5. Giới hạn căn bản khi mảng không sắp và không có chỉ mục

Giả sử mảng chưa sắp chứa n giá trị, và thuật toán chỉ có thể kiểm tra một giá trị tại một vị trí mỗi lần. Nếu chưa xem vị trí cuối cùng, liệu có thể khẳng định chắc chắn rằng **không có target**?

Không. Vị trí chưa xem có thể chứa target. Hai mảng có thể giống hệt nhau ở mọi vị trí thuật toán đã kiểm tra nhưng khác nhau tại đúng một vị trí chưa kiểm tra — một mảng có target, mảng còn lại không. Vì vậy, để trả lời đúng trong trường hợp xấu nhất, thuật toán tra sự tồn tại bằng phép so sánh giá trị phải kiểm tra **Ω(n)** phần tử trên dữ liệu chưa có cấu trúc hỗ trợ thêm.

Đó là lý do tìm kiếm tuyến tính có O(n) trường hợp xấu nhất và về mặt bậc tăng trưởng là **tối ưu trong mô hình này**. Mảng hỗ trợ lấy phần tử bất kỳ trong O(1) **không** khiến việc tìm một phần tử *không biết vị trí* trở thành O(1).

Các giả định của kết luận phải được nói rõ:

- **Không có thứ tự đã biết:** nếu mảng được sắp theo tiêu chí phù hợp, có thể loại bỏ nhiều vị trí sau mỗi phép so sánh.
- **Không có chỉ mục phụ:** nếu đã xây dựng map từ giá trị/khóa sang vị trí, có thể tra cứu mà không quét toàn bộ mảng mỗi lần.
- **Không có thông tin đặc biệt về dữ liệu:** một miền giá trị nhỏ, vị trí suy ra từ công thức, hoặc thông tin phân bố đáng tin cậy có thể tạo phương án riêng.
- **Không tiền xử lý:** sắp xếp hoặc xây chỉ mục đều phải trả chi phí xây dựng, bộ nhớ và duy trì khi cập nhật.

Một giới hạn hữu ích khác là **chi phí đầu ra**: nếu có k vị trí khớp và cần trả đủ k vị trí, riêng việc tạo k kết quả đã cần ít nhất **Ω(k)** thời gian, dù tìm kiếm đã được hỗ trợ bằng chỉ mục.

## 6. Khi mảng đã sắp xếp: tìm kiếm nhị phân

### 6.1. Tiền điều kiện

**Tìm kiếm nhị phân (binary search)** tận dụng thứ tự để liên tục loại bỏ khoảng một nửa vị trí. Với mảng tăng dần, so sánh target với phần tử giữa cho phép quyết định tiếp tục ở nửa trái hay nửa phải.

~~~text
Mảng tăng dần: [2, 4, 7, 9, 13, 18, 22, 27, 31]
Chỉ số:        0  1  2  3   4   5   6   7   8

Tìm 22:
- Giữa chỉ số 4: 13 < 22  -> bỏ 0..4
- Giữa chỉ số 6: 22 == 22 -> tìm thấy tại 6
~~~

Điều kiện không chỉ là “mảng có vẻ tăng”. **Toàn bộ đoạn đang tìm phải được sắp đúng theo cùng quan hệ so sánh dùng trong thuật toán**. Nếu dữ liệu chưa sắp hoặc bị cập nhật làm sai thứ tự, kết quả có thể sai dù mã vẫn chạy.

### 6.2. Cài đặt trả về chỉ số đầu tiên

Bản cài dưới đây dùng khoảng tìm nửa mở `[left, right)` và tìm **vị trí đầu tiên có giá trị không nhỏ hơn target** (lower bound). Cách này xử lý trường hợp trùng lặp rõ ràng.

~~~python
def lower_bound(values, target):
    """Điều kiện: values đã được sắp theo thứ tự tăng dần."""
    left, right = 0, len(values)

    while left < right:
        mid = left + (right - left) // 2

        if values[mid] < target:
            left = mid + 1
        else:
            right = mid

    return left


def find_first_sorted(values, target):
    i = lower_bound(values, target)
    if i < len(values) and values[i] == target:
        return i
    return -1


a = [2, 4, 4, 4, 7, 9, 9, 13]

assert lower_bound(a, 4) == 1
assert find_first_sorted(a, 4) == 1
assert find_first_sorted(a, 9) == 5
assert find_first_sorted(a, 10) == -1
assert lower_bound(a, 10) == 7
~~~

Tại mỗi bước, khoảng chưa loại trừ thu hẹp xấp xỉ một nửa, nên thời gian tìm **O(log n)**; thuật toán dùng một số biến chỉ số nên bộ nhớ phụ **O(1)**. Với n = 1.000.000, số lần thu hẹp khoảng có bậc khoảng 20 thay vì có thể phải so sánh một triệu phần tử trong quét tuyến tính. Đây chỉ là so sánh số bước theo mô hình, không phải cam kết thời gian chạy thực tế.

**Bất biến cơ bản của `lower_bound`:** mọi vị trí trước `left` có giá trị nhỏ hơn target; mọi vị trí từ `right` trở đi có giá trị không nhỏ hơn target. Khi `left == right`, đó là vị trí chèn đầu tiên giữ thứ tự tăng dần. Vị trí này **có thể bằng n**, tức nằm ngay sau cuối mảng; phải kiểm tra phạm vi trước khi truy cập.

### 6.3. Dùng thư viện Python `bisect`

Python có thư viện chuẩn `bisect` cho mảng đã sắp:

~~~python
from bisect import bisect_left, bisect_right

a = [2, 4, 4, 4, 7, 9, 9, 13]

left = bisect_left(a, 4)
right = bisect_right(a, 4)

assert (left, right) == (1, 4)
assert a[left:right] == [4, 4, 4]

i = bisect_left(a, 5)
assert i == 4
assert i < len(a) and a[i] != 5
~~~

Hai hàm xác định khoảng nửa mở `[left, right)` chứa các phần tử bằng target trong mảng được sắp phù hợp. Việc xác định hai biên cần **O(log n)** phép so sánh; nếu cần **trả về k phần tử** hoặc tạo một lát cắt `a[left:right]`, chi phí xuất/sao chép k phần tử còn thêm **O(k)** thời gian và bộ nhớ.

Các phép `bisect` không tự kiểm tra mảng đã sắp hay chưa. `bisect_left` cũng có thể trả một vị trí chèn hợp lệ dù target không xuất hiện — vì vậy kiểm tra `i < len(a) and a[i] == target` trước khi khẳng định đã tìm thấy.

### 6.4. Chi phí tạo và duy trì thứ tự

Nếu mảng chưa sắp, chỉ để tìm một giá trị duy nhất, việc sắp xếp trước thường không đáng:

- **Sắp xếp bằng thuật toán so sánh thông dụng:** O(n log n).
- **Một lượt tìm kiếm nhị phân sau sắp xếp:** O(log n).
- **Tìm tuyến tính ngay trên mảng chưa sắp:** O(n).

Do đó, `sort + binary search` có tổng thời gian thường là **O(n log n)** cho một truy vấn, tệ hơn về bậc so với một lượt quét O(n). Sắp xếp trở nên hợp lý hơn khi **có nhiều truy vấn lặp lại** và có thể tái sử dụng trạng thái đã sắp.

Với một mảng đã sắp, **chèn hoặc xóa tại vị trí bất kỳ** vẫn có thể tốn O(n) do phải dịch phần tử; tìm được vị trí chèn bằng O(log n) không loại bỏ chi phí dịch chuyển. Một cấu trúc khác như **cây tìm kiếm cân bằng** có thể hỗ trợ tra và cập nhật theo khóa O(log n) trong trường hợp xấu nhất, nhưng không còn cùng lợi thế truy cập trực tiếp phần tử thứ i như mảng nếu cây không được tăng cường thông tin thứ hạng.

## 7. Dùng chỉ mục theo giá trị hoặc khóa để tra nhanh

### 7.1. Một map có thể dẫn từ giá trị tới vị trí

Nếu một tập dữ liệu ít thay đổi nhưng nhiều lần hỏi “giá trị x nằm ở đâu?”, ta có thể xây **chỉ mục phụ**:

~~~python
def build_positions_index(values):
    positions = {}

    for i, value in enumerate(values):
        positions.setdefault(value, []).append(i)

    return positions


a = ["cây", "mảng", "heap", "mảng", "queue"]
positions = build_positions_index(a)

assert positions["mảng"] == [1, 3]
assert positions.get("stack", []) == []
assert positions["heap"] == [2]
~~~

Chỉ mục dùng dictionary Python để ánh xạ mỗi **giá trị có thể băm** tới danh sách các vị trí xuất hiện. Với n phần tử:

- Xây chỉ mục: **O(n) kỳ vọng** cho n thao tác hash/map và thêm cuối danh sách, giả định tính hash/so sánh khóa O(1) trung bình.
- Bộ nhớ bổ sung: **O(n)** để giữ các vị trí và cấu trúc map.
- Tra danh sách vị trí ứng với một giá trị: **O(1) kỳ vọng** để lấy tham chiếu tới danh sách; đọc hoặc xuất k vị trí có thêm **O(k)** thời gian.
- Trường hợp xấu nhất của bảng băm có thể cao hơn do va chạm, tái băm hoặc hash/so sánh đắt đỏ.

Chỉ mục trên **không áp dụng trực tiếp cho giá trị không băm được** như `list` khi dùng chúng làm khóa dictionary trong Python. Cần chọn khóa được chuẩn hóa/biểu diễn phù hợp, hoặc dùng một phương pháp tìm kiếm khác.

### 7.2. Cập nhật mảng có thể làm chỉ mục sai

Chỉ mục vị trí phải luôn khớp mảng. Ví dụ:

~~~python
a = ["cây", "mảng", "heap", "mảng"]
positions = build_positions_index(a)
assert positions["heap"] == [2]

a.insert(0, "stack")

# Không được dùng positions cũ để kết luận.
assert a[2] == "mảng"
assert a[3] == "heap"

positions = build_positions_index(a)
assert positions["heap"] == [3]
~~~

Chèn ở đầu làm **mọi chỉ số cũ dịch sang phải một vị trí**, nên map `value -> [indices]` đã cũ. Xóa, sắp xếp lại hoặc thay giá trị cũng phải có quy tắc đồng bộ rõ ràng.

Nếu hệ thống cần tra bằng **ID bền vững**, thường hợp lý hơn khi dùng map `id -> record` và mảng chứa thứ tự các ID. Khi đó ID gắn với bản ghi, còn chỉ số phản ánh vị trí hiện tại trong danh sách. Tuy nhiên, xóa một ID khỏi mảng thứ tự vẫn thường là O(n); không có cấu trúc nào giải quyết mọi nhu cầu miễn phí.

### 7.3. Lúc nào dùng chỉ mục?

Hãy xét ba yếu tố:

1. **Số truy vấn:** nếu chỉ tra một hai lần, quét tuyến tính O(n) thường đơn giản và đủ tốt.
2. **Cập nhật dữ liệu:** nếu liên tục chèn đầu, xóa giữa, đổi thứ tự, chỉ mục vị trí dễ tốn công duy trì.
3. **Bộ nhớ:** lưu thêm map và danh sách vị trí cần O(n) bộ nhớ phụ, chưa kể metadata của bảng băm.

Với một mảng tĩnh tra lặp lại nhiều lần, chi phí xây chỉ mục có thể được bù lại. Với một tập dữ liệu thay đổi liên tục, cần đo chi phí xây lại hoặc cập nhật chỉ mục, không chỉ xem thời gian tra cứu.

## 8. Bảng đối chiếu thao tác và chi phí

| Thao tác trên n phần tử | Tiền điều kiện | Thời gian | Bộ nhớ bổ sung | Ghi chú |
| --- | --- | --- | --- | --- |
| Đọc `a[i]` | Chỉ số hợp lệ, cấu trúc hỗ trợ random access | **O(1)** | **O(1)** | Đã biết vị trí |
| Ghi `a[i] = x` | Chỉ số hợp lệ | **O(1)** | **O(1)** | Không tính chi phí sao chép đối tượng lớn tùy ngôn ngữ |
| Tìm lần đầu bằng quét tuyến tính | Không cần sắp xếp | **O(1)** tốt nhất; **O(n)** xấu nhất | **O(1)** | Dừng khi gặp phần tử khớp |
| Kiểm tra không tồn tại bằng quét | Không có chỉ mục/thông tin khác | **O(n)** | **O(1)** | Thường phải xem mọi phần tử |
| Tìm tất cả k vị trí bằng quét | Không cần sắp xếp | **O(n)** | **O(k)** cho kết quả | Có thể có k = 0 hoặc k = n |
| Tìm bằng tìm kiếm nhị phân | Mảng đã sắp đúng thứ tự | **O(log n)** | **O(1)** khi cài đặt lặp | Với phần tử trùng, chọn quy tắc lấy biên |
| Xuất k giá trị bằng hai biên nhị phân | Mảng đã sắp | **O(log n + k)** | **O(k)** nếu tạo bản sao kết quả | Biên tìm bằng nhị phân, sau đó xuất kết quả |
| Sắp xếp rồi tìm một lần | Mảng chưa sắp | **O(n log n)** thường gặp | Tùy thuật toán/thư viện sắp xếp | Không thể chỉ tính riêng O(log n) |
| Tạo map giá trị → vị trí | Khóa có thể băm phù hợp | **O(n)** kỳ vọng | **O(n)** | Chi phí tiền xử lý |
| Tra map đã xây | Chỉ mục còn đồng bộ | **O(1)** kỳ vọng cho truy cập mục | **O(1)** cho thao tác tra | Nếu trả k vị trí thì còn chi phí xuất k |
| Chèn/xóa đầu hoặc giữa mảng động | Không yêu cầu sắp | **O(n)** trường hợp xấu nhất | Thường **O(1)** phụ trợ ngoài tái cấp phát | Phải dịch phần tử, làm đổi chỉ số |

**Lưu ý đọc bảng:** thời gian được tính trong mô hình phổ biến với truy cập/chỉ số, hash và so sánh giá trị có chi phí cơ bản hợp lý. Khi mỗi giá trị là một chuỗi rất dài hoặc một đối tượng so sánh phức tạp, phải cộng thêm chi phí của phép so sánh. Các ký hiệu Big-O phân biệt **trường hợp tốt nhất**, **trường hợp xấu nhất**, **kỳ vọng** và **khấu hao**; không được đánh đồng chúng.

## 9. Các giới hạn thực tế khi so sánh giá trị

### 9.1. Giá trị trùng lặp

Một mảng có thể chứa nhiều giá trị bằng nhau. Nếu đề bài yêu cầu **vị trí đầu tiên**, hãy duyệt từ trái sang phải hoặc dùng `bisect_left` trên mảng sắp. Nếu yêu cầu **vị trí cuối**, tìm biên phải hoặc duyệt từ phải sang trái. Nếu cần **tất cả**, không được dừng ở lần khớp đầu.

Sắp xếp có thể làm thay đổi các chỉ số gốc. Nếu cần trả vị trí trong **mảng ban đầu**, hãy lưu kèm vị trí gốc trước khi sắp, hoặc xây chỉ mục phù hợp. Chỉ số sau sắp xếp không phải chỉ số trước sắp xếp.

### 9.2. Kiểu so sánh và khóa tra cứu

Trong Python, `==` do kiểu dữ liệu định nghĩa. Hai đối tượng khác nhau vẫn có thể so sánh bằng nhau theo nội dung. Nếu bài toán hỏi “cùng một đối tượng hay không”, câu hỏi đó khác với tìm `value == target`.

~~~python
a = [[1, 2], [3, 4]]
target = [1, 2]

assert a[0] == target
assert a[0] is not target
~~~

Ở hệ thống sản phẩm, “tìm sản phẩm có ID 42” và “tìm sản phẩm có tên 'Bút'” cũng khác nhau: ID có thể duy nhất, còn tên có thể trùng. Chọn rõ **khóa nào** dùng để tìm; nếu khóa không duy nhất, thuật toán phải quyết định trả một hay nhiều bản ghi.

### 9.3. Số thực và giá trị đặc biệt

Với số thực dấu phẩy động, một số phép tính có sai số biểu diễn:

~~~python
x = 0.1 + 0.2
assert x != 0.3
~~~

Nếu bài toán yêu cầu “gần bằng” theo một **ngưỡng sai số**, phép so sánh phải được thiết kế riêng. Không nên dùng tìm kiếm nhị phân hay hash map dựa trên quan hệ bằng nhau thông thường rồi mặc định rằng nó giải quyết bài toán gần bằng.

Giá trị `NaN` còn đặc biệt hơn: theo IEEE 754, phép so sánh bằng giữa NaN và chính nó cho kết quả sai. Vì vậy, nếu dữ liệu có NaN, cần nêu chính sách nhận diện riêng, ví dụ dùng `math.isnan`, và định nghĩa cách sắp xếp nếu muốn tìm nhị phân. Điều kiện “đã sắp” phải được hiểu theo **quan hệ thứ tự nhất quán** mà thuật toán thực sự dùng.

### 9.4. Dữ liệu đến từ đĩa hoặc mạng

Nếu mảng thực tế là một cột cơ sở dữ liệu, tệp trên đĩa hoặc vùng nhớ ngoài RAM, phép lấy `a[i]` có thể phát sinh I/O, tải trang nhớ hoặc lời gọi dịch vụ. Khi đó chi phí thực tế phụ thuộc cơ chế lưu trữ và bộ đệm, không chỉ số bước thuật toán trong RAM. Big-O O(1) cho một phép truy cập mảng **không** chứng minh thời gian phản hồi thực tế luôn cố định.

Mặt khác, quét tuần tự O(n) trên mảng liên tiếp đôi khi có lợi thế về tính cục bộ bộ nhớ/cache; tra một bảng băm O(1) kỳ vọng vẫn có thể phải truy cập một số vị trí rời rạc. Không nên chọn cấu trúc chỉ dựa vào ký hiệu Big-O, nhất là với dữ liệu nhỏ hoặc thao tác xảy ra ít.

## 10. Tình huống thực tế: danh sách bài học trong nền tảng học tập

Một nền tảng có 100.000 bài học. Mỗi bài có `lesson_id`, `title` và `duration`. Giao diện cần lấy bài ở vị trí thứ i trong một danh sách hiển thị; API cần mở bài theo ID; người dùng còn muốn tìm bài có tiêu đề nhất định.

**Yêu cầu A — đọc bài thứ i theo thứ tự hiển thị.** Mảng chứa các ID trong thứ tự hiển thị cho phép lấy ID ở `order[i]` O(1), với i hợp lệ. Nếu nội dung bản ghi lưu ở map ID → bài học, bước tra tiếp có chi phí O(1) kỳ vọng.

**Yêu cầu B — mở bài theo ID.** Không nên quét mảng 100.000 phần tử mỗi lần mở nếu hệ thống truy cập ID rất thường xuyên. Có thể dùng bảng băm `by_id` để tra ID O(1) kỳ vọng, với chi phí xây dựng và bộ nhớ phụ.

**Yêu cầu C — tìm theo tiêu đề.** Nếu tiêu đề trùng nhau, `title -> one_id` có nguy cơ ghi đè dữ liệu. Cần xác định có trả **danh sách ID** hoặc dùng một chỉ mục tìm kiếm phù hợp với tiêu chí như khớp chính xác, tiền tố hoặc tìm kiếm toàn văn. Mỗi loại truy vấn yêu cầu cơ chế khác nhau.

~~~python
lessons = [
    {"id": "DS-001", "title": "Mảng", "duration": 35},
    {"id": "DS-002", "title": "Stack", "duration": 25},
    {"id": "DS-003", "title": "Mảng", "duration": 45},
]

# Một mảng giữ thứ tự hiển thị; map hỗ trợ tra nhanh theo ID.
order = [lesson["id"] for lesson in lessons]
by_id = {lesson["id"]: lesson for lesson in lessons}

# Chỉ mục khác phục vụ tìm chính xác theo title (có thể trùng).
by_title = {}
for lesson in lessons:
    by_title.setdefault(lesson["title"], []).append(lesson["id"])

assert by_id[order[1]]["title"] == "Stack"
assert by_id["DS-003"]["duration"] == 45
assert by_title["Mảng"] == ["DS-001", "DS-003"]
~~~

**Bất biến khi cập nhật:**

1. Mỗi ID trong `order` phải có bản ghi tương ứng trong `by_id`.
2. ID duy nhất trong `by_id` phải xác định đúng một bài.
3. Các danh sách trong `by_title` phải phản ánh đúng tiêu đề hiện tại của các bản ghi.
4. Nếu cần tránh ID xuất hiện nhiều lần trong thứ tự hiển thị, `order` cũng phải duy trì tính duy nhất.
5. Khi thêm, xóa, đổi tiêu đề hay sắp thứ tự, cần cập nhật đồng bộ những chỉ mục liên quan.

Mô hình nhiều chỉ mục này phù hợp khi có các **kiểu truy cập khác nhau**. Tuy nhiên, việc tạo thêm chỉ mục làm tăng bộ nhớ và chi phí cập nhật. Nếu chỉ có vài chục bài và ít yêu cầu tra cứu, mảng cùng tìm kiếm tuyến tính có thể đơn giản hơn đáng kể.

## 11. Quy trình chọn phương án tìm kiếm

Hãy trả lời các câu hỏi theo thứ tự:

1. **Đầu vào đã cho chỉ số hay chỉ cho giá trị?** Nếu đã biết chỉ số hợp lệ, lấy `a[i]` O(1). Nếu chỉ có giá trị, cần thuật toán tìm.
2. **Mảng có thứ tự đáng tin cậy không?** Nếu không, quét tuyến tính là đáp án cơ bản. Nếu có, cân nhắc tìm kiếm nhị phân.
3. **Cần một kết quả hay toàn bộ kết quả?** Có giá trị trùng thì “trả chỉ số đầu tiên” khác “trả mọi chỉ số”.
4. **Bao nhiêu lần tìm, bao nhiêu lần cập nhật?** Nhiều tìm kiếm trên dữ liệu ít đổi có thể bù cho tiền xử lý sắp xếp hoặc xây map; dữ liệu thay đổi thường xuyên có thể làm chỉ mục tốn công đồng bộ.
5. **Giới hạn bộ nhớ là gì?** Tìm tuyến tính không cần cấu trúc phụ lớn; chỉ mục hash cần thêm O(n) bộ nhớ.
6. **Khóa có tính chất nào?** Khóa băm được, khóa có thứ tự toàn phần, khóa có thể trùng, hay yêu cầu so sánh gần bằng? Phương pháp phải thỏa đúng quan hệ so sánh.
7. **Kết quả phải duy trì ý nghĩa chỉ số gốc không?** Sắp xếp, chèn hoặc xóa mảng có thể thay đổi vị trí, dù ID bản ghi không đổi.

Một cách diễn đạt quyết định rõ ràng:

- “Có đúng một truy vấn trên mảng chưa sắp” → thường **quét tuyến tính O(n)**.
- “Mảng đã sắp, tra chính xác nhiều lần” → **tìm kiếm nhị phân O(log n)**.
- “Tra ID chính xác rất nhiều, dữ liệu ít thay đổi” → cân nhắc **bảng băm** với O(1) kỳ vọng cho lookup, đổi lấy tiền xử lý và bộ nhớ.
- “Truy vấn theo khoảng giá trị và cập nhật liên tục” → cân nhắc **cấu trúc có thứ tự** như cây tìm kiếm cân bằng, hoặc chỉ mục chuyên dụng.
- “Cần phần tử ưu tiên cao nhất” → **heap** phục vụ truy xuất cực trị; heap không tự cho tìm một giá trị bất kỳ nhanh.
- “Cần tìm mối quan hệ giữa các đối tượng” → đây là kiểu truy vấn của **đồ thị**, khác với tìm giá trị trong mảng.

## 12. Lỗi tư duy thường gặp

**Nhầm 1: “Truy cập mảng O(1), nên tìm một số trong mảng cũng O(1).”** Lấy theo chỉ số đã biết khác hoàn toàn với tìm chỉ số từ một giá trị chưa biết vị trí.

**Nhầm 2: “Giá trị là 7 thì cứ lấy `a[7]`.”** Giá trị của phần tử không phải chỉ số. Phần tử mang giá trị 7 có thể nằm ở bất kỳ vị trí nào hoặc không tồn tại.

**Nhầm 3: “Hễ dùng binary search là O(log n).”** Trước hết mảng phải có thứ tự phù hợp. Nếu phải sắp xếp từ đầu, phải tính cả chi phí sắp O(n log n).

**Nhầm 4: “Dữ liệu đã sắp thì việc chèn cũng O(log n).”** Tìm vị trí chèn có thể O(log n), nhưng dịch các phần tử trong mảng động để chèn vẫn thường O(n).

**Nhầm 5: “Hàm tìm thấy một chỉ số thì dữ liệu là duy nhất.”** Có thể có nhiều vị trí cùng giá trị. Phải nêu rõ yêu cầu lần đầu, lần cuối hay tất cả.

**Nhầm 6: “Lưu thêm map là miễn phí.”** Xây dựng map cần O(n) thời gian kỳ vọng và O(n) bộ nhớ; khi mảng thay đổi, các chỉ mục phụ có thể phải cập nhật hoặc xây lại.

**Nhầm 7: “Hàm tìm trả −1 có thể đưa ngay vào `a[-1]`.”** Trong Python, chỉ số `-1` có nghĩa là phần tử cuối. Phải kiểm tra kết quả tìm trước khi truy cập.

**Nhầm 8: “O(1) nhất định nhanh hơn O(n) trong mọi dữ liệu thực tế.”** Big-O mô tả bậc tăng trưởng. Với n nhỏ, việc quét liên tiếp đôi khi hiệu quả hơn việc xây/tra một chỉ mục; cần cân nhắc chi phí hằng số, tính cục bộ, bộ nhớ và tần suất truy vấn.

## 13. Bài tập vận dụng

### Bài tập 1 — Đọc chỉ số và tìm giá trị

Cho `a = [4, 7, 4, 9, 4]`. Hãy xác định: `a[3]`; chỉ số đầu tiên chứa giá trị 4; toàn bộ chỉ số chứa 4; và số lần xuất hiện của 8.

**Đáp án:** `a[3] == 9`; chỉ số đầu tiên có 4 là 0; các chỉ số là `[0, 2, 4]`; số lần xuất hiện của 8 là 0.

### Bài tập 2 — Số phép so sánh của tìm kiếm tuyến tính

Với mảng `[11, 6, 14, 2, 9]`, hãy đếm số phép so sánh nếu tìm tuần tự lần đầu các giá trị 11, 2 và 20.

**Đáp án:** 11 cần 1 phép so sánh; 2 cần 4 phép; 20 không có trong mảng nên cần 5 phép để kết luận không tìm thấy. Điều này tương ứng các trường hợp tốt nhất, trung gian và xấu nhất.

### Bài tập 3 — Phát hiện tiền điều kiện sai

Một bạn dùng `bisect_left([9, 2, 7, 4], 7)` rồi cho rằng đã tìm được vị trí của 7. Hãy chỉ ra lỗi và hai phương án xử lý.

**Đáp án:** mảng chưa sắp tăng nên không thỏa tiền điều kiện của `bisect_left`. Có thể quét tuyến tính ngay trên mảng gốc, hoặc sắp xếp theo thứ tự phù hợp trước rồi tìm nhị phân (nếu cần giữ chỉ số ban đầu, phải lưu lại chỉ số gốc).

### Bài tập 4 — Xây chỉ mục có trùng lặp

Viết mã tạo `positions` cho `a = ["A", "B", "A", "C", "B"]`, sao cho `positions["A"] == [0, 2]` và `positions["B"] == [1, 4]`. Chi phí xây và tra cứu là gì?

**Gợi ý đáp án:**

~~~python
a = ["A", "B", "A", "C", "B"]
positions = {}

for i, value in enumerate(a):
    positions.setdefault(value, []).append(i)

assert positions["A"] == [0, 2]
assert positions["B"] == [1, 4]
~~~

Xây mất O(n) thời gian kỳ vọng và O(n) bộ nhớ. Tra một mục của dictionary O(1) kỳ vọng; nếu cần xuất k chỉ số thì tính thêm O(k).

### Bài tập 5 — Chỉ mục trở nên cũ

Có `a = ["A", "B", "C"]` và map vị trí `{"A": 0, "B": 1, "C": 2}`. Sau `a.insert(0, "X")`, map có còn đúng không? Nếu không, cần sửa thành gì?

**Đáp án:** không. Chỉ số cũ đã dịch sang phải: map đúng phải có `{"X": 0, "A": 1, "B": 2, "C": 3}`. Nếu vị trí thường thay đổi, một map bền vững `id -> record` kết hợp mảng thứ tự ID có thể phù hợp hơn map `value -> index`.

### Bài tập 6 — Một triệu phần tử và nhiều truy vấn

Bạn có một triệu số nguyên không sắp. Chỉ cần tìm giá trị x **một lần**. Sau đó bài toán thay đổi: sẽ có **hàng trăm nghìn** truy vấn chính xác, còn mảng gần như không cập nhật. Hãy đề xuất hai phương án cho hai bối cảnh và nêu đánh đổi.

**Gợi ý:** với một truy vấn, quét tuyến tính O(n) đơn giản, không tốn bộ nhớ phụ lớn. Với rất nhiều truy vấn, cân nhắc xây map/set băm O(n) thời gian kỳ vọng và O(n) bộ nhớ để kiểm tra sự tồn tại O(1) kỳ vọng; nếu cần truy vấn theo khoảng giá trị, mảng sắp + tìm nhị phân có thể thích hợp hơn. Nếu cần mọi chỉ số gốc có giá trị x, chỉ mục phải lưu danh sách vị trí thay vì một vị trí duy nhất.

## 14. Tổng kết

**Truy cập theo chỉ số** trả lời “phần tử tại vị trí i là gì?” và, với mảng hỗ trợ truy cập ngẫu nhiên, có chi phí O(1) khi i đã hợp lệ. **Tìm kiếm theo giá trị** trả lời “giá trị x có ở đâu không?”; nếu mảng chưa sắp và không có thông tin hỗ trợ, quét tuyến tính cần O(n) trong trường hợp xấu nhất.

Có thể thay đổi chi phí tìm kiếm bằng việc bổ sung cấu trúc vào dữ liệu: **sắp xếp** để tìm nhị phân O(log n), hoặc **xây chỉ mục** để tra theo khóa hiệu quả hơn trong nhiều truy vấn. Nhưng cả sắp xếp lẫn chỉ mục đều cần chi phí ban đầu, bộ nhớ và công duy trì khi dữ liệu thay đổi.

Khi lựa chọn cách giải, cần xác định rõ **đầu vào là chỉ số hay giá trị**, **có trùng lặp hay không**, **mảng có được sắp hay không**, **tần suất tìm kiếm và cập nhật**, cùng **yêu cầu giữ nguyên thứ tự/chỉ số gốc**. Đó là cơ sở để chọn mảng, bảng băm, cây hay cấu trúc khác phù hợp với bài toán.
