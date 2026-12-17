# Gốc hóa cây, tính cha, độ sâu và kích thước cây con

Một cây vô hướng chỉ cho biết những đỉnh nào nối với nhau. Chọn một đỉnh làm gốc sẽ tạo thêm hướng quan hệ: mỗi đỉnh khác gốc có một cha, có các đỉnh con và có một cây con riêng. Những thông tin này là nền tảng của quy hoạch động trên cây, truy vấn tổ tiên và các phép tách nhánh.

Ba mảng thường cần tính đầu tiên là:

- `parent[u]`: cha trực tiếp của u theo gốc đã chọn.
- `depth[u]`: số cạnh trên đường từ gốc tới u.
- `subtreeSize[u]`: số đỉnh trong cây con của u, tính cả u.

Cha và độ sâu được xác định khi đi từ gốc xuống. Kích thước cây con lại cần các kết quả của con trước khi cộng lên cha. Bài học dùng một phép duyệt lặp để tạo thứ tự cha trước con, rồi xử lý ngược thứ tự đó. Cách làm có thời gian O(n), bộ nhớ O(n), không phụ thuộc độ sâu đệ quy khi cây là một chuỗi dài.

## 1. Cây vô hướng và ý nghĩa của việc chọn gốc

Trong bài này, cây là đồ thị vô hướng đơn, liên thông, không có chu trình. Với n>=1 đỉnh, cây có đúng n-1 cạnh. Giữa hai đỉnh bất kỳ có duy nhất một đường đơn.

Tính duy nhất của đường là lý do có thể định nghĩa cha không mơ hồ. Sau khi chọn gốc r, với mỗi u khác r, đỉnh ngay trước u trên đường r tới u là cha của u.

Việc gốc hóa không thêm hay xóa cạnh. Nó chỉ chọn một cách nhìn có thứ bậc cho cùng cây:

```text
cay vo huong + mot dinh goc
    -> quan he cha, con
    -> do sau
    -> cac cay con va thu tu xu ly
```

Không nhất thiết phải dựng một đồ thị có hướng mới. Có thể giữ danh sách kề vô hướng và dùng parent để phân biệt cạnh đi lên cha với các cạnh đi xuống con.

### Ví dụ một cây, hai cách gốc hóa

Các cạnh:

```text
1-2
1-3
2-4
2-5
3-6
6-7
```

Nếu gốc là 1:

```text
        1
       / \
      2   3
     / \   \
    4   5   6
             \
              7
```

Nếu gốc là 3:

```text
        3
       / \
      1   6
      |   |
      2   7
     / \
    4   5
```

Trong cách thứ nhất, parent[3]=1. Trong cách thứ hai, parent[1]=3. Các cạnh không đổi, nhưng quan hệ cha–con và một số kích thước cây con đổi.

Khoảng cách theo số cạnh giữa 4 và 7 vẫn bằng 5 trong cả hai cách nhìn, vì đường vô hướng giữa chúng không đổi. Độ sâu là khoảng cách từ **gốc hiện tại**, nên depth[4] có thể đổi khi gốc đổi.

### Không tự suy cây chỉ từ số cạnh

Nếu đề chỉ nói có n đỉnh, n-1 cạnh mà không bảo đảm liên thông, chưa đủ để kết luận là cây. Có thể có một vùng chứa chu trình và một vùng khác tách rời.

Bài hoàn chỉnh sẽ bảo đảm đầu vào thật sự là cây. Mã có thể dựa vào tính chất đó. Nếu một bài khác không có bảo đảm, cần xác nhận liên thông và không chu trình hoặc dùng những điều kiện tương đương trước khi áp dụng nguyên quy trình gốc hóa cây.

## 2. Cha, con và quy ước cho gốc

Với u khác r, parent[u] là hàng xóm nằm gần gốc hơn đúng một cạnh. Một đỉnh v là con trực tiếp của u khi parent[v]=u.

Chọn quy ước:

```text
parent[r] = 0
```

Các đỉnh thật đánh số từ 1 tới n, nên 0 biểu diễn “không có cha”, không phải một đỉnh của cây. Khi cộng kết quả lên cha hoặc truy vết, phải dừng trước khi dùng 0 như một đỉnh thật.

Một quy ước khác là parent[r]=r, tiện cho một số bảng tổ tiên. Cả hai đều dùng được nếu các vòng lặp và công thức đi kèm phù hợp. Bài này dùng 0 để xuất rõ gốc không có cha; không trộn quy ước tự trỏ vào một vòng lặp vốn dừng khi parent bằng 0.

### Số hiệu không quyết định quan hệ

Cha của đỉnh 2 có thể là đỉnh 10. Gốc cũng không nhất thiết là 1. Không dùng điều kiện v<u hoặc u nhỏ nhất để xác định cạnh đi lên.

Thứ tự các hàng xóm trong danh sách kề chỉ làm đổi thứ tự thăm các nhánh. Với cùng một cây và cùng gốc, parent của mỗi đỉnh vẫn như nhau vì đường tới gốc là duy nhất.

### Con trực tiếp khác hậu duệ

Nếu parent[4]=2 và parent[2]=1, đỉnh 4 là con trực tiếp của 2, đồng thời là hậu duệ của 1. Nó không phải con trực tiếp của 1.

Trong một cây gốc hóa:

- Số con trực tiếp của gốc bằng bậc của gốc.
- Số con trực tiếp của một đỉnh khác gốc bằng bậc của nó trừ 1, vì một cạnh dẫn lên cha.
- Mỗi đỉnh khác gốc có đúng một cha.
- Tổng số quan hệ cha–con là n-1.

Các công thức này nói về số con, không phải số đỉnh trong cây con. Một đỉnh chỉ có một con vẫn có thể có rất nhiều hậu duệ ở sâu bên dưới.

### Lá sau khi chọn gốc

Một lá trong cây gốc hóa là đỉnh không có con. Với đỉnh không phải gốc, điều này tương đương bậc bằng 1.

Gốc có bậc 1 vẫn có một con nếu n>1, nên không phải lá theo nghĩa không có con. Nếu n=1, gốc không có con và là lá; bậc của nó bằng 0.

Khi tính kích thước cây con, công thức “lá có size=1” dùng nghĩa không có con, tránh ngoại lệ nhầm gốc bậc 1.

## 3. Độ sâu đếm số cạnh từ gốc

Đặt:

\[
\operatorname{depth}[r]=0.
\]

Với mỗi con v của u:

\[
\operatorname{depth}[v]=\operatorname{depth}[u]+1.
\]

