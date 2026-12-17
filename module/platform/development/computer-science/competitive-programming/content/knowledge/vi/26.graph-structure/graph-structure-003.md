# Nén thành phần mạnh thành DAG để giải bài toán tổng hợp

Một đồ thị có hướng có thể chứa nhiều chu trình, khiến quy hoạch động trực tiếp theo các đỉnh bị phụ thuộc vòng. Tuy nhiên, các chu trình không xuất hiện tùy ý giữa mọi vùng: những đỉnh có thể đi tới nhau theo cả hai chiều tạo thành các thành phần liên thông mạnh.

Khi gộp mỗi thành phần liên thông mạnh thành một đỉnh mới và chỉ giữ các cạnh đi giữa các thành phần, ta được một đồ thị có hướng không chu trình, gọi là **đồ thị nén** hoặc **đồ thị thành phần**. Cấu trúc này cho phép xử lý phần quan hệ giữa các vùng bằng thứ tự tô-pô.

Một hướng giải thường gặp là:

```text
do thi co huong
    -> tim cac thanh phan lien thong manh
    -> tong hop thong tin trong tung thanh phan
    -> tao DAG giua cac thanh phan
    -> quy hoach dong hoac xu ly truy van tren DAG
```

Bước “tổng hợp thông tin” cần được chứng minh theo từng bài. SCC bảo đảm khả năng di chuyển nội bộ, nhưng không tự nói mọi chi phí, số đường đi hay ràng buộc trên đồ thị gốc đều có thể thay bằng một số duy nhất.

Bài học dùng bài thu thập giá trị không âm: được đi lại qua các đỉnh, mỗi đỉnh chỉ cho giá trị một lần, cần đi từ s tới t và tối đa hóa tổng. Với đúng những điều kiện này, có thể cộng toàn bộ giá trị trong mỗi SCC rồi làm DP đường đi trên DAG.

## 1. Thành phần liên thông mạnh là gì?

Trong đồ thị có hướng, hai đỉnh u,v cùng một thành phần liên thông mạnh, thường viết là SCC, khi:

- Có đường có hướng từ u tới v.
- Có đường có hướng từ v tới u.

Quan hệ này chia toàn bộ tập đỉnh thành các nhóm rời nhau. Mỗi đỉnh thuộc đúng một SCC. Một đỉnh đơn lẻ cũng là một SCC, kể cả không có cạnh tự nối, vì đường rỗng cho phép nó tới chính nó.

Nếu u tới được v nhưng v không tới được u, chúng có thể nằm ở hai SCC khác nhau. Vì vậy một phép DFS hoặc BFS từ một gốc rồi gom mọi đỉnh tìm được vào cùng nhóm không phải thuật toán tìm SCC.

### Ví dụ có hai vùng tuần hoàn

Các cạnh:

```text
1 -> 2
2 -> 1
2 -> 3
3 -> 4
4 -> 5
5 -> 4
```

Các SCC là:

```text
A = {1,2}
B = {3}
C = {4,5}
```

Từ A có thể đi tới B rồi C. Không có đường từ C quay lại B hoặc A, nên không gộp cả ba chỉ vì chúng nối được theo một chiều.

### Đường giữa hai đỉnh cùng SCC có thể nằm trong SCC

Giả sử u,v cùng SCC và một đường u tới v đi qua x. Ta có u tới x, x tới v và v tới u, nên x cũng có thể đi tới u và ngược lại. Vì vậy x nằm cùng SCC.

Nhờ đó, khi nói các đỉnh của SCC đi tới nhau, ta có thể sử dụng các đường nội bộ của chính thành phần. Không cần rời SCC rồi quay lại qua một thành phần ngoài.

## 2. Xây dựng đồ thị nén

Sau khi tìm SCC, lưu component[u] là id thành phần của u. Giả sử có K thành phần, đánh số từ 0 tới K-1.

Mỗi SCC thành một đỉnh mới. Với mỗi cạnh gốc u->v:

- Nếu component[u]==component[v], cạnh nằm trong một thành phần, không thêm vào DAG.
- Nếu khác nhau, thêm cạnh component[u]->component[v].

Trong ví dụ trên, DAG là:

```text
A -> B -> C
```

Các cạnh 1->2, 2->1, 4->5, 5->4 đã được xử lý bên trong thành phần. Giữ chúng thành cạnh tự nối của đỉnh nén sẽ làm đồ thị mới còn chu trình tự nối và không phù hợp với bước tô-pô.

### Vì sao đồ thị nén luôn là DAG?

Giả sử ngược lại có chu trình giữa những SCC khác nhau:

```text
C1 -> C2 -> ... -> Cr -> C1
```

Mỗi cạnh thành phần biểu diễn ít nhất một cạnh gốc. Trong mỗi thành phần, có thể đi giữa các điểm vào và điểm ra. Do đó có thể đi vòng từ một thành phần tới bất kỳ thành phần nào khác trên chu trình rồi quay lại.

Mọi đỉnh trong các thành phần đó đều đi tới nhau hai chiều, nên phải thuộc cùng một SCC. Điều này mâu thuẫn với giả thiết chúng là các thành phần khác nhau.

Vì vậy không có chu trình giữa các đỉnh nén. Tính chất DAG là hệ quả của định nghĩa SCC, không phải một giả thiết bổ sung về đồ thị gốc.

### Có thể đi tới nhau qua DAG hay không?

Nếu u tới được v trong đồ thị gốc, dãy thành phần dọc đường tạo một đường trên DAG sau khi bỏ các lần liên tiếp ở cùng thành phần.

Chiều ngược lại cũng đúng: một đường thành phần có thể được ghép thành hành trình gốc bằng các cạnh nối giữa thành phần và các đường nội bộ tới điểm ra tiếp theo.

Vì vậy đồ thị nén bảo toàn quan hệ tới được giữa các SCC. Tuy nhiên, nó chưa giữ đầy đủ chiều dài, chi phí hoặc số cách đi bên trong từng SCC.

## 3. SCC giải quyết cấu trúc vòng, không tự giải mọi phép tổng hợp

Sau khi chia thành phần, có thể lưu các thống kê như:

| Thông tin | Cách tạo | Ý nghĩa ban đầu |
|---|---|---|
| Số đỉnh | Đếm mỗi đỉnh trong SCC | Kích thước thành phần |
| Tổng giá trị đỉnh | Cộng value[u] trong cùng SCC | Tổng dữ liệu thuộc vùng đó |
| Giá trị nhỏ nhất | Lấy min trong SCC | Phục vụ bài chọn một đại diện nếu đề phù hợp |
| Có đỉnh đặc biệt hay không | Phép hoặc trên các cờ | Vùng có chứa ít nhất một điểm đặc biệt |
| Danh sách đỉnh | Gom theo component id | Cần khi xuất thành phần hoặc xử lý nội bộ |

Tính được một thống kê không có nghĩa dùng nó thay cả SCC là đúng cho mọi mục tiêu.

Ví dụ với bài thu thập phần thưởng, muốn thay thành phần bằng tổng, cần biết có thể lấy hết giá trị rồi vẫn ra được ở điểm cần thiết. Với bài đường đi ngắn nhất có trọng số cạnh, chi phí nội bộ thường phụ thuộc đỉnh vào và đỉnh ra; gộp thành một đỉnh chi phí 0 làm mất thông tin đó.

