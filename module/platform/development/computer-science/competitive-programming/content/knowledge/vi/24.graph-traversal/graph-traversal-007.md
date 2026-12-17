# Áp dụng 0-1 BFS cho trọng số phù hợp

BFS thông thường tìm đường đi có ít cạnh nhất. Điều đó cũng là tìm đường có tổng trọng số nhỏ nhất khi mọi cạnh có cùng một trọng số dương. Nếu có cạnh miễn phí và cạnh mất một đơn vị chi phí, một đường nhiều cạnh vẫn có thể rẻ hơn một đường ít cạnh.

Với đồ thị mà **mọi trọng số cạnh đều bằng 0 hoặc 1**, ta có thể dùng 0-1 BFS: duy trì khoảng cách tốt nhất đã biết và dùng một deque để ưu tiên bước đi miễn phí. Thuật toán đạt thời gian O(n+m) trên đồ thị có n đỉnh, m cạnh được lưu bằng danh sách kề.

Điểm quyết định không phải tên gọi có chữ BFS, mà là quy tắc xử lý khoảng cách:

- Đi qua cạnh trọng số 0: nếu cải thiện được khoảng cách, đưa trạng thái mới vào đầu deque.
- Đi qua cạnh trọng số 1: nếu cải thiện được khoảng cách, đưa trạng thái mới vào cuối deque.
- Đỉnh đã được phát hiện vẫn có thể được cập nhật tốt hơn trước khi khoảng cách của nó được chốt.

Bài học giải thích điều kiện áp dụng, xây dựng một lời giải hoàn chỉnh có truy vết đường đi, chứng minh thứ tự xử lý và chỉ ra các ca kiểm thử làm lộ những cách cài đặt gần giống BFS nhưng sai.

## 1. Nhìn ràng buộc trọng số trước khi chọn thuật toán

Cho đồ thị có hướng G=(V,E). Mỗi cạnh u->v có trọng số w(u,v). Mục tiêu là tìm tổng trọng số nhỏ nhất từ nguồn s tới đỉnh khác.

| Trọng số của các cạnh | Lựa chọn thường dùng trong phạm vi bài học |
|---|---|
| Tất cả bằng 1 | BFS bằng queue |
| Tất cả bằng cùng hằng số dương k | BFS tìm số cạnh, rồi nhân k |
| Mỗi cạnh bằng 0 hoặc 1 | 0-1 BFS bằng deque |
| Không âm nhưng có nhiều giá trị khác | Dijkstra hoặc một thuật toán phù hợp với ràng buộc riêng |
| Có cạnh âm | Không dùng trực tiếp 0-1 BFS hoặc Dijkstra chuẩn |

0-1 BFS áp dụng được cho cả đồ thị có hướng lẫn vô hướng. Với cạnh vô hướng, thường thêm hai mục kề có cùng trọng số. Chứng minh vẫn dựa vào trọng số 0 hoặc 1; hướng cạnh không làm thay đổi quy tắc deque.

Có thể có cạnh trọng số 0, chu trình tổng trọng số 0, cạnh tự nối và cạnh song song. Những yếu tố đó không khiến thuật toán lặp vô hạn nếu chỉ thêm trạng thái khi khoảng cách **giảm nghiêm ngặt**.

### Có hai loại cạnh chưa chắc dùng được 0-1 BFS

Hai giá trị bất kỳ không thể tự đổi thành 0 và 1 rồi giữ nguyên bài toán.

Ví dụ trọng số chỉ là 1 và 2:

- Đường A có một cạnh trọng số 2, tổng chi phí 2.
- Đường B có ba cạnh trọng số 1, tổng chi phí 3.

Nếu trừ 1 trên mỗi cạnh, A có chi phí mới 1 còn B có chi phí mới 0. Thứ tự tối ưu bị đảo. Mỗi đường có thể có số cạnh khác nhau, nên trừ một hằng số theo từng cạnh làm thay đổi mục tiêu.

Ngược lại, nếu mọi trọng số thuộc {0,k} với cùng k>0, chia mọi trọng số cho k được {0,1}. Phép chia theo một hệ số dương chung giữ nguyên đường tối ưu. Sau khi tìm được chi phí chuẩn hóa c, chi phí gốc là c*k, với kiểu số đủ chứa tích này.

## 2. Vì sao BFS thông thường có thể sai?

Xét đồ thị có hướng:

```text
1 -> 2   trong so 1
1 -> 3   trong so 0
3 -> 2   trong so 0
```

Nguồn là 1. Đường trực tiếp 1->2 có một cạnh và chi phí 1. Đường 1->3->2 có hai cạnh nhưng chi phí 0.

Nếu BFS thông thường đưa 2 vào queue trước rồi đánh dấu visited[2], nó có thể cố định kết quả 1 cho đỉnh 2 và bỏ qua cơ hội cập nhật qua 3. Kết quả đúng phải là 0.

BFS chuẩn có thể chốt khoảng cách ngay khi phát hiện vì đi thêm một cạnh luôn tăng cùng một đơn vị. Trong 0-1 BFS, một đỉnh được phát hiện bằng cạnh trọng số 1 còn có thể nhận đường tốt hơn từ một chuỗi cạnh trọng số 0.

Vì vậy ta dùng mảng dist với ý nghĩa:

> dist[v] là chi phí nhỏ nhất của các đường từ s tới v đã được tìm ra tới thời điểm hiện tại.

Đây là khoảng cách tạm thời cho tới khi v được lấy ra xử lý ở mức nhỏ nhất phù hợp, không phải kết quả bất biến ngay lần nhìn thấy v.

## 3. Phép nới lỏng là trung tâm của thuật toán

Khởi tạo:

\[
\operatorname{dist}[s]=0,\qquad
\operatorname{dist}[v]=\mathrm{INF}\quad(v\ne s).
\]

