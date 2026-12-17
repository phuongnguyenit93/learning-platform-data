# Kiểm soát tràn khi nhân và tính lũy thừa modulo

## 1. Dấu modulo không bảo vệ phép nhân đứng trước nó

Một biểu thức thường gặp:

~~~cpp
answer = a * b % mod;
~~~

Về toán học, đây là phần dư của tích ab. Trong chương trình, các thao tác được thực hiện theo kiểu dữ liệu:

1. Tính a * b.
2. Lấy phần dư cho mod.
3. Gán kết quả.

Nếu bước 1 không biểu diễn được bằng kiểu đang dùng, bước 2 không tự khôi phục tích toán học đã mất.

Ví dụ, a và b cùng có giá trị \(10^{12}\), modulus là \(10^{18}+3\). Kết quả sau modulo vừa 64 bit, nhưng tích trước modulo cỡ \(10^{24}\), vượt kiểu 64 bit.

Tình huống tương tự xuất hiện trong lũy thừa nhanh:

~~~cpp
base = base * base % mod;
~~~

Thuật toán chỉ cần vài chục vòng cho số mũ 64 bit, nhưng mỗi phép bình phương vẫn phải được cài an toàn. Giảm số vòng không giải quyết tràn số trong một vòng.

Bài này tập trung vào:

- Xác định kiểu thực hiện phép toán trước khi gán.
- Phân biệt tràn có dấu với quấn số không dấu.
- Chứng minh khi nào long long đủ.
- Dùng kiểu trung gian rộng hơn khi môi trường hỗ trợ.
- Cài nhân modulo bằng cộng và nhân đôi mà không tràn.
- Ghép phép nhân an toàn vào lũy thừa nhanh.
- Kiểm chứng ở sát giới hạn kiểu, thay vì chỉ thử số nhỏ.

## 2. Bắt đầu bằng miền số cụ thể

Trong toán học:

\[
\operatorname{mulMod}(a,b,m)=ab\bmod m.
\]

Cần m > 0. Kết quả chuẩn thỏa:

\[
0\le r<m.
\]

Một lời giải phải nêu rõ:

- a,b có thể âm không?
- Modulus nằm trong int, signed 64 bit hay unsigned 64 bit?
- Số mũ không âm được lưu bằng kiểu nào?
- Trình biên dịch có hỗ trợ kiểu 128 bit không?
- Số truy vấn có đủ lớn để chi phí nhân cộng đôi trở thành nút thắt không?

Không có một biểu thức `a * b % m` an toàn cho mọi miền đầu vào.

### 2.1. Các miền thường gặp

| Miền modulus | Hướng xử lý có thể phù hợp |
|---|---|
| Khoảng \(10^9\) | Nhân bằng kiểu có dấu 64 bit sau chuẩn hóa |
| Khoảng \(10^{12}\) hoặc \(10^{18}\) | Kiểu trung gian 128 bit hoặc nhân modulo không tràn |
| Toàn miền unsigned 64 bit dương | unsigned 128 bit, hoặc cộng đôi với cộng modulo an toàn |
| Số có hàng trăm chữ số | Kiểu số lớn và phân tích chi phí theo số chữ số |

Bảng nêu hướng chọn, chưa thay cho kiểm tra phép toán thật. Ví dụ, một tổng gồm nhiều tích có thể tràn dù từng tích riêng lẻ còn vừa kiểu.

### 2.2. Kết quả vừa không có nghĩa số trung gian vừa

Nếu \(m\le10^{18}\), kết quả modulo nhỏ hơn \(10^{18}\). Nhưng hai thừa số đã chuẩn hóa vẫn có thể gần \(10^{18}\), nên tích gần \(10^{36}\).

Cận của đáp án và cận của biểu thức trung gian là hai việc cần tính riêng.

Tương tự:

\[
(a+b+c)\bmod m
\]

có thể cần giảm từng bước hoặc dùng cộng modulo an toàn. Chỉ kiểm tích rồi bỏ qua phép cộng tiếp theo vẫn có thể sai.

## 3. Kiểu của biểu thức được quyết định trước phép gán

### 3.1. Hai int vẫn nhân bằng int

~~~cpp
int a = 1'000'000'000;
int b = 1'000'000'000;

long long product = a * b;
~~~

Hai toán hạng có kiểu int. Phép nhân được thực hiện theo kiểu đó trước khi chuyển kết quả sang long long.

Sửa bằng cách nâng ít nhất một toán hạng trước:

~~~cpp
long long product = 1LL * a * b;
~~~

hoặc:

~~~cpp
long long product =
    static_cast<long long>(a) * b;
~~~

Tích \(10^{18}\) vừa signed 64 bit, nên phiên bản đã nâng kiểu này phù hợp với hai thừa số cụ thể.

### 3.2. Ép kết quả sau phép nhân là quá muộn

Cách sau vẫn không sửa được phép nhân int:

~~~cpp
long long product =
    static_cast<long long>(a * b);
~~~

Cặp ngoặc chứa a * b được tính trước. Phải đặt phép ép ở toán hạng, không chỉ ở kết quả.

Nguyên tắc tương tự khi chuyển từ 64 lên 128 bit:

~~~cpp
Wide product = static_cast<Wide>(a) * b;
~~~

chứ không phải ép một tích 64 bit đã được tính.

### 3.3. Chữ số hằng và phép dịch cũng có kiểu

Biểu thức:

~~~cpp
1 << 60
~~~

bắt đầu từ literal 1 có kiểu int. Nó không tự trở thành 64 bit vì biến nhận ở bên trái là 64 bit.

Nếu cần một bit unsigned 64 bit:

~~~cpp
std::uint64_t mask = std::uint64_t{1} << 60;
~~~

Số bit dịch phải nhỏ hơn độ rộng kiểu. Không dịch 64 bit trên một toán hạng 64 bit.

Để duyệt số mũ, vòng lặp kiểm bit thấp rồi dịch chính số mũ không âm thường tránh được nhiều lỗi tự tạo mask.

## 4. Tràn có dấu và quấn không dấu

### 4.1. Tràn số nguyên có dấu không phải modulo tự động

Nếu phép cộng hoặc nhân số nguyên có dấu vượt miền biểu diễn, hành vi của chương trình C++ không được xác định theo quy tắc “quấn rồi tiếp tục”.

Không dựa vào một kết quả có vẻ ổn trên máy cục bộ. Trình biên dịch tối ưu có thể dùng giả thiết rằng tràn có dấu không xảy ra để biến đổi mã.

Cách:

~~~cpp
long long product = a * b;

if (product / a != b) {
    // Thử phát hiện tràn sau khi đã nhân.
}
~~~

không phải một biện pháp an toàn tổng quát. Phép tràn đã xảy ra trước kiểm tra; a = 0 còn gây một lỗi chia riêng nếu không xử lý.

Kiểm cận trước hoặc chọn phép toán không tràn.

### 4.2. Số không dấu quấn theo độ rộng kiểu

Với một kiểu unsigned có đúng 64 bit, phép cộng và nhân được thực hiện modulo:

\[
2^{64}.
\]

Điều đó được xác định, nhưng thường khác modulus mà đề yêu cầu.

Nếu tích toán học là P, biểu thức unsigned:

~~~cpp
(a * b) % mod
~~~

cho:

\[
(P\bmod2^{64})\bmod m.
\]

Giá trị cần tìm là:

\[
P\bmod m.
\]

Hai biểu thức không bằng nhau nói chung.

### 4.3. Phản ví dụ ngắn cho việc dùng unsigned để chữa tràn

Chọn:

\[
a=b=2^{32},\qquad m=3.
\]

Tích toán học:

\[
ab=2^{64}.
\]

Vì \(2\equiv-1\pmod3\):

\[
2^{64}\bmod3=1.
\]

Nhưng trong unsigned 64 bit, tích quấn thành 0. Lấy tiếp modulo 3 trả 0, sai với kết quả cần là 1.

Đổi signed thành unsigned chỉ làm quy tắc quấn xác định hơn; nó không biến modulo \(2^{64}\) thành modulo m tùy ý.

### 4.4. Trường hợp modulus thật sự là lũy thừa của hai

Nếu đề yêu cầu kết quả modulo \(2^{64}\), quấn unsigned 64 bit chính là phép toán mong muốn.

Nếu m là một ước của \(2^{64}\), như một lũy thừa của hai nhỏ hơn, việc lấy modulo sau quấn có những tính chất phù hợp riêng. Nhưng đây là một điều kiện đặc biệt phải được chứng minh theo m.

Không áp kết luận đó cho một modulus lẻ bất kỳ.

Số \(2^{64}\) không biểu diễn được như một giá trị uint64_t. Nếu giao diện dùng m có kiểu đó và m = 0, không được tự hiểu 0 là modulus \(2^{64}\), trừ khi hợp đồng đầu vào quy định rõ một giao diện riêng.

