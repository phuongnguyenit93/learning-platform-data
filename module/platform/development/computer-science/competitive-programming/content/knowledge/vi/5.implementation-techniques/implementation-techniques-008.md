# Xử lý nhiều bộ kiểm thử và làm sạch trạng thái giữa các lần chạy

Một lời giải có thể đúng khi chạy riêng từng bộ dữ liệu nhưng sai khi ghép chúng vào cùng một đầu vào có nhiều test. Nguyên nhân thường là kết quả, mảng đánh dấu, danh sách cạnh hoặc hàng đợi của test trước vẫn ảnh hưởng đến test sau.

Trong lập trình thi đấu, cần xác định rõ vòng đời của dữ liệu: cái gì thuộc một test, cái gì được dùng chung và cái gì thực sự phải tích lũy giữa các test theo yêu cầu đề bài. Làm sạch trạng thái đúng cách vừa bảo đảm tính đúng vừa tránh chi phí khởi tạo quá lớn.

Sau bài học, bạn cần có khả năng:

- Chọn đúng kiểu đọc đầu vào: có số lượng test, đọc đến hết dữ liệu hoặc đọc đến dấu kết thúc.
- Tổ chức một hàm xử lý một test với trạng thái độc lập.
- Đặt lại đầy đủ mảng, bộ đếm, cấu trúc dữ liệu và kết quả trung gian.
- Dùng danh sách chỉ số đã chạm hoặc dấu thời gian khi miền giá trị lớn.
- Phân tích tổng độ phức tạp trên tất cả test và tạo ca kiểm thử phát hiện sự rò rỉ trạng thái.

## 1. Một test khác một lần khởi chạy chương trình

Nếu đầu vào bắt đầu bằng `T`, một tiến trình thường đọc và xử lý cả `T` test trong cùng lần chạy. Biến toàn cục và biến `static` không tự trở về giá trị ban đầu sau mỗi lần gọi hàm xử lý.

Ví dụ:

```cpp
long long answer = 0;

void solve_case() {
    int n;
    cin >> n;
    for (int i = 0; i < n; ++i) {
        long long x;
        cin >> x;
        answer += x;
    }
    cout << answer << '\n';
}
```

Nếu mỗi test yêu cầu tổng riêng của dãy, biến `answer` đang cộng dồn cả những test trước. Chạy riêng từng test có thể cho kết quả đúng, nhưng chạy hai test liên tiếp sẽ khác.

Cách sửa trực tiếp là để kết quả thuộc về test:

```cpp
void solve_case() {
    int n;
    cin >> n;
    long long answer = 0;
    for (int i = 0; i < n; ++i) {
        long long x;
        cin >> x;
        answer += x;
    }
    cout << answer << '\n';
}
```

Một biến cục bộ thông thường được khởi tạo tại mỗi lần thực hiện khai báo. Tuy nhiên, viết `long long answer;` không tự làm nó bằng `0`; phải khởi tạo giá trị trước khi đọc hoặc cộng vào nó.

## 2. Đọc đúng cấu trúc nhiều test

### 2.1. Đề cho số lượng test `T`

```cpp
int T;
cin >> T;
for (int case_id = 1; case_id <= T; ++case_id) {
    solve_case();
}
```

Mỗi lần `solve_case()` phải đọc đúng dữ liệu của một test. Không tự đọc thêm một biến `T` trong hàm nếu đó không phải cấu trúc lồng nhau do đề quy định.

Nếu đề yêu cầu nhãn như `Case #1:`, hãy in đúng mẫu đó. Nếu đề không yêu cầu, không tự thêm nhãn, thông báo hoặc dòng gỡ lỗi vào kết quả chuẩn.

### 2.2. Đọc đến hết dữ liệu

Nếu mỗi test bắt đầu bằng `n` và đề không cho `T`:

```cpp
int n;
while (cin >> n) {
    solve_with_size(n);
}
```

Điều kiện kiểm tra chính thao tác đọc đầu tiên của test. Không dùng `while (!cin.eof())` để dự đoán rằng còn một test: trạng thái hết dữ liệu chỉ được thiết lập sau một thao tác đọc không lấy được dữ liệu như yêu cầu, nên cách viết đó dễ xử lý lại giá trị cũ.

