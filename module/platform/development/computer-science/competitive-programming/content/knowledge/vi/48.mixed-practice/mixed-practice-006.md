# Mô hình hóa bài toán phân bổ bằng ghép cặp hoặc luồng

Trong một bài phân công, phần khó thường không phải là viết thuật toán tìm luồng. Phần khó là xác định đúng một đơn vị quyết định, những tài nguyên mà quyết định ấy tiêu thụ, và các ràng buộc phải được giữ đồng thời.

Bài này thuộc phần thực hành tổng hợp của lập trình thi đấu. Ta đi từ một đề phân bổ đến mô hình đồ thị, chứng minh mô hình tương đương với đề, chọn thuật toán theo ràng buộc, cài đặt C++17 và thiết kế ca kiểm thử trước khi nộp bài.

## 1. Mục tiêu và kiến thức nền

Sau bài này, bạn cần làm được:

- Nhận ra ghép cặp hai phía trong đề không dùng từ “đồ thị”.
- Chuyển hạn ngạch một người nhận nhiều việc thành dung lượng cạnh.
- Giải thích vì sao cạnh ngược giúp sửa một phân công đã chọn.
- Khôi phục phương án, không chỉ in giá trị luồng lớn nhất.
- Nhận biết những yêu cầu không còn được giải đúng bằng luồng cực đại thông thường.

Kiến thức nền: danh sách kề, BFS, DFS, độ phức tạp và số nguyên 64 bit. Nếu chưa học luồng, có thể hiểu trước rằng một mạng luồng có nguồn `s`, đích `t` và các cạnh có dung lượng; lượng đi qua một cạnh không vượt dung lượng, lượng vào bằng lượng ra ở mọi đỉnh ngoài `s, t`.

## 2. Bài toán thực hành: phân công công việc

Có `n` công việc và `m` nhân viên:

- Mỗi công việc được giao cho **tối đa một** nhân viên.
- Nhân viên `j` nhận tối đa `q[j]` công việc.
- Có `p` cặp tương thích `(i, j)`: nhân viên `j` có thể làm công việc `i`.
- Mỗi công việc chiếm đúng một suất trong hạn ngạch của nhân viên nhận nó.
- Mục tiêu là giao được nhiều công việc nhất, sau đó xuất một phương án đạt số lượng ấy.

Một phương án hợp lệ không nhất thiết giao hết mọi công việc. Nếu đề yêu cầu giao hết, ta kiểm tra xem số lượng tối ưu có bằng `n` hay không.

### Định dạng dữ liệu

Dòng đầu chứa `n m p`.

Dòng thứ hai chứa `m` số `q[1], q[2], ..., q[m]`.

Mỗi trong `p` dòng tiếp theo chứa một cặp `i j`, với `1 <= i <= n`, `1 <= j <= m`. Không có cặp trùng nhau.

Ràng buộc cho bài thực hành:

- `1 <= n, m <= 2000`.
- `0 <= p <= min(n * m, 200000)`.
- `0 <= q[j] <= 10^9`.

### Kết quả

- Dòng đầu in số công việc được giao lớn nhất.
- Dòng thứ hai in `n` số: số thứ `i` là nhân viên nhận công việc `i`, hoặc `0` nếu công việc ấy chưa được giao.
- Nếu có nhiều phương án, in phương án bất kỳ.

### Ví dụ

**Input**

```text
6 3 8
2 2 2
1 1
1 2
2 1
3 2
4 2
4 3
5 3
6 3
```

**Một output hợp lệ**

```text
6
1 1 2 2 3 3
```

Nhân viên 1 nhận việc 1 và 2; nhân viên 2 nhận việc 3 và 4; nhân viên 3 nhận việc 5 và 6. Mọi cặp đều tương thích, mỗi người nhận đúng hai việc.

Trước khi đọc lời giải, hãy thử trả lời: nếu giao việc 1 cho nhân viên 2 từ đầu, có cần bỏ quyết định đó để giao hết sáu việc không?

## 3. Chọn mô hình từ các ràng buộc

### 3.1. Khi nào là ghép cặp hai phía?

Đặt công việc ở phía trái và nhân viên ở phía phải. Nối cạnh khi một người có thể nhận một việc.

