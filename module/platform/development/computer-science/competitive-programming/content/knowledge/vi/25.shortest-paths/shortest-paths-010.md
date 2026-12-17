# Nhận diện điều kiện áp dụng và giới hạn của các biến thể tối ưu

Một lời giải đường đi ngắn nhất có thể được cải thiện bằng cách dừng sớm, tìm kiếm từ hai phía, dùng ước lượng tới đích hoặc thay heap bằng cấu trúc dành riêng cho trọng số. Mỗi cách dựa trên một điều kiện cụ thể. Nếu bỏ điều kiện đó, mã có thể chạy nhanh hơn trên vài ca nhưng trả sai hoặc mất cận thời gian đã hứa.

Có hai câu hỏi riêng cần trả lời:

- **Vì sao kết quả vẫn đúng?** Phần việc bị bỏ phải không thể làm đáp án tốt hơn, hoặc thứ tự xử lý mới vẫn bảo toàn một bất biến phù hợp.
- **Vì sao đáng làm?** Số trạng thái, số lần xử lý, bộ nhớ hoặc độ phức tạp phải phù hợp giới hạn của đề. Một kỹ thuật đúng không nhất thiết nhanh hơn trên mọi dữ liệu.

Bài học đối chiếu các cách tối ưu thường gặp, rồi xây dựng đầy đủ Dijkstra hai chiều cho một cặp nguồn–đích trên đồ thị có hướng không âm. Ví dụ này làm rõ một nguyên tắc rộng hơn: một đường đã tìm thấy chỉ là cận trên; muốn dừng trước khi duyệt hết, phải chứng minh các đường chưa xét không thể rẻ hơn nó.

## 1. Giữ một thuật toán cơ sở với hợp đồng rõ ràng

Trước khi tối ưu, xác định phiên bản cơ sở đúng với đầu vào:

| Thuật toán cơ sở | Điều kiện chính | Phạm vi kết quả |
|---|---|---|
| BFS | Mọi cạnh có cùng chi phí dương, thường quy về 1 | Khoảng cách ít cạnh nhất từ nguồn |
| 0-1 BFS | Mọi bước chuyển có trọng số 0 hoặc 1 | Tổng chi phí nhỏ nhất từ nguồn |
| Dijkstra | Mọi trọng số không âm | Khoảng cách một nguồn, hoặc một đích khi dừng đúng thời điểm |
| Xử lý theo thứ tự tô-pô | Đồ thị có hướng không chu trình | Cho phép trọng số âm, không cần lặp lại đỉnh |
| Bellman–Ford | Đồ thị tổng quát có thể có cạnh âm, kích thước phù hợp O(nm) | Khoảng cách và xử lý ảnh hưởng chu trình âm theo bài |
| Floyd–Warshall | n đủ nhỏ cho O(n^3) thời gian và O(n^2) bộ nhớ | Mọi cặp, cần diễn giải đúng chu trình âm |

Một tối ưu không tự mở rộng hợp đồng này. Dijkstra dừng sớm vẫn cần trọng số không âm. Dijkstra hai chiều vẫn cần điều kiện đó ở cả đồ thị thuận lẫn đảo. Thay heap bằng deque chỉ đúng khi các bước chuyển có cấu trúc trọng số phù hợp, không phải với mọi cạnh không âm.

Nếu bài dùng đồ thị trạng thái gồm vị trí và số vé còn lại, những điều kiện trên áp dụng cho **bước chuyển giữa trạng thái**, không chỉ cho cạnh vật lý ban đầu. Độ phức tạp cũng phải tính theo kích thước sau mô hình hóa.

## 2. Ba loại lợi ích thường bị gộp nhầm

### Cải thiện cận độ phức tạp

Ví dụ từ Dijkstra dùng heap sang 0-1 BFS khi mọi trọng số thuộc {0,1} có thể loại hệ số logarit và đạt O(n+m). Điều này dựa vào thứ tự hai mức khoảng cách liên tiếp trong deque.

Nhóm q truy vấn cùng nguồn để chỉ chạy một lần có thể giảm số lần duyệt từ q xuống số nguồn phân biệt. Đây là tiết kiệm công việc dùng chung, không phải thay thuật toán tìm một đường.

### Giảm vùng tìm kiếm trong thực tế

Dừng khi đích đã được chốt, tìm hai chiều hoặc dùng một heuristic tốt có thể chỉ xử lý một phần đồ thị. Nhưng trường hợp xấu nhất vẫn có thể gần toàn bộ vùng liên quan.

Nếu n,m đã quá lớn so với mọi lần duyệt dự kiến, không thể chỉ nói “tìm hai chiều thường nhanh” rồi coi đã chứng minh đáp ứng giới hạn. Cần cận xấu nhất hoặc một giả thiết cấu trúc đủ cụ thể của đề.

### Giảm hệ số hằng hoặc bộ nhớ

Bỏ ma trận truy vết khi chỉ hỏi khoảng cách, sinh cạnh trạng thái tại chỗ hoặc không giữ mọi vector dist của mọi nguồn có thể giảm bộ nhớ mà không đổi bậc thời gian.

Đổi cách lưu heap, kiểu số hoặc danh sách kề có thể tác động thực tế. Những thay đổi này không thay thế việc chọn đúng thuật toán và không được làm mất khả năng biểu diễn đáp án.

## 3. Dừng sớm: thời điểm nào đã đủ bằng chứng?

### Dijkstra một chiều

Heap lưu cặp `(khoang_cach_luc_them, dinh)`. Sau khi lấy ra, bỏ bản ghi cũ nếu khóa lưu khác dist hiện tại. Nếu bản ghi hợp lệ của t được lấy nhỏ nhất, khoảng cách của t đã tối ưu trên đồ thị không âm.

Có thể dừng tại thời điểm đó nếu chỉ cần t. Không dừng khi t lần đầu được phát hiện hay đưa vào heap.

Phản ví dụ:

```text
s -> t, trong so 10
s -> a, trong so 1
a -> t, trong so 1
```

Lần đầu thấy t có thể mang giá 10, còn đáp án đúng là 2.

Nếu nhiều đích đã biết trước, có thể dừng khi mọi đích phân biệt cần hỏi đều đã được chốt. Nếu một số đích không tới được, heap phải rỗng mới kết luận cho chúng. Không dùng dist=-1 của một đỉnh chưa được xử lý sau khi chủ động dừng để khẳng định không có đường.

### BFS và 0-1 BFS không dùng chung mốc phát hiện

Trong BFS không trọng số chuẩn, lần phát hiện đầu theo lớp đã cho khoảng cách tối ưu. Với 0-1 BFS, một đỉnh có thể được phát hiện bằng cạnh 1 rồi cải thiện qua các cạnh 0. Không bê nguyên quy tắc visited lúc phát hiện của BFS sang một thuật toán có nới lỏng khoảng cách.

