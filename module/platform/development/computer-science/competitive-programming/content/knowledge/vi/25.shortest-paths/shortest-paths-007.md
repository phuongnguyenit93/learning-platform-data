# Tách lớp đồ thị để mô hình hóa lựa chọn đặc biệt

Nhiều bài đường đi ngắn nhất cho phép một hành động khác thường: miễn phí một cạnh, giảm giá một lần, dùng tối đa k vé, đổi phương tiện hoặc đi qua một cổng đặc biệt. Khi đó, chỉ biết đang đứng ở đỉnh u chưa đủ để quyết định các bước đi tiếp.

Hai hành trình cùng tới u có thể còn các quyền lựa chọn khác nhau. Nếu hành trình thứ nhất đã dùng vé còn hành trình thứ hai chưa dùng, chúng không phải cùng một trạng thái, dù đang ở cùng vị trí.

Tách lớp đồ thị là cách bổ sung phần thông tin đó vào đỉnh:

\[
\text{trạng thái}=(\text{vị trí},\text{tình trạng lựa chọn đặc biệt}).
\]

Một cạnh trong đồ thị mới biểu diễn một bước đi hợp lệ và sự thay đổi của quyền lựa chọn. Sau khi mô hình hóa đúng, ta chọn BFS, 0-1 BFS hoặc Dijkstra theo trọng số của **các bước chuyển mới**.

Bài học dùng một phiếu giảm nửa giá cho tối đa một cạnh làm ví dụ đầy đủ. Từ đó mở rộng sang nhiều lượt sử dụng, chế độ di chuyển và những ràng buộc khác. Điều cần giữ rõ xuyên suốt là trạng thái phải chứa đủ thông tin cho tương lai, nhưng không cần lưu cả lịch sử nếu một vài giá trị đã tóm tắt được những gì còn ảnh hưởng.

## 1. Khi một mảng dist theo đỉnh không còn đủ

Giả sử có một vé cho phép đi miễn phí một cạnh và các cạnh có hướng:

```text
s -> u, trong so 5
u -> t, trong so 100
```

Tới u có hai tình huống:

- Đã dùng vé trên s->u: chi phí 0, không còn vé.
- Chưa dùng vé: chi phí 5, vẫn còn vé.

Nếu chỉ giữ dist[u]=0 và loại mọi lần tới u đắt hơn, chương trình sẽ chỉ giữ tình huống đã dùng vé. Từ đó phải trả 100 cho u->t, tổng 100.

Nhưng lời giải tốt hơn là trả 5 để tới u rồi dùng vé trên u->t, tổng 5. Chi phí nhỏ hơn tại cùng một vị trí chưa đủ để quyết định tình huống nào tốt hơn nếu nguồn lực còn lại khác nhau.

Cần ít nhất hai giá trị:

```text
dist[u][0]: toi u, chua dung ve
dist[u][1]: toi u, da dung ve
```

Không so sánh rồi gộp chúng chỉ theo chi phí. Một trạng thái đắt hơn có thể còn quyền thực hiện bước sau rẻ hơn.

### Câu hỏi để nhận ra cần thêm trạng thái

Hãy tự hỏi:

> Nếu hai hành trình tới cùng một đỉnh với cùng thông tin đang lưu, mọi lựa chọn đi tiếp và chi phí của chúng có giống nhau không?

Nếu câu trả lời là không, thông tin đang lưu còn thiếu. Có thể cần số lần đã sử dụng, số vé còn lại, chế độ hiện tại, tính chẵn lẻ của số bước hoặc một tập quyền đã tiêu thụ.

Ngược lại, không lưu toàn bộ đường đã đi chỉ vì bài có lựa chọn đặc biệt. Tìm một mô tả nhỏ gọn của những gì ảnh hưởng đến tương lai là bước thiết kế quan trọng.

## 2. Hai lớp cho một quyền sử dụng một lần

Xét một phiếu giảm giá dùng trên tối đa một cạnh. Mỗi đỉnh u của đồ thị gốc tạo hai đỉnh trạng thái:

- (u,0): chưa dùng phiếu.
- (u,1): đã dùng phiếu.

Gọi g(w) là chi phí khi áp dụng phiếu cho một cạnh trọng số w. Ví dụ:

- Miễn phí: g(w)=0.
- Giảm nửa và làm tròn xuống: g(w)=floor(w/2).

Với mỗi cạnh gốc có hướng u->v trọng số w, tạo các bước chuyển:

| Từ trạng thái | Tới trạng thái | Chi phí | Ý nghĩa |
|---|---|---:|---|
| (u,0) | (v,0) | w | Đi bình thường, giữ phiếu |
| (u,1) | (v,1) | w | Đi bình thường sau khi đã dùng phiếu |
| (u,0) | (v,1) | g(w) | Dùng phiếu trên chính cạnh này |

Không có bước từ lớp 1 về lớp 0, vì phiếu đã dùng không tự được cấp lại. Cũng không có bước dùng phiếu từ lớp 1 sang lớp 1 với giá giảm, vì như vậy có thể dùng nhiều lần.

Mô tả hai lớp:

```text
lop 0:    (u,0) ---- w ----> (v,0)
             |
             | g(w), di theo canh u->v va dung phieu
             v
lop 1:                    (v,1)

lop 1:    (u,1) ---- w ----> (v,1)
```

Mũi chuyển lớp vẫn đi từ vị trí u tới vị trí v theo cạnh gốc. Nó không phải thao tác tự chuyển lớp ở u mà không đi qua cạnh nào.

### Không thêm cạnh miễn phí cùng đỉnh nếu đề không cho

Cạnh `(u,0)->(u,1)` trọng số 0 có nghĩa được bỏ phiếu mà không đi qua một cạnh. Với mục tiêu “tối đa một lần”, thao tác bỏ phiếu có thể không làm giảm đáp án, nhưng nó không phản ánh đúng hành động sử dụng trên cạnh và sẽ làm sai những biến thể yêu cầu đúng một lần hoặc cần xác định cạnh đã áp dụng.

Hãy chỉ tạo bước chuyển được đề cho phép. Nếu đề thật sự có thao tác kích hoạt chế độ tại chỗ, khi đó mới thêm cạnh cùng vị trí theo chi phí kích hoạt tương ứng.

