# Tìm thành phần liên thông mạnh bằng Tarjan hoặc Kosaraju

## 1. Vì sao đồ thị có hướng cần một khái niệm liên thông riêng?

Trong đồ thị vô hướng, nếu đi được từ \(u\) đến \(v\), ta cũng đi ngược về được. Trong đồ thị có hướng, điều này không còn đúng.

Ví dụ:

~~~text
0 -> 1 -> 2
     ^    |
     |----|
~~~

Ta có:

- \(1\) đi được đến \(2\), và \(2\) đi được về \(1\).
- \(0\) đi được đến \(1\), nhưng không có đường từ \(1\) về \(0\).

Vì vậy, các đỉnh không thuộc cùng một nhóm có thể đi qua lại tự do. Ta cần chia đồ thị thành những vùng mà bên trong mỗi vùng, mọi cặp đỉnh đều đi tới nhau được.

Những vùng đó là **thành phần liên thông mạnh**, thường viết tắt là **SCC — Strongly Connected Component**.

Hai thuật toán phổ biến:

- **Kosaraju:** hai lần duyệt, dùng thứ tự hoàn tất và đồ thị đảo.
- **Tarjan:** một lần DFS, dùng chỉ số phát hiện, giá trị low-link và một stack các đỉnh chưa được phân nhóm.

Cả hai có thể chạy trong \(O(n+m)\) với danh sách kề. Khác biệt chính nằm ở cách tổ chức dữ liệu và bất biến cần giữ.

Bài học trình bày cả hai, với cài đặt không đệ quy để xử lý được các đồ thị có đường DFS rất sâu trong giới hạn bộ nhớ cho phép.

## 2. Định nghĩa đúng của một SCC

### 2.1. Đi tới nhau theo cả hai chiều

Ký hiệu \(u\leadsto v\) nghĩa là tồn tại một đường đi có hướng từ \(u\) đến \(v\).

Hai đỉnh \(u,v\) thuộc cùng một SCC khi:

\[
u\leadsto v
\quad\text{và}\quad
v\leadsto u.
\]

Một SCC là một tập **cực đại theo quan hệ bao hàm** có tính chất mọi cặp đỉnh đi tới nhau được. “Cực đại” ở đây nghĩa là không thể thêm một đỉnh khác mà vẫn giữ tính chất, không có nghĩa SCC đó phải là nhóm có nhiều đỉnh nhất trong toàn đồ thị.

### 2.2. Vì sao các SCC tạo thành một phân hoạch?

Quan hệ “đi tới nhau được theo cả hai chiều” có ba tính chất:

- **Phản xạ:** \(u\) đi tới chính nó bằng đường rỗng.
- **Đối xứng:** nếu \(u\) và \(v\) đi tới nhau được, cách phát biểu đã bao gồm hai chiều.
- **Bắc cầu:** nếu \(u\) đi tới và quay về được với \(v\), còn \(v\) đi tới và quay về được với \(w\), nối các đường cho thấy \(u\) và \(w\) cũng đi tới nhau được.

Do đó, mỗi đỉnh thuộc đúng một lớp tương đương, chính là một SCC.

Không có hai SCC khác nhau cùng chứa một đỉnh. Nếu hai nhóm liên thông mạnh giao nhau, chúng phải gộp thành một SCC lớn hơn.

### 2.3. Đỉnh đơn vẫn là một SCC

Một đỉnh cô lập tạo SCC gồm một đỉnh. Không cần có khuyên để nó được xem là liên thông mạnh với chính nó, vì đường rỗng đã đủ.

Một SCC có một đỉnh không nhất thiết chứa chu trình có cạnh:

- Nếu không có khuyên: không có chu trình đi qua đỉnh đó theo nghĩa dùng ít nhất một cạnh.
- Nếu có khuyên: có chu trình dài \(1\).

Một SCC có ít nhất hai đỉnh luôn chứa chu trình có hướng, vì có đường từ một đỉnh tới đỉnh khác và đường quay lại.

### 2.4. Liên thông yếu khác liên thông mạnh

Nếu bỏ chiều của mọi cạnh rồi xét liên thông, ta được khái niệm liên thông yếu.

Đường có hướng:

~~~text
0 -> 1 -> 2
~~~

có một thành phần liên thông yếu, nhưng ba SCC riêng:

~~~text
{0}, {1}, {2}
~~~

Chạy DFS theo cạnh đi ra rồi gán mọi đỉnh tới được cùng một nhóm chỉ chứng minh khả năng tới theo một chiều. Nó không phải thuật toán SCC.

## 3. Co các SCC tạo một DAG

### 3.1. Đồ thị cô đặc

Sau khi tìm SCC, đặt:

\[
\operatorname{comp}[v]
=
\text{mã SCC chứa }v.
\]

Co mỗi SCC thành một đỉnh. Với cạnh gốc \(u\to v\):

- Nếu `comp[u] == comp[v]`, cạnh nằm trong một SCC.
- Nếu khác nhau, tạo cạnh:
  \[
  \operatorname{comp}[u]\to\operatorname{comp}[v].
  \]

Đồ thị mới gọi là đồ thị cô đặc, hay condensation graph.

Ví dụ:

~~~text
SCC A = {0,1,2}
SCC B = {3,4}
SCC C = {5}
~~~

Nếu có cạnh từ một đỉnh của \(A\) tới một đỉnh của \(B\), và từ \(B\) tới \(C\), đồ thị co có:

~~~text
A -> B -> C
~~~

### 3.2. Vì sao đồ thị co không có chu trình?

Giả sử có một chu trình giữa các SCC khác nhau:

\[
C_0\to C_1\to\cdots\to C_k=C_0.
\]

Bên trong mỗi SCC có thể đi giữa mọi cặp đỉnh. Các cạnh trên vòng cho phép đi từ một SCC sang SCC tiếp theo rồi quay lại SCC ban đầu.

Như vậy, mọi đỉnh trong các nhóm trên chu trình đều đi tới nhau được. Chúng phải thuộc cùng một SCC, trái với giả thiết là các SCC khác nhau.

Do đó, đồ thị cô đặc là một **DAG**, tức đồ thị có hướng không chu trình.

### 3.3. Ý nghĩa trong giải đề

SCC thường là bước đưa một đồ thị có chu trình về cấu trúc không chu trình để:

- Phân tích các vùng có thể qua lại.
- Đếm SCC nguồn hoặc SCC đích.
- Xử lý phụ thuộc giữa các nhóm.
- Quy hoạch động trên DAG sau khi gộp dữ liệu phù hợp.
- Làm nền cho các bài như 2-SAT.

Nhưng phép co chỉ giữ cấu trúc khả năng đi giữa các nhóm. Nó không tự bảo toàn mọi đại lượng như đường đi ngắn nhất hoặc dài nhất có trọng số. Muốn cộng trọng số cả SCC hay bỏ chi phí bên trong, cần chứng minh theo mục tiêu cụ thể của đề.

## 4. Kosaraju: hai lượt duyệt với đồ thị đảo

### 4.1. Đồ thị đảo là gì?

Với đồ thị \(G\), đồ thị đảo \(G^T\) chứa cạnh \(v\to u\) cho mỗi cạnh \(u\to v\) của \(G\).

Khi đọc:

~~~cpp
adj[u].push_back(v);
rev[v].push_back(u);
~~~

`adj` là đồ thị gốc, `rev` là đồ thị đảo.

Đảo chiều toàn bộ cạnh không làm thay đổi các tập SCC. Nếu \(u\leadsto v\) và \(v\leadsto u\) trong \(G\), hai đường đổi chiều cho cùng quan hệ đi tới nhau trong \(G^T\).

Tuy nhiên, chiều cạnh giữa các SCC bị đảo. Chính điều này được dùng trong lượt duyệt thứ hai.

### 4.2. Lượt thứ nhất: ghi thứ tự hoàn tất trên \(G\)

Chạy DFS trên đồ thị gốc, bao phủ mọi đỉnh.

Khi một đỉnh đã xét xong toàn bộ cạnh đi ra và mọi lời gọi con đã hoàn tất, thêm đỉnh đó vào `order`:

