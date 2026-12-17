# Tìm đường kính, tâm và khoảng cách trên cây

Trên một cây, giữa hai đỉnh có duy nhất một đường đơn. Nhờ tính chất này, có thể tìm đường dài nhất theo khoảng cách, xác định vị trí nằm giữa cây và tính khoảng cách xa nhất của từng đỉnh chỉ bằng một số ít lượt duyệt.

Ba khái niệm cần phân biệt:

- **Đường kính:** khoảng cách lớn nhất giữa hai đỉnh bất kỳ.
- **Độ xa nhất của một đỉnh:** khoảng cách lớn nhất từ đỉnh đó tới mọi đỉnh còn lại.
- **Tâm:** đỉnh có độ xa nhất nhỏ nhất.

Với cây không trọng số, tìm một đỉnh xa nhất A từ một nguồn tùy ý, rồi tìm một đỉnh xa nhất B từ A. Đường A-B là một đường kính. Duyệt thêm từ B cho hai mảng khoảng cách đủ tính độ xa nhất của mọi đỉnh:

\[
\operatorname{ecc}[u]
=\max\bigl(\operatorname{dist}(u,A),
           \operatorname{dist}(u,B)\bigr).
\]

Bài học giải thích vì sao hai đầu đường kính đại diện được cho những khoảng cách xa nhất, cách khôi phục đường kính và lấy tâm từ các đỉnh giữa. Phần cài đặt dùng BFS lặp, đáp ứng cây tới 200000 đỉnh mà không phụ thuộc độ sâu đệ quy.

## 1. Xác định đúng loại cây và đơn vị khoảng cách

Phần chính xét cây vô hướng đơn, liên thông, không trọng số, gồm n>=1 đỉnh và n-1 cạnh. Mỗi cạnh có độ dài 1. Khoảng cách d(u,v) là số cạnh trên đường duy nhất từ u tới v.

Các tính chất cơ bản:

\[
d(u,v)=d(v,u),\qquad d(u,u)=0.
\]

Đường gồm k đỉnh có k-1 cạnh. Khi nói đường kính dài 5, đó là 5 cạnh và đường được in chứa 6 đỉnh.

Tính duy nhất của đường là phần quan trọng. Một phép duyệt bất kỳ theo cạnh cây có thể cộng độ dài dọc đường đó; không có hai đường cạnh tranh mà phải chọn rẻ hơn. Với cây không trọng số, BFS là cách trực tiếp và dễ kiểm tra.

### Cây phải thật sự liên thông và không có chu trình

Chỉ có n-1 dòng cạnh chưa tự chứng minh đầu vào là cây nếu thiếu bảo đảm liên thông. Có thể có một vùng chu trình và một vùng tách rời.

Mã hoàn chỉnh dựa vào bảo đảm đầu vào là cây. Trên đồ thị có chu trình, hai lượt tìm xa nhất không có cùng bảo đảm cho đường kính. Trên rừng nhiều thành phần, một nguồn chỉ tới được cây chứa nó; phải xác định riêng bài hỏi đường kính từng cây hay một đại lượng nào khác.

Không coi giá trị -1 của BFS ở một vùng chưa tới được là một khoảng cách thật để lấy max hoặc tính tâm.

## 2. Đường kính, độ xa nhất, bán kính và tâm

### Đường kính

Đặt:

\[
D=\max_{u,v\in V}d(u,v).
\]

Một cặp A,B đạt d(A,B)=D được gọi là hai đầu của một đường kính. Có thể có nhiều cặp đạt cùng D; bài chỉ yêu cầu một đường thì được chọn bất kỳ cặp nào đúng.

Trên cây ít nhất hai đỉnh với độ dài cạnh 1, hai đầu đường kính là lá. Nếu một đầu còn cạnh đi tiếp không nằm trên đường hiện tại, có thể kéo dài đường thêm một cạnh, trái tính lớn nhất.

Điều này không có nghĩa cứ chọn hai lá bất kỳ là được đường kính. Một cây có thể có lá gần nhau và lá ở nhánh rất xa.

### Độ xa nhất của u

Đặt:

\[
\operatorname{ecc}[u]=\max_{v\in V}d(u,v).
\]

Đây là một số cho từng u. Không phải khoảng cách tới gốc đã chọn tùy ý. Một đỉnh ở gần gốc có thể vẫn cách rất xa một nhánh khác.

Từ định nghĩa:

\[
D=\max_u\operatorname{ecc}[u].
\]

### Bán kính và tâm theo đỉnh

Bán kính:

\[
R=\min_u\operatorname{ecc}[u].
\]

Các đỉnh đạt giá trị nhỏ nhất này là tâm. Chọn một tâm làm nơi xuất phát giúp nhỏ nhất hóa khoảng cách xa nhất cần đi tới một đỉnh khác.

Trong cây không trọng số, tâm là một hoặc hai đỉnh giữa trên một đường kính. Nếu D chẵn, có một tâm; nếu D lẻ, có hai tâm kề nhau. Bán kính là:

\[
R=\left\lceil\frac D2\right\rceil.
\]

Trong C++ với D nguyên không âm, có thể tính bằng `(D + 1) / 2`.

### Cây một đỉnh

Khi n=1, đường rỗng từ đỉnh duy nhất tới chính nó có độ dài 0. Khi đó D=0, ecc[1]=0, R=0 và tâm là đỉnh 1. Có thể chọn A=B=1 và đường kính chứa một đỉnh.

Không buộc hai đầu đường kính phải khác nhau rồi loại trường hợp này khỏi một mã vốn nhận n>=1.

## 3. Hai lượt tìm xa nhất để tìm đường kính

Quy trình trên cây không trọng số:

1. Chọn một đỉnh bất kỳ s, chẳng hạn 1. BFS từ s để tìm một đỉnh xa nhất A.
2. BFS từ A, lấy một đỉnh xa nhất B và khoảng cách D=distA[B].
3. Lưu parent của lượt BFS từ A để khôi phục đường A-B nếu cần.

Một BFS tính khoảng cách tới mọi đỉnh trong O(n). Tìm xa nhất chỉ cần giữ đỉnh có dist lớn nhất hoặc quét mảng sau khi duyệt.

Nếu nhiều đỉnh cùng xa nhất, có thể chọn bất kỳ một đỉnh. Không cần phá hòa theo số hiệu để chiều dài đường kính đúng.

### Không phải chọn đỉnh số hiệu lớn nhất

“Xa nhất” được so bằng khoảng cách từ nguồn của **lượt hiện tại**, không bằng số hiệu, bậc hoặc thứ tự nhập.