Nếu mỗi công việc và mỗi nhân viên đều chỉ được xuất hiện trong tối đa một cặp đã chọn, đây là **ghép cặp hai phía**. Một ghép cặp là tập cạnh không chung đầu mút.

Điều cần kiểm tra không phải tên gọi của hai tập, mà là các quyết định có thực sự chỉ đi từ tập này sang tập kia hay không. Ví dụ, sinh viên với đề tài và đơn hàng với tài xế đều có thể cho cùng một cấu trúc.

Không được mặc định một đồ thị bất kỳ là hai phía. Nếu đối tượng có thể ghép với nhau trong cùng một tập và xuất hiện chu trình lẻ, thuật toán ghép cặp hai phía không áp dụng trực tiếp.

### 3.2. Vì sao bài thực hành cần dung lượng?

Trong bài này, nhân viên có thể nhận nhiều việc, nên không thể đánh dấu một nhân viên là “đã dùng” ngay sau lần phân công đầu tiên.

Có thể tách nhân viên `j` thành `q[j]` bản sao, mỗi bản sao nhận một việc. Cách nghĩ này đúng về mặt ý tưởng, nhưng không phù hợp khi `q[j]` đến `10^9`: số đỉnh và số cạnh có thể phình quá lớn.

Luồng biểu diễn toàn bộ các suất ấy bằng **một cạnh có dung lượng `q[j]`**. Hạn ngạch lớn không bắt buộc mạng phải lớn.

### 3.3. Bảng chọn nhanh

| Cấu trúc yêu cầu | Mô hình nên xem xét |
|---|---|
| Hai phía, mỗi đối tượng dùng tối đa một lần | Ghép cặp hai phía |
| Một phía hoặc cả hai phía có hạn ngạch nguyên | Luồng cực đại trên mạng hai phía có dung lượng |
| Vừa muốn số lượng lớn nhất, vừa muốn tổng chi phí nhỏ nhất | Luồng chi phí nhỏ nhất với giá trị luồng phù hợp |
| Mỗi đối tượng phải nhận ít nhất một lượng và tối đa một lượng | Luồng có cận dưới, thường đưa về bài toán tuần hoàn khả thi |
| Một công việc có kích thước và phải nằm trọn ở một nơi | Không mặc định dùng luồng đơn vị; có thể là bài toán phân công nguyên khó hơn |
| Nhiều nhóm hạn ngạch chồng chéo không tạo thành cấu trúc tầng | Cần phân tích riêng, không tự động là luồng |

Tên thuật toán chỉ xuất hiện sau khi đã hiểu đúng các điều kiện trong đề.

## 4. Dựng mạng luồng cho bài thực hành

Tạo các đỉnh:

- Một nguồn `s`.
- Một đỉnh `A[i]` cho mỗi công việc.
- Một đỉnh `B[j]` cho mỗi nhân viên.
- Một đích `t`.

Thêm các cạnh có hướng:

| Cạnh | Dung lượng | Ý nghĩa |
|---|---:|---|
| `s -> A[i]` | 1 | Công việc `i` chỉ được chọn tối đa một lần |
| `A[i] -> B[j]` nếu tương thích | 1 | Cho phép phân công công việc `i` cho nhân viên `j` |
| `B[j] -> t` | `q[j]` | Nhân viên `j` nhận tối đa `q[j]` công việc |

Một đường `s -> A[i] -> B[j] -> t` mang một đơn vị luồng biểu diễn một lần phân công.

```text
                 1 nếu tương thích
s --1--> A[i] ----------------------> B[j] --q[j]--> t
```

Số đỉnh là:

```text
V = n + m + 2
```

Số cạnh gốc là:

```text
E = n + p + m
```

Cài đặt mạng dư sẽ lưu thêm một cạnh ngược cho mỗi cạnh gốc, tức `2E` bản ghi cạnh. Không nhầm `p` với số cạnh của toàn bộ mạng.

### 4.1. Tại sao cạnh nguồn phải có dung lượng 1?

Nếu bỏ giới hạn ở `s -> A[i]`, một công việc có thể gửi luồng đến hai nhân viên khác nhau. Mô hình lúc đó cho phép giao cùng một việc nhiều lần, trái với đề.

### 4.2. Tại sao cần đỉnh công việc riêng?

