# Kết hợp cây khung với truy vấn đường đi

Một cây khung giữ kết nối của đồ thị bằng đúng những cạnh cần thiết để không có chu trình. Giữa hai đỉnh cùng cây chỉ còn một đường đơn, nên có thể tiền xử lý đường đó bằng độ sâu, tổ tiên và các giá trị gộp như tổng hoặc cực đại.

Nhưng cây khung không tự giữ mọi đáp án của đồ thị gốc. Đường trong cây có thể dài hơn đường ngắn nhất trong đồ thị. Muốn dùng cây để trả lời một câu hỏi của đồ thị ban đầu, cần chứng minh đại lượng đang hỏi được bảo toàn.

Một tính chất quan trọng của cây khung nhỏ nhất, thường gọi là MST, là:

> Cạnh nặng nhất trên đường cây giữa u,v có trọng số nhỏ nhất có thể trong số mọi đường u tới v của đồ thị gốc.

Đây là bài toán **minimax**: trước hết lấy cạnh nặng nhất của mỗi đường, sau đó chọn đường làm giá trị ấy nhỏ nhất. Nó khác việc làm nhỏ nhất tổng trọng số.

Bài học kết hợp Kruskal với nâng nhị phân để trả lời nhiều truy vấn minimax, gồm cả đồ thị không liên thông. Sau đó, cùng cấu trúc truy vấn được dùng để diễn giải kết nối theo ngưỡng, kiểm tra cạnh thay thế và tính chi phí khi một cạnh bắt buộc xuất hiện trong cây.

## 1. Xác định truy vấn hỏi về cây hay về đồ thị gốc

Sau khi dựng một cây khung T, có thể hỏi đường duy nhất giữa u,v trong T. Một số đại lượng thường gặp:

| Truy vấn trên T | Thông tin tiền xử lý thích hợp |
|---|---|
| Số cạnh trên đường | Depth và LCA |
| Tổng trọng số đường | Tổng từ gốc và LCA |
| Cạnh nặng nhất trên đường | Bảng tổ tiên kèm cực đại từng đoạn |
| Cạnh nhẹ nhất trên đường | Bảng tổ tiên kèm cực tiểu từng đoạn |
| Một cạnh đạt cực đại | Cực đại kèm id cạnh |
| In toàn bộ đường | Cha thật của cây, LCA và chi phí theo số phần tử được in |

Các câu hỏi này có ý nghĩa với một cây khung bất kỳ. Tuy nhiên, chúng trả kết quả của **cây đã chọn**, không mặc định là kết quả tối ưu trong đồ thị gốc.

Nếu đề hỏi ngưỡng nhỏ nhất X để u,v nối được bằng các cạnh có trọng số không vượt X, dùng một cây bất kỳ có thể sai. Cần MST hoặc một cấu trúc tương đương được chứng minh.

Nếu đề hỏi tổng trọng số nhỏ nhất từ u tới v trong đồ thị gốc, MST cũng không thay thế thuật toán đường đi ngắn nhất.

### Ví dụ tách rõ tổng và cực đại

Đồ thị vô hướng có ba cạnh:

```text
1 -- 2, trong so 2
2 -- 3, trong so 2
1 -- 3, trong so 3
```

MST chọn 1-2 và 2-3. Đường cây từ 1 tới 3 có:

- Tổng bằng 4, lớn hơn chi phí 3 của cạnh trực tiếp trong đồ thị gốc.
- Cạnh nặng nhất bằng 2, nhỏ hơn giá trị lớn nhất 3 của đường trực tiếp.

Vì vậy MST không giữ khoảng cách theo tổng, nhưng đường cây đạt minimax bằng 2. Câu hỏi phải được viết thành công thức trước khi chọn dữ liệu truy vấn.

## 2. Minimax và kết nối theo ngưỡng là cùng một đại lượng

Với một đường P có ít nhất một cạnh, đặt:

\[
B(P)=\max_{e\in P}w(e).
\]

Giữa hai đỉnh u,v khác nhau có đường, cần tính:

\[
B^*(u,v)=\min_{P:u\leadsto v}B(P).
\]

Có thể hiểu là tìm mức giới hạn nhỏ nhất mà mọi cạnh trên một đường đều không vượt quá mức đó. Ví dụ, mỗi cạnh có một mức khó khăn; muốn đi từ u tới v, ta cần khả năng chịu được cạnh khó nhất trên đường đã chọn.

Với một ngưỡng X, giữ lại những cạnh có w<=X. Khi ấy:

\[
u,v\text{ nối được trong đồ thị ngưỡng}
\iff B^*(u,v)\le X.
\]

Chiều thuận: đường nối trong đồ thị ngưỡng có mọi cạnh không vượt X. Chiều ngược: đường đạt giá trị minimax không vượt X cũng nằm trong đồ thị ngưỡng.

Không cộng trọng số trong truy vấn này. Một đường có rất nhiều cạnh nhỏ có thể cần ngưỡng thấp hơn một đường một cạnh lớn, dù tổng chi phí của nó cao hơn.

### Không có đường và đường rỗng

Nếu u,v thuộc hai thành phần liên thông khác nhau, không có giá trị minimax hữu hạn; cần trả trạng thái không có đường.

Trong bài hoàn chỉnh, mọi trọng số không âm và quy ước B*(u,u)=0 cho đường rỗng. Đây là quy ước riêng để trả lời truy vấn cùng đỉnh, không phải khẳng định tập rỗng có một cạnh lớn nhất bằng 0.

Nếu trọng số âm hoặc ngưỡng có thể âm, cần định nghĩa lại cách trả lời đường rỗng cho đúng đề. Từ một đỉnh tới chính nó không cần đi qua cạnh nào, nên truy vấn tồn tại đường theo ngưỡng vẫn đúng bất kể ngưỡng.

## 3. Vì sao đường trên MST đạt minimax?

Giả sử u,v thuộc cùng một thành phần liên thông và T là MST của thành phần đó. Gọi P_T là đường duy nhất giữa u,v trong T. Chọn một cạnh f trên P_T có trọng số lớn nhất, đặt M=w(f).

Bỏ f khỏi T làm cây tách thành hai phần A và B. Hai đầu u,v nằm ở hai phần khác nhau vì f nằm trên đường nối chúng.

### Không cạnh gốc vượt lát cắt này có trọng số nhỏ hơn M

Nếu tồn tại cạnh e nối A với B và w(e)<M, tập T-f+e vẫn là một cây khung: e nối lại đúng hai phần vừa tách. Tổng mới nhỏ hơn T, trái với tính tối ưu của MST.

Vậy mọi cạnh vượt lát cắt đều có trọng số ít nhất M.

### Mọi đường gốc từ u tới v đều phải vượt lát cắt

Một đường bắt đầu ở A và kết thúc ở B phải dùng ít nhất một cạnh nối hai phía. Cạnh ấy có trọng số ít nhất M, nên cạnh nặng nhất của đường không thể nhỏ hơn M.

Mặt khác, P_T là một đường thật trong đồ thị và có cực đại đúng M. Do đó:

\[
B^*(u,v)
=\max_{e\in P_T(u,v)}w(e).
\]

Đây là cả cận dưới lẫn đường đạt cận. Không chỉ nói đường cây “có vẻ dùng các cạnh rẻ” mà đã chứng minh không đường nào có cực đại tốt hơn.

### Trọng số bằng nhau và nhiều MST

Chứng minh chỉ loại cạnh vượt lát cắt **nhẹ hơn** M. Cạnh bằng M có thể tạo một MST khác mà không đổi tổng.

