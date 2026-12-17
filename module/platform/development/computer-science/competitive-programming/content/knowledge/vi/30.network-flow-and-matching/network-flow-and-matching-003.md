# Cài đặt max flow và thuật toán Dinic

Dinic tìm luồng lớn nhất bằng nhiều pha. Mỗi pha dùng BFS chia mạng dư thành các mức, rồi đẩy một luồng chặn qua những cạnh đi tới mức kế tiếp. Thay vì tìm lại toàn bộ cấu trúc đường tăng sau mỗi lần đẩy nhỏ, thuật toán khai thác nhiều đường ngắn nhất trong cùng một đồ thị mức.

Một cài đặt đúng cần giữ ba lớp thông tin riêng:

- **Dung lượng dư:** hướng nào còn có thể tăng hoặc hủy luồng cũ?
- **Level:** cạnh nào được phép dùng trong pha hiện tại?
- **Ptr:** từ vị trí nào trong danh sách kề cần tiếp tục tìm, để không quét lại những lựa chọn đã thất bại?

Bài học xây dựng bản C++17 lưu các cạnh theo từng cặp liên tiếp, cạnh ghép cặp có chỉ số `id ^ 1`. Mã nhận cạnh song song, hai cạnh gốc ngược chiều độc lập và cạnh tự nối. Sau max flow, ta còn đọc được luồng trên từng cạnh đầu vào và một lát cắt có dung lượng bằng giá trị luồng để kiểm chứng kết quả.

## 1. Hợp đồng của bài luồng lớn nhất

Cho một mạng có hướng với n đỉnh, nguồn s và đích t khác nhau. Mỗi cạnh gốc e có dung lượng nguyên không âm c(e). Một luồng hợp lệ f thỏa:

\[
0\le f(e)\le c(e).
\]

Tại mọi đỉnh ngoài s,t, tổng luồng vào bằng tổng luồng ra. Nguồn có thể phát lượng ròng, đích nhận cùng lượng ròng đó.

Giá trị luồng là:

\[
|f|=\sum_{e\text{ đi ra }s}f(e)
    -\sum_{e\text{ đi vào }s}f(e).
\]

Không chỉ lấy tổng cạnh đi ra nguồn nếu đầu vào còn có các cạnh gốc đi vào nguồn mang luồng. Định nghĩa tổng ròng áp dụng cho mạng tổng quát. Tương tự, tại t lấy tổng vào trừ tổng ra.

Mục tiêu max flow là làm lớn nhất |f|. Dung lượng giới hạn **lượng**, không phải chi phí đường đi. Cạnh dung lượng 100 không có nghĩa đi qua cạnh đó phải trả 100.

### Cần nguồn khác đích

Nếu s=t, khái niệm “đẩy từ nguồn tới đích” trong vòng lặp thông thường không có cùng hợp đồng. Một hàm DFS trả ngay lượng đẩy khi u=t có thể làm vòng max flow cộng vô hạn dù không dùng cạnh nào.

Bài chính yêu cầu s khác t. Một thư viện tổng quát nên kiểm tra hoặc công bố rõ điều kiện này, không để nguồn bằng đích đi vào cùng vòng lặp mà chưa định nghĩa kết quả.

### Luồng không nhất thiết đi trên một đường duy nhất

Nghiệm có thể chia lượng qua nhiều nhánh. Dung lượng nguyên cho phép tìm một nghiệm tối ưu nguyên, nhưng không bắt buộc toàn bộ lượng từ một đỉnh chỉ đi qua một cạnh.

Nếu một bài ứng dụng cần giữ nguyên một tác vụ lớn trên một máy, hoặc một gói không được chia, phải chứng minh mô hình luồng vẫn biểu diễn đúng điều đó. Dinic giải mạng đã dựng, không tự bổ sung ràng buộc lựa chọn nguyên khối.

## 2. Cặp cạnh dư: cho phép tăng và hủy luồng

Với một cạnh gốc u->v dung lượng c và luồng hiện tại f, mạng dư có:

- Cạnh thuận còn tăng được c-f.
- Cạnh ngược còn hủy được f.

Khởi tạo một cặp cạnh:

```text
u -> v, residual = c
v -> u, residual = 0
```

Khi đẩy delta theo một cạnh dư id:

```cpp
edges[id].residual -= delta;
edges[id ^ 1].residual += delta;
```

Nếu id là cạnh thuận, đây là tăng luồng gốc. Nếu id là cạnh ngược, đây là giảm luồng đã gửi trên cạnh gốc. Cập nhật hai hướng cùng lượng giữ đúng miền 0<=f<=c.

### Vì sao phải có hướng hủy?

Giả sử đã chọn một đường làm tắc một lựa chọn cần thiết về sau. Một đường tăng mới có thể đi ngược qua một đoạn cũ để hủy đoạn ấy, rồi chuyển lượng sang đường khác.

Ví dụ các cạnh dung lượng 1:

```text
s -> a
s -> b
a -> x
a -> y
b -> x
x -> t
y -> t
```

Nếu lần đầu gửi s-a-x-t, còn đường dư:

```text
s -> b -> x -> a -> y -> t
```

Đoạn x->a là cạnh dư ngược, hủy việc a đưa lượng tới x. Kết quả cuối là hai đường s-b-x-t và s-a-y-t. Không có cạnh dư ngược, thuật toán có thể dừng sai ở 1 thay vì 2.

BFS hoặc DFS phải đọc mạng dư hiện tại, gồm cả những cạnh ngược đã có dung lượng dương. Không chỉ xét các cạnh gốc còn chỗ.

## 3. Lưu cạnh ghép cặp bằng id XOR 1

Mỗi lần thêm một cạnh gốc, append hai bản ghi vào một vector toàn cục:

```text
id = 2k:     cạnh thuận
id = 2k+1:   cạnh dư ngược
```

Khi đó:

\[
(2k)\mathbin{\operatorname{xor}}1=2k+1,
\qquad
(2k+1)\mathbin{\operatorname{xor}}1=2k.
\]

Danh sách kề của mỗi đỉnh chỉ lưu các id để tra bản ghi:

```cpp
struct Edge {
    int to;
    long long residual;
};

vector<Edge> edges;
vector<vector<int>> adjacency;
```

Với cạnh u->v, lưu id thuận ở adjacency[u], id ngược ở adjacency[v]. Cả hai phải được thêm liên tiếp và không xóa hoặc sắp lại vector edges sau khi đã tạo các cặp.

### Cạnh song song

Hai cạnh cùng u->v có hai cặp dư riêng. Chúng không dùng chung một cờ hoặc một bản ghi dung lượng. Nhờ đó có thể khôi phục luồng của từng id đầu vào.

Có thể có những mô hình gộp dung lượng song song để chỉ tính giá trị, nhưng khi đề yêu cầu luồng từng cạnh, gộp sẽ cần cách tách kết quả lại. Bản cài này giữ nguyên danh tính cạnh.

### Hai cạnh gốc ngược chiều độc lập

Nếu đầu vào có u->v dung lượng 5 và v->u dung lượng 7, phải tạo **hai cặp**, tổng cộng bốn bản ghi dư.

Cạnh dư ngược của u->v không phải chính cạnh gốc v->u. Một cái cho hủy luồng cũ trên cạnh dung lượng 5, cái kia là một lựa chọn chuyển lượng có dung lượng 7 độc lập.

Nhầm chúng thành một cặp sẽ làm sai khôi phục luồng và có thể thay đổi tập nghiệm mà đầu vào cho phép.

### Cạnh tự nối

Với u=v, hai id của cặp cùng được thêm vào adjacency[u]. Vector edges toàn cục vẫn giữ đúng id và id^1, không có vấn đề chỉ số ngược do hai đầu trùng nhau.

Trong Dinic, tự nối không thỏa level[v]=level[u]+1, nên không được dùng để đẩy trong đồ thị mức. Nó không giúp tăng lượng ròng từ s tới t; giữ luồng 0 trên tự nối vẫn hợp lệ.

