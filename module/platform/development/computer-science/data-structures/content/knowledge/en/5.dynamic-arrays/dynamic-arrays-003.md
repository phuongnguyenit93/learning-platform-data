# Thêm cuối khi còn chỗ và khi phải cấp phát lại

Một **mảng động (dynamic array)** trông giống mảng thông thường khi truy cập phần tử: biết chỉ số `i` thì lấy được `a[i]` trong O(1). Điểm khác biệt nằm ở khả năng **thêm phần tử vào cuối** dù số lượng phần tử tăng theo thời gian. Để làm được điều đó, mảng động giữ một vùng lưu trữ có thể chứa **nhiều phần tử hơn số đang sử dụng**. Khi vẫn còn ô trống, thao tác thêm cuối rất đơn giản; khi vùng lưu trữ đầy, cấu trúc phải mở rộng dung lượng và có thể phải chuyển toàn bộ phần tử sang vùng nhớ khác.

Bài học thuộc chương **Mảng động** trong mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, chú trọng bất biến, thao tác, độ phức tạp thời gian và bộ nhớ để chọn cấu trúc phù hợp. Chủ đề ở đây là hai trường hợp của thao tác **append / push_back**, từ đó giải thích vì sao ta thường ghi “**O(1) khấu hao**” dù có những lần thêm riêng lẻ mất **O(n)**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **size** (số phần tử đang có) với **capacity** (số ô đã dự trữ) và phát biểu bất biến `0 ≤ size ≤ capacity`.
2. Mô tả thao tác thêm cuối trong hai trường hợp: `size < capacity` và `size == capacity`.
3. Giải thích khi nào phải cấp phát lại, phần tử cũ có thể bị sao chép/di chuyển, và con trỏ/tham chiếu/iterator nào có nguy cơ mất hiệu lực.
4. Phân tích **O(1)** khi còn chỗ, **O(n)** trường hợp xấu nhất khi mở rộng, và **O(1) khấu hao** cho chuỗi thao tác với chiến lược tăng dung lượng theo cấp số nhân.
5. So sánh tăng dung lượng thêm một lượng cố định với tăng theo tỷ lệ, bao gồm đánh đổi giữa số lần cấp phát, lượng dữ liệu di chuyển và bộ nhớ dự trữ.
6. Dùng `append`, `reserve`, `size`, `capacity` đúng ý nghĩa trong các ví dụ Python, C và C++, rồi liên hệ với stack, queue và heap.

## 2. Hai con số cốt lõi: size và capacity

### 2.1. Phần tử thực sự tồn tại và ô dự trữ

Giả sử mảng động có ba phần tử A, B, C nhưng vùng lưu trữ đủ chỗ cho năm phần tử:

~~~text
size = 3
capacity = 5

Chỉ số ô:    0     1     2     3     4
           +-----+-----+-----+-----+-----+
Vùng nhớ:  |  A  |  B  |  C  |     |     |
           +-----+-----+-----+-----+-----+
           <----- size ---->
           <----------- capacity ------------>
~~~

- **size** (còn gọi `length`, `count` tùy API) là số phần tử *đang thuộc mảng*: ở đây bằng 3.
- **capacity** là số ô phần tử mà vùng lưu trữ **hiện tại đã dự trữ**: ở đây bằng 5.
- Hai ô cuối chưa phải phần tử logic của mảng. Đọc `a[4]` chỉ vì `capacity == 5` là sai nếu `size == 3`.
- Khi thêm D ở cuối, cấu trúc ghi D vào ô chỉ số 3 và tăng `size` lên 4; `capacity` vẫn là 5.

Mảng động cần bảo toàn:

\[
0 \le \text{size} \le \text{capacity}.
\]

Với mọi chỉ số logic `i`, chỉ được đọc/ghi phần tử `a[i]` nếu `0 ≤ i < size`. **Dung lượng dự trữ không phải số phần tử hợp lệ.**

### 2.2. Capacity không phải “RAM còn trống”

Khi `size == capacity`, ta nói **bộ đệm của chính mảng này đã đầy**. Điều đó không chứng minh rằng máy hết RAM. Thao tác tiếp theo *có thể* xin một vùng lưu trữ lớn hơn nếu bộ cấp phát cho phép.

Ngược lại, ngay cả khi `size < capacity`, bộ nhớ tổng thể của chương trình vẫn có thể gần hết. “Còn chỗ trong buffer” chỉ nói về **khả năng ghi thêm một phần tử vào vùng dự trữ hiện có** của mảng.

### 2.3. Ví dụ hình dung qua C++ vector

Trong C++, `std::vector` cung cấp riêng `size()` và `capacity()`:

~~~cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> numbers;
    numbers.reserve(5);  // Xin khả năng chứa ít nhất 5 phần tử.
    assert(numbers.size() == 0);
    assert(numbers.capacity() >= 5);

    numbers.push_back(10);
    numbers.push_back(20);
    numbers.push_back(30);

    assert(numbers.size() == 3);
    assert(numbers.capacity() >= 5);
    assert(numbers[2] == 30);
}
~~~

`reserve(5)` **không tạo ra năm phần tử có giá trị**; nó chỉ yêu cầu vùng lưu trữ đủ cho ít nhất năm phần tử. Cũng không được giả định `capacity() == 5`, vì thư viện có thể dự trữ nhiều hơn. `resize(5)` lại có ý nghĩa khác: nó **thay đổi số phần tử logic** thành năm, tạo thêm hoặc bỏ bớt phần tử theo quy tắc của kiểu dữ liệu.

Trong Python, kiểu `list` là mảng động ở mức triển khai thông dụng, nhưng API chuẩn không có `list.capacity()` hay `list.reserve()` tương đương trực tiếp. Vì vậy, ví dụ sử dụng Python `list` chỉ thể hiện thao tác thêm cuối, còn ví dụ về `capacity` thường dùng C++ hoặc mô hình giả lập.

## 3. Thêm cuối khi vẫn còn chỗ: O(1)

### 3.1. Thao tác chỉ cần một ô cuối

Cho trạng thái:

~~~text
Trước append("D"):
size = 3, capacity = 5

[A] [B] [C] [ ] [ ]
             ^   ^
             |   ô tại index = size sẽ được ghi tiếp
          phần tử cuối hiện có

Sau append("D"):
size = 4, capacity = 5