Nếu một bản 0-1 BFS lưu khóa cho từng bản ghi và bỏ bản ghi cũ, có thể dùng lập luận lấy ra ở mức nhỏ nhất hợp lệ để dừng ở đích. Điều kiện phải gắn với chính cách cài và bất biến đang sử dụng.

### Giới hạn bán kính chi phí

Nếu chỉ cần các đỉnh có khoảng cách không vượt R trên đồ thị không âm, có thể dừng Dijkstra khi khóa nhỏ nhất hợp lệ lớn hơn R. Mọi khóa còn lại không nhỏ hơn nó.

Không dùng khoảng cách hình học tùy ý hoặc số hiệu đỉnh làm bán kính cắt. Tiêu chí cắt phải là một cận đã được chứng minh cho chi phí mà bài tối ưu.

## 4. Dijkstra hai chiều cần hai đại lượng khoảng cách khác nhau

Với truy vấn từ s tới t, duy trì:

- dF[u]: chi phí tốt nhất đã biết từ s tới u, tìm trên đồ thị gốc.
- dB[u]: chi phí tốt nhất đã biết từ u tới t, tìm từ t trên **đồ thị đảo**.

Mỗi phía có heap và tập đỉnh đã chốt riêng. Trong đồ thị có hướng, phía sau không được chỉ chạy từ t trên danh sách cạnh gốc, vì như vậy tính khoảng cách từ t tới u thay vì từ u tới t.

Mỗi cạnh gốc u->v trọng số w được lưu:

```text
graph[u] co canh toi v, trong so w
reverseGraph[v] co canh toi u, trong so w
```

Khi hai phía đã có các đoạn đường ghép được, ta có một hành trình đầy đủ từ s tới t. Gọi mu là chi phí tốt nhất của những hành trình đầy đủ đã tìm thấy. Ban đầu mu=INF, trừ trường hợp s=t có đường rỗng chi phí 0.

Ví dụ nếu cả dF[x] và dB[x] hữu hạn, có thể thử:

\[
\mu\leftarrow\min(\mu,dF[x]+dB[x]).
\]

Hai khoảng cách tạm thời đều biểu diễn các đường thật đã tìm được. Tổng là một cận trên hợp lệ, dù từng phần có thể còn được cải thiện.

## 5. Vì sao không dừng ngay lần đầu hai phía gặp nhau?

Một điểm chung đầu tiên chỉ tạo ra **một** hành trình. Nó không chứng minh không có hành trình rẻ hơn qua một cạnh hoặc điểm khác.

Ngay cả quy tắc “dừng ở đỉnh đầu tiên được chốt từ cả hai phía” cũng không đúng nếu bỏ điều kiện cận dưới và việc cập nhật đường nối. Xét các cạnh có hướng:

```text
s -> a, trong so 1
a -> b, trong so 97
b -> t, trong so 1
s -> x, trong so 50
x -> t, trong so 50
```

Có hai đường:

- Qua a,b: tổng 1+97+1=99.
- Qua x: tổng 50+50=100.

Nếu mở rộng luân phiên từng phía, thứ tự có thể là:

```text
phia truoc: s, a, x, ...
phia sau:   t, b, x, ...
```

Đỉnh x có thể là đỉnh đầu tiên đã chốt ở cả hai phía, tạo tổng 100. Nhưng đáp án là 99. Hai vùng tìm kiếm đã nối được qua cạnh a->b trước khi có một đỉnh chung được chốt.

Cách đúng phải ghi nhận các đường nối khi xử lý cạnh và chỉ dừng khi phần chưa xét không thể tạo đường rẻ hơn mu.

## 6. Cận trên mu và điều kiện dừng

Sau khi loại các bản ghi cũ và đỉnh đã chốt khỏi đầu hai heap, gọi:

- alpha là khóa nhỏ nhất còn chờ của phía trước.
- beta là khóa nhỏ nhất còn chờ của phía sau.

Nếu đã có một đường với chi phí mu hữu hạn và:

\[
\alpha+\beta\ge\mu,
\]

có thể dừng với đáp án mu, với điều kiện các đường nối giữa vùng đã xử lý của hai phía được cập nhật đúng.

Mu là cận trên từ đường thật. Alpha và beta là các mức thấp nhất mà mỗi phía còn phải mở rộng. Lập luận dừng không nói mọi đường chưa xét đều có tổng ít nhất alpha+beta một cách độc lập với các vùng đã chốt; những đường đã băng qua hai vùng phải được đưa vào mu trước. Hai phần của thuật toán đi cùng nhau.

### Cập nhật mu khi nào?

Một cách cài rõ ràng là:

- Mỗi khi chốt u ở một phía, nếu khoảng cách của phía kia tới u hữu hạn, thử tổng tại u.
- Mỗi khi nới lỏng một cạnh và có khoảng cách hữu hạn ở đầu mút từ phía kia, thử ghép tại đầu mút đó.

Trong mã minh họa, sau khi xét u->v ở phía trước, dùng dF[v]+dB[v] nếu cả hai hữu hạn. Phía sau làm đối xứng trên cạnh đảo. Không cần đợi v đã chốt ở cả hai phía mới có cận trên: một đoạn tạm thời hữu hạn vẫn là đường thật và an toàn để tạo mu.

### Không luôn mở rộng một đỉnh ở mỗi phía

Có thể chọn phía có khóa đầu nhỏ hơn để mở rộng. Cũng có những cách chọn luân phiên hợp lệ nếu vẫn giữ quy tắc cập nhật và dừng đúng.

Cách chọn phía tác động lượng công việc thực tế, không thay thế điều kiện alpha+beta>=mu. Hai phía không nhất thiết xử lý cùng số đỉnh trước khi tìm được đáp án.
## 7. Bài toán hoàn chỉnh: một cặp trên đồ thị có hướng không âm

Cho đồ thị có hướng n đỉnh, m cạnh và hai đỉnh s,t. Mỗi cạnh có trọng số nguyên không âm. Hãy in tổng trọng số nhỏ nhất từ s tới t, hoặc -1 nếu không có đường.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000,\qquad
0\le w\le10^9.
\]

Các đỉnh được đánh số từ 1 tới n. Cho phép cạnh song song và cạnh tự nối. Nếu s=t, đường rỗng có chi phí 0. Không yêu cầu in đường.

### Dữ liệu vào

Dòng đầu chứa n,m,s,t. Mỗi dòng trong m dòng tiếp theo chứa u,v,w, biểu diễn cạnh có hướng u->v trọng số w.

### Dữ liệu ra

In một số nguyên là khoảng cách nhỏ nhất, hoặc -1 nếu không có đường. Vì mọi trọng số không âm, -1 không trùng một đáp án hữu hạn hợp lệ.

### Ví dụ

Dữ liệu vào:

```text
5 5 1 5
1 2 1
2 3 97
3 5 1
1 4 50
4 5 50
```

Kết quả:

```text
99
```

Đường `1->2->3->5` có tổng 99, tốt hơn đường qua 4 có tổng 100. Đây cũng là ca kiểm tra việc không dừng tùy tiện tại một điểm chung đầu tiên.