~~~text
DFS(u):
    đánh dấu u
    duyệt các đỉnh chưa thăm từ u
    thêm u vào order khi ra khỏi u
~~~

`order` là thứ tự hoàn tất tăng dần. Không thêm đỉnh ngay lúc vừa phát hiện nếu muốn dùng quy tắc này.

### 4.3. Lượt thứ hai: duyệt \(G^T\) theo thứ tự ngược

Duyệt các đỉnh của `order` từ cuối về đầu. Với mỗi đỉnh chưa có mã SCC:

1. Bắt đầu một DFS hoặc một phép duyệt stack trên `rev`.
2. Chỉ đi vào các đỉnh chưa có mã.
3. Gán tất cả đỉnh vừa phủ cùng một mã SCC.
4. Tăng mã cho lần bắt đầu tiếp theo.

Mỗi lần bắt đầu mới thu được đúng một SCC.

Ở lượt hai, chỉ cần phủ các đỉnh thuộc nhóm; không cần giữ thời điểm hoàn tất. Vì vậy, stack đỉnh đơn giản là đủ.

## 5. Vì sao thứ tự hoàn tất của Kosaraju hoạt động?

### 5.1. So sánh thời điểm lớn nhất của hai SCC

Gọi:

\[
F(C)=\max_{v\in C}\operatorname{finish}[v].
\]

Nếu có cạnh giữa hai SCC khác nhau \(C\to D\), thì lượt DFS đầu trên \(G\) cho:

\[
F(C)>F(D).
\]

Có thể xét hai trường hợp:

- Nếu DFS chạm \(C\) trước khi \(D\) được phát hiện, nó có thể đi từ \(C\) tới \(D\). Vì không có đường từ \(D\) quay lại \(C\), phần \(D\) hoàn tất trước khi lời gọi đang bao \(C\) hoàn tất.
- Nếu DFS chạm \(D\) trước, nó không thể đi từ \(D\) tới \(C\), nếu không hai nhóm đã đi tới nhau được. Phần duyệt của \(D\) hoàn tất trước khi \(C\) được phát hiện về sau.

Trong cả hai trường hợp, thời điểm hoàn tất lớn nhất của \(C\) đứng sau \(D\).

Điều này nói về cực đại của **cả SCC**, không khẳng định mọi cạnh giữa hai đỉnh đều cho một quan hệ thời điểm đơn giản giống nhau trong mọi trường hợp.

### 5.2. Lượt hai chọn một SCC nguồn của phần còn lại trong \(G\)

Lấy đỉnh chưa gán có thời điểm hoàn tất lớn nhất. SCC chứa nó không có cạnh đi vào từ một SCC chưa xử lý khác trong \(G\); nếu có \(X\to C\), bất đẳng thức trên buộc \(F(X)>F(C)\), trái với cách chọn.

Khi đảo đồ thị, SCC đó không có cạnh đi ra tới một SCC chưa xử lý khác.

Vì thế, duyệt trên \(G^T\):

- Đi được tới mọi đỉnh trong chính SCC đó.
- Không thoát sang một SCC chưa gán khác.
- Các nhóm đã gán bị chặn bởi điều kiện kiểm tra mã.

Lượt duyệt thu được đúng một SCC. Loại nhóm này khỏi phần chưa gán rồi lặp lại, ta tìm được toàn bộ phân hoạch.

### 5.3. Không hoán đổi tùy ý các bước

Hai cách đối xứng đều có thể đúng nếu được dùng nhất quán:

- Hoàn tất trên \(G\), rồi duyệt \(G^T\) theo thứ tự giảm hoàn tất.
- Hoàn tất trên \(G^T\), rồi duyệt \(G\) theo thứ tự giảm hoàn tất.

Không lấy thứ tự của cách này ghép với lượt hai của cách kia. Đặc biệt, hoàn tất trên \(G\) rồi tiếp tục duyệt \(G\) theo cùng quy tắc giảm hoàn tất không phải Kosaraju đúng.

## 6. Kosaraju không đệ quy: chương trình C++17 hoàn chỉnh

### 6.1. Vì sao lượt đầu cần stack frame?

Một stack chỉ chứa đỉnh, đánh dấu khi push, có thể phủ đúng tập đỉnh tới được. Nhưng nếu push toàn bộ hàng xóm rồi pop đỉnh cha ngay, ta không có thời điểm “mọi con đã hoàn tất” như DFS đệ quy.

Kosaraju cần đúng thứ tự hoàn tất. Mỗi frame lưu:

~~~cpp
struct Frame {
    int u;
    size_t next;
};
~~~

`next` là cạnh tiếp theo sẽ xét tại `u`. Chỉ một đỉnh con được đưa lên nhánh tại một thời điểm. Khi `next` đã tới cuối danh sách kề, mới thêm `u` vào `order` rồi pop frame.

Cách này không phụ thuộc vào độ sâu ngăn xếp lời gọi. Một đường dài có thể làm stack tường minh có \(O(n)\) phần tử, nhưng không tạo \(n\) lời gọi hàm lồng nhau.

### 6.2. Đầu vào và đầu ra

Đầu vào:

~~~text
n m
u1 v1
...
um vm
~~~

Quy ước:

- Đồ thị có hướng.
- \(1\le n\le200\,000\).
- \(0\le m\le300\,000\).
- Đỉnh từ \(0\) đến \(n-1\).
- Có thể có khuyên và cạnh song song.
- Đầu vào hợp lệ.

Đầu ra:

- Dòng đầu là số SCC.
- Dòng sau là `comp[0], comp[1], ..., comp[n-1]`.
- Mã SCC từ \(0\) đến số SCC trừ \(1\).

~~~cpp
#include <iostream>
#include <vector>
using namespace std;

struct Frame {
    int u;
    size_t next;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<int>> adj(n), rev(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        rev[v].push_back(u);
    }

    // Lượt 1: DFS đúng thời điểm hoàn tất trên đồ thị gốc.
    vector<char> seen(n, false);
    vector<int> order;
    order.reserve(n);

    vector<Frame> call;
    call.reserve(n);

    for (int start = 0; start < n; ++start) {
        if (seen[start]) {
            continue;
        }

        seen[start] = true;
        call.push_back({start, 0});

        while (!call.empty()) {
            int u = call.back().u;

            if (call.back().next == adj[u].size()) {
                order.push_back(u);
                call.pop_back();
                continue;
            }

            int v = adj[u][call.back().next];
            ++call.back().next;

            if (!seen[v]) {
                seen[v] = true;
                call.push_back({v, 0});
            }
        }
    }

    // Lượt 2: phủ các nhóm trên đồ thị đảo.
    vector<int> comp(n, -1);
    vector<int> st;
    st.reserve(n);
    int count = 0;

    for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
        int start = order[i];
        if (comp[start] != -1) {
            continue;
        }

        comp[start] = count;
        st.push_back(start);

        while (!st.empty()) {
            int u = st.back();
            st.pop_back();

            for (int v : rev[u]) {
                if (comp[v] == -1) {
                    comp[v] = count;
                    st.push_back(v);
                }
            }
        }

        ++count;
    }

    cout << count << '\n';
    for (int v = 0; v < n; ++v) {
        if (v != 0) {
            cout << ' ';
        }
        cout << comp[v];
    }
    cout << '\n';
    return 0;
}
~~~

Các điểm cần giữ nguyên khi chuyển ý tưởng sang mã:

- `seen` được đánh dấu trước push ở lượt đầu.
- `comp` được gán trước push ở lượt hai, tránh thêm một đỉnh nhiều lần.
- Lượt hai duyệt `rev`, không phải `adj`.
- Thứ tự lượt hai là đảo của thứ tự ra, không phải đảo của thứ tự vào.
- Vòng ngoài lượt đầu bao phủ cả các đỉnh không tới được từ \(0\).
- Khi tăng con trỏ cạnh rồi push, mã không giữ một tham chiếu vào vector `call` qua thao tác có thể cấp phát lại.

### 6.3. Ví dụ có bốn SCC

~~~text
8 11
0 1
1 2
2 0
2 3
3 4
4 3
4 5
5 5
6 7
7 6
7 5
~~~

Các SCC:

~~~text
{0,1,2}
{3,4}
{5}
{6,7}
~~~

