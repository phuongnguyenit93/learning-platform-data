# Kết hợp DSU với xử lý truy vấn theo thời gian

Một DSU thông thường xử lý tốt các thành phần liên thông khi cạnh chỉ được thêm. Trong một chuỗi thao tác có cả thêm, xóa và truy vấn, xóa một cạnh có thể tách thành phần, trong khi DSU không có phép tách tương ứng.

Nếu được biết trước toàn bộ thao tác, có thể đổi cách tổ chức việc tính. Thay vì bắt DSU đi theo lịch sử đồ thị và xóa cạnh tùy ý, ta biểu diễn những khoảng thời gian mỗi cạnh hoạt động, phân phối chúng vào một cây đoạn theo thời gian, rồi duyệt cây bằng DSU có khả năng hoàn tác. Mỗi nhánh chỉ gộp, và khi rời nhánh ta trở về đúng trạng thái trước khi đi vào.

Bài này xây dựng lời giải kết nối động offline từ quy ước thời gian, cài đặt rollback và chứng minh trạng thái tại mỗi truy vấn. Chương trình C++17 hỗ trợ cạnh song song, nhiều vòng kích hoạt của một mã cạnh và thao tác không làm thay đổi trạng thái. Các kết quả ví dụ là giá trị đối chiếu từ quy định thao tác, không phải báo cáo đã chạy mã hoặc được hệ thống chấm chấp nhận.

## 1. Chọn cách xử lý theo kiểu biến đổi đồ thị

| Chuỗi thay đổi | Cách dùng DSU thường gặp | Điều cần kiểm tra |
|---|---|---|
| Chỉ thêm cạnh | Duyệt thời gian thuận, unite khi thêm | Trả lời sau đúng những cạnh đã xuất hiện |
| Chỉ xóa từ đồ thị ban đầu | Dựng đồ thị cuối rồi duyệt ngược | Xóa có hiệu lực trở thành thêm lại |
| Cạnh được phép theo ngưỡng tăng | Sắp truy vấn theo ngưỡng | Quy tắc nhỏ hơn hay không vượt ngưỡng |
| Cả thêm và xóa xen kẽ | Khoảng hoạt động, cây thời gian và rollback | Mỗi truy vấn nhận đúng tập cạnh tại thời điểm ấy |
| Bắt buộc trả lời online, chưa biết tương lai | Cần thuật toán hoặc cấu trúc phù hợp hơn | Không tự áp dụng offline khi không được đọc trước |

Đảo thời gian không tự giải trường hợp thêm và xóa xen kẽ. Một lần xóa trở thành thêm, nhưng một lần thêm lại trở thành xóa. Chuỗi ngược vẫn có thao tác tách mà DSU thông thường không hỗ trợ.

Tương tự, không đưa mọi ADD lên trước mọi ASK để tiện dùng DSU. Một truy vấn có thể nhìn thấy cạnh chưa tồn tại ở thời điểm gốc, dẫn đến đáp án quá sớm.

### 1.1. Offline không có nghĩa câu trả lời được dùng sai thời điểm

Offline cho phép biết trước lịch sử để chuẩn bị và tính theo một thứ tự khác. Mỗi kết quả vẫn phải bằng kết quả của đồ thị tại thời điểm truy vấn yêu cầu.

Cần giữ chỉ số truy vấn hoặc lưu đáp án theo thời điểm gốc. Sau khi tính xong, xuất đúng thứ tự ban đầu. Nếu dữ liệu tương tác hoặc thao tác sau phụ thuộc vào câu trả lời chưa biết trước, quyền tổ chức offline có thể không tồn tại.

## 2. Chốt quy ước thời gian trước khi tạo khoảng

Đánh số q thao tác từ 0 đến q - 1. Trong bài này:

```text
Lá thời gian t biểu diễn đồ thị ngay sau thao tác t.
```

ASK và COUNT không thay đổi đồ thị, nên trạng thái ngay trước và sau chính truy vấn ấy bằng nhau.

Nếu một cạnh được thêm có hiệu lực ở thao tác l và xóa có hiệu lực ở thao tác r, nó hoạt động tại các lá:

```text
l, l + 1, ..., r - 1.
```

Ta biểu diễn bằng khoảng nửa mở:

```text
[l, r).
```

Cạnh được tính ở lá ADD, nhưng không còn được tính ở lá DEL. Nếu không bị xóa đến cuối chuỗi, khoảng là `[l, q)`.

### 2.1. Đừng trộn với quy ước “trước thao tác”

Một lời giải khác có thể dùng G_t là đồ thị trước thao tác t hoặc sau t thao tác đầu. Quy ước ấy cũng hợp lệ, nhưng điểm bắt đầu và kết thúc khoảng cần đổi tương ứng.

Không lấy thời gian ADD theo một quy ước rồi lấy thời gian DEL theo quy ước khác. Một lỗi lệch một đơn vị có thể chỉ xuất hiện khi truy vấn nằm ngay sau thay đổi, nên cần giải thích khoảng bằng danh sách những lá nó phải phủ.

### 2.2. Đồ thị ban đầu có cạnh

Nếu cạnh đã hoạt động trước thao tác đầu và vẫn còn sau thao tác 0, có thể xem khoảng của nó bắt đầu từ 0 theo quy ước lá sau thao tác. Nếu bị xóa ngay ở thao tác 0, khoảng `[0, 0)` rỗng và không phủ lá nào.

Chương trình hoàn chỉnh phía sau chọn quy định đơn giản: mọi cạnh trong danh mục ban đầu đều **chưa hoạt động**. Mã cạnh chỉ xác định hai đầu; ADD mới kích hoạt. Khi đổi sang một đề có đồ thị ban đầu, phải khởi tạo các thời điểm mở theo dữ liệu thật.

## 3. Danh tính cạnh và các vòng hoạt động

Mỗi cạnh có một id cố định và một cặp đầu mút cố định. Hai id có thể cùng nối u với v; chúng là hai cạnh song song riêng.

Ví dụ:

```text
Cạnh id 1: 1--2
Cạnh id 2: 1--2
```

Xóa id 1 không xóa id 2. DSU không cần giữ bội số khi chỉ gộp để hỏi liên thông, nhưng việc tạo khoảng phải giữ đủ trạng thái của từng id để biết kết nối còn tồn tại hay không.

### 3.1. Một id có nhiều khoảng rời nhau

Một chuỗi hợp lệ có thể là:

```text
ADD e ở t = 2
DEL e ở t = 5
ADD e ở t = 8
Không xóa thêm.
```

Các khoảng là `[2, 5)` và `[8, q)`. Không gộp thành `[2, q)`, vì cạnh vắng mặt ở các lá 5, 6, 7.

### 3.2. Định nghĩa thao tác không đổi trạng thái

Chương trình dùng quy tắc:

- ADD một id đang hoạt động: không làm gì.
- DEL một id đang không hoạt động: không làm gì.

Vì vậy ADD lặp không mở một vòng mới và không tăng số bản sao của cùng id. DEL lặp không đóng một khoảng mới hoặc tạo một khoản xóa cho tương lai.

Ví dụ ADD e ở thời điểm 1, ADD e ở thời điểm 3 rồi DEL e ở thời điểm 5 tạo **một** khoảng `[1, 5)`. Nếu đặt lại thời điểm mở thành 3 ở lần ADD lặp, các truy vấn ở lá 1, 2 sẽ mất cạnh một cách sai lầm.

Một đề khác có thể dùng ADD để tăng số cạnh trùng theo cặp đầu mút. Khi ấy cần bộ đếm và chỉ mở khi số bản sao chuyển 0 lên 1, chỉ đóng khi nó chuyển 1 xuống 0, nếu chỉ xét liên thông. Không trộn quy định đó với mô hình một trạng thái bool cho mỗi id trong bài này.

### 3.3. Tạo khoảng bằng bảng thời điểm mở

Dùng:

```text
opened[id] = thời điểm ADD có hiệu lực gần nhất chưa được đóng.
opened[id] = -1 nếu id hiện không hoạt động.
```

Quét thao tác theo thời gian thuận:

```text
ADD id:
    Nếu opened[id] == -1, đặt bằng thời điểm hiện tại.

DEL id:
    Nếu opened[id] != -1:
        ghi khoảng [opened[id], thời điểm hiện tại)
        đặt opened[id] = -1.
```

Sau khi đọc hết q thao tác, đóng mỗi khoảng còn mở tại q. Những khoảng rỗng không cần lưu. Bước này chỉ xác định lịch tồn tại, chưa trả lời các truy vấn bằng một DSU chạy thuận.

## 4. Cây đoạn theo thời gian giữ những gì?

Xây một cây đoạn trên miền lá `[0, q)`. Mỗi nút v ứng với một khoảng thời gian `[L, R)`.

