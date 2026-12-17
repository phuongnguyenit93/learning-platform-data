# Chuyển bài toán phân bổ và chia nhóm thành mạng luồng

Một bài phân người vào nhóm có thể có nhiều điều kiện cùng lúc: mỗi người chỉ vào một nhóm, chỉ một số nhóm phù hợp với từng người, và mỗi nhóm có giới hạn số chỗ. Chọn lần lượt một nhóm còn chỗ cho từng người có thể bỏ lỡ một cách phân tốt hơn vì những lựa chọn đã chốt cần được sửa lại.

Mạng luồng biểu diễn các điều kiện đó bằng những cạnh có dung lượng. Một đơn vị luồng đi từ nguồn, qua một người, qua một nhóm rồi tới đích tương ứng với một lần phân người hợp lệ. Các giới hạn cục bộ trên cạnh ghép thành một nghiệm thỏa toàn bộ giới hạn.

Một mô hình thường gặp:

```text
nguon S -> nguoi i -> nhom j -> dich T
```

- S->i có dung lượng 1: một người được phân nhiều nhất một lần.
- I->j chỉ tồn tại nếu người i được phép vào nhóm j, dung lượng 1.
- J->T có dung lượng bằng số chỗ của nhóm j.

Tìm luồng lớn nhất cho số người được phân lớn nhất. Nếu cần phân đủ P người, kiểm tra giá trị luồng có bằng P không. Bài học xây dựng mô hình, chứng minh hai chiều, giải thích mạng dư và đưa ra một cài đặt C++17 có khôi phục cách phân nhóm.

## 1. Nhận diện một đơn vị đang được phân bổ

Trước khi vẽ mạng, hãy viết rõ một đơn vị luồng nghĩa là gì. Trong ví dụ chính, một đơn vị là **một người được nhận vào một nhóm**.

Có thể thay người và nhóm bằng các đối tượng khác nếu cấu trúc điều kiện tương tự:

| Bối cảnh | Một đơn vị | Giới hạn ở phía trái | Giới hạn ở phía phải |
|---|---|---|---|
| Phân người vào ca | Một người làm một ca | Mỗi người tối đa một ca | Số người tối đa của ca |
| Giao tác vụ đơn vị cho máy | Một tác vụ được xử lý | Tác vụ chỉ giao một máy | Số tác vụ máy nhận được |
| Phân học viên vào lớp | Một học viên được xếp lớp | Học viên thuộc một lớp | Số chỗ của lớp |
| Chọn cặp phù hợp | Một cặp được chọn | Mỗi đối tượng trái dùng một lần | Mỗi đối tượng phải dùng một lần |
| Chuyển hàng chia nhỏ được | Một đơn vị hàng | Lượng cung của kho | Năng lực nhận của nơi đến |

Các dòng trong bảng không tự là cùng một bài. Mô hình phù hợp khi những giới hạn có thể được biểu diễn bằng lượng đi qua các cạnh hoặc các nút, và các lựa chọn qua mỗi cặp được cho phép độc lập theo đúng đề.

Nếu một tác vụ dài 5 giờ phải được giao nguyên vẹn cho một máy, một đơn vị luồng là một giờ có thể làm tác vụ bị chia cho nhiều máy. Khi đó phải xem lại tính không chia nhỏ, không chỉ đổi dung lượng nguồn thành 5 rồi coi đã xong.

### Đếm số người khác tối ưu mức hài lòng

Mạng luồng dung lượng trong bài chỉ làm lớn nhất **số lượng được phân**, không phân biệt một nhóm được ưu tiên hơn nhóm khác.

Nếu mỗi cách phân có một điểm hài lòng hoặc chi phí, hai nghiệm cùng phân đủ P người có thể khác chất lượng. Muốn tối ưu thêm đại lượng ấy có thể cần mô hình chi phí, chẳng hạn luồng chi phí nhỏ nhất, theo đúng yêu cầu. Dùng max flow rồi chọn một nghiệm bất kỳ không tự tối ưu sở thích.

### Đơn vị và các giới hạn phải nhất quán

Nếu cạnh nguồn đếm người, cạnh nhóm tới đích cũng phải đếm số người hoặc số suất tương đương. Không đặt một cạnh bằng số người và cạnh khác bằng tổng giờ khi một người có số giờ khác nhau mà chưa có phép chuyển mô hình.

Một phép tính ra một số không vượt các dung lượng chưa đủ. Ý nghĩa của từng lượng phải tương ứng một lựa chọn thực của bài gốc.

## 2. Những khái niệm luồng cần cho mô hình

Một mạng có hướng gồm nguồn S, đích T và dung lượng nguyên không âm c(e) của mỗi cạnh. Một luồng gán lượng f(e) thỏa:

\[
0\le f(e)\le c(e).
\]

Tại mọi đỉnh ngoài S,T, tổng lượng vào bằng tổng lượng ra. Đó là điều kiện bảo toàn luồng.

Giá trị luồng là lượng ròng đi ra khỏi S, cũng bằng lượng ròng đi vào T. Trong mạng nhiều lớp của bài chính không có cạnh gốc đi vào S hoặc đi ra T, nên có thể đọc trực tiếp tổng lượng trên các cạnh nguồn.

### Dung lượng là cận trên, không phải lượng bắt buộc

Cạnh nhóm j->T có dung lượng b[j] chỉ yêu cầu nhóm nhận **không quá** b[j] người. Nó không bắt buộc nhóm đủ b[j] người.

Nếu đề yêu cầu mỗi nhóm có ít nhất l[j] người, một cạnh chỉ có dung lượng trên b[j] chưa biểu diễn điều kiện ấy. Bài có cận dưới cần thêm cơ chế hoặc một mô hình khác được chứng minh, sẽ được phân biệt ở phần giới hạn.

### Bảo toàn tạo sự liên kết giữa các lớp

Ở đỉnh người i, lượng vào từ S bằng lượng ra các nhóm. Nếu người nhận một đơn vị từ S, nó phải gửi đúng một đơn vị tới một nhóm phù hợp, không tự biến mất giữa đường.

Ở đỉnh nhóm j, tổng lượng đến từ những người bằng lượng ra T. Dung lượng j->T vì vậy giới hạn tổng người trong nhóm, không chỉ từng người riêng lẻ.

Đây là lý do phải có cả các cạnh lớp giữa và một cạnh tổng ở nhóm. Chỉ đặt i->j dung lượng 1 không ngăn nhiều người khác nhau cùng vào nhóm quá số chỗ.

## 3. Dựng mạng cho bài phân người vào nhóm

Có P người và G nhóm. Người i có một danh sách các nhóm được phép tham gia. Nhóm j có b[j] chỗ. Mỗi người thuộc nhiều nhất một nhóm, một số người có thể chưa được phân.

Tạo các đỉnh riêng biệt:

```text
S
P dinh nguoi
G dinh nhom
T
```

Không dùng cùng một số hiệu mạng cho “người số 1” và “nhóm số 1”. Chúng thuộc hai lớp, có vai trò khác nhau.

Một cách ánh xạ số hiệu:

\[
S=0,\quad \operatorname{person}(i)=i,
\quad \operatorname{group}(j)=P+j,
\quad T=P+G+1.
\]

Tổng số đỉnh mạng là P+G+2.

### Các cạnh cần tạo

| Cạnh | Dung lượng | Điều kiện được mã hóa |
|---|---:|---|
| S->person(i) | 1 | Mỗi người được phân tối đa một nhóm |
| Person(i)->group(j) nếu phù hợp | 1 | Chỉ chọn cặp được phép |
| Group(j)->T | b[j] | Tổng người của nhóm không vượt số chỗ |

Không tạo cạnh người–nhóm cho một cặp bị cấm rồi trông chờ thuật toán tự tránh nó. Không có khái niệm “ít thích hơn” trong một cạnh max flow không có chi phí: nếu cạnh có dung lượng dương, thuật toán có quyền dùng.

