# Làm quen với Miller-Rabin và Pollard Rho cho miền số lớn

Thử chia là cách dễ hiểu để kiểm tra nguyên tố và phân tích thừa số, nhưng chi phí tới căn bậc hai trở nên quá lớn khi n gần 10^18. Hai công cụ thường gặp trong lập trình thi đấu là **Miller–Rabin** để kiểm tra nguyên tố và **Pollard Rho** để tìm một ước không tầm thường của hợp số. Ghép chúng đúng cách giúp xử lý nhiều bài thừa số trên miền số nguyên 64 bit.

Bài này hướng tới việc hiểu luồng thuật toán, nhận biết các điều kiện đúng và dùng một cài đặt C++17 có phạm vi rõ. Mã chính dùng uint64_t cho n và unsigned __int128 cho các phép tính trung gian, phù hợp với môi trường biên dịch có hỗ trợ kiểu mở rộng đó.

Một phân biệt cần giữ xuyên suốt: Miller–Rabin với bộ cơ sở xác định phù hợp có thể trả lời chính xác trên miền 64 bit; Pollard Rho vẫn có thời gian chạy phụ thuộc các lần chọn tham số. “Đúng trên miền” không đồng nghĩa “có cùng thời gian chạy cho mọi input”.

## 1. Tách đúng ba bài toán

### 1.1. Kiểm tra nguyên tố

Đầu vào là n, đầu ra là n có nguyên tố hay không. Không cần in bất kỳ ước nào.

Ví dụ:

~~~text
97 -> nguyên tố
91 -> hợp số
1  -> không nguyên tố
~~~

Nếu đề chỉ hỏi nguyên tố, Miller–Rabin có thể đủ; không cần gọi thuật toán phân tích thừa số.

### 1.2. Tìm một ước không tầm thường

Với hợp số n, cần tìm d sao cho:

~~~text
1 < d < n
n % d = 0
~~~

d không nhất thiết nguyên tố. Nếu n=105, d=15 đã là một kết quả tìm ước hợp lệ, dù 15 còn phân tích được.

Pollard Rho phục vụ bước này. Giá trị 1 hoặc n không phải một lần tách thành công.

### 1.3. Phân tích hoàn toàn thành thừa số nguyên tố

Cần trả về:

~~~text
n = p1^e1 × p2^e2 × ... × pr^er
~~~

với các pi nguyên tố khác nhau, ei dương. Cách ghép:

~~~text
factor(n):
    nếu n=1: dừng
    nếu n nguyên tố: ghi n, dừng
    tìm d bằng Pollard Rho, 1<d<n
    factor(d)
    factor(n/d)
~~~

Không ghi luôn d vào đáp án rồi mặc định d nguyên tố. Cũng không coi “chưa tìm được d” là bằng chứng n nguyên tố.

## 2. Miền dữ liệu và lựa chọn thuật toán

### 2.1. Vì sao thử chia không đủ cho mọi số 64 bit?

Với một n nguyên tố gần 10^18, sqrt(n) gần 10^9. Duyệt tới hàng tỷ ứng viên là công việc lớn, ngay cả khi bỏ số chẵn hoặc chỉ thử các nguyên tố.

Nếu n là tích của hai nguyên tố lớn gần nhau, không có thừa số nhỏ giúp dừng sớm. Đó là nhóm dữ liệu mà thử chia dễ chậm.

Tuy nhiên, không cần dùng Pollard Rho cho mọi bài:

| Dạng dữ liệu | Công cụ thường phù hợp |
|---|---|
| Mọi số không quá M vừa phải, nhiều truy vấn | Sàng nguyên tố hoặc SPF |
| Ít số n nhỏ, căn bậc hai còn đủ nhỏ | Thử chia |
| Chỉ hỏi nguyên tố cho số 64 bit | Miller–Rabin với bộ cơ sở đúng miền |
| Cần thừa số của hợp số 64 bit | Kiểm tra nguyên tố rồi Pollard Rho |
| Số nguyên hàng trăm chữ số | Cần thư viện và thuật toán khác phù hợp |

Không suy từ “Pollard Rho mạnh hơn thử chia” thành “luôn nhanh hơn sàng” khi có rất nhiều truy vấn trên miền nhỏ.

### 2.2. uint64_t và giới hạn đầu vào

Miền uint64_t là:

~~~text
0 <= n <= 2^64-1
2^64-1 = 18 446 744 073 709 551 615
~~~

Hàm kiểm tra nguyên tố xử lý được cả 0 và 1 bằng cách trả false. Chương trình phân tích trong bài chỉ nhận:

~~~text
1 <= n <= 2^64-1
~~~

n=1 có phân tích rỗng. n=0 không có phân tích thừa số nguyên tố hữu hạn dạng trên và bị loại khỏi input.

Miền này lớn hơn int64_t có dấu. Nếu đề cho số dương có thể vượt 2^63−1, đọc vào long long rồi ép sang uint64_t là sai ngay từ bước đọc.

Bài không xử lý số âm. Nếu một đề có n âm, cần quy ước dấu và cách lấy độ lớn an toàn, đặc biệt với giá trị âm nhỏ nhất của kiểu có dấu.

## 3. Nền tảng: nhân modulo phải đúng trước

Miller–Rabin và Pollard Rho đều lặp nhiều phép nhân modulo. Một phép nhân sai có thể biến nguyên tố thành hợp số, tạo thừa số sai hoặc làm thuật toán chạy rất lâu.

### 3.1. Vì sao a*b%n có thể sai?

Dù a<n và b<n, tích a*b có thể gần 2^128 khi n gần 2^64. uint64_t chỉ giữ được 64 bit.

~~~cpp
uint64_t wrong = a * b % mod;
~~~

Ở đây tích đã được tính trong 64 bit trước khi lấy modulo. Với kiểu không dấu, nó cuộn theo modulo 2^64; đó không phải modulo mod cần tính.

Ép kiểu sau phép nhân cũng quá muộn:

~~~cpp
unsigned __int128 wrong = (unsigned __int128)(a * b);
~~~

Phải ép một toán hạng **trước** phép nhân:

~~~cpp
using u64 = uint64_t;
using u128 = unsigned __int128;

u64 mulMod(u64 a, u64 b, u64 mod) {
    return static_cast<u64>(
        static_cast<u128>(a) * b % mod
    );
}
~~~

Tiền điều kiện mod>=1. Tích của hai giá trị uint64_t luôn vừa unsigned 128 bit:

~~~text
(2^64-1)^2 < 2^128
~~~

Không thay bằng __int128 có dấu mà vẫn mặc định xử lý được mọi tích trên toàn miền uint64_t; kiểu có dấu 128 bit có miền dương nhỏ hơn unsigned 128 bit.

unsigned __int128 là kiểu mở rộng, không phải một kiểu bắt buộc của chuẩn C++17. [Tài liệu GCC về số nguyên 128 bit](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fint128.html) nêu việc hỗ trợ phụ thuộc target. Trước khi dùng mã, kiểm tra môi trường chấm có hỗ trợ kiểu này.