## 3. Nguồn và tập trạng thái đích là một phần của mô hình

Nếu bắt đầu tại s và chưa dùng phiếu:

\[
\operatorname{dist}[s][0]=0.
\]

Mọi trạng thái khác là INF. Không khởi tạo dist[s][1]=0 trừ khi đề cho phép bắt đầu ở tình trạng đã dùng mà không thực hiện thao tác; điều đó khác với việc cần sử dụng trên một cạnh.

### Tối đa một lần

Có thể không dùng phiếu. Khi tới t, chấp nhận cả hai lớp:

\[
\operatorname{answer}
=\min(\operatorname{dist}[t][0],
      \operatorname{dist}[t][1]).
\]

Nếu cả hai là INF, không có hành trình hợp lệ.

### Đúng một lần

Chỉ chấp nhận lớp đã dùng:

\[
\operatorname{answer}=\operatorname{dist}[t][1].
\]

Không tự lấy min với lớp 0, vì nó bỏ điều kiện bắt buộc sử dụng.

Khi s=t và được dùng tối đa một lần, đường rỗng có chi phí 0. Nếu phải dùng đúng một lần trên một cạnh, đường rỗng không hợp lệ. Có thể phải đi một chu trình rồi quay lại nếu đề cho phép lặp; nếu không tồn tại hành trình như vậy, trạng thái (s,1) không tới được.

Ví dụ n=1, không có cạnh:

| Yêu cầu | Kết quả |
|---|---|
| Tối đa một lần | 0, không cần di chuyển |
| Đúng một lần trên cạnh | Không có hành trình hợp lệ |

Cụm “được dùng”, “tối đa” và “bắt buộc dùng” ảnh hưởng trực tiếp tập trạng thái đích, không phải một chi tiết của phần in kết quả.

## 4. Chọn thuật toán sau khi tạo bước chuyển

Tách lớp là một cách mô hình hóa. Nó không tự quyết định dùng BFS hay Dijkstra.

| Trọng số trong đồ thị trạng thái | Thuật toán thường phù hợp |
|---|---|
| Mọi bước chuyển có cùng chi phí dương | BFS, rồi quy đổi đơn vị nếu cần |
| Mỗi bước chuyển bằng 0 hoặc 1 | 0-1 BFS |
| Mọi bước chuyển không âm, nhiều giá trị | Dijkstra |
| Có cạnh âm | Phải xét thuật toán phù hợp với cấu trúc và chu trình âm |

Ví dụ nếu mọi cạnh gốc có chi phí 1 và một lần được đi miễn phí, các bước bình thường có giá 1, bước dùng quyền có giá 0. Có thể dùng 0-1 BFS trên hai lớp.

Nếu cạnh gốc có trọng số tùy ý không âm và được giảm nửa một lần, trọng số mới gồm w và floor(w/2), vẫn không âm nhưng không chỉ là 0 hoặc 1. Dijkstra phù hợp.

Không dùng BFS thông thường chỉ vì có hai lớp. Số lớp nói về số trạng thái; trọng số bước chuyển mới quyết định thứ tự ưu tiên khi tìm đường.

### Chuyển lớp một chiều không biến toàn bộ đồ thị thành DAG

Các cạnh bình thường có thể tạo chu trình ngay trong lớp 0 hoặc lớp 1. Việc số lần sử dụng không giảm chỉ ngăn quay ngược giữa các lớp; nó không loại bỏ các chu trình trong cùng một lớp.

Nếu đồ thị gốc có hướng là DAG và mỗi bước vẫn đi theo một cạnh gốc, có thể tận dụng thứ tự của đồ thị gốc để xử lý các trạng thái. Nhưng không suy ra tính chất đó từ việc tách lớp đơn thuần.

## 5. Dựng rõ đồ thị mới hay sinh cạnh khi cần?

Với n đỉnh và m cạnh có hướng ban đầu, mô hình hai lớp có:

\[
N=2n,\qquad M=3m.
\]

Mỗi cạnh gốc tạo hai bước bình thường và một bước dùng phiếu. Có thể đánh số:

\[
\operatorname{id}(u,b)=bn+(u-1)
\quad (1\le u\le n,\ b\in\{0,1\}).
\]

Khi đó có thể tạo danh sách kề của toàn bộ 2n đỉnh rồi chạy một Dijkstra thông thường.

Một cách khác là chỉ lưu đồ thị gốc. Khi lấy trạng thái (u,b) khỏi heap, với mỗi cạnh u->v:

- Luôn thử đi bình thường tới (v,b).
- Nếu b=0, thử thêm đi giảm giá tới (v,1).

Hai cách xét cùng các bước chuyển. Cách sinh tại chỗ tránh lưu lặp lại các danh sách cạnh, trong khi mảng dist vẫn có hai giá trị cho mỗi đỉnh.

Khi phân tích thời gian, phải đếm đồ thị trạng thái dù không dựng nó thành tệp hay một danh sách kề riêng. Việc sinh cạnh khi xử lý không làm N trở về n hoặc M trở về m về mặt ý nghĩa; trong ví dụ hai lớp, chúng chỉ khác hệ số hằng.

## 6. Bài toán hoàn chỉnh: một phiếu giảm nửa giá

Cho đồ thị có hướng n đỉnh, m cạnh. Mỗi cạnh có trọng số nguyên không âm. Cần đi từ đỉnh 1 tới đỉnh n. Được dùng **tối đa một phiếu** trên một cạnh đã đi, làm chi phí của cạnh đó thành floor(w/2).

Các cạnh khác trả đủ w. Phiếu không tạo cạnh mới và không cho phép đi ngược hướng. Cho phép hành trình lặp đỉnh, cạnh; đề chỉ yêu cầu chi phí nhỏ nhất, không yêu cầu in đường.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000,\qquad
0\le w\le10^9.
\]

Cho phép cạnh song song và cạnh tự nối.

### Dữ liệu vào

Dòng đầu chứa n,m. Mỗi dòng trong m dòng tiếp theo chứa u,v,w, biểu diễn cạnh có hướng u->v trọng số w, với các số hiệu đỉnh trong đoạn 1 tới n.