## 5. Khi nhân trực tiếp bằng 64 bit là đủ?

Giả sử:

\[
0\le a,b<m.
\]

Tích lớn nhất:

\[
ab\le(m-1)^2.
\]

Với kiểu có giới hạn MAX, điều kiện đủ là:

\[
(m-1)^2\le MAX.
\]

Không tính chính bình phương này bằng kiểu nhỏ để kiểm cận, vì phép kiểm có thể tự tràn.

### 5.1. Modulus khoảng một tỷ

Với:

\[
m\le1\,000\,000\,009,
\]

ta có:

\[
(m-1)^2
\le
1\,000\,000\,008^2
=
1\,000\,000\,016\,000\,000\,064.
\]

Giá trị này nhỏ hơn giới hạn signed 64 bit:

\[
9\,223\,372\,036\,854\,775\,807.
\]

Vì vậy dùng long long cho tích hai phần dư là đủ trong miền này.

Đây là một chứng minh theo cận, không phải một quy tắc rằng “modulo thì dùng long long là luôn xong”.

### 5.2. Kiểm một phép nhân bằng phép chia trước khi thực hiện

Với x,y không âm trong một kiểu, có thể kiểm:

~~~text
x = 0 hoặc y <= MAX / x
~~~

trước khi nhân.

Cách này hữu ích nếu có nhánh nhân trực tiếp nhanh khi vừa kiểu. Nhưng trong một lời giải modulo, thường đơn giản hơn chọn một hàm mulMod có hợp đồng rõ ràng cho toàn miền cần hỗ trợ.

Với số có dấu âm, kiểm tràn tổng quát cần chia trường hợp dấu. Không tự dùng cùng công thức không âm cho mọi a,b.

### 5.3. Tổng nhiều tích

Nhân ma trận có dạng:

\[
C_{ij}
=
\sum_k A_{ik}B_{kj}\pmod m.
\]

Ngay cả khi từng tích vừa 64 bit, cộng hàng trăm tích trước khi lấy modulo có thể tràn.

Có thể:

- Lấy modulo sau mỗi phép nhân.
- Cộng bằng addMod có chứng minh cận.
- Dùng kiểu trung gian rộng đủ cho tổng được tích lũy.

Phải tính cả phép cộng phần dư hiện tại với tích. Hai phép nhân đúng không tự làm phép cộng tiếp theo đúng.

## 6. Chuẩn hóa số âm mà không lấy trị tuyệt đối

Với a có kiểu signed 64 bit và modulus m dương vừa signed 64 bit:

~~~cpp
long long normalize(long long a, long long m) {
    long long remainder = a % m;

    if (remainder < 0) {
        remainder += m;
    }

    return remainder;
}
~~~

Sau phép %, phần dư nằm trong:

\[
-(m-1)\le r\le m-1.
\]

Nếu r âm, r+m nằm trong [1,m-1], nên phép cộng này vẫn an toàn với m biểu diễn được.

Hàm không cần tính -a, vì thế không mắc lỗi lấy trị tuyệt đối của giá trị âm nhỏ nhất. Với m > 0, nó cũng tránh trường hợp chia giá trị âm nhỏ nhất cho -1.

### 6.1. Không đổi sang unsigned trước rồi lấy modulo tùy ý

Ép một số âm sang unsigned tạo đại diện theo modulo độ rộng kiểu. Sau đó lấy modulo m có thể khác chuẩn hóa trực tiếp số nguyên âm theo m.

Ví dụ a = -1 và m = 3:

- Đại diện toán học chuẩn là 2.
- Ép -1 thành unsigned 64 bit cho \(2^{64}-1\), chia hết cho 3, nên lấy % 3 trả 0.

Không dùng phép ép unsigned thay cho chuẩn hóa âm, trừ khi đã chứng minh quan hệ với modulus cụ thể.

### 6.2. Khi modulus lớn hơn miền signed 64 bit

Một giao diện nhận a âm và m tới UINT64_MAX cần thêm thiết kế để chuẩn hóa xuyên hai miền kiểu. Không trộn signed/unsigned rồi trông chờ quy tắc chuyển kiểu tự thực hiện modulo mong muốn.

Chương trình chính của bài dùng đầu vào **không âm** đầy đủ 64 bit. Các ví dụ chuẩn hóa signed ở đây là một giao diện riêng, có modulus giới hạn trong miền signed.

Giữ các hợp đồng riêng giúp tránh một hàm ngắn nhưng không rõ nó thực sự hỗ trợ những giá trị nào.


## 7. Cộng modulo an toàn trên toàn miền unsigned 64 bit

Giả sử:

\[
m>0,\qquad0\le a,b<m.
\]

Muốn tính \((a+b)\bmod m\) mà không thực hiện một tổng có thể vượt \(2^{64}-1\), chia hai trường hợp theo:

\[
a\ge m-b.
\]

### 7.1. Khi tổng toán học ít nhất m

Nếu a ≥ m-b thì a+b ≥ m. Vì a,b < m:

\[
a+b<2m.
\]

Chỉ cần trừ m một lần:

\[
a+b-m=a-(m-b).
\]

Biểu thức bên phải không tràn:

- b < m nên m-b thuộc [1,m].
- Nhánh đảm bảo a ≥ m-b, nên phép trừ không âm.
- Kết quả nhỏ hơn m.

### 7.2. Khi tổng toán học nhỏ hơn m

Nếu a < m-b thì a+b < m. Vì m nằm trong miền uint64_t, tổng cũng nằm trong miền và có thể cộng trực tiếp.

### 7.3. Mã addMod

~~~cpp
#include <cassert>
#include <cstdint>

using u64 = std::uint64_t;

u64 addMod(u64 a, u64 b, u64 mod) {
    assert(mod > 0);
    assert(a < mod && b < mod);

    if (a >= mod - b) {
        return a - (mod - b);
    }

    return a + b;
}
~~~

Hàm chỉ nhận các toán hạng **đã chuẩn hóa**. Không gọi nó với a,b tùy ý lớn hơn hoặc bằng m rồi mong điều kiện m-b vẫn có ý nghĩa.

Với mod = 1, các toán hạng hợp lệ chỉ là a=b=0. Nhánh cộng trực tiếp trả 0, vẫn đúng.

### 7.4. Nhân đôi an toàn

Muốn tính \(2a\bmod m\), dùng:

~~~cpp
a = addMod(a, a, mod);
~~~

Không dùng:

~~~cpp
a = (a + a) % mod;
~~~

khi a+a có thể quấn trước modulo.

Đây là bước then chốt để phương pháp nhân cộng đôi thật sự an toàn. Chỉ thay một phép nhân lớn bằng nhiều phép cộng bị tràn chưa giải quyết vấn đề.

### 7.5. Ví dụ gần giới hạn

Đặt \(m=2^{64}-1\), lấy a=b=m-1. Tổng toán học bằng 2m-2, không vừa unsigned 64 bit.

addMod có m-b=1, nên trả:

\[
a-1=m-2=(2m-2)\bmod m.
\]

Không có phép cộng vượt miền nào được thực hiện.

## 8. Nhân modulo bằng cộng và nhân đôi

Tách b theo nhị phân:

\[
b=\sum_k b_k2^k.
\]

Khi đó:

\[
ab\bmod m
=
\sum_{k:b_k=1}(a2^k\bmod m)\bmod m.
\]

Thay phép nhân hai số lớn bằng:

- Cộng khối hiện tại vào kết quả khi bit b bằng 1.
- Nhân đôi khối bằng addMod.
- Dịch b một bit sang phải.

### 8.1. Mã mulMod không cần kiểu 128 bit

~~~cpp
u64 multiplyMod(u64 a, u64 b, u64 mod) {
    assert(mod > 0);

    a %= mod;
    b %= mod;

    u64 result = 0;

    while (b > 0) {
        if (b & u64{1}) {
            result = addMod(result, a, mod);
        }

        b >>= 1;

        if (b > 0) {
            a = addMod(a, a, mod);
        }
    }

    return result;
}
~~~

Giảm b modulo m trước khi tách bit là hợp lệ vì:

\[
ab\equiv a(b\bmod m)\pmod m.
\]

Có thể không giảm b nếu muốn giữ đúng số vòng theo số bit của b ban đầu; kết quả vẫn đúng. Phiên bản trên giảm cả hai để mọi đầu vào được chuẩn hóa sớm.

Việc chỉ nhân đôi a khi b còn dương bỏ một cập nhật không dùng ở cuối. Với mọi vòng tiếp theo thực sự tồn tại, a vẫn đã được nhân đôi đúng một lần.

### 8.2. Bất biến của phép nhân

Gọi A,B là các toán hạng sau chuẩn hóa ban đầu. Tại đầu mỗi vòng:

\[
\boxed{
result+a\cdot b\equiv AB\pmod m
}.
\]

Các tích trong bất biến là biểu thức toán học để chứng minh, không được chương trình tính trực tiếp.

