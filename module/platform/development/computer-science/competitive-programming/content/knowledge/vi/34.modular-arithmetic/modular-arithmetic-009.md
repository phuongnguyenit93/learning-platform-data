# Xử lý số lớn khi vượt khả năng kiểu dữ liệu chuẩn

Trong lập trình thi đấu, một giá trị có thể vượt kiểu dữ liệu vì input đã có hàng trăm chữ số, vì một tích trung gian quá lớn hoặc vì số cách trong DP tăng rất nhanh. Đổi int thành long long chỉ mở rộng một khoảng hữu hạn; đổi sang số thực có thể mất tính chính xác.

Cách xử lý cần dựa trên thông tin đề yêu cầu. Có bài cần in toàn bộ số nguyên, có bài chỉ cần số dư, có bài chỉ cần biết có vượt một ngưỡng. Bài học hướng dẫn phát hiện tràn trước khi nó xảy ra, chọn biểu diễn, dùng Boost.Multiprecision trong C++17 và xử lý một số thao tác bằng chuỗi khi không cần dựng toàn bộ số lớn.

## 1. Xác định phải giữ thông tin gì

| Yêu cầu | Hướng xử lý |
|---|---|
| Số nguyên chính xác nhiều chữ số | Số nguyên nhiều độ chính xác hoặc tự cài số lớn |
| So hai số không âm rất dài | Chuẩn hóa chuỗi, so độ dài rồi nội dung |
| Chỉ A mod m | Đọc từng chữ số, giữ phần dư |
| Tích modulo của hai số vừa kiểu máy | Trung gian rộng hoặc nhân modulo an toàn |
| Chỉ biết số cách có đạt K không | Bão hòa ở K nếu phép toán phù hợp |
| Chỉ cần xấp xỉ độ lớn | Có thể dùng log/số thực với kiểm soát sai số |
| Đáp án vừa kiểu nhưng trung gian lớn | Kiểu trung gian rộng hoặc đổi công thức |

Không dùng modulo thay số nguyên chính xác khi cần thứ tự, min/max hoặc toàn bộ giá trị. Một số lớn hơn có thể cho số dư nhỏ hơn.

Cũng không cần dựng một số một triệu chữ số chỉ để lấy dư modulo 97. Mỗi cách giữ một loại thông tin; chọn loại đủ cho các bước sau.

### 1.1. Ba nguồn gây vượt miền

**Input quá lớn.** Token 100 chữ số không thể đọc vào int64_t rồi mới chuyển sang số lớn. Thông tin có thể đã mất hoặc phép đọc đã thất bại.

**Trung gian quá lớn.** a,b,m đều vừa int64, nhưng a×b không vừa trước phép %m.

**Kết quả tăng theo thuật toán.** n! hoặc số cách DP có hàng nghìn chữ số dù dữ kiện nhỏ.

20! còn vừa số nguyên có dấu 64 bit thông dụng, nhưng:

~~~text
21! = 51 090 942 171 709 440 000
~~~

đã vượt. Chọn kiểu theo giá trị toán học và mọi biểu thức trung gian, không chỉ kiểu input.

## 2. Biết miền kiểu trước khi tính

~~~cpp
#include <cstdint>
#include <iostream>
#include <limits>

std::cout << std::numeric_limits<int64_t>::min() << '\n';
std::cout << std::numeric_limits<int64_t>::max() << '\n';
std::cout << std::numeric_limits<uint64_t>::max() << '\n';
~~~

Với các kiểu đúng 64 bit:

~~~text
int64_t:
-9 223 372 036 854 775 808 .. 9 223 372 036 854 775 807

uint64_t:
0 .. 18 446 744 073 709 551 615
~~~

uint64_t vẫn hữu hạn. Các kiểu đúng độ rộng chỉ được cung cấp khi môi trường có kiểu tương ứng; code trong bài nhắm môi trường thi đấu có chúng.

### 2.1. Tràn signed khác vòng unsigned

Trong C++17, số nguyên có dấu vượt miền gây hành vi không xác định. Không dựa vào việc máy thử tình cờ quay vòng.

Số nguyên không dấu thực hiện số học modulo 2^w. Đây là hành vi được định nghĩa, nhưng chỉ đúng nếu bài cần modulo ấy.

