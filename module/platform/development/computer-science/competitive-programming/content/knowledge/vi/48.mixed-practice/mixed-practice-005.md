# Giải bài trên cây bằng Euler tour, LCA và quy hoạch động

Một bài trên cây thường không cần một thuật toán duy nhất, mà cần các phép biến đổi nối tiếp nhau: đường đi được quy về tổ tiên chung, cây con được quy về đoạn liên tiếp, rồi các kết quả cục bộ được gom và truyền trên cây. Bài thực hành này kết hợp cả ba bước trong một lời giải có giới hạn thời gian và bộ nhớ rõ ràng.

## 1. Mục tiêu và kiến thức cần có

Sau bài này, bạn có thể:

- Dùng Euler tour dạng vào đỉnh để biểu diễn mỗi cây con bằng một đoạn nửa mở.
- Tìm tổ tiên chung thấp nhất (LCA) bằng bảng nhảy nhị phân.
- Dùng hiệu trên cây để cộng nhiều đường đi mà không duyệt từng đỉnh của chúng.
- Tính tổng khoảng cách có trọng số từ mọi đỉnh bằng quy hoạch động đổi gốc.
- Chọn kiểu số, tránh tràn ngăn xếp và tự tạo kiểm thử đối chiếu.

Bạn cần biết danh sách kề, DFS, tổng tiền tố và ý nghĩa của quy hoạch động trên cây. Mã tham khảo dùng C++17, đánh số đỉnh từ 1.

## 2. Đề thực hành: Tuyến khảo sát và trạm phục vụ

Có một cây vô hướng gồm `n` đỉnh và `n - 1` cạnh. Mỗi cạnh có độ dài 1. Khi nói đến cha, tổ tiên hoặc cây con, cây luôn được gốc hóa tại đỉnh 1.

Có `m` tuyến khảo sát. Mỗi tuyến được mô tả bởi hai đỉnh `a, b` và đi theo đường đơn duy nhất từ `a` đến `b`. Tuyến đi qua cả hai đầu mút. Nếu `a = b`, tuyến chỉ đi qua một đỉnh đó.

Đặt `c[v]` bằng số tuyến đi qua đỉnh `v`. Các tuyến trùng nhau vẫn được tính riêng.

Sau khi ghi nhận **toàn bộ** tuyến, có `k` truy vấn. Với mỗi đỉnh `x`, hãy in:

1. `S[x]`: tổng `c[v]` trên mọi đỉnh thuộc cây con gốc `x`, bao gồm `x`.
2. `F[x]`: tổng `c[v] * dist(x, v)` trên toàn bộ cây.

Ở đây `dist(x, v)` là số cạnh trên đường đi từ `x` đến `v`.

**Lưu ý về đại lượng cần tính:** `S[x]` không phải số tuyến phân biệt chạm vào cây con. Một tuyến đi qua ba đỉnh trong cây con sẽ đóng góp 3 vào `S[x]`. Các truy vấn không làm thay đổi tuyến hay gốc cây.

### Dữ liệu vào

- Dòng đầu chứa `n m k`.
- `n - 1` dòng tiếp theo: mỗi dòng chứa một cạnh `u v`.
- `m` dòng tiếp theo: mỗi dòng chứa hai đầu mút `a b` của một tuyến.
- `k` dòng cuối: mỗi dòng chứa một đỉnh truy vấn `x`.

### Dữ liệu ra

Với mỗi truy vấn, in `S[x] F[x]` trên một dòng, theo đúng thứ tự đầu vào.

### Ràng buộc

- `1 ≤ n ≤ 200000`.
- `0 ≤ m, k ≤ 200000`.
- Mọi nhãn đỉnh nằm trong `[1, n]`; các cạnh đầu vào tạo thành một cây.
- Ngân sách thiết kế cho bài: 3 giây, 256 MiB.

Nếu `k = 0`, không in dòng kết quả nào. Nếu `m = 0`, mọi kết quả đều bằng 0.

### Ví dụ

**Input**

```text
7 4 5
1 2
1 3
2 4
2 5
3 6
3 7
4 6
5 4
6 7
2 2
1
2
3
4
6
```

**Output**

```text
12 17
6 17
5 19
2 25
2 27
```

Trước khi xem lời giải, hãy thử xác định tuyến nào đi qua đỉnh 2 và tính `F[1]` bằng tay.

