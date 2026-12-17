# Phân tích cạnh bắt buộc, cạnh có thể chọn và cây khung thay thế

## 1. Từ tìm một MST đến hiểu toàn bộ các lựa chọn tối ưu

Thuật toán Kruskal hoặc Prim tìm được **một** cây khung nhỏ nhất, viết tắt là MST. Nhưng một đồ thị có thể có nhiều cây khác nhau cùng đạt tổng trọng số tối ưu.

Sau khi tìm một MST, đề bài có thể hỏi thêm:

- Cạnh nào xuất hiện trong mọi MST?
- Cạnh nào xuất hiện trong ít nhất một MST?
- Cạnh nào không thể thuộc bất kỳ MST nào?
- Có một cây khung khác với cây vừa tìm nhưng cùng tổng hay không?
- Cây khung khác rẻ nhất có tổng bao nhiêu?
- Nếu bắt buộc tổng lớn hơn tối ưu, mức nhỏ nhất tiếp theo là bao nhiêu?

Những câu hỏi này khác nhau. Một cạnh được Kruskal chọn không có nghĩa nó bắt buộc. Một cạnh bị Kruskal bỏ cũng không có nghĩa nó không bao giờ thuộc MST.

Để phân tích đúng, cần xử lý các cạnh bằng trọng số theo nhóm và dùng tính chất lát cắt, chu trình. Để tìm cây thay thế, ta thêm một cạnh ngoài cây rồi bỏ một cạnh trên chu trình vừa tạo.

Bài học dùng đồ thị **vô hướng**, đỉnh từ \(0\) đến \(n-1\), mỗi cạnh có mã riêng. Có thể có trọng số âm, cạnh song song và khuyên. Nếu đồ thị không liên thông, không tồn tại MST toàn đồ thị; các chương trình sẽ báo trường hợp đó riêng.

## 2. Định nghĩa rõ ba loại cạnh

Giả sử đồ thị liên thông và gọi \(\mathcal T\) là tập mọi MST.

Với một cạnh đầu vào \(e\), ta phân loại:

| Nhãn | Điều kiện | Ý nghĩa |
|---|---|---|
| `ALL` | \(e\in T\) với mọi \(T\in\mathcal T\) | Cạnh bắt buộc trong mọi MST |
| `SOME` | Có MST chứa \(e\), cũng có MST không chứa \(e\) | Cạnh có thể chọn nhưng không bắt buộc |
| `NONE` | Không MST nào chứa \(e\) | Cạnh không thể chọn trong MST |

Trong một số tài liệu, “cạnh có thể chọn” bao gồm cả `ALL` và `SOME` vì đều thuộc ít nhất một MST. Bài học dùng ba nhãn rời nhau như bảng để tránh nhập nhằng.

### 2.1. Bắt buộc trong MST khác bắt buộc để đồ thị liên thông

Một **cầu của đồ thị gốc** phải nằm trong mọi cây khung, vì bỏ nó làm đồ thị mất liên thông.

Nhưng một cạnh `ALL` chưa chắc là cầu của đồ thị gốc.

Ví dụ tam giác:

~~~text
0 -- 1, trọng số 1
1 -- 2, trọng số 2
0 -- 2, trọng số 10
~~~

Đồ thị không có cầu. Tuy vậy, MST duy nhất chọn hai cạnh trọng số \(1\) và \(2\); cả hai là `ALL`.

Cạnh nặng \(10\) cho phép nối vòng về mặt cấu trúc, nhưng không thay được cạnh nhẹ mà vẫn giữ tổng tối ưu.

Vì vậy, tìm cầu trên đồ thị gốc chưa giải được bài phân loại cạnh MST.

### 2.2. Một cây được chọn không quyết định nhãn

Tam giác có cả ba cạnh trọng số \(1\):

~~~text
0 -- 1
 \  /
   2
~~~

Kruskal chọn hai cạnh nào đó và bỏ cạnh còn lại. Nhưng mỗi cạnh đều có thể nằm trong một cây tổng \(2\), và mỗi cạnh cũng có thể bị bỏ.

Cả ba cạnh đều là `SOME`.

Thứ tự mã cạnh khi hòa chỉ quyết định MST đại diện mà thuật toán trả, không quyết định cạnh bắt buộc.

### 2.3. Cạnh song song phải được phân biệt bằng mã

Hai đỉnh có hai cạnh khác nhau cùng trọng số \(5\). Mỗi MST chỉ chọn một cạnh, nên cả hai đều là `SOME`.

Nếu một cạnh trọng số \(3\), cạnh kia \(5\):

- Cạnh \(3\) là `ALL`.
- Cạnh \(5\) là `NONE`.

Hai cạnh có cùng hai đầu mút vẫn là hai đối tượng đầu vào khác nhau. Không gộp chúng nếu đề yêu cầu phân loại từng cạnh.

Khuyên không thuộc cây khung nên luôn là `NONE`, kể cả khi trọng số âm.

## 3. Hai cách thử trực tiếp để hiểu ý nghĩa nhãn

Gọi \(W\) là tổng MST của đồ thị gốc.

### 3.1. Cấm một cạnh

Bỏ cạnh \(e\), chạy lại MST:

- Nếu đồ thị không còn cây khung, \(e\) là `ALL`.
- Nếu tổng tối ưu tăng lớn hơn \(W\), \(e\) cũng là `ALL`.
- Nếu vẫn có cây tổng \(W\), tồn tại một MST không dùng \(e\), nên \(e\) không bắt buộc.

Phép thử này chưa phân biệt `SOME` với `NONE` nếu chỉ biết cạnh không bắt buộc.

### 3.2. Ép một cạnh phải được chọn

Với cạnh không phải khuyên, có thể:

1. Khởi tạo DSU.
2. Chọn cạnh \(e\), cộng trọng số của nó và hợp nhất hai đầu.
3. Chạy Kruskal trên các cạnh khác để hoàn thành cây.

Nếu cây tốt nhất có chứa \(e\) đạt tổng \(W\), cạnh thuộc ít nhất một MST. Nếu tổng lớn hơn \(W\), nó là `NONE`.

Khuyên không thể ép vào một cây, nên xử lý ngay là `NONE`.

Kết hợp phép thử ép và cấm:

- Ép không đạt \(W\): `NONE`.
- Ép đạt \(W\), cấm không đạt \(W\): `ALL`.
- Cả ép và cấm đều đạt \(W\): `SOME`.

### 3.3. Vì sao không dùng cách chạy lại cho mọi cạnh lớn?

Sau khi sắp xếp một lần, mỗi lần Kruskal vẫn phải khởi tạo DSU và quét nhiều cạnh. Làm cho từng cạnh có thể tốn cỡ bậc hai theo số cạnh, thêm chi phí theo số đỉnh.

Cách thử trực tiếp rất hữu ích để:

- Hiểu định nghĩa.
- Làm bộ đối chiếu trên dữ liệu nhỏ.
- Giải bài có số cạnh rất ít.

Với \(n,m\) lớn, ta cần tận dụng việc mọi cạnh cùng trọng số có thể được xét trong cùng một đồ thị tạm.

## 4. Kruskal theo nhóm trọng số

### 4.1. DSU trước một nhóm chỉ chứa cạnh nhẹ hơn

Sắp xếp cạnh theo trọng số tăng. Xét một nhóm có trọng số \(w\).

Trước khi xử lý nhóm này, DSU biểu diễn các thành phần liên thông của đồ thị chỉ dùng cạnh có trọng số:

\[
<w.
\]

DSU chưa hợp nhất bất kỳ cạnh nào của nhóm \(w\).

Đây là bất biến quan trọng nhất của phép phân loại.

Với một cạnh \(e=(u,v,w)\), gọi:

\[
a=\operatorname{find}(u),\qquad
b=\operatorname{find}(v).
\]

### 4.2. Hai đầu đã cùng DSU: `NONE`

Nếu \(a=b\), tồn tại một đường từ \(u\) tới \(v\) chỉ dùng cạnh nhẹ hơn \(w\).

Thêm cạnh \(e\) tạo một chu trình mà \(e\) là cạnh nặng nhất nghiêm ngặt. Một MST không thể chứa \(e\): bỏ \(e\) rồi dùng một cạnh nhẹ hơn thích hợp qua lát cắt sẽ làm tổng giảm.

Do đó:

\[
a=b\quad\Longrightarrow\quad e\text{ là }\mathrm{NONE}.
\]

Lập luận bao gồm khuyên, vì hai đầu khuyên luôn cùng một đỉnh.

Nếu đường thay thế chỉ dùng cạnh **bằng** \(w\), kết luận này không còn đúng. Đó là lý do không được union các cạnh bằng trọng số quá sớm.

### 4.3. Hai đầu khác DSU: tạo cạnh trong đồ thị tạm

Co mỗi thành phần DSU thành một đỉnh tạm. Với mọi cạnh nhóm \(w\) có \(a\ne b\), thêm một cạnh vô hướng giữa hai đỉnh tạm tương ứng.

Gọi đồ thị đó là \(H_w\).

- Mọi cạnh của \(H_w\) có cùng trọng số \(w\).
- Có thể có cạnh song song do nhiều cạnh gốc nối cùng hai thành phần DSU.
- Không giữ khuyên, vì chúng đã bị phân loại `NONE`.
- Mỗi cạnh tạm giữ mã cạnh gốc.

Trong mỗi thành phần liên thông của \(H_w\), Kruskal cần chọn một cây nối các đỉnh tạm. Các cây đó đều có cùng số cạnh và cùng tổng tại mức trọng số \(w\).

