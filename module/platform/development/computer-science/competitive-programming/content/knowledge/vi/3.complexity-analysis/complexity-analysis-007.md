# Đánh giá bộ nhớ mảng, bảng trạng thái, cạnh và ngăn xếp

Một lời giải có độ phức tạp bộ nhớ `O(n)` vẫn có thể vượt hạn mức nếu mỗi phần tử đắt, có nhiều bản sao cùng tồn tại hoặc ngăn xếp đệ quy quá sâu. Ngược lại, một bảng hai chiều chưa chắc quá lớn nếu kích thước hai chiều đều nhỏ. Cần chuyển thiết kế thành số ô, số byte và mức sử dụng đồng thời.

Bài học này trình bày cách lập dự toán bộ nhớ cho những cấu trúc thường gặp trong lập trình thi đấu: mảng, bảng quy hoạch động, danh sách cạnh và ngăn xếp. Bạn sẽ dùng dự toán để chọn cách lưu dữ liệu, tạo ca kiểm thử sát giới hạn và điều tra lỗi vượt bộ nhớ hoặc lỗi khi chạy.

## 1. Ba bước tính bộ nhớ

Với mỗi cấu trúc, trả lời:

1. **Có bao nhiêu phần tử hoặc trạng thái được lưu?** Tính cả ô đệm, chỉ số 0 và hai hướng của một cạnh vô hướng nếu có.
2. **Mỗi phần tử chiếm bao nhiêu byte?** Dùng kích thước thực tế của kiểu và cấu trúc trong môi trường dự kiến.
3. **Những cấu trúc nào cùng tồn tại ở thời điểm đỉnh?** Tính cả dữ liệu tạm, bản sao, bộ đệm và lời gọi đệ quy đang hoạt động.

Công thức cơ bản cho dữ liệu thuần:

```text
Bộ nhớ = số phần tử × số byte mỗi phần tử
```

Kết quả này chưa gồm mọi chi phí của chương trình. Các container có đối tượng quản lý, dung lượng dự trữ và chi phí cấp phát; môi trường chạy cũng dùng bộ nhớ.

### Thống nhất đơn vị

```text
1 KiB = 1 024 byte
1 MiB = 1 048 576 byte
1 MB  = 1 000 000 byte theo hệ thập phân
```

Ví dụ, `128 MiB = 134 217 728 byte`. Khi đề ghi `MB`, cần đọc quy định của hệ thống để biết cách quy đổi. Đừng so một số tính bằng triệu byte với một hạn mức nhị phân mà bỏ qua đơn vị.

Trong các ví dụ tính số cụ thể dưới đây, giả sử môi trường có `int` 4 byte và `long long` 8 byte. Đây là giả định cần kiểm tra cho môi trường đang dùng, không phải cam kết về mọi nền tảng C++.

## 2. Mảng một chiều: tính cả kiểu dữ liệu và bản sao

Với `n = 200 000`:

| Dữ liệu | Số ô | Byte mỗi ô theo giả định | Dữ liệu thuần |
|---|---:|---:|---:|
| Mảng `int a[n]` | 200 000 | 4 | 800 000 byte |
| Mảng `long long a[n]` | 200 000 | 8 | 1 600 000 byte |
| Mảng tổng tiền tố `long long p[n + 1]` | 200 001 | 8 | 1 600 008 byte |
| Hai mảng `long long`, mỗi mảng dài `n` | 400 000 | 8 | 3 200 000 byte |

Mảng một triệu số nguyên 8 byte cần 8 000 000 byte cho dữ liệu, khoảng `7,63 MiB`. Đây là phép nhân đơn giản, nhưng rất hữu ích khi chương trình giữ nhiều mảng cùng kích thước.

### Không giảm kiểu số nếu giá trị không còn vừa

Nếu `n ≤ 200 000` và `|a[i]| ≤ 10⁹`, tổng có độ lớn tới `2 × 10¹⁴`. Giảm mảng tổng từ `long long` xuống số nguyên có dấu 32 bit có thể tiết kiệm bộ nhớ nhưng làm sai đáp án.

