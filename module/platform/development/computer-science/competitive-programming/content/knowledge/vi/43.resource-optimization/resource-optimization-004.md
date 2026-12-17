# Tiền cấp phát, tái sử dụng bộ đệm và lưu cạnh gọn

Trong lập trình thi đấu, một thuật toán có độ phức tạp đúng vẫn có thể vượt giới hạn nếu chương trình liên tục xin bộ nhớ, sao chép các mảng lớn hoặc giữ quá nhiều bản dữ liệu cùng lúc. Bài này tập trung vào ba cách kiểm soát phần chi phí đó:

- **Tiền cấp phát:** chuẩn bị sức chứa trước khi biết chắc sẽ thêm nhiều phần tử.
- **Tái sử dụng bộ đệm:** dùng lại vùng nhớ giữa các lượt xử lý thay vì tạo rồi hủy liên tục.
- **Lưu cạnh gọn:** biểu diễn đồ thị bằng các mảng phù hợp với cách thêm và duyệt cạnh.

Mục tiêu không phải thay thế việc chọn thuật toán. Giảm cấp phát không cứu được lời giải \(O(n^2)\) khi đề cần \(O(n\log n)\). Sau khi chọn đúng thuật toán, các kỹ thuật này giúp thời gian và bộ nhớ thực tế gần với dự toán hơn.

Các ví dụ dùng C++17, đỉnh đánh số từ \(0\) đến \(n-1\). Khi tính số byte, ta giả sử hệ thống chấm dùng số nguyên chỉ số 32 bit, tức 4 byte. Mã dùng kiểu `int`, vì vậy cần kiểm tra giả định này nếu làm việc trên môi trường khác.

## 1. Lập ngân sách trước khi tối ưu

### 1.1. Phân biệt số cạnh đầu vào và số cung được lưu

Gọi:

- \(n\): số đỉnh;
- \(m\): số cạnh trong dữ liệu đầu vào;
- \(E\): số bản ghi cạnh có hướng thật sự được lưu trong bộ nhớ.

Với đồ thị có hướng, thường \(E=m\). Với đồ thị vô hướng lưu cả hai chiều, \(E=2m\). Cạnh khuyên của đồ thị vô hướng cũng tạo hai bản ghi nếu cài đặt luôn thêm hai chiều.

Nhầm \(m\) với \(E\) dễ làm thiếu một nửa sức chứa hoặc đánh giá sai bộ nhớ.

### 1.2. Tính cả dữ liệu phụ và đỉnh bộ nhớ

Bộ nhớ chương trình không chỉ có danh sách cạnh. Nó có thể gồm:

- mảng khoảng cách, cha, bậc hoặc đánh dấu;
- hàng đợi hay ngăn xếp;
- cạnh đầu vào còn được giữ để dựng cấu trúc khác;
- vùng tạm dùng khi sắp xếp hoặc chuyển đổi;
- sức chứa chưa dùng của các `vector`;
- ngăn xếp lời gọi, bộ đệm nhập xuất và chi phí quản lý cấp phát.

Ví dụ, BFS dùng danh sách cạnh kiểu `head/to/next` cần xấp xỉ:

\[
4n + 4E + 4E + 4n + 4n = 12n + 8E
\]

byte dữ liệu cho `head`, `to`, `next`, `dist` và hàng đợi kích thước \(n\).

Với \(n=200\,000\), \(m=500\,000\), đồ thị vô hướng có \(E=1\,000\,000\), lượng dữ liệu này là \(10\,400\,000\) byte, khoảng \(9{,}92\) MiB. Đây **chưa phải** số đo toàn bộ tiến trình và cũng chưa tính phần sức chứa dư.

Quy ước:

\[
1\text{ MiB}=1\,048\,576\text{ byte}.
\]

Nếu giới hạn là 64 MiB, không nên thiết kế phần mảng vừa khít 64 MiB rồi bỏ qua mọi thành phần khác.

**Đỉnh bộ nhớ** là lượng bộ nhớ lớn nhất cùng tồn tại ở một thời điểm. Một biểu diễn cuối cùng nhỏ vẫn có thể vượt giới hạn trong lúc xây dựng nếu còn giữ cả đầu vào, cấu trúc cũ và bộ đệm chuyển đổi.

## 2. Tiền cấp phát đúng với `vector`

