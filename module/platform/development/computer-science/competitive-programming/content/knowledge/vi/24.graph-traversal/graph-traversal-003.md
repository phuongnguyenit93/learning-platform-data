# Sử dụng BFS cho khoảng cách không trọng số

## 1. Bài toán: đi ít cạnh nhất từ một đỉnh xuất phát

Cho đồ thị có \(n\) đỉnh, \(m\) cạnh và một đỉnh xuất phát \(s\). Với mỗi đỉnh \(v\), ta muốn biết:

> Cần đi qua ít cạnh nhất là bao nhiêu để từ \(s\) đến \(v\)?

Nếu không có cách đi đến \(v\), kết quả được đánh dấu là không thể tới. Trong bài học này, ta dùng giá trị \(-1\) cho trường hợp đó.

**BFS — Breadth-First Search, hay tìm kiếm theo chiều rộng — giải bài toán này bằng cách duyệt đồ thị theo từng lớp khoảng cách.** BFS tìm xong các đỉnh cách \(s\) một cạnh trước khi mở rộng sang các đỉnh cách \(s\) hai cạnh, rồi ba cạnh, v.v.

Đây là một công cụ thường gặp trong lập trình thi đấu:

- Tìm số bước di chuyển ít nhất trong mê cung.
- Tìm số lần biến đổi ít nhất từ một trạng thái sang trạng thái khác.
- Tìm số chặng ít nhất giữa hai địa điểm.
- Tìm khoảng cách từ mỗi đỉnh đến điểm xuất phát gần nhất trong một tập.
- Dựng lại một đường đi ngắn nhất để in ra lời giải.

Điều quyết định không phải dữ liệu đầu vào có ghi chữ “đồ thị” hay không. Điều cần nhận ra là **mỗi thao tác hợp lệ có cùng chi phí và tương ứng với một cạnh**.

Sau bài học, người học cần tự giải thích được vì sao BFS cho khoảng cách đúng, cài đặt được BFS với danh sách kề, truy vết được một đường đi, và đánh giá được thời gian, bộ nhớ theo ràng buộc đề bài.

## 2. “Không trọng số” nghĩa là gì?

### 2.1. Độ dài đường đi được tính bằng số cạnh

Một đường đi:

\[
s=v_0,\ v_1,\ v_2,\ldots,\ v_k=v
\]

sử dụng \(k\) cạnh. Trong bài toán không trọng số, độ dài của đường đi đó là \(k\), không phải số đỉnh \(k+1\).

Ký hiệu:

\[
\operatorname{dist}_s(v)
=
\min\{\text{số cạnh của một đường đi từ }s\text{ đến }v\}.
\]

Các trường hợp biên:

- \(\operatorname{dist}_s(s)=0\): đứng tại điểm xuất phát không cần đi cạnh nào.
- Nếu \(s\) và \(v\) kề nhau thì khoảng cách là \(1\).
- Nếu \(v\) không thể được đi tới từ \(s\), khoảng cách được biểu diễn bằng \(-1\).
- Một đỉnh ở thành phần khác trong đồ thị vô hướng không có khoảng cách hữu hạn từ \(s\).

BFS dùng được cho cả đồ thị vô hướng lẫn đồ thị có hướng. Với đồ thị có hướng, chỉ được đi theo chiều của cạnh.

### 2.2. Tất cả cạnh có cùng chi phí

Nếu mọi cạnh đều có chi phí bằng một hằng số dương \(c\), đường có ít cạnh nhất cũng có tổng chi phí nhỏ nhất:

\[
\text{chi phí nhỏ nhất đến }v=c\cdot \operatorname{dist}_s(v).
\]

Có thể chạy BFS để đếm cạnh rồi nhân với \(c\). Nếu tích lớn, cần dùng kiểu số đủ rộng cho tổng chi phí.

Ngược lại, khi chi phí cạnh khác nhau, BFS thông thường không còn bảo đảm tìm được tổng chi phí nhỏ nhất.

Ví dụ có ba cạnh có hướng:

- \(s\to t\), chi phí \(10\).
- \(s\to a\), chi phí \(1\).
- \(a\to t\), chi phí \(1\).

BFS xem đường trực tiếp đến \(t\) dài một cạnh, còn đường qua \(a\) dài hai cạnh. Nhưng chi phí hai đường lần lượt là \(10\) và \(2\).

Vì vậy, trước khi chọn BFS, phải xác định đề hỏi **ít thao tác nhất**, **ít cạnh nhất**, hay **tổng trọng số nhỏ nhất**.

| Mô hình chi phí | Thuật toán cần xem xét |
|---|---|
| Mọi cạnh có chi phí \(1\), hoặc cùng một hằng số dương | BFS |
| Trọng số chỉ là \(0\) hoặc \(1\) | 0-1 BFS với deque |
| Trọng số không âm tùy ý | Dijkstra |
| Có trọng số âm | Cần phân tích riêng điều kiện của bài toán |

0-1 BFS và Dijkstra có quy tắc cập nhật khoảng cách khác BFS thường. Không thể chỉ thay kiểu hàng đợi rồi giữ nguyên toàn bộ cách đánh dấu đỉnh của BFS.

## 3. Dữ liệu tối thiểu và ý nghĩa của từng mảng

Với các đỉnh đánh số từ \(0\) đến \(n-1\), ta thường dùng:

~~~cpp
vector<vector<int>> adj(n);
vector<int> dist(n, -1);
vector<int> parent(n, -1);
queue<int> q;
~~~

Trong đó:

- `adj[u]` chứa các đỉnh có thể đi đến bằng một cạnh từ `u`.
- `dist[v] == -1` nghĩa là chưa phát hiện `v`.
- `dist[v] >= 0` là khoảng cách đã xác định từ nguồn đến `v`.
- `parent[v]` là đỉnh đứng ngay trước `v` trên một đường đi ngắn nhất được chọn.
- `q` là hàng đợi các đỉnh đã phát hiện nhưng còn chờ xét cạnh đi ra.

Mảng `parent` chỉ cần khi đề yêu cầu dựng đường đi, hoặc khi muốn lưu cây đường đi ngắn nhất. Nếu chỉ cần khoảng cách, có thể bỏ mảng này.

Không bắt buộc có thêm mảng `visited`. Trong cài đặt ở đây, `dist[v] != -1` đã thể hiện đỉnh được phát hiện. Hai cấu trúc cùng lưu một thông tin có thể tạo ra lỗi nếu cập nhật không đồng bộ.

