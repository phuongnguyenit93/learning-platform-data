# Áp dụng min cost flow cho phân bổ có chi phí

Max flow tìm lượng được phân bổ lớn nhất, nhưng có thể trả bất kỳ nghiệm nào đạt lượng đó. Nếu nhận một người vào nhóm A tốn 2 còn vào nhóm B tốn 10, dung lượng đơn thuần chưa cho thuật toán lý do để ưu tiên nhóm A.

Min cost flow bổ sung một chi phí trên mỗi đơn vị đi qua cạnh. Mạng vẫn kiểm soát những lựa chọn được phép và các giới hạn số chỗ; mục tiêu chi phí quyết định cách phân tốt nhất trong những nghiệm có lượng yêu cầu.

Một mô hình cơ bản:

```text
S -> nguoi i -> nhom j -> T
     toi da 1    chi phi c[i][j]    so cho b[j]
```

Bài học xét mục tiêu theo thứ tự ưu tiên:

1. Phân được nhiều người nhất.
2. Trong các cách phân đạt số người đó, làm nhỏ nhất tổng chi phí.

Cài đặt minh họa dùng các đường tăng rẻ nhất trong mạng dư, tìm bằng Bellman–Ford. Cách này chấp nhận chi phí âm trong mạng phân lớp ban đầu và đủ rõ để theo dõi việc hủy một lựa chọn cũ. Với giới hạn lớn hơn, cần đánh giá thêm chi phí của từng lần tìm đường, chẳng hạn cân nhắc thế năng và Dijkstra khi đã thiết lập được điều kiện phù hợp.

## 1. Chọn đúng mục tiêu trước khi chọn thuật toán

Ba yêu cầu nghe gần nhau nhưng không có cùng đáp án:

| Yêu cầu | Điều được cố định hoặc ưu tiên |
|---|---|
| Phân đúng K người với chi phí nhỏ nhất | Lượng bằng K; không đủ K thì không khả thi |
| Phân nhiều người nhất, rồi chi phí nhỏ nhất | Tối đa lượng trước, tối thiểu chi phí sau |
| Tự chọn số người sao cho chi phí nhỏ nhất | Lượng có thể bằng 0; cần quy tắc về việc không phân |

Nếu mọi chi phí không âm và được tự chọn số người, cách không phân ai có chi phí 0. Nó không phải lời giải của bài bắt buộc phân đủ hoặc tối đa số người.

Ngược lại, trong min-cost max-flow, một đường tăng có chi phí dương vẫn phải được dùng nếu nó làm tăng lượng hợp lệ. Không dừng chỉ vì lần phân thêm tiếp theo tốn tiền: số lượng là tiêu chí ưu tiên cao hơn.

### Ví dụ một người có chi phí dương

Một người chỉ phù hợp một nhóm còn chỗ, chi phí phân là 5.

- Đúng K=1: kết quả một người, chi phí 5.
- Nhiều người nhất rồi rẻ nhất: cũng một người, chi phí 5.
- Tự do chọn lượng để chi phí nhỏ nhất: có thể không nhận ai, chi phí 0.

Một điều kiện `nếu đường tăng đắt hơn 0 thì dừng` chỉ có thể phục vụ một hợp đồng mục tiêu riêng được phân tích, không đặt vào mã max-flow min-cost chung của bài này.

### Tối ưu sở thích bằng chi phí âm

Nếu chọn người i vào nhóm j nhận điểm s[i][j], có thể đặt chi phí c[i][j]=-s[i][j] để tối thiểu chi phí tương đương tối đa tổng điểm **ở cùng lượng được chọn**.

Nếu lượng cũng được tự chọn, ý nghĩa sẽ khác. Hãy giữ rõ điều kiện về số người và thứ tự ưu tiên, không chỉ đổi dấu trọng số rồi coi mọi mục tiêu phân bổ giống nhau.

## 2. Dung lượng và chi phí là hai trường khác nhau

Với cạnh e, dung lượng capacity[e] giới hạn lượng f[e], còn cost[e] là chi phí của một đơn vị. Tổng chi phí luồng là:

\[
C(f)=\sum_{e\text{ là cạnh gốc}} f[e]\cdot c[e].
\]

Cần giữ:

\[
0\le f[e]\le\operatorname{capacity}[e],
\]

và bảo toàn luồng ở mọi đỉnh ngoài nguồn,đích.

Một cạnh capacity=3,cost=7 cho đi tối đa ba đơn vị; nếu dùng hai đơn vị thì trả 14. Nó không có nghĩa chỉ cho đúng bảy người, cũng không có nghĩa trả một lần 7 dù gửi bao nhiêu.

### Phí mở nhóm không phải chi phí tuyến tính mỗi người

Nếu mở một nhóm tốn một lần 100, rồi mỗi người thêm vào không tốn nữa, đặt cạnh nhóm->T cost=100 sẽ thu 100 **mỗi đơn vị**. Đó là một bài khác.

Mô hình min cost flow tuyến tính trực tiếp phù hợp khi chi phí cộng theo lượng cạnh. Những chi phí mở cố định, ưu đãi theo số lượng hoặc tương tác giữa các lựa chọn cần mô hình riêng và không luôn biểu diễn được bằng cách gắn một số vào mỗi cạnh hiện có.

### Hai loại trọng số không được tráo vai trò

Điểm hài lòng lớn không được đặt thành dung lượng lớn để mong thuật toán ưu tiên. Dung lượng lớn cho phép nhiều lượng hơn, có thể phá giới hạn mỗi người. Chi phí mới là trường dùng để so độ đắt của các lựa chọn có cùng lượng.

Ngược lại, chi phí rất cao không có nghĩa cạnh bị cấm. Nếu chỉ có cạnh đắt ấy để tăng số người trong mục tiêu ưu tiên số lượng, thuật toán vẫn có thể dùng. Cặp không được phép phải không có cạnh hoặc có dung lượng 0 theo mô hình phù hợp.

## 3. Dựng mạng phân người vào nhóm

Có P người, G nhóm. Nhóm j có b[j] chỗ. Chỉ một số cặp (i,j) được phép, mỗi cặp có chi phí c[i][j]. Mỗi người thuộc nhiều nhất một nhóm.

Đánh số đỉnh mạng:

\[
S=0,\quad\operatorname{person}(i)=i,
\quad\operatorname{group}(j)=P+j,
\quad T=P+G+1.
\]

Tạo các cạnh gốc:

| Cạnh | Dung lượng | Chi phí mỗi đơn vị |
|---|---:|---:|
| S->người i | 1 | 0 |
| Người i->nhóm j nếu phù hợp | 1 | c[i][j] |
| Nhóm j->T | b[j] | 0 |

Một đơn vị đi qua một người và một nhóm tương ứng nhận người ấy vào nhóm. Nguồn giới hạn mỗi người một lần, các cạnh giữa giữ điều kiện phù hợp, cạnh cuối giới hạn tổng số người của mỗi nhóm.

Chi phí đường S-i-j-T đúng bằng c[i][j]. Tổng chi phí các đơn vị đúng bằng chi phí của cách phân, không tính thêm một khoản vô nghĩa ở nguồn hay đích.

### Chứng minh hai chiều của mô hình

Với một cách phân hợp lệ, gửi một đơn vị theo S-i-j-T cho mỗi người được nhận. Các dung lượng và bảo toàn đều thỏa; giá trị luồng bằng số người, chi phí luồng bằng tổng chi phí phân.

Ngược lại, với một luồng nguyên, mỗi cạnh S->i chỉ mang 0 hoặc 1. Nếu mang 1, bảo toàn tại i buộc đúng một cạnh người->nhóm mang 1. Chọn nhóm ấy cho người i. Bảo toàn và dung lượng ở nhóm bảo đảm không vượt b[j]. Chi phí được giữ đúng theo cạnh giữa đã chọn.

Dung lượng nguyên và các lần tăng nguyên cho một nghiệm nguyên. Điều đó đủ cho mỗi người là một đơn vị không chia nhỏ trong mô hình này. Nó không tự giải bài một tác vụ cỡ d phải được gửi nguyên d đơn vị vào cùng một nhánh: luồng nguyên vẫn có thể chia d thành các số nguyên nhỏ hơn.

### Mạng ban đầu không có chu trình có hướng