## 3. Phân tích ràng buộc trước khi chọn thuật toán

Đường đi trên một cây dạng dây có thể chứa `n` đỉnh. Duyệt từng tuyến để tăng bộ đếm cần tới `O(mn)`, tương đương khoảng 40 tỷ lượt xử lý khi cả hai cùng đạt 200000.

Sau khi có các bộ đếm, chạy BFS hoặc DFS từ từng đỉnh truy vấn lại cần `O(kn)`. Đổi sang một thuật toán đường đi ngắn nhất khác không giải quyết được việc phải lặp lại phép tính trên quá nhiều nguồn.

Ta cần chia bài thành ba phép tính tĩnh:

| Nhiệm vụ | Công cụ | Kết quả trung gian |
|---|---|---|
| Ghi nhận nhiều đường đi | LCA và hiệu trên cây | Bộ đếm `c[v]` |
| Cộng bộ đếm trong cây con | Euler tour và tổng tiền tố | `S[x]` |
| Tổng khoảng cách từ mọi đỉnh | Quy hoạch động đổi gốc | `F[x]` |

Tất cả tuyến đều có trước truy vấn, nên không cần Fenwick tree, segment tree hay Heavy-Light Decomposition. Không nên chọn cấu trúc động khi một phép cộng dồn tĩnh đã đủ.

### Kiểu số

Một đỉnh có thể thuộc cả `m` tuyến, nên `c[v] ≤ m`. Tuy nhiên:

```text
T = tổng c[v] ≤ m * n ≤ 40 000 000 000
F[x] ≤ T * (n - 1) ≤ 7 999 960 000 000 000
```

Do đó `c`, mảng hiệu, tổng tiền tố, `S` và `F` dùng số nguyên có dấu 64 bit. Nhãn đỉnh, độ sâu và thời điểm Euler dùng `int` là đủ. Mảng hiệu có thể âm ở giai đoạn trung gian, nên không dùng kiểu không dấu.

## 4. Euler tour: biến cây con thành một đoạn

Trong bài này, “Euler tour” là **thứ tự ghi mỗi đỉnh đúng một lần khi bắt đầu thăm đỉnh đó**, không phải dãy dài `2n - 1` ghi lại đỉnh sau mỗi lần quay lui.

Ta lưu:

- `tin[u]`: vị trí ghi đỉnh `u`, bắt đầu từ 0.
- `tout[u]`: số đỉnh đã được ghi khi kết thúc hoàn toàn cây con của `u`.
- `order[i]`: đỉnh ở vị trí `i` trong thứ tự vào đỉnh.

Tính chất quan trọng:

```text
Các đỉnh trong cây con u chiếm đúng đoạn [tin[u], tout[u]).
```

DFS hoàn tất toàn bộ một cây con trước khi sang nhánh khác. Vì vậy không có đỉnh ngoài cây con chen giữa đoạn này.

Với ví dụ, một thứ tự hợp lệ là:

```text
order = [1, 2, 4, 5, 3, 6, 7]
```

| Đỉnh | Cha | Độ sâu | tin | tout |
|---|---:|---:|---:|---:|
| 1 | 1 | 0 | 0 | 7 |
| 2 | 1 | 1 | 1 | 4 |
| 4 | 2 | 2 | 2 | 3 |
| 5 | 2 | 2 | 3 | 4 |
| 3 | 1 | 1 | 4 | 7 |
| 6 | 3 | 2 | 5 | 6 |
| 7 | 3 | 2 | 6 | 7 |

Quy ước cha của gốc là chính gốc chỉ để bảng nhảy luôn có đỉnh hợp lệ. Khi cập nhật hiệu, vẫn phải xử lý riêng trường hợp LCA là gốc.

Một đỉnh `u` là tổ tiên của `v`, kể cả khi `u = v`, khi và chỉ khi:

```text
tin[u] ≤ tin[v] và tout[v] ≤ tout[u].
```

Các thứ tự duyệt khác nhau có thể tạo ra `tin, tout` khác nhau, nhưng mọi tổng cây con và kết quả cuối cùng phải giống nhau.

### Vì sao tránh DFS đệ quy ở đây?

Cây dây dài 200000 đỉnh có thể làm DFS đệ quy vượt giới hạn ngăn xếp, dù độ phức tạp vẫn đúng. Ta dùng ngăn xếp sự kiện:

1. Sự kiện **vào**: ghi `tin`, thêm vào `order`, dựng bảng nhảy.
2. Đưa sự kiện **ra** của đỉnh lên ngăn xếp.
3. Đưa các sự kiện vào con lên ngăn xếp.
4. Khi lấy sự kiện ra, ghi `tout`.

Vì ngăn xếp hoạt động theo cơ chế vào sau ra trước, sự kiện ra chỉ được xử lý sau mọi hậu duệ.

## 5. LCA bằng bảng nhảy nhị phân

Đặt `up[j][v]` là tổ tiên của `v` sau khi đi lên `2^j` cạnh. Ta có:

```text
up[0][v] = parent[v]
up[j][v] = up[j - 1][up[j - 1][v]]
```

Với gốc 1, mọi `up[j][1] = 1`. Bảng được dựng khi vào đỉnh: hàng thông tin của cha đã có trước hàng của con.

Để tìm `lca(a, b)`:

1. Nếu `a` là tổ tiên của `b`, trả về `a`.
2. Nếu `b` là tổ tiên của `a`, trả về `b`.
3. Xét các mức nhảy từ lớn xuống nhỏ. Nếu tổ tiên sau bước nhảy của `a` vẫn **không** là tổ tiên của `b`, thực hiện bước nhảy đó.
4. Cuối cùng, cha của `a` là LCA.

Trong bước 3, ta luôn giữ `a` ở dưới LCA. Sau khi xét đến bước nhảy một cạnh, `a` ở ngay dưới LCA, nên lấy cha là đúng.

Một truy vấn cần `O(log n)`; tiền xử lý tốn `O(n log n)` thời gian và bộ nhớ.

> Euler tour ở đây cung cấp kiểm tra tổ tiên. Nó không tự động biến LCA thành một phép lấy nhỏ nhất trên đoạn của `order`. Cách LCA dùng RMQ cần một dãy Euler và dữ liệu độ sâu phù hợp khác.

## 6. Hiệu trên cây: cập nhật một tuyến bằng bốn điểm

Giả sử `l = lca(a, b)`. Với mỗi tuyến, cập nhật mảng `delta` như sau:

```text
delta[a] += 1
delta[b] += 1
delta[l] -= 1
nếu l khác gốc:
    delta[parent[l]] -= 1
```

Sau khi xử lý mọi tuyến, cộng từ con lên cha:

```text
c[u] = delta[u] + tổng c[v] với v là con trực tiếp của u
```

Đây là một quy hoạch động hậu thứ tự: trạng thái tại đỉnh được tính sau toàn bộ trạng thái con. Duyệt ngược `order` đảm bảo điều đó, vì cha luôn được ghi trước mọi hậu duệ.

### Chứng minh đóng góp của một tuyến

Sau phép cộng dồn, giá trị tại `u` là tổng `delta` trong cây con `u`. Chỉ xét một tuyến:

- Nếu `u = l`, cây con chứa cả hai đầu mút và `l`, nhưng không chứa cha của `l`. Tổng đóng góp là `2 - 1 = 1`.
- Nếu `u` là tổ tiên thực sự của `l`, cây con chứa cả bốn điểm cập nhật. Tổng là `2 - 1 - 1 = 0`.
- Nếu `u` ở dưới `l` trên một trong hai nhánh đến đầu mút, cây con chứa đúng một đầu mút và không chứa hai điểm trừ. Tổng là 1.
- Các đỉnh còn lại nhận 0.

Nếu `l` là gốc, không có tổ tiên thực sự phía trên và không có cha bên ngoài đường đi để trừ. Quy tắc bỏ phép trừ ở cha xử lý đúng trường hợp này.

Như vậy một tuyến đóng góp đúng 1 ở từng đỉnh trên đường đi và 0 ở ngoài đường đi. Tính tuyến tính của phép cộng bảo đảm kết luận đúng khi gộp tất cả tuyến.

### Không nhầm bộ đếm đỉnh với bộ đếm cạnh

Đối với bài đếm số lần đi qua **cạnh**, một công thức thường dùng là:

```text
delta[a]++, delta[b]++, delta[l] -= 2
```

Sau cộng dồn, giá trị tại đỉnh khác gốc ứng với cạnh nối đỉnh đó với cha. Công thức này **không** phải bộ đếm đỉnh của bài hiện tại: nó bỏ đóng góp tại LCA.

