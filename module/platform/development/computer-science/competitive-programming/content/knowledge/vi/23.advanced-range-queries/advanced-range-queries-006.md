# Sử dụng parallel binary search cho nhiều truy vấn đáp án

Parallel binary search tổ chức nhiều phép tìm kiếm nhị phân theo từng vòng. Trong một vòng, mỗi truy vấn chọn một giá trị giữa của riêng nó; các lần kiểm tra được gom theo giá trị giữa rồi dùng chung một lượt xây dựng trạng thái.

Tên “parallel” ở đây không yêu cầu nhiều luồng, nhiều lõi hoặc chạy đồng thời trên máy. Các truy vấn tiến hành tìm kiếm cùng nhau về mặt thuật toán để chia sẻ công việc. Điểm có lợi là không phải dựng lại một cấu trúc lớn riêng cho mỗi lần kiểm tra của mỗi truy vấn.

Bài này dùng ví dụ tìm thời điểm hai đỉnh lần đầu liên thông khi các cạnh vô hướng được thêm dần. Sau đó mở rộng tới các truy vấn ngưỡng tích lũy với Fenwick. Các chương trình minh họa dùng C++17. Những kết quả nhỏ trong bài là giá trị đối chiếu suy ra từ dữ liệu, không phải báo cáo đo thời gian hoặc kết quả nộp lên hệ thống chấm.

## 1. Từ tối ưu một đáp án đến kiểm tra một ngưỡng

Giả sử có m thao tác cập nhật, đánh số từ 1 đến m. Trạng thái ở thời điểm t là trạng thái sau khi thực hiện đúng t thao tác đầu, nên thời điểm 0 là trước mọi cập nhật.

Mỗi truy vấn i có một mệnh đề:

```text
check(i, t) = truy vấn i đã thỏa yêu cầu ở thời điểm t hay chưa?
```

Ta muốn tìm thời điểm nhỏ nhất làm mệnh đề đúng. Để tìm kiếm nhị phân, cần tính đơn điệu:

```text
Nếu check(i, t) đúng thì check(i, t') đúng với mọi t' >= t.
```

Dạng kết quả khi t tăng là:

```text
false false false true true true.
                  ^
             đáp án đầu tiên
```

Mỗi truy vấn có thể đổi từ false sang true ở một thời điểm khác nhau. Một số truy vấn đúng ngay ở 0; một số không đúng ở bất kỳ thời điểm thật nào.

### 1.1. Tính đơn điệu thuộc về từng truy vấn

Không cần các truy vấn có cùng đáp án hoặc cùng ngưỡng. Cần mỗi truy vấn có một miền đúng là một hậu tố theo cùng trục tìm kiếm.

Ví dụ, một truy vấn hỏi “đã có ít nhất 10 đơn vị chưa?”, truy vấn khác hỏi “đã có ít nhất 100 đơn vị chưa?”. Hai ngưỡng khác nhau vẫn dùng được cùng lịch cập nhật nếu lượng tích lũy của từng truy vấn không giảm.

Ngược lại, việc thời gian tăng không tự tạo tính đơn điệu. Nếu cập nhật có cả thêm và xóa cạnh, hai đỉnh có thể liên thông rồi lại mất liên thông. Mệnh đề “đang liên thông ở t” không còn dạng false rồi true một lần.

### 1.2. Không phải mệnh đề nào có chữ “đầu tiên” cũng tìm nhị phân được

Nếu cần thời điểm tổng **bằng đúng** 10, tổng có thể đi từ 8 lên 10 rồi 12: mệnh đề đúng ở một điểm rồi sai lại. Tính không giảm của tổng chỉ làm mệnh đề “tổng ít nhất 10” đơn điệu, không làm “bằng 10” đơn điệu.

Tương tự, tìm thời điểm đầu tiên có đúng k thành phần không được xử lý bằng nguyên mệnh đề “số thành phần bằng k” nếu muốn dùng mẫu tìm true đầu tiên. Có thể phải đổi thành “số thành phần không vượt k” rồi chứng minh ý nghĩa đáp án theo đề.

## 2. Nút thắt khi tìm nhị phân riêng từng truy vấn

Giả sử một lần kiểm tra ở t cần dựng trạng thái sau t cập nhật từ đầu. Có q truy vấn, mỗi truy vấn cần O(log m) lần kiểm tra.

Trong ví dụ kết nối:

1. Khởi tạo DSU với n đỉnh riêng lẻ.
2. Thêm t cạnh đầu bằng unite.
3. Kiểm tra hai đầu truy vấn có cùng gốc không.

Nếu làm độc lập, quá trình khởi tạo và thêm các cạnh tương tự nhau bị lặp cho từng truy vấn và từng giá trị giữa. Cận có thể chứa q nhân m nhân log m, không phù hợp khi cả q và m đều lớn.

### 2.1. Nhiều câu hỏi ở cùng một trạng thái

Nếu mười nghìn truy vấn cùng muốn kiểm tra t bằng 50000, chỉ cần một DSU sau 50000 cạnh rồi hỏi mười nghìn cặp. Không cần xây mười nghìn DSU giống nhau.

Ngay cả khi các giá trị t khác nhau, có thể xử lý chúng theo t tăng:

```text
Bắt đầu ở trạng thái 0.
Thêm dần cập nhật cho tới t nhỏ nhất cần hỏi, trả các kiểm tra ở đó.
Tiếp tục thêm tới t tiếp theo, trả các kiểm tra tiếp theo.
```

Mỗi cập nhật được áp dụng nhiều nhất một lần trong **một vòng gom kiểm tra**. Đó là phần công việc parallel binary search chia sẻ giữa các truy vấn.

### 2.2. Vì sao không thể dùng một lượt duy nhất cho mọi vòng tìm kiếm?

Giá trị giữa mới phụ thuộc kết quả kiểm tra cũ. Sau một vòng, có truy vấn cần kiểm tra ở thời điểm sớm hơn giá trị giữa của vòng trước, có truy vấn cần thời điểm muộn hơn.

Một DSU thường chỉ thêm không thể quay về thời điểm nhỏ hơn. Phiên bản cơ bản của parallel binary search vì vậy khởi tạo lại cấu trúc ở đầu mỗi vòng, rồi quét thời gian tăng cho cả vòng ấy.

Giảm từ một lần dựng riêng cho từng truy vấn xuống một lần dựng chung mỗi vòng vẫn có thể tiết kiệm một hệ số lớn. Không báo mỗi cạnh chỉ được thêm đúng một lần trong toàn thuật toán: nó có thể được thêm lại ở mỗi vòng tìm kiếm.

## 3. Khung tìm kiếm với đáp án không tồn tại

Chọn các thời điểm thật từ 0 đến m. Dùng giá trị m + 1 làm mã “không có thời điểm thỏa yêu cầu”.

Với mỗi truy vấn i, giữ:

```text
low[i] = 0.
high[i] = m + 1.
```

Bất biến:

```text
Đáp án đầu tiên, hoặc mã m+1 nếu không tồn tại,
luôn nằm trong đoạn nguyên đóng [low[i], high[i]].
```

Đây là mẫu giữ đoạn ứng viên, không yêu cầu low luôn là thời điểm sai và high luôn là thời điểm thật đã kiểm tra đúng. Có thể hình dung check tại thời điểm giả m + 1 được định nghĩa là true, chỉ để bảo đảm tồn tại một true đầu tiên trong miền mở rộng.

Không thực hiện thêm một cập nhật thật ở m + 1. Mã này chỉ đại diện kết quả không có đáp án trong lịch cập nhật thật.

### 3.1. Một vòng cho tất cả truy vấn chưa xong

Với mỗi i có low[i] nhỏ hơn high[i]:

```text
mid[i] = low[i] + (high[i] - low[i])/2.
Đưa i vào nhóm bucket[mid[i]].
```

Sau đó dựng cấu trúc từ trạng thái 0, quét t tăng và trả mọi check thuộc bucket[t].

Khi có kết quả:

```text
Nếu check(i, mid) đúng:
    high[i] = mid.
Ngược lại:
    low[i] = mid + 1.
```

True giữ mid vì đáp án có thể chính là mid. False loại cả các thời điểm không lớn hơn mid nhờ tính đơn điệu.

### 3.2. Vì sao không cần bucket cho m + 1?

Nếu low nhỏ hơn high và high không vượt m + 1, trung điểm lấy phần nguyên luôn nhỏ hơn high, nên mid không vượt m.

Những truy vấn không bao giờ thỏa sẽ dần tăng low đến m + 1. Khi low bằng high bằng m + 1, chúng đã kết thúc và không được đưa vào bucket nữa.

Như vậy chỉ cần kiểm tra các thời điểm thật 0 đến m. Không đọc cạnh thứ m + 1 hoặc thêm một thao tác giả vào cấu trúc.

### 3.3. Phải xử lý thời điểm 0

Với truy vấn liên thông của một đỉnh với chính nó, check đúng ngay khi chưa có cạnh. Nếu chỉ tạo bucket từ 1 đến m, truy vấn này có thể nhận đáp án 1 hoặc mã sai khi m bằng 0.

