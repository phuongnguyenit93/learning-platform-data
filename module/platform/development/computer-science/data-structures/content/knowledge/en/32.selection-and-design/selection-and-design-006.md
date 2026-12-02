# Lựa chọn và thiết kế

## Giữ ổn định danh tính phần tử, tham chiếu và thứ tự duyệt

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES (Cấu trúc dữ liệu)**, ta lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị dựa trên bất biến, thao tác cùng chi phí thời gian và bộ nhớ. Khi một ứng dụng giữ tham chiếu đến phần tử trong cấu trúc, còn nhiều nơi cần nhận diện hoặc duyệt các phần tử đó, có thêm ba câu hỏi quan trọng: phần tử có giữ nguyên danh tính sau khi cấu trúc thay đổi không, tham chiếu có còn hợp lệ không, và thứ tự duyệt có ổn định không?

Ba câu hỏi này liên quan nhưng không đồng nhất. Một phần tử có thể giữ nguyên danh tính logic dù vị trí vật lý thay đổi. Một con trỏ có thể còn trỏ đến vùng nhớ hợp lệ nhưng sau thao tác sắp xếp lại đang đại diện cho phần tử khác. Một bảng có thể lưu đúng toàn bộ dữ liệu nhưng trả về thứ tự duyệt khác sau khi thêm khóa hoặc mở rộng bảng. Thiết kế tốt cần quy định rõ các thuộc tính này thay vì để người dùng cấu trúc tự suy đoán.

## 1. Phân biệt danh tính, giá trị và vị trí

Một phần tử thường có ba khía cạnh:

- **Danh tính (identity):** cho biết đây là đối tượng logic nào trong suốt vòng đời mà ứng dụng quy định. Ví dụ: mã đơn hàng, ID người dùng hoặc ID đỉnh trong đồ thị.
- **Giá trị (value):** dữ liệu hiện tại của đối tượng, có thể thay đổi theo thời gian. Ví dụ: tên, trạng thái đơn hàng hoặc trọng số của một cạnh.
- **Vị trí (location):** nơi đối tượng đang được lưu trong bộ nhớ hoặc trong cấu trúc. Ví dụ: địa chỉ con trỏ, chỉ số mảng, bucket của bảng băm hoặc nút trong cây.

Không nên dùng vị trí làm danh tính nếu cấu trúc có thể di chuyển hoặc sắp xếp lại phần tử. Ví dụ, phần tử ở `vector[3]` hôm nay có thể chuyển sang `vector[5]` sau khi chèn phần tử mới. Nếu ứng dụng lưu chỉ số `3` để nhận diện một người dùng, nó có thể vô tình trỏ sang người dùng khác.

Tương tự, địa chỉ bộ nhớ không phải ID bền vững. Khi một đối tượng bị giải phóng, bộ cấp phát có thể dùng lại cùng địa chỉ cho đối tượng mới. Con trỏ cũ khi đó có thể trở thành con trỏ treo, hoặc một phép kiểm tra địa chỉ đơn giản có thể nhầm đối tượng mới với đối tượng cũ.

Một mô hình đơn giản là lưu ID ổn định trong phần tử:

```cpp
#include <cstdint>
#include <string>

struct User {
    std::uint64_t id;  // Danh tính logic, không đổi trong vòng đời.
    std::string name;  // Giá trị có thể thay đổi.
};
```

Nếu người dùng được chuyển từ mảng sang bảng băm hoặc được sắp xếp theo tên, `id` vẫn nhận diện cùng một người. Chỉ số và địa chỉ có thể đổi mà không ảnh hưởng đến danh tính logic.

### 1.1. Danh tính không nhất thiết là khóa duy nhất trong mọi phạm vi

ID cần có phạm vi và quy tắc duy nhất rõ ràng. Một số ID chỉ duy nhất trong một bảng hoặc một phiên làm việc; số khác duy nhất toàn hệ thống. Nếu dữ liệu được hợp nhất từ nhiều nguồn, cần ghép namespace hoặc nguồn tạo ID để tránh va chạm.