Dù có nhiều MST, giá trị cực đại đường giữa cùng u,v trên mọi MST đều bằng B*(u,v), nên không phụ thuộc cách phá hòa khi Kruskal xét các cạnh cùng giá.

Tổng đường trên các MST khác nhau thì có thể đổi. Ví dụ tam giác có các cạnh 1-2 giá 1, 2-3 giá 2, 1-3 giá 2. Hai MST chọn hai cạnh khác nhau giá 2 có thể cho tổng đường 1 tới 3 bằng 3 hoặc 2, nhưng cực đại đều là 2.

### Nếu đồ thị không liên thông

Kruskal chạy hết cạnh tạo một rừng khung nhỏ nhất: mỗi thành phần liên thông gốc có một MST riêng. Chứng minh minimax áp dụng trong từng cây của rừng.

Giữa hai cây khác nhau không có đường trong đồ thị gốc. Không thêm một siêu gốc bằng cạnh giả rồi trả một giá trị đường như thể đã nối được chúng.

## 4. Dựng cây thật từ các cạnh Kruskal chọn

Sắp cạnh theo trọng số tăng dần. DSU ban đầu có một tập cho mỗi đỉnh. Với cạnh u-v trọng số w:

```text
nếu unite(u,v) thành công:
    thêm cạnh u-v trọng số w vào danh sách kề của rừng
ngược lại:
    không đưa cạnh vào rừng
```

Hai đỉnh khác tập nghĩa cạnh mới không tạo chu trình với các cạnh đã chọn. Xét theo thứ tự trọng số cho rừng khung nhỏ nhất trong từng vùng.

### Parent của DSU không phải cha trên cây khung

DSU có thể gắn đại diện của cả một tập vào đại diện khác, rồi nén nhiều liên kết. Cặp u,parentDSU[u] có thể không phải một cạnh thật trong đầu vào.

Do đó không dùng mảng parent của DSU để tìm đường, tính tổng hoặc gắn trọng số. Phải lưu chính các cạnh được chấp nhận vào một danh sách kề riêng, rồi root cây đó để tạo cha và bảng tổ tiên.

Vai trò hai cấu trúc khác nhau:

| Cấu trúc | Dữ liệu biểu diễn |
|---|---|
| DSU trong Kruskal | Phân hoạch các đỉnh nối được bằng cạnh đã chọn |
| Danh sách kề của rừng khung | Các cạnh thật của cây trong đồ thị gốc |
| Cha và bảng tổ tiên | Một cách đặt gốc cho rừng để trả lời truy vấn đường |

Đổi đại diện DSU không được làm đổi cạnh cây đã lưu. Đổi gốc của một cây cũng không đổi đường vô hướng giữa hai đỉnh hoặc cực đại trên đường đó.

### Cạnh tự nối và cạnh song song

Tự nối có hai đầu cùng tập, nên không được chọn vào cây. Nó không giúp cải thiện minimax giữa hai đỉnh khác nhau; một đường có vòng tự nối có thể bỏ đoạn đó.

Cạnh song song có id riêng. Kruskal xử lý chúng như các cạnh khác; cạnh nặng hơn có thể bị bỏ khi hai đầu đã nối. Không cần xóa cạnh trùng trước để có đúng rừng.

Nếu truy vấn sau này phải chỉ ra id cạnh cần thay, hãy lưu thêm id trong danh sách cây. Bài chính chỉ hỏi một giá trị cực đại, nên không cần giữ id trong mỗi đoạn nâng nhị phân.

## 5. Root toàn bộ rừng, không chỉ cây chứa đỉnh 1

Sau khi Kruskal xong, chọn lần lượt mỗi đỉnh chưa được duyệt làm một gốc mới. Duyệt cây của nó và lưu:

- component[u]: nhãn cây chứa u.
- depth[u]: số cạnh từ gốc của cây tới u.
- up[0][u]: cha trực tiếp trong cây.
- maximum[0][u]: trọng số cạnh nối u với cha.

Gốc tự làm cha của nó. Vì bài chính có trọng số không âm, dùng 0 làm cực đại của đoạn rỗng tại gốc.

Có thể BFS hoặc DFS để dựng các dữ liệu này. Không dùng BFS để chọn đường ngắn nhất theo trọng số: trong mỗi cây có duy nhất một đường từ gốc tới một đỉnh, nên chỉ cần duyệt và ghi cạnh cha.

Khi hai đỉnh khác component, trả không có đường trước khi gọi truy vấn nâng nhị phân. Khi cùng component, các tổ tiên được dùng đều nằm trong cùng cây.

Một đỉnh cô lập là một cây riêng, có component hợp lệ, depth=0, cha là chính nó. Truy vấn đỉnh đó với chính nó trả 0; truy vấn với đỉnh khác trả không có đường.
## 6. Nâng nhị phân kèm cực đại trên đoạn

Định nghĩa up[j][u] là tổ tiên của u sau 2^j bước cha, với gốc tự lặp nếu đã tới gốc. Maximum[j][u] là trọng số lớn nhất trên những cạnh thật của đoạn đi lên đó.

Mức 0 đã có từ lượt duyệt rừng. Với j>=1, chia đoạn thành hai nửa:

\[
\operatorname{up}[j][u]
=\operatorname{up}[j-1]
 [\operatorname{up}[j-1][u]],
\]

\[
\operatorname{maximum}[j][u]
=\max\left(
\operatorname{maximum}[j-1][u],
\operatorname{maximum}[j-1]
 [\operatorname{up}[j-1][u]]
\right).
\]

Phép max có tính kết hợp. Mỗi đoạn truy vấn được chia thành các đoạn tổ tiên đã lưu, nên gộp các cực đại cho đúng cực đại của toàn đường.

### Cân bằng độ sâu

Giả sử depth[u]>=depth[v]. Phân tích difference=depth[u]-depth[v] theo nhị phân. Với mỗi bit j bật:

```text
answer = max(answer, maximum[j][u])
u = up[j][u]
```

Mọi cạnh vừa bỏ qua được ghi vào answer trước khi thay u. Nếu sau khi cân bằng u=v, đó là tổ tiên chung và đường đã được thu đủ.

### Nâng đồng thời để tới ngay dưới LCA

Nếu u,v chưa trùng, xét j từ lớn xuống nhỏ. Khi up[j][u]!=up[j][v], hai đoạn đi lên chưa vượt qua điểm gặp; gộp cực đại của cả hai đoạn rồi nâng cả hai.

Cuối cùng u,v là hai con nằm dưới tổ tiên chung gần nhất. Gộp thêm hai cạnh cha trực tiếp:

```text
answer = max(answer, maximum[0][u])
answer = max(answer, maximum[0][v])
```

Không chỉ lấy cạnh phía u. Đường có thể đạt cực đại ở bất kỳ một trong hai nhánh.

### Cực đại của đoạn rỗng

Bài chính có trọng số không âm và quy ước truy vấn u=u trả 0. Vì thế khởi tạo answer=0 và maximum tại gốc bằng 0 là phù hợp.

Nếu mở rộng sang trọng số âm, 0 không còn là phần tử trung hòa đúng cho đoạn không rỗng: đường gồm -5,-2 có cực đại -2, không phải 0. Cần dùng âm vô cùng cho đoạn rỗng và xử lý riêng truy vấn cùng đỉnh theo định nghĩa của đề.