Nếu chỉ đếm tổng số công việc và tổng hạn ngạch, ta mất thông tin tương thích. Điều kiện `sum(q) >= n` là cần để giao hết, nhưng không đủ.

Ví dụ: ba công việc đều chỉ phù hợp với nhân viên 1, người này nhận tối đa hai việc. Nhân viên 2 còn một trăm suất cũng không giải quyết được nút thắt đó.

### 4.3. Vì sao dùng số nguyên?

Mọi dung lượng đều nguyên. Thuật toán tăng luồng bắt đầu từ luồng 0 và chỉ tăng một lượng nguyên trên các đường tăng nên thu được luồng nguyên.

Trong mạng này, cạnh phân công có dung lượng 1 nên luồng trên nó chỉ là 0 hoặc 1. Không có tình huống “giao nửa công việc” trong phương án khôi phục.

## 5. Chứng minh mô hình tương đương với đề

Để tránh dựng một mạng trông hợp lý nhưng giải nhầm bài, cần chứng minh cả hai chiều.

### Chiều 1: Từ phân công hợp lệ sang luồng

Với mỗi việc `i` được giao cho người `j`, gửi một đơn vị theo:

```text
s -> A[i] -> B[j] -> t
```

- Một việc được giao tối đa một lần nên cạnh nguồn không vượt dung lượng 1.
- Chỉ dùng cặp tương thích nên cạnh giữa hai phía tồn tại.
- Người `j` nhận không quá `q[j]` việc nên cạnh đi đến đích không vượt dung lượng.
- Ở mỗi đỉnh công việc và nhân viên, lượng vào bằng lượng ra.

Nếu phương án giao được `k` việc, ta tạo được luồng giá trị `k`.

### Chiều 2: Từ luồng nguyên sang phân công

Với mỗi cạnh `A[i] -> B[j]` mang một đơn vị luồng, giao việc `i` cho người `j`.

- Tổng luồng vào `A[i]` không quá 1, nên không thể chọn hai nhân viên cho cùng một việc.
- Cạnh giữa hai phía chỉ có khi tương thích.
- Tổng luồng qua `B[j]` không quá `q[j]`, nên không vượt hạn ngạch.
- Mỗi đơn vị đến đích tương ứng với đúng một việc được giao.

Do đó, luồng giá trị `k` tạo được một phân công hợp lệ với `k` việc.

**Kết luận:** tối đa hóa số việc được giao tương đương với tìm luồng cực đại trong mạng đã dựng.

## 6. Đường tăng: cách sửa một quyết định tham lam

Một chiến lược dễ nghĩ là duyệt công việc, giao cho người tương thích đầu tiên còn chỗ rồi không đổi nữa. Chiến lược này có thể mắc kẹt.

Với ví dụ đầu bài, giả sử tham lam tạo:

- Việc 1 giao cho người 2.
- Việc 2 giao cho người 1.
- Việc 3 giao cho người 2.
- Việc 4 và 5 giao cho người 3.
- Việc 6 không còn chỗ.

Phương án mới chỉ giao được năm việc, nhưng đáp án là sáu.

Có thể sửa theo chuỗi:

1. Chuyển việc 1 từ người 2 sang người 1.
2. Chuyển việc 4 từ người 3 sang người 2.
3. Giao việc 6 cho người 3.

Trong mạng dư, chuỗi điều chỉnh đó là đường tăng:

```text
s -> A[6] -> B[3] -> A[4] -> B[2] -> A[1] -> B[1] -> t
```

Các bước `B[3] -> A[4]` và `B[2] -> A[1]` là cạnh ngược. Đi qua cạnh ngược nghĩa là hủy một phần luồng cũ để dùng tài nguyên theo cách khác, không phải tạo thêm một cặp tương thích mới trong đề.

Vì vậy:

- “Hiện không có người còn chỗ nhận việc này” chưa đủ kết luận vô nghiệm.
- Cần xét khả năng đổi một chuỗi phân công.
- Cạnh ngược phải được cập nhật đồng bộ với cạnh xuôi.

Đây cũng là ý tưởng của đường tăng trong thuật toán ghép cặp hai phía.

## 7. Chọn thuật toán trong giới hạn thời gian và bộ nhớ

### 7.1. Trường hợp mọi hạn ngạch bằng 1

Nếu mọi `q[j] = 1`, có thể dùng:

- **Kuhn:** tìm đường tăng bằng DFS, cài đặt ngắn; giới hạn thường dùng là `O(n * p)` trong trường hợp xấu, chưa kể khởi tạo các mảng.
- **Hopcroft–Karp:** tìm nhiều đường tăng theo từng pha; độ phức tạp `O(p * sqrt(n + m))`, ngoài chi phí tạo danh sách và khởi tạo.

Kuhn phù hợp dữ liệu nhỏ. Với nhiều đỉnh và cạnh, Hopcroft–Karp thường là lựa chọn chuyên biệt tốt hơn.

### 7.2. Trường hợp có hạn ngạch

Dinic là một lựa chọn tổng quát:

1. BFS trên các cạnh còn dung lượng để dựng đồ thị mức.
2. DFS chỉ đi theo cạnh tăng đúng một mức.
3. Tiếp tục đẩy cho đến khi pha hiện tại không còn đường tăng phù hợp.
4. Dựng lại mức và lặp.

Giới hạn tổng quát của Dinic là `O(V^2 * E)`; bộ nhớ `O(V + E)`. Đây là giới hạn xấu nhất, không phải số phép toán chắc chắn sẽ xảy ra trên mọi mạng phân công.

Trong mạng bài này, mỗi đường tăng từ nguồn đẩy được một đơn vị vì các cạnh ra khỏi nguồn có dung lượng 1. Tổng giá trị luồng không vượt `n`, dù một hạn ngạch có thể rất lớn.

Không nên lấy độ phức tạp chuyên biệt của ghép cặp một-một rồi áp nguyên cho mọi mạng có hạn ngạch. Khi gặp bộ dữ liệu lớn hơn bài thực hành, cần cân nhắc cấu trúc mạng, thời gian chấm và chi phí cài đặt thực tế.

### 7.3. Hai chi tiết quan trọng của Dinic

**Con trỏ cạnh hiện tại:** mỗi đỉnh giữ vị trí cạnh tiếp theo cần thử. Trong một pha, không duyệt lại từ đầu những cạnh đã chứng minh không đẩy thêm được luồng theo đồ thị mức.

**Cạnh ngược:** nếu đẩy `x` qua cạnh xuôi, giảm dung lượng dư cạnh xuôi đi `x`, tăng dung lượng dư cạnh ngược lên `x`.

Nếu chỉ cập nhật cạnh xuôi, thuật toán không sửa được quyết định cũ và có thể cho kết quả giống một cách tham lam sai.

## 8. Cài đặt đầy đủ bằng C++17

Quy ước đánh số:

- Nguồn là 0.
- Công việc là `1..n`.
- Nhân viên `j` là `n + j`.
- Đích là `n + m + 1`.

Mỗi khi thêm cạnh tương thích, lưu chỉ số cạnh trong danh sách kề của công việc. Sau khi tìm luồng, cạnh phân công có dung lượng dư 0 là cạnh đã được dùng, vì dung lượng ban đầu của nó bằng 1.

