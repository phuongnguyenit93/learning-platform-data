# Xử lý phần tử trùng, xóa trễ và trạng thái không còn hợp lệ

Một cấu trúc dữ liệu có thể chứa nhiều bản ghi giống giá trị nhưng khác vai trò. Khi cửa sổ trượt, một bản sao đã hết hạn trong khi bản sao khác còn dùng được. Khi một công việc được cập nhật ưu tiên, heap có thể vẫn giữ bản ghi ưu tiên cũ. Khi một trạng thái đường đi được cải thiện, bản ghi khoảng cách cũ vẫn có thể chờ trong hàng đợi.

Muốn xử lý đúng, cần phân biệt dữ liệu đang nằm trong cấu trúc với dữ liệu còn có hiệu lực trong bài toán. Xóa trễ giữ lại bản ghi vật lý cho tới khi việc loại nó trở nên thuận tiện, nhưng mỗi lần sử dụng phải kiểm tra bằng một nguồn trạng thái hiện hành đáng tin cậy.

Bài này dùng C++17 để phân tích phần tử trùng trong multiset, các bản ghi hết hạn trong heap và số phiên bản khi cập nhật theo mã. Hai chương trình hoàn chỉnh minh họa cửa sổ trượt và hàng đợi ưu tiên có cập nhật, hủy. Các kết quả ví dụ là giá trị đối chiếu từ quy định thao tác, không phải báo cáo đã chạy hoặc nộp mã lên hệ thống chấm.

## 1. Giá trị, số lượng và danh tính là ba khái niệm

Xét ba phần tử:

```text
(id = 10, value = 5)
(id = 20, value = 5)
(id = 30, value = 9)
```

Có hai giá trị phân biệt là 5 và 9, nhưng có ba phần tử nếu phân biệt theo id. Số lần xuất hiện của giá trị 5 là 2.

Nếu bài chỉ hỏi có tồn tại một giá trị, tập hợp các giá trị có thể đủ. Nếu bài hỏi số lượng, tổng, trung vị hoặc cần xóa đúng một phần tử, mất thông tin lặp có thể làm sai đáp án.

### 1.1. Chọn cách biểu diễn theo thao tác

| Cần lưu | Biểu diễn có thể phù hợp | Điều cần giữ |
|---|---|---|
| Các giá trị phân biệt | `set<Value>` | Mỗi giá trị chỉ một lần |
| Nhiều bản sao cùng giá trị | `multiset<Value>` | Số lượng từng giá trị |
| Số lượng nhưng không cần thứ tự | Bảng tần suất | Giá trị và số bản sao còn hiệu lực |
| Phần tử có danh tính riêng và cần sắp xếp | `set<pair<Value, Id>>` hoặc cấu trúc khóa tương ứng | Giá trị cùng khóa phân biệt |
| Ưu tiên có cập nhật theo id | Heap bản ghi và bảng trạng thái hiện hành | Id, ưu tiên, phiên bản hoặc cơ chế kiểm tra hợp lệ |
| Phần tử theo vị trí trong dãy | Cặp giá trị và chỉ số | Điều kiện vị trí còn nằm trong miền |

Bảng nêu những lựa chọn thường dùng, không phải mỗi bài chỉ có một cách. Hãy bắt đầu từ định nghĩa hai phần tử có được coi là hoán đổi cho nhau hay không.

### 1.2. Khi nào hai bản sao được hoán đổi?

Trong một multiset chỉ lưu các giá trị, xóa một bản sao 5 bất kỳ làm số lượng 5 giảm đúng một. Nếu đề không phân biệt hai bản sao, đó là đủ.

Nếu hai phần tử cùng giá trị có thời hạn, vị trí, phần thưởng hoặc mã khác nhau, việc xóa đúng phần tử có thể quan trọng. Khi ấy nên giữ id hoặc chỉ số bên cạnh giá trị.

Không kết luận “giá trị giống nhau nên bản ghi cũ luôn dùng được” khi những trường khác còn ảnh hưởng các thao tác tương lai.

## 2. Xóa một bản sao trong multiset

Cho:

```cpp
multiset<long long> values = {5, 5, 9};
```

Hai lệnh sau có tác dụng khác nhau:

```cpp
values.erase(5); // Xoa moi phan tu co khoa 5.
```

và:

```cpp
auto it = values.find(5);
if (it != values.end()) {
    values.erase(it); // Chi xoa dung mot phan tu o iterator nay.
}
```

Nếu chỉ một phần tử rời cửa sổ, cần giảm đúng một bản sao. Xóa theo khóa làm mất tất cả những phần tử bằng nó, kể cả phần còn hợp lệ.

### 2.1. Không xóa end

Nếu không tìm thấy, `find` trả `end`. Không truyền iterator ấy vào dạng xóa một phần tử, không giải tham chiếu nó để đọc giá trị.

Trong một thuật toán có bất biến chặt, ta có thể biết chắc phần tử cần xóa đang tồn tại. Khi gỡ lỗi, kiểm tra bất biến đó giúp phát hiện việc đã xóa hai lần, chưa thêm hoặc dùng nhầm chỉ số phần tử rời cửa sổ.

Không tự bỏ qua mọi lần xóa thiếu rồi báo thuật toán vẫn đúng nếu theo định nghĩa lẽ ra phần tử phải có. Nhánh kiểm tra an toàn ngăn thao tác sai bộ nhớ; nó chưa chứng minh trạng thái logic còn đúng.

### 2.2. Set của cặp giá trị và chỉ số

Với các phần tử trong dãy, có thể dùng:

```cpp
set<pair<long long, int>> values;
values.insert({a[i], i});
values.erase({a[outgoing], outgoing});
```

Hai phần tử bằng giá trị vẫn có chỉ số khác, nên khóa cặp khác nhau. Cách này cho phép xóa chính xác phần tử theo vị trí.

Nếu viết bộ so sánh tùy chỉnh chỉ so trường value cho set, các cặp cùng value có thể bị coi là tương đương và mất một phần tử khi chèn. Muốn giữ chúng như các đối tượng khác nhau, bộ so sánh phải có quy tắc phá hòa bằng id hoặc một khóa phân biệt phù hợp.

Bộ so sánh cho các cấu trúc có thứ tự phải thỏa quan hệ thứ tự yếu nghiêm ngặt. Không dùng `<=` như phép so sánh “đứng trước” vì một phần tử không được đứng trước chính nó.

## 3. C++17: min và max của mỗi cửa sổ, có giá trị trùng

### 3.1. Quy định

Cho dãy n phần tử và độ dài cửa sổ k:

```text
1 <= k <= n <= 200000
|a[i]| <= 10^12.
```

Với mỗi đoạn liên tiếp dài k theo thứ tự từ trái sang phải, in min, max và hiệu max - min.

Đầu vào gồm `n k`, sau đó n giá trị. Phần tử trùng ở các vị trí khác nhau vẫn được giữ đủ lần xuất hiện.

### 3.2. Chương trình

```cpp
#include <iostream>
#include <set>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;

    multiset<long long> window;
    for (int i = 0; i < n; ++i) {
        window.insert(a[i]);

        if (i >= k) {
            auto it = window.find(a[i - k]);
            // Bat bien bao dam phan tu roi cua so dang ton tai.
            window.erase(it);
        }

        if (i >= k - 1) {
            long long smallest = *window.begin();
            long long largest = *window.rbegin();
            cout << smallest << ' ' << largest << ' '
                 << largest - smallest << '\n';
        }
    }
}
```