### Minh họa trên dữ liệu mẫu

Bốn tuyến có các LCA lần lượt là 1, 2, 3 và 2.

| Đỉnh v | delta[v] sau mọi cập nhật | c[v] sau cộng dồn |
|---|---:|---:|
| 1 | -4 | 1 |
| 2 | 0 | 3 |
| 3 | -1 | 2 |
| 4 | 2 | 2 |
| 5 | 1 | 1 |
| 6 | 2 | 2 |
| 7 | 1 | 1 |

Ví dụ, `c[2] = 0 + 2 + 1 = 3`. Ba tuyến đi qua đỉnh 2 là `4 → 6`, `5 → 4` và tuyến một đỉnh `2 → 2`.

## 7. Tính S bằng tổng tiền tố trên Euler tour

Khi đã biết `c`, tạo mảng:

```text
pref[0] = 0
pref[i + 1] = pref[i] + c[order[i]]
```

Nhờ đoạn cây con:

```text
S[u] = pref[tout[u]] - pref[tin[u]]
T = pref[n]
```

Mỗi giá trị `S[u]` được lấy trong `O(1)`. Với thứ tự của ví dụ:

```text
c theo order = [1, 3, 2, 1, 2, 2, 1]
pref         = [0, 1, 4, 6, 7, 9, 11, 12]
S[2]         = pref[4] - pref[1] = 7 - 1 = 6
S[3]         = pref[7] - pref[4] = 12 - 7 = 5
```

Ta cũng có thể tính `S` bằng một lượt DP cộng từ con lên cha. Trong lời giải này, tổng tiền tố được chọn để trực tiếp khai thác đoạn Euler và dùng lại `S` trong bước đổi gốc; không cần lưu thêm cả hai cách.

## 8. Quy hoạch động đổi gốc để tính F

### Giá trị tại gốc ban đầu

Vì `dist(1, v) = depth[v]`:

```text
F[1] = tổng c[v] * depth[v]
```

Tính tổng này trong một lượt duyệt. Không cần chạy tìm đường cho từng đỉnh.

Với ví dụ:

```text
F[1] = 1*0 + 3*1 + 2*1 + 2*2 + 1*2 + 2*2 + 1*2
     = 17
T    = 12
```

### Chuyển kết quả qua một cạnh

Giả sử `p` là cha của `u` trong cây gốc 1, và đã biết `F[p]`. Chuyển điểm xuất phát từ `p` sang `u`:

- Mọi đỉnh trong cây con `u` gần hơn một cạnh, làm tổng giảm `S[u]`.
- Mọi đỉnh ngoài cây con `u` xa hơn một cạnh, làm tổng tăng `T - S[u]`.

Suy ra:

```text
F[u] = F[p] + T - 2 * S[u]
```

Duyệt `order` theo chiều xuôi để luôn tính cha trước con.

Ở ví dụ:

```text
F[2] = 17 + 12 - 2*6 = 17
F[3] = 17 + 12 - 2*5 = 19
F[4] = 17 + 12 - 2*2 = 25
F[6] = 19 + 12 - 2*2 = 27
```

Tên gọi “đổi gốc” không có nghĩa là ta sửa cây hay dựng lại `tin, tout`. Cây con vẫn được hiểu theo gốc 1. Chỉ điểm xuất phát của hàm khoảng cách được chuyển qua từng cạnh.

## 9. Toàn bộ luồng xử lý

```text
Đọc cây
    ↓
DFS lặp: parent, depth, tin, tout, order, up
    ↓
Đọc các tuyến: LCA → bốn cập nhật delta
    ↓
Duyệt order ngược: cộng delta con lên cha → c
    ↓
Dựng pref trên order → S của mọi cây con
    ↓
Tính F[1], duyệt order xuôi để đổi gốc → F
    ↓
Đọc từng truy vấn x, in S[x] và F[x]
```

Các trạng thái ở đây có ý nghĩa khác nhau:

- Mảng hiệu là thông tin chưa giải mã và có thể âm.
- `c[u]` là bộ đếm đã hoàn tất tại một đỉnh.
- `S[u]` là tổng bộ đếm trong cả cây con.
- `F[u]` là tổng khoảng cách có trọng số trên cả cây.