Đầu ra của chương trình theo thứ tự đọc cạnh:

~~~text
4
1 1 1 2 2 3 0 0
~~~

Mã \(0\) được gán cho \(\{6,7\}\), không phải cho nhóm chứa đỉnh \(0\). Mã là nhãn thuật toán, không phải đỉnh nhỏ nhất trong nhóm.

Một lời giải khác có thể in mã khác nhưng vẫn đúng nếu nó biểu diễn cùng phân hoạch và đề cho phép cách đánh số bất kỳ.

### 6.4. Tập hợp các đỉnh theo mã

Nếu cần danh sách thành viên:

~~~cpp
vector<vector<int>> groups(count);
for (int v = 0; v < n; ++v) {
    groups[comp[v]].push_back(v);
}
~~~

Không cần dùng map theo mã vì mã đã liên tiếp từ \(0\) đến `count - 1`.

Nếu đề yêu cầu các đỉnh trong mỗi nhóm theo thứ tự tăng hoặc nhóm được sắp theo quy tắc riêng, xử lý thêm ở bước đầu ra. Phần sắp xếp có thể thêm chi phí ngoài \(O(n+m)\); đừng gộp nó vào cận tuyến tính mà không tính.

## 7. Tarjan: một lượt DFS và các SCC chưa được đóng

### 7.1. Các mảng chính

Tarjan dùng:

| Dữ liệu | Ý nghĩa |
|---|---|
| `disc[u]` | Thứ tự phát hiện của `u`; \(-1\) nếu chưa phát hiện |
| `low[u]` | Giá trị low-link phục vụ tìm gốc SCC |
| `onStack[u]` | `u` còn trên stack các đỉnh chưa được phân vào SCC |
| `comp[u]` | Mã SCC; \(-1\) khi chưa được gán |
| `sccStack` | Stack các đỉnh đã phát hiện nhưng SCC chưa được đóng |

Khi vào `u`:

~~~cpp
disc[u] = low[u] = timer++;
sccStack.push_back(u);
onStack[u] = true;
~~~

Các chỉ số phát hiện là số thứ tự, không phải khoảng cách đường đi.

### 7.2. Quy tắc cập nhật low-link

Với cạnh có hướng `u -> v`:

**Nếu `v` chưa được phát hiện:**

1. DFS vào `v`.
2. Sau khi `v` hoàn tất, cập nhật:
   \[
   \operatorname{low}[u]
   =
   \min(\operatorname{low}[u],\operatorname{low}[v]).
   \]

**Nếu `v` đã được phát hiện và còn trên `sccStack`:**

\[
\operatorname{low}[u]
=
\min(\operatorname{low}[u],\operatorname{disc}[v]).
\]

**Nếu `v` đã thuộc một SCC đóng:**

Không dùng cạnh đó để hạ `low[u]`.

Cách nhớ trực tiếp:

~~~text
Cạnh cây: sau khi con hoàn tất, nhận low của con.
Cạnh tới đỉnh còn chờ phân nhóm: nhận disc của đỉnh đó.
Cạnh tới SCC đã đóng: bỏ qua trong cập nhật low.
~~~

Trong biến thể chuẩn đang trình bày, không thay `disc[v]` ở trường hợp thứ hai bằng `low[v]` một cách tùy ý. Mỗi công thức đi cùng định nghĩa và chứng minh của biến thể đó.

### 7.3. Khi nào đóng một SCC?

Sau khi xét hết cạnh đi ra của `u`, nếu:

\[
\operatorname{low}[u]=\operatorname{disc}[u],
\]

`u` là gốc của một SCC đang chờ.

Pop khỏi `sccStack` cho tới và bao gồm `u`. Mọi đỉnh vừa pop thuộc cùng SCC; đặt `onStack` của chúng bằng `false` và gán mã.

Đỉnh DFS đã hoàn tất chưa chắc được pop khỏi `sccStack` ngay. Nếu nó còn liên kết với một nhóm đang mở phía trước, nó phải chờ tới gốc SCC tương ứng.

## 8. Hai stack của Tarjan không có cùng ý nghĩa

### 8.1. Stack lời gọi hoặc stack frame

Stack này chứa đúng nhánh DFS đang hoạt động. Khi một lời gọi hoàn tất, đỉnh bị lấy khỏi stack lời gọi.

### 8.2. Stack SCC

Stack này chứa các đỉnh đã phát hiện nhưng chưa được phân vào một SCC đóng. Nó có thể giữ cả đỉnh mà lời gọi DFS đã kết thúc.

Do đó:

\[
\text{đang trên nhánh DFS}
\quad\not\equiv\quad
\text{còn trên stack SCC}.
\]

Đây là khác biệt quan trọng giữa Tarjan SCC với kiểm tra chu trình bằng ba màu thông thường.

### 8.3. Phản ví dụ nếu dùng sai cờ đang hoạt động

Các cạnh:

~~~text
0 -> 1
1 -> 0
0 -> 2
2 -> 1
~~~

Giả sử DFS từ \(0\) đi vào \(1\) trước:

- \(1\) thấy cạnh về \(0\), nên `low[1]` hạ xuống `disc[0]`.
- Lời gọi của \(1\) kết thúc nhưng \(1\) chưa được lấy khỏi `sccStack`.
- Sau đó DFS từ \(0\) đi vào \(2\).
- \(2\) thấy cạnh tới \(1\), là đỉnh còn chờ phân nhóm.
- Phải dùng cạnh này để hạ `low[2]`.

Cả ba đỉnh cùng một SCC:

\[
0\leadsto2\leadsto1\leadsto0.
\]

Nếu chỉ hỏi “\(1\) còn trên nhánh lời gọi không”, câu trả lời là không, rồi bỏ qua cạnh `2 -> 1`. Thuật toán có thể tách sai \(2\).

Vì vậy, `onStack` của Tarjan phải gắn với `sccStack` và chỉ bị xóa lúc pop một SCC, không bị xóa ngay khi frame DFS của đỉnh kết thúc.

## 9. Tarjan không đệ quy: một hàm thay thế cho hai lượt Kosaraju

### 9.1. Mô phỏng thời điểm trở về từ con

Khác với lượt hai của Kosaraju, Tarjan cần cập nhật sau khi con đã hoàn tất. Stack chỉ chứa các đỉnh chờ không đủ.

Dùng:

- `call`: stack frame để mô phỏng lời gọi.
- `sccStack`: stack các đỉnh chưa đóng SCC.

Khi frame `u` hết cạnh:

1. Loại frame `u` khỏi `call`.
2. Nếu `low[u] == disc[u]`, đóng SCC ở `u`.
3. Nếu còn frame cha trên `call`, cập nhật `low[cha]` bằng `low[u]`.

Nếu SCC của con vừa đóng, `low[u] == disc[u]` lớn hơn chỉ số phát hiện của cha, nên phép min đó không làm cha nhận một giá trị sai từ SCC đã tách. Nếu con chưa đóng, nó truyền liên kết còn mở về cha.

### 9.2. Hàm C++17

Hàm nhận danh sách kề có hướng, gán `comp` và trả số SCC:

~~~cpp
#include <algorithm>
#include <vector>
using namespace std;

int tarjan_scc(const vector<vector<int>>& adj, vector<int>& comp) {
    int n = static_cast<int>(adj.size());

    struct TarjanFrame {
        int u;
        size_t next;
    };

    vector<int> disc(n, -1), low(n, -1);
    vector<char> onStack(n, false);
    vector<int> sccStack;
    vector<TarjanFrame> call;
    sccStack.reserve(n);
    call.reserve(n);
    comp.assign(n, -1);

    int timer = 0;
    int count = 0;

    for (int start = 0; start < n; ++start) {
        if (disc[start] != -1) {
            continue;
        }

        disc[start] = low[start] = timer++;
        onStack[start] = true;
        sccStack.push_back(start);
        call.push_back({start, 0});

        while (!call.empty()) {
            int u = call.back().u;

            if (call.back().next < adj[u].size()) {
                int v = adj[u][call.back().next];
                ++call.back().next;

                if (disc[v] == -1) {
                    disc[v] = low[v] = timer++;
                    onStack[v] = true;
                    sccStack.push_back(v);
                    call.push_back({v, 0});
                } else if (onStack[v]) {
                    low[u] = min(low[u], disc[v]);
                }

                continue;
            }

            // Tất cả con của u đã hoàn tất.
            call.pop_back();

            if (low[u] == disc[u]) {
                while (true) {
                    int v = sccStack.back();
                    sccStack.pop_back();
                    onStack[v] = false;
                    comp[v] = count;
                    if (v == u) {
                        break;
                    }
                }
                ++count;
            }

            if (!call.empty()) {
                int p = call.back().u;
                low[p] = min(low[p], low[u]);
            }
        }
    }

    return count;
}
~~~

