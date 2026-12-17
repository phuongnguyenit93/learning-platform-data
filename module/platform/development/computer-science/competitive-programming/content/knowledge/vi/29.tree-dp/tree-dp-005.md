# Tính đóng góp của cạnh hoặc đỉnh vào tổng toàn cây

Một bài yêu cầu tổng khoảng cách giữa mọi cặp đỉnh có tới O(n^2) cặp. Trên cây, không nhất thiết phải xét từng cặp riêng: mỗi cặp có duy nhất một đường, nên có thể đổi sang câu hỏi một cạnh hoặc một đỉnh xuất hiện trên bao nhiêu đường.

Ý tưởng đóng góp là:

```text
tổng theo các đường
    -> tổng theo những đối tượng nằm trên đường
    -> giá trị của đối tượng nhân số đường dùng nó
```

Với cạnh cha–con có một phía gồm s đỉnh, số cặp đỉnh không thứ tự dùng cạnh đó bằng s(n-s). Vì thế tổng khoảng cách trên cây có trọng số là tổng các lượng w*s(n-s) theo cạnh.

Với một đỉnh u, xóa nó chia cây thành nhiều nhánh. Đường giữa hai đỉnh khác u đi qua u khi hai đầu thuộc hai nhánh khác nhau. Đếm các cặp nhánh này, rồi cộng các cặp có một đầu chính là u nếu đề tính cả đầu mút, sẽ cho đóng góp theo đỉnh.

Bài học xây dựng lời giải O(n) xuất cả tổng khoảng cách, số đường qua từng cạnh và số đường chứa từng đỉnh. Trọng tâm là giữ đúng quy ước cặp có thứ tự hay không, có tính đầu mút hay không và kiểu số của tổng cuối cùng.

## 1. Quy ước trước khi đếm

Phần chính xét cây vô hướng đơn, liên thông có n>=1 đỉnh. Mỗi cạnh có trọng số không âm w. Khoảng cách d(x,y) là tổng trọng số trên đường duy nhất nối x,y.

Tập cặp được xét là:

\[
\{\{x,y\}:1\le x<y\le n\}.
\]

Đó là các cặp đỉnh **khác nhau, không thứ tự**. Mỗi cặp chỉ xuất hiện một lần; không có cặp x=x.

Tổng cần tính:

\[
S=\sum_{1\le x<y\le n}d(x,y).
\]

Đối với một đỉnh u, bài chính đếm những cặp mà đường chứa u, **tính cả khi u là đầu mút**. Đây là một quy ước riêng cần nêu rõ: số đường đi qua u ở bên trong và số đường có chứa u kể cả đầu mút là hai đại lượng khác nhau.

### Những biến thể làm thay hệ số

| Quy tắc | Ảnh hưởng |
|---|---|
| Cặp khác nhau, không thứ tự | Dùng công thức của bài chính |
| Cặp khác nhau, có thứ tự (x,y) | Mỗi đường hai chiều được đếm hai lần |
| Thêm cặp x=x | Khoảng cách thêm 0; số đường chứa đỉnh u thêm đường rỗng {u} |
| Đỉnh chỉ tính khi nằm giữa hai đầu | Không cộng các cặp có một đầu là chính u |

Không tự nhân hoặc chia 2 theo cảm giác. Xác định rõ một lựa chọn x ở phía này, y ở phía kia đã biểu diễn một cặp không thứ tự đúng một lần hay vẫn còn đếm lặp.

### Cây một đỉnh

Có 0 cặp đỉnh khác nhau. Tổng khoảng cách bằng 0, không có cạnh và số cặp đường chứa đỉnh duy nhất bằng 0 theo bài chính.

Điều này khác kích thước cây con, vốn bằng 1. Một đỉnh tồn tại không có nghĩa có một cặp đỉnh khác nhau để tạo đường qua nó.

## 2. Đổi thứ tự cộng để lấy đóng góp cạnh

Gọi P(x,y) là tập cạnh trên đường x tới y. Ta có:

\[
d(x,y)=\sum_{e\in P(x,y)}w(e).
\]

Do đó:

\[
S=\sum_{x<y}\sum_{e\in P(x,y)}w(e)
 =\sum_{e\in E}w(e)\cdot N_e,
\]

trong đó N_e là số cặp x<y có đường dùng cạnh e.

Đây là đổi thứ tự của một tổng hữu hạn. Không cần các đường độc lập hay không giao nhau. Một cặp có thể đóng góp vào nhiều cạnh khác nhau vì khoảng cách của nó vốn là tổng của những cạnh ấy.

Phần còn lại là tính N_e mà không duyệt mọi cặp.

### Bỏ một cạnh chia cây thành đúng hai phía

Bỏ cạnh e, cây tách thành hai thành phần A,B. Gọi |A|=s, |B|=n-s.

Đường x-y dùng e khi và chỉ khi một đầu nằm trong A, đầu kia nằm trong B:

- Nếu hai đầu khác phía, mọi đường nối chúng phải qua e vì không còn cạnh thay thế.
- Nếu hai đầu cùng phía, đường duy nhất nằm trong thành phần đó và không dùng e.

Vì thế:

\[
N_e=s(n-s).
\]

Mỗi cặp được tạo bằng cách chọn một đỉnh từ A và một từ B, đã xác định một cặp không thứ tự duy nhất. Không chia thêm 2.

### Đóng góp vào tổng khoảng cách

Cạnh e có trọng số w đóng góp:

\[
w\cdot s(n-s).
\]

Số cặp N_e phụ thuộc cấu trúc hai phía, không phụ thuộc w. Nếu w=0, cạnh vẫn nằm trên những đường tương ứng nhưng đóng góp 0 vào tổng khoảng cách.

Không bỏ cạnh 0 khỏi cây khi tính cấu trúc: nó vẫn là liên kết duy nhất giữa hai phía và có thể ảnh hưởng các đường qua những cạnh hoặc đỉnh khác.

## 3. Dùng kích thước cây con để lấy s cho mọi cạnh

Root cây tại 1, tính parent[u] và subtreeSize[u], gồm chính u. Với mỗi u khác gốc, cạnh parent[u]-u có một phía chính là cây con u:

\[
s=\operatorname{subtreeSize}[u].
\]

Do đó:

\[
N_{\operatorname{parent}[u]-u}
=\operatorname{subtreeSize}[u]
 \bigl(n-\operatorname{subtreeSize}[u]\bigr).
\]

Mỗi cạnh xuất hiện đúng một lần dưới dạng cạnh cha của một đỉnh khác gốc. Không cộng lại nó từ cả hai đầu trong danh sách kề vô hướng.

### Tính size từ dưới lên

Ghi một thứ tự duyệt mà cha đứng trước con. Khởi tạo size[u]=1 cho mọi đỉnh. Duyệt ngược thứ tự, cộng size[u] vào size[parent[u]] nếu u không phải gốc.