ID cũng cần quy tắc tái sử dụng. Nếu ID đã xóa được cấp lại ngay, một tham chiếu cũ có thể vô tình nhận diện đối tượng mới. Với đối tượng tồn tại lâu hoặc được tham chiếu từ nhiều thành phần, ID đơn điệu, UUID hoặc handle có phiên bản thường an toàn hơn.

## 2. Tham chiếu, con trỏ, iterator và handle

Các cách truy cập phần tử không có cùng hợp đồng:

| Cách truy cập | Ý nghĩa | Rủi ro chính |
|---|---|---|
| Chỉ số mảng | Vị trí tương đối trong dãy hiện tại | Chèn, xóa, sắp xếp hoặc thay đổi kích thước làm chỉ số chỉ sang phần tử khác |
| Con trỏ | Địa chỉ bộ nhớ của đối tượng | Có thể treo khi đối tượng bị xóa hoặc vùng chứa được cấp phát lại; địa chỉ có thể được tái sử dụng |
| Tham chiếu ngôn ngữ | Bí danh đến một đối tượng | Không tự kéo dài vòng đời đối tượng; có thể trở thành không hợp lệ khi đối tượng bị hủy |
| Iterator | Đối tượng dùng để duyệt cấu trúc | Có quy tắc invalidation riêng của từng container và thao tác |
| Handle / ID | Mã gián tiếp để tìm đối tượng | Cần kiểm tra còn tồn tại, đúng phiên bản và đúng phạm vi |

**Tính hợp lệ của tham chiếu** (reference validity) trả lời câu hỏi liệu ta còn được phép dùng con trỏ, tham chiếu hoặc iterator đó hay không. **Tính ổn định danh tính** trả lời câu hỏi liệu nó còn đại diện cho đúng đối tượng logic ban đầu hay không. Hai thuộc tính có thể tách rời.

Ví dụ, khi sắp xếp một `vector<User>` bằng cách hoán đổi các đối tượng, địa chỉ tại một vị trí vẫn có thể hợp lệ, nhưng đối tượng nằm ở địa chỉ đó có thể đã đổi. Nếu ứng dụng cần giữ danh tính gắn với một vị trí địa chỉ cụ thể, việc sắp xếp trực tiếp các đối tượng sẽ phá vỡ giả định đó. Có thể thay vào đó sắp xếp các ID hoặc con trỏ/handle đến đối tượng được lưu ổn định.

## 3. Quy tắc invalidation của các cấu trúc phổ biến

Mỗi cấu trúc dữ liệu có quy tắc riêng về việc thao tác nào làm mất hiệu lực iterator, con trỏ hoặc tham chiếu. Cần đọc hợp đồng của container và API đang dùng, không suy rộng từ một cấu trúc sang cấu trúc khác.

| Cấu trúc C++ | Thao tác | Ảnh hưởng điển hình đến tham chiếu / iterator |
|---|---|---|
| `std::vector` | Tăng dung lượng khiến reallocation | Mọi con trỏ, tham chiếu và iterator đến phần tử cũ bị vô hiệu hóa |
| `std::vector` | `insert` không reallocate | Iterator và tham chiếu tại hoặc sau vị trí chèn bị vô hiệu hóa; các phần tử trước vị trí chèn vẫn hợp lệ |
| `std::vector` | `erase` | Iterator và tham chiếu tại hoặc sau vị trí xóa bị vô hiệu hóa; các phần tử trước đó vẫn hợp lệ |
| `std::list` | Chèn phần tử | Iterator và tham chiếu đến phần tử hiện có vẫn hợp lệ |
| `std::list` | Xóa một nút | Chỉ iterator và tham chiếu đến nút bị xóa mất hiệu lực |
| `std::map` | Chèn phần tử | Iterator và tham chiếu đến phần tử hiện có vẫn hợp lệ |
| `std::map` | Xóa một phần tử | Chỉ iterator và tham chiếu đến phần tử bị xóa mất hiệu lực |
| `std::unordered_map` | Rehash | Iterator bị vô hiệu hóa; con trỏ và tham chiếu đến phần tử hiện có vẫn hợp lệ |
| `std::unordered_map` | Xóa một phần tử | Con trỏ, tham chiếu và iterator đến phần tử bị xóa mất hiệu lực |