Dùng BFS, đỉnh được lấy cuối cùng có một độ sâu lớn nhất, nhưng cách dễ giữ ý nghĩa rõ ràng là so dist[u] với dist[farthest]. Không lấy phần tử cuối của một DFS tùy ý rồi coi đó là xa nhất: thứ tự DFS không sắp theo khoảng cách.

### Gốc tùy ý không phải tâm hay đầu đường kính

Lượt đầu chỉ dùng s làm điểm bắt đầu để tìm một đầu đường kính. S có thể ở giữa cây, ở lá hoặc ở một nhánh ngắn.

Không cần tìm tâm trước để chọn nguồn. Ngược lại, tâm sẽ được xác định sau khi đã có đường kính.

## 4. Vì sao một đỉnh xa nhất từ s là đầu đường kính?

Đây là một tính chất của khoảng cách trên cây, không phải của mọi đồ thị liên thông. Có thể chứng minh bằng cách nhìn các nhánh gắn vào một đường kính cố định.

Chọn một đường kính P-Q bất kỳ, dài D. Với một đỉnh x, có một điểm gắn c[x] trên đường P-Q: đường từ x tới P và tới Q gặp đường kính tại cùng nhánh nối vào đó. Nếu x đã ở trên đường kính thì c[x]=x.

Đặt:

\[
t_x=d(P,c[x]),\qquad h_x=d(x,c[x]).
\]

Khi ấy:

\[
d(x,P)=h_x+t_x,
\qquad d(x,Q)=h_x+D-t_x.
\]

Vì D là khoảng cách lớn nhất toàn cây, hai giá trị không vượt D. Suy ra:

\[
h_x\le t_x,
\qquad h_x\le D-t_x.
\]

Một nhánh quá dài so với hai đầu sẽ tạo đường dài hơn D; hai bất đẳng thức mô tả chính điều không thể đó.

### So một đỉnh bất kỳ với hai đầu đường kính

Cho nguồn s với t_s,h_s. Với đỉnh x có t_x>=t_s, đi từ s qua các điểm gắn trên đường kính cho:

\[
d(s,x)\le h_s+(t_x-t_s)+h_x
\le h_s+D-t_s=d(s,Q).
\]

Nếu t_x<=t_s, tương tự:

\[
d(s,x)\le h_s+(t_s-t_x)+h_x
\le h_s+t_s=d(s,P).
\]

Dấu đầu là <= vì khi s,x cùng một nhánh, đường ngắn nhất có thể gặp nhau trước khi lên tới đường kính; đi qua điểm gắn có thể đi thừa.

Do đó mọi x đều thỏa:

\[
d(s,x)\le\max(d(s,P),d(s,Q)).
\]

Hai đầu P,Q tự đạt các giá trị trong vế phải, nên độ xa nhất của s chính là max đó.

### Đỉnh A xa nhất cũng phải tạo một đường dài D

Giả sử A là một đỉnh xa nhất từ s, không nhất thiết là P hoặc Q. Các bất đẳng thức trên phải đạt đủ giá trị cực đại tại A.

- Nếu t_A>=t_s, ta có d(s,A)<=h_s+D-t_s. Vì A xa nhất trong khi Q đạt h_s+D-t_s, các dấu trên phải bằng nhau. Đặc biệt h_A=D-t_A, nên d(A,P)=h_A+t_A=D.
- Nếu t_A<=t_s, dùng bất đẳng thức phía P. Tính xa nhất buộc h_A=t_A, nên d(A,Q)=h_A+D-t_A=D.

Vậy A cách một đầu của đường kính cố định đúng D. Nó là một đầu của một đường kính, kể cả khi lượt đầu chọn một đỉnh đồng hạng khác với P,Q.

BFS lần hai từ A tìm khoảng cách xa nhất từ A, đạt D. Đỉnh B được chọn là đầu kia của một đường kính. Lập luận không cần nguồn s thuộc đường kính ban đầu.

## 5. Khôi phục đường kính bằng parent của đúng lượt BFS

Trong BFS từ A, mỗi đỉnh v lần đầu được phát hiện từ u sẽ lưu parent[v]=u. Đặt parent[A]=0 theo quy ước không có cha.

Đi từ B ngược parent tới 0, thu được dãy từ B về A. Đảo dãy để in A tới B:

```cpp
vector<int> path;
for (int u = B; u != 0; u = parentFromA[u]) {
    path.push_back(u);
}
reverse(path.begin(), path.end());
```

Đường có D+1 đỉnh. Không dùng parent của lượt đầu từ s, vì chuỗi cha đó dẫn về s, không nhất thiết tạo đường A-B.

Không cần chạy lại một DFS chỉ để nối A,B nếu lượt hai đã lưu cha. Cây có duy nhất một đường giữa chúng, chính là đường parent của lượt đó.

### Tâm là các vị trí giữa theo số cạnh

Gọi path[0]=A và path[D]=B. Với chỉ số từ 0:

- D chẵn: tâm là path[D/2].
- D lẻ: hai tâm là path[D/2] và path[D/2+1].

Khi D=0, công thức lấy path[0], không truy cập một vị trí ngoài dãy. Nếu cần in các tâm theo số hiệu tăng, có thể sắp riêng danh sách có tối đa hai phần tử; không sắp path vì sẽ phá thứ tự đường đi.

Các chỉ số giữa này đúng vì mỗi cạnh có độ dài 1. Với trọng số khác nhau, phải xét vị trí theo tổng chiều dài, không lấy phần tử giữa của dãy đỉnh một cách máy móc.
## 6. Từ hai đầu đường kính tới độ xa nhất của mọi đỉnh

Sau lượt BFS từ A đã có distA[u]=d(A,u). Chạy thêm BFS từ B để có distB[u]=d(B,u).

Khi A,B là hai đầu của một đường kính, lập luận theo điểm gắn ở phần 4 áp dụng cho mọi nguồn u:

\[
\operatorname{ecc}[u]
=\max(\operatorname{distA}[u],\operatorname{distB}[u]).
\]

Điểm quan trọng là A,B có thể cố định cho **tất cả** u. Không cần tìm một cặp đường kính mới cho mỗi truy vấn đỉnh, cũng không cần BFS n lần để lấy độ xa nhất của n đỉnh.

Nếu chỉ cần đường kính và tâm từ đường đã khôi phục, hai lượt BFS là đủ. Lượt thứ ba phục vụ toàn bộ các giá trị ecc và khả năng chọn ngay một đỉnh xa nhất cho từng u.

### Chỉ ra một đỉnh xa nhất của u