Đặt tên tách biệt hoặc ghi rõ thời điểm một mảng đổi ý nghĩa để tránh dùng nhầm trạng thái.

## 10. Cài đặt tham khảo C++17

Mã dùng cùng một mảng `load` cho hiệu và bộ đếm sau cộng dồn. Từ sau vòng hậu thứ tự, `load[v]` chính là `c[v]`.

```cpp
#include <bits/stdc++.h>
using namespace std;

struct Event {
    int u;
    bool exit_event;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, k;
    cin >> n >> m >> k;

    vector<vector<int>> adj(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    int LOG = 1;
    while ((1LL << LOG) <= n) ++LOG;

    vector<vector<int>> up(LOG, vector<int>(n + 1, 1));
    vector<int> parent(n + 1, 1), depth(n + 1, 0);
    vector<int> tin(n + 1), tout(n + 1);
    vector<int> order;
    order.reserve(n);

    vector<Event> st;
    st.reserve(2 * n);
    st.push_back({1, false});
    int timer = 0;

    // Cay dau vao da duoc bao dam hop le.
    while (!st.empty()) {
        Event e = st.back();
        st.pop_back();
        int u = e.u;

        if (e.exit_event) {
            tout[u] = timer;
            continue;
        }

        tin[u] = timer++;
        order.push_back(u);

        up[0][u] = parent[u];
        for (int j = 1; j < LOG; ++j) {
            up[j][u] = up[j - 1][up[j - 1][u]];
        }

        st.push_back({u, true});

        // Day theo thu tu nguoc de tham hang xom dau tien truoc.
        for (int i = static_cast<int>(adj[u].size()) - 1; i >= 0; --i) {
            int v = adj[u][i];
            if (v == parent[u]) continue;
            parent[v] = u;
            depth[v] = depth[u] + 1;
            st.push_back({v, false});
        }
    }

    auto is_ancestor = [&](int u, int v) -> bool {
        return tin[u] <= tin[v] && tout[v] <= tout[u];
    };

    auto lca = [&](int a, int b) -> int {
        if (is_ancestor(a, b)) return a;
        if (is_ancestor(b, a)) return b;

        for (int j = LOG - 1; j >= 0; --j) {
            int candidate = up[j][a];
            if (!is_ancestor(candidate, b)) {
                a = candidate;
            }
        }
        return parent[a];
    };

    vector<long long> load(n + 1, 0);

    for (int i = 0; i < m; ++i) {
        int a, b;
        cin >> a >> b;
        int l = lca(a, b);

        ++load[a];
        ++load[b];
        --load[l];
        if (l != 1) --load[parent[l]];
    }

    // Nguoc preorder: moi con deu xong truoc cha.
    // Bo qua order[0] de khong cong goc vao chinh no.
    for (int i = n - 1; i >= 1; --i) {
        int u = order[i];
        load[parent[u]] += load[u];
    }

    // Tu day, load[u] la so tuyen di qua dinh u.
    vector<long long> pref(n + 1, 0);
    long long root_cost = 0;

    for (int i = 0; i < n; ++i) {
        int u = order[i];
        pref[i + 1] = pref[i] + load[u];
        root_cost += load[u] * depth[u];
    }

    auto subtree_sum = [&](int u) -> long long {
        return pref[tout[u]] - pref[tin[u]];
    };

    long long total = pref[n];
    vector<long long> cost(n + 1, 0);
    cost[1] = root_cost;

    for (int i = 1; i < n; ++i) {
        int u = order[i];
        cost[u] = cost[parent[u]] + total - 2LL * subtree_sum(u);
    }

    for (int i = 0; i < k; ++i) {
        int x;
        cin >> x;
        cout << subtree_sum(x) << ' ' << cost[x] << '\n';
    }

    return 0;
}
```

### Độ phức tạp

- DFS và bảng nhảy: `O(n log n)`.
- `m` tuyến: `O(m log n)`.
- Cộng dồn, tổng tiền tố, đổi gốc: `O(n)`.
- `k` truy vấn: `O(k)`.

Tổng: **`O((n + m) log n + k)` thời gian, `O(n log n)` bộ nhớ**.

Với `n = 200000`, bảng có 18 mức, chỉ số từ 0 đến 17. Riêng bảng `up` chiếm khoảng 13,7 MiB nếu một `int` có 4 byte. Các mảng 64 bit, danh sách kề và ngăn xếp sự kiện vẫn nằm trong ngân sách 256 MiB. Không lưu toàn bộ tuyến hay truy vấn vì mỗi phần có thể được đọc và xử lý tuần tự.

