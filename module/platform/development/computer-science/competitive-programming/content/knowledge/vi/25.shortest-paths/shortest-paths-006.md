# Mở rộng trạng thái theo số bước, tài nguyên hoặc điều kiện đã sử dụng

## 1. Khi một đỉnh chưa đủ để mô tả vị trí hiện tại

Trong bài đường đi ngắn nhất thông thường, ta lưu:

~~~cpp
dist[v] = chi phí nhỏ nhất để tới đỉnh v
~~~

Cách này dựa trên một giả thiết quan trọng:

> Sau khi tới cùng một đỉnh, những lựa chọn đi tiếp chỉ phụ thuộc vào đỉnh đó, không phụ thuộc vào lịch sử đã đi.

Nhưng nhiều bài thi có thêm điều kiện:

- Chỉ được đi tối đa \(K\) cạnh.
- Được phá tối đa \(K\) vật cản.
- Có một số vé giảm giá, mỗi vé chỉ dùng một lần.
- Cần đi qua một địa điểm đặc biệt trước khi tới đích.
- Chỉ được kết thúc sau một số bước chẵn.
- Có bình nhiên liệu hữu hạn; muốn đi tiếp phải còn đủ nhiên liệu.

Hai hành trình tới cùng một đỉnh có thể để lại khả năng đi tiếp khác nhau. Nếu gộp chúng vào một ô `dist[v]`, chương trình có thể loại mất hành trình cần cho đáp án tối ưu.

Cách xử lý là **mở rộng trạng thái**:

\[
\text{trạng thái}
=
(\text{đỉnh hiện tại},\ \text{thông tin bổ sung cần cho tương lai}).
\]

Sau đó, coi mỗi trạng thái là một đỉnh của một đồ thị mới và chạy thuật toán đường đi ngắn nhất phù hợp trên đồ thị đó.

Đây không phải một thuật toán đường đi ngắn nhất riêng. Đây là cách mô hình hóa để BFS, 0-1 BFS, Dijkstra, Bellman-Ford hoặc quy hoạch động trả lời đúng câu hỏi có ràng buộc.

## 2. Phản ví dụ cho việc chỉ giữ khoảng cách theo đỉnh

Có một nguồn \(s\), một đỉnh trung gian \(a\) và một đích \(t\). Mỗi cạnh có trọng số không âm:

~~~text
s --(5)--> a --(100)--> t
~~~

Ta có một vé cho phép đi qua đúng một cạnh miễn phí; có thể dùng hoặc không dùng.

Khi tới \(a\), có hai tình huống:

| Tình huống | Chi phí đã trả | Vé còn lại |
|---|---:|---:|
| Dùng vé ở cạnh đầu | \(0\) | \(0\) |
| Chưa dùng vé | \(5\) | \(1\) |

Nếu chỉ giữ chi phí nhỏ nhất tại \(a\), ta giữ \(0\) và loại \(5\). Nhưng:

- Từ tình huống thứ nhất, đi tới \(t\) cần trả thêm \(100\), tổng \(100\).
- Từ tình huống thứ hai, dùng vé cho cạnh sau, tổng chỉ \(5\).

Tình huống rẻ hơn tại \(a\) không tạo đáp án tốt hơn vì đã tiêu mất tài nguyên có giá trị.

Trạng thái đúng là:

\[
(v,c),
\]

trong đó \(c\in\{0,1\}\) là số vé đã dùng. Ta giữ riêng:

\[
\operatorname{dist}[a][0]=5,\qquad
\operatorname{dist}[a][1]=0.
\]

Hai giá trị không cạnh tranh trực tiếp trong cùng một ô khoảng cách. Chúng là khoảng cách tới **hai đỉnh khác nhau của đồ thị trạng thái**.

## 3. Chọn thông tin trạng thái: giữ đủ, tránh giữ thừa

### 3.1. Điều kiện để gộp hai lịch sử

Có thể gộp hai hành trình đã đi vào cùng một trạng thái nếu, kể từ đó:

- Chúng cho cùng các lựa chọn chuyển tiếp hợp lệ.
- Chi phí của mỗi lựa chọn tiếp theo được tính theo cùng quy tắc.
- Điều kiện chấp nhận ở đích là như nhau.

Khi đã có cùng trạng thái, hành trình có chi phí đã trả lớn hơn có thể bị loại, vì mọi đoạn đi tiếp của nó cũng dùng được cho hành trình rẻ hơn.

Đây là cơ sở của một ô `dist[state]`: giữ chi phí nhỏ nhất giữa các lịch sử **thực sự tương đương về tương lai**.

### 3.2. Không lưu toàn bộ lịch sử nếu có thể tóm tắt

Nếu chỉ cần biết đã dùng vé hay chưa, không cần lưu danh sách toàn bộ các cạnh từng đi. Một bit là đủ.

Nếu chỉ cần biết số bước chẵn hay lẻ, không cần lưu số bước đầy đủ. Hai giá trị parity là đủ.

Nếu có nhiều chìa khóa khác nhau và từng chìa mở một loại cửa riêng, chỉ lưu “đã có chìa khóa” là thiếu. Có thể cần một bitmask để biết chính xác bộ chìa đang có.

| Điều kiện | Thông tin có thể cần lưu |
|---|---|
| Tối đa \(K\) cạnh | Số cạnh đã dùng \(0,\ldots,K\) |
| Số bước chẵn hoặc lẻ | Số bước modulo \(2\) |
| Tối đa \(K\) vé giống nhau | Số vé đã dùng hoặc còn lại |
| Một kỹ năng chỉ dùng một lần | Cờ \(0/1\) |
| Phải đi qua một điểm đặc biệt | Cờ đã thỏa điều kiện |
| Nhiều loại chìa khóa độc lập | Bitmask các loại đang sở hữu |
| Bình nhiên liệu hữu hạn | Lượng nhiên liệu hiện tại |
| Lịch mở cửa tuần hoàn chu kỳ \(P\) | Thời gian modulo \(P\), nếu các quy tắc thật sự tuần hoàn |

Đây là các gợi ý mô hình, không phải công thức dùng nguyên cho mọi đề. Ví dụ nếu nhiên liệu liên tục thay vì nguyên theo đơn vị, không thể tự tạo một mảng theo mọi số thực.

### 3.3. Hai cách đếm tài nguyên phải được dùng nhất quán

Có thể lưu:

- `used`: số đơn vị đã dùng.
- Hoặc `remaining`: số đơn vị còn lại.

Nếu có giới hạn \(K\), hai cách liên hệ bằng:

\[
\text{remaining}=K-\text{used}.
\]

Đừng khởi tạo theo cách “còn lại” nhưng chuyển tiếp theo cách “đã dùng”. Một quy ước rõ ràng giúp tránh lỗi điều kiện `used < K` và lệch một lớp.

## 4. Đồ thị tích: từ đỉnh gốc sang các lớp trạng thái

Giả sử trạng thái là \((v,k)\), với \(0\le k\le K\). Mỗi đỉnh gốc \(v\) có \(K+1\) bản sao:

~~~text
Lớp 0: (0,0), (1,0), ..., (n-1,0)
Lớp 1: (0,1), (1,1), ..., (n-1,1)
...
Lớp K: (0,K), (1,K), ..., (n-1,K)
~~~

Số đỉnh mới:

\[
N'=n(K+1).
\]

Cạnh mới được xác định từ thao tác của đề, không chỉ từ sự kề nhau của các đỉnh gốc.

Ví dụ với một cạnh \(u\to v\) trọng số \(w\), nếu \(k\) là số vé giảm giá đã dùng:

- Đi bình thường:
  \[
  (u,k)\to(v,k),\quad\text{chi phí }w.
  \]
- Dùng thêm một vé, nếu \(k<K\):
  \[
  (u,k)\to(v,k+1),\quad\text{chi phí giảm giá theo đề}.
  \]

Nếu \(k\) là số cạnh đã đi, mỗi bước bắt buộc đổi lớp:

\[
(u,k)\to(v,k+1).
\]

Cùng ký hiệu \((v,k)\) nhưng ý nghĩa của \(k\) khác nhau thì cạnh chuyển cũng khác. Không dùng một khung chuyển tiếp cho cả hai mô hình mà không kiểm tra lại.

### 4.1. Đỉnh bắt đầu mới

Nguồn trong đồ thị trạng thái phải mô tả đúng tình huống trước mọi thao tác:

- Chưa dùng vé: \((s,0)\).
- Có \(F_0\) nhiên liệu: \((s,F_0)\).
- Đã ở tại điểm đặc biệt ngay lúc bắt đầu: cờ có thể phải là \(1\).
- Đếm số cạnh đã đi: \((s,0)\).

Không mặc định mọi lớp của nguồn đều có khoảng cách \(0\). Làm vậy có thể cấp miễn phí tài nguyên hoặc công nhận đã thỏa điều kiện mà người chơi chưa thực hiện.

### 4.2. Đích có thể là một tập trạng thái