Nếu b=2q:

\[
result+a(2q)=result+(2a)q.
\]

Nếu b=2q+1:

\[
result+a(2q+1)=(result+a)+(2a)q.
\]

addMod giữ đúng phép cộng và nhân đôi modulo. Khi b về 0, result đồng dư AB và đã nằm trong [0,m-1].

Nếu b về 0, bỏ cập nhật a không ảnh hưởng bất biến kết thúc vì hệ số của a đã bằng 0.

### 8.3. Độ phức tạp

Với b sau chuẩn hóa, có nhiều nhất 64 vòng trên uint64_t.

Mỗi vòng dùng nhiều nhất:

- Một addMod để tích lũy.
- Một addMod để nhân đôi.
- Một số phép bit hằng số.

Thời gian là \(O(1+\log(b+1))\); vì b<m, có cận \(O(1+\log m)\). Bộ nhớ phụ \(O(1)\).

Đây không phải một phép nhân modulo hằng số trong phân tích theo số bit. Trên một miền máy cố định 64 bit, có thể xem số vòng bị chặn bởi 64, nhưng hằng số đó vẫn có ảnh hưởng thực tế khi gọi hàng triệu lần.

### 8.4. Ví dụ 13·11 modulo 17

Sau chuẩn hóa:

\[
a=13,\quad b=11,\quad result=0.
\]

| b đầu vòng | Bit | result sau tích lũy | a cho vòng kế tiếp |
|---:|---:|---:|---:|
| 11 | 1 | 13 | 9 |
| 5 | 1 | 5 | 1 |
| 2 | 0 | 5 | 2 |
| 1 | 1 | 7 | Không cần |

Kết quả:

\[
13\cdot11=143\equiv7\pmod{17}.
\]

Mọi giá trị lưu luôn dưới 17. Cùng quy tắc hoạt động khi mod gần UINT64_MAX vì addMod đã tránh cộng vượt miền.

## 9. Dùng kiểu trung gian 128 bit

Khi môi trường hỗ trợ unsigned 128 bit, có thể tính trực tiếp tích của hai unsigned 64 bit.

Tích lớn nhất:

\[
(2^{64}-1)^2<2^{128}.
\]

Vì vậy nó vừa unsigned 128 bit.

~~~cpp
using u64 = std::uint64_t;
using u128 = unsigned __int128;

u64 multiplyMod128(u64 a, u64 b, u64 mod) {
    assert(mod > 0);

    return static_cast<u64>(
        static_cast<u128>(a) * b % mod
    );
}
~~~

Phải ép một toán hạng trước khi nhân. Tích a*b vẫn bị tính bằng 64 bit nếu chỉ ép kết quả sau.

### 9.1. Vì sao dùng unsigned 128 cho toàn miền unsigned 64?

Signed 128 bit có giá trị lớn nhất \(2^{127}-1\). Tích của hai unsigned 64 bit gần giới hạn có thể lớn hơn cận đó.

Ví dụ \((2^{64}-1)^2\) gần \(2^{128}\), nên không vừa signed 128 bit.

Nếu đầu vào chỉ nằm trong signed 64 không âm thì tích tối đa nhỏ hơn \(2^{126}\), signed 128 đủ. Miền đầu vào quyết định loại trung gian cần dùng.

Không đồng nhất mọi cách viết “128 bit” thành cùng một bảo đảm.

### 9.2. Tính sẵn có của kiểu

`unsigned __int128` là phần mở rộng được một số môi trường GNU/Clang cung cấp. Nó không phải một kiểu mà mọi trình biên dịch C++17 đều bắt buộc hỗ trợ.

Nếu chọn dùng:

- Xác nhận môi trường chấm phù hợp.
- Dùng unsigned khi cần đầy đủ miền thừa số unsigned 64.
- Giữ modulus dương.
- Chuyển kết quả sau modulo về u64.

Chương trình chính ở mục 11 dùng bản cộng đôi C++17 với uint64_t, tránh phụ thuộc vào kiểu 128 bit.

### 9.3. Không tích lũy quá nhiều tích vào một u128 mà không rút gọn

Một tích 64×64 vừa u128. Nhưng tổng của hai tích gần \(2^{128}\) có thể vượt u128.

Nếu cài nhân ma trận hoặc dot product, không giữ một u128 làm tổng vô hạn chỉ vì từng tích vừa.

Có thể lấy modulo từng tích rồi cộng bằng addMod trong miền u64, hoặc chứng minh một cận riêng cho số tích được gom trước khi rút gọn.

Kiểu rộng tăng miền an toàn, không loại nhu cầu phân tích số trung gian.

## 10. Lũy thừa nhanh dùng phép nhân an toàn

Với \(a^e\bmod m\), e≥0, giữ result là tích các khối đã chọn, base là khối hiện tại và exponent là phần số mũ chưa xử lý.

Mọi chỗ nhân phải đi qua multiplyMod:

~~~cpp
u64 powerMod(u64 base, u64 exponent, u64 mod) {
    assert(mod > 0);

    u64 result = u64{1} % mod;
    base %= mod;

    while (exponent > 0) {
        if (exponent & u64{1}) {
            result = multiplyMod(result, base, mod);
        }

        exponent >>= 1;

        if (exponent > 0) {
            base = multiplyMod(base, base, mod);
        }
    }

    return result;
}
~~~

### 10.1. Các biên được giữ đúng

- e=0: trả \(1\bmod m\).
- a=0, e>0: trả 0.
- m=1: mọi kết quả là 0.
- a có thể bằng UINT64_MAX vì phép % được thực hiện trên unsigned hợp lệ.
- e có thể có bit 63 bằng 1; vòng lặp vẫn xử lý vì exponent là unsigned 64.

Quy ước \(0^0=1\) theo tích rỗng được dùng trong giao diện này, rồi lấy modulo m.

Không nhận số mũ âm. Một số mũ âm đọc vào kiểu unsigned không tự trở thành một yêu cầu nghịch đảo đúng nghĩa.

### 10.2. Cả tích lũy lẫn bình phương đều cần hàm an toàn

Chỉ sửa phép tích lũy nhưng giữ:

~~~cpp
base = base * base % mod;
~~~

vẫn sai với modulus lớn.

Một base ban đầu nhỏ có thể tăng lên phần dư gần m sau vài lần bình phương. Không chỉ kiểm tích đầu tiên.

### 10.3. Cận thời gian

Có \(O(1+\log(e+1))\) bước lũy thừa. Nếu mỗi multiplyMod dùng cộng đôi:

\[
\boxed{
O((1+\log(e+1))(1+\log m))
}
\]

bước máy đơn giản là một cận an toàn.

Nếu dùng multiplyMod128 với kiểu máy 128 cố định được hỗ trợ, thường phân tích mỗi phép nhân modulo là chi phí hằng số theo miền máy, nên lũy thừa có \(O(1+\log(e+1))\) phép toán loại đó.

Hai phiên bản có cùng giá trị toán học, nhưng không có cùng hằng số thời gian và không nên công bố cùng cận theo số bit mà bỏ chi phí nhân.

### 10.4. Số mũ 64 bit không cần tạo mask lớn

Vòng while kiểm bit thấp, rồi:

~~~cpp
exponent >>= 1;
~~~

đọc đủ mọi bit. Không cần dùng biểu thức int như `1 << 63`.

Nếu dùng vòng chỉ số bit, chọn toán hạng rộng từ đầu và giữ chỉ số dịch trong 0 đến 63. Cách dùng while ở trên tránh hoàn toàn việc dịch 1 lên một bit cao.


## 11. Chương trình C++17 hoàn chỉnh

### 11.1. Đề bài minh họa

Có Q truy vấn thuộc hai loại:

~~~text
MUL a b m
POW a e m
~~~

- MUL yêu cầu \(ab\bmod m\).
- POW yêu cầu \(a^e\bmod m\).

Giới hạn:

\[
0\le a,b,e\le2^{64}-1,
\]

\[
1\le m\le2^{64}-1,
\]

\[
0\le Q\le2000.
\]

Các số được nhập ở dạng thập phân không âm. Mọi đầu vào hợp lệ; không có modulus 0 và không có số âm.

Mỗi truy vấn in đại diện chuẩn trong [0,m-1]. Với POW, dùng quy ước tích rỗng \(a^0=1\), kể cả a=0, rồi lấy modulo m.

Chương trình dùng `std::uint64_t` trên môi trường có kiểu nguyên unsigned đúng 64 bit. Nó không cần kiểu 128 bit và không dùng số thực.

### 11.2. Mã nguồn

~~~cpp
#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>

using namespace std;
using u64 = uint64_t;

static_assert(
    numeric_limits<u64>::digits == 64,
    "The program requires an unsigned 64-bit integer type."
);

// Điều kiện: mod > 0, a < mod, b < mod.
u64 addMod(u64 a, u64 b, u64 mod) {
    assert(mod > 0);
    assert(a < mod && b < mod);

    if (a >= mod - b) {
        return a - (mod - b);
    }

    return a + b;
}