Phân rã khoảng hoạt động `[l, r)` của một cạnh thành các khoảng nút chuẩn của cây đoạn. Đặt cạnh vào danh sách của mỗi nút thuộc phân rã ấy.

Ý nghĩa của một cạnh được lưu tại nút `[L, R)` là:

```text
Cạnh ấy hoạt động ở mọi lá trong [L, R).
```

Nó có thể hoạt động ngoài khoảng nút đó thông qua những nút khác của cùng phân rã. Không cần lưu cạnh tại mọi lá riêng, vì một nút có thể đại diện nhiều thời điểm liên tiếp.

### 4.1. Ví dụ miền tám lá

Trên `[0, 8)`, khoảng `[1, 7)` có thể phân rã thành:

```text
[1,2), [2,4), [4,6), [6,7).
```

Cạnh được lưu bốn lần. Với lá 3, đường từ gốc xuống lá đi qua đúng nút `[2,4)` trong bốn nút ấy. Với lá 6, nó đi qua đúng nút `[6,7)`.

Lá 0 hoặc 7 không nằm trong khoảng, nên không gặp bản ghi của cạnh này trên đường xuống. Mỗi lá thuộc khoảng gặp đúng một bản của **lần hoạt động ấy**, vì các nút chuẩn tạo một phân hoạch không giao nhau của `[1,7)`.

### 4.2. Chi phí lưu khoảng

Một khoảng thời gian liên tiếp được phân rã thành O(log(q + 1)) nút. Nếu có K khoảng hoạt động không rỗng, tổng số bản ghi cạnh trên cây có cận:

```text
O(K * log(q + 1)).
```

Không phải O(K), vì một cạnh có thể được lưu ở nhiều nút. Cũng không phải O(Kq), vì ta không trải mỗi khoảng xuống từng lá.

Cây có O(q) nút khi q dương. Trường hợp q bằng 0 không có lá truy vấn và không cần xây hoặc duyệt cây.

## 5. Duyệt cây: thêm khi vào, hoàn tác khi ra

Duyệt sâu cây thời gian:

```text
visit(node):
    checkpoint = snapshot của DSU
    unite mọi cạnh trong danh sách node

    Nếu node là lá t:
        trả lời truy vấn ở t, nếu có
    Nếu không:
        visit(con trái)
        visit(con phải)

    rollback về checkpoint
```

Trước khi vào một nút, DSU chỉ chứa ảnh hưởng của các cạnh trên những nút tổ tiên. Sau khi thêm danh sách hiện tại, nó còn chứa các cạnh hoạt động trong toàn khoảng nút đang xét.

Sau khi xử lý xong một con, lời gọi của con tự rollback về trạng thái trước khi vào nó. Do đó con thứ hai không nhận những cạnh chỉ thuộc nhánh thứ nhất. Sau khi xử lý xong cả nút, rollback trả lại đúng trạng thái của cha.

### 5.1. Trạng thái ở một lá

Với mỗi cạnh hoạt động ở thời điểm t, phân rã khoảng của nó có đúng một nút trên đường gốc tới lá t. Cạnh không hoạt động không có nút nào như vậy.

Vì vậy tập các cạnh được thêm dọc đường xuống lá chính là tập cạnh hoạt động ở t. Thứ tự unite có thể khác thứ tự ADD trong đầu vào, nhưng thành phần liên thông của một tập cạnh vô hướng cố định không phụ thuộc thứ tự gộp.

### 5.2. Không dùng chung trạng thái hai nhánh

Giả sử cạnh 1--2 chỉ hoạt động ở nửa trái thời gian. Nếu rời nửa trái mà không hoàn tác, các truy vấn ở nửa phải vẫn nhìn thấy kết nối ấy.

Một lần xóa trong thời gian gốc không được hiện thực bằng việc tìm cạnh và tách nó khỏi DSU. Thay vào đó, rollback loại **toàn bộ những thay đổi của nhánh vừa xét** theo thứ tự ngược. Nhờ cách tổ chức cây, khi vào nhánh mới ta xây đúng tập gộp cần cho nhánh ấy.
## 6. DSU rollback lưu và khôi phục những thay đổi nào?

Dùng biểu diễn quen thuộc:

```text
parent[x] = cha của x; gốc có parent[x] = x.
componentSize[root] = số đỉnh của thành phần tại gốc.
components = số thành phần hiện tại.
```

Find chỉ đi theo cha tới gốc, **không nén đường đi**. Khi gộp hai gốc khác nhau, treo cây nhỏ vào cây lớn.

Giả sử a là gốc được giữ lại, b là gốc được treo vào a. Các trường thay đổi là:

```text
parent[b]: từ b thành a.
componentSize[a]: từ kích thước cũ thành tổng hai kích thước.
components: giảm một.
```

Trước khi đổi, ghi vào ngăn xếp lịch sử:

```text
(a, b, kích thước cũ của a).
```

Khi hoàn tác bản ghi ấy, khôi phục:

```text
parent[b] = b.
componentSize[a] = kích thước cũ.
components tăng một.
```

Kích thước lưu tại b không bị thay đổi khi b được treo; chỉ thông tin ở gốc đang có ý nghĩa hiện hành. Nhờ hoàn tác đúng thứ tự, kích thước cũ ở b lại có nghĩa khi nó trở thành gốc.

### 6.1. Vì sao hoàn tác theo thứ tự ngược là đủ?

Sau khi gộp b vào a, một lần gộp khác có thể treo cả cây a vào c. Khi trở về thời điểm trước lần gộp đầu, phải hoàn tác lần gộp vào c trước, rồi mới tách b khỏi a.

Ngăn xếp lịch sử tự tạo đúng thứ tự vào sau ra trước. Đến lúc khôi phục một bản ghi, mọi thay đổi xảy ra sau nó đã được hoàn tác; a và b ở đúng tình trạng mà bản ghi yêu cầu.

Rollback không tách một cạnh đồ thị tùy ý. Nó trả lại đúng một tiền tố lịch sử các thay đổi kỹ thuật đã ghi, nên có thể khôi phục bằng những phép gán đơn giản.

### 6.2. Snapshot là độ dài lịch sử

Trước khi vào một nút cây thời gian:

```cpp
int checkpoint = dsu.snapshot();
```

Snapshot chỉ trả số bản ghi hiện có, không sao chép toàn bộ parent. Sau khi xử lý nút:

```cpp
dsu.rollback(checkpoint);
```

Rollback lấy các bản ghi khỏi cuối cho tới khi độ dài trở lại checkpoint.

Thời gian tạo checkpoint là O(1), bộ nhớ một checkpoint chỉ là một số nguyên. Khôi phục t thay đổi tốn O(t), không phải O(n) như sao chép lại toàn mảng.

### 6.3. Một unite thất bại không cần bản ghi trong cách này

Nếu hai đầu đã cùng gốc, parent, size và components đều không đổi. Ta có thể trả false mà không thêm lịch sử.

Điều này đúng vì rollback dựa vào **độ dài lịch sử thay đổi thành công**, không dựa vào số lần đã gọi unite. Khi rời nút, chỉ những thay đổi thật kể từ checkpoint bị hoàn tác.

Một thiết kế khác có thể cung cấp thao tác “hoàn tác đúng một lần unite” và cần một bản ghi đánh dấu cho lần không đổi. Không trộn hai hợp đồng: nếu chỉ lưu thành công nhưng lại gọi pop lịch sử một lần cho mọi cạnh, sẽ hoàn tác nhầm những gộp của tổ tiên.

### 6.4. Vì sao không nén đường đi như DSU thường?

Nén đường đi có thể sửa nhiều parent ngay trong find, kể cả khi một truy vấn chỉ hỏi same hoặc size. Nếu lịch sử chỉ lưu ba thay đổi của unite, các phép sửa ấy không được khôi phục.

Ví dụ sau một số lần gộp:

```text
x -> b -> a.
```

Find có nén đặt `parent[x] = a`. Sau đó rollback phép gộp b vào a chỉ đặt `parent[b] = b`. Nếu không khôi phục parent[x], x vẫn trỏ sang a dù nó phải trở về thành phần b.

Có thể thiết kế một cơ chế ghi lại mọi phép nén, nhưng chi phí và chứng minh sẽ khác. Cài đặt cơ bản trong bài bỏ nén để mỗi lần gộp thành công chỉ sửa số trường hằng số.

### 6.5. Cận find không còn là alpha(n)

Chỉ gộp theo kích thước vẫn giữ chiều cao cây O(log n). Mỗi lần một đỉnh tăng độ sâu do cây chứa nó bị treo, kích thước nhóm của nó ít nhất tăng gấp đôi.

