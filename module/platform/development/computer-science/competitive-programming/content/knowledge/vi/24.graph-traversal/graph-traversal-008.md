# Phát hiện chu trình và kiểm tra đồ thị hai phía

## 1. Hai câu hỏi cần phân biệt

Trong một bài lập trình thi đấu, ta có thể cần trả lời:

1. **Đồ thị có chu trình hay không?**
2. **Có thể chia các đỉnh thành hai nhóm sao cho mọi cạnh nối hai nhóm khác nhau hay không?**

Câu thứ hai chính là kiểm tra đồ thị **hai phía**. Hai câu hỏi có liên quan nhưng không đồng nhất:

- Một cây không có chu trình và luôn là đồ thị hai phía.
- Chu trình bốn đỉnh có chu trình nhưng vẫn hai phía.
- Chu trình ba đỉnh có chu trình và không hai phía.

Muốn chọn đúng thuật toán, trước hết phải xác định đồ thị có hướng hay vô hướng, có cho khuyên và cạnh song song hay không, và đề chỉ yêu cầu kết luận hay còn yêu cầu in một minh chứng.

Bài học này tập trung vào:

- Phát hiện chu trình trong đồ thị vô hướng và có hướng.
- Dùng trạng thái DFS để phân biệt cạnh gây chu trình với cạnh thông thường.
- Dùng BFS tô hai màu để kiểm tra đồ thị hai phía.
- Hiểu và sử dụng quan hệ giữa tính hai phía và chu trình lẻ.
- Cài đặt không đệ quy cho đồ thị lớn, đánh giá thời gian, bộ nhớ và tự tạo ca đối chiếu.

## 2. Quy ước về chu trình và loại đồ thị

### 2.1. Đồ thị vô hướng và có hướng

Một chu trình vô hướng có thể đi qua các cạnh mà không phải tuân theo chiều. Ví dụ:

~~~text
0 -- 1
|    |
3 -- 2
~~~

Dãy khép kín `0 -> 1 -> 2 -> 3 -> 0` là một chu trình.

Trong đồ thị có hướng, mọi bước phải đi đúng chiều cạnh. Nếu có:

~~~text
0 -> 1 -> 2
 \------> 2
~~~

thì không có chu trình có hướng. Dù hình vẽ bỏ mũi tên tạo một tam giác, không có đường có hướng nào quay về điểm xuất phát.

Vì vậy, phép kiểm tra chu trình phải dùng đúng loại đồ thị. Không được coi một kết luận cho đồ thị bỏ hướng là kết luận cho chu trình có hướng.

### 2.2. Đồ thị đơn, khuyên và cạnh song song

Trong đồ thị vô hướng đơn:

- Không có khuyên `u -- u`.
- Không có hai cạnh khác nhau cùng nối một cặp đỉnh.
- Chu trình có ít nhất ba cạnh.

Trong bài học này, khi cho phép đa đồ thị, dùng quy ước:

- Khuyên là chu trình dài \(1\).
- Hai cạnh vô hướng khác nhau cùng nối `u` với `v` tạo chu trình dài \(2\).
- Một chu trình không dùng lại cùng một cạnh; các đỉnh không lặp, trừ đỉnh đầu cũng là đỉnh cuối.

Nếu đề chỉ định nghĩa chu trình có ít nhất ba đỉnh, phải làm theo định nghĩa của đề. Các chương trình ở phần phát hiện chu trình dùng quy ước cho đa đồ thị nêu trên.

Trong đồ thị có hướng:

- Khuyên `u -> u` là chu trình dài \(1\).
- Hai cạnh ngược chiều `u -> v` và `v -> u` tạo chu trình dài \(2\).
- Hai bản sao cùng chiều `u -> v` không tự tạo chu trình.

### 2.3. Chu trình không phải là mọi hành trình đi rồi quay lại

Trong cây vô hướng có cạnh `u -- v`, ta có thể đi:

~~~text
u -> v -> u
~~~

nhưng hai lần đi đều dùng cùng một cạnh vô hướng. Đây không phải chu trình theo quy ước không lặp cạnh.

Chi tiết này giải thích vì sao khi DFS đồ thị vô hướng, phải bỏ qua **cạnh đã đưa ta từ cha đến con**. Nếu không bỏ qua, mọi cạnh cây đều bị hiểu nhầm là một chu trình.

### 2.4. Tính hai phía được định nghĩa theo hai đầu mút

Đồ thị vô hướng \(G=(V,E)\) là hai phía nếu tồn tại hai tập rời nhau \(A,B\) sao cho:

\[
V=A\cup B,\qquad
\forall \{u,v\}\in E:\ u\in A,\ v\in B
\text{ hoặc ngược lại}.
\]

Một tập có thể rỗng. Đỉnh cô lập có thể đặt vào bất kỳ phía nào. Với đồ thị rỗng, hai tập rỗng thỏa định nghĩa.

Cách diễn đạt tương đương: tô mỗi đỉnh bằng màu \(0\) hoặc \(1\), sao cho hai đầu của mọi cạnh có màu khác nhau.

Khuyên khiến điều kiện không thể thỏa, vì cùng một đỉnh không thể khác màu với chính nó. Cạnh song song không tạo thêm ràng buộc màu mới: chúng vẫn chỉ yêu cầu hai đầu khác màu.

## 3. Mô hình dữ liệu và mã cạnh

Các đỉnh được đánh số từ \(0\) đến \(n-1\).

Với phát hiện chu trình vô hướng có thể chứa cạnh song song, nên gán mỗi cạnh một mã riêng:

~~~cpp
struct Edge {
    int to;
    int id;
};

vector<vector<Edge>> adj(n);
~~~

Khi đọc cạnh vô hướng số `id` giữa `u` và `v`:

~~~cpp
adj[u].push_back({v, id});
adj[v].push_back({u, id});
~~~

Hai bản ghi này đại diện cho **cùng một cạnh**. Hai cạnh song song có mã khác nhau, dù cùng hai đầu mút.

Với cạnh có hướng, chỉ thêm:

~~~cpp
adj[u].push_back({v, id});
~~~

Nếu chỉ kiểm tra hai phía, danh sách kề `vector<vector<int>>` thường đủ vì không cần phân biệt mã cạnh. Cạnh lặp vẫn được xét và không làm sai kết luận.

Khi đề dùng chỉ số từ \(1\) đến \(n\), có thể trừ \(1\) ngay lúc đọc rồi cộng \(1\) khi in. Đừng trộn hai hệ chỉ số giữa mảng cha, màu và danh sách kề.

## 4. Chu trình vô hướng: tại sao phải bỏ đúng cạnh cha?

### 4.1. Ý tưởng cơ bản

Khi DFS đi từ `u` qua một cạnh đến `v`:

- Nếu `v` chưa thăm, cạnh đó trở thành cạnh cây DFS.
- Nếu `v` đã thăm và cạnh đang xét không phải cạnh cây đã đưa `u` từ cha đến, ta đã tìm thấy một cấu trúc khép kín.

