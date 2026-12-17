# Khử Gauss trên số thực, modulo nguyên tố và trường nhị phân

## 1. Bài toán và mục tiêu trong lập trình thi đấu

Cho `m` phương trình tuyến tính với `n` ẩn:

```text
a[0][0] * x[0] + ... + a[0][n-1] * x[n-1] = b[0]
...
a[m-1][0] * x[0] + ... + a[m-1][n-1] * x[n-1] = b[m-1]
```

Ta cần biết hệ vô nghiệm, có đúng một nghiệm hay có nhiều nghiệm; nếu có nghiệm, thường phải xuất một nghiệm, đếm nghiệm hoặc mô tả toàn bộ nghiệm.

Khử Gauss áp dụng được khi các hệ số nằm trong một **trường**: có phép cộng, trừ, nhân và chia cho mọi phần tử khác 0. Ba trường hợp thường gặp trong đề thi là:

| Miền tính toán | Phép cộng/trừ | Chia cho phần tử khác 0 | Lưu ý quyết định |
| --- | --- | --- | --- |
| Số thực, mô phỏng bằng `double` | Cộng/trừ số thực | Chia số thực | Có sai số làm tròn, cần chọn pivot và ngưỡng |
| Modulo số nguyên tố `p` | Cộng/trừ rồi lấy modulo | Nhân với nghịch đảo modulo | Tính chính xác nếu tránh tràn số |
| GF(2), trường có hai phần tử | XOR | Chỉ chia cho 1, nên không phải làm gì | Có thể XOR cả hàng bằng bitset |

Điểm chung là cấu trúc thuật toán. Điểm khác nằm ở phép toán trên hàng và cách nhận diện số 0. Không được dùng nguyên xi mã số thực cho hệ modulo hoặc ngược lại.

Sau bài này, bạn cần tự chọn được phiên bản phù hợp với đề, phân tích thời gian và bộ nhớ, cài đặt cho hệ chữ nhật, và tạo ca kiểm thử để phân biệt lỗi thuật toán với lỗi số học.

## 2. Ma trận mở rộng và các phép biến đổi hợp lệ

Viết hệ dưới dạng `A x = b`, rồi ghép vế phải thành cột cuối:

```text
[A | b] có m hàng và n + 1 cột.
Cột 0..n-1: hệ số các ẩn.
Cột n: vế phải, không phải một ẩn.
```

Ba phép biến đổi hàng không làm đổi tập nghiệm:

1. Đổi chỗ hai hàng.
2. Nhân một hàng với một phần tử khác 0.
3. Cộng vào một hàng một bội của hàng khác.

Lý do là mỗi phép đều có phép đảo. Chẳng hạn, sau `R[i] -= factor * R[r]`, cộng lại cùng bội đó sẽ khôi phục hàng cũ.

**Pivot** là phần tử được chọn để khử một cột. Với thuật toán dưới đây, mỗi cột pivot gắn với một ẩn cơ sở và một hàng riêng. Cột không có pivot ứng với một ẩn tự do.

### Gauss và Gauss–Jordan

- Gauss thông thường chỉ khử dưới pivot, tạo dạng bậc thang rồi thế ngược.
- Gauss–Jordan khử cả trên lẫn dưới pivot và chuẩn hóa pivot thành 1. Việc đọc nghiệm và dựng các hướng tự do thuận tiện hơn.

Bài này dùng **Gauss–Jordan** cho cả ba miền để giữ cùng một cách đọc kết quả. Cả hai cách đều có độ phức tạp bậc ba khi hệ là ma trận vuông đặc.

## 3. Khung thuật toán chung cho hệ chữ nhật

Dùng `row` là hàng pivot tiếp theo, ban đầu bằng 0. Duyệt `col` từ 0 đến `n - 1`:

```text
where[0..n-1] = -1
row = 0

với mỗi cột col, khi row < m:
    tìm hàng sel trong [row, m) có a[sel][col] khác 0
    nếu không tìm được:
        bỏ qua cột này; đây chưa phải kết luận vô nghiệm

    đổi hàng sel và row
    chia hàng row cho a[row][col] để pivot bằng 1
    với mọi i khác row:
        factor = a[i][col]
        hàng i -= factor * hàng row

    where[col] = row
    row += 1
```

Trong số thực, ưu tiên hàng có trị tuyệt đối lớn nhất ở cột đang xét. Trong trường hữu hạn, bất kỳ pivot khác 0 nào cũng hợp lệ, không có ý nghĩa “pivot lớn hơn thì ổn định hơn”.

Sau khi khử:

- `where[j] != -1`: ẩn `x[j]` có pivot ở hàng `where[j]`.
- `where[j] == -1`: ẩn `x[j]` tự do.
- Số pivot `r` là hạng của ma trận hệ số `A` trong số học chính xác.

Cần duyệt đến cột thứ `n - 1`, không giả sử `m == n` và không chọn pivot ở cột vế phải.

### Bất biến giúp hiểu tính đúng đắn

Sau khi tìm được `r` pivot, các cột pivot đã được biến thành các cột đơn vị: bằng 1 ở hàng pivot của mình và bằng 0 ở mọi hàng còn lại. Các hàng chưa làm pivot có hệ số 0 ở những cột ấy.

Pivot tiếp theo lấy từ một hàng chưa dùng nên không phá các cột đơn vị trước. Do mỗi bước là biến đổi hàng khả nghịch, tập nghiệm được giữ nguyên. Khi không còn pivot, các hàng còn lại chỉ có thể cho một đẳng thức hiển nhiên hoặc một mâu thuẫn.

Đây là lập luận chính xác trên trường. Với `double`, ta chỉ có phiên bản xấp xỉ của các bất biến này.

## 4. Phân loại nghiệm và biểu diễn toàn bộ nghiệm

### 4.1. Phát hiện vô nghiệm trước

Một hàng dạng:

```text
0*x[0] + 0*x[1] + ... + 0*x[n-1] = c, với c khác 0
```

là mâu thuẫn. Khi đó hệ vô nghiệm, kể cả khi trước đó đã tìm được pivot cho tất cả các ẩn.

Ví dụ:

```text
x + y = 1
2x + 2y = 3
```

Trên số thực, lấy hàng thứ hai trừ hai lần hàng thứ nhất cho `0 = 1`.

Trong ký hiệu hạng, hệ có nghiệm khi và chỉ khi `rank(A) = rank([A|b])`. Khi cài đặt, kiểm tra hàng mâu thuẫn thường đơn giản hơn tính hai hạng riêng.

### 4.2. Một nghiệm đại diện

Nếu không có mâu thuẫn, đặt mọi ẩn tự do bằng 0. Với mỗi cột pivot `j`:

```text
x[j] = a[where[j]][n]
```

Công thức này dùng được vì đang dùng Gauss–Jordan với pivot đã chuẩn hóa thành 1.

### 4.3. Nghiệm duy nhất hoặc nhiều nghiệm

Với hệ có nghiệm:

- `r == n`: nghiệm duy nhất.
- `r < n`: có `n - r` ẩn tự do.

Số nghiệm phụ thuộc trường:

| Trường | Khi có `d = n - r` ẩn tự do |
| --- | --- |
| Số thực | Vô số nghiệm nếu `d > 0` |
| Modulo nguyên tố `p` | Chính xác `p^d` nghiệm |
| GF(2) | Chính xác `2^d` nghiệm |

Số phương trình không quyết định trực tiếp số nghiệm. Hệ nhiều phương trình hơn ẩn vẫn có thể có nghiệm duy nhất, nhiều nghiệm hoặc vô nghiệm.

### 4.4. Các hướng của không gian nghiệm thuần nhất

Gọi `x0` là nghiệm đại diện. Với mỗi cột tự do `f`, dựng một vector `v[f]`:

```text
v[f][f] = 1
mọi tọa độ tự do khác = 0
v[f][j] = -a[where[j]][f] với từng cột pivot j
```

Toàn bộ nghiệm là:

```text
x = x0 + tổng(t[f] * v[f])
```

Tham số `t[f]` chạy trong trường đang xét. Trên GF(2), dấu trừ chính là dấu cộng và phép cộng vector là XOR.

Ví dụ trên số thực:

```text
x + y + z = 3
2x + 2y + 2z = 6

x0 = (3, 0, 0)
v[y] = (-1, 1, 0)
v[z] = (-1, 0, 1)

(x, y, z) = (3, 0, 0) + s*(-1, 1, 0) + t*(-1, 0, 1)
```

Không được cộng `x0` vào từng vector cơ sở rồi gọi chúng là cơ sở của hệ thuần nhất: các vector hướng phải thỏa `A v = 0`.

## 5. Khử Gauss trên số thực