### 3.1. Biểu diễn cạnh đúng với loại đồ thị

Với cạnh vô hướng giữa `u` và `v`:

~~~cpp
adj[u].push_back(v);
adj[v].push_back(u);
~~~

Với cạnh có hướng từ `u` đến `v`:

~~~cpp
adj[u].push_back(v);
~~~

Thêm chiều ngược vào một cạnh có hướng làm thay đổi bài toán. Ngược lại, chỉ lưu một chiều của cạnh vô hướng khiến BFS bỏ mất các bước đi hợp lệ.

Nếu đề đánh số đỉnh từ \(1\) đến \(n\), cần chọn một quy ước rõ ràng:

- Đổi toàn bộ về \(0\) đến \(n-1\) ngay khi đọc; hoặc
- Cấp phát \(n+1\) phần tử và dùng trực tiếp chỉ số từ \(1\).

Không đổi một phần đầu vào rồi giữ phần còn lại theo hệ chỉ số cũ.

## 4. Cơ chế của BFS: phát hiện trước, đưa vào hàng đợi sau

Ban đầu:

~~~text
dist[s] = 0
đưa s vào hàng đợi
~~~

Mỗi lần lấy đỉnh `u` ở đầu hàng đợi, xét mọi cạnh `u -> v`. Nếu `v` chưa được phát hiện:

~~~text
dist[v] = dist[u] + 1
parent[v] = u
đưa v vào cuối hàng đợi
~~~

Mã khung:

~~~cpp
dist[s] = 0;
parent[s] = s;
q.push(s);

while (!q.empty()) {
    int u = q.front();
    q.pop();

    for (int v : adj[u]) {
        if (dist[v] != -1) {
            continue;
        }

        dist[v] = dist[u] + 1;
        parent[v] = u;
        q.push(v);
    }
}
~~~

**Phải đánh dấu một đỉnh ngay lúc phát hiện và đưa nó vào hàng đợi.** Trong đoạn mã này, thao tác đánh dấu chính là gán `dist[v]`.

Nhờ vậy, mỗi đỉnh được đưa vào hàng đợi tối đa một lần. Khi hai đỉnh khác nhau đều có cạnh đến cùng một đỉnh `v`, chỉ đỉnh phát hiện `v` đầu tiên được gán khoảng cách và cha cho nó.

### 4.1. Tại sao phải là hàng đợi FIFO?

FIFO nghĩa là phần tử được đưa vào trước được lấy ra trước.

Giả sử đang lấy ra các đỉnh có khoảng cách \(d\). Mọi đỉnh mới được phát hiện từ chúng có khoảng cách \(d+1\), và được đặt sau các đỉnh còn chờ trong hàng đợi.

Vì thế:

- Các đỉnh ở khoảng cách \(d\) được lấy ra trước các đỉnh ở khoảng cách \(d+1\).
- Không đỉnh nào ở lớp \(d+2\) được lấy ra khi lớp \(d\) còn chưa xử lý xong.
- Thứ tự khoảng cách của các đỉnh được lấy ra là không giảm.

Nếu dùng ngăn xếp thay cho hàng đợi, ta có thể đi sâu nhiều cạnh theo một nhánh trước khi xét một cạnh ngắn ở nhánh khác. Việc “đã gặp đỉnh” khi đó không đủ để kết luận đã có đường ngắn nhất.

### 4.2. Các lớp khoảng cách

Có thể hình dung các lớp:

~~~text
Lớp 0: s
Lớp 1: các đỉnh cách s đúng 1 cạnh
Lớp 2: các đỉnh cách s đúng 2 cạnh
Lớp 3: các đỉnh cách s đúng 3 cạnh
...
~~~

BFS dùng hàng đợi để thực hiện việc đi qua các lớp này. Không cần tạo riêng một danh sách cho từng lớp nếu chỉ cần khoảng cách.

## 5. Vì sao khoảng cách được gán lần đầu là nhỏ nhất?

Có hai ý cần chứng minh.

### 5.1. Khoảng cách được gán luôn tương ứng với một đường đi thật

Nguồn `s` có khoảng cách \(0\), đúng với đường đi rỗng.

Nếu từ `u` đã có một đường đi dài `dist[u]`, và tồn tại cạnh `u -> v`, thì đường đó nối thêm cạnh này là một đường đi đến `v` dài:

\[
\operatorname{dist}[u]+1.
\]

Do đó, khi gán `dist[v] = dist[u] + 1`, giá trị này không phải một ước lượng tùy ý. Nó là độ dài của một đường đi tồn tại trong đồ thị.

### 5.2. Không có đường ngắn hơn bị bỏ qua

Các đỉnh được lấy ra theo thứ tự khoảng cách không giảm.

Giả sử BFS lần đầu phát hiện `v` qua `u` và gán:

\[
\operatorname{dist}[v]=d+1,\qquad \operatorname{dist}[u]=d.
\]

Nếu có một đường ngắn hơn đến `v`, đỉnh ngay trước `v` trên đường đó phải có khoảng cách nhỏ hơn \(d\). Đỉnh ấy sẽ được xét trước `u`, và khi xét cạnh cuối cùng của đường ngắn hơn, BFS đã phải phát hiện `v` sớm hơn.

Điều này mâu thuẫn với giả thiết `v` được phát hiện lần đầu qua `u`.

Kết hợp hai ý:

> Khoảng cách được gán khi một đỉnh được phát hiện lần đầu chính là số cạnh ít nhất từ nguồn đến đỉnh đó.

Đây cũng là lý do BFS thường không cần thao tác “tìm được đường tốt hơn thì sửa lại” như một số thuật toán đường đi ngắn khác.

## 6. Mô phỏng một ví dụ có nhiều đường đi ngắn nhất

Xét đồ thị vô hướng có các đỉnh từ \(0\) đến \(7\), các cạnh:

~~~text
0 -- 1
0 -- 2
1 -- 3
2 -- 3
2 -- 4
3 -- 5
4 -- 5
5 -- 6
~~~

Đỉnh \(7\) đứng riêng, không có cạnh. Chọn nguồn \(s=0\).

Giả sử danh sách kề được xét theo thứ tự cạnh như trên. Hàng đợi ghi từ đầu đến cuối:

| Thao tác | Đỉnh mới phát hiện | Hàng đợi sau thao tác |
|---|---|---|
| Khởi tạo nguồn \(0\) | \(0\), khoảng cách \(0\) | \([0]\) |
| Lấy \(0\) ra | \(1,2\), khoảng cách \(1\) | \([1,2]\) |
| Lấy \(1\) ra | \(3\), khoảng cách \(2\) | \([2,3]\) |
| Lấy \(2\) ra | \(4\), khoảng cách \(2\) | \([3,4]\) |
| Lấy \(3\) ra | \(5\), khoảng cách \(3\) | \([4,5]\) |
| Lấy \(4\) ra | Không có | \([5]\) |
| Lấy \(5\) ra | \(6\), khoảng cách \(4\) | \([6]\) |
| Lấy \(6\) ra | Không có | \([]\) |

Kết quả:

~~~text
Đỉnh:        0  1  2  3  4  5  6  7
Khoảng cách: 0  1  1  2  2  3  4 -1
~~~

Khi xử lý đỉnh \(2\), cạnh \(2\to3\) vẫn là một bước đi hợp lệ. Nhưng đỉnh \(3\) đã được phát hiện với khoảng cách \(2\), nên không được thêm vào hàng đợi lần nữa.

Có nhiều đường đi ngắn nhất đến \(6\), chẳng hạn:

~~~text
0 -> 1 -> 3 -> 5 -> 6
0 -> 2 -> 3 -> 5 -> 6
0 -> 2 -> 4 -> 5 -> 6
~~~

Cả ba đều có bốn cạnh. BFS với một mảng cha chỉ giữ một trong số đó. Thứ tự danh sách kề có thể thay đổi đường được chọn, nhưng không làm thay đổi khoảng cách.

Đề yêu cầu một đường đi ngắn nhất bất kỳ thì điều này hoàn toàn phù hợp. Nếu đề có yêu cầu phụ về thứ tự từ điển hoặc quy tắc ưu tiên, cần phân tích và bảo đảm quy tắc đó riêng.

## 7. Truy vết một đường đi ngắn nhất

Khi phát hiện `v` từ `u`, ta lưu `parent[v] = u`. Cạnh này thuộc một đường đi ngắn nhất vì:

\[
\operatorname{dist}[v]=\operatorname{dist}[u]+1.
\]

Để dựng đường từ `s` đến `t`:

1. Kiểm tra `dist[t] != -1`.
2. Bắt đầu tại `t` và lần theo `parent` về `s`.
3. Đảo ngược dãy đỉnh vừa thu được.

~~~cpp
vector<int> path;
if (dist[t] != -1) {
    for (int v = t; ; v = parent[v]) {
        path.push_back(v);
        if (v == s) {
            break;
        }
    }
    reverse(path.begin(), path.end());
}
~~~

Đoạn mã dùng dữ liệu cha do BFS tạo ra, với nguồn được gán `parent[s] = s`. Khi truy vết một đỉnh đã tới được, khoảng cách giảm đúng một sau mỗi bước ngược, nên chuỗi cha chắc chắn đi về nguồn và không thể tạo chu trình.

Các trường hợp cần phân biệt:

- `s == t`: đường gồm một đỉnh, độ dài bằng \(0\).
- `dist[t] == -1`: không tồn tại đường đi; không lần theo `parent[t]`.
- Đường có `path.size()` đỉnh: số cạnh bằng `path.size() - 1`.
- Nếu chỉ cần độ dài, bỏ mảng `parent` và bước truy vết để tiết kiệm bộ nhớ.

Mảng cha xác định một cây trên các đỉnh tới được từ nguồn, thường gọi là cây BFS. Nó chỉ lưu một lựa chọn cho mỗi đỉnh, không lưu toàn bộ các đường đi ngắn nhất.

## 8. Chương trình C++17 hoàn chỉnh

Bài mẫu:

> Cho đồ thị vô hướng không trọng số. In số cạnh ít nhất từ `s` đến `t` và một đường đi đạt số cạnh đó. Nếu không có đường đi, in `-1`.

Quy ước đầu vào:

- \(1\le n\le 200\,000\).
- \(0\le m\le 300\,000\).
- Các đỉnh đánh số từ \(0\) đến \(n-1\).
- Dòng đầu chứa `n m s t`.
- \(m\) dòng sau, mỗi dòng chứa hai đầu mút `u v` của một cạnh vô hướng.
- Dữ liệu đầu vào hợp lệ theo các ràng buộc trên.

~~~cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, s, t;
    cin >> n >> m >> s >> t;

    vector<vector<int>> adj(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    vector<int> dist(n, -1);
    vector<int> parent(n, -1);
    queue<int> q;

    dist[s] = 0;
    parent[s] = s;
    q.push(s);

    while (!q.empty()) {
        int u = q.front();
        q.pop();

        for (int v : adj[u]) {
            if (dist[v] != -1) {
                continue;
            }
            dist[v] = dist[u] + 1;
            parent[v] = u;
            q.push(v);
        }
    }

    if (dist[t] == -1) {
        cout << -1 << '\n';
        return 0;
    }

    vector<int> path;
    for (int v = t; ; v = parent[v]) {
        path.push_back(v);
        if (v == s) {
            break;
        }
    }
    reverse(path.begin(), path.end());

    cout << dist[t] << '\n';
    for (size_t i = 0; i < path.size(); ++i) {
        if (i != 0) {
            cout << ' ';
        }
        cout << path[i];
    }
    cout << '\n';
    return 0;
}
~~~

Đầu vào:

~~~text
8 8 0 6
0 1
0 2
1 3
2 3
2 4
3 5
4 5
5 6
~~~

Đầu ra theo thứ tự thêm cạnh trong chương trình:

~~~text
4
0 1 3 5 6
~~~

Đầu ra `0 2 4 5 6` trên dòng đường đi cũng đáp ứng bài toán, vì có bốn cạnh. Tuy nhiên, chương trình mẫu chọn cha theo lần phát hiện đầu tiên nên với đầu vào này sẽ in đường qua \(1\) và \(3\).

Với đồ thị có hướng, chỉ thêm `adj[u].push_back(v)`. Nếu đề đánh số từ \(1\), đổi `u`, `v`, `s` và `t` về chỉ số từ \(0\) một cách nhất quán; khi in, cộng \(1\) cho từng đỉnh.

### 8.1. Có thể dừng sớm khi nào?

Nếu chỉ cần khoảng cách hoặc một đường đi đến `t`, có thể dừng ngay khi `t` được phát hiện. Khoảng cách và cha của `t` lúc đó đã đúng.

Cách sửa ít gây nhầm lẫn là dừng khi lấy `t` ra khỏi hàng đợi:

~~~cpp
while (!q.empty()) {
    int u = q.front();
    q.pop();

    if (u == t) {
        break;
    }

    for (int v : adj[u]) {
        if (dist[v] == -1) {
            dist[v] = dist[u] + 1;
            parent[v] = u;
            q.push(v);
        }
    }
}
~~~

Cách này tự xử lý trường hợp `s == t`. Khi dùng dừng sớm:

- Khoảng cách đến `t` đã đúng nếu `t` được phát hiện.
- Các đỉnh chưa được phát hiện chưa chắc không tới được; có thể BFS dừng trước khi mở rộng đến chúng.
- Không dùng các giá trị còn \(-1\) để kết luận cho mọi đỉnh.
- Nếu đề cần khoảng cách tới tất cả đỉnh, chạy hết hàng đợi.

Dừng sớm không làm thay đổi độ phức tạp xấu nhất.

## 9. Phân tích thời gian và bộ nhớ theo ràng buộc

### 9.1. Danh sách kề: \(O(n+m)\)

Trong BFS chuẩn:

- Khởi tạo `dist` và `parent` tốn \(O(n)\).
- Mỗi đỉnh được đưa vào và lấy khỏi hàng đợi nhiều nhất một lần.
- Mỗi bản ghi trong danh sách kề được xét nhiều nhất một lần.

Đồ thị có hướng có \(m\) bản ghi cạnh. Đồ thị vô hướng có \(2m\) bản ghi, vì mỗi cạnh được lưu ở hai đầu. Hệ số hai không thay đổi bậc độ phức tạp:

\[
T=O(n+m).
\]

Nếu chỉ xét phần đồ thị tới được, vòng lặp BFS quét số đỉnh và cạnh trong phần đó. Nhưng khởi tạo các mảng kích thước \(n\) và đọc toàn bộ đầu vào vẫn có chi phí cần tính.

Bộ nhớ:

\[
M=O(n+m).
\]

Cụ thể, danh sách kề cần \(O(n+m)\), hai mảng khoảng cách và cha cần \(O(n)\), hàng đợi có thể chứa \(O(n)\) đỉnh, đường đi được dựng dài tối đa \(n\) đỉnh.

Với \(n=200\,000\), \(m=300\,000\), đồ thị vô hướng cần lưu \(600\,000\) đầu mút. Nếu mỗi `int` chiếm bốn byte, riêng dữ liệu đầu mút chiếm khoảng \(2{,}4\) MB; mỗi mảng `int` có \(n\) phần tử chiếm khoảng \(0{,}8\) MB. Đây chưa phải tổng bộ nhớ thực tế: còn đối tượng vector, dung lượng cấp phát dư, hàng đợi và bộ nhớ quản lý cấp phát.

Trong bài có giới hạn chặt, cần tính cả các phần đó. Không giả định con số chỉ chứa dữ liệu thô chính là bộ nhớ chương trình sử dụng.

### 9.2. Ma trận kề: thường là \(O(n^2)\)

Nếu lưu đồ thị bằng ma trận \(n\times n\), để tìm hàng xóm của một đỉnh phải quét một hàng dài \(n\). BFS khi đó có thể tốn \(O(n^2)\), dù đồ thị chỉ có ít cạnh.

Ma trận cũng cần \(O(n^2)\) ô. Với \(n=200\,000\), số ô là \(40\) tỷ, không phù hợp cho cách lưu trực tiếp trong giới hạn thi đấu thông thường.

Ma trận có thể phù hợp khi \(n\) nhỏ và đề có yêu cầu đặc biệt về kiểm tra cạnh. Với đồ thị thưa lớn, danh sách kề là lựa chọn trực tiếp hơn.

### 9.3. Kiểu số cho khoảng cách

Trong đồ thị hữu hạn không trọng số, nếu có đường đi thì luôn có một đường đi ngắn nhất không lặp đỉnh. Nếu một đường lặp đỉnh, có thể bỏ đoạn vòng giữa hai lần xuất hiện mà vẫn nối được nguồn với đích.

Vì vậy, khoảng cách hữu hạn không vượt quá \(n-1\). Với ràng buộc bài mẫu, `int` đủ chứa khoảng cách.

Nếu đề nhân số cạnh với một chi phí lớn \(c\), dùng `long long` cho phép nhân:

~~~cpp
long long cost = 1LL * dist[t] * c;
~~~

Chỉ thực hiện khi `dist[t] != -1` và bảo đảm tích nằm trong giới hạn kiểu số. \(-1\) là ký hiệu không tới được, không phải một khoảng cách để đem nhân rồi diễn giải thành chi phí.

## 10. BFS trên lưới: một đồ thị không cần lưu sẵn cạnh

### 10.1. Mô hình hóa ô và bước di chuyển

Xét lưới \(R\) hàng, \(C\) cột:

- `.` là ô được đi.
- `#` là vật cản.
- Mỗi lần được đi lên, xuống, trái hoặc phải đúng một ô.
- Mọi bước đi đều tốn một đơn vị.

Mỗi ô được đi là một đỉnh. Hai ô có cạnh nếu chúng kề nhau theo một hướng được phép và đều không phải vật cản.

Không cần tạo `vector<vector<int>>` chứa các cạnh của lưới. Khi lấy ô \((r,c)\) ra, tự sinh tối đa bốn hàng xóm:

\[
(r-1,c),\ (r+1,c),\ (r,c-1),\ (r,c+1).
\]

Một ô mới chỉ hợp lệ khi:

1. Nằm trong biên lưới.
2. Không phải vật cản.
3. Chưa được phát hiện.

### 10.2. Hàm tìm số bước ít nhất

Hàm sau giả sử lưới không rỗng, mọi hàng dài bằng nhau, tọa độ bắt đầu và đích nằm trong lưới:

~~~cpp
#include <queue>
#include <string>
#include <utility>
#include <vector>
using namespace std;

int shortest_grid_path(const vector<string>& grid,
                       int sr, int sc, int tr, int tc) {
    int R = static_cast<int>(grid.size());
    int C = static_cast<int>(grid[0].size());

    if (grid[sr][sc] == '#' || grid[tr][tc] == '#') {
        return -1;
    }

    vector<vector<int>> dist(R, vector<int>(C, -1));
    queue<pair<int, int>> q;

    dist[sr][sc] = 0;
    q.push({sr, sc});

    const int dr[4] = {-1, 1, 0, 0};
    const int dc[4] = {0, 0, -1, 1};

    while (!q.empty()) {
        auto [r, c] = q.front();
        q.pop();

        if (r == tr && c == tc) {
            return dist[r][c];
        }

        for (int k = 0; k < 4; ++k) {
            int nr = r + dr[k];
            int nc = c + dc[k];

            if (nr < 0 || nr >= R || nc < 0 || nc >= C) {
                continue;
            }
            if (grid[nr][nc] == '#' || dist[nr][nc] != -1) {
                continue;
            }

            dist[nr][nc] = dist[r][c] + 1;
            q.push({nr, nc});
        }
    }

    return -1;
}
~~~