Trong một đồ thị vô hướng đơn, người ta thường viết:

~~~cpp
if (v == parent[u]) {
    continue;
}
~~~

Cách này bỏ qua mọi cạnh về đỉnh cha. Nó phù hợp với giả thiết không có cạnh song song, nhưng không đủ cho đa đồ thị.

### 4.2. Phản ví dụ với hai cạnh song song

Có hai đỉnh \(0,1\) và hai cạnh khác nhau:

~~~text
Cạnh 0: 0 -- 1
Cạnh 1: 0 -- 1
~~~

DFS đi từ \(0\) sang \(1\) bằng cạnh \(0\). Khi đang ở \(1\):

- Bản ghi ngược của cạnh \(0\) cần bỏ qua.
- Cạnh \(1\) về \(0\) là một cạnh khác và tạo chu trình dài \(2\).

Nếu bỏ qua theo `v == parent[u]`, chương trình bỏ cả hai cạnh và kết luận sai rằng không có chu trình.

Cách đúng là lưu `parentEdge[u]` rồi bỏ đúng mã cạnh:

~~~cpp
if (edge.id == parentEdge[u]) {
    continue;
}
~~~

Khuyên cũng được xử lý tự nhiên: khi ở `u`, cạnh `u -- u` gặp ngay một đỉnh đang trên nhánh DFS, nên có chu trình dài \(1\).

### 4.3. Chỉ kết luận hay dựng chu trình?

Với đồ thị vô hướng, mảng đã thăm cùng mã cạnh cha đủ cho nhiều cách cài đặt chỉ trả lời có hoặc không.

Khi cần dựng lại chu trình, dùng ba trạng thái DFS rõ ràng sẽ thuận tiện hơn:

| Trạng thái | Ý nghĩa |
|---|---|
| `0` | Chưa được phát hiện |
| `1` | Đang nằm trên nhánh DFS hoạt động |
| `2` | Đã xét xong mọi cạnh đi ra |

Nếu đang ở `u` và gặp cạnh không phải cạnh cha đến một đỉnh `v` có trạng thái `1`, `v` là tổ tiên của `u` trên nhánh DFS, hoặc chính `u` trong trường hợp khuyên.

Đường trong cây từ `v` đến `u` cùng cạnh vừa gặp tạo thành chu trình. Mã cạnh giúp bảo đảm trong trường hợp vô hướng ta không dùng lại cạnh cha hai lần.

## 5. Chu trình có hướng: “đã thăm” chưa đủ

### 5.1. Đồ thị không có chu trình vẫn có thể có cạnh tới đỉnh đã thăm

Xét:

~~~text
0 -> 1 -> 3
 \-> 2 -> 3
~~~

Nếu DFS đi hết nhánh qua \(1\) trước, đỉnh \(3\) đã hoàn tất khi ta xét cạnh `2 -> 3`. Cạnh đó không tạo chu trình: không có đường có hướng từ \(3\) quay lại \(2\).

Vì vậy, quy tắc “gặp đỉnh đã thăm thì có chu trình” sai với đồ thị có hướng.

### 5.2. Cạnh đến trạng thái `1` mới tạo chu trình trực tiếp

Giữ ba trạng thái:

- `0`: chưa phát hiện.
- `1`: đang trên nhánh DFS.
- `2`: đã hoàn tất.

Khi xét cạnh có hướng `u -> v`:

- `state[v] == 0`: đi sâu vào `v`.
- `state[v] == 1`: có chu trình.
- `state[v] == 2`: cạnh này không tự chứng minh có chu trình; tiếp tục xét các cạnh khác.

Nếu `v` đang trên nhánh DFS, đã có một đường cây có hướng từ `v` đến `u`. Thêm cạnh `u -> v` tạo:

\[
v\leadsto u\to v.
\]

Đây là một chu trình có hướng.

### 5.3. Không bỏ cạnh về đỉnh cha trong đồ thị có hướng

Xét hai cạnh:

~~~text
0 -> 1
1 -> 0
~~~

Cạnh `1 -> 0` chính là cạnh đóng chu trình. Nếu áp dụng quy tắc bỏ cạnh cha của đồ thị vô hướng, ta sẽ bỏ mất nó.

Trong đồ thị có hướng, mỗi bản ghi là một cung độc lập. Không có bản ghi ngược được tự động thêm chỉ để biểu diễn cùng một cạnh, nên không dùng phép bỏ cạnh cha như trong đồ thị vô hướng.

## 6. Vì sao cách phát hiện bằng DFS là đầy đủ?

### 6.1. Với đồ thị có hướng

Nếu gặp cạnh từ đỉnh đang hoạt động `u` đến đỉnh đang hoạt động `v`, đường từ `v` đến `u` trong cây DFS nối với cạnh đó tạo chu trình. Đây là chiều “phát hiện thì thật sự có”.

Ở chiều ngược lại, giả sử đồ thị có một chu trình có hướng. Chọn đỉnh trên chu trình được DFS phát hiện sớm nhất. Khi xử lý nó, việc duyệt các cạnh có thể đi dọc chu trình để đến các đỉnh còn lại. Trước khi nhánh hoạt động chứa chu trình được kết thúc hoàn toàn, một cạnh sẽ quay về một đỉnh còn đang hoạt động. Vì thế DFS phát hiện cạnh đến trạng thái `1`.

Một cách nhìn khác: nếu DFS không có cạnh quay về nhánh hoạt động, thứ tự hoàn tất đảo ngược cho một thứ tự topo; đồ thị có thứ tự topo không thể chứa chu trình có hướng.

### 6.2. Với đồ thị vô hướng

Cạnh cây DFS đưa một đỉnh mới vào nhánh. Nếu mọi cạnh khác đều chỉ là bản ghi ngược của đúng cạnh cha, mỗi thành phần chỉ có cấu trúc cây nên không thể có chu trình.

Nếu có một cạnh khác nối hai đỉnh đã được nối bởi đường trong cây DFS, cạnh ấy tạo chu trình. Trong DFS thực sự trên đồ thị vô hướng, một cạnh không thuộc cây nối tổ tiên với hậu duệ; khi được xét từ hậu duệ về tổ tiên đang hoạt động, thuật toán phát hiện được nó.

Lập luận này cần bỏ đúng cạnh cha bằng mã cạnh. Với hai cạnh song song, chỉ một cạnh thuộc cây; cạnh còn lại là cạnh đóng chu trình.

### 6.3. Phải xét mọi thành phần

Đồ thị có thể không liên thông. Chu trình có thể nằm hoàn toàn ở một thành phần không chứa đỉnh \(0\).

Do đó, khung ngoài phải là:

~~~cpp
for (int start = 0; start < n; ++start) {
    if (state[start] == 0) {
        // Khởi động DFS tại start.
    }
}
~~~

Chỉ chạy từ một đỉnh giải quyết câu hỏi “có chu trình trong phần duyệt được từ đỉnh này không”, chứ chưa trả lời cho toàn bộ đồ thị.

