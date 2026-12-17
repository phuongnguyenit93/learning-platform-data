# Tối ưu cách bố trí dữ liệu và truy cập bộ nhớ

## 1. Mục tiêu và phạm vi

Trong lập trình thi đấu, chọn đúng độ phức tạp thuật toán chưa phải lúc nào cũng đủ. Hai chương trình cùng có thời gian `O(n)` có thể chạy khác nhau đáng kể nếu một chương trình đọc một mảng liên tiếp, còn chương trình kia phải lần theo các con trỏ nằm rải rác. Một lời giải đúng cũng có thể vượt giới hạn bộ nhớ vì giữ những trạng thái không còn dùng đến hoặc tạo nhiều bản sao tạm thời.

Bài này tập trung vào ba quyết định:

1. **Giữ dữ liệu nào:** có cần lưu toàn bộ đầu vào và mọi trạng thái trung gian không?
2. **Đặt dữ liệu ở đâu trong cấu trúc:** dùng mảng phẳng, nhiều mảng thành phần hay cấu trúc chứa nhiều trường?
3. **Đọc và ghi theo thứ tự nào:** thứ tự đó vừa phải hợp lệ về phụ thuộc, vừa nên tận dụng dữ liệu vừa được đưa vào bộ nhớ đệm.

Sau bài học, bạn có thể ước tính dung lượng của một biểu diễn, đổi cách duyệt ma trận, nén trạng thái quy hoạch động và chọn biểu diễn đồ thị tĩnh phù hợp. Những thay đổi này phải giữ nguyên ý nghĩa lời giải. Chúng không cứu được một thuật toán bậc hai khi ràng buộc thực sự đòi hỏi thuật toán gần tuyến tính.

Các ví dụ dùng C++17. Khi tính dung lượng số nguyên, bài dùng kiểu có độ rộng rõ ràng như `int32_t`, `int64_t` và đơn vị `1 MiB = 2^20 byte`.

## 2. Bắt đầu từ ngân sách bộ nhớ

### 2.1. Tính phần dữ liệu chính trước khi cài đặt

Với mảng gồm `n` phần tử kiểu `T`, phần chứa phần tử cần:

```text
n × sizeof(T) byte
```

Với bảng `R × C`, số phần tử là `R × C`, không phải `R + C`.

| Biểu diễn | Số byte phần tử | Quy đổi gần đúng |
|---|---:|---:|
| 200.000 số nguyên 32 bit | 800.000 | 0,76 MiB |
| Bảng 5.000 × 5.000 số nguyên 32 bit | 100.000.000 | 95,37 MiB |
| Bảng 5.000 × 5.000 số nguyên 64 bit | 200.000.000 | 190,73 MiB |
| Một hàng 5.000 số nguyên 32 bit | 20.000 | 19,53 KiB |

Nếu giới hạn là 64 MiB, bảng thứ hai đã không phù hợp ngay cả trước khi tính phần còn lại của chương trình.

Các con số trên chỉ là **phần chứa phần tử**, chưa phải toàn bộ bộ nhớ mà hệ thống chấm ghi nhận. Cần cộng thêm:

- Các mảng khác còn sống cùng lúc.
- Dung lượng đã cấp phát nhưng chưa dùng của `vector`: `capacity()` có thể lớn hơn `size()`.
- Đối tượng quản lý container, bộ cấp phát và phần đệm căn chỉnh.
- Ngăn xếp gọi hàm, đặc biệt khi đệ quy sâu.
- Bản sao dữ liệu, bộ đệm nhập/xuất và cấu trúc tạm trong lúc xây dựng.

Cách tính hữu ích nhất là tìm **đỉnh bộ nhớ**, tức thời điểm chương trình giữ nhiều dữ liệu nhất, không chỉ nhìn cấu trúc cuối cùng.

Ví dụ, đổi danh sách cạnh thành một cấu trúc đồ thị gọn hơn chưa chắc giảm đỉnh bộ nhớ nếu danh sách cạnh cũ, cấu trúc mới và mảng vị trí ghi tạm đều tồn tại đồng thời.

### 2.2. Không nhầm thiếu dung lượng với truy cập chậm

Hai vấn đề này liên quan nhưng không đồng nhất:

- **Thiếu dung lượng:** cần bỏ dữ liệu không cần thiết, đổi biểu diễn hoặc giảm số trạng thái.
- **Truy cập chậm:** có thể cần duyệt liên tiếp hơn, giảm lần theo con trỏ hoặc giảm số byte phải đưa vào bộ nhớ đệm.