Có thể xử lý riêng những truy vấn đã thỏa ở 0 rồi tìm trên thời điểm dương. Cũng có thể giữ thời điểm 0 trong khung thống nhất như chương trình của bài. Cần chọn và giữ một hợp đồng, không quên xử lý cả hai chỗ.

### 3.4. Số vòng kết thúc

Mỗi vòng làm đoạn ứng viên của mỗi truy vấn chưa xong nhỏ đi xấp xỉ một nửa. Ban đầu có m + 2 kết quả có thể: các thời điểm 0 đến m và mã m + 1.

Số lần kiểm tra của một truy vấn không vượt `ceil(log2(m+2))` theo mẫu chia khoảng này. Khi m bằng 0 vẫn có hai khả năng 0 hoặc 1, cần tối đa một lần kiểm tra tại 0.

Các truy vấn kết thúc sớm không cần kiểm tra thêm, nhưng việc quét danh sách q truy vấn để xác định truy vấn chưa xong vẫn có chi phí cần cộng trong mỗi vòng.

## 4. Các điều kiện để chia sẻ kiểm tra có lợi

Parallel binary search thường phù hợp khi có đủ các tính chất sau:

1. Mỗi truy vấn tìm một ngưỡng đầu tiên hoặc cuối cùng của mệnh đề đơn điệu.
2. Mọi truy vấn dùng chung một trục cập nhật hay đáp án có thể sắp thứ tự.
3. Dựng trạng thái theo trục ấy tăng dần rẻ hơn dựng độc lập từ đầu cho mỗi truy vấn.
4. Ở một trạng thái đã có, đánh giá một truy vấn tương đối nhanh.
5. Toàn bộ dữ liệu cần thiết được biết trước để gom các lần kiểm tra.

Không cần các bộ dữ liệu truy vấn giống nhau; chúng chỉ cần chia sẻ được trạng thái đã xây.

Nếu check(i,t) vốn O(1) và không cần trạng thái đắt tiền, tìm nhị phân riêng từng truy vấn có thể đã đủ đơn giản. Gom bucket không tự giảm số lần kiểm tra từ q log m xuống log m; nó chủ yếu giảm phần chuẩn bị dùng chung.

Nếu mỗi truy vấn vẫn phải duyệt một danh sách rất dài ở mỗi lần kiểm tra, chi phí kiểm tra ấy vẫn nhân số vòng. Kỹ thuật không làm phần riêng của mỗi truy vấn biến mất.
## 5. Bài toán mẫu: thời điểm hai đỉnh bắt đầu liên thông

Cho n đỉnh vô hướng, ban đầu chưa có cạnh. Có m cạnh được thêm theo thứ tự cố định, cạnh t xuất hiện ở thời điểm t và tồn tại mãi sau đó.

Mỗi truy vấn `(u,v)` hỏi số cạnh đầu tiên ít nhất cần thêm để u và v liên thông. Nếu chúng không bao giờ liên thông sau cả m cạnh, in -1.

Đáp án có thể bằng 0 khi u bằng v. Cạnh trùng và cạnh khuyên được phép; chúng không nhất thiết làm thay đổi các thành phần.

### 5.1. Mệnh đề kiểm tra

```text
check(i,t) = hai đỉnh của truy vấn i cùng thành phần
             trong đồ thị chứa các cạnh 1..t.
```

Tại t bằng 0, mọi đỉnh ở thành phần riêng. Khi t tăng, chỉ thêm cạnh, nên hai đỉnh đã nối nhau không thể bị tách. Mệnh đề đơn điệu theo đúng chiều cần tìm true đầu tiên.

Một DSU có thể trả check bằng find(u) bằng find(v). Đọc cạnh theo thời gian tăng và gọi unite tạo đúng trạng thái cho các bucket của một vòng.

### 5.2. DSU phải được làm mới đầu mỗi vòng

Trong một vòng, DSU lần lượt biểu diễn đồ thị ở t bằng 0, 1, 2, ... đến trung điểm lớn nhất cần kiểm tra. Không xóa cạnh trong vòng, nên dùng DSU thường với nén đường đi và gộp theo kích thước.

Ở vòng kế tiếp, khởi tạo lại parent, size từ n đỉnh riêng. Một bucket có thời điểm 1 không được thấy kết nối từ thời điểm 5 của cuối vòng trước.

Không cần DSU rollback cho phiên bản gom theo vòng này. Rollback có thể xuất hiện trong một cách tổ chức khác, nhưng không phải điều kiện bắt buộc của parallel binary search.

### 5.3. Dùng hết trạng thái tại một bucket

Tại thời điểm t, thêm cạnh t trước rồi kiểm tra mọi truy vấn trong bucket[t]. Với bucket[0], chưa thêm cạnh nào.

Nếu nhiều cạnh có cùng trọng số nhưng trục tìm là **số cạnh đầu đã thêm**, mỗi dòng vẫn là một thời điểm riêng theo thứ tự đầu vào. Nếu đề hỏi ngưỡng trọng số, phải xây trục theo ý nghĩa ngưỡng ấy; không trả số dòng rồi in như một trọng số.

## 6. C++17: gom trung điểm và quét DSU

### 6.1. Quy định đầu vào

Đầu vào:

```text
n m q
m dòng u v: cạnh theo thời điểm 1..m
q dòng u v: các truy vấn
```

Giới hạn:

```text
1 <= n <= 200000
0 <= m,q <= 200000
Các đỉnh được đánh số từ 1 đến n.
Đồ thị vô hướng, cạnh chỉ thêm và không bị xóa.
```

Mỗi truy vấn in một số: thời điểm đầu tiên từ 0 đến m, hoặc -1 nếu không có. Toàn bộ lịch cạnh và truy vấn đã biết trước.

### 6.2. Chương trình đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

class DSU {
    vector<int> parent;
    vector<int> size;

public:
    explicit DSU(int n) : parent(n), size(n, 1) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int x) {
        int root = x;
        while (parent[root] != root) root = parent[root];
        while (parent[x] != x) {
            int next = parent[x];
            parent[x] = root;
            x = next;
        }
        return root;
    }

    void unite(int u, int v) {
        int a = find(u);
        int b = find(v);
        if (a == b) return;
        if (size[a] < size[b]) swap(a, b);
        parent[b] = a;
        size[a] += size[b];
    }

    bool same(int u, int v) {
        return find(u) == find(v);
    }
};

struct Edge {
    int u, v;
};

struct Query {
    int u, v;
    int low, high;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;
    vector<Edge> edges(m + 1);
    for (int t = 1; t <= m; ++t) {
        cin >> edges[t].u >> edges[t].v;
        --edges[t].u;
        --edges[t].v;
    }

    vector<Query> queries(q);
    for (Query &query : queries) {
        cin >> query.u >> query.v;
        --query.u;
        --query.v;
        query.low = 0;
        query.high = m + 1;
    }

    while (true) {
        vector<vector<int>> bucket(m + 1);
        bool pending = false;
        int maximumMid = 0;

        for (int id = 0; id < q; ++id) {
            const Query &query = queries[id];
            if (query.low == query.high) continue;

            pending = true;
            int middle = query.low + (query.high - query.low) / 2;
            bucket[middle].push_back(id);
            maximumMid = max(maximumMid, middle);
        }
        if (!pending) break;

        DSU dsu(n);
        for (int t = 0; t <= maximumMid; ++t) {
            if (t > 0) dsu.unite(edges[t].u, edges[t].v);

            for (int id : bucket[t]) {
                Query &query = queries[id];
                if (dsu.same(query.u, query.v)) {
                    query.high = t;
                } else {
                    query.low = t + 1;
                }
            }
        }
    }

