# Sử dụng kiểu số nguyên phù hợp và kiểm soát tràn số

Một thuật toán có công thức đúng vẫn có thể trả kết quả sai nếu chương trình không biểu diễn được các giá trị mà công thức tạo ra. Lỗi thường xuất hiện khi tổng lớn hơn từng phần tử, phép nhân được tính bằng kiểu nhỏ trước khi gán sang kiểu lớn, hoặc một chỉ số không dấu bị trừ xuống dưới 0.

Chọn kiểu dữ liệu không chỉ là chọn kiểu cho đáp án. Bạn cần xác định miền của **đầu vào, trạng thái, giá trị trung gian và đầu ra**, rồi bảo đảm từng phép toán được thực hiện trong miền đó.

Bài học dùng C++17 để minh họa vì ngôn ngữ này phân biệt rõ kiểu số có dấu, không dấu và kiểu của biểu thức. Những bước suy luận từ ràng buộc vẫn áp dụng khi giải bài bằng ngôn ngữ khác, nhưng hành vi khi vượt miền biểu diễn phải được xem theo ngôn ngữ đang dùng.

## 1. Bắt đầu từ ràng buộc, không bắt đầu từ thói quen

### 1.1. Mỗi đại lượng có một vai trò

Giả sử đề cho:

```text
1 ≤ n ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹.
```

Những đại lượng phát sinh có thể là:

| Đại lượng | Cận độ lớn | Nhận xét |
|---|---:|---|
| Một phần tử `a[i]` | `10⁹` | Vừa số nguyên có dấu 32 bit |
| Chỉ số hoặc số phần tử | 200 000 | Vừa số nguyên có dấu 32 bit |
| Tổng toàn dãy | `2 × 10¹⁴` | Không vừa số nguyên có dấu 32 bit |
| Số đoạn liên tiếp không rỗng | `20 000 100 000` | Không vừa số nguyên có dấu 32 bit |
| Tích hai phần tử | `10¹⁸` | Vừa số nguyên có dấu 64 bit |
| Tích ba phần tử | `10²⁷` | Có thể vượt số nguyên có dấu 64 bit |

Không thể kết luận mọi dữ liệu đều dùng được `int` chỉ vì từng phần tử vừa `int`. Cũng không thể kết luận `long long` giải quyết mọi biểu thức chỉ vì nó rộng hơn `int`.

### 1.2. Các miền biểu diễn thường gặp

Trong môi trường có số nguyên 32 bit và 64 bit thông dụng:

| Kiểu biểu diễn | Miền giá trị |
|---|---|
| Số nguyên có dấu 32 bit | `−2 147 483 648` đến `2 147 483 647` |
| Số nguyên không dấu 32 bit | `0` đến `4 294 967 295` |
| Số nguyên có dấu 64 bit | `−9 223 372 036 854 775 808` đến `9 223 372 036 854 775 807` |
| Số nguyên không dấu 64 bit | `0` đến `18 446 744 073 709 551 615` |

Khi viết C++, không suy kích thước chỉ từ tên kiểu trên một máy bất kỳ. Có thể kiểm tra giới hạn của môi trường đang dùng bằng:

```cpp
#include <limits>

const long long LIMIT_MAX = std::numeric_limits<long long>::max();
const long long LIMIT_MIN = std::numeric_limits<long long>::min();
```

`long long` trong C++ có ít nhất miền biểu diễn của số nguyên có dấu 64 bit. Các ví dụ cần con số giới hạn cụ thể trong bài giả sử môi trường dùng `int` 32 bit và `long long` 64 bit. Những kiểu có độ rộng cố định như `std::int64_t` có thể dùng khi môi trường cung cấp chúng.

Đừng mặc định `long` có độ rộng giống nhau trên mọi nền tảng. Nếu thuật toán cần miền 64 bit, hãy dùng kiểu có bảo đảm phù hợp với môi trường thi.

## 2. Tính cận cho giá trị trung gian

### 2.1. Tổng và hiệu

Nếu `|a[i]| ≤ A`, tổng của tối đa n phần tử có độ lớn không vượt `nA`. Đây là cận đơn giản nhưng đủ để chọn kiểu trong nhiều bài.

Hiệu hai số có thể lớn hơn độ lớn của từng số. Nếu:

```text
−2 × 10⁹ ≤ x,y ≤ 2 × 10⁹,
```