Khi xử lý cạnh u->v có trọng số w, xét:

\[
\operatorname{candidate}=\operatorname{dist}[u]+w.
\]

Nếu candidate < dist[v], ta đã tìm được một đường tốt hơn:

```text
dist[v] = candidate
parent[v] = u
```

Sau đó thêm trạng thái mới của v vào deque theo w. Nếu candidate >= dist[v], bỏ qua cập nhật này.

### Vì sao phải là dấu nhỏ hơn nghiêm ngặt?

Đồ thị có thể có chu trình miễn phí:

```text
1 -> 2, w=0
2 -> 1, w=0
```

Cả hai khoảng cách đều bằng 0. Nếu cứ thêm lại khi candidate <= dist[v], các đường có cùng chi phí có thể liên tục tạo công việc mới qua chu trình 0.

Dùng candidate < dist[v] bảo đảm mỗi lần thêm trạng thái thực sự cải thiện một giá trị. Với mục tiêu chỉ lấy một đường ngắn nhất, không cần cập nhật parent khi bằng nhau.

Đếm số đường ngắn nhất là một bài toán khác. Đặc biệt, chu trình trọng số 0 có thể tạo vô hạn hành trình ngắn nhất nếu cho phép lặp đỉnh. Không thêm nhánh xử lý dấu bằng một cách máy móc vào lời giải tìm một đường.

## 4. Tại sao dùng deque?

Deque là hàng đợi hai đầu, hỗ trợ thêm và lấy ở cả đầu lẫn cuối. Trong C++, `deque` có các thao tác `push_front`, `push_back`, `front`, `pop_front` dùng trong bài này.

Khi đang xử lý một trạng thái có khoảng cách d:

- Cạnh trọng số 0 tạo khoảng cách d, nên công việc mới thuộc cùng mức ưu tiên: thêm vào đầu.
- Cạnh trọng số 1 tạo khoảng cách d+1, nên công việc mới thuộc mức sau: thêm vào cuối.

Không thêm theo số hiệu đỉnh, số cạnh đã đi hoặc thứ tự nhập. Ưu tiên ở đây biểu diễn tổng chi phí.

### Một cách cài đặt tường minh: lưu ảnh chụp khoảng cách

Mỗi bản ghi trong deque gồm:

```cpp
struct State {
    int vertex;
    int distance;
};
```

Trường distance là khoảng cách **tại thời điểm bản ghi được thêm vào**. Nó không tự đổi khi dist[vertex] được cải thiện sau đó.

Khi lấy bản ghi ra:

```cpp
if (current.distance != dist[current.vertex]) {
    continue;
}
```

Nếu không còn bằng nhau, bản ghi đã cũ. Bản ghi tương ứng với khoảng cách tốt hơn đã được thêm ở lần cập nhật sau; không cần duyệt danh sách kề bằng khoảng cách cũ.

Một đỉnh có thể xuất hiện nhiều lần trong deque. Điều đó không đồng nghĩa phải xử lý lại tất cả các cạnh của nó cho mọi lần xuất hiện.

### Không dùng visited theo cách của BFS thường

Nếu đặt visited[v]=true ngay lần thêm v và cấm mọi cập nhật sau đó, ví dụ ở phần 2 sẽ sai. Dist[v] phải còn được giảm khi tìm thấy đường tốt hơn.

Cũng không cần một mảng inQueue để ngăn mọi lần thêm trùng trong phiên bản này. Việc một đỉnh đang có bản ghi ở cuối deque không cho phép bỏ qua bản ghi tốt hơn cần được đưa lên đầu. Cách quản lý chỉ một bản ghi mỗi đỉnh đòi hỏi xử lý vị trí ưu tiên phù hợp; mã trong bài chọn ảnh chụp khoảng cách và bỏ bản ghi cũ để giữ lập luận rõ ràng.

## 5. Theo dõi một lần cải thiện trước khi xử lý

Vẫn xét ba cạnh ở phần 2, với danh sách kề của đỉnh 1 lưu cạnh tới 2 trước cạnh tới 3. Viết mỗi bản ghi là `(đỉnh, khoảng cách lưu)`.

| Thao tác | Deque sau thao tác, từ đầu tới cuối | dist[2] | dist[3] |
|---|---|---:|---:|
| Khởi tạo nguồn 1 | [(1,0)] | INF | INF |
| Lấy (1,0), nới lỏng 1->2 trọng số 1 | [(2,1)] | 1 | INF |
| Tiếp tục nới lỏng 1->3 trọng số 0 | [(3,0),(2,1)] | 1 | 0 |
| Lấy (3,0), nới lỏng 3->2 trọng số 0 | [(2,0),(2,1)] | 0 | 0 |
| Lấy (2,0), xử lý theo khoảng cách mới | [(2,1)] | 0 | 0 |
| Lấy (2,1), thấy 1 khác dist[2]=0 nên bỏ | [] | 0 | 0 |

Bản ghi `(2,1)` vẫn nằm đó sau khi dist[2] giảm về 0. Nó không gây sai vì khoảng cách lưu đã cũ và sẽ bị bỏ.

Nếu chỉ nhìn dãy đỉnh trong deque, có thể thấy một đỉnh bị lặp và cho rằng thuật toán lỗi. Cần phân biệt **đỉnh** với **bản ghi công việc gắn với một khoảng cách cụ thể**.

## 6. Bài toán hoàn chỉnh

Cho đồ thị có hướng với n đỉnh đánh số từ 1 tới n và m cạnh. Mỗi cạnh có trọng số 0 hoặc 1. Hãy tìm đường có tổng trọng số nhỏ nhất từ s tới t và in một đường đạt chi phí đó.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000,\qquad
1\le s,t\le n.
\]