Khi u được cộng lên, mọi con của u đã xử lý trước nên size[u] hoàn chỉnh. Cách lặp tránh độ sâu đệ quy n trên cây chuỗi.

Lưu parentEdge[u] để ghi N_e theo đúng id cạnh đầu vào. Nếu chỉ cần tổng S, có thể cộng ngay bằng trọng số cạnh cha; nếu cần xuất riêng từng cạnh thì id giúp không nhầm thứ tự.

### Vì sao kết quả không phụ thuộc gốc?

Đổi gốc có thể đổi đầu nào được coi là con. Với cùng một cạnh vật lý, s có thể đổi thành n-s, nhưng tích s(n-s) giữ nguyên.

Gốc chỉ giúp tính kích thước hai phía hiệu quả. Nó không thay tập cặp, đường vô hướng hoặc đóng góp của cạnh. Không cần tìm một gốc “tối ưu” cho công thức này.

## 4. Đếm số đường chứa một đỉnh

Xóa đỉnh u cùng mọi cạnh kề. Cây tách thành các thành phần có kích thước:

\[
b_1,b_2,\ldots,b_k,
\qquad \sum_i b_i=n-1.
\]

Với hai đầu x,y đều khác u, đường x-y đi qua u khi và chỉ khi chúng thuộc hai thành phần khác nhau sau khi xóa u.

Nếu cùng thành phần, có đường bên trong không dùng u. Nếu khác thành phần, cây chỉ nối chúng qua u. Vì vậy số cặp có u nằm **bên trong** đường là:

\[
I_u=\sum_{1\le i<j\le k}b_i b_j.
\]

Ngoài ra có đúng n-1 cặp mà một đầu là u, đầu kia là một đỉnh khác. Mọi đường đó đều chứa u. Số cặp đường chứa u kể cả đầu mút là:

\[
V_u=(n-1)+I_u.
\]

### Lá có kết quả gì?

Với n>1, xóa một lá để lại đúng một thành phần kích thước n-1. Không có cặp nhánh khác nhau, nên I_u=0 và V_u=n-1.

Đường có lá ở bên trong sẽ cần vào và ra qua hai cạnh khác nhau, nhưng lá chỉ có một cạnh. Tuy nhiên nó vẫn là đầu mút của n-1 đường, nên kết quả tính cả đầu mút không bằng 0.

### Công thức tương đương bằng phần bù

Trong toàn bộ C(n,2) cặp, đường không chứa u khi hai đầu đều nằm trong cùng một thành phần sau khi xóa u. Suy ra:

\[
V_u=\binom n2-\sum_i\binom{b_i}{2}.
\]

Công thức này tính cả các đường có đầu mút u vì những cặp ấy không nằm trong bất kỳ thành phần còn lại nào. Nó phải cho cùng kết quả với n-1 cộng tổng các cặp nhánh.

Hai công thức là hai cách đếm một đối tượng, không phải hai đại lượng để cộng thêm vào nhau.

## 5. Lấy kích thước từng nhánh bằng parent và size

Với hàng xóm v của u:

- Nếu v là con của u, nhánh đó có subtreeSize[v] đỉnh.
- Nếu v=parent[u], nhánh phía trên có n-subtreeSize[u] đỉnh.

Gốc không có nhánh phía cha. Mỗi hàng xóm thật tạo một thành phần không rỗng khi bỏ u. Tổng các kích thước nhánh luôn bằng n-1, không phải n.

Một đỉnh bậc lớn có nhiều nhánh. Nếu trực tiếp duyệt mọi cặp nhánh i,j cho mỗi u, cây hình sao có thể làm riêng gốc tốn O(n^2).

### Dùng tổng tiền tố của kích thước nhánh

Duyệt từng nhánh b, giữ prefix là tổng kích thước những nhánh đã gặp:

```text
internal = 0
prefix = 0
với mỗi nhánh có kích thước b:
    internal += prefix * b
    prefix += b
```

Tại một nhánh mới, prefix*b đếm các cặp giữa nhánh ấy và mọi nhánh trước. Mỗi cặp nhánh được xét đúng một lần, nên kết thúc internal=I_u.

Thời gian O(degree[u]) cho một đỉnh. Tổng bậc của cây bằng 2(n-1), vì thế tính mọi V_u vẫn O(n).

Không cần lưu cả vector kích thước nhánh nếu chỉ dùng công thức tiền tố. Có thể lấy b ngay khi duyệt hàng xóm và cộng vào hai biến đang giữ.
## 6. Bài toán hoàn chỉnh

Cho cây vô hướng n đỉnh, đánh số từ 1 tới n. Cạnh thứ i trong đầu vào có id=i và trọng số nguyên w[i]. Với mọi cặp đỉnh khác nhau không thứ tự, xét đường duy nhất nối hai đỉnh.

Hãy tính:

1. Tổng khoảng cách S trên mọi cặp x<y.
2. Với mỗi cạnh, số cặp có đường dùng cạnh đó, theo thứ tự id.
3. Với mỗi đỉnh, số cặp có đường chứa đỉnh đó, tính cả đầu mút, theo số hiệu đỉnh.

Ràng buộc:

\[
1\le n\le200000,\qquad 0\le w[i]\le1000.
\]

Đề bảo đảm cây đơn, liên thông với đúng n-1 cạnh. Trọng số được giới hạn như trên để các kết quả của bài nằm trong số nguyên có dấu 64 bit. Không có cập nhật hoặc truy vấn riêng sau đầu vào.

### Dữ liệu vào

Dòng đầu chứa n. Mỗi dòng trong n-1 dòng tiếp theo chứa u,v,w, biểu diễn cạnh vô hướng trọng số w, với 1<=u,v<=n.

### Dữ liệu ra

In ba dòng:

1. Tổng khoảng cách S.
2. N-1 số N_e theo thứ tự cạnh đầu vào; nếu n=1, dòng này rỗng.
3. N số V_1,V_2,...,V_n.

Cặp chỉ tính một lần và hai đầu phải khác nhau. Dòng ba đếm đường có chứa đỉnh, không chỉ đếm đỉnh nằm bên trong đường.

### Ví dụ

Dữ liệu vào:

```text
5
1 2 2
1 3 3
3 4 4
3 5 1
```

Kết quả:

```text
46
4 6 4 4
7 4 9 4 4
```

Root tại 1, các kích thước cây con là:

```text
size[1]=5, size[2]=1, size[3]=3, size[4]=1, size[5]=1
```

Đóng góp cạnh:

| Id | Cạnh | Số cặp hai phía | Trọng số | Đóng góp |
|---:|---|---:|---:|---:|
| 1 | 1-2 | 1*4=4 | 2 | 8 |
| 2 | 1-3 | 3*2=6 | 3 | 18 |
| 3 | 3-4 | 1*4=4 | 4 | 16 |
| 4 | 3-5 | 1*4=4 | 1 | 4 |

Tổng bằng 8+18+16+4=46.

Xóa đỉnh 3 cho các nhánh kích thước 2,1,1. Có 2*1+2*1+1*1=5 cặp đi qua 3 ở bên trong. Cộng 4 cặp có một đầu là 3 được V_3=9.

Đỉnh 2 là lá: không có đường nào dùng nó ở giữa, nhưng có 4 cặp lấy 2 làm một đầu, nên V_2=4.

### Ví dụ một đỉnh

Dữ liệu vào:

```text
1
```

Kết quả gồm ba dòng, dòng cạnh rỗng:

```text
0

0
```

Không có cặp đỉnh khác nhau, nên V_1 cũng bằng 0.

## 7. Cài đặt C++17 tuyến tính

```cpp
#include <iostream>
#include <vector>
using namespace std;

using ll = long long;

struct Edge {
    int to;
    int id;
    ll weight;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<vector<Edge>> graph(n + 1);

    for (int id = 1; id < n; ++id) {
        int u, v;
        ll w;
        cin >> u >> v >> w;
        graph[u].push_back({v, id, w});
        graph[v].push_back({u, id, w});
    }

    vector<int> parent(n + 1, -1);
    vector<int> parentEdge(n + 1, 0);
    vector<ll> weightToParent(n + 1, 0);
    vector<int> order;
    order.reserve(n);
    parent[1] = 0;
    order.push_back(1);

    // Thu tu cha truoc con.
    for (int index = 0; index < static_cast<int>(order.size()); ++index) {
        int u = order[index];
        for (const Edge& edge : graph[u]) {
            int v = edge.to;
            if (parent[v] != -1) {
                continue;
            }
            parent[v] = u;
            parentEdge[v] = edge.id;
            weightToParent[v] = edge.weight;
            order.push_back(v);
        }
    }

    // Gom kich thuoc tu con len cha.
    vector<int> subtreeSize(n + 1, 1);
    for (int index = n - 1; index >= 0; --index) {
        int u = order[index];
        int p = parent[u];
        if (p != 0) {
            subtreeSize[p] += subtreeSize[u];
        }
    }

    vector<ll> edgeUseCount(n, 0); // Id canh tu 1 toi n-1.
    ll totalDistance = 0;

    for (int u = 1; u <= n; ++u) {
        if (parent[u] == 0) {
            continue;
        }
        ll count = 1LL * subtreeSize[u] * (n - subtreeSize[u]);
        edgeUseCount[parentEdge[u]] = count;
        totalDistance += weightToParent[u] * count;
    }

    vector<ll> vertexUseCount(n + 1, 0);
    for (int u = 1; u <= n; ++u) {
        ll prefix = 0;
        ll internalPairs = 0;

        for (const Edge& edge : graph[u]) {
            int v = edge.to;
            ll branchSize;
            if (v == parent[u]) {
                branchSize = n - subtreeSize[u];
            } else {
                branchSize = subtreeSize[v];
            }
            internalPairs += prefix * branchSize;
            prefix += branchSize;
        }

        vertexUseCount[u] = (n - 1LL) + internalPairs;
    }

    cout << totalDistance << '\n';

    for (int id = 1; id < n; ++id) {
        if (id > 1) {
            cout << ' ';
        }
        cout << edgeUseCount[id];
    }
    cout << '\n';

    for (int u = 1; u <= n; ++u) {
        if (u > 1) {
            cout << ' ';
        }
        cout << vertexUseCount[u];
    }
    cout << '\n';
    return 0;
}
```

### Một gốc tạm, không cần chọn theo hình dạng cây

Mã dùng 1 để tạo parent và order. Đánh dấu parent trước khi thêm đỉnh vào order, nên không đưa gốc trở lại qua cạnh ngược. Cây liên thông bảo đảm order có n phần tử.

Đọc xuôi order tạo cha trước con; duyệt ngược cộng size khi các con đã xong. Không cần độ sâu, LCA hoặc ma trận khoảng cách để giải tổng toàn cây này.

### Một cạnh chỉ tính một lần

Danh sách kề lưu hai mục cho mỗi cạnh, nhưng vòng đóng góp cạnh đi theo các đỉnh khác gốc. Mỗi đỉnh có một parentEdge riêng, tương ứng mỗi cạnh thật đúng một lần.

Vòng tính đóng góp đỉnh lại cần đọc mọi hàng xóm vì mỗi hàng xóm đại diện một nhánh khác khi xóa u. Hai vòng có mục tiêu đếm khác nhau; không dùng cùng một hệ số 2 để sửa cả hai.

### Phía cha không phải size[parent[u]]

Nhánh phía cha của u chứa mọi đỉnh **ngoài cây con u**, nên kích thước là n-size[u]. Size của cha vẫn bao gồm cả u và có thể còn thiếu những vùng phía trên cha nếu nó không phải gốc.

Dùng size[parent[u]] làm nhánh sẽ vừa lẫn những đỉnh đã ở phía u, vừa có thể bỏ những đỉnh cần tính. Công thức phần bù xác định đúng vùng sau khi cắt đỉnh u.

### N=1 không có phép truyền lên chỉ số 0

Gốc có parent=0 và được bỏ khỏi vòng đóng góp cạnh. Vòng tính đỉnh không có hàng xóm, prefix và internalPairs giữ 0. Cộng n-1 cũng bằng 0.

Không gán một cạnh giả nối gốc với 0 rồi đưa nó vào tổng. Chỉ số 0 là dấu trong cách gốc hóa, không phải đỉnh thật hay một đầu của cặp cần xét.

## 8. Chứng minh lời giải

### Kích thước các phía đúng

Cây được root với parent theo đường duy nhất từ 1. Lượt ngược order tính size[u]=1 cộng các size con vì mọi con được xử lý trước cha.

Bỏ cạnh cha-u tách chính cây con u khỏi phần còn lại. Khi bỏ u, các cây con trực tiếp tạo những nhánh size[v], còn phía cha chứa n-size[u]. Do đó mọi kích thước dùng trong công thức là đúng kích thước thành phần sau thao tác.

### Đếm cạnh đúng và tổng khoảng cách đúng

Mỗi cặp có đường qua cạnh e khi và chỉ khi hai đầu khác phía của e. Có đúng s(n-s) cặp như vậy. Vòng theo parentEdge tính mỗi cạnh một lần, nên edgeUseCount đúng với từng id.

Với mỗi cặp, trọng số của một cạnh được cộng vào totalDistance đúng khi cạnh thuộc đường cặp đó, và chỉ một lần. Đổi thứ tự cộng cho totalDistance bằng tổng mọi khoảng cách cần tính.

