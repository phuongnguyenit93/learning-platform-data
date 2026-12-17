# Cài đặt DFS lặp để tránh giới hạn ngăn xếp

## 1. Vì sao cần thay DFS đệ quy?

DFS — tìm kiếm theo chiều sâu — thường được viết bằng một hàm tự gọi lại:

~~~cpp
void dfs(int u) {
    visited[u] = true;
    for (int v : adj[u]) {
        if (!visited[v]) {
            dfs(v);
        }
    }
}
~~~

Cách viết này ngắn và thể hiện rõ ý tưởng: đi sâu vào một nhánh, hoàn thành nhánh đó rồi quay lại xét nhánh tiếp theo.

Nhưng độ sâu lời gọi có thể rất lớn. Nếu đồ thị là một đường:

~~~text
0 -- 1 -- 2 -- ... -- (n - 1)
~~~

thì DFS từ \(0\) có thể tạo \(n\) lời gọi lồng nhau. Với \(n=200\,000\), thuật toán vẫn chỉ cần \(O(n+m)\) thời gian, nhưng chương trình có nguy cơ vượt giới hạn ngăn xếp lời gọi trước khi hoàn thành.

Trong lập trình thi đấu, đây là một ví dụ điển hình của sự khác nhau giữa:

- Độ phức tạp thuật toán phù hợp.
- Cách triển khai không phù hợp với tài nguyên thực tế.

**DFS lặp dùng vòng lặp và một stack tường minh để lưu trạng thái thay cho chuỗi lời gọi đệ quy.** Ta vẫn phải lưu đường đi và công việc còn chờ; mục tiêu là chủ động quản lý bộ nhớ đó, không phải làm biến mất hoàn toàn nhu cầu dùng ngăn xếp.

Sau bài học, người học cần:

- Chọn được phiên bản DFS lặp đủ cho mục tiêu.
- Biết khi nào stack chỉ chứa đỉnh là đủ.
- Mô phỏng được thời điểm vào và ra của DFS đệ quy.
- Dùng được thứ tự hoàn tất cho xử lý từ con lên cha.
- Tránh lỗi thêm đỉnh lặp, mất công việc của cha và tham chiếu bị vô hiệu.
- Đánh giá thời gian, bộ nhớ theo ràng buộc và đọc các dấu hiệu lỗi từ hệ thống chấm.

## 2. Đệ quy đang âm thầm lưu những gì?

Xét:

~~~cpp
void dfs(int u) {
    enter(u);
    for (int v : adj[u]) {
        if (!visited[v]) {
            dfs(v);
        }
    }
    leave(u);
}
~~~

Khi hàm `dfs(u)` gọi `dfs(v)`, chương trình không quên `u`. Một frame lời gọi còn giữ:

1. Đỉnh `u`.
2. Vị trí đang xét trong danh sách kề của `u`.
3. Địa điểm cần tiếp tục khi lời gọi con kết thúc.
4. Các biến cục bộ cần dùng sau đó.

Ví dụ danh sách kề của `u` là \([a,b,c]\). Sau khi đi vào `a`, hàm phải nhớ rằng khi quay lại nó cần xét `b`, rồi `c`, sau cùng mới thực hiện `leave(u)`.

DFS lặp chính xác cần biểu diễn phần trạng thái đó. Một frame đơn giản là:

~~~cpp
struct Frame {
    int u;
    size_t next;
};
~~~

`next` cho biết cạnh tiếp theo chưa được xét trong `adj[u]`.

Có thể hình dung:

| DFS đệ quy | DFS lặp bằng frame |
|---|---|
| Gọi `dfs(v)` | Đưa frame của `v` lên stack |
| Hàm cha tạm dừng | Frame cha nằm phía dưới |
| Hàm con kết thúc | Loại frame con khỏi stack |
| Tiếp tục vòng lặp của cha | Đọc lại frame ở đỉnh stack |
| Trả khỏi `dfs(u)` | Thực hiện sự kiện ra rồi pop frame `u` |

Đây là nền tảng để chọn đúng cài đặt, thay vì chỉ đổi từ khóa `dfs(v)` thành `st.push(v)`.

## 3. Có hai mục tiêu khác nhau khi nói “DFS lặp”

### 3.1. Chỉ cần duyệt được toàn bộ phần tới được

Ví dụ:

- Đếm số đỉnh tới được từ một nguồn.
- Đánh dấu các ô trong một vùng.
- Đếm thành phần liên thông của đồ thị vô hướng.
- Cộng trọng số các đỉnh trong một thành phần.

Trong các bài này, thứ tự vào/ra chính xác và cây DFS giống đệ quy thường không cần thiết. Stack chứa đỉnh có thể đủ.

### 3.2. Cần đúng ngữ nghĩa DFS: đi sâu, hoàn tất rồi quay lại

Ví dụ:

- Phân biệt đỉnh đang trên nhánh DFS với đỉnh đã hoàn tất.
- Tạo thời điểm vào/ra để xét quan hệ tổ tiên.
- Lấy thứ tự hoàn tất cho một thuật toán khác.
- Tính kết quả từ các con khi mọi con đã xử lý xong.
- Mô phỏng một DFS đệ quy có công việc sau lời gọi con.

Khi đó, cần stack frame, hoặc một thiết kế sự kiện vào/ra được chứng minh phù hợp.

Không nên dùng một cài đặt đơn giản chỉ vì nó cũng dùng stack rồi mặc nhiên suy ra mọi tính chất của cây DFS đệ quy.

## 4. Phiên bản đơn giản: stack đỉnh để đánh dấu khả năng tới

Giả sử danh sách kề:

~~~cpp
vector<vector<int>> adj(n);
~~~

Một cách duyệt phần tới được từ `s`:

~~~cpp
vector<char> visited(n, false);
vector<int> st;
st.reserve(n);

visited[s] = true;
st.push_back(s);

int reached = 0;
while (!st.empty()) {
    int u = st.back();
    st.pop_back();
    ++reached;

    for (int v : adj[u]) {
        if (!visited[v]) {
            visited[v] = true;
            st.push_back(v);
        }
    }
}
~~~

Các điểm cần giữ:

- Stack là LIFO: phần tử thêm cuối được lấy trước.
- Đánh dấu ngay khi đưa đỉnh vào stack.
- Mỗi đỉnh vào stack tối đa một lần.
- Nếu đồ thị có hướng, chỉ duyệt các cung đi ra.
- `reached` là số đỉnh tới được từ nguồn, không phải khoảng cách.

### 4.1. Vì sao đánh dấu lúc push?

Xét nhiều đỉnh đều có cạnh đến một đỉnh `v`. Nếu chưa đánh dấu `v` khi đưa nó vào stack, các đỉnh khác cũng có thể đưa `v` vào lần nữa.

Nếu đánh dấu lúc pop và bỏ qua các bản sao đã xử lý, một số biến thể vẫn có thể tính khả năng tới đúng, nhưng stack có thể chứa nhiều mục lặp và cần phân tích riêng. Nếu còn xử lý lại bản sao mà không kiểm tra, chi phí có thể tăng mạnh.

Trong phiên bản đơn giản ở trên, đánh dấu lúc push làm bất biến rõ ràng:

> Mỗi đỉnh đã được đánh dấu hoặc đang chờ xử lý đúng một lần, hoặc đã được xử lý xong.

### 4.2. Thứ tự hàng xóm bị đảo bởi stack

Giả sử `adj[0] = {1, 2, 3}`. Nếu push lần lượt \(1,2,3\), đỉnh \(3\) được pop trước.