Có thể chọn kiểu khác nhau cho các vai trò: chỉ số nằm trong `1..200 000` có thể dùng `int` ở môi trường giả định, trong khi tổng cần `long long`. Mọi thay đổi phải dựa vào miền giá trị đã chứng minh.

### Bộ nhớ phụ và bộ nhớ toàn chương trình

Hàm tìm giá trị lớn nhất bằng một biến có thể dùng `O(1)` bộ nhớ phụ ngoài mảng có sẵn. Nhưng chương trình còn lưu mảng `a` vẫn có bộ nhớ `O(n)`.

Nếu chỉ cần đi qua dãy một lần, có thể đọc từng phần tử rồi cập nhật kết quả ngay để không lưu cả dãy. Cách này chỉ phù hợp khi các bước sau không cần truy cập lại dữ liệu.

## 3. Container có thể dùng nhiều hơn số phần tử hiện tại

### 3.1. `size` khác `capacity`

Với `vector<T>` trong C++, `size()` là số phần tử đang có, còn `capacity()` là số phần tử có thể chứa trước khi cần cấp phát lại.

Phần vùng nhớ dành cho các phần tử có thể gần với:

```text
capacity() × sizeof(T)
```

Còn có đối tượng quản lý vector và chi phí của cơ chế cấp phát. Không chỉ lấy `size()` nếu vector đã từng tăng lớn rồi bị xóa bớt phần tử.

`clear()` xóa các phần tử nhưng không làm giảm `capacity()` của vector. `shrink_to_fit()` là yêu cầu giảm dung lượng mà thư viện không bắt buộc phải thực hiện; không nên dùng nó như một bảo đảm chắc chắn rằng bộ nhớ sẽ được trả ngay.

Nếu biết trước số phần tử cần lưu, `reserve()` có thể giúp tránh nhiều lần tăng dung lượng. Tuy nhiên, `reserve()` cũng cần cấp phát lượng dung lượng được yêu cầu; gọi với một giới hạn quá lớn vẫn tiêu tốn bộ nhớ.

### 3.2. Cấp phát lại có thể tạo đỉnh tạm thời

Khi chuyển một vector sang vùng lớn hơn, cài đặt có thể cần giữ vùng cũ và vùng mới cùng lúc trong quá trình di chuyển phần tử. Đỉnh tạm thời có thể cao hơn dung lượng cuối cùng.

Nếu chương trình đã sát hạn mức, việc chỉ tính trạng thái sau khi tăng dung lượng có thể bỏ sót đỉnh này. Chuẩn bị dung lượng hợp lý, tránh bản sao không cần thiết và kiểm tra vòng đời vùng nhớ giúp kiểm soát rủi ro đó.

### 3.3. Truyền tham số có thể tạo bản sao

```cpp
long long solve(vector<long long> a);        // nhận theo giá trị
long long solve(const vector<long long>& a); // đọc qua tham chiếu
```

Khi truyền một vector hiện có vào dạng thứ nhất theo cách tạo bản sao, dữ liệu của bản gốc và bản sao có thể cùng tồn tại. Nếu hàm chỉ cần đọc, dạng tham chiếu hằng thường phù hợp hơn.

Không tự đổi mọi tham số sang tham chiếu nếu thuật toán cần một bản sao độc lập để sửa dữ liệu. Hãy xác định đúng nhu cầu trước, rồi tính bộ nhớ cho thiết kế đó.

## 4. Bảng trạng thái: nhân tất cả các chiều

Với bảng `dp[R][C]`, số ô là `R × C`. Nếu mỗi ô 8 byte:

```text
Dữ liệu thuần = R × C × 8 byte
```

Ví dụ bảng `dp[2001][2001]`:

```text
Số ô = 2001 × 2001 = 4 004 001
Dữ liệu = 4 004 001 × 8 = 32 032 008 byte
        ≈ 30,55 MiB
```

Thêm một chiều có thể làm kích thước tăng rất mạnh. Bảng `dp[n][n][2]` chứa gấp đôi số ô của `dp[n][n]`, còn bảng `dp[n][n][n]` tăng theo bậc ba.

