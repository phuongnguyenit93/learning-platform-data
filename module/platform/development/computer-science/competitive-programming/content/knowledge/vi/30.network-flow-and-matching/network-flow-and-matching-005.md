# Xử lý cạnh có cận dưới và điều kiện cân bằng luồng

## 1. Khi mỗi cạnh vừa có mức tối thiểu vừa có giới hạn tối đa

Trong bài luồng cực đại thông thường, cạnh \(e\) có sức chứa \(U_e\) và luồng phải thỏa:

\[
0\le f_e\le U_e.
\]

Luồng bằng \(0\) trên mọi cạnh luôn là một điểm bắt đầu hợp lệ nếu chưa có yêu cầu khác.

Nhưng nhiều bài có thêm mức tối thiểu:

- Một tuyến vận chuyển phải dùng ít nhất một lượng hàng.
- Một ca làm cần ít nhất một số người.
- Một nhóm phải nhận số lượng nằm trong một khoảng.
- Mỗi bộ phận có lượng cung hoặc cầu riêng.
- Cần gửi đúng một lượng từ nguồn đến đích.

Khi đó, cạnh có **cận dưới** \(L_e\) và **cận trên** \(U_e\):

\[
L_e\le f_e\le U_e.
\]

Nếu \(L_e>0\), gán mọi luồng bằng \(0\) không còn hợp lệ. Gán ngay \(f_e=L_e\) giữ được giới hạn từng cạnh, nhưng có thể phá cân bằng tại các đỉnh.

Cách xử lý là:

1. Xem các cận dưới là một luồng nền đã đặt.
2. Tính phần thừa hoặc thiếu mà nền đó tạo ra ở mỗi đỉnh.
3. Xây một mạng phụ không còn cận dưới.
4. Dùng luồng cực đại để kiểm tra có bù được mọi chênh lệch không.
5. Khôi phục \(f_e\) bằng cận dưới cộng phần luồng bổ sung.

Điểm dễ sai nhất không phải thuật toán max-flow, mà là **dấu của cân bằng** và **chiều nối tới siêu nguồn, siêu đích**.

## 2. Phân biệt các bài toán trước khi biến đổi

### 2.1. Tuần hoàn khả thi

Một tuần hoàn khả thi, thường gọi là feasible circulation, cần:

\[
L_e\le f_e\le U_e
\]

và tại mọi đỉnh \(v\):

\[
\sum_{\text{cạnh vào }v}f_e
=
\sum_{\text{cạnh ra }v}f_e.
\]

Không có nguồn phát ròng hoặc đích nhận ròng. Mọi đỉnh đều cân bằng.

Câu hỏi là có tồn tại luồng thỏa các ràng buộc hay không. Chưa có mục tiêu tối đa hóa.

### 2.2. Luồng với cung, cầu tại đỉnh

Một mô hình tổng quát hơn quy định:

\[
\sum_{\text{vào }v}f_e
-
\sum_{\text{ra }v}f_e
=
b[v].
\]

Bài học dùng quy ước:

- \(b[v]>0\): đỉnh cần nhận ròng \(b[v]\) đơn vị.
- \(b[v]<0\): đỉnh cung cấp ròng \(-b[v]\) đơn vị.
- \(b[v]=0\): bảo toàn thông thường.

Do mỗi cạnh đóng góp một lần vào và một lần ra trên toàn mạng, điều kiện cần:

\[
\sum_v b[v]=0.
\]

Nếu tổng khác \(0\), không có nghiệm, bất kể cận các cạnh.

Tuần hoàn khả thi là trường hợp mọi \(b[v]=0\).

### 2.3. Luồng từ một nguồn tới một đích

Với nguồn \(s\), đích \(t\), lượng gửi ròng \(F\):

\[
b[s]=-F,\qquad b[t]=F,
\]

mọi đỉnh khác có \(b[v]=0\).

Vì vậy, kiểm tra gửi **đúng \(F\)** có thể giải bằng mô hình cung-cầu mà không cần một mẹo đổi dấu riêng.

Nếu cần **tối đa hóa \(F\)** dưới cận cạnh, ta cần thêm một pha sau khi có luồng khả thi. Không lấy giá trị max-flow trong mạng siêu nguồn làm ngay đáp án lượng gửi gốc.

### 2.4. Cận dưới khác chi phí

\(L_e,U_e\) là giới hạn lượng luồng, không phải chi phí của việc gửi.

Một nghiệm khả thi chưa chắc có chi phí nhỏ nhất. Nếu đề yêu cầu tối thiểu tiền, phải thêm mô hình min-cost phù hợp.

Tương tự, việc có cận dưới không tự làm mọi biến thể trở thành bài luồng cực đại một lần. Cần xác định rõ đầu ra: khả thi, lượng cực đại, lượng nhỏ nhất hay chi phí tối ưu.

## 3. Tách luồng nền bằng cận dưới

### 3.1. Đổi biến

Với mỗi cạnh gốc \(e=(u,v)\), đặt:

\[
f_e=L_e+x_e.
\]

Khi đó:

\[
0\le x_e\le U_e-L_e.
\]

Cạnh biến đổi có sức chứa:

\[
C'_e=U_e-L_e.
\]

Nếu \(L_e>U_e\), đầu vào không có nghiệm ngay trên cạnh đó. Nếu mô hình yêu cầu cận không âm, còn cần \(0\le L_e\le U_e\).

Trọng số âm không xuất hiện trong sức chứa. Cận dưới hoặc cận trên âm thuộc một quy ước dòng có dấu khác, không dùng nguyên phép mô hình hóa không âm của bài này.

### 3.2. Phần cân bằng do luồng nền

Đặt:

\[
base[v]
=
\sum_{\text{vào }v}L_e
-
\sum_{\text{ra }v}L_e.
\]

Với cạnh \(u\to v\) có cận dưới \(L\):

~~~text
base[u] -= L
base[v] += L
~~~

Đây là **lượng vào ròng của luồng nền**, chưa phải chiều cạnh siêu nguồn.

Ví dụ cạnh \(0\to1\), cận dưới \(3\):

~~~text
base[0] = -3
base[1] =  3
~~~

Đỉnh \(0\) đã phát ròng \(3\), đỉnh \(1\) đã nhận ròng \(3\). Nếu mọi đỉnh cần cân bằng, phần bổ sung phải đưa được \(3\) đơn vị từ phía \(1\) quay lại phía \(0\) theo các đường hợp lệ.

### 3.3. Phương trình phần bổ sung

Yêu cầu gốc là:

\[
\operatorname{in}_f(v)-\operatorname{out}_f(v)=b[v].
\]

Thay \(f=L+x\):

\[
base[v]+\operatorname{in}_x(v)-\operatorname{out}_x(v)=b[v].
\]

Chuyển vế:

\[
\operatorname{out}_x(v)-\operatorname{in}_x(v)
=
base[v]-b[v].
\]

Đặt:

\[
need[v]=base[v]-b[v].
\]

Ý nghĩa:

- \(need[v]>0\): phần \(x\) phải phát ròng khỏi \(v\).
- \(need[v]<0\): phần \(x\) phải nhận ròng vào \(v\).
- \(need[v]=0\): phần \(x\) cân bằng tại \(v\).

Công thức này là nơi quyết định chiều của mạng phụ. Không ghi nhớ một dấu cộng hoặc trừ tách khỏi định nghĩa \(b\) và base.

### 3.4. Tổng need phải bằng \(0\)

Mỗi cận dưới được trừ ở đầu và cộng ở cuối, nên:

\[
\sum_v base[v]=0.
\]

Do đó:

\[
\sum_v need[v]=-\sum_v b[v].
\]

Khi tổng nhu cầu \(b\) bằng \(0\), tổng need cũng bằng \(0\). Tổng các need dương bằng tổng độ lớn các need âm.

Nếu một cài đặt có tổng khác \(0\) dù đầu vào và công thức đúng, hãy kiểm tra việc cập nhật hai đầu mỗi cạnh hoặc tràn số.

## 4. Thêm siêu nguồn và siêu đích

### 4.1. Các cạnh phụ

Thêm hai đỉnh mới:

- \(S^*\): siêu nguồn.
- \(T^*\): siêu đích.

Giữ mọi cạnh biến đổi \(u\to v\), sức chứa \(U-L\).

Với mỗi đỉnh \(v\):

- Nếu \(need[v]>0\), thêm:
  \[
  S^*\to v,\quad\text{sức chứa }need[v].
  \]
- Nếu \(need[v]<0\), thêm:
  \[
  v\to T^*,\quad\text{sức chứa }-need[v].
  \]

Đặt:

\[
B=\sum_{need[v]>0}need[v].
\]

Chạy max-flow từ \(S^*\) tới \(T^*\). Bài gốc khả thi khi và chỉ khi giá trị cực đại đạt đúng \(B\).

### 4.2. Vì sao need dương nhận cạnh từ siêu nguồn?