Vì mỗi ô được đưa vào hàng đợi một lần và có tối đa bốn hướng đi, thời gian và bộ nhớ phụ đều là \(O(RC)\).

Nếu cần in chuỗi thao tác như `U, D, L, R`, lưu cho mỗi ô:

- Ô cha; hoặc
- Hướng đã dùng để đi từ cha đến ô đó.

Sau đó truy vết từ đích về nguồn. Chỉ lưu hướng cũng đủ suy ra tọa độ cha, nhưng phải thống nhất ý nghĩa: “hướng từ cha đến con” khác “hướng từ con về cha”.

### 10.3. Vật cản khiến khoảng cách khác khoảng cách Manhattan

Lưới:

~~~text
.#.
.#.
...
~~~

Nguồn \((0,0)\), đích \((0,2)\), chỉ số từ \(0\).

Nếu không có vật cản, khoảng cách Manhattan là:

\[
|0-0|+|0-2|=2.
\]

Nhưng hai ô vật cản chặn đường ngang trực tiếp. Đường ngắn nhất phải đi xuống hàng cuối rồi vòng lên:

~~~text
(0,0) -> (1,0) -> (2,0) -> (2,1)
      -> (2,2) -> (1,2) -> (0,2)
~~~

Có sáu cạnh nên BFS trả về \(6\).

Trong lưới chỉ cho bốn hướng, không có vật cản, khoảng cách bằng Manhattan. Khi có vật cản, Manhattan vẫn là cận dưới cho một đường đi nếu đường đó tồn tại; nó không tự thay thế được BFS.

Nếu đề cho đi chéo, cạnh hợp lệ thay đổi. Nếu đề cấm đi chéo qua góc có vật cản, điều kiện sinh cạnh còn phải kiểm tra các ô bên cạnh. Cần đọc quy tắc bước đi trước khi viết mảng hướng.

## 11. Nhiều nguồn: khoảng cách tới nguồn gần nhất

### 11.1. Khởi tạo tất cả nguồn ở lớp \(0\)

Cho tập nguồn \(S\). Cần tìm:

\[
\operatorname{dist}(v)=\min_{s\in S}\operatorname{dist}_s(v).
\]

Thay vì chạy riêng một BFS cho từng nguồn, đưa toàn bộ nguồn vào hàng đợi trước khi bắt đầu duyệt:

~~~cpp
vector<int> dist(n, -1);
queue<int> q;

for (int s : sources) {
    if (dist[s] == -1) {
        dist[s] = 0;
        q.push(s);
    }
}

while (!q.empty()) {
    int u = q.front();
    q.pop();

    for (int v : adj[u]) {
        if (dist[v] != -1) {
            continue;
        }
        dist[v] = dist[u] + 1;
        q.push(v);
    }
}
~~~

Điều kiện `dist[s] == -1` tránh đưa cùng một nguồn vào nhiều lần nếu danh sách nguồn bị lặp.

Mọi nguồn thuộc lớp \(0\); các đỉnh cách ít nhất một nguồn một cạnh thuộc lớp \(1\), v.v. Chứng minh tối ưu vẫn dựa trên thứ tự lớp, nên kết quả là khoảng cách nhỏ nhất từ bất kỳ nguồn nào.

Nếu tập nguồn rỗng, hàng đợi rỗng và mọi khoảng cách giữ \(-1\). Đề thường bảo đảm có nguồn; nếu không, cần xác định rõ ý nghĩa đầu ra.

### 11.2. Ví dụ trên đường thẳng

Đồ thị:

~~~text
0 -- 1 -- 2 -- 3 -- 4 -- 5
~~~

Tập nguồn \(S=\{0,5\}\). Kết quả:

~~~text
Đỉnh:        0 1 2 3 4 5
Khoảng cách: 0 1 2 2 1 0
~~~

Nếu cần biết nguồn được chọn cho từng đỉnh, lưu thêm `owner`:

~~~cpp
// Khi khởi tạo một nguồn s:
owner[s] = s;

// Khi phát hiện v từ u:
owner[v] = owner[u];
~~~

Khi có nhiều nguồn gần như nhau, khoảng cách là duy nhất nhưng nguồn đại diện có thể phụ thuộc thứ tự duyệt. Nếu đề yêu cầu nguồn có chỉ số nhỏ nhất khi hòa, phải bảo đảm quy tắc lựa chọn phù hợp; không mặc nhiên coi mọi thứ tự khởi tạo đều cho cùng `owner`.

### 11.3. Chiều của khoảng cách trong đồ thị có hướng

BFS đa nguồn trên danh sách cạnh gốc tính:

> Từ một nguồn nào đó, cần đi ít cạnh nhất để đến `v`?

Nếu đề hỏi:

> Từ `v`, cần đi ít cạnh nhất để tới một đích trong tập `T`?

thì với đồ thị có hướng, cần đảo chiều mọi cạnh rồi chạy BFS đa nguồn từ các đích trong `T`.

Ví dụ cạnh gốc `0 -> 1 -> 2` và đích là \(2\). BFS từ \(2\) trên đồ thị gốc không tới được \(0\) và \(1\). BFS từ \(2\) trên đồ thị đảo cho khoảng cách \(2,1,0\), đúng với số cạnh đi từ từng đỉnh đến \(2\) trong đồ thị gốc.

Với đồ thị vô hướng, đảo chiều không thay đổi các cạnh.

## 12. Chọn trạng thái đủ thông tin

Một vị trí trong đầu vào chưa chắc tương ứng với một trạng thái đầy đủ.

Giả sử người chơi ở ô \((r,c)\) có thể đã lấy chìa khóa hoặc chưa. Hai tình huống này có thể có các bước hợp lệ khác nhau: một tình huống mở được cửa, tình huống kia không.

Nếu chỉ dùng `dist[r][c]`, lần đến ô khi chưa có chìa khóa có thể ngăn chương trình xét lần đến cùng ô khi đã có chìa khóa. BFS vẫn duyệt theo lớp, nhưng đang duyệt một mô hình sai.

