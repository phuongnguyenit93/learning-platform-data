# Kiểm soát giá trị vô cùng, tràn số và đỉnh không thể tới

## 1. Đúng thuật toán vẫn có thể sai vì cách biểu diễn số

Một lời giải đường đi ngắn nhất có thể chọn đúng BFS, Dijkstra hay Bellman-Ford nhưng vẫn bị sai đáp án vì:

- Dùng `int` cho tổng trọng số quá lớn.
- Lấy giá trị đánh dấu “vô cùng” cộng với một cạnh âm.
- Chọn `INF` nhỏ hơn một khoảng cách hợp lệ.
- Cộng hai số rồi mới kiểm tra tràn.
- Dùng \(-1\) đồng thời cho không tới được và một khoảng cách âm hợp lệ.
- In một số rất nhỏ thay cho kết luận bị ảnh hưởng bởi chu trình âm.
- Khởi tạo nguồn sai hoặc truy vết một đỉnh không tới được.

Các lỗi này thường không lộ trên ví dụ nhỏ. Chúng xuất hiện ở đường dài, trọng số sát giới hạn, đồ thị không liên thông hoặc dữ liệu có cạnh âm.

Mục tiêu của bài học là xây dựng một quy ước nhất quán giữa:

1. Giá trị toán học cần biểu diễn.
2. Kiểu số và miền giá trị của chương trình.
3. Điều kiện trước phép cộng.
4. Quy tắc relax.
5. Cách phân loại và in kết quả.

Không có một hằng số `INF` phù hợp cho mọi bài. Phải chọn nó từ ràng buộc và cách thuật toán tạo các giá trị trung gian.

## 2. Ba trạng thái toán học cần phân biệt

Với nguồn \(s\), một đỉnh \(v\) có thể thuộc một trong ba trường hợp.

### 2.1. Không tới được: \(+\infty\)

Không tồn tại đường có hướng từ \(s\) tới \(v\). Khi ấy, khoảng cách được ký hiệu:

\[
\operatorname{dist}(s,v)=+\infty.
\]

Trong chương trình, ký hiệu này thường được thay bằng:

- Một hằng số `INF`.
- Một cờ `reachable[v]`.
- Hoặc kiểu có trạng thái rỗng, chẳng hạn `optional<long long>`.

Giá trị đánh dấu không phải một chi phí thực của hành trình. Không đem nó tham gia phép cộng như một số hữu hạn thông thường.

### 2.2. Có tối ưu hữu hạn

Tồn tại một chi phí nhỏ nhất cụ thể, có thể:

- Dương.
- Bằng \(0\).
- Âm nếu đồ thị cho phép cạnh âm.

Ví dụ chỉ có cạnh:

~~~text
0 --(-1)--> 1
~~~

Từ nguồn \(0\), khoảng cách tới \(1\) bằng \(-1\), hoàn toàn hữu hạn.

Vì vậy, \(-1\) không thể luôn được dùng làm dấu không tới được bên trong mọi thuật toán có trọng số âm.

### 2.3. Không có cận dưới hữu hạn: \(-\infty\)

Nếu từ nguồn đi tới được một chu trình âm và từ chu trình đi tới được \(v\), có thể lặp vòng âm để giảm tổng chi phí tới \(v\) tùy ý.

Khi ấy, không có một số nguyên hữu hạn nào là đáp án. Ký hiệu:

\[
\operatorname{dist}(s,v)=-\infty.
\]

Một giá trị như \(-10^{18}\) trong mảng chưa tự chứng minh \(-\infty\). Ngược lại, việc một đỉnh có khoảng cách âm không có nghĩa nó bị ảnh hưởng bởi chu trình âm.

Nếu bài có khả năng này, nên lưu kết luận riêng:

~~~cpp
vector<char> affected_by_negative_cycle(n, false);
~~~

Đừng tự gán mọi đỉnh bị ảnh hưởng thành một số âm đặc biệt rồi tiếp tục cộng trọng số từ số đó.

### 2.4. Bảng quy ước nên có trước khi cài đặt

| Trạng thái | Biểu diễn nội bộ minh họa | Đầu ra minh họa |
|---|---|---|
| Không tới được | `dist[v] == INF` | `UNREACHABLE` |
| Hữu hạn | Giá trị `dist[v]` trong miền hợp lệ | Số nguyên |
| Bị ảnh hưởng chu trình âm | Cờ riêng bằng `true` | `-INF` |

Đầu ra thật phải theo đề. Một số đề dùng \(-1\) cho không tới được dù trọng số không âm; một số dùng từ hoặc ký hiệu khác.

Không lấy định dạng in làm lý do để chọn một biểu diễn nội bộ mơ hồ. Có thể giữ cờ rõ ràng bên trong rồi chuyển sang đúng định dạng ở bước in.

## 3. Đọc ràng buộc để chọn kiểu số

### 3.1. Trọng số cạnh nhỏ không có nghĩa tổng cũng nhỏ

Giả sử:

\[
n=200\,000,\qquad 0\le w\le10^9.
\]

Một đường đơn có thể dùng \(n-1\) cạnh, nên tổng có thể tới:

\[
(n-1)\cdot10^9
=
199\,999\,000\,000\,000.
\]

Giá trị này lớn hơn nhiều so với giới hạn số nguyên có dấu 32 bit, khoảng \(2{,}147\cdot10^9\).

Cạnh riêng lẻ có thể vừa `int`, nhưng khoảng cách cần `long long` trên các môi trường thi đấu dùng kiểu này với ít nhất 64 bit.

Quy tắc thực hành:

- Chỉ số đỉnh thường có thể là `int` nếu \(n\) nằm trong miền đó.
- Trọng số và khoảng cách chọn theo ràng buộc riêng.
- Biến ứng viên `dist[u] + w` phải được tính bằng kiểu đủ rộng.

Không cần đổi tất cả biến thành `long long` để sửa một lỗi tổng trọng số; hãy xác định chính xác phép tính nào cần miền giá trị lớn.

### 3.2. Khi nào có cận \((n-1)W\)?

Nếu:

- Đang xét khoảng cách tối ưu hữu hạn.
- Mọi trọng số có độ lớn không quá \(W\).
- Mô hình cho phép loại các vòng không làm lợi chi phí.

thì có thể chọn một đường tối ưu không lặp đỉnh, dùng tối đa \(n-1\) cạnh. Do đó:

\[
|\operatorname{dist}(s,v)|\le(n-1)W.
\]

Với trọng số không âm, kết luận này trực tiếp áp dụng cho mọi đỉnh tới được.

Với đồ thị có cạnh âm, chỉ áp dụng cho các đỉnh có tối ưu hữu hạn. Các số tạm của Bellman-Ford trên vùng ảnh hưởng chu trình âm có thể giảm nhiều hơn cận này.