Một đỉnh có \(need[v]>0\) cần:

\[
\operatorname{out}_x(v)-\operatorname{in}_x(v)=need[v].
\]

Trong mạng phụ, nó nhận thêm đúng need từ \(S^*\). Bảo toàn thông thường tại \(v\) trở thành:

\[
\operatorname{in}_x(v)+need[v]
=
\operatorname{out}_x(v),
\]

đúng phương trình cần.

Tương tự, nếu \(need[v]<0\), nó gửi \(-need[v]\) vào siêu đích:

\[
\operatorname{in}_x(v)
=
\operatorname{out}_x(v)-need[v].
\]

Suy ra:

\[
\operatorname{out}_x(v)-\operatorname{in}_x(v)=need[v].
\]

Cạnh từ siêu nguồn chỉ giúp biểu diễn phương trình, không phải một nguồn hàng mới được thêm vào đáp án gốc.

### 4.3. Phải bão hòa tất cả nhu cầu

Tổng năng lực đi ra siêu nguồn bằng \(B\). Nếu flow đạt \(B\), mọi cạnh từ siêu nguồn đều đầy.

Tổng năng lực vào siêu đích cũng bằng \(B\), nên chúng cũng đều đầy.

Chỉ có một phần các cạnh nhu cầu đầy chưa đủ. Một đỉnh còn thiếu một đơn vị cũng có thể phá điều kiện cân bằng gốc.

Có thể kiểm tra:

- Giá trị max-flow bằng \(B\); hoặc
- Mọi cạnh từ siêu nguồn có dư xuôi bằng \(0\),

với điều kiện tổng need bằng \(0\) đã được kiểm tra và mạng được dựng đúng.

### 4.4. Không nhầm B với lượng luồng gốc

\(B\) là tổng phần cần bù do cận dưới và nhu cầu đỉnh trong phép biến đổi.

Nó không phải:

- Tổng luồng của mọi cạnh gốc.
- Lượng gửi tối đa giữa một cặp nguồn-đích gốc.
- Tổng cận dưới của mọi cạnh.
- Chi phí của nghiệm.

Ví dụ các cận dưới đã tự tạo một tuần hoàn cân bằng có thể cho \(B=0\), dù nhiều cạnh gốc mang luồng dương.

## 5. Chứng minh phép biến đổi hai chiều

### 5.1. Từ nghiệm gốc sang luồng bão hòa mạng phụ

Giả sử có \(f\) thỏa mọi cận và nhu cầu.

Đặt \(x_e=f_e-L_e\). Ta có \(0\le x_e\le U_e-L_e\).

Phương trình ở mục 3 cho:

\[
\operatorname{out}_x-\operatorname{in}_x=need.
\]

Đặt luồng trên mỗi cạnh siêu nguồn hoặc siêu đích bằng đầy đủ sức chứa của nó. Những lượng đó bù chính xác chênh lệch của \(x\) tại mọi đỉnh gốc.

Ta được một luồng hợp lệ từ \(S^*\) tới \(T^*\) có giá trị \(B\).

Vì vậy, nếu bài gốc khả thi, max-flow mạng phụ phải đạt \(B\).

### 5.2. Từ luồng phụ bão hòa sang nghiệm gốc

Giả sử max-flow đạt \(B\). Mọi cạnh nhu cầu đã bão hòa.

Lấy luồng \(x_e\) trên các cạnh biến đổi tương ứng cạnh gốc, rồi đặt:

\[
f_e=L_e+x_e.
\]

Cận cạnh đúng vì \(0\le x_e\le U_e-L_e\).

Bảo toàn trong mạng phụ cùng việc các cạnh nhu cầu đầy cho:

\[
\operatorname{out}_x-\operatorname{in}_x=need=base-b.
\]

Suy ra:

\[
\operatorname{in}_f-\operatorname{out}_f=b.
\]

Do đó \(f\) là một nghiệm gốc hợp lệ.

### 5.3. Khi max-flow nhỏ hơn B

Nếu cực đại chỉ đạt \(F^*<B\), không có cách bù toàn bộ chênh lệch.

Theo chiều chứng minh thứ nhất, nếu có nghiệm gốc thì sẽ có luồng phụ đạt \(B\), mâu thuẫn. Vì vậy kết luận vô nghiệm là chính xác.

Một lát cắt nhỏ nhất trong mạng phụ có sức chứa \(F^*<B\) là chứng cứ rằng các đường và sức chứa còn lại không thể đáp ứng hết yêu cầu.

Không kết luận lỗi nằm riêng ở một cạnh chưa bão hòa: nguyên nhân có thể là một giới hạn chung qua một nhóm đỉnh.

## 6. Ví dụ tuần hoàn có cận dưới

Ba cạnh:

~~~text
0 -> 1: [2,5]
1 -> 2: [1,4]
2 -> 0: [0,3]
~~~

Mọi \(b[v]=0\).

Sức chứa phần bổ sung:

~~~text
0 -> 1: 3
1 -> 2: 3
2 -> 0: 3
~~~

Luồng nền:

~~~text
base[0] = -2
base[1] =  1
base[2] =  1
~~~

Do đó thêm:

~~~text
S* -> 1: 1
S* -> 2: 1
0  -> T*: 2
~~~

Một cách bù:

- Gửi \(1\) theo \(S^*\to1\to2\to0\to T^*\).
- Gửi \(1\) theo \(S^*\to2\to0\to T^*\).

Phần \(x\) trên ba cạnh gốc lần lượt:

~~~text
0,1,2
~~~

Khôi phục:

~~~text
f(0,1) = 2
f(1,2) = 2
f(2,0) = 2
~~~

Mọi đỉnh cân bằng, mọi cận được giữ. Giá trị mạng phụ là \(B=2\), nhưng tổng luồng trên các cạnh gốc là \(6\); chúng không là cùng một đại lượng.

## 7. Cài đặt mạng phụ và khôi phục luồng

### 7.1. Mỗi cạnh biến đổi vẫn có cặp dư riêng

Khi thêm cạnh phần bổ sung \(u\to v\) sức chứa \(U-L\), tạo:

- Cung xuôi dư ban đầu \(U-L\).
- Cung hủy dư ban đầu \(0\).

Nếu mã cung xuôi là \(a_e\), sau max-flow:

\[
x_e=(U_e-L_e)-remaining[a_e].
\]

Khôi phục:

\[
f_e=L_e+x_e.
\]

Cung hủy của phần bổ sung cho phép giảm \(x_e\), không cho giảm tổng \(f_e\) dưới \(L_e\).

Không khởi tạo cung hủy bằng \(L_e\). Luồng nền là một lượng đã cam kết, không là phần được tự do hoàn lại.

### 7.2. Giữ mã từng cạnh gốc

Cạnh song song và cạnh gốc ngược chiều có cận riêng. Mỗi dòng đầu vào cần mã cung xuôi riêng để khôi phục đúng.

Không lưu flow bằng một ma trận chỉ dựa hai đầu mút rồi mất danh tính các cạnh.

Khuyên có thể giữ nguyên:

- Cận dưới của nó cộng và trừ tại cùng đỉnh, nên không đổi base.
- Nó không giúp bù chênh lệch giữa hai đỉnh.
- Chọn flow bằng cận dưới luôn đáp ứng riêng khuyên nếu \(L\le U\).

Cách lưu hai cung liên tiếp trong một vector dùng được cả khi hai đầu trùng nhau.

## 8. Chương trình C++17 cho cung-cầu và cận cạnh

### 8.1. Định dạng đầu vào

~~~text
n m
b[0] b[1] ... b[n-1]
m dòng: u v lower upper
~~~

Quy ước:

- \(1\le n\le100\).
- \(0\le m\le500\).
- \(0\le lower,upper\le10^{12}\); nếu lower lớn hơn upper thì bài vô nghiệm.
- \(|b[v]|\le10^{12}\).
- Đỉnh từ \(0\) đến \(n-1\).
- Cạnh có hướng, có thể có khuyên và cạnh song song.
- \(b[v]\) là lượng **vào trừ ra** cần đạt tại đỉnh.
- Ngoài khả năng cận không nhất quán, đầu vào có cú pháp và chỉ số hợp lệ.

Nếu không có nghiệm, in `NO`. Nếu có, in `YES` rồi \(m\) dòng luồng của cạnh gốc theo thứ tự đọc.

Để giải tuần hoàn thông thường, đặt mọi \(b[v]=0\).

Chương trình dùng Edmonds–Karp để giữ phần tìm đường tăng rõ ràng. Nếu giới hạn lớn hơn, có thể thay lõi max-flow bằng Dinic phù hợp; phép biến đổi và khôi phục không đổi.

### 8.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <queue>
#include <vector>
using namespace std;

class MaxFlow {
private:
    struct Arc {
        int to;
        long long remaining;
    };

    vector<Arc> arcs;
    vector<vector<int>> adj;