### 4.4. Cầu của đồ thị tạm là `ALL`

Nếu một cạnh tạm là cầu, bỏ nó làm một phần của \(H_w\) tách ra.

Không có cách dùng các cạnh nhẹ hơn hoặc bằng \(w\) khác để nối qua chỗ đó. Một MST phải chọn cạnh này; thay bằng cạnh nặng hơn sẽ mất tối ưu.

Do đó:

\[
e\text{ là cầu của }H_w
\quad\Longrightarrow\quad
e\text{ là }\mathrm{ALL}.
\]

Đây là cầu **sau khi co cạnh nhẹ hơn**, không phải cầu của đồ thị gốc.

### 4.5. Cạnh tạm không phải cầu là `SOME`

Mỗi cạnh không khuyên trong một thành phần liên thông có thể được đưa vào một cây khung của thành phần đó: chọn cạnh ấy trước rồi mở rộng một rừng tới khi nối đủ.

Nếu cạnh không phải cầu, cũng tồn tại một cây của thành phần không dùng nó.

Vì mọi cạnh nhóm có cùng trọng số, hai lựa chọn đều có thể là phần chọn tại mức \(w\) của một quá trình Kruskal tối ưu. Sau nhóm, DSU tạo ra cùng các thành phần bất kể chọn cây nào trong \(H_w\), nên các nhóm nặng hơn vẫn được hoàn thành tối ưu.

Vì vậy, một cạnh tạm không phải cầu:

- Có trong ít nhất một MST.
- Vắng trong ít nhất một MST.

Nó là `SOME`.

### 4.6. Chỉ union sau khi phân loại xong cả nhóm

Thứ tự một nhóm:

1. Lấy các gốc DSU theo cạnh nhẹ hơn.
2. Gán `NONE` cho cạnh nội bộ DSU.
3. Dựng \(H_w\) từ các cạnh còn lại.
4. Tìm cầu và phân biệt `ALL`, `SOME`.
5. Union mọi cạnh của nhóm \(w\) để chuẩn bị nhóm sau.

Union ở bước cuối là để ghi khả năng liên thông bằng cạnh không quá \(w\). DSU không cần ghi lại đúng một MST cụ thể trong bài phân loại.

Nếu union lần lượt rồi phân loại từng cạnh cùng trọng số, tam giác ba cạnh bằng nhau có thể bị đánh dấu sai: hai cạnh đầu được xem như phải chọn, cạnh cuối bị xem như không thể chọn. Thực tế cả ba đều là `SOME`.

## 5. Tìm cầu trong đa đồ thị tạm

### 5.1. Điều kiện low-link

Trong DFS vô hướng, đặt:

- `tin[u]`: thời điểm phát hiện đỉnh \(u\).
- `low[u]`: thời điểm nhỏ nhất mà cây con của \(u\) có thể liên hệ tới bằng cạnh cây và một cạnh quay phù hợp.

Với cạnh cây DFS từ cha \(p\) tới con \(u\):

\[
\operatorname{low}[u]>\operatorname{tin}[p]
\]

khi và chỉ khi cạnh đó là cầu.

Nếu `low[u] <= tin[p]`, cây con của \(u\) có một đường quay lại phía cha mà không cần dùng cạnh cây vừa đi, nên bỏ cạnh cây không ngắt kết nối.

Phải truyền `low[u]` lên cha **sau khi con đã xét xong mọi cạnh**.

### 5.2. Bỏ đúng mã cạnh cha

Hai thành phần DSU có thể được nối bằng nhiều cạnh cùng trọng số. Trong đồ thị tạm, chúng thành các cạnh song song.

Nếu DFS đi từ \(a\) sang \(b\) bằng cạnh số \(0\):

- Bỏ bản ghi ngược của đúng cạnh \(0\).
- Cạnh song song số \(1\) về \(a\) phải được giữ để chứng minh cạnh \(0\) không phải cầu.

Không bỏ tất cả cạnh có đỉnh cuối bằng đỉnh cha.

Mỗi cạnh tạm cần một mã riêng. Hai bản ghi kề của cùng cạnh tạm dùng chung mã; các cạnh song song dùng mã khác nhau.

### 5.3. Tránh đệ quy sâu

Một nhóm trọng số có thể tạo một đường dài qua nhiều đỉnh tạm. Để không phụ thuộc giới hạn ngăn xếp lời gọi, chương trình dùng frame:

~~~cpp
struct Frame {
    int u;
    size_t next;
};
~~~

`next` là cạnh tiếp theo cần xét của \(u\). Khi hết cạnh, pop frame, kiểm tra cầu và truyền low-link lên cha.

Mỗi cạnh tạm được xét hai bản ghi, mỗi đỉnh tạm vào và ra frame một lần, nên phép tìm cầu là tuyến tính theo kích thước đồ thị tạm.

## 6. Chương trình C++17 phân loại từng cạnh

### 6.1. Đầu vào và đầu ra

Đầu vào:

~~~text
n m
u1 v1 w1
...
um vm wm
~~~

Quy ước:

- \(1\le n\le200\,000\).
- \(0\le m\le300\,000\).
- \(|w_i|\le10^9\).
- Đỉnh từ \(0\) đến \(n-1\).
- Mã cạnh từ \(0\) đến \(m-1\), theo thứ tự dòng.
- Đồ thị vô hướng; có thể có khuyên và cạnh song song.
- Đầu vào hợp lệ.

Nếu không có MST, in `NO MST`. Nếu có, in `MST EXISTS`, rồi \(m\) dòng nhãn `ALL`, `SOME` hoặc `NONE` theo mã cạnh gốc.

### 6.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <utility>
#include <vector>
using namespace std;

struct DSU {
    vector<int> parent;
    int components;

    explicit DSU(int n) : parent(n, -1), components(n) {}

    int find(int x) {
        int root = x;
        while (parent[root] >= 0) {
            root = parent[root];
        }

        while (x != root) {
            int next = parent[x];
            parent[x] = root;
            x = next;
        }
        return root;
    }

    bool unite(int a, int b) {
        a = find(a);
        b = find(b);
        if (a == b) {
            return false;
        }

        if (parent[a] > parent[b]) {
            swap(a, b);
        }
        parent[a] += parent[b];
        parent[b] = a;
        --components;
        return true;
    }
};

struct Edge {
    int u;
    int v;
    long long weight;
    int id;
};

vector<char> find_bridges(
    const vector<vector<pair<int, int>>>& adj, int edge_count) {

    int n = static_cast<int>(adj.size());
    vector<int> tin(n, -1), low(n, -1);
    vector<int> parent(n, -1), parentEdge(n, -1);
    vector<char> bridge(edge_count, false);

    struct Frame {
        int u;
        size_t next;
    };

    vector<Frame> st;
    st.reserve(n);
    int timer = 0;

    for (int start = 0; start < n; ++start) {
        if (tin[start] != -1) {
            continue;
        }

        tin[start] = low[start] = timer++;
        st.push_back({start, 0});

        while (!st.empty()) {
            int u = st.back().u;

            if (st.back().next < adj[u].size()) {
                auto [v, id] = adj[u][st.back().next];
                ++st.back().next;

                if (id == parentEdge[u]) {
                    continue;
                }

                if (tin[v] == -1) {
                    parent[v] = u;
                    parentEdge[v] = id;
                    tin[v] = low[v] = timer++;
                    st.push_back({v, 0});
                } else {
                    low[u] = min(low[u], tin[v]);
                }
                continue;
            }

            st.pop_back();
            int p = parent[u];

            if (p != -1) {
                if (low[u] > tin[p]) {
                    bridge[parentEdge[u]] = true;
                }
                low[p] = min(low[p], low[u]);
            }
        }
    }

    return bridge;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<Edge> edges(m);
    for (int id = 0; id < m; ++id) {
        cin >> edges[id].u >> edges[id].v >> edges[id].weight;
        edges[id].id = id;
    }

    sort(edges.begin(), edges.end(), [](const Edge& a, const Edge& b) {
        if (a.weight != b.weight) {
            return a.weight < b.weight;
        }
        return a.id < b.id;
    });

    DSU dsu(n);

    // 0 = NONE, 1 = SOME, 2 = ALL.
    vector<int> answer(m, 0);

    // Chỉ khởi tạo một lần cho tất cả các nhóm trọng số.
    vector<int> localIndex(n, -1);

    for (int left = 0; left < m; ) {
        int right = left;
        while (right < m && edges[right].weight == edges[left].weight) {
            ++right;
        }

        vector<vector<pair<int, int>>> temp;
        vector<int> touchedRoots;
        vector<int> originalId;

        auto get_local = [&](int root) {
            if (localIndex[root] == -1) {
                localIndex[root] = static_cast<int>(temp.size());
                temp.push_back({});
                touchedRoots.push_back(root);
            }
            return localIndex[root];
        };

        // Chưa union bất kỳ cạnh nào của nhóm hiện tại.
        for (int i = left; i < right; ++i) {
            const Edge& e = edges[i];
            int a = dsu.find(e.u);
            int b = dsu.find(e.v);

            if (a == b) {
                answer[e.id] = 0;
                continue;
            }

            int x = get_local(a);
            int y = get_local(b);
            int temporary_id = static_cast<int>(originalId.size());

            originalId.push_back(e.id);
            temp[x].push_back({y, temporary_id});
            temp[y].push_back({x, temporary_id});
            answer[e.id] = 1;
        }

        vector<char> bridge =
            find_bridges(temp, static_cast<int>(originalId.size()));

        for (int id = 0; id < static_cast<int>(originalId.size()); ++id) {
            if (bridge[id]) {
                answer[originalId[id]] = 2;
            }
        }

        // Chỉ xóa các ô thật sự đã dùng, không quét n ô mỗi nhóm.
        for (int root : touchedRoots) {
            localIndex[root] = -1;
        }

        // Sau khi phân loại xong cả nhóm mới hợp nhất.
        for (int i = left; i < right; ++i) {
            dsu.unite(edges[i].u, edges[i].v);
        }

        left = right;
    }

    if (dsu.components != 1) {
        cout << "NO MST\n";
        return 0;
    }

    cout << "MST EXISTS\n";
    const char* label[3] = {"NONE", "SOME", "ALL"};
    for (int id = 0; id < m; ++id) {
        cout << label[answer[id]] << '\n';
    }
    return 0;
}
~~~