Cách lưu bằng chỉ số ngược trong từng vector kề cũng có thể đúng, nhưng khi tự nối hai bản ghi nằm trong cùng vector, phải tính chỉ số riêng cẩn thận. Không ghép hai phong cách lưu trong cùng một hàm addEdge.

## 4. BFS xây đồ thị mức

Bắt đầu mỗi pha, đặt mọi level=-1. Gán level[s]=0 và BFS chỉ đi qua cạnh dư có residual>0.

Khi lần đầu phát hiện v từ u:

\[
\operatorname{level}[v]=\operatorname{level}[u]+1.
\]

Level là số cạnh ít nhất từ s tới mỗi đỉnh trong **mạng dư**, không phải tổng dung lượng, số đơn vị luồng hay khoảng cách trọng số.

Nếu level[t]=-1 sau BFS đầy đủ, không còn đường tăng và có thể kết thúc max flow.

Nếu t tới được, chỉ dùng những cạnh thỏa:

\[
\operatorname{residual}(u,v)>0,
\qquad
\operatorname{level}[v]=\operatorname{level}[u]+1.
\]

Đó là các cạnh chấp nhận trong đồ thị mức. Mỗi bước tăng level đúng 1, nên các đường đang xét không có chu trình và có độ dài level[t].

### Không chỉ kiểm tra hai level khác nhau

Một cạnh từ mức 1 tới mức 3 hoặc từ mức 3 về mức 2 không thuộc đồ thị mức theo quy tắc này. Điều kiện phải là tăng đúng một, không phải `level[v] != level[u]` hay `level[v] > level[u]` tùy ý.

Những cạnh ngược mới sinh sau một lần đẩy trong pha đi về mức trước, nên không được dùng ngay trong chính đồ thị mức hiện tại. Chúng có thể trở nên hữu ích ở một pha BFS sau.

### Vì sao BFS không dừng cả thuật toán khi tìm một đường?

BFS của một pha chuẩn bị thứ tự mức cho nhiều lần đẩy. Tìm được t chỉ xác nhận còn có đường tăng, chưa tính xong max flow.

Mã bài dùng BFS đầy đủ để mọi level tới được có ý nghĩa rõ ràng. Sau đó DFS đẩy đến khi không thể tăng thêm trong đồ thị mức mới chuyển sang BFS tiếp.

## 5. Luồng chặn là gì?

Một luồng chặn trên đồ thị mức làm cho mọi đường s-t trong đồ thị mức có ít nhất một cạnh đã hết dung lượng dư. Không còn đường tăng nào chỉ dùng các cạnh đi đúng mức đó.

Luồng chặn không nhất thiết là luồng lớn nhất của mạng gốc, cũng không cần là một phương án riêng tối đa hóa toàn bộ luồng trong đồ thị mức nếu cho phép sửa qua các cạnh ngược không còn đi tới mức sau. Điều cần là chặn hết các đường đang hợp lệ theo mức của pha.

Sau khi đạt luồng chặn, chạy lại BFS. Nếu vẫn tới t, đường tăng ngắn nhất mới dài hơn mức trước; những cạnh dư ngược có thể giúp sửa các quyết định trong các pha mới.

Không dừng max flow chỉ vì DFS hiện tại không đẩy được. Nó chỉ nói pha hiện tại đã xong; cần BFS để biết toàn mạng dư đã hết đường hay chưa.

### DFS đẩy một phần lượng

Hàm send(u,t,limit) tìm cách đưa tối đa một lượng không vượt limit từ u tới t qua những cạnh đúng mức. Một cách cài đơn giản trả ngay sau khi tìm được một nhánh đẩy dương:

1. Nếu u=t, trả limit.
2. Xét cạnh đúng mức còn dư.
3. Gọi xuống với min(limit,residual).
4. Nếu con trả pushed>0, cập nhật cặp dư và trả pushed.
5. Nếu mọi lựa chọn thất bại, trả 0.

Vòng bên ngoài gọi send(s,t,INF) nhiều lần tới khi trả 0. Các lần đẩy cộng lại tạo luồng chặn, không chỉ giữ lần trả đầu tiên rồi bỏ qua các đường còn lại cùng mức.

Giá trị trả về có thể nhỏ hơn limit vì một cạnh sâu hơn là nút thắt. Luôn cập nhật theo lượng thực sự trả về, không trừ toàn bộ limit đã yêu cầu.

## 6. Con trỏ cạnh hiện tại tránh lặp công việc

Lưu ptr[u] là vị trí tiếp theo còn cần xét trong adjacency[u] của **pha hiện tại**. DFS dùng tham chiếu tới vị trí này:

```cpp
for (int& index = ptr[u]; index < adjacency[u].size(); ++index) {
    // Xét đúng một mục cạnh tại index.
}
```

Nếu một cạnh hết dư, sai mức hoặc không dẫn tới t bằng các cạnh còn dùng trong pha, những lần gọi sau không cần thử lại từ đầu.

### Vì sao được bỏ một nhánh thất bại trong cùng pha?

Các level giữ nguyên. Những cạnh thuận theo level chỉ bị giảm dung lượng khi đẩy. Dung lượng dư được tăng ở các cạnh ngược đi về mức trước, nên chúng không tạo thêm lựa chọn mới đi tới mức sau trong pha này.

Một đường đúng mức đã không còn tồn tại qua nhánh đó sẽ không tự xuất hiện lại chỉ do tiếp tục đẩy trong cùng pha. Ptr có thể tiến đơn điệu, không cần quay về đầu sau mỗi lần gọi.

### Khi một lần đẩy thành công, không tăng ptr ngay một cách mù quáng

Một cạnh có thể còn dư sau lần đẩy nhỏ vì nút thắt nằm ở sâu hơn. Giữ ptr tại cạnh đó cho phép thử tiếp những đường còn lại qua cùng cạnh đầu.

Vòng for trong mã trả ngay khi pushed>0, nên phép ++index của vòng chưa chạy. Nếu lần gọi sau không còn đẩy được hoặc cạnh đã hết dư, nó mới tiến qua cạnh tiếp theo.

### Mỗi pha phải reset ptr

Sau BFS mới, level đã thay đổi, những cạnh trước đây sai mức có thể trở thành hợp lệ. Không giữ ptr cuối pha trước rồi bắt đầu DFS của pha mới, vì có thể bỏ cả những đường tăng mới cần dùng.

Reset ptr một lần về 0 sau mỗi BFS thành công. Không reset bên trong mọi lần send, vì như vậy lại quét các cạnh thất bại nhiều lần và mất phần tối ưu hiện tại.
## 7. Bài toán hoàn chỉnh

Cho mạng có hướng n đỉnh, m cạnh, nguồn s và đích t khác nhau. Cạnh thứ i trong đầu vào có dung lượng c[i]. Hãy tìm:

1. Giá trị luồng lớn nhất.
2. Một luồng đạt giá trị đó, ghi lượng trên từng cạnh gốc.
3. Tập đỉnh R ở phía nguồn của một lát cắt nhỏ nhất, cụ thể là những đỉnh tới được từ s trong mạng dư cuối.

Ràng buộc:

\[
2\le n\le500,\qquad 0\le m\le10000,
\qquad 0\le c[i]\le10^{12}.
\]

Đỉnh đánh số từ 1 tới n, s khác t. Cho phép cạnh song song, hai cạnh gốc ngược chiều và cạnh tự nối. Mỗi dòng đầu vào là một cạnh riêng, kể cả có hai đầu giống dòng khác.

### Dữ liệu vào

Dòng đầu chứa n,m,s,t. Tiếp theo là m dòng u,v,c, biểu diễn cạnh có hướng u->v dung lượng c.

### Dữ liệu ra

In ba dòng:

1. Giá trị max flow F.
2. M số f[1],...,f[m] là luồng trên từng cạnh gốc theo thứ tự đầu vào; nếu m=0, dòng này rỗng.
3. Số đỉnh k của R, tiếp theo là các đỉnh của R theo thứ tự tăng dần.