    for (const Query &query : queries) {
        int answer = query.low;
        cout << (answer == m + 1 ? -1 : answer) << '\n';
    }
}
```

Trong một vòng, mỗi truy vấn chưa xong nằm ở đúng một bucket. Cập nhật low hoặc high trong lượt quét không đưa truy vấn vào một bucket mới ngay trong cùng vòng; trung điểm mới được tính ở vòng sau.

bucket chỉ có các chỉ số thời điểm 0 đến m. maximumMid giúp không cần áp dụng những cạnh muộn hơn mọi lần kiểm tra của vòng đó. Cấp phát danh sách bucket vẫn có m + 1 ô quản lý, nên phần bộ nhớ và khởi tạo ấy vẫn theo m.

Khi q bằng 0, vòng đầu không có truy vấn chờ và kết thúc, không khởi tạo DSU. Khi m bằng 0, bucket duy nhất là 0; mọi cặp cùng đỉnh nhận 0, các cặp khác nhau nhận mã 1 và được in -1.

### 6.3. Ví dụ có đủ các loại đáp án

Đầu vào:

```text
6 5 5
1 2
3 4
2 3
4 5
1 3
1 4
1 5
2 2
1 6
3 4
```

Đầu ra cần có:

```text
3
4
0
-1
2
```

Đỉnh 6 không có cạnh nên không bao giờ nối với 1. Cạnh thứ 5 nối hai đỉnh đã ở cùng nhóm, không tạo thời điểm liên thông sớm hơn cho truy vấn nào. Truy vấn 2 với chính nó đúng ngay ở 0.

### 6.4. Theo dõi các vòng tìm kiếm

Mọi khoảng ban đầu là `[0,6]`, với 6 là mã không tồn tại. Trung điểm đầu của mọi truy vấn là 3.

| Truy vấn | Sau kiểm tra ở 3 | Trung điểm vòng 2 | Khoảng sau vòng 2 | Trung điểm vòng 3 | Kết quả cuối |
|---|---|---:|---|---:|---:|
| 1 với 4 | Đúng, `[0,3]` | 1 | `[2,3]` | 2 | 3 |
| 1 với 5 | Sai, `[4,6]` | 5 | `[4,5]` | 4 | 4 |
| 2 với 2 | Đúng, `[0,3]` | 1 | `[0,1]` | 0 | 0 |
| 1 với 6 | Sai, `[4,6]` | 5 | `[6,6]` | Không cần | -1 |
| 3 với 4 | Đúng, `[0,3]` | 1 | `[2,3]` | 2 | 2 |

Vòng 2 dùng cùng một DSU: trả các truy vấn ở thời điểm 1, tiếp tục thêm tới 5 rồi trả nhóm thời điểm 5. Vòng 3 phải bắt đầu lại từ trạng thái 0 vì có truy vấn cần kiểm tra 0, không thể dùng nguyên DSU đã có năm cạnh.

Không phải mọi truy vấn cần số vòng bằng nhau. Truy vấn không có đáp án đã kết thúc sau vòng 2 trong ví dụ, trong khi các truy vấn khác tiếp tục.

## 7. Chứng minh tính đúng của toàn bộ thuật toán

### 7.1. Bộ kiểm tra tại từng thời điểm là đúng

Ở đầu một vòng, DSU có mỗi đỉnh ở một nhóm. Trước khi xử lý bucket[t], các cạnh 1 đến t đã được gộp, cạnh lớn hơn t chưa được thêm.

Bằng bất biến DSU theo thêm cạnh vô hướng, same(u,v) đúng khi và chỉ khi hai đỉnh liên thông trong đồ thị sau t cạnh. Vì vậy mọi kết quả check dùng để cập nhật biên là kết quả thật, không phụ thuộc lịch sử của vòng trước.

### 7.2. Mỗi lần cập nhật giữ lại đáp án

Gọi ans là thời điểm thật đầu tiên, hoặc m + 1 nếu không có. Ban đầu ans nằm trong `[0,m+1]`.

Nếu check ở mid đúng, mọi thời điểm nhỏ hơn ans đều sai và ans không vượt mid. Giữ `[low,mid]` không loại ans.

Nếu check ở mid sai, không có thời điểm không lớn hơn mid thỏa yêu cầu, nên ans lớn hơn mid. Giữ `[mid+1,high]` không loại ans, kể cả khi ans là mã m + 1.

Do đó bất biến khoảng ứng viên đúng sau từng lần kiểm tra.

### 7.3. Khoảng nhỏ dần và kết thúc

Khi low nhỏ hơn high, mid nhỏ hơn high. Nhánh đúng giảm high hoặc giữ low rồi bỏ ít nhất một phần bên phải; nhánh sai tăng low ít nhất một đơn vị. Khoảng nguyên nhỏ dần, cuối cùng low bằng high.

Theo bất biến, giá trị duy nhất ấy là ans. Việc gom các truy vấn không thay công thức tìm nhị phân của từng truy vấn; nó chỉ đổi cách chuẩn bị trạng thái cho các lần kiểm tra trong cùng vòng.

### 7.4. Thứ tự đầu ra

Các Query không bị sắp lại trong chương trình; bucket chỉ giữ id tham chiếu tới chúng. Duyệt queries sau khi xong in đúng thứ tự đầu vào. Nếu dùng một danh sách kiểm tra được sắp theo mid thay cho bucket, cũng phải giữ id gốc để cập nhật đúng truy vấn và xuất đúng vị trí.

## 8. Đánh giá hiệu quả và tài nguyên

Gọi R là số vòng có truy vấn chờ, với `R <= ceil(log2(m+2))`. Trong mỗi vòng:

- Tạo và khởi tạo bucket có m + 1 ô, quét q truy vấn để gom.
- Khởi tạo DSU O(n).
- Thêm tối đa m cạnh.
- Kiểm tra tối đa q cặp.

Với DSU gộp kích thước và nén đường đi, một cận toàn bài là:

```text
O(m + q + R*(n + m + q + (m+q)*alpha(n))) thời gian.
O(n + m + q) bộ nhớ.
```

Có thể viết gọn phần chính là `O((n+m+q)*alpha(n)*log(m+2))`, nhưng dạng tách cho thấy rõ chi phí làm mới n đỉnh và bucket dù số gộp thực tế ít.

### 8.1. Số lần kiểm tra vẫn là q log m

Kỹ thuật không làm một truy vấn giải xong chỉ bằng một lần hỏi. Nó chia sẻ các lượt dựng trạng thái giữa nhiều truy vấn. Tổng số phép same có thể vẫn O(q log(m+2)).

Nếu check riêng của mỗi truy vấn đắt, cần tính phần đó đầy đủ. Khi truy vấn chỉ là một cặp đỉnh, một số lượng hằng số find làm phần riêng khá rẻ.

### 8.2. Sắp các lần kiểm tra thay cho mảng bucket

Một cách khác là gom các cặp `(mid,id)` của truy vấn chưa xong rồi sắp theo mid. Sau đó quét cập nhật đến từng mid cần hỏi.

Cách ấy không tạo m + 1 vector bucket, nhưng có chi phí sắp O(q log(q+1)) mỗi vòng trong trường hợp xấu nhất. Nó có thể phù hợp khi m lớn mà ít truy vấn cần kiểm tra, hoặc khi các ngưỡng không nằm trong miền số nguyên liên tiếp nhỏ.

Không báo cùng một cận khởi tạo bucket cho cách sắp, hay bỏ chi phí sắp của cách thứ hai. Lựa chọn phụ thuộc miền tìm và số lượng query.

### 8.3. Các bản ghi của vòng cũ phải được bỏ

Chương trình tạo bucket mới mỗi vòng, nên không còn id từ vòng trước. Nếu tái sử dụng cùng một mảng bucket để giảm cấp phát, phải clear đủ các bucket đã dùng trước khi gom vòng mới.

Một truy vấn bị lưu hai lần trong một vòng có thể được kiểm tra ở hai trạng thái khác nhau sau khi biên đã đổi, làm hỏng bất biến. Một id đã kết thúc còn sót trong bucket cũng không được xử lý lại theo một mid cũ.

### 8.4. Không cần giữ toàn bộ trạng thái mọi thời điểm

Phiên bản theo vòng chỉ giữ một DSU đang quét và lịch cạnh. Nó không tạo m DSU hoặc m bản sao parent. Bộ nhớ không phải O(nm).

Đổi lại, nó phải phát lại các cạnh qua nhiều vòng. Nếu đề đã có một cấu trúc lịch sử hoặc cho phép xử lý một kiểu truy vấn chuyên biệt hơn, có thể có cách đánh đổi thời gian/bộ nhớ khác. Parallel binary search là một cách tổ chức chia sẻ kiểm tra, không phải lựa chọn duy nhất cho mọi bài ngưỡng.
## 9. Ứng dụng với Fenwick: ngưỡng tích lũy của nhiều nhóm vị trí

Không phải mọi bộ kiểm tra trong parallel binary search đều là DSU. Phần dùng chung có thể là một cấu trúc duy trì các cập nhật theo thời gian, miễn mệnh đề của mỗi truy vấn đơn điệu.

Xét p vị trí trên một vòng, đánh số 1 đến p. Mỗi vị trí thuộc đúng một trong g nhóm. Mỗi nhóm có một mức cần đạt riêng.

Có m sự kiện, sự kiện t cộng một lượng không âm d vào các vị trí trên một đoạn vòng từ l đến r:

- Nếu l không vượt r, đoạn là `[l,r]`.
- Nếu l lớn hơn r, đoạn gồm `[l,p]` và `[1,r]`.
- Nếu l bằng r, chỉ cộng tại vị trí ấy, không phải cả vòng.

Nhóm i đạt yêu cầu khi tổng các giá trị hiện tại tại mọi vị trí thuộc nhóm ít nhất bằng need[i]. Hỏi thời điểm sớm nhất đạt, tính cả 0; nếu không đạt sau mọi sự kiện, trả -1.

### 9.1. Chứng minh đơn điệu từ lượng cộng không âm

Mỗi vị trí không giảm theo thời gian. Tổng các vị trí của một nhóm cũng không giảm, nên mệnh đề:

```text
check(i,t) = tổng giá trị tại các vị trí thuộc nhóm i
             sau t sự kiện >= need[i]
```

là đơn điệu.

Một nhóm không có vị trí nào có tổng luôn bằng 0. Nếu need bằng 0 thì đạt ngay ở thời điểm 0; nếu need dương thì không bao giờ đạt. Không giả sử mỗi nhóm bắt buộc có ít nhất một vị trí nếu đầu vào không bảo đảm.

Nếu d có thể âm, tổng nhóm có thể giảm. Một Fenwick vẫn cộng và trả giá trị điểm đúng, nhưng tìm nhị phân theo thời gian không còn được bảo đảm. Tính đúng của cấu trúc kiểm tra và tính đơn điệu của mệnh đề là hai nghĩa vụ khác nhau.

### 9.2. Cộng đoạn, đọc giá trị tại một điểm

Dùng Fenwick trên mảng hiệu:

```text
Cộng d vào [l,r]:
    add(l, d)
    nếu r+1 <= p: add(r+1, -d)