Trạng thái đúng có thể là:

\[
(r,c,\text{đã có chìa khóa hay chưa}).
\]

Mỗi bước đi vẫn có chi phí một nên BFS còn phù hợp, nhưng mảng khoảng cách phải phân biệt hai giá trị trạng thái.

Tương tự:

- Cần số bước chẵn/lẻ: trạng thái có thể thêm parity.
- Có năng lượng hoặc số lần dùng kỹ năng còn lại: có thể phải lưu đại lượng đó.
- Các thao tác thay đổi chuỗi, bảng số hoặc hoán vị: toàn bộ cấu hình có thể là trạng thái.

Khi thêm biến trạng thái, phải tính lại tổng số trạng thái và cạnh chuyển. Nếu lưới có \(RC\) ô và \(2^k\) bộ chìa khóa, số trạng thái có thể lên tới \(RC\cdot2^k\). Không kết luận độ phức tạp vẫn là \(O(RC)\) chỉ vì hình vẽ đầu vào là một lưới.

Nguyên tắc lựa chọn:

> Hai tình huống được gộp thành một trạng thái chỉ khi thông tin bị bỏ đi không làm thay đổi các bước tiếp theo và mục tiêu cần đạt.

BFS không khắc phục được việc gộp nhầm trạng thái.

## 13. Những lỗi thường gặp khi nộp bài

### 13.1. Đánh dấu khi lấy ra, để một đỉnh vào hàng đợi nhiều lần

Xét đồ thị hình thoi:

~~~text
s -> a -> t
 \-> b -> t
~~~

Sau khi xử lý `s`, cả `a` và `b` đều chờ trong hàng đợi. Nếu `t` chưa được đánh dấu khi `a` đưa nó vào hàng đợi, `b` có thể đưa `t` vào lần nữa.

Trên đồ thị nhiều nhánh, số lần thêm lặp có thể tăng đáng kể. Nếu còn gán lại cha hoặc khoảng cách ở mỗi lần gặp, chương trình có thể làm hỏng dữ liệu đã đúng.

Cách cài đặt chuẩn:

~~~cpp
if (dist[v] == -1) {
    dist[v] = dist[u] + 1; // Đánh dấu ngay tại đây.
    parent[v] = u;
    q.push(v);
}
~~~

Không chuyển phép gán `dist[v]` xuống thời điểm pop.

### 13.2. Lấy nhầm phần tử của hàng đợi

Với `queue<int>`:

~~~cpp
int u = q.front();
q.pop();
~~~

`pop()` không trả về phần tử vừa lấy. Cũng không được gọi `front()` sau khi đã pop rồi coi đó là đỉnh vừa loại khỏi hàng đợi.

Một cách khác là dùng vector làm hàng đợi:

~~~cpp
vector<int> q;
q.reserve(n);
q.push_back(s);

for (size_t head = 0; head < q.size(); ++head) {
    int u = q[head];
    for (int v : adj[u]) {
        if (dist[v] == -1) {
            dist[v] = dist[u] + 1;
            q.push_back(v);
        }
    }
}
~~~

Phải khởi tạo `dist[s] = 0` trước đoạn này. Dùng chỉ số `head` làm đầu hàng đợi giữ thứ tự FIFO; liên tục `erase(q.begin())` khiến phải dồn phần tử và có thể làm thời gian tăng lên bậc hai.

### 13.3. Dùng stack rồi vẫn giữ quy tắc “gặp lần đầu là tốt nhất”

Nếu một nhánh sâu dẫn đến `t` trước, DFS có thể đánh dấu `t` bằng một đường dài dù tồn tại đường ngắn qua nhánh khác. Lập luận “lần đầu phát hiện là tối ưu” cần thứ tự lớp của BFS, không chỉ cần một cấu trúc chứa đỉnh chưa xử lý.

### 13.4. Giữ lại dữ liệu từ test trước

Với nhiều bộ dữ liệu:

- Tạo lại hoặc xóa danh sách kề đúng kích thước.
- Đặt lại `dist`, `parent`.
- Dùng hàng đợi mới hoặc bảo đảm hàng đợi cũ rỗng.
- Đặt lại nguồn.

Kết quả khoảng cách và cha của một BFS không tự có ý nghĩa cho lần chạy từ nguồn khác.

Nếu phải trả lời nhiều truy vấn khoảng cách:

- Nhiều đích, cùng một nguồn: chạy một BFS rồi đọc `dist[t]` cho từng đích.
- Nhiều nguồn xuất phát độc lập: không gộp chúng thành BFS đa nguồn nếu đề cần khoảng cách riêng cho từng nguồn.
- Nhiều truy vấn cùng một đích trên đồ thị có hướng: có thể chạy một BFS từ đích trên đồ thị đảo.

Đây là sự khác nhau về câu hỏi cần trả lời, không chỉ là cách tối ưu vòng lặp.

### 13.5. Nhầm “không tới được” với khoảng cách \(0\)

Không khởi tạo mọi khoảng cách bằng \(0\) rồi dùng \(0\) làm dấu chưa thăm, vì nguồn thật sự có khoảng cách \(0\).

Dùng \(-1\) cho chưa tới được; hoặc có mảng thăm riêng nếu cần một cách biểu diễn khác. Bảo đảm giá trị đánh dấu không trùng với khoảng cách hợp lệ.

### 13.6. Chỉ chạy từ một nguồn rồi cho rằng đã thăm toàn đồ thị

BFS từ `s` chỉ tới được các đỉnh có đường đi từ `s`.

Nếu mục tiêu là khoảng cách từ `s`, các đỉnh còn \(-1\) là một phần của đáp án. Không tự khởi động BFS ở chúng rồi gán khoảng cách \(0\), vì như vậy kết quả không còn là khoảng cách từ nguồn ban đầu.

Việc chạy BFS từ mỗi đỉnh chưa thăm phù hợp với một mục tiêu khác, chẳng hạn tìm các thành phần liên thông của đồ thị vô hướng.

### 13.7. Cố dùng cây BFS như toàn bộ đồ thị

Mảng cha chỉ lưu các cạnh được chọn lúc phát hiện đỉnh. Các cạnh khác vẫn tồn tại trong đồ thị gốc.

Vì vậy:

- Có thể dùng cây cha để dựng một đường đi ngắn nhất từ nguồn.
- Không thể chỉ giữ cây cha rồi trả lời mọi câu hỏi khoảng cách giữa hai đỉnh bất kỳ trong đồ thị gốc.
- Không suy ra số lượng đường đi ngắn nhất chỉ từ một cha của mỗi đỉnh.