### 3.2. Cộng modulo cũng có thể tràn

Trong Pollard Rho thường cần:

~~~text
f(x) = (x^2+c) mod n
~~~

Dù mulMod(x,x,n)<n và c<n, tổng hai số có thể vượt uint64_t.

Một cách an toàn khi đã có u128:

~~~cpp
u64 rhoStep(u64 x, u64 c, u64 mod) {
    return static_cast<u64>(
        (static_cast<u128>(mulMod(x, x, mod)) + c) % mod
    );
}
~~~

Phép cộng được thực hiện trong u128. Không chỉ sửa phép nhân rồi bỏ qua phép cộng phía sau.

### 3.3. Lũy thừa nhị phân modulo

~~~cpp
u64 powMod(u64 base, u64 exponent, u64 mod) {
    u64 result = 1 % mod;
    base %= mod;

    while (exponent > 0) {
        if (exponent & 1) {
            result = mulMod(result, base, mod);
        }
        base = mulMod(base, base, mod);
        exponent >>= 1;
    }

    return result;
}
~~~

Mỗi lần bỏ một bit của exponent, cần O(log exponent) phép nhân modulo. Không tính lũy thừa nguyên đầy đủ rồi mới lấy dư, và không dùng pow số thực.

Các hàm có mod trong bài yêu cầu mod>0. Trường hợp mod=1 cho phần dư 0; mod=0 không phải một phép toán hợp lệ.

## 4. Từ Fermat tới Miller–Rabin

### 4.1. Fermat chỉ cho điều kiện cần

Nếu n nguyên tố và a không chia hết cho n:

~~~text
a^(n-1) ≡ 1 (mod n)
~~~

Nếu tìm được a không thỏa, n chắc chắn hợp số. Nhưng chiều ngược lại không đúng: có hợp số vượt qua phép kiểm tra cho một cơ sở, thậm chí có số Carmichael vượt qua với mọi cơ sở nguyên tố cùng nhau với n.

Ví dụ 341=11×31, nhưng:

~~~text
2^10 ≡ 1 (mod 341)
2^340 ≡ 1 (mod 341)
~~~

Chỉ kiểm tra Fermat cơ sở 2 sẽ bỏ sót 341.

### 4.2. Tách n−1 thành phần lẻ và lũy thừa của 2

Với n lẻ, n>2, viết duy nhất:

~~~text
n-1 = d×2^s
d lẻ, s>=1
~~~

Ví dụ:

~~~text
17-1 = 1×2^4
341-1 = 85×2^2
~~~

Tính a^d modulo n, rồi bình phương nhiều lần:

~~~text
a^d
a^(2d)
a^(4d)
...
a^(2^(s-1)d)
a^(2^s d) = a^(n-1)
~~~

Không cần tính từng lũy thừa từ đầu. Mỗi bước là bình phương phần dư trước đó.

### 4.3. Tính chất của căn bậc hai của 1 trong modulo nguyên tố

Nếu n nguyên tố:

~~~text
x^2 ≡ 1 (mod n)
=> (x-1)(x+1) ≡ 0 (mod n)
=> x≡1 hoặc x≡-1 (mod n)
~~~

Bước suy ra cuối dùng tính nguyên tố của n. Với hợp số, có thể có căn bậc hai của 1 khác ±1.

Vì dãy bình phương cuối cùng đến 1 theo Fermat, nếu hạng đầu chưa là 1 thì trước lần đầu tới 1 phải có −1. Do đó, với một cơ sở a không chia hết cho n, số nguyên tố bắt buộc thỏa ít nhất một điều kiện:

~~~text
a^d ≡ 1 (mod n)

hoặc

a^(d×2^r) ≡ -1 (mod n)
với một r trong [0,s-1]
~~~

−1 được biểu diễn bằng n−1.