Đưa một mảng lớn từ biến cục bộ sang vùng cấp phát động có thể tránh tràn ngăn xếp, nhưng không làm mảng nhỏ lại. Tương tự, chuyển từ nhiều mảng con sang một mảng phẳng có thể giảm cấp phát và cải thiện cách truy cập, nhưng vẫn giữ nguyên số phần tử.

## 3. Vì sao dữ liệu gần nhau thường có lợi?

CPU thường không lấy từng byte độc lập từ bộ nhớ chính. Bộ nhớ đệm, hay **cache**, giữ dữ liệu theo các khối gọi là dòng cache. Khi truy cập một phần tử, các byte gần nó có thể được đưa vào cùng một dòng cache.

Kích thước dòng cache và cấu trúc cache phụ thuộc máy. Nếu minh họa bằng dòng 64 byte, một dòng có thể chứa 16 số nguyên 32 bit khi các phần tử nằm trọn và được căn phù hợp. Đây là mô hình để suy luận, không phải giả định cố định về máy chấm.

Có hai dạng tính cục bộ quan trọng:

- **Cục bộ theo không gian:** vừa đọc `a[i]` rồi đọc `a[i + 1]`. Các phần tử gần nhau có cơ hội cùng nằm trong cache.
- **Cục bộ theo thời gian:** dùng lại một giá trị vừa đọc trước khi nó bị thay thế khỏi cache.

So sánh hai cách đọc cùng `n` phần tử:

```text
Liên tiếp:        a[0], a[1], a[2], a[3], ...
Theo hoán vị:     a[p[0]], a[p[1]], a[p[2]], ...
```

Cả hai đều có `n` lần đọc ở mức mã nguồn. Tuy nhiên, cách thứ hai có thể làm CPU phải chờ dữ liệu thường xuyên hơn nếu các vị trí phân tán trên vùng nhớ lớn.

Điều này giải thích vì sao một mảng đặc thường tốt cho thao tác quét hơn một danh sách liên kết. Danh sách liên kết còn có chi phí lưu con trỏ, cấp phát từng nút và phụ thuộc vào địa chỉ nút trước để tìm nút sau.

Không nên suy ra rằng mọi truy cập không liên tiếp đều xấu hoặc mọi mảng đều nhanh hơn mọi cấu trúc cây. Nếu bài toán cần tìm kiếm, chèn hoặc xóa theo một thứ tự đặc biệt, cấu trúc phù hợp về thuật toán vẫn quan trọng hơn.

## 4. Ma trận: bố trí dữ liệu và chọn chiều duyệt

### 4.1. Mảng phẳng theo hàng

Có thể lưu ma trận theo hàng bằng một `vector` duy nhất:

```cpp
#include <cstddef>
#include <cstdint>
#include <vector>

int rows = 1000;
int cols = 2000;

// Giả sử rows, cols dương, tích kích thước vừa size_t
// và dung lượng này nằm trong giới hạn bộ nhớ.
std::vector<int32_t> a(
    static_cast<std::size_t>(rows) * cols, 0
);

auto index = [cols](int r, int c) -> std::size_t {
    return static_cast<std::size_t>(r) * cols + c;
};

a[index(3, 5)] = 17;
```

Công thức ánh xạ là:

```text
a[r][c] ↔ flat[r × C + c]
```

Với ma trận 3 hàng, 4 cột:

```text
Hàng 0:  [0,0] [0,1] [0,2] [0,3]
Hàng 1:  [1,0] [1,1] [1,2] [1,3]
Hàng 2:  [2,0] [2,1] [2,2] [2,3]

Mảng:    [0,0] [0,1] [0,2] [0,3] [1,0] ... [2,3]
```

Với cách lưu này, nên để cột thay đổi nhanh hơn khi phép tính cho phép:

```cpp
int64_t total = 0;

for (int r = 0; r < rows; ++r) {
    std::size_t base = static_cast<std::size_t>(r) * cols;
    for (int c = 0; c < cols; ++c) {
        total += a[base + c];
    }
}
```

Mỗi hàng được đọc từ đầu đến cuối. Ngược lại:

```cpp
for (int c = 0; c < cols; ++c) {
    for (int r = 0; r < rows; ++r) {
        total += a[static_cast<std::size_t>(r) * cols + c];
    }
}
```

Hai vị trí đọc liên tiếp ở vòng lặp trong cách nhau `cols` phần tử. Khi ma trận lớn, nhiều dữ liệu được đưa vào cache có thể chưa được dùng ngay.

Hai đoạn trên minh họa hai lựa chọn thay thế, không chạy nối tiếp để tính cùng một tổng. Kiểu của `total` cũng phải đủ chứa tổng theo ràng buộc bài toán.

