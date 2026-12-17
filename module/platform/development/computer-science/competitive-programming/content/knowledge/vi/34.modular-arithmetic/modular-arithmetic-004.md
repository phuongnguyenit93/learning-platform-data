# Tìm nghịch đảo modulo và kiểm tra điều kiện tồn tại

Trong số học modulo, chia không phải là một phép toán luôn thực hiện được. Biểu thức a / b sau khi lấy modulo không thể được tính bằng phép chia số nguyên, và cũng không thể thay bằng a × b^(m−2) nếu chưa biết các điều kiện của mô-đun và mẫu số.

Nghịch đảo modulo biến một phép “chia cho b” hợp lệ thành phép nhân với một phần tử đặc biệt. Bài học trình bày điều kiện tồn tại, chứng minh qua Bézout, cách tìm bằng Euclid mở rộng, lựa chọn dùng Fermat khi mô-đun nguyên tố và cách xử lý phương trình tuyến tính khi hệ số không có nghịch đảo.

Các công thức chính giả sử **m >= 2**. Cài đặt C++17 mẫu nhận mô-đun tới 10^9 để các phép toán trung gian được kiểm soát rõ bằng int64_t.

## 1. Nghịch đảo modulo là gì?

Với số nguyên a và mô-đun m, một số nguyên x là nghịch đảo nhân của a modulo m nếu:

~~~text
a × x ≡ 1 (mod m)
~~~

Tương đương:

~~~text
m chia hết a×x - 1
~~~

Ta thường viết:

~~~text
x ≡ a^(-1) (mod m)
~~~

Ký hiệu này không có nghĩa x = 1/a theo số thực. Nó là một lớp số nguyên sao cho nhân với a cho số dư 1.

Ví dụ:

~~~text
3 × 5 = 15 ≡ 1 (mod 7)
~~~

Nên 5 là đại diện của nghịch đảo của 3 modulo 7. Các số 5, 12, −2 đều cùng lớp modulo 7 và đều thỏa phương trình.

Trong chương trình, thường trả đại diện chuẩn:

~~~text
0 <= x < m
~~~

Với m >= 2, nghịch đảo nếu tồn tại thực tế thuộc 1..m − 1, vì a × 0 không đồng dư 1.

### 1.1. Nghịch đảo phụ thuộc cả mô-đun

~~~text
3^(-1) mod 7 = 5
3^(-1) mod 8 = 3
3 không có nghịch đảo mod 9
~~~

Không lưu một inverse chỉ theo a rồi dùng nó cho nhiều mô-đun khác nhau.

Nếu a và a + km cùng lớp modulo m thì chúng có cùng nghịch đảo. Vì vậy có thể chuẩn hóa a trước khi tìm:

~~~text
a0 = a mod m, chọn trong 0..m-1
~~~

Ví dụ −3 modulo 11 có đại diện 8; 8 × 7 = 56 ≡ 1 nên nghịch đảo của −3 modulo 11 là 7.

### 1.2. Không phải mọi số khác 0 đều có nghịch đảo

Modulo 8:

~~~text
3 × 3 ≡ 1
5 × 5 ≡ 1
7 × 7 ≡ 1
~~~

Nhưng 2 không có nghịch đảo. Mọi tích 2x đều chẵn, nên không thể để lại số dư 1 modulo một số chẵn.

Điều cần kiểm tra không chỉ là a != 0 trong số nguyên. a = 14 vẫn khác 0 nhưng a ≡ 0 modulo 7, nên không thể có nghịch đảo modulo 7.

## 2. Điều kiện cần và đủ: gcd(a, m) = 1

Với m >= 2:

~~~text
a có nghịch đảo modulo m
<=> gcd(a, m) = 1
~~~

Đây là điều kiện toán học phải được kiểm tra hoặc được suy ra từ giả thiết đề, không phải một ngoại lệ có thể bỏ qua.

### 2.1. Chiều cần

Nếu x là nghịch đảo thì tồn tại số nguyên k sao cho:

~~~text
a×x - k×m = 1
~~~

Gọi g = gcd(a, m). Vì g chia a và m, nó chia mọi tổ hợp nguyên của hai số ấy, do đó chia 1. Chỉ có thể g = 1.

Vì vậy, chỉ cần phát hiện gcd > 1 đã đủ chứng minh không có nghịch đảo; không cần thử mọi x.

### 2.2. Chiều đủ

Theo đẳng thức Bézout, tồn tại các số nguyên x, y sao cho:

~~~text
a×x + m×y = gcd(a, m)
~~~

Nếu gcd bằng 1, lấy modulo m:

~~~text
a×x ≡ 1 (mod m)
~~~

x chính là một nghịch đảo. Euclid mở rộng tìm đồng thời gcd và các hệ số Bézout này.