[A] [B] [C] [D] [ ]
~~~

Giả mã:

~~~text
append(x):
    if size < capacity:
        data[size] = x
        size = size + 1
        return success
~~~

Chỉ có hai việc chính: ghi phần tử vào ô tại chỉ số `size`, rồi tăng `size` lên một. Không cần chuyển các phần tử A, B, C đang có.

Với phần tử có chi phí ghi/di chuyển được coi là hằng số, số bước **không phụ thuộc số phần tử n**, do đó thời gian **O(1)**. Không có lý do để nói append mọi lúc O(n) chỉ vì mảng động *có khả năng* cấp phát lại ở những lần sau.

### 3.2. Bất biến trước và sau khi thêm

Giả sử trước khi thêm:

- `0 ≤ size < capacity`;
- các phần tử `data[0], ..., data[size-1]` là những phần tử hợp lệ theo đúng thứ tự đã thêm;
- ô `data[size]` nằm trong vùng dự trữ, sẵn sàng nhận phần tử mới theo cơ chế của kiểu dữ liệu.

Sau thao tác:

- `size' = size + 1`;
- `capacity' = capacity`;
- `data[size]` mang phần tử mới;
- các phần tử cũ không đổi vị trí tương đối và vùng chỉ số logic vẫn liên tiếp.

Điều kiện `size < capacity` là phần cần kiểm tra **trước khi ghi** vào vị trí mới. Nếu bỏ kiểm tra ở một triển khai tự quản lý bộ nhớ, thao tác có thể ghi ra ngoài vùng lưu trữ.

### 3.3. Truy cập và thêm cuối là hai phép toán khác nhau

Trong mảng động:

- `a[i]` (đã biết chỉ số hợp lệ) là **O(1)**;
- `append(x)` khi `size < capacity` là **O(1)**;
- chèn vào đầu hoặc giữa thường là **O(n)** do phải dịch phần tử;
- tìm một giá trị trong mảng chưa sắp, không có chỉ mục phụ, thường là **O(n)** ở trường hợp xấu nhất.

Cấu trúc hỗ trợ append nhanh **không** khiến mọi thao tác khác cũng nhanh như append. Đặc biệt, `append` không đồng nghĩa với `insert(0, x)`.

## 4. Khi mảng đã đầy: phải mở rộng dung lượng

### 4.1. Tình huống gây cấp phát lại

Giả sử `size == capacity == 4`:

~~~text
Trước append("E"):
size = 4, capacity = 4

Bộ đệm cũ:
+-----+-----+-----+-----+
|  A  |  B  |  C  |  D  |
+-----+-----+-----+-----+
    Không còn ô dự trữ.
~~~

Một cách triển khai phổ biến là **tăng dung lượng theo cấp số nhân**, chẳng hạn gấp đôi: `newCapacity = 2 × oldCapacity`. Khi đó, trong mô hình cấp phát vùng mới:

1. Tính dung lượng mới lớn hơn dung lượng cũ; kiểm tra phép nhân không tràn kích thước.
2. Xin một vùng lưu trữ đủ chỗ cho `newCapacity` phần tử.
3. Sao chép hoặc di chuyển `size` phần tử cũ sang vùng mới, giữ nguyên thứ tự logic.
4. Thêm phần tử mới tại vị trí `size`.
5. Chuyển mảng sang dùng vùng mới; cập nhật `size` và `capacity`; thu hồi vùng cũ khi đã an toàn.

~~~text
Bộ đệm cũ (capacity = 4):
[A] [B] [C] [D]
  |   |   |   |
  v   v   v   v
Bộ đệm mới (capacity = 8):
[A] [B] [C] [D] [E] [ ] [ ] [ ]
                    ^
                 Phần tử mới

Sau append("E"): size = 5, capacity = 8
~~~

**Lưu ý triển khai:** API cấp phát lại như `realloc` trong C *có thể* mở rộng vùng nhớ ngay tại chỗ nếu bộ cấp phát cho phép, nên không nhất thiết sao chép n phần tử trong **mọi** lần mở rộng thực tế. Nhưng nếu phải chuyển sang vùng mới, việc di chuyển các phần tử là cần thiết, và **trường hợp xấu nhất** của một lần append có thể là **O(n)**.

### 4.2. Vì sao có lần append mất O(n)?

Tại thời điểm đầy, mảng chứa n phần tử. Nếu phải chuyển sang vùng mới, thao tác cần xử lý n phần tử cũ và thêm một phần tử mới:

\[
T_{\text{append, full}}(n) = O(n) + O(1) = O(n).
\]

Nếu phần tử là kiểu có thao tác sao chép/di chuyển phức tạp, chi phí phải tính thêm theo chi phí xử lý **một phần tử**. Ví dụ, sao chép n đối tượng chứa tài nguyên lớn có thể đắt hơn sao chép n số nguyên. Phát biểu O(n) ở đây giả định thao tác sao chép/di chuyển một phần tử tốn O(1) trong mô hình xem xét.

Mặt khác, việc xin một vùng nhớ có kích thước lớn hơn cũng có chi phí và có thể **thất bại**. Một triển khai đúng cần giữ mảng cũ hợp lệ nếu mở rộng không thành công; không được tăng `size` khi phần tử mới thực tế chưa được lưu thành công.

### 4.3. Cấp phát lại khác thêm một phần tử vào vị trí cũ

Hai đường đi có trạng thái khác nhau:

| Điều kiện trước append | Cần vùng lưu trữ mới? | Có xử lý lại phần tử cũ? | Cập nhật |
| --- | --- | --- | --- |
| `size < capacity` | Không | Không | Ghi `data[size]`, tăng `size` |
| `size == capacity` | Thường mở rộng vùng dự trữ | Có thể cần di chuyển/sao chép n phần tử | Mở rộng an toàn, ghi phần tử mới, tăng `size` và `capacity` |

Đây là lý do không thể chỉ nhìn độ phức tạp của *một* thao tác riêng lẻ để quyết định tổng chi phí của hàng nghìn thao tác thêm.

## 5. Giả lập mảng động để quan sát các lần tăng dung lượng

Ví dụ Python dưới đây **mô phỏng** chiến lược gấp đôi capacity. Nó cố ý tạo một danh sách mới và sao chép thủ công để đếm lần chuyển phần tử, giúp thấy cơ chế; nó **không mô tả chính xác chính sách tăng dung lượng nội bộ của Python `list`**.