## 8. Cài đặt C++17 Dijkstra hai chiều

```cpp
#include <algorithm>
#include <functional>
#include <iostream>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

using ll = long long;
const ll INF = 4'000'000'000'000'000'000LL;

struct Edge {
    int to;
    ll weight;
};

using State = pair<ll, int>;
using Heap = priority_queue<State, vector<State>, greater<State>>;

void removeInvalid(Heap& pending,
                   const vector<ll>& dist,
                   const vector<char>& settled) {
    while (!pending.empty()) {
        auto [distance, vertex] = pending.top();
        if (distance == dist[vertex] && !settled[vertex]) {
            break;
        }
        pending.pop();
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, s, t;
    cin >> n >> m >> s >> t;

    vector<vector<Edge>> graph(n + 1);
    vector<vector<Edge>> reverseGraph(n + 1);

    for (int index = 0; index < m; ++index) {
        int u, v;
        ll w;
        cin >> u >> v >> w;
        graph[u].push_back({v, w});
        reverseGraph[v].push_back({u, w});
    }

    if (s == t) {
        cout << 0 << '\n';
        return 0;
    }

    vector<ll> distF(n + 1, INF);
    vector<ll> distB(n + 1, INF);
    vector<char> settledF(n + 1, false);
    vector<char> settledB(n + 1, false);
    Heap pendingF;
    Heap pendingB;

    distF[s] = 0;
    distB[t] = 0;
    pendingF.push({0, s});
    pendingB.push({0, t});

    ll best = INF;

    auto tryJoin = [&](int vertex) {
        if (distF[vertex] != INF && distB[vertex] != INF) {
            best = min(best, distF[vertex] + distB[vertex]);
        }
    };

    while (true) {
        removeInvalid(pendingF, distF, settledF);
        removeInvalid(pendingB, distB, settledB);

        if (pendingF.empty() || pendingB.empty()) {
            break;
        }

        ll minF = pendingF.top().first;
        ll minB = pendingB.top().first;

        if (best != INF && minF + minB >= best) {
            break;
        }

        if (minF <= minB) {
            auto [du, u] = pendingF.top();
            pendingF.pop();
            settledF[u] = true;
            tryJoin(u);

            for (const Edge& edge : graph[u]) {
                int v = edge.to;
                ll candidate = du + edge.weight;
                if (candidate < distF[v]) {
                    distF[v] = candidate;
                    pendingF.push({candidate, v});
                }
                tryJoin(v);
            }
        } else {
            auto [du, u] = pendingB.top();
            pendingB.pop();
            settledB[u] = true;
            tryJoin(u);

            for (const Edge& edge : reverseGraph[u]) {
                int v = edge.to;
                ll candidate = du + edge.weight;
                if (candidate < distB[v]) {
                    distB[v] = candidate;
                    pendingB.push({candidate, v});
                }
                tryJoin(v);
            }
        }
    }

    if (best == INF) {
        cout << -1 << '\n';
    } else {
        cout << best << '\n';
    }

    return 0;
}
```

### Mỗi phía có dữ liệu độc lập

Một đỉnh có thể đã chốt ở phía trước nhưng chưa chốt ở phía sau, hoặc ngược lại. Vì vậy cần settledF và settledB riêng. Không gộp chúng thành một visited rồi bỏ mọi đỉnh đã xuất hiện ở bất kỳ phía nào.

Khi phía sau xử lý cạnh đảo u->v, cạnh gốc là v->u. Candidate=distB[u]+w tương ứng đường từ v đi theo cạnh gốc tới u rồi tiếp tục tới t, nên đúng ý nghĩa của distB[v].

### Vì sao bỏ bản ghi cũ trước khi đọc hai khóa đầu?

Alpha và beta phải là các mức nhỏ nhất còn cần xử lý của hai phía. Một bản ghi đã bị cải thiện hoặc thuộc đỉnh đã chốt không còn đại diện công việc như vậy.

Hàm removeInvalid dọn đầu heap rồi mới lấy minF,minB. Sau khi đã xác nhận đầu hợp lệ và chọn một phía, có thể lấy bản ghi đó để chốt mà không kiểm tra lại trong nhánh, vì giữa hai thao tác không có cập nhật làm thay đổi heap của phía được chọn.

### Vì sao tryJoin không yêu cầu chốt ở cả hai phía?

DistF[v] hữu hạn biểu diễn một đường thật từ s tới v; distB[v] hữu hạn biểu diễn một đường thật từ v tới t. Ghép chúng tạo một hành trình thật, nên tổng không thể nhỏ hơn giá trị tối ưu. Dùng tổng tạm thời chỉ có thể cho cận trên chưa tốt, không tạo đáp án rẻ giả.

Khi một trong hai đoạn tốt hơn, tryJoin ở lần cập nhật sau có thể giảm best. Các lần thử không thay thế điều kiện dừng; chúng chỉ giữ best là chi phí của một hành trình đã biết.

### Số học theo giới hạn của đề

Mỗi phía là Dijkstra không âm. Một khoảng cách đã chốt không vượt chi phí của một đường đơn tối ưu, tối đa (n-1)*10^9 khi hữu hạn. Một giá trị tạm sinh từ đỉnh đã chốt cộng một cạnh có cận không vượt n*10^9.

Tổng ghép hai đoạn hoặc tổng hai khóa đầu không vượt khoảng 2n*10^9 theo giới hạn này. Long long đủ chứa các giá trị đó, trong khi int 32 bit có thể không đủ. INF lớn hơn mọi tổng hữu hạn được dùng và không được đưa vào phép cộng ở tryJoin.

Nếu đổi trọng số hoặc trạng thái, phải kiểm tra lại các tổng trung gian, không chỉ đáp án cuối.

## 9. Chứng minh điều kiện dừng

### Khoảng cách đã chốt của mỗi phía là tối ưu

Mỗi phía thực hiện Dijkstra trên một đồ thị không âm: phía trước trên G, phía sau trên đồ thị đảo. Việc xen kẽ không làm mất thứ tự nhỏ nhất của riêng từng heap, vì khi chọn một phía ta luôn lấy khóa hợp lệ nhỏ nhất của phía đó.

Vì vậy các đỉnh đã chốt ở phía trước có khoảng cách đúng từ s, và các đỉnh đã chốt ở phía sau có khoảng cách đúng tới t. Một đỉnh đã chốt không thể nhận một cải thiện nghiêm ngặt nữa.

### Best luôn là cận trên hợp lệ

Mọi lần tryJoin ghép hai đường thật. Do đó nếu best hữu hạn, tồn tại một hành trình từ s tới t với chi phí best. Nếu có đường tối ưu với chi phí L thì L<=best.

Để dừng, chỉ còn phải loại khả năng L<best.

### Giả sử còn một đường rẻ hơn best

Xét một đường tối ưu P từ s tới t có chi phí L<best, trong lúc hai heap còn không rỗng.