### Đếm đỉnh đúng

Trong các cặp không lấy u làm đầu, đường chứa u đúng khi hai đầu nằm trong hai nhánh khác nhau sau khi xóa u. Vòng prefix xét mỗi cặp nhánh đúng một lần và nhân số lựa chọn đầu mút của hai nhánh.

Những cặp có một đầu u gồm n-1 cặp riêng, không trùng với cặp nhánh. Cộng chúng vào internalPairs cho đúng vertexUseCount, không bỏ sót và không đếm lại một cặp.

### Thời gian và bộ nhớ

Root cây xét 2(n-1) mục kề. Lượt size, vòng đóng góp cạnh và xuất dữ liệu đều O(n). Vòng theo nhánh của mọi đỉnh có tổng số lượt bằng tổng bậc, cũng O(n).

Tổng thời gian:

\[
O(n).
\]

Danh sách kề, các mảng theo đỉnh hoặc cạnh và order đều O(n) bộ nhớ. Không có lời gọi đệ quy sâu theo cây, không có vòng theo mọi cặp đỉnh và không có vòng bậc hai theo số nhánh tại một đỉnh.

## 9. Kiểu số phải chứa cả tổng toàn cây

Một size không vượt n nên int đủ theo đề. Nhưng:

\[
s(n-s)\le\left\lfloor\frac{n^2}{4}\right\rfloor
\]

có thể cỡ 10^10 khi n=200000. Phải thực hiện phép nhân ở long long, như `1LL * size[u] * (n - size[u])`.

V_u không vượt C(n,2), cũng có thể cỡ 2*10^10. Prefix và internalPairs trong vòng đếm nhánh phải là kiểu rộng trước phép nhân.

### Cận an toàn của tổng theo ràng buộc bài

Mỗi đóng góp cạnh không vượt 1000*floor(n^2/4). Có n-1 cạnh, nên:

\[
S\le(n-1)\cdot1000\cdot
       \left\lfloor\frac{n^2}{4}\right\rfloor
<2\cdot10^{18}
\]

với n<=200000. Đây là một cận trên đủ dùng, không cần là cận chặt. Nó nằm trong long long có dấu 64 bit.

Mã đặt weightToParent và count ở long long nên phép nhân đóng góp được tính ở kiểu đủ rộng. Gán một tích int đã tràn vào long long sau đó không khôi phục được giá trị đúng.

### Khoảng cách riêng vừa 64 bit chưa bảo đảm tổng vừa

Nếu đổi trọng số tối đa thành 10^9, một khoảng cách trên chuỗi vẫn có thể cỡ 2*10^14, vừa long long. Nhưng tổng khoảng cách của chuỗi n đỉnh là:

\[
\frac{n(n^2-1)}6
\]

khi mọi cạnh dài 1. Nhân với 10^9 ở n=200000 tạo tổng cỡ 10^24, vượt số nguyên có dấu 64 bit.

Vì vậy phải tính lại kiểu cho **tổng cuối** và mọi tích trung gian khi đổi đề. Có thể cần kiểu rộng hơn hoặc phép tính modulo theo yêu cầu đầu ra, không giữ long long chỉ vì từng trọng số hoặc từng d(x,y) chứa được.

Nếu chỉ yêu cầu kết quả theo modulo, các phép cộng và nhân đóng góp có thể được tổ chức theo modulo, nhưng kiểu trung gian và thứ tự nhân vẫn phải được kiểm tra. Mã bài chính in giá trị chính xác trong giới hạn đã chọn, không lấy modulo.
## 10. Đóng góp khi giá trị nằm trên đỉnh

Giả sử mỗi đỉnh u có một giá trị a[u]. Chi phí một đường là tổng các giá trị đỉnh trên đường, tính cả hai đầu. Tổng trên mọi cặp khác nhau không thứ tự là:

\[
T=\sum_{x<y}\sum_{u\in P_V(x,y)}a[u]
 =\sum_u a[u]V_u,
\]

với P_V là tập đỉnh trên đường. Công thức V_u đã tính được số lần mỗi a[u] xuất hiện trong toàn tổng.

Không nhân a[u] với subtreeSize[u]: kích thước cây con chỉ đếm những đỉnh phía dưới theo một gốc, không đếm mọi cặp đường chứa u.

### Chỉ tính các đỉnh ở bên trong đường

Nếu đầu mút không chịu chi phí đỉnh, dùng:

\[
T_{\text{trong}}=\sum_u a[u]I_u,
\qquad I_u=V_u-(n-1).
\]

Một lá có I=0 nên không đóng góp kiểu nội bộ, nhưng có V=n-1 nếu tính cả đầu mút. Ví dụ n=2 chỉ có một đường giữa hai đỉnh: đường có hai đầu nhưng không có đỉnh nằm bên trong.

Khi một đề dùng từ “đi qua”, cần đọc ví dụ hoặc định nghĩa để biết đầu mút có tính không. Không có một công thức chung bỏ qua quy ước này.

### Chi phí gồm cả cạnh lẫn đỉnh

Nếu chi phí mỗi đường là tổng trọng số cạnh cộng tổng giá trị đỉnh theo một quy tắc đã rõ, có thể tính hai phần độc lập rồi cộng:

\[
\sum_e w(e)N_e+\sum_u a[u]V_u
\]

hoặc dùng I_u cho phần đỉnh nội bộ. Tuy nhiên tổng mới có cận số học riêng; giới hạn w<=1000 của bài chính không tự giới hạn các giá trị a nếu đề mở rộng cho a rất lớn.

Các a có thể âm trong một phép cộng theo **đường cố định duy nhất**, công thức đổi tổng vẫn đúng về đại số. Điều đó không đồng nghĩa một bài đường đi ngắn nhất cho phép lặp trên cạnh vô hướng âm có đáp án hữu hạn; phải giữ đúng mô hình đối tượng đang cộng.

## 11. Cặp có thứ tự và đường rỗng

Gọi S,N_e,V_u là các kết quả của bài chính.

### Hai đầu khác nhau, có thứ tự

Mỗi cặp không thứ tự {x,y} tạo hai cặp (x,y) và (y,x). Đường vật lý giống nhau, vì vậy:

\[
S_{\text{có thứ tự}}=2S,
\quad N_{e,\text{có thứ tự}}=2N_e,
\quad V_{u,\text{có thứ tự}}=2V_u.
\]

Không nhân 2 trong code nếu đề vẫn yêu cầu x<y. Tích s(n-s) ban đầu đã đếm một cặp không thứ tự bằng lựa chọn một đầu ở mỗi phía; nó không thiếu một nửa.

### Nếu thêm x=y

Đường rỗng từ x tới chính nó có khoảng cách 0, không dùng cạnh và chỉ chứa đỉnh x.