Hãy tách hai khẳng định:

- **Khẳng định cấu trúc:** đồ thị nén là DAG và bảo toàn khả năng tới được giữa các vùng.
- **Khẳng định mục tiêu:** một giá trị gộp có thể đại diện cho mọi lựa chọn cần thiết trong vùng đối với bài đang giải.

Khẳng định thứ nhất đúng cho mọi đồ thị có hướng. Khẳng định thứ hai phải chứng minh bằng dữ kiện của đề.

## 4. Bài toán thu thập giá trị: điều kiện nào cho phép cộng trong SCC?

Mỗi đỉnh u có giá trị a[u]>=0. Đi theo cạnh có hướng từ s tới t. Được đi qua lại các đỉnh và cạnh, nhưng mỗi đỉnh chỉ được thu giá trị **một lần trong toàn bộ hành trình**. Không có giới hạn số bước và không có chi phí di chuyển.

Với một SCC C, đặt:

\[
W[C]=\sum_{u\in C}a[u].
\]

Nếu đã vào C ở một đỉnh x, muốn rời C theo cạnh có đỉnh đầu y, có thể thu toàn bộ C trước khi tới y:

1. Liệt kê các đỉnh trong C theo một thứ tự bất kỳ.
2. Từ vị trí hiện tại, đi trong C tới đỉnh kế tiếp chưa cần xử lý trong danh sách.
3. Tiếp tục cho tới khi đã ghé mọi đỉnh.
4. Đi trong C tới y rồi dùng cạnh ra.

Mọi đoạn tồn tại do tính liên thông mạnh. Có thể lặp đỉnh và cạnh nên không bị cấm bởi những lần quay lại. Giá trị không âm nên ghé thêm một đỉnh chưa thu không làm tổng giảm. Mỗi đỉnh thu một lần nên lặp chu trình không tạo phần thưởng vô hạn.

Nếu C chứa đích t và ta kết thúc tại đây, sau khi thu hết chỉ cần đi nội bộ tới t. Nếu C chứa nguồn s, bắt đầu tại s không làm mất khả năng thu phần còn lại.

### Không thể rời một SCC rồi quay lại nó

Một hành trình gốc, sau khi bỏ các lần ở trong cùng SCC, đi theo các cạnh DAG. Nếu rời C rồi quay lại C qua thành phần khác, DAG sẽ có chu trình. Điều đó không thể xảy ra.

Vì vậy các thành phần được ghé theo một đường trên DAG và không lặp thành phần. Có thể cộng W của từng thành phần một lần, không cần lưu tập SCC đã thu ở các bước trước.

### Điều gì sẽ phá phép cộng?

- Nếu cấm lặp đỉnh, có thể không đi qua mọi đỉnh của một SCC trong một đường đơn nối điểm vào với điểm ra.
- Nếu một số giá trị âm và tự động bị thu, đi thêm đỉnh có thể làm giảm tổng; tổng toàn SCC không còn đại diện cho lựa chọn tốt nhất.
- Nếu có giới hạn số bước hoặc phí di chuyển, việc vòng qua để thu thêm có thể không còn miễn phí về mục tiêu.
- Nếu mỗi lần ghé đều được thu lại, một chu trình có phần thưởng dương có thể cho tổng không bị chặn thay vì một tổng hữu hạn.

Bài chính không có các điều kiện này. Chính hợp đồng của bài cho phép thay mỗi SCC bằng W[C].

## 5. Quy hoạch động trên DAG đã nén

Gọi S=component[s] và T=component[t]. Định nghĩa:

\[
\operatorname{dp}[C]
=\text{tổng giá trị lớn nhất của một đường từ S tới C, tính cả W[C].}
\]

Chỉ những thành phần tới được từ S mới có giá trị dp hợp lệ.

Khởi tạo:

\[
\operatorname{dp}[S]=W[S].
\]

Các thành phần khác là chưa tới được. Vì W>=0, có thể dùng -1 cho trạng thái này. Không khởi tạo mọi dp bằng 0: một thành phần không tới được không được tự tạo đường bắt đầu tại nó khi nguồn đã cố định.

Duyệt thành phần theo thứ tự tô-pô. Với mỗi cạnh C->D, nếu dp[C] hợp lệ:

\[
\operatorname{dp}[D]
=\max\bigl(\operatorname{dp}[D],
           \operatorname{dp}[C]+W[D]\bigr).
\]

Sau khi xử lý DAG, dp[T] là đáp án. Nếu vẫn -1, không có hành trình từ s tới t.

Không cộng dp của mọi đỉnh cha vào D. Một hành trình chỉ đi theo một đường tới D, nên phải chọn tốt nhất trong các phương án, không thu đồng thời những nhánh loại trừ nhau.

### Vì sao phải theo thứ tự tô-pô?

Mọi cạnh C->D đi từ trước tới sau. Khi xử lý D, mọi phương án tới D từ các đỉnh cha đã được chuyển xong. Không có chu trình buộc quay lại cải thiện một đỉnh đã xử lý.

Số hiệu SCC do thuật toán cấp không phải một hợp đồng thứ tự mà mọi cách cài đều giống nhau. Có thể dùng Kahn trên DAG để lấy thứ tự rõ ràng, thay vì mặc định vòng id tăng dần luôn đúng.
## 6. Tìm SCC bằng Kosaraju với hai lượt duyệt

Có thể dùng Kosaraju hoặc Tarjan để tạo component. Bài này chọn Kosaraju vì hai lượt duyệt thể hiện rõ sự khác nhau giữa thứ tự hoàn tất và thứ tự phát hiện.

Cần đồ thị gốc G và đồ thị đảo GR. Với mỗi cạnh gốc u->v, đồ thị đảo có cạnh v->u.

Quy trình:

1. DFS toàn bộ đồ thị G. Chỉ thêm u vào finishOrder khi lời gọi DFS của u hoàn tất.
2. Xét các đỉnh theo thứ tự ngược finishOrder.
3. Nếu đỉnh đang xét chưa có component, duyệt từ nó trên GR, chỉ đi tới các đỉnh chưa được gán. Mọi đỉnh nhận được trong lượt này tạo một SCC mới.

Lượt đầu phải có vòng ngoài thử mọi đỉnh chưa thăm. Chỉ DFS từ s không tìm đủ SCC của toàn đồ thị và làm việc xây dựng, đếm bậc vào của DAG toàn cục thiếu nhất quán.

### Thứ tự hoàn tất không phải thứ tự lấy đỉnh khỏi stack chờ

Trong DFS đệ quy, thêm u sau khi duyệt hết mọi hàng xóm. Khi chuyển sang bản lặp, phải giữ thời điểm đó.

Dùng khung:

```cpp
struct Frame {
    int vertex;
    int nextEdge;
};
```

Khung u ở lại trong stack trong lúc các con được duyệt. Chỉ khi nextEdge bằng số cạnh đi ra của u mới ghi finishOrder và pop khung.

Nếu chỉ pop u rồi thêm ngay vào finishOrder trước khi duyệt con, ta đang ghi thứ tự xử lý đầu vào của nhánh, không phải thứ tự hoàn tất mà Kosaraju cần.