Các phần còn lại của test vẫn phải được đọc theo đúng định dạng. Trong bài thi, đầu vào hợp lệ được giả định theo đề; khi tự tạo dữ liệu, một test bị thiếu phần tử có thể làm bạn chẩn đoán nhầm lỗi thuật toán.

### 2.3. Đọc đến một dấu kết thúc

Nếu đề quy định `n = 0` là dấu kết thúc:

```cpp
int n;
while (cin >> n) {
    if (n == 0) break;
    solve_with_size(n);
}
```

Chỉ dùng quy ước này khi đề thực sự quy định. Nếu `n = 0` là một test hợp lệ, dùng nó làm dấu kết thúc sẽ bỏ mất dữ liệu.

Ba kiểu đọc trên là ba hợp đồng đầu vào khác nhau. Không nên kết hợp chúng theo thói quen từ một bài trước.

## 3. Phân loại trạng thái theo vòng đời

| Loại trạng thái | Ví dụ | Cách quản lý |
|---|---|---|
| Thuộc một test | Đáp án, khoảng cách, `visited`, danh sách kề, hàng đợi | Khởi tạo lại hoặc làm cho dữ liệu cũ không còn được đọc |
| Tiền xử lý dùng chung, chỉ đọc | Bảng số nguyên tố, giai thừa trong một miền cố định | Tính một lần nếu đúng với mọi test cần dùng |
| Biến điều phối | Số thứ tự test, mã thế hệ | Giữ xuyên test theo chủ đích |
| Tích lũy do đề yêu cầu | Tổng kết quả của tất cả test | Chỉ giữ nếu đặc tả yêu cầu tích lũy |

Không phải mọi biến sống lâu đều sai. Một bảng tiền xử lý dùng chung có thể tiết kiệm thời gian. Điều cần chứng minh là giá trị cũ có đúng với test hiện tại hay không.

Ví dụ, một bảng giai thừa theo modulo cố định có thể dùng chung. Nếu modulo thay đổi theo từng test, cùng một bảng giá trị không mặc nhiên còn hợp lệ.

### 3.1. Biến `static` trong hàm vẫn tồn tại qua các lần gọi

```cpp
void solve_case() {
    static int count = 0;
    // count khong tu tro ve 0 o lan goi tiep theo.
}
```

Vị trí khai báo trong hàm không làm biến `static` trở thành trạng thái độc lập của từng test. Tương tự, một bộ nhớ đệm toàn cục phải được xóa, gắn thêm thông tin test hoặc được chứng minh là dùng chung đúng cách.

### 3.2. Đặt lại phải đúng giá trị ban đầu, không chỉ xóa về không

- Tổng thường bắt đầu từ `0`.
- Cờ đã thăm thường bắt đầu từ `false`.
- Khoảng cách chưa đến được thường là `INF`.
- Kích thước tập hợp DSU ban đầu là `1`.
- Cha DSU ban đầu của `i` là chính `i`.
- Trạng thái không thể đạt của bài tối đa hóa có thể cần một biểu diễn riêng.

Một vòng `fill(..., 0)` không thay thế việc hiểu trạng thái cần được khởi tạo thành gì.

## 4. Cách dễ kiểm soát: để dữ liệu thuộc hàm xử lý test

Với dữ liệu có kích thước phụ thuộc đầu vào, tạo các cấu trúc cục bộ trong `solve_case()` thường giúp vòng đời rõ ràng:

```cpp
void solve_case() {
    int n;
    cin >> n;

    vector<long long> values(n);
    vector<char> visited(n, false);
    long long answer = 0;

    // Doc va xu ly dung mot test.
}
```

Khi hàm kết thúc, các đối tượng cục bộ này hết vòng đời. Lần gọi tiếp theo tạo các đối tượng mới với kích thước và giá trị khởi tạo của test mới.

Điều này không có nghĩa là hệ điều hành phải trả ngay toàn bộ bộ nhớ đã từng cấp phát về một mức cố định. Với phân tích thuật toán, điều quan trọng là không giữ các đối tượng dữ liệu của mọi test cùng lúc khi không cần.

Nếu muốn tái sử dụng cấu trúc toàn cục để giảm cấp phát, bạn vẫn có thể làm, nhưng phải quản lý đầy đủ miền được sử dụng và giá trị khởi tạo.

## 5. Ví dụ hoàn chỉnh: đếm thành phần liên thông qua nhiều test

### 5.1. Đề bài