Các quy tắc trên nói về tính hợp lệ của đối tượng truy cập theo container chuẩn C++; chúng không bảo đảm rằng một iterator còn hợp lệ sẽ quan sát cùng thứ tự hoặc cùng giá trị logic sau mọi thay đổi. Ví dụ, iterator của `std::unordered_map` có thể bị vô hiệu hóa khi rehash, dù đối tượng phần tử vẫn còn tồn tại và con trỏ/tham chiếu đến phần tử đó vẫn hợp lệ.

### 3.1. Vector: nhanh và liên tục, nhưng có thể di chuyển phần tử

`std::vector` lưu phần tử liên tục trong bộ nhớ. Truy cập theo chỉ số nhanh và duyệt tuần tự tận dụng locality tốt. Khi vượt `capacity()`, vector thường cấp phát vùng nhớ mới, chuyển hoặc di chuyển các phần tử sang đó rồi giải phóng vùng cũ.

```cpp
#include <vector>

std::vector<int> values{10, 20, 30};
int* saved = &values[1];

values.push_back(40); // Có thể reallocate nếu capacity đã đầy.

// Nếu push_back gây reallocation, saved không còn hợp lệ.
```

`reserve()` có thể giảm số lần reallocation nếu biết trước kích thước gần đúng, nhưng không biến mọi tham chiếu thành ổn định vĩnh viễn. Chèn hoặc xóa ở giữa vector vẫn có thể làm thay đổi vị trí các phần tử phía sau. Nếu cần giữ danh tính, hãy lưu ID hoặc dùng một tầng gián tiếp.

### 3.2. Danh sách liên kết: ổn định nút, nhưng không ổn định thứ tự logic

Danh sách liên kết thường cấp phát từng nút riêng. Chèn một nút không cần di chuyển các nút khác, vì vậy iterator và tham chiếu đến nút hiện có thường được giữ nguyên. Tuy nhiên, xóa nút làm mọi tham chiếu đến chính nút đó mất hiệu lực.

Danh sách liên kết cũng không bảo đảm thứ tự duyệt bất biến: chèn, xóa hoặc nối danh sách có thể thay đổi thứ tự các nút. Việc một địa chỉ nút không đổi không có nghĩa thứ tự của nó trong danh sách không đổi.

### 3.3. Bảng băm: rehash và thứ tự duyệt

Khi bảng băm cần tăng số bucket hoặc thay đổi cách phân phối khóa, nó có thể **rehash**. Với `std::unordered_map`, rehash làm iterator bị vô hiệu hóa, nhưng không làm mất hiệu lực con trỏ và tham chiếu đến các phần tử hiện có theo hợp đồng của container chuẩn.

Điều này không có nghĩa nên lưu iterator lâu dài. Nếu cần duyệt tiếp sau một lần chèn có thể gây rehash, hãy lấy iterator mới hoặc lưu khóa/ID rồi tra cứu lại. Thứ tự duyệt của bảng băm không được bảo đảm theo thứ tự chèn hay thứ tự khóa; rehash có thể làm thứ tự thay đổi.

## 4. Thiết kế handle ổn định

Khi cần tham chiếu đến đối tượng qua nhiều lần thêm, xóa hoặc tái tổ chức cấu trúc, có thể dùng **handle**: một giá trị nhỏ nhận diện vị trí logic thông qua một bảng ánh xạ nội bộ.

### 4.1. Handle gồm chỉ số và thế hệ

Một mẫu thường gặp là cặp `(slot, generation)`:

- `slot` xác định ô trong bảng lưu trữ.
- `generation` xác định phiên bản của đối tượng từng chiếm ô đó.

Khi xóa đối tượng, hệ thống tăng generation trước khi tái sử dụng slot. Handle cũ mang generation trước đó sẽ không còn khớp và bị từ chối.

```cpp
#include <cstdint>
#include <optional>
#include <vector>

struct Handle {
    std::uint32_t slot;
    std::uint32_t generation;
};

struct Item {
    int value;
};

struct Slot {
    std::uint32_t generation = 1;
    std::optional<Item> item;
};

class ItemStore {
public:
    Item* get(Handle handle) {
        if (handle.slot >= slots_.size()) {
            return nullptr;
        }

        Slot& slot = slots_[handle.slot];
        if (!slot.item || slot.generation != handle.generation) {
            return nullptr;
        }
        return &*slot.item;
    }

private:
    std::vector<Slot> slots_;
};
```