Trong một trạng thái hiện hành, các phép gộp đã tồn tại tạo một rừng thỏa cận ấy. Rollback khôi phục một trạng thái cũ cũng thỏa cận, không tạo một kiểu nối mới vi phạm cân bằng.

Vì không nén, find và unite có cận O(log(n + 1)) cho một thao tác. Hoàn tác một lần gộp thành công là O(1). Không dùng cận alpha(n) của DSU có nén đường đi để báo thời gian cho bản rollback này.

## 7. C++17: kết nối động offline với mã cạnh cố định

### 7.1. Đầu vào và ý nghĩa thao tác

Đầu vào gồm:

```text
n m q
m dòng u v: danh mục cạnh có id từ 1 đến m
q thao tác: ADD id, DEL id, ASK u v hoặc COUNT
```

Mọi cạnh trong danh mục ban đầu **chưa hoạt động**. Đỉnh luôn tồn tại, kể cả khi cô lập. Quy định thao tác:

- ADD id: bật cạnh nếu đang tắt; nếu đang bật thì không làm gì.
- DEL id: tắt cạnh nếu đang bật; nếu đang tắt thì không làm gì.
- ASK u v: in YES nếu hai đỉnh liên thông trong đồ thị hiện tại, ngược lại NO.
- COUNT: in số thành phần liên thông hiện tại.

Mỗi id luôn mang cùng hai đầu mút, nhưng có thể trải qua nhiều lần bật và tắt. Các id khác nhau có thể cùng đầu mút. Cạnh khuyên được phép.

Giới hạn minh họa:

```text
1 <= n <= 200000
0 <= m, q <= 200000
Mọi đỉnh trong 1..n; mọi id cạnh trong 1..m.
Nếu m = 0, không có ADD hoặc DEL.
```

Không có trọng số; bài chỉ hỏi liên thông và số thành phần. Toàn bộ thao tác được cung cấp trước, không phải giao thức tương tác.

### 7.2. Chương trình đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>
using namespace std;

struct Edge {
    int u, v;
};

struct Operation {
    // A: ASK, C: COUNT, U: cap nhat ADD/DEL.
    char type = 'U';
    int u = -1, v = -1;
};

class RollbackDSU {
    struct Change {
        int root;
        int child;
        int oldRootSize;
    };

    vector<int> parent;
    vector<int> componentSize;
    vector<Change> history;
    int components;

public:
    explicit RollbackDSU(int n)
        : parent(n), componentSize(n, 1), components(n) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int x) const {
        while (parent[x] != x) x = parent[x];
        return x;
    }

    bool unite(int x, int y) {
        int a = find(x);
        int b = find(y);
        if (a == b) return false;

        if (componentSize[a] < componentSize[b]) swap(a, b);
        history.push_back({a, b, componentSize[a]});
        parent[b] = a;
        componentSize[a] += componentSize[b];
        --components;
        return true;
    }

    int snapshot() const {
        return int(history.size());
    }

    void rollback(int checkpoint) {
        while (int(history.size()) > checkpoint) {
            Change change = history.back();
            history.pop_back();
            parent[change.child] = change.child;
            componentSize[change.root] = change.oldRootSize;
            ++components;
        }
    }

    bool same(int x, int y) const {
        return find(x) == find(y);
    }

    int count() const {
        return components;
    }
};

class TimeTree {
    int length;
    vector<vector<int>> bucket;

    void addRange(int node, int left, int right,
                  int queryLeft, int queryRight, int edgeId) {
        if (queryRight <= left || right <= queryLeft) return;
        if (queryLeft <= left && right <= queryRight) {
            bucket[node].push_back(edgeId);
            return;
        }
        int middle = left + (right - left) / 2;
        addRange(node * 2, left, middle,
                 queryLeft, queryRight, edgeId);
        addRange(node * 2 + 1, middle, right,
                 queryLeft, queryRight, edgeId);
    }

    void visit(int node, int left, int right,
               const vector<Edge> &edges,
               const vector<Operation> &operations,
               RollbackDSU &dsu, vector<string> &answer) const {
        int checkpoint = dsu.snapshot();
        for (int id : bucket[node]) {
            dsu.unite(edges[id].u, edges[id].v);
        }

        if (right - left == 1) {
            const Operation &op = operations[left];
            if (op.type == 'A') {
                answer[left] = dsu.same(op.u, op.v) ? "YES" : "NO";
            } else if (op.type == 'C') {
                answer[left] = to_string(dsu.count());
            }
        } else {
            int middle = left + (right - left) / 2;
            visit(node * 2, left, middle,
                  edges, operations, dsu, answer);
            visit(node * 2 + 1, middle, right,
                  edges, operations, dsu, answer);
        }

        dsu.rollback(checkpoint);
    }

public:
    explicit TimeTree(int q)
        : length(q), bucket(q > 0 ? 4 * q : 1) {}

    void addInterval(int left, int right, int edgeId) {
        if (left >= right) return;
        addRange(1, 0, length, left, right, edgeId);
    }