Tại đầu vòng i, cấu trúc đang chứa các vị trí của cửa sổ trước. Chèn vị trí i rồi xóa đúng một bản sao của vị trí i - k nếu nó đã ra khỏi cửa sổ. Vì bản sao ấy đã được chèn trước và chưa bị xóa, iterator tìm được là hợp lệ theo bất biến.

Khi in, multiset chứa đúng k lần xuất hiện của đoạn hiện tại. Do đó nó không rỗng và hai iterator cực trị có thể được đọc.

### 3.3. Ví dụ

Đầu vào:

```text
5 3
5 5 1 5 2
```

Các cửa sổ là `[5, 5, 1]`, `[5, 1, 5]`, `[1, 5, 2]`. Đầu ra:

```text
1 5 4
1 5 4
1 5 4
```

Khi chuyển sang cửa sổ thứ hai, một số 5 rời cửa sổ nhưng các số 5 khác vẫn phải còn. Nếu dùng `erase(5)`, toàn bộ bản sao 5 sẽ biến mất và cấu trúc không còn đại diện đúng cửa sổ.

### 3.4. Chi phí và kiểu số

Mỗi phần tử được thêm một lần; các phần tử ra cửa sổ được tìm và xóa một lần. Kích thước multiset không vượt k + 1 trong cách tổ chức chèn trước xóa này. Tổng thời gian `O(n log(k + 1))`, thường viết O(n log k) khi k ít nhất 2. Bộ nhớ cấu trúc là O(k), còn chương trình giữ cả dãy nên tổng O(n).

Các giá trị và hiệu max - min dùng long long. Với hai đầu trong khoảng từ `-10^12` đến `10^12`, hiệu có thể tới `2 * 10^12`, vượt int 32 bit có dấu.

Nếu chỉ cần min/max cửa sổ và miền cập nhật đúng là cửa sổ trượt, deque đơn điệu có thể đạt O(n). Multiset vẫn là một cách rõ nghĩa để xử lý số lần xuất hiện và hỗ trợ những kiểu xóa theo giá trị tổng quát hơn.

## 4. Xóa trễ: tách trạng thái logic và dữ liệu vật lý

`priority_queue` trong C++ cho phép đọc đỉnh, thêm và lấy đỉnh ra. Nó không có thao tác xóa tùy ý một phần tử nằm sâu hoặc thay ưu tiên của một bản ghi theo id.

Một cách xử lý là không cố tìm bản ghi cũ trong heap. Ta cập nhật một bảng trạng thái thật và để bản ghi cũ nằm lại. Khi nó lên đỉnh, kiểm tra và loại nếu không còn hợp lệ.

Hai lớp thông tin:

```text
Trạng thái logic: những phần tử hiện đang tồn tại theo bài toán.
Dữ liệu vật lý: những bản ghi hiện còn nằm trong heap.
```

Lớp vật lý có thể chứa thừa các bản ghi cũ. Điều kiện đúng không phải hai lớp có cùng kích thước, mà là:

1. Mọi phần tử logic cần truy vấn đều có một đại diện hợp lệ trong cấu trúc.
2. Trước khi sử dụng đỉnh, loại hết các bản ghi không hợp lệ ở đỉnh.
3. Thao tác cập nhật trạng thái thật và tạo bản ghi mới nhất quán.

Một bản ghi hết hiệu lực bị giữ lại tạm thời là bình thường. Dùng nó để trả lời mà chưa kiểm tra mới là lỗi.
## 5. Bản ghi hết hạn theo chỉ số trong cửa sổ trượt

Để lấy max của cửa sổ, có thể dùng max-heap chứa cặp:

```text
(value, index).
```

Khi xử lý vị trí i với độ dài k, chỉ số hợp lệ nằm trong:

```text
[max(0, i - k + 1), i].
```

Sau khi thêm phần tử mới, loại ở đỉnh các bản ghi có index nhỏ hơn đầu trái. Chỉ đọc max khi đỉnh đã hợp lệ.

```cpp
priority_queue<pair<long long, int>> heap;

for (int i = 0; i < n; ++i) {
    heap.push({a[i], i});
    int left = max(0, i - k + 1);
    while (!heap.empty() && heap.top().second < left) {
        heap.pop();
    }
    if (i >= k - 1) {
        long long maximum = heap.top().first;
        // Su dung maximum cho cua so ket thuc tai i.
    }
}
```

Đoạn mã giả định có các thư viện `<algorithm>`, `<queue>`, `<utility>`, dữ liệu a, n và `1 <= k <= n`. Các bản ghi có cùng value vẫn khác index, nên bản nào hết hạn được xác định chính xác.

### 5.1. Vì sao chỉ dọn đỉnh là đủ cho truy vấn max?

Heap đặt một bản ghi có giá trị lớn nhất vật lý ở đỉnh. Nếu đỉnh hết hạn, bỏ nó và xét tiếp. Khi đỉnh đầu tiên hợp lệ xuất hiện, không có bản ghi hợp lệ nào có giá trị lớn hơn nó còn nằm sâu hơn, vì điều đó trái với tính chất heap.

Những bản ghi hết hạn có giá trị nhỏ hơn có thể còn nằm sâu mà không ảnh hưởng max hiện tại. Chúng chỉ cần bị loại trước khi được sử dụng trong tương lai.

Nếu cần phần tử gần nhất khi hòa, hoặc cần in chỉ số cụ thể, quy tắc phá hòa của heap phải phù hợp. `priority_queue<pair<...>>` mặc định ưu tiên cặp lớn theo thứ tự từ điển, nên với value bằng nhau nó ưu tiên index lớn hơn.

### 5.2. Bộ nhớ không tự giới hạn bởi độ dài cửa sổ

Với dãy tăng nghiêm ngặt và max-heap, phần tử mới luôn lớn nhất và hợp lệ. Các phần tử cũ hết hạn có giá trị nhỏ hơn bị chôn dưới đỉnh, có thể không bị lấy ra trong suốt lượt quét.

Vì vậy heap vật lý có thể chứa O(n) bản ghi dù cửa sổ logic chỉ có k phần tử. Thời gian tổng có cận O(n log(n + 1)), bộ nhớ heap O(n) trong cách xóa trễ này, không tự là O(n log k) và O(k).

Mỗi bản ghi chỉ được thêm và lấy ra tối đa một lần, nên tổng số thao tác heap tuyến tính theo số bản ghi. Nhưng mỗi thao tác chịu chi phí theo kích thước heap vật lý, có thể tăng tới n.

Nếu chỉ cần max/min cửa sổ, deque đơn điệu có thể giữ O(k) bộ nhớ và O(n) thời gian. Nếu dùng heap vì bài có ưu tiên hoặc cập nhật khác, cần tính đúng tài nguyên của xóa trễ thay vì lấy kích thước logic làm kích thước heap.

## 6. Cập nhật theo id: một bản ghi là một ảnh chụp trạng thái

Giả sử quản lý công việc theo mã id. Mỗi lần đặt lại ưu tiên, tạo một bản ghi mới:

```text
(priority, id, version).
```

Bảng hiện hành lưu:

```text
current[id] = (priority hiện tại, version hiện tại).
```

Một bản ghi heap hợp lệ khi:

1. Id vẫn còn hoạt động trong current.
2. Version của bản ghi bằng version hiện hành của id.

Version nhận một giá trị mới cho mỗi lần SET, kể cả khi ưu tiên không đổi. Nó biểu diễn lần cập nhật, không chỉ giá trị ưu tiên.

### 6.1. Vì sao chỉ kiểm tra id còn tồn tại là thiếu?

Thử:

```text
SET 7 9
DEL 7
SET 7 3
```

Heap có thể còn bản ghi cũ `(9, 7)` và có thêm `(3, 7)`. Nếu chỉ kiểm tra “id 7 hiện đang có”, bản ghi cũ ưu tiên 9 sẽ được xem là hợp lệ và có thể làm PEEK trả sai. Id đã sống lại nhưng lần tồn tại cũ không sống lại.

Version mới phân biệt hai vòng đời. Bản ghi 9 mang version cũ, nên bị loại dù id lại đang tồn tại.

### 6.2. Không tái dùng version sau khi xóa

Nếu lưu version trong chính phần tử active rồi xóa cả nó, lần thêm lại có thể khởi tạo version về 1. Một bản ghi cũ cũng mang version 1 sẽ bị nhận nhầm là mới.

Một cách đơn giản là dùng bộ đếm toàn cục tăng cho mỗi lần SET. Trong phạm vi số thao tác q hữu hạn, chọn kiểu chứa được q. Xóa một id không làm bộ đếm quay lại.

Cũng có thể giữ riêng bộ đếm thế hệ theo id qua các lần hủy, nhưng phải thật sự giữ lịch sử đó. Một cờ bool active chỉ mô tả có tồn tại hay không, không phân biệt thế hệ.

### 6.3. Giá trị thay đổi rồi quay lại

Các lần SET có thể đưa ưu tiên từ 5 sang 8 rồi về 5. So ưu tiên bằng nhau chưa đủ để xác nhận một bản ghi thuộc lần cập nhật nào, nhất là nếu công việc còn có dữ liệu hoặc tác dụng khác phụ thuộc vòng đời.

Trong một mô hình chỉ quan tâm giá trị và coi các bản sao hoàn toàn hoán đổi, có thể thiết kế cách hợp lệ khác. Nhưng khi quy định cần quản lý theo lần cập nhật và id, version là một điều kiện rõ ràng, không cần suy đoán từ việc các giá trị tình cờ trùng.

### 6.4. Không so sánh heap bằng dữ liệu biến đổi bên ngoài

Bộ so sánh heap nên dùng những trường cố định của bản ghi. Nếu comparator đọc ưu tiên hiện tại từ một map rồi map bị sửa, thứ tự giữa các bản ghi trong heap có thể thay đổi mà heap không được sắp lại.

Chỉ sửa map không làm những nút đang nằm sâu tự đi về đúng vị trí. Cách xóa trễ giữ ảnh chụp ưu tiên bất biến trong mỗi bản ghi, thêm ảnh chụp mới sau cập nhật, rồi kiểm tra hiệu lực khi lấy ra.

## 7. C++17: hàng đợi ưu tiên có đặt lại, hủy và lấy phần tử

### 7.1. Quy định thao tác

Có q thao tác, `1 <= q <= 200000`:

- `SET id priority`: tạo công việc nếu chưa có, hoặc thay thế trạng thái hiện tại của cùng id.
- `DEL id`: hủy công việc nếu đang có; nếu không có thì không đổi trạng thái.
- `PEEK`: in công việc ưu tiên cao nhất còn hiệu lực, không xóa logic.
- `POP`: in rồi xóa công việc ưu tiên cao nhất còn hiệu lực.

Khi ưu tiên bằng nhau, chọn id nhỏ hơn. Nếu không có công việc thì PEEK hoặc POP in EMPTY.

Giới hạn `1 <= id <= 10^9`, `|priority| <= 10^12`. Mỗi id có tối đa một công việc hiện hành, nhưng heap có thể chứa nhiều phiên bản của id ấy.

### 7.2. Chương trình

```cpp
#include <cstdint>
#include <iostream>
#include <map>
#include <queue>
#include <string>
#include <vector>
using namespace std;

struct State {
    long long priority;
    uint64_t version;
};

struct Entry {
    long long priority;
    int id;
    uint64_t version;
};

struct LowerPriority {
    bool operator()(const Entry &a, const Entry &b) const {
        if (a.priority != b.priority) return a.priority < b.priority;
        if (a.id != b.id) return a.id > b.id;
        return a.version < b.version;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queries;
    cin >> queries;
    priority_queue<Entry, vector<Entry>, LowerPriority> heap;
    map<int, State> current;
    uint64_t clock = 0;

    auto cleanTop = [&]() {
        while (!heap.empty()) {
            const Entry &entry = heap.top();
            auto it = current.find(entry.id);
            if (it != current.end() &&
                it->second.version == entry.version) {
                break;
            }
            heap.pop();
        }
    };

    for (int step = 0; step < queries; ++step) {
        string operation;
        cin >> operation;

        if (operation == "SET") {
            int id;
            long long priority;
            cin >> id >> priority;
            uint64_t version = ++clock;
            current[id] = {priority, version};
            heap.push({priority, id, version});
        } else if (operation == "DEL") {
            int id;
            cin >> id;
            current.erase(id);
        } else {
            // Dau vao bao dam thao tac con lai la PEEK hoac POP.
            cleanTop();
            if (heap.empty()) {
                cout << "EMPTY\n";
                continue;
            }

            Entry entry = heap.top();
            cout << entry.id << ' ' << entry.priority << '\n';
            if (operation == "POP") {
                heap.pop();
                current.erase(entry.id);
            }
        }
    }
}
```

Bộ đếm clock ở đây là số thứ tự cập nhật, không phải thời gian thực. Nó tăng tối đa q lần, nằm an toàn trong uint64_t theo giới hạn.

Dùng `map::find` khi kiểm tra để không tự tạo công việc. Nếu dùng `current[entry.id]` chỉ để đọc một id không tồn tại, toán tử ấy có thể chèn một trạng thái mặc định và làm thay đổi bảng đang dùng làm nguồn sự thật.

PEEK có thể loại các bản ghi cũ khỏi heap vật lý. Điều đó không xóa công việc logic nào, nên vẫn đúng yêu cầu không lấy phần tử hiện hành ra. POP sao chép đỉnh hợp lệ trước khi xóa rồi mới cập nhật map; không giữ một tham chiếu tới đỉnh sau heap.pop để đọc lại.

### 7.3. Ví dụ

Đầu vào:

```text
10
SET 1 5
SET 2 5
PEEK
SET 1 3
PEEK
DEL 2
PEEK
SET 1 8
POP
PEEK
```

Đầu ra cần có:

```text
1 5
2 5
1 3
1 8
EMPTY
```

PEEK đầu chọn id 1 khi hòa ưu tiên. Sau SET id 1 về 3, bản ghi ưu tiên 5 của nó không còn hiệu lực; id 2 trở thành đỉnh logic. Sau DEL id 2, công việc id 1 ưu tiên 3 vẫn còn. Cuối cùng POP lấy phiên bản ưu tiên 8, mọi bản cũ của id 1 còn nằm trong heap đều bị loại khi gặp lại.

