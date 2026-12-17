# Tìm cầu và đỉnh khớp bằng thời điểm duyệt và low link

Trong một đồ thị vô hướng, có những cạnh hoặc đỉnh mà chỉ cần bỏ đi sẽ làm các vùng đang liên thông bị tách ra. Tìm riêng từng đối tượng rồi duyệt lại đồ thị là cách dễ nghĩ, nhưng có thể quá chậm khi số đỉnh và cạnh lớn.

DFS cho phép tìm mọi cầu và đỉnh khớp trong O(n+m) bằng hai thông tin:

- `tin[u]`: thời điểm bắt đầu thăm đỉnh u.
- `low[u]`: thời điểm sớm nhất mà cây con DFS của u có thể chạm tới bằng đường đi xuống theo cạnh cây rồi dùng nhiều nhất một cạnh ngược phù hợp.

Ý nghĩa thực tế là: nhánh dưới u có một đường vòng quay về phía trên hay phải phụ thuộc vào đúng cạnh hoặc đỉnh nối nó với phần còn lại?

Hai điều kiện giống nhau về hình thức nhưng khác bản chất:

\[
\text{cạnh cây }u-v\text{ là cầu}
\iff \operatorname{low}[v]>\operatorname{tin}[u],
\]

\[
\text{đỉnh không phải gốc }u\text{ là đỉnh khớp nếu có con DFS }v
\text{ với }\operatorname{low}[v]\ge\operatorname{tin}[u].
\]

Gốc DFS có quy tắc riêng: là đỉnh khớp khi có ít nhất hai **con trực tiếp trong cây DFS**. Bài học giải thích các điều kiện này, xây dựng cài đặt lặp có thể xử lý đồ thị lớn và làm rõ cách tránh lỗi ở đồ thị có cạnh song song hoặc cạnh tự nối.

## 1. Cầu và đỉnh khớp được định nghĩa trên đồ thị vô hướng

Gọi c(G) là số thành phần liên thông của đồ thị G.

### Cầu

Một cạnh e là cầu nếu bỏ riêng cạnh đó, giữ mọi đỉnh và mọi cạnh khác, làm số thành phần liên thông tăng:

\[
c(G-e)>c(G).
\]

Cạnh cầu là liên kết không có đường thay thế giữa hai đầu sau khi chính nó bị bỏ. Trong một cây, mọi cạnh đều là cầu. Trên một chu trình đơn, không cạnh nào là cầu vì còn đường vòng quanh phần còn lại của chu trình.

### Đỉnh khớp

Một đỉnh u là đỉnh khớp nếu bỏ u cùng tất cả các cạnh kề u làm số thành phần liên thông tăng:

\[
c(G-u)>c(G).
\]

Trên một đường gồm ít nhất ba đỉnh, các đỉnh ở giữa là đỉnh khớp, hai đầu không phải. Trong một tam giác, không có đỉnh khớp.

Một đỉnh cô lập không phải đỉnh khớp: bỏ nó làm số thành phần giảm một, không tăng. Với đồ thị chỉ có hai đỉnh nối bằng một cạnh, cạnh đó là cầu nhưng cả hai đỉnh đều không phải đỉnh khớp.

### Đồ thị ban đầu có thể không liên thông

Không yêu cầu c(G)=1. Ta xét số thành phần trước và sau thao tác trên toàn đồ thị, hoặc tương đương xét việc thành phần đang chứa đối tượng đó có bị tách thêm hay không.

Vì vậy phải bắt đầu một lượt DFS mới từ mỗi đỉnh chưa thăm. Mỗi gốc thuộc một cây riêng trong rừng DFS và có quy tắc đếm con riêng.

### Không áp dụng nguyên điều kiện cho đồ thị có hướng

Khái niệm cầu mạnh hoặc đỉnh khớp mạnh trên đồ thị có hướng liên quan đến thành phần liên thông mạnh và cần cách xử lý khác. Các công thức trong bài này dành cho **đồ thị vô hướng**.

Nếu đề cho cạnh có hướng mà ta tự thêm hai hướng rồi chạy thuật toán này, ta đã đổi bài toán. Trước tiên phải xác nhận loại liên thông mà đề hỏi.

## 2. Cây DFS và những cạnh không thuộc cây

Khi DFS tại u gặp một đỉnh v chưa thăm, cạnh u-v đưa ta xuống một lời gọi con. Nó là một cạnh cây DFS, và u là cha của v.

Một con trực tiếp khác với một đỉnh bất kỳ nằm sâu trong cây con. Trong chuỗi `1-2-3-4`, nếu gốc là 1 thì gốc chỉ có một con trực tiếp là 2, dù có ba hậu duệ.

Trong DFS vô hướng chuẩn, một cạnh không thuộc cây nối các đỉnh có quan hệ tổ tiên–hậu duệ, ngoài các trường hợp tự nối và hai mục biểu diễn cùng cạnh. Không có cạnh nối hai cây con anh em mà vẫn không làm DFS đi từ cây con thứ nhất sang cây con thứ hai trước khi nó trở thành một con độc lập.

Tính chất này là cơ sở để dùng các cạnh ngược về tổ tiên nhận biết đường vòng.

### Vì sao cây con anh em không có đường riêng nối qua nhau?

Giả sử DFS(u) đi vào cây con v trước, sau đó mới tạo cây con w. Nếu trong đồ thị có cạnh trực tiếp từ một đỉnh của cây con v tới một đỉnh của cây con w, DFS đã phát hiện nhánh w khi còn đang xử lý v. Khi đó w thuộc cây con v, không thể là con trực tiếp độc lập của u.

Đường giữa hai nhánh có thể tồn tại qua tổ tiên u hoặc phía trên, nhưng khi phân tích mất u, chính sự phụ thuộc đó cần được xét.

## 3. Thời điểm vào tin

Dùng timer bắt đầu từ 0. Khi lần đầu vào u:

```cpp
tin[u] = low[u] = timer++;
```

Các đỉnh chưa thăm có tin=-1. Không dùng 0 làm dấu chưa thăm vì đỉnh đầu tiên có thể có tin=0.