Cách dùng trong một chương trình đã đọc `adj`:

~~~cpp
vector<int> comp;
int count = tarjan_scc(adj, comp);
~~~

Hàm không cần đồ thị đảo. Nó vẫn cần hai stack có vai trò khác nhau và các mảng tuyến tính theo \(n\).

Mã SCC của Tarjan có thể khác mã từ Kosaraju. Đừng so trực tiếp hai vector số mã để quyết định một cài đặt sai; phải so quan hệ cùng nhóm.

## 10. Hiểu bất biến của Tarjan để cập nhật đúng

### 10.1. Stack SCC giữ phần chưa phân định xong

Mọi đỉnh trên `sccStack` đã được phát hiện, nhưng thuật toán chưa kết luận SCC nào của chúng đã hoàn chỉnh.

Stack có thứ tự phát hiện. Khi một SCC được đóng, các đỉnh của nó nằm liên tiếp ở một đoạn đỉnh stack; thuật toán lấy đoạn đó cho tới gốc SCC.

`onStack` không có nghĩa “đỉnh này đã từng được thăm”. Nó có nghĩa cụ thể hơn: đỉnh chưa được lấy ra để gán vào một SCC đóng.

Một đỉnh đã có `comp[v] != -1` không được dùng để hạ low-link của nhóm đang mở chỉ vì có một cạnh đi tới nó.

### 10.2. Low-link là chứng cứ liên kết tới phần đang mở

Trong cách viết đang dùng:

- `disc[u]` là chỉ số cố định khi phát hiện `u`.
- `low[u]` được khởi tạo bằng `disc[u]`.
- Đỉnh con chưa hoàn tất chưa được coi như có kết quả low-link cuối cùng.
- Sau khi con hoàn tất, thông tin `low[con]` mới được truyền lên.
- Cạnh tới một đỉnh còn trên stack SCC cung cấp chỉ số phát hiện `disc[v]`.

Có thể hiểu low-link là giá trị nhỏ nhất mà quá trình duyệt cây con hiện tại chứng minh còn liên hệ được tới phần phát hiện sớm đang chờ phân nhóm, theo đúng các quy tắc trên.

Không thay định nghĩa đó bằng “đỉnh nhỏ nhất có thể tới được trong toàn đồ thị”. Nếu một cạnh đi tới SCC đã đóng, đỉnh ở SCC đó có thể có chỉ số rất nhỏ nhưng không còn tham gia nhóm đang mở.

### 10.3. Vì sao điều kiện bằng nhau xác định gốc SCC?

Nếu `low[u] < disc[u]`, phần đang mở của `u` còn liên hệ với một đỉnh được phát hiện trước `u`. Vì vậy, chưa đóng nhóm tại `u`; các đỉnh của nó tiếp tục ở stack để chờ gốc thích hợp.

Nếu `low[u] == disc[u]` sau khi xét hết cạnh:

- Không còn nhánh con chưa xử lý.
- Không có chứng cứ liên kết của nhóm đang mở xuống một chỉ số trước `u` mà thuật toán phải chờ.
- Đoạn stack từ `u` tới đỉnh stack là một SCC hoàn chỉnh.

Các đỉnh trong đoạn được gán mã cùng lúc. Bất biến về stack và cách truyền low-link bảo đảm chúng đi tới nhau được; các SCC đã đóng trước đó không bị kéo trở lại nhóm.

Khi chuyển thuật toán sang dạng lặp, phải giữ nguyên hai thời điểm quan trọng:

1. Truyền low-link của con lên cha sau khi con hoàn tất.
2. Kiểm tra gốc SCC sau khi mọi cạnh của đỉnh đã xét xong.

Thay đổi thời điểm này làm hỏng lập luận dù công thức `min` trông vẫn giống nhau.

### 10.4. Cạnh tới SCC đã đóng: một phản ví dụ ngắn

Xét:

~~~text
0 -> 1
1 -> 0
2 -> 0
~~~

Duyệt gốc theo thứ tự \(0,1,2\):

- \(\{0,1\}\) được phát hiện và đóng trước.
- Sau đó bắt đầu tại \(2\).
- Cạnh `2 -> 0` đi tới SCC đã đóng.

Đỉnh \(2\) không thể cùng nhóm với \(0,1\) vì không có đường từ nhóm đó về \(2\). Phải bỏ cạnh này trong cập nhật low-link.

Nếu lấy `disc[0]` không điều kiện, `low[2]` có thể nhỏ hơn `disc[2]`. Đỉnh \(2\) không được đóng đúng lúc, làm sai phân hoạch hoặc để sót đỉnh chưa gán.

## 11. Chọn Kosaraju hay Tarjan

| Tiêu chí | Kosaraju | Tarjan |
|---|---|---|
| Các lượt duyệt chính | Hai | Một |
| Đồ thị cần lưu | Gốc và đảo | Gốc |
| Dữ liệu cốt lõi | Thứ tự hoàn tất, mã SCC | Chỉ số phát hiện, low-link, stack SCC |
| Lượt phủ nhóm | Stack đỉnh đơn giản | Pop một đoạn stack khi đóng SCC |
| Điểm cần cẩn thận | Thứ tự ra và chiều đồ thị lượt hai | Cờ `onStack` và thời điểm truyền low-link |
| Thời gian với danh sách kề | \(O(n+m)\) | \(O(n+m)\) |
| Tổng bộ nhớ theo bậc | \(O(n+m)\) | \(O(n+m)\) |

### 11.1. Khi Kosaraju dễ triển khai hơn

Kosaraju thuận tiện nếu:

- Muốn tách hai nhiệm vụ: lấy thứ tự, rồi phủ các nhóm.
- Bộ nhớ đủ cho cả đồ thị gốc và đảo.
- Đã có đồ thị đảo cho phần khác của đề.
- Muốn chứng minh dựa vào DAG cô đặc.

Lượt đầu cần mô phỏng DFS đúng thời điểm hoàn tất. Lượt hai không cần điều đó, nên mã thường dễ tách và kiểm tra.

### 11.2. Khi Tarjan phù hợp hơn

Tarjan thuận tiện nếu:

- Muốn xử lý trên đồ thị gốc, không lưu toàn bộ cạnh đảo.
- Cần nhận từng SCC ngay khi nhóm đóng.
- Đã hiểu và có thể kiểm tra các quy tắc low-link.
- Có cài đặt frame xử lý rõ sự kiện trở về từ con.

Một lượt duyệt không có nghĩa mọi cách triển khai Tarjan đều dùng ít bộ nhớ hơn mọi cách viết Kosaraju. Tarjan có thêm các mảng và stack; Kosaraju lưu thêm cạnh đảo. Phải tính số byte thực tế khi giới hạn chặt.

### 11.3. So sánh theo điều kiện của đề

Nếu \(n,m\) đều lớn, cả hai cần danh sách kề hoặc một biểu diễn thưa tương đương. Ma trận \(n\times n\) thường không phù hợp.

Nếu đề yêu cầu sắp thành viên và sắp các nhóm trước khi in, phần đó có thể chiếm thời gian ngoài phép tìm SCC. Không kết luận toàn bộ chương trình tuyến tính chỉ vì thuật toán SCC tuyến tính.

Không có yêu cầu phải cài cả hai trong lời giải nộp. Một thuật toán đúng, phù hợp giới hạn và được kiểm chứng đủ là đủ.

## 12. Xây và sử dụng DAG cô đặc

### 12.1. Tạo cạnh giữa các mã SCC

Sau khi có `comp` và số nhóm `count`:

~~~cpp
vector<vector<int>> dag(count);
vector<int> indegree(count, 0);

for (int u = 0; u < n; ++u) {
    for (int v : adj[u]) {
        int a = comp[u];
        int b = comp[v];

        if (a != b) {
            dag[a].push_back(b);
            ++indegree[b];
        }
    }
}
~~~

Đoạn này giữ cạnh song song giữa các nhóm. Nếu dùng Kahn, mỗi bản ghi tăng bán bậc vào một lần và được giảm đúng một lần khi quét, nên cạnh lặp không làm sai thứ tự topo.

Nếu bài chỉ hỏi nhóm nào có cạnh vào, một cờ `hasIncoming[b] = true` là đủ. Không cần đếm số cặp SCC khác nhau chỉ để biết bằng \(0\) hay khác \(0\).

### 12.2. Khi nào cần loại cạnh trùng?

Nhiều cạnh gốc có thể cho cùng cặp \((a,b)\). Việc giữ hay loại phụ thuộc đại lượng cần tính:

- Duyệt khả năng tới: cạnh trùng thường chỉ làm thêm công việc.
- Kiểm tra có cạnh vào hoặc ra: dùng cờ là đủ.
- Đếm số cặp SCC có quan hệ cạnh trực tiếp: cần loại trùng.
- Đếm số cạnh gốc nối các nhóm: phải giữ hoặc đếm từng cạnh.
- Đếm số cách đi: cần xác định đề có xem hai cạnh song song là hai lựa chọn khác nhau hay không.

Một cách loại trùng:

~~~cpp
for (int a = 0; a < count; ++a) {
    sort(dag[a].begin(), dag[a].end());
    dag[a].erase(unique(dag[a].begin(), dag[a].end()), dag[a].end());
}
~~~

Cần `#include <algorithm>`. Nếu đã tính `indegree` trước khi loại trùng, hãy tính lại từ DAG sau khi loại trùng. Không tăng bậc vào theo cạnh lặp rồi giảm chỉ một lần theo danh sách đã rút gọn.

Sắp xếp thêm chi phí; tổng cận có thể lên \(O(m\log m)\), tùy cách tổ chức.

### 12.3. Đếm SCC nguồn và SCC đích

Một SCC nguồn không có cạnh vào từ SCC khác. Một SCC đích không có cạnh ra tới SCC khác.

~~~cpp
vector<char> has_in(count, false);
vector<char> has_out(count, false);

for (int u = 0; u < n; ++u) {
    for (int v : adj[u]) {
        if (comp[u] != comp[v]) {
            has_out[comp[u]] = true;
            has_in[comp[v]] = true;
        }
    }
}
~~~

Cạnh nội nhóm không được tính là cạnh vào hoặc ra giữa SCC. Khuyên nằm trong nhóm nên không làm một SCC đơn mất tính nguồn hay đích.

Nếu chỉ có một SCC, nó đồng thời là nguồn và đích của DAG cô đặc. Nhưng đề có thể yêu cầu một đại lượng đặc biệt, chẳng hạn số cạnh cần thêm để liên thông mạnh; không áp một công thức mà bỏ trường hợp toàn đồ thị đã mạnh.

### 12.4. Thứ tự mã có ý nghĩa gì?

Với **đúng cài đặt Kosaraju ở mục 6** — lượt đầu trên \(G\), lượt hai trên \(G^T\) theo giảm thời điểm hoàn tất — các SCC được lấy theo một thứ tự topo của đồ thị cô đặc. Vì vậy, với cạnh giữa hai nhóm khác nhau:

\[
\operatorname{comp}[u]<\operatorname{comp}[v].
\]

Với **Tarjan chuẩn cấp mã khi pop SCC như mục 9**, các nhóm được đóng theo thứ tự topo đảo. Khi có cạnh giữa hai nhóm khác nhau:

\[
\operatorname{comp}[u]>\operatorname{comp}[v].
\]

Hai tính chất này phụ thuộc cách cấp mã cụ thể. Nếu đổi hai đồ thị trong Kosaraju, đảo mã sau khi tìm, hoặc sắp lại nhóm để in, chiều bất đẳng thức có thể thay đổi.

Do đó:

- Có thể dùng thứ tự mã nếu đã chứng minh cho cài đặt mình dùng.
- Nếu muốn phần sau độc lập với cách cấp mã, xây DAG và tính topo bằng Kahn.
- Không sao chép một điều kiện so mã từ một thuật toán sang thuật toán khác mà không kiểm tra chiều.

Điều này đặc biệt quan trọng trong các ứng dụng như 2-SAT, nơi công thức chọn giá trị có thể phụ thuộc thứ tự SCC.

### 12.5. Co SCC không tự giải mọi bài trọng số

Giả sử các đỉnh trong một SCC có trọng số thưởng. Muốn cộng cả nhóm vào một trọng số duy nhất, phải xác định có thể thu hết phần thưởng theo quy tắc đi của đề hay không.

Nếu chỉ được đi trên một đường đơn hoặc có giới hạn số lần đi qua cạnh, việc “mọi đỉnh đi tới nhau được” không tự bảo đảm một hành trình có tính chất yêu cầu.

Tương tự, tìm khoảng cách nhỏ nhất giữa hai đỉnh không thể chỉ bỏ toàn bộ chi phí bên trong SCC rồi coi mọi điểm trong nhóm là ở cùng vị trí miễn phí.

SCC bảo toàn quan hệ khả năng đi giữa các nhóm; các đại lượng khác cần một lập luận bổ sung.

## 13. Các lỗi thường gặp và phản ví dụ

### 13.1. Coi mọi đỉnh tới được từ một nguồn là một SCC

Đường:

~~~text
0 -> 1 -> 2
~~~

cho phép nguồn \(0\) tới cả ba đỉnh, nhưng không có đường quay lại. Ba SCC là \(\{0\},\{1\},\{2\}\).

Một lần BFS hoặc DFS từ nguồn chỉ xác định khả năng tới theo một chiều, chưa xác định quan hệ hai chiều.

### 13.2. Dùng thứ tự vào thay cho thứ tự ra của Kosaraju

Kosaraju cần thêm đỉnh khi nó hoàn tất, không phải khi nó vừa được phát hiện.

Nếu dùng stack đỉnh đơn giản rồi ghi thứ tự pop và coi đó là hậu thứ tự, thứ tự đó thường không thỏa chứng minh ở mục 5. Stack frame giúp giữ rõ thời điểm xét hết cạnh của một đỉnh.

### 13.3. Không đảo thứ tự hoàn tất

Nếu `order` được ghi lúc ra, nó có thứ tự hoàn tất tăng dần. Lượt hai phải đi từ cuối về đầu.

Ví dụ hai đỉnh có cạnh `0 -> 1`. Lượt đầu có thể ghi `order = [1,0]`. Nếu duyệt đồ thị đảo theo thứ tự \([1,0]\), bắt đầu ở \(1\) sẽ tới \(0\) và gộp sai hai nhóm.

Duyệt đúng theo \([0,1]\) thì hai SCC được tách.

### 13.4. Lượt hai vẫn dùng đồ thị gốc

Cũng với `0 -> 1`, nếu bắt đầu lượt hai từ \(0\) trên đồ thị gốc, nó phủ cả \(1\) và gộp sai. Sau lượt đầu trên \(G\), lượt hai phải trên \(G^T\).

Hai lựa chọn đối xứng của Kosaraju đều được, nhưng mỗi lựa chọn phải đổi đồ thị giữa hai lượt.

### 13.5. Quên làm mới dấu thăm cho lượt hai

Có thể dùng một mảng mới `comp` khởi tạo \(-1\) như chương trình mẫu. Nếu tái sử dụng `visited`, phải đặt lại nó trước lượt hai.

Nếu giữ nguyên dấu thăm từ lượt đầu, mọi đỉnh đều bị coi như đã xử lý và không có SCC nào được tạo.

### 13.6. Chỉ bắt đầu từ đỉnh \(0\)

Đồ thị có thể có nhiều thành phần liên thông yếu. Các SCC ở thành phần không tới được từ \(0\) vẫn là một phần đáp án.