Đây là phần minh họa tra cứu; một kho lưu trữ hoàn chỉnh còn cần API tạo/xóa slot, quản lý danh sách slot trống và chính sách tràn generation. Handle vẫn có thể ổn định qua reallocation của `vector<Slot>` vì nó lưu chỉ số và thế hệ, không lưu địa chỉ. Tuy nhiên, con trỏ `Item*` trả về từ `get()` chỉ dùng an toàn khi kho không tái cấp phát hoặc xóa phần tử trong thời gian con trỏ được giữ. Khi cần truy cập lại sau một thao tác có thể thay đổi kho, hãy tra cứu handle lần nữa.

### 4.2. Khi nào dùng ID đơn giản, khi nào dùng generation?

- Dùng ID bất biến khi đối tượng có danh tính nghiệp vụ riêng và không tái sử dụng ID trong phạm vi cần bảo đảm.
- Dùng handle có generation khi slot bộ nhớ được tái sử dụng và cần phát hiện handle cũ.
- Dùng con trỏ sở hữu hoặc smart pointer khi vòng đời đối tượng được quản lý bằng quyền sở hữu và chia sẻ tham chiếu.
- Dùng chỉ số khi vị trí là một phần của ý nghĩa dữ liệu, chẳng hạn phần tử thứ `i` trong một vector kết quả cố định.

Generation counter có thể tràn nếu slot được tái sử dụng cực nhiều lần với bộ đếm quá nhỏ. Trong hệ thống yêu cầu độ tin cậy cao, chọn độ rộng phù hợp, xác định chính sách khi tràn và tránh tái sử dụng handle theo cách khiến một handle cũ có thể khớp lại.

## 5. Thứ tự duyệt là một hợp đồng riêng

Thứ tự duyệt cho biết cấu trúc trả về phần tử theo trình tự nào. Có nhiều loại thứ tự:

- **Thứ tự lưu trữ:** theo vị trí hiện tại trong mảng hoặc liên kết hiện tại của danh sách.
- **Thứ tự chèn:** theo thời điểm phần tử được thêm vào, nếu cấu trúc có chủ đích duy trì thông tin này.
- **Thứ tự khóa:** theo quy tắc so sánh khóa, thường gặp ở cây tìm kiếm hoặc `std::map`.
- **Thứ tự ưu tiên:** theo khóa ưu tiên cao/thấp nhất, như heap hoặc priority queue.
- **Thứ tự duyệt đồ thị/cây:** theo thuật toán DFS, BFS, inorder, preorder, postorder và thứ tự xét các nhánh.

Không nên gọi tất cả các loại trên là “thứ tự tự nhiên”. Nếu API không cam kết thứ tự, người gọi không nên dựa vào thứ tự tình cờ quan sát được trong một lần chạy.

### 5.1. Vector và list

Với vector, thứ tự duyệt là thứ tự phần tử hiện tại theo chỉ số. Chèn ở giữa dịch các phần tử phía sau; sắp xếp thay đổi thứ tự. Với list, thứ tự duyệt đi theo liên kết `next` từ đầu đến cuối; chèn hoặc nối danh sách có thể thay đổi trình tự này.

Nếu cần thứ tự chèn trong khi vẫn cần tra cứu nhanh theo khóa, có thể duy trì hai cấu trúc: một bảng băm từ ID đến đối tượng và một vector các ID theo thứ tự chèn. Khi xóa, cần cập nhật cả hai cấu trúc hoặc dùng tombstone/compaction theo một chính sách rõ ràng. Hai cấu trúc phải được cập nhật như một đơn vị logic để tránh lệch nhau.

### 5.2. Map và unordered_map

`std::map` duyệt khóa theo thứ tự của comparator. `std::unordered_map` duyệt theo tổ chức bucket và không cam kết thứ tự khóa hay thứ tự chèn. Không nên viết kiểm thử phụ thuộc vào thứ tự tình cờ của unordered map.