- Nếu distA[u]>=distB[u], có thể chọn A.
- Nếu distB[u]>distA[u], có thể chọn B.

Có thể còn nhiều đỉnh khác cùng xa nhất. Công thức chỉ cần cung cấp một đại diện đúng, không khẳng định mọi đỉnh xa nhất đều là A hoặc B.

Không lưu danh sách mọi đỉnh xa nhất nếu bài chỉ cần khoảng cách hoặc một đỉnh. Số câu trả lời liệt kê có thể lớn hơn nhiều so với số đỉnh và cần tính riêng chi phí đầu ra.

### Chứng minh tâm và bán kính từ cùng công thức

Gọi t_u là vị trí điểm gắn của u trên đường A-B, h_u là khoảng cách lên đường kính. Như phần trước:

\[
\operatorname{ecc}[u]
=h_u+\max(t_u,D-t_u).
\]

Với số cạnh nguyên:

\[
\max(t_u,D-t_u)\ge\left\lceil\frac D2\right\rceil.
\]

Nếu u nằm ngoài đường kính, h_u>=1 nên không thể đạt giá trị nhỏ nhất đã đạt được ở các đỉnh giữa của đường kính. Nếu u nằm trên đường kính, h_u=0; biểu thức nhỏ nhất khi t_u nằm ở vị trí giữa.

- D chẵn: chỉ t_u=D/2 đạt R=D/2.
- D lẻ: hai vị trí (D-1)/2 và (D+1)/2 cùng đạt R=(D+1)/2.

Vậy có đúng một hoặc hai tâm như cách lấy các phần tử giữa của path. Tập tâm không phụ thuộc đường kính nào được chọn, vì nó cũng là tập đỉnh làm nhỏ nhất ecc, một đại lượng của chính cây.

### Tâm khác trọng tâm

Tâm làm nhỏ nhất khoảng cách xa nhất. Trọng tâm, thường gọi là centroid, liên quan tới kích thước các thành phần còn lại khi bỏ một đỉnh. Hai tiêu chí không giống nhau.

Ví dụ có đường 1-2-3-4-5 và bốn lá 6,7,8,9 cùng gắn vào 1. Một đường kính dài 5 đi từ một lá trong nhóm tới 5; hai tâm là 2 và 3. Đỉnh 1 lại cân bằng số đỉnh các phía khi bỏ nó, nhưng không phải tâm theo khoảng cách.

Không dùng subtreeSize để chọn tâm của bài này nếu chưa có một chứng minh đúng với tiêu chí khoảng cách. Thuật toán tìm centroid giải một bài khác.

## 7. Bài toán hoàn chỉnh

Cho cây vô hướng không trọng số có n đỉnh, đánh số từ 1 tới n. Hãy:

1. Tìm độ dài đường kính D và bán kính R.
2. In một đường kính, gồm các đỉnh theo đúng thứ tự trên đường.
3. In mọi tâm của cây theo số hiệu tăng dần.
4. In độ xa nhất ecc[u] cho từng đỉnh u.

Đề bảo đảm đồ thị là cây đơn, liên thông, có n-1 cạnh. Khoảng cách đo bằng số cạnh. Nếu n=1, đường kính là đường một đỉnh và có độ dài 0.

Ràng buộc:

\[
1\le n\le200000.
\]

### Dữ liệu vào

Dòng đầu chứa n. Mỗi dòng trong n-1 dòng tiếp theo chứa u,v, biểu diễn một cạnh vô hướng, với 1<=u,v<=n.

### Dữ liệu ra

In bốn dòng:

1. Hai số D,R.
2. Số đỉnh k trên đường kính, sau đó là k đỉnh theo thứ tự từ một đầu tới đầu kia. Có k=D+1.
3. Số tâm c, tiếp theo là c số hiệu tâm theo thứ tự tăng dần.
4. N số ecc[1],ecc[2],...,ecc[n].

Nếu có nhiều đường kính, được chọn bất kỳ một đường. Không yêu cầu dãy đỉnh nhỏ nhất theo thứ tự từ điển.

### Ví dụ

Dữ liệu vào:

```text
7
1 2
1 3
2 4
2 5
3 6
6 7
```

Một kết quả hợp lệ, cũng là kết quả của mã với thứ tự cạnh này:

```text
5 3
6 7 6 3 1 2 4
2 1 3
3 4 3 5 5 4 5
```

Đường 7-6-3-1-2-4 có 6 đỉnh, dài 5 cạnh. Đỉnh 5 có thể thay 4 làm đầu đường kính khác mà vẫn có cùng độ dài.

Hai đỉnh giữa là 3 và 1; danh sách tâm được sắp để in 1,3. Độ xa nhất của 1 và 3 cùng bằng 3, nhỏ nhất trong cây. Độ xa nhất của 4,5,7 bằng 5.

### Ví dụ n=1

Dữ liệu vào:

```text
1
```

Kết quả:

```text
0 0
1 1
1 1
0
```

Đường kính chứa một đỉnh, cây có một tâm và không có khoảng cách dương nào.

## 8. Cài đặt C++17 bằng ba lượt BFS

```cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

struct BFSResult {
    int farthest;
    vector<int> distance;
    vector<int> parent;
};

BFSResult bfs(int source, const vector<vector<int>>& graph) {
    int n = static_cast<int>(graph.size()) - 1;
    BFSResult result;
    result.farthest = source;
    result.distance.assign(n + 1, -1);
    result.parent.assign(n + 1, 0);

    queue<int> pending;
    result.distance[source] = 0;
    pending.push(source);

    while (!pending.empty()) {
        int u = pending.front();
        pending.pop();

        if (result.distance[u] > result.distance[result.farthest]) {
            result.farthest = u;
        }

        for (int v : graph[u]) {
            if (result.distance[v] != -1) {
                continue;
            }
            result.distance[v] = result.distance[u] + 1;
            result.parent[v] = u;
            pending.push(v);
        }
    }
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<vector<int>> graph(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    int A = bfs(1, graph).farthest;
    BFSResult fromA = bfs(A, graph);
    int B = fromA.farthest;
    BFSResult fromB = bfs(B, graph);

    int diameter = fromA.distance[B];
    int radius = (diameter + 1) / 2;

    vector<int> diameterPath;
    for (int u = B; u != 0; u = fromA.parent[u]) {
        diameterPath.push_back(u);
    }
    reverse(diameterPath.begin(), diameterPath.end());

    vector<int> centers;
    centers.push_back(diameterPath[diameter / 2]);
    if (diameter % 2 == 1) {
        centers.push_back(diameterPath[diameter / 2 + 1]);
    }
    sort(centers.begin(), centers.end());

    cout << diameter << ' ' << radius << '\n';

    cout << diameterPath.size();
    for (int u : diameterPath) {
        cout << ' ' << u;
    }
    cout << '\n';

    cout << centers.size();
    for (int u : centers) {
        cout << ' ' << u;
    }
    cout << '\n';

    for (int u = 1; u <= n; ++u) {
        if (u > 1) {
            cout << ' ';
        }
        int eccentricity = max(fromA.distance[u], fromB.distance[u]);
        cout << eccentricity;
    }
    cout << '\n';
    return 0;
}
```