Độ sâu lớn nhất có thể là n-1 trên một cây dạng chuỗi. Không cần BFS để tìm giữa nhiều đường cạnh tranh: cây chỉ có một đường từ gốc tới mỗi đỉnh, nên cả DFS lẫn BFS đều tính được depth bằng công thức này.

Nếu đề gọi gốc ở mức 1, dữ liệu “mức” có thể là depth+1. Hãy xác định quy ước trong đầu ra. Bài này dùng số cạnh, vì vậy gốc có độ sâu 0 và con trực tiếp có độ sâu 1.

### Độ sâu khác chiều cao

Depth[u] đo từ gốc **xuống tới u**. Chiều cao của cây con u, theo quy ước đếm cạnh, là khoảng cách lớn nhất từ u xuống một lá của nó.

Một lá ở rất sâu có depth lớn nhưng chiều cao bằng 0. Không dùng hai tên này cho cùng một mảng nếu đề phân biệt chúng.

Chiều cao có thể tính từ con lên:

\[
\operatorname{height}[u]
=\begin{cases}
0, & u\text{ không có con},\\
1+\max_{v\text{ là con của }u}\operatorname{height}[v],
  & \text{ngược lại}.
\end{cases}
\]

Nó có cùng chiều phụ thuộc với kích thước cây con, nhưng phép gộp là max thay vì tổng.

### Độ sâu khác tổng trọng số

Nếu cạnh có trọng số, depth vẫn có thể giữ nghĩa số cạnh để dùng trong truy vấn tổ tiên. Muốn biết tổng từ gốc, lưu thêm distanceFromRoot và cộng trọng số cạnh cha:

\[
\operatorname{distanceFromRoot}[v]
=\operatorname{distanceFromRoot}[u]+w(u,v).
\]

Một cạnh trọng số 0 làm tổng không tăng nhưng độ sâu vẫn tăng 1. Vì vậy không dùng tổng trọng số để đếm số bước cha cần đi lên.

Bài hoàn chỉnh không có trọng số, nên chỉ cần depth. Khi mở rộng, kiểu số cho tổng trọng số phải dựa vào giới hạn tổng, không chỉ giới hạn mỗi cạnh.

## 4. Cây con bao gồm chính đỉnh gốc của nó

Cây con của u gồm u và mọi hậu duệ của u. Tương đương, đó là tập những đỉnh v mà đường từ gốc r tới v đi qua u.

Nếu các con trực tiếp của u là c1,c2,...,ck, các cây con của những đỉnh này rời nhau. Nếu chúng có một đỉnh chung, đỉnh đó sẽ có hai đường khác nhau về u, trái tính chất cây.

Vì thế:

\[
\operatorname{subtreeSize}[u]
=1+\sum_{v\text{ là con của }u}
        \operatorname{subtreeSize}[v].
\]

Số 1 là chính u. Đừng cộng bậc, số con hoặc số hàng xóm thay cho tổng kích thước các cây con.

Hệ quả:

- Lá có subtreeSize=1.
- Gốc có subtreeSize=n.
- Mọi đỉnh có 1<=subtreeSize[u]<=n.
- Với con v của u, subtreeSize[v]<subtreeSize[u].

Nếu chỉ hỏi số hậu duệ **không tính u**, đáp án là subtreeSize[u]-1. Đừng đổi công thức lưu bên trong rồi giữ nguyên cách trả lời vốn tính cả u.

### Ví dụ theo gốc 3

Với cây ở phần 1, cây con của 1 là {1,2,4,5}, nên subtreeSize[1]=4. Cây con của 2 là {2,4,5}, có kích thước 3. Cây con của 6 là {6,7}, có kích thước 2. Gốc 3 chứa cả 7 đỉnh.

| Đỉnh | Cha | Độ sâu | Kích thước cây con |
|---:|---:|---:|---:|
| 1 | 3 | 1 | 4 |
| 2 | 1 | 2 | 3 |
| 3 | 0 | 0 | 7 |
| 4 | 2 | 3 | 1 |
| 5 | 2 | 3 | 1 |
| 6 | 3 | 1 | 2 |
| 7 | 6 | 2 | 1 |

Một đỉnh có độ sâu nhỏ hơn chưa chắc là tổ tiên của một đỉnh sâu hơn. Trong bảng, 6 có độ sâu 1 nhưng không phải tổ tiên của 4. Quan hệ tổ tiên dựa vào chuỗi parent, không chỉ một phép so sánh depth.

## 5. Hai chiều xử lý dữ liệu

Cha và độ sâu của con cần thông tin từ cha. Kích thước của cha lại cần kích thước đã hoàn tất của con:

```text
root -> parent, depth -> cac con
cac la -> subtreeSize -> cac dinh phia tren
```

Trong DFS đệ quy, hai chiều đó xuất hiện tự nhiên ở trước và sau lời gọi con:

```cpp
void dfs(int u, int p) {
    parent[u] = p;
    subtreeSize[u] = 1;

    for (int v : graph[u]) {
        if (v == p) {
            continue;
        }
        depth[v] = depth[u] + 1;
        dfs(v, u);
        subtreeSize[u] += subtreeSize[v];
    }
}
```

Đoạn minh họa giả định graph là cây, các mảng đã khai báo và depth[root]=0. Gọi dfs(root,0). Phép cộng xảy ra **sau** dfs(v), vì lúc đó size của v mới hoàn chỉnh.

Không cần tính size của con trước khi chọn cha cho nó. Điều cần thiết là sau khi đã xác định quan hệ cha–con, phải xử lý con trước cha cho phần tổng hợp.

### Giới hạn độ sâu đệ quy

Trên chuỗi n đỉnh bắt đầu ở một đầu, có n lời gọi lồng nhau. Cận O(n) thời gian không bảo đảm ngăn xếp gọi hàm của môi trường đủ chỗ.

Với n tới 200000, một phép duyệt lặp và một vector thứ tự là lựa chọn kiểm soát được bộ nhớ. Nó vẫn cần O(n) lưu trữ tường minh, nhưng không phụ thuộc khả năng chứa n khung đệ quy của hệ thống.
## 6. Cách lặp: ghi cha trước con, rồi duyệt ngược

Không nhất thiết phải mô phỏng mọi mốc vào, ra của đệ quy để tính ba mảng đang học. Chỉ cần một thứ tự order mà mỗi cha đứng trước mọi con của nó.

### Lượt thứ nhất: dựng cha và độ sâu

Dùng stack các đỉnh chờ. Khởi tạo parent của mọi đỉnh bằng -1 để biểu diễn chưa được phát hiện, rồi đặt:

```text
parent[root] = 0
depth[root] = 0
stack = [root]
order = []
```

Mỗi lần lấy u khỏi stack:

1. Ghi u vào order.
2. Xét các hàng xóm v chưa được phát hiện.
3. Đặt parent[v]=u và depth[v]=depth[u]+1.
4. Đưa v vào stack.

Gán parent trước khi push, không đợi pop. Parent vừa là thông tin cần tính vừa là dấu đã nhận đỉnh vào phép duyệt. Gốc cũng đã có parent=0, nên cạnh ngược về gốc không thể làm nó bị đưa vào stack lần nữa.

Khi ghi một đỉnh vào order, cha của nó đã được xử lý để tạo lần push trước đó. Do đó cha đứng trước con. Suy ra mọi tổ tiên cũng đứng trước mọi hậu duệ.

### Lượt thứ hai: cộng kích thước từ dưới lên

Khởi tạo subtreeSize[u]=1 cho mỗi đỉnh thật. Duyệt order từ cuối về đầu. Với mỗi u khác gốc:

```cpp
subtreeSize[parent[u]] += subtreeSize[u];
```

Mọi con của u đứng sau u trong order, nên được xử lý trước u ở lượt ngược. Khi tới u, kích thước của tất cả các con đã được cộng vào u. Giá trị của u lúc này hoàn chỉnh và có thể truyền lên cha.

Không cộng từ gốc lên đỉnh 0. Đỉnh 0 là dấu không có cha, không thuộc cây.

### Một thứ tự cụ thể với gốc 3

Nếu stack thêm các hàng xóm theo đúng thứ tự cạnh ở ví dụ, có thể được:

```text
order:          3, 6, 7, 1, 2, 5, 4
thu tu nguoc:   4, 5, 2, 1, 7, 6, 3
```

Mọi size ban đầu bằng 1:

| Đỉnh xử lý | Kích thước đã hoàn tất | Cập nhật |
|---:|---:|---|
| 4 | 1 | Cộng vào 2, size[2]=2 |
| 5 | 1 | Cộng vào 2, size[2]=3 |
| 2 | 3 | Cộng vào 1, size[1]=4 |
| 1 | 4 | Cộng vào 3, size[3]=5 |
| 7 | 1 | Cộng vào 6, size[6]=2 |
| 6 | 2 | Cộng vào 3, size[3]=7 |
| 3 | 7 | Gốc không có cha để cộng tiếp |

Một thứ tự khác vẫn cho cùng ba mảng nếu cha luôn đứng trước con. Không yêu cầu vector order trùng duy nhất một dãy mẫu.

### Vì sao không cần khung giữ chỉ số cạnh trong bài này?

Một bản DFS lặp mô phỏng đúng lúc thoát đỉnh thường giữ khung gồm u và cạnh kế tiếp sẽ xét. Nó cần thiết khi kết quả phụ thuộc chính mốc thoát hoặc những sự kiện giữa các lời gọi con.

Ở đây, phép tổng hợp chỉ cần một thứ tự từ con lên cha sau khi đã dựng cây. Vector order và lượt ngược cung cấp đúng điều đó, nên stack đỉnh đơn giản đã đủ.

Không áp dụng nguyên kết luận này cho những thuật toán khác như low link hoặc phát hiện chu trình bằng trạng thái đang hoạt động. Những thuật toán đó có hợp đồng thời điểm xử lý khác.

### Đảo thứ tự BFS cũng có thể dùng cho tổng hợp này

BFS từ gốc cũng đưa cha vào thứ tự trước con. Vì thế có thể dựng parent,depth bằng queue, ghi thứ tự BFS, rồi duyệt ngược để tính subtreeSize.

Lượt ngược không nhất thiết là đúng một thứ tự thoát DFS cụ thể. Điều cần cho phép cộng là **mọi con xong trước cha**. Hãy dùng đúng điều kiện phụ thuộc, thay vì cho rằng cứ ghi một danh sách đỉnh bất kỳ rồi đảo đều được.

Thứ tự số hiệu 1,2,...,n không có bảo đảm cha đứng trước con. Khi gốc là 7, cha của 2 có thể là 7 hoặc một số lớn hơn, nên đảo số hiệu không thay thế order của phép duyệt.

## 7. Bài toán hoàn chỉnh

Cho một cây vô hướng n đỉnh, các đỉnh đánh số từ 1 tới n, và đỉnh r được chọn làm gốc. Hãy tính cha, độ sâu theo số cạnh và kích thước cây con của mọi đỉnh.

Đề bảo đảm đầu vào là một cây đơn, liên thông: không có tự nối, không có cạnh song song, có đúng n-1 cạnh và không có chu trình.

Ràng buộc:

\[
1\le n\le200000,\qquad 1\le r\le n.
\]

### Dữ liệu vào

Dòng đầu chứa n,r. Mỗi dòng trong n-1 dòng tiếp theo chứa u,v, biểu diễn cạnh vô hướng nối u với v. Mọi số hiệu đỉnh thuộc đoạn 1 tới n.

### Dữ liệu ra

In n dòng theo thứ tự đỉnh 1 tới n. Dòng của u chứa:

```text
parent[u] depth[u] subtreeSize[u]
```

Quy ước cha của gốc bằng 0, độ sâu gốc bằng 0. Kích thước cây con tính cả chính đỉnh đó.

### Ví dụ

Dữ liệu vào:

```text
7 3
1 2
1 3
2 4
2 5
3 6
6 7
```

Kết quả:

```text
3 1 4
1 2 3
0 0 7
2 3 1
2 3 1
3 1 2
6 2 1
```

Dòng đầu thuộc đỉnh 1, không phải gốc 3. Gốc không nhất thiết được in trước; thứ tự đầu ra là số hiệu đỉnh, còn order nội bộ chỉ phục vụ tính toán.

### Ví dụ một đỉnh

Dữ liệu vào:

```text
1 1
```

Kết quả:

```text
0 0 1
```

Không có dòng cạnh. Gốc vừa không có cha, vừa không có con; cây con của nó vẫn chứa một đỉnh.