Nếu kết quả cần ổn định để ghi file, tạo checksum, hiển thị hoặc so sánh giữa các lần chạy, hãy trích khóa ra rồi sắp xếp theo quy tắc rõ ràng:

```cpp
#include <algorithm>
#include <string>
#include <unordered_map>
#include <vector>

std::unordered_map<std::string, int> scores;
std::vector<std::string> keys;

keys.reserve(scores.size());
for (const auto& [key, value] : scores) {
    keys.push_back(key);
}
std::sort(keys.begin(), keys.end());

for (const auto& key : keys) {
    write_record(key, scores.at(key));
}
```

Ví dụ tạo thứ tự theo khóa tăng dần. Nếu comparator không xác định thứ tự toàn phần hoặc có nhiều giá trị tương đương, cần bổ sung quy tắc tie-break để kết quả thực sự xác định.

### 5.3. Heap và priority queue

Heap chỉ bảo đảm quan hệ ưu tiên giữa cha và con. Nó không bảo đảm toàn bộ phần tử được lưu theo thứ tự đã sắp xếp. Duyệt mảng nền của heap không tạo ra dãy tăng dần; muốn lấy thứ tự ưu tiên, cần liên tục lấy phần tử đỉnh hoặc sao chép heap rồi pop trên bản sao.

Nếu nhiều phần tử có cùng độ ưu tiên và ứng dụng muốn giữ thứ tự đến trước được xử lý trước, cần thêm số thứ tự chèn làm tiêu chí phụ:

```cpp
#include <cstdint>
#include <queue>
#include <vector>

struct Task {
    int priority;              // Số nhỏ hơn được xử lý trước.
    std::uint64_t sequence;    // Tăng theo thứ tự thêm vào.
    int id;
};

struct Later {
    bool operator()(const Task& a, const Task& b) const {
        if (a.priority != b.priority) {
            return a.priority > b.priority;
        }
        return a.sequence > b.sequence;
    }
};

std::priority_queue<Task, std::vector<Task>, Later> ready;
```

Với comparator này, task có `priority` nhỏ nhất nằm ở đỉnh; nếu bằng nhau, task có `sequence` nhỏ nhất nằm trước. Nếu không có trường tie-break, thứ tự giữa các phần tử cùng độ ưu tiên không được bảo đảm là FIFO.

### 5.4. Stable sort

`std::stable_sort` giữ nguyên thứ tự tương đối của các phần tử có khóa so sánh tương đương. Ví dụ, nếu sắp xếp bản ghi theo điểm, các bản ghi cùng điểm vẫn giữ thứ tự trước đó.

```cpp
#include <algorithm>
#include <vector>

struct Result {
    int score;
    int original_position;
};

std::stable_sort(results.begin(), results.end(),
    [](const Result& a, const Result& b) {
        return a.score > b.score;
    });
```

Stable sort chỉ giữ thứ tự tương đối từ đầu vào hiện tại. Nếu đầu vào đến từ một bảng băm có thứ tự không xác định, stable sort không làm kết quả ổn định giữa các lần chạy. Muốn kết quả xác định, hãy sắp theo khóa phụ ổn định, chẳng hạn `(score giảm dần, id tăng dần)`.

## 6. Thứ tự duyệt cây và đồ thị

Với cây, inorder, preorder, postorder và level-order là các quy tắc duyệt khác nhau. Một cây tìm kiếm nhị phân có thể cho thứ tự khóa tăng dần khi duyệt inorder, nhưng nếu cấu trúc thay đổi hoặc cây không giữ bất biến tìm kiếm, kết quả không còn mang ý nghĩa đó.

Với đồ thị, BFS và DFS phụ thuộc vào thứ tự xét các đỉnh kề. Nếu danh sách kề là vector, thứ tự thường theo thứ tự thêm cạnh hiện tại. Nếu danh sách kề được xây từ bảng băm, thứ tự có thể thay đổi theo bucket hoặc rehash. Hai lần chạy cùng thuật toán có thể tạo thứ tự thăm khác dù tập đỉnh và cạnh giống nhau.

Để tạo thứ tự duyệt xác định:

1. Dùng ID đỉnh ổn định.
2. Sắp xếp danh sách đỉnh kề theo ID hoặc một comparator được công bố.
3. Xác định rõ quy tắc xử lý khi có nhiều đỉnh cùng mức hoặc nhiều đường đi đến một đỉnh.
4. Không phụ thuộc vào địa chỉ bộ nhớ hoặc thứ tự bucket để quyết định nhánh tiếp theo.

Sắp xếp danh sách kề có chi phí. Nếu đỉnh `u` có `deg(u)` hàng xóm, sắp xếp danh sách kề của tất cả đỉnh có thể tốn tổng cộng `O(Σ deg(u) log deg(u))`. Có thể trả chi phí này lúc xây dựng đồ thị để các lần duyệt sau có thứ tự ổn định.

## 7. Duyệt trong khi cấu trúc bị thay đổi

Một iterator thường được thiết kế để duyệt một trạng thái cụ thể của cấu trúc. Nếu vừa duyệt vừa chèn, xóa hoặc sắp xếp, iterator có thể bị vô hiệu hóa hoặc logic duyệt có thể bỏ sót/lặp phần tử.

Với vector, mẫu xóa phần tử theo iterator thường dùng iterator mà `erase` trả về:

```cpp
for (auto it = values.begin(); it != values.end();) {
    if (should_remove(*it)) {
        it = values.erase(it);
    } else {
        ++it;
    }
}
```

Sau `erase`, không tăng iterator cũ vì nó đã bị vô hiệu hóa; dùng iterator kế tiếp mà `erase` trả về. Tuy nhiên, xóa nhiều phần tử ở giữa vector có thể tốn `O(n)` cho mỗi lần dịch phần tử, dẫn đến tổng thời gian `O(n²)` trong trường hợp xấu. Với list, xóa một nút thường là `O(1)` khi đã có iterator hợp lệ.

Nếu thao tác cập nhật làm thay đổi nhiều phần tử hoặc thay đổi thứ tự, một cách dễ hiểu hơn là:

1. Duyệt cấu trúc hiện tại và thu thập ID cần thay đổi.
2. Kết thúc vòng duyệt.
3. Tra cứu từng ID rồi thực hiện cập nhật hoặc xóa.

Cách này tránh giữ iterator qua các thao tác có thể làm mất hiệu lực. Chi phí phụ là bộ nhớ cho danh sách ID và việc tra cứu lại.

### 7.1. Snapshot và live view

Một **live view** phản ánh trạng thái hiện tại của cấu trúc. Nếu cấu trúc thay đổi trong lúc người dùng đang duyệt, kết quả có thể thay đổi hoặc iterator mất hiệu lực theo hợp đồng.

Một **snapshot** là bản chụp trạng thái tại một thời điểm. Người dùng duyệt snapshot mà không bị ảnh hưởng bởi các cập nhật về sau trên cấu trúc gốc. Snapshot có thể là bản sao đầy đủ, bản sao chỉ chứa ID, hoặc phiên bản bất biến chia sẻ dữ liệu. Cần xác định rõ snapshot có sao chép sâu các đối tượng hay chỉ sao chép con trỏ/ID.

Snapshot giúp tạo báo cáo nhất quán và tránh vòng duyệt bị thay đổi giữa chừng, nhưng có thể tốn `O(n)` thời gian và bộ nhớ nếu sao chép toàn bộ. Các kỹ thuật persistent data structure hoặc copy-on-write có thể chia sẻ phần dữ liệu không đổi để giảm chi phí.

## 8. Tham chiếu và thứ tự trong môi trường đồng thời

Ngay cả khi một container giữ iterator hợp lệ trong chương trình tuần tự, việc một luồng đọc trong lúc luồng khác sửa đổi vẫn cần đồng bộ. Quy tắc invalidation của container không thay thế quy tắc data race hoặc bảo đảm thread safety.

Ví dụ, một luồng giữ `int& ref = values[0]`, trong khi luồng khác gọi `push_back` khiến vector reallocate. Tham chiếu có thể trở thành không hợp lệ; nếu luồng đọc tiếp tục dùng nó, chương trình có hành vi không hợp lệ. Ngay cả khi không reallocate, việc một luồng ghi phần tử trong lúc luồng khác đọc không được đồng bộ vẫn có thể tạo data race.

