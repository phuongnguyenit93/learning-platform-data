# Quản lý phần tử ưu tiên bằng heap và priority queue

Nhiều bài lập trình thi đấu yêu cầu lặp lại cùng một việc: chọn phần tử tốt nhất trong những phần tử đang có, xử lý nó, rồi thêm các phần tử mới. Nếu sau mỗi lần thêm đều sắp xếp lại toàn bộ tập, thuật toán có thể chậm. Nếu chỉ giữ một phần tử tốt nhất, sau khi lấy nó ra ta lại thiếu thông tin để tìm phần tử tiếp theo.

Heap giữ một trật tự vừa đủ để lấy phần tử ưu tiên nhất ở gốc, đồng thời hỗ trợ thêm và lấy bỏ hiệu quả. Priority queue là giao diện thể hiện nhu cầu đó: phần tử nào được xử lý tiếp theo được quyết định bằng khóa ưu tiên, thay vì thứ tự đến như queue FIFO.

Bài học giải thích cấu trúc heap, cách dùng `std::priority_queue` trong C++17, thiết kế comparator và hai ứng dụng: mô phỏng công việc có ưu tiên, Dijkstra với bản ghi cũ. Các phần sau trình bày giữ K phần tử tốt nhất, giới hạn cập nhật và cách tạo ca kiểm thử.

## 1. Priority queue quyết định phần tử nào ra trước

Giả sử lần lượt thêm các số `8`, `2`, `5`.

| Cấu trúc hoặc quy tắc | Thứ tự lấy ra nếu không thêm gì nữa |
|---|---|
| Queue FIFO | `8, 2, 5` |
| Stack LIFO | `5, 2, 8` |
| Max-priority queue | `8, 5, 2` |
| Min-priority queue | `2, 5, 8` |

Priority queue không giữ thứ tự đến nếu khóa ưu tiên yêu cầu thứ tự khác. Khi nhiều phần tử có cùng khóa, cấu trúc cũng không tự bảo đảm phần tử đến trước ra trước. Nếu đề yêu cầu quy tắc hòa, ta phải đưa nó vào khóa hoặc comparator.

Hai cách dùng phổ biến:

```text
Max-heap: phần tử lớn nhất nằm ở đỉnh.
Min-heap: phần tử nhỏ nhất nằm ở đỉnh.
```

“Lớn nhất” hoặc “nhỏ nhất” được hiểu theo thứ tự so sánh đã chọn. Trong một bài công việc, số ưu tiên nhỏ hơn có thể quan trọng hơn; khi đó cần min-heap dù ngôn ngữ tự nhiên gọi nó là “ưu tiên cao nhất”.

Trước khi viết mã, nên phát biểu bằng một câu rõ ràng:

```text
Trong mọi công việc đang chờ, chọn công việc có p nhỏ nhất;
nếu p bằng nhau, chọn công việc đến sớm nhất.
```

Câu đó đủ cụ thể để chuyển thành comparator và kiểm thử.

## 2. Heap chỉ giữ thứ tự giữa cha và con

Binary heap là một cây nhị phân hoàn chỉnh: các tầng được điền từ trên xuống, tầng cuối từ trái sang phải. Nó thường được biểu diễn bằng một mảng hoặc vector.

Với max-heap:

```text
Giá trị của cha không nhỏ hơn giá trị của mỗi con.
```

Với min-heap, đổi thành cha không lớn hơn các con.

Ví dụ max-heap lưu theo thứ tự tầng:

```text
[9, 7, 8, 1, 3, 2]
```

Tương ứng:

```text
        9
      /   \
     7     8
    / \   /
   1   3 2
```

Mảng này không được sắp xếp giảm dần: `7` đứng trước `8`. Heap không yêu cầu thứ tự giữa hai nhánh khác nhau hoặc giữa hai anh em.

Điều được bảo đảm là gốc tốt nhất. Với max-heap, đi từ gốc xuống bất kỳ đỉnh nào, giá trị không tăng; vì vậy gốc không nhỏ hơn mọi phần tử trong cây.

Không dùng tìm kiếm nhị phân trên mảng heap như thể nó đã được sắp xếp. Tìm một phần tử bất kỳ trong binary heap thông thường có thể cần O(N) bước, dù lấy cực trị rất nhanh.

### Ánh xạ chỉ số 0-based

Với phần tử ở chỉ số i:

```text
Con trái: 2*i + 1, nếu còn trong miền.
Con phải: 2*i + 2, nếu còn trong miền.
Cha: floor((i - 1)/2), chỉ dùng khi i > 0.
```

Điều kiện i dương quan trọng nếu dùng kiểu chỉ số không dấu: `i - 1` tại gốc có thể bị cuộn về một giá trị rất lớn.

Cây hoàn chỉnh có chiều cao O(log N). Tính chất này là cơ sở cho chi phí sửa heap sau khi thêm hoặc xóa gốc.

## 3. Thêm và lấy bỏ gốc hoạt động thế nào?

### Thêm một phần tử

Thêm phần tử mới vào cuối mảng để giữ dạng cây hoàn chỉnh. Nếu nó tốt hơn cha, đổi chỗ với cha và tiếp tục đi lên. Quá trình thường được gọi là sift-up.

Từ max-heap:

```text
[9, 7, 8, 1, 3, 2]
```

thêm `10`:

```text
Thêm cuối:     [9, 7, 8, 1, 3, 2, 10]
Đổi với 8:     [9, 7, 10, 1, 3, 2, 8]
Đổi với 9:     [10, 7, 9, 1, 3, 2, 8]
```

Chỉ đường từ lá mới lên gốc có thể vi phạm. Các nhánh khác vẫn giữ tính chất heap, nên không cần sắp xếp toàn bộ dãy.

### Lấy bỏ phần tử tốt nhất

Đọc gốc, đưa phần tử cuối lên gốc rồi bỏ ô cuối. Tiếp theo, nếu gốc mới kém một con, đổi nó với người con tốt hơn và đi xuống. Đây là sift-down.

Ví dụ xóa `9` từ heap ban đầu:

```text
Đưa 2 lên gốc: [2, 7, 8, 1, 3]
Đổi với 8:     [8, 7, 2, 1, 3]
```

Với max-heap, phải so sánh hai con và chọn con lớn hơn khi cần đổi. Chỉ luôn chọn con trái có thể để cha nhỏ hơn con phải sau khi sửa.

