# Sử dụng stack, queue và deque theo thứ tự xử lý

Khi một thuật toán giữ những công việc chưa xử lý, câu hỏi đầu tiên là: công việc nào cần được lấy ra tiếp theo? Nếu phải giải quyết việc mới nhất trước, ta dùng stack. Nếu phải xử lý theo thứ tự đến, ta dùng queue. Nếu có lý do thêm hoặc lấy ở cả hai đầu, deque cho phép thể hiện quy tắc đó trực tiếp.

Ba cấu trúc đều có thể chứa cùng một kiểu phần tử, nhưng chúng tạo thứ tự xử lý khác nhau. Thay queue bằng stack trong một vòng duyệt không chỉ đổi một chi tiết cài đặt; nó có thể làm mất tính chất mà thuật toán dựa vào.

Bài học trình bày các thao tác C++17, ba bài mẫu có mã hoàn chỉnh, cách phân tích thời gian và những ca kiểm thử dễ làm lộ lỗi về thứ tự hoặc cấu trúc rỗng.

## 1. So sánh bằng cùng một dãy thao tác

Giả sử lần lượt thêm A, B, C rồi lấy hết phần tử.

| Cấu trúc và quy tắc dùng | Thứ tự lấy ra | Ý nghĩa |
|---|---|---|
| Stack: thêm và lấy cùng một đầu | C, B, A | Vào sau ra trước, LIFO |
| Queue: thêm ở cuối, lấy ở đầu | A, B, C | Vào trước ra trước, FIFO |
| Deque: cho phép cả hai đầu | Do thuật toán quy định | Phải nêu rõ từng thao tác dùng đầu nào |

Với deque, nếu luôn push_back rồi pop_front thì ta đang dùng nó như queue. Nếu luôn push_back rồi pop_back thì đang dùng nó như stack.

Tên cấu trúc không tự quyết định thuật toán. Thuật toán cần một quy tắc thứ tự, và các thao tác trên cấu trúc phải thực hiện đúng quy tắc đó.

### Chọn từ điều kiện của bài

| Điều cần giữ | Cấu trúc thường phù hợp |
|---|---|
| Xử lý phần đang mở gần nhất, hoàn tác bước mới nhất | Stack |
| Xử lý công việc đến trước hoặc duyệt theo từng lớp | Queue |
| Chèn ưu tiên ở đầu hoặc thêm thông thường ở cuối | Deque, khi có chứng minh cho quy tắc ấy |
| Luôn lấy phần tử nhỏ nhất hoặc lớn nhất theo khóa | Cần cấu trúc theo ưu tiên, không phải FIFO thông thường |
| Truy cập tùy ý nhiều chỉ số hoặc chỉnh sửa giữa dãy | Cần xét cấu trúc theo toàn bộ thao tác, không chỉ theo tên stack hay queue |

## 2. Giao diện C++17 và phép lấy phần tử

### Stack

```cpp
#include <stack>

std::stack<int> st;
st.push(10);
st.push(20);

if (!st.empty()) {
    int value = st.top();  // Đọc 20.
    st.pop();             // Xóa 20.
}
```