u64 multiplyMod(u64 a, u64 b, u64 mod) {
    assert(mod > 0);

    a %= mod;
    b %= mod;

    u64 result = 0;

    while (b > 0) {
        if (b & u64{1}) {
            result = addMod(result, a, mod);
        }

        b >>= 1;

        if (b > 0) {
            a = addMod(a, a, mod);
        }
    }

    return result;
}

u64 powerMod(u64 base, u64 exponent, u64 mod) {
    assert(mod > 0);

    u64 result = u64{1} % mod;
    base %= mod;

    while (exponent > 0) {
        if (exponent & u64{1}) {
            result = multiplyMod(result, base, mod);
        }

        exponent >>= 1;

        if (exponent > 0) {
            base = multiplyMod(base, base, mod);
        }
    }

    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;

    if (!(cin >> queryCount)) {
        return 0;
    }

    for (int query = 0; query < queryCount; ++query) {
        string operation;
        u64 first, second, mod;

        if (!(cin >> operation >> first >> second >> mod)) {
            return 0;
        }

        if (operation == "MUL") {
            cout << multiplyMod(first, second, mod) << '\n';
        } else if (operation == "POW") {
            cout << powerMod(first, second, mod) << '\n';
        }
    }

    return 0;
}
~~~

### 11.3. Ví dụ đầu vào

~~~text
8
MUL 13 11 17
MUL 4294967296 4294967296 3
MUL 18446744073709551614 18446744073709551614 18446744073709551615
MUL 18446744073709551615 18446744073709551615 18446744073709551615
POW 18446744073709551614 2 18446744073709551615
POW 18446744073709551614 3 18446744073709551615
POW 0 0 7
POW 7 0 1
~~~

Đầu ra:

~~~text
7
1
1
0
1
18446744073709551614
1
0
~~~

Giải thích các ca lớn:

- \(4294967296=2^{32}\), nên tích là \(2^{64}\), modulo 3 bằng 1.
- Với \(m=2^{64}-1\), số m-1 đồng dư -1. Bình phương cho 1, lũy thừa bậc ba cho m-1.
- Khi a=b=m, cả hai chuẩn hóa về 0, nên tích trả 0.
- Số mũ 0 trả 1 modulo m; riêng m=1 trả 0.

Không nhập giá trị UINT64_MAX qua một biến long long trung gian: giá trị đó lớn hơn miền signed 64 bit. Chương trình đọc thẳng vào u64.

### 11.4. Các bất biến về miền giá trị trong mã

Sau chuẩn hóa của multiplyMod:

\[
0\le a,b<m.
\]

result bắt đầu bằng 0. addMod trả một giá trị dưới m, nên sau mọi cập nhật:

\[
0\le result<m.
\]

Các lần nhân đôi cũng đi qua addMod, nên a tiếp tục dưới m. Do đó mọi lời gọi addMod thỏa đúng điều kiện a,b<m của nó.

Trong powerMod:

- result và base đã chuẩn hóa.
- multiplyMod nhận được mọi giá trị u64 hợp lệ, rồi tự chuẩn hóa.
- Mọi kết quả trả dưới m.
- Dịch phải unsigned không tạo giá trị âm và kết thúc sau nhiều nhất 64 lần.

Không có một phép nhân hai giá trị dữ liệu lớn nào trong bản cài này.

### 11.5. Modulus 0 được loại ở hợp đồng

`assert(mod > 0)` hỗ trợ phát hiện vi phạm trong kiểm tra cục bộ. Nó không phải một định nghĩa kết quả khi m=0.

Nếu đề thật sự cho m=0 như một ký hiệu riêng, phải thiết kế nhánh riêng **trước** mọi phép %. Ví dụ, một giao diện có thể dùng một loại truy vấn khác để biểu diễn modulo \(2^{64}\).

Không để một truy vấn ngoài miền rơi qua `a %= mod` rồi mong assert luôn được bật trên hệ thống chấm.

### 11.6. Lựa chọn giữa bản cộng đôi và bản 128 bit

Có thể thay thân multiplyMod bằng phiên bản unsigned 128 nếu môi trường hỗ trợ và giới hạn thời gian cần nó.

Các phần còn lại của powerMod không đổi vì hợp đồng của hàm nhân vẫn là:

\[
(a,b,m)\mapsto ab\bmod m.
\]

Thay thế đó cần giữ:

- Kiểu trung gian **unsigned** đủ 128 bit cho toàn miền u64.
- Phép ép trước phép nhân.
- m dương.
- Kết quả sau modulo mới được ép về u64.

Một giao diện nhỏ và rõ giúp thay cách cài số học mà không sửa lại chứng minh lũy thừa.

## 12. Phân tích số phép toán

### 12.1. Một phép nhân

Sau khi b %= m, b nằm trong miền u64 và vòng lặp có nhiều nhất 64 lần.

Với bản bỏ cập nhật cuối:

- Nhiều nhất 64 phép cộng tích lũy.
- Nhiều nhất 63 phép nhân đôi.
- Mỗi phép là một addMod có chi phí hằng số theo miền máy.

Vì vậy một phép nhân có nhiều nhất 127 lần gọi addMod theo cận thô, chưa tính một số trường hợp kết thúc sớm.

### 12.2. Một phép lũy thừa

Số mũ có nhiều nhất 64 bit:

- Nhiều nhất 64 phép nhân vào result.
- Nhiều nhất 63 phép bình phương base.
- Mỗi phép đi qua multiplyMod.

Cận rất thô cho tổng số addMod là:

\[
127^2=16129.
\]

Cận này giúp đánh giá hằng số khi có nhiều truy vấn, dù nhiều lời gọi thực tế có ít vòng hơn do giá trị được giảm modulo.

Không nói bản cộng đôi “chỉ có 64 bước cho lũy thừa”: 64 là số vòng ngoài, bên trong còn phép nhân nhiều vòng.

### 12.3. Không giữ bảng lũy thừa khi không cần tái sử dụng

Chương trình chỉ giữ result, base, exponent cùng biến tạm. Bộ nhớ phụ của mỗi truy vấn là \(O(1)\).

Nếu nhiều truy vấn cùng base và mod nhưng khác e, có thể tiền xử lý các khối:

\[
a^{2^0},a^{2^1},\ldots,a^{2^{63}}\pmod m.
\]

Khi đó không bình phương lại cho từng truy vấn, nhưng vẫn cần nhân những khối được chọn. Cần bảo đảm toàn bộ nhóm truy vấn thật sự dùng cùng base và modulus.

Không tái dùng một bảng lũy thừa được tạo theo modulus khác.

### 12.4. Trường hợp modulus nhỏ có thể dùng một nhánh nhanh

Nếu đã chứng minh hai thừa số sau chuẩn hóa nhân trực tiếp vừa một kiểu rộng sẵn có, có thể dùng phép nhân trực tiếp cho miền đó.

Ví dụ một hàm chuyên cho m khoảng \(10^9\) có thể dùng long long. Bản cộng đôi vẫn đúng, nhưng chậm hơn cần thiết.

Nếu tạo một hàm nhiều nhánh theo cận, các nhánh phải có cùng hợp đồng đầu ra và được kiểm thử ở chính ngưỡng chuyển. Một phép kiểm ngưỡng bằng bình phương có thể tự tràn, nên dùng cận hằng đã chứng minh hoặc phép chia trước.


## 13. Phép trừ và tổng nhiều số cũng cần hợp đồng an toàn

### 13.1. Trừ modulo không dùng a+mod khi có thể tràn

Với a,b đã chuẩn hóa dưới m, muốn tính:

\[
(a-b)\bmod m.
\]

Một biểu thức quen thuộc:

~~~cpp
(a - b + mod) % mod
~~~

không phải lựa chọn tổng quát trên toàn miền unsigned:

- a-b có thể quấn trước.
- Cộng mod có thể quấn.
- Việc quấn là theo \(2^{64}\), không theo m.

Dùng hai nhánh:

~~~cpp
u64 subtractMod(u64 a, u64 b, u64 mod) {
    assert(mod > 0);
    assert(a < mod && b < mod);

    if (a >= b) {
        return a - b;
    }

    return mod - (b - a);
}
~~~

Khi a<b:

\[
1\le b-a<m,
\]

nên mod-(b-a) nằm trong [1,m-1] và không cần cộng một tổng lớn.

Nếu a=b, nhánh đầu trả 0. Nếu m=1, hai toán hạng đều bằng 0 và kết quả cũng 0.

### 13.2. Không viết a+b-mod rồi hy vọng nhánh sau sửa được

Cách:

~~~cpp
u64 sum = a + b;

if (sum >= mod) {
    sum -= mod;
}
~~~

chỉ đúng khi a+b chưa quấn, hoặc khi còn có một logic riêng xử lý carry theo modulus đã chứng minh.