Nếu dùng **không quá \(K\)** vé:

\[
\operatorname{answer}
=
\min_{0\le k\le K}\operatorname{dist}[t][k].
\]

Nếu bắt buộc dùng **đúng \(K\)** vé:

\[
\operatorname{answer}
=
\operatorname{dist}[t][K].
\]

Nếu phải tới đích với ít nhất \(F_{\min}\) nhiên liệu:

\[
\operatorname{answer}
=
\min_{f\ge F_{\min}}\operatorname{dist}[t][f].
\]

Nếu bắt buộc đã dùng kỹ năng hoặc đã đi qua điểm đặc biệt, chỉ chấp nhận lớp cờ \(1\). Việc tới đỉnh gốc \(t\) chưa đủ để kết thúc nếu trạng thái bổ sung chưa hợp lệ.

## 5. Chọn thuật toán theo trọng số của cạnh trạng thái

Sau khi mô hình hóa, hãy xét **các cạnh mới**, không chỉ trọng số đồ thị ban đầu.

| Trọng số chuyển trạng thái | Thuật toán cần xem xét |
|---|---|
| Mọi thao tác có chi phí \(1\) | BFS |
| Mỗi chuyển có chi phí \(0\) hoặc \(1\) | 0-1 BFS |
| Mọi chuyển có chi phí không âm | Dijkstra |
| Có chi phí âm và đồ thị trạng thái tổng quát | Bellman-Ford hoặc phân tích khác phù hợp |
| Đồ thị trạng thái có thứ tự không chu trình rõ ràng | Quy hoạch động theo thứ tự đó |

Ví dụ:

- Phá một vật cản vẫn chỉ là một bước đi: BFS trên \((r,c,\text{số lần phá})\).
- Mua một đơn vị nhiên liệu mất tiền, lái xe không thu thêm tiền: có cả cạnh trả tiền và cạnh \(0\); Dijkstra phù hợp khi giá không âm.
- Một kỹ năng tạo bước di chuyển miễn phí trên đồ thị đơn vị: xuất hiện cạnh \(0\), nên BFS thường không còn phù hợp.
- Đếm chính xác số cạnh \(k\): mọi cạnh đi từ lớp \(k\) lên \(k+1\), nên đồ thị lớp không có chu trình, kể cả khi trọng số gốc âm.

Mở rộng trạng thái giải quyết vấn đề **thiếu thông tin**. Nó không tự sửa một lựa chọn thuật toán sai với trọng số mới.

## 6. Giới hạn số cạnh: trạng thái \((v,k)\)

### 6.1. Đúng \(k\) cạnh

Đặt:

\[
D[k][v]
=
\text{chi phí nhỏ nhất từ }s\text{ đến }v
\text{ bằng đúng }k\text{ cạnh}.
\]

Khởi tạo:

\[
D[0][s]=0,\qquad
D[0][v]=+\infty\quad(v\ne s).
\]

Với mỗi cạnh \((u,v,w)\):

\[
D[k+1][v]
=
\min\bigl(D[k+1][v],D[k][u]+w\bigr).
\]

Mọi chuyển đi từ lớp \(k\) lên lớp \(k+1\), nên có thứ tự xử lý tự nhiên theo \(k\). Không cần Dijkstra để giải bài giới hạn số cạnh này.

Điều này đúng cả khi có trọng số âm. Một chu trình âm trong đồ thị gốc không cho phép chi phí giảm vô hạn khi chỉ được dùng tối đa \(K\) cạnh: số lần đi vòng bị chặn bởi \(K\).

### 6.2. Tối đa \(K\) cạnh

Nếu được dùng không quá \(K\) cạnh:

\[
\operatorname{answer}
=
\min_{0\le k\le K}D[k][t].
\]

Nếu \(s=t\), hành trình không dùng cạnh nào có chi phí \(0\), nhưng khi có trọng số âm và cho phép đi lại, một hành trình khép kín dùng không quá \(K\) cạnh có thể còn rẻ hơn \(0\). Vì vậy, không trả về \(0\) ngay chỉ vì nguồn trùng đích trong mô hình có cạnh âm và giới hạn số bước.

Nếu đề yêu cầu đúng \(K\) cạnh, chỉ dùng \(D[K][t]\). Không tự lấy min các lớp trước.

### 6.3. Vì sao không relax tại chỗ trong cùng một lớp?

Xét \(K=1\), các cạnh theo thứ tự:

~~~text
0 -> 1, trọng số 2
1 -> 2, trọng số 3
~~~

Trong một lượt cập nhật tại chỗ:

- Cạnh đầu gán khoảng cách tới \(1\) là \(2\).
- Cạnh sau dùng ngay giá trị mới để gán khoảng cách tới \(2\) là \(5\).

Nhưng để tới \(2\) cần hai cạnh, vượt giới hạn một cạnh.

Cần tách:

- Mảng lớp trước `prev`.
- Mảng lớp mới `next`.

Mọi phép chuyển của lượt hiện tại phải đọc từ `prev` và ghi vào `next`. Không cho giá trị vừa ghi quay lại làm đầu vào của cùng lượt.

Đây là điểm khác biệt quan trọng với Bellman-Ford cập nhật tại chỗ khi mục tiêu không phải đếm chính xác số cạnh. Việc một thuật toán dùng “\(K\) lượt” chưa đủ để kết luận nó giới hạn đường đi bằng \(K\) cạnh nếu không kiểm soát nguồn dữ liệu của từng lượt.

### 6.4. Hàm C++17 dùng hai lớp và lấy min tới \(K\)

Giả sử:

- \(K\le500\).
- \(|w|\le10^9\).
- Đầu vào dùng đồ thị có hướng.
- Đỉnh từ \(0\) đến \(n-1\).
- `INF` được dùng cho không có đường hợp lệ.

~~~cpp
#include <algorithm>
#include <vector>
using namespace std;

struct StepEdge {
    int from;
    int to;
    long long weight;
};

const long long STEP_INF = 4'000'000'000'000'000'000LL;

long long shortest_at_most_k_edges(
    int n, const vector<StepEdge>& edges, int s, int t, int K) {

    vector<long long> prev(n, STEP_INF);
    vector<long long> next(n, STEP_INF);
    prev[s] = 0;

    long long answer = (s == t ? 0 : STEP_INF);

    for (int step = 1; step <= K; ++step) {
        fill(next.begin(), next.end(), STEP_INF);

        for (const StepEdge& e : edges) {
            if (prev[e.from] == STEP_INF) {
                continue;
            }

            long long candidate = prev[e.from] + e.weight;
            if (candidate < next[e.to]) {
                next[e.to] = candidate;
            }
        }

        answer = min(answer, next[t]);
        prev.swap(next);
    }

    return answer;
}
~~~

Ở cuối lượt `step`, `prev[v]` là chi phí tốt nhất bằng **đúng** `step` cạnh. Biến `answer` lưu min của các lớp đã xét cho đích.

Mỗi giá trị hữu hạn dùng tối đa \(K\) trọng số nên độ lớn không vượt \(K\cdot10^9\) theo ràng buộc minh họa. `long long` đủ; vẫn phải bỏ qua `INF` trước phép cộng.

Độ phức tạp của cách viết này:

\[
O\bigl(K(n+m)\bigr)\text{ thời gian},\qquad
O(n)\text{ bộ nhớ phụ}.
\]

Thành phần \(Kn\) đến từ việc đặt lại mảng `next` mỗi lượt. Nếu lưu đầu vào bằng danh sách cạnh, tổng bộ nhớ gồm cả đầu vào là \(O(n+m)\).

Muốn in đường đi, thường cần lưu cha theo từng lớp hoặc có một phương án khôi phục riêng. Chỉ giữ hai lớp giúp tiết kiệm bộ nhớ nhưng làm mất các lựa chọn của những lớp cũ.

### 6.5. Một cách khác cho “không quá \(K\)”

Có thể định nghĩa trực tiếp:

\[
A[k][v]
=
\text{chi phí nhỏ nhất tới }v\text{ bằng không quá }k\text{ cạnh}.
\]

Khi chuyển lớp:

- Sao chép \(A[k]\) sang \(A[k+1]\), thể hiện không dùng thêm cạnh.
- Relax các cạnh từ \(A[k]\) sang \(A[k+1]\).

Cách này cho đáp án \(A[K][t]\). Nhưng phép sao chép lớp không phù hợp nếu cần **đúng** số cạnh, vì nó cho phép giữ nguyên đường cũ mà vẫn tăng chỉ số lớp.

Hãy chọn một định nghĩa rồi giữ nguyên suốt lời giải; đừng viết công thức của “đúng” nhưng khởi tạo hoặc sao chép theo “không quá”.

## 7. Tài nguyên tiêu hao: BFS trên lưới có thể phá vật cản

### 7.1. Đề bài minh họa

Có lưới gồm:

- `.`: ô trống.
- `#`: vật cản có thể phá.