Nếu chỉ cần phủ các đỉnh, điều đó không ảnh hưởng kết quả. Nếu muốn đỉnh có chỉ số nhỏ được lấy ra trước trong một số tình huống, có thể push hàng xóm theo thứ tự ngược. Nhưng thao tác đảo thứ tự push **không tự bảo đảm cây cha và sự kiện vào/ra giống DFS đệ quy**.

### 4.3. Phản ví dụ: thứ tự in giống nhưng cây cha khác

Đồ thị vô hướng có:

~~~text
0 -- 1
 \  /
   2
~~~

Danh sách kề của \(0\) theo thứ tự \([1,2]\). DFS đệ quy từ \(0\) đi:

~~~text
0 -> 1 -> 2
~~~

nên có thể đặt `parent[1] = 0`, `parent[2] = 1`.

Nếu phiên bản stack đỉnh đánh dấu mọi hàng xóm ngay khi push, \(1\) và \(2\) đều có thể được đánh dấu từ \(0\) trước khi \(1\) được xử lý. Khi đó cả hai đều có cha là \(0\).

Dù đảo thứ tự push để thứ tự pop là \(0,1,2\), cây cha vẫn khác DFS đệ quy. Vì vậy:

- Có thể dùng phiên bản này cho khả năng tới và tổng trên một vùng.
- Không dùng vị trí của mọi đỉnh đang chờ trong stack như một đường tổ tiên.
- Không suy ra rằng cạnh nối hai đỉnh đang chờ nhất thiết là cạnh quay về tổ tiên.

## 5. Đếm thành phần bằng phiên bản đơn giản

Với đồ thị vô hướng, mỗi lần bắt đầu duyệt tại một đỉnh chưa thăm sẽ phủ đúng một thành phần liên thông:

~~~cpp
vector<int> component(n, -1);
vector<int> st;
st.reserve(n);

int count_components = 0;
for (int start = 0; start < n; ++start) {
    if (component[start] != -1) {
        continue;
    }

    int id = count_components++;
    component[start] = id;
    st.push_back(start);

    while (!st.empty()) {
        int u = st.back();
        st.pop_back();

        for (int v : adj[u]) {
            if (component[v] == -1) {
                component[v] = id;
                st.push_back(v);
            }
        }
    }
}
~~~

Mảng `component` vừa là nhãn thành phần, vừa là dấu đã thăm. Đỉnh cô lập vẫn tạo một thành phần gồm một đỉnh.

Với đồ thị có hướng, chạy cách này theo cung đi ra không tính các thành phần liên thông mạnh. Phần phủ được phụ thuộc chiều cạnh và thứ tự bắt đầu. Nếu đề hỏi thành phần liên thông mạnh, cần thuật toán phù hợp như Kosaraju hoặc Tarjan; việc thay đệ quy bằng stack không thay đổi loại bài toán đang giải.

## 6. Phiên bản stack frame: mô phỏng đầy đủ DFS đệ quy

### 6.1. Trạng thái của một đỉnh

Dùng ba giá trị:

| Giá trị | Ý nghĩa |
|---|---|
| `0` | Chưa được phát hiện |
| `1` | Đã vào, đang nằm trên nhánh DFS hoạt động |
| `2` | Đã ra, xét xong mọi cạnh đi ra |

Khác với phiên bản push nhiều hàng xóm, stack frame luôn biểu diễn **một đường đi từ gốc đang duyệt đến đỉnh hiện tại**.

Mỗi frame lưu:

~~~cpp
struct Frame {
    int u;
    size_t next;
};
~~~

`next` là vị trí chưa xét đầu tiên của danh sách kề `adj[u]`.

### 6.2. Ba tình huống của vòng lặp

Với frame trên cùng có đỉnh `u`:

**Tình huống A: đã hết hàng xóm.**

~~~cpp
if (st.back().next == adj[u].size()) {
    // Thực hiện công việc lúc ra khỏi u.
    state[u] = 2;
    st.pop_back();
    continue;
}
~~~

Đây là thời điểm tương ứng với việc hàm `dfs(u)` chạy tới cuối rồi trả về.

**Tình huống B: còn cạnh tới đỉnh chưa phát hiện.**

~~~cpp
int v = adj[u][st.back().next];
++st.back().next;

if (state[v] == 0) {
    parent[v] = u;
    state[v] = 1;
    // Thực hiện công việc lúc vào v.
    st.push_back({v, 0});
}
~~~

Đỉnh cha đã tăng chỉ số cạnh trước khi tạm dừng. Khi đỉnh con bị pop, frame cha tiếp tục đúng cạnh kế tiếp.

**Tình huống C: cạnh tới đỉnh đã phát hiện.**

Không tạo lời gọi con. Chỉ xử lý thông tin của cạnh nếu bài toán cần, rồi tiếp tục vòng lặp. Quy tắc cụ thể phụ thuộc mục tiêu và loại đồ thị.

Điểm cần nhớ:

> Chỉ push một đỉnh con rồi đi sâu ngay; không push toàn bộ các đỉnh con chưa xử lý cùng lúc vào nhánh hoạt động.

### 6.3. Khung cài đặt

~~~cpp
struct Frame {
    int u;
    size_t next;
};

vector<int> state(n, 0);
vector<int> parent(n, -1);
vector<Frame> st;
st.reserve(n);

for (int start = 0; start < n; ++start) {
    if (state[start] != 0) {
        continue;
    }

    state[start] = 1;
    st.push_back({start, 0});

    while (!st.empty()) {
        int u = st.back().u;

        if (st.back().next == adj[u].size()) {
            state[u] = 2;
            st.pop_back();
            continue;
        }

        int v = adj[u][st.back().next];
        ++st.back().next;

        if (state[v] == 0) {
            parent[v] = u;
            state[v] = 1;
            st.push_back({v, 0});
        }
    }
}
~~~

Với cùng thứ tự gốc và cùng thứ tự danh sách kề, khung này cho cùng cây cha, cùng thứ tự vào và cùng thứ tự hoàn tất với DFS đệ quy đánh dấu lúc vào.

Trong đồ thị vô hướng, cạnh ngược về cha sẽ gặp `state[parent[u]] != 0` nên không tạo lời gọi mới. Với mục tiêu chỉ duyệt, không cần thêm điều kiện bỏ cha. Nếu dùng cạnh đó để phát hiện chu trình hoặc tính low-link, phải xử lý cạnh cha đúng theo yêu cầu riêng; không thể lấy nguyên khung duyệt rồi gán mọi cạnh tới đỉnh màu \(1\) là chu trình vô hướng.

## 7. Bất biến giúp giải thích tính đúng

Tại đầu mỗi vòng lặp khi stack chưa rỗng:

1. Các frame từ đáy đến đỉnh tạo thành một đường cha-con trong rừng DFS.
2. Mỗi frame ứng với một đỉnh trạng thái \(1\).
3. Mỗi đỉnh trạng thái \(1\) có đúng một frame đang hoạt động.
4. Với mỗi frame, các cạnh trước `next` đã được bắt đầu xử lý.
5. Nếu một cạnh trong số đó tạo lời gọi con chưa hoàn tất, frame con nằm trên frame cha.
6. Đỉnh trên cùng là lời gọi đang thực thi, các đỉnh dưới nó đang tạm dừng.

Xét từng thao tác:

- **Push đỉnh con:** tương ứng gọi hàm; đường hoạt động được nối thêm một cạnh cây.
- **Bỏ qua đỉnh đã phát hiện:** tương ứng điều kiện trong vòng lặp đệ quy không tạo lời gọi mới.
- **Pop khi hết cạnh:** tương ứng trả khỏi hàm; mọi lời gọi con của đỉnh đó đã hoàn tất.

Mỗi thao tác khớp một bước của DFS đệ quy, nên toàn bộ thứ tự vào/ra được bảo toàn.

### 7.1. Vì sao phải tăng `next` trước khi push?

Nếu không tăng, sau khi đỉnh con hoàn tất, cha lại nhìn thấy cùng cạnh.

Nếu có kiểm tra `state[v]`, có thể lần thứ hai chỉ bỏ qua cạnh, nhưng chương trình vẫn cần tiến con trỏ rõ ràng. Một lỗi khác là chỉ tăng con trỏ khi hàng xóm đã thăm, khiến việc tiếp tục phụ thuộc vào những nhánh rẽ khó theo dõi.

Quy tắc đơn giản:

> Lấy một cạnh ra thì tăng con trỏ ngay; sau đó mới quyết định có gọi con hay không.

Như vậy, mỗi bản ghi kề được lấy đúng một lần.

### 7.2. Vì sao không quét lại danh sách kề từ đầu?

Một cách cài đặt khác giữ `u` trên stack nhưng mỗi lần quay lại lại bắt đầu quét `adj[u]` từ phần tử đầu. Cách đó có thể duyệt đúng các đỉnh nhưng mất tính tuyến tính.

Ví dụ ngôi sao có tâm nối với \(n-1\) lá. Nếu sau mỗi lá lại quét từ đầu để tìm lá chưa thăm tiếp theo, số lượt kiểm tra có thể là:

\[
1+2+\cdots+(n-1)=O(n^2).
\]

Lưu `next` trong frame tránh toàn bộ việc quét lặp này.

## 8. Ví dụ mô phỏng từng frame

Xét cây vô hướng có cạnh:

~~~text
0 -- 1
0 -- 2
1 -- 3
1 -- 4
~~~

Danh sách kề theo thứ tự:

~~~text
adj[0] = [1, 2]
adj[1] = [0, 3, 4]
adj[2] = [0]
adj[3] = [1]
adj[4] = [1]
~~~

Ký hiệu frame `(u,next)`, stack ghi từ đáy đến đỉnh:

| Sự kiện | Stack sau sự kiện |
|---|---|
| Vào \(0\) | \([(0,0)]\) |
| \(0\) xét cạnh đến \(1\), vào \(1\) | \([(0,1),(1,0)]\) |
| \(1\) bỏ qua hàng xóm \(0\) đã phát hiện | \([(0,1),(1,1)]\) |
| \(1\) xét cạnh đến \(3\), vào \(3\) | \([(0,1),(1,2),(3,0)]\) |
| \(3\) xét \(1\), rồi hết cạnh và ra | \([(0,1),(1,2)]\) |
| \(1\) xét cạnh đến \(4\), vào \(4\) | \([(0,1),(1,3),(4,0)]\) |
| \(4\) xét \(1\), rồi ra | \([(0,1),(1,3)]\) |
| \(1\) hết cạnh và ra | \([(0,1)]\) |
| \(0\) xét cạnh đến \(2\), vào \(2\) | \([(0,2),(2,0)]\) |
| \(2\) xét \(0\), rồi ra | \([(0,2)]\) |
| \(0\) hết cạnh và ra | \([]\) |

Kết quả:

~~~text
Thứ tự vào: 0 1 3 4 2
Thứ tự ra:  3 4 1 2 0
~~~

Khi ra khỏi \(1\), cả \(3\) và \(4\) đã ra. Khi ra khỏi \(0\), mọi đỉnh trong cây đã được xử lý xong.

Đây là tính chất quan trọng để tính tổng, kích thước hoặc giá trị quy hoạch động từ con lên cha.

## 9. Thời điểm vào, thời điểm ra và quan hệ tổ tiên

Có thể tăng đồng hồ tại mỗi lần vào và mỗi lần ra:

~~~cpp
tin[u] = timer++;
// Duyệt tất cả con.
tout[u] = timer++;
~~~

Với cây ví dụ trên:

~~~text
Đỉnh:  0  1  2  3  4
tin:   0  1  7  2  4
tout:  9  6  8  3  5
~~~

Đồng hồ chạy từ \(0\) đến \(2n-1\). Mỗi đỉnh có một thời điểm vào và một thời điểm ra khác nhau.

Trong cùng rừng DFS, `u` là tổ tiên của `v`, tính cả trường hợp `u == v`, khi:

\[
\operatorname{tin}[u]\le \operatorname{tin}[v]
\quad\text{và}\quad
\operatorname{tout}[v]\le \operatorname{tout}[u].
\]

Khoảng thời gian của hai cây khác nhau không lồng nhau nếu dùng một đồng hồ tăng liên tục qua mọi gốc. Khi cần thêm ngữ nghĩa “cùng thành phần” của đồ thị vô hướng, có thể lưu mã gốc hoặc nhãn thành phần riêng.

Đừng nhầm quan hệ tổ tiên trong **cây DFS** với khả năng tới trong toàn bộ đồ thị:

- Nếu `u` là tổ tiên của `v`, các cạnh cây cho một đường từ `u` đến `v`.
- Nếu tồn tại một đường trong đồ thị từ `u` đến `v`, `u` không nhất thiết là tổ tiên của `v` trong cây DFS được chọn.

Các cạnh ngoài cây có thể tạo nhiều đường mà quan hệ cha-con không biểu diễn hết.

## 10. Chương trình C++17 ghi đầy đủ thứ tự vào và ra

### 10.1. Đầu vào

~~~text
type n m
u1 v1
...
um vm
~~~

Quy ước:

- `type = U` cho đồ thị vô hướng, `type = D` cho đồ thị có hướng.
- \(1\le n\le200\,000\), \(0\le m\le300\,000\).
- Đỉnh từ \(0\) đến \(n-1\).
- Đầu vào hợp lệ.
- Có thể có khuyên và cạnh song song; chương trình chỉ xây rừng duyệt, không kiểm tra chu trình.

Chương trình xử lý mọi đỉnh, kể cả đỉnh không tới được từ \(0\). Mỗi gốc của rừng có cha \(-1\).

### 10.2. Mã nguồn

~~~cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

struct Frame {
    int u;
    size_t next;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    char type;
    int n, m;
    cin >> type >> n >> m;

    vector<vector<int>> adj(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        if (type == 'U') {
            adj[v].push_back(u);
        }
    }

    vector<int> state(n, 0);
    vector<int> parent(n, -1);
    vector<int> tin(n, -1), tout(n, -1);
    vector<int> preorder, postorder;
    preorder.reserve(n);
    postorder.reserve(n);

    vector<Frame> st;
    st.reserve(n);
    int timer = 0;

    for (int start = 0; start < n; ++start) {
        if (state[start] != 0) {
            continue;
        }

        state[start] = 1;
        tin[start] = timer++;
        preorder.push_back(start);
        st.push_back({start, 0});

        while (!st.empty()) {
            int u = st.back().u;

            if (st.back().next == adj[u].size()) {
                tout[u] = timer++;
                postorder.push_back(u);
                state[u] = 2;
                st.pop_back();
                continue;
            }

            int v = adj[u][st.back().next];
            ++st.back().next;

            if (state[v] == 0) {
                parent[v] = u;
                state[v] = 1;
                tin[v] = timer++;
                preorder.push_back(v);
                st.push_back({v, 0});
            }
        }
    }