Vì vậy thêm tất cả các đường x=x:

- Không đổi tổng khoảng cách S.
- Không đổi N_e.
- Tăng V_u thêm 1 cho mỗi u.

Nếu tập cặp là mọi (x,y) có thứ tự kể cả x=y, công thức đỉnh là 2V_u+1, không phải 2(V_u+1). Cặp (u,u) chỉ xuất hiện một lần, không tạo hai hướng khác nhau.

Nếu chỉ tính đỉnh nằm bên trong đường, một đường rỗng không tạo thêm đóng góp. Cần tách quy tắc cặp và quy tắc đầu mút thành hai quyết định riêng.

## 12. Các quan hệ tổng giúp kiểm tra

Với một cặp x<y, số đỉnh trên đường bằng số cạnh trên đường cộng 1. Cộng trên mọi cặp:

\[
\sum_u V_u
=\binom n2+\sum_e N_e.
\]

Đây là quan hệ chỉ theo **số phần tử** trên đường, không phụ thuộc trọng số cạnh. Nếu mọi cạnh có trọng số 1 thì S=sum_e N_e và có thể viết sum_u V_u=C(n,2)+S.

Nếu trọng số khác nhau, không thay sum_e N_e bằng S tùy ý. Ví dụ một cạnh trọng số 7 có N_e=1 nhưng đóng góp khoảng cách là 7; số đỉnh của đường vẫn chỉ bằng 2.

Đối với số đỉnh nội bộ:

\[
\sum_u I_u
=\sum_e N_e-\binom n2.
\]

Mỗi đường giữa hai đầu khác nhau có số đỉnh nội bộ bằng số cạnh trừ 1. Đây là một cách kiểm tra quy ước có tính đầu mút hay không trong toàn bộ chương trình.

### Liên hệ với tổng khoảng cách từ từng nguồn

Đặt:

\[
F[u]=\sum_{v\in V}d(u,v).
\]

Các cặp khác nhau xuất hiện ở hai hàng nguồn, nên:

\[
\sum_u F[u]=2S.
\]

F[u] không phải cùng một số cho mọi u; một tổng toàn cây S không đủ khôi phục từng F[u]. Nếu đề hỏi riêng mọi F[u], có thể dùng DP đổi gốc.

Root tại 1. Tính khoảng cách từ 1 tới mỗi đỉnh dọc cây để có F[1]. Với cạnh cha u tới con v, trọng số w và k=size[v], chuyển điểm nguồn từ u sang v:

- Có k đỉnh phía v gần hơn w.
- Có n-k đỉnh phía còn lại xa hơn w.

Do đó:

\[
F[v]=F[u]+w(n-2k).
\]

Duyệt cha trước con tính mọi F trong O(n), rồi lấy sumF/2 để đối chiếu S. Đó là một cách tổng hợp khác dùng cùng kích thước phía cạnh.

Tính đóng góp cạnh cho S trực tiếp không cần lưu toàn bộ F. DP đổi gốc phù hợp khi bản thân các tổng từ từng nguồn là đầu ra cần có.

## 13. Nếu mỗi cặp có trọng số nhu cầu

Một biến thể gán cho đỉnh x một hệ số p[x]>=0 và tính:

\[
S_p=\sum_{x<y}p[x]p[y]d(x,y).
\]

Đặt M=sum_x p[x]. Với cạnh e tách hai phía có tổng hệ số A và M-A, tổng nhu cầu của các cặp vượt cạnh là:

\[
\left(\sum_{x\in A}p[x]\right)
\left(\sum_{y\notin A}p[y]\right)
=A(M-A).
\]

Vì thế:

\[
S_p=\sum_e w(e)A_e(M-A_e).
\]

Thay vì size theo số đỉnh, tính mass[u]=p[u] cộng mass các con. Trên cạnh cha-u, A_e=mass[u]. Không thay một số n bằng M ở công thức cũ nhưng vẫn giữ size[u] là số đỉnh: cả hai phía phải dùng cùng đại lượng tổng hệ số.

### Đóng góp đỉnh với nhu cầu tích hai đầu

Sau khi xóa u, gọi M_i là tổng p trong từng nhánh. Các cặp có u ở bên trong cho tổng nhu cầu sum_{i<j}M_i*M_j. Các cặp có một đầu u cho:

\[
p[u](M-p[u]).
\]

Đóng góp chứa u theo nhu cầu vì vậy là:

\[
p[u](M-p[u])+\sum_{i<j}M_iM_j.
\]

Quy tắc này vẫn xét x,y là hai đỉnh khác nhau. P là hệ số của từng cặp, không tự tạo thêm những cặp giữa các “bản sao” tại cùng một đỉnh nếu đề không định nghĩa như vậy.

Các tổng mass và tích có thể lớn hơn nhiều so với số đỉnh; phải tính lại kiểu số. Sự tuyến tính giữ công thức, không bảo đảm giữ giới hạn 64 bit của bài cơ bản.

### Nếu nhu cầu không tách thành tích

Với một ma trận nhu cầu tùy ý demand[x][y], tổng qua cạnh là tổng demand trên các cặp khác phía. Nó không tự bằng tích hai tổng theo đỉnh.

Có thể cần thêm thông tin hoặc một cách xử lý khác. Phép thay size bằng mass chỉ đúng khi hệ số cặp có đúng dạng p[x]p[y] hoặc một phân rã khác đã được chứng minh.

## 14. Tập cặp được hỏi không phải mọi cặp

Nếu đề chỉ cho q cặp nguồn–đích cụ thể, công thức s(n-s) sẽ đếm cả những cặp không được yêu cầu. Nguyên lý đóng góp vẫn đúng, nhưng số lần mỗi cạnh được dùng phải tính theo đúng danh sách q cặp.

Một hướng cho số lượt dùng cạnh trên các đường đã cho là hiệu trên cây:

1. Root cây, tiền xử lý để lấy LCA(x,y), tổ tiên chung gần nhất.
2. Với mỗi đường x-y, tăng delta[x],delta[y], giảm 2 ở delta[LCA(x,y)].
3. Cộng delta từ con lên cha.
4. Giá trị cuối tại đỉnh u khác gốc là số đường được hỏi đi qua cạnh parent[u]-u.

Khi ấy tổng khoảng cách của q đường bằng tổng trọng số cạnh nhân số lượt dùng vừa tính. Mỗi cặp lặp trong danh sách được tính như một truy vấn riêng nếu đề yêu cầu như vậy.

Đây là một bài khác có thêm chi phí xử lý LCA và danh sách cặp. Không giữ nguyên cận O(n) của bài mọi cặp mà bỏ qua phần đọc và tiền xử lý q truy vấn.