Mỗi bước đi lên, xuống, trái hoặc phải tốn một đơn vị. Có thể phá không quá \(K\) ô vật cản trên quá trình đi, với quy tắc mỗi lần **đi vào** một ô `#` tiêu tốn một lượt phá. Nguồn là ô trống; đích có thể là bất kỳ ô nào.

Quy tắc “mỗi lần đi vào tiêu tốn một lượt” là mô hình cụ thể của ví dụ này. Nếu đề cho phá một lần rồi ô đó trống vĩnh viễn cho mọi lần quay lại, cần phân tích xem thông tin về các ô đã phá có ảnh hưởng tương lai hay không; không tự dùng lại mô hình chỉ đếm lượt cho một quy tắc khác.

Trạng thái:

\[
(r,c,b),
\]

với \(b\) là số lượt phá đã dùng.

Từ \((r,c,b)\), xét ô hàng xóm \((nr,nc)\):

\[
nb=b+[\text{ô mới là vật cản}].
\]

Nếu \(nb\le K\), có cạnh:

\[
(r,c,b)\to(nr,nc,nb)
\]

với chi phí \(1\).

Vì mọi cạnh mới đều bằng \(1\), dùng BFS.

### 7.2. Không dùng một mảng thăm hai chiều

Lần đầu tới một ô có thể là đường ít bước hơn nhưng đã dùng hết số lần phá. Một đường dài hơn tới cùng ô nhưng còn tài nguyên có thể là cách duy nhất đi tới đích.

Do đó, `visited[r][c]` thường thiếu. Phải phân biệt ít nhất trạng thái số lượt đã dùng.

Nếu muốn tối ưu bằng một quy tắc loại trạng thái, phải chứng minh quy tắc đó. Không thay mảng ba chiều bằng mảng hai chiều chỉ vì thấy số ô đầu vào là \(RC\).

### 7.3. Hàm BFS với mảng trạng thái phẳng

Giả sử lưới không rỗng, các hàng dài bằng nhau, tọa độ hợp lệ, \(K\ge0\), và:

\[
RC(K+1)\le2\,000\,000.
\]

Cận này giúp việc đánh số trạng thái bằng `int` phù hợp với ví dụ.

~~~cpp
#include <queue>
#include <string>
#include <vector>
using namespace std;

struct GridState {
    int r;
    int c;
    int used;
};

int shortest_with_breaks(const vector<string>& grid,
                         int sr, int sc, int tr, int tc, int K) {
    int R = static_cast<int>(grid.size());
    int C = static_cast<int>(grid[0].size());

    if (grid[sr][sc] == '#') {
        return -1; // Ví dụ yêu cầu nguồn là ô trống.
    }

    int layers = K + 1;
    auto id = [C, layers](int r, int c, int used) {
        return (r * C + c) * layers + used;
    };

    vector<int> dist(R * C * layers, -1);
    queue<GridState> q;

    dist[id(sr, sc, 0)] = 0;
    q.push({sr, sc, 0});

    const int dr[4] = {-1, 1, 0, 0};
    const int dc[4] = {0, 0, -1, 1};

    while (!q.empty()) {
        GridState cur = q.front();
        q.pop();

        int current_dist = dist[id(cur.r, cur.c, cur.used)];
        if (cur.r == tr && cur.c == tc) {
            return current_dist;
        }

        for (int d = 0; d < 4; ++d) {
            int nr = cur.r + dr[d];
            int nc = cur.c + dc[d];

            if (nr < 0 || nr >= R || nc < 0 || nc >= C) {
                continue;
            }

            int next_used = cur.used + (grid[nr][nc] == '#');
            if (next_used > K) {
                continue;
            }

            int next_id = id(nr, nc, next_used);
            if (dist[next_id] != -1) {
                continue;
            }

            dist[next_id] = current_dist + 1;
            q.push({nr, nc, next_used});
        }
    }

    return -1;
}
~~~

Mỗi trạng thái được đánh dấu trước khi đưa vào hàng đợi. BFS lấy các trạng thái theo số bước không giảm, nên lần đầu lấy ra một trạng thái ở tọa độ đích đã là số bước nhỏ nhất trong mọi lớp tài nguyên hợp lệ.

Nếu đề yêu cầu tới đích sau khi dùng **đúng \(K\)** lượt phá, điều kiện chấp nhận phải thêm `cur.used == K`.

Thời gian và bộ nhớ phụ:

\[
O\bigl(RC(K+1)\bigr),
\]

vì mỗi trạng thái có tối đa bốn cạnh đi ra.

### 7.4. Ví dụ trên một hàng

~~~text
Nguồn: ô 0
Đích:  ô 2
Lưới: .#.
~~~

- \(K=0\): không tới được, đáp án \(-1\).
- \(K=1\): đi qua ô giữa bằng một lượt phá, đáp án \(2\).

Chi phí tối ưu là số bước, không phải số vật cản đã phá. Nếu mục tiêu đổi thành **phá ít vật cản nhất**, bước vào ô trống có chi phí \(0\), bước vào vật cản có chi phí \(1\); khi ấy 0-1 BFS có thể là mô hình phù hợp hơn.

## 8. Vé giảm giá: Dijkstra trên \((v,\text{số vé đã dùng})\)

### 8.1. Đề bài minh họa

Cho đồ thị có hướng, trọng số cạnh là chi phí không âm. Có không quá \(K\) vé giống nhau. Mỗi vé dùng cho một lần đi qua một cạnh, làm chi phí lần đi đó từ \(w\) thành:

\[
\left\lfloor\frac{w}{2}\right\rfloor.
\]

Không được dùng nhiều vé cùng lúc trên một lần đi qua cạnh. Có thể đi qua một cạnh nhiều lần nếu đề cho phép hành trình lặp; mỗi lần là một thao tác riêng. Mục tiêu là chi phí nhỏ nhất từ \(s\) đến \(t\), không bắt buộc dùng hết vé.

Ở đây vé giảm một nửa, khác ví dụ vé miễn phí ở mục 2. Cách xác định trạng thái giống nhau; chỉ chi phí của cạnh dùng vé thay đổi.

Trạng thái:

\[
(v,k),\qquad 0\le k\le K.
\]

Với cạnh \(u\to v\) trọng số \(w\):

\[
(u,k)\to(v,k)\quad\text{chi phí }w;
\]

và nếu \(k<K\):

\[
(u,k)\to(v,k+1)
\quad\text{chi phí }\left\lfloor\frac{w}{2}\right\rfloor.
\]

Mọi chi phí mới không âm, nên Dijkstra phù hợp. Cạnh dùng vé có thể bằng \(0\), ví dụ \(w=1\), nhưng Dijkstra vẫn đúng với cạnh không âm.

### 8.2. Đánh số trạng thái

Dùng:

\[
\operatorname{id}(v,k)=k\cdot n+v.
\]

Giải ngược:

\[
v=\operatorname{id}\bmod n,\qquad
k=\left\lfloor\frac{\operatorname{id}}{n}\right\rfloor.
\]

Có thể lưu `dist` bằng một vector một chiều. Trong hàng đợi ưu tiên, lưu ba giá trị:

~~~text
(khoảng cách, đỉnh gốc, số vé đã dùng)
~~~

Điều kiện bỏ bản ghi cũ phải so với khoảng cách của **đúng trạng thái**:

~~~cpp
if (d != dist[id(u, used)]) {
    continue;
}
~~~

Không so với một mảng `dist[u]` chung cho mọi lớp.

### 8.3. Chương trình C++17 hoàn chỉnh

Đầu vào:

~~~text
n m K s t
u1 v1 w1
...
um vm wm
~~~

Ràng buộc minh họa:

- \(1\le n\le50\,000\).
- \(0\le m\le100\,000\).
- \(0\le K\le5\).
- \(0\le w_i\le10^9\).
- Đỉnh từ \(0\) đến \(n-1\).
- Đồ thị có hướng; có thể có cạnh song song và khuyên.
- Đầu vào hợp lệ.

In chi phí nhỏ nhất, hoặc \(-1\) nếu không có hành trình hợp lệ.

~~~cpp
#include <algorithm>
#include <functional>
#include <iostream>
#include <queue>
#include <tuple>
#include <vector>
using namespace std;

struct CouponEdge {
    int to;
    long long weight;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, K, s, t;
    cin >> n >> m >> K >> s >> t;

    vector<vector<CouponEdge>> adj(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        adj[u].push_back({v, w});
    }

    auto id = [n](int v, int used) {
        return used * n + v;
    };

    const long long INF = 4'000'000'000'000'000'000LL;
    int state_count = n * (K + 1);
    vector<long long> dist(state_count, INF);

    using Item = tuple<long long, int, int>;
    priority_queue<Item, vector<Item>, greater<Item>> pq;

    dist[id(s, 0)] = 0;
    pq.push({0, s, 0});

