# Kiểm soát dịch bit, độ rộng kiểu và số có dấu

Một biểu thức dịch bit có thể trông đúng trên giấy nhưng không hợp lệ trong chương trình. Các nguyên nhân thường gặp là dịch quá độ rộng của kiểu, thực hiện phép dịch trên `int` rồi mới gán vào biến 64 bit, hoặc áp dụng quy tắc của số không dấu cho số âm.

Trong lập trình thi đấu, những lỗi này dễ chỉ xuất hiện ở dữ liệu biên: bit 31, bit 63, mặt nạ đủ độ rộng, số 0 hoặc một lượng dịch lấy từ đầu vào. Muốn sửa đúng, cần kiểm tra kiểu của **biểu thức trước phép gán**, điều kiện của lượng dịch và ý nghĩa của kết quả sau chuyển kiểu.

Bài này dùng quy tắc **C++17**. Các chương trình minh họa sử dụng môi trường cung cấp `std::uint32_t` và `std::uint64_t`, tương ứng kiểu không dấu chính xác 32 và 64 bit, như các môi trường thi thông dụng. Khi ví dụ dựa vào `int` 32 bit hoặc cách biểu diễn bù hai thường gặp, giả thiết ấy sẽ được nêu riêng.

## 1. Ba đại lượng không được nhầm lẫn

Với biểu thức:

```cpp
x << k
```

cần xác định ba điều:

1. **Kiểu thực hiện phép dịch:** kiểu của toán hạng trái sau thăng hạng số nguyên.
2. **Lượng dịch:** giá trị `k` phải không âm và nhỏ hơn độ rộng của kiểu thực hiện phép dịch.
3. **Quy tắc giá trị:** số không dấu và số có dấu không có cùng mọi quy tắc dịch.

Kiểu của biến nhận kết quả là một vấn đề tiếp theo. Nó không sửa được phép dịch đã sai trước đó.

Ví dụ trên môi trường có `int` 32 bit:

```cpp
std::uint64_t bad = 1 << 40;                 // Khong hop le.
std::uint64_t good = std::uint64_t{1} << 40; // Hop le.
```

Ở dòng đầu, hằng số `1` có kiểu `int`. Dịch 40 vị trí trên toán hạng sau thăng hạng rộng 32 bit là hành vi không xác định. Việc đích gán có 64 bit không mở rộng phép tính đã diễn ra.

Ở dòng sau, số 1 đã có kiểu không dấu 64 bit trước khi dịch, và `40 < 64`.

### 1.1. Độ rộng lưu trữ và số bit giá trị

`sizeof(T)` cho kích thước theo đơn vị byte của C++; một byte có `CHAR_BIT` bit. Không nên đồng nhất một byte với tám bit nếu đang viết mã có yêu cầu khả chuyển rộng.

`std::numeric_limits<T>::digits` cho số bit giá trị đối với kiểu nguyên nhị phân:

- Với kiểu không dấu 64 bit chính xác, `digits` bằng 64.
- Với kiểu có dấu 32 bit thông dụng, `digits` bằng 31 vì không tính bit dấu.

Do đó, không dùng máy móc `numeric_limits<int>::digits` như độ rộng đầy đủ để mô tả mọi quy tắc lượng dịch của `int`. Khi thao tác mặt nạ, dùng kiểu không dấu rõ ràng giúp tránh sự phân biệt này.

```cpp
#include <cstdint>
#include <limits>

constexpr unsigned int WIDTH =
    std::numeric_limits<std::uint64_t>::digits;
// WIDTH = 64 tren moi moi truong cung cap uint64_t.
```

### 1.2. Không suy kiểu từ tên biến

Một biến tên `mask64` có thể vẫn được tạo từ một biểu thức `int`. Tương tự, `auto` lấy kiểu của biểu thức khởi tạo, không suy ra ý định cần 64 bit:

```cpp
auto smallMask = 1 << 10;                  // Kieu int.
auto wideMask = std::uint64_t{1} << 40;    // Kieu khong dau 64 bit
                                          // tren moi truong thi thong dung.
```

Khi đọc mã hoặc gỡ lỗi, hãy kiểm tra kiểu thật của toán hạng, không chỉ tên biến hoặc kiểu của nơi nhận kết quả cuối cùng.

## 2. Dịch trái và dịch phải trên số không dấu

Xét một kiểu không dấu rộng `W` bit, lượng dịch `k` thỏa `0 <= k < W`.

### 2.1. Dịch trái

Dịch trái `k` vị trí đưa các bit lên vị trí cao hơn, chèn `k` bit 0 ở phía thấp. Những bit vượt quá độ rộng không được giữ lại trong kết quả kiểu không dấu.

Ví dụ ở mô hình 8 bit:

```text
x          00101101   45
x << 1     01011010   90
x << 2     10110100  180
```

Nếu bit cao bị đẩy ra ngoài:

```text
x          11000000  192
x << 1     10000000  128   trong ket qua khong dau 8 bit
```

Về giá trị, kết quả không dấu tương ứng:

```text
(x * 2^k) modulo 2^W
```

Đây là quy tắc số học của kết quả, không phải đề nghị tính `2^W` trong chính kiểu rộng `W` bit.

Ví dụ 8 bit ở trên mô tả kết quả sau khi giới hạn về tám bit. Trong C++, một biến `uint8_t` thường được thăng hạng trước khi dịch; biểu thức trung gian có thể rộng hơn tám bit. Phần sau sẽ phân biệt rõ hai việc này.

### 2.2. Dịch phải

Dịch phải một số không dấu đưa các bit xuống vị trí thấp hơn và chèn 0 ở phía cao. Những bit thấp bị đẩy ra ngoài bị loại bỏ:

```text
x          00101101   45
x >> 1     00010110   22
x >> 2     00001011   11
```

Giá trị bằng phần nguyên của `x / 2^k`:

```text
45 >> 1 = floor(45 / 2) = 22
45 >> 2 = floor(45 / 4) = 11
```

### 2.3. Hợp lệ không có nghĩa là không mất thông tin

Với `uint64_t`, phép dịch trái 1 của giá trị có bit 63 bằng 1 vẫn có thể là một phép tính không dấu hợp lệ, nhưng bit ấy bị mất.

Ví dụ:

```cpp
std::uint64_t x = std::uint64_t{1} << 63;
std::uint64_t y = x << 1;
// y = 0 do gia tri duoc tinh theo modulo 2^64.
```