Nếu đề yêu cầu modulo 1 000 000 007, để tích uint64 tự quay vòng modulo 2^64 rồi lấy dư theo đề nói chung là sai. [cppreference — Arithmetic operators](https://en.cppreference.com/cpp/language/operator_arithmetic).

### 2.2. Ép kiểu trước phép toán

~~~cpp
int a = 1000000000;
int b = 1000000000;

// Sai: a*b tinh o int truoc.
// int64_t product = a * b;

int64_t product = int64_t(a) * b;
~~~

Nếu a,b đã là int64 và tích còn lớn hơn:

~~~cpp
// Tren compiler ho tro:
__int128 product = static_cast<__int128>(a) * b;
~~~

Không viết static_cast<__int128>(a*b), vì a*b đã được tính ở kiểu cũ.

Tương tự với số lớn:

~~~cpp
// big = cpp_int(a * b); // co the tran truoc
big = cpp_int(a) * b;
~~~

Literal quá lớn cũng không được cứu chỉ vì biến bên trái là số lớn. Đọc từ chuỗi hoặc xây biểu thức có toán hạng số lớn ngay từ đầu.

### 2.3. __int128 vẫn hữu hạn

GCC cung cấp __int128 trên các đích phù hợp như một phần mở rộng, không phải bảo đảm của chuẩn C++17. [GCC — 128-bit integers](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fint128.html).

Nó hữu ích cho tích trung gian nhưng input 1 000 chữ số vẫn vượt xa 128 bit. Iostream cũng không có overload chuẩn cho kiểu mở rộng này; nếu cần in, phải có hàm chuyển phù hợp.

## 3. Kiểm tra tràn trước khi thực hiện

### 3.1. Cộng int64 có dấu

~~~cpp
#include <cstdint>
#include <limits>
#include <optional>

std::optional<int64_t> checkedAdd(int64_t a, int64_t b) {
    int64_t low = std::numeric_limits<int64_t>::min();
    int64_t high = std::numeric_limits<int64_t>::max();

    if (b > 0 && a > high - b) {
        return std::nullopt;
    }
    if (b < 0 && a < low - b) {
        return std::nullopt;
    }
    return a + b;
}
~~~

high−b khi b>0 và low−b khi b<0 đều nằm trong miền. Không tính tổng có dấu trước rồi mới dùng điều kiện phát hiện: lỗi có thể đã xảy ra.

### 3.2. Nhân không âm trong một chặn

Với a,b không âm:

~~~text
a×b <= limit
<=> a = 0 hoặc b <= limit/a
~~~

~~~cpp
std::optional<uint64_t> multiplyWithin(
    uint64_t a,
    uint64_t b,
    uint64_t limit
) {
    if (a != 0 && b > limit / a) {
        return std::nullopt;
    }
    return a * b;
}
~~~

Sau kiểm tra, tích không vượt limit nên vừa uint64_t. Không chuyển số âm sang unsigned rồi dùng nguyên lập luận của miền không âm.

### 3.3. Đổi công thức so sánh

Khi p,n dương:

~~~text
p*p <= n
<=> p <= n/p
~~~

Cách thứ hai tránh tạo bình phương có thể tràn. Phải giữ p>0.

Kiểm tra chặn trước từng phép nhân phù hợp cho tích các số không âm. Nếu biểu thức có dấu âm và triệt tiêu, cắt từng phần theo chặn không tự bảo toàn kết quả cuối.

### 3.4. Số âm nhỏ nhất

Miền signed có một giá trị âm mà đối của nó không vừa cùng kiểu. Không gọi abs hoặc viết -a mù quáng khi a có thể là giá trị nhỏ nhất.

Có thể chuyển sang cpp_int rồi đổi dấu, dùng cách lấy độ lớn unsigned đã được chứng minh, hoặc giữ miền input hẹp theo đề.

Lỗi lấy trị tuyệt đối có thể xuất hiện trước Euclid, chia hoặc chuẩn hóa.

## 4. Số thực không thay số nguyên chính xác

Trên môi trường double theo IEEE 754 binary64, mọi số nguyên tới 2^53 có thể biểu diễn chính xác, nhưng không phải mọi số nguyên lớn hơn đều có thể:

~~~text
2^53 = 9 007 199 254 740 992
2^53+1 = 9 007 199 254 740 993
~~~

Hai giá trị gần nhau có thể bị làm tròn về cùng số thực. In thêm chữ số không khôi phục thông tin đã mất.

Log có thể ước lượng số chữ số:

~~~text
digits(A) = floor(log10 A)+1, A>0
~~~

Nhưng giá trị gần lũy thừa 10 nhạy với sai số. Nếu cần bằng nhau, chia hết, thứ tự sát nhau hoặc chữ số cuối chính xác, dùng biểu diễn nguyên.

Số thực phù hợp khi đề cho sai số xấp xỉ. Không chuyển số nguyên chính xác qua double rồi kỳ vọng lấy lại mọi chữ số.

## 5. Biểu diễn thập phân bằng chuỗi

### 5.1. Chuẩn hóa số 0 đầu

Với số không âm:

~~~text
"0", "000", "0000" cùng là 0
~~~

Giữ đúng một ký tự "0" cho giá trị 0.

~~~cpp
#include <string>
using namespace std;

// s khong rong, chi gom chu so.
string normalizeUnsignedDecimal(const string& s) {
    size_t first = s.find_first_not_of('0');
    if (first == string::npos) {
        return "0";
    }
    return s.substr(first);
}
~~~

Nếu có dấu, lưu dấu riêng và đặt 0 luôn không âm để không có hai dạng 0 và −0. Không bỏ số 0 cuối: 1200 khác 12.

### 5.2. So hai số không âm

Sau chuẩn hóa, số nhiều chữ số hơn lớn hơn. Cùng số chữ số thì so từ điển.

~~~text
999 < 1000 theo số
~~~

nhưng so từ điển trần có thể cho chiều ngược. Với hai số âm, đảo thứ tự so độ lớn.

### 5.3. Cộng theo từng chữ số

~~~cpp
#include <algorithm>
#include <string>
using namespace std;

// Dau vao da chuan hoa, khong am.
string addDecimal(const string& a, const string& b) {
    string reversed;
    reversed.reserve(max(a.size(), b.size()) + 1);

    size_t i = a.size();
    size_t j = b.size();
    int carry = 0;

    while (i > 0 || j > 0 || carry != 0) {
        int total = carry;
        if (i > 0) {
            total += a[--i] - '0';
        }
        if (j > 0) {
            total += b[--j] - '0';
        }

        reversed.push_back(char('0' + total % 10));
        carry = total / 10;
    }

    reverse(reversed.begin(), reversed.end());
    return reversed;
}
~~~

Các chữ số đã ghi từ phải qua trái là phần thấp đúng của tổng; carry là phần nhớ cho cột kế. Mỗi total tối đa 19 nên phép cục bộ nhỏ, còn kết quả dài tùy input.

Thời gian và bộ nhớ kết quả O(max(dA,dB)). Ví dụ:

~~~text
99999999999999999999 + 1
= 100000000000000000000
~~~

### 5.4. Trừ và dấu

Với A>=B>=0, đi từ phải qua trái:

~~~text
value = digitA - borrow - digitB
nếu value < 0:
    value += 10
    borrow = 1
ngược lại:
    borrow = 0
~~~

Bỏ số 0 đầu sau khi hoàn tất.

Nếu A<B, tính độ lớn B−A rồi gắn dấu âm. Nếu bằng nhau, trả 0. Một lớp số lớn có dấu phải thống nhất sign/magnitude cho cả so, cộng, trừ, chia và in, không chỉ thêm '-' lúc output.

## 6. Lưu theo khối

Dùng cơ số B:

~~~text
A = limb[0] + limb[1]×B + limb[2]×B^2 + ...
~~~

limb thấp nằm trước. Với B=10^9, mỗi khối chứa tối đa 9 chữ số thập phân.

~~~text
12345678901234567890
-> [234567890, 345678901, 12]
~~~

In khối cao nhất bình thường, các khối thấp đủ 9 chữ số. Cách lưu khối và phép toán cơ bản được mô tả trong [CP-Algorithms — Arbitrary-Precision Arithmetic](https://cp-algorithms.com/algebra/big-integer.html).

### 6.1. Bất biến biểu diễn

Một quy ước đơn giản:

~~~text
vector co it nhat mot limb
zero = [0]
0 <= moi limb < B
khong co limb 0 thua o dau cao, tru zero
~~~

Nếu một cài đặt dùng vector rỗng làm 0, mọi hàm phải theo quy ước ấy. Không truy cập back khi vùng rỗng.

### 6.2. Nhân đặt tính và trung gian

Hai số u,v khối cần O(uv) cặp khối theo cách đặt tính. Một cập nhật thường có:

~~~text
current = result[i+j] + a[i]×b[j] + carry
~~~

Với B=10^9 và tách carry sau từng cập nhật, biểu thức có thể dùng trung gian 64 bit theo cách cài đặt chuẩn.

Không cộng mọi tích vào cùng ô rồi mới lấy carry. Nhiều tích gần 10^18 có thể làm tổng tràn dù từng tích riêng vừa.

Chọn cơ số theo chặn toàn biểu thức, không chỉ một limb.

### 6.3. Chi phí theo số khối

| Phép cơ bản | Chi phí đặt tính |
|---|---|
| So | O(D) xấu nhất |
| Cộng/trừ | O(D) |
| Nhân với số một khối | O(D) |
| Chia cho số nhỏ | O(D) |
| Nhân u,v khối | O(uv) |
| Chia lớn tổng quát | Phụ thuộc thuật toán |

Thư viện có thể dùng nhân/chia nhanh hơn ở miền lớn. Không coi một phép số lớn là O(1) vì cú pháp giống int.

Tự cài phù hợp khi chỉ cần vài phép đơn giản hoặc môi trường không có thư viện. Với đủ dấu, chia lớn, gcd và chuyển đổi, thư viện giúp giảm lượng code phải tự duy trì.


## 7. Dùng Boost.Multiprecision cho số nguyên chính xác

Boost.Multiprecision cung cấp cpp_int trong header:

~~~cpp
#include <boost/multiprecision/cpp_int.hpp>
using boost::multiprecision::cpp_int;
~~~

cpp_int là kiểu số nguyên nhiều độ chính xác, phần lưu có thể tăng theo số bit cần. Nó khác các kiểu fixed precision như uint128_t hoặc int256_t: các kiểu đó vẫn có chặn bit cố định theo cấu hình.

Tài liệu [Boost — cpp_int](https://www.boost.org/doc/libs/latest/libs/multiprecision/doc/html/boost_multiprecision/tut/ints/cpp_int.html) phân biệt số nguyên độ chính xác tùy ý và cố định.

“Tùy ý” không có nghĩa vô hạn thời gian/bộ nhớ. Nếu kết quả có hàng tỷ chữ số, việc lưu hoặc in vẫn có thể không khả thi. Cần kiểm tra Boost có sẵn trong môi trường nộp bài; đây là thư viện, không phải một kiểu được định nghĩa sẵn bởi chuẩn C++17.

### 7.1. Không để biểu thức cũ tràn trước

~~~cpp
int64_t a = 9000000000000000000LL;
int64_t b = 3;

cpp_int product = cpp_int(a) * b;
~~~

cpp_int xuất hiện trước phép nhân nên tích được tính trong miền số lớn.

Nếu viết cpp_int product = a*b, toán hạng a,b vẫn là int64 và có thể tràn trước khi gán. Dùng kiểu bên trái rộng hơn không tự đổi kiểu của toàn bộ biểu thức bên phải.

Với một hằng số nhiều chữ số, đọc từ token hoặc xây dần bằng cpp_int. Không đưa một literal số nguyên vượt kiểu compiler vào giữa rồi kỳ vọng chuyển đổi sau.

### 7.2. Thận trọng khi đọc số 0 đầu

Một số cách dựng số nguyên Boost từ chuỗi tự nhận tiền tố cơ số như 0x hoặc 0. Tài liệu [Boost — Conversions](https://www.boost.org/doc/libs/latest/libs/multiprecision/doc/html/boost_multiprecision/tut/conversions.html) mô tả hành vi nhận cơ số này.

Nếu đề nói mọi token là số thập phân, có cả "000123", cần bảo đảm đúng hợp đồng thập phân. Bản mẫu dưới tự đọc từng chữ số theo:

~~~text
value mới = value cũ × 10 + digit
~~~

Nó không suy cơ số từ số 0 đầu, không chấp nhận 0x, dấu chấm hoặc ký pháp 1e100.

### 7.3. Dùng biến giá trị rõ ràng

Một số kiểu số lớn dùng expression templates để trì hoãn biểu thức. Khi cần giữ một kết quả độc lập, viết rõ:

~~~cpp
cpp_int result = a + b;
~~~

thay vì dựa vào auto ở mọi biểu thức rồi sửa các toán hạng trước khi dùng kết quả. Các cấu trúc trung gian và vòng đời có thể khác một int thông thường.

Các hàm ví dụ giữ cpp_int cho biến số học và pair<cpp_int,cpp_int> cho thương/dư, để nghĩa lưu kết quả rõ ràng.

## 8. Chương trình C++17 hoàn chỉnh cho các phép chính xác

### 8.1. Đề mẫu

Đa tập thao tác không được dùng ở đây; mỗi dòng là một phép toán độc lập trên hai số.

Input:

~~~text
q
operation A B
...
~~~

operation thuộc:

~~~text
ADD       A+B
SUB       A-B
MUL       A×B
CMP       in -1,0,1 theo A<B, A=B, A>B
DIVMOD    in thuong q va du r
GCD       in gcd khong am
~~~

Mỗi A,B là một token thập phân:

- Có thể có một dấu + hoặc - ở đầu.
- Sau dấu phải có ít nhất một chữ số.
- Cho phép số 0 đầu.
- Không có ký tự khác.
- Mỗi token có tối đa 2 000 chữ số, không tính dấu.
- q <= 50; tổng chữ số các token <= 20 000.

Nếu token sai, in INVALID. Nếu DIVMOD có B = 0, in DIVZERO.

Quy ước DIVMOD:

~~~text
A = B×q + r
q làm tròn về 0
|r| < |B|
r = 0 hoặc cùng dấu với A
~~~

Ví dụ:

~~~text
-17 = 5×(-3) + (-2)
17 = (-5)×(-3) + 2
~~~

Đây là chia nguyên có dấu, không phải phép chia modulo bằng inverse.

### 8.2. Mã nguồn

~~~cpp
#include <boost/multiprecision/cpp_int.hpp>
#include <iostream>
#include <optional>
#include <string>
#include <utility>
using namespace std;
using boost::multiprecision::cpp_int;

constexpr size_t MAX_DIGITS = 2000;

optional<cpp_int> parseDecimal(const string& token) {
    if (token.empty()) {
        return nullopt;
    }

    size_t start = 0;
    bool negative = false;

    if (token[0] == '+' || token[0] == '-') {
        negative = (token[0] == '-');
        start = 1;
    }

    if (start == token.size() ||
        token.size() - start > MAX_DIGITS) {
        return nullopt;
    }

    // Xac nhan toan bo token truoc khi tao gia tri.
    for (size_t i = start; i < token.size(); ++i) {
        if (token[i] < '0' || token[i] > '9') {
            return nullopt;
        }
    }

    cpp_int value = 0;

    for (size_t i = start; i < token.size(); ++i) {
        value *= 10;
        value += token[i] - '0';
    }

    if (negative && value != 0) {
        value = -value;
    }

    return value;
}

cpp_int absoluteBig(cpp_int value) {
    if (value < 0) {
        value = -value;
    }
    return value;
}

cpp_int gcdBig(cpp_int a, cpp_int b) {
    a = absoluteBig(a);
    b = absoluteBig(b);

    while (b != 0) {
        cpp_int remainder = a % b;
        a = b;
        b = remainder;
    }
    return a;
}

// Nguoi goi phai kiem tra b != 0.
pair<cpp_int, cpp_int> divideTowardZero(
    const cpp_int& a,
    const cpp_int& b
) {
    cpp_int magnitudeA = absoluteBig(a);
    cpp_int magnitudeB = absoluteBig(b);
    cpp_int quotient = magnitudeA / magnitudeB;

    if ((a < 0) != (b < 0)) {
        quotient = -quotient;
    }

    cpp_int remainder = a - b * quotient;
    return {quotient, remainder};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    if (!(cin >> q)) {
        return 0;
    }

    for (int i = 0; i < q; ++i) {
        string operation, tokenA, tokenB;
        cin >> operation >> tokenA >> tokenB;

        auto parsedA = parseDecimal(tokenA);
        auto parsedB = parseDecimal(tokenB);

        if (!parsedA.has_value() || !parsedB.has_value()) {
            cout << "INVALID\n";
            continue;
        }

        cpp_int a = *parsedA;
        cpp_int b = *parsedB;

        if (operation == "ADD") {
            cpp_int answer = a + b;
            cout << answer << '\n';
        } else if (operation == "SUB") {
            cpp_int answer = a - b;
            cout << answer << '\n';
        } else if (operation == "MUL") {
            cpp_int answer = a * b;
            cout << answer << '\n';
        } else if (operation == "CMP") {
            cout << (a < b ? -1 : (a > b ? 1 : 0)) << '\n';
        } else if (operation == "DIVMOD") {
            if (b == 0) {
                cout << "DIVZERO\n";
            } else {
                auto result = divideTowardZero(a, b);
                cout << result.first << ' '
                     << result.second << '\n';
            }
        } else if (operation == "GCD") {
            cpp_int answer = gcdBig(a, b);
            cout << answer << '\n';
        } else {
            cout << "INVALID\n";
        }
    }
}
~~~

### 8.3. Ví dụ

Input:

~~~text
8
ADD 9223372036854775807 1
SUB +00010 00010
MUL 123456789 987654321
DIVMOD -17 5
DIVMOD 17 -5
GCD -84 30
CMP 9007199254740992 9007199254740993
DIVMOD 7 -0
~~~

Output kỳ vọng:

~~~text
9223372036854775808
0
121932631112635269
-3 -2
-3 2
6
-1
DIVZERO
~~~

Chương trình đọc "+00010" là 10 thập phân và chuẩn hóa -0 thành 0. Hai số trong CMP không bị làm tròn qua double.

Các kết quả trên là dữ liệu tự đối chiếu, không phải báo cáo đã chạy chương trình.

### 8.4. Những lựa chọn của cài đặt

**Đọc chuỗi trước.** Không đưa input vượt miền qua long long hoặc stoll rồi mới đổi.

**Parse thập phân tường minh.** Không có tự nhận octal/hex. INVALID là quy ước giao diện mẫu; một đề bảo đảm input chuẩn có thể không cần nhánh này.

**Chia bằng độ lớn rồi gắn dấu.** Hàm tự xác định thương làm tròn về 0, sau đó dùng A−Bq để tạo dư. Không phụ thuộc việc người đọc đoán quy tắc dư âm.

**Kiểm tra chia 0 trước.** Số lớn không làm phép chia 0 có nghĩa. Không dùng một ngoại lệ số học như kết quả bình thường của bài toán.

**GCD dùng số không âm.** Quy ước gcd(0,0)=0 trong chương trình mẫu. Nếu đề không hỏi trường hợp ấy, nó vẫn nên được xác định khi dùng hàm như một API.

**Output thập phân.** Chương trình không đổi cờ stream sang hex/oct. Một số chế độ in số âm ở cơ số khác có quy tắc riêng của thư viện; không cần dùng chúng cho đề này.

### 8.5. Chuyển ngược về kiểu máy

Nếu chỉ một bước sau cần int64, kiểm tra miền trước:

~~~cpp
#include <cstdint>
#include <limits>

optional<int64_t> toInt64Checked(const cpp_int& value) {
    cpp_int low = numeric_limits<int64_t>::min();
    cpp_int high = numeric_limits<int64_t>::max();

    if (value < low || value > high) {
        return nullopt;
    }
    return value.convert_to<int64_t>();
}
~~~

convert_to không thay thế một phép chứng minh mọi giá trị đều vừa miền đích. Đọc đúng hợp đồng chuyển đổi của thư viện; không dùng phép thu hẹp như một cách tự phát hiện quá lớn.

Nếu chỉ cần phần dư có chặn nhỏ, lấy phần dư trong miền số lớn trước rồi mới chuyển kết quả đã biết nằm trong miền máy.

## 9. Chỉ cần số dư: đọc chuỗi không dựng số lớn

Với số không âm A có d chữ số và m dương nhỏ:

~~~text
remainder ban đầu = 0
remainder mới = (remainder×10 + digit) mod m
~~~

Đây là cách xử lý một dãy chữ số như phép nối tiền tố.

### 9.1. C++17 khi m <= 10^9

~~~cpp
#include <cassert>
#include <cstdint>
#include <string>
using namespace std;

// digits khong rong, chi gom 0..9; 1 <= mod <= 10^9.
uint64_t decimalMod(
    const string& digits,
    uint64_t mod
) {
    assert(1 <= mod && mod <= 1000000000ULL);

    uint64_t remainder = 0;

    for (char ch : digits) {
        assert('0' <= ch && ch <= '9');
        remainder =
            (remainder * 10 + uint64_t(ch - '0')) % mod;
    }

    return remainder;
}
~~~

Vì remainder < m <= 10^9:

~~~text
remainder×10 + digit < 10^10
~~~

nên trung gian vừa uint64. Tổng thời gian O(d), bộ nhớ tính toán O(1) ngoài chuỗi.

Nếu đọc từng ký tự từ luồng theo một giao thức đã định, có thể không cần giữ toàn bộ token. Tuy nhiên vẫn phải xử lý dấu và ranh giới input đúng, không bỏ chữ số hoặc dừng ở một ký tự hợp lệ khác của giao thức.

### 9.2. Chứng minh bằng bất biến

Sau khi đọc k chữ số:

~~~text
remainder = giá trị tiền tố k chữ số mod m
~~~

Thêm chữ số c nhân giá trị cũ với 10 rồi cộng c. Vì phép cộng/nhân bảo toàn đồng dư, chỉ cần phần dư của tiền tố, không cần tiền tố đầy đủ.

Đây là lý do có thể xử lý một input hàng triệu chữ số trong thời gian theo số ký tự mà vùng số học chỉ có kích thước kiểu máy.

### 9.3. Input âm

Nếu A có dấu âm, lấy phần dư r của độ lớn rồi chuẩn hóa:

~~~text
A mod m chuẩn:
    0 nếu r = 0
    m-r nếu r > 0
~~~

Dấu không phải một chữ số để đưa vào vòng ch−'0'. Kiểm tra token có ít nhất một chữ số sau dấu.

Số 0 đầu không đổi phần dư, nên không bắt buộc tạo bản sao chuỗi chuẩn hóa chỉ để tính modulo.

### 9.4. Chia cho một số nhỏ, lấy cả thương

Có thể xử lý từ trái qua phải:

~~~text
current = remainder×10 + digit
quotientDigit = current / divisor
remainder = current % divisor
~~~

Với remainder < divisor, quotientDigit thuộc 0..9. Ghi các chữ số thương, bỏ 0 đầu, giữ "0" nếu toàn bộ bằng 0.

Nếu divisor <= 10^9, current < 10^10 nên kiểu 64 bit đủ. Đó là chia dài trên số thập phân, thời gian O(d), không cần BigInt đầy đủ khi chỉ chia cho một số nhỏ.

Với divisor gần 2^64, current có thể tràn; cần cách tính trung gian khác. Không mở giới hạn divisor mà giữ nguyên lý do an toàn.

## 10. Tích modulo không dựng tích toán học

Giả sử a,b,m đều vừa uint64 và m > 0. Chỉ cần a×b mod m nhưng tích có thể vượt 64 bit.

### 10.1. Trung gian 128 bit nếu compiler hỗ trợ

~~~cpp
// Phan mo rong GCC/Clang, khong phai C++17 thuan.
uint64_t multiplyMod128(
    uint64_t a,
    uint64_t b,
    uint64_t mod
) {
    return static_cast<uint64_t>(
        (static_cast<unsigned __int128>(a) * b) % mod
    );
}
~~~

Tích hai số uint64 vừa 128 bit không dấu. mod phải khác 0. Hàm không xử lý input một nghìn chữ số; nó chỉ giải quyết trung gian của hai toán hạng hữu hạn.

### 10.2. Cộng modulo tránh tràn

Với 0 <= a,b < m:

~~~text
nếu a >= m-b:
    (a+b) mod m = a-(m-b)
ngược lại:
    (a+b) mod m = a+b
~~~

Nhánh thứ hai chỉ xảy ra khi a+b<m, nên tổng không vượt miền. Nhánh đầu dùng các phép trừ hợp lệ.

~~~cpp
#include <cassert>
#include <cstdint>

uint64_t addMod(
    uint64_t a,
    uint64_t b,
    uint64_t mod
) {
    assert(mod > 0 && a < mod && b < mod);

    if (a >= mod - b) {
        return a - (mod - b);
    }
    return a + b;
}
~~~

Hàm hoạt động cả khi m gần giới hạn uint64. Không thay nó bằng (a+b)%m nếu tổng có thể vượt kiểu.

### 10.3. Nhân bằng cộng đôi

~~~cpp
uint64_t multiplyMod(
    uint64_t a,
    uint64_t b,
    uint64_t mod
) {
    assert(mod > 0);

    a %= mod;
    b %= mod;
    uint64_t answer = 0;

    while (b > 0) {
        if (b & 1ULL) {
            answer = addMod(answer, a, mod);
        }

        b >>= 1;
        if (b > 0) {
            a = addMod(a, a, mod);
        }
    }

    return answer;
}
~~~

Bất biến có thể viết theo đồng dư:

~~~text
answer + a×b ≡ tích mục tiêu ban đầu (mod m)
~~~

Ở mỗi lượt, bit thấp b được cộng vào answer nếu bằng 1; phần b còn lại chia 2 và a được nhân đôi modulo m. Khi b=0, answer là phần dư cần tìm.

Mọi giá trị lưu đều trong 0..m−1. Không thực hiện a×b đầy đủ. Thời gian O(log(b+1)) sau khi giảm b, bộ nhớ O(1).

Lũy thừa nhị phân dùng phép nhân này sẽ có thêm chi phí nhân O(log m), thay vì coi mỗi nhân modulo là O(1) trên kiểu máy.

### 10.4. Phần dư thập phân với mô-đun rộng

Dùng hai hàm trên:

~~~text
r mới = addMod(multiplyMod(r,10,m), digit % m, m)
~~~

Số 10 nhỏ, nên phép nhân cộng đôi ở đây chỉ cần số vòng hằng nhỏ sau giảm. Cách này tránh r×10 vượt uint64 khi m rất lớn.

Nếu m=1, mọi phần dư là 0; các đối số addMod đều phải được giảm đúng. Không gọi addMod với b=digit chưa giảm khi m nhỏ.

## 11. Số mũ rất dài dưới dạng chuỗi

Muốn a^E mod m, E không âm có hàng nghìn chữ số. Không cần ép E vào uint64 hoặc dựng a^E đầy đủ.

Nếu tiền tố số mũ hiện tại là e, thêm chữ số d tạo:

~~~text
e mới = 10e + d
a^(10e+d) = (a^e)^10 × a^d
~~~

Giữ value = a^e mod m. Mỗi chữ số:

~~~text
value = value^10 × a^d mod m
~~~

Có thể tính trước a^0..a^9 modulo m. Với m <= 10^9, dùng phép nhân int64 đủ rộng như chặn đã nêu; với m rộng dùng multiplyMod.

Cách này đúng cả khi gcd(a,m)>1, vì chỉ dùng quy tắc lũy thừa không âm. Không rút E modulo phi(m) nếu chưa có giả thiết cần thiết.

Ví dụ a=2, m=8, E=4:

~~~text
2^4 mod 8 = 0
~~~

Nếu giảm E modulo phi(8)=4 thành 0 rồi tính 2^0, sẽ cho 1 và sai. Công thức đọc chữ số không gặp vấn đề ấy.

Với E=0, thuật toán thường quy ước a^0=1, kể cả a=0 trong một API lũy thừa lập trình; đề có thể quy định riêng. Kết quả lấy modulo m, nên dưới m=1 là 0.

Tổng công theo số chữ số của E nhân chi phí một số phép nhân modulo hằng mỗi bước. Không có bước nào cần lưu giá trị số mũ nguyên đầy đủ.


## 12. Chỉ cần đạt một ngưỡng: số học bão hòa

Trong một số bài đếm, chỉ cần biết số cách có ít nhất K hay không. Có thể lưu:

~~~text
stored = min(exactValue, K)
~~~

Giá trị K mang nghĩa “ít nhất K”, không phải bằng đúng K.

### 12.1. Cộng và nhân bão hòa

~~~cpp
#include <cassert>
#include <cstdint>

uint64_t saturatedAdd(
    uint64_t a,
    uint64_t b,
    uint64_t cap
) {
    assert(a <= cap && b <= cap);
    if (a >= cap - b) {
        return cap;
    }
    return a + b;
}

uint64_t saturatedMultiply(
    uint64_t a,
    uint64_t b,
    uint64_t cap
) {
    assert(a <= cap && b <= cap);
    if (a == 0 || b == 0) {
        return 0;
    }
    if (a > cap / b) {
        return cap;
    }
    return a * b;
}
~~~

Nếu chỉ dùng cộng và nhân trên số không âm, hai hàm giữ đúng so sánh với K. Chúng tránh thực hiện phép toán đã vượt chặn.

Không được bão hòa một giá trị rồi dùng nó cho phép trừ, chia hoặc so sánh chính xác. Ví dụ:

~~~text
x = K+100, y = K+99
x-y = 1
~~~

Sau khi chặn cả hai về K, hiệu thành 0. Bão hòa chỉ an toàn khi mọi bước sau không cần phần đã bỏ.

### 12.2. Bão hòa cho chọn phần tử thứ k

Nếu mọi truy vấn có k <= K, số lượng một nhánh có thể lưu tới K. Giá trị K đủ để quyết định k có nằm trong nhánh. Nếu k có thể lớn hơn K, phải tăng chặn hoặc dùng số chính xác.

Đây là cách giảm bộ nhớ có chứng minh, không phải gán một hằng số lớn tùy ý cho lỗi tràn.

## 13. Biểu diễn đặc biệt

### 13.1. Tích bằng số mũ thừa số nguyên tố

Nếu chỉ cần nhân/chia các tích đã phân tích, có thể giữ:

~~~text
A = 2^e2 × 3^e3 × 5^e5 × ...
~~~

Nhân cộng số mũ; chia hợp lệ trừ số mũ. Cách này phù hợp cho tỉ số giai thừa hoặc tích có phân tích sẵn.

Nó không hỗ trợ cộng hai số bằng cách cộng số mũ. Nếu cần in A, vẫn phải dựng giá trị hoặc chuyển đổi. Phân tích một số nguyên lớn tùy ý cũng không miễn phí.

### 13.2. Nhiều số dư và CRT

Giữ A modulo nhiều mô-đun đôi một nguyên tố cùng nhau có thể đủ nếu đã biết A nằm trong một miền hữu hạn nhỏ hơn tích các mô-đun. Không có chặn như vậy, nhiều số nguyên khác nhau có cùng bộ số dư.

Bước ghép CRT, tích mô-đun và điều kiện chọn đại diện cũng có thể cần số lớn. Fingerprint hữu hạn không tự trở thành giá trị nguyên chính xác.

### 13.3. Phân số

Nếu input có số thập phân hữu hạn, có thể lưu số nguyên đã nhân một lũy thừa 10. Phép nhân làm thang đo tăng; phép chia có thể không còn hữu hạn ở cùng số chữ số.

Nếu cần phân số chính xác, lưu tử/mẫu và rút gọn bằng gcd, giữ mẫu dương. Cộng hai phân số có thể tạo tích mẫu lớn, nên vẫn cần kiểm tra miền.

Không dùng cpp_int như số thực; phép chia số nguyên cho thương nguyên.

## 14. Chi phí theo số chữ số

Một DP có một triệu phép cộng không còn là O(1) mỗi ô khi mỗi số dài 10 000 chữ số. Theo cộng đặt tính, chặn thô là:

~~~text
O(số phép cộng × số chữ số)
~~~

Nếu số chữ số thay đổi, dùng kích thước lớn nhất làm chặn trên hoặc cộng chi phí theo từng ô. Đổi int64 sang cpp_int trong toàn bảng không giữ nguyên ngân sách thời gian/bộ nhớ cũ.

Lũy thừa có O(log N) phép nhân số lớn, nhưng kích thước toán hạng tăng qua các lần bình phương. Nếu kết quả có một tỷ chữ số, việc in nó đã quá lớn dù số phép nhân là vài chục.

Đọc một token thập phân d chữ số bằng phép value=value×10+digit cũng có chi phí theo kích thước số đang tăng. Với input chỉ cần dư, vòng decimalMod O(d) thường phù hợp hơn dựng cpp_int.

## 15. Bộ nhớ và vòng đời số lớn

sizeof(cpp_int) chỉ là kích thước đối tượng, không phải toàn bộ vùng động. Cần tính:

~~~text
số đối tượng đang sống
số bit/chữ số của mỗi đối tượng
vùng tạm của phép nhân/chia
bản sao input
buffer output
capacity của container
~~~

Một bảng DP số lớn có thể chiếm nhiều hơn nhiều lần số ô × sizeof(cpp_int). Nếu chỉ cần phần dư, lưu kiểu máy theo mô-đun cố định. Nếu chỉ cần ngưỡng, bão hòa khi phép toán cho phép.

Truyền số lớn bằng const reference khi chỉ đọc có thể tránh bản sao. Giữ hai lớp DP thay vì toàn bộ lịch sử nếu không cần khôi phục.

## 16. Cách chọn lời giải

Theo thứ tự:

1. Tìm chặn input, đáp án và trung gian.
2. Xác định cần giá trị chính xác, số dư, so sánh hay ngưỡng.
3. Nếu chỉ trung gian vượt, dùng kiểu rộng hoặc đổi công thức.
4. Nếu giá trị thật sự vượt, chọn cpp_int, chuỗi hoặc số học theo khối.
5. Ước lượng số chữ số/bit lớn nhất.
6. Nhân số phép toán với chi phí theo độ dài giá trị.
7. Tính số đối tượng và bộ nhớ tạm cùng sống.
8. Kiểm tra Boost hoặc kiểu mở rộng có sẵn trong môi trường.

Ví dụ:

~~~text
S dài một triệu chữ số, chỉ cần S mod 97:
    đọc phần dư từng chữ số

A,B dài một nghìn chữ số, cần A+B và A×B:
    số lớn chính xác

a,b < 10^18, cần a×b mod m:
    __int128 nếu có hoặc nhân modulo an toàn

DP chỉ hỏi có đạt K:
    bão hòa ở K nếu không có phép trừ/chia cần phần đã bỏ
~~~

Không chọn thư viện chỉ để bỏ qua phân tích. cpp_int làm phép toán đúng về giá trị nhưng không làm kết quả khổng lồ trở nên rẻ để lưu hoặc in.

## 17. Các ca kiểm thử kỳ vọng

Các giá trị sau dùng để tự đối chiếu, không phải báo cáo đã chạy mã.

### 17.1. Parse và chuẩn hóa

~~~text
0       -> 0
0000    -> 0
-0000   -> 0
+00010  -> 10
-0012   -> -12
+       -> INVALID
-       -> INVALID
12a     -> INVALID
1e100   -> INVALID
0x10    -> INVALID
~~~

Parser thập phân tường minh không suy cơ số từ số 0 đầu và không nhận ký pháp số thực.

### 17.2. Số vượt kiểu

~~~text
9223372036854775807 + 1
= 9223372036854775808

99999999999999999999 + 1
= 100000000000000000000

123456789 × 987654321
= 121932631112635269
~~~

Dãy toàn số 9 kiểm tra carry đi qua toàn bộ độ dài.

### 17.3. Chia và GCD

~~~text
17 / 5  -> q=3, r=2
-17 / 5 -> q=-3, r=-2
17 / -5 -> q=-3, r=2
-17 / -5 -> q=3, r=-2
GCD(-84,30) = 6
DIVZERO khi chia cho 0
~~~

Trong mọi phép chia hợp lệ, kiểm tra A=Bq+r và |r|<|B|. Quy ước remainder phải nhất quán với code và đề.

### 17.4. Phần dư chuỗi

~~~text
10^20 mod 97 = 73
(10^d - 1) mod 9 = 0
10^d mod 10 = 0 với d>=1
~~~

Các họ này kiểm tra vòng decimalMod trên input rất dài mà không cần lưu đáp án khổng lồ.

### 17.5. Nhân modulo sát biên và bão hòa

~~~text
(m-1)×(m-1) mod m = 1
~~~

Thử m lớn để phát hiện tích hoặc tổng bị quay vòng ngoài ý muốn.

Với cap=100:

~~~text
satAdd(60,39)=99
satAdd(60,40)=100
satMul(9,11)=99
satMul(10,10)=100
satMul(20,10)=100
~~~

Ca x=K+100, y=K+99 cho thấy chặn không an toàn cho phép trừ.

### 17.6. Số mũ chuỗi

Với a=2, m=8, E=4:

~~~text
2^4 mod 8 = 0
~~~

Không giảm E theo phi nếu chưa có điều kiện phù hợp. Với m=1, mọi phần dư đều 0 theo quy ước lấy dư.

## 18. Bộ đối chiếu và bất biến

### 18.1. Đối chiếu số lớn

Sinh các số nhỏ sao cho kết quả vừa int64, so cộng/trừ/nhân/chia với kiểu máy. Với ca lớn, dùng cpp_int làm oracle cho một cài đặt chuỗi khác hoặc kiểm tra các quan hệ số học.

Nếu chính lời giải dùng cpp_int, kiểm tra parser, dấu, quy ước chia và các bất biến độc lập thay vì gọi cùng phép toán hai lần.

### 18.2. Bất biến số học

~~~text
(A+B)-B = A
A+B = B+A
A×B = B×A
A×(B+C) = A×B + A×C

B != 0:
A = Bq + r
|r| < |B|
~~~

Với biểu diễn khối:

~~~text
mọi limb trong 0..B-1
zero có đúng dạng quy ước
không có limb 0 thừa ở đầu cao
~~~

Một số đúng ở vài ví dụ chưa chứng minh biểu diễn đã chuẩn.

### 18.3. Bất biến phần dư

~~~text
(A+B) mod m
= ((A mod m)+(B mod m)) mod m

(A×B) mod m
= ((A mod m)×(B mod m)) mod m
~~~

Vế phải cũng phải dùng phép nhân an toàn. Công thức đúng không cứu một phép thực thi đã tràn.

Với multiplyMod, thử hết a,b,m nhỏ. Với ca lớn và compiler có 128 bit, có thể đối chiếu trung gian rộng; nếu cần portable, dùng cpp_int làm chuẩn.

### 18.4. Bão hòa

Trên số nhỏ biết chính xác, so mọi phép saturatedAdd/Multiply với min(cap, phép toán thật). Sau đó đối chiếu toàn DP bão hòa với bản exact trên ca nhỏ.

Bão hòa từng phép không chứng minh DP đúng nếu một bước sau dùng trừ, chia hoặc so thứ tự của các giá trị đã mất phần cao.

## 19. Lỗi thường gặp và cách khoanh vùng

| Biểu hiện | Nguyên nhân |
|---|---|
| Signed overflow hoặc số âm bất ngờ | Phép toán vượt kiểu có dấu |
| Sai chỉ với tích lớn | Tích tính ở kiểu hẹp trước ép kiểu |
| uint64 vẫn sai modulo đề | Đã quay vòng modulo 2^64 |
| Hai số lớn bị xem bằng | Đã chuyển qua double |
| Sai số 0 đầu | Parser/cơ số không đúng |
| Xuất -0 | Quy ước dấu chưa chuẩn |
| Carry/borrow sai ở dãy dài | Vòng xử lý cột hoặc carry cuối |
| Limb in thiếu số 0 giữa | Chưa pad khối thấp |
| Chia âm sai | Quy ước quotient/remainder không nhất quán |
| GCD âm | Chưa dùng độ lớn |
| BigInt đúng nhưng TLE | Bỏ qua chi phí theo số chữ số |
| DP BigInt MLE | Quên bộ nhớ động mỗi ô/bản sao |
| Phần dư chuỗi sai m lớn | r×10 hoặc cộng chữ số tràn |
| Lũy thừa sai khi m hợp số | Rút số mũ bằng phi/Fermat thiếu điều kiện |
| Chuyển cpp_int sang int64 sai | Không kiểm tra miền trước thu hẹp |

Nếu code số lớn vẫn sai, kiểm tra biểu thức trước khi chuyển, parser và bước thu hẹp. Một toán hạng cpp_int không bảo vệ các phép int độc lập bên trong biểu thức.

## 20. Bài tập thực hành

### 20.1. Đề bài

**Bài 1 — Chọn biểu diễn.** Chọn số lớn chính xác, chuỗi, phần dư hay bão hòa:
1. So hai số không âm 100 000 chữ số.
2. Cộng chính xác hai số 1 000 chữ số.
3. Tính A mod 97 khi A dài một triệu chữ số.
4. DP chỉ hỏi số cách có đạt K.
5. a,b < 10^18, cần a×b mod m.

**Bài 2 — Trung gian.** int a=b=10^9. Vì sao int64_t x=a*b có thể sai? Viết lại đúng. Nếu tích còn vượt int64, dùng gì?

**Bài 3 — Cộng chuỗi.** Tính 99999999999999999999 + 1 theo từng chữ số. Carry cuối được xử lý thế nào?

**Bài 4 — Chia có dấu.** Với A=-17, B=5, tìm q,r theo chia về 0. Kiểm tra đẳng thức và dấu dư.

**Bài 5 — Parser.** Phân loại +00010, -000, 0x10, 1e100 và dấu + riêng trong giao diện mẫu. Vì sao không đọc qua long long?

**Bài 6 — Phần dư.** Suy công thức remainder mới khi thêm chữ số và đối chiếu 10^20 mod 97 = 73.

**Bài 7 — Nhân modulo.** Chứng minh addMod tránh tràn. Dùng bất biến để giải thích multiplyMod.

**Bài 8 — Mũ dạng chuỗi.** Giải thích value mới=value^10×a^digit và phản ví dụ giảm mũ theo phi thiếu điều kiện.

**Bài 9 — Bão hòa.** Tính satAdd/satMul với cap=100. Đưa ví dụ phép trừ khiến bão hòa sai.

**Bài 10 — Limb.** Mã hóa 12345678901234567890 theo cơ số 10^9 và nêu quy tắc in.

**Bài 11 — Độ phức tạp.** Một DP có một triệu phép cộng, mỗi số tối đa 10 000 chữ số. Vì sao không còn là một triệu phép int64? Nếu chỉ cần modulo, trạng thái đổi thế nào?

**Bài 12 — Đối chiếu.** Thiết kế oracle cho addDecimal và multiplyMod, với miền nhỏ và ca lớn dùng kiểu rộng/cpp_int.

### 20.2. Phần tự đối chiếu

**Bài 1.**

1. So chuỗi.
2. Số lớn chính xác.
3. Đọc phần dư.
4. Bão hòa nếu không có phép toán cần phần bị bỏ.
5. Trung gian 128 bit hoặc nhân modulo an toàn.

**Bài 2.**

a*b tính ở int trước khi gán. Dùng int64_t(a)*b; nếu tích còn vượt, nâng kiểu trước phép nhân hoặc đổi cách tính.

**Bài 3.**

~~~text
100000000000000000000
~~~

Carry 1 sau cột cao nhất phải được ghi.

**Bài 4.**

~~~text
q=-3, r=-2
-17=5×(-3)-2
~~~

Phần dư chuẩn modulo 5 là 3 nếu đề yêu cầu trong 0..4.

**Bài 5.**

+00010 là 10, -000 là 0; 0x10, 1e100 và dấu + riêng là INVALID. Đọc qua long long không giữ được input ngoài miền.

**Bài 6.**

~~~text
r mới=(10r+digit) mod m
10^20 mod 97 = 73
~~~

**Bài 7.**

Nếu a>=m-b, dùng a-(m-b); nếu không, a+b<m. Nhân cộng đôi xử lý bit thấp của b, rồi nhân đôi a theo addMod.

**Bài 8.**

Thêm d biến e thành 10e+d, nên a^(10e+d)=(a^e)^10×a^d. Công thức không cần gcd(a,m)=1. Với 2^4 mod 8, đáp án 0; giảm mũ theo phi thành 0 cho 1 và sai.

**Bài 9.**

satAdd(60,60)=100, satMul(20,10)=100. Với x=K+100,y=K+99, hiệu thật 1 nhưng hiệu sau chặn là 0.

**Bài 10.**

~~~text
[234567890,345678901,12]
~~~

In 12, rồi hai khối thấp đủ 9 chữ số. Tách carry sau từng cập nhật nhân.

**Bài 11.**

Mỗi cộng có thể quét 10 000 chữ số. Nếu chỉ cần modulo 10^9+7, lưu phần dư và dùng trung gian đủ cho phép nhân/cộng. Không đổi như vậy nếu cần số chính xác.

**Bài 12.**

Cộng: sinh số nhỏ có tổng vừa int64 và so chuỗi. Nhân modulo: thử hết ca nhỏ; ca lớn dùng unsigned __int128 hoặc cpp_int làm oracle. Tránh tràn ngay khi tạo input/kiểm tra.

## 21. Tài liệu đọc thêm

- [CP-Algorithms — Arbitrary-Precision Arithmetic](https://cp-algorithms.com/algebra/big-integer.html): biểu diễn khối và phép toán đặt tính.
- [Boost — cpp_int](https://www.boost.org/doc/libs/latest/libs/multiprecision/doc/html/boost_multiprecision/tut/ints/cpp_int.html): số nguyên độ chính xác tùy ý.
- [Boost — Conversions](https://www.boost.org/doc/libs/latest/libs/multiprecision/doc/html/boost_multiprecision/tut/conversions.html): đọc chuỗi, cơ số và chuyển kiểu.
- [GCC — 128-bit integers](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fint128.html): kiểu mở rộng 128 bit.
- [cppreference — Arithmetic operators](https://en.cppreference.com/cpp/language/operator_arithmetic): tràn, số không dấu và phép chia.

Trước khi chọn kiểu, xác định cần giá trị chính xác, phần dư hay chỉ một ngưỡng. Nếu cần số lớn, tính chi phí theo số chữ số và bộ nhớ động. Nếu chỉ cần phần dư, xử lý trực tiếp trên chuỗi; nếu chỉ cần đạt ngưỡng, bão hòa khi phép toán sau bảo toàn thông tin. Trong mọi cách, bảo vệ phép toán trung gian trước khi nó xảy ra.