    bool bfs(int source, int sink, vector<int>& parentArc) const {
        fill(parentArc.begin(), parentArc.end(), -1);
        queue<int> q;

        parentArc[source] = -2;
        q.push(source);

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            for (int id : adj[u]) {
                const Arc& e = arcs[id];

                if (e.remaining <= 0 || parentArc[e.to] != -1) {
                    continue;
                }

                parentArc[e.to] = id;
                if (e.to == sink) {
                    return true;
                }
                q.push(e.to);
            }
        }

        return false;
    }

public:
    explicit MaxFlow(int n) : adj(n) {}

    int add_edge(int u, int v, long long capacity) {
        int id = static_cast<int>(arcs.size());
        arcs.push_back({v, capacity});
        arcs.push_back({u, 0});

        adj[u].push_back(id);
        adj[v].push_back(id ^ 1);
        return id;
    }

    // Trả lượng tăng thêm trong lần gọi hiện tại.
    long long max_flow(int source, int sink) {
        vector<int> parentArc(adj.size(), -1);
        long long total = 0;

        while (bfs(source, sink, parentArc)) {
            long long delta = numeric_limits<long long>::max();

            for (int v = sink; v != source; ) {
                int id = parentArc[v];
                delta = min(delta, arcs[id].remaining);
                v = arcs[id ^ 1].to;
            }

            for (int v = sink; v != source; ) {
                int id = parentArc[v];
                arcs[id].remaining -= delta;
                arcs[id ^ 1].remaining += delta;
                v = arcs[id ^ 1].to;
            }

            total += delta;
        }

        return total;
    }

    long long remaining(int forward_id) const {
        return arcs[forward_id].remaining;
    }

    // Hữu ích khi chuyển sang pha tối ưu nguồn-đích:
    // loại hoàn toàn một cạnh phụ nhưng giữ nguyên mã các cung khác.
    void disable_pair(int forward_id) {
        arcs[forward_id].remaining = 0;
        arcs[forward_id ^ 1].remaining = 0;
    }
};

struct BoundedEdge {
    int from;
    int to;
    long long lower;
    long long upper;
    int forward_id = -1;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<long long> demand(n);
    long long totalDemand = 0;

    for (long long& x : demand) {
        cin >> x;
        totalDemand += x;
    }

    vector<BoundedEdge> edges(m);
    bool boundsValid = true;

    for (BoundedEdge& e : edges) {
        cin >> e.from >> e.to >> e.lower >> e.upper;
        if (e.lower > e.upper) {
            boundsValid = false;
        }
    }

    if (!boundsValid || totalDemand != 0) {
        cout << "NO\n";
        return 0;
    }

    int superSource = n;
    int superSink = n + 1;
    MaxFlow network(n + 2);

    vector<long long> need(n, 0);

    for (BoundedEdge& e : edges) {
        e.forward_id =
            network.add_edge(e.from, e.to, e.upper - e.lower);

        need[e.from] -= e.lower;
        need[e.to] += e.lower;
    }

    for (int v = 0; v < n; ++v) {
        need[v] -= demand[v];
    }

    long long required = 0;

    for (int v = 0; v < n; ++v) {
        if (need[v] > 0) {
            network.add_edge(superSource, v, need[v]);
            required += need[v];
        } else if (need[v] < 0) {
            network.add_edge(v, superSink, -need[v]);
        }
    }

    long long sent = network.max_flow(superSource, superSink);

    if (sent != required) {
        cout << "NO\n";
        return 0;
    }

    cout << "YES\n";
    for (const BoundedEdge& e : edges) {
        long long extra =
            (e.upper - e.lower) - network.remaining(e.forward_id);
        long long flow = e.lower + extra;
        cout << flow << '\n';
    }

    return 0;
}
~~~

### 8.3. Luồng gốc không chứa các cạnh phụ

Khi in, chỉ duyệt vector các cạnh gốc. Không xuất:

- Cạnh từ siêu nguồn.
- Cạnh vào siêu đích.
- Cung hủy nhân tạo.

Các cạnh phụ chỉ là phương tiện tìm \(x\). Chúng không là tuyến vận chuyển hoặc lựa chọn thật của đầu vào.

Nếu cần chứng chỉ vô nghiệm, có thể duyệt mạng dư từ siêu nguồn để lấy một lát cắt của **mạng phụ**, rồi diễn giải riêng. Không gọi các cung phụ là cạnh gốc bị vi phạm.

### 8.4. Tính an toàn của số học

Theo giới hạn:

- Tổng mọi cận dưới không vượt \(500\cdot10^{12}=5\cdot10^{14}\).
- Tổng độ lớn nhu cầu không vượt \(100\cdot10^{12}=10^{14}\).
- Tổng need dương có cận dư an toàn \(6\cdot10^{14}\).

Các capacity phụ, tổng required, lượng gửi và phép cộng cân bằng đều vừa số nguyên có dấu 64 bit.

Mỗi cạnh gốc có flow không vượt \(10^{12}\). Một balance đỉnh có thể là tổng nhiều cạnh, nên cũng phải dùng `long long`.

Không đổi riêng kiểu flow mà để need hoặc required là `int`. Phần tạo mạng phụ có thể tràn trước khi max-flow được gọi.

### 8.5. Ví dụ tuần hoàn

~~~text
3 3
0 0 0
0 1 2 5
1 2 1 4
2 0 0 3
~~~

Theo thứ tự BFS và cạnh của chương trình, một đầu ra là:

~~~text
YES
2
2
2
~~~

Có thể tồn tại nhiều nghiệm khác trong các cận. Không so cứng từng flow nếu đề cho bất kỳ tuần hoàn khả thi nào.

### 8.6. Cùng một cạnh, nhu cầu khác làm câu trả lời khác

Đầu vào:

~~~text
2 1
-3 3
0 1 2 5
~~~

Đầu ra:

~~~text
YES
3
~~~

Nguồn \(0\) phải phát ròng \(3\), đỉnh \(1\) nhận ròng \(3\). Cạnh đủ năng lực để gửi đúng \(3\).

Nếu thay dòng nhu cầu thành:

~~~text
0 0
~~~

thì vô nghiệm: cạnh bắt buộc gửi ít nhất \(2\), nhưng không có đường quay lại để mọi đỉnh cân bằng.

Khả thi phụ thuộc cả cận cạnh lẫn phương trình ở đỉnh. Không chỉ kiểm tra từng khoảng \([L,U]\) là đủ.

### 8.7. Trường hợp required bằng \(0\)

Nếu mọi need bằng \(0\), nền cận dưới đã đáp ứng nhu cầu đỉnh.

Luồng \(x=0\) là hợp lệ. Max-flow mạng phụ trả \(0\), bằng required. Chương trình khôi phục mọi \(f_e=L_e\).

Điều này không yêu cầu mọi cận dưới bằng \(0\). Chúng có thể tạo một vòng cân bằng có lượng dương.

### 8.8. Độ phức tạp

Mạng phụ có:

\[
V'=n+2,\qquad E'\le m+n
\]

cạnh logic trước khi nhân đôi cung dư. Mỗi đỉnh gốc tạo nhiều nhất một cạnh tới một trong hai đỉnh phụ.

Phép biến đổi và khôi phục tốn \(O(n+m)\), bộ nhớ \(O(n+m)\).

Với lõi Edmonds–Karp, cận quen thuộc cho phần chính là:

\[
O(V'E'^2).
\]

Nếu giữ nhiều đỉnh cô lập trong cách cài đặt trực tiếp, còn có công việc khởi tạo mảng BFS và đầu vào; có thể tính rõ \(O(V'+E')\) cho mỗi lượt. Cận này phù hợp để chọn bài minh họa mạng vừa và làm bộ đối chiếu, không phải lời hứa nhanh cho mọi \(n,m\).

Thay lõi max-flow không thay đổi số đỉnh, số cạnh của phép biến đổi hoặc tiêu chuẩn sent bằng required.

## 9. Gửi đúng một lượng F từ nguồn tới đích

### 9.1. Dùng nhu cầu đỉnh trực tiếp

Với hai đỉnh khác nhau \(s,t\), muốn lượng phát ròng ở \(s\) và nhận ròng ở \(t\) bằng \(F\ge0\):

\[
b[s]=-F,\qquad b[t]=F,
\]

các đỉnh khác bằng \(0\).

Chạy đúng chương trình khả thi. Một nghiệm in ra thỏa:

\[
\operatorname{out}_f(s)-\operatorname{in}_f(s)=F,
\]

\[
\operatorname{in}_f(t)-\operatorname{out}_f(t)=F.
\]

Nếu đầu vào có cạnh đi vào nguồn hoặc đi ra đích, định nghĩa vẫn dùng lượng **ròng**, không chỉ tổng cạnh đi ra nguồn.

### 9.2. Cách tương đương: thêm cạnh đóng vòng cố định

Có thể giữ mọi nhu cầu bằng \(0\), thêm cạnh phụ:

\[
t\to s,\qquad [F,F].
\]

Lượng \(F\) đi từ \(t\) về \(s\) trên cạnh này đóng lại lượng đi ròng \(s\to t\) ở các cạnh gốc thành một tuần hoàn.

Khi bỏ cạnh phụ khỏi nghiệm, các cạnh gốc mang đúng lượng ròng \(F\).

Cạnh có lower bằng upper vẫn phải cập nhật base ở hai đầu dù sức chứa phần bổ sung bằng \(0\). Bỏ qua mọi cạnh có \(U-L=0\) mà cũng bỏ cập nhật cận dưới là sai.

Hai cách là những mô hình tương đương cho yêu cầu đúng F. Không cần dùng cả nhu cầu \(-F,+F\) lẫn cạnh đóng vòng cố định cùng lúc, vì sẽ áp yêu cầu hai lần.

### 9.3. Ví dụ có một khoảng lượng khả thi

Các cạnh gốc:

~~~text
s -> a: [2,5]
a -> t: [2,4]
s -> t: [0,3]
~~~

Luồng qua nhánh \(s\to a\to t\) phải bằng nhau trên hai cạnh, nằm từ \(2\) đến \(4\). Nhánh trực tiếp có thể từ \(0\) đến \(3\).

Do đó:

- Đúng \(F=1\): không khả thi vì hai cạnh đầu đã buộc gửi ít nhất \(2\).
- Đúng \(F=5\): khả thi, chẳng hạn nhánh qua a gửi \(2\), trực tiếp gửi \(3\).
- Đúng \(F=7\): khả thi, nhánh qua a gửi \(4\), trực tiếp gửi \(3\).
- Đúng \(F=8\): không khả thi vì vượt năng lực tổng tới đích.

Kiểm tra “gửi đúng F” không phải một vị từ luôn đúng khi giảm F. Cận dưới có thể cấm cả các giá trị quá nhỏ.

Không tìm kiếm nhị phân trên F với giả định “đúng ở F thì mọi số nhỏ hơn cũng đúng” như bài max-flow không cận dưới.

## 10. Tìm lượng cực đại từ s tới t có cận dưới

### 10.1. Phạm vi của cách làm

Xét bài:

- \(s\ne t\).
- Mọi đỉnh khác nguồn và đích cân bằng.
- Cạnh gốc có \(0\le L\le U\).
- Cần một luồng nguồn-đích có giá trị ròng \(F\ge0\), rồi tối đa hóa F.

Thêm cạnh đóng vòng:

\[
t\to s,\qquad [0,B_{\max}],
\]

với \(B_{\max}\) đủ lớn để không chặn một giá trị gốc hợp lệ.

Có thể chọn:

\[
B_{\max}=\sum_{e\in E}U_e.
\]

Vì giá trị ròng từ nguồn không lớn hơn tổng mọi cận trên, cận này đủ, miễn là tổng được tính trong kiểu an toàn.

Không cần lấy giá trị cực đại của kiểu số. Nếu không có cạnh hoặc mọi U bằng \(0\), \(B_{\max}=0\) vẫn đúng.

### 10.2. Pha một: tìm tuần hoàn khả thi

Áp dụng phép biến đổi cận dưới cho:

- Mọi cạnh gốc.
- Cạnh phụ \(t\to s\).

Tất cả \(b[v]=0\).

Thêm siêu nguồn, siêu đích theo need và chạy max-flow phụ.

Nếu không bão hòa required, không có luồng gốc thỏa các cận với giá trị \(F\ge0\) theo hợp đồng này.

Nếu khả thi, luồng trên cạnh đóng vòng là:

\[
F_0=B_{\max}-remaining[a_{\mathrm{return}}],
\]

vì lower của cạnh đó bằng \(0\).

Bỏ cạnh đóng vòng về mặt toán học, các cạnh gốc hiện tạo một luồng khả thi \(s\to t\) giá trị \(F_0\).

### 10.3. Pha hai: giữ mạng dư của nghiệm, bỏ cạnh phụ

Không khởi tạo lại luồng gốc bằng \(0\). Nghiệm vừa tìm là điểm bắt đầu hợp lệ của pha tối ưu.

Cần loại hoàn toàn:

- Mọi cạnh nối siêu nguồn hoặc siêu đích.
- Cạnh phụ đóng vòng \(t\to s\).

Với một cạnh phụ, phải vô hiệu **cả cung xuôi lẫn cung hủy**. Dùng:

~~~cpp
network.disable_pair(auxiliary_forward_id);
~~~

như API đã có.

Giữ nguyên mã và các cung dư của các cạnh biến đổi gốc. Không erase phần tử giữa vector arcs, vì mã ghép và danh sách kề sẽ lệch.

### 10.4. Vì sao không chỉ xóa sức chứa xuôi của cạnh đóng vòng?

Nếu cạnh đóng vòng đang mang \(F_0>0\), cung hủy của nó đi từ \(s\) tới \(t\) có dư \(F_0\).

Nếu giữ cung đó trong pha hai, max-flow mới có thể đi thẳng từ \(s\) tới \(t\) qua quyền hủy cạnh phụ, rồi cộng lượng đó vào đáp án dù không tăng flow trên bất kỳ tuyến gốc nào tương ứng.

Điều này có thể đếm sai cả lượng đang có.

Tương tự, các cung hủy của cạnh siêu nguồn hoặc siêu đích có thể tạo đường điều chỉnh không thuộc bài gốc. Phải vô hiệu cả cặp của mọi cạnh phụ.

### 10.5. Chạy tăng thêm trên các cạnh gốc

Sau khi loại phụ, mạng dư gốc có:

- Dư xuôi:
  \[
  U_e-f_e.
  \]
- Dư hủy:
  \[
  f_e-L_e.
  \]

Đây là những thay đổi giữ \(L_e\le f_e\le U_e\). Chúng không phải dư hủy \(f_e\) của một bài không cận dưới.

Chạy max-flow từ \(s\) tới \(t\) trên mạng dư này. Gọi \(\Delta\) là lượng tăng thêm mà hàm trả.

Kết quả:

\[
F_{\max}=F_0+\Delta.
\]

Khôi phục flow từng cạnh gốc vẫn bằng:

\[
L_e+(U_e-L_e)-remaining[a_e].
\]

### 10.6. Khung cài đặt với lớp MaxFlow

~~~text
thêm mọi cạnh gốc sức chứa U-L và tính base
thêm cạnh return: t -> s sức chứa Bmax
thêm các cạnh siêu nguồn/siêu đích, lưu mã của từng cạnh phụ

sent = max_flow(S*,T*)
nếu sent != required:
    không có luồng khả thi theo hợp đồng F >= 0

F0 = Bmax - remaining(return_id)

với mọi mã cạnh siêu nguồn/siêu đích:
    disable_pair(id)
disable_pair(return_id)

delta = max_flow(s,t)
answer = F0 + delta
khôi phục flow các cạnh gốc
~~~

Các đỉnh phụ có thể còn nằm trong vector danh sách kề, nhưng mọi cung của chúng đã có dư \(0\), nên không tham gia đường tăng.

Hàm max_flow trong chương trình trả **lượng tăng thêm trong lần gọi**, vì vậy cộng \(F_0\) đúng một lần. Không lấy sent của pha một làm giá trị \(F_0\): hai đại lượng có nghĩa khác nhau.

### 10.7. Vì sao pha hai đạt cực đại?

Mọi đường tăng trong mạng dư gốc giữ các cận và cân bằng ở đỉnh trung gian, đồng thời tăng giá trị ròng nguồn-đích.

Nếu có một luồng gốc khả thi khác với giá trị lớn hơn, hiệu giữa nó và luồng hiện tại cho một cách thay đổi:

- Tăng cạnh khi luồng mới lớn hơn.
- Giảm cạnh khi luồng mới nhỏ hơn.
- Mọi lượng thay đổi đều nằm trong dư \(U-f\) hoặc \(f-L\).

Phần thay đổi có giá trị ròng dương từ \(s\) tới \(t\), nên có thể tìm một đường tăng phù hợp trong phần dư.

Do đó, khi không còn đường tăng, không có một luồng khả thi giá trị lớn hơn. Nghiệm hiện tại đạt cực đại.

### 10.8. Ví dụ hai pha

Với ba cạnh ở mục 9, chọn \(B_{\max}=5+4+3=12\).

Một tuần hoàn khả thi có thể cho:

~~~text
s -> a: 2
a -> t: 2
s -> t: 0
t -> s phụ: 2
~~~

Nên \(F_0=2\).

Sau khi bỏ các cạnh phụ, có thể tăng thêm:

- \(2\) qua nhánh \(s\to a\to t\).
- \(3\) qua cạnh trực tiếp.

\[
\Delta=5,\qquad F_{\max}=2+5=7.
\]