### 2.1. `size` và `capacity` không giống nhau

- `size()` là số phần tử hiện đang thuộc `vector`.
- `capacity()` là số phần tử có thể chứa trước khi phải cấp phát lại.

Ví dụ:

~~~cpp
std::vector<int> a;
a.reserve(1000);       // size vẫn bằng 0, capacity ít nhất 1000
a.push_back(7);        // size bằng 1
a.resize(1000);        // size bằng 1000; các phần tử int mới bằng 0
~~~

Sau `reserve(1000)`, lệnh `a[0] = 7` vẫn sai vì chưa có phần tử nào ở vị trí 0. `operator[]` yêu cầu chỉ số nhỏ hơn `size()`, không phải nhỏ hơn `capacity()`.

Có hai mẫu sử dụng đúng:

~~~cpp
// Chưa có phần tử, sẽ thêm tuần tự.
std::vector<int> result;
result.reserve(n);
for (int i = 0; i < n; ++i) {
    result.push_back(i);
}

// Đã có n phần tử, sẽ ghi theo chỉ số.
std::vector<int> buffer(n);
for (int i = 0; i < n; ++i) {
    buffer[i] = i;
}
~~~

Không kết hợp `resize(n)` rồi `push_back` thêm \(n\) phần tử nếu mục tiêu chỉ là một mảng dài \(n\). Khi đó mảng sẽ có \(2n\) phần tử, gồm cả \(n\) phần tử ban đầu.

### 2.2. Vì sao cấp phát trước có ích?

Khi vượt sức chứa, `vector` phải xin một vùng lớn hơn, chuyển các phần tử sang đó rồi giải phóng vùng cũ. Hệ số tăng trưởng là chi tiết của thư viện, không nên giả định luôn bằng 2.

Với các phần tử đơn giản như `int`, `push_back` thông thường có chi phí khấu hao \(O(1)\). Do đó:

- Không `reserve` không có nghĩa mọi lời giải dùng `vector` sẽ thành \(O(n^2)\).
- `reserve` vẫn hữu ích vì giảm số lần cấp phát, chuyển dữ liệu và dao động thời gian.
- Trong lúc cấp phát lại, vùng cũ và vùng mới có thể cùng tồn tại, làm tăng đỉnh bộ nhớ.
- Dữ liệu đủ sức chứa sẽ không bị cấp phát lại chỉ vì thêm phần tử trong giới hạn đó.

Nếu biết có \(E\) cung:

~~~cpp
std::vector<int> to;
std::vector<int> next;
to.reserve(E);
next.reserve(E);
~~~

Nếu nhiều test dùng lại hai mảng này, chỉ cần tăng sức chứa khi cần. `reserve(k)` không làm giảm sức chứa đang có khi `k <= capacity()`.

### 2.3. Một kiểu “tối ưu” có thể làm chậm hơn

Tránh:

~~~cpp
for (int x : input) {
    a.reserve(a.size() + 1);
    a.push_back(x);
}
~~~

Việc yêu cầu sức chứa sát từng lần thêm có thể phá lợi thế tăng trưởng hình học. Nếu mỗi lần đều phải cấp phát lại, tổng số phần tử phải chuyển có thể là:

\[
1+2+\cdots+n=O(n^2).
\]

Hãy `reserve` một lần theo cận đã biết, hoặc để `vector` tự tăng trưởng khi chưa biết cận hợp lý.

### 2.4. Cấp phát lại có thể làm hỏng tham chiếu

~~~cpp
std::vector<int> a = {10, 20};
int* p = &a[0];
a.push_back(30);  // có thể cấp phát lại
// Không được dùng p nếu lần thêm trên đã cấp phát lại.
~~~

Con trỏ, tham chiếu và iterator đến phần tử cũ bị mất hiệu lực khi `vector` cấp phát lại. Một lời giải đồ thị không nên giữ địa chỉ phần tử cạnh rồi tiếp tục thêm cạnh mà chưa kiểm soát sức chứa.

Dùng **chỉ số cạnh** thường an toàn và đơn giản hơn dùng con trỏ. Tuy nhiên, chỉ số cũng không còn trỏ đến cùng phần tử nếu chương trình chèn, xóa hoặc sắp xếp làm thay đổi vị trí phần tử.

## 3. Tái sử dụng bộ đệm giữa các test