Phép max không cần cộng trọng số, nhưng việc mở rộng sang tổng đường hoặc tính tổng cây vẫn có thể cần kiểu rộng. Chọn kiểu theo từng đại lượng, không chỉ dựa vào mảng tổ tiên dùng int.

## 7. Bài toán hoàn chỉnh: mức cạnh lớn nhất nhỏ nhất

Cho đồ thị vô hướng n đỉnh, m cạnh có trọng số nguyên không âm. Có q truy vấn, mỗi truy vấn gồm u,v. Hãy tìm giá trị nhỏ nhất của cạnh nặng nhất trên một đường từ u tới v.

Nếu không có đường, in -1. Nếu u=v, quy ước in 0. Cho phép cạnh song song, cạnh tự nối và đồ thị không liên thông. Đồ thị không thay đổi trong các truy vấn.

Ràng buộc:

\[
1\le n\le200000,\quad
0\le m\le400000,\quad
1\le q\le200000,
\]

\[
0\le w\le10^9.
\]

### Dữ liệu vào

Dòng đầu chứa n,m,q. Mỗi dòng trong m dòng tiếp theo chứa u,v,w, biểu diễn cạnh vô hướng trọng số w. Sau đó là q dòng, mỗi dòng chứa hai đỉnh cần hỏi. Mọi số hiệu đỉnh thuộc đoạn 1 tới n.

### Dữ liệu ra

In một số cho mỗi truy vấn theo đúng thứ tự đầu vào. Giá trị -1 chỉ biểu diễn không có đường vì mọi đáp án hữu hạn theo quy ước bài đều không âm.

### Ví dụ

Dữ liệu vào:

```text
6 7 6
1 2 4
1 3 2
2 3 3
2 4 7
3 4 5
4 5 6
3 5 10
1 2
1 5
2 4
1 6
6 6
4 5
```

Kết quả:

```text
3
6
5
-1
0
6
```

Một rừng khung nhỏ nhất chọn các cạnh 1-3 giá 2, 2-3 giá 3, 3-4 giá 5, 4-5 giá 6; đỉnh 6 đứng riêng.

Truy vấn 1 tới 2 có thể đi 1-3-2, cực đại 3, tốt hơn cạnh trực tiếp giá 4. Truy vấn 1 tới 5 dùng đường cây có cực đại 6. Không có đường nào nối sang 6, nhưng từ 6 tới chính nó vẫn trả 0.

## 8. Cài đặt C++17: Kruskal, root rừng và truy vấn

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <queue>
#include <vector>
using namespace std;

using ll = long long;

class DSU {
    vector<int> parent;
    vector<int> size;

public:
    explicit DSU(int n) : parent(n + 1), size(n + 1, 1) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int u) {
        while (u != parent[u]) {
            parent[u] = parent[parent[u]];
            u = parent[u];
        }
        return u;
    }

    bool unite(int u, int v) {
        u = find(u);
        v = find(v);
        if (u == v) {
            return false;
        }
        if (size[u] < size[v]) {
            swap(u, v);
        }
        parent[v] = u;
        size[u] += size[v];
        return true;
    }
};

struct Edge {
    int u;
    int v;
    ll weight;
};

struct TreeEdge {
    int to;
    ll weight;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;
    vector<Edge> edges(m);
    for (Edge& edge : edges) {
        cin >> edge.u >> edge.v >> edge.weight;
    }

    sort(edges.begin(), edges.end(),
         [](const Edge& a, const Edge& b) {
             return a.weight < b.weight;
         });

    DSU dsu(n);
    vector<vector<TreeEdge>> forest(n + 1);
    for (const Edge& edge : edges) {
        if (dsu.unite(edge.u, edge.v)) {
            forest[edge.u].push_back({edge.v, edge.weight});
            forest[edge.v].push_back({edge.u, edge.weight});
        }
    }

    int LOG = 1;
    while ((1LL << LOG) <= n) {
        ++LOG;
    }

    vector<vector<int>> up(LOG, vector<int>(n + 1, 0));
    vector<vector<ll>> maximum(LOG, vector<ll>(n + 1, 0));
    vector<int> depth(n + 1, 0);
    vector<int> component(n + 1, -1);
    queue<int> pending;
    int componentCount = 0;

    for (int start = 1; start <= n; ++start) {
        if (component[start] != -1) {
            continue;
        }

        component[start] = componentCount;
        up[0][start] = start;
        pending.push(start);

        while (!pending.empty()) {
            int u = pending.front();
            pending.pop();

            for (const TreeEdge& edge : forest[u]) {
                int v = edge.to;
                if (component[v] != -1) {
                    continue;
                }
                component[v] = componentCount;
                depth[v] = depth[u] + 1;
                up[0][v] = u;
                maximum[0][v] = edge.weight;
                pending.push(v);
            }
        }
        ++componentCount;
    }

    for (int j = 1; j < LOG; ++j) {
        for (int u = 1; u <= n; ++u) {
            int middle = up[j - 1][u];
            up[j][u] = up[j - 1][middle];
            maximum[j][u] = max(maximum[j - 1][u],
                                maximum[j - 1][middle]);
        }
    }

    auto maximumOnPath = [&](int u, int v) {
        ll answer = 0;
        if (depth[u] < depth[v]) {
            swap(u, v);
        }

        int difference = depth[u] - depth[v];
        for (int j = 0; j < LOG; ++j) {
            if ((difference >> j) & 1) {
                answer = max(answer, maximum[j][u]);
                u = up[j][u];
            }
        }

        if (u == v) {
            return answer;
        }

        for (int j = LOG - 1; j >= 0; --j) {
            if (up[j][u] != up[j][v]) {
                answer = max(answer, maximum[j][u]);
                answer = max(answer, maximum[j][v]);
                u = up[j][u];
                v = up[j][v];
            }
        }

        answer = max(answer, maximum[0][u]);
        answer = max(answer, maximum[0][v]);
        return answer;
    };