### Dữ liệu ra

In chi phí nhỏ nhất từ 1 tới n với tối đa một lần giảm giá. Nếu không có hành trình, in -1. Nếu n=1, đáp án là 0 nhờ đường rỗng.

Với w không âm nguyên, phép chia nguyên `w / 2` trong C++ cho đúng floor(w/2). Không dùng số thực nếu đề chỉ yêu cầu kết quả nguyên đã làm tròn xuống. Với w=5, giá sau phiếu là 2, không phải 2.5 hoặc 3.

### Ví dụ

Dữ liệu vào:

```text
4 5
1 2 8
1 3 2
3 2 2
2 4 10
3 4 20
```

Kết quả:

```text
9
```

Một cách tối ưu là đi `1->3->2->4` và dùng phiếu trên cạnh 2->4. Tổng chi phí là 2+2+floor(10/2)=9.

Dùng phiếu trên cạnh đầu tiên gặp không có bảo đảm tối ưu. Cạnh giảm tốt nhất phụ thuộc cả đường đi được chọn, chứ không chỉ danh sách cạnh xét riêng lẻ.
## 7. Dijkstra trực tiếp trên hai lớp

Định nghĩa:

\[
\operatorname{dist}[u][b]
=\text{chi phí nhỏ nhất đã tìm được để tới }(u,b).
\]

Heap chứa bản ghi `(chi_phi_luc_them, dinh, da_dung)`. Khi lấy ra, nếu chi phí lưu khác dist tương ứng thì bản ghi đã cũ và bị bỏ trước khi duyệt cạnh.

Với mỗi cạnh u->v trọng số w từ trạng thái (u,b):

### Đi bình thường

Thử:

\[
\operatorname{dist}[v][b]
>\operatorname{dist}[u][b]+w.
\]

Nếu đúng, cập nhật và thêm trạng thái (v,b) với giá trị mới vào heap.

### Dùng phiếu nếu b=0

Thử:

\[
\operatorname{dist}[v][1]
>\operatorname{dist}[u][0]+\left\lfloor\frac{w}{2}\right\rfloor.
\]

Nếu đúng, cập nhật và thêm (v,1). Không xóa lựa chọn đi bình thường: có thể cần giữ phiếu cho cạnh sau.

### Không đánh dấu theo vị trí

Một mảng visited[u] chung cho cả hai lớp sẽ khiến việc xử lý (u,0) có thể chặn (u,1) hoặc ngược lại. Nếu dùng cơ chế chốt, nó phải theo toàn bộ trạng thái (u,b).

Bản cài đặt dưới đây dùng kiểm tra bản ghi cũ theo dist[u][b], không cần một mảng visited. Khi cùng đỉnh có hai lớp hoặc một lớp được cải thiện trước khi xử lý, mỗi bản ghi vẫn được nhận diện đúng.

## 8. Cài đặt C++17

```cpp
#include <algorithm>
#include <array>
#include <functional>
#include <iostream>
#include <queue>
#include <tuple>
#include <vector>
using namespace std;

using ll = long long;
const ll INF = 4'000'000'000'000'000'000LL;

struct Edge {
    int to;
    ll weight;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<Edge>> graph(n + 1);
    for (int index = 0; index < m; ++index) {
        int u, v;
        ll w;
        cin >> u >> v >> w;
        graph[u].push_back({v, w});
    }

    vector<array<ll, 2>> dist(n + 1, array<ll, 2>{INF, INF});

    // (distance, vertex, used)
    using State = tuple<ll, int, int>;
    priority_queue<State, vector<State>, greater<State>> pending;

    dist[1][0] = 0;
    pending.push({0, 1, 0});

    while (!pending.empty()) {
        auto [du, u, used] = pending.top();
        pending.pop();

        if (du != dist[u][used]) {
            continue;
        }

        for (const Edge& edge : graph[u]) {
            int v = edge.to;
            ll w = edge.weight;

            ll normalCost = du + w;
            if (normalCost < dist[v][used]) {
                dist[v][used] = normalCost;
                pending.push({normalCost, v, used});
            }

            if (used == 0) {
                ll discountedCost = du + w / 2;
                if (discountedCost < dist[v][1]) {
                    dist[v][1] = discountedCost;
                    pending.push({discountedCost, v, 1});
                }
            }
        }
    }

    ll answer = min(dist[n][0], dist[n][1]);
    if (answer == INF) {
        cout << -1 << '\n';
    } else {
        cout << answer << '\n';
    }

    return 0;
}
```

Mã dựa vào trọng số gốc không âm và quy tắc dùng phiếu đúng một cạnh với giá floor(w/2). Nếu thay quy tắc thành một cạnh có chi phí âm, không còn được giữ nguyên Dijkstra chỉ vì số lớp không đổi.

### Vì sao chỉ thêm khi giảm nghiêm ngặt?

Đồ thị có thể có chu trình toàn cạnh 0 trong cùng một lớp. Nếu cứ thêm lại khi giá bằng nhau, các trạng thái có thể liên tục tạo công việc không cải thiện chi phí.

Dùng `<` trong mọi phép nới lỏng. Cùng một trạng thái có thể nhận nhiều bản ghi do các lần giảm khác nhau, nhưng bản ghi cũ bị bỏ theo đúng cặp chỉ số đỉnh và lớp.

### Chọn kiểu số theo đồ thị trạng thái

Mỗi cạnh mới có chi phí trong đoạn 0 tới 10^9. Có 2n trạng thái. Do không có cạnh âm, có thể bỏ chu trình trong đồ thị trạng thái để lấy một đường tối ưu đơn trên đồ thị này, có nhiều nhất 2n-1 cạnh.

Với n<=200000, cận chi phí của một đường đơn như vậy nhỏ hơn 4*10^14, vượt int 32 bit nhưng nằm trong long long. Một tổng ứng viên thêm một cạnh theo giới hạn này cũng an toàn trong long long. INF bằng 4*10^18 lớn hơn các chi phí hữu hạn cần lưu.

Mã chỉ cộng từ các bản ghi hữu hạn lấy ra khỏi heap, không cộng trực tiếp từ INF. Nếu đổi số lớp hoặc giới hạn trọng số, phải tính lại cận thay vì chỉ giữ kiểu số theo thói quen.

