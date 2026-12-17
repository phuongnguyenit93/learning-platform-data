# Cài đặt Prim theo cách biểu diễn đồ thị

## 1. Cùng một ý tưởng tham lam, nhiều cách tổ chức dữ liệu

Cho đồ thị vô hướng có trọng số. Cần chọn một cây nối tất cả các đỉnh sao cho tổng trọng số cạnh nhỏ nhất. Đó là bài toán **cây khung nhỏ nhất**, thường viết tắt là **MST — Minimum Spanning Tree**.

Thuật toán Prim xây cây bằng cách mở rộng một tập đỉnh đã được nối:

> Mỗi bước chọn cạnh nhẹ nhất đi từ tập đỉnh trong cây ra một đỉnh chưa thuộc cây.

Ý tưởng này không buộc phải dùng một cấu trúc dữ liệu duy nhất. Cách cài đặt phù hợp phụ thuộc vào đầu vào:

- **Danh sách kề, đồ thị thưa:** thường dùng hàng đợi ưu tiên.
- **Ma trận trọng số, đồ thị dày:** có thể chọn đỉnh bằng quét tuyến tính, tổng \(O(n^2)\).
- **Đồ thị đầy đủ nhưng trọng số tính được theo công thức:** có thể dùng Prim \(O(n^2)\) mà không lưu toàn bộ ma trận cạnh.

Một lời giải tốt cần trả lời cả hai câu hỏi:

1. Vì sao cạnh được chọn là an toàn cho cây khung nhỏ nhất?
2. Cách tìm cạnh đó có phù hợp với số đỉnh, số cạnh và giới hạn bộ nhớ không?

Bài học tập trung vào việc nối ý tưởng Prim với các cách biểu diễn đồ thị, cài đặt C++17, nhận biết đồ thị không liên thông và đối chiếu kết quả trên các ca biên.

## 2. Xác định đúng bài toán cây khung

### 2.1. Cây khung nhỏ nhất cần những gì?

Với đồ thị vô hướng có \(n\ge1\) đỉnh, một cây khung:

- Chứa tất cả \(n\) đỉnh.
- Có đúng \(n-1\) cạnh.
- Liên thông.
- Không có chu trình.

MST là cây khung có tổng trọng số nhỏ nhất trong tất cả các cây khung.

Nếu đồ thị không liên thông, không có cây khung chứa mọi đỉnh. Khi đó phải phân biệt:

- Đề yêu cầu một MST toàn đồ thị: báo không thể.
- Đề yêu cầu một rừng khung nhỏ nhất: tìm cây khung nhỏ nhất riêng trong mỗi thành phần.

Không tự trả tổng của thành phần chứa đỉnh \(0\) rồi coi đó là đáp án MST toàn đồ thị.

### 2.2. Trọng số âm vẫn dùng được

Prim chỉ so sánh trọng số các cạnh cắt qua một lát cắt. Nó không yêu cầu trọng số không âm.

Do đó:

- Cạnh dương, \(0\) và âm đều được.
- Tổng MST có thể âm.
- Dùng \(0\) làm dấu “không có cạnh” sẽ sai nếu đề có cạnh trọng số \(0\).

Điều này khác Dijkstra, dù nhiều đoạn mã Prim dùng heap trông khá giống Dijkstra.

### 2.3. Khuyên và cạnh song song

Với khuyên \(u-u\), chọn cạnh đó không nối thêm đỉnh và tạo chu trình ngay. Khuyên không thuộc một cây khung; có thể bỏ khi đọc hoặc tự bị bỏ qua do hai đầu đã ở cùng đỉnh.

Với nhiều cạnh song song cùng nối \(u,v\):

- Danh sách kề có thể giữ từng cạnh.
- Ma trận chỉ cần trọng số nhỏ nhất giữa hai đỉnh nếu mục tiêu là tổng trọng số MST.
- Nếu đề yêu cầu mã cạnh cụ thể, cần lưu cả mã của cạnh đạt trọng số nhỏ nhất.

Hai cạnh song song bằng trọng số có thể tạo nhiều MST tương đương. Không mặc định có duy nhất một đáp án.

### 2.4. Không áp dụng trực tiếp cho đồ thị có hướng

Một cây bao trùm có hướng với quy tắc gốc và chiều cạnh là một bài toán khác.

Prim trong bài này dành cho **đồ thị vô hướng**. Với mỗi cạnh đầu vào \(u-v\), danh sách kề phải chứa cả \(u\to v\) và \(v\to u\); ma trận phải cập nhật đối xứng.

Không thêm cạnh ngược chỉ để biến một bài đồ thị có hướng thành một bài mà Prim giải được. Làm vậy thay đổi tập lời giải.

## 3. Bất biến của Prim

### 3.1. Tập đã chọn và cạnh tốt nhất của mỗi đỉnh ngoài cây

Gọi \(S\) là tập đỉnh đã được đưa vào cây.

Với mỗi \(v\notin S\), giữ:

\[
\operatorname{key}[v]
=
\min_{u\in S,\ \{u,v\}\in E}w(u,v).
\]

Nếu chưa có cạnh từ \(S\) đến \(v\), đặt `key[v] = INF`.

Lưu thêm:

\[
\operatorname{parent}[v]
=
\text{đỉnh trong }S\text{ tạo cạnh đang đạt key}[v].
\]

Ở mỗi bước:

1. Chọn \(v\notin S\) có `key[v]` nhỏ nhất.
2. Đưa \(v\) vào \(S\).
3. Nếu \(v\) không phải gốc, chọn cạnh `parent[v] - v` vào cây.
4. Xét các hàng xóm của \(v\), cập nhật cạnh tốt nhất của chúng.

Điều kiện cập nhật:

~~~cpp
if (!used[v] && weight < key[v]) {
    key[v] = weight;
    parent[v] = u;
}
~~~

### 3.2. Gốc chỉ là điểm bắt đầu

Chọn một gốc \(r\), thường là \(0\):

~~~cpp
key[r] = 0;
parent[r] = -1;
~~~

Giá trị \(0\) này biểu diễn việc đưa gốc vào cây mà không chọn cạnh nào, không phải một cạnh thật trọng số \(0\).

Sau khi gốc được chọn, các key còn lại có nghĩa đúng theo tập \(S=\{r\}\).

Với đồ thị liên thông, chọn gốc khác có thể đổi cây thu được khi có nhiều MST, nhưng không đổi tổng trọng số tối ưu. Gốc không phải một đỉnh có đặc quyền trong định nghĩa MST.

### 3.3. Vì sao không tạo chu trình?

Mỗi bước chọn một cạnh từ một đỉnh đã trong cây tới một đỉnh chưa trong cây.

Thêm một đỉnh mới bằng đúng một cạnh không thể tạo chu trình. Sau khi chọn đủ \(n\) đỉnh, số cạnh thật đã chọn là \(n-1\), và mọi đỉnh được nối với gốc.

Không chọn thêm một cạnh chỉ vì nó rẻ nếu cả hai đầu đều đã trong cây. Cạnh đó không mở rộng tập và có thể tạo chu trình.

## 4. Vì sao cạnh nhẹ nhất đi ra khỏi cây là an toàn?

### 4.1. Tính chất lát cắt

Với một tập đỉnh \(S\) không rỗng và chưa chứa mọi đỉnh, xét các cạnh có một đầu trong \(S\), một đầu ngoài \(S\).

Một cạnh nhẹ nhất trong các cạnh đó có thể được chọn mà vẫn còn ít nhất một MST chứa các cạnh Prim đã chọn.

Giải thích bằng trao đổi:

1. Giả sử có một MST \(T\) chứa các cạnh đã chọn trước đó.
2. Gọi \(e\) là cạnh nhẹ nhất qua lát cắt mà Prim muốn chọn.
3. Nếu \(e\in T\), không cần thay đổi.
4. Nếu không, thêm \(e\) vào \(T\) tạo một chu trình.
5. Chu trình có một cạnh khác \(e'\) cũng đi qua lát cắt.
6. Vì \(e\) nhẹ nhất qua lát cắt:
   \[
   w(e)\le w(e').
   \]
7. Bỏ \(e'\), giữ \(e\), ta lại có cây khung với tổng không tăng.

Các cạnh Prim đã chọn trước đều nằm trong \(S\), nên cạnh \(e'\) qua lát cắt không phải một trong các cạnh đó. Phép trao đổi không phá các lựa chọn đã cam kết.

Đây là lý do từng bước tham lam giữ được một nghiệm tối ưu.

### 4.2. Có cạnh bằng nhau thì sao?

Nếu \(w(e)=w(e')\), phép đổi giữ nguyên tổng. Thuật toán vẫn đúng nhưng có thể chọn một cây khác.

Có thể phá hòa bằng chỉ số đỉnh hoặc mã cạnh để đầu ra ổn định. Không cần một quy tắc hòa đặc biệt để bảo đảm tổng tối ưu, trừ khi đề yêu cầu thêm tính chất cho cây.

### 4.3. Tại sao lấy đỉnh có key nhỏ nhất tương đương lấy cạnh cắt nhỏ nhất?

Mỗi `key[v]` là cạnh nhẹ nhất nối \(v\) với \(S\). Lấy min trên mọi \(v\notin S\):

\[
\min_{v\notin S}\operatorname{key}[v]
=
\min_{\substack{u\in S\\v\notin S}}w(u,v).
\]

Vì thế, Prim có thể lưu một cạnh ứng viên tốt nhất cho mỗi đỉnh ngoài cây, thay vì luôn liệt kê và chọn trực tiếp toàn bộ cạnh qua lát cắt.

Cách tìm min và cách cập nhật các key là nơi biểu diễn đồ thị quyết định hiệu năng.

## 5. Chọn cách biểu diễn theo ràng buộc

| Đầu vào hoặc cấu trúc | Biểu diễn thường phù hợp | Cách lấy min của Prim |
|---|---|---|
| Đồ thị thưa, biết các cạnh | Danh sách kề | Heap |
| Đồ thị dày, \(n\) vừa phải | Ma trận trọng số | Quét mọi đỉnh chưa chọn |
| Trọng số tính được giữa mọi cặp | Hàm tính trọng số, không lưu cạnh đầy đủ | Quét mọi đỉnh chưa chọn |
| Chỉ có danh sách cạnh, không cần Prim | Có thể xem xét Kruskal | Sắp xếp cạnh và DSU |

### 5.1. Đồ thị thưa

Nếu \(m\) cỡ \(n\) hoặc một vài lần \(n\), danh sách kề cho phép chỉ xét cạnh thật sự tồn tại.

Mỗi lần chọn \(u\), duyệt `adj[u]` để cập nhật các đỉnh ngoài cây. Heap giúp lấy đỉnh có key nhỏ nhất mà không quét cả \(n\) đỉnh mỗi bước.

### 5.2. Đồ thị dày

Nếu \(m=\Theta(n^2)\), quét ma trận mỗi bước đã là \(O(n^2)\) tổng.

Dùng heap trong trường hợp đó có thể thêm chi phí quản lý nhiều cập nhật mà không đem lại lợi thế rõ ràng về bậc so với phép quét đơn giản.

Điều này không có nghĩa mọi đồ thị dày đều phải lưu ma trận. Có thể dùng danh sách kề và quét key, nhưng vẫn phải tính bộ nhớ biểu diễn đang có.

### 5.3. Đồ thị đầy đủ ngầm

Nếu có cạnh giữa mọi cặp đỉnh và trọng số tính được trong \(O(1)\), không nhất thiết dựng \(n(n-1)/2\) cạnh.

Prim dạng \(O(n^2)\) chỉ cần:

- Mảng key.
- Mảng đã chọn.
- Cha nếu cần.
- Dữ liệu gốc để tính trọng số.

Có thể giảm bộ nhớ đồ thị từ \(O(n^2)\) xuống \(O(n)\) theo cách này, trong khi thời gian vẫn \(O(n^2)\).

Chọn biểu diễn theo phần dữ liệu cần truy cập, không chỉ theo tên thuật toán muốn dùng.

## 6. Prim trên danh sách kề với hàng đợi ưu tiên

### 6.1. Lưu cạnh và thông tin ứng viên

Dùng:

~~~cpp
struct Edge {
    int to;
    long long weight;
    int id;
};

vector<vector<Edge>> adj(n);
~~~

Với cạnh vô hướng đầu vào số `id` giữa `u` và `v`:

~~~cpp
adj[u].push_back({v, w, id});
adj[v].push_back({u, w, id});
~~~

Hai bản ghi dùng cùng mã vì chúng đại diện cho cùng một cạnh.

Các mảng:

- `used[u]`: đã đưa \(u\) vào cây hay chưa.
- `key[u]`: trọng số cạnh tốt nhất từ cây hiện tại tới \(u\).
- `parent[u]`: đầu mút trong cây của cạnh đó.
- `parentEdge[u]`: mã cạnh đó.

Heap chứa cặp:

~~~text
(key tạm, đỉnh)
~~~

Mỗi lần key giảm, thêm một cặp mới. Không cần tìm và sửa trực tiếp bản ghi cũ trong `priority_queue`.

### 6.2. Bản ghi cũ trong heap phải bị bỏ qua

Giả sử `key[v]` lần lượt giảm từ \(10\) xuống \(6\), rồi xuống \(2\). Heap có thể vẫn giữ cả:

~~~text
(10,v), (6,v), (2,v)
~~~

Khi lấy ra:

~~~cpp
if (used[u] || candidate_key != key[u]) {
    continue;
}
~~~

Chỉ bản ghi khớp key hiện tại của một đỉnh chưa chọn mới được xử lý.

Không cộng trọng số ngay khi vừa pop rồi mới kiểm tra bản ghi cũ. Nếu làm vậy, một đỉnh có thể bị tính nhiều lần vào tổng.

### 6.3. Mỗi đỉnh chỉ được chấp nhận một lần

Thứ tự xử lý:

1. Lấy cặp nhẹ nhất.
2. Bỏ qua nếu cũ hoặc đã dùng.
3. Đánh dấu đỉnh đã dùng.
4. Cộng key của nó vào tổng.
5. Ghi cạnh cha nếu không phải gốc.
6. Quét danh sách kề để giảm key các đỉnh chưa dùng.

Gốc có key \(0\), nên có thể cộng cùng công thức mà không làm tăng tổng. Nó không có mã cạnh cha và không được tính vào danh sách cạnh MST.

### 6.4. Chương trình C++17 hoàn chỉnh cho đồ thị thưa

Đầu vào:

~~~text
n m
u1 v1 w1
...
um vm wm
~~~

Ràng buộc minh họa:

- \(1\le n\le200\,000\).
- \(0\le m\le300\,000\).
- \(-10^{12}\le w_i\le10^{12}\).
- Đỉnh đánh số từ \(0\) đến \(n-1\).
- Mã cạnh là thứ tự dòng, từ \(0\) đến \(m-1\).
- Có thể có khuyên và cạnh song song.
- Đầu vào hợp lệ.

Đầu ra:

- `IMPOSSIBLE` nếu đồ thị không liên thông.
- Nếu có MST, dòng đầu là tổng trọng số, dòng thứ hai là số cạnh được chọn.
- Mỗi dòng sau chứa `parent[v] v edge_id` cho một cạnh được chọn, theo thứ tự đỉnh con tăng dần.

~~~cpp
#include <functional>
#include <iostream>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

struct Edge {
    int to;
    long long weight;
    int id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<Edge>> adj(n);
    for (int id = 0; id < m; ++id) {
        int u, v;
        long long w;
        cin >> u >> v >> w;

        adj[u].push_back({v, w, id});
        adj[v].push_back({u, w, id});
    }

    const long long INF = 4'000'000'000'000'000'000LL;
    vector<long long> key(n, INF);
    vector<int> parent(n, -1);
    vector<int> parentEdge(n, -1);
    vector<char> used(n, false);

    using Item = pair<long long, int>;
    priority_queue<Item, vector<Item>, greater<Item>> pq;

    key[0] = 0;
    pq.push({0, 0});

    long long total = 0;
    int selected = 0;

    while (!pq.empty()) {
        auto [candidate_key, u] = pq.top();
        pq.pop();

        if (used[u] || candidate_key != key[u]) {
            continue;
        }

        used[u] = true;
        ++selected;
        total += candidate_key;

        for (const Edge& e : adj[u]) {
            if (!used[e.to] && e.weight < key[e.to]) {
                key[e.to] = e.weight;
                parent[e.to] = u;
                parentEdge[e.to] = e.id;
                pq.push({key[e.to], e.to});
            }
        }
    }

    if (selected != n) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    cout << total << '\n';
    cout << n - 1 << '\n';
    for (int v = 0; v < n; ++v) {
        if (parent[v] != -1) {
            cout << parent[v] << ' ' << v << ' '
                 << parentEdge[v] << '\n';
        }
    }

    return 0;
}
~~~

Mỗi cạnh thật có trọng số trong miền nhỏ hơn `INF`. Với \(n\le200\,000\), tổng độ lớn các cạnh được chọn không vượt:

\[
(n-1)\cdot10^{12}<2\cdot10^{17}.
\]

Vì vậy, `long long` đủ cho tổng và các tổng từng phần theo ràng buộc minh họa. `key` chỉ lưu trọng số một cạnh, không phải tổng đường đi.

### 6.5. Ví dụ đầu vào và cây được chọn

~~~text
5 7
0 1 4
0 2 3
1 2 1
1 3 2
2 3 4
2 4 5
3 4 2
~~~

Đầu ra của chương trình:

~~~text
8
4
2 1 2
0 2 1
1 3 3
3 4 6
~~~

Các cạnh được chọn có trọng số:

\[
1,\ 3,\ 2,\ 2,
\]

tổng \(8\).

Vì đầu ra in theo đỉnh con, thứ tự các dòng cạnh không nhất thiết là thứ tự Prim đã chọn. Việc in theo một thứ tự khác không làm thay đổi cây.

### 6.6. Diễn biến key trong ví dụ

Chọn gốc \(0\).

| Đỉnh vừa được chọn | Cạnh nối vào cây | Các cập nhật có ích |
|---|---|---|
| \(0\) | Không có | `key[1]=4`, `key[2]=3` |
| \(2\) | \(0-2\), trọng số \(3\) | `key[1]=1`, `key[3]=4`, `key[4]=5` |
| \(1\) | \(2-1\), trọng số \(1\) | `key[3]=2` |
| \(3\) | \(1-3\), trọng số \(2\) | `key[4]=2` |
| \(4\) | \(3-4\), trọng số \(2\) | Không cần cập nhật |

Heap vẫn có thể giữ các cặp cũ như \((4,1)\), \((4,3)\), \((5,4)\). Chúng phải bị bỏ qua khi lấy ra.

Dãy trọng số cạnh được chọn là \(3,1,2,2\), không tăng dần. Điều này hoàn toàn bình thường: sau khi thêm một đỉnh, có thể xuất hiện cạnh cắt mới nhẹ hơn các cạnh trước.

## 7. Phân tích chi phí của bản heap

### 7.1. Không quét mọi đỉnh ở mỗi bước

Mỗi đỉnh được chấp nhận đúng một lần. Khi chấp nhận \(u\), ta quét `adj[u]` đúng một lần.

Với đồ thị vô hướng:

- Có \(2m\) bản ghi kề.
- Tổng lượt xét hàng xóm là \(O(m)\).
- Mỗi lần giảm key thêm một bản ghi vào heap.
- Số lần thêm không vượt số lần xét cạnh, cộng một bản ghi gốc.

Bản lazy heap có thể có \(O(m)\) phần tử hoặc bản ghi chờ trong trường hợp xấu nhất, vì các cặp cũ chưa bị xóa ngay.

Một cận trực tiếp cho chương trình là:

\[
T=O\bigl(n+m\log(m+2)\bigr),
\]

và:

\[
M=O(n+m).
\]

Với đồ thị đơn, thường viết cận \(O((n+m)\log n)\), do \(m\le n(n-1)/2\). Khi có nhiều cạnh song song tùy ý, cận theo \(\log(m+2)\) thể hiện đúng kích thước heap lazy hơn.

Các cách dùng heap có cập nhật khóa trực tiếp có thể có cận và chi phí bộ nhớ khác. Không lấy cận của một kiểu heap rồi áp nguyên cho mọi cài đặt.

### 7.2. Vì sao không đánh dấu đỉnh lúc vừa đưa vào heap?

Một đỉnh ngoài cây có thể lần đầu có cạnh nối trọng số \(10\), rồi sau đó được cải thiện xuống \(2\) trước khi được chọn.

Nếu đánh dấu `used[v] = true` ngay lần đầu push, ta đã cam kết quá sớm và chặn việc chọn cạnh tốt hơn. Với Prim, `used` nghĩa là **đã chấp nhận vào cây**, không phải chỉ là “đã từng có ứng viên”.

Điều này khác quy tắc đánh dấu lúc push của BFS không trọng số. Ý nghĩa của dấu thăm phụ thuộc thuật toán; không sao chép chỉ vì cả hai cùng có một hàng đợi.

### 7.3. Một biến thể lưu cạnh ứng viên

Có thể đẩy mọi cạnh từ cây ra ngoài vào heap dưới dạng:

~~~text
(trọng số, đỉnh đến, đỉnh đi hoặc mã cạnh)
~~~

Mỗi lần lấy cạnh nhẹ nhất, nếu đỉnh đến đã dùng thì bỏ qua; nếu chưa, chọn cạnh và quét tiếp các cạnh của đỉnh mới.

Biến thể này cũng đúng với kiểm tra phù hợp, nhưng có thể thêm nhiều bản ghi hơn cách chỉ push khi key được cải thiện. Khi cần in cây, phải giữ đủ đầu mút hoặc mã cạnh trong bản ghi.

Không trộn hai biến thể bằng cách:

- Chỉ lưu trọng số key nhưng không lưu cha tương ứng.
- Hoặc cộng mọi cạnh lấy ra dù đỉnh đến đã thuộc cây.

Dù chọn biến thể nào, tiêu chuẩn chấp nhận vẫn là một cạnh nhẹ nhất nối cây hiện tại với một đỉnh mới.

## 8. Prim với ma trận trọng số và phép quét \(O(n^2)\)

### 8.1. Dữ liệu đầu vào quyết định cách tìm min

Nếu có ma trận \(W\), khi chọn \(u\), ta đọc cả hàng \(W[u][v]\) để cập nhật key của mọi đỉnh chưa dùng.

Không dùng heap, mà mỗi bước quét toàn bộ \(n\) đỉnh để chọn key nhỏ nhất:

~~~cpp
int u = -1;
for (int v = 0; v < n; ++v) {
    if (!used[v] && (u == -1 || key[v] < key[u])) {
        u = v;
    }
}
~~~

Sau đó kiểm tra:

~~~cpp
if (u == -1 || key[u] == INF) {
    // Không có cạnh từ cây hiện tại tới phần còn lại.
}
~~~

Nếu đồ thị liên thông và chưa chọn hết, luôn có ít nhất một cạnh qua lát cắt nên key nhỏ nhất phải hữu hạn.

### 8.2. Không dùng số \(0\) hay \(-1\) làm “không có cạnh” khi chúng có thể là trọng số thật

Một ma trận có thể dùng:

- `INF` cho không có cạnh.
- Cờ tồn tại riêng.
- Hoặc một định dạng đầu vào có token đặc biệt được chuyển đúng sang biểu diễn nội bộ.

Ví dụ trong bài này vẫn đọc danh sách cạnh, nhưng lưu vào ma trận:

~~~cpp
matrix[u][v] = min(matrix[u][v], w);
matrix[v][u] = min(matrix[v][u], w);
~~~

Nhờ vậy, cạnh \(0\), cạnh âm và cạnh song song đều có nghĩa rõ ràng.

Không cần tạo cạnh đường chéo trọng số \(0\) để Prim hoạt động. Gốc được khởi tạo riêng bằng `key[root] = 0`; các khuyên có thể bỏ qua.

### 8.3. Chương trình C++17 cho số đỉnh vừa phải

Đầu vào dùng cùng dạng `n m` và các dòng `u v w`.

Ràng buộc minh họa:

- \(1\le n\le2\,000\).
- Đồ thị vô hướng, chỉ số từ \(0\).
- \(|w|\le10^{12}\).
- Đầu vào hợp lệ.

Chương trình chỉ in tổng MST, hoặc `IMPOSSIBLE`.

~~~cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    const long long INF = 4'000'000'000'000'000'000LL;
    vector<vector<long long>> matrix(n, vector<long long>(n, INF));

    for (int i = 0; i < m; ++i) {
        int u, v;
        long long w;
        cin >> u >> v >> w;

        if (u == v) {
            continue;
        }

        matrix[u][v] = min(matrix[u][v], w);
        matrix[v][u] = min(matrix[v][u], w);
    }

    vector<long long> key(n, INF);
    vector<int> parent(n, -1);
    vector<char> used(n, false);

    key[0] = 0;
    long long total = 0;

    for (int step = 0; step < n; ++step) {
        int u = -1;

        for (int v = 0; v < n; ++v) {
            if (!used[v] && (u == -1 || key[v] < key[u])) {
                u = v;
            }
        }

        if (u == -1 || key[u] == INF) {
            cout << "IMPOSSIBLE\n";
            return 0;
        }

        used[u] = true;
        total += key[u];

        for (int v = 0; v < n; ++v) {
            if (!used[v] && matrix[u][v] < key[v]) {
                key[v] = matrix[u][v];
                parent[v] = u;
            }
        }
    }

    cout << total << '\n';
    return 0;
}
~~~

Nếu cần in cây, dùng `parent[v]` như ở bản heap. Nếu cần mã cạnh trong đa đồ thị, bổ sung ma trận mã cạnh hoặc một cấu trúc để ghi mã của cạnh nhẹ nhất được giữ cho mỗi cặp.

### 8.4. Chi phí thời gian và bộ nhớ

Mỗi trong \(n\) bước:

- Quét \(n\) đỉnh để tìm key nhỏ nhất.
- Quét \(n\) phần tử của một hàng ma trận để cập nhật.

Phần chạy Prim là:

\[
O(n^2).
\]

Đọc \(m\) cạnh và khởi tạo ma trận thêm chi phí, nên tổng theo dạng đầu vào này là:

\[
O(n^2+m).
\]

Bộ nhớ:

\[
O(n^2).
\]

Với \(n=2\,000\), ma trận có \(4\,000\,000\) ô. Nếu mỗi `long long` chiếm \(8\) byte, dữ liệu thô khoảng \(32\) MB, chưa tính các mảng và overhead.

Với \(n=200\,000\), ma trận có \(40\) tỷ ô, khoảng \(320\) GB ở cùng cách lưu. Không thể chọn ma trận chỉ vì muốn đoạn mã ngắn hơn khi ràng buộc ở mức đó.

## 9. Prim trên đồ thị đầy đủ ngầm: không cần lưu mọi cạnh

### 9.1. Trọng số được tính theo yêu cầu

Giả sử có \(n\) điểm, và mọi cặp điểm đều có thể nối. Trọng số giữa điểm \(u,v\) được tính bằng một hàm:

\[
w(u,v).
\]

Nếu tính mỗi trọng số mất \(O(1)\), có thể dùng Prim dạng quét mà không lưu ma trận:

1. Quét các key để chọn \(u\).
2. Với mọi \(v\) chưa chọn, tính \(w(u,v)\).
3. Giảm key nếu cạnh mới nhẹ hơn.

Các cạnh giữa hai đỉnh chưa chọn chưa cần được tính hoặc lưu. Khi chọn thêm một đỉnh, chỉ các cạnh từ nó tới phần ngoài cây mới trở thành ứng viên.

Thời gian:

\[
O(n^2).
\]

Bộ nhớ phụ:

\[
O(n),
\]

ngoài dữ liệu gốc mô tả các điểm.

Nếu hàm trọng số mất \(C\) thời gian, phần cập nhật có chi phí \(O(n^2C)\). Không coi mọi đồ thị ngầm đều có cạnh tính được trong thời gian hằng số.

### 9.2. Ví dụ khoảng cách Manhattan

Với điểm:

\[
P_i=(x_i,y_i),
\]

đặt:

\[
w(i,j)=|x_i-x_j|+|y_i-y_j|.
\]

Mọi cặp có cạnh, trọng số không âm. Với giới hạn:

- \(1\le n\le5\,000\).
- \(-10^9\le x_i,y_i\le10^9\).

Mỗi trọng số không vượt \(4\cdot10^9\), và tổng cây không vượt:

\[
(n-1)\cdot4\cdot10^9<2\cdot10^{13}.
\]

Dùng `long long` cho tọa độ, hiệu tọa độ, trọng số và tổng.

Một hàm C++17:

~~~cpp
#include <cstdlib>
#include <vector>
using namespace std;

struct Point {
    long long x;
    long long y;
};

long long manhattan_mst(const vector<Point>& points) {
    int n = static_cast<int>(points.size());
    const long long INF = 4'000'000'000'000'000'000LL;

    vector<long long> key(n, INF);
    vector<char> used(n, false);

    key[0] = 0;
    long long total = 0;

    for (int step = 0; step < n; ++step) {
        int u = -1;

        for (int v = 0; v < n; ++v) {
            if (!used[v] && (u == -1 || key[v] < key[u])) {
                u = v;
            }
        }

        used[u] = true;
        total += key[u];

        for (int v = 0; v < n; ++v) {
            if (used[v]) {
                continue;
            }

            long long w =
                llabs(points[u].x - points[v].x) +
                llabs(points[u].y - points[v].y);

            if (w < key[v]) {
                key[v] = w;
            }
        }
    }

    return total;
}
~~~

Hàm giả sử ít nhất một điểm và đúng các giới hạn nêu trên. Đồ thị đầy đủ luôn liên thông, nên sau khi chọn gốc, các đỉnh còn lại có cạnh thật nối với cây; không xuất hiện trường hợp key nhỏ nhất là `INF`.

Bốn điểm:

~~~text
(0,0), (2,0), (2,2), (0,2)
~~~

cho MST tổng \(6\): chọn ba cạnh cạnh bên của hình vuông, mỗi cạnh trọng số \(2\).

### 9.3. Vì sao phép trừ cũng cần kiểu đủ rộng?

Nếu tọa độ lưu bằng `int`, biểu thức:

~~~cpp
long long dx = x[u] - x[v];
~~~

có thể thực hiện phép trừ bằng `int` trước khi gán sang `long long`. Một miền tọa độ lớn hơn có thể làm tràn ngay bước đó.

Trong hàm mẫu, các tọa độ đã là `long long`. Cận \(\pm10^9\) bảo đảm hiệu nằm trong \([-2\cdot10^9,2\cdot10^9]\), và tổng trị tuyệt đối cũng an toàn.

Nếu dùng tọa độ cực hạn của kiểu số, ngay cả phép trừ hay lấy trị tuyệt đối trong `long long` cũng cần phân tích lại. Không coi `llabs` là cách làm một hiệu đã tràn trở nên hợp lệ.

### 9.4. Không tự làm thưa đồ thị mà thiếu chứng minh

Đồ thị đầy đủ có thể rất lớn nếu lưu hết cạnh. Nhưng không được tùy ý chỉ giữ một vài cạnh tới các điểm “trông gần” rồi kết luận MST giữ nguyên.

Một phương pháp sinh tập cạnh ứng viên nhỏ hơn cần chứng minh rằng tập đó chứa ít nhất một MST. Cách Prim quét ở trên tránh vấn đề này bằng cách xét đúng mọi cạnh cần cập nhật theo từng đỉnh được chọn.

Với \(n=5\,000\), phép quét cỡ \(n^2\) có thể là một hướng hợp lý tùy giới hạn. Với \(n=200\,000\), cỡ \(4\cdot10^{10}\) lượt tính trọng số là quá lớn cho nhiều bài; giảm bộ nhớ xuống \(O(n)\) chưa giải quyết được giới hạn thời gian.

## 10. Đồ thị không liên thông và rừng khung nhỏ nhất

### 10.1. Bản Prim một gốc chỉ phủ một thành phần

Khi heap rỗng mà vẫn còn đỉnh chưa dùng, không có cạnh nào nối cây hiện tại với phần đó.

Bản ma trận nhận ra cùng tình huống khi key nhỏ nhất trong phần chưa dùng là `INF`.

Nếu mục tiêu là MST toàn đồ thị, kết luận đúng là không tồn tại cây khung. Không cộng `INF` vào tổng để biểu diễn thất bại.

Ví dụ:

~~~text
4 2
0 1 3
2 3 -5
~~~

Hai thành phần \(\{0,1\}\) và \(\{2,3\}\) không có cạnh nối nhau. Tổng \(3\) của cây ở thành phần đầu không phải một MST cho cả bốn đỉnh.

### 10.2. Nếu đề yêu cầu rừng khung nhỏ nhất

Khởi động Prim từ từng đỉnh chưa dùng:

~~~text
components = 0
total = 0

Với mỗi root chưa dùng:
    components tăng 1
    key[root] = 0
    thêm root vào heap

    chạy Prim cho tới khi heap rỗng
~~~

Mỗi lần khởi động phủ một thành phần liên thông. Không có cạnh giữa các thành phần nên lựa chọn cạnh trong một thành phần không ảnh hưởng lựa chọn ở thành phần khác.

Tổng của các MST thành phần là trọng số rừng khung nhỏ nhất.

Nếu đồ thị có \(c\) thành phần, rừng có:

\[
n-c
\]

cạnh thật. Có \(c\) gốc, mỗi gốc thêm một giá trị key \(0\) vào tổng nhưng không có cạnh cha.

### 10.3. Hàm dùng danh sách kề

Dùng `struct Edge` của bản heap:

~~~cpp
#include <functional>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

struct ForestResult {
    long long weight;
    int components;
    vector<int> edgeIds;
};

ForestResult minimum_spanning_forest(const vector<vector<Edge>>& adj) {
    int n = static_cast<int>(adj.size());
    const long long INF = 4'000'000'000'000'000'000LL;

    vector<long long> key(n, INF);
    vector<int> parentEdge(n, -1);
    vector<char> used(n, false);

    using Item = pair<long long, int>;
    priority_queue<Item, vector<Item>, greater<Item>> pq;

    ForestResult result{0, 0, {}};

    for (int root = 0; root < n; ++root) {
        if (used[root]) {
            continue;
        }

        ++result.components;
        key[root] = 0;
        pq.push({0, root});

        while (!pq.empty()) {
            auto [w, u] = pq.top();
            pq.pop();

            if (used[u] || w != key[u]) {
                continue;
            }

            used[u] = true;
            result.weight += w;
            if (parentEdge[u] != -1) {
                result.edgeIds.push_back(parentEdge[u]);
            }

            for (const Edge& e : adj[u]) {
                if (!used[e.to] && e.weight < key[e.to]) {
                    key[e.to] = e.weight;
                    parentEdge[e.to] = e.id;
                    pq.push({key[e.to], e.to});
                }
            }
        }
    }

    return result;
}
~~~

Hàm dùng cùng giới hạn trọng số và tổng như bản heap trước. Hàng đợi được xử lý đến rỗng sau mỗi thành phần, kể cả các bản ghi cũ.

Không cần đặt lại toàn bộ key sau mỗi thành phần:

- Đỉnh đã dùng sẽ được bỏ qua.
- Đỉnh ở thành phần khác chưa từng nhận cạnh từ thành phần trước, nên key của nó vẫn là `INF` cho tới khi bắt đầu hoặc được phát hiện trong thành phần của chính nó.

Với ví dụ hai cạnh \(0-1\) trọng số \(3\), \(2-3\) trọng số \(-5\), hàm trả:

~~~text
weight = -2
components = 2
Số cạnh được chọn = 2
~~~

Nếu đồ thị có các đỉnh cô lập, mỗi đỉnh đó tạo một thành phần có MST rỗng trọng số \(0\).

### 10.4. Đừng trộn hai hợp đồng đầu ra

Một hàm có thể hỗ trợ rừng, nhưng nếu đề chỉ chấp nhận cây bao trùm toàn đồ thị, vẫn phải kiểm tra:

~~~cpp
if (result.components != 1) {
    // Báo không thể theo đề.
}
~~~

Không đổi mục tiêu thành rừng chỉ để luôn in được một con số. Ngược lại, nếu đề yêu cầu rừng, việc dừng ngay ở thành phần thứ hai và in không thể lại bỏ dở một bài toán có đáp án.

## 11. Prim và Dijkstra: giống cấu trúc, khác ý nghĩa key

### 11.1. Hai công thức cập nhật khác nhau

Với Prim:

\[
\operatorname{key}[v]
=
\text{trọng số cạnh nhẹ nhất nối }v\text{ với cây hiện tại}.
\]

Cập nhật bằng:

~~~cpp
if (w < key[v]) {
    key[v] = w;
}
~~~

Với Dijkstra:

\[
\operatorname{dist}[v]
=
\text{tổng trọng số nhỏ nhất đã biết từ nguồn tới }v.
\]

Cập nhật bằng:

~~~cpp
if (dist[u] + w < dist[v]) {
    dist[v] = dist[u] + w;
}
~~~

Thêm `key[u]` vào trọng số khi cập nhật Prim là thay bài toán MST bằng một ý tưởng khoảng cách đường đi. Hai thuật toán có thể cùng dùng min-heap nhưng chứng minh và đại lượng tối ưu khác nhau.

### 11.2. Một cây đường đi ngắn nhất có thể không phải MST

Ba đỉnh và các cạnh:

~~~text
0 -- 1, trọng số 10
0 -- 2, trọng số 6
2 -- 1, trọng số 6
~~~

MST chọn:

~~~text
0 -- 2
2 -- 1
~~~

tổng \(12\).

Nhưng khoảng cách nhỏ nhất từ \(0\) tới \(1\) là cạnh trực tiếp trọng số \(10\), ngắn hơn đường trên MST có tổng \(12\).

Cây đường đi ngắn nhất từ \(0\) có thể chọn:

~~~text
0 -- 1
0 -- 2
~~~

tổng các cạnh \(16\), lớn hơn MST.

Mục tiêu khác nhau:

- MST tối thiểu tổng các cạnh được chọn để nối toàn đồ thị.
- Cây đường đi ngắn nhất bảo toàn khoảng cách từ một nguồn.

Không suy ra khoảng cách giữa hai đỉnh trong MST bằng khoảng cách ngắn nhất của đồ thị gốc.

### 11.3. Trọng số âm là một dấu hiệu phân biệt

Prim vẫn đúng với cạnh âm vì tính chất lát cắt không cần giả thiết không âm.

Dijkstra thông thường dựa vào giả thiết không âm để chốt khoảng cách. Sửa một chương trình Prim sang Dijkstra bằng cách thêm tổng khoảng cách còn cần kiểm tra điều kiện trọng số của bài mới.

Một tổng MST âm là kết quả hợp lệ. Không dùng điều kiện `total < 0` để kết luận thất bại nếu đề cho phép cạnh âm; trả trạng thái khả thi riêng.

## 12. Đối chiếu các cách biểu diễn trên cùng đồ thị

### 12.1. Danh sách kề và ma trận phải mô tả cùng tập cạnh

Để so hai bản Prim:

- Mọi cạnh vô hướng được thêm hai chiều trong danh sách kề.
- Ma trận đối xứng.
- Với cạnh song song, ma trận giữ trọng số nhỏ nhất.
- Khuyên không được chọn.
- Cạnh trọng số \(0\) và âm vẫn là cạnh tồn tại.
- Sentinel không trùng trọng số hợp lệ.

Nếu một bản bỏ cạnh \(0\) vì coi \(0\) là không cạnh, hai chương trình đang giải hai đồ thị khác nhau. So thuật toán lúc đó không giúp xác định đúng nguyên nhân.

### 12.2. So tổng và tính hợp lệ, không nhất thiết so tập cạnh

Nếu có nhiều MST:

- Tổng trọng số tối ưu phải bằng nhau.
- Tập cạnh có thể khác.
- Cha của một đỉnh có thể khác.
- Thứ tự chấp nhận và in cạnh có thể khác.

Muốn kiểm tra tập cạnh được trả:

1. Mọi mã cạnh thuộc đầu vào.
2. Có đúng \(n-1\) cạnh nếu cần MST.
3. Không có chu trình.
4. Nối được tất cả đỉnh.
5. Tổng trọng số theo các mã đó bằng số đã in.

Những điều này xác nhận một cây hợp lệ. Để xác nhận tối ưu, cần chứng minh thuật toán hoặc đối chiếu với một phương án tối ưu độc lập trên dữ liệu phù hợp.

### 12.3. So với Kruskal trên dữ liệu nhỏ

Kruskal sắp xếp danh sách cạnh và dùng DSU để chọn các cạnh không tạo chu trình.

Khi tự luyện, có thể dùng nó làm một cách đối chiếu khác:

- Cùng kết luận có hay không có MST.
- Cùng tổng trọng số khi có.
- Nếu bài yêu cầu rừng, cùng tổng tối ưu của rừng và cùng số thành phần.

Với \(n\) cực nhỏ, cũng có thể liệt kê các tập \(n-1\) cạnh, kiểm tra cây rồi lấy tổng nhỏ nhất. Cách đó chỉ dùng cho đối chiếu nhỏ vì số tập tăng nhanh.

Không cần bắt các thuật toán chọn cùng mã cạnh ở các nhóm trọng số bằng nhau.

## 13. Những lỗi cài đặt thường gặp

### 13.1. Đánh dấu đã chọn ngay khi push

Một đỉnh có thể nhận key tốt hơn trước khi tới lượt được chọn. `used` chỉ được gán khi lấy một bản ghi hợp lệ nhẹ nhất ra và chấp nhận đỉnh đó.

Nếu muốn lưu trạng thái “đã từng phát hiện”, nó không thay thế được trạng thái “đã nằm trong cây”. Trong Prim, các đỉnh đã phát hiện nhưng chưa chọn vẫn cần được giảm key.

### 13.2. Cộng cả những bản ghi heap đã cũ

Lỗi:

~~~cpp
total += pq.top().first;
auto [w, u] = pq.top();
pq.pop();
if (used[u]) {
    continue;
}
~~~

Phép cộng đã xảy ra trước khi biết bản ghi có được chấp nhận không.

Cách đúng là pop, kiểm tra, đánh dấu rồi mới cộng. Mỗi đỉnh ngoài gốc đóng góp đúng một trọng số cạnh được chọn.

### 13.3. Dừng sau \(n\) lần pop

Heap có bản ghi cũ, nên số lần pop không phải số đỉnh đã chọn.

Dùng một biến `selected` chỉ tăng sau khi bản ghi được chấp nhận. Nếu tối ưu bằng cách dừng khi đủ đỉnh, điều kiện phải là:

~~~cpp
selected == n
~~~

không phải “đã lấy ra \(n\) phần tử heap”.

Một chương trình có thể chọn đủ MST trước khi heap hết, dù còn nhiều bản ghi cũ. Dừng ở thời điểm đó là hợp lệ nếu không còn công việc khác cần chúng.

### 13.4. Cập nhật key bằng tổng đường đi

Lỗi:

~~~cpp
key[v] = min(key[v], key[u] + w);
~~~

`key[u]` không phải khoảng cách từ gốc. Prim chỉ dùng trọng số cạnh mới `w` để cải thiện `key[v]`.

Nếu viết công thức tổng, chương trình có thể tạo cây khác mục tiêu ngay cả trên trọng số dương.

### 13.5. Cập nhật cả đỉnh đã nằm trong cây

Một đỉnh đã chấp nhận không cần đổi cha nữa. Nếu tiếp tục sửa `parent[u]` sau khi nó đã được chọn, danh sách cha cuối có thể không còn là cây mà tổng đã được tính.

Giữ điều kiện:

~~~cpp
!used[v]
~~~

trước khi giảm key và cập nhật cha.

Khuyên được bỏ qua tự nhiên vì tại lúc quét cạnh của \(u\), `used[u]` đã đúng.

### 13.6. Quên một chiều cạnh vô hướng

Nếu chỉ thêm `adj[u].push_back(v)`, chương trình có thể coi một đồ thị liên thông là không thể phủ từ gốc, hoặc tối ưu trên một tập cạnh sai.

Ví dụ đầu vào cạnh `1 0 5` vẫn phải cho phép đi từ gốc \(0\) tới \(1\). Thứ tự viết hai đầu mút không phải chiều cạnh.

Với ma trận, cập nhật cả `matrix[u][v]` và `matrix[v][u]`.

### 13.7. Dùng \(0\) cho không có cạnh

Cạnh \(0\) là một ứng viên hợp lệ. Nếu chương trình bỏ qua mọi ô bằng \(0\), nó có thể bỏ mất cạnh tối ưu hoặc làm đồ thị bị ngắt giả.

Dùng sentinel lớn hoặc cờ tồn tại riêng. Không dùng \(-1\) làm không cạnh nếu \(-1\) cũng có thể là trọng số thật.

### 13.8. Ghi đè cạnh song song trong ma trận

Lỗi:

~~~cpp
matrix[u][v] = w;
~~~

Nếu một cạnh nhẹ đọc trước rồi cạnh nặng đọc sau, cạnh nặng sẽ thay thế nó và làm tăng đáp án sai.

Cần lấy min. Nếu lưu mã cạnh, chỉ đổi mã khi cập nhật đúng cạnh đang được giữ; có thể chọn một trong các mã bằng trọng số theo quy tắc hòa của đề.

### 13.9. Cộng `INF` khi đồ thị không liên thông

Trong bản ma trận, luôn kiểm tra key được chọn có hữu hạn trước khi cộng. Nếu không, tổng có thể tràn hoặc trở thành một số lớn vô nghĩa.

Trong bản heap, heap rỗng chưa đồng nghĩa đã phủ hết đồ thị. Kiểm tra số đỉnh đã chấp nhận.

Đồ thị không liên thông là một trường hợp đầu ra có ý nghĩa, không phải lỗi kỹ thuật cần “sửa” bằng một cạnh miễn phí không có trong đầu vào.

### 13.10. Dùng giá trị âm để báo thất bại nội bộ

Nếu cạnh âm được cho phép, tổng \(-1\), \(-5\) hoặc bất kỳ số âm trong cận có thể là đáp án hợp lệ.

Một hàm có thể trả:

- Cờ thành công cùng tổng.
- `optional<long long>` cho kết quả MST.
- Một cấu trúc chứa số đỉnh hoặc số thành phần.

Nếu đề yêu cầu in \(-1\) khi không có MST, vẫn có thể dùng trạng thái riêng bên trong rồi in đúng định dạng cuối cùng. Không dùng `total == -1` để suy ra không thể khi miền đáp án cho phép \(-1\).

### 13.11. Heap mặc định là max-heap

Trong C++:

~~~cpp
priority_queue<pair<long long, int>> pq;
~~~

lấy cặp lớn nhất trước. Prim cần cạnh hoặc key nhỏ nhất.

Dùng:

~~~cpp
priority_queue<Item, vector<Item>, greater<Item>> pq;
~~~

như chương trình mẫu, hoặc một comparator tương đương được kiểm tra rõ ràng.

Lấy cạnh lớn nhất theo cùng ý tưởng lát cắt có thể phục vụ cây khung lớn nhất, nhưng không phải mục tiêu MST của bài này.

### 13.12. So sánh trọng số bằng phép trừ trong comparator

Một comparator kiểu:

~~~cpp
return a.weight - b.weight > 0;
~~~

có thể làm phép trừ vượt miền nếu các trọng số lớn và khác dấu.

So trực tiếp:

~~~cpp
return a.weight > b.weight;
~~~

để tạo cách ưu tiên phù hợp. Dùng comparator thỏa thứ tự hợp lệ; không dùng `>=` thay cho `>` trong một cấu trúc cần so sánh nghiêm ngặt.

### 13.13. Chỉ đổi kiểu của tổng

Dù `total` là `long long`, chương trình vẫn có thể sai nếu:

- Trọng số đọc vào `int` nhưng vượt miền.
- `key` dùng `int`.
- Trường trọng số của heap dùng `int`.
- Hiệu tọa độ được tính bằng `int` trước khi gán sang kiểu rộng.
- Hàm trả về `int` rồi làm mất phần giá trị.

Kiểm tra toàn bộ luồng dữ liệu trọng số. Theo chương trình minh họa, các chỉ số đỉnh có thể là `int`, nhưng trọng số và tổng dùng `long long`.

### 13.14. Chuyển danh sách kề sang ma trận chỉ vì muốn dễ code

Với \(n\) rất lớn, chi phí \(n^2\) có thể vượt cả thời gian lẫn bộ nhớ dù số cạnh đầu vào nhỏ.

Ngược lại, dựng danh sách hàng chục triệu cạnh cho một đồ thị đầy đủ ngầm có thể lãng phí khi mỗi trọng số tính được tức thời.

Biểu diễn là một phần của lời giải theo ràng buộc, không phải một chi tiết có thể đổi tùy ý sau khi đã phân tích độ phức tạp.

## 14. Bộ kiểm thử có chủ đích

### 14.1. Một đỉnh, không có cạnh

Đầu vào:

~~~text
1 0
~~~

Bản heap ở mục 6 in:

~~~text
0
0
~~~

Một cây trên một đỉnh không cần cạnh nào, tổng bằng \(0\). Không được báo không thể vì thiếu cạnh.

Nếu thêm một khuyên âm tại đỉnh duy nhất, đáp án vẫn bằng \(0\): cây khung không chứa khuyên.

### 14.2. Nhiều đỉnh, không có cạnh

~~~text
3 0
~~~

Bản MST phải in:

~~~text
IMPOSSIBLE
~~~

Bản rừng khung trả ba thành phần, không chọn cạnh nào, tổng \(0\). Hai kết quả khác nhau vì hợp đồng bài toán khác nhau.

### 14.3. Một cạnh với thứ tự đầu mút đảo

~~~text
2 1
1 0 5
~~~

MST có tổng \(5\). Với bản heap, dòng cạnh là:

~~~text
0 1 0
~~~

Ca này kiểm tra việc thêm cả hai chiều. Đồ thị vô hướng không phụ thuộc dòng cạnh viết đầu nào trước.

### 14.4. Cạnh \(0\) và cạnh âm

~~~text
4 5
0 1 -4
0 2 0
1 2 -2
1 3 5
2 3 1
~~~

Một MST chọn các mã \(0,2,4\), trọng số:

\[
-4-2+1=-5.
\]

Đầu ra của bản heap:

~~~text
-5
3
0 1 0
1 2 2
2 3 4
~~~

Ca này kiểm tra trọng số âm, cạnh \(0\), kiểu tổng và quy ước thất bại.

Nếu chương trình báo không thể chỉ vì tổng âm, cách phân loại kết quả đang sai.

### 14.5. Cạnh song song và khuyên âm

~~~text
2 3
0 1 8
0 1 -3
0 0 -100
~~~

MST chọn cạnh mã \(1\), tổng \(-3\). Khuyên \(-100\) không được chọn.

Bản ma trận phải giữ trọng số \(-3\) cho cặp \(0,1\), bất kể thứ tự hai cạnh song song được đọc. Đảo thứ tự các dòng cạnh không làm đổi tổng tối ưu, dù mã cạnh đầu vào thay đổi theo cách đánh số.

### 14.6. Có nhiều MST

~~~text
3 3
0 1 1
1 2 1
0 2 1
~~~

Mọi tập hai cạnh bất kỳ tạo một cây, tổng \(2\). Không yêu cầu hai bản cài đặt chọn cùng mã cạnh nếu đề chỉ yêu cầu một MST bất kỳ.

Một bộ chấm tự viết nên kiểm tra tính hợp lệ và tổng, thay vì so cứng danh sách cạnh của một đáp án mẫu.

### 14.7. Bản ghi heap cũ

Dùng ví dụ năm đỉnh ở mục 6. Key của một số đỉnh được cải thiện nhiều lần trước khi chấp nhận.

Tổng phải bằng \(8\), không tăng thêm khi các bản ghi cũ được pop. Số cạnh được in phải đúng \(4\), không phụ thuộc số phần tử từng có trong heap.

Có thể quan sát các bộ đếm khi tự luyện:

- Số lần push.
- Số lần pop.
- Số lần bỏ bản ghi cũ.
- Số đỉnh được chấp nhận.

Chỉ số cuối cùng phải bằng \(n\) khi có MST. Các bộ đếm khác có thể lớn hơn.

### 14.8. Đồ thị đã là cây

~~~text
4 3
0 1 7
1 2 -2
1 3 4
~~~

Cây khung duy nhất là toàn bộ ba cạnh, tổng \(9\).

Ca này giúp tách lỗi duyệt và cộng trọng số khỏi vấn đề lựa chọn giữa nhiều cạnh: không có phương án cạnh thay thế nào trong đồ thị.

### 14.9. Đồ thị không liên thông có cạnh rất nhẹ ở phần khác

~~~text
4 2
0 1 3
2 3 -5
~~~

Bản MST in `IMPOSSIBLE`, không in \(3\), cũng không tự nối hai phần bằng cạnh \(0\).

Bản rừng trả tổng \(-2\), hai thành phần, hai cạnh được chọn.

### 14.10. Tổng vượt miền 32 bit

~~~text
4 3
0 1 1000000000000
1 2 1000000000000
2 3 1000000000000
~~~

Tổng MST:

\[
3\,000\,000\,000\,000.
\]

Ca này vẫn nằm trong ràng buộc trọng số của hai chương trình mẫu. Kiểm tra cả cách đọc, key, heap và tổng.

### 14.11. Đồ thị dày và đồ thị đầy đủ ngầm

Với một số đỉnh nhỏ, tạo trọng số cho mọi cặp:

- Chạy bản ma trận.
- Chuyển cùng các cạnh sang danh sách kề rồi chạy bản heap.
- Nếu dùng hàm trọng số, tính cùng ma trận cho bộ đối chiếu nhỏ.

Tổng phải bằng nhau, dù cạnh hòa được chọn khác nhau.

Với dữ liệu lớn hơn, đánh giá theo số phép quét và bộ nhớ, không chỉ một thời gian chạy trên ca nhỏ.

## 15. Các phép biến đổi giúp kiểm tra tính nhất quán

### 15.1. Đổi tên đỉnh

Hoán vị nhãn đỉnh và đổi mọi cạnh theo cùng hoán vị. Kết luận liên thông và tổng MST phải giữ nguyên.

Gốc mới có thể khác đối tượng gốc cũ nếu chương trình luôn bắt đầu tại \(0\). Điều đó vẫn không làm đổi tổng tối ưu khi đồ thị liên thông.

Nếu tổng đổi chỉ vì đổi tên đỉnh, hãy kiểm tra chiều cạnh, quy tắc chọn key và dữ liệu không được khởi tạo đầy đủ.

### 15.2. Thay thứ tự dòng cạnh

Giữ nguyên đồ thị, đổi thứ tự các cạnh:

- Tổng MST giữ nguyên.
- Tính khả thi giữ nguyên.
- Mã cạnh thay theo thứ tự dòng.
- Các cạnh được chọn khi hòa có thể khác.

Nếu bản ma trận đổi tổng khi đảo hai cạnh song song, có thể nó đang ghi đè thay vì lấy min.

### 15.3. Thêm một cạnh không làm đáp án tối ưu tăng

Nếu đồ thị ban đầu liên thông, thêm một cạnh mới tạo thêm lựa chọn cây khung nhưng không xóa các cây cũ.

Vì vậy, tổng MST mới không lớn hơn tổng cũ. Nó có thể bằng nhau hoặc giảm.

Nếu thêm một khuyên, tổng không đổi vì khuyên không thuộc cây. Nếu thêm một bản sao của cạnh đang có cùng trọng số, tổng cũng không đổi, dù số bản ghi kề tăng.

Các tính chất này kiểm tra được cách xử lý cạnh bổ sung mà không cần biết trước toàn bộ cây tối ưu.

### 15.4. Cộng cùng một hằng số vào mọi trọng số

Với đồ thị liên thông có \(n\) đỉnh, mọi cây khung có đúng \(n-1\) cạnh.

Nếu thay:

\[
w'(e)=w(e)+c,
\]

thì mọi cây tăng tổng đúng \((n-1)c\). Do đó:

\[
\operatorname{MST}(w')
=
\operatorname{MST}(w)+(n-1)c.
\]

Tập các cây tối ưu giữ nguyên vì mọi cây nhận cùng phần cộng thêm.

Phép biến đổi chỉ nên dùng khi các trọng số mới và phép tính tổng còn nằm trong miền hợp lệ của bài kiểm tra. Không tạo tràn rồi dùng kết quả làm bằng chứng cho thuật toán.

Đối với rừng trên cùng \(c_\text{comp}\) thành phần, số cạnh của mỗi rừng khung là \(n-c_\text{comp}\), nên phần tăng tương ứng là \((n-c_\text{comp})c\).

### 15.5. Kiểm tra cấu trúc cây bằng DSU

Nếu chương trình trả mã cạnh, một bộ kiểm tra riêng có thể:

1. Khởi tạo DSU với \(n\) tập.
2. Duyệt từng cạnh được trả.
3. Nếu hai đầu đã cùng tập, tập cạnh có chu trình.
4. Nếu khác tập, hợp nhất.
5. Kiểm tra đủ \(n-1\) cạnh và còn một tập khi cần MST.
6. Cộng trọng số đầu vào của chính các mã đó để đối chiếu tổng in ra.

Bộ kiểm tra này xác nhận cây hợp lệ; so tổng với Kruskal hoặc vét cạn nhỏ giúp kiểm tra thêm tính tối ưu.

Trong đa đồ thị, chỉ lưu hai đầu mút mà không có mã có thể chưa đủ xác định trọng số đã chọn. Mã cạnh giúp bộ đối chiếu không nhầm một cạnh song song nặng với cạnh nhẹ.

## 16. Đọc ràng buộc và kết quả chấm để chọn đúng cách cài đặt

### 16.1. So sánh chi phí theo biểu diễn

| Cách cài đặt | Thời gian chính | Bộ nhớ tổng theo cách lưu | Khi thường phù hợp |
|---|---|---|---|
| Danh sách kề và heap lazy | \(O(n+m\log(m+2))\) | \(O(n+m)\) | Đồ thị thưa, số đỉnh lớn |
| Ma trận và quét key | \(O(n^2+m)\) nếu đọc danh sách cạnh | \(O(n^2)\) | Số đỉnh vừa, đồ thị dày hoặc đã có ma trận |
| Trọng số ngầm và quét key | \(O(n^2)\) nếu tính mỗi trọng số \(O(1)\) | \(O(n)\) ngoài dữ liệu gốc | Đồ thị đầy đủ tính cạnh theo công thức |

Nếu đầu vào vốn là ma trận, đọc dữ liệu đã cần \(O(n^2)\). Chuyển nó thành danh sách kề không tự làm tổng công việc đầu vào nhỏ đi.

Nếu đầu vào chỉ chứa \(m\) cạnh thưa, dựng ma trận làm phát sinh \(n^2\) ô vốn không cần có. Đó là chi phí do lời giải tạo ra.

### 16.2. Ba mức ràng buộc minh họa

**\(n=200\,000,\ m=300\,000\).**

- Quét \(n\) đỉnh ở mỗi bước tạo cỡ \(4\cdot10^{10}\) lượt kiểm tra.
- Ma trận trọng số 8 byte cần cỡ \(320\) GB dữ liệu thô.
- Danh sách kề và heap là hướng trực tiếp hơn.

**\(n=1\,800\), đồ thị rất dày hoặc đã cho ma trận.**

- Ma trận có \(3\,240\,000\) ô.
- Nếu mỗi ô 8 byte, khoảng \(25{,}92\) MB dữ liệu thô.
- Prim quét có cỡ \(n^2\) phép chọn và cập nhật, có thể phù hợp nếu tổng bộ nhớ và thời gian cho phép.

**\(n=4\,000\), đồ thị đầy đủ từ tọa độ.**

- Có \(7\,998\,000\) cạnh vô hướng giữa các cặp khác nhau.
- Dựng và lưu toàn bộ cạnh tạo nhiều dữ liệu.
- Prim ngầm quét cỡ \(16\) triệu cặp cập nhật theo cận \(n^2\), đồng thời không cần lưu ma trận cạnh.

Các con số là đếm dữ liệu và công việc, không phải kết quả đo trên một hệ thống chấm cụ thể. Quyết định cuối cùng vẫn dựa vào giới hạn giây, byte và chi phí hàm trọng số.

### 16.3. Bảng khoanh vùng lỗi từ hệ thống chấm

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Tổng lớn hơn đáp án dù cây hợp lệ | Có cập nhật bằng `key[u] + w`, dùng max-heap hoặc đánh dấu lúc push không? |
| Tổng tăng sau khi chọn đủ đỉnh | Có cộng các bản ghi heap cũ không? |
| Cây in ra không khớp tổng | Có thay cha của đỉnh đã dùng, hoặc lưu nhầm mã cạnh song song không? |
| Cây có chu trình | Có chấp nhận một cạnh khi đỉnh đến đã ở trong cây không? |
| Đồ thị liên thông bị báo không thể | Có quên cạnh ngược hoặc coi trọng số \(0\) là không cạnh không? |
| Đồ thị rời vẫn in một tổng nhỏ | Có kiểm tra đủ số đỉnh đã chọn không? |
| Sai khi có cạnh âm | Có cấm trọng số âm, dùng tổng âm làm lỗi hoặc bỏ cạnh âm không? |
| Sai theo thứ tự đọc cạnh | Ma trận có ghi đè cạnh song song thay vì lấy min không? |
| Sai khi tổng lớn | Key, heap, trọng số và tổng có cùng kiểu đủ rộng không? |
| Runtime Error khi rời rạc | Có truy cập đỉnh \(-1\) hoặc cộng `INF` trước khi phát hiện thất bại không? |
| Time Limit Exceeded | Có dùng phép quét \(n^2\) cho \(n\) quá lớn hoặc duyệt toàn bộ cạnh sau mỗi đỉnh không? |
| Memory Limit Exceeded | Có dựng ma trận hoặc toàn bộ đồ thị đầy đủ khi chỉ cần tính cạnh tại chỗ không? |

Nếu cây đúng cấu trúc nhưng tổng sai, kiểm tra lại mã cạnh và phép cộng trước khi thay thuật toán. Nếu tổng đúng nhưng cây sai, kiểm tra cách lưu cha, thời điểm cập nhật và định dạng đầu ra.

Không dùng việc “khớp tổng” để bỏ qua cây minh chứng khi đề yêu cầu in cây.

## 17. Bài tập tự luyện

### Bài 1 — Chọn biểu diễn

Đề yêu cầu MST cho ba trường hợp:

1. \(n=150\,000,\ m=250\,000\), đầu vào danh sách cạnh.
2. \(n=1\,500\), đầu vào ma trận trọng số.
3. \(n=3\,000\), mọi cặp điểm có cạnh, trọng số tính được từ tọa độ trong \(O(1)\).

Với mỗi trường hợp, chọn một cách cài Prim, nêu cận thời gian và bộ nhớ. Chỉ ra phần dữ liệu nào không cần dựng thêm.

### Bài 2 — Theo dõi key

Đồ thị vô hướng:

~~~text
0 -- 1, trọng số 9
0 -- 2, trọng số 4
2 -- 1, trọng số 2
1 -- 3, trọng số 3
2 -- 3, trọng số 8
~~~

Bắt đầu tại \(0\).

1. Sau khi chọn \(0\), key của \(1,2,3\) là gì?
2. Đỉnh nào được chọn tiếp?
3. Sau khi chọn \(2\), key thay đổi thế nào?
4. MST có tổng bao nhiêu?

### Bài 3 — Heap cũ

Một đỉnh \(v\) lần lượt nhận key \(12,7,1\) trước khi được chọn.

1. Heap lazy có thể chứa những bản ghi nào cho \(v\)?
2. Khi lấy bản ghi \((7,v)\) ra sau khi \(v\) đã được chọn, cần làm gì?
3. Vì sao không dừng sau đúng \(n\) lần pop?

### Bài 4 — Ma trận và cạnh song song

Các cạnh giữa \(0,1\) lần lượt có trọng số \(5,-2,9\).

1. Ma trận phải giữ giá trị nào?
2. Nếu có thêm khuyên \(0-0\) trọng số \(-100\), nó có thuộc MST không?
3. Nếu chỉ có hai đỉnh này, tổng MST là bao nhiêu?

### Bài 5 — Không liên thông

Đồ thị có sáu đỉnh:

- Cạnh \(0-1\), trọng số \(4\).
- Cạnh \(1-2\), trọng số \(-1\).
- Cạnh \(3-4\), trọng số \(2\).
- Đỉnh \(5\) cô lập.

1. Có MST toàn đồ thị không?
2. Rừng khung nhỏ nhất có bao nhiêu thành phần và bao nhiêu cạnh?
3. Tổng của rừng là bao nhiêu?

### Bài 6 — Prim hay Dijkstra?

Có các cạnh \(0-1\) trọng số \(10\), \(0-2\) trọng số \(6\), \(2-1\) trọng số \(6\).

1. MST chọn những cạnh nào?
2. Khoảng cách nhỏ nhất từ \(0\) tới \(1\) là bao nhiêu?
3. Đường từ \(0\) tới \(1\) trên MST dài bao nhiêu?
4. Hai công thức cập nhật key và dist khác nhau ở đâu?

### Bài 7 — Biến đổi trọng số

Một đồ thị liên thông có \(8\) đỉnh, tổng MST ban đầu bằng \(20\). Cộng \(3\) vào trọng số mọi cạnh.

1. Tổng MST mới bằng bao nhiêu?
2. Một cây tối ưu cũ có còn tối ưu không?
3. Vì sao không cần biết cây cụ thể để trả lời?

### Bài 8 — Trọng số ngầm

Bốn điểm:

~~~text
(0,0), (3,0), (3,2), (0,2)
~~~

Đồ thị đầy đủ có trọng số Manhattan.

1. Tìm tổng MST.
2. Có cần lưu một ma trận \(4\times4\) để chạy Prim không?
3. Với \(n\) điểm, chi phí bộ nhớ phụ có thể giảm còn bao nhiêu nếu tính cạnh tại chỗ?

## 18. Hướng dẫn tự đối chiếu bài tập

### Bài 1

1. Danh sách kề và heap lazy: \(O(n+m\log(m+2))\) thời gian, \(O(n+m)\) bộ nhớ. Không dựng ma trận \(n^2\).
2. Ma trận và quét: \(O(n^2)\) thời gian, \(O(n^2)\) bộ nhớ gồm ma trận đầu vào. Không bắt buộc thêm heap hoặc chuyển mọi cạnh thành một danh sách lớn.
3. Prim ngầm và quét: \(O(n^2)\) thời gian nếu hàm trọng số \(O(1)\), \(O(n)\) bộ nhớ phụ. Không dựng toàn bộ cạnh hoặc ma trận trọng số.

Các lựa chọn này vẫn phải được kiểm tra theo giới hạn byte và giây của đề.

### Bài 2

Sau khi chọn \(0\):

~~~text
key[1] = 9
key[2] = 4
key[3] = INF
~~~

Chọn \(2\), rồi cập nhật:

~~~text
key[1] = 2, cha là 2
key[3] = 8, cha là 2
~~~

Tiếp theo chọn \(1\), làm `key[3] = 3`. Cuối cùng chọn \(3\).

MST có các trọng số \(4,2,3\), tổng \(9\).

### Bài 3

Heap có thể giữ cả \((12,v),(7,v),(1,v)\).

Sau khi \(v\) đã được chọn, các bản ghi khác của nó phải bị bỏ qua và không cộng thêm tổng. Số lần pop có thể lớn hơn số đỉnh vì bản ghi cũ, nên phải đếm số lần chấp nhận đỉnh.

### Bài 4

Ma trận giữ trọng số \(-2\), là cạnh nhẹ nhất giữa \(0,1\).

Khuyên không thuộc cây khung. Với hai đỉnh và các cạnh đã nêu, MST có một cạnh trọng số \(-2\), tổng \(-2\).

### Bài 5

Không có MST toàn đồ thị.

Có ba thành phần:

~~~text
{0,1,2}
{3,4}
{5}
~~~

Rừng có:

\[
n-c=6-3=3
\]

cạnh, tổng:

\[
4-1+2=5.
\]

Đỉnh cô lập tạo cây một đỉnh, không có cạnh và không cộng trọng số.

### Bài 6

MST chọn hai cạnh trọng số \(6\), tổng \(12\).

Khoảng cách ngắn nhất từ \(0\) tới \(1\) trong đồ thị gốc là \(10\). Trên MST, đường tương ứng dài \(12\).

Prim cập nhật bằng trọng số cạnh `w`. Dijkstra cập nhật bằng tổng `dist[u] + w`.

### Bài 7

Mỗi cây khung có \(7\) cạnh, nên mọi cây tăng cùng \(7\cdot3=21\).

Tổng MST mới là:

\[
20+21=41.
\]

Mọi cây tối ưu cũ vẫn tối ưu, vì thứ hạng tổng của các cây không thay đổi khi chúng cùng được cộng một lượng.

### Bài 8

Hai cạnh dọc hình chữ nhật có trọng số \(2\), và cần một cạnh ngang trọng số \(3\) để nối hai phía.

MST có tổng:

\[
2+2+3=7.
\]

Không cần lưu ma trận. Prim có thể tính Manhattan từ tọa độ khi cập nhật key, dùng \(O(n)\) bộ nhớ phụ với thời gian \(O(n^2)\).

## 19. Quy trình cài Prim theo biểu diễn đồ thị

1. **Xác nhận bài toán:** đồ thị vô hướng, cần MST toàn đồ thị hay rừng khung.
2. **Đọc cận \(n,m\):** tính chi phí \(n^2\), số bản ghi kề và số byte cần lưu.
3. **Chọn biểu diễn:** danh sách kề, ma trận hoặc hàm trọng số ngầm.
4. **Định nghĩa key:** trọng số một cạnh từ tập đã chọn ra ngoài, không phải tổng đường đi.
5. **Khởi tạo gốc:** key bằng \(0\), không có cạnh cha.
6. **Chọn min đúng cách:** min-heap cho bản thưa, quét key cho bản dày hoặc ngầm.
7. **Chấp nhận trước khi cộng:** bỏ bản ghi cũ và đỉnh đã dùng, rồi mới cộng trọng số.
8. **Cập nhật phần ngoài cây:** chỉ so cạnh mới với key và lưu cha, mã cạnh tương ứng.
9. **Phát hiện không liên thông:** đếm đỉnh được chọn hoặc kiểm tra key nhỏ nhất bằng `INF`.
10. **Kiểm soát số:** cạnh âm và \(0\) hợp lệ; kiểu tổng đủ rộng; sentinel không trùng trọng số thật.
11. **Kiểm tra đầu ra:** đủ số cạnh, liên thông, không chu trình, mã cạnh và tổng khớp nhau.
12. **Đối chiếu nhỏ:** dùng bản Prim khác, Kruskal hoặc vét cạn khi số cạnh rất nhỏ.

Prim giữ cùng một bất biến qua các cách cài đặt: mỗi key là cạnh tốt nhất nối một đỉnh ngoài cây với tập đã chọn. Biểu diễn đồ thị quyết định cách tìm và cập nhật các key đó, từ đó quyết định lời giải có phù hợp giới hạn thời gian và bộ nhớ hay không.