### 6.3. Vì sao chỉ đặt lại các gốc đã dùng?

Nếu có nhiều nhóm trọng số, khởi tạo một mảng kích thước \(n\) cho từng nhóm có thể tạo chi phí \(O(nm)\) dù mọi đồ thị tạm rất nhỏ.

Chương trình:

- Khởi tạo `localIndex` một lần.
- Chỉ cấp chỉ số tạm cho các gốc thật sự xuất hiện ở nhóm hiện tại.
- Ghi các gốc đó vào `touchedRoots`.
- Đặt lại đúng những ô vừa dùng.

Mỗi cạnh ứng viên chỉ tạo tối đa hai lần chạm gốc. Tổng kích thước các đồ thị tạm theo mọi nhóm là \(O(m)\).

Các mảng `tin`, `low` và stack trong `find_bridges` được cấp theo số đỉnh **tạm của nhóm**, không theo toàn bộ \(n\).

### 6.4. Ví dụ có đủ ba nhãn

~~~text
4 5
0 1 1
1 2 1
0 2 1
2 3 2
0 3 5
~~~

Đầu ra:

~~~text
MST EXISTS
SOME
SOME
SOME
ALL
NONE
~~~

Ba cạnh trọng số \(1\) tạo tam giác tạm, không cạnh nào là cầu. Cạnh \(2-3\) trọng số \(2\) là cách nhẹ nhất bắt buộc để đưa đỉnh \(3\) vào cây.

Khi xét cạnh \(0-3\) trọng số \(5\), hai đầu đã được nối bằng cạnh nhẹ hơn nên nó là `NONE`.

### 6.5. Cạnh song song có thể xuất hiện sau phép co

Đồ thị gốc:

~~~text
0 -- 1, trọng số 1
0 -- 2, trọng số 2
1 -- 2, trọng số 2
~~~

Nhóm trọng số \(1\) hợp nhất \(0,1\). Đến nhóm trọng số \(2\), hai cạnh còn lại trở thành hai cạnh song song giữa:

~~~text
thành phần {0,1} và đỉnh {2}
~~~

Cả hai là `SOME`. Nếu phép tìm cầu bỏ theo đỉnh cha thay vì mã cạnh cha, nó có thể đánh dấu sai một cạnh là `ALL`.

### 6.6. Độ phức tạp

- Sắp xếp: \(O(m\log(m+1))\).
- Các phép DSU: \(O(m\alpha(n))\), với \(\alpha\) là hàm ngược Ackermann.
- Tổng xây các đồ thị tạm: \(O(m)\).
- Tổng tìm cầu trên mọi nhóm: \(O(m)\).
- Khởi tạo mảng và kiểm tra: \(O(n+m)\).

Một cách viết cận đầy đủ:

\[
O\bigl(n+m\log(m+1)+m\alpha(n)\bigr)
\]

thời gian, \(O(n+m)\) bộ nhớ.

Thuật toán phân loại không cần cộng tổng trọng số. Vì vậy, nó vẫn phải lưu trọng số đủ rộng để sắp xếp đúng, nhưng không có phép tổng MST có thể tràn trong chương trình này.

Nếu đồ thị không liên thông, cách xử lý theo nhóm vẫn có ý nghĩa cho rừng khung nhỏ nhất. Chương trình đã chọn hợp đồng bài toán là MST toàn đồ thị nên báo `NO MST` thay vì in nhãn theo một khái niệm chưa được đề yêu cầu.

## 7. Cây khung thay thế: phải nói rõ “khác” theo nghĩa nào

Chọn một MST cụ thể \(T\), tổng trọng số \(W\).

