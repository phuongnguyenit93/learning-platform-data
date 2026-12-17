# Khôi phục đường đi và lưu thông tin phục vụ truy vấn

Một phép duyệt có thể trả lời “có tới được đỉnh v không” nhưng vẫn chưa đủ để in đường đi, đếm số bước hoặc xử lý hàng trăm nghìn câu hỏi trên cùng đồ thị. Muốn dùng lại kết quả duyệt, cần chọn thông tin lưu ngay trong lúc phát hiện và hoàn tất các đỉnh.

Ví dụ, sau một lần BFS từ nguồn s trên đồ thị không trọng số:

- `dist[v]` cho biết số cạnh ít nhất từ s tới v.
- `parent[v]` cho biết đỉnh đứng ngay trước v trên một đường ngắn nhất đã chọn.
- `parentEdge[v]` xác định cạnh cụ thể được chọn nếu đồ thị có cạnh song song.

Mỗi truy vấn khoảng cách sau đó chỉ cần O(1). Truy vấn in đường đi lần theo parent, rồi đảo thứ tự, tốn thời gian theo số đỉnh được in. Không cần chạy lại BFS chỉ vì đích thay đổi trong khi nguồn và đồ thị vẫn giữ nguyên.

Bài học xây dựng lời giải đầy đủ cho nhiều truy vấn từ một nguồn, giải thích các bất biến của việc truy vết, rồi mở rộng sang nhãn thành phần, cây DFS và thời điểm vào, ra. Mỗi kiểu dữ liệu đều có phạm vi trả lời riêng: biết một đường không đồng nghĩa biết đường ngắn nhất; cùng một cây DFS cũng không thay thế mọi quan hệ trên đồ thị gốc.

## 1. Xác định truy vấn trước khi chọn mảng cần lưu

Trước khi duyệt, hãy viết cụ thể câu hỏi cần trả lời.

| Câu hỏi | Thông tin thường cần | Phạm vi bảo đảm |
|---|---|---|
| Có đường từ nguồn s tới v không? | visited hoặc dấu hữu hạn của dist | Từ đúng nguồn đã duyệt |
| Ít nhất bao nhiêu cạnh từ s tới v? | dist từ BFS | Đồ thị không trọng số, hoặc mọi cạnh có cùng chi phí dương |
| In một đường ngắn nhất từ s tới v | dist và parent từ BFS | Chọn một trong các đường ngắn nhất |
| In chính xác các cạnh đã chọn | parent và parentEdge | Phân biệt được cạnh song song |
| u, v có cùng thành phần liên thông không? | component của toàn đồ thị vô hướng | Không tự áp dụng cho liên thông mạnh có hướng |
| u có là tổ tiên của v trong cây DFS không? | tin, tout của cùng một rừng DFS | Quan hệ trên cây duyệt, không phải mọi đường của đồ thị |
| Bao nhiêu đỉnh thuộc cây con DFS của u? | Khoảng chỉ số vào hoặc subtreeSize | Cây con của phép duyệt đã chọn |

Không cần lưu mọi thứ trong mọi bài. Nếu chỉ cần khoảng cách, parent có thể bỏ. Nếu phải in đường, chỉ lưu dist rồi cố đoán đường sau đó thường làm mã phức tạp hơn và có thể phải quét lại nhiều cạnh.

Cũng cần phân biệt câu hỏi về một nguồn cố định với câu hỏi giữa hai đỉnh bất kỳ. Một mảng dist từ s không chứa khoảng cách ngắn nhất cho mọi cặp u, v.

## 2. Mảng parent lưu một lựa chọn có cấu trúc

Khi lần đầu phát hiện v từ u, ghi:

```cpp
parent[v] = u;
```

Các cạnh cha tạo thành một cây nếu duyệt từ một nguồn, hoặc một rừng nếu bắt đầu từ nhiều gốc chưa thăm. Mỗi đỉnh không phải gốc có đúng một cha trong cấu trúc này.

Parent không phải danh sách mọi đỉnh đứng trước v trong đồ thị. Nếu cả 2 và 3 đều có cạnh tới 4, parent[4] chỉ lưu một trong hai lựa chọn do quy tắc duyệt quyết định.

Ví dụ đồ thị vô hướng có các cạnh:

```text
1 -- 2
|    |
3 -- 4
```

BFS từ 1 có thể tạo:

```text
parent[2] = 1
parent[3] = 1
parent[4] = 2
```

Đường truy vết từ 4 là `4,2,1`; đảo lại được `1,2,4`. Đường `1,3,4` cũng ngắn nhất nhưng không được chọn vào cây cha này.

### Cha không nhất thiết có số hiệu nhỏ hơn con

Đỉnh 10 có thể phát hiện đỉnh 2, nên parent[2]=10 là hợp lệ. Không dùng giá trị số hiệu để quyết định hướng truy vết hoặc điều kiện dừng.

### Phân biệt gốc và đỉnh không tới được

Có thể khởi tạo parent của mọi đỉnh bằng -1 và giữ parent[s]=-1. Khi đó parent=-1 không tự phân biệt được:

- Nguồn s, vốn không cần cha.
- Đỉnh không tới được, vốn chưa bao giờ có cha.

Dùng dist hoặc visited để nhận biết khả năng tới được. Chẳng hạn dist[s]=0, còn dist[v]=-1 cho các đỉnh chưa được phát hiện.

Một quy ước khác là parent[s]=s. Cả hai đều dùng được nếu điều kiện dừng truy vết phù hợp. Bài này dùng parent[s]=-1 và dừng ngay khi đã thêm s vào đường.

## 3. Vì sao BFS tạo cây đường ngắn nhất?

Trong đồ thị không trọng số, mỗi cạnh đi thêm đúng một bước. BFS dùng queue để xử lý các đỉnh theo lớp khoảng cách không giảm.

Khởi tạo dist[s]=0. Khi đang xử lý u và gặp v chưa được phát hiện:

```cpp
dist[v] = dist[u] + 1;
parent[v] = u;
```

Đánh dấu v đã phát hiện **ngay khi đưa vào queue**, thường bằng chính dist[v] khác -1. Không chờ tới lúc lấy v ra mới đánh dấu, vì nhiều đỉnh cùng lớp có thể đồng thời đưa v vào queue.