### Mỗi BFS khởi tạo một bộ dữ liệu mới

Các khoảng cách và cha thuộc đúng source của lần gọi. Không dùng lại một visited còn đúng từ lượt trước khiến lượt sau không đi đâu, cũng không giữ một farthest được so với khoảng cách của nguồn khác.

Distance=-1 là dấu chưa thăm, còn khoảng cách 0 là giá trị hợp lệ của nguồn. Cha nguồn bằng 0 và không bị ghi lại khi một hàng xóm xét cạnh quay về, vì nguồn đã có distance=0.

Lượt đầu chỉ cần farthest. Đối tượng kết quả tạm không phải dữ liệu dùng để truy vết đường kính. Mã giữ fromA để có cha đường A-B và hai bộ khoảng cách fromA,fromB để tính ecc.

### Đánh dấu trước khi đưa vào queue

Khi phát hiện v, đặt distance và parent ngay trước push. Một đỉnh chỉ được đưa vào queue một lần trong mỗi lượt.

Dù trên cây có thể bỏ riêng cạnh cha để tránh đi ngược, dùng distance như một dấu thăm giúp vai trò của BFS rõ ràng. Nó không có nghĩa thuật toán hai lượt xa nhất đã được mở rộng thành thuật toán đường kính đúng cho mọi đồ thị có chu trình.

### Không đòi mọi đỉnh nằm trên đường kính được in

Đường kính là đường giữa hai đỉnh xa nhất, không phải một hành trình phủ mọi đỉnh. Ở ví dụ, một đường in qua 4 có thể không đi qua 5, dù ecc[5] vẫn được tính đúng.

Không ghép thêm một nhánh vào đường kính chỉ để xuất đủ số hiệu. Cây có nhánh không nhất thiết có một đường đơn qua mọi đỉnh.

### Hai tâm và chiều đường kính

Mã có thể chọn A,B theo một chiều khác khi đổi thứ tự hàng xóm, nhưng chỉ số giữa vẫn chỉ ra cùng tập tâm. Sắp centers không ảnh hưởng đường kính vì đó là một vector riêng.

Không sắp diameterPath theo số hiệu. Những số hiệu đó là thứ tự bước đi và các cặp liên tiếp phải là cạnh thật của cây.

## 9. Chứng minh lời giải đầy đủ

### Khoảng cách BFS đúng

BFS đặt source ở lớp 0, mỗi cạnh đưa sang lớp tiếp theo. Lần phát hiện đầu cho số cạnh nhỏ nhất. Trên cây, đường đơn còn là duy nhất, nên cha ghi lại đúng đường từ source tới từng đỉnh.

Mỗi đỉnh được phát hiện một lần và cây liên thông nên các mảng khoảng cách đều hữu hạn ở mọi đỉnh thật.

### Hai lượt đầu tạo một đường kính

Tính chất đỉnh xa nhất đã chứng minh cho thấy A là một đầu đường kính. Lượt tiếp theo lấy một đỉnh xa nhất B từ A, vì vậy d(A,B)=D của toàn cây.

Cha trong fromA nối B về A theo đường duy nhất, nên dãy khôi phục có D+1 đỉnh và là đường kính thật. Không sử dụng một chuỗi cha của nguồn khác.

### Tâm và độ xa nhất đúng

Lượt từ B cho distB. Với một cặp đầu đường kính cố định A,B, mọi đỉnh xa nhất từ u có khoảng cách không vượt max(d(u,A),d(u,B)), và một trong A,B đạt giá trị đó. Do đó ecc được tính đúng cho mọi u.

Công thức theo điểm gắn cho thấy tâm là các đỉnh giữa của đường A-B và bán kính bằng ceil(D/2). Mã chọn đúng một hoặc hai vị trí theo tính chẵn lẻ, kể cả D=0.

### Thời gian và bộ nhớ

Mỗi BFS xét n đỉnh và 2(n-1) mục kề, có thời gian O(n). Ba lượt vẫn là O(n), không phải O(n^3). Khôi phục đường, tính ecc và xuất dữ liệu đều O(n); sắp danh sách tối đa hai tâm là chi phí hằng số.

Tổng thời gian:

\[
O(n).
\]

Đồ thị, các mảng khoảng cách, cha, queue và đường kính đều dùng O(n) bộ nhớ. Mã không lưu ma trận khoảng cách mọi cặp. Các đối tượng BFS cùng tồn tại chỉ làm tăng hệ số hằng, không đổi bậc bộ nhớ.

Mọi khoảng cách không vượt n-1, số đỉnh đường kính không vượt n và radius cũng không vượt n-1. Theo n<=200000, int đủ cho những giá trị này. Nếu tính tổng khoảng cách tới mọi đỉnh hoặc chuyển sang cạnh trọng số lớn, cần phân tích lại kiểu số.
## 10. Hai đầu đường kính không thay ma trận khoảng cách mọi cặp

Công thức ecc cho một giá trị lớn nhất theo mọi đích. Nó không có nghĩa hai mảng distA,distB tự cho mọi khoảng cách d(u,v) bằng một phép trừ.

Ví dụ cây có đường 1-2-3-4-5 và hai lá 6,7 cùng gắn vào 3. Có thể chọn A=1,B=5, D=4. Khi ấy:

```text
d(6,A)=3, d(6,B)=3
d(7,A)=3, d(7,B)=3
```

Nhưng d(6,7)=2. Lấy hiệu khoảng cách tới A hoặc B đều cho 0, không phải khoảng cách cần hỏi.

Hai đỉnh khác nhau có thể có cùng cặp khoảng cách tới hai đầu đường kính. Công thức max đại diện đúng **một đỉnh xa nhất**, không mã hóa mọi cách hai nhánh gặp nhau.

### Một nguồn tới nhiều đích

Nếu mọi câu hỏi có cùng nguồn s, chạy BFS từ s một lần. Mỗi d(s,v) sau đó lấy từ mảng distance trong O(1). Không cần đường kính để trả loại truy vấn này.