### Vì sao lượt trên đồ thị đảo tách đúng SCC?

Gọi F[C] là thời điểm hoàn tất lớn nhất trong các đỉnh thuộc SCC C ở lượt đầu. Với mỗi cạnh giữa hai SCC C->D, có:

\[
F[C]>F[D].
\]

Nếu lượt đầu gặp C trước, DFS có thể đi từ C tới D và phải hoàn tất các lời gọi bên trong D trước khi quay ra khỏi nhánh của C. Nếu gặp D trước, D không thể đi tới C, vì kết hợp C->D sẽ khiến chúng cùng SCC; D được hoàn tất trước khi lượt duyệt xử lý C. Hai trường hợp đều cho bất đẳng thức trên.

Trên đồ thị đảo, cạnh từ C sang một thành phần khác D tương ứng cạnh D->C trong đồ thị gốc, nên F[D]>F[C]. Khi chọn thành phần chưa gán có thời điểm hoàn tất lớn nhất, mọi thành phần có thể đi ra như vậy đã được gán trước; lượt duyệt không đi vào chúng nữa.

Bên trong C, đảo mọi cạnh vẫn giữ tính liên thông mạnh: mọi đường hai chiều được đảo thành các đường ngược tương ứng. Vì vậy lượt duyệt lấy đủ các đỉnh của C và không lấy thêm một thành phần chưa gán khác.

Lặp lại cho các đỉnh còn lại thu được đúng phân hoạch SCC.

### Lượt thứ hai không cần giữ khung hoàn tất

Mục tiêu lượt hai chỉ là lấy mọi đỉnh chưa gán tới được trên GR. Có thể dùng stack các số hiệu đỉnh, gán component ngay khi push để tránh đẩy trùng.

Hai lượt dùng stack nhưng cần thông tin khác nhau. Lượt đầu cần đúng mốc kết thúc DFS; lượt hai chỉ cần một phép duyệt khả năng tới được với hàng rào là các đỉnh đã có component.

## 7. Cạnh song song trên DAG: giữ hay gộp?

Nhiều cạnh gốc có thể nối cùng một cặp SCC. Ví dụ C chứa 1,2, D chứa 3 và có cả 1->3 lẫn 2->3. Sau nén xuất hiện hai mục C->D.

Đối với DP tối đa giá trị trong bài chính, có thể giữ cả hai:

- Cùng một phép max được thực hiện hai lần, kết quả không đổi.
- Khi tính indegree[D], tăng hai lần.
- Khi Kahn lấy C ra, duyệt cả hai mục và giảm indegree[D] hai lần.

Thời gian vẫn O(n+m), vì tổng số mục không vượt m. Không bắt buộc loại cạnh trùng để DAG dùng được với Kahn.

Nếu muốn gộp, phải gộp nhất quán trước khi tính bậc vào, hoặc tính lại bậc vào trên tập cạnh đã gộp. Đếm bậc theo cạnh trùng nhưng giảm theo danh sách đã gộp khiến một số đỉnh không bao giờ về 0.

### Số đường đi cần định nghĩa cạnh trùng riêng

Trong bài đếm, hai cạnh song song có thể biểu diễn hai lựa chọn phân biệt hoặc chỉ một quan hệ giữa hai vùng. Giữ cả hai sẽ đếm khác việc gộp.

Ngoài ra, một đường trên DAG có thể tương ứng nhiều hành trình nội bộ trong SCC, thậm chí vô hạn nếu cho phép lặp. Vì vậy đếm đường trên DAG không tự là đếm mọi hành trình gốc. Bài tối đa phần thưởng chỉ dùng quan hệ tồn tại và tổng thành phần, nên không vướng sự phân biệt này.

## 8. Bài toán hoàn chỉnh

Cho đồ thị có hướng n đỉnh, m cạnh. Đỉnh u có giá trị nguyên a[u]>=0. Bắt đầu tại s, kết thúc tại t, được đi qua các cạnh theo đúng hướng và được lặp đỉnh, cạnh. Giá trị của một đỉnh được nhận nhiều nhất một lần trong cả hành trình, gồm cả nguồn và đích nếu đã ghé.

Hãy tìm tổng giá trị lớn nhất có thể nhận. Nếu không có hành trình từ s tới t, in -1.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000,\qquad
0\le a[u]\le10^9.
\]

Các số hiệu đỉnh nằm trong đoạn 1 tới n. Cho phép cạnh song song và cạnh tự nối. Không có giới hạn số bước, không có chi phí di chuyển hoặc điều kiện cấm quay lại đỉnh.

### Dữ liệu vào

Dòng đầu chứa n,m,s,t. Dòng thứ hai chứa n giá trị a[1],a[2],...,a[n]. Mỗi dòng trong m dòng tiếp theo chứa u,v, biểu diễn cạnh có hướng u->v.

### Dữ liệu ra

In tổng lớn nhất, hoặc -1 nếu không có hành trình hợp lệ. Giá trị 0 là một đáp án hợp lệ và phải khác trạng thái không tới được.

Nếu s=t, vẫn có thể đi trong SCC của s, thu giá trị ở các đỉnh khác rồi quay về t. Đáp án không nhất thiết chỉ là a[s]. Không thể rời SCC đó rồi quay lại qua một SCC khác, vì đồ thị nén là DAG.

### Ví dụ

Dữ liệu vào:

```text
8 10 1 7
2 3 4 5 6 7 8 100
1 2
2 1
2 3
3 4
4 5
5 4
5 7
2 6
6 7
1 3
```

Kết quả:

```text
28
```

Các thành phần và tổng:

```text
A = {1,2}, W[A] = 5
B = {3},   W[B] = 4
C = {4,5}, W[C] = 11
D = {6},   W[D] = 7
T = {7},   W[T] = 8
E = {8},   W[E] = 100
```

DAG có các quan hệ:

```text
A -> B -> C -> T
|              ^
v              |
D -------------+

E (co lap)
```

Một đường thành phần tốt nhất là A,B,C,T, tổng 5+4+11+8=28. Hành trình gốc `1->2->3->4->5->7` đã thu được tổng đó.

Nhánh A,D,T chỉ cho 5+7+8=20. Không được cộng cả B,C và D thành một hành trình nếu không có cạnh cho phép đi qua cả hai nhánh. Thành phần E có tổng 100 nhưng không tới được từ nguồn nên không thể đóng góp vào đáp án.

Hai cạnh 2->3 và 1->3 cùng tạo quan hệ A->B. Mã giữ cả hai và xử lý indegree nhất quán.

## 9. Cài đặt C++17: Kosaraju lặp, nén và Kahn

```cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

using ll = long long;

struct Frame {
    int vertex;
    int nextEdge;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, s, t;
    cin >> n >> m >> s >> t;

    vector<ll> value(n + 1);
    for (int u = 1; u <= n; ++u) {
        cin >> value[u];
    }

    vector<vector<int>> graph(n + 1);
    vector<vector<int>> reverseGraph(n + 1);
    vector<pair<int, int>> edges;
    edges.reserve(m);

    for (int index = 0; index < m; ++index) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back(v);
        reverseGraph[v].push_back(u);
        edges.push_back({u, v});
    }

    // Luot 1: ghi dung thu tu hoan tat tren graph.
    vector<char> seen(n + 1, false);
    vector<int> finishOrder;
    finishOrder.reserve(n);
    vector<Frame> callStack;
    callStack.reserve(n);

    for (int start = 1; start <= n; ++start) {
        if (seen[start]) {
            continue;
        }

        seen[start] = true;
        callStack.push_back({start, 0});

        while (!callStack.empty()) {
            int u = callStack.back().vertex;

            if (callStack.back().nextEdge ==
                static_cast<int>(graph[u].size())) {
                finishOrder.push_back(u);
                callStack.pop_back();
                continue;
            }

            int edgeIndex = callStack.back().nextEdge;
            ++callStack.back().nextEdge;
            int v = graph[u][edgeIndex];

            if (!seen[v]) {
                seen[v] = true;
                callStack.push_back({v, 0});
            }
        }
    }

    // Luot 2: gom SCC tren reverseGraph.
    vector<int> component(n + 1, -1);
    vector<int> pending;
    pending.reserve(n);
    int componentCount = 0;

    for (int index = n - 1; index >= 0; --index) {
        int start = finishOrder[index];
        if (component[start] != -1) {
            continue;
        }

        component[start] = componentCount;
        pending.push_back(start);

        while (!pending.empty()) {
            int u = pending.back();
            pending.pop_back();

            for (int v : reverseGraph[u]) {
                if (component[v] == -1) {
                    component[v] = componentCount;
                    pending.push_back(v);
                }
            }
        }

        ++componentCount;
    }

    vector<ll> weight(componentCount, 0);
    for (int u = 1; u <= n; ++u) {
        weight[component[u]] += value[u];
    }

    vector<vector<int>> dag(componentCount);
    vector<int> indegree(componentCount, 0);

    for (auto [u, v] : edges) {
        int from = component[u];
        int to = component[v];
        if (from != to) {
            dag[from].push_back(to);
            ++indegree[to];
        }
    }

    int sourceComponent = component[s];
    int targetComponent = component[t];
    vector<ll> dp(componentCount, -1);
    dp[sourceComponent] = weight[sourceComponent];

    queue<int> ready;
    for (int c = 0; c < componentCount; ++c) {
        if (indegree[c] == 0) {
            ready.push(c);
        }
    }

    while (!ready.empty()) {
        int c = ready.front();
        ready.pop();

        for (int next : dag[c]) {
            if (dp[c] != -1) {
                dp[next] = max(dp[next], dp[c] + weight[next]);
            }

            --indegree[next];
            if (indegree[next] == 0) {
                ready.push(next);
            }
        }
    }

    cout << dp[targetComponent] << '\n';
    return 0;
}
```

### Kahn xử lý cả thành phần không tới được

Queue ban đầu chứa mọi thành phần có bậc vào 0, không chỉ thành phần nguồn S. Đây là thứ tự tô-pô của toàn DAG.

Nếu dp[c]=-1, không chuyển giá trị từ c. Tuy nhiên vẫn phải giảm indegree của các đỉnh sau khi bỏ các cạnh đi ra của c. Một đỉnh tới được từ S vẫn có thể có cạnh vào từ một vùng không tới được từ S; bỏ qua việc giảm những cạnh đó sẽ làm nó chờ vô hạn trong Kahn.

Không đặt toàn bộ vòng cạnh và thao tác indegree bên trong `if (dp[c] != -1)`. Điều kiện chỉ bảo vệ phép chuyển DP.

### Mỗi lần push đều gán trạng thái trước

Lượt đầu đặt seen[v] trước khi push khung; lượt hai đặt component[v] trước khi push số hiệu. Nhờ đó một đỉnh không có nhiều bản sao chờ do cạnh song song hoặc nhiều đỉnh cùng trỏ tới nó.

Khung lượt đầu tăng nextEdge của cha trước khi push con. Mã không giữ một tham chiếu tới phần tử vector rồi dùng tiếp sau push_back, tránh phụ thuộc việc vector có cấp phát lại hay không.

### Kiểu số cho tổng

Mỗi đỉnh được thu tối đa một lần, nên tổng của một hành trình không vượt:

\[
\sum_{u=1}^{n}a[u]\le200000\cdot10^9=2\cdot10^{14}.
\]

Cần long long cho value, weight và dp. Chỉ khai báo dp là long long nhưng cộng tổng SCC vào một biến int vẫn có thể sai trước khi gán sang kiểu rộng hơn.

Giá trị -1 là dấu không tới được vì mọi tổng hợp lệ không âm. Nếu mở rộng sang một bài có tổng âm, không được giữ nguyên dấu này mà không phân biệt trạng thái bằng cách khác.
## 10. Vì sao lời giải tổng hợp đúng?

Có thể tách chứng minh thành ba lớp, tương ứng với ba phần cài đặt.

### Phân hoạch SCC đúng

Lượt đầu của Kosaraju ghi thời điểm hoàn tất của mọi đỉnh, không bỏ thành phần không liên quan nguồn. Xét ngược thứ tự này trên đồ thị đảo sẽ lần lượt lấy đủ một SCC chưa gán và không lấn sang SCC chưa gán khác, theo quan hệ giữa thời điểm hoàn tất và cạnh thành phần đã nêu.

Vì component được đặt ngay khi đưa đỉnh vào stack, mỗi đỉnh nhận đúng một id. Kết quả là các nhóm rời nhau phủ hết n đỉnh.

### Tối ưu trên đồ thị gốc bằng tối ưu trên DAG

Gọi OPT là tổng lớn nhất trên các hành trình gốc từ s tới t, và BEST là tổng W lớn nhất trên các đường DAG từ S tới T, nếu tồn tại.

Xét một hành trình gốc bất kỳ. Dãy SCC nó ghé, sau khi bỏ các lần liên tiếp cùng thành phần, là một đường không lặp trên DAG từ S tới T. Hành trình chỉ thu được các đỉnh trong những SCC đó và mỗi đỉnh tối đa một lần. Vì các giá trị không âm, tổng nó thu không vượt tổng W của đường thành phần. Do đó:

\[
\mathrm{OPT}\le\mathrm{BEST}.
\]

Ngược lại, xét một đường DAG từ S tới T. Với mỗi cạnh thành phần, chọn một cạnh gốc đại diện. Khi ở trong một SCC, có thể ghé mọi đỉnh, rồi đi tới đầu của cạnh đại diện dẫn sang thành phần sau. Ở thành phần cuối, ghé hết rồi kết thúc tại t.

Các đoạn nội bộ tồn tại nhờ tính liên thông mạnh; hành trình được phép lặp nên việc ghép hợp lệ. Những SCC trên đường không lặp, nên giá trị mỗi thành phần được cộng một lần. Hành trình gốc thu được đúng tổng W của đường DAG. Vì vậy:

\[
\mathrm{OPT}\ge\mathrm{BEST}.
\]

Hai chiều cho OPT=BEST. Nếu không có đường S tới T trên DAG, quan hệ bảo toàn khả năng tới được cũng cho biết không có hành trình s tới t trên đồ thị gốc.