Đặt dung lượng 1 ở cạnh giữa đủ dùng vì mỗi người chỉ đưa tối đa một đơn vị. Có thể có những cận lớn hơn vẫn cho cùng miền nghiệm trong mô hình này, nhưng số 1 diễn đạt trực tiếp rằng một cặp nhận hoặc không nhận một người.

### Không cần cạnh giữa hai người hoặc hai nhóm

Mạng cơ bản chỉ có cạnh gốc theo các lớp. Cạnh giữa hai người có thể cho phép một người chuyển lượng qua người khác và làm mất ý nghĩa ban đầu. Cạnh giữa hai nhóm có thể cho một nhóm dùng chỗ ở nhóm khác mà không có quy tắc của đề.

Các cạnh dư chiều ngược xuất hiện khi chạy thuật toán có vai trò hoàn tác lựa chọn, không phải những cạnh gốc cho phép phân người vào một nhóm bị cấm. Cần phân biệt hai loại cạnh này khi đọc hình mạng sau cập nhật.

## 4. Chứng minh mô hình tương đương bài phân bổ

Một mô hình tốt phải chứng minh được cả từ cách phân tới luồng và từ luồng tới cách phân.

### Từ một cách phân hợp lệ tới một luồng

Với mỗi người i được phân vào nhóm j, gửi một đơn vị theo đường:

\[
S\to\operatorname{person}(i)
 \to\operatorname{group}(j)\to T.
\]

Mỗi người dùng tối đa một đường nên cạnh nguồn dung lượng 1 không bị vượt. Cặp được phép nên cạnh giữa tồn tại. Số người vào một nhóm không vượt b[j], nên cạnh cuối cũng không bị vượt.

Mỗi đường đưa vào rồi đưa ra cùng một lượng ở các đỉnh trung gian, vì vậy bảo toàn được giữ. Giá trị luồng bằng số người đã phân.

### Từ một luồng nguyên tới một cách phân

Tại người i, cạnh nguồn chỉ có thể mang 0 hoặc 1 vì dung lượng 1 và luồng nguyên. Bảo toàn buộc tổng luồng trên các cạnh tới nhóm bằng lượng đó.

Do các lượng không âm và nguyên, nếu tổng bằng 1 thì có đúng một cạnh tới nhóm mang 1. Phân i vào nhóm ấy. Nếu tổng bằng 0 thì i chưa được phân.

Mỗi cạnh giữa có thật theo danh sách phù hợp. Với nhóm j, số người nhận bằng tổng luồng vào, cũng bằng luồng trên j->T và không vượt b[j]. Cách phân thu được hợp lệ và có số người bằng giá trị luồng.

### Vì sao có thể yêu cầu luồng nguyên?

Các dung lượng là số nguyên. Bắt đầu từ luồng 0 và mỗi lần tăng một lượng nguyên bằng dung lượng dư nhỏ nhất của một đường tăng, mọi giá trị tiếp tục nguyên. Thuật toán đường tăng trong bài sẽ tìm được một luồng lớn nhất có tính chất này.

Không phải mọi phép gán luồng khả thi theo số thực đều biểu diễn trực tiếp một cách phân: một người có thể chia 0.5 cho hai nhóm. Điều cần là tồn tại và tìm được một nghiệm tối ưu **nguyên**, nhờ cấu trúc luồng với dung lượng nguyên.

Hai chiều trên cho thấy số người phân được lớn nhất bằng max flow. Nó cũng cho cách đọc lại một lời giải cụ thể, không chỉ một giá trị.

## 5. Vì sao một cách phân tham lam có thể bị kẹt?

Có hai người và hai nhóm, mỗi nhóm có một chỗ:

```text
nguoi A: duoc vao nhom 1 hoac nhom 2
nguoi B: chi duoc vao nhom 1
```

Nếu nhận A vào nhóm 1 trước, B không còn chỗ phù hợp. Giữ nguyên quyết định cũ chỉ phân được một người.

Nhưng có cách phân đủ cả hai:

```text
A -> nhom 2
B -> nhom 1
```

Vấn đề không phải thiếu chỗ tổng cộng mà là một lựa chọn trước đã dùng mất chỗ duy nhất của người ít lựa chọn hơn.

Có thể nghĩ tới quy tắc xử lý người ít lựa chọn trước, nhưng các trường hợp phức tạp hơn còn có những xung đột lồng nhau. Muốn một thuật toán tổng quát có chứng minh, cần cơ chế sửa những cách phân cũ theo nhiều bước, không chỉ chọn người hoặc nhóm theo một tiêu chí cục bộ chưa được chứng minh.

Mạng dư cung cấp chính cơ chế đó: đi theo một cạnh dư ngược để hủy bớt một lựa chọn cũ, rồi chuyển lượng sang một đường khác, đồng thời giữ toàn bộ các giới hạn.
## 6. Mạng dư biểu diễn phần còn có thể thay đổi

Với một cạnh gốc u->v dung lượng c, hiện mang luồng f:

- Hướng thuận còn có thể tăng c-f đơn vị.
- Hướng ngược cho phép giảm f đơn vị đã gửi trước đó.

Đó là các dung lượng dư. Khi thêm một cạnh gốc vào cấu trúc dữ liệu, tạo luôn một cặp cạnh:

```text
u -> v, dung luong du ban dau c
v -> u, dung luong du ban dau 0
```

Hai cạnh lưu vị trí của nhau. Khi đẩy delta theo một cạnh dư:

```text
du thuan -= delta
du nguoc += delta
```

Nếu cạnh dư đang đi là hướng ngược của một lựa chọn cũ, thao tác này tương đương giảm lượng trên cạnh gốc. Không tạo một lựa chọn gốc trái phép.

### Sửa ví dụ A,B bằng một đường tăng

Sau khi đã gửi một đơn vị theo S->A->nhóm 1->T, có cạnh dư nhóm 1->A mang dung lượng 1. Còn đường dư:

```text
S -> B -> nhom 1 -> A -> nhom 2 -> T
```

Đẩy một đơn vị theo đường này có các tác động:

1. Nhận B từ nguồn và gửi B tới nhóm 1.
2. Đi ngược nhóm 1->A để hủy việc A ở nhóm 1.
3. Gửi A tới nhóm 2 và dùng một chỗ của nhóm 2.

Số người được phân tăng từ 1 lên 2. Tại nhóm 1, một người vào mới đi cùng một người chuyển đi nên nhóm không vượt số chỗ. Những đỉnh trung gian vẫn bảo toàn lượng vào,ra.

Nhìn riêng cạnh dư nhóm->người có thể có vẻ ngược mô hình các lớp ban đầu. Nhìn toàn đường tăng sẽ thấy nó sửa một nghiệm hợp lệ thành một nghiệm hợp lệ tốt hơn.

### Không tìm đường chỉ trên các cạnh gốc chưa đầy

Nếu bỏ các cạnh dư ngược khỏi BFS, ví dụ trên sẽ không có đường sửa và thuật toán có thể dừng ở giá trị 1. Nó khi ấy chỉ là một cách chọn tham lam có thêm tìm đường, chưa phải thuật toán max flow đúng.

Cạnh ngược dung lượng 0 lúc đầu vẫn phải được lưu và cập nhật. Không chờ tới khi cần mới đoán hoặc tìm ngược bằng cách quét cả danh sách kề.

## 7. Đường tăng và điều kiện tối ưu

Một đường tăng là đường từ S tới T trên những cạnh dư có dung lượng dương. Chọn delta bằng dung lượng dư nhỏ nhất trên đường rồi cập nhật mọi cặp cạnh của đường.

Dung lượng và bảo toàn vẫn được giữ, còn giá trị luồng tăng delta. Trong mạng phân người, mọi cạnh đi ra S ban đầu có dung lượng 1, nên mỗi đường tăng đơn từ S tới T có nút thắt 1. Mỗi lần tăng thêm đúng một người.

Khi không còn đường dư S tới T, luồng hiện tại đã lớn nhất. Có thể hiểu điều kiện này bằng lát cắt:

1. Từ S, đánh dấu tập R các đỉnh còn tới được qua cạnh dư dương.
2. T không thuộc R vì không còn đường tăng.
3. Mỗi cạnh gốc từ R ra ngoài R đã bão hòa; nếu còn dư dương thì đầu kia cũng phải tới được.
4. Mỗi cạnh gốc từ ngoài R vào R có luồng 0; nếu có luồng dương, cạnh dư ngược đi ra khỏi R sẽ làm đầu kia tới được.

Lượng luồng vì vậy bằng tổng dung lượng các cạnh gốc đi từ R ra ngoài. Bất kỳ luồng nào cũng không thể vượt tổng dung lượng một lát cắt nguồn–đích. Nghiệm hiện tại đạt cận đó, nên tối ưu.

Đây là cơ sở của quan hệ luồng lớn nhất và lát cắt nhỏ nhất. Đường tăng đã hết là một chứng nhận tối ưu, không phải một giới hạn tùy ý về số lần thử.

### Chọn BFS cho bài minh họa

BFS trong mạng dư tìm đường có ít cạnh nhất về số cạnh dư, không xét dung lượng như một chi phí đường đi. Đẩy luồng theo các đường BFS lặp lại là thuật toán Edmonds–Karp.

Cài đặt dưới đây dùng phương án này vì mô hình có tổng giá trị không vượt P. Có tối đa P lần tăng, mỗi BFS xét O(V+E) dữ liệu của mạng dư. Nó đủ minh họa hoàn chỉnh trong giới hạn đã chọn mà không cần triển khai luồng chặn.

Với mạng tổng quát có dung lượng rất lớn hoặc nhiều đỉnh,cạnh, phải chọn thuật toán theo giới hạn, có thể là Dinic hoặc một phương án khác. Không lấy cận theo P của mạng đơn vị nguồn để báo cho mọi mạng luồng bất kỳ.

## 8. Bài toán hoàn chỉnh: phân nhiều người nhất vào nhóm

Có P người đánh số 1 tới P và G nhóm đánh số 1 tới G. Nhóm j có b[j] chỗ. Cho A cặp phù hợp (i,j), nghĩa là người i được phép vào nhóm j.

Mỗi người được nhận vào nhiều nhất một nhóm. Nhóm được nhận không vượt số chỗ của nó. Hãy tìm số người được nhận lớn nhất và in một cách phân đạt số đó.

Ràng buộc:

\[
1\le P,G\le1000,\qquad
0\le A\le20000,\qquad 0\le b[j]\le P.
\]

Mỗi cặp phù hợp chỉ xuất hiện một lần. Có thể có người không phù hợp nhóm nào, nhóm không ai chọn hoặc nhóm có 0 chỗ. Không có giới hạn tối thiểu của nhóm, không có sở thích kèm điểm và không có điều kiện xung đột giữa hai người cùng nhóm.

### Dữ liệu vào

Dòng đầu chứa P,G,A. Dòng thứ hai chứa G số b[1] tới b[G]. Mỗi dòng trong A dòng tiếp theo chứa i,j, với 1<=i<=P,1<=j<=G.

### Dữ liệu ra

Dòng đầu chứa số người được nhận lớn nhất F. Dòng thứ hai chứa P số assigned[1],...,assigned[P]:

- Assigned[i]=j nếu người i được nhận vào nhóm j.
- Assigned[i]=0 nếu người i chưa được nhận.

Có thể in bất kỳ cách phân tối ưu nào. Để trả lời bài chỉ hỏi có thể phân đủ mọi người hay không, kiểm tra F=P; không cần buộc mỗi nhóm đầy chỗ.

### Ví dụ

Dữ liệu vào:

```text
4 2 5
1 2
1 1
1 2
2 1
3 2
4 2
```

Một kết quả hợp lệ:

```text
3
2 1 2 0
```

Người 2 chỉ được vào nhóm 1. Người 1 có thể chuyển sang nhóm 2. Nhóm 2 có hai chỗ nên thêm một trong hai người 3,4. Tổng số chỗ là 3, vì vậy không thể phân cả bốn người.

Dãy `2 1 0 2` cũng đúng. Một bộ kiểm tra phải chấp nhận những cách phân khác nhau khi số người bằng giá trị tối ưu và mọi giới hạn đều thỏa.

## 9. Cài đặt C++17 với mạng dư và khôi phục phân nhóm

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

class EdmondsKarp {
    struct Edge {
        int to;
        int reverseIndex;
        int residual;
    };

    vector<vector<Edge>> graph;

public:
    explicit EdmondsKarp(int vertexCount) : graph(vertexCount) {}

    // Trong mo hinh bai, from va to thuoc hai lop khac nhau.
    int addEdge(int from, int to, int capacity) {
        int index = static_cast<int>(graph[from].size());
        int reverseIndex = static_cast<int>(graph[to].size());
        graph[from].push_back({to, reverseIndex, capacity});
        graph[to].push_back({from, index, 0});
        return index;
    }

    int residualCapacity(int from, int edgeIndex) const {
        return graph[from][edgeIndex].residual;
    }