Kosaraju phải bao phủ mọi đỉnh trong lượt đầu. Tarjan cũng có vòng ngoài cho các đỉnh chưa được phát hiện.

### 13.7. Dùng mọi đỉnh đã thăm để hạ low-link Tarjan

Cạnh tới một SCC đã đóng không được dùng trong phép hạ low-link theo quy tắc `disc[v]`.

Phải kiểm tra `onStack[v]`, không chỉ `disc[v] != -1`. Phản ví dụ `2 -> 0` sau khi SCC \(\{0,1\}\) đã đóng ở mục 10 thể hiện lỗi này.

### 13.8. Xóa `onStack` khi lời gọi kết thúc

Đỉnh đã hết cạnh vẫn có thể đang chờ gốc SCC phía trên. Chỉ xóa `onStack` khi thực sự pop đỉnh khỏi `sccStack` và gán mã.

Nếu xóa theo stack frame, phản ví dụ ở mục 8 có thể bị tách sai thành nhiều nhóm.

### 13.9. Quên truyền low-link khi trở về từ con

Trong Tarjan lặp, chỉ cập nhật các cạnh tới đỉnh đã thấy mà quên:

~~~cpp
low[parent] = min(low[parent], low[child]);
~~~

khi con hoàn tất sẽ làm mất thông tin liên kết đi qua cây con. Chu trình dài có thể bị tách.

Cũng không truyền `low[child]` quá sớm khi child vừa được push. Lúc đó chưa xét hết các nhánh của child.

### 13.10. Gán mã SCC cho cả nhánh DFS hiện tại

Một nhánh DFS có thể đi qua nhiều SCC theo một chiều:

~~~text
SCC A -> SCC B -> SCC C
~~~

Không phải mọi đỉnh cùng xuất hiện trên stack lời gọi đều cùng SCC. Tarjan chỉ pop đoạn của `sccStack` tới gốc thỏa điều kiện; Kosaraju chỉ gán nhóm trong lượt hai có thứ tự phù hợp.

### 13.11. Lỗi vòng lặp ngược với kiểu không dấu

Không viết:

~~~cpp
for (size_t i = order.size() - 1; i >= 0; --i) {
    // ...
}
~~~

Với kiểu không dấu, `i >= 0` luôn đúng và giảm dưới \(0\) tạo chỉ số rất lớn.

Với giới hạn \(n\) vừa `int`, cách chương trình mẫu dùng là:

~~~cpp
for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
    // ...
}
~~~

Hoặc dùng reverse iterator. Phải bảo đảm kiểu chỉ số phù hợp cận dữ liệu.

### 13.12. So hai cài đặt bằng mã số nguyên gốc

Kosaraju và Tarjan có thể cho các mã đảo chiều nhau hoặc đổi tên theo thứ tự gốc. So từng `compA[v] == compB[v]` không phản ánh phân hoạch.

Phải chuẩn hóa mã hoặc so điều kiện hai đỉnh cùng nhóm.

## 14. Phân tích thời gian, bộ nhớ và giới hạn triển khai

### 14.1. Kosaraju

Các chi phí:

- Tạo danh sách kề gốc và đảo: \(O(n+m)\).
- Lượt DFS thứ nhất: mỗi đỉnh phát hiện một lần, mỗi cạnh gốc xét một lần.
- Lượt phủ thứ hai: mỗi đỉnh gán mã một lần, mỗi cạnh đảo xét một lần.
- Ghi và đọc thứ tự hoàn tất: \(O(n)\).

Tổng:

\[
T=O(n+m),\qquad M=O(n+m).
\]

Đồ thị gốc lưu \(m\) đầu mút, đồ thị đảo lưu thêm \(m\) đầu mút. Ngoài ra có các vector con, `seen`, `order`, `comp` và các stack.

### 14.2. Tarjan

- Mỗi đỉnh vào frame một lần và ra một lần.
- Con trỏ cạnh trong frame chỉ tăng, nên mỗi cạnh xét một lần.
- Mỗi đỉnh được push vào `sccStack` một lần và pop một lần.
- Mỗi phép cập nhật low-link mất thời gian hằng số.

Tổng cũng là:

\[
T=O(n+m),\qquad M=O(n+m).
\]

Ngoài danh sách kề, các mảng và hai stack cần \(O(n)\).

Vòng pop đóng SCC nằm trong vòng DFS nhưng không tạo \(O(n^2)\): mỗi đỉnh chỉ bị pop một lần trên toàn bộ quá trình.

### 14.3. Depth DFS có thể bằng \(n\)

Đồ thị đường dài làm stack frame có tới \(n\) phần tử. Phiên bản lặp không loại bỏ nhu cầu nhớ các lời gọi đang chờ; nó chuyển việc lưu sang cấu trúc tường minh.

Nếu dùng đệ quy, giới hạn an toàn của độ sâu không chỉ phụ thuộc \(n\), mà còn môi trường, kích thước frame và giới hạn ngăn xếp. Không có một ngưỡng số đỉnh cố định đúng cho mọi máy.

Với cận lớn và khả năng có đường dài, phiên bản lặp giúp chủ động tránh chuỗi lời gọi sâu.

### 14.4. Ước lượng số byte

Giả sử `sizeof(int) == 4`, \(n=200\,000\), \(m=300\,000\):

- Một mảng `int` dài \(n\): khoảng \(0{,}8\) MB dữ liệu thô.
- Danh sách đầu mút của một chiều đồ thị: khoảng \(1{,}2\) MB dữ liệu thô.
- Hai chiều cho Kosaraju: khoảng \(2{,}4\) MB đầu mút.

Đây chưa phải tổng sử dụng:

- `vector<vector<int>>` có đối tượng vector cho mỗi đỉnh.
- Mỗi vector con có thể có `capacity` lớn hơn `size`.
- Stack frame có padding và trường `size_t` tùy môi trường.
- `reserve(n)` dự trữ dung lượng ngay cả khi stack hoạt động nông.
- Các bộ cấp phát có chi phí quản lý riêng.
- Nếu giữ danh sách cạnh gốc ngoài `adj`, nó là một bản lưu thêm.

Tarjan có ít bản sao cạnh hơn, nhưng có thêm các mảng. Tính theo cấu trúc thực tế nếu giới hạn bộ nhớ chặt.

### 14.5. Tránh quét lại và sao chép

Nếu mỗi lần quay về một đỉnh lại quét danh sách kề từ đầu để tìm đứa con tiếp theo, thời gian có thể tăng mạnh. Lưu `next` trong frame để mỗi bản ghi được xét đúng một lần.

Khi truyền đồ thị vào hàm, dùng tham chiếu hằng nếu không sửa:

~~~cpp
const vector<vector<int>>& adj
~~~

Truyền theo giá trị có thể sao chép \(O(n+m)\) dữ liệu và làm vượt giới hạn bộ nhớ dù phép DFS tự nó tuyến tính.

Nếu cần giảm overhead của nhiều vector, có thể dùng CSR hoặc mảng liên kết cạnh. Thay cấu trúc dữ liệu không thay đổi chứng minh SCC; chỉ cần bảo đảm duyệt đúng các cung và giữ trạng thái tiếp tục của frame.

## 15. Bộ kiểm thử có chủ đích

### 15.1. Một đỉnh và không cạnh

~~~text
1 0
~~~

Có một SCC \(\{0\}\). Nếu thêm khuyên `0 -> 0`, số SCC vẫn bằng một.

Ca này kiểm tra điều kiện hoàn tất ngay khi danh sách kề rỗng và việc xử lý SCC đơn.

### 15.2. Không có cạnh trên nhiều đỉnh

~~~text
4 0
~~~

Có bốn SCC đơn. Đây là ca phát hiện khởi tạo sai, thiếu vòng ngoài hoặc gán tất cả đỉnh vào một nhóm mặc định.

### 15.3. Đường một chiều

~~~text
4 3
0 1
1 2
2 3
~~~

Có bốn SCC đơn. Cả bốn đỉnh ở cùng một thành phần liên thông yếu, nhưng không cặp đỉnh khác nhau nào đi về nhau được.

### 15.4. Chu trình bao toàn đồ thị

~~~text
4 4
0 1
1 2
2 3
3 0
~~~