    auto print = [](const string& label, const vector<int>& values) {
        cout << label << ':';
        for (int x : values) {
            cout << ' ' << x;
        }
        cout << '\n';
    };

    print("parent", parent);
    print("preorder", preorder);
    print("postorder", postorder);
    print("tin", tin);
    print("tout", tout);
    return 0;
}
~~~

Đầu vào:

~~~text
U 6 4
0 1
0 2
1 3
1 4
~~~

Đầu ra:

~~~text
parent: -1 0 0 1 1 -1
preorder: 0 1 3 4 2 5
postorder: 3 4 1 2 0 5
tin: 0 1 7 2 4 10
tout: 9 6 8 3 5 11
~~~

Đỉnh \(5\) là một gốc riêng. Đồng hồ không đặt lại khi bắt đầu gốc mới nên các thời điểm vẫn duy nhất trên toàn bộ rừng.

### 10.3. Đổi đầu ra theo yêu cầu thực tế

Chương trình mẫu in nhiều thông tin để quan sát cơ chế. Khi nộp bài:

- Chỉ in định dạng mà đề yêu cầu.
- Bỏ mảng không dùng để giảm bộ nhớ.
- Nếu chỉ cần một nguồn, bỏ vòng ngoài và bắt đầu từ nguồn đó.
- Nếu đề dùng chỉ số từ \(1\), chuyển đổi nhất quán.
- Nếu cần phân loại cạnh vô hướng, bổ sung mã cạnh; chương trình mẫu chưa làm việc đó.

Các nhãn như `parent:` hoặc `preorder:` chỉ thuộc định dạng của ví dụ này, không phải định dạng chuẩn dùng cho mọi bài DFS.

## 11. Xử lý khi một đỉnh con đã hoàn tất

### 11.1. Công việc sau lời gọi con

Xét DFS trên một cây đã chọn gốc:

~~~cpp
void dfs(int u, int p) {
    subtree[u] = 1;
    for (int v : adj[u]) {
        if (v == p) {
            continue;
        }
        dfs(v, u);
        subtree[u] += subtree[v];
    }
}
~~~

Phép cộng `subtree[u] += subtree[v]` phải diễn ra khi `dfs(v,u)` đã hoàn tất. Nếu cộng ngay khi vừa phát hiện `v`, cây con của `v` có thể chưa được tính.

Trong stack frame, thời điểm `v` hoàn tất chính là lúc frame `v` chuẩn bị bị pop.

Có thể xử lý:

~~~cpp
int finished = st.back().u;
int p = parent[finished];

// Mọi con của finished đã xử lý xong.
st.pop_back();

if (p != -1) {
    subtree[p] += subtree[finished];
}
~~~

Trước khi duyệt, mỗi đỉnh có `subtree[u] = 1`. Mỗi đỉnh khác gốc đóng góp lên cha đúng một lần khi hoàn tất.

Trong đồ thị tổng quát, phép tính này cho kích thước **cây con của rừng DFS được chọn**. Nó không tự cho số đỉnh tới được từ mỗi đỉnh trong đồ thị gốc, vì cạnh ngoài cây có thể tạo thêm đường đi và các vùng tới được có thể chồng nhau.

### 11.2. Không phải mọi công việc sau con đều gộp được ở cuối

Với phép cộng tổng các cây con, thứ tự cộng thường không ảnh hưởng kết quả. Có thể chờ đến lúc con hoàn tất rồi cộng lên cha, hoặc xử lý một danh sách hậu thứ tự sau khi duyệt xong.

Nhưng một DFS khác có thể cần:

- Cập nhật riêng sau từng con.
- Ghi lại thứ tự con.
- Dùng dữ liệu tạm được thay đổi trước và khôi phục sau lời gọi.
- Phân biệt cạnh cây, cạnh ngược và các loại cạnh khác.

Khi đó, cần đưa thêm trường vào frame hoặc viết rõ sự kiện “trở về từ con nào”. Không giả định chỉ lưu đỉnh và chỉ số cạnh là đủ cho mọi hàm đệ quy phức tạp.

Nếu biến cục bộ của lời gọi phải còn tồn tại sau khi đi sâu, biến đó phải được lưu trong frame hoặc trong một mảng gắn với đỉnh, tùy bài toán.

## 12. Trên cây, có thể dùng thứ tự rồi xử lý ngược

### 12.1. Không phải bài nào cũng cần mô phỏng chính xác

Giả sử đầu vào được bảo đảm là một cây vô hướng liên thông. Cần tính kích thước cây con khi chọn gốc \(r\).

Chỉ cần tạo một thứ tự mà mọi cha xuất hiện trước con. Sau đó xử lý thứ tự đảo ngược: mọi con đã tính xong trước cha.

Phiên bản stack đỉnh đơn giản đủ để tạo thứ tự này trên cây. Không cần thời điểm ra thật của DFS.

### 12.2. Hàm tính kích thước cây con

Hàm dưới đây giả sử `adj` biểu diễn một cây, không phải đồ thị tùy ý:

~~~cpp
#include <vector>
using namespace std;

vector<int> subtree_sizes(const vector<vector<int>>& adj, int root) {
    int n = static_cast<int>(adj.size());
    vector<int> parent(n, -2);
    vector<int> order;
    vector<int> st;
    order.reserve(n);
    st.reserve(n);

    parent[root] = -1;
    st.push_back(root);

    while (!st.empty()) {
        int u = st.back();
        st.pop_back();
        order.push_back(u);

        for (int v : adj[u]) {
            if (parent[v] != -2) {
                continue;
            }
            parent[v] = u;
            st.push_back(v);
        }
    }

    vector<int> subtree(n, 1);
    for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
        int u = order[i];
        if (parent[u] != -1) {
            subtree[parent[u]] += subtree[u];
        }
    }

    return subtree;
}
~~~

`parent[v] == -2` nghĩa là chưa phát hiện; \(-1\) dành cho gốc. Đánh dấu lúc push vẫn được giữ.

Với cây ở mục 8 và gốc \(0\):

~~~text
Đỉnh:              0 1 2 3 4
Kích thước cây con: 5 3 1 1 1
~~~

### 12.3. Vì sao xử lý ngược đúng?

Một đỉnh chỉ được phát hiện khi cha đã được lấy ra và đang xét hàng xóm. Vì vậy, cha đứng trước con trong `order`.

Đảo thứ tự bảo đảm:

- Con đứng trước cha.
- Mọi đóng góp từ hậu duệ đã được cộng trước khi một đỉnh cộng lên cha.
- Mỗi đỉnh khác gốc cộng đúng một lần.

Trên cây, thời gian \(O(n)\), bộ nhớ phụ \(O(n)\).

Nếu mỗi đỉnh có trọng số, đổi giá trị khởi tạo từ \(1\) thành trọng số của đỉnh và dùng kiểu số phù hợp, chẳng hạn `long long` cho tổng. Nếu bài yêu cầu độ sâu, cũng có thể đặt `depth[v] = depth[u] + 1` lúc phát hiện con.

### 12.4. Giới hạn của cách làm hai pha

Thứ tự cha-trước-con đủ cho nhiều phép quy hoạch động trên cây, nhưng không tự thay thế được mọi thứ tự hoàn tất của DFS trên đồ thị có hướng.

Ví dụ:

- Muốn tìm thứ tự topo bằng đảo hậu thứ tự, cần hậu thứ tự DFS đúng và điều kiện đồ thị không có chu trình.
- Muốn phân biệt cạnh tới nhánh hoạt động, cần trạng thái hoạt động chính xác.
- Muốn mô phỏng rollback khi rời một nhánh, cần thời điểm rời nhánh, không chỉ một thứ tự đảo sau khi duyệt xong.

Chọn phiên bản đơn giản nhất thỏa **bất biến cần dùng**, thay vì chọn theo việc đoạn mã trông giống DFS hay không.

## 13. Các lỗi C++ khi dùng vector làm stack

### 13.1. Tham chiếu tới frame có thể bị vô hiệu sau push

Đoạn mã sau có rủi ro:

~~~cpp
Frame& f = st.back();
st.push_back({v, 0});
++f.next; // Có thể dùng một tham chiếu đã bị vô hiệu.
~~~

Khi `push_back` làm vector cấp phát vùng nhớ mới, tham chiếu `f` tới vùng cũ không còn hợp lệ.

Cách an toàn trong khung đã dùng:

~~~cpp
int u = st.back().u;
int v = adj[u][st.back().next];
++st.back().next;

// Không dùng lại tham chiếu vào st sau push.
st.push_back({v, 0});
~~~

`u` và `v` là các giá trị sao chép cục bộ. Sau khi push, nếu cần frame hiện tại thì lấy lại từ vector theo chỉ số hợp lệ.

`reserve(n)` giúp tránh cấp phát lại nếu đã biết số frame không vượt \(n\), nhưng không nên dùng nó để che một thiết kế giữ tham chiếu không an toàn. Khi code thay đổi, giới hạn số phần tử cũng có thể thay đổi.

### 13.2. Sao chép frame rồi tăng bản sao

Một lỗi khác:

~~~cpp
Frame f = st.back();
++f.next;
~~~

Thao tác chỉ thay đổi biến cục bộ `f`, không thay đổi frame trong stack. Nếu frame thật không được tăng `next`, vòng lặp có thể xét lại cùng cạnh mãi.

Nếu muốn sao chép, phải chủ động ghi trạng thái lại đúng chỗ. Với trường `next` đơn giản, cập nhật trực tiếp `st.back().next` rõ ràng hơn.

### 13.3. Pop rồi dùng lại `back()` như frame vừa pop

Lỗi:

~~~cpp
st.pop_back();
int u = st.back().u;
~~~

Đỉnh lấy được sau pop là cha, không phải đỉnh vừa hoàn tất; nếu stack đã rỗng thì gọi `back()` không hợp lệ.

Cần sao chép dữ liệu của đỉnh hoàn tất **trước** khi pop:

~~~cpp
int u = st.back().u;
st.pop_back();
// Dùng u để hoàn tất công việc hoặc cập nhật lên parent[u].
~~~

Nếu cần đọc frame cha sau pop, kiểm tra `!st.empty()` trước.

### 13.4. Dùng `erase(begin())` như pop stack

Stack cần lấy ở cuối:

~~~cpp
int u = st.back();
st.pop_back();
~~~

Xóa phần tử đầu một vector làm các phần tử phía sau bị dồn lên, có chi phí tuyến tính theo kích thước hiện tại. Lặp lại thao tác đó có thể làm chương trình chậm dù phần duyệt cạnh là tuyến tính.

### 13.5. Trộn kiểu chỉ số gây tràn ngược

`vector::size()` trả về một kiểu không dấu. Vòng lặp sau sai khi `i` giảm dưới \(0\):

~~~cpp
for (size_t i = order.size() - 1; i >= 0; --i) {
    // i >= 0 luôn đúng với size_t.
}
~~~

Với giới hạn kích thước vừa `int`, dùng:

~~~cpp
for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
    int u = order[i];
}
~~~

Hoặc dùng reverse iterator. Không lấy `size() - 1` trên vector rỗng rồi dựa vào phép tính không dấu để tạo một chỉ số có nghĩa.

Trong frame, `next` dùng `size_t` vì chỉ tăng từ \(0\) tới `adj[u].size()`; không cần giảm xuống dưới \(0\).

### 13.6. Stack tường minh không bảo vệ mọi truy cập bộ nhớ

Chuyển sang DFS lặp chỉ xử lý nguy cơ độ sâu lời gọi. Chương trình vẫn có thể lỗi vì:

- Chỉ số đỉnh ngoài \([0,n-1]\).
- Mảng cấp phát thiếu.
- Dùng cha \(-1\) làm chỉ số.
- Tham chiếu hết hiệu lực.
- Cấp phát quá giới hạn bộ nhớ.
- Tràn kiểu số ở phép tính của bài toán.

Nếu DFS lặp vẫn bị Runtime Error, cần kiểm tra những nguyên nhân cụ thể đó thay vì mặc định vấn đề vẫn là ngăn xếp lời gọi.

## 14. Phân tích thời gian và bộ nhớ

### 14.1. Vì sao stack frame vẫn là \(O(n+m)\)?

Với danh sách kề:

- Mỗi đỉnh được phát hiện một lần.
- Mỗi đỉnh được push và pop một lần.
- Con trỏ `next` của mỗi đỉnh chỉ tăng, không quay lại.
- Mỗi bản ghi kề được đọc một lần.

Do đó:

\[
T(n,m)=O(n+m).
\]

Đồ thị vô hướng lưu \(2m\) bản ghi kề, đồ thị có hướng lưu \(m\) bản ghi. Khởi tạo các mảng kích thước \(n\) và vòng ngoài qua các đỉnh cũng được tính trong chi phí.

Nếu chỉ duyệt từ một nguồn, phần vòng lặp chỉ quét các đỉnh và cạnh tới được, nhưng việc khởi tạo mảng toàn cục vẫn có thể tốn \(O(n)\).

### 14.2. Số frame đang hoạt động và bộ nhớ đã cấp phát khác nhau

Gọi \(h\) là độ sâu lớn nhất của rừng DFS:

- Stack frame có tối đa \(h\) phần tử đang hoạt động.
- Trên một đường, \(h=n\).
- Trên một ngôi sao, độ sâu chỉ khoảng \(2\) nếu chọn tâm làm gốc.

Tuy nhiên, nếu gọi `st.reserve(n)`, vector đã dự trữ sức chứa cho \(n\) frame ngay từ đầu, dù số frame hoạt động thực tế nhỏ. `pop_back()` giảm `size()`, không tự giảm `capacity()`.

Ngay cả khi không reserve toàn bộ, vector có thể giữ dung lượng cao nhất từng cần và còn dung lượng dư theo chiến lược tăng trưởng. Vì vậy, không đồng nhất “số phần tử hiện tại” với “số byte đã cấp phát”.

Phiên bản stack đỉnh đơn giản có thể chứa nhiều đỉnh chờ thuộc các nhánh khác nhau. Trên ngôi sao, nó có thể push gần \(n\) lá cùng lúc, nên số mục chờ lớn dù cây nông.

Cả hai phiên bản đều có cận bộ nhớ phụ xấu nhất \(O(n)\).

### 14.3. DFS lặp chuyển nơi lưu trạng thái, không xóa trạng thái

DFS đệ quy dùng các frame của ngăn xếp lời gọi. DFS lặp dùng vùng lưu của cấu trúc dữ liệu tường minh; với `vector`, bộ đệm phần tử được cấp phát động.

Các mảng `state`, `parent`, `tin`, `tout` cũng chiếm bộ nhớ. Danh sách kề cần \(O(n+m)\).

Tổng:

\[
M(n,m)=O(n+m).
\]

Lợi ích thực tế:

- Không cần \(h\) lời gọi hàm lồng nhau.
- Chủ động được cấu trúc frame.
- Dễ quan sát độ sâu và số trạng thái chờ.
- Có thể chọn chỉ lưu những trường cần thiết.

Điều này không bảo đảm DFS lặp luôn dùng ít byte hơn DFS đệ quy trong mọi chương trình, hoặc luôn nhanh hơn. Số trường trong frame, cấu trúc danh sách kề và cách quản lý bộ nhớ đều ảnh hưởng kết quả.

### 14.4. Ước tính byte theo cấu trúc thực tế

Với \(n=200\,000\), một mảng `int` chiếm khoảng \(0{,}8\) MB nếu `sizeof(int) == 4`. Năm mảng như trạng thái, cha, thời điểm vào, thời điểm ra và thứ tự đã có thể chiếm khoảng \(4\) MB dữ liệu thô.

Frame gồm `int` và `size_t` không nhất thiết chỉ bằng tổng kích thước hai trường. Cấu trúc có thể có padding để căn chỉnh. Dùng:

~~~cpp
cout << sizeof(Frame) << '\n';
~~~

khi cần ước tính trên môi trường đang dùng. Khi nộp bài, không in thông tin phụ này vào đầu ra.

Ngoài dữ liệu thô, tính cả:

- Dung lượng `capacity()` của các vector.
- Overhead của nhiều vector trong danh sách kề.
- Mảng kết quả không thật sự cần.
- Các bản sao tạm thời nếu truyền đồ thị theo giá trị.

Hàm đọc đồ thị nên nhận `const vector<vector<int>>&` nếu không sửa dữ liệu. Truyền theo giá trị có thể sao chép toàn bộ danh sách kề trước khi thuật toán bắt đầu.

## 15. Mở rộng đúng theo công việc cần mô phỏng

### 15.1. Phát hiện chu trình có hướng

Trong stack frame thực sự, các đỉnh trạng thái \(1\) chính là nhánh hoạt động. Khi xét cạnh `u -> v`:

~~~cpp
if (state[v] == 0) {
    // Đi sâu vào v.
} else if (state[v] == 1) {
    // Có đường cây từ v tới u và cạnh u -> v đóng chu trình.
}
~~~

Điều kiện này dựa vào việc frame mô phỏng đúng lời gọi. Nếu dùng stack chờ nhiều nhánh rồi gọi mọi đỉnh đã push là trạng thái \(1\), lập luận không còn đúng.

### 15.2. Hậu thứ tự và thứ tự topo

Trong DAG, đảo thứ tự hoàn tất của DFS cho một thứ tự topo. Nhưng chương trình chỉ ghi `postorder` mà không kiểm tra chu trình vẫn in được một danh sách cho đồ thị có chu trình; danh sách đó không tự trở thành thứ tự topo hợp lệ.

Nếu bài yêu cầu topo:

- Phải phát hiện hoặc loại trừ chu trình có hướng.
- Có thể dùng DFS frame với trạng thái \(0,1,2\), hoặc thuật toán Kahn.
- Kiểm tra mọi cung `u -> v` đi từ vị trí trước tới vị trí sau trong thứ tự topo đã in.

Không dùng `reverse(preorder)` thay cho `reverse(postorder)` rồi cho rằng hai cách tương đương.

### 15.3. Cầu, khớp và low-link

Các thuật toán này có công việc quan trọng **sau khi đứa con đã hoàn tất**, ví dụ lan giá trị từ con lên cha. Muốn bỏ đệ quy, cần mô phỏng đúng thời điểm trở về, không chỉ tìm một thứ tự thăm.

Với đồ thị vô hướng có cạnh song song, cần mã cạnh để bỏ đúng cạnh cha. Việc bỏ mọi cạnh tới đỉnh cha có thể làm sai low-link.

Bài học này cung cấp cách lưu và tiếp tục lời gọi; nó không thay thế chứng minh của thuật toán cầu, khớp hoặc thành phần liên thông mạnh. Khi chuyển một thuật toán cụ thể sang lặp, liệt kê từng biến cục bộ và từng phép cập nhật trước/sau lời gọi trước khi viết frame.

### 15.4. Backtracking và dữ liệu cần khôi phục

Một DFS tìm kiếm có thể:

1. Thêm một lựa chọn vào trạng thái.
2. Duyệt nhánh con.
3. Hủy lựa chọn để quay lại trạng thái cha.

Trong bản lặp, bước hủy phải gắn với sự kiện ra đúng nhánh. Nếu chỉ push các đỉnh rồi dùng một trạng thái toàn cục chung mà không khôi phục, các nhánh có thể ảnh hưởng lẫn nhau.

Một frame có thể cần thêm:

- Lựa chọn kế tiếp.
- Giá trị cũ để khôi phục.
- Kết quả tạm.
- Chỉ số của con đang chờ.

Số trạng thái và độ phức tạp của backtracking vẫn phụ thuộc bài toán. Việc tránh đệ quy không làm một tìm kiếm theo hàm mũ trở thành tuyến tính.

## 16. Kiểm thử tập trung vào trạng thái và độ sâu

### 16.1. Một đỉnh không có cạnh

Đầu vào chương trình ở mục 10:

~~~text
U 1 0
~~~

Đầu ra:

~~~text
parent: -1
preorder: 0
postorder: 0
tin: 0
tout: 1
~~~

Ca này kiểm tra việc vào rồi ra khỏi một frame không có cạnh, và tránh gọi `back()` sau khi stack đã rỗng.

### 16.2. Một đường dài

Với:

~~~text
U 4 3
0 1
1 2
2 3
~~~

ta có:

~~~text
parent: -1 0 1 2
preorder: 0 1 2 3
postorder: 3 2 1 0
tin: 0 1 2 3
tout: 7 6 5 4
~~~

Một đường lớn với \(n\) gần giới hạn đề là ca quan trọng để kiểm tra việc tránh độ sâu lời gọi. Kết quả mong đợi có thể được kiểm tra bằng các tính chất, không cần in một đầu ra khổng lồ để đọc bằng mắt:

- Có đúng \(n\) lần vào và \(n\) lần ra.
- Cha của \(i>0\) là \(i-1\) khi thứ tự cạnh tạo đường từ \(0\).
- Thứ tự ra là thứ tự đỉnh đảo ngược.
- Kích thước cây con tại \(i\) bằng \(n-i\) nếu chọn gốc \(0\).

### 16.3. Ngôi sao nhiều lá

Tâm \(0\) nối tất cả các đỉnh còn lại.

Ca này phân biệt hai nhu cầu:

- Stack đỉnh đơn giản có thể giữ nhiều lá đang chờ.
- Stack frame chỉ có nhánh gốc-lá trong lúc đi sâu, nhưng sức chứa đã reserve có thể lớn hơn.

Nó cũng phát hiện cài đặt quét lại danh sách kề từ đầu sau mỗi lần quay về cha.

### 16.4. Chu trình, khuyên và cạnh song song

Thêm các cạnh như:

~~~text
0 -- 1
1 -- 2
2 -- 0
1 -- 1
0 -- 1   (một cạnh khác)
~~~

Với mục tiêu duyệt:

- Mỗi đỉnh vẫn chỉ được vào một lần.
- Mỗi đỉnh vẫn chỉ được ra một lần.
- Mỗi bản ghi kề được xét một lần.
- Không lặp vô hạn.

Nếu một đỉnh liên tục được push, hãy kiểm tra việc đánh dấu trước push. Không cần loại khuyên hoặc cạnh lặp chỉ để traversal kết thúc đúng.