Lần đầu phát hiện v là bằng số cạnh nhỏ nhất. Nếu tồn tại một đường ít cạnh hơn, đỉnh ngay trước v trên đường đó thuộc lớp sớm hơn và đã có cơ hội phát hiện v trước. Do đó không cần giảm lại dist hoặc đổi parent cho những đỉnh đã được phát hiện trong BFS chuẩn này.

Với mọi đỉnh v tới được và v khác s:

\[
\operatorname{dist}[v]
=
\operatorname{dist}[\operatorname{parent}[v]]+1.
\]

Đi theo parent làm khoảng cách giảm đúng 1 mỗi lần. Đây vừa là chứng minh truy vết kết thúc, vừa là điều kiện có thể dùng để tự kiểm tra dữ liệu.

### DFS có thể lưu parent nhưng không hứa đường ngắn nhất

Xét các cạnh:

```text
1 -- 2
2 -- 3
3 -- 4
1 -- 4
```

Nếu DFS đi theo nhánh `1,2,3,4`, parent tạo đường từ 1 tới 4 có ba cạnh. Trong đồ thị gốc có cạnh trực tiếp 1--4, nên khoảng cách ngắn nhất là một cạnh.

DFS vẫn cho một đường hợp lệ tới đỉnh được phát hiện. Nếu đề yêu cầu ít bước nhất trên đồ thị không trọng số, phải dùng BFS hoặc một lập luận riêng dựa trên cấu trúc đặc biệt, chẳng hạn đồ thị là cây.

Trên một cây, giữa hai đỉnh có duy nhất một đường đơn. Khi gốc cố định là s, đường cây cha từ s tới v chính là đường duy nhất đó, dù dựng bằng DFS hay BFS.

## 4. Truy vết: đi ngược rồi đảo

Giả sử đã BFS đầy đủ từ s và có dist, parent hợp lệ. Để khôi phục đường tới target:

1. Nếu dist[target]=-1, báo không có đường.
2. Bắt đầu ở target và thêm đỉnh hiện tại vào một vector.
3. Nếu đã tới s thì dừng; nếu chưa, chuyển sang parent của đỉnh hiện tại.
4. Đảo vector trước khi in.

Mã minh họa:

```cpp
vector<int> restorePath(int s, int target,
                        const vector<int>& dist,
                        const vector<int>& parent) {
    if (dist[target] == -1) {
        return {};
    }

    vector<int> path;
    for (int v = target; ; v = parent[v]) {
        path.push_back(v);
        if (v == s) {
            break;
        }
    }

    reverse(path.begin(), path.end());
    return path;
}
```

Hàm giả định s chính là nguồn dùng để tạo dist, parent, và các chỉ số đầu vào hợp lệ. Không truyền một nguồn khác vào rồi trông chờ parent tự tìm đường về nguồn mới.

### Số đỉnh khác số cạnh

Nếu đường chứa k đỉnh thì có k-1 cạnh. Vì vậy với BFS:

\[
\lvert\operatorname{path}\rvert
=
\operatorname{dist}[target]+1.
\]

Khi target=s, đường là `[s]`: một đỉnh, không có cạnh, khoảng cách 0. Không in đường rỗng cho truy vấn từ nguồn về chính nó.

### Đừng truy vết đỉnh chưa tới được

Nếu không kiểm tra dist trước, parent[target] có thể bằng -1 ngay bước đầu. Dùng -1 làm chỉ số mảng ở bước tiếp theo là truy cập sai. Kiểm tra khả năng tới được phải đứng trước vòng truy vết.

Nếu cần phát hiện lỗi trong quá trình tự kiểm thử, có thể kiểm tra mỗi bước có parent hợp lệ và dist giảm đúng 1. Nhưng lời giải không nên “sửa” một cây cha sai bằng cách cắt vòng sau n bước rồi in một đoạn đường dở dang.

## 5. Cạnh cha và đỉnh cha là hai thông tin khác nhau

Giả sử đầu vào có hai cạnh vô hướng riêng biệt cùng nối 2 và 5. Dãy đỉnh `2,5` không cho biết đã dùng cạnh nào.

Đánh số cạnh theo thứ tự nhập:

```cpp
struct Edge {
    int to;
    int id;
};
```

Hai mục kề của cùng một cạnh vô hướng dùng chung id. Khi phát hiện v qua cạnh e từ u:

```cpp
parent[v] = u;
parentEdge[v] = e.id;
```

Nếu đề chỉ cần dãy đỉnh, parent là đủ cho việc in. Nếu cần in id cạnh, cộng các thuộc tính gắn riêng với cạnh, hoặc kiểm tra đúng cạnh cụ thể đã chọn, parentEdge tránh phải tìm lại giữa các cạnh song song.

Để khôi phục dãy cạnh, đi ngược từ target tới s và thu parentEdge[v], rồi đảo dãy id. Không thêm parentEdge[s], vì nguồn không có cạnh cha. Số id cạnh thu được bằng dist[target] trong BFS không trọng số.

Cạnh tự nối không giúp phát hiện một đỉnh mới đã có dist. Cạnh song song cũng không tạo nhiều cha cho cùng đỉnh: sau lần phát hiện đầu, các lần xét sau thấy dist đã có và bỏ qua.

## 6. Bài toán hoàn chỉnh: một nguồn, nhiều truy vấn

Cho đồ thị vô hướng không trọng số gồm n đỉnh, m cạnh và nguồn cố định s. Cần trả lời q truy vấn trên đồ thị không thay đổi:

- `D v`: in số cạnh ít nhất từ s tới v; in -1 nếu không có đường.
- `P v`: in một đường ngắn nhất từ s tới v; in -1 nếu không có đường.

Đỉnh được đánh số từ 1 tới n. Cho phép cạnh song song và cạnh tự nối.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000,\qquad
1\le q\le200000.
\]

Tổng số đỉnh cần in trong tất cả các truy vấn P có đường đi không vượt 400000. Giới hạn tổng này cho phép kiểm soát kích thước đầu ra, không chỉ số lượng truy vấn.

### Dữ liệu vào

Dòng đầu chứa n, m, q, s. Mỗi dòng trong m dòng tiếp theo chứa u, v, biểu diễn cạnh vô hướng nối u và v. Tiếp theo là q dòng truy vấn như mô tả.

### Dữ liệu ra

Mỗi truy vấn tạo đúng một dòng:

- Với `D v`, in khoảng cách hoặc -1.
- Với `P v` không có đường, in -1.
- Với `P v` có đường, in số đỉnh k, sau đó là k đỉnh theo thứ tự từ s tới v trên cùng dòng.