Tin nhỏ hơn có nghĩa được bắt đầu thăm sớm hơn, không nhất thiết có số hiệu nhỏ hơn. Trên một nhánh DFS, tổ tiên luôn có tin nhỏ hơn hậu duệ.

Tin là dữ liệu cố định sau khi đặt. Low được khởi tạo bằng tin rồi có thể giảm khi biết thêm đường vòng. Không thay tin[u] theo low hoặc dùng một mảng chung cho hai ý nghĩa.

Thay thứ tự duyệt hàng xóm có thể làm đổi tin, cây cha và các giá trị low cụ thể. Tập cầu và đỉnh khớp của cùng một đồ thị không được đổi theo thứ tự đó.

## 4. Định nghĩa low đủ chính xác để cập nhật

Low[u] là tin nhỏ nhất có thể đạt từ u bằng cách:

1. Đi xuống 0 hoặc nhiều cạnh cây DFS, luôn ở trong cây con u.
2. Sau đó dùng nhiều nhất một cạnh không thuộc cây đi ngược về một tổ tiên.

Cho phép không dùng cạnh ngược, nên luôn có low[u]<=tin[u]. Cạnh cây nối u với cha không được dùng ngược lại như một đường vòng; đó chính là liên kết đang cần kiểm tra.

Công thức cập nhật có ba nguồn:

\[
\operatorname{low}[u]
=\min\left(
\operatorname{tin}[u],
\min_{v\text{ là con DFS của }u}\operatorname{low}[v],
\min_{u-x\text{ là cạnh ngược}}\operatorname{tin}[x]
\right).
\]

### Gặp con DFS chưa thăm

Đi xuống v, chờ DFS(v) hoàn tất, rồi mới:

```cpp
low[u] = min(low[u], low[v]);
```

Low[v] lúc mới vào chỉ bằng tin[v], chưa phản ánh cạnh ngược từ các đỉnh sâu hơn. Nếu dùng nó để kết luận cầu trước khi duyệt xong cây con v, có thể báo sai.

### Gặp đỉnh đã thăm qua một cạnh khác cạnh cha

Cập nhật:

```cpp
low[u] = min(low[u], tin[v]);
```

Ở đây dùng tin[v], không tự thay bằng low[v]. Một cạnh u-v cho phép đi trực tiếp tới v; công thức low được định nghĩa theo nhiều nhất một cạnh ngược, không phải ghép tùy ý các đường vòng đã được tóm tắt ở v.

Trong cách cài không tách riêng cạnh về tổ tiên và cạnh tới hậu duệ đã thăm, phép min này vẫn đúng: hậu duệ có tin lớn hơn tin[u], nên không làm low[u] giảm. Cạnh tự nối cũng không làm giảm vì tin[v]=tin[u].

### Chỉ bỏ đúng cạnh cha, không bỏ mọi cạnh tới đỉnh cha

Đồ thị vô hướng lưu mỗi cạnh thành hai mục kề. Khi đi từ p xuống u bằng cạnh có id e, mục ngược từ u về p mang cùng id e cần được bỏ.

Nếu có một cạnh thứ hai cũng nối u với p, nó có id khác. Cạnh đó là đường thay thế khi bỏ cạnh e, nên phải được xét để low[u] có thể chạm tin[p].

Dùng `if (v == parent[u]) continue;` sẽ bỏ cả hai, có thể báo một cạnh song song là cầu. Dùng id cạnh để phân biệt đúng đối tượng vật lý trong đầu vào.

## 5. Điều kiện tìm cầu và ý nghĩa của dấu lớn hơn

Xét cạnh cây u-v, trong đó u là cha và v đã duyệt xong.

Nếu:

\[
\operatorname{low}[v]>\operatorname{tin}[u],
\]

không đỉnh nào trong cây con v có cạnh ngược tới u hoặc tổ tiên của u. Cạnh u-v là lối nối duy nhất từ cây con đó ra phần còn lại trong thành phần. Bỏ nó sẽ tách cây con v, nên nó là cầu.

Nếu low[v]<=tin[u], có một đường từ v đi trong cây con tới một đỉnh có cạnh ngược về u hoặc phía trên u. Ghép với phần cây thích hợp cho một đường thay thế qua hai phía của cạnh u-v. Cạnh không phải cầu.

### Trường hợp bằng nhau

Low[v]=tin[u] nghĩa cây con v có một cạnh khác quay về chính u, nhưng không chạm tổ tiên sớm hơn u. Cạnh u-v vẫn có đường thay thế và không phải cầu.

Do đó dùng `>=` để tìm cầu là sai. Nó sẽ nhận nhầm các cạnh nằm trong chu trình quay về đúng cha.

### Chỉ cạnh cây có thể là cầu

Một cạnh không thuộc cây có một đường cây nối hai đầu của nó. Bỏ riêng cạnh ngoài cây vẫn còn đường cây đó, nên nó không là cầu. Cạnh tự nối không nối hai vùng khác nhau, cũng không là cầu.

Chỉ cần kiểm tra low[v]>tin[u] cho mỗi cạnh cha–con sau khi con hoàn tất.

## 6. Điều kiện tìm đỉnh khớp và ý nghĩa của dấu lớn hơn hoặc bằng

Xét u **không phải gốc**. Vì có cha, ngoài cây con u vẫn có phần đồ thị ở phía trên u.

Nếu có một con DFS v với:

\[
\operatorname{low}[v]\ge\operatorname{tin}[u],
\]

cây con v không có đường ngược tới tổ tiên thực sự của u. Nó chỉ có thể quay tới u hoặc không quay về được tới mức u.

Khi bỏ đỉnh u cùng mọi cạnh kề, cả cạnh cây u-v lẫn các cạnh ngược quay về chính u đều mất. Cây con v bị tách khỏi phần chứa cha của u, nên u là đỉnh khớp.

Ngược lại, nếu mọi con v có low[v]<tin[u], từng cây con đều có đường tới một tổ tiên thực sự của u mà không dùng u. Khi bỏ u, các cây con vẫn nối được qua phía trên. U không phải đỉnh khớp.