Các cạnh gốc chỉ đi S->người->nhóm->T. Với luồng 0, cạnh dư ngược chưa có dung lượng, nên mạng dư ban đầu là một DAG theo các lớp. Nó không có chu trình âm, kể cả khi vài c[i][j] âm.

Tính chất này quan trọng cho thuật toán đường tăng rẻ nhất sẽ dùng. Nó không phải một bảo đảm cho mọi mạng min cost flow tổng quát có chi phí âm.

## 4. Cạnh dư ngược phải có chi phí đối dấu

Một cạnh gốc u->v có chi phí c và luồng f. Tăng f thêm delta tốn thêm delta*c. Hủy bớt delta phải hoàn lại chính delta*c, nên cạnh dư ngược có chi phí -c.

Khởi tạo một cặp:

```text
u -> v: residual = capacity, cost = c
v -> u: residual = 0,        cost = -c
```

Khi đẩy delta theo id:

```cpp
edges[id].residual -= delta;
edges[id ^ 1].residual += delta;
```

Chi phí tổng tăng delta*edges[id].cost theo chiều thực sự đi trong mạng dư. Nếu đi ngược một cạnh giá 100, phần đó đóng góp -100 vì đang hủy chi phí đã trả.

### Không đặt chi phí ngược bằng 0

Giả sử người A đã vào nhóm X với giá 4. Sau này chuyển A sang Y với giá 6. Phần thay lựa chọn có chi phí tăng đúng 6-4=2.

Nếu cạnh ngược chỉ có giá 0, thuật toán sẽ tính phần chuyển là 6, không hoàn lại 4 đã hủy. Chi phí các đường tăng và lựa chọn tiếp theo đều có thể sai.

Không đặt chi phí ngược cùng dấu với cạnh thuận. Đi hoàn tác không phải mua thêm một lần cùng dịch vụ.

### Hai cạnh gốc đối hướng, nếu có, cần hai cặp riêng

Cạnh dư ngược là quyền giảm lượng cũ, không phải một cạnh gốc độc lập với dung lượng và phí riêng. Trong thư viện mạng tổng quát, nếu có cả u->v và v->u ở đầu vào, mỗi cạnh phải giữ cặp của chính nó.

Mạng phân lớp của bài không tạo cặp gốc ngược chiều, nhưng cách lưu id ghép cặp toàn cục vẫn giữ được sự phân biệt đó.

## 5. Vì sao không chọn cặp rẻ nhất một cách tham lam?

Có hai người, hai nhóm, mỗi nhóm một chỗ:

| Người | Nhóm 1 | Nhóm 2 |
|---|---:|---:|
| 1 | 1 | 2 |
| 2 | 1 | 100 |

Nếu chọn người 1 vào nhóm 1 trước vì giá 1, rồi cố định nó, phân đủ người 2 vào nhóm 2 tốn 100. Tổng bằng 101.

Cách tốt hơn là người 1 vào nhóm 2 giá 2, người 2 vào nhóm 1 giá 1, tổng 3. Chỉ hai lựa chọn cục bộ rẻ ở đầu không đủ biết cách dùng các chỗ hạn chế về sau.

Sau khi đã có luồng S->người 1->nhóm 1->T giá 1, còn đường dư:

```text
S -> nguoi 2 -> nhom 1 -> nguoi 1 -> nhom 2 -> T
```

Chi phí đường dư là:

\[
1+(-1)+2=2.
\]

Đẩy thêm một đơn vị theo đường ấy chuyển người 1 sang nhóm 2 và nhận người 2 vào nhóm 1. Tổng tăng từ 1 lên 3, không phải cộng thêm một cách phân mới mà giữ cả cách cũ.

Một đường tăng có thể đi qua nhiều lớp theo hướng ngược rồi thuận khi sửa nghiệm. Chỉ các **cạnh gốc** luôn đi theo lớp; mạng dư sau khi có luồng không còn là DAG bốn tầng đơn giản như lúc đầu.
## 6. Thuật toán đường tăng rẻ nhất liên tiếp

Bắt đầu bằng luồng 0, tổng chi phí 0. Trong mỗi vòng:

1. Chỉ xét cạnh dư có dung lượng dương.
2. Tìm đường từ S tới T có **tổng chi phí nhỏ nhất** trong mạng dư hiện tại.
3. Nếu không có đường, kết thúc: không thể tăng lượng nữa.
4. Lấy lượng tăng không vượt nút thắt dung lượng của đường và phần lượng còn cần.
5. Cập nhật cặp cạnh dư trên toàn đường.
6. Cộng lượng tăng nhân chi phí đường vào tổng chi phí.

Trong mạng phân người, mỗi đường bắt đầu bằng một cạnh nguồn dung lượng 1. Mỗi lần tăng thành công vì vậy tăng đúng một người, dù có thể chuyển nhóm của nhiều người cũ ở giữa đường dư.

Thuật toán giữ bất biến: sau khi tăng được f đơn vị, luồng hiện tại có chi phí nhỏ nhất trong các luồng nguyên cùng giá trị f. Không chỉ tăng tới max flow rồi sửa chi phí riêng bằng một quy tắc tham lam không có chứng minh.

### Chọn Bellman–Ford trong bản minh họa

Cạnh dư ngược có chi phí âm ngay cả khi mọi chi phí gốc ban đầu không âm. Vì vậy không chạy Dijkstra trực tiếp trên các chi phí dư này với giả thiết chúng đều không âm.

Bellman–Ford xử lý cạnh âm khi không có chu trình âm liên quan đường tìm kiếm. Duyệt tối đa V-1 lượt nới lỏng mọi cạnh dư, bỏ những cạnh có dư 0 hoặc đầu chưa có khoảng cách hữu hạn. Nếu một lượt không cập nhật gì, dừng tìm đường sớm.

Lưu previousEdge[v] khi một khoảng cách tới v giảm nghiêm ngặt. Nó xác định đúng cạnh dư đã dùng, kể cả một hướng ngược. Khi truy vết, đi từ T về S theo đầu from của các cạnh này.

Trong mô hình đang giải, mạng dư ban đầu không có chu trình. Các lần tăng theo đường rẻ nhất giữ tính tối ưu theo từng giá trị luồng, và do đó không tạo chu trình dư âm có thể làm giảm chi phí ở cùng lượng. Phần chứng minh bên dưới giải thích điều kiện này; mã không được đem dùng cho một mạng chi phí âm tùy ý mà không xét chu trình.

### Không dùng số cạnh ít nhất thay tổng chi phí nhỏ nhất

Một đường tăng dài hơn có thể rẻ hơn vì có bước hoàn lại chi phí cũ. BFS thông thường chỉ tìm đường có ít cạnh, không làm nhỏ nhất tổng cost.

Dinic cũng không tự thành min cost flow bằng cách thêm một trường cost vào cạnh nhưng vẫn chọn cạnh đúng level tùy ý. Bước chọn đường hoặc luồng cần đáp ứng mục tiêu chi phí, không chỉ tăng lượng.

## 7. Bài toán hoàn chỉnh

Có P người, G nhóm. Mỗi nhóm j có b[j] chỗ. Cho A cặp phù hợp, mỗi cặp (i,j) có chi phí nguyên c[i][j], có thể âm.

Mỗi người được nhận vào tối đa một nhóm phù hợp. Mỗi nhóm không vượt số chỗ. Cần:

1. Tối đa số người được nhận.
2. Trong các nghiệm cùng đạt số người lớn nhất, tối thiểu tổng chi phí.
3. In một cách phân đạt cả hai tiêu chí.

Ràng buộc:

\[
1\le P,G\le80,\qquad 0\le A\le2000,
\]

\[
0\le b[j]\le P,\qquad |c[i][j]|\le10^6.
\]

Mỗi cặp phù hợp xuất hiện tối đa một lần. Có thể có người không có lựa chọn hoặc nhóm 0 chỗ. Không có yêu cầu số người tối thiểu ở nhóm, không có phí mở nhóm cố định và không có xung đột giữa các người cùng nhóm ngoài số chỗ.

### Dữ liệu vào

Dòng đầu chứa P,G,A. Dòng thứ hai chứa G số chỗ b[1],...,b[G]. Tiếp theo là A dòng i,j,c với 1<=i<=P,1<=j<=G.

### Dữ liệu ra