Một thuật toán chỉ tìm khả thi rồi dừng sẽ trả \(2\), chưa tối ưu. Một thuật toán cộng required của pha phụ vào kết quả cũng không có cơ sở đúng.

### 10.9. Chú ý giá trị ròng âm

Cạnh đóng vòng \(t\to s\) có flow không âm nên mô hình phía trên chỉ biểu diễn các luồng gốc có giá trị \(F\ge0\).

Nếu đề cho phép giá trị ròng âm, hoặc cạnh có cận dưới bắt buộc lượng ròng đi từ \(t\) về \(s\), phải nêu rõ miền giá trị và điều chỉnh mô hình.

Ví dụ chỉ có cạnh gốc \(t\to s\) bắt buộc \(1\) đơn vị: hệ cận có một dòng hợp lệ với giá trị nguồn-đích \(F=-1\), nhưng không có dòng giá trị không âm.

Không gọi kết luận “không có nghiệm F không âm” là “không có bất kỳ dòng nào thỏa cận” trong một đề cho miền giá trị khác.

## 11. Yêu cầu lượng nằm trong một khoảng

Nếu cần tồn tại lượng gốc \(F\) thỏa:

\[
A\le F\le B,\qquad 0\le A\le B,
\]

thêm cạnh đóng vòng:

\[
t\to s,\qquad [A,B],
\]

rồi kiểm tra tuần hoàn.

Cạnh này có cận dưới A nên phải góp vào base và chỉ có sức chứa bổ sung \(B-A\).

Đúng \(F\) là trường hợp \([F,F]\). Chỉ yêu cầu một lượng không âm trong miền rộng là \([0,B_{\max}]\).

Nếu cần một vị từ đơn điệu để tìm kiếm ngưỡng lượng tối đa, có thể xét “tồn tại F ít nhất X” qua khoảng \([X,B_{\max}]\). Tăng X làm miền nghiệm nhỏ đi. Đây là một câu hỏi khác với “tồn tại đúng X”.

Tuy nhiên, chạy hai pha trực tiếp như mục 10 thường tránh nhiều lần gọi bộ giải khi mục tiêu chỉ là max-flow có cận dưới.

## 12. Mô hình phân công có quota tối thiểu

### 12.1. Mỗi người nhận đúng một công việc

Có một tập người và các nhóm công việc:

- Mỗi người phải vào đúng một nhóm được phép.
- Nhóm \(j\) nhận ít nhất \(L_j\), nhiều nhất \(U_j\) người.

Tạo:

- Nguồn \(s\).
- Một đỉnh cho mỗi người.
- Một đỉnh cho mỗi nhóm.
- Đích \(t\).

Các cạnh:

\[
s\to person_i:\ [1,1],
\]

\[
person_i\to group_j:\ [0,1]
\quad\text{khi cặp được phép},
\]

\[
group_j\to t:\ [L_j,U_j].
\]

Thêm \(t\to s\) để đóng vòng, với cận trên đủ số người. Nếu mọi người có đúng một cạnh từ nguồn cố định \(1\), tổng lượng khi khả thi đã bằng số người.

### 12.2. Vì sao luồng nguyên giải mã được?

Cận và sức chứa nguyên, các lần tăng giữ luồng nguyên.

Tại đỉnh người:

- Nhận đúng \(1\) từ nguồn.
- Bảo toàn buộc gửi đúng \(1\) ra các nhóm được phép.
- Mỗi cạnh người-nhóm có flow \(0\) hoặc \(1\).

Vì vậy, đúng một cạnh gốc người-nhóm mang \(1\), cho lựa chọn của người đó.

Tại nhóm, tổng vào bằng flow nhóm-đích, nằm trong quota.

Khi in phân công, chỉ đọc các cạnh gốc người-nhóm. Không xem các cạnh siêu nguồn hoặc cạnh đóng vòng là một lựa chọn thật.

### 12.3. Kiểm tra tổng quota chỉ là điều kiện cần

Với N người:

\[
\sum_jL_j\le N\le\sum_jU_j
\]

là điều kiện cần.

Nó chưa đủ nếu quan hệ được phép hạn chế. Một nhóm cần tối thiểu hai người nhưng chỉ có một người được phép vào thì vẫn vô nghiệm, dù tổng quota toàn mạng có vẻ phù hợp.

Max-flow mạng phụ kiểm tra cả giới hạn theo các nhóm đường và những lát cắt có thể chặn việc phân phối.

### 12.4. Không thay cận dưới bằng một ưu tiên tham lam

Chạy phân công bình thường rồi “cố lấp các nhóm thiếu” có thể cần chuyển nhiều người qua chuỗi đổi chỗ. Một lựa chọn cũ có thể phải bị hủy bằng cạnh dư.

Phép cận dưới biến toàn bộ yêu cầu thành một hệ khả thi đồng thời. Không phải xử lý từng quota theo thứ tự và hy vọng các quota sau vẫn còn đủ lựa chọn.

## 13. Kiểm tra nghiệm và nhận ra điểm nghẽn theo lát cắt

### 13.1. Kiểm tra các cạnh gốc

Với mỗi cạnh được in:

\[
L_e\le f_e\le U_e.
\]

Không chỉ kiểm tra \(0\le f_e\le U_e\), vì như vậy bỏ mất yêu cầu thấp nhất.

Nếu một cạnh không còn chỗ bổ sung, tức \(L=U\), flow phải đúng bằng giá trị cố định đó.

Cạnh song song được kiểm tra riêng theo mã. Một tổng flow đúng giữa hai đỉnh không bảo đảm từng cạnh đều thỏa khoảng của nó.

### 13.2. Kiểm tra phương trình từng đỉnh

Khởi tạo balance bằng \(0\), rồi với mỗi cạnh gốc \(u\to v\):

~~~text
balance[u] -= f
balance[v] += f
~~~

Cần có:

\[
balance[v]=b[v]
\]

ở mọi đỉnh.

Dấu ở đây giống định nghĩa \(b=\text{vào trừ ra}\). Không lấy một hàm kiểm tra từ bài khác dùng “ra trừ vào” rồi so trực tiếp mà không đổi dấu.

Trong tuần hoàn, mọi balance bằng \(0\).

Trong bài gửi đúng F:

\[
balance[s]=-F,\qquad balance[t]=F,
\]

mọi đỉnh khác bằng \(0\).

### 13.3. Không chỉ kiểm tra tổng toàn mạng

Tổng balance của mọi đỉnh luôn bằng \(0\) nếu cộng mỗi cạnh vào hai đầu đúng dấu. Điều đó không chứng minh từng đỉnh đạt nhu cầu.

Ví dụ một cạnh \(0\to1\) gửi \(3\), nhưng đề yêu cầu tuần hoàn:

~~~text
balance = [-3,3]
~~~

Tổng bằng \(0\), song cả hai đỉnh đều không cân bằng.

Điều kiện \(\sum b=0\) là cần, không đủ. Phải so từng đỉnh và kiểm tra sức chứa các đường có thể bù.

### 13.4. Điều kiện cần qua một tập đỉnh

Với một tập đỉnh \(X\), cộng phương trình cân bằng:

\[
\sum_{v\in X}b[v]
=
\sum_{\text{cạnh vào }X}f_e
-
\sum_{\text{cạnh ra }X}f_e.
\]

Các cạnh nội bộ X triệt tiêu.

Từ giới hạn cạnh, có:

\[
\sum_{\text{vào }X}L_e
-
\sum_{\text{ra }X}U_e
\le
\sum_{v\in X}b[v]
\le
\sum_{\text{vào }X}U_e
-
\sum_{\text{ra }X}L_e.
\]

Nếu vi phạm một trong hai vế, hệ không khả thi.

Đây là một cách đọc ý nghĩa điểm nghẽn: tổng nhu cầu của một nhóm có thể vượt năng lực đi vào, hoặc mức bắt buộc đi vào có thể không thoát ra được qua các cận trên.

Không cần liệt kê mọi tập X trong lời giải lớn. Max-flow mạng phụ kiểm tra tính khả thi bằng đường tăng và lát cắt trong thời gian phù hợp hơn.

### 13.5. Riêng tuần hoàn không nhu cầu

Với \(b=0\), một điều kiện cần là:

\[
\sum_{\text{vào }X}L_e
\le
\sum_{\text{ra }X}U_e.
\]

Ví dụ một nhóm bắt buộc nhận ít nhất \(7\), nhưng chỉ có thể gửi ra nhiều nhất \(4\), không thể cân bằng.

Lấy phần bù của X cho bất đẳng thức tương ứng ở chiều kia. Khi tìm một ca vô nghiệm nhỏ, nhìn một nhóm đỉnh thay vì một đỉnh riêng thường làm rõ nguyên nhân.

Các cạnh nội bộ nhóm không tăng năng lực qua ranh giới. Không cộng mọi cận trên trong nhóm rồi xem đó là khả năng đáp ứng lượng vào hoặc ra nhóm.

## 14. Những lỗi thường gặp