Nếu bài toán cần tích toán học chính xác, kết quả 0 là không đáp ứng yêu cầu dù phép toán ngôn ngữ hợp lệ. Cần kiểm tra tràn hoặc dùng cách biểu diễn đủ rộng hơn.

Ngược lại, nếu mục tiêu là xử lý một mẫu đúng 64 bit theo mô-đun, việc mất các bit cao có thể là điều được chủ ý. Tính đúng phải được đánh giá theo ý nghĩa của bài toán.

## 3. Điều kiện lượng dịch: 0 đến W - 1

Cho toán hạng trái sau thăng hạng rộng `W` bit. Cả `<<` và `>>` đều yêu cầu:

```text
0 <= k < W
```

Các lượng dịch âm hoặc không nhỏ hơn `W` tạo hành vi không xác định. Quy tắc áp dụng ngay cả khi giá trị bên trái là 0.

Với kiểu không dấu 64 bit trên môi trường đang xét:

| Biểu thức | Phân loại |
|---|---|
| `x << 0` | Lượng dịch hợp lệ |
| `x >> 0` | Lượng dịch hợp lệ |
| `x << 63` | Lượng dịch hợp lệ |
| `x >> 63` | Lượng dịch hợp lệ |
| `x << 64` | Lượng dịch không hợp lệ |
| `x >> 64` | Lượng dịch không hợp lệ |
| `x << -1` | Lượng dịch không hợp lệ |
| `0ULL >> 64` trên kiểu 64 bit | Vẫn không hợp lệ |

Không dựa vào việc bộ xử lý có thể chỉ dùng vài bit thấp của lượng dịch. Ngôn ngữ C++ không bảo đảm `x << 64` được hiểu như `x << 0` trên kiểu 64 bit.

### 3.1. Kiểm tra trước khi dịch

Nếu `k` lấy từ đầu vào có thể âm, kiểm tra ở một kiểu có dấu trước:

```cpp
long long k;
std::cin >> k;

if (k < 0 || k >= 64) {
    // Xu ly luong dich khong hop le theo quy dinh chuong trinh.
} else {
    unsigned int shift = static_cast<unsigned int>(k);
    std::uint64_t result = x << shift;
}
```

Không thực hiện phép dịch trước rồi kiểm tra lượng dịch sau. Không đổi một số âm sang kiểu không dấu rồi mong tiếp tục phát hiện bằng điều kiện `k < 0` trên biến mới.

### 3.2. Biến kết quả rộng hơn không giúp lượng dịch

Ba biểu thức sau khác nhau:

```cpp
// Gia su int rong 32 bit.
std::uint64_t a = 1 << 40;                  // Sai truoc phep gan.
std::uint64_t b = static_cast<std::uint64_t>(1 << 40); // Van sai.
std::uint64_t c = static_cast<std::uint64_t>(1) << 40; // Dung.
```

Trong biểu thức thứ hai, phép ép kiểu bao quanh kết quả đã tính; nó đến quá muộn. Trong biểu thức thứ ba, phép ép kiểu áp dụng cho toán hạng trái trước phép dịch.
## 4. Thăng hạng số nguyên: kiểu nhỏ chưa chắc được tính ở độ rộng nhỏ

Trong C++, nhiều kiểu nguyên nhỏ được thăng hạng trước khi áp dụng toán tử. Một trường hợp quan trọng là `uint8_t` trên môi trường cung cấp kiểu này: mọi giá trị 0 đến 255 đều biểu diễn được bởi `int`, nên nó được thăng hạng thành `int` trong các biểu thức dịch thông thường.

```cpp
std::uint8_t byte = 1;
auto value = byte << 8;
```

Biểu thức trên không dịch trên một toán hạng rộng đúng 8 bit. Nó dịch giá trị kiểu `int`, cho kết quả 256 trong các điều kiện này. Lượng dịch 8 không vi phạm độ rộng của `int`.

Nếu gán về 8 bit:

```cpp
std::uint8_t narrowed = static_cast<std::uint8_t>(byte << 8);
// narrowed = 0, vi 256 duoc dua ve modulo 256.
```

Phép dịch trung gian và phép chuyển kết quả là hai bước khác nhau.

### 4.1. Ví dụ một giá trị lớn hơn một byte

```cpp
std::uint8_t byte = 192;
auto wide = byte << 1;
std::uint8_t small = static_cast<std::uint8_t>(wide);
```

Kết quả:

```text
wide  = 384, kieu int
small = 128, sau chuyen ve mien 0..255
```

Điều này giải thích vì sao hình minh họa “dịch trái một mẫu 8 bit” cần nói rõ đang quan sát giá trị đã giới hạn về 8 bit hay biểu thức trung gian trong C++.

### 4.2. NOT cũng có thăng hạng

```cpp
std::uint8_t byte = 44;
auto temporary = ~byte;
```

`temporary` có kiểu `int`, không phải `uint8_t`. Trong môi trường bù hai thường gặp, giá trị số là `-45`; không nên dùng kết quả đó làm một mẫu không dấu 8 bit mà bỏ qua kiểu.

Nếu muốn đảo đúng tám bit:

```cpp
std::uint32_t x = 44;
std::uint32_t inverted8 = (~x) & std::uint32_t{255};
// inverted8 = 211.
```

Hoặc chuyển kết quả về `uint8_t` một cách tường minh khi đó đúng là miền đích mong muốn. Dùng kiểu làm việc rộng và một mặt nạ rõ ràng thường dễ theo dõi hơn khi bài còn nhiều phép tính trung gian.

### 4.3. Kết quả xuất ra có thể là ký tự

`uint8_t` thường là một bí danh của kiểu ký tự không dấu. Khi đưa trực tiếp vào `cout`, có thể nhận ký tự thay vì chữ số của giá trị:

```cpp
std::cout << static_cast<unsigned int>(byte) << '\n';
```

Đây là vấn đề hiển thị, không phải một quy tắc dịch khác. Khi gỡ lỗi bit, cần kiểm tra cả kiểu tính toán lẫn cách xuất dữ liệu.

## 5. Kiểu có dấu trong C++17 cần điều kiện riêng

### 5.1. Dịch trái một giá trị âm

Trong C++17, dịch trái một số có dấu âm tạo hành vi không xác định:

```cpp
int x = -3;
int y = x << 1; // Khong hop le trong C++17.
```