### 3.1. Tách vòng đời vùng nhớ khỏi vòng đời dữ liệu

Một test kết thúc không nhất thiết phải trả bộ nhớ cho hệ điều hành. Có thể giữ vùng nhớ, nhưng phải đặt lại trạng thái logic.

~~~cpp
std::vector<int> values;

for (int tc = 0; tc < testCount; ++tc) {
    int n;
    std::cin >> n;

    values.clear();    // bỏ các phần tử cũ, giữ capacity
    values.reserve(n);

    for (int i = 0; i < n; ++i) {
        int x;
        std::cin >> x;
        values.push_back(x);
    }

    // Xử lý values của riêng test hiện tại.
}
~~~

Với `vector<int>`, `clear()` không cần ghi số 0 vào toàn bộ vùng nhớ, nhưng `size()` trở về 0. Sau đó không được truy cập phần tử cũ bằng chỉ số. Với kiểu phần tử có hàm hủy không tầm thường, việc xóa phần tử vẫn có thể tốn thời gian đáng kể.

Đối với mảng ghi theo chỉ số:

~~~cpp
dist.resize(n);
std::fill(dist.begin(), dist.end(), -1);
~~~

Chỉ `resize(n)` là chưa đủ để xóa trạng thái cũ:

- Nếu kích thước không đổi, các giá trị cũ vẫn còn.
- Nếu kích thước tăng, chỉ phần mới được khởi tạo.
- Nếu thu nhỏ rồi tăng lại, không thể dùng quy tắc đó thay cho việc đặt lại toàn bộ phạm vi cần dùng.

### 3.2. Giữ sức chứa có cái giá của nó

Giả sử test đầu có rất nhiều cạnh, còn các test sau rất nhỏ. Sau `clear()`, mảng cạnh vẫn giữ sức chứa lớn của test đầu. Đây là hành vi mong muốn nếu cần tránh cấp phát lại, nhưng không có nghĩa bộ nhớ giảm theo kích thước test hiện tại.

Với nhiều bộ đệm, cần tính tổng sức chứa lớn nhất từng bộ đệm đã giữ. Nếu test A có nhiều đỉnh, test B có nhiều cạnh, vùng nhớ giữ lại có thể phản ánh cả hai đỉnh cao đó, dù chúng thuộc hai test khác nhau.

`shrink_to_fit()` chỉ là yêu cầu thu gọn, không bảo đảm thư viện sẽ thực hiện. Gọi nó mỗi test còn có thể làm phát sinh cấp phát và sao chép không cần thiết.

Nếu thật sự muốn bỏ vùng chứa của một `vector` dùng bộ cấp phát mặc định:

~~~cpp
std::vector<int>().swap(values);
~~~

Cách này làm vùng lưu trữ cũ được giải phóng khi đối tượng tạm bị hủy. Tuy nhiên, bộ cấp phát có thể giữ lại các trang nhớ, nên số đo bộ nhớ tiến trình không nhất thiết giảm ngay. Chỉ giải phóng có chủ đích khi lợi ích về đỉnh bộ nhớ lớn hơn chi phí phải cấp phát lại.

### 3.3. Chỉ đặt lại những vị trí đã chạm

Với mảng tần suất miền giá trị rất lớn nhưng mỗi test chỉ chạm một phần nhỏ, có thể giữ danh sách chỉ số đã dùng:

~~~cpp
std::vector<int> freq(maxValue + 1, 0);
std::vector<int> touched;

// Trong một test: chỉ tăng tần suất.
for (int x : values) {
    if (freq[x] == 0) touched.push_back(x);
    ++freq[x];
}

// Sau khi hoàn thành test.
for (int x : touched) {
    freq[x] = 0;
}
touched.clear();
~~~

Nếu có \(k\) giá trị phân biệt, bước dọn dẹp là \(O(k)\), thay vì \(O(\text{maxValue})\).

Mẫu này dựa vào giả định tần suất chỉ tăng trong lúc xử lý. Nếu có cả giảm về 0 rồi tăng lại, cùng một chỉ số có thể được thêm nhiều lần vào `touched`. Khi đó cần một mảng đánh dấu riêng nếu muốn danh sách không trùng.

