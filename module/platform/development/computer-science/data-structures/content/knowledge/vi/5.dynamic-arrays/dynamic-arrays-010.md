# Mất hiệu lực của con trỏ, tham chiếu hoặc bộ duyệt sau cấp phát lại

Một mảng động cho phép truy cập phần tử theo chỉ số nhanh như mảng thông thường, đồng thời có thể tăng dung lượng khi số phần tử lớn dần. Sự thuận tiện ấy đi kèm một thay đổi quan trọng về bộ nhớ: **khi vùng lưu trữ hiện tại không còn đủ chỗ, mảng động có thể chuyển toàn bộ phần tử sang một vùng nhớ khác**. Những con trỏ, tham chiếu hoặc bộ duyệt (*iterator*) đang trỏ vào vùng cũ sẽ không tự cập nhật địa chỉ.

Ví dụ, chương trình lấy tham chiếu đến phần tử đầu của một `std::vector` trong C++, sau đó thêm nhiều phần tử. Nếu lần thêm gây **cấp phát lại** (*reallocation*), tiếp tục sử dụng tham chiếu cũ sẽ vi phạm hợp đồng thư viện, có thể dẫn tới **hành vi không xác định** (*undefined behavior*). Chương trình đôi khi vẫn chạy trên một máy thử nghiệm, nhưng điều đó không chứng minh cách dùng là an toàn.

Đây là chủ đề của chương **Mảng động** trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trong phạm vi học phần, ta nghiên cứu mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; dùng bất biến và phân tích thời gian, bộ nhớ để lựa chọn cấu trúc dữ liệu. Bài này tập trung vào **bất biến vùng chứa, tính hợp lệ của địa chỉ, hậu quả của thay đổi dung lượng và thiết kế mã sử dụng mảng động an toàn**.

Sau bài học, bạn có thể:

- Phân biệt `size`, `capacity`, vùng nhớ chứa phần tử và thời điểm reallocation.
- Giải thích vì sao con trỏ, tham chiếu và iterator vào mảng động có thể mất hiệu lực sau khi phần tử bị di chuyển.
- Dự đoán chính xác hơn tác động của `push_back`, `insert`, `erase`, `reserve`, `resize` và `shrink_to_fit` với `std::vector`.
- Viết mã tránh sử dụng lại tay nắm (*handle*) không còn hợp lệ, kể cả `data()` và `end()` cũ.
- Phân biệt **tính hợp lệ của địa chỉ**, **đúng phần tử logic** và **đúng thứ tự duyệt**.
- Phân tích chi phí cấp phát lại `O(n)` và lý do thêm cuối mảng động có thể đạt `O(1)` **khấu hao**.

## 1. Mảng động quản lý hai đại lượng: kích thước và dung lượng

Một mảng động thường quản lý:

- `size`: số phần tử thực sự thuộc dãy, có thể truy cập bằng chỉ số `0..size-1`.
- `capacity`: số phần tử tối đa vùng nhớ hiện tại có thể chứa **mà không cần cấp phát vùng mới**.
- `data` hoặc con trỏ cơ sở: địa chỉ vùng lưu trữ hiện hành.

Bất biến cơ bản là:

```text
0 <= size <= capacity
Chỉ số phần tử hợp lệ: 0 <= i < size
```

Điểm đáng nhớ: `capacity` **không phải số phần tử đang tồn tại**. Vùng đã dự trữ nhưng chưa chứa phần tử không thể được đọc như các đối tượng hợp lệ qua `operator[]` của `std::vector`.

Ví dụ minh họa (ô `_` là chỗ đã dự trữ, chưa có phần tử):

```text
Trước khi thêm:
  base = vùng A
  [ 10 ][ 20 ][ 30 ][  _ ][  _ ]
    0     1     2
  size = 3, capacity = 5

push_back(40):
  [ 10 ][ 20 ][ 30 ][ 40 ][  _ ]
  size = 4, capacity = 5
  => vẫn dùng vùng A, chưa cần cấp phát lại

Khi size == capacity, cần thêm một phần tử:
  vùng B (dung lượng mới lớn hơn)
  [ 10 ][ 20 ][ 30 ][ 40 ][ 50 ][ _ ][ _ ][ _ ]
  => chuyển/sao chép các phần tử sang B
  => vùng A hết là vùng lưu trữ của vector
```

Dung lượng mới phụ thuộc chính sách tăng trưởng của thư viện; một số cách cài đặt tăng theo hệ số nhân, nhưng tiêu chuẩn C++ **không quy định chính xác dãy capacity** của `std::vector`. Không nên viết mã đúng đắn dựa trên giả định mọi thư viện đều tăng gấp đôi.

### 1.1. Vì sao phải chuyển vùng nhớ?

Với một mảng lưu trữ **liên tiếp**, phần tử `A[i]` được định vị dựa trên địa chỉ đầu và kích thước phần tử. Nếu sau vùng hiện tại không còn chỗ trống hợp lệ, mảng động không thể đơn giản “gắn thêm một nút khác” mà vẫn duy trì biểu diễn liên tiếp. Nó phải có vùng đủ lớn để chứa toàn bộ dãy.

Một thao tác tăng dung lượng thường trải qua các bước khái niệm:

1. Yêu cầu cấp phát vùng mới có thể chứa ít nhất số phần tử cần thiết.
2. Chuyển hoặc sao chép các phần tử đang tồn tại vào vùng mới, theo quy tắc của kiểu phần tử.
3. Hoàn tất thêm phần tử mới và cập nhật metadata vùng chứa.
4. Hủy các phần tử cũ phù hợp và giải phóng vùng lưu trữ trước đó.

Thư viện cụ thể có các chi tiết về thứ tự thao tác, move/copy constructor và bảo đảm ngoại lệ. Nhưng **hợp đồng về invalidation** không thay đổi chỉ vì một kiểu `T` có phép move rất nhanh: khi reallocation thực sự xảy ra, địa chỉ phần tử trong vùng cũ không còn là địa chỉ được vector bảo đảm.

### 1.2. Mô hình địa chỉ

Nếu các phần tử `T` có kích thước cố định, địa chỉ được biểu diễn khái niệm bằng:

```text
&A[i] = base_address + i * sizeof(T)
```

Giả sử sau reallocation `base_address` đổi từ `0x1000` sang `0x5000`. Khi ấy phần tử có cùng chỉ số `i` được truy cập qua địa chỉ dựa trên `0x5000`. Con trỏ cũ dựa trên `0x1000` không được vector tự sửa thành địa chỉ mới.

Địa chỉ ở đây chỉ là minh họa; trong chương trình thật không nên phụ thuộc địa chỉ cấp phát cụ thể, và không nên truy cập con trỏ treo để “thử xem còn chạy không”.

## 2. Ba loại tay nắm có thể mất hiệu lực

Các API cung cấp nhiều cách giữ liên hệ tới phần tử; chúng có quy tắc khác nhau.

| Tay nắm | Ví dụ trong C++ | Ý nghĩa | Sau reallocation của `std::vector<T>` |
| --- | --- | --- | --- |
| **Con trỏ** (*pointer*) | `T* p = &v[i];` | Giữ địa chỉ phần tử | Không được tiếp tục truy cập qua `p` cũ |
| **Tham chiếu** (*reference*) | `T& r = v[i];` | Tên khác của đối tượng phần tử | `r` cũ không còn là tham chiếu hợp lệ để truy cập phần tử trong vector |
| **Bộ duyệt** (*iterator*) | `auto it = v.begin() + i;` | Giữ vị trí có thể đọc và di chuyển qua các phần tử | `it` cũ mất hiệu lực; không được dereference/tăng/so sánh như iterator hợp lệ |
| **Con trỏ cơ sở** | `T* raw = v.data();` | Trỏ đến phần tử đầu hoặc vùng lưu trữ theo hợp đồng | Giá trị `raw` cũ không còn dùng được để truy cập mảng |
| **Bộ duyệt cuối** | `auto last = v.end();` | Vị trí *ngay sau* phần tử cuối, không phải phần tử | Bị mất hiệu lực nếu reallocation; có thể mất hiệu lực ngay cả khi thêm cuối không reallocation |
| **Chỉ số** | `std::size_t i = 2;` | Số thứ tự chứ không phải địa chỉ | Reallocation đơn thuần không đổi ý nghĩa chỉ số nếu thứ tự phần tử giữ nguyên; phải kiểm tra `i < size` trước khi dùng |

Một con trỏ tới **phần tử** khác với con trỏ tới chính **đối tượng container**. Địa chỉ của biến `v` có thể giữ nguyên trong khi vùng nội bộ của `v` thay đổi hoàn toàn. Giữ `std::vector<T>* pv = &v` không tự làm các `T*` đang trỏ vào phần tử hợp lệ sau reallocation.

### 2.1. Invalidation không đồng nghĩa chỉ là “giá trị sai”

Với ngôn ngữ như C++, truy cập con trỏ/tham chiếu/iterator mất hiệu lực có thể gây **hành vi không xác định**. Hậu quả có thể là kết quả sai, lỗi bộ nhớ hoặc chương trình có vẻ chạy bình thường, không thể dự đoán từ những lần thử cụ thể.

Đối với các ngôn ngữ có quản lý bộ nhớ tự động như Java hoặc Python, địa chỉ thô thường không được API container phơi bày theo cách trên. Việc thay mảng lưu các tham chiếu có thể **không làm mất hiệu lực của biến đang tham chiếu đến đối tượng phần tử**; tuy nhiên bộ duyệt của container vẫn có quy tắc riêng và thay đổi cấu trúc có thể gây lỗi hoặc làm thay đổi kết quả duyệt. Không nên áp quy tắc `std::vector` cho mọi cấu trúc được gọi là “dynamic array”.

### 2.2. Vị trí hợp lệ khác với đúng phần tử

Giả sử mảng `[A, B, C, D]`, ta giữ chỉ số `i = 2` đại diện cho phần tử `C`.

```text
Trước:       [ A, B, C, D ]   i = 2 -> C
Sau thêm cuối:[ A, B, C, D, E ]   i = 2 -> C
Sau chèn đầu: [ X, A, B, C, D ]   i = 2 -> B
Sau xóa B:   [ A, C, D ]   i = 2 -> D
```

Chỉ số còn nằm trong phạm vi không có nghĩa nó vẫn là **định danh ổn định của phần tử logic**. Chỉ số thường hữu ích để vượt qua *reallocation đơn thuần*, nhưng nếu thêm/xóa trước vị trí đã lưu, cần cập nhật chỉ số hoặc tìm lại phần tử bằng một định danh ổn định.

## 3. Quy tắc invalidation của `std::vector`

`std::vector<T>` (với kiểu `T` thông thường, không xét đặc thù biểu diễn proxy của `std::vector<bool>`) là ví dụ tốt vì các phần tử được lưu liên tiếp và các thao tác được tài liệu thư viện chuẩn quy định khá rõ.

| Thao tác | Có thể gây reallocation? | Iterator/reference/pointer nào bị ảnh hưởng? |
| --- | --- | --- |
| `push_back(x)` hoặc `emplace_back(...)` | Có nếu thêm làm vượt `capacity` | Nếu reallocation: tất cả. Nếu không: `end()` cũ mất hiệu lực; phần tử cũ vẫn hợp lệ |
| `insert(pos, x)` / `emplace(pos, ...)` | Có | Nếu reallocation: tất cả. Nếu không: những phần tử tại hoặc sau `pos` và `end()` cũ bị ảnh hưởng |
| `erase(pos)` hoặc `erase(first,last)` | Không cần cấp phát để xóa | Iterator/reference tại hoặc sau điểm xóa (gồm `end()` cũ) mất hiệu lực |
| `reserve(new_cap)` | Reallocation nếu `new_cap > capacity` | Khi reallocation: tất cả. Nếu `new_cap <= capacity` thì không làm mất hiệu lực |
| `resize(new_size)` tăng | Có nếu `new_size > capacity` | Nếu reallocation: tất cả. Nếu không: iterator/reference đến phần tử cũ còn hợp lệ; `end()` cũ mất hiệu lực |
| `resize(new_size)` giảm | Không cần reallocation | Phần tử bị loại bỏ và `end()` cũ mất hiệu lực; phần tử còn lại ở phía trước vẫn hợp lệ |
| `clear()` | Không cần reallocation | Các iterator/reference/pointer đến phần tử bị hủy và `end()` cũ mất hiệu lực |
| `shrink_to_fit()` | Có thể giảm dung lượng, nhưng là yêu cầu không bắt buộc | Nếu thực sự có reallocation thì tất cả mất hiệu lực; nếu không reallocation thì không vì lý do đó |
| `v[i] = x` với chỉ số hợp lệ | Không đổi dung lượng | Không làm mất hiệu lực vị trí vì thay giá trị, nhưng giá trị được quan sát đã đổi |

**Phân biệt quan trọng:** một thao tác có thể làm iterator mất hiệu lực **mà không cần reallocation**, ví dụ chèn/xóa ở giữa `vector`, hoặc `end()` cũ sau `push_back` không mở rộng dung lượng. Vì vậy quy tắc “`capacity` chưa thay đổi thì mọi iterator đều an toàn” là sai.

### 3.1. Vì sao `end()` cũ cũng mất hiệu lực khi thêm cuối?

`end()` đại diện vị trí ngay sau phần tử cuối hiện tại. Nếu kích thước tăng từ `n` lên `n+1` mà không cấp phát lại, vị trí từng là `end()` cũ giờ trở thành vị trí của phần tử vừa thêm. Nó không còn là iterator cuối của dãy hiện tại theo hợp đồng. Cần lấy lại `v.end()` sau cập nhật.

Ví dụ nguy hiểm:

```cpp
std::vector<int> v{1, 2};
v.reserve(10);
auto old_end = v.end();
v.push_back(3);              // Không reallocation vì đủ capacity
// Không tiếp tục sử dụng old_end như end() hợp lệ.
auto current_end = v.end();  // Đọc vị trí cuối mới
```

### 3.2. `reserve` và `resize` không giống nhau

- `reserve(k)` bảo đảm `capacity >= k` nếu thành công, nhưng **không tạo thêm phần tử** và không tăng `size`.
- `resize(k)` đổi số phần tử thành `k`; khi tăng kích thước, các phần tử mới được tạo theo kiểu `T` và quy tắc overload sử dụng.

Ví dụ:

```cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> v{10, 20};
    v.reserve(8);
    assert(v.size() == 2);
    assert(v.capacity() >= 8);
    // v[2] vẫn là truy cập ngoài phạm vi phần tử hợp lệ!

    v.resize(5, 0);
    assert(v.size() == 5);
    assert(v[2] == 0);
}
```

Gọi `reserve` **sau khi** đã lấy con trỏ/tham chiếu có thể tự làm mất hiệu lực chính những tay nắm ấy. Nếu muốn tránh reallocation trong một đợt thêm, hãy dự trữ dung lượng **trước** khi lấy tay nắm nội bộ.

## 4. Ví dụ C++: lỗi dùng tham chiếu cũ sau tăng dung lượng

### 4.1. Tình huống có thể gây undefined behavior

Đoạn sau làm đầy dung lượng hiện có, rồi thêm một phần tử để buộc `std::vector` mở rộng:

```cpp
#include <vector>

int main() {
    std::vector<int> values{10};
    while (values.size() < values.capacity()) {
        values.push_back(0);
    }

    int& first = values[0];
    int* first_ptr = &values[0];
    auto first_it = values.begin();

    values.push_back(20); // size cũ == capacity cũ: phải reallocate

    // SAI: first, first_ptr và first_it đã mất hiệu lực.
    // Không chạy những biểu thức sau:
    // first = 99;
    // *first_ptr = 99;
    // *first_it = 99;
}
```

`std::vector` không thể tăng `size` vượt `capacity` mà vẫn giữ vùng lưu trữ cũ theo cách biểu diễn liên tiếp. Sau thao tác mở rộng thành công, các tay nắm vào phần tử ở vùng cũ đều mất hiệu lực.

Một chương trình có thể chạy “đúng” tình cờ vì vùng nhớ cũ chưa bị tái sử dụng, nhưng việc đọc hoặc ghi qua tay nắm cũ vẫn không có bảo đảm. Các công cụ như AddressSanitizer có thể phát hiện một số lỗi sử dụng bộ nhớ sau khi giải phóng, nhưng kiểm tra bằng công cụ không thay thế quy tắc hợp lệ của thư viện.

### 4.2. Cách sửa 1: lưu chỉ số, tìm lại phần tử sau thao tác

```cpp
#include <cassert>
#include <cstddef>
#include <vector>

int main() {
    std::vector<int> values{10, 20, 30};
    std::size_t selected_index = 1;

    // reserve có thể reallocate; chưa giữ pointer/reference/iterator nào.
    values.reserve(values.capacity() + 5);
    values.push_back(40);

    assert(selected_index < values.size());
    int& selected = values[selected_index]; // Tham chiếu mới, hợp lệ
    assert(selected == 20);
    selected = 25;
    assert(values[1] == 25);
}
```

Với thao tác **thêm cuối** và reallocation, các chỉ số cũ của phần tử còn tồn tại vẫn biểu diễn cùng vị trí logic. Nếu sau đó chèn/xóa ở giữa, phải cập nhật chỉ số hoặc tra theo mã định danh; chỉ số không bảo đảm danh tính bất biến trước mọi phép cập nhật.

### 4.3. Cách sửa 2: dự trữ trước, lấy tham chiếu sau

```cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> values{10, 20};
    values.reserve(100);  // Chuẩn bị đủ chỗ trước khi giữ tham chiếu.

    int& first = values[0];
    auto it = values.begin();

    values.push_back(30); // Đủ capacity, không reallocation.
    assert(&first == &values[0]);
    assert(*it == 10);    // Iterator tới phần tử cũ vẫn hợp lệ.

    // end() được lấy lại khi cần:
    auto finish = values.end();
    assert(finish - values.begin() == 3);
}
```

`reserve(100)` là bảo đảm đủ dung lượng cho các lần thêm **đến khi size vượt capacity**, không phải lời hứa mọi loại cập nhật đều giữ iterator. Chèn trước vị trí đang trỏ hoặc xóa phần tử vẫn có thể làm tay nắm mất hiệu lực dù còn chỗ trống.

### 4.4. Cách sửa 3: giữ đối tượng trong vùng nhớ độc lập

Nếu yêu cầu nghiệp vụ là “địa chỉ của đối tượng phải ổn định dù thêm/xóa các ô trong mảng chứa”, một phương án là lưu con trỏ sở hữu:

```cpp
#include <cassert>
#include <memory>
#include <vector>

struct Record {
    int id;
};

int main() {
    std::vector<std::unique_ptr<Record>> records;
    records.push_back(std::make_unique<Record>(Record{7}));

    Record* p = records[0].get(); // Trỏ vào Record được cấp phát riêng.
    records.reserve(1000);        // Có thể di chuyển unique_ptr trong vector.
    records.push_back(std::make_unique<Record>(Record{8}));

    assert(p->id == 7); // Đối tượng Record vẫn còn sống tại địa chỉ cũ.
}
```

Reallocation ở đây có thể di chuyển **các `unique_ptr`** trong `vector`, nhưng không di chuyển **đối tượng `Record` được sở hữu trên heap**. Tuy nhiên, khi phần tử sở hữu `Record` bị xóa hoặc bị `reset`, đối tượng ấy bị hủy; `Record* p` khi đó cũng trở thành con trỏ treo. Giải pháp này còn có chi phí cấp phát riêng, gián tiếp qua con trỏ và mất một phần lợi thế locality của mảng chứa đối tượng trực tiếp.

Không nên chuyển sang `unique_ptr` chỉ để tránh suy nghĩ về vòng đời: nó phù hợp khi thực sự cần mô hình sở hữu và địa chỉ đối tượng ổn định.

## 5. Chi phí thời gian và bộ nhớ của cấp phát lại

Giả sử `n` là số phần tử trước khi mảng tăng dung lượng. Nếu phải cấp phát vùng mới và chuyển/sao chép `n` phần tử, riêng công việc trên các phần tử đã có mang chi phí **`Θ(n)` thao tác chuyển/sao chép phần tử** trong mô hình mỗi thao tác kiểu `T` có chi phí hằng số.

Chi phí cụ thể còn phụ thuộc:

- Mỗi phần tử `T` có thể chuyển (*move*) rẻ hay phải sao chép dữ liệu lớn.
- Bộ cấp phát có thể tốn thêm chi phí; bộ nhớ đỉnh tạm thời có thể chứa cả vùng cũ và mới.
- Việc tăng dung lượng có thể cần hủy và xây lại đối tượng, tùy loại `T` và cách thư viện thực hiện.
- Vùng dự trữ chưa dùng cũng chiếm bộ nhớ; capacity lớn hơn size có thể đổi bộ nhớ lấy ít lần cấp phát lại hơn.

Do đó, ta phân biệt **thời gian của một lần `push_back`** với **thời gian khấu hao của nhiều lần `push_back`**.

### 5.1. Tại sao `push_back` có thể đạt `O(1)` khấu hao?

Xét chiến lược minh họa: mỗi lần đầy, mảng **tăng gấp đôi capacity**. Khi thêm lần lượt `n` phần tử vào mảng rỗng, những lần cấp phát lại phải di chuyển số phần tử gần:

```text
Lần mở rộng:       1   2   3   4  ...
Số phần tử chép:   1   2   4   8  ... < n
Tổng phần tử chép: 1 + 2 + 4 + ... < 2n
```

Ngoài việc di chuyển tổng cộng `O(n)` phần tử cũ, `n` lần thêm mới cần tổng `O(n)` thao tác. Vì vậy, với chiến lược tăng theo hệ số đủ lớn hơn 1, **tổng chi phí của `n` lần thêm cuối là `O(n)`**, nên **bình quân khấu hao mỗi lần `O(1)`**.

Đây là *amortized analysis*: một lần thêm vào mảng đầy vẫn có thể tốn `Θ(n)`. Kết luận `O(1)` khấu hao dựa trên chính sách tăng dung lượng phù hợp; tăng capacity từng một đơn vị mỗi lần đầy có thể dẫn đến tổng chi phí `Θ(n²)` trên `n` lần thêm.

### 5.2. Cấp phát lại và bất biến bộ nhớ

| Trạng thái / thao tác | Thời gian mô hình thường gặp | Bộ nhớ / tác động |
| --- | --- | --- |
| Đọc `v[i]` hợp lệ | `O(1)` | Không đổi vùng chứa |
| Thêm cuối khi còn capacity | `O(1)` thao tác phần tử | Không cần chuyển vùng, `end()` cũ thay đổi |
| Thêm cuối khi đầy | `O(n)` cho chuyển/sao chép phần tử | Có thể dùng đồng thời hai vùng trong lúc mở rộng |
| `n` lần thêm cuối với tăng trưởng hình học | `O(n)` tổng, `O(1)` khấu hao mỗi lần | Capacity có thể lớn hơn size theo hệ số hằng |
| `reserve(k)` khi `k > capacity` | `O(n)` thao tác chuyển/sao chép phần tử | Có thể cấp vùng lớn mới; tất cả tay nắm vào phần tử mất hiệu lực |
| Chèn/xóa giữa mảng | `O(n)` trường hợp xấu do dịch phần tử | Có thể mất hiệu lực tại/sau vị trí cập nhật dù không reallocation |

Điều kiện “thao tác trên `T` tốn hằng số” rất đáng chú ý. Nếu `T` là cấu trúc có phép sao chép sâu tốn thời gian theo kích thước dữ liệu, mô hình thời gian thực tế phải cộng chi phí của sao chép/move. Tính theo số phần tử thôi chưa đủ.

## 6. Khi nào cần thiết kế khác với `vector<T>`?

Không có một container nào tối ưu cho mọi thao tác và mọi yêu cầu ổn định địa chỉ.

| Nhu cầu thực tế | Hướng giải quyết | Đánh đổi |
| --- | --- | --- |
| Tra cứu theo chỉ số nhanh; chỉ giữ vị trí qua các lần thêm cuối | `std::vector<T>` + lưu chỉ số, đọc lại sau cập nhật | Chỉ số phải được kiểm tra lại và không tự bám theo phần tử nếu chèn/xóa trước nó |
| Dự đoán được số phần tử lớn nhất trong một đợt thao tác | `reserve` trước khi lấy con trỏ/iterator | Dùng thêm bộ nhớ dự trữ; không bảo đảm an toàn cho mọi dạng chèn/xóa |
| Cần địa chỉ đối tượng ổn định khi mảng chứa tăng | `std::vector<std::unique_ptr<T>>` hoặc cơ chế sở hữu đối tượng tách khỏi mảng | Cấp phát nhiều vùng, truy cập gián tiếp, phải quản lý vòng đời phần tử |
| Thêm/xóa nút thường xuyên và cần iterator tới nút khác ổn định | Danh sách liên kết dựa trên nút như `std::list<T>` | Mất truy cập ngẫu nhiên `O(1)`; tốn con trỏ và cấp phát mỗi nút |
| Cần truy cập hai đầu thường xuyên | Cân nhắc `std::deque<T>` | Quy tắc invalidation khác `vector`, phụ thuộc thao tác và vị trí; không mặc định mọi iterator ổn định |
| Cần tra cứu theo khóa, định danh bền qua việc thay vị trí | Lưu định danh (*ID*) và map từ ID đến vị trí/đối tượng, hoặc cấu trúc có tay nắm ổn định | Phải duy trì ánh xạ khi thêm/xóa/đổi vị trí, tốn thêm bộ nhớ |

Một cách thiết kế khác là cấp **handle gồm chỉ số và số thế hệ** (*generation*). Ví dụ, hệ thống cấp `Handle{index, generation}` cho một vị trí trong kho đối tượng. Khi vị trí bị xóa rồi tái sử dụng, `generation` được tăng; thao tác tra cứu kiểm tra cả hai trường để tránh nhầm đối tượng mới với đối tượng cũ. Đó là cách giải quyết bài toán **danh tính và vòng đời**, rộng hơn riêng reallocation. Thiết kế này cần quy định chính sách tái sử dụng ô, tràn bộ đếm và đồng bộ nếu có nhiều luồng.

## 7. Khác biệt giữa C++, Java và Python

### 7.1. C++: tay nắm trỏ trực tiếp tới phần tử

`std::vector<T>` lưu các phần tử `T` liên tiếp; `T&`, `T*` và iterator trỏ tới phần tử chịu quy tắc invalidation đã trình bày. Trong ngôn ngữ có undefined behavior, quy tắc này là yêu cầu an toàn quan trọng.

Riêng `std::vector<bool>` có thể dùng biểu diễn đóng gói bit và một kiểu **proxy reference** thay cho `bool&` thông thường. Vì vậy, những ví dụ lấy `T*` hoặc `T&` trực tiếp cần hiểu là áp dụng cho `std::vector<T>` thông thường, không suy rộng máy móc sang chuyên biệt hóa này.

### 7.2. Java: `ArrayList<E>` giữ tham chiếu tới đối tượng

`ArrayList<E>` thường dựa trên mảng của các tham chiếu đối tượng. Khi vùng chứa bên trong mở rộng, **đối tượng `E` được tham chiếu không bắt buộc phải di chuyển**, nên biến tham chiếu tới phần tử đã lấy trước đó có thể tiếp tục trỏ đến đối tượng còn sống:

```java
import java.util.ArrayList;

class Example {
    static class Item {
        int id;
        Item(int id) { this.id = id; }
    }

    public static void main(String[] args) {
        ArrayList<Item> items = new ArrayList<>();
        items.add(new Item(7));
        Item chosen = items.get(0);

        for (int i = 0; i < 1000; i++) {
            items.add(new Item(i + 10));
        }

        System.out.println(chosen.id); // 7: biến chosen vẫn giữ đối tượng Item
    }
}
```

Tuy nhiên, **iterator của `ArrayList`** có thể phát hiện thay đổi cấu trúc qua cơ chế *fail-fast* và ném `ConcurrentModificationException`; cơ chế này mang tính phát hiện lỗi theo nỗ lực tốt nhất, không bảo đảm đồng bộ giữa các luồng. Không đồng nhất “tham chiếu đến đối tượng vẫn hợp lệ” với “iterator qua danh sách vẫn hợp lệ”.

### 7.3. Python: `list` là mảng động các tham chiếu

`list` của Python lưu tham chiếu tới đối tượng. Khi list mở rộng, biến đang tham chiếu tới một đối tượng phần tử vẫn có thể giữ nguyên đối tượng ấy:

```python
items = [{"id": 7}]
selected = items[0]

items.extend({"id": i} for i in range(1000))
assert selected["id"] == 7
assert selected is items[0]
```

Nhưng nếu sửa cấu trúc trong khi **đang lặp trực tiếp trên list**, thứ tự và tập phần tử được duyệt có thể khác mong đợi. Ví dụ xóa phần tử trước vị trí đang lặp có thể khiến phần tử kế tiếp bị bỏ qua. Đây là vấn đề ngữ nghĩa duyệt, không phải cùng loại con trỏ treo như `T*` trong `std::vector<T>`.

Những so sánh trên cho thấy cần hỏi rõ: “con trỏ/tham chiếu đến **phần tử vật lý** hay biến tham chiếu đến **đối tượng được chứa**?”, “iterator có chính sách cập nhật gì?”, và “container thực sự lưu dữ liệu như thế nào?”.

## 8. Lỗi thường gặp khi làm việc với mảng động

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Lưu `T*` vào phần tử, sau đó `push_back` khi đầy | Reallocation làm con trỏ treo | Lưu chỉ số hoặc ID; tìm lại địa chỉ sau cập nhật |
| Lưu `T&` vào phần tử, rồi gọi `reserve` lớn hơn capacity | `reserve` có thể chuyển vùng lưu trữ | Gọi `reserve` trước khi lấy tham chiếu; hoặc lấy lại sau |
| Dùng `end()` cũ sau `push_back` dù còn capacity | Vị trí cuối đã thay đổi | Lấy lại `v.end()` |
| Cho rằng không reallocation thì `insert/erase` không ảnh hưởng iterator | Các phần tử có thể dịch vị trí | Dùng iterator mới do API trả về, hoặc tìm lại bằng chỉ số/ID |
| Dùng `v[5]` khi `size=2, capacity=10` | Ô dự trữ chưa phải phần tử hợp lệ | Dùng `resize` nếu cần tạo thêm phần tử trước khi truy cập |
| Tin `shrink_to_fit` luôn giảm capacity | Đây là yêu cầu không bắt buộc | Không dựa trên kết quả hay tính ổn định địa chỉ nếu chưa biết có reallocation |
| Dựa vào `capacity *= 2` như quy tắc bắt buộc | Tốc độ tăng không cố định trong chuẩn C++ | Chỉ dùng những bảo đảm API công khai |
| Giữ `std::span` hoặc con trỏ từ `data()` rồi mở rộng vector | `span` không sở hữu vùng nhớ; vùng cũ có thể bị giải phóng | Tạo lại view từ vector sau khi thao tác có thể cấp phát |
| Nhầm `std::vector<std::unique_ptr<T>>` với địa chỉ ổn định vĩnh viễn | `T` còn sống khi unique_ptr được chuyển, nhưng bị hủy khi chủ sở hữu bị xóa | Định nghĩa vòng đời đối tượng và kiểm tra quyền sở hữu |
| Tự tin vì “debug chạy được” | Truy cập tay nắm mất hiệu lực trong C++ có thể là undefined behavior | Dựa vào hợp đồng container, dùng kiểm tra bộ nhớ khi phù hợp |

### 8.1. Quy trình tự kiểm tra trước mỗi thao tác cập nhật

1. **Tay nắm đang giữ gì?** Chỉ số, ID, iterator, con trỏ vào phần tử hay tham chiếu tới đối tượng cấp phát riêng?
2. **Cập nhật là loại nào?** Thêm cuối, chèn giữa, xóa, thay giá trị, `reserve`, `resize` hay tái tổ chức vùng chứa?
3. **Có thể reallocation không?** So kích thước dự kiến với `capacity` và đọc hợp đồng của thao tác.
4. **Nếu không reallocation, iterator vẫn an toàn chứ?** Kiểm tra riêng quy tắc cho điểm chèn/xóa và `end()`.
5. **Cần giữ địa chỉ hay danh tính?** Nếu chỉ cần truy cập phần tử theo vị trí, lấy lại qua chỉ số; nếu cần theo đối tượng, dùng định danh hoặc sở hữu ổn định.
6. **Chi phí có phù hợp không?** Đánh giá cấp phát, dịch phần tử, giữ vùng dự trữ, số lần truy cập gián tiếp và tính cục bộ bộ nhớ.

## 9. Bài tập vận dụng

**Bài 1 — Phân biệt size và capacity.** Một `std::vector<int>` có `size=4`, `capacity=12`. Có được đọc `v[7]` không? Thêm một phần tử cuối có buộc phải reallocate không? Iterator `end()` cũ có còn hợp lệ sau thêm không?

**Bài 2 — Bắt buộc mở rộng.** Một vector có `size=capacity=16`. Chương trình lưu `int* p = &v[3]` và `auto it = v.begin()+3`, rồi gọi `v.push_back(99)` thành công. Hai tay nắm cũ có dùng được không? Chỉ số `3` còn đại diện cho cùng phần tử logic không?

**Bài 3 — Không reallocation vẫn mất hiệu lực.** Vector chứa `[2,4,6,8]`, `capacity=20`. Chương trình giữ iterator đến phần tử `6` rồi chèn `3` tại vị trí 1. Iterator cũ có được dùng để truy cập `6` không? Nếu lưu `i=2`, `v[i]` sau chèn chứa gì?

**Bài 4 — `reserve`.** Cho `std::vector<int> v{1,2,3}`. Hãy viết thứ tự thao tác đúng để có thể thêm tối đa 5 phần tử nữa mà con trỏ đến `v[0]` vẫn hợp lệ **trong các lần thêm cuối**. Có thể dùng cùng con trỏ sau khi `erase(v.begin())` không?

**Bài 5 — Chi phí khấu hao.** Với chiến lược nhân đôi capacity khi đầy, vì sao tổng số phần tử cũ cần chuyển khi thêm `n` phần tử từ rỗng là `O(n)`? Tại sao điều này không bảo đảm mỗi lần `push_back` có độ trễ hằng số?

**Bài 6 — Địa chỉ ổn định.** Một ứng dụng giao diện giữ con trỏ `Record*` tới đối tượng hiển thị, trong khi danh sách có thể thêm phần tử nhiều lần. Hãy so sánh giải pháp lưu chỉ số/ID với `std::vector<std::unique_ptr<Record>>`. Vòng đời đối tượng cần được bảo đảm thế nào?

**Bài 7 — So sánh ngôn ngữ.** Vì sao một biến Java tham chiếu tới một đối tượng đã thêm vào `ArrayList` không nhất thiết mất hiệu lực khi danh sách tăng, còn một `T&` tới phần tử `std::vector<T>` trong C++ lại mất hiệu lực khi reallocation?

<details>
<summary>Gợi ý đáp án</summary>

1. Không, vì chỉ số hợp lệ phải nhỏ hơn `size=4`. Thêm một phần tử không cần reallocation vì `4 < 12`. `end()` cũ vẫn mất hiệu lực sau thêm cuối.
2. Phải reallocate vì kích thước mới vượt capacity cũ; `p` và `it` đều mất hiệu lực. Nếu chỉ thêm cuối và không sửa thứ tự các phần tử cũ, chỉ số `3` vẫn xác định phần tử cũ tại vị trí đó.
3. Iterator tới `6` ở hoặc sau điểm chèn nên mất hiệu lực, dù capacity đủ. Sau chèn mảng là `[2,3,4,6,8]`; chỉ số `2` giờ chứa `4`.
4. Gọi `v.reserve(v.size()+5)` **trước khi lấy con trỏ**, sau đó mới lấy `p=&v[0]` và chỉ thêm tối đa 5 phần tử cuối (không có thao tác làm giảm dung lượng hoặc làm mất hiệu lực khác). `erase(v.begin())` làm mất hiệu lực tay nắm tại và sau điểm xóa, nên `p` cũ không được dùng.
5. Các lần mở rộng chuyển số phần tử xấp xỉ `1+2+4+...<2n`, nên tổng chi phí là `O(n)` và bình quân khấu hao `O(1)`. Riêng một lần mở rộng lớn vẫn phải chuyển `Θ(n)` phần tử.
6. Chỉ số là vị trí, không bảo toàn danh tính qua chèn/xóa; có thể dùng ID và cấu trúc tra ID. `vector<unique_ptr<Record>>` giữ địa chỉ `Record` khi vector chỉ chuyển các `unique_ptr`, nhưng con trỏ bị treo nếu `Record` bị hủy; cần bảo đảm đối tượng còn sống khi người dùng giữ con trỏ.
7. `ArrayList` lưu các tham chiếu tới đối tượng có vòng đời độc lập với vùng mảng tham chiếu; mở rộng vùng tham chiếu không buộc di chuyển chính đối tượng. `std::vector<T>` lưu `T` trực tiếp trong vùng liên tiếp, nên reallocation tạo vùng chứa `T` khác và hủy tính hợp lệ của `T&` cũ.

</details>

## 10. Ghi nhớ

**Cấp phát lại có thể thay toàn bộ địa chỉ phần tử của mảng động.** Với `std::vector<T>`, một `push_back` vượt capacity hoặc `reserve` đòi vùng lớn hơn có thể làm **mọi con trỏ, tham chiếu và iterator vào phần tử mất hiệu lực**. Ngay cả khi không cấp phát lại, `insert`, `erase` và thay đổi `end()` vẫn có quy tắc invalidation cần tôn trọng.

Trước khi giữ một tay nắm qua cập nhật, hãy xác định nó biểu diễn **địa chỉ, vị trí hay danh tính**, rồi dùng đúng hợp đồng của container. Nếu chỉ cần vị trí qua các lần thêm cuối, lưu chỉ số rồi lấy lại phần tử là cách đơn giản. Nếu cần địa chỉ của một đối tượng ổn định, cân nhắc bố trí sở hữu độc lập hoặc container phù hợp, đồng thời quản lý vòng đời. Mọi lựa chọn đều tác động đến **bất biến, chi phí thời gian, bộ nhớ và tính đúng đắn** của chương trình.