Nếu toàn bộ P đã nằm trong vùng chốt của phía trước, t đã được đạt tới bằng khoảng cách đúng và ghép với distB[t]=0; best không thể lớn hơn L. Tương tự, nếu toàn bộ P đã được chốt phía sau, distF[s]=0 cho cùng mâu thuẫn.

Nếu không, gọi x là đỉnh đầu tiên trên P chưa chốt phía trước, và y là đỉnh cuối cùng trên P chưa chốt phía sau.

Có hai trường hợp:

- **x nằm trước hoặc trùng y trên P.** Phía trước đã xử lý phần ngay trước x, nên heap trước có một lựa chọn tới x không đắt hơn đoạn đầu của P. Vì thế alpha không lớn hơn chi phí đoạn đầu tới x. Tương tự beta không lớn hơn chi phí đoạn cuối từ y tới t. Đoạn ở giữa có chi phí không âm, nên alpha+beta<=L.
- **x nằm sau y.** Có một cạnh trên P nối một đỉnh đã chốt phía trước với một đỉnh đã chốt phía sau. Khi phía chốt sau trong hai đầu xét cạnh đó, dữ liệu khoảng cách của đầu bên kia đã có. Phép nới lỏng và tryJoin đã tạo một cận trên không lớn hơn chi phí P, nên best<=L, mâu thuẫn.

Vậy nếu best vẫn lớn hơn L, chỉ có thể còn trường hợp alpha+beta<=L<best. Khi thuật toán gặp alpha+beta>=best, không có đường như vậy. Kết hợp L<=best, suy ra best=L.

Việc cập nhật các đường nối qua cạnh là phần cần thiết trong trường hợp thứ hai. Chỉ kiểm tra một đỉnh chung đầu tiên mà bỏ cập nhật đó không có cùng chứng minh.

### Nếu một heap rỗng

Sau khi bỏ bản ghi không hợp lệ, một heap rỗng nghĩa phía đó đã xử lý xong toàn bộ vùng tới được tương ứng.

Nếu phía trước rỗng và tồn tại đường tới t, nó đã đạt t với khoảng cách tối ưu và ghép với distB[t]=0. Best đã bằng đáp án. Phía sau rỗng thì lập luận đối xứng qua s.

Nếu best vẫn INF, không có đường từ s tới t. Trường hợp s=t đã được xử lý riêng bằng đường rỗng 0.

## 10. Chi phí và giới hạn của tìm hai chiều

Mỗi đỉnh được chốt tối đa một lần ở mỗi phía. Mỗi cạnh gốc được xét tối đa một lần từ phía trước và một lần qua cạnh đảo từ phía sau. Mỗi phép nới lỏng thành công tạo một bản ghi heap, bản ghi cũ được lấy bỏ tối đa một lần.

Với heap lười, một cận tổng quát an toàn là:

\[
O\bigl((n+m)\log(n+m+2)\bigr)
\]

thời gian và O(n+m) bộ nhớ. Cận theo log(n+m) mô tả được cả trường hợp nhiều cạnh song song. Trong phạm vi đồ thị đơn, thường gặp cách viết O((n+m)log n).

Cận xấu nhất cùng bậc với Dijkstra một chiều, nhưng có thêm đồ thị đảo, hai heap và hai bộ dữ liệu. Lợi ích chủ yếu là khả năng giảm số đỉnh thật sự mở rộng trong một truy vấn một cặp. Không có bảo đảm luôn giảm một nửa thời gian hay luôn xử lý mỗi phía đúng một nửa đường.

Những trường hợp ít lợi ích hoặc có thể tốn thêm công việc gồm:

- Rất nhiều cạnh trọng số 0 ở vùng tìm kiếm, khiến thứ tự ưu tiên không tách rõ hai phía.
- Một phía có vùng phân nhánh lớn, phía kia có hình dạng rất khác.
- Đích đã rất gần và Dijkstra một chiều vốn dừng nhanh.
- Cần khoảng cách từ cùng s tới rất nhiều đích: một lần chạy một nguồn có thể dùng lại tốt hơn nhiều lần tìm hai chiều riêng.

Không cần mã hai chiều cho mọi bài một cặp. Nếu Dijkstra một chiều đã đáp ứng giới hạn và cài đơn giản hơn, đó vẫn là một lựa chọn hợp lý. Khi dùng hai chiều, phải giữ đầy đủ logic cận trên, cận dưới và đồ thị đảo.
## 11. A*: ưu tiên có ước lượng, không phải đoán chi phí tùy ý

A* hướng tìm kiếm tới một đích t bằng cách ưu tiên:

\[
f(u)=g(u)+h(u),
\]

trong đó g(u) là chi phí tốt nhất đã tìm được từ nguồn tới u, còn h(u) là một ước lượng cho chi phí còn lại từ u tới t.

Muốn dùng h để bảo đảm một lời giải tối ưu, cần nêu rõ tính chất của h và cách xử lý những trạng thái được cải thiện sau khi đã mở rộng. Chỉ có tọa độ hình học chưa đủ để kết luận một công thức khoảng cách là heuristic đúng.

### Không đánh giá cao hơn chi phí thật

Một điều kiện thường dùng là h(t)=0 và h(u) không vượt chi phí tối ưu từ u tới t. Ta có thể chọn h không âm trong những mô hình không âm quen thuộc. Tính không đánh giá cao hơn thường gọi là admissible.

Nếu h đánh giá quá cao, một nhánh tốt có thể bị xếp sau đích của một đường đắt hơn. Ví dụ:

```text
s -> a, trong so 1
a -> t, trong so 1
s -> t, trong so 5
```

Chọn h(a)=100, h(t)=0. Sau khi xử lý s, bản ghi a có f=101, bản ghi t có f=5. Dừng khi lấy t sẽ trả 5, trong khi đáp án đúng là 2.

Một heuristic “có vẻ dẫn về đích” không đủ để dùng cho cắt nhánh hoặc dừng tối ưu.

### Tính nhất quán và việc mở lại đỉnh

Heuristic nhất quán, thường gọi là consistent, thỏa với mọi cạnh u->v:

\[
h(u)\le w(u,v)+h(v).
\]

Với h(t)=0, tính chất này bảo đảm h không vượt chi phí của mọi đường tới t. Nó cũng làm f không giảm khi mở rộng dọc một cạnh theo một đường đang xét.

Có thể nhìn qua trọng số biến đổi:

\[
w'(u,v)=w(u,v)+h(v)-h(u)\ge0.
\]

Khi h nhất quán, A* có liên hệ với Dijkstra trên các trọng số không âm biến đổi. Một trạng thái lấy ra với bản ghi tốt nhất có thể được chốt mà không cần mở lại vì một đường tốt hơn đến sau.

Nếu h chỉ không đánh giá cao hơn nhưng **không nhất quán**, một cài đặt khóa vĩnh viễn đỉnh ngay lần mở rộng có thể sai. Một phiên bản A* thích hợp có thể cần mở lại trạng thái khi g giảm và quản lý bản ghi cũ theo g. Khi đó không được giữ nguyên lập luận mỗi đỉnh chỉ mở rộng một lần hoặc cận thời gian của bản chốt một lần.