Nếu còn cần in đường, lưu parent của chính lần BFS ấy. Truy vết và in một đường chứa k đỉnh tốn O(k), không phải O(1).

### Nhiều cặp đỉnh tùy ý

Chọn một gốc r, tính depth và tiền xử lý tổ tiên chung gần nhất, thường gọi là LCA. Nếu a=LCA(u,v), công thức khoảng cách theo số cạnh là:

\[
d(u,v)=\operatorname{depth}[u]+\operatorname{depth}[v]
       -2\operatorname{depth}[a].
\]

Hai đường từ r tới u,v có chung đoạn r tới a; phép trừ bỏ hai lần đoạn bị cộng thừa. Với nâng nhị phân, có thể dùng O(n log n) tiền xử lý và bộ nhớ, O(log n) cho mỗi truy vấn LCA theo cách cài thông thường.

Nếu cây có trọng số và lưu tổng từ gốc S[u], đường duy nhất có tổng:

\[
S[u]+S[v]-2S[a].
\]

Depth để nâng tổ tiên vẫn nên đếm số cạnh; S là mảng riêng cho chi phí. Đường kính và LCA giải hai nhu cầu khác nhau, không nhất thiết phải dựng cả hai nếu đề chỉ dùng một loại thông tin.

### Khi chỉ cần đỉnh xa nhất hoặc khoảng cách xa nhất

Nếu truy vấn chỉ hỏi ecc[u] hoặc một đỉnh xa nhất từ u trên cây tĩnh, hai mảng từ đầu đường kính là đủ. Sau ba lượt BFS, mỗi truy vấn trả O(1), bộ nhớ O(n), không cần một bảng tổ tiên.

Việc chọn dữ liệu phải đi theo đúng câu hỏi: một nguồn, mọi cặp, hay cực đại theo mọi đích. Dùng thuật toán nặng hơn không bù được việc trả nhầm một đại lượng khác.

## 11. Hai cách xử lý cấu trúc khác

### Bóc lá theo từng lớp để tìm tâm

Nếu chỉ cần tâm của cây không trọng số, có thể không tìm đường kính. Đưa mọi lá vào queue và bóc đồng thời từng lớp ngoài cùng cho tới khi còn một hoặc hai đỉnh:

1. Tính bậc hiện tại.
2. Khởi tạo queue bằng các đỉnh bậc 1; riêng n=1 trả đỉnh duy nhất.
3. Khi còn hơn hai đỉnh, lấy đúng số lá hiện có ở đầu lớp để loại.
4. Giảm bậc các hàng xóm còn lại; đỉnh vừa thành lá được xếp vào lớp tiếp theo.
5. Những đỉnh còn lại là tâm.

Phải xử lý theo lớp, không loại luôn các lá mới trong cùng một lớp theo một biến đếm chưa được định nghĩa. Trên chuỗi, bóc từ cả hai đầu cùng tốc độ tiến vào vị trí giữa.

Mỗi cạnh và đỉnh chỉ tham gia số thao tác hằng số, nên thời gian O(n). Nó tìm tâm theo số cạnh, không áp dụng nguyên cho trọng số khác nhau: một cạnh dài và một cạnh ngắn không tương đương hai lớp cùng độ dày.

Bóc lá không tự cho đường kính cụ thể hay ecc của mọi đỉnh. Nếu đề yêu cầu tất cả những thông tin của bài chính, ba lượt BFS và truy vết đã cung cấp trực tiếp hơn.

### DP đường dài nhất đi qua một đỉnh

Root cây tùy ý. Với mỗi u, lưu chiều dài lớn nhất từ u đi xuống một hậu duệ trong cây con. Với con v, nhánh đi xuống v có độ dài down[v]+1.

Lấy hai giá trị lớn nhất từ **hai cây con khác nhau**, cho phép bổ sung nhánh độ dài 0 ứng với kết thúc tại u. Tổng hai nhánh là đường dài nhất có điểm gặp cao nhất tại u.

Duyệt con trước cha để tính down; lấy max của mọi tổng hai nhánh cho D. Mọi đường giữa hai đỉnh có một tổ tiên chung gần nhất, nên đều được xét tại đúng điểm ghép phù hợp.

Không dùng nhánh lớn nhất hai lần nếu nó chỉ thuộc một cây con. Làm vậy có thể dựng một đường phải đi lặp cạnh hoặc không có hai đầu như mô tả.

DP có thể lưu thêm đầu mút nhánh để khôi phục một đường kính, và có thể kết hợp các lượt khác để tính độ xa nhất. Đây là một cách tuyến tính khác, hữu ích khi bài đã có nhiều trạng thái DP trên cây. Hai lượt xa nhất vẫn là cách ngắn và trực tiếp cho cây không trọng số ở bài chính.

## 12. Khi chuyển sang cây có trọng số

### Trọng số không âm

Giữa mỗi cặp đỉnh vẫn có duy nhất một đường đơn. Nếu trọng số không âm, có thể bỏ các đoạn đi lặp mà không làm chi phí tăng. Khoảng cách tối ưu chính là tổng trên đường đơn đó.

Để tính khoảng cách từ một nguồn, có thể DFS hoặc dùng queue chỉ để đi qua cây, cộng trọng số theo cạnh cha. Không cần heap Dijkstra vì không có nhiều đường đơn cạnh tranh. Tuy nhiên đó là tính tổng theo đường duy nhất, không phải tính bằng số lớp BFS nữa.

Tính chất hai lượt xa nhất và ecc[u]=max(d(u,A),d(u,B)) vẫn dùng được với trọng số không âm. Khoảng cách cộng dồn có thể vượt int, cần kiểu như long long theo giới hạn của đề.

### Tâm theo đỉnh không còn lấy chỉ số giữa

Ví dụ cây chỉ có hai đỉnh, một cạnh trọng số 10. Đường kính có tổng 10. Nếu chỉ được chọn **một đỉnh** làm tâm, cả hai đỉnh đều có độ xa nhất 10, nên bán kính theo đỉnh là 10, không phải ceil(10/2)=5.

Nếu cho phép chọn một điểm nằm **bên trong cạnh**, trung điểm cạnh có độ xa nhất 5. Đây là tâm theo điểm liên tục, khác bài chọn đỉnh.

Trên một đường kính có trọng số, trung điểm theo tổng chiều dài có thể nằm trong cạnh, không phải ở vị trí giữa của dãy đỉnh. Nếu chỉ chọn đỉnh, có thể tính ecc cho mọi đỉnh rồi lấy min để tìm chính xác tâm theo định nghĩa đó.