### DP tìm đúng đường DAG tốt nhất

Kahn lấy các thành phần theo thứ tự tô-pô. Khi lấy C ra, mọi cạnh đi vào C đã được xử lý. Mỗi đường từ S tới C hoặc chỉ gồm S=C, hoặc kết thúc bằng một cạnh P->C từ một thành phần đứng trước C.

Dp[C] giữ giá trị lớn nhất từ tất cả các phương án đó. Chuyển qua cạnh C->D cộng W[D], vì D là một thành phần mới trên đường DAG. Lấy max giữ phương án tốt nhất, còn dp=-1 không tạo đường giả từ một điểm ngoài nguồn.

Theo quy nạp trên thứ tự tô-pô, sau khi xử lý xong, dp[T]=BEST nếu tới được, còn -1 nếu không. Kết hợp với phép tương đương trên, kết quả được in là đáp án của bài gốc.

### Vì sao không thể cộng mọi nhánh trước một điểm hội tụ?

Xét DAG:

```text
S -> A -> T
S -> B -> T
```

Giả sử không có cạnh A->B hoặc B->A. Một đường bắt đầu tại S có thể chọn nhánh A hoặc B, không đi cả hai. Vì vậy:

\[
\operatorname{dp}[T]
= W[T]+\max(\operatorname{dp}[A],\operatorname{dp}[B]),
\]

chứ không phải tổng hai dp. Cùng một thành phần có thể tới được từ nhiều nhánh chỉ có nghĩa có nhiều phương án, không có nghĩa một hành trình được tách đôi để thu đồng thời.

Nếu bài hỏi tổng giá trị của **mọi đỉnh tới được**, đó là một mục tiêu khác. Khi ấy có thể đánh dấu tập SCC tới được rồi cộng mỗi W một lần; không dùng DP đường đi để thay cho tổng của một tập.

## 11. Độ phức tạp và bộ nhớ

Lượt đầu Kosaraju thăm mỗi đỉnh một lần, đọc mỗi cạnh một lần. Lượt thứ hai làm tương tự trên đồ thị đảo. Tổng thời gian tìm SCC là O(n+m).

Gộp giá trị mất O(n). Duyệt danh sách cạnh để tạo DAG mất O(m). Không loại cạnh trùng bằng sắp xếp, nên phần này vẫn tuyến tính.

Kahn và DP thăm K thành phần và tối đa m mục cạnh giữa thành phần. Tổng thời gian toàn lời giải:

\[
O(n+m).
\]

Các cấu trúc chính gồm:

- Đồ thị gốc và đồ thị đảo, mỗi đồ thị có n danh sách và m mục cạnh.
- Danh sách m cạnh gốc để dựng đồ thị nén.
- Các mảng seen, component, finishOrder và các stack tường minh dùng O(n).
- DAG tối đa K đỉnh, m mục cạnh, cùng các mảng weight, indegree, dp dùng O(K).

Tổng bộ nhớ O(n+m). Các bản sao dữ liệu cạnh làm tăng hệ số hằng, nên vẫn cần đối chiếu giới hạn bộ nhớ thực tế của đề. Cận tuyến tính không có nghĩa mọi cách lưu đều có cùng số byte.

Có thể bỏ danh sách edges và dựng DAG bằng cách duyệt lại graph[u] sau khi đã có component; điều đó vẫn là O(n+m). Mã giữ danh sách cạnh để phần chuyển từ đồ thị gốc sang đồ thị nén dễ theo dõi.

Bản DFS lặp tránh phụ thuộc độ sâu ngăn xếp đệ quy. Trên một chuỗi dài, stack khung có thể chứa n phần tử; nhu cầu O(n) không biến mất, chỉ được lưu tường minh trong vector.

### Nếu chọn loại cạnh trùng bằng sắp xếp

Một lựa chọn khác là tạo các cặp (component[u],component[v]) khác nhau, sắp xếp rồi dùng unique. Cách đó có thể giảm kích thước DAG khi rất nhiều cạnh gốc nối cùng hai SCC, nhưng cần thời gian O(m log m) theo cận sắp xếp tổng quát.

Không vừa thêm bước sắp xếp vừa báo toàn lời giải O(n+m) mà không có giả thiết hoặc phương pháp gộp tuyến tính khác. Với bài chính, giữ cạnh trùng đã đủ đúng và giữ cận tuyến tính.

## 12. Truy vết đường thành phần và hành trình gốc

Nếu đề yêu cầu in dãy thành phần tốt nhất, có thể lưu predecessor[D]=C khi dp[D] được cải thiện qua C->D. Bắt đầu tại T, lần ngược predecessor tới S rồi đảo dãy.

Vì cha luôn đi theo cạnh DAG từ trước tới sau trong thứ tự tô-pô, chuỗi truy vết không tạo vòng. Dấu bằng có thể giữ lựa chọn cũ nếu chỉ cần một đáp án; không cần thay cha cho mọi phương án cùng tổng.

Nếu cần biết cạnh gốc nối hai thành phần, lưu thêm id cạnh đại diện tại chính lần cập nhật DP. Một cạnh giữa hai id thành phần chưa cho biết đầu mút cụ thể ở đồ thị gốc nếu có nhiều lựa chọn.

### Dãy SCC chưa phải dãy đỉnh đầy đủ

Giả sử đường thành phần được chọn là S,C,T. Để in một hành trình gốc thu hết giá trị, vẫn phải:

- Đi trong S từ s tới các đỉnh cần ghé và tới đầu cạnh ra đã chọn.
- Dùng cạnh nối S sang C.
- Làm tương tự trong C, rồi chuyển sang T.
- Ghé các đỉnh cần thiết trong T và tới t.

Một id SCC không mã hóa sẵn các đoạn đường nội bộ đó. Bài chính chỉ in tổng nên không phải dựng chúng.

Tính liên thông mạnh bảo đảm tồn tại hành trình thu hết, nhưng hành trình được ghép theo cách đơn giản có thể dài hơn rất nhiều so với số đỉnh. Nếu đề đòi in đường, cần tính cả số bước xuất ra, tìm cách dựng phù hợp và kiểm tra giới hạn đầu ra. Không lấy O(n+m) của bài chỉ in giá trị rồi áp nguyên cho việc in một hành trình dài tùy ý.

### Đường chỉ ghi một lần mỗi đỉnh là yêu cầu khác

Một hành trình thu hết có thể phải lặp. Xét SCC dạng ngôi sao có tâm 1 và ba lá 2,3,4, với cả hai hướng giữa tâm và mỗi lá:

```text
2 <-> 1 <-> 3
      ^
      |
      v
      4
```

Đi từ s=2 tới t=3, muốn ghé cả lá 4 phải đi kiểu `2->1->4->1->3`, lặp tâm 1. Không có đường đơn từ 2 tới 3 đi qua cả 4.

Nếu mỗi đỉnh có giá trị 1, bài hành trình được lặp có thể thu tổng 4, còn yêu cầu đường đơn không cho thu đủ bằng cách đó. SCC không tự cung cấp một đường đơn đi qua mọi đỉnh.

## 13. Một số bài tổng hợp khác trên đồ thị nén

### Được kết thúc tại một trong nhiều đích