Có đúng một SCC chứa cả bốn đỉnh. Ca này kiểm tra low-link có truyền qua nhiều mức và lượt hai Kosaraju có phủ hết nhóm hay không.

### 15.5. Hai SCC nối một chiều

~~~text
5 6
0 1
1 0
1 2
2 3
3 2
3 4
~~~

Phân hoạch:

~~~text
{0,1}
{2,3}
{4}
~~~

Đồ thị cô đặc là một đường giữa ba nhóm. Không gộp các nhóm chỉ vì có cạnh nối theo một chiều.

### 15.6. Hình thoi không chu trình

~~~text
4 4
0 1
1 3
0 2
2 3
~~~

Có bốn SCC đơn. Cạnh `2 -> 3` có thể gặp đỉnh đã hoàn tất và đã đóng SCC trong Tarjan. Không hạ low-link theo đỉnh đó.

### 15.7. Đỉnh đã hết frame nhưng còn chờ SCC

~~~text
3 4
0 1
1 0
0 2
2 1
~~~

Có một SCC \(\{0,1,2\}\).

Nếu chạy theo thứ tự cạnh đã cho, frame của \(1\) kết thúc trước khi vào \(2\), nhưng \(1\) còn trên stack SCC. Cạnh `2 -> 1` phải được xét theo `onStack`.

### 15.8. Khuyên, cạnh song song và đỉnh cô lập

~~~text
4 5
0 0
0 1
0 1
1 2
2 1
~~~

Các SCC:

~~~text
{0}
{1,2}
{3}
~~~

Khuyên của \(0\) không tạo đường quay từ \(1\) về \(0\). Hai cạnh cùng chiều `0 -> 1` không tự làm hai đỉnh cùng SCC.

### 15.9. SCC ở phần không tới được từ \(0\)

~~~text
6 6
0 1
1 0
2 3
3 4
4 2
4 5
~~~

Các SCC:

~~~text
{0,1}
{2,3,4}
{5}
~~~

Vòng ngoài phải phát hiện nhóm \(\{2,3,4\}\) dù nó không tới được từ \(0\).

### 15.10. Đường sâu và một cạnh quay về đầu

Tạo đường:

~~~text
0 -> 1 -> 2 -> ... -> (n - 1)
~~~

- Không thêm cạnh: có \(n\) SCC.
- Thêm `(n - 1) -> 0`: có một SCC.
- Thêm `(n - 1) -> k` với \(0<k<n-1\): các đỉnh từ \(k\) đến \(n-1\) tạo một SCC; các đỉnh trước \(k\) là SCC đơn.

Nhóm ca này kiểm tra độ sâu, truyền low-link và giới hạn của đoạn stack được pop.

## 16. Kiểm tra kết quả bằng quan hệ cùng nhóm

### 16.1. Chuẩn hóa mã theo lần xuất hiện đầu tiên

Ví dụ hai kết quả:

~~~text
A = [0,0,1,2,2,1]
B = [2,2,0,1,1,0]
~~~

cùng biểu diễn các nhóm:

~~~text
{0,1}, {2,5}, {3,4}
~~~

Để so, duyệt các đỉnh theo chỉ số và đổi mã theo thứ tự gặp đầu tiên:

~~~cpp
vector<int> normalize(const vector<int>& comp) {
    int n = static_cast<int>(comp.size());
    vector<int> renamed(n, -1);
    vector<int> result(n);
    int next_id = 0;

    for (int v = 0; v < n; ++v) {
        int old_id = comp[v];
        if (renamed[old_id] == -1) {
            renamed[old_id] = next_id++;
        }
        result[v] = renamed[old_id];
    }

    return result;
}
~~~

Hàm giả sử mã đầu vào nằm trong \([0,n-1]\), như hai thuật toán đã trình bày. Sau chuẩn hóa, A và B đều thành:

~~~text
[0,0,1,2,2,1]
~~~

Không sắp xếp trực tiếp vector `comp`, vì nó gắn mỗi phần tử với một đỉnh cụ thể. Sắp xếp mất quan hệ đỉnh-nhãn cần so.

### 16.2. Đối chiếu bằng khả năng tới trên đồ thị nhỏ

Một bộ kiểm tra độc lập cho đồ thị nhỏ:

1. Với mỗi đỉnh \(u\), chạy BFS hoặc DFS để xác định `reach[u][v]`.
2. Với mọi cặp \(u,v\), kiểm tra:
   \[
   \operatorname{comp}[u]=\operatorname{comp}[v]
   \iff
   \operatorname{reach}[u][v]\land\operatorname{reach}[v][u].
   \]
3. Tính đường rỗng để `reach[u][u]` bằng `true`.

Chi phí \(O(n(n+m))\) và ma trận \(O(n^2)\) phù hợp làm đối chiếu trên dữ liệu nhỏ, không phải lời giải lớn.

Cách này kiểm tra cả hai lỗi:

- Gộp nhầm hai nhóm không đi tới nhau được.
- Tách nhầm một nhóm thực sự đi tới nhau được.

### 16.3. Đồ thị cô đặc không chu trình là cần nhưng chưa đủ

Nếu thuật toán gán mọi đỉnh cùng một mã, đồ thị cô đặc chỉ có một đỉnh và không có chu trình. Kết quả vẫn có thể sai nếu đồ thị gốc không liên thông mạnh.

Vì vậy, kiểm tra “DAG cô đặc không có chu trình” chưa chứng minh nhóm bên trong thật sự mạnh.

Một cách xác minh đầy đủ theo cấu trúc là:

- Mỗi nhóm tự liên thông mạnh khi chỉ dùng các cạnh có hai đầu trong nhóm.
- Đồ thị giữa các nhóm không có chu trình.

Trên dữ liệu nhỏ, phép kiểm tra mọi cặp bằng `reach` thường dễ cài hơn. Trên dữ liệu lớn, có thể kiểm tra một đại diện trong mỗi nhóm trên cạnh nội nhóm gốc và đảo, rồi kiểm tra DAG; cần tính đúng tổng công việc.

### 16.4. So hai thuật toán độc lập

Khi tự luyện, có thể chạy Kosaraju và Tarjan trên cùng các đồ thị nhỏ:

- Chuẩn hóa mã rồi so.
- Nếu không khớp, giữ danh sách cạnh gây khác biệt.
- Dùng kiểm tra chậm theo `reach` để xác định phân hoạch đúng.
- Giữ nguyên thứ tự cạnh khi muốn tái hiện bước frame cụ thể.

Hai thuật toán cùng cho một kết quả chưa phải chứng minh tuyệt đối nếu cùng mắc lỗi mô hình, chẳng hạn cùng vô tình thêm cạnh ngược. Bộ đối chiếu nên đọc dữ liệu có hướng đúng và kiểm tra khả năng tới hai chiều độc lập.

## 17. Đọc kết quả chấm và khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Đường một chiều bị gộp | Có bỏ chiều cạnh hoặc coi phần tới được là SCC không? |
| Kosaraju gộp nhầm hai nhóm | `order` là thứ tự ra chưa, có đảo và dùng `rev` không? |
| Không tìm được nhóm nào ở lượt hai | Có giữ nguyên dấu thăm từ lượt đầu không? |
| Chu trình dài bị tách | Có truyền low-link từ con sau khi hoàn tất không? |
| Tarjan để sót đỉnh chưa gán | Có hạ low-link theo cạnh tới SCC đã đóng không? |
| Tarjan tách nhầm đỉnh ở nhánh sau | Có xóa `onStack` lúc frame kết thúc quá sớm không? |
| Bỏ sót nhóm xa nguồn | Có vòng ngoài qua mọi đỉnh chưa phát hiện không? |
| Chỉ khác mã số với đáp án tham khảo | Phân hoạch có giống nhau sau chuẩn hóa không? |
| Runtime Error trên đường dài | Có DFS đệ quy quá sâu, hoặc tham chiếu frame hết hiệu lực không? |
| Lặp mãi khi xét một đỉnh | `next` có tăng trong frame thật, thay vì bản sao cục bộ không? |
| Topo không lấy đủ nhóm | DAG cô đặc có bị xây sai hoặc bậc vào không khớp cạnh trùng không? |
| Memory Limit Exceeded | Có lưu bản sao đồ thị, ma trận lớn hoặc nhiều cấu trúc không cần thiết không? |

