# Quản lý đệ quy, giới hạn ngăn xếp và chuyển sang cách lặp

Đệ quy giúp mô tả tự nhiên các cấu trúc như cây, chia để trị và quay lui. Tuy nhiên, một lời giải có thời gian `O(n)` vẫn có thể dừng bất thường nếu tạo ra chuỗi `n` lời gọi đang hoạt động. Trong lập trình thi đấu, cần quản lý riêng số phép toán, độ sâu lời gọi và bộ nhớ của mỗi khung gọi.

Chuyển sang cách lặp không chỉ là thay một lời gọi bằng `push`. Muốn giữ đúng thuật toán, có thể phải lưu cả vị trí đang xử lý, kết quả tạm và công việc cần làm khi lời gọi con kết thúc.

Sau bài học, bạn cần có khả năng:

- Ước lượng độ sâu đệ quy trong trường hợp xấu nhất.
- Phân biệt số lời gọi tổng cộng với số lời gọi đồng thời trên ngăn xếp.
- Nhận biết khi nào DFS chỉ cần một ngăn xếp đỉnh, khi nào cần thứ tự ngược và khi nào cần mô phỏng đầy đủ khung gọi.
- Chuyển một bài tính trên cây sang cách lặp và giải thích vì sao kết quả không đổi.
- Tạo ca kiểm thử hình dây, hình sao và các cấu trúc làm lộ lỗi quản lý ngăn xếp.

## 1. Một lời gọi đệ quy giữ lại điều gì?

Khi hàm gọi hàm con, lời gọi hiện tại chưa biến mất. Nó phải giữ đủ thông tin để tiếp tục sau khi hàm con trả về. Có thể hình dung một **khung gọi** gồm:

- Tham số và các biến cục bộ cần giữ.
- Kết quả trung gian đã tính.
- Vị trí sẽ tiếp tục thực hiện.
- Thông tin quản lý lời gọi do môi trường thực thi sử dụng.

Các lời gọi chưa kết thúc tạo thành một chuỗi trên ngăn xếp gọi hàm.

Ví dụ:

```text
solve(4)
  solve(3)
    solve(2)
      solve(1)
```

Ở thời điểm `solve(1)` đang chạy, cả bốn lời gọi đều còn hoạt động. Nếu mỗi lời gọi giữ nhiều dữ liệu, tổng bộ nhớ ngăn xếp tăng theo chiều sâu.

Một mô hình ước lượng hữu ích là:

```text
Bộ nhớ ngăn xếp ≈ độ sâu lớn nhất × kích thước khung gọi
```

Kích thước thực còn phụ thuộc trình biên dịch, chế độ tối ưu, biến tạm và cách triển khai. Công thức giúp nhận diện tăng trưởng, không phải cách tính chính xác số byte của mọi chương trình.

## 2. Số lời gọi và độ sâu là hai đại lượng khác nhau

| Kiểu xử lý | Tổng số công việc hoặc lời gọi | Độ sâu lớn nhất thường gặp |
|---|---|---|
| DFS trên cây `n` đỉnh | `O(n)` | `O(n)` nếu cây là một đường dài |
| Chia đôi kích thước, một lời gọi con | `O(log n)` | `O(log n)` |
| Chia đôi thành hai nửa, xử lý toàn bộ | Phụ thuộc công việc ở mỗi mức | `O(log n)` nếu luôn chia cân bằng |
| Đệ quy Fibonacci không ghi nhớ | `O(2ⁿ)` là một cận trên thời gian | `O(n)` |
| Quay lui chọn hoặc bỏ `n` đối tượng | Có thể `O(2ⁿ)` nút tìm kiếm | `O(n)` |

Một thuật toán có nhiều lời gọi chưa chắc dùng ngăn xếp sâu. Ngược lại, DFS chỉ thăm mỗi đỉnh một lần vẫn có thể tạo độ sâu tuyến tính.

### 2.1. Hình dạng dữ liệu quyết định trường hợp xấu nhất

Với cây có cùng số đỉnh:

- Cây hình dây có thể tạo chuỗi lời gọi dài gần bằng số đỉnh.
- Cây hình sao khi bắt đầu từ tâm chỉ có một vài khung gọi đồng thời.
- Cây cân bằng có chiều cao cỡ logarithm theo số đỉnh.

