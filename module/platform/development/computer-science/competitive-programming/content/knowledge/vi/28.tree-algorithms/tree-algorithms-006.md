# Phân rã heavy-light cho cập nhật và truy vấn trên đường đi

Một đường trên cây có thể chứa gần n đỉnh. Nếu mỗi lần cập nhật hoặc hỏi tổng đều đi qua từng đỉnh của đường, q thao tác có thể tốn O(nq). Heavy-light decomposition, thường viết HLD, chia cây thành những chuỗi để mỗi đường được biểu diễn bằng O(log n) đoạn liên tiếp trên một mảng.

Sau khi ánh xạ đỉnh sang mảng, cấu trúc dữ liệu đoạn thực hiện công việc còn lại. Ví dụ:

- HLD tách đường u-v thành các khoảng chỉ số.
- Segment tree lazy cộng một giá trị lên cả khoảng hoặc lấy tổng khoảng.
- Ghép kết quả các khoảng cho cập nhật hoặc truy vấn đường cây.

Với cập nhật cộng và truy vấn tổng, mỗi thao tác đường có thời gian O(log^2 n), bộ nhớ O(n). HLD không tự tính tổng và cũng không tự duy trì mọi loại cập nhật; cần chọn cấu trúc đoạn có phép gộp và quy tắc lazy đúng với mục tiêu.

Bài học xây dựng trọn vẹn trường hợp **giá trị trên đỉnh**, gồm cả số âm và cộng trên toàn đường. Phần cuối phân biệt dữ liệu trên cạnh, truy vấn cây con và các phép gộp có thứ tự để tránh dùng cùng một khuôn cho những yêu cầu khác nhau.

## 1. Bài toán cần giải có hai lớp

Cho cây vô hướng tĩnh. Mỗi đỉnh u có giá trị a[u]. Có hai thao tác:

1. Cộng x vào mọi đỉnh trên đường u-v, tính cả hai đầu.
2. Hỏi tổng giá trị hiện tại của mọi đỉnh trên đường u-v.

Cây có duy nhất một đường đơn giữa hai đỉnh, nhưng duy nhất không có nghĩa ngắn về số phần tử. Trên một chuỗi, đường giữa hai đầu chứa n đỉnh. Lặp q lần trên đường dài dẫn tới cận O(nq).

Có hai việc phải tách rõ:

| Phần | Câu hỏi nó giải quyết |
|---|---|
| Phân rã cây | Đường u-v tương ứng những đoạn mảng nào? |
| Cấu trúc dữ liệu đoạn | Cập nhật hoặc tổng hợp nhanh trên từng đoạn như thế nào? |

Một segment tree đặt trực tiếp theo số hiệu 1 tới n không giải được phần thứ nhất: các đỉnh trên đường không nhất thiết có nhãn liên tiếp. Một phép gốc hóa chỉ cho cha và độ sâu cũng chưa nén được đường dài thành ít thao tác đoạn.

HLD chọn một cách đánh số có cấu trúc, không thay đổi cạnh hoặc giá trị của cây gốc. Các khoảng truy vấn phải được giải thích bằng cách đánh số đó.

## 2. Gốc hóa và chọn con nặng

Chọn gốc 1. Tính:

- parent[u]: cha của u; gốc có cha bằng 0.
- depth[u]: số cạnh từ gốc tới u.
- subtreeSize[u]: số đỉnh trong cây con u, tính cả u.

Với mỗi u có con, chọn một con có subtreeSize lớn nhất làm heavy[u], gọi là **con nặng**. Nếu hòa, chọn bất kỳ một con. Nếu không có con, đặt heavy[u]=0.

Cạnh u-heavy[u] là cạnh nặng. Mọi cạnh cha–con khác là cạnh nhẹ. Một đỉnh có tối đa một con nặng, nên các cạnh nặng ghép thành các chuỗi không phân nhánh.

Tên “nặng” nói về kích thước cây con, không phải trọng số cạnh hay giá trị a[u]. Khi cập nhật a, không cần chọn lại heavy vì hình dạng và kích thước các cây con không đổi.

### Không chọn con nặng theo bậc hoặc độ sâu

Con có nhiều hàng xóm chưa chắc có nhiều hậu duệ nhất. Một con chỉ có một con tiếp theo có thể nằm trên một chuỗi rất dài. Độ sâu của mọi con trực tiếp cũng bằng nhau.

Bảo đảm số lần đổi chuỗi của HLD dựa vào subtreeSize. Chọn một tiêu chí khác mà không có chứng minh mới có thể mất cận O(log n) đoạn.

### Đặc tính giảm một nửa của cạnh nhẹ

Nếu v là con nhẹ của u, u còn có một con nặng h với:

\[
\operatorname{subtreeSize}[h]
\ge\operatorname{subtreeSize}[v].
\]

Hai cây con rời nhau nên:

\[
\operatorname{subtreeSize}[u]
\ge 1+2\operatorname{subtreeSize}[v].
\]

Suy ra:

\[
\operatorname{subtreeSize}[v]
<\frac{\operatorname{subtreeSize}[u]}2.
\]

Đi từ gốc xuống qua mỗi cạnh nhẹ, kích thước phần cây chứa mình giảm ít nhất một nửa. Trên một đường từ gốc tới đỉnh, có O(log n) cạnh nhẹ. Đi ngược lên, mỗi lần vượt cạnh nhẹ làm kích thước ít nhất tăng gấp đôi.

Đây là lý do HLD dùng ít chuỗi trên một đường. Nó không yêu cầu độ cao toàn cây nhỏ; cây có thể là chuỗi dài n đỉnh nhưng khi đó gần như toàn bộ nằm trên một chuỗi nặng.

## 3. Head và vị trí trên mảng

Với mỗi chuỗi nặng, đỉnh cao nhất gọi là đầu chuỗi. Lưu:

- head[u]: đầu chuỗi chứa u.
- pos[u]: vị trí của u trên mảng phẳng, dùng chỉ số từ 0.

Đánh số các đỉnh trong mỗi chuỗi từ trên xuống dưới liên tiếp. Khi cùng head, đỉnh sâu hơn có pos lớn hơn.

Nếu a là đầu chuỗi và u là một đỉnh trong chuỗi đó, đoạn cây a tới u tương ứng khoảng nửa mở:

\[
[\operatorname{pos}[a],\operatorname{pos}[u]+1).
\]

Mảng ban đầu có:

\[
\operatorname{base}[\operatorname{pos}[u]]=a[u].
\]

Một đỉnh thật xuất hiện đúng một lần trên mảng. Gán pos bằng một timer tăng từ 0 tới n-1. Không dùng số hiệu u thay cho pos[u] khi gọi segment tree.

### Ví dụ một cách chọn chuỗi hợp lệ

Cây có các cạnh:

```text
1-2, 1-3, 2-4, 2-5, 3-6, 6-7
```

Hai cây con của 1 cùng có kích thước 3; có thể chọn 2 làm con nặng. Hai con 4,5 của 2 cùng kích thước 1; chọn 4. Một cách phân rã:

```text
chuoi dau 1: 1 -> 2 -> 4
chuoi dau 3: 3 -> 6 -> 7
chuoi dau 5: 5
```

Một thứ tự mảng phù hợp là:

```text
vi tri:  0 1 2 3 4 5 6
dinh:    1 2 4 5 3 6 7
```