## 7. DFS không đệ quy và chương trình tìm một chu trình

### 7.1. Vì sao một stack chứa đỉnh đơn thuần có thể chưa đủ?

Với DFS đệ quy, mỗi lời gọi nhớ được:

- Đỉnh hiện tại.
- Cạnh nào trong danh sách kề sẽ được xét tiếp.
- Thời điểm lời gọi của đỉnh con kết thúc.

Nếu muốn mô phỏng đúng trạng thái “đang trên nhánh DFS”, stack tường minh cũng phải giữ thông tin tương ứng.

Một lỗi phổ biến là lấy một đỉnh ra, đưa tất cả hàng xóm vào stack, rồi coi mọi đỉnh trong stack đều là tổ tiên đang hoạt động. Các phần tử đó có thể gồm nhiều nhánh chưa bắt đầu; chúng không tạo thành một đường tổ tiên duy nhất. Khi ấy, phép kiểm tra `state[v] == 1` không còn có ý nghĩa như chứng minh.

Ta dùng frame:

~~~cpp
struct Frame {
    int u;
    size_t next;
};
~~~

`next` là chỉ số cạnh tiếp theo cần xét tại `u`. Chỉ đi sâu vào một đỉnh con tại một thời điểm; khi đỉnh con hoàn tất mới tiếp tục frame của cha.

Cách này tránh phụ thuộc vào độ sâu stack đệ quy. Với một đường dài \(200\,000\) đỉnh, DFS đệ quy có nguy cơ vượt giới hạn stack dù độ phức tạp thuật toán vẫn là tuyến tính.

### 7.2. Chương trình hỗ trợ cả hai loại đồ thị

Đầu vào:

~~~text
type n m
u1 v1
u2 v2
...
um vm
~~~

Trong đó:

- `type` là `U` cho đồ thị vô hướng, `D` cho đồ thị có hướng.
- \(1\le n\le200\,000\), \(0\le m\le300\,000\).
- Đỉnh từ \(0\) đến \(n-1\).
- Có thể có khuyên và cạnh song song.
- Đầu vào được bảo đảm hợp lệ.

Đầu ra:

- `NO CYCLE` nếu không có chu trình.
- Nếu có, in `CYCLE k` với \(k\) là số cạnh, rồi in dãy \(k+1\) đỉnh có đỉnh đầu lặp lại ở cuối.

~~~cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Edge {
    int to;
    int id;
};

struct Frame {
    int u;
    size_t next;
};

vector<int> find_cycle(const vector<vector<Edge>>& adj, bool undirected) {
    int n = static_cast<int>(adj.size());
    vector<int> state(n, 0);
    vector<int> parent(n, -1);
    vector<int> parentEdge(n, -1);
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

            Edge e = adj[u][st.back().next];
            ++st.back().next;
            int v = e.to;

            if (undirected && e.id == parentEdge[u]) {
                continue;
            }

            if (state[v] == 0) {
                parent[v] = u;
                parentEdge[v] = e.id;
                state[v] = 1;
                st.push_back({v, 0});
            } else if (state[v] == 1) {
                // v là tổ tiên của u hoặc chính u.
                vector<int> cycle;
                for (int x = u; x != v; x = parent[x]) {
                    cycle.push_back(x);
                }
                cycle.push_back(v);
                reverse(cycle.begin(), cycle.end());
                cycle.push_back(v);
                return cycle;
            }
        }
    }

    return {};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    char type;
    int n, m;
    cin >> type >> n >> m;
    bool undirected = (type == 'U');

    vector<vector<Edge>> adj(n);
    for (int id = 0; id < m; ++id) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back({v, id});
        if (undirected) {
            adj[v].push_back({u, id});
        }
    }

    vector<int> cycle = find_cycle(adj, undirected);
    if (cycle.empty()) {
        cout << "NO CYCLE\n";
        return 0;
    }

    cout << "CYCLE " << cycle.size() - 1 << '\n';
    for (size_t i = 0; i < cycle.size(); ++i) {
        if (i != 0) {
            cout << ' ';
        }
        cout << cycle[i];
    }
    cout << '\n';
    return 0;
}
~~~

Lưu ý các chi tiết:

- Cạnh được lấy ra thành biến cục bộ trước khi push frame mới, tránh giữ tham chiếu vào phần tử của vector stack qua một lần vector cấp phát lại.
- Trạng thái `2` chỉ được gán khi đã xét xong toàn bộ danh sách kề.
- Đồ thị vô hướng bỏ đúng `parentEdge[u]`.
- Đồ thị có hướng không bỏ cạnh về cha.
- Khi phát hiện chu trình, chương trình kết thúc tìm kiếm ngay; không cố in toàn bộ các chu trình.

### 7.3. Dựng lại chu trình theo chiều đúng

Giả sử gặp cạnh `u -> v`, trong đó `v` đang trên nhánh DFS. Mảng cha cho đường:

~~~text
v -> ... -> u
~~~

Khi lần ngược từ `u` về `v`, ta thu được thứ tự ngược. Sau khi đảo và thêm lại `v` ở cuối:

~~~text
v -> ... -> u -> v
~~~

Với đồ thị có hướng, các cạnh cây đều đi từ cha sang con, còn cạnh vừa phát hiện đi từ `u` về `v`, nên dãy theo đúng chiều.

Với khuyên tại `u`, vòng lần cha không chạy; kết quả là `[u,u]`, có một cạnh.

Với hai cạnh vô hướng song song, đường cây có một cạnh và cạnh đóng là một cạnh khác; kết quả có dạng `[u,v,u]`, có hai cạnh. Dãy đỉnh đủ để minh họa tồn tại chu trình, nhưng nếu đề yêu cầu chỉ rõ từng cạnh trong đa đồ thị, phải lưu và in thêm mã cạnh.

### 7.4. Ví dụ chu trình có hướng

~~~text
D 4 4
0 1
1 2
2 0
2 3
~~~

Đầu ra theo thứ tự duyệt:

~~~text
CYCLE 3
0 1 2 0
~~~

Đồ thị sau có cạnh tới đỉnh đã hoàn tất nhưng không có chu trình:

~~~text
D 4 4
0 1
1 3
0 2
2 3
~~~

Đầu ra:

~~~text
NO CYCLE
~~~

### 7.5. Ví dụ cạnh song song vô hướng

~~~text
U 2 2
0 1
0 1
~~~

Đầu ra:

~~~text
CYCLE 2
0 1 0
~~~

Nếu thay phép bỏ cạnh theo mã bằng phép bỏ mọi hàng xóm bằng đỉnh cha, ca này có thể bị bỏ sót.

## 8. Một lựa chọn khác cho chu trình có hướng: Kahn

Nếu chỉ cần biết đồ thị có hướng có chu trình hay không và cũng cần thứ tự topo, có thể dùng thuật toán Kahn:

1. Tính bán bậc vào `indegree[v]`.
2. Đưa mọi đỉnh có bán bậc vào \(0\) vào hàng đợi.
3. Lấy `u` ra, giảm bán bậc vào của các đỉnh có cạnh đi từ `u`.
4. Đỉnh nào giảm về \(0\) thì đưa vào hàng đợi.
5. Đếm số đỉnh đã lấy ra.

Nếu lấy ra được đúng \(n\) đỉnh, đồ thị không có chu trình có hướng. Nếu còn đỉnh chưa được lấy ra, đồ thị có chu trình có hướng.

~~~cpp
vector<int> indegree(n, 0);
for (int u = 0; u < n; ++u) {
    for (int v : adj[u]) {
        ++indegree[v];
    }
}

queue<int> q;
for (int v = 0; v < n; ++v) {
    if (indegree[v] == 0) {
        q.push(v);
    }
}

int removed = 0;
while (!q.empty()) {
    int u = q.front();
    q.pop();
    ++removed;

    for (int v : adj[u]) {
        if (--indegree[v] == 0) {
            q.push(v);
        }
    }
}

bool has_cycle = (removed != n);
~~~

Đoạn này dùng danh sách kề chứa `int` và cần `#include <queue>`. Mỗi cạnh song song phải được tính và giảm bán bậc vào riêng.

Không kết luận rằng **mọi** đỉnh còn lại đều nằm trên một chu trình. Ví dụ có chu trình `0 -> 1 -> 0` và cạnh `1 -> 2`: đỉnh \(2\) cũng không được lấy ra, dù nó không nằm trên chu trình nào.

Kahn cho kết luận tuyến tính và thứ tự topo khi tồn tại. DFS ba trạng thái thuận tiện hơn khi cần dựng trực tiếp một chu trình. Không áp dụng nguyên xi tiêu chuẩn bán bậc vào này cho đồ thị vô hướng.

## 9. Kiểm tra đồ thị hai phía bằng BFS tô màu

### 9.1. Ràng buộc cục bộ

Với mỗi cạnh vô hướng \(\{u,v\}\), cần:

\[
\operatorname{color}[v]
=
1-\operatorname{color}[u].
\]

Khởi tạo mọi màu là \(-1\), nghĩa là chưa tô. Với mỗi thành phần chưa xử lý, chọn một đỉnh làm gốc và tô màu \(0\).

Khi lấy `u` khỏi hàng đợi:

- Nếu hàng xóm `v` chưa tô, tô `color[v] = color[u] ^ 1` rồi đưa vào hàng đợi.
- Nếu `v` đã tô cùng màu với `u`, không thể hai phía.
- Nếu `v` đã tô khác màu, cạnh này thỏa ràng buộc.

### 9.2. Màu chính là tính chẵn lẻ của độ sâu

Nếu gốc có màu \(0\), ta có:

\[
\operatorname{color}[v]
=
\operatorname{dist}_{\text{gốc}}(v)\bmod2.
\]

Mỗi cạnh cây BFS làm độ sâu tăng một, nên màu đổi giữa \(0\) và \(1\).

Tuy nhiên, không đủ chỉ tô theo cạnh cây rồi bỏ qua các cạnh còn lại. Cạnh không thuộc cây có thể nối hai đỉnh cùng màu và tạo mâu thuẫn. Phải xét mọi cạnh trong danh sách kề.

### 9.3. Các thành phần được đổi màu độc lập

Nếu một thành phần được tô hợp lệ, đổi toàn bộ màu \(0\leftrightarrow1\) trong thành phần vẫn hợp lệ. Đồ thị không liên thông có thể có nhiều cách phân hoạch hợp lệ vì mỗi thành phần được chọn hướng màu riêng.

Đỉnh cô lập có thể mang màu nào cũng được. Vì vậy, khi đề chỉ yêu cầu một phân hoạch bất kỳ, không so cứng toàn bộ dãy màu với một đáp án mẫu duy nhất.

Nếu chỉ bắt đầu BFS từ đỉnh \(0\), một tam giác nằm ở thành phần khác sẽ bị bỏ qua. Cần vòng ngoài xét mọi đỉnh chưa tô.

## 10. Vì sao hai phía tương đương với không có chu trình lẻ?

Mệnh đề này áp dụng cho **đồ thị vô hướng**:

> Đồ thị là hai phía khi và chỉ khi nó không chứa chu trình có số cạnh lẻ.

### 10.1. Nếu tô được hai màu thì mọi chu trình đều chẵn

Đi dọc một chu trình, màu phải đổi sau mỗi cạnh:

~~~text
0 -> 1 -> 0 -> 1 -> ...
~~~

Sau một số cạnh chẵn, màu quay về màu ban đầu. Sau một số cạnh lẻ, màu khác màu ban đầu. Nhưng chu trình kết thúc tại chính đỉnh xuất phát nên màu cuối phải là màu đầu.

Vì vậy, mọi chu trình trong đồ thị hai phía đều có độ dài chẵn. Một chu trình lẻ là minh chứng đủ để kết luận không hai phía.

Khuyên dài \(1\) là trường hợp lẻ ngắn nhất và gây mâu thuẫn ngay.

### 10.2. Nếu BFS gặp hai đỉnh cùng màu nối nhau thì có chu trình lẻ

Giả sử BFS gặp cạnh \(\{u,v\}\) với:

\[
\operatorname{color}[u]=\operatorname{color}[v].
\]

Hai đỉnh thuộc cùng một cây BFS và có độ sâu cùng tính chẵn lẻ. Gọi \(w\) là tổ tiên chung thấp nhất của chúng trong cây BFS.

Đường cây từ \(u\) đến \(v\) qua \(w\) có số cạnh:

\[
\operatorname{depth}[u]
+\operatorname{depth}[v]
-2\operatorname{depth}[w].
\]

Biểu thức này chẵn vì hai độ sâu đầu cùng tính chẵn lẻ. Thêm cạnh \(\{u,v\}\), ta được chu trình có độ dài:

\[
\operatorname{depth}[u]
+\operatorname{depth}[v]
-2\operatorname{depth}[w]+1,
\]

là số lẻ.

Khi dựng minh chứng, cần bỏ phần đường cha chung phía trên \(w\). Chỉ ghép đường từ \(u\) về gốc với đường từ gốc đến \(v\) có thể lặp lại các đỉnh, tạo một hành trình khép kín không phải chu trình đơn.

### 10.3. Nếu không gặp mâu thuẫn thì màu là một phân hoạch hợp lệ

BFS kiểm tra mọi cạnh. Nếu mọi cạnh đều nối hai màu khác nhau, đặt:

\[
A=\{v:\operatorname{color}[v]=0\},\qquad
B=\{v:\operatorname{color}[v]=1\}.
\]

Hai tập này thỏa định nghĩa hai phía.

Do đó, thuật toán cho một trong hai loại minh chứng:

- Dãy màu hợp lệ nếu đồ thị hai phía.
- Một chu trình lẻ nếu đồ thị không hai phía.

Một chu trình chẵn không chứng minh đồ thị hai phía, vì thành phần khác hoặc một phần khác trong cùng thành phần vẫn có thể chứa chu trình lẻ.