Với đồ thị trạng thái mở rộng, số đỉnh trong công thức là số **trạng thái** \(N'\), không nhất thiết là số địa điểm gốc \(n\).

### 3.3. Tính cận cũng có thể bị tràn

Lỗi:

~~~cpp
int n = 200000;
int W = 1000000000;
long long bound = (n - 1) * W;
~~~

Phép nhân bên phải được thực hiện bằng `int` trước, vì cả hai toán hạng là `int`. Việc gán kết quả vào `long long` diễn ra sau đó, không cứu được phép nhân đã tràn.

Cách đúng theo cận ví dụ:

~~~cpp
long long bound = 1LL * (n - 1) * W;
~~~

Ít nhất một toán hạng được nâng lên `long long` từ trước phép nhân.

Tương tự, `long long candidate = int_a + int_b;` vẫn có thể cộng bằng `int`. Nâng kiểu trước khi cộng nếu cần:

~~~cpp
long long candidate = 1LL * int_a + int_b;
~~~

Nếu tích hoặc tổng thật sự vượt cả `long long`, phép nâng kiểu này vẫn không đủ. Cần một cách biểu diễn hoặc phép tính rộng hơn.

## 4. Chọn `INF`: một dấu không trùng với đáp án hợp lệ

### 4.1. `INF` cần lớn hơn mọi khoảng cách hữu hạn sẽ được lưu

Giả sử chứng minh được:

\[
0\le\operatorname{dist}(s,v)\le B
\]

cho mọi khoảng cách hữu hạn trong bài. Có thể chọn:

\[
\mathrm{INF}>B,
\]

miễn là các phép tính cần thiết vẫn không vượt miền kiểu số.

Ví dụ \(B<2\cdot10^{17}\), có thể chọn:

~~~cpp
const long long INF = 4'000'000'000'000'000'000LL;
~~~

Hằng số này nằm trong miền số nguyên có dấu 64 bit. Nó chỉ an toàn vì đã có cận và cách kiểm soát phép cộng phù hợp; bản thân số \(4\cdot10^{18}\) không phải một bảo đảm dùng được cho mọi đề.

### 4.2. `INF` quá nhỏ biến đường hợp lệ thành không tới được

Giả sử chọn:

~~~cpp
const long long INF = 1'000'000'000LL;
~~~

nhưng có một đường duy nhất đến \(v\) chi phí \(1{,}5\cdot10^9\).

Ban đầu `dist[v] = INF`. Điều kiện:

~~~cpp
candidate < dist[v]
~~~

không chấp nhận \(1{,}5\cdot10^9\), vì nó lớn hơn \(10^9\). Cuối cùng chương trình in không tới được dù có đường.

Đây là lỗi chọn miền biểu diễn, không phải lỗi của Dijkstra hay Bellman-Ford.

### 4.3. Khoảng cách bằng đúng `INF` cũng gây xung đột

Nếu có đường hợp lệ chi phí đúng bằng giá trị đánh dấu, không thể phân biệt bằng phép so:

~~~cpp
dist[v] == INF
~~~

Nếu dùng sentinel, phải chứng minh **không có khoảng cách hữu hạn hợp lệ bằng sentinel**. Điều kiện \(\mathrm{INF}>B\) giải quyết xung đột đó.

Nếu cần biểu diễn toàn bộ miền của kiểu số, dùng cờ tới được riêng hoặc `optional` thay vì chiếm một giá trị để đánh dấu.

### 4.4. `numeric_limits<long long>::max() / 4` là một lựa chọn, không phải định lý

Cách viết:

~~~cpp
const long long INF = numeric_limits<long long>::max() / 4;
~~~

tạo một khoảng dự phòng so với giới hạn kiểu số. Nhưng cần kiểm tra:

- Mọi khoảng cách hợp lệ có nhỏ hơn `INF` không?
- Trọng số cộng thêm có vừa phần dự phòng không?
- Có phép cộng hai khoảng cách hoặc nhân số lần đi không?
- Có giá trị tạm âm giảm qua nhiều lượt không?

Ví dụ một cạnh duy nhất trọng số \(3\cdot10^{18}\) có thể vừa `long long` trên môi trường 64 bit, nhưng lớn hơn `LLONG_MAX / 4`. Nếu chọn sentinel đó mà không kiểm tra ràng buộc, vẫn sai.

Khoảng dự phòng hỗ trợ phép tính sau khi có cận; nó không thay thế việc đọc cận.

### 4.5. Dùng literal nguyên rõ ràng

Ưu tiên:

~~~cpp
const long long INF = 4'000'000'000'000'000'000LL;
~~~

hoặc biểu thức nguyên đã được kiểm tra.

Các dạng như `1e18` là literal số thực, dù trông giống một số nguyên trong toán học. Một số giá trị cụ thể có thể chuyển được chính xác, nhưng dựa vào chuyển đổi số thực không cần thiết dễ làm quy ước kiểu số kém rõ ràng.

Đặc biệt, `1e18 + 7` được tính theo số thực trước nếu viết nguyên như vậy; ở độ lớn đó, số thực thông thường có thể không phân biệt được mọi số nguyên liên tiếp. Dùng hằng nguyên có hậu tố phù hợp cho dữ liệu khoảng cách nguyên.

## 5. Không cộng từ giá trị đánh dấu

### 5.1. Cạnh âm có thể tạo khoảng cách giả từ `INF`

Giả sử dùng `INF = 10^18` và có cạnh:

~~~text
u -> v, trọng số -5
~~~

Nguồn không tới được \(u\), nên `dist[u] == INF`. Nếu vẫn tính:

\[
\mathrm{INF}-5<\mathrm{INF},
\]

chương trình sẽ gán `dist[v] = INF - 5` và coi \(v\) đã tới được.

Không có tràn số trong ví dụ này. Kết quả vẫn sai vì phép cộng từ một ký hiệu không tới được đã bị hiểu như chi phí hành trình thật.

Cần:

~~~cpp
if (dist[u] == INF) {
    continue;
}
// Chỉ sau đây mới tính dist[u] + w.
~~~

Quy tắc này áp dụng cho Bellman-Ford, quy hoạch động theo lớp và các phép ghép đường đi khác.

### 5.2. Ghép hai đường phải kiểm tra cả hai phía

Trong Floyd–Warshall:

\[
D[i][j]
=
\min(D[i][j],D[i][k]+D[k][j]).
\]

Chỉ được ghép nếu cả hai đoạn tồn tại:

~~~cpp
if (d[i][k] == INF || d[k][j] == INF) {
    continue;
}
~~~

Nếu một đoạn không tồn tại, không có hành trình đi qua \(k\) để làm chứng cho ứng viên. Một cạnh âm ở đoạn còn lại không được phép “kéo vô cùng xuống” thành đường hữu hạn.

### 5.3. Không nhân hay trừ giá trị đánh dấu như số thật

Tương tự, đừng làm trực tiếp:

~~~cpp
long long price = dist[t] * unit_cost;
long long saving = limit - dist[t];
~~~

trước khi kiểm tra `t` tới được.

Một số đánh dấu có thể khiến phép nhân tràn hoặc tạo một số trông hợp lệ nhưng vô nghĩa. Phân loại trạng thái trước, rồi mới tính toán trên khoảng cách hữu hạn.

## 6. Kiểm tra tràn trước phép cộng

### 6.1. Cộng rồi mới kiểm tra là quá muộn

Không dùng:

~~~cpp
long long c = a + b;
if (c < a) {
    // Cố phát hiện tràn.
}
~~~

cho số nguyên có dấu tổng quát.

Trong C++, nếu tổng số nguyên có dấu vượt miền kiểu số, phép tính đã có hành vi không xác định. Không thể dựa vào kết quả sau đó như một phép “quay vòng” chắc chắn.

Điều kiện `c < a` còn sai về logic khi `b` âm: tổng nhỏ hơn `a` là bình thường, không phải dấu hiệu tràn.

### 6.2. Hàm cộng có kiểm tra cho `long long`

Với hai số hữu hạn:

- Nếu \(b>0\), tổng vượt trên khi \(a>\mathrm{MAX}-b\).
- Nếu \(b<0\), tổng vượt dưới khi \(a<\mathrm{MIN}-b\).

Kiểm tra trước khi cộng:

~~~cpp
#include <limits>
using namespace std;

bool checked_add(long long a, long long b, long long& result) {
    const long long hi = numeric_limits<long long>::max();
    const long long lo = numeric_limits<long long>::min();

    if (b > 0 && a > hi - b) {
        return false;
    }
    if (b < 0 && a < lo - b) {
        return false;
    }

    result = a + b;
    return true;
}
~~~

Các biểu thức `hi - b` trong nhánh \(b>0\) và `lo - b` trong nhánh \(b<0\) tự nằm trong miền kiểu số. Chúng không thực hiện phép cộng nguy hiểm trước.

Khi hàm trả `false`, không sử dụng `result` như một tổng hợp lệ.

Một số ví dụ:

| \(a\) | \(b\) | Kết quả |
|---|---|---|
| \(5\) | \(8\) | Thành công, tổng \(13\) |
| \(-5\) | \(8\) | Thành công, tổng \(3\) |
| `LLONG_MAX` | \(1\) | Không biểu diễn được |
| `LLONG_MIN` | \(-1\) | Không biểu diễn được |
| `LLONG_MIN` | \(0\) | Thành công, giữ nguyên giá trị nhỏ nhất |

Hàm chỉ kiểm tra miền số của hai toán hạng hữu hạn. Nếu `a` là sentinel `INF` về mặt ngữ nghĩa, vẫn phải kiểm tra không tới được trước. Hàm không tự biết giá trị nào là ký hiệu.

### 6.3. Không biến lỗi biểu diễn thành “không tới được”

Nếu phép cộng vượt kiểu số, kết luận trực tiếp “bỏ cạnh, xem như không có đường” có thể sai.

Ví dụ một hành trình có một đoạn chi phí lớn vượt kiểu đang dùng, sau đó đi qua cạnh âm rất lớn để trở lại một tổng hữu hạn. Bỏ ứng viên ở đoạn đầu có thể làm mất hành trình hợp lệ.

Cần xác định:

- Ràng buộc có bảo đảm mọi số cần tính nằm trong miền đã chọn không?
- Có thể dùng kiểu rộng hơn cho trung gian không?
- Có một quy tắc cắt ngưỡng được chứng minh cho bài cụ thể không?

Nếu không có bảo đảm, đó là vấn đề thiếu miền biểu diễn, không phải trạng thái không tới được.

### 6.4. Trường hợp không âm cho phép cắt ngưỡng có chứng minh

Với Dijkstra trên cạnh không âm, nếu đã chọn `INF` lớn hơn mọi khoảng cách tối ưu hữu hạn cần biểu diễn, có thể không lưu những ứng viên lớn hơn hoặc bằng `INF`.

Một cách tính theo ngưỡng:

~~~cpp
// Giả sử 0 <= d < INF và w >= 0.
if (w >= INF - d) {
    // d + w >= INF: không tạo ứng viên hữu hạn dưới ngưỡng.
    continue;
}
long long candidate = d + w;
~~~

Phép trừ `INF - d` an toàn dưới các giả thiết này. Sau điều kiện, tổng nhỏ hơn `INF` nên cũng nằm trong miền nếu `INF` hợp lệ.

Nhưng cách cắt này chỉ đúng khi cận và mô hình đã được chứng minh. Nếu có đáp án hợp lệ bằng hoặc lớn hơn `INF`, chương trình sẽ báo sai. Nếu còn cạnh âm phía sau, việc cắt một tiền tố lớn có thể mất một đường tốt.

Không sao chép quy tắc cắt ngưỡng của Dijkstra sang Bellman-Ford tổng quát.

### 6.5. Kiểu trung gian rộng hơn

Một số môi trường C++ thi đấu hỗ trợ `__int128` như phần mở rộng của trình biên dịch. Khi được hỗ trợ:

~~~cpp
__int128 candidate = static_cast<__int128>(dist[u]) + w;
~~~

cho phép cộng hai số 64 bit trong một miền rộng hơn rồi kiểm tra trước khi thu hẹp.

Cần nhớ:

- `__int128` không thuộc kiểu số nguyên chuẩn của C++17 trên mọi trình biên dịch.
- Đọc, in và chuyển về `long long` cần xử lý phù hợp.
- Nếu dùng sentinel, vẫn phải kiểm tra không tới được trước.
- Kiểu rộng hơn không thay thế việc hiểu giá trị vô cùng và chu trình âm.

Hàm `checked_add` ở trên dùng được với C++ chuẩn cho `long long`; chọn phương án theo môi trường của đề.

## 7. Dijkstra hoàn chỉnh với quy ước số có chứng minh

### 7.1. Bài toán và ràng buộc minh họa

Đồ thị có hướng, một nguồn \(s\). In khoảng cách tới mọi đỉnh hoặc `UNREACHABLE`.

Đầu vào:

~~~text
n m s
u1 v1 w1
...
um vm wm
~~~

Giả sử:

- \(1\le n\le200\,000\).
- \(0\le m\le300\,000\).
- \(0\le w_i\le10^{12}\).
- Đỉnh từ \(0\) đến \(n-1\).
- Đầu vào hợp lệ.

Khoảng cách hữu hạn có thể chọn bằng một đường đơn, nên:

\[
0\le d[v]\le(n-1)10^{12}<2\cdot10^{17}.
\]

Khi lấy một bản ghi đúng khỏi Dijkstra, khoảng cách của nó là tối ưu. Nối thêm một cạnh tạo ứng viên không vượt cận thô:

\[
n10^{12}\le2\cdot10^{17}.
\]

Do đó, với ràng buộc này:

- `long long` trên môi trường có miền số nguyên có dấu ít nhất 64 bit đủ dùng.
- `INF = 4 * 10^18` lớn hơn mọi khoảng cách hữu hạn và ứng viên cần thiết.
- Không có phép cộng hợp lệ nào chạm giới hạn của kiểu số.

### 7.2. Mã nguồn C++17

~~~cpp
#include <functional>
#include <iostream>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

struct Edge {
    int to;
    long long weight;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, s;
    cin >> n >> m >> s;

    vector<vector<Edge>> adj(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        adj[u].push_back({v, w});
    }

    const long long INF = 4'000'000'000'000'000'000LL;
    vector<long long> dist(n, INF);
    vector<int> parent(n, -1);

    using Item = pair<long long, int>;
    priority_queue<Item, vector<Item>, greater<Item>> pq;

    dist[s] = 0;
    parent[s] = s;
    pq.push({0, s});

    while (!pq.empty()) {
        auto [d, u] = pq.top();
        pq.pop();

        if (d != dist[u]) {
            continue;
        }

        // d là hữu hạn: chỉ đỉnh được cải thiện mới được push.
        for (const Edge& e : adj[u]) {
            // Cắt theo INF trong mô hình trọng số không âm.
            // Với ràng buộc đã chứng minh, nhánh này không cần thiết
            // cho ứng viên tối ưu nhưng giữ quy tắc phép cộng rõ ràng.
            if (e.weight >= INF - d) {
                continue;
            }

            long long candidate = d + e.weight;
            if (candidate < dist[e.to]) {
                dist[e.to] = candidate;
                parent[e.to] = u;
                pq.push({candidate, e.to});
            }
        }
    }

    for (int v = 0; v < n; ++v) {
        if (dist[v] == INF) {
            cout << "UNREACHABLE\n";
        } else {
            cout << dist[v] << '\n';
        }
    }

    return 0;
}
~~~

Mã này không đẩy mọi đỉnh vào heap từ đầu với khoảng cách `INF`. Chỉ nguồn và các đỉnh vừa được cải thiện hữu hạn mới được đưa vào heap. Vì thế biến `d` của một bản ghi đúng không mang giá trị đánh dấu.

Mảng `parent` phục vụ truy vết nếu cần; bài chỉ in khoảng cách có thể bỏ nó để giảm bộ nhớ.

Không dùng chương trình này cho trọng số âm. Điều kiện không âm là nền tảng của Dijkstra và của lập luận cắt ngưỡng.

### 7.3. Ví dụ có khoảng cách vượt 32 bit và đỉnh không tới được

~~~text
6 5 0
0 1 1000000000000
1 2 1000000000000
1 1 0
2 3 0
4 5 7
~~~

Đầu ra:

~~~text
0
1000000000000
2000000000000
2000000000000
UNREACHABLE
UNREACHABLE
~~~

Hai đỉnh \(4,5\) có cạnh nối nhau nhưng vẫn không tới được từ nguồn \(0\). Việc một đỉnh xuất hiện trong đầu vào không có nghĩa nó có khoảng cách hữu hạn từ nguồn đang xét.

Nếu cần đồ thị vô hướng, thêm cung ngược với cùng trọng số khi đọc. Không tự thêm cung ngược cho dữ liệu có hướng.

## 8. Biểu diễn không tới được bằng cờ hoặc `optional`

### 8.1. Khi không muốn chiếm một giá trị số

Nếu muốn cho phép mọi giá trị `long long`, kể cả giá trị lớn nhất, một sentinel cùng kiểu không còn chỗ riêng để đánh dấu.

Có thể tách:

~~~cpp
vector<char> reachable(n, false);
vector<long long> dist(n, 0);

reachable[s] = true;
dist[s] = 0;
~~~

Giá trị `dist[v]` chỉ có ý nghĩa khi `reachable[v]` bằng `true`.

Khi relax:

~~~cpp
if (!reachable[u]) {
    continue;
}

long long candidate;
if (!checked_add(dist[u], w, candidate)) {
    // Miền số không đủ cho phép tính đang xét.
    // Cần xử lý theo bảo đảm của bài, không coi là không tới được.
}

if (!reachable[v] || candidate < dist[v]) {
    reachable[v] = true;
    dist[v] = candidate;
}
~~~

Trong mã thật, nhánh cộng thất bại phải kết thúc hoặc chuyển sang cơ chế số phù hợp; không được rơi tiếp xuống điều kiện dùng `candidate`. Ví dụ có thể báo lỗi nội bộ khi dữ liệu vi phạm cận mà chương trình đã giả định.

### 8.2. Dùng `optional<long long>` trong C++17

Một cách khác:

~~~cpp
#include <optional>
#include <stdexcept>
#include <vector>
using namespace std;

vector<optional<long long>> dist(n);
dist[s] = 0;

// Minh họa một phép relax, với checked_add đã định nghĩa.
if (dist[u].has_value()) {
    long long candidate;
    if (!checked_add(*dist[u], w, candidate)) {
        throw overflow_error("Path cost does not fit in long long");
    }

    if (!dist[v].has_value() || candidate < *dist[v]) {
        dist[v] = candidate;
    }
}
~~~

`nullopt` biểu diễn chưa tới được. Một khoảng cách bằng \(0\) vẫn là một giá trị tồn tại, không phải trạng thái rỗng.

Ví dụ:

~~~cpp
dist[s] = 0;
if (dist[s].has_value()) {
    // Vẫn vào nhánh này dù giá trị số bằng 0.
}
~~~

Cách này loại xung đột sentinel nhưng không làm phép cộng có miền vô hạn. Hai giá trị hợp lệ 64 bit vẫn có thể có tổng vượt 64 bit.

Nhánh ném ngoại lệ ở ví dụ là cách thể hiện rõ “giả thiết biểu diễn không còn đủ”, không phải một định dạng đáp án cho hệ thống chấm. Với lời giải thi đấu, hãy chọn cận và kiểu để nhánh lỗi không xảy ra trên mọi đầu vào hợp lệ, hoặc thiết kế cách số học khác mà đề yêu cầu.

### 8.3. Chọn cách nào?

| Cách biểu diễn | Ưu điểm | Điều kiện cần kiểm soát |
|---|---|---|
| Sentinel `INF` | Ngắn, quen thuộc, thuận tiện lấy min | Phải nằm ngoài miền khoảng cách hữu hạn hợp lệ |
| Cờ tới được riêng | Tách rõ trạng thái và số | Không đọc số khi cờ chưa đúng |
| `optional` | Trạng thái rỗng thể hiện trong kiểu dữ liệu | Vẫn cần kiểm tra phép tính và tính bộ nhớ thực tế |
| Cờ ảnh hưởng âm bổ sung | Phân biệt hữu hạn và \(-\infty\) | Cần thuật toán xác định đúng vùng ảnh hưởng |

Không cần dùng mọi cách cùng lúc. Chọn một quy ước đơn giản và giữ nhất quán qua khởi tạo, relax, truy vết và đầu ra.

## 9. Bellman-Ford: số tạm có thể lớn hơn cận của đáp án hữu hạn

### 9.1. Cận đường đơn không đủ cho vùng chu trình âm

Nếu đồ thị có chu trình âm tới được, Bellman-Ford có thể tiếp tục giảm số tạm sau mỗi lượt. Số đang lưu không phải một khoảng cách tối ưu hữu hạn.

Ví dụ một khuyên trọng số \(-W\). Mỗi lần relax khuyên lại giảm \(W\). Nếu có nhiều cạnh âm được xét nối tiếp trong một lượt, bản cập nhật tại chỗ có thể giảm qua nhiều cạnh ngay trong lượt đó.

Vì vậy, không chỉ chọn kiểu bằng cách tính \((n-1)W\) rồi cho rằng mọi phép tính của Bellman-Ford đều nằm trong cận đó.

### 9.2. Cận thô theo số lần xét cạnh

Với một lần chạy có \(P\) lượt cập nhật, mỗi lượt xét \(m\) cạnh:

- Mỗi giá trị hữu hạn có một hành trình làm chứng.
- Một phép relax nối thêm một cạnh vào một hành trình đã có.
- Qua \(Pm\) lần xét, có thể lấy cận thô \(Pm\) cho số cạnh của hành trình làm chứng được tạo theo chuỗi cập nhật.
- Một ứng viên bổ sung có thể nối thêm một cạnh.

Do đó, một cận số thô có thể dựa vào:

\[
(Pm+1)W.
\]

Đây là cận dư phục vụ kiểu số, không phải độ dài đường tối ưu mà Bellman-Ford cần tìm.

Ví dụ:

\[
n\le2\,500,\quad m\le5\,000,\quad |w|\le10^9,
\]

chạy không quá \(n\) lượt cập nhật thì độ lớn theo cận thô ở mức khoảng:

\[
nmW=1{,}25\cdot10^{16},
\]

cộng thêm phần dự phòng cho ứng viên nếu có. `long long` đủ trên môi trường 64 bit.

Nếu \(n,m,W\) khác, tính lại cả phép nhân tạo cận và số lượt thực sự sử dụng.

### 9.3. Không lấy một ngưỡng âm tùy ý để thay chu trình âm

Cách viết:

~~~cpp
dist[v] = max(NEG_LIMIT, candidate);
~~~

có thể dừng sự giảm ở mức `NEG_LIMIT`. Nếu thuật toán phát hiện chu trình âm dựa vào “còn relax được sau \(n-1\) lượt hay không”, bão hòa có thể che mất dấu hiệu cần tìm.

Cũng không tự suy ra rằng một số chạm ngưỡng âm là \(-\infty\): ngưỡng đó chỉ là lựa chọn kỹ thuật, không phải chứng minh tồn tại chu trình âm.

Cách làm rõ ràng hơn:

1. Chọn miền số đủ cho toàn bộ các lượt theo ràng buộc.
2. Chạy relax bình thường.
3. Phát hiện các đỉnh còn có thể cải thiện sau số lượt chuẩn.
4. Lan ảnh hưởng theo cạnh đi ra.
5. Lưu kết luận bằng một cờ riêng.

Đừng dùng số “rất âm” như một sự thay thế không được chứng minh cho toàn bộ quá trình đó.

### 9.4. Không tới được và ảnh hưởng âm phải được xét theo nguồn

Một chu trình âm trong thành phần không tới được từ nguồn vẫn không tạo khoảng cách hữu hạn hay \(-\infty\) từ nguồn đó.

Khi relax và khi tìm hạt giống ảnh hưởng, kiểm tra `dist[u] != INF`. Nếu khởi tạo mọi đỉnh bằng \(0\), ta đang xét một bài khác: phát hiện chu trình âm toàn cục như từ một siêu nguồn.

Tương tự, một đỉnh phía trước chu trình không tự bị ảnh hưởng nếu chu trình không có đường quay về nó. Cờ ảnh hưởng lan theo cạnh đi ra từ vùng âm, không theo cạnh ngược một cách tùy ý.

## 10. Floyd–Warshall: kiểm tra cả tồn tại đường và phép ghép

### 10.1. Khởi tạo đúng

Với ma trận khoảng cách:

~~~cpp
vector<vector<long long>> d(n, vector<long long>(n, INF));

for (int i = 0; i < n; ++i) {
    d[i][i] = 0;
}

for (const EdgeRecord& e : edges) {
    d[e.from][e.to] = min(d[e.from][e.to], e.weight);
}
~~~

`EdgeRecord` ở đây là cấu trúc đầu vào có `from`, `to`, `weight`.

Các điểm quan trọng:

- Đường rỗng từ một đỉnh tới chính nó có chi phí \(0\).
- Cạnh song song lấy trọng số nhỏ nhất khi khởi tạo ma trận.
- Một khuyên âm phải giữ giá trị âm sau phép min, không bị ghi đè thành \(0\) sau đó.
- Với đồ thị vô hướng, cập nhật cả hai chiều theo đề.

### 10.2. Đoạn ghép có kiểm tra

~~~cpp
#include <stdexcept>

// checked_add là hàm đã định nghĩa ở mục 6.
for (int k = 0; k < n; ++k) {
    for (int i = 0; i < n; ++i) {
        if (d[i][k] == INF) {
            continue;
        }

        for (int j = 0; j < n; ++j) {
            if (d[k][j] == INF) {
                continue;
            }

            long long candidate;
            if (!checked_add(d[i][k], d[k][j], candidate)) {
                throw overflow_error("Floyd-Warshall sum is out of range");
            }

            if (candidate < d[i][j]) {
                d[i][j] = candidate;
            }
        }
    }
}
~~~

Đoạn này giả sử sentinel không trùng giá trị hữu hạn và miền `long long` đủ cho các số trung gian của dữ liệu hợp lệ. Nhánh lỗi thể hiện vi phạm miền biểu diễn, không có nghĩa là cặp đỉnh không tới được.

Khi không có chu trình âm và \(|w|\le W\), các khoảng cách hữu hạn với tập đỉnh trung gian bị giới hạn cũng có thể chọn bằng đường đơn. Có thể xây cận cho từng toán hạng và tổng của hai toán hạng từ đó.

Nếu có chu trình âm, các số tạm trong Floyd–Warshall cập nhật tại chỗ có thể giảm rất mạnh. Không áp cận số tạm \((n-1)W\), hoặc cận của Bellman-Ford, sang Floyd–Warshall mà không có chứng minh tương ứng.

### 10.3. Phân loại cặp đỉnh bị ảnh hưởng âm

Sau khi xác định các đỉnh \(k\) thuộc vùng có chu trình âm qua điều kiện \(d[k][k]<0\), một cặp \((i,j)\) bị ảnh hưởng nếu:

\[
i\leadsto k,\quad d[k][k]<0,\quad k\leadsto j.
\]

Có thể dùng ma trận khả năng đi tới riêng để giữ quan hệ tồn tại đường rõ ràng.

Chỉ sau bước phân loại, mới quyết định cặp \((i,j)\) là:

- Không tới được.
- Có khoảng cách hữu hạn.
- Không có cận dưới hữu hạn.

Không in các số tạm đã giảm ở vùng âm như đáp án khoảng cách. Đồng thời, thuật toán số phải được bảo đảm không tràn trong quá trình đi tới kết luận đó.

## 11. Truy vết và đầu ra ở các trạng thái biên

### 11.1. Không truy vết đỉnh không tới được

Mảng cha thường khởi tạo bằng \(-1\):

~~~cpp
vector<int> parent(n, -1);
~~~

Nếu `t` không tới được, `parent[t]` có thể vẫn bằng \(-1\). Đi tiếp bằng `parent[-1]` là truy cập sai chỉ số.

Trước khi truy vết:

~~~cpp
if (dist[t] == INF) {
    // In theo quy ước không tới được của đề.
} else {
    // Mới dựng đường đi.
}
~~~

Nếu có cờ ảnh hưởng chu trình âm, cũng phải loại trường hợp đó khỏi việc dựng một đường tối ưu hữu hạn.

### 11.2. Nguồn trùng đích

Với trọng số không âm, khoảng cách từ nguồn tới chính nó bằng \(0\). Đường đi có một đỉnh nhưng không có cạnh.

Với chu trình âm quay lại được nguồn, nguồn có thể bị ảnh hưởng và không còn tối ưu hữu hạn. Không áp dụng kết luận “luôn bằng \(0\)” ngoài các điều kiện thích hợp.

Với ràng buộc trạng thái như bắt buộc dùng kỹ năng hoặc đúng số bước, việc cùng đỉnh gốc cũng chưa chắc cùng trạng thái đích hợp lệ.

### 11.3. So sánh chính xác với sentinel hay dùng ngưỡng?

Nếu quy ước là:

- Đỉnh chưa tới được giữ đúng `INF`.
- Mọi khoảng cách hữu hạn nhỏ hơn `INF`.
- Không có bão hòa hoặc phép gán khác làm biến đổi sentinel.

thì kiểm tra:

~~~cpp
dist[v] == INF
~~~

là rõ ràng.

Không tùy ý đổi thành:

~~~cpp
dist[v] >= INF / 2
~~~

vì một khoảng cách hữu hạn hợp lệ có thể nằm giữa `INF/2` và `INF` nếu cận cho phép. Kiểm tra bằng ngưỡng chỉ đúng khi đã chứng minh mọi số hữu hạn nằm dưới ngưỡng đó.

### 11.4. Thứ tự ưu tiên khi in

Với một bài một nguồn có cờ ảnh hưởng âm, có thể dùng:

~~~cpp
if (dist[v] == INF) {
    cout << "UNREACHABLE\n";
} else if (affected[v]) {
    cout << "-INF\n";
} else {
    cout << dist[v] << '\n';
}
~~~

Cần có bất biến rằng `affected[v]` chỉ đúng cho đỉnh tới được từ nguồn. Nếu bất biến bị vi phạm, sửa bước phát hiện và lan ảnh hưởng, không chỉ thay thứ tự các nhánh in để che lỗi.

## 12. Những chi tiết C++ dễ làm hỏng quy ước số

### 12.1. Khởi tạo toàn bộ khoảng cách bằng \(0\)

Mảng toàn cục thường được khởi tạo bằng \(0\). Nếu quên đặt `INF` cho các đỉnh khác nguồn, chương trình có thể coi mọi đỉnh đã có chi phí \(0\).

Khởi tạo rõ ràng:

~~~cpp
vector<long long> dist(n, INF);
dist[s] = 0;
~~~

Ngoại lệ như khởi tạo tất cả bằng \(0\) để tìm chu trình âm toàn cục phải có mục đích riêng và được giải thích. Không xem đó là khởi tạo mặc định cho bài đường đi từ một nguồn.

### 12.2. `memset` điền theo byte

Lệnh:

~~~cpp
memset(dist, value, sizeof(dist));
~~~

không có nghĩa mỗi phần tử số nguyên nhận đúng giá trị nguyên `value`. Nó điền một mẫu byte lặp lại.

Ví dụ đặt byte `0x3f` tạo ra một số nguyên có nhiều byte `0x3f`, không trực tiếp tạo giá trị toán học mà người viết tưởng tượng.

Với vector, ưu tiên:

~~~cpp
vector<long long> dist(n, INF);
~~~

hoặc:

~~~cpp
fill(dist.begin(), dist.end(), INF);
~~~

Với mảng tĩnh, có thể dùng `fill` trên phạm vi đúng. Cách đó làm quy ước sentinel thể hiện bằng giá trị số rõ ràng.

### 12.3. Literal dịch bit phải có kiểu đúng

Biểu thức:

~~~cpp
1 << 60
~~~

thường bắt đầu từ toán hạng `int`. Dịch một giá trị 32 bit quá số bit của kiểu là không hợp lệ.

Nếu muốn dùng một lũy thừa hai vừa miền `long long`, cần kiểu phù hợp từ đầu, chẳng hạn:

~~~cpp
const long long INF = 1LL << 60;
~~~

Nhưng \(2^{60}\) chỉ khoảng \(1{,}15\cdot10^{18}\). Nó vẫn có thể quá nhỏ cho một đề cụ thể. Việc literal hợp lệ không chứng minh sentinel đủ lớn.

Không dịch vào một giá trị không biểu diễn được trong kiểu có dấu rồi dựa vào nó như một phép tạo vô cùng.

### 12.4. Trộn số có dấu và không dấu

Đổi khoảng cách sang `unsigned long long` không phải một cách chung để “chữa tràn”:

- Trọng số âm không còn biểu diễn trực tiếp.
- Phép trừ có thể quay vòng theo miền không dấu.
- So sánh trộn dấu dễ cho kết quả khác dự đoán.

Đường đi có chi phí không âm vẫn cần một quy ước sentinel và cận hợp lệ. Dùng kiểu không dấu chỉ khi phù hợp dữ liệu và đã kiểm tra toàn bộ phép tính, không phải để che một lỗi số học có dấu.

Chỉ số container có thể dùng `size_t`, trong khi khoảng cách dùng `long long`; không cần ép hai vai trò vào cùng một kiểu.

### 12.5. Lấy trị tuyệt đối cũng có thể tràn

Giá trị nhỏ nhất của kiểu số nguyên có dấu có độ lớn lớn hơn giá trị dương lớn nhất một đơn vị trên biểu diễn 64 bit thông dụng. Vì vậy, phép:

~~~cpp
-LLONG_MIN
~~~

không biểu diễn được bằng `long long`. Tương tự, không dựa vào `abs` của giá trị nhỏ nhất để tạo một số dương hợp lệ cùng kiểu.

Nếu cần tính \(|w|\) để xây cận, dùng ràng buộc toán học của đề hoặc một miền rộng hơn thay vì lấy trị tuyệt đối của một số có thể nằm ở cực dưới.

Biểu thức `abs(a - b)` cũng có thể tràn ngay ở phép trừ trước khi `abs` được gọi.

### 12.6. Heap và biến trung gian cũng phải giữ đủ độ rộng

Dù `dist` là `long long`, chương trình vẫn sai nếu hàng đợi ưu tiên lưu chi phí bằng `int`:

~~~cpp
priority_queue<pair<int, int>> pq; // Không phù hợp chi phí lớn.
~~~

Phải dùng kiểu đủ rộng cho trường khoảng cách, như:

~~~cpp
using Item = pair<long long, int>;
~~~

Khi lấy phần tử ra, tránh gán trường khoảng cách vào một biến `int`.

Kiểm tra toàn bộ đường đi của dữ liệu số: đọc đầu vào, mảng, ứng viên, heap, hàm trả về và đầu ra. Chỉ đổi một mảng chưa chắc sửa hết lỗi thu hẹp kiểu.

### 12.7. Số thực không phải cách chung để giữ chính xác tổng nguyên lớn

`double` có miền độ lớn lớn, nhưng không giữ chính xác mọi số nguyên 64 bit. Hai tổng nguyên khác nhau có thể bị làm tròn thành cùng một số.

Nếu đề dùng trọng số nguyên và yêu cầu đáp án nguyên chính xác, ưu tiên số nguyên đủ rộng và phép tính có kiểm soát. Không chuyển sang số thực chỉ để né tràn mà bỏ qua sai số.

Nếu trọng số thật sự là số thực, cần phân tích sai số, quy tắc so sánh và định dạng theo bài đó; đây là một mô hình số học khác.

## 13. Bộ kiểm thử tập trung vào vô cùng và tràn số

### 13.1. Nguồn không phải đỉnh \(0\), không có cạnh

Với chương trình Dijkstra ở mục 7:

~~~text
3 0 1
~~~

Đầu ra:

~~~text
UNREACHABLE
0
UNREACHABLE
~~~

Ca này kiểm tra khởi tạo, nguồn và việc in các đỉnh không tới được.

### 13.2. Đường dài vượt giới hạn `int`

~~~text
4 3 0
0 1 1000000000
1 2 1000000000
2 3 1000000000
~~~

Đầu ra:

~~~text
0
1000000000
2000000000
3000000000
~~~

Nếu dòng cuối trở thành số âm hoặc số khác, kiểm tra kiểu của phép cộng và heap, không chỉ kiểu của mảng `dist`.

### 13.3. Cạnh trọng số \(0\)

~~~text
3 3 0
0 1 0
1 2 0
0 2 5
~~~

Đầu ra:

~~~text
0
0
0
~~~

Khoảng cách \(0\) không đồng nghĩa chưa thăm hay không tới được. Tránh dùng \(0\) làm sentinel trong bài có cạnh không âm.

### 13.4. Cạnh âm từ một đỉnh không tới được

Dùng cho Bellman-Ford hoặc một bộ relax có cạnh âm:

~~~text
Nguồn 0
Cạnh duy nhất: 1 -> 2, trọng số -5
~~~

Kết quả:

~~~text
0: 0
1: UNREACHABLE
2: UNREACHABLE
~~~

Nếu \(2\) nhận `INF - 5` hoặc một số rất lớn, chương trình đang cộng từ sentinel.

Ca này không dành cho Dijkstra, vì trọng số âm vi phạm điều kiện của chương trình đó.

### 13.5. Khoảng cách âm bằng \(-1\)

~~~text
Nguồn 0
Cạnh: 0 -> 1, trọng số -1
~~~

Kết quả:

~~~text
0: 0
1: -1
~~~

Đỉnh \(1\) tới được và có khoảng cách hữu hạn. Nếu biểu diễn nội bộ dùng \(-1\) cho không tới được mà không có cờ riêng, ca này làm lộ xung đột.

### 13.6. Một giá trị hợp lệ đúng bằng sentinel dự định

Trước khi chọn `INF`, tự hỏi:

> Nếu có một đường chi phí đúng bằng hằng số này thì chương trình làm gì?

Nếu dữ liệu đó hợp lệ theo đề, cách biểu diễn sentinel đang sai. Cần tăng ngưỡng trong miền còn an toàn hoặc dùng cờ tách biệt.

Đây là một phép kiểm tra thiết kế. Không cần đưa một ca vượt ràng buộc đầu vào của đề rồi dùng nó để đánh giá lời giải vốn đã chứng minh theo ràng buộc khác.

### 13.7. Sát giới hạn của hàm cộng

Đối với `checked_add`, các kết quả mong đợi là:

~~~text
checked_add(LLONG_MAX, 0)  -> thành công, LLONG_MAX
checked_add(LLONG_MAX, 1)  -> thất bại
checked_add(LLONG_MIN, 0)  -> thành công, LLONG_MIN
checked_add(LLONG_MIN, -1) -> thất bại
checked_add(-5, 8)        -> thành công, 3
~~~

Các ca này kiểm tra hàm số học riêng, không khẳng định mọi giá trị cực hạn đều là đầu vào hợp lệ của chương trình Dijkstra minh họa.

### 13.8. Chu trình âm ở ba vị trí

Với Bellman-Ford, tạo riêng:

1. Chu trình âm không tới được từ nguồn.
2. Chu trình âm tới được, nhưng không có đường tới một đích đang hỏi.
3. Chu trình âm tới được và đi tới được đích.

Ba ca phải cho kết luận khác nhau về đích. Một số âm rất nhỏ trong mảng chưa phải định dạng đáp án cho cả ba ca.

### 13.9. Truy vết đỉnh cô lập

Chọn đích nằm ở một thành phần không tới được. Chương trình phải in không tới được theo đề và kết thúc nhánh truy vết, không truy cập `parent[-1]`.

Nếu nguồn trùng đích trong đồ thị không âm, đường chỉ chứa một đỉnh và số cạnh bằng \(0\).

## 14. Kiểm tra bằng tính chất và công cụ khi tự luyện

### 14.1. Các bất biến của biểu diễn sentinel

Nếu dùng `INF`:

- Chỉ nguồn được khởi tạo \(0\), trừ khi mô hình có nhiều nguồn.
- Mọi số hữu hạn nằm trong miền đã chứng minh và khác `INF`.
- Không tạo ứng viên từ `INF`.
- Không in sentinel như một khoảng cách.
- Không coi giá trị âm hợp lệ là dấu không tới được.
- Không thu hẹp chi phí từ `long long` về `int` ở giữa thuật toán.

Với Dijkstra không âm, mọi đỉnh được đẩy vào heap phải có một hành trình thật từ nguồn. Một đỉnh chỉ có `INF` không được xuất hiện như một bản ghi cần mở rộng.

### 14.2. Đối chiếu trên đồ thị nhỏ

Có thể so một lời giải Dijkstra với Bellman-Ford hoặc Floyd–Warshall trên các đồ thị nhỏ không âm, với cùng quy ước không tới được và phép tính an toàn.

Tạo cả:

- Đỉnh cô lập.
- Cạnh \(0\).
- Cạnh song song.
- Đường nhiều cạnh.
- Trọng số lớn trong miền đề.
- Nhiều đường có cùng tổng.

Nếu cả hai chương trình dùng chung sentinel quá nhỏ hoặc cùng cộng từ `INF`, chúng có thể cùng sai. Bộ đối chiếu nên có cách biểu diễn hoặc kiểm tra độc lập ở các điểm dễ lỗi.

Đối với một bài cần số vượt kiểu chuẩn, có thể dùng một môi trường số nguyên lớn làm bộ đối chiếu khi phát triển, nếu công cụ luyện tập cho phép. Lời giải nộp vẫn phải đáp ứng ngôn ngữ, thời gian và bộ nhớ của đề.

### 14.3. Cảnh báo biên dịch và bộ phát hiện lỗi

Khi môi trường hỗ trợ, cảnh báo về chuyển đổi kiểu và công cụ phát hiện hành vi không xác định có thể giúp tìm:

- Tràn số có dấu.
- Thu hẹp kiểu.
- Chỉ số ngoài mảng.
- Sử dụng dữ liệu chưa hợp lệ.

Những công cụ đó hỗ trợ kiểm tra, không thay thế cận toán học. Một chương trình chưa gặp dữ liệu gây tràn vẫn có thể chứa lỗi.

Không lấy việc một bản biên dịch “chạy ra đúng số ở máy mình” làm bảo đảm cho phép tính đã vượt miền kiểu số.

### 14.4. Không viết kiểm tra sau tràn để làm bằng chứng an toàn

Các điều kiện quan sát kết quả sau phép tính nguy hiểm không đủ chứng minh chương trình không có hành vi không xác định.

Đối với mỗi phép tính cần quan tâm, hãy ghi được một trong hai lý do:

- Các toán hạng đã có cận nên kết quả luôn nằm trong miền.
- Hoặc điều kiện kiểm tra được thực hiện trước phép tính và bảo đảm kết quả nằm trong miền.

Cách trình bày này giúp người đọc lời giải đánh giá tính đúng mà không phải suy đoán từ một vài kết quả chạy thử.

## 15. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Khoảng cách dương lớn bỗng thành âm | Phép cộng hoặc phép nhân có bị tràn kiểu có dấu không? |
| Đỉnh không tới được nhận số sát `INF` | Có cộng từ sentinel, đặc biệt với trọng số âm không? |
| Đường chi phí lớn bị báo không tới được | `INF` có quá nhỏ hoặc phép kiểm tra ngưỡng có quá mạnh không? |
| Chỉ sai khi nguồn không phải \(0\) | Có đặt đúng `dist[s] = 0` và các đỉnh khác `INF` không? |
| Cạnh \(0\) bị bỏ hoặc đỉnh chưa được xử lý | Có dùng \(0\) làm dấu chưa thăm không? |
| Sai dù `dist` đã là `long long` | Heap, biến tạm, hàm trả về hoặc phép tính trước khi gán có còn là `int` không? |
| Bellman-Ford báo âm ở thành phần xa | Có khởi tạo nhầm mọi đỉnh bằng \(0\) hoặc bỏ kiểm tra `INF` không? |
| Floyd–Warshall tạo đường không tồn tại | Có kiểm tra cả hai đoạn trước khi cộng không? |
| Sai với chu trình tổng \(0\) | Relax có dùng `<=` thay cho `<` không? |
| In số rất âm như đáp án | Có thiếu phân loại ảnh hưởng của chu trình âm không? |
| Runtime Error khi in đường | Có truy vết một đỉnh không tới được hoặc dùng cha \(-1\) không? |
| Kết quả đổi lạ theo mức tối ưu biên dịch | Có hành vi không xác định như tràn số có dấu không? |

Khi sửa lỗi số học, sửa cả chuỗi xử lý thay vì chỉ tăng một hằng số:

1. Ràng buộc và cận.
2. Kiểu của đầu vào.
3. Miền của biến trung gian.
4. Sentinel và điều kiện không tới được.
5. Phép cộng, phép nhân hoặc phép ghép.
6. Kiểu lưu trong heap và mảng cha nếu có.
7. Phân loại và định dạng đầu ra.

Tăng `INF` có thể sửa một xung đột nhưng làm phép cộng nguy hiểm hơn. Một sửa đổi đúng cần giữ được tất cả các bất biến liên quan.

## 16. Bài tập tự luyện

### Bài 1 — Chọn miền giá trị

Một đồ thị không âm có \(n\le100\,000\), trọng số cạnh không quá \(10^8\).

1. Cận thô cho khoảng cách hữu hạn là bao nhiêu?
2. `int` 32 bit có đủ không?
3. `INF = 10^9` có phù hợp không?
4. Cần kiểm tra thêm điều gì trước khi chọn một `INF` lớn hơn?

### Bài 2 — Cộng từ vô cùng

Có `dist[u] = INF`, cạnh \(u\to v\) trọng số \(-7\), nguồn không tới được \(u\).

1. Vì sao `INF - 7 < INF` không phải một phép cải thiện hợp lệ?
2. Điều kiện nào phải đứng trước phép cộng?
3. Hàm `checked_add` có tự hiểu `INF` là không tới được không?

### Bài 3 — Nâng kiểu quá muộn

~~~cpp
int a = 2000000000;
int b = 2000000000;
long long c = a + b;
~~~

1. Vì sao khai báo `c` là `long long` chưa đủ?
2. Sửa biểu thức để cộng trong `long long`.
3. Kết quả toán học đúng là bao nhiêu?

### Bài 4 — Sentinel hay cờ riêng?

Đề cho phép một khoảng cách hữu hạn bằng đúng giá trị lớn nhất của `long long`, nhưng mọi phép tính cần thiết đều được kiểm soát để vừa kiểu.

1. Có thể dùng giá trị lớn nhất đó làm sentinel mà chỉ so `==` không?
2. Nêu hai cách tách trạng thái không tới được khỏi số.
3. Dùng `optional` có làm tổng hai số 64 bit luôn vừa kiểu không?

### Bài 5 — Chu trình âm

Nguồn \(0\), các cạnh:

~~~text
0 -> 1, trọng số 2
1 -> 2, trọng số -4
2 -> 1, trọng số 1
0 -> 3, trọng số 5
~~~

1. Đỉnh nào có khoảng cách \(-\infty\)?
2. Đỉnh \(3\) có bị ảnh hưởng không?
3. Vì sao các số tạm ở \(1,2\) không được in như đáp án hữu hạn?

### Bài 6 — Kiểm tra hàm cộng

Với `checked_add` ở mục 6, xác định thành công hay thất bại:

1. \(a=\mathrm{LLONG\_MAX}-3,\ b=3\).
2. \(a=\mathrm{LLONG\_MAX}-3,\ b=4\).
3. \(a=\mathrm{LLONG\_MIN}+2,\ b=-2\).
4. \(a=\mathrm{LLONG\_MIN}+2,\ b=-3\).

Giải thích bằng điều kiện trước phép cộng, không giả định kết quả quay vòng.

## 17. Hướng dẫn tự đối chiếu bài tập

### Bài 1

\[
B=(100\,000-1)\cdot10^8
=9\,999\,900\,000\,000.
\]

Giá trị này vượt miền số nguyên có dấu 32 bit. `int` không đủ cho khoảng cách, và `INF=10^9` quá nhỏ.

Cần chọn kiểu đủ rộng, sentinel lớn hơn cận, và kiểm tra cận của phép nối thêm một cạnh hoặc các phép ghép thật sự dùng trong thuật toán. Các phép nhân để tính cận cũng phải thực hiện trong kiểu đủ rộng.

### Bài 2

Không có hành trình tới \(u\), nên không có hành trình “đến \(u\) rồi đi thêm cạnh” để làm chứng cho ứng viên. `INF` là ký hiệu, không phải chi phí hữu hạn.

Phải kiểm tra `dist[u] != INF` trước. `checked_add` chỉ hiểu miền số của kiểu, không biết ý nghĩa sentinel.

### Bài 3

Hai toán hạng là `int` nên phép cộng được thực hiện bằng `int` trước khi gán.

Có thể viết:

~~~cpp
long long c = 1LL * a + b;
~~~

Kết quả toán học:

\[
4\,000\,000\,000.
\]

### Bài 4

Không thể phân biệt “chưa tới được” với khoảng cách hữu hạn đúng bằng sentinel chỉ bằng phép so `==`.

Dùng cờ tới được riêng hoặc `optional<long long>`. Cả hai cách đều cần kiểm soát phép cộng; việc tách trạng thái không mở rộng miền số.

### Bài 5

Chu trình \(1\to2\to1\) có tổng \(-3\), tới được từ nguồn. Đỉnh \(1,2\) bị ảnh hưởng.

Đỉnh \(3\) có khoảng cách hữu hạn \(5\), vì không có đường từ chu trình âm tới \(3\). Nguồn \(0\) giữ khoảng cách \(0\) theo các cạnh đã cho.

Các số tạm ở \(1,2\) phụ thuộc số lượt và có thể tiếp tục giảm. Không số nào trong số đó là giá trị nhỏ nhất hữu hạn.

### Bài 6

1. Thành công, tổng bằng `LLONG_MAX`.
2. Thất bại vì vượt giới hạn trên.
3. Thành công, tổng bằng `LLONG_MIN`.
4. Thất bại vì vượt giới hạn dưới.

Việc một tổng bằng đúng giới hạn kiểu vẫn biểu diễn được không có nghĩa giá trị đó dùng được làm sentinel trong cùng một quy ước.

## 18. Quy trình kiểm soát số trong lời giải đường đi ngắn nhất

1. **Xác định ba trạng thái cần có:** không tới được, hữu hạn, có thể bị ảnh hưởng âm.
2. **Đọc cận \(n,m,W\) và số trạng thái thật:** kể cả các lớp tài nguyên hoặc điều kiện.
3. **Chứng minh cận cho đáp án và số trung gian:** không đồng nhất hai cận khi có chu trình âm.
4. **Chọn kiểu cho toàn bộ luồng dữ liệu:** đọc, tính, lưu, heap và trả kết quả.
5. **Chọn sentinel ngoài miền hữu hạn hoặc dùng cờ riêng.**
6. **Không cộng, nhân hay ghép từ một trạng thái không tới được.**
7. **Kiểm tra trước phép tính nếu chưa có cận bảo đảm.**
8. **Không biến vượt kiểu số thành kết luận không tới được.**
9. **Giữ kết luận chu trình âm bằng trạng thái riêng có chứng minh.**
10. **Truy vết và in sau khi đã phân loại đích.**
11. **Thử đỉnh cô lập, cạnh \(0\), đường dài, trọng số lớn, số âm hữu hạn và vùng chu trình âm.**
12. **Sửa theo cận và bất biến, không chỉ tăng một hằng số cho qua ví dụ.**

Một giá trị đánh dấu chỉ an toàn khi nó nằm ngoài miền đáp án hữu hạn và không bị dùng như chi phí thật. Khi cận số, điều kiện relax và trạng thái không tới được được thiết kế cùng nhau, lời giải đường đi ngắn nhất mới giữ được tính đúng trên cả các ca lớn và các trường hợp biên.