### 14.1. Chỉ thay capacity bằng U-L

Phần này mới kiểm soát giới hạn cạnh của biến x. Nó chưa bù mất cân bằng do đã đặt các cận dưới.

Nếu bỏ need và các cạnh nhu cầu, zero-flow trên mạng U-L có thể được xem là thành công dù nền \(L\) không bảo toàn.

### 14.2. Thêm chiều siêu nguồn theo một công thức thuộc quy ước dấu khác

Trong bài:

\[
need=base-b
\]

và need dương nhận cạnh từ siêu nguồn.

Nếu tự định nghĩa need là “lượng còn phải nhận ròng”, dấu sẽ ngược. Hai cách đều có thể đúng khi viết nhất quán, nhưng trộn công thức tính của cách này với chiều cạnh của cách kia thì sai.

Một ca duy nhất cạnh \(0\to1\), lower \(3\), tuần hoàn b bằng \(0\), giúp kiểm tra: phải tìm đường bù từ \(1\) về \(0\), không phải gửi thêm từ \(0\) tới \(1\).

### 14.3. Quên nhu cầu đỉnh hoặc trừ sai dấu

Khi \(b\ne0\), chỉ dùng base sẽ giải bài tuần hoàn khác với đề.

Từ phương trình, phần x phải có ra trừ vào bằng base trừ b. Hãy viết phương trình trước khi sửa một dấu.

Ví dụ không có lower, nguồn phát \(3\), đích nhận \(3\):

~~~text
b[source] = -3
b[sink]   =  3
need[source] =  3
need[sink]   = -3
~~~

Mạng phụ phải có tuyến siêu nguồn tới nguồn gốc, qua các cạnh gốc tới đích gốc, rồi siêu đích.

### 14.4. Kiểm tra một cạnh phụ đầy thay cho tất cả

Nếu required là tổng \(10\), max-flow mới gửi \(8\), hệ vẫn vô nghiệm dù một số cạnh phụ đã đầy.

So sent bằng required hoặc kiểm tra mọi cạnh siêu nguồn. Không dùng điều kiện sent dương để kết luận khả thi.

### 14.5. Bỏ kiểm tra tổng nhu cầu

Nếu tổng b khác \(0\), tổng need dương và âm không bằng nhau. Có thể bão hòa một phía mà phía kia vẫn chưa đủ theo yêu cầu gốc.

Kiểm tra \(\sum b=0\) trước khi dùng tiêu chuẩn tổng sent bằng required theo mạng đã xây.

### 14.6. Khôi phục chỉ phần x

Flow từ mạng biến đổi chưa gồm lượng bắt buộc.

Phải in:

\[
L_e+x_e.
\]

Nếu in riêng \(x_e\), nhiều cạnh sẽ thấp hơn cận dưới. Ngược lại, cộng lower hai lần cũng sai.

### 14.7. Khởi tạo cung hủy bằng lower

Trong mạng x, giá trị khởi đầu là \(0\). Cung hủy ban đầu của x phải bằng \(0\).

Quyền giảm flow gốc chỉ tới mức L, nên dung lượng hủy sau khi có nghiệm là \(f-L=x\), không phải toàn bộ f.

### 14.8. Bỏ qua cạnh lower bằng upper

Cạnh đó có phần bổ sung bằng \(0\), nhưng vẫn bắt buộc mang lower và tạo base ở hai đầu.

Có thể không cần một cung x đi được, nhưng không được bỏ cập nhật base và việc in lại flow cố định.

### 14.9. Cho rằng liên thông hoặc liên thông mạnh là đủ

Một mạng có đường quay về giữa các đỉnh vẫn có thể thiếu sức chứa để bù lower.

Chu trình hai đỉnh, cạnh đi buộc \(3\), cạnh về tối đa \(2\), là một mạng liên thông mạnh nhưng không có tuần hoàn thỏa cận.

Cần năng lực định lượng, không chỉ tồn tại đường.

### 14.10. Dùng giá trị pha một làm lượng gửi gốc

Max-flow từ siêu nguồn trả lượng bù cho need. Lượng gốc F trong cách đóng vòng nằm trên cạnh \(t\to s\).

Đọc flow cạnh đó trước khi vô hiệu nó. Sau đó cộng lượng tăng thêm từ s tới t trong pha hai.

### 14.11. Loại cạnh phụ chỉ một chiều

Phải tắt cả cung xuôi và cung hủy.

Ví dụ chỉ có cạnh gốc \(s\to t\) với \([2,5]\). Một nghiệm khả thi gửi \(2\), cạnh phụ \(t\to s\) cũng mang \(2\).

Nếu chỉ tắt dư xuôi cạnh phụ, còn cung hủy \(s\to t\) dư \(2\). Pha tăng thêm có thể đếm:

- \(3\) qua năng lực gốc còn lại.
- \(2\) qua cung hủy của cạnh phụ.

Cộng F0 sẽ báo \(2+5=7\), vượt cận trên gốc \(5\). Tắt cả cặp tránh lỗi này.

### 14.12. Xóa hoặc sắp xếp mảng cung sau khi đã giữ mã

Các mã cạnh, phép XOR với \(1\) và danh sách kề dựa vào vị trí cung.

Để vô hiệu cạnh phụ, đặt hai residual về \(0\), không erase một phần tử giữa vector. Nếu cần một cấu trúc khác, phải cập nhật toàn bộ tham chiếu tương ứng.

### 14.13. Đặt Bmax quá nhỏ hoặc quá lớn không có căn cứ

Cận quá nhỏ làm cạnh đóng vòng chặn một luồng gốc hợp lệ.

Một hằng quá lớn sát giới hạn kiểu có thể làm tổng capacity hoặc total tràn.

Dùng cận từ dữ liệu, như tổng mọi U khi nó vừa kiểu số theo giới hạn, và tính tổng bằng kiểu đủ rộng ngay từ đầu.

### 14.14. Tìm kiếm nhị phân trên “đúng F” theo giả định sai

Cận dưới có thể tạo khoảng khả thi không bắt đầu từ \(0\). Một F nhỏ có thể không được, F lớn hơn lại được, rồi quá lớn lại không được.

Nếu muốn tìm kiếm ngưỡng, xác định một vị từ đơn điệu thật, như tồn tại lượng ít nhất X trong một miền trên đã biết. Hoặc dùng trực tiếp hai pha max-flow.

### 14.15. Cắt nhỏ nhất thông thường không còn công thức cũ một cách máy móc

Trong bài max-flow có lower, với một cắt gốc \(S,T\):

\[
F=
\sum_{S\to T}f_e-\sum_{T\to S}f_e
\le
\sum_{S\to T}U_e-\sum_{T\to S}L_e.
\]

Cận trên có phần trừ các lower đi ngược cắt. Nó không chỉ là tổng U đi ra như mô hình không lower.

Đối với pha khả thi, chứng chỉ cắt thường được lấy trên mạng phụ đã biến đổi. Giữ rõ đang xét cắt của mạng nào và giá trị nào.

## 15. Bộ kiểm thử có chủ đích

### 15.1. Không có cạnh, không có nhu cầu

~~~text
2 0
0 0
~~~

Đầu ra `YES`, không có dòng flow cạnh.

Một mạng không liên thông vẫn có thể có tuần hoàn khả thi: zero-flow đáp ứng tất cả. Không báo vô nghiệm chỉ vì không có đường giữa mọi cặp đỉnh.

### 15.2. Nhu cầu không có đường đáp ứng

~~~text
2 0
-1 1
~~~

Tổng nhu cầu bằng \(0\), nhưng không có cạnh nào chuyển lượng từ \(0\) sang \(1\). Đầu ra `NO`.

Ca này tách điều kiện tổng bằng \(0\) khỏi khả năng thực hiện trên mạng.

### 15.3. Tổng nhu cầu khác 0

~~~text
2 1
-2 3
0 1 0 10
~~~

Đầu ra `NO`. Cạnh rộng cũng không tạo thêm một đơn vị nguồn thiếu của toàn mạng.

### 15.4. Một cạnh lower dương không có đường hồi

~~~text
2 1
0 0
0 1 1 5
~~~

Đầu ra `NO` cho tuần hoàn.

Nếu đổi b thành \([-1,1]\), chọn flow \(1\) là hợp lệ. Đây là ca trực tiếp cho dấu cân bằng.

### 15.5. Chu trình có khả năng bù

~~~text
2 2
0 0
0 1 3 5
1 0 0 4
~~~

Có nghiệm, chẳng hạn hai cạnh cùng mang \(3\). Đầu ra phải thỏa hai cận và cân bằng, không bắt buộc đúng một bộ flow nếu có nhiều lựa chọn.

### 15.6. Chu trình thiếu một đơn vị sức chứa

~~~text
2 2
0 0
0 1 3 5
1 0 0 2
~~~

Đầu ra `NO`. Mạng liên thông mạnh nhưng cận về chỉ \(2\), không bù được luồng nền \(3\).