### Vì sao bằng nhau khác với kiểm tra cầu?

Một cạnh ngược từ nhánh con về chính u giúp tránh phụ thuộc **một cạnh** u-v. Nhưng nếu bỏ cả **đỉnh** u, đường vòng về u cũng bị xóa.

Vì vậy low[v]=tin[u] đủ để u không phải gốc trở thành đỉnh khớp, nhưng không làm cạnh u-v thành cầu. Đây là sự khác nhau về đối tượng bị bỏ, không phải hai biến thể viết tùy ý của cùng một phép so sánh.

### Một đỉnh chỉ được liệt kê một lần

U có thể có nhiều con cùng thỏa điều kiện. Khi chỉ yêu cầu danh sách đỉnh khớp, dùng cờ isArticulation[u]=true. Không tăng số lượng đỉnh khớp một lần cho mỗi con rồi cộng thành nhiều bản sao của u.

## 7. Gốc DFS có điều kiện riêng

Gốc không có phía cha để làm phần đối chiếu. Dùng điều kiện của đỉnh không phải gốc sẽ dễ đánh dấu sai, vì tin của gốc là nhỏ nhất trong cây DFS và low của con không thể nhỏ hơn nó.

Quy tắc đúng:

\[
\text{gốc là đỉnh khớp}
\iff\text{có ít nhất hai con trực tiếp trong cây DFS}.
\]

- Không có con: gốc là đỉnh cô lập trong thành phần, bỏ nó không tách thêm thành phần.
- Có một con: mọi đỉnh còn lại trong thành phần nằm trong cùng cây con đó, vẫn liên thông qua các cạnh cây bên dưới sau khi bỏ gốc.
- Có ít nhất hai con: giữa hai cây con độc lập không có đường tránh gốc; nếu có, DFS đã gộp chúng thành một nhánh. Bỏ gốc tách chúng ra.

Số con DFS không bằng bậc của gốc. Trong một tam giác, gốc có hai hàng xóm nhưng có thể chỉ có một con DFS: hàng xóm thứ hai được phát hiện qua nhánh con thứ nhất.

Điều kiện cầu không cần trường hợp riêng cho gốc. Cạnh từ gốc tới con vẫn kiểm tra low[con]>tin[gốc] như mọi cạnh cây khác.
## 8. Theo dõi trường hợp low bằng tin của cha

Xét các cạnh vô hướng:

```text
1 -- 2
     |\
     | \
     3--4
```

Danh sách cạnh là 1-2, 2-3, 3-4, 4-2. DFS từ 1 đi theo thứ tự `1,2,3,4`:

| Đỉnh | Cha | tin | low sau khi hoàn tất |
|---:|---:|---:|---:|
| 1 | Không có | 0 | 0 |
| 2 | 1 | 1 | 1 |
| 3 | 2 | 2 | 1 |
| 4 | 3 | 3 | 1 |

Tại 4, cạnh 4-2 không phải cạnh cha nên low[4] giảm về tin[2]=1. Khi 4 hoàn tất, truyền 1 lên low[3]. Khi 3 hoàn tất:

- Low[3]=tin[2], nên cạnh 2-3 không phải cầu.
- Đỉnh 2 không phải gốc và có con 3 thỏa low[3]>=tin[2], nên 2 là đỉnh khớp.

Bỏ cạnh 2-3 vẫn đi từ 2 tới 3 bằng 2-4-3. Bỏ đỉnh 2 thì cả đường vòng qua 2 cũng mất, đỉnh 1 tách khỏi vùng {3,4}.

Cạnh 1-2 là cầu vì low[2]=1>tin[1]=0. Gốc 1 chỉ có một con nên không phải đỉnh khớp. Ví dụ này đồng thời cho thấy một cạnh là cầu không buộc cả hai đầu đều là đỉnh khớp.

## 9. Từ DFS đệ quy sang DFS lặp có thời điểm trở về

Cấu trúc đệ quy minh họa cho một đỉnh u:

```text
vào u:
    tin[u] = low[u] = timer++
    số con DFS = 0

    với mỗi cạnh e từ u tới v:
        nếu e là đúng cạnh cha của u:
            bỏ qua
        nếu v chưa thăm:
            đặt u là cha của v
            tăng số con DFS của u
            DFS(v)
            low[u] = min(low[u], low[v])
            kiểm tra cầu u-v
            nếu u không phải gốc:
                kiểm tra điều kiện đỉnh khớp theo con v
        ngược lại:
            low[u] = min(low[u], tin[v])

    nếu u là gốc:
        kiểm tra số con DFS >= 2
```

Điểm quan trọng là đoạn **sau DFS(v)**. Chỉ tại đó, low[v] đã nhận đủ thông tin của cây con.

Đồ thị chuỗi dài n đỉnh có thể tạo n lời gọi lồng nhau. Với n tới 200000, một bản lặp giữ khung xử lý giúp tránh phụ thuộc vào giới hạn ngăn xếp đệ quy của môi trường.

Dùng:

```cpp
struct Frame {
    int vertex;
    int nextEdge;
};
```

Khi một khung đã xét hết danh sách kề:

1. Pop khung u, coi như DFS(u) vừa trả về.
2. Nếu u là gốc, xét số con trực tiếp.
3. Nếu không, truyền low[u] lên cha p, kiểm tra cạnh p-u và điều kiện khớp cho p nếu p không phải gốc.

Khung cha còn trong stack trong khi con hoạt động. Không pop cha rồi push tất cả hàng xóm cùng lúc: cách đó không mô phỏng thời điểm trở về cần cho low.

## 10. Bài toán hoàn chỉnh

Cho đồ thị vô hướng có n đỉnh và m cạnh. Các đỉnh đánh số từ 1 tới n; cạnh thứ i trong đầu vào có id=i. Hãy tìm tất cả cạnh cầu và tất cả đỉnh khớp.