~~~python
class DemoDynamicArray:
    def __init__(self):
        self._storage = []
        self.size = 0
        self.capacity = 0
        self.copies = 0
        self.growth_events = []

    def append(self, value):
        if self.size == self.capacity:
            old_capacity = self.capacity
            new_capacity = 1 if old_capacity == 0 else 2 * old_capacity

            new_storage = [None] * new_capacity
            for i in range(self.size):
                new_storage[i] = self._storage[i]
                self.copies += 1

            self._storage = new_storage
            self.capacity = new_capacity
            self.growth_events.append(
                (old_capacity, new_capacity, self.size)
            )

        self._storage[self.size] = value
        self.size += 1

    def get(self, i):
        if not (0 <= i < self.size):
            raise IndexError("Chỉ số nằm ngoài các phần tử hợp lệ")
        return self._storage[i]

    def to_list(self):
        return self._storage[:self.size]


array = DemoDynamicArray()

for number in range(9):
    array.append(number)

assert array.size == 9
assert array.capacity == 16
assert array.copies == 15
assert array.get(8) == 8
assert array.to_list() == list(range(9))
assert array.growth_events == [
    (0, 1, 0),
    (1, 2, 1),
    (2, 4, 2),
    (4, 8, 4),
    (8, 16, 8),
]
~~~

Các bộ `(old_capacity, new_capacity, copies_this_time)` cho biết khi cấp phát lại đã có bao nhiêu phần tử cần chuyển:

| Lần mở rộng | Capacity cũ → mới | Số phần tử đang có cần chép | Phần tử kích hoạt |
| --- | --- | --- | --- |
| 1 | 0 → 1 | 0 | Phần tử thứ 1 |
| 2 | 1 → 2 | 1 | Phần tử thứ 2 |
| 3 | 2 → 4 | 2 | Phần tử thứ 3 |
| 4 | 4 → 8 | 4 | Phần tử thứ 5 |
| 5 | 8 → 16 | 8 | Phần tử thứ 9 |

Sau chín lần gọi append, số phần tử cũ đã sao chép tổng cộng là `0 + 1 + 2 + 4 + 8 = 15`. Ngoài ra còn chín lần ghi phần tử mới. Chi phí có những **đỉnh tăng vọt** tại lần thứ 2, 3, 5, 9; các lần còn chỗ thì rất rẻ.

Việc Python `list` có thể chứa `None` như một giá trị hợp lệ cũng cho thấy vì sao phải dựa vào **size**, không dựa vào việc ô nào có vẻ “rỗng”. Dãy `[None] * capacity` trong mô hình chỉ là cách tạo vùng lưu trữ giả lập; nó không làm cho các ô ở chỉ số từ `size` tới `capacity - 1` trở thành phần tử logic.

## 6. Vì sao append vẫn là O(1) khấu hao?

### 6.1. Phân biệt ba kiểu phát biểu độ phức tạp

- **O(1) khi còn chỗ:** mỗi lần append không cần mở rộng có chi phí hằng số.
- **O(n) trường hợp xấu nhất:** một lần append vào mảng đầy có thể phải xử lý n phần tử cũ.
- **O(1) khấu hao:** trong một **chuỗi dài** các lần append với chiến lược tăng dung lượng theo tỷ lệ cố định lớn hơn 1, tổng chi phí của n lần append là O(n), tức chi phí bình quân *theo chuỗi thao tác* có bậc O(1).

**Khấu hao (amortized) không có nghĩa một lần append bất kỳ luôn nhanh**. Nó cũng không nhất thiết là “thời gian kỳ vọng” theo xác suất. Phân tích khấu hao có thể đưa ra giới hạn cho mọi chuỗi thao tác thỏa giả định, không cần gán phân phối xác suất ngẫu nhiên cho dữ liệu.

### 6.2. Cộng toàn bộ chi phí khi capacity gấp đôi

Giả sử bắt đầu từ mảng rỗng có `capacity = 0`; lần đầu cấp chỗ cho một phần tử, những lần sau khi đầy thì gấp đôi capacity:

~~~text
Capacity sau mỗi lần mở rộng: 1, 2, 4, 8, 16, 32, ...
Số phần tử phải di chuyển:   0, 1, 2, 4,  8, 16, ...
~~~

Sau n lần append:

- Việc ghi chính các phần tử mới cần **n** lần, tổng **O(n)**.
- Số phần tử cũ phải di chuyển trong các lần mở rộng bằng một tổng hình học `1 + 2 + 4 + ...`, dừng ở lần mở rộng cuối cùng trước hoặc khi số phần tử đạt n.
- Tổng các lần di chuyển cũ **nhỏ hơn 2n** (cận trên thuận tiện; thực tế có thể nhỏ hơn).

Vì vậy, trong mô hình đếm ghi/chuyển từng phần tử:

\[
\text{Tổng công việc của }n\text{ lần append} < n + 2n = 3n.
\]

Suy ra tổng thời gian **O(n)**, và chi phí khấu hao mỗi lần là:

\[
\frac{O(n)}{n} = O(1).
\]

Cách diễn đạt “mỗi append chỉ thực hiện ba phép ghi” là **sai**. Có lần chỉ một phép ghi, có lần phải chuyển hàng nghìn phần tử; **tổng** trên n lần append mới được chặn bởi một hằng số nhân n. Chi phí cấp phát vùng mới cũng cần được xét theo mô hình; với tổng kích thước vùng cấp phát tăng hình học, phần chi phí tỷ lệ theo dung lượng vẫn cộng lại thành O(n).

### 6.3. Ví dụ chín lần append

Trong mô hình ở mục 5:

- Số phần tử mới được ghi: **9**.
- Tổng số phần tử cũ được chép qua các lần mở rộng: **15**.
- Tổng số thao tác ghi/chuyển phần tử: **24**.

Trung bình là `24/9 ≈ 2,67` thao tác trên mỗi append, dù riêng lần thứ 9 phải chuyển 8 phần tử cũ và ghi thêm phần tử mới. Với n lớn hơn, số lần cấp phát lại tăng chậm theo log n, trong khi các lần append không cần mở rộng tiếp tục chiếm phần lớn chuỗi thao tác.

### 6.4. Bất biến cần giữ trong lập luận