Thay \(2\) bằng \(3\) thì khả thi. Cặp ca sát ngưỡng này bắt lỗi so sánh thiếu một đơn vị.

### 15.7. Các cạnh cố định tự cân bằng

~~~text
3 3
0 0 0
0 1 2 2
1 2 2 2
2 0 2 2
~~~

Đầu ra `YES`, mọi flow bằng \(2\). Required bằng \(0\) dù tổng lower bằng \(6\).

Nếu bỏ một cạnh hoặc đổi một mức cố định mà không đổi nhu cầu tương ứng, có thể trở thành vô nghiệm.

### 15.8. Khuyên cố định

~~~text
1 1
0
0 0 5 5
~~~

Đầu ra:

~~~text
YES
5
~~~

Khuyên không làm lệch cân bằng nhưng vẫn phải giữ lower và được in lại đúng flow.

### 15.9. Cạnh song song có lower riêng

~~~text
2 3
0 0
0 1 1 2
0 1 2 3
1 0 3 5
~~~

Một nghiệm là \(1,2,3\). Hai cạnh cùng hướng vẫn có cận dưới riêng, nên phải khôi phục từng mã.

Kiểm tra tổng hai flow đi \(0\to1\) bằng flow về, nhưng đồng thời kiểm tra từng khoảng của hai cạnh đi.

### 15.10. Cận không nhất quán

~~~text
2 1
0 0
0 1 4 3
~~~

Đầu ra `NO` trước khi tạo capacity âm \(U-L\).

Không đưa cạnh sức chứa âm vào max-flow rồi hy vọng thuật toán tự nhận ra vô nghiệm.

### 15.11. Đúng F thấp hơn lower và cao hơn upper

Một cạnh \(s\to t\) có \([2,5]\).

- Đúng \(F=1\): không có.
- Đúng \(F=2\): có.
- Đúng \(F=5\): có.
- Đúng \(F=6\): không có.

Dùng b tại nguồn và đích để kiểm tra chương trình khả thi. Dùng cùng mạng để kiểm tra phiên bản max có hai pha phải trả \(5\).

### 15.12. Giá trị lớn và nhiều nhu cầu ở một đỉnh

Tạo nhiều cạnh có lower hoặc upper tới \(10^{12}\) cùng đi vào hoặc ra một đỉnh.

Mỗi cận riêng vừa kiểu 64 bit, nhưng need có thể vượt 32 bit do cộng nhiều cạnh. Kiểm tra cả base, need, required, flow phụ và balance đầu ra.

Dữ liệu phải nằm trong tổng cận đã phân tích; không dùng một phép tính tràn ngoài miền đề làm một bài kiểm tra tính đúng trong miền khác.

## 16. Đối chiếu bằng vét cạn mạng nhỏ

### 16.1. Liệt kê từng lượng luồng nguyên

Với số cạnh ít và khoảng nhỏ, liệt kê:

\[
f_e\in\{L_e,L_e+1,\ldots,U_e\}
\]

cho từng cạnh.

Số tổ hợp:

\[
\prod_{e\in E}(U_e-L_e+1).
\]

Với mỗi tổ hợp:

1. Tính balance vào trừ ra của mọi đỉnh.
2. So với b.
3. Nếu mọi đỉnh khớp, đã tìm thấy một nghiệm.

Cách này có thể tăng theo hàm mũ, nên chỉ dùng cho bộ đối chiếu nhỏ, chẳng hạn cận trên vài đơn vị và số cạnh rất ít.

Các cận và nhu cầu nguyên cho phép dùng phép liệt kê nguyên để kiểm tra khả thi: nếu phép biến đổi có nghiệm, thuật toán tăng luồng với dữ liệu nguyên cũng tạo được nghiệm nguyên.

### 16.2. Kiểm tra đầu ra mà không ép một nghiệm cố định

Nếu lời giải báo YES:

- Có đúng một flow cho mỗi cạnh gốc.
- Mọi flow trong cận.
- Mọi balance bằng b.

Nếu bộ vét cạn tìm ít nhất một nghiệm, lời giải không cần in đúng tổ hợp đầu tiên của vét cạn.

Nếu lời giải báo NO nhưng vét cạn tìm được một flow, giữ flow đó như một chứng cứ khả thi để tìm lỗi tạo need hoặc mạng phụ.

### 16.3. Đối chiếu bài max có cận dưới

Trên mạng rất nhỏ, liệt kê mọi tổ hợp thỏa cận:

- Kiểm tra bảo toàn ở các đỉnh trung gian.
- Tính \(F=\operatorname{out}(s)-\operatorname{in}(s)\).
- Kiểm tra balance ở t tương ứng.
- Chỉ giữ \(F\ge0\) nếu đó là hợp đồng.
- Lấy F lớn nhất.

So với kết quả hai pha. Kiểm tra flow cuối theo mã, không chỉ con số F.

Ca một cạnh \([2,5]\) là phép kiểm tra tối thiểu cho việc xóa cả hai hướng cạnh return.

### 16.4. Tính chất biến đổi hữu ích

Khi giữ nhu cầu b:

- Tăng U của một cạnh không thể làm một hệ khả thi thành vô nghiệm.
- Giảm L của một cạnh, vẫn không âm và không vượt U, không thể làm hệ khả thi thành vô nghiệm.
- Thu hẹp khoảng có thể làm mất nghiệm.
- Đổi tên đỉnh nhất quán không đổi tính khả thi.
- Đổi thứ tự các cạnh không đổi tính khả thi, nhưng nghiệm được chọn có thể khác.

Nhân mọi L, U và b với cùng một số nguyên dương giữ tính khả thi. Luồng khả thi có thể nhân theo đó; phép biến đổi mạng cũng có các capacity được nhân cùng mức.

Chỉ dùng khi số mới và tổng vẫn vừa kiểu.

Không chỉ nhân cận cạnh mà quên nhân b, vì khi ấy yêu cầu cân bằng không còn là cùng bài đã đổi tỷ lệ.

### 16.5. Các bất biến để kiểm tra từng tầng

Sau tạo base:

\[
\sum_vbase[v]=0.
\]

Sau kiểm tra \(\sum b=0\):

\[
\sum_vneed[v]=0.
\]

Sau một max-flow phụ thành công:

- Mọi cạnh siêu nguồn đầy.
- Mọi cạnh vào siêu đích đầy.
- Mỗi x nằm từ \(0\) tới \(U-L\).

Sau khôi phục:

- Mỗi f nằm từ L tới U.
- Mọi cân bằng khớp b.

Sau pha tối ưu nguồn-đích:

- Cận gốc vẫn giữ.
- Đỉnh trung gian vẫn cân bằng.
- Giá trị ròng khớp \(F_0+\Delta\).
- Không còn đường dư s tới t chỉ qua mạng gốc.

Tách các tầng giúp tìm đúng lỗi thay vì sửa dấu ở nhiều chỗ cùng lúc.

## 17. Đọc kết quả chấm và khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Hệ một cạnh lower dương bị coi là tuần hoàn hợp lệ | Có bỏ phần cân bằng nền không? |
| Cung-cầu đơn giản bị đảo chiều | Định nghĩa b, need và cạnh siêu nguồn có khớp không? |
| Tổng b khác 0 vẫn báo YES | Có kiểm tra tổng trước tiêu chuẩn bão hòa không? |
| Flow in nhỏ hơn lower | Có in x thay vì L+x không? |
| Flow vượt upper | Capacity x, reverse hoặc phép khôi phục có sai không? |
| Cạnh cố định mất tác dụng | Có bỏ cập nhật base khi U-L bằng 0 không? |
| Khuyên làm thay đổi need | Có cập nhật cộng và trừ tại cùng đỉnh nhất quán không? |
| Cạnh song song bị trộn | Có giữ mã cung xuôi riêng cho mỗi cạnh gốc không? |
| Pha khả thi đúng, giá trị max vượt cận | Có giữ cung hủy của cạnh return hoặc cạnh siêu nguồn không? |
| Max trả đúng một luồng ban đầu nhưng chưa lớn nhất | Có bỏ pha tăng thêm sau khả thi không? |
| Giá trị pha một bị dùng như F | Có đọc F0 từ cạnh đóng vòng không? |
| Sai khi lượng tối thiểu dương | Có giả định “đúng F” đơn điệu từ 0 không? |
| Sai tổng lớn | Base, need, required và tổng U có cùng kiểu đủ rộng không? |
| Time Limit Exceeded | Lõi max-flow có phù hợp kích thước mạng biến đổi không? |
| Khác một bộ flow tham khảo | Các nghiệm đều thỏa cận, nhu cầu và hợp đồng tối ưu không? |

Trước khi thay thuật toán max-flow, hãy kiểm tra phương trình của một đỉnh và chiều các cạnh phụ trên một ca hai đỉnh. Lỗi tạo mạng không được sửa bằng một bộ giải luồng nhanh hơn.