thì `x−y` có thể bằng `4 × 10⁹`, không vừa số nguyên có dấu 32 bit.

Không chỉ nhìn vào hai biến đầu vào. Kiểm tra phép trừ và kiểu thực hiện phép trừ.

### 2.2. Tích và tổng các tích

Nếu `|a| ≤ A`, `|b| ≤ B`, thì `|ab| ≤ AB`. Nếu cộng m tích như vậy, một cận độ lớn là `mAB`.

Ví dụ, tổng có trọng số:

```text
S = 1a[1] + 2a[2] + ... + na[n]
```

với `n = 200 000` và mọi `a[i] = 10⁹` có thể bằng:

```text
10⁹ × n(n+1)/2 = 20 000 100 000 000 000 000.
```

Con số này lớn hơn giới hạn số nguyên có dấu 64 bit. Mặc dù từng tích `i × a[i]` còn nhỏ hơn nhiều giới hạn đó, tổng các tích vẫn vượt.

Cần tìm kiểu rộng hơn được môi trường hỗ trợ, số nguyên lớn hoặc một cách biến đổi toán học phù hợp. Không được tự lấy mô-đun nếu đề không yêu cầu, vì đó là thay đổi kết quả bài toán.

### 2.3. Kích thước cấp phát cũng là biểu thức số

Tạo bảng `rows × cols` có thể cần một phép nhân trước khi cấp phát. Nếu hai biến là `int`, phép nhân có thể tràn trước khi chuyển sang kiểu kích thước:

```cpp
// Có thể tràn trong phép nhân int trước khi gán.
size_t cells = rows * cols;
```

Có thể chuyển kiểu trước phép nhân:

```cpp
size_t cells = static_cast<size_t>(rows) * cols;
```

Cách này chỉ có ý nghĩa khi rows và cols không âm, tích vừa miền `size_t` và dung lượng bảng đáp ứng giới hạn bộ nhớ. Chuyển sang kiểu rộng hơn không biến một bảng hàng trăm gigabyte thành khả thi.

## 3. Kiểu của biến đích không quyết định kiểu phép tính

### 3.1. Gán sang kiểu rộng có thể đã quá muộn

Trong môi trường `int` 32 bit:

```cpp
int a = 1000000000;
int b = 1000000000;
long long product = a * b;  // Sai: phép nhân được tính bằng int.
```

Hai toán hạng đều là `int`, nên phép nhân không tự chuyển thành `long long` chỉ vì biến nhận kết quả có kiểu đó.

Chuyển ít nhất một toán hạng trước phép nhân:

```cpp
long long product = 1LL * a * b;
// Hoặc:
long long product2 = static_cast<long long>(a) * b;
```

Trong hai cách này, phép nhân được thực hiện bằng `long long`, và giá trị `10¹⁸` vừa miền đã giả định.

Cách sau vẫn quá muộn:

```cpp
long long product = static_cast<long long>(a * b);
```

Nó yêu cầu tính `a*b` trước, rồi mới chuyển kết quả. Nếu phép nhân đã vượt miền, phép ép kiểu ngoài không sửa được lỗi.

### 3.2. Thứ tự trong một chuỗi phép nhân cũng quan trọng

Với n là `int`, công thức đếm đoạn:

```cpp
long long segments = n * (n + 1) / 2;  // Có thể tràn trước phép chia.
```

Dù đáp án sau khi chia nhỏ hơn tích trung gian, chương trình vẫn phải tính tích theo cách đã viết. Có thể dùng:

```cpp
long long segments = 1LL * n * (n + 1) / 2;
```

Với `n ≤ 200 000`, cả tích trung gian lẫn kết quả đều vừa `long long`.

Nhưng với một n lớn hơn nhiều, ngay cả `1LL` cũng chưa đủ. Cần kiểm tra lại cận của tích. Một số công thức có thể chia một thừa số chẵn cho 2 trước khi nhân, nhưng phải bảo đảm phép chia giữ nguyên giá trị toán học và tích còn lại vẫn vừa kiểu.

### 3.3. Cộng dồn phải khởi tạo bằng kiểu phù hợp

Một lỗi tương tự xảy ra khi dùng hàm cộng dồn mà kiểu tổng được suy từ giá trị khởi tạo:

```cpp
#include <numeric>

long long total = std::accumulate(a.begin(), a.end(), 0);
```

Giá trị khởi tạo `0` có kiểu `int`; với cách gọi này, phép cộng dồn dùng kiểu tổng đó. Nếu cần `long long`, dùng:

```cpp
long long total = std::accumulate(a.begin(), a.end(), 0LL);
```

Dù mảng chứa `long long`, vẫn cần đọc hợp đồng của hàm và kiểu kết quả trung gian. “Đã khai báo biến cuối là kiểu lớn” không đủ cho mọi thao tác thư viện.

## 4. Tràn số có dấu và không dấu không có cùng ý nghĩa

### 4.1. Số nguyên có dấu trong C++

Nếu kết quả phép toán số nguyên có dấu vượt miền biểu diễn, C++ có thể rơi vào hành vi không xác định. Không nên dự đoán nó chắc chắn quay vòng, trở thành số âm hay giữ một giá trị cố định.

Vì vậy, mẫu kiểm tra sau không phải cách phát hiện tràn đáng tin:

```cpp
long long c = a + b;  // Nếu tràn, lỗi đã xảy ra ở đây.
if (c < a) {
    // Không phải phép kiểm tra tổng quát an toàn cho số có dấu.
}
```

Cần chứng minh cận trước hoặc kiểm tra điều kiện an toàn trước khi thực hiện phép toán.

### 4.2. Số nguyên không dấu

Số nguyên không dấu có phép toán theo mô-đun của miền kiểu. Ví dụ với kiểu không dấu 32 bit, tăng từ giá trị lớn nhất thêm 1 cho kết quả 0.

Hành vi này được xác định, nhưng không có nghĩa kết quả phù hợp với bài toán. Nếu đang đếm số cặp, việc đáp án quay về 0 vẫn là sai. Không đổi mọi biến sang không dấu chỉ để “tránh hành vi không xác định”.

Một số thuật toán chủ động dùng phép toán theo mô-đun của kiểu không dấu. Khi đó nó phải là một phần của thiết kế và chứng minh, không phải một cách chữa tràn tùy tiện.

### 4.3. Trộn số có dấu với không dấu

`vector::size()` trả về một kiểu kích thước không dấu. Một giá trị âm khi so sánh với nó có thể bị chuyển thành số không dấu lớn theo quy tắc chuyển kiểu:

```cpp
int index = -1;
// Không dùng phép so sánh này để kết luận index là chỉ số hợp lệ.
if (index < a.size()) {
    // ...
}
```

Nếu dùng chỉ số có dấu, kiểm tra âm trước rồi chuyển kiểu có kiểm soát:

```cpp
if (index >= 0 && static_cast<size_t>(index) < a.size()) {
    // index hợp lệ.
}
```

Trong một bài biết n vừa `int`, có thể dùng n kiểu `int` nhất quán cho các vòng duyệt và chuyển chỉ số khi cần. Không ép kích thước cực lớn xuống `int` nếu chưa có cận bảo đảm.

## 5. Các phép toán dễ bị bỏ sót

### 5.1. Lấy trị tuyệt đối sau khi đã trừ sai

```cpp
int x = 2000000000;
int y = -2000000000;
long long distance = std::abs(x - y);  // Hiệu int đã có thể tràn.
```

Chuyển kiểu trước phép trừ:

```cpp
long long difference = static_cast<long long>(x) - y;
long long distance = std::abs(difference);
```

Cách sửa này an toàn với cận x, y đã nêu vì hiệu có độ lớn không vượt `4 × 10⁹`.

Tuy nhiên, trị tuyệt đối của số nhỏ nhất trong một kiểu có dấu không nhất thiết biểu diễn được trong chính kiểu đó. Với số nguyên có dấu 64 bit, độ lớn của giá trị nhỏ nhất là `2⁶³`, lớn hơn giá trị dương lớn nhất `2⁶³−1`.

Do đó, không gọi `abs` hoặc đổi dấu một số bất kỳ mà không xét khả năng nó là giá trị nhỏ nhất. Nếu miền đề có thể chạm điểm ấy, cần cách biểu diễn độ lớn hoặc phép so sánh phù hợp hơn.

### 5.2. Chia và làm tròn lên

Với a không âm và b dương, thường cần tính `ceil(a/b)`. Công thức:

```cpp
(a + b - 1) / b
```

có thể tràn ở phép cộng dù kết quả cuối nhỏ. Một dạng không cần cộng hai giá trị lớn:

```cpp
a / b + (a % b != 0)
```

Dạng này dựa vào a ≥ 0, b > 0. Không áp dụng nguyên công thức cho mọi số âm mà chưa xét quy tắc chia.

Trong C++, phép chia số nguyên có dấu làm tròn về 0. Ví dụ `-7 / 3` bằng `-2`. Nó khác phép lấy sàn toán học, vốn cho `-3`. Nếu dùng Python, `-7 // 3` là `-3`; cùng công thức có thể cần điều chỉnh khi chuyển ngôn ngữ.

Ngoài chia cho 0, phép chia số nguyên có dấu nhỏ nhất cho −1 cũng có kết quả không vừa kiểu đó. Khi miền cho phép hai toán hạng này, cần xử lý trước phép chia hoặc phép lấy dư liên quan.

### 5.3. Tính điểm giữa

Một cách thường dùng trong tìm kiếm nhị phân là:

```cpp
long long mid = low + (high - low) / 2;
```

Nó tránh cộng trực tiếp `low + high`, với điều kiện hiệu `high-low` vừa kiểu và các cận có quan hệ phù hợp. Trong nhiều bài có `0 ≤ low ≤ high ≤ LIMIT_MAX`, điều kiện này được đáp ứng.

Không coi công thức là bảo đảm an toàn cho mọi cặp số nguyên có dấu. Nếu low rất âm và high rất dương, hiệu cũng có thể vượt miền. Cần dùng cận đã chứng minh của chính bài toán.

### 5.4. Dịch bit

Biểu thức `1 << k` bắt đầu từ một giá trị có kiểu `int`; nó không tự tạo một mặt nạ rộng tùy ý. Dịch với số vị trí âm hoặc không nhỏ hơn độ rộng của kiểu toán hạng đã được thăng hạng là không hợp lệ.

Nếu môi trường có `std::uint64_t` và cần mặt nạ 64 bit, có thể viết:

```cpp
std::uint64_t mask = std::uint64_t{1} << k;
```

với điều kiện đã kiểm tra `0 ≤ k < 64`. Nếu cần giá trị dương `2ᵏ` trong kiểu có dấu 64 bit, chỉ có thể dùng k tới 62. Một bit đặt được trong kiểu không dấu chưa chắc là một số dương biểu diễn được trong kiểu có dấu tương ứng.

Cũng phải kiểm tra kích thước bảng `2ᵏ` theo bộ nhớ. Một phép dịch hợp lệ không chứng minh có thể cấp phát số phần tử ấy.

## 6. Kiểm tra trước phép cộng hoặc phép nhân

### 6.1. Cộng hai số có dấu

Nếu cần một hàm cộng tổng quát và báo thất bại khi vượt miền `long long`, có thể kiểm tra trước:

```cpp
#include <limits>

bool safeAdd(long long a, long long b, long long& result) {
    const long long maximum = std::numeric_limits<long long>::max();
    const long long minimum = std::numeric_limits<long long>::min();

    if (b > 0 && a > maximum - b) {
        return false;
    }
    if (b < 0 && a < minimum - b) {
        return false;
    }
    result = a + b;
    return true;
}
```

Các phép trừ dùng để kiểm tra được đặt dưới điều kiện về dấu tương ứng. Chỉ thực hiện `a+b` sau khi biết nó nằm trong miền.

Trong thi đấu, nếu ràng buộc đã chứng minh tổng luôn vừa kiểu thì không cần thêm kiểm tra cho mọi lần cộng. Mục đích là có cơ sở an toàn, bằng chứng minh cận hoặc bằng kiểm tra phù hợp với yêu cầu bài.

### 6.2. So sánh tích mà không tạo tích

Giả sử `a,b,limit` đều không âm và vừa `long long`. Muốn biết `a*b ≤ limit`, có thể kiểm tra:

```cpp
bool productWithin(long long a, long long b, long long limit) {
    // Tiền điều kiện: a >= 0, b >= 0, limit >= 0.
    return a == 0 || b <= limit / a;
}
```

Nhánh `a == 0` tránh chia cho 0. Với a dương, bất đẳng thức tương đương với `b ≤ floor(limit/a)`, nên không cần tạo tích có thể quá lớn.