Đây là điều kiện mạnh hơn chỉ kiểm tra hạng cuối a^(n−1). [CP-Algorithms — Primality tests](https://cp-algorithms.com/algebra/primality_tests.html) trình bày cách kiểm tra Miller–Rabin bằng dãy bình phương này.

### 4.4. Một vòng kiểm tra cơ sở a

~~~text
a = a mod n
nếu a=0: bỏ qua cơ sở này

x = a^d mod n
nếu x=1 hoặc x=n-1: vòng này vượt qua

lặp r=1..s-1:
    x = x*x mod n
    nếu x=n-1: vòng này vượt qua

nếu không vượt qua: a chứng minh n hợp số
~~~

Nếu một cơ sở chứng minh hợp số, có thể trả false ngay. Nếu một cơ sở vượt qua, chỉ mới biết n vượt qua **vòng đó**; chưa được return true cho toàn bộ phép kiểm tra.

Nếu trong các lần bình phương sau xuất hiện x=1 mà trước đó chưa có n−1, đó không phải một điều kiện vượt qua. Có thể trả hợp số sớm, hoặc tiếp tục như mã ở phần sau; bình phương 1 mãi vẫn không tới n−1.

### 4.5. Hai ví dụ đối chiếu

Với n=17, a=3:

~~~text
d=1, s=4
3^d mod17 = 3
bình phương: 9,13,16
~~~

Có 16=n−1 trước khi hết dãy cần kiểm tra, nên cơ sở 3 không chứng minh hợp số.

Với n=341, a=2:

~~~text
d=85, s=2
2^85 mod341 = 32
32^2 mod341 = 1
~~~

Hạng đầu không phải 1 hoặc 340, lần bình phương duy nhất cũng không phải 340. Miller–Rabin cơ sở 2 phát hiện 341 hợp số dù Fermat cơ sở 2 không phát hiện.

## 5. “Có xác suất” và “xác định trong miền 64 bit”

### 5.1. Một cơ sở vượt qua chưa chứng minh nguyên tố

Ví dụ:

~~~text
2047 = 23×89
2047-1 = 1023×2
2^11 ≡ 1 (mod2047)
2^1023 ≡ 1 (mod2047)
~~~

Vì 1023=11×93, cơ sở 2 vượt qua ngay ở hạng đầu. 2047 vẫn là hợp số.

Các ví dụ chia hết cho nguyên tố nhỏ có thể bị lớp lọc đầu vào bắt sớm trong mã đầy đủ; ở đây chúng minh họa giới hạn của **một vòng** Miller–Rabin.

Nếu dùng các cơ sở ngẫu nhiên độc lập trong miền chọn thích hợp, có chặn xác suất sai một phía giảm theo số vòng: với một hợp số lẻ cố định, chặn thường dùng là 4^(-k) sau k vòng. Không suy chặn đó cho một danh sách k cơ sở tùy ý hoặc các lần chọn không độc lập.

Thuật toán không nhầm một nguyên tố thành hợp số khi số học và logic được cài đúng. Rủi ro của phiên bản xác suất là hợp số vượt qua mọi cơ sở đã chọn.

### 5.2. Bộ bảy cơ sở cho n<2^64

Trên miền số nguyên 64 bit không dấu, dùng đủ các cơ sở:

~~~text
2, 325, 9375, 28178, 450775, 9780504, 1795265022
~~~

Bộ này phân biệt được nguyên tố và hợp số cho n<2^64 khi xử lý đúng các trường hợp nhỏ và số học modulo. [Bảng cơ sở Miller–Rabin theo miền](https://miller-rabin.appspot.com/) ghi nhận bộ bảy cơ sở và ngưỡng ít nhất 2^64.

Hệ quả trong bài:

~~~text
isPrime(n) trả true
=> n nguyên tố trong miền uint64_t đã quy định
~~~

Không cần thêm ngẫu nhiên vào Miller–Rabin này. Phần ngẫu nhiên của chương trình sau nằm ở Pollard Rho.

Không dùng kết luận ấy cho số 128 bit hoặc số nguyên tùy ý nhiều chữ số. Giới hạn miền là một phần của bảo đảm thuật toán.

### 5.3. Cơ sở có thể lớn hơn n

Cần lấy a%=n; không chỉ kiểm tra các cơ sở có a<n rồi bỏ các cơ sở lớn hơn.

Nếu a%n=0, cơ sở ấy không đưa ra thông tin và được bỏ qua. Điều này không có nghĩa kết luận n nguyên tố ngay: vẫn phải xét các cơ sở còn lại.

Ví dụ một cơ sở trong danh sách là 325, chia hết cho 13. n=13 là nguyên tố; không được lấy 0^d=0 để kết luận hợp số. Lớp lọc nguyên tố nhỏ trong mã mẫu xử lý 13 sớm, nhưng quy tắc bỏ cơ sở bằng 0 vẫn cần có trong hàm vòng kiểm tra.

Không nhầm a%n=0 với trường hợp a%n khác 0 nhưng a^d%n bằng 0. Trường hợp sau không tự được bỏ qua.

### 5.4. Độ phức tạp của kiểm tra nguyên tố

Với số cơ sở cố định và nhân modulo 64×64 bằng u128 được xem là một thao tác số học máy, Miller–Rabin dùng O(log n) phép nhân modulo, bộ nhớ O(1).

Đây là cách đếm phù hợp để so sánh trên miền máy cố định. Nếu phân tích theo số bit cho số nguyên nhiều chữ số, chi phí phép nhân và chia modulo không còn được xem là hằng số như vậy.


## 6. Pollard Rho: tìm va chạm qua một thừa số chưa biết

### 6.1. Ý tưởng modulo một nguyên tố p chia n

Giả sử p là một ước nguyên tố chưa biết của n. Ta tạo dãy:

~~~text
x0 được chọn
x_(i+1) = (x_i^2+c) mod n
~~~

Nếu nhìn dãy qua modulo p, chỉ có p trạng thái. Dãy cuối cùng đi vào chu trình.

Ta không biết p nên không thể trực tiếp lưu hoặc so sánh x_i mod p. Nhưng nếu:

~~~text
x_i ≡ x_j (mod p)
~~~

thì p chia x_i−x_j. Vì p cũng chia n:

~~~text
gcd(|x_i-x_j|,n)
~~~

có thể lộ ra một ước không tầm thường.

Điểm hữu ích là hai số có thể trùng nhau modulo p trước khi chúng trùng nhau modulo n. Khi ấy hiệu có một thừa số của n nhưng chưa nhất thiết chia hết cho toàn bộ n.

Ví dụ n=91, chọn x0=2, c=1:

~~~text
f(2)=5
f(5)=26
gcd(|5-26|,91)=gcd(21,91)=7
~~~

5 và 26 cùng dư 5 modulo 7, nhưng không bằng nhau modulo 91. Từ đó tách 91 thành 7×13.

Trong mã đầy đủ, lớp lọc nguyên tố nhỏ có thể phát hiện thừa số trước khi cần Rho. Ví dụ nhỏ này chỉ nhằm thể hiện vai trò của gcd.

### 6.2. Vì sao thường nhanh hơn chờ đủ p trạng thái?

Với một mô hình dãy gần ngẫu nhiên trên p trạng thái, trực giác nghịch lý ngày sinh gợi ý va chạm sau cỡ sqrt(p) phần tử, thay vì phải đi qua p trạng thái.

Nếu thừa số nhỏ nhất p của hợp số n gần sqrt(n), sqrt(p) gần n^(1/4). Đây là lý do Pollard Rho thường được mô tả bằng số vòng cỡ căn bậc bốn của n trong trường hợp khó kiểu tích hai nguyên tố cân bằng.

Đây là **ước lượng kỳ vọng theo mô hình**, không phải một chặn thời gian tệ nhất cho mọi cặp x0,c. Dãy đa thức không phải nguồn số ngẫu nhiên độc lập lý tưởng; tham số xấu có thể khiến một lượt thất bại.

[CP-Algorithms — Integer factorization](https://cp-algorithms.com/algebra/factorization.html) mô tả liên hệ giữa va chạm modulo một thừa số, gcd và việc đổi tham số khi không tách được.

### 6.3. Dùng Floyd thay vì lưu cả dãy

Duy trì hai vị trí trên cùng dãy:

~~~text
x đi 1 bước mỗi vòng
y đi 2 bước mỗi vòng
~~~

Một vòng:

~~~text
x = f(x)
y = f(f(y))
g = gcd(|x-y|,n)
~~~

Cả hai bắt đầu từ cùng x0. Không lấy gcd ngay trước khi di chuyển, vì lúc đó hiệu là 0 và gcd(0,n)=n.

Ba kết quả:

| Giá trị g | Ý nghĩa | Hành động |
|---:|---|---|
| 1 | Chưa tách được | Tiếp tục lượt hiện tại |
| 1<g<n | Có ước không tầm thường | Trả g |
| n | Lượt hiện tại không cung cấp phép tách | Chọn lại x0,c |

Không cần xác định chu trình đầy đủ hoặc lưu một bảng trạng thái. Một lượt Floyd dùng O(1) bộ nhớ.

### 6.4. gcd=n không chứng minh n nguyên tố

Một ví dụ tham số xấu:

~~~text
n=91, x0=2, c=89
f(2)=(4+89) mod91=2
~~~

Dãy đứng yên ở 2. Sau một vòng, x=y=2, gcd(0,91)=91. Nhưng 91=7×13 vẫn là hợp số.

Không thể trả n làm thừa số rồi gọi factor(n) lại; nhánh đệ quy đó không giảm. Cũng không trả “nguyên tố” vì lượt tìm ước đã thất bại.

Hãy chọn lại tham số. Thay cả c lẫn x0 thường giúp rời dãy cũ; không khởi tạo lại bộ sinh số ngẫu nhiên bằng cùng một seed trong mỗi lượt.

### 6.5. Giới hạn số bước của một lượt

Ngay cả khi g vẫn bằng 1, không cần giữ mãi một lượt. Mẫu đặt giới hạn 200 000 vòng Floyd cho **một lựa chọn tham số**, rồi thử lại nếu chưa tìm được ước.

Hằng số này phục vụ chính sách restart của cài đặt minh họa. Nó không phải một định lý nói mọi hợp số 64 bit đều tách được trong 200 000 vòng.

Vòng ngoài tiếp tục chọn tham số tới khi có ước hợp lệ. Nếu một ứng dụng cần ngân sách tổng cứng, phải đưa thêm trạng thái “chưa tìm được trong ngân sách”; trạng thái ấy khác “n nguyên tố”. Trong thi đấu, cần đo trên nhóm dữ liệu khó và cân nhắc biến thể nhanh hơn nếu giới hạn chặt.

### 6.6. Trừ hai giá trị không dấu

Với x,y là uint64_t:

~~~cpp
u64 difference = (x > y ? x - y : y - x);
~~~

Cách này tính độ lớn hiệu mà không tràn cuộn do lấy số nhỏ trừ số lớn.

Không dùng:

~~~cpp
abs(x - y)
~~~

rồi mặc định đúng. Phép trừ không dấu đã xảy ra trước; ép sang kiểu có dấu để gọi abs cũng có thể không biểu diễn được giá trị cần giữ.

## 7. Ghép thành phân tích hoàn toàn

Luồng xử lý giữ một bất biến: mỗi lời gọi chỉ xử lý một số nguyên dương n chưa được phân tích hết.

~~~text
n=1             -> không đóng góp nguyên tố
isPrime(n)=true  -> thêm n vào danh sách
n hợp số        -> tìm d, tách thành d và n/d
~~~

Tính đúng của phép tách dựa vào:

~~~text
1<d<n
n%d=0
~~~

Mỗi nhánh đều nhỏ hơn n. Khi d composite, nó sẽ bị tách ở lời gọi sau; khi d prime, Miller–Rabin nhận ra và dừng nhánh.

Ví dụ với n=72, một quá trình tách hợp lệ có thể là:

~~~text
72 -> 2×36
36 -> 2×18
18 -> 2×9
9  -> 3×3
~~~

Danh sách lá là 2,2,2,3,3. Sắp xếp và gộp bằng nhau thu được:

~~~text
2^3 3^2
~~~

Pollard Rho có thể tách theo thứ tự khác, nhưng danh sách cuối sau sắp xếp phải giống nhau. Thứ tự các ước tìm được không phải một phần của đáp án toán học.

Với n<=2^64−1, số thừa số nguyên tố có lặp tối đa 63, vì 2^64 đã vượt miền. Danh sách và chiều sâu đệ quy có chặn O(log n). Không cần một mảng tới n.

## 8. C++17: Miller–Rabin và Pollard Rho đầy đủ

### 8.1. Đề mẫu và hợp đồng

Input:

~~~text
q
n1
n2
...
nq
~~~

với:

~~~text
1<=q<=20
1<=ni<=2^64-1
~~~

Với mỗi n>1, in các cặp p^e theo p tăng dần. Với n=1, in 1 để biểu diễn tích rỗng; ký hiệu này không nói 1 là số nguyên tố.

Mã yêu cầu trình biên dịch hỗ trợ unsigned __int128. Số truy vấn nhỏ chỉ giới hạn phạm vi ví dụ, không phải cam kết thời gian cố định trên mọi dữ liệu 64 bit và mọi lần chọn ngẫu nhiên.

### 8.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <random>
#include <vector>
using namespace std;

using u64 = uint64_t;
using u128 = unsigned __int128;

u64 mulMod(u64 a, u64 b, u64 mod) {
    return static_cast<u64>(
        static_cast<u128>(a) * b % mod
    );
}

u64 powMod(u64 base, u64 exponent, u64 mod) {
    u64 result = 1 % mod;
    base %= mod;

    while (exponent > 0) {
        if (exponent & 1) {
            result = mulMod(result, base, mod);
        }
        base = mulMod(base, base, mod);
        exponent >>= 1;
    }

    return result;
}

bool isPrime(u64 n) {
    if (n < 2) {
        return false;
    }

    constexpr u64 smallPrimes[] = {
        2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37
    };

    for (u64 p : smallPrimes) {
        if (n % p == 0) {
            return n == p;
        }
    }

    u64 d = n - 1;
    int s = 0;
    while ((d & 1) == 0) {
        d >>= 1;
        ++s;
    }

    constexpr u64 bases[] = {
        2, 325, 9375, 28178,
        450775, 9780504, 1795265022
    };

    for (u64 base : bases) {
        u64 a = base % n;
        if (a == 0) {
            continue;
        }

        u64 x = powMod(a, d, n);
        bool passed = (x == 1 || x == n - 1);

        for (int r = 1; r < s && !passed; ++r) {
            x = mulMod(x, x, n);
            if (x == n - 1) {
                passed = true;
            }
        }

        if (!passed) {
            return false;
        }
    }

    return true;
}

u64 rhoStep(u64 x, u64 c, u64 mod) {
    return static_cast<u64>(
        (static_cast<u128>(mulMod(x, x, mod)) + c) % mod
    );
}

class Factorizer {
private:
    mt19937_64 rng;
    static constexpr int STEPS_PER_ATTEMPT = 200000;

    u64 pollardRho(u64 n) {
        // Chi goi cho hop so n>1.
        for (u64 p : {2ULL, 3ULL, 5ULL}) {
            if (n % p == 0) {
                return p;
            }
        }

        uniform_int_distribution<u64> pick(1, n - 1);

        for (;;) {
            u64 c = pick(rng);
            u64 x = pick(rng);
            u64 y = x;
            u64 g = 1;

            for (int step = 0;
                 step < STEPS_PER_ATTEMPT && g == 1;
                 ++step) {
                x = rhoStep(x, c, n);
                y = rhoStep(y, c, n);
                y = rhoStep(y, c, n);

                u64 difference = (x > y ? x - y : y - x);
                g = gcd(difference, n);
            }

            if (g > 1 && g < n) {
                return g;
            }

            // g==n hoac het ngan sach khi g==1:
            // chon lai c va x0, khong ket luan nguyen to.
        }
    }

    void split(u64 n, vector<u64>& primes) {
        if (n == 1) {
            return;
        }

        if (isPrime(n)) {
            primes.push_back(n);
            return;
        }

        u64 divisor = pollardRho(n);
        split(divisor, primes);
        split(n / divisor, primes);
    }

public:
    explicit Factorizer(u64 seed) : rng(seed) {}

    vector<u64> factorize(u64 n) {
        // Tien dieu kien: n>=1.
        vector<u64> primes;
        split(n, primes);
        sort(primes.begin(), primes.end());
        return primes;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    if (!(cin >> q)) {
        return 0;
    }

    u64 seed = static_cast<u64>(
        chrono::steady_clock::now().time_since_epoch().count()
    );
    Factorizer factorizer(seed);

    while (q-- > 0) {
        u64 n;
        cin >> n;

        auto primes = factorizer.factorize(n);

        if (primes.empty()) {
            cout << 1 << '\n';
            continue;
        }

        bool first = true;
        for (size_t i = 0; i < primes.size();) {
            size_t j = i + 1;
            while (j < primes.size() && primes[j] == primes[i]) {
                ++j;
            }

            if (!first) {
                cout << ' ';
            }
            first = false;

            cout << primes[i] << '^' << (j - i);
            i = j;
        }
        cout << '\n';
    }
}
~~~

### 8.3. Ví dụ đầu vào và đầu ra kỳ vọng

Input:

~~~text
8
1
2
91
97
341
2047
8051
1000000016000000063
~~~

Output kỳ vọng:

~~~text
1
2^1
7^1 13^1
97^1
11^1 31^1
23^1 89^1
83^1 97^1
1000000007^1 1000000009^1
~~~

Các output mô tả kết quả để người học tự đối chiếu. Bài không khẳng định đã biên dịch, chạy chương trình hoặc đo thời gian.

### 8.4. Những điểm bảo vệ trong mã

- n<2 được xử lý trước n−1, tránh underflow và vòng tách số 0.
- Các số nguyên tố nhỏ được nhận đúng khi n==p; số chia hết p lớn hơn p bị loại.
- n đã qua lớp lọc là lẻ, nên d,s được tách hợp lệ.
- Bộ cơ sở được thử đầy đủ, chỉ bỏ cơ sở có phần dư 0.
- Tích modulo và phép cộng trong rhoStep được mở rộng trước khi tính.
- Hiệu x,y được tính theo thứ tự lớn trừ nhỏ.
- Pollard Rho chỉ trả d khi 1<d<n.
- Đệ quy kiểm tra nguyên tố trên cả hai nhánh.
- Seed được tạo một lần; các lượt restart tiếp tục dùng trạng thái rng, không quay về đầu cùng dãy.
- Kết quả được sắp xếp rồi gộp, không phụ thuộc thứ tự tách.

Bộ sinh mt19937_64 ở đây chỉ phục vụ việc thay đổi tham số của Pollard Rho. Bảo đảm kiểm tra nguyên tố của isPrime không dựa vào bộ sinh này.

### 8.5. Cách tái hiện một ca chạy chậm

Khi điều tra một ca lỗi, thay seed theo thời gian bằng một hằng số đã ghi lại:

~~~cpp
u64 seed = 123456789ULL;
Factorizer factorizer(seed);
~~~

Giữ seed và input để tái hiện đường tách trong cùng môi trường thư viện. Sau khi sửa, thử nhiều seed khác để tránh chỉ hợp với một đường đi.

Không kỳ vọng dãy chọn của uniform_int_distribution giống hệt giữa mọi bản thư viện C++; điều cần giữ cho việc tái hiện là cả môi trường và seed. Đáp án cuối phải giống nhau, chỉ thời gian và thứ tự tách có thể khác.

## 9. Độ phức tạp và cách đọc giới hạn thời gian

### 9.1. Miller–Rabin không phải phần tốn nhất trong mọi ca

Một lần isPrime trên miền 64 bit dùng số vòng cố định. Với n nguyên tố lớn, kiểm tra này kết thúc mà không cần Pollard Rho; đó là ưu điểm lớn so với thử chia tới sqrt(n).

Với hợp số khó tách, phần tìm ước có thể chi phối. Mỗi bước Floyd trong mẫu thực hiện ba lần rhoStep và một gcd; có nhiều phép chia modulo 128 bit và gcd, nên số vòng không thể được đánh đồng với số phép cộng đơn giản.

### 9.2. Ước lượng Pollard Rho phải kèm mô hình

Nếu p là thừa số nguyên tố nhỏ nhất, trực giác thường dùng là cỡ O(sqrt(p)) bước để xuất hiện va chạm hữu ích. Với gcd dùng Euclid, một cách ước lượng thêm chi phí số học là nhân với một thừa số phụ thuộc log n.

Không coi O(n^(1/4)) là thời gian tệ nhất đã được bảo đảm cho cài đặt cụ thể. Nhiều lần restart, dạng số và tham số có thể làm thời gian thay đổi.

Toàn bộ phân tích gọi lại thuật toán trên các nhánh; cũng không chỉ lấy một lần tìm ước rồi bỏ qua phần còn lại.

### 9.3. Nhóm input cần quan tâm

| Nhóm | Phần được kiểm tra |
|---|---|
| Nguyên tố lớn | Miller–Rabin, không gọi Rho |
| Tích có ước rất nhỏ | Lọc nhỏ hoặc Rho thường tách sớm |
| p^k | Giữ đủ số lần xuất hiện, không làm mất số mũ |
| Tích hai nguyên tố lớn gần nhau | Khả năng tách khi không có ước nhỏ |
| n gần 2^64−1 | Số học không dấu và trung gian 128 bit |
| Nhiều bản sao cùng n | Tổng thời gian, cơ hội dùng bộ nhớ đệm |

Nếu nhiều truy vấn lặp n, có thể lưu kết quả phân tích sau lần đầu. Nếu các n đều nhỏ hơn một M vừa phải, quay lại xem sàng/SPF trước khi tối ưu Rho.


## 10. Nếu môi trường không có số nguyên 128 bit

Có thể nhân modulo bằng cộng và nhân đôi, nhưng **phép cộng phải được bảo vệ**. Viết (a+a)%mod trong uint64_t vẫn có thể tràn.

Với 0<=a,b<mod và mod>0:

~~~text
nếu a>=mod-b:
    (a+b) mod mod = a-(mod-b)
ngược lại:
    (a+b) mod mod = a+b
~~~

Ở nhánh sau, a+b<mod nên phép cộng vừa kiểu. Ở nhánh đầu, phép trừ không âm và tránh dựng tổng quá lớn.

~~~cpp
u64 addMod(u64 a, u64 b, u64 mod) {
    // Tien dieu kien: mod>0, a<mod, b<mod.
    if (a >= mod - b) {
        return a - (mod - b);
    }
    return a + b;
}

u64 mulModPortable(u64 a, u64 b, u64 mod) {
    // Tien dieu kien: mod>0.
    a %= mod;
    u64 result = 0;

    while (b > 0) {
        if (b & 1) {
            result = addMod(result, a, mod);
        }
        a = addMod(a, a, mod);
        b >>= 1;
    }

    return result;
}
~~~

Đây là một phương án thay thế về số học, không chỉ đổi tên kiểu trong mã chính. Khi thay mulMod bằng phiên bản này, rhoStep cũng phải dùng addMod cho tổng hai phần dư:

~~~cpp
u64 rhoStepPortable(u64 x, u64 c, u64 mod) {
    // Tien dieu kien: mod>0, c<mod.
    return addMod(mulModPortable(x, x, mod), c, mod);
}
~~~

Mỗi phép nhân modulo portable cần O(log b) phép cộng, tối đa 64 vòng khi b là uint64_t. Trong Miller–Rabin và đặc biệt Pollard Rho, chi phí thêm này lặp lại nhiều lần. Cần đánh giá lại thời gian, không lấy kết quả đo của bản u128 làm bảo đảm cho bản cộng–nhân đôi.

Không thay thế bằng mẹo số thực nếu chưa có chứng minh sai số và bước hiệu chỉnh đúng trên toàn miền đề bài. Một bản chậm nhưng có điều kiện đúng rõ ràng hữu ích hơn một phép nhân nhanh cho kết quả không ổn định ở biên.

## 11. Làm sao biết kết quả phân tích đã đầy đủ?

### 11.1. Xác minh bằng chia dần

Với input gốc n>=1 và danh sách thừa số nguyên tố có lặp:

~~~text
remaining=n
với mỗi p trong danh sách:
    kiểm tra p>=2
    kiểm tra p nguyên tố
    kiểm tra remaining%p==0
    remaining/=p
cuối cùng phải có remaining==1
~~~

Cách này tránh việc nhân tất cả p rồi tràn ngay trong bộ kiểm tra.

Nếu n=72 nhưng danh sách chỉ là 2,2,3,3, remaining cuối còn 2, phát hiện bị thiếu một thừa số. Nếu danh sách có một số composite như 6, phép chia có thể vẫn khôi phục đúng n nhưng điều kiện “p nguyên tố” sẽ thất bại.

Kiểm tra nguyên tố bằng chính isPrime trong chương trình giúp giữ bất biến của các lá, nhưng không phải một oracle độc lập cho lỗi của isPrime. Với miền nhỏ, nên đối chiếu thêm bằng sàng hoặc thử chia để kiểm tra riêng thuật toán nguyên tố.

### 11.2. Không kiểm tra bằng tích uint64_t thiếu chặn

Một bộ kiểm tra sai có thể viết:

~~~text
product=1
for p: product*=p
so sánh product với n
~~~

Nếu danh sách sai hoặc có phần tử thừa, product có thể tràn rồi trùng n do cuộn số. Kết quả so sánh không còn đáng tin.

Có thể dùng kiểu rộng và kiểm tra chặn trước từng phép nhân, nhưng chia dần là cách tự nhiên khi tất cả phần tử phải chia một n đã biết.

### 11.3. Giữ multiplicity khi xuất kết quả

Danh sách 2,2,2,3,3 phải gộp thành 2^3×3^2, không phải chỉ thành tập {2,3} rồi quên số lần xuất hiện.

Các đại lượng thường khai thác tiếp từ phân tích:

~~~text
số ước = ∏(ei+1)
tổng ước = ∏(1+pi+...+pi^ei)
gcd/lcm = lấy min/max số mũ theo từng nguyên tố
~~~

Tìm được thừa số trên miền 64 bit không tự làm các đáp án sau đó vừa uint64_t. Ví dụ tổng ước có thể lớn hơn n; cần xem đề yêu cầu số nguyên chính xác hay modulo.

Không tái dựng n để phân tích lần nữa. Kết quả (p,e) chính là dữ liệu đủ cho nhiều bước tiếp theo.

## 12. Các ca đối chiếu quan trọng

### 12.1. Kiểm tra nguyên tố

| n | Kết quả kỳ vọng | Vai trò |
|---:|---|---|
| 0 | Không nguyên tố | Hàm isPrime, ngoài miền factorize |
| 1 | Không nguyên tố | Trường hợp nhỏ |
| 2 | Nguyên tố | Số chẵn nguyên tố duy nhất |
| 3 | Nguyên tố | Nguyên tố nhỏ |
| 4 | Hợp số | Số chẵn hợp số |
| 13 | Nguyên tố | Có cơ sở cố định chia hết n |
| 49 | Hợp số | Bình phương nguyên tố |
| 97 | Nguyên tố | Nguyên tố không thuộc bộ lọc nhỏ |
| 341 | Hợp số | Fermat cơ sở 2 có thể bỏ sót |
| 561 | Hợp số | Số Carmichael |
| 2047 | Hợp số | Vượt qua Miller–Rabin riêng cơ sở 2 |
| 1000000007 | Nguyên tố | Giá trị lớn hơn miền ví dụ nhỏ |

Nếu chỉ kiểm tra các số composite có ước nhỏ, lớp lọc đầu hàm có thể che lỗi trong vòng Miller–Rabin. Nên có thêm các số tạo từ các nguyên tố lớn hơn mọi nguyên tố trong lớp lọc.

Với miền nhỏ, có thể dùng sàng làm oracle cho toàn bộ 0..M. Việc một vài số mẫu cho đúng không đủ để xác nhận bộ cơ sở hoặc nhân modulo.

### 12.2. Phân tích thừa số

| n | Phân tích kỳ vọng | Vai trò |
|---:|---|---|
| 1 | Tích rỗng | Dừng đệ quy |
| 64 | 2^6 | Nhiều lần cùng nguyên tố |
| 72 | 2^3×3^2 | Hai số mũ |
| 91 | 7×13 | Tích hai nguyên tố |
| 8051 | 83×97 | Hai thừa số ngoài lớp lọc nhỏ |
| 10201 | 101^2 | Bình phương nguyên tố ngoài lớp lọc |
| 1000000016000000063 | 1000000007×1000000009 | Hai nguyên tố lớn gần nhau |
| 9223372036854775808 | 2^63 | Vượt miền dương int64_t |
| 18446744073709551615 | 3×5×17×257×641×65537×6700417 | Biên trên uint64_t |

Các giá trị ở hai dòng cuối phải được đọc và giữ trong kiểu không dấu đúng miền. Dòng n=2^63 dễ phân tích vì toàn thừa số 2; nó kiểm tra miền dữ liệu, không đại diện cho nhóm Rho khó.

Dòng biên 2^64−1 có nhiều thừa số nhỏ. Muốn đo khả năng xử lý ca khó, vẫn cần nhóm tích hai nguyên tố lớn cân bằng.

### 12.3. Kiểm tra số học gần biên

Đặt:

~~~text
m=2^64-1
a=b=m-1
~~~

Vì a≡b≡−1 modulo m:

~~~text
mulMod(a,b,m)=1
~~~

Đây là ca phân biệt phép nhân mở rộng đúng với phép nhân 64 bit bị cuộn.

Kiểm tra phép cộng trong rhoStep:

~~~text
x=m-2, c=m-1
x^2 mod m = 4
(4+c) mod m = 3
~~~

Tổng 4+c vượt uint64_t, nên nếu chỉ sửa nhân mà chưa sửa cộng, có thể vẫn sai.

Với các giá trị nhỏ, đối chiếu mulMod với tích nguyên đủ nhỏ để tính trực tiếp. Với các giá trị lớn, dùng số nguyên nhiều chữ số trong một môi trường kiểm tra độc lập hoặc các đồng nhất thức có kết quả biết trước như trên.

### 12.4. Kiểm tra chính sách restart

Một lượt với x0,c cố định có thể trả g=n. Khi thử riêng lượt đó, điều cần kiểm tra là:

~~~text
không trả n như một ước thành công
không coi lượt thất bại là nguyên tố
có thể chuyển sang tham số mới
~~~

Với mã đầy đủ, ghi số lượt restart khi điều tra ca chạy chậm. Trên cùng n, chạy nhiều seed và xác minh kết quả cuối; thời gian có thể khác nhưng phân tích không được khác.

Nếu sau một ngân sách tự đặt mà chưa hoàn tất, báo rõ chưa hoàn tất. Không xuất các thừa số đã tìm được như thể chúng đã là phân tích đầy đủ của input.

Các ca trong bài là dữ liệu kỳ vọng để người học tự chạy; không phải báo cáo kết quả thực thi hoặc benchmark.

## 13. Lỗi thường gặp và biểu hiện khi chấm

| Lỗi | Biểu hiện có thể gặp | Cách xử lý |
|---|---|---|
| Đọc toàn miền uint64 bằng kiểu có dấu | Sai ngay với số >2^63−1 | Dùng kiểu đầu vào đúng miền |
| Tính n−1 trước khi loại n=0 | Underflow, logic vòng lặp sai | Xử lý n<2 đầu hàm |
| Không xử lý n chẵn | Tách d,s hoặc logic nguyên tố sai | Nhận 2, loại số chẵn lớn hơn 2 |
| Dùng chỉ cơ sở 2 | Hợp số như 2047 bị nhận nhầm | Dùng đủ bộ cơ sở đúng ngưỡng |
| Return true sau một cơ sở vượt qua | Bỏ qua mọi cơ sở còn lại | Chỉ kết luận true sau toàn bộ danh sách |
| Bỏ mọi cơ sở >=n | Thay đổi bộ kiểm tra đã có bảo đảm | Lấy cơ sở modulo n |
| Không bỏ cơ sở có a%n=0 | Có thể loại nhầm nguyên tố | Bỏ riêng vòng cơ sở đó |
| Coi x=1 ở lần bình phương sau là vượt qua | Bỏ sót căn 1 không tầm thường | Chỉ chấp nhận 1 ở hạng đầu hoặc n−1 trong dãy |
| Ép rộng sau phép nhân | Kết quả modulo sai ở biên | Ép trước phép nhân |
| Cộng mulMod(x,x,n)+c trong u64 | Sai dù nhân đã an toàn | Mở rộng tổng hoặc addMod |
| Dùng abs(x-y) với không dấu | Gcd tính trên hiệu sai | Lớn trừ nhỏ |
| Pollard Rho được gọi trực tiếp cho nguyên tố | Restart kéo dài mà không có phép tách | Kiểm tra nguyên tố trước |
| Nhận g=n làm ước | Đệ quy không giảm, có thể tràn stack | Chỉ nhận 1<g<n |
| Giữ nguyên seed và tham số mỗi lần restart | Lặp lại cùng lượt thất bại | Khởi tạo rng một lần, lấy giá trị tiếp theo |
| Mặc định d do Rho trả là nguyên tố | Kết quả còn composite | Phân tích tiếp cả hai nhánh |
| Chỉ lưu các nguyên tố khác nhau | Mất số mũ | Giữ số lần xuất hiện rồi gộp |
| Dừng vì hết ngân sách rồi báo nguyên tố | Sai về ý nghĩa toán học | Tách trạng thái chưa tìm được và nguyên tố |

Khi hệ thống chấm trả Wrong Answer, trước hết xem nhân/cộng modulo, logic nhiều cơ sở và số mũ trong kết quả. Khi Time Limit Exceeded, xem nhóm tích hai nguyên tố lớn, số restart và tổng số truy vấn. Khi đệ quy bất thường, kiểm tra điều kiện 1<d<n trước khi gọi hai nhánh.

Không đo tối ưu dựa trên n nguyên tố duy nhất rồi suy ra tốc độ phân tích mọi hợp số. Hai nhóm input thực hiện các phần việc khác nhau.

## 14. Hướng tối ưu sau khi hiểu bản Floyd

Bản Floyd trong bài dễ theo dõi nhưng gọi gcd mỗi vòng. Khi cần nhanh hơn, có thể tìm hiểu biến thể Brent và gom nhiều hiệu vào một tích modulo n, rồi gọi gcd theo khối.

Ý tưởng gom:

~~~text
q = ∏|x_i-y_i| mod n
g = gcd(q,n)
~~~

Nếu một hiệu có thừa số chung với n, tích có thể mang thừa số ấy và g phát hiện được. Nhờ đó giảm số lần gọi gcd.

Nhưng nếu g=n, cả khối có thể đã gom quá nhiều thông tin: các hiệu khác nhau có thể đóng góp các thừa số khác nhau của n, hoặc một hiệu bằng 0. Cần có cách quay lại khối và xét các hiệu riêng, hoặc restart theo thiết kế. Không chỉ thay gcd từng bước bằng gcd của tích rồi giữ nguyên mọi nhánh còn lại.

Các cải tiến khác:

- Loại một danh sách thừa số nhỏ trước khi gọi Rho nếu phân bố dữ liệu phù hợp.
- Lưu kết quả cho các input lặp lại.
- Giữ hàm số học modulo ngắn, đúng và dùng thống nhất.
- Đo số phép nhân, số gcd và số lượt thử trên nhóm dữ liệu đại diện.
- Kiểm tra số chính phương bằng căn nguyên đúng nếu một bài có rất nhiều bình phương lớn; không dựa vào sqrt số thực rồi kết luận ngay.

Những tối ưu ấy cần được đánh giá theo môi trường và dữ liệu thực tế. Không cần thay bản dễ hiểu bằng một bản phức tạp hơn nếu bản hiện tại đã đủ giới hạn của đề.

## 15. Bài tập tự luyện

Các bài độc lập; hãy viết lời giải trước khi đọc phần tự đối chiếu.

### Bài 1 — Theo dõi một cơ sở Miller–Rabin

Cho n=17, a=3:

1. Tách n−1=d×2^s.
2. Viết dãy các phần dư được xét.
3. Xác định vòng cơ sở có phát hiện hợp số không.

Sau đó làm tương tự với n=341, a=2 và giải thích sự khác biệt với chỉ kiểm tra Fermat.

### Bài 2 — Một cơ sở không đủ

Chứng minh 2047=23×89 vượt qua vòng Miller–Rabin cơ sở 2 bằng cách dùng 2^11≡1 modulo 2047. Có được kết luận 2047 nguyên tố không?

### Bài 3 — Tìm một ước từ dãy

Với n=91, x0=2, c=1 và f(x)=(x^2+c) mod n, thực hiện một vòng Floyd. Tính x,y,g và kiểm tra g có phải ước không tầm thường.

Thay c=89, giữ x0=2. Giải thích vì sao cần restart.

### Bài 4 — Rà soát số học

Đoạn sau có những chỗ nào chưa an toàn trên toàn miền uint64?

~~~cpp
u64 multiply(u64 a, u64 b, u64 n) {
    return a * b % n;
}

u64 f(u64 x, u64 c, u64 n) {
    return (multiply(x, x, n) + c) % n;
}

u64 diff(u64 x, u64 y) {
    return abs(x - y);
}
~~~

Viết lại bằng u128 hoặc các phép cộng modulo có chặn.

### Bài 5 — Một ước chưa phải phân tích hoàn toàn

Giả sử một bộ tìm ước trả d=15 cho n=105. Hãy mô tả các lời gọi tiếp theo và kết quả cuối. Điều gì sai nếu chỉ in 15 và 7?

### Bài 6 — Thiết kế bộ kiểm tra độc lập

Với 0<=n<=100 000:

- Dùng sàng hoặc thử chia làm oracle cho isPrime.
- Với 1<=n<=10 000, đối chiếu phân tích hoàn toàn với thử chia.
- Kiểm tra bằng chia dần rằng danh sách thừa số không thiếu hoặc thừa.

Nêu vì sao chỉ kiểm tra tích các thừa số trong uint64_t không đủ an toàn cho một bộ kiểm tra tổng quát.

### Bài 7 — Đọc phản hồi thời gian

Một cài đặt rất nhanh trên nhiều nguyên tố lớn nhưng chậm trên các tích p×q với p,q đều lớn gần nhau. Giải thích phần nào của chương trình bị chi phối và nêu hai thay đổi có thể điều tra.

Không được dùng “tăng số vòng Miller–Rabin” làm lời giải mặc định cho vấn đề này.

### Bài 8 — Phân biệt chưa hoàn tất và nguyên tố

Thiết kế giao diện cho một hàm phân tích có giới hạn tổng số vòng Rho. Mô tả dữ liệu trả về khi hoàn tất và khi hết ngân sách. Làm sao ngăn bên gọi dùng danh sách chưa đầy đủ để tính số ước?

Đây là bài thực hành thiết kế; mã chính của bài dùng restart đến khi tìm được phép tách, chưa cung cấp ngân sách tổng.

## 16. Tự đối chiếu

**Bài 1.**

~~~text
17-1=1×2^4
dãy: 3,9,13,16
~~~

Có 16=n−1, nên cơ sở 3 vượt qua, không chứng minh hợp số.

~~~text
341-1=85×2^2
dãy cần xét: 32,1
~~~

Không có 1 ở hạng đầu, không có 340 trong dãy, nên cơ sở 2 chứng minh hợp số. Trong khi đó Fermat chỉ nhìn 2^340≡1 và bỏ sót.

**Bài 2.**

~~~text
2047-1=1023×2
1023=11×93
2^1023 ≡ (2^11)^93 ≡ 1 (mod2047)
~~~

Cơ sở 2 vượt qua ngay. 2047 vẫn composite, nên cần các cơ sở khác trong một bộ có bảo đảm đúng miền.

**Bài 3.**

~~~text
c=1:
x=f(2)=5
y=f(f(2))=f(5)=26
g=gcd(21,91)=7
~~~

7 nằm giữa 1 và 91, chia hết 91, nên tách được 7 và 13.

~~~text
c=89:
f(2)=2
x=y=2
g=gcd(0,91)=91
~~~

Đây là lượt thất bại do tham số, không phải bằng chứng nguyên tố. Đổi tham số rồi thử lại.

**Bài 4.**

Phép nhân phải mở rộng trước khi tính; phép cộng sau multiply cũng phải mở rộng hoặc dùng addMod; hiệu phải là lớn trừ nhỏ. Tất cả hàm modulo yêu cầu n>0. Một cách viết đúng chính là mulMod, rhoStep và phép tính difference trong mã đầy đủ.

**Bài 5.**

~~~text
105 -> 15×7
15 -> 3×5
7,3,5 đều nguyên tố
kết quả sắp xếp: 3×5×7
~~~

In 15 và 7 chỉ cho một phép tách, chưa là phân tích thừa số nguyên tố.

**Bài 6.**

Dùng oracle nhỏ độc lập để so isPrime với kết quả sàng; dùng thử chia lấy cả số lần xuất hiện để so danh sách đã sắp xếp. Khi kiểm tra một danh sách, chia dần n bởi từng phần tử hợp lệ và yêu cầu phần dư cuối là 1.

Nhân trong uint64_t có thể tràn nếu danh sách sai hoặc thừa phần tử. Chính bộ kiểm tra cũng cần số học đúng; một tích bị cuộn có thể làm ca sai trông như đúng.

**Bài 7.**

Nguyên tố lớn chỉ cần Miller–Rabin, còn tích hai nguyên tố lớn phải qua tìm ước. Có thể điều tra số restart, tham số giới hạn mỗi lượt, chi phí gcd và biến thể Brent/gom gcd theo khối. Cũng xem lại tổng số truy vấn và khả năng cache các n lặp.

Tăng số vòng kiểm tra nguyên tố không tự giúp tìm thừa số nhanh hơn khi n đã được xác định là hợp số.

**Bài 8.**

Một giao diện phù hợp có trạng thái riêng như COMPLETE và BUDGET_EXHAUSTED. Chỉ COMPLETE mới cung cấp phân tích đã xác minh đủ cho n. Khi hết ngân sách, bên gọi phải biết còn một hoặc nhiều phần chưa tách; không được coi chúng là nguyên tố hoặc dùng số mũ hiện có như kết quả cuối.

Có thể giữ dữ liệu trung gian để tiếp tục, nhưng phải lưu cả phần chưa giải quyết và trạng thái rõ. Một vector thừa số đơn lẻ không mang đủ thông tin về việc đã hoàn tất hay chưa.

## 17. Tài liệu và cách áp dụng vào bài thi

- [CP-Algorithms — Primality tests](https://cp-algorithms.com/algebra/primality_tests.html): đối chiếu điều kiện một vòng Miller–Rabin, cách xử lý cơ sở và giới hạn của kiểm tra Fermat.
- [Bảng cơ sở Miller–Rabin theo miền](https://miller-rabin.appspot.com/): tra bộ cơ sở cùng miền bảo đảm; không tách danh sách cơ sở khỏi ngưỡng số mà nó áp dụng.
- [CP-Algorithms — Integer factorization](https://cp-algorithms.com/algebra/factorization.html): đọc thêm về Pollard Rho, Floyd và biến thể Brent.
- [GCC — 128-bit integers](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fint128.html): kiểm tra điều kiện hỗ trợ kiểu mở rộng dùng trong mã.

Khi gặp một đề mới, bắt đầu từ việc xác định miền n và loại kết quả cần trả: chỉ nguyên tố, một ước hay phân tích hoàn toàn. Sau đó chọn đúng công cụ, kiểm tra số học modulo và tính tổng chi phí trên toàn bộ truy vấn.

Với miền uint64, có thể giữ Miller–Rabin xác định bằng bộ cơ sở đã nêu, dùng Pollard Rho với restart cho các hợp số, rồi xác minh danh sách bằng các bất biến chia hết và nguyên tố. Các ca nhỏ giúp tìm lỗi logic; các ca sát biên và tích hai nguyên tố lớn giúp đánh giá phần mà ví dụ nhỏ không thể hiện.