Nếu dùng `n + 1` để đánh số từ 0 đến `n`, phải tính đúng `n + 1`, nhất là khi nhân qua nhiều chiều.

### Bảng liên tục và nhiều hàng cấp phát riêng

Một vector phẳng dài `R × C` lưu dữ liệu trong một vùng liên tục. Một `vector<vector<T>>` có thêm đối tượng quản lý của từng hàng và nhiều vùng cấp phát riêng.

Hai cách có cùng mức tăng tiệm cận `O(RC)`, nhưng số byte phụ và cách truy cập có thể khác. Với bảng lớn và đều, vùng liên tục giúp việc ước lượng đơn giản hơn. Khi tính chỉ số hoặc số ô, cần tránh tràn phép nhân kiểu nhỏ:

```cpp
size_t cells = static_cast<size_t>(rows) * cols;
```

Cách viết này chỉ chuyển phép tính sang kiểu phù hợp hơn cho kích thước; vẫn cần chứng minh số ô vừa miền kiểu và vừa giới hạn bộ nhớ. Một giá trị quá lớn không trở thành khả thi chỉ vì phép nhân không tràn.

### Bảng thưa không tự rẻ hơn bảng dày

Nếu chỉ một phần nhỏ trạng thái được dùng, cấu trúc lưu thưa có thể tiết kiệm. Nhưng mỗi phần tử trong cấu trúc ánh xạ hoặc cây có thể chứa khóa, giá trị, con trỏ và chi phí quản lý.

Cần so sánh số trạng thái thực sự có thể xuất hiện và chi phí mỗi trạng thái. Không mặc định dùng bảng băm hoặc cây là tiết kiệm hơn một mảng liên tục.

## 5. Ví dụ giảm bộ nhớ quy hoạch động 0/1

### 5.1. Bài toán

Có `n` vật phẩm. Vật phẩm `i` có khối lượng `w[i]` và giá trị `v[i]`. Mỗi vật phẩm được chọn nhiều nhất một lần. Chọn một tập có tổng khối lượng không vượt `W`, sao cho tổng giá trị lớn nhất. Được phép chọn tập rỗng.

```text
1 ≤ n ≤ 200
1 ≤ W ≤ 100 000
1 ≤ w[i] ≤ W
0 ≤ v[i] ≤ 10⁹
```

Đầu vào gồm `n W`, sau đó là `n` dòng `w[i] v[i]`. Đầu ra là giá trị lớn nhất; không yêu cầu in các vật phẩm đã chọn.

### 5.2. Bảng đầy đủ cần bao nhiêu?

Đặt `dp[i][c]` là giá trị lớn nhất khi dùng `i` vật phẩm đầu tiên với sức chứa không quá `c`.

Bảng đầy đủ có `(n + 1)(W + 1)` ô. Ở giới hạn lớn nhất:

```text
201 × 100 001 = 20 100 201 ô
20 100 201 × 8 = 160 801 608 byte ≈ 153,35 MiB
```

Nếu giới hạn bộ nhớ giả định của bài là `128 MiB`, riêng bảng này đã vượt hạn mức trước khi tính những phần khác của chương trình.

Không thể giảm tùy ý xuống `int` có dấu 32 bit: tổng giá trị có thể tới `200 × 10⁹ = 2 × 10¹¹`.

### 5.3. Chỉ giữ dữ liệu còn phụ thuộc

Khi tính hàng `i`, công thức chỉ cần hàng `i - 1`:

```text
dp[i][c] = dp[i - 1][c]
Nếu c ≥ w[i]:
    dp[i][c] = max(dp[i][c], dp[i - 1][c - w[i]] + v[i])
```

Có thể giữ hai hàng thay vì toàn bộ bảng. Phần dữ liệu còn:

```text
2 × 100 001 × 8 = 1 600 016 byte
```

Thậm chí có thể giữ một hàng nếu duyệt sức chứa **giảm dần**. Khi đang cập nhật `dp[c]`, trạng thái `dp[c - w[i]]` chưa được cập nhật bởi vật phẩm hiện tại, vì chỉ số ấy nhỏ hơn `c` và sẽ được xử lý sau.