## 9. Theo dõi việc giữ phiếu cho đoạn sau

Trong ví dụ, tới đỉnh 2 có thể có:

- Từ 1 đi thẳng và dùng phiếu: dist[2][1] có thể là 4.
- Đi 1->3->2 mà chưa dùng: dist[2][0]=2+2=4.
- Đi 1->3->2 và dùng phiếu trên một cạnh trọng số 2: dist[2][1] có thể được cải thiện thành 1+2=3.

Trạng thái đã dùng có chi phí 3 tốt hơn về số tiền hiện tại so với trạng thái chưa dùng có chi phí 4. Nhưng chúng có quyền đi tiếp khác nhau.

Xét cạnh 2->4 trọng số 10:

| Trạng thái tại 2 | Quyết định trên cạnh 2->4 | Tổng sau bước |
|---|---|---:|
| (2,0), chi phí 4 | Đi bình thường | 14 ở lớp 0 |
| (2,0), chi phí 4 | Dùng phiếu | 9 ở lớp 1 |
| (2,1), chi phí 3 | Đi bình thường | 13 ở lớp 1 |

Giữ trạng thái chưa dùng cho kết quả 9, tốt hơn việc chỉ giữ chi phí 3 tại đỉnh 2. Đây là lý do cần hai dist độc lập, không phải một thủ thuật chỉ để đổi cách tổ chức mảng.

Nếu gặp một trạng thái mới cùng đỉnh và cùng lớp, lúc đó tương lai giống nhau về quyền sử dụng phiếu. Giữ chi phí nhỏ nhất của **chính trạng thái đó** là đúng.

## 10. Chứng minh mô hình và thuật toán

### Mỗi hành trình hợp lệ tạo một đường trạng thái

Xét một hành trình trong đồ thị gốc, với phiếu dùng tối đa một lần.

- Trước lúc dùng phiếu, mọi bước đi theo cạnh trong lớp 0.
- Nếu dùng phiếu trên u->v, chuyển từ (u,0) sang (v,1) với chi phí floor(w/2).
- Sau đó, mọi bước nằm trong lớp 1 với chi phí bình thường.

Nếu không dùng phiếu, đường trạng thái ở lớp 0 tới cuối. Mỗi bước có đúng chi phí theo quy tắc đề, nên tổng được giữ nguyên. Nguồn là (1,0), đích thuộc {(n,0),(n,1)}.

### Mỗi đường trạng thái tạo một hành trình hợp lệ

Mọi bước chuyển được sinh từ một cạnh gốc, nên khi bỏ thông tin lớp, ta vẫn có một hành trình theo đúng hướng cạnh.

Chỉ có chuyển lớp 0->1 và không có chuyển ngược. Vì thế một đường dùng bước giảm giá nhiều nhất một lần. Các cạnh còn lại trả giá đầy đủ. Tổng chi phí trên đường trạng thái bằng chi phí của hành trình gốc với quyết định dùng phiếu đó.

Hai chiều này cho thấy tập chi phí hợp lệ và giá trị nhỏ nhất được bảo toàn. Nếu mô hình thiếu bước bình thường ở lớp 0 hoặc có thêm cạnh quay về lớp 0, lập luận tương ứng sẽ không còn đúng.

### Dijkstra đúng trên đồ thị trạng thái

Tất cả cạnh bình thường và giảm giá đều không âm. Vì vậy Dijkstra áp dụng như trên một đồ thị không âm bất kỳ: khi lấy một bản ghi nhỏ nhất hợp lệ, khoảng cách của trạng thái đó đã tối ưu.

Một đường rẻ hơn phải đi qua một trạng thái chưa được xử lý với khoảng cách nhỏ hơn, nhưng trạng thái ấy hoặc một tiền tố của đường đã phải tạo bản ghi được lấy trước. Tính không âm bảo đảm các phần sau không làm một tiền tố đắt hơn trở thành rẻ hơn khoảng cách đang chốt.

Kiểm tra bản ghi cũ chỉ bỏ các khóa đã được thay bằng giá trị nhỏ hơn của cùng trạng thái; nó không bỏ lựa chọn thuộc lớp khác.

Sau khi heap rỗng, dist tối ưu cho mọi trạng thái tới được. Lấy min ở hai lớp đích đúng yêu cầu tối đa một lần.

### Độ phức tạp

Đồ thị tương đương có N=2n và M=3m. Mỗi trạng thái được xử lý hợp lệ tối đa một lần; mỗi bước chuyển được xét tối đa một lần từ lần xử lý đó.

Với heap lười thêm bản ghi mới và bỏ bản ghi cũ, có O(M+1) bản ghi được thêm trong cả quá trình. Một cận tổng quát an toàn, kể cả khi có nhiều cạnh song song, là:

\[
O\bigl(n+m+(n+m)\log(n+m+2)\bigr).
\]

Trong phạm vi đồ thị đơn, thường thấy cận được viết gọn O((n+m)log n). Việc có hai lớp không thêm một bậc độ lớn vì số lớp là hằng số, nhưng phải nhân hệ số trạng thái và bước chuyển khi ước lượng thực tế.

Danh sách kề gốc dùng O(n+m), mảng dist dùng O(n), heap có thể chứa O(m+1) bản ghi. Tổng bộ nhớ O(n+m). Sinh cạnh tại chỗ không cần giữ riêng 3m bước chuyển.

## 11. Điều kiện dừng sớm và truy vết trên trạng thái

### Dừng ở một đích được chấp nhận

Nếu chỉ cần đáp án của bài tối đa một lần, có thể dừng khi lấy bản ghi hợp lệ đầu tiên có đỉnh u=n, bất kể lớp 0 hay 1. Heap đang lấy theo chi phí tăng dần, nên đây là chi phí nhỏ nhất trong tập trạng thái đích.

Phải bỏ bản ghi cũ trước khi kiểm tra điều kiện dừng. Không dừng ngay khi một cạnh đầu tiên tạo giá trị cho đỉnh n; nó có thể chưa là giá trị tốt nhất.