    while (!pq.empty()) {
        auto [d, u, used] = pq.top();
        pq.pop();

        if (d != dist[id(u, used)]) {
            continue;
        }

        for (const CouponEdge& e : adj[u]) {
            int normal_state = id(e.to, used);
            long long normal_cost = d + e.weight;

            if (normal_cost < dist[normal_state]) {
                dist[normal_state] = normal_cost;
                pq.push({normal_cost, e.to, used});
            }

            if (used < K) {
                int discounted_state = id(e.to, used + 1);
                long long discounted_cost = d + e.weight / 2;

                if (discounted_cost < dist[discounted_state]) {
                    dist[discounted_state] = discounted_cost;
                    pq.push({discounted_cost, e.to, used + 1});
                }
            }
        }
    }

    long long answer = INF;
    for (int used = 0; used <= K; ++used) {
        answer = min(answer, dist[id(t, used)]);
    }

    if (answer == INF) {
        cout << -1 << '\n';
    } else {
        cout << answer << '\n';
    }

    return 0;
}
~~~

Với \(w\ge0\), phép chia nguyên `w / 2` đúng với lấy phần nguyên xuống. Nếu quy tắc giảm giá khác, phải thay công thức theo đề; không tự dùng phép chia nguyên khi đề cho kết quả phân số hoặc làm tròn theo cách khác.

Đầu vào:

~~~text
4 4 1 0 3
0 1 5
1 3 100
0 2 40
2 3 40
~~~

Đầu ra:

~~~text
55
~~~

Hai tuyến chính:

- \(0\to1\to3\): dùng vé ở cạnh \(100\), tổng \(5+50=55\).
- \(0\to2\to3\): dùng vé ở một cạnh \(40\), tổng \(20+40=60\).

Dùng vé sớm nhất không phải một chiến lược đúng tổng quát. Dijkstra giữ riêng các lớp và tự so các lựa chọn dùng vé.

### 8.4. Vì sao `long long` đủ trong ví dụ?

Số trạng thái tối đa:

\[
N'=50\,000\cdot6=300\,000.
\]