Đồ thị có thể có cạnh song song và cạnh tự nối. Không bảo đảm t tới được từ s. Một đường có thể chứa nhiều cạnh nhưng vẫn có tổng chi phí 0.

### Dữ liệu vào

Dòng đầu chứa n, m, s, t. Mỗi dòng trong m dòng tiếp theo chứa u, v, w, biểu diễn cạnh có hướng u->v với trọng số w thuộc {0,1}.

### Dữ liệu ra

Nếu không có đường từ s tới t, in một dòng chứa `-1`.

Nếu có đường, in:

1. Tổng trọng số nhỏ nhất.
2. Số đỉnh k trên đường được chọn, tính cả s và t.
3. k số hiệu đỉnh theo thứ tự từ s tới t.

Có thể có nhiều đường đúng; không yêu cầu ít cạnh nhất trong số các đường có cùng tổng trọng số nhỏ nhất. Nếu s=t, đường chỉ gồm s có chi phí 0.

### Ví dụ

Dữ liệu vào:

```text
4 4 1 4
1 2 1
1 3 0
3 2 0
2 4 1
```

Kết quả:

```text
1
4
1 3 2 4
```

Đường 1->2->4 có tổng chi phí 2. Đường được in có tổng chi phí 0+0+1=1, nên tốt hơn dù có nhiều cạnh hơn.
## 7. Cài đặt C++17 và truy vết một đường ngắn nhất

```cpp
#include <algorithm>
#include <deque>
#include <iostream>
#include <vector>
using namespace std;

struct Edge {
    int to;
    int weight;
};

struct State {
    int vertex;
    int distance;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, s, t;
    cin >> n >> m >> s >> t;

    vector<vector<Edge>> graph(n + 1);
    for (int i = 0; i < m; ++i) {
        int u, v, w;
        cin >> u >> v >> w;
        graph[u].push_back({v, w});
    }

    const int INF = 1'000'000'000;
    vector<int> dist(n + 1, INF);
    vector<int> parent(n + 1, -1);
    deque<State> pending;

    dist[s] = 0;
    pending.push_front({s, 0});

    while (!pending.empty()) {
        State current = pending.front();
        pending.pop_front();

        int u = current.vertex;
        if (current.distance != dist[u]) {
            continue;
        }

        for (const Edge& edge : graph[u]) {
            int v = edge.to;
            int nextDistance = current.distance + edge.weight;

            if (nextDistance >= dist[v]) {
                continue;
            }

            dist[v] = nextDistance;
            parent[v] = u;

            if (edge.weight == 0) {
                pending.push_front({v, nextDistance});
            } else {
                pending.push_back({v, nextDistance});
            }
        }
    }

    if (dist[t] == INF) {
        cout << -1 << '\n';
        return 0;
    }

    vector<int> path;
    for (int v = t; v != -1; v = parent[v]) {
        path.push_back(v);
    }
    reverse(path.begin(), path.end());

    cout << dist[t] << '\n';
    cout << path.size() << '\n';
    for (int i = 0; i < static_cast<int>(path.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << path[i];
    }
    cout << '\n';
    return 0;
}
```

Mã giả định đầu vào thỏa đúng đề, đặc biệt mọi w đều là 0 hoặc 1. Nhánh else không có nghĩa là chấp nhận mọi trọng số khác 0; nó dành riêng cho w=1 theo hợp đồng dữ liệu.

### Không cần đánh dấu cố định ngay khi thêm vào deque

Ở ví dụ mẫu, đỉnh 2 được thêm lần đầu với khoảng cách 1, sau đó được thêm lại với khoảng cách 0. Dist và parent được thay đổi tại lần cải thiện. Chặn lần thêm thứ hai sẽ giữ lời giải kém hơn.

Bản ghi mới được ưu tiên đúng vị trí. Bản ghi cũ bị bỏ khi lấy ra, trước vòng cạnh. Nhờ đó, một lần xuất hiện lỗi thời không tiếp tục tạo cập nhật dựa trên dữ liệu cũ và không quét lại danh sách kề.

### Vì sao có thể dùng int cho dist trong đề này?

Mọi trọng số không âm. Nếu tồn tại một đường đi ngắn nhất có lặp đỉnh, có thể bỏ đoạn chu trình mà không tăng tổng trọng số. Vì vậy có một đường tối ưu đơn với nhiều nhất n-1 cạnh, tổng trọng số không vượt n-1.

Với n <= 200000, giá trị INF bằng một tỷ lớn hơn mọi đáp án hữu hạn và phép cộng thêm 0 hoặc 1 vẫn nằm trong phạm vi int. Mã không cộng từ INF, vì chỉ những đỉnh có khoảng cách hữu hạn mới được đưa vào deque.

Nếu bài gốc có trọng số {0,k} và cần nhân kết quả với k, giới hạn chi phí gốc có thể vượt int. Khi đó cần kiểu phù hợp, chẳng hạn `long long`, cho phép tính và kết quả liên quan. Không suy ra kiểu của chi phí gốc chỉ từ việc chi phí chuẩn hóa nhỏ.

### Parent được cập nhật khi có đường tốt hơn

Mỗi lần nới lỏng thành công u->v, parent[v]=u ghi lại bước cuối của đường đang tốt nhất. Không cập nhật parent khi hai chi phí bằng nhau, vì bài chỉ cần một đường tối ưu.

Trường hợp s=t không cần nhánh đặc biệt: dist[s]=0 và parent[s]=-1. Không có cạnh không âm nào làm dist[s] giảm dưới 0. Quá trình truy vết tạo đường gồm đúng s.

Với đề yêu cầu xác định từng cạnh cụ thể trong đa đồ thị, có thể lưu thêm id của cạnh đã tạo lần cập nhật parent. Chỉ số đỉnh cha không phân biệt được hai cạnh song song có cùng hai đầu mút.