Phải giữ điều kiện không âm. Khi có số âm, chia bất đẳng thức có thể đổi chiều và cần xử lý các trường hợp khác.

### 6.3. Dừng khi đã đạt một ngưỡng

Trong một hàm kiểm tra chỉ cần biết tổng các số không âm có ít nhất G hay không, không cần tính phần dư vượt G. Có thể dùng:

```cpp
long long need = goal;  // goal > 0
for (long long amount : amounts) {  // amount >= 0
    if (amount >= need) {
        return true;
    }
    need -= amount;
}
return false;
```

Nếu chưa trả về, need luôn dương và không vượt goal. Cách này tránh cộng một tổng rất lớn chỉ để so sánh với ngưỡng nhỏ.

Không áp dụng dừng sớm như vậy nếu các số phía sau có thể âm và bài yêu cầu tổng cuối cùng. Một tổng tạm đã đủ ngưỡng có thể giảm trở lại.

## 7. Mô-đun không tự ngăn tràn

### 7.1. Nhân trước rồi lấy dư vẫn có thể quá muộn

```cpp
long long answer = (a * b) % mod;
```

Phép nhân xảy ra trước phép lấy dư. Nếu tích không vừa kiểu, `% mod` không sửa được nó.

Nếu đã chuẩn hóa `0 ≤ a,b < mod` và `mod = 1 000 000 007`, tích lớn nhất là `(mod−1)²`, vẫn vừa số nguyên có dấu 64 bit. Đây là căn cứ hợp lệ để dùng phép nhân thông thường trong miền ấy.

Nếu mod cỡ `10¹⁸`, tích có thể cỡ `10³⁶`, không còn vừa. Cần một kiểu rộng hơn được môi trường hỗ trợ, số nguyên lớn hoặc phép nhân mô-đun được thiết kế tránh tràn. Không suy sự an toàn từ việc đề có chữ “mô-đun”.

### 7.2. Chuẩn hóa phần dư âm

Với mod dương, phần dư của số âm trong C++ có thể âm. Để đưa kết quả vào `[0,mod)`, có thể dùng:

```cpp
long long r = x % mod;
if (r < 0) {
    r += mod;
}
```

Khi r âm, giá trị sau cộng nằm trong miền từ 0 đến `mod−1`, nên phép cộng này an toàn nếu mod dương vừa kiểu. Cách viết hai bước tránh việc luôn cộng mod vào một phần dư đã dương lớn, vốn có thể tràn khi mod gần giới hạn kiểu.

### 7.3. Cộng hai phần dư lớn

Ngay cả khi `0 ≤ u,v < mod`, tổng `u+v` vẫn có thể vượt kiểu nếu mod rất lớn. Một cách cộng mô-đun dưới những điều kiện ấy là:

```cpp
long long addMod(long long u, long long v, long long mod) {
    // 0 <= u,v < mod; 0 < mod <= LLONG_MAX.
    if (u >= mod - v) {
        return u - (mod - v);
    }
    return u + v;
}
```

Ở nhánh cuối, điều kiện bảo đảm `u+v < mod`, nên tổng vừa kiểu. Nhánh đầu trừ một lượng không lớn hơn u. Đây là ví dụ biến đổi biểu thức dựa trên miền giá trị, không phải một quy tắc áp dụng khi đầu vào chưa được chuẩn hóa.

## 8. Chỉ số không dấu và vòng lặp ngược

Nếu n có kiểu không dấu, biểu thức `n-1` khi n bằng 0 trở thành giá trị không dấu rất lớn. Vòng lặp sau vì thế có vấn đề:

```cpp
// Không dùng mẫu này cho kích thước không dấu.
for (size_t i = a.size() - 1; i >= 0; --i) {
    // ...
}
```

Điều kiện `i >= 0` luôn đúng đối với kiểu không dấu. Một dạng dễ đọc và xử lý được cả mảng rỗng:

```cpp
for (size_t i = a.size(); i > 0; --i) {
    // Xử lý a[i - 1].
}
```

Mẫu này chỉ trừ 1 bên trong khi i dương. Nếu đề bảo đảm kích thước vừa `int`, cũng có thể dùng chỉ số có dấu sau khi chuyển kích thước hợp lệ.