Không thể lập luận rằng chỉ cần “dịch mẫu bit của -3 sang trái” rồi lấy kết quả số học mong muốn. Quy tắc của kiểu có dấu không cho phép thao tác ấy ở đây.

Nếu mục tiêu là nhân số âm với 2, dùng phép nhân sau khi bảo đảm tích nằm trong miền kiểu. Nếu mục tiêu là thao tác một mẫu không dấu đã có quy ước, chuyển sang kiểu không dấu thích hợp và xét ý nghĩa của việc chuyển đổi.

### 5.2. Dịch trái một giá trị có dấu không âm

Quy tắc C++17 tinh tế hơn phát biểu “đụng bit dấu là luôn sai”. Với toán hạng có dấu không âm và lượng dịch hợp lệ, chuẩn xét việc giá trị nhân với `2^k` có biểu diễn được trong **phiên bản không dấu tương ứng của kiểu kết quả** hay không; nếu được, giá trị đó được chuyển sang kiểu có dấu để tạo kết quả. Nếu không, phép dịch không hợp lệ.

Vì vậy, không nên gắn nhãn hành vi không xác định cho mọi biểu thức chỉ vì kết quả đặt bit cao nhất của kiểu có dấu. Chẳng hạn, trường hợp dùng `1 << 31` trên một `int` 32 bit thuộc quy tắc đặc biệt này; nó không sai chỉ vì lượng dịch là 31 hoặc vì chạm vị trí bit dấu.

Tuy nhiên, quy tắc ấy phức tạp hơn điều thường cần khi tạo mặt nạ, và còn liên quan đến cách diễn giải kết quả có dấu. Để biểu diễn bit 31, cách rõ ràng hơn là:

```cpp
std::uint32_t bit31 = std::uint32_t{1} << 31;
```

Muốn một giá trị số học dương bằng `2^31`, dùng kiểu có thể chứa giá trị dương ấy, chẳng hạn:

```cpp
std::int64_t positive = std::int64_t{1} << 31;
```

Không chọn kiểu có dấu quá hẹp rồi dựa vào việc hình bit trông giống một giá trị dương vượt miền của nó.

### 5.3. Dịch phải một số có dấu âm

Trong C++17, kết quả dịch phải một giá trị có dấu âm là phụ thuộc cách hiện thực. Nhiều môi trường dùng dịch số học, điền bit dấu ở phía cao, nhưng không được coi đó là quy tắc khả chuyển của C++17.

Ngay cả trong môi trường thông dụng ấy, dịch phải âm không nhất thiết giống phép chia nguyên C++:

```text
Tren moi truong dung dich phai so hoc:
-3 >> 1 thuong cho -2

Phep chia nguyen C++:
-3 / 2 cho -1, vi lam tron ve 0
```

Do đó, không thay phép chia cho `2^k` của mọi số có dấu bằng `>> k` khi chưa xét dấu và quy tắc làm tròn cần thiết.

Với số không dấu, mối liên hệ với phần nguyên của phép chia đã rõ ràng và không có vấn đề số âm này.

### 5.4. Phân biệt ba kiểu vấn đề

| Tình huống | Ý nghĩa |
|---|---|
| Hành vi không xác định | Không có kết quả chương trình được ngôn ngữ bảo đảm; một lần chạy tình cờ ra giá trị không chứng minh tính hợp lệ |
| Kết quả phụ thuộc cách hiện thực | Cách hiện thực chọn và quy định một hành vi trong phạm vi chuẩn cho phép |
| Phép tính hợp lệ nhưng sai mục tiêu | Ví dụ không dấu bị mất bit trong khi bài cần tích chính xác |

Ba tình huống cần ba cách sửa khác nhau. Không gọi mọi kết quả bất ngờ là “tràn số”, và không dùng việc chạy được để bỏ qua điều kiện của toán tử.

## 6. Chuyển đổi giữa số có dấu và không dấu

### 6.1. Từ số có dấu sang không dấu

Khi chuyển một giá trị nguyên sang kiểu không dấu rộng `W` bit, kết quả là giá trị tương ứng theo mô-đun `2^W`.

Ví dụ:

```cpp
std::uint64_t all = static_cast<std::uint64_t>(-1);
```

`all` bằng giá trị lớn nhất của `uint64_t`, tức `2^64 - 1`. Đây là quy tắc chuyển đổi giá trị, không yêu cầu giải thích bằng cách giả định biểu diễn bên trong của mọi kiểu có dấu.

Tuy vậy, không nên chuyển số âm sang không dấu chỉ để “làm cho chương trình hết lỗi”. Một số âm có thể mang ý nghĩa khác hoàn toàn với một mặt nạ lớn. Nếu đầu vào không cho phép âm, phát hiện và xử lý nó trước khi chuyển.

### 6.2. Từ số không dấu sang có dấu

Nếu giá trị nguồn nằm trong miền của kiểu có dấu đích, giá trị được giữ nguyên. Nếu không biểu diễn được, kết quả chuyển sang kiểu có dấu trong C++17 phụ thuộc cách hiện thực.

```cpp
std::uint64_t large = std::uint64_t{1} << 63;
// large la mot gia tri khong dau hop le.
// Chuyen large sang int64_t can xet quy tac C++17 va mien gia tri.
```

Nếu cần một kết quả số học có dấu, kiểm tra cận trước khi chuyển:

```cpp
if (value <= static_cast<std::uint64_t>(
                 std::numeric_limits<std::int64_t>::max())) {
    std::int64_t signedValue = static_cast<std::int64_t>(value);
    // signedValue giu nguyen gia tri.
}
```

Đoạn mã giả định đã có `<cstdint>` và `<limits>`. Không dùng phép ép kiểu như một cách chứng minh giá trị luôn vừa miền đích.

### 6.3. Trộn kiểu có dấu và không dấu trong biểu thức

Các phép toán số học và so sánh có thể thực hiện chuyển đổi theo quy tắc kết hợp kiểu. Ví dụ với `int` và `unsigned int` cùng hạng:

```cpp
int a = -1;
unsigned int b = 1;
bool result = a < b;
```

`a` được chuyển sang `unsigned int`, trở thành giá trị không dấu lớn nhất của kiểu. Vì vậy `result` là sai, dù so sánh toán học giữa -1 và 1 là đúng.