## 8. Bất biến khoảng cách trong deque

Để giải thích tính đúng, cần xét **khoảng cách được lưu trong từng bản ghi**, không phải chỉ tra lại dist của đỉnh ở mọi vị trí deque.

Tại mọi thời điểm deque không rỗng, gọi D là khoảng cách lưu ở đầu deque. Các bản ghi có hai tính chất:

1. Khoảng cách lưu không giảm từ đầu tới cuối.
2. Mọi khoảng cách lưu chỉ có thể là D hoặc D+1.

Ban đầu deque chỉ có `(s,0)`, nên hai tính chất đúng.

Giả sử lấy một bản ghi có khoảng cách d ở đầu:

- Nếu bản ghi đã cũ, bỏ nó và không thêm gì. Thứ tự các bản ghi còn lại vẫn đúng.
- Nếu hợp lệ, mọi cập nhật qua cạnh trọng số 0 tạo khóa d và được thêm đầu; mọi cập nhật qua cạnh trọng số 1 tạo khóa d+1 và được thêm cuối.

Trước khi lấy bản ghi đó, các khóa còn lại cũng chỉ là d hoặc d+1. Do đó các thao tác thêm giữ nguyên thứ tự không giảm và độ chênh nhiều nhất một đơn vị. Nếu deque tạm rỗng sau thao tác lấy, các khóa mới d và d+1 vẫn được đặt đúng hai đầu.

Khi các bản ghi có khóa d đã hết, mức đầu chuyển sang d+1. Những cập nhật trọng số 1 từ mức mới có thể tạo d+2, nhưng lúc đó deque chỉ cần chứa hai mức liên tiếp d+1 và d+2.

### Bản ghi cũ không phá thứ tự khóa

Nếu dist[v] giảm, bản ghi cũ của v không bị sửa tại chỗ. Nó giữ khóa cũ và vẫn nằm trong thứ tự khóa đã được xây dựng. Bản ghi mới mang khóa nhỏ hơn được thêm vào vị trí phù hợp qua quy tắc nới lỏng.

Nếu mô tả deque bằng dãy `dist[vertex]` hiện tại thay cho khóa lưu trong từng bản ghi, dãy đó có thể thay đổi khi dist giảm ở một chỗ khác. Đó không phải dãy khóa dùng trong bất biến của phiên bản này.

## 9. Tại sao lần lấy hợp lệ có khoảng cách tối ưu?

Mỗi giá trị dist hữu hạn được tạo từ một đường thực sự từ s: ban đầu là đường rỗng tại s; mỗi cập nhật nối thêm một cạnh vào đường đã biết. Vì vậy dist không thể nhỏ hơn khoảng cách tối ưu thực sự.

Xét các lần lấy bản ghi hợp lệ, tức khoảng cách lưu bằng dist của đỉnh tại lúc lấy. Ta chứng minh lần đầu xử lý hợp lệ một đỉnh u có khoảng cách đúng, theo thứ tự xử lý.

Nguồn s được xử lý với 0, là tối ưu vì các cạnh không âm.

Giả sử các đỉnh đã xử lý hợp lệ trước đó đều có khoảng cách đúng. Khi lấy u với khoảng cách d, giả sử ngược lại tồn tại một đường từ s tới u có tổng chi phí nhỏ hơn d.

Trên đường đó, chọn đỉnh x đầu tiên chưa được xử lý hợp lệ. Đỉnh ngay trước x là y đã được xử lý hợp lệ. Khi xử lý y, thuật toán đã xét cạnh y->x và tạo một giá trị dist[x] không lớn hơn chi phí của đoạn đường từ s tới x đang xét.

Do các cạnh không âm, chi phí đoạn tới x không lớn hơn tổng chi phí đường tới u. Vậy dist[x] < d.

Vì x chưa được xử lý hợp lệ, bản ghi tương ứng với giá trị hiện tại của dist[x] vẫn phải chờ trong deque. Nếu một giá trị cũ của x bị thay, lần cải thiện cũng đã thêm một bản ghi mới. Deque có một khóa nhỏ hơn d nhưng lại lấy khóa d trước, trái với bất biến không giảm.

Do đó d là khoảng cách tối ưu của u. Sau thời điểm này, u không thể nhận một cập nhật giảm nữa: mọi cập nhật vẫn là chi phí của đường thực, không thể thấp hơn tối ưu đã đạt.

### Hệ quả cho bản ghi lặp

Một đỉnh chỉ có một lần lấy hợp lệ để duyệt danh sách kề. Những bản ghi cũ còn lại có khóa lớn hơn khoảng cách cuối cùng và sẽ bị bỏ. Cùng một giá trị không được thêm lại vì điều kiện cập nhật là giảm nghiêm ngặt.

Không có yêu cầu cấm một đỉnh xuất hiện nhiều lần trong deque. Điều cần bảo đảm là không xử lý các cạnh từ một bản ghi đã lỗi thời.

### Hệ quả cho truy vết

Khi parent[v] được đặt là u, u đang được xử lý hợp lệ và khoảng cách của u đã tối ưu. Nếu v đã được xử lý hợp lệ trước đó, nó không thể được giảm nữa; vì vậy một cập nhật parent thành công chỉ hướng từ một đỉnh đã xử lý tới đỉnh chưa được xử lý hợp lệ.

Trong kết quả cuối cùng, lần xử lý hợp lệ của parent[v] đứng trước lần xử lý hợp lệ của v. Lần theo parent đi ngược về nguồn không thể tạo chu trình, kể cả khi cạnh được chọn có trọng số 0 và khoảng cách của hai đầu bằng nhau.

Nguồn không có parent và mọi đỉnh tới được khác nhận parent qua một cập nhật, nên truy vết từ t hữu hạn sẽ kết thúc tại s.