Một lựa chọn khác là **dấu phiên**: giữ `stamp[x]` và số hiệu lượt xử lý. Giá trị ở `x` chỉ hợp lệ khi `stamp[x]` khớp lượt hiện tại. Cách này tránh xóa cả miền mỗi lượt, nhưng cần thêm một mảng dấu và phải xử lý trường hợp bộ đếm phiên sắp tràn bằng cách đặt lại các dấu an toàn.

Không nên áp dụng đặt lại thưa cho mọi bài. Nếu đã phải đọc hoặc xuất \(n\) giá trị mỗi test, việc `fill` \(O(n)\) thường đơn giản và phù hợp. Hơn nữa, truy cập thưa có thể kém thân thiện với bộ nhớ đệm CPU hơn một lượt quét liên tục.

## 4. Chọn cách lưu cạnh theo tác vụ

Ba biểu diễn dưới đây đều hỗ trợ duyệt danh sách kề trong tổng thời gian \(O(n+E)\), nhưng khác nhau về cấp phát và dữ liệu phụ.

### 4.1. `vector<vector<int>>`: dễ viết, có nhiều vùng cấp phát

~~~cpp
std::vector<std::vector<int>> adj(n);
for (auto [u, v] : edges) {
    adj[u].push_back(v);
}
~~~

Mỗi đỉnh sở hữu một `vector`. Mẫu này thuận tiện để thêm cạnh, sắp xếp hàng xóm hoặc xóa cạnh trùng theo từng đỉnh. Tuy nhiên:

- Có \(n\) đối tượng `vector`, kể cả những đỉnh cô lập.
- Nhiều đỉnh có cạnh sẽ tạo nhiều vùng cấp phát riêng.
- Sức chứa từng danh sách có thể lớn hơn số cạnh thật.
- Các danh sách không nhất thiết nằm gần nhau trong bộ nhớ.

Nếu đã biết bậc của từng đỉnh, có thể giảm cấp phát lại:

~~~cpp
for (int u = 0; u < n; ++u) {
    adj[u].reserve(degree[u]);
}
~~~

Muốn biết `degree` trước khi thêm cạnh thường cần giữ đầu vào hoặc đọc được hai lượt. Phải tính thêm bộ nhớ hoặc điều kiện đó, không coi là miễn phí.

### 4.2. `head/to/next`: thêm một lượt, vùng chứa phẳng

Mỗi đỉnh có một chỉ số cạnh đầu tiên:

- `head[u]`: chỉ số cạnh đầu của đỉnh `u`, bằng `-1` nếu rỗng;
- `to[e]`: đỉnh đích của cạnh có chỉ số `e`;
- `next[e]`: cạnh tiếp theo cùng đỉnh nguồn, hoặc `-1`.

Thêm cung \(u \to v\):

~~~cpp
int e = static_cast<int>(to.size());
to.push_back(v);
next.push_back(head[u]);
head[u] = e;
~~~

Duyệt các cung ra từ `u`:

~~~cpp
for (int e = head[u]; e != -1; e = next[e]) {
    int v = to[e];
    // Xử lý cung u -> v.
}
~~~

Ví dụ, lần lượt thêm \(0\to1\), \(0\to2\), \(2\to3\):

| Chỉ số cạnh `e` | `to[e]` | `next[e]` |
|---|---:|---:|
| 0 | 1 | -1 |
| 1 | 2 | 0 |
| 2 | 3 | -1 |

Khi đó `head = [1, -1, 2, -1]`. Duyệt từ đỉnh 0 sẽ gặp đỉnh 2 trước rồi đỉnh 1. Đây là thứ tự ngược với lúc thêm các cung của cùng đỉnh.

Ưu điểm:

- Đọc đến đâu thêm đến đó, không cần giữ thêm bản sao các cạnh đầu vào.
- Có thể dự trù sức chứa theo \(E\).
- Chỉ có vài mảng lớn, không cần cấp phát cho từng đỉnh.

Đổi lại:

- Tốn một chỉ số `next` cho mỗi cung.
- Các cung cùng đỉnh không nhất thiết liên tiếp trong mảng.
- Thứ tự duyệt mặc định là ngược thứ tự thêm; điều này quan trọng nếu đề yêu cầu thứ tự đặc biệt.
- Xóa hoặc sắp xếp riêng danh sách kề không thuận tiện bằng `vector<vector<int>>`.