Có thể in bất kỳ đường ngắn nhất nào. Không yêu cầu đường có thứ tự từ điển nhỏ nhất.

### Ví dụ

Dữ liệu vào:

```text
6 5 6 1
1 2
1 3
2 4
3 4
4 5
D 5
P 5
D 6
P 6
P 1
D 3
```

Một kết quả hợp lệ:

```text
3
4 1 2 4 5
-1
-1
1 1
1
```

Đỉnh 6 cô lập nên không tới được từ nguồn. Truy vấn P 1 in một đỉnh là nguồn 1. Đường `1,3,4,5` cũng là đáp án hợp lệ cho P 5.
## 7. Cài đặt C++17: tiền xử lý một lần, trả lời nhiều lần

```cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

struct Edge {
    int to;
    int id;
};

vector<int> restorePath(int source, int target,
                        const vector<int>& dist,
                        const vector<int>& parent) {
    if (dist[target] == -1) {
        return {};
    }

    vector<int> path;
    path.reserve(dist[target] + 1);

    for (int v = target; ; v = parent[v]) {
        path.push_back(v);
        if (v == source) {
            break;
        }
    }

    reverse(path.begin(), path.end());
    return path;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, queryCount, source;
    cin >> n >> m >> queryCount >> source;

    vector<vector<Edge>> graph(n + 1);
    for (int id = 1; id <= m; ++id) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back({v, id});
        graph[v].push_back({u, id});
    }

    vector<int> dist(n + 1, -1);
    vector<int> parent(n + 1, -1);
    vector<int> parentEdge(n + 1, -1);
    queue<int> pending;

    dist[source] = 0;
    pending.push(source);

    while (!pending.empty()) {
        int u = pending.front();
        pending.pop();

        for (const Edge& edge : graph[u]) {
            int v = edge.to;
            if (dist[v] != -1) {
                continue;
            }

            dist[v] = dist[u] + 1;
            parent[v] = u;
            parentEdge[v] = edge.id;
            pending.push(v);
        }
    }

    for (int i = 0; i < queryCount; ++i) {
        char type;
        int target;
        cin >> type >> target;

        if (type == 'D') {
            cout << dist[target] << '\n';
            continue;
        }

        // Theo de, loai con lai la 'P'.
        if (dist[target] == -1) {
            cout << -1 << '\n';
            continue;
        }

        vector<int> path = restorePath(source, target, dist, parent);
        cout << path.size();
        for (int vertex : path) {
            cout << ' ' << vertex;
        }
        cout << '\n';
    }

    return 0;
}
```

Trong bộ truy vấn hiện tại, chỉ parent được dùng để in. ParentEdge vẫn được lưu để xác định cạnh đã chọn; nếu không cần thông tin cạnh trong bài thực tế, có thể bỏ mảng này và trường id để giảm dữ liệu.

### Không chạy lại BFS cho mỗi truy vấn

Mọi truy vấn dùng cùng source và cùng tập cạnh. Một lần BFS đã tìm được khoảng cách và cha cho tất cả đỉnh tới được. Đích khác nhau chỉ làm thay đổi nơi bắt đầu truy vết.

Nếu chạy BFS lại q lần, thời gian có thể thành O(q(n+m)), dù mỗi câu hỏi chỉ yêu cầu một số hoặc một đường ngắn. Tiền xử lý đúng dữ liệu giúp tách phần duyệt đồ thị khỏi phần đọc và trả lời truy vấn.

### Vì sao gán parent bên trong nhánh chưa phát hiện?

Chỉ khi dist[v]=-1, ta mới tạo một đỉnh con trong cây BFS. Cả dist, parent và parentEdge được gán cùng một thời điểm trước khi đưa v vào queue.

Nếu gán parent[v]=u ngoài điều kiện đó, những cạnh quay về nguồn hoặc cạnh giữa hai đỉnh đã phát hiện có thể thay cha tùy tiện. Khi đó có thể xuất hiện vòng parent, parent của nguồn bị đổi hoặc quan hệ dist[parent[v]]+1=dist[v] bị phá.

Trong BFS không trọng số, không có lý do phải thay cha đã chọn chỉ vì gặp lại v ở một cạnh sau. Nếu đề có quy tắc chọn riêng giữa các đường ngắn nhất, phải thiết kế quy tắc đó rõ ràng, không cập nhật mọi lần gặp.

## 8. Chứng minh lời giải truy vấn

### Khoảng cách và cha được xác lập đúng

Queue của BFS xử lý các đỉnh theo lớp khoảng cách. Khi một đỉnh v được phát hiện từ u, dist[v]=dist[u]+1 là số cạnh nhỏ nhất từ nguồn tới v.

Mỗi đỉnh được phát hiện nhiều nhất một lần vì dist[v] được đổi từ -1 trước khi push. Mỗi đỉnh khác nguồn có đúng một parent, là đỉnh đứng trước nó trên đường đã dùng để phát hiện.

### Vòng truy vết kết thúc tại đúng nguồn

Xét target tới được. Nếu target không phải source, theo bất biến:

\[
\operatorname{dist}[\operatorname{parent}[target]]
=
\operatorname{dist}[target]-1.
\]

Mỗi lần theo parent, khoảng cách là một số nguyên không âm giảm đúng một đơn vị. Sau dist[target] lần, ta tới đỉnh có khoảng cách 0. Trong BFS một nguồn này, chỉ source có khoảng cách 0.

Vì vậy vòng không tạo chu trình và không đi qua chỉ số -1 trước khi tới source. Trường hợp target=source kết thúc ngay sau lần thêm đỉnh đầu tiên.

### Đường được in là hợp lệ và ngắn nhất

Mỗi bước parent[v]->v là một cạnh thật trong đầu vào. Vòng truy vết thu các cạnh này theo hướng từ đích về nguồn; đảo danh sách cho đường từ nguồn tới đích.

Số cạnh của đường bằng dist[target], đã là khoảng cách ít cạnh nhất. Vì vậy đường được in là ngắn nhất theo yêu cầu.

### Truy vấn không có đường được trả lời đúng

BFS từ source chỉ phát hiện các đỉnh tới được. Nếu dist[target]=-1 sau khi queue đã rỗng, không tồn tại đường từ source tới target. Lời giải in -1 và không thử truy vết từ dữ liệu cha chưa có.

## 9. Độ phức tạp cần tính cả số phần tử đầu ra