Ví dụ ở mục 6, đỉnh \(3\) có thể đến từ \(1\) hoặc \(2\) bằng một đường ngắn nhất, nhưng `parent[3]` chỉ ghi một trong hai.

## 14. Tự tạo ca kiểm thử và đối chiếu kết quả

### 14.1. Các ca tối thiểu

| Ca kiểm thử | Kết quả hoặc tính chất cần kiểm tra |
|---|---|
| Một đỉnh, không cạnh, nguồn trùng đích | Khoảng cách \(0\), đường đi có một đỉnh |
| Hai đỉnh không nối nhau | Đích có khoảng cách \(-1\) |
| Một cạnh vô hướng, nguồn ở mỗi đầu | Cả hai chiều đều có khoảng cách \(1\) |
| Một cạnh có hướng, hỏi chiều ngược | Không tới được nếu không có cạnh khác |
| Đồ thị là một đường dài | Khoảng cách tăng \(0,1,2,\ldots\) |
| Đồ thị có chu trình | Không đưa một đỉnh vào hàng đợi nhiều lần |
| Có nhiều đường đi ngắn nhất | Khoảng cách giống nhau dù cha có thể khác |
| Có khuyên hoặc cạnh song song | Kết quả vẫn đúng, không lặp vô hạn |
| Lưới với vật cản | Chỉ đi qua các ô hợp lệ |
| Nhiều nguồn có vùng gặp nhau | Mỗi đỉnh nhận khoảng cách nhỏ nhất đến tập nguồn |

Không cần loại khuyên và cạnh song song chỉ để BFS đúng. Khuyên `u -> u` gặp một đỉnh đã phát hiện nên bị bỏ qua. Cạnh lặp chỉ tạo thêm bản ghi cần xét, đã được tính trong \(m\).

### 14.2. Ca không tới được

Đầu vào theo chương trình ở mục 8:

~~~text
4 1 0 3
0 1
~~~

Đầu ra:

~~~text
-1
~~~

Nếu chương trình in \(0\), nguyên nhân thường là giá trị khởi tạo hoặc thiếu kiểm tra không tới được. Nếu chương trình treo khi truy vết, hãy kiểm tra có truy vết từ một đỉnh có `parent == -1` hay không.

### 14.3. Ca nguồn trùng đích

~~~text
1 0 0 0
~~~

Đầu ra:

~~~text
0
0
~~~

Dòng đầu là số cạnh, dòng sau là dãy đỉnh. Không in khoảng cách \(1\) chỉ vì đường đi chứa một đỉnh.

### 14.4. Các điều kiện có thể kiểm tra trên kết quả BFS

Với nguồn \(s\), khi BFS đã chạy hết:

1. `dist[s] == 0`.
2. Mọi đỉnh có khoảng cách hữu hạn khác nguồn có cha là một đỉnh hợp lệ.
3. Với đỉnh tới được `v != s`, tồn tại cạnh `parent[v] -> v` và:
   \[
   \operatorname{dist}[v]=\operatorname{dist}[\operatorname{parent}[v]]+1.
   \]
4. Với cạnh có hướng `u -> v` mà `u` tới được:
   \[
   \operatorname{dist}[v]\le \operatorname{dist}[u]+1.
   \]
   Khi BFS đã hoàn tất, `v` cũng phải tới được.
5. Với cạnh vô hướng mà một đầu tới được, cả hai đầu tới được và:
   \[
   |\operatorname{dist}[u]-\operatorname{dist}[v]|\le 1.
   \]

Điều kiện thứ năm không có nghĩa mọi cạnh đều nối hai lớp khác nhau. Một đồ thị có tam giác có thể có cạnh nối hai đỉnh cùng lớp.

Để kiểm tra đường đi in ra:

- Đỉnh đầu là `s`, đỉnh cuối là `t`.
- Mỗi cặp liên tiếp có cạnh đúng chiều.
- Số cạnh bằng `dist[t]`.
- Nếu đề có yêu cầu phụ, kiểm tra thêm yêu cầu đó.

Một dãy đỉnh hợp lệ chưa chứng minh đó là đường ngắn nhất. Cần đối chiếu độ dài với khoảng cách tối ưu.

### 14.5. Đối chiếu bằng thuật toán khác trên dữ liệu nhỏ

Khi tự luyện, có thể tạo các đồ thị rất nhỏ rồi dùng một phương án khác làm đối chiếu, chẳng hạn:

- Floyd–Warshall với cạnh có độ dài \(1\).
- Duyệt đầy đủ các đường đi đơn trên đồ thị cực nhỏ rồi lấy độ dài nhỏ nhất.
- Tính tay cho các hình đặc biệt như đường thẳng, chu trình, ngôi sao.

Đối chiếu bằng một cách triển khai khác giúp phát hiện lỗi chung trong vòng lặp, chiều cạnh hoặc hệ chỉ số. Với nhiều đường đi ngắn nhất, nên so khoảng cách và tính hợp lệ của đường in ra; không yêu cầu mảng cha trùng tuyệt đối.

## 15. Từ kết quả chấm đến lỗi cần tìm

| Kết quả chấm | Câu hỏi kiểm tra cụ thể |
|---|---|
| Wrong Answer | Cạnh có hướng hay vô hướng? Có dùng sai mô hình trọng số không? |
| Wrong Answer ở ca nhỏ | Nguồn có khoảng cách \(0\) chưa? Đích không tới được được in thế nào? |
| Wrong Answer khi in đường đi | Có đảo dãy truy vết không? Có nhầm số đỉnh với số cạnh không? |
| Runtime Error | Có truy cập chỉ số \(-1\), vượt biên lưới, hoặc dùng `front()` khi hàng đợi rỗng không? |
| Time Limit Exceeded | Có dùng ma trận kề cho đồ thị lớn, quét lại toàn bộ cạnh, hoặc thêm đỉnh lặp không? |
| Memory Limit Exceeded | Có lưu ma trận \(n^2\), sao chép đồ thị, hoặc lưu toàn bộ đường đi trong mỗi phần tử hàng đợi không? |

Đặc biệt, đừng đưa cả một vector đường đi vào hàng đợi cho mỗi đỉnh chỉ để cuối cùng in một đường. Việc sao chép các tiền tố có thể tốn rất nhiều bộ nhớ và thời gian. Mảng cha lưu một số nguyên trên mỗi đỉnh là đủ.