## 10. Phân tích thời gian và bộ nhớ

Với phiên bản lưu ảnh chụp và bỏ bản ghi cũ:

- Khởi tạo dist, parent và cấu trúc n đỉnh mất O(n).
- Mỗi đỉnh tới được có tối đa một lần xử lý hợp lệ.
- Mỗi cạnh đi ra của các đỉnh đó được xét tối đa một lần.
- Mỗi lần nới lỏng thành công thêm đúng một bản ghi; số lần thành công không vượt số cạnh đã xét.
- Mỗi bản ghi được thêm và lấy khỏi deque một lần, kể cả bản ghi cũ.

Vì các thao tác deque dùng ở đây có chi phí hằng số, tổng thời gian gồm đọc đồ thị và tìm đường là:

\[
O(n+m).
\]

Danh sách kề dùng O(n+m). Dist, parent và đường truy vết dùng O(n). Số bản ghi từng được thêm không vượt O(m+1), đủ cho một cận bộ nhớ tổng thể O(n+m), kể cả khi có bản ghi cũ còn chờ.

Nếu cài đặt chỉ lưu đỉnh mà không lưu khóa, cần có lập luận tương ứng cho cách bỏ công việc lặp và số lần duyệt cạnh. Không tự lấy chứng minh “bỏ bản ghi cũ trước vòng cạnh” của mã trên để áp cho một phiên bản không thực hiện bước đó.

So với Dijkstra dùng heap, 0-1 BFS tận dụng việc chỉ có hai mức liên tiếp để thay các thao tác ưu tiên logarit bằng thao tác hai đầu deque. Việc đạt O(n+m) phụ thuộc cấu trúc trọng số này; chỉ đổi heap thành deque trên một đồ thị trọng số không âm bất kỳ không giữ nguyên bảo đảm.

## 11. Khi nào được dừng sớm ở đích?

Trong mã hoàn chỉnh, thuật toán chạy tới khi deque rỗng, nên dist đúng cho mọi đỉnh tới được từ s. Nếu chỉ cần t, có thể dừng khi lấy một **bản ghi hợp lệ** của t:

```cpp
State current = pending.front();
pending.pop_front();

int u = current.vertex;
if (current.distance != dist[u]) {
    continue;
}
if (u == t) {
    break;
}
```

Thời điểm này khoảng cách của t đã tối ưu theo chứng minh trên. Parent trên đường đã có để truy vết.

Không dừng ngay khi lần đầu phát hiện hoặc thêm t. Trong đồ thị `s->t` trọng số 1, `s->a` trọng số 0, `a->t` trọng số 0, lần thêm đầu tiên cho t có giá trị 1 nhưng đáp án là 0.

Nếu dừng sớm, không coi toàn bộ mảng dist còn lại là kết quả cuối cùng. Một số đỉnh khác có thể chưa tới mức xử lý hợp lệ hoặc chưa được phát hiện. Phạm vi bảo đảm khi dừng phải khớp với dữ liệu được sử dụng sau đó.
## 12. Mô hình hóa số lần đi ngược cạnh

Một bài thường gặp cho đồ thị có hướng và hỏi cần đi ngược hướng ít nhất bao nhiêu lần để từ s tới t. Mỗi lần đi thuận một cạnh miễn phí; mỗi lần đi ngược một cạnh tốn 1.

Với mỗi cạnh gốc u->v, thêm vào đồ thị dùng để tìm đường:

```text
u -> v, trong so 0
v -> u, trong so 1
```

Tổng trọng số của một đường đúng bằng số bước dùng cạnh ngược trên đường đó. Vì mọi trọng số là 0 hoặc 1, dùng 0-1 BFS.

Ví dụ các cạnh gốc:

```text
1 -> 2
3 -> 2
3 -> 4
```

Muốn đi từ 1 tới 4:

```text
1 -> 2   di thuan, chi phi 0
2 -> 3   di nguoc canh 3->2, chi phi 1
3 -> 4   di thuan, chi phi 0
```

Đáp án là 1. Không được thêm cả hai hướng cùng trọng số 0, vì như vậy đã biến việc đi ngược thành miễn phí.

Nếu cạnh gốc đối xứng đã tồn tại, có thể đồng thời có một cạnh trọng số 0 và một cạnh trọng số 1 giữa cùng hai đỉnh trong đồ thị mới. Không có mâu thuẫn: đó là hai lựa chọn thao tác, và lời giải sẽ chọn cách rẻ hơn khi có ích.

Trước khi áp dụng mô hình, đọc đúng việc đề tính phí theo **mỗi lần sử dụng** hay theo một thay đổi có hiệu lực cho cả hành trình. Nếu trạng thái tương lai phụ thuộc những cạnh đã được thay đổi trước đó, cần chứng minh mô hình theo từng bước vẫn tương đương hoặc thêm thông tin trạng thái phù hợp. Không tự suy ra mọi bài có từ “đảo cạnh” đều dùng cùng một đồ thị trọng số.

## 13. Mô hình hóa trên lưới: chi phí bước vào ô

Cho lưới R hàng, C cột. Mỗi ô có chi phí a[r][c] thuộc {0,1}. Từ một ô được đi sang ô kề theo bốn hướng, và chi phí của bước đi là giá trị của **ô được bước vào**.

Mỗi ô là một đỉnh. Nếu hai ô kề hợp lệ, cạnh từ (r,c) sang (nr,nc) có trọng số:

\[
w=a[nr][nc].
\]

Đây là cạnh theo hướng dù sự di chuyển được phép hai chiều: chi phí từ A sang B dựa trên B, còn chi phí từ B sang A dựa trên A. Chúng có thể khác nhau.