Một cây khung khác \(T'\ne T\) nghĩa là tập **mã cạnh** khác nhau. Đổi thứ tự in cạnh hoặc đổi gốc biểu diễn cùng một cây không tạo một cây thay thế.

Có hai câu hỏi thường bị gọi chung là “cây khung thứ hai”.

### 7.1. Cây khác rẻ nhất, cho phép bằng tổng

Tìm:

\[
W_{\text{other}}
=
\min_{T'\ne T}w(T').
\]

Có thể:

\[
W_{\text{other}}=W.
\]

Khi ấy tồn tại MST khác với cây đại diện \(T\).

Nếu đồ thị chỉ có một cây khung, giá trị này không tồn tại. Ví dụ đồ thị gốc đã là một cây và không có cạnh song song thay thế.

### 7.2. Tổng nhỏ nhất lớn hơn \(W\) nghiêm ngặt

Tìm:

\[
W_{\text{strict}}
=
\min_{\substack{T'\text{ là cây khung}\\w(T')>W}}w(T').
\]

Câu hỏi này bỏ qua toàn bộ MST khác có cùng tổng.

Giá trị có thể không tồn tại dù có rất nhiều MST. Ví dụ một tam giác với ba cạnh trọng số \(1\): mọi cây khung đều có tổng \(2\), không có cây nào tổng lớn hơn.

Khi đề nói “second best”, phải đọc định nghĩa cụ thể. Không tự suy ra nó có nghĩa “lớn hơn nghiêm ngặt” hoặc “khác tập cạnh nhưng có thể bằng”.

## 8. Thêm một cạnh ngoài cây, bỏ một cạnh trên đường

### 8.1. Một cạnh mới tạo đúng một chu trình

Với cạnh ngoài cây:

\[
e=(u,v,w),\qquad u\ne v,
\]

trong cây \(T\) có một đường duy nhất \(P_T(u,v)\). Thêm \(e\) tạo chu trình gồm đường đó và cạnh mới.

Bỏ một cạnh \(f\) trên \(P_T(u,v)\), ta được cây khác:

\[
T'=T+e-f.
\]

Tổng mới:

\[
w(T')=W+w(e)-w(f).
\]

Muốn cây thay thế rẻ nhất với cạnh thêm \(e\), bỏ cạnh nặng nhất trên đường:

\[
M(u,v)=\max_{f\in P_T(u,v)}w(f).
\]

Ứng viên:

\[
W+w(e)-M(u,v).
\]

Khuyên không được xét vì thêm một khuyên không tạo cách nối mới và không thể nằm trong cây.

### 8.2. Tính chất kiểm tra MST đã chọn

Vì \(T\) là MST, với mọi cạnh ngoài cây không phải khuyên:

\[
w(e)\ge M(u,v).
\]

Nếu có \(w(e)<M(u,v)\), thay cạnh đạt max bằng \(e\) sẽ làm tổng nhỏ hơn \(W\), mâu thuẫn với tối ưu.

Do đó, các độ tăng:

\[
w(e)-M(u,v)
\]

đều không âm.

Nếu bằng \(0\), phép đổi tạo một MST khác. Nếu dương, nó tạo một cây nặng hơn.

### 8.3. Vì sao xét thay một cạnh là đủ cho cây khác rẻ nhất?

Tính chất trao đổi của cây khung bảo đảm rằng, khi so một cây \(T\) với một cây khác \(T'\), có thể ghép các cạnh thêm và cạnh bỏ sao cho mỗi cặp tương ứng một phép đổi hợp lệ từ \(T\).

Với \(T\) là MST, mỗi phép đổi hợp lệ đều có độ tăng không âm. Tổng các độ tăng của một cách ghép bằng:

\[
w(T')-W.
\]

Vì vậy:

- Nếu có một cây khác cùng tổng, có một phép đổi một cạnh với độ tăng \(0\).
- Nếu cây khác rẻ nhất có độ tăng dương, ít nhất một phép đổi hợp lệ có độ tăng không lớn hơn mức đó.
- Một ứng viên đổi một cạnh bản thân đã là một cây khác.

Lấy min trên mọi cạnh ngoài cây và bỏ cạnh max trên đường cho đúng \(W_{\text{other}}\).

Không cần liệt kê toàn bộ MST hoặc mọi tổ hợp cạnh khác nhau.

### 8.4. Dùng để kiểm tra MST có duy nhất không

Nếu tồn tại cạnh ngoài cây thỏa:

\[
w(e)=M(u,v),
\]

có một MST khác.

Nếu mọi cạnh ngoài cây đều có:

\[
w(e)>M(u,v),
\]

và bỏ qua các khuyên, MST là duy nhất. Trường hợp không có cạnh ngoài cây cũng cho cây khung duy nhất.

Một cách nhìn tương đương qua phân loại:

- Có cạnh `SOME` khi và chỉ khi có nhiều MST.
- Nếu MST duy nhất, các cạnh được chọn là `ALL`, mọi cạnh khác là `NONE`.

Trọng số mọi cạnh khác nhau là điều kiện đủ cho MST duy nhất, nhưng không cần thiết. Một đồ thị đã là cây có thể có nhiều cạnh cùng trọng số mà vẫn chỉ có một cây khung.

## 9. Cây nặng hơn nghiêm ngặt: cần hai giá trị lớn nhất khác nhau

### 9.1. Bỏ qua ứng viên bằng \(W\) chưa đủ

Xét tam giác:

~~~text
0 -- 1, trọng số 1
1 -- 2, trọng số 2
0 -- 2, trọng số 2
~~~

Chọn \(T\) gồm hai cạnh trọng số \(1,2\), tổng:

\[
W=3.
\]

Cạnh ngoài cây có trọng số \(2\). Đường trong cây có các trọng số \(1,2\).

- Bỏ cạnh max \(2\): cây khác tổng \(3\).
- Bỏ cạnh \(1\): cây tổng \(4\), là đáp án nghiêm ngặt.

Nếu chỉ lưu max \(2\), thấy ứng viên bằng \(3\) rồi bỏ qua, ta sẽ kết luận sai rằng không có cây nặng hơn.

### 9.2. Cạnh nên bỏ phải có trọng số lớn nhất nhỏ hơn cạnh thêm

Muốn tổng mới lớn hơn \(W\):

\[
w(e)-w(f)>0
\iff
w(f)<w(e).
\]

Với cạnh thêm \(e\), chọn cạnh trên đường có trọng số lớn nhất **nhỏ hơn** \(w(e)\).

Gọi:

- \(M_1\): giá trị trọng số lớn nhất trên đường.
- \(M_2\): giá trị lớn thứ hai **khác \(M_1\)**, nếu tồn tại.

Vì \(w(e)\ge M_1\):

| Trường hợp | Cạnh bỏ cho ứng viên nghiêm ngặt tốt nhất |
|---|---|
| \(w(e)>M_1\) | Bỏ một cạnh trọng số \(M_1\) |
| \(w(e)=M_1\), có \(M_2\) | Bỏ một cạnh trọng số \(M_2\) |
| \(w(e)=M_1\), không có \(M_2\) | Cạnh thêm này không tạo ứng viên nghiêm ngặt bằng một phép đổi |

Vì vậy, hai giá trị lớn nhất **phân biệt** là đủ. Không cần một danh sách mọi trọng số trên đường.

### 9.3. “Lớn thứ hai” khác “cạnh đứng thứ hai”

Đường có trọng số:

~~~text
2, 5, 5
~~~

Hai giá trị cần lưu là \(5\) và \(2\), không phải \(5\) và \(5\).

Nếu cạnh thêm có trọng số \(5\):

- Bỏ một cạnh \(5\) vẫn là hòa tổng.
- Bỏ cạnh \(2\) mới làm tổng tăng \(3\).

Đường chỉ có trọng số:

~~~text
5, 5, 5
~~~

chỉ có một giá trị phân biệt. Cạnh thêm trọng số \(5\) không cho độ tăng dương trên đường đó.

### 9.4. Vì sao phép đổi dương nhỏ nhất cho đáp án nghiêm ngặt?

Với một cây có tổng lớn hơn \(W\), tính chất trao đổi nêu trên cho các độ tăng không âm có tổng bằng chênh lệch trọng số. Vì tổng dương, có ít nhất một cặp đổi mang độ tăng dương không lớn hơn cả chênh lệch.

Do đó, cây nặng hơn rẻ nhất cũng có thể đạt bằng một phép đổi dương nhỏ nhất từ MST \(T\) đã chọn.

Với mỗi cạnh ngoài cây, quy tắc \(M_1,M_2\) tìm đúng phép bỏ tốt nhất để độ tăng dương. Lấy min các ứng viên đó cho \(W_{\text{strict}}\).

Nhận xét này quan trọng khi có nhiều MST: không cần lần lượt chuyển qua mọi MST hòa tổng rồi mới tìm cây nặng hơn.

## 10. Tiền xử lý đường trên cây bằng LCA và nhảy nhị phân

### 10.1. Dữ liệu cần trả cho một đường

Với mỗi cạnh ngoài cây \((u,v,w)\), cần:

- Max \(M_1\) trên đường \(u\leadsto v\) của cây.
- Max phân biệt thứ hai \(M_2\).

Có thể lưu trong mỗi đoạn nhảy lên tổ tiên hai giá trị đó.

Đặt:

\[
\operatorname{up}[j][v]
=
\text{tổ tiên cách }v\text{ đúng }2^j\text{ cạnh},
\]

và `best[j][v]` là hai trọng số lớn nhất phân biệt trên đoạn nhảy tương ứng.

Gộp hai đoạn bằng cách lấy hai giá trị lớn nhất phân biệt trong tối đa bốn ứng viên.

### 10.2. Trả lời truy vấn

1. Đưa hai đỉnh về cùng độ sâu, đồng thời gộp thông tin các đoạn đã nhảy.
2. Nếu hai đỉnh gặp nhau, kết thúc.
3. Nhảy cả hai lên từ mức lớn xuống nhỏ khi tổ tiên ở mức đó khác nhau.
4. Gộp hai cạnh cuối nối tới tổ tiên chung thấp nhất.

Chi phí mỗi truy vấn \(O(\log n)\). Tiền xử lý bảng \(O(n\log n)\).

Có thể dựng độ sâu và cha bằng BFS hoặc stack lặp để tránh đệ quy sâu trên một cây dạng đường.

### 10.3. Trọng số âm cần dấu “không có giá trị” đúng

Nếu đường có các trọng số \(-8,-3\), max là \(-3\), không phải \(0\).

Không khởi tạo max bằng \(0\) cho một bài cho phép trọng số âm. Dùng:

- Một cờ tồn tại cho từng vị trí.
- Hoặc sentinel âm nhỏ hơn mọi trọng số hợp lệ.

Chương trình tiếp theo dùng `NEG = -4 * 10^18` trong miền \(|w|\le10^9\). Nó không cộng hoặc trừ sentinel; chỉ dùng để nhận biết một giá trị thứ hai chưa tồn tại.

Đoạn đường rỗng tại gốc không chứa cạnh. Khi truy vấn cạnh ngoài cây không phải khuyên, đường giữa hai đầu luôn có ít nhất một cạnh, nên \(M_1\) tồn tại.

## 11. Chương trình C++17 tìm hai loại cây thay thế

### 11.1. Hợp đồng của chương trình

Đầu vào cùng dạng:

~~~text
n m
u1 v1 w1
...
um vm wm
~~~

Ràng buộc minh họa:

- \(1\le n\le100\,000\).
- \(0\le m\le200\,000\).
- \(|w_i|\le10^9\).
- Đỉnh từ \(0\) đến \(n-1\).
- Có thể có cạnh song song và khuyên.
- Đầu vào hợp lệ.

Chương trình tự chọn một MST bằng Kruskal. Nếu không có, in `NO MST`.

Nếu có, in:

~~~text
MST W
OTHER giá_trị_hoặc_NONE
STRICT giá_trị_hoặc_NONE
~~~

- `OTHER` là cây khác rẻ nhất so với MST đã chọn, cho phép hòa tổng.
- `STRICT` là tổng nhỏ nhất lớn hơn \(W\) nghiêm ngặt.
- `NONE` ở đầu ra này là ký hiệu không tồn tại loại cây tương ứng, khác với nhãn cạnh `NONE` ở chương trình phân loại.

Hai đoạn chương trình hoàn chỉnh trong bài là hai cách sử dụng độc lập; không ghép nguyên hai hàm `main` vào cùng một tệp nguồn.

### 11.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <optional>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

struct DSU {
    vector<int> p;

    explicit DSU(int n) : p(n, -1) {}

    int find(int x) {
        int root = x;
        while (p[root] >= 0) {
            root = p[root];
        }
        while (x != root) {
            int next = p[x];
            p[x] = root;
            x = next;
        }
        return root;
    }

    bool unite(int a, int b) {
        a = find(a);
        b = find(b);
        if (a == b) {
            return false;
        }
        if (p[a] > p[b]) {
            swap(a, b);
        }
        p[a] += p[b];
        p[b] = a;
        return true;
    }
};

struct Edge {
    int u;
    int v;
    long long weight;
    bool inTree = false;
};

const long long NEG = -4'000'000'000'000'000'000LL;

struct TopTwo {
    long long first = NEG;
    long long second = NEG;
};

void insert_value(TopTwo& a, long long x) {
    if (x == NEG || x == a.first || x == a.second) {
        return;
    }

    if (x > a.first) {
        a.second = a.first;
        a.first = x;
    } else if (x > a.second) {
        a.second = x;
    }
}

TopTwo combine(TopTwo a, const TopTwo& b) {
    insert_value(a, b.first);
    insert_value(a, b.second);
    return a;
}

class TreePathMaximums {
private:
    int LOG;
    vector<int> depth;
    vector<vector<int>> up;
    vector<vector<TopTwo>> best;

public:
    explicit TreePathMaximums(
        const vector<vector<pair<int, long long>>>& tree) {

        int n = static_cast<int>(tree.size());
        LOG = 1;
        while ((1LL << LOG) <= n) {
            ++LOG;
        }

        depth.assign(n, -1);
        up.assign(LOG, vector<int>(n, 0));
        best.assign(LOG, vector<TopTwo>(n));

        queue<int> q;
        depth[0] = 0;
        up[0][0] = 0;
        q.push(0);

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            for (auto [v, w] : tree[u]) {
                if (depth[v] != -1) {
                    continue;
                }
                depth[v] = depth[u] + 1;
                up[0][v] = u;
                best[0][v].first = w;
                q.push(v);
            }
        }

        for (int j = 1; j < LOG; ++j) {
            for (int v = 0; v < n; ++v) {
                int mid = up[j - 1][v];
                up[j][v] = up[j - 1][mid];
                best[j][v] =
                    combine(best[j - 1][v], best[j - 1][mid]);
            }
        }
    }

    TopTwo query(int a, int b) const {
        TopTwo answer;

        if (depth[a] < depth[b]) {
            swap(a, b);
        }

        int difference = depth[a] - depth[b];
        for (int j = 0; j < LOG; ++j) {
            if ((difference >> j) & 1) {
                answer = combine(answer, best[j][a]);
                a = up[j][a];
            }
        }

        if (a == b) {
            return answer;
        }

        for (int j = LOG - 1; j >= 0; --j) {
            if (up[j][a] != up[j][b]) {
                answer = combine(answer, best[j][a]);
                answer = combine(answer, best[j][b]);
                a = up[j][a];
                b = up[j][b];
            }
        }

        answer = combine(answer, best[0][a]);
        answer = combine(answer, best[0][b]);
        return answer;
    }
};

void update_min(optional<long long>& answer, long long candidate) {
    if (!answer.has_value() || candidate < *answer) {
        answer = candidate;
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<Edge> edges(m);
    for (int id = 0; id < m; ++id) {
        cin >> edges[id].u >> edges[id].v >> edges[id].weight;
    }

    vector<int> order(m);
    iota(order.begin(), order.end(), 0);
    sort(order.begin(), order.end(), [&](int a, int b) {
        if (edges[a].weight != edges[b].weight) {
            return edges[a].weight < edges[b].weight;
        }
        return a < b;
    });

    DSU dsu(n);
    vector<vector<pair<int, long long>>> tree(n);
    long long mst_weight = 0;
    int selected = 0;

    for (int id : order) {
        Edge& e = edges[id];
        if (dsu.unite(e.u, e.v)) {
            e.inTree = true;
            mst_weight += e.weight;
            ++selected;
            tree[e.u].push_back({e.v, e.weight});
            tree[e.v].push_back({e.u, e.weight});
        }
    }

    if (selected != n - 1) {
        cout << "NO MST\n";
        return 0;
    }

    TreePathMaximums path(tree);
    optional<long long> other;
    optional<long long> strict;

    for (const Edge& e : edges) {
        if (e.inTree || e.u == e.v) {
            continue;
        }

        TopTwo maximums = path.query(e.u, e.v);
        long long candidate =
            mst_weight + e.weight - maximums.first;
        update_min(other, candidate);

        if (e.weight > maximums.first) {
            update_min(strict, candidate);
        } else if (e.weight == maximums.first &&
                   maximums.second != NEG) {
            long long positive_candidate =
                mst_weight + e.weight - maximums.second;
            update_min(strict, positive_candidate);
        }
    }

    cout << "MST " << mst_weight << '\n';

    cout << "OTHER ";
    if (other.has_value()) {
        cout << *other << '\n';
    } else {
        cout << "NONE\n";
    }

    cout << "STRICT ";
    if (strict.has_value()) {
        cout << *strict << '\n';
    } else {
        cout << "NONE\n";
    }

    return 0;
}
~~~

### 11.3. Tại sao dùng `optional` cho đáp án?

Tổng cây có thể âm, bằng \(0\) hoặc dương. Dùng \(-1\) làm giá trị “chưa có cây” sẽ xung đột với một tổng hợp lệ.

`optional<long long>` tách:

- Chưa có ứng viên.
- Có một ứng viên với giá trị số cụ thể.

Sentinel `NEG` chỉ dùng trong cấu trúc max trên đường và luôn nằm ngoài miền trọng số thật. Chương trình không trừ `NEG` để tính tổng ứng viên.

### 11.4. Ví dụ cần hai max phân biệt

~~~text
3 3
0 1 1
1 2 2
0 2 2
~~~

Đầu ra:

~~~text
MST 3
OTHER 3
STRICT 4
~~~

Cây MST đại diện chọn hai cạnh đầu. Cạnh ngoài cây trọng số \(2\):

- Thay cạnh \(2\): được cây khác tổng \(3\).
- Thay cạnh \(1\): được cây tổng \(4\).

### 11.5. Ví dụ có nhiều MST nhưng không có cây nặng hơn

~~~text
3 3
0 1 1
1 2 1
0 2 1
~~~

Đầu ra:

~~~text
MST 2
OTHER 2
STRICT NONE
~~~

Mọi cây khung đều có hai cạnh trọng số \(1\), nên không tồn tại tổng lớn hơn \(2\).

### 11.6. Trọng số âm vẫn được xử lý

~~~text
3 3
0 1 -5
1 2 -3
0 2 -3
~~~

Đầu ra:

~~~text
MST -8
OTHER -8
STRICT -6
~~~

Hai giá trị trên đường là \(-3,-5\). Nếu max khởi tạo bằng \(0\), các ứng viên có thể sai ngay ở ví dụ này.

### 11.7. Muốn in cây thay thế thì lưu gì thêm?

Chương trình chỉ in tổng. Muốn in tập cạnh, khi cập nhật ứng viên cần biết:

- Mã cạnh ngoài cây được thêm.
- Một mã cạnh trên đường có trọng số \(M_1\) hoặc \(M_2\) được bỏ.

Có thể thay mỗi giá trị trong `TopTwo` bằng cặp:

~~~text
(trọng số, một mã cạnh đạt trọng số đó)
~~~

Khi gộp vẫn chỉ giữ hai **trọng số phân biệt**, kèm một đại diện cho mỗi trọng số.

Sau đó, lấy tập cạnh MST ban đầu, bỏ đúng mã đã ghi và thêm đúng mã mới. Không chọn một cạnh chỉ vì nó có cùng trọng số nhưng nằm ngoài đường tạo chu trình: phép đổi ấy chưa chắc tạo cây.

Đối với cạnh song song, mã cạnh đặc biệt quan trọng. Hai cạnh có thể có cùng đầu mút và trọng số nhưng vẫn tạo hai cây khác nhau theo tập cạnh.

### 11.8. Độ phức tạp và số học

- Sắp xếp cạnh cho Kruskal: \(O(m\log(m+1))\).
- DSU: \(O(m\alpha(n))\).
- Dựng bảng tổ tiên và hai max: \(O(n\log n)\).
- Mỗi cạnh ngoài cây truy vấn một lần: \(O(m\log n)\).

Tổng:

\[
O\bigl(
m\log(m+1)+(n+m)\log n+m\alpha(n)
\bigr)
\]

thời gian, với cách hiểu phần bảng có ít nhất một mức khi \(n=1\).

Bộ nhớ:

\[
O(m+n\log n).
\]

Hai giá trị `long long` trên mỗi ô bảng max làm phần này lớn hơn bảng chỉ lưu một số nguyên. Với \(n=100\,000\), có \(17\) mức theo cách chọn `LOG`, tức \(1\,700\,000\) ô; hai trường 8 byte có khoảng \(27{,}2\) MB dữ liệu thô, chưa kể bảng `up`, danh sách cạnh và các vector.

Tổng MST có độ lớn không vượt:

\[
(n-1)10^9<10^{14}.
\]

Ứng viên chỉ cộng và trừ thêm trọng số cạnh trong miền \(\pm10^9\), nên `long long` đủ theo ràng buộc minh họa. Không dùng `int` cho tổng dù từng trọng số vừa số nguyên 32 bit.

## 12. Nhìn phân loại cạnh từ một MST đã biết

Cách xử lý nhóm trọng số phân loại tất cả cạnh hiệu quả. Sau khi có một MST \(T\), ta cũng có thể hiểu các nhãn qua phép đổi cạnh.

### 12.1. Cạnh ngoài cây không bao giờ là `ALL`

Một cạnh ngoài \(T\) đã vắng trong một MST cụ thể, nên không thể xuất hiện trong mọi MST.

Với cạnh ngoài cây \(e=(u,v,w)\), không phải khuyên:

- Nếu \(w=M(u,v)\), đổi cạnh max trên đường cho một MST chứa \(e\), nên \(e\) là `SOME`.
- Nếu \(w>M(u,v)\), cạnh \(e\) không thuộc bất kỳ MST nào, nên là `NONE`.

Trường hợp thứ hai cũng có thể nhìn qua chu trình gồm \(e\) và đường cây: \(e\) là cạnh nặng nhất nghiêm ngặt của chu trình, nên không thể thuộc MST.

Vì vậy, truy vấn max trên đường đủ để phân loại các cạnh **ngoài một MST đã chọn**. Nó chưa tự phân loại mọi cạnh nằm trong cây.

### 12.2. Cạnh trong cây: xem lát cắt khi bỏ nó

Bỏ một cạnh cây \(f\), cây tách thành hai phần \(A,B\).

Mọi cây khung không dùng \(f\) phải có ít nhất một cạnh khác nối \(A\) với \(B\). Gọi:

\[
R(f)=
\min\{w(e):e\notin T,\ e\text{ nối }A\text{ với }B\}.
\]

Nếu không có cạnh như vậy, đặt \(R(f)=+\infty\).

Do \(T\) tối ưu:

\[
R(f)\ge w(f).
\]

Các trường hợp:

- \(R(f)=w(f)\): thay \(f\) bằng một cạnh cùng trọng số, tạo MST khác không dùng \(f\). Vì \(T\) đã dùng \(f\), nhãn là `SOME`.
- \(R(f)>w(f)\): \(f\) là cạnh nhẹ nhất duy nhất qua lát cắt này, nên thuộc mọi MST, nhãn `ALL`.
- \(R(f)=+\infty\): không có cách nối hai phần nếu bỏ \(f\), nên \(f\) cũng là `ALL`.

Một cạnh trong MST không thể là `NONE` theo định nghĩa.

### 12.3. Từ cạnh ngoài cây tới các cạnh nó có thể thay

Một cạnh ngoài cây \(e=(u,v,w)\) đi qua lát cắt cơ bản của cạnh cây \(f\) khi và chỉ khi \(f\) nằm trên đường \(P_T(u,v)\).

Vì vậy, để tìm các giá trị \(R(f)\), mỗi cạnh ngoài cây đưa trọng số của nó làm ứng viên lên **mọi cạnh trên đường** \(u\leadsto v\).

Làm trực tiếp bằng cách đi qua từng cạnh đường có thể tốn \(O(mn)\) trên cây dài. Các bài cần xử lý dạng cập nhật đường này ở quy mô lớn có thể dùng thêm cấu trúc trên cây.

Đối với bài phân loại cạnh đơn thuần, phương án Kruskal theo nhóm và tìm cầu tránh phải xây một cơ chế cập nhật đường phức tạp.

### 12.4. Cạnh bị buộc chọn bởi đề khác cạnh vốn bắt buộc trong MST

Có thể đề yêu cầu thêm “cạnh số \(e\) phải được chọn”, dù trong bài gốc \(e\) là `NONE`.

Khi ấy đang xét một bài tối ưu có ràng buộc mới. Cây tốt nhất chứa \(e\) có thể nặng hơn MST gốc. Không gọi \(e\) là cạnh `ALL` của bài gốc chỉ vì đề vừa ép nó.

Tương tự, nếu đề cấm một cạnh `ALL`, không phải luôn không còn cây khung: có thể còn cây nhưng tổng tối ưu tăng.

Phân biệt:

- Tính chất của cạnh trong tập mọi MST của đồ thị gốc.
- Điều kiện bắt buộc hoặc cấm do một truy vấn mới đặt ra.

## 13. Những lỗi thường gặp

### 13.1. Union trước khi xét hết nhóm bằng trọng số

Đây là lỗi chính của bài phân loại.

DSU ở đầu nhóm \(w\) phải chứa đúng quan hệ liên thông bằng cạnh nhỏ hơn \(w\). Nếu union một cạnh \(w\) rồi dùng DSU mới để xét cạnh \(w\) khác, chương trình đã biến một lựa chọn hòa trọng số thành đường “nhẹ hơn” giả.

Tam giác bằng trọng số là ca phản ví dụ tối thiểu.

### 13.2. Tìm cầu trên đồ thị gốc

Cầu gốc luôn bắt buộc, nhưng không phải mọi cạnh bắt buộc đều là cầu gốc.

Cần co các thành phần của cạnh nhẹ hơn rồi tìm cầu riêng ở mỗi nhóm. Tam giác trọng số \(1,2,10\) minh họa hai cạnh `ALL` dù đồ thị gốc không có cầu.

### 13.3. Gộp cạnh song song của đồ thị tạm thành một cạnh

Hai cạnh song song đều có thể là lựa chọn thay thế cho nhau. Gộp chúng thành một cạnh làm cạnh đó trông như cầu và tạo nhãn `ALL` sai.

Mỗi cạnh tạm giữ mã riêng, dù cùng hai gốc DSU.

### 13.4. Bỏ theo đỉnh cha khi tìm cầu

Hai bản ghi của cùng một cạnh dùng chung mã. Chỉ bỏ mã cạnh đã đưa DFS từ cha xuống con.

Một cạnh khác về cùng đỉnh cha phải được xét. Nó có thể hạ low-link và chứng minh không có cầu.

### 13.5. Khởi tạo lại mảng toàn cục mỗi nhóm

Nếu có gần \(m\) trọng số khác nhau, cấp hoặc xóa \(n\) ô cho mỗi nhóm làm mất cận tuyến tính của phần tìm cầu.

Dùng các đỉnh cục bộ của nhóm và danh sách gốc đã chạm để đặt lại ánh xạ. Luôn tính cả công việc khởi tạo khi phân tích độ phức tạp.

### 13.6. Dùng cùng một khái niệm cho hai loại “thứ hai”

Nếu đề chỉ cần cây khác, một ứng viên tổng bằng \(W\) là hợp lệ.

Nếu đề cần tổng lớn hơn nghiêm ngặt, ứng viên đó chưa đủ. Nhưng chỉ bỏ qua nó mà không xét giá trị max phân biệt thứ hai cũng có thể sai.

Định nghĩa đầu ra trước khi chọn thông tin cần lưu trên đường.

### 13.7. Lưu hai cạnh nặng nhất thay vì hai trọng số phân biệt

Với đường \(2,5,5\), giữ \(5,5\) không giúp tìm phép bỏ nhỏ hơn \(5\).

Hàm gộp phải bỏ các giá trị trùng. Nếu cần mã cạnh, giữ một đại diện cho mỗi trọng số khác nhau, không giữ hai đại diện cùng trọng số làm đầy hai ô.

### 13.8. Khởi tạo max bằng \(0\)

Đường có toàn trọng số âm vẫn có max âm. Giá trị \(0\) giả làm cạnh lớn hơn mọi cạnh thật và phá công thức đổi.

Dùng sentinel ngoài miền trọng số hoặc một cờ tồn tại. Trước phép trừ tính ứng viên, bảo đảm giá trị max thật sự tồn tại.

### 13.9. Xét khuyên làm cạnh ngoài cây thay thế

Khuyên không nối hai đỉnh khác nhau. Đường cây từ \(u\) tới chính \(u\) rỗng, không có cạnh để bỏ tạo một cây mới theo công thức đang dùng.

Bỏ khuyên khỏi vòng xét thay thế. Nó vẫn là `NONE` trong bài phân loại.

### 13.10. Tính max trên một đường của đồ thị gốc

Phép thêm-bỏ dựa vào chu trình tạo khi thêm cạnh vào **MST cụ thể \(T\)**. Đường cần truy vấn là đường duy nhất trong cây đó.

Dùng một đường đi tùy ý của đồ thị gốc không bảo đảm bỏ cạnh tìm được sẽ tạo cây hoặc có tổng tính đúng.

### 13.11. Đánh dấu cạnh cây bằng hai đầu mút

Trong đa đồ thị, có thể một cạnh \(u-v\) thuộc MST, cạnh khác cùng \(u-v\) không thuộc.

Dùng một cờ theo mã cạnh gốc. Nếu đánh dấu mọi cạnh có cùng hai đầu là “trong cây”, chương trình có thể bỏ sót cây thay thế chỉ khác cạnh song song.

### 13.12. Chạy truy vấn cây trước khi kiểm tra liên thông

Nếu Kruskal không chọn đủ \(n-1\) cạnh, cấu trúc thu được là rừng. Bảng dựng từ gốc \(0\) có thể để một số đỉnh chưa có độ sâu hợp lệ.

Với hợp đồng MST toàn đồ thị, báo không có MST trước khi dựng LCA hoặc xét cây thay thế.

### 13.13. Dùng tổng \(-1\) làm dấu không có đáp án

MST và cây thay thế có thể có tổng \(-1\) khi có cạnh âm. Dùng cờ, `optional` hoặc cấu trúc kết quả tách biệt.

Một số sentinel trong các ví dụ chỉ hợp lệ vì nằm ngoài miền giá trị thật và không tham gia phép tính như trọng số.

## 14. Bộ kiểm thử có chủ đích

### 14.1. Tam giác hòa trọng số

~~~text
3 3
0 1 1
1 2 1
0 2 1
~~~

Phân loại: cả ba là `SOME`.

Kết quả thay thế:

~~~text
MST 2
OTHER 2
STRICT NONE
~~~

Ca này kiểm tra nhóm bằng trọng số, tính không duy nhất và sự khác nhau giữa hai yêu cầu thay thế.

### 14.2. Tam giác có MST duy nhất

~~~text
3 3
0 1 1
1 2 2
0 2 10
~~~

Phân loại:

~~~text
ALL
ALL
NONE
~~~

MST tổng \(3\). Cây khác rẻ nhất chọn trọng số \(1,10\), tổng \(11\). Cây còn lại tổng \(12\).

Vì MST duy nhất:

~~~text
MST 3
OTHER 11
STRICT 11
~~~

### 14.3. Hòa max nhưng vẫn có cây nặng hơn

~~~text
3 3
0 1 1
1 2 2
0 2 2
~~~

Phân loại:

~~~text
ALL
SOME
SOME
~~~

Kết quả:

~~~text
MST 3
OTHER 3
STRICT 4
~~~

Ca này bắt lỗi chỉ giữ một max hoặc chỉ bỏ các ứng viên bằng \(W\).

### 14.4. Cạnh song song bằng trọng số

~~~text
2 2
0 1 5
0 1 5
~~~

Hai cạnh đều `SOME`.

~~~text
MST 5
OTHER 5
STRICT NONE
~~~

Hai cây chỉ khác mã cạnh. Nếu chương trình đánh dấu theo cặp đầu mút, nó có thể kết luận sai là không có cây khác.

### 14.5. Cạnh song song khác trọng số và khuyên

~~~text
2 3
0 1 3
0 1 8
0 0 -100
~~~

Phân loại:

~~~text
ALL
NONE
NONE
~~~

Kết quả:

~~~text
MST 3
OTHER 8
STRICT 8
~~~

Khuyên âm không tạo cây rẻ hơn. Chọn mọi cạnh âm không phải một quy tắc của bài cây khung.

### 14.6. Đồ thị đã là cây

~~~text
4 3
0 1 -2
1 2 4
1 3 1
~~~

Mọi cạnh là `ALL`, tổng MST bằng \(3\).

Không có cạnh khác nối các đỉnh, nên:

~~~text
MST 3
OTHER NONE
STRICT NONE
~~~

Có thể có MST duy nhất mà vẫn không có cây thay thế nào, khác với trường hợp MST duy nhất nhưng có cây nặng hơn.

### 14.7. Một đỉnh

Với `n=1, m=0`:

- Cây khung là tập cạnh rỗng.
- Tổng \(0\).
- Không có cây khác.
- Không có cây nặng hơn.

Nếu thêm các khuyên, tất cả đều `NONE` và các kết luận trên giữ nguyên.

Ca này kiểm tra bảng LCA có ít nhất một mức và việc không truy vấn max trên đường rỗng.

### 14.8. Không liên thông

~~~text
4 2
0 1 1
2 3 1
~~~

Hai chương trình đều phải báo `NO MST` theo hợp đồng đã đặt. Không lấy kết quả trên rừng rồi in nhãn hoặc tổng như thể có cây bao trùm toàn đồ thị.

Nếu đề yêu cầu rừng khung nhỏ nhất, phải đổi rõ định nghĩa câu hỏi và cách xử lý thành phần.

### 14.9. Cạnh song song chỉ xuất hiện sau phép co

~~~text
3 3
0 1 1
0 2 2
1 2 2
~~~

Phân loại:

~~~text
ALL
SOME
SOME
~~~

Đồ thị gốc không có cạnh song song, nhưng đồ thị tạm nhóm trọng số \(2\) có. Vì vậy, không được dựa vào giả thiết đồ thị gốc đơn để dùng phép tìm cầu bỏ theo đỉnh cha.

### 14.10. Toàn trọng số âm

Dùng tam giác \(-5,-3,-3\) ở mục 11.

- Cạnh \(-5\) là `ALL`.
- Hai cạnh \(-3\) là `SOME`.
- Tổng tốt nhất \(-8\), tổng nghiêm ngặt tiếp theo \(-6\).

Ca này kiểm tra max âm, kiểu tổng và trạng thái không tồn tại không bị mã hóa bằng một số âm hợp lệ.

### 14.11. Đường dài và nhiều trọng số khác nhau

Tạo một cây đường dài với \(n\) gần giới hạn, rồi thêm một số cạnh nối hai đầu xa nhau.

Ca này kiểm tra:

- DFS tìm cầu không dùng đệ quy sâu.
- Bảng tổ tiên nhảy được khoảng cách gần \(n-1\).
- Thời gian không bị tăng do quét đường từng cạnh cho mỗi truy vấn.
- Ánh xạ gốc tạm không bị đặt lại toàn bộ \(n\) ô cho mỗi nhóm nhỏ.

Đầu ra đúng có thể kiểm tra bằng bộ đối chiếu trên các phiên bản nhỏ hơn trước khi dùng ca lớn để đánh giá giới hạn.

## 15. Đối chiếu trên dữ liệu nhỏ

### 15.1. Liệt kê mọi cây khung khi số cạnh ít

Với đồ thị rất nhỏ, có thể liệt kê mọi tập \(n-1\) mã cạnh:

1. Dùng DSU kiểm tra tập đó không có chu trình.
2. Kiểm tra nó nối đủ \(n\) đỉnh.
3. Cộng tổng trọng số.
4. Giữ lại mọi tập là cây khung.

Khuyên bị loại vì hợp nhất một đỉnh với chính nó không tạo cạnh nối hợp lệ trong cây. Cạnh song song vẫn là hai mã khác nhau trong phép liệt kê.

Số tổ hợp:

\[
\binom m{n-1}
\]

tăng rất nhanh, nên cách này chỉ dùng làm bộ đối chiếu nhỏ, không phải lời giải dữ liệu lớn.

Nếu không có tập hợp lệ, đồ thị không có MST. Không tiếp tục lấy min của một danh sách rỗng như một đáp án số.

### 15.2. Suy ra nhãn từ tập mọi MST đã liệt kê

Gọi \(W\) là tổng nhỏ nhất trong các cây hợp lệ. Giữ tất cả cây có tổng bằng \(W\).

Với mỗi mã cạnh \(e\), đếm số MST chứa nó:

- Bằng \(0\): `NONE`.
- Bằng tổng số MST: `ALL`.
- Nằm giữa hai mức: `SOME`.

Cách này đối chiếu trực tiếp định nghĩa, độc lập với thuật toán nhóm trọng số và tìm cầu.

Nếu cần giảm chi phí của bộ đối chiếu, có thể dùng phép cấm và ép cạnh bằng Kruskal như mục 3. Dù dùng cách nào, phải phân biệt khuyên và giữ mã cạnh song song.

### 15.3. Suy ra hai đáp án thay thế

Giữ tập cạnh \(T\) mà chương trình chính đã chọn.

Từ danh sách mọi cây:

- `OTHER`: lấy min trong các tập cạnh khác \(T\).
- `STRICT`: lấy min trong các cây có tổng lớn hơn \(W\).

Không loại một cây khỏi `OTHER` chỉ vì tổng của nó bằng \(W\). Cũng không coi hai thứ tự liệt kê cùng một tập mã cạnh là hai cây khác nhau.

Bộ đối chiếu này bắt được lỗi max phân biệt thứ hai rất rõ: tam giác \(1,2,2\) có các tổng cây \(3,3,4\).

### 15.4. Các điều kiện nhất quán giữa hai phần

Nếu đồ thị liên thông:

- Mọi cạnh `ALL` phải nằm trong MST đại diện.
- Mọi cạnh `NONE` phải nằm ngoài MST đại diện.
- Cạnh `SOME` có thể nằm trong hoặc ngoài.
- Có nhãn `SOME` khi và chỉ khi tồn tại MST khác.
- Nếu `OTHER` tồn tại và bằng \(W\), phải có ít nhất một cạnh `SOME`.
- Nếu không có `SOME` và `OTHER` tồn tại, nó phải lớn hơn \(W\), đồng thời bằng `STRICT`.
- Mọi ứng viên từ phép đổi max phải không nhỏ hơn \(W\).
- Nếu tồn tại `STRICT`, giá trị đó phải lớn hơn \(W\) nghiêm ngặt.

Các điều kiện này không thay thế mọi kiểm tra, nhưng giúp xác định hai phần có mâu thuẫn với nhau hay không.

### 15.5. Đổi thứ tự cạnh và nhãn đỉnh

Hoán vị thứ tự dòng cạnh có thể đổi:

- Mã cạnh.
- MST đại diện do quy tắc hòa.
- Cặp cạnh được chọn làm minh chứng thay thế.

Nhưng sau khi theo dõi phép đổi mã:

- Nhãn của mỗi cạnh thực phải giữ nguyên.
- Tổng MST phải giữ nguyên.
- Tổng `STRICT` phải giữ nguyên.
- Giá trị `OTHER` cũng giữ nguyên: nếu có nhiều MST thì bằng \(W\); nếu có MST duy nhất thì MST đại diện không thay đổi về tập cạnh thực.

Đổi tên đỉnh nhất quán cũng không làm đổi các đại lượng này.

Đây là cách phát hiện một cài đặt vô tình dùng thứ tự đầu vào để quyết định tính bắt buộc trong nhóm bằng trọng số.

### 15.6. Không dùng bộ đối chiếu cùng mắc một lỗi mô hình

Nếu cả hai chương trình cùng:

- Bỏ cạnh song song.
- Dùng \(-1\) cho tổng không tồn tại dù có trọng số âm.
- Hiểu “thứ hai” theo cùng một nghĩa sai với đề.
- Biến đồ thị vô hướng thành chỉ một chiều.

thì chúng có thể đồng ý mà vẫn sai bài gốc.

Trước khi so, kiểm tra định nghĩa cây, tập mã cạnh và hợp đồng đầu ra của bộ đối chiếu. Vét cạn nhỏ có giá trị vì nó có thể được viết trực tiếp từ định nghĩa, không dùng lại cơ chế tìm cầu hoặc truy vấn max của lời giải chính.

## 16. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Một số cạnh bằng trọng số bị gắn `NONE` sai | Có union trước khi xét xong nhóm không? |
| Tam giác hòa bị gắn cạnh bắt buộc | Có phân loại theo một lần Kruskal, thay vì mọi MST không? |
| Cạnh song song bị gắn `ALL` | Có gộp cạnh tạm hoặc bỏ mọi cạnh về đỉnh cha không? |
| Cạnh nhẹ bắt buộc trong tam giác bị bỏ sót | Có chỉ tìm cầu ở đồ thị gốc không? |
| Đúng trên ít nhóm nhưng quá thời gian trên nhiều trọng số | Có xóa mảng kích thước \(n\) ở mọi nhóm không? |
| `OTHER` bằng \(W\) bị coi là sai | Đề yêu cầu khác cây hay tổng lớn hơn nghiêm ngặt? |
| `STRICT` không tồn tại giả ở tam giác \(1,2,2\) | Có giữ hai trọng số max phân biệt không? |
| Ứng viên nhỏ hơn \(W\) | Cây gốc có thật sự là MST, max đường có đúng, và số học có tràn không? |
| Sai toàn trọng số âm | Max có khởi tạo bằng \(0\), hoặc tổng âm bị dùng làm dấu thất bại không? |
| Bỏ sót cây khác chỉ đổi cạnh song song | Có đánh dấu cạnh cây theo đầu mút thay vì mã không? |
| Runtime Error trên đồ thị rời | Có dựng LCA trước khi kiểm tra chọn đủ \(n-1\) cạnh không? |
| Runtime Error trên đường sâu | Có DFS đệ quy hoặc giữ tham chiếu frame qua push làm hết hiệu lực không? |
| Tổng thay thế đúng nhưng cây in sai | Cạnh bỏ có đúng mã và có nằm trên đường tạo chu trình không? |
| Memory Limit Exceeded | Có tính hai trường 64 bit ở mọi ô bảng nhảy và bản sao danh sách cạnh không? |

Khi kết luận nhãn sai, kiểm tra DSU tại **đầu nhóm** và đồ thị tạm trước tiên. Khi tổng thay thế sai, kiểm tra MST đại diện và hai giá trị trên **đường cây** trước tiên.

Hai phần cùng dùng cây khung nhưng có bất biến khác nhau. Sửa một dấu so sánh ở LCA không giải được lỗi union sớm trong phân loại.

## 17. Bài tập tự luyện

### Bài 1 — Ba nhãn trong một đồ thị

Các cạnh theo mã:

~~~text
0: 0 -- 1, trọng số 1
1: 1 -- 2, trọng số 1
2: 0 -- 2, trọng số 1
3: 2 -- 3, trọng số 4
4: 0 -- 3, trọng số 9
~~~

1. Gán nhãn cho từng cạnh.
2. Tổng MST là bao nhiêu?
3. Cạnh mã \(3\) có là cầu của đồ thị gốc không?
4. Vì sao nó vẫn có thể là cạnh bắt buộc trong mọi MST?

### Bài 2 — Đồ thị tạm sau phép co

Có cạnh \(0-1\) trọng số \(1\), và hai cạnh \(0-2\), \(1-2\) cùng trọng số \(3\).

1. DSU trước nhóm trọng số \(3\) có những thành phần nào?
2. Đồ thị tạm có bao nhiêu đỉnh, bao nhiêu cạnh?
3. Hai cạnh trọng số \(3\) có phải cầu không?
4. Nhãn của cả ba cạnh là gì?

### Bài 3 — Hai max phân biệt

Đường trong một MST có các trọng số:

~~~text
2, 5, 5
~~~

Tổng MST là \(W\), cạnh ngoài cây nối hai đầu đường có trọng số \(5\).

1. \(M_1,M_2\) là gì?
2. Ứng viên `OTHER` theo cạnh này bằng bao nhiêu?
3. Ứng viên `STRICT` theo cạnh này bằng bao nhiêu?
4. Giữ hai giá trị \(5,5\) có đủ không?

### Bài 4 — Cây duy nhất hay MST duy nhất?

Xét hai đồ thị:

- A là một cây đường ba đỉnh, hai cạnh đều trọng số \(2\).
- B là tam giác có trọng số \(1,2,10\).

Với mỗi đồ thị:

1. MST có duy nhất không?
2. Có cây khung khác không?
3. Có cây tổng lớn hơn MST không?
4. Cạnh được chọn có nhất thiết có trọng số khác nhau không?

### Bài 5 — Cạnh cây và cạnh thay qua lát cắt

Một cạnh cây \(f\) trọng số \(7\). Sau khi bỏ nó, các cạnh ngoài cây qua lát cắt có trọng số:

1. Trường hợp A: \(7,9,12\).
2. Trường hợp B: \(8,9\).
3. Trường hợp C: không có cạnh nào.

Giả sử cây đang xét là MST. Gán nhãn cho \(f\) trong ba trường hợp và giải thích.

### Bài 6 — Âm và trạng thái không tồn tại

Tam giác có trọng số \(-5,-3,-3\).

1. Tổng MST?
2. Tổng cây khác rẻ nhất?
3. Tổng lớn hơn nghiêm ngặt nhỏ nhất?
4. Vì sao max khởi tạo \(0\) không phù hợp?
5. Vì sao dùng \(-1\) để đánh dấu không có tổng là một thiết kế dễ xung đột trong bài tổng quát?

### Bài 7 — Chi phí khởi tạo

Có \(n=200\,000\), \(m=300\,000\), hầu hết cạnh có trọng số khác nhau.

1. Nếu mỗi nhóm khởi tạo lại một mảng \(n\) phần tử, cận công việc có thể là bao nhiêu?
2. Vì sao tổng số đỉnh tạm theo mọi nhóm vẫn là \(O(m)\)?
3. Cách dùng `touchedRoots` tránh được phần công việc nào?

## 18. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Nhãn:

~~~text
SOME, SOME, SOME, ALL, NONE
~~~

MST chọn hai cạnh tam giác trọng số \(1\) và cạnh trọng số \(4\), tổng \(6\).

Cạnh mã \(3\) không là cầu của đồ thị gốc, vì vẫn có cạnh \(0-3\) trọng số \(9\). Tuy vậy, bỏ nó buộc phải dùng kết nối nặng hơn để đưa \(3\) vào cây, nên nó là `ALL`.

### Bài 2

Trước nhóm \(3\), DSU có:

~~~text
{0,1}, {2}
~~~

Đồ thị tạm có hai đỉnh và hai cạnh song song. Không cạnh nào là cầu.

Nhãn:

~~~text
ALL, SOME, SOME
~~~

Nếu chỉ bỏ một bản ghi cha theo đúng mã, cạnh song song còn lại chứng minh có đường thay.

### Bài 3

\[
M_1=5,\qquad M_2=2.
\]

Ứng viên khác cây:

\[
W+5-5=W.
\]

Ứng viên nghiêm ngặt:

\[
W+5-2=W+3.
\]

Hai giá trị \(5,5\) không cung cấp thông tin về cạnh nhẹ hơn cần bỏ để tổng tăng.

### Bài 4

A chỉ có một cây khung, nên MST duy nhất và không có cây thay thế. Hai cạnh được chọn vẫn cùng trọng số \(2\).

B có MST duy nhất tổng \(3\), nhưng còn hai cây khác tổng \(11\) và \(12\). Vì vậy `OTHER` và `STRICT` đều bằng \(11\).

“Có trọng số bằng nhau” không tự chứng minh nhiều MST; “MST duy nhất” cũng không có nghĩa đồ thị chỉ có một cây khung.

### Bài 5

- A: `SOME`, vì có cạnh khác trọng số \(7\) thay được \(f\) mà không đổi tổng.
- B: `ALL`, vì \(f\) là cạnh nhẹ nhất duy nhất qua lát cắt.
- C: `ALL`, vì không có cách nối hai phần nếu bỏ \(f\).

Nếu có một cạnh thay trọng số nhỏ hơn \(7\), cây gốc không thể là MST.

### Bài 6

\[
W=-8,\qquad W_{\text{other}}=-8,\qquad
W_{\text{strict}}=-6.
\]

Max trên một đường toàn cạnh âm vẫn là số âm. Thêm \(0\) giả làm max làm thay đổi phép đổi.

Tổng \(-1\) có thể là một đáp án hợp lệ ở các đồ thị khác, nên cần lưu trạng thái tồn tại riêng thay vì chiếm một giá trị có thể dùng thật.

### Bài 7

Có thể có \(O(m)\) nhóm; khởi tạo \(n\) ô mỗi nhóm tạo \(O(nm)\) công việc, cỡ \(60\) tỷ ô theo cận số đã cho.

Mỗi cạnh ứng viên chạm tối đa hai gốc trong nhóm của nó, nên tổng số đỉnh tạm không vượt một cận tuyến tính theo tổng số cạnh ứng viên.

`touchedRoots` cho phép chỉ đặt lại các ô ánh xạ thật sự dùng, tránh quét cả \(n\) đỉnh cho một nhóm chỉ có một vài cạnh.

## 19. Quy trình chọn lời giải

1. **Đọc định nghĩa đầu ra:** nhãn theo mọi MST, cây khác tập cạnh hay tổng lớn hơn nghiêm ngặt?
2. **Giữ mã cạnh:** đặc biệt khi có cạnh song song hoặc cần in minh chứng.
3. **Kiểm tra liên thông:** MST toàn đồ thị phải tồn tại trước khi nói về tập mọi MST.
4. **Nếu phân loại mọi cạnh:** sắp xếp theo trọng số, DSU chỉ chứa cạnh nhẹ hơn ở đầu mỗi nhóm.
5. **Dựng đa đồ thị tạm đúng:** cạnh nội bộ DSU là `NONE`; các cạnh còn lại giữ riêng.
6. **Tìm cầu bằng mã cạnh cha:** cầu tạm là `ALL`, cạnh tạm khác là `SOME`.
7. **Union sau cả nhóm:** không để quy tắc hòa của một lần Kruskal làm sai nhãn.
8. **Nếu tìm cây thay thế:** chọn một MST, truy vấn trên đường của chính cây đó.
9. **Chọn dữ liệu max phù hợp:** một max cho cây khác; hai max phân biệt khi cần tổng lớn hơn nghiêm ngặt.
10. **Kiểm soát số và trạng thái:** trọng số âm hợp lệ, không cộng sentinel, tổng đủ rộng.
11. **Tính cả khởi tạo và bộ nhớ bảng:** tránh \(n\) ô cho mỗi nhóm và tính đủ hai trường max.
12. **Đối chiếu nhỏ theo định nghĩa:** liệt kê cây, phân loại theo mọi cây tối ưu và tách hai loại đáp án thay thế.

Cạnh bắt buộc là tính chất của toàn bộ tập nghiệm tối ưu, không phải của một lần chạy tham lam. Xử lý nhóm trọng số bằng đồ thị tạm cho đúng ba loại cạnh; phép đổi một cạnh trên đường cây cho cách tìm các cây thay thế, với xử lý hòa rõ ràng khi cần tổng lớn hơn nghiêm ngặt.
