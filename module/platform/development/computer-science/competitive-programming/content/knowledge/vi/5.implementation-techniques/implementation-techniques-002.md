# Phân biệt phép chia nguyên, chia làm tròn và phần dư

Nhiều lời giải sai không phải do chọn nhầm thuật toán mà do dùng sai ý nghĩa của phép chia. Cùng biểu thức `a / b`, ngôn ngữ, kiểu dữ liệu và dấu của các toán hạng có thể làm kết quả khác nhau. Một công thức đúng với số không âm có thể sai khi dữ liệu có số âm, hoặc bị tràn số trước khi tạo ra thương đúng.

Trong lập trình thi đấu, bạn cần xác định trước yêu cầu toán học: lấy phần nguyên theo hướng nào, có cần đủ số nhóm để chứa hết dữ liệu không, phần dư được dùng để kiểm tra chia hết hay làm chỉ số theo modulo? Sau đó mới chọn toán tử và cách cài đặt phù hợp.

## 1. Thương và phần dư phải được hiểu cùng nhau

Với các số nguyên `a`, `b`, trong đó `b ≠ 0`, một phép chia nguyên thường cho thương `q` và phần dư `r` thỏa:

```text
a = q × b + r
```

Phương trình này chưa xác định duy nhất `q`, `r` nếu không có thêm quy tắc về thương và phần dư. Hai quy ước phổ biến là:

- Chọn thương bằng cách bỏ phần lẻ về phía `0`.
- Chọn thương bằng cách làm tròn xuống về phía âm vô hạn.

Với `a = -7`, `b = 3`:

```text
Bỏ phần lẻ về 0: q = -2, r = -1 vì -7 = (-2) × 3 + (-1).
Làm tròn xuống:  q = -3, r =  2 vì -7 = (-3) × 3 + 2.
```

Cả hai đều thỏa phương trình, nhưng phục vụ các quy ước khác nhau. Vì vậy, không thể chỉ nói “chia lấy phần nguyên” mà không biết hướng làm tròn.

## 2. Ba hướng làm tròn cần phân biệt

Với giá trị thực `x`:

- **Làm tròn xuống**, ký hiệu `floor(x)`: số nguyên lớn nhất không lớn hơn `x`.
- **Làm tròn lên**, ký hiệu `ceil(x)`: số nguyên nhỏ nhất không nhỏ hơn `x`.
- **Cắt về 0**, thường gọi là truncation: bỏ phần lẻ theo hướng tiến về `0`.

| Giá trị | Cắt về `0` | `floor` | `ceil` |
| --- | --- | --- | --- |
| `7/3` | 2 | 2 | 3 |
| `-7/3` | -2 | -3 | -2 |
| `7/(-3)` | -2 | -3 | -2 |
| `(-7)/(-3)` | 2 | 2 | 3 |
| `6/3` | 2 | 2 | 2 |
| `-6/3` | -2 | -2 | -2 |

Khi thương toán học không âm, cắt về `0` trùng làm tròn xuống. Khi thương âm và không nguyên, hai cách khác nhau một đơn vị. Đây là lý do nhiều công thức có vẻ luôn đúng trên dữ liệu dương nhưng thất bại ngay khi thêm số âm.

“Làm tròn lên” ở đây là về phía dương vô hạn. Nó không có nghĩa luôn tăng trị tuyệt đối. Chẳng hạn, `ceil(-7/3) = -2`, không phải `-3`.

## 3. Hành vi của một số toán tử thường dùng

### 3.1. C++ với toán hạng nguyên

Trong C++ hiện đại, chia hai số nguyên bằng `/` cho thương cắt về `0`, khi phép chia xác định và kết quả biểu diễn được. Phần dư `%` thỏa quan hệ với thương đó.

```cpp
7 / 3     // 2
-7 / 3    // -2
7 % 3     // 1
-7 % 3    // -1
```

Nếu phần dư khác `0`, nó có cùng dấu với số bị chia trong phép chia nguyên có dấu này.

Chia hoặc lấy phần dư cho `0` không hợp lệ. Cũng phải chú ý trường hợp giá trị nhỏ nhất của một kiểu số nguyên có dấu chia cho `-1`: thương dương tương ứng có thể không biểu diễn được trong chính kiểu đó. Không được coi phép chia là luôn an toàn chỉ vì mẫu khác `0`.