Nếu duyệt tăng dần, bạn có thể dùng lại kết quả vừa cập nhật bởi chính vật phẩm này và vô tình chọn nó nhiều lần, làm sai bài 0/1.

### 5.4. Cài đặt một hàng bằng C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, W;
    cin >> n >> W;

    vector<long long> dp(W + 1, 0);

    for (int i = 0; i < n; ++i) {
        int weight;
        long long value;
        cin >> weight >> value;

        for (int capacity = W; capacity >= weight; --capacity) {
            dp[capacity] = max(dp[capacity],
                               dp[capacity - weight] + value);
        }
    }

    cout << dp[W] << '\n';
    return 0;
}
```

Mỗi vật phẩm được xử lý ngay khi đọc, nên không cần mảng chứa toàn bộ vật phẩm. Phần dữ liệu của `dp` ở giới hạn lớn nhất là:

```text
100 001 × 8 = 800 008 byte ≈ 0,76 MiB
```

Thời gian vẫn là `O(nW)`, còn bộ nhớ là `O(W)`. Khởi tạo mọi ô bằng 0 phù hợp với định nghĩa “khối lượng không quá sức chứa” và được phép chọn tập rỗng của bài này. Nếu đề yêu cầu khối lượng đúng bằng `c` hoặc bắt buộc chọn vật phẩm, cần phân tích lại trạng thái và khởi tạo.

Việc chỉ giữ một hàng làm mất lịch sử của các hàng cũ. Nếu đề còn yêu cầu khôi phục danh sách vật phẩm, phải thiết kế thêm thông tin truy vết hoặc phương pháp khôi phục phù hợp, rồi tính lại bộ nhớ. Không được mặc định bản một hàng đáp ứng mọi dạng đầu ra.

## 6. Cạnh đồ thị: đếm số bản ghi được lưu

### 6.1. Cạnh đề cho khác với bản ghi trong cấu trúc

Giả sử đồ thị có `n` đỉnh và `m` cạnh:

- Đồ thị có hướng thường lưu một bản ghi cho mỗi cạnh trong danh sách kề.
- Đồ thị vô hướng thường lưu hai bản ghi: `u → v` và `v → u`.
- Nếu còn lưu danh sách cạnh gốc để sắp xếp hoặc xử lý khác, đó là dữ liệu thêm, không thay thế tự động cho danh sách kề.

Với `n = 200 000`, `m = 300 000`, đồ thị vô hướng có 600 000 bản ghi kề. Nếu mỗi bản ghi chỉ là một chỉ số `int` 4 byte, phần chỉ số đỉnh đích cần:

```text
600 000 × 4 = 2 400 000 byte
```

Đây chưa phải toàn bộ bộ nhớ của `vector<vector<int>>`.

### 6.2. Chi phí đầu danh sách và dung lượng dự trữ

Mỗi đỉnh trong `vector<vector<int>>` có một đối tượng vector quản lý danh sách của nó. Trong một môi trường mà đối tượng vector chiếm 24 byte, riêng 200 000 đối tượng cần:

```text
200 000 × 24 = 4 800 000 byte
```

Con số 24 là ví dụ của một môi trường, cần kiểm tra bằng `sizeof` ở môi trường thực tế. Còn có dung lượng dự trữ trong từng danh sách và chi phí cấp phát riêng của các danh sách.

Vì vậy, chỉ tính `2m × sizeof(int)` sẽ đánh giá thiếu. Đổi sang một cách lưu liên tục có thể giảm chi phí quản lý, nhưng cần cân nhắc mức độ dễ cài đặt và kiểu thao tác mà bài yêu cầu.

### 6.3. Cạnh có trọng số và phần đệm cấu trúc

```cpp
struct Edge {
    int to;
    long long weight;
};
```

Dù các trường dữ liệu có tổng 12 byte theo giả định, `sizeof(Edge)` có thể là 16 byte ở một môi trường do yêu cầu căn chỉnh và phần đệm. Không được luôn cộng kích thước trường rồi coi đó là kích thước cấu trúc.

Nếu kích thước thực tế là 16 byte, 600 000 bản ghi cần 9 600 000 byte cho vùng phần tử, chưa có các danh sách và chi phí khác.

### 6.4. Một dự toán cho cách lưu bằng mảng

Giả sử đồ thị vô hướng có trọng số được lưu bằng các mảng liên kết chỉ số:

- `head[n]`: đầu danh sách mỗi đỉnh, dùng `int`.
- `to[2m]`: đỉnh đích, dùng `int`.
- `next[2m]`: bản ghi tiếp theo, dùng `int`.
- `weight[2m]`: trọng số, dùng `long long`.

Với số liệu trên và đánh số đỉnh từ 0:

| Mảng | Dữ liệu thuần |
|---|---:|
| `head` | 800 000 byte |
| `to` | 2 400 000 byte |
| `next` | 2 400 000 byte |
| `weight` | 4 800 000 byte |
| Tổng | 10 400 000 byte, khoảng 9,92 MiB |

Đó là phần cấu trúc đồ thị. Thuật toán còn có thể cần khoảng cách, cha, trạng thái đã thăm, hàng đợi hoặc hàng đợi ưu tiên. Hãy cộng những cấu trúc thực sự cùng tồn tại.

Một bảng kề dày lưu `n²` ô có thể rất đắt cho đồ thị thưa. Ví dụ, `5 000 × 5 000` ô `int` 4 byte cần 100 000 000 byte, khoảng `95,37 MiB`, chỉ cho ma trận. Chọn biểu diễn dựa trên số cạnh và thao tác cần làm, không chỉ số đỉnh.

## 7. Ngăn xếp đệ quy: đếm lời gọi đang hoạt động

Một hàm đệ quy có vài biến cục bộ không có nghĩa toàn bộ thuật toán chỉ dùng vài biến. Mỗi lời gọi đang hoạt động cần một khung ngăn xếp chứa các thông tin như biến cục bộ, tham số hoặc trạng thái phục vụ quay về; kích thước cụ thể phụ thuộc cài đặt và trình biên dịch.

Nếu độ sâu là `D` và mỗi khung có kích thước khoảng `F`, một ước lượng đơn giản là:

```text
Bộ nhớ ngăn xếp ≈ D × F
```

Đây là ước lượng, không phải cách suy ra chính xác kích thước khung chỉ từ mã nguồn.

Ví dụ, nếu giả sử một khung cần 64 byte và sâu 200 000 mức, riêng phần đó khoảng 12 800 000 byte, tức `12,21 MiB`. Môi trường có thể giới hạn ngăn xếp riêng thấp hơn giới hạn bộ nhớ tổng, nên chương trình có thể tràn ngăn xếp dù phép cộng bộ nhớ tổng có vẻ còn vừa.

### Tổng số lời gọi khác độ sâu

Một phép duyệt cây có thể gọi hàm cho mỗi đỉnh đúng một lần. Tổng có `n` lời gọi, nhưng mức tồn tại đồng thời phụ thuộc hình cây:

- Cây dạng đường có thể tạo độ sâu `n`.
- Cây cân bằng có thể có độ sâu nhỏ hơn nhiều.

Ca kiểm thử cây dạng đường vì vậy quan trọng khi thuật toán dùng đệ quy. Một ví dụ cây nhỏ hoặc hình sao chưa kiểm tra được độ sâu xấu nhất.

### Tránh đặt mảng lớn trong mỗi lời gọi

Một mảng cục bộ trong hàm đệ quy có thể được tạo lại ở từng khung. Nếu mỗi khung giữ `B` phần tử và có `D` mức cùng hoạt động, chi phí có thể tăng theo `O(BD)`.

Nếu dữ liệu phải dùng chung, có thể cân nhắc lưu ở vùng phù hợp và truyền tham chiếu. Nếu mỗi mức cần trạng thái riêng, phải bảo đảm cách tiết kiệm bộ nhớ vẫn giữ đúng thông tin.

Không nên dựa vào giả định trình biên dịch chắc chắn tối ưu mọi lời gọi đệ quy thành vòng lặp.

## 8. Ngăn xếp tường minh và hàng đợi cũng phải được tính

Chuyển DFS đệ quy sang ngăn xếp tường minh có thể giúp kiểm soát vùng lưu trữ, nhưng không làm mất nhu cầu lưu trạng thái. Cấu trúc tường minh vẫn có thể chứa `O(n)` phần tử.

Với DFS chỉ lưu đỉnh, mỗi mục có thể là một chỉ số. Nếu thuật toán cần mô phỏng cả thời điểm quay về và cạnh kế tiếp, mỗi mục có thể là một khung nhiều trường; tính theo `sizeof` của khung đó.

Tương tự, BFS có thể giữ nhiều đỉnh trong hàng đợi cùng lúc. Đánh dấu đỉnh đã được phát hiện ngay khi đưa vào hàng đợi giúp tránh đưa trùng cùng một đỉnh nhiều lần theo cách duyệt thông thường. Nếu để trùng, số mục có thể lớn hơn dự toán chỉ tính một lần mỗi đỉnh.

Với hàng đợi ưu tiên dùng cách thêm trạng thái mới mà không xóa ngay bản cũ, số phần tử có thể phụ thuộc số lần cập nhật, không chỉ số đỉnh. Hãy phân tích đúng chính sách của cài đặt thay vì luôn dự trù một mục cho mỗi đỉnh.

Chuyển nơi cấp phát từ ngăn xếp sang vùng động có thể tránh một giới hạn ngăn xếp riêng, nhưng không miễn trừ giới hạn tổng bộ nhớ.

## 9. Lập bảng bộ nhớ đỉnh cho cả chương trình

Một bảng dự toán nên có các cột:

| Cấu trúc | Số phần tử tối đa | Byte mỗi phần tử | Khoảng thời gian tồn tại |
|---|---|---|---|
| Dữ liệu đầu vào | Theo ràng buộc | Theo kiểu thực tế | Có cần giữ đến cuối không? |
| Bảng trạng thái | Tích các chiều | Theo kiểu trạng thái | Có thể giữ ít hàng hơn không? |
| Đồ thị | Đỉnh, bản ghi cạnh và đầu danh sách | Tính cả cấu trúc quản lý | Dùng trong toàn bộ phép duyệt? |
| Ngăn xếp/hàng đợi | Số mục đang tồn tại tối đa | Theo mục hoặc khung | Có chạm đỉnh cùng bảng khác không? |
| Dữ liệu tạm | Sao chép, sắp xếp, cấp phát lại | Theo kiểu | Có cùng tồn tại với bản gốc không? |

Với nhiều bộ kiểm thử, nếu xử lý tuần tự và không giữ dữ liệu cũ, bộ nhớ theo dữ liệu thường phụ thuộc bộ lớn nhất. Nếu lưu kết quả hoặc cấu trúc của tất cả các bộ, phải cộng chúng.

Chỉ `clear()` các container có thể vẫn giữ dung lượng đã cấp phát. Điều đó có thể hữu ích để tái sử dụng, nhưng cần tính bộ nhớ của các container được giữ lại đồng thời.

Đừng thiết kế để phần dữ liệu thuần bằng sát hạn mức mà không tính container, bộ đệm, ngăn xếp và chi phí môi trường. Khoảng dư hợp lý phụ thuộc cài đặt thực tế, không có một tỷ lệ cố định đúng cho mọi chương trình.

## 10. Kiểm chứng dự toán và đọc phản hồi chấm

Trong C++, `sizeof(T)` giúp kiểm tra kích thước kiểu hoặc cấu trúc trong môi trường đang dùng. `sizeof(vector<T>)` chỉ cho kích thước đối tượng quản lý vector, không gồm vùng phần tử được cấp phát động.

Có thể dùng `capacity()` để hiểu dung lượng vector đang giữ và công cụ đo bộ nhớ của môi trường chạy để quan sát mức đỉnh. Các phép đo vẫn cần được đọc đúng: môi trường có thể tính bộ nhớ theo cách khác, và một ca nhỏ chưa kích hoạt cấu trúc lớn nhất.

Ca kiểm thử nên nhắm tới đỉnh được dự đoán:

- Bảng trạng thái có mọi chiều gần giới hạn.
- Đồ thị có số cạnh lớn nhất hợp lệ.
- Cây dạng đường để kiểm tra đệ quy sâu.
- Nhiều bộ với kích thước khác nhau để kiểm tra dữ liệu còn giữ lại.
- Giai đoạn sao chép hoặc tăng dung lượng trong khi bản cũ vẫn tồn tại.

Khi nhận vượt bộ nhớ, kiểm tra số phần tử thật, kiểu lưu, bản sao và dung lượng còn giữ. Khi gặp lỗi khi chạy, cũng cần kiểm tra tràn ngăn xếp hoặc cấp phát thất bại, bên cạnh truy cập ngoài mảng. Một mã phản hồi không xác định duy nhất nguyên nhân; hãy tìm ca tái hiện và đối chiếu từng giả thuyết.

Sau khi giảm bộ nhớ, kiểm thử lại tính đúng. Thứ tự cập nhật sai ở DP một hàng hoặc bỏ thiếu một chiều trạng thái có thể làm chương trình tiết kiệm tài nguyên nhưng tính sai kết quả.

## 11. Tự kiểm tra

1. Mảng 250 000 phần tử, mỗi phần tử 8 byte, cần bao nhiêu byte dữ liệu thuần?
2. Bảng `(n + 1) × (W + 1)` cần được tính theo `n + W` hay tích hai chiều?
3. Đồ thị vô hướng có `m` cạnh, lưu mỗi cạnh ở danh sách kề của cả hai đầu. Cần bao nhiêu bản ghi kề?
4. Vì sao `sizeof(vector<long long>)` không cho biết toàn bộ bộ nhớ của vector chứa một triệu phần tử?
5. Tại sao DP ba lô 0/1 một hàng phải duyệt sức chứa giảm dần?
6. Đổi DFS đệ quy sang ngăn xếp tường minh có làm bộ nhớ thành `O(1)` không?
7. Tổng số lời gọi đệ quy bằng `n` có đủ để kết luận độ sâu là `n` không?

### Gợi ý đối chiếu

1. `250 000 × 8 = 2 000 000` byte, khoảng `1,91 MiB`, chưa gồm chi phí khác.
2. Theo tích `(n + 1)(W + 1)` vì mỗi cặp chỉ số là một ô.
3. Thường là `2m` bản ghi theo cách lưu đã mô tả, kể cả khi đề chỉ đếm `m` cạnh vô hướng.
4. Nó chỉ đo đối tượng quản lý; vùng phần tử động phải được tính riêng theo dung lượng và kích thước phần tử.
5. Để trạng thái nguồn chưa dùng vật phẩm hiện tại; duyệt tăng có thể chọn lại chính vật phẩm đó nhiều lần.
6. Không. Ngăn xếp tường minh vẫn có thể cần `O(n)` mục hoặc khung, dù cách cấp phát và mức kiểm soát khác.
7. Không. Cần biết số lời gọi đồng thời, phụ thuộc cấu trúc đệ quy và đầu vào.

## 12. Bài thực hành

Với bài ba lô trong bài học, viết dự toán cho ba thiết kế: bảng đầy đủ, hai hàng và một hàng. Nêu thông tin nào bị bỏ đi ở mỗi bước và vì sao vẫn tính được giá trị tối ưu khi chỉ cần in một số.

Tiếp theo, giả sử đề đổi thành “in một tập vật phẩm tối ưu”. Hãy chỉ ra vì sao kết quả dự toán trước chưa đủ để kết luận toàn bộ lời giải mới vẫn dùng đúng một hàng; cần đưa thêm phương án khôi phục vào thiết kế và tính lại tài nguyên.

Ở bài đồ thị tiếp theo, đếm số bản ghi cạnh trước khi cài đặt. Sau khi chọn cấu trúc lưu, lập bảng bộ nhớ gồm cả cấu trúc phục vụ duyệt và ngăn xếp hoặc hàng đợi. Cách làm này giúp biến nhận xét chung “bộ nhớ O(n + m)” thành một dự toán có thể đối chiếu trực tiếp với hạn mức của đề.