Giá trị hiện tại tại vị trí x:
    prefix(x) của mảng hiệu.
```

Một sự kiện vòng được tách thành tối đa hai đoạn bình thường, nên có O(1) lần cập nhật Fenwick, mỗi lần O(log p).

Mảng hiệu có các phần tử âm do dấu trừ ở r + 1. Điều này không mâu thuẫn với tính đơn điệu vừa chứng minh: các **giá trị điểm thật** chỉ nhận lượng không âm. Mảng hiệu là một cách biểu diễn kỹ thuật, không phải những đại lượng dùng làm check trực tiếp.

### 9.3. Kiểm tra riêng từng nhóm không phải O(1)

Giữ danh sách những vị trí thuộc mỗi nhóm. Tại thời điểm t, duyệt danh sách của nhóm i và đọc mỗi giá trị điểm qua Fenwick, cộng lại để so với need[i].

Một nhóm có s_i vị trí tốn O(s_i log p) cho một lần kiểm tra trong trường hợp xấu nhất. Trong một vòng, mỗi nhóm được hỏi ở nhiều nhất một midpoint, nên tổng số lần đọc vị trí không vượt:

```text
s_1 + ... + s_g = p.
```

Do mỗi vị trí thuộc đúng một nhóm, toàn bộ phần kiểm tra nhóm trong một vòng có cận O(p log p), không phải O(gp log p).

Nếu các nhóm là những danh sách có thể chồng lấn, phải thay p trong cận này bằng tổng độ dài các danh sách thực sự được duyệt. Không dùng tính phân hoạch của ví dụ cho một miền dữ liệu khác.

### 9.4. Dừng sớm có chứng minh và tránh tràn tổng

Chỉ cần biết tổng có đạt ngưỡng, không cần tính tổng thật sau khi đã đủ. Mọi giá trị điểm không âm nên có thể dừng ngay khi tổng đạt need.

Giả sử accumulated còn nhỏ hơn need và đọc được value không âm. So:

```text
Nếu value >= need - accumulated: đủ, trả true.
Nếu không: accumulated += value.
```

Ở nhánh cộng, tổng mới vẫn nhỏ hơn need, nên nếu need nằm trong long long, accumulated cũng được giữ trong miền ấy. Không tính một phép cộng có thể tràn rồi mới dùng min để chặn kết quả.

Điều kiện dừng sớm dựa vào không âm. Với một danh sách có số âm, một tổng đầu đã đạt có thể bị các số sau kéo xuống và không được kết luận trước khi xét đủ.

## 10. C++17: tìm thời điểm đạt của các nhóm trên vòng

### 10.1. Quy định đầu vào

Đầu vào:

```text
g p m
p số owner[x]: nhóm sở hữu mỗi vị trí x từ 1 đến p
g số need[i]: mức cần đạt của mỗi nhóm
m dòng l r d: các sự kiện cộng đoạn vòng theo thứ tự
```

Giới hạn:

```text
1 <= g,p <= 100000
0 <= m <= 100000
1 <= owner[x] <= g
0 <= need[i] <= 10^18
1 <= l,r <= p
0 <= d <= 10^9.
```

Các giá trị ban đầu tại vị trí đều bằng 0. Mỗi nhóm in một thời điểm từ 0 đến m hoặc -1, theo thứ tự nhóm 1 đến g. Không có truy vấn thay đổi các nhóm trong quá trình sự kiện diễn ra.

### 10.2. Chương trình đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

class FenwickDifference {
    int n;
    vector<long long> bit;

    void add(int position, long long delta) {
        for (int x = position; x <= n; x += x & -x) {
            bit[x] += delta;
        }
    }

public:
    explicit FenwickDifference(int size) : n(size), bit(size + 1, 0) {}

    void rangeAdd(int left, int right, long long delta) {
        add(left, delta);
        if (right < n) add(right + 1, -delta);
    }

    long long pointValue(int position) const {
        long long value = 0;
        for (int x = position; x > 0; x -= x & -x) {
            value += bit[x];
        }
        return value;
    }
};

struct Event {
    int left, right;
    long long delta;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int groups, positions, events;
    cin >> groups >> positions >> events;

    vector<vector<int>> owned(groups);
    for (int x = 1; x <= positions; ++x) {
        int owner;
        cin >> owner;
        owned[owner - 1].push_back(x);
    }

    vector<long long> need(groups);
    for (long long &value : need) cin >> value;

    vector<Event> update(events + 1);
    for (int t = 1; t <= events; ++t) {
        cin >> update[t].left >> update[t].right >> update[t].delta;
    }

    vector<int> low(groups, 0), high(groups, events + 1);

    while (true) {
        vector<vector<int>> bucket(events + 1);
        bool pending = false;
        int maximumMid = 0;

        for (int id = 0; id < groups; ++id) {
            if (low[id] == high[id]) continue;
            pending = true;
            int middle = low[id] + (high[id] - low[id]) / 2;
            bucket[middle].push_back(id);
            maximumMid = max(maximumMid, middle);
        }
        if (!pending) break;

        FenwickDifference tree(positions);
        for (int t = 0; t <= maximumMid; ++t) {
            if (t > 0) {
                const Event &event = update[t];
                if (event.left <= event.right) {
                    tree.rangeAdd(event.left, event.right, event.delta);
                } else {
                    tree.rangeAdd(event.left, positions, event.delta);
                    tree.rangeAdd(1, event.right, event.delta);
                }
            }

            for (int id : bucket[t]) {
                bool enough = (need[id] == 0);
                long long accumulated = 0;
                if (!enough) {
                    for (int x : owned[id]) {
                        long long value = tree.pointValue(x);
                        if (value >= need[id] - accumulated) {
                            enough = true;
                            break;
                        }
                        accumulated += value;
                    }
                }

                if (enough) high[id] = t;
                else low[id] = t + 1;
            }
        }
    }

    for (int id = 0; id < groups; ++id) {
        cout << (low[id] == events + 1 ? -1 : low[id]) << '\n';
    }
}
```

Fenwick luôn được tạo mới trong mỗi vòng. Nó chứa mảng hiệu của đúng t sự kiện đầu trước khi trả bucket[t]. Các danh sách owned cố định và được dùng lại, nhưng các giá trị tích lũy không được giữ từ một midpoint sang một nhóm khác.

Biến accumulated khởi tạo riêng cho mỗi lần kiểm tra. Không cộng số đọc ở thời điểm trước vào số đọc ở thời điểm mới: mỗi pointValue đã là **toàn bộ giá trị hiện hành** của vị trí ấy, không phải lượng tăng kể từ lần check trước.

### 10.3. Ví dụ có đoạn vòng và nhóm không đạt

Đầu vào:

```text
4 5 3
1 2 1 3 2
7 8 1 0
1 3 2
5 2 3
3 3 4
```

Nhóm 1 sở hữu vị trí 1,3; nhóm 2 sở hữu 2,5; nhóm 3 sở hữu 4; nhóm 4 không có vị trí.

| Sau thời điểm | Giá trị tại các vị trí 1..5 | Tổng nhóm 1 | Tổng nhóm 2 | Tổng nhóm 3 |
|---:|---|---:|---:|---:|
| 0 | `[0,0,0,0,0]` | 0 | 0 | 0 |
| 1 | `[2,2,2,0,0]` | 4 | 2 | 0 |
| 2 | `[5,5,2,0,3]` | 7 | 8 | 0 |
| 3 | `[5,5,6,0,3]` | 11 | 8 | 0 |

Sự kiện thứ hai đi từ 5 tới 2 trên vòng, nên cộng vị trí 5,1,2. Nhóm 1 và 2 đạt lần đầu ở 2. Nhóm 3 không đạt, nhóm 4 có need bằng 0 nên đạt ở 0 dù danh sách vị trí rỗng.

Đầu ra cần có:

```text
2
2
-1
0
```

### 10.4. Miền số và điều kiện dừng sớm

Mỗi vị trí nhận không quá m lần cộng, mỗi lần không quá `10^9`, nên giá trị điểm không vượt `10^14`. Các cập nhật kỹ thuật trên mảng hiệu có dấu âm nhưng tổng số lượng cập nhật vẫn cho một cận an toàn trong long long ở giới hạn trên.

Tổng của một nhóm có thể tới `p * 10^14 = 10^19`, vượt long long 64 bit có dấu. Chương trình không tính tổng ấy đầy đủ: khi chưa đủ, accumulated luôn nằm trong `[0,need)`, need không vượt `10^18`; nếu một giá trị đủ chạm ngưỡng thì trả true trước phép cộng.

Do đó cận của giá trị điểm và cận của biến đếm ngưỡng đều phù hợp kiểu, dù tổng thật của một nhóm có thể lớn hơn miền kiểu. Không dùng `accumulated = min(need, accumulated + value)` mà bỏ qua việc phép cộng trong ngoặc đã có thể tràn trước khi min thực hiện.