## 11. Tự kiểm thử trước khi nộp

Đừng chỉ kiểm tra dữ liệu mẫu. Mỗi ca nhỏ nên nhắm vào một giả định của lời giải.

### Các ca có đáp án dễ kiểm tra

| Cấu hình | Tuyến và truy vấn | Kết quả cần thấy |
|---|---|---|
| Một đỉnh | Hai tuyến `1 1`, hỏi 1 | `2 0` |
| Không có tuyến | Cây bất kỳ, hỏi bất kỳ | `0 0` |
| Dây `1-2-3` | Một tuyến `1 3`, hỏi 1, 2, 3 | Lần lượt `3 3`, `2 2`, `1 3` |
| Dây `1-2-3` | Một tuyến `2 2`, hỏi 1, 2, 3 | Lần lượt `1 1`, `1 0`, `0 1` |
| Sao: 1 nối 2, 3, 4 | Một tuyến `2 3`, hỏi 1 và 4 | `3 2` và `0 5` |
| Tuyến lặp | Lặp mỗi tuyến của một ca đúng `r` lần | Mọi kết quả nhân `r` |

Ca “hỏi đỉnh 4” ở cây sao có `S[4] = 0` nhưng `F[4] > 0`. Nó phát hiện lỗi tính tổng khoảng cách chỉ trong cây con thay vì toàn cây.

### Bộ giải chậm để kiểm tra chéo

Với `n ≤ 12`, có thể tự viết bộ đối chiếu đơn giản:

1. Với từng tuyến, dùng BFS tìm đường giữa hai đầu mút.
2. Truy vết đường đó, tăng bộ đếm đỉnh trực tiếp, gồm cả hai đầu mút.
3. Với từng đỉnh truy vấn, duyệt cây con để tính `S`.
4. Chạy BFS từ đỉnh truy vấn để tính khoảng cách đến mọi đỉnh, rồi cộng `c[v] * dist`.
5. So sánh với lời giải nhanh trên nhiều cây ngẫu nhiên.

Một cách sinh cây nhỏ hợp lệ: với mỗi đỉnh `v = 2..n`, chọn cha ngẫu nhiên trong `[1, v - 1]`. Hãy sinh cả tuyến có hai đầu mút bằng nhau và các tuyến lặp. Dùng hạt giống cố định để tái hiện lỗi.

Nếu gặp khác biệt, lưu lại input cụ thể, giảm số tuyến hoặc số truy vấn và tìm ca nhỏ nhất vẫn sai. Một phản ví dụ năm đỉnh thường hữu ích hơn một tệp ngẫu nhiên lớn.

### Các bất biến hỗ trợ tìm lỗi

Trong giai đoạn tự kiểm thử, có thể kiểm tra:

- `order.size() = n`, `tin[u] < tout[u]`.
- `tout[u] - tin[u]` bằng số đỉnh cây con `u`.
- `lca(u, u) = u`, `lca(u, v) = lca(v, u)`.
- Sau cộng dồn, `0 ≤ c[u] ≤ m`.
- `S[1] = T` và mọi `F[u] ≥ 0`.
- Với mỗi cạnh cha-con, `F[u] - F[parent[u]] = T - 2*S[u]`.

Một kiểm tra độc lập mạnh cho tổng bộ đếm:

```text
T = tổng trên mọi tuyến (depth[a] + depth[b] - 2*depth[lca(a,b)] + 1)
```

Vế phải đếm số đỉnh của từng đường đi; vế trái đếm cùng các lần xuất hiện nhưng gom theo đỉnh. Nếu chỉ kiểm tra đúng công thức vừa dùng để tính kết quả, bạn có thể lặp lại cùng một lỗi ở cả hai nơi. Vì vậy vẫn cần bộ giải chậm.

## 12. Đọc kết quả chấm để sửa đúng chỗ

### Wrong Answer

Ưu tiên kiểm tra:

1. **Sai tại LCA:** có dùng nhầm công thức bộ đếm cạnh không?
2. **Sai khi tuyến qua gốc:** có trừ `parent[1]` dù cha gốc được đặt là 1 không?
3. **Sai ở lá hoặc cây con nhỏ:** có trộn `[tin, tout)` với đoạn đóng không?
4. **Sai ở tuyến một đỉnh:** có tính hai lần đầu mút mà không triệt tiêu đúng tại LCA không?
5. **Sai ở đỉnh ngoài các tuyến:** có hiểu nhầm `F` chỉ cộng trong cây con không?
6. **Sai ở dữ liệu lớn:** tổng tiền tố và phép nhân có thực sự dùng 64 bit không?
7. **Sai đồng loạt ở đổi gốc:** có dùng `c[u]` thay vì `S[u]` trong công thức không?

### Runtime Error

- DFS đệ quy có thể tràn ngăn xếp ở cây dây.
- Bảng `up` có thể bị truy cập ngoài biên nếu `LOG` hoặc vòng lặp không khớp.
- Gốc có cha không hợp lệ có thể dẫn tới truy cập đỉnh ngoài miền.
- Vòng cộng dồn vô tình xử lý cả gốc có thể nhân đôi trạng thái gốc khi `parent[1] = 1`.

### Time Limit Exceeded

- Kiểm tra có còn duyệt đường đi cho từng tuyến không.
- Kiểm tra có chạy BFS/DFS riêng cho mỗi truy vấn không.
- Tránh dựng lại bảng LCA hoặc tổng tiền tố sau từng tuyến.
- Dùng nhập/xuất có đệm; không dùng `endl` để xả bộ đệm sau mỗi dòng.

### Memory Limit Exceeded

- Không lưu bảng khoảng cách `n × n`.
- Không giữ bản sao của tất cả đường đi.
- Dùng một bảng nhảy cỡ `LOG × (n + 1)`, không cấp phát theo một cận vô lý.
- Chỉ giữ những mảng thực sự dùng ở các pha sau.

## 13. Bài tập mở rộng

Các biến thể dưới đây là bài riêng, không thay đổi định nghĩa đầu vào của bài chính.

### A. Tuyến có trọng số

Mỗi tuyến mang trọng số nguyên không âm `w`, và đóng góp `w` tại mỗi đỉnh nó đi qua.

**Gợi ý:** thay bốn phép cộng/trừ 1 bằng cộng/trừ `w`. Các bước Euler và đổi gốc không đổi. Phải tính lại chặn trên của `T, F` theo giới hạn `w`; không mặc định 64 bit luôn đủ với mọi giới hạn mới.

### B. Cạnh có độ dài

Mỗi cạnh có độ dài dương `len`. Số tuyến qua đỉnh vẫn được định nghĩa như cũ, nhưng khoảng cách là tổng độ dài cạnh.

**Gợi ý:** LCA vẫn dùng độ sâu theo số cạnh để mô tả cấu trúc. Tính thêm khoảng cách từ gốc theo độ dài để khởi tạo `F[1]`. Khi chuyển qua cạnh cha-con độ dài `len`, độ thay đổi là:

```text
F[u] - F[parent[u]] = len * (T - 2*S[u])
```

### C. Cộng tuyến và hỏi xen kẽ

Các tuyến mới được thêm giữa các truy vấn.

**Câu hỏi:** tại sao tổng tiền tố tĩnh và một lượt đổi gốc của bài chính không còn đủ?

**Hướng tự suy nghĩ:** một tuyến mới thay đổi nhiều bộ đếm và nhiều giá trị `F`; cần xác định chính xác loại truy vấn trước khi chọn cấu trúc động. Không thể chỉ thay tổng tiền tố bằng Fenwick tree rồi giữ nguyên toàn bộ lời giải.

## 14. Tóm tắt

Ba góc nhìn phối hợp với nhau:

- **Đường đi:** LCA xác định nơi hai nhánh gặp nhau; hiệu trên cây ghi nhận cả đường bằng số ít cập nhật.
- **Cây con:** Euler tour biến tập đỉnh thành đoạn liên tiếp để cộng nhanh.
- **Toàn cây:** DP đổi gốc truyền tổng khoảng cách qua mỗi cạnh bằng khối lượng ở hai phía.

Quy trình nên nhớ là: đọc đúng đại lượng cần đếm, phân tích ràng buộc, xác lập bất biến cho từng mảng, chọn thứ tự tính DP, rồi tự kiểm tra bằng ca nhỏ và bộ giải chậm trước khi nộp.