## 18. Bài tập tự luyện

### Bài 1 — Dấu của luồng nền

Một cạnh \(0\to1\), cận \([3,8]\), mọi b bằng \(0\).

1. Capacity phần x bằng bao nhiêu?
2. Base và need của hai đỉnh?
3. Thêm cạnh siêu nguồn, siêu đích theo chiều nào?
4. Nếu không có cạnh gốc nào khác, hệ tuần hoàn có nghiệm không?

### Bài 2 — Nhu cầu thay đổi kết luận

Cùng cạnh \([3,8]\), nhưng:

\[
b[0]=-5,\qquad b[1]=5.
\]

1. Need mới?
2. Phần x cần gửi bao nhiêu?
3. Flow gốc?
4. Vì sao cộng nhu cầu nhận vào base thay vì trừ sẽ sai theo quy ước của bài?

### Bài 3 — Chu trình hai cạnh

Có:

~~~text
0 -> 1: [4,7]
1 -> 0: [1,3]
~~~

Mọi b bằng \(0\).

1. Hệ có nghiệm không?
2. Tập đỉnh nào cho thấy giới hạn không bù nổi lower?
3. Nếu cận trên cạnh về đổi thành \(4\), một nghiệm là gì?

### Bài 4 — Cạnh cố định

Chu trình \(0\to1\to2\to0\), cả ba cạnh có \([2,2]\), nhu cầu bằng \(0\).

1. Mỗi capacity phần x?
2. Tổng lower?
3. Required của mạng phụ?
4. Nghiệm flow gốc?
5. Required bằng 0 có nghĩa mọi flow gốc bằng 0 không?

### Bài 5 — Gửi đúng lượng

Cạnh duy nhất \(s\to t\) có \([2,5]\).

1. Các F không âm nguyên nào khả thi?
2. Viết b cho đúng F bằng 4.
3. Viết cạnh đóng vòng tương đương.
4. Vì sao “khả thi đúng F” không đơn điệu theo quy tắc giảm F luôn đúng?

### Bài 6 — Hai pha tối đa hóa

Pha khả thi của cùng cạnh \([2,5]\) cho F0 bằng 2.

1. Dư xuôi và hủy của cạnh x gốc?
2. Cung hủy của cạnh return \(t\to s\) có chiều gì, lượng bao nhiêu?
3. Vì sao phải tắt nó?
4. Lượng tăng thêm thật và Fmax?

### Bài 7 — Phân công theo quota

Có bốn người, hai nhóm:

- Mỗi người vào đúng một nhóm.
- Mỗi nhóm nhận ít nhất 1, nhiều nhất 3.

1. Cận cạnh s tới mỗi người?
2. Cận cạnh người tới một nhóm được phép?
3. Cận cạnh nhóm tới t?
4. Nếu mọi người chỉ được phép vào nhóm thứ nhất, điều kiện tổng quota có đủ bảo đảm nghiệm không?

### Bài 8 — Kiểm tra luồng được in

Với từng cạnh, đã biết lower, upper và flow.

1. Cần kiểm tra những giới hạn nào?
2. Cách tính balance theo quy ước b?
3. Vì sao chỉ kiểm tra tổng balance bằng 0 là chưa đủ?
4. Khi có nhiều nghiệm, có cần so từng flow với một đáp án mẫu duy nhất không?

## 19. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Capacity phần x:

\[
8-3=5.
\]

Base và need:

~~~text
[-3,3]
~~~

Thêm \(S^*\to1\) sức chứa \(3\), và \(0\to T^*\) sức chứa \(3\).

Không có đường từ \(1\) về \(0\), nên không bù được và tuần hoàn vô nghiệm.

### Bài 2

\[
need=base-b=[-3,3]-[-5,5]=[2,-2].
\]

Thêm cạnh siêu nguồn tới \(0\), từ \(1\) tới siêu đích, mỗi cạnh capacity \(2\). Phần x gửi \(2\) trên cạnh gốc, khôi phục flow \(3+2=5\).

b là mức vào ròng cần đạt, nên từ phương trình phần x phải dùng base trừ b. Đổi dấu mà không đổi định nghĩa sẽ buộc một phương trình khác.

### Bài 3

Vô nghiệm: flow đi ít nhất \(4\), flow về nhiều nhất \(3\), không thể cân bằng.

Với tập \(X=\{1\}\), tổng lower vào X bằng \(4\), tổng upper ra X bằng \(3\), vi phạm điều kiện tuần hoàn.

Nếu cận về là \(4\), gửi \(4\) trên cả hai cạnh là hợp lệ.

### Bài 4

Mọi capacity x bằng \(0\). Tổng lower bằng \(6\), nhưng base ở mọi đỉnh bằng \(0\), nên required bằng \(0\).

Nghiệm gốc gửi \(2\) trên mỗi cạnh. Required đo phần cần bù, không là tổng lượng luồng gốc.

### Bài 5

Các giá trị nguyên khả thi:

~~~text
2,3,4,5
~~~

Đúng \(4\):

\[
b[s]=-4,\quad b[t]=4.
\]

Cách tương đương thêm \(t\to s\) có cận \([4,4]\), mọi b bằng \(0\).

F bằng \(1\) không khả thi dù F bằng \(2\) khả thi. Cận dưới loại các giá trị quá nhỏ, cận trên loại giá trị quá lớn.

### Bài 6

Capacity x bằng \(3\). Nghiệm gốc flow \(2\) có x bằng \(0\), nên dư xuôi gốc \(3\), dư hủy gốc \(0\).

Return đang mang \(2\), nên cung hủy của nó đi \(s\to t\) dư \(2\). Nếu giữ lại, pha hai có thể đếm việc hủy cạnh phụ như tăng flow gốc.

Sau khi tắt cả cặp return và các cạnh siêu nguồn/siêu đích, tăng thêm thật \(3\), tối đa bằng \(5\).

### Bài 7

- \(s\to person_i:\ [1,1]\).
- \(person_i\to group_j:\ [0,1]\), chỉ thêm cặp được phép.
- \(group_j\to t:\ [1,3]\).

Tổng quota có \(2\le4\le6\), nhưng nếu mọi người chỉ tới nhóm đầu, nhóm sau không thể nhận tối thiểu \(1\), còn nhóm đầu cũng chỉ chứa tối đa \(3\). Hệ vô nghiệm.

### Bài 8

Kiểm tra \(L_e\le f_e\le U_e\) theo từng mã.

Với cạnh \(u\to v\), trừ f ở balance[u], cộng f ở balance[v]. So từng balance với b.

Tổng balance bằng \(0\) tự triệt tiêu giữa đầu và cuối cạnh, chưa bảo đảm các nhu cầu riêng đúng.

Nhiều nghiệm có thể khác nhau. Chỉ cần mỗi nghiệm đáp ứng hợp đồng khả thi hoặc mục tiêu tối ưu được yêu cầu; không so cứng với một bộ flow tùy chọn.

## 20. Quy trình xử lý cận dưới và cân bằng luồng

1. **Chốt mục tiêu:** tuần hoàn khả thi, nhu cầu đỉnh, đúng F hay tối đa F?
2. **Chốt dấu của b:** trong bài này là vào trừ ra.
3. **Kiểm tra cận:** \(0\le L\le U\), tránh tạo capacity âm.
4. **Tách f thành L+x:** capacity mới là \(U-L\).
5. **Tính base ở cả hai đầu:** trừ L ở đầu nguồn cạnh, cộng L ở đầu đích cạnh.
6. **Tính need từ phương trình:** \(need=base-b\), không học dấu rời rạc.
7. **Kiểm tra tổng b bằng 0.**
8. **Nối các đỉnh phụ đúng chiều:** need dương nhận từ siêu nguồn, need âm gửi vào siêu đích.
9. **Bão hòa toàn bộ required:** gửi được một phần chưa là khả thi.
10. **Khôi phục flow gốc:** lower cộng phần x, theo mã từng cạnh.
11. **Nếu tối đa nguồn-đích:** đọc F0 từ cạnh đóng vòng, tắt cả hai chiều của mọi cạnh phụ, rồi tăng thêm trên dư gốc.
12. **Giữ đúng dư hủy:** phần được giảm là f trừ L, không phải f.
13. **Kiểm tra nghiệm theo từng đỉnh và cạnh.**
14. **Tính cận tổng và chọn lõi max-flow theo mạng đã biến đổi.**
15. **Đối chiếu mạng nhỏ bằng liệt kê flow và thử các ca sát cận.**

Cận dưới được xử lý bằng một nền luồng bắt buộc và một bài toán bù chênh lệch. Khi dấu cân bằng, chiều cạnh phụ và bước khôi phục nhất quán, max-flow thông thường có thể kiểm tra khả thi cho hệ cận; các bài nguồn–đích cần thêm một hợp đồng rõ ràng và pha tối ưu tương ứng.