### 7.4. Bất biến và chứng minh

Mỗi công việc trong current được tạo hoặc cập nhật bởi một lần SET có một version riêng, và một bản ghi tương ứng được đẩy vào heap. Nếu chưa bị hủy hoặc POP, bản ghi mới nhất ấy vẫn tồn tại: cleanTop chỉ xóa bản ghi không khớp version hiện hành, còn POP xóa bản ghi hợp lệ cùng trạng thái logic của nó.

Vì vậy khi current không rỗng, heap chứa ít nhất một bản ghi hợp lệ. cleanTop bỏ mọi bản ghi cũ đứng trước đỉnh hợp lệ. Bản ghi hợp lệ đầu tiên được tìm là công việc tốt nhất theo ưu tiên và id, vì các bản ghi hợp lệ khác cũng nằm trong heap và không thể tốt hơn đỉnh heap.

SET thay version làm mọi bản trước của id tự mất hiệu lực. DEL xóa id làm mọi bản của nó mất hiệu lực. POP chỉ được thực hiện sau cleanTop nên không hủy nhầm id dựa trên một phiên bản cũ.

### 7.5. Độ phức tạp

Gọi U là số lần SET, U không vượt q. Có U bản ghi được thêm; mỗi bản ghi bị lấy khỏi heap tối đa một lần, do cleanTop hoặc POP.

Dùng map có thứ tự cho tra cứu trạng thái và heap chứa tối đa U bản ghi, tổng thời gian có cận `O(q log(q + 1))`, bộ nhớ O(q). Một thao tác riêng lẻ PEEK có thể phải loại nhiều bản cũ, nên không nhất thiết chỉ tốn O(log q); cận tổng dựa trên số bản ghi được tạo và xóa tối đa một lần.

Kích thước current là số id hoạt động, có thể nhỏ hơn heap rất nhiều. Không báo bộ nhớ chỉ O(số id hiện hành) khi các bản ghi cũ chưa được dọn vẫn tồn tại vật lý.
## 8. Xóa trễ theo giá trị bằng bộ đếm

Khi các bản sao cùng giá trị hoàn toàn hoán đổi được và thao tác chỉ yêu cầu xóa một bản sao, có thể dùng một bảng số lượng cần xóa:

```text
delayed[x] = số bản sao giá trị x đã bị xóa logic,
             nhưng chưa được lấy ra vật lý theo cơ chế dọn heap.
```

Nếu cần kiểm tra yêu cầu xóa có hợp lệ, giữ thêm:

```text
liveCount[x] = số bản sao giá trị x hiện còn hiệu lực.
```

Hai bảng không cùng ý nghĩa. delayed là nợ xóa vật lý, liveCount là số lượng logic. Không dùng một cờ bool delayed[x] nếu có thể có nhiều yêu cầu xóa x trước khi các bản sao lên đỉnh.

### 8.1. Các thao tác phải thống nhất

Với một heap duy nhất chứa các giá trị:

- Thêm x: đẩy x vào heap và tăng liveCount[x].
- Xóa logic một x: trước hết xác nhận liveCount[x] dương, rồi giảm nó, tăng delayed[x].
- Dọn đỉnh: nếu đỉnh x có delayed[x] dương thì lấy một bản x ra vật lý và giảm delayed[x]; lặp lại.
- Xem đỉnh: dọn xong rồi mới đọc nếu heap không rỗng.
- Lấy đỉnh logic: dọn xong, lấy bản hợp lệ ra và giảm liveCount của giá trị ấy. Không đồng thời ghi thêm một khoản delayed cho chính bản vừa lấy vật lý ra.

Nếu x không tồn tại logic, hành vi yêu cầu xóa phải theo quy định đề: bỏ qua, báo lỗi hoặc được bảo đảm không xảy ra. Không tự tăng delayed cho một lần xóa không có phần tử tương ứng. Khoản xóa giả ấy có thể về sau loại nhầm một phần tử mới được thêm vào.

### 8.2. Vì sao bộ đếm phù hợp với phần tử trùng?

Với hai bản sao 5:

| Bước | Số bản 5 vật lý | liveCount[5] | delayed[5] |
|---|---:|---:|---:|
| Thêm 5 hai lần | 2 | 2 | 0 |
| Xóa logic một bản 5 | 2 | 1 | 1 |
| Dọn một bản 5 ở đỉnh | 1 | 1 | 0 |
| Lấy bản 5 hợp lệ còn lại | 0 | 0 | 0 |

Vì hai bản sao không khác nhau ở thông tin nào cần quan tâm, bản 5 vật lý nào được dùng để trả khoản xóa cũng được. Điều cần giữ là số lượng logic và vật lý còn khớp sau khi tính nợ xóa.

Nếu hai phần tử cùng 5 có id, thời hạn hoặc dữ liệu riêng, xóa theo giá trị không nhất thiết xác định đúng phần tử. Khi ấy dùng khóa `(value, id)`, chỉ số hoặc version thay vì suy danh tính từ giá trị.

### 8.3. Mã khung dọn một heap giá trị

Đoạn này giả định delayed được cập nhật đúng như quy tắc trên và heap có các thao tác top, pop, empty:

```cpp
while (!heap.empty()) {
    long long value = heap.top();
    auto it = delayed.find(value);
    if (it == delayed.end() || it->second == 0) break;

    heap.pop();
    --it->second;
    if (it->second == 0) delayed.erase(it);
}
```

Dùng find giúp không tạo các khóa delayed bằng 0 chỉ vì muốn hỏi có khoản xóa hay không. Xóa khóa đã về 0 giúp bảng phản ánh những khoản còn cần xử lý và tránh giữ nhiều mục không còn ý nghĩa.

Nếu dùng bảng băm, chi phí tra cứu thường được đánh giá theo kỳ vọng trong điều kiện phù hợp. Nếu cần cận theo cây có thứ tự, dùng map và cộng hệ số log. Không ghi mọi cấu trúc bảng ánh xạ đều có cùng bảo đảm O(1).

## 9. Nhiều heap: xóa vật lý và cân bằng logic là hai công việc

Bài trung vị cửa sổ thường chia phần tử giữa hai heap: một phía nhỏ và một phía lớn. Xóa trễ giúp bỏ phần tử bất kỳ mà heap không hỗ trợ xóa trực tiếp, nhưng tạo thêm những bất biến cần duy trì.

### 9.1. Kích thước vật lý không phải kích thước để cân bằng

Một heap có thể chứa 8 bản ghi nhưng chỉ có 3 phần tử logic. Dùng heap.size() để cân bằng hai nửa khi có bản ghi hết hạn có thể chuyển sai số phần tử và lấy sai trung vị.

Cần theo dõi riêng số phần tử còn hiệu lực của từng nửa theo mô hình. Khi xóa logic, cập nhật số lượng ấy ngay; khi sau này dọn bản ghi vật lý, không giảm số lượng logic thêm lần nữa.

Ngược lại, nếu chỉ giảm khi bản ghi cũ lên đỉnh, cấu trúc có thể coi phần tử đã rời cửa sổ vẫn đang tham gia cân bằng.