Không được giữ `head[u]` từ test trước sau khi đã xóa mảng cạnh. Đó là chỉ số vào dữ liệu cũ, có thể dẫn đến truy cập ngoài phạm vi hoặc liên kết sai.

### 4.3. CSR: đoạn liên tiếp cho từng đỉnh

CSR, viết tắt của *Compressed Sparse Row*, dùng:

- `offset` dài \(n+1\);
- `to` dài \(E\).

Các đỉnh kề của `u` nằm trong đoạn nửa mở:

\[
[\text{offset}[u],\,\text{offset}[u+1]).
\]

~~~cpp
for (int e = offset[u]; e < offset[u + 1]; ++e) {
    int v = to[e];
    // Xử lý cung u -> v.
}
~~~

Một đỉnh không có cạnh sẽ có `offset[u] == offset[u + 1]`. Giá trị `offset[n]` bằng tổng số cung \(E\).

CSR bỏ được mảng `next`, đồng thời đặt các cung của cùng đỉnh liên tiếp. Nó phù hợp với đồ thị **tĩnh**: xây xong rồi duyệt một hoặc nhiều lần. Thêm một cạnh mới sau khi dựng xong không còn là một phép `push_back` đơn giản.

#### Dựng CSR bằng đếm bậc và tổng tiền tố

Đoạn dưới giả sử:

- `edgeFrom` và `edgeTo` chứa \(m\) cạnh đầu vào, chỉ số đỉnh đã đổi sang 0-based;
- `undirected` cho biết có cần lưu cả hai chiều;
- \(n\), \(m\), \(E\) và mọi chỉ số đều nằm trong miền của `int`.

~~~cpp
std::vector<int> offset(n + 1, 0);

// Đếm số cung ra, dời một vị trí để tạo biên đoạn.
for (int i = 0; i < m; ++i) {
    ++offset[edgeFrom[i] + 1];
    if (undirected) ++offset[edgeTo[i] + 1];
}

// Tổng tiền tố biến bậc thành biên các đoạn.
for (int u = 1; u <= n; ++u) {
    offset[u] += offset[u - 1];
}

std::vector<int> to(offset[n]);
std::vector<int> cursor(offset.begin(), offset.end() - 1);

// Mỗi cursor[u] trỏ vào ô trống tiếp theo trong đoạn của u.
for (int i = 0; i < m; ++i) {
    int u = edgeFrom[i];
    int v = edgeTo[i];
    to[cursor[u]++] = v;
    if (undirected) to[cursor[v]++] = u;
}
~~~

Không dùng trực tiếp `offset[u]++` để điền cạnh nếu còn cần các biên đoạn ban đầu để duyệt. Mảng `cursor` giúp giữ `offset` nguyên vẹn.

Việc dựng mất \(O(n+E)\) thời gian. Cấu trúc cuối nhỏ, nhưng lúc dựng còn có:

- hai mảng đầu vào tổng cộng \(2m\) số nguyên;
- mảng `cursor` dài \(n\);
- `offset` và `to` cuối cùng.

Nếu không thể đọc lại đầu vào, cần tính phần tạm đó vào đỉnh bộ nhớ. `edgeFrom.clear()` và `edgeTo.clear()` không trả lại sức chứa. Có thể đặt vùng dựng trong một phạm vi riêng để dữ liệu tạm bị hủy trước khi chạy thuật toán chính; điều này vẫn không xóa được đỉnh bộ nhớ đã xuất hiện trong lúc dựng.

### 4.4. So sánh bộ nhớ một cách trung thực

Với chỉ số 4 byte, chưa tính sức chứa dư và bộ cấp phát:

| Biểu diễn | Dữ liệu lưu cạnh và đầu danh sách |
|---|---|
| `vector<vector<int>>` | \(n \cdot \text{sizeof(vector<int>)} + 4E\) byte tối thiểu cho phần chứa cạnh |
| `head/to/next` | \(4n + 8E\) byte |
| CSR | \(4(n+1) + 4E\) byte |

`sizeof(vector<int>)` phụ thuộc thư viện và nền tảng. Trên nhiều môi trường 64 bit, giá trị thường gặp là 24 byte, nhưng không được coi đó là hằng số của chuẩn C++.

Với \(n=200\,000\), \(E=1\,000\,000\), nếu kích thước mỗi đối tượng `vector` là 24 byte:

- `vector<vector<int>>`: khoảng 8,8 triệu byte khi sức chứa cạnh khớp hoàn toàn, chưa tính chi phí các vùng cấp phát.
- `head/to/next`: 8,8 triệu byte dữ liệu.
- CSR: 4.800.004 byte dữ liệu cuối cùng.

Vì có `next`, cấu trúc phẳng `head/to/next` **không luôn ít byte hơn** danh sách kề dạng nhiều `vector`. Lợi thế chính của nó là cấp phát đơn giản và khả năng xây trực tiếp một lượt. CSR mới loại bỏ được cả chi phí đối tượng theo đỉnh lẫn liên kết `next` theo cung.

Nếu cạnh có trọng số, phải cộng bộ nhớ cho trọng số trên **mỗi cung**. Với trọng số 64 bit, một mảng riêng dài \(E\) cần thêm \(8E\) byte. Nếu dùng `struct`, lấy `sizeof` của cấu trúc vì phần đệm căn chỉnh có thể làm kích thước lớn hơn tổng kích thước các trường.

## 5. Ví dụ hoàn chỉnh: BFS nhiều test, không cấp phát theo từng cạnh

### 5.1. Bài toán minh họa

Có \(T\) đồ thị vô hướng không trọng số. Với mỗi đồ thị:

- \(1 \le n \le 200\,000\);
- \(0 \le m \le 500\,000\);
- mỗi cạnh nối hai đỉnh có nhãn từ 1 đến \(n\);
- cạnh lặp và cạnh khuyên được phép.

In khoảng cách ngắn nhất từ đỉnh 1 đến mọi đỉnh theo thứ tự nhãn. Đỉnh không tới được có khoảng cách `-1`.

Đầu vào gồm \(T\), sau đó với mỗi test là \(n\), \(m\) và \(m\) dòng cạnh. Ví dụ:

~~~text
3
5 4
1 2
1 3
2 4
4 5
4 1
2 3
1 0
~~~

Đầu ra:

~~~text
0 1 1 2 3
0 -1 -1 -1
0
~~~

Test thứ hai cố tình không nối đỉnh 1 với cạnh nào. Nó kiểm tra việc chương trình có để sót liên kết hoặc khoảng cách từ test trước hay không.

### 5.2. Cài đặt C++17

Các đối tượng chứa bộ đệm được khai báo ngoài vòng lặp test. Mỗi test đặt lại nội dung logic, nhưng vẫn dùng lại sức chứa nếu đủ.

~~~cpp
#include <algorithm>
#include <cstddef>
#include <iostream>
#include <vector>

struct FlatGraph {
    std::vector<int> head;
    std::vector<int> to;
    std::vector<int> next;

    void reset(int n, std::size_t arcCount) {
        head.resize(n);
        std::fill(head.begin(), head.end(), -1);

        to.clear();
        next.clear();
        to.reserve(arcCount);
        next.reserve(arcCount);
    }