Trước khi tối ưu chi tiết, xác minh ba điều nền tảng:

1. Trạng thái đã đủ thông tin.
2. Mỗi cạnh đúng là một bước có cùng chi phí.
3. Mỗi trạng thái được đánh dấu ngay khi đưa vào hàng đợi.

Nếu ba điều này sai, thay kiểu container hoặc bật tối ưu biên dịch không giải quyết được bản chất vấn đề.

## 16. Bài tập tự luyện

### Bài 1 — Khoảng cách trên đồ thị có hướng

Các cạnh:

~~~text
0 -> 1
0 -> 2
1 -> 3
2 -> 3
3 -> 4
4 -> 2
~~~

Nguồn \(0\).

1. Tìm khoảng cách đến các đỉnh \(0,1,2,3,4\).
2. Nếu đổi nguồn thành \(4\), những đỉnh nào không tới được?
3. Vì sao không được tự thêm cạnh ngược?

### Bài 2 — Đường đi có nhiều đáp án

Trong ví dụ ở mục 6, đổi thứ tự xét hàng xóm của \(0\) từ \([1,2]\) thành \([2,1]\).

1. Khoảng cách đến \(6\) có thay đổi không?
2. Mảng cha có thể thay đổi không?
3. Điều kiện nào đủ để công nhận một đường đi in ra là đúng?

### Bài 3 — Khoảng cách tới nguồn gần nhất

Trên đường thẳng gồm các đỉnh \(0\) đến \(8\), nối mỗi cặp liên tiếp. Có hai nguồn \(1\) và \(7\).

1. Tìm khoảng cách của cả chín đỉnh.
2. Đỉnh nào cách hai nguồn bằng nhau?
3. Nếu chỉ cần khoảng cách, có cần quy tắc chọn nguồn khi hòa không?

### Bài 4 — Nhận diện thuật toán

Chọn thuật toán cần xem xét cho từng tình huống:

1. Mỗi lần di chuyển sang ô kề tốn \(1\).
2. Mỗi cạnh có chi phí \(5\).
3. Một số cạnh tốn \(0\), số còn lại tốn \(1\).
4. Cạnh có chi phí \(1\), \(2\) hoặc \(10\).
5. Một bước đi có thể mất chi phí âm.

### Bài 5 — Mô hình trạng thái

Trong mê cung có một chìa khóa và một cửa chỉ mở khi đã lấy chìa khóa. Mỗi bước đi tốn \(1\).

1. Vì sao chỉ lưu `dist[r][c]` có thể sai?
2. Đề xuất trạng thái và số lượng trạng thái tối đa theo \(R,C\).
3. Thuật toán BFS còn phù hợp không?

## 17. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Khoảng cách từ \(0\):

~~~text
Đỉnh:        0 1 2 3 4
Khoảng cách: 0 1 1 2 3
~~~

Từ nguồn \(4\), có thể đi \(4\to2\to3\) rồi quay về \(4\), nên các đỉnh \(2,3,4\) tới được. Các đỉnh \(0,1\) không tới được.

Thêm cạnh ngược tạo các bước đi mà đề không cho phép và có thể biến các đỉnh không tới được thành tới được.

### Bài 2

Khoảng cách đến \(6\) vẫn bằng \(4\). Mảng cha có thể thay đổi vì \(2\) được xử lý trước \(1\).

Đường được công nhận phải bắt đầu tại \(0\), kết thúc tại \(6\), chỉ dùng cạnh hợp lệ và có đúng bốn cạnh. Nếu đề yêu cầu một đường bất kỳ, không cần trùng đường đã minh họa.

### Bài 3

~~~text
Đỉnh:        0 1 2 3 4 5 6 7 8
Khoảng cách: 1 0 1 2 3 2 1 0 1
~~~

Đỉnh \(4\) cách hai nguồn đều ba cạnh. Nếu chỉ cần khoảng cách, không cần chọn một nguồn đại diện. Nếu phải in nguồn, cần tuân theo quy tắc hòa mà đề yêu cầu.

### Bài 4

1. BFS.
2. BFS để đếm cạnh, rồi nhân kết quả với \(5\).
3. 0-1 BFS.
4. Dijkstra là một lựa chọn tổng quát vì trọng số không âm.
5. Cần phân tích thêm cấu trúc đồ thị, chu trình âm và yêu cầu của đề; BFS thông thường không xử lý tổng chi phí âm.

### Bài 5

Hai lần đứng cùng một ô nhưng khác trạng thái chìa khóa không có cùng tập bước đi hợp lệ ở các cửa. Cần phân biệt:

\[
(r,c,k),\qquad k\in\{0,1\}.
\]

Có tối đa \(2RC\) trạng thái trước khi loại vật cản và trạng thái không thể xuất hiện. Mỗi bước hợp lệ vẫn có chi phí một, nên BFS phù hợp trên đồ thị trạng thái này.

## 18. Quy trình áp dụng khi gặp đề mới

1. **Xác định mục tiêu:** ít cạnh, ít thao tác, hay tổng chi phí?
2. **Xác định trạng thái:** một đỉnh, một ô, hay một cấu hình có thêm thông tin?
3. **Xác định cạnh:** một thao tác hợp lệ đưa trạng thái nào sang trạng thái nào?
4. **Kiểm tra chi phí:** mọi cạnh có cùng chi phí hay không?
5. **Chọn nguồn:** một nguồn, nhiều nguồn đồng thời, hoặc nguồn trên đồ thị đảo?
6. **Chọn dữ liệu cần lưu:** chỉ khoảng cách, hay thêm cha và thao tác?
7. **Tính giới hạn:** số trạng thái, số cạnh chuyển, thời gian \(O(V+E)\), bộ nhớ \(O(V+E)\) nếu lưu toàn bộ cạnh.
8. **Cài đặt FIFO và đánh dấu lúc push.**
9. **Đối chiếu các ca biên:** nguồn trùng đích, không tới được, nhiều đường ngắn nhất và chiều cạnh.
10. **In đúng quy ước:** khoảng cách là số cạnh; đường đi là dãy đỉnh hoặc chuỗi thao tác theo yêu cầu.

BFS biến một mô hình “mỗi bước có cùng chi phí” thành các lớp khoảng cách rõ ràng. Khi mô hình, chiều cạnh và trạng thái đã đúng, lần phát hiện đầu tiên cho mỗi đỉnh chính là khoảng cách ngắn nhất cần tìm.