### 9.2. Trước khi di chuyển đỉnh phải dọn nó

Một bước cân bằng có thể lấy đỉnh heap trái đưa sang heap phải. Nếu đỉnh ấy đã hết hạn mà chưa dọn, chương trình đang chuyển một bản ghi cũ như một phần tử sống, làm hỏng cả số lượng lẫn quan hệ phân chia.

Vì vậy kiểm tra hợp lệ không chỉ nằm trước thao tác in trung vị. Nó còn nằm trước bất kỳ thao tác nào sử dụng đỉnh để ra quyết định: di chuyển, so sánh ngưỡng, cộng vào tổng hoặc lấy ra logic.

### 9.3. Bản sao bằng nhau ở hai nửa

Giá trị bằng nhau có thể nằm ở cả hai phía của trung vị. Nếu xóa theo giá trị, phải có quy tắc xác định số lượng logic nào bị giảm và cách các khoản xóa được gắn với mô hình.

Nếu dùng id hoặc chỉ số riêng, có thể theo dõi phần tử thuộc phía nào rõ ràng hơn, nhưng vẫn phải cập nhật thông tin đó khi di chuyển giữa hai heap. Nếu dùng bản sao hoán đổi, phải chứng minh cách phân loại và dọn không làm sai số lượng từng nửa.

Không thể lấy riêng đoạn clean của một heap rồi xem toàn bộ thuật toán trung vị đã đúng. Nó chỉ giải phần bỏ bản ghi cũ ở đỉnh; cân bằng, phá hòa và thành viên từng phía là các nghĩa vụ riêng.

## 10. Bản ghi cũ trong thuật toán đường đi ngắn nhất

Một ví dụ khác của xóa trễ là Dijkstra với hàng đợi ưu tiên không hỗ trợ giảm khóa trực tiếp. Khi tìm được khoảng cách tốt hơn cho v, cập nhật distance[v] rồi đẩy thêm một cặp `(khoảng cách mới, v)`.

Bản cũ vẫn nằm trong heap. Khi lấy một cặp `(d, v)`, kiểm tra:

```cpp
if (d != distance[v]) continue;
```

Nếu khác, bản ghi không còn đại diện cho khoảng cách hiện hành và bị bỏ qua, không dùng nó để nới lỏng các cạnh ra.

### 10.1. Vì sao so giá trị có thể đủ ở đây?

Trong phiên bản chỉ tìm khoảng cách với cập nhật khi tìm được giá trị **nhỏ hơn nghiêm ngặt**, distance[v] chỉ giảm. Một giá trị cũ lớn hơn không trở thành hiện hành trở lại theo cách cập nhật đó.

Vì vậy giá trị khoảng cách có thể là điều kiện xác nhận phù hợp cho bài này, khác mô hình công việc có ưu tiên tăng, giảm, hủy rồi tạo lại. Không phải mọi trường hợp đều cần một version riêng, nhưng điều kiện kiểm tra phải được chứng minh theo cách trạng thái thay đổi.

Dijkstra còn cần những giả thiết riêng, đặc biệt trọng số cạnh không âm cho lập luận chốt khoảng cách chuẩn. Kiểm tra bản ghi cũ không biến Dijkstra thành một thuật toán đúng cho mọi đồ thị có trọng số âm.

### 10.2. Đẩy khi hòa có thể tạo công việc thừa

Nếu mục tiêu chỉ là khoảng cách và một đường đi, thường không cần đẩy thêm một bản ghi khi ứng viên bằng distance[v]. Những bản ghi cùng giá trị có thể không bị loại bởi phép kiểm tra khác distance và dẫn tới xử lý lại nhiều lần.

Nếu cần đếm đường đi tối ưu hoặc có điều kiện khác khi hòa, phải thiết kế phần ấy theo đúng bài toán; không chỉ đổi dấu cập nhật rồi mặc định cùng mọi bất biến.

Một cờ đã chốt cũng có thể được dùng trong những phiên bản Dijkstra đúng, nhưng nó thuộc chứng minh chốt trạng thái của thuật toán. Không sao chép cờ ấy sang mô hình có thể kích hoạt lại id rồi cho rằng bản ghi đời trước được nhận biết đủ.

## 11. Bộ nhớ tích tụ và cách xây lại

Xóa trễ tiết kiệm việc tìm, xóa hoặc sửa một phần tử nằm sâu, nhưng không tự giải phóng ngay bộ nhớ của bản ghi đó.

Ví dụ chỉ có một id hoạt động, nhưng SET nó nhiều lần với các ưu tiên tăng. Phiên bản mới luôn ở đỉnh; các phiên bản thấp hơn có thể nằm sâu mà không bị cleanTop đụng tới. Heap có thể tăng theo số cập nhật trong khi current chỉ có một id.

### 11.1. Cận theo tổng số bản ghi được tạo

Trong một bài có q thao tác, heap có cận O(q) bản ghi nếu mỗi thao tác tạo tối đa một bản mới. Đây có thể là cận đủ tốt theo giới hạn bài, không cần thêm cơ chế phức tạp.

Trong một hệ thao tác dài hoặc khi giới hạn bộ nhớ chặt theo số phần tử sống, có thể cần xây lại. Không báo O(L) với L là số phần tử sống nếu mã thực tế cho phép giữ O(q) bản cũ.

### 11.2. Xây lại từ nguồn trạng thái hiện hành

Với hàng đợi theo id ở chương trình chính:

1. Duyệt current để tạo đúng một Entry cho mỗi công việc sống.
2. Xây một heap mới từ các Entry ấy.
3. Thay heap cũ bằng heap mới và bỏ toàn bộ bản ghi cũ.

Nếu dùng một thao tác heapify tuyến tính trên vector, phần xây heap từ L bản ghi có thể thực hiện O(L). Nếu thêm từng bản bằng push, chi phí phần đó có cận O(L log(L + 1)). Phân tích theo đúng cách triển khai.

Version của các phần tử hiện hành không được đổi tùy ý chỉ vì xây lại; bản ghi mới phải khớp current. Bộ đếm cập nhật vẫn phải tránh tái dùng version cũ nếu những nguồn dữ liệu khác còn dựa vào nó.

Với cơ chế delayed theo giá trị, một lần xây lại từ đúng phần tử logic cũng cần làm mới các khoản xóa tương ứng: các bản vật lý cũ đã bị bỏ hết, nên không giữ nợ xóa để áp lên heap mới.

### 11.3. Không xây lại vô điều kiện sau mỗi thao tác

Nếu L phần tử sống và mỗi cập nhật đều quét toàn bộ L để xây lại, chương trình có thể thành O(qL). Việc gọi đó là dọn dẹp không làm biến mất chi phí.

Có thể kích hoạt khi heap vật lý lớn hơn một ngưỡng theo L, hoặc theo các đợt được phân tích phù hợp. Chọn và chứng minh chiến lược theo giới hạn bài; không khẳng định thời gian mỗi thao tác vẫn như cũ nếu thêm một bước xây lại lớn mà chưa tính nó.

### 11.4. Kích thước logic bằng 0

Nếu không còn phần tử sống, cấu trúc vật lý có thể vẫn chứa nhiều bản cũ. Một truy vấn phải dọn tới rỗng hoặc dùng thông tin logic để trả EMPTY với một cách quản lý nhất quán.