Các cách thiết kế thường gặp:

- Bảo vệ container và thời gian sử dụng tham chiếu bằng cùng một mutex hoặc read-write lock.
- Trả về bản sao giá trị nếu người gọi không cần sửa đối tượng gốc.
- Trả về ID/handle rồi tra cứu dưới khóa mỗi khi cần truy cập.
- Dùng snapshot bất biến cho nhiều reader và công bố phiên bản mới bằng cơ chế đồng bộ.
- Dùng smart pointer hoặc cơ chế pin/lease nếu cần kéo dài vòng đời đối tượng qua nhiều thao tác.

ID ổn định không tự bảo đảm đối tượng còn sống, và handle hợp lệ không tự bảo đảm truy cập đồng thời an toàn. Vòng đời, đồng bộ và danh tính là ba hợp đồng cần được thiết kế cùng nhau.

## 9. Thiết kế API rõ ràng

Một API tốt nói rõ những gì người gọi được phép giữ lại sau khi phương thức trả về. Ví dụ:

| Dạng API | Hợp đồng nên công bố |
|---|---|
| `get(id) -> T*` | Con trỏ còn hợp lệ đến khi nào? Thao tác nào có thể xóa hoặc di chuyển đối tượng? Có cần giữ khóa không? |
| `find(key) -> iterator` | Iterator bị vô hiệu hóa bởi insert, erase, rehash hoặc resize nào? |
| `get(id) -> optional<T>` | Giá trị trả về là bản sao hay view? Thay đổi bản sao có cập nhật đối tượng gốc không? |
| `handle(id) -> Handle` | Handle có thể tái sử dụng không? Cách phát hiện handle cũ là gì? |
| `snapshot() -> Snapshot` | Snapshot phản ánh thời điểm nào? Dữ liệu được sao chép sâu hay chia sẻ bất biến? |
| `for_each(callback)` | Callback chạy trong hay ngoài khóa? Có được phép sửa cấu trúc trong callback không? |

Tránh trả một tham chiếu nội bộ mà không nói rõ vòng đời. Nếu callback được gọi trong khi giữ khóa, callback không nên gọi ngược vào API có thể lấy cùng khóa hoặc thực hiện I/O lâu. Nếu callback chạy ngoài khóa, cần xác định dữ liệu được truyền vào có còn sống và ổn định không.

Thứ tự duyệt cũng cần được ghi trong hợp đồng. Có thể cam kết thứ tự khóa, thứ tự chèn, thứ tự ưu tiên hoặc không cam kết thứ tự. Nếu thứ tự không được bảo đảm, người gọi cần tự sắp xếp khi cần kết quả xác định.

## 10. Chi phí và lựa chọn

| Mục tiêu | Cách tiếp cận thường phù hợp | Chi phí / đánh đổi |
|---|---|---|
| Truy cập theo chỉ số và duyệt tuần tự nhanh | Vector hoặc mảng liên tục | Chèn/xóa giữa dãy làm dịch phần tử; reallocation làm mất hiệu lực tham chiếu |
| Giữ tham chiếu đến nút khi chèn ở nơi khác | List hoặc vùng lưu trữ nút ổn định | Tốn bộ nhớ con trỏ, locality kém; xóa nút vẫn làm tham chiếu đến nút đó mất hiệu lực |
| Tra cứu theo ID ổn định | Bảng băm từ ID đến handle hoặc đối tượng | Cần quản lý ID, xóa, generation và rehash |
| Duyệt theo khóa xác định | Cây có thứ tự hoặc sắp xếp khóa trước khi duyệt | Thao tác thường `O(log n)` với cây cân bằng hoặc tốn `O(n log n)` khi sắp xếp |
| Xử lý theo ưu tiên và FIFO khi bằng ưu tiên | Heap kèm sequence number | Phải lưu tie-breaker; heap không cung cấp toàn bộ thứ tự đã sắp xếp khi duyệt trực tiếp |
| Duyệt đồ thị xác định | Danh sách kề đã sắp xếp theo ID ổn định | Tốn chi phí sắp xếp khi xây dựng hoặc cập nhật cạnh |
| Duyệt trạng thái nhất quán trong lúc cập nhật | Snapshot hoặc phiên bản bất biến | Tốn bộ nhớ, sao chép hoặc quản lý phiên bản |