    int maxFlow(int source, int sink) {
        int vertexCount = static_cast<int>(graph.size());
        int totalFlow = 0;
        vector<int> previousVertex(vertexCount);
        vector<int> previousEdge(vertexCount);

        while (true) {
            fill(previousVertex.begin(), previousVertex.end(), -1);
            queue<int> pending;
            previousVertex[source] = source;
            pending.push(source);

            while (!pending.empty() && previousVertex[sink] == -1) {
                int u = pending.front();
                pending.pop();

                for (int index = 0;
                     index < static_cast<int>(graph[u].size()); ++index) {
                    const Edge& edge = graph[u][index];
                    if (edge.residual == 0 ||
                        previousVertex[edge.to] != -1) {
                        continue;
                    }
                    previousVertex[edge.to] = u;
                    previousEdge[edge.to] = index;
                    pending.push(edge.to);
                    if (edge.to == sink) {
                        break;
                    }
                }
            }

            if (previousVertex[sink] == -1) {
                break;
            }

            int delta = numeric_limits<int>::max();
            for (int v = sink; v != source; v = previousVertex[v]) {
                int u = previousVertex[v];
                delta = min(delta, graph[u][previousEdge[v]].residual);
            }

            for (int v = sink; v != source; v = previousVertex[v]) {
                int u = previousVertex[v];
                Edge& edge = graph[u][previousEdge[v]];
                int reverseIndex = edge.reverseIndex;
                edge.residual -= delta;
                graph[v][reverseIndex].residual += delta;
            }
            totalFlow += delta;
        }
        return totalFlow;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int people, groups, allowedCount;
    cin >> people >> groups >> allowedCount;
    vector<int> capacity(groups + 1);
    for (int group = 1; group <= groups; ++group) {
        cin >> capacity[group];
    }

    int source = 0;
    int sink = people + groups + 1;
    EdmondsKarp flow(sink + 1);

    for (int person = 1; person <= people; ++person) {
        flow.addEdge(source, person, 1);
    }
    for (int group = 1; group <= groups; ++group) {
        flow.addEdge(people + group, sink, capacity[group]);
    }

    // (so nhom, vi tri canh thuan trong danh sach cua nguoi)
    vector<vector<pair<int, int>>> choices(people + 1);
    for (int index = 0; index < allowedCount; ++index) {
        int person, group;
        cin >> person >> group;
        int edgeIndex = flow.addEdge(person, people + group, 1);
        choices[person].push_back({group, edgeIndex});
    }

    int maximumAssigned = flow.maxFlow(source, sink);
    vector<int> assigned(people + 1, 0);

    for (int person = 1; person <= people; ++person) {
        for (auto [group, edgeIndex] : choices[person]) {
            if (flow.residualCapacity(person, edgeIndex) == 0) {
                assigned[person] = group;
                break;
            }
        }
    }

    cout << maximumAssigned << '\n';
    for (int person = 1; person <= people; ++person) {
        if (person > 1) {
            cout << ' ';
        }
        cout << assigned[person];
    }
    cout << '\n';
    return 0;
}
```

### Lưu chỉ số cạnh thuận thay vì tìm lại theo hai đầu

AddEdge trả vị trí của cạnh người->nhóm trong danh sách của người. Choices lưu vị trí đó cùng số nhóm. Các lần vector cấp phát lại không đổi chỉ số vị trí của những phần tử đã có, nên mã không giữ một con trỏ hoặc tham chiếu cũ qua các lần push.

Khi thuật toán chạy, đồ thị đã được dựng xong, chỉ các số dư thay đổi. Mỗi cạnh giữa có dung lượng ban đầu 1, nên luồng cuối trên nó bằng 1-residual. Residual=0 nghĩa đã có một người đi theo lựa chọn đó.

Không dùng riêng việc cạnh tồn tại để in nhóm, vì một cạnh phù hợp có thể không được chọn. Không dùng dung lượng dư của cạnh nhóm->T bằng 0 để kết luận một người cụ thể đã vào đó; nó chỉ nói nhóm đã dùng hết chỗ.

### Không đọc cạnh ngược như một lựa chọn được phép

Choices chỉ giữ các cạnh thuận đã tạo từ dữ liệu phù hợp. Cạnh ngược người->S hoặc nhóm->người là dữ liệu kỹ thuật của mạng dư, không nằm trong danh sách lựa chọn của người để xuất kết quả.

Lượng trên một cạnh giữa có thể được tăng rồi giảm qua các đường dư. Kết quả cần lấy ở trạng thái **cuối**, không in cố định một cách phân ngay lần đầu có đường tăng qua người đó.

### Hai cạnh trong cặp phải cập nhật cùng nhau

Mỗi cạnh lưu reverseIndex trỏ đúng mục ngược. Giảm dư thuận mà quên tăng dư ngược sẽ mất khả năng sửa lựa chọn cũ. Tăng cả hai chiều thay vì một giảm,một tăng lại có thể tạo thêm dung lượng không có thật.

Lớp addEdge trong ví dụ dùng cho các đỉnh khác nhau, đúng với mạng nhiều lớp đã dựng. Một thư viện tổng quát muốn nhận tự nối phải xử lý riêng chỉ số hai cạnh cùng nằm trong một vector; không mở rộng hợp đồng của hàm này chỉ từ tên gọi chung addEdge.

### BFS chỉ là cách chọn đường dư

PreviousVertex đánh dấu đã phát hiện ngay khi đưa vào queue, nên đường parent không có chu trình và không quay lại source. PreviousEdge nhớ đúng mục cạnh đã dùng, kể cả một cạnh dư ngược.

BFS dừng khi đã có đường tới sink vì một lần tăng chỉ cần một đường. Vòng maxFlow vẫn tiếp tục BFS mới sau cập nhật tới khi không còn đường tăng, không dừng khi vừa tìm được một nhóm cho một người khó.
## 10. Chứng minh lời giải và chi phí triển khai

### Từng lần tăng giữ một luồng nguyên hợp lệ

Ban đầu mọi luồng bằng 0, thỏa dung lượng,bảo toàn và tính nguyên. BFS chỉ lấy các cạnh dư dương. Delta không vượt số dư của bất kỳ cạnh nào trên đường, nên các cập nhật không làm một cạnh gốc vượt cận dung lượng hoặc mang luồng âm.

Ở mỗi đỉnh trung gian, đường tăng đưa một lượng vào và cùng lượng đó ra theo ý nghĩa mạng dư. Thay đổi trên các cạnh ngược tương ứng hủy luồng cũ nhưng vẫn giữ bảo toàn. Delta là số nguyên vì các số dư nguyên, nên trạng thái sau tăng vẫn nguyên.

Giá trị luồng tăng delta>0. Trong mạng bài này delta=1, và tổng không vượt dung lượng đi ra S là P. Thuật toán vì thế có hữu hạn lần tăng.

### Khi dừng, không còn cách phân nhiều hơn

Nếu BFS không tới T, tập các đỉnh tới được từ S cho một lát cắt có dung lượng bằng luồng hiện tại, như phần 7. Không có luồng nào vượt được cận đó.

Hai chiều mô hình hóa ở phần 4 cho rằng mọi cách phân có một luồng cùng giá trị và mọi luồng nguyên được đọc thành một cách phân cùng giá trị. Vậy nếu tồn tại cách phân nhiều hơn kết quả, nó tạo luồng lớn hơn, mâu thuẫn tối ưu. Kết quả F là số người được phân lớn nhất.

### Dãy assigned đạt đúng F

Mỗi cạnh giữa có dung lượng ban đầu 1, luồng cuối chỉ là 0 hoặc 1. Bảo toàn tại người và dung lượng S->người bằng 1 bảo đảm không người nào có hai cạnh giữa cùng mang 1.

Vòng khôi phục chỉ xét các cặp được phép và gán đúng cạnh có luồng 1. Tổng số người được gán bằng tổng luồng ra khỏi nguồn là F. Tổng người mỗi nhóm bằng lượng tới nhóm và không vượt cạnh cuối có dung lượng b[j].

Do đó không chỉ số đếm mà cả cách phân được in đều đáp ứng bài gốc. Một giá trị F đúng nhưng dãy assigned vi phạm chỗ hoặc thiếu người vẫn là đầu ra sai.

### Độ phức tạp theo mạng cụ thể

Đặt:

\[
V=P+G+2,\qquad E=P+A+G,
\]

với E là số cạnh gốc đã dựng. Lưu hai cạnh cho mỗi cạnh gốc chỉ làm số mục mạng dư bằng 2E.

Một BFS và truy vết đường tăng tốn O(V+E). Có tối đa P lần tăng thành công và một lần không tìm được đường sau cùng, nên với mô hình này có cận:

\[
O\bigl((P+1)(P+G+A)\bigr).
\]

Dựng mạng và khôi phục cũng trong O(P+G+A). Bộ nhớ:

\[
O(P+G+A).
\]

Với P,G<=1000,A<=20000, đây là một phạm vi có lượng dữ liệu và số lần tăng được kiểm soát. Cận không chuyển thành một số giây cố định trên mọi hệ thống chấm; cần đối chiếu giới hạn thực tế nếu dùng phương án này trong một đề cụ thể.

Edmonds–Karp có cận tổng quát O(VE^2). Cận theo P ở đây tận dụng tính nguyên và tổng dung lượng nguồn bằng P. Nếu thay các cạnh nguồn bằng những dung lượng rất lớn, không được giữ số lần tăng tối đa P trong phần phân tích mới.

### Kiểu số theo dung lượng và tổng luồng

Dung lượng nhóm không vượt P, số dư trên một cặp cạnh không vượt dung lượng ban đầu của cạnh gốc đó, và tổng luồng không vượt P. Int đủ theo đề cho các lượng đang tính.

Chỉ số đỉnh,cạnh cũng vừa int trong giới hạn. Nếu chuyển sang phân hàng với dung lượng cỡ 10^12 hoặc tổng nhiều nguồn cung rất lớn, cần thay kiểu của dung lượng,số dư,delta và tổng luồng cùng nhau. Đổi riêng biến kết quả sang long long không sửa được số dư đã tràn ở lớp mạng.

## 11. Kiểm tra khả năng phân đủ và lý do thiếu chỗ

Nếu mục tiêu là phân mọi người, điều kiện đúng sau khi tính luồng là:

\[
F=P.
\]

Không cần nhóm nào cũng đầy. Có thể tổng số chỗ lớn hơn số người và vẫn phân đủ, còn một số chỗ để trống.

Một số kiểm tra cần có về mặt trực giác:

- Tổng chỗ ít hơn P thì chắc chắn không thể phân đủ.
- Một người không có nhóm phù hợp có chỗ thì không thể phân người đó.
- Với bất kỳ tập người U, tổng số chỗ ở những nhóm có thể nhận người trong U phải đủ để chứa U nếu muốn phân mọi người.

Những dấu hiệu này giúp hiểu dữ liệu nhưng không thay thuật toán bằng chỉ một phép kiểm tra tổng chỗ.

### Tổng số chỗ đủ chưa bảo đảm phân đủ

Có ba người, hai nhóm với sức chứa 1 và 2:

```text
nguoi 1: chi nhom 1
nguoi 2: chi nhom 1
nguoi 3: chi nhom 2
```

Tổng chỗ bằng 3 nhưng hai người 1,2 tranh một chỗ duy nhất. Tối đa chỉ nhận 2 người. Nhóm 2 còn chỗ không giúp người 1 hoặc 2 vì họ không có cạnh phù hợp tới đó.

Một nhóm người có thể cùng bị kẹt ở một tập nhóm nhỏ ngay cả khi mỗi người riêng lẻ đều có lựa chọn. Dung lượng phải đi cùng cấu trúc những cặp được phép.

### Lát cắt là một chứng nhận thất bại

Sau khi max flow dừng với F<P, duyệt từ S trên mạng dư dương. Tập tới được tạo một lát cắt có dung lượng F<P. Mọi cách phân đủ sẽ cần P đơn vị vượt lát cắt ấy, vượt cận nên không thể.

Trong cách biểu diễn trực giác của mạng phân người, có thể nhìn các người chưa được nhận và những người có thể bị đổi chỗ theo chuỗi cạnh dư. Những nhóm liên quan đã hết chỗ; việc đưa thêm người vào đòi chuyển một người khác ra một vùng mà cũng không còn đường tăng phù hợp.

Nếu đề yêu cầu xuất nhóm ràng buộc gây thất bại, cần đọc và biến tập dư thành đúng dạng chứng nhận của đề. Một tập đỉnh mạng có cả nguồn,người,nhóm không tự là một dòng kết quả người dùng có thể hiểu ngay.

Bài chính chỉ yêu cầu số lượng và cách phân, nên mã không xuất lát cắt. Chứng minh lát cắt dùng để xác nhận tính tối ưu, không thêm một định dạng ngoài đề.

## 12. Biến thể vẫn dùng được ý tưởng phân lớp

### Ghép cặp hai phía

Nếu mọi nhóm có b[j]=1, mỗi bên dùng tối đa một lần. Mạng trở thành mô hình ghép cặp hai phía tối đa:

```text
S -> ben trai -> ben phai -> T
```

Các cạnh ở cả hai đầu đều dung lượng 1. Một đơn vị luồng chọn một cặp phù hợp. Có thể dùng những thuật toán ghép cặp chuyên biệt để khai thác cấu trúc và giới hạn, nhưng phép mô hình hóa qua luồng vẫn đúng.

Không dùng cùng mô hình để ghép cặp trên một đồ thị bất kỳ chưa được chia hai phía: nếu tạo hai bản sao của mọi đỉnh mà không giữ ràng buộc dùng chung bản gốc, một đỉnh có thể bị dùng ở cả hai vai trò. Cần xác định đúng đối tượng hai phía của bài.

### Mỗi người được nhận nhiều suất khác nhau

Nếu người i có thể nhận tối đa a[i] suất và nhóm j nhận tối đa b[j] lượt, có thể đặt S->i dung lượng a[i]. Nếu mỗi người không được nhận cùng một nhóm nhiều lần, cạnh i->j tiếp tục dung lượng 1.

Nếu được nhận nhiều đơn vị cùng nhóm, dung lượng cạnh giữa có thể tăng theo giới hạn cặp đó. Luồng nguyên lúc này có nghĩa mỗi đơn vị là một suất, không còn “một người được nhận hay chưa”.

Giá trị max flow đếm tổng suất, không tự đếm số người có ít nhất một suất. Hai mục tiêu có thể cho những nghiệm khác nhau. Chỉ thay dung lượng nguồn mà giữ cách diễn giải F là số người sẽ sai.

### Nhóm thuộc các loại có hạn ngạch tổng

Mỗi nhóm thuộc đúng một loại category[j]. Ngoài b[j], loại h có giới hạn tổng B[h]. Dùng mạng:

```text
S -> nguoi -> nhom -> loai -> T
```

- Nguồn->người: 1.
- Người->nhóm: 1 nếu phù hợp.
- Nhóm j->loại của j: b[j].
- Loại h->T: B[h].

Một người đi qua đúng nhóm đã chọn và loại chứa nhóm đó, nên dung lượng kiểm soát cả giới hạn nhóm lẫn tổng loại. Không giữ thêm cạnh nhóm->T làm lối tắt nếu nó cho phép bỏ qua hạn ngạch loại.

Các tầng hạn ngạch lồng nhau có thể được biểu diễn bằng một cấu trúc phân cấp, khi mỗi lựa chọn có một đường qua những vùng chứa nó. Với các tập hạn ngạch chồng lấn tùy ý, phải kiểm tra mô hình có còn giữ danh tính lựa chọn qua mọi ràng buộc hay không.

Không nối mỗi nhóm tới nhiều loại rồi cho luồng tùy chọn một loại nếu đề yêu cầu người đó phải được tính đồng thời vào tất cả các loại liên quan. Luồng thông thường chia lượng theo các cạnh, không tự nhân một đơn vị thành nhiều bản để chịu nhiều hạn ngạch chồng nhau.

### Giới hạn lượng qua một đỉnh

Nếu một đỉnh trung gian có sức chứa tổng, có thể tách nó thành v_in và v_out, nối v_in->v_out bằng dung lượng giới hạn. Các cạnh đi vào tới v_in, các cạnh đi ra bắt đầu từ v_out.

Mọi đơn vị đi xuyên đỉnh bắt buộc qua cạnh nội bộ đó. Không để một cạnh bỏ qua cặp in,out làm vô hiệu giới hạn.

Trong bài chính, nhóm đã có một cạnh duy nhất đi ra T, nên dung lượng trên cạnh đó đủ giới hạn tổng qua nhóm, không cần tách thêm. Tách đỉnh là công cụ khi cấu trúc đường vào,ra phức tạp hơn, không phải thao tác bắt buộc ở mọi nút.

## 13. Những yêu cầu cần mô hình bổ sung

### Có giới hạn tối thiểu cho từng nhóm

Một nhóm phải nhận từ l[j] tới b[j] người không được biểu diễn chỉ bằng cạnh cuối dung lượng b[j]. Max flow có thể tìm nghiệm phân nhiều người nhưng để nhóm bắt buộc trống.

Ví dụ một người chỉ phù hợp nhóm 2, trong khi nhóm 1 bắt buộc có một người. Mạng chỉ có cận trên có thể trả F=1=P nhưng vẫn vi phạm yêu cầu tối thiểu của nhóm 1.

Có thể cần mạng luồng với cận dưới, chuyển thành bài bảo toàn có nhu cầu tại các đỉnh và thêm nguồn,đích phụ để kiểm tra khả thi. Một cơ chế như vậy phải áp dụng đồng thời mọi cận dưới, không chỉ lấy tổng số chỗ tối thiểu rồi so với P.

Bài chính không có cận dưới. Điều kiện F=P chỉ trả lời có thể phân mỗi người một nhóm với các cận trên đã cho; nó không chứng minh mọi yêu cầu tối thiểu chưa được dựng trong mạng.

### Bắt buộc hai người cùng nhóm hoặc khác nhóm

Những ràng buộc giữa các lựa chọn không tự xuất hiện từ một cạnh nguồn cho mỗi người và một cạnh chỗ cho mỗi nhóm. Mạng cơ bản có thể đưa hai người xung đột vào cùng nhóm nếu họ đều phù hợp và còn chỗ.

Một số bài có cấu trúc đặc biệt cho phép biến đổi thêm. Một số bài khác có bản chất khác, chẳng hạn tô màu đồ thị hoặc những điều kiện logic. Không khẳng định mọi bài “chia nhóm” đều được giải bằng cùng mạng S-người-nhóm-T.

Nếu chỉ cần chia hai nhóm sao cho hai đầu mỗi cạnh xung đột khác nhóm và không có thêm hạn ngạch, có thể đó là kiểm tra đồ thị hai phía bằng BFS hoặc DFS. Không cần dựng max flow chỉ vì có hai nhóm trong mô tả.

### Tác vụ nguyên khối có kích thước khác nhau

Giả sử tác vụ i cần d[i] đơn vị tài nguyên, phải thực hiện hoàn toàn trên một máy. Đặt S->i dung lượng d[i] và i->máy có dung lượng lớn có thể cho một phần tác vụ tới máy A, phần còn lại tới máy B.

Dòng nguyên chỉ bảo đảm từng **đơn vị** là nguyên, không buộc toàn bộ d[i] đơn vị đi cùng một nhánh. Vì thế tính nguyên của max flow không tự giải yêu cầu chọn nguyên khối với kích thước khác nhau.

Cần chọn đúng đơn vị hoặc một mô hình khác phù hợp. Phép tách thành đơn vị nhỏ chỉ tương đương nếu bài thực sự cho chia tài nguyên theo cách đó.

### Tối ưu thêm chi phí hoặc tính công bằng

Max flow phân biệt hai nghiệm bằng tổng lượng. Nếu cần trong các nghiệm nhận nhiều nhất người, chọn tổng chi phí nhỏ nhất, cần tối ưu từ điển hai tiêu chí bằng một phương pháp tương ứng, thường là max flow có chi phí theo mô hình phù hợp.

Nếu muốn nhỏ nhất hóa số người của nhóm đông nhất, có thể cân nhắc một ngưỡng sức chứa và kiểm tra khả thi nhiều lần khi có tính đơn điệu, nhưng phải phân tích điều kiện và chi phí của toàn bộ các lần chạy.

Không cộng “điểm ưu tiên” vào dung lượng để giả làm chi phí. Dung lượng thay đổi tập nghiệm và lượng tối đa được phép đi, không đóng vai trò trọng số thưởng của một lựa chọn.
## 14. Quy trình mô hình hóa một đề mới

Trước khi cài thuật toán, có thể viết một bảng ngắn cho từng lớp và cạnh:

1. **Đối tượng được chọn:** một người, một suất, một cặp hay một đơn vị hàng?
2. **Một đơn vị luồng:** nó tương ứng chính xác một hành động nào của bài?
3. **Đường hợp lệ:** một đường nguồn–đích đi qua những bước quyết định nào?
4. **Dung lượng:** cạnh này giới hạn từng đối tượng, từng cặp hay tổng của một nhóm?
5. **Tính nguyên:** nghiệm nguyên có còn cho phép chia một đối tượng vốn không được chia không?
6. **Điều kiện thành công:** cần luồng lớn nhất, luồng bằng một giá trị yêu cầu hay một bài khả thi có cận dưới?
7. **Khôi phục:** đọc những cạnh thuận nào để lấy lựa chọn thực?
8. **Kích thước:** sau dựng mạng có bao nhiêu đỉnh,cạnh và tổng lượng có thể lớn tới đâu?

Sau đó chứng minh hai chiều giữa một nghiệm bài gốc và một luồng nguyên. Nếu một đường mạng có thể thực hiện một lựa chọn bị cấm trong đề, mô hình đang thừa cạnh hoặc thiếu trạng thái. Nếu một nghiệm gốc không đưa được qua mạng, mô hình đang thiếu lựa chọn hoặc đặt dung lượng quá chặt.

### Đặt một giới hạn đủ lớn có cơ sở

Trong mạng chính, các dung lượng đều có ý nghĩa cụ thể nên không cần INF. Ở một mô hình khác, nếu dùng cạnh “không giới hạn”, một giá trị bằng tổng lượng tối đa có thể gửi thường đã là cận đủ cho cạnh đó, khi đã chứng minh giới hạn toàn mạng.

Không chọn một hằng số quá nhỏ rồi làm nghẽn giả. Cũng không mặc định lấy số nguyên lớn nhất rồi cộng nhiều dung lượng ở cùng kiểu mà không xét tràn. Dung lượng lớn cần vừa đủ về ý nghĩa và an toàn theo các phép tính của thuật toán.

### Đừng dùng kết quả một mạng cũ cho một mô hình đã đổi

Sau max flow, các số dư không còn bằng dung lượng đầu vào. Nếu muốn chạy kiểm tra độc lập cho một ngưỡng sức chứa khác, phải khởi tạo lại hoặc có một cách cập nhật luồng khả thi được phân tích rõ.

Đặc biệt, giảm dung lượng một cạnh có thể khiến luồng cũ vượt cận mới. Chỉ sửa residual rồi tiếp tục BFS không tự sửa mọi điều kiện bảo toàn và dung lượng.

Các bài thử nhiều ngưỡng cần tính cả chi phí dựng hoặc đặt lại mạng qua mỗi lần thử. Không chỉ nhân số lần gọi một tên hàm mà bỏ qua trạng thái bên trong đã bị biến đổi.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Không giới hạn S->người bằng 1 | Một người có thể nhận nhiều nhóm | Dung lượng nguồn phản ánh đúng giới hạn mỗi người |
| Chỉ giới hạn từng cạnh người->nhóm | Một nhóm có thể nhận quá nhiều người từ nhiều cạnh | Có cạnh tổng nhóm->T theo số chỗ |
| Dùng chung id mạng cho người và nhóm cùng số | Trộn các vai trò và có thể tạo đường ngoài mô hình | Tách các miền số hiệu |
| Tạo cạnh cho cặp không phù hợp | Thuật toán có quyền dùng một lựa chọn bị cấm | Chỉ dựng các cặp được phép |
| Coi dung lượng là yêu cầu nhận đủ | Nhóm có thể vẫn còn chỗ trống | Cận trên khác cận dưới, dùng mô hình đúng yêu cầu |
| Chỉ kiểm tra tổng chỗ đủ | Không xét những người cùng tranh một nhóm hạn chế | Dùng cấu trúc phù hợp qua max flow |
| Chốt cách phân ngay ở đường tăng đầu | Không cho sửa một lựa chọn cũ | Khôi phục từ luồng cuối cùng |
| Bỏ cạnh dư ngược | Có thể dừng ở nghiệm tham lam chưa tối ưu | Lưu và cập nhật cặp cạnh dư |
| Quên tăng dư ngược khi đẩy thuận | Mất khả năng hoàn tác | Giảm một hướng,tăng hướng ghép cặp cùng lượng |
| ReverseIndex trỏ sai cạnh | Sửa dung lượng của một lựa chọn khác | Tạo cặp và lưu vị trí chính xác khi addEdge |
| Coi cạnh dư nhóm->người là một cặp gốc hợp lệ mới | Xuất lựa chọn không thuộc dữ liệu | Chỉ đọc các cạnh thuận đã lưu trong choices |
| Residual=0 ở cạnh nhóm->T được dùng để gán một người | Nó chỉ cho biết tổng nhóm bão hòa | Đọc cạnh riêng người->nhóm |
| Đọc parent BFS như cách phân cuối | Parent chỉ mô tả một đường tăng tạm | Dùng luồng cuối trên các cạnh quyết định |
| Giá trị F đúng nhưng cách phân sai giới hạn | Đầu ra chưa phải một nghiệm bài gốc | Kiểm tra cả dãy lựa chọn và số lượng |
| Đổi một người thành nhiều đơn vị rồi vẫn đếm F là số người | Một người có thể đóng góp nhiều suất | Giữ đúng đơn vị và đại lượng tối ưu |
| Dùng tính nguyên để buộc cả tác vụ lớn đi cùng máy | Luồng nguyên vẫn có thể chia nhiều đơn vị cho nhiều nhánh | Xét yêu cầu nguyên khối riêng |
| Thêm nhiều tầng chồng lấn nhưng cho luồng chọn một tầng tùy ý | Không kiểm soát đồng thời mọi hạn ngạch | Chứng minh đường mạng giữ đủ ràng buộc của lựa chọn |
| Đưa điểm sở thích vào dung lượng | Thay giới hạn, không tối ưu chi phí | Chọn mô hình có đại lượng mục tiêu đúng |
| Áp cận tối đa P lần tăng cho mạng nguồn có dung lượng khác | Đánh giá thiếu thời gian | Phân tích giá trị tối đa và thuật toán của mạng mới |
| Dùng lại residual cũ sau sửa giới hạn tùy ý | Có thể giữ một luồng không hợp lệ | Xây lại hoặc cập nhật có chứng minh |

Khi mã trả kết quả ít hơn dự kiến, trước hết phân biệt mạng có thực sự cho phép nghiệm đó không với việc thuật toán chưa tìm hết. Nếu thiếu cạnh phù hợp, thuật toán không thể tự phục hồi mô hình. Nếu mô hình đúng nhưng thiếu cạnh dư, thuật toán có thể không sửa được quyết định trước đó.

Một bức hình có nguồn,đích và các mũi tên chưa đủ là chứng minh. Mỗi loại cạnh phải có một ý nghĩa và mọi ràng buộc của đề phải có chỗ được kiểm soát trong mạng hoặc trong điều kiện kiểm tra cuối.

## 16. Bộ ca tự kiểm thử

Các ca trong bảng độc lập và thuộc bài phân nhóm chỉ có cận trên.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Một người,một nhóm | Có cặp phù hợp và một chỗ | F=1, người vào đúng nhóm |
| Không có cặp phù hợp | A=0 dù các nhóm còn chỗ | F=0, mọi assigned=0 |
| Mọi nhóm sức chứa 0 | Có nhiều cặp phù hợp | F=0, không đi qua cạnh dư 0 |
| Người không có lựa chọn | Một số người không xuất hiện trong A | Người ấy chưa được phân, người khác vẫn có thể nhận |
| Cần đổi lựa chọn cũ | A vào 1 hoặc 2, B chỉ vào 1, mỗi nhóm một chỗ | F=2, cần đường tăng có cạnh dư ngược với thứ tự phù hợp |
| Tổng chỗ thiếu | Nhiều người cùng phù hợp mọi nhóm | F không vượt tổng chỗ |
| Tổng chỗ đủ nhưng tập phù hợp nghẽn | Hai người chỉ vào nhóm có một chỗ | Không kết luận phân đủ từ tổng chỗ |
| Một nhóm có nhiều chỗ | P người cùng phù hợp nhóm dung lượng P | F=P, không coi nhóm như chỉ một suất |
| Nhiều nhóm rộng hơn nhu cầu | Tổng chỗ lớn hơn P | F=P dù không nhóm nào bắt buộc đầy |
| Nhiều nghiệm tối ưu | Mọi người có nhiều nhóm phù hợp | Chấp nhận mọi cách phân hợp lệ đạt cùng F |
| Chuỗi đổi chỗ dài | Mỗi người có ít cặp tạo các lựa chọn nối tiếp | Mạng dư sửa được nhiều quyết định trong một lần tăng |
| Mạng lớn nhưng F nhỏ | Nhiều cạnh phù hợp, số chỗ nhỏ | Ít lần tăng, không nhầm số cạnh với số người nhận |

### Ca bắt buộc phải sửa cách phân theo thứ tự đầu vào

Dữ liệu vào:

```text
2 2 3
1 1
1 1
1 2
2 1
```

Kết quả:

```text
2
2 1
```

Nếu người 1 vào nhóm 1 ở lần tăng đầu, mạng dư phải cho phép chuyển người 1 sang nhóm 2 khi nhận người 2. Một cài đặt chỉ đi theo các cạnh gốc còn chỗ có thể dừng ở F=1.

Đây không chỉ là một ca so tổng chỗ: tổng 2 đã đủ, nhưng nghiệm tối ưu phụ thuộc khả năng hủy một lựa chọn trên cạnh giữa. Cần giữ cặp cạnh dư cho cả loại cạnh người->nhóm.

### Ca tổng chỗ đủ nhưng không phân đủ

Dữ liệu vào:

```text
3 2 3
1 2
1 1
2 1
3 2
```

Một kết quả hợp lệ:

```text
2
1 0 2
```

Có thể để người 1 chưa nhận và nhận người 2 vào nhóm 1 thay thế. Không thể nhận đồng thời cả hai người 1,2 vì họ không có cạnh sang nhóm 2.

Nếu mã trả 3, cần kiểm tra dung lượng nhóm hoặc đã thêm nhầm cặp phù hợp. Nếu mã trả 2 nhưng in người 1 và 2 cùng nhóm 1, giá trị luồng không đủ để xác nhận cách khôi phục.

### Ca nhóm có sức chứa lớn hơn 1

Dữ liệu vào:

```text
4 1 4
3
1 1
2 1
3 1
4 1
```

Giá trị tối ưu bằng 3. Bất kỳ ba trong bốn người đều có thể được nhận vào nhóm 1, người còn lại có assigned=0.

Mô hình ghép cặp một-một với cạnh nhóm->T dung lượng 1 sẽ trả sai F=1. Cần lấy đúng dung lượng nhóm từ dữ liệu, không giữ nguyên hằng số của một bài matching khác.

### Kiểm tra một đầu ra phân nhóm

Với mỗi dãy assigned được báo:

1. Có đúng P giá trị, mỗi giá trị thuộc đoạn 0 tới G.
2. Với assigned[i]=j khác 0, cặp (i,j) phải thuộc danh sách phù hợp.
3. Số người vào mỗi nhóm j không vượt b[j].
4. Số người có assigned khác 0 đúng bằng F được báo.
5. F bằng giá trị tối ưu tham chiếu khi kiểm tra tính tối ưu.

Các điều kiện đầu xác nhận tính hợp lệ. Một cách phân rỗng luôn hợp lệ với cận trên, nhưng không tối ưu nếu có thể nhận người. Không dừng ở kiểm tra “không vượt chỗ” mà bỏ bước so số lượng tốt nhất.

Không so dãy assigned với duy nhất một dãy mẫu. Thứ tự cạnh, lựa chọn đường tăng và các nghiệm đồng tối ưu có thể làm một người được nhận thay một người khác mà tổng F vẫn đúng.

### Vét cạn lựa chọn trên dữ liệu nhỏ

Với P nhỏ, chẳng hạn P<=8,G<=4, có thể quay lui theo từng người:

- Chọn chưa phân người đó.
- Hoặc chọn một nhóm phù hợp còn chỗ, tăng bộ đếm nhóm tạm thời rồi quay lui.
- Sau khi đã quyết định cho mọi người, lấy số người được nhận lớn nhất.

Mỗi người có tối đa G+1 lựa chọn nên cách này chỉ phù hợp kích thước nhỏ. Nó dùng trực tiếp các cách phân và giới hạn chỗ, không dùng mạng dư hoặc thuật toán luồng đang cần đối chiếu.

Tạo dữ liệu có b[j]=0, người không có lựa chọn, nhiều người cùng một lựa chọn và các cặp đầy đủ. Với mỗi trường hợp, so F cùng tính hợp lệ của dãy được khôi phục. Không chỉ so trạng thái có phân đủ hay không: hai mã cùng trả không thể phân đủ nhưng một mã có thể vẫn phân ít hơn giá trị tối đa.

### Kiểm tra những cận dễ biết

Luôn có:

\[
0\le F\le\min\left(P,\sum_j b[j]\right).
\]

Nếu mọi người đều được phép vào mọi nhóm, cận trên này đạt được. Dữ liệu đầy đủ cặp phù hợp vì vậy có giá trị tham chiếu đơn giản, trong phạm vi số cặp của ca kiểm thử.

Nếu không có cặp phù hợp hoặc mọi nhóm đều 0 chỗ, F=0. Nếu mỗi người có một nhóm phù hợp riêng và nhóm đó có ít nhất một chỗ, có thể phân đủ P người.

Những cận này không đủ xác nhận mọi trường hợp. Dữ liệu nghẽn ở một tập nhóm nhỏ có thể có tổng chỗ rất lớn nhưng F vẫn nhỏ.

### Kiểm tra mạng dư và bảo toàn trên ca nhỏ

Đối với từng cặp cạnh mà addEdge đã tạo:

- ReverseIndex của mỗi cạnh trỏ về đúng cạnh ghép cặp.
- Hai số dư không âm.
- Tổng hai số dư giữ bằng dung lượng gốc của cặp đó.

Nếu lưu thêm dung lượng ban đầu, có thể lấy f=c-residual ở mỗi cạnh thuận và kiểm tra tại mọi người,nhóm rằng tổng vào bằng tổng ra. Tổng luồng nguồn và đích phải bằng nhau và bằng số người được phân sau khôi phục.

Sau thuật toán, duyệt lại từ S trên các cạnh dư dương không được tới T. Nếu còn đường, quá trình chưa đạt max flow. Tập tới được cũng cho một lát cắt để đối chiếu tổng dung lượng bằng giá trị luồng, dùng các cạnh **gốc** vượt lát cắt để tính cận.

Không cộng dung lượng dư ngược vào tổng dung lượng lát cắt gốc. Cạnh dư là dữ liệu mô tả khả năng sửa nghiệm, không phải toàn bộ các giới hạn đầu vào mới.

### Những quan hệ biến đổi dữ liệu

Trong đúng bài chỉ có cận trên:

- Đổi thứ tự các cặp phù hợp không đổi giá trị tối ưu, dù có thể đổi assigned.
- Thêm một cặp phù hợp không làm F giảm.
- Tăng số chỗ của một nhóm không làm F giảm.
- Xóa một cặp phù hợp không làm F tăng.
- Thêm một người không có cặp phù hợp giữ nguyên F của số người cũ và người mới chưa được phân.
- Thêm một nhóm không có chỗ không làm giá trị tối ưu tăng.
- Hoán vị nhãn người hoặc nhóm giữ F, còn cách phân phải được ánh xạ tương ứng.

Không nhân tất cả dung lượng với c rồi khẳng định số người được nhận nhân c khi các đối tượng vẫn là từng người không chia nhỏ. Đổi dung lượng nguồn từ 1 sang c thay đổi ý nghĩa “mỗi người tối đa một nhóm”. Chỉ áp một phép biến đổi sau khi kiểm tra nó giữ đúng mô hình của bài.

### Kiểm tra giới hạn và các biến thể

Một mạng nhiều cặp phù hợp nhưng tổng chỗ ít kiểm tra lượng đọc dữ liệu và số lần tăng nhỏ. Một mạng có thể nhận gần P người kiểm tra nhiều lượt BFS. Các chuỗi đổi chỗ dài kiểm tra parentEdge và cập nhật cạnh dư ngược ở nhiều vị trí.

Nếu viết một bản cho hạn ngạch theo loại nhóm, cần ca mà mọi nhóm riêng lẻ còn chỗ nhưng tổng loại đã đầy. Nếu viết cận dưới, cần ca F=P ở mạng chỉ cận trên nhưng vẫn không thỏa tối thiểu. Nếu chuyển sang phân tác vụ nguyên khối, cần ca mà luồng chia đơn vị thành nhiều máy để nhận diện mô hình không tương đương.

Những ca biến thể không thuộc hợp đồng của mã chính. Chúng dùng để kiểm tra việc chọn mô hình cho một đề mới, không để yêu cầu cùng mạng hiện tại hỗ trợ những ràng buộc chưa được dựng.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Một đơn vị luồng trong mạng chính nghĩa là gì?

Một người được nhận vào một nhóm phù hợp. Cạnh nguồn dung lượng 1 ngăn người đó xuất hiện trong nhiều nhóm, còn cạnh cuối của nhóm giới hạn tổng số người nhận.

### Câu 2. Vì sao chỉ có cạnh người->nhóm dung lượng 1 chưa đủ?

Nhiều người khác nhau có thể cùng đưa một đơn vị tới nhóm. Cần cạnh nhóm->T dung lượng b[j] để giới hạn tổng, không chỉ từng cặp riêng.

### Câu 3. Muốn phân mọi người thì kiểm tra điều gì?

Giá trị max flow phải bằng P, với mô hình mọi người dùng tối đa một đơn vị và chỉ có các cận trên đã dựng. Không cần mọi nhóm đầy. Nếu có cận dưới chưa được mô hình hóa, điều kiện này chưa xác nhận toàn bộ bài.

### Câu 4. Tổng số chỗ ít nhất P đã đủ chưa?

Chưa. Một tập người có thể chỉ phù hợp với các nhóm quá ít chỗ, trong khi chỗ thừa ở những nhóm họ không được vào. Cần xét cả các cặp phù hợp.

### Câu 5. Cạnh dư ngược có cho phép phân một người vào cặp bị cấm không?

Không. Nó cho phép hủy bớt lượng trên một cạnh gốc đã dùng. Toàn đường tăng sửa một cách phân cũ thành cách phân mới, vẫn chỉ dùng các cặp gốc phù hợp khi đọc nghiệm cuối.

### Câu 6. Tại sao luồng nguyên quan trọng?

Một người không được chia thành các phần cho nhiều nhóm. Dung lượng nguyên và thuật toán tăng nguyên cho một nghiệm tối ưu nguyên; tại đỉnh người có tổng tối đa 1 nên nó chọn đúng một nhóm hoặc không chọn.

### Câu 7. Luồng nguyên có buộc một tác vụ d[i] đơn vị đi cùng một máy không?

Không. Nó có thể gửi những số nguyên nhỏ hơn d[i] sang các máy khác nhau. Tính nguyên của đơn vị luồng khác tính nguyên khối của toàn bộ một đối tượng lớn.

### Câu 8. Vì sao đọc cách phân sau khi thuật toán kết thúc?

Một cạnh có thể nhận luồng rồi bị hủy qua cạnh dư ngược khi sửa những lựa chọn sau. Cách phân cuối được xác định bởi luồng cuối trên các cạnh người->nhóm, không phải lần tăng đầu tiên.

### Câu 9. Dung lượng nhóm bằng b có bắt buộc nhận đúng b người không?

Không. Nó chỉ là cận trên. Muốn nhận tối thiểu hoặc chính xác một số lượng phải có mô hình hoặc điều kiện tương ứng, không suy ra từ cạnh cận trên đơn lẻ.

### Câu 10. Max flow có tối ưu sở thích giữa các cách phân cùng số người không?

Không trong mạng không có chi phí này. Nếu cần ưu tiên hoặc chi phí, phải thêm đúng đại lượng mục tiêu và dùng phương pháp phù hợp, thay vì đổi sở thích thành dung lượng tùy ý.

### Câu 11. Vì sao cận số lần tăng không vượt P?

Dung lượng đi ra nguồn tổng bằng P, mọi lần tăng làm giá trị tăng một số nguyên dương, và trong mạng này đường nguồn bắt đầu bằng cạnh dư đơn vị nên mỗi lần tăng 1. Cận đó dựa vào cấu trúc bài, không phải mọi mạng bất kỳ đều có cùng số lần tăng.

### Câu 12. Làm gì để biết mô hình không bỏ sót hoặc thêm nghiệm giả?

Chứng minh mỗi cách phân hợp lệ tạo một luồng nguyên cùng giá trị và mỗi luồng nguyên tạo một cách phân hợp lệ cùng giá trị. Đồng thời chỉ rõ mỗi ràng buộc của đề được kiểm soát ở đâu trong mạng hoặc bước kiểm tra kết quả.

Mô hình luồng cho bài phân bổ bắt đầu từ ý nghĩa của một đơn vị và giới hạn của từng lớp. Nguồn quản lý lượng chọn ở từng đối tượng, cạnh giữa biểu diễn lựa chọn được phép, còn các cạnh tổng kiểm soát sức chứa. Khi hai chiều tương đương đã được chứng minh, mạng dư cho phép sửa những quyết định cũ và max flow trả số lượng tối ưu cùng một cách phân cụ thể để kiểm tra.