    for (int index = 0; index < q; ++index) {
        int u, v;
        cin >> u >> v;
        if (component[u] != component[v]) {
            cout << -1 << '\n';
        } else {
            cout << maximumOnPath(u, v) << '\n';
        }
    }
    return 0;
}
```

### Vì sao không báo lỗi khi Kruskal chọn ít hơn n-1 cạnh?

Bài này cho phép hỏi các cặp trong một đồ thị không liên thông. Cần giữ MST của từng thành phần thay vì loại toàn bộ dữ liệu.

Nếu đồ thị gốc có c thành phần, rừng chọn n-c cạnh. Root mọi cây và kiểm tra component trước mỗi truy vấn là đủ để phân biệt cặp nối được với cặp không có đường. Không có một tổng MST toàn đồ thị được yêu cầu trong đầu ra.

Mã xét hết cạnh. Nếu đã chọn n-1 cạnh, đồ thị đã nối và có thể dừng phần Kruskal; tuy nhiên việc không dừng vẫn đúng và không đổi cận sau bước sort.

### Cạnh bằng nhau không cần một thứ tự id cố định

Comparator chỉ so trọng số và dùng dấu `<`, đáp ứng thứ tự nghiêm ngặt cần cho sort. Những cạnh bằng nhau có thể được xử lý theo thứ tự khác, tạo một MST khác.

Định lý minimax cho biết mọi MST đều trả cùng giá trị cho từng cặp. Do đó đầu ra truy vấn không phụ thuộc việc cây nào được chọn giữa các cây đồng tối ưu. Nếu cần in một cây theo tiêu chí id, có thể thêm tiêu chí phụ riêng, nhưng bài này không cần.

### Cùng đỉnh không tạo truy vấn đường không hợp lệ

MaximumOnPath(u,u) không cần nâng, trả answer=0. Điều này đúng nhờ quy ước đường rỗng và miền trọng số không âm.

Một đỉnh cô lập cũng được vòng root gán nhãn cây, cha tự trỏ và các mức cực đại 0. Không còn một đỉnh chưa khởi tạo chỉ vì nó không xuất hiện ở cạnh nào.

### Bảng được xây trên các cạnh thật

Khi Kruskal chấp nhận cạnh, mã lưu cả hai hướng vào forest. Các giá trị maximum[0] xuất phát từ chính trọng số của cạnh đó trong rừng, không phải từ parent DSU hoặc vị trí sau sort.

Nếu mở rộng để xuất một cạnh đạt cực đại, thay mỗi giá trị bằng cặp `(trọng số,id)` và gộp bằng một quy tắc max nhất quán. Không lưu một id tùy ý không thuộc đoạn vì nó có cùng trọng số với cực đại cần tìm.

## 9. Chứng minh toàn bộ lời giải

Có ba bước cần nối với nhau:

### Rừng Kruskal đúng trong từng thành phần gốc

Các cạnh được xét theo trọng số tăng. Với mỗi cạnh nối hai thành phần đang chọn, lấy lát cắt là một thành phần DSU. Không cạnh đã chọn nào vượt lát cắt đó; cạnh đang xét là nhẹ nhất qua lát cắt vì mọi cạnh nhẹ hơn đã được xét và không thể còn nối hai tập khác nhau mà chưa được nhận.

Tính chất lát cắt cho phép thêm cạnh mà vẫn có một rừng khung nhỏ nhất chứa mọi lựa chọn trước. Sau khi xét hết, mỗi thành phần gốc được nối thành một cây tối ưu. Cạnh tự nối không gộp tập, cạnh tạo chu trình bị bỏ.

### Bảng nâng trả đúng cực đại trên đường rừng

Mức 0 lưu đúng cạnh cha. Mỗi mức j ghép hai đoạn liên tiếp dài 2^(j-1), nên quy nạp cho đúng tổ tiên và cực đại của đoạn 2^j.

Truy vấn chia đường u-v thành các đoạn nâng để cân bằng độ sâu, các đoạn nâng đồng thời và hai cạnh cuối tới LCA. Những đoạn này phủ đúng đường cây, không đi lên quá điểm gặp. Phép max gộp chúng trả đúng trọng số cạnh nặng nhất.

Nếu hai đỉnh khác nhãn cây, rừng không nối chúng. Kruskal đã xét mọi cạnh nên các nhãn này cũng đúng thành phần liên thông của đồ thị gốc; kết luận không có đường là đúng.

### Cực đại đường rừng bằng minimax gốc

Với cặp cùng thành phần, cây của chúng là một MST của thành phần gốc. Lập luận bỏ cạnh cực đại tạo lát cắt ở phần 3 chứng minh không đường gốc nào có cạnh nặng nhất nhẹ hơn giá trị trên cây.

Đường cây có thật trong đồ thị và đạt chính giá trị đó. Vì vậy kết quả truy vấn của bảng cũng là giá trị tối ưu của bài ban đầu. Trường hợp cùng đỉnh trả theo quy ước 0.

## 10. Phân tích thời gian và bộ nhớ

Gọi c là số thành phần liên thông. Rừng có n-c cạnh, nên danh sách kề forest có O(n) mục. Các phần việc:

| Phần | Thời gian |
|---|---|
| Đọc và sắp xếp cạnh | O(m+m log(m+1)) |
| Khởi tạo DSU và gọi unite | O(n+m alpha(n)) trung bình dồn |
| Root mọi cây | O(n) |
| Dựng hai bảng tổ tiên và cực đại | O(n log(n+1)) |
| Q truy vấn | O(q log(n+1)) theo cận chung |

Tổng thời gian:

\[
O\left(n+m\log(m+1)+m\alpha(n)
 +(n+q)\log(n+1)\right).
\]

Mã không lưu toàn bộ q truy vấn: mỗi câu được đọc và trả lời sau khi tiền xử lý xong. Bộ nhớ gồm vector m cạnh, rừng O(n), DSU O(n) và các bảng O(n log(n+1)):

\[
O(m+n\log(n+1)).
\]

Dùng log(n+1) và log(m+1) để cách viết vẫn phù hợp khi n=1 hoặc m=0. Không gọi toàn lời giải tuyến tính chỉ vì rừng cuối chỉ có O(n) cạnh; phần sort xử lý m cạnh và phần bảng có hệ số log n.

Mỗi maximum chỉ là một trọng số cạnh, nên theo miền bài này còn vừa int. Mã dùng long long để thuận tiện khi mở rộng các đại lượng chi phí. Nếu bổ sung tổng đường hoặc tổng cây, phải kiểm tra các phép cộng theo giới hạn; kiểu của id và độ sâu không cần đổi theo trọng số.

## 11. Dùng cây để trả nhiều loại thông tin mà không nhầm mục tiêu

### Số cạnh và tổng trọng số trên cây đã chọn

Với LCA a của u,v:

\[
\operatorname{edgeCount}(u,v)
=\operatorname{depth}[u]+\operatorname{depth}[v]
 -2\operatorname{depth}[a].
\]

Nếu lưu sumFromRoot, tổng đường cây là:

\[
\operatorname{treeSum}(u,v)
=\operatorname{sumFromRoot}[u]+\operatorname{sumFromRoot}[v]
 -2\operatorname{sumFromRoot}[a].
\]

Các công thức đúng cho cây, nhưng treeSum không mặc định bằng khoảng cách ngắn nhất trong đồ thị gốc. Phải đặt tên dữ liệu và mô tả đầu ra theo đúng phạm vi này.

Nếu đề yêu cầu xuất đường cây, thu đoạn u lên LCA và đoạn v lên LCA, đảo đoạn thứ hai rồi ghép, không lặp LCA hai lần. In k đỉnh cần O(k) thời gian, dù tìm LCA chỉ O(log n).

### Các phép gộp khác cần phần tử trung hòa riêng

Cực tiểu trên đoạn rỗng thường khởi tạo dương vô cùng; cực đại có thể dùng âm vô cùng nếu có cạnh âm. Tổng dùng 0. Không dùng chung một giá trị khởi tạo cho mọi loại truy vấn.

Max và min không phụ thuộc hướng ghép. Nếu gộp một dữ liệu có thứ tự như chuỗi nhãn cạnh từ u tới v, việc thu các đoạn theo chiều đi lên rồi đi xuống cần giữ thứ tự hoặc dữ liệu hai chiều. Không suy ra mọi phép kết hợp có tính kết hợp đều có thể gộp tùy thứ tự như max.

### Tổng hợp trên cây không tự tạo cập nhật động

Các bảng maximum được tính từ trọng số tại lúc tiền xử lý. Nếu một trọng số cây thay đổi, nhiều ô bảng có thể đã cũ. Nếu cập nhật làm cây hiện tại không còn là MST, ngay cả định lý minimax của đồ thị gốc cũng không áp dụng cho cây đó như trước.

Các bài cập nhật giá trị trên một cây cố định có thể cần cấu trúc phân rã cây và truy vấn đoạn. Các bài duy trì MST khi cạnh thay đổi còn có phần thay cây khác. Không thêm lệnh đổi weight trong danh sách cạnh rồi dùng lại bảng tĩnh.
## 12. Truy vấn kết nối theo ngưỡng và một cách xử lý offline

Nếu hỏi “u,v có nối được khi chỉ dùng cạnh w<=X không?”, dùng dữ liệu đã có:

- Nếu khác component: trả không.
- Nếu cùng đỉnh: trả có, do đường rỗng.
- Các trường hợp còn lại: trả có khi maximumOnPath(u,v)<=X.

Không cần binary search rồi BFS cho từng câu, vì giá trị minimax chính là ngưỡng đầu tiên làm hai đỉnh nối được.

### Nếu chỉ hỏi có hoặc không với một X đã cho

Có một phương án khác không cần bảng tổ tiên:

1. Đọc toàn bộ truy vấn (u,v,X) kèm id.
2. Sắp truy vấn theo X tăng dần, cạnh theo w tăng dần.
3. Duy trì DSU riêng, thêm tất cả cạnh có w<=X trước khi trả truy vấn đang xét.
4. Kiểm tra find(u)==find(v), lưu câu trả lời theo id.

Tại mỗi truy vấn, DSU mô tả đúng các thành phần của đồ thị ngưỡng. Truy vấn cần biết trạng thái kết nối ở một mức, không cần dựng một đường cây để lấy cực đại.

Phương án offline cần lưu và sắp truy vấn, còn Kruskal cộng bảng đường cho phép trả các cặp mới theo thứ tự bất kỳ sau tiền xử lý. Chọn theo dữ kiện của đề, không mặc định một cách luôn tốt hơn cách kia.

Các cạnh có trọng số đúng X phải được thêm trước truy vấn dùng điều kiện <=X. Nếu đề hỏi w<X, thay quy tắc bằng dấu <; không trộn hai quy ước khi cạnh và truy vấn cùng mức.

### Cây tái dựng Kruskal là một cấu trúc khác

Có thể ghi lại các lần gộp thành phần thành một cây nhị phân: mỗi lần gộp hai nhóm ở mức w, tạo một nút mới mang giá trị w, nối tới hai gốc cấu trúc đại diện cho hai nhóm. Các đỉnh gốc của đồ thị là lá.

Với hai lá khác nhau cùng thành phần, giá trị tại LCA của chúng cho mức trọng số mà hai nhóm lần đầu nối được. Khi nhiều cạnh bằng nhau, cấu trúc có thể tùy thứ tự gộp nhưng các mức kết nối vẫn đúng.

Đó là cây của **lịch sử hợp nhất**, không phải danh sách cạnh MST thật để in đường của đồ thị. Nó cần bảng cha và cách quản lý nhãn riêng; mảng parent đã bị nén của một DSU thông thường không tự là cây tái dựng.

Bài chính dùng trực tiếp rừng MST và cực đại đường, nên không cần xây thêm cấu trúc này.

## 13. Cạnh ngoài cây cho các phép đổi và ràng buộc

Giả sử đồ thị liên thông, T là một MST có tổng W. Lưu một cạnh e=u-v ngoài cây, với u khác v. Gọi M là cực đại trên đường T nối u,v.

Thêm e tạo đúng một chu trình. Bỏ một cạnh f đạt M trên đường đó cho cây:

\[
T'=T-\{f\}+\{e\},
\qquad w(T')=W+w(e)-M.
\]

Vì T là MST nên w(e)>=M. Nếu thấy w(e)<M, ta đã tìm được một cây rẻ hơn, nghĩa cây đang kiểm tra không phải MST hoặc dữ liệu truy vấn sai.

### Kiểm tra một cây cho trước

Một cây khung T là MST khi và chỉ khi mọi cạnh ngoài cây có hai đầu khác nhau thỏa w(e)>=M_T(u,v).

Tính cần đã có từ phép đổi làm giảm tổng. Để thấy tính đủ, bỏ một cạnh a bất kỳ của T để tạo lát cắt. Mọi cạnh khác e vượt lát cắt đều có đường trong T đi qua a. Điều kiện cho:

\[
w(e)\ge M_T(u,v)\ge w(a).
\]

Vậy a nhẹ nhất qua lát cắt ấy. Có thể biến một cây khung bất kỳ R thành T bằng cách thêm từng cạnh a còn thiếu của T và bỏ một cạnh ngoài T vượt lát cắt tương ứng, không tăng tổng và không bỏ các cạnh đã chung với T. Cuối cùng T không đắt hơn R nào khác.

Đây là một ứng dụng của bảng cực đại cho việc kiểm chứng, không cần tổng đường giữa hai đầu e. Nếu cần xuất bằng chứng, lưu thêm id cạnh đạt cực đại trong bảng.

### Buộc một cạnh cụ thể phải thuộc cây

Nếu e đã nằm trong T, tổng nhỏ nhất có điều kiện chứa e vẫn là W. Nếu e ngoài T và không phải tự nối, công thức W+w(e)-M là tổng nhỏ nhất của các cây khung bắt buộc chứa e.

Không chỉ chứng minh rằng nó tạo **một** cây hợp lệ. Xét cây R bất kỳ chứa e. Bỏ e khỏi R tạo hai phía. Đường T từ u tới v phải có một cạnh g vượt hai phía này; trọng số g không lớn hơn M.

Thêm g vào R-e cho một cây khung của đồ thị gốc. Do W là tổng tối ưu:

\[
W\le w(R)-w(e)+w(g)
\le w(R)-w(e)+M.
\]

Suy ra w(R)>=W+w(e)-M. Cây T' đạt đúng cận, nên tối ưu có điều kiện. Nếu e là tự nối, không cây khung nào chứa được nó.

Bài toán này cần tổng W với kiểu số đủ rộng và có thể cần id cạnh để phân biệt các cạnh song song. Bài chính chỉ hỏi minimax nên không lưu những thông tin đó.

### Cây khác và cây có tổng lớn hơn nghiêm ngặt

Nếu w(e)=M, phép đổi cho một cây khác cùng tổng W. Đây là cách nhận biết một lựa chọn MST khác, không phải một cây có tổng lớn hơn.

Nếu đề hỏi cây nhỏ nhất **khác tập cạnh** với T, kết quả có thể vẫn bằng W. Nếu đề hỏi tổng nhỏ nhất **lớn hơn W**, không thể chỉ lấy các công thức W+w(e)-M rồi bỏ những công thức bằng W mà không phân tích thêm.

Ví dụ tam giác có ba cạnh trọng số 1,2,2. MST có tổng 3, có một MST khác tổng 3, và cây gồm hai cạnh giá 2 có tổng 4. Với một MST cố định, cạnh ngoài cây giá 2 thay cạnh cực đại 2 chỉ tạo tổng 3; muốn tổng 4 cần bỏ cạnh giá 1 trên cùng đường.

Các lời giải cho tổng lớn hơn nghiêm ngặt thường phải giữ thêm các mức cực đại phân biệt và xét đúng quy tắc thay thế. Một bảng chỉ có một cực đại giải được bài chính nhưng chưa tự giải mọi biến thể “cây thứ hai”.

### Xóa một cạnh cây không phải cùng công thức

Nếu bắt buộc bỏ một cạnh f của T, cần tìm cạnh nhẹ nhất khác nối qua lát cắt của T-f. Đó là bài tìm **cạnh thay thế qua lát cắt**, không phải chỉ hỏi cực đại trên một đường đã biết.

Bảng maximum không trực tiếp liệt kê mọi cạnh vượt lát cắt. Cần xử lý thêm các cạnh ngoài cây hoặc một phương pháp phù hợp với số truy vấn xóa. Không lấy W-w(f) rồi cộng một cạnh rẻ bất kỳ ngoài cây, vì nó có thể không nối hai phía vừa tách.

## 14. Bài toán đối ngẫu: đường có cạnh yếu nhất lớn nhất

Một số đề gán dung lượng cho cạnh. Dung lượng của một đường là dung lượng nhỏ nhất trên đường đó, vì cạnh yếu nhất giới hạn toàn đường. Cần tối đa hóa giá trị ấy:

\[
C^*(u,v)=\max_{P:u\leadsto v}\min_{e\in P}w(e).
\]

Trong đồ thị vô hướng, dựng một **cây khung lớn nhất** bằng Kruskal xét trọng số giảm dần. Cạnh nhẹ nhất trên đường cây giữa u,v bằng C*(u,v).

Chứng minh đối xứng: bỏ cạnh nhẹ nhất f trên đường cây tạo một lát cắt. Nếu có cạnh vượt lát cắt nặng hơn f, thay nó sẽ làm tổng cây lớn hơn, trái với tính tối ưu của cây khung lớn nhất. Mọi đường gốc phải vượt lát cắt, nên cạnh yếu nhất của nó không thể tốt hơn giá trị đã đạt trên cây.

Cách chuẩn bị dữ liệu tương tự nhưng cần đổi cả hai phần:

- Kruskal chọn cây khung **lớn nhất**, không giữ MST nhỏ nhất.
- Bảng đoạn lưu **cực tiểu**, không giữ cực đại.

Cực tiểu của đoạn rỗng cần phần tử trung hòa dương vô cùng; truy vấn cùng đỉnh phải theo quy ước của đề về dung lượng đường rỗng. Không sao chép answer=0 của bài minimax rồi dùng cho mọi bài maximin.

Định lý này dành cho vô hướng. Với mạng có hướng, khả năng đi theo một cung không tương đương đi ngược lại, và một cây khung vô hướng không bảo toàn những truy vấn dung lượng theo hướng.

## 15. Điều kiện và giới hạn cần giữ rõ

### Cần MST cho bảo đảm mọi cặp minimax

Một cây khung bất kỳ chưa đủ. Ngay cả một cây chỉ tối ưu **cạnh nặng nhất của toàn cây** cũng chưa chắc trả đúng minimax cho mọi cặp.

Xét các cạnh:

```text
1-2, gia 1
1-3, gia 2
2-3, gia 2
3-4, gia 10
```

Cạnh 3-4 giá 10 là cầu, nên mọi cây khung đều có cạnh nặng nhất 10. Cây chọn 1-3,2-3,3-4 tối ưu theo tiêu chí cạnh nặng nhất toàn cây, nhưng đường 1 tới 2 có cực đại 2. Trong đồ thị gốc có cạnh 1-2 giá 1, nên minimax của cặp đó là 1.

MST chọn cạnh 1-2 và một cạnh giá 2 để nối vùng đầu, trả đúng mọi cặp. Không thay điều kiện MST bằng một tiêu chí yếu hơn nếu chưa chứng minh đáp ứng đúng các truy vấn.

### Trọng số âm cần sửa quy ước và phần tử trung hòa

Chứng minh lát cắt cho minimax vẫn dùng được với trọng số âm khi hai đầu khác nhau. Kruskal cũng không yêu cầu không âm. Tuy nhiên mã bài chính dùng 0 cho đoạn rỗng và -1 cho không có đường, nên không nhận trực tiếp miền âm.

Nếu đáp án một đường có thể bằng -1, số -1 không còn phân biệt không nối được. Dùng một trạng thái đầu ra riêng theo đề. Với u=v, định nghĩa kết quả riêng thay vì để âm vô cùng nội bộ bị in như một trọng số cạnh thật.

### Đồ thị và trọng số phải giữ nguyên

Các cạnh ngoài cây thay trọng số có thể làm cây cũ không còn là MST, ngay cả khi trọng số của những cạnh đang trong cây không đổi. Khi ấy truy vấn maximum trên cây vẫn trả đúng cực đại **trong cây cũ**, nhưng có thể không còn là minimax trong đồ thị mới.

Thêm, xóa hoặc sửa cạnh cần một chiến lược xây lại hoặc duy trì phù hợp. Một DSU chỉ biết hợp nhất không đủ tự thay cạnh để giữ MST động.

### Truy vấn chỉ về liên thông không cần mọi bảng

Nếu chỉ hỏi u,v có nối được trong đồ thị gốc không, nhãn component hoặc DSU sau khi xét hết cạnh đã đủ. Không cần sort để tối ưu trọng số, không cần dựng MST và không cần bảng đường.

Nếu hỏi ngưỡng X ở mỗi truy vấn và được xử lý offline, có phương án ở phần 12. Nếu hỏi giá trị minimax cho các cặp đến dần sau tiền xử lý, MST cộng bảng cực đại là một lựa chọn phù hợp.

Lựa chọn cấu trúc cần xuất phát từ câu hỏi cụ thể, không thêm mọi bảng chỉ vì đã dựng được cây.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng cây khung tùy ý cho minimax gốc | Có thể giữ một cạnh quá lớn giữa một cặp | Dựng MST hoặc chứng minh cấu trúc tương đương |
| Coi tổng đường MST là khoảng cách ngắn nhất gốc | Bỏ mất lối tắt ngoài cây | Tách truy vấn tổng trên cây với minimax trên đồ thị |
| Dùng parent DSU làm cây truy vấn | Có thể tạo các cạnh không tồn tại | Lưu danh sách cạnh được Kruskal nhận |
| Dùng cạnh nặng nhất toàn MST cho mọi cặp | Cạnh đó có thể nằm ở nhánh khác | Hỏi cực đại trên đúng đường u-v |
| Chỉ root từ đỉnh 1 | Bỏ dữ liệu các thành phần khác | Duyệt mọi cây, kể cả đỉnh cô lập |
| Gọi nâng nhị phân giữa hai cây khác nhau | Không có một đường thật để gộp | Kiểm tra component trước |
| Quên gộp cạnh khi nâng cân bằng độ sâu | Mất cực đại của đoạn bị nhảy qua | Cập nhật answer trước mỗi lần thay đỉnh |
| Chỉ gộp một nhánh gần LCA | Có thể bỏ cạnh nặng nhất phía còn lại | Gộp hai cạnh cuối tới cha chung |
| Khởi tạo cực đại 0 rồi nhận trọng số âm | Trả giá không có trên đường | Đổi phần tử trung hòa và quy ước đầu ra |
| Bảng tổ tiên có quá ít mức | Không nâng được một chuỗi dài | Tính LOG theo n |
| Nhầm depth với tổng trọng số | Sai số bước cần nâng khi có trọng số 0 hoặc khác nhau | Depth đếm cạnh, tổng lưu riêng nếu cần |
| Lưu mọi truy vấn dù có thể trả tuần tự | Tăng bộ nhớ không cần thiết | Mã chính đọc và trả sau tiền xử lý |
| Dừng Kruskal ở lần hai đỉnh truy vấn nào đó nối được rồi dùng cho mọi cặp | Các vùng khác chưa có cây đầy đủ | Dựng đủ rừng cho phạm vi truy vấn |
| Dấu bằng bị coi là cây chưa tối ưu | Một phép đổi bằng tổng vẫn có thể là MST | Cải thiện cần dấu nhỏ hơn nghiêm ngặt |
| Tự nối được dùng như cạnh bắt buộc trong cây | Không thể là cạnh cây | Xử lý không tồn tại cây chứa tự nối |
| Áp dụng min/max đối ngẫu nhưng không đổi cây nhỏ nhất thành lớn nhất | Tối ưu sai tiêu chí | Đổi cả thứ tự Kruskal lẫn phép gộp |
| Dùng bảng cũ sau sửa trọng số ngoài cây | MST cũ có thể mất tính tối ưu | Xây lại hoặc có phương pháp cập nhật riêng |

Khi một truy vấn cho giá trị sai, có thể kiểm tra theo ba lớp: các cạnh đã chọn có tạo đúng rừng MST không, bảng có trả đúng đường trên rừng đó không, và truy vấn gốc có thực sự là đại lượng được định lý minimax bảo toàn không. Một mã nâng nhị phân đúng không cứu được việc đặt sai mục tiêu.
## 17. Bộ ca tự kiểm thử

Các ca trong bảng độc lập và tuân thủ miền trọng số không âm của bài chính.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Một đỉnh, không cạnh | Hỏi 1,1 | Trả 0 |
| Hai đỉnh tách rời | Không cạnh, hỏi 1,2 | Trả -1 |
| Hai đỉnh một cạnh | Cạnh giá 7 | Truy vấn hai đầu trả 7 |
| Đồ thị vốn là cây | Mọi cạnh phải được giữ | Kết quả là cực đại đúng đường cây |
| Đường nhiều cạnh nhỏ | 1-2=2,2-3=2,1-3=3 | Hỏi 1,3 trả 2, không trả tổng 4 hoặc cạnh trực tiếp 3 |
| Cạnh nặng ở nhánh khác | 1-2=100,2-3=1,3-4=1 | Hỏi 2,4 trả 1, không lấy 100 toàn cây |
| Hai nhánh dưới LCA | Gốc có hai cây con với cực đại khác nhau | Gộp đủ cả hai phía của đường |
| Một đỉnh là tổ tiên | Hỏi đỉnh sâu với cha hoặc tổ tiên xa | Cân bằng độ sâu thu đủ đoạn |
| Nhiều cây | Mỗi vùng có các cạnh khác nhau | Hỏi trong vùng đúng, khác vùng trả -1 |
| Cạnh song song | Cùng hai đầu giá 9 và 3 | Minimax giữa hai đầu là 3 |
| Tự nối tại đỉnh cô lập | Chỉ có cạnh u-u | Hỏi u,u trả 0, không nối sang đỉnh khác |
| Toàn cạnh 0 | Một vùng nối được bằng cạnh miễn phí | Mọi cặp trong vùng trả 0 |
| Tam giác đồng giá | Ba cạnh giá 5 | Mọi cặp khác nhau trả 5 dù MST có thể đổi |
| Chuỗi dài | N lớn, truy vấn giữa hai đầu | Đủ mức tổ tiên, không đệ quy sâu |
| Cạnh giá 10^9 | Nhiều cạnh trên đường | Trả một trọng số cực đại, không cộng thành tổng |

### Ca có nhiều thành phần

Dữ liệu vào:

```text
4 2 4
1 2 7
3 4 2
1 2
1 3
3 4
4 4
```

Kết quả:

```text
7
-1
2
0
```

Nếu chỉ root cây chứa 1, truy vấn 3,4 có thể dùng dữ liệu mặc định và trả sai. Nếu thêm một siêu gốc bằng cạnh 0, truy vấn 1,3 có thể bị nhận nhầm là có đường. Nhãn thành phần cần được kiểm tra trước truy vấn đường.

### Ca phân biệt cực đại đúng đường với toàn cây

Dữ liệu vào:

```text
4 3 5
1 2 100
2 3 1
3 4 1
2 4
3 4
1 4
1 1
2 3
```

Kết quả:

```text
1
1
100
0
1
```

Đồ thị này vốn là cây, nên không có lựa chọn MST khác. Mọi lỗi còn lại nằm ở đường được hỏi, phần tử trung hòa hoặc cách gộp các đoạn, không phải thứ tự Kruskal.

Dùng những dữ liệu vốn là cây giúp tách lỗi bảng đường khỏi lỗi dựng cây. Sau đó dùng đồ thị có cạnh ngoài cây để kiểm tra thêm định lý tối ưu và việc chọn rừng.

### Đối chiếu bằng một thuật toán minimax trực tiếp

Trên đồ thị nhỏ, có thể dùng một dạng Floyd–Warshall làm tham chiếu. Gọi B[i][j] là giá trị tốt nhất của cạnh nặng nhất trên đường i tới j, khởi tạo:

- B[i][i]=0 theo quy ước bài.
- Với mỗi cạnh u-v, giữ min của trọng số trực tiếp ở B[u][v] và B[v][u].
- Cặp chưa có đường là INF lớn hơn mọi trọng số.

Với k ở vòng ngoài, thử:

\[
B[i][j]
=\min\left(B[i][j],\max(B[i][k],B[k][j])\right)
\]

khi cả hai đoạn hữu hạn. Ghép hai đường tạo một đường có cạnh nặng nhất bằng max của hai cực đại; chọn tốt hơn là phép min. Đây là đúng đại lượng minimax, không dùng công thức cộng của Floyd–Warshall tính tổng.

So toàn bộ cặp với Kruskal và bảng đường trên đồ thị nhỏ. Đổi INF sang -1 khi so trạng thái không tới được, không so trực tiếp một dấu nội bộ với đáp án hữu hạn.

Cách tham chiếu này không dựng MST, nên có thể làm lộ lỗi ở cả phần lựa chọn cạnh lẫn phần truy vấn. Nó có thời gian O(n^3) và bộ nhớ O(n^2), chỉ dùng cho dữ liệu đủ nhỏ.

Một lựa chọn khác là tìm đường minimax từ từng nguồn bằng heap, dùng phép nới lỏng:

```text
candidate = max(best[u], weight(u,v))
nếu candidate < best[v]: cập nhật best[v]
```

Khởi tạo nguồn bằng 0 trong miền trọng số không âm, các đỉnh khác bằng INF. Nó tối ưu trực tiếp cực đại đường, không cộng trọng số như Dijkstra tìm tổng thông thường.

### Đối chiếu bảng nâng trên chính cây đã chọn

Trên rừng nhỏ, tìm đường u-v bằng một BFS hoặc DFS trực tiếp rồi quét các cạnh của đường để lấy cực đại. So với maximumOnPath cho mọi cặp cùng cây.

Đây là cách kiểm tra riêng lớp nâng nhị phân. Nếu nó khớp nhưng kết quả còn khác thuật toán minimax trên đồ thị gốc, cần xem lại việc cây đã dựng có đúng MST hay không, hoặc cách phân biệt các thành phần.

Có thể tạo cây dạng chuỗi, sao, hai nhánh sâu và một rừng nhiều đỉnh cô lập. Cần có trường hợp LCA trùng một đầu và trường hợp hai đầu nằm ở hai nhánh khác nhau để đi qua mọi nhánh của hàm truy vấn.

### Kiểm tra những bất biến tiền xử lý

Sau khi dựng rừng và bảng:

- Mỗi cạnh được chọn là một cạnh thật của đầu vào; hai đầu của nó nằm cùng component.
- Mọi đỉnh có component hợp lệ, kể cả đỉnh không kề cạnh nào.
- Nếu có c cây, số cạnh chọn bằng n-c.
- Mỗi gốc có depth=0, up[0] tự trỏ và maximum[0]=0 theo hợp đồng bài.
- Với một đỉnh không phải gốc, cha có độ sâu giảm đúng 1 và cạnh cha có trọng số đã lưu trong maximum[0].
- Mỗi ô mức j được ghép đúng từ hai ô mức j-1 với đỉnh trung gian tương ứng.

Nếu cần kiểm tra định lý MST sau khi dựng, với mỗi cạnh gốc u-v có hai đầu khác nhau, phải có maximumOnPath(u,v)<=w(u,v). Chính cạnh đó là một đường gốc, nên minimax không thể lớn hơn nó.

Điều kiện cuối là một phép kiểm tra cấu trúc mạnh trên một cây khung hợp lệ. Không áp dụng trước khi biết hai đầu ở cùng cây, không dùng một hàm đường chưa được xác nhận để tự chứng minh chính nó đúng.

### Các quan hệ hỗ trợ kiểm tra kết quả

Với bài minimax không âm:

- Đổi thứ tự hai đầu truy vấn giữ nguyên kết quả vì đồ thị vô hướng.
- Đổi thứ tự cạnh đầu vào không đổi đáp án, dù có thể đổi MST được chọn.
- Nhân mọi trọng số với c>0 nhân các đáp án hữu hạn với c, trong phạm vi kiểu số.
- Thêm một cạnh không thể làm minimax giữa một cặp đã nối được tăng lên.
- Thêm tự nối không thay đổi câu trả lời của mọi cặp theo quy ước bài.
- Với u khác v nối được, đáp án phải bằng trọng số của một cạnh thật trên một đường tối ưu, và vì vậy thuộc một mức trọng số xuất hiện trong đồ thị.
- Nếu các cạnh cùng hoặc thấp hơn X đã nối được u,v, đáp án phải không vượt X.

Các quan hệ giúp tìm lỗi nhưng không thay thế so sánh tối ưu độc lập. Chẳng hạn một mã trả cực đại toàn thành phần có thể vẫn đối xứng và không đổi theo thứ tự cạnh, nhưng sai nhiều cặp.

### Kiểm tra hiệu quả ở giới hạn lớn

Nhiều cạnh song song làm m lớn dù cây cuối rất nhỏ; phải tính thời gian sort theo m. Một chuỗi dài làm depth gần n và kiểm tra đầy đủ bảng tổ tiên. Một đồ thị m=0 với n lớn kiểm tra việc khởi tạo mọi đỉnh và xử lý nhiều cây đơn.

Một lượng lớn truy vấn cùng cặp vẫn cần đọc, trả q dòng nhưng không được dựng lại MST hoặc bảng cho từng câu. Phần tiền xử lý chỉ chạy một lần trên đồ thị tĩnh.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Đường trên một MST có luôn là đường ngắn nhất theo tổng không?

Không. MST tối ưu tổng của toàn mạng cây. Đường trong cây có thể có tổng lớn hơn một lối tắt ngoài cây. Tính chất được dùng trong bài là tối ưu cạnh nặng nhất trên đường.

### Câu 2. Vì sao mọi đường gốc phải có một cạnh ít nhất bằng cực đại trên đường MST?

Bỏ một cạnh cực đại của đường MST chia cây thành hai phía chứa hai đầu truy vấn. Mọi đường gốc phải vượt lát cắt này. Nếu có cạnh vượt nhẹ hơn, có thể thay nó vào MST để giảm tổng, mâu thuẫn tính tối ưu.

### Câu 3. Nhiều MST có thể trả các giá trị minimax khác nhau không?

Không cho cùng một cặp trong cùng thành phần. Mỗi đường MST đều đạt đúng giá trị minimax của đồ thị gốc, nên cực đại bằng nhau. Tổng đường hoặc dãy cạnh cụ thể vẫn có thể khác.

### Câu 4. Parent của DSU có dùng để truy vấn đường không?

Không. Nó là liên kết đại diện và có thể bị nén qua một cặp đỉnh không có cạnh thật. Phải lưu các cạnh Kruskal chọn, rồi dựng cha của cây từ danh sách đó.

### Câu 5. Nếu đồ thị không liên thông thì phải bỏ toàn bộ lời giải không?

Không trong bài nhiều truy vấn này. Dựng rừng khung nhỏ nhất, trả giá trị trong từng thành phần và báo không có đường giữa các thành phần. Chỉ bài yêu cầu một cây khung toàn đồ thị mới cần báo không tồn tại MST toàn cục.

### Câu 6. Vì sao phải gộp cực đại trước mỗi lần nâng đỉnh?

Vì lần nâng bỏ qua một đoạn cạnh. Nếu chỉ đổi đỉnh mà không ghi giá trị đoạn, cạnh nặng nhất có thể bị bỏ khỏi kết quả, đặc biệt khi một đầu là tổ tiên của đầu kia.

### Câu 7. Khởi tạo answer=0 có dùng được khi có cạnh âm không?

Không cho đường không rỗng có thể toàn trọng số âm. Cần âm vô cùng làm phần tử trung hòa và quy ước riêng cho cùng đỉnh, đồng thời phân biệt trạng thái không có đường với một đáp án âm hợp lệ.

### Câu 8. Khi buộc cạnh e ngoài MST xuất hiện, vì sao bỏ cực đại đúng đường?

Thêm e tạo chu trình gồm chính e và đường giữa hai đầu trong cây. Chỉ cạnh trên chu trình đó có thể bị bỏ để giữ cây; bỏ cạnh nặng nhất làm mức tăng tổng nhỏ nhất, đạt công thức W+w(e)-M.

### Câu 9. Công thức thay cạnh có tự cho tổng nhỏ nhất lớn hơn MST không?

Không trong mọi trường hợp có đồng hạng. Thay cực đại có thể chỉ cho một MST khác cùng tổng, còn tổng lớn hơn nhỏ nhất cần bỏ một cạnh nhẹ hơn trên cùng đường. Phải xử lý đúng định nghĩa “cây khác” hoặc “tổng lớn hơn nghiêm ngặt”.

### Câu 10. Bài tối đa hóa cạnh yếu nhất dùng cùng cây và cùng bảng được không?

Không. Nó dùng cây khung lớn nhất và cực tiểu trên đường. Cần đổi cả thứ tự Kruskal lẫn phép gộp và phần tử trung hòa, theo định lý đối ngẫu tương ứng.

### Câu 11. Một cây tối ưu cạnh nặng nhất toàn cây có đủ cho mọi cặp minimax không?

Không. Tiêu chí toàn cây có thể bị chi phối bởi một cạnh bắt buộc ở nhánh khác, trong khi một vùng bên trong chọn cạnh chưa tốt cho một cặp. MST cho bảo đảm mạnh hơn được dùng trong bài.

### Câu 12. Khi nào không cần bảng đường dù đã có DSU?

Nếu chỉ hỏi liên thông trong đồ thị gốc, nhãn tập đã đủ. Nếu các truy vấn có ngưỡng đã cho và được xử lý offline, có thể sắp theo ngưỡng rồi dùng DSU. Bảng đường phục vụ việc lấy giá trị trên đường hoặc ngưỡng kết nối giữa các cặp sau tiền xử lý.

Kết hợp cây khung với truy vấn đường đi cần hai chứng minh: cây phải bảo toàn đúng đại lượng của đồ thị gốc, và cấu trúc truy vấn phải trả đúng dữ liệu trên cây. Với minimax vô hướng, MST cùng cực đại đường đáp ứng cả hai. Khi đổi sang tổng đường, cạnh yếu nhất, cạnh bắt buộc hoặc cập nhật, cần xác định lại mục tiêu và dữ liệu cần lưu trước khi dùng cùng khung cài đặt.