Nếu phải dùng đúng một lần, chỉ dừng ở trạng thái (n,1). Lấy được (n,0) chưa thỏa điều kiện, kể cả chi phí của nó nhỏ hơn.

Mã chính chạy đầy đủ để giữ cách sử dụng mảng dist rõ ràng. Một bản dừng sớm không được coi mọi trạng thái chưa xử lý là không tới được nếu còn dùng kết quả cho truy vấn khác.

### Cha phải lưu cả đỉnh và lớp

Nếu đề yêu cầu in đường và vị trí dùng phiếu, có thể lưu với mỗi trạng thái:

```text
previousVertex[u][b]
previousLayer[u][b]
previousEdge[u][b]
```

Mỗi lần nới lỏng thành công từ (u,b) tới (v,c), ghi cha của (v,c) là (u,b), kèm id cạnh gốc. Khi kết thúc, chọn đúng lớp đích theo yêu cầu rồi lần ngược tới (1,0).

Không chỉ lưu parent[v] theo đỉnh gốc, vì cùng v ở hai lớp có thể có hai cha khác nhau. Không dừng truy vết chỉ vì đã gặp số hiệu đỉnh 1 ở một lớp bất kỳ; nguồn là cặp (1,0).

Trên bước mà previousLayer=0 và lớp hiện tại=1, phiếu đã được dùng. Nếu hai lớp không đổi, đó là bước bình thường. Đảo danh sách trạng thái và cạnh đã thu để in theo hướng từ nguồn tới đích.

Cạnh trọng số 0 có thể làm khoảng cách bằng nhau giữa cha và con. Không dựa vào việc dist giảm nghiêm ngặt mỗi bước truy vết; phải lưu cha theo lần cải thiện của thuật toán và giữ đúng thông tin trạng thái.

## 12. Một cách đối chiếu khác cho riêng một phiếu

Với bài một phiếu tác động độc lập lên đúng một cạnh, có thể không tách lớp trong mã mà dùng hai lần tìm khoảng cách bình thường:

- ds[u]: khoảng cách từ nguồn 1 tới u trên đồ thị gốc, không dùng phiếu.
- dt[v]: khoảng cách từ v tới đích n, tính bằng Dijkstra từ n trên đồ thị đảo.

Nếu chọn cạnh u->v trọng số w để dùng phiếu, một chi phí tốt nhất với lựa chọn cạnh đó là:

\[
\operatorname{ds}[u]
+\left\lfloor\frac{w}{2}\right\rfloor
+\operatorname{dt}[v].
\]

Chỉ xét khi ds[u] và dt[v] hữu hạn. Duyệt tất cả các cạnh để lấy giá trị nhỏ nhất, đồng thời xét ds[n] vì được dùng tối đa một lần.

Lập luận đúng vì một hành trình đã chọn cạnh giảm giá có thể tách thành đoạn trước cạnh, chính cạnh đó và đoạn sau. Hai đoạn ngoài không dùng phiếu, nên có thể thay bằng đường ngắn nhất bình thường mà không tăng tổng. Chiều ngược lại, ghép hai đoạn có thật với cạnh được chọn tạo một hành trình hợp lệ.

Đây là một cách kiểm tra độc lập hữu ích cho mô hình hai lớp. Nó dựa vào việc có một lựa chọn cục bộ trên một cạnh. Khi có nhiều lần sử dụng, thứ tự chế độ hoặc các thao tác tương tác, không tự áp dụng nguyên một công thức quét cạnh như vậy.

Nếu yêu cầu hành trình là đường đơn với những ràng buộc bổ sung, cần xem lại việc ghép các đoạn có lặp đỉnh hay không. Bài chính cho phép hành trình và có chi phí không âm, nên mô hình cùng phép ghép được dùng theo đúng hợp đồng đó.
## 13. Mở rộng sang tối đa k lần sử dụng

Nếu có k phiếu cùng loại và mỗi cạnh đi qua được áp dụng nhiều nhất một phiếu, dùng trạng thái:

\[
(u,c),\qquad 0\le c\le k,
\]

trong đó c là số phiếu đã dùng. Với mỗi cạnh u->v trọng số w:

- Đi bình thường: (u,c)->(v,c), chi phí w.
- Nếu c<k: dùng một phiếu, (u,c)->(v,c+1), chi phí g(w).

Nguồn là (s,0). Nếu dùng tối đa k lần, lấy min dist[t][c] với 0<=c<=k. Nếu phải dùng đúng k lần, chỉ chấp nhận dist[t][k].

Không tạo bước tăng c lên nhiều đơn vị trừ khi đề cho phép dùng nhiều phiếu trên cùng một lần đi cạnh và đã xác định cách kết hợp giảm giá. Ví dụ hai phiếu giảm nửa có thể được hiểu là giảm hai lần, giảm một lần hoặc không được chồng; đó là ba quy tắc khác nhau.

### Tính lại kích thước trước khi chọn

Có:

\[
N=(k+1)n.
\]

Với các bước chuyển như trên, mỗi cạnh gốc tạo k+1 bước bình thường và k bước dùng phiếu:

\[
M=(2k+1)m.
\]

Mảng khoảng cách cần O((k+1)n) ô. Nếu dùng heap lười và sinh cạnh tại chỗ, cận thời gian có thể viết theo N,M là O((N+M)log(N+M+2)), cộng chi phí đọc dữ liệu. Heap có thể chứa nhiều bản ghi, nên không chỉ tính bộ nhớ của dist.

Với n=200000 và k=1000, riêng mảng dist long long có khoảng 200,2 triệu ô, cần khoảng 1,6016 GB dữ liệu thuần theo đơn vị thập phân. Chưa tính cạnh, heap và cấu trúc phụ, lựa chọn này đã cần xem lại giới hạn bộ nhớ.

Không mô tả mô hình k lớp là “vẫn như Dijkstra bình thường” rồi bỏ hệ số k. Mọi phân tích phải dùng số trạng thái và số bước chuyển sau khi mở rộng.

### Có được giảm k xuống n-1 không?

Không làm tùy tiện. Trong bài tối đa k lần, trọng số không âm và một số quy tắc độc lập có thể cho phép chứng minh tồn tại lời giải đủ đơn giản để giảm miền xét. Nhưng khi yêu cầu đúng k lần hoặc có điều kiện chế độ, một hành trình có thể cần quay lại cùng vị trí ở trạng thái khác.