Lỗi chỉ số không dấu có thể biểu hiện thành truy cập ngoài mảng hoặc vòng lặp không kết thúc. Nó liên quan đến miền biểu diễn và phép trừ, không chỉ là một lỗi “thiếu một đơn vị”.

## 9. Ví dụ hoàn chỉnh: truy vấn tổng đoạn

### 9.1. Đề bài

Cho dãy n số nguyên và q truy vấn. Mỗi truy vấn cho hai chỉ số l, r, yêu cầu in tổng từ vị trí l đến r, tính cả hai đầu.

```text
1 ≤ n,q ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
1 ≤ l ≤ r ≤ n
```

Đầu vào có một bộ dữ liệu: `n q`, n số của dãy, rồi q cặp `l r`. Đầu ra gồm q dòng kết quả.

Ví dụ:

```text
Input
3 2
1000000000 1000000000 1000000000
1 3
2 2

Output
3000000000
1000000000
```

### 9.2. Phân tích kiểu số

Đặt `prefix[i]` là tổng i phần tử đầu, `prefix[0] = 0`:

```text
sum(l,r) = prefix[r] - prefix[l-1].
```

Mỗi tổng tiền tố có độ lớn không vượt `2 × 10¹⁴`. Phép trừ hai tiền tố biểu diễn đúng tổng một đoạn, cũng có độ lớn không vượt `2 × 10¹⁴` theo ràng buộc số phần tử và giá trị. Cả hai đều vừa `long long` trên môi trường đã giả định.

n, q và chỉ số có thể dùng `int` trong môi trường `int` 32 bit. Không cần dùng kiểu 64 bit cho mọi biến nếu vai trò của nó có cận nhỏ rõ ràng.