Đối với lượt dùng **đỉnh**, cách đặt dấu phải khác vì LCA thuộc đường một lần. Không dùng nguyên delta cạnh rồi coi đó là số đường chứa đỉnh. Mỗi biến thể cần chứng minh điểm bắt đầu và điểm kết thúc của dòng đóng góp.

## 15. Giới hạn của cách đổi tổng

### Cần một phép cộng theo những đối tượng cố định

Khoảng cách trên cây là tổng trọng số các cạnh đường duy nhất. Vì vậy mỗi cạnh có một hệ số đếm rõ ràng.

Nếu đại lượng mỗi đường là cạnh lớn nhất, tích trọng số hoặc một hàm khác, không thể tự thay bằng tổng trọng số nhân số đường dùng cạnh.

Ví dụ đường 1-2-3 có hai trọng số 2,3. Tổng cạnh lớn nhất trên ba cặp là 2+3+3=8. Công thức cộng trọng số cạnh theo số đường dùng cho 2*2+3*2=10, vì nó tính tổng khoảng cách, không phải tổng cực đại đường.

Có thể có những kỹ thuật đóng góp khác cho cực trị, nhưng cần một cách phân loại khác bảo đảm mỗi đường được gán đúng phần đóng góp. Công thức của tổng tuyến tính không tự giải bài phi tuyến.

### Đồ thị tổng quát không có đường duy nhất

Trong một tam giác mọi cạnh trọng số 1, tổng khoảng cách ngắn nhất ba cặp là 3. Chọn một cây khung hai cạnh rồi áp công thức đóng góp cho đường cây cho tổng 4.

Công thức vẫn đúng cho **đường trên cây đã chọn**, nhưng không đúng với khoảng cách ngắn nhất trong đồ thị gốc có thêm lối tắt. Bỏ một cạnh trong đồ thị có chu trình cũng chưa chắc chia đồ thị thành hai phía.

Phải có bảo đảm cây hoặc chứng minh một cấu trúc rút gọn giữ đúng các đường đang xét. Không dùng size của một cây DFS để đếm đường ngắn nhất mọi cặp trên đồ thị tổng quát.

### Cập nhật trọng số khác cập nhật cạnh

Trên cùng một cây, số cặp N_e,V_u chỉ phụ thuộc cấu trúc. Nếu thay một trọng số cạnh e thêm delta và vẫn giữ mô hình hợp lệ, tổng khoảng cách thay đổi đúng:

\[
\Delta S=\delta N_e.
\]

Nếu bài chỉ cần duy trì S dưới cập nhật trọng số cạnh, có thể tiền xử lý N_e rồi cập nhật tổng theo công thức này. Với giá trị đỉnh của tổng đường tương ứng, thay a[u] thêm delta làm tổng đổi delta*V_u hoặc delta*I_u theo quy tắc đầu mút.

Ngược lại, thêm,xóa hoặc nối lại cạnh làm thay đổi các phía và đường thật. Các N_e và V_u cũ có thể không còn đúng, cần xây lại hoặc một phương pháp duy trì cấu trúc phù hợp.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chia s(n-s) cho 2 ở cặp không thứ tự | Mất một nửa cặp thật | Chọn một đầu mỗi phía đã đếm mỗi cặp một lần |
| Nhân 2 dù đề dùng x<y | Đếm cả hai hướng không được yêu cầu | Giữ rõ tập cặp |
| Cộng đóng góp cạnh từ cả hai mục kề | Tổng tăng gấp đôi | Duyệt mỗi cạnh cha–con một lần |
| Quên nhân trọng số | Chỉ tính tổng số cạnh trên các đường | Nhân w(e) với số cặp dùng cạnh |
| Bỏ cạnh trọng số 0 khỏi cấu trúc | Làm sai các phía và đường của cây | Cạnh 0 vẫn tồn tại và nối các vùng |
| Dùng size[parent[u]] cho nhánh phía trên | Lẫn cây con u hoặc thiếu vùng trên cao | Dùng n-size[u] |
| Cộng size con thay vì tích hai phía | Không đếm đủ cặp đầu mút | Với cạnh dùng s(n-s) |
| Dùng chỉ tổng các cặp nhánh cho bài tính cả đầu mút | Lá bị trả 0 thay n-1 | Cộng n-1 vào đỉnh |
| Cộng n thay n-1 cho đầu mút | Tính thêm cặp (u,u) ngoài đề | Hai đầu phải khác nhau |
| Duyệt mọi cặp hàng xóm tại mỗi u | Có thể O(n^2) trên hình sao | Dùng prefix hoặc công thức phần bù |
| Khởi tạo size=0 mà quên chính u | Sai mọi kích thước phía | Size=1 rồi cộng các con |
| Tính tích ở int rồi gán long long | Tràn trước khi gán | Chuyển kiểu trước phép nhân |
| Chỉ kiểm tra một khoảng cách vừa kiểu | Tổng mọi cặp có thể lớn hơn nhiều | Tính cận tổng cuối và tích trung gian |
| Dùng sumV=C(n,2)+S với cạnh trọng số tùy ý | Nhầm số cạnh với tổng trọng số | Dùng sumN_e cho số phần tử đường |
| Dùng s(n-s) cho một danh sách q cặp | Đếm cả những cặp không được hỏi | Tính lượt dùng theo đúng tập cặp |
| Áp công thức tổng cạnh cho tổng cực đại | Phép max không tuyến tính như cộng | Xây phép phân loại đóng góp riêng |
| Dùng một cây khung bất kỳ để thay khoảng cách đồ thị gốc | Bỏ những đường ngắn hơn ngoài cây | Giữ đúng phạm vi đường trên cây |
| Đổi cấu trúc rồi dùng số đóng góp cũ | Các phía và đường có thể đổi | Tính lại hoặc dùng thuật toán cập nhật thích hợp |

Một dấu hiệu cần xem lại là tổng nhánh tại u không bằng n-1 hoặc tổng size gốc không bằng n. Những lỗi này nằm ở cách gốc hóa hay phía cha trước khi đến phép nhân đóng góp.

Đỉnh có nhiều nhánh là nơi tốt để phát hiện đếm trùng và chi phí bậc hai. Cây chuỗi lại làm rõ những cạnh có hai phía lớn và giúp kiểm tra cận số học của tổng toàn cây.
## 17. Bộ ca tự kiểm thử