Ví dụ đồ thị chỉ có cạnh tự nối tại s và đề bắt buộc dùng đúng hai lần trên hai lượt đi: n=1 không khiến yêu cầu tự biến thành k=0. Ràng buộc đếm số hành động không đồng nhất với số đỉnh gốc.

Chỉ thu nhỏ miền trạng thái sau khi chứng minh với đúng quy tắc của đề. Nếu không có chứng minh và (k+1)n quá lớn, cần tìm cấu trúc khác hoặc một phương pháp khác.

## 14. Lớp cũng có thể biểu diễn chế độ, không chỉ số lần đã dùng

Giả sử có hai chế độ đi bộ và đi xe. Chi phí của một cạnh phụ thuộc chế độ hiện tại. Một số đỉnh cho phép đổi chế độ với phí quy định.

Dùng trạng thái:

```text
(u,0): dang o u va di bo
(u,1): dang o u va di xe
```

Các bước chuyển gồm:

- Di chuyển theo cạnh gốc trong cùng lớp, với chi phí của chế độ đó.
- Đổi lớp tại một đỉnh cho phép, với chi phí đổi chế độ.

Khác với phiếu dùng một lần, ở đây có thể có chuyển lớp hai chiều nếu đề cho phép đổi qua lại. Hai lớp không còn mang ý nghĩa “chưa dùng” và “đã dùng”, nên không áp quy tắc cấm 1->0 của bài phiếu.

Nếu đổi chế độ cần một lần sử dụng trong số k lần cho phép, có thể cần trạng thái `(u,che_do,so_lan_doi)`. Số trạng thái nhân theo từng miền giá trị; phải tính toàn bộ tích trước khi cài.

### Những lớp đổi theo bước đi

Muốn tìm hành trình có số cạnh chẵn, có thể lưu (u,p), trong đó p là tính chẵn lẻ của số cạnh đã đi. Mỗi cạnh đổi p thành 1-p. Bắt đầu (s,0), chấp nhận (t,0).

Mô hình này tìm hành trình phù hợp tính chẵn lẻ, có thể lặp đỉnh. Nếu đề yêu cầu đường đơn có số cạnh chẵn, mô hình hai lớp không tự cấm quay lại một đỉnh gốc ở hai lớp khác nhau. Phải giữ rõ loại đường mà đề cho phép.

Nếu cần đi qua một trạm đặc biệt ít nhất một lần, lớp có thể là cờ đã gặp trạm hay chưa. Cờ phải được khởi tạo theo nguồn: nếu s đã là trạm, có thể bắt đầu ở lớp “đã gặp”. Mỗi bước vào một trạm cập nhật cờ bằng phép hoặc; không cần tăng vô hạn theo số lần ghé nếu chỉ quan tâm đã từng ghé hay chưa.

### Khi một số đếm không thể thay thế danh tính

Giả sử có hai loại phiếu khác nhau, mỗi loại dùng tối đa một lần. Biết “đã dùng một phiếu” chưa đủ để xác định còn loại nào. Có thể cần mặt nạ bit:

```text
0: chua dung loai nao
1: da dung loai A
2: da dung loai B
3: da dung ca A va B
```

Nếu có r quyền độc lập, mặt nạ có tới 2^r giá trị và đồ thị có thể có n*2^r trạng thái. Cách biểu diễn đầy đủ không bảo đảm kích thước chấp nhận được; r phải đủ nhỏ hoặc bài có thêm cấu trúc để rút gọn.

Ngược lại, nếu các phiếu hoàn toàn giống nhau và chỉ số còn lại ảnh hưởng tương lai, dùng một số đếm tiết kiệm hơn việc phân biệt từng phiếu bằng bit.

## 15. Đánh giá hai trạng thái trước khi nghĩ tới việc gộp

Hai hành trình tới cùng (u,b) có cùng các lựa chọn đi tiếp. Nếu chi phí lần thứ nhất nhỏ hơn hoặc bằng lần thứ hai, giữ lần thứ nhất là đủ cho mục tiêu tổng chi phí nhỏ nhất. Đây là lý do dist chỉ cần một số cho mỗi trạng thái đầy đủ.

Với hai lớp khác nhau, quyền đi tiếp khác nhau nên không có kết luận chung chỉ từ chi phí. Trong ví dụ vé miễn phí ở phần đầu, tới u với giá 0 nhưng đã dùng vé không thay được giá 5 mà còn vé.

Ở một bài dùng **tối đa** số phiếu và không có bất lợi khi giữ phiếu, có thể có quan hệ trội: tới cùng u với chi phí không lớn hơn và còn ít nhất bằng số phiếu của phương án khác có thể bắt chước mọi bước tiếp của phương án đó. Nhưng áp dụng việc loại trạng thái theo quan hệ này cần đúng giả thiết về quyền lựa chọn và cách cài.

Quan hệ đó không được dùng nguyên cho bài bắt buộc dùng đúng số lần, có hạn chót sử dụng, có quyền chỉ dùng ở vị trí nhất định hoặc có chi phí duy trì nguồn lực. Một phương án “còn nhiều hơn” chưa chắc có thể kết thúc hợp lệ theo cùng cách.

Trong mô hình hai lớp của bài chính, giữ đầy đủ cả hai lớp là đơn giản và đủ nhỏ. Không cần thêm cơ chế loại trạng thái giữa các lớp chỉ để tiết kiệm một hệ số hằng rồi làm phức tạp tính đúng.

### Không thay trạng thái bằng một lựa chọn tham lam cục bộ

Những quy tắc như “dùng phiếu ngay khi gặp cạnh lớn” hoặc “chọn đường thường ngắn nhất rồi giảm cạnh lớn nhất của đường đó” đều cần chứng minh, và không đúng chung.

Ví dụ có hai đường riêng từ s tới t:

```text
duong A: hai canh trong so 5 va 5, tong binh thuong 10
duong B: mot canh trong so 12, tong binh thuong 12
```