```cpp
#include <bits/stdc++.h>
using namespace std;

using int64 = long long;

struct Dinic {
    struct Edge {
        int to;
        int rev;
        int64 cap; // Dung luong con lai trong mang du.
    };

    int N;
    vector<vector<Edge>> g;
    vector<int> level, ptr;

    explicit Dinic(int vertices)
        : N(vertices), g(vertices), level(vertices), ptr(vertices) {}

    // Tra ve chi so canh xuoi trong g[u].
    // Mang phan cong nay khong co canh tu mot dinh den chinh no.
    int addEdge(int u, int v, int64 cap) {
        int indexU = (int)g[u].size();
        int indexV = (int)g[v].size();

        g[u].push_back({v, indexV, cap});
        g[v].push_back({u, indexU, 0});

        return indexU;
    }

    bool bfs(int s, int t) {
        fill(level.begin(), level.end(), -1);
        queue<int> qu;
        level[s] = 0;
        qu.push(s);

        while (!qu.empty()) {
            int u = qu.front();
            qu.pop();

            for (const Edge &e : g[u]) {
                if (e.cap > 0 && level[e.to] == -1) {
                    level[e.to] = level[u] + 1;
                    qu.push(e.to);
                }
            }
        }

        return level[t] != -1;
    }

    int64 dfs(int u, int t, int64 pushed) {
        if (pushed == 0) return 0;
        if (u == t) return pushed;

        for (int &cid = ptr[u]; cid < (int)g[u].size(); ++cid) {
            Edge &e = g[u][cid];

            if (e.cap == 0 || level[e.to] != level[u] + 1) {
                continue;
            }

            int64 sent = dfs(e.to, t, min(pushed, e.cap));
            if (sent == 0) continue;

            e.cap -= sent;
            g[e.to][e.rev].cap += sent;
            return sent;
        }

        return 0;
    }

    int64 maxFlow(int s, int t) {
        int64 flow = 0;
        const int64 INF = numeric_limits<int64>::max() / 4;

        while (bfs(s, t)) {
            fill(ptr.begin(), ptr.end(), 0);

            while (int64 pushed = dfs(s, t, INF)) {
                flow += pushed;
            }
        }

        return flow;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, p;
    cin >> n >> m >> p;

    vector<int64> quota(m + 1);
    for (int j = 1; j <= m; ++j) {
        cin >> quota[j];
    }

    int source = 0;
    int sink = n + m + 1;
    Dinic dinic(sink + 1);

    for (int i = 1; i <= n; ++i) {
        dinic.addEdge(source, i, 1);
    }

    for (int j = 1; j <= m; ++j) {
        dinic.addEdge(n + j, sink, quota[j]);
    }

    // options[i] gom (nhan vien, chi so canh trong g[i]).
    vector<vector<pair<int, int>>> options(n + 1);

    for (int k = 0; k < p; ++k) {
        int i, j;
        cin >> i >> j;

        int edgeIndex = dinic.addEdge(i, n + j, 1);
        options[i].push_back({j, edgeIndex});
    }

    int64 answer = dinic.maxFlow(source, sink);

    vector<int> assigned(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        for (auto [j, edgeIndex] : options[i]) {
            if (dinic.g[i][edgeIndex].cap == 0) {
                assigned[i] = j;
                break;
            }
        }
    }

    cout << answer << '\n';
    for (int i = 1; i <= n; ++i) {
        if (i > 1) cout << ' ';
        cout << assigned[i];
    }
    cout << '\n';
}
```

### Giải thích các lựa chọn cài đặt

- `long long` được dùng cho dung lượng và giá trị luồng. Riêng bài này đáp án không vượt `n`, nhưng dùng cùng kiểu 64 bit giúp tránh lỗi khi tái sử dụng mẫu cho tổng dung lượng lớn.
- Lưu **chỉ số cạnh**, không lưu con trỏ hoặc tham chiếu đến phần tử của `vector`. Các lần thêm cạnh sau có thể cấp phát lại vùng nhớ.
- Không thêm cạnh sau khi đã chạy luồng trong lời giải này.
- Cạnh nhân viên đến đích có thể có dung lượng 0; BFS tự bỏ qua cạnh ấy.
- Việc phục hồi chỉ đọc các cạnh tương thích đã lưu, không nhầm cạnh ngược với cạnh phân công.
- DFS là đệ quy. Dù mạng gốc chỉ có vài tầng, đường trong mạng dư có thể đi xen kẽ qua nhiều công việc và nhân viên. Nếu ràng buộc đỉnh lớn hơn nhiều hoặc bộ nhớ ngăn xếp nhỏ, cần cân nhắc phiên bản DFS dùng ngăn xếp tường minh.

Phần dựng mạng và phục hồi mất `O(n + m + p)` thời gian, ngoài thời gian chạy Dinic. Bộ nhớ toàn lời giải là `O(n + m + p)`.

## 9. Khi không giao hết: tìm nút thắt thay vì đoán lỗi

Nếu luồng cực đại nhỏ hơn `n`, có thể đề thật sự không có phương án giao hết. Hai kiểm tra nhanh là:

1. Có công việc không có người tương thích.
2. Tổng hạn ngạch nhỏ hơn số công việc.

Tuy nhiên, hai kiểm tra này không đủ phát hiện mọi trường hợp.

### 9.1. Nhóm công việc tranh cùng nguồn lực

Với một tập công việc `S`, gọi `N(S)` là tập nhân viên có thể làm ít nhất một công việc trong `S`.

Muốn giao hết thì bắt buộc:

```text
|S| <= sum(q[j]) voi moi j thuoc N(S)
```

Trong mô hình hai phía của bài này, điều kiện trên cho **mọi** tập `S` cũng là điều kiện đủ. Đây là dạng có hạn ngạch của điều kiện Hall.

Ví dụ, ba công việc chỉ có thể giao cho một người có hạn ngạch 2 sẽ vi phạm điều kiện với tập gồm cả ba việc. Những người không tương thích không đóng góp dung lượng cho tập đó.

Không duyệt mọi tập `S` trong lời giải: có đến `2^n` tập. Thuật toán luồng xử lý nút thắt ấy gián tiếp.

### 9.2. Vai trò của lát cắt nhỏ nhất

Sau khi luồng cực đại kết thúc, duyệt từ `s` trên các cạnh có dung lượng dư dương. Những đỉnh đến được tạo một phía của lát cắt nhỏ nhất.

Tổng dung lượng các **cạnh gốc** đi từ phía đến được sang phía còn lại bằng giá trị luồng cực đại. Đây là một chứng nhận rằng không thể đẩy thêm luồng.

Lát cắt hữu ích khi debug một bộ dữ liệu không giao hết: nó cho biết tài nguyên hoặc liên kết nào đang giới hạn lời giải. Không cộng dung lượng dư hoặc cộng cả cạnh ngược rồi gọi đó là dung lượng lát cắt của mạng gốc.

## 10. Tự tạo ca kiểm thử và đọc kết quả chấm

### 10.1. Các ca nhỏ bắt buộc

| Ca | Dữ liệu cốt lõi | Đáp án số lượng | Lỗi dễ phát hiện |
|---|---|---:|---|
| Không tương thích | `n=2, m=2, p=0`, hạn ngạch `1,1` | 0 | Đọc dữ liệu hoặc giả định luôn có cạnh |
| Hạn ngạch bằng 0 | Một việc chỉ nối tới người có hạn ngạch 0 | 0 | Quên giới hạn phía nhân viên |
| Một người nhiều suất | Ba việc đều nối tới một người, hạn ngạch 2 | 2 | Đánh dấu nhân viên đã dùng như ghép cặp một-một |
| Cần đổi quyết định | Việc 1 nối người 1,2; việc 2 chỉ nối người 1; hạn ngạch `1,1` | 2 | Thiếu cạnh ngược |
| Đủ tổng hạn ngạch nhưng kẹt | Ba việc chỉ nối người 1; hạn ngạch hai người là `2,100` | 2 | Chỉ kiểm tra tổng hạn ngạch |
| Hạn ngạch rất lớn | Một việc, một người, hạn ngạch `10^9` | 1 | Nhân bản suất hoặc sai kiểu dữ liệu |

Một input kiểm tra đổi quyết định:

```text
2 2 3
1 1
1 1
1 2
2 1
```

Một output hợp lệ:

```text
2
2 1
```

Nếu chương trình dừng ở đáp án 1, hãy kiểm tra cạnh ngược, điều kiện DFS và việc có tiếp tục tìm đường tăng sau pha đầu hay không.

### 10.2. Đừng chỉ đối chiếu chuỗi output

Hai chương trình đúng có thể in hai phương án khác nhau. Bộ kiểm tra của bạn nên xác nhận:

1. Có đúng `n` giá trị phân công.
2. Mỗi giá trị là 0 hoặc một nhân viên hợp lệ.
3. Mỗi cặp được chọn có trong danh sách tương thích.
4. Không nhân viên nào vượt hạn ngạch.
5. Số phần tử khác 0 đúng bằng số lượng in ở dòng đầu.
6. Số lượng ấy bằng tối ưu, không chỉ là một phương án hợp lệ.

Với dữ liệu rất nhỏ, tính tối ưu bằng quay lui độc lập:

- Duyệt từng công việc.
- Thử bỏ qua hoặc giao cho từng người tương thích còn chỗ.
- Lấy số lượng tốt nhất.

Độ phức tạp có thể đến `O((m+1)^n)`, nên chỉ dùng cho `n, m` nhỏ, chẳng hạn không quá 7. Sinh nhiều ca ngẫu nhiên nhỏ rồi so sánh số lượng với lời giải luồng là cách hiệu quả để bắt lỗi phục hồi và cập nhật mạng dư.