Nếu đề không thu phí ở ô xuất phát, đặt dist[start]=0. Nếu đề thu phí cả ô xuất phát, cần cộng phí đó theo đúng định nghĩa, chẳng hạn khởi tạo nguồn bằng a[start] và lưu cùng giá trị vào deque. Không tính phí nguồn hai lần.

Ví dụ:

```text
0 1 0
0 0 0
```

Đi từ ô trên trái tới ô trên phải. Đường ngang trực tiếp bước vào một ô 1 nên chi phí 1. Đi xuống hàng dưới, sang phải rồi đi lên có nhiều bước hơn nhưng chỉ bước vào ô 0, nên chi phí 0.

BFS theo số bước sẽ ưu tiên đường ngang. 0-1 BFS ưu tiên tổng phí bằng 0. Đây là sự khác nhau về mục tiêu, không phải chỉ là một tối ưu hóa container.

### Ánh xạ ô sang chỉ số

Với chỉ số hàng, cột bắt đầu từ 0, có thể dùng:

\[
\operatorname{id}(r,c)=rC+c.
\]

Có R*C đỉnh và tối đa khoảng 4*R*C bước chuyển. Không nhất thiết dựng sẵn mọi cạnh: khi lấy một ô hợp lệ từ deque, sinh tối đa bốn hàng xóm và kiểm tra biên.

Vì số chuyển từ mỗi ô là hằng số, thời gian và bộ nhớ chính cho mảng khoảng cách là O(R*C). Cần kiểm tra tích R*C có vừa kiểu số dùng cho id và vừa giới hạn bộ nhớ của đề hay không.

### Tường không đi được khác với ô tốn phí

Nếu một ô bị cấm hoàn toàn, không sinh bước chuyển vào ô đó. Nếu ô được phép đi vào với phí 1, phải giữ bước chuyển trọng số 1.

Hai cách hiểu này tạo đồ thị khác nhau. Không biến tường cấm thành vật cản phá được chỉ vì muốn dùng 0-1 BFS.

## 14. Lưới có hướng ưu tiên và chi phí đổi hướng

Một dạng khác gán mỗi ô một mũi tên. Tại ô hiện tại:

- Đi theo hướng mũi tên tốn 0.
- Đi theo một hướng hợp lệ khác tốn 1.

Khi sinh cạnh từ ô hiện tại sang ô bên cạnh, trọng số được tính bằng cách so **hướng bước đi với mũi tên của ô đang rời**:

```text
weight = 0 neu huong_di == mui_ten[o_hien_tai]
weight = 1 trong cac huong khac
```

Không lấy mũi tên của ô đích để tính phí của bước đang xét. Nhầm vị trí tính trọng số vẫn tạo ra đồ thị 0-1, nhưng đó là đồ thị của một bài khác.

Với quy tắc phí theo từng bước như trên, mỗi ô có tối đa bốn cạnh trọng số 0 hoặc 1, nên áp dụng cùng thuật toán. Nếu đề diễn đạt là thay đổi mũi tên vĩnh viễn của một số ô, cần làm rõ quan hệ giữa số ô thay đổi và chi phí đường chọn. Trong những bài mà một đường tối ưu có thể chọn đơn và mỗi ô rời đi nhiều nhất một lần, có thể lập luận tương đương với mô hình này. Không bỏ qua bước lập luận nếu đề có thêm điều kiện quay lại hoặc thay đổi dùng chung.

## 15. Nguồn nhiều đỉnh và trạng thái nhiều thành phần

### Tìm chi phí tới nguồn gần nhất

Nếu có một tập nguồn S và cần khoảng cách nhỏ nhất từ bất kỳ nguồn nào, khởi tạo:

```text
dist[x] = 0 voi moi x trong S
```

Thêm mỗi nguồn phân biệt với khóa 0 vào deque. Các đỉnh còn lại có INF. Việc này tương đương thêm một siêu nguồn nối tới từng nguồn bằng cạnh trọng số 0.

Mọi bản ghi ban đầu cùng mức 0, nên bất biến hai mức liên tiếp vẫn đúng. Không khởi tạo nguồn lần lượt rồi chạy lại toàn bộ nếu mục tiêu chỉ là khoảng cách nhỏ nhất trong tất cả các nguồn.

Nếu cần tìm nguồn nào tạo đường tối ưu, có thể lưu nhãn nguồn cùng lần nới lỏng. Khi bằng nhau, việc chọn nguồn nào phụ thuộc yêu cầu phá hòa của đề; không mặc định một thứ tự đỉnh bất kỳ thỏa mọi yêu cầu.

### Đỉnh hình học chưa chắc là trạng thái đầy đủ

Giả sử mỗi vị trí còn có trạng thái đang bật hoặc tắt một chế độ. Chi phí bước sau phụ thuộc chế độ hiện tại. Chỉ lưu dist[v] có thể gộp hai tình huống khác nhau và loại một đường đang cần thiết.

Khi đó đỉnh của đồ thị phải là cặp:

```text
(vi_tri, che_do)
```

Nếu mọi bước chuyển giữa các cặp vẫn có trọng số 0 hoặc 1, 0-1 BFS vẫn dùng được. Độ phức tạp tính theo số **trạng thái** và số **chuyển trạng thái**, không chỉ số vị trí trên bản đồ.

Tương tự, nếu một thao tác đổi trạng thái miễn phí, nó là cạnh trọng số 0 giữa hai đỉnh trạng thái, không phải lý do bỏ thông tin trạng thái khỏi mảng khoảng cách.

## 16. Các lỗi thường gặp và dữ kiện làm lộ lỗi