Với m gần UINT64_MAX, sum có thể trở thành một số nhỏ hơn mod dù tổng toán học vượt mod. Điều kiện sau đó không nhận ra cần điều chỉnh.

Bản addMod kiểm điều kiện bằng mod-b **trước** phép cộng, nên tránh được mất carry.

### 13.3. Tổng của một dãy

Với các phần tử tùy ý x:

1. Chuẩn hóa x %= m.
2. Cập nhật accumulator = addMod(accumulator,x,m).

Không cộng mọi phần tử thô vào một biến trước rồi lấy modulo cuối nếu tổng có thể vượt miền.

Nếu mỗi phần tử có dấu, chuẩn hóa theo một giao diện có dấu đã thiết kế, không ép tất cả sang unsigned một cách máy móc.

### 13.4. Tích rồi cộng một phần dư

Trong truy hồi:

\[
x_{\text{mới}}=(ax+b)\bmod m,
\]

có thể dùng:

~~~cpp
u64 product = multiplyMod(a, x, mod);
u64 next = addMod(product, b % mod, mod);
~~~

Cả product và b%mod đều dưới m, đúng điều kiện addMod.

Không tính trực tiếp:

~~~cpp
(multiplyMod(a, x, mod) + b) % mod
~~~

vì product+b vẫn có thể tràn. Một phép nhân an toàn chưa bảo đảm biểu thức lớn chứa nó cũng an toàn.

### 13.5. Nhân ma trận với modulus lớn

Với mỗi tích A[i][k]B[k][j]:

1. Tính term bằng multiplyMod.
2. Cộng term vào ô hiện tại bằng addMod.
3. Giữ mỗi ô đã chuẩn hóa.

Một phép nhân ma trận d×d theo ba vòng lặp có \(O(d^3)\) lần nhân/cộng modulo. Nếu multiplyMod dùng cộng đôi, thêm hệ số \(O(1+\log m)\) vào cận.

Lũy thừa ma trận bằng bình phương tiếp tục nhân chi phí với \(O(1+\log e)\). Đừng dùng tên “lũy thừa nhanh” để bỏ qua các vòng lặp trong phép nhân ma trận.

## 14. Mở rộng giao diện cho cơ số có dấu và modulus unsigned

Nếu đề cần một cơ số signed 64 bit, nhưng modulus có thể vượt LLONG_MAX, hàm chuẩn hóa signed ở mục 6 không nhận được modulus đó bằng long long.

Có thể tách dấu và độ lớn mà không lấy trực tiếp trị tuyệt đối của số âm nhỏ nhất.

Với kiểu `std::int64_t`:

~~~cpp
u64 normalizeSigned(std::int64_t value, u64 mod) {
    assert(mod > 0);

    if (value >= 0) {
        return static_cast<u64>(value) % mod;
    }

    u64 magnitude =
        static_cast<u64>(-(value + 1)) + u64{1};

    u64 remainder = magnitude % mod;

    if (remainder == 0) {
        return 0;
    }

    return mod - remainder;
}
~~~

### 14.1. Vì sao value+1 giúp ở giá trị âm nhỏ nhất?

Với value âm:

- value+1 vẫn biểu diễn được.
- -(value+1) không vượt giá trị signed dương lớn nhất.
- Chuyển kết quả đó sang u64 rồi cộng 1 cho độ lớn thật.

Nếu value = \(-2^{63}\):

\[
-(value+1)=2^{63}-1,
\]

sau chuyển unsigned rồi cộng 1 được:

\[
2^{63}.
\]

Giá trị này vừa u64.

Không viết -value trước khi chuyển, vì \(-(-2^{63})\) không vừa int64_t.

### 14.2. Đổi phần dư độ lớn thành phần dư số âm

Nếu magnitude % m = r thì:

\[
-\text{magnitude}\equiv-r\pmod m.
\]

- r=0: đại diện là 0.
- r>0: đại diện là m-r.

Không dùng m-r khi r=0, vì nó cho m thay vì đại diện chuẩn 0.

Sau chuẩn hóa, có thể truyền cơ số unsigned vào multiplyMod hoặc powerMod như bình thường.

### 14.3. Đây là một giao diện đầu vào khác

Chương trình ở mục 11 chủ đích chỉ đọc số không âm u64. Hàm trên minh họa một cách mở rộng riêng nếu đề có cả dấu âm và modulus lớn.

Cần parser biết trường nào signed, trường nào unsigned. Một trường signed không thể chứa mọi giá trị u64 dương, và một trường unsigned không tự giải thích được ý nghĩa toán học của dấu âm trong bài.

Ghi rõ miền từng trường trước khi chọn kiểu đọc.

## 15. Lựa chọn phương pháp theo bài và môi trường

### 15.1. Chứng minh 64 bit đủ thì dùng cách đơn giản

Với modulus khoảng \(10^9\), nhân hai phần dư bằng 64 bit thường vừa theo chứng minh ở mục 5.

Dùng một hàm multiplyMod bằng cộng đôi trong trường hợp đó có thể vẫn đúng, nhưng thêm nhiều vòng không cần thiết.

Cách chọn tốt bắt đầu từ cận số, không từ việc luôn dùng kỹ thuật phức tạp nhất.

### 15.2. Có unsigned 128 thì giảm hằng số phép nhân

Với modulus 64 bit và môi trường hỗ trợ, unsigned 128 là một lựa chọn ngắn, trực tiếp và nhanh cho nhiều bài.

Tính cả chi phí modulo 128 trong thực tế. Dù thường nhanh hơn cộng đôi, cách cài số học rộng và phép chia vẫn không có cùng chi phí với một phép cộng máy đơn giản.

Không thay kiểu chỉ trong một hàm mà giữ các phép nhân lớn khác ngoài hàm chưa an toàn.

### 15.3. Không có kiểu rộng thì dùng cộng đôi

Bản cộng đôi chỉ cần:

- Phần dư unsigned 64 bit.
- So sánh, trừ, cộng có điều kiện.
- Phép dịch và kiểm bit.

Nó phù hợp khi số phép nhân cần làm không quá lớn. Tính cận số vòng từ Q và số phép lũy thừa để xem có đủ thời gian.

Nếu hàng triệu phép nhân modulo 64 bit là nút thắt, cần nghiên cứu một phương pháp nhanh hơn phù hợp ràng buộc và môi trường, thay vì quay lại phép nhân có thể tràn.

### 15.4. Barrett và Montgomery là những mô hình có tiền xử lý riêng

Có các kỹ thuật giảm modulo nhanh khi modulus được dùng lặp lại nhiều lần. Chúng thường cần:

- Hằng số tiền xử lý theo modulus.
- Miền biểu diễn và cận số trung gian xác định.
- Phép nhân lấy phần cao hoặc kiểu rộng.
- Một số điều kiện riêng; chẳng hạn mô hình Montgomery nhị phân thông thường cần modulus lẻ để có nghịch đảo theo cơ số lũy thừa của hai.

Không chép một công thức rút gọn cho modulus 32 bit rồi dùng với toàn miền 64 bit.

Các kỹ thuật này không cần thiết cho chương trình minh họa, nhưng chúng cho thấy lựa chọn có thể thay đổi khi cùng modulus được dùng rất nhiều lần.

### 15.5. Xấp xỉ thương bằng long double cần chứng minh riêng

Một số cách nhân modulo tính gần đúng thương ab/m bằng số thực, rồi điều chỉnh phần dư.

Các rủi ro:

- long double có độ chính xác khác nhau giữa môi trường.
- Tích hoặc bước chuyển kiểu trung gian vẫn có thể tràn.
- Sai số thương có thể lớn hơn số lần điều chỉnh đã cài.
- Modulus sát giới hạn làm một lỗi một đơn vị trở nên khó thấy trên dữ liệu ngẫu nhiên.

Không coi việc long double “nhiều chữ số hơn double” là một chứng minh đúng cho mọi a,b,m 64 bit.

Khi không có một phân tích đầy đủ cho môi trường cụ thể, dùng cộng đôi hoặc kiểu rộng rõ miền là cách dễ kiểm chứng hơn.

### 15.6. Định lý số học không thay phép nhân an toàn

Giảm số mũ bằng Fermat/Euler, khi đủ giả thiết, có thể giảm số vòng ngoài. Nhưng các phần dư còn lại vẫn có thể gần modulus và nhân nhau vượt 64 bit.

Ngược lại, một hàm multiplyMod hoàn toàn đúng không làm phép giảm số mũ sai giả thiết trở thành đúng.

Cần kiểm riêng hai tầng:

1. Phép biến đổi toán học của bài toán.
2. Cách thực hiện các phép toán trong kiểu máy.

## 16. Những lỗi thường gặp

### 16.1. Ép kiểu sau phép nhân

~~~cpp
static_cast<u128>(a * b)
~~~

vẫn tính a*b bằng kiểu của a,b trước. Ép một toán hạng:

~~~cpp
static_cast<u128>(a) * b
~~~

mới làm tích được thực hiện ở kiểu rộng.

### 16.2. Dùng signed 128 cho tích toàn miền u64

Signed 128 không chứa được mọi tích của hai u64. Chọn unsigned 128 cho hợp đồng toàn miền unsigned.

Nếu đầu vào nhỏ hơn, có thể dùng signed 128 với một chứng minh cận tương ứng. Tên kiểu rộng không thay thế cận.

### 16.3. Gọi addMod khi b chưa dưới mod

Điều kiện mod-b trong addMod cần b<mod. Nếu b≥mod, phép trừ có thể quấn và toàn bộ chứng minh hai nhánh không còn đúng.

Chuẩn hóa trước hoặc giữ bất biến từ lần cập nhật trước. Ghi điều kiện đó trong giao diện để người dùng không xem addMod như hàm cộng ba số bất kỳ.

### 16.4. Nhân đôi bằng phép cộng thô trong mulMod

Nếu đã dùng addMod cho result nhưng vẫn viết a=(a+a)%m, a+a có thể quấn. Cả hai loại cộng đều phải an toàn.

Ca a gần m-1, m gần UINT64_MAX thường phát hiện lỗi.

### 16.5. Chỉ thay một nhánh nhân của powerMod

Cả result*base và base*base đều có thể vượt miền. Hai chỗ phải dùng cùng hàm nhân đúng.

Số mũ là lũy thừa của hai đặc biệt hữu ích để kiểm nhánh bình phương, vì kết quả phụ thuộc chủ yếu các khối đã được bình phương.

### 16.6. Dùng 1 thay vì 1 % m ở số mũ 0

Với m=1, kết quả chuẩn là 0. Nếu không vào vòng lặp, biến result=1 có thể được trả nguyên và sai.

Các đầu vào rất nhỏ vẫn cần được kiểm, dù bài có số lớn làm trọng tâm.

### 16.7. Chuyển số âm sang unsigned rồi lấy phần dư

Phép chuyển tính theo modulo độ rộng kiểu, không theo m. Ví dụ -1 với m=3 trong mục 6 cho phản ví dụ.

Chuẩn hóa theo giá trị nguyên ban đầu trước khi vào một giao diện chỉ nhận phần dư unsigned.

### 16.8. Nhầm modulo 2^64 với modulus đầu vào

Quấn unsigned là đúng cho một modulus cụ thể \(2^{64}\). Phép % m sau đó không xóa được việc đã mất các bội của \(2^{64}\), trừ những trường hợp m đặc biệt đã được chứng minh.

### 16.9. Dùng số thực để kiểm một phép nhân nguyên chính xác

Nếu chuyển sang double, các số nguyên lớn hơn miền biểu diễn chính xác có thể bị làm tròn trước phép nhân hoặc phép chia.

Một bộ kiểm dựa trên số thực có thể đồng ý với kết quả sai do cùng mất thông tin. Dùng kiểu rộng hoặc số nguyên độ chính xác tùy ý làm đối chứng.

### 16.10. Phát hiện tràn sau khi đã tràn signed

Phép chia ngược, kiểm số âm hoặc so product với một toán hạng sau phép nhân signed tràn không tạo ra một chương trình có bảo đảm.

Tránh phép toán không hợp lệ ngay từ trước bằng cận, kiểu rộng hoặc một thuật toán thay thế.

### 16.11. Bỏ quên phép cộng sau tích

Một biểu thức như ax+b, tổng ma trận hoặc tổng trọng số cần kiểm cả bước cộng.

Ngay cả u128 có thể tràn nếu tích đã gần giới hạn rồi cộng một lượng lớn. Rút gọn và ghép bằng addMod khi cần.

### 16.12. Chọn số vòng hoặc kiểu theo ví dụ thay vì ràng buộc

Một số mũ unsigned có bit 63 cần đủ 64 bit xử lý. Một biến long long không đọc được mọi giá trị UINT64_MAX dương.

Chốt miền đầu vào rồi chọn kiểu, thay vì đổi kiểu sau khi một ca lớn đã đọc sai.


## 17. Bộ ca kiểm thử theo từng tầng

### 17.1. Kiểm riêng addMod

Mọi ca của addMod phải thỏa a,b<m.

| m | a | b | Kết quả |
|---:|---:|---:|---:|
| 1 | 0 | 0 | 0 |
| 7 | 0 | 6 | 6 |
| 7 | 2 | 3 | 5 |
| 7 | 2 | 5 | 0 |
| 7 | 6 | 6 | 5 |
| \(2^{64}-1\) | \(m-1\) | \(m-1\) | \(m-2\) |

Ba dạng cần tách:

- a+b<m.
- a+b=m.
- a+b>m.

Ca đúng bằng m kiểm điều kiện `>=` trong addMod. Nếu viết nhầm `>` rồi cộng trực tiếp, kết quả có thể trả m thay vì 0.

Với m rất lớn, chọn thêm a hoặc b bằng 0 để kiểm mod-b có thể bằng mod mà vẫn là một giá trị biểu diễn được.

### 17.2. Kiểm riêng multiplyMod

Đặt:

\[
U=2^{64}-1=18446744073709551615.
\]

| a | b | m | Kết quả |
|---|---|---|---:|
| 0 | U | U | 0 |
| 1 | U-1 | U | U-1 |
| U | U | U | 0 |
| U-1 | U-1 | U | 1 |
| U | U | U-1 | 1 |
| \(2^{32}\) | \(2^{32}\) | 3 | 1 |
| \(2^{63}\) | 2 | U | 1 |
| Bất kỳ u64 | Bất kỳ u64 | 1 | 0 |

Giải thích:

- U đồng dư 1 modulo U-1.
- \(2^{63}\cdot2=2^{64}=U+1\), nên modulo U là 1.
- U-1 đồng dư -1 modulo U, nên bình phương là 1.

Các đáp án này dựa trên đồng dư đơn giản, không cần nhân hai số lớn trong kiểu máy để tạo đáp án tham chiếu.

### 17.3. Modulus gần giới hạn nhưng không bằng giới hạn

Với một m dương lớn bất kỳ:

\[
(m-1)^2\bmod m=1
\]

khi m>1.

Có thể chọn m gần U nhưng khác U, chẳng hạn:

\[
m=18446744073709551557.
\]

Không cần giả sử m nguyên tố để dùng tính chất trên.

Thử m lẻ, m chẵn, m là lũy thừa của hai và m không phải lũy thừa của hai. Chỉ thử modulus lũy thừa hai có thể che việc nhân unsigned bị quấn, vì modulo độ rộng kiểu có quan hệ đặc biệt với các modulus đó.

### 17.4. Kiểm powerMod

| a | e | m | Kết quả |
|---|---|---|---|
| 0 | 0 | 7 | 1 |
| 0 | 5 | 7 | 0 |
| 7 | 0 | 1 | 0 |
| 3 | 13 | 17 | 12 |
| 2 | 64 | 3 | 1 |
| U-1 | 2 | U | 1 |
| U-1 | 3 | U | U-1 |
| U-1 | U | U | U-1 |
| 1 | U | Một m>1 bất kỳ | 1 |

e=U có tất cả 64 bit bằng 1, nên kiểm được toàn miền số mũ và nhánh tích lũy ở bit cao.

Các số mũ có dạng \(2^k\) kiểm các khối bình phương. Các số mũ \(2^k-1\) và \(2^k+1\), khi còn vừa kiểu, kiểm cách kết hợp nhiều bit.

### 17.5. Kiểm giao diện signed nếu có bổ sung

Với hàm normalizeSigned ở mục 14:

- -1 modulo 3 phải là 2.
- -1 modulo U phải là U-1.
- Một bội âm của m phải chuẩn hóa thành 0.
- Giá trị int64_t nhỏ nhất phải được xử lý mà không tính trực tiếp trị tuyệt đối signed của nó.
- Số không phải chuẩn hóa thành 0 với mọi m>0.

Đây là ca cho giao diện signed riêng, không phải dữ liệu được nhập vào chương trình chỉ nhận u64 của mục 11.

### 17.6. Ngưỡng giữa các phương pháp

Nếu hàm nhân có nhánh nhanh theo cận:

1. Thử modulus ngay dưới ngưỡng.
2. Thử đúng ngưỡng.
3. Thử ngay trên ngưỡng.
4. Chọn thừa số gần m-1.
5. Đối chiếu cả hai cách nhân trên miền giao nhau.

Một ngưỡng tính sai một đơn vị có thể chỉ làm hỏng một dải nhỏ đầu vào, khó xuất hiện trong dữ liệu ngẫu nhiên thông thường.

## 18. Đối chứng không mắc lại cùng lỗi tràn

### 18.1. Miền nhỏ: tính tích trực tiếp trong kiểu chắc chắn đủ