Định nghĩa, điều kiện tồn tại và hai hướng tìm nghịch đảo được trình bày trong [CP-Algorithms — Modular Multiplicative Inverse](https://cp-algorithms.com/algebra/module-inverse.html).

### 2.3. Vì sao nghịch đảo duy nhất theo lớp modulo?

Giả sử x, z cùng là nghịch đảo:

~~~text
a×x ≡ 1
a×z ≡ 1
~~~

Vì a có nghịch đảo, nhân hai vế của a(x − z) ≡ 0 với một nghịch đảo của a:

~~~text
x - z ≡ 0 (mod m)
~~~

Nên x, z cùng lớp. Do mỗi lớp có đúng một đại diện trong 0..m − 1, kết quả chuẩn hóa là duy nhất.

Có thể chứng minh bằng gcd: m chia a(x − z) và gcd(a, m) = 1 buộc m chia x − z. Không cần đòi các hệ số Bézout x, y trong số nguyên là duy nhất.

### 2.4. Mô-đun hợp số vẫn có thể có nghịch đảo

Không cần m nguyên tố để dùng Euclid mở rộng:

~~~text
5^(-1) mod 12 = 5, vì 25 ≡ 1
7^(-1) mod 12 = 7, vì 49 ≡ 1
~~~

Trong các lớp modulo 12, những lớp có nghịch đảo là 1, 5, 7, 11.

Nguyên tố chỉ là một giả thiết mạnh giúp mọi lớp khác 0 có nghịch đảo. Điều kiện tổng quát vẫn là nguyên tố cùng nhau với m.

### 2.5. Mô-đun 0, 1 và số âm

Bài học định nghĩa API cho m >= 2:

- m = 0 không hợp lệ cho phép lấy dư.
- m âm không thuộc giao diện; không tự thay bằng trị tuyệt đối mà bỏ qua miền số.
- m = 1 được loại riêng khỏi bài mẫu.

Về toán học, modulo 1 có một lớp duy nhất và 1 ≡ 0, nên có thể có quy ước đại số/API cho nghịch đảo trong trường hợp suy biến này. Một số thư viện chấp nhận m = 1. Điều đó không phải lý do để đưa nó ngầm vào giao diện đang quy định m >= 2.

Khi dùng thư viện hoặc nộp đề khác, đọc đúng hợp đồng. Chẳng hạn [AtCoder Library — inv_mod](https://atcoder.github.io/ac-library/production/document_en/math.html) nêu riêng miền mô-đun và điều kiện gcd cho người gọi.

## 3. Chuẩn hóa đầu vào và đầu ra

Trong C++17, phép % với toán hạng trái âm có thể cho số dư âm. Ví dụ:

~~~text
-3 % 11 = -3
~~~

Muốn một đại diện trong [0, m):

~~~cpp
#include <cstdint>

int64_t normalize(int64_t value, int64_t mod) {
    value %= mod; // Tien dieu kien: mod > 0.
    if (value < 0) {
        value += mod;
    }
    return value;
}
~~~

Sau value %= mod:

~~~text
-mod < value < mod
~~~

Nếu âm, cộng mod cho kết quả đúng trong 0..mod − 1.

Dạng điều kiện này tránh việc luôn cộng mod trong (value % mod + mod) % mod. Với mô-đun gần giới hạn kiểu, phép cộng không cần thiết ở nhánh số dư dương có thể tràn.

Quy tắc chia/lấy dư và hiện tượng tràn số nguyên có dấu trong C++ được mô tả tại [cppreference — Arithmetic operators](https://en.cppreference.com/cpp/language/operator_arithmetic).

### 3.1. Không cần lấy trị tuyệt đối của a

Để kiểm tra gcd hoặc tìm inverse, có thể chuẩn hóa a thành a0 không âm rồi làm việc với a0 và m:

~~~text
gcd(a, m) = gcd(a0, m)
~~~

Cách này tránh một mẫu nguy hiểm: abs của số nguyên âm nhỏ nhất có thể không biểu diễn được trong cùng kiểu có dấu.

Trong bản mẫu, m dương và không bằng −1, nên phép a % m không gặp trường hợp chia số nguyên âm nhỏ nhất cho −1. Khi đổi giao diện, vẫn cần xét lại miền số và phép chuẩn hóa thật dùng.

### 3.2. Chuẩn hóa hệ số Bézout

Euclid mở rộng có thể cho x âm:

~~~text
17×(-5) + 43×2 = 1
~~~

Nghịch đảo chuẩn của 17 modulo 43 là:

~~~text
-5 mod 43 -> 38
~~~

Không in −5 nếu đề yêu cầu đại diện không âm. Cũng không lấy abs(−5) = 5: trị tuyệt đối không bảo toàn lớp đồng dư ở đây; 17 × 5 không đồng dư 1 modulo 43.

## 4. Euclid mở rộng tìm gì?

Euclid thường cho gcd(a, b). Bản mở rộng còn tìm x, y:

~~~text
a×x + b×y = gcd(a, b)
~~~

Với a, b không âm, b > 0 trong lời gọi đầu, đặt:

~~~text
a = q×b + r
r = a % b
~~~

Nếu lời gọi con cho:

~~~text
b×x1 + r×y1 = g
~~~

thay r = a − qb:

~~~text
a×y1 + b×(x1 − q×y1) = g
~~~

Do đó:

~~~text
x = y1
y = x1 - q×y1
~~~

Trường hợp dừng b = 0:

~~~text
g = a
x = 1
y = 0
~~~

Công thức hồi ngược và cách viết lặp bằng các bất biến hệ số được trình bày trong [CP-Algorithms — Extended Euclidean Algorithm](https://cp-algorithms.com/algebra/extended-euclid-algorithm.html).

### 4.1. Tính tay 17 modulo 43

Chia Euclid:

~~~text
43 = 2×17 + 9
17 = 1×9 + 8
 9 = 1×8 + 1
 8 = 8×1 + 0
~~~

Gcd bằng 1, nên inverse tồn tại.

Thế ngược:

~~~text
1 = 9 - 8
  = 9 - (17 - 9)
  = 2×9 - 17
  = 2×(43 - 2×17) - 17
  = 2×43 - 5×17
~~~

Hệ số của 17 là −5. Chuẩn hóa:

~~~text
inverse = 38
17×38 = 646 = 15×43 + 1
~~~

Dòng kiểm tra cuối dùng phép nhân nguyên, không dùng phép chia số thực.

### 4.2. Một ví dụ không có nghịch đảo

Với a = 6, m = 15:

~~~text
15 = 2×6 + 3
6 = 2×3 + 0
gcd = 3
~~~

Euclid mở rộng có thể tìm x, y sao cho:

~~~text
6x + 15y = 3
~~~

Ví dụ x = −2, y = 1. Nhưng lấy x = −2 rồi chuẩn hóa không tạo inverse:

~~~text
6×13 ≡ 3 (mod 15)
~~~

Nó cho số dư gcd, không phải 1. Bắt buộc kiểm tra g == 1 trước khi dùng hệ số làm nghịch đảo.

### 4.3. Phiên bản lặp và bất biến

Giữ hai số dư r0, r1 và hai cặp hệ số:

~~~text
r0 = a0×x0 + m×y0
r1 = a0×x1 + m×y1
~~~

Khởi tạo:

~~~text
r0 = a0, x0 = 1, y0 = 0
r1 = m,  x1 = 0, y1 = 1
~~~

Mỗi bước q = r0/r1:

~~~text
(r0, r1) -> (r1, r0 - q×r1)
(x0, x1) -> (x1, x0 - q×x1)
(y0, y1) -> (y1, y0 - q×y1)
~~~

Cập nhật bằng các biến tạm để các biểu thức cùng dùng giá trị cũ. Khi r1 = 0, r0 là gcd và x0, y0 là hệ số cần.

Vì a0 < m, bước đầu có thể có q = 0; nó chỉ hoán đổi vai trò hai số dư, không phải lỗi.

### 4.4. Chi phí

Euclid có O(log m) bước chia với a0 trong 0..m − 1. Bản mở rộng thêm số phép toán hằng số ở mỗi bước, nên:

~~~text
thời gian theo số phép toán kiểu máy: O(log m)
bộ nhớ bản lặp: O(1)
~~~

Đây là phân tích trong miền số nguyên có kích thước kiểu máy của bài thi. Nếu dùng số nguyên lớn nhiều chữ số, chi phí mỗi phép chia/nhân còn phụ thuộc số bit; không gán nguyên mô hình O(1) cho các phép toán ấy.

## 5. Cài đặt C++17 đầy đủ cho mô-đun bất kỳ trong giới hạn mẫu

### 5.1. Đề mẫu

Cho q truy vấn (a, m):

~~~text
1 <= q <= 100 000
-10^18 <= a <= 10^18
2 <= m <= 10^9
~~~

Mỗi truy vấn in:

- Nghịch đảo chuẩn trong 0..m − 1 nếu tồn tại.
- NONE nếu gcd(a, m) != 1.

Mô-đun có thể là nguyên tố hoặc hợp số. Không cần phân tích thừa số hoặc kiểm tra nguyên tố để dùng phương án này.

### 5.2. Mã nguồn

~~~cpp
#include <cstdint>
#include <iostream>
#include <optional>
using namespace std;

using int64 = int64_t;

struct Bezout {
    int64 gcd;
    int64 x;
    int64 y;
};

int64 normalize(int64 value, int64 mod) {
    value %= mod;
    if (value < 0) {
        value += mod;
    }
    return value;
}

// Tien dieu kien cua mau: 0 <= a < m <= 10^9.
Bezout extendedGcd(int64 a, int64 m) {
    int64 r0 = a, r1 = m;
    int64 x0 = 1, x1 = 0;
    int64 y0 = 0, y1 = 1;

    while (r1 != 0) {
        int64 q = r0 / r1;

        int64 nextR = r0 - q * r1;
        int64 nextX = x0 - q * x1;
        int64 nextY = y0 - q * y1;

        r0 = r1;
        r1 = nextR;

        x0 = x1;
        x1 = nextX;

        y0 = y1;
        y1 = nextY;
    }

    return {r0, x0, y0};
}

// Tien dieu kien: 2 <= mod <= 10^9.
// a co the am trong mien int64_t.
optional<int64> inverseModulo(int64 a, int64 mod) {
    int64 a0 = normalize(a, mod);
    Bezout result = extendedGcd(a0, mod);

    if (result.gcd != 1) {
        return nullopt;
    }

    return normalize(result.x, mod);
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    if (!(cin >> q)) {
        return 0;
    }

    while (q-- > 0) {
        int64 a, mod;
        cin >> a >> mod;

        optional<int64> inverse = inverseModulo(a, mod);

        if (inverse.has_value()) {
            cout << *inverse << '\n';
        } else {
            cout << "NONE\n";
        }
    }
}
~~~

Input:

~~~text
8
3 7
17 43
6 15
5 12
-3 11
14 7
1 2
0 17
~~~

Output kỳ vọng:

~~~text
5
38
NONE
5
7
NONE
1
NONE
~~~

Các kết quả trên dùng để người học tự đối chiếu; bài học không báo cáo đã thực thi mã nguồn.

### 5.3. Vì sao optional rõ nghĩa?

Không nên trả 0 rồi để người gọi mặc định dùng nó như inverse. Với m >= 2, 0 không phải inverse hợp lệ, nhưng một giá trị số “báo lỗi” vẫn dễ bị đem nhân trong công thức tiếp theo.

optional buộc người gọi thể hiện nhánh tồn tại/không tồn tại. Một API khác có thể trả cặp (bool, value) hoặc một struct với gcd; điều cần là giữ hai tình huống riêng.

Không được gọi inverseModulo rồi dereference kết quả mà bỏ kiểm tra nếu đầu vào chưa bảo đảm gcd = 1.

### 5.4. Miền số của bản mẫu

Sau chuẩn hóa:

~~~text
0 <= a0 < m <= 10^9
~~~

Các số dư và thương nằm trong miền nhỏ đó. Hệ số Euclid chuẩn có độ lớn được chặn theo hai đầu vào; với miền mẫu, ngay cả các tích trung gian cỡ m² cùng phần cộng/trừ cũng nằm an toàn trong int64.

Một phép kiểm tra inverse bằng:

~~~cpp
(a0 * inverse) % mod
~~~

có tích nhỏ hơn 10^18, vẫn vừa int64 có dấu thông dụng.

Điều này **không** cho phép đổi mod tới gần 10^18 rồi giữ mọi phép nhân hiện tại. Phép nhân để kiểm tra và các phép hệ số cũng cần được xét lại. Phần sau sẽ nói cách mở rộng miền, nhưng cài đặt chính cố ý có giới hạn số học rõ.

### 5.5. Kiểm tra nội bộ bằng Bézout

Khi tự debug với miền nhỏ, kết quả extendedGcd cần thỏa:

~~~text
a0×x + mod×y = gcd
~~~

inverseModulo thành công cần thỏa:

~~~text
0 <= inverse < mod
a0×inverse % mod == 1
~~~

Một phép kiểm tra Bézout dùng số lớn cũng có thể tràn nếu kiểu không đủ; công cụ kiểm chứng phải có phép toán an toàn như lời giải. Không dùng một biểu thức đã tràn làm “chứng nhận” rằng chương trình sai hoặc đúng.


## 6. Fermat và Euler: dùng đúng giả thiết

### 6.1. Mô-đun nguyên tố

Nếu p là số nguyên tố và p không chia a, định lý Fermat nhỏ cho:

~~~text
a^(p-1) ≡ 1 (mod p)
~~~

Vì vậy:

~~~text
a^(-1) ≡ a^(p-2) (mod p)
~~~

Cần cả hai điều kiện:

~~~text
p nguyên tố
a mod p != 0
~~~

Với p = 2, số mũ bằng 0; lớp khả nghịch duy nhất là 1, nên công thức vẫn đúng.

Nếu đề bảo đảm mô-đun nguyên tố cố định, có thể dùng lũy thừa nhị phân. Nếu m được đọc tùy ý, không suy nguyên tố từ ví dụ mẫu hoặc từ việc m có dạng quen thuộc.

### 6.2. Phản ví dụ với mô-đun hợp số

Chọn a = 3, m = 8:

~~~text
3^6 mod 8 = 1
~~~

Nhưng nghịch đảo của 3 modulo 8 là 3:

~~~text
3×1 ≡ 3 (mod 8)
3×3 ≡ 1 (mod 8)
~~~

Công thức a^(m−2) sai dù inverse tồn tại. Hàm lũy thừa vẫn tính được một số dư, nhưng số dư ấy không nhất thiết thỏa phương trình nghịch đảo.

### 6.3. Euler khi biết phi

Với gcd(a, m) = 1, định lý Euler cho:

~~~text
a^phi(m) ≡ 1 (mod m)
a^(-1) ≡ a^(phi(m)-1) (mod m)
~~~

phi(m) đếm các lớp nguyên tố cùng nhau với m. Nếu chưa biết phi, thường phải phân tích thừa số để tính. Công việc ấy có thể khó hơn nhiều một lần Euclid mở rộng.

Ví dụ phi(8) = 4:

~~~text
3^(4-1) mod 8 = 3
~~~

Euler cho đúng inverse. Nhưng với mô-đun bất kỳ chưa có phân tích sẵn, Euclid mở rộng trực tiếp hơn.

### 6.4. Lũy thừa nhị phân C++17

Dùng cùng normalize ở chương trình mẫu:

~~~cpp
#include <cassert>

// Tien dieu kien: 2 <= mod <= 10^9, exponent >= 0.
int64_t modPow(
    int64_t base,
    int64_t exponent,
    int64_t mod
) {
    base = normalize(base, mod);
    int64_t answer = 1;

    while (exponent > 0) {
        if (exponent & 1) {
            answer = answer * base % mod;
        }
        base = base * base % mod;
        exponent >>= 1;
    }

    return answer;
}

// Nguoi goi phai bao dam prime thuc su nguyen to.
optional<int64_t> inversePrime(
    int64_t a,
    int64_t prime
) {
    assert(2 <= prime && prime <= 1000000000LL);
    int64_t a0 = normalize(a, prime);

    if (a0 == 0) {
        return nullopt;
    }
    return modPow(a0, prime - 2, prime);
}
~~~

Mỗi tích nhỏ hơn 10^18 theo miền mẫu, nên int64_t đủ. inversePrime không tự kiểm tra nguyên tố. Kiểm tra nguyên tố, nếu cần, là một bước riêng.

modPow cần O(log(exponent + 1)) thời gian; inversePrime cần O(log p), không tính bước xác nhận p nguyên tố. Euclid mở rộng cũng có chặn O(log m), nhưng dùng được cho cả mô-đun hợp số.

## 7. Phép chia modulo và phép chia số nguyên

Khi gcd(b, m) = 1:

~~~text
a / b mod m = a × inverse(b, m) mod m
~~~

Ví dụ:

~~~text
4 / 3 mod 7
= 4×5 mod 7
= 6
~~~

Không lấy 4/3 nguyên bằng 1 rồi lấy dư. Cũng không tính 4.0/3 rồi làm tròn. Đây là phép toán trong các lớp đồng dư, không phải xấp xỉ số thực.

### 7.1. Vì sao cần inverse để kết quả duy nhất?

Phép nhân với b biến lớp x thành bx. Nếu b có inverse, nhân ngược khôi phục duy nhất x.

Nếu b không khả nghịch, nhiều lớp có thể cùng ảnh:

~~~text
modulo 6:
4×2 ≡ 2
4×5 ≡ 2
~~~

Chỉ biết tích có số dư 2 không chọn duy nhất được x = 2 hay 5. Một số số dư khác còn không có ảnh, chẳng hạn 4x không thể có số dư lẻ modulo 6.

Đây là cơ sở của hai tình huống khi giải phương trình: không có nghiệm hoặc nhiều nghiệm.

### 7.2. Thương nguyên đã biết là một yêu cầu khác

Số nguyên 6/2 = 3 có thể được tính rồi giảm modulo 6. Nhưng hai tử cùng lớp dư không nhất thiết cho thương cùng lớp khi mẫu không khả nghịch:

~~~text
6 ≡ 12 (mod 6)

6/2 = 3 ≡ 3 (mod 6)
12/2 = 6 ≡ 0 (mod 6)
~~~

Vì vậy, chỉ từ số dư của tử và mẫu không suy được phép chia này.

Nếu một công thức gốc có thương nguyên chính xác, có thể cần tính trước khi giảm modulo hoặc giữ thêm thông tin. Không kết luận toàn bộ bài vô nghiệm chỉ vì một cách biến đổi trung gian đòi inverse không tồn tại.

### 7.3. Khử thừa số và mô-đun

Từ:

~~~text
a×x ≡ a×y (mod m)
~~~

nếu gcd(a, m) = 1 thì khử a và giữ mô-đun m được.

Nếu g = gcd(a, m) > 1, kết luận đúng nói chung là:

~~~text
x ≡ y (mod m/g)
~~~

Ví dụ:

~~~text
2×1 ≡ 2×4 (mod 6)
~~~

nhưng 1 không đồng dư 4 modulo 6. Chúng đồng dư modulo 3.

Khử một thừa số không khả nghịch mà giữ nguyên mô-đun làm mất các khả năng hợp lệ.

### 7.4. Hàm chia có thể thất bại

~~~cpp
// Dung chung inverseModulo va normalize cua chuong trinh mau.
// Tien dieu kien: 2 <= mod <= 10^9.
optional<int64_t> modularDivide(
    int64_t numerator,
    int64_t denominator,
    int64_t mod
) {
    auto inverse = inverseModulo(denominator, mod);

    if (!inverse.has_value()) {
        return nullopt;
    }

    int64_t a0 = normalize(numerator, mod);
    return a0 * *inverse % mod;
}
~~~

nullopt ở đây nghĩa là mẫu không có inverse. Nó không khẳng định phương trình denominator × x ≡ numerator vô nghiệm. Phương trình đó được giải riêng ở phần tiếp theo.

## 8. Phương trình a×x ≡ b modulo m

Đặt g = gcd(a, m). Phương trình có nghiệm khi và chỉ khi:

~~~text
g chia b
~~~

Nếu có nghiệm, có đúng g lớp nghiệm khác nhau modulo m. Điều kiện và số nghiệm được trình bày trong [CP-Algorithms — Linear Congruence Equation](https://cp-algorithms.com/algebra/linear_congruence_equation.html).

### 8.1. Suy trực tiếp từ Bézout

Đồng dư tương đương với việc có số nguyên y sao cho:

~~~text
a×x + m×y = b
~~~

Vế trái luôn chia hết cho g, nên g phải chia b.

Nếu Euclid mở rộng tìm:

~~~text
a×u + m×v = g
~~~

và g chia b, nhân hai vế với b/g sẽ cho một nghiệm. Vậy không cần inverse của a modulo m khi g > 1 để giải phương trình.

### 8.2. Giảm mô-đun và sinh toàn bộ nghiệm

Chia đúng cả a, b, m cho g:

~~~text
a' = a/g
b' = b/g
m' = m/g

a'×x ≡ b' (mod m')
~~~

Khi m' > 1, gcd(a', m') = 1. Lấy:

~~~text
x0 = b' × inverse(a', m') mod m'
~~~

Chuẩn hóa x0 trong 0..m'−1. Toàn bộ nghiệm modulo m là:

~~~text
x0, x0 + m', ..., x0 + (g-1)m'
~~~

Các số đều nằm trong 0..m−1 và khác nhau. Nếu x, z cùng nghiệm, a'(x−z) chia hết cho m'; vì a' khả nghịch, x−z chia hết m'. Do đó danh sách không bỏ sót lớp nào.

Với b = 1, điều kiện g chia 1 buộc g = 1. Nghịch đảo chính là trường hợp đặc biệt có một lớp nghiệm duy nhất.

### 8.3. Ví dụ

Giải:

~~~text
12x ≡ 20 (mod 28)
g = 4
4 chia 20

3x ≡ 5 (mod 7)
inverse(3 mod 7) = 5
x0 = 25 mod 7 = 4
~~~

Bốn nghiệm modulo 28:

~~~text
4, 11, 18, 25
~~~

Chúng cách nhau m/g = 7.

Với:

~~~text
6x ≡ 5 (mod 9)
g = 3
3 không chia 5
~~~

không có nghiệm. Cả hai ví dụ đều có a không khả nghịch, nhưng kết quả của hai phương trình khác nhau.

### 8.4. Hàm trả mô tả gọn của mọi nghiệm

Dùng cùng Bezout, normalize và extendedGcd ở phần cài đặt chính:

~~~cpp
struct CongruenceSolutions {
    int64_t first;
    int64_t step;
    int64_t count;
};

// Tien dieu kien: 2 <= mod <= 10^9.
// a,b la cac gia tri int64_t hop le.
optional<CongruenceSolutions> solveCongruence(
    int64_t a,
    int64_t b,
    int64_t mod
) {
    int64_t a0 = normalize(a, mod);
    int64_t b0 = normalize(b, mod);

    Bezout eg = extendedGcd(a0, mod);
    int64_t g = eg.gcd;

    if (b0 % g != 0) {
        return nullopt;
    }

    int64_t step = mod / g;

    if (step == 1) {
        return CongruenceSolutions{0, 1, g};
    }

    // (a0/g)*eg.x + step*eg.y = 1.
    int64_t first =
        normalize(eg.x * (b0 / g), step);

    return CongruenceSolutions{first, step, g};
}
~~~

Ý nghĩa kết quả:

~~~text
nghiệm thứ i = first + i×step
với 0 <= i < count
~~~

Không cần Euclid lần hai: chia đẳng thức a0×eg.x + mod×eg.y = g cho g đã chứng minh eg.x là inverse của a0/g modulo step.

Chuẩn hóa a, b không đổi phương trình. Vì g chia mod, điều kiện g chia b0 tương đương g chia b.

Trong miền mẫu, tích hệ số với b0/g nằm trong int64. Khi mở miền mod, cần kiểm tra lại chính biểu thức ấy.

Nếu count rất lớn, in mọi nghiệm tốn ít nhất O(count). Mô tả first, step, count giữ phần tính toán O(log m) khi đề chỉ cần số nghiệm hoặc một nghiệm.

### 8.5. Hệ số bằng 0 modulo m

Nếu a ≡ 0:

~~~text
0×x ≡ b (mod m)
~~~

- b ≡ 0: mọi m lớp đều là nghiệm.
- b không đồng dư 0: không có nghiệm.

Hàm trên có g = m, step = 1. Nếu b0 = 0, trả first = 0, count = m, đúng cho 0..m−1.

Nhánh này giải trực tiếp trường hợp mô-đun giảm về 1, không gọi inverse theo giao diện m >= 2 của bài.

## 9. Tính nghịch đảo cho nhiều phần tử

Với q cặp a,m độc lập, một lần Euclid mỗi truy vấn cần tổng O(q log m_max). Không cần bảng theo mọi giá trị mô-đun.

Nếu cùng mô-đun và cả mảng đều khả nghịch, có thể dùng một inverse của tích.

### 9.1. Tích khả nghịch

Nếu x, y khả nghịch:

~~~text
(xy)^(-1) ≡ x^(-1)y^(-1) (mod m)
~~~

Ngược lại, nếu tích nguyên tố cùng nhau với m thì từng thừa số cũng nguyên tố cùng nhau với m. Một ước nguyên tố của m chia một thừa số sẽ chia cả tích.

Vậy tích toàn mảng khả nghịch khi và chỉ khi mọi phần tử khả nghịch.

### 9.2. Một inverse và các tích tiền tố

Đặt:

~~~text
prefix[i] = tích a[0..i), modulo m
prefix[0] = 1
P = prefix[n]
~~~

Tính inverse(P), rồi đi ngược. Nếu current đang là inverse(prefix[i+1]):

~~~text
inverse(a[i]) = prefix[i] × current mod m
current mới = current × a[i] mod m
~~~

Toàn bộ cần O(n) phép nhân và một lần Euclid, bộ nhớ O(n). Đây là một phương án tốt khi n lớn và mọi phần tử là đơn vị modulo m.

~~~cpp
#include <vector>

// Tien dieu kien: 2 <= mod <= 10^9, a.size() vua int.
optional<vector<int64_t>> inverseAll(
    const vector<int64_t>& a,
    int64_t mod
) {
    int n = static_cast<int>(a.size());
    vector<int64_t> value(n);
    vector<int64_t> prefix(n + 1, 1);

    for (int i = 0; i < n; ++i) {
        value[i] = normalize(a[i], mod);
        prefix[i + 1] = prefix[i] * value[i] % mod;
    }

    auto inverseProduct = inverseModulo(prefix[n], mod);
    if (!inverseProduct.has_value()) {
        return nullopt;
    }

    vector<int64_t> answer(n);
    int64_t current = *inverseProduct;

    for (int i = n - 1; i >= 0; --i) {
        answer[i] = prefix[i] * current % mod;
        current = current * value[i] % mod;
    }

    return answer;
}
~~~

Mảng rỗng có tích 1 nên trả vector rỗng. Nếu tích không khả nghịch, ít nhất một phần tử không có inverse; hàm báo thất bại cho việc lấy **toàn bộ** mảng.

Điều đó không có nghĩa mọi phần tử đều không khả nghịch. Nếu đề yêu cầu NONE từng vị trí, có thể dùng Euclid từng phần tử hoặc một cách tách nhóm đã được chứng minh.

### 9.3. Bảng liên tiếp dưới mô-đun nguyên tố

Với p nguyên tố và 1 <= i < p:

~~~text
inv[1] = 1
inv[i] = p - (p/i)×inv[p%i] % p
~~~

Có thể lập bảng 1..N trong O(N) khi N < p, với phép nhân đủ rộng.

Không áp dụng nguyên truy hồi cho m hợp số. Ví dụ m = 12, i = 5:

~~~text
12 = 2×5 + 2
~~~

5 có inverse modulo 12 nhưng 2 không có. Truy hồi đòi inv[2] nên không hợp lệ trong trường hợp này.

Không cấp bảng tới p−1 khi p khoảng một tỷ chỉ để trả vài truy vấn. O(p) thời gian và bộ nhớ vẫn quá lớn.

## 10. Ứng dụng và giới hạn cần giữ

### 10.1. Tổ hợp bằng giai thừa

Với p nguyên tố và N < p:

~~~text
fact[i] = i! mod p
invFact[i] = inverse(fact[i])

C(n,k) = fact[n]×invFact[k]×invFact[n-k] mod p
~~~

N < p bảo đảm mọi thừa số giai thừa khác 0 modulo p.

Nếu n >= p, fact[n] có thể bằng 0. Không lấy inverse(0) rồi giữ công thức. Cần phương pháp khác theo giới hạn, chẳng hạn xử lý số mũ của p hoặc định lý phù hợp.

Với m hợp số, giai thừa có thể mất khả nghịch rất sớm. Không đổi mô-đun của template tổ hợp mà bỏ giả thiết.

### 10.2. Phân số và xác suất modulo

Một đề có thể biểu diễn A/B bằng A×inverse(B) modulo p. Phải có gcd(B,p)=1, hoặc có quy tắc khác được đề xác định rõ.

Không tính số thực rồi lấy modulo. Nếu B chia p, xem lại phân số nguyên gốc có thể rút gọn trước hay đề đã bảo đảm tránh tình huống ấy. Không tạo inverse giả cho 0.

### 10.3. Số mũ âm

Nếu a có inverse:

~~~text
a^(-k) ≡ inverse(a)^k (mod m), k > 0
~~~

Nếu không, cách định nghĩa này không tồn tại.

Một API nhận exponent âm nhỏ nhất của kiểu không được lấy -exponent một cách mù quáng: độ lớn dương có thể không biểu diễn được cùng kiểu. Bản modPow của bài chỉ nhận số mũ không âm.

### 10.4. Ma trận và các thuật toán cần trường

Nghịch đảo ma trận không được lấy bằng inverse từng ô. Trong khử Gauss modulo hợp số, một pivot khác 0 vẫn có thể không khả nghịch.

Khi một thuật toán dựa trên trường, giữ giả thiết mô-đun nguyên tố hoặc dùng phương pháp phù hợp với vành đang xét. Hàm inverse số nguyên không tự làm mọi bước chia trong thuật toán lớn trở nên hợp lệ.

## 11. Mở rộng miền số an toàn

Bản mẫu mod <= 10^9 có chặn đơn giản. Với mod gần 10^18, chỉ dùng int64 cho đầu vào là chưa đủ.

### 11.1. Nhân modulo

x,y < mod có thể cho tích cỡ mod². Với mod gần 10^18, tích cỡ 10^36, vượt int64.

Trên GCC/Clang hỗ trợ __int128, có thể dùng kiểu trung gian rộng **trước** khi nhân. Đây là phần mở rộng compiler, không phải bảo đảm chuẩn C++17; kiểm tra môi trường đề.

Nếu không có kiểu đủ rộng, có thể dùng nhân bằng cộng đôi với phép cộng modulo tránh tràn. Với 0 <= x,y < m:

~~~text
nếu x >= m-y:
    (x+y) mod m = x-(m-y)
ngược lại:
    (x+y) mod m = x+y
~~~

Cần triển khai đầy đủ và chứng minh miền kiểu. Phép cộng đã tràn rồi mới lấy % không đúng.

Nhân bằng cộng đôi tốn thêm O(log m) bước cho mỗi phép nhân; lũy thừa cũng phải tính lại chi phí theo cách nhân ấy.

### 11.2. Hệ số và chứng nhận Bézout

Khi mở rộng miền, xét các biểu thức thực sự:

~~~text
x0 - q×x1
y0 - q×y1
eg.x × (b/g)
a0 × inverse để kiểm tra
~~~

Cần chứng minh chặn cho biến thể code hoặc dùng kiểu trung gian rộng. Không mặc định mọi bản Euclid dùng int64 đều an toàn cho toàn miền int64.

Bộ kiểm tra cũng phải an toàn. Một tích tràn trong điều kiện a×inverse % m == 1 không phải chứng nhận đáng tin.

### 11.3. Thư viện vẫn có tiền điều kiện

Modint có thể giúp chuẩn hóa và tránh lỗi lặp, nhưng inv hoặc toán tử / vẫn yêu cầu mẫu khả nghịch. [AtCoder Library — Modint](https://atcoder.github.io/ac-library/production/document_en/modint.html).

Nếu mô-đun động thay đổi, các inverse và giá trị cũ phải được quản lý theo đúng hợp đồng thư viện. Không dùng lẫn kết quả thuộc hai mô-đun.

## 12. Chọn phương pháp theo bài toán

| Tình huống | Phương án | Điều kiện |
|---|---|---|
| a,m tùy ý trong giới hạn | Euclid mở rộng | gcd = 1 để trả inverse |
| p nguyên tố đã biết | Euclid hoặc a^(p−2) | a không đồng dư 0 |
| m hợp số, chưa có phân tích | Euclid mở rộng | Không cần tính phi |
| Cùng m, cả mảng khả nghịch | Tích tiền tố + một inverse | Mọi phần tử là đơn vị |
| Inverse 1..N dưới p | Truy hồi tuyến tính | p nguyên tố, N < p |
| a×x ≡ b, gcd có thể > 1 | Đồng dư tuyến tính | gcd chia b |
| Thương nguyên chính xác | Tính theo bài toán số nguyên gốc | Không thay bằng inverse giả |

Một bảng O(N) chỉ đáng khi N và miền truy vấn phù hợp. Với số truy vấn nhỏ và mô-đun lớn, Euclid từng lần thường là cách gọn.

Kiểm tra gcd riêng rồi gọi Euclid mở rộng vẫn đúng nhưng lặp công. Bản chính lấy gcd ngay trong Euclid, rồi chỉ chuẩn hóa hệ số khi g = 1.


## 13. Ví dụ tổng hợp dưới cùng mô-đun

Xét m = 12 để phân biệt bốn tình huống.

### 13.1. Hệ số có nghịch đảo

~~~text
5x ≡ 1 (mod 12)
gcd(5,12) = 1
5×5 = 25 ≡ 1
~~~

Inverse của 5 là 5. Vì vậy:

~~~text
5x ≡ 7 (mod 12)
x ≡ 5×7 ≡ 11 (mod 12)
~~~

Có một lớp nghiệm. Kiểm tra 5×11 = 55, số dư 7.

### 13.2. Không có inverse, phương trình vẫn có nghiệm

~~~text
8x ≡ 4 (mod 12)
g = 4
4 chia 4

2x ≡ 1 (mod 3)
x0 = 2
~~~

Bốn nghiệm modulo 12 là:

~~~text
2, 5, 8, 11
~~~

8 không có inverse modulo 12, nhưng 2 có inverse modulo 3 sau khi giảm. Việc đổi mô-đun là phần thiết yếu của phép biến đổi.

### 13.3. Không có nghiệm

~~~text
8x ≡ 5 (mod 12)
g = 4 không chia 5
~~~

Không cần thử mọi x. Điều kiện gcd đã bác bỏ khả năng tồn tại.

### 13.4. Tử bằng 0 không làm mẫu khả nghịch

~~~text
8x ≡ 0 (mod 12)
~~~

có bốn nghiệm 0, 3, 6, 9. Trả 0 cho “0/8” chỉ chọn một nghiệm của phương trình, không tạo ra phép chia bằng inverse duy nhất.

Nếu một đề định nghĩa thao tác là chọn nghiệm nhỏ nhất, đó là một giao diện khác và có thể giải được. Tên và hợp đồng phải thể hiện đúng ý nghĩa.

## 14. Các ca kiểm thử có chủ đích

Các giá trị sau là kết quả kỳ vọng để người học tự chạy đối chiếu. Bài học không báo cáo đã chạy mã, benchmark hoặc Content QA chuyên môn.

### 14.1. Inverse và chuẩn hóa

| a | m | gcd | Inverse chuẩn | Mục đích |
|---:|---:|---:|---:|---|
| 3 | 7 | 1 | 5 | Cơ bản |
| 17 | 43 | 1 | 38 | Hệ số Bézout âm |
| 5 | 12 | 1 | 5 | Mô-đun hợp số |
| 7 | 12 | 1 | 7 | Đơn vị khác dưới cùng m |
| 2 | 8 | 2 | NONE | Khác 0 nhưng không khả nghịch |
| 14 | 7 | 7 | NONE | a mod m bằng 0 |
| 0 | 17 | 17 | NONE | Lớp 0 |
| −3 | 11 | 1 | 7 | a âm |
| −1 | 17 | 1 | 16 | Đại diện sát biên |
| 1 | 2 | 1 | 1 | Mô-đun nhỏ nhất của bài |
| 25 | 12 | 1 | 1 | a vượt m |
| 999 999 999 | 1 000 000 000 | 1 | 999 999 999 | Mô-đun lớn trong miền mẫu |

Dòng cuối dùng a ≡ −1, nên bình phương có số dư 1 với mọi m >= 2. Có thể tạo họ ca lớn có đáp án công thức mà không cần biết m nguyên tố.

Thay a bằng a + km không đổi inverse nếu phép tạo input thử vẫn nằm trong miền kiểu.

### 14.2. Phương trình có không, một hoặc nhiều nghiệm

| Phương trình | g | Nghiệm trong 0..m−1 |
|---|---:|---|
| 5x ≡ 7 (mod 12) | 1 | 11 |
| 4x ≡ 2 (mod 6) | 2 | 2, 5 |
| 6x ≡ 5 (mod 9) | 3 | Không có |
| 9x ≡ 21 (mod 30) | 3 | 9, 19, 29 |
| 12x ≡ 20 (mod 28) | 4 | 4, 11, 18, 25 |
| 8x ≡ 0 (mod 12) | 4 | 0, 3, 6, 9 |
| 0x ≡ 0 (mod 7) | 7 | 0, 1, 2, 3, 4, 5, 6 |
| 0x ≡ 3 (mod 7) | 7 | Không có |

0x ≡ 0 kiểm tra nhánh step = 1. b = 0 với a không bằng 0 kiểm tra first = 0 là một nghiệm thật, không phải mã báo lỗi.

### 14.3. DIV khác SOLVE

~~~text
DIV 4 3 7:
    6

DIV 2 4 6:
    NONE vì inverse(4,6) không tồn tại

SOLVE 4 2 6:
    first = 2
    step = 3
    count = 2
~~~

Hai dòng cuối không mâu thuẫn. Một dòng hỏi phép nhân inverse; dòng kia hỏi tập các x có tích cho trước.

### 14.4. Phản ví dụ Fermat sai

~~~text
a = 3, m = 8:
inverse thật = 3
a^(m-2) mod m = 1
~~~

Ca này dùng a khả nghịch, nên nó phát hiện riêng lỗi thay phi(m) bằng m−1 khi m không nguyên tố.

Cũng thử p nguyên tố nhưng a là bội p, chẳng hạn 7 modulo 7, để phát hiện lỗi cho rằng nguyên tố thì mọi số nguyên đều có inverse.

### 14.5. Mảng inverse

~~~text
mod 11:
[3,5,7] -> [4,9,8]

mod 12:
[5,7,11] -> [5,7,11]
[5,6,7]  -> inverseAll thất bại
~~~

Ở mảng thứ hai dưới modulo 12, 5 và 7 vẫn có inverse nhưng 6 không. Nếu đề hỏi từng vị trí, không diễn giải thất bại của hàm toàn mảng thành “mọi vị trí đều NONE”.

Mảng rỗng phải trả một vector rỗng thành công. Thêm phần tử 1 không đổi inverse của các phần tử khác.

### 14.6. Biên và số bước

Tự thử:

- a = 0, 1, m−1, m, m+1.
- a âm và a lớn hơn m nhiều bội.
- m = 2 với a chẵn/lẻ.
- b = 0 hoặc a = 0 trong phương trình.
- gcd = 1 nhưng hệ số Bézout âm.
- Mô-đun rút gọn bằng 1.
- Các số Fibonacci liên tiếp trong miền mẫu để có nhiều bước Euclid.
- Nhiều truy vấn có m khác nhau để phát hiện dùng nhầm inverse cũ.

Một cặp lớn chạy nhanh không chứng minh mọi phép toán trung gian an toàn. Miền kiểu phải được xác nhận từ chặn và biểu thức.

## 15. Bộ đối chiếu độc lập cho mô-đun nhỏ

### 15.1. Vét cạn inverse

Với 2 <= m <= 50, lấy a nhỏ, kể cả âm, rồi thử:

~~~text
a0 = normalize(a,m)
candidates = []

với x từ 0 đến m-1:
    nếu a0×x % m == 1:
        thêm x
~~~

Đối chiếu:

~~~text
gcd(a0,m) = 1:
    có đúng một ứng viên
    hàm trả đúng ứng viên

gcd(a0,m) > 1:
    không ứng viên
    hàm trả nullopt
~~~

Vét cạn đủ một hệ đại diện. Không thử x tới một hằng số tùy ý rồi kết luận không tồn tại khi chưa hết miền hoặc chưa dùng định lý gcd.

### 15.2. Vét cạn đồng dư tuyến tính

Với m nhỏ, thử mọi x trong 0..m−1 thỏa:

~~~text
a0×x % m == b0
~~~

So với danh sách first + i×step:

1. Mọi nghiệm nằm trong 0..m−1.
2. Không có nghiệm trùng.
3. Mỗi nghiệm thỏa phương trình.
4. Tập nghiệm bằng toàn bộ tập vét cạn.

Chỉ kiểm tra x0 thỏa không phát hiện count hoặc step sai. Chỉ kiểm tra số nghiệm bằng g cũng chưa chứng minh nội dung danh sách đúng.

### 15.3. Kiểm tra Bézout

Với kết quả extendedGcd(a0,m):

~~~text
g = gcd(a0,m)
a0×x + m×y = g
~~~

Đẳng thức giúp khoanh lỗi cập nhật hệ số trước khi xét chuẩn hóa inverse.

Các biến nextR, nextX, nextY trong code được tính bằng giá trị cũ trước khi gán lại. Nếu rút gọn thành các phép gán tuần tự, bảo đảm không dùng một biến đã bị thay đổi cho biểu thức còn cần giá trị cũ.

Khi miền lớn, bản kiểm tra đẳng thức cũng cần kiểu đủ rộng. Một tích tràn trong oracle không tạo chứng cứ đúng.

### 15.4. Quan hệ biến đổi để kiểm thử

- a và a + km có cùng inverse dưới cùng m.
- b và b + km tạo cùng tập nghiệm với a, m cố định.
- Với inverse thành công, inverse(inverse(a)) đồng dư a.
- Nếu a,b khả nghịch, inverse(ab) đồng dư inverse(a)×inverse(b).
- Với phương trình có nghiệm, mọi nghiệm chênh nhau bội m/g.
- Thay m có thể đổi cả điều kiện tồn tại; không dùng lại inverse cũ.
- Hoán vị một mảng phải hoán vị danh sách inverse tương ứng.

Giữ các phép tạo test như a + km, ab trong miền số an toàn. Nếu chính phép biến đổi test bị tràn, input mới không còn kiểm tra quan hệ toán học đã nêu.

### 15.5. Kiểm tra inverse toàn mảng

Nếu inverseAll thành công, kiểm tra từng a[i]×inv[i] dư 1. Nếu thất bại, xác nhận ít nhất một gcd(a[i],m) > 1.

Với mọi phần tử khả nghịch, thứ tự nhân không làm đổi việc tồn tại inverse. Duyệt ngược của thuật toán chỉ phục vụ tái sử dụng tích tiền tố; kết quả theo nội dung từng phần tử phải độc lập với vị trí trong mảng.

## 16. Chẩn đoán khi bị Wrong Answer hoặc TLE

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Sai với mod hợp số | Có dùng a^(m−2) như Fermat không |
| Sai khi a là bội m | Có chỉ kiểm tra a != 0 trong số nguyên không |
| Sai với a âm | Chuẩn hóa remainder và hệ số Bézout |
| Trả số cho gcd > 1 | Có dùng x trước kiểm tra gcd không |
| In số âm | Có normalize trước output không |
| Inverse đúng nhưng chia sai | Có dùng chia nguyên hoặc đảo tử/mẫu không |
| Một nghiệm đúng nhưng thiếu | count = g và bước m/g |
| Danh sách nghiệm sai | Có chia đúng cả a,b,m và chuẩn hóa x0 không |
| Sai khi a,b đều dư 0 | Nhánh step = 1, mọi lớp nghiệm |
| Ca nhỏ đúng, số lớn sai | Kiểu tích và hệ số trung gian |
| TLE với mod lớn | Có vét cạn inverse hoặc phân tích thừa số không cần thiết không |
| MLE khi mod lớn | Có dựng bảng tới mod thay vì theo số truy vấn không |
| Inverse mảng sai | Prefix loại trừ phần tử hiện tại và current khi đi ngược |
| Sai khi dùng thư viện | Tiền điều kiện inverse và mod hiện tại |
| Chứng nhận tích sai ở số rất lớn | Chính phép kiểm tra có tràn không |

Không sửa bằng cách gán inverse 0 khi không tồn tại. Nếu bài gốc cần thương nguyên hoặc tập nghiệm, chuyển mô hình cho đúng yêu cầu.

### 16.1. Các phát biểu sai cần tránh

**“Mod nguyên tố thì inverse luôn tồn tại.”** Phải loại lớp 0.

**“a khác 0 thì có inverse.”** Với m hợp số, cần gcd = 1.

**“Không có inverse thì mọi phương trình đều vô nghiệm.”** 4x ≡ 2 modulo 6 có hai nghiệm.

**“Hệ số âm thì lấy abs.”** Phải chuẩn hóa theo m.

**“% sau phép nhân tránh được tràn.”** Tích có thể tràn trước %.

**“Modint làm phép chia luôn hợp lệ.”** Thư viện vẫn có tiền điều kiện.

### 16.2. Giữ nghĩa của kết quả thất bại

Nếu hàm trả nullopt:

- Bài INV: báo không có inverse.
- Bài DIV định nghĩa qua inverse: không thực hiện phép chia ấy.
- Bài SOLVE: dùng gcd chia b để quyết định tập nghiệm.
- Công thức tổ hợp/xác suất: xem giả thiết hoặc chọn phương pháp khác cho đại lượng gốc.

Không để thất bại thành một số dư 0 rồi lan qua DP hoặc công thức đếm. Output vẫn có thể nằm trong 0..m−1 nhưng sai toàn bộ ý nghĩa.

## 17. Bài tập thực hành

### 17.1. Đề bài

**Bài 1 — Tồn tại.** Với (3,7), (2,8), (14,7), (-3,11), (5,12), (0,17), tính gcd, quyết định inverse và cho đại diện chuẩn.

**Bài 2 — Bézout.** Tìm x,y sao cho 17x + 43y = 1 bằng thế ngược Euclid. Suy inverse và giải thích vì sao abs(x) không phải cách chuẩn hóa.

**Bài 3 — Fermat.** Tính inverse của 3 modulo 7 bằng lũy thừa. Chứng minh số mũ m−2 sai khi a = 3, m = 8.

**Bài 4 — Nhiều nghiệm.** Giải 12x ≡ 20 modulo 28. Trả first, step, count và mọi nghiệm trong 0..27.

**Bài 5 — Điều kiện b.** Giải 6x ≡ 5 modulo 9. Nếu thay 5 bằng 3, kết quả thay đổi thế nào?

**Bài 6 — Ba phép toán.** So 4/3 modulo 7, thương nguyên 6/2 rồi modulo 6 và phương trình 2x ≡ 0 modulo 6. Vì sao không gom chúng thành một thao tác chia nguyên?

**Bài 7 — Hệ số 0.** Tìm nghiệm của 0x ≡ 0 và 0x ≡ 3 modulo 7. Hàm trả step/count gì cho trường hợp có nghiệm?

**Bài 8 — Cả mảng.** Tính inverse của [3,5,7] modulo 11. Ghi prefix và current trong lượt đi ngược.

**Bài 9 — Giai thừa.** Với p = 5, fact[5] modulo 5 bằng bao nhiêu? Vì sao không dùng inverse factorial thông thường cho mọi n >= 5?

**Bài 10 — Kiểu số.** Với m <= 10^9, chứng minh tích hai số dư vừa int64. Nếu m tới 10^18, ngoài tích ấy còn phải xét biểu thức nào?

**Bài 11 — Oracle.** Với 2 <= m <= 30, −30 <= a <= 30, mô tả vét cạn đối chiếu inverse. Cần in dữ liệu gì khi phát hiện sai khác?

**Bài 12 — API thư viện.** Đọc [AtCoder Math — inv_mod](https://atcoder.github.io/ac-library/production/document_en/math.html). So miền m của API với bài học. Nếu input chưa bảo đảm gcd = 1, cần làm gì trước khi gọi?

### 17.2. Phần tự đối chiếu

**Bài 1.**

~~~text
(3,7):   gcd 1, inverse 5
(2,8):   gcd 2, NONE
(14,7):  gcd 7, NONE
(-3,11): gcd 1, inverse 7
(5,12):  gcd 1, inverse 5
(0,17):  gcd 17, NONE
~~~

**Bài 2.**

~~~text
1 = 2×43 - 5×17
x = -5, y = 2
inverse = 38
~~~

17×38 = 646 = 15×43 + 1. abs(x)=5 không phải inverse modulo 43.

**Bài 3.**

~~~text
3^5 mod 7 = 5
3^6 mod 8 = 1
~~~

3×1 không dư 1 modulo 8. Inverse thật dưới modulo 8 là 3.

**Bài 4.**

~~~text
g = 4
3x ≡ 5 (mod 7)
first = 4
step = 7
count = 4
nghiệm: 4,11,18,25
~~~

**Bài 5.**

gcd(6,9)=3 không chia 5 nên vô nghiệm. Với b = 3:

~~~text
2x ≡ 1 (mod 3)
x0 = 2
nghiệm modulo 9: 2,5,8
~~~

**Bài 6.**

~~~text
4/3 mod 7 = 4×5 mod 7 = 6

6/2 = 3 trong số nguyên
3 mod 6 = 3

2x ≡ 0 mod 6:
x ≡ 0 mod 3
nghiệm 0,3
~~~

2 không có inverse modulo 6. Thương nguyên có nghĩa từ dữ liệu gốc, còn phương trình có hai lớp nghiệm.

**Bài 7.**

Vế phải 0 có mọi nghiệm 0..6: first=0, step=1, count=7. Vế phải 3 không có nghiệm.

**Bài 8.**

~~~text
prefix = [1,3,4,6]
inverse(6 mod 11) = 2

i=2: inv(7)=4×2 mod 11=8, current=2×7 mod 11=3
i=1: inv(5)=3×3 mod 11=9, current=3×5 mod 11=4
i=0: inv(3)=1×4=4

kết quả [4,9,8]
~~~

**Bài 9.**

fact[5] = 0 modulo 5, không có inverse. Tổ hợp nguyên vẫn có nghĩa nhưng công thức inverse factorial trong miền n < p không được dùng nguyên xi ngoài miền ấy.

**Bài 10.**

~~~text
x×y <= (10^9-1)^2 < 10^18 < 2^63
~~~

Khi mở miền, xét q×x1, q×y1, eg.x×(b/g), phép kiểm tra Bézout, chuẩn hóa và độ lớn số mũ âm nếu API có. Mỗi phần cần kiểu trung gian hoặc chặn đủ.

**Bài 11.**

Thử x trong 0..m−1 lấy những tích dư 1. So số ứng viên và giá trị với hàm. Khi sai, in a, a0, m, gcd, hệ số x/y, kết quả hàm, tập vét cạn và tích kiểm tra bằng kiểu đủ rộng.

**Bài 12.**

API nêu m >= 1 và gcd(x,m)=1; bài học chọn m >= 2 để tách trường hợp suy biến. Nếu chưa có bảo đảm gcd, kiểm tra trước hoặc dùng hàm trả trạng thái như inverseModulo. Không giả định thư viện sẽ tự tạo inverse cho dữ liệu vi phạm tiền điều kiện.

## 18. Tài liệu đọc thêm

- [CP-Algorithms — Modular Multiplicative Inverse](https://cp-algorithms.com/algebra/module-inverse.html): điều kiện và các cách tìm inverse.
- [CP-Algorithms — Extended Euclidean Algorithm](https://cp-algorithms.com/algebra/extended-euclid-algorithm.html): hệ số Bézout và các dạng cài đặt.
- [CP-Algorithms — Linear Congruence Equation](https://cp-algorithms.com/algebra/linear_congruence_equation.html): điều kiện, số nghiệm và bước nghiệm.
- [AtCoder Math — inv_mod](https://atcoder.github.io/ac-library/production/document_en/math.html): hợp đồng inverse tổng quát.
- [AtCoder Library — Modint](https://atcoder.github.io/ac-library/production/document_en/modint.html): tiền điều kiện các phép toán modulo.
- [cppreference — Arithmetic operators](https://en.cppreference.com/cpp/language/operator_arithmetic): chia, remainder và tràn số nguyên.

Trước phép chia modulo, xác nhận mẫu nguyên tố cùng nhau với mô-đun. Euclid mở rộng cho inverse trên mô-đun bất kỳ khi điều kiện đúng; Fermat là lựa chọn khi giả thiết nguyên tố đã có. Nếu gcd lớn hơn 1, xét phương trình đồng dư hoặc đại lượng nguyên gốc, thay vì tạo một inverse không tồn tại.