## 11. Chương trình C++17 kiểm tra hai phía và in minh chứng

### 11.1. Đầu vào và đầu ra

Đồ thị vô hướng, đỉnh từ \(0\) đến \(n-1\):

~~~text
n m
u1 v1
...
um vm
~~~

Giả sử \(1\le n\le200\,000\), \(0\le m\le300\,000\), đầu vào hợp lệ. Chương trình cho phép khuyên và cạnh song song.

Nếu hai phía:

~~~text
YES
color[0] color[1] ... color[n-1]
~~~

Nếu không hai phía:

~~~text
NO k
v0 v1 ... vk
~~~

Trong đó \(k\) lẻ, `v0 == vk`, và dãy biểu diễn một chu trình lẻ gồm \(k\) cạnh.

### 11.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

vector<int> build_odd_cycle(int u, int v,
                            const vector<int>& parent,
                            const vector<int>& depth) {
    int a = u;
    int b = v;
    vector<int> left, right;

    while (depth[a] > depth[b]) {
        left.push_back(a);
        a = parent[a];
    }
    while (depth[b] > depth[a]) {
        right.push_back(b);
        b = parent[b];
    }

    while (a != b) {
        left.push_back(a);
        right.push_back(b);
        a = parent[a];
        b = parent[b];
    }

    // a == b là tổ tiên chung thấp nhất trên hai đường cha.
    left.push_back(a);
    reverse(right.begin(), right.end());
    left.insert(left.end(), right.begin(), right.end());

    // Đóng chu trình bằng cạnh v -- u gây mâu thuẫn màu.
    left.push_back(u);
    return left;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<int>> adj(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    vector<int> color(n, -1);
    vector<int> parent(n, -1);
    vector<int> depth(n, 0);
    vector<int> odd_cycle;
    queue<int> q;

    for (int start = 0; start < n && odd_cycle.empty(); ++start) {
        if (color[start] != -1) {
            continue;
        }

        color[start] = 0;
        depth[start] = 0;
        parent[start] = -1;
        q.push(start);

        while (!q.empty() && odd_cycle.empty()) {
            int u = q.front();
            q.pop();

            for (int v : adj[u]) {
                if (color[v] == -1) {
                    color[v] = color[u] ^ 1;
                    parent[v] = u;
                    depth[v] = depth[u] + 1;
                    q.push(v);
                } else if (color[v] == color[u]) {
                    odd_cycle = build_odd_cycle(u, v, parent, depth);
                    break;
                }
            }
        }
    }

    if (odd_cycle.empty()) {
        cout << "YES\n";
        for (int v = 0; v < n; ++v) {
            if (v != 0) {
                cout << ' ';
            }
            cout << color[v];
        }
        cout << '\n';
    } else {
        cout << "NO " << odd_cycle.size() - 1 << '\n';
        for (size_t i = 0; i < odd_cycle.size(); ++i) {
            if (i != 0) {
                cout << ' ';
            }
            cout << odd_cycle[i];
        }
        cout << '\n';
    }

    return 0;
}
~~~

Hàm dựng chu trình chỉ được gọi cho một cạnh gây mâu thuẫn màu. Vì hai đầu thuộc cùng một cây BFS, các bước đi lên cha sẽ gặp nhau trước khi đi ra ngoài gốc.

Với khuyên `u -- u`, hai biến `a,b` bằng nhau ngay từ đầu; kết quả là `[u,u]`, một chu trình lẻ dài \(1\).

Nếu chỉ cần kết luận hai phía, có thể bỏ `parent`, `depth` và hàm dựng chu trình; khi gặp hai màu bằng nhau, trả về `false`.

### 11.3. Ví dụ chu trình chẵn

~~~text
4 4
0 1
1 2
2 3
3 0
~~~

Đầu ra:

~~~text
YES
0 1 0 1
~~~

Đồ thị có chu trình, nhưng vẫn hai phía. Hai nhóm có thể là \(\{0,2\}\) và \(\{1,3\}\).

### 11.4. Ví dụ chu trình lẻ

~~~text
3 3
0 1
1 2
2 0
~~~

Đầu ra theo thứ tự duyệt:

~~~text
NO 3
1 0 2 1
~~~

Hai cạnh cây là `0 -- 1` và `0 -- 2`. Cạnh `1 -- 2` nối hai đỉnh cùng màu và đóng chu trình lẻ.

### 11.5. Minh chứng không nhất thiết là chu trình lẻ ngắn nhất

Chương trình dừng ở mâu thuẫn đầu tiên. Chu trình dựng được là một minh chứng hợp lệ, nhưng không bảo đảm là chu trình lẻ có độ dài nhỏ nhất trong toàn bộ đồ thị.

Nếu đề yêu cầu chu trình ngắn nhất hoặc chu trình lẻ ngắn nhất, cần một phân tích và thuật toán bổ sung. Đừng suy ra yêu cầu tối ưu đó chỉ từ việc dùng BFS.

## 12. Nếu đầu vào có hướng nhưng đề hỏi chia hai nhóm

Cần đọc định nghĩa đề. Nếu yêu cầu “hai đầu của mỗi cạnh phải ở hai nhóm khác nhau”, chiều của cạnh không ảnh hưởng ràng buộc đó. Khi kiểm tra hai phía, ta xét đồ thị nền vô hướng: với mỗi cung `u -> v`, thêm quan hệ kề cho cả `u` và `v`.

Không nên chỉ BFS theo cung đi ra rồi khởi động màu \(0\) cho mọi thành phần chưa tới được.

Phản ví dụ chỉ có cung:

~~~text
1 -> 0
~~~

Nếu bắt đầu tại \(0\), chỉ tô được \(0\) màu \(0\). Sau đó bắt đầu tại \(1\), cũng tô màu \(0\), rồi thấy cung đến \(0\) cùng màu và báo sai. Thực tế hai đỉnh hoàn toàn có thể ở hai phía khác nhau.

Cách sửa cho yêu cầu chia nhóm là lưu ràng buộc như cạnh vô hướng và tô trên các thành phần của đồ thị nền vô hướng.

Cũng cần phân biệt:

- Không có chu trình có hướng không bảo đảm đồ thị nền vô hướng hai phía.
- Có chu trình có hướng chẵn không tự làm đồ thị không hai phía.
- Có chu trình lẻ trong đồ thị nền vô hướng là điều quyết định việc không hai phía.

Ví dụ:

~~~text
0 -> 1
1 -> 2
0 -> 2
~~~

Đây là DAG, không có chu trình có hướng. Nhưng ba ràng buộc “hai đầu khác nhóm” tạo tam giác trong đồ thị nền, nên không thể chia hai phía.

## 13. Độ phức tạp và giới hạn triển khai

Với danh sách kề:

| Tác vụ | Thời gian | Bộ nhớ phụ ngoài danh sách kề |
|---|---:|---:|
| DFS phát hiện một chu trình | \(O(n+m)\) | \(O(n)\) |
| Kahn phát hiện chu trình có hướng | \(O(n+m)\) | \(O(n)\) |
| BFS kiểm tra hai phía | \(O(n+m)\) | \(O(n)\) |
| Dựng một minh chứng chu trình | \(O(n)\) | \(O(n)\) |

Dựng minh chứng chỉ thực hiện một lần rồi dừng nên không làm tổng thời gian vượt \(O(n+m)\).

Danh sách kề chiếm \(O(n+m)\):

- Đồ thị có hướng lưu \(m\) bản ghi.
- Đồ thị vô hướng lưu \(2m\) bản ghi.
- Mảng trạng thái, cha, độ sâu, màu và stack hoặc hàng đợi đều tuyến tính theo \(n\).

Nếu dùng ma trận kề, việc duyệt hàng xóm có thể tốn \(O(n)\) cho mỗi đỉnh, dẫn đến \(O(n^2)\) thời gian và bộ nhớ ma trận \(O(n^2)\). Với đồ thị thưa lớn, cách đó dễ vượt giới hạn.

Một số lưu ý thực tế:

- Stack tường minh vẫn chiếm \(O(n)\) bộ nhớ, nhưng được quản lý qua cấu trúc cấp phát động thay vì một chuỗi lời gọi đệ quy sâu.
- `reserve(n)` cho vector stack có thể giảm số lần cấp phát lại; không làm thay đổi độ phức tạp.
- Khi tính bộ nhớ bằng byte, dùng `sizeof` cho cấu trúc thực tế; padding có thể khiến một frame lớn hơn tổng kích thước các trường tưởng tượng.
- Không sao chép toàn bộ danh sách kề khi truyền vào hàm: dùng tham chiếu hằng như các ví dụ.
- Nếu chỉ cần có hoặc không, không cần lưu cả danh sách các chu trình.

Việc liệt kê tất cả chu trình có thể có số lượng đầu ra rất lớn; không thể đánh đồng nó với tìm một chu trình trong thời gian tuyến tính.

## 14. So sánh các tính chất để tránh suy luận nhầm

| Đồ thị hoặc cấu trúc | Có chu trình? | Hai phía? |
|---|---|---|
| Một đỉnh cô lập | Không | Có |
| Một cây vô hướng | Không | Có |
| Nhiều cây rời nhau | Không | Có |
| Chu trình vô hướng dài \(4\) | Có | Có |
| Chu trình vô hướng dài \(3\) | Có | Không |
| Hai cạnh vô hướng song song | Có, theo quy ước đa đồ thị | Có |
| Một khuyên | Có | Không |
| DAG có đồ thị nền là tam giác | Không có chu trình có hướng | Đồ thị nền không hai phía |

Các suy luận đúng:

- Đồ thị vô hướng không có chu trình thì hai phía.
- Đồ thị vô hướng không hai phía thì có ít nhất một chu trình lẻ.
- Đồ thị vô hướng hai phía vẫn có thể có chu trình chẵn.
- Tìm thấy một chu trình bất kỳ chưa đủ để kết luận không hai phía; cần biết chu trình đó lẻ.

### 14.1. Đếm cạnh không thay thế mọi phép duyệt

Trong đồ thị vô hướng liên thông có \(n\) đỉnh:

- Nếu không có chu trình, đồ thị là cây và có \(n-1\) cạnh.
- Nếu có ít nhất \(n\) cạnh, có chu trình.

Nhưng nếu không biết liên thông, chỉ nhìn tổng \(m=n-1\) không chứng minh là cây.

Ví dụ có bốn đỉnh, một tam giác trên \(0,1,2\) và đỉnh \(3\) cô lập. Đồ thị có:

\[
n=4,\qquad m=3=n-1,
\]

nhưng vẫn có chu trình.

Tổng quát, với đồ thị vô hướng có \(c\) thành phần liên thông, một rừng có đúng \(n-c\) cạnh. Muốn sử dụng tiêu chuẩn này, phải đếm đúng thành phần và số cạnh thực, không đếm \(2m\) bản ghi kề như \(2m\) cạnh khác nhau.

Tiêu chuẩn đếm cạnh đó không áp dụng nguyên xi cho chu trình có hướng. Một DAG có thể có nhiều hơn \(n-1\) cung.

## 15. Lỗi cài đặt thường gặp và ca phản ví dụ

### 15.1. Dùng một mảng `visited` cho chu trình có hướng

Lỗi:

~~~cpp
if (visited[v]) {
    has_cycle = true;
}
~~~

Phản ví dụ: hình thoi có hướng `0 -> 1 -> 3` và `0 -> 2 -> 3`. Đỉnh \(3\) có thể đã hoàn tất khi cạnh từ \(2\) tới nó được xét.

Cách sửa: phân biệt đỉnh đang hoạt động với đỉnh đã hoàn tất.

### 15.2. Không gán trạng thái hoàn tất

Nếu chỉ gán `state[u] = 1` khi vào mà không gán `state[u] = 2` khi rời, mọi đỉnh đã duyệt đều bị coi như vẫn ở trên nhánh DFS. Đồ thị có hướng không chu trình có thể bị báo sai.

Với stack frame, chỉ chuyển sang `2` khi `next == adj[u].size()`.

### 15.3. Bỏ mọi cạnh về đỉnh cha trong đa đồ thị

Lỗi này bỏ sót chu trình dài \(2\) do hai cạnh vô hướng song song.

Cách sửa: mỗi cạnh đầu vào có mã riêng, hai bản ghi của cùng cạnh dùng chung mã; chỉ bỏ đúng `parentEdge[u]`.

### 15.4. Bỏ cạnh cha trong đồ thị có hướng

Cạnh từ con về cha trong đồ thị có hướng có thể chính là cạnh đóng chu trình. Không dùng phép bỏ cạnh cha của đồ thị vô hướng.

### 15.5. Chỉ chạy một lần từ đỉnh \(0\)

Phản ví dụ: đỉnh \(0\) cô lập, còn \(1,2,3\) tạo tam giác. Chương trình chỉ duyệt từ \(0\) sẽ bỏ sót cả chu trình lẫn mâu thuẫn hai phía.

Cách sửa: vòng ngoài qua mọi đỉnh chưa phát hiện hoặc chưa tô.

### 15.6. Chỉ kiểm tra cạnh đến đỉnh chưa tô

Lỗi:

~~~cpp
if (color[v] == -1) {
    color[v] = color[u] ^ 1;
    q.push(v);
}
// Không kiểm tra các đỉnh đã tô.
~~~

Các cạnh cây luôn có thể được tô khác màu. Mâu thuẫn thường xuất hiện ở cạnh không thuộc cây, nên phải kiểm tra cả trường hợp đã có màu:

~~~cpp
else if (color[v] == color[u]) {
    // Không hai phía.
}
~~~

### 15.7. Kết luận có chu trình thì không hai phía

Chu trình bốn cạnh là phản ví dụ trực tiếp. Kiểm tra hai phía quan tâm tới tính chẵn lẻ của chu trình, không chỉ sự tồn tại của chu trình.

### 15.8. Dựng minh chứng từ hai đường cha mà không cắt phần chung

Khi dựng chu trình lẻ từ cạnh xung đột, hai đường cha có thể chung nhiều đỉnh phía trên tổ tiên chung thấp nhất. Ghép nguyên cả hai đường sẽ đi qua phần chung hai lần.

Cách sửa: đưa hai đỉnh lên cùng độ sâu rồi đi lên đồng thời tới điểm gặp. Chỉ giữ hai nhánh từ hai đầu cạnh tới điểm gặp đó.

### 15.9. Không làm mới dữ liệu giữa các bộ kiểm thử

Với nhiều test, phải đặt lại:

- Danh sách kề.
- Trạng thái DFS hoặc màu.
- Mảng cha, mã cạnh cha, độ sâu.
- Hàng đợi, stack, chu trình kết quả.

Một chu trình của test trước không được giữ lại làm kết quả test sau. Có thể tạo các vector trong phạm vi của từng test để việc khởi tạo rõ ràng.

## 16. Tự tạo bộ kiểm thử có chủ đích

### 16.1. Bộ kiểm tra phát hiện chu trình

| Loại | Cấu trúc | Kết quả |
|---|---|---|
| Vô hướng | Một đỉnh, không cạnh | Không chu trình |
| Vô hướng | Đường \(0-1-2-3\) | Không chu trình |
| Vô hướng | Tam giác | Có chu trình dài \(3\) |
| Vô hướng | Chu trình bốn đỉnh | Có chu trình dài \(4\) |
| Vô hướng | Hai cạnh song song \(0-1\) | Có chu trình dài \(2\) theo quy ước bài học |
| Cả hai | Khuyên \(0\to0\) hoặc \(0-0\) | Có chu trình dài \(1\) |
| Có hướng | Hình thoi đi từ \(0\) tới \(3\) | Không chu trình |
| Có hướng | \(0\to1\), \(1\to0\) | Có chu trình dài \(2\) |
| Có hướng | Hai cung cùng chiều \(0\to1\) | Không chu trình |
| Cả hai | Thành phần đầu không chu trình, thành phần sau có | Phải phát hiện chu trình |

Một ca đồ thị vô hướng không liên thông:

~~~text
U 5 3
1 2
2 3
3 1
~~~

Đỉnh \(0\) và \(4\) cô lập. Chương trình vẫn phải tìm được chu trình ở các đỉnh \(1,2,3\).

Một ca vô hướng dạng cây:

~~~text
U 4 3
0 1
1 2
1 3
~~~

phải in:

~~~text
NO CYCLE
~~~

Nếu chương trình báo chu trình ở một cây, hãy kiểm tra phép bỏ cạnh cha và việc có lưu đúng mã cạnh hay không.

### 16.2. Bộ kiểm tra hai phía

| Cấu trúc | Kết luận |
|---|---|
| Không có cạnh | Hai phía |
| Một cạnh | Hai phía |
| Một cây | Hai phía |
| Chu trình chẵn | Hai phía |
| Chu trình lẻ | Không hai phía |
| Hai cạnh song song | Hai phía |
| Một khuyên | Không hai phía |
| Nhiều thành phần, chỉ một thành phần có chu trình lẻ | Không hai phía |

Ca khuyên:

~~~text
2 1
1 1
~~~

Một đầu ra phù hợp của chương trình ở mục 11:

~~~text
NO 1
1 1
~~~

Ca cạnh song song:

~~~text
2 2
0 1
0 1
~~~

Đầu ra:

~~~text
YES
0 1
~~~

Cặp ca này giúp kiểm tra rằng chương trình phân biệt đúng “có chu trình” và “không hai phía”.

### 16.3. Kiểm tra minh chứng thay vì so cứng dãy đỉnh

Nếu chương trình in một chu trình:

1. Dãy có ít nhất hai phần tử với quy ước khuyên.
2. Đỉnh đầu bằng đỉnh cuối.
3. Mỗi cặp liên tiếp có cạnh hợp lệ, đúng chiều nếu có hướng.
4. Các đỉnh bên trong không lặp.
5. Với đa đồ thị, không dùng lại cùng một cạnh thực; đặc biệt chu trình dài \(2\) cần hai cạnh vô hướng khác nhau.
6. Nếu đây là minh chứng không hai phía, số cạnh phải lẻ.

Nếu chương trình in màu:

1. Mọi đỉnh có màu \(0\) hoặc \(1\).
2. Với mọi cạnh, hai màu khác nhau.

Hai lời giải đúng có thể in chu trình bắt đầu tại các đỉnh khác nhau, đảo chiều một chu trình vô hướng, hoặc đổi màu toàn bộ một thành phần. Không xem những khác biệt đó là sai nếu đề cho phép một minh chứng bất kỳ.

### 16.4. Đối chiếu trên đồ thị rất nhỏ

Khi tự luyện, có thể dùng các cách khác nhau để đối chiếu:

- **Hai phía:** thử tất cả \(2^n\) cách gán màu khi \(n\) rất nhỏ, kiểm tra từng cạnh.
- **Chu trình có hướng:** so kết luận DFS với kết luận Kahn.
- **Chu trình vô hướng:** dùng một bộ kiểm tra độc lập bằng DSU; cạnh nối hai đỉnh đã cùng tập tạo chu trình theo quy ước đa đồ thị.

Đây là các cách xây dựng dữ liệu đối chiếu khi phát triển lời giải. Chúng không có nghĩa phải dùng thuật toán chậm trên dữ liệu lớn, và không thay thế việc hiểu định nghĩa chu trình của đề.

## 17. Đọc kết quả chấm và khoanh vùng nguyên nhân

| Kết quả hoặc biểu hiện | Hướng kiểm tra |
|---|---|
| Báo chu trình trong cây | Có bỏ đúng cạnh cha vô hướng chưa? |
| Bỏ sót hai cạnh song song | Có bỏ theo đỉnh cha thay vì mã cạnh không? |
| Báo chu trình trong DAG | Có nhầm trạng thái đã hoàn tất với đang hoạt động không? |
| Bỏ sót chu trình ở thành phần khác | Có vòng ngoài qua mọi đỉnh không? |
| Báo tam giác là hai phía | Có kiểm tra cạnh nối hai đỉnh đã tô không? |
| Báo chu trình chẵn là không hai phía | Có nhầm mọi chu trình với chu trình lẻ không? |
| Runtime Error trên đường dài | Có tràn stack đệ quy hoặc truy vết qua cha \(-1\) không? |
| Time Limit Exceeded | Có quét ma trận hoặc toàn bộ cạnh cho mỗi đỉnh không? |
| Memory Limit Exceeded | Có lưu ma trận \(n^2\), sao chép đồ thị, hoặc lưu nhiều đường đi nguyên vẹn không? |
| Minh chứng không hợp lệ | Có đảo đúng đường cha, cắt phần chung và giữ đúng chiều cạnh không? |

Nếu kết luận đúng nhưng minh chứng sai, tách việc kiểm tra thành hai bước: kiểm tra boolean trước, rồi kiểm tra định dạng và các cạnh của minh chứng. Dãy truy vết có thể lỗi dù thuật toán phát hiện đã nhận đúng cấu trúc.

## 18. Bài tập tự luyện

### Bài 1 — Một chu trình chẵn

Đồ thị vô hướng có các cạnh:

~~~text
0 -- 1
1 -- 2
2 -- 3
3 -- 0
3 -- 4
~~~

1. Đồ thị có chu trình không?
2. Có hai phía không?
3. Cho một cách chia hai nhóm.

### Bài 2 — Cùng hình tam giác, khác loại câu hỏi

Đồ thị có hướng:

~~~text
0 -> 1
1 -> 2
0 -> 2
~~~

1. Có chu trình có hướng không?
2. Đồ thị nền vô hướng có hai phía không?
3. Vì sao hai câu trả lời không mâu thuẫn?

### Bài 3 — Mã cạnh cha

Có hai cạnh vô hướng khác nhau nối \(0\) và \(1\).

1. Theo quy ước bài học, chu trình ngắn nhất dài bao nhiêu?
2. Vì sao `v == parent[u]` có thể bỏ sót?
3. Kết luận hai phía là gì?

### Bài 4 — Phần chung của đường cha

Cây BFS có:

~~~text
0 -- 1
     | \
     2  3
~~~

Thêm cạnh `2 -- 3`.

1. Nếu gốc là \(0\), màu của \(2\) và \(3\) là gì?
2. Cạnh thêm tạo chu trình lẻ nào?
3. Vì sao không nên in `2 -> 1 -> 0 -> 1 -> 3 -> 2` làm chu trình đơn?

### Bài 5 — Đỉnh còn lại sau Kahn

Đồ thị có hướng có:

~~~text
0 -> 1
1 -> 0
1 -> 2
2 -> 3
~~~

1. Kahn lấy ra được đỉnh nào khi bắt đầu không có đỉnh bán bậc vào \(0\)?
2. Các đỉnh \(2,3\) có nằm trên chu trình có hướng không?
3. Điều gì được bảo đảm khi số đỉnh lấy ra nhỏ hơn \(n\)?

### Bài 6 — Đồ thị không liên thông

Đồ thị có bảy đỉnh:

- \(0,1,2\) tạo một đường.
- \(3,4,5\) tạo một tam giác.
- \(6\) cô lập.

1. Nếu chỉ BFS tô màu từ \(0\), có phát hiện mâu thuẫn không?
2. Toàn đồ thị có hai phía không?
3. Vòng ngoài cần kiểm tra gì để không bỏ sót?

## 19. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Có chu trình `0 -> 1 -> 2 -> 3 -> 0` dài \(4\). Đồ thị hai phía, chẳng hạn:

\[
A=\{0,2,4\},\qquad B=\{1,3\}.
\]

Cạnh từ \(3\) đến \(4\) nối hai nhóm khác nhau.

### Bài 2

Không có chu trình có hướng; thứ tự \(0,1,2\) là một thứ tự topo.

Đồ thị nền vô hướng là tam giác nên không hai phía. Câu hỏi thứ nhất quan tâm tới đường đi đúng chiều; câu hỏi thứ hai quan tâm tới ràng buộc khác nhóm giữa hai đầu mỗi cạnh.

### Bài 3

Chu trình dài \(2\), dùng hai cạnh khác nhau. Nếu bỏ mọi cạnh về đỉnh cha, cả cạnh cây lẫn cạnh song song đều bị bỏ qua.

Đồ thị vẫn hai phía: đặt \(0\) và \(1\) ở hai nhóm khác nhau. Chu trình dài \(2\) là chẵn.

### Bài 4

Độ sâu của \(2,3\) đều bằng \(2\), nên cả hai màu \(0\). Cạnh giữa chúng gây mâu thuẫn.

Chu trình lẻ là `2 -> 1 -> 3 -> 2`. Đường qua \(0\) lặp lại đỉnh \(1\) và cạnh `0 -- 1`, nên không phải chu trình đơn. Tổ tiên chung thấp nhất cần dùng là \(1\), không phải gốc \(0\).

### Bài 5

Ban đầu mọi đỉnh đều có bán bậc vào dương, nên Kahn không lấy được đỉnh nào.

Các đỉnh \(2,3\) không nằm trên chu trình: từ chúng không có đường quay lại. Chúng bị giữ lại vì có cung đi tới từ phần còn lại.

Điều được bảo đảm là tồn tại ít nhất một chu trình có hướng, không phải mọi đỉnh còn lại đều thuộc chu trình.

### Bài 6

BFS từ \(0\) chỉ duyệt thành phần đường đi nên không thấy mâu thuẫn. Toàn đồ thị không hai phía vì tam giác ở thành phần \(\{3,4,5\}\).

Cần duyệt mọi đỉnh và khởi động BFS khi `color[start] == -1`. Với kiểm tra chu trình DFS, dùng điều kiện tương ứng `state[start] == 0`.

## 20. Quy trình chọn lời giải trong đề thi

1. **Đọc định nghĩa:** có hướng hay vô hướng, đơn đồ thị hay đa đồ thị, có cho khuyên không?
2. **Tách mục tiêu:** tìm chu trình bất kỳ, kiểm tra DAG, kiểm tra hai phía, hay tối ưu độ dài chu trình?
3. **Chọn phép duyệt:** DFS ba trạng thái cho chu trình có hướng; DFS với mã cạnh cha cho chu trình vô hướng; BFS hoặc DFS tô hai màu cho hai phía.
4. **Bao phủ mọi thành phần:** dùng vòng ngoài qua các đỉnh chưa xử lý.
5. **Lưu vừa đủ minh chứng:** cha và mã cạnh cha khi cần; độ sâu khi dựng chu trình lẻ.
6. **Tính giới hạn:** với danh sách kề, mục tiêu thường là \(O(n+m)\) thời gian và bộ nhớ.
7. **Tránh độ sâu đệ quy quá lớn:** dùng stack frame nếu ràng buộc có thể tạo đường dài.
8. **Thử các phản ví dụ:** cây, chu trình chẵn, tam giác, thành phần rời, khuyên, cạnh song song và DAG hình thoi.
9. **Kiểm tra đầu ra:** một dãy màu hoặc một chu trình có thể có nhiều đáp án đúng; tuân thủ định dạng của đề.
10. **Đọc lỗi theo mô hình:** trước khi tối ưu container, kiểm tra chiều cạnh, mã cạnh cha, trạng thái đang hoạt động và ràng buộc màu.

Điểm cốt lõi là phân biệt được cấu trúc đang tìm: chu trình có hướng cần một cạnh quay về nhánh DFS đang hoạt động; chu trình vô hướng cần loại đúng cạnh cha; còn đồ thị hai phía cần mọi cạnh nối hai màu khác nhau, tương đương với việc không có chu trình lẻ.