Nếu chọn a,b,m nhỏ, ví dụ a,b≤\(10^6\), tích ≤\(10^{12}\) vừa 64 bit.

Có thể đối chiếu multiplyMod với phép nhân trực tiếp đã nâng kiểu trong miền này. Thử mọi a,b trên một miền rất nhỏ hoặc sinh nhiều ca nhỏ.

Tuy nhiên, cách kiểm đó chưa xác nhận các nhánh sát UINT64_MAX. Nó kiểm logic số nhỏ, không kiểm đầy đủ cận biểu diễn.

### 18.2. Miền đầy đủ: dùng unsigned 128 hoặc số nguyên lớn

Nếu môi trường kiểm tra hỗ trợ unsigned 128, lấy:

\[
\text{expected}
=
(\operatorname{u128}(a)\cdot b)\bmod m.
\]

So với multiplyMod cộng đôi.

Hoặc dùng một công cụ số nguyên độ chính xác tùy ý làm đáp án tham chiếu. Cần bảo đảm:

- Đọc đủ chữ số đầu vào, không qua số thực.
- Modulus dương.
- Kết quả được chuẩn hóa cùng quy ước.
- Dữ liệu được chuyển chính xác giữa các kiểu/định dạng.

Không dùng bản nhân 64 bit thô làm oracle cho toàn miền 64 bit; nó có thể tự quấn và khiến người kiểm sửa một kết quả đúng thành sai.

### 18.3. Kiểm powerMod bằng một phép nhân độc lập

Nếu cả powerMod và bộ đối chứng đều gọi cùng multiplyMod lỗi, chúng có thể đồng ý dù sai.

Có thể:

- Dùng lũy thừa nhanh với phép nhân unsigned 128 làm đối chứng cho bản cộng đôi.
- Dùng số nguyên lớn có phép pow modulo.
- Với e nhỏ, mô phỏng e lần bằng phép nhân độc lập đã chứng minh đủ miền.
- Dùng các cơ số m-1, 0, 1 có đáp án rõ ngay cả với e rất lớn.

Tách kiểm nhân khỏi kiểm lũy thừa giúp khoanh vùng lỗi.

### 18.4. Những tính chất đại số có thể kiểm tra

Với mọi m>0:

\[
\operatorname{mulMod}(a,b,m)
=
\operatorname{mulMod}(b,a,m).
\]

\[
\operatorname{mulMod}(a,0,m)=0.
\]

\[
\operatorname{mulMod}(a,1,m)=a\bmod m.
\]

Với b,c đã chuẩn hóa, dùng addMod để tạo tổng an toàn:

\[
\operatorname{mulMod}(a,\operatorname{addMod}(b,c,m),m)
\]

phải bằng:

\[
\operatorname{addMod}
\left(
\operatorname{mulMod}(a,b,m),
\operatorname{mulMod}(a,c,m),
m
\right).
\]

Không tạo b+c bằng phép cộng thô trong bộ kiểm tra nếu nó có thể quấn.

Với u+v còn vừa u64:

\[
\operatorname{powMod}(a,u+v,m)
=
\operatorname{mulMod}
\left(
\operatorname{powMod}(a,u,m),
\operatorname{powMod}(a,v,m),
m
\right).
\]

Đây là kiểm tính nhất quán, không phải một chứng minh hoàn chỉnh. Một hệ thống hàm cùng sai có thể vẫn thỏa một số quan hệ.

### 18.5. Kiểm miền sau mỗi cập nhật

Trong kiểm tra cục bộ, có thể xác nhận:

\[
result<m,\qquad base<m.
\]

Với addMod, xác nhận hai đầu vào đã dưới m. Trong mulMod, xác nhận a và result dưới m sau mỗi vòng.

Các điều kiện này bắt một số lỗi chuẩn hóa, nhưng một kết quả sai do quấn vẫn có thể nhỏ hơn m. Giữ cả kiểm miền lẫn đối chứng giá trị.

### 18.6. Công cụ phát hiện lỗi số học có giới hạn

Một chế độ kiểm tra lỗi runtime có thể hỗ trợ phát hiện tràn signed hoặc phép dịch ngoài miền trên các ca đã chạy.

Nhưng quấn unsigned là hành vi hợp lệ của ngôn ngữ. Công cụ không nhất thiết báo rằng kết quả đang tính modulo \(2^{64}\) trong khi đề cần modulo m.

Vì vậy:

- Chẩn đoán runtime giúp phát hiện phép toán không hợp lệ.
- Đối chứng và bất biến giúp phát hiện phép toán hợp lệ theo C++ nhưng sai bài toán.

Hai lớp kiểm tra phục vụ hai loại lỗi khác nhau.

## 19. Đọc phản hồi từ hệ thống chấm

### 19.1. Wrong Answer chỉ với số lớn

Kiểm trước:

- Tích được tính bằng kiểu nào?
- Phép ép đặt trước hay sau phép nhân?
- Có dùng signed 128 cho thừa số toàn miền u64 không?
- Nhân đôi trong mulMod có còn phép cộng thô không?
- Giá trị đầu vào có bị đọc qua một biến signed quá nhỏ không?
- Có bỏ sót phép bình phương thô trong powerMod không?

Không đổi thuật toán nhị phân chỉ vì ca lớn sai, khi nguyên nhân có thể nằm ở một phép toán trong mỗi vòng.

### 19.2. Wrong Answer ở m=1 hoặc e=0

Kiểm đơn vị:

\[
1\bmod m.
\]

Với e=0, vòng lặp không chạy. Mọi sai sót khởi tạo đi thẳng ra đầu ra.

Với m=1, tất cả phần dư đều bằng 0, kể cả lũy thừa số mũ 0 theo quy ước bài.

### 19.3. Wrong Answer khi xuất hiện số âm

Xác định đầu vào thật sự cho phép signed hay không.

Nếu có:

- Chuẩn hóa theo modulo mong muốn.
- Tránh trị tuyệt đối của số âm nhỏ nhất trong cùng kiểu.
- Không ép số âm thành unsigned trước rồi lấy modulo tùy ý.
- Không trộn signed/unsigned trong điều kiện hoặc phép toán mà chưa kiểm quy tắc chuyển kiểu.

Một đầu ra unsigned rất lớn có thể là dấu hiệu đã chuyển một giá trị âm ngoài dự định, nhưng không phải mọi số lớn đều là lỗi vì hợp đồng đầy đủ u64 cho phép chúng.

### 19.4. Runtime Error hoặc hành vi thay đổi theo tối ưu

Kiểm modulus 0, tràn signed, phép dịch quá số bit và đọc đầu vào không thành công.

Nếu kết quả đổi khi bật tối ưu, cần tìm hành vi không hợp lệ hoặc dữ liệu chưa khởi tạo. Không lấy việc tắt tối ưu làm cách sửa một phép nhân signed có thể tràn.

### 19.5. Time Limit Exceeded

Đếm tổng số phép nhân modulo thật sự:

- Một lũy thừa có nhiều phép nhân.
- Một phép nhân cộng đôi có nhiều phép cộng.
- Ma trận có nhiều tích mỗi ô.
- Nhiều truy vấn có thể lặp lại cùng phép tiền xử lý.

Nếu cộng đôi quá chậm:

1. Kiểm có thể chứng minh miền nhỏ cho phép nhân trực tiếp không.
2. Kiểm môi trường có unsigned 128 không.
3. Tái sử dụng các khối hoặc tham số cố định khi bài cho phép.
4. Cân nhắc một phương pháp giảm modulo nhanh đã được kiểm chứng theo miền cụ thể.

Không “tối ưu” bằng cách thay về a*b%m trong cùng kiểu khi tích chưa được chứng minh vừa.

## 20. Bài tập tự thực hành

### 20.1. Đề bài

**Bài 1 — Mô hình unsigned 8 bit.**

Giả sử một kiểu unsigned đồ chơi có miền 0 đến 255, nên phép nhân quấn modulo 256.

Cho a=b=20 và m=7.

1. Tích toán học là bao nhiêu?
2. Tích sau khi quấn 8 bit là bao nhiêu?
3. Hai giá trị lấy tiếp modulo 7 lần lượt là gì?
4. Vì sao ví dụ này có cùng bản chất với lỗi nhân u64?

**Bài 2 — Cộng và trừ sát giới hạn.**

Vẫn trong mô hình giá trị tối đa 255, đặt m=250.

1. Tính addMod(249,248,250) bằng nhánh m-b.
2. Nếu cộng unsigned 8 bit trước rồi %250, kết quả sai là bao nhiêu?
3. Tính subtractMod(2,249,250).
4. Vì sao dùng 2-249+250 trực tiếp trong một kiểu nhỏ không phải cách lập luận an toàn chung?

**Bài 3 — Theo dõi nhân cộng đôi.**

Tính \(27\cdot19\bmod31\).