Nếu chủ động xóa toàn bộ heap khi không còn phần tử sống, cần làm mới các bảng nợ xóa liên quan. Không để nợ xóa từ một tập vật lý đã bị bỏ sang tác động lên phần tử mới trong tương lai.

## 12. Chọn xóa trực tiếp hay xóa trễ

| Nhu cầu | Cách có thể phù hợp | Chi phí hoặc điều kiện chính |
|---|---|---|
| Xóa đúng một bản sao theo giá trị, có thứ tự | Multiset, xóa bằng iterator | Giữ đủ số lần xuất hiện, thao tác tìm có log |
| Xóa đúng một đối tượng theo id và giá trị | Set khóa cặp, bảng id tới khóa | Phá hòa phải giữ danh tính |
| Lấy ưu tiên tốt nhất, có cập nhật hoặc hủy | Heap và version | Dọn trước khi sử dụng, bộ nhớ theo bản ghi tích tụ |
| Max/min cửa sổ đơn giản | Deque đơn điệu | Cần đúng cấu trúc cửa sổ tiến và quy tắc lấn át |
| Nhiều bản sao hoán đổi, heap không xóa tùy ý | Heap và delayed theo số lượng | Kiểm tra đủ số lượng logic, không dùng một cờ cho nhiều lần xóa |
| Cần tìm, xóa và cập nhật thường xuyên phần tử tùy ý | Cấu trúc có ánh xạ vị trí hoặc cây có thứ tự | Phức tạp hiện thực và cận thao tác cần được tính |

Một indexed heap có thể duy trì vị trí của từng id trong mảng heap để cập nhật hoặc xóa trực tiếp trong O(log L), nhưng phải cập nhật ánh xạ sau mỗi lần đổi chỗ. Nó là một cách khác với việc để nhiều ảnh chụp trong priority_queue.

Không bắt buộc dùng cách phức tạp hơn nếu xóa trễ O(q) bộ nhớ đã đáp ứng giới hạn. Ngược lại, nếu bộ nhớ phải sát số phần tử sống, tính đơn giản của priority_queue không thay thế việc phân tích các bản ghi cũ.
## 13. Quy trình thiết kế điều kiện hợp lệ

### Bước 1: Định nghĩa phần tử logic

Một phần tử là một giá trị, một lần xuất hiện theo vị trí hay một công việc theo id? Hai phần tử cùng value có hoán đổi được trong mọi thao tác của đề không?

Nếu chưa trả lời, chưa thể quyết định xóa theo giá trị là đủ hay phải có khóa phân biệt.

### Bước 2: Chọn nguồn trạng thái thật

Ví dụ:

```text
Chỉ số đầu cửa sổ quyết định còn hiệu lực hay hết hạn.
Map current quyết định id và version đang hoạt động.
LiveCount quyết định có bao nhiêu bản sao logic.
Distance quyết định khoảng cách hiện hành trong Dijkstra.
```

Heap là nơi đưa các ứng viên tốt lên trước; nó không nhất thiết là nơi giữ duy nhất mọi thông tin về hiệu lực. Tránh có hai bảng cùng được coi là nguồn sự thật nhưng cập nhật không nhất quán.

### Bước 3: Viết một hàm kiểm tra có ý nghĩa rõ

Ví dụ với version:

```text
valid(entry) = id tồn tại và entry.version bằng current[id].version.
```

Với cửa sổ:

```text
valid(entry) = entry.index nằm trong cửa sổ đang hỏi.
```

Không dùng một điều kiện chỉ đúng sau thao tác trước mà chưa xét thao tác hủy, thêm lại, cập nhật cùng giá trị hoặc đổi cửa sổ.

### Bước 4: Dọn trước mọi lần sử dụng

Dọn liên tục bằng while, không chỉ loại một bản rồi mặc định bản tiếp theo hợp lệ. Nhiều bản cũ có thể nằm liên tiếp ở đầu heap.

Các lần sử dụng gồm đọc kết quả, POP logic, chuyển phần tử giữa các heap, cân bằng và dùng đỉnh làm ngưỡng so sánh. Gom cơ chế dọn vào một hàm giúp tránh quên ở một nhánh thao tác.

### Bước 5: Cập nhật số lượng đúng một lần

Quy định rõ thao tác nào làm giảm số phần tử sống và thao tác nào chỉ trả nợ xóa vật lý. Không giảm ở cả hai thời điểm.

Khi một phần tử hợp lệ được POP vật lý và logic cùng lúc, không tạo thêm một khoản xóa trễ cho nó. Nếu không, một bản sao mới cùng giá trị có thể bị xóa bởi khoản nợ không có thật.

### Bước 6: Chứng minh bản hiện hành vẫn có đại diện

Bỏ bản cũ là an toàn nếu mỗi phần tử sống vẫn có một bản hợp lệ có thể được cấu trúc đưa lên khi cần. Nếu cập nhật map nhưng quên push bản mới, sau khi dọn các bản cũ heap có thể rỗng dù còn công việc sống.

Ngược lại, push bản mới mà không cập nhật nguồn trạng thái thật có thể khiến chính bản mới bị xem là không hợp lệ.

### Bước 7: Tính cận vật lý và công việc dọn

Đếm số bản ghi được tạo trong toàn bài, số bản bị xóa tối đa một lần và kích thước heap có thể đạt tới. Một thao tác có thể phải dọn nhiều bản, còn tổng dọn được chặn theo số lần tạo.

Nếu thêm cơ chế xây lại, tính cả chi phí quét trạng thái sống và heapify. Nếu dùng bảng băm, phân biệt cận kỳ vọng với cận bảo đảm của cây có thứ tự.

## 14. Các chuỗi thao tác kiểm thử có chủ đích

Các kết quả dưới đây được suy ra từ quy định thao tác, không phải báo cáo đã chạy chương trình.

### 14.1. Giá trị trùng trong cửa sổ

| Dãy | k | Các kết quả `(min, max, hiệu)` | Điều được kiểm tra |
|---|---:|---|---|
| `[5, 5, 5]` | 2 | `(5,5,0)`, `(5,5,0)` | Chỉ xóa một bản sao |
| `[1, 9, 9, 1]` | 2 | `(1,9,8)`, `(9,9,0)`, `(1,9,8)` | Phần tử trùng đi vào và đi ra |
| `[-4, 2, -4]` | 1 | `(-4,-4,0)`, `(2,2,0)`, `(-4,-4,0)` | Cửa sổ một phần tử |
| `[3, 1, 3]` | 3 | `(1,3,2)` | Một cửa sổ bằng toàn dãy |
| `[-1000000000000, 1000000000000]` | 2 | `(-1000000000000,1000000000000,2000000000000)` | Hiệu cần kiểu 64 bit |

Với bản heap xóa trễ của cửa sổ, thử thêm dãy tăng rất dài với k nhỏ. Câu trả lời max vẫn dễ biết, nhưng heap có thể tích tụ nhiều bản ghi. Đây là ca kiểm tra **cận bộ nhớ**, không chỉ đáp án.

### 14.2. Cập nhật ưu tiên cũ cao hơn ưu tiên mới