Mỗi test cho một đồ thị vô hướng có `n` đỉnh, đánh số từ `1` đến `n`, và `m` cạnh. Cần in số thành phần liên thông của riêng đồ thị đó.

Giả sử:

- `1 ≤ T ≤ 10000`;
- `1 ≤ n ≤ 200000` trong mỗi test;
- `0 ≤ m ≤ 200000` trong mỗi test;
- Tổng `n` trên mọi test không vượt `200000`;
- Tổng `m` trên mọi test không vượt `200000`.

Các cạnh có đầu mút hợp lệ. Việc có cạnh trùng hoặc khuyên không làm thay đổi mục tiêu đếm thành phần; cách duyệt dưới đây vẫn xử lý được chúng.

### 5.2. Mã C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

void solve_case() {
    int n, m;
    cin >> n >> m;

    vector<vector<int>> graph(n);
    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        --u;
        --v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    vector<char> visited(n, false);
    vector<int> pending;
    int components = 0;

    for (int start = 0; start < n; ++start) {
        if (visited[start]) continue;
        ++components;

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
    }

    cout << components << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int T;
    cin >> T;
    while (T--) {
        solve_case();
    }
}
```

Các trạng thái `graph`, `visited`, `pending`, `components` đều thuộc một lần gọi. Mọi cạnh của test được đọc trước khi duyệt. Không có cạnh, cờ hoặc đỉnh đang chờ nào của test trước được dùng trong test hiện tại.

### 5.3. Vì sao không có ảnh hưởng chéo giữa các test?

Trước mỗi lần xử lý:

- `graph` có đúng `n` danh sách rỗng rồi chỉ được thêm cạnh của test hiện tại.
- Mọi phần tử `visited` bằng `false`.
- Ngăn xếp `pending` rỗng.
- Bộ đếm thành phần bằng `0`.

Đó chính là trạng thái ban đầu của một lần chạy riêng với cùng đồ thị. Vì thế hành vi trong test hiện tại không phụ thuộc dữ liệu của test trước.

Trong một test, mỗi lần gặp đỉnh chưa thăm, phép duyệt đánh dấu đúng một thành phần liên thông. Mỗi thành phần làm tăng bộ đếm một lần, nên kết quả đúng.

### 5.4. Độ phức tạp phải tính trên tổng dữ liệu

Mỗi test cần `O(n + m)` thời gian và `O(n + m)` bộ nhớ. Trên toàn bộ đầu vào, thời gian là:

```text
O(T + tổng n + tổng m)
```

Bộ nhớ cho việc xử lý lần lượt phụ thuộc test lớn nhất đang được xử lý, thay vì phải giữ tổng đồ thị của mọi test.

Giới hạn tổng cho phép đánh giá toàn bộ chương trình. Không nên lấy cận lớn nhất của `n`, `m` rồi mặc định rằng mọi test đều có đồng thời kích thước đó nếu đề đã ràng buộc tổng.

## 6. Đọc đủ một test trước khi kết thúc xử lý

Làm sạch trạng thái không chỉ liên quan bộ nhớ. Vị trí đang đọc trong luồng đầu vào cũng phải nằm đúng đầu test tiếp theo.

Giả sử mỗi test là một dãy và cần in `YES` nếu có phần tử bằng `0`. Cách viết sau sai với nhiều test:

```cpp
for (int i = 0; i < n; ++i) {
    int x;
    cin >> x;
    if (x == 0) {
        cout << "YES\n";
        return; // Cac phan tu con lai chua duoc doc.
    }
}
```

Với đầu vào:

```text
2
3
0 7 8
1
9
```

Sau khi đọc `0`, hàm kết thúc nhưng `7 8` vẫn nằm trong luồng. Lần gọi sau có thể đọc `7` như kích thước test tiếp theo, làm sai toàn bộ cấu trúc dữ liệu.

Có thể quyết định đáp án sớm về mặt logic nhưng vẫn đọc hết dữ liệu:

```cpp
bool has_zero = false;
for (int i = 0; i < n; ++i) {
    int x;
    cin >> x;
    if (x == 0) has_zero = true;
}
cout << (has_zero ? "YES\n" : "NO\n");
```

Nếu đã đọc toàn bộ test vào bộ nhớ rồi mới phát hiện kết quả đặc biệt, trả về sớm có thể hợp lệ. Khi đó vẫn phải bảo đảm các trạng thái dùng chung được đặt lại hoặc không còn ảnh hưởng.

## 7. Nếu tái sử dụng mảng và cấu trúc toàn cục

### 7.1. Dùng phép gán theo giá trị phần tử

Với một vector khoảng cách đã có kích thước đúng:

```cpp
fill(distance.begin(), distance.end(), INF);
```

Với vector cần đổi sang kích thước test hiện tại và khởi tạo lại:

```cpp
visited.assign(n, false);
```

`assign` tạo lại nội dung có đúng `n` phần tử theo giá trị yêu cầu. `fill` giữ nguyên kích thước và thay giá trị các phần tử trong khoảng.

Đừng nhầm với:

```cpp
visited.clear();
```

`clear()` làm số phần tử bằng `0`; nó không giữ `n` ô và đặt chúng về `false`. Nếu truy cập `visited[i]` sau đó mà chưa tạo lại phần tử, bạn có thể vượt ngoài vector.

### 7.2. Mảng danh sách kề có hai lớp

Với `vector<vector<int>> graph`, lệnh `graph.clear()` xóa các phần tử của vector ngoài. Muốn có lại `n` danh sách rỗng, có thể dùng:

```cpp
graph.assign(n, vector<int>());
```

Nếu giữ một số lượng danh sách cố định, có thể gọi `clear()` trên từng danh sách cần làm rỗng. Phải phân biệt xóa các cạnh trong một đỉnh với xóa cả tập các đỉnh khỏi vector ngoài.

`clear()` của một vector không bảo đảm giải phóng dung lượng đã dự trữ. Dữ liệu logic có thể đã sạch trong khi vùng chứa vẫn giữ dung lượng để dùng lại; hai vấn đề đó khác nhau.

### 7.3. Không dùng `memset` để gán tùy ý một số nguyên

`memset` điền theo byte, không gán một giá trị số nguyên cho từng phần tử theo nghĩa của `fill`. Chẳng hạn, điền byte có giá trị `1` không phải cách tổng quát để làm mọi phần tử `int` bằng `1`.

Khi cần các giá trị như `INF`, `1` hoặc một giá trị số nguyên cụ thể, dùng phép gán phần tử, `fill` hoặc `assign` để biểu đạt đúng ý nghĩa. Với `vector`, kích thước đối tượng vector cũng không phải kích thước vùng các phần tử mà nó quản lý.

### 7.4. Kiểm tra toàn bộ trạng thái liên quan

| Cấu trúc | Những phần cần xem lại |
|---|---|
| BFS, DFS | `visited`, khoảng cách, cha, hàng đợi hoặc ngăn xếp, bộ đếm |
| DSU | `parent[i] = i`, kích thước hoặc hạng ban đầu, số thành phần |
| Quy hoạch động | Giá trị cơ sở, trạng thái không thể đạt, cờ đã tính, dấu vết lựa chọn |
| Tìm kiếm quay lui | Tập đã dùng, đường đi hiện tại, đáp án, trạng thái hoàn tác |
| Xử lý chuỗi | Chuỗi kết quả, vị trí hiện tại, bộ đếm tần suất |
| Hàng đợi ưu tiên | Các phần tử cũ; cấu trúc có thể chưa rỗng nếu thuật toán dừng sớm |

Không phải thuật toán nào cũng dùng mọi mục. Hãy liệt kê đúng các biến mà test hiện tại có thể đọc trước khi được gán giá trị mới.

Một hàng đợi ưu tiên không có cùng giao diện làm sạch như mọi container khác. Có thể tạo nó cục bộ hoặc gán một đối tượng rỗng cùng kiểu, thay vì giả định cấu trúc nào cũng có hàm `clear()`.

## 8. Đặt lại theo miền truy cập, không theo một con số quen thuộc

Giả sử mảng `frequency[x]` được đánh chỉ số bằng **giá trị phần tử**, với `0 ≤ x ≤ 1000000`. Dãy hiện tại chỉ có `n = 2` phần tử nhưng cả hai đều có giá trị `500000`.

Vòng đặt lại `frequency[0..n)` không xóa ô `frequency[500000]`. Nếu test sau đọc lại giá trị đó, nó có thể thấy tần suất từ test trước.

Đây là lỗi nhầm hai miền:

- Vị trí phần tử thuộc `0..n - 1`.
- Giá trị dùng làm chỉ số thuộc `0..1000000`.

Ngược lại, nếu thuật toán chỉ đọc các ô có chỉ số đỉnh `0..n - 1`, việc đặt lại đúng miền đó trước khi xử lý test có thể hoàn toàn đủ; không bắt buộc xóa mọi ô trong một mảng lớn hơn đã cấp phát sẵn.

Quy tắc chính xác là:

> Mọi dữ liệu có thể được test hiện tại đọc phải được khởi tạo đúng cho test hiện tại, hoặc được chứng minh là dữ liệu dùng chung hợp lệ.

Dữ liệu cũ ở một ô chắc chắn không được đọc không tự gây sai. Tuy nhiên, nếu nó giữ các vùng nhớ động không cần thiết, còn phải xem xét riêng chi phí bộ nhớ.

## 9. Tối ưu reset bằng danh sách chỉ số đã chạm

Khi miền giá trị lớn nhưng mỗi test dùng ít giá trị, xóa toàn miền sau mỗi test có thể lãng phí.

Giả sử cần đếm số giá trị phân biệt, với `0 ≤ x ≤ U`. Có thể cấp phát `frequency` một lần và lưu các giá trị xuất hiện trong test hiện tại:

```cpp
vector<int> frequency(U + 1, 0);