Chứng minh trên dựa vào những giả định cụ thể:

1. Capacity khởi đầu hữu hạn và tăng theo **hệ số cố định lớn hơn 1** khi đầy (ví dụ gấp đôi).
2. Mỗi lần append chỉ thêm **một** phần tử vào cuối.
3. Không có thao tác khác tùy ý buộc cấp phát lại liên tục, chẳng hạn cố tình thu nhỏ buffer sau mỗi lần thêm.
4. Chi phí xử lý một phần tử khi chép/di chuyển được coi là hằng số; nếu đối tượng lớn có sao chép tốn k thời gian, cần tính chi phí k.
5. Không vượt giới hạn cấp phát hoặc tràn số tính capacity.

Những giả định này giải thích sự khác nhau giữa **độ phức tạp của chính sách mở rộng** và **hiệu năng một thư viện cụ thể**.

## 7. Tăng dung lượng bao nhiêu là hợp lý?

### 7.1. Tăng cố định và tăng theo tỷ lệ

Có hai chiến lược điển hình:

**Chiến lược A — mỗi lần đầy chỉ tăng thêm d ô**, ví dụ thêm 10 ô.

~~~text
Capacity: 10, 20, 30, 40, 50, ...
~~~

Nếu d cố định và sau nhiều lần thêm phải chép toàn bộ phần tử cũ, số phần tử chuyển qua các lần mở rộng tăng như `d + 2d + 3d + ...`. Để thêm n phần tử, tổng chi phí chuyển có thể đạt **Θ(n²/d)**, tương ứng **Θ(n²)** khi d là một hằng số. Lúc đó chi phí khấu hao mỗi append không còn O(1) mà lên tới **Θ(n)**.

**Chiến lược B — mỗi lần đầy tăng theo hệ số g > 1**, ví dụ 1,5 lần hoặc 2 lần.

~~~text
Nếu g = 2: 1, 2, 4, 8, 16, ...
Nếu g ≈ 1,5: một dãy tăng tỷ lệ, có làm tròn dung lượng.
~~~

Các kích thước mở rộng tăng theo cấp số nhân, tổng số phần tử phải chuyển là O(n). Do đó append có **O(1) khấu hao**, với những giả định đã trình bày.

### 7.2. Đánh đổi giữa thời gian và bộ nhớ

| Cách tăng | Ưu điểm | Chi phí/đánh đổi |
| --- | --- | --- |
| Tăng thêm số ô cố định d | Dung lượng dự phòng sau mỗi lần mở rộng tương đối nhỏ | Mở rộng nhiều lần, tổng sao chép có thể Θ(n²) |
| Tăng gấp 1,5 lần | Thường giảm phần ô trống so với gấp đôi | Nhiều lần cấp phát/di chuyển hơn so với hệ số lớn hơn |
| Tăng gấp đôi | Ít lần cấp phát, lập luận khấu hao đơn giản | Vừa mở rộng có thể dư gần bằng số phần tử đang có |
| Dự trữ trước đủ dung lượng dự kiến | Hạn chế số lần cấp phát trong khoảng biết trước | Có thể giữ nhiều ô chưa dùng nếu dự đoán quá cao |

Không có một hệ số tăng là tối ưu tuyệt đối. Thư viện có thể dùng chính sách riêng theo phiên bản, nền tảng, bộ cấp phát, kích thước phần tử và giới hạn hệ thống. Không nên khẳng định Python `list` hay C++ `std::vector` **luôn** tăng đúng hai lần; gấp đôi ở trên là mô hình giảng dạy phổ biến để phân tích Big-O.

### 7.3. Dung lượng dự phòng có phải lãng phí?

Các ô dự phòng cho phép hàng loạt append sau đó **không phải cấp phát lại**. Đây là sự trao đổi: dành thêm bộ nhớ để giảm chi phí di chuyển dữ liệu và số lần xin vùng nhớ mới.

Nếu chỉ thêm phần tử và tăng capacity theo tỷ lệ cố định, capacity thường là **O(n)** so với n phần tử đang có. Với quy tắc gấp đôi bắt đầu từ 1, sau các lần append mà chưa xóa, `capacity < 2 × size` khi `size > 0`. Tuy nhiên, nếu mảng có nhiều lần **xóa** mà không thu nhỏ buffer, capacity có thể lớn hơn size rất nhiều. Ngoài ra, việc gọi `reserve` với dung lượng rất lớn cũng có thể tạo khoảng dự phòng lớn theo yêu cầu của chương trình.

Một lần cấp phát lại bằng vùng mới có thể tạm thời cần **cả buffer cũ lẫn buffer mới** trước khi thu hồi buffer cũ. Vì vậy, **đỉnh sử dụng bộ nhớ** khi mở rộng có thể cao hơn kích thước bộ đệm cuối cùng. Chi tiết phụ thuộc bộ cấp phát và kiểu phần tử, nhưng không được bỏ qua trong ứng dụng giới hạn RAM.

## 8. Dự trữ trước: reserve khác resize và append

Khi biết tương đối chính xác sẽ thêm k phần tử, có thể **dự trữ trước** để giảm những lần cấp phát lại.

~~~cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> data;

    data.reserve(1000);
    assert(data.size() == 0);
    assert(data.capacity() >= 1000);

    for (int i = 0; i < 1000; ++i) {
        data.push_back(i);
    }

    assert(data.size() == 1000);
    assert(data[999] == 999);
}
~~~

Sau khi `reserve(1000)` thành công, việc thêm 1000 phần tử số nguyên vào một `std::vector` rỗng không cần cấp phát lại do hết capacity. Tuy vậy, bản thân `reserve` **có thể phải cấp phát và chuyển các phần tử hiện có**. Nếu gọi `reserve` liên tục với dung lượng tăng quá chậm trước từng append, ta có thể làm hỏng lợi ích khấu hao của chính sách tự tăng theo tỷ lệ.

Phân biệt:

| Thao tác C++ vector | Thay đổi `size`? | Thay đổi `capacity`? | Mục đích |
| --- | --- | --- | --- |
| `push_back(x)` | Có, thêm một phần tử | Chỉ tăng khi cần | Thêm phần tử cuối |
| `reserve(k)` | Không | Có thể tăng, ít nhất k nếu k lớn hơn hiện tại | Dự trữ chỗ cho các lần thêm |
| `resize(k)` | Có, thành k | Có thể phải tăng nếu k vượt capacity | Thay đổi số phần tử hiện có |
| `clear()` | Có, về 0 | Thông thường capacity không giảm | Xóa toàn bộ phần tử logic |
| `shrink_to_fit()` | Không | Có thể giảm, yêu cầu không bắt buộc thư viện phải thực hiện | Đề nghị thu bớt vùng dự trữ |