Trong đồ thị trạng thái có trọng số không âm, một đường tối ưu hữu hạn có thể chọn không lặp trạng thái. Do đó có nhiều nhất \(N'-1\) cạnh, mỗi cạnh không quá \(10^9\).

Khoảng cách và ứng viên khi mở rộng một trạng thái đã lấy đúng từ Dijkstra có độ lớn cỡ không quá \(N'\cdot10^9\), tức \(3\cdot10^{14}\) theo cận thô này. Nó nằm an toàn trong `long long` và nhỏ hơn `INF` đã chọn.

Đây là lập luận theo ràng buộc minh họa. Khi thay số chiều trạng thái hoặc giới hạn trọng số, phải tính lại cận.

### 8.5. Có thể dừng sớm thế nào?

Vì mọi lớp \((t,k)\), \(0\le k\le K\), đều được chấp nhận, có thể dừng khi lấy khỏi hàng đợi ưu tiên một trạng thái:

- Có khoảng cách khớp `dist`, không phải bản ghi cũ.
- Có đỉnh gốc là `t`.

Dijkstra lấy các trạng thái hợp lệ theo khoảng cách không giảm, nên đây là min trên toàn bộ tập đích.

Không dừng ngay khi vừa **đưa** một trạng thái của đích vào hàng đợi; khoảng cách đó vẫn có thể được cải thiện.

Nếu bắt buộc dùng đúng \(K\) vé, chỉ dừng khi lấy trạng thái \((t,K)\). Việc gặp \((t,0)\) chưa thỏa yêu cầu.

### 8.6. Truy vết phải theo trạng thái, không chỉ theo đỉnh gốc

Muốn in đường và chỗ dùng vé, khi relax cần lưu theo mã trạng thái đích:

- Mã trạng thái trước.
- Mã cạnh gốc.
- Có dùng vé cho bước đó hay không.

Ví dụ:

~~~cpp
parentState[next_state] = current_state;
parentEdge[next_state] = edge_id;
usedCoupon[next_state] = true; // Hoặc false cho bước bình thường.
~~~

Chọn lớp đích đạt chi phí nhỏ nhất, rồi lần ngược đến mã \((s,0)\). Không chỉ kiểm tra “đỉnh gốc đã bằng `s`” để dừng: đường có thể quay lại `s` ở một lớp đã dùng vé khác.

Nếu có cạnh song song, mã cạnh giúp xác định đúng trọng số và thao tác. Chỉ một mảng `parent[v]` sẽ ghi đè thông tin của nhiều lớp và có thể dựng một hành trình không khớp chi phí tối ưu.

## 9. Một điều kiện chỉ cần một bit

### 9.1. Phải đi qua một địa điểm đặc biệt

Giả sử cần từ \(s\) tới \(t\) và đã ghé ít nhất một đỉnh thuộc tập \(S\).

Dùng trạng thái:

\[
(v,b),\qquad b\in\{0,1\}.
\]

Trong đó \(b=1\) nghĩa là đã ghé ít nhất một đỉnh đặc biệt.

Với cạnh \(u\to v\):

\[
(u,b)\to\bigl(v,\ b\lor[v\in S]\bigr).
\]

Nếu nguồn thuộc \(S\), trạng thái bắt đầu là \((s,1)\), không phải \((s,0)\). Tập đích chỉ gồm \((t,1)\).

Nếu chi phí cạnh không âm, dùng Dijkstra; nếu mọi cạnh bằng \(1\), dùng BFS.

Cần đọc rõ quy ước “đi qua” của đề. Nếu nguồn và đích không được tính là lần ghé hợp lệ, công thức cập nhật phải phản ánh điều đó.

### 9.2. Một kỹ năng dùng đúng một lần

Nếu được dùng một kỹ năng tối đa một lần, trạng thái \((v,\text{used})\) là tự nhiên:

- Chuyển thường giữ `used`.
- Chuyển đặc biệt chỉ được thực hiện khi `used == 0`, rồi sang lớp \(1\).

Nếu kỹ năng **bắt buộc** dùng đúng một lần, chỉ chấp nhận \((t,1)\). Nếu kỹ năng tùy chọn, lấy min hai lớp.

Trường hợp \(s=t\) cho thấy sự khác biệt rõ:

- Kỹ năng tùy chọn: hành trình rỗng có thể đã là một đáp án.
- Kỹ năng bắt buộc: phải tìm một hành trình thực hiện được kỹ năng rồi kết thúc tại \(t\), nếu đề cho phép hành trình quay lại.

Không trả về \(0\) trước khi kiểm tra điều kiện lớp đích.

### 9.3. Nhiều điều kiện độc lập

Nếu phải thu đủ \(q\) loại vật phẩm, mỗi loại có thể lưu bằng một bit:

\[
(v,\text{mask}),\qquad
0\le\text{mask}<2^q.
\]

Nhưng số trạng thái tăng thành:

\[
n2^q.
\]

Một bit phù hợp cho một điều kiện đơn; nhiều bit có thể gây bùng nổ trạng thái. Cần kiểm tra ràng buộc \(q\) trước khi chọn bitmask.

Nếu vật phẩm tiêu hao, có nhiều bản sao hoặc thứ tự thu thập ảnh hưởng hành động, chỉ một bit “đã từng có” có thể không đủ.

## 10. Nhiên liệu: tài nguyên có thể giảm rồi được bổ sung

### 10.1. Vì sao “số tài nguyên đã dùng” có thể không phù hợp?

Trong bài có mua thêm nhiên liệu, lượng tài nguyên hiện tại không chỉ giảm theo hành trình. Có thể:

- Mua để tăng nhiên liệu.
- Di chuyển để giảm nhiên liệu.
- Ghé một trạm khác có giá tốt hơn.

Chỉ lưu tổng nhiên liệu đã tiêu thụ không cho biết có đủ để đi cạnh tiếp theo hay không.

Dùng:

\[
(v,f),
\]

trong đó \(f\in\{0,\ldots,F\}\) là lượng nhiên liệu đang có, \(F\) là dung tích bình. Giả sử mọi lượng nhiên liệu và mức tiêu hao là số nguyên theo đơn vị của đề.

### 10.2. Hai loại chuyển tiếp

Giả sử mua một đơn vị nhiên liệu tại \(v\) tốn \(p[v]\ge0\).

**Mua một đơn vị**, nếu \(f<F\):

\[
(v,f)\to(v,f+1),
\qquad\text{chi phí tiền }p[v].
\]

**Đi một cạnh** \(v\to u\) tiêu hao \(c\) đơn vị, nếu \(f\ge c\):

\[
(v,f)\to(u,f-c),
\qquad\text{chi phí tiền }0.
\]

Chi phí tiền đã trả được tính ở bước mua. Không cộng lại cùng khoản nhiên liệu vào bước di chuyển, nếu đề không thu thêm tiền đi đường.

Vì các chuyển đều có chi phí không âm, dùng Dijkstra. BFS thường không phù hợp vì thao tác mua có giá khác nhau, còn di chuyển có chi phí \(0\) theo mục tiêu tối thiểu tiền.

Nếu có thêm phí đường hoặc phí dịch vụ, cộng chúng vào đúng chuyển tương ứng. Mô hình phải bám theo đại lượng cần tối ưu.

### 10.3. Khởi tạo và kết thúc

Nếu ban đầu có \(f_0\) nhiên liệu miễn phí:

\[
\operatorname{dist}[s][f_0]=0.
\]

Không tự khởi tạo mọi lượng nhiên liệu bằng \(0\) tiền. Nếu ban đầu bình rỗng, chỉ \((s,0)\) có khoảng cách \(0\).

Nếu không yêu cầu nhiên liệu còn lại ở đích:

\[
\operatorname{answer}
=
\min_{0\le f\le F}\operatorname{dist}[t][f].
\]

Nếu phải còn ít nhất một mức dự trữ, chỉ lấy các lớp đủ mức đó.

### 10.4. Tuyến đường ngắn hơn chưa chắc rẻ hơn

Có các đường:

~~~text
A -> T: cần 3 đơn vị nhiên liệu
A -> B: cần 2 đơn vị
B -> T: cần 2 đơn vị
~~~

Bình chứa tối đa \(4\), ban đầu rỗng. Giá:

~~~text
A: 5 tiền/đơn vị
B: 1 tiền/đơn vị
~~~

Đi trực tiếp cần mua \(3\) đơn vị tại \(A\), tổng \(15\).

Đi qua \(B\):

- Mua \(2\) đơn vị tại \(A\), trả \(10\).
- Đi tới \(B\), bình còn \(0\).
- Mua \(2\) đơn vị tại \(B\), trả \(2\).
- Đi tới \(T\).

Tổng \(12\), dù dùng nhiều nhiên liệu hơn.

Một khoảng cách theo độ dài đường gốc không giải được mục tiêu tối thiểu tiền. Trạng thái nhiên liệu cho phép thuật toán so đúng các phương án mua và đi.

### 10.5. Kích thước đồ thị mới

Có:

\[
N'=n(F+1)
\]

trạng thái.

Cạnh mua có tối đa \(nF\) bản. Với mỗi cạnh đường, có tối đa \(F+1\) lượng nhiên liệu cần xem xét, nên số cạnh đi lại là \(O(m(F+1))\).

Không cần dựng sẵn mọi cạnh đó. Từ một trạng thái được lấy ra:

- Sinh tối đa một chuyển mua.
- Xét các cạnh đường đi ra và kiểm tra nhiên liệu đủ.

Nếu \(F\) rất lớn, chẳng hạn \(10^9\), mảng theo mọi mức nhiên liệu nguyên không khả thi. Khi đó cần khai thác cấu trúc hoặc một mô hình khác; không chỉ thay vector bằng map rồi xem vấn đề kích thước đã được giải quyết.

## 11. Điều kiện theo số bước modulo

### 11.1. Chỉ cần chẵn lẻ thì không cần nhớ toàn bộ số bước

Giả sử cần từ \(s\) tới \(t\) bằng số cạnh chẵn. Dùng:

\[
(v,p),\qquad p\in\{0,1\}.
\]

Bắt đầu tại \((s,0)\). Mỗi lần đi một cạnh:

\[
(u,p)\to(v,p\oplus1).
\]

Chấp nhận \((t,0)\). Đồ thị mới có \(2n\) trạng thái và hai bản chuyển cho mỗi cạnh gốc.

Nếu mọi cạnh gốc có chi phí \(1\), dùng BFS để tìm số cạnh ít nhất trong các hành trình có số cạnh chẵn. Nếu cạnh có trọng số không âm và mục tiêu là tổng trọng số nhỏ nhất với ràng buộc chẵn lẻ số cạnh, dùng Dijkstra trên cùng kiểu trạng thái.

### 11.2. Một hành trình hợp lệ có thể lặp đỉnh gốc

Có chu trình có hướng:

~~~text
0 -> 1 -> 2 -> 0
~~~

Nguồn \(0\), đích \(1\), cần số cạnh chẵn.

Đường ngắn nhất thông thường \(0\to1\) có một cạnh, không hợp lệ. Một hành trình hợp lệ là:

~~~text
0 -> 1 -> 2 -> 0 -> 1
~~~

có bốn cạnh.

Trong đồ thị trạng thái, hai lần đứng ở đỉnh \(0\) là:

~~~text
(0,0) và (0,1)
~~~

nên không bị gộp nhầm. Lần tới \((1,0)\) là đáp án cần tìm.

Nếu đề cấm lặp đỉnh gốc, mô hình này không tự bảo đảm điều đó. Bài toán đường đi đơn có các ràng buộc bổ sung có thể khó hơn đáng kể.

### 11.3. Tổng quát lên modulo \(P\)

Nếu số cạnh phải có phần dư \(r_\text{target}\) khi chia \(P\):

\[
(v,r),\qquad 0\le r<P,
\]

và mỗi cạnh cập nhật:

\[
r'=(r+1)\bmod P.
\]

Đích hợp lệ là \((t,r_\text{target})\).

Nhưng modulo không thay thế giới hạn số cạnh. Hai số \(2\) và \(102\) cùng phần dư modulo \(2\), nhưng rất khác nhau nếu đề cho không quá \(10\) cạnh.

Chỉ nén số bước thành phần dư khi các quy tắc tương lai và điều kiện đích thật sự chỉ phụ thuộc phần dư đó.

### 11.4. Thời gian modulo khác số cạnh modulo

Nếu đi qua cạnh mất \(w\) đơn vị thời gian, thời gian đổi theo \(r'=(r+w)\bmod P\), không phải luôn cộng \(1\).

Nếu cửa mở theo chu kỳ \(P\), cần xác định:

- Điều kiện kiểm tra ở thời điểm bắt đầu hay kết thúc bước đi.
- Có được đứng chờ không.
- Chờ có tốn chi phí và có giới hạn không.
- Quy tắc có thật sự lặp lại nguyên vẹn sau mỗi chu kỳ hay còn hạn chót theo thời gian tuyệt đối.

Một trạng thái modulo chỉ đúng khi bỏ số chu kỳ đã trôi qua không làm thay đổi lựa chọn tương lai và điều kiện đích. Nếu có hạn chót tuyệt đối, chỉ giữ phần dư có thể thiếu thông tin.

## 12. Tại sao lời giải trên đồ thị trạng thái đúng?

Muốn chứng minh một mô hình mở rộng, cần ba bước.

### 12.1. Mọi hành trình gốc hợp lệ tạo được một hành trình trạng thái

Bắt đầu từ trạng thái khởi tạo đúng. Sau mỗi thao tác gốc, cập nhật tài nguyên, cờ hoặc số bước đúng theo quy tắc.

Ví dụ dùng vé:

- Đi thường giữ số vé đã dùng.
- Dùng vé tăng số vé đã dùng một.
- Không vượt \(K\).

Mỗi thao tác đều có cạnh tương ứng trong đồ thị trạng thái, với đúng chi phí. Hành trình gốc hợp lệ vì thế tạo một hành trình tới tập đích có cùng tổng chi phí.

Điều này chứng minh mô hình không bỏ sót lời giải hợp lệ.

### 12.2. Mọi hành trình tới trạng thái đích chiếu xuống một hành trình gốc hợp lệ

Mỗi cạnh trạng thái phải đại diện cho một thao tác được đề cho phép. Điều kiện tài nguyên được kiểm tra trước khi tạo cạnh; cờ được cập nhật đúng; trạng thái cuối thỏa yêu cầu.

Khi bỏ thông tin lớp và giữ các thao tác gốc, ta được một hành trình hợp lệ có cùng chi phí.

Điều này chứng minh mô hình không tạo lời giải giả.

Nếu tạo cạnh từ lớp đã hết vé mà vẫn cho dùng vé, hoặc khởi tạo miễn phí nhiều mức nhiên liệu, chiều chứng minh này sẽ hỏng.

### 12.3. Thuật toán tìm đúng khoảng cách trên đồ thị mới

Sau khi hai phép chuyển đổi bảo toàn chi phí được thiết lập:

- BFS đúng nếu mọi cạnh trạng thái bằng \(1\).
- Dijkstra đúng nếu mọi cạnh trạng thái không âm.
- Quy hoạch động theo lớp đúng khi mọi cạnh đi sang lớp sau.
- Các trường hợp khác cần điều kiện của thuật toán tương ứng.

Khi ấy, min trên tập trạng thái đích bằng min trên mọi hành trình gốc hợp lệ.

Chứng minh “Dijkstra là đúng” chưa đủ nếu trạng thái thiếu thông tin. Cần chứng minh cả mô hình lẫn thuật toán.

## 13. Trạng thái bị trội: khi nào có thể loại bớt?

### 13.1. Cùng trạng thái thì giữ chi phí nhỏ nhất

Đây là phép loại an toàn cơ bản. Nếu cùng \((v,k)\), một nhãn có chi phí \(5\) trội nhãn có chi phí \(8\), vì chúng có cùng lựa chọn đi tiếp và cùng điều kiện đích.

Đó chính là lý do dùng một giá trị `dist[v][k]`.

### 13.2. Khác mức tài nguyên có thể có quan hệ trội, nhưng phải chứng minh

Với vé tùy chọn, giống nhau, chỉ có lợi khi giữ thêm, giả sử ở cùng đỉnh:

\[
c_1\le c_2,\qquad k_1\le k_2,
\]

trong đó \(c_i\) là tiền đã trả, \(k_i\) là số vé đã dùng. Nhãn thứ nhất trả không nhiều hơn và còn ít nhất số vé như nhãn thứ hai.

Nếu mọi đoạn đi tiếp hợp lệ của nhãn thứ hai có thể được nhãn thứ nhất thực hiện với chi phí không lớn hơn, nhãn thứ hai bị trội và có thể loại.

Tương tự, trong mô hình bình nhiên liệu mà mang thêm nhiên liệu không gây hại, một nhãn cùng đỉnh có:

- Chi phí đã trả không lớn hơn.
- Lượng nhiên liệu còn lại không ít hơn.

có thể trội một nhãn khác. Tuy nhiên, cần chứng minh có thể điều chỉnh các lần mua sau để không vi phạm dung tích và không tăng chi phí.

### 13.3. Điều kiện đúng \(K\) có thể phá quy tắc trội quen thuộc

Nếu bắt buộc dùng đúng \(K\) vé, giữ nhiều vé hơn chưa chắc luôn tốt hơn, vì còn nghĩa vụ phải tiêu chúng trước khi kết thúc.

Nếu có thời hạn, tài nguyên gây phí mang theo, điều kiện phải đến với một lượng chính xác, hoặc cơ chế tài nguyên đặc biệt, quan hệ trội cũng thay đổi.

Không loại một trạng thái chỉ vì:

- Nó tới cùng đỉnh muộn hơn.
- Nó có chi phí lớn hơn nhưng còn nhiều tài nguyên hơn.
- Nó có chi phí nhỏ hơn nhưng đã dùng nhiều tài nguyên hơn.

Đó là các đánh đổi cần so theo cả chi phí và khả năng đi tiếp.

### 13.4. Lưu nhãn không bị trội không tự có cận nhỏ

Có thể dùng danh sách các nhãn không bị trội ở mỗi đỉnh thay vì một bảng đầy đủ. Nhưng số nhãn còn lại trong trường hợp xấu nhất vẫn có thể lớn.

Nếu có nhiều tài nguyên độc lập, số tổ hợp hoặc số nhãn không bị trội có thể tăng rất nhanh. Cần có cận hoặc tính chất riêng của bài; một cấu trúc dữ liệu thưa không tự biến một không gian trạng thái quá lớn thành lời giải hiệu quả.

Trong nhiều bài có \(K\) nhỏ, bảng đầy đủ theo \((v,k)\) đơn giản hơn và dễ chứng minh hơn một cơ chế loại nhãn phức tạp.

## 14. Đếm số trạng thái và số cạnh trước khi cài đặt

### 14.1. Một chiều tài nguyên

Với \(n\) đỉnh và \(K+1\) mức tài nguyên:

\[
N'=n(K+1).
\]

Trong bài vé giảm một nửa:

- Mỗi cạnh gốc có \(K+1\) bản đi thường.
- Mỗi cạnh gốc có \(K\) bản dùng vé.

Vì vậy:

\[
M'=m(K+1)+mK=(2K+1)m.
\]

Với \(n=50\,000\), \(m=100\,000\), \(K=5\):

\[
N'=300\,000,\qquad
M'=1\,100\,000.
\]

Đây là số trạng thái và cạnh logic của đồ thị mới. Chương trình mẫu không lưu sẵn \(M'\) cạnh; nó sinh chúng khi mở rộng từng trạng thái.

### 14.2. Chi phí Dijkstra với bản ghi cũ trong heap

Cài đặt `priority_queue` ở mục 8 không có thao tác giảm khóa trực tiếp. Mỗi lần cải thiện, nó thêm một bản ghi mới rồi bỏ bản ghi cũ khi lấy ra.

Một cận trực tiếp là:

\[
O\bigl((N'+M')\log(N'+M'+1)\bigr)
\]

thời gian, với số bản ghi heap có thể lên tới \(O(M')\) trong trường hợp xấu nhất. Đây là cận phù hợp khi cần tính cả nhiều bản ghi của cùng một trạng thái.

Các cách trình bày thường viết \(O((N'+M')\log N')\) cho Dijkstra với cấu trúc hoặc giả thiết phù hợp. Khi ước lượng bộ nhớ cho chính cài đặt lazy heap, đừng mặc định heap chỉ có \(N'\) phần tử.

Bộ nhớ của chương trình mẫu gồm:

- Đồ thị gốc: \(O(n+m)\).
- Bảng khoảng cách: \(O(N')\).
- Heap lazy: có thể \(O(M')\).
- Mảng cha nếu bổ sung: \(O(N')\).

Sinh cạnh tại chỗ tiết kiệm việc lưu đồ thị mở rộng, nhưng không loại chi phí duyệt các chuyển hoặc bộ nhớ heap.

### 14.3. Nhiều chiều nhân với nhau

Nếu trạng thái là:

\[
(v,a,b,\text{mask}),
\]

với \(a\) có \(A+1\) giá trị, \(b\) có \(B+1\) giá trị và \(q\) bit cờ, cận số trạng thái là:

\[
N'=n(A+1)(B+1)2^q.
\]

Các chiều nhỏ riêng lẻ vẫn có thể tạo tích quá lớn. Ví dụ:

\[
n=100\,000,\qquad K=100\,000
\]

cho khoảng \(10^{10}\) trạng thái chỉ với một chiều đếm. Một mảng khoảng cách 8 byte cho mỗi trạng thái đã cần khoảng \(80\) GB dữ liệu thô.

Cần thay mô hình hoặc khai thác cấu trúc, không thể cấp phát trực tiếp theo cận đó trong một bài thi thông thường.

### 14.4. Ước tính byte, không chỉ ghi \(O(\cdot)\)

Với \(300\,000\) trạng thái:

- Một mảng `long long` 8 byte cần khoảng \(2{,}4\) MB dữ liệu thô.
- Một mảng `int` 4 byte cần khoảng \(1{,}2\) MB.
- Ba mảng cha, mã cạnh và thao tác có thể làm tổng tăng rõ rệt.
- Heap có thể giữ nhiều bản ghi và có dung lượng cấp phát dư.

Kích thước `tuple`, struct và phần đệm tùy môi trường. Dùng `sizeof` khi cần ước tính cấu trúc thật; không chỉ cộng kích thước các trường rồi xem đó là số byte chắc chắn.

Nếu chỉ cần đáp án, không lưu mảng truy vết. Nếu bài theo số bước chỉ cần min chi phí và chuyển phụ thuộc một lớp trước, dùng hai lớp có thể giảm bộ nhớ từ \(O(nK)\) xuống \(O(n)\).

### 14.5. Cẩn thận phép nhân khi cấp phát

Biểu thức:

~~~cpp
int total = n * (K + 1);
~~~

có thể tràn trước khi đưa vào vector nếu tích vượt miền `int`. Chọn kiểu cho phép tính theo cận thật:

~~~cpp
size_t total = static_cast<size_t>(n) * (K + 1);
~~~

Nhưng đổi sang `size_t` chỉ sửa vấn đề biểu diễn số; nó không làm một bảng quá lớn trở nên cấp phát được. Vẫn phải kiểm tra tổng byte và giới hạn bộ nhớ.

Tương tự, công thức đánh số phẳng phải dùng kiểu đủ rộng cho tích các chiều. Chương trình vé ở mục 8 dùng `int` vì đã có cận tối đa \(300\,000\) trạng thái.

## 15. Những lỗi mô hình và cài đặt thường gặp

### 15.1. Chỉ thêm chiều vào `dist` nhưng không thêm vào hàng đợi

Nếu hàng đợi chỉ lưu `u`, chương trình không biết lần xử lý đó đang thuộc lớp tài nguyên nào. Cần lưu đầy đủ trạng thái, hoặc lưu mã trạng thái có thể giải ngược.

Tương tự, cờ đã chốt hoặc mảng thăm của Dijkstra phải gắn với toàn bộ trạng thái, không chỉ đỉnh gốc.

### 15.2. Khởi tạo tất cả lớp nguồn bằng \(0\)

Điều này có thể tương đương đã dùng vé, đã đạt số bước, đã có nhiên liệu hoặc đã hoàn thành một điều kiện một cách miễn phí.

Chỉ khởi tạo các trạng thái thật sự hợp lệ ở thời điểm bắt đầu.

### 15.3. Lấy sai tập đích

Ví dụ:

- Đề cho tối đa \(K\), nhưng chỉ đọc lớp \(K\).
- Đề bắt buộc dùng kỹ năng, nhưng lấy min cả lớp chưa dùng.
- Đề cần số bước chẵn, nhưng dừng ở đích có parity lẻ.
- Đề yêu cầu nhiên liệu dự trữ, nhưng chấp nhận bình rỗng.

Xác định tập trạng thái đích ngay trong phần mô hình trước khi viết điều kiện dừng.

### 15.4. Coi “một lượt” là “một cạnh” dù cập nhật tại chỗ

Trong bài giới hạn số cạnh, cập nhật tại chỗ có thể đi nhiều cạnh trong cùng lượt. Cần đọc lớp cũ và ghi lớp mới.

Đừng mang cách cập nhật của Bellman-Ford thông thường sang ràng buộc đúng số bước mà bỏ phân tích này.

### 15.5. Dùng kỹ năng nhiều lần trên cùng một bước

Nếu đề chỉ cho một vé trên một lần đi, chuyển phải tăng lớp đúng một lần và tạo chi phí giảm đúng một lần. Không tạo tùy ý cạnh vừa đổi lớp vừa tiếp tục áp giảm trên cùng trọng số nếu đề không cho phép.

Nếu muốn dùng nhiều tài nguyên trên một bước, số lượng và công thức phải được mô tả rõ trong cạnh trạng thái.

### 15.6. Tài nguyên bị tiêu ở sai thời điểm

Ví dụ phá vật cản khi **đi vào ô mới** khác với phá theo ô đang đứng. Đọc dữ liệu của ô đích chuyển, không phải ô nguồn chuyển, khi quy tắc tiêu hao gắn với ô đi vào.

Trong bài nhiên liệu, kiểm tra đủ nhiên liệu trước khi di chuyển và trừ đúng tiêu hao. Không cho lượng nhiên liệu âm rồi mong một lần mua sau khắc phục hành trình không hợp lệ.

### 15.7. Chọn BFS vì đồ thị gốc không trọng số

Một thao tác mới miễn phí tạo cạnh \(0\). Một thao tác mua tạo cạnh có giá thay đổi. Thuật toán phải theo trọng số của chuyển trạng thái.

BFS thường chỉ đúng khi mọi chuyển có cùng chi phí đơn vị theo mục tiêu đang tối ưu.

### 15.8. Truy vết bằng một cha trên mỗi đỉnh gốc

Các lớp có thể có cha khác nhau và thao tác khác nhau. Lưu cha theo toàn bộ trạng thái, chọn đúng lớp đích rồi truy vết tới đúng trạng thái đầu.

Nếu đoạn truy vết lặp lại đỉnh gốc ở lớp khác, chưa chắc đó là lỗi. Cần kiểm tra lặp trạng thái và quy tắc hành trình của đề.

### 15.9. Loại trạng thái bằng một tiêu chí đơn

Một trạng thái đắt hơn nhưng còn nhiều tài nguyên có thể cần thiết. Một trạng thái dùng ít tài nguyên hơn nhưng chưa thỏa điều kiện bắt buộc có thể không thay thế được trạng thái khác.

Muốn loại nhãn, chứng minh mọi đoạn đi tiếp của nhãn bị loại có thể được thay thế với chi phí không lớn hơn.

### 15.10. Dựng toàn bộ đồ thị lớp một cách không cần thiết

Nếu mỗi trạng thái có thể sinh chuyển từ danh sách kề gốc, thường không cần nhân bản toàn bộ danh sách cạnh trong bộ nhớ.

Tuy nhiên, vẫn tính số cạnh logic để đánh giá thời gian. “Không lưu cạnh” không có nghĩa “không phải xét cạnh”.

## 16. Bộ kiểm thử để phát hiện thiếu trạng thái

### 16.1. Tới cùng đỉnh với hai mức tài nguyên

Dùng ví dụ vé miễn phí ở mục 2:

~~~text
s -> a, chi phí 5
a -> t, chi phí 100
Một vé đi miễn phí trên một cạnh.
~~~

Đáp án là \(5\), bằng cách trả cạnh đầu rồi dùng vé ở cạnh sau.

Ca này đánh trực tiếp vào lời giải chỉ giữ khoảng cách nhỏ nhất ở `a` mà bỏ mức tài nguyên.

Đối với chương trình vé giảm một nửa ở mục 8, đáp án tương ứng là \(55\), vì quy tắc vé khác nhau.

### 16.2. \(K=0\)

Không có tài nguyên đặc biệt. Lời giải phải trở về bài đường đi ngắn nhất thông thường:

- Không tạo chuyển dùng vé.
- Không phá vật cản.
- Với giới hạn số cạnh \(K=0\), chỉ hành trình không dùng cạnh nào được chấp nhận.

Ca này kiểm tra chiều lớp và điều kiện biên.

### 16.3. Tối đa khác với đúng

Đồ thị chỉ có một đỉnh \(s=t\), không có cạnh.

- Có thể dùng không quá một vé: đáp án \(0\).
- Bắt buộc dùng đúng một vé trên một lần đi cạnh: không có hành trình hợp lệ.
- Cần đúng \(0\) cạnh: đáp án \(0\).
- Cần đúng \(1\) cạnh: không có hành trình hợp lệ.

Một ca nhỏ như vậy có thể phát hiện việc lấy sai tập đích mà không cần đồ thị phức tạp.

### 16.4. Có đường gốc nhưng không có đường thỏa ràng buộc

Đường \(0\to1\to2\), không có cạnh khác.

- Với tối đa một cạnh từ \(0\) tới \(2\): không hợp lệ.
- Với tối đa hai cạnh: hợp lệ.
- Với đúng ba cạnh: không hợp lệ.

Khả năng tới trong đồ thị gốc không đủ để kết luận khả năng tới trong đồ thị trạng thái.

### 16.5. Chi phí đặc biệt bằng \(0\)

Trong chương trình vé giảm một nửa:

~~~text
2 1 1 0 1
0 1 1
~~~

Đầu ra là:

~~~text
0
~~~

Ca này kiểm tra phép chia nguyên, cạnh trọng số \(0\) và việc không dùng BFS thường cho một đồ thị có chuyển \(0\) lẫn chuyển dương.

### 16.6. Chỉ số lớp cuối và đường không tới được

Tạo một ca cần dùng đủ \(K\) tài nguyên mới đi được, để kiểm tra lớp \(K\) đã cấp phát và được xét.

Tạo thêm một ca đích hoàn toàn không tới được, để kiểm tra rằng `INF` hoặc \(-1\) vẫn được giữ đúng và không được mang vào phép cộng.

### 16.7. Một điều kiện đã đúng ngay tại nguồn

Nếu nguồn thuộc tập đặc biệt, cờ bắt đầu phải bằng \(1\). Nếu nguồn không thuộc tập, cờ bắt đầu bằng \(0\).

Nếu nguồn cũng là đích, kết quả phụ thuộc điều kiện đã thỏa từ đầu hay chưa và quy ước đề có tính lần đứng tại nguồn hay không.

### 16.8. Trọng số âm trong bài giới hạn cạnh

Một đỉnh có khuyên trọng số \(-2\), nguồn trùng đích, giới hạn tối đa ba cạnh.

Đáp án là \(-6\), dùng khuyên ba lần. Không phải \(-\infty\), vì số bước bị chặn; cũng không phải \(0\), vì hành trình rỗng chưa chắc tối ưu.

Ca này giúp kiểm tra đồng thời ý nghĩa giới hạn bước và việc chọn quy hoạch động theo lớp thay vì Dijkstra với cạnh âm.

## 17. Đối chiếu tự động và đọc kết quả chấm

### 17.1. Dựng đồ thị trạng thái thật trên dữ liệu rất nhỏ

Khi tự phát triển lời giải, có thể dùng một bộ kiểm tra độc lập:

1. Liệt kê mọi trạng thái nhỏ.
2. Dựng rõ từng cạnh chuyển.
3. Chạy một thuật toán chuẩn phù hợp trên đồ thị đó.
4. So với lời giải sinh cạnh tại chỗ.

Cách này đặc biệt hữu ích để kiểm tra:

- Đánh số phẳng và giải ngược.
- Cập nhật tài nguyên.
- Điều kiện nguồn và tập đích.
- Số cạnh chuyển khi dùng hoặc không dùng kỹ năng.

Không cần dựng toàn bộ đồ thị lớn trong lời giải nộp chỉ để làm giống bộ đối chiếu nhỏ.

### 17.2. Kiểm tra hành trình khôi phục

Nếu có in minh chứng:

- Trạng thái đầu đúng.
- Mọi bước là thao tác được phép.
- Tài nguyên không âm và không vượt dung lượng.
- Số lần dùng không vượt giới hạn.
- Cờ đổi đúng thời điểm.
- Trạng thái cuối thuộc tập đích.
- Tổng chi phí các thao tác bằng đáp án.

Chỉ kiểm tra dãy đỉnh gốc có các cạnh nối nhau là chưa đủ; nó không kiểm tra số vé, nhiên liệu hoặc điều kiện đã dùng.

### 17.3. Bảng khoanh vùng lỗi

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Đáp án quá lớn | Có loại mất trạng thái đắt hơn nhưng còn tài nguyên không? |
| Đáp án nhỏ hơn mọi hành trình hợp lệ | Có khởi tạo miễn phí nhiều lớp hoặc cho dùng quá tài nguyên không? |
| Sai khi \(K=0\) | Có cấp phát \(K+1\) lớp và xử lý lớp \(0\) không? |
| Sai khi cần đúng \(K\) | Có lấy nhầm min tất cả lớp đích không? |
| Sai khi nguồn trùng đích | Điều kiện đích đã đủ chưa? Có cạnh âm và số bước hữu hạn không? |
| Sai khi cạnh giảm giá thành \(0\) | Có dùng BFS thường hoặc chốt sai trạng thái không? |
| Sai ở bài giới hạn số cạnh | Có cập nhật tại chỗ để đi nhiều cạnh trong một lượt không? |
| Runtime Error | Mã trạng thái có vượt biên, tích kích thước có tràn, hoặc chỉ số tài nguyên có âm không? |
| Memory Limit Exceeded | Có nhân quá nhiều chiều, dựng toàn bộ cạnh lớp hoặc quên heap nhiều bản ghi không? |
| Time Limit Exceeded | Có tính số trạng thái và cạnh mới, hay chỉ dùng \(n,m\) gốc để ước lượng? |
| Truy vết không khớp chi phí | Có lưu cha theo đỉnh thay vì theo trạng thái không? |

## 18. Bài tập tự luyện

### Bài 1 — Hai loại vé

Đường có hướng gồm hai cạnh:

~~~text
0 -> 1, chi phí 8
1 -> 2, chi phí 30
~~~

1. Với một vé đi miễn phí một cạnh, chi phí nhỏ nhất là bao nhiêu?
2. Với một vé giảm một nửa, lấy phần nguyên xuống, chi phí nhỏ nhất là bao nhiêu?
3. Trạng thái có thay đổi giữa hai bài không? Phần nào của mô hình thay đổi?

### Bài 2 — Đúng và tối đa số cạnh

Các cạnh:

~~~text
0 -> 1, chi phí 4
1 -> 2, chi phí -7
0 -> 2, chi phí 1
~~~

Nguồn \(0\), đích \(2\).

1. Chi phí bằng đúng một cạnh?
2. Chi phí bằng đúng hai cạnh?
3. Chi phí bằng không quá hai cạnh?
4. Vì sao cần đọc lớp cũ khi chuyển?

### Bài 3 — Chẵn lẻ

Đồ thị có hướng là chu trình \(0\to1\to2\to0\), mỗi cạnh tốn \(1\).

1. Từ \(0\) tới \(1\), số cạnh ít nhất không ràng buộc là bao nhiêu?
2. Nếu số cạnh phải chẵn, đáp án là bao nhiêu?
3. Nêu trạng thái đầu, chuyển và trạng thái đích.

### Bài 4 — Điều kiện đã sử dụng

Có một kỹ năng chỉ dùng được khi đi qua một cạnh và bắt buộc dùng đúng một lần. Nguồn trùng đích, đồ thị không có cạnh.

1. Có đáp án \(0\) không?
2. Lớp đích cần kiểm tra là gì?
3. Nếu kỹ năng trở thành tùy chọn, đáp án thay đổi thế nào?

### Bài 5 — Tính kích thước

Có \(n=20\,000\), \(m=60\,000\), \(K=3\), bài vé giảm giá giống mục 8.

1. Có bao nhiêu trạng thái?
2. Có bao nhiêu cạnh trạng thái logic?
3. Một mảng khoảng cách 8 byte mỗi trạng thái chiếm bao nhiêu byte dữ liệu thô?
4. Vì sao đó chưa phải tổng bộ nhớ chương trình?

### Bài 6 — Loại nhãn

Ở cùng một đỉnh trong bài vé tùy chọn:

~~~text
A: đã trả 10, dùng 0 vé
B: đã trả 12, dùng 1 vé
C: đã trả 7,  dùng 1 vé
~~~

Giả sử tổng có hai vé, giữ thêm vé không gây hại và mọi quy tắc khác giống nhau.

1. A có trội B không?
2. A có trội C không?
3. Vì sao không thể chỉ giữ nhãn có chi phí nhỏ nhất trong cả ba?

## 19. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Vé miễn phí nên dùng cho cạnh \(30\), tổng \(8\).

Vé giảm một nửa nên dùng cho cạnh \(30\), tổng \(8+15=23\). Nếu dùng cho cạnh \(8\), tổng \(4+30=34\).

Trạng thái vẫn là \((v,\text{đã dùng vé hay chưa})\). Chi phí chuyển dùng vé thay từ \(0\) thành \(\lfloor w/2\rfloor\).

### Bài 2

- Đúng một cạnh: \(1\), dùng cạnh trực tiếp.
- Đúng hai cạnh: \(4-7=-3\).
- Không quá hai cạnh: \(-3\).

Đọc lớp cũ bảo đảm mỗi lần tăng lớp tương ứng đúng một cạnh. Nếu dùng giá trị vừa cập nhật của cùng lượt, có thể dùng hai cạnh nhưng ghi như chỉ một bước.

### Bài 3

Không ràng buộc: một cạnh.

Cần chẵn: bốn cạnh, theo hành trình \(0\to1\to2\to0\to1\).

Trạng thái đầu \((0,0)\), mỗi cạnh đổi parity, đích \((1,0)\).

### Bài 4

Không có đáp án hợp lệ vì không có cạnh để dùng kỹ năng. Trạng thái \((t,1)\) không tới được dù \((s,0)\) cũng có đỉnh gốc là đích.

Nếu kỹ năng tùy chọn, hành trình rỗng hợp lệ và có chi phí \(0\).

### Bài 5

\[
N'=20\,000\cdot4=80\,000.
\]

\[
M'=(2\cdot3+1)\cdot60\,000=420\,000.
\]

Mảng khoảng cách:

\[
80\,000\cdot8=640\,000\text{ byte}.
\]

Còn phải tính danh sách kề, heap, dung lượng cấp phát dư, mảng cha nếu dùng và các cấu trúc quản lý khác.

### Bài 6

A trội B: trả ít hơn và còn nhiều vé hơn.

A không tự trội C vì A trả nhiều hơn, dù còn nhiều vé hơn. C cũng không tự trội A vì đã tiêu thêm một vé.

Chỉ giữ C vì chi phí hiện tại nhỏ nhất có thể làm mất khả năng tiết kiệm lớn ở đoạn sau bằng vé còn lại của A. Có thể loại B, nhưng cần giữ cả A và C nếu chưa có một lập luận mạnh hơn.

## 20. Quy trình mô hình hóa khi gặp đề mới

1. **Tìm chỗ mà lịch sử ảnh hưởng tương lai:** tài nguyên, số bước, cờ, vật phẩm hoặc thời gian.
2. **Chọn thông tin tóm tắt đủ:** hai lịch sử cùng trạng thái phải có cùng lựa chọn và điều kiện đi tiếp.
3. **Định nghĩa rõ từng chiều:** đã dùng hay còn lại; đúng số bước hay chỉ modulo.
4. **Viết trạng thái bắt đầu:** kể cả điều kiện đã đúng ngay tại nguồn.
5. **Liệt kê từng chuyển:** điều kiện hợp lệ, tài nguyên đổi thế nào và chi phí bao nhiêu.
6. **Viết tập trạng thái đích:** tối đa, đúng, ít nhất hoặc cờ bắt buộc.
7. **Đếm số trạng thái và cạnh mới:** dùng tích các chiều, không chỉ \(n,m\) gốc.
8. **Chọn thuật toán theo cạnh mới:** BFS, 0-1 BFS, Dijkstra, quy hoạch động theo lớp hoặc phương án phù hợp khác.
9. **Lưu hàng đợi, khoảng cách và cha theo toàn bộ trạng thái.**
10. **Chỉ loại nhãn khi có chứng minh trội.**
11. **Thử các phản ví dụ nhỏ:** cùng đỉnh khác tài nguyên, \(K=0\), nguồn trùng đích, đúng khác tối đa và chuyển có chi phí \(0\).
12. **Đối chiếu hành trình và tài nguyên:** không chỉ kiểm tra dãy đỉnh gốc.

Một đỉnh trong đồ thị đầu vào có thể đại diện cho nhiều tình huống khác nhau. Mở rộng trạng thái giúp tách đúng những tình huống đó; khi chuyển tiếp, nguồn, tập đích và thuật toán đều khớp mô hình, bài toán có ràng buộc trở thành một bài đường đi ngắn nhất chuẩn trên đồ thị mới.