Không có quy tắc chung “cứ có một toán hạng không dấu là mọi toán hạng luôn thành không dấu” áp dụng cho mọi độ rộng và hạng. Ví dụ một kiểu có dấu rộng hơn có thể chứa toàn bộ miền của kiểu không dấu hẹp hơn. Cần xem cặp kiểu cụ thể, hoặc chủ động đưa về một kiểu chung sau khi kiểm tra miền.

Với mặt nạ, giữ các toán hạng trong cùng một kiểu không dấu rõ ràng thường giúp tránh những chuyển đổi khó thấy.

### 6.4. Phép trừ kích thước cũng có thể gây bất ngờ

`vector::size()` trả một kiểu không dấu. Nếu `v` rỗng, biểu thức:

```cpp
v.size() - 1
```

không cho -1; nó cuộn về một giá trị không dấu lớn. Với bài thao tác bit, lỗi tương tự xuất hiện khi giảm một mặt nạ không dấu từ 0.

Nếu cần chỉ số cuối, kiểm tra rỗng trước. Nếu cần vòng lặp giảm, chọn một mẫu vòng lặp không phụ thuộc vào việc số không dấu trở thành âm.

Ví dụ:

```cpp
for (std::size_t i = v.size(); i > 0; --i) {
    // Su dung v[i - 1].
}
```

Mẫu này dừng khi `i` bằng 0 và không tính `i - 1` trong thân khi không còn phần tử.
## 7. Tạo mặt nạ một bit và nhiều bit thấp

### 7.1. Mặt nạ một bit

Với chỉ số `k` hợp lệ trong miền 64 bit:

```cpp
std::uint64_t bit = std::uint64_t{1} << k;
```

Sau đó:

```cpp
bool enabled = (mask & bit) != 0;
mask |= bit;   // Bat bit.
mask &= ~bit;  // Tat bit.
mask ^= bit;   // Dao trang thai bit.
```

Đừng dùng một mặt nạ được tạo sai kiểu rồi chỉ sửa kiểu của `mask`. Cần làm đúng từ biểu thức tạo `bit`.

### 7.2. Mặt nạ n bit thấp với n nhỏ hơn 64

Với `0 <= n < 64`:

```cpp
std::uint64_t lowMask = (std::uint64_t{1} << n) - 1;
```

Ví dụ `n = 5`:

```text
1 << 5    00100000
tru 1     00011111
```

Khi `n = 0`, công thức cho 0. Nhưng khi `n = 64`, phép dịch không hợp lệ. Phải tách riêng trường hợp đủ độ rộng.

### 7.3. Hàm tạo mặt nạ có kiểm tra đầu vào

```cpp
#include <cstdint>
#include <limits>

bool makeLowMask(long long n, std::uint64_t &result) {
    constexpr long long WIDTH =
        std::numeric_limits<std::uint64_t>::digits;

    if (n < 0 || n > WIDTH) return false;

    if (n == WIDTH) {
        result = std::numeric_limits<std::uint64_t>::max();
    } else {
        result = (std::uint64_t{1} << static_cast<unsigned int>(n)) - 1;
    }
    return true;
}
```

Hàm trả `false` nếu `n` không nằm trong `0..64`; trong trường hợp đó người gọi không được dùng `result` như một kết quả mới đã hợp lệ.

Nhánh `n == WIDTH` không thực hiện phép dịch. Nhánh còn lại có `0 <= n < WIDTH`, nên lượng dịch được bảo đảm hợp lệ. Tính đúng của hàm dựa trên việc kiểm tra **trước** thao tác nhạy cảm.

### 7.4. Không thay một công thức sai bằng công thức biên khác cũng sai

Một cách viết có vẻ tránh dịch trái đủ độ rộng là:

```cpp
all >> (64 - n)
```

Nhưng nếu `n = 0`, lượng dịch lại bằng 64 và không hợp lệ. Muốn dùng công thức này vẫn phải xử lý biên.

Vì vậy, đừng chỉ thử `n = 1` và `n = 63`. Hai giá trị `n = 0` và `n = 64` thường là lý do cần một nhánh riêng.

## 8. NOT và hằng số toàn bit 1

### 8.1. Độ rộng của NOT phụ thuộc kiểu biểu thức

Trên môi trường có `unsigned int` 32 bit:

```cpp
std::uint64_t a = ~0u;
std::uint64_t b = std::numeric_limits<std::uint64_t>::max();
```

`~0u` tạo giá trị toàn bit 1 của `unsigned int` trước, bằng `2^32 - 1`. Khi chuyển sang 64 bit, các bit cao mới được thêm bằng 0. Do đó:

```text
a = 00000000 00000000 00000000 00000000
    11111111 11111111 11111111 11111111

b = 11111111 11111111 11111111 11111111
    11111111 11111111 11111111 11111111
```

Gán vào biến 64 bit không làm NOT được tính lại ở độ rộng 64 bit. Đây là cùng một nguyên tắc với lỗi `uint64_t x = 1 << 40`.

Nếu cần giá trị lớn nhất của một kiểu, `numeric_limits<ThatType>::max()` nói rõ mục đích và độ rộng đích.

### 8.2. Phủ định trong một vũ trụ nhỏ hơn kiểu lưu

Giả sử bài chỉ có `n = 5` đối tượng nhưng lưu mặt nạ bằng 64 bit:

```cpp
std::uint64_t full = 31;
std::uint64_t selected = 21; // 10101 trong 5 bit thap.
std::uint64_t missing = (~selected) & full;
// missing = 10, mau 01010.
```

`~selected` một mình còn bật các bit từ 5 đến 63. AND với `full` loại chúng, giữ đúng phần bù trong vũ trụ năm đối tượng.

Nếu `selected` được bảo đảm không chứa bit ngoài `full`, có thể dùng `full ^ selected`. Điều kiện ấy quan trọng: XOR chỉ đảo các bit nằm trong `full`, không tự xóa những bit cao vốn đã có trong `selected`.

### 8.3. Chọn hậu tố hằng số

- `1` thường có kiểu `int`.
- `1u` có kiểu `unsigned int` khi giá trị phù hợp, không có nghĩa luôn là 64 bit.
- `1ULL` có kiểu `unsigned long long`, được bảo đảm có ít nhất 64 bit nhưng không mang ý nghĩa “đúng 64 bit” trên mọi môi trường.
- `uint64_t{1}` thể hiện một giá trị của kiểu 64 bit chính xác khi kiểu này được cung cấp.