**Lưu ý:** `resize(k)` với k lớn hơn size thực sự thêm các phần tử, có quy tắc khởi tạo; không thể dùng `reserve(k)` rồi đọc `data[k-1]` nếu chưa có đủ k phần tử logic.

## 9. Cài đặt minh họa bằng C với kiểm tra cấp phát

Đoạn C dưới đây dùng `realloc` để tăng vùng lưu trữ khi cần. Bộ cấp phát có thể mở rộng tại chỗ hoặc dời vùng nhớ, nhưng chương trình **luôn sử dụng con trỏ mà `realloc` trả về**. Để tránh làm mất dữ liệu cũ khi cấp phát thất bại, con trỏ mới được lưu vào biến tạm trước khi cập nhật mảng.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    int *data;
    size_t size;
    size_t capacity;
} IntVector;

bool int_vector_append(IntVector *v, int value) {
    if (v == NULL) {
        return false;
    }

    if (v->size == v->capacity) {
        size_t new_capacity;

        if (v->capacity == 0) {
            new_capacity = 1;
        } else {
            if (v->capacity > SIZE_MAX / 2) {
                return false;  /* Tránh tràn khi nhân đôi. */
            }
            new_capacity = 2 * v->capacity;
        }

        if (new_capacity > SIZE_MAX / sizeof *v->data) {
            return false;      /* Tránh tràn số byte cần cấp. */
        }

        int *new_data = realloc(
            v->data, new_capacity * sizeof *v->data
        );
        if (new_data == NULL) {
            return false;      /* Vùng cũ vẫn hợp lệ. */
        }

        v->data = new_data;
        v->capacity = new_capacity;
    }

    v->data[v->size] = value;
    ++v->size;
    return true;
}

int main(void) {
    IntVector v = {0};  /* data=NULL, size=0, capacity=0 */

    for (int i = 0; i < 9; ++i) {
        if (!int_vector_append(&v, i)) {
            free(v.data);
            return EXIT_FAILURE;
        }
    }

    bool ok = v.size == 9
           && v.capacity >= v.size
           && v.data[0] == 0
           && v.data[8] == 8;

    free(v.data);       /* Chỉ giải phóng một lần. */
    return ok ? EXIT_SUCCESS : EXIT_FAILURE;
}
~~~

Điểm cần hiểu:

1. `IntVector v = {0}` khởi tạo trạng thái mảng rỗng; `realloc(NULL, n)` với n dương hoạt động giống cấp phát mới.
2. Khi chưa đầy, hàm đi thẳng tới `v->data[v->size] = value`, không gọi `realloc`.
3. Khi đầy, hàm tăng capacity từ 0 lên 1, sau đó nhân đôi; cả phép nhân capacity và phép đổi sang số byte đều có kiểm tra tràn.
4. Nếu `realloc` thất bại và trả `NULL`, dữ liệu cũ vẫn còn; hàm báo thất bại, giữ `size` và `capacity` chưa đổi.
5. Nếu `realloc` thành công, con trỏ cũ không còn được dùng làm con trỏ vùng dữ liệu; chương trình giữ **giá trị trả về** từ `realloc`.
6. `free(v.data)` giải phóng buffer khi không cần dùng nữa; C không có cơ chế tự thu hồi vùng cấp phát kiểu `malloc/realloc`.

Đây là ví dụ cho kiểu `int`, nơi sao chép/di chuyển nội dung bộ nhớ phù hợp với cách `realloc` vận hành. Với C++ và các kiểu có constructor, destructor hoặc bất biến sở hữu tài nguyên, không được dùng `realloc` thay cho cơ chế tăng dung lượng của `std::vector<T>`: thư viện cần tạo, di chuyển/sao chép và hủy đối tượng đúng quy tắc của kiểu.

## 10. Cấp phát lại và hiệu lực của tham chiếu/con trỏ

### 10.1. Vì sao tham chiếu cũ có thể bị treo?

Nếu buffer cũ bị thay bằng buffer mới ở địa chỉ khác, con trỏ đang trỏ vào phần tử cũ sẽ trỏ tới vùng không còn là vị trí hợp lệ của phần tử đó. Đây là **pointer/reference invalidation**.

~~~text
Trước khi cấp phát lại:
pointer p
   |
   v
[10] [20] [30]   (buffer cũ)

Sau khi chuyển tới vùng mới:
[10] [20] [30] [40] [ ] [ ]   (buffer mới)
buffer cũ được thu hồi -> p không còn được phép giải tham chiếu
~~~

Với `std::vector`, khi `push_back` gây cấp phát lại, **mọi con trỏ, tham chiếu và iterator tới các phần tử cũ bị mất hiệu lực**. Khi `push_back` không gây cấp phát lại, các tham chiếu/con trỏ tới phần tử hiện có vẫn hợp lệ, nhưng iterator `end()` trước thao tác không còn hợp lệ.

~~~cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> v;
    v.reserve(4);
    v.push_back(10);
    v.push_back(20);

    const int* before = &v[0];
    v.push_back(30);  // Capacity còn đủ nên không cấp phát lại.
    assert(*before == 10);

    const auto old_capacity = v.capacity();
    v.resize(old_capacity);   // Lấp đầy capacity hiện có.
    v.push_back(99);          // Bắt buộc cần capacity lớn hơn.

    assert(v.capacity() > old_capacity);
    // Không sử dụng *before từ thời điểm đã có cấp phát lại.
}
~~~

Ví dụ không bao giờ giải tham chiếu `before` sau khi mảng đã mở rộng. Cũng không nên dựa vào việc một địa chỉ *trông vẫn giống cũ* để suy ra con trỏ chắc chắn còn hợp lệ: phải tuân theo quy tắc hiệu lực của API.

Trong Python, mã `a.append(x)` có thể làm vùng **các tham chiếu bên trong** list thay đổi, nhưng đó là chi tiết triển khai. Các tên Python tham chiếu tới **đối tượng list** không vì thế mà bị gắn sang list khác; danh tính đối tượng list vẫn giữ nguyên. Tránh mang quy tắc con trỏ thô của C/C++ áp lên tham chiếu đối tượng Python.