### 10.3. Diễn giải verdict

- **Wrong Answer:** ưu tiên kiểm tra mô hình, hạn ngạch, chỉ số đỉnh, cạnh ngược và việc phục hồi phương án. Đừng vội thay thuật toán chỉ vì giá trị mẫu khớp.
- **Time Limit Exceeded:** kiểm tra con trỏ cạnh hiện tại, điều kiện đồ thị mức, số cạnh thực sự đã thêm và việc có vô tình nhân bản hạn ngạch không.
- **Memory Limit Exceeded:** kiểm tra biểu diễn đồ thị; ma trận dung lượng tốn `O(V^2)`, trong khi danh sách kề dùng `O(V+E)`.
- **Runtime Error:** kiểm tra chỉ số cạnh ngược, đỉnh ngoài phạm vi và độ sâu đệ quy. Một mạng gốc ít tầng không đảm bảo đường tăng luôn ngắn.

Khi sửa lỗi, giữ lại input nhỏ nhất làm chương trình sai để tránh tái phát.

## 11. Những thay đổi của đề làm mô hình thay đổi

### 11.1. Yêu cầu giao tất cả

Không cần đổi mạng. Tìm luồng cực đại `F` rồi kiểm tra:

```text
F == n
```

Nếu đúng thì xuất phương án; nếu sai thì báo không thể theo định dạng đề. Đừng dùng `F == sum(q)`: phần hạn ngạch dư không cần được sử dụng.

### 11.2. Mỗi công việc cần nhiều người khác nhau

Nếu việc `i` cần tối đa `d[i]` người, mỗi người chỉ được đóng góp một suất cho việc đó, có thể đổi:

- `s -> A[i]` thành dung lượng `d[i]`.
- Giữ `A[i] -> B[j]` dung lượng 1.
- Giữ hạn ngạch phía nhân viên.

Nếu phải đáp ứng đủ mọi yêu cầu, kiểm tra `F == sum(d[i])`. Phương án lúc này là danh sách nhiều người cho mỗi việc, nên phần phục hồi cũng phải thay đổi.

Điều này khác với một công việc kích thước `d[i]` phải giao nguyên khối cho một người.

### 11.3. Công việc không được chia nhỏ

Giả sử một việc cần ba giờ liên tục ở cùng một máy. Đổi cạnh nguồn thành dung lượng 3 rồi chạy luồng có thể phân một giờ sang máy này, hai giờ sang máy khác.

Luồng vẫn nguyên, nhưng nguyên theo **đơn vị giờ**, không phải nguyên theo **cả công việc**. Tính nguyên của luồng không tự bảo đảm tính không chia nhỏ mà đề yêu cầu.

Đây là lỗi mô hình hóa quan trọng: hãy hỏi “một đơn vị luồng là gì?” trước mọi lần tăng dung lượng.

### 11.4. Có chi phí phân công

Nếu cạnh `(i,j)` có chi phí `c[i][j]`, luồng cực đại chỉ tối ưu số việc, không tối ưu tổng chi phí.

Để ưu tiên số lượng trước rồi chi phí sau, dùng luồng chi phí nhỏ nhất cho giá trị luồng cực đại. Một cách mô tả mục tiêu rõ ràng là:

1. Xác định số lượng tối đa `F`.
2. Tìm luồng giá trị `F` có tổng chi phí nhỏ nhất.

Không thay bước này bằng cách sắp cạnh theo chi phí rồi chạy Dinic. Thứ tự duyệt cạnh không tạo ra bảo đảm tối ưu chi phí. Khi cài luồng chi phí nhỏ nhất, cạnh ngược có chi phí đối dấu; Dijkstra thông thường không dùng trực tiếp nếu còn cạnh chi phí âm mà chưa xử lý bằng thế năng hoặc phương pháp phù hợp khác.

### 11.5. Có hạn ngạch nhóm

Nếu mỗi nhân viên thuộc đúng một phòng ban và phòng ban `g` nhận tối đa `Q[g]` việc, có thể thay cạnh người đến đích bằng:

```text
B[j] -> Group[g] -> t
```

Trong đó:

- `B[j] -> Group[g]` có dung lượng `q[j]`.
- `Group[g] -> t` có dung lượng `Q[g]`.