Dù đồ thị vô hướng lưu mỗi cạnh ở hai danh sách kề, tổng số mục kề chỉ là 2m, nên một lần BFS có thời gian O(n+m). Bộ nhớ đồ thị và các mảng cũng là O(n+m).

Với từng truy vấn:

- Truy vấn D: O(1).
- Truy vấn P không có đường: O(1).
- Truy vấn P có đường chứa k đỉnh: O(k) để truy vết, đảo và in; bộ nhớ tạm O(k).

Gọi L là tổng số đỉnh được in trong tất cả các truy vấn P có đường. Tổng thời gian là:

\[
O(n+m+q+L).
\]

Bộ nhớ tạm cho một đường không vượt O(n). Vector path được dùng riêng cho từng truy vấn, không cần giữ mọi đường đã in, nên tổng bộ nhớ vẫn O(n+m).

Không thể hứa trả lời truy vấn **in nguyên đường** trong O(1) khi đường có thể dài. Chỉ riêng việc xuất k số đã cần công việc theo k. Cận O(1) phù hợp với truy vấn khoảng cách hoặc thông tin tóm tắt đã lưu.

### Vì sao không lưu sẵn một vector đường cho mọi đỉnh?

Xét đồ thị là chuỗi từ source qua n đỉnh. Đường tới đỉnh thứ i có i đỉnh. Nếu sao chép toàn bộ các đường, tổng số phần tử là:

\[
1+2+\cdots+n=\frac{n(n+1)}{2}=O(n^2).
\]

Lưu parent chỉ dùng O(n) nhưng vẫn chia sẻ được mọi đoạn đường chung. Truy vấn nào cần in thì mới dựng riêng đường đó.

Nếu nhiều lần hỏi cùng một đường rất dài, tổng đầu ra vẫn lớn dù có bộ nhớ đệm. Cache không làm biến mất chi phí xuất dữ liệu; trong bài này giới hạn L trực tiếp kiểm soát điều đó.

## 10. Thêm nhãn thành phần cho đồ thị vô hướng

Mảng dist từ một nguồn không trả lời được “hai đỉnh bất kỳ u, v có liên thông không” khi cả hai đều không tới được từ nguồn.

Ví dụ source=1, đồ thị có các thành phần `{1,2}`, `{3,4}`, `{5}`. Dist[3], dist[4], dist[5] đều là -1, nhưng 3 liên thông với 4 và không liên thông với 5.

Để trả lời nhiều truy vấn liên thông trên đồ thị vô hướng tĩnh, duyệt toàn đồ thị. Mỗi lần chọn một gốc chưa có nhãn, tạo một component id mới và gán cùng id cho mọi đỉnh tìm được từ gốc đó.

Mã phác thảo dùng BFS:

```cpp
vector<int> component(n + 1, -1);
int componentCount = 0;

for (int start = 1; start <= n; ++start) {
    if (component[start] != -1) {
        continue;
    }

    queue<int> pending;
    component[start] = componentCount;
    pending.push(start);

    while (!pending.empty()) {
        int u = pending.front();
        pending.pop();

        for (const Edge& edge : graph[u]) {
            int v = edge.to;
            if (component[v] != -1) {
                continue;
            }
            component[v] = componentCount;
            pending.push(v);
        }
    }

    ++componentCount;
}
```

Sau tiền xử lý O(n+m), u và v liên thông khi và chỉ khi component[u]==component[v], trả lời O(1).

Có thể lưu thêm componentSize[id] bằng cách đếm mỗi đỉnh được nhận vào thành phần. Sau đó truy vấn số đỉnh trong thành phần của u là componentSize[component[u]].

### Nhãn thành phần không chứa khoảng cách giữa mọi cặp

Cùng component chỉ bảo đảm tồn tại một đường. Nó không cho biết đường ngắn nhất dài bao nhiêu hoặc đường đó đi qua đỉnh nào.

Nếu đồng thời lưu parent cho một cây của mỗi thành phần, ta có một số đường trên cây đó. Chúng có thể là đường hợp lệ trong đồ thị gốc nhưng không nhất thiết là đường ngắn nhất giữa hai đỉnh bất kỳ.

### Không áp dụng nhãn này cho liên thông mạnh có hướng

Trong đồ thị có hướng, cạnh 1->2 cho phép đi từ 1 tới 2 nhưng không bảo đảm đi từ 2 tới 1. Một lượt BFS từ 1 có thể gán cùng nhãn cho cả hai, song chúng không thuộc cùng thành phần liên thông mạnh.

Nếu đề hỏi liên thông mạnh, cần thuật toán thích hợp như Kosaraju hoặc Tarjan. Nếu đề hỏi liên thông yếu, phải duyệt đồ thị khi bỏ hướng cạnh. Cần xác định quan hệ trước khi chọn cách tạo nhãn.

## 11. Độ sâu, thời điểm vào và thời điểm ra của DFS

Đối với nhiều truy vấn trên **cây duyệt**, ta còn có thể lưu:

- parent[u]: cha trong cây DFS.
- depth[u]: số cạnh từ gốc cây DFS tới u.
- tin[u]: số thứ tự khi bắt đầu vào u.
- tout[u]: ranh giới kết thúc vùng cây con của u theo quy ước được chọn.
- root[u]: gốc của cây DFS chứa u, nếu duyệt một rừng.

Depth của DFS là độ sâu trên cây DFS. Trên đồ thị có chu trình, nó không tự bằng khoảng cách ngắn nhất từ gốc.

### Một quy ước khoảng nửa mở

Dùng timer bắt đầu từ 0 và chỉ tăng khi **vào một đỉnh mới**:

```text
khi vao u:
    tin[u] = timer
    timer = timer + 1

sau khi da duyet xong moi con DFS cua u:
    tout[u] = timer
```

Khi đó các đỉnh thuộc cây con DFS của u có chỉ số vào nằm trong khoảng:

\[
[\operatorname{tin}[u],\operatorname{tout}[u]).
\]

Độ dài khoảng bằng số đỉnh trong cây con, tính cả u:

\[
\operatorname{subtreeSize}[u]
=
\operatorname{tout}[u]-\operatorname{tin}[u].
\]

Đây là quy ước chỉ đếm sự kiện vào, không phải quy ước tăng timer ở cả lúc vào lẫn lúc ra. Nếu chọn quy ước khác, phải đổi công thức tương ứng.