Nếu có nhiều cạnh trọng số 0, có thể có nhiều hơn hai tâm theo đỉnh. Trường hợp mọi cạnh đều 0 cho mọi đỉnh cùng ecc=0. Quy tắc “một hoặc hai tâm” của bài chính dựa vào mỗi cạnh có độ dài 1.

### Trọng số âm

Không áp dụng nguyên quy tắc xa nhất hai lượt. Xét đường có ba đỉnh:

```text
s -- a, trong so -100
a -- b, trong so 10
```

Nếu chỉ xét tổng đường đơn và cho d(s,s)=0, đỉnh xa nhất từ s theo tổng là chính s: các tổng tới a,b lần lượt -100 và -90. Hai lượt bắt đầu từ s có thể trả 0, trong khi đường a-b có tổng 10.

Nếu bài lại cho phép lặp cạnh như một hành trình để tối thiểu tổng, cạnh vô hướng âm có thể được đi qua rồi quay lại để giảm chi phí không giới hạn. Khi đó “khoảng cách ngắn nhất hữu hạn” không còn là mô hình thích hợp cho các cặp liên quan.

Phải xác định bài hỏi đường đơn dài nhất, khoảng cách ngắn nhất hay một đại lượng khác. Với cạnh âm, có thể cần DP và quy ước có cho phép đường rỗng hay không; không chỉ đổi kiểu số rồi giữ nguyên định lý của miền không âm.

## 13. Vì sao không dùng nguyên hai lượt trên đồ thị có chu trình?

Trên đồ thị tổng quát không trọng số, BFS vẫn tính đúng khoảng cách ngắn nhất từ một nguồn. Phần không còn bảo đảm là “một đỉnh xa nhất tùy ý luôn là đầu đường kính”.

Xét các đỉnh u,a,c,b,v,x với cạnh:

```text
u-a
a-c
c-b
b-v
a-x
x-b
```

Bốn đỉnh a,c,b,x tạo một chu trình, có lá u gắn tại a và lá v gắn tại b. Khoảng cách u tới v là 4, nên đường kính bằng 4.

Bắt đầu tại x, các đỉnh u,v,c đều xa 2. Nếu chọn c là đỉnh xa nhất, BFS tiếp từ c có khoảng cách lớn nhất chỉ là 2. Hai lượt trả 2, nhỏ hơn đường kính thật.

Trên cây, các đường gặp nhau theo một cấu trúc nhánh duy nhất, cho phép chứng minh bằng điểm gắn vào đường kính. Chu trình tạo các lối khác làm cấu trúc đó không còn đúng.

Vì vậy một lần chạy đúng trên nhiều đồ thị không đủ mở rộng hợp đồng. Với đồ thị tổng quát, hai lượt có thể được dùng làm thông tin hoặc cận dưới trong một phương pháp có phân tích riêng, nhưng không được báo là đường kính chính xác chỉ từ hai lượt đó.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng số đỉnh làm độ dài đường kính | Lệch một so với số cạnh | D=distance[A][B], đường có D+1 đỉnh |
| Chọn hai lá bất kỳ | Có thể không xa nhất | Dùng lượt tìm xa nhất và giả thiết cây |
| Lấy đỉnh DFS thăm cuối làm xa nhất | Thứ tự DFS không theo khoảng cách | So các khoảng cách thật |
| Lượt hai vẫn chạy từ nguồn đầu | Không tạo cặp đầu đường kính | Chạy từ A đã tìm được |
| Dùng parent của lượt đầu để nối A,B | Chuỗi cha dẫn về nguồn khác | Lưu parent của lượt BFS từ A |
| Không khởi tạo lại dấu thăm giữa các lượt | Lượt sau không duyệt đủ | Mỗi lượt có dữ liệu nguồn mới |
| Dùng 0 cho chưa thăm | Nguồn khoảng cách 0 bị nhầm chưa thăm | Dùng -1 hoặc cờ riêng |
| Lấy ecc[u] bằng khoảng cách từ một đầu đường kính | Có thể đầu kia xa hơn | Lấy max của hai mảng |
| Dùng hiệu hai mảng đầu đường kính để tính mọi cặp | Các nhánh khác nhau có thể cùng cặp khoảng cách | Dùng dữ liệu đường phù hợp như LCA |
| D chẵn lấy hai tâm hoặc D lẻ lấy một | Nhầm số cạnh với số đỉnh giữa | D chẵn một tâm, D lẻ hai tâm |
| Sắp xếp path theo số hiệu | Phá thứ tự cạnh liên tiếp | Chỉ sắp danh sách tâm nếu đề yêu cầu |
| Chọn centroid làm tâm khoảng cách | Tối ưu một tiêu chí khác | Tâm nhỏ nhất hóa ecc |
| Dùng ceil(D/2) cho tâm theo đỉnh với trọng số tùy ý | Trung điểm có thể nằm trong cạnh | Tính ecc và min theo tập vị trí được chọn |
| Áp dụng hai lượt cho cạnh âm | Tính chất xa nhất có thể sai | Xác định mô hình và thuật toán riêng |
| Áp dụng nguyên cho đồ thị có chu trình | Có thể chỉ được cận dưới | Dùng bảo đảm cây hoặc phương pháp tổng quát phù hợp |
| Bỏ trường hợp n=1 | Không tìm được hai đầu khác nhau hoặc truy cập sai | Cho A=B, D=0, path một đỉnh |
| Chỉ nhìn độ dài mẫu để chọn đúng đường | Có nhiều đường kính hợp lệ | Kiểm tra đường thật và độ dài tối ưu |

Các cạnh không thay đổi khi chọn nguồn BFS khác, nhưng ý nghĩa mỗi mảng distance và parent thay đổi theo nguồn. Nên đặt tên theo lượt dùng như fromA,fromB để tránh ghép dữ liệu không cùng hợp đồng.

Nếu đề chỉ cần D, không cần giữ hai mảng khoảng cách cuối hoặc xuất mọi ecc. Nếu đề cần cả tâm và độ xa nhất, không nên chạy BFS riêng từ từng đỉnh khi hai đầu đường kính đã đủ.
## 15. Bộ ca tự kiểm thử

Các ca trong bảng là cây vô hướng không trọng số độc lập, thuộc đúng hợp đồng mã chính.