Nếu nguồn s cố định, các điều kiện thu thập giữ nguyên nhưng đích được chọn trong tập Q, vẫn tính dp từ S một lần. Lấy giá trị lớn nhất của dp[component[q]] với q thuộc Q và trạng thái tới được.

Có thể có nhiều đích cùng SCC; chúng không tạo nhiều phần thưởng cho cùng thành phần. Tính liên thông mạnh cho phép thu hết rồi kết thúc ở bất kỳ đích được chọn trong SCC đó.

### Được dừng ở bất kỳ đỉnh nào

Nếu không bắt buộc tới t, sau khi tính dp từ S, lấy max trên mọi thành phần có dp hợp lệ. Đây là một điều kiện đích khác với bài chính, không phải luôn lấy max toàn mảng cho mọi đề.

Trong bài có t cố định, một nhánh giàu phần thưởng nhưng không dẫn tới t không được trở thành đáp án. Phép chuyển chỉ tính tốt nhất tới từng C; bước chọn kết quả phải là dp[T].

### Tối thiểu bao nhiêu điểm xuất phát để tới được mọi đỉnh?

Trên DAG nén, một thành phần có bậc vào 0 không thể được đạt từ một thành phần khác. Muốn phủ mọi đỉnh bằng khả năng tới được từ một tập điểm xuất phát, cần chọn ít nhất một điểm trong mỗi SCC có bậc vào 0.

Chọn một đại diện trong mỗi SCC nguồn là đủ. Với mọi đỉnh trên DAG hữu hạn, lần ngược các cạnh vào sẽ tới một SCC nguồn; đảo lại chuỗi cho đường từ nguồn đó tới đỉnh đang xét.

Vì thế số SCC có bậc vào 0 là số điểm xuất phát nhỏ nhất cho bài chọn nguồn tùy ý để phủ toàn đồ thị. Đây là bài về khả năng tới được từ **một tập nguồn**, không yêu cầu một hành trình duy nhất đi qua mọi vùng.

Nếu đề đã cố định một số điểm xuất phát hoặc có chi phí chọn nguồn, cần xét lại bài toán tương ứng. Không lấy công thức đếm nguồn để trả lời một mục tiêu khác mà chưa phân tích.

### Truy vấn tới được giữa các cặp đỉnh

Nếu component[u]==component[v], hai đỉnh đi tới nhau. Nếu khác nhau, u tới được v khi và chỉ khi có đường từ component[u] tới component[v] trên DAG.

Nén có thể giảm đáng kể kích thước, nhưng không tự trả lời truy vấn khác thành phần trong O(1). Cần tiếp tục duyệt từ những nguồn được hỏi, tiền xử lý quan hệ tới được khi kích thước đủ nhỏ, hoặc dùng một phương pháp phù hợp với số truy vấn và bộ nhớ.

K có thể bằng n nếu đồ thị gốc đã là DAG. Không bảo đảm nén luôn làm đồ thị nhỏ đi theo một hệ số lớn.

## 14. Những mục tiêu không được thay bằng tổng SCC một cách máy móc

### Giá trị âm được thu bắt buộc

Có hai đỉnh 1,2 với cạnh 1->2 và 2->1. Cho a[1]=5, a[2]=-100, nguồn và đích đều là 1. Nếu được kết thúc bằng đường rỗng và chỉ tự động thu ở các đỉnh đã ghé, hành trình chỉ ở 1 nhận 5.

Tổng SCC bằng -95 không đại diện cho lựa chọn tốt nhất, vì không có lý do phải ghé 2. Giữ nguyên dp cộng toàn bộ W trong bài này sẽ sai.

Nếu phần thưởng âm có thể từ chối thu và việc ghé không tạo chi phí khác, mô hình lại khác: có thể thu các phần không âm. Cần dùng đúng quy tắc đề, không tự thay giá trị âm thành 0 khi thao tác từ chối không được cho phép.

### Có chi phí hoặc giới hạn thời gian khi đi nội bộ

Hai đỉnh trong SCC đi tới nhau, nhưng đường giữa chúng có thể dài hoặc tốn tiền. Thu hết rồi tới cửa ra có thể không còn là lựa chọn tốt nhất khi mục tiêu là lợi nhuận sau chi phí hoặc tổng trong một ngân sách.

Cần giữ thêm thông tin nội bộ theo đỉnh vào, đỉnh ra, thời gian hoặc tài nguyên, hay tìm một cấu trúc riêng của SCC. Tính liên thông mạnh chỉ chứng minh đường tồn tại, không cho nó miễn phí.

### Đếm hành trình hoặc đường đơn

Một SCC có chu trình trên tuyến nguồn–đích có thể cho vô hạn hành trình nếu mỗi lần lặp được tính là một cách khác. Nén thành một đỉnh không giữ số cách đó.

Nếu chỉ đếm đường đơn, phép đi vòng để thu hoặc nối trong SCC lại có thể vi phạm yêu cầu. Việc đếm đường trên DAG nén chỉ đúng khi đề thật sự hỏi dãy thành phần hoặc đã có cách tổng hợp nội bộ được chứng minh.

### Chi phí đường ngắn nhất theo cạnh

Gộp một SCC thành một đỉnh với chi phí 0 sẽ bỏ chi phí đi từ cửa vào tới cửa ra. Một SCC không phải nhóm đỉnh có khoảng cách nội bộ bằng 0, trừ khi có thêm giả thiết thích hợp.

Không lấy ví dụ DP phần thưởng không có chi phí di chuyển để suy ra có thể giải mọi bài đường ngắn nhất bằng SCC rồi DAG. Vai trò của đồ thị nén là tách quan hệ vòng; ý nghĩa của trọng số mới phải được xây dựng riêng.
## 15. Những lỗi thường gặp