Mỗi f[i] phải thỏa 0<=f[i]<=c[i] và bảo toàn tại các đỉnh ngoài s,t. Tập R phải chứa s, không chứa t, và tổng dung lượng các cạnh gốc từ R ra ngoài bằng F.

Nếu có nhiều luồng tối ưu, được in bất kỳ một luồng đúng. Tập phía nguồn được lấy theo mạng dư của chính luồng cuối đã tìm, không bắt buộc trùng một mẫu cụ thể của một thuật toán khác.

### Ví dụ

Dữ liệu vào:

```text
6 9 1 6
1 2 7
1 3 4
2 3 3
2 4 5
3 4 3
3 5 4
4 6 6
5 6 5
2 5 2
```

Một kết quả hợp lệ:

```text
11
7 4 0 5 1 3 6 5 2
1 1
```

Nguồn gửi 7 tới 2 và 4 tới 3. Tại 2, lượng 7 được chia thành 5 tới 4 và 2 tới 5. Tại 3, lượng 4 chia thành 1 tới 4 và 3 tới 5. Hai cạnh vào đích nhận 6 và 5, tổng 11.

Hai cạnh đi ra nguồn đã đầy nên phía nguồn của mạng dư chỉ còn {1}. Tổng dung lượng lát cắt đó bằng 7+4=11, chứng minh không thể có luồng lớn hơn kết quả đã dựng.

### Ví dụ không có đường

Nếu nguồn và đích không nối được bằng cạnh có dung lượng dương, F=0. Đây vẫn là một luồng hợp lệ; các cạnh có thể đều mang 0 và tập tới được từ nguồn tạo một lát cắt dung lượng 0.

Không in lỗi hoặc dùng một giá trị âm thay cho max flow chỉ vì không đẩy được đơn vị nào. Bài max flow có nghiệm luồng 0 với mọi mạng dung lượng không âm.

## 8. Cài đặt Dinic C++17

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <queue>
#include <vector>
using namespace std;

using ll = long long;

class Dinic {
    struct Edge {
        int to;
        ll residual;
    };

    vector<Edge> edges;
    vector<vector<int>> adjacency;
    vector<int> level;
    vector<int> ptr;

    bool buildLevels(int source, int sink) {
        fill(level.begin(), level.end(), -1);
        queue<int> pending;
        level[source] = 0;
        pending.push(source);

        while (!pending.empty()) {
            int u = pending.front();
            pending.pop();

            for (int id : adjacency[u]) {
                int v = edges[id].to;
                if (edges[id].residual > 0 && level[v] == -1) {
                    level[v] = level[u] + 1;
                    pending.push(v);
                }
            }
        }
        return level[sink] != -1;
    }

    ll send(int u, int sink, ll limit) {
        if (limit == 0) {
            return 0;
        }
        if (u == sink) {
            return limit;
        }

        for (int& index = ptr[u];
             index < static_cast<int>(adjacency[u].size()); ++index) {
            int id = adjacency[u][index];
            int v = edges[id].to;
            if (edges[id].residual == 0 || level[v] != level[u] + 1) {
                continue;
            }

            ll pushed = send(v, sink, min(limit, edges[id].residual));
            if (pushed == 0) {
                continue;
            }

            edges[id].residual -= pushed;
            edges[id ^ 1].residual += pushed;
            return pushed;
        }
        return 0;
    }

public:
    explicit Dinic(int vertexCount)
        : adjacency(vertexCount), level(vertexCount), ptr(vertexCount) {}

    int addEdge(int from, int to, ll capacity) {
        int forwardId = static_cast<int>(edges.size());
        edges.push_back({to, capacity});
        edges.push_back({from, 0});
        adjacency[from].push_back(forwardId);
        adjacency[to].push_back(forwardId ^ 1);
        return forwardId;
    }

    // Goi sau khi da them canh; forwardId do addEdge tra ve.
    ll flowOnEdge(int forwardId) const {
        return edges[forwardId ^ 1].residual;
    }

    // Hop dong: source != sink, dung luong khong am,
    // tong luong va phep cong phai vua long long.
    ll maxFlow(int source, int sink) {
        const ll INF = numeric_limits<ll>::max() / 4;
        ll total = 0;

        while (buildLevels(source, sink)) {
            fill(ptr.begin(), ptr.end(), 0);
            while (true) {
                ll pushed = send(source, sink, INF);
                if (pushed == 0) {
                    break;
                }
                total += pushed;
            }
        }
        return total;
    }