Cho phép nhiều cạnh nối cùng một cặp đỉnh và cạnh tự nối. Khi bỏ một cạnh, chỉ bỏ đúng id đó. Khi bỏ một đỉnh, bỏ đỉnh cùng mọi cạnh kề nó.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000.
\]

Đồ thị có thể không liên thông. Không có trọng số cạnh.

### Dữ liệu vào

Dòng đầu chứa n,m. Mỗi dòng trong m dòng tiếp theo chứa u,v, biểu diễn một cạnh vô hướng, với 1<=u,v<=n. Cạnh tự nối có u=v. Hai dòng giống nhau hoặc đảo hai đầu vẫn có thể là hai cạnh khác id.

### Dữ liệu ra

In bốn dòng:

1. Số cầu.
2. Các id cạnh cầu theo thứ tự tăng dần, hoặc một dòng rỗng nếu không có cầu.
3. Số đỉnh khớp.
4. Các số hiệu đỉnh khớp theo thứ tự tăng dần, hoặc một dòng rỗng nếu không có.

Báo id cạnh thay vì chỉ hai đầu giúp tránh nhập nhằng khi có cạnh song song. Với bài này, cạnh song song riêng lẻ không thể là cầu nếu vẫn còn một cạnh khác cùng nối hai đầu.

### Ví dụ

Dữ liệu vào:

```text
7 7
1 2
2 3
3 4
4 2
2 5
5 6
6 5
```

Kết quả:

```text
2
1 5
2
2 5
```

Cạnh id 1 nối 1-2 và cạnh id 5 nối 2-5 là cầu. Các cạnh của tam giác 2-3-4 không là cầu. Hai dòng cuối là hai cạnh song song giữa 5 và 6; bỏ một cạnh vẫn còn cạnh kia nối chúng.

Đỉnh 2 là đỉnh khớp do nó nối các vùng chứa 1, chứa 3,4 và chứa 5,6. Đỉnh 5 là đỉnh khớp: bỏ nó làm 6 tách khỏi vùng chứa 1,2,3,4. Đỉnh 7 cô lập không phải đỉnh khớp.

## 11. Cài đặt C++17 bằng khung DFS

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Edge {
    int to;
    int id;
};