Thử với cây ngẫu nhiên hoặc cây cân bằng không chứng minh DFS đệ quy an toàn cho cây hình dây.

### 2.2. Đệ quy chia đôi cũng cần đúng giả thiết

Nếu mỗi lần kích thước giảm từ `n` xuống `⌊n/2⌋`, độ sâu là logarithm. Nhưng không thể áp kết luận đó cho một thuật toán có nhánh giảm từ `n` xuống `n - 1` trong trường hợp xấu nhất.

Chẳng hạn, một cách chia đoạn phụ thuộc dữ liệu có thể chia rất lệch. Phải phân tích cách chia thực tế mà thuật toán bảo đảm, không chỉ hình dung tình huống cân bằng.

## 3. Không có một mức sâu an toàn chung cho mọi môi trường

Trong C++, không có một con số độ sâu đệ quy tối đa dùng được cho mọi chương trình và mọi hệ thống chấm. Khả năng chạy phụ thuộc giới hạn ngăn xếp, kích thước khung gọi, trình biên dịch và môi trường thực thi.

Vì vậy, các phát biểu như “đệ quy đến một trăm nghìn luôn an toàn” hoặc “chạy được trên máy mình thì hệ thống chấm cũng chạy được” không phải bảo đảm.

Với giới hạn có thể tạo độ sâu lớn, các lựa chọn thực tế gồm:

- Đổi cách phân rã để giảm độ sâu nếu cấu trúc bài toán cho phép.
- Giảm dữ liệu cục bộ không cần giữ qua lời gọi.
- Chuyển sang cách lặp với cấu trúc lưu trạng thái tường minh.

Điều chỉnh cấu hình ngăn xếp ở máy cá nhân không phải giải pháp di động nếu bạn không kiểm soát môi trường chấm.

### 3.1. Biến cục bộ lớn làm vấn đề nặng hơn

Một mảng cục bộ lớn trong mỗi lời gọi có thể làm mỗi khung gọi rất tốn bộ nhớ. Ví dụ, một mảng `100000` phần tử `long long` cần khoảng `800000` byte nếu mỗi phần tử chiếm `8` byte; nếu nó thực sự tồn tại riêng trong nhiều lời gọi đồng thời, tổng bộ nhớ sẽ tăng rất nhanh.

Với `vector`, bản thân đối tượng cục bộ và vùng chứa phần tử là hai phần khác nhau: vùng phần tử thường được cấp phát động. Điều này có thể giảm dữ liệu nằm trực tiếp trên ngăn xếp gọi hàm, nhưng không làm mất chi phí bộ nhớ của các vùng chứa đang còn sống.

Không nên sửa bằng cách chuyển mọi dữ liệu sang một biến toàn cục rồi cho mọi lời gọi dùng chung mà không kiểm tra tính đúng. Nếu các lời gọi cần các giá trị độc lập, dùng chung một vùng lưu có thể ghi đè dữ liệu mà lời gọi cha vẫn cần.

### 3.2. Không dựa vào tối ưu hóa đệ quy đuôi

Một lời gọi ở vị trí cuối của hàm đôi khi có thể được trình biên dịch tối ưu để không giữ thêm khung gọi. Tuy nhiên, C++ không bắt buộc mọi trường hợp đệ quy đuôi phải được tối ưu theo cách đó.

Nếu tính an toàn phụ thuộc việc không tăng ngăn xếp, hãy viết vòng lặp tương ứng hoặc có một bảo đảm cụ thể từ môi trường. Đừng coi hình thức `return f(...)` tự nó là bảo đảm bộ nhớ hằng số.

## 4. Trước khi chuyển đổi, phải bảo đảm đệ quy đúng và dừng

Một hàm đệ quy cần:

1. Có trường hợp cơ sở đúng với miền đầu vào.
2. Mỗi lời gọi con tiến tới cơ sở theo một thước đo phù hợp.
3. Không gọi lại trạng thái theo chu trình ngoài cơ chế được kiểm soát.

Ví dụ, hàm xử lý `n ≥ 0`, mỗi lần gọi với `n / 2`, có thể dùng cơ sở `n == 0`. Nếu chỉ dùng cơ sở `n == 1` nhưng đầu vào cho phép `0`, nó có thể gọi mãi với `0`.