Đường 5 tới 7 được tách thành các đoạn đỉnh {5}, {1,2}, {3,6,7}. Đường 4 tới 7 được tách thành {1,2,4} và {3,6,7}.

Mã có thể chọn con nặng khác khi hòa và cho pos khác. Những cách đó vẫn đúng nếu giữ tính liên tiếp của mỗi chuỗi và quy tắc chọn một con có size lớn nhất.

## 4. Tách một đường bất kỳ thành các đoạn

Duy trì hai đỉnh hiện tại u,v. Khi head[u]!=head[v], hai đầu còn ở hai chuỗi khác nhau.

So **độ sâu của đầu chuỗi**, chọn phía có head sâu hơn. Giả sử đó là u. Toàn bộ đoạn head[u] tới u thuộc đường đang cần xử lý. Thực hiện thao tác trên đoạn mảng ấy, rồi:

```cpp
u = parent[head[u]];
```

Cập nhật này bỏ qua cả một chuỗi cùng một cạnh nhẹ đi lên. Không chỉ thay u bằng parent[u], vì như vậy trên một chuỗi dài vẫn có thể tốn O(n) bước.

Lặp cho tới khi hai đầu cùng head. Đoạn còn lại nằm trong một chuỗi, nên chỉ cần một khoảng từ đỉnh nông hơn tới đỉnh sâu hơn.

### Vì sao so head thay vì so độ sâu hai đỉnh trực tiếp?

Một đỉnh có thể rất sâu trong một chuỗi bắt đầu gần gốc. Đầu kia có thể nằm ở chuỗi ngắn nhưng đầu chuỗi ở dưới điểm gặp hai đường. Nếu chọn sai phía, có thể nhảy qua phía trên phần cần xử lý.

So depth[head[u]] và depth[head[v]] xác định chuỗi nào hoàn toàn nằm phía dưới tổ tiên chung gần nhất của hai đầu hiện tại. Nếu hai đầu chuỗi khác nhau mà có cùng độ sâu, có thể chọn một phía bất kỳ.

Chuỗi chứa gốc có head ở độ sâu 0. Khi hai head khác nhau, phía gốc không thể sâu hơn phía còn lại, nên bước nhảy không đưa một đỉnh thật lên chỉ số 0 trước khi hoàn tất đường.

### Không đếm trùng LCA trong bài giá trị đỉnh

Các đoạn đã lấy khi hai head khác nhau nằm dưới phần đường còn lại; sau khi lấy đoạn tới head, đầu mới là cha của head. Vì vậy không giữ lại một đỉnh đã được tính để tính tiếp lần sau.

Khi hai đầu cùng chuỗi, đoạn cuối gồm cả hai đầu, bao gồm tổ tiên chung gần nhất đúng một lần. Không cộng LCA thêm sau vòng lặp, cũng không loại nó khỏi đoạn cuối của bài giá trị đỉnh.

### Vì sao có O(log n) đoạn?

Mỗi lần lấy một đoạn ngoài đoạn cuối sẽ vượt một cạnh nhẹ. Mỗi phía từ một đỉnh lên gốc chỉ có O(log n) cạnh nhẹ. Hai phía cộng lại vẫn O(log n), sau đó thêm một đoạn chung chuỗi.

Không có bảo đảm số đoạn là hằng số. Một cây có nhiều nhánh cân đối có thể cần số lần đổi chuỗi tăng theo log n. Cận cần dùng khi kết hợp segment tree là O(log^2 n) cho một thao tác đường thông thường.

## 5. Segment tree lazy cho cộng đoạn và tổng đoạn

Dùng khoảng nửa mở [l,r). Mỗi nút segment tree lưu:

- sum: tổng giá trị các vị trí trong đoạn nút quản lý.
- lazy: một lượng cộng đều còn chưa chuyển xuống các con.

Khi cộng delta lên toàn đoạn có length phần tử:

```text
sum += delta * length
lazy += delta
```

Sum đã phản ánh cập nhật ngay ở nút hiện tại. Lazy ghi rằng nếu sau đó cần đi xuống con, các con còn phải nhận cùng lượng cộng.

### Khi cập nhật hoặc hỏi một phần đoạn

Trước khi đi xuống các con, chuyển lazy của cha xuống hai con, cập nhật tổng theo độ dài riêng của chúng, rồi đặt lazy cha về 0.

Sau cập nhật một phần, tổng cha bằng tổng hai con. Với truy vấn phủ trọn nút, có thể trả sum ngay vì nó đã bao gồm lazy; không bắt buộc đẩy xuống mọi lá.

### Ghép lazy bằng cộng, không phải ghi đè

Nếu một đoạn nhận +5 rồi -2, tổng thay đổi như cộng +3. Hai dấu phải được cộng dồn.

Gán `lazy=delta` trong bài cộng đoạn sẽ làm mất những cập nhật trước chưa đẩy. Ngược lại, nếu bài là gán đoạn thành x, phép hợp thành không còn là cộng và phải thiết kế một loại dấu khác. Không giữ nguyên lớp lazy của bài cộng cho mọi phép cập nhật.

### Tổng có phần tử trung hòa 0

Một đoạn không giao truy vấn đóng góp 0 cho tổng. Giá trị đỉnh có thể âm; điều đó không làm thay đổi phần tử trung hòa của phép cộng.

Nếu thay tổng bằng cực đại, phải đổi phép gộp, cách cập nhật nút và giá trị trả cho đoạn không giao. Với dữ liệu âm, 0 không phải phần tử trung hòa cho cực đại. HLD chỉ trả các khoảng; nó không tự sửa segment tree theo truy vấn mới.
## 6. Bài toán hoàn chỉnh

Cho một cây vô hướng n đỉnh, đánh số từ 1 tới n. Đỉnh u có giá trị nguyên ban đầu a[u]. Có q thao tác:

- `1 u v x`: cộng x vào giá trị của mọi đỉnh trên đường u-v, tính cả u và v.
- `2 u v`: in tổng giá trị hiện tại trên đường u-v, tính cả hai đầu.

X có thể âm. Cấu trúc cạnh không đổi trong toàn bộ quá trình. Đề bảo đảm cây đơn và liên thông, có đúng n-1 cạnh.

Ràng buộc:

\[
1\le n,q\le200000,\qquad
|a[u]|\le10^6,\qquad |x|\le10^6.
\]

Mọi số hiệu đỉnh thuộc đoạn 1 tới n.

### Dữ liệu vào

Dòng đầu chứa n,q. Dòng thứ hai chứa n giá trị a[1] tới a[n]. Mỗi dòng trong n-1 dòng tiếp theo chứa một cạnh vô hướng u,v. Cuối cùng là q dòng thao tác theo định dạng trên.

### Dữ liệu ra

Với mỗi thao tác loại 2, in tổng cần hỏi trên một dòng. Thao tác loại 1 không tạo dòng đầu ra.

U và v có thể trùng nhau. Khi đó đường chỉ có một đỉnh: cập nhật thay đổi giá trị đỉnh đó một lần, truy vấn trả đúng giá trị hiện tại của nó.

### Ví dụ

Dữ liệu vào:

```text
7 6
1 2 3 4 5 6 7
1 2
1 3
2 4
2 5
3 6
6 7
2 4 7
1 2 7 10
2 4 7
2 4 5
1 1 1 -3
2 5 7
```