Mỗi lần sửa đi qua không quá chiều cao cây, nên số bước so sánh và đổi chỗ là O(log N). Đọc gốc không sửa cây nên O(1).

## 4. Dùng std::priority_queue trong C++17

Theo [cppreference: std::priority_queue](https://en.cppreference.com/cpp/container/priority_queue), đây là một container adaptor, mặc định dùng vector và đưa phần tử lớn nhất lên đỉnh; có thể thay comparator để đổi thứ tự.

### Max-heap mặc định

```cpp
#include <queue>

std::priority_queue<int> heap;
heap.push(8);
heap.push(2);
heap.push(5);

if (!heap.empty()) {
    int largest = heap.top();  // 8
    heap.pop();               // Xóa 8.
}
```

Sau đó top là `5`. Các phần tử bằng nhau vẫn được giữ riêng: push ba số `4` tạo ba phần tử, không tự gộp như một tập không trùng.

### Min-heap

```cpp
#include <functional>
#include <queue>
#include <vector>

std::priority_queue<int, std::vector<int>, std::greater<int>> heap;
heap.push(8);
heap.push(2);
heap.push(5);
// heap.top() bằng 2.
```

Ba tham số lần lượt là kiểu phần tử, container nền và kiểu so sánh.

Không cần đổi dấu mọi giá trị chỉ để tạo min-heap. Đổi dấu làm mã khó đọc hơn khi có nhiều trường và có thể tràn tại giá trị nhỏ nhất của kiểu số nguyên có dấu. Comparator thể hiện thứ tự trực tiếp hơn.

### Các thao tác thường dùng

| Thao tác | Ý nghĩa |
|---|---|
| `push(value)` | Thêm một phần tử |
| `emplace(...)` | Tạo phần tử từ các đối số tại vị trí lưu |
| `top()` | Xem phần tử ưu tiên nhất, không xóa |
| `pop()` | Xóa phần tử ưu tiên nhất, không trả về giá trị |
| `empty()` | Có rỗng không |
| `size()` | Số bản ghi hiện có trong heap |

Muốn lấy và dùng phần tử, đọc trước rồi pop:

```cpp
auto current = heap.top();
heap.pop();
```

Không viết `auto current = heap.pop();`. Không gọi top hoặc pop khi heap rỗng. Cũng không giữ một tham chiếu tới top rồi pop và tiếp tục dùng tham chiếu ấy: phần tử tham chiếu có thể đã bị xóa hoặc bị thay trong lúc sửa heap.

## 5. Chi phí thao tác và xây heap ban đầu

Với N phần tử và kiểu dữ liệu nhỏ có phép so sánh, di chuyển O(1):

| Công việc | Chi phí điển hình của binary heap |
|---|---|
| Xem top, empty, size | O(1) |
| Sửa heap sau thêm hoặc xóa gốc | O(log(N + 1)) |
| Xây heap từ toàn bộ N phần tử sẵn có | O(N) |
| Lấy hết N phần tử theo thứ tự | O(N log(N + 1)) |
| Tìm hoặc xóa một phần tử tùy ý không có vị trí lưu | Có thể cần O(N) để tìm |

Với priority_queue mặc định dùng vector, một lần push riêng lẻ còn có thể phải cấp lại vùng nhớ và di chuyển nhiều phần tử. Chi phí thêm được dùng theo phân tích cộng dồn; số so sánh để sửa heap vẫn logarithm. Không khẳng định mọi push có thời gian thực tế cố định.

Nếu đã có vector dữ liệu, có thể dùng các thuật toán heap trong `<algorithm>`:

```cpp
#include <algorithm>
#include <vector>

std::vector<int> values = {9, 2, 7, 1};
std::make_heap(values.begin(), values.end());

values.push_back(10);
std::push_heap(values.begin(), values.end());

int largest = values.front();
std::pop_heap(values.begin(), values.end());
values.pop_back();
```

[std::make_heap](https://en.cppreference.com/cpp/algorithm/make_heap) xây heap với số phép so sánh tuyến tính. Lập luận trực giác là phần lớn nút ở gần lá, chỉ có rất ít nút phải đi xuống nhiều tầng; không phải N nút đều đi qua log N tầng.

`pop_heap` đưa phần tử ở gốc cũ về cuối và giữ heap trên phần còn lại, nhưng không làm vector ngắn lại. Cần pop_back để xóa phần tử vừa tách nếu đó là mục tiêu. `push_heap` giả định phần trước phần tử cuối đã là heap.

Nếu dùng comparator riêng cho min-heap, các lần make_heap, push_heap, pop_heap phải dùng cùng một quy tắc. Sửa tùy ý các phần tử bên trong vector có thể phá heap; priority_queue che những thao tác đó để giảm khả năng dùng sai.

## 6. Comparator: viết thứ tự ưu tiên thay vì đoán dấu

Với priority_queue, một cách đọc tiện dùng là:

```text
compare(a, b) trả true khi a có thứ tự ưu tiên thấp hơn b
trong cách lấy top mà ta đang thiết kế.
```

Muốn số nhỏ hơn ra trước, trả `a > b`, vì a lớn hơn thì kém ưu tiên hơn b. Muốn số lớn hơn ra trước, trả `a < b`.

Với bản ghi công việc, giả sử số p nhỏ hơn được xử lý trước và hòa thì đến sớm hơn được xử lý trước:

```cpp
struct Job {
    long long priority;
    long long arrival;
    int id;
};

struct LowerPriority {
    bool operator()(const Job& a, const Job& b) const {
        if (a.priority != b.priority) {
            return a.priority > b.priority;
        }
        return a.arrival > b.arrival;
    }
};
```

Kiểm tra tay:

```text
p của a bằng 7, p của b bằng 2: compare(a,b) đúng, a phải chờ sau.
Cùng p, arrival của a bằng 8, của b bằng 3: a đến muộn nên chờ sau.
```

### So sánh phải nhất quán

Comparator cần là một thứ tự yếu nghiêm ngặt. Các kiểm tra tối thiểu có ích:

- So một phần tử với chính nó phải trả false.
- Không thể vừa cho a đứng trước b, vừa cho b đứng trước a.
- Quan hệ phải bắc cầu và các phần tử được coi là tương đương phải có cách so sánh nhất quán.

Không dùng `a.priority >= b.priority`: khi hai phần tử bằng nhau, nó trả true cả hai chiều và còn trả true khi so với chính nó.

Không dùng `a.priority - b.priority` như một mẹo so sánh. Hàm trả bool có thể coi cả hiệu âm lẫn dương là true, và phép trừ còn có nguy cơ tràn. Viết phép so sánh trực tiếp theo từng trường.

Comparator không nên phụ thuộc vào một bảng ưu tiên bên ngoài đang bị thay đổi trong lúc phần tử vẫn ở heap. Sửa bảng không tự làm heap chạy lại sift-up hoặc sift-down; thứ tự lưu có thể không còn phù hợp.

## 7. Pair và thứ tự hòa mặc định

Các cặp được so theo thứ tự từ điển: so first trước, nếu bằng mới so second.

```cpp
using Entry = std::pair<long long, int>;
std::priority_queue<Entry, std::vector<Entry>, std::greater<Entry>> heap;
```

Kiểu này cho first nhỏ nhất ra trước; nếu first bằng, second nhỏ nhất ra trước. Nó phù hợp để lưu `(khoảng cách, đỉnh)` trong Dijkstra, nơi thứ tự đỉnh khi khoảng cách bằng nhau không ảnh hưởng đáp án.

Không mặc định nó giữ thứ tự đến khi first bằng nhau. Nếu second là mã công việc, mã nhỏ hơn được ưu tiên, khác với đến sớm hơn. Muốn thứ tự đến, lưu thêm số thứ tự hoặc dùng comparator rõ ràng.

Thứ tự khai báo trường cũng quan trọng:

```text
(distance, vertex) ưu tiên khoảng cách.
(vertex, distance) ưu tiên mã đỉnh.
```

Một min-heap có comparator đúng nhưng lưu đảo trường vẫn có thể chọn sai ứng viên thuật toán cần.

## 8. Bài toán mô phỏng công việc có ưu tiên

### Đề bài

Ban đầu không có công việc chờ. Thực hiện Q lệnh:

| Lệnh | Ý nghĩa |
|---|---|
| `ADD id p` | Thêm công việc id có mức ưu tiên p, không in |
| `TOP` | In id của công việc sẽ chạy tiếp, không xóa; rỗng thì in EMPTY |
| `RUN` | Lấy bỏ và in id công việc sẽ chạy tiếp; rỗng thì in EMPTY |
| `SIZE` | In số công việc đang chờ |

Công việc có p nhỏ hơn chạy trước. Khi p bằng nhau, công việc được ADD sớm hơn chạy trước. Mỗi id chỉ xuất hiện trong đúng một lệnh ADD của toàn bộ dữ liệu.

Ràng buộc:

```text
0 ≤ Q ≤ 200000
1 ≤ id ≤ 10^9
-10^9 ≤ p ≤ 10^9
Mọi lệnh hợp lệ theo danh sách.
```

Đầu vào gồm Q rồi Q dòng lệnh. Mỗi kết quả được in trên một dòng.

Ví dụ:

```text
Input
10
ADD 8 5
ADD 3 2
ADD 9 2
TOP
RUN
ADD 1 1
RUN
RUN
RUN
RUN

Output
3
3
1
9
8
EMPTY
```

Công việc 3 và 9 cùng p bằng 2, nhưng 3 đến trước. Sau khi chạy 3, công việc 1 mới đến có p bằng 1 nên được xử lý trước 9. Priority queue giữ ưu tiên hiện tại, không cam kết mọi công việc sẽ chạy theo toàn bộ thứ tự ADD.

### Chương trình C++17

```cpp
#include <iostream>
#include <queue>
#include <string>
#include <vector>

struct Job {
    long long priority;
    long long arrival;
    int id;
};

struct LowerPriority {
    bool operator()(const Job& a, const Job& b) const {
        if (a.priority != b.priority) {
            return a.priority > b.priority;
        }
        return a.arrival > b.arrival;
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int queryCount;
    std::cin >> queryCount;

    std::priority_queue<Job, std::vector<Job>, LowerPriority> pending;
    long long arrival = 0;

    for (int i = 0; i < queryCount; ++i) {
        std::string command;
        std::cin >> command;

        if (command == "ADD") {
            int id;
            long long priority;
            std::cin >> id >> priority;
            pending.push({priority, arrival++, id});
        } else if (command == "TOP") {
            if (pending.empty()) {
                std::cout << "EMPTY\n";
            } else {
                std::cout << pending.top().id << '\n';
            }
        } else if (command == "RUN") {
            if (pending.empty()) {
                std::cout << "EMPTY\n";
            } else {
                Job current = pending.top();
                pending.pop();
                std::cout << current.id << '\n';
            }
        } else if (command == "SIZE") {
            std::cout << pending.size() << '\n';
        }
    }

    return 0;
}
```

Arrival là số thứ tự thêm duy nhất, nên hai công việc đang chờ không hòa cả priority lẫn arrival. Không cần cho id tham gia comparator vì đề không dùng id để xử lý hòa.

Bất biến sau mỗi lệnh: heap chứa đúng những công việc đã ADD mà chưa RUN; comparator đưa công việc phù hợp quy tắc lên top. ADD đưa thêm đúng một công việc, TOP không đổi tập, RUN xóa đúng phần tử tốt nhất và SIZE đếm đúng số phần tử. Quy nạp theo lệnh cho tính đúng của mô phỏng.

Thời gian xấu nhất theo Q là O(Q log(Q + 1)), bộ nhớ O(Q) nếu mọi lệnh đều thêm mà chưa chạy. Không có cập nhật hay hủy trong đề mẫu, nên mỗi bản ghi trong heap đều là công việc thật đang chờ.

## 9. Priority queue không tự cập nhật ưu tiên của một bản ghi

Giả sử heap chứa bản ghi `(10, A)`, rồi phát hiện A thực ra chỉ cần ưu tiên 5. Std::priority_queue không có thao tác tìm A và decrease-key trực tiếp qua giao diện thông thường.

Không sửa một bảng `priority[A]` bên ngoài rồi hy vọng comparator đọc bảng ấy sẽ làm A tự đi lên đúng vị trí. Các quan hệ cha con được tạo ở những lần push, pop trước; heap không theo dõi sự thay đổi của dữ liệu ngoài nó.

Một cách thực dụng là:

```text
Lưu trạng thái tốt nhất hiện tại của A ở một bảng riêng.
Thêm bản ghi mới (5, A) vào heap.
Giữ bản ghi cũ (10, A) tạm thời.
Khi lấy một bản ghi ra, kiểm tra nó còn khớp trạng thái hiện tại không.
Nếu đã cũ thì bỏ qua, không thực hiện công việc chính.
```

Đây thường được gọi là lazy deletion hoặc bỏ bản ghi cũ khi cần. Trong Dijkstra, bảng riêng là distance; một đỉnh có thể có nhiều khoảng cách ứng viên nằm trong heap nhưng chỉ giá trị bằng distance hiện tại được dùng để mở rộng.

Cách lưu các cặp khoảng cách và đỉnh, rồi kiểm tra bản ghi cũ trước khi duyệt cạnh, được trình bày trong [cp-algorithms: Dijkstra on sparse graphs](https://cp-algorithms.com/graph/dijkstra_sparse.html).

Mẫu này không làm bản ghi cũ biến mất ngay. Nó đổi việc xóa hoặc sửa khó thành thêm mới và kiểm tra tại thời điểm lấy ra, với chi phí bộ nhớ và số lượt pop cần được tính.

## 10. Bài toán Dijkstra với cạnh không âm

### Đề bài

Cho đồ thị có hướng có n đỉnh, m cạnh. Mỗi cạnh u đến v có trọng số nguyên không âm w. Từ đỉnh nguồn s, tìm chi phí đường đi nhỏ nhất đến từng đỉnh.

Ràng buộc:

```text
1 ≤ n ≤ 200000
0 ≤ m ≤ 400000
1 ≤ s, u, v ≤ n
0 ≤ w ≤ 10^9
```

Có thể có cạnh lặp và self-loop. Đầu vào:

```text
n m s
u1 v1 w1
...
um vm wm
```

In n số theo thứ tự đỉnh. Khoảng cách nguồn bằng 0; đỉnh không đến được in -1.

Ví dụ:

```text
Input
6 6 1
1 2 10
1 3 2
3 2 3
2 4 1
3 4 20
4 5 4

Output
0 5 2 6 10 -1
```

Đường đến đỉnh 2 qua đỉnh 3 có chi phí `2 + 3 = 5`, tốt hơn cạnh trực tiếp chi phí 10.

### Tập ứng viên và mảng khoảng cách

Đặt distance[v] là khoảng cách tốt nhất đã phát hiện, chưa nhất thiết đã chốt ngay khi được gán lần đầu. Ban đầu chỉ distance[s] bằng 0, mọi đỉnh khác là INF.

Heap là min-heap của các cặp:

```text
(khoảng cách ứng viên, đỉnh).
```

Lấy ứng viên có khoảng cách nhỏ nhất. Nếu khoảng cách lấy ra khác distance[u], đây là bản ghi cũ. Nếu khớp, thử cải thiện các đỉnh v qua từng cạnh u đến v:

```text
candidate = distance[u] + weight(u, v).
Nếu candidate < distance[v]:
    distance[v] = candidate.
    thêm (candidate, v) vào heap.
```

Dùng dấu nhỏ hơn nghiêm ngặt. Một đường khác bằng khoảng cách đang có không cần tạo thêm bản ghi nếu chỉ hỏi khoảng cách. Với chu trình trọng số 0, đưa lại mọi ứng viên bằng nhau có thể tạo công việc lặp vô ích, thậm chí không dừng nếu cài đặt không chặn được việc lặp ấy.

## 11. Chương trình C++17 cho Dijkstra

```cpp
#include <functional>
#include <iostream>
#include <limits>
#include <queue>
#include <utility>
#include <vector>

struct Edge {
    int to;
    long long weight;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, m, start;
    std::cin >> n >> m >> start;
    --start;

    std::vector<std::vector<Edge>> graph(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        long long weight;
        std::cin >> u >> v >> weight;
        --u;
        --v;
        graph[u].push_back({v, weight});
    }

    const long long INF = std::numeric_limits<long long>::max() / 4;
    std::vector<long long> distance(n, INF);

    using Entry = std::pair<long long, int>;
    std::priority_queue<Entry, std::vector<Entry>, std::greater<Entry>> heap;

    distance[start] = 0;
    heap.push({0, start});

    while (!heap.empty()) {
        auto [currentDistance, u] = heap.top();
        heap.pop();

        if (currentDistance != distance[u]) {
            continue;
        }

        for (const Edge& edge : graph[u]) {
            long long candidate = currentDistance + edge.weight;
            if (candidate < distance[edge.to]) {
                distance[edge.to] = candidate;
                heap.push({candidate, edge.to});
            }
        }
    }

    for (int v = 0; v < n; ++v) {
        if (v > 0) {
            std::cout << ' ';
        }
        std::cout << (distance[v] == INF ? -1 : distance[v]);
    }
    std::cout << '\n';
    return 0;
}
```

Các chỉ số đỉnh được đổi từ 1-based về 0-based ngay khi đọc. Đồ thị có hướng nên chỉ thêm một chiều. Nếu đề khác là vô hướng, cần thêm cả hai cạnh và tính tổng số cạnh lưu tương ứng.

### Theo dõi bản ghi cũ trong ví dụ

Sau khi mở rộng đỉnh 1, heap chứa ứng viên `(2,3)` và `(10,2)` theo cách đánh số đỉnh của đề.

Lấy `(2,3)`, ta phát hiện:

```text
Đỉnh 2 có khoảng cách mới 5.
Đỉnh 4 có khoảng cách mới 22.
```

Heap có thể đồng thời chứa `(5,2)` và `(10,2)`. Bản ghi 10 không tự được sửa thành 5; bản ghi 5 là một phần tử mới.

Sau khi lấy `(5,2)`, cải thiện đỉnh 4 thành 6, rồi từ 4 cải thiện đỉnh 5 thành 10. Khi lấy `(10,2)` cũ, kiểm tra thấy `10 != distance[2]` đang bằng 5 và bỏ qua. Tương tự, bản ghi `(22,4)` bị bỏ vì distance[4] bằng 6.

Không cần xóa giữa heap để làm đúng thuật toán.

## 12. Vì sao chỉ xử lý ứng viên nhỏ nhất là đúng?

Với trọng số không âm, khi lấy một ứng viên hợp lệ có khoảng cách nhỏ nhất, không đường đi chưa mở rộng nào có thể vòng qua một đỉnh xa hơn rồi quay về làm khoảng cách ấy nhỏ hơn.

Lập luận chuẩn là xét đỉnh đầu tiên chưa được chốt trên một đường ngắn hơn giả định. Đỉnh ngay trước nó đã được xử lý và cạnh nối đã được nới lỏng. Do trọng số phần còn lại không âm, phải tồn tại một ứng viên chưa xử lý không lớn hơn chi phí đường ngắn hơn ấy, trái với việc đỉnh hiện tại là ứng viên hợp lệ nhỏ nhất.

Vì vậy lần lấy hợp lệ của một đỉnh chốt khoảng cách ngắn nhất của nó. Các bản ghi cũ không cần duyệt cạnh lần nữa. Việc giữ nhiều bản ghi không thay đổi tập ứng viên cần thiết vì mỗi cải thiện thật đều được thêm vào heap.

### Không đánh dấu xong ngay khi push

Trong BFS cạnh cùng trọng số, lần phát hiện đầu có tính chất đặc biệt. Dijkstra không giữ tính chất ấy đối với lần push đầu tiên.

Trong ví dụ, đỉnh 2 được thêm đầu tiên với khoảng cách 10 rồi mới cải thiện thành 5. Nếu đánh dấu hoàn tất tại lần thêm 10 và cấm cải thiện sau, kết quả sai.

### Không có bảo đảm này với cạnh âm

Đặt đúng min-heap không làm Dijkstra hợp lệ trên đồ thị có trọng số âm. Một đường đi qua một đỉnh chưa lấy ra có thể dùng cạnh âm để cải thiện một đỉnh đã xử lý.

Một số cài đặt còn cập nhật lại có thể tình cờ đúng trên vài ca có cạnh âm, nhưng không còn chứng minh và độ phức tạp của Dijkstra đang trình bày. Phải chọn thuật toán theo điều kiện trọng số thật.

Nếu chỉ cần một đích t, có thể dừng khi lấy ra bản ghi hợp lệ của t sau khi kiểm tra cũ. Không dừng ngay lần đầu thấy một cạnh dẫn đến t hoặc ngay lần đầu push t.

## 13. Thời gian, bộ nhớ và kiểu số của Dijkstra có bản ghi cũ

Với cạnh không âm và cập nhật nghiêm ngặt:

- Mỗi đỉnh được mở rộng bằng một bản ghi hợp lệ nhiều nhất một lần.
- Mỗi cạnh đi ra từ một đỉnh được mở rộng được xét một lần.
- Mỗi cải thiện tạo một bản ghi, nên tổng số push không vượt m + 1, gồm nguồn.
- Mỗi bản ghi được pop nhiều nhất một lần, dù sau đó chỉ bị bỏ qua.

Một cận đầy đủ cho chương trình là:

```text
Thời gian: O(n + m + (m + 1)log(m + 2)).
Bộ nhớ:    O(n + m).
```

Heap có thể có O(m + 1) bản ghi, không chỉ O(n), vì một đỉnh có nhiều bản ghi khoảng cách. Không ghi bộ nhớ heap bằng số đỉnh nếu dùng chính kỹ thuật thêm mới này.

Các mô tả Dijkstra với thao tác decrease-key thật có cách đếm kích thước heap khác. Khi phân tích, gắn độ phức tạp với phiên bản được cài, đặc biệt khi đồ thị cho phép cạnh song song.

Một đường đi ngắn nhất hữu hạn có thể chọn không lặp đỉnh khi trọng số không âm, nên giá trị khoảng cách không vượt `(n - 1)*10^9`, nhỏ hơn `2*10^14` với đề mẫu. Các ứng viên được tính từ khoảng cách đã chốt cộng một cạnh cũng nằm an toàn trong long long.

INF được chọn lớn hơn các đáp án hợp lệ và không được dùng như một đỉnh nguồn để cộng bừa. Mã chỉ push những khoảng cách hữu hạn thực sự phát hiện, nên không thực hiện `INF + weight` trong vòng duyệt.

Cận kiểu số phải được tính lại nếu thay miền trọng số hoặc quy tắc chi phí. Lấy một hằng INF vừa đủ cho int rồi lưu vào long long không tự làm hằng ấy đủ lớn.

## 14. Hủy hoặc đổi ưu tiên công việc bằng phiên bản

Với một hệ thống cho đổi mức ưu tiên hoặc hủy công việc, có thể mở rộng kỹ thuật bản ghi cũ. Giữ bảng trạng thái thật theo id:

```text
active[id]: công việc còn chờ không?
version[id]: số phiên bản hiện tại.
```

Mỗi bản ghi trong heap giữ bản chụp bất biến:

```text
(priority, thông tin xử lý hòa, id, version lúc thêm).
```

Khi cập nhật ưu tiên, tăng version và thêm bản ghi mới. Khi hủy, đặt active về false, có thể tăng version để làm rõ bản cũ hết hiệu lực.

Trước TOP hoặc RUN, dọn các bản ghi trên đỉnh nếu:

```text
Công việc không còn active.
Hoặc version của bản ghi khác version hiện tại của id.
```

Dọn đến khi heap rỗng hoặc top là một bản ghi còn hiệu lực. Sau RUN, công việc ấy phải được đánh dấu không còn chờ, không chỉ pop một bản ghi rồi để các bản cũ có thể chạy lại.

### Vì sao cần version thay vì chỉ so giá trị ưu tiên?

Một công việc có thể đổi ưu tiên từ 5 sang 2 rồi lại về 5. Nếu chỉ so `record.priority == currentPriority[id]`, bản ghi đầu với 5 có thể trông như hợp lệ trở lại dù nó thuộc một lần thêm cũ, một quy tắc thời điểm hòa cũ hoặc một vòng đời đã kết thúc.

Version phân biệt các lần cập nhật ngay cả khi giá trị số quay lại như trước. Nếu cho phép dùng lại id sau khi hoàn thành, cần quản lý version tiếp tục thay đổi hoặc một mã vòng đời riêng, không đặt lại về giá trị làm bản cũ trùng hiệu lực.

Quy tắc hòa sau cập nhật cũng phải theo đề: giữ thời điểm đến ban đầu hay coi lần cập nhật là đến mới? Bản ghi phải lưu đúng khóa đó; version chỉ xác định tính hiện hành, không tự quyết định thứ tự hòa.

### Size của heap không còn là số công việc thật

Với lazy deletion, heap.size() đếm cả bản ghi cũ chưa dọn. Nếu đề hỏi số công việc đang chờ, cần duy trì số active riêng và cập nhật nó theo ADD, hủy, RUN đúng ngữ nghĩa.

Một thao tác có thể dọn rất nhiều bản ghi cũ. Nếu tổng cộng tạo U bản ghi và mỗi bản ghi được push, pop tối đa một lần, tổng công việc heap theo O(U log(U + 1)), nhưng không bảo đảm từng thao tác đều chỉ dọn một bản ghi.

Bộ nhớ có thể theo U, không theo số active tại thời điểm hiện tại. Nếu hệ thống có rất nhiều cập nhật nhưng ít công việc hoạt động, cần cân nhắc xây lại heap từ trạng thái hiện tại theo một kế hoạch có phân tích, hoặc dùng cấu trúc hỗ trợ cập nhật, xóa thật.

## 15. Giữ K giá trị lớn nhất bằng một min-heap nhỏ

Một ứng dụng khác là chọn K phần tử lớn nhất trong luồng dữ liệu. Ta không cần giữ mọi phần tử nếu chỉ cần tập K giá trị hoặc tổng của chúng.

Dùng **min-heap** chứa tối đa K giá trị đang được giữ. Top là phần tử yếu nhất trong nhóm K lớn nhất hiện tại, nên là ứng viên cần loại khi xuất hiện giá trị tốt hơn.

Quy trình:

```text
Nếu heap chưa đủ K phần tử: thêm x.
Nếu đã đủ và x > top: bỏ top rồi thêm x.
Nếu x ≤ top: không cần đổi nhóm giá trị tốt nhất.
```

Dùng max-heap cho công việc này sẽ đặt phần tử tốt nhất của nhóm lên top, trong khi ta cần nhanh chóng tìm phần tử yếu nhất để thay.

### Hàm C++17 tính tổng đúng K phần tử lớn nhất

Tiền điều kiện của hàm dưới đây là `0 ≤ k ≤ values.size()`, số phần tử không vượt 200000 và độ lớn từng giá trị không vượt `10^9`.

```cpp
#include <functional>
#include <queue>
#include <vector>

long long sumLargestK(const std::vector<long long>& values, int k) {
    if (k == 0) {
        return 0;
    }

    std::priority_queue<long long,
                        std::vector<long long>,
                        std::greater<long long>> selected;
    long long sum = 0;

    for (long long x : values) {
        if (selected.size() < static_cast<std::size_t>(k)) {
            selected.push(x);
            sum += x;
        } else if (x > selected.top()) {
            sum -= selected.top();
            selected.pop();
            selected.push(x);
            sum += x;
        }
    }

    return sum;
}
```

Ví dụ values bằng `[7, 1, 9, 4, 9]`, K bằng 3 thì giữ các giá trị `7, 9, 9`, tổng 25. Hai số 9 ở hai vị trí khác nhau vẫn là hai phần tử, không gộp thành một.

Nếu yêu cầu **đúng K**, các số âm vẫn có thể phải được chọn. Với values bằng `[-8, -2, -5]`, K bằng 2, tổng tốt nhất là -7. Không bỏ hết số âm rồi trả 0, vì đó là đáp án của một yêu cầu khác cho phép chọn ít hơn K.

Sau mỗi tiền tố, heap chứa min(K, số phần tử đã đọc) giá trị lớn nhất của tiền tố, tính cả số lần xuất hiện. Khi đã đủ K, mọi x không lớn hơn top không làm nhóm tốt hơn; x lớn hơn top thay phần tử yếu nhất và giữ bất biến.

Thời gian theo N phần tử là O(N log(K + 1)), bộ nhớ phụ O(K), ngoài dữ liệu đầu vào hàm đã nhận. Muốn xuất nhóm theo thứ tự lớn xuống nhỏ, cần lấy ra rồi đảo hoặc sắp riêng; heap không giữ một dãy đã sắp để in trực tiếp.

Nếu cần chọn đúng các chỉ số theo một quy tắc hòa, phải lưu thêm chỉ số và định nghĩa ứng viên yếu nhất theo toàn bộ quy tắc, không chỉ theo giá trị.

## 16. Những bài khác có cùng mẫu lấy cực trị

### Trộn nhiều dãy đã sắp

Mỗi dãy cung cấp phần tử nhỏ nhất chưa lấy của nó. Min-heap giữ bản ghi `(giá trị, mã dãy, vị trí)` của những ứng viên đó.

Lấy phần tử nhỏ nhất toàn cục, xuất nó rồi thêm phần tử tiếp theo từ chính dãy vừa lấy. Vì mỗi dãy tăng, những phần tử sâu hơn chưa thể nhỏ hơn đầu chưa lấy của dãy ấy.

Với tổng N phần tử trong K dãy, heap chứa tối đa K ứng viên, thời gian thường O(N log(K + 1)), cộng việc khởi tạo các dãy. Không cần thêm toàn bộ N phần tử vào heap ngay từ đầu.

### Mô phỏng sự kiện theo thời điểm

Một sự kiện mới có thể tạo sự kiện khác. Min-heap theo thời gian giúp lấy sự kiện sớm nhất chưa xử lý. Nếu nhiều sự kiện cùng thời điểm, đề có thể yêu cầu loại sự kiện nào xử lý trước, hoặc xử lý cả nhóm đồng thời.

Chỉ so thời gian mà bỏ quy tắc hòa có thể làm sai mô phỏng, dù các thời điểm lấy ra vẫn không giảm. Nếu sự kiện bị hủy, việc kiểm tra hiệu lực cần được gắn với mô hình bản ghi cũ hoặc một cách xóa thích hợp.

### Thuật toán tham lam

Nhiều lời giải tham lam dùng heap để nhanh chóng lấy lựa chọn tốt nhất theo một khóa. Heap chỉ bảo đảm chọn đúng cực trị của khóa, không chứng minh lựa chọn đó tối ưu cho bài toán.

Ví dụ một lời giải lập lịch cần có lập luận trao đổi, cấu trúc ràng buộc hoặc bất biến riêng. Việc “luôn lấy nhỏ nhất bằng heap” không tự là một chứng minh tham lam.

## 17. Khi nào nên dùng cấu trúc khác?

| Nhu cầu | Hướng xem xét |
|---|---|
| Mọi phần tử có sẵn, chỉ cần xuất toàn bộ theo thứ tự | Sắp xếp một lần thường đơn giản |
| Chỉ thêm ở cuối và lấy theo thứ tự đến | Queue FIFO |
| Chỉ cần lấy phần tử mới thêm gần nhất | Stack |
| Cần tìm, xóa khóa tùy ý và duyệt có thứ tự | Set, multiset hoặc cấu trúc có chỉ mục phù hợp |
| Cần cập nhật ưu tiên thật qua vị trí phần tử | Indexed heap hoặc một cấu trúc hỗ trợ thao tác ấy |
| Cần phần tử thứ k liên tục | Cần thêm cơ chế thống kê thứ tự, không có sẵn trong priority_queue |
| Cần truy vấn tốt nhất trên một khoảng tọa độ | Xem cấu trúc truy vấn đoạn theo mô hình nguồn |

Std::priority_queue không cung cấp iterator để duyệt trực tiếp theo thứ tự ưu tiên và không có hàm erase một phần tử tùy ý qua giao diện chuẩn của nó.

Có thể sao chép heap rồi pop lần lượt để quan sát thứ tự mà không phá heap gốc, nhưng công việc và bộ nhớ sao chép vẫn có chi phí. Không thực hiện việc này sau mỗi thao tác trong một lời giải dữ liệu lớn chỉ để lấy một vài thông tin mà mô hình chưa chọn cấu trúc phù hợp.

Indexed heap có thể lưu thêm vị trí của mỗi id trong mảng heap. Khi đổi khóa, sửa vị trí theo hướng cần thiết và cập nhật bảng vị trí ở mọi lần hoán đổi. Nó hỗ trợ khả năng khác với cách thêm bản ghi cũ, nhưng cũng có thêm bất biến cài đặt phải giữ.

## 18. Tính bộ nhớ và tránh sao chép dữ liệu lớn

Bộ nhớ phần tử của heap theo số bản ghi lớn nhất cùng tồn tại. Cần xác định “bản ghi” trong từng bài:

```text
Công việc không có cập nhật: số công việc đang chờ.
Dijkstra lazy: nhiều cặp ứng viên cho cùng một đỉnh.
Top K: tối đa K giá trị đang được giữ.
Trộn dãy: tối đa một đầu dãy cho mỗi dãy chưa hết.
```

Bộ nhớ thực còn có dung lượng vector nền đã cấp và các phần quản lý khác. Không suy ra số đo sử dụng bộ nhớ toàn chương trình chỉ từ heap.size() nhân sizeof(Entry).

Một bản ghi nên giữ những dữ liệu cần để ưu tiên và xác định công việc. Trong Dijkstra, giữ khoảng cách và mã đỉnh là đủ; nếu cần đường đi, lưu parent riêng khi có cải thiện. Sao chép cả đường từ nguồn vào từng bản ghi heap làm tăng đáng kể bộ nhớ và chi phí di chuyển.

Comparator cũng nên có chi phí phù hợp. So các số nguyên nhỏ là O(1), nhưng so chuỗi dài có thể phụ thuộc số ký tự chung. Thao tác heap tốn logarithm số lần so sánh không có nghĩa tổng thời gian là logarithm nếu mỗi so sánh đắt.

Khi có nhiều test case, tạo heap mới hoặc xóa theo cách đúng, đồng thời đặt lại các bảng distance, version, active đi kèm. Một heap rỗng nhưng bảng trạng thái còn dữ liệu test trước vẫn có thể làm sai lần giải tiếp.

## 19. Các ca kiểm thử theo loại lỗi

### Max-heap, min-heap và comparator

- Thêm các số phân biệt `8, 2, 5`, lấy hết: max-heap phải cho `8, 5, 2`, min-heap cho `2, 5, 8`.
- Chỉ có một phần tử rồi lấy ra, kiểm tra empty trước lần top tiếp theo.
- Giá trị âm, 0 và dương: kiểm tra chiều so sánh, không chỉ thử số dương.
- Nhiều phần tử bằng nhau: số lần pop phải đúng số lần push.
- Các công việc cùng priority nhưng thứ tự id ngược với thứ tự đến: kiểm tra khóa hòa có đúng đề.
- TOP nhiều lần: không làm giảm size.
- Q bằng 0 hoặc RUN trên rỗng: không gọi top trước empty.

Đối với mô phỏng, có thể dùng một vector tham chiếu trên dữ liệu nhỏ. Mỗi RUN quét tất cả công việc đang chờ để chọn phần tử tốt nhất theo đúng quy tắc rồi xóa nó. Bản tham chiếu chậm nhưng rõ ràng, giúp đối chiếu comparator của heap.

### Dijkstra

| Trường hợp | Tính chất cần kiểm tra |
|---|---|
| Một đỉnh, không cạnh | Khoảng cách nguồn bằng 0 |
| Nhiều đỉnh không nối | Đỉnh không đến được in -1 |
| Có đường trực tiếp đắt, đường qua trung gian rẻ | Cho phép cải thiện sau push đầu |
| Cạnh trọng số 0 hoặc chu trình toàn trọng số 0 | Cập nhật nghiêm ngặt, không tạo vô hạn bản ghi hòa |
| Cạnh song song có trọng số khác nhau | Giữ khoảng cách tốt nhất và bỏ bản ghi cũ |
| Self-loop không âm | Không làm khoảng cách nguồn hoặc đỉnh giảm sai |
| Đường dài với trọng số gần `10^9` | Tổng dùng long long và INF đủ lớn |
| Chỉ có cạnh theo một chiều | Không tự thêm chiều ngược |

Một ca đặc biệt để kiểm tra bản ghi cũ:

```text
3 3 1
1 2 10
1 3 1
3 2 1
```

Đáp án là `0 2 1`. Bản ghi đỉnh 2 với khoảng cách 10 phải bị bỏ, không được ghi đè distance đã là 2.

Với đồ thị nhỏ, có thể so Dijkstra với một lời giải độc lập như duyệt ma trận tìm đỉnh gần nhất hoặc Floyd-Warshall trong đúng điều kiện trọng số và kiểu số. So mọi đỉnh, không chỉ một đích tình cờ không bị ảnh hưởng.

### Cập nhật có version và top K

- Đổi ưu tiên một id từ 5 sang 2 rồi về 5: chỉ bản mới nhất được chạy.
- Hủy một công việc đang ở top rồi TOP: phải dọn nó trước khi trả kết quả.
- Hủy id rồi dùng lại nếu đề cho phép: version không được làm bản cũ sống lại.
- SIZE phải đếm công việc thật, không đếm bản ghi cũ.
- Top K với K bằng 0, 1, N; giá trị trùng; toàn số âm; một giá trị rất tốt xuất hiện cuối.

Với top K trên dữ liệu nhỏ, sắp xếp vector rồi cộng K phần tử lớn nhất để đối chiếu. Khi sinh ngẫu nhiên, lưu đầu vào và hạt giống nếu có để tái hiện sai khác.

Các hướng kiểm thử trong bài là hướng dẫn cho người học; tài liệu không đưa ra kết quả chạy mã hoặc tuyên bố đã được chấp nhận trên hệ thống chấm cụ thể.

## 20. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Câu hỏi nên kiểm tra |
|---|---|
| Luôn lấy phần tử ngược mong muốn | Mặc định đang là max-heap hay min-heap? Comparator có bị đảo không? |
| Sai khi khóa chính bằng nhau | Có thiếu khóa hòa hoặc mặc định heap ổn định theo thứ tự đến không? |
| Runtime Error ở ca rỗng | Có gọi top, pop hoặc giữ tham chiếu sau pop không? |
| Sai sau khi đổi ưu tiên | Có sửa khóa ngoài heap mà không tái lập cấu trúc hoặc thiếu kiểm tra version không? |
| Dijkstra giữ đường đắt đầu tiên | Có đánh dấu hoàn tất khi push thay vì khi lấy ứng viên hợp lệ nhỏ nhất không? |
| Dijkstra chậm trên đồ thị nhiều cải thiện | Có mở rộng cả các bản ghi cũ không? |
| SIZE lớn hơn số công việc thật | Có đếm cả bản ghi lazy đã hết hiệu lực không? |
| Top K cho tổng quá nhỏ | Có loại phần tử lớn nhất thay vì nhỏ nhất trong nhóm đang giữ không? |
| Sai khi tổng lớn | Kiểu của khoảng cách, tổng và phép cộng trung gian có đủ rộng không? |
| Time Limit Exceeded | Có sắp xếp lại sau mỗi lần thêm, sao chép heap hoặc so dữ liệu quá lớn không? |
| Memory Limit Exceeded | Có tích lũy quá nhiều bản ghi cũ hoặc lưu cả phương án trong mỗi bản ghi không? |

Để tìm lỗi thứ tự, trước hết dùng ba phần tử có khóa chính và khóa phụ phân biệt rõ. Để tìm lỗi lazy, ghi từng lần push với version hoặc khoảng cách bản chụp, rồi kiểm tra bản nào được coi là hiện hành tại thời điểm pop.

Heap có thể trả đúng cực trị của comparator nhưng lời giải vẫn sai vì comparator không khớp đề hoặc ứng viên trong heap không còn hợp lệ. Cần kiểm tra cả thứ tự và tập phần tử được phép tham gia.

## 21. Bài tập tự luyện

### Bài 1: heap có phải dãy đã sắp không?

Mảng `[9, 7, 8, 1, 3, 2]` là max-heap.

- Viết vị trí con của hai nút đầu.
- Giải thích vì sao `7 < 8` không vi phạm heap.
- Sau khi xóa 9 và sửa heap theo cách trong bài, top mới là gì?

### Bài 2: comparator có hai mức

Các công việc `(id, priority, arrival)` là:

```text
(10, 3, 0)
(2, 1, 1)
(1, 1, 2)
```

Theo đề mô phỏng, viết thứ tự RUN nếu không thêm công việc nào nữa. Nếu thay arrival bằng id làm khóa hòa, hai phần tử nào đổi thứ tự?

### Bài 3: bản ghi cũ

Đỉnh v lần lượt có khoảng cách tốt nhất 20, rồi 8, rồi 5. Cả ba bản ghi còn trong heap.

- Bản ghi nào được phép mở rộng cạnh khi distance[v] hiện tại bằng 5?
- Tại sao không cần tìm và xóa ngay bản 20 khi thêm bản 8?
- Số phần tử trong heap có còn bị chặn bởi số đỉnh không?

### Bài 4: chọn hướng heap cho top K

Dữ liệu `[4, 9, 2, 7, 10]`, K bằng 3. Theo dõi min-heap của các giá trị được giữ và tổng sau mỗi phần tử. Giải thích vì sao top cần là phần tử nhỏ nhất trong nhóm giữ lại.

### Bài 5: cập nhật ngoài comparator

Một heap chỉ lưu id; comparator đọc bảng currentPriority[id]. Sau khi sửa bảng, chương trình không pop, push hay xây lại heap.

Vì sao top có thể sai? Đề xuất cách lưu bản chụp và kiểm tra version để giữ thứ tự ổn định của từng bản ghi.

### Gợi ý tự đối chiếu

**Bài 1.** Nút chỉ số 0 có hai con 1 và 2; nút chỉ số 1 có hai con 3 và 4. Heap chỉ so cha với con, không yêu cầu hai anh em có thứ tự. Sau khi xóa 9, top là 8.

**Bài 2.** Thứ tự là id `2, 1, 10`. Nếu ưu tiên id nhỏ hơn khi hòa priority, hai id 1 và 2 đổi thứ tự, khác yêu cầu đến trước ra trước.

**Bài 3.** Chỉ bản 5 khớp distance hiện tại. Bản cũ có thể giữ tạm rồi bỏ khi lấy ra, vì mọi cải thiện đã có bản ghi mới tương ứng. Heap có thể chứa nhiều bản ghi cho một đỉnh nên số phần tử không chỉ bằng số đỉnh.

**Bài 4.** Nhóm giá trị sau từng bước là `{4}`, `{4,9}`, `{2,4,9}`, `{4,7,9}`, `{7,9,10}`; tổng lần lượt `4, 13, 15, 20, 26`. Top là ứng viên yếu nhất để thay khi có giá trị tốt hơn.

**Bài 5.** Các vị trí trong heap được sắp theo khóa cũ; sửa bảng không tự sửa quan hệ cha con. Giữ bản ghi có khóa bất biến và version, thêm bản mới khi đổi ưu tiên, rồi bỏ những bản không còn khớp version lúc cần lấy top.

Heap và priority queue giải quyết hiệu quả việc lấy một cực trị trong một tập thay đổi. Để dùng đúng, cần xác định toàn bộ thứ tự ưu tiên, giữ khóa của từng bản ghi nhất quán và xử lý phần tử đã hết hiệu lực. Khi gắn các điều đó với bất biến của thuật toán, ta mới có cơ sở cho cả tính đúng, thời gian và bộ nhớ.