Không dùng phiếu thì A tốt hơn. Khi giảm nửa một cạnh, A tốt nhất là 2+5=7, còn B có giá 6. Chỉ tối ưu trên đường ngắn nhất bình thường sẽ bỏ mất B.

Tách lớp cho phép quyết định đường đi và thời điểm dùng phiếu cùng lúc. Không khóa trước một trong hai quyết định khi chúng còn ảnh hưởng lẫn nhau.

## 16. Những lỗi thường gặp khi tách lớp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ lưu dist[u] | Gộp hành trình còn quyền và hết quyền | Lưu dist theo toàn bộ trạng thái |
| Dùng visited chung theo đỉnh | Một lớp chặn xử lý lớp khác | Đánh dấu hoặc bỏ bản ghi cũ theo cả đỉnh và lớp |
| Luôn dùng phiếu khi chưa dùng | Mất lựa chọn giữ lại cho cạnh sau | Sinh cả bước bình thường và bước dùng phiếu |
| Cho dùng giảm giá từ lớp đã dùng | Phiếu có thể được dùng vô hạn | Chỉ sinh bước dùng khi còn quyền |
| Thêm cạnh quay từ lớp đã dùng về chưa dùng | Cấp lại tài nguyên ngoài đề | Chỉ cho chuyển lớp đúng quy tắc |
| Khởi tạo mọi lớp nguồn bằng 0 | Tạo lịch sử sử dụng không có thật | Khởi tạo đúng trạng thái bắt đầu |
| Lấy min mọi lớp khi phải dùng đúng k lần | Chấp nhận lời giải chưa đủ số lần | Chọn đúng lớp đích k |
| Chỉ lấy lớp đã dùng khi được dùng tối đa và có đường rỗng | Có thể loại đáp án hợp lệ như s=t, m=0 | Chấp nhận tập lớp theo yêu cầu |
| Giảm giá tạo số thực dù đề làm tròn xuống | Sai định nghĩa chi phí | Với w>=0 nguyên, dùng w/2 nguyên |
| Mô hình đồ thị có hướng như vô hướng | Tạo lối đi không tồn tại | Giữ nguyên hướng của cạnh gốc |
| Có hai lớp nên dùng BFS | Không tối ưu tổng chi phí nếu trọng số khác nhau | Chọn thuật toán từ trọng số bước chuyển |
| Cho rằng chuyển lớp một chiều nghĩa là DAG | Bỏ qua chu trình trong từng lớp | Kiểm tra cấu trúc toàn đồ thị trạng thái |
| Chỉ lưu cha theo vị trí | Không phân biệt được đường tới từng lớp | Lưu cả trạng thái cha và cạnh |
| Tính bộ nhớ bằng n dù có k lớp | Đánh giá thấp số ô và heap | Dùng N=(k+1)n và số bước chuyển mới |
| Gộp loại phiếu bằng số lượng đã dùng | Mất thông tin phiếu nào còn lại | Dùng mô tả trạng thái đủ phân biệt quyền |

Nếu chương trình trả sai trên một ca nhỏ, hãy viết tay các trạng thái và bước chuyển trước khi kiểm tra heap. Lỗi mô hình như thiếu cạnh bình thường hoặc nhận sai lớp đích không được chữa bằng thay cấu trúc ưu tiên.

Nếu chương trình vượt bộ nhớ, tính lại cả số trạng thái, số bước chuyển và số bản ghi chờ. Chỉ không dựng rõ đồ thị mới chưa chắc đủ nếu dist hay heap đã quá lớn.

## 17. Bộ ca tự kiểm thử cho bài một phiếu giảm nửa

Các ca trong bảng độc lập, cạnh được ghi dạng `(u,v,w)` và đích là n.

| Ca | Dữ liệu chính | Đáp án | Điều kiểm tra |
|---|---|---:|---|
| Nguồn cũng là đích | n=1, m=0 | 0 | Tối đa một lần cho phép đường rỗng |
| Không có đường | n=2, m=0 | -1 | Không lấy INF làm chi phí thật |
| Một cạnh lẻ | n=2, cạnh (1,2,5) | 2 | Làm tròn xuống |
| Một cạnh 0 | n=2, cạnh (1,2,0) | 0 | Giảm giá cạnh miễn phí vẫn hợp lệ |
| Giữ phiếu cho sau | n=3, cạnh (1,2,2), (2,3,100) | 52 | Không luôn dùng ở cạnh đầu |
| Thay cả đường tối ưu | n=3, cạnh (1,2,5), (2,3,5), (1,3,12) | 6 | Đường tối ưu thường không đủ |
| Ví dụ nhiều nhánh | Dữ liệu mẫu của bài | 9 | Giữ riêng hai lớp tại cùng đỉnh |
| Chỉ có hướng ngược | n=2, chỉ cạnh (2,1,7) | -1 | Không tự thêm cạnh ngược |
| Cạnh song song | n=2, cạnh (1,2,9), (1,2,4) | 2 | Xét đúng cạnh rẻ hơn |
| Chu trình 0 | n=3, cạnh (1,2,0), (2,1,0), (2,3,5) | 2 | Không thêm lại khi bằng nhau |
| Tổng lớn | Chuỗi bốn cạnh, mỗi cạnh 10^9 | 3500000000 | Tổng chi phí vượt int 32 bit |
| Đỉnh đích cô lập | Có cạnh trong vùng khác nhưng không tới n | -1 | Chỉ đường thật tới đích mới hợp lệ |

Một dữ liệu đầy đủ làm lộ việc chỉ chọn đường thường ngắn nhất:

```text
3 3
1 2 5
2 3 5
1 3 12
```

Kết quả:

```text
6
```

Đường thường qua 2 có tổng 10, nhưng sau giảm tốt nhất vẫn là 7. Cạnh trực tiếp 1->3 sau giảm có giá 6.

### Kiểm tra riêng “đúng một lần” và “tối đa một lần”

Nếu viết một biến thể bắt buộc dùng đúng một lần, dùng các ca:

- Một đỉnh không có cạnh: lớp chưa dùng đạt 0, lớp đã dùng không tới được.
- Một đỉnh có tự nối trọng số 6: có thể dùng phiếu trên tự nối rồi quay về, chi phí 3 cho yêu cầu đúng một lần, trong khi tối đa một lần vẫn là 0.
- Nguồn khác đích, có đường nhưng quyền chỉ được dùng trên một tập cạnh mà đường không đi qua: có thể tới lớp chưa dùng nhưng không tới lớp đã dùng của đích.