### Ví dụ một cây có gốc 1

Các cạnh cây:

```text
1 -- 2
1 -- 3
2 -- 4
2 -- 5
3 -- 6
```

Nếu DFS duyệt các con theo thứ tự 2 trước 3, 4 trước 5, thứ tự vào là `[1,2,4,5,3,6]`.

| Đỉnh | parent | depth | tin | tout |
|---:|---:|---:|---:|---:|
| 1 | -1 | 0 | 0 | 6 |
| 2 | 1 | 1 | 1 | 4 |
| 3 | 1 | 1 | 4 | 6 |
| 4 | 2 | 2 | 2 | 3 |
| 5 | 2 | 2 | 3 | 4 |
| 6 | 3 | 2 | 5 | 6 |

Cây con của 2 chứa 2,4,5, tương ứng các chỉ số vào 1,2,3 trong đoạn [1,4). Vì vậy kích thước là 4-1=3.

Đỉnh 3 không thuộc cây con 2 vì tin[3]=4 bằng cận phải bị loại khỏi đoạn. Sự khác nhau giữa dấu `<` và `<=` ở cận phải là cần thiết.

### Điều kiện tổ tiên

Theo quy ước trên, u là tổ tiên của v trong rừng DFS, tính cả trường hợp u=v, khi:

\[
\operatorname{tin}[u]\le\operatorname{tin}[v]
<\operatorname{tout}[u].
\]

Nếu muốn tổ tiên thực sự, thêm u!=v. Khi lưu root hoặc component cho rừng vô hướng, có thể kiểm tra chúng cùng gốc trước để thể hiện rõ phạm vi truy vấn.

DFS hoàn tất toàn bộ cây con trước khi chuyển sang nhánh anh em. Do đó không có đỉnh ngoài cây con được chen vào giữa các số thứ tự vào của cây con, giải thích vì sao biểu diễn bằng một đoạn liên tiếp là đúng.
## 12. Muốn lưu tout đúng, DFS lặp phải giữ thời điểm thoát

Một stack chứa đỉnh chờ có thể đủ để tìm mọi đỉnh tới được, nhưng không tự ghi thời điểm toàn bộ cây con đã được duyệt xong. Nếu pop u rồi lập tức coi u đã thoát trong khi các con còn chờ, tout[u] sẽ sai.

Cách trực tiếp là mô phỏng mỗi lời gọi bằng một khung giữ đỉnh và chỉ số cạnh tiếp theo. Đoạn sau minh họa một lần tiền xử lý DFS độc lập trên đồ thị vô hướng, dùng kiểu Edge của mã trước:

```cpp
struct Frame {
    int vertex;
    int nextEdge;
};

vector<int> dfsParent(n + 1, -1);
vector<int> dfsParentEdge(n + 1, -1);
vector<int> depth(n + 1, 0);
vector<int> tin(n + 1, -1);
vector<int> tout(n + 1, -1);
vector<int> root(n + 1, -1);
vector<int> entryOrder;
entryOrder.reserve(n);

vector<Frame> callStack;
callStack.reserve(n);
int timer = 0;

for (int start = 1; start <= n; ++start) {
    if (tin[start] != -1) {
        continue;
    }

    root[start] = start;
    tin[start] = timer++;
    entryOrder.push_back(start);
    callStack.push_back({start, 0});

    while (!callStack.empty()) {
        int u = callStack.back().vertex;

        if (callStack.back().nextEdge ==
            static_cast<int>(graph[u].size())) {
            tout[u] = timer;
            callStack.pop_back();
            continue;
        }

        int index = callStack.back().nextEdge;
        ++callStack.back().nextEdge;
        Edge edge = graph[u][index];
        int v = edge.to;

        if (edge.id == dfsParentEdge[u] || tin[v] != -1) {
            continue;
        }

        dfsParent[v] = u;
        dfsParentEdge[v] = edge.id;
        depth[v] = depth[u] + 1;
        root[v] = root[u];
        tin[v] = timer++;
        entryOrder.push_back(v);
        callStack.push_back({v, 0});
    }
}
```

Các biến n và graph ở đây được giả định đã có. Đây là phần tiền xử lý DFS cho các truy vấn trên rừng DFS, không thay thế BFS trong bài yêu cầu đường ngắn nhất.

Mảng dfsParent được đặt tên riêng để tránh dùng nhầm với parent của BFS. Không lấy depth của cây DFS rồi kết hợp với parent của BFS như thể chúng thuộc cùng một cấu trúc.

Với mỗi khung, chỉ số cạnh được tăng trước khi push con. Khung cha vẫn nằm trong stack trong lúc duyệt con. Tout chỉ được ghi khi không còn cạnh cần xét và mọi lời gọi con đã kết thúc. Nhờ vậy khoảng [tin,tout) thực sự bao trùm toàn bộ cây con.

Đoạn mã không cần phân biệt đỉnh đang xử lý và đỉnh đã hoàn tất vì mục tiêu là dựng rừng và các khoảng cây con, không phải kiểm tra chu trình. Nếu muốn phát hiện chu trình hoặc phân loại cạnh, phải lưu thêm trạng thái thích hợp theo hướng cạnh và mục tiêu của thuật toán.

Với n rất lớn, cách dùng khung tường minh cũng tránh phụ thuộc độ sâu ngăn xếp đệ quy của môi trường. Nó vẫn cần O(n) khung trong trường hợp cây là một chuỗi dài.

### Vì sao dùng id cạnh cha?

Trong đồ thị vô hướng, hai mục kề của cạnh vừa đi xuống có cùng id. Bỏ đúng id đó biểu diễn việc không xem lại chính cạnh cha theo hướng ngược.

Đối với việc chỉ dựng rừng, kiểm tra tin[v] đã có cũng ngăn thăm lại. Nhưng lưu id riêng vẫn hữu ích khi cần mở rộng xử lý cạnh và tránh gộp mọi cạnh song song tới cha thành một cạnh duy nhất. Không suy ra rằng đoạn dựng rừng trên đã là thuật toán tìm cầu hoặc điểm khớp; các bài đó cần thêm thông tin như low.

## 13. Dùng thứ tự vào để phục vụ truy vấn cây con

Từ entryOrder, tạo mảng phẳng A với:

\[
A[\operatorname{tin}[u]]=\operatorname{value}[u].
\]

Mọi giá trị thuộc cây con DFS của u nằm liên tiếp trong đoạn [tin[u],tout[u]). Nếu value của các đỉnh không đổi, có thể dựng tổng tiền tố:

\[
\operatorname{prefix}[0]=0,
\qquad
\operatorname{prefix}[i+1]
=\operatorname{prefix}[i]+A[i].
\]

Tổng giá trị của cây con u là:

\[
\operatorname{prefix}[\operatorname{tout}[u]]
-
\operatorname{prefix}[\operatorname{tin}[u]].
\]

Sau khi có thứ tự DFS, tiền xử lý tổng tiền tố mất O(n), mỗi truy vấn tổng cây con mất O(1). Nếu tổng có thể vượt phạm vi int, dùng kiểu rộng hơn, chẳng hạn long long, theo giới hạn của đề.

Nếu giá trị đỉnh được cập nhật, mảng prefix cũ không còn đúng. Có thể kết hợp cùng cách làm phẳng cây với cấu trúc hỗ trợ cập nhật và truy vấn đoạn, nhưng đó là phần xử lý dữ liệu bổ sung, không phải điều mà bản thân DFS tự cung cấp.

### Cây con DFS không phải một thành phần của đồ thị sau mọi phép xóa

Trên đồ thị có chu trình, có thể tồn tại cạnh ngoài cây nối một đỉnh trong cây con với tổ tiên bên ngoài. Do đó không thể chỉ nhìn [tin,tout) rồi kết luận bỏ cạnh cha sẽ tách đúng cây con đó khỏi phần còn lại.

Khoảng DFS mô tả cây duyệt. Muốn trả lời quan hệ sau khi xóa cạnh hoặc đỉnh trong đồ thị gốc cần thêm lập luận và thuật toán tương ứng.

### Quan hệ tổ tiên khác quan hệ tới được

Xét đồ thị có hướng:

```text
1 -> 2
1 -> 3
3 -> 2
```

DFS từ 1 có thể duyệt xong 2 rồi mới vào 3. Đỉnh 2 không thuộc cây con của 3, nhưng từ 3 vẫn có đường trực tiếp tới 2.

Vì vậy kiểm tra tin[3] <= tin[2] < tout[3] trả về false là đúng cho câu hỏi tổ tiên, nhưng không trả lời câu hỏi có đường 3 tới 2 hay không.

Ở chiều thuận, một tổ tiên trong cây DFS có đường theo các cạnh cây tới hậu duệ. Song chiều ngược lại không đúng trên đồ thị tổng quát. Phải giữ nguyên tên và ý nghĩa của truy vấn khi sử dụng thông tin đã lưu.

## 14. Truy vấn giữa hai đỉnh bất kỳ cần dữ liệu khác

### Đồ thị tổng quát, nhiều nguồn khác nhau

Dist và parent tạo từ s chỉ mô tả đường từ s. Một cách trực tiếp với các truy vấn có nhiều nguồn là nhóm truy vấn theo nguồn, chạy BFS cho từng nguồn phân biệt rồi trả lời nhóm tương ứng.

Nếu có k nguồn phân biệt, thời gian phần duyệt có thể tới O(k(n+m)). Cách này chỉ phù hợp khi ràng buộc cho phép. Không khẳng định rằng tiền xử lý một BFS trả lời được mọi truy vấn khoảng cách cặp đỉnh.

Lưu toàn bộ khoảng cách từ mọi nguồn còn có thể cần O(n^2) bộ nhớ. Với n tới 200000, đây không phải lựa chọn có thể áp dụng chỉ vì số truy vấn lớn.

Nếu rất nhiều truy vấn hỏi từ các đỉnh khác nhau **tới cùng một đích t** trên đồ thị có hướng, có thể đảo hướng mọi cạnh rồi BFS một lần từ t. Khoảng cách từ t tới u trong đồ thị đảo bằng khoảng cách từ u tới t trong đồ thị gốc.

Với cách này, parent của BFS trên đồ thị đảo có thể được lần từ u về t để tạo đường theo hướng gốc. Cần kiểm tra hướng truy vết thay vì áp dụng máy móc thao tác đảo đường của bài một nguồn thông thường.

### Cây hoặc rừng

Nếu đồ thị gốc là cây, có thể dùng parent, depth và tổ tiên chung gần nhất, thường gọi là LCA, để trả lời nhiều câu hỏi giữa u và v.

Gọi a là LCA(u,v) theo gốc đã chọn. Khoảng cách theo số cạnh trên cây là:

\[
\operatorname{depth}[u]+\operatorname{depth}[v]
-2\operatorname{depth}[a].
\]

Một cách tìm a đơn giản là nâng đỉnh sâu hơn lên bằng cha cho tới khi hai độ sâu bằng nhau, rồi nâng cả hai cho tới khi trùng. Nó có thể mất O(n) mỗi truy vấn trên một chuỗi dài. Muốn nhiều truy vấn nhanh hơn cần tiền xử lý tổ tiên, chẳng hạn nâng nhị phân, theo ràng buộc bài.

Để in đường cây u tới v, thu đoạn u lên a, rồi ghép đoạn a xuống v bằng cách đảo phần thu từ v lên a. Chỉ in a một lần. Dù tìm LCA nhanh, việc in k đỉnh vẫn cần O(k).

Trên một đồ thị có thêm cạnh ngoài cây, công thức depth qua LCA chỉ cho độ dài trên **cây được chọn**. Nó không bảo đảm khoảng cách ngắn nhất trong đồ thị gốc vì một cạnh ngoài cây có thể tạo lối tắt.

### Đồ thị có trọng số

BFS không trọng số chỉ tối ưu số cạnh. Nếu trọng số là 0 hoặc 1, có thể dùng 0-1 BFS; với trọng số không âm tổng quát, có thể dùng Dijkstra theo ràng buộc phù hợp.

Trong những thuật toán có nới lỏng, parent phải được cập nhật **khi một khoảng cách thực sự được cải thiện**, không chỉ tại lần phát hiện đầu tiên như BFS chuẩn. Khi truy vết cạnh trọng số 0, dist không nhất thiết giảm nghiêm ngặt mỗi bước về cha; không dùng nguyên chứng minh giảm 1 của bài BFS.

Nếu cho phép thay cha khi khoảng cách bằng nhau, phải kiểm soát quy tắc đó, nhất là quanh chu trình trọng số 0. Mục tiêu chỉ chọn một đường thường không cần cập nhật theo dấu bằng. Các thuộc tính kết thúc và tính đúng của parent phải gắn với chính thuật toán tạo nó.