Trong duyệt đồ thị có chu trình, chỉ bỏ qua đỉnh cha chưa chắc đủ. Với đồ thị tổng quát, thường cần một cơ chế đánh dấu đã thăm. Trên cây được đề bảo đảm, bỏ cạnh quay về cha có thể đủ vì không có chu trình khác.

Chuyển một đệ quy vô hạn thành vòng lặp không tự sửa được lỗi logic. Một ngăn xếp tường minh vẫn có thể được thêm phần tử mãi nếu quy tắc chuyển trạng thái sai.

## 5. Đệ quy đuôi: mang trạng thái sang vòng lặp

Xét thuật toán Euclid với hai số nguyên không âm, không đồng thời bằng `0`:

```cpp
long long gcd_recursive(long long a, long long b) {
    if (b == 0) return a;
    return gcd_recursive(b, a % b);
}
```

Sau lời gọi con, hàm không còn phép tính nào phải thực hiện. Có thể giữ cặp tham số trong biến và lặp:

```cpp
long long gcd_iterative(long long a, long long b) {
    while (b != 0) {
        long long remainder = a % b;
        a = b;
        b = remainder;
    }
    return a;
}
```

Mỗi vòng lặp thay trạng thái `(a, b)` bằng đúng cặp tham số của lời gọi đệ quy tiếp theo. Vì thế chuỗi trạng thái và kết quả không đổi, nhưng không tạo thêm khung gọi hàm.

Phải lưu phần dư trước khi ghi đè `a`, vì `a % b` cần các giá trị cũ. Chuyển đổi sang vòng lặp vẫn đòi hỏi quản lý đúng thứ tự cập nhật.

Kiểu chuyển đơn giản này không đủ cho một hàm còn phải xử lý kết quả sau khi các lời gọi con trả về.

## 6. DFS lặp khi chỉ cần tìm các đỉnh đến được

Nếu mục tiêu chỉ là đánh dấu các đỉnh có thể tới từ `start`, có thể dùng ngăn xếp đỉnh:

```cpp
vector<char> visited(n, false);
vector<int> pending;

visited[start] = true;
pending.push_back(start);

while (!pending.empty()) {
    int v = pending.back();
    pending.pop_back();

    for (int to : graph[v]) {
        if (visited[to]) continue;
        visited[to] = true;
        pending.push_back(to);
    }
}
```

Giả sử `0 ≤ start < n` và mọi chỉ số trong danh sách kề đều hợp lệ.

### 6.1. Vì sao đánh dấu khi đưa vào ngăn xếp?

Khi một đỉnh được đánh dấu trước khi thêm, mọi lần gặp tiếp theo đều bỏ qua nó. Mỗi đỉnh được thêm nhiều nhất một lần, tránh có nhiều bản sao đang chờ trong ngăn xếp.

Mỗi danh sách kề được duyệt một lần khi đỉnh được lấy ra, nên thời gian là `O(V + E)` trên phần đồ thị được xử lý, với cách lưu danh sách kề thông thường. Bộ nhớ phụ trợ cho đánh dấu và ngăn xếp là `O(V)`; bản thân đồ thị còn cần `O(V + E)` bộ nhớ.

### 6.2. Thứ tự có thể khác DFS đệ quy

Đưa tất cả hàng xóm vào ngăn xếp rồi mới xử lý tiếp không nhất thiết tạo cùng cây DFS với phiên bản đệ quy trên đồ thị tổng quát.

Ví dụ, có các cạnh vô hướng `0—1`, `0—2`, `1—2`, và danh sách kề của `0` xét `1` trước `2`. Bản đệ quy có thể đi `0 → 1 → 2`, cho `2` là con của `1`. Bản lặp phía trên có thể đánh dấu cả `1` và `2` ngay khi xử lý `0`, khiến cả hai được gán cha là `0` nếu gán cha tại lúc thêm.

Điều này không làm sai bài toán chỉ tìm tập đỉnh đến được. Nhưng nếu thuật toán cần đúng quan hệ lời gọi, thời điểm thoát đỉnh hoặc các giá trị phụ thuộc cây DFS cụ thể, cần mô phỏng chi tiết hơn.

## 7. Bài toán trên cây cần kết quả sau khi xử lý con

### 7.1. Đề bài

Cho một cây vô hướng liên thông có:

- `1 ≤ n ≤ 200000` đỉnh;
- Các đỉnh được đánh số từ `1` đến `n` trong đầu vào;
- Mỗi đỉnh `v` có giá trị `value[v]`, với `|value[v]| ≤ 10⁹`;
- Gốc cây là đỉnh `1`.

Với mỗi đỉnh, tính tổng giá trị của mọi đỉnh trong cây con của nó, kể cả chính nó.

Cách đệ quy thường có dạng:

```text
dfs(v, parent):
    subtree[v] = value[v]
    for mỗi con u của v:
        dfs(u, v)
        subtree[v] += subtree[u]
```

Phép cộng từ con vào cha phải xảy ra sau khi con đã tính xong. Nếu chỉ lấy đỉnh khỏi một ngăn xếp rồi cộng ngay các kết quả con chưa có, thuật toán sai.

### 7.2. Cách lặp bằng thứ tự cha trước, con sau

Có thể tách làm hai giai đoạn:

1. Tìm cha của mỗi đỉnh và tạo danh sách `order` sao cho cha xuất hiện trước con.
2. Duyệt `order` theo chiều ngược để mỗi con đóng góp vào cha sau khi đã cộng xong các hậu duệ của nó.

Không nhất thiết phải mô phỏng đúng từng thời điểm của DFS đệ quy nếu mục tiêu chỉ là tính tổng cây con. Chỉ cần quan hệ thứ tự đủ để mọi con được hoàn thành trước cha.

### 7.3. Cài đặt C++17

Đầu vào gồm `n`, tiếp theo là `n` giá trị, rồi `n - 1` cạnh. Mã chuyển các đỉnh sang chỉ số từ `0`.

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<long long> subtree(n);
    for (long long& x : subtree) cin >> x;

    vector<vector<int>> graph(n);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        --u;
        --v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    vector<int> parent(n, -1);
    vector<int> order;
    vector<int> pending;
    order.reserve(n);
    pending.reserve(n);

    parent[0] = 0;
    pending.push_back(0);

    while (!pending.empty()) {
        int v = pending.back();
        pending.pop_back();
        order.push_back(v);

        for (int to : graph[v]) {
            if (parent[to] != -1) continue;
            parent[to] = v;
            pending.push_back(to);
        }
    }

    for (int i = static_cast<int>(order.size()) - 1; i > 0; --i) {
        int v = order[i];
        subtree[parent[v]] += subtree[v];
    }

    for (int v = 0; v < n; ++v) {
        if (v) cout << ' ';
        cout << subtree[v];
    }
    cout << '\n';
}
```

Đề bảo đảm là cây liên thông, nên mọi đỉnh được tìm thấy. `parent[0] = 0` vừa đánh dấu gốc đã được đưa vào ngăn xếp, vừa tránh thăm lại gốc từ hàng xóm. Gốc không được cộng vào chính nó vì vòng lặp ngược bỏ phần tử đầu tiên của `order`.

### 7.4. Chứng minh kết quả đúng

**Tính chất của `order`.** Một đỉnh chỉ được thêm khi cha của nó đang được xử lý. Cha đã được đưa vào `order` trước đó. Vì vậy cha đứng trước con trong `order`.

**Thứ tự ngược.** Khi duyệt ngược, mọi con của một đỉnh đều được xử lý trước đỉnh đó. Điều này cũng đúng với mọi hậu duệ.

Ban đầu, `subtree[v]` chỉ bằng giá trị của `v`. Khi xử lý một đỉnh `v` trong vòng lặp ngược, mọi con đã cộng tổng cây con của chúng vào `subtree[v]`. Do các cây con của các con rời nhau, `subtree[v]` lúc đó bằng tổng của đúng cây con gốc `v`.

Cộng giá trị này vào cha là đóng góp đúng của toàn bộ cây con `v`. Mỗi đỉnh khác gốc đóng góp một lần cho cha, nên không thiếu và không đếm lặp. Sau cùng gốc đã nhận đủ đóng góp từ mọi con, và mọi kết quả đều đúng.

### 7.5. Tài nguyên

Mỗi đỉnh được đưa vào ngăn xếp một lần, mỗi cạnh vô hướng được xét ở hai danh sách kề. Thời gian là `O(n)`, tổng bộ nhớ là `O(n)`.

Không có chuỗi `n` lời gọi đệ quy, nhưng vẫn có các cấu trúc động có thể chứa `O(n)` phần tử. Chuyển sang cách lặp thay nơi và cách quản lý trạng thái, không biến mọi bài toán thành bộ nhớ hằng số.

Mỗi tổng có trị tuyệt đối không vượt `n · 10⁹ ≤ 2 · 10¹⁴`, nên `long long` đủ chứa. `int` có thể dùng cho chỉ số theo giới hạn `n`, nhưng không đủ bảo đảm cho tổng.

## 8. Khi cần giữ đúng thời điểm vào và thoát đỉnh

Một số thuật toán cần phân biệt:

- Lúc vừa vào đỉnh.
- Lúc chuẩn bị gọi một đỉnh con.
- Lúc quay lại sau lời gọi con.
- Lúc mọi hàng xóm đã được xét và thoát đỉnh.

Khi đó, ngăn xếp chỉ chứa đỉnh thường chưa đủ. Cần lưu một khung mô phỏng, trong đó có chỉ số hàng xóm tiếp theo.

### 8.1. Mẫu khung gọi tường minh

Mẫu sau mô phỏng DFS bắt đầu từ `start`, với cùng thứ tự danh sách kề như cách đệ quy thông thường. `on_enter` và `on_exit` đại diện cho công việc tại lúc vào và thoát; chúng không thay đổi danh sách kề trong quá trình duyệt.

```cpp
struct Frame {
    int vertex;
    size_t next_neighbor;
};