Kết quả:

```text
23
73
21
71
```

Lần đầu đường 4-2-1-3-6-7 có tổng 23. Cập nhật 2 tới 7 cộng 10 vào 2,1,3,6,7 nên truy vấn cũ tăng 50 thành 73. Đường 4-2-5 khi đó có tổng 4+12+5=21.

Sau khi trừ 3 tại đỉnh 1, đường 5-2-1-3-6-7 có tổng 5+12+8+13+16+17=71. Đỉnh chung giữa các nhánh chỉ được tính một lần.

## 7. Dựng HLD bằng các lượt lặp

Có ba phần tiền xử lý:

### Dựng cha, độ sâu và thứ tự cha trước con

Dùng vector order bắt đầu bằng gốc. Xét lần lượt các phần tử đã có và thêm những hàng xóm chưa được phát hiện vào cuối. Đặt parent trước khi thêm.

Đây là một thứ tự duyệt từ trên xuống. Nó không cần là thứ tự DFS hoàn tất; điều cần cho lượt size là mỗi cha đứng trước con.

### Duyệt ngược để tính size và heavy

Khởi tạo mỗi size bằng 1. Khi xử lý u từ cuối order về đầu, size của u đã nhận đủ từ các con. Cộng nó vào cha p và so với size của con nặng hiện tại của p để cập nhật heavy[p].

Gốc không truyền kết quả lên 0. Khi các con bằng nhau, giữ một lựa chọn bất kỳ. Không cần sắp danh sách con theo kích thước để chọn được cực đại.

### Đánh số chuỗi nặng trước

Dùng stack công việc, mỗi công việc là `(đỉnh bắt đầu, đầu chuỗi)`. Từ một công việc, đi liên tục theo heavy, gán head và pos cho từng đỉnh của chuỗi. Các con nhẹ được đẩy thành công việc với đầu chuỗi là chính chúng.

Mỗi chuỗi được gán liên tiếp. Stack dùng quy tắc LIFO để các nhánh nhẹ ở sâu hơn được xử lý trước những nhánh nhẹ còn chờ của tổ tiên. Cách này tương ứng với việc ưu tiên cạnh nặng trong một thứ tự DFS; ngoài tính liên tiếp chuỗi, nó còn giữ các cây con thành những đoạn liên tiếp.

Không cần lời gọi đệ quy sâu n cho phần duyệt cây. Segment tree ở phía sau vẫn có thể dùng đệ quy vì chiều cao của nó là O(log n), khác với chiều cao cây gốc có thể tới n.

## 8. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

using ll = long long;

class RangeAddSum {
    int n;
    vector<ll> sum;
    vector<ll> lazy;

    void build(int node, int left, int right, const vector<ll>& base) {
        if (right - left == 1) {
            sum[node] = base[left];
            return;
        }
        int middle = (left + right) / 2;
        build(node * 2, left, middle, base);
        build(node * 2 + 1, middle, right, base);
        sum[node] = sum[node * 2] + sum[node * 2 + 1];
    }

    void apply(int node, int left, int right, ll delta) {
        sum[node] += delta * (right - left);
        lazy[node] += delta;
    }

    void push(int node, int left, int right) {
        if (lazy[node] == 0 || right - left == 1) {
            return;
        }
        int middle = (left + right) / 2;
        apply(node * 2, left, middle, lazy[node]);
        apply(node * 2 + 1, middle, right, lazy[node]);
        lazy[node] = 0;
    }

    void addImpl(int node, int left, int right,
                 int queryLeft, int queryRight, ll delta) {
        if (queryRight <= left || right <= queryLeft) {
            return;
        }
        if (queryLeft <= left && right <= queryRight) {
            apply(node, left, right, delta);
            return;
        }

        push(node, left, right);
        int middle = (left + right) / 2;
        addImpl(node * 2, left, middle, queryLeft, queryRight, delta);
        addImpl(node * 2 + 1, middle, right,
                queryLeft, queryRight, delta);
        sum[node] = sum[node * 2] + sum[node * 2 + 1];
    }

    ll sumImpl(int node, int left, int right,
               int queryLeft, int queryRight) {
        if (queryRight <= left || right <= queryLeft) {
            return 0;
        }
        if (queryLeft <= left && right <= queryRight) {
            return sum[node];
        }

        push(node, left, right);
        int middle = (left + right) / 2;
        return sumImpl(node * 2, left, middle, queryLeft, queryRight)
             + sumImpl(node * 2 + 1, middle, right,
                       queryLeft, queryRight);
    }

public:
    explicit RangeAddSum(const vector<ll>& base)
        : n(static_cast<int>(base.size())),
          sum(4 * n, 0), lazy(4 * n, 0) {
        build(1, 0, n, base);
    }

    void add(int left, int right, ll delta) {
        addImpl(1, 0, n, left, right, delta);
    }