Theo [cppreference: std::stack](https://en.cppreference.com/cpp/container/stack), stack là một container adaptor với giao diện LIFO; cấu trúc nền mặc định là std::deque. Các thao tác thông dụng là push, top, pop, empty, size.

### Queue

```cpp
#include <queue>

std::queue<int> q;
q.push(10);
q.push(20);

if (!q.empty()) {
    int value = q.front();  // Đọc 10.
    q.pop();               // Xóa 10.
}
```

Theo [cppreference: std::queue](https://en.cppreference.com/cpp/container/queue), queue là adaptor FIFO, thêm ở cuối và xóa ở đầu; cấu trúc nền mặc định cũng là std::deque. Có front để xem phần tử đầu và back để xem phần tử cuối.

### Deque

```cpp
#include <deque>

std::deque<int> dq;
dq.push_back(10);
dq.push_front(5);
dq.push_back(20);

// Từ đầu đến cuối: 5, 10, 20.
int first = dq.front();
int last = dq.back();
dq.pop_front();
dq.pop_back();
// Còn lại 10.
```

Deque có tên viết từ double-ended queue, nghĩa là hàng đợi hai đầu. Cần phân biệt kiểu dữ liệu deque với một hàng đợi thông thường chỉ thêm cuối, lấy đầu.

### Pop không trả lại phần tử

Trong các giao diện C++ trên, pop, pop_front và pop_back xóa phần tử nhưng không trả về giá trị ấy. Muốn dùng giá trị, đọc trước rồi xóa:

```cpp
int value = q.front();
q.pop();
```

Không viết `int value = q.pop();`.

Các thao tác đọc top, front, back và lấy bỏ phần tử chỉ được thực hiện khi cấu trúc không rỗng. Nếu đề cho phép thao tác trên cấu trúc rỗng, chương trình phải kiểm tra rồi xử lý theo quy định đầu ra; cấu trúc không tự trả một giá trị đặc biệt.

## 3. Stack: phần mới nhất cần được giải quyết trước

Stack có một đầu hoạt động, gọi là đỉnh. Sau khi push một phần tử mới, nó che những phần tử cũ cho đến khi được pop.

Mẫu xử lý:

```text
Nhận một yêu cầu mới chưa giải quyết: push.
Yêu cầu hiện tại kết thúc hoặc được ghép: đọc top rồi pop.
```

Stack phù hợp khi các yêu cầu lồng nhau. Ví dụ, một dấu ngoặc mở mới phải được đóng trước dấu ngoặc mở bao ngoài nó.

Với chuỗi:

```text
([{}])
```

thứ tự ngoặc mở là `(`, `[`, `{`, còn thứ tự phải đóng là `}`, `]`, `)`. Cặp mở sau cùng được giải quyết đầu tiên, đúng LIFO.

Chỉ đếm số dấu mở và đóng không giữ được thông tin thứ tự và loại ngoặc. Chuỗi `([)]` có số lượng mỗi loại cân bằng nhưng vẫn sai do các cặp giao nhau.

## 4. Bài toán stack: kiểm tra chuỗi ngoặc

### Đề bài

Cho một dòng chỉ gồm sáu ký tự `(`, `)`, `[`, `]`, `{`, `}`. Kiểm tra chuỗi ngoặc có hợp lệ hay không:

- Mỗi dấu đóng phải ghép với dấu mở cùng loại.
- Các cặp phải lồng đúng thứ tự.
- Không có dấu mở hoặc đóng dư.

Chuỗi rỗng được coi là hợp lệ.

Độ dài từ 0 đến 200000. Đầu vào là đúng một dòng, không có số độ dài đứng trước. In YES nếu hợp lệ, ngược lại in NO.

Ví dụ:

```text
Input
([]{})

Output
YES
```

Ví dụ không hợp lệ:

```text
Input
([)]

Output
NO
```

### Bất biến

Sau khi xử lý một tiền tố chưa có lỗi, stack chứa đúng các ngoặc mở chưa được ghép, theo thứ tự xuất hiện từ đáy đến đỉnh. Ngoặc trên đỉnh là ngoặc gần nhất cần được đóng.

Khi đọc dấu mở, thêm nó lên đỉnh. Khi đọc dấu đóng:

1. Nếu stack rỗng, không có ngoặc mở để ghép: sai.
2. Nếu top không cùng loại với dấu đóng, sai thứ tự hoặc sai loại.
3. Nếu khớp, pop một ngoặc mở.

Sau khi đọc hết, stack phải rỗng. Chỉ không gặp lỗi giữa chừng chưa đủ: chuỗi `((` không có dấu đóng sai nhưng còn hai dấu mở chưa được xử lý.

### Theo dõi một chuỗi đúng

Stack được viết từ đáy sang đỉnh:

| Ký tự vừa đọc | Stack sau xử lý |
|---|---|
| `(` | `(` |
| `[` | `([` |
| `]` | `(` |
| `{` | `({` |
| `}` | `(` |
| `)` | Rỗng |

Với `([)]`, khi gặp `)` thì đỉnh là `[`, nên phải báo sai ngay. Không tìm sâu trong stack để xóa dấu `(` ở phía dưới; thao tác ấy sẽ chấp nhận những cặp giao nhau trái yêu cầu.

### Chương trình C++17

```cpp
#include <iostream>
#include <stack>
#include <string>

bool matches(char opening, char closing) {
    return (opening == '(' && closing == ')') ||
           (opening == '[' && closing == ']') ||
           (opening == '{' && closing == '}');
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    std::string text;
    std::getline(std::cin, text);

    std::stack<char> openings;
    bool valid = true;

    for (char ch : text) {
        if (ch == '(' || ch == '[' || ch == '{') {
            openings.push(ch);
        } else {
            if (openings.empty() || !matches(openings.top(), ch)) {
                valid = false;
                break;
            }
            openings.pop();
        }
    }

    if (!openings.empty()) {
        valid = false;
    }

    std::cout << (valid ? "YES" : "NO") << '\n';
    return 0;
}
```

Dữ liệu được bảo đảm chỉ gồm các dấu ngoặc, nên nhánh else chỉ nhận dấu đóng. Nếu đề cho cả ký tự văn bản, phải quy định bỏ qua hay xử lý các ký tự khác theo đề, không dùng nguyên giả thiết này.

getline đọc được dòng rỗng. Dùng `std::cin >> text` không đọc được một chuỗi rỗng biểu diễn bằng dòng trắng theo cách này.

Biểu thức kiểm tra dùng toán tử OR ngắn mạch: nếu stack rỗng, phần gọi top phía sau không được đánh giá. Đổi vị trí thành gọi top trước kiểm tra empty có thể đọc cấu trúc rỗng.

### Chứng minh và độ phức tạp

Ban đầu stack rỗng, đúng với chưa có ngoặc mở nào. Gặp ngoặc mở, push giữ đúng danh sách các yêu cầu còn thiếu dấu đóng. Gặp ngoặc đóng, dấu mở gần nhất bắt buộc phải là top; ghép đúng rồi pop giữ bất biến, còn rỗng hoặc sai loại chứng minh tiền tố đã không thể hợp lệ.

Khi kết thúc, không có lỗi và không còn ngoặc mở tương đương mọi cặp đã ghép đúng thứ tự. Thuật toán trả đúng kết quả.

Mỗi ký tự được xét tối đa một lần; mỗi ngoặc mở được push một lần và pop tối đa một lần. Thời gian O(L), bộ nhớ phụ của stack O(L) trong trường hợp toàn dấu mở. Chuỗi đầu vào cũng chiếm O(L) bộ nhớ.

## 5. Queue: giữ thứ tự đến trước xử lý trước

Queue có đầu để lấy và cuối để thêm. Một phần tử mới đứng sau mọi phần tử còn chờ trước nó.

Ví dụ:

```text
push A: [A]
push B: [A, B]
pop: lấy A, còn [B]
push C: [B, C]
pop: lấy B, còn [C]
```

FIFO có ích khi việc được phát hiện sớm hơn phải xử lý trước. Một ứng dụng quan trọng là BFS trên đồ thị không trọng số: các đỉnh ở khoảng cách ít cạnh hơn được mở rộng trước các đỉnh ở khoảng cách lớn hơn.

Queue không chọn phần tử theo giá trị. Nếu lần lượt thêm 8, 2, 5, phần tử lấy ra đầu tiên là 8, không phải 2. Muốn lấy khóa nhỏ nhất phải xem cấu trúc ưu tiên và thuật toán tương ứng.

## 6. Bài toán queue: khoảng cách ít cạnh nhất bằng BFS

### Đề bài

Cho đồ thị có hướng n đỉnh, m cạnh. Mỗi cạnh được đi với một bước. Từ đỉnh bắt đầu s, tìm số cạnh ít nhất để đến từng đỉnh.

Ràng buộc:

```text
1 ≤ n ≤ 200000
0 ≤ m ≤ 400000
1 ≤ s, u, v ≤ n
```

Có thể có cạnh lặp và cạnh từ một đỉnh đến chính nó. Đầu vào:

```text
n m s
u1 v1
...
um vm
```

Mỗi dòng u v biểu diễn cạnh một chiều từ u đến v. In n số, số thứ v là khoảng cách từ s đến v; nếu không đến được thì in -1. Khoảng cách từ s đến chính nó bằng 0.

Ví dụ:

```text
Input
6 5 1
1 2
1 3
2 4
3 4
4 5

Output
0 1 1 2 3 -1
```

Có hai đường dài hai cạnh từ 1 đến 4, nhưng chỉ cần lưu khoảng cách nhỏ nhất bằng 2. Đỉnh 6 không đến được.

### Khi nào đánh dấu đã phát hiện?

Dùng `distance[v] = -1` khi chưa phát hiện v. Khi một đỉnh u lấy ra từ queue có cạnh đến v chưa phát hiện:

```text
distance[v] = distance[u] + 1.
push v vào queue.
```

Đánh dấu ngay lúc đưa vào queue, không chờ đến khi lấy ra. Trong ví dụ, đỉnh 4 có thể được thấy từ cả 2 và 3. Sau lần đầu đưa 4 vào hàng, lần thấy sau biết nó đã được phát hiện và không đưa thêm.

Cách này bảo đảm mỗi đỉnh được thêm vào queue nhiều nhất một lần và được mở rộng nhiều nhất một lần.

### Chương trình C++17

```cpp
#include <iostream>
#include <queue>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, m, start;
    std::cin >> n >> m >> start;
    --start;

    std::vector<std::vector<int>> graph(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        std::cin >> u >> v;
        --u;
        --v;
        graph[u].push_back(v);
    }

    std::vector<int> distance(n, -1);
    std::queue<int> pending;

    distance[start] = 0;
    pending.push(start);

    while (!pending.empty()) {
        int u = pending.front();
        pending.pop();

        for (int v : graph[u]) {
            if (distance[v] == -1) {
                distance[v] = distance[u] + 1;
                pending.push(v);
            }
        }
    }

    for (int v = 0; v < n; ++v) {
        if (v > 0) {
            std::cout << ' ';
        }
        std::cout << distance[v];
    }
    std::cout << '\n';
    return 0;
}
```

Đề dùng số đỉnh từ 1, mã đổi về 0 ngay sau khi đọc. Cần đổi cả s lẫn các đầu cạnh, rồi xuất theo thứ tự chỉ số đã thống nhất.

Đồ thị có hướng nên chỉ thêm v vào graph[u]. Nếu đề là đồ thị vô hướng, mỗi cạnh cần thêm cả hai chiều; không tự thêm chiều ngược cho đề mẫu này.

### Vì sao FIFO cho khoảng cách đúng?

Đỉnh đầu có khoảng cách 0. Khi xử lý một đỉnh ở lớp d, các đỉnh mới được tìm thấy có đường đi dài d + 1. Chúng được thêm sau các đỉnh đang chờ của lớp hiện tại và trước những lớp xa hơn được tạo về sau.

Do vậy queue mở rộng theo thứ tự khoảng cách không giảm. Nếu có một đường ngắn hơn đến v, đỉnh ngay trước v trên đường ấy thuộc lớp nhỏ hơn và đã được xử lý trước lần phát hiện v. Khi ấy v đã phải được phát hiện sớm hơn, trái giả thiết. Lần phát hiện đầu trong BFS vì vậy cho khoảng cách nhỏ nhất.

Đây là tính chất dành cho các cạnh có cùng chi phí bước. Có thể tham khảo thuật toán và lập luận lớp tại [cp-algorithms: Breadth First Search](https://cp-algorithms.com/graph/breadth-first-search.html).

### Độ phức tạp

Mỗi đỉnh được đưa vào hàng tối đa một lần. Khi lấy u ra, duyệt các cạnh đi ra từ u một lần. Thời gian O(n + m), gồm khởi tạo khoảng cách và đọc dữ liệu; bộ nhớ toàn chương trình O(n + m), trong đó queue và mảng khoảng cách dùng O(n).

Đồ thị không trọng số có một đường đi ngắn nhất không lặp đỉnh, nên khoảng cách hữu hạn không vượt n - 1. Kiểu int đủ với giới hạn đã nêu.

Cạnh lặp và self-loop không tạo thêm lần enqueue vì v đã được đánh dấu ngay từ lần phát hiện đầu. Đỉnh s cũng được đánh dấu trước khi đưa vào hàng, nên cạnh quay về s không phát hiện lại nó.

## 7. Thay queue bằng stack có thể làm sai khoảng cách

Xét các cạnh:

```text
1 → 2 → 4
1 → 3 → 5 → 4
```

Có đường hai cạnh từ 1 đến 4 qua đỉnh 2. Nếu dùng stack, khi xử lý 1 lần lượt push 2 rồi 3, đỉnh 3 được lấy trước. Thuật toán có thể đi sâu qua 5 rồi phát hiện 4 với khoảng cách 3 trước khi mở rộng 2.

Nếu vẫn giữ quy tắc “đánh dấu một lần, không sửa lại khoảng cách” của BFS, đáp án đến 4 có thể bị giữ sai bằng 3.

Stack vẫn có thể dùng để duyệt theo chiều sâu hoặc kiểm tra khả năng đến được, nhưng không có tính chất xử lý lớp của FIFO. Muốn tìm đường ngắn nhất bằng một phương pháp cập nhật khác thì phải chứng minh và phân tích phương pháp đó, không giữ nguyên lập luận của BFS.

Ngược lại, queue không phù hợp để ghép ngoặc lồng nhau: dấu mở cũ nhất không phải luôn là dấu cần đóng tiếp theo.

Cách chọn cấu trúc cần bắt đầu từ bất biến của thuật toán, không từ việc các hàm push và pop có cùng tên.

## 8. Deque: điều khiển cả đầu và cuối

Deque cho bốn phép thay đổi chính:

| Thao tác | Tác động |
|---|---|
| `push_front(x)` | Thêm x trước phần tử đầu hiện tại |
| `push_back(x)` | Thêm x sau phần tử cuối hiện tại |
| `pop_front()` | Xóa phần tử đầu |
| `pop_back()` | Xóa phần tử cuối |

Có front, back, empty, size để quan sát, và có truy cập theo chỉ số hợp lệ bằng `dq[i]`.

Theo [cppreference: std::deque](https://en.cppreference.com/cpp/container/deque), deque hỗ trợ truy cập ngẫu nhiên và thêm, xóa ở hai đầu hiệu quả. Nó không lưu toàn bộ phần tử trong một vùng liên tục như vector; không lấy địa chỉ phần tử đầu rồi xem như một mảng liên tục chứa tất cả phần tử.

Với kiểu phần tử nhỏ có chi phí thao tác hằng số trong các ví dụ, các phép thêm, lấy và đọc ở hai đầu được dùng với chi phí O(1) theo mô hình của container. Chèn hoặc xóa ở giữa không có cùng bảo đảm hằng số; có thể phải dịch chuyển nhiều phần tử.

Deque không tự sắp xếp dữ liệu. Nếu chèn 10, 3, 8 ở cuối, thứ tự vẫn là 10, 3, 8. Muốn duy trì một dãy tăng, giảm hoặc một tập ứng viên đặc biệt, thuật toán phải viết những phép loại và chèn phù hợp.

## 9. Bài toán deque: mô phỏng lệnh ở hai đầu

### Đề bài

Ban đầu deque rỗng. Thực hiện Q lệnh thuộc bảy loại:

| Lệnh | Ý nghĩa và đầu ra |
|---|---|
| `PUSH_FRONT x` | Thêm x ở đầu, không in gì |
| `PUSH_BACK x` | Thêm x ở cuối, không in gì |
| `POP_FRONT` | Xóa đầu và in phần tử vừa xóa; rỗng thì in EMPTY |
| `POP_BACK` | Xóa cuối và in phần tử vừa xóa; rỗng thì in EMPTY |
| `FRONT` | In phần tử đầu, không xóa; rỗng thì in EMPTY |
| `BACK` | In phần tử cuối, không xóa; rỗng thì in EMPTY |
| `SIZE` | In số phần tử hiện tại |

Ràng buộc:

```text
0 ≤ Q ≤ 200000
-10^9 ≤ x ≤ 10^9
Mọi lệnh hợp lệ theo danh sách trên.
```

Đầu vào gồm Q rồi Q dòng lệnh. Mỗi kết quả được in trên một dòng.

Ví dụ:

```text
Input
10
PUSH_BACK 10
PUSH_BACK 20
PUSH_FRONT 5
FRONT
BACK
POP_FRONT
POP_BACK
SIZE
POP_BACK
POP_FRONT

Output
5
20
5
20
1
10
EMPTY
```

### Theo dõi trạng thái

| Lệnh | Deque từ đầu đến cuối | Giá trị in |
|---|---|---|
| PUSH_BACK 10 | `[10]` | Không có |
| PUSH_BACK 20 | `[10, 20]` | Không có |
| PUSH_FRONT 5 | `[5, 10, 20]` | Không có |
| FRONT | `[5, 10, 20]` | 5 |
| BACK | `[5, 10, 20]` | 20 |
| POP_FRONT | `[10, 20]` | 5 |
| POP_BACK | `[10]` | 20 |
| SIZE | `[10]` | 1 |
| POP_BACK | Rỗng | 10 |
| POP_FRONT | Rỗng | EMPTY |

Phân biệt lệnh đọc với lệnh xóa. FRONT không được làm giảm kích thước; POP_FRONT có làm giảm nếu đang có phần tử.

Khi chỉ có một phần tử, front và back cùng chỉ phần tử đó. Xóa ở một đầu làm cả deque trở thành rỗng.

### Chương trình C++17

```cpp
#include <deque>
#include <iostream>
#include <string>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int queryCount;
    std::cin >> queryCount;
    std::deque<long long> values;

    for (int i = 0; i < queryCount; ++i) {
        std::string command;
        std::cin >> command;

        if (command == "PUSH_FRONT") {
            long long x;
            std::cin >> x;
            values.push_front(x);
        } else if (command == "PUSH_BACK") {
            long long x;
            std::cin >> x;
            values.push_back(x);
        } else if (command == "POP_FRONT") {
            if (values.empty()) {
                std::cout << "EMPTY\n";
            } else {
                long long x = values.front();
                values.pop_front();
                std::cout << x << '\n';
            }
        } else if (command == "POP_BACK") {
            if (values.empty()) {
                std::cout << "EMPTY\n";
            } else {
                long long x = values.back();
                values.pop_back();
                std::cout << x << '\n';
            }
        } else if (command == "FRONT") {
            if (values.empty()) {
                std::cout << "EMPTY\n";
            } else {
                std::cout << values.front() << '\n';
            }
        } else if (command == "BACK") {
            if (values.empty()) {
                std::cout << "EMPTY\n";
            } else {
                std::cout << values.back() << '\n';
            }
        } else if (command == "SIZE") {
            std::cout << values.size() << '\n';
        }
    }

    return 0;
}
```

Mỗi nhánh thực hiện đúng một thao tác hoặc trả EMPTY theo đề. Có thể chứng minh bằng quy nạp theo lệnh rằng deque của chương trình trùng trạng thái mô phỏng; các nhánh đọc không thay đổi trạng thái, các nhánh thêm, xóa thay đúng đầu đã quy định.

Không dùng một giá trị số như -1 để thay EMPTY trong đề này, vì -1 là một giá trị x hợp lệ. Nếu đề khác quy định trả -1 khi rỗng, cần xuất đúng quy định đó; việc giá trị này có gây mơ hồ hay không là một phần của giao thức đề đã chọn.

Vì tên lệnh có độ dài bị chặn và mỗi lệnh có số thao tác hai đầu hằng số, thời gian xử lý O(Q). Tối đa Q phần tử có thể cùng tồn tại, nên bộ nhớ phụ O(Q) trong trường hợp mọi lệnh đều là thêm.

## 10. Đặt đúng tên hai đầu trong mã

Một cách vẽ thống nhất cho queue và deque:

```text
front → [phần tử đầu, ..., phần tử cuối] ← back
```

Với queue, phần tử mới đi vào back và phần tử được xử lý đi ra front. Với stack dùng một đầu của deque, có thể chọn back làm top, rồi chỉ push_back, back, pop_back.

Nếu tự viết các hàm bao ngoài, tên cần phản ánh đúng thao tác:

```text
pushFront phải thêm trước.
popBack phải xóa sau.
peek hoặc front chỉ xem, không xóa.
```

Nhiều lỗi mô phỏng đến từ việc gọi nhầm đầu, nhưng dãy dữ liệu bằng nhau che mất lỗi. Khi kiểm thử thứ tự, nên dùng các giá trị phân biệt như 5, 10, 20, thay vì toàn số 1.

Không cần đổi cách đọc deque từ trái sang phải chỉ vì một lệnh dùng đầu phải. Đầu front và back là những khái niệm cố định của cấu trúc trong chương trình; nếu đề có lệnh đảo chiều logic, phải mô hình hóa riêng lệnh đó.

## 11. Phân tích tổng số push và pop

Một vòng while bên trong vòng for không tự làm thuật toán thành O(n²). Cần đếm phần tử được thêm và xóa bao nhiêu lần.

Trong kiểm tra ngoặc:

- Mỗi dấu mở được push đúng một lần.
- Nó được pop tối đa một lần.
- Tổng số thao tác stack không vượt một hằng số nhân độ dài chuỗi.

Trong BFS với đánh dấu khi enqueue:

- Mỗi đỉnh được push vào queue tối đa một lần.
- Mỗi đỉnh được pop tối đa một lần.
- Mỗi cạnh của danh sách kề được kiểm tra khi mở rộng đầu cạnh của nó.

Trong một mô phỏng Q lệnh, có thể có nhiều lần cùng một giá trị xuất hiện. Chúng là các phần tử khác nhau; phân tích theo số lệnh thêm, không theo số giá trị phân biệt.

Nếu một thuật toán lấy một công việc ra rồi đưa lại vào cuối khi chưa xong, số lần enqueue có thể lớn hơn số công việc ban đầu. Khi ấy phải phân tích theo tổng số lượt thực hiện, không mượn kết luận “mỗi phần tử chỉ một lần” của BFS.

Độ phức tạp của thao tác container cũng tính đến kiểu phần tử. Copy một đối tượng chứa cả vector dài không có chi phí như copy một int. Trong bài cần hàng đợi công việc lớn, lưu chỉ số hoặc dữ liệu gọn cần thiết có thể giảm sao chép và bộ nhớ.

## 12. Vì sao xóa đầu vector liên tục có thể chậm?

Vector lưu liên tục, nhưng xóa đầu bằng:

```cpp
pending.erase(pending.begin());
```

phải dịch các phần tử phía sau để lấp khoảng trống. Nếu ban đầu có n phần tử và lần lượt xóa đầu, số lần di chuyển có thể theo:

```text
(n - 1) + (n - 2) + ... + 1 = O(n²).
```

Một chương trình dùng vector làm queue kiểu này có thể đúng trên ca nhỏ nhưng vượt thời gian khi hàng chờ dài.

Có hai hướng đơn giản:

1. Dùng std::queue hoặc std::deque khi cần xóa đầu thật sự.
2. Giữ vector và một chỉ số head, chỉ tăng head sau khi xử lý, không erase từng phần tử.

Mẫu vector có con trỏ đầu:

```cpp
std::vector<int> pending;
pending.push_back(start);

for (std::size_t head = 0; head < pending.size(); ++head) {
    int u = pending[head];
    // Nếu phát hiện công việc mới, pending.push_back(v).
}
```

Thêm cuối vector có chi phí cộng dồn hằng số cho kiểu phần tử đơn giản; nếu biết số phần tử tối đa, có thể reserve để giảm số lần cấp lại vùng nhớ.

Mẫu head giữ cả các phần tử đã xử lý trong vector cho đến khi giải phóng hoặc dọn riêng. Bộ nhớ theo tổng số phần tử đã thêm, không chỉ số phần tử đang chờ. Trong BFS mỗi đỉnh thêm một lần, tổng đó vẫn O(n). Với một luồng công việc dài có ít phần tử chờ cùng lúc nhưng tổng lượt thêm rất lớn, cần cân nhắc deque hoặc bộ đệm vòng phù hợp hơn.

Không giữ tham chiếu vào một phần tử vector rồi push_back có thể cấp lại vùng nhớ và tiếp tục dùng tham chiếu đó. Trong mẫu trên, u được sao chép ra một int trước khi thêm các phần tử mới.

## 13. Dùng vector làm stack khi cần truy cập dãy

Một stack có thể được cài bằng phần cuối vector:

```cpp
std::vector<int> st;
st.push_back(10);
st.push_back(20);

if (!st.empty()) {
    int x = st.back();
    st.pop_back();
}
```

Cách này vẫn là LIFO nếu chỉ thao tác cuối. Nó còn cho phép duyệt hoặc truy cập chỉ số khi thuật toán cần.

Std::stack cung cấp giao diện hẹp, giúp thể hiện rằng thuật toán chỉ được dùng đỉnh. Nó không cung cấp iterator hoặc toán tử chỉ số như deque và vector. Nếu cần quan sát toàn bộ dãy thường xuyên, chọn container phù hợp hoặc một mô hình khác thay vì liên tục sao chép stack chỉ để duyệt.

Vector push_back có chi phí cộng dồn O(1), có thể có một lần riêng lẻ tốn nhiều hơn khi phải mở rộng vùng nhớ. Pop_back không cần dịch toàn bộ dãy như erase đầu.

Lựa chọn giữa std::stack và vector làm stack còn phụ thuộc thao tác, cách cấp phát và dữ liệu cần truy vết. Cả hai đều không làm thay đổi lập luận vào sau ra trước của thuật toán.

## 14. Các bẫy khi duyệt một cấu trúc đang thay đổi

### Dùng size đang giảm làm giới hạn vòng for

Đoạn sau không lấy hết hàng ban đầu:

```cpp
for (std::size_t i = 0; i < q.size(); ++i) {
    q.pop();
}
```

i tăng trong khi size giảm, nên điều kiện có thể sai trước khi cấu trúc rỗng. Nếu muốn lấy đến khi hết:

```cpp
while (!q.empty()) {
    int x = q.front();
    q.pop();
    // Xử lý x.
}
```

Nếu trong lúc xử lý còn thêm việc mới, vòng while sẽ xử lý cả những việc mới theo thứ tự queue. Đó có thể là chủ đích trong BFS, nhưng không phải lúc nào cũng là yêu cầu của một đợt xử lý cố định.

### Muốn xử lý đúng một lớp hoặc một đợt

Chụp kích thước đầu đợt:

```cpp
std::size_t batchSize = q.size();
for (std::size_t i = 0; i < batchSize; ++i) {
    int x = q.front();
    q.pop();
    // Có thể thêm công việc cho đợt tiếp theo ở cuối q.
}
```

Đúng batchSize phần tử cũ được lấy; các phần tử mới thêm còn chờ sau đợt. Mẫu này hữu ích để thống kê từng lớp BFS khi queue đang chứa đúng một lớp ở đầu vòng ngoài.

### Giữ tham chiếu sau khi xóa phần tử

Sai:

```cpp
const int& value = q.front();
q.pop();
// Dùng value ở đây có thể truy cập phần tử đã bị hủy.
```

Với các ví dụ lưu số nhỏ, sao chép giá trị trước pop là cách rõ ràng. Nếu lưu kiểu lớn và muốn move, vẫn phải quản lý đúng vòng đời đối tượng, không dùng một tham chiếu tới phần tử đã bị xóa.

### Duyệt deque bằng iterator rồi chèn, xóa

Các thao tác sửa container có thể làm iterator mất hiệu lực tùy thao tác. Không suy từ việc một tham chiếu còn hợp lệ ở một trường hợp rằng mọi iterator cũng còn dùng được. Nếu thuật toán sửa hai đầu, ưu tiên vòng lặp đọc đầu hoặc cuối theo thiết kế, và chỉ giữ các giá trị hoặc chỉ số thật sự cần.

## 15. DFS và mô phỏng đệ quy bằng stack

Stack có thể lưu các đỉnh chờ mở rộng để duyệt theo chiều sâu. Tuy nhiên, thay queue bằng stack trong một đoạn duyệt chỉ tạo một thứ tự LIFO; nó không tự tái hiện đầy đủ mọi thông tin của lời gọi đệ quy.

Nếu cần chính xác thời điểm vào đỉnh, ra đỉnh hoặc tiếp tục ở cạnh tiếp theo sau khi quay về từ con, một phần tử stack có thể cần lưu:

```text
Đỉnh hiện tại.
Vị trí cạnh tiếp theo cần xử lý.
Hoặc một cờ phân biệt sự kiện vào và ra.
```

Một đệ quy cũng có trạng thái cục bộ và vị trí tiếp tục, không chỉ tên đỉnh. Dữ liệu trên stack tường minh cần phản ánh những thông tin đó khi kết quả phụ thuộc thời điểm hoàn thành.

Ngoài ra, nếu push các hàng xóm theo thứ tự từ trái sang phải, hàng xóm cuối cùng được xử lý trước. Muốn tái hiện thứ tự thăm cụ thể phải xem xét thứ tự push cùng cách đánh dấu; không mặc định nó giống một DFS đệ quy duyệt cùng danh sách kề.

Lợi ích của stack tường minh là kiểm soát dữ liệu và tránh phụ thuộc vào độ sâu ngăn xếp lời gọi của môi trường. Bộ nhớ lưu các khung vẫn tồn tại và phải được phân tích, không biến thành O(1) chỉ vì không còn hàm đệ quy.

## 16. Deque trong các thuật toán có quy tắc bổ sung

### Cạnh có trọng số 0 hoặc 1

Trong 0-1 BFS, deque có thể được dùng để đưa trạng thái cải thiện qua cạnh 0 vào đầu, qua cạnh 1 vào cuối. Quy tắc nhằm giữ thứ tự khoảng cách cần thiết của thuật toán, không phải cho phép tùy ý chọn đầu nào tiện hơn.

Không giữ nguyên quy tắc “đánh dấu một lần ngay khi phát hiện” của BFS mọi cạnh cùng trọng số. Với cạnh 0 và 1, một đỉnh được thấy đầu tiên có thể còn được cải thiện; cần phép so sánh và cập nhật khoảng cách đúng cho 0-1 BFS.

### Duy trì ứng viên theo cửa sổ

Một deque đơn điệu có thể xóa ứng viên cũ ở đầu và xóa ứng viên bị trội ở cuối trước khi thêm phần tử mới. Việc dùng được cả hai đầu tạo điều kiện cài đặt, nhưng tính đúng còn dựa vào chứng minh vì sao mỗi ứng viên bị bỏ không cần trở lại.

Deque thông thường không tự duy trì min hoặc max của toàn dãy. Cần phân biệt container cung cấp các thao tác với thuật toán quyết định những phần tử nào được giữ.

### Hệ thống hai mức ưu tiên

Một đề mô phỏng có thể quy định việc khẩn cấp thêm đầu, việc thường thêm cuối, rồi luôn lấy đầu. Deque diễn đạt quy tắc ấy trực tiếp.

Nếu đề có nhiều mức ưu tiên và cần lấy khóa nhỏ nhất, không suy ra rằng chèn đầu cho mọi việc mới là đủ. Phải chọn cấu trúc theo thứ tự ưu tiên thật sự của đề.

## 17. Bộ nhớ: số đang chờ và số đã từng thêm

Với stack hoặc queue, lượng dữ liệu sống thường được phân tích theo số phần tử tối đa cùng tồn tại:

```text
Stack ngoặc: số ngoặc mở chưa ghép lớn nhất.
Queue BFS: số đỉnh đã phát hiện nhưng chưa mở rộng lớn nhất.
Deque mô phỏng: số phần tử hiện có lớn nhất.
```

Đây là số lượng phần tử logic. Bộ nhớ thực tế còn có vùng quản lý container, dung lượng cấp phát và cách bố trí khối. Không suy mức sử dụng bộ nhớ đo được chỉ bằng số phần tử nhân sizeof(T).

Nếu mỗi phần tử chứa cả một dãy dài, kích thước nội dung cũng phải tính. Lưu một chỉ số đỉnh khác với lưu bản sao cả đường đi từ nguồn đến đỉnh đó.

Trong BFS chỉ cần dựng một đường đi, có thể lưu parent[v] khi phát hiện v. Queue chỉ giữ chỉ số đỉnh; sau khi xong mới truy vết qua mảng parent. Sao chép đường đi vào mỗi phần tử hàng đợi có thể làm tăng đáng kể công việc và bộ nhớ.

Với nhiều test case, tạo hoặc xóa cấu trúc theo từng test, đồng thời đặt lại dữ liệu đánh dấu liên quan. Xóa queue mà giữ distance của test cũ vẫn có thể làm sai việc phát hiện đỉnh, và đặt lại distance mà quên queue cũ cũng sai trạng thái ban đầu.

## 18. Kiểm thử từng cấu trúc và bất biến

### Stack kiểm tra ngoặc

| Chuỗi | Kết quả | Điều cần kiểm tra |
|---|---|---|
| Dòng rỗng | YES | Đọc chuỗi rỗng và cơ sở |
| `()` | YES | Một cặp |
| `([]{})` | YES | Nhiều loại lồng và nối |
| `([)]` | NO | Không chỉ so số lượng |
| `)` | NO | Dấu đóng khi stack rỗng |
| `((` | NO | Dấu mở còn dư cuối chuỗi |
| `}{` | NO | Thứ tự sai dù số lượng cân bằng |

Thêm chuỗi mở sâu gần giới hạn rồi đóng theo thứ tự ngược để kiểm tra bộ nhớ và thời gian. Chuỗi toàn dấu mở làm stack lớn nhưng không cần đệ quy, nên không tăng ngăn xếp lời gọi theo độ sâu ngoặc.

### Queue BFS

- Một đỉnh, không cạnh: khoảng cách nguồn bằng 0.
- Nhiều đỉnh, không cạnh: chỉ nguồn có khoảng cách 0, còn lại -1.
- Một chuỗi cạnh: khoảng cách tăng từng bước.
- Một đồ thị có nhiều đỉnh cùng lớp: queue có thể lớn hơn trường hợp chuỗi.
- Hai nhánh cùng đến một đỉnh: đỉnh đó chỉ enqueue một lần.
- Có cạnh lặp, self-loop và cạnh quay về nguồn: không phát hiện lại nguồn.
- Có đường sâu và đường nông đến cùng đỉnh: kiểm tra FIFO cho đường ít cạnh nhất.
- Đồ thị có hướng mà chiều ngược không tồn tại: không thêm cạnh ngược sai đề.

Với đồ thị nhỏ, có thể đối chiếu khoảng cách với một lời giải độc lập theo ma trận hoặc liệt kê các đường ngắn trong giới hạn phù hợp. Nếu có nhiều thứ tự danh sách kề, khoảng cách BFS vẫn phải giữ nguyên, dù thứ tự thăm các đỉnh cùng lớp có thể thay đổi.

### Deque mô phỏng

- Q bằng 0: không có đầu ra.
- FRONT, BACK, POP khi rỗng: in đúng EMPTY, không gọi hàm đọc phần tử rỗng.
- Chỉ một phần tử, lần lượt xóa ở một đầu rồi đọc đầu kia.
- Thêm nhiều ở đầu: thứ tự đảo so với dãy được thêm.
- Thêm nhiều ở cuối, xóa đầu: giữ FIFO.
- Luân phiên hai đầu với giá trị phân biệt.
- Giá trị âm, 0 và trùng nhau: không dùng giá trị hợp lệ làm cờ rỗng.
- Đọc FRONT hoặc BACK nhiều lần liên tiếp: kích thước không đổi.

Để đối chiếu trên số lệnh nhỏ, có thể dùng một vector tham chiếu với insert, erase trực tiếp ở đầu hoặc cuối. Bản này có thể chậm trên dữ liệu lớn nhưng rõ ràng để kiểm tra đúng trạng thái sau mỗi lệnh.

Khi sinh ngẫu nhiên, lưu đầu vào và hạt giống nếu có để tái hiện sai khác. Các kiểm thử trong bài là hướng dẫn thực hành; tài liệu không tuyên bố mã đã được chạy hoặc chấp nhận trên một hệ thống chấm cụ thể.

## 19. Khoanh vùng kết quả chấm

| Biểu hiện | Điểm nên xem trước |
|---|---|
| Runtime Error ở ca ngắn | Có đọc top, front, back hoặc pop khi rỗng không? |
| Stack còn dữ liệu nhưng trả YES | Có quên kiểm tra rỗng ở cuối bài ngoặc không? |
| Chấp nhận ngoặc giao nhau | Có chỉ đếm số lượng hoặc tìm ngoặc mở sâu trong stack không? |
| Khoảng cách BFS lớn hơn đúng | Có dùng LIFO, thêm vào đầu thay vì cuối hoặc dùng sai điều kiện đánh dấu không? |
| Queue phình lớn không cần thiết | Có đánh dấu quá muộn, để một đỉnh enqueue nhiều lần không? |
| Thứ tự mô phỏng bị đảo | Có nhầm pop_front và pop_back hoặc push_front và push_back không? |
| Mất một nửa phần tử khi lấy ra | Có dùng size đang giảm làm điều kiện vòng for không? |
| Time Limit Exceeded | Có erase đầu vector liên tục, sao chép cả container hoặc cả đường đi không? |
| Sai từ test thứ hai | Cấu trúc và mảng đánh dấu có được đặt lại đồng bộ không? |

Nếu thứ tự sai, ghi trạng thái nhỏ sau mỗi push hoặc pop, với quy ước rõ front ở bên trái và top ở đầu nào. Bước đầu tiên khác mô phỏng tay thường chỉ ra thao tác nhầm đầu hoặc nhầm thời điểm.

Nếu thời gian chậm, đếm tổng lần thêm, lấy và di chuyển phần tử. Một hàm tên pop trong cấu trúc tự viết có thể đang thực hiện erase đầu và dịch cả dãy; cần phân tích thao tác thật, không chỉ tên hàm.

## 20. Bài tập tự luyện

### Bài 1: dự đoán thứ tự

Lần lượt thêm 4, 7, 2 vào một stack và vào một queue. Lấy một phần tử khỏi mỗi cấu trúc, thêm tiếp 9, rồi lấy hết.

Viết dãy giá trị lấy được từ từng cấu trúc và giải thích bằng LIFO hoặc FIFO.

### Bài 2: mô phỏng deque

Ban đầu rỗng, thực hiện:

```text
push_back(1)
push_front(2)
push_back(3)
pop_front()
push_front(4)
pop_back()
```

Deque cuối cùng là gì? Hai phần tử đã xóa lần lượt là gì?

### Bài 3: lỗi thời điểm đánh dấu

Trong đồ thị có cạnh `1 → 2`, `1 → 3`, `2 → 4`, `3 → 4`, một BFS chỉ đánh dấu đỉnh khi lấy nó ra khỏi queue.

Giải thích vì sao 4 có thể được đưa vào hàng nhiều lần. Nêu thay đổi để mỗi đỉnh được enqueue tối đa một lần trong BFS không trọng số.

### Bài 4: chọn cấu trúc từ quy tắc

Chọn cấu trúc phù hợp và giải thích:

- Hoàn tác thao tác vừa thực hiện gần nhất.
- Phục vụ yêu cầu theo đúng thứ tự đến.
- Công việc khẩn thêm đầu, công việc thường thêm cuối, luôn xử lý đầu.
- Luôn xử lý công việc có số ưu tiên nhỏ nhất trong tất cả công việc đang chờ.

### Bài 5: phân tích cài đặt

Một chương trình thêm n số vào vector, sau đó n lần lấy phần tử đầu bằng erase(begin()). Tổng thời gian có thể là bao nhiêu? Đề xuất hai cách giữ thứ tự FIFO mà tránh dịch toàn bộ dãy sau mỗi lần lấy.

### Gợi ý tự đối chiếu

**Bài 1.** Stack lấy lần lượt `2, 9, 7, 4`; queue lấy `4, 7, 2, 9`. Việc thêm 9 đặt nó lên đỉnh stack nhưng ở cuối queue.

**Bài 2.** Sau ba lần thêm là `[2, 1, 3]`. Xóa đầu được 2, thêm đầu 4 tạo `[4, 1, 3]`, xóa cuối được 3. Còn `[4, 1]`.

**Bài 3.** 2 và 3 có thể cùng thấy 4 chưa được lấy ra, nên cùng enqueue nó. Đánh dấu hoặc gán khoảng cách ngay lúc phát hiện trước khi push để lần kiểm tra sau biết 4 đã có trong quá trình BFS.

**Bài 4.** Lần lượt là stack, queue, deque. Trường hợp cuối cần cấu trúc theo ưu tiên như priority queue theo đúng khóa và chiều so sánh, không phải queue FIFO thông thường.

**Bài 5.** Có thể tốn O(n²) do tổng số phần tử phải dịch. Có thể dùng queue hoặc deque, hoặc dùng vector kèm chỉ số head và không erase từng lần; cách sau giữ dữ liệu đã xử lý cho đến khi dọn vùng nhớ riêng.

Stack, queue và deque có ích khi các thao tác thể hiện đúng thứ tự mà thuật toán cần bảo toàn. Viết được bất biến về phần tử nào đang chờ, phần tử nào được lấy tiếp và thời điểm thêm hoặc đánh dấu sẽ giúp chọn cấu trúc đúng, phân tích chi phí và tìm lỗi bằng các ca nhỏ.