Dòng đầu in F,C: số người lớn nhất và chi phí nhỏ nhất khi nhận đúng F người. Dòng thứ hai in P số assigned[i], bằng số nhóm nếu được nhận hoặc 0 nếu chưa được nhận.

Chi phí C có thể âm, bằng 0 hoặc dương. Không in IMPOSSIBLE chỉ vì không nhận đủ P người: bài yêu cầu nghiệm tốt nhất có thể, không bắt buộc mọi người đều nhận.

### Ví dụ

Dữ liệu vào:

```text
2 2 4
1 1
1 1 1
1 2 2
2 1 1
2 2 100
```

Kết quả:

```text
2 3
2 1
```

Mỗi nhóm nhận một người. Người 1 vào nhóm 2, người 2 vào nhóm 1 cho tổng 3, tốt hơn cách giữ người 1 ở nhóm 1 rồi nhận người 2 vào nhóm 2 giá 101.

### Ví dụ số lượng được ưu tiên hơn chi phí

Một nhóm có một chỗ, hai người đều phù hợp, chi phí lần lượt -5 và 2. Max flow là 1; chi phí nhỏ nhất ở lượng 1 là -5. Chọn người đầu là đúng.

Nếu tăng nhóm lên hai chỗ, nghiệm phải nhận cả hai người, F=2,C=-3. Nếu hai chi phí là 5 và 7, vẫn phải nhận cả hai và trả C=12. Không bỏ người có giá dương để làm tổng nhỏ hơn nhưng mất tiêu chí số lượng.

## 8. Cài đặt C++17 dùng Bellman–Ford trên mạng dư

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <utility>
#include <vector>
using namespace std;

using ll = long long;

class MinCostFlow {
    struct Edge {
        int from;
        int to;
        int residual;
        ll cost;
    };

    int vertexCount;
    vector<Edge> edges;

public:
    explicit MinCostFlow(int n) : vertexCount(n) {}

    int addEdge(int from, int to, int capacity, ll cost) {
        int id = static_cast<int>(edges.size());
        edges.push_back({from, to, capacity, cost});
        edges.push_back({to, from, 0, -cost});
        return id;
    }

    int flowOnEdge(int forwardId) const {
        return edges[forwardId ^ 1].residual;
    }