Không đánh đồng hai yêu cầu: không vượt chi phí thật liên quan bảo đảm hướng tới tối ưu, còn tính nhất quán cho phép cách quản lý trạng thái đơn giản hơn. Cần chọn mã có hợp đồng khớp với điều kiện đã chứng minh.

### Ví dụ heuristic có cơ sở

Trên lưới bốn hướng, mỗi bước đổi một tọa độ đúng một đơn vị và có chi phí ít nhất c>=0, có thể dùng:

\[
h(r,x)
=c\bigl(|r-r_t|+|x-x_t|\bigr).
\]

Mỗi bước làm khoảng cách Manhattan tới đích giảm nhiều nhất 1, còn phí không nhỏ hơn c, nên bất đẳng thức nhất quán được giữ. Vật cản chỉ có thể buộc đi vòng, không làm cận này lớn hơn chi phí thật.

Nếu có cổng dịch chuyển xa với chi phí 0, bước đi có thể giảm khoảng cách Manhattan rất lớn mà gần như không tốn phí. Công thức dùng c>0 như cũ có thể sai. Nếu cận dưới chi phí mỗi bước thực sự chỉ là 0, công thức với c=0 trở thành h=0: vẫn đúng nhưng không giúp định hướng.

Trên bản đồ có tọa độ, khoảng cách thẳng có thể là cận dưới cho chiều dài hành trình nếu trọng số mỗi cạnh ít nhất bằng chiều dài hình học tương ứng. Nếu trọng số là thời gian, tiền phí hoặc có lối tắt đặc biệt, phải xét đơn vị và bất đẳng thức cụ thể trước khi dùng.

### A* không bảo đảm luôn ít công việc hơn

Với h=0, A* trở về thứ tự Dijkstra. Với h yếu, số trạng thái mở rộng có thể gần như không giảm, còn việc tính h thêm chi phí. Tính h chính xác bằng một lần tìm đường từ đích có thể đã tốn công việc tương đương bài gốc nếu chỉ có một truy vấn.

Nhân h với hệ số lớn hơn 1 để tìm nhanh hơn có thể phá tính không vượt chi phí thật. Một biến thể chấp nhận xấp xỉ cần được đề cho phép và phải có bảo đảm riêng; không dùng nó rồi vẫn báo đường ngắn nhất chính xác theo hợp đồng cũ.

## 12. Bucket và hàng đợi dành cho trọng số nguyên

Dijkstra tổng quát dùng heap để chọn khóa nhỏ nhất. Nếu trọng số có miền hẹp, có thể dùng cấu trúc riêng đơn giản hơn hoặc rẻ hơn.

### Trường hợp 0-1 đã có cấu trúc rất mạnh

Mọi cạnh thuộc {0,1} cho phép xử lý các mức liên tiếp bằng deque. Cạnh 0 đưa bản ghi tốt hơn lên đầu, cạnh 1 đưa ra cuối. Với cách quản lý bản ghi đúng, 0-1 BFS đạt O(n+m).

Không coi đây là “Dijkstra bỏ heap” áp dụng cho mọi w không âm. Với trọng số 2,5,100, chỉ thêm đầu khi w=0 và thêm cuối trong các trường hợp khác không bảo toàn thứ tự khoảng cách.

Một queue nới lỏng lặp lại có thể vẫn tìm được kết quả trên một số dữ liệu, nhưng đó không phải chứng minh O(n+m) của 0-1 BFS.

### Trọng số nguyên trong đoạn 0 tới C

Thuật toán bucket kiểu Dial tận dụng trọng số nguyên nhỏ. Mỗi bucket đại diện một mức khoảng cách hoặc một mức theo chỉ số vòng; xử lý mức nhỏ nhất chưa xong rồi nới lỏng sang các mức cách nó tối đa C.

Với cách cài phù hợp và C>=1, một cận thường dùng là:

\[
O(m+nC+n).
\]

Phần nC xuất phát từ việc phải đi qua các mức khoảng cách nguyên; một khoảng cách tối ưu hữu hạn có thể lên tới (n-1)C. Cạnh trọng số 0 phải được xử lý trong cùng mức trước khi tiến quá nó.

Nếu C=10, nC có thể là một lượng hợp lý. Nếu C=10^9, việc quét các mức trống có thể vượt xa heap dù trọng số đều là số nguyên.

Cũng cần phân tích bộ nhớ theo cách cài:

- Dựng một bucket cho mọi mức tới nC có thể cần rất nhiều ô.
- Dùng C+1 bucket vòng tận dụng giới hạn khoảng cách của các cập nhật, nhưng phải quản lý khóa thật, bản ghi cũ và điều kiện chuyển mức đúng.
- Cách lưu để xóa hoặc chuyển bản ghi và cách lưu lười ảnh hưởng số phần tử chờ; không chỉ đếm số bucket.

Không thay heap bằng một vector có kích thước bằng trọng số lớn nhất rồi coi đã tối ưu. Chính miền trọng số nhỏ là điều kiện làm cách làm này đáng cân nhắc.

### Kiểu số và khóa ưu tiên

Những cấu trúc khai thác bit hoặc tính đơn điệu của khóa có thể tận dụng khoảng cách nguyên không âm. Chúng có hợp đồng về loại khóa, thứ tự lấy và cách cập nhật. Không áp dụng nguyên cho số thực hoặc cạnh âm chỉ vì giao diện vẫn có thao tác push và pop.

Nếu khoảng cách vừa long long nhưng trọng số riêng vừa int, cấu trúc ưu tiên vẫn phải nhận đủ độ rộng của **khoảng cách**, không chỉ trọng số từng cạnh. Thu hẹp khóa để giảm bộ nhớ có thể làm sai thứ tự lấy ra.
## 13. Queue không tự khắc phục được cận Bellman–Ford

Một biến thể thường gọi là SPFA dùng queue để chỉ xét lại những đỉnh có khoảng cách vừa thay đổi. Nó có thể tiết kiệm công việc trên nhiều dữ liệu, nhưng vẫn có trường hợp xấu với thời gian O(nm).

Các mẹo thay thứ tự đưa đỉnh vào queue có thể giúp trên một số bộ test. Chúng không tự biến một đồ thị có cạnh âm lớn bất kỳ thành bài được giải trong thời gian gần tuyến tính có bảo đảm.

Khi chọn cho hệ thống chấm:

- Nếu n*m đã nằm trong giới hạn, có thể chọn một cách cài Bellman–Ford phù hợp với yêu cầu phát hiện chu trình âm.
- Nếu n*m quá lớn, trước hết tìm cấu trúc như DAG, miền trọng số, số nguồn ít hoặc một phép biến đổi có chứng minh.
- Không lấy vài ca chạy nhanh làm bằng chứng cận xấu nhất đã thay đổi.