vector<char> visited(n, false);
vector<int> parent(n, -1);
vector<Frame> frames;

visited[start] = true;
on_enter(start);
frames.push_back({start, 0});

while (!frames.empty()) {
    int v = frames.back().vertex;

    if (frames.back().next_neighbor == graph[v].size()) {
        on_exit(v);
        frames.pop_back();
        continue;
    }

    size_t index = frames.back().next_neighbor;
    ++frames.back().next_neighbor;
    int to = graph[v][index];

    if (visited[to]) continue;

    visited[to] = true;
    parent[to] = v;
    on_enter(to);
    frames.push_back({to, 0});
}
```

Mỗi khung đại diện cho một lời gọi đang hoạt động. Sau khi khung của con được lấy ra, khung cha lại ở đỉnh ngăn xếp, với chỉ số hàng xóm tiếp theo đã được tăng từ trước.

Nhờ chỉ đưa một con vào xử lý tại một thời điểm, mẫu này giữ đúng tính chất “gọi con và chờ nó hoàn tất rồi mới xét hàng xóm tiếp theo”.

### 8.2. Bảng ánh xạ từ đệ quy sang cách lặp

| Trong hàm đệ quy | Trong mô phỏng tường minh |
|---|---|
| Bắt đầu lời gọi | Thêm một `Frame` |
| Tham số `v` | Trường `vertex` |
| Vị trí vòng lặp đang dừng | Trường `next_neighbor` |
| Gọi một con | Tạm dừng khung cha, thêm khung con |
| Trở về từ con | Lấy khung con ra, tiếp tục khung cha |
| Kết thúc lời gọi | Thực hiện `on_exit`, lấy khung hiện tại ra |

Nếu hàm đệ quy có thêm tổng tạm hoặc lựa chọn đang thử, khung lặp cũng cần giữ thông tin tương ứng hoặc lưu nó trong mảng theo đỉnh.

### 8.3. Không giữ tham chiếu có thể mất hiệu lực sau `push_back`

Một lỗi dễ gặp khi dùng `vector<Frame>`:

```cpp
Frame& current = frames.back();
frames.push_back(child_frame);
// Dung current o day co the khong con hop le.
```

`push_back` có thể làm `vector` cấp phát lại và chuyển các phần tử sang vùng nhớ khác. Tham chiếu cũ có thể mất hiệu lực. Mẫu phía trên lấy các giá trị cần dùng trước khi thêm khung mới và không dùng lại tham chiếu cũ sau đó.

Có thể dự trữ trước dung lượng phù hợp khi biết cận số khung, nhưng cách viết không dựa vào tham chiếu sống qua thao tác tăng kích thước vẫn dễ kiểm soát hơn.

### 8.4. Một cờ đã thăm chưa giải quyết mọi thuật toán đồ thị

Mẫu trên đủ để tránh gọi lại một đỉnh và tạo các thời điểm vào, thoát. Nếu thuật toán cần phân biệt đỉnh đang nằm trên chuỗi gọi với đỉnh đã hoàn tất, có thể cần thêm trạng thái màu hoặc thông tin tương đương.

Chuyển sang cách lặp phải giữ đúng các trạng thái mà chứng minh thuật toán dựa vào, không chỉ giữ được danh sách các đỉnh đã đi qua.

## 9. Với quay lui, còn phải giữ việc hoàn tác

Trong quay lui, một lựa chọn thường có hai phần:

```text
áp dụng lựa chọn
đệ quy xuống trạng thái con
hoàn tác lựa chọn
```

Nếu chuyển sang cách lặp, cần biết khi nào lời gọi con đã kết thúc để thực hiện hoàn tác. Khung có thể phải chứa lựa chọn đã áp dụng, chỉ số ứng viên tiếp theo và dữ liệu cần phục hồi.

Ví dụ, đánh dấu một phần tử đã dùng trong một nhánh rồi bỏ đánh dấu khi trở về là khác với `visited` toàn cục của DFS tìm tập đỉnh đến được. Giữ nguyên một cờ `visited` vĩnh viễn có thể loại bỏ sai những nhánh quay lui khác.

Khi mô phỏng, hãy ghi ra các sự kiện trước lời gọi và sau lời gọi. Mỗi sự kiện sau lời gọi phải có một thời điểm thực hiện tương ứng trong vòng lặp.

## 10. Chuyển sang cách lặp không tự cải thiện độ phức tạp

Nếu đệ quy lặp lại cùng bài toán con nhiều lần, mô phỏng chính xác nó bằng một ngăn xếp tường minh vẫn lặp lại công việc đó.

Ví dụ, Fibonacci đệ quy trực tiếp gọi cả `f(n - 1)` và `f(n - 2)`. Thay các khung gọi bằng một `vector` không tự biến nó thành thuật toán tuyến tính. Cần thêm ghi nhớ hoặc đổi sang công thức tính lần lượt.

Ngược lại, ghi nhớ có thể giảm số lần tính mỗi trạng thái nhưng vẫn giữ một chuỗi lời gọi sâu. Một lời giải có `O(n)` trạng thái và thời gian `O(n)` vẫn có thể cần chuyển sang thứ tự tính từ nhỏ đến lớn để tránh độ sâu `O(n)`.

Cần đánh giá riêng:

- Tổng công việc thực hiện.
- Số trạng thái được lưu.
- Độ sâu hoặc số khung đang hoạt động.
- Kích thước dữ liệu giữ trong mỗi trạng thái hoặc khung.

## 11. Các cách chuyển đổi và khi nên chọn

| Nhu cầu | Cách lặp phù hợp |
|---|---|
| Hàm chỉ chuyển sang trạng thái kế tiếp rồi trả kết quả | Vòng lặp cập nhật các tham số |
| Chỉ cần tập đỉnh đến được | Ngăn xếp đỉnh, đánh dấu khi thêm |
| Tính đại lượng cây con phụ thuộc các con | Tạo thứ tự cha trước con, rồi duyệt ngược |
| Cần đúng thứ tự vào, thoát và tiếp tục vòng lặp | Ngăn xếp khung có chỉ số hàng xóm tiếp theo |
| Quay lui có áp dụng và hoàn tác lựa chọn | Khung chứa tiến độ và thông tin phục hồi |
| Các trạng thái quy hoạch động có thứ tự phụ thuộc rõ ràng | Tính theo thứ tự đó, có thể không cần ngăn xếp |

Hãy chọn mức mô phỏng vừa đủ cho yêu cầu. Một bài chỉ tính tổng cây con không cần lưu mọi chi tiết điều khiển của hàm đệ quy. Một bài dựa vào thời điểm thoát đỉnh lại không thể bỏ thông tin đó chỉ để mã ngắn hơn.

## 12. Kiểm thử để phát hiện lỗi ngăn xếp và thứ tự xử lý

Với bài tổng cây con, các ca sau đều thuộc đúng miền cây của đề:

| Cấu trúc | Điều cần kiểm tra |
|---|---|
| Một đỉnh | Không cộng gốc vào chính nó; không đọc cạnh không tồn tại |
| Cây hình dây dài | Độ sâu xấu nhất của đệ quy; thứ tự từ lá về gốc |
| Cây hình sao | Nhiều đỉnh chờ cùng lúc trong ngăn xếp lặp |
| Cây cân bằng | Nhiều nhánh và việc cộng kết quả độc lập |
| Giá trị có số âm | Không dùng `0` như một tổng tối ưu hoặc bỏ qua đóng góp âm |
| Nhiều giá trị lớn | Kiểu số của tổng |

Một ví dụ nhỏ để tự đối chiếu:

```text
Giá trị các đỉnh 1..5: 1 2 3 4 5
Các cạnh: 1-2, 1-3, 3-4, 3-5
Gốc: 1
```

Kết quả tổng cây con theo thứ tự đỉnh là:

```text
15 2 12 4 5
```

Với cây hình dây `1-2-...-n`, mọi giá trị bằng `1`, đáp án của đỉnh `i` theo chỉ số đầu vào là `n - i + 1`. Với cây hình sao gốc `1`, mọi giá trị bằng `1`, gốc có tổng `n`, mọi lá có tổng `1`.

Trên các cây nhỏ, có thể đối chiếu bản lặp với một bản đệ quy đơn giản. Nhưng đừng dùng bản đệ quy chưa kiểm soát độ sâu làm đối chứng trên chính cây hình dây cực đại mà bạn đang muốn tránh rủi ro ngăn xếp.

## 13. Đọc dấu hiệu từ hệ thống chấm

Runtime Error trên các ca lớn có thể liên quan đến ngăn xếp, nhưng cũng có thể do truy cập ngoài mảng hoặc lỗi khác. Đừng kết luận chỉ từ tên kết quả.

Các dấu hiệu giúp khoanh vùng:

- Chạy được với cây cân bằng nhưng dừng trên cây hình dây cùng số đỉnh: cần kiểm tra độ sâu.
- Chuyển sang ngăn xếp lặp rồi vẫn sai tổng: cần kiểm tra thời điểm cộng con vào cha và việc cộng lặp.
- Bộ nhớ tăng mạnh: cần kiểm tra số bản sao của trạng thái, dữ liệu cục bộ lớn và việc thêm trùng đỉnh.
- Chương trình không kết thúc trên đồ thị có chu trình: cần kiểm tra quy tắc đánh dấu và điều kiện dừng.

Nếu đổi cách quản lý ngăn xếp để sửa Runtime Error, hãy kiểm tra lại cả tính đúng. Một bản lặp chạy được nhưng xử lý hậu thứ tự sai vẫn chưa hoàn thành lời giải.

## 14. Bài tập tự luyện

### Bài 1 — Số lời gọi và độ sâu

DFS trên cây hình dây có `n` đỉnh thăm mỗi đỉnh đúng một lần. Vì sao thời gian `O(n)` không suy ra bộ nhớ ngăn xếp `O(1)`? So sánh với cây hình sao khi bắt đầu từ tâm.

### Bài 2 — Chỉ một ngăn xếp đỉnh đã đủ chưa?

Bạn cần tính tổng cây con nhưng mỗi khi lấy `v` khỏi ngăn xếp, bạn lập tức đặt:

```text
subtree[v] = value[v] + tổng subtree[u] của các con
```

Sau đó mới đưa các con vào ngăn xếp. Chỉ ra lỗi trên cây có hai đỉnh nối nhau. Nêu một thứ tự xử lý đúng.

### Bài 3 — Thứ tự thăm trong đồ thị có chu trình

Xét tam giác `0—1`, `0—2`, `1—2`. Vì sao bản lặp đánh dấu mọi hàng xóm khi đưa chúng vào ngăn xếp có thể tạo cây cha khác bản DFS đệ quy? Khi nào khác biệt này không ảnh hưởng mục tiêu?

### Bài 4 — Tham chiếu vào ngăn xếp tường minh

Một chương trình lưu `Frame& f = frames.back()`, gọi `frames.push_back(...)`, rồi tiếp tục sửa `f`. Vì sao có thể sai dù chỉ số đỉnh trong `f` trước đó hoàn toàn hợp lệ? Nêu một cách viết tránh lỗi.

### Bài 5 — Ghi nhớ và chiều sâu

Một hàm có trạng thái `f(k)` gọi `f(k - 1)`, mỗi trạng thái được ghi nhớ nên chỉ tính một lần. Với `k` lớn, đã có bảo đảm an toàn ngăn xếp chưa? Có thể đổi cách tính như thế nào nếu phụ thuộc chỉ đi từ `k - 1` sang `k`?

### Bài 6 — Hoàn tác trong quay lui

Một hàm quay lui đánh dấu một phần tử đã dùng, gọi nhánh con rồi bỏ đánh dấu. Nếu bản lặp chỉ giữ một tập phần tử đã từng được dùng và không hoàn tác, điều gì thay đổi trong không gian tìm kiếm?

## 15. Gợi ý tự đối chiếu

**Bài 1.** Trên cây hình dây, trước khi tới lá cuối có thể còn gần `n` lời gọi đang hoạt động, nên ngăn xếp tăng `O(n)` khung. Trên cây hình sao gốc ở tâm, một nhánh chỉ gồm tâm và một lá, nên độ sâu là hằng số dù tổng số đỉnh vẫn là `n`.

**Bài 2.** Khi xử lý gốc, kết quả của con chưa được tính. Cần xử lý con trước khi tổng hợp cha. Có thể tạo thứ tự cha trước con rồi duyệt ngược, hoặc dùng khung gọi để thực hiện phép cộng sau khi con thoát.

**Bài 3.** Bản lặp có thể gán cả `1`, `2` làm con của `0` trước khi thăm sâu. Bản đệ quy có thể từ `1` thăm tiếp `2`, nên cha của `2` là `1`. Nếu chỉ cần biết các đỉnh có thể tới từ `0`, cả hai vẫn tìm cùng tập; nếu dùng cấu trúc cây DFS cụ thể, phải giữ đúng cơ chế cần thiết.

**Bài 4.** `push_back` có thể làm `vector` cấp phát lại, khiến tham chiếu tới phần tử cũ mất hiệu lực. Có thể hoàn tất mọi cập nhật của khung cha trước khi thêm con, rồi ở lần lặp sau lấy lại `frames.back()`; không giữ và dùng một tham chiếu qua thao tác có thể làm tăng vùng chứa.

**Bài 5.** Ghi nhớ giảm công việc lặp lại nhưng không giảm chuỗi lời gọi đầu tiên `f(k) → f(k - 1) → ...`. Nếu có cơ sở và thứ tự phụ thuộc rõ ràng, có thể tính lần lượt từ cơ sở tới `k` bằng vòng lặp.

**Bài 6.** Những lựa chọn đã dùng trong một nhánh có thể bị cấm luôn ở các nhánh khác, dù chúng phải được phép dùng lại sau khi quay về. Bản lặp cần lưu thời điểm và dữ liệu hoàn tác tương ứng với lời gọi đệ quy.

## 16. Danh sách tự kiểm tra trước khi nộp

1. Độ sâu xấu nhất là logarithm, tuyến tính hay phụ thuộc hình dạng dữ liệu?
2. Mỗi khung gọi giữ những dữ liệu nào và có biến cục bộ lớn không?
3. Mọi lời gọi con có tiến tới cơ sở, và chu trình có được xử lý đúng không?
4. Lời giải có đang dựa vào tối ưu hóa đệ quy đuôi không được bảo đảm không?
5. Bản lặp cần giữ chỉ đỉnh, thứ tự hậu xử lý hay toàn bộ tiến độ của khung gọi?
6. Thời điểm đánh dấu, cộng kết quả và hoàn tác có tương ứng với thuật toán gốc không?
7. Có tham chiếu hoặc con trỏ nào bị dùng sau khi vùng chứa có thể cấp phát lại không?
8. Bộ nhớ động của cách lặp và kiểu số của kết quả có nằm trong giới hạn không?
9. Đã thử đúng cấu trúc tạo độ sâu hoặc số trạng thái chờ lớn nhất chưa?

Điều cần giữ khi chuyển đổi là ý nghĩa trạng thái và thứ tự các thao tác ảnh hưởng kết quả. Khi mô tả được rõ những gì một lời gọi phải nhớ, bạn có thể chọn cách lặp phù hợp mà vẫn giữ nguyên cơ sở chứng minh của thuật toán.