for (int case_id = 1; case_id <= T; ++case_id) {
    int n;
    cin >> n;

    vector<int> touched;
    int distinct = 0;

    for (int i = 0; i < n; ++i) {
        int x;
        cin >> x;
        if (frequency[x] == 0) {
            touched.push_back(x);
            ++distinct;
        }
        ++frequency[x];
    }

    cout << distinct << '\n';

    for (int x : touched) {
        frequency[x] = 0;
    }
}
```

Trong thuật toán chỉ tăng tần suất này, mỗi giá trị được thêm vào `touched` đúng một lần trong test. Sau khi xử lý, xóa đúng các ô đó đưa mảng trở lại trạng thái sạch.

Nếu test có `d` giá trị phân biệt, chi phí đặt lại là `O(d)`, thay vì `O(U)`. Tổng chi phí gồm khởi tạo miền một lần và xử lý dữ liệu:

```text
O(U + T + tổng n)
```

Bộ nhớ gồm `O(U)` cho mảng tần suất và `O(d)` cho danh sách của một test.

### Những điều phải giữ đúng

- `x` phải nằm trong miền đã cấp phát.
- Mỗi test phải thực hiện bước đặt lại trước khi test sau đọc mảng.
- Nếu có nhánh trả về sớm, không được bỏ qua việc dọn các ô đã chạm.
- Nếu thuật toán có cả tăng và giảm tần suất về `0`, lập luận “mỗi giá trị chỉ được ghi vào danh sách một lần” cần được xét lại; có thể cần thêm cờ riêng.

Kỹ thuật này tối ưu chi phí đặt lại, nhưng tạo thêm một nghĩa vụ: danh sách phải ghi đủ mọi ô đã thay đổi mà cần phục hồi.

## 10. Tối ưu bằng dấu thời gian

Một cách khác là gắn mỗi ô với mã test mà dữ liệu của nó thuộc về. Với bài đếm giá trị phân biệt:

```cpp
vector<int> stamp(U + 1, 0);