Quản lý inQueue cũng có ý nghĩa riêng: nó tránh thêm trùng một công việc đang chờ trong biến thể đó. Không sao chép quy tắc này sang 0-1 BFS hoặc Dijkstra mà bỏ qua việc một cập nhật tốt hơn phải được đặt lại đúng mức ưu tiên.

Nếu đề cho phép chu trình âm, cần cơ chế nhận diện và phân loại đúng. Một vòng lặp “chạy tới khi queue rỗng” có thể không kết thúc khi các khoảng cách cứ giảm mà không có cận dưới.

## 14. Đổi trọng số bằng thế năng: phải giữ đúng tổng đường

Với đồ thị có cạnh âm nhưng không có chu trình âm, một số phương pháp tính mọi cặp dùng thế năng h(v) để biến cạnh thành:

\[
w'(u,v)=w(u,v)+h(u)-h(v).
\]

Nếu đã xây dựng h sao cho mọi w'>=0, có thể dùng Dijkstra trên trọng số mới. Trên một đường từ s tới t, các phần thế năng ở giữa triệt tiêu:

\[
\sum w'=\sum w+h(s)-h(t).
\]

Vì s,t cố định trong một truy vấn, mọi đường cùng hai đầu được cộng cùng một lượng. Thứ tự tối ưu được giữ, và có thể đổi lại:

\[
d(s,t)=d'(s,t)-h(s)+h(t).
\]

Đây là nguyên lý trong Johnson: thêm một nguồn phụ nối chi phí 0 tới mọi đỉnh, dùng Bellman–Ford để tính thế năng và kiểm tra chu trình âm, sau đó chạy Dijkstra từ những nguồn cần thiết.

Điều kiện và giới hạn gồm:

- Phải có thế năng hợp lệ làm mọi cạnh mới không âm; không chọn h tùy ý.
- Nếu có chu trình âm, bước xây thế năng không tạo ra bộ trọng số không âm hợp lệ cho toàn đồ thị.
- Bước Bellman–Ford vẫn có cận O(nm), có thể là phần quá tốn kém với dữ liệu lớn.
- Nếu cần lưu mọi cặp, O(n^2) ô kết quả vẫn là một giới hạn bộ nhớ. Phép đổi trọng số không làm biến mất đầu ra mọi cặp.

Đừng nhầm phép cộng h(u)-h(v) với cộng một hằng số C vào mọi cạnh để loại số âm. Phần thế năng triệt tiêu theo đường; hằng số trên mỗi cạnh lại tích lũy theo số cạnh, có thể đổi thứ tự tối ưu.

Ví dụ một đường gồm một cạnh trọng số 2 và một đường gồm ba cạnh tổng 1. Cộng 1 cho mỗi cạnh biến chúng thành 3 và 4, đảo thứ tự. Việc trọng số mới hết âm chưa đủ để nói bài mới tương đương.

## 15. Cắt nhánh và dùng lại kết quả cần những giả thiết nào?

### Cắt bằng một đường đã biết

Giả sử đã có một hành trình tới đích với chi phí U. Nếu một nhánh đang ở u có chi phí g và một cận dưới hợp lệ h(u) cho phần còn lại, thì:

\[
g+h(u)\ge U
\]

cho biết nhánh đó không thể tạo lời giải rẻ hơn U. Có thể bỏ nhánh nếu mục tiêu chỉ là tìm chi phí nhỏ nhất hoặc một lời giải tối ưu đã có.

Điều kiện cần là U thực sự đến từ một lời giải hợp lệ và h không đánh giá cao hơn phần chi phí còn lại. Một giá trị U đoán quá nhỏ có thể cắt toàn bộ lời giải thật. Một h quá lớn có thể cắt nhánh tối ưu như phản ví dụ A*.

Nếu cần liệt kê hoặc đếm mọi đường tối ưu, bỏ cả trường hợp bằng U có thể làm mất kết quả. Hợp đồng tìm một lời giải và hợp đồng giữ mọi lời giải tối ưu khác nhau.

Chỉ cắt vì g>=U là trường hợp h=0 trên mô hình mà chi phí còn lại không thể âm. Nếu còn cạnh âm, một nhánh hiện đắt hơn có thể giảm tổng ở phần sau.

### Cắt bằng khả năng tới được đích

Duyệt từ t trên đồ thị đảo cho biết những đỉnh nào có thể đi tới t. Khi tìm từ s, mọi đỉnh ngoài tập này không thể góp vào một đường s tới t và có thể bỏ.

Đây là phép cắt đúng về cấu trúc trên đồ thị tĩnh. Tuy nhiên phải tốn thêm O(n+m) cho bước duyệt và dữ liệu đảo. Với chỉ một truy vấn nhỏ, chi phí này có thể không được bù lại. Với nhiều truy vấn có cùng đích hoặc dữ liệu đảo đã có, lợi ích có thể khác.

Nếu đồ thị đã được tách lớp, kiểm tra khả năng tới đích phải phù hợp trạng thái và tập lớp đích. Việc vị trí u có đường tới t trong đồ thị gốc chưa bảo đảm một trạng thái hết quyền vẫn hoàn tất được điều kiện riêng của bài.

### Dùng lại theo nguồn, theo đích và theo đồ thị

Một vector dist đầy đủ từ s có thể trả nhiều truy vấn cùng nguồn. Đảo cạnh cho phép tận dụng nhiều truy vấn cùng đích. Những cách dùng lại này có thể đáng kể hơn việc tìm hai chiều cho từng cặp độc lập.

Kết quả chỉ có hiệu lực cho đồ thị và trọng số đã dùng để tính. Thêm hoặc xóa cạnh có thể làm đường cũ không tối ưu hoặc không tồn tại. Một phép tìm kiếm dừng sớm cũng chỉ bảo đảm phần kết quả theo điều kiện dừng, không phải một vector khoảng cách hoàn chỉnh.

Nếu giữ cache cho nhiều nguồn, phải tính bộ nhớ. K nguồn với n khoảng cách long long cần khoảng 8Kn byte dữ liệu thuần, chưa kể đồ thị. Có thể xử lý xong một nhóm rồi chỉ giữ các đáp án cần thiết thay vì cache mọi vector.
## 16. Những lỗi khiến tối ưu mất bảo đảm