Mọi phân công cho một nhân viên đều đi qua đúng phòng ban của họ, nên cả hai giới hạn được giữ.

Nhưng không được thêm tầng một cách máy móc. Nếu nhân viên đồng thời thuộc nhiều nhóm chồng chéo và một lần giao phải tiêu thụ hạn ngạch ở tất cả các nhóm ấy, một đơn vị luồng chọn một nhánh không tự “tiêu thụ đồng thời” ở nhiều nhánh. Tương tự, gộp đỉnh quá sớm có thể làm mất thông tin người nào phù hợp với việc nào.

## 12. Bài tập tự kiểm tra

Hãy làm phần này trước khi đọc đối chiếu.

### Bài A: hạn ngạch và đường tăng

Có bốn việc, hai người với hạn ngạch `2,2`.

- Việc 1 phù hợp với người 1 và 2.
- Việc 2 chỉ phù hợp với người 1.
- Việc 3 chỉ phù hợp với người 1.
- Việc 4 chỉ phù hợp với người 2.

Hỏi có giao hết được không? Nếu ban đầu giao việc 1 và 2 cho người 1, cần đổi gì?

### Bài B: tổng hạn ngạch đánh lừa

Có bốn việc, ba người với hạn ngạch `1,1,5`.

- Việc 1, 2, 3 chỉ phù hợp với người 1 hoặc 2.
- Việc 4 chỉ phù hợp với người 3.

Tìm đáp án và một tập công việc chứng minh không thể giao hết.

### Bài C: công việc lớn

Hai máy có năng lực `2,2`. Có một công việc cần ba đơn vị năng lực, phải đặt toàn bộ lên một máy.

Một mạng cho việc gửi ba đơn vị luồng sang hai máy có giải đúng đề không? Hãy giải thích bằng một phương án luồng cụ thể.

## 13. Tự đối chiếu

**Bài A:** Giao hết bốn việc được. Chuyển việc 1 sang người 2, giao việc 3 cho người 1. Khi đó người 1 nhận việc 2,3; người 2 nhận việc 1,4. Đường tăng tương ứng đi từ việc 3 qua người 1, đi ngược về việc 1 rồi sang người 2.

**Bài B:** Đáp án là 3. Tập `S = {1,2,3}` chỉ có hai người láng giềng với tổng hạn ngạch 2, nên ít nhất một việc trong tập phải bỏ. Có thể giao việc 1 cho người 1, việc 2 cho người 2 và việc 4 cho người 3.

**Bài C:** Không đúng. Mạng có thể gửi hai đơn vị đến máy 1 và một đơn vị đến máy 2, đạt luồng 3. Nhưng không máy nào đủ sức nhận nguyên công việc kích thước 3. Việc chia một công việc thành ba đơn vị đã làm thay đổi ý nghĩa bài toán.

## 14. Checklist trước khi nộp bài

- [ ] Một đơn vị luồng tương ứng chính xác với một quyết định được phép trong đề.
- [ ] Mỗi giới hạn được gắn vào một cạnh hoặc cấu trúc có thể giải thích được.
- [ ] Chỉ có cạnh cho các cặp thật sự tương thích.
- [ ] Đã chứng minh được cả hai chiều giữa phương án và luồng nguyên.
- [ ] Không nhầm công việc không chia nhỏ với nhiều suất độc lập.
- [ ] Chọn thuật toán dựa trên số đỉnh, số cạnh và hạn ngạch, không chỉ tên bài.
- [ ] Cạnh ngược và con trỏ cạnh hiện tại được cập nhật đúng.
- [ ] Phục hồi phương án từ các cạnh gốc cần thiết, không từ mọi cạnh trong mạng dư.
- [ ] Đã thử ca phải đổi phân công và ca đủ tổng hạn ngạch nhưng vẫn không giao hết.
- [ ] Nếu đề yêu cầu chi phí hoặc cận dưới, đã bổ sung đúng mô hình thay vì chỉ đổi thứ tự duyệt.

Điểm cốt lõi: ghép cặp và luồng không phải mẹo để “nối vài tầng rồi chạy mẫu”. Một mô hình tốt phải giữ nguyên ý nghĩa của từng quyết định, từng đơn vị tài nguyên và từng ràng buộc trong đề.