### 10.2. Chỉ số và con trỏ có đặc tính ổn định khác nhau

Một chỉ số `i` là vị trí logic, có thể được dùng lại để lấy `v[i]` sau khi buffer cấp phát lại **nếu i vẫn hợp lệ** và thứ tự phần tử không đổi. Nhưng một con trỏ thô tới `&v[i]` có thể không còn hợp lệ.

Ngược lại, nếu **chèn/xóa ở đầu hoặc giữa** thì chỉ số i có thể vẫn nằm trong phạm vi nhưng đã đại diện phần tử khác. Cấp phát lại và dịch chuyển thứ tự là hai nguyên nhân khác nhau cần xét khi giữ đường truy cập tới dữ liệu.

### 10.3. Không tự đoán capacity sau mỗi append

C++ `std::vector` đảm bảo hành vi và độ phức tạp theo hợp đồng thư viện, nhưng không quy định mọi triển khai phải dùng một hệ số tăng capacity cố định được công khai. Python `list` cũng có chính sách cấp phát riêng có thể thay đổi theo phiên bản/triển khai.

Vì vậy, khi cần biết chính xác số lần cấp phát, mức dùng RAM, hoặc độ trễ từng lần append, cần **đo trên môi trường thực tế**. Phân tích O(1) khấu hao là cơ sở thiết kế, không phải một bản ghi thời gian thực thi.

## 11. Thêm cuối khác những thao tác chỉnh sửa khác

### 11.1. Chèn ở đầu và chèn ở giữa

Khi muốn chèn X vào giữa `[A, B, C, D]`, chương trình thường phải chuyển nhiều phần tử sang phải, ngay cả khi capacity còn dư:

~~~text
Trước:
[A] [B] [C] [D] [ ] [ ]

Chèn X tại chỉ số 1:
[A] [X] [B] [C] [D] [ ]
        ^   ^   ^
      Các phần tử phía sau phải dời.
~~~

Vì vậy, **chèn tại vị trí i** có chi phí trường hợp xấu nhất **O(n)**. Nếu còn capacity, không phải cấp phát lại nhưng vẫn phải dịch phần tử. Xóa đầu/giữa cũng thường O(n) do dịch những phần tử còn lại sang trái.

### 11.2. Xóa cuối và thu nhỏ capacity

Xóa phần tử cuối thường chỉ cần giảm `size`, nên **O(1)** nếu không thu nhỏ buffer hoặc có thao tác hủy phần tử với chi phí hằng số. Nhiều thư viện **không tự động thu nhỏ capacity ở mọi lần xóa**, vì cấp phát lại liên tục sẽ gây nhiều chi phí không cần thiết.

Nếu một triển khai tăng gấp đôi khi đầy nhưng **thu nhỏ một nửa ngay khi size giảm còn một nửa capacity**, một cặp thao tác thêm rồi xóa ở gần ngưỡng có thể khiến buffer liên tục mở rộng–thu hẹp và sao chép lượng lớn phần tử.

Một chiến lược tự cài là dùng **ngưỡng tách biệt** (hysteresis): tăng khi đầy, chỉ thu nhỏ khi `size ≤ capacity/4`, rồi giảm capacity khoảng một nửa. Điều này tránh dao động tại một ngưỡng duy nhất, với điều kiện thiết kế và phân tích phù hợp.

### 11.3. Khi dùng queue, heap hoặc stack

Đặt thao tác đúng cấu trúc:

| Nhu cầu | Cấu trúc thường phù hợp | Liên hệ với mảng động |
| --- | --- | --- |
| **Stack LIFO**: thêm và lấy ở đỉnh | Mảng động hoặc stack chuyên dụng | `push` ở cuối O(1) khấu hao, `pop` cuối O(1) nếu không co bộ đệm |
| **Queue FIFO**: thêm cuối, lấy đầu | Deque, ring buffer, queue chuyên dụng | Dùng `pop(0)` trên mảng động thường O(n), dù `append` nhanh |
| **Binary heap**: thêm phần tử ưu tiên | Mảng động lưu cấu trúc heap | Ghi thêm cuối O(1) khấu hao, nhưng còn thao tác điều chỉnh heap `sift-up` O(log n) |
| **Danh sách liên kết**: nối nút đã biết | Các nút và liên kết | Chèn sau một nút đã biết có thể O(1) mà không dời cả dãy, nhưng truy cập theo chỉ số thường O(n) |
| **Bảng băm**: tra theo khóa | Bảng ô/bucket và chính sách mở rộng | Có thể có đợt cấp phát lại/tái băm O(n), nên cũng thường cần phân tích chi phí khấu hao |
| **Đồ thị**: danh sách kề | Mỗi đỉnh có thể giữ một mảng động các hàng xóm | Thêm một hàng xóm vào cuối có lợi từ append khấu hao, nhưng duyệt/tìm quan hệ có chi phí riêng |

Mảng động hỗ trợ hiệu quả phần **biểu diễn tuyến tính**. Nó không tự giải quyết bất biến FIFO của queue, ưu tiên cha–con của heap hay quan hệ giữa các đỉnh trong đồ thị.

## 12. Bảng chi phí thao tác cần nhớ

Gọi n = `size` tại thời điểm thao tác, c = `capacity`. Bảng giả định phần tử có chi phí xử lý hằng số, cách cài đặt phổ biến với vùng lưu trữ liên tiếp và tăng capacity theo tỷ lệ khi đầy.