## 15. Phạm vi sử dụng và tính nhất quán của dữ liệu đã lưu

### Đồ thị đã thay đổi thì dữ liệu nào còn đúng?

Dist, parent, component, tin và tout đều được tính từ một tập cạnh tại một thời điểm cụ thể.

Nếu thêm hoặc xóa cạnh, đường cha cũ có thể không tồn tại nữa, một khoảng cách cũ có thể không tối ưu hoặc nhãn thành phần có thể không phản ánh liên thông hiện tại. Đừng coi các mảng đó tự cập nhật chỉ vì danh sách kề đã đổi.

Có bài cho phép xây dựng lại sau thay đổi, có bài cần cấu trúc dữ liệu động. Trong phạm vi bài này, các truy vấn dùng **đồ thị tĩnh** và cùng tiền xử lý đã hoàn tất.

### Không dùng phần kết quả chưa được bảo đảm

Nếu chỉ cần một đích trong BFS không trọng số, khoảng cách đã tối ưu ngay khi đích được phát hiện. Có thể dừng theo một hợp đồng phù hợp cho truy vấn đó.

Nhưng nếu dừng như vậy rồi nhận thêm truy vấn tới các đỉnh khác, dist=-1 có thể chỉ có nghĩa “chưa được duyệt tới”, không phải “không tồn tại đường”. Bài nhiều truy vấn với đích chưa biết trước nên chạy BFS đầy đủ như mã chính.

Nếu biết trước toàn bộ tập đích, có thể thiết kế điều kiện dừng khi các thông tin cần thiết đã được bảo đảm. Cần phân biệt việc không tìm thấy vì đã duyệt hết với việc chưa tìm thấy vì chủ động dừng.

### Quy tắc phá hòa phải xuất phát từ đề

Nếu đề cho phép bất kỳ đường ngắn nhất nào, thứ tự danh sách kề có thể quyết định parent và kết quả vẫn đúng. Không cần sắp xếp cạnh chỉ để khớp một ví dụ.

Nếu đề yêu cầu đường nhỏ nhất theo thứ tự từ điển, cần chứng minh một quy tắc duyệt và chọn cha đáp ứng yêu cầu đó. Việc tự chọn cha có số hiệu nhỏ hơn mỗi lần gặp không tự bảo đảm toàn bộ dãy đường nhỏ nhất.

Sắp xếp danh sách kề cũng có chi phí tiền xử lý; không đưa thêm thao tác này rồi giữ nguyên một cận O(n+m) mà không phân tích.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ lưu visited nhưng cuối bài cần in đường | Không có thông tin bước trước | Lưu parent khi phát hiện hoặc nới lỏng đúng thời điểm |
| Gán parent ở mọi cạnh gặp lại | Có thể đổi cha của nguồn hoặc tạo vòng | BFS chỉ gán trong nhánh đỉnh chưa phát hiện |
| Đánh dấu sau khi pop | Một đỉnh có thể bị đưa vào queue nhiều lần | Đánh dấu ngay khi push trong BFS không trọng số |
| Truy vết đỉnh không tới được | Có thể dùng -1 làm chỉ số | Kiểm tra dist trước |
| Không đảo danh sách thu được | In từ đích về nguồn | Đảo trước khi in đường một nguồn thông thường |
| In dist đỉnh là số đỉnh của đường | Sai một đơn vị | Số đỉnh bằng số cạnh cộng 1 |
| Dùng parent từ nguồn cũ cho nguồn mới | Dừng sai gốc hoặc đi sai đường | Giữ thông tin nguồn cùng kết quả tiền xử lý |
| Dùng cây DFS làm đường ngắn nhất tổng quát | Có thể chọn đường dài hơn | Dùng BFS với đồ thị không trọng số |
| Lưu một vector đường đầy đủ cho mỗi đỉnh | Có thể tốn O(n^2) | Chia sẻ tiền tố qua parent và chỉ dựng khi cần |
| Gọi mọi truy vấn P là O(1) | Bỏ chi phí truy vết và đầu ra | Tính tổng L số đỉnh được in |
| Dùng cùng nhãn BFS có hướng để kết luận liên thông mạnh | Nhầm quan hệ một chiều với hai chiều | Chọn thuật toán đúng với loại liên thông |
| Tăng timer ở hai mốc nhưng dùng công thức của một mốc | Kích thước cây con sai | Chọn một quy ước tin/tout và dùng nhất quán |
| Đặt tout ngay khi pop một đỉnh chờ chưa duyệt con | Khoảng cây con bị cắt sớm | Giữ khung DFS tới khi hết cạnh và con đã xong |
| Dùng cùng một parent cho BFS và DFS khác nhau | Mất dữ liệu của một phép duyệt | Đặt tên riêng hoặc chỉ lưu cấu trúc cần dùng |

## 17. Tự tạo ca kiểm thử cho truy vết và truy vấn

Các ca là độc lập, cạnh trong bảng là cạnh vô hướng của bài chính.

| Ca | Đồ thị và truy vấn | Điều cần đối chiếu |
|---|---|---|
| Một đỉnh | n=1, m=0, source=1; D 1, P 1 | Khoảng cách 0, đường gồm đúng một đỉnh |
| Đích cô lập | n=2, m=0, source=1; P 2 | In -1, không truy vết |
| Một cạnh | Cạnh 1--2, source=1; P 2 | Hai đỉnh, một cạnh |
| Đường dài | Chuỗi 1--2--...--n, source=1; P n | Đủ n đỉnh đúng thứ tự, không dùng truy vết đệ quy sâu |
| Có lối tắt | Cạnh 1--2, 2--3, 3--4, 1--4; D 4 | Khoảng cách 1, không lấy chiều sâu DFS là 3 |
| Hai đường ngắn nhất | Cạnh 1--2, 1--3, 2--4, 3--4; P 4 | Chấp nhận một trong hai đường có hai cạnh |
| Hai đỉnh đều ngoài nguồn | Các thành phần {1,2}, {3,4}, {5}; source=1 | Dist không đủ phân biệt 3 với 4 và 5; component thì đủ |
| Cạnh song song | Hai cạnh 1--2 có id khác nhau | Đường đỉnh đúng; parentEdge xác định được một id thật |
| Tự nối | Cạnh 1--1 và 1--2 | Parent của nguồn không bị đổi, P 2 kết thúc bình thường |
| Truy vấn lặp | Hỏi P v nhiều lần | Không làm đổi parent; mỗi lần in đường hợp lệ |
| Nhiều truy vấn khoảng cách | Đồ thị lớn, nhiều D v | Không chạy lại BFS cho từng câu |