Kiểu toán hạng quyết định phép chia được thực hiện thế nào:

```cpp
double x = 7 / 3;       // Phep chia nguyen cho 2, sau do gan thanh 2.0.
double y = 7.0 / 3;     // Phep chia so thuc.
double z = static_cast<double>(7) / 3;
```

Đổi kiểu của biến nhận không khôi phục phần lẻ đã bị bỏ trước khi gán.

### 3.2. Python

Trong Python, `/` và `//` là hai toán tử khác nhau:

```python
7 / 3       # chia thong thuong, ket qua la so thuc
7 // 3      # 2
-7 // 3     # -3
7 % 3       # 1
-7 % 3      # 2
```

Với hai toán hạng nguyên, `//` thực hiện chia làm tròn xuống. `%` tương ứng với quy tắc đó; phần dư khác `0` có cùng dấu với mẫu số.

```python
7 // -3     # -3
7 % -3      # -2
```

Nếu dùng modulo dương, phần dư của Python nằm từ `0` đến `m - 1`. Tuy nhiên, các kết luận về số nguyên chính xác ở đây giả sử toán hạng là số nguyên. Khi đưa số thực vào, cần xét thêm biểu diễn xấp xỉ.

Không nên dùng `int(a / b)` để tạo một hàm chia nguyên chính xác cho số nguyên lớn: `/` chuyển sang phép chia số thực, có thể mất độ chính xác hoặc không biểu diễn được giá trị. Dùng các phép toán nguyên để thực hiện đúng quy tắc cần thiết.

### 3.3. Không suy quy tắc của ngôn ngữ này sang ngôn ngữ khác

Khi chuyển mã, phải xem lại phép chia có số âm và modulo. Cùng một ý tưởng dùng chỉ số chu kỳ có thể chạy đúng ở Python nhưng tạo chỉ số âm khi chép nguyên sang C++.

Cũng cần tránh trộn số có dấu với số không dấu mà chưa hiểu quy tắc chuyển kiểu. Phép chuyển có thể làm một giá trị âm thành một số không dấu rất lớn trước khi chia hoặc so sánh. Việc đổi kiểu để loại cảnh báo không thay thế phân tích miền giá trị.

## 4. Chia không âm: các công thức đơn giản và miền áp dụng

Giả sử `a ≥ 0`, `b > 0`.

### 4.1. Chia làm tròn xuống

Với phép chia nguyên cắt về `0`, do thương không âm nên:

```text
floor(a/b) = a / b
```

Ví dụ, có `17` sản phẩm, mỗi hộp phải chứa đủ `5` sản phẩm. Số hộp đầy là `17 / 5 = 3`; còn dư `2` sản phẩm.

### 4.2. Chia làm tròn lên

Nếu cần số hộp đủ chứa hết `17` sản phẩm, mỗi hộp tối đa `5`, phải dùng `4` hộp:

```text
ceil(17/5) = 4
```

Công thức quen thuộc là:

```text
(a + b − 1) / b
```

Nó đúng về toán học cho `a ≥ 0`, `b > 0`, nhưng phép cộng có thể vượt phạm vi kiểu số cố định dù thương cuối vẫn biểu diễn được.

Một cách tránh cộng lớn là:

```cpp
std::int64_t groups = a / b + (a % b != 0);
```

Hoặc viết tách để làm rõ ý nghĩa:

```text
q = a / b
Nếu còn phần dư:
    q = q + 1
```

Số nhóm gồm các nhóm đầy và một nhóm thêm nếu còn phần tử. Với `a = 0`, kết quả là `0`, phù hợp với bài không cần nhóm rỗng.

### 4.3. Vì sao không dùng công thức này máy móc với số âm?

Trong C++, với `a = -7`, `b = 3`:

```text
a / b + (a % b != 0) = -2 + 1 = -1
```

Nhưng `ceil(-7/3) = -2`. Điều kiện “có phần dư thì cộng một” chỉ đúng cho miền không âm của công thức này.

Muốn xử lý số âm, phải xét dấu và quy tắc của phép chia nền.

## 5. Chia làm tròn đúng với mẫu dương và tử có thể âm