Các ca trong bảng là cây thật, trọng số thuộc đoạn 0 tới 1000 của bài chính.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Một đỉnh | Không cạnh | S=0, dòng cạnh rỗng, V_1=0 |
| Hai đỉnh, một cạnh | Trọng số w | S=w, cạnh dùng 1 lần, mỗi đỉnh thuộc 1 đường |
| Một cạnh trọng số 0 | N=2,w=0 | S=0 nhưng các số lượt dùng vẫn là 1 |
| Chuỗi ba đỉnh | Hai trọng số khác nhau | Cả hai cạnh dùng 2 lần, đỉnh giữa chứa cả 3 đường |
| Chuỗi dài | Cạnh giữa có hai phía lớn | Tích size và tổng không tràn int |
| Hình sao | Gốc có rất nhiều nhánh | Dùng prefix tuyến tính, không mọi cặp hàng xóm |
| Mọi trọng số 1 | Cây bất kỳ | S bằng tổng N_e, kiểm tra tổng số đỉnh đường |
| Mọi trọng số 0 | Cây có ít nhất hai đỉnh | S=0 nhưng N_e,V_u không bị xóa theo trọng số |
| Hai nhánh không cân đối | Kích thước phía cha khác size cha | Dùng n-size[u] đúng |
| Nhiều mức phân nhánh | Có gốc, đỉnh trong và lá | Tất cả kiểu nhánh được tính |
| Đổi nhãn đỉnh | Gốc tạm 1 ở vị trí cấu trúc khác | Đóng góp tương ứng không đổi |
| Đổi thứ tự cạnh | Các id được gán theo đầu vào mới | Tổng giữ nguyên, dòng cạnh phải ánh xạ đúng id |
| N lớn,w=1000 | Chuỗi hoặc cây phân nhánh | Cận 64 bit của toàn tổng |

### Ca chuỗi ba đỉnh

Dữ liệu vào:

```text
3
1 2 2
2 3 3
```

Kết quả:

```text
10
2 2
2 3 2
```

Ba khoảng cách là 2,3,5. Đỉnh 2 nằm trên cả ba đường nếu tính đầu mút, nhưng chỉ nằm bên trong đường 1 tới 3. Hai lá mỗi đỉnh chứa hai đường lấy nó làm đầu.

Nếu kết quả cạnh bằng 1 thay vì 2, có thể đã chia nhầm cho 2. Nếu kết quả đỉnh giữa bằng 1, có thể đang đếm nội bộ trong khi đề hỏi tính cả đầu mút.

### Ca hình sao

Dữ liệu vào:

```text
4
1 2 1
1 3 1
1 4 1
```

Kết quả:

```text
9
3 3 3
6 3 3 3
```

Ba cặp tâm–lá dài 1, ba cặp lá–lá dài 2, tổng bằng 9. Mọi đường đều chứa tâm 1, nên V_1=C(4,2)=6. Các lá có V=3.

Tại tâm, các nhánh kích thước 1,1,1 cho internalPairs=3. Cộng n-1=3 cho đúng 6, không cộng n=4.

### Công thức riêng cho chuỗi và sao

Với chuỗi 1-2-...-n, cạnh giữa i và i+1 có:

\[
N_i=i(n-i).
\]

Đỉnh u có hai nhánh kích thước u-1 và n-u, bỏ nhánh 0 ở hai đầu, nên:

\[
V_u=(n-1)+(u-1)(n-u).
\]

Nếu mọi cạnh trọng số 1:

\[
S=\frac{n(n^2-1)}6.
\]

Với hình sao n>=2, tâm nối n-1 lá và mọi cạnh trọng số 1:

\[
N_e=n-1\text{ cho mọi cạnh},
\quad S=(n-1)^2,
\]

\[
V_{\text{tâm}}=\binom n2,
\qquad V_{\text{lá}}=n-1.
\]

Những công thức này giúp kiểm tra dữ liệu lớn mà không cần liệt kê mọi cặp. Khi tính giá trị tham chiếu bằng mã, vẫn cần chuyển kiểu trước n*n hoặc các tích khác; một công thức đúng có thể được cài sai số học.

### Đối chiếu trực tiếp theo từng cặp trên cây nhỏ

Với một cây nhỏ, chẳng hạn n<=12, có thể làm theo đúng định nghĩa:

1. Với mỗi x<y, tìm đường duy nhất x-y bằng một phép duyệt riêng.
2. Cộng các trọng số cạnh đường đó vào tổng khoảng cách tham chiếu.
3. Tăng một lần bộ đếm của từng id cạnh trên đường.
4. Tăng một lần bộ đếm của từng đỉnh trên đường, gồm x và y.
5. So toàn bộ ba loại đầu ra với lời giải đóng góp.

Đây là cách độc lập với size và các công thức chia phía. Việc tìm và quét từng đường có thể có cận O(n^3) theo cách cài trực tiếp, nên chỉ dùng trên cây nhỏ. Không đưa nó vào lời giải lớn để “xác nhận từng cạnh” rồi vẫn báo O(n).

Giữ id khi truy vết để bộ đếm cạnh khớp đầu vào, không chỉ so hai đầu mà quên vị trí dòng. Bài là cây đơn, nhưng id vẫn hữu ích để kiểm tra thứ tự xuất.

Với trọng số, phép duyệt tham chiếu dùng đường duy nhất rồi cộng trọng số thật. Không lấy số lớp BFS làm chi phí nếu các cạnh không đều 1.

### Kiểm tra nhánh sau khi xóa đỉnh

Trên cây nhỏ, có thể bỏ riêng đỉnh u, không đưa u vào vòng chọn gốc, rồi BFS các thành phần còn lại để lấy các kích thước thực. So với các nhánh được tạo từ parent và size.

Tổng các kích thước phải bằng n-1. Với u không phải gốc, một thành phần phải có kích thước n-size[u]. Với con v của u, phía tương ứng phải bằng size[v].

Cách này giúp tìm lỗi “size cha” thay “phần bù” trước khi kiểm tra công thức crossPairs. So sánh hai công thức tiền tố và phần bù trên cùng một bộ kích thước chỉ kiểm tra phép tính; nó có thể không phát hiện bộ kích thước đầu vào đã sai.

### Bất biến toàn bộ kết quả

Có thể tự đối chiếu:

\[
S=\sum_e w(e)N_e,
\]

\[
\sum_u V_u=\binom n2+\sum_e N_e,
\qquad
\sum_u\bigl(V_u-(n-1)\bigr)
=\sum_e N_e-\binom n2.
\]

Với n>1, mọi cạnh có:

\[
n-1\le N_e\le\left\lfloor\frac{n^2}{4}\right\rfloor.
\]

Mọi đỉnh có:

\[
n-1\le V_u\le\binom n2.
\]

Các lá đạt V=n-1. Khi n=1, chỉ kiểm tra kết quả 0 theo quy ước, không yêu cầu tồn tại cạnh để dùng bất đẳng thức cạnh.

Những bất biến giúp phát hiện đếm đôi hoặc bỏ đầu mút. Chúng chưa thay thế đối chiếu mọi id trên cây nhỏ: một lỗi hoán đổi hai kết quả cạnh có thể vẫn giữ đúng một số tổng, nhất là khi các trọng số bằng nhau.