Mỗi biểu hiện gợi một bất biến cần kiểm tra. Đừng sửa đồng thời chiều đồ thị, thời điểm ghi `order` và cách cấp mã chỉ để khớp một ví dụ; khi ấy rất khó biết điều kiện nào đang đúng.

## 18. Bài tập tự luyện

### Bài 1 — Từ chu trình sang SCC

Đồ thị có các cạnh:

~~~text
0 -> 1
1 -> 2
2 -> 0
2 -> 3
3 -> 4
4 -> 3
~~~

1. Liệt kê các SCC.
2. Vẽ DAG cô đặc.
3. Thêm một cạnh nào để toàn bộ năm đỉnh cùng SCC?

### Bài 2 — Mã nhóm không phải danh tính

Hai vector:

~~~text
A = [0,0,1,2,2,1]
B = [2,2,0,1,1,0]
~~~

1. Chúng có cùng phân hoạch không?
2. Liệt kê các tập đỉnh.
3. Chuẩn hóa mỗi vector theo lần gặp đầu tiên.

### Bài 3 — Lượt hai Kosaraju

Các cạnh đọc theo thứ tự:

~~~text
0 -> 1
1 -> 0
1 -> 2
2 -> 3
3 -> 2
~~~

Bắt đầu lượt một theo thứ tự gốc \(0,1,2,3\), giữ thứ tự danh sách kề.

1. Viết `order` khi ghi lúc hoàn tất.
2. Lượt hai xét các đỉnh theo thứ tự nào?
3. Nhóm nào được gán trước nếu dùng đồ thị đảo?

### Bài 4 — Hai stack của Tarjan

Các cạnh:

~~~text
0 -> 1
1 -> 0
0 -> 2
2 -> 1
~~~

1. Khi frame của \(1\) kết thúc, \(1\) có bị pop khỏi stack SCC ngay không?
2. Khi xét `2 -> 1`, dùng `disc[1]` hay bỏ cạnh vì frame của \(1\) đã hết?
3. Phân hoạch SCC là gì?

### Bài 5 — Cạnh tới nhóm đã đóng

Các cạnh:

~~~text
0 -> 1
1 -> 0
2 -> 0
~~~

Duyệt theo gốc tăng dần.

1. Khi bắt đầu gốc \(2\), nhóm nào đã đóng?
2. Cạnh `2 -> 0` có được hạ low-link của \(2\) theo `disc[0]` không?
3. Có bao nhiêu SCC?

### Bài 6 — Cạnh trùng trong DAG

Hai SCC \(A,B\), có ba cạnh gốc khác nhau từ \(A\) tới \(B\).

1. Có bao nhiêu cạnh logic nếu giữ mọi bản ghi?
2. Nếu tính bán bậc vào của \(B\) bằng \(3\), nhưng sau đó chỉ giảm một lần do đã loại trùng danh sách kề, chuyện gì xảy ra?
3. Để đếm SCC nguồn, có cần giữ số \(3\) không?

### Bài 7 — Kiểm tra phân hoạch

Một chương trình gán tất cả đỉnh trong đồ thị đường \(0\to1\to2\) cùng một mã.

1. DAG cô đặc có chu trình không?
2. Kết quả có đúng không?
3. Cần kiểm tra thêm tính chất nào trong nhóm?

## 19. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Các nhóm:

~~~text
{0,1,2}
{3,4}
~~~

DAG cô đặc có một cạnh từ nhóm thứ nhất tới nhóm thứ hai.

Thêm `4 -> 0` là một lựa chọn: từ nhóm sau quay lại được nhóm trước, trong khi cạnh `2 -> 3` đã cung cấp chiều đi sang. Toàn bộ năm đỉnh đi tới nhau được.

### Bài 2

Cùng phân hoạch:

~~~text
{0,1}
{2,5}
{3,4}
~~~

Cả hai chuẩn hóa thành:

~~~text
[0,0,1,2,2,1]
~~~

Các mã \(0,1,2\) của A không cần bằng các mã gốc tương ứng của B.

### Bài 3

DFS từ \(0\) đi vào \(1\), rồi \(2\), rồi \(3\). Các đỉnh hoàn tất theo:

~~~text
order = [3,2,1,0]
~~~

Lượt hai xét:

~~~text
[0,1,2,3]
~~~

Trên đồ thị đảo, từ \(0\) phủ \(\{0,1\}\) trước. Sau đó từ \(2\) phủ \(\{2,3\}\); các đỉnh đã gán được bỏ qua.

### Bài 4

Đỉnh \(1\) còn trên stack SCC vì `low[1]` liên hệ tới \(0\), và SCC chưa đóng tại \(1\).

Khi xét `2 -> 1`, điều kiện `onStack[1]` vẫn đúng; dùng `disc[1]` để hạ low-link của \(2\).

Cả \(\{0,1,2\}\) là một SCC.

### Bài 5

Nhóm \(\{0,1\}\) đã đóng. Cạnh tới \(0\) không hạ low-link theo quy tắc cạnh tới đỉnh còn stack, vì `onStack[0]` đã bằng `false`.

Có hai SCC: \(\{0,1\}\) và \(\{2\}\).

### Bài 6

Nếu giữ từng bản ghi, có ba cạnh từ \(A\) tới \(B\).

Tăng bậc vào bằng \(3\) nhưng chỉ giảm một lần khiến bậc vào còn \(2\), nên Kahn không lấy được \(B\) dù DAG không có chu trình.

Để kiểm tra có cạnh vào hay không, một cờ `has_in[B]` là đủ; không cần biết có một hay ba cạnh.

### Bài 7

DAG cô đặc có một đỉnh nên không có chu trình. Tuy vậy, phân hoạch sai: ba đỉnh không đi tới nhau theo cả hai chiều.

Phải kiểm tra tính liên thông mạnh bên trong mỗi nhóm, hoặc dùng đối chiếu khả năng tới hai chiều. Tính không chu trình của đồ thị co chỉ là một phần của việc xác minh.

## 20. Quy trình áp dụng SCC trong đề thi

1. **Xác định đúng quan hệ:** đi tới nhau hai chiều, không phải chỉ tới được từ một nguồn hay bỏ chiều cạnh.
2. **Chọn thuật toán:** Kosaraju nếu thuận tiện lưu đồ thị đảo; Tarjan nếu quản lý rõ low-link và stack SCC.
3. **Bao phủ mọi đỉnh:** dùng vòng ngoài cho phần chưa phát hiện.
4. **Giữ đúng thời điểm DFS:** Kosaraju ghi lúc ra; Tarjan truyền low-link sau khi con hoàn tất.
5. **Phân biệt hai stack của Tarjan:** frame hoạt động và các đỉnh chưa đóng SCC.
6. **Cấp mã chỉ khi xác định nhóm:** không gán cả nhánh DFS thành một nhóm tùy ý.
7. **Tính thời gian, bộ nhớ:** danh sách kề tuyến tính; thêm đồ thị đảo, mảng và stack theo cài đặt.
8. **Nếu cần đồ thị co:** bỏ cạnh nội nhóm, xác định cách xử lý cạnh trùng và bậc vào.
9. **Dùng thứ tự mã có căn cứ:** tính chất topo phụ thuộc hướng hai lượt và cách cấp mã.
10. **Kiểm tra phân hoạch thay vì nhãn:** chuẩn hóa khi đối chiếu hai lời giải.
11. **Thử phản ví dụ:** đường một chiều, chu trình, cạnh tới SCC đã đóng, đỉnh hết frame còn trên stack, khuyên, cạnh song song và nhóm rời.
12. **Chứng minh phần sau phép co:** SCC cho cấu trúc khả năng tới; các phép gộp trọng số hoặc đếm cách cần điều kiện riêng.

Kosaraju và Tarjan cùng tìm các lớp mà mọi đỉnh đi tới nhau được theo cả hai chiều. Khi giữ đúng thứ tự hoàn tất hoặc bất biến low-link, ta có thể phân hoạch đồ thị trong thời gian tuyến tính và xử lý quan hệ giữa các nhóm trên DAG cô đặc.