Nhiều bài có mẫu `b > 0` nhưng tử `a` có thể âm, ví dụ chia tọa độ thành các ô hoặc tính số bội trong một khoảng. Với C++, đặt:

```text
q = a / b
r = a % b
```

Do phép chia nền cắt về `0`:

- Nếu `r < 0`, thương toán học là số âm không nguyên; `floor` cần giảm `q` một đơn vị.
- Nếu `r > 0`, thương toán học là số dương không nguyên; `ceil` cần tăng `q` một đơn vị.
- Nếu `r = 0`, thương đã chính xác.

Cài đặt C++17:

```cpp
#include <cstdint>
#include <stdexcept>

std::int64_t floor_div_positive(std::int64_t a, std::int64_t b) {
    if (b <= 0) {
        throw std::invalid_argument("b must be positive");
    }

    std::int64_t q = a / b;
    std::int64_t r = a % b;
    if (r < 0) {
        --q;
    }
    return q;
}

std::int64_t ceil_div_positive(std::int64_t a, std::int64_t b) {
    if (b <= 0) {
        throw std::invalid_argument("b must be positive");
    }

    std::int64_t q = a / b;
    std::int64_t r = a % b;
    if (r > 0) {
        ++q;
    }
    return q;
}
```

Hai hàm cố ý giới hạn mẫu dương. Trong bài bảo đảm `b > 0`, có thể tin vào tiền điều kiện khi cài lời giải; kiểm tra trong hàm ở đây giúp nêu rõ giao diện. Không được gọi chúng với mẫu âm rồi mong cùng công thức vẫn đúng.

Vì `b > 0`, không gặp trường hợp mẫu `-1` gây tràn với giá trị nhỏ nhất. Việc điều chỉnh thương cũng không đi ra ngoài phạm vi 64 bit: ở biên cực trị có thể đạt thương cực trị với chia hết, còn trường hợp có phần dư cần điều chỉnh nằm cách biên đủ để thực hiện bước đó.

Với Python và các toán hạng nguyên, mẫu dương có thể dùng:

```python
floor_result = a // b
ceil_result = -((-a) // b)
```

Công thức `ceil(x) = -floor(-x)` dựa trên quan hệ giữa hai hướng làm tròn. Python dùng số nguyên có độ lớn tùy ý trong giới hạn tài nguyên nên phép đổi dấu không có cùng rủi ro biên kiểu cố định như C++.

## 6. Nếu mẫu có thể âm, cần xét cả hai dấu

Với phép chia nền cắt về `0`, để điều chỉnh cho mọi dấu của mẫu, có thể dựa vào dấu của phần dư và mẫu:

```text
q = a / b
r = a % b

floor:
    nếu r khác 0 và r khác dấu b, giảm q một đơn vị.

ceil:
    nếu r khác 0 và r cùng dấu b, tăng q một đơn vị.
```

Phần dư khác `0` cho biết thương có phần lẻ. Dấu của `r/b` cho biết thương thật nằm bên dưới hay bên trên thương cắt về `0`.

Ví dụ, `7 / -3` trong C++ cho `q = -2`, `r = 1`. Vì `r` khác dấu `b`, `floor` là `-3`, còn `ceil` vẫn là `-2`.

Trước khi dùng phiên bản tổng quát với kiểu cố định, vẫn phải xử lý mẫu bằng `0` và trường hợp thương không biểu diễn được. Không nên đơn giản đổi cả tử và mẫu sang số đối để làm mẫu dương: nếu một giá trị là số nguyên nhỏ nhất của kiểu có dấu, số đối của nó có thể không biểu diễn được trong cùng kiểu.

Trong nhiều bài thi, chọn một giao diện chỉ nhận mẫu dương theo đúng đặc tả sẽ đơn giản và dễ kiểm tra hơn một hàm tổng quát không cần thiết. Hãy viết đúng miền dữ liệu thật thay vì mở rộng tùy ý rồi bỏ sót các biên mới.

## 7. Phần dư và modulo dùng làm chỉ số

### 7.1. Kiểm tra chia hết

Với mẫu khác `0`, `a % b == 0` là cách kiểm tra chia hết phù hợp trong các phép toán nguyên đã xét, khi phép toán xác định.