## 8. Cài đặt C++17 bằng hai lượt lặp

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, root;
    cin >> n >> root;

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
    vector<int> pending;
    order.reserve(n);
    pending.reserve(n);

    parent[root] = 0;
    depth[root] = 0;
    pending.push_back(root);

    // Luot 1: xac dinh cha, do sau va thu tu cha truoc con.
    while (!pending.empty()) {
        int u = pending.back();
        pending.pop_back();
        order.push_back(u);

        for (int v : graph[u]) {
            if (parent[v] != -1) {
                continue;
            }
            parent[v] = u;
            depth[v] = depth[u] + 1;
            pending.push_back(v);
        }
    }

    // Moi dinh that dong gop 1 cho chinh no.
    vector<int> subtreeSize(n + 1, 1);

    // Luot 2: moi con hoan tat truoc khi cha truyen len tren.
    for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
        int u = order[i];
        if (parent[u] != 0) {
            subtreeSize[parent[u]] += subtreeSize[u];
        }
    }

    for (int u = 1; u <= n; ++u) {
        cout << parent[u] << ' '
             << depth[u] << ' '
             << subtreeSize[u] << '\n';
    }
    return 0;
}
```

### Dấu chưa thăm khác dấu không có cha

Parent=-1 nghĩa chưa được phát hiện. Parent=0 dành cho gốc đã được phát hiện nhưng không có cha. Parent thuộc 1 tới n biểu diễn cha thật.

Nếu dùng 0 cho cả chưa thăm và cha của gốc rồi kiểm tra `parent[v]==0`, cạnh từ con về gốc có thể coi gốc chưa thăm và ghi đè parent của gốc. Mã dùng hai dấu khác nhau để tránh sự nhầm lẫn đó.

Vector subtreeSize có một ô 0 vì cách cấp phát n+1 phần tử, nhưng ô này không thuộc dữ liệu thật và không được cộng kết quả của gốc vào. Kết quả chỉ xuất các chỉ số 1 tới n.

### Tránh số không dấu trong vòng duyệt ngược

`order.size()` có kiểu không dấu. Một vòng viết theo kiểu `i >= 0` với i cũng không dấu sẽ không dừng theo cách mong muốn khi i giảm dưới 0.

Mã ép kích thước sang int trước khi trừ 1. Theo n<=200000, chỉ số này vừa int. Điều kiện i>=0 vì vậy kiểm tra đúng khi đã đi qua đầu vector.

Không dùng điều kiện i>0 rồi vô tình bỏ đỉnh đầu order nếu cần xử lý cả gốc cho những phép tổng hợp khác. Mã duyệt đầy đủ, chỉ bỏ thao tác cộng lên cha khi u là gốc.

### Vì sao kiểm tra parent[v] dù đầu vào là cây?

Trong cây, có thể bỏ đúng hàng xóm là cha của u rồi nhận các hàng xóm còn lại làm con, vì không có cạnh nối chéo. Đoạn đệ quy ở phần 5 dùng cách đó.

Mã lặp dùng parent=-1 làm dấu phát hiện để quy tắc mỗi đỉnh push một lần được thể hiện trực tiếp. Hai cách đều cho cùng quan hệ trên một cây thật.

Nếu đưa một đồ thị có chu trình vào, điều kiện parent giúp tránh lặp vô hạn và dựng một cây duyệt của vùng tới được. Điều đó **không** biến các subtreeSize thành mô tả mọi kết nối của đồ thị gốc, và cũng không phải một bước xác nhận đầu vào là cây.

Nếu dữ liệu không liên thông, chỉ vùng của root được duyệt, còn một số parent vẫn -1. Mã chính dựa vào bảo đảm liên thông để mọi đỉnh được xử lý trước khi xuất kết quả. Muốn nhận dữ liệu tổng quát phải thêm bước kiểm tra hoặc thiết kế lại yêu cầu, không coi các số mặc định là kết quả hợp lệ.

## 9. Vì sao thuật toán đúng?

### Lượt một nhận mọi đỉnh đúng một lần

Gốc được gán parent=0 trước khi push. Mỗi đỉnh khác chỉ được push khi parent=-1, và parent được đổi ngay lúc đó. Vì vậy không có đỉnh được push lần thứ hai.

Cây liên thông nên từ gốc có đường tới mọi đỉnh. Khi xử lý các đỉnh theo cạnh của đường này, lượt duyệt sẽ phát hiện mọi đỉnh. Order có đúng n phần tử.

### Cha và độ sâu đúng theo gốc

Gốc có cha và độ sâu đúng theo quy ước. Khi phát hiện v từ u, v chưa được phát hiện và cạnh u-v nằm trên đường duy nhất từ gốc tới v. Nếu có một đường khác vào v không qua cạnh này, cây sẽ có hai đường đơn nối các đỉnh, trái giả thiết.

Do đó cha của v là u. Nối cạnh u-v vào đường tới u tăng số cạnh đúng một, nên depth[v]=depth[u]+1 là đúng. Quy nạp theo thời điểm phát hiện cho kết quả đúng ở mọi đỉnh.

### Order đủ điều kiện cho lượt tổng hợp

Cha u được lấy ra và ghi vào order trước khi nó tạo các lần push cho con. Một con v chỉ được ghi khi nó được pop sau đó. Vì thế u đứng trước v.

Tính chất truyền dọc các quan hệ cha–con cho mọi tổ tiên trước mọi hậu duệ. Khi đảo order, mọi cây con cần thiết của u đã được tổng hợp trước lúc u truyền kết quả lên cha.

### Kích thước đúng theo quy nạp từ dưới lên

Mỗi đỉnh khởi tạo 1 để tính chính nó. Một lá không nhận đóng góp từ con, giữ đúng giá trị 1.

Giả sử khi tới u, các con v đã có kích thước đúng. Mỗi con được xử lý một lần và cộng đúng subtreeSize[v] vào u. Các cây con rời nhau và cùng với u phủ toàn bộ cây con u, nên giá trị cuối là:

\[
1+\sum_{v\text{ là con của }u}\operatorname{subtreeSize}[v].
\]

Đó là số đỉnh cần tính. U chỉ truyền kết quả sau khi mọi con đã xong, nên không truyền một giá trị dở dang. Gốc nhận đủ đóng góp và kết thúc với n.

Ba mảng đã đúng trước vòng xuất; in theo số hiệu không làm thay đổi dữ liệu hoặc ý nghĩa của chúng.

## 10. Thời gian, bộ nhớ và kiểu số

Cây có n-1 cạnh, được lưu thành 2(n-1) mục kề. Lượt một xét mỗi mục một lần và push, pop mỗi đỉnh một lần. Lượt ngược và vòng xuất đều xử lý n đỉnh.

Tổng thời gian:

\[
O(n).
\]

Danh sách kề, parent,depth,subtreeSize,order và pending đều dùng O(n) bộ nhớ. Tổng bộ nhớ O(n).

Stack pending trong mã chứa các đỉnh đang chờ, không phải toàn bộ chuỗi lời gọi như bản DFS đệ quy. Nó có thể lớn theo n trên cây hình sao do push nhiều con cùng lúc. Trên một chuỗi đi từ một đầu, pending có thể chỉ giữ rất ít đỉnh, nhưng order vẫn có n phần tử. Cận bộ nhớ tổng vẫn O(n) cho mọi hình dạng cây.

Parent và các chỉ số không vượt n, depth không vượt n-1, mỗi subtreeSize không vượt n. Theo n<=200000, int chứa được các giá trị bài yêu cầu.

Nếu tính tổng mọi subtreeSize, số cặp đỉnh hoặc tổng trọng số mở rộng, kết quả có thể lớn theo n^2 hoặc lớn hơn n. Những biến tổng đó có thể cần long long dù từng subtreeSize vẫn vừa int. Không suy kiểu của một biểu thức tổng từ kiểu đủ dùng cho từng phần tử riêng lẻ.
## 11. Dùng kích thước cây con để hiểu việc tách cây

### Bỏ một cạnh cha–con

Xét v khác gốc, với u=parent[v]. Bỏ cạnh u-v chia cây thành đúng hai thành phần:

- Phía chứa v có subtreeSize[v] đỉnh.
- Phía còn lại có n-subtreeSize[v] đỉnh.

Lý do là mọi đường từ một đỉnh trong cây con v tới bên ngoài đều phải qua cạnh v-u. Nếu có một cạnh khác nối hai phía, cây đã có đường thay thế và xuất hiện chu trình.

Do đó sau tiền xử lý, một truy vấn số đỉnh hai phía khi bỏ một cạnh được trả O(1), miễn đã xác định đầu nào là con theo gốc đang dùng.

Nếu đề đưa cạnh dưới dạng hai đầu a,b không theo thứ tự cha–con, kiểm tra parent[a]==b hoặc parent[b]==a để chọn đúng phía cây con. Không mặc định số hiệu nhỏ hơn là cha.

### Đếm số cặp bị mất đường nối sau khi bỏ cạnh

Đặt k=subtreeSize[v]. Có k cách chọn một đỉnh ở phía con và n-k cách chọn một đỉnh ở phía còn lại. Số cặp đỉnh không thứ tự bị tách là:

\[
k(n-k).
\]

Không chia thêm cho 2: mỗi cặp đã được tính một lần bằng việc chọn một đỉnh từ mỗi phía phân biệt. Nếu đề đếm cặp có thứ tự (x,y), kết quả là 2k(n-k).

Với n=200000, tích có thể tới 10^10. Trong C++, có thể tính bằng `1LL * k * (n - k)` để phép nhân được thực hiện ở kiểu long long. Gán một tích int đã tràn vào long long sau đó không sửa được kết quả.

### Bỏ một đỉnh

Bỏ u và mọi cạnh kề nó. Những cây con trực tiếp v của u trở thành các thành phần riêng, kích thước subtreeSize[v]. Nếu u không phải gốc, còn thêm một phía cha có:

\[
n-\operatorname{subtreeSize}[u]
\]

đỉnh. Với gốc, phía cha có kích thước 0 và không được đếm như một thành phần thật.

Các kích thước của những phía không rỗng cộng lại bằng n-1. Đây là nền tảng cho nhiều bài chọn đỉnh cân bằng các nhánh, nhưng tiêu chí tối ưu cụ thể phải do đề quy định.

Không chỉ nhìn subtreeSize[u] rồi coi phần dưới u là một thành phần duy nhất sau khi xóa u: nếu u có nhiều con, chính u từng nối các cây con với nhau, nên chúng tách riêng khi u mất.

## 12. Cùng thứ tự xử lý, nhiều phép tổng hợp khác nhau

Order ngược cho một lịch xử lý từ con lên cha. Có thể thay phép đếm đỉnh bằng những dữ liệu khác nếu bài có phụ thuộc cùng chiều.

### Tổng giá trị trong cây con

Đỉnh u có giá trị a[u]. Khởi tạo sum[u]=a[u], rồi với mọi đỉnh khác gốc trong order ngược:

```cpp
sum[parent[u]] += sum[u];
```

Kết quả sum[u] là tổng giá trị của các đỉnh trong cây con u. Giá trị a có thể âm nếu chỉ tính tổng; không cần bỏ số âm hoặc đổi chúng thành 0.

Tổng gốc có thể lớn theo tổng n giá trị. Dùng kiểu số theo ràng buộc đó. Không giữ sum là int chỉ vì subtreeSize trong bài cơ bản dùng int.

### Đếm đỉnh thỏa một tính chất

Nếu mỗi đỉnh có cờ marked[u], đặt count[u]=1 khi cờ đúng, ngược lại bằng 0. Cộng từ con lên cha như trên sẽ cho số đỉnh có cờ trong mỗi cây con.

Kích thước cây con chính là trường hợp mọi đỉnh đều có đóng góp 1. Cách khởi tạo biểu diễn dữ liệu cục bộ, còn lịch xử lý bảo đảm dữ liệu từ hậu duệ được gộp đúng lúc.

### Chiều cao

Khởi tạo height[u]=0. Khi xử lý một đỉnh con u đã xong, cập nhật:

```cpp
height[parent[u]] = max(height[parent[u]], height[u] + 1);
```

chỉ khi u không phải gốc. Một lá giữ chiều cao 0. Không cộng chiều cao mọi con vì chiều cao chỉ lấy nhánh xa nhất, khác kích thước cần cộng mọi nhánh rời nhau.

### Không phải mọi DP đều chỉ có một số và một phép cộng

Bài chọn tập đỉnh có điều kiện kề nhau có thể cần nhiều trạng thái cho mỗi u, chẳng hạn chọn u hoặc không chọn u. Order ngược vẫn có thể là lịch hợp lệ, nhưng công thức kết hợp phải phân tích riêng.

Nếu kết quả tại u còn cần thông tin từ phía cha hoặc phần ngoài cây con, một lượt từ dưới lên chưa đủ. Có thể cần thêm lượt từ trên xuống hoặc kỹ thuật đổi gốc. Không dùng size của cây con để đại diện toàn bộ phần còn lại mà bỏ mất điều kiện của bài.

## 13. Quan hệ tổ tiên và thông tin chưa được lưu

### Đi theo parent để trả lời truy vấn đơn giản

Muốn liệt kê đường từ u về gốc, lần theo parent tới khi gặp 0. Đường đang thu có hướng từ u lên gốc; nếu cần chiều từ gốc tới u, đảo dãy.

Số lần đi cha đúng bằng depth[u]. Nếu phải in cả đường, số đỉnh bằng depth[u]+1. Một truy vấn in đường không thể có thời gian O(1) chỉ vì đã biết parent.

Muốn kiểm tra a có là tổ tiên của b hay không, có thể đi từ b lên theo parent tới gốc và xem có gặp a. Cách này có cận O(n) mỗi truy vấn trên một chuỗi. Nếu có rất nhiều truy vấn, cần thêm tiền xử lý thích hợp như thời điểm DFS hoặc bảng tổ tiên, tùy loại câu hỏi.

Depth[a]<=depth[b] chỉ là điều kiện cần để a có thể là tổ tiên, không đủ. So sánh subtreeSize cũng không xác định được quan hệ hai đỉnh nằm ở nhánh nào.

### Kích thước không phải danh sách đỉnh

Biết subtreeSize[u]=k không có nghĩa các đỉnh trong cây con có số hiệu u,u+1,...,u+k-1. Số hiệu là nhãn đầu vào, không phản ánh vị trí trong cây.

Muốn biểu diễn cây con bằng một đoạn liên tiếp của thứ tự duyệt, phải xây và dùng một quy ước thứ tự có tính chất đó, chẳng hạn thứ tự vào của DFS thực hiện trọn một nhánh trước nhánh tiếp theo.

Điều kiện cha trước con mà bài dùng là đủ cho tính size, nhưng **một thứ tự bất kỳ** thỏa điều kiện đó chưa chắc có các cây con liên tiếp. Ví dụ BFS của cây có các cạnh 1-2,1-3,2-4 có thể cho [1,2,3,4]. Cây con của 2 là {2,4}, không nằm liên tiếp trong thứ tự này.

Đừng mở rộng công thức `đoạn bắt đầu ở vị trí u và dài size[u]` sang mọi vector order chỉ vì việc cộng ngược vẫn đúng. Mỗi ứng dụng của thứ tự cần đúng tính chất riêng của nó.

### Độ sâu từ gốc không cho ngay khoảng cách mọi cặp

Depth[u]+depth[v] là độ dài của cách đi u lên gốc rồi xuống v. Cách đó có thể lặp đoạn chung phía trên điểm gặp của hai nhánh.

Nếu có tổ tiên chung gần nhất a, khoảng cách theo số cạnh là:

\[
\operatorname{depth}[u]+\operatorname{depth}[v]
-2\operatorname{depth}[a].
\]

Bài cơ bản chưa tiền xử lý truy vấn LCA nhanh. Parent và depth là dữ liệu đầu vào để xây những thuật toán đó, không có nghĩa đã trả được mọi truy vấn khoảng cách trong O(1).

## 14. Đổi gốc làm thay đổi những gì?

Cùng một cây vô hướng, gốc mới r' xác định lại đường tới gốc của mỗi đỉnh. Parent,depth và subtreeSize phải được hiểu theo cùng một gốc.

Với ví dụ ban đầu:

| Đại lượng | Gốc 1 | Gốc 3 |
|---|---:|---:|
| Parent[1] | 0 | 3 |
| Parent[3] | 1 | 0 |
| Depth[4] | 2 | 3 |
| SubtreeSize[1] | 7 | 4 |
| SubtreeSize[3] | 3 | 7 |

Cạnh 1-3 không đổi nhưng hướng cha–con của nó đảo. Các đỉnh 2,4,5 vẫn nằm dưới 1, nên subtreeSize[2] không đổi trong lần đổi gốc này.

### Chỉ sửa biến root không sửa được các mảng

Nếu đã tính với root=1, thay giá trị biến root thành 3 rồi in lại parent và size cũ không gốc hóa lại cây. Dữ liệu vẫn thuộc cách nhìn cũ.

Với một vài lần đổi gốc và giới hạn cho phép, có thể chạy lại phép duyệt O(n) mỗi lần. Nếu gốc đổi rất nhiều trong truy vấn, cần khai thác quan hệ giữa các lần đổi hoặc tiền xử lý thêm; chạy lại q lần có thể tới O(nq).

Không sửa parent của riêng gốc mới rồi giữ các liên kết còn lại: có thể tạo vòng parent hoặc để nhiều đỉnh không đi về cùng một gốc. Tất cả dữ liệu phải giữ nhất quán với cấu trúc mới.

### Chuyển gốc qua một cạnh kề

Giả sử gốc hiện tại là u và v là một con trực tiếp của u. Đặt k=subtreeSize[v]. Chuyển gốc từ u sang v:

- V trở thành gốc, cây con của v có n đỉnh.
- U trở thành con của v, cây con của u có n-k đỉnh.
- Hướng cạnh u-v đảo; những cạnh khác giữ hướng cha–con như trước trong lần chuyển qua cạnh này.

Những quan hệ bổ sung giúp xây các kỹ thuật đổi gốc, nhưng không cho phép lấy size của gốc cũ cộng tùy ý vào mọi đỉnh. Cần xác định phần nào nằm phía nào của cạnh được vượt qua.

Trong bài được giao chỉ có một gốc cố định. Quy trình hai lượt đủ tính toàn bộ dữ liệu, không cần đưa kỹ thuật đổi gốc vào mã chính.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Mặc định root=1 dù đầu vào cho r khác | Cha,độ sâu,size thuộc gốc sai | Khởi tạo và bắt đầu tại đúng r |
| Dùng cùng dấu cho chưa thăm và gốc không có cha | Có thể phát hiện lại, ghi đè cha gốc | Phân biệt parent=-1 và parent[root]=0 |
| Gán cha sau khi pop mà không đánh dấu lúc push | Mã tổng quát có thể đưa trùng công việc | Đánh dấu ngay lúc nhận một đỉnh |
| Cộng size của con ngay khi mới phát hiện | Chưa có kết quả của các cháu | Cộng khi con hoàn tất hoặc xử lý order ngược |
| Khởi tạo size=0 rồi quên tính chính đỉnh | Mọi cây con bị thiếu đóng góp | Khởi tạo 1 hoặc cộng 1 rõ ràng trong công thức |
| Cộng cả cây con của cha vào con bằng cùng công thức | Đếm sai hoặc tạo phụ thuộc vòng | Xác định đúng tập con và chiều chuyển |
| Cộng kết quả của root vào chỉ số 0 | Dùng dấu không có cha như đỉnh thật | Bỏ thao tác truyền lên ở gốc |
| Đảo thứ tự số hiệu thay thứ tự duyệt | Có cha chưa nhận hết kết quả con | Dùng order có cha đứng trước con |
| Vòng i>=0 với i không dấu | Có thể không dừng khi giảm qua 0 | Dùng chỉ số có dấu phù hợp giới hạn |
| Chỉ duyệt ngược tới i>0 | Bỏ sự kiện xử lý phần tử đầu | Duyệt đủ, tách riêng việc gốc không truyền tiếp |
| Coi bậc là số con ở mọi đỉnh | Đếm thừa một cạnh cha ở đỉnh không phải gốc | Số con bằng bậc trừ 1, riêng gốc bằng bậc |
| Coi gốc bậc 1 là lá không có con | Size gốc có thể bị đặt nhầm bằng 1 | Dùng định nghĩa con theo gốc |
| So độ sâu để khẳng định tổ tiên | Có thể chọn một đỉnh ở nhánh khác | Kiểm tra chuỗi cha hoặc dữ liệu tổ tiên phù hợp |
| Dùng depth cho tổng trọng số | Sai khi cạnh không cùng giá 1 | Lưu số cạnh và tổng trọng số riêng |
| Dùng BFS của đồ thị có chu trình rồi áp nghĩa cây con toàn đồ thị | Dữ liệu chỉ mô tả cây duyệt | Xác nhận đầu vào là cây hoặc giữ đúng phạm vi cây duyệt |
| Một tổng nhiều size dùng int | Có thể vượt n dù từng phần tử không vượt n | Tính cận của biểu thức tổng và dùng kiểu rộng |
| Đổi root nhưng tái dùng toàn bộ mảng cũ | Các dữ liệu không còn cùng một gốc | Tính lại hoặc có phương pháp đổi gốc được chứng minh |

Một cách tách lỗi hiệu quả là kiểm tra parent và depth trước, rồi mới kiểm tra subtreeSize. Nếu quan hệ cha sai, một vòng cộng ngược hoàn toàn đúng vẫn cho kích thước của cấu trúc sai đó.

Không thêm một visited riêng nếu parent=-1 đã làm đúng vai trò đánh dấu và không có mục tiêu khác cần nó. Nếu dùng cả hai, phải giữ chúng nhất quán để tránh một đỉnh được coi là đã thăm trong mảng này nhưng chưa thăm trong mảng kia.

## 16. Bộ ca tự kiểm thử

Các ca đều là cây thật và độc lập.

| Ca | Dữ liệu | Điều cần đối chiếu |
|---|---|---|
| Một đỉnh | n=1,r=1 | Parent=0, depth=0, size=1 |
| Hai đỉnh | Một cạnh 1-2, thử cả hai gốc | Gốc size=2, đỉnh còn lại size=1 |
| Chuỗi, gốc ở một đầu | 1-2-...-n, r=1 | Depth tăng 0 tới n-1, size giảm n tới 1 |
| Chuỗi, gốc ở giữa | Cùng chuỗi, r nằm giữa | Hai nhánh đi ra từ gốc, size gốc vẫn n |
| Hình sao, gốc ở tâm | Tâm nối mọi lá | Tâm có n-1 con, mỗi lá size=1 |
| Hình sao, gốc ở lá | R là một lá của hình sao | R có một con là tâm, size[R]=n |
| Hai nhánh sâu | Nhiều con tại các mức khác nhau | Cộng đủ nhánh, không chỉ cộng nhánh cuối |
| Nhãn bị hoán vị | Cha có thể có số hiệu lớn hơn con | Không phụ thuộc thứ tự số hiệu |
| Gốc không phải 1 | Ví dụ n=7,r=3 | Mọi mảng thuộc đúng gốc |
| Cây chuỗi 200000 đỉnh | Gốc ở đầu hoặc giữa | Không dựa vào độ sâu đệ quy |
| Cây sao 200000 đỉnh | Nhiều đỉnh chờ trong stack | Bộ nhớ pending và xử lý nhiều con |

### Ca hình sao với gốc ở một lá

Dữ liệu vào:

```text
5 2
1 2
1 3
1 4
1 5
```

Kết quả:

```text
2 1 4
0 0 5
1 2 1
1 2 1
1 2 1
```

Đỉnh 2 có bậc 1 nhưng là gốc, có con là 1 và cây con kích thước 5. Tâm 1 có cha 2, ba con là 3,4,5 và cây con kích thước 4.

Ca này làm lộ việc lấy lá theo bậc mà quên ngoại lệ gốc, hoặc mặc định tâm của hình sao phải là gốc.

### Ca chuỗi với gốc ở giữa

Dữ liệu vào:

```text
5 3
1 2
2 3
3 4
4 5
```

Kết quả:

```text
2 2 1
3 1 2
0 0 5
3 1 2
4 2 1
```

Hai đỉnh cùng độ sâu 2 là 1 và 5 thuộc hai nhánh khác nhau. Đỉnh 2 ở độ sâu 1 là tổ tiên của 1 nhưng không phải tổ tiên của 5.

### Đối chiếu cha và độ sâu

Trên cây nhỏ, chạy BFS từ đúng r để tìm khoảng cách theo số cạnh, rồi so với depth. Mỗi đỉnh u khác gốc phải có đúng một hàng xóm với độ sâu nhỏ hơn u đúng 1; hàng xóm đó phải bằng parent[u].

Với gốc, kiểm tra parent=0 và depth=0. Lần theo cha từ mọi đỉnh phải về r sau đúng depth[u] bước, không đi qua một chỉ số ngoài phạm vi trước khi tới r.

Nếu r thay đổi, chạy lại tham chiếu từ gốc mới. Không so kết quả của hai gốc khác nhau như thể parent và subtreeSize phải giữ nguyên.

### Đối chiếu kích thước bằng việc cắt cạnh

Với mỗi u khác gốc trên cây nhỏ:

1. Bỏ cạnh nối u với parent[u] khỏi phép duyệt tham chiếu.
2. BFS hoặc DFS từ u trên các cạnh còn lại.
3. Đếm số đỉnh nhận được và so với subtreeSize[u].

Với gốc, kiểm tra trực tiếp size=n. Cách đối chiếu này dùng định nghĩa một phía của cạnh cây, không dùng lại chính phép cộng order ngược đang được kiểm tra.

Mỗi lần đếm có thể mất O(n), lặp cho mọi u thành O(n^2), chỉ phù hợp dữ liệu nhỏ. Lời giải chính vẫn giữ O(n) bằng việc chia sẻ kết quả từ các cây con.

Để tạo cây tham chiếu, có thể bắt đầu một đỉnh rồi lần lượt gắn mỗi đỉnh mới bằng một cạnh tới một đỉnh đã có. Hoán vị nhãn sau khi tạo và chọn r tùy ý để tránh kiểm tra chỉ trên trường hợp cha luôn có số hiệu nhỏ hơn con.

### Bất biến giúp phát hiện lỗi

Sau khi tính xong:

- Order có đúng n phần tử và mỗi đỉnh xuất hiện một lần.
- Chỉ gốc có parent=0; mọi đỉnh khác có một cha thật kề nó.
- Mọi con v có depth[v]=depth[parent[v]]+1.
- Size[root]=n và mọi size nằm trong đoạn 1 tới n.
- Với mọi u, size[u]=1 cộng tổng size của các con trực tiếp.
- Tổng số con trực tiếp của mọi đỉnh bằng n-1.

Một quan hệ tổng bổ sung là:

\[
\sum_{u=1}^{n}\operatorname{subtreeSize}[u]
=\sum_{v=1}^{n}(\operatorname{depth}[v]+1).
\]

Mỗi v được tính vào size của chính nó và mọi tổ tiên, tổng cộng depth[v]+1 lần. Đếm các cặp tổ tiên–hậu duệ theo hai phía cho cùng kết quả.

Cả hai tổng có thể cỡ n(n+1)/2 trên một chuỗi, cần long long khi tự tính bất biến. Không để phép kiểm tra phụ tự tràn rồi hiểu nhầm lời giải chính sai.

Các điều kiện này hỗ trợ định vị lỗi, nhưng không dùng riêng một điều kiện để kết luận mọi dữ liệu đúng. Chẳng hạn size[root]=n vẫn có thể đúng trong một cấu trúc cha không khớp gốc cần dùng. Cần kiểm tra cả quan hệ cha, độ sâu và cách chia cây con.

### Tính bất biến khi đổi cách lưu cạnh

Đảo thứ tự hai đầu của một cạnh vô hướng không làm đổi kết quả. Hoán vị thứ tự các dòng cạnh cũng không làm đổi parent,depth,size nếu cây và gốc giữ nguyên, dù order nội bộ có thể đổi.

Nếu hoán vị nhãn đỉnh, ánh xạ lại cả gốc và mọi cạnh. Các kết quả phải tương ứng theo nhãn mới, không nhất thiết giữ nguyên từng dòng số theo vị trí cũ.

Cây vẫn phải có đúng cấu trúc hợp lệ. Thêm một cạnh tạo chu trình không phải một phép biến đổi giữ hợp đồng bài; không dùng nó để yêu cầu ba mảng còn mang nguyên ý nghĩa cây gốc hóa của đầu vào cũ.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Gốc hóa có làm thay các cạnh của cây không?

Không. Nó xác định một quan hệ cha–con dựa trên đường duy nhất tới gốc. Đổi gốc có thể đổi cha, độ sâu và cây con nhưng không đổi các đường vô hướng vốn có.

### Câu 2. Tại sao mỗi đỉnh khác gốc có đúng một cha?

Vì từ gốc tới đỉnh có duy nhất một đường đơn. Đỉnh đứng ngay trước nó trên đường đó được xác định duy nhất. Nếu có hai lựa chọn tạo hai đường khác nhau, đồ thị không còn là cây.

### Câu 3. Độ sâu gốc bằng 0 hay 1?

Trong bài, độ sâu đếm cạnh từ gốc, nên bằng 0. Có đề gọi mức đầu tiên là 1; khi đó cần đổi quy ước đầu ra rõ ràng, không trộn hai cách trong cùng công thức.

### Câu 4. Kích thước cây con có tính chính u không?

Có. Công thức bắt đầu từ 1 cho u rồi cộng các con. Số hậu duệ không tính u là subtreeSize[u]-1.

### Câu 5. Vì sao cha tính từ trên xuống còn size phải gộp từ dưới lên?

Cha và độ sâu của con phụ thuộc vị trí của cha. Kích thước của cha lại cần kích thước hoàn chỉnh của mọi con. Hai dữ liệu có chiều phụ thuộc khác nhau, nên không cộng size ngay lần phát hiện con.

### Câu 6. Đảo bất kỳ danh sách đỉnh nào cũng tính được size không?

Không. Danh sách phải bảo đảm cha đứng trước mọi con. Đảo order của phép duyệt đáp ứng điều kiện đó; đảo thứ tự số hiệu bất kỳ không có cùng bảo đảm.

### Câu 7. Gốc có bậc 1 có phải lá kích thước 1 không?

Không khi n>1. Nó có một con và cây con của gốc là toàn bộ n đỉnh. Lá trong cây gốc hóa là đỉnh không có con, không phải mọi đỉnh bậc 1 mà bỏ qua vai trò gốc.

### Câu 8. Vì sao dùng parent=-1 cho chưa thăm và 0 cho gốc?

Để gốc đã được nhận vào phép duyệt không bị coi là chưa thăm khi một con xét cạnh quay về. Hai dấu biểu diễn hai trạng thái khác nhau, còn các giá trị 1 tới n là cha thật.

### Câu 9. Nếu cắt cạnh cha–con u-v, vì sao một phía có size[v] đỉnh?

Vì cây con v nối với phần ngoài qua đúng cạnh đó. Đường thay thế sẽ tạo chu trình, nên sau khi cắt, chính tập cây con v trở thành một thành phần riêng.

### Câu 10. Size của mọi đỉnh có luôn vừa int thì tổng các size cũng vừa int không?

Không. Từng size không vượt n, nhưng tổng có thể tới n(n+1)/2 trên chuỗi. Phải chọn kiểu theo biểu thức cần tính, không theo từng phần tử riêng.

### Câu 11. Có thể dùng một lần duyệt có visited trên đồ thị có chu trình rồi giữ nguyên mọi ý nghĩa không?

Không. Nó có thể dựng một cây duyệt, nhưng subtreeSize chỉ nói về cây đó, không mô tả toàn bộ kết nối của đồ thị gốc. Những công thức cắt cạnh trong bài dựa vào đầu vào thật sự là cây.

### Câu 12. Chỉ đổi biến root có đủ trả kết quả theo gốc mới không?

Không. Parent,depth và size đã được tính theo gốc cũ. Cần chạy lại hoặc dùng một phương pháp đổi gốc được chứng minh để giữ các dữ liệu nhất quán.

Gốc hóa cây làm rõ hướng phụ thuộc của từng phép tính. Ghi cha và độ sâu khi đi xuống, rồi xử lý các cây con trước cha để tổng hợp kích thước. Với quy ước gốc, dấu chưa thăm và thứ tự xử lý thống nhất, ba mảng cơ bản này được tính tuyến tính và có thể dùng làm nền cho các bài truy vấn hoặc quy hoạch động tiếp theo.