| Lỗi hoặc giả định | Hệ quả | Cách xử lý |
|---|---|---|
| Gom mọi đỉnh tới được từ một gốc thành SCC | Nhầm quan hệ một chiều với đi được cả hai chiều | Dùng thuật toán SCC đúng |
| Chỉ chạy lượt đầu Kosaraju từ s | Thiếu thứ tự của các vùng khác | Duyệt toàn đồ thị bằng vòng ngoài |
| Ghi finishOrder ngay lúc vào đỉnh | Mất bất biến thời điểm hoàn tất | Thêm khi khung DFS đã hết cạnh |
| Lượt hai đi trên đồ thị gốc với cùng thứ tự đã chọn | Không còn cặp quy tắc của Kosaraju trong bài | Lượt đầu G, lượt hai GR theo thứ tự hoàn tất giảm dần |
| Chỉ đảo thứ tự danh sách kề thay vì đảo hướng cạnh | Đồ thị đảo không được tạo đúng | Với mỗi u->v, thêm v->u vào GR |
| Đánh dấu component khi pop | Có thể đưa trùng một đỉnh nhiều lần vào stack | Gán id ngay khi push |
| Đưa cạnh nội bộ SCC vào DAG | Tạo cạnh tự nối, Kahn không xử lý hết | Chỉ giữ cạnh giữa hai id khác nhau |
| Mặc định id SCC tăng là thứ tự tô-pô cho mọi cách cài | DP có thể chạy sai thứ tự | Dựng thứ tự rõ ràng hoặc chứng minh quy ước id cụ thể |
| Gộp cạnh trùng nhưng không tính lại indegree | Có đỉnh không bao giờ về bậc vào 0 | Đếm và giảm trên cùng tập mục cạnh |
| Chỉ đưa S vào Kahn khi S còn bậc vào dương | S có thể chờ các cạnh vào từ vùng ngoài | Tô-pô toàn DAG hoặc tính lại bậc trong đồ thị con được chọn |
| Không giảm indegree từ đỉnh dp=-1 | Chặn cả các đỉnh tới được có cha ngoài vùng nguồn | Chỉ bỏ chuyển DP, vẫn xử lý cấu trúc Kahn |
| Khởi tạo mọi dp bằng 0 | Cho phép bắt đầu ở vùng không tới được | Chỉ dp[S]=W[S], phần còn lại chưa tới được |
| Cộng dp của mọi cha | Thu đồng thời những nhánh không thể cùng đi | Lấy max theo các đường kết thúc tại thành phần |
| Trả max toàn dp khi đích cố định | Có thể chọn nhánh không dẫn tới t | Trả đúng dp[T] |
| Cộng tổng SCC bằng int | Có thể tràn trước khi chuyển sang dp | Dùng long long từ bước cộng giá trị |
| Coi s=t thì chỉ nhận a[s] | Bỏ phần còn lại trong SCC có thể ghé rồi quay về | Xét thành phần nguồn–đích theo đúng quy tắc lặp |
| Gộp bằng tổng khi cấm lặp hoặc có phí di chuyển | Lập luận thu hết không còn đúng | Phân tích lại thông tin nội bộ cần giữ |
| Đồ thị đổi cạnh nhưng dùng component cũ | Các SCC và DAG có thể thay đổi | Xây lại hoặc dùng phương pháp duy trì thích hợp |

Một cách kiểm tra cấu trúc hữu ích khi tự cài là đếm số thành phần Kahn đã lấy ra. Nó phải bằng componentCount. Nếu ít hơn, dữ liệu dựng DAG hoặc indegree có lỗi, hoặc phần chia SCC chưa đúng. Không in kết quả từ một lượt DP còn thiếu rồi coi các đỉnh chưa xử lý là không tới được.

Trong mã của bài, tính DAG được bảo đảm bởi phân hoạch SCC đúng và việc bỏ cạnh nội bộ. Không cần chạy một thuật toán phát hiện chu trình khác chỉ để giải cùng bài, nhưng bất biến này giúp định vị lỗi khi triển khai.

## 16. Bộ ca tự kiểm thử

Các ca sau độc lập. Trọng số trong bảng là giá trị của đỉnh, không phải trọng số cạnh.

| Ca | Dữ liệu chính | Kết quả cần có | Điều kiểm tra |
|---|---|---|---|
| Một đỉnh không cạnh | n=1, a[1]=7, s=t=1 | 7 | SCC đơn và giá trị nguồn |
| Nguồn cũng là đích trong chu trình | 1->2,2->1; a=[3,4], s=t=1 | 7 | Có thể thu rồi quay về nguồn |
| Tất cả giá trị 0 | Có đường từ s tới t | 0 | Không nhầm tổng 0 với chưa tới được |
| Không tới được | n=2, không cạnh, s=1,t=2 | -1 | Nguồn cố định và trạng thái không có đường |
| Một chiều không phải SCC | Chỉ 1->2, a=[2,3], s=2,t=1 | -1 | Không gom theo liên thông vô hướng |
| Một SCC lớn | Chu trình qua mọi đỉnh | Tổng tất cả a | Gộp đúng vùng đi được hai chiều |
| Đồ thị vốn là DAG | Mỗi đỉnh riêng một SCC | Khớp DP trực tiếp trên DAG | Trường hợp K=n |
| Nhiều cạnh giữa hai SCC | Giữ nhiều mục cùng from,to | Kahn vẫn xử lý đủ | Indegree theo từng mục cạnh |
| Cạnh tự nối | Một đỉnh có cạnh tới chính nó | Không tạo cạnh tự nối trong DAG | Bỏ cạnh nội bộ |
| Hai nhánh hội tụ | S->A->T, S->B->T | Chọn một nhánh tốt nhất | Không cộng các nhánh loại trừ nhau |
| Cha ngoài vùng nguồn | 1->2,3->2; s=1,t=2 | Tới được 2 sau khi xử lý cả hai cạnh vào | Kahn không bỏ vùng dp=-1 |
| Vùng giàu nhưng cô lập | Đỉnh giá trị rất lớn không tới được | Không đóng góp | Không khởi tạo mọi dp bằng 0 |
| Nhánh không dẫn tới t | Tới được vùng giá trị lớn nhưng không quay về t | Không chọn nó làm kết quả | Phân biệt dp[T] với max toàn mảng |
| Chuỗi dài 200000 đỉnh | Mỗi a=1, từ đầu tới cuối | 200000 | DFS lặp ở độ sâu lớn |
| Tổng lớn | Nhiều đỉnh cùng hành trình, mỗi a=10^9 | Tổng có thể vượt int | Kiểu long long |

### Dữ liệu làm lộ lỗi cộng mọi nhánh

Đầu vào:

```text
4 4 1 4
1 10 20 2
1 2
1 3
2 4
3 4
```

Kết quả:

```text
23
```

Chọn đường 1->3->4 nhận 1+20+2=23. Không tồn tại hành trình từ 1 tới 4 thu cả 10 lẫn 20, vì không có bước chuyển giữa hai nhánh.

### Dữ liệu làm lộ lỗi bỏ Kahn ở vùng không tới được

Đầu vào:

```text
3 2 1 2
2 3 100
1 2
3 2
```

Kết quả:

```text
5
```

Cả đỉnh 1 và 3 đều có bậc vào 0. Chỉ 1 có dp hợp lệ, nhưng vẫn phải lấy 3 ra để bỏ cạnh 3->2 trong tính bậc vào. Khi đã xử lý hai cạnh vào, 2 mới về bậc vào 0.

Giá trị 100 của đỉnh 3 không được cộng vì nguồn là 1 và không có đường tới 3. Vai trò của việc xử lý 3 trong Kahn là hoàn tất thứ tự DAG, không phải đưa nó vào hành trình.

### Kiểm tra phân hoạch SCC độc lập trên đồ thị nhỏ

Có thể tính ma trận reach bằng một BFS hoặc DFS từ từng đỉnh. Với mọi cặp u,v, cần có:

\[
\operatorname{component}[u]=\operatorname{component}[v]
\quad\Longleftrightarrow\quad
\operatorname{reach}[u][v]\land\operatorname{reach}[v][u].
\]

So quan hệ hai đỉnh cùng nhóm, không so trực tiếp số id giữa hai cài đặt. Hai thuật toán có thể đánh số thành phần khác nhau mà vẫn cho cùng phân hoạch.

Cũng nên kiểm tra mỗi đỉnh có một id hợp lệ, tổng các weight bằng tổng a của mọi đỉnh, mỗi cạnh DAG nối hai id khác nhau và Kahn xử lý đủ K thành phần.