Nếu chỉ cần kiểm tra số lẻ trong C++ và số có thể âm, dùng:

```cpp
x % 2 != 0
```

Không chỉ kiểm tra `x % 2 == 1`, vì số âm lẻ có thể cho phần dư `-1`.

### 7.2. Đại diện chuẩn với modulo dương

Trong nhiều bài, cần một đại diện trong `[0, m - 1]` cho lớp đồng dư, với `m > 0`. Trong C++:

```cpp
std::int64_t normalize_mod(std::int64_t a, std::int64_t m) {
    if (m <= 0) {
        throw std::invalid_argument("m must be positive");
    }

    std::int64_t r = a % m;
    if (r < 0) {
        r += m;
    }
    return r;
}
```

Ví dụ, với `m = 5`:

```text
-1 → 4
-6 → 4
 9 → 4
```

Ba số có cùng lớp đồng dư modulo `5`.

Công thức `((a % m) + m) % m` cũng quen thuộc, nhưng trong kiểu số cố định, bước cộng `m` có thể tràn khi phần dư đã không âm và `m` rất lớn. Cách chỉ cộng khi `r < 0` tránh phép cộng không cần thiết đó; do `-m < r < 0`, kết quả nằm trong `[1, m - 1]`.

### 7.3. Đồng dư không có nghĩa bằng nhau

Hai số cùng số dư modulo `m` khác nhau một bội của `m`, nhưng không nhất thiết bằng nhau. Khi thay tổng thật bằng số dư, bạn đang giữ thông tin chia hết hoặc lớp đồng dư, không giữ toàn bộ độ lớn của tổng.

Vì vậy, không được dùng một số dư nhỏ thay cho tổng thật trong bài so sánh tổng tối đa, trừ khi còn một lập luận riêng bảo toàn mục tiêu.

## 8. Ví dụ 1: số chuyến cần để vận chuyển

Có `n ≥ 0` kiện hàng giống nhau, mỗi chuyến chở tối đa `k > 0` kiện. Cần ít nhất bao nhiêu chuyến để chở hết?

Viết:

```text
n = qk + r, 0 ≤ r < k
```

Có `q` chuyến đầy. Nếu `r = 0`, không cần chuyến thêm. Nếu `r > 0`, cần đúng một chuyến để chở phần còn lại. Do đó:

```text
Đáp án = n / k + (n % k != 0)
```

Với `n = 10`, `k = 4`, đáp án `3`. Với `n = 8`, `k = 4`, đáp án `2`. Với `n = 0`, đáp án `0` theo đặc tả này.

Các câu hỏi cần đọc đúng trong bài thực tế:

- Mỗi chuyến chở **tối đa** `k`, hay phải **đúng** `k`?
- Các kiện có giống nhau về sức chứa hay mỗi kiện có trọng lượng khác?
- Có được bỏ chuyến rỗng không?

Nếu mỗi kiện có kích thước riêng và không được chia nhỏ, chỉ chia tổng kích thước cho sức chứa có thể cho một cận dưới, chưa chắc là số chuyến đạt được. Công thức chia làm tròn phải gắn với mô hình đóng gói thật.

## 9. Ví dụ 2: chia tọa độ thành các ô

Trên một trục số, ô số `q` chứa các tọa độ trong khoảng:

```text
[qk, (q + 1)k)
```

với `k > 0`. Cho tọa độ nguyên `x`, cần tìm chỉ số ô chứa nó.

Điều kiện tương đương là:

```text
q ≤ x/k < q + 1
```

nên:

```text
q = floor(x/k)
```

Với `k = 5`:

| Tọa độ | Ô đúng | Khoảng của ô |
| --- | --- | --- |
| `0` | 0 | `[0, 5)` |
| `4` | 0 | `[0, 5)` |
| `5` | 1 | `[5, 10)` |
| `-1` | -1 | `[-5, 0)` |
| `-5` | -1 | `[-5, 0)` |
| `-6` | -2 | `[-10, -5)` |

Dùng `x / k` kiểu nguyên trong C++ cho `x = -1` sẽ nhận `0`, sai với ô đã định nghĩa. Cần chia làm tròn xuống. Trong Python với số nguyên và `k > 0`, `x // k` khớp quy tắc.