| Ca | Cấu trúc | Kết quả hoặc điều cần đối chiếu |
|---|---|---|
| Một đỉnh | n=1 | D=0,R=0, một tâm và ecc=0 |
| Hai đỉnh | Một cạnh 1-2 | D=1,R=1, cả hai đỉnh là tâm |
| Chuỗi năm đỉnh | 1-2-3-4-5 | D=4,R=2, tâm 3 |
| Chuỗi bốn đỉnh | 1-2-3-4 | D=3,R=2, tâm 2 và 3 |
| Hình sao ít nhất ba đỉnh | Một tâm nối mọi lá | D=2,R=1, tâm là đỉnh trung tâm |
| Hai nhánh dài bằng nhau | Nhiều lá đồng hạng xa nhất | Chọn bất kỳ đường kính đúng, không đòi đúng một cặp |
| Có một nhánh ngắn gần điểm giữa | Một số lá không là đầu đường kính | Không chọn tùy ý hai lá |
| Nguồn 1 ở giữa cây | Đỉnh đầu không phải lá | Lượt đầu vẫn tìm được đầu đường kính |
| Nguồn 1 trên nhánh ngắn | Nhánh dài ở vùng khác | Không dùng độ sâu lớn nhất từ 1 làm D ngay |
| Tâm khác centroid | Đường 1-2-3-4-5, bốn lá gắn tại 1 | D=5, tâm 2 và 3 |
| Nhiều nhánh gắn cùng một đỉnh | Các lá có cùng hai khoảng cách tới A,B | Ecc đúng nhưng không suy mọi cặp bằng phép trừ |
| Chuỗi 200000 đỉnh | Khoảng cách lớn nhất n-1 | Không dùng đệ quy sâu, không lệch số cạnh |
| Sao 200000 đỉnh | Rất nhiều đỉnh cùng lớp BFS | Bộ nhớ queue và xử lý hòa |
| Hoán vị nhãn | Đỉnh 1 không có vai trò cố định về hình dạng | D,R và cấu trúc kết quả tương ứng không đổi |

### Ca chuỗi có một tâm

Dữ liệu vào:

```text
5
1 2
2 3
3 4
4 5
```

Một kết quả hợp lệ:

```text
4 2
5 1 2 3 4 5
1 3
4 3 2 3 4
```

Đường đi ngược `5,4,3,2,1` cũng hợp lệ. Dòng đầu chứa số cạnh 4, không phải số đỉnh 5. Hai đầu có ecc=4, tâm có ecc=2.

### Ca hình sao với nhiều lựa chọn đầu đường kính

Dữ liệu vào:

```text
5
1 2
1 3
1 4
1 5
```

Độ dài đường kính bằng 2, bán kính bằng 1, tâm duy nhất là 1. Mọi cặp lá khác nhau cho một đường kính, chẳng hạn 2-1-3.

Độ xa nhất theo thứ tự đỉnh:

```text
1 2 2 2 2
```

Không yêu cầu chương trình chọn cùng một cặp lá với mẫu tham chiếu. Nếu đổi thứ tự các cạnh, một cặp lá khác có thể được phát hiện trước nhưng mọi giá trị D,R,ecc và tập tâm đều giữ nguyên.

### Đối chiếu bằng BFS từ mọi nguồn trên cây nhỏ

Một lời giải tham chiếu trực tiếp có thể làm:

1. Với mỗi nguồn s, BFS để tính khoảng cách tới mọi đỉnh.
2. Lấy max trong hàng khoảng cách đó làm eccReference[s].
3. Lấy max của mọi eccReference làm DReference.
4. Lấy min làm RReference và gom các đỉnh đạt min làm tập tâm tham chiếu.

Trên cây n đỉnh, cách này có thời gian O(n^2), nên chỉ dùng cho cây nhỏ để đối chiếu. Có thể xử lý từng hàng rồi bỏ đi, không bắt buộc giữ toàn bộ ma trận O(n^2) nếu chỉ cần các giá trị tóm tắt.

So ba lượt BFS với tham chiếu cho mọi ecc, D,R và tập tâm. Cách tham chiếu dùng trực tiếp định nghĩa qua mọi nguồn, không dựa vào chính định lý hai đầu đường kính đang kiểm tra.

Có thể tạo cây nhỏ bằng cách bắt đầu từ một đỉnh và lần lượt gắn mỗi đỉnh mới bằng một cạnh tới một đỉnh đã có. Sau đó hoán vị nhãn và thứ tự cạnh. Bổ sung riêng các hình chuỗi và sao để đi qua những trường hợp cực đoan, không chỉ các hình ngẫu nhiên thông thường.

### Kiểm tra đường kính được in

Với dãy k đỉnh và độ dài D được báo:

- Có đúng k phần tử và k=D+1.
- Mọi số hiệu thuộc đoạn 1 tới n.
- Các đỉnh trên đường đơn không lặp; khi n=1, dãy chỉ có một đỉnh.
- Mọi cặp đỉnh liên tiếp có một cạnh thật trong cây.
- Khoảng cách giữa hai đầu bằng DReference từ một đối chiếu độc lập.

Một dãy có k=D+1 phần tử chưa đủ nếu cặp liên tiếp không có cạnh. Một đường đơn hợp lệ cũng chưa đủ nếu chiều dài chưa đạt tối ưu. Cần kiểm tra cả cấu trúc đường và giá trị đường kính.

Không kiểm tra bằng việc mọi đỉnh của cây đều xuất hiện, vì đường kính không có nghĩa phủ hết cây. Không dùng sort để so dãy với một mẫu: làm vậy xóa mất thứ tự bước đi và có thể chấp nhận một dãy không phải đường.

### Kiểm tra tâm và ecc bằng tính chất

Sau khi có kết quả:

\[
\max_u\operatorname{ecc}[u]=D,
\qquad
\min_u\operatorname{ecc}[u]=R,
\qquad
R=(D+1)/2\text{ theo chia nguyên}.
\]

Với mỗi tâm c, cần ecc[c]=R. Ngược lại mọi đỉnh có ecc=R phải được in trong tập tâm. Trên cây không trọng số:

- D chẵn có một tâm.
- D lẻ có hai tâm và chúng kề nhau.
- Hai đầu của đường kính được in có ecc bằng D.
- Với mỗi cạnh u-v, trị tuyệt đối của ecc[u]-ecc[v] không vượt 1.

Tính chất cuối xuất phát từ bất đẳng thức tam giác: đi thêm một cạnh từ u sang v chỉ có thể làm khoảng cách tới một đỉnh bất kỳ đổi nhiều nhất 1. Lấy max theo đích giữ cận đó.

Các bất biến hỗ trợ tìm lỗi nhưng không tự đủ chứng minh toàn bộ kết quả. Một dãy ecc sai có thể vẫn có min,max phù hợp. Đối chiếu trực tiếp trên cây nhỏ giúp xác nhận từng đỉnh.