Sau khi dựng DAG, quan hệ tới được giữa các thành phần phải khớp quan hệ gốc theo phép tương ứng. Không có đường ngược giữa hai SCC khác nhau cùng có quan hệ hai chiều; nếu xuất hiện, chúng phải được gộp.

### Đối chiếu giá trị tối ưu bằng không gian trạng thái nhỏ

Trên đồ thị rất nhỏ, chẳng hạn n<=10, có thể dùng một lời giải tham chiếu không dựa vào SCC. Trạng thái là:

```text
(u, mask): dang o u, tap dinh da ghe la mask
```

Bắt đầu tại (s, bit(s)). Với mỗi cạnh u->v, chuyển sang (v, mask hoặc bit(v)). Duyệt mọi trạng thái tới được, đánh dấu cả cặp để tránh lặp vô hạn trên chu trình.

Tổng phần thưởng của một trạng thái bằng tổng a của các bit trong mask. Lấy lớn nhất trên các trạng thái có đỉnh hiện tại là t. Nếu không có trạng thái như vậy thì không có hành trình.

Không dừng mở rộng ngay lần tới t, vì bài cho phép đi tiếp trong một vùng rồi quay lại kết thúc ở t với nhiều phần thưởng hơn. Việc chỉ ghi nhận các trạng thái tại t và vẫn duyệt tiếp phù hợp hợp đồng hành trình của bài.

Có tối đa n*2^n trạng thái và các bước chuyển tương ứng. Cách này chỉ dành cho dữ liệu nhỏ để đối chiếu, không thay lời giải O(n+m) trên giới hạn lớn. Nó giữ tập đỉnh đã thu một cách tường minh, nên kiểm tra trực tiếp phép gộp W mà không dùng lại cùng lập luận DP trên SCC.

### Một số quan hệ hỗ trợ tự kiểm tra

Với đúng bài chính:

- Thêm một cạnh không làm tổng tối ưu giảm nếu trước đó đã có hành trình hợp lệ.
- Đổi thứ tự nhập cạnh không làm đổi đáp án, dù có thể đổi cây DFS và số id SCC.
- Nhân mọi a[u] với cùng số nguyên không âm c nhân mọi đáp án hữu hạn với c, miễn kiểu số đủ chứa; trạng thái không có đường vẫn giữ nguyên.
- Nếu s,t thuộc cùng SCC, đáp án bằng W của SCC đó, vì không thể rời vùng rồi quay lại qua DAG.
- Mọi đáp án hữu hạn nằm trong đoạn từ 0 tới tổng a của toàn đồ thị.

Các tính chất này phát hiện nhiều lỗi nhưng không thay thế việc đối chiếu tính tối ưu. Một giá trị nằm trong cận tổng vẫn có thể sai vì cộng những nhánh không thể cùng ghé.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Vì sao đồ thị nén không thể có chu trình giữa các SCC khác nhau?

Nếu có chu trình, các thành phần trên đó đi tới nhau theo cả hai chiều bằng cạnh nối và đường nội bộ. Chúng phải là một SCC, trái với việc đã là các thành phần khác nhau.

### Câu 2. Đỉnh đơn lẻ không có cạnh có phải một SCC không?

Có. Đường rỗng cho phép một đỉnh tới chính nó. Không cần có cạnh tự nối để nó thuộc một thành phần.

### Câu 3. Khi nào có thể cộng mọi giá trị trong SCC thành W?

Trong bài này, giá trị không âm, mỗi đỉnh thu một lần, được lặp đỉnh và cạnh, không có giới hạn bước hoặc chi phí di chuyển. Có thể ghé hết rồi tới bất kỳ điểm ra cần dùng trong SCC.

### Câu 4. Nếu cấm lặp đỉnh thì phép cộng còn đúng chung không?

Không. Một SCC có thể cần lặp một đỉnh trung gian để ghé hết các nhánh. Liên thông mạnh không bảo đảm đường đơn qua mọi đỉnh giữa hai đầu cho trước.

### Câu 5. Tại sao không dùng thứ tự phát hiện thay thứ tự hoàn tất trong Kosaraju?

Lượt hai dựa vào quan hệ giữa thời điểm hoàn tất lớn nhất của các SCC và hướng cạnh giữa chúng. Thứ tự phát hiện không có cùng quan hệ đó. DFS lặp phải ghi đúng mốc ra của từng khung.

### Câu 6. Cạnh song song giữa hai SCC có bắt buộc xóa không?

Không với bài DP lấy max này. Có thể giữ nếu tăng và giảm indegree theo từng mục cạnh một cách nhất quán. Loại trùng có thể giảm dữ liệu nhưng cần tính thêm chi phí và không làm lệch bậc vào.

### Câu 7. Vì sao một đỉnh không tới được từ S vẫn cần được xử lý trong Kahn toàn cục?

Nó có thể có cạnh vào một đỉnh tới được. Cạnh đó cần được bỏ để bậc vào về 0, dù không được dùng để chuyển DP. Trạng thái tới được và cấu trúc thứ tự tô-pô là hai dữ liệu khác nhau.

### Câu 8. Nếu s=t thì chỉ lấy giá trị của s có đủ không?

Không nhất thiết. Có thể ghé mọi đỉnh trong SCC của s rồi quay về s. Với điều kiện bài chính, đáp án là tổng W của SCC đó.

### Câu 9. Vì sao không cộng dp của tất cả cha vào một thành phần?

Dp mô tả một hành trình theo một đường DAG. Những nhánh khác nhau có thể loại trừ nhau, nên phải chọn phương án lớn nhất tới thành phần, không giả sử hành trình tách ra thu cả hai nhánh.

### Câu 10. Sau nén, truy vấn tới được giữa hai SCC bất kỳ có tự thành O(1) không?

Không. Nếu khác SCC, vẫn cần biết có đường trên DAG hay không. Nén chỉ thay cấu trúc vùng, không tự tiền xử lý toàn bộ quan hệ tới được.

### Câu 11. Đường ngắn nhất có trọng số có thể nén SCC rồi cho chi phí nội bộ 0 không?

Không nói chung. Đi từ cửa vào tới cửa ra của SCC có thể tốn chi phí và phụ thuộc hai đầu. Cần mô hình tổng hợp nội bộ riêng; liên thông mạnh chỉ bảo đảm tồn tại đường.

### Câu 12. Vì sao có thể dùng -1 làm dấu chưa tới được trong DP của bài?

Vì mọi giá trị đỉnh không âm, nên mọi tổng hợp lệ cũng không âm. Nếu bài khác cho phép tổng âm, cần dùng một trạng thái tách biệt hoặc một giá trị âm vô cùng được chọn và xử lý an toàn.

Nén SCC giúp chuyển phần quan hệ giữa các vùng tuần hoàn thành một DAG có thứ tự xử lý rõ ràng. Để dùng cấu trúc đó cho một bài tổng hợp, cần chứng minh cả cách gộp thông tin trong vùng và cách kết hợp giữa các vùng. Với bài thu thập giá trị không âm cho phép đi lại, mỗi SCC đóng góp toàn bộ tổng của nó, còn DAG quyết định những vùng nào có thể nằm trên cùng một hành trình từ nguồn tới đích.