### Các phép biến đổi dữ liệu

Trên cùng cây:

- Thay một trọng số cạnh e thêm delta làm S thay delta*N_e, còn mọi N_e,V_u giữ nguyên.
- Nhân mọi trọng số với cùng hệ số c>=0 nhân S với c, không đổi các số lượt dùng.
- Đổi gốc tạm để tiền xử lý không được đổi kết quả vật lý theo cạnh hoặc đỉnh.
- Hoán vị thứ tự nhập cạnh không đổi S và V, nhưng dòng N_e phải đi theo id mới.
- Đảo hai đầu một cạnh vô hướng không đổi bất kỳ đại lượng nào.
- Hoán vị nhãn đỉnh cần ánh xạ lại dòng V tương ứng, còn S giữ nguyên.

Các phép đổi trọng số dùng để kiểm tra trong phạm vi không âm và kiểu số đủ chứa. Không mở rộng hợp đồng bài sang giá trị âm hoặc tổng vượt kiểu chỉ bằng việc một ca nhỏ vẫn cho một số đầu ra.

### Kiểm tra mở rộng trọng số cặp

Nếu cài biến thể p[x]p[y], có thể đặt mọi p=1 để thu lại bài cơ bản. Đặt mọi p=0 cho tổng nhu cầu và mọi đóng góp nhu cầu bằng 0, dù cấu trúc cây vẫn có các đường.

Trên cây nhỏ, duyệt x<y rồi cộng p[x]p[y] cho từng cạnh hoặc đỉnh trên đường để đối chiếu. Không dùng size theo số đỉnh thay mass ở một phía rồi chỉ kiểm tra trường hợp p đều 1, vì khi đó lỗi có thể bị che.

Nếu nhân mọi p với c, tổng có nhu cầu nhân c^2, khác việc nhân trọng số cạnh chỉ tạo hệ số c. Phân biệt hệ số thuộc đầu mút với chi phí của đối tượng trên đường.

### Kiểm tra giới hạn lớn

Chuỗi dài làm kích thước phía và tổng khoảng cách lớn, đồng thời kiểm tra cách duyệt lặp không phụ thuộc ngăn xếp đệ quy. Sao lớn làm bậc tâm tới n-1, kiểm tra vòng tính đỉnh có thật sự tuyến tính theo bậc.

Một cây nhiều tầng kiểm tra nhánh phía cha tại các đỉnh không gần gốc. Các trọng số 0 xen kẽ với 1000 kiểm tra công thức đếm đường không bị phụ thuộc nhầm vào chi phí cạnh.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Vì sao số cặp dùng một cạnh là s(n-s)?

Bỏ cạnh chia cây thành hai phía. Đường dùng cạnh đúng khi hai đầu khác phía, có s lựa chọn ở bên này và n-s ở bên kia. Chọn theo hai phía đã tạo mỗi cặp không thứ tự một lần.

### Câu 2. Có phải chia tích đó cho 2 vì cặp không thứ tự không?

Không. Hai phía đóng vai trò chọn đầu mút khác nhau, mỗi cặp chỉ được tạo một lần. Nếu đề xét cả (x,y) và (y,x), khi đó mới nhân thêm 2.

### Câu 3. Gốc hóa tại đỉnh khác có làm đóng góp cạnh đổi không?

Không. Kích thước s có thể đổi thành n-s, nhưng tích không đổi. Gốc chỉ phục vụ cách tính phía của mỗi cạnh, không thay đường trên cây.

### Câu 4. Nhánh phía cha của u có kích thước bao nhiêu?

Bằng n-subtreeSize[u], gồm mọi đỉnh ngoài cây con u. Nó không phải size[parent[u]], vì cây con của cha còn chứa u và có thể không gồm toàn bộ phía trên.

### Câu 5. Tại sao số đường chứa một lá là n-1 mà không phải 0?

Theo bài chính, đầu mút cũng được tính. Lá là đầu của một đường tới mỗi đỉnh khác. Nếu chỉ tính nằm bên trong thì lá mới có đóng góp 0.

### Câu 6. Vì sao không duyệt mọi cặp nhánh để tính đỉnh?

Một đỉnh có thể có n-1 nhánh trong cây sao. Duyệt cặp nhánh tốn bậc hai. Tổng tiền tố kích thước nhánh đếm cùng các cặp trong O(degree[u]), tổng toàn cây O(n).

### Câu 7. Cạnh trọng số 0 có thể bỏ trước khi tính không?

Không. Nó vẫn nằm trên một số đường và nối hai vùng. Đóng góp chi phí của nó bằng 0 nhưng cấu trúc và lượt dùng của các đối tượng khác còn phụ thuộc nó.

### Câu 8. Vì sao một khoảng cách vừa long long chưa đủ bảo đảm cả bài an toàn?

Tổng có tới O(n^2) cặp và nhiều tích đóng góp. Một tổng toàn cây có thể lớn hơn rất nhiều từng khoảng cách riêng. Phải tính cận cuối cùng theo n và trọng số, không chỉ từng cạnh.

### Câu 9. Nếu hỏi tổng giá trị các đỉnh trên mọi đường thì dùng hệ số nào?

Dùng V_u nếu tính cả đầu mút, hoặc I_u=V_u-(n-1) nếu chỉ tính đỉnh nội bộ. Nhân a[u] với hệ số đó và cộng theo u.

### Câu 10. Nếu cặp x=x được thêm vào thì tổng khoảng cách đổi ra sao?

Không đổi vì đường rỗng có khoảng cách 0 và không dùng cạnh. Số đường chứa một đỉnh u tăng thêm 1 cho chính đường (u,u), theo quy tắc tính đỉnh của bài.

### Câu 11. Có dùng s(n-s) khi chỉ hỏi một danh sách q cặp không?

Không. Tích đó đếm mọi cặp khác phía. Danh sách cụ thể cần đếm lượt dùng theo chính các đường được hỏi, chẳng hạn bằng hiệu trên cây và LCA cho phần cạnh.

### Câu 12. Công thức có giải tổng cạnh lớn nhất trên mọi đường không?

Không bằng cùng hệ số. Tổng khoảng cách là tổng cộng được theo từng cạnh, còn cực đại là phép phi tuyến. Muốn tính tổng cực đại phải có cách phân loại đóng góp khác được chứng minh.

Tính đóng góp thay việc duyệt mọi cặp bằng việc đếm số lần một đối tượng xuất hiện trong toàn tổng. Trên cây, cắt cạnh cho hai phía và cắt đỉnh cho các nhánh, nên những hệ số đó lấy được từ kích thước cây con. Khi giữ rõ quy tắc cặp, đầu mút và giới hạn số học, một phép DP size tuyến tính đủ để tính các tổng mà cách xét từng đường riêng sẽ rất tốn kém.