    vector<char> reachableFrom(int source) const {
        vector<char> reached(adjacency.size(), false);
        queue<int> pending;
        reached[source] = true;
        pending.push(source);

        while (!pending.empty()) {
            int u = pending.front();
            pending.pop();
            for (int id : adjacency[u]) {
                int v = edges[id].to;
                if (edges[id].residual > 0 && !reached[v]) {
                    reached[v] = true;
                    pending.push(v);
                }
            }
        }
        return reached;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, source, sink;
    cin >> n >> m >> source >> sink;
    --source;
    --sink;

    Dinic dinic(n);
    vector<int> inputEdgeId(m);
    for (int i = 0; i < m; ++i) {
        int u, v;
        ll capacity;
        cin >> u >> v >> capacity;
        --u;
        --v;
        inputEdgeId[i] = dinic.addEdge(u, v, capacity);
    }

    ll maximumFlow = dinic.maxFlow(source, sink);
    vector<char> reached = dinic.reachableFrom(source);
    vector<int> sourceSide;
    for (int u = 0; u < n; ++u) {
        if (reached[u]) {
            sourceSide.push_back(u + 1);
        }
    }

    cout << maximumFlow << '\n';
    for (int i = 0; i < m; ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << dinic.flowOnEdge(inputEdgeId[i]);
    }
    cout << '\n';

    cout << sourceSide.size();
    for (int u : sourceSide) {
        cout << ' ' << u;
    }
    cout << '\n';
    return 0;
}
```

### Vì sao đọc luồng từ số dư của cạnh ghép cặp?

Mỗi cặp bắt đầu với số dư (c,0). Mọi lần cập nhật giảm một phía và tăng phía kia cùng lượng, nên tổng số dư trong cặp luôn bằng c.

Với id thuận do addEdge trả về, số dư ngược chính là lượng f đã gửi ròng trên cạnh gốc. Nếu một đường tăng sau đi theo cạnh ngược, nó giảm lượng ấy về mức mới; flowOnEdge đọc đúng trạng thái cuối.

Hai cạnh gốc ngược chiều có hai cặp riêng, nên việc đọc một luồng không bị cộng lẫn với dung lượng gốc của cạnh đối diện. Không lấy tổng mọi bản ghi đi từ v về u để suy f(u->v).

### Chỉ số đầu vào và chỉ số mạng được chuyển một lần

Đề đánh số 1 tới n, lớp Dinic dùng 0 tới n-1. Main trừ 1 khi đọc các đỉnh và cộng 1 khi xuất phía nguồn.

InputEdgeId lưu id bản ghi thuận trong vector dư, không phải số hiệu đỉnh hay vị trí trong một danh sách kề. Nó tiếp tục đúng khi thêm các cặp sau vì không xóa hoặc đổi thứ tự vector edges.

Không giữ một Edge& qua addEdge rồi dùng sau lần vector có thể cấp phát lại. Mã chỉ giữ các số id. Khi chạy send, mạng đã dựng xong, không thêm cạnh trong các lời gọi đệ quy.

### INF chỉ là giới hạn lượng yêu cầu của một lần send

Với m<=10000 và c<=10^12, tổng dung lượng mọi cạnh không vượt 10^16. Max flow và mọi lượng cần gửi không vượt cận này, thấp hơn INF trong mã.

Long long đủ chứa dung lượng, số dư, lượng đẩy và tổng. Int vẫn dùng cho số hiệu, level,ptr và id vì kích thước mạng nhỏ hơn nhiều phạm vi của kiểu đó.

Nếu đổi đề thành dung lượng lớn hơn hoặc số cạnh lớn hơn, phải tính lại cận tổng. Một dung lượng riêng lẻ vừa long long chưa bảo đảm tổng max flow hoặc phép cộng số dư vẫn vừa kiểu.

### Độ sâu đệ quy của send

Mỗi lần gọi xuống tăng level đúng 1, nên một chuỗi gọi không quá n đỉnh và không quay vòng. Theo bài n<=500, đây là độ sâu đã được giữ vừa phải cho bản minh họa.

Nếu dùng trên mạng có hàng trăm nghìn đỉnh và đường mức rất dài, cần đối chiếu giới hạn ngăn xếp của môi trường hoặc chuyển bước DFS luồng chặn sang dạng lặp có khung phù hợp. BFS không đệ quy không làm phần send tự tránh được rủi ro độ sâu.

Không được sửa thành một stack chỉ đánh dấu đỉnh rồi bỏ các bước trả lượng đẩy về cha: DFS luồng cần cập nhật đúng lượng nút thắt và cặp cạnh dọc toàn đường.

## 9. Vì sao Dinic kết thúc ở luồng lớn nhất?

### Mỗi lần đẩy giữ tính khả thi

Send chỉ theo cạnh dư dương và yêu cầu không vượt số dư. Vì vậy cập nhật không làm dư âm và không vượt miền luồng hợp lệ của cặp.

Một đường từ s tới t đưa cùng một lượng qua mọi đỉnh trung gian, nên bảo toàn vẫn giữ. Các cạnh ngược chỉ hủy một phần luồng cũ; toàn bộ đường tăng vẫn làm lượng ròng s tới t tăng pushed.

Bắt đầu từ luồng 0 và dung lượng nguyên, mọi số dư và luồng tiếp tục nguyên. Nghiệm cuối vì vậy có thể được dùng cho các bài phân bổ đơn vị khi mô hình tương đương đã được chứng minh.

### Vòng send tạo luồng chặn trong pha

Ptr xét mọi lựa chọn còn có thể đi đúng mức. Một lựa chọn thất bại không thể tự có đường đúng mức mới trong cùng pha vì chỉ cạnh ngược đi về mức trước được tăng dư.

Khi send(s,t,INF) trả 0 sau các lần đẩy trước, không còn đường s-t trong đồ thị mức hiện tại. Mỗi đường của pha đã bị chặn bởi một cạnh hết dư, nên phần thêm trong pha là một luồng chặn.

### Không còn đường dư thì không có luồng tốt hơn

Khi BFS cuối không tới t, gọi R là tập tới được từ s qua các cạnh dư dương. S thuộc R, t ở ngoài.

Mỗi cạnh gốc từ R ra ngoài phải có dư thuận 0, tức f=c; nếu còn dương thì đầu ngoài cũng tới được. Mỗi cạnh gốc từ ngoài vào R phải có f=0; nếu f>0, cạnh dư ngược đi từ R ra ngoài sẽ mở rộng tập tới được.

Do đó lượng ròng đi qua lát cắt bằng:

\[
|f|=\sum_{e:R\to V\setminus R}c(e).
\]

Mọi luồng đều không vượt dung lượng của bất kỳ lát cắt nguồn–đích nào. Luồng hiện tại đạt dung lượng một lát cắt nên lớn nhất; lát cắt đó cũng nhỏ nhất.

Đầu ra phía nguồn được tạo bằng một lượt duyệt dư riêng, theo cùng định nghĩa R. Nó cho một chứng nhận tối ưu để kiểm tra bên cạnh giá trị luồng.

## 10. Số pha và độ phức tạp tổng quát

### Khoảng cách mức tới t tăng sau một pha chặn

Gọi level là khoảng cách BFS trước pha. Với mọi cạnh dư đã có, nếu hai đầu tới được thì level[v]<=level[u]+1 theo tính ngắn nhất của BFS.

Các cạnh dư mới được mở do đẩy theo cạnh đúng mức là cạnh ngược từ mức i+1 về mức i. Chúng không tạo một đường mới ngắn hơn các mức cũ. Đường s-t vẫn dài bằng mức cũ chỉ có thể dùng các bước tăng đúng 1, tức thuộc chính đồ thị mức đã bị chặn.

Vì vậy nếu t còn tới được sau pha, khoảng cách BFS mới tới t phải tăng nghiêm ngặt. Một đường ngắn nhất đơn trong mạng n đỉnh có nhiều nhất n-1 cạnh, nên có O(n) pha thành công.

### Chi phí một luồng chặn với ptr

Trong một pha, mỗi ptr chỉ tiến qua danh sách kề, tổng số lần bỏ một cạnh thất bại là O(m), tính cả hệ số 2 của mạng dư.

Mỗi lần send từ nguồn đẩy dương có thể duyệt một đường dài O(n). Với INF lớn hơn mọi lượng hữu hạn của bài, một đường đẩy làm ít nhất một cạnh đúng mức hết dư. Cạnh đó không được tăng dư thuận đúng mức trở lại trong cùng pha. Có O(m) lần thành công như vậy theo cận tổng quát.

Một cận an toàn cho bước tạo luồng chặn là O(nm), ngoài khởi tạo các mảng theo đỉnh. Không kết luận O(m) cho toàn pha chỉ từ việc con trỏ tăng O(m) lần: một cạnh còn dư có thể được đi qua trong nhiều lần đẩy thành công trước khi ptr tiến qua nó.

### Cận toàn bộ

BFS mỗi pha mất O(n+m), có O(n) pha; luồng chặn có cận O(nm) một pha. Cận chuẩn cho Dinic tổng quát thường viết:

\[
O(n^2m).
\]

Có thể thêm O(n+m) cho khởi tạo, đọc dữ liệu và xuất kết quả để bao phủ các trường hợp mạng không có đường hoặc m=0. Bộ nhớ chính O(n+m), thêm ngăn xếp gọi send sâu O(n).

Một số mạng đơn vị hoặc cấu trúc ghép cặp đặc biệt có cận tốt hơn. Chỉ dùng các cận chuyên biệt khi đầu vào đáp ứng đúng định nghĩa tương ứng. Không thấy vài cạnh dung lượng 1 rồi áp luôn một cận của mạng ghép cặp cho mạng tổng quát.

Thời gian thực tế có thể thấp hơn cận xấu nhất, nhưng số đỉnh,cạnh và cách cài vẫn phải đối chiếu giới hạn đề. Dinic không tự đáp ứng mọi mạng rất lớn chỉ vì thường được dùng trong thi đấu.
## 11. Một ví dụ luồng chặn chưa phải max flow

Dùng mạng đơn vị ở phần 2, với s=1,a=2,b=3,x=4,y=5,t=6. Thêm cạnh theo thứ tự:

```text
1 -> 2
1 -> 3
2 -> 4
2 -> 5
3 -> 4
4 -> 6
5 -> 6
```

Mọi dung lượng bằng 1. BFS đầu cho:

```text
level[1] = 0
level[2] = level[3] = 1
level[4] = level[5] = 2
level[6] = 3
```

### Pha đầu có thể chỉ tăng được 1

Theo thứ tự cạnh, lần đẩy đầu đi 1-2-4-6. Sau đó:

- 1->2 đã hết dư, nên không thể tiếp tục từ 1 qua 2 tới 5 trong pha hiện tại.
- 1->3->4 còn tới được 4, nhưng 4->6 đã hết dư.
- Cạnh dư 4->2 có dung lượng 1 nhưng đi từ mức 2 về mức 1, không thuộc đồ thị mức.

Không còn đường đúng mức từ 1 tới 6. Ta đã có một luồng chặn của pha với giá trị tăng thêm 1, dù mạng gốc có max flow bằng 2.

Đây là lý do không được dừng toàn thuật toán khi vòng send trả 0. Nó phải quay lại BFS.

### Pha sau mở một đường dài hơn

Mạng dư hiện tại có đường:

```text
1 -> 3 -> 4 -> 2 -> 5 -> 6
```

BFS mới gán các mức lần lượt 0,1,2,3,4,5 trên đường đó. Cạnh 4->2 bây giờ đi đúng tới mức tiếp theo, nên được dùng.

Đẩy 1 đơn vị theo đường này hủy luồng trên cạnh gốc 2->4, chuyển người hoặc lượng qua 2->5 và mở đường 3->4. Luồng cuối có thể được tách thành:

```text
1 -> 2 -> 5 -> 6
1 -> 3 -> 4 -> 6
```

Giá trị bằng 2, đúng tổng dung lượng đi ra nguồn.

### Những lỗi ví dụ này làm lộ

- Chỉ chạy một BFS rồi cố xem luồng chặn là đáp án: trả sai 1.
- Bỏ cạnh dư ngược khỏi mạng: không sửa được luồng 2->4.
- Không reset ptr ở pha sau: có thể bỏ vị trí cạnh 4->2 vốn đã bị bỏ vì sai mức ở pha đầu.
- Cho cạnh về mức trước đi trong cùng pha: phá hợp đồng đồ thị mức và các chứng minh thời gian, chốt pha.

Mỗi phần của Dinic có vai trò riêng. Việc pha đầu chỉ thêm được một phần lượng tối ưu không phải lỗi nếu thuật toán tiếp tục các pha đúng cách.

## 12. Cách dùng lại lớp Dinic đúng hợp đồng

### MaxFlow làm thay đổi mạng dư

Sau khi gọi, dung lượng dư không còn là dung lượng đầu vào. Gọi maxFlow lần thứ hai với cùng s,t và không thêm khả năng mới sẽ trả lượng tăng thêm 0 trong lớp này.

Biến total là cục bộ của một lần gọi. Nó không tự giữ tổng lịch sử của mọi lần chạy trước. Main chỉ gọi một lần nên maximumFlow đúng bằng giá trị cuối từ luồng 0.

Nếu cần giải nhiều bộ test độc lập, dựng một đối tượng Dinic mới cho mỗi mạng hoặc có phương thức reset thật sự khôi phục số dư ban đầu. Chỉ đặt lại level và ptr không đưa luồng cũ về 0.

### Đổi nguồn, đích sau khi đã có luồng

Một luồng cũ có thể không bảo toàn tại nguồn hoặc đích mới, vì những đỉnh đó có vai trò khác trong bài cũ. Không đổi hai tham số rồi dùng nguyên mạng dư như thể đang bắt đầu một bài độc lập từ 0.

Nếu có một quy trình duy trì luồng giữa các bài liên quan, phải chứng minh luồng ban đầu còn khả thi và diễn giải đúng lượng tăng thêm. Bản cài chính không yêu cầu nghiệp vụ đó.

### Dừng sau một lượng mục tiêu

Nếu chỉ cần biết có gửi được ít nhất K đơn vị không, có thể thiết kế hàm dừng khi tổng đạt K và giới hạn lần send cuối bằng phần còn thiếu.

Khi chủ động dừng trước khi mạng hết đường dư, tập reachableFrom(source) có thể vẫn chứa t. Nó không phải chứng nhận lát cắt nhỏ nhất như phần đầu ra của bài chính. Không dùng cùng đoạn in lát cắt với giả thiết đã tính max flow đầy đủ sau một lần dừng sớm.

Một hàm có giới hạn lượng đẩy cần công bố kết quả là “lượng đã tìm tới ngưỡng” hay “max flow thật”. Tên chung maxFlow không thay được hợp đồng này.

### Cạnh mới và sửa dung lượng

Thêm cạnh mới sau một luồng khả thi không làm các lượng cũ vượt dung lượng, nhưng muốn tiếp tục phải hiểu hàm trả **phần tăng thêm** và vẫn dùng cùng nguồn,đích cùng trạng thái khả thi. Trường hợp đó khác một lần chạy độc lập.

Giảm dung lượng một cạnh có thể khiến luồng hiện có vượt cận mới. Chỉ giảm residual hoặc sửa một bản ghi không tự sửa bảo toàn và miền luồng. Bài tĩnh không có các cập nhật này; bài động cần quy trình riêng hoặc xây lại khi giới hạn cho phép.

### Mạng vô hướng cần diễn giải rõ

Lớp addEdge biểu diễn một cạnh gốc có hướng cùng một cạnh dư ngược khởi tạo 0. Đầu vào vô hướng có thể cần hai cạnh gốc độc lập theo hai chiều hoặc một mô hình net flow dùng chung tùy định nghĩa giới hạn của đề.

Không đổi số dư ngược khởi tạo thành cùng capacity rồi vẫn dùng flowOnEdge như trong mã: công thức đọc luồng từ dư ngược dựa vào giá trị ban đầu của hướng ngược bằng 0.

Muốn mô hình hóa mỗi chiều một dung lượng c độc lập, gọi addEdge(u,v,c) và addEdge(v,u,c), tạo hai cặp riêng. Nếu đề dùng một giới hạn chung cho tổng lượng theo hai chiều, cần kiểm tra mục tiêu và cách biến đổi tương ứng thay vì gộp bừa hai khái niệm.

## 13. Dinic giải được gì và chưa giải được gì?

### Phân bổ và ghép cặp đơn vị

Dựng mạng nguồn->đối tượng trái->đối tượng phải->đích, đặt dung lượng theo số lần được dùng và sức chứa. Nếu mỗi đối tượng trái dùng tối đa một lần, cạnh nguồn có dung lượng 1; các lựa chọn phù hợp là cạnh giữa.

Luồng nguyên cho phép đọc cạnh giữa mang 1 thành một lựa chọn cụ thể. Cần chứng minh mô hình tương đương bài gốc trước, rồi Dinic thay phần thuật toán max flow, không thay nội dung chứng minh mô hình.

Cạnh dư ngược xuất hiện trong quá trình sửa ghép không có nghĩa một cặp bị cấm trở thành hợp lệ. Chỉ đọc các cạnh gốc được tạo từ dữ liệu khi xuất cách phân cuối.

### Các đường không chung cạnh

Trong mạng có hướng, đặt dung lượng 1 cho từng cạnh. Giá trị max flow nguyên tương ứng số đường s-t không chung cạnh có thể chọn, sau khi tách luồng thành các đường và bỏ các chu trình luồng không cần thiết.

Nếu đề cần in từng đường, phải có bước phân rã luồng: theo các cạnh gốc mang luồng dương để lấy đường, giảm lượng của đường đã xuất rồi lặp. Vector parent của một DFS send chỉ mô tả một lần đẩy tạm, không phải danh sách mọi đường cuối.

Đường tăng có thể hủy những cạnh từng được dùng trước đó. Không in cố định mọi đường DFS đã đẩy rồi coi chúng không chung cạnh trong luồng cuối.

### Giới hạn qua đỉnh

Nếu cần nhiều đường không chung đỉnh trung gian, dung lượng cạnh bằng 1 chưa đủ: hai đường có thể dùng các cạnh khác nhau nhưng vẫn ghé cùng một đỉnh.

Một mô hình thường tách v thành v_in,v_out và đặt cạnh nội bộ dung lượng 1, nối các cạnh gốc qua hai nửa phù hợp. Nguồn và đích thường có quy tắc riêng vì được phép dùng chung.

Tách đỉnh làm tăng n,m của **mạng mới**. Các cận thời gian, kiểu chỉ số và độ sâu send phải tính trên mạng sau biến đổi.

### Cận dưới và nhu cầu bắt buộc

Dinic trong bài nhận mỗi cạnh với cận dưới 0. Một cạnh dung lượng c không bắt buộc nhận đủ c và cũng không đặt số tối thiểu khác 0.

Bài luồng có cận dưới có thể cần trừ cận dưới, ghi mất cân bằng tại các đỉnh rồi tạo bài kiểm tra tuần hoàn khả thi với nguồn,đích phụ. Chỉ chạy max flow giữa hai đỉnh cũ và so tổng dung lượng chưa chắc kiểm tra được mọi nhu cầu.

Nếu dùng Dinic làm thành phần bên trong phép biến đổi đó, vẫn phải giải thích bước dựng mạng phụ và cách khôi phục lượng gốc. Lớp max flow không tự hiểu những cận dưới chưa được biểu diễn.

### Chi phí không nằm trong dung lượng

Hai luồng cùng giá trị có thể có tổng chi phí khác nhau. Dinic không so điểm thưởng, thời gian hay phí trên cạnh để chọn luồng rẻ hơn.

Muốn luồng lớn nhất có chi phí nhỏ nhất, cần phương pháp min-cost flow hoặc mô hình khác đúng với dữ kiện. Dùng dung lượng để thay một trọng số chi phí sẽ thay miền nghiệm, không chỉ thứ tự ưu tiên.

### Không mặc định mọi mạng lớn đều hợp lý với bản cơ bản

Một mạng thưa có n rất lớn vẫn có thể có nhiều pha và đường mức rất dài. Một mạng dày có m lớn làm mỗi BFS và luồng chặn tốn nhiều công việc, đồng thời tăng bộ nhớ hai bản ghi mỗi cạnh.

Các thuật toán hoặc cách cài chuyên biệt có thể phù hợp hơn cho những miền cụ thể. Chọn Dinic cần dựa vào kích thước sau mô hình hóa và điều kiện đúng, không chỉ vì hàm maxFlow có thể được tái sử dụng.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Không lưu cạnh dư ngược | Không hủy được lựa chọn cũ, có thể thiếu luồng | Mỗi cạnh gốc tạo một cặp riêng |
| Ghép hai cạnh gốc ngược chiều làm một cặp dư | Mất danh tính và sai miền dung lượng | Hai cạnh gốc độc lập tạo bốn bản ghi |
| Chọn cạnh mức bằng điều kiện level khác nhau | Có thể đi ngược hoặc bỏ qua mức | Yêu cầu level[v]=level[u]+1 |
| BFS chỉ xét các cạnh gốc | Bỏ các đường tăng cần hoàn tác | Duyệt mọi cạnh dư dương |
| Chỉ gọi send một lần mỗi BFS | Còn đường cùng mức chưa bị chặn | Lặp send tới khi trả 0 |
| Send trả 0 thì dừng toàn thuật toán | Một luồng chặn chưa phải max flow | Chạy BFS mới để kiểm tra mạng dư |
| Không reset level trước BFS | Giữ khoảng cách của mạng dư cũ | Gán -1 cho mọi level mỗi pha |
| Không reset ptr giữa các pha | Bỏ đường mới hợp lệ theo level mới | Đặt ptr=0 sau mỗi BFS thành công |
| Reset ptr ở mọi lần send | Quét lại nhiều cạnh đã thất bại | Giữ ptr xuyên các lần send trong một pha |
| Ptr là biến vòng lặp cục bộ không cập nhật mảng | Không giữ tiến độ của đỉnh | Dùng tham chiếu hoặc gán lại ptr đúng cách |
| Tăng ptr ngay sau mọi lần đẩy dương | Bỏ dung lượng còn lại qua cùng cạnh | Chỉ tiến khi cạnh hết khả năng trong pha |
| Trừ limit thay pushed | Có thể vượt nút thắt và làm dư âm | Cập nhật theo lượng con thực sự trả về |
| Giảm dư thuận mà quên tăng dư ngược | Mất khả năng sửa nghiệm | Cập nhật hai id cùng lượng |
| Dùng id+1 thay id^1 ở mọi chiều | Sai khi id đang là cạnh lẻ ngược | Ghép đúng cặp hai chiều bằng XOR 1 |
| Xóa hoặc sort vector edges sau addEdge | Phá id ghép cặp và danh sách kề | Giữ thứ tự bản ghi, sort dữ liệu đầu vào trước nếu thật sự cần |
| Dùng residual như luồng gốc | Dư thuận là c-f, không phải f | Đọc c-residual hoặc dư ngược khởi tạo 0 |
| In dòng luồng theo thứ tự cạnh dư | Có 2m bản ghi, không khớp m cạnh đầu vào | Lưu id thuận của từng dòng đầu vào |
| Tính max flow bằng int khi tổng lớn | Tràn dù mỗi cap vừa kiểu khác | Dùng kiểu đủ rộng cho cap,residual,pushed,total |
| S=T đi vào vòng send chuẩn | Có thể cộng INF mà không dùng cạnh | Yêu cầu hai đầu khác nhau hoặc định nghĩa riêng |
| Kết quả có luồng lớn nhưng vi phạm bảo toàn | Không phải một nghiệm max flow hợp lệ | Kiểm tra cả lượng từng cạnh và tổng ròng |
| Lấy min cut sau lần dừng sớm ở ngưỡng | T có thể còn tới được trong mạng dư | Chỉ dùng chứng nhận sau khi max flow chạy đầy đủ |
| Đổi dung lượng hoặc nguồn rồi dùng mạng dư cũ như mạng mới | Luồng cũ có thể không còn khả thi | Reset hoặc có quy trình tiếp tục được chứng minh |

Một lỗi ở dung lượng thường có thể được tìm bằng bất biến tổng dư của từng cặp. Một lỗi “giá trị quá nhỏ” nhưng luồng vẫn hợp lệ thường cần kiểm tra còn đường tăng, lịch reset ptr hoặc việc dừng sau pha đầu.

Không sửa việc residual âm bằng cách kẹp nó về 0. Dư âm là dấu đã đẩy vượt một giới hạn hoặc cập nhật sai cặp; kẹp chỉ che lỗi bảo toàn và không tạo lại một nghiệm hợp lệ.
## 15. Bộ ca tự kiểm thử

Các ca trong bảng độc lập, có nguồn và đích khác nhau.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Không có cạnh | Hai đỉnh s,t | F=0, dòng luồng rỗng, t không thuộc phía nguồn |
| Một cạnh | S->t dung lượng c | F=c, cạnh mang đúng c |
| Một cạnh dung lượng 0 | S->t nhưng không có dư dương | F=0, không dùng cạnh dư 0 |
| Chỉ có hướng ngược | T->s dung lượng dương | F=0, không coi cạnh ngược ban đầu có dư dương |
| Nút thắt ở giữa | Chuỗi dung lượng 10,3,8 | F=3, không trừ limit=10 trên toàn đường |
| Nhiều đường cùng mức | Hai nhánh s-t rời nhau | Một pha phải gọi send nhiều lần |
| Cạnh đầu dùng chung còn dư | S->a=10, hai nhánh sau a có khả năng 3 và 7 | F=10, không bỏ cạnh đầu sau lần đẩy 3 |
| Cần pha sau và cạnh dư ngược | Mạng ở phần 11 | F=2, không dừng ở luồng chặn 1 |
| Cạnh song song | Hai cạnh s->t dung lượng 4 và 7 | F=11, luồng từng cạnh vẫn riêng |
| Hai cạnh gốc đối hướng | S->t=5 và t->s=9 | F=5, hai cặp dư không bị trộn |
| Tự nối | Tự nối ở s,đỉnh giữa hoặc t | Không làm tăng F, id vẫn có đầu ra hợp lệ |
| Cạnh vào nguồn và ra đích | Các cung không góp vào chuyển lượng ròng | Bảo toàn và giá trị ròng đúng |
| Vùng tách rời | Có mạng nhiều cạnh không nối với s-t | Không cộng lượng của vùng ngoài vào F |
| Dung lượng lớn | Nhiều cạnh có c=10^12 | Tổng và số dư không tràn int |
| S,t không phải 1,n | Hai đầu ở giữa miền số hiệu | Không hard-code nguồn hoặc đích |

### Ca một cạnh đầu cần được dùng nhiều lần

Dữ liệu vào:

```text
5 5 1 5
1 2 10
2 3 3
2 4 7
3 5 3
4 5 7
```

Kết quả hợp lệ:

```text
10
10 3 7 3 7
1 1
```

Lần send đầu có thể đẩy 3 theo 1-2-3-5. Cạnh 1->2 còn dư 7 và vẫn dẫn tới nhánh 2-4-5. Nếu tăng ptr[1] bỏ qua cạnh 1->2 ngay sau lần thành công đầu, lời giải có thể chỉ trả 3 dù đường tăng cùng mức còn tồn tại.

Một lần đẩy nhỏ không chứng minh cạnh ở đầu đường đã hết khả năng. Ptr phải giữ tại cạnh đó tới khi thử không còn đẩy được trong pha.

### Ca cần cạnh dư ngược trong pha mới

Dữ liệu vào:

```text
6 7 1 6
1 2 1
1 3 1
2 4 1
2 5 1
3 4 1
4 6 1
5 6 1
```

Một kết quả hợp lệ:

```text
2
1 1 0 1 1 1 1
1 1
```

Cạnh 2->4 có luồng cuối 0 dù có thể đã được dùng trong pha đầu. Điều này kiểm tra cả cập nhật theo hướng hủy lẫn việc đọc luồng cuối, không đọc lịch các lần DFS thành một nghiệm cố định.

Phần giải thích ở mục 11 cho một tiến trình hai pha với thứ tự cạnh này. Một cách cài khác có thể tìm ngay một luồng chặn giá trị 2 bằng lựa chọn khác; giá trị và tính hợp lệ cuối mới là tiêu chí phải so.

### Ca cạnh song song và đối hướng

Dữ liệu vào:

```text
2 4 1 2
1 2 4
1 2 7
2 1 9
1 1 100
```

Một kết quả hợp lệ:

```text
11
4 7 0 0
1 1
```

Hai cạnh đi từ nguồn tới đích cùng được dùng. Cạnh gốc 2->1 không phải số dư ngược của một trong hai cạnh ấy và vẫn có luồng 0 trong nghiệm được in. Tự nối không tạo lượng ròng tới đích.

Nếu đọc luồng của cạnh 2->1 bằng tổng dung lượng dư của mọi cạnh cùng hướng, có thể cộng nhầm lượng hủy của hai cạnh khác. Chỉ đọc đúng cặp id đã tạo cho từng dòng đầu vào.

## 16. Kiểm tra tính khả thi và chứng nhận tối ưu

Một giá trị F có vẻ hợp lý chưa đủ. Đầu ra phải gồm một luồng hợp lệ và một cận trên bằng F.

### Kiểm tra lượng trên từng cạnh

Với mỗi cạnh gốc i, cần 0<=f[i]<=c[i]. Giữ mảng balance theo đỉnh:

```text
balance[u] -= f[i]
balance[v] += f[i]
```

Một tự nối tác động hai lần trái dấu tại cùng đỉnh, nên triệt tiêu trong balance. Cạnh song song được xét riêng theo id.

Sau mọi cạnh:

- Balance[u]=0 với u ngoài s,t.
- Balance[s]=-F.
- Balance[t]=F.

Các điều kiện này xác nhận giá trị ròng, không chỉ tổng một phía khi có cạnh gốc đi vào nguồn hoặc ra khỏi đích.

### Kiểm tra lát cắt được xuất

Tập R phải có các đỉnh hợp lệ, không lặp, chứa s và không chứa t. Tính:

\[
C_R=\sum_{i:u_i\in R,\ v_i\notin R}c[i].
\]

Chỉ cộng dung lượng **cạnh gốc đi ra R**, không cộng cạnh đi vào R, không cộng mọi cạnh dư dương và không cộng dung lượng của tự nối.

Nếu một luồng hợp lệ có giá trị F và một lát cắt có C_R=F, ta đã có chứng nhận tối ưu độc lập: không luồng nào vượt dung lượng lát cắt, còn nghiệm đã đạt chính cận đó.

Để kiểm tra đúng yêu cầu “R là tập tới được trong mạng dư cuối”, có thể dựng lại dư từ đầu ra: mỗi cạnh gốc tạo dư thuận c-f và dư ngược f trong cặp riêng. BFS từ s rồi so đúng tập với R được in. Một lát cắt khác cùng dung lượng vẫn chứng minh F tối ưu, nhưng chưa chắc đáp ứng chính định nghĩa R mà bài đầu ra đã chọn.

### Bất biến cặp cạnh dư

Trong quá trình tự kiểm thử, với mỗi id thuận và id^1:

\[
\operatorname{residual}[id]\ge0,
\quad\operatorname{residual}[id\mathbin{\operatorname{xor}}1]\ge0,
\]

\[
\operatorname{residual}[id]
+\operatorname{residual}[id\mathbin{\operatorname{xor}}1]
=\operatorname{capacity}_{\text{ban đầu}}[id].
\]

Lưu dung lượng ban đầu riêng nếu cần tính bất biến. Không lấy c bằng residual hiện tại sau khi đã đẩy rồi dùng nó làm giá trị đầu vào tham chiếu.

Các tổng bằng nhau chưa đủ xác nhận bảo toàn tại đỉnh, và bảo toàn chưa đủ xác nhận tối ưu. Mỗi lớp kiểm tra có vai trò riêng.

### Khi kết quả 0

Luồng 0 luôn thỏa cận và bảo toàn, nhưng chỉ tối ưu nếu không còn đường dư s-t hoặc có một lát cắt dung lượng 0. Một mã luôn trả 0 có thể vượt kiểm tra tính khả thi mà sai mọi mạng có khả năng chuyển lượng dương.

Ngược lại, cạnh dung lượng 0 vẫn phải có một vị trí kết quả nếu nó là một dòng đầu vào. Dãy f phải có đúng m phần tử ngay cả khi rất nhiều cạnh không được dùng.

## 17. Đối chiếu độc lập trên mạng nhỏ

### Vét cạn mọi lát cắt

Với n rất nhỏ, chẳng hạn n<=12, liệt kê mọi tập R chứa s nhưng không chứa t. Tính tổng dung lượng cạnh gốc đi ra mỗi R và lấy nhỏ nhất.

Có 2^(n-2) tập cần xét, mỗi tập có thể quét m cạnh. Cách này không phù hợp giới hạn lớn nhưng trực tiếp theo định nghĩa min cut và không dùng BFS mức hoặc ptr.

So giá trị nhỏ nhất với Dinic. Sau đó kiểm tra luồng từng cạnh theo mục 16. Giá trị min cut khớp một số F không tự bảo đảm dãy f mà mã xuất là khả thi; cần cả hai phần.

Tự nối không bao giờ vượt một lát cắt. Cạnh song song cùng hướng được cộng từng dung lượng riêng. Hai cạnh gốc ngược chiều chỉ cạnh có đầu trong,đầu ngoài theo chiều đi ra mới đóng góp cho một R cụ thể.

### Một thuật toán đường tăng khác

Có thể cài Edmonds–Karp dùng BFS tìm một đường dư mỗi lần, đẩy nút thắt rồi xây BFS mới. Trên mạng nhỏ, so giá trị với Dinic và kiểm tra các nghiệm riêng.

Không yêu cầu hai thuật toán có cùng luồng trên từng cạnh: có nhiều luồng tối ưu và có thể khác phần tuần hoàn. Không yêu cầu cùng một phía nguồn nếu các nghiệm hoặc cách phân rã khác dẫn tới các vùng dư khác mà bài cho phép; nếu cần đúng R của mỗi nghiệm, dựng lại dư của chính nghiệm đó để kiểm tra.

Một bản tham chiếu nên có cách quản lý đường và cập nhật đủ độc lập để tránh chép cùng lỗi id^1 hoặc cùng lỗi mạng đối hướng vào cả hai mã.

### Kiểm tra đồ thị mức và các pha

Có thể ghi lại trên dữ liệu nhỏ:

- Level[t] của mỗi BFS thành công.
- Mọi bước trong một đường send có level tăng đúng 1.
- Sau vòng send trả 0, không còn đường s-t chỉ dùng cạnh dư dương tăng đúng mức cũ.
- Nếu BFS tiếp vẫn tới t, level[t] mới lớn hơn lần trước.
- Ptr[u] chỉ tăng hoặc giữ trong một pha, rồi được đặt lại khi bắt đầu pha mới.

Không kiểm tra rằng mọi cạnh dư đều đi tới mức tiếp theo. Mạng dư có cả cạnh ngược,cạnh ngang hoặc đỉnh không tới được; chỉ các cạnh DFS được **chọn dùng** phải thỏa quy tắc mức.

Một lần send có thể trả 0 ở một đỉnh trung gian trong khi phía nguồn vẫn tìm được đường qua nhánh khác. Chỉ lần send từ source trả 0 sau khi đã thử hết lựa chọn mới chốt được luồng chặn của pha.

### Các phép biến đổi hỗ trợ tự kiểm tra

Trong cùng hợp đồng nguồn,đích và số học:

- Đổi thứ tự cạnh đầu vào không đổi giá trị F; luồng từng cạnh phải ánh xạ theo danh tính mới.
- Thêm cạnh dung lượng 0 không đổi F.
- Tăng dung lượng một cạnh không làm max flow giảm.
- Thêm tự nối không đổi giá trị F.
- Thay một cạnh dung lượng c bằng hai cạnh song song cùng hướng có tổng dung lượng c giữ max flow; cách xuất lượng riêng sẽ đổi.
- Nhân mọi dung lượng với số nguyên dương k làm max flow nhân k, nếu mọi phép tính vẫn nằm trong phạm vi kiểu.
- Đảo mọi cạnh và đổi chỗ s,t giữ giá trị max flow.

Đổi nhãn đỉnh cũng giữ F nếu ánh xạ cả s,t và mọi cạnh. Trường hợp nguồn hoặc đích không phải số 1,n đặc biệt hữu ích để phát hiện biến được hard-code.

Các quan hệ không thay cho chứng nhận luồng và lát cắt. Chẳng hạn một số lỗi có thể giữ tính đơn điệu của F nhưng vẫn không đạt tối ưu hoặc xuất luồng không bảo toàn.

### Kiểm tra giới hạn lớn trong phạm vi bài

Một chuỗi dài kiểm tra độ sâu send theo n. Nhiều nhánh song song kiểm tra vòng send lặp trong một pha và tổng luồng lớn. Nhiều cạnh dung lượng 0 hoặc đi vào vùng không tới t kiểm tra ptr bỏ công việc không hữu ích.

Mạng ở phần 11 kiểm tra ít nhất hai pha đối với một lựa chọn DFS cụ thể. Những mạng tạo nhiều mức và đường thay thế giúp kiểm tra reset ptr thay vì chỉ thử mọi ca có s-t trực tiếp.

Đếm số lần BFS, số lần xét cạnh và số lần đẩy có thể giúp hiểu chi phí. Một lần chạy nhanh trên vài mạng không chứng minh cận tốt hơn O(n^2m) tổng quát; hiệu quả và tính đúng cần được đánh giá bằng những loại bằng chứng khác nhau.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Cạnh ngược trong mạng dư có phải một cạnh gốc ngược chiều được cho miễn phí không?

Không. Nó cho hủy một phần luồng từng gửi trên chính cạnh ghép cặp. Nếu đầu vào còn có cạnh gốc ngược chiều, cạnh đó tạo một cặp dư riêng với dung lượng và lượng riêng.

### Câu 2. BFS của Dinic tối ưu đại lượng gì?

Nó tính số cạnh ít nhất từ nguồn trong mạng dư dương để tạo level. Nó không tính chi phí tài chính, không lấy dung lượng làm độ dài và không phải bước min-cost flow.

### Câu 3. Vì sao DFS chỉ dùng level[v]=level[u]+1?

Để mỗi pha chỉ đi trên đồ thị mức của các đường tăng ngắn nhất hiện tại, tránh chu trình và bảo toàn lập luận về luồng chặn cùng số pha. Cạnh ngược về mức cũ có thể được dùng ở một BFS sau.

### Câu 4. Một lần send thành công đã hoàn tất pha chưa?

Chưa. Có thể còn nhiều đường cùng mức hoặc cùng cạnh đầu nhưng khác nút thắt phía sau. Phải gọi tiếp từ nguồn tới khi không đẩy được nữa trong đồ thị mức.

### Câu 5. Send từ nguồn trả 0 có đủ dừng max flow không?

Chỉ kết thúc pha. Cần BFS mới; nếu t còn tới được thì có đường tăng theo mức mới và phải tiếp tục. Max flow kết thúc khi mạng dư không còn đường s-t.

### Câu 6. Tại sao không tăng ptr qua cạnh ngay sau một lần đẩy dương?

Cạnh có thể còn dư và còn các đường phía sau khác. Lượng nhỏ vừa đẩy có thể do một nút thắt sâu hơn. Giữ vị trí cho tới khi cạnh không còn đẩy được trong pha mới tránh bỏ lượng hợp lệ.

### Câu 7. Vì sao ptr phải reset sau BFS mới?

Level mới có thể làm một cạnh từng bị loại trở thành đúng mức. Ptr cũ đã đi qua nó theo điều kiện pha trước nên không còn dùng làm vị trí bắt đầu của pha mới.

### Câu 8. Với cặp cạnh khởi tạo (c,0), luồng gốc đọc thế nào?

Bằng c trừ dư thuận, cũng bằng dư ngược của chính cặp đó. Điều này dựa vào hai số dư cập nhật trái dấu cùng lượng và dư ngược ban đầu bằng 0.

### Câu 9. Tập tới được từ s sau khi chạy đầy đủ chứng minh điều gì?

Nó tạo một lát cắt không chứa t, mọi cạnh gốc đi ra đã đầy và mọi cạnh gốc đi vào mang 0. Dung lượng lát cắt bằng luồng hiện tại, cung cấp cận trên đạt được nên chứng minh tối ưu.

### Câu 10. Vì sao một pha không mặc định O(m) chỉ vì ptr tiến O(m) lần?

Các lần đẩy thành công có thể đi lại qua những cạnh còn dư mà ptr chưa bỏ. Một cận tổng quát cho phần luồng chặn của bản DFS là O(nm); kết hợp O(n) pha cho cận O(n^2m).

### Câu 11. Gọi maxFlow lần hai trên đối tượng không đổi trả tổng cũ hay phần tăng thêm?

Trong lớp của bài, nó trả phần tăng trong lần gọi mới. Sau một lần chạy đầy đủ với cùng hai đầu và không có khả năng mới, kết quả lần hai là 0. Muốn giải mạng độc lập phải khởi tạo lại trạng thái dư.

### Câu 12. Cần kiểm tra gì nếu chuyển mã sang mạng lớn hơn nhiều?

Kích thước mạng sau mô hình hóa, cận thời gian,số cạnh dư,bộ nhớ, tổng dung lượng, kiểu của các phép cộng và độ sâu send. Cạnh dung lượng nguyên không tự bảo đảm mọi tổng vừa kiểu hoặc đệ quy đủ chỗ.

Dinic dùng BFS để cố định một cấu trúc mức, dùng DFS và con trỏ hiện tại để chặn hết những đường của pha, rồi xây lại mức khi cần sửa luồng theo các hướng dư mới. Cặp cạnh dư bảo toàn khả năng hoàn tác; điều kiện hết đường tăng và lát cắt cùng giá trị xác nhận tối ưu. Giữ rõ những hợp đồng đó giúp cài đặt có thể kiểm tra được bằng cả giá trị, luồng từng cạnh và chứng nhận lát cắt.