| Cách làm | Điều bị thiếu | Hướng xử lý |
|---|---|---|
| Dừng Dijkstra ngay khi thêm đích | Đích có thể được giảm sau đó | Chờ lấy bản ghi hợp lệ nhỏ nhất của đích |
| Chốt bằng visited lúc push | Đường đầu tiên chưa chắc tối ưu | Chốt tại thời điểm phù hợp với thuật toán |
| Hai chiều dừng ở lần gặp đầu | Mới có một cận trên, chưa loại đường rẻ hơn | Cập nhật mu và kiểm tra cận hai đầu |
| Phía sau chạy trên đồ thị gốc có hướng | Tính sai hướng khoảng cách | Dùng đồ thị đảo |
| Hai phía dùng chung settled | Chặn việc tìm đoạn còn lại | Lưu dữ liệu riêng cho từng phía |
| Kiểm tra alpha+beta nhưng không cập nhật đường nối qua cạnh | Bỏ mất đường băng qua hai vùng đã chốt | Ghép các khoảng cách khi xử lý và nới lỏng |
| Dùng heuristic quá lớn | Có thể ưu tiên và dừng ở lời giải đắt | Chứng minh cận dưới và điều kiện quản lý đỉnh |
| Heuristic không nhất quán nhưng khóa đỉnh vĩnh viễn | Có thể bỏ một cải thiện cần mở lại | Dùng h nhất quán hoặc phiên bản mở lại phù hợp |
| Nhân heuristic rồi vẫn đòi tối ưu chính xác | Có thể phá điều kiện không đánh giá cao | Chỉ dùng biến thể có hợp đồng xấp xỉ được phép |
| Trọng số nguyên là luôn dùng bucket | Số mức trống có thể quá lớn | Tính nC và bộ nhớ thực tế |
| Có queue là cho rằng gần tuyến tính | Số lần xét lại có thể rất lớn | Dùng cận xấu nhất của chính biến thể |
| Cộng hằng số vào mọi cạnh để hết âm | Làm thay thứ tự đường có số cạnh khác nhau | Dùng phép biến đổi có chứng minh giữ mục tiêu |
| Chỉ dùng cận trên đoán để cắt | Có thể nhỏ hơn mọi lời giải thật | Cận trên phải đến từ một lời giải hợp lệ |
| Cache dist sau một lần dừng sớm như kết quả đầy đủ | Nhầm chưa xử lý với không tới được | Ghi rõ phạm vi đã bảo đảm |
| Dùng kết quả cũ sau cập nhật cạnh | Đường có thể không tối ưu hoặc không còn thật | Xây lại hoặc dùng phương pháp duy trì phù hợp |
| Thêm nhiều kỹ thuật mà không tách giả thiết | Khó biết bước nào phá tính đúng | Nêu bất biến và điều kiện cho từng thay đổi |

Không đánh giá một cách tối ưu chỉ bằng số dòng mã giảm hoặc một lần chạy nhanh hơn. Cần xem nó bỏ công việc nào, vì sao công việc đó không còn cần và dữ liệu nào vẫn được bảo đảm sau khi bỏ.

## 17. Tự kiểm thử Dijkstra hai chiều

### Theo dõi ca 99 và 100

Dùng dữ liệu mẫu với các đỉnh s=1, a=2, b=3, x=4, t=5. Với cách chọn phía khóa đầu nhỏ hơn trong mã, một tiến trình là:

| Sự kiện | min phía trước sau bước | min phía sau sau bước | best |
|---|---:|---:|---:|
| Khởi tạo | 0 | 0 | INF |
| Mở rộng 1 phía trước | 1 | 0 | INF |
| Mở rộng 5 phía sau | 1 | 1 | 100 qua 4 |
| Mở rộng 2 phía trước | 50 | 1 | 99 qua cạnh 2->3 |
| Mở rộng 3 phía sau | 50 | 50 | 99 |
| Kiểm tra hai khóa đầu | 50 | 50 | Dừng vì 100>=99 |

Best=100 xuất hiện trước nhưng không được dùng để dừng ngay. Sau đó cạnh nối 2->3 tạo best=99. Khi tổng hai mức còn chờ là 100, không cần mở rộng đỉnh 4 ở cả hai phía chỉ để tìm lại đường đắt hơn.

### Các ca độc lập cho mã hoàn chỉnh

| Ca | Dữ liệu chính | Đáp án | Điều kiểm tra |
|---|---|---:|---|
| Một đỉnh | n=1, m=0, s=t=1 | 0 | Đường rỗng |
| Nguồn bằng đích trong đồ thị lớn | s=t là một đỉnh cô lập | 0 | Không đòi cạnh thật để có khoảng cách 0 |
| Không có cạnh | n=2, s=1,t=2 | -1 | Heap rỗng và không có đường nối |
| Một cạnh đúng hướng | 1->2 trọng số 7, s=1,t=2 | 7 | Ghép với khoảng cách 0 ở đích |
| Chỉ có hướng ngược | 2->1 trọng số 7, s=1,t=2 | -1 | Phân biệt đồ thị gốc và đảo |
| Nhiều điểm gặp | Dữ liệu mẫu | 99 | Không dừng ở lời giải chung đầu tiên |
| Cạnh song song | 1->2 trọng số 9 và 3 | 3 | Nới lỏng chọn giá trị nhỏ hơn |
| Chu trình miễn phí | 1->2=0,2->1=0,2->3=4 | 4 | Chỉ cập nhật khi giảm nghiêm ngặt |
| Toàn cạnh 0 | Chuỗi dài từ s tới t | 0 | Hai phía không cần tiến cân bằng |
| Có bản ghi cũ | 1->2=10,1->3=1,3->2=1,2->4=1 | 3 | Dùng khóa mới và khoảng cách đúng |
| Hai vùng tách rời | s và t thuộc các vùng không nối có hướng | -1 | Không ghép các đoạn không cùng đỉnh |
| Tổng lớn | Chuỗi bốn cạnh, mỗi cạnh 10^9 | 4000000000 | Long long cho đáp án và tổng trung gian |
| Một phía phân nhánh lớn | Nhiều cạnh không góp vào đường tới t | Theo đường thật rẻ nhất | Không dựa vào giả định hai phía cùng quy mô |

Một dữ liệu đầy đủ kiểm tra bản ghi được cải thiện:

```text
4 4 1 4
1 2 10
1 3 1
3 2 1
2 4 1
```

Kết quả:

```text
3
```

Đường 1->3->2->4 có chi phí 3. Bản ghi tới 2 với giá 10 không được dùng như một khoảng cách đã chốt.

### Đối chiếu độc lập

Trên đồ thị nhỏ không âm, dùng Dijkstra một chiều chạy đầy đủ từ s làm tham chiếu. So kết quả tại t với lời giải hai chiều. Có thể dùng Floyd–Warshall để so nhiều cặp trên cùng đồ thị nhỏ.

Nên thay đổi s,t, thứ tự nhập cạnh và tạo cả đồ thị có hướng không đối xứng. Nếu chỉ thử trên đồ thị vô hướng, lỗi chạy phía sau trên danh sách gốc có thể bị che.

Khi tự tạo dữ liệu, cần có cạnh 0, cạnh song song, tự nối, đường không tồn tại và nhiều đường gần bằng chi phí. Các ca đường ngắn đơn giản không làm lộ mọi điều kiện dừng sai.

Có thể dùng thêm các quan hệ:

- Đảo mọi cạnh và đổi chỗ s,t phải giữ nguyên đáp án.
- Với cạnh không âm, mọi truy vấn s=s trả 0.
- Nhân trọng số với một số nguyên dương c sẽ nhân khoảng cách hữu hạn với c, nếu phép tính vẫn trong phạm vi kiểu số.
- Thêm một cạnh không làm khoảng cách tối ưu tăng.
- Đổi thứ tự cạnh không làm thay đổi chi phí tối ưu.