**Lưu ý về tính đúng:** đổi thứ tự cộng số nguyên chỉ an toàn khi không phát sinh tràn kiểu. Với số thực, đổi thứ tự cộng còn có thể đổi sai số làm tròn. Với quy hoạch động, không được hoán đổi vòng lặp nếu làm đọc nhầm trạng thái cũ và mới.

### 4.2. Mảng phẳng khác gì nhiều vector hàng?

`vector<vector<T>>` không phải một khối phần tử liên tục cho toàn bộ ma trận:

- Phần tử trong từng hàng `vector<T>` nằm liên tục.
- Các hàng là những vùng cấp phát riêng, không được bảo đảm nằm sát nhau.
- Mỗi hàng có một đối tượng quản lý và có thể có dung lượng dự phòng riêng.

Vì vậy, duyệt từng hàng của `vector<vector<T>>` vẫn có tính cục bộ tốt bên trong hàng. Không nên mô tả nó như một cấu trúc mà mọi phần tử đều nằm rải rác.

Mảng phẳng thường phù hợp khi bảng hình chữ nhật, kích thước đã biết và muốn giảm số lần cấp phát. Nhiều vector hàng vẫn hợp lý khi các hàng dài khác nhau hoặc cần thay đổi độc lập.

Khi cấp phát và tính chỉ số, ép kiểu **trước phép nhân**:

```cpp
std::size_t cells = static_cast<std::size_t>(rows) * cols;
```

Ép kiểu sau `rows * cols` không sửa được phép nhân đã tràn trong kiểu của `rows` và `cols`. Dù dùng `size_t`, bạn vẫn phải kiểm tra rằng tích thật sự vừa kiểu và bộ nhớ theo ràng buộc.

### 4.3. Khi bắt buộc đọc theo hai chiều

Có những bài cần xử lý đồng thời hàng và cột, như chuyển vị ma trận. Nếu bảng lớn, có thể chia thành các khối nhỏ rồi xử lý từng khối:

```text
for mỗi khối hàng:
    for mỗi khối cột:
        xử lý các ô trong khối
```

Ý tưởng là dùng lại dữ liệu trong một vùng nhỏ trước khi chuyển sang vùng khác. Đây là **duyệt theo khối**, không thay đổi tập ô cần xử lý.

Tuy nhiên:

- Chỉ dùng khi thứ tự xử lý không phá phụ thuộc.
- Khối ở biên cần chặn bởi số hàng và cột thật.
- Kích thước khối phù hợp phụ thuộc kiểu phần tử, phép tính và máy chạy.
- Không mặc định rằng thêm chia khối luôn nhanh hơn vòng lặp đơn giản.

Trong thi đấu, hãy ưu tiên đổi chiều duyệt đơn giản trước. Chia khối là bước tiếp theo khi có lý do rõ ràng và có thể đo hiệu quả.

## 5. Một mảng đối tượng hay nhiều mảng thành phần?

Giả sử mỗi trạng thái có điểm, cha truy vết và trọng số:

```cpp
struct State {
    int32_t score;
    int32_t parent;
    int64_t weight;
};

std::vector<State> states(n);
```

Đây là cách **mảng các cấu trúc**, thường gọi là AoS. Dữ liệu của một trạng thái nằm gần nhau:

```text
score0 parent0 weight0 | score1 parent1 weight1 | ...
```

Một lựa chọn khác là **cấu trúc các mảng**, thường gọi là SoA:

```cpp
std::vector<int32_t> score(n);
std::vector<int32_t> parent(n);
std::vector<int64_t> weight(n);
```

Bố trí tương ứng:

```text
score0  score1  score2  ...
parent0 parent1 parent2 ...
weight0 weight1 weight2 ...
```

### Chọn theo thao tác chiếm phần lớn thời gian

Nếu phần lớn các lượt xử lý chỉ quét `score`, SoA cho phép đọc một mảng điểm liên tiếp mà không phải đưa các trường cha và trọng số xen kẽ vào cùng luồng truy cập.

Nếu mỗi lần xử lý một trạng thái đều dùng cả ba trường, AoS có thể tự nhiên và có tính cục bộ tốt hơn cho thao tác đó. Không có lựa chọn thắng trong mọi trường hợp.

| Mẫu xử lý chính | Lựa chọn đáng thử |
|---|---|
| Quét một trường của mọi phần tử nhiều lần | SoA |
| Xử lý gần như mọi trường của từng phần tử | AoS |
| Một vài trường dùng thường xuyên, phần còn lại hiếm dùng | Tách nhóm trường dùng thường xuyên và nhóm còn lại |
| Thường sắp xếp, hoán đổi cả đối tượng | AoS thường dễ giữ dữ liệu đồng bộ hơn |

Khi dùng SoA, các mảng phải luôn cùng ánh xạ chỉ số. Sắp xếp riêng `score` rồi quên cập nhật `parent`, `weight` sẽ phá dữ liệu. Có thể sắp xếp một mảng chỉ số nếu phù hợp, nhưng điều đó tạo thêm một mức truy cập gián tiếp và cần tính cả bộ nhớ của nó.

### Phần đệm và căn chỉnh

Kích thước một `struct` có thể lớn hơn tổng kích thước các trường vì yêu cầu căn chỉnh. Dùng `sizeof(State)` khi ước tính, không chỉ cộng bằng mắt.

Sắp xếp lại thứ tự các trường đôi khi giảm phần đệm, nhưng mức giảm phụ thuộc kiểu dữ liệu và môi trường biên dịch. Không nên ép đóng gói cấu trúc chỉ để giảm vài byte khi chưa cần: truy cập lệch căn chỉnh và các quy tắc nền tảng có thể khiến mã phức tạp hoặc kém hiệu quả.

Trong bài thi, tách trường thật sự không cần thường mang lại lợi ích rõ hơn một mẹo đóng gói khó kiểm chứng.

## 6. Giảm dữ liệu sống: ví dụ quy hoạch động trên lưới

Đổi bố trí là hữu ích, nhưng **không lưu dữ liệu không cần** thường tiết kiệm nhiều hơn.

### 6.1. Bài toán

Cho lưới `R × C`, với:

- `1 ≤ R, C ≤ 5000`.
- `.` là ô trống, `#` là ô bị chặn.
- Bắt đầu ở ô trên trái, kết thúc ở ô dưới phải.
- Mỗi bước chỉ đi sang phải hoặc xuống dưới.
- Tính số đường đi theo modulo `1.000.000.007`.
- Nếu ô đầu hoặc ô cuối bị chặn, kết quả là 0.

Đầu vào gồm `R C`, sau đó là `R` chuỗi, mỗi chuỗi dài đúng `C`.

Với bảng đầy đủ:

```text
dp[r][c] = 0                                nếu ô bị chặn
dp[r][c] = dp[r - 1][c] + dp[r][c - 1]        nếu ô trống
```

Các ô ngoài lưới đóng góp 0, còn ô đầu trống có một cách đến.

Bảng `int32_t dp[5000][5000]` cần khoảng 95,37 MiB phần tử. Nếu giới hạn bộ nhớ là 64 MiB, cách lưu này không phù hợp.

### 6.2. Chỉ giữ một hàng

Để tính hàng hiện tại, ta chỉ cần:

- Giá trị ở cùng cột của hàng trước.
- Giá trị ở cột trước của hàng hiện tại.

Dùng `dp[c]` để chứa hai thế hệ trạng thái theo thời điểm:

```text
Trước khi cập nhật c: dp[c]     là số cách từ phía trên.
Sau khi cập nhật c-1: dp[c - 1] là số cách từ bên trái.
```

Vì vậy phải duyệt từ trái sang phải. Không phải vì chiều này “nhanh hơn”, mà trước hết vì nó đúng với phụ thuộc của công thức.

Lưới có thể đọc từng hàng rồi bỏ hàng đó sau khi xử lý. Không cần lưu toàn bộ ký tự đầu vào.

### 6.3. Lời giải C++17 hoàn chỉnh

```cpp
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int R, C;
    if (!(std::cin >> R >> C)) return 0;

    constexpr int32_t MOD = 1'000'000'007;
    std::vector<int32_t> dp(C, 0);
    dp[0] = 1;

    for (int r = 0; r < R; ++r) {
        std::string row;
        std::cin >> row;

        for (int c = 0; c < C; ++c) {
            if (row[c] == '#') {
                dp[c] = 0;
            } else if (c > 0) {
                int64_t ways =
                    static_cast<int64_t>(dp[c]) + dp[c - 1];
                if (ways >= MOD) ways -= MOD;
                dp[c] = static_cast<int32_t>(ways);
            }
        }
    }

    std::cout << dp[C - 1] << '\n';
    return 0;
}
```

Mã giả định đầu vào hợp lệ theo đề, đặc biệt `R, C ≥ 1` và mỗi hàng đủ `C` ký tự.

Vì mỗi số hạng đã thuộc `[0, MOD - 1]`, tổng nhỏ hơn `2 × MOD`. Một lần trừ modulo là đủ. Phép cộng dùng kiểu 64 bit để diễn đạt rõ việc tính trung gian.

Khởi tạo `dp[0] = 1` đưa một đường đi ban đầu vào ô xuất phát. Nếu ô đó bị chặn, nhánh xử lý `#` lập tức đưa nó về 0.

### 6.4. Theo dõi một ví dụ

Đầu vào:

```text
3 3
...
.#.
...
```

Trạng thái sau mỗi hàng:

| Thời điểm | dp[0] | dp[1] | dp[2] |
|---|---:|---:|---:|
| Trước khi đọc hàng | 1 | 0 | 0 |
| Sau hàng 0 | 1 | 1 | 1 |
| Sau hàng 1 | 1 | 0 | 1 |
| Sau hàng 2 | 1 | 1 | 2 |

Kết quả là `2`.

- Thời gian: `O(R × C)`, không giảm so với bảng đầy đủ.
- Bộ nhớ phụ: `O(C)`, gồm mảng DP và một hàng đầu vào.
- Với `C = 5000`, phần tử DP chiếm 20.000 byte, hàng ký tự thêm khoảng 5.000 byte nội dung; chưa tính đối tượng quản lý và dung lượng dự phòng.

Ta vừa giảm lượng bộ nhớ, vừa tái sử dụng một vùng DP nhỏ qua nhiều hàng. Tuy nhiên, phép nén này làm mất các hàng trạng thái cũ. Nếu bài yêu cầu truy vết đường đi hay trả lời truy vấn về mọi ô sau cùng, phải phân tích lại dữ liệu cần giữ.

### 6.5. Không sao chép chiều duyệt giữa các bài DP

Cùng một mảng một chiều không có nghĩa là luôn duyệt tăng:

- Ở bài lưới này, cần trạng thái mới bên trái nên duyệt cột tăng.
- Với ba lô 0/1 dạng `dp[w] = max(dp[w], dp[w - weight] + value)`, thường phải duyệt trọng lượng giảm để một vật không bị dùng nhiều lần trong cùng lượt.
- Với công thức cần đồng thời cả hai phía của hàng cũ, một mảng có thể chưa đủ; cần biến giữ trạng thái hoặc hai hàng.

Câu hỏi quyết định là: **mỗi lần đọc cần giá trị của thế hệ nào, và giá trị đó đã bị ghi đè chưa?**

## 7. Đồ thị tĩnh: gom danh sách kề vào vùng liên tục

Với đồ thị, `vector<vector<int>>` thường là lựa chọn đơn giản và đủ tốt. Tuy nhiên, khi có nhiều đỉnh, nhiều cạnh và thường quét toàn bộ hàng xóm, cần xem xét chi phí của nhiều container và nhiều lần cấp phát.

Một biểu diễn gọn cho đồ thị tĩnh là **CSR**, tức lưu mọi đích cạnh trong một mảng và dùng mảng mốc để biết đoạn cạnh của từng đỉnh:

```text
Các cạnh đi ra từ u nằm trong:
to[offset[u] ... offset[u + 1] - 1]
```

Ví dụ, đồ thị có cạnh:

```text
0 → 2
0 → 1
2 → 3
```

Có thể biểu diễn:

```text
offset = [0, 2, 2, 3, 3]
to     = [2, 1, 3]

Đỉnh 0: đoạn [0, 2), có đích 2 và 1.
Đỉnh 1: đoạn [2, 2), không có cạnh đi ra.
Đỉnh 2: đoạn [2, 3), có đích 3.
Đỉnh 3: đoạn [3, 3), không có cạnh đi ra.
```

### 7.1. Xây dựng từ danh sách cạnh

Đoạn mã sau dùng chỉ số đỉnh từ `0` đến `n - 1`. Giả sử `n ≥ 0`, mọi đầu mút hợp lệ và kích thước cấp phát nằm trong giới hạn.

```cpp
#include <cstddef>
#include <utility>
#include <vector>

struct CSR {
    std::vector<std::size_t> offset;
    std::vector<int> to;
};

CSR build_csr(
    int n,
    const std::vector<std::pair<int, int>>& edges
) {
    CSR g;
    g.offset.assign(static_cast<std::size_t>(n) + 1, 0);
    g.to.resize(edges.size());

    for (const auto& e : edges) {
        ++g.offset[static_cast<std::size_t>(e.first) + 1];
    }

    for (int u = 0; u < n; ++u) {
        g.offset[u + 1] += g.offset[u];
    }

    // cursor thay đổi khi ghi; offset phải giữ nguyên làm mốc.
    std::vector<std::size_t> cursor = g.offset;
    for (const auto& e : edges) {
        g.to[cursor[e.first]++] = e.second;
    }

    return g;
}
```

Duyệt hàng xóm:

```cpp
for (std::size_t p = g.offset[u]; p < g.offset[u + 1]; ++p) {
    int v = g.to[p];
    // Xử lý cạnh u -> v.
}
```

Xây dựng mất `O(n + m)` thời gian. Cấu trúc kết quả giữ `n + 1` mốc và `m` đích cạnh. Đỉnh không có cạnh được biểu diễn bằng một đoạn rỗng.

### 7.2. Lợi ích và giới hạn

- Danh sách kề của một đỉnh là một đoạn liên tục.
- Không cần một vùng cấp phát phần tử riêng cho mỗi đỉnh.
- Khi quét các đỉnh theo thứ tự, các đoạn cạnh cũng nằm nối tiếp.
- Thêm hoặc xóa cạnh sau khi xây dựng không thuận tiện vì có thể làm thay đổi các mốc.

CSR phù hợp nhất khi đồ thị không đổi trong quá trình giải. Nó không bảo đảm mọi lần chạy BFS hay DFS đều truy cập hoàn toàn tuần tự: thứ tự lấy đỉnh từ hàng đợi hoặc ngăn xếp vẫn có thể khiến chương trình nhảy giữa các đoạn.

Với đồ thị vô hướng, thường phải lưu mỗi cạnh đầu vào thành hai cung. Khi đó hãy tính bộ nhớ theo `2m` đích cạnh, không phải `m`.

Ở mã xây dựng trên, đỉnh bộ nhớ còn bao gồm `edges` và `cursor`. Trên một môi trường có `size_t` 8 byte và `int` 4 byte, phần tử của cấu trúc cuối chiếm:

```text
8 × (n + 1) + 4 × m byte
```

Đây không phải công thức cố định cho mọi máy. Nếu dùng mốc 32 bit để giảm bộ nhớ, phải chứng minh tổng số cung và mọi mốc đều nằm trong miền giá trị của kiểu đó.

## 8. Chọn độ rộng phần tử và kiểu đánh dấu

### 8.1. Chọn theo miền giá trị, không chỉ theo tên biến

Một mảng chỉ số có thể dùng số nguyên 32 bit nếu mọi chỉ số và giá trị đặc biệt đều biểu diễn được. Tổng trọng số đường đi có thể vẫn cần 64 bit dù mỗi trọng số cạnh vừa 32 bit.

Cần tách hai quyết định:

1. Kiểu dùng để **lưu mỗi phần tử**.
2. Kiểu dùng cho **phép tính trung gian**.

Ví dụ, lưu trọng số trong `int32_t` nhưng cộng dồn trong `int64_t` là hợp lý nếu đã kiểm tra cận tổng. Tương tự, phép nhân để cấp phát phải thực hiện trong kiểu đủ rộng ngay từ đầu.

Không đổi sang kiểu không dấu chỉ để có thêm miền dương nếu thuật toán còn cần giá trị `-1`. Các phép so sánh trộn kiểu có dấu và không dấu cũng cần được kiểm soát.

### 8.2. Một byte hay một bit cho mỗi cờ?

Nếu cần đánh dấu `visited`:

- `vector<uint8_t>` có cách truy cập phần tử trực tiếp, mỗi phần tử 1 byte.
- `vector<bool>` là dạng chuyên biệt có thể đóng gói bit; phần tử truy cập không hoạt động như tham chiếu `bool&` thông thường.
- Một mảng các từ 64 bit cho phép chủ động đóng gói và thực hiện phép toán theo khối bit.

Đóng gói bit có thể giảm mạnh dung lượng của tập cờ và tăng tính cục bộ. Đổi lại, đọc hoặc sửa một bit riêng lẻ cần thao tác mặt nạ; tốc độ thực tế phụ thuộc mẫu xử lý.

Nếu phép tính vốn xử lý nhiều cờ đồng thời bằng AND, OR hoặc dịch bit, biểu diễn theo bit còn có thể giảm số phép toán. Nếu chỉ cần một mảng nhỏ để đánh dấu, dạng một byte thường dễ cài đặt và kiểm tra hơn.

Đừng giả định `vector<bool>` luôn nhanh hơn hoặc luôn chậm hơn. Chọn nó khi lợi ích về dung lượng hoặc phép toán bit có ý nghĩa với bài toán cụ thể.

## 9. Những chi phí dễ bị bỏ sót

### Cấp phát lặp trong vòng lặp nóng

Nếu biết kích thước cuối, có thể tạo mảng đúng kích thước ngay. Nếu sẽ thêm phần tử bằng `push_back`, `reserve` có thể tránh nhiều lần cấp phát lại:

```cpp
std::vector<int> order;
order.reserve(n); // Chưa tạo ra n phần tử.
for (int i = 0; i < n; ++i) {
    order.push_back(i);
}
```

Sau `reserve(n)`, không được ghi `order[i]` khi `i ≥ order.size()`. Muốn truy cập trực tiếp đủ `n` phần tử, dùng `resize(n)` hoặc khởi tạo `vector<int> order(n)`.

Không gọi `reserve(size() + 1)` trước mỗi lần thêm: cách đó có thể phá lợi ích tăng dung lượng theo cấp số nhân của container.

### Sao chép container ngoài ý muốn

Khi chỉ đọc một mảng lớn, truyền bằng tham chiếu hằng thay vì truyền giá trị:

```cpp
int64_t sum_values(const std::vector<int32_t>& values) {
    int64_t result = 0;
    for (int32_t x : values) result += x;
    return result;
}
```

Trong vòng lặp qua đối tượng lớn, `const auto&` cũng tránh sao chép phần tử. Với số nguyên nhỏ, truyền bằng giá trị thường là cách viết tự nhiên.

### Giữ bộ nhớ sau khi đã hết nhu cầu

`vector::clear()` xóa các phần tử nhưng không nhất thiết trả lại phần dung lượng đã cấp phát. Trong nhiều bài, việc giữ dung lượng để tái sử dụng qua nhiều ca kiểm thử là có lợi.

Nếu cần giảm bộ nhớ sống trước một bước lớn khác, tổ chức phạm vi biến để container bị hủy là một cách rõ ràng. Đừng dựa vào `shrink_to_fit()` như một cam kết chắc chắn sẽ thu hồi bộ nhớ theo đúng mong muốn.

### Ghi lại toàn bộ mảng khi chỉ cần một phần

Khởi tạo một bảng lớn tốn thời gian tương ứng với số ô được ghi. Tránh xóa toàn bộ cấu trúc trong mỗi truy vấn nếu chỉ một vùng nhỏ thật sự thay đổi. Có thể lưu danh sách các vị trí đã chạm tới rồi khôi phục chúng, nhưng phải tính cả bộ nhớ và chi phí quản lý danh sách này.

Không bỏ khởi tạo khi thuật toán vẫn có thể đọc giá trị chưa được gán. Tối ưu không được biến một chương trình xác định thành chương trình đọc dữ liệu không hợp lệ.

## 10. Quy trình áp dụng trong một bài thi

### Bước 1: Viết lời giải và ràng buộc

Xác định thuật toán, cận thời gian và dữ liệu thật sự cần. Nếu chưa biết vì sao công thức đúng, đừng nén trạng thái chỉ vì thấy một mẫu mã ngắn.

### Bước 2: Lập bảng bộ nhớ tại thời điểm xấu nhất

Ghi số phần tử, kiểu, dung lượng dự phòng và thời điểm tồn tại của từng cấu trúc. Tính cả số cung thay vì số cạnh nếu đồ thị vô hướng lưu hai chiều.

### Bước 3: Tối ưu theo lợi ích dự kiến

Một thứ tự thường hợp lý:

1. Bỏ trạng thái hoặc bản sao không cần.
2. Chọn kiểu lưu đủ nhỏ nhưng vẫn đúng.
3. Dùng mảng đặc hoặc mảng phẳng khi phù hợp.
4. Đổi thứ tự truy cập để đi liên tiếp.
5. Xem xét SoA, CSR, đóng gói bit hoặc duyệt theo khối.

Không phải bài nào cũng cần đủ năm bước.

### Bước 4: Kiểm tra tính đúng riêng với hiệu năng

Với quy hoạch động nén, tự viết ý nghĩa của mảng trước và sau mỗi cập nhật. Với mảng phẳng, kiểm tra các góc và ranh giới giữa hai hàng. Với SoA, kiểm tra mọi mảng còn cùng ánh xạ. Với CSR, kiểm tra đỉnh cô lập và mốc cuối bằng tổng số cung.

Nên đối chiếu kết quả trên ca nhỏ với một cách cài đặt đơn giản hơn trước khi dùng ca cực đại để đo tốc độ.

### Bước 5: Đo đúng phần cần đo

Khi so sánh hai biểu diễn:

- Dùng cùng đầu vào và cùng thiết lập biên dịch.
- Đo nhiều lần, không kết luận từ một lượt nhiễu.
- Tách thời gian dựng cấu trúc khỏi thời gian xử lý nếu muốn hiểu nguồn khác biệt.
- Dùng dữ liệu có kích thước và phân bố gần ca xấu nhất.
- Quan sát cả thời gian và đỉnh bộ nhớ.
- Bảo đảm kết quả tính toán được sử dụng; một phép tính không có ảnh hưởng quan sát được có thể bị trình biên dịch loại bỏ.

Nếu nhập dữ liệu chiếm gần hết thời gian, tối ưu một vòng quét ngắn có thể không thay đổi đáng kể tổng thời gian. Kết quả chấm phụ thuộc cả môi trường, nên không suy ra bảo đảm vượt giới hạn thời gian chỉ từ một lần đo trên máy cá nhân.

## 11. Bài tập tự kiểm tra

Hãy trả lời trước khi xem phần đối chiếu.

### Bài 1: Chọn chiều duyệt

Một ma trận `R × C` lưu trong `vector<int32_t>` theo công thức `r × C + c`. Cần tìm giá trị lớn nhất trong toàn bộ ma trận, không có phụ thuộc giữa các ô.

- Vòng lặp trong nên tăng `r` hay `c`?
- Đổi chiều duyệt có làm thay đổi độ phức tạp tiệm cận không?

### Bài 2: Tính dung lượng

Một bảng DP có 6.000 hàng và 6.000 cột, mỗi ô lưu `int32_t`. Giới hạn bộ nhớ là 128 MiB.

- Chỉ riêng phần tử bảng có vừa giới hạn không?
- Nếu công thức chỉ cần hàng trước và các ô đã tính bên trái, một hàng DP cần bao nhiêu byte?
- Ngoài kích thước mảng, phải chứng minh điều gì để nén xuống một hàng?

### Bài 3: Chọn AoS hoặc SoA

Có một triệu đối tượng, mỗi đối tượng có điểm, cha và trọng số. Chương trình lặp 20 lần; mỗi lần chỉ kiểm tra điểm của mọi đối tượng. Cha và trọng số chỉ được dùng trong một lượt cuối.

- Biểu diễn nào đáng thử trước?
- Nếu phải sắp xếp đối tượng theo điểm, rủi ro gì xuất hiện khi dùng nhiều mảng riêng?

### Bài 4: Đỉnh bộ nhớ của đồ thị

Bạn xây CSR từ danh sách cạnh đã nằm trong RAM. Sau khi xây xong, CSR có vẻ nhỏ hơn danh sách kề cũ.

- Có thể kết luận ngay đỉnh bộ nhớ đã giảm không?
- Một đồ thị vô hướng có `m` cạnh đầu vào thường cần bao nhiêu phần tử đích cạnh?

### Tự đối chiếu

1. Tăng `c` trong vòng lặp trong để đọc liên tiếp theo hàng. Cả hai thứ tự đều là `O(R × C)`; khác biệt chủ yếu nằm ở mẫu truy cập.
2. Bảng cần `6000 × 6000 × 4 = 144.000.000` byte, khoảng `137,33 MiB`, nên không vừa 128 MiB. Một hàng cần `24.000` byte. Phải chứng minh giá trị cần đọc chưa bị ghi đè và chiều cập nhật đúng với phụ thuộc.
3. SoA đáng thử vì các lượt quét chủ yếu chỉ cần mảng điểm. Khi sắp xếp, phải giữ đồng bộ cha và trọng số của cùng một đối tượng; sắp xếp riêng điểm sẽ làm mất quan hệ đó.
4. Không. Đỉnh có thể xuất hiện lúc danh sách cạnh cũ, CSR mới và mảng tạm cùng tồn tại. Đồ thị vô hướng thường cần `2m` đích cạnh khi lưu mỗi cạnh thành hai cung.

## 12. Ghi nhớ

Tối ưu bộ nhớ không chỉ là “dùng ít byte hơn”. Hãy chọn dữ liệu cần giữ, đặt chúng theo mẫu sử dụng và truy cập theo thứ tự tận dụng được vùng nhớ vừa dùng.

Ba câu hỏi trước khi nộp bài:

- **Có dữ liệu nào đang lưu nhưng không còn cần không?**
- **Những phần tử được dùng gần nhau trong thời gian có nằm gần nhau trong bộ nhớ không?**
- **Thay đổi biểu diễn hoặc thứ tự cập nhật có giữ đúng ý nghĩa của từng trạng thái không?**

Ưu tiên một thay đổi đơn giản, có lý do và kiểm chứng được hơn một mẹo tối ưu khó đọc nhưng chưa cho thấy lợi ích.