Nếu mục tiêu đã mở rộng sang phát hiện chu trình, cần kiểm tra thêm mã cạnh và quy tắc của loại đồ thị; bản duyệt đơn thuần không tự in kết luận chu trình.

### 16.5. Hình thoi có hướng

~~~text
D 4 4
0 1
1 3
0 2
2 3
~~~

Đầu ra:

~~~text
parent: -1 0 0 1
preorder: 0 1 3 2
postorder: 3 1 2 0
tin: 0 1 5 2
tout: 7 4 6 3
~~~

Khi \(2\) xét cung tới \(3\), đỉnh \(3\) đã hoàn tất. Cạnh này không tạo lời gọi mới và không phải cạnh quay về nhánh hoạt động.

Ca này giúp phát hiện cách mô phỏng sai trong đó mọi đỉnh đã thăm đều bị coi là đang hoạt động.

### 16.6. Nhiều cây hoặc nhiều phần không tới được nhau

Dùng một đồ thị có:

- Một thành phần là đường.
- Một thành phần là chu trình.
- Một số đỉnh cô lập.

Với vòng ngoài qua mọi đỉnh:

- Mọi đỉnh xuất hiện đúng một lần trong `preorder` và `postorder`.
- Mỗi gốc có `parent == -1`.
- Đồng hồ dùng đúng \(2n\) thời điểm.

Nếu chỉ duyệt từ một nguồn, hãy thay yêu cầu kiểm tra bằng “mọi đỉnh tới được từ nguồn”, không đòi tất cả \(n\) đỉnh phải xuất hiện.

## 17. Các điều kiện tự đối chiếu trên kết quả

Khi dùng chương trình stack frame ghi đầy đủ rừng DFS, có thể kiểm tra:

1. `preorder.size() == n` và `postorder.size() == n` khi duyệt toàn đồ thị.
2. Mỗi đỉnh xuất hiện đúng một lần trong mỗi thứ tự.
3. Với mọi đỉnh, `tin[u] < tout[u]`.
4. Các thời điểm vào/ra là \(2n\) giá trị phân biệt.
5. Với mọi đỉnh con có `parent[v] = u`:
   \[
   \operatorname{tin}[u]<\operatorname{tin}[v]
   <\operatorname{tout}[v]<\operatorname{tout}[u].
   \]
6. Mọi đỉnh trạng thái \(2\) sau khi toàn bộ vòng ngoài kết thúc.
7. Mỗi cặp khoảng thời gian của hai đỉnh hoặc lồng nhau, hoặc không giao nhau; không có kiểu chồng chéo:
   \[
   \operatorname{tin}[u]<\operatorname{tin}[v]
   <\operatorname{tout}[u]<\operatorname{tout}[v].
   \]
8. Sau mỗi gốc được xử lý hoàn toàn, stack rỗng.

Nếu một điều kiện sai, xem lại thời điểm push, pop, đánh dấu và tăng con trỏ cạnh trước khi tối ưu phần còn lại.

### 17.1. So với DFS đệ quy trên dữ liệu nhỏ

Để tự đối chiếu cách chuyển đổi:

- Dùng cùng danh sách kề.
- Dùng cùng thứ tự gốc.
- Cho bản đệ quy và bản frame ghi `parent`, `preorder`, `postorder`, `tin`, `tout`.
- So sánh các kết quả.

Chỉ dùng đồ thị nhỏ cho bản đệ quy đối chiếu. Mục đích là kiểm tra ngữ nghĩa của phép mô phỏng; không cần cố chạy bản đệ quy trên dữ liệu đường dài có nguy cơ vượt stack.

Với phiên bản stack đỉnh chỉ để đánh dấu, không bắt buộc cây cha hoặc thứ tự hoàn tất trùng bản đệ quy. Khi đó, đối chiếu tập đỉnh tới được hoặc kết quả mà bài toán thật sự yêu cầu.

### 17.2. Đo công việc thay vì đoán theo thời gian chạy

Có thể đếm trong quá trình tự luyện:

- Số lần phát hiện đỉnh.
- Số lần push và pop.
- Số bản ghi kề được xét.
- Số frame hoạt động lớn nhất.

Với bản frame chuẩn duyệt toàn đồ thị:

- Push \(n\) lần, pop \(n\) lần.
- Xét \(m\) bản ghi cho đồ thị có hướng.
- Xét \(2m\) bản ghi cho đồ thị vô hướng.

Nếu số lượt quét cạnh lớn hơn nhiều, có thể con trỏ bị đặt lại hoặc danh sách kề bị quét từ đầu nhiều lần.

Đừng kết luận một phiên bản luôn nhanh hơn phiên bản khác từ một ca rất nhỏ. Khi so hiệu năng, giữ cùng đầu vào, công việc đầu ra và cách biên dịch; tránh để thời gian in toàn bộ thứ tự che mất chi phí duyệt.

## 18. Đọc kết quả chấm để tìm lỗi đúng chỗ

| Biểu hiện | Câu hỏi cần kiểm tra |
|---|---|
| Runtime Error trên đường dài với đệ quy | Độ sâu lời gọi có thể bằng \(n\) không? Có cần chuyển sang frame? |
| DFS lặp vẫn Runtime Error | Có dùng `back()` khi rỗng, cha \(-1\), chỉ số sai hoặc tham chiếu hết hiệu lực không? |
| Lặp mãi ở một đỉnh | `next` có thật sự tăng trong frame đang lưu không? |
| Đỉnh xuất hiện nhiều lần | Có đánh dấu ngay lúc push không? |
| Bỏ sót nhánh | Frame cha có còn giữ cạnh kế tiếp sau khi con hoàn tất không? |
| Sai thời điểm ra | Có pop cha trước khi mọi con hoàn tất không? |
| Sai cây cha so với đệ quy | Có push và đánh dấu tất cả hàng xóm cùng lúc không? |
| Time Limit Exceeded trên ngôi sao | Có quét lại danh sách kề của tâm từ đầu sau mỗi lá không? |
| Time Limit Exceeded trên đồ thị thưa lớn | Có dùng ma trận kề hoặc tìm hàng xóm bằng cách quét toàn bộ cạnh không? |
| Memory Limit Exceeded | Có lưu frame dư thừa, sao chép đồ thị hoặc giữ các mảng không cần thiết không? |
| Sai tổng cây con | Có cộng dữ liệu của con trước khi con hoàn tất không? |
| Sai chỉ ở test thứ hai trở đi | Có khởi tạo lại stack, mảng trạng thái và kết quả không? |

Thay DFS đệ quy bằng lặp là một thay đổi triển khai có ý nghĩa. Nếu lời giải dùng đến thời điểm vào/ra, không nên chỉ kiểm tra rằng “mọi đỉnh đều được in”: điều đó chưa chứng minh các bất biến mà phần sau của thuật toán cần.

## 19. Bài tập tự luyện

### Bài 1 — Nhận diện phiên bản cần dùng

Chọn stack đỉnh đơn giản, stack frame, hoặc một cách xử lý hai pha phù hợp:

1. Đếm số ô trong vùng đất liền của một lưới.
2. Ghi đúng thứ tự hoàn tất của DFS đệ quy với danh sách kề đã cho.
3. Tính tổng trọng số cây con trong một cây.
4. Phát hiện cạnh quay về nhánh DFS trong đồ thị có hướng.
5. Kiểm tra những đỉnh nào tới được từ một nguồn.

