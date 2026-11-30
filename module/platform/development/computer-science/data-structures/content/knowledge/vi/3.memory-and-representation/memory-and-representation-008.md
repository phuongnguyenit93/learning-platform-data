# Tham chiếu treo, rò rỉ bộ nhớ và giữ tham chiếu không cần thiết

Xóa một phần tử khỏi cấu trúc dữ liệu chưa chắc đã giải phóng được bộ nhớ của nó. Ngược lại, giải phóng một đối tượng chưa chắc đã khiến mọi con trỏ đến đối tượng đó biến mất. Hai tình huống này có vẻ đối lập nhưng đều bắt nguồn từ việc **vòng đời đối tượng, quyền sở hữu và các tham chiếu** không được quản lý nhất quán.

Bài học thuộc chương **Bộ nhớ và biểu diễn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Khi xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, ta cần hiểu cách mỗi cấu trúc giữ tham chiếu, xác định bất biến về quyền sở hữu và đánh giá chi phí bộ nhớ bên cạnh thời gian của các thao tác. Nội dung tập trung vào ba vấn đề thường gặp: **tham chiếu treo** (*dangling reference/pointer*), **rò rỉ bộ nhớ** (*memory leak*) và **giữ tham chiếu không cần thiết** (*unnecessary retention*, đôi khi gọi là *memory loitering*).

## 1. Hai khái niệm nền tảng: vòng đời và khả năng truy cập

Trước khi chẩn đoán lỗi bộ nhớ, cần phân biệt:

- **Vòng đời (*lifetime*) của đối tượng:** khoảng thời gian đối tượng còn tồn tại hợp lệ theo mô hình ngôn ngữ/runtime. Con trỏ vẫn có thể giữ địa chỉ sau khi đối tượng hết vòng đời.
- **Khả năng truy cập (*reachability*):** liệu có thể lần theo các tham chiếu từ một tập gốc (*roots*) đến đối tượng hay không. Roots thường gồm biến toàn cục, biến tĩnh, ngăn xếp đang hoạt động và những tham chiếu được runtime quản lý; chi tiết tùy môi trường.
- **Quyền sở hữu (*ownership*):** thành phần nào chịu trách nhiệm quản lý vòng đời hoặc giải phóng tài nguyên. Đây có thể là quy tắc do chương trình đặt ra, hoặc được ngôn ngữ/kiểu dữ liệu hỗ trợ.
- **Mức độ còn cần thiết (*usefulness*):** ứng dụng có thực sự còn cần đối tượng hay không. Một đối tượng có thể **vẫn truy cập được nhưng không còn hữu ích**.

Ví dụ về đồ thị tham chiếu trong một chương trình có garbage collector (GC):

```text
GC root
   │
   ▼
cache ───────► entry A ─────► payload lớn
   │
   └─────────► entry B

temporary ──► result C    (khi temporary hết hiệu lực và
                           không có tham chiếu khác, C có thể
                           trở thành đối tượng không truy cập được)
```

GC thường xác định đối tượng nào **không còn truy cập được từ roots** để thu hồi; nó không thể tự biết `entry A` đã hết giá trị nghiệp vụ trong khi `cache` vẫn giữ tham chiếu mạnh. Ngược lại, trong C/C++ dùng cấp phát thủ công, việc còn giữ địa chỉ trong biến không chứng minh rằng đối tượng ở địa chỉ đó vẫn sống.

### 1.1. Ba loại sự cố khác nhau

| Tình huống | Trạng thái đối tượng | Trạng thái tham chiếu | Hệ quả chính |
| --- | --- | --- | --- |
| **Tham chiếu treo** (*dangling*) | Đối tượng đã hết vòng đời hoặc vùng nhớ không còn hợp lệ | Vẫn còn con trỏ/tham chiếu cũ trỏ đến nó | Đọc/ghi qua tham chiếu có thể gây *use-after-free*, hành vi không xác định trong C/C++ |
| **Rò rỉ bộ nhớ không được quản lý** (*leak*) | Vùng nhớ đã cấp phát vẫn chưa được giải phóng | Có thể đã mất mọi cách hợp lệ để giải phóng vùng nhớ | Bộ nhớ/tài nguyên tích lũy qua thời gian |
| **Giữ tham chiếu không cần thiết** (*retention*) | Đối tượng vẫn tồn tại và còn truy cập được | Một hoặc nhiều tham chiếu mạnh vẫn giữ nó | GC không thể thu hồi dù chương trình không còn cần dùng |

**Một chương trình có thể đồng thời gặp nhiều loại sự cố.** Ví dụ, một nút danh sách đã bị xóa khỏi cấu trúc nhưng đối tượng khác vẫn giữ con trỏ treo tới nút đã `free`; ở nơi khác, một cache giữ tất cả kết quả cũ không có giới hạn.

### 1.2. Không phải mọi bộ nhớ còn dùng đều là “leak”

**Cấp phát hợp lệ và còn cần thiết** không phải rò rỉ. Bộ nhớ dùng cho dữ liệu người dùng đang truy cập, hàng chờ hiện tại, bộ chỉ mục cần thiết hay cache được kiểm soát có thể hoàn toàn hợp lý. Ngay cả khi một đối tượng đã được thu hồi, hệ điều hành cũng không nhất thiết nhận lại bộ nhớ ngay vì allocator hoặc runtime có thể giữ vùng nhớ dự trữ để tái sử dụng.

Vì vậy cần hỏi ba câu: **đối tượng còn sống hợp lệ không, có ai còn trỏ đến nó không, và ứng dụng có còn cần nó không?** Ba câu trả lời dẫn tới ba cách xử lý khác nhau.

## 2. Tham chiếu treo và use-after-free

**Tham chiếu treo** là con trỏ hoặc tham chiếu không còn chỉ đến một đối tượng còn sống hợp lệ. Lỗi nguy hiểm thường xảy ra khi chương trình **truy cập qua** tham chiếu đó: *use-after-free* (dùng sau giải phóng) hoặc *use-after-scope* (dùng sau khi phạm vi tồn tại kết thúc).

### 2.1. Ví dụ: giải phóng nhưng vẫn giữ con trỏ

Đoạn C++ sau **cố ý mô tả lỗi**, không nên thực thi dòng truy cập đã chú thích:

```cpp
int* p = new int(42);
int* alias = p;             // Hai con trỏ cùng trỏ một đối tượng

delete p;                   // Vòng đời đối tượng đã kết thúc
p = nullptr;                // Chỉ xóa khả năng truy cập qua p

// int x = *alias;           // SAI: alias vẫn là con trỏ treo; UB
```

`delete` không tự đặt tất cả con trỏ bí danh (*aliases*) thành `nullptr`. Địa chỉ có thể trông vẫn “đúng”, nhưng vùng nhớ đó đã được trả lại cho bộ cấp phát và có thể được tái sử dụng. Trong C/C++, truy cập đối tượng đã hết vòng đời theo cách này có **hành vi không xác định** (*undefined behavior, UB*): có thể cho ra giá trị sai, làm hỏng dữ liệu, gây crash hoặc biểu hiện thất thường.

Đặt **một** con trỏ thành `nullptr` chỉ ngăn lỗi qua đúng biến đó; không giải quyết các alias còn tồn tại. Việc kiểm tra `p != nullptr` cũng không chứng minh đối tượng còn sống.

### 2.2. Ví dụ: trả về địa chỉ biến cục bộ

```cpp
int* wrong() {
    int local = 7;
    return &local;          // SAI: local hết vòng đời khi hàm kết thúc
}

int correct() {
    int local = 7;
    return local;           // Đúng: trả về giá trị
}
```

Con trỏ trả về từ `wrong()` không thể được dùng hợp lệ sau khi hàm kết thúc. Cảnh báo từ compiler về việc trả về địa chỉ biến cục bộ là tín hiệu cần sửa thiết kế, không phải lỗi có thể bỏ qua nếu “chạy thử thấy ổn”.

Nếu cần chia sẻ dữ liệu lâu hơn phạm vi hàm, có thể trả về **giá trị**, dùng một đối tượng có chủ sở hữu rõ ràng hoặc chuyển quyền sở hữu bằng kiểu phù hợp, thay vì trả về địa chỉ của biến sắp hết vòng đời.

### 2.3. Tham chiếu bị vô hiệu hóa khi mảng động di chuyển

Trong C++, `std::vector` có thể phải chuyển vùng lưu trữ khi mở rộng. Con trỏ, tham chiếu và iterator trỏ vào vùng cũ sẽ bị **vô hiệu hóa** nếu vùng lưu trữ được tái cấp phát.

```cpp
#include <vector>

std::vector<int> values{10, 20};
int* old_first = &values[0];

values.reserve(values.capacity() + 1); // Buộc cấp phát lại

// int x = *old_first;                    // SAI: con trỏ đã mất hiệu lực
int safe = values[0];                    // Lấy lại phần tử qua vector
```

Đây là lý do nên phân biệt **vị trí logic của phần tử** với **địa chỉ vật lý đang lưu phần tử**. Truy cập bằng chỉ số hợp lệ sau khi hoàn tất thao tác cho phép tìm lại phần tử, nhưng **chỉ số cũng có thể trở nên sai về mặt logic** khi chèn/xóa làm thay đổi thứ tự. Với cấu trúc dùng ID, có thể cần cơ chế ID duy nhất hoặc phiên bản (*generation*) để tránh nhầm đối tượng mới với đối tượng đã bị xóa.

### 2.4. Trong ngôn ngữ có GC thì sao?

Trong môi trường thuần managed như Java, JavaScript hoặc Python thông thường, một tham chiếu mạnh tới đối tượng giúp đối tượng tiếp tục tồn tại; GC không thu hồi đối tượng khi nó còn được tham chiếu theo cơ chế quản lý của runtime. Tuy nhiên:

- Một **weak reference** có thể không còn trỏ đến đối tượng sống; phải kiểm tra kết quả khi đọc tham chiếu yếu.
- Các **handle tài nguyên ngoài GC** (tệp, socket, vùng nhớ native, FFI) vẫn có thể hết hiệu lực trong khi đối tượng wrapper còn tồn tại.
- Một ID hay chỉ số cũ có thể trở thành **tham chiếu logic lỗi thời**, dù không gây lỗi bộ nhớ kiểu con trỏ treo của C/C++.

Không nên gọi mọi tham chiếu cũ trong Java/Python là “use-after-free”; cần chỉ ra chính xác đối tượng, tài nguyên hay định danh nào đã hết hiệu lực.

## 3. Rò rỉ bộ nhớ: cấp phát rồi mất khả năng thu hồi

**Memory leak** theo nghĩa điển hình trong bộ nhớ quản lý thủ công xảy ra khi vùng nhớ đã cấp phát vẫn chiếm tài nguyên nhưng chương trình không còn đường hợp lệ để giải phóng nó.

Ví dụ C:

```c
#include <stdlib.h>

void leak_example(void) {
    int *numbers = malloc(100 * sizeof *numbers);
    if (numbers == NULL) return;

    numbers[0] = 7;
    // Quên free(numbers): khi hàm kết thúc, con trỏ cục bộ biến mất.
    // Vùng heap đã cấp phát vẫn chưa được thu hồi.
}

void correct_example(void) {
    int *numbers = malloc(100 * sizeof *numbers);
    if (numbers == NULL) return;

    numbers[0] = 7;
    free(numbers);          // Kết thúc sử dụng, trả bộ nhớ đúng một lần
}
```

Nếu `leak_example()` được gọi nhiều lần và việc cấp phát thành công, bộ nhớ rò rỉ có thể tăng theo số lần gọi. Khác với tham chiếu treo, vấn đề ở đây là **không giải phóng**, chứ không phải truy cập vào đối tượng đã bị giải phóng.

Một lỗi phổ biến khác là **ghi đè con trỏ sở hữu duy nhất**:

```c
#include <stdlib.h>

void overwrite_pointer_demo(void) {
    int *p = malloc(10 * sizeof *p);
    if (p == NULL) return;

    // p = malloc(20 * sizeof *p); // SAI: làm mất địa chỉ vùng 10 phần tử
    // Cần free(p) trước khi thay thế, hoặc quản lý qua chủ sở hữu khác.
    free(p);
}
```

Việc gán `p = nullptr` hoặc `p = NULL` **trước khi giải phóng**, nếu đó là con trỏ cuối cùng tới vùng nhớ được cấp phát, cũng có thể khiến vùng nhớ rò rỉ.

### 3.1. Quản lý quyền sở hữu để hạn chế leak và dangling

Trong C++, cách phổ biến là **RAII** (*Resource Acquisition Is Initialization*): tài nguyên gắn với vòng đời đối tượng chủ sở hữu, và destructor giải phóng tài nguyên khi đối tượng đó kết thúc vòng đời.

```cpp
#include <memory>
#include <vector>

void process() {
    std::vector<int> data(100);             // Tự quản lý bộ đệm
    auto item = std::make_unique<int>(42);  // Một chủ sở hữu rõ ràng
    data[0] = *item;
} // data và item tự giải phóng tài nguyên thuộc quyền sở hữu
```

`std::unique_ptr<T>` đại diện cho quyền sở hữu độc nhất, thường thích hợp với cây hoặc cấu trúc có một chủ sở hữu rõ ràng. `std::shared_ptr<T>` cho phép chia sẻ quyền sở hữu bằng đếm tham chiếu, nhưng **không tự giải quyết mọi chu trình tham chiếu**. `std::weak_ptr<T>` phù hợp cho quan hệ quan sát hoặc back-reference không sở hữu, khi người dùng có khả năng kiểm tra đối tượng còn sống.

Việc chọn kiểu sở hữu phải phù hợp **bất biến của cấu trúc**, không phải cứ thay toàn bộ con trỏ bằng `shared_ptr` là an toàn và hiệu quả.

### 3.2. Chu trình sở hữu trong cơ chế đếm tham chiếu

Xét hai đối tượng có `shared_ptr` trỏ vòng:

```cpp
#include <memory>

struct Node {
    std::shared_ptr<Node> other;
};

void make_cycle() {
    auto a = std::make_shared<Node>();
    auto b = std::make_shared<Node>();
    a->other = b;
    b->other = a;
} // a và b cục bộ hết phạm vi, nhưng các shared_ptr trong chu trình còn giữ nhau
```

Sau khi hàm kết thúc, mỗi đối tượng còn được đối tượng kia sở hữu, nên bộ đếm tham chiếu không về `0`; destructor không chạy chỉ vì các biến cục bộ đã biến mất. **Bộ thu gom dựa hoàn toàn vào đếm tham chiếu không tự phát hiện và thu hồi chu trình này.**

Nếu quan hệ “ngược về cha” hoặc “quan sát nút khác” không nên biểu thị quyền sở hữu, hãy dùng `weak_ptr`:

```cpp
struct TreeNode {
    std::vector<std::unique_ptr<TreeNode>> children; // Cha sở hữu con
    TreeNode* parent = nullptr;                     // Liên kết ngược không sở hữu
};
```

Ở ví dụ sau, con trỏ `parent` **không sở hữu** cha. Thiết kế phải đảm bảo cha còn sống khi con sử dụng `parent`, hoặc dùng cơ chế kiểm tra vòng đời khác. Con trỏ không sở hữu giúp tránh chu trình sở hữu, nhưng tự nó **không ngăn dangling**.

Ngược lại, nhiều hệ GC truy vết có thể thu hồi một nhóm đối tượng tham chiếu lẫn nhau **nếu toàn bộ nhóm không còn truy cập được từ roots**. Chu trình chỉ là leak khi cơ chế quản lý vòng đời không thu hồi được nó hoặc vẫn còn một đường tham chiếu giữ nhóm sống.

## 4. Giữ tham chiếu không cần thiết trong chương trình có GC

Ở các ngôn ngữ dùng GC, đối tượng không còn được tham chiếu mạnh thường có thể được runtime thu hồi khi GC chạy. Nhưng nếu một biến toàn cục, cache, callback hoặc cấu trúc dữ liệu lâu sống vẫn giữ nó, GC xem đối tượng là **còn truy cập được**, bất kể logic nghiệp vụ đã không còn cần đối tượng đó.

### 4.1. Cache không giới hạn

```python
# Minh họa: cache tăng theo số khóa từng gặp
cache = {}

def load_profile(user_id):
    if user_id not in cache:
        cache[user_id] = fetch_profile_from_storage(user_id)
    return cache[user_id]
```

Hàm trên có thể chạy đúng về chức năng, nhưng nếu `user_id` mới xuất hiện liên tục thì `cache` giữ mọi kết quả cũ. Sau `q` khóa phân biệt, bảng băm có `q` entry và bộ nhớ giữ các giá trị xấp xỉ tỷ lệ với tổng kích thước những đối tượng được cache. Không thể kết luận mọi `cache` lớn là leak; lỗi phát sinh khi **chính sách lưu giữ không phù hợp vòng đời/giới hạn hệ thống**.

Các chính sách thường dùng:

- **Dung lượng tối đa:** ví dụ chỉ giữ `C` entry và loại theo LRU/LFU. Lưu ý giới hạn **số entry** khác giới hạn **số byte** nếu mỗi giá trị có kích thước khác nhau.
- **TTL/thời hạn hiệu lực:** hủy hoặc làm mới dữ liệu sau một khoảng thời gian phù hợp nghiệp vụ.
- **Xóa theo sự kiện:** xóa khi tài khoản, phiên hoặc tác vụ kết thúc.
- **Weak reference/weak-key map:** phù hợp một số bảng ánh xạ phụ khi không muốn cache trở thành chủ sở hữu; không bảo đảm giá trị luôn tồn tại và không thay thế hoàn toàn giới hạn cache.

### 4.2. Closure, callback và listener giữ cả đồ thị đối tượng

Một callback có thể giữ tham chiếu đến các biến trong phạm vi bao ngoài. Nếu callback được đăng ký vào một đối tượng sống lâu, các đối tượng mà callback giữ cũng có thể sống lâu hơn dự kiến:

```javascript
function mountWidget(bus, dataset) {
  const onUpdate = () => {
    console.log(dataset.length); // Closure giữ tham chiếu tới dataset
  };
  bus.addEventListener("update", onUpdate);

  return () => {
    bus.removeEventListener("update", onUpdate);
  };
}

const cleanup = mountWidget(bus, largeDataset);
// Khi widget không còn dùng:
cleanup();
```

Ví dụ chỉ minh họa nguyên tắc: nếu `bus` còn sống và còn đăng ký `onUpdate`, nó có thể giữ closure và `dataset`. Khi kết thúc vòng đời widget, cần hủy đăng ký và giải phóng các tham chiếu sở hữu tương ứng. Với timer, subscription, stream, observer hay tác vụ bất đồng bộ, cũng cần định nghĩa đường **dispose/unsubscribe/cancel** rõ ràng.

### 4.3. Hàng đợi vòng: “đã lấy ra” nhưng ô cũ vẫn giữ đối tượng

Xét queue cài bằng mảng vòng. Một thao tác `dequeue` chỉ tăng chỉ số đầu hàng đợi mà **không xóa tham chiếu ở ô vừa lấy** sẽ làm đối tượng vẫn còn truy cập được qua mảng nội bộ:

```text
Trước dequeue:
items = [A, B, C, None], head=0, size=3

Sau dequeue nhưng quên xóa ô cũ:
items = [A, B, C, None], head=1, size=2
         ↑
         A không còn thuộc queue về mặt logic,
         nhưng mảng vẫn giữ tham chiếu mạnh đến A.
```

Trong Python, có thể xóa tham chiếu đúng lúc lấy phần tử:

```python
class RingQueue:
    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity phải dương")
        self.items = [None] * capacity
        self.head = 0
        self.size = 0

    def enqueue(self, value):
        if self.size == len(self.items):
            raise OverflowError("queue đầy")
        tail = (self.head + self.size) % len(self.items)
        self.items[tail] = value
        self.size += 1

    def dequeue(self):
        if self.size == 0:
            raise IndexError("queue rỗng")
        value = self.items[self.head]
        self.items[self.head] = None  # Bỏ tham chiếu mạnh ở ô đã lấy
        self.head = (self.head + 1) % len(self.items)
        self.size -= 1
        return value
```

**Bất biến cấu trúc:** `0 <= size <= capacity`, vị trí đuôi tính từ `head + size`, và các ô không còn chứa phần tử logic nên được xóa tham chiếu nếu muốn giải phóng đối tượng khi không còn chủ sở hữu khác. Cách sửa vẫn giữ `enqueue/dequeue` trong `O(1)` khi dung lượng cố định.

Lưu ý: queue vẫn còn quyền giữ **mảng đệm** có kích thước bằng dung lượng cấp phát. Giải phóng `A` không đồng nghĩa trả lại ngay toàn bộ vùng nhớ đệm. Đây là hai khái niệm bộ nhớ khác nhau.

## 5. Bất biến liên quan đến vòng đời trong cấu trúc dữ liệu

Một bất biến tốt không chỉ khẳng định thứ tự phần tử mà còn mô tả **ai được quyền giữ, sử dụng hoặc giải phóng từng nút**.

### 5.1. Danh sách liên kết: xóa nút và các bí danh

Với danh sách liên kết đôi:

```text
A <──> B <──> C
       ↑
     handle B
```

Muốn xóa `B`, cần cập nhật `A.next = C` và `C.prev = A`. Nhưng phần bộ nhớ của `B` xử lý ra sao còn tùy mô hình:

- **C/C++ sở hữu thủ công:** khi giải phóng `B`, mọi con trỏ ngoài cấu trúc trỏ đến `B` có thể thành dangling; không được tiếp tục dùng.
- **Ngôn ngữ có GC:** nếu `handle B` vẫn sống, `B` vẫn sống. Nếu `B.next` còn trỏ đến `C`, việc giữ `B` có thể vô tình giữ cả chuỗi nút phía sau.
- **Thiết kế có external handle:** cần quy định handle có mất hiệu lực sau khi xóa không, có hỗ trợ đánh dấu phiên bản (*generation*) hay kiểm tra trạng thái không.

Với đối tượng nút được tách khỏi danh sách nhưng có thể còn được tham chiếu bên ngoài, một bước vệ sinh hữu ích trong môi trường GC là xóa các liên kết không còn dùng của nút bị tách:

```python
# Giả sử node đang nằm giữa hai nút trong danh sách đôi.
before, after = node.prev, node.next
before.next = after
after.prev = before

node.prev = None
node.next = None    # Không giữ hai nhánh danh sách qua node đã tách
```

Đoạn mã giả định `node` không phải nút đầu/cuối, hai nút lân cận còn tồn tại và thuộc đúng danh sách. Trường hợp đầu, cuối hoặc danh sách chỉ một phần tử cần xử lý riêng. **Việc xóa liên kết là thao tác logic**, không có nghĩa phải tự `free` đối tượng trong mọi ngôn ngữ.

### 5.2. Cây: quyền sở hữu cha–con và liên kết ngược

Trong cây phân cấp, mô hình thường là **cha sở hữu con**; con có thể có tham chiếu ngược lên cha chỉ để hỗ trợ duyệt. Nếu cả hai hướng đều sở hữu bằng đếm tham chiếu, có thể tạo chu trình. Nếu cha được giải phóng nhưng con vẫn dùng con trỏ thô `parent`, có thể có dangling.

Một số chiến lược an toàn:

1. Xác định một chiều **sở hữu chính** (thường là gốc/cha quản lý toàn bộ cây con).
2. Đặt các liên kết ngược ở dạng **không sở hữu**, đồng thời bảo đảm quy tắc vòng đời hoặc kiểm tra tính hợp lệ.
3. Khi cắt hoặc chuyển cây con, cập nhật cả quan hệ cha–con và thông tin owner; không để nút vừa “thuộc cây cũ” vừa “thuộc cây mới” ngoài ý muốn.

Với cây lớn, việc xóa nút gốc của một cây con có thể giải phóng **rất nhiều** đối tượng hoặc khiến chúng không còn truy cập được; thời gian của thao tác giải phóng có thể phụ thuộc kích thước cây con. Vì thế cần đưa chi phí dọn dẹp vào phân tích nếu ứng dụng nhạy với độ trễ.

### 5.3. Đồ thị: cạnh không đồng nghĩa quyền sở hữu

Đồ thị thường có chu trình; đây là đặc tính bình thường của dữ liệu, không tự động là lỗi. Nhưng nếu biểu diễn mỗi cạnh bằng một tham chiếu **sở hữu** kiểu đếm tham chiếu, chu trình có thể trở thành chu trình sở hữu và giữ nút sống mãi.

Một phương án là **kho nút sở hữu tập trung** cộng với danh sách kề lưu ID hoặc liên kết không sở hữu:

```text
Graph owner:
  nodes: {id → Node}         (quản lý vòng đời nút)
  edges: {id → [neighborId]} (biểu diễn quan hệ, không tự sở hữu nút)
```

Khi xóa nút `u`, cần cân nhắc:

- Xóa `u` khỏi kho sở hữu.
- Xóa hoặc vô hiệu hóa mọi cạnh liên quan theo quy ước đồ thị có hướng/vô hướng.
- Xử lý các cấu trúc phụ như `visited`, `distance`, `parent`, cache đường đi và bảng ID.
- Ngăn các handle/ID cũ vô tình trỏ sang đối tượng mới khi ID được tái sử dụng.

Trong danh sách kề, chi phí xóa một nút và tất cả cạnh liên quan **phụ thuộc cách lập chỉ mục và số cạnh phải kiểm tra**; không thể mặc định là `O(1)`. Với đồ thị vô hướng, một cạnh `u–v` thường được biểu diễn ở cả `adj[u]` và `adj[v]`; chỉ xóa một phía sẽ phá bất biến.

### 5.4. Bảng băm và cache LRU: đồng bộ hai cấu trúc

Một cache LRU thường kết hợp bảng băm `key → node` với danh sách liên kết đôi xếp thứ tự sử dụng. Khi loại một mục:

1. Xóa entry tương ứng trong bảng băm.
2. Gỡ nút khỏi danh sách đôi.
3. Giải phóng hoặc bỏ các tham chiếu do cache sở hữu tới giá trị, theo mô hình runtime.

**Bất biến kép:** mỗi mục hợp lệ của bảng băm có đúng nút tương ứng trong danh sách; mỗi nút của danh sách có mục map tương ứng. Nếu chỉ xóa khỏi danh sách mà giữ entry map, cache tiếp tục giữ đối tượng; nếu giải phóng node trong C++ nhưng giữ map trỏ đến node, truy cập sau đó gây dangling.

Thao tác gỡ nút trong danh sách đôi là `O(1)` khi đã có tham chiếu hợp lệ đến nút; tra cứu và xóa khóa từ bảng băm thường có kỳ vọng `O(1)` dưới giả định băm phù hợp. Chi phí dọn dẹp payload lớn hoặc tài nguyên ngoài heap có thể cao hơn mô hình thao tác cơ bản.

## 6. So sánh các sự cố bằng ví dụ cụ thể

| Tình huống | Lỗi cốt lõi | Có thể xảy ra ở đâu? | Hướng khắc phục |
| --- | --- | --- | --- |
| `free(node)` rồi vẫn duyệt `node.next` | Con trỏ treo / use-after-free | Danh sách, cây, đồ thị viết bằng C/C++ | Quy định owner, không dùng handle sau giải phóng, kiểm tra lifetime |
| Giữ con trỏ vào phần tử `vector` sau tái cấp phát | Tham chiếu/iterator bị vô hiệu hóa | Mảng động C++ | Lấy lại vị trí/tham chiếu sau khi vector thay đổi |
| `malloc` nhưng quên `free` ở một nhánh xử lý lỗi | Rò rỉ bộ nhớ native | Tự triển khai buffer, stack/queue/cây | Dọn dẹp trên mọi đường đi; ưu tiên RAII hoặc cơ chế tự động |
| Hai `shared_ptr` sở hữu nhau theo chu trình | Chu trình sở hữu không được đếm tham chiếu thu hồi | Cây có parent, đồ thị | Dùng cạnh sở hữu rõ ràng và weak/non-owning back-reference |
| Queue lấy phần tử nhưng vẫn giữ đối tượng ở ô cũ | Giữ tham chiếu không cần thiết | Queue vòng, object pool | Xóa ô không còn thuộc cấu trúc logic |
| Cache không giới hạn chứa kết quả mọi truy vấn | Tăng trưởng bộ nhớ không giới hạn theo số khóa | Hash map, memoization, LRU sai chính sách | TTL, giới hạn theo số entry/byte, loại bỏ khi hết nhu cầu |
| Listener đã hết chức năng nhưng chưa hủy đăng ký | Closure giữ đồ thị đối tượng | UI, stream, event bus | Unsubscribe/dispose khi kết thúc vòng đời |

Một hệ thống có thể tiêu thụ ngày càng nhiều RAM dù **không tồn tại rò rỉ native** nào: mọi đối tượng cũ vẫn truy cập được từ một `Map` toàn cục. Ngược lại, lỗi use-after-free có thể xuất hiện ngay khi lượng RAM hầu như không tăng. Cần phân loại đúng triệu chứng trước khi sửa.

## 7. Chẩn đoán: từ triệu chứng đến đường tham chiếu

Khi nghi ngờ lỗi bộ nhớ, làm theo trình tự có thể kiểm chứng:

### Bước 1. Xác định đối tượng hoặc vùng nhớ tăng bất thường

Theo dõi **số lượng phần tử logic** trong cấu trúc (số node, entry cache, queue pending), **dung lượng cấp phát** (capacity), **số object còn sống** và **bộ nhớ tiến trình** qua nhiều chu kỳ tải giống nhau.

Phân biệt:

- **Số phần tử logic tăng cùng tải thực tế:** có thể chỉ là nhu cầu sử dụng đang tăng.
- **Số phần tử logic giảm nhưng object vẫn sống nhiều:** nghi tham chiếu còn được giữ.
- **Heap đã giải phóng object nhưng RSS không giảm:** có thể do allocator/runtime giữ vùng nhớ dự trữ hoặc phân mảnh, không đủ để kết luận leak.
- **Chương trình crash hoặc dữ liệu hỏng sau `delete/free` hay tái cấp phát:** ưu tiên kiểm tra dangling, use-after-free và vô hiệu hóa iterator.

### Bước 2. Tìm đường giữ đối tượng hoặc nguồn sở hữu

Với runtime có GC, dùng heap snapshot/profiler (khi có) để lần theo đường từ **GC root → đối tượng giữ → đối tượng bị giữ**. Với C/C++, công cụ như **AddressSanitizer** hỗ trợ tìm truy cập bộ nhớ không hợp lệ, còn **LeakSanitizer** hoặc trình kiểm tra leak phù hợp hỗ trợ phát hiện vùng cấp phát không được thu hồi. Phương pháp và mức độ hỗ trợ tùy compiler, nền tảng và chế độ build.

Đặc biệt kiểm tra:

- Map/list tĩnh hoặc toàn cục, registry, cache, pool, hàng chờ lỗi.
- Listener, timer, closure, callback và subscription chưa hủy.
- Hai chiều liên kết trong cây/danh sách/đồ thị.
- Handle bên ngoài cấu trúc có thể còn trỏ tới nút đã xóa.
- Bộ đệm, mảng đã tăng dung lượng nhưng không thu nhỏ hoặc không xóa entry.

### Bước 3. Đối chiếu với bất biến và chính sách vòng đời

Hỏi: “Sau khi **remove/dequeue/evict/close** kết thúc, tham chiếu nào **bắt buộc phải mất**? Ai còn quyền giữ dữ liệu? Có luồng xử lý lỗi nào bỏ qua bước giải phóng không?”

Thử lại trên một chuỗi nhỏ có thể tái hiện:

```text
create 10_000 objects
insert into structure
remove / dequeue / evict all
release external handles
inspect reachable objects or native allocations
repeat a few cycles
```

Chỉ mong đợi một đối tượng **đủ điều kiện thu hồi** khi không còn owner hợp lệ nào cần nó. Với GC, việc thu hồi có thể bị trì hoãn; khi đánh giá bằng profiler phải tôn trọng cơ chế thu gom của runtime thay vì yêu cầu bộ nhớ giảm ngay lập tức.

### Bước 4. Sửa mô hình sở hữu, sau đó đo lại

Giải quyết nguyên nhân gốc: thay đổi quy tắc ownership, xóa tham chiếu cũ, hủy subscription, giới hạn cache hoặc điều chỉnh API để giảm khả năng sử dụng handle đã mất hiệu lực. Sau sửa, xác minh **cả hành vi** lẫn **tốc độ tăng bộ nhớ sau nhiều chu kỳ**; một lần chạy ngắn thường chưa đủ chứng minh leak đã hết.

## 8. Chi phí thời gian, bộ nhớ và đánh đổi thiết kế

Giữ hoặc giải phóng tham chiếu cũng là một thao tác của cấu trúc dữ liệu. Mô hình phân tích cần bao gồm chi phí dọn dẹp nếu đáng kể:

| Thiết kế | Thời gian điển hình | Bộ nhớ và hệ quả |
| --- | --- | --- |
| Queue vòng `dequeue` và xóa ô cũ | `O(1)` | Không giữ giá trị đã dequeue qua mảng; vẫn dùng đệm `O(C)` với `C` là capacity |
| Danh sách đôi gỡ nút đã biết | `O(1)` sửa liên kết | Không tự giải quyết mọi external handle; payload có thể còn sống nếu có owner khác |
| Cache LRU `get/put/evict` dùng map + danh sách đôi | Kỳ vọng `O(1)` cho cập nhật cấu trúc trong mô hình hash phù hợp | Dùng `O(C)` entry khi có giới hạn `C`; kích thước byte phụ thuộc payload |
| Đồ thị xóa nút và các cạnh liên quan | Phụ thuộc cách biểu diễn/chỉ mục; có thể phải duyệt nhiều cạnh | Cần dọn cả cạnh và chỉ mục phụ để tránh giữ node hoặc ID lỗi thời |
| `vector` tái cấp phát | `O(n)` cho lần di chuyển `n` phần tử | Con trỏ/iterator cũ mất hiệu lực; tăng dung lượng có thể làm tăng đỉnh bộ nhớ |
| Thu hồi cây con `k` nút | Có thể cần `O(k)` công việc hủy nút/tài nguyên | Giải phóng được `O(k)` nút nếu không còn chủ sở hữu khác và cơ chế thu hồi thích hợp |

**Giới hạn Big-O không thay thế chính sách vòng đời.** Một thao tác `O(1)` có thể tạo leak nếu bỏ sót một tham chiếu; một cấu trúc dùng đúng `O(n)` bộ nhớ theo độ phức tạp lý thuyết vẫn có thể tăng không giới hạn nếu `n` là **tổng số đối tượng từng được xử lý**, thay vì số đối tượng đang hoạt động.

Với hệ thống nhạy độ trễ, cần lưu ý việc thu hồi một đồ thị đối tượng lớn hoặc chạy GC có thể tạo khoảng dừng. Không nên giả định “gỡ một con trỏ là `O(1)`” đồng nghĩa **mọi công việc huỷ tài nguyên kèm theo** cũng `O(1)`.

## 9. Ví dụ tích hợp: hệ thống hàng đợi tác vụ

Giả sử một nền tảng học tập nhận yêu cầu chấm bài và dùng:

1. **Queue vòng** để giữ tác vụ chờ xử lý.
2. **Hash map** `jobId → Job` để tra cứu trạng thái.
3. **Cache** để giữ kết quả gần đây.
4. **Đồ thị phụ thuộc** để xác định tác vụ nào chỉ được chạy sau tác vụ khác.

Khi một tác vụ `J` hoàn tất, chương trình cần quyết định rõ:

- Ô queue chứa `J` phải được xóa tham chiếu sau `dequeue`.
- Entry map có thể chuyển từ trạng thái “đang chạy” sang “hoàn tất”, nhưng phải có **chính sách thời hạn hoặc xóa** nếu không muốn map giữ mọi Job mãi mãi.
- Cache kết quả cần giới hạn theo số mục, thời hạn hoặc ngân sách byte.
- Cạnh phụ thuộc không còn cần thiết phải được loại theo quy tắc đồ thị; tránh để `J` được giữ sống qua các nút khác.
- Nếu có worker native giữ con trỏ/handle tới `J`, không được giải phóng `J` trước khi worker ngừng dùng; nếu có hủy tác vụ, phải phân biệt **hủy logic** với **giải phóng bộ nhớ**.

Một bất biến toàn hệ thống có thể diễn đạt như sau:

> Mỗi tác vụ đang hoạt động có chủ sở hữu xác định; tác vụ đã kết thúc chỉ được giữ bởi những cấu trúc có chính sách lưu giữ công khai; mọi đường truy cập sau khi giải phóng phải bị vô hiệu hóa hoặc kiểm tra an toàn.

Bất biến này nối **tính đúng đắn của thao tác** với **giới hạn bộ nhớ**. Nếu chỉ kiểm tra FIFO của queue mà bỏ qua việc xóa tham chiếu sau `dequeue`, chương trình có thể đúng kết quả nhưng vẫn tiêu tốn RAM không cần thiết.

## 10. Những nhầm lẫn cần tránh

1. **“Con trỏ khác `NULL` nghĩa là đối tượng còn sống.”** Sai: con trỏ có thể treo sau `free/delete` hoặc tái cấp phát.
2. **“Đặt `p = nullptr` là đủ để hết leak/dangling.”** Sai: đặt trước `delete` có thể làm mất đường giải phóng; đặt sau `delete` không cập nhật các con trỏ bí danh khác.
3. **“GC sẽ dọn mọi đối tượng mà ứng dụng không còn dùng.”** Sai: GC thường dựa trên khả năng truy cập, không suy đoán mục đích nghiệp vụ; đối tượng còn được giữ bởi cache/listener có thể tiếp tục sống.
4. **“Đồ thị có chu trình là leak.”** Sai: chu trình là quan hệ dữ liệu bình thường. Leak phụ thuộc cơ chế sở hữu/thu hồi và đường tham chiếu từ roots.
5. **“Xóa node khỏi danh sách là đã giải phóng toàn bộ dữ liệu của node.”** Không chắc: có thể còn external handle hoặc nút vẫn giữ các tham chiếu khác.
6. **“RAM tiến trình chưa giảm tức là leak.”** Không đủ cơ sở: GC, allocator, bộ nhớ dự trữ và phân mảnh làm số liệu bộ nhớ tiến trình khác số đối tượng còn sống.
7. **“Weak reference luôn là cách tốt để sửa leak.”** Sai: tham chiếu yếu không giữ đối tượng sống; dùng không đúng có thể khiến dữ liệu biến mất trước khi ứng dụng cần. Với cache cần bảo đảm tồn tại, giới hạn dung lượng và quy tắc loại bỏ thường rõ ràng hơn.
8. **“`O(1)` cho thao tác xóa nghĩa là dọn dẹp luôn `O(1)`.”** Sai: destructor, cleanup và thu hồi cả cây con có thể phát sinh công việc tỷ lệ quy mô dữ liệu.

## 11. Tự kiểm tra hiểu biết

**Câu 1.** Một danh sách liên kết C++ xóa nút `B` bằng `delete`, nhưng một biến `cursor` ở hàm khác vẫn giữ địa chỉ của `B`. Đây là vấn đề gì?

*Gợi ý:* `cursor` là con trỏ treo. Đọc `cursor->next` có thể gây use-after-free. Cần thiết kế API/ownership để caller không dùng handle sau khi node bị xóa.

**Câu 2.** Một cache Python chứa 200.000 đối tượng qua một dictionary toàn cục; những đối tượng đó đã hết giá trị sử dụng nhưng dictionary vẫn giữ chúng. Đó có phải dangling không?

*Gợi ý:* Không. Đối tượng vẫn còn sống và được tham chiếu mạnh; đây là tình huống **retention**, có thể được gọi là rò rỉ logic nếu dữ liệu tiếp tục tích lũy ngoài ý muốn.

**Câu 3.** Một mảng vòng dung lượng `1.000` vừa `dequeue` toàn bộ phần tử, `size=0` nhưng `items` còn chứa nhiều tham chiếu tới đối tượng lớn. Cần sửa gì?

*Gợi ý:* Khi lấy phần tử, gán ô cũ thành `None`/`null` (hoặc xóa reference tương đương), đồng thời duy trì đúng head/size. Việc này cho phép các đối tượng không còn owner khác trở thành đối tượng có thể thu hồi.

**Câu 4.** Một cây C++ dùng `shared_ptr` cho cả `parent` và `children`. Vì sao giải phóng biến root có thể không dọn cây?

*Gợi ý:* Các node có thể giữ nhau bằng chu trình tham chiếu sở hữu. Dùng hướng sở hữu chính cha → con và liên kết ngược không sở hữu (như `weak_ptr`, hoặc con trỏ thô chỉ khi có bảo đảm vòng đời) để phá chu trình.

**Câu 5.** Queue logic chỉ chứa 20 tác vụ nhưng RSS tiến trình vẫn cao sau lúc xử lý 100.000 tác vụ. Có thể kết luận đã leak không?

*Gợi ý:* Chưa. Hãy so sánh `size`, `capacity`, live objects, đường tham chiếu và cách runtime/allocator giữ bộ nhớ. RSS cao có thể do đệm dự phòng, retention hoặc allocator chưa trả RAM cho hệ điều hành.

## 12. Ghi nhớ trọng tâm

- **Dangling:** tham chiếu còn đó nhưng đối tượng/vùng nhớ đã hết hiệu lực; không truy cập qua con trỏ treo.
- **Memory leak:** tài nguyên được cấp phát nhưng không được thu hồi đúng vòng đời; trong hệ native cần có chủ sở hữu và đường cleanup rõ ràng.
- **Unnecessary retention:** đối tượng còn truy cập được từ một owner nhưng không còn hữu ích; GC không biết mục đích nghiệp vụ để tự xóa tham chiếu.
- **Ownership và reachability là hai câu hỏi khác nhau:** liên kết trong danh sách, cây hoặc đồ thị không mặc nhiên là liên kết sở hữu.
- **Bất biến về tham chiếu phải được duy trì sau mọi thao tác:** `insert`, `remove`, `dequeue`, `evict`, `resize` và `destroy`.
- **Độ phức tạp bộ nhớ phải tính dữ liệu còn bị giữ và chính sách thu hồi**, không chỉ đếm phần tử đang hiển thị.

Khi thiết kế hoặc sửa một cấu trúc dữ liệu, hãy xác định **ai sở hữu từng đối tượng, khi nào đối tượng hết vòng đời, tham chiếu nào còn hợp lệ sau mỗi phép cập nhật và điều kiện nào cho phép thu hồi bộ nhớ**. Trả lời nhất quán bốn câu hỏi đó giúp tránh cả lỗi an toàn bộ nhớ lẫn mức sử dụng RAM tăng âm thầm khi chương trình chạy lâu.