### 10.5. Chi phí toàn lời giải

Gọi R là số vòng, O(log(m+2)). Mỗi vòng:

```text
Khởi tạo Fenwick: O(p).
Khởi tạo bucket và gom nhóm: O(m+g).
Áp dụng tối đa m sự kiện: O(m log(p+1)).
Kiểm tra mọi nhóm đang chờ: O(g + p log(p+1)).
```

Cận tổng có thể viết:

```text
O(p + g + m
  + log(m+2)*(m + g + p + (m+p)*log(p+1))).
```

Bộ nhớ O(p+g+m) cho danh sách sở hữu, need, biên, sự kiện, bucket và Fenwick. Dừng sớm có thể giảm số vị trí thực sự đọc trên một số đầu vào, nhưng cận trường hợp xấu vẫn dựa trên việc có thể phải duyệt toàn bộ p vị trí mỗi vòng.

Điểm tiết kiệm không chỉ ở Fenwick. Nếu mỗi nhóm chạy một tìm kiếm riêng và mỗi lần dựng lại mọi sự kiện, phần phát lại m cập nhật sẽ bị nhân g. Gom midpoint cho phép chia sẻ phần đó qua mọi nhóm trong cùng vòng.
## 11. Chọn miền đáp án và quy ước biên khác

### 11.1. Chỉ tìm trên các ngưỡng thực sự làm trạng thái đổi

Nếu cạnh có trọng số lớn và truy vấn hỏi trọng số nhỏ nhất để hai đỉnh liên thông, trạng thái chỉ đổi khi ngưỡng đi qua một trọng số có trong dữ liệu. Có thể sắp các trọng số phân biệt rồi tìm trên chỉ số của danh sách ấy.

Khi kiểm tra một ngưỡng W, phải thêm **mọi** cạnh có trọng số không vượt W. Nếu nhiều cạnh cùng trọng số, chỉ số sau một vài cạnh trong nhóm không phải một ngưỡng trọng số mới của bài.

Giữ cả hai nghĩa:

```text
Chỉ số tìm kiếm: vị trí trong danh sách ngưỡng.
Giá trị trả về: trọng số gốc tại vị trí ấy.
```

Có thể có trường hợp thỏa ngay trước mọi cạnh, như u bằng v. Với bài hỏi một ngưỡng số có thể nhỏ tùy ý, cần đọc quy định đầu ra cho trường hợp này; không tự trả một trọng số cạnh bất kỳ hoặc 0 nếu đề không định nghĩa như vậy.

### 11.2. Biên sai/đúng là một mẫu khác, cũng có thể dùng

Một cách tìm true đầu tiên dùng:

```text
lo = một ngưỡng đã biết sai.
hi = một ngưỡng đã biết đúng hoặc mã giả đúng.
Trong khi hi - lo > 1:
    mid = lo + (hi - lo)/2.
    true -> hi = mid.
    false -> lo = mid.
```

Nếu thời điểm 0 có thể đúng, có thể đặt lo bằng -1 như một ngưỡng giả sai, hi bằng m + 1 như ngưỡng giả đúng. Khi đó các midpoint vẫn thuộc thời điểm thật nếu truy vấn chưa xong và các cận được giữ đúng.

Đó là một hợp đồng khác với đoạn ứng viên đóng `[low,high]` của hai chương trình. Không lấy điều kiện dừng `hi-lo>1` của mẫu này rồi dùng cập nhật false bằng `low=mid+1` mà chưa suy lại bất biến.

Một lỗi thường gặp là đặt lo bằng 0 và tuyên bố nó sai, dù u bằng v hoặc need bằng 0 làm check ở 0 đúng. Chỉ một cơ sở sai đã đủ loại đáp án thật khỏi miền tìm ngay từ đầu.

### 11.3. Tìm true cuối cùng

Nếu mệnh đề có dạng true rồi false và cần giá trị lớn nhất đúng, có thể thiết kế một mẫu tìm true cuối cùng với biên tương ứng, hoặc đổi biến trục để trở về false rồi true.

Đừng chỉ đảo dấu so sánh nhưng giữ nguyên toàn bộ cách cập nhật và mã không tồn tại. Cần nêu lại:

- Đáp án nằm ở đoạn ứng viên nào?
- Ngưỡng giả ở bên nào biểu diễn không có đáp án?
- Trung điểm lấy tròn xuống hay lên để khoảng luôn giảm?
- Đúng và sai loại phía nào?

Việc gom midpoint theo vòng vẫn có thể áp dụng khi các lần kiểm tra chia sẻ được một lượt xây trạng thái theo thứ tự thích hợp. Tuy nhiên, bộ quét cập nhật và hướng đơn điệu của check phải được phân tích lại cho bài cụ thể.

### 11.4. Kiểm tra trước các trường hợp biên

Có thể trả riêng những truy vấn thỏa ở thời điểm 0 hoặc chắc chắn không thỏa ở m bằng một lượt kiểm tra cuối. Điều đó có thể giảm số truy vấn còn tìm hoặc giúp dùng cận đã biết đúng/sai rõ hơn.

Nhưng lượt kiểm tra trước cũng có chi phí. Nếu hai chương trình đã xử lý thống nhất cả 0 và m + 1, không bắt buộc thêm nó để lời giải đúng.

Nếu xử lý riêng, đánh dấu truy vấn đã xong để không đưa lại vào bucket. Không để một nhánh vừa ghi đáp án cố định vừa tiếp tục cập nhật low/high theo một khoảng không chứa giá trị ấy.

## 12. Trạng thái dùng chung phải độc lập với lịch sử kiểm tra

### 12.1. Bộ kiểm tra không được tiêu thụ dữ liệu cho truy vấn sau

Trong một bucket, các query cần cùng quan sát trạng thái sau t cập nhật. Nếu check đầu xóa phần tử khỏi cấu trúc để tính riêng cho nó, check sau không còn nhận cùng trạng thái, trừ khi phần thay đổi được phục hồi trước khi chuyển query.

Ví dụ hỏi số phần tử đủ điều kiện chỉ cần đọc tần suất; không pop các phần tử ấy khỏi heap như một thao tác lấy hàng thật. Parallel binary search dùng một bộ kiểm tra sự tồn tại hoặc ngưỡng, không tự biến mỗi check thành một thao tác thay đổi lịch bài toán.

Find có nén đường đi trong DSU có thể sửa parent, nhưng không đổi phân hoạch logic. Nó vẫn an toàn cho các query sau cùng thời điểm vì mọi câu trả lời liên thông giữ nguyên. Điều cần bảo toàn là ý nghĩa trạng thái, không nhất thiết từng byte bộ nhớ.

### 12.2. Chỉ số cập nhật và dữ liệu thật phải được làm mới cùng nhau

Nếu dựng Fenwick hoặc DSU mới ở đầu vòng nhưng giữ con trỏ eventPos từ vòng trước, bộ quét có thể bỏ qua các cập nhật đầu. Ngược lại, giữ dữ liệu cũ nhưng đặt con trỏ về 0 sẽ áp dụng cập nhật hai lần trong một cấu trúc cộng dồn.

Cặp trạng thái cần nhất quán:

```text
Cấu trúc đang biểu diễn đúng bao nhiêu cập nhật đầu?
Con trỏ cập nhật tiếp theo là gì?
```

Trong chương trình, vòng t bắt đầu từ 0 và cấu trúc mới được tạo trong cùng vòng while, nên hai phần khởi đầu đồng bộ.

### 12.3. Không nhầm check tích lũy với check phần còn lại

Có những biến thể chia để trị offline giữ trạng thái ở một mốc giữa, phân query sang hai nửa và có thể trừ bớt đóng góp khỏi ngưỡng của nhóm đi phải. Đó là một thiết kế khác có bất biến “phần còn thiếu” riêng.

Hai chương trình trong bài không dùng ngưỡng dư qua các vòng. need và câu hỏi gốc luôn giữ nguyên; mỗi lần check quan sát toàn bộ trạng thái ở t từ đầu lịch.

Nếu tự trừ need sau một check rồi vòng sau lại dựng toàn bộ các cập nhật 1..t, có thể tính phần đóng góp cũ hai lần. Không ghép một mẹo trừ nhu cầu của thuật toán khác vào mẫu theo vòng mà không viết lại bất biến.

### 12.4. Trung điểm của mỗi vòng là một ảnh chụp cố định

Sau khi gom bucket, mỗi truy vấn được kiểm tra tại midpoint đã chọn ở đầu vòng. Kết quả chỉ cập nhật biên cho vòng kế tiếp.

Không đẩy ngay query vào một bucket nhỏ hơn t trong cùng lượt quét, vì cấu trúc đã đi qua trạng thái ấy và không quay lại. Đẩy vào một bucket lớn hơn có vẻ thực hiện được với một số query nhưng làm cách tổ chức phức tạp, cần chứng minh riêng về số lần kiểm tra và chi phí.

Mẫu gom toàn bộ trước khi quét giữ mỗi query nhiều nhất một lần kiểm tra mỗi vòng, dễ chứng minh số vòng và việc chia sẻ cập nhật.

## 13. Những trường hợp cần một hướng khác