    void solve(const vector<Edge> &edges,
               const vector<Operation> &operations,
               RollbackDSU &dsu, vector<string> &answer) const {
        if (length == 0) return;
        visit(1, 0, length, edges, operations, dsu, answer);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;
    vector<Edge> edges(m);
    for (Edge &edge : edges) {
        cin >> edge.u >> edge.v;
        --edge.u;
        --edge.v;
    }

    TimeTree timeTree(q);
    vector<Operation> operations(q);
    vector<int> opened(m, -1);

    for (int t = 0; t < q; ++t) {
        string type;
        cin >> type;
        if (type == "ADD") {
            int id;
            cin >> id;
            --id;
            if (opened[id] == -1) opened[id] = t;
        } else if (type == "DEL") {
            int id;
            cin >> id;
            --id;
            if (opened[id] != -1) {
                timeTree.addInterval(opened[id], t, id);
                opened[id] = -1;
            }
        } else if (type == "ASK") {
            int u, v;
            cin >> u >> v;
            operations[t] = {'A', u - 1, v - 1};
        } else {
            // Dau vao bao dam truong hop con lai la COUNT.
            operations[t].type = 'C';
        }
    }

    for (int id = 0; id < m; ++id) {
        if (opened[id] != -1) {
            timeTree.addInterval(opened[id], q, id);
        }
    }

    RollbackDSU dsu(n);
    vector<string> answer(q);
    timeTree.solve(edges, operations, dsu, answer);

    for (const string &line : answer) {
        if (!line.empty()) cout << line << '\n';
    }
}
```

### 7.3. Những lựa chọn trong chương trình cần được giữ nhất quán

ADD và DEL được xử lý ngay khi đọc để tạo khoảng, nhưng chưa dùng một DSU chạy thuận để trả lời. Trong operations, chỉ ASK và COUNT cần nội dung tại lá; các lá cập nhật không có đầu ra.

Khoảng được đưa thẳng vào cây khi có DEL hiệu lực; các khoảng còn mở được đóng tại q sau khi đọc hết. Không cần giữ thêm một danh sách sao chép toàn bộ khoảng nếu không có yêu cầu khác.

Lịch sử DSU chỉ lưu gộp thành công. Snapshot là kích thước history, không phải số cạnh của node. Rollback về checkpoint nên đúng cả khi một node có cạnh khuyên, cạnh song song hoặc các cạnh đã tạo đường vòng.

Find được đánh dấu const và không nén. Điều này thể hiện rõ các truy vấn không tạo thay đổi cha ẩn ngoài lịch sử. Chỉ unite thành công sửa parent, size, components, và mọi sửa đổi ấy được ghi.

Với q bằng 0, không có khoảng không rỗng và solve không duyệt cây. Tránh gọi visit trên `[0,0)`, vì đó không phải một lá có thao tác thật và cách chia đôi thông thường không làm khoảng rỗng nhỏ hơn nữa.
## 8. Ví dụ: cạnh song song và một id được bật lại

Đầu vào:

```text
4 4 16
1 2
2 3
1 2
3 4
COUNT
ADD 1
ASK 1 3
ADD 2
ASK 1 3
ADD 3
DEL 1
ASK 1 3
DEL 3
ASK 1 3
ADD 4
COUNT
ADD 1
ASK 1 4
DEL 2
COUNT
```

Các cạnh id 1 và 3 cùng nối 1--2 nhưng có trạng thái riêng. Id 1 được bật ở thời điểm 1, tắt ở 6 rồi bật lại ở 12.

### 8.1. Các khoảng hoạt động

| Id | Hai đầu | Các khoảng nửa mở |
|---:|---|---|
| 1 | 1--2 | `[1,6)`, `[12,16)` |
| 2 | 2--3 | `[3,14)` |
| 3 | 1--2 | `[5,8)` |
| 4 | 3--4 | `[10,16)` |

Không nối hai khoảng của id 1 thành một. Cạnh ấy vắng mặt ở các thời điểm 6 đến 11, dù có một cạnh song song khác giúp giữ cùng kết nối ở một phần khoảng này.

Khi DEL 1 tại t bằng 6, id 3 vẫn hoạt động, nên đỉnh 1 chưa bị tách khỏi nhóm của 2 và 3. Khi DEL 3 tại t bằng 8, không còn cạnh hoạt động nối 1--2, nên truy vấn ở 9 mới nhận NO.

### 8.2. Những trạng thái có truy vấn

| t | Truy vấn | Các thành phần tại thời điểm ấy | Kết quả |
|---:|---|---|---|
| 0 | COUNT | `{1}`, `{2}`, `{3}`, `{4}` | 4 |
| 2 | ASK 1 3 | `{1,2}`, `{3}`, `{4}` | NO |
| 4 | ASK 1 3 | `{1,2,3}`, `{4}` | YES |
| 7 | ASK 1 3 | `{1,2,3}`, `{4}` | YES |
| 9 | ASK 1 3 | `{1}`, `{2,3}`, `{4}` | NO |
| 11 | COUNT | `{1}`, `{2,3,4}` | 2 |
| 13 | ASK 1 4 | `{1,2,3,4}` | YES |
| 15 | COUNT | `{1,2}`, `{3,4}` | 2 |

Đầu ra cần có:

```text
4
NO
YES
YES
NO
2
YES
2
```

Ở t bằng 15, cạnh id 2 đã tắt, còn id 1 và 4 vẫn bật. DSU tại lá ấy không được giữ kết nối 2--3 từ một nhánh thời gian trước đó. Rollback chính là bước bảo đảm không rò ảnh hưởng giữa các nhánh.

### 8.3. Ví dụ về ADD và DEL không có hiệu lực

Một danh mục có cạnh id 1 nối hai đỉnh. Chuỗi tám thao tác:

```text
t = 0: ADD 1
t = 1: ADD 1
t = 2: ASK 1 2
t = 3: DEL 1
t = 4: DEL 1
t = 5: ASK 1 2
t = 6: ADD 1
t = 7: ASK 1 2
```

Chỉ tạo các khoảng `[0,3)` và `[6,8)`. Ba câu trả lời là YES, NO, YES.

ADD ở 1 không được dời thời điểm mở từ 0 sang 1. DEL ở 4 không được đóng thêm một khoảng từ -1 hoặc làm mất khả năng mở lại cạnh ở 6.

Nếu định nghĩa ADD tăng số bản sao của một cặp cạnh, kết quả của chuỗi này có thể khác. Vì thế quy tắc thao tác không đổi là một phần của bài toán minh họa, không phải một xử lý biên có thể áp lên mọi đề.

## 9. Chứng minh lời giải theo ba lớp

Tách chứng minh thành bước tạo khoảng, bước cây thời gian và bước rollback giúp tránh việc một phần đúng che lỗi của phần khác.

### 9.1. Lớp 1: khoảng biểu diễn đúng trạng thái từng cạnh

opened[id] bằng -1 khi cạnh tắt; khi cạnh bật, nó lưu thời điểm ADD hiệu lực đã mở vòng hiện tại. ADD lặp không thay đổi giá trị này. DEL hiệu lực xuất khoảng tới đúng t rồi đặt lại -1.

Do đó các khoảng của mỗi id không giao nhau và phủ đúng những lá mà cạnh ấy hoạt động. Đóng các khoảng còn mở tại q bảo đảm phần cuối lịch sử không bị bỏ sót.

Mọi cạnh ở một lá có thể được xác định chỉ từ việc lá ấy thuộc một trong các khoảng của id hay không. Bước tạo khoảng không dùng liên thông để quyết định tồn tại cạnh: hai đầu đã cùng thành phần không có nghĩa được bỏ vòng hoạt động của cạnh một cách tùy ý, vì nó có thể trở thành đường thay thế ở thời điểm khác.

### 9.2. Lớp 2: đường gốc tới lá nhận đúng tập cạnh

Phân rã một khoảng thành các nút cây đoạn là phân hoạch của khoảng ấy. Với một lá thuộc khoảng, đúng một nút phân rã nằm trên đường từ gốc tới lá; với lá ngoài khoảng, không có nút phân rã nào nằm trên đường đó.

Vì thế danh sách cạnh trên đường gốc tới lá t gồm đúng những id đang hoạt động. Một cạnh song song khác id có thể cùng xuất hiện, điều này không làm sai DSU: thao tác gộp thứ hai có thể không đổi phân hoạch.

### 9.3. Lớp 3: DSU tại mỗi lời gọi đúng với đường đang duyệt

Giả sử trước khi vào một node, DSU biểu diễn các cạnh từ tổ tiên. Gộp danh sách của node tạo đúng phân hoạch khi có thêm những cạnh ấy.

Mỗi lời gọi con trả về sau khi rollback về checkpoint của chính nó, nên cha có lại trạng thái trước khi vào con. Sau khi hết các con, node rollback về checkpoint đầu vào và trả lại đúng trạng thái tổ tiên.

Cơ sở ở gốc là đồ thị chưa có cạnh và mỗi đỉnh ở tập riêng. Quy nạp theo đệ quy cho thấy DSU tại một lá biểu diễn đúng các cạnh trên đường gốc tới lá ấy.

Kết hợp với hai lớp trước, SAME và COUNT trả đúng liên thông của đồ thị ở thời điểm t. Kết quả lưu tại t rồi in theo t tăng, nên đúng cả giá trị lẫn thứ tự đầu ra.

### 9.4. Cạnh không đổi phân hoạch vẫn cần được phân phối đúng thời gian

Một cạnh u--v có thể dư khi cả hai đang có đường khác, nhưng về sau đường khác bị xóa trong khi cạnh này còn hoạt động. Nếu bỏ hẳn cạnh ấy lúc đọc chỉ vì một lần unite trước đó không thành công, các truy vấn sau có thể sai.

Trong cây thời gian, ta đưa mọi khoảng hợp lệ vào cây, rồi tại mỗi node mới để DSU quyết định một lần gộp có thay đổi phân hoạch hiện hành không. Cạnh dư theo một trạng thái không bị xóa khỏi lịch tồn tại của bài toán.

Đây là sự khác nhau giữa không cần ghi thay đổi trong **lịch sử rollback của một lần unite** và được phép bỏ **đối tượng cạnh trong lịch sử thời gian**. Chỉ mệnh đề thứ nhất đúng ở trường hợp hai gốc đã bằng nhau trong DSU kết nối cơ bản.

## 10. Thời gian và bộ nhớ của toàn bộ lời giải

Gọi:

```text
K = số khoảng hoạt động không rỗng.
A = số truy vấn ASK.
U = tổng số bản ghi id cạnh được lưu trên cây thời gian.
```

Mỗi khoảng tạo O(log(q + 1)) bản ghi, nên `U = O(K log(q + 1))`. Với quy định mỗi ADD hiệu lực mở tối đa một khoảng, K không vượt số thao tác ADD và do đó không vượt q.

### 10.1. Tách các nguồn chi phí

| Giai đoạn | Chi phí |
|---|---|
| Đọc danh mục và thao tác, quản lý opened | `O(m + q)` |
| Khởi tạo DSU | `O(n)` |
| Đưa K khoảng lên cây | `O(K log(q + 1))` |
| Duyệt mọi node, chưa tính gộp | `O(q)` khi q dương |
| Thử U lần unite | `O(U log(n + 1))` |
| Trả A truy vấn ASK | `O(A log(n + 1))` |
| COUNT | O(1) mỗi truy vấn |
| Hoàn tác mọi thay đổi trong cả lượt duyệt | O(U) |

Hoàn tác có tổng O(U) vì mỗi lần gộp thành công tạo một bản ghi rồi được lấy khỏi lịch sử đúng một lần ở lần duyệt tương ứng. Một cạnh có thể được thêm lại ở nhiều node khác nhau, nhưng những lần ấy đã được tính trong U.

Bỏ chi phí xuất chuỗi ký tự ngắn và gộp các phần, cận theo mô hình từ máy là:

```text
O(n + m + q + (K log(q + 1) + A) log(n + 1)).
```

Một cách ghi trường hợp xấu nhất khi K, A không vượt q là phần chính `O(q log(q + 1) log(n + 1))`, cộng khởi tạo và danh mục. Không bỏ hệ số log n bằng cách viện cận DSU có nén đường đi trong một cài đặt rollback không nén.

### 10.2. Lịch sử rollback không giữ mọi bản ghi của cây cùng lúc

Tại một thời điểm duyệt, history chỉ giữ những lần gộp thành công của đường đang có hiệu lực. Bắt đầu n thành phần, mỗi lần thành công giảm components một. Vì components không thể nhỏ hơn 1 khi n dương:

```text
history.size() = n - components <= n - 1.
```

Đây là bất biến của chương trình cụ thể bắt đầu từ các tập riêng và chỉ ghi gộp thành công. Khi quay về nhánh khác, những bản ghi đã pop không còn cần trong lịch sử hiện hành.

Các bucket trên cây lại giữ đủ U bản ghi để còn duyệt những nhánh chưa đi tới. Không nhầm O(n) lịch sử DSU đang sống với O(U) dữ liệu cạnh được lưu cho toàn cây.

### 10.3. Bộ nhớ chính

Theo mô hình lưu id, chỉ số và số đếm trong từ máy:

```text
DSU và history: O(n).
Danh mục cạnh và opened: O(m).
Cây thời gian, operations, answer: O(q + U).
Ngăn xếp duyệt cây: O(log(q + 1)).
```

Tổng là `O(n + m + q + K log(q + 1))` từ máy. Trong chương trình, câu trả lời được lưu bằng string; mỗi dòng là YES, NO hoặc số không vượt n. Theo giới hạn cụ thể, độ dài mỗi dòng nhỏ, nhưng vẫn có phần quản lý mỗi đối tượng string và vector cần tính khi ước lượng byte thật.

`vector<vector<int>>` cho cây cũng có một đối tượng vector tại mỗi ô nút được cấp phát, kể cả bucket rỗng. Số byte quản lý phụ thuộc môi trường thư viện. Không chỉ lấy U nhân sizeof(int) rồi gọi đó là toàn bộ bộ nhớ cây.

Nếu giới hạn bộ nhớ chặt, có thể cân nhắc cách lưu danh sách cạnh liên tục hoặc đáp án số thay cho chuỗi, nhưng vẫn cần giữ đúng cùng cấu trúc thời gian. Phân tích theo bậc không thay cho việc tính lượng cấp phát ở n, m, q tối đa.

### 10.4. Độ sâu đệ quy của chương trình

Các hàm addRange và visit chia đôi khoảng thời gian, nên độ sâu là O(log q) khi q dương. Find của DSU được viết lặp, không tạo ngăn xếp đệ quy theo chiều cao rừng.

Không đánh đồng tổng số node O(q) với số lời gọi cùng tồn tại trên ngăn xếp. Cũng không đánh đồng cây đoạn cân bằng với cây cha DSU: chúng là hai cấu trúc khác nhau, có hai lập luận độ sâu riêng.
## 11. Mở rộng dữ liệu của thành phần khi hoàn tác

Rollback khôi phục những trường đã ghi. Khi thêm thông tin mới, phải liệt kê những thay đổi của nó trong mọi kiểu thao tác, không chỉ thêm một biến rồi quên phần hoàn tác.

### 11.1. Truy vấn kích thước hoặc tổng trọng số đỉnh

SIZE u có thể đọc `componentSize[find(u)]` tại lá. Không đọc trực tiếp componentSize[u] khi u có thể không phải gốc.

Nếu mỗi đỉnh có một trọng số cố định, có thể giữ tổng tại gốc:

```text
sum[newRoot] = sum[rootA] + sum[rootB].
```

Mỗi bản ghi thành công cần giữ tổng cũ của gốc được thay đổi, hoặc một thông tin đủ để khôi phục chính xác. Khi rollback, khôi phục tổng cùng parent, size và components.

Các trọng số đỉnh ở đây không thay đổi theo thời gian. Nếu đề có cập nhật trọng số, phải mô hình hóa thêm những khoảng hoặc lịch cập nhật tương ứng và bảo đảm mỗi thay đổi được hoàn tác đúng; chương trình kết nối cơ bản chưa thực hiện phần ấy.

### 11.2. Đếm cặp đỉnh liên thông

Khi gộp hai nhóm kích thước a, b, có a*b cặp hai đỉnh khác nhau mới cùng thành phần. Có thể duy trì:

```text
connectedPairs += a*b.
```

Trước gộp, lưu giá trị cũ của connectedPairs trong bản ghi. Rollback trả lại giá trị ấy. Nếu hai gốc đã bằng nhau, số cặp không đổi trong mô hình chỉ xét liên thông.

Tại một lá, số cặp chưa liên thông bằng:

```text
n*(n - 1)/2 - connectedPairs.
```

Với n bằng 200000, số cặp có thể tới 19999900000. Dùng kiểu 64 bit và thực hiện phép nhân trên kiểu đủ rộng, như `1LL*a*b`, không nhân hai int rồi mới gán sang long long.

### 11.3. Số cạnh hoặc mâu thuẫn có thể thay đổi dù không gộp

Chương trình hiện tại không lưu bản ghi khi unite gặp cùng gốc vì mọi thông tin nó quản lý đều không đổi. Điều này không còn đúng cho mọi mở rộng.

Nếu cần số cạnh trong mỗi thành phần, một cạnh nối hai đỉnh đã cùng nhóm vẫn tăng số cạnh. Cạnh khuyên cũng là một cạnh theo định nghĩa đồ thị cho phép. Cần ghi và hoàn tác cập nhật ấy, dù parent không đổi.

Nếu dùng DSU có chẵn lẻ để kiểm tra khả năng tô hai màu, một cạnh trong cùng thành phần có thể phát hiện mâu thuẫn với quan hệ chẵn lẻ đã có. Bộ đếm mâu thuẫn phải tăng rồi giảm khi rollback. Không bỏ qua cạnh chỉ vì hai gốc bằng nhau.

Do đó quy tắc tổng quát là:

```text
Ghi mọi thay đổi có ảnh hưởng tới câu trả lời cần duy trì.
```

Không phải “chỉ gộp thành công mới bao giờ cần lịch sử”. Quy tắc chỉ ghi thành công đúng cho lớp DSU kết nối, size và count được cài đặt trong bài.

Nếu bổ sung các bản ghi không gộp, cận history không còn suy trực tiếp là n - components. Cần phân tích lại số thay đổi đang sống, ngoài việc bổ sung các trường hoàn tác.

### 11.4. Dữ liệu nào không cần rollback?

Danh mục cạnh, các khoảng đã phân rã, nội dung truy vấn và bảng đáp án là dữ liệu phục vụ toàn bộ lượt tính. Chúng không phải trạng thái DSU tạm của một nhánh và không bị hoàn tác khi ra khỏi node.

Đặc biệt, kết quả tại lá đã tính phải còn trong answer sau khi rollback để cuối cùng xuất được. Không xóa câu trả lời chỉ vì đã quay về nhánh tổ tiên.

Checkpoint chỉ quản lý lịch sử của những trạng thái cần trở lại khi duyệt nhánh. Xác định phạm vi này giúp tránh sao chép toàn bộ dữ liệu đầu vào hoặc hoàn tác nhầm kết quả đã chốt.

## 12. Rollback, phiên bản lịch sử và xóa tùy ý khác nhau

### 12.1. Rollback chỉ trở lại một tiền tố lịch sử hiện hành

Trong cách cài đặt này, rollback(checkpoint) bỏ một hậu tố các thay đổi. Nó không lấy một bản ghi bất kỳ ở giữa rồi xóa ảnh hưởng của nó trong khi giữ nguyên mọi gộp sau.

Ví dụ đã thêm các cạnh của tam giác 1--2, 2--3, 1--3. Hai cạnh đầu có thể gộp thành công, cạnh thứ ba không đổi parent. Nếu muốn xóa riêng một cạnh đầu mà vẫn giữ cạnh thứ ba, không thể chỉ hoàn tác bản ghi của cạnh đầu: cạnh thứ ba vẫn có khả năng nối hai vùng nhưng chưa được hiện thực lại theo trạng thái mới.

Cây thời gian giải vấn đề bằng việc không yêu cầu thao tác xóa tùy ý ấy. Nó hoàn tác một nhánh có cấu trúc rồi thêm đúng danh sách cần thiết của nhánh khác.

### 12.2. Số checkpoint không phải mã phiên bản bất biến

Giả sử lưu checkpoint bằng 2, rollback về 0 rồi thực hiện hai lần gộp khác. Độ dài history lại bằng 2, nhưng nó không đại diện trạng thái lịch sử cũ đã bị bỏ.

Không thể dùng riêng số 2 để truy cập lại phiên bản cũ. Snapshot trong lớp này là mốc độ dài hợp lệ trên lịch sử đang được giữ, không phải một bản sao hoặc một mã của cấu trúc bền vững theo thời gian.

Nếu đề cần truy vấn nhiều phiên bản cũ theo một đồ thị phụ thuộc phiên bản, có thể duyệt cây phiên bản và dùng rollback khi cấu trúc phù hợp, hoặc cần một cấu trúc persistent. Phải phân tích quan hệ truy cập phiên bản và cách giữ dữ liệu, không đổi tên checkpoint thành version rồi mặc định có mọi khả năng ấy.

### 12.3. Lịch sử chỉ thêm có thể có lời giải đơn giản hơn

Nếu mọi cạnh chỉ được thêm một lần và muốn biết hai đỉnh liên thông ở thời điểm T, có thể sắp các truy vấn T tăng và chạy một DSU thường theo chiều thuận. Không cần cây thời gian hoặc rollback vì các trạng thái chỉ mở rộng.

Nếu hỏi thời điểm sớm nhất hai đỉnh liên thông trong lịch chỉ thêm, tính liên thông của một cặp là đơn điệu theo thời gian. Có thể cân nhắc xử lý nhiều phép tìm kiếm đáp án cùng nhau hoặc một cấu trúc biểu diễn lịch gộp, tùy ràng buộc.

Những bài đó cần chứng minh và phân tích riêng, nhưng gợi ý một nguyên tắc: trước khi dùng công cụ tổng quát cho thêm/xóa, kiểm tra bài có một thứ tự chỉ gộp đơn giản hơn không.

### 12.4. Kết nối vô hướng không bao phủ mọi quan hệ theo thời gian

DSU trả lời một quan hệ tương đương. Với cạnh có hướng, có đường từ u tới v không nhất thiết có đường ngược lại. Unite hai đầu chỉ xét kết nối khi bỏ hướng, không giải được khả đạt có hướng hoặc liên thông mạnh động nói chung.

Cùng thành phần cũng không trả khoảng cách ngắn nhất, số đường đi hoặc danh sách cạnh trên đường. Các liên kết parent là biểu diễn kỹ thuật có thể thay đổi theo thứ tự duyệt cây thời gian, không phải những đường thật của đồ thị ở từng lá.

Việc đã tổ chức đúng các khoảng tồn tại chỉ giải phần “dữ liệu nào đang có hiệu lực”. Thuật toán trả lời câu hỏi trên dữ liệu ấy vẫn phải phù hợp với mục tiêu của đề.

## 13. Quy trình thiết kế từ một đề cụ thể

### Bước 1: Xác định quyền offline

Có đọc được toàn bộ thao tác trước khi xuất không? Tham số thao tác sau có phụ thuộc đáp án trước không? Nếu dữ liệu chưa biết trước, chưa có các khoảng hoạt động để xây cây theo cách này.

### Bước 2: Chốt danh tính và trạng thái đầu

Cạnh được gọi bằng id riêng hay cặp đầu mút? Có cạnh hoạt động ban đầu không? ADD lặp tăng số bản sao hay không đổi? DEL không tồn tại bị cấm hay là thao tác không đổi?

Không xử lý các trường hợp ấy bằng một giả định ngầm. Mô hình khoảng phải tương đương đúng trạng thái từng cạnh của đề.

### Bước 3: Chọn thời điểm của một lá

Viết một chuỗi ADD, ASK, DEL, ASK ngắn và liệt kê lá nào phải thấy cạnh. Từ đó suy khoảng nửa mở hoặc một quy ước biên khác được dùng xuyên suốt.

Nếu đề có truy vấn “trước khi cập nhật” hoặc in trạng thái ngay trong cùng dòng cập nhật, giải thích chính xác trạng thái cần trả và ánh xạ sang lá. Không chỉ giữ công thức [ADD, DEL) theo trí nhớ khi ý nghĩa lá đã đổi.

### Bước 4: Tạo đầy đủ các khoảng

Đóng một khoảng ở mỗi lần tắt có hiệu lực, giữ nguyên thời điểm mở qua các ADD không đổi, và đóng những khoảng còn mở ở cuối q. Hai vòng bật/tắt của cùng id tạo hai khoảng riêng.

### Bước 5: Xác định trạng thái nào cần hoàn tác

Liệt kê parent, size, số thành phần và mọi metadata ảnh hưởng câu trả lời. Mỗi trường bị sửa phải có thông tin khôi phục. Find không nén nếu không có một cơ chế lịch sử cho nén.

### Bước 6: Đặt checkpoint ở ranh giới lời gọi

Chụp trước khi gộp bucket của node. Xử lý đủ node và các con, rồi rollback đúng mốc ấy trước khi trả. Một lời gọi con không được làm mất các gộp của tổ tiên hoặc để lại gộp cho anh em.

### Bước 7: Chứng minh tập cạnh tại lá

Lấy một cạnh và một thời điểm t, chứng minh hai chiều: nếu cạnh hoạt động thì có đúng một bản của vòng hoạt động ấy trên đường xuống lá; nếu nó không hoạt động thì không có. Kết hợp với bất biến DSU để trả lời liên thông.

### Bước 8: Tính số bản ghi và chi phí find

Đếm K khoảng, số bản ghi O(K log q), các find O(log n), dữ liệu cây O(q), danh mục O(m) và lịch sử hiện hành. Không gắn cận của DSU thường cho rollback không nén.

### Bước 9: Đối chiếu theo thời gian thuận trên dữ liệu nhỏ

Một bản mô phỏng active theo id rồi chạy BFS tại mỗi truy vấn là bộ đối chiếu độc lập. Nó chậm hơn nhưng bám trực tiếp định nghĩa đồ thị tại thời điểm được hỏi, không dùng cùng cách phân rã cây.
## 14. Bộ kiểm thử nhỏ theo từng lớp

Các kết quả sau là đối chiếu suy ra từ quy định của bài, không phải báo cáo đã chạy mã.

### 14.1. Đỉnh luôn tồn tại, cạnh ban đầu đều tắt

| Trường hợp | Kết quả cần có | Điều được kiểm tra |
|---|---|---|
| n bằng 3, chưa ADD; COUNT | 3 | Danh mục cạnh không tự kích hoạt chúng |
| Chưa ADD; ASK 1 2 | NO | Không gộp chỉ vì cạnh có trong danh mục |
| Chưa ADD; ASK 2 2 | YES | Đỉnh luôn tự liên thông |
| n bằng 1, bật rồi tắt cạnh khuyên; COUNT | Luôn 1 | Gộp cùng gốc không đổi số nhóm |
| q bằng 0 | Không có dòng đầu ra | Không duyệt miền thời gian rỗng |
| m bằng 0, có ASK và COUNT | Theo n đỉnh cô lập | Không đọc một cạnh mặc định |

Quy tắc ASK u u bằng YES ở đây dựa trên mọi đỉnh luôn tồn tại. Nếu bài chỉ cho dùng các đỉnh đã được kích hoạt, cần một mô hình active riêng; không suy kết quả ấy cho một đỉnh chưa được phép dùng trong bài khác.

### 14.2. Một khoảng nằm trong một phần của thời gian

Với hai đỉnh, một cạnh id 1, thực hiện:

```text
t = 0: ADD 1
t = 1: ASK 1 2 -> YES
t = 2: DEL 1
t = 3: ASK 1 2 -> NO
```

Khoảng là `[0,2)`. Trong cây `[0,4)`, cạnh có thể được đặt tại node nửa trái `[0,2)`. Nó không được đặt ở gốc vì không hoạt động suốt bốn lá.

Nếu thiếu rollback khi rời nửa trái, truy vấn ở 3 sẽ thấy kết nối sai. Nếu khoảng bị kéo đến 3 theo một biên đóng không nhất quán, một truy vấn sát lúc xóa có thể nhận cạnh dư.

### 14.3. Khoảng mở tới cuối

ADD cạnh rồi không DEL, sau đó có nhiều truy vấn. Mọi truy vấn sau ADD phải thấy cạnh. Bước quét opened khi đọc hết phải đưa `[start,q)` lên cây.

Nếu chỉ tạo khoảng khi gặp DEL, cạnh chưa tắt sẽ không xuất hiện tại bất kỳ node nào, dù bảng opened cho biết nó đang hoạt động.

### 14.4. Nhiều vòng của cùng id

```text
ADD 1
ASK 1 2 -> YES
DEL 1
ASK 1 2 -> NO
ADD 1
ASK 1 2 -> YES
DEL 1
ASK 1 2 -> NO
```

Hai khoảng rời nhau phải được tạo. Một bảng chỉ nhớ lần ADD đầu và lần DEL cuối có thể nối qua khoảng tắt ở giữa và trả YES sai cho truy vấn thứ hai.

Thử thêm ADD hoặc DEL lặp trong mỗi vòng để xác nhận các thao tác không hiệu lực không làm lệch điểm mở, điểm đóng.

### 14.5. Cạnh song song và đường thay thế

Với hai id cùng nối 1--2:

```text
ADD 1
ADD 2
DEL 1
ASK 1 2 -> YES
DEL 2
ASK 1 2 -> NO
```

Mỗi id có khoảng riêng. Xóa một bản không được làm mất bản còn lại. Những unite không thành công do hai đầu đã cùng nhóm không được tạo một lần rollback dư.

Với tam giác 1--2--3--1, bật ba cạnh rồi tắt riêng 1--2. ASK 1 2 vẫn YES nhờ đường qua 3. Tắt thêm 2--3 thì ASK 1 2 trở thành NO nếu không có cạnh khác.

Ca tam giác giúp phát hiện cách làm sai coi mỗi cạnh tương ứng một liên kết parent có thể tách riêng. Đồ thị còn cạnh và cây DSU đang biểu diễn là hai đối tượng khác nhau.

### 14.6. Checkpoint và unite không thay đổi

Kiểm tra riêng lớp rollback trên ba phần tử chỉ số 0, 1, 2:

```text
unite(0,1) thành công: history dài 1, components = 2.
Chụp checkpoint = 1.
unite(1,2) thành công: history dài 2, components = 1.
unite(0,2) không đổi: history vẫn dài 2.
rollback(1): history dài 1, components = 2.
```

Sau rollback, 0 và 1 cùng nhóm, còn 2 riêng. Nếu hoàn tác hai lần vì trong nhánh có hai lần gọi unite, chương trình sẽ lấy cả bản ghi gộp 0 với 1 của tổ tiên, làm sai trạng thái cần trả lại.

Cũng thử một checkpoint mà mọi unite trong phạm vi đều không đổi. Rollback phải không làm thay đổi parent, size hoặc components.

### 14.7. Truy vấn không được làm thay đổi lịch sử

Trong bản không nén của bài, gọi same và find nhiều lần không đổi parent hoặc history. COUNT cũng không sửa dữ liệu. Có thể lưu một bản sao các mảng trên miền rất nhỏ khi tự kiểm tra để xác nhận điều này.

Nếu một hàm find có ghi parent dù lịch sử không ghi nhận, nó đã không còn là lớp rollback đã được phân tích. Một kết quả SAME đúng ngay lúc đó chưa bảo đảm rollback về sau đúng.

## 15. Bộ đối chiếu độc lập theo thời gian thuận

### 15.1. Mô phỏng active theo đúng id

Với n nhỏ, giữ một bảng bool cho từng cạnh trong danh mục, ban đầu false. Đọc lại thao tác theo thứ tự gốc:

```text
ADD id: active[id] = true.
DEL id: active[id] = false.
```

Các lệnh này đã thể hiện đúng no-op theo quy định. Ở mỗi ASK hoặc COUNT, dựng danh sách kề từ những id đang active rồi BFS hoặc DFS để gán nhãn mọi thành phần.

- ASK u v so nhãn u và v.
- COUNT lấy số thành phần.
- Nếu có SIZE, đếm số đỉnh mang cùng nhãn.

Bộ đối chiếu không dùng cây thời gian hay rollback, nên tránh lặp lại cùng lỗi phân rã khoảng và khôi phục nhánh. Cạnh song song có thể tạo các mục kề lặp, nhưng vẫn giữ đủ trạng thái active theo id.

### 15.2. So tại mọi truy vấn, không chỉ trạng thái cuối

Hai lịch sử khác nhau có thể có cùng đồ thị cuối nhưng khác câu trả lời giữa chừng. Nếu chỉ so COUNT cuối, các khoảng bị gộp qua một đoạn tắt có thể không bị phát hiện.

Khi thấy khác biệt đầu tiên, ghi:

```text
Thời điểm t và thao tác đang hỏi.
Các id active theo mô phỏng thuận.
Các khoảng đã tạo có chứa t.
Những bucket trên đường gốc tới lá t.
Các nhóm BFS và quan hệ cùng gốc DSU.
```

Nếu active và các khoảng khác nhau, sửa bước tạo khoảng. Nếu khoảng đúng nhưng đường cây có thiếu hoặc dư cạnh, sửa addRange hoặc quy ước biên. Nếu tập cạnh ở lá đúng nhưng nhóm DSU sai, kiểm tra rollback và unite.

Tách ba lớp như vậy giúp không sửa nhầm một phép so sánh trong find để che lỗi thời gian đứng trước nó.

### 15.3. Kiểm tra rollback khôi phục chính xác

Với dữ liệu rất nhỏ, trước khi vào một node, lưu bản sao parent, size và components. Sau khi node rollback, so với những bản đã lưu. Trong cài đặt không nén và lưu đầy đủ các thay đổi đang có, các dữ liệu ấy phải trở lại đúng trạng thái trước node.

Các bản sao này chỉ phục vụ tự đối chiếu nhỏ. Không sao chép n ô ở mỗi node trong lời giải chính rồi vẫn báo cận chỉ dựa trên số gộp, vì việc sao chép ấy có thể thêm chi phí O(nq).

Ngoài ra, tại một trạng thái hiện hành có thể xác nhận:

```text
Mọi đường cha kết thúc ở một gốc.
Số gốc bằng components.
Tổng size của các gốc bằng n.
Size tại một gốc bằng số phần tử tìm về gốc ấy.
```

Size của các nút không còn là gốc có thể là dữ liệu cũ chưa dùng. Không cộng size qua mọi ô rồi đòi tổng bằng n.

### 15.4. Những quan hệ kiểm tra phải bám đúng thời gian

Với đồ thị bất kỳ tại một thời điểm, đảo hai đầu của một cạnh vô hướng không đổi kết nối. Đổi tên đỉnh bằng một song ánh và đổi toàn bộ danh mục, truy vấn tương ứng cũng giữ các kết quả tương ứng.

Theo lịch thao tác:

- ADD lặp ngay khi cạnh đã active không đổi trạng thái.
- DEL lặp ngay khi cạnh đã inactive không đổi trạng thái.
- ASK hoặc COUNT lặp liên tiếp không có cập nhật xen giữa phải có cùng kết quả.
- Đổi thứ tự hai lệnh ASK liên tiếp không thay giá trị gắn với từng câu hỏi.

Không hoán vị tùy ý ADD và DEL rồi đòi cùng câu trả lời. Chúng tạo một lịch sử khác. Cũng không dùng tính chất số thành phần luôn giảm trên toàn thời gian của bài thêm/xóa: ADD có thể giảm còn DEL có thể tăng.

Trong một đường duyệt từ tổ tiên xuống con **trước khi rollback**, DSU chỉ gộp nên components không tăng. Điều ấy khác thứ tự thời gian gốc của các lá; hai thứ tự cần được phân biệt khi diễn giải một log gỡ lỗi.

## 16. Những lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân nên kiểm tra | Cách sửa theo mô hình |
|---|---|---|
| Cạnh trong danh mục đã nối ngay trước ADD | Nhầm danh mục với tập cạnh hoạt động ban đầu | Khởi tạo opened và DSU theo đúng quy định đầu vào |
| Mất phần thời gian đầu sau ADD lặp | Đặt lại start dù id đã active | Chỉ mở khi opened bằng -1 |
| DEL lặp tạo khoảng chỉ số âm | Đóng dù id đang tắt | Chỉ tạo khoảng khi opened hợp lệ |
| Cạnh còn bật cuối chuỗi bị quên | Chỉ xử lý các khoảng có DEL | Đóng mọi khoảng còn mở tại q |
| Một id có hiệu lực cả lúc đang tắt | Nối nhiều vòng hoạt động thành một khoảng | Lưu từng khoảng riêng |
| Xóa một cạnh song song làm mất mọi kết nối cùng đầu mút | Bỏ danh tính id trong bước active | Theo dõi từng cạnh hoặc mô hình bội số tương đương |
| Truy vấn nhánh phải còn cạnh chỉ có ở nhánh trái | Thiếu hoặc sai checkpoint khi ra node | Rollback mỗi lời gọi về đúng mốc đầu vào |
| Trạng thái tổ tiên bị mất sau nhánh có cạnh dư | Hoàn tác theo số unite, nhưng chỉ ghi gộp thành công | Hoàn tác tới độ dài history đã chụp |
| Rollback vẫn giữ một số đỉnh ở nhóm cũ | Find có nén nhưng thay đổi không ghi lịch sử | Bỏ nén hoặc thiết kế lịch sử đầy đủ với phân tích riêng |
| COUNT sai dù SAME thường đúng | Không khôi phục components hoặc giảm cho cạnh cùng gốc | Ghi và phục hồi đúng thay đổi số nhóm |
| Bộ nhớ tăng theo số cạnh nhân mọi thời điểm | Trải khoảng xuống từng lá | Phân rã mỗi khoảng thành O(log q) node chuẩn |
| q bằng 0 gây đệ quy không dừng | Duyệt một khoảng thời gian rỗng | Bỏ bước solve khi không có lá |
| Đầu ra đúng giá trị nhưng sai vị trí | Lưu theo thứ tự xử lý không gắn thời điểm gốc | Ghi answer tại chỉ số thao tác gốc |

### 16.1. Wrong Answer

Trước hết xác định **đồ thị tại thời điểm truy vấn** có đúng không. Một DSU hoạt động đúng vẫn cho câu trả lời sai nếu được cấp các cạnh của thời điểm khác.

Nếu đồ thị đúng mà SAME sai sau khi chuyển nhánh, ưu tiên kiểm tra việc nén đường đi, trường được khôi phục và cách xử lý unite cùng gốc. Một ví dụ nhỏ với hai nhánh có cạnh khác nhau thường giúp thấy rò trạng thái.

Nếu chỉ COUNT sai, có thể parent vẫn mô tả đúng nhóm nhưng bộ đếm không được hoàn tác. Với metadata mới, kiểm tra cả những trường thay đổi mà không có gộp, thay vì mặc định no-op theo parent nghĩa là không có việc gì phải ghi.

### 16.2. Time Limit Exceeded

Đếm số khoảng và tổng số bản ghi bucket. Kiểm tra có đang thêm một khoảng vào từng lá riêng, quét mọi cạnh ở mọi truy vấn hoặc sao chép toàn bộ DSU khi chụp snapshot không.

Kiểm tra find có cân bằng cây thông qua unite theo kích thước không. Bỏ nén để rollback không có nghĩa được phép nối cây tùy ý rồi vẫn dùng cận log n.

Nếu cận chính vẫn quá lớn theo giới hạn, xét cấu trúc đơn giản hơn của đề: chỉ thêm, chỉ xóa, hoặc truy vấn theo một ngưỡng có thể cho phép một lượt DSU thường. Không áp dụng cây thời gian tổng quát khi một lượt quét đã đủ và tiết kiệm rõ tài nguyên.

### 16.3. Memory Limit Exceeded

Cộng cả bucket của cây, danh mục cạnh, opened, operations, answer, parent, size và history. O(K log q) id cạnh có thể là phần dữ liệu chính, còn mỗi bucket rỗng vẫn có phần quản lý container.

Nếu lưu cả mọi khoảng và bản sao các cạnh đầy đủ trong mỗi node, xem có thể chỉ lưu id cạnh như chương trình không. Mỗi kiểu tổ chức có đánh đổi riêng; không chỉ báo O(n) vì lịch sử DSU hiện hành không quá n - 1 bản ghi.

### 16.4. Runtime Error

Kiểm tra id từ 1 được chuyển sang 0 đúng một lần, mọi khoảng thuộc `[0,q)`, miền rỗng được bỏ và kích thước cây đủ. Với rollback, checkpoint phải là mốc không lớn hơn chiều dài history hiện hành trên chính lịch sử đang giữ.

Nếu thay chương trình bằng find đệ quy hoặc một biểu diễn parent âm, phải đổi toàn bộ quy tắc tương ứng và kiểm tra lại. Không ghép từng dòng từ các phiên bản DSU có hợp đồng khác nhau.

## 17. Bài tập tự kiểm tra

### Câu 1

Lá t biểu diễn đồ thị sau thao tác t. Một cạnh ADD ở t bằng 2, DEL ở t bằng 6, sau đó ADD lại ở t bằng 9 và còn bật tới q bằng 12. Hãy ghi các khoảng hoạt động và những lá mà cạnh vắng mặt giữa hai vòng.

### Câu 2

Với quy định ADD đang bật không đổi trạng thái, chuỗi ADD e ở 1, ADD e ở 3, DEL e ở 5 tạo khoảng nào? Vì sao thay thời điểm mở thành 3 làm sai mô hình?

### Câu 3

Một node vào với history dài 4, gọi ba unite nhưng chỉ một lần gộp thành công. Khi rời node, cần bỏ bao nhiêu bản ghi? Vì sao không hoàn tác ba lần?

### Câu 4

Sau các gộp, đường cha có x -> b -> a. Find nén parent[x] về a. Sau đó chỉ hoàn tác parent[b] về b và size của a. Điều gì sai, và cách cài đặt rollback trong bài tránh nó thế nào?

### Câu 5

Trên cây thời gian `[0,8)`, khoảng `[1,7)` được lưu ở `[1,2)`, `[2,4)`, `[4,6)`, `[6,7)`. Lá 3, lá 6 và lá 7 lần lượt gặp bao nhiêu bản ghi của khoảng này trên đường từ gốc?

### Câu 6

Có hai cạnh id 1, 2 cùng nối 1--2. ADD cả hai rồi DEL 1, ASK 1 2, DEL 2, ASK 1 2. Hai đáp án là gì? Cần giữ thông tin nào ngoài kết quả unite thành công hay thất bại để tạo khoảng đúng?

### Câu 7

Với n đỉnh và chỉ lưu gộp thành công của lớp kết nối cơ bản, history hiện hành dài tối đa bao nhiêu? Điều đó có làm toàn bộ bộ nhớ cây thời gian thành O(n) không?

### Câu 8

Vì sao thời gian của lời giải có một hệ số log n cho các lần find, thay vì dùng alpha(n) như DSU thường có nén? Mỗi bản ghi rollback cần thời gian bao nhiêu để khôi phục?

### Câu 9

Nếu thêm bộ đếm số cạnh hoặc bộ đếm mâu thuẫn chẵn lẻ, một unite có hai đầu cùng gốc còn luôn được bỏ qua mà không ghi lịch sử không? Vì sao?

## 18. Đáp án tự đối chiếu

### Câu 1

Các khoảng là `[2,6)` và `[9,12)`. Cạnh vắng mặt ở các lá 6, 7, 8 giữa hai vòng, ngoài những lá trước khi mở lần đầu. Không ghép thành một khoảng `[2,12)`.

### Câu 2

Khoảng đúng là `[1,5)`. ADD ở 3 không đổi trạng thái nên không mở lại vòng đời. Nếu thay start thành 3, các lá 1 và 2 bị coi là không có cạnh dù cạnh đã bật từ thao tác 1.

### Câu 3

Nếu ba lần unite là toàn bộ công việc thêm của node và các lời gọi con đã tự phục hồi, chỉ có một bản ghi mới cần bỏ để history trở lại 4. Hoàn tác ba bản sẽ làm mất thêm hai gộp từ tổ tiên. Độ dài history đo số thay đổi được lưu, không đo số lần gọi unite.

### Câu 4

x vẫn trỏ tới a dù sau hoàn tác nó phải thuộc cây b. Phép nén đã sửa parent[x] mà lịch sử gộp không biết. Cài đặt trong bài không nén đường đi, nên find không tạo thay đổi ẩn; mọi parent bị sửa bởi gộp đều có một bản ghi khôi phục.

### Câu 5

Lá 3 gặp đúng một bản tại node `[2,4)`. Lá 6 gặp đúng một bản tại `[6,7)`. Lá 7 không gặp bản nào vì nó nằm ngoài `[1,7)`. Các khoảng node phân hoạch miền hoạt động, nên một lá không đồng thời thuộc hai node chuẩn của cùng phân rã.

### Câu 6

Hai đáp án là YES rồi NO. Cạnh id 2 còn bật sau khi id 1 bị tắt. Cần trạng thái tồn tại hoặc thời điểm mở riêng theo id và các khoảng của từng id; việc một unite từng không đổi nhóm không có nghĩa cạnh ấy không tồn tại hoặc không cần cho thời điểm khác.

### Câu 7

Không quá n - 1 vì mỗi bản ghi làm số thành phần giảm một từ n và không có nhóm nào rỗng. Nhưng cây thời gian vẫn giữ O(K log(q + 1)) id cạnh, ngoài O(q) node và dữ liệu truy vấn. Lịch sử đang sống và dữ liệu lưu cho mọi nhánh là hai nguồn bộ nhớ khác nhau.

### Câu 8

Bản rollback không dùng nén đường đi. Gộp theo kích thước cho chiều cao O(log n), nên mỗi find có cận log n. Mỗi bản ghi thành công chỉ khôi phục số trường hằng số, nên tốn O(1) để hoàn tác. Tổng số bản ghi được tạo qua lượt duyệt vẫn phải tính theo mọi lần gộp ở các node.

### Câu 9

Không. Một cạnh trong cùng thành phần vẫn tăng số cạnh, hoặc có thể làm phát hiện một mâu thuẫn chẵn lẻ. Những thay đổi ảnh hưởng câu trả lời phải được ghi và phục hồi dù parent không đổi. Quy tắc bỏ qua không ghi chỉ đúng khi mọi dữ liệu đang duy trì thật sự không thay đổi ở trường hợp ấy.