    // Hop dong cua cach dung trong bai:
    // source != sink; mang phan lop ban dau khong co chu trinh;
    // moi don vi tu source qua mot nguoi co dung luong 1.
    pair<int, ll> run(int source, int sink, int limit) {
        const ll INF = numeric_limits<ll>::max() / 4;
        int totalFlow = 0;
        ll totalCost = 0;
        vector<ll> distance(vertexCount);
        vector<int> previousEdge(vertexCount);

        while (totalFlow < limit) {
            fill(distance.begin(), distance.end(), INF);
            fill(previousEdge.begin(), previousEdge.end(), -1);
            distance[source] = 0;

            for (int phase = 0; phase < vertexCount - 1; ++phase) {
                bool changed = false;
                for (int id = 0; id < static_cast<int>(edges.size()); ++id) {
                    const Edge& edge = edges[id];
                    if (edge.residual == 0 || distance[edge.from] == INF) {
                        continue;
                    }
                    ll candidate = distance[edge.from] + edge.cost;
                    if (candidate < distance[edge.to]) {
                        distance[edge.to] = candidate;
                        previousEdge[edge.to] = id;
                        changed = true;
                    }
                }
                if (!changed) {
                    break;
                }
            }

            if (distance[sink] == INF) {
                break;
            }

            int amount = limit - totalFlow;
            for (int v = sink; v != source; ) {
                int id = previousEdge[v];
                amount = min(amount, edges[id].residual);
                v = edges[id].from;
            }

            for (int v = sink; v != source; ) {
                int id = previousEdge[v];
                edges[id].residual -= amount;
                edges[id ^ 1].residual += amount;
                v = edges[id].from;
            }

            totalFlow += amount;
            totalCost += 1LL * amount * distance[sink];
        }
        return {totalFlow, totalCost};
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int people, groups, allowedCount;
    cin >> people >> groups >> allowedCount;
    vector<int> seats(groups + 1);
    for (int j = 1; j <= groups; ++j) {
        cin >> seats[j];
    }

    int source = 0;
    int sink = people + groups + 1;
    MinCostFlow flow(sink + 1);

    for (int i = 1; i <= people; ++i) {
        flow.addEdge(source, i, 1, 0);
    }
    for (int j = 1; j <= groups; ++j) {
        flow.addEdge(people + j, sink, seats[j], 0);
    }

    vector<vector<pair<int, int>>> choices(people + 1);
    for (int index = 0; index < allowedCount; ++index) {
        int i, j;
        ll cost;
        cin >> i >> j >> cost;
        int id = flow.addEdge(i, people + j, 1, cost);
        choices[i].push_back({j, id});
    }

    auto [maximumAssigned, minimumCost] = flow.run(source, sink, people);
    vector<int> assigned(people + 1, 0);
    for (int i = 1; i <= people; ++i) {
        for (auto [group, id] : choices[i]) {
            if (flow.flowOnEdge(id) == 1) {
                assigned[i] = group;
                break;
            }
        }
    }

    cout << maximumAssigned << ' ' << minimumCost << '\n';
    for (int i = 1; i <= people; ++i) {
        if (i > 1) {
            cout << ' ';
        }
        cout << assigned[i];
    }
    cout << '\n';
    return 0;
}
```

### Lưu đúng cạnh dư khi tìm đường

PreviousEdge là id trong vector toàn cục, không chỉ là đỉnh trước. Hai bản ghi cùng nối hai đỉnh có thể mang chi phí khác nhau, hoặc một bản ghi là hướng hủy của một lựa chọn cũ.

Truy vết theo id giữ đúng dung lượng nút thắt, chi phí và cặp id^1 phải cập nhật. Chỉ nhớ previousVertex rồi tìm một cạnh bất kỳ giữa hai đầu có thể chọn sai bản ghi.

### Chi phí đường dư là lượng thay đổi, không phải tổng nghiệm mới

Distance[sink] gồm cả những khoản cost âm khi hủy cạnh cũ. TotalCost mới bằng totalCost cũ cộng amount*distance[sink]. Không đặt totalCost=distance[sink] vì mỗi lần tìm đường chỉ mô tả thay đổi của một lần tăng.

Với ví dụ, đường tăng đầu giá 1, đường tăng sau giá 2, tổng cuối 3. Giá 2 của lần sau không phải chi phí toàn bộ cách phân hai người.

### Khôi phục sau khi đã sửa hết các lựa chọn

Mỗi cặp dư khởi tạo residual thuận bằng capacity và residual ngược bằng 0. Dư ngược của id thuận bằng luồng cuối trên cạnh gốc đó. Với cạnh người->nhóm dung lượng 1, nó bằng 1 đúng khi người được phân vào nhóm ấy.

Choices chỉ lưu các cạnh phù hợp gốc, không lưu cạnh dư nhóm->người. Việc một đường tăng từng dùng một cặp không buộc cặp ấy còn được chọn ở cuối; cạnh có thể bị hủy ở lần sau.

### Vì sao limit bằng P vẫn trả max flow thật?

Tổng dung lượng đi ra S bằng P, nên không thể phân nhiều hơn P người. Nếu run đạt limit=P, đã đạt lượng tối đa có thể. Nếu dừng sớm vì không có đường dư, lượng hiện tại cũng là max flow theo điều kiện hết đường tăng.

Với bài đúng K<=P, có thể gọi cùng cơ chế với limit=K rồi kiểm tra F=K. Nếu F<K, không có cách phân đúng K; nếu đủ, C là chi phí nhỏ nhất ở lượng K. Khi K>P thì không thể ngay từ giới hạn mỗi người một lần.

### Phạm vi của lớp minh họa

Mã không phát hiện hoặc hủy chu trình âm trong một mạng tùy ý; tính không có chu trình dư âm dựa vào mạng phân lớp ban đầu và các đường tăng rẻ nhất của bài.

Dung lượng kiểu int và chi phí kiểu long long được chọn theo giới hạn. Các lần run thay đổi residual; đối tượng không tự quay về mạng đầu vào sau khi trả kết quả. Một lần kiểm tra độc lập khác cần dựng lại hoặc có quy trình tiếp tục được phân tích đúng.
## 9. Vì sao các đường tăng rẻ nhất cho chi phí tối ưu?

Tính đúng cần nhiều hơn khẳng định mỗi lần đã chọn một đường rẻ. Một lựa chọn hiện tại có thể ảnh hưởng những lượt sau; mạng dư phải cho sửa các lựa chọn đó, và lời giải cần một bất biến tối ưu theo lượng luồng.

Trong mô hình bài chính, mỗi lần tăng đúng một đơn vị. Gọi f_k là luồng sau khi đã nhận k người. Ta chứng minh:

> F_k có chi phí nhỏ nhất trong mọi luồng nguyên có giá trị k.

### Cơ sở: luồng 0 trên mạng ban đầu

Mạng cạnh gốc chỉ đi qua các lớp S,người,nhóm,T và không có chu trình. Luồng 0 có chi phí 0. Không có một vòng luồng độc lập nào có thể làm chi phí âm ở cùng giá trị 0.

Vì vậy luồng khởi tạo là tối ưu ở lượng 0. Đây là bước mà một mạng tổng quát chứa chu trình âm có thể không thỏa: luồng 0 chưa chắc rẻ nhất trong các luồng có giá trị 0.

### Luồng tối ưu ở lượng cố định không có chu trình dư âm

Giả sử mạng dư của một luồng tối ưu f có một chu trình tổng chi phí âm, tất cả cạnh trên đó còn dư dương. Đẩy một lượng nguyên dương không vượt nút thắt quanh chu trình:

- Không đổi giá trị ròng từ S tới T.
- Giữ bảo toàn tại mọi đỉnh vì lượng vào và ra chu trình bằng nhau.
- Không vượt dung lượng nhờ dùng cạnh dư.
- Làm tổng chi phí giảm.

Điều đó trái với tối ưu của f ở cùng lượng. Vì vậy mạng dư tại mỗi bước bất biến không có chu trình âm.

Các chu trình tổng 0 có thể tồn tại. Chúng không làm giảm chi phí và không phá tính tồn tại của đường rẻ nhất hữu hạn. Một đường ngắn nhất có thể được chọn đơn bằng cách bỏ những đoạn lặp không giúp giảm tổng.

### So với một luồng bất kỳ có thêm một đơn vị

Giả sử f_k đã tối ưu. Xét một luồng nguyên g có giá trị k+1. Sự khác nhau giữa g và f_k được biểu diễn bằng những thay đổi khả thi trong mạng dư của f_k:

- Nếu g dùng một cạnh gốc nhiều hơn, đó là lượng đi theo hướng dư thuận.
- Nếu g dùng ít hơn, đó là lượng đi theo hướng dư ngược, có chi phí đối dấu.

Lượng thay đổi có giá trị ròng 1 từ S tới T. Có thể phân rã nó thành một đường S-T mang một đơn vị cùng các chu trình dư. Các chu trình không có chi phí âm vì f_k tối ưu.

Nếu L là chi phí đường S-T rẻ nhất trong mạng dư hiện tại, suy ra:

\[
C(g)-C(f_k)\ge L.
\]

Thuật toán gửi một đơn vị theo chính đường rẻ nhất và tạo một luồng khả thi f_(k+1) có:

\[
C(f_{k+1})=C(f_k)+L.
\]

Nó đạt cận dưới của mọi g, nên tối ưu ở giá trị k+1. Quy nạp giữ bất biến qua mọi lượt thành công.

Trong cài đặt bài chính, nút thắt của đường luôn là 1 vì nguồn chỉ cấp một đơn vị cho mỗi người. Chứng minh theo từng k vì vậy khớp trực tiếp với mỗi lần cập nhật của mã.

### Vì sao kết quả cuối ưu tiên đúng số lượng rồi chi phí?

Thuật toán không bỏ một đường tăng chỉ vì chi phí dương. Nó tiếp tục tới lượng P, vốn là cận trên, hoặc tới khi không còn đường dư S-T, vốn là điều kiện max flow.

Gọi lượng cuối là F. Theo tính đúng của đường tăng, không có cách phân nhiều hơn F người. Theo bất biến vừa chứng minh, trong những luồng cùng giá trị F, chi phí hiện tại nhỏ nhất.

Mô hình bảo toàn số người và tổng chi phí theo hai chiều, nên cách phân được in tối ưu theo đúng thứ tự yêu cầu. Không cần một hằng số phạt lớn để gộp hai tiêu chí trong bản giải này.

### Chi phí khôi phục phải khớp chi phí đã tích lũy

Mọi đường tăng làm tổng thay đổi amount nhân tổng chi phí các cạnh dư trên đường. Cạnh ngược hoàn lại đúng phần chi phí cũ bị hủy, nên tích lũy từ 0 bằng tổng f[e]*cost[e] của các cạnh gốc cuối cùng.

Chỉ những cạnh người->nhóm mang chi phí khác 0. Vì vậy cộng c[i][assigned[i]] trên những người được nhận phải cho đúng minimumCost. Đây là một quan hệ có thể kiểm tra độc lập với các lần tìm đường.

## 10. Độ phức tạp và cận số học

Đặt:

\[
V=P+G+2,\qquad E=P+G+A,
\]

với E là số cạnh gốc; mạng dư lưu 2E bản ghi.

Một lần Bellman–Ford dùng tối đa V-1 lượt quét các bản ghi, có thời gian O(VE). Truy vết và cập nhật một đường đơn mất O(V). Khởi tạo khoảng cách O(V) đã nằm trong cận này khi có cạnh.

Mỗi lần tăng nhận thêm một người và tổng không vượt P. Có không quá P lần tăng thành công, cùng tối đa một lần tìm không ra đường trước khi dừng. Một cận tổng quát cho mã trong mô hình này là:

\[
O\bigl((P+1)V(E+1)\bigr).
\]

Có thể viết gọn O(PVE) trong trường hợp các đại lượng dương thông thường. Các số cộng 1 trong cận đầy đủ giữ cả phần khởi tạo khi không có cặp phù hợp hoặc ít cạnh.

Đồ thị dư, các danh sách khôi phục và mảng theo đỉnh dùng:

\[
O(V+E+P+G)=O(P+G+A)
\]

bộ nhớ. Mã chỉ giữ một bộ khoảng cách và cạnh trước cho lần tìm đường hiện tại, không lưu lịch của mọi đường tăng.

Với P,G<=80,A<=2000, số lượt quét có một cận cụ thể để đối chiếu giới hạn. Không dùng nguyên cài đặt này cho hàng trăm nghìn người chỉ vì max flow đơn thuần trên mô hình tương tự từng chạy được bằng Dinic.

### Số lần tăng phụ thuộc điều gì?

Ở bài chính, P vừa là cận lượng vừa là một kích thước đối tượng trong đầu vào, nên dùng P trong phân tích có ý nghĩa rõ ràng.

Trong mạng khác với dung lượng rất lớn, một phương án tăng từng đơn vị có thể có số vòng phụ thuộc giá trị lượng cần gửi, không chỉ số bit để biểu diễn lượng. Có thể gửi cả nút thắt để giảm số vòng trong nhiều trường hợp, nhưng vẫn phải phân tích chính thuật toán và cấu trúc mạng mới.

Không suy một cận mạnh cho mọi min cost flow chỉ từ số vòng nhỏ của bài phân người đơn vị.

### Khoảng cách và tổng chi phí dùng số có dấu

Chi phí cạnh có thể âm, chi phí cạnh dư ngược cũng có dấu. Không lưu distance hoặc totalCost bằng kiểu không dấu, vì một giá trị âm hợp lệ sẽ biến thành số dương rất lớn.

Trong bài, mọi cách phân có tối đa P người và mỗi người trả một chi phí có trị tuyệt đối không quá 10^6. Do đó:

\[
|C|\le P\cdot10^6\le8\cdot10^7.
\]

Các khoảng cách dư tạm có thể khác chi phí của một cặp đơn lẻ vì chứa nhiều bước đổi chỗ. Khi không có chu trình âm, đường rẻ nhất có thể chọn đơn với không quá V-1 cạnh; chi phí mỗi cạnh dư có trị tuyệt đối không quá 10^6. Cận này vẫn nằm rất xa giới hạn long long.

Mã dùng long long cho cost,distance,totalCost và phép nhân amount*distance. Chỉ cộng từ distance hữu hạn, không cộng INF với chi phí âm. Nếu đổi P,G hoặc miền chi phí, phải tính lại cả khoảng cách dư và tích lượng nhân chi phí, không chỉ chi phí một người.

## 11. Khi muốn dùng thế năng và Dijkstra

Bellman–Ford được chọn để phần xử lý cạnh âm trực tiếp. Với mạng lớn hơn, mỗi lần tìm O(VE) có thể quá đắt. Một hướng thường dùng là gán thế năng h[v] sao cho mọi cạnh dư đang được xét có chi phí rút gọn không âm:

\[
c_h(u,v)=c(u,v)+h[u]-h[v]\ge0.
\]

Khi ấy có thể chạy Dijkstra theo c_h, thay vì chạy Dijkstra trên chi phí dư gốc có thể âm.

### Vì sao đường rẻ nhất được giữ nguyên?

Trên một đường từ S tới T, các phần thế năng ở giữa triệt tiêu:

\[
\sum c_h=\sum c+h[S]-h[T].
\]

Mọi đường cùng hai đầu được cộng cùng một hằng số, nên thứ tự chi phí được giữ. Sau khi biết khoảng cách rút gọn d_h[T], chi phí gốc của đường là:

\[
d_h[T]-h[S]+h[T],
\]

với h là thế năng đang dùng trong lần tìm đó.

Đây là phép đổi theo **hai đầu của từng cạnh**. Nó khác cộng một hằng số C vào mọi cạnh để loại số âm; cách cộng C bị nhân theo số cạnh đường và có thể đổi thứ tự tối ưu.

### Khởi tạo và cập nhật cần chứng minh

Nếu mọi cạnh dư dương ban đầu đều có chi phí không âm, h=0 là lựa chọn hợp lệ. Nếu có chi phí âm, h=0 chưa đáp ứng điều kiện; có thể cần tính một thế năng hợp lệ bằng thuật toán thích hợp với giả thiết không có chu trình âm.

Với nguồn cố định, sau một lần Dijkstra, quy tắc thường dùng cập nhật h[v]+=d_h[v] trên những đỉnh có khoảng cách hữu hạn. Với một cạnh dư giữa các đỉnh tới được:

\[
d_h[v]\le d_h[u]+c_h(u,v),
\]

nên chi phí rút gọn mới không âm. Trên các cạnh của đường ngắn nhất được chọn, bất đẳng thức đạt dấu bằng; các cạnh dư ngược mới được mở vì thế có chi phí rút gọn bằng 0 sau cập nhật.

Không cộng INF vào h của đỉnh không tới được. Điều kiện về vùng tới được và việc các cạnh mới xuất hiện phải được giữ đúng khi tiếp tục cùng mạng, cùng nguồn. Một thư viện hỗ trợ đổi nguồn hoặc chỉnh mạng cần hợp đồng thế năng tương ứng, không dùng lại các giá trị cũ tùy ý.

### Cạnh ngược âm vẫn có thể dùng Dijkstra sau đổi chi phí

Cạnh dư ngược có cost gốc âm không làm Dijkstra rút gọn sai nếu c_h của nó không âm. Điều cần kiểm tra là **trọng số thực sự dùng trong heap**, không chỉ dấu của cost gốc.

Ngược lại, chỉ thêm một vector tên potential mà chưa bảo đảm bất đẳng thức c_h>=0 không đủ biến một Dijkstra trên cạnh âm thành đúng.

### Phân tích lại chi phí cả quá trình

Nếu có L lần tăng, mỗi lần Dijkstra heap có chi phí theo V,E và số bản ghi, cùng chi phí khởi tạo thế năng. Với mạng phân đơn vị, L không vượt P. Phải cộng phần khởi tạo và số vòng, không chỉ báo một lần Dijkstra.

Bản Bellman–Ford trong bài giữ cài đặt đơn giản theo giới hạn nhỏ, nên không đưa thế năng vào mã chính. Chọn phiên bản nhanh hơn cần giữ cả tính đúng lẫn các chi tiết cập nhật, không phải thay tên thuật toán tìm đường mà bỏ điều kiện số học.

## 12. Chu trình âm trong một mạng tổng quát

Một luồng tối thiểu chi phí ở lượng cố định không được có chu trình dư âm. Nếu mạng ban đầu đã chứa chu trình âm có dung lượng dương, luồng 0 có thể chưa tối ưu ngay ở lượng 0.

Ví dụ cạnh S->T dung lượng 1 giá 0, cùng một chu trình ở vùng khác có dung lượng hữu hạn và tổng giá âm. Gửi lượng quanh chu trình không đổi giá trị S-T nhưng có thể giảm chi phí tổng. Một thuật toán chỉ tìm các đường S-T từ luồng 0 có thể bỏ qua việc cải thiện ấy.

Nếu định nghĩa min cost flow của đề cho phép mọi luồng khả thi gồm cả tuần hoàn như thông thường, chu trình ấy phải được xét. Không loại nó khỏi mục tiêu chỉ vì nó không nằm trên một đường S-T được chọn.

### Chu trình âm không luôn có nghĩa âm vô cùng

Nếu mọi dung lượng hữu hạn, lượng đi thêm quanh chu trình bị chặn bởi nút thắt. Nó làm giảm chi phí nhưng không nhất thiết giảm không giới hạn.

Âm vô cùng chỉ xuất hiện khi mô hình cho phép tăng lượng tuần hoàn không bị chặn theo một chu trình âm tương ứng. Không dùng nguyên kết luận của bài đường đi có thể lặp vô hạn để diễn giải mọi mạng luồng có chu trình âm và dung lượng hữu hạn.

### Phạm vi an toàn của bài phân lớp

Mạng chính bắt đầu bằng DAG cạnh dư dương, nên không có chu trình âm lúc lượng 0. Mỗi lần tăng đúng đường rẻ nhất giữ tối ưu theo lượng, suy ra mạng dư vẫn không có chu trình âm. Do đó Bellman–Ford và truy vết trong mã có hợp đồng rõ ràng.

Nếu thêm loại cạnh mới khiến mạng ban đầu có chu trình, phải kiểm tra lại cơ sở của bất biến. Một mạng có chu trình nhưng không âm vẫn có thể phù hợp; một mạng có chu trình âm không được đưa vào cùng hàm rồi mong V-1 lượt quét xử lý hoàn toàn bài toán chi phí.

Phát hiện một cập nhật ở lượt thứ V có thể báo có chu trình âm tới được trong ngữ cảnh Bellman–Ford, nhưng một thông báo đó chưa tự tìm ra min cost flow tối ưu của mạng có dung lượng hữu hạn. Cần cơ chế xử lý chu trình hoặc một thuật toán khác được thiết kế cho hợp đồng rộng hơn.
## 13. Những biến thể cần sửa mục tiêu hoặc mô hình

### Bắt buộc phân đủ mọi người

Chạy với cận P và kiểm tra F=P. Nếu thiếu, không có cách phân đủ theo các cặp phù hợp và số chỗ đã dựng. Chi phí của nghiệm F<P không được in như chi phí của một cách phân đủ.

Nếu đủ, C là chi phí nhỏ nhất cho mọi người. Một nhóm không đầy vẫn hợp lệ vì bài chỉ có cận trên, không yêu cầu nhóm nào cũng phải dùng hết chỗ.

### Chọn đúng K thay vì nhiều nhất

Dừng sau đúng K đơn vị và kiểm tra đã đạt K. Không chạy tới max flow lớn hơn K rồi lấy chi phí cuối làm đáp án cho lượng K; các tập người và nhóm tối ưu có thể thay đổi ở mỗi mức lượng.

Không bỏ tùy ý F-K người từ một nghiệm tối ưu lượng F mà chưa chứng minh chi phí tối ưu của phần còn lại. Một lựa chọn ở lượng nhỏ có thể cần một chuỗi chuyển nhóm để đạt rẻ nhất, không phải một tập con bất kỳ của nghiệm lượng lớn.

### Một người cần nhiều suất

Nếu S->i có dung lượng a[i]>1, lượng luồng đếm số suất, không còn số người được nhận. Người i có thể đưa lượng tới nhiều nhóm theo các cạnh phù hợp.

Nếu mỗi người được nhận tối đa một suất tại cùng một nhóm nhưng có thể nhận nhiều nhóm khác nhau, giữ cạnh i->j dung lượng 1 có thể phù hợp. Nếu phải chọn nguyên một gói nhiều suất cho một người, dung lượng nguyên không tự buộc cả gói đi cùng nhau hoặc được nhận toàn bộ.

Phải điều chỉnh cách đọc assigned: một số nhóm duy nhất cho mỗi người không còn mô tả đủ nghiệm nhiều suất. Giá trị tối ưu, dữ liệu khôi phục và cận số lần tăng đều phải khớp đơn vị mới.

### Nhóm có số người tối thiểu hoặc số người chính xác

Cạnh nhóm->T dung lượng b[j] chỉ đặt cận trên. Muốn nhận ít nhất l[j] hoặc đúng b[j] người, cần xử lý cận dưới và tính khả thi tương ứng.

Không giảm số chỗ theo l[j] rồi cộng một chi phí giả nếu chưa xác định những người nào lấp các chỗ bắt buộc và cách bảo toàn lượng. Ràng buộc tối thiểu ở nhiều nhóm có thể cạnh tranh cùng một người.

Có những phép biến đổi về mạng có nhu cầu và tuần hoàn khả thi, nhưng phải giữ cả chi phí của phần cận dưới cùng cách khôi phục. Bài chính không có những yêu cầu này nên mã chỉ dùng cận dưới 0.

### Phân công một-một và thuật toán chuyên biệt

Nếu mọi b[j]=1, mạng là bài ghép cặp hai phía có trọng số theo mục tiêu số lượng rồi chi phí. Nếu có đủ mọi cặp, kích thước hai phía và yêu cầu chọn toàn bộ phù hợp, có thể cân nhắc thuật toán phân công chuyên biệt như Hungarian.

Không áp dụng một công thức phân công hoàn hảo vào dữ liệu có cặp cấm hoặc không thể ghép đủ mà chưa xử lý các điều kiện đó. Ngược lại, min cost flow là một mô hình linh hoạt nhưng chưa chắc là cách cài có chi phí tốt nhất cho mọi dạng phân công.

### Biến lợi ích không nhận thành một lựa chọn giả

Nếu mỗi người phải chọn hoặc một nhóm thật hoặc không tham gia với một chi phí/phạt đã cho, có thể có mô hình thêm một lựa chọn giả không tham gia, rồi gửi đúng P đơn vị.

Lúc này chi phí của việc không nhận đã là một phần rõ ràng của bài. Nó không tự biểu diễn tiêu chí “ưu tiên nhận nhiều người nhất” nếu chỉ đặt một mức phạt nhỏ tùy ý: thuật toán có thể thích không nhận để tránh một cạnh thật đắt hơn.

Nếu dùng một hằng số lớn để mã hóa thứ tự ưu tiên, phải chứng minh nó lớn hơn mọi chênh lệch chi phí có thể cần so, và các tích,tổng vẫn vừa kiểu số. Bản giải chính tránh yêu cầu này bằng cách tăng tới max flow trước, trong khi vẫn giữ chi phí nhỏ nhất ở từng lượng.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Không nêu lượng bắt buộc hay thứ tự ưu tiên | Có thể nhận 0 người thay vì tối đa | Viết rõ đúng K, tối đa lượng rồi min cost, hoặc mục tiêu khác |
| Dừng khi đường tăng có giá dương trong bài min-cost max-flow | Mất những người vẫn có thể nhận | Tiếp tục tới max flow hoặc lượng mục tiêu |
| Dùng max flow thường rồi tin nghiệm cũng rẻ nhất | Không có bước tối ưu cost | Chọn thuật toán thỏa mục tiêu chi phí |
| Dùng BFS ít cạnh nhất cho đường tăng rẻ nhất | Không xét tổng cost và bước hoàn tiền | Tìm đường theo đúng chi phí dư |
| Chạy Dijkstra trực tiếp trên cost dư âm | Mất giả thiết của Dijkstra chuẩn | Dùng Bellman–Ford hoặc thế năng hợp lệ |
| Chi phí ngược bằng 0 hoặc cùng dấu | Không hoàn lại đúng chi phí cũ | Cạnh dư ngược có cost=-cost thuận |
| Chỉ cho đi cạnh gốc còn dư | Không chuyển được những người đã chọn trước | Cho tìm đường trên toàn mạng dư dương |
| Nhớ chỉ đỉnh trước mà không nhớ cạnh | Có thể truy vết sai bản ghi hoặc sai cost | Lưu previousEdge cụ thể |
| Cộng chi phí đường mà quên nhân lượng tăng | Sai khi gửi nhiều đơn vị trên một đường | Cộng amount*distance[T] |
| Gán totalCost bằng chi phí đường cuối | Bỏ lịch sử và những lần hoàn tiền | Cộng thay đổi vào tổng hiện tại |
| Cộng INF với cost âm | Có thể tạo đường không tồn tại hoặc lỗi số học | Chỉ nới lỏng từ khoảng cách hữu hạn |
| So chi phí bằng kiểu không dấu | Giá trị âm thành số rất lớn | Dùng kiểu có dấu đủ rộng |
| In cách phân của lần chọn đầu tiên | Nghiệm có thể đã được sửa qua cạnh dư | Đọc luồng cuối trên cạnh người->nhóm |
| Đọc cạnh ngược như một lựa chọn gốc | Có thể in cặp không có trong đầu vào | Lưu danh sách id thuận của các cặp phù hợp |
| Dùng dung lượng lớn để biểu diễn thích hơn | Làm sai giới hạn mỗi người hoặc số chỗ | Dung lượng là cận, cost là phí mỗi đơn vị |
| Dùng cost mỗi đơn vị để giả phí mở cố định | Thu phí sai theo số người | Xác định lại mô hình chi phí |
| Luồng 0 trên mạng chu trình âm được coi luôn tối ưu | Cơ sở bất biến có thể sai | Giới hạn hợp đồng hoặc xử lý tuần hoàn âm đúng cách |
| Có chu trình âm hữu hạn là báo âm vô cùng | Lượng tuần hoàn bị chặn bởi dung lượng | Phân biệt cải thiện hữu hạn với không có cận dưới |
| Gọi run lần hai như một bài mới | Residual đã chứa luồng cũ, tổng cục bộ không phải tổng mới từ 0 | Dựng lại hoặc công bố quy trình tiếp tục phù hợp |
| Đổi limit thành K nhưng không kiểm tra F=K | Có thể in chi phí của nghiệm thiếu lượng | Kiểm tra khả thi của lượng cần gửi |
| Giữ cận P lần tăng sau khi đổi mô hình nguồn | Số lượng tối đa hoặc đơn vị đã khác | Phân tích lại cận lượng và chi phí tìm đường |

Khi số người đúng nhưng chi phí sai, kiểm tra chi phí cạnh ngược, đường rẻ nhất và cách cộng lượng thay đổi. Khi chi phí khớp một số nhưng dãy assigned sai, kiểm tra các id được đọc và trạng thái luồng cuối.

Nếu truy vết gặp id=-1 trước khi về S, không cắt vòng rồi cập nhật một nửa đường. Cần xem lại điều kiện khoảng cách hữu hạn, lần nới lỏng, hoặc dữ liệu đã phá giả thiết không có chu trình âm của mã. Một đường tăng phải là một chuỗi cạnh dư thật từ S tới T trước khi sửa luồng.

## 15. Bộ ca tự kiểm thử

Các ca dưới đây thuộc đúng bài phân nhóm với mỗi người tối đa một nhóm và chỉ có cận trên số chỗ.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Không có cặp phù hợp | A=0 | F=0,C=0, mọi assigned=0 |
| Mọi nhóm 0 chỗ | Có nhiều cặp kể cả giá âm | F=0,C=0, không dùng cạnh dư 0 |
| Một cặp giá dương | Một người,một chỗ,giá 5 | F=1,C=5, không dừng vì tốn tiền |
| Một cặp giá âm | Một người,một chỗ,giá -5 | F=1,C=-5 |
| Một nhóm nhận nhiều người | Sức chứa lớn hơn 1 | Không dùng nhầm giới hạn matching một-một |
| Cần chuyển người cũ | Ví dụ 2 người,2 nhóm của bài | F=2,C=3, có thể cần cạnh dư ngược |
| Thiếu tổng chỗ | Mọi người đều phù hợp mọi nhóm | F không vượt tổng chỗ, cost chọn người phù hợp nhất ở lượng ấy |
| Tổng chỗ đủ nhưng nghẽn lựa chọn | Nhiều người chỉ cùng một nhóm nhỏ | Không báo đủ người chỉ từ tổng chỗ |
| Nhiều nghiệm cùng cost | Các cặp đồng giá | Chấp nhận bất kỳ assigned tối ưu nào |
| Chuỗi đổi chỗ dài | Nhiều người phải chuyển nhóm | Cost ngược và previousEdge đúng ở nhiều bước |
| Người không có lựa chọn | Một người không xuất hiện trong A | Người đó chưa nhận, người khác vẫn tối ưu |
| Số lượng ưu tiên hơn chi phí | Có chỗ và cặp đắt để nhận thêm | Vẫn nhận thêm nếu lượng còn tăng được |
| Giá 0 | Có nhiều cạnh miễn phí | Không nhầm cạnh tồn tại với không có cạnh |
| Cost dương,âm xen kẽ | Các lựa chọn gần nhau về tổng | Bellman–Ford dùng tổng có dấu đúng |

### Ca không được dừng ở chi phí dương

Dữ liệu vào:

```text
2 1 2
2
1 1 5
2 1 7
```

Kết quả:

```text
2 12
1 1
```

Không phân ai có chi phí thấp hơn về số học nhưng sai mục tiêu ưu tiên nhận nhiều nhất. Nhận một người giá 5 cũng chưa đủ vì nhóm vẫn còn chỗ và người thứ hai phù hợp.

Nếu đang giải biến thể tự chọn số người theo chi phí, phải ghi một hợp đồng khác. Không dùng cùng ca để yêu cầu hai mục tiêu cho một đầu ra.

### Ca âm với sức chứa hạn chế

Dữ liệu vào:

```text
3 1 3
2
1 1 -4
2 1 7
3 1 -2
```

Kết quả:

```text
2 -6
1 0 1
```

Max flow bằng 2 do số chỗ. Trong các cách nhận hai người, chọn 1 và 3 có chi phí -6. Nếu tăng sức chứa thành 3, nghiệm ưu tiên lượng sẽ nhận cả ba, chi phí thành 1, không giữ F=2 chỉ để tổng âm hơn.

Ca này làm rõ hai tầng so sánh: số người trước, chi phí sau. Tổng nhỏ hơn của một nghiệm ít người hơn không đánh bại nghiệm nhiều người hơn trong bài chính.

### Ca cần hoàn lại chi phí trước

Dùng dữ liệu mẫu:

```text
2 2 4
1 1
1 1 1
1 2 2
2 1 1
2 2 100
```

Nếu lần đầu nhận người 1 vào nhóm 1, chi phí hiện tại là 1. Lần tăng sau đi qua cạnh ngược trả -1 rồi chọn cạnh giá 2, cùng cạnh nhận người 2 giá 1. Chi phí tăng thêm là 2, tổng cuối 3.

Gán cost ngược 0 có thể làm phần thay đổi bị tính thành 3, cho tổng tích lũy 4 dù dãy assigned cuối tương ứng tổng 3. Vì vậy cần so cả chi phí tính lại từ dãy lựa chọn, không chỉ so số người nhận.

### Ca tổng chỗ đủ nhưng không thể nhận đủ

Dữ liệu vào:

```text
3 2 3
1 2
1 1 8
2 1 2
3 2 5
```

Kết quả:

```text
2 7
0 1 2
```

Hai người 1,2 chỉ được vào nhóm 1 có một chỗ. Nhận người 2 rẻ hơn người 1, người 3 vào nhóm 2. Chỗ còn dư của nhóm 2 không nhận được người 1 do không có cặp phù hợp.

Không báo IMPOSSIBLE vì F<P: bài chính vẫn yêu cầu nghiệm tốt nhất có thể. Với biến thể bắt buộc đủ P, chính dữ liệu này phải được báo không khả thi sau khi kiểm tra F<P.

## 16. Đối chiếu kết quả bằng dữ liệu nhỏ

### Kiểm tra tính hợp lệ của assigned

Với dãy được in:

1. Có đúng P giá trị trong đoạn 0 tới G.
2. Mỗi assigned[i]=j khác 0 phải có cặp (i,j) trong đầu vào.
3. Số người vào nhóm j không vượt b[j].
4. Số người có assigned khác 0 bằng F được báo.
5. Tổng c[i][assigned[i]] của những người được nhận bằng C được báo.

Những điều kiện này kiểm tra một nghiệm thực và sự nhất quán giữa hai dòng đầu ra. Chúng chưa xác nhận F lớn nhất và C nhỏ nhất ở lượng ấy.

Một cách phân rỗng luôn hợp lệ với cận trên, nhưng không tối ưu khi vẫn nhận được người. Một nghiệm đúng lượng nhưng đắt hơn nghiệm khác cũng chưa đạt yêu cầu.

Không so dãy assigned với duy nhất một mẫu khi có nhiều nghiệm đồng tối ưu. Có thể nhận những người khác nhau hoặc chọn nhóm khác, miễn cùng F,C tối ưu và mọi ràng buộc đều đúng.

### Vét cạn theo từng người

Với P nhỏ, chẳng hạn P<=8,G<=4, quay lui các lựa chọn:

- Không nhận người hiện tại.
- Hoặc nhận vào từng nhóm phù hợp còn chỗ.

Giữ số chỗ tạm, số người đã nhận và chi phí của lựa chọn hiện tại. Khi đã xử lý mọi người, so nghiệm bằng cặp tiêu chí:

```text
F lớn hơn thì tốt hơn
F bằng nhau thì C nhỏ hơn tốt hơn
```

Mỗi người có tối đa G+1 lựa chọn, nên cách này chỉ dành cho dữ liệu nhỏ. Nó dùng trực tiếp bài phân bổ, không dùng cạnh dư hoặc đường ngắn nhất của mã chính.

Sinh cả giá âm,0,dương và các cặp thiếu để kiểm tra đúng miền nghiệm. Những ca đầy đủ cặp và cost đồng giá chưa kiểm tra được việc sửa nhóm hoặc ưu tiên chi phí giữa những người cạnh tranh một chỗ.

### Đối chiếu ở từng lượng luồng

Bản vét cạn có thể lưu minimumCostForCount[k] cho mọi số người k khả thi. Khi tự kiểm thử thuật toán đường tăng, sau mỗi lần tăng một người, so totalCost với bảng tham chiếu tại đúng k.

Cách này kiểm tra trực tiếp bất biến tối ưu theo lượng. Nếu chỉ so kết quả cuối, một lỗi tạm thời có thể khó định vị hoặc vô tình được sửa ở lượt sau.

Các lượng khả thi trong mạng phân người đi từ 0 tới F: từ một cách phân k người, bỏ một người bất kỳ cho một cách phân k-1 người. Tuy nhiên minimumCostForCount[k] không bắt buộc âm,không bắt buộc bằng tổng k cạnh rẻ nhất của toàn danh sách và không cần giảm theo k.

### Kiểm tra luồng và tổng chi phí từ các cạnh gốc

Nếu lưu dung lượng ban đầu và thông tin từng cạnh, kiểm tra:

- Luồng gốc bằng dung lượng đầu trừ dư thuận, cũng bằng dư ngược của chính cặp.
- Mọi luồng nằm trong đoạn 0 tới dung lượng.
- Tổng vào bằng tổng ra ở người và nhóm.
- Tổng luồng nguồn bằng F và tổng luồng đích bằng F.
- Tổng f[e]*cost[e] trên các cạnh gốc bằng totalCost.

Cạnh dư ngược không được cộng thêm như một cạnh gốc độc lập trong phép tính tổng cuối. Nó đã biểu diễn lượng bị hủy trong f của cạnh ghép cặp.

Tổng hai dung lượng dư của một cặp phải giữ bằng dung lượng gốc, và cost hai chiều phải đối dấu. Kiểm tra những quan hệ này sau mỗi lần đẩy trên ca nhỏ giúp tìm lỗi trước khi sai lan sang lần Bellman–Ford tiếp theo.

### Kiểm tra điều kiện tối ưu còn thiếu

Để xác nhận F là max flow, sau lần chạy đầy đủ không còn đường S-T qua cạnh dư dương. Nếu dừng vì F=P thì tổng dung lượng nguồn đã bão hòa, cũng không thể nhận thêm người.

Để kiểm tra chi phí của một luồng cố định trên mạng nhỏ, có thể kiểm tra không có chu trình dư âm bằng một Bellman–Ford độc lập từ một nguồn phụ nối 0 tới mọi đỉnh. Khởi tạo tất cả khoảng cách bằng 0 là một cách tương đương để phát hiện chu trình âm ở bất kỳ vùng nào khi chỉ làm kiểm tra dấu.

Nếu còn một chu trình dư âm, có thể gửi lượng quanh nó để giữ F nhưng giảm C, nên nghiệm chưa tối ưu chi phí. Với mạng và số học đúng hợp đồng, phương pháp trong bài không để lại chu trình như vậy.

Kiểm tra không còn đường tăng và không còn chu trình dư âm chứng minh hai khía cạnh khác nhau. Hết đường tăng chỉ nói lượng lớn nhất, không tự nói chi phí ở lượng đó nhỏ nhất.

### Các phép biến đổi dữ liệu

Trong cùng một bài ưu tiên số người rồi chi phí:

- Hoán vị các dòng cặp phù hợp không đổi F,C, dù assigned có thể đổi.
- Hoán vị nhãn người hoặc nhóm không đổi F,C nếu ánh xạ mọi cặp và số chỗ tương ứng.
- Thêm một cặp phù hợp không làm F giảm. Nếu F giữ nguyên, chi phí tối ưu không tăng.
- Tăng số chỗ không làm F giảm. Nếu F tăng, C mới có thể lớn hơn hoặc nhỏ hơn C cũ vì lượng được tối ưu đã khác.
- Cộng cùng k vào chi phí của mọi cặp người->nhóm không đổi F và làm C tăng F*k; mọi cách phân tối đa đều dùng đúng F cạnh loại này.
- Nhân mọi chi phí với cùng hệ số dương giữ các nghiệm tối ưu và nhân C theo hệ số đó, nếu số học an toàn.
- Khi mọi chi phí bằng 0, C=0 và F phải khớp một thuật toán max flow không có chi phí trên cùng các dung lượng.

Cộng cùng k vào **mọi cạnh dư hoặc mọi loại cạnh mạng** không có cùng tính chất. Đường tăng có số cạnh khác nhau, cạnh ngược còn phải là đối dấu của chi phí gốc. Phép biến đổi vừa nêu chỉ thêm k vào chi phí của mỗi lựa chọn phân người gốc, rồi dựng lại mạng với cặp ngược đúng quy tắc.

Không khẳng định thêm một cặp luôn làm C giảm mà quên điều kiện F giữ nguyên. Nếu cặp mới cho nhận thêm một người đắt, số lượng tăng là điều tốt theo mục tiêu, dù tổng chi phí tăng.

### Kiểm tra giới hạn và việc tái sử dụng trạng thái

Một mạng gần A tối đa kiểm tra số lượt quét Bellman–Ford. Một mạng có thể nhận gần P người kiểm tra nhiều lần tìm đường. Các chuỗi đổi nhóm dài kiểm tra predecessor và tổng chi phí có cả khoản thuận lẫn hoàn tiền.

Thử nhiều bộ dữ liệu độc lập phải tạo mạng mới, không gọi run trên dư còn lại của bộ trước. Nếu thử nhiều giá trị K để so bảng tham chiếu, hoặc dựng lại mạng cho mỗi K, hoặc có một quy trình tăng dần giữ rõ tổng lịch sử; biến totalFlow,totalCost cục bộ của hàm không tự cho tổng tích lũy qua các lần gọi độc lập.

Mạng có chu trình âm ban đầu, phí mở nhóm cố định hoặc tác vụ nguyên khối không thuộc hợp đồng của mã chính. Dùng chúng để nhận diện một mô hình mới cần xử lý khác, không coi một lần tránh được lỗi truy cập là đã hỗ trợ đúng.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Min-cost max-flow có dừng khi đường tăng tiếp theo tốn tiền không?

Không theo mục tiêu bài này. Số người được ưu tiên trước chi phí, nên vẫn phải tăng nếu còn nhận được người. Chi phí được tối thiểu hóa trong các nghiệm đạt cùng lượng lớn nhất.

### Câu 2. Cạnh ngược của cạnh giá c có giá bao nhiêu?

Bằng -c. Nó biểu diễn hủy một đơn vị trên cạnh gốc và hoàn lại chi phí đã tính. Đặt 0 hoặc cùng dấu sẽ làm sai chi phí sửa nghiệm.

### Câu 3. Vì sao max flow thường không đủ cho bài phân bổ có chi phí?

Nó chỉ tối đa lượng, không so độ đắt của các lựa chọn cùng lượng. Một nghiệm nhận đủ người vẫn có thể tốn hơn một nghiệm khác cùng số người.

### Câu 4. Vì sao dùng Bellman–Ford thay Dijkstra trực tiếp?

Mạng dư có thể có cạnh âm do chi phí gốc âm hoặc cạnh hoàn tác. Dijkstra chuẩn cần trọng số không âm; Bellman–Ford dùng được trong hợp đồng không có chu trình dư âm của bài.

### Câu 5. Chi phí của đường tăng là tổng chi phí nghiệm mới không?

Không. Nó là lượng thay đổi trên một đơn vị luồng thêm, gồm cả các khoản hoàn tiền. Phải cộng amount nhân chi phí đường vào tổng đang có.

### Câu 6. Tại sao mạng ban đầu của bài không có chu trình âm?

Các cạnh dư dương chỉ đi S->người->nhóm->T, là một DAG. Cạnh ngược ban đầu có dư 0. Sau đó bất biến tối ưu theo lượng bảo đảm không xuất hiện chu trình dư âm có thể cải thiện cùng lượng.

### Câu 7. Một chu trình âm dung lượng hữu hạn có luôn làm chi phí âm vô cùng không?

Không. Nút thắt giới hạn lượng tuần hoàn thêm. Nó có thể làm luồng hiện tại chưa tối ưu nhưng mức cải thiện vẫn hữu hạn. Muốn kết luận không có cận dưới cần một khả năng tăng vòng âm không bị chặn tương ứng.

### Câu 8. Khi chỉ cần đúng K người phải kiểm tra gì?

Giới hạn tìm lượng tới K và kiểm tra F=K. Nếu thiếu, không có cách phân đủ K. Nếu đủ, bất biến cho chi phí nhỏ nhất ở đúng lượng đó; không dùng chi phí của max flow lớn hơn K thay thế.

### Câu 9. Có thể cộng chi phí vào dung lượng để làm thuật toán ưu tiên không?

Không. Dung lượng giới hạn lượng được phép, còn cost quyết định giá mỗi đơn vị. Trộn chúng có thể thay miền nghiệm và làm một người nhận nhiều lần hoặc nhóm vượt chỗ.

### Câu 10. Thế năng cần bảo đảm điều gì để dùng Dijkstra?

Mọi cạnh dư được xét phải có chi phí rút gọn c+h[u]-h[v] không âm, với cách khởi tạo và cập nhật hợp lệ. Việc đặt tên một mảng là potential không tự tạo ra bảo đảm đó.

### Câu 11. Tính nguyên có ngăn chia một tác vụ lớn cho hai máy không?

Không. Một lượng nguyên d có thể tách thành nhiều lượng nguyên nhỏ hơn ở các nhánh. Trong bài chính mỗi người chỉ có đúng một đơn vị nguồn, nên tính nguyên mới tương ứng chọn một nhóm hoặc không chọn.

### Câu 12. Vì sao phải đọc luồng cuối để in assigned?

Các lần tăng sau có thể hủy và đổi nhóm của người đã được nhận. Luồng cuối trên cạnh người->nhóm mới biểu diễn cách phân đang đạt F,C, không phải lịch các lựa chọn lúc ban đầu.

Min cost flow kết hợp một mô hình dung lượng đúng với cách tăng lượng có kiểm soát chi phí. Cạnh dư ngược cho phép sửa lựa chọn và hoàn lại đúng giá cũ; đường tăng rẻ nhất giữ tối ưu ở từng lượng trong hợp đồng đã nêu. Khi lượng cần gửi, chi phí mỗi đơn vị và điều kiện chu trình được xác định rõ, kết quả có thể được kiểm tra bằng cả cách phân cụ thể, giá trị luồng và tổng chi phí tính lại.