Bài này cho thấy hướng làm tròn không phải lựa chọn tùy ý để kết quả “đẹp hơn”; nó được suy ra từ bất đẳng thức định nghĩa đối tượng.

## 10. Ví dụ 3: đếm bội trong một khoảng có số âm

Cho hai số nguyên `L ≤ R` và số nguyên dương `d`. Đếm số nguyên trong đoạn đóng `[L, R]` chia hết cho `d`.

Một công thức quen thuộc là:

```text
floor(R/d) − floor((L − 1)/d)
```

Nó đếm các số nguyên `q` có `L ≤ qd ≤ R`. Khi có số âm, phải dùng `floor`, không thay tự động bằng phép chia cắt về `0` của C++.

Với `L = -7`, `R = 7`, `d = 3`, các bội là:

```text
-6, -3, 0, 3, 6
```

Có `5` số. Dùng phép chia cắt về `0` trực tiếp trong công thức có thể cho:

```text
7 / 3 − (-8) / 3 = 2 − (-2) = 4
```

Sai ở hướng làm tròn của số âm.

### Tránh phép trừ `L - 1` ở biên kiểu

Nếu `L` có thể là số nguyên nhỏ nhất, tính `L - 1` sẽ vượt phạm vi. Có thể dùng công thức tương đương:

```text
floor(R/d) − floor(L/d) + [L chia hết cho d]
```

Trong đó biểu thức trong ngoặc vuông bằng `1` nếu điều kiện đúng, ngược lại bằng `0`.

Lý do là `floor(R/d) - floor(L/d)` đếm các bội trong đoạn `(L, R]`; nếu `L` cũng là bội thì thêm nó vào.

Cài đặt với các cận đủ nhỏ, chẳng hạn `|L|, |R| ≤ 10^12`, `1 ≤ d ≤ 10^12`, có thể dùng:

```cpp
std::int64_t count = floor_div_positive(R, d)
                   - floor_div_positive(L, d)
                   + (L % d == 0);
```

Phải tính cả phạm vi của **số lượng**. Nếu cho toàn bộ đoạn từ giá trị nhỏ nhất đến lớn nhất của kiểu 64 bit và `d = 1`, số phần tử có thể không vừa kiểu có dấu 64 bit dù hai đầu mút đều vừa. Loại bỏ `L - 1` chỉ xử lý một nguồn tràn, không tự giải quyết mọi nguồn khác.

## 11. Ví dụ 4: gom tổng tiền tố theo số dư

Cho dãy số nguyên, có thể âm, và số nguyên dương `m`. Tổng đoạn `[i, j)` chia hết cho `m` khi:

```text
P[j] − P[i] chia hết cho m
⇔ P[j] và P[i] cùng lớp đồng dư modulo m.
```

Nếu dùng số dư làm khóa hoặc chỉ số, cần đưa mọi tiền tố về cùng tập đại diện `[0, m - 1]`.

Với `m = 5`, các tổng tiền tố `-1` và `4` cùng lớp đồng dư. Trong C++, phần dư trực tiếp là `-1` và `4`, nên nếu giữ nguyên làm hai khóa khác nhau, bạn có thể bỏ sót một cặp hợp lệ.

Sau chuẩn hóa, cả hai đều thành `4`.

Nếu tổng tiền tố thật có nguy cơ vượt kiểu nhưng bài chỉ cần số dư, đôi khi có thể cập nhật trực tiếp số dư từ bước trước. Tuy nhiên, phép cộng hai đại diện cũng phải nằm trong phạm vi hoặc được xử lý bằng cách cộng modulo an toàn. Không vì các kết quả cuối nhỏ hơn `m` mà mặc định mọi biểu thức trung gian đều nhỏ hơn `m`.

Khi đếm đoạn, còn cần lưu **tần suất** mỗi số dư đã xuất hiện, truy vấn trước rồi mới thêm tiền tố hiện tại để tránh đếm đoạn rỗng. Phép modulo chỉ giải quyết điều kiện chia hết; thứ tự chỉ số vẫn là một phần của bài.

## 12. Tránh dùng số thực để làm tròn số nguyên lớn

Nếu đầu vào và yêu cầu đều là số nguyên, nên ưu tiên công thức nguyên chính xác khi có thể.