| Thao tác | Điều kiện | Thời gian | Chi phí bộ nhớ/điểm cần chú ý |
| --- | --- | --- | --- |
| Đọc `a[i]` | `0 ≤ i < n` | **O(1)** | Không cần tìm từ đầu |
| Ghi đè `a[i]` | Chỉ số hợp lệ | **O(1)** | Có thể cần hủy/gán phần tử theo quy tắc kiểu |
| Thêm cuối | `n < c` | **O(1)** | Không cấp phát lại, size tăng 1 |
| Thêm cuối | `n == c` | **O(n)** xấu nhất | Có thể di chuyển n phần tử; cấp phát có thể thất bại |
| n lần thêm cuối liên tiếp | Capacity tăng theo tỷ lệ > 1 | **O(n)** tổng, **O(1) khấu hao/lần** | Bộ nhớ cho buffer **O(n)** nếu chỉ tăng và không reserve quá mức |
| Lấy/xóa cuối | Không co buffer | **O(1)** | Size giảm, capacity thường giữ nguyên |
| Chèn/xóa đầu hoặc giữa | n phần tử | **O(n)** xấu nhất | Dời các phần tử phía sau |
| `reserve(k)` tăng capacity | k > c | Có thể **O(n)** di chuyển phần tử cũ | Không làm size tăng; capacity ít nhất k |
| Duyệt toàn bộ | n phần tử | **O(n)** | Có tính cục bộ tốt ở nhiều triển khai |
| Tìm giá trị trong mảng chưa sắp | Không có chỉ mục phụ | **O(n)** xấu nhất | Random access O(1) không làm lookup theo giá trị O(1) |

**Ghi nhớ phân biệt:** `O(1) khấu hao` của append là kết luận về **nhiều thao tác dưới chính sách mở rộng**, không được thay bằng `O(1) xấu nhất`. Khi yêu cầu độ trễ cứng cho từng lần ghi, một lần mở rộng O(n) vẫn có thể là vấn đề lớn dù tổng thể tốt.

## 13. Tình huống áp dụng: thu thập bản ghi theo luồng

Một dịch vụ nhận khoảng một triệu mẫu cảm biến, mỗi mẫu là cặp `(timestamp, value)`, hầu hết chỉ được **thêm vào cuối**; sau đó ứng dụng có thể duyệt lại để tính thống kê.

Mảng động phù hợp vì:

- Thứ tự nhận mẫu được giữ khi append.
- Sau khi có n mẫu, đọc mẫu ở chỉ số i là O(1).
- Nhiều lần append liên tiếp có tổng chi phí O(n) khi capacity được tăng hợp lý.
- Duyệt tuần tự các ô lưu trữ thường thuận lợi cho cache, tùy biểu diễn phần tử.

Nhưng cần lựa chọn theo ràng buộc thực tế:

**Khi biết trước số lượng gần đúng:** dự trữ đủ chỗ một lần bằng API phù hợp để giảm khả năng các đợt cấp phát lại giữa quá trình thu nhận. Nếu ước lượng rất cao, vùng dự phòng có thể chiếm nhiều RAM.

**Khi ứng dụng có yêu cầu độ trễ nghiêm ngặt:** dù append khấu hao O(1), lần cấp phát lại có thể gây trễ lớn hoặc cần đỉnh bộ nhớ cao. Có thể cân nhắc dự trữ trước, lưu theo khối (segmented storage) hoặc thiết kế buffer vòng có giới hạn, tùy yêu cầu dữ liệu và giới hạn bộ nhớ.

**Khi dữ liệu thường xuyên bị xóa từ đầu:** nếu mỗi mẫu hết hạn phải xóa ngay bằng cách dịch toàn mảng, ta có thể tạo ra O(n) cho từng lần xóa. Một ring buffer/deque hoặc cơ chế quản lý chỉ số đầu có thể phù hợp hơn.

**Khi bản ghi là đối tượng lớn:** nếu mảng lưu trực tiếp đối tượng cần chuyển đắt đỏ, cân nhắc cách biểu diễn giúp giảm chi phí di chuyển và giữ các bất biến sở hữu/đời sống đối tượng.

Quyết định chọn mảng động phải xét **loại thao tác chủ đạo**, không chỉ việc số phần tử thay đổi.

## 14. Những hiểu lầm dễ mắc

**Hiểu lầm 1 — “Mảng động luôn tự có vô hạn chỗ.”** Mảng động tự xin thêm vùng lưu trữ khi cần, nhưng vẫn chịu giới hạn địa chỉ, RAM, bộ cấp phát và chính sách thư viện. Thao tác có thể thất bại.

**Hiểu lầm 2 — “Capacity bằng số phần tử.”** Size là số phần tử hợp lệ, capacity là số ô đã dự trữ. Chỉ số hợp lệ phải dựa vào size.

**Hiểu lầm 3 — “Mỗi append đều tốn O(1) tuyệt đối.”** Khi đầy, có thể phải di chuyển n phần tử; một lần append có thể O(n). Chỉ với chiến lược mở rộng thích hợp mới có bảo đảm O(1) **khấu hao**.

**Hiểu lầm 4 — “Khi đầy thì máy chắc chắn hết bộ nhớ.”** Đầy ở đây là buffer hiện tại hết chỗ, không phải toàn hệ thống hết RAM.

**Hiểu lầm 5 — “Mở rộng mảng luôn di chuyển dữ liệu.”** `realloc` có thể mở rộng tại chỗ; nhưng không có bảo đảm luôn làm được. Cần tính tới trường hợp chuyển vùng và mất hiệu lực con trỏ.

**Hiểu lầm 6 — “Mọi mảng động gấp đôi capacity theo đúng một công thức.”** Hệ số tăng và cách làm tròn phụ thuộc triển khai. Gấp đôi là mô hình để phân tích, không phải đặc tả chung của mọi thư viện.

**Hiểu lầm 7 — “Tăng thêm một ô mỗi lần cũng O(1) khấu hao.”** Nếu mỗi lần đầy chỉ tăng một lượng hằng số ô rồi chép toàn mảng, tổng chi phí n lần append có thể O(n²), mất bảo đảm khấu hao O(1).

**Hiểu lầm 8 — “reserve(100) tạo sẵn 100 phần tử để truy cập.”** `reserve` thay đổi dung lượng dự trữ, không thay đổi size. Muốn có phần tử logic phải append hoặc resize đúng cách.

**Hiểu lầm 9 — “Chỉ cần lưu con trỏ tới `vector[0]` là luôn an toàn.”** Một lần cấp phát lại có thể vô hiệu hóa con trỏ/tham chiếu/iterator cũ. Sau thay đổi cấu trúc cần kiểm tra quy tắc hiệu lực.

**Hiểu lầm 10 — “Append nhanh nên `pop(0)` cũng nhanh.”** Xóa đầu mảng động thường phải dịch phần tử và tốn O(n); FIFO nên cân nhắc queue/deque/ring buffer.

## 15. Bài tập vận dụng và lời giải gợi ý

### Bài 1. Phân biệt size với capacity