Không có một cấu trúc vừa tối ưu mọi thao tác, vừa giữ mọi tham chiếu, vừa duy trì mọi thứ tự. Có thể cần kết hợp một nơi lưu đối tượng ổn định với chỉ mục tra cứu và một danh sách ID cho thứ tự hiển thị. Khi đó, cần xác định cấu trúc nào là nguồn dữ liệu chuẩn và cách cập nhật các chỉ mục phụ để không bị lệch.

## 11. Những lỗi thiết kế thường gặp

1. **Dùng chỉ số làm ID lâu dài:** chèn hoặc xóa làm các phần tử dịch vị trí, khiến chỉ số cũ nhận diện nhầm đối tượng.
2. **Giữ con trỏ qua reallocation:** vector có thể chuyển toàn bộ phần tử sang vùng nhớ khác.
3. **Cho rằng iterator và con trỏ có cùng quy tắc:** rehash của `unordered_map` làm iterator mất hiệu lực nhưng không làm mất hiệu lực con trỏ/tham chiếu đến phần tử hiện có.
4. **Cho rằng thứ tự hash map là thứ tự chèn:** thứ tự duyệt của bảng băm không được cam kết như vậy.
5. **Cho rằng heap đã sắp xếp:** heap chỉ bảo đảm quan hệ cha-con; muốn toàn bộ thứ tự cần pop hoặc sắp xếp bản sao.
6. **Dùng stable sort để tạo kết quả xác định từ đầu vào không xác định:** stable sort giữ thứ tự tương đối hiện có, kể cả khi thứ tự đó vốn không ổn định.
7. **Trả tham chiếu rồi xóa đối tượng:** người gọi có thể tiếp tục dùng tham chiếu treo.
8. **Tái sử dụng ID mà không có phiên bản:** handle cũ có thể trỏ nhầm đối tượng mới.
9. **Duyệt và sửa cấu trúc mà không có quy tắc:** iterator có thể mất hiệu lực hoặc vòng lặp bỏ sót phần tử.
10. **Nhầm ổn định tham chiếu với thread safety:** tham chiếu còn hợp lệ không có nghĩa có thể đọc/ghi đồng thời mà không đồng bộ.

## 12. Quy trình lựa chọn

Khi thiết kế một cấu trúc dữ liệu mà nhiều thành phần cần tham chiếu và duyệt phần tử, hãy trả lời lần lượt:

1. Danh tính logic của phần tử là gì? ID có duy nhất trong phạm vi nào và có được tái sử dụng không?
2. Người gọi cần giữ chỉ số, con trỏ, tham chiếu, iterator hay handle? Vòng đời của tham chiếu kéo dài bao lâu?
3. Các thao tác thêm, xóa, sắp xếp, resize hoặc rehash làm mất hiệu lực những loại tham chiếu nào?
4. Thứ tự duyệt nào là một phần của yêu cầu: thứ tự chèn, khóa, ưu tiên hay thứ tự thuật toán?
5. Nếu cần thứ tự xác định giữa nhiều lần chạy, có tie-breaker ổn định không?
6. Có cần snapshot để duyệt trong khi dữ liệu tiếp tục thay đổi không?
7. Nhiều luồng có thể cập nhật cùng lúc không? Cần khóa, phiên bản bất biến hoặc cơ chế quản lý vòng đời nào?
8. Chi phí bộ nhớ, tra cứu lại, sắp xếp và cập nhật các chỉ mục phụ có phù hợp không?

Thiết kế tốt giữ danh tính logic tách biệt khỏi vị trí vật lý, công bố rõ quy tắc tồn tại của tham chiếu và quy định chính xác thứ tự duyệt. Vector, list, bảng băm, cây và heap đều có thế mạnh riêng, nhưng mỗi cấu trúc cung cấp hợp đồng khác nhau về invalidation và thứ tự. Khi API diễn đạt rõ các hợp đồng đó, người dùng có thể chọn đúng cấu trúc, tránh tham chiếu treo, tránh nhận diện nhầm phần tử và tạo kết quả duyệt ổn định khi bài toán yêu cầu.