```text
SET 7 9
SET 7 3
PEEK
```

Đáp án là `7 3`. Bản 9 đứng trước trong heap nhưng đã cũ, phải được dọn.

Nếu chương trình chỉ trả top mà không đối chiếu current, nó sẽ in 9. Nếu chỉ so id còn hoạt động, nó cũng không loại được bản cũ của cùng id.

### 14.3. Hủy rồi dùng lại id

```text
SET 7 9
DEL 7
SET 7 3
PEEK
```

Đáp án vẫn là `7 3`. Version của lần SET sau không được giống bản cũ, ngay cả khi map đã xóa hoàn toàn id ở bước DEL.

Thử thêm trường hợp cùng ưu tiên:

```text
SET 7 5
DEL 7
SET 7 5
POP
PEEK
```

POP in `7 5`, sau đó PEEK in EMPTY. Bản đời trước không được trở thành một công việc bổ sung sau khi công việc hiện hành đã bị lấy ra.

### 14.4. Nhiều bản cũ liên tiếp ở đỉnh

```text
SET 4 10
SET 4 9
SET 4 8
DEL 4
PEEK
```

Đáp án là EMPTY. Một câu if chỉ xóa bản 10 rồi đọc bản 9 vẫn sai; cần while để tiếp tục cho tới đỉnh hợp lệ hoặc hết heap.

### 14.5. Phá hòa và ưu tiên âm

```text
SET 2 -5
SET 1 -5
PEEK
POP
PEEK
```

Kết quả lần lượt là:

```text
1 -5
1 -5
2 -5
```

Không dùng ưu tiên 0 như một công việc mặc định hoặc như dấu không có đáp án, vì mọi ưu tiên sống có thể âm. Khi hòa, id nhỏ hơn phải đứng trước theo quy định của chương trình.

### 14.6. Hủy hoặc lấy khi không có phần tử

```text
DEL 99
PEEK
POP
```

PEEK và POP đều in EMPTY. DEL id không có không tạo một công việc mới hoặc một khoản xóa trễ có thể tác động tới lần thêm sau.

Đây là hành vi đã quy định cho chương trình theo id. Một bài khác có thể bảo đảm lệnh xóa luôn hợp lệ; khi đó cần giữ bất biến của bài ấy, không tự đổi nghĩa thao tác để bỏ qua mọi sai sót.

### 14.7. Nợ xóa theo số lượng

Với heap các giá trị hoán đổi, thử thêm ba bản 5 rồi xóa logic hai bản trước khi gọi clean. Sau dọn phải còn đúng một bản 5 hợp lệ.

Một cờ bool chỉ ghi “có xóa 5” có thể chỉ loại một bản và để thừa một bản. Một bộ đếm bị giảm hai lần cho cùng một xóa có thể làm mất bản hợp lệ cuối.

Thử xóa logic một bản, dọn xong, rồi thêm lại cùng giá trị. Phần tử mới phải còn hiệu lực vì khoản nợ cũ đã được trả hết và xóa khỏi bảng.

## 15. Bộ đối chiếu đơn giản trên dữ liệu nhỏ

### 15.1. Với cửa sổ

Cho mỗi đoạn dài k, quét trực tiếp k phần tử để tìm min và max. So từng cửa sổ với bản multiset hoặc heap. Cách trực tiếp có O(nk), nhưng với n nhỏ nó bám sát định nghĩa và không dùng cùng cơ chế xóa.

Nếu sai khi cửa sổ thay đổi, ghi rõ phần tử mới vào, vị trí rời, số lần xuất hiện trước và sau. Một bảng số lượng nhỏ giúp phát hiện việc erase theo khóa làm mất nhiều bản sao.

### 15.2. Với hàng đợi theo id

Dùng một map nhỏ làm mô hình duy nhất:

- SET thay cặp id và ưu tiên hiện hành.
- DEL xóa id nếu có.
- PEEK quét toàn map để chọn ưu tiên lớn nhất, hòa thì id nhỏ nhất.
- POP quét như PEEK rồi xóa đúng id được chọn.

Không dùng heap hoặc version trong bộ đối chiếu này; quét trực tiếp toàn phần tử sống. Với ít thao tác, chi phí lớn hơn không đáng ngại và tránh lặp cùng lỗi kiểm tra bản cũ.

So cả đầu ra từng PEEK/POP và tập id sống sau các thao tác quan trọng. Hai chương trình có thể tình cờ trả cùng đỉnh trong một ca nhưng khác các phần tử phía sau, làm lỗi chỉ lộ về sau.

### 15.3. Những quan hệ giúp kiểm tra thêm

Với quy định hàng đợi theo id:

- DEL một id không tồn tại không thay đổi mọi câu trả lời sau đó, nếu không có thao tác khác chen vào làm nó tồn tại ở thời điểm DEL.
- DEL cùng id hai lần liền chỉ có tác dụng logic của lần đầu.
- SET liên tiếp cùng id trước khi có truy vấn phải để đúng trạng thái của lần SET cuối.
- Thêm cùng một hằng số vào mọi ưu tiên trong một chuỗi thao tác không đổi thứ tự chọn id, nếu không tràn kiểu; các ưu tiên in ra tăng theo hằng số đó.
- Một PEEK lặp lại ngay sau PEEK, không có SET, DEL hoặc POP xen giữa, phải trả cùng kết quả logic.

Kích thước heap có thể khác giữa các chuỗi thao tác tương đương về logic, vì lịch sử các bản ghi khác nhau. Không dùng việc hai heap có cùng size làm tiêu chí hai trạng thái logic tương đương.

Nếu có xây lại, kiểm tra mọi câu trả lời trước và sau xây lại không đổi khi dữ liệu logic không đổi. Một lần xây lại không được nhân đôi công việc hoặc giữ nợ xóa của các bản vật lý đã bỏ.

## 16. Những lỗi phổ biến và phản hồi chấm

| Triệu chứng | Nguyên nhân nên kiểm tra |
|---|---|
| Mất mọi bản sao bằng giá trị khi chỉ một phần tử rời cửa sổ | Dùng multiset.erase(key) thay vì erase(iterator) |
| Cửa sổ có phần tử cũ trở lại làm max | Chưa kiểm tra chỉ số hết hạn trước khi dùng top |
| SET ưu tiên thấp hơn nhưng top vẫn là giá trị cũ | Thiếu điều kiện hợp lệ theo version hoặc trạng thái hiện hành |
| Hủy rồi tạo lại id nhận một ưu tiên đời trước | Chỉ kiểm tra active hoặc tái dùng version sau xóa |
| Chỉ dọn được một trong nhiều bản cũ | Dùng if thay vì while |
| Phần tử mới cùng giá trị bị xóa oan | Tạo nợ xóa cho phần tử không tồn tại hoặc không xóa nợ đã trả |
| Số phần tử sống âm hoặc trung vị lệch | Giảm số lượng logic cả lúc đánh dấu lẫn lúc dọn vật lý |
| Hai heap cân bằng theo size nhưng trả sai | Size vật lý chứa cả phần tử hết hạn |
| Heap có thứ tự sai sau cập nhật map | Comparator phụ thuộc dữ liệu bên ngoài đang thay đổi |
| Chương trình rỗng giả dù map còn công việc | Cập nhật trạng thái thật nhưng quên đẩy bản mới |
| PEEK tự tạo thêm id | Dùng operator[] của map để kiểm tra tồn tại |
| Bộ nhớ tăng dù số phần tử sống nhỏ | Bản ghi cũ bị chôn trong heap; cận theo lịch sử chưa được tính |
| Runtime Error sau pop/erase | Dùng lại tham chiếu hoặc iterator đã không còn hợp lệ |