Một số kiểu số thực thông dụng không biểu diễn chính xác mọi số nguyên lớn. Khi đổi `a`, `b` sang số thực rồi gọi `ceil(a / b)`, sai số có thể làm một thương gần số nguyên bị đặt sai phía trước khi làm tròn.

Trong C++, biểu thức `ceil(a / b)` còn có một lỗi khác nếu `a`, `b` đều nguyên: phép chia nguyên đã xảy ra trước, nên `ceil` chỉ nhận một giá trị nguyên đã mất phần lẻ.

```cpp
// Neu a va b la so nguyen, cach nay khong thuc hien ceil cua thuong that.
// std::ceil(a / b)
```

Với `a ≥ 0`, `b > 0`, dùng `a / b + (a % b != 0)` tránh cả hai vấn đề trên, khi các phép toán nằm trong phạm vi hợp lệ.

Nếu bài vốn dùng số thực, cần xử lý theo tiêu chí sai số và đặc tả của bài đó. Không có một hằng số nhỏ tùy ý có thể cộng vào mọi biểu thức để bảo đảm mọi phép làm tròn đều đúng.

## 13. Thứ tự chia và nhân không tự được hoán đổi

Trong số học thực:

```text
(a/b) × c = (a×c)/b
```

Nhưng với phép chia nguyên làm mất phần lẻ, hai thứ tự có thể khác:

```text
a = 5, b = 2, c = 2
(a / b) × c = 2 × 2 = 4
(a × c) / b = 10 / 2 = 5
```

Nếu yêu cầu là làm tròn sau khi nhân, chia sớm đã loại thông tin cần thiết. Ngược lại, nhân trước có thể tràn dù kết quả sau chia vừa kiểu.

Các hướng xử lý có thể gồm dùng kiểu trung gian đủ rộng, rút gọn bằng ước chung khi phép biến đổi phù hợp hoặc thiết kế lại phép tính. Phải chứng minh tính tương đương của cách mới; không đổi thứ tự chỉ để tránh một phép toán mà chưa xét phần lẻ.

Tương tự, công thức trung điểm `left + (right - left) / 2` chỉ tránh được nguy cơ cộng hai biên khi hiệu cũng biểu diễn được. Trong tìm kiếm nhị phân với `0 ≤ left ≤ right ≤ n` và `n` vừa kiểu, điều đó thường rõ. Với hai đầu mút tùy ý có thể mang dấu trái ngược và sát biên kiểu, cần phân tích lại.

## 14. Bộ ca kiểm tra tối thiểu cho hàm chia

Khi viết một hàm hỗ trợ, nên kiểm tra các nhóm:

| Nhóm | Ví dụ | Mục đích |
| --- | --- | --- |
| Chia hết | `6/3`, `-6/3` | Không điều chỉnh dư một đơn vị |
| Dương không chia hết | `7/3` | Phân biệt `floor` và `ceil` |
| Âm không chia hết | `-7/3` | Phân biệt cắt về `0` và `floor` |
| Mẫu âm nếu giao diện cho phép | `7/(-3)`, `(-7)/(-3)` | Kiểm tra hướng điều chỉnh theo dấu |
| Tử bằng `0` | `0/3` | Không tạo nhóm hoặc phần dư thừa |
| Mẫu bằng `1` | `a/1` | Kết quả phải bằng tử trong phạm vi hợp lệ |
| Trị tuyệt đối tử nhỏ hơn mẫu | `2/5`, `-2/5` | Kiểm tra thương gần `0` |
| Giá trị lớn | Gần cận của đặc tả | Phát hiện tràn ở công thức trung gian |

Với các số nhỏ, có thể kiểm tra quan hệ:

```text
floor(a/b) ≤ a/b ≤ ceil(a/b)
```

Khi viết kiểm tra tự động bằng số nguyên, tránh tạo phép nhân đối chiếu có thể tràn ở dữ liệu lớn. Các ca nhỏ và lập luận theo thương, phần dư thường đủ để kiểm tra công thức cơ bản mà không cần chuyển sang số thực.

Không yêu cầu một hàm nhận mẫu dương phải trả đúng với mẫu âm ngoài giao diện của nó. Điều quan trọng là giao diện rõ ràng và mọi nơi gọi đều tuân thủ.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Hướng làm tròn.** Với `a = -11`, `b = 4`, hãy tính thương cắt về `0`, thương làm tròn xuống, thương làm tròn lên. Tính phần dư tương ứng của C++ và Python khi cả hai toán hạng là số nguyên.

