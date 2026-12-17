# Chuyển gốc bằng rerooting và thông tin từ phía cha

Một lượt DP từ con lên cha thường cho biết lời giải trong từng cây con. Nhưng nếu cần kết quả khi đặt tâm hoặc gốc tại **mọi đỉnh**, các đỉnh ở phía cha của một cây con chưa được tính tới.

Chạy lại DP từ đầu cho mỗi gốc có thể mất O(n²). Rerooting tái sử dụng thông tin qua từng cạnh: trước hết tính những gì nằm phía dưới, sau đó truyền phần còn lại từ cha xuống con. Mục tiêu là có đủ thông tin từ mọi phía của mỗi đỉnh mà không lặp lại toàn bộ công việc.

Bài học dùng tổng khoảng cách có trọng số làm ví dụ chính, rồi mở rộng cách loại một nhánh cho phép lấy lớn nhất và phép nhân theo môđun. Mọi công thức sẽ nêu rõ phạm vi dữ liệu và đỉnh mà khoảng cách được đo từ đó.

## 1. Rerooting thay đổi cách nhìn, không cần sửa cạnh

Cho một cây vô hướng T có n đỉnh. Cần tính một giá trị ans[u] ứng với mỗi đỉnh u, chẳng hạn:

- Tổng khoảng cách từ u tới mọi đỉnh.
- Khoảng cách xa nhất từ u.
- Số tập đỉnh liên thông chứa u.
- Giá trị tối ưu khi u làm điểm kết nối hoặc làm gốc theo điều kiện đề.

Chọn tạm một gốc r, thường là 1, để tạo parent và thứ tự duyệt. Gốc này giúp tổ chức phép tính; nó không nhất thiết là đối tượng cần tối ưu hoặc là gốc bắt buộc của bài.

Rerooting không yêu cầu liên tục xóa cạnh, xoay con trỏ hay chạy lại DFS với một cây mới. Ta giữ nguyên parent của gốc tạm và tính các thông điệp theo hai chiều cạnh.

### 1.1. Tại sao chỉ DP cây con chưa đủ?

Xét đường 1–2–3–4, gốc tạm là 1.

Nếu down[3] là tổng khoảng cách từ 3 tới các đỉnh trong cây con 3, nó chỉ thấy {3,4}. Nhưng đáp án tại 3 phải còn tính {1,2}, nằm về phía cha.

Lấy down[u] làm đáp án toàn cây chỉ đúng ở gốc tạm, hoặc trong một bài thực sự chỉ hỏi phạm vi cây con.

Các phần nằm ngoài T_u không biến mất chỉ vì u đang được xem là một đỉnh cần xuất đáp án.

### 1.2. Khi nào đáng dùng rerooting?

Kỹ thuật phù hợp khi:

- Cấu trúc là cây hoặc rừng có thể xử lý theo từng thành phần.
- Bài toán con ở một phía của một cạnh có thể tóm tắt bằng trạng thái đủ nhỏ.
- Khi chuyển sang đầu kia của cạnh, có cách ghép thông tin từ các phía còn lại.
- Tổng chi phí tính thông điệp cho mọi hướng cạnh nằm trong giới hạn.

Nếu mỗi trạng thái là một bảng dài K và phép gộp mất O(K²), việc có hai lượt duyệt không tự biến tổng thời gian thành O(n). Phải tính chi phí của trạng thái và phép loại nhánh.

## 2. Cắt một cạnh để hiểu hai phía

Với cạnh u–v của cây, xóa cạnh đó chia cây thành đúng hai thành phần:

- Phía chứa u.
- Phía chứa v.

Mọi đường đi từ một đỉnh ở phía u tới một đỉnh ở phía v phải qua cạnh u–v.

Đây là cấu trúc mà rerooting khai thác: thông tin gửi từ u sang v phải mô tả **phía chứa u sau khi bỏ cạnh u–v**. Nó không được chứa lại phần phía v, nếu không ta sẽ gửi dữ liệu của nhánh v quay về chính nhánh đó.

### 2.1. Ba phần của thông tin gửi xuống một con

Đặt gốc tạm r. Xét con v của u.

Phần nằm ngoài T_v gồm:

1. Chính đỉnh u.
2. Các cây con của những con khác của u, tức các nhánh anh em của v.
3. Phần nằm phía cha của u, ngoài T_u.

Bỏ sót phần 3 làm thông tin không truyền được xa từ gốc xuống. Bỏ sót phần 1 có thể sai ở lá hoặc trong bài có dữ liệu tại mọi đỉnh.

Dùng toàn bộ dp[u] mà không bỏ phần của v lại đếm T_v hai lần.

### 2.2. Hai hệ tọa độ cần phân biệt

Giả sử u–v có độ dài w.

Một tổng khoảng cách của các đỉnh ngoài T_v được đo từ u chưa phải tổng được đo từ v. Khi chuyển điểm đo từ u sang v, mỗi khoảng cách ngoài T_v tăng đúng w.

Vì vậy thông điệp cần có đủ số lượng hoặc khối lượng để chuyển điểm đo:

~~~text
tổng mới = tổng cũ + khối lượng * w
~~~

Chỉ gửi một tổng mà bỏ số lượng có thể không đủ để thực hiện bước qua cạnh.

Với bài lấy khoảng cách lớn nhất, bước chuyển thường là cộng w một lần vào giá trị lớn nhất; với bài đếm cấu hình có thể là một phép biến đổi khác.

## 3. Ví dụ chính: tổng khoảng cách có khối lượng

Mỗi đỉnh x có khối lượng c[x] không âm, chẳng hạn số người hoặc nhu cầu tại địa điểm đó. Mỗi cạnh có độ dài không âm.

Với từng u, cần tính:

~~~text
ans[u] = tổng c[x] * dist(u,x)
với x chạy trên mọi đỉnh của cây
~~~

dist là tổng độ dài các cạnh trên đường duy nhất. Chính u cũng nằm trong tổng nhưng đóng góp c[u]*0 = 0.