struct Frame {
    int vertex;
    int nextEdge;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<Edge>> graph(n + 1);
    for (int id = 1; id <= m; ++id) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back({v, id});
        graph[v].push_back({u, id});
    }

    vector<int> tin(n + 1, -1);
    vector<int> low(n + 1, -1);
    vector<int> parent(n + 1, -1);
    vector<int> parentEdge(n + 1, -1);
    vector<int> childCount(n + 1, 0);
    vector<char> isBridge(m + 1, false);
    vector<char> isArticulation(n + 1, false);

    vector<Frame> callStack;
    callStack.reserve(n);
    int timer = 0;

    for (int start = 1; start <= n; ++start) {
        if (tin[start] != -1) {
            continue;
        }

        tin[start] = low[start] = timer++;
        callStack.push_back({start, 0});

        while (!callStack.empty()) {
            int u = callStack.back().vertex;

            if (callStack.back().nextEdge ==
                static_cast<int>(graph[u].size())) {
                callStack.pop_back();
                int p = parent[u];

                if (p == -1) {
                    isArticulation[u] = (childCount[u] >= 2);
                } else {
                    low[p] = min(low[p], low[u]);

                    if (low[u] > tin[p]) {
                        isBridge[parentEdge[u]] = true;
                    }

                    if (parent[p] != -1 && low[u] >= tin[p]) {
                        isArticulation[p] = true;
                    }
                }
                continue;
            }

            int edgeIndex = callStack.back().nextEdge;
            ++callStack.back().nextEdge;
            Edge edge = graph[u][edgeIndex];
            int v = edge.to;

            if (edge.id == parentEdge[u]) {
                continue;
            }

            if (tin[v] == -1) {
                parent[v] = u;
                parentEdge[v] = edge.id;
                ++childCount[u];
                tin[v] = low[v] = timer++;
                callStack.push_back({v, 0});
            } else {
                low[u] = min(low[u], tin[v]);
            }
        }
    }

    vector<int> bridges;
    for (int id = 1; id <= m; ++id) {
        if (isBridge[id]) {
            bridges.push_back(id);
        }
    }

    vector<int> articulationVertices;
    for (int u = 1; u <= n; ++u) {
        if (isArticulation[u]) {
            articulationVertices.push_back(u);
        }
    }

    cout << bridges.size() << '\n';
    for (int i = 0; i < static_cast<int>(bridges.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << bridges[i];
    }
    cout << '\n';

    cout << articulationVertices.size() << '\n';
    for (int i = 0; i < static_cast<int>(articulationVertices.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << articulationVertices[i];
    }
    cout << '\n';
    return 0;
}
```

### Không giữ tham chiếu qua thao tác push

Mã chép số hiệu u và chỉ số cạnh ra biến riêng, tăng nextEdge của khung u trước khi push con. Không giữ `Frame&` rồi dùng tiếp sau push_back, vì vector có thể cấp phát lại vùng nhớ và làm tham chiếu cũ mất hiệu lực.

Reserve(n) hạn chế cấp phát theo độ sâu tối đa, nhưng cách truy cập không cần dựa vào việc tham chiếu qua push còn hợp lệ.

### Truyền low vào đúng thời điểm

Khi khung u hết cạnh, các con của u đã được pop trước đó và đã truyền low về u. Các cạnh ngược trực tiếp của u cũng đã được đọc. Low[u] lúc này mới hoàn chỉnh.

Ngay sau khi pop u, parent[u] vẫn giữ đỉnh cha. Truyền low[u] về cha rồi kiểm tra các điều kiện từ giá trị đã hoàn tất. Cha chỉ tiếp tục cạnh kế tiếp khi vòng while trở lại khung cha.

### Gốc không bị đánh dấu bởi quy tắc của đỉnh khác

Khi con u hoàn tất, mã chỉ đánh dấu p theo low[u]>=tin[p] nếu parent[p]!=-1. Vì vậy gốc không bị nhận nhầm từ bất kỳ con nào.

Khi chính gốc hoàn tất, cờ của nó được đặt theo childCount>=2. Việc đếm con chỉ xảy ra trong nhánh phát hiện đỉnh trắng, không tăng theo số mục kề, cạnh song song hoặc lần gặp một đỉnh đã thăm.

### Xử lý cạnh tự nối và cạnh song song

Với cạnh tự nối u-u, cả hai mục kề đều trỏ tới một đỉnh đã thăm là u. Phép min với tin[u] không làm low thay đổi, không sinh con và không đánh dấu cầu.

Với hai cạnh song song p-u, chỉ id cạnh đã tạo quan hệ cha bị bỏ ở u. Cạnh còn lại giảm low[u] tới tin[p], làm điều kiện cầu dùng dấu `>` không thỏa. Đối với đỉnh khớp p, trường hợp bằng nhau vẫn được xử lý đúng nếu p không phải gốc.

### Không cần sắp xếp kết quả

Mã đánh dấu trong các mảng cờ rồi quét id cạnh và số hiệu đỉnh theo thứ tự tăng. Danh sách đầu ra vì thế đã được sắp, không thêm một bước sort O(m log m) hoặc O(n log n).

Nếu một đỉnh thỏa điều kiện qua nhiều con, cờ vẫn chỉ tạo một phần tử đầu ra. Hai hướng lưu của một cạnh cũng không tạo hai id cầu khác nhau.

## 12. Chứng minh và độ phức tạp

### Low được tính đúng khi khung kết thúc

Khi vừa vào u, đường không đi thêm đâu cho ứng viên tin[u]. Mỗi cạnh tới tổ tiên qua một id khác cạnh cha bổ sung ứng viên tin[v]. Với mỗi con DFS v, toàn bộ các cách đi xuống cây con v rồi dùng cạnh ngược được tóm tắt bởi low[v] sau khi con hoàn tất.

Đây là mọi lựa chọn theo định nghĩa low. Lấy min các ứng viên, tại thời điểm pop u, low[u] là giá trị đúng. Các mục cạnh tới hậu duệ hoặc tự nối không làm giảm giá trị vì tin của chúng không nhỏ hơn tin[u].

### Cạnh cầu được nhận đủ và không nhận thừa

Nếu low[v]>tin[u], cây con v không có đường nối ra ngoài tránh cạnh cây u-v, nên bỏ cạnh làm tăng số thành phần. Nếu low[v]<=tin[u], có cạnh ngược và đường cây tạo lối thay thế, nên cạnh không phải cầu.

Các cạnh không thuộc cây vốn có đường cây thay thế. Do đó kiểm tra mọi cạnh cây sau khi con hoàn tất tìm đúng toàn bộ cầu.

### Đỉnh khớp được nhận đủ và không nhận thừa

Với u không phải gốc, một cây con v có low[v]>=tin[u] sẽ mất liên kết với vùng phía cha khi u bị xóa. Nếu không có con nào như vậy, mọi cây con đều nối được tới phía trên tránh u, nên thành phần còn lại không bị tách thêm.

Với gốc, số cây con trực tiếp quyết định số vùng còn lại sau khi bỏ gốc: từ hai con trở lên thì tăng số thành phần, một con thì không tách, không con thì chỉ xóa một thành phần đơn. Mã dùng đúng hai quy tắc riêng này.

Vòng ngoài duyệt mọi thành phần của đồ thị. Vì việc xóa cạnh hoặc đỉnh chỉ tác động trong thành phần chứa nó, kết luận cục bộ tương ứng đúng với định nghĩa toàn cục qua c(G).

### Thời gian và bộ nhớ

Mỗi đỉnh được vào đúng một lần và pop đúng một lần. Đồ thị vô hướng có 2m mục kề, mỗi mục được xét một lần. Các thao tác cập nhật low và đánh dấu đều O(1).

Quét kết quả mất O(n+m). Tổng thời gian:

\[
O(n+m).
\]

Danh sách kề dùng O(n+m). Các mảng và stack dùng O(n+m) tổng cộng. Độ sâu stack tường minh có thể tới n trên một chuỗi, nên dùng DFS lặp không có nghĩa bỏ được O(n) bộ nhớ cho quá trình duyệt.

Timer, tin, low và số con chỉ cần chứa các số theo n trong ràng buộc này; chỉ số mục kề không vượt 2m. Int đáp ứng phạm vi đó. Nếu mở rộng để tính số cặp đỉnh bị mất liên thông, kết quả có thể theo n^2 và cần kiểu rộng hơn.
## 13. Đếm số thành phần sau khi bỏ một đỉnh

Những điều kiện tìm đỉnh khớp còn có thể được diễn giải bằng số vùng bị tách. Đây là một cách hiểu thêm về low, không cần thay mục tiêu đầu ra của bài chính.

Gọi C là số thành phần liên thông ban đầu. Với mỗi đỉnh u không phải gốc, đặt:

\[
q[u]=\#\{v\text{ là con DFS của }u:
          \operatorname{low}[v]\ge\operatorname{tin}[u]\}.
\]

Sau khi xóa u:

- Mỗi cây con được đếm trong q trở thành một vùng tách riêng khỏi phía cha.
- Các cây con còn lại vẫn có đường về tổ tiên thực sự của u và nối với vùng chứa cha.
- Vùng phía cha luôn có ít nhất một đỉnh vì u không phải gốc.

Thành phần cũ của u vì vậy biến thành q[u]+1 thành phần. Các thành phần khác không đổi, nên:

\[
c(G-u)=C+q[u]
\quad\text{với u không phải gốc.}
\]

Đỉnh khớp tương ứng q[u]>=1.

Với gốc r có k con DFS, thành phần cũ sau khi xóa r còn đúng k vùng, gồm từng cây con. Vì vậy:

\[
c(G-r)=C-1+k.
\]

Công thức vẫn đúng khi k=0: xóa đỉnh cô lập làm mất một thành phần. Khi k=1, số thành phần giữ nguyên. Khi k>=2, nó tăng, đúng quy tắc đỉnh khớp.

Không dùng công thức C+q cho gốc vì không tồn tại một vùng phía cha. Chính vùng này giải thích vì sao hai trường hợp có điều kiện khác nhau.

Nếu chỉ cần đánh dấu, dùng cờ như mã chính là đủ. Nếu đề hỏi số vùng sau khi mất mỗi đỉnh, có thể lưu q theo các lần con hoàn tất và số con trực tiếp của từng gốc, rồi áp dụng công thức trên.

## 14. Một số cấu trúc có thể xây sau khi tìm cầu

### Gộp các vùng nối với nhau mà không qua cầu

Bỏ mọi cạnh đã đánh dấu là cầu, rồi DFS hoặc BFS trên các cạnh còn lại. Mỗi lượt duyệt tạo một nhóm đỉnh vẫn nối được mà không dùng cầu.

Nếu nén từng nhóm thành một đỉnh, các cầu nối các nhóm thành một **rừng**. Nó không thể có chu trình: nếu các nhóm nối thành một vòng, một cạnh được gọi là cầu trên vòng đó có đường thay thế đi qua các nhóm còn lại, trái định nghĩa cầu.

Nếu đồ thị gốc liên thông, rừng này là một cây. Nếu đồ thị gốc có nhiều thành phần, mỗi thành phần cho một cây riêng, có thể là một đỉnh đơn không có cầu nào.

Cấu trúc này hữu ích cho các câu hỏi như một đường giữa hai vùng phải qua những cầu nào. Tuy nhiên việc xây rừng chỉ là bước tiền xử lý; nhiều truy vấn đường cây có thể còn cần độ sâu, cha hoặc LCA theo giới hạn của đề.

### Bỏ đỉnh khớp khác với bỏ cầu

Không thay thao tác bỏ cầu bằng bỏ mọi cạnh kề đỉnh khớp rồi coi thu được cùng kiểu thành phần. Hai khái niệm tách theo cạnh và tách theo đỉnh khác nhau.

Ví dụ hai tam giác chung đúng một đỉnh có đỉnh khớp ở điểm chung nhưng không có cầu. Các khối liên thông hai đỉnh liên quan tới những khối có thể chia sẻ đỉnh khớp; chúng không phải một phép chia đỉnh rời nhau đơn giản giống các nhóm sau khi bỏ cầu.

Thuật toán dựng cây khối–đỉnh khớp thường cần thêm stack cạnh và quy tắc lấy khối khi hoàn tất nhánh. Mã chỉ đánh dấu cầu và đỉnh khớp trong bài chưa tự tạo ra cấu trúc đó.

### Không trộn low của đồ thị vô hướng với low của SCC

Một số thuật toán SCC như Tarjan cũng có đại lượng tên low hoặc lowlink, nhưng dùng thêm trạng thái trên stack và điều kiện cập nhật theo đồ thị có hướng.

Trong bài này, cạnh cha là một cạnh vô hướng được lưu hai lần, và các điều kiện so với tin của cha quyết định đường vòng tránh cạnh hoặc tránh đỉnh. Không lấy nguyên mã cập nhật low của một bài SCC rồi thay đầu ra thành cầu mà bỏ qua định nghĩa.

Tên biến giống nhau không có nghĩa cùng một bất biến. Khi đọc một lời giải, hãy xác định low tóm tắt những đường nào và tại thời điểm nào nó đã hoàn chỉnh.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Áp dụng nguyên cho cạnh có hướng | Không còn cấu trúc cạnh ngược như bài vô hướng | Xác nhận loại đồ thị và loại liên thông |
| Chỉ DFS từ đỉnh 1 | Bỏ sót cầu hoặc khớp ở thành phần khác | Vòng ngoài bắt đầu mọi đỉnh chưa thăm |
| Dùng tin=0 là chưa thăm nhưng timer bắt đầu 0 | Có thể thăm lại gốc đầu tiên | Khởi tạo tin=-1 và dùng nhất quán |
| Bỏ mọi cạnh tới parent[u] | Mất cạnh song song làm đường thay thế | Bỏ đúng parentEdge[u] |
| Dùng low[v] khi gặp một đỉnh đã thăm | Không khớp công thức cạnh ngược đã định nghĩa | Dùng tin[v] cho cạnh đó |
| Truyền low của con ngay khi vừa phát hiện | Chưa biết cạnh ngược từ phần sâu | Chờ con hoàn tất |
| Dùng low[v]>=tin[u] để tìm cầu | Báo nhầm cạnh có đường vòng về u | Cầu dùng dấu > |
| Dùng low[v]>tin[u] để tìm khớp không phải gốc | Bỏ sót trường hợp đường vòng chỉ quay về u | Khớp dùng dấu >= |
| Áp dụng điều kiện khớp chung cho gốc | Gốc có một con dễ bị báo sai | Tách quy tắc gốc có ít nhất hai con |
| Đếm bậc của gốc thay số con DFS | Tam giác có thể bị báo khớp | Tăng childCount khi phát hiện một con mới |
| Đếm đỉnh khớp mỗi lần gặp con thỏa | Liệt kê trùng một đỉnh | Dùng cờ theo đỉnh |
| Coi mọi đầu cầu là đỉnh khớp | Hai đầu trong đồ thị chỉ có một cạnh không phải khớp | Dùng định nghĩa theo số thành phần |
| Pop cha rồi push mọi con như một stack chờ | Mất thời điểm sau khi con trở về | Giữ khung với chỉ số cạnh tiếp theo |
| Giữ Frame& rồi dùng sau push_back | Có thể dùng tham chiếu mất hiệu lực | Chép dữ liệu cần dùng, truy cập lại đúng khung |
| Đặt một timer riêng nhưng không thống nhất với các mảng | Khó phân biệt đỉnh đã thăm và thời điểm | Dùng một quy ước rõ ràng cho toàn rừng |
| Cho rằng low nhỏ hơn luôn nói có chu trình qua mọi cạnh | Diễn giải quá rộng ngoài nhánh đang xét | So low của đúng con với tin của đúng cha |

Timer có thể được quản lý theo từng thành phần nếu mọi điều kiện và dấu chưa thăm vẫn nhất quán, vì không có cạnh giữa các thành phần. Mã bài này dùng một timer tăng xuyên suốt rừng để mọi đỉnh có thời điểm vào khác nhau và việc theo dõi dễ hơn.

Không cần “tối ưu” phép min bằng cách bỏ các cạnh đã thăm mà không phân loại: chính các cạnh đó cung cấp đường vòng. Một BFS chỉ đánh dấu tới được rồi bỏ mọi cạnh gặp lại không có đủ thông tin để suy ra low theo công thức của DFS này.

## 16. Bộ ca tự kiểm thử

Các ca trong bảng là các đồ thị vô hướng độc lập.

| Ca | Cấu trúc | Cầu | Đỉnh khớp | Điều kiểm tra |
|---|---|---|---|---|
| Một đỉnh cô lập | n=1,m=0 | Không có | Không có | Xóa đỉnh không luôn tăng số thành phần |
| Nhiều đỉnh cô lập | Không có cạnh | Không có | Không có | Vòng ngoài và nhiều gốc |
| Hai đỉnh, một cạnh | 1-2 | Cạnh 1-2 | Không có | Cầu không kéo theo hai đầu đều khớp |
| Hai cạnh song song | Hai id cùng nối 1-2 | Không có | Không có | Bỏ đúng id cạnh cha |
| Một tự nối | Cạnh 1-1 | Không có | Không có | Không sinh con từ chính u |
| Đường dài | 1-2-...-n | Mọi cạnh | Các đỉnh 2 tới n-1 nếu n>=3 | Trường hợp độ sâu lớn |
| Một tam giác | 1-2,2-3,3-1 | Không có | Không có | Gốc có bậc 2 nhưng một con DFS |
| Sao ba đỉnh | 1-2,1-3 | Cả hai cạnh | Chỉ 1 | Gốc có hai con |
| Gốc một con, phân nhánh ở dưới | 1-2,2-3,2-4 | Mọi cạnh | Chỉ 2 | Đếm con trực tiếp, không đếm mọi hậu duệ |
| Chu trình có đuôi | 1-2 và tam giác 2-3-4 | Chỉ 1-2 | Chỉ 2 | Low bằng tin của cha |
| Hai tam giác chung một đỉnh | 1-2-3-1 và 3-4-5-3 | Không có | Chỉ 3 | Có đỉnh khớp dù không có cầu |
| Hai vùng tách rời | Một vùng là tam giác, vùng kia là đường | Chỉ các cạnh đường | Chỉ đỉnh giữa đường | Không chỉ duyệt thành phần đầu |
| Nhiều tự nối kèm cạnh thường | Tự nối tại các đỉnh trên một đường | Như đường ban đầu | Như đường ban đầu | Tự nối không tạo đường vòng giữa hai vùng |

### Ca cạnh song song với đầu cầu ngoài

Dữ liệu vào:

```text
3 3
1 2
2 3
2 3
```

Kết quả:

```text
1
1
1
2
```

Cạnh id 1 là cầu. Hai cạnh id 2 và 3 không là cầu vì thay thế được nhau. Đỉnh 2 vẫn là đỉnh khớp: bỏ nó tách hai đỉnh 1 và 3.

Nếu bỏ mọi cạnh tới đỉnh cha trong DFS, chương trình có thể nhận nhầm một cạnh giữa 2 và 3. Nếu dùng dấu `>` cho cả điều kiện đỉnh khớp, một số ca quay về đúng cha lại bị bỏ sót.

### Ca gốc không phải đỉnh khớp

Dữ liệu vào:

```text
3 3
1 2
2 3
3 1
```

Không có cầu hoặc đỉnh khớp. Theo định dạng bốn dòng, đầu ra có dòng thứ hai và dòng thứ tư rỗng:

```text
0

0

```

Gốc 1 có hai hàng xóm nhưng DFS đi từ 1 xuống 2 rồi tới 3, nên chỉ có một con trực tiếp. Low của nhánh con có thể bằng tin[1]; áp dụng nhầm điều kiện của đỉnh không phải gốc sẽ báo sai 1.

### Đối chiếu bằng cách xóa từng đối tượng trên đồ thị nhỏ

Một lời giải tham chiếu độc lập có thể làm theo định nghĩa:

1. Duyệt toàn đồ thị để tính C=c(G).
2. Với mỗi id cạnh e, đếm lại số thành phần khi bỏ mọi mục kề có id=e. Nếu số đếm lớn hơn C, e là cầu.
3. Với mỗi đỉnh u, bỏ u khỏi tập đỉnh được duyệt và không đi qua các cạnh kề nó. Đếm số thành phần trên các đỉnh còn lại. Nếu số đếm lớn hơn C, u là đỉnh khớp.

Không xóa cả hai cạnh song song chỉ vì chúng có cùng hai đầu. Khi kiểm tra một id e, chỉ các mục biểu diễn chính cạnh e bị bỏ. Khi bỏ một đỉnh, vòng chọn gốc đếm thành phần cũng phải bỏ đỉnh đó, không đếm nó thành một đỉnh cô lập mới.

Với n nhỏ, có thể tự tạo cả đồ thị không liên thông, tự nối và cạnh song song rồi so hai tập kết quả. Phương án xóa từng cạnh có thể tốn O(m(n+m)), xóa từng đỉnh O(n(n+m)); nó chỉ dùng làm tham chiếu trên dữ liệu nhỏ, không đáp ứng giới hạn lớn của bài chính.

Ưu điểm của cách đối chiếu này là không dùng lại tin, low hay các bất đẳng thức đang kiểm tra. Nó kiểm tra trực tiếp định nghĩa tăng số thành phần sau thao tác.

### Các tính chất hỗ trợ kiểm tra

Sau một lượt DFS hoàn chỉnh:

- Mỗi đỉnh có tin hợp lệ và low[u]<=tin[u].
- Nếu parent[u] tồn tại, parentEdge[u] thật sự nối u với parent[u].
- Một cạnh tự nối không thuộc tập cầu.
- Một cạnh có một cạnh song song khác cùng hai đầu không thuộc tập cầu.
- Với một cây có n đỉnh, có n-1 cầu; các đỉnh khớp là các đỉnh có bậc ít nhất 2.
- Đổi thứ tự hàng xóm không đổi các đối tượng cầu và khớp, dù tin, low và cây DFS có thể đổi.

Nếu thay thứ tự các dòng đầu vào, id cạnh cũng đổi theo dòng. Khi so tập cầu giữa hai đầu vào đã hoán vị, cần ánh xạ lại danh tính từng cạnh; không yêu cầu dãy id số học giữ nguyên.

Các bất biến hỗ trợ phát hiện lỗi nhưng không đủ riêng lẻ để xác nhận mọi đáp án. Chẳng hạn low[u]<=tin[u] vẫn có thể đúng trong một mã cập nhật low sai. Cần kết hợp ca phản ví dụ và đối chiếu trực tiếp trên đồ thị nhỏ.

### Kiểm tra giới hạn lớn

Một chuỗi dài kiểm tra stack tường minh có thể tới n khung và việc truyền low từ cuối lên đầu. Một đồ thị nhiều cạnh song song kiểm tra số mục kề và việc bỏ đúng cạnh cha. Một rừng gồm nhiều đỉnh cô lập kiểm tra vòng ngoài và quy tắc gốc không con.

Số cạnh và đỉnh có thể lớn nhưng mọi thao tác trên một mục kề vẫn hằng số. Nếu bản cài thêm bước tìm ngược vị trí cạnh cha bằng cách quét lại danh sách kề, hoặc chạy lại DFS để xác nhận từng cầu, cận O(n+m) không còn được giữ như mã bài này.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Cầu và đỉnh khớp có bắt buộc đồ thị ban đầu liên thông không?

Không. Chúng được định nghĩa qua việc số thành phần liên thông tăng sau khi xóa. Cần DFS mọi thành phần và xử lý từng gốc của rừng.

### Câu 2. Tại sao một cạnh trong chu trình không phải cầu?

Bỏ cạnh đó vẫn còn đường nối hai đầu qua phần còn lại của chu trình. Đối với cạnh cây DFS, đường thay thế được phản ánh bởi low của nhánh con không lớn hơn tin của cha.

### Câu 3. Vì sao cầu dùng dấu > còn đỉnh khớp không phải gốc dùng >=?

Khi low[con]=tin[cha], có một đường vòng quay về cha để tránh riêng cạnh cây, nên cạnh không là cầu. Nhưng xóa cả đỉnh cha cũng xóa đường vòng quay về nó, nên nhánh con vẫn bị tách khỏi phần phía trên.

### Câu 4. Gốc có hai hàng xóm có chắc là đỉnh khớp không?

Không. Hai hàng xóm có thể cùng nằm trong một cây con DFS như trong tam giác. Gốc là đỉnh khớp khi có ít nhất hai con trực tiếp được phát hiện độc lập từ nó.

### Câu 5. Tại sao không bỏ mọi cạnh có đích là parent[u]?

Vì một cạnh song song khác tới cha là đường thay thế hợp lệ. Chỉ bỏ đúng id của cạnh đã dùng để đi xuống u; cạnh khác phải được xét cập nhật low.

### Câu 6. Khi nào low của con được dùng để kiểm tra cầu?

Sau khi DFS của con hoàn tất, nghĩa đã duyệt hết cây con và các cạnh ngược của nó. Trong bản lặp, đó là lúc khung con hết cạnh và được pop.

### Câu 7. Gặp đỉnh đã thăm thì cập nhật theo tin hay low của nó?

Theo công thức trong bài, cập nhật bằng tin[v] cho cạnh đang xét. Low[v] được truyền lên chỉ khi v là một con DFS vừa hoàn tất.

### Câu 8. Có cầu thì có chắc tồn tại đỉnh khớp không?

Không. Đồ thị hai đỉnh nối bằng một cạnh có một cầu nhưng không có đỉnh khớp. Bỏ một đầu chỉ còn một đỉnh, số thành phần không tăng.

### Câu 9. Không có cầu có nghĩa không có đỉnh khớp không?

Không. Hai tam giác chung một đỉnh không có cầu, nhưng đỉnh chung là đỉnh khớp. Đường vòng tránh cạnh và đường tránh cả đỉnh là hai yêu cầu khác nhau.

### Câu 10. Vì sao DFS lặp chỉ có stack các đỉnh chờ chưa đủ cho cài đặt này?

Thuật toán cần biết lúc con đã xử lý xong để truyền low và lúc cha tiếp tục cạnh tiếp theo. Khung giữ chỉ số cạnh mô phỏng đúng các mốc đó. Chỉ pop một đỉnh rồi push mọi hàng xóm không tự cung cấp mốc hoàn tất của cây con.

### Câu 11. Nếu root có k con, số thành phần sau khi xóa root là bao nhiêu?

Nếu toàn đồ thị ban đầu có C thành phần, kết quả là C-1+k. Quy tắc bao gồm cả k=0 cho đỉnh cô lập và giải thích vì sao root cần ít nhất hai con để là đỉnh khớp.

### Câu 12. Có thể dùng nguyên thuật toán cho đồ thị có hướng không?

Không. Tính chất cạnh ngược và các điều kiện cầu, khớp trong bài dựa trên đồ thị vô hướng. Các bài cấu trúc mạnh có hướng cần định nghĩa và thuật toán tương ứng.

Tin ghi thứ tự phát hiện, còn low tóm tắt khả năng quay về phía trên từ một cây con DFS. Muốn dùng đúng hai đại lượng này, phải bỏ đúng cạnh cha, chờ con hoàn tất và phân biệt mất một cạnh với mất cả đỉnh. Khi các mốc và đối tượng đó được giữ nhất quán, một lượt duyệt toàn đồ thị tìm được mọi cầu và đỉnh khớp trong thời gian tuyến tính.