    void addArc(int u, int v) {
        // Các ràng buộc bảo đảm tổng số cung vừa trong int.
        int e = static_cast<int>(to.size());
        to.push_back(v);
        next.push_back(head[u]);
        head[u] = e;
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int T;
    if (!(std::cin >> T)) return 0;

    FlatGraph graph;
    std::vector<int> dist;
    std::vector<int> queueBuffer;

    while (T--) {
        int n, m;
        std::cin >> n >> m;

        // Nhân sau khi chuyển sang size_t.
        std::size_t arcCount = static_cast<std::size_t>(m) * 2;
        graph.reset(n, arcCount);

        for (int i = 0; i < m; ++i) {
            int u, v;
            std::cin >> u >> v;
            --u;
            --v;
            graph.addArc(u, v);
            graph.addArc(v, u);
        }

        dist.resize(n);
        std::fill(dist.begin(), dist.end(), -1);
        queueBuffer.resize(n);

        int front = 0;
        int back = 0;

        dist[0] = 0;
        queueBuffer[back++] = 0;

        while (front < back) {
            int u = queueBuffer[front++];

            for (int e = graph.head[u]; e != -1; e = graph.next[e]) {
                int v = graph.to[e];
                if (dist[v] != -1) continue;

                // Đánh dấu ngay khi đưa vào hàng đợi.
                dist[v] = dist[u] + 1;
                queueBuffer[back++] = v;
            }
        }

        for (int u = 0; u < n; ++u) {
            if (u != 0) std::cout << ' ';
            std::cout << dist[u];
        }
        std::cout << '\n';
    }
}
~~~

### 5.3. Vì sao các bộ đệm có kích thước này?

**Hai mảng cạnh:** đồ thị vô hướng lưu \(2m\) cung. Sau khi `reserve(2m)`, việc thêm đúng \(2m\) cung không làm hai mảng cấp phát lại trong vòng đọc cạnh.

**Mảng đầu danh sách:** mọi phần tử `head` của test hiện tại được đặt về `-1`. Nếu chỉ xóa `to` và `next`, những chỉ số cũ trong `head` sẽ không còn hợp lệ.

**Mảng khoảng cách:** mọi đỉnh bắt đầu bằng `-1`. Đỉnh nguồn được gán 0 trước khi đưa vào hàng đợi.

**Hàng đợi:** mỗi đỉnh được đưa vào tối đa một lần vì được đánh dấu ngay khi thêm. Do đó mảng dài \(n\) là đủ. Không cần xóa nội dung cũ của `queueBuffer`: `front` và `back` trở về 0, chỉ đoạn đã ghi trong test hiện tại được đọc.

Nếu chỉ đánh dấu khi lấy đỉnh ra khỏi hàng đợi, nhiều đỉnh trước đó có thể cùng thêm một đỉnh chưa đánh dấu. Khi ấy hàng đợi có thể chứa bản sao và lập luận “dài \(n\) là đủ” không còn đúng với cài đặt đó.

Việc `resize(n)` có thể khởi tạo các ô mới khi bộ đệm tăng kích thước. Mẫu này kiểm soát vùng chứa và số lần cấp phát, không tuyên bố loại bỏ mọi lần ghi bộ nhớ.

### 5.4. Tính đúng và độ phức tạp

BFS xử lý các đỉnh theo thứ tự không giảm của khoảng cách tính bằng số cạnh. Khi lần đầu phát hiện `v` từ `u`, chưa có đường ngắn hơn đi đến `v`, nên `dist[v] = dist[u] + 1` là khoảng cách ngắn nhất.

Lưu cạnh theo thứ tự ngược không làm thay đổi khoảng cách BFS. Nó chỉ có thể thay đổi thứ tự xử lý giữa các đỉnh cùng lớp hoặc cây cha nếu có lưu cha.

Mỗi đỉnh được thêm vào hàng đợi tối đa một lần. Mỗi cung của phần đồ thị tới được được xét một lần. Kể cả đọc đầu vào và khởi tạo, mỗi test cần \(O(n+m)\) thời gian.

Bộ dữ liệu cần lưu là \(O(n+m)\). Với nhiều test, các `vector` giữ sức chứa đã cấp phát; dự toán bộ nhớ thực tế phải dựa vào tổng `capacity()` đang giữ, không chỉ `size()` của test hiện tại.

## 6. Những lỗi tối ưu thường gây WA, RE hoặc MLE

| Cách làm | Vấn đề | Sửa đúng |
|---|---|---|
| `reserve(n)` rồi ghi `a[i]` | Chưa có phần tử, truy cập sai phạm vi | `resize(n)` nếu ghi theo chỉ số |
| `resize(n)` rồi thêm \(n\) lần | Kích thước thành \(2n\) | Chọn ghi theo chỉ số hoặc `push_back` |
| Chỉ dành chỗ \(m\) cho đồ thị vô hướng | Có \(2m\) cung cần lưu | Tính số bản ghi thực tế \(E\) |
| Xóa cạnh nhưng không xóa `head` | Liên kết tới dữ liệu cũ | Đặt `head` hiện tại về `-1` |
| Chỉ `resize` mảng đánh dấu | Giá trị cũ còn tồn tại | `fill`, đặt lại thưa hoặc dùng dấu phiên |
| Giữ con trỏ vào mảng đang tăng | Cấp phát lại làm con trỏ mất hiệu lực | Dùng chỉ số hoặc cố định sức chứa trước |
| Dùng `int` cho mọi phép tính dung lượng | Tràn trước khi đổi sang kiểu lớn | Ép kiểu trước phép nhân và kiểm tra miền |
| Giữ cả cạnh đầu vào và biểu diễn mới | Đỉnh bộ nhớ lớn hơn dự kiến | Lập lịch vòng đời bộ đệm, chọn cách dựng phù hợp |
| Thu gọn bộ nhớ sau mọi test | Cấp phát và chuyển dữ liệu lặp lại | Giữ bộ đệm, chỉ thu gọn có chủ đích |
| Ép chỉ số sang kiểu quá nhỏ | Không biểu diễn được mọi đỉnh/cạnh | Chọn kiểu theo cận, kể cả giá trị lính canh |

Phép tính `static_cast<size_t>(2 * m)` vẫn có thể sai nếu `2 * m` đã tràn trong kiểu `int`. Phải chuyển kiểu **trước** phép nhân. Đồng thời, việc mảng cấp phát bằng `size_t` không làm các chỉ số `int` bên trong tự nhiên có miền lớn hơn. Nếu \(E\) không vừa kiểu chỉ số, cần đổi cả kiểu chỉ số cạnh và cách biểu diễn giá trị không hợp lệ.

Trong mã minh họa, \(2m \le 1\,000\,000\), nên chỉ số cạnh và khoảng cách đều vừa trong `int`.

## 7. Kiểm tra và đo lường có mục tiêu

Trước khi kết luận rằng cấp phát là nút thắt, kiểm tra bằng cùng một thuật toán và cùng bộ dữ liệu:

1. **Nhiều test nhỏ:** dễ bộc lộ chi phí tạo, hủy các vùng chứa.
2. **Một test lớn:** kiểm tra sức chứa, thời gian đọc cạnh và bộ nhớ đỉnh.
3. **Lớn rồi nhỏ rồi lớn:** tìm lỗi đặt lại dữ liệu và quan sát việc tái sử dụng.
4. **Nhiều đỉnh cô lập:** thấy chi phí theo đỉnh và lỗi quên `head = -1`.
5. **Một đỉnh có bậc rất lớn:** kiểm tra tăng trưởng danh sách kề.
6. **Cạnh lặp, cạnh khuyên:** xác nhận số cung và điều kiện đưa vào hàng đợi.
7. **Đồ thị dạng đường dài:** nếu dùng DFS đệ quy, phải tính cả nguy cơ tràn ngăn xếp; lưu cạnh gọn không giải quyết được lỗi đó.

Đo tổng thời gian có thể chưa chỉ ra nguyên nhân. Nên phân biệt phần đọc dữ liệu, dựng đồ thị và chạy thuật toán khi thực sự cần tìm nút thắt. Không in nhật ký trong vòng lặp nóng lúc so sánh tốc độ.

Có thể dự toán phần vùng chứa của `vector<int>` bằng:

~~~cpp
std::size_t bytes = a.capacity() * sizeof(int);
~~~

Đây chỉ là kích thước vùng chứa phần tử, không phải toàn bộ bộ nhớ tiến trình. Không suy ra MLE chỉ từ tổng `size()`, cũng không coi một lần chạy nhanh hơn rất ít là bằng chứng chắc chắn của tối ưu.

## 8. Quy tắc lựa chọn nhanh

- **Biết trước số phần tử:** `reserve` cho luồng thêm tuần tự; `resize` cho mảng ghi theo chỉ số.
- **Nhiều test cùng kiểu xử lý:** đặt bộ đệm ngoài vòng lặp, đặt lại trạng thái logic mỗi test.
- **Miền chỉ số rất lớn nhưng dùng thưa:** cân nhắc danh sách đã chạm hoặc dấu phiên, rồi tính cả bộ nhớ phụ.
- **Đồ thị cần đọc một lượt, thêm cạnh đơn giản:** `head/to/next` là lựa chọn dễ kiểm soát.
- **Đồ thị tĩnh, cần tiết kiệm bộ nhớ và duyệt liên tục:** cân nhắc CSR, nhưng tính cả bộ nhớ dựng.
- **Cần sửa, sắp xếp hàng xóm thuận tiện:** `vector<vector<int>>` thường đáng giữ nếu vừa giới hạn.

Điểm cốt lõi là quản lý ba đại lượng riêng biệt: **số phần tử đang dùng, sức chứa đang giữ và lượng dữ liệu cùng tồn tại ở thời điểm cao nhất**. Kiểm soát được cả ba mới giúp lời giải tận dụng đúng giới hạn thời gian và bộ nhớ của hệ thống chấm.