### 13.1. Mệnh đề không đơn điệu

Một vị trí nhận lần lượt các lượng `+10, -10, +10`, cần ít nhất 5. Giá trị theo thời gian 0..3 là:

```text
0, 10, 0, 10.
```

Mệnh đề là false, true, false, true. Thời điểm đầu tiên đúng là 1, nhưng mẫu tìm trên `[0,4]` kiểm tra mid bằng 2, thấy false rồi loại mọi thời điểm không lớn hơn 2. Nó có thể trả 3 và bỏ mất đáp án 1.

Fenwick có thể tính đúng cả ba cập nhật, mọi thao tác trên cấu trúc đều hợp lệ, nhưng toàn bộ tìm nhị phân sai vì không có đơn điệu. Đây là lỗi mô hình, không phải sửa bucket hay chọn một midpoint khác trên một ca là đủ.

### 13.2. Mỗi truy vấn có lịch cập nhật riêng

Nếu query i sử dụng những cập nhật khác hoàn toàn query j, một trạng thái chung sau t thao tác có thể không tồn tại. Gom cùng mid về một số nguyên không đủ tạo chia sẻ.

Có thể vẫn có một cách nhóm theo cấu trúc khác, nhưng cần chứng minh bộ quét chung trả đúng check cho từng query. Không dùng parallel binary search chỉ vì có nhiều truy vấn và mỗi truy vấn riêng có thể nhị phân.

### 13.3. Chi phí kiểm tra riêng quá lớn

Giả sử q nhóm, mỗi nhóm liệt kê p vị trí và các nhóm chồng lấn hoàn toàn. Khi kiểm tra hết nhóm một vòng, có thể cần q*p lần đọc, không phải p.

Cần tính tổng kích thước dữ liệu được quét theo query. Nếu phần riêng này là nút thắt, việc chia sẻ phát lại cập nhật vẫn chưa đủ, và có thể phải thiết kế thêm một cách tổng hợp hoặc một thuật toán khác theo miền bài.

### 13.4. Số truy vấn rất ít

Với một query, binary search riêng chỉ cần dựng một cấu trúc cho mỗi lần check; parallel binary search có thể cho cùng bậc nhưng thêm cơ chế bucket và quản lý nhiều khoảng không cần thiết.

Nếu có thể tìm đáp án một query bằng một lượt quét thẳng cho đến khi check đúng, thậm chí không cần log vòng. Với rất nhiều query mà mỗi cặp có thời điểm riêng, chia sẻ hoặc một cấu trúc lịch gộp có thể cần thiết hơn.

Lựa chọn cần dựa trên toàn ràng buộc, không phải một quy tắc “nhiều câu hỏi thì luôn dùng parallel binary search”.

### 13.5. Đã có một cấu trúc trả trạng thái lịch sử nhanh

Nếu một cấu trúc persistent hoặc một cách biểu diễn lịch gộp cho phép trả check(i,t) nhanh mà không phát lại m cập nhật, có thể tìm riêng từng query với chi phí chấp nhận được. Đó là một đánh đổi bộ nhớ và tiền xử lý khác.

Trong bài kết nối chỉ thêm, một cây biểu diễn lịch gộp cùng truy vấn tổ tiên có thể phục vụ một số câu hỏi thời điểm liên thông. Cách đó cần xây và chứng minh theo cấu trúc riêng, không phải thay DSU thường bằng một hàm rồi tự có mọi khả năng.

Parallel binary search có ưu điểm dùng lại những bộ kiểm tra quen thuộc như DSU hoặc Fenwick theo một lượt quét, thường dễ tổ chức hơn một cấu trúc lịch sử chuyên biệt. Cần so tài nguyên và độ phức tạp của chính bài đang giải.

## 14. Quy trình thiết kế một lời giải

### Bước 1: Định nghĩa đáp án và thời điểm

Đáp án là số cập nhật đầu đã áp dụng, trọng số ngưỡng, vị trí trong danh sách giá trị hay một giá trị số? Có thời điểm 0 không? Mã không tồn tại là gì?

Viết một ca chỉ có một cập nhật để xác định query ở đúng thời điểm cập nhật ấy phải thấy dữ liệu nào. Chốt điều kiện ít nhất, lớn hơn hoặc không vượt theo đề.

### Bước 2: Viết check và chứng minh đơn điệu

Nêu trạng thái sau t cập nhật, điều query hỏi và vì sao đúng ở t kéo theo đúng ở phía sau. Xác định giả thiết dùng cho lập luận: cạnh không bị xóa, lượng cộng không âm hoặc một cấu trúc tăng khác.

Không thay chứng minh bằng cách log một số true/false rồi thấy chúng có thứ tự trên dữ liệu mẫu.

### Bước 3: Tách phần chung và phần riêng

Phần chung là dựng trạng thái qua các cập nhật. Phần riêng là đánh giá query trên trạng thái đó. Tính chi phí mỗi phần, cùng tổng số đỉnh, vị trí hoặc danh sách mà mọi query phải duyệt trong một vòng.

Nếu phần chung không chia sẻ được hoặc phần riêng vẫn quá đắt, kỹ thuật có thể chưa tạo lời giải phù hợp.

### Bước 4: Chọn một hợp đồng biên

Có thể dùng đoạn ứng viên `[0,m+1]` như bài, hoặc cận biết sai/đúng. Nêu bất biến, cách xử lý không tồn tại, điều kiện dừng và công thức cập nhật trong cùng một mẫu.

Giải tay ba trường hợp: đáp án 0, đáp án m, không tồn tại. Chúng thường làm lộ sai cận sớm hơn các ca ngẫu nhiên.

### Bước 5: Gom midpoint trước, quét theo thứ tự sau

Mỗi query chưa xong vào đúng một bucket của vòng. Khởi tạo cấu trúc và con trỏ từ trạng thái ban đầu. Tại mỗi t, áp dụng cập nhật cần thiết rồi trả nhóm check cùng t.

Nếu bucket được sắp thay vì mảng, tính thêm chi phí sắp mỗi vòng. Nếu tái dùng bucket, làm sạch các id cũ.

### Bước 6: Tính lại tài nguyên qua số vòng

Không chỉ tính một lượt DSU hay Fenwick. Nhân số vòng theo miền đáp án, cộng khởi tạo và phần kiểm tra mọi query. Tính bộ nhớ của query, lịch cập nhật, bucket và cấu trúc đang quét.

### Bước 7: Kiểm soát số học trong check

Chọn kiểu cho giá trị tích lũy thật, ngưỡng và phép cộng. Nếu chỉ cần so đủ ngưỡng và các đóng góp không âm, có thể dừng hoặc chặn trước phép cộng bằng một lập luận rõ ràng.

Một check bị tràn có thể phá cả giá trị true/false và vẻ đơn điệu của nó. Không sửa biên tìm nhị phân khi nguyên nhân là số học bên trong check.

### Bước 8: Đối chiếu với quét thời gian trực tiếp trên miền nhỏ

Với mỗi query nhỏ, đi t từ 0 đến m, tính check đúng theo định nghĩa và lấy t đầu tiên đúng. So đáp án này với parallel binary search. Cách đối chiếu không dùng cùng mẫu binary search nên giúp phát hiện lỗi biên và mã không tồn tại độc lập hơn.
## 15. Đối chiếu từng lớp trên dữ liệu nhỏ

### 15.1. Bộ kiểm tra liên thông độc lập

Với n và m nhỏ, cho mỗi thời điểm t dựng danh sách kề từ đúng t cạnh đầu. Chạy BFS hoặc DFS để tìm thành phần rồi kiểm tra các cặp query.

Với mỗi query, quét t từ 0 đến m, lấy lần đầu liên thông. Nếu không có, trả -1. Bộ đối chiếu này không dùng tìm nhị phân, không dùng bucket và không dùng cùng cấu trúc DSU, nên có thể phát hiện lỗi ở nhiều lớp.

Không cần thực hiện cách chậm trên dữ liệu n bằng 200000. Nó chỉ phục vụ những bộ nhỏ đủ liệt kê và so với định nghĩa.

### 15.2. Bộ kiểm tra tích lũy độc lập

Với p và m nhỏ, giữ một vector giá trị điểm, ban đầu 0. Sau mỗi sự kiện, cộng trực tiếp trên các vị trí được phủ, kể cả hai phần của đoạn vòng.

Ở từng thời điểm, tính tổng của mọi nhóm trực tiếp trong miền thử đủ nhỏ để không tràn, rồi ghi thời điểm đạt đầu tiên. Nhóm need bằng 0 nhận 0 trước sự kiện đầu; nhóm không vị trí và need dương nhận -1.

Bộ đối chiếu không dùng Fenwick, giúp phân biệt lỗi cộng đoạn vòng với lỗi tổ chức binary search. Nếu hai chương trình cùng dùng sai một công thức l,r, việc chúng khớp nhau chưa đủ; nên có các ca liệt kê trực tiếp vị trí như ví dụ đoạn 5 tới 2 trên vòng năm vị trí.

### 15.3. Kiểm tra theo ba câu hỏi

Nếu đáp án khác, tìm ba thông tin:

1. Midpoint đã được chọn ở vòng nào và tại query nào?
2. Cấu trúc tại midpoint ấy có đúng với trạng thái định nghĩa không?
3. Kết quả check đúng đã được dùng để cập nhật biên theo đúng mẫu chưa?

Nếu check tại một t sai, đối chiếu cấu trúc dùng chung và phần đọc riêng của query. Nếu check đúng nhưng đáp án cuối sai, tập trung vào khởi tạo, sentinel, dấu cập nhật và việc xử lý lại query trong một vòng.

Một bảng log nhỏ có thể chứa:

```text
round, queryId, low trước, high trước, mid, check,
low sau, high sau.
```

Những giá trị ấy giúp phát hiện một khoảng không thu nhỏ hoặc đáp án thật bị loại. Không in log cho mọi query lớn trong bản nộp vì lượng xuất có thể lấn át thời gian thuật toán.

### 15.4. So mệnh đề theo toàn bộ trục nhỏ

Với từng query nhỏ, ghi check(i,0), check(i,1), ..., check(i,m). Xác nhận có đúng dạng false rồi true theo giả thiết bài.

Nếu dữ liệu đã bảo đảm chỉ thêm cạnh hoặc cộng không âm nhưng chuỗi check xuất hiện true rồi false, có thể bộ kiểm tra bị sai, bị tràn hoặc có trạng thái của vòng trước còn sót.

Nếu miền đầu vào thật sự cho xóa cạnh hoặc cộng âm, một chuỗi không đơn điệu có thể là hành vi đúng của bài và cho thấy lựa chọn binary search chưa phù hợp. Hai tình huống cần được phân biệt trước khi sửa mã.

## 16. Các ca biên cần có

Các kết quả sau là đối chiếu từ định nghĩa, không phải báo cáo chạy mã.

### 16.1. Thời điểm liên thông

| Đồ thị theo thời gian | Truy vấn | Đáp án | Điều được kiểm tra |
|---|---|---:|---|
| n bằng 1, m bằng 0 | 1 với 1 | 0 | Cơ sở và không có cạnh |
| n bằng 2, m bằng 0 | 1 với 2 | -1 | Sentinel khi lịch rỗng |
| Một cạnh 1--2 ở t bằng 1 | 1 với 2 | 1 | Một thời điểm thật |
| Cạnh 1--2, rồi 2--3 | 1 với 3 | 2 | Đáp án ở m |
| Chỉ các cạnh giữa 1,2,3; đỉnh 4 cô lập | 1 với 4 | -1 | Không bao giờ đúng |
| Cạnh 1--2, lặp 1--2, rồi 2--3 | 1 với 3 | 3 | Cạnh lặp vẫn chiếm một thời điểm |
| Cạnh khuyên 1--1, rồi 1--2 | 1 với 2 | 2 | Unite không thành công không bỏ thời gian |
| Bất kỳ lịch cạnh | u với chính u | 0 | Bucket 0 không được quên |

Cho các query có đáp án 0,1,m và -1 trong cùng một bộ để chúng tạo các midpoint khác nhau ở những vòng sau. Một bộ chỉ có các cặp cùng đáp án không kiểm tra đầy đủ việc gom nhiều bucket.

Cùng một cặp hỏi nhiều lần phải trả cùng kết quả; nó vẫn là nhiều truy vấn có id khác nhau và không được cập nhật nhầm chung một khoảng nếu mã lưu trạng thái theo chỉ số.

### 16.2. Ngưỡng tích lũy

| Trạng thái hoặc sự kiện | Ngưỡng | Đáp án | Điều được kiểm tra |
|---|---:|---:|---|
| Không có sự kiện | 0 | 0 | Điều kiện đủ ngay ở trạng thái đầu |
| Không có sự kiện | Dương | -1 | Không có thời điểm thật thỏa |
| Nhóm không có vị trí | 0 | 0 | Danh sách rỗng không làm mất cơ sở |
| Nhóm không có vị trí | 1 | -1 | Tổng luôn 0 |
| Một vị trí, cộng 2 rồi cộng 3 | 2 | 1 | Đúng bằng ngưỡng phải nhận |
| Cùng lịch cộng | 5 | 2 | Đáp án cuối lịch |
| Cùng lịch cộng | 6 | -1 | Thiếu một đơn vị vẫn không đạt |
| Nhiều sự kiện có d bằng 0 | Dương, chưa đạt trước đó | Không được nhận nhờ sự kiện 0 | No-op vẫn là thời điểm có trong lịch |

Với vòng p bằng 5, thử sự kiện l bằng 4, r bằng 2. Các vị trí được cộng là 4,5,1,2; vị trí 3 không nhận. Với l bằng r bằng 3, chỉ vị trí 3 nhận theo quy định của chương trình.

Thử thêm một nhóm sở hữu nhiều vị trí và ngưỡng lớn để đi hết danh sách, cùng nhóm đạt rất sớm để kiểm tra dừng trước phép cộng. Trong phép thử lớn về kiểu số, tổng thật có thể vượt long long nhưng giá trị từng điểm vẫn vừa; check phải tránh tạo tổng vượt kiểu ngay từ đầu.

### 16.3. Các quan hệ giúp tạo thêm bộ thử

Với kết nối chỉ thêm:

- Đổi hai đầu mỗi cạnh không đổi mọi đáp án.
- Đổi tên đỉnh bằng một song ánh, áp dụng cho cạnh và query, giữ các thời điểm tương ứng.
- Thêm cạnh vào cuối lịch không thể làm một cặp có đáp án thật cũ bị muộn hơn; nó có thể làm một cặp trước đây -1 có đáp án mới.
- Hoán vị các query chỉ hoán vị đầu ra theo id, không đổi giá trị gắn với từng cặp.
- Hoán vị các cạnh có thể đổi thời điểm đáp án dù phân hoạch cuối không đổi.

Với nhóm tích lũy không âm:

- Tăng need của một nhóm không làm thời điểm đạt sớm hơn; có thể chuyển từ đáp án thật thành không tồn tại.
- Tăng một lượng cộng không làm thời điểm đạt muộn hơn theo thứ tự có sentinel là muộn hơn mọi thời điểm thật.
- Nhân toàn bộ lượng cộng và need với cùng số nguyên dương giữ đáp án, nếu kiểu số vẫn đủ chứa dữ liệu và các phép tính.
- Đổi số -1 đầu ra thành sentinel nội bộ trước khi so các quan hệ thời điểm; -1 về số học nhỏ hơn 0 nhưng ngữ nghĩa là không đạt, không phải đạt sớm nhất.

Các quan hệ này hỗ trợ tìm lỗi, không thay chứng minh hoặc bộ đối chiếu trực tiếp. Chúng cũng không cho phép tráo thứ tự các sự kiện tùy ý: việc đạt sớm hay muộn phụ thuộc chính thứ tự ấy.

## 17. Những lỗi phổ biến và cách đọc phản hồi chấm

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng sửa |
|---|---|---|
| Query đúng ngay từ đầu bị trả 1 | Không có bucket 0 hoặc khởi tạo low loại 0 | Giữ thời điểm 0 hoặc xử lý riêng bằng một hợp đồng rõ |
| Query không đạt bị trả m | Dùng m như một cận đúng dù check ở m sai | Có mã m+1 hoặc kiểm tra tồn tại riêng |
| Truy cập cạnh m+1 | Tạo bucket hoặc quét sentinel như thời điểm thật | Chỉ đánh giá midpoint 0..m |
| Vòng nhị phân không dừng | False đặt low=mid trong mẫu đoạn ứng viên đóng | Giữ đúng cập nhật low=mid+1 hoặc đổi cả bất biến |
| Vòng sau trả quá nhiều true | Cấu trúc còn dữ liệu của cuối vòng trước | Làm mới DSU/Fenwick và con trỏ cùng lúc |
| Một query bị cập nhật hai lần trong vòng | Bucket cũ chưa clear hoặc id bị đưa vào nhiều nơi | Gom đúng một midpoint cho mỗi query chưa xong |
| Query mới dùng một thời điểm đã đi qua | Thêm lại vào bucket sớm hơn ngay trong lượt quét | Tính midpoint mới ở vòng tiếp theo |
| Tích lũy có vẻ tăng quá nhanh | Cộng lại giá trị điểm đã tích lũy vào tổng check cũ | Khởi tạo accumulated mỗi lần check |
| Chỉ sai khi ngưỡng vừa bằng tổng | Dùng > thay >= trong mệnh đề ít nhất | Đối chiếu đúng quan hệ của đề |
| Chỉ sai khi có cộng âm | Mệnh đề không đơn điệu | Thiết kế thuật toán khác hoặc chứng minh một cấu trúc bổ sung |
| Phần DSU/Fenwick đúng nhưng tìm sai | Cận và thời điểm không đúng nghĩa | Ghi check toàn trục nhỏ, so với đáp án quét trực tiếp |
| Thời gian gần q*m*log m | Vẫn dựng lại cho mỗi query bên trong bucket | Một cấu trúc chung cho cả lượt quét của vòng |
| Bộ nhớ lớn hơn dự kiến | Giữ một cấu trúc cho mỗi query hoặc mỗi thời điểm | Chỉ giữ một trạng thái đang quét nếu dùng mẫu theo vòng |