### Kiểm tra đường được in theo tính chất

Khi đề cho phép nhiều đáp án, kiểm tra:

1. Dãy có đúng số đỉnh đã báo.
2. Đỉnh đầu là source, đỉnh cuối là target.
3. Mọi cặp đỉnh liên tiếp có cạnh phù hợp trong đầu vào.
4. Số cạnh của đường bằng khoảng cách ngắn nhất tham chiếu.

Nếu có id cạnh, kiểm tra id đó nối đúng cặp đỉnh liên tiếp. Với đồ thị có hướng, kiểm tra cả hướng, không chỉ việc hai số hiệu cùng xuất hiện ở một cạnh.

Đừng yêu cầu dãy đỉnh trùng duy nhất một đường mẫu khi có nhiều đường ngắn nhất. Thay thứ tự cạnh đầu vào có thể đổi parent mà không đổi khoảng cách.

### Kiểm tra các bất biến sau BFS đầy đủ

Có thể tự đối chiếu:

- Dist[source]=0 và parent[source]=-1 theo quy ước bài.
- Mỗi v tới được khác nguồn có parent hợp lệ và dist[parent[v]]+1=dist[v].
- ParentEdge[v] là một cạnh thật giữa parent[v] và v nếu có lưu id.
- Với mỗi cạnh vô hướng có hai đầu tới được, chênh lệch hai khoảng cách không vượt 1.
- Nếu một đầu của một cạnh vô hướng tới được từ source thì đầu kia cũng tới được sau một lượt BFS đầy đủ.

Các điều kiện này giúp phát hiện dữ liệu cha và khoảng cách không nhất quán. Để đối chiếu tính tối ưu độc lập trên đồ thị nhỏ, có thể tính khoảng cách mọi cặp bằng Floyd–Warshall rồi so hàng tương ứng với source. Khi khởi tạo, dùng khoảng cách 0 trên đường chéo, 1 cho cạnh nối hai đỉnh khác nhau và vô cực cho cặp chưa có đường; không để cạnh tự nối ghi đè số 0 trên đường chéo thành 1.

### Kiểm tra tin/tout bằng cây dễ quan sát

Dùng cây hình sao, chuỗi dài, cây có hai nhánh và rừng nhiều thành phần. Với quy ước [tin,tout), cần có:

- Tin là hoán vị từ 0 tới n-1 sau khi duyệt hết rừng.
- Tout[u] > tin[u] với mọi đỉnh.
- Lá có tout[u]=tin[u]+1.
- Khoảng của hai nhánh anh em không giao nhau.
- Khoảng của cha bao trùm khoảng của con.
- Mỗi gốc có độ dài khoảng bằng số đỉnh trong cây của nó.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Vì sao parent không đủ để biết đỉnh nào không tới được?

Theo quy ước parent[s]=-1, nguồn cũng có cùng giá trị cha như một đỉnh chưa phát hiện. Dist hoặc visited mới phân biệt được hai trường hợp.

### Câu 2. Vì sao truy vết bằng BFS không tạo vòng?

Với mỗi đỉnh khác nguồn, đi về cha làm dist giảm đúng 1. Khoảng cách là số nguyên không âm nên không thể quay lại một đỉnh cũ; cuối cùng tới source.

### Câu 3. Đường từ s tới chính s có bao nhiêu đỉnh và cạnh?

Một đỉnh và không có cạnh. Khoảng cách là 0, đường in ra là [s].

### Câu 4. Parent của DFS có dùng để in đường được không?

Có thể in một đường trong cây DFS từ gốc tới đỉnh được phát hiện. Trên đồ thị tổng quát, nó không hứa ít cạnh nhất. Nếu đồ thị là cây thì đường đơn là duy nhất.

### Câu 5. Một BFS từ s có trả lời khoảng cách u tới v bất kỳ được không?

Không. Nó cho khoảng cách từ s. Muốn truy vấn các nguồn khác cần khai thác thêm cấu trúc, chạy thêm tiền xử lý hoặc dùng thuật toán khác theo ràng buộc.

### Câu 6. Vì sao truy vấn in đường không phải O(1) sau tiền xử lý?

Vì đường có thể chứa k đỉnh và riêng việc xuất k số đã cần thời gian theo k. Parent giảm bộ nhớ lưu đường, không xóa chi phí đầu ra.

### Câu 7. Tin/tout có trả lời mọi câu hỏi tới được trên đồ thị có hướng không?

Không. Chúng trả lời quan hệ cây con hoặc tổ tiên trong rừng DFS theo quy ước đã chọn. Một cạnh ngoài cây có thể tạo đường tới một đỉnh nằm ngoài khoảng cây con.

### Câu 8. Vì sao cần lưu parentEdge khi có cạnh song song?

Hai cạnh khác nhau có thể cùng nối một cặp đỉnh. Parent chỉ nhận diện đỉnh trước; parentEdge xác định cạnh cụ thể, cần thiết khi truy vấn yêu cầu id hoặc thuộc tính riêng của cạnh.

### Câu 9. Có thể dùng kết quả cũ sau khi thêm một cạnh không?

Không thể mặc định như vậy. Cạnh mới có thể làm khoảng cách ngắn hơn hoặc nhập hai thành phần. Cần tính lại hoặc có phương pháp duy trì dữ liệu phù hợp với cập nhật.

### Câu 10. Tout[u]-tin[u] luôn bằng số đỉnh cây con không?

Đúng với quy ước timer chỉ tăng khi vào đỉnh và tout ghi timer sau khi hoàn tất cây con như trong bài. Nếu dùng timer tăng ở cả lúc vào lẫn lúc ra, không áp dụng nguyên công thức này.

Một phép duyệt hữu ích cho nhiều truy vấn cần lưu đúng bằng chứng của kết quả: khoảng cách cho số bước, parent cho lựa chọn đường, id cạnh cho bước đi cụ thể, nhãn thành phần cho liên thông và khoảng DFS cho cây con. Khi giữ rõ nguồn, đồ thị và phép duyệt đã tạo từng mảng, ta có thể dùng lại kết quả mà vẫn biết chính xác mỗi truy vấn được bảo đảm đến đâu.