1. Viết các b đầu vòng.
2. Ghi các khối a sau mỗi lần nhân đôi.
3. Ghi result khi bit b bằng 1.
4. Kiểm kết quả với tích toán học còn nhỏ.
5. Nêu bất biến của vòng lặp.

**Bài 4 — Đặt phép ép ở đâu?**

a,b có kiểu uint64_t và có thể đạt UINT64_MAX. Môi trường hỗ trợ unsigned __int128.

Đánh giá:

~~~cpp
u128 first = static_cast<u128>(a * b);
u128 second = static_cast<u128>(a) * b;
__int128 third = static_cast<__int128>(a) * b;
~~~

1. Biểu thức nào giữ được tích đầy đủ trên toàn miền?
2. Lỗi của hai biểu thức còn lại là gì?
3. Nếu a,b đã bị giới hạn trong miền signed 64 không âm, nhận định về third thay đổi thế nào?

**Bài 5 — Kết quả lớn nhưng biết được bằng đồng dư.**

Đặt \(U=2^{64}-1\). Tính:

1. \((U-1)^2\bmod U\).
2. \((U-1)^U\bmod U\).
3. \(U^2\bmod(U-1)\).
4. \(2^{64}\bmod U\).
5. \(2^{64}\bmod3\).

Không nhân trực tiếp các số lớn trong kiểu 64 bit để giải.

**Bài 6 — Lũy thừa và chi phí.**

Một phép powerMod có số mũ dùng tối đa 64 bit, dùng multiplyMod cộng đôi.

1. Vì sao nói tổng chỉ có 64 phép cộng là sai?
2. Cận thô số lần gọi addMod của mã trong bài là bao nhiêu?
3. Nếu thay multiplyMod bằng unsigned 128, phần bất biến của powerMod có thay đổi không?
4. Trường hợp m=1,e=0 phải trả gì?

**Bài 7 — Giải thích hoặc bác bỏ.**

1. Kết quả sau modulo vừa long long thì mọi số trung gian cũng vừa.
2. Đổi sang unsigned làm a*b%m đúng với mọi modulus 64 bit.
3. addMod cần đầu vào đã dưới m.
4. Tích hai u64 luôn vừa unsigned 128.
5. Tổng của nhiều tích u64 luôn vừa unsigned 128.
6. Chỉ cần sửa phép nhân vào result, bình phương base có thể giữ phép nhân thô.
7. Cần kiểm riêng lỗi số học và tính đúng của thuật toán lũy thừa.

### 20.2. Gợi ý

- Bài 1: 400-256=144.
- Bài 2: m-b=2; trong phép trừ dùng m-(b-a).
- Bài 3: b lần lượt được chia đôi; chỉ cộng khối tại bit 1.
- Bài 4: ép sau phép nhân là quá muộn; signed 128 có một bit dấu.
- Bài 5: U-1 đồng dư -1 theo U, còn U đồng dư 1 theo U-1.
- Bài 6: có vòng ngoài cho số mũ và vòng trong cho phép nhân.
- Bài 7: mỗi khẳng định phải được xét theo miền chính xác của các toán hạng.

### 20.3. Lời giải đối chiếu

**Bài 1.**

Tích toán học:

\[
20\cdot20=400.
\]

Quấn 8 bit:

\[
400\bmod256=144.
\]

Phần dư đúng:

\[
400\bmod7=1.
\]

Phần dư sau quấn:

\[
144\bmod7=4.
\]

Hai kết quả khác nhau. Việc thay 256 bằng \(2^{64}\) không thay nguyên nhân: đã rút gọn theo một modulus khác trước khi tính modulus đề yêu cầu.

**Bài 2.**

\[
m-b=250-248=2.
\]

Vì 249≥2, addMod trả:

\[
249-2=247.
\]

Tổng thật là 497. Quấn 8 bit cho:

\[
497-256=241,
\]

lấy tiếp %250 vẫn là 241, sai với 247.

Trừ modulo:

\[
2-249\equiv250-(249-2)=3\pmod{250}.
\]

Một chuỗi phép cộng/trừ thô phải được xét theo từng phép trung gian và độ rộng kiểu, không theo việc biểu thức cuối trên giấy rút gọn thành một số nhỏ. Bản phân nhánh tránh cả bước âm và bước cộng quá lớn.

**Bài 3.**

b đầu vòng:

~~~text
19, 9, 4, 2, 1
~~~

Các khối a lần lượt:

~~~text
27, 23, 15, 30, 29
~~~

Tích lũy:

- Bit của 19 là 1: result=27.
- Bit của 9 là 1: result=(27+23)%31=19.
- Bit của 4 là 0: giữ 19.
- Bit của 2 là 0: giữ 19.
- Bit của 1 là 1: result=(19+29)%31=17.

Kiểm:

\[
27\cdot19=513=31\cdot16+17.
\]

Bất biến:

\[
result+a\cdot b\equiv27\cdot19\pmod{31}
\]

tại đầu mỗi vòng, với a,b là các biến hiện tại.

**Bài 4.**

Chỉ second bảo đảm giữ toàn bộ tích của mọi cặp u64:

~~~cpp
static_cast<u128>(a) * b
~~~

first đã nhân bằng 64 bit rồi mới mở rộng phần thấp, nên mất thông tin.

third nhân trong signed 128. Với a,b gần UINT64_MAX, tích có thể vượt \(2^{127}-1\), nên không an toàn trên toàn miền.

Nếu a,b không vượt giá trị signed 64 dương lớn nhất, tích nhỏ hơn \(2^{126}\), nên signed 128 đủ cho tích riêng đó. Kết luận thay đổi vì miền toán hạng đã nhỏ hơn.

**Bài 5.**

1. \((U-1)^2\equiv(-1)^2=1\pmod U\).
2. U lẻ, nên \((U-1)^U\equiv(-1)^U=-1\equiv U-1\pmod U\).
3. \(U\equiv1\pmod{U-1}\), nên kết quả 1.
4. \(2^{64}=U+1\), nên kết quả 1.
5. \(2\equiv-1\pmod3\), mũ 64 chẵn, nên kết quả 1.

Các tính chất này dùng cho cả modulus hợp số; không cần giả thiết nguyên tố.

**Bài 6.**

Mỗi vòng số mũ có thể gọi multiplyMod, và mỗi multiplyMod có tới 64 vòng cộng đôi.

Mã có nhiều nhất 127 phép nhân modulo trong một powerMod, mỗi phép có nhiều nhất 127 addMod. Cận thô:

\[
127^2=16129.
\]

Thay hàm nhân không thay bất biến toán học của powerMod nếu hàm mới trả đúng ab modulo m. Nó thay chi phí và điều kiện môi trường.

Với m=1,e=0:

\[
1\bmod1=0.
\]

**Bài 7.**

1. **Sai.** Tích có thể rất lớn trước khi lấy phần dư.
2. **Sai.** Unsigned quấn theo độ rộng kiểu; modulus đầu vào thường khác.
3. **Đúng.** Đây là điều kiện cho biểu thức mod-b và chứng minh hai nhánh.
4. **Đúng.** Tích lớn nhất nhỏ hơn \(2^{128}\).
5. **Sai.** Tổng của nhiều tích có thể vượt miền dù từng tích vừa.
6. **Sai.** Bình phương cũng là một tích có nguy cơ tràn.
7. **Đúng.** Một thuật toán nhị phân đúng trên giấy vẫn có thể được cài bằng phép nhân sai; một hàm nhân đúng cũng không sửa được thuật toán số mũ sai.

## 21. Quy trình kiểm soát tràn trong bài thi

1. Ghi miền a,b,e,m, gồm dấu và số bit.
2. Loại modulus 0 khỏi đường thực hiện phép %.
3. Chuẩn hóa theo đúng miền signed/unsigned của giao diện.
4. Tính cận của từng phép nhân và phép cộng trung gian.
5. Nâng kiểu ở toán hạng trước phép toán.
6. Chọn nhân trực tiếp, kiểu 128 bit hoặc cộng đôi theo cận và môi trường.
7. Nếu cộng đôi, dùng cộng modulo có chứng minh không tràn.
8. Thay mọi phép nhân của lũy thừa, gồm cả bình phương.
9. Tính số vòng bên trong phép nhân khi đánh giá thời gian.
10. Đối chiếu bằng số nguyên chính xác và các ca sát giới hạn kiểu.

Ba mệnh đề cần được giữ riêng:

\[
\boxed{\text{kết quả modulo nằm trong miền nhỏ}}
\]

không kéo theo:

\[
\boxed{\text{tích trước modulo vừa kiểu}}
\]

và:

\[
\boxed{\text{quấn unsigned theo }2^{64}}
\]

không đồng nghĩa với lấy modulo m tùy ý.

Một lời giải nhân và lũy thừa modulo đúng cần cả công thức toán học lẫn một đường thực hiện mà mọi phép trung gian đều hợp lệ. Cận số, kiểu toán hạng và thứ tự chuẩn hóa là những phần của tính đúng đó.