Giải thích theo dữ liệu cần lưu, không chỉ nêu tên phiên bản.

### Bài 2 — Mô phỏng frame

Cây có các cạnh, thêm theo thứ tự:

~~~text
0 -- 1
0 -- 2
2 -- 3
~~~

Bắt đầu tại \(0\), danh sách kề giữ thứ tự thêm.

1. Viết `preorder` và `postorder`.
2. Viết `parent`.
3. Gán `tin`, `tout` theo đồng hồ tăng ở cả lúc vào lẫn lúc ra.

### Bài 3 — Tìm lỗi trong frame

Xét:

~~~cpp
Frame f = st.back();
if (f.next < adj[f.u].size()) {
    int v = adj[f.u][f.next];
    ++f.next;
    if (!visited[v]) {
        visited[v] = true;
        st.push_back({v, 0});
    }
}
~~~

1. Vì sao con trỏ của frame thật có thể không thay đổi?
2. Nếu cạnh đầu dẫn tới đỉnh đã thăm, vòng lặp có tiến được không?
3. Sửa cách lấy và tăng con trỏ mà không giữ một tham chiếu qua `push_back`.

### Bài 4 — Thứ tự pop và cây cha

Đồ thị tam giác có danh sách kề của \(0\) là \([1,2]\). Ta muốn thứ tự lấy ra bắt đầu \(0,1,2\), nên push \(2\) rồi \(1\), đánh dấu cả hai lúc push.

1. Cây cha của phiên bản này có nhất thiết giống DFS đệ quy không?
2. Vì sao `parent[2]` có thể bằng \(0\) thay vì \(1\)?
3. Phiên bản đó có còn dùng được để kiểm tra khả năng tới không?

### Bài 5 — Bộ nhớ đang dùng và sức chứa

Một vector frame gọi `reserve(200000)`, sau đó trong lúc duyệt một ngôi sao chỉ có tối đa hai frame đang hoạt động.

1. Có thể nói vector chỉ cấp phát chỗ cho hai frame không?
2. `pop_back()` có tự giảm `capacity()` về số phần tử đang có không?
3. Cận bộ nhớ phụ xấu nhất theo \(n\) là gì?

### Bài 6 — Công việc sau con

Trên cây gốc \(0\), mỗi đỉnh có trọng số. Muốn tính tổng trọng số cây con:

1. Vì sao không được cộng giá trị chưa hoàn tất của con ngay khi push con?
2. Nêu hai thời điểm hoặc hai cách phù hợp để cộng.
3. Nếu đầu vào là đồ thị có chu trình, kết quả trên cây DFS có đồng nghĩa tổng các đỉnh tới được trong đồ thị gốc không?

## 20. Hướng dẫn tự đối chiếu bài tập

### Bài 1

1. Stack đỉnh đơn giản đủ nếu chỉ đếm vùng; cần đánh dấu đúng lúc push và sinh hàng xóm hợp lệ.
2. Dùng stack frame để giữ đúng cạnh kế tiếp và thời điểm trả khỏi lời gọi.
3. Có thể dùng frame để cộng khi con hoàn tất, hoặc tạo thứ tự cha-trước-con rồi xử lý đảo.
4. Dùng frame và trạng thái \(0,1,2\), vì cần một nhánh hoạt động thật.
5. Stack đỉnh đơn giản đủ; không cần thứ tự hoàn tất.

### Bài 2

~~~text
preorder: 0 1 2 3
postorder: 1 3 2 0
parent: -1 0 0 2
tin: 0 1 3 4
tout: 7 2 6 5
~~~

Đỉnh \(1\) được vào và ra hoàn toàn trước khi \(2\) được vào. Sau khi \(3\) hoàn tất, \(2\) mới hoàn tất, rồi tới \(0\).

### Bài 3

`f` là bản sao của frame. Tăng `f.next` không tăng `st.back().next`. Cạnh đầu có thể bị xét lại mãi.

Cách sửa phần lấy cạnh:

~~~cpp
int u = st.back().u;
int v = adj[u][st.back().next];
++st.back().next;
~~~

Sau đó mới kiểm tra trạng thái và push con. Phải có nhánh pop khi `next` đã đạt cuối danh sách kề, như khung đầy đủ.

### Bài 4

Không nhất thiết giống. Cả \(1\) và \(2\) đã được phát hiện trực tiếp từ \(0\) trước khi \(1\) quét cạnh đến \(2\), nên cha của \(2\) đã là \(0\).

Tập đỉnh tới được vẫn được xác định đúng. Nhưng cây cha và ý nghĩa “đang ở trên nhánh đệ quy” không được bảo toàn.

### Bài 5

Không. `reserve(200000)` yêu cầu sức chứa ít nhất \(200\,000\) phần tử. Hai frame đang hoạt động nói về `size()` tại thời điểm đó, không phải dung lượng đã dự trữ.

`pop_back()` không tự thu nhỏ capacity. Cận bộ nhớ phụ xấu nhất của cách lưu frame và các mảng vẫn là \(O(n)\).

### Bài 6

Khi push con, các hậu duệ của nó có thể chưa được duyệt nên tổng của nó chưa đầy đủ.

Có thể:

- Cộng tổng của con lên cha khi frame con hoàn tất.
- Hoặc duyệt lấy thứ tự cha-trước-con, rồi xử lý ngược trên cây.

Trên đồ thị có chu trình, kết quả cộng theo cây DFS chỉ là tổng trên cây con được chọn, không tự là tổng tất cả đỉnh tới được của mỗi đỉnh trong đồ thị gốc.

## 21. Quy trình chuyển một DFS đệ quy sang lặp

1. **Viết rõ công việc lúc vào đỉnh.**
2. **Liệt kê những biến cần giữ khi đi sâu:** đỉnh, cạnh kế tiếp, kết quả tạm và dữ liệu cần khôi phục.
3. **Phân biệt công việc trước con, sau con và lúc ra đỉnh.**
4. **Chọn cài đặt:** stack đỉnh nếu chỉ cần phủ; frame nếu cần đúng thời điểm; hai pha nếu bài trên cây chỉ cần con-trước-cha.
5. **Đánh dấu đúng lúc phát hiện, trước khi push.**
6. **Lưu và tăng con trỏ cạnh:** không quét lại từ đầu sau mỗi lần con kết thúc.
7. **Không giữ tham chiếu vào vector qua một lần push hoặc pop có thể làm nó hết hiệu lực.**
8. **Bao phủ phạm vi cần thiết:** một nguồn hay toàn bộ rừng.
9. **Tính thời gian và bộ nhớ:** mục tiêu tuyến tính phải bao gồm cả cách tìm hàng xóm và các bản sao dữ liệu.
10. **Đối chiếu ngữ nghĩa cần giữ:** tập đỉnh, cây cha, thứ tự vào/ra hoặc kết quả quy hoạch động.
11. **Thử cả độ sâu lớn và độ rộng lớn:** đường dài kiểm tra độ sâu, ngôi sao kiểm tra công việc chờ và quét lặp.
12. **In đúng yêu cầu của đề, bỏ đầu ra quan sát khi nộp.**

DFS lặp hiệu quả khi stack tường minh lưu đúng công việc mà đệ quy đã lưu. Với bài chỉ cần tới được, một stack đỉnh là đủ; với bài dựa vào thời điểm hoàn tất hoặc trạng thái nhánh, frame giữ vị trí cạnh kế tiếp giúp mô phỏng đúng mà không phụ thuộc vào độ sâu ngăn xếp lời gọi.