Cho mảng động có `size = 3`, `capacity = 8`, chứa lần lượt `[A, B, C]`. Sau hai lần `append(D)`, `append(E)`, hãy xác định size, capacity và số phần tử cũ phải di chuyển do cấp phát lại.

**Đáp án:** `size = 5`, `capacity = 8`; còn chỗ cả hai lần nên không cần cấp phát lại và không phải di chuyển phần tử cũ. Ô chỉ số 5, 6, 7 vẫn là dung lượng dự trữ, chưa phải phần tử logic.

### Bài 2. Theo dõi các lần mở rộng

Ban đầu `size = 0`, `capacity = 0`. Lần thêm đầu cấp capacity 1; những lần đầy tiếp theo gấp đôi. Sau **10 lần append**, capacity bằng bao nhiêu? Những lần append thứ mấy kích hoạt mở rộng?

**Đáp án:** mở rộng ở lần thứ **1, 2, 3, 5, 9**; capacity lần lượt **1, 2, 4, 8, 16**. Sau lần thứ 10: `size = 10`, `capacity = 16`.

### Bài 3. Đếm phép sao chép

Với chính sách gấp đôi của Bài 2, hãy tính tổng số phần tử **cũ** được sao chép nếu dùng phương án cấp vùng mới mỗi lần đầy, sau mười append.

**Đáp án:** `0 + 1 + 2 + 4 + 8 = 15` phần tử cũ. Cộng với mười lần ghi phần tử mới, có **25** lần ghi/chuyển phần tử theo mô hình đếm này. Không phải mỗi lần append đều có 2,5 lần ghi; đó là bình quân trên **chuỗi**.

### Bài 4. So sánh hai chính sách tăng

Một cách cài chỉ tăng capacity thêm 1 mỗi khi đầy. Cách khác nhân đôi capacity. Khi số phần tử tăng tới n, chính sách nào có tổng chi phí di chuyển phần tử thấp hơn về bậc tăng trưởng?

**Gợi ý:** tăng thêm 1 dẫn tới số phần tử cũ phải chuyển là `0 + 1 + ... + (n−1) = Θ(n²)`. Nhân đôi tạo tổng hình học `1 + 2 + 4 + ... = O(n)`. Do đó nhân đôi cho O(1) khấu hao trong các điều kiện đã nêu.

### Bài 5. Chọn công cụ C++ đúng mục tiêu

Cho:

~~~cpp
std::vector<int> v;
v.reserve(100);
~~~

Sau đó có thể đọc `v[50]` chưa? Nếu muốn tạo ra đúng 100 phần tử `int` ban đầu bằng 0 thì nên làm gì?

**Đáp án:** chưa thể đọc `v[50]` vì size vẫn là 0. Có thể dùng `v.resize(100, 0)`, hoặc thêm đủ 100 phần tử bằng `push_back`; cách thứ nhất trực tiếp tạo các phần tử, còn `reserve` chỉ dự trữ dung lượng.

### Bài 6. Tham chiếu giữ qua append

Một chương trình giữ `int* p = &v[0]` trỏ tới phần tử đầu của `std::vector<int> v`. Sau đó gọi `v.push_back(x)`. Có thể dùng `*p` ngay không?

**Đáp án:** cần xét liệu `push_back` có gây cấp phát lại không. Nếu **có**, các con trỏ/tham chiếu/iterator tới phần tử cũ mất hiệu lực; không được dùng `*p`. Nếu **không** cấp phát lại, con trỏ tới phần tử hiện có vẫn hợp lệ. Nếu cần bảo đảm nhiều lần thêm không cấp phát lại, dùng `reserve` một lần với dung lượng phù hợp trước khi lấy con trỏ, rồi tuân thủ giới hạn capacity.

### Bài 7. Thêm cuối hay hàng đợi?

Một hệ thống nhận sự kiện cuối danh sách, rồi liên tục xử lý và xóa sự kiện đầu tiên. Nếu dùng Python `list.append` để nhận và `list.pop(0)` để lấy, thao tác nào có thể là nút thắt khi n lớn?

**Đáp án:** `append` thường O(1) khấu hao, còn `pop(0)` thường O(n) do dời phần tử còn lại. Nếu thao tác FIFO là chủ đạo, `collections.deque` thường cho `append` và `popleft` O(1) phù hợp hơn.

### Bài 8. Xét giới hạn độ trễ

Ứng dụng cần giữ thời gian xử lý **mỗi** sự kiện trong một giới hạn cứng. “Mảng động append O(1) khấu hao” đã đủ để kết luận mọi lần thêm sẽ đáp ứng giới hạn chưa?

**Đáp án:** chưa. Lần gây cấp phát lại vẫn có thể O(n), nên cần xét mức n lớn nhất, chi phí di chuyển, đỉnh bộ nhớ, thời gian cấp phát và giải pháp dự trữ trước hoặc biểu diễn khác nếu đòi hỏi giới hạn độ trễ từng sự kiện.

## 16. Tổng kết

Mảng động duy trì **size** và **capacity** tách biệt:

- Khi `size < capacity`, append ghi vào `data[size]` rồi tăng size: **O(1)**.
- Khi `size == capacity`, cấu trúc cần mở rộng vùng lưu trữ; có thể phải sao chép/di chuyển n phần tử cũ: **O(n) trong trường hợp xấu nhất**.
- Nếu capacity tăng theo **tỷ lệ cố định lớn hơn 1** khi đầy, n lần append từ mảng rỗng có tổng thời gian **O(n)**, tức mỗi lần **O(1) khấu hao**.
- Dung lượng dự phòng giảm số lần mở rộng nhưng tốn bộ nhớ; cấp phát lại có thể làm mất hiệu lực con trỏ/tham chiếu tới phần tử cũ.
- `reserve` chuẩn bị dung lượng, `resize` thay đổi số phần tử logic, còn thêm/xóa giữa mảng có thể phải dịch dữ liệu.

Lựa chọn mảng động phù hợp khi bài toán thường **thêm cuối, duyệt theo thứ tự và truy cập theo chỉ số**. Để thiết kế đúng, luôn xét bất biến `0 ≤ size ≤ capacity`, kiểu thao tác chính, chính sách tăng dung lượng, rủi ro cấp phát lại và chi phí thời gian/bộ nhớ trong cả chuỗi thao tác.