| Cách viết hoặc giả định | Vấn đề | Cách xử lý |
|---|---|---|
| Dùng queue và chốt ngay lần phát hiện | Không ưu tiên đường miễn phí đến sau | Dùng dist và deque theo trọng số |
| Đặt visited ngay lúc push, cấm giảm tiếp | Giữ đường đầu tiên dù chưa tối ưu | Cho phép nới lỏng giảm nghiêm ngặt |
| Cạnh 0 thêm cuối, cạnh 1 thêm đầu | Đảo thứ tự ưu tiên | Cạnh 0 push_front, cạnh 1 push_back |
| Thêm lại khi candidate bằng dist[v] | Chu trình 0 có thể tạo công việc vô hạn | Chỉ thêm khi candidate < dist[v] |
| Bỏ cập nhật chỉ vì v đang trong deque | Một bản ghi cũ có thể ở mức ưu tiên sai | Thêm bản ghi tốt hơn và bỏ bản ghi cũ khi lấy |
| Chạy vòng cạnh từ mọi bản ghi cũ | Quét lại cạnh không cần thiết, làm mất lập luận chi phí ở trên | Kiểm tra khóa lưu khác dist trước vòng cạnh |
| Gặp t lần đầu thì dừng | T có thể còn được giảm | Chỉ dừng khi lấy bản ghi hợp lệ của t |
| Đổi {1,2} thành {0,1} bằng trừ 1 | Đường nhiều cạnh được giảm nhiều hơn | Chọn thuật toán phù hợp hoặc chứng minh phép biến đổi khác |
| Thấy hai trọng số là dùng 0-1 BFS | Hai giá trị chưa chắc chuẩn hóa tương đương được | Kiểm tra cấu trúc {0,1} hoặc {0,k}, k>0 |
| Đồ thị có hướng nhưng thêm cả cạnh ngược miễn phí | Thay đổi tập đường đi | Chỉ thêm hướng được đề cho phép |
| Tính phí ở ô hiện tại thay vì ô đích | Sai mô hình nếu đề tính phí bước vào | Viết rõ công thức trọng số trước khi cài |
| Không khởi tạo lại giữa các test độc lập | Dist, parent hoặc cạnh cũ lẫn sang test sau | Dựng lại hoặc đặt lại dữ liệu đúng phạm vi |

Đặc biệt, một thuật toán có thể cho kết quả đúng trên ca nhỏ dù dùng queue theo kiểu nới lỏng lặp lại. Điều đó không chứng minh nó là 0-1 BFS với cận O(n+m). Phân tích phải khớp với thứ tự xử lý và cách tránh công việc lặp trong chính mã đang dùng.

## 17. Bộ ca tự kiểm thử tối thiểu

Các ca trong bảng là độc lập. Cạnh được ghi dạng `(u,v,w)`, không phải nguyên văn từng dòng đầu vào.

| Ca | Dữ liệu chính | Kết quả khoảng cách | Mục tiêu kiểm tra |
|---|---|---|---|
| Nguồn cũng là đích | n=1, m=0, s=t=1 | 0, đường [1] | Đường rỗng có chi phí 0 |
| Không tới được | n=2, m=0, s=1, t=2 | -1 | Không truy vết từ INF |
| Một cạnh miễn phí | (1,2,0), s=1, t=2 | 0 | Cạnh 0 không làm tăng khoảng cách |
| Một cạnh mất phí | (1,2,1), s=1, t=2 | 1 | Cạnh 1 tăng đúng một |
| Cải thiện sau phát hiện | (1,2,1), (1,3,0), (3,2,0), s=1, t=2 | 0 | Không chốt visited lúc push |
| Chu trình miễn phí | (1,2,0), (2,1,0), (2,3,1), s=1, t=3 | 1 | Không thêm lại khi bằng nhau |
| Cạnh tự nối | (1,1,0), (1,2,1), s=1, t=2 | 1 | Tự nối không tạo tiến bộ giả |
| Hai cạnh song song | (1,2,1), (1,2,0), s=1, t=2 | 0 | Giữ được lựa chọn rẻ hơn |
| Kiểm tra hướng | Chỉ (1,2,0), s=2, t=1 | -1 | Không tự thêm cạnh ngược |
| Toàn cạnh 1 | Đường 1->2->3, mỗi cạnh w=1 | dist[3]=2 | Khớp BFS theo số cạnh |
| Toàn cạnh 0 | Đường 1->2->3, mỗi cạnh w=0 | dist[3]=0 | Số cạnh khác tổng chi phí |
| Hai đường tối ưu | (1,2,0), (1,3,0), (2,4,1), (3,4,1) | dist[4]=1 | Không yêu cầu đúng một đường cố định |

Một dữ liệu đầy đủ kiểm tra bản ghi cũ và chu trình miễn phí:

```text
4 5 1 4
1 2 1
1 3 0
3 2 0
2 3 0
2 4 1
```

Chi phí tối ưu là 1. Một đường phù hợp là `1 3 2 4`. Chu trình `2->3->2` có chi phí 0, nhưng không cần lặp chu trình để đạt chi phí tối ưu.

### Kiểm tra đường được in

Không so một đường hợp lệ với duy nhất một chuỗi tham chiếu nếu đề cho phép nhiều đáp án. Hãy đối chiếu:

1. Đỉnh đầu là s và đỉnh cuối là t.
2. Mỗi cặp đỉnh liên tiếp có cạnh theo đúng hướng được chọn.
3. Tổng trọng số của các cạnh được chọn bằng chi phí được in.
4. Chi phí đó bằng giá trị tối ưu từ một cách đối chiếu độc lập.

Nếu có nhiều cạnh khác trọng số nối cùng hai đỉnh, bản ghi chỉ gồm số hiệu đỉnh không cho biết trực tiếp cạnh nào đã được dùng. Khi tự kiểm tra nội bộ, có thể lưu id cạnh parent để cộng đúng các cạnh được chọn. Nếu chỉ có dãy đỉnh theo định dạng bài này, cần kiểm tra tồn tại một lựa chọn cạnh tương ứng đạt tổng đã in; không lấy tùy tiện cạnh đầu tiên trong danh sách kề.