Với mã thi trên một môi trường đã xác định, `1ULL << k` thường là cách viết quen thuộc và phù hợp cho các vị trí nhỏ hơn 64. Tuy nhiên, vẫn phải kiểm tra lượng dịch; hậu tố không cho phép dịch tùy ý.

Khi một hằng số lớn được dùng làm số nguyên, dùng cách viết nguyên phù hợp thay vì một hằng số số thực rồi trông chờ phép chuyển đổi. Ví dụ:

```cpp
std::uint64_t limit = 1'000'000'000'000'000'000ULL;
```

Dấu phân tách chữ số không đổi giá trị, chỉ giúp đọc. Hằng số số thực như `1e18` thuộc một cơ chế biểu diễn khác; dùng nó không giúp kiểm soát kiểu của một biểu thức bit.

## 9. Kiểm tra mất bit khi cần dịch trái chính xác

Phép dịch không dấu có thể hợp lệ nhưng làm mất bit cao. Nếu yêu cầu là tính chính xác `x * 2^k` trong 64 bit, cần kiểm tra cả lượng dịch và cận giá trị.

Với `0 <= k < 64`, điều kiện không mất bit là:

```text
x <= MAX_UINT64 >> k
```

Lý do: mọi bit 1 của `x` phải nằm đủ thấp để sau khi dịch vẫn ở trong miền 64 bit.

```cpp
#include <cstdint>
#include <limits>

bool exactLeftShift(std::uint64_t x, long long k,
                    std::uint64_t &result) {
    constexpr long long WIDTH =
        std::numeric_limits<std::uint64_t>::digits;

    if (k < 0 || k >= WIDTH) return false;

    unsigned int shift = static_cast<unsigned int>(k);
    const std::uint64_t maximum =
        std::numeric_limits<std::uint64_t>::max();

    if (x > (maximum >> shift)) return false;

    result = x << shift;
    return true;
}
```

Đối với hàm này, `false` có thể do lượng dịch không hợp lệ hoặc do tích không vừa kiểu. Nếu người gọi cần phân biệt nguyên nhân, có thể trả một mã kết quả riêng cho từng tình huống.

Khi `k = 0`, điều kiện cận trở thành `x <= maximum`, luôn đúng. Khi `k = 63`, chỉ có `x = 0` hoặc `x = 1` cho kết quả chính xác trong miền kiểu.

Việc kiểm tra được thực hiện trước khi dịch. Không tính `x << k` rồi mong so sánh để khôi phục những bit đã mất nếu chính lượng dịch còn chưa hợp lệ.

### 9.1. Không phải mọi cách kiểm tra tràn đều phù hợp với kiểu có dấu

Một mẹo khôi phục như “dịch trái rồi dịch phải xem có về số cũ không” chỉ có thể được xem xét sau khi bảo đảm các phép toán được ngôn ngữ cho phép. Với kiểu có dấu hoặc lượng dịch sai, phép kiểm tra ấy có thể đã thực hiện một thao tác không hợp lệ trước khi phát hiện lỗi.

Cách dùng cận trước thao tác thường dễ chứng minh hơn. Khi cần số học có dấu, kiểm tra cận của phép tính có dấu tương ứng thay vì dựa vào một mẫu bit sau khi vượt miền.

## 10. Chương trình C++17 kiểm soát một lượng dịch đầu vào

### 10.1. Quy định

Chương trình nhận:

```text
x k
```

Trong đó `x` là một số nguyên không dấu trong miền `uint64_t`, được nhập bằng dạng thập phân không có dấu âm; `k` là số nguyên có dấu biểu diễn được bởi `long long`.

Nếu `k` không nằm trong `0..63`, chương trình in `INVALID_SHIFT`. Nếu hợp lệ, chương trình in kết quả dịch trái, dịch phải, kiểm tra bit k, bật bit k, tắt bit k và đảo bit k.

Kết quả dịch trái ở đây theo quy tắc không dấu 64 bit, có thể mất bit cao. Nếu cần tích chính xác, phải dùng kiểm tra như mục trước.

### 10.2. Cài đặt

```cpp
#include <cstdint>
#include <iostream>
#include <limits>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    uint64_t x;
    long long k;
    if (!(cin >> x >> k)) return 0;

    constexpr long long WIDTH = numeric_limits<uint64_t>::digits;
    if (k < 0 || k >= WIDTH) {
        cout << "INVALID_SHIFT\n";
        return 0;
    }

    unsigned int shift = static_cast<unsigned int>(k);
    uint64_t bit = uint64_t{1} << shift;

    cout << "LEFT " << (x << shift) << '\n';
    cout << "RIGHT " << (x >> shift) << '\n';
    cout << "TEST " << ((x & bit) != 0) << '\n';
    cout << "SET " << (x | bit) << '\n';
    cout << "CLEAR " << (x & ~bit) << '\n';
    cout << "TOGGLE " << (x ^ bit) << '\n';
}
```

Mỗi kết quả thay đổi bit đều được tính độc lập từ `x` ban đầu, không thực hiện nối tiếp các phép cập nhật lên cùng một biến.

### 10.3. Ví dụ đối chiếu

Đầu vào:

```text
13 2
```

`13 = 1101₂`; bit 2 đã bật. Đầu ra cần có:

```text
LEFT 52
RIGHT 3
TEST 1
SET 13
CLEAR 9
TOGGLE 9
```

Với đầu vào `13 64`, đầu ra là:

```text
INVALID_SHIFT
```

Các kết quả trên được suy ra từ quy tắc phép toán, không phải báo cáo đã chạy hoặc nộp chương trình.

### 10.4. Tính đúng và chi phí

Nhánh kiểm tra loại bỏ mọi lượng dịch âm hoặc không nhỏ hơn 64 trước khi thực hiện bất kỳ phép dịch nào. Với trường hợp còn lại, `shift` nằm trong `0..63`, nên mặt nạ một bit và hai phép dịch có lượng dịch hợp lệ.

Các toán hạng làm việc là số không dấu 64 bit, nên ý nghĩa mất bit khi dịch trái và chèn 0 khi dịch phải nhất quán với quy định chương trình. AND, OR, XOR xử lý đúng một vị trí qua mặt nạ `bit`.