Các tính chất này hỗ trợ bắt lỗi. Chúng không thay thế đối chiếu độc lập trên nhiều đồ thị nhỏ khi triển khai một điều kiện dừng phức tạp.

### Kiểm tra hiệu quả bằng lượng công việc

Nếu cần đánh giá lợi ích của tìm hai chiều, có thể đếm riêng:

- Số đỉnh được chốt ở mỗi phía.
- Số cạnh được xét.
- Số bản ghi được thêm và số bản ghi cũ bị bỏ.
- Bộ nhớ lớn nhất của hai heap.

So với Dijkstra một chiều trên cùng tập truy vấn và cùng cách lưu dữ liệu. Một lần chạy nhanh hơn có thể do ít việc hơn, cũng có thể do dao động môi trường. Các số đếm giúp hiểu kỹ thuật đã tiết kiệm phần nào mà không thay đổi cận xấu nhất.

Không chỉ đo đồ thị mà hai phía gặp rất sớm. Cần có vùng phân nhánh lệch, cạnh 0, nguồn gần đích, nguồn không tới được đích và nhiều truy vấn cùng nguồn để thấy phạm vi lợi ích.

### Kiểm tra các điều kiện ngoài mã minh họa

Nếu triển khai những biến thể khác của bài học, tạo phản ví dụ đúng với giả thiết đang kiểm tra:

- A*: heuristic quá lớn ở nhánh tối ưu phải làm lộ việc dừng sai; heuristic bằng 0 phải khớp Dijkstra.
- Bucket: thử C nhỏ, C lớn và cạnh 0 để kiểm tra mức ưu tiên và việc quét khoảng trống.
- Cắt theo U: thử một U đến từ đường thật, rồi đối chiếu rằng không mất đáp án tối ưu; không coi một U đoán thấp là dữ liệu hợp lệ cho cơ chế đó.
- Cache: phân biệt một lần chạy đầy đủ với một lần dừng ở đích; không dùng phần chưa bảo đảm để trả lời truy vấn mới.

Không đưa cạnh âm vào mã Dijkstra hai chiều rồi diễn giải một kết quả tình cờ đúng là phạm vi hỗ trợ. Những ca phá giả thiết dùng để nhận diện giới hạn, không mở rộng hợp đồng của mã.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Một cách tối ưu chạy nhanh trên vài ca có đủ để dùng khi vượt cận xấu nhất không?

Không. Cần đối chiếu cận thời gian, bộ nhớ hoặc một giả thiết cấu trúc đã được bảo đảm. Hiệu quả thực nghiệm trên vài ca không chứng minh những dữ liệu khác không gây lượng công việc lớn.

### Câu 2. Vì sao tìm hai chiều phải dùng đồ thị đảo ở phía sau?

Ta cần khoảng cách từ một đỉnh u tới t trong đồ thị gốc. Chạy từ t trên cạnh đảo tạo đúng các đoạn ngược tương ứng. Chạy từ t trên cạnh gốc lại trả khoảng cách từ t tới u, có thể khác hoàn toàn.

### Câu 3. Gặp một đỉnh chung đầu tiên cho biết điều gì?

Nó cho một hành trình hoàn chỉnh và một cận trên, chưa chứng minh tối ưu. Còn có thể có một đường rẻ hơn nối qua cạnh hoặc điểm khác giữa hai vùng tìm kiếm.

### Câu 4. Điều kiện alpha+beta>=mu dùng được độc lập không?

Không. Nó đi cùng hai phép tìm Dijkstra hợp lệ, việc loại bản ghi cũ và cập nhật các đường nối để mu là cận trên tốt nhất đã phát hiện. Bỏ một phần rồi giữ công thức dừng không có cùng chứng minh.

### Câu 5. Tìm hai chiều có luôn giảm một nửa số đỉnh không?

Không. Hình dạng đồ thị, trọng số và vị trí s,t quyết định vùng mở rộng. Cận xấu nhất vẫn cùng bậc Dijkstra một chiều và có thêm dữ liệu cho phía sau.

### Câu 6. A* với h=0 khác gì Dijkstra về thứ tự ưu tiên?

Khi đó f=g, nên trở về ưu tiên theo khoảng cách đã biết như Dijkstra. Không có thông tin hướng tới đích bổ sung từ heuristic.

### Câu 7. Heuristic không vượt chi phí thật đã đủ để khóa mọi đỉnh ngay lần mở rộng chưa?

Chưa đủ cho mọi cách cài. Nếu h không nhất quán, có thể cần mở lại trạng thái khi g được cải thiện. Heuristic nhất quán cho phép cách chốt một lần theo bất đẳng thức cạnh phù hợp.

### Câu 8. Trọng số là số nguyên thì dùng bucket luôn nhanh hơn heap không?

Không. Bucket cần tận dụng miền trọng số nhỏ hoặc cấu trúc khóa cụ thể. C lớn có thể tạo quá nhiều mức trống hoặc quá nhiều bucket so với công việc của heap.

### Câu 9. SPFA có loại được cận O(nm) của Bellman–Ford không?

Không có bảo đảm chung như vậy. Queue có thể giảm nhiều lượt xét trên một số dữ liệu, nhưng vẫn tồn tại trường hợp xấu O(nm). Cần chọn theo giới hạn và cấu trúc đầu vào.

### Câu 10. Vì sao đổi bằng thế năng khác cộng một hằng số vào cạnh?

Thế năng h(u)-h(v) triệt tiêu ở các đỉnh giữa, nên mọi đường cùng hai đầu được đổi cùng một lượng. Hằng số trên mỗi cạnh tích lũy theo số cạnh, có thể thay đổi thứ tự tối ưu.

### Câu 11. Khi nào được cắt một nhánh có g+h>=U?

Khi U là chi phí của một lời giải hợp lệ, h là cận dưới đúng cho phần còn lại và mục tiêu không yêu cầu giữ mọi lời giải đồng hạng bị cắt. Nếu h hoặc U sai, nhánh tối ưu có thể bị loại.

### Câu 12. Vì sao nhiều truy vấn cùng nguồn có thể không nên tìm hai chiều riêng từng cặp?

Một lần tìm một nguồn đầy đủ đã cho khoảng cách tới mọi đích. Chạy riêng từng cặp có thể lặp lại phần lớn công việc, dù mỗi lần có giảm vùng tìm kiếm.

Mỗi biến thể tối ưu cần một hợp đồng cụ thể: điều kiện trọng số, dạng truy vấn, bất biến ưu tiên, tiêu chí dừng và dữ liệu đầu ra còn được bảo đảm. Khi viết được vì sao phần bỏ đi không thể cải thiện đáp án và tính lại được thời gian, bộ nhớ của chính phiên bản đang dùng, mới có cơ sở đưa nó vào lời giải thi đấu.