### Đối chiếu độc lập trên đồ thị nhỏ

Có thể viết Dijkstra dùng heap cho cùng đồ thị nhỏ với trọng số 0 hoặc 1, rồi so toàn bộ dist sau khi cả hai thuật toán chạy đầy đủ. Hai cách dùng cấu trúc ưu tiên khác nhau giúp phát hiện lỗi push sai đầu, bỏ cập nhật hoặc dùng nhầm hướng cạnh.

Nếu dùng các đồ thị tự sinh, nên có cả cạnh 0, cạnh 1, đỉnh cô lập, chu trình 0, tự nối và cạnh song song. So khoảng cách và trạng thái không tới được, không so thứ tự pop hoặc dãy parent vì nhiều đường tối ưu có thể được chọn khác nhau.

Với dữ liệu lớn, có thể thiết kế một đường dài toàn cạnh 0, một đường dài toàn cạnh 1 và nhiều cạnh tạo bản ghi cũ. Chúng kiểm tra kích thước lưu trữ và việc bỏ công việc lỗi thời. Kết quả thời gian thực tế phụ thuộc môi trường; cận O(n+m) đến từ lập luận số lần xử lý, không chỉ từ một lần chạy nhanh.

Các bước trên là gợi ý để tự kiểm thử lời giải. Mã trong bài chưa được chạy trong bước biên soạn này và không kèm khẳng định đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Một đường có năm cạnh có thể rẻ hơn đường một cạnh không?

Có. Năm cạnh trọng số 0 có tổng chi phí 0, nhỏ hơn một cạnh trọng số 1. 0-1 BFS tối ưu tổng trọng số, không tối ưu số cạnh.

### Câu 2. Vì sao cạnh 0 phải thêm đầu deque?

Nếu đang xử lý khoảng cách d, cạnh 0 tạo khoảng cách d. Công việc đó thuộc mức đang xét, cần đứng trước những bản ghi ở mức d+1. Thêm cuối sẽ làm mất bất biến ưu tiên hai mức của thuật toán.

### Câu 3. Đỉnh xuất hiện trong deque hai lần có phải lỗi không?

Không. Nó có thể được phát hiện với khoảng cách 1 rồi cải thiện thành 0 trước khi bản ghi cũ được lấy ra. Phiên bản trong bài lưu khóa cho từng bản ghi và bỏ bản ghi không còn khớp dist.

### Câu 4. Có nên dùng candidate <= dist[v] để không bỏ lỡ đường khác không?

Không cho bài tìm một đường ngắn nhất này. Dấu bằng không cải thiện chi phí và có thể gây lặp công việc trên chu trình 0. Nếu cần đếm hoặc liệt kê các đường, phải xác định bài toán riêng và xử lý chu trình theo đúng định nghĩa.

### Câu 5. Trọng số 0 và 7 có dùng được không?

Có thể chuẩn hóa bằng chia 7 để được 0 và 1. Đường tối ưu giữ nguyên; chi phí gốc bằng khoảng cách chuẩn hóa nhân 7. Cần dùng kiểu số đủ cho kết quả gốc.

### Câu 6. Trọng số 3 và 4 có trừ 3 rồi dùng 0-1 BFS được không?

Không thể áp dụng chung như vậy. Đường có nhiều cạnh bị trừ tổng nhiều hơn, có thể thay đổi thứ tự các đường. Cần chọn thuật toán đúng với trọng số gốc hoặc có thêm một chứng minh dựa trên ràng buộc đặc biệt của bài.

### Câu 7. 0-1 BFS có xử lý cạnh -1 không?

Không theo thuật toán và chứng minh trong bài. Cạnh âm phá giả thiết không âm và thứ tự hai mức dùng để chốt khoảng cách. Phải chọn một phương pháp phù hợp với điều kiện cạnh âm của đề.

### Câu 8. Có thể dừng khi thấy cạnh đi tới t không?

Không. Đó mới là một đường được tìm ra, chưa chắc tối ưu. Có thể dừng khi lấy bản ghi hợp lệ của t ra khỏi đầu deque, sau khi bỏ qua bản ghi cũ.

### Câu 9. Vì sao đường truy vết không lặp vô hạn trên chu trình 0?

Parent chỉ thay đổi khi chi phí giảm nghiêm ngặt. Trong phiên bản này, cập nhật được tạo từ một đỉnh đang xử lý hợp lệ sang đỉnh chưa được xử lý hợp lệ. Lần theo parent đi ngược thứ tự xử lý nên không tạo vòng, kể cả khi hai khoảng cách bằng nhau qua một cạnh 0.

### Câu 10. Khi nào phải mở rộng đỉnh thành một cặp trạng thái?

Khi việc đi tiếp hoặc chi phí đi tiếp còn phụ thuộc một thông tin ngoài vị trí, chẳng hạn chế độ đang bật. Chỉ dùng dist theo vị trí sẽ gộp những tình huống có tương lai khác nhau. Sau khi dựng đúng đồ thị trạng thái, kiểm tra trọng số mỗi bước chuyển để quyết định có dùng 0-1 BFS được hay không.

Trước khi cài 0-1 BFS, hãy viết rõ một trạng thái là gì, cạnh biểu diễn thao tác nào và vì sao chi phí của mỗi cạnh đúng bằng 0 hoặc 1. Sau đó dùng phép nới lỏng giảm nghiêm ngặt, đặt cạnh 0 vào đầu và cạnh 1 vào cuối deque, đồng thời loại bản ghi cũ trước khi duyệt cạnh. Các điều kiện này nối mô hình bài toán với chứng minh và cận thời gian của lời giải.