Trong mô hình một từ máy có độ rộng cố định, chương trình dùng số thao tác hằng số, thời gian `O(1)` và bộ nhớ bổ sung `O(1)`. Nếu thay số nguyên bằng chuỗi nhị phân dài tùy ý, phải phân tích lại chi phí theo độ dài chuỗi.
## 11. Trích một đoạn bit mà không dịch quá độ rộng

Một nhu cầu thường gặp là lấy các bit từ vị trí `left` đến trước vị trí `right`, rồi đưa chúng về phía thấp. Dùng khoảng nửa mở:

```text
[left, right), với 0 <= left <= right <= 64
```

Nếu đoạn không rỗng:

1. Dịch phải `left` vị trí.
2. AND với mặt nạ có `right - left` bit 1 thấp.

Ví dụ:

```text
x = 11010110₂
Lấy các bit [2, 6):

x >> 2       00110101
mặt nạ 4 bit 00001111
kết quả      00000101 = 5
```

Đoạn `[64, 64)` là rỗng và phải cho 0, nhưng không được thực hiện `x >> 64` để tính nó. Xử lý đoạn rỗng trước phép dịch.

Dùng lại hàm `makeLowMask` đã nêu:

```cpp
bool extractRange(std::uint64_t x, long long left, long long right,
                  std::uint64_t &result) {
    constexpr long long WIDTH =
        std::numeric_limits<std::uint64_t>::digits;

    if (left < 0 || right < left || right > WIDTH) return false;

    if (left == right) {
        result = 0;
        return true;
    }

    std::uint64_t lowMask;
    if (!makeLowMask(right - left, lowMask)) return false;

    result = (x >> static_cast<unsigned int>(left)) & lowMask;
    return true;
}
```

Sau nhánh đoạn rỗng, ta có `left < right <= 64`, suy ra `left < 64`, nên phép dịch phải hợp lệ. Độ dài đoạn có thể bằng 64 chỉ khi lấy toàn bộ `[0, 64)`; hàm tạo mặt nạ đã xử lý trường hợp này.

Không dùng trực tiếp một công thức chứa `(uint64_t{1} << right)` cho mọi `right <= 64`, vì `right = 64` vẫn vi phạm lượng dịch.

## 12. Áp dụng vào vòng lặp bitmask và tập con

### 12.1. Cận số lượng mặt nạ

Với `0 <= n < 64`:

```cpp
std::uint64_t total = std::uint64_t{1} << n;
for (std::uint64_t mask = 0; mask < total; ++mask) {
    // Xu ly mask.
}
```

Cận `total` là số lượng mặt nạ, khác với mặt nạ đầy đủ `total - 1`. Khi `n = 64`, không thể lưu `2^64` trong chính `uint64_t`, và biểu thức tạo cận bằng dịch 64 cũng không hợp lệ.

Việc tạo mặt nạ đủ 64 bit vẫn làm được bằng `numeric_limits<uint64_t>::max()`. Nhưng nó không tạo một cận trên loại trừ bằng `2^64` để dùng như vòng lặp trên.

Thêm nữa, dù `n = 63` tạo cận đúng về ngôn ngữ, duyệt `2^63` trường hợp vẫn không thực tế trong một bài thi. Kiểm tra độ rộng và kiểm tra độ phức tạp là hai bước riêng.

### 12.2. Phép trừ từ 0 trong vòng mặt nạ con

Mẫu duyệt mặt nạ con có cả tập rỗng:

```cpp
std::uint64_t sub = mask;
while (true) {
    // Xu ly sub.
    if (sub == 0) break;
    sub = (sub - 1) & mask;
}
```

Nếu không dừng tại 0, số học không dấu cho `0 - 1` bằng mẫu toàn bit 1. AND với `mask` sẽ quay lại `mask`, tạo vòng lặp lặp lại.

Đây là một phép trừ không dấu hợp lệ nhưng làm thuật toán sai. Nó không cùng loại với phép dịch quá độ rộng. Khi gỡ lỗi, cần phân biệt tính hợp lệ của toán tử và tính đúng của điều kiện dừng.

### 12.3. Chỉ số bit lấy từ dữ liệu

Nếu đề đánh số đối tượng từ 1, còn mặt nạ dùng chỉ số từ 0, chuyển `position` thành `position - 1` sau khi kiểm tra miền đầu vào. Chẳng hạn, với `1 <= position <= 64`, chỉ số bit cuối cùng nằm trong `0..63`.

Không lấy chỉ số 64 theo cách đánh số từ 1 rồi dùng trực tiếp làm lượng dịch. Một lỗi lệch một đơn vị vừa có thể chọn sai đối tượng, vừa có thể chạm lượng dịch không hợp lệ ở phần tử cuối.

## 13. Một số biểu thức dễ gây nhầm

### 13.1. Nhiều bước hợp lệ không cho phép gộp thành một bước không hợp lệ

Với số không dấu 64 bit:

```cpp
std::uint64_t a = 1;
for (int i = 0; i < 64; ++i) a <<= 1;
```

Mỗi lần chỉ dịch 1 vị trí, hợp lệ; sau đủ bước, các bit đã bị đẩy hết ra ngoài nên `a` bằng 0.

Không được gộp thành:

```cpp
std::uint64_t a = std::uint64_t{1} << 64; // Khong hop le.
```

Lượng dịch được kiểm tra ở từng toán tử. Hai biểu thức có vẻ cùng ý tưởng lặp lại không nhất thiết đều hợp lệ theo quy tắc ngôn ngữ.

### 13.2. Đặt ngoặc theo mục tiêu

Muốn `n` bit 1 thấp:

```cpp
(std::uint64_t{1} << n) - 1
```

Không viết:

```cpp
std::uint64_t{1} << n - 1
```

Phép trừ có độ ưu tiên cao hơn dịch, nên biểu thức thứ hai được hiểu là:

```cpp
std::uint64_t{1} << (n - 1)
```

Nó tạo một bit, không phải `n` bit 1. Khi `n = 0`, còn có nguy cơ tạo lượng dịch âm hoặc một giá trị không dấu rất lớn tùy kiểu của `n`.

Kiểm tra bit cũng nên có ngoặc:

```cpp
(mask & (std::uint64_t{1} << k)) != 0
```

Cách viết ấy tách rõ bước tạo mặt nạ, AND và so sánh; dễ đọc hơn việc phụ thuộc vào trí nhớ về toàn bộ bảng ưu tiên toán tử.

### 13.3. Dịch không phải một cách tự động chữa tràn phép cộng

Nếu dùng `(left + right) >> 1` để tính trung điểm trên số không âm, phép cộng vẫn có thể vượt miền trước khi dịch. Chỉ thay phép chia bằng dịch không làm phép cộng trở nên an toàn.

Trong khoảng chỉ số không âm có `left <= right` và hiệu biểu diễn được, mẫu:

```cpp
left + (right - left) / 2
```

tránh cộng trực tiếp hai biên lớn. Điều kiện miền vẫn cần đúng; không có một toán tử bit nào tự miễn cho toàn biểu thức khỏi yêu cầu về số học.

## 14. Quy trình kiểm soát một biểu thức bit

Có thể dùng quy trình ngắn sau khi viết hoặc rà lỗi một lời giải.

### Bước 1: Ghi ý nghĩa toán học

Bạn đang cần một mặt nạ, một phần bù trong `n` bit, tích chính xác hay phép cuộn theo mô-đun? Cùng một biểu thức máy có thể hợp lệ nhưng trả kết quả không đúng mục tiêu.

### Bước 2: Xác định kiểu từng biểu thức trung gian

Bắt đầu từ hằng số và toán hạng. Xét thăng hạng trước khi nhìn phép gán cuối. Nếu cần, tách thành các biến có kiểu tường minh để quan sát.

### Bước 3: Xác nhận lượng dịch

Kiểm tra cả cận dưới lẫn cận trên: `0 <= k < W`. Nếu biến có thể âm, kiểm tra trước khi đổi sang không dấu. Nếu một nhánh đặc biệt có thể tạo `k = W`, xử lý riêng để tránh thực hiện toán tử đó.

### Bước 4: Xác nhận miền của kết quả

Với không dấu, có cho phép mất bit cao không? Với có dấu, thao tác có thỏa quy tắc C++17 không? Có phép chuyển về một kiểu hẹp hơn hoặc có dấu không chứa được kết quả không?

### Bước 5: Giới hạn về vũ trụ bài toán

Nếu chỉ `n` bit có ý nghĩa, sau NOT hoặc dữ liệu ngoài miền có cần AND với `fullMask` không? Các bit cao có thể tạo một chỉ số ngoài bảng DP hoặc một đối tượng không tồn tại.

### Bước 6: Kiểm tra độ phức tạp

Mỗi phép bit có thể là hằng số trên kiểu cố định, nhưng số phép thực hiện có thể là `2^n` hoặc `3^n`. Đúng kiểu không đồng nghĩa đủ nhanh.

## 15. Ca kiểm thử biên nên tự tạo

Các giá trị sau là đối chiếu từ quy tắc và phép tính, không phải báo cáo chạy chương trình.

### 15.1. Lượng dịch trên miền 64 bit

| `x` | `k` | Điều cần có |
|---:|---:|---|
| 0 | 0 | Hai kết quả dịch bằng 0 |
| 1 | 0 | Hai kết quả dịch bằng 1 |
| 1 | 63 | Dịch trái bằng `9223372036854775808`, dịch phải bằng 0 |
| `9223372036854775808` | 1 | Dịch trái không dấu bằng 0, dịch phải bằng `4611686018427387904` |
| `18446744073709551615` | 63 | Dịch trái bằng `9223372036854775808`, dịch phải bằng 1 |
| 0 | 64 | Lượng dịch bị từ chối trước thao tác |
| 13 | -1 | Lượng dịch bị từ chối trước thao tác |

Giá trị lớn nhất 64 bit cần được nhập, lưu và in bằng kiểu không dấu phù hợp. Không gán nó vào `long long` rồi mới chuyển sang không dấu sau.

### 15.2. Hàm tạo mặt nạ thấp

| `n` | Kết quả hoặc trạng thái |
|---:|---|
| -1 | Không hợp lệ |
| 0 | 0 |
| 1 | 1 |
| 5 | 31 |
| 63 | `9223372036854775807` |
| 64 | `18446744073709551615` |
| 65 | Không hợp lệ |

Một bộ thử chỉ dùng các giá trị từ 1 đến 63 sẽ bỏ qua đúng hai biên thường làm công thức dịch bị sai.

### 15.3. Dịch trái chính xác

Với `exactLeftShift`:

| `x` | `k` | Trạng thái cần có |
|---:|---:|---|
| 0 | 63 | Thành công, kết quả 0 |
| 1 | 63 | Thành công, kết quả `2^63` |
| 2 | 63 | Từ chối vì tích không vừa 64 bit |
| Giá trị lớn nhất uint64_t | 0 | Thành công, giữ nguyên |
| Giá trị lớn nhất uint64_t | 1 | Từ chối vì sẽ mất bit |
| 0 | 64 | Từ chối vì lượng dịch không hợp lệ, dù tích toán học vẫn là 0 |

Dòng cuối nhấn mạnh hợp đồng của hàm: nó kiểm tra một phép dịch hợp lệ với `k < 64`, không định nghĩa riêng mọi phép nhân lũy thừa trên số 0.

### 15.4. Trích đoạn bit

Với `x = 214 = 11010110₂`:

```text
extract [2, 6)  -> 5
extract [0, 8)  -> 214
extract [0, 0)  -> 0
extract [64,64) -> 0
extract [0,64)  -> 214
```

Các khoảng có biên âm, biên trái lớn hơn biên phải hoặc biên phải lớn hơn 64 phải bị từ chối.

## 16. Kiểm tra bằng công cụ và đọc kết quả chấm

Bật cảnh báo biên dịch có thể giúp phát hiện phép dịch với lượng hằng số vượt miền, chuyển đổi làm đổi giá trị hoặc một số phép so sánh có dấu với không dấu. Tuy nhiên, cảnh báo không bảo đảm bắt được mọi lượng dịch chỉ xuất hiện khi chạy.

Nếu môi trường hỗ trợ bộ kiểm tra hành vi không xác định, có thể dùng nó khi tự thử để phát hiện một số phép dịch sai. Công cụ là hỗ trợ tìm lỗi, không thay cho kiểm tra điều kiện của biểu thức. Một lần chạy không báo lỗi không chứng minh mọi đầu vào đều an toàn.

Khi nhận phản hồi từ hệ thống chấm, có thể khoanh vùng như sau:

| Phản hồi hoặc triệu chứng | Phần nên kiểm tra trước |
|---|---|
| Sai từ bit chỉ số khoảng 31 trở lên | Hằng số `1` kiểu int, mặt nạ tạo trước khi gán vào 64 bit |
| Chỉ sai ở trường hợp đủ số bit | Có phép dịch đúng bằng độ rộng, thiếu nhánh n bằng 64 |
| NOT cho một số quá lớn | Chưa giới hạn độ rộng vũ trụ hoặc chưa hiểu kiểu biểu thức |
| Giá trị 8 bit in thành ký tự | Cách xuất uint8_t, cần đổi sang kiểu số rộng hơn |
| Kết quả khác giữa cấu hình biên dịch | Tìm hành vi không xác định, giả thiết về độ rộng hoặc phép có dấu phụ thuộc môi trường |
| Mặt nạ con không kết thúc | Cập nhật từ sub bằng 0 quay lại mask |
| Sai khi có số âm | Dịch có dấu, quy tắc làm tròn hoặc chuyển đổi signed/unsigned |
| Đúng giá trị nhỏ nhưng sai tích lớn | Mất bit của phép dịch không dấu, kiểu số không đủ cho kết quả toán học |

Khi cần sửa, hãy giữ lại một ca gây lỗi nhỏ và ghi rõ kết quả mong đợi. Đừng chỉ thay mọi `int` thành `long long`: điều đó có thể chưa đổi kiểu hằng số ở đúng vị trí hoặc vẫn không xử lý lượng dịch bằng độ rộng.

## 17. Bài tập tự kiểm tra

### Câu 1

Trên môi trường có `int` 32 bit, hai dòng sau khác nhau ở đâu?

```cpp
std::uint64_t a = static_cast<std::uint64_t>(1 << 40);
std::uint64_t b = static_cast<std::uint64_t>(1) << 40;
```

### Câu 2

`uint8_t x = 1; auto y = x << 8;` có thực hiện phép dịch trên kiểu 8 bit không? Giá trị của `y` là gì trong điều kiện thăng hạng đã nêu?

### Câu 3

Với `x` không dấu 64 bit, vì sao `x << 63` có lượng dịch hợp lệ, còn `x << 64` không hợp lệ? Nếu `x = 0`, kết luận có thay đổi không?

### Câu 4

Trong C++17, có thể dùng `x >> 1` để thay `x / 2` cho mọi số nguyên có dấu không? Hãy xét `x = -3`.

### Câu 5

Một bạn muốn tạo mặt nạ 64 bit toàn 1 bằng `(uint64_t{1} << 64) - 1`. Hãy sửa và giải thích vì sao biểu thức cũ sai trước khi thực hiện phép trừ.

### Câu 6

Với `uint64_t x = uint64_t{1} << 63`, phép `x << 1` có phải hành vi không xác định không? Giá trị kết quả có đáp ứng yêu cầu nhân x với 2 chính xác trong số tự nhiên không?

### Câu 7

Trên môi trường có `unsigned int` 32 bit, `uint64_t all = ~0u;` có tạo đủ 64 bit 1 không? Hãy viết cách thể hiện mục tiêu rõ ràng hơn.

### Câu 8

Vì sao điều kiện `sub >= 0` không làm vòng lặp trên biến không dấu dừng khi giảm từ 0? Đây có cùng loại lỗi với dịch 64 vị trí trên kiểu 64 bit không?

### Câu 9

Hàm trích đoạn bit nhận khoảng `[64, 64)`. Nếu công thức tổng quát là `(x >> left) & lowMask`, cần xử lý trường hợp này theo thứ tự nào?

## 18. Đáp án tự đối chiếu

### Câu 1

Dòng đầu tính `1 << 40` trên `int` trước, nên lượng dịch không hợp lệ ở môi trường int 32 bit; phép ép kiểu kết quả đến quá muộn. Dòng sau chuyển toán hạng trái sang kiểu không dấu 64 bit trước, nên dịch 40 vị trí là hợp lệ.

### Câu 2

Không. `uint8_t` được thăng hạng thành `int` vì int chứa được mọi giá trị 0 đến 255. Biểu thức có kết quả kiểu int bằng 256. Nếu chuyển kết quả ấy về uint8_t, giá trị trở thành 0 theo mô-đun 256.

### Câu 3

Lượng dịch phải nhỏ hơn 64, không chỉ nhỏ hơn hoặc bằng 64. Giá trị 63 thỏa điều kiện, 64 không thỏa. Giá trị bên trái bằng 0 không miễn điều kiện lượng dịch, nên dịch 64 vẫn không hợp lệ.

### Câu 4

Không. Trong C++17, dịch phải một số có dấu âm phụ thuộc cách hiện thực. Ở môi trường dùng dịch phải số học, `-3 >> 1` thường là -2, trong khi `-3 / 2` bằng -1 do phép chia nguyên làm tròn về 0.

### Câu 5

Dùng:

```cpp
std::uint64_t full = std::numeric_limits<std::uint64_t>::max();
```

Phép dịch cũ có lượng dịch bằng độ rộng nên không hợp lệ; việc trừ 1 sau đó không thể sửa bước đã sai. Với một hàm tổng quát tạo n bit thấp, xử lý riêng n bằng 64 trước khi dùng công thức dịch.

### Câu 6

Không phải hành vi không xác định trong trường hợp không dấu này: lượng dịch 1 hợp lệ và kết quả bằng 0 theo mô-đun `2^64`. Nhưng tích toán học là `2^64`, không biểu diễn được trong uint64_t, nên kết quả không đáp ứng yêu cầu nhân chính xác.

### Câu 7

Không. NOT được thực hiện trên `unsigned int` 32 bit, tạo giá trị `2^32 - 1`; chuyển sang 64 bit bổ sung các bit cao bằng 0. Dùng `numeric_limits<uint64_t>::max()` khi cần toàn bộ 64 bit 1.

### Câu 8

Biến không dấu không có giá trị âm; giảm 0 bằng phép trừ không dấu cho giá trị lớn nhất. Điều kiện luôn đúng, còn công thức mặt nạ con có thể quay lại mặt nạ ban đầu. Đây là phép toán hợp lệ dẫn đến thuật toán sai điều kiện dừng, khác với một phép dịch có lượng dịch không hợp lệ.

### Câu 9

Kiểm tra miền biên trước, rồi nếu hai biên bằng nhau thì trả 0 ngay. Chỉ thực hiện phép dịch trong nhánh đoạn không rỗng. Như vậy `[64, 64)` không bao giờ dẫn đến `x >> 64`.