Ca cuối thuộc một biến thể có hạn chế cạnh sử dụng; phải sửa bước chuyển tương ứng trước khi kiểm tra. Mục tiêu là xác nhận trạng thái đích phản ánh đúng quy tắc, không mở rộng hợp đồng của mã chính bằng dữ liệu khác đề.

### Đối chiếu độc lập trên đồ thị nhỏ

Có thể dùng hai cách:

1. Dựng rõ 2n đỉnh và 3m cạnh, rồi chạy một cài đặt tìm đường ngắn nhất khác với cách sinh cạnh tại chỗ. Trên đồ thị rất nhỏ, Floyd–Warshall trên đồ thị trạng thái cũng dùng được vì mọi trọng số không âm.
2. Tính ds từ nguồn và dt từ đích trên đồ thị đảo, rồi quét từng cạnh theo công thức ở phần 12. So với đáp án min của hai lớp.

Cách thứ nhất kiểm tra việc sinh cạnh và ánh xạ chỉ số. Cách thứ hai dùng phép tách một cạnh giảm giá nên có thể làm lộ một mô hình lớp sai dù phần Dijkstra vẫn chạy bình thường.

Nếu tự sinh dữ liệu, nên có n=1, m=0, cạnh 0, cạnh lẻ, cạnh song song, tự nối và vùng không tới được. Không chỉ sinh đồ thị luôn liên thông vì sẽ bỏ sót nhánh INF.

### Những tính chất hỗ trợ kiểm tra

Với quy tắc của bài chính:

- Đáp án có phiếu tối đa một lần không lớn hơn khoảng cách thường, nếu đường thường tồn tại.
- Nếu một đường thường không tồn tại thì phiếu không tạo được đường mới; tính tới được về vị trí không đổi.
- Thêm một cạnh không làm chi phí tối ưu tăng.
- Đổi thứ tự nhập cạnh không làm đổi chi phí tối ưu.
- Với n=1, đáp án của bài tối đa một lần luôn là 0 do chi phí không âm.

Các tính chất này giúp bắt lỗi nhưng không tự chứng minh lời giải đúng trên mọi trường hợp. Đối chiếu độc lập trên đồ thị nhỏ vẫn có ích khi triển khai.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Tại sao cùng ở đỉnh u mà cần hai khoảng cách?

Vì tình trạng chưa dùng và đã dùng quyền đặc biệt có các lựa chọn đi tiếp khác nhau. Chi phí hiện tại thấp hơn nhưng đã hết quyền có thể cho kết quả cuối kém hơn chi phí cao hơn mà còn quyền.

### Câu 2. Một cạnh gốc tạo những bước nào trong bài hai lớp?

Tạo hai bước bình thường trong từng lớp và một bước dùng phiếu từ lớp chưa dùng tới lớp đã dùng. Mọi bước vẫn đi theo hướng u tới v của cạnh gốc.

### Câu 3. Có được bỏ bước đi bình thường từ lớp chưa dùng không?

Không. Bước đó biểu diễn việc giữ phiếu cho đoạn sau. Bỏ nó sẽ ép dùng quyền ngay và có thể loại lời giải tối ưu.

### Câu 4. Vì sao không có cạnh từ lớp đã dùng về lớp chưa dùng?

Vì phiếu chỉ dùng một lần và không được cấp lại. Thêm cạnh quay về sẽ cho phép dùng lại trên nhiều đoạn, làm thay đổi bài toán.

### Câu 5. Được dùng tối đa một lần thì lấy kết quả ở lớp nào?

Lấy min của hai lớp tại đích. Nếu bắt buộc đúng một lần thì chỉ chấp nhận lớp đã dùng. Nguồn cũng phải khởi tạo theo đúng tình trạng bắt đầu.

### Câu 6. Có hai lớp thì luôn dùng 0-1 BFS được không?

Không. 0-1 BFS yêu cầu mọi bước chuyển có trọng số 0 hoặc 1. Nếu chi phí là w và floor(w/2) với w không âm tổng quát, dùng Dijkstra theo ràng buộc của bài.

### Câu 7. Vì sao không chọn đường thường ngắn nhất rồi giảm cạnh đắt nhất trên đường đó?

Vì một đường bình thường đắt hơn có thể hưởng giảm giá nhiều hơn và trở thành tối ưu. Cần xét lựa chọn đường và quyền sử dụng đồng thời hoặc dùng một công thức đã chứng minh tương đương.

### Câu 8. Khi có k phiếu, độ phức tạp có giữ nguyên theo n,m không?

Không thể bỏ k nếu k là đầu vào thay đổi. Có (k+1)n trạng thái và khoảng (2k+1)m bước chuyển trong mô hình cơ bản. Phải tính thời gian, bộ nhớ theo kích thước này.

### Câu 9. Nếu cần in cạnh được giảm giá, chỉ lưu parent[v] có đủ không?

Không. Cha phải gắn với trạng thái (v,b), lưu cả đỉnh cha, lớp cha và id cạnh nếu cần. Bước chuyển từ lớp 0 sang lớp 1 xác định lần dùng phiếu.

### Câu 10. Mọi lựa chọn đặc biệt đều cần đếm số lần đã dùng không?

Không. Có bài cần chế độ hiện tại, tính chẵn lẻ, cờ đã ghé nơi bắt buộc hoặc mặt nạ các loại quyền đã dùng. Chọn thông tin nhỏ gọn nhưng đủ làm các lựa chọn tương lai chỉ phụ thuộc trạng thái hiện tại.

Tách lớp đồ thị giúp đưa một quyết định có lịch sử trở lại dạng tìm đường trên trạng thái đầy đủ. Hãy xác định rõ từng lớp, bước chuyển, trạng thái nguồn và tập đích, rồi mới chọn thuật toán theo trọng số mới. Khi số trạng thái và số cạnh đã được tính lại, mô hình mới đủ cụ thể để kiểm tra tính đúng và khả năng đáp ứng giới hạn của đề.