### 17.1. Wrong Answer

Bắt đầu từ một query sai, ghi chuỗi check thật bằng cách quét trực tiếp theo thời gian nhỏ. Nếu check không đơn điệu trong miền đề cho phép, cần xem lại tính hợp lệ của thuật toán trước khi sửa các dấu biên.

Nếu check đơn điệu nhưng chương trình đánh giá sai tại mid, kiểm tra cấu trúc dùng chung có đúng t cập nhật đầu không. Với DSU, xem cạnh t được thêm trước hay sau bucket[t]. Với Fenwick, xác nhận đoạn vòng tách đúng và không áp dụng sự kiện hai lần.

Nếu mọi check tại mid đều đúng nhưng đáp án vẫn sai, xem log các khoảng [low,high], trường hợp 0, sentinel và điều kiện dừng. Không gọi mã m+1 là một thời điểm thật để tìm cách tính check của nó bằng dữ liệu không tồn tại.

### 17.2. Time Limit Exceeded

Tách số vòng, số cập nhật mỗi vòng và tổng chi phí kiểm tra riêng. Tránh phát lại cả lịch cho từng query; cũng tránh kiểm tra mọi query tại mọi t trong mỗi lượt quét.

Quét t có thể đi qua nhiều thời điểm không có query, nhưng mỗi cập nhật chỉ áp dụng một lần. Bucket chỉ chứa những query có midpoint đúng tại t, nên tổng số query kiểm tra mỗi vòng không vượt q, không phải m*q.

Với bài nhóm vị trí, tính tổng độ dài danh sách chứ không mặc định mỗi check hằng số. Với nhiều nhóm chồng lấn, phần kiểm tra có thể là lý do chậm dù Fenwick áp dụng sự kiện rất nhanh.

Nếu m quá lớn nhưng ít thời điểm cần hỏi, có thể gom cặp midpoint và sắp thay bucket dày; phải cộng chi phí sắp và vẫn áp dụng đủ cập nhật để tới midpoint. Nếu có một cấu trúc chuyên biệt trả đáp án tốt hơn theo ràng buộc, cân nhắc đổi phương án thay vì chỉ giảm số vector nhỏ.

### 17.3. Memory Limit Exceeded và Runtime Error

Kiểm tra đang giữ một DSU hay q bản, một Fenwick hay một bảng trạng thái cho mọi t. Hai chương trình chỉ cần lịch cập nhật, query, bucket và một cấu trúc dùng chung mỗi vòng.

Bucket vector có phần quản lý riêng ở mỗi thời điểm, còn danh sách của các nhóm có thể tạo nhiều vector rỗng. Ước lượng byte thật theo hiện thực khi gần giới hạn; không chỉ cộng số id được chứa trong bucket.

Với runtime, kiểm tra midpoint thuộc 0..m, các id query hợp lệ, đỉnh hoặc vị trí được chuyển chỉ số đúng một lần và mã -1 không bị dùng làm chỉ số. Với Fenwick, rangeAdd không được gọi ở left bằng 0 trong cách đánh số 1 của lớp.

Với số học, phép chặn sau một phép cộng đã tràn không sửa được lỗi. Giữ bất biến ngưỡng còn thiếu và so trước phép cộng nếu chọn cách tránh tổng đầy đủ như chương trình nhóm.

## 18. Bài tập tự kiểm tra

### Câu 1

Parallel binary search có bắt buộc chạy nhiều luồng không? Phần nào của nhiều tìm kiếm được chia sẻ, và phần nào có thể vẫn cần q log m lần?

### Câu 2

Với thời điểm thật 0..m và mã m+1, mẫu đoạn ứng viên đóng khởi tạo low, high thế nào? Khi check ở mid sai cần cập nhật gì? Vì sao mid không bao giờ bằng m+1 nếu query chưa xong?

### Câu 3

Có ba đỉnh, hai cạnh thêm lần lượt 1--2, 2--3. Tìm thời điểm đầu liên thông cho các query 1 với 3, 1 với 1. Nếu thêm đỉnh 4 cô lập, query 1 với 4 nhận mã nội bộ và đầu ra nào?

### Câu 4

Vòng đầu của một lượt DSU kết thúc sau khi thêm mọi cạnh. Vòng sau có bucket ở thời điểm 0 và 1. Có được giữ nguyên DSU rồi chỉ đưa con trỏ thời gian về 0 không? Vì sao?

### Câu 5

Một nhóm có các đóng góp điểm không âm, tổng thật có thể vượt long long, need nằm trong `0..10^18`. Vì sao kiểm tra `value >= need-accumulated` trước phép cộng giúp tránh tràn? Bất biến nào của accumulated cần giữ?

### Câu 6

Các sự kiện lần lượt cộng +10, -10, +10 vào một điểm, need bằng 5. Hãy ghi mệnh đề check theo thời điểm 0..3 và giải thích vì sao tìm nhị phân có thể bỏ đáp án đầu tiên.

### Câu 7

Có p vị trí, mỗi vị trí thuộc đúng một nhóm. Trong mỗi vòng mỗi nhóm kiểm tra nhiều nhất một lần bằng cách duyệt vị trí nó sở hữu. Vì sao tổng số lần đọc vị trí có cận p? Điều gì đổi nếu mọi nhóm cùng chứa toàn bộ p vị trí?

### Câu 8

Một query nhận kết quả true ở t, rồi lập tức được đưa vào bucket của midpoint mới nhỏ hơn t trong cùng lượt quét tăng. Vấn đề gì xuất hiện? Mẫu theo vòng trong bài xử lý midpoint mới khi nào?

### Câu 9

Nếu trục đáp án là ngưỡng trọng số cạnh, có nhiều cạnh cùng trọng số W, check tại W phải nhìn thấy những cạnh nào? Vì sao thời điểm “đã thêm vài cạnh trọng số W” chưa tự là một ngưỡng khác?

## 19. Đáp án tự đối chiếu

### Câu 1

Không cần nhiều luồng. Các query cùng chọn midpoint theo vòng và dùng chung quá trình dựng trạng thái qua các cập nhật. Tổng số check riêng có thể vẫn O(q log(m+2)); phần tiết kiệm chủ yếu là không dựng lại cấu trúc và phát lại lịch riêng cho từng check của từng query.

### Câu 2

Khởi tạo low bằng 0, high bằng m+1. False loại mọi thời điểm không lớn hơn mid nên đặt low bằng mid+1; true đặt high bằng mid. Khi low nhỏ hơn high, midpoint lấy phần nguyên nhỏ hơn high, còn high không vượt m+1, nên mid không vượt m. Mã m+1 không được kiểm tra như một sự kiện thật.

### Câu 3

1 với 3 có đáp án 2. 1 với 1 có đáp án 0. Với m bằng 2, cặp 1 với 4 không bao giờ liên thông, nên kết thúc tại mã nội bộ 3 và in -1.

### Câu 4

Không. DSU vẫn giữ các kết nối từ các cạnh muộn; đổi con trỏ không tách chúng. Cần làm mới cấu trúc cùng con trỏ ở đầu vòng, hoặc dùng một thiết kế khôi phục trạng thái khác được chứng minh đúng. Mẫu trong bài chọn tạo DSU mới mỗi vòng.

### Câu 5

Khi chưa đủ, giữ `0 <= accumulated < need`. Khi value đủ phần còn thiếu, trả true mà không cộng. Nếu value nhỏ hơn `need-accumulated`, phép cộng tạo tổng mới vẫn nhỏ hơn need, nên nằm trong cận của need. Các value không âm giúp dừng sớm không bị một phần sau kéo tổng xuống.

### Câu 6

Các giá trị là 0,10,0,10, nên check là false,true,false,true. Thời điểm đầu đúng là 1. Với miền ứng viên [0,4], mid đầu bằng 2 cho false; mẫu đơn điệu đặt low bằng 3 và bỏ luôn đáp án 1. Fenwick tính đúng giá trị tại 2 vẫn không cứu được việc mệnh đề không đơn điệu.

### Câu 7

Các danh sách nhóm tạo một phân hoạch của p vị trí. Mỗi vị trí chỉ có thể được đọc trong check của nhóm sở hữu nó, và nhóm ấy được kiểm tra một lần trong vòng, nên tổng không vượt p. Nếu g nhóm đều chứa mọi vị trí, tổng độ dài danh sách là g*p, nên phần kiểm tra có thể cần O(g*p) lần đọc trong một vòng.

### Câu 8

Một cấu trúc chỉ quét tăng đã đi qua trạng thái trước t và không tự quay lại; bucket mới nhỏ hơn t sẽ không được xử lý đúng trong lượt ấy. Hai chương trình gom midpoint cố định đầu vòng, mỗi query check tối đa một lần; midpoint mới được tính ở đầu vòng sau với cấu trúc đã làm mới.

### Câu 9

Check tại W phải dùng mọi cạnh có trọng số không vượt W. Nhiều cạnh bằng W thuộc cùng một mức ngưỡng; trạng thái sau một phần của nhóm chưa phải đồ thị được định nghĩa ở W. Nếu tìm trên chỉ số những trọng số phân biệt, mỗi lần kiểm tra phải hoàn tất nhóm trọng số tương ứng trước khi hỏi query.