Với **Wrong Answer**, tìm thao tác đầu tiên mà mô hình quét trực tiếp khác chương trình. Ghi đỉnh vật lý, điều kiện hợp lệ, trạng thái hiện hành và số lượng liên quan. Phân biệt “đỉnh sai vì bản cũ chưa dọn” với “bảng trạng thái thật đã sai trước đó”.

Với **Time Limit Exceeded**, đếm tổng số bản được tạo và dọn, chi phí tra cứu map, kích thước heap thực tế và tần suất xây lại. Một thao tác dọn nhiều phần tử không tự làm tổng thành bậc hai nếu mỗi bản chỉ dọn một lần; xây lại toàn bộ sau mỗi cập nhật thì có thể.

Với **Memory Limit Exceeded**, so số bản ghi vật lý với số phần tử logic. Kiểm tra các khóa zero trong bảng delayed có bị giữ mãi, các bản cũ có bị chôn và có lưu dư danh sách lịch sử không. Chọn cận bộ nhớ theo mã đang dùng, không theo kích thước cửa sổ hoặc current mong muốn.

Với **Runtime Error**, kiểm tra empty trước top/pop, end trước erase(iterator), và việc đọc lại một Entry qua tham chiếu sau khi heap thay đổi. Xóa trễ không miễn các điều kiện sử dụng container cơ bản.

Sau một sửa đổi, dùng lại ca gây lỗi cùng các biến thể trùng giá trị, hủy hai lần, thêm lại id và ưu tiên âm. Chúng nhấn mạnh những ranh giới khác nhau của tính hợp lệ.

## 17. Bài tập tự kiểm tra

### Câu 1

Một multiset chứa `{4, 4, 7}`. Cần xóa đúng một bản 4. So tác dụng của erase(4) với find(4) rồi erase(iterator). Sau mỗi cách, min và số phần tử còn lại là gì?

### Câu 2

Trong heap max của cửa sổ trượt, vì sao chỉ dọn những bản hết hạn ở đỉnh là đủ để trả max đúng? Vì sao điều đó không bảo đảm heap chỉ có O(k) phần tử?

### Câu 3

Thực hiện `SET 8 10`, `DEL 8`, `SET 8 2`, rồi PEEK. Nếu điều kiện hợp lệ chỉ là id đang có trong current, có thể sai thế nào? Version mới giải quyết điều gì?

### Câu 4

Ba bản ghi cũ cùng id đều đứng trước mọi phần tử sống. Một hàm clean dùng if để lấy ra một bản có đủ không? Cần lặp tới điều kiện nào?

### Câu 5

Thêm hai bản 5, xóa logic một bản rồi dọn. liveCount và delayed nên thay đổi ở những thời điểm nào? Vì sao không giảm liveCount thêm khi trả nợ xóa vật lý?

### Câu 6

Một heap có 1000 bản ghi nhưng current chỉ có một id. Có mâu thuẫn với xóa trễ không? Cần dùng đại lượng nào khi báo cận bộ nhớ và chi phí heap?

### Câu 7

Trong Dijkstra chỉ cập nhật khi tìm được khoảng cách nhỏ hơn, vì sao kiểm tra `d != distance[v]` có thể loại bản ghi cũ? Điều đó có cho phép dùng thuật toán chuẩn trên cạnh âm không?

### Câu 8

Một comparator của heap đọc ưu tiên hiện tại từ map thay vì trường cố định trong Entry. Sau một lần sửa map, vì sao không thể mặc định heap đã có thứ tự đúng? Hãy nêu cách tổ chức cập nhật của chương trình trong bài.

## 18. Đáp án tự đối chiếu

### Câu 1

erase(4) xóa cả hai bản, còn `{7}`, min 7 và size 1. Tìm một iterator của 4 rồi xóa chỉ bản ấy, còn `{4, 7}`, min 4 và size 2. Muốn giảm số lượng một lần thì dùng cách sau, sau khi kiểm tra iterator tồn tại.

### Câu 2

Sau khi bỏ các đỉnh hết hạn, đỉnh hợp lệ không thể kém hơn một bản hợp lệ nằm sâu theo thứ tự heap. Các bản cũ nằm sâu chưa ảnh hưởng kết quả hiện tại. Nhưng trên dãy tăng, max mới luôn ở đỉnh và các bản cũ nhỏ hơn có thể không bao giờ được dọn trong lượt quét, nên kích thước có thể tới O(n).

### Câu 3

Bản cũ ưu tiên 10 vẫn mang id 8, và id 8 đang sống lại, nên điều kiện chỉ kiểm tra active nhận nhầm nó và có thể trả 10 thay vì 2. Version phân biệt lần SET hiện hành với vòng đời cũ. Version không được khởi tạo trùng khi tạo lại id.

### Câu 4

Không. Sau khi lấy một bản, đỉnh mới vẫn có thể cũ. Cần while tới khi heap rỗng hoặc đỉnh thỏa đầy đủ điều kiện hợp lệ, rồi mới đọc hoặc POP logic.

### Câu 5

Sau hai lần thêm, liveCount[5] bằng 2, delayed[5] bằng 0. Xóa logic làm liveCount còn 1 và delayed thành 1. Dọn một bản vật lý giảm delayed về 0, liveCount vẫn 1. Nếu giảm liveCount lần nữa, cùng một lần xóa logic bị tính hai lần và làm mất số lượng của bản còn sống.

### Câu 6

Không mâu thuẫn: nhiều ảnh chụp cũ có thể nằm sâu. Bộ nhớ phụ thuộc số bản vật lý giữ lại và bảng trạng thái phụ. Chi phí push/pop của heap phụ thuộc kích thước vật lý đó, không chỉ số id sống. Cần phân tích theo tổng bản ghi tạo ra hoặc có chiến lược xây lại được tính chi phí riêng.

### Câu 7

Khoảng cách hiện hành chỉ giảm khi có cải thiện nghiêm ngặt, nên một khoảng cách cũ lớn hơn không trở thành hiện hành trở lại. So sánh với distance là điều kiện phù hợp để bỏ bản cũ trong mô hình ấy. Dijkstra chuẩn vẫn cần giả thiết riêng về trọng số không âm; kiểm tra bản ghi cũ không sửa được việc mất giả thiết chốt khoảng cách khi có cạnh âm.

### Câu 8

Heap đã được bố trí theo các so sánh ở thời điểm các thao tác trước. Sửa dữ liệu ngoài làm quan hệ so sánh thay đổi nhưng không thực hiện đổi chỗ các nút, nên thứ tự lưu trữ có thể không còn thỏa heap.

Chương trình giữ priority và version bất biến trong từng Entry. SET cập nhật current rồi push một Entry mới; các Entry cũ được kiểm tra version và bỏ khi lên đỉnh. Comparator chỉ đọc các trường của Entry, không đọc ưu tiên biến đổi từ map.