### Kiểm tra những mảng BFS

Trong mỗi lượt từ source:

- Distance[source]=0 và parent[source]=0.
- Mọi đỉnh khác nguồn có một cha kề nó.
- Distance[u]=distance[parent[u]]+1 với u khác nguồn.
- Không đỉnh thật nào còn distance=-1 sau một lượt đầy đủ trên cây liên thông.
- Farthest có distance bằng max của mảng.

Nếu một đường truy vết không về đúng nguồn, kiểm tra đang dùng parent của lượt nào. Một mảng cha có thể hoàn toàn đúng cho nguồn 1 nhưng sai mục đích khi được dùng để dựng đường giữa A và B.

### Dữ liệu ngoài hợp đồng để nhận diện giới hạn

Các trường hợp sau không dùng để yêu cầu mã chính hỗ trợ, mà để kiểm tra cách chọn thuật toán cho một đề khác:

- Đồ thị có chu trình với nhiều đỉnh đồng hạng xa nhất: hai lượt có thể không cho đường kính.
- Cây có trọng số khác nhau: không đếm khoảng cách bằng số lớp BFS và không lấy tâm theo chỉ số giữa.
- Cây toàn trọng số 0: có thể có nhiều hơn hai tâm theo đỉnh.
- Cây có cạnh âm: phải làm rõ đường đơn hay hành trình, có đường rỗng hay không và định lý nào còn áp dụng.
- Rừng nhiều thành phần: một nguồn không tới được toàn bộ, cần phạm vi đầu ra riêng.

Việc một đoạn mã tránh được lỗi truy cập trên các dữ liệu này không đồng nghĩa nó đã giải đúng một bài toán được mở rộng. Cần sửa hợp đồng, công thức và chứng minh trước khi đánh giá đầu ra.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 16. Câu hỏi tự kiểm tra

### Câu 1. Đường kính dài D có bao nhiêu đỉnh?

Có D+1 đỉnh khi khoảng cách đếm cạnh. Với D=0, đó là đường một đỉnh, không phải dãy rỗng.

### Câu 2. Vì sao được bắt đầu từ đỉnh tùy ý?

Trên cây, mọi đỉnh xa nhất từ một nguồn đều là đầu của một đường kính. Sau khi tìm được A, lượt từ A sẽ đạt khoảng cách D tới một đầu B. Nguồn đầu không cần là tâm hoặc lá.

### Câu 3. Nếu nhiều đỉnh cùng xa nhất thì phải chọn số hiệu nhỏ nhất không?

Không nếu đề chỉ yêu cầu một đường kính bất kỳ. Lập luận đúng cho mọi lựa chọn xa nhất. Quy tắc số hiệu chỉ cần khi đầu ra có yêu cầu phá hòa riêng.

### Câu 4. Hai lượt BFS đã đủ tính ecc cho mọi đỉnh chưa?

Hai lượt chuẩn gồm từ nguồn tùy ý và từ A. Mảng từ nguồn tùy ý chưa chắc thay được mảng từ B. Muốn dùng công thức max của hai đầu đường kính, cần thêm lượt từ B, trừ khi dữ liệu cần thiết đã có bằng cách khác.

### Câu 5. Vì sao ecc[u] lấy max của hai đầu mà không lấy min?

Ecc là khoảng cách xa nhất. Một trong hai đầu đường kính đạt khoảng cách xa nhất từ u; lấy min sẽ chọn đầu gần hơn và thường làm giảm sai kết quả.

### Câu 6. Tâm có phải đỉnh nằm trên nhiều nhánh nhất không?

Không theo định nghĩa. Tâm nhỏ nhất hóa khoảng cách xa nhất. Bậc, số nhánh hoặc kích thước các phía không trực tiếp là tiêu chí này. Centroid lại là một khái niệm cân bằng kích thước khác.

### Câu 7. Khi D lẻ thì tại sao có hai tâm?

Đường có D cạnh có D+1 đỉnh, là một số chẵn. Hai đỉnh giữa kề nhau cùng có khoảng cách xa nhất ceil(D/2), không có đỉnh nào nằm tại điểm giữa cạnh nếu chỉ được chọn đỉnh.

### Câu 8. Hai mảng khoảng cách tới A,B có cho ngay khoảng cách mọi cặp không?

Không. Hai lá gắn cùng một điểm có thể có cùng hai giá trị nhưng cách nhau một khoảng dương. Để hỏi cặp tùy ý, có thể cần LCA hoặc một cấu trúc khác phù hợp.

### Câu 9. Có cần Dijkstra để tính khoảng cách trên cây có trọng số không âm không?

Không bắt buộc. Mỗi cặp có duy nhất một đường đơn, nên có thể duyệt cây và cộng trọng số theo cha. Tuy nhiên khoảng cách khi đó không còn là số lớp cạnh, và cần kiểu số đủ cho tổng.

### Câu 10. Bán kính theo đỉnh của cây có trọng số luôn bằng một nửa đường kính làm tròn lên không?

Không. Với hai đỉnh nối bằng cạnh trọng số 10, bán kính theo đỉnh là 10, còn trung điểm bên trong cạnh mới có độ xa nhất 5. Phải xác định tập vị trí được phép chọn làm tâm.

### Câu 11. Đỉnh DFS được xử lý cuối có luôn là đầu đường kính không?

Không. Thứ tự DFS không theo khoảng cách. Có thể dùng DFS để tính khoảng cách trên cây rồi chọn giá trị lớn nhất, nhưng không lấy vị trí cuối trong thứ tự làm thay phép so sánh.

### Câu 12. Tại sao hai lượt không có bảo đảm trên đồ thị có chu trình?

Tính chất đỉnh xa nhất là đầu đường kính không đúng chung. Chu trình tạo các lối khác khiến một đỉnh đồng hạng xa nhất từ nguồn vẫn có độ xa nhất nhỏ hơn đường kính. BFS từng lượt còn đúng, nhưng phép suy ra đường kính từ hai lượt có thể sai.

Đường kính cung cấp hai mốc đủ để trả độ xa nhất của mọi đỉnh trên cây không trọng số. Khôi phục đúng đường giữa hai mốc cho tâm ở vị trí giữa, còn ba lượt BFS giữ tổng thời gian tuyến tính. Khi đổi đơn vị khoảng cách, tập vị trí tâm hoặc loại đồ thị, cần xem lại các tính chất đó thay vì chỉ sửa vài dòng của cùng mã.