### 9.3. Cài đặt C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<long long> prefix(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        long long value;
        cin >> value;
        prefix[i] = prefix[i - 1] + value;
    }

    while (q--) {
        int left, right;
        cin >> left >> right;
        long long answer = prefix[right] - prefix[left - 1];
        cout << answer << '\n';
    }

    return 0;
}
```

Không cần giữ một bản sao của dãy vì chỉ dùng các giá trị để xây tiền tố. Thời gian `O(n+q)`, bộ nhớ `O(n)`.

Nếu riêng mảng tiền tố được lưu bằng `int`, ví dụ ba phần tử `10⁹` đã làm tổng vượt giới hạn 32 bit. Việc chỉ khai báo biến answer là `long long` không cứu được dữ liệu tiền tố đã tính sai.

Ở n tối đa, `n+1` phần tử 8 byte chiếm khoảng 1,6 triệu byte cho dữ liệu. Dùng kiểu rộng hơn làm tăng bộ nhớ nhưng vẫn phù hợp với quy mô này; sự đánh đổi phải được tính cụ thể thay vì đổi sang kiểu nhỏ không đủ miền.

## 10. Kiểm thử lỗi số học có chủ đích

### 10.1. Ca nhỏ có giá trị lớn

Không cần n lớn mới làm lộ lỗi tràn:

| Phép tính hoặc chương trình | Ca kiểm tra | Điều cần xác nhận |
|---|---|---|
| Tổng bằng kiểu 32 bit | Ba số `10⁹` | Kết quả đúng `3 × 10⁹` |
| Nhân hai `int` rồi gán rộng | `a=b=10⁹` | Tích phải là `10¹⁸`, cần kiểu rộng trước phép nhân |
| Trừ tọa độ | `x=2×10⁹`, `y=−2×10⁹` | Hiệu `4×10⁹`, cần chuyển kiểu trước khi trừ |
| Đếm đoạn | `n=200000` | `20 000 100 000`, không vừa 32 bit |
| Chia làm tròn lên | a gần giới hạn kiểu, b dương | Không tạo `a+b−1` vượt miền |
| Duyệt ngược mảng không dấu | Mảng rỗng trong hàm tổng quát | Không lấy `size−1` trước khi biết size dương |

Chỉ dùng mảng rỗng để kiểm tra một hàm tổng quát hoặc một đề cho phép rỗng. Nếu bài cụ thể bảo đảm n ≥ 1, ca rỗng không bác bỏ lời giải trên miền của đề.

### 10.2. Kiểm tra gần biên của kiểu

Với hàm `safeAdd`, cần thử tổng ngay tại giới hạn, vượt giới hạn, b bằng 0 và hai số trái dấu. Với hàm chỉ nhận số không âm, đừng tự dùng đầu vào âm rồi kết luận hàm sai mà bỏ qua tiền điều kiện.

Nếu công cụ cục bộ hỗ trợ bộ kiểm tra hành vi không xác định, có thể dùng nó để tìm một số lỗi số học trong các ca đã chạy. Công cụ đó không chứng minh mọi biểu thức an toàn trên đầu vào chưa thử và không thay thế phân tích cận.

Không đo thời gian của bản có kiểm tra bổ sung rồi mặc định nó giống cấu hình chạy trên hệ thống chấm; phép đo cần đúng bối cảnh.

### 10.3. Đối chiếu bằng cách tính độc lập

Với các biểu thức đơn lẻ, có thể dùng số nguyên lớn của một ngôn ngữ hoặc công cụ hỗ trợ để tính đáp án đối chứng. Python `int` không bị giới hạn cố định ở 32 hay 64 bit theo cách các kiểu máy trong ví dụ C++ bị giới hạn, nhưng thời gian và bộ nhớ vẫn phụ thuộc độ lớn số.

Khi đối chiếu chia số âm hoặc lấy dư, lưu ý khác biệt ngữ nghĩa giữa ngôn ngữ. Hai kết quả khác nhau có thể do quy tắc làm tròn, không phải do một bên tràn.

Nếu chương trình sai, tìm phép toán đầu tiên vượt cận hoặc khác ý nghĩa toán học. Đừng chỉ nhìn giá trị cuối cùng bị âm rồi thêm lấy trị tuyệt đối; thao tác đó thường che lỗi thay vì khôi phục đáp án.

## 11. Bài tập tự đối chiếu

1. Với n ≤ 300 000 và mỗi phần tử không âm không vượt `10⁹`, tổng lớn nhất là bao nhiêu? Số nguyên có dấu 32 bit có đủ không?
2. Tại sao `long long p = static_cast<long long>(a*b)` có thể vẫn sai nếu a, b là `int`?
3. Với `n = 200000`, vì sao phép chia 2 ở cuối công thức `n*(n+1)/2` không ngăn được tràn ở phép nhân trước đó?
4. Một phần dư đã nằm trong `[0,mod)` có bảo đảm tích hai phần dư vừa `long long` không?
5. Tại sao dùng không dấu không tự sửa được bài đếm số cặp có đáp án quá lớn?
6. Với a ≥ 0 và b > 0, hãy viết phép chia làm tròn lên không cần tạo tổng `a+b−1`.
7. Một phép tính chỉ cần biết tích a*b không vượt L, cả ba không âm. Khi a > 0, có thể dùng phép so sánh nào thay phép nhân?
8. Trong bài tổng đoạn, nếu các phần tử có thể âm, vì sao khởi tạo tổng tiền tố bằng 0 vẫn đúng?

### Gợi ý đối chiếu

1. `3 × 10¹⁴`; không vừa 32 bit nhưng vừa kiểu có dấu 64 bit.
2. Phép nhân được tính trước bằng kiểu của các toán hạng. Cần chuyển ít nhất một toán hạng trước phép nhân.
3. Máy phải thực hiện tích trung gian theo biểu thức; giá trị đã vượt kiểu trước khi được chia nhỏ.
4. Không. Cần chặn tích theo `(mod−1)²` hoặc dùng phương pháp nhân phù hợp với miền mod.
5. Không dấu vẫn có miền hữu hạn; kết quả quay theo mô-đun của kiểu có thể khác đáp án toán học.
6. `a/b + (a%b != 0)`, với đúng các điều kiện dấu đã nêu.
7. `b ≤ L/a`; xử lý a = 0 riêng để không chia cho 0.
8. `prefix[0]` biểu diễn tổng của không phần tử, đúng bằng 0. Các tiền tố sau được cộng theo thứ tự; không đòi hỏi mọi tiền tố đều dương hay tăng.

Khi chuyển công thức sang mã, hãy đi từ miền giá trị đến kiểu của từng biểu thức. Chuyển kiểu trước phép toán cần độ rộng lớn hơn, kiểm tra các giá trị trung gian và giữ rõ điều kiện về dấu. Đây là cách bảo toàn lập luận thuật toán trong giới hạn biểu diễn của chương trình.