    ll querySum(int left, int right) {
        return sumImpl(1, 0, n, left, right);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<ll> value(n + 1);
    for (int u = 1; u <= n; ++u) {
        cin >> value[u];
    }

    vector<vector<int>> graph(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    vector<int> parent(n + 1, -1);
    vector<int> depth(n + 1, 0);
    vector<int> order;
    order.reserve(n);
    parent[1] = 0;
    order.push_back(1);

    for (int index = 0; index < static_cast<int>(order.size()); ++index) {
        int u = order[index];
        for (int v : graph[u]) {
            if (parent[v] != -1) {
                continue;
            }
            parent[v] = u;
            depth[v] = depth[u] + 1;
            order.push_back(v);
        }
    }

    vector<int> subtreeSize(n + 1, 1);
    vector<int> heavy(n + 1, 0);
    for (int index = n - 1; index >= 0; --index) {
        int u = order[index];
        int p = parent[u];
        if (p == 0) {
            continue;
        }
        subtreeSize[p] += subtreeSize[u];
        if (heavy[p] == 0 ||
            subtreeSize[u] > subtreeSize[heavy[p]]) {
            heavy[p] = u;
        }
    }

    vector<int> head(n + 1, 0);
    vector<int> pos(n + 1, -1);
    vector<ll> base(n);
    vector<pair<int, int>> tasks;
    tasks.reserve(n);
    tasks.push_back({1, 1});
    int timer = 0;

    while (!tasks.empty()) {
        auto [start, chainHead] = tasks.back();
        tasks.pop_back();

        for (int u = start; u != 0; u = heavy[u]) {
            head[u] = chainHead;
            pos[u] = timer++;
            base[pos[u]] = value[u];

            for (int v : graph[u]) {
                if (parent[v] == u && v != heavy[u]) {
                    tasks.push_back({v, v});
                }
            }
        }
    }

    RangeAddSum segmentTree(base);

    auto addPath = [&](int u, int v, ll delta) {
        while (head[u] != head[v]) {
            if (depth[head[u]] < depth[head[v]]) {
                swap(u, v);
            }
            segmentTree.add(pos[head[u]], pos[u] + 1, delta);
            u = parent[head[u]];
        }
        if (depth[u] > depth[v]) {
            swap(u, v);
        }
        segmentTree.add(pos[u], pos[v] + 1, delta);
    };

    auto sumPath = [&](int u, int v) {
        ll answer = 0;
        while (head[u] != head[v]) {
            if (depth[head[u]] < depth[head[v]]) {
                swap(u, v);
            }
            answer += segmentTree.querySum(pos[head[u]], pos[u] + 1);
            u = parent[head[u]];
        }
        if (depth[u] > depth[v]) {
            swap(u, v);
        }
        answer += segmentTree.querySum(pos[u], pos[v] + 1);
        return answer;
    };

    for (int i = 0; i < q; ++i) {
        int type, u, v;
        cin >> type >> u >> v;
        if (type == 1) {
            ll delta;
            cin >> delta;
            addPath(u, v, delta);
        } else {
            // Theo de, type con lai la 2.
            cout << sumPath(u, v) << '\n';
        }
    }
    return 0;
}
```

### Dùng cùng quy ước khoảng ở mọi tầng

Pos chạy từ 0 tới n-1, segment tree nhận [left,right). Một đoạn gồm cả hai đỉnh a,b cùng chuỗi cần right=pos[b]+1, không chỉ pos[b].

Trong push, hai đoạn con là [left,middle) và [middle,right). Độ dài mỗi đoạn là hiệu hai cận. Không dùng công thức `right-left+1` của khoảng đóng trong lớp này.

Nếu bỏ `+1` ở đường một đỉnh u=u, khoảng sẽ rỗng và cập nhật hoặc truy vấn mất đỉnh đó. Ca u=v là cách kiểm tra ngắn nhất cho quy ước hai đầu.

### Không tái sử dụng value sau cập nhật như dữ liệu hiện tại

Value chỉ chứa đầu vào trước khi đưa lên base. Sau các cập nhật, giá trị hiện tại được quản lý trong segment tree, không được tự động ghi lại vào value hoặc base.

Muốn đọc giá trị hiện tại của một đỉnh u, hỏi đoạn [pos[u],pos[u]+1). Đừng in value[u] rồi kết luận lazy không hoạt động khi mảng đầu vào chưa đổi.

### Không xây lại HLD sau cập nhật giá trị

Các thao tác chỉ đổi giá trị đỉnh, không đổi parent,size,heavy,head,pos. Cấu trúc phân rã được dùng lại cho mọi truy vấn.

Chọn lại con nặng sau khi cộng giá trị sẽ nhầm kích thước cây con với tổng giá trị, đồng thời làm vị trí mảng không khớp segment tree đang giữ dữ liệu. Heavy là dữ liệu cấu trúc cố định của cây trong bài này.

### An toàn số học theo đề

Sau tối đa q cập nhật, trị tuyệt đối của một giá trị đỉnh không vượt:

\[
10^6+q\cdot10^6\le200001\cdot10^6.
\]

Tổng trị tuyệt đối trên không quá n đỉnh vì thế không vượt khoảng 4,00002*10^16 theo các giới hạn đã cho, nằm trong long long nhưng có thể vượt int rất xa.

Trong apply, delta có kiểu long long nên phép nhân với độ dài đoạn được thực hiện ở kiểu rộng. Sum,lazy,value và biến answer đều cùng dùng long long. Không cộng vào int trước rồi mới ép kiểu ở đầu ra.

## 9. Vì sao thuật toán đúng?

### Các chuỗi và vị trí biểu diễn đúng cây

Lượt đầu gán đúng cha và độ sâu nhờ đường duy nhất từ gốc. Thứ tự cha trước con cho phép lượt ngược tính đủ size trước khi so và chọn heavy của cha.

Mỗi đỉnh hoặc là gốc, hoặc nối với cha bằng cạnh nặng hoặc nhẹ. Gốc và các con nhẹ bắt đầu một công việc chuỗi; các đỉnh theo cạnh nặng được tiếp tục trong cùng công việc. Vì mỗi đỉnh có một cha và cha có tối đa một con nặng, mỗi đỉnh được gán pos đúng một lần.

Trong mỗi công việc, timer tăng liên tiếp theo chuỗi từ trên xuống. Mọi đoạn giữa hai đỉnh cùng head do đó là đúng một khoảng liên tiếp của base.

### Các khoảng lấy ra phủ đúng đường, không chồng nhau

Khi head khác nhau, chọn đầu chuỗi sâu hơn. Đầu chuỗi này ở dưới điểm gặp hai đường lên gốc; đoạn từ nó tới đầu hiện tại nằm trọn trên đường cần xử lý.

Sau khi xử lý đoạn, thay đầu hiện tại bằng cha của head. Phần đường còn lại không còn chứa những đỉnh vừa lấy. Điểm nối giữa hai phần là một cạnh, không phải một đỉnh cần được tính hai lần.

Khi hai head trùng nhau, đường còn lại là đoạn trong cùng chuỗi. Lấy cả hai đầu cho bài giá trị đỉnh, hoàn tất một phân hoạch rời nhau của tập đỉnh trên đường ban đầu.

### Segment tree giữ đúng giá trị hiện tại

Ban đầu build lấy đúng base[pos[u]]=a[u]. Với cập nhật phủ một đoạn, cộng delta vào mỗi phần tử làm tổng tăng delta nhân số phần tử; apply và lazy biểu diễn đúng thay đổi đó.

Khi cần đi xuống, push phân phối cùng delta cho hai đoạn con và xóa dấu ở cha. Tổng các con sau cập nhật vẫn bằng tổng cha. Ghép bằng cộng trả đúng tổng trên mọi khoảng được hỏi.

Vì các khoảng HLD phủ đường đúng một lần, cập nhật đoạn thay đổi đúng mỗi đỉnh đường một lần, còn cộng các tổng đoạn trả đúng tổng đường. Quy nạp theo dãy thao tác cho thấy mọi kết quả xuất đều phản ánh các cập nhật trước đó.

## 10. Độ phức tạp

Dựng cha, size,heavy và đánh số chuỗi đều O(n): mỗi lượt chỉ xét các đỉnh và các mục kề một số lần hằng số. Segment tree được build O(n).

Một đường có O(log n) đoạn HLD. Mỗi cập nhật hoặc tổng đoạn mất O(log n), nên một thao tác đường có cận:

\[
O(\log^2(n+1)).
\]

Tổng thời gian:

\[
O\bigl(n+q\log^2(n+1)\bigr).
\]

Danh sách kề, các mảng cấu trúc, order,tasks và hai mảng segment tree đều O(n). Tổng bộ nhớ O(n), không cần bảng tổ tiên O(n log n) để tách đường trong cài đặt này.

Hàm segment tree đệ quy sâu O(log n), trong khi các lượt trên cây gốc đều lặp. Stack tasks có thể chứa nhiều nhánh chờ nhưng không vượt O(n). Cận thời gian không được đổi thành O(log n) mỗi đường chỉ vì vòng while có O(log n) lần; còn một truy vấn đoạn logarit bên trong mỗi lần.
## 11. Nếu giá trị nằm trên cạnh thay vì trên đỉnh

Có thể lưu giá trị của cạnh parent[u]-u tại pos[u], tức vị trí của đầu sâu hơn. Gốc không có cạnh cha nên vị trí gốc mang một phần tử giả, chẳng hạn 0 cho tổng.

Những đoạn giữa hai head khác nhau vẫn lấy:

\[
[\operatorname{pos}[\operatorname{head}[u]],
  \operatorname{pos}[u]+1).
\]

Cạnh từ head[u] lên cha của nó thuộc đường đang đi qua, nên giá trị tại pos[head[u]] cần được tính. Sau đó nhảy lên parent[head[u]] như cũ.

### Chỉ đoạn cuối phải loại đỉnh LCA

Khi hai đầu cùng head, đặt u là đầu nông hơn. Đường cạnh giữa u,v không chứa cạnh từ u lên cha. Giá trị đang lưu tại pos[u] biểu diễn chính cạnh phía trên đó, nên đoạn đúng là:

\[
[\operatorname{pos}[u]+1,\operatorname{pos}[v]+1).
\]

Có thể thay đoạn cuối của cập nhật bằng:

```cpp
if (pos[u] + 1 < pos[v] + 1) {
    segmentTree.add(pos[u] + 1, pos[v] + 1, delta);
}
```

và của tổng bằng khoảng tương ứng. Khi u=v, khoảng cạnh rỗng, tổng bằng 0 và cập nhật không đổi cạnh nào.

Đừng loại head ở **mọi** đoạn, vì các đoạn khác chuỗi còn cần cạnh nhẹ nối head với cha. Đừng giữ LCA ở đoạn cuối của dữ liệu cạnh, vì sẽ tính một cạnh không nằm trên đường hoặc phần tử giả tại gốc.

### Khởi tạo từ đầu vào cạnh

Sau khi đã có parent, với mỗi cạnh thật a-b, xác định đầu nào có cha là đầu kia. Đặt trọng số hoặc giá trị cạnh vào base[pos[đầu con]]. Không mặc định đầu thứ hai trong dòng đầu vào luôn sâu hơn.

Nếu đề cập nhật một cạnh bằng id, cần lưu hai đầu của id đó hoặc lưu ngay đầu con tương ứng sau khi gốc hóa. HLD không thay đổi danh tính cạnh theo thứ tự nhập.

Bài hoàn chỉnh ở trên chỉ có giá trị đỉnh. Không sửa riêng một dấu `+1` rồi giữ cách khởi tạo dữ liệu đỉnh nếu đang chuyển sang bài cạnh; cả ý nghĩa lưu trữ và khoảng cuối phải đổi cùng nhau.

## 12. Truy vấn cây con với thứ tự ưu tiên cạnh nặng

Trong một thứ tự DFS đi trọn con nặng trước rồi các con nhẹ, mọi cây con của u là một đoạn:

\[
[\operatorname{pos}[u],
  \operatorname{pos}[u]+\operatorname{subtreeSize}[u]).
\]

Lý do là sau khi ghi u, phép duyệt hoàn tất toàn bộ hậu duệ của nó trước khi sang một nhánh bên ngoài. SubtreeSize cho biết đúng số vị trí liên tiếp cần lấy.

Cách gán pos trong mã giữ tính chất này nhờ dùng stack công việc LIFO. Khi một chuỗi nặng đi qua nhiều tổ tiên, các nhánh nhẹ ở đỉnh sâu hơn được đặt lên trên những nhánh còn chờ của tổ tiên. Chúng hoàn tất trước khi quay ra xử lý phần bên ngoài cây con sâu đó.

Nếu đổi tasks thành queue, mỗi chuỗi vẫn có thể liên tiếp nhưng các nhánh của một cây con có thể bị xen bởi nhánh của tổ tiên. Khi ấy truy vấn đường có thể vẫn được tổ chức theo head, còn công thức khoảng cây con không được tự giữ nguyên.

### Các thao tác trên cây con

Với dữ liệu đỉnh và cách đánh số trong bài:

- Tổng cây con u: một querySum trên khoảng trên.
- Cộng x vào mọi đỉnh cây con u: một add trên cùng khoảng.
- Đọc giá trị hiện tại của u: đoạn [pos[u],pos[u]+1).

Mỗi thao tác này mất O(log n), vì cây con là một khoảng thay vì O(log n) khoảng của một đường tổng quát.

Với dữ liệu cạnh, phải xác định đề hỏi cạnh **nội bộ** của cây con hay tính cả cạnh nối nó lên cha. Cạnh nội bộ loại giá trị tại pos[u], còn yêu cầu tính cả cạnh cha có thể giữ nó nếu u không phải gốc.

Một truy vấn cây con còn phụ thuộc gốc. Mã cố định gốc 1. Nếu đề đổi gốc trong từng câu hỏi, một cây con theo gốc mới không nhất thiết là khoảng cũ; cần lập luận bổ sung, không chỉ đổi một biến root.

## 13. Phép gộp và chiều đường đi

Tổng không phụ thuộc thứ tự, nên trong mã có thể đổi u,v và cộng các đoạn theo thứ tự gặp. Cực đại, cực tiểu, XOR cũng không phụ thuộc hướng của dãy phần tử khi phép gộp được định nghĩa theo cách thông thường.

Nhưng một số dữ liệu có thứ tự:

- Chuỗi nhãn trên đường từ u tới v.
- Tích các ma trận theo thứ tự đi qua.
- Hợp thành các hàm hoặc phép biến đổi.

Khi đó đoạn đọc từ đầu chuỗi tới đỉnh hiện tại và đoạn đường đang đi ngược lên có hướng khác nhau. Đổi u,v tùy ý mà không giữ chiều có thể đổi kết quả.

Một hướng cài là để segment tree lưu cả giá trị gộp xuôi và ngược cho mỗi đoạn, rồi dùng hai biến tích lũy cho phía u và phía v. Các đoạn của phía đi lên được ghép theo hướng phù hợp; phía còn lại được ghép theo thứ tự đối ứng trước khi nối hai phần.

Điều cần giữ là toàn bộ thứ tự u tới LCA rồi từ LCA tới v, không chỉ tập đỉnh được chọn. Tính kết hợp cho phép chia đoạn, nhưng không cho đổi thứ tự nếu phép toán không giao hoán.

Không dùng nguyên hai lambda addPath,sumPath để trả tích ma trận hoặc chuỗi và chỉ thay dấu cộng bằng một phép gộp. Cần thiết kế cả hướng đoạn và thứ tự tích lũy.

### Lazy cũng cần tương thích với dữ liệu gộp

Với tổng và cộng đều, biết số phần tử là đủ để cập nhật tổng. Với cực đại và cộng đều, giá trị cực đại chỉ tăng delta, không nhân độ dài. Với gán đều và tổng, tổng mới bằng x nhân độ dài và phải có dấu “đang có phép gán” riêng.

Nếu không thể cập nhật thông tin một nút chỉ từ dữ liệu gộp, dấu cập nhật và độ dài, một segment tree lazy đơn giản như bài có thể chưa đủ. HLD vẫn chuyển đường thành các khoảng nhưng không tự tạo ra quy tắc lazy hợp lệ cho mọi phép toán.

## 14. Khi nào HLD phù hợp và khi nào cần cách khác?

### Chỉ truy vấn tĩnh

Nếu giá trị không thay đổi và chỉ hỏi tổng đường, tổng từ gốc cùng LCA đã có thể trả lời nhanh mà không cần segment tree lazy. Nếu chỉ hỏi cực đại tĩnh, bảng tổ tiên kèm cực đại đoạn cũng là một lựa chọn.

HLD hữu ích khi cần nhiều dạng truy vấn hoặc cập nhật trên các đoạn đường. Không bắt buộc dùng toàn bộ cấu trúc nặng hơn chỉ vì cây có nhiều truy vấn.

### Chỉ cập nhật một đỉnh

Với cập nhật điểm và tổng đoạn, có thể dùng segment tree không lazy hoặc Fenwick tree theo pos. Một truy vấn đường vẫn tách O(log n) khoảng, mỗi khoảng được hỏi O(log n).

Cập nhật **gán** a[u]=x khác cộng x. Có thể có một cấu trúc điểm hỗ trợ gán, hoặc lấy giá trị hiện tại rồi cộng chênh lệch x-current nếu đang dùng một giao diện cộng. Không coi x là delta khi đề đang cho giá trị mới.

Với cộng đoạn và tổng đoạn của bài chính, cần cấu trúc hỗ trợ đúng cả hai thao tác. Segment tree lazy là một lựa chọn; một số cấu trúc khác cũng có thể hỗ trợ nhưng phải có công thức và phân tích riêng.

### Truy vấn chỉ trên cây con

Nếu chỉ cập nhật và hỏi cây con, một thứ tự DFS để mỗi cây con thành một khoảng cùng cấu trúc đoạn thường đã đủ. Không cần chia chuỗi nặng để tách đường mà đề không hỏi.

Phân tích loại vùng cập nhật trước: đường, cây con, một đỉnh hay toàn cây. Chúng có thể dùng chung mảng phẳng nhưng số khoảng và dữ liệu cần chuẩn bị khác nhau.

### Thêm hoặc xóa cạnh

HLD trong bài dành cho cây có cấu trúc tĩnh. Thêm, xóa cạnh hoặc nối lại các nhánh có thể làm đổi parent,subtreeSize,heavy,head,pos. Segment tree cũ tiếp tục quản lý vị trí cũ, không tự theo cây mới.

Nếu bài có cập nhật cấu trúc, cần xây lại khi giới hạn cho phép hoặc dùng cấu trúc phù hợp với cây động. Chỉ cập nhật danh sách kề rồi gọi sumPath cũ không có bảo đảm.

Thay trọng số hoặc giá trị gắn với một cạnh cố định không đổi cấu trúc HLD; có thể cập nhật tại vị trí đầu con nếu đã chọn mô hình dữ liệu cạnh đúng. Phải phân biệt đổi **giá trị** với đổi **kết nối**.

### Rừng thay vì một cây liên thông

Có thể phân rã từng cây riêng và lưu nhãn thành phần. Trước khi xử lý đường, kiểm tra hai đầu cùng cây. Không có đường giữa hai thành phần thì không được tiếp tục nhảy head tới chỉ số 0.

Mã hoàn chỉnh không nhận rừng vì đề bảo đảm liên thông. Nếu cần mở rộng, phải thay cả vòng root và cách trả lời truy vấn khác thành phần, không chỉ thêm một điều kiện ở cuối.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chọn heavy theo giá trị đỉnh hoặc trọng số cạnh | Không còn chứng minh số cạnh nhẹ logarit | Chọn con có cây con lớn nhất |
| Tính size trước khi con hoàn tất | Chọn sai heavy | Duyệt con trước cha cho phần size |
| Đánh số chuỗi nhưng quên đi tiếp heavy | Một đường dài có thể bị tách thành nhiều đoạn | Gán cả chuỗi nặng liên tiếp |
| Dùng số hiệu u thay pos[u] | Cập nhật sai vị trí mảng | Mọi thao tác đoạn đi qua ánh xạ pos |
| So depth[u] thay depth[head[u]] trong vòng khác chuỗi | Có thể cắt sai phần đường cần xử lý | Chọn đầu chuỗi sâu hơn |
| Chỉ nhảy lên parent[u] sau một đoạn | Mất lợi ích bỏ cả chuỗi hoặc lặp công việc | Nhảy parent[head[u]] |
| Nhảy lên head[u] mà không qua cha | Vòng lặp có thể không tiến | Bỏ đoạn đã xử lý bằng cạnh nhẹ lên cha |
| Thiếu +1 ở cận phải của khoảng nửa mở | Bỏ đỉnh sâu hơn hoặc đường một đỉnh | Giữ đúng [left,right) ở mọi tầng |
| Cộng LCA riêng sau khi đoạn cuối đã chứa nó | Đếm trùng hoặc cập nhật hai lần | Với giá trị đỉnh, LCA có trong đoạn cuối đúng một lần |
| Loại đầu nông hơn của mọi đoạn khi dữ liệu cạnh | Bỏ cạnh nhẹ thật sự thuộc đường | Chỉ loại LCA ở đoạn cuối |
| Dùng sum+=delta cho cập nhật phủ cả đoạn | Chỉ tăng như một phần tử | Tăng delta nhân độ dài đoạn |
| Ghi đè lazy trong bài cộng | Mất cập nhật trước chưa đẩy | Lazy mới cộng dồn vào lazy cũ |
| Không push trước khi hỏi hoặc cập nhật một phần | Con chưa phản ánh giá trị hiện tại | Đẩy dấu xuống trước khi đi sâu |
| Tính độ dài right-left+1 trong mã khoảng nửa mở | Tăng tổng quá nhiều | Dùng right-left |
| Dùng value[u] đầu vào để đọc giá trị sau cập nhật | Mảng cũ không được cập nhật tự động | Hỏi một điểm từ segment tree |
| Dùng tổng int | Tràn dù từng a ban đầu nhỏ | Phân tích tổng sau mọi cập nhật, dùng long long |
| Cho rằng mỗi đường O(log n) vì có ít chuỗi | Bỏ chi phí logarit của mỗi đoạn | Nhân hai tầng thành O(log^2 n) |
| Đổi tasks thành queue rồi giữ công thức đoạn cây con | Có thể mất tính liên tiếp của hậu duệ | Giữ thứ tự DFS ưu tiên heavy hoặc chứng minh lại |
| Đổi phép cộng thành phép không giao hoán mà giữ swap tùy ý | Sai thứ tự đường u-v | Giữ hướng đoạn và hai phía tích lũy |
| Sửa cạnh cấu trúc nhưng dùng lại head,pos | Các khoảng không còn biểu diễn cây mới | Xây lại hoặc dùng phương pháp cây động |

Khi đầu ra sai, nên tách việc kiểm tra HLD khỏi segment tree. Một đường có thể đã được tách sai dù mỗi truy vấn đoạn riêng đều đúng. Ngược lại, các khoảng có thể đúng nhưng lazy ghi đè hoặc nhân sai độ dài làm giá trị sai dần sau nhiều cập nhật.

Không chỉ chạy các truy vấn u=u: chúng kiểm tra cận một điểm nhưng không kiểm tra đổi chuỗi, LCA hoặc ghép hai nhánh. Cũng không chỉ chạy trên cây chuỗi, vì khi mọi đỉnh cùng head, phần vòng while quan trọng của HLD hầu như không được dùng.
## 16. Bộ ca tự kiểm thử

Các ca trong bảng độc lập, dùng dữ liệu trên đỉnh và cập nhật cộng như bài chính.

| Ca | Cấu trúc hoặc thao tác | Điều được kiểm tra |
|---|---|---|
| Một đỉnh | Nhiều lần cộng và hỏi u=u | Khoảng không rỗng, gốc không bị bỏ |
| Hai đỉnh | Hỏi cả hai chiều và từng điểm | Hai đầu đường được tính đúng |
| Chuỗi dài | Hỏi từ đầu tới cuối | Cả chuỗi là một khoảng, không đi từng đỉnh |
| Hình sao | Hai đầu là hai lá khác nhau | Đổi chuỗi và tính gốc đúng một lần |
| Cây cân đối | Nhiều nhánh có size bằng nhau | Chọn heavy tùy hòa vẫn đúng |
| Một đỉnh là tổ tiên | Hỏi tổ tiên tới hậu duệ | Đoạn cuối dừng đúng ở đầu nông hơn |
| LCA nằm sâu | Hai nhánh dưới cùng một đỉnh không phải gốc | Không nhảy quá phần đường cần xử lý |
| Giá trị ban đầu âm | Hỏi trước và sau cộng | Tổng dùng 0 cho đoạn không giao, không lấy max nhầm |
| Cộng toàn đường rồi hỏi một điểm | Cập nhật phủ rộng, truy vấn hẹp | Push lazy trước khi đi sâu |
| Nhiều cập nhật phủ một phần | Các đường giao nhau tại một vài đỉnh | Cộng dồn lazy và không đếm trùng |
| Cộng x rồi -x | Cùng đường với hai cập nhật trái dấu | Trở về dữ liệu cũ |
| Cộng 0 | Đường dài hoặc một điểm | Không làm thay đổi kết quả |
| N không là lũy thừa của 2 | Chẳng hạn n=3,5,7 | Độ dài hai đoạn con có thể khác nhau |
| Giá trị tích lũy lớn | Nhiều cập nhật cùng dấu trên đường dài | Long long cho tổng và phép nhân |
| Đổi chiều u,v | Cùng đường vô hướng | Tổng và tác động cập nhật không đổi |

### Ca một đỉnh có dữ liệu âm

Dữ liệu vào:

```text
1 5
-4
2 1 1
1 1 1 7
2 1 1
1 1 1 -5
2 1 1
```

Kết quả:

```text
-4
3
-2
```

Không có dòng cạnh. Một cập nhật không được rơi vào đoạn rỗng hoặc bị loại vì đỉnh là gốc. Đoạn lá của segment tree nhận nhiều dấu cộng mà không cần đẩy xuống một con không tồn tại.

### Ca chuỗi với cập nhật chồng nhau

Dữ liệu vào:

```text
4 5
0 0 0 0
1 2
2 3
3 4
1 1 4 5
1 2 3 -2
2 1 4
2 2 3
2 1 1
```

Kết quả:

```text
16
6
5
```

Sau hai cập nhật, các giá trị là [5,3,3,5]. Ca này buộc segment tree giữ đúng cập nhật rộng trước đó khi xử lý đoạn con hẹp. Ghi đè lazy hoặc quên push có thể chỉ sai sau cập nhật thứ hai.

### Ca hai nhánh với LCA là gốc

Dữ liệu vào:

```text
4 4
10 1 2 3
1 2
1 3
1 4
2 2 3
1 2 3 4
2 2 3
2 2 4
```

Kết quả:

```text
13
25
22
```

Cập nhật 2-1-3 đổi các giá trị thành [14,5,6,3]. Gốc 1 chỉ nhận +4 một lần. Đỉnh 4 không nằm trên đường cập nhật và vẫn bằng 3.

Nếu gốc bị cộng hai lần, cả hai truy vấn sau có thể sai dù những đoạn nhánh đều được xác định đúng. Nếu chỉ kiểm tra một truy vấn trong cùng chuỗi, lỗi đó có thể chưa xuất hiện.

### Đối chiếu với lời giải đi từng đỉnh trên cây nhỏ

Giữ một mảng giá trị tham chiếu trực tiếp theo số hiệu đỉnh. Với mỗi thao tác u,v:

1. Tìm đường thật bằng BFS từ u và truy vết v về u, hoặc một phép tìm đường độc lập trên cây nhỏ.
2. Nếu cập nhật, cộng x vào từng đỉnh trong dãy đúng một lần.
3. Nếu truy vấn, cộng trực tiếp các giá trị hiện tại trên dãy.
4. So mọi kết quả với HLD và segment tree theo cùng thứ tự thao tác.

Lời giải này có thể tốn O(n) mỗi thao tác, chỉ dùng cho dữ liệu nhỏ. Nó không dùng head,pos hoặc cách chia đoạn, nên giúp phát hiện lỗi ở lớp phân rã thay vì lặp lại chính công thức đang kiểm tra.

Nên tạo cả cập nhật và truy vấn xen kẽ. Chỉ hỏi trên dữ liệu ban đầu kiểm tra build nhưng không kiểm tra lazy. Chỉ cập nhật mà không đọc lại không xác nhận giá trị đã được phản ánh đúng.

Có thể sinh cây bằng cách gắn từng đỉnh mới vào một đỉnh đã có, rồi hoán vị nhãn. Chọn đường ngẫu nhiên lẫn các ca cố định u=v, u=1, hai lá khác nhánh và một đỉnh là tổ tiên. Dùng số dương, âm và 0 cho cả giá trị lẫn delta.

### Kiểm tra riêng việc tách đường

Tạo inversePos để biết đỉnh tại mỗi vị trí mảng. Trên cây nhỏ, lấy các khoảng HLD cho một đường u-v và mở rộng chúng thành danh sách đỉnh theo inversePos.

Đối chiếu với đường trực tiếp:

- Mỗi đỉnh thuộc đường phải xuất hiện đúng một lần trong các khoảng.
- Không có đỉnh ngoài đường xuất hiện.
- Tổng số vị trí bằng số cạnh đường cộng 1 cho dữ liệu đỉnh.

Với tổng và cộng đoạn, thứ tự liệt kê các khoảng không quan trọng, nhưng số lần xuất hiện của mỗi đỉnh quan trọng. Một đỉnh được tính hai lần và một đỉnh bị bỏ có thể giữ nguyên tổng trên dữ liệu đồng giá, nên cần so theo đỉnh, không chỉ tổng độ dài.

Nếu kiểm tra biến thể dữ liệu cạnh, đối chiếu tập id cạnh và số phần tử bằng số cạnh đường; đường u=u phải cho tập rỗng. Không dùng bộ tiêu chí của dữ liệu đỉnh để xác nhận biến thể cạnh.

### Kiểm tra riêng segment tree

Trên một mảng nhỏ thông thường, thực hiện cộng đoạn và tổng đoạn theo đúng [l,r), so với cập nhật trực tiếp từng phần tử. Dùng các đoạn:

- Toàn mảng, rồi một điểm hoặc đoạn nhỏ bên trong.
- Hai đoạn chồng nhau một phần.
- Hai đoạn rời nhau.
- Một đoạn lặp nhiều lần, gồm cả delta âm.
- Các đoạn chạm đầu 0 hoặc cận phải n.

Dữ liệu n không phải lũy thừa của 2 giúp phát hiện việc nhân sai độ dài các con. Kiểm tra lớp mảng riêng trước hoặc sau khi đối chiếu đường giúp phân biệt lỗi lazy với lỗi HLD.

### Bất biến cấu trúc của HLD

Sau tiền xử lý:

- Pos là một hoán vị từ 0 tới n-1.
- Gốc có head=1 và parent=0 theo quy ước bài.
- Nếu heavy[u]=v, parent[v]=u, head[v]=head[u] và pos[v]=pos[u]+1.
- Nếu v là con nhẹ của u, head[v]=v.
- Heavy[u], nếu khác 0, có size không nhỏ hơn mọi con khác của u.
- Head[u] là tổ tiên của u; đi cha từ u sẽ gặp head[u].

Với mã giữ thứ tự DFS ưu tiên heavy, còn có thể so tập cây con của u với đoạn [pos[u],pos[u]+size[u]) trên dữ liệu nhỏ. Đây là kiểm tra thêm cho truy vấn cây con, không thay cho kiểm tra cách tách đường.

Không yêu cầu head,pos trùng một bản phân rã mẫu. Khi các con có cùng size, một cách chọn heavy khác vẫn có thể tạo toàn bộ các truy vấn đúng.

### Các quan hệ hỗ trợ kiểm tra giá trị

Với cây tĩnh, dữ liệu đỉnh và phép cộng:

- Query(u,v)=Query(v,u).
- Update(u,v,x) có cùng tác động với Update(v,u,x).
- Update(u,v,x) rồi Update(u,v,-x) khôi phục mọi giá trị.
- Nếu đường u-v có k đỉnh, cộng x lên chính đường đó làm tổng trên đường tăng đúng k*x.
- Cộng x tại một đỉnh w chỉ làm những truy vấn có đường chứa w tăng x.
- Khi mọi giá trị ban đầu bằng 1 và chưa cập nhật, tổng đường bằng số đỉnh của đường.

Nếu w nằm trên đường u-v, có thể kiểm tra quan hệ:

\[
\operatorname{sum}(u,v)
=\operatorname{sum}(u,w)+\operatorname{sum}(w,v)-a_{\text{hiện tại}}[w].
\]

Đỉnh w bị tính ở cả hai phần nên phải trừ đúng giá trị **hiện tại** của nó một lần. Không dùng giá trị đầu vào cũ sau các cập nhật để kiểm tra quan hệ này.

Những quan hệ trên hỗ trợ bắt lỗi, nhưng một số lỗi có thể đồng thời xuất hiện ở cả hai truy vấn đem so. Đối chiếu với mảng giá trị và đường trực tiếp trên cây nhỏ vẫn là bước kiểm tra độc lập hữu ích.

### Kiểm tra giới hạn lớn

Một cây chuỗi dài kiểm tra không có đệ quy theo chiều cao cây và các đoạn dài được xử lý bằng lazy. Một cây cân đối kiểm tra đường có nhiều lần đổi head. Một cây sao kiểm tra nhiều nhánh chờ và những đường chỉ có vài đỉnh nhưng có cạnh nhẹ.

Nhiều cập nhật cùng dấu trên một đường dài kiểm tra tổng tích lũy lớn. Nhiều truy vấn cùng một cặp kiểm tra dữ liệu được dùng lại, không gốc hóa hoặc build segment tree lại cho từng thao tác.

Cận O(log^2 n) dựa vào chọn heavy theo size và mỗi thao tác đoạn thực sự logarit. Nếu một bản cài quét từng vị trí của khoảng bên trong addPath, nó không còn có cận đã chứng minh dù số chuỗi vẫn ít.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Vì sao gọi một con là nặng?

Nó có kích thước cây con lớn nhất trong các con của cha. Giá trị đỉnh và trọng số cạnh không tham gia lựa chọn này. Nếu hòa, chọn một con bất kỳ.

### Câu 2. Vì sao một đường chỉ đổi qua O(log n) cạnh nhẹ?

Mỗi cạnh nhẹ đi xuống làm kích thước cây con giảm hơn một nửa. Không thể giảm từ n xuống ít nhất 1 như vậy quá số lần logarit. Hai phía của một đường tổng quát cộng lại vẫn O(log n).

### Câu 3. Head và pos có cùng ý nghĩa không?

Không. Head[u] là số hiệu đỉnh đầu chuỗi chứa u. Pos[u] là chỉ số mảng của u. Khi gọi segment tree, dùng các pos; khi so chuỗi và nhảy cha, dùng các head.

### Câu 4. Khi hai head khác nhau thì nhảy phía nào?

Phía có đầu chuỗi sâu hơn. Xử lý từ head tới đỉnh hiện tại, rồi chuyển tới parent của head. So độ sâu của đỉnh trực tiếp không thay thế đúng quy tắc này.

### Câu 5. Có cần tính LCA riêng trước mỗi truy vấn không?

Không trong cài đặt này. Vòng nhảy head đưa hai đầu tới cùng chuỗi; đầu nông hơn của đoạn cuối chính là điểm gặp cần thiết. HLD đã cung cấp cách xử lý mà không cần một bảng LCA riêng.

### Câu 6. Giá trị trên đỉnh có loại LCA khỏi đoạn cuối không?

Không. Đường đỉnh chứa LCA đúng một lần. Dữ liệu trên cạnh mới loại vị trí LCA khỏi đoạn cuối vì vị trí đó biểu diễn cạnh từ LCA lên cha, không thuộc đường đang hỏi.

### Câu 7. Vì sao cộng đoạn phải tăng sum bằng delta nhân độ dài?

Mỗi phần tử của đoạn tăng delta. Nếu có length phần tử, tổng tăng length*delta. Lazy chỉ lưu lượng cộng mỗi phần tử, không phải tổng tăng của cả đoạn.

### Câu 8. Sau khi cập nhật có phải dựng lại heavy và pos không?

Không nếu chỉ đổi giá trị và cấu trúc cạnh giữ nguyên. Size là số đỉnh của cây con, không đổi theo giá trị. Segment tree quản lý dữ liệu mới tại các vị trí cố định.

### Câu 9. Vì sao tổng đường là O(log^2 n), không phải O(log n)?

Có O(log n) đoạn do HLD và mỗi đoạn cần O(log n) trong segment tree. Nhân hai tầng cho cận chung O(log^2 n).

### Câu 10. Có thể dùng cùng thứ tự để hỏi cây con không?

Có với cách đánh số DFS ưu tiên cạnh nặng như mã bài, cây con là một khoảng dài size[u] bắt đầu tại pos[u]. Nếu thay cách đánh số mà chỉ giữ mỗi chuỗi liên tiếp, cần xác nhận lại tính liên tiếp của toàn cây con.

### Câu 11. Thay tổng bằng tích ma trận thì chỉ thay phép cộng được không?

Không. Tích ma trận phụ thuộc thứ tự. Cần giữ hướng các đoạn và thứ tự ghép hai phía của đường, thường lưu dữ liệu xuôi và ngược thay vì swap và cộng tùy ý như mã tổng.

### Câu 12. Thêm hoặc xóa cạnh có dùng nguyên HLD cũ được không?

Không. Quan hệ cha, kích thước, con nặng và các vị trí có thể thay đổi. HLD trong bài là tiền xử lý cho cây tĩnh; cập nhật cấu trúc cần cách xây lại hoặc phương pháp cây động phù hợp.

HLD tách công việc đường cây thành ít đoạn mảng, còn cấu trúc đoạn xử lý giá trị trên từng đoạn. Chọn con nặng theo size tạo bảo đảm logarit; nhảy theo đầu chuỗi giữ đúng phần đường; quy ước dữ liệu đỉnh hay cạnh quyết định có lấy LCA hay không. Khi ba phần đó thống nhất với phép gộp và lazy, cập nhật cộng cùng truy vấn tổng trên đường được xử lý trong O(log^2 n) mỗi thao tác.