Khi mọi c[x]=1 và mọi cạnh dài 1, đây là tổng khoảng cách thông thường tới mọi đỉnh, như dạng bài [CSES — Tree Distances II](https://cses.fi/problemset/task/1133).

### 3.1. Trạng thái từ cây con

Chọn gốc tạm r. Gọi T_u là cây con theo **gốc tạm này**, cố định trong suốt thuật toán.

Định nghĩa:

~~~text
mass[u] = tổng c[x] với x thuộc T_u

down[u] = tổng c[x] * dist(u,x)
          với x thuộc T_u
~~~

Lưu ý:

- mass[u] gồm cả c[u].
- down[u] đo từ u, không đo từ r.
- down[u] không chứa bất kỳ đỉnh nào ngoài T_u.

Tại lá:

~~~text
mass[u] = c[u]
down[u] = 0
~~~

Một lá có khối lượng lớn vẫn có down=0 vì mọi khối lượng trong cây con nằm ngay tại nó.

### 3.2. Ghép thông tin con vào cha

Với con v của u và độ dài cạnh w:

~~~text
mass[u] += mass[v]
down[u] += down[v] + mass[v] * w
~~~

Giải thích: với x trong T_v,

~~~text
dist(u,x) = w + dist(v,x)
~~~

Nhân với c[x] rồi cộng qua mọi x:

~~~text
tổng từ u tới T_v
= down[v] + w * mass[v]
~~~

Khởi tạo tại u:

~~~text
mass[u] = c[u]
down[u] = 0
~~~

Sau đó ghép mọi con. Mỗi đỉnh thuộc đúng một nhánh con hoặc chính u nên không trùng phạm vi.

### 3.3. Trạng thái từ phía cha

Định nghĩa:

~~~text
up[u] = tổng c[x] * dist(u,x)
        với x nằm ngoài T_u
~~~

Đây là tổng khoảng cách tới toàn bộ phần phía ngoài, không chỉ tới parent[u].

Tại gốc tạm r:

~~~text
up[r] = 0
~~~

vì ngoài T_r là tập rỗng.

Đáp án toàn cây:

~~~text
ans[u] = down[u] + up[u]
~~~

Hai phạm vi rời nhau và hợp thành toàn bộ đỉnh.

Lối tách DP thành thông tin trong cây con và ngoài cây con cũng được dùng trong [USACO Guide — Solving For All Roots](https://usaco.guide/gold/all-roots). Các trạng thái khối lượng trong bài này được định nghĩa riêng để dẫn công thức cho cạnh có độ dài.

## 4. Dẫn công thức truyền up từ u xuống v

Gọi W là tổng khối lượng toàn cây:

~~~text
W = mass[r]
~~~

Xét con v của u, cạnh dài w.

Trước tiên cần tổng tới các đỉnh ngoài T_v, nhưng đang đo từ u. Từ toàn bộ đóng góp tại u, bỏ phần T_v:

~~~text
outsideAtU
= up[u] + down[u]
  - (down[v] + mass[v]*w)
~~~

Phần bị trừ phải là đóng góp T_v **đo từ u**, nên có thêm mass[v]*w. Chỉ trừ down[v] là chưa loại hết nhánh.

Khối lượng ngoài T_v là:

~~~text
outsideMass = W - mass[v]
~~~

Khi đo từ v, mỗi đỉnh ngoài T_v nằm qua u, nên khoảng cách tăng w:

~~~text
up[v]
= outsideAtU + (W - mass[v])*w
~~~

Gộp lại:

~~~text
up[v]
= up[u] + down[u]
  - down[v] - mass[v]*w
  + (W - mass[v])*w
~~~

### 4.1. Chính đỉnh u có bị bỏ sót không?

Trong outsideAtU, đỉnh u thuộc phạm vi ngoài T_v nhưng có khoảng cách 0 từ u, nên không xuất hiện như một số hạng khác 0.

Tuy nhiên c[u] nằm trong W−mass[v]. Khi đi từ u sang v, nó được cộng c[u]*w đúng như cần thiết.

Nếu dùng ngoài T_v chỉ gồm các nhánh anh em mà không tính khối lượng tại u, công thức sẽ thiếu đóng góp của u tại v.

### 4.2. Nhánh của v không được gửi lại cho v

Số hạng:

~~~text
down[v] + mass[v]*w
~~~

đã mô tả toàn bộ T_v ở điểm đo u. Trừ nó trước khi đổi điểm đo bảo đảm up[v] chỉ có các đỉnh ngoài T_v.

Nếu lấy:

~~~text
up[v] = ans[u] + W*w
~~~

mà không loại nhánh v, mọi đỉnh trong T_v vừa nằm trong down[v] vừa bị tính lại qua đường đi ngược u. Kết quả có thể lớn bất thường dù các giá trị đều không âm.

### 4.3. Trường hợp W = 0

Nếu mọi c[x]=0:

~~~text
mass = 0
down = 0
up = 0
ans = 0
~~~

Không cần chia cho W hoặc xử lý khoảng cách trung bình. Tổng có trọng số bằng 0 tại mọi đỉnh là đáp án hợp lệ.

Một đỉnh có c[u]=0 riêng lẻ vẫn là một vị trí cần tính ans[u]; nó có thể có tổng lớn vì cách xa những khối lượng khác.

## 5. Công thức chuyển trực tiếp đáp án

Từ ans[u]=down[u]+up[u], ta có thể suy:

~~~text
ans[v]
= down[v] + up[v]
= ans[u] + (W - 2*mass[v])*w
~~~

Đây là dạng ngắn để tính mọi đáp án sau khi đã có mass và ans[r]=down[r].

### 5.1. Dẫn bằng hai phía của cạnh

Khi chuyển điểm đo từ u sang v:

- Đối với khối lượng trong T_v, khoảng cách giảm w.
- Đối với khối lượng ngoài T_v, khoảng cách tăng w.

Vì vậy thay đổi tổng là:

~~~text
-mass[v]*w + (W-mass[v])*w
= (W-2*mass[v])*w
~~~

Không phải “mọi đỉnh cùng gần hơn một cạnh” hay “gốc thay đổi nên depth giảm hết”. Hai phía chuyển theo hai hướng ngược nhau.

### 5.2. Trường hợp không trọng số, mỗi đỉnh một đơn vị

Nếu c[x]=1 và w=1:

~~~text
mass[v] = size[v]
W = n

ans[v] = ans[u] + n - 2*size[v]
~~~

Công thức này thường xuất hiện trong các bài tổng khoảng cách đổi gốc, nhưng chỉ là trường hợp riêng.

Nếu có độ dài w khác 1, phải nhân w. Nếu có khối lượng không đồng đều, phải dùng mass thay size.

### 5.3. Chọn một cách cài đặt, giữ một cách giải thích đầy đủ

Có thể:

- Lưu down và up tách biệt, rồi lấy tổng.
- Chỉ lưu mass, down tại gốc và mọi ans theo công thức trực tiếp.

Cả hai đều O(n) cho bài này.

Lưu up làm phạm vi phía cha rõ hơn và giúp học cách thiết kế rerooting tổng quát. Công thức ans trực tiếp ngắn hơn khi mục tiêu chỉ là tổng khoảng cách.

Không cần chạy hai thuật toán độc lập trong mã nộp chỉ để thu cùng đáp án, nếu đã có chứng minh và kiểm thử phù hợp.

## 6. Ví dụ đầy đủ trên cây sáu đỉnh

Khối lượng:

~~~text
c[1..6] = 1,2,1,0,3,1
~~~

Cạnh có độ dài:

~~~text
1–2: 2
1–3: 1
2–4: 3
2–5: 1
3–6: 4
~~~

Chọn gốc tạm 1.

~~~mermaid
graph TD
    N1["1: khối lượng 1"] -->|"2"| N2["2: khối lượng 2"]
    N1 -->|"1"| N3["3: khối lượng 1"]
    N2 -->|"3"| N4["4: khối lượng 0"]
    N2 -->|"1"| N5["5: khối lượng 3"]
    N3 -->|"4"| N6["6: khối lượng 1"]
~~~

Tổng khối lượng W=8.

### 6.1. Lượt từ con lên cha

Lá 4,5,6 đều có down=0. Khối lượng lần lượt là 0,3,1.

Tại 2:

~~~text
mass[2] = 2 + 0 + 3 = 5
down[2] = 0 + 0*3 + 0 + 3*1 = 3
~~~

Tại 3:

~~~text
mass[3] = 1 + 1 = 2
down[3] = 0 + 1*4 = 4
~~~

Tại 1:

~~~text
mass[1] = 1 + 5 + 2 = 8
down[1] = (3+5*2) + (4+2*1)
        = 13 + 6
        = 19
~~~

### 6.2. Lượt từ cha xuống con

Với con 2:

~~~text
outsideAt1 = 19 - (3+5*2) = 6
up[2] = 6 + (8-5)*2 = 12
ans[2] = 3+12 = 15
~~~

Với con 3:

~~~text
outsideAt1 = 19 - (4+2*1) = 13
up[3] = 13 + (8-2)*1 = 19
ans[3] = 4+19 = 23
~~~

Tại 2, truyền xuống 5:

~~~text
outsideAt2 = up[2]+down[2] - (down[5]+mass[5]*1)
           = 12+3-3
           = 12

up[5] = 12 + (8-3)*1 = 17
~~~

Phần ngoài T_5 gồm cả 2,4,1,3,6. Nó không chỉ gồm các đỉnh kề với 5.

### 6.3. Bảng kết quả

| u | mass[u] | down[u] | up[u] | ans[u] |
|---:|---:|---:|---:|---:|
| 1 | 8 | 19 | 0 | 19 |
| 2 | 5 | 3 | 12 | 15 |
| 3 | 2 | 4 | 19 | 23 |
| 4 | 0 | 0 | 39 | 39 |
| 5 | 3 | 0 | 17 | 17 |
| 6 | 1 | 0 | 47 | 47 |

Đỉnh 4 có khối lượng 0 nhưng ans[4]=39, vì mục tiêu đo nhu cầu ở các đỉnh khác từ vị trí 4.

### 6.4. Đối chiếu trực tiếp ở đỉnh 2

Các khoảng cách từ 2:

~~~text
đến 1: 2, nhân khối lượng 1 -> 2
đến 2: 0, nhân khối lượng 2 -> 0
đến 3: 3, nhân khối lượng 1 -> 3
đến 4: 3, nhân khối lượng 0 -> 0
đến 5: 1, nhân khối lượng 3 -> 3
đến 6: 7, nhân khối lượng 1 -> 7
~~~

Tổng 2+3+3+7 = 15.

Đối chiếu ans[4] bằng công thức cạnh:

~~~text
ans[4] = ans[2] + (8-2*0)*3 = 39
~~~

Khi đi về nhánh không có khối lượng, mọi khối lượng ở phía còn lại đều xa thêm 3.

## 7. Hai lượt theo thứ tự phụ thuộc

Cần một lịch bảo đảm:

- Tính down[u] sau khi đã có mọi down[v] của con.
- Tính up[v] sau khi đã có up[u] của cha.

Tạo order có cha đứng trước con. Có thể dùng một vector như hàng đợi:

~~~text
parent[root] = root
order = [root]

với từng u theo order:
    với mỗi láng giềng v khác parent[u]:
        parent[v] = u
        thêm v vào order
~~~

Sau đó:

1. Duyệt order ngược để tính mass và down.
2. Đặt up[root]=0.
3. Duyệt order thuận để truyền up xuống con.

Không phải dựng lại parent khi “chuyển gốc” tới v. Các cây con T_v trong công thức luôn theo gốc tạm ban đầu.

### 7.1. Vì sao thứ tự hàng đợi cũng dùng được?

Bài tổng khoảng cách không cần cây con xuất hiện liên tiếp trong order. Nó chỉ cần cha trước con ở lượt thuận và con trước cha ở lượt ngược.

BFS tạo được quan hệ này. DFS đúng cách cũng tạo được.

Nếu bài khác dùng đoạn Euler của cây con, thứ tự BFS không thay thế preorder DFS. Rerooting và flatten cây con có thể cùng dùng trên một cây nhưng dựa vào những tính chất lịch duyệt khác nhau.

### 7.2. Không truyền up trước khi down hoàn tất

Công thức up[v] dùng down[u], down[v] và mass[v]. Những giá trị đó phải là kết quả cuối cùng.

Một lượt đi từ gốc xuống chưa thể biết đầy đủ tổng trong những cây con sâu. Vì vậy thuật toán cần hoàn tất lượt đi lên trước, rồi mới truyền thông tin phía ngoài.

### 7.3. Không cần hoàn tác nếu dùng các mảng riêng

Một kiểu cài đặt khác tạm sửa DP của u và v để giả lập đổi gốc, đệ quy xuống v rồi khôi phục. Cách đó có thể đúng nhưng dễ thiếu bước hoàn tác và làm ảnh hưởng con kế tiếp.

Với down/up hoặc thông điệp theo hướng cạnh, ta chỉ ghi kết quả vào vị trí tương ứng, không thay đổi dữ liệu đã tính của nhánh khác. Mã minh họa dùng cách này.

## 8. Chương trình C++17 đầy đủ cho tổng khoảng cách có khối lượng

### 8.1. Đầu vào và đầu ra

Đầu vào:

~~~text
n
c[1] c[2] ... c[n]
n - 1 dòng:
    u v w
~~~

Giả định minh họa:

- 1 <= n <= 200000.
- 0 <= c[u] <= 100.
- 0 <= w <= 1000.
- Nhãn đỉnh thuộc 1..n.
- Đầu vào là một cây vô hướng hợp lệ.
- Cấu trúc, khối lượng và độ dài tĩnh.

Với mỗi u từ 1 đến n, in một dòng ans[u].

Các giới hạn khối lượng và độ dài được chọn để tổng trong chương trình vừa long long. Khi dùng cho đề khác, cần ước lượng lại theo giới hạn thật.

### 8.2. Mã nguồn

~~~cpp
#include <iostream>
#include <vector>

using namespace std;

struct Edge {
    int to;
    long long length;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) {
        return 0;
    }

    vector<long long> nodeMass(n + 1);
    for (int u = 1; u <= n; ++u) {
        cin >> nodeMass[u];
    }

    vector<vector<Edge>> adj(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        adj[u].push_back({v, w});
        adj[v].push_back({u, w});
    }

    const int root = 1;
    vector<int> parent(n + 1, 0);
    vector<int> order;
    order.reserve(n);

    parent[root] = root;
    order.push_back(root);

    // Every parent is processed before its children.
    for (size_t head = 0; head < order.size(); ++head) {
        int u = order[head];

        for (const Edge& e : adj[u]) {
            int v = e.to;
            if (v == parent[u]) {
                continue;
            }

            parent[v] = u;
            order.push_back(v);
        }
    }

    vector<long long> mass = nodeMass;
    vector<long long> down(n + 1, 0);
    vector<long long> up(n + 1, 0);

    // First pass: information inside each fixed subtree.
    for (int i = static_cast<int>(order.size()) - 1;
         i >= 0; --i) {
        int u = order[i];

        for (const Edge& e : adj[u]) {
            int v = e.to;
            if (v == parent[u]) {
                continue;
            }

            mass[u] += mass[v];
            down[u] += down[v] + mass[v] * e.length;
        }
    }

    long long totalMass = mass[root];
    up[root] = 0;

    // Second pass: information outside each fixed subtree.
    for (int u : order) {
        for (const Edge& e : adj[u]) {
            int v = e.to;
            if (v == parent[u]) {
                continue;
            }

            long long childAtU =
                down[v] + mass[v] * e.length;

            long long outsideAtU =
                up[u] + down[u] - childAtU;

            long long outsideMass =
                totalMass - mass[v];

            up[v] =
                outsideAtU + outsideMass * e.length;
        }
    }

    for (int u = 1; u <= n; ++u) {
        cout << down[u] + up[u] << '\n';
    }

    return 0;
}
~~~

### 8.3. Mỗi biến đang đo từ đâu?

| Biến | Phạm vi | Điểm đo |
|---|---|---|
| down[v] | T_v | v |
| childAtU | T_v | u |
| outsideAtU | Ngoài T_v | u |
| up[v] | Ngoài T_v | v |

Dòng chuyển từ down[v] sang childAtU cộng mass[v]*w.

Dòng chuyển từ outsideAtU sang up[v] cộng outsideMass*w.

Hai bước cùng cộng độ dài qua cạnh vì đều đổi điểm đo sang đầu kia đối với một tập nằm hẳn ở một phía. Dấu trừ chỉ xuất hiện khi loại nhánh khỏi tổng tại u.

### 8.4. Đầu vào và đầu ra ví dụ

~~~text
6
1 2 1 0 3 1
1 2 2
1 3 1
2 4 3
2 5 1
3 6 4
~~~

Đầu ra dự kiến:

~~~text
19
15
23
39
17
47
~~~

Đầu ra có thứ tự nhãn đỉnh, không phải thứ tự order. Hai thứ tự có thể khác nhau tùy danh sách cạnh.

### 8.5. Phiên bản rút gọn chỉ tính ans

Sau lượt mass/down, có thể thay lượt up bằng:

~~~cpp
vector<long long> answer(n + 1, 0);
answer[root] = down[root];

for (int u : order) {
    for (const Edge& e : adj[u]) {
        int v = e.to;
        if (v == parent[u]) {
            continue;
        }

        answer[v] =
            answer[u]
            + (totalMass - 2LL * mass[v]) * e.length;
    }
}
~~~

Đây là phần thay thế cho lượt tính up nếu chọn cài đặt trực tiếp ans. Không dùng answer[v] như down[v] trong một công thức khác; answer chứa toàn bộ cây.

Mảng mass[v] vẫn là khối lượng T_v theo gốc tạm ban đầu. Không đổi nó thành W−mass[v] sau khi tính answer[v].

### 8.6. Một đỉnh và dữ liệu không có khối lượng

Với n=1:

~~~text
mass[1] = c[1]
down[1] = 0
up[1] = 0
ans[1] = 0
~~~

Khoảng cách từ vị trí duy nhất đến khối lượng tại đó là 0.

Với nhiều đỉnh nhưng tất cả c bằng 0, mọi ans cũng bằng 0. Không báo không thể và không cần một nhánh đặc biệt trong mã.

## 9. Chứng minh đúng theo hai lượt

### 9.1. Lượt thứ nhất

Giả sử mass và down tại mọi con v của u đã đúng.

T_u chia thành chính u và các T_v rời nhau. Tổng khối lượng bằng c[u]+tổng mass[v].

Với mỗi nhánh, mọi đường từ u tới x trong T_v đi qua cạnh u–v. Vì thế đóng góp nhánh đo từ u đúng là down[v]+mass[v]*w.

Cộng các phần cho đúng mass[u] và down[u]. Lá là cơ sở với down=0 và mass=c[u]. Duyệt ngược order bảo đảm giả thiết quy nạp.

### 9.2. Lượt thứ hai

Tại gốc, up[root]=0 đúng vì ngoài cây gốc là rỗng.

Giả sử up[u] đã đúng. Tổng tại u tới toàn cây là up[u]+down[u]. Loại đóng góp T_v đo từ u cho đúng tổng ngoài T_v tại u.

Đổi điểm đo sang v làm tăng w cho mọi đơn vị khối lượng ngoài T_v; số đơn vị là W−mass[v]. Công thức cho đúng up[v].

Duyệt order thuận bảo đảm cha được tính trước con. Bằng quy nạp theo độ sâu, mọi up đúng.

### 9.3. Ghép câu trả lời

T_u và phần ngoài T_u rời nhau, bao phủ toàn cây. Cả hai tổng đều đo từ u.

Vậy down[u]+up[u] bằng tổng c[x]*dist(u,x) theo yêu cầu.

Chứng minh không cần thay parent hay cấu trúc cây sau mỗi đáp án. “Mọi gốc” được thể hiện bằng đủ thông tin tới hai phía, không bằng n lần duyệt lại.

## 10. Độ phức tạp và kiểu số

Cây có n−1 cạnh. Mỗi lần quét qua toàn bộ danh sách kề xét 2(n−1) bản ghi.

Mã có:

- Một lượt tạo parent/order.
- Một lượt ngược tính down.
- Một lượt thuận tính up.
- Một lượt xuất đáp án.

Mỗi thao tác tại một cạnh dùng O(1) phép toán.

~~~text
Thời gian: O(n)
Bộ nhớ: O(n)
~~~

Không có vòng quét mọi nhánh anh em riêng cho từng con, nên cây hình sao vẫn tuyến tính.

### 10.1. Vì sao không O(n²) như chạy lại từ mọi gốc?

Nếu chọn từng u rồi DFS toàn cây để tính ans[u], có n lượt, mỗi lượt O(n).

Trong rerooting, một đóng góp nhánh được tính một lần trong down và được dùng lại. Truyền qua một cạnh chỉ cần loại phần đã biết và đổi điểm đo, không cộng lại từng đỉnh bên trong.

Số thông tin theo hướng cạnh chỉ là 2(n−1), tuyến tính theo kích thước cây.

### 10.2. Tổng và phép nhân cần kiểu rộng

Với giới hạn minh họa:

~~~text
tổng khối lượng <= 200000 * 100 = 20000000
khoảng cách bất kỳ <= 199999 * 1000
~~~

Một cận thô cho ans là tích hai giá trị trên, nhỏ hơn 4*10^15. long long đủ.

Các biến nodeMass, mass, down, up, độ dài và kết quả trung gian đều dùng long long. Nếu khai báo mass và w là int rồi nhân trước khi gán vào long long, phép nhân có thể tràn ở kiểu int.

Trong công thức trực tiếp, W−2*mass[v] có thể âm dù khối lượng và đáp án đều không âm. Không dùng kiểu số không dấu cho hiệu này.

### 10.3. Giới hạn mới cần cận mới

Nếu n=200000, c và w đều có thể tới 10^9, tổng có thể vượt 64 bit.

Không chọn long long chỉ vì chương trình mẫu dùng nó. Cần tính cận tổng và trung gian theo dữ kiện thật, rồi chọn kiểu rộng hơn hoặc xử lý theo môđun nếu mục tiêu đề cho phép.

Tổng khoảng cách có thể khác kiểu đếm số đỉnh, dù hai biến đều được gọi là “số lượng” trong câu chuyện.

## 11. Từ down/up đến thông điệp hai chiều cạnh

Cách nhìn tổng quát hơn giúp thiết kế rerooting cho phép toán khác.

Với cạnh u–v, định nghĩa thông điệp M(u→v):

~~~text
thông tin của thành phần chứa u sau khi bỏ cạnh u–v,
được biểu diễn tại điểm biên u
~~~

Thông điệp không bao gồm phía v.

Để tạo M(u→v), dùng dữ liệu tại u và mọi thông điệp đi vào u từ các láng giềng x khác v.

### 11.1. Ba thao tác nên được tách rõ

**Chuyển qua cạnh — lift.**

Biến thông tin của phía x, đang biểu diễn tại x, thành đóng góp nhìn từ u.

**Ghép các nhánh — merge.**

Kết hợp những đóng góp của các phía độc lập.

**Thêm dữ liệu tại đỉnh — attach.**

Đưa chính u vào trạng thái hoặc áp dụng điều kiện biên tại u.

Mã giả:

~~~text
M(u -> v)
= attach_u(
    merge của lift(M(x -> u), cạnh x-u)
    với mọi x thuộc N(u), x khác v
  )
~~~

Đáp án tại u dùng tất cả láng giềng, không loại v nào.

Thông tin attach có thể khác thao tác cuối lấy đáp án. Trong một DP có điều kiện, thông điệp đi ra phải đủ tương thích với bên nhận, còn câu trả lời toàn cây có thể chấp nhận nhiều trạng thái hơn.

### 11.2. Trạng thái (khối lượng, tổng khoảng cách)

Với bài chính, thông điệp tại phía gửi có dạng:

~~~text
(M,S)
M = khối lượng của phần đó
S = tổng khoảng cách có khối lượng, đo từ đỉnh gửi
~~~

Qua cạnh dài w:

~~~text
lift(M,S,w) = (M, S+M*w)
~~~

Ghép:

~~~text
merge((M1,S1),(M2,S2)) = (M1+M2, S1+S2)
~~~

Thêm chính u:

~~~text
attach_u(M,S) = (M+c[u], S)
~~~

Đỉnh u tăng khối lượng nhưng khoảng cách từ u tới chính nó bằng 0.

Vì merge là cộng theo từng trường, loại một nhánh có thể dùng trừ. Khi thay merge bằng max, tích hay một phép tổng hợp khác, bước “loại v” cần cách khác.

### 11.3. Lịch tính mọi thông điệp

Với gốc tạm:

- Lượt con lên cha tính M(v→u) cho mỗi con v và cha u.
- Lượt cha xuống con tính M(u→v), khi các thông điệp từ những phía khác của u đã sẵn sàng.

Tại thời điểm xử lý u trong lượt thuận:

- Thông điệp từ các con đã có từ lượt ngược.
- Thông điệp từ cha đã có từ bước xử lý cha.
- Vì vậy đủ mọi thông điệp đi vào u.

Không có phụ thuộc vòng: thông điệp M(u→v) loại chính phía v, nên không cần đọc M(v→u) để rồi gửi nguyên nó quay lại mà không qua phép loại.

## 12. Vấn đề chính: gộp tất cả trừ một nhánh

Giả sử u có d láng giềng và các đóng góp nhìn từ u là:

~~~text
A[0], A[1], ..., A[d-1]
~~~

Để gửi sang láng giềng thứ i, cần ghép mọi A[j] trừ A[i], rồi thêm dữ liệu tại u.

Làm trực tiếp bằng một vòng j cho từng i tốn O(d²) tại u. Cây hình sao có d≈n sẽ làm toàn thuật toán bậc hai.

### 12.1. Khi phép ghép có phép loại đơn giản

Với tổng:

~~~text
tất_cả_trừ_i = total - A[i]
~~~

Phải trừ đúng đóng góp ở cùng hệ quy chiếu. Trong bài khoảng cách, A[i] của con v là down[v]+mass[v]*w, không chỉ down[v].

Nếu trạng thái là một cặp khối lượng và tổng, cần loại đúng cả hai trường khi cần gửi.

### 12.2. Prefix và suffix cho phép ghép kết hợp

Giả sử merge là một phép kết hợp, có phần tử đơn vị e.

Tạo:

~~~text
pref[0] = e
pref[i+1] = merge(pref[i], A[i])

suff[d] = e
suff[i] = merge(A[i], suff[i+1])
~~~

Khi loại nhánh i:

~~~text
withoutI = merge(pref[i], suff[i+1])
~~~

Tạo hai mảng O(d), rồi mỗi lần loại một nhánh O(1) phép ghép. Tổng tại u là O(d) nếu trạng thái và merge có chi phí hằng số.

Nếu d=0, chỉ có pref[0]=suff[0]=e. Nếu d=1, loại nhánh duy nhất cho e, rồi attach_u xử lý đúng phần chỉ có u.

### 12.3. Không bắt buộc có phép chia hoặc nghịch đảo

Prefix/suffix không xóa một nhánh bằng phép nghịch đảo. Nó xây sẵn hai phần không chứa nhánh đó rồi ghép chúng.

Nhờ vậy có thể dùng cho:

- Tổng.
- Min/max với đơn vị thích hợp.
- Tích theo môđun.
- Các trạng thái có phép kết hợp khác.

Nếu phép ghép phụ thuộc thứ tự, phải giữ thứ tự nhất quán: pref là phần bên trái, suff là phần bên phải. Không hoán đổi A[i] và suff[i+1] chỉ vì các ví dụ tổng hoặc tích đều giao hoán.

Với những bài mà các nhánh không có thứ tự về ý nghĩa, phép ghép thường giao hoán hoặc cần một lập luận rằng thứ tự đã chọn không làm đổi đáp án.

### 12.4. Đơn vị của phép ghép không phải lúc nào cũng là 0

| Phép ghép | Đơn vị thường dùng |
|---|---|
| Tổng | 0 |
| Tích | 1 |
| Max tổng quát | −vô cực |
| Min tổng quát | +vô cực |
| Cặp (khối lượng,tổng) cộng từng trường | (0,0) |

Trong bài max khoảng cách cho phép chọn chính u, có thể thêm ứng viên 0 tại u. Điều đó không đồng nghĩa max của một tập rỗng luôn bằng 0 trong mọi DP.

Một đơn vị sai có thể chỉ lộ tại gốc, lá hoặc khi mọi giá trị đều âm.

## 13. Ví dụ max: khoảng cách xa nhất từ mọi đỉnh

Giả sử cạnh có độ dài không âm, cần:

~~~text
ecc[u] = max dist(u,x) trên mọi đỉnh x
~~~

Đỉnh x có thể là u, nên ecc[u]>=0. Đây là khoảng cách xa nhất tính tại từng đỉnh, không phải tổng khoảng cách.

### 13.1. Định nghĩa phạm vi trong và ngoài

~~~text
farDown[u]:
    khoảng cách lớn nhất từ u tới một đỉnh trong T_u,
    tính cả chính u.

farUp[u]:
    khoảng cách lớn nhất từ u tới một đỉnh ngoài T_u.
~~~

Tập ngoài T_root rỗng, nên farUp[root] bất khả thi, chẳng hạn −INF. Không có một đỉnh thật ở ngoài cây gốc cách gốc 0.

Lá có farDown=0. Với u bất kỳ:

~~~text
farDown[u]
= max(0, max(w(u,v)+farDown[v]) qua các con v)

ecc[u] = max(farDown[u], farUp[u])
~~~

farDown luôn có ứng viên thật u nên đáp án xác định cả khi n=1.

### 13.2. Truyền từ cha xuống con

Với con v của u, mọi đỉnh ngoài T_v thuộc:

- Chính u, khoảng cách từ u bằng 0.
- Phần ngoài T_u, tóm tắt bằng farUp[u].
- Một cây con anh em x khác v, có ứng viên w(u,x)+farDown[x].

Do đó:

~~~text
bestAtUWithoutV
= max(0,
      farUp[u],
      max(w(u,x)+farDown[x]) qua các con x khác v)

farUp[v] = w(u,v) + bestAtUWithoutV
~~~

Giá trị 0 biểu thị đỉnh u có thật, không phải đặt mọi trạng thái rỗng thành 0.

Đường từ v sang một nhánh anh em qua u dùng hai cạnh khi cây không trọng số. Nếu ứng viên phía x đã cộng cạnh u–x, chỉ cộng thêm cạnh v–u một lần.

### 13.3. Giữ hai ứng viên lớn nhất theo nguồn nhánh

Đặt:

~~~text
candidate[v] = w(u,v) + farDown[v]
~~~

Giữ firstValue, firstChild và secondValue. Hai giá trị phải đến từ hai nhánh khác nhau, nhưng có thể bằng nhau.

Một cách cập nhật, ban đầu hai giá trị là −INF:

~~~text
nếu candidate > firstValue:
    secondValue = firstValue
    firstValue = candidate
    firstChild = v
ngược lại nếu candidate > secondValue:
    secondValue = candidate
~~~

Khi gửi cho v:

~~~text
nếu v == firstChild:
    bestSibling = secondValue
ngược lại:
    bestSibling = firstValue
~~~

Sau đó dùng max(0,farUp[u],bestSibling).

Không cần secondChild trong công thức này vì chỉ loại một nhánh firstChild; secondValue đã được tạo từ một con khác.

### 13.4. Hai giá trị bằng nhau vẫn là hai ứng viên

Nếu hai nhánh khác nhau cùng đạt 5, cần giữ:

~~~text
firstValue = 5
secondValue = 5
~~~

Nếu chỉ lưu giá trị lớn thứ hai **phân biệt**, secondValue có thể nhỏ hơn 5. Khi loại nhánh firstChild, chương trình sẽ quên nhánh còn lại cũng đạt 5.

Trong quy tắc trên, candidate bằng firstValue vẫn có thể lớn hơn secondValue và đi vào nhánh cập nhật thứ hai. Nhờ vậy giá trị hòa được giữ từ nguồn khác.

Đừng chỉ nhìn candidate[v]==firstValue rồi cho rằng mọi giá trị 5 cần bị loại. Ta đang loại một **nhánh**, không loại một giá trị số học ở mọi nguồn.

### 13.5. Cây hình sao làm rõ lỗi hòa

Gốc 1 có ba lá, cạnh đều dài 1.

Tại gốc, hai ứng viên con lớn nhất đều bằng 1. Khi gửi xuống lá 2, vẫn còn lá 3 hoặc 4 cách gốc 1:

~~~text
farUp[2] = 1+1 = 2
~~~

Vậy ecc của gốc bằng 1, ecc mỗi lá bằng 2.

Nếu chỉ giữ hai giá trị phân biệt, có thể tính lá xa nhất chỉ cách 1 và bỏ mất đường lá–gốc–lá.

### 13.6. Nếu chỉ một số đỉnh là mục tiêu

Nếu đề hỏi khoảng cách tới một **đỉnh đánh dấu**, ứng viên 0 tại u chỉ hợp lệ khi u được đánh dấu.

Lá không có dấu và không có mục tiêu bên dưới phải là trạng thái không tồn tại mục tiêu, không phải farDown=0.

Cách loại nhánh vẫn dùng được, nhưng cơ sở và tập ứng viên phải theo đúng yêu cầu. Tự thêm 0 có thể tạo một đỉnh đánh dấu không có thật.

Với cạnh âm hoặc yêu cầu đích phải khác u, cũng cần xét lại việc cho phép đường 0 cạnh. Ví dụ max ở đây giả định cạnh không âm và được chọn x=u.

## 14. Ví dụ tích: đếm tập liên thông chứa mỗi đỉnh

Với mỗi u, đếm số tập đỉnh không rỗng S liên thông và chứa u, lấy kết quả modulo M. M không nhất thiết nguyên tố.

Đây là mô hình tương ứng với yêu cầu của [AtCoder Educational DP — V: Subtree](https://atcoder.jp/contests/dp/tasks/dp_v). Sau đây là cách dẫn công thức theo thông tin từ hai phía.

### 14.1. Thông tin phía dưới

Định nghĩa f[u] là số tập liên thông nằm trong T_u và chứa u.

Với mỗi con v:

- Không lấy đỉnh nào trong T_v: một cách.
- Lấy một tập liên thông chứa v: f[v] cách.

Không thể lấy hậu duệ mà bỏ v, vì muốn nối tới u phải qua v.

Các nhánh độc lập sau khi đã buộc chọn u:

~~~text
f[u] = tích (1+f[v]) trên các con v
~~~

Lá có f[u]=1, tương ứng tập {u}. Tích rỗng bằng 1.

### 14.2. Thông tin ngoài có cho phép lựa chọn rỗng

Định nghĩa g[u] là số lựa chọn từ ngoài T_u có thể nối hợp lệ với u, **tính cả lựa chọn không lấy đỉnh ngoài nào**.

Không có phần bên ngoài gốc tạm, nên:

~~~text
g[root] = 1
~~~

Đây khác up[root]=0 của bài tổng: số cách chọn một phần rỗng là 1.

Đáp án:

~~~text
answer[u] = f[u] * g[u] mod M
~~~

Một tập liên thông chứa u tách duy nhất thành lựa chọn trong cây con và phía ngoài, nên phép nhân không đếm lặp.

### 14.3. Truyền xuống con

Ngoài T_v có thể:

- Rỗng: một cách.
- Không rỗng: buộc chứa u, sau đó chọn phần phía cha của u và các nhánh anh em của v.

Vì vậy:

~~~text
g[v]
= 1 + g[u] * tích (1+f[x])
  với x là con của u và x khác v
~~~

Mọi phép toán lấy modulo M. Chính u đã được chọn trong trường hợp ngoài không rỗng, không thêm một hệ số cho việc chọn/bỏ u nữa.

### 14.4. Không chia tổng tích để loại nhánh

Cách viết “tích mọi nhánh chia cho 1+f[v]” chỉ hợp lệ theo môđun khi thừa số bị chia có nghịch đảo.

Nếu M không nguyên tố, một số khác 0 vẫn có thể không khả nghịch. Ngay cả khi M nguyên tố, thừa số bằng 0 modulo M cũng không có nghịch đảo.

Ví dụ M=6, một lá có f=1 nên hệ số 1+f=2. Số 2 không có nghịch đảo modulo 6.

Prefix/suffix tích tạo trực tiếp phần còn lại mà không cần phép chia.

### 14.5. Hàm DP hai lượt

Giả sử đã có adj của cây nhãn 1..n, parent và order cha trước con; 2<=mod<=10^9. Đoạn này minh họa phần DP, không phải một chương trình đầu vào đầy đủ.

~~~cpp
vector<long long> countConnectedContaining(
    const vector<vector<int>>& adj,
    const vector<int>& parent,
    const vector<int>& order,
    long long mod) {

    int n = static_cast<int>(adj.size()) - 1;
    vector<long long> f(n + 1, 1);
    vector<long long> g(n + 1, 0);
    vector<long long> answer(n + 1, 0);

    for (int pos = static_cast<int>(order.size()) - 1;
         pos >= 0; --pos) {
        int u = order[pos];
        f[u] = 1;

        for (int v : adj[u]) {
            if (v == parent[u]) {
                continue;
            }

            long long factor = (f[v] + 1) % mod;
            f[u] = f[u] * factor % mod;
        }
    }

    int root = order.front();
    g[root] = 1;

    for (int u : order) {
        vector<int> children;
        for (int v : adj[u]) {
            if (v != parent[u]) {
                children.push_back(v);
            }
        }

        int d = static_cast<int>(children.size());
        vector<long long> pref(d + 1, 1);
        vector<long long> suff(d + 1, 1);

        for (int i = 0; i < d; ++i) {
            long long factor = (f[children[i]] + 1) % mod;
            pref[i + 1] = pref[i] * factor % mod;
        }

        for (int i = d - 1; i >= 0; --i) {
            long long factor = (f[children[i]] + 1) % mod;
            suff[i] = factor * suff[i + 1] % mod;
        }

        answer[u] = f[u] * g[u] % mod;

        for (int i = 0; i < d; ++i) {
            int v = children[i];

            long long siblings =
                pref[i] * suff[i + 1] % mod;

            long long nonemptyOutside =
                g[u] * siblings % mod;

            g[v] = (1 + nonemptyOutside) % mod;
        }
    }

    return answer;
}
~~~

Với lá d=0, pref[0]=suff[0]=1, f[lá]=1 và answer[lá]=g[lá].

Mỗi tích hai số dư nhỏ hơn 10^18 khi mod<=10^9, phù hợp long long. Không bỏ các bước lấy modulo rồi nhân tùy ý nhiều hệ số, vì trung gian có thể tràn.

Số phần tử của các danh sách con cộng lại bằng n−1. Tạo pref/suff theo từng đỉnh có tổng thời gian O(n), bộ nhớ làm việc thêm O(max bậc) nếu xử lý lần lượt.

### 14.6. Đường ba đỉnh với môđun hợp số

Cây 1–2–3 có các tập liên thông:

~~~text
{1}, {2}, {3}, {1,2}, {2,3}, {1,2,3}
~~~

Số tập chứa từng đỉnh là 3,4,3.

Theo gốc 1:

~~~text
f[3]=1, f[2]=2, f[1]=3
g[1]=1, g[2]=2, g[3]=3
~~~

Lấy f*g cho đúng kết quả.

Với M=6, kết quả vẫn 3,4,3 dù một số hệ số không có nghịch đảo. Với M=2, kết quả là 1,0,1; có thừa số bằng 0 modulo 2 nhưng prefix/suffix vẫn dùng được.

### 14.7. Số dư 0 không có nghĩa không có phương án

Mỗi đỉnh có ít nhất tập {u}, nên số cách thật luôn dương. Tuy nhiên số dư có thể bằng 0.

Không dùng answer[u]!=0 làm cờ tồn tại. Trong các DP khác cần cả đếm theo môđun lẫn kiểm tra khả thi, giữ hai ý nghĩa riêng nếu không thể suy một cách an toàn.

## 15. Chọn trạng thái đủ để truyền qua cạnh

Khi thiết kế một bài mới, viết rõ:

1. Bỏ cạnh u–v, trạng thái u→v bao phủ thành phần nào?
2. Dữ liệu được đo hoặc đặt điều kiện ở đầu nào?
3. Khi qua cạnh, cần biến đổi những trường nào?
4. Bên nhận ghép thông tin đó với các hướng còn lại ra sao?

### 15.1. Cha không có đặc quyền về ý nghĩa bài toán

Trong lượt thuận, hướng cha chỉ là một hướng chứa phần chưa có trong down. Nó được tính ở lượt khác do phụ thuộc, không phải do mỗi bài có quy tắc riêng cho một đỉnh được gọi là cha.

Nếu mọi hướng có thể được viết dưới cùng một giao diện, công thức thường dễ kiểm tra hơn: nhận mọi phía, loại phía sẽ gửi tới, rồi chuyển qua cạnh.

Tên up không nên khiến ta chỉ tính tới cha trực tiếp và bỏ những đỉnh phía trên hoặc những nhánh ở đó.

### 15.2. Trạng thái có thể gồm nhiều trường

Bài tổng cần (khối lượng,tổng). Bài chọn/bỏ có thể cần hai giá trị theo điều kiện đỉnh biên. Bài theo số lượng có thể cần một vector.

Một trạng thái nhiều trường có thể được lưu trong struct hoặc nhiều mảng. Điều quan trọng là chúng cùng mô tả đúng một phía và được cập nhật nhất quán.

Nếu chỉ giữ tổng mà không giữ khối lượng, bài khoảng cách không đủ thông tin để đổi điểm đo qua một cạnh.

### 15.3. Tính tổng chi phí thông điệp, không chỉ số lượt duyệt

Một cây có O(n) cạnh, nhưng nếu để tính mỗi u→v ta quét lại mọi láng giềng khác, cây sao có thể gây O(n²).

Prefix/suffix dùng O(deg(u)) lần merge, nhưng nếu merge gộp hai bảng mất O(K²), tổng thời gian phải tính thêm phần đó.

Cần phân tích:

~~~text
số thông điệp
* chi phí biến đổi và ghép
+ chi phí chuẩn bị loại nhánh
~~~

Không coi một hàm merge là O(1) chỉ vì nó được viết trong một dòng gọi.

## 16. Một số tính chất từ công thức tổng khoảng cách

Với cạnh u–v dài w>0, v là con theo gốc tạm:

~~~text
ans[v] - ans[u] = (W-2*mass[v])*w
~~~

Nếu mass[v]>W/2, chuyển từ u vào phía v làm tổng giảm. Nếu nhỏ hơn một nửa, tổng tăng. Nếu đúng một nửa, hai đầu có cùng tổng.

Khi chỉ cần mọi ans, hai lượt đã giải xong. Tính chất này còn giúp kiểm tra và hiểu vì sao một vị trí cân bằng khối lượng có tổng nhỏ.

### 16.1. Nhiều vị trí có thể đồng tối ưu

Đường bốn đỉnh, khối lượng mỗi đỉnh 1, cạnh dài 1:

~~~text
ans = 6,4,4,6
~~~

Hai đỉnh giữa cùng tối ưu. Nếu đề yêu cầu xuất một vị trí tốt nhất, cần tuân theo quy tắc hòa của đề nếu có.

Nếu chỉ in toàn bộ giá trị, không cần ép một vị trí duy nhất.

### 16.2. Cạnh độ dài 0

Khi w=0, hai đầu cùng ans dù khối lượng hai phía không bằng nhau.

Không suy mass[v]=W/2 chỉ từ ans[v]=ans[u] nếu chưa biết w>0.

### 16.3. Gốc tạm và đáp án thật

parent, mass và down phụ thuộc gốc tạm. up cũng đổi vì phạm vi ngoài T_u đổi.

ans[u] không đổi với bài vô hướng này. Tiền xử lý từ hai gốc khác nhau rồi so toàn bộ ans theo nhãn là một phép đối chiếu hữu ích.

Không trộn parent của một gốc với mass hoặc down được tính từ gốc khác.

## 17. Rừng, giá trị âm và cập nhật

### 17.1. Rừng nhiều thành phần

Nếu bài hỏi tổng khoảng cách tới những đỉnh trong cùng thành phần, chạy rerooting riêng từng cây và dùng tổng khối lượng W của thành phần đó.

Không dùng W toàn rừng trong công thức cho một cạnh: khối lượng ở thành phần khác không có đường qua cạnh này.

Nếu đề hỏi tới mọi đỉnh của một đồ thị không liên thông, cần đọc cách xử lý khoảng cách không tồn tại. Thêm gốc giả cạnh 0 sẽ làm thay đổi ý nghĩa khoảng cách nếu đề không cho phép.

### 17.2. Cạnh hoặc khối lượng âm

Đẳng thức tổng trọng số trên đường đơn vẫn có thể được viết với số âm. Nhưng cách diễn giải khoảng cách vật lý, khối lượng nhu cầu và tính giảm khi đi về phía nặng dựa vào các giả định của bài.

Đối với max, cơ sở 0 còn phụ thuộc việc cho phép đích là chính u. Nếu đích phải khác u hoặc chỉ có một số đỉnh hợp lệ, cần trạng thái rỗng đúng nghĩa.

Chương trình chính dùng khối lượng và độ dài không âm; không tự mở rộng các kết luận tối ưu sang số âm mà không xem lại mục tiêu.

### 17.3. Khối lượng thay đổi

Đổi c[x] có thể đổi mass của nhiều tổ tiên và ans tại mọi đỉnh.

Hai lượt tĩnh không tự hỗ trợ chuỗi cập nhật trực tuyến. Chạy lại mỗi lần có thể đúng nhưng tốn O(n) một cập nhật. Cần kỹ thuật khác nếu ràng buộc không cho phép.

Sửa một ô down[x] không cập nhật toàn bộ những nơi đang dùng đóng góp của x.

### 17.4. Cấu trúc cây thay đổi

Cắt hoặc nối cạnh đổi thành phần phía cạnh, parent, order và nhiều trạng thái.

Rerooting tĩnh không phải cấu trúc dynamic tree. Đổi điểm nhìn để lấy mọi đáp án khác với cập nhật cấu trúc thật trong lúc xử lý.

## 18. Bộ ca kiểm thử cho chương trình tổng khoảng cách

Các ca dưới đây theo định dạng phần 8 và độc lập. Kết quả được suy ra bằng tay; bài học không khẳng định mã đã được chạy hay chấp nhận bởi hệ thống chấm.

### Ca A: một đỉnh có khối lượng

~~~text
1
100
~~~

Kỳ vọng:

~~~text
0
~~~

Khối lượng tại chính vị trí có khoảng cách 0.

### Ca B: hai khối lượng khác nhau

~~~text
2
2 5
1 2 3
~~~

Kỳ vọng:

~~~text
15
6
~~~

Tại 1, khối lượng 5 đóng góp 5*3. Tại 2, khối lượng 2 đóng góp 2*3. Dùng số đỉnh thay khối lượng sẽ sai.

### Ca C: đường bốn đỉnh

~~~text
4
1 1 1 1
1 2 1
2 3 1
3 4 1
~~~

Kỳ vọng:

~~~text
6
4
4
6
~~~

Thông tin ngoài phải truyền qua nhiều cấp tới lá cuối.

### Ca D: cây hình sao

~~~text
4
1 1 1 1
1 2 1
1 3 1
1 4 1
~~~

Kỳ vọng:

~~~text
3
5
5
5
~~~

Mỗi lá phải thấy gốc và cả hai nhánh anh em.

### Ca E: không có khối lượng

~~~text
3
0 0 0
1 2 7
2 3 9
~~~

Kỳ vọng:

~~~text
0
0
0
~~~

Không chia cho W và không coi 0 là dữ liệu thiếu.

### Ca F: chỉ một đỉnh có khối lượng

~~~text
4
0 0 5 0
1 2 2
2 3 3
2 4 4
~~~

Kỳ vọng:

~~~text
25
15
0
35
~~~

Khoảng cách tới đỉnh 3 là 5,3,0,7, mỗi giá trị nhân 5. Đỉnh 4 khối lượng 0 vẫn cần đáp án 35.

### Ca G: cạnh dài 0

~~~text
3
1 1 1
1 2 0
2 3 7
~~~

Kỳ vọng:

~~~text
7
7
14
~~~

Hai đầu cạnh 0 có cùng tổng dù khối lượng hai phía không bằng nhau.

### Ca H: nhiều cấp nhánh và độ dài khác nhau

Dùng cây sáu đỉnh trong phần 6. Kỳ vọng:

~~~text
19
15
23
39
17
47
~~~

Kiểm tra đồng thời khối lượng 0, nhánh anh em và phần ngoài đi qua nhiều cấp.

### Ca I: vượt kiểu 32 bit

Dùng đường n=200000, khối lượng mọi đỉnh 1, cạnh dài 1. Ở một đầu đường:

~~~text
ans = 0+1+...+199999 = 19999900000
~~~

Từng độ dài và khối lượng đều nhỏ, nhưng tổng không vừa int 32 bit.

### Ca J: cây sao lớn

Đỉnh gốc có n−1 con. Nếu mỗi con quét lại mọi anh em, thời gian bậc hai.

Với trạng thái hằng số, phép trừ nhánh, prefix/suffix hoặc hai nguồn max phải xử lý toàn bộ các con của gốc trong O(n).

## 19. Ca riêng cho max và tích

### 19.1. Max có hai nguồn đồng hạng

Cây sao bốn đỉnh, cạnh dài 1:

~~~text
ecc = 1,2,2,2
~~~

Sau khi loại một nhánh vẫn còn nhánh khác đạt max. Cần secondValue có thể bằng firstValue.

### 19.2. Max chỉ có một nhánh

Cây hai đỉnh, cạnh dài 5:

~~~text
ecc[1]=5
ecc[2]=5
~~~

Khi gửi xuống con, không có anh em; ứng viên chính cha ở khoảng cách 0 rồi qua cạnh 5 là đủ.

Không truy cập một nhánh thứ hai không tồn tại như thể đó là nhãn đỉnh thật.

### 19.3. Môđun hợp số và thừa số 0

Đường ba đỉnh:

~~~text
M=6: 3,4,3
M=2: 1,0,1
~~~

Prefix/suffix không cần nghịch đảo, nên cả hai môđun đều xử lý được.

### 19.4. Cơ sở bài đếm ở một đỉnh

Với n=1, M>=2, chỉ có tập {1}, nên đáp án 1.

Không chép up[root]=0 của bài tổng sang g[root] của bài đếm. Đơn vị ghép có ý nghĩa riêng.

## 20. Đối chiếu bằng lời giải chậm

Với tổng khoảng cách, chọn lần lượt mỗi nguồn u, duyệt toàn cây để tính dist(u,x), rồi cộng c[x]*dist(u,x).

Trên cây có đường duy nhất, DFS hoặc BFS tích lũy trọng số qua cha cho đúng tổng đường. Không cần Dijkstra chỉ vì cạnh có trọng số, nếu mục tiêu đơn thuần là đo đường duy nhất trên cây.

Chi phí O(n²) chỉ dùng cho ca nhỏ để đối chiếu.

### 20.1. So từng lớp phạm vi

Theo gốc tạm của lời giải nhanh, liệt kê trực tiếp:

~~~text
mass[u] từ các đỉnh trong T_u
down[u] từ T_u đo tại u
up[u] từ ngoài T_u đo tại u
ans[u] từ toàn cây
~~~

Nếu down đúng nhưng up sai, tập trung vào phần loại nhánh và đổi điểm đo.

Nếu đáp án gốc đã sai, kiểm tra lượt đi lên trước. Rerooting xuống con chưa phải nguyên nhân của một down[root] sai.

### 20.2. Kiểm tra đẳng thức qua mỗi cạnh

Với cha u, con v:

~~~text
ans[v]-ans[u] = (W-2*mass[v])*w(u,v)
~~~

Đẳng thức hữu ích để tìm lỗi truyền. Nó không đủ một mình: nếu mọi ans cùng bị cộng một hằng sai, hiệu vẫn đúng. Cần so ít nhất ans[root] với lời giải chậm.

### 20.3. Đối chiếu max

Từ mỗi nguồn, duyệt lấy khoảng cách lớn nhất, tính cả chính nguồn. So với max(farDown,farUp).

Chủ động tạo nhiều nhánh bằng độ dài. Trọng số ngẫu nhiên trong miền quá rộng có thể ít tạo hòa, làm lỗi nguồn đồng hạng không bị chạm.

### 20.4. Đối chiếu số tập liên thông

Với n nhỏ, liệt kê mọi tập con không rỗng:

1. Kiểm tra liên thông trên cây.
2. Nếu hợp lệ, tăng bộ đếm của từng đỉnh trong tập.
3. Lấy modulo M rồi so mọi answer.

Cách tham chiếu này độc lập với gốc, f/g và prefix/suffix.

### 20.5. Biến đổi giữ kết quả

Với bài tổng:

- Đảo thứ tự cạnh hoặc danh sách kề không đổi ans.
- Chọn gốc tạm khác rồi tính lại không đổi ans theo nhãn.
- Nhân khối lượng với hằng số không âm làm ans nhân cùng hằng số.
- Nhân độ dài với hằng số không âm cũng có tác dụng tương tự.
- Hoán vị nhãn đồng thời dữ liệu chỉ hoán vị đáp án tương ứng.

Bài đếm cũng không đổi khi đổi gốc tiền xử lý hoặc thứ tự láng giềng.

Những kiểm tra này tìm lỗi phụ thuộc lịch hoặc dữ liệu còn sót. Chúng bổ sung cho chứng minh, không thay thế chứng minh.

## 21. Lỗi thường gặp và cách khoanh vùng

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Chỉ đáp án gốc đúng | Thiếu phần ngoài cây con hoặc up sai phạm vi |
| Đáp án sâu thiếu nhiều nhánh | up chỉ chứa cha trực tiếp, chưa gồm phần ngoài của cha |
| Đáp án quá lớn | Gửi lại cả nhánh con vào chính nó |
| Sai khi cạnh không dài 1 | Thiếu nhân w khi đổi điểm đo |
| Sai khi khối lượng không đều | Dùng size hoặc n thay mass và W |
| Sai ở đỉnh khối lượng 0 | Bỏ nó khỏi tập vị trí cần trả kết quả |
| Cây sao chậm | Quét anh em riêng cho từng con |
| Max sai khi hòa | Giữ hai giá trị phân biệt thay hai nguồn |
| Đếm sai với modulo hợp số | Dùng nghịch đảo không tồn tại |
| Đếm sai ở lá/gốc | Nhầm đơn vị tích 1 với đơn vị tổng 0 |
| Tổng lớn bị tràn | Nhân hai int trước khi gán long long |
| Hiệu ans rất lớn thay vì âm | Dùng kiểu không dấu cho W−2*mass |
| Runtime trên đường dài | Đệ quy sâu hoặc order không đúng |
| Đổi gốc tạm làm đổi ans | Trộn phạm vi down/up hoặc dữ liệu hai gốc |
| Sai thứ tự output | In theo order thay vì nhãn đề yêu cầu |

Dòng debug cho mỗi u:

~~~text
u parent[u] nodeMass[u] mass[u] down[u] up[u] ans[u]
~~~

Với cạnh u→v, thêm:

~~~text
childAtU outsideAtU outsideMass w
~~~

Những giá trị này cho biết đang loại phần nào và đo từ đâu. Nếu sai số bằng một khối lượng nhân độ dài, xem lại hai bước đổi điểm đo trước và sau khi loại nhánh.

## 22. Bài tự luyện về thông tin phía cha

Các tình huống sau độc lập.

### Tình huống 1

Hai đỉnh, c[1]=3, c[2]=1, cạnh dài 4. Chọn gốc tạm 1. Tính mass, down, up và ans.

### Tình huống 2

Đường 1–2–3, cạnh đều dài 2. Chỉ c[1]=5, các khối lượng còn lại 0.

Tính mọi ans. Vì sao mass[3]=0 không có nghĩa ans[3]=0?

### Tình huống 3

Tại u có ba đóng góp từ con là 7,7,4. Phía cha cho giá trị 5. Cạnh tới con v thứ nhất dài 2.

Tính farUp[v]. Giá trị lớn thứ hai cần lưu là 7 hay 4?

### Tình huống 4

Ba hệ số con là 2,0,3 modulo 8. Cần tích mọi hệ số trừ vị trí giữa.

Tích toàn bộ và tích loại giữa là bao nhiêu? Có được chia cho 0 không?

### Tình huống 5

Thông điệp u→v, với v là con, có được chứa đỉnh trong T_v không? Chính u có thuộc phạm vi đó không?

Giải thích bằng cách bỏ cạnh u–v.

## 23. Tự đối chiếu

### Tình huống 1

~~~text
mass[2]=1, down[2]=0
mass[1]=4, down[1]=4
up[1]=0
up[2]=3*4=12

ans[1]=4
ans[2]=12
~~~

Hiệu 12−4 = (4−2*1)*4 = 8.

### Tình huống 2

Khoảng cách từ các đỉnh tới khối lượng ở 1 lần lượt là 0,2,4:

~~~text
ans = 0,10,20
~~~

mass[3] chỉ nói về khối lượng trong T_3. ans[3] đo khối lượng toàn cây từ 3, gồm phần phía cha.

### Tình huống 3

Bỏ nhánh thứ nhất vẫn còn nhánh thứ hai đạt 7:

~~~text
bestAtUWithoutV = max(0,5,7) = 7
farUp[v] = 2+7 = 9
~~~

Giá trị thứ hai theo nguồn phải là 7. Dùng 4 của giá trị phân biệt sẽ tính thấp đi.

### Tình huống 4

~~~text
tích toàn bộ = 2*0*3 mod 8 = 0
tích loại giữa = 2*3 mod 8 = 6
~~~

Không có phép chia cho 0. Prefix/suffix tạo trực tiếp hai phần còn lại rồi nhân, không khôi phục chúng từ tích toàn bộ.

### Tình huống 5

Bỏ cạnh u–v, phía chứa u gồm chính u, các nhánh khác tại u và toàn bộ phần phía trên.

Không có đỉnh nào của T_v. Nếu gửi lại T_v, bên nhận sẽ ghép cùng một phần nhiều lần.

## 24. Bản ghi lời giải nên có gì?

Một lời giải rerooting nên làm rõ:

1. Gốc tạm và phạm vi T_u được giữ cố định.
2. Trạng thái phía dưới với điểm đo hoặc điều kiện biên.
3. Thông tin phía ngoài hay thông điệp theo hướng cạnh.
4. Công thức loại nhánh nhận.
5. Biến đổi khi qua cạnh và thêm dữ liệu tại đỉnh.
6. Lịch con trước cha, rồi cha trước con.
7. Cách gộp mọi nhánh trừ một đủ nhanh.
8. Đơn vị, tập rỗng và nguồn đồng hạng.
9. Chứng minh hai lượt và công thức đáp án.
10. Chi phí phép gộp, bộ nhớ và kiểu số.

Với tổng, phép trừ có thể làm công thức ngắn. Với max hoặc tích, cần giữ phần còn lại bằng hai nguồn tốt nhất hay prefix/suffix theo đúng ý nghĩa.

## 25. Tài liệu đọc thêm

- [USACO Guide — Solving For All Roots](https://usaco.guide/gold/all-roots): tách thông tin trong và ngoài cây con cho bài mọi gốc.
- [CSES — Tree Distances II](https://cses.fi/problemset/task/1133): luyện tổng khoảng cách từ mỗi đỉnh.
- [AtCoder Educational DP — V: Subtree](https://atcoder.jp/contests/dp/tasks/dp_v): luyện tích số cách với môđun không nhất thiết nguyên tố.
- [OI Wiki — DP trên cây, phần đổi gốc](https://oi-wiki.org/dp/tree/#换根-dp): cách nhìn hai lượt trên cây.

Rerooting giữ nguyên cây và truyền đúng thông tin qua hai chiều mỗi cạnh. Khi phần gửi xuống đã loại nhánh nhận và được chuyển về đúng điểm đo, mọi đỉnh có thể ghép dữ liệu từ tất cả các phía mà không chạy lại toàn cây.