### 5.1. Tại sao cần chọn pivot?

Nếu chia cho một số rất nhỏ, sai số của các hệ số sau chuẩn hóa có thể bị khuếch đại. **Partial pivoting** chọn hàng có trị tuyệt đối lớn nhất trong cột đang xử lý, từ hàng pivot hiện tại trở xuống.

Đây là biện pháp thực dụng quan trọng, nhưng không bảo đảm mọi hệ đều được giải chính xác. Một hệ gần suy biến có thể rất nhạy: thay đổi cực nhỏ ở dữ liệu đầu vào cũng làm nghiệm thay đổi lớn.

Quy tắc thường dùng trong đề thi:

```text
coi x là 0 nếu abs(x) <= eps
```

`eps = 1e-9` chỉ là một lựa chọn khởi đầu cho dữ liệu có thang đo phù hợp, không phải hằng số đúng cho mọi đề.

### 5.2. Mã C++17

Đây là hàm giải, không kèm phần nhập/xuất vì định dạng từng đề khác nhau. Truyền số ẩn `n` tường minh để xử lý được cả trường hợp không có phương trình.

Quy ước chung cho các đoạn mã trong bài: `kind = 0` vô nghiệm, `1` duy nhất, `2` nhiều nghiệm. Chỉ đọc `x` khi `kind != 0`. Với số thực, đây là phân loại theo ngưỡng đang dùng.

```cpp
#include <bits/stdc++.h>
using namespace std;

struct RealResult {
    int kind;
    int rank;
    vector<double> x;
    vector<int> where;
};

RealResult gaussReal(vector<vector<double>> a,
                     int n, double eps = 1e-9) {
    int m = (int)a.size();
    assert(n >= 0 && eps > 0);
    for (const auto& line : a) {
        assert((int)line.size() == n + 1);
        for (double value : line) assert(isfinite(value));
    }

    vector<int> where(n, -1);
    int row = 0;

    for (int col = 0; col < n && row < m; ++col) {
        int sel = row;
        for (int i = row + 1; i < m; ++i)
            if (abs(a[i][col]) > abs(a[sel][col]))
                sel = i;

        if (abs(a[sel][col]) <= eps) continue;
        swap(a[sel], a[row]);

        double pivot = a[row][col];
        // Thao tác trên toàn bộ hàng mở rộng.
        for (int j = 0; j <= n; ++j)
            a[row][j] /= pivot;
        a[row][col] = 1.0;

        for (int i = 0; i < m; ++i) {
            if (i == row) continue;
            double factor = a[i][col];
            for (int j = 0; j <= n; ++j)
                a[i][j] -= factor * a[row][j];
            a[i][col] = 0.0;
        }

        where[col] = row;
        ++row;
    }

    for (int i = 0; i < m; ++i) {
        bool zeroLeft = true;
        for (int j = 0; j < n; ++j)
            if (abs(a[i][j]) > eps)
                zeroLeft = false;
        if (zeroLeft && abs(a[i][n]) > eps)
            return {0, row, {}, where};
    }

    vector<double> x(n, 0.0);
    for (int j = 0; j < n; ++j)
        if (where[j] != -1)
            x[j] = a[where[j]][n];

    return {row == n ? 1 : 2, row, x, where};
}
```

Hàm nhận ma trận theo giá trị nên không sửa dữ liệu gốc. Nếu muốn dựng cơ sở nghiệm, hãy trả thêm ma trận đã khử; `where` và `x` riêng lẻ chưa chứa đủ các hệ số của những hướng tự do.

### 5.3. Thang đo và kiểm tra phần dư

Ví dụ `1e-12 * x = 1e-12` có nghiệm duy nhất `x = 1`. Với ngưỡng tuyệt đối `1e-9`, mã trên có thể coi cả hai vế là 0. Vì vậy phải đọc giới hạn và bảo đảm của đề trước khi dùng mẫu này.

Các biện pháp cần cân nhắc:

- Đổi đơn vị hoặc chuẩn hóa các hàng để các hệ số không chênh lệch thang đo quá lớn. Nhân toàn bộ một phương trình với cùng một số khác 0 không đổi nghiệm, nhưng có thể đổi hành vi của ngưỡng tuyệt đối.
- Dùng `long double` nếu môi trường thực sự cung cấp độ chính xác cao hơn và chi phí phù hợp.
- Dùng chọn pivot theo tỉ lệ hàng khi bài yêu cầu xử lý nhiều thang đo.
- Nếu đề đòi phân loại hạng chính xác với hệ số nguyên/hữu tỉ, không coi `double` là bằng chứng chính xác. Cần một cách số học chính xác phù hợp giới hạn.

Sau khi có nghiệm ứng viên, thế lại vào **ma trận ban đầu**, không chỉ ma trận đã biến đổi. Với mỗi hàng, có thể đo:

```text
residual[i] = abs(tổng(a[i][j] * x[j]) - b[i])
scale[i]    = max(1, abs(b[i]) + tổng(abs(a[i][j]) * abs(x[j])))
error[i]    = residual[i] / scale[i]
```

So sánh phần dư tuyệt đối và tương đối với yêu cầu đề. Phần dư lớn báo nghiệm hoặc dữ liệu tính toán có vấn đề. Phần dư nhỏ không chứng minh nghiệm gần nghiệm thật nếu hệ rất kém điều kiện, cũng không chứng minh kết luận về hạng là chính xác.

Khi in nghiệm, số chữ số phải phù hợp sai số chấp nhận. Chỉ đổi giá trị rất gần 0 thành 0 khi trình bày để tránh `-0.000000`; không tùy tiện làm tròn trong quá trình khử.

## 6. Khử Gauss modulo số nguyên tố

### 6.1. Mỗi phép chia là nhân nghịch đảo

Cho `p` nguyên tố. Với `a != 0 (mod p)`, tồn tại duy nhất `inv(a)` sao cho:

```text
a * inv(a) ≡ 1 (mod p)
inv(a) = a^(p - 2) mod p
```

Ta tính lũy thừa bằng bình phương nhanh. Khi chuẩn hóa một hàng pivot, nhân mọi phần tử của hàng với `inv(pivot)`.

Mọi giá trị phải được chuẩn hóa về `[0, p - 1]`. Trong C++, `-1 % 5` bằng `-1`, không phải 4, nên cần sửa phần dư âm.

Không dùng `eps`, `abs` hay phép chia nguyên thông thường để xử lý pivot modulo.

### 6.2. Ví dụ modulo 5

```text
2x + y = 1
 x + y = 3
```

Ma trận ban đầu:

```text
[2  1 | 1]
[1  1 | 3]
```

Nghịch đảo của 2 modulo 5 là 3. Nhân hàng đầu với 3 rồi khử:

```text
[1  3 | 3]
[0  3 | 0]
```

Nghịch đảo của 3 là 2. Chuẩn hóa hàng thứ hai rồi khử phía trên:

```text
[1  0 | 3]
[0  1 | 0]
```

Nghiệm là `x = 3, y = 0`. Kiểm tra trên hệ gốc: `2*3 + 0 ≡ 1` và `3 + 0 ≡ 3` modulo 5.

### 6.3. Mã C++17 với miền modulo đã giới hạn rõ

Đoạn dưới giả sử **đề đã bảo đảm `p` nguyên tố và `2 <= p <= 1,000,000,007`**. Với miền này, tích của hai phần dư chuẩn hóa vừa trong `long long`. Hàm không tự kiểm tra tính nguyên tố.

```cpp
#include <bits/stdc++.h>
using namespace std;
using i64 = long long;

struct ModResult {
    int kind;
    int rank;
    vector<i64> x;
    vector<int> where;
};

i64 normalize(i64 x, i64 p) {
    x %= p;
    if (x < 0) x += p;
    return x;
}

i64 powerMod(i64 a, i64 e, i64 p) {
    i64 result = 1;
    while (e > 0) {
        if (e & 1) result = result * a % p;
        a = a * a % p;
        e >>= 1;
    }
    return result;
}

ModResult gaussPrime(vector<vector<i64>> a, int n, i64 p) {
    assert(n >= 0 && 2 <= p && p <= 1000000007LL);
    int m = (int)a.size();
    for (auto& line : a) {
        assert((int)line.size() == n + 1);
        for (i64& value : line) value = normalize(value, p);
    }

    vector<int> where(n, -1);
    int row = 0;

    for (int col = 0; col < n && row < m; ++col) {
        int sel = row;
        while (sel < m && a[sel][col] == 0) ++sel;
        if (sel == m) continue;
        swap(a[sel], a[row]);

        i64 inverse = powerMod(a[row][col], p - 2, p);
        for (int j = 0; j <= n; ++j)
            a[row][j] = a[row][j] * inverse % p;

        for (int i = 0; i < m; ++i) {
            if (i == row) continue;
            i64 factor = a[i][col];
            if (factor == 0) continue;
            for (int j = 0; j <= n; ++j) {
                i64 product = factor * a[row][j] % p;
                a[i][j] = normalize(a[i][j] - product, p);
            }
        }

        where[col] = row;
        ++row;
    }

    for (int i = 0; i < m; ++i) {
        bool zeroLeft = true;
        for (int j = 0; j < n; ++j)
            if (a[i][j] != 0)
                zeroLeft = false;
        if (zeroLeft && a[i][n] != 0)
            return {0, row, {}, where};
    }

    vector<i64> x(n, 0);
    for (int j = 0; j < n; ++j)
        if (where[j] != -1)
            x[j] = a[where[j]][n];

    return {row == n ? 1 : 2, row, x, where};
}
```

Nếu `p` lớn hơn miền đã nêu, phải phân tích lại tràn số trước khi nhân. Với bộ biên dịch hỗ trợ, `__int128` có thể dùng làm kiểu trung gian cho phép nhân 64-bit; không chỉ đổi kiểu của biến nhận kết quả sau khi tích đã tràn.

Để đếm nghiệm và xuất kết quả modulo một số `q` do đề yêu cầu, tính `p^(n-r) mod q`, không nhầm modulo của hệ `p` với modulo của đáp án `q`.

### 6.4. Vì sao không thay p bằng số hợp bất kỳ?

Modulo 6, phần tử 2 khác 0 nhưng không có nghịch đảo. Phương trình:

```text
2x ≡ 2 (mod 6)
```

có hai nghiệm `x = 1, 4` trong `[0, 5]`. Chia cả hai vế cho 2 như trên trường sẽ làm mất nghiệm.

Vì vậy thuật toán ở trên **không áp dụng tổng quát cho modulo hợp số**. Việc mọi pivot gặp được có khả nghịch trong một vài ví dụ không biến modulo hợp số thành trường.

## 7. Khử Gauss trên trường nhị phân GF(2)

### 7.1. Phương trình tuyến tính trở thành phương trình XOR

GF(2) gồm 0 và 1:

```text
0 + 0 = 0
0 + 1 = 1
1 + 1 = 0
```

Cộng và trừ đều là XOR. Phần tử khác 0 duy nhất là 1, đã có nghịch đảo bằng 1. Vì thế:

- Chọn bất kỳ hàng có bit 1 ở cột pivot.
- Không cần chuẩn hóa hàng.
- Nếu hàng khác cũng có bit 1 ở cột ấy, XOR hàng đó với hàng pivot.

Các mô hình thường gặp là công tắc bật/tắt, điều kiện chẵn lẻ và ràng buộc XOR giữa biến Boolean. Đây không phải hệ “OR”: hai lần tác động phải triệt tiêu nhau mới phù hợp GF(2).

### 7.2. Ví dụ ba biến

```text
x0 XOR x1 XOR x2 = 1
      x1 XOR x2 = 0
x0             = 1
```

Viết các bit theo thứ tự cột `x0, x1, x2`:

```text
[1 1 1 | 1]
[0 1 1 | 0]
[1 0 0 | 1]
```

XOR hàng cuối với hàng đầu tạo hàng giống hàng thứ hai. Sau pivot ở cột `x1`, thu được:

```text
[1 0 0 | 1]
[0 1 1 | 0]
[0 0 0 | 0]
```

Hệ có hạng 2, một ẩn tự do `x2`. Hai nghiệm là `(1,0,0)` và `(1,1,1)`.

### 7.3. Mã C++17 dùng bitset

Bit `j` là hệ số của `x[j]`; bit `n` là vế phải. Chỉ đặt các bit từ 0 đến `n`; các bit cao hơn phải bằng 0.

```cpp
#include <bits/stdc++.h>
using namespace std;

constexpr int MAXV = 2000;
using Bits = bitset<MAXV + 1>;

struct BinaryResult {
    int kind;
    int rank;
    vector<int> x;
    vector<int> where;
};

BinaryResult gaussBinary(vector<Bits> a, int n) {
    assert(0 <= n && n <= MAXV);
    int m = (int)a.size();
    vector<int> where(n, -1);
    int row = 0;

    for (int col = 0; col < n && row < m; ++col) {
        int sel = row;
        while (sel < m && !a[sel][col]) ++sel;
        if (sel == m) continue;
        swap(a[sel], a[row]);

        for (int i = 0; i < m; ++i)
            if (i != row && a[i][col])
                a[i] ^= a[row];

        where[col] = row;
        ++row;
    }

    for (int i = 0; i < m; ++i) {
        bool zeroLeft = true;
        for (int j = 0; j < n; ++j)
            if (a[i][j])
                zeroLeft = false;
        if (zeroLeft && a[i][n])
            return {0, row, {}, where};
    }

    vector<int> x(n, 0);
    for (int j = 0; j < n; ++j)
        if (where[j] != -1)
            x[j] = (int)a[where[j]][n];

    return {row == n ? 1 : 2, row, x, where};
}
```

Cách dựng một hàng từ các tác động, ví dụ công tắc `j` tác động lên đèn `i`:

```cpp
vector<Bits> a(m);  // Tất cả bit ban đầu đều bằng 0.
// Nếu công tắc j tác động một lần lên đèn i:
a[i].flip(j);
// Vế phải là trạng thái cần đổi, thuộc {0, 1}:
a[i][n] = initialState[i] ^ targetState[i];
```

Nếu danh sách có cùng tác động xuất hiện hai lần và ý nghĩa là “tác động hai lần”, phải dùng `flip` để hai lần triệt tiêu, không dùng `set` hai lần. Nếu đầu vào đã cho hệ số ma trận nhị phân, gán trực tiếp hệ số thay vì suy diễn số lần tác động.

### 7.4. Một nghiệm không nhất thiết là nghiệm tối ưu

Đặt ẩn tự do bằng 0 chỉ trả một nghiệm hợp lệ. Trong bài công tắc, nghiệm đó không nhất thiết dùng ít công tắc nhất.

Nếu cần tối thiểu số bit 1 và có `d` ẩn tự do nhỏ, có thể dựng các hướng tự do rồi duyệt `2^d` tổ hợp để tối ưu. Chi phí tăng theo hàm mũ của `d`, không phải của hạng. Nếu `d` lớn, khử Gauss đơn thuần chưa giải quyết được mục tiêu tối ưu.

Tương tự, số `2^d` có thể vượt kiểu 64-bit. Không dùng `1LL << d` khi `d` có thể lớn hoặc phép dịch vượt miền an toàn; dùng lũy thừa modulo, số nguyên lớn hoặc dạng biểu diễn mà đề yêu cầu.

## 8. Hạng và nghiệm phụ thuộc trường đang xét

Cùng một ma trận số nguyên có thể cho kết quả khác nhau khi đổi trường:

```text
x + y = 1
x - y = 0
```

- Trên số thực: nghiệm duy nhất `x = y = 1/2`.
- Modulo 5: nghiệm duy nhất `x = y = 3`, vì `2*3 ≡ 1`.
- Trên GF(2): dấu trừ trùng dấu cộng, nên hai phương trình trở thành `x XOR y = 1` và `x XOR y = 0`. Hệ vô nghiệm.

Ma trận hệ số có định thức `-2`: khác 0 trên số thực và modulo 5, nhưng bằng 0 modulo 2. Do đó không được suy ra hạng trên số thực chỉ từ một lần tính hạng modulo một số nguyên tố tùy chọn.

## 9. Phân tích thời gian và bộ nhớ trước khi cài đặt

Đặt `r <= min(m,n)` là số pivot.

### Số thực và modulo nguyên tố

Mỗi pivot có thể cập nhật `m` hàng, mỗi hàng `n + 1` phần tử:

```text
Thời gian khử: O(m * (n + 1) * r)
Tìm pivot và kiểm tra: O(m * n)
Bộ nhớ ma trận: O(m * (n + 1))
```

Trường hợp đặc vuông `N x N`: thời gian `O(N^3)`, bộ nhớ `O(N^2)`.

Phiên bản modulo trong bài tính một nghịch đảo bằng lũy thừa nhanh cho mỗi pivot, cộng thêm `O(r log p)` phép toán modulo. Các hàm nhận ma trận theo giá trị nên có thêm một bản sao; cấp độ tiệm cận không đổi nhưng bộ nhớ thực tế tăng.

Không chỉ nhìn ký hiệu `O(N^3)`: phép nhân kèm modulo và phép chia số thực có chi phí khác nhau. Với hệ lớn, cần ước lượng số lần cập nhật và đo trên môi trường gần hệ thống chấm nếu có thể. Không có ngưỡng kích thước chạy kịp chung cho mọi máy và mọi giới hạn thời gian.

### GF(2) với đóng gói bit

Giả sử một từ máy chứa `w` bit. XOR một hàng dài `n + 1` bit cần khoảng `ceil((n + 1)/w)` phép toán từ máy, thay vì xử lý từng bit riêng.

Với độ rộng đóng gói vừa đủ, chi phí chính là:

```text
O(m * r * ceil((n + 1)/w) + m*n)
```

Trong mã `bitset<MAXV + 1>` ở trên, mỗi lần XOR xử lý độ rộng cố định `MAXV + 1`, nên phải thay `n + 1` bằng `MAXV + 1` trong phần chi phí XOR. Bộ nhớ cũng theo độ rộng cố định đó. Đừng đặt `MAXV` lớn hơn cần thiết nhiều lần rồi kỳ vọng chi phí theo số ẩn thực tế.

Ma trận ban đầu thưa chưa chắc vẫn thưa sau khi khử. Không tự suy ra khử Gauss sẽ nhanh chỉ vì đầu vào có ít hệ số khác 0.

## 10. Tự tạo ca kiểm thử và đọc kết quả chấm

### 10.1. Bộ kiểm thử có chủ đích

| Ca | Dữ liệu hoặc đặc điểm | Điều cần xác nhận |
| --- | --- | --- |
| Một ẩn, nghiệm duy nhất | `2x = 6` trên số thực | Trả `x = 3` |
| Phải đổi hàng | `y = 2; x + y = 3` | Không bỏ sót pivot cột đầu |
| Cột tự do ở đầu | `0*x + y = 2` | `x` tự do; `where[0] = -1` |
| Hai phương trình phụ thuộc | `x+y=3; 2x+2y=6` trên số thực | Hạng 1, không kết luận duy nhất |
| Hàng mâu thuẫn | `x+y=1; 2x+2y=3` trên số thực | Vô nghiệm |
| Dư phương trình nhưng nhất quán | `x=1; y=2; x+y=3` | Vẫn là nghiệm duy nhất |
| Đủ pivot nhưng có mâu thuẫn dư | `x=1; x=2` | Kiểm tra vô nghiệm trước khi kết luận |
| Hệ thuần nhất toàn 0 | Mọi hệ số và vế phải bằng 0 | Hạng 0; mọi ẩn tự do |
| Modulo có số âm | `-x=1` modulo 5 | `x=4`, không xuất phần dư âm |
| Khác trường | Ví dụ `x+y=1; x-y=0` | So sánh đúng ba kết quả ở mục 8 |
| GF(2), mâu thuẫn | `x XOR y=0; x XOR y=1` | Trả vô nghiệm |
| GF(2), nhiều nghiệm | Ví dụ ba biến ở mục 7 | Hạng 2, đúng 2 nghiệm |
| Số thực nhỏ hơn ngưỡng | `1e-12*x=1e-12` | Nhận ra giới hạn của ngưỡng tuyệt đối |

Nếu giao diện cho phép, thêm `m=0`, `n=0`, một phương trình `0=1`, và nhiều hàng/cột toàn 0. Với không có ẩn, hệ nhất quán có đúng một phép gán rỗng; đây là trường hợp `r == n == 0`.

### 10.2. Kiểm thử ngẫu nhiên có đối chiếu

Với modulo nhỏ hoặc GF(2), cách đối chiếu chắc chắn cho kích thước nhỏ là vét cạn mọi phép gán:

1. Sinh `A, b` nhỏ.
2. Liệt kê toàn bộ `p^n` hoặc `2^n` phép gán.
3. Đếm các phép gán thỏa hệ.
4. So với phân loại và công thức `p^(n-r)` khi hệ nhất quán.
5. Nếu hàm trả nghiệm, thế nghiệm đó lại vào hệ gốc.

Một cách sinh hệ có nghiệm là chọn trước `A` và `x*`, rồi tính `b = A*x*` trong đúng trường. Cách này bảo đảm tồn tại nghiệm nhưng **không** bảo đảm nghiệm duy nhất. Để tạo ca vô nghiệm chắc chắn, thêm hai hàng có cùng hệ số nhưng vế phải khác nhau trong trường đang xét.

Để kiểm tra tính bất biến, đổi thứ tự phương trình hoặc cộng một bội hàng này vào hàng khác. Với số học chính xác, phân loại và tập nghiệm phải giữ nguyên. Nghiệm đại diện mà hàm chọn có thể khác nếu cách chọn ẩn cơ sở thay đổi.

### 10.3. Khi hệ thống chấm không chấp nhận

- **Wrong Answer:** kiểm tra cột vế phải, phép chuẩn hóa modulo âm, đếm hạng thay vì đếm phương trình, kiểm tra mâu thuẫn và định dạng xuất. Với số thực, xem lại thang đo và sai số chấp nhận.
- **Time Limit Exceeded:** ước lượng lại số lần cập nhật; với GF(2), tránh khử từng bit nếu đóng gói bit phù hợp. Xem có yêu cầu nhiều test làm tổng kích thước lớn không.
- **Memory Limit Exceeded:** kiểm tra bản sao ma trận, giới hạn `MAXV`, số hàng và kiểu lưu trữ.
- **Runtime Error hoặc kết quả thất thường:** kiểm tra vượt chỉ số bit `n`, kích thước `n+1` của hàng, đọc sai định dạng, phép nhân tràn và phép dịch bit quá lớn.

Khi đề cho nhiều đáp án hợp lệ, đừng yêu cầu nghiệm đại diện trùng đáp án mẫu từng tọa độ. Hãy kiểm tra điều kiện đề hoặc dùng bộ chấm đặc biệt theo đúng quy định.

## 11. Bài tự luyện và phần tự đối chiếu

### Đề

1. Trên số thực, giải và mô tả toàn bộ nghiệm:
   `x + 2y - z = 4`, `2x + 4y - 2z = 8`.
2. Modulo 7, giải:
   `2x + y = 1`, `x + y = 3`.
3. Trên GF(2), giải và đếm nghiệm:
   `x0 XOR x1 = 1`, `x1 XOR x2 = 0`.
4. Một hệ GF(2) có 70 ẩn, hạng 63 và không có mâu thuẫn. Có bao nhiêu nghiệm? Nghiệm đặt các ẩn tự do bằng 0 có chắc ít bit 1 nhất không?
5. Vì sao kiểm tra “mọi cột đều có pivot” mà chưa kiểm tra hàng mâu thuẫn vẫn có thể kết luận sai?

Hãy tự dựng ma trận mở rộng, ghi các pivot và thế lại kết quả trước khi xem phần dưới.

### Tự đối chiếu

1. Hạng 1; đặt `y=s, z=t` thì `x=4-2s+t`. Một nghiệm là `(4,0,0)`; các hướng là `(-2,1,0)` và `(1,0,1)`.
2. Lấy phương trình đầu trừ phương trình sau được `x=-2≡5`; suy ra `y=3-5≡5`. Nghiệm duy nhất `(5,5)`.
3. Đặt `x2=t`; `x1=t`, `x0=1 XOR t`. Hai nghiệm là `(1,0,0)` và `(0,1,1)`.
4. Có `2^(70-63)=128` nghiệm. Không có bảo đảm tối thiểu số bit 1 từ việc đặt ẩn tự do bằng 0.
5. Ví dụ `x=1` và `x=2` trên số thực có pivot cho ẩn duy nhất nhưng sau khử còn hàng `0=1`.

## 12. Checklist trước khi nộp

- Đã chọn đúng trường: số thực, modulo nguyên tố hay GF(2).
- Đã lưu đủ `n+1` cột và không lấy vế phải làm cột pivot.
- Đã hỗ trợ hệ chữ nhật, cột không có pivot và hàng toàn 0.
- Đã kiểm tra vô nghiệm trước khi phân loại số nghiệm.
- Đã dùng nghịch đảo modulo thay phép chia nguyên, và có giới hạn chống tràn rõ ràng.
- Đã phân biệt một nghiệm hợp lệ với nghiệm tối ưu.
- Đã thế nghiệm vào hệ gốc; với số thực đã xem cả sai số và thang đo.
- Đã tính chi phí theo tổng dữ liệu của mọi test và theo độ rộng bitset thực sự.

Khử Gauss không chỉ là một đoạn mã ma trận: giá trị của nó trong thi đấu nằm ở việc chọn đúng miền số học, đọc đúng hạng và ẩn tự do, rồi kiểm chứng kết quả trong giới hạn thời gian, bộ nhớ và sai số của đề.