for (int case_id = 1; case_id <= T; ++case_id) {
    int n;
    cin >> n;
    int distinct = 0;

    for (int i = 0; i < n; ++i) {
        int x;
        cin >> x;
        if (stamp[x] != case_id) {
            stamp[x] = case_id;
            ++distinct;
        }
    }

    cout << distinct << '\n';
}
```

Giả sử `T` nằm trong miền biểu diễn của `int`, như giới hạn `10000` đã dùng trong bài, các mã test từ `1` đến `T` không trùng giá trị khởi tạo `0`.

Một ô có dấu của test cũ được diễn giải như chưa xuất hiện trong test hiện tại. Không cần xóa vật lý mọi ô giữa hai test.

### 10.1. Khi cần lưu cả một giá trị

Nếu còn cần tần suất, có thể dùng cặp mảng `stamp` và `count`:

```cpp
if (stamp[x] != case_id) {
    stamp[x] = case_id;
    count[x] = 0;
}
++count[x];
```

Mọi lần đọc tần suất cũng phải tuân thủ cùng quy ước:

```cpp
int current_count = (stamp[x] == case_id ? count[x] : 0);
```

Chỉ gắn dấu khi ghi nhưng đọc trực tiếp `count[x]` ở chỗ khác vẫn có thể lấy dữ liệu cũ. Dấu thời gian phải là một phần của hợp đồng truy cập, không phải một thao tác phụ trang trí.

### 10.2. Mã thế hệ không được quay vòng vào dữ liệu cũ

Nếu chương trình dùng một bộ đếm thế hệ rất lâu, cần bảo đảm nó không vượt miền kiểu số hoặc quay về một giá trị còn tồn tại trong `stamp`. Với số test nhỏ đã biết, chọn kiểu đủ chứa là đơn giản nhất.

Nếu thật sự cần tái sử dụng mã, phải xóa toàn bộ dấu ở thời điểm thích hợp rồi bắt đầu lại từ một mã không trùng trạng thái ban đầu. Không nên dựa vào tràn số như một cơ chế làm sạch.

### 10.3. Dấu thời gian không phù hợp cho mọi trạng thái

Kỹ thuật này rất tiện cho các ô có thể truy cập độc lập bằng chỉ số. Nó không tự loại bỏ cạnh cũ trong danh sách kề hoặc phần tử cũ trong một hàng đợi nếu thuật toán vẫn đọc chúng mà không kiểm tra thế hệ.

Một ngăn xếp cục bộ rỗng có thể rõ ràng hơn việc gắn mã test cho từng phần tử đang chờ. Chọn kỹ thuật theo cách dữ liệu được sử dụng và giới hạn thực tế.

## 11. Chi phí làm sạch cũng thuộc độ phức tạp

Giả sử `T = 10000`, miền giá trị có cỡ `10⁶`, nhưng tổng số phần tử của mọi test không quá `200000`.

Xóa toàn miền trong mỗi test có thể tạo cỡ `10¹⁰` lần gán, dù thuật toán chính chỉ xử lý cỡ `200000` phần tử. Khi đó phần reset có thể áp đảo thời gian.

Các lựa chọn cần cân nhắc:

- Cấu trúc cục bộ theo kích thước thật của test.
- Danh sách ô đã chạm.
- Dấu thời gian.
- Nén tọa độ hoặc cấu trúc ánh xạ nếu miền giá trị quá lớn để cấp phát trực tiếp.

Không nhất thiết phải dùng kỹ thuật phức tạp nếu `U` nhỏ hoặc tổng chi phí xóa đã phù hợp. Ưu tiên cách đơn giản mà vẫn đáp ứng giới hạn.

Ngược lại, không được bỏ reset chỉ để giảm thời gian rồi để dữ liệu cũ ảnh hưởng đáp án. Phải thay bằng một cơ chế có cùng ý nghĩa khởi tạo và có chứng minh rõ ràng.

## 12. Bất biến độc lập giữa các test

Một cách kiểm tra thiết kế là phát biểu bất biến trước mỗi test:

> Mọi trạng thái mà test sắp chạy có thể đọc đều tương đương với trạng thái khi xử lý riêng test đó, ngoại trừ dữ liệu dùng chung đã được chứng minh hợp lệ và biến điều phối có chủ đích.

Ngoài bộ nhớ, còn cần:

- Luồng đầu vào đang ở đúng vị trí bắt đầu test.
- Kết quả của test trước đã được xuất đúng và không bị nối nhầm vào test hiện tại.
- Những biến tích lũy chỉ tồn tại khi đặc tả yêu cầu.

Có thể chứng minh theo số thứ tự test:

1. Trước test đầu, trạng thái được khởi tạo đúng.
2. Trong test, thuật toán đọc đúng dữ liệu, tính đúng kết quả và quản lý trạng thái đã thay đổi.
3. Khi kết thúc, trạng thái được hủy, đặt lại hoặc gắn thế hệ sao cho bất biến đúng trước test tiếp theo.

Với cấu trúc cục bộ, nhiều nghĩa vụ về vòng đời được thể hiện trực tiếp bằng phạm vi biến. Với tối ưu reset, cần nêu rõ vì sao mọi lần đọc vẫn thấy giá trị của đúng test.

## 13. Kiểm thử chuyên để phát hiện ảnh hưởng chéo

Một bộ test đơn lẻ không thể phát hiện mọi lỗi giữ trạng thái. Hãy tạo các chuỗi có chủ đích:

| Chuỗi kiểm thử | Mục đích |
|---|---|
| `A, A` | Chạy lại cùng dữ liệu phải cho cùng kết quả riêng |
| `A, B` rồi `B, A` | Kiểm tra kết quả phụ thuộc dữ liệu hay thứ tự test trước |
| Lớn, nhỏ, lớn | Phát hiện lỗi kích thước, cấp phát và phạm vi đặt lại |
| Nhiều cạnh, không có cạnh | Phát hiện danh sách cạnh cũ |
| Nhiều giá trị, một giá trị | Phát hiện tần suất hoặc đáp án tích lũy |
| Kết thúc logic sớm, test bình thường | Phát hiện dữ liệu chưa đọc hết hoặc container chưa dọn |
| Giá trị lớn nhưng `n` nhỏ | Phát hiện reset theo vị trí thay vì miền giá trị |

Các quan hệ này áp dụng khi các test được đề quy định độc lập. Nếu đề cố ý dùng kết quả test trước để giải mã đầu vào hoặc tích lũy trạng thái, không thể dùng tính độc lập như một giả thiết.

Khi có nhãn số thứ tự test, hãy so sánh phần kết quả tương ứng sau khi tính đến nhãn, thay vì đòi toàn bộ dòng phải giữ nguyên khi đổi thứ tự.

Với bài đếm thành phần, một chuỗi nhỏ hữu ích là:

```text
3
3 2
1 2
2 3
3 0
1 0
```

Kết quả phải là:

```text
1
3
1
```

Test thứ hai đặc biệt hữu ích: nếu cạnh của test đầu còn sót lại, nó có thể bị tính nhầm là một đồ thị liên thông.

## 14. Đọc kết quả chấm và khoanh vùng

Nếu mỗi test chạy riêng đều đúng nhưng ghép lại sai, hãy kiểm tra theo thứ tự:

1. Mỗi lời gọi có đọc đủ dữ liệu không?
2. Biến đáp án, cờ và bộ đếm có được khởi tạo lại không?
3. Cấu trúc chứa cạnh hoặc phần tử đang chờ có còn dữ liệu cũ không?
4. Miền reset có khớp miền chỉ số thực sự được đọc không?
5. Nhãn test, dòng trống và định dạng xuất có đúng yêu cầu không?

Nếu bị Time Limit Exceeded khi có nhiều test nhỏ, cần tính cả chi phí khởi tạo và xóa các mảng lớn. Nếu bị Runtime Error sau khi test đổi kích thước, hãy kiểm tra việc dùng `clear()` rồi tiếp tục truy cập theo chỉ số, hoặc dùng lại chỉ số của miền cũ.

Tên kết quả chấm chỉ giúp định hướng. Một lỗi dữ liệu đầu vào bị lệch sau khi trả về sớm có thể biểu hiện thành đáp án sai, truy cập ngoài biên hoặc chương trình chờ đọc, tùy cách mã sử dụng các giá trị đọc tiếp theo.

## 15. Bài tập tự luyện

### Bài 1 — Biến nào cần đặt lại?

Một chương trình nhiều test dùng `answer`, `visited`, `parent`, hàng đợi BFS, bảng số nguyên tố tính một lần và `case_id`. Mỗi test là một đồ thị độc lập, dùng cùng miền số nguyên tố.

Phân loại những trạng thái thuộc từng test và những trạng thái có thể giữ dùng chung. Với `parent`, hãy nêu rõ giá trị ban đầu tùy cách thuật toán biểu diễn “chưa có cha”.

### Bài 2 — Kết thúc quá sớm

Một test có `n = 3`, dãy `0 7 8`. Hàm phát hiện `0`, in kết quả rồi trả về ngay khi vừa đọc nó. Vì sao test tiếp theo có thể sai dù mọi biến đã được khởi tạo lại?

### Bài 3 — Miền đặt lại bị nhầm

Mảng tần suất đánh chỉ số bằng giá trị `x ≤ 10⁶`. Một test có `n = 2`, cả hai giá trị là `500000`. Sau test, chương trình chỉ xóa hai ô có chỉ số `0` và `1`.

Trạng thái nào còn sót lại? Đề xuất một cách reset có chi phí theo số giá trị thực sự xuất hiện.

### Bài 4 — `clear` và `fill`

Một vector `visited` có `n` phần tử. Bạn gọi `visited.clear()` rồi ngay lập tức đọc hoặc ghi `visited[0]` cho test mới. Vì sao sai? Khi nào nên dùng `assign`, khi nào có thể dùng `fill`?

### Bài 5 — Dấu thời gian chưa đầy đủ

Một chương trình kiểm tra dấu trước khi tăng `count[x]`, nhưng khi trả lời truy vấn lại đọc trực tiếp `count[y]` dù `y` chưa xuất hiện trong test hiện tại. Vì sao vẫn có thể dùng dữ liệu cũ? Viết biểu thức đọc đúng.

### Bài 6 — Phân tích tổng chi phí

Có `10000` test, tổng số phần tử chỉ `200000`. Mỗi test xóa một mảng cỡ `10⁶` ô. Thuật toán chính xử lý tuyến tính theo số phần tử. Phần nào có thể chiếm phần lớn thời gian và cần thay đổi cách quản lý ra sao?

## 16. Gợi ý tự đối chiếu

**Bài 1.** `answer`, `visited`, `parent` và hàng đợi BFS thường thuộc từng test. Bảng số nguyên tố có thể dùng chung nếu miền và ý nghĩa không đổi. `case_id` là biến điều phối giữ qua các test. `parent` có thể bắt đầu bằng `-1` nếu đó là dấu chưa có cha; nếu là DSU, mỗi `parent[i]` phải bắt đầu bằng `i`.

**Bài 2.** Các giá trị `7 8` chưa được tiêu thụ khỏi luồng. Lần đọc sau bắt đầu giữa test trước, nên khởi tạo lại biến trong bộ nhớ không sửa được cấu trúc đầu vào bị lệch. Cần đọc hết test dù đã biết đáp án.

**Bài 3.** Ô `frequency[500000]` vẫn có giá trị `2`. Có thể ghi `500000` vào danh sách `touched` khi tần suất chuyển từ `0` sang dương, rồi đặt lại đúng các ô trong danh sách sau test. Trong bài chỉ tăng tần suất, mỗi giá trị cần được ghi một lần.

**Bài 4.** `clear()` làm kích thước vector bằng `0`, nên không còn phần tử tại chỉ số `0`. Dùng `assign(n, false)` khi muốn tạo lại nội dung đúng kích thước `n`; dùng `fill(visited.begin(), visited.end(), false)` khi kích thước hiện tại đã đúng.

**Bài 5.** `count[y]` có thể thuộc test cũ. Đọc theo hợp đồng:

```cpp
int result = (stamp[y] == case_id ? count[y] : 0);
```

Nếu giá trị mặc định không phải `0`, phải thay bằng giá trị mặc định đúng của trạng thái đó.

**Bài 6.** Phần reset có thể tạo cỡ `10¹⁰` lần gán, lớn hơn nhiều so với phần xử lý dữ liệu thật. Có thể dùng cấu trúc theo kích thước test, danh sách ô đã chạm hoặc dấu thời gian, tùy cách truy cập và miền dữ liệu.

## 17. Danh sách tự kiểm tra trước khi nộp

1. Đã chọn đúng hợp đồng đọc nhiều test của đề chưa?
2. Mọi test có được đọc hết, kể cả khi biết đáp án sớm không?
3. Biến nào cục bộ, biến nào `static` hoặc toàn cục, biến nào cố ý dùng chung?
4. Mỗi trạng thái có được đặt về đúng giá trị ban đầu thay vì mặc định xóa về `0` không?
5. Mảng được reset theo đúng miền chỉ số thực sự được sử dụng chưa?
6. Container đã rỗng hoặc có nội dung mới đúng kích thước trước khi truy cập chưa?
7. Nếu dùng `touched` hoặc dấu thời gian, mọi lần ghi và đọc có tuân thủ hợp đồng không?
8. Tổng chi phí khởi tạo, xử lý và dọn dữ liệu có phù hợp giới hạn toàn bộ test không?
9. Đã thử lặp một test, đổi thứ tự test và chuỗi kích thước lớn–nhỏ–lớn chưa?

Xử lý nhiều test là một phần của tính đúng của chương trình. Khi vòng đời trạng thái và vị trí đọc đầu vào đều rõ ràng, mỗi test có thể được lập luận như một lần giải độc lập, đồng thời toàn bộ chương trình vẫn đáp ứng giới hạn thời gian và bộ nhớ.