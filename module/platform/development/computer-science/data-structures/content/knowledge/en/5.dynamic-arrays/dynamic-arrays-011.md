# Dọn các ô không còn dùng để tránh giữ đối tượng ngoài ý muốn

Trong **mảng động** (*dynamic array*), số phần tử đang sử dụng thường nhỏ hơn số ô đã cấp phát. Nhờ vùng dự phòng, thao tác thêm cuối có thể nhanh mà không phải cấp phát lại ở mỗi lần thêm. Nhưng nếu chương trình chỉ giảm biến **size** khi xóa phần tử mà **không dọn tham chiếu trong ô vừa trở thành không còn dùng**, đối tượng đã xóa về mặt logic vẫn có thể bị mảng giữ lại trong bộ nhớ.

Đây là một lỗi dễ bị bỏ sót: đọc các vị trí hợp lệ vẫn cho kết quả đúng, bất biến thứ tự vẫn đúng, nhưng ứng dụng sử dụng ngày càng nhiều bộ nhớ. Để hiểu và tránh lỗi, cần phân biệt **phần tử logic**, **ô lưu trữ vật lý**, **tham chiếu đến đối tượng** và **khả năng thu hồi bộ nhớ**.

Bài học thuộc chương **Mảng động** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Nội dung đi từ bất biến **size/capacity**, cách sửa **pop/remove/clear**, tới mô hình sở hữu bộ nhớ, chi phí phân bổ và cách kiểm tra hành vi thực tế. Những nguyên tắc này còn áp dụng khi dùng mảng làm vùng chứa cho **stack, queue, heap**, hoặc khi xử lý các tham chiếu trong **bảng băm, danh sách liên kết, cây và đồ thị**.

## 1. Size và capacity: một mảng, hai phạm vi

Một mảng động thường gồm:

- **buffer / slots**: vùng lưu trữ đã cấp phát.
- **size / length**: số phần tử **đang tồn tại về mặt logic**.
- **capacity**: số ô buffer có thể chứa trước khi phải mở rộng.

Giả sử **capacity = 6**, **size = 3**:

~~~text
chỉ mục      0         1         2         3         4         5
          ┌─────────┬─────────┬─────────┬─────────┬─────────┬─────────┐
buffer    │  A      │  B      │  C      │  trống   │  trống   │  trống   │
          └─────────┴─────────┴─────────┴─────────┴─────────┴─────────┘
          ◄──── 3 phần tử logic ────►◄──── 3 ô dự phòng ─────────────►

size = 3, capacity = 6
~~~

**Bất biến cơ bản** là **0 ≤ size ≤ capacity**. Với mảng động thông thường lưu các phần tử liên tiếp từ đầu buffer, các chỉ mục hợp lệ đối với người dùng là **[0, size)**. Những ô **[size, capacity)** nằm ngoài phạm vi phần tử logic. Chương trình không được trả chúng như phần tử còn tồn tại, dù ô đó vẫn có nội dung vật lý.

Với mảng chứa **tham chiếu đối tượng**, nên bổ sung bất biến:

> **Các ô chưa sử dụng không được giữ tham chiếu đến đối tượng đã bị loại khỏi cấu trúc.**

Một cách thực hiện là đặt tất cả ô **[size, capacity)** về **null/None** hoặc một trạng thái rỗng nội bộ. Khi cấu trúc cho phép lưu **None** như dữ liệu hợp lệ, **size**, chứ không phải kiểm tra nội dung ô có bằng None hay không, quyết định đâu là phần tử đang dùng.

## 2. Lỗi giữ đối tượng: giảm size nhưng quên xóa tham chiếu

Giả sử mảng chứa ba đối tượng lớn A, B, C; sau đó gọi **pop** để lấy C. Cách cài đặt thiếu bước dọn có thể xảy ra như sau:

~~~text
Trước pop:
size = 3
buffer: [ A ][ B ][ C ][   ][   ]
                      ▲
                 phần tử cuối

Sau pop sai:
size = 2
buffer: [ A ][ B ][ C ][   ][   ]
                  └────── ô này không còn thuộc mảng logic
                         nhưng vẫn chứa tham chiếu đến C

Sau pop đúng:
size = 2
buffer: [ A ][ B ][null][   ][   ]
~~~

Đoạn mã giả lỗi:

~~~python
def pop_buggy(self):
    if self._size == 0:
        raise IndexError("pop từ mảng rỗng")
    value = self._buffer[self._size - 1]
    self._size -= 1
    return value  # Quên dọn self._buffer[self._size].
~~~

Mảng **không còn hiển thị C** qua các chỉ mục 0 và 1, nhưng buffer vẫn có một đường tham chiếu đến C. Nếu người gọi bỏ cả giá trị trả về và không còn biến nào khác trỏ tới C, **C vẫn có thể còn sống chỉ vì ô thừa này**.

Điểm quan trọng là phân biệt:

1. **Xóa logic**: bỏ C khỏi tập các phần tử mà cấu trúc công bố.
2. **Bỏ tham chiếu**: xóa liên kết từ buffer tới C để cấu trúc không còn giữ C.
3. **Thu hồi bộ nhớ**: hệ quản lý bộ nhớ giải phóng đối tượng khi không còn lý do giữ nó.

Hai bước đầu thuộc trách nhiệm thiết kế cấu trúc. Bước thứ ba phụ thuộc ngôn ngữ, cơ chế sở hữu, bộ gom rác và các tham chiếu khác.

## 3. Vì sao một ô ngoài size vẫn giữ đối tượng sống?

Trong ngôn ngữ có cơ chế quản lý bộ nhớ tự động, bộ gom rác hoặc bộ đếm tham chiếu quan tâm tới **đường tham chiếu**, chứ không tự suy luận rằng “ứng dụng chỉ cho đọc những ô trước size”.

~~~text
                đối tượng DynamicArray
                        │
                        ▼
                 buffer/list gốc
                   │    │    │
                   ▼    ▼    ▼
                   A    B    C
                             ▲
                    ô 2 không còn dùng

size = 2, nhưng buffer[2] vẫn trỏ đến C.
~~~

Nếu mảng động tiếp tục tồn tại, buffer cũng tồn tại; C **vẫn có thể được truy cập thông qua tham chiếu nội bộ** và vì thế không đủ điều kiện thu hồi chỉ vì size đã giảm. Lỗi này thường gọi là **giữ đối tượng ngoài ý muốn** (*unintended object retention*), đôi khi được xem như một dạng **rò rỉ bộ nhớ logic**.

Nó khác với trường hợp cấp phát bộ nhớ thủ công rồi quên giải phóng hoàn toàn: ở đây vẫn có một tham chiếu “hợp lệ” ở cấp hệ quản lý bộ nhớ, nhưng tham chiếu **không còn cần thiết theo ngữ nghĩa ứng dụng**.

### Không được hứa rằng đặt null sẽ giải phóng RAM ngay

Đặt **buffer[index] = null** chỉ **loại bỏ một tham chiếu**. Đối tượng có thể vẫn được giữ bởi:

- Biến hoặc giá trị trả về ở phía người gọi.
- Một container khác, cache, callback, timer hoặc đối tượng đang tồn tại.
- Những phần tử còn hoạt động khác cũng trỏ tới chính đối tượng đó.
- Một view, iterator hoặc cấu trúc phụ trợ còn giữ buffer/đối tượng.

Ngay cả khi đối tượng đủ điều kiện thu hồi, **thời điểm thu gom không được bảo đảm** trong nhiều runtime. Bộ cấp phát cũng có thể giữ lại vùng nhớ đã giải phóng để tái sử dụng thay vì trả ngay cho hệ điều hành. Vì vậy, **dọn tham chiếu đúng** là một điều kiện quan trọng để tránh retention, nhưng **không phải cam kết bộ nhớ tiến trình giảm tức thì**.

## 4. Bất biến về phạm vi sống của phần tử

Đối với một mảng động lưu tham chiếu, một đặc tả rõ ràng có thể là:

| Phạm vi | Ý nghĩa | Bất biến đề xuất |
| --- | --- | --- |
| **0 ≤ i < size** | Ô chứa phần tử đang dùng | Được đọc/ghi qua API của mảng; giá trị tùy miền dữ liệu, kể cả None nếu cho phép. |
| **size ≤ i < capacity** | Ô dự phòng không có phần tử logic | Không giữ tham chiếu dữ liệu cũ; trong ví dụ đặt bằng None. |
| **size = 0** | Mảng rỗng logic | Không còn tham chiếu do mảng giữ tới phần tử từng bị xóa. |
| **size = capacity** | Buffer đầy | Lần append tiếp theo có thể phải mở rộng trước khi ghi. |

Đây là **bất biến của một thiết kế mảng động cụ thể**, không phải yêu cầu rằng mọi thư viện hay mọi bộ nhớ thô đều phải chứa các byte bằng 0. Với mảng chỉ chứa các số nguyên kiểu giá trị, việc xóa nội dung cũ không giúp bộ gom rác thu hồi một “đối tượng được trỏ tới” nếu không hề có tham chiếu. Trong C/C++, ô nhớ thô đã hết vòng đời đối tượng có thể còn mang bit cũ nhưng không có nghĩa một đối tượng vẫn tồn tại hợp lệ ở đó.

Mục tiêu thực chất là **không duy trì quyền sở hữu hoặc tham chiếu mạnh tới đối tượng không còn thuộc cấu trúc**.

## 5. Cài đặt pop đúng: lấy giá trị trước, dọn ô sau

Với mảng động có **size = n**, phần tử cuối nằm tại chỉ mục **n - 1**. Một cách cài đặt **pop** đúng là:

~~~python
def pop(self):
    if self._size == 0:
        raise IndexError("pop từ mảng rỗng")

    last_index = self._size - 1
    value = self._buffer[last_index]  # Giữ để trả lại người gọi.
    self._buffer[last_index] = None    # Bỏ tham chiếu của buffer.
    self._size -= 1
    return value
~~~

Các bước cần đi theo hợp đồng:

1. Kiểm tra **underflow** trước khi truy cập.
2. Lấy giá trị từ vị trí cuối hợp lệ.
3. Ghi **None** vào ô không còn dùng.
4. Giảm **size** và trả về giá trị.

Với giả định đọc/ghi ô mảng O(1), **pop cuối** là **O(1) thời gian**, **O(1) bộ nhớ phụ** khi không thực hiện thu hẹp capacity. Việc dọn ô chỉ thêm **một phép gán O(1)**.

**Vì sao giá trị được trả về vẫn hợp lệ?** Bởi biến cục bộ **value** giữ một tham chiếu trong lúc trả kết quả, và nếu người gọi nhận kết quả thì người gọi có thể tiếp tục sở hữu/tham chiếu đối tượng ấy. Mục tiêu của dọn ô là **mảng không giữ thêm một tham chiếu ngoài ý muốn**, không phải cưỡng ép hủy đối tượng mà người gọi vẫn cần.

## 6. Xóa ở giữa: dịch phần tử rồi dọn ô cuối cũ

Khi xóa phần tử tại vị trí **index**, mảng động giữ thứ tự thường cần dịch các phần tử phía sau sang trái. Trong quá trình đó, **ô cuối thuộc phạm vi cũ** có thể còn giữ tham chiếu đến phần tử đã được dời.

~~~text
Ban đầu:    size = 4
            [A][B][C][D][  ][  ]

Xóa B, dịch trái:
            [A][C][D][D][  ][  ]
                     └──────┘
                       D có hai tham chiếu trong buffer

Giảm size xuống 3 nhưng không dọn:
            [A][C][D][D][  ][  ]
                      phần tử   tham chiếu thừa
                      hợp lệ

Hoàn tất:
            [A][C][D][null][  ][  ]
            size = 3
~~~

Mã mẫu:

~~~python
def remove_at(self, index):
    if not (0 <= index < self._size):
        raise IndexError("index nằm ngoài phần tử đang dùng")

    removed = self._buffer[index]
    for i in range(index, self._size - 1):
        self._buffer[i] = self._buffer[i + 1]

    self._size -= 1
    self._buffer[self._size] = None  # Ô cuối cũ đã trở thành ô dự phòng.
    return removed
~~~

Khi chỉ giảm size mà quên dọn, **phần tử bị xóa ở giữa** không nhất thiết là đối tượng đang bị giữ bởi ô thừa: ở ví dụ này, ô thừa giữ **D**, không phải **B**. Phần tử D còn sống ở ô hợp lệ nên việc giữ thêm tham chiếu chưa chắc có hậu quả ngay, nhưng vẫn **phá bất biến ô dự phòng rỗng**. Các thao tác xóa/clear tiếp theo có thể khiến D bị giữ lại khi không còn phần tử logic nào cần nó.

Độ phức tạp của **remove_at** là **O(n - index)** thời gian trong trường hợp phải dịch nhiều phần tử và **O(1)** bộ nhớ phụ, ngoài giá trị trả về. Dọn ô cuối không đổi bậc phức tạp.

Nếu **không cần duy trì thứ tự**, một biến thể là thay phần tử cần xóa bằng phần tử cuối rồi dọn ô cuối:

~~~python
def remove_unordered(self, index):
    if not (0 <= index < self._size):
        raise IndexError("index không hợp lệ")

    removed = self._buffer[index]
    last = self._size - 1
    if index != last:
        self._buffer[index] = self._buffer[last]
    self._buffer[last] = None
    self._size -= 1
    return removed
~~~

**Xóa không giữ thứ tự** này là O(1) theo mô hình truy cập chỉ mục, nhưng có thể làm thay đổi vị trí của phần tử khác. Chỉ dùng nếu đặc tả cho phép; ví dụ thích hợp là một tập các phần tử không phụ thuộc vào thứ tự.

## 7. Clear và xóa nhiều phần tử: dọn đúng vùng còn sống

Với cấu trúc có **n** phần tử, viết **size = 0** là đủ để khiến API báo mảng rỗng, nhưng **không đủ** để bỏ các tham chiếu trong **n ô đang dùng trước đó**.

~~~python
# Lỗi retention:
def clear_buggy(self):
    self._size = 0

# Cách làm đúng khi buffer giữ tham chiếu:
def clear(self):
    for i in range(self._size):
        self._buffer[i] = None
    self._size = 0
~~~

**Clear** kiểu này tốn **O(n)** thời gian để dọn n ô, giữ nguyên **capacity**, và thường dùng **O(1) bộ nhớ phụ**. Nếu chọn thay cả buffer bằng buffer mới rỗng, ta có thể giải phóng quyền sở hữu với buffer cũ, nhưng chi phí cấp phát, chính sách capacity và việc còn view/tham chiếu đến buffer cũ phải được xét riêng.

Với thao tác xóa **m** phần tử cuối:

~~~python
def truncate(self, new_size):
    if not (0 <= new_size <= self._size):
        raise ValueError("new_size không hợp lệ")

    for i in range(new_size, self._size):
        self._buffer[i] = None
    self._size = new_size
~~~

Trường hợp này dọn **[new_size, old_size)**, tốn **O(old_size - new_size)** thời gian. Không cần xóa toàn bộ **capacity** ở mỗi lần pop hoặc truncate nếu đã duy trì bất biến rằng mọi ô dự phòng vốn rỗng.

Tương tự, **xóa một đoạn giữa** gồm *k* phần tử thường cần dịch phần đuôi sang trái rồi dọn **k ô cuối**; không thể chỉ thay size.

## 8. Ví dụ Python hoàn chỉnh: mảng động tự quản lý buffer

Python **list** đã là một kiểu mảng động cấp cao và tự xử lý tham chiếu khi dùng **pop**, **del**, **clear**. Ví dụ dưới đây **không thay thế Python list trong ứng dụng**, mà minh họa cách cài đặt riêng với **buffer được cấp phát dư** và phải tự giữ bất biến.

~~~python
class DynamicArray:
    def __init__(self, initial_capacity=4):
        if initial_capacity < 1:
            raise ValueError("initial_capacity phải >= 1")
        self._buffer = [None] * initial_capacity
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._buffer)

    def to_list(self):
        return self._buffer[:self._size]

    def append(self, value):
        if self._size == self.capacity:
            larger = [None] * (self.capacity * 2)
            for i in range(self._size):
                larger[i] = self._buffer[i]
            self._buffer = larger

        self._buffer[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop từ mảng rỗng")
        last = self._size - 1
        result = self._buffer[last]
        self._buffer[last] = None
        self._size -= 1
        return result

    def remove_at(self, index):
        if not (0 <= index < self._size):
            raise IndexError("index ngoài phạm vi")
        removed = self._buffer[index]
        for i in range(index, self._size - 1):
            self._buffer[i] = self._buffer[i + 1]
        self._size -= 1
        self._buffer[self._size] = None
        return removed

    def clear(self):
        for i in range(self._size):
            self._buffer[i] = None
        self._size = 0

    def assert_invariants(self):
        assert 0 <= self._size <= self.capacity
        assert all(
            item is None for item in self._buffer[self._size:]
        )


arr = DynamicArray(initial_capacity=2)
arr.append({"name": "A"})
arr.append(None)       # None là một phần tử logic hợp lệ.
arr.append({"name": "C"})  # Tăng capacity từ 2 lên 4.
assert len(arr) == 3 and arr.capacity == 4

last = arr.pop()
assert last == {"name": "C"}
arr.assert_invariants()
assert arr.to_list() == [{"name": "A"}, None]

first = arr.remove_at(0)
assert first == {"name": "A"}
assert arr.to_list() == [None]
arr.assert_invariants()

arr.clear()
assert len(arr) == 0 and arr.capacity == 4
arr.assert_invariants()
assert arr.to_list() == []
~~~

Phần **assert_invariants** nhằm kiểm tra **ô ngoài size không giữ tham chiếu** theo chính sách của lớp mẫu. **None** vẫn được phép xuất hiện trong vùng **[0, size)**; nếu chỉ kiểm tra buffer có None hay không, ta sẽ nhầm một phần tử hợp lệ là ô trống.

**Lưu ý quan sát vòng đời:** trong ví dụ, biến **last** và **first** vẫn giữ các đối tượng được trả về sau khi xóa. Việc **arr** không còn giữ chúng không ngăn người gọi tiếp tục sử dụng chúng. Đây là hành vi đúng, không phải retention của mảng.

## 9. Java: dọn tham chiếu trong Object[]

Với một mảng động tổng quát lưu phần tử trong **Object[]**, nguyên tắc tương tự. Một đoạn cài đặt đơn giản:

~~~java
import java.util.Arrays;
import java.util.NoSuchElementException;

public final class SimpleArray<T> {
    private Object[] elements = new Object[4];
    private int size = 0;

    public void add(T value) {
        if (size == elements.length) {
            elements = Arrays.copyOf(elements, elements.length * 2);
        }
        elements[size++] = value;
    }

    @SuppressWarnings("unchecked")
    public T removeLast() {
        if (size == 0) {
            throw new NoSuchElementException("Mảng rỗng");
        }
        int last = --size;
        T old = (T) elements[last];
        elements[last] = null; // Ngắt tham chiếu nội bộ.
        return old;
    }

    @SuppressWarnings("unchecked")
    public T removeAt(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException(index);
        }
        T old = (T) elements[index];
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }
        elements[--size] = null; // Dọn bản sao cuối sau khi dịch.
        return old;
    }

    public void clear() {
        Arrays.fill(elements, 0, size, null);
        size = 0;
    }
}
~~~

Các thao tác trên không yêu cầu giá trị **T** khác null. Một phần tử null trong phạm vi **[0, size)** là hợp lệ nếu API cho phép; slot ở ngoài phạm vi được làm sạch để không giữ đối tượng cũ.

Trong Java, các **tham chiếu mạnh** từ **Object[]** có thể giữ đối tượng sống đối với bộ gom rác. Việc gán **null** loại bỏ tham chiếu ấy. Đây là lý do một cài đặt mảng động cần dọn các slot khi xóa và dọn hàng loạt khi **clear**. Các thư viện chuẩn như **ArrayList** quản lý những chi tiết này bên trong API; người sử dụng nên gọi **remove/clear** theo hợp đồng thay vì tự sửa kích thước một bộ đệm nội bộ.

## 10. C++: kết thúc vòng đời phần tử khác với xóa số byte

Trong C++, một **std::vector<T>** sở hữu các phần tử **T** được xây dựng trong phạm vi **size**. Khi gọi **pop_back** hoặc **clear**, vòng đời các phần tử bị loại khỏi vector kết thúc; với kiểu có destructor, destructor tương ứng được gọi. **Capacity** có thể vẫn được giữ để tái sử dụng mà không đồng nghĩa các đối tượng T đã bị xóa còn tồn tại.

~~~cpp
#include <memory>
#include <vector>

struct Payload {
    int value;
};

int main() {
    std::vector<std::shared_ptr<Payload>> items;
    items.push_back(std::make_shared<Payload>(Payload{7}));
    items.push_back(std::make_shared<Payload>(Payload{8}));

    items.pop_back(); // Hủy shared_ptr cuối trong vector.
    items.clear();    // Hủy shared_ptr còn lại trong vector.

    // Vector có thể còn capacity, nhưng không còn phần tử logic.
}
~~~

Nếu không còn **shared_ptr** nào khác sở hữu Payload, bộ đếm tham chiếu về 0 và đối tượng Payload được hủy. Nếu có một **shared_ptr** khác, đối tượng vẫn còn sống theo đúng cơ chế sở hữu.

Với **std::vector<T*>** lưu con trỏ thô, **pop_back** chỉ xóa **giá trị con trỏ trong vector**, không tự **delete** đối tượng được cấp phát bằng **new**. Muốn vector sở hữu các đối tượng cấp phát động, nên xem xét **std::unique_ptr<T>** hoặc mô hình sở hữu thích hợp.

Không nên tùy tiện dùng **memset** để “dọn” một đối tượng C++ bất kỳ. Việc hủy đối tượng phải tuân theo vòng đời và destructor; ghi byte 0 vào vùng chứa kiểu không tầm thường có thể phá đối tượng hoặc dẫn tới hành vi không hợp lệ.

**Bài học liên ngôn ngữ:** ở Java/Python, mục tiêu thường là **bỏ tham chiếu mạnh**; ở C++, mục tiêu là **kết thúc sở hữu/vòng đời phần tử theo đúng kiểu và API**. Không dùng một thủ thuật xóa byte chung cho mọi trường hợp.

## 11. Dọn slot có làm giảm capacity không?

Không. **Dọn tham chiếu** và **thu hẹp vùng lưu trữ** là hai quyết định độc lập:

~~~text
Ban đầu:
size = 4, capacity = 8
[A][B][C][D][ ][ ][ ][ ]

Xóa C, D và dọn:
size = 2, capacity = 8
[A][B][ ][ ][ ][ ][ ][ ]
       └──── buffer vẫn chứa 8 slot

Thu hẹp capacity:
size = 2, capacity = 4
[A][B][ ][ ]
~~~

Gọi **clear** đúng sẽ bỏ tham chiếu đến các đối tượng bị xóa, nhưng **buffer chứa nhiều slot vẫn có thể được cấp phát**. Đây là chi phí **O(capacity)** cho vùng lưu trữ tham chiếu/giá trị, dù số phần tử logic đã giảm về 0.

Ngược lại, cấp lại buffer nhỏ và chỉ sao chép các phần tử hợp lệ sẽ loại bỏ khả năng buffer mới giữ slot thừa cũ, đồng thời giảm không gian dự trữ. Nhưng sao chép **size** phần tử cần **O(size)** thời gian và có thể cần vùng nhớ tạm trong quá trình thay buffer.

### Vì sao không nên thu hẹp sau mỗi pop?

Giả sử mảng động **gấp đôi capacity khi đầy**, rồi **giảm một nửa ngay khi size ≤ capacity/2**. Khi size dao động quanh một ngưỡng:

~~~text
capacity = 8, size = 5
pop  -> size = 4 -> co capacity về 4, cần sao chép 4 mục
append -> size = 5 -> nở capacity lên 8, cần sao chép 4 mục
pop  -> lại co về 4
append -> lại nở lên 8
...
~~~

Hai thao tác đơn giản lặp đi lặp lại có thể kích hoạt **sao chép O(n)** liên tục. Vì vậy nhiều cài đặt chọn **ngưỡng co thấp hơn ngưỡng nở**, chẳng hạn chỉ cân nhắc giảm một nửa khi **size ≤ capacity/4**, và có thể giữ **capacity tối thiểu**. Khoảng cách giữa hai ngưỡng (*hysteresis*) tránh việc nở/co liên tục; với các giả định tăng/giảm theo hệ số phù hợp, append/pop vẫn có thể đạt **O(1) phân bổ**.

Một số thư viện giữ capacity khi **clear**, hoặc cung cấp lệnh riêng như **shrink_to_fit / trimToSize**. Hành vi cụ thể tùy ngôn ngữ và thư viện. Chẳng hạn **std::vector::shrink_to_fit** trong C++ là một **yêu cầu thu hẹp không ràng buộc tuyệt đối**: không nên xem việc dung lượng chắc chắn giảm là bảo đảm.

**Quy tắc:** luôn dọn các tham chiếu không còn dùng; còn **thu hẹp capacity** là lựa chọn chính sách hiệu năng/bộ nhớ cần phân tích riêng.

## 12. Ảnh hưởng của xóa slot tới chi phí thời gian và bộ nhớ

Gọi **n** là size trước thao tác, **c** là capacity.

| Thao tác | Công việc cần làm đối với tham chiếu | Thời gian điển hình | Bộ nhớ phụ thêm |
| --- | --- | --- | --- |
| **append** khi còn chỗ | Ghi vào ô **size**; tăng size | O(1) | O(1) |
| **append** lúc đầy | Cấp buffer lớn, sao chép n phần tử hợp lệ, rồi ghi mới | O(n) một lần; O(1) phân bổ với chính sách tăng hợp lý | O(n) tạm cho buffer mới |
| **pop cuối** không co buffer | Lấy phần tử cuối, đặt ô đó về trạng thái rỗng, giảm size | O(1) | O(1) |
| **remove_at(index)** giữ thứ tự | Dịch phần đuôi, dọn ô cuối cũ | O(n - index) | O(1) |
| **remove_unordered(index)** | Chuyển phần tử cuối vào vị trí xóa, dọn ô cuối | O(1) | O(1) |
| **clear** giữ buffer | Dọn n ô hợp lệ và đặt size = 0 | O(n) | O(1) |
| **truncate(new_size)** | Dọn n − new_size ô cuối | O(n − new_size) | O(1) |
| **thu hẹp/cấp lại buffer** | Cấp buffer nhỏ và sao chép phần tử còn dùng | O(n) nếu còn n mục | O(n) tạm khi cấp phát buffer mới |

Chi phí đặt một **tham chiếu** về null là O(1) trong mô hình RAM thông thường; tuy nhiên các hệ quản lý bộ nhớ có thể phát sinh chi phí nội bộ khi thay tham chiếu. Khi đo thực tế, nên phân biệt **độ trễ thao tác**, **số lần cấp phát**, **mức sử dụng bộ nhớ đang giữ**, và **kích thước buffer đã đặt trước**.

Lưu ý: nếu một cấu trúc dùng mảng chứa những đối tượng rất lớn bằng **giá trị**, chi phí sao chép mỗi phần tử có thể không hằng số theo kích thước đối tượng. Đánh giá O(n) ở bảng giả định sao chép một phần tử có chi phí O(1) trong mô hình đã chọn.

## 13. Stack, queue vòng và heap cũng phải dọn tham chiếu

Nhiều cấu trúc có **API khác nhau** nhưng **lưu trữ nội bộ bằng mảng động**. Quy tắc dọn vùng không còn dùng vẫn áp dụng.

### Stack trên mảng

**Stack** dùng nguyên tắc *vào sau, ra trước* (LIFO). Pop từ đỉnh tương đương pop cuối mảng:

~~~text
Trước pop:  top -> [A][B][C][ ][ ]
Sau pop:           [A][B][ ][ ][ ]   (đỉnh mới là B)
~~~

Nếu stack tự quản lý buffer, **slot của C phải được dọn**. Trường hợp stack chỉ có một phần tử là bài kiểm tra đặc biệt quan trọng: sau pop, **size = 0** và **slot cũ không giữ tham chiếu**.

### Queue dạng mảng vòng

Với queue FIFO dùng mảng vòng, phần tử bị dequeue nằm ở **head**, không nhất thiết ở ô cuối buffer:

~~~python
def dequeue(self):
    if self._size == 0:
        raise IndexError("queue rỗng")

    value = self._buffer[self._head]
    self._buffer[self._head] = None  # Dọn đúng ô vật lý vừa lấy.
    self._head = (self._head + 1) % len(self._buffer)
    self._size -= 1
    return value
~~~

Ở queue vòng, những ô đang dùng có thể nằm thành **hai đoạn vật lý** khi vượt cuối buffer; không thể luôn dọn bằng **buffer[size:]** như mảng động lưu liên tiếp từ chỉ mục 0. Phải dựa vào **head, size, capacity và phép modulo** để biết chính xác các slot còn sống. Cũng cần phân biệt **queue rỗng** với **queue đầy** theo bất biến của cài đặt.

### Heap nhị phân lưu trong mảng

**Heap** thường lưu *n* phần tử trong **[0, n)**. Khi lấy phần tử ở gốc, thuật toán chuyển phần tử cuối lên gốc, giảm kích thước rồi **sift down** để khôi phục bất biến heap. Sau khi lấy giá trị cuối, **ô cuối cũ phải được dọn** nếu nó chứa tham chiếu. Tổng chi phí lấy cực trị vẫn thường **O(log n)** đối với binary heap; việc dọn ô cuối O(1) không thay đổi kết luận đó.

## 14. Phân biệt với nút liên kết, bảng băm và view

Nguyên tắc “đừng giữ tham chiếu khi không còn cần” mở rộng sang những cấu trúc khác, nhưng **cách dọn** khác nhau:

| Cấu trúc | Trường hợp cần chú ý | Cách tư duy đúng |
| --- | --- | --- |
| **Danh sách liên kết** | Xóa nút nhưng **head/tail/next/prev** hoặc một chỉ mục phụ vẫn trỏ đến nút cũ | Cập nhật đủ liên kết theo bất biến; nút sẽ chỉ được thu hồi khi không còn tham chiếu/sở hữu cần thiết. |
| **Cây** | Xóa nút nhưng vẫn còn tham chiếu từ nút cha, con, cache tìm kiếm | Nối lại cây đúng thuật toán, bỏ tham chiếu không cần thiết; không để phá bất biến tìm kiếm/cân bằng. |
| **Đồ thị** | Xóa đỉnh nhưng vẫn còn các cạnh/danh sách kề hoặc map phụ trỏ tới đỉnh | Xử lý các quan hệ tới đỉnh theo chính sách xóa; cập nhật chỉ mục liên quan. |
| **Bảng băm nối chuỗi** | Bucket/danh sách vẫn giữ mục bị xóa | Gỡ mục khỏi chuỗi hoặc cập nhật cấu trúc chứa. |
| **Bảng băm địa chỉ mở** | Slot xóa nằm giữa chuỗi dò | Không tùy tiện đổi thành **EMPTY**; có thể phải dùng **DELETED (tombstone)** hoặc thuật toán khôi phục đường dò. |
| **View/lát cắt** | View nhỏ vẫn tham chiếu một buffer gốc lớn | Xem xét bản sao nhỏ độc lập nếu không cần giữ buffer lớn tồn tại. |

**Đặc biệt với bảng băm địa chỉ mở:** việc dọn slot theo cách của mảng động có thể làm **hỏng thuật toán tìm kiếm**. Một slot đã xóa thường cần trạng thái **DELETED** để không cắt đứt đường dò của khóa khác. **Dọn tham chiếu đến giá trị đã xóa** và **giữ metadata tombstone** là hai việc có thể thực hiện đồng thời. Không đồng nhất “ô trống logic” với “slot chưa từng được sử dụng trong thuật toán băm”.

## 15. Kiểm tra lỗi giữ tham chiếu

Một cấu trúc có thể **cho kết quả đúng** qua API công khai mà vẫn giữ đối tượng ngoài ý muốn. Vì vậy kiểm thử nên gồm hai lớp:

1. **Kiểm thử ngữ nghĩa:** thứ tự và số phần tử sau append/pop/remove/clear phải đúng.
2. **Kiểm thử bất biến quản lý tham chiếu:** mọi slot đã ra khỏi phạm vi sống phải không còn giữ đối tượng cũ theo quy tắc cài đặt.

### Những chuỗi thao tác dễ bộc lộ lỗi

~~~text
Trường hợp A:
    append(A) -> pop() -> bỏ kết quả trả về
    Kỳ vọng: size=0; ô đầu không còn giữ A.

Trường hợp B:
    append(A), append(B), append(C) -> remove_at(1)
    Kỳ vọng: phần tử logic [A, C]; ô cuối cũ đã dọn.

Trường hợp C:
    append(A), append(B), append(C) -> clear()
    Kỳ vọng: size=0; toàn bộ các ô từng được dùng đã dọn.

Trường hợp D:
    push/pop liên tục nhiều lượt, size dao động gần 0
    Kỳ vọng: buffer không tích lũy tham chiếu đến các đối tượng cũ.

Trường hợp E:
    queue vòng: enqueue/dequeue cho head đi qua cuối buffer nhiều lần
    Kỳ vọng: ô vừa dequeue không còn giữ dữ liệu cũ.
~~~

### Quan sát vòng đời bằng weak reference

Ở Python, có thể dùng **weakref** để quan sát một đối tượng mà **không giữ thêm tham chiếu mạnh**. Ví dụ sau minh họa sự khác biệt của một mảng tự cài đặt:

~~~python
import weakref

class Payload:
    pass

class BuggyArray:
    def __init__(self):
        self.buffer = [None, None]
        self.size = 0

    def append(self, obj):
        self.buffer[self.size] = obj
        self.size += 1

    def pop_buggy(self):
        self.size -= 1
        return self.buffer[self.size]  # Không dọn ô!


arr = BuggyArray()
obj = Payload()
observer = weakref.ref(obj)
arr.append(obj)
del obj

arr.pop_buggy()   # Kết quả không được giữ ở biến nào.
assert arr.size == 0
assert observer() is not None  # buffer[0] vẫn tham chiếu đối tượng.

arr.buffer[0] = None
# Bây giờ arr đã bỏ tham chiếu mạnh tới Payload;
# thời điểm đối tượng được thu hồi tùy runtime và các tham chiếu khác.
~~~

Không nên kiểm tra “RAM tiến trình đã giảm ngay” để kết luận đoạn mã dọn có đúng không. Việc đo bộ nhớ bị ảnh hưởng bởi **GC, allocator, cache, vùng nhớ dự phòng và các đối tượng khác**. Trong kiểm thử tính đúng đắn nội bộ, hãy xác minh **trạng thái slot và đường tham chiếu**; trong đo hiệu năng, ghi lại cả **số phần tử sống**, **capacity**, số lần cấp phát và xu hướng bộ nhớ sau nhiều chu kỳ sử dụng.

## 16. Những ngộ nhận phổ biến

| Phát biểu dễ nhầm | Cách hiểu đúng |
| --- | --- |
| “Giảm size là xóa đối tượng.” | Giảm size chỉ thay đổi phần tử logic; cần dọn tham chiếu nội bộ không còn dùng. |
| “Ô nằm ngoài size nên bộ gom rác sẽ bỏ qua.” | Bộ gom rác thường nhìn thấy các tham chiếu trong vùng chứa vẫn còn sống, không tự hiểu quy ước size của lớp tự viết. |
| “Đặt null chắc chắn giải phóng đối tượng ngay.” | Chỉ bỏ một tham chiếu; đối tượng có thể còn chủ sở hữu khác và GC không nhất thiết chạy ngay. |
| “Clear phải luôn thu nhỏ capacity về 0.” | Clear có thể dọn đối tượng nhưng giữ buffer để thêm lại nhanh. Thu hẹp capacity là chính sách riêng. |
| “Có một bản sao ở ô cuối sau khi dịch trái không sao vì D vẫn còn trong mảng.” | Có thể chưa ảnh hưởng ngay tới vòng đời D, nhưng phá bất biến ô dự phòng sạch và gây retention ở chuỗi thao tác sau. |
| “Dùng None làm ô trống thì không lưu được None.” | Vẫn lưu được None trong phạm vi **[0, size)**; **size** xác định tính hợp lệ, không phải nội dung ô. |
| “Cứ xóa mọi slot về null ở mọi cấu trúc.” | Bảng băm địa chỉ mở cần giữ trạng thái tombstone; C++ cần tuân thủ vòng đời đối tượng; mỗi cấu trúc có bất biến riêng. |
| “Nếu phần tử là số nguyên thì dọn ô luôn bắt buộc để GC.” | Dữ liệu kiểu giá trị không giữ tham chiếu đến đối tượng khác; yêu cầu dọn phụ thuộc kiểu dữ liệu, ngữ nghĩa và chính sách. |
| “Thu nhỏ capacity sau mỗi lần xóa luôn tiết kiệm hơn.” | Co/nở liên tục có thể gây nhiều lần sao chép và tăng độ trễ; cần xét tải thực tế. |

## 17. Quy trình thực hành khi cài đặt mảng động

Khi viết các thao tác thay đổi kích thước mảng, hãy kiểm tra theo trình tự:

1. **Định nghĩa miền dữ liệu:** mảng chứa giá trị hay tham chiếu? Có cho phép **None/null** là phần tử hợp lệ? Có sở hữu đối tượng hay chỉ giữ tham chiếu?
2. **Đặt bất biến:** **0 ≤ size ≤ capacity**; phạm vi **[0, size)** là phần tử logic, các slot ngoài phạm vi không giữ tham chiếu dữ liệu cũ.
3. **Xác định vùng trở thành không còn dùng:** pop là **ô cuối cũ**, remove_at là **ô cuối sau dịch**, truncate là **[new_size, old_size)**, clear là **[0, old_size)**.
4. **Dọn đúng sau cập nhật:** lấy giá trị trả về nếu cần, di chuyển dữ liệu theo thứ tự hợp lệ, dọn slot thừa và đặt size nhất quán.
5. **Giữ chính sách capacity riêng:** chỉ thu hẹp khi có cơ sở hiệu năng/bộ nhớ; tránh các ngưỡng gây co/nở liên tục.
6. **Kiểm tra vòng đời và các tham chiếu khác:** kết quả trả về, cache, view hay cấu trúc phụ trợ còn giữ đối tượng không?
7. **Thử chuỗi biên:** từ rỗng → một phần tử → rỗng; xóa đầu/giữa/cuối; xóa hết; liên tục thêm/xóa; lưu giá trị null hợp lệ.

### Câu hỏi tự kiểm tra

1. Mảng có **size = 2, capacity = 8**. Vì sao slot **buffer[5]** vẫn có thể giữ một đối tượng sống dù người dùng không được truy cập chỉ mục 5?
2. Sau khi xóa phần tử giữa và dịch các phần tử sang trái, phải dọn slot nào? Vì sao không nhất thiết là slot chứa phần tử bị xóa ban đầu?
3. Nếu phương thức **pop** trả về đối tượng vừa xóa, việc dọn slot có khiến đối tượng trở nên không dùng được ở phía người gọi không?
4. Tại sao **clear** có thể tốn O(n) dù chỉ cần một phép gán **size = 0** để báo mảng rỗng?
5. Tại sao **clear** đúng vẫn có thể không làm bộ nhớ tiến trình giảm ngay?
6. Với một **queue vòng**, vì sao không thể luôn dọn vùng **[size, capacity)** để loại bỏ phần tử vừa dequeue?
7. Điều gì có thể xảy ra khi một mảng động co capacity về một nửa ngay tại ngưỡng **size = capacity/2**, rồi luân phiên append/pop?
8. Vì sao xóa slot trong bảng băm địa chỉ mở cần xử lý khác xóa ô cuối của mảng động?
9. Khi mảng lưu các **shared_ptr** trong C++, việc xóa phần tử có tự hủy đối tượng được trỏ tới trong mọi trường hợp không?

**Ghi nhớ:** **size** nói phần tử nào đang có; **capacity** nói đã dành bao nhiêu chỗ; **buffer** quyết định mảng còn giữ những tham chiếu nào. Khi xóa một phần tử khỏi mảng động, phải vừa cập nhật **trạng thái logic** vừa loại bỏ **quyền sở hữu/tham chiếu nội bộ không còn cần**. Dọn slot đúng giữ được bất biến và tránh giữ đối tượng ngoài ý muốn: pop cuối vẫn O(1), remove_at vẫn O(n) trong trường hợp xấu, còn clear cần O(n) để bỏ n tham chiếu. Thu hẹp dung lượng và thu hồi bộ nhớ vật lý là những vấn đề tiếp theo cần phân tích độc lập.