**Bài 2 — Số nhóm.** Có `23` phần tử, mỗi nhóm chứa tối đa `6`. Cần bao nhiêu nhóm? Có bao nhiêu nhóm đầy? Viết hai công thức nguyên phù hợp cho hai câu hỏi này, với đầu vào không âm.

**Bài 3 — Miền công thức.** Trong C++, công thức `a / b + (a % b != 0)` có tính đúng `ceil(a/b)` với mọi `a` âm và `b > 0` không? Đưa một phản ví dụ và nêu công thức điều chỉnh phù hợp.

**Bài 4 — Chỉ số ô.** Mỗi ô trục số có độ rộng `4`, ô `q` chứa `[4q, 4(q + 1))`. Các tọa độ `-1`, `-4`, `-5` thuộc những ô nào? Vì sao chia cắt về `0` không khớp định nghĩa?

**Bài 5 — Chuẩn hóa modulo.** Với modulo `7`, đưa `-1`, `-8`, `6` về đại diện trong `[0, 6]`. Vì sao chỉ dùng phần dư trực tiếp của C++ có thể tạo các khóa khác nhau cho cùng một lớp đồng dư?

**Bài 6 — Đếm bội.** Có bao nhiêu bội của `4` trong `[-9, 10]`? Dùng công thức với hai phép chia làm tròn xuống và kiểm tra lại bằng cách liệt kê.

**Bài 7 — Thứ tự tính.** Vì sao `(a / b) * c` không luôn bằng `(a * c) / b` với số nguyên? Nếu nhân trước có nguy cơ tràn, có thể tự động chia trước để sửa không?

**Bài 8 — Kiểu của phép chia.** Trong C++, `double result = 9 / 4;` cho giá trị nào? Nếu muốn phép chia số thực phải thay gì? Nếu chỉ muốn `ceil(9/4)` chính xác thì có cần số thực không?

### Gợi ý tự đối chiếu

1. Cắt về `0` là `-2`, `floor` là `-3`, `ceil` là `-2`. C++ có phần dư `-3` vì `-11 = (-2) × 4 - 3`; Python có phần dư `1` vì `-11 = (-3) × 4 + 1`.
2. Cần `4` nhóm, có `3` nhóm đầy. Công thức lần lượt là `n / k + (n % k != 0)` và `n / k` dưới điều kiện `n ≥ 0`, `k > 0`.
3. Không. Với `-7/3`, công thức cho `-1` nhưng `ceil` là `-2`. Khi mẫu dương trong C++, dùng thương cắt về `0` và chỉ tăng khi phần dư dương.
4. Lần lượt thuộc ô `-1`, `-1`, `-2`. Các ô được định nghĩa bằng chặn dưới, nên chỉ số là `floor(x/4)`; cắt về `0` không làm tròn đúng phía với tọa độ âm không chia hết.
5. Cả ba đều thành `6`. C++ có thể trả phần dư `-1` cho hai số âm và `6` cho số dương; cần chuẩn hóa để chúng có chung đại diện.
6. Có `5` số: `-8`, `-4`, `0`, `4`, `8`. Công thức là `floor(10/4) - floor((-10)/4) = 2 - (-3) = 5`.
7. Phép chia nguyên có thể mất phần lẻ trước khi nhân. Không tự động đổi thứ tự; cần một cách tính giữ đúng mục tiêu và đủ phạm vi trung gian.
8. Kết quả là `2.0` vì phép chia nguyên cho `2` trước khi gán. Đưa ít nhất một toán hạng sang kiểu số thực nếu cần thương thực. Nếu cần trần của thương hai số nguyên dương, dùng công thức nguyên, không cần số thực.

Trước mỗi phép chia quan trọng, hãy xác định miền dấu, hướng làm tròn và ý nghĩa phần dư. Sau đó kiểm tra kiểu của toán hạng và phạm vi các biểu thức trung gian. Những bước nhỏ này giúp công thức toán học được cài đúng, đặc biệt ở dữ liệu âm và các giá trị sát giới hạn.