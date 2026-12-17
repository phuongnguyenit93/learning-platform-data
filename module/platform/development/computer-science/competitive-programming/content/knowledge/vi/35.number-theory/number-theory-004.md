# Đếm ước, tính tổng ước và khai thác biểu diễn thừa số

Một số nguyên có thể có rất nhiều ước, nhưng phân tích thừa số nguyên tố của nó thường gọn. Khi viết n thành tích các lũy thừa nguyên tố, mỗi ước tương ứng với một cách chọn số mũ. Từ đó, đếm ước trở thành nhân số lựa chọn, còn tổng ước trở thành tích các tổng lũy thừa.

Trong lập trình thi đấu, cần phân biệt hai phần công việc: **tìm phân tích thừa số** và **khai thác phân tích đã có**. Các công thức sau khi có thừa số rất nhanh, nhưng thử chia để tìm thừa số có thể là phần chi phối thời gian. Ngoài ra, tổng cấp số nhân viết dưới dạng phân số không cho phép chia modulo một cách tùy ý.

Bài học dùng ước dương và n >= 1. Cài đặt chính tính kết quả nguyên chính xác cho n <= 10^12; phần sau xử lý số được cho trực tiếp bằng các cặp nguyên tố–số mũ và tính modulo.

## 1. Định nghĩa và miền bài toán

Một số nguyên dương d là ước của n khi n chia hết cho d:

~~~text
n % d = 0
~~~

Ký hiệu:

~~~text
τ(n): số ước dương của n
σ(n): tổng các ước dương của n
~~~

Ví dụ n = 12:

~~~text
ước: 1, 2, 3, 4, 6, 12
τ(12) = 6
σ(12) = 28
~~~

Cả 1 và n đều được tính. “Ước thực sự” hoặc proper divisor trong nhiều đề là các ước dương khác n; khi đó:

~~~text
số ước khác n = τ(n) - 1
tổng ước khác n = σ(n) - n
~~~

Nếu đề còn bỏ cả 1, cần xử lý riêng n = 1 thay vì trừ 2 máy móc từ mọi đáp án.

### 1.1. Số 1

Phân tích thừa số nguyên tố của 1 là tích rỗng. Nó có đúng một ước dương là 1:

~~~text
τ(1) = 1
σ(1) = 1
~~~

Các biến tích trong cài đặt phải khởi tạo bằng 1. Nếu khởi tạo bằng 0, n = 1 và mọi tích tiếp theo đều sai.

### 1.2. Số 0 và số âm

Mọi số dương đều chia hết 0, nên 0 có vô hạn ước dương theo định nghĩa chia hết. Không đưa 0 vào cùng hàm đếm hữu hạn của bài.

Nếu input có n âm và đề chỉ hỏi các ước dương, thường xét |n|. Tuy nhiên, giá trị âm nhỏ nhất của kiểu có dấu có thể không có trị tuyệt đối biểu diễn được trong cùng kiểu. Cài đặt mẫu chỉ nhận n dương để giao diện và các chặn số học rõ.

Nếu đề hỏi cả ước âm, mỗi ước dương đi cùng một ước âm; số lượng và tổng khi ấy khác. Đừng tự nhân đôi khi đề nói ước dương.

## 2. Biểu diễn thừa số và lựa chọn số mũ

Với n > 1, phân tích duy nhất có dạng:

~~~text
n = p1^e1 × p2^e2 × ... × pr^er
~~~

trong đó các pi là nguyên tố **khác nhau**, ei >= 1.

Mọi ước dương d của n có dạng duy nhất:

~~~text
d = p1^a1 × p2^a2 × ... × pr^ar
0 <= ai <= ei
~~~

Nếu một ước có một nguyên tố ngoài danh sách, hoặc có số mũ lớn hơn ei, nó không thể chia n. Ngược lại, mỗi lựa chọn số mũ trong khoảng đều tạo một ước, vì phần còn lại có các số mũ ei−ai không âm.

Hai lựa chọn số mũ khác nhau tạo hai số khác nhau nhờ tính duy nhất của phân tích thừa số. Đây là lý do các công thức không đếm trùng.

### 2.1. Ví dụ n = 72

~~~text
72 = 2^3 × 3^2
~~~

Một ước được chọn bởi:

~~~text
số mũ của 2: 0,1,2,3
số mũ của 3: 0,1,2
~~~

Bảng mọi tích:

| Lũy thừa của 2 | Nhân 1 | Nhân 3 | Nhân 9 |
|---:|---:|---:|---:|
| 1 | 1 | 3 | 9 |
| 2 | 2 | 6 | 18 |
| 4 | 4 | 12 | 36 |
| 8 | 8 | 24 | 72 |

Có 4×3 = 12 ô, mỗi ô là một ước. Bảng không theo thứ tự tăng toàn cục; thứ tự không ảnh hưởng số lượng hoặc tổng.

### 2.2. Các cặp đầu vào phải là phân tích chuẩn

Danh sách:

~~~text
(2,1), (2,2), (3,1)
~~~

không có các cơ số khác nhau. Nó biểu diễn 24 nếu gộp số mũ của 2 thành 3, nhưng áp thẳng tích (e+1) cho ba dòng cho 2×3×2 = 12, sai với τ(24)=8.

Cần gộp cùng nguyên tố trước khi dùng công thức. Nếu cộng các số mũ lớn, kiểm tra kiểu số của tổng.

Cơ số cũng phải thực sự là nguyên tố. Với một dòng (4,2) biểu diễn 16, lấy e+1=3 bỏ sót các ước 2 và 8. Phân tích chuẩn là 2^4, có 5 ước.

Khi đề bảo đảm các pi nguyên tố khác nhau, dùng bảo đảm ấy. Không kiểm tra hay phân tích lại mọi pi nếu không cần, nhưng phải ghi rõ đó là tiền điều kiện.

## 3. Công thức đếm ước

Mỗi ai có ei+1 lựa chọn, độc lập với các số mũ khác:

~~~text
τ(n) = (e1+1)(e2+1)...(er+1)
~~~

Với 72 = 2^3×3^2:

~~~text
τ(72) = 4×3 = 12
~~~

Với 360 = 2^3×3^2×5:

~~~text
τ(360) = 4×3×2 = 24
~~~

Không nhân các ei thay vì ei+1. Số mũ 0 tạo lựa chọn không dùng nguyên tố ấy và cần được tính, trong đó mọi số mũ bằng 0 tạo ước 1.

Công thức số ước và tổng ước theo phân tích nguyên tố được trình bày trong [CP-Algorithms — Number of divisors / sum of divisors](https://cp-algorithms.com/algebra/divisors.html).

### 3.1. Nguyên tố và lũy thừa nguyên tố

Nếu p nguyên tố:

~~~text
τ(p) = 2
~~~

hai ước là 1,p. Nếu n=p^e:

~~~text
τ(n) = e+1
~~~

Ví dụ 64=2^6 có 7 ước: 1,2,4,8,16,32,64.

Các tính chất này cũng là ca đối chiếu đơn giản cho việc đếm số mũ trong vòng chia.

### 3.2. Khi nào số ước lẻ?

Tích các ei+1 lẻ khi và chỉ khi mọi ei chẵn. Đó chính là điều kiện n là số chính phương.

~~~text
τ(n) lẻ <=> n là số chính phương
~~~

Có thể hiểu bằng ghép cặp ước d với n/d: chỉ khi d=n/d thì một ước không có bạn khác, tức d^2=n.

n=1 cũng là chính phương và τ(1)=1 lẻ, nên không phải ngoại lệ bị loại khỏi tính chất.

## 4. Công thức tổng ước

Khai triển tích:

~~~text
σ(n) =
(1+p1+...+p1^e1)
× (1+p2+...+p2^e2)
× ...
× (1+pr+...+pr^er)
~~~

Mỗi hạng của khai triển chọn đúng một lũy thừa từ mỗi ngoặc, nên bằng một ước. Mỗi bộ số mũ xuất hiện một lần.

Với 72:

~~~text
σ(72) = (1+2+4+8)(1+3+9)
      = 15×13
      = 195
~~~

Với 360:

~~~text
σ(360) = 15×13×6 = 1170
~~~

Lập luận mở rộng từ lựa chọn số mũ sang tổng cũng được minh họa trong [ghi chú lý thuyết số UCF](https://www.cs.ucf.edu/~dmarino/progcontests/cop4516/notes/COP4516-NumTheory.pdf).

### 4.1. Dạng cấp số nhân

Với p>=2:

~~~text
1+p+...+p^e = (p^(e+1)-1)/(p-1)
~~~

Đây là phép chia **chính xác trong số nguyên**. Nhân tổng với p rồi trừ tổng ban đầu làm các hạng ở giữa triệt tiêu, còn p^(e+1)−1.

Dạng phân số tiện cho chứng minh, nhưng không nhất thiết là cách cài tốt nhất:

- p^(e+1) có thể lớn hơn nhiều p^e.
- Cần tính lũy thừa nguyên chính xác, không dùng pow số thực.
- Khi tính modulo, mẫu p−1 có thể không khả nghịch.

Có thể cộng dần 1,p,...,p^e khi e nhỏ, hoặc dùng ghép cặp lũy thừa–tổng trong O(log e) mà không chia khi e lớn.

### 4.2. Không dùng pow số thực cho số nguyên chính xác

Một phép như:

~~~text
pow(p,e+1)
~~~

trong nhiều môi trường là hàm số thực. Việc ép kết quả sang số nguyên không bảo đảm đúng từng đơn vị khi giá trị lớn.

Nếu mọi giá trị cần tính vừa kiểu, nhân nguyên với chặn rõ. Nếu vượt, dùng số nguyên nhiều chữ số hoặc tính trực tiếp modulo theo yêu cầu.

### 4.3. σ(n) có thể lớn hơn n

n vừa kiểu không tự chứng minh σ(n) vừa kiểu. Chẳng hạn σ(12)=28>12.

Với cài đặt n<=10^12, có một chặn đơn giản đủ an toàn:

~~~text
τ(n) <= 2 floor(sqrt(n)) <= 2 000 000
σ(n) <= n×τ(n) <= 2×10^18
~~~

Mỗi ước <=n và các ước ghép theo cặp qua căn bậc hai. Chặn này khá thô nhưng vẫn vừa int64 có dấu thông dụng, và cũng vừa uint64.

Không dùng chặn ấy nguyên xi nếu tăng n tới 10^18. Phải xét kiểu của từng tổng và tích trung gian.

## 5. Có thừa số sẵn khác với phải phân tích n

### 5.1. Khi đã có các cặp (p,e)

Tính τ cần O(r) phép nhân. Tính σ bằng cộng lũy thừa trực tiếp cần O(Σei) phép nhân/cộng.

Với số mũ tới 10^18, không thể lặp ei lần; dùng O(log(ei+1)) cho mỗi tổng cấp số nhân như phần sau.

Nếu đáp án nguyên quá lớn để in hoặc lưu, cần xem đề yêu cầu modulo, biểu diễn gọn hay số nguyên đầy đủ. Không dựng n trước chỉ để phân tích lại nó.

### 5.2. Thử chia một số n vừa phải

Duyệt d từ 2 và chia hết mọi bản sao của d. Sau mỗi lần loại thừa số, phần dư x giảm; chỉ cần tiếp tục khi:

~~~text
d <= x/d
~~~

Điều kiện tránh biểu thức d*d tràn và tương đương d^2<=x khi d,x dương.

Nếu sau vòng lặp x>1, x là một nguyên tố còn lại, số mũ 1. Nếu x hợp số, nó có ước nguyên tố <=sqrt(x), mâu thuẫn việc không còn ước cần thử.

Không quên thừa số dư; n nguyên tố là ca dễ phát hiện lỗi ấy.

### 5.3. Chọn theo nhiều truy vấn

| Dữ liệu | Phương án xem xét |
|---|---|
| Ít n, cỡ tới 10^12 | Thử chia, có thể bỏ số chẵn sau 2 |
| Nhiều n bị chặn bởi M vừa phải | Sàng SPF rồi phân tích từng n |
| Cần τ,σ cho mọi số <=M | Sàng theo bội hoặc sàng có truy hồi |
| Có sẵn phân tích nguyên tố | Dùng trực tiếp cặp p,e |
| n bất kỳ gần 64 bit | Cần đánh giá thuật toán phân tích mạnh hơn |

Một số nguyên tố lớn làm thử chia gần sqrt(n) vị trí. Việc công thức τ,σ ngắn không làm bước phân tích ấy tự nhanh. Phương pháp thử chia và tối ưu bằng danh sách nguyên tố được trình bày trong [CP-Algorithms — Integer factorization](https://cp-algorithms.com/algebra/factorization.html).

## 6. C++17: phân tích và tính τ,σ chính xác

### 6.1. Đề mẫu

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
1 <= q <= 20
1 <= ni <= 10^12
~~~

Với mỗi n, in τ(n) và σ(n) nguyên chính xác. Chặn q nhỏ được chọn cho cách thử chia của mẫu; không coi đây là lời giải cho q=100 000 số cỡ 10^12.

### 6.2. Mã nguồn

~~~cpp
#include <cstdint>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

using u64 = uint64_t;

vector<pair<u64, int>> factorize(u64 n) {
    vector<pair<u64, int>> factors;

    for (u64 p = 2; p <= n / p;
         p = (p == 2 ? 3 : p + 2)) {
        if (n % p != 0) {
            continue;
        }

        int exponent = 0;
        do {
            n /= p;
            ++exponent;
        } while (n % p == 0);

        factors.push_back({p, exponent});
    }

    if (n > 1) {
        factors.push_back({n, 1});
    }

    return factors;
}

pair<u64, u64> divisorStats(
    const vector<pair<u64, int>>& factors
) {
    u64 divisorCount = 1;
    u64 divisorSum = 1;

    for (auto [prime, exponent] : factors) {
        divisorCount *= u64(exponent + 1);

        u64 power = 1;
        u64 geometricSum = 1;

        for (int i = 0; i < exponent; ++i) {
            power *= prime;
            geometricSum += power;
        }

        divisorSum *= geometricSum;
    }

    return {divisorCount, divisorSum};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    if (!(cin >> q)) {
        return 0;
    }

    while (q-- > 0) {
        u64 n;
        cin >> n;

        auto factors = factorize(n);
        auto [count, sum] = divisorStats(factors);

        cout << count << ' ' << sum << '\n';
    }
}
~~~

Input:

~~~text
5
1
12
36
72
360
~~~

Output kỳ vọng:

~~~text
1 1
6 28
9 91
12 195
24 1170
~~~

### 6.3. Chặn và độ phức tạp của code

Mỗi truy vấn thử chia O(sqrt(n)) xấu nhất, bỏ các số chẵn sau 2. Các phép chia loại thừa số và tính lũy thừa không nhiều hơn O(log n) lần theo số mũ, vì mỗi thừa số >=2.

Các power được nhân đúng tới p^e, là ước của n gốc. Code không nhân dư thêm thành p^(e+1) sau lần dùng cuối. geometricSum và tích các geometricSum không vượt kết quả σ(n), nằm trong chặn của miền mẫu.

Bộ nhớ factors là O(r), r là số nguyên tố khác nhau. Không dùng vector kích thước n và không liệt kê mọi ước chỉ để lấy số lượng/tổng.

Khi n=1, factors rỗng; hai tích khởi tạo 1 cho đúng kết quả. n=0 không thuộc tiền điều kiện: vòng chia và công thức không được dùng cho nó.

Các output là kết quả kỳ vọng cho người học tự kiểm thử. Bài học không khẳng định đã biên dịch hoặc chạy chương trình.


## 7. Tính chất nhân và giới hạn của nó

Hai hàm τ và σ là hàm nhân theo nghĩa sau:

~~~text
nếu gcd(a,b)=1:
τ(ab) = τ(a)τ(b)
σ(ab) = σ(a)σ(b)
~~~

Khi a và b nguyên tố cùng nhau, tập nguyên tố trong hai phân tích không giao nhau. Một ước của ab được tách duy nhất thành tích một ước của a và một ước của b. Đếm các cặp cho công thức τ; cộng các tích cho công thức σ.

Ví dụ a=8, b=9:

~~~text
gcd(8,9)=1
τ(72)=τ(8)τ(9)=4×3=12
σ(72)=σ(8)σ(9)=15×13=195
~~~

Điều kiện gcd=1 không thể bỏ:

~~~text
a=b=2
τ(4)=3, nhưng τ(2)τ(2)=4
σ(4)=7, nhưng σ(2)σ(2)=9
~~~

Hai số cùng chứa một nguyên tố thì các số mũ phải **cộng lại trước**. Chẳng hạn với p^u và p^v:

~~~text
τ(p^(u+v)) = u+v+1
~~~

không phải (u+1)(v+1). Đây cũng là lý do phải gộp các dòng cùng nguyên tố trong đầu vào.

## 8. Tính modulo khi n chỉ được cho bằng thừa số

Một số được cho bởi hàng nghìn cặp (p,e) có thể không chứa được trong bất kỳ kiểu số máy thông dụng nào. Tuy vậy, nếu đề chỉ yêu cầu τ(n) mod m và σ(n) mod m, không cần dựng n.

### 8.1. Số ước modulo m

Chỉ cần nhân lần lượt:

~~~text
count = 1 mod m
với mỗi số mũ e:
    count = count × ((e+1) mod m) mod m
~~~

Cần bảo đảm e+1 được tính trong kiểu đủ lớn trước khi lấy modulo. Nếu e đã bằng giá trị lớn nhất của kiểu, phép cộng 1 tràn trước cả bước chia dư.

Tích hai phần dư cũng có thể tràn. Code dưới đây chọn m<=10^9, nên tích hai phần dư nhỏ hơn 10^18 và vừa uint64_t. Khi m gần giới hạn 64 bit, cần phép nhân modulo phù hợp thay vì giữ nguyên phép nhân này.

### 8.2. Vì sao không chia dư của tử cho dư của mẫu?

Xét p=3, e=2, m=8:

~~~text
1+3+9 = 13 ≡ 5 (mod 8)
(3^3-1)/(3-1) = 26/2 = 13 trong số nguyên
~~~

Nhưng 26 mod 8 = 2, rồi lấy 2/2 = 1 không cho đáp án 5.

Muốn thay phép chia cho p−1 bằng nhân nghịch đảo modulo, phải có gcd(p−1,m)=1. Nghịch đảo modulo tồn tại đúng khi hai số nguyên tố cùng nhau; xem [CP-Algorithms — Modular inverse](https://cp-algorithms.com/algebra/module-inverse.html).

Ngay cả m nguyên tố cũng có thể có p−1 chia hết cho m. Ví dụ p=3, m=2. Không được mặc định mẫu luôn khả nghịch chỉ vì modulus nguyên tố.

Hai trường hợp có thể đọc trực tiếp:

~~~text
p ≡ 0 (mod m): 1+p+...+p^e ≡ 1 (mod m)
p ≡ 1 (mod m): 1+p+...+p^e ≡ e+1 (mod m)
~~~

Các biểu thức đều được lấy modulo m; với m=1, mọi phần dư là 0. Có thể xử lý riêng các trường hợp trên, nhưng phương pháp ghép khối dưới đây đã bao quát chúng.

### 8.3. Ghép khối lũy thừa–tổng, không dùng phép chia

Với độ dài k, định nghĩa một khối:

~~~text
P(k) = p^k mod m
S(k) = (1+p+...+p^(k-1)) mod m
~~~

S(0)=0 là tổng rỗng, P(0)=1 mod m.

Nối khối dài a với khối dài b:

~~~text
P(a+b) = P(a)P(b) mod m
S(a+b) = S(a) + P(a)S(b) mod m
~~~

Lý do là b hạng sau bắt đầu ở p^a:

~~~text
1+...+p^(a+b-1)
= (1+...+p^(a-1))
  + p^a(1+...+p^(b-1))
~~~

Biểu diễn khối bằng cặp (P,S). Phép nối:

~~~text
(P1,S1) nối (P2,S2)
= (P1×P2, S1+P1×S2) modulo m
~~~

Khối rỗng là (1 mod m,0); khối một hạng là (p mod m,1 mod m). Nối khối với chính nó nhân đôi độ dài. Duyệt các bit của k giống lũy thừa nhị phân: bit nào bật thì nối khối hiện tại vào kết quả, rồi nhân đôi khối.

Để tính 1+p+...+p^e, truyền **độ dài e+1**, không phải e.

Ví dụ p=3, m=8:

~~~text
khối dài 1: (3,1)
khối dài 2: (3×3,1+3×1) mod 8 = (1,4)
khối dài 3: nối dài 1 và dài 2
            = (3×1,1+3×4) mod 8 = (3,5)
~~~

Thành phần tổng là 5, đúng với 13 mod 8. Không cần nghịch đảo của 2.

### 8.4. C++17 cho đầu vào là phân tích nguyên tố

Đây là chương trình riêng với định dạng khác mục 6:

~~~text
r m
p1 e1
p2 e2
...
pr er
~~~

Tiền điều kiện:

~~~text
0 <= r <= 100 000
1 <= m <= 10^9
2 <= pi <= 10^18, các pi là nguyên tố khác nhau
1 <= ei <= 10^18
~~~

r=0 biểu diễn n=1. Với chặn số mũ này, ei+1<=10^18+1 vẫn vừa uint64_t. Chương trình tin bảo đảm nguyên tố khác nhau từ đề; nó không kiểm tra tính nguyên tố hoặc gộp dòng.

~~~cpp
#include <cstdint>
#include <iostream>
using namespace std;

using u64 = uint64_t;

struct Block {
    u64 power;
    u64 sum;
};

Block concatenate(Block left, Block right, u64 mod) {
    return {
        left.power * right.power % mod,
        (left.sum + left.power * right.sum % mod) % mod
    };
}

Block powerAndSum(u64 base, u64 length, u64 mod) {
    Block result{1 % mod, 0};
    Block block{base % mod, 1 % mod};

    while (length > 0) {
        if (length & 1) {
            result = concatenate(result, block, mod);
        }

        block = concatenate(block, block, mod);
        length >>= 1;
    }

    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int r;
    u64 mod;
    if (!(cin >> r >> mod)) {
        return 0;
    }

    u64 divisorCount = 1 % mod;
    u64 divisorSum = 1 % mod;

    for (int i = 0; i < r; ++i) {
        u64 prime, exponent;
        cin >> prime >> exponent;

        u64 terms = exponent + 1;

        divisorCount =
            divisorCount * (terms % mod) % mod;

        Block geometric = powerAndSum(prime, terms, mod);
        divisorSum =
            divisorSum * geometric.sum % mod;
    }

    cout << divisorCount << ' ' << divisorSum << '\n';
}
~~~

Input:

~~~text
2 8
2 2
3 1
~~~

n=2^2×3=12, có 6 ước, tổng 28. Output kỳ vọng:

~~~text
6 4
~~~

Trường hợp r=0, m=7:

~~~text
0 7
~~~

cho output kỳ vọng:

~~~text
1 1
~~~

Nếu m=1, output là 0 0 với mọi n hợp lệ. Không gọi %0: m=0 bị loại ngay trong tiền điều kiện.

Mỗi phép nhân trong concatenate có hai toán hạng đã lấy modulo, đều <10^9. Biểu thức tổng cộng hai phần dư, nhỏ hơn 2×10^9. Vì thế các phép tính trung gian của miền mẫu vừa uint64_t.

Thời gian là O(r+Σlog(ei+1)) với số học 64 bit; bộ nhớ phụ O(1) vì đọc và xử lý từng dòng. Đáp án được lấy modulo liên tục, không cần số nguyên lớn.

Không giảm ei modulo m trước khi tính tổng cấp số nhân: số lượng hạng không có chu kỳ m nói chung. Nếu áp dụng một định lý giảm số mũ, phải thỏa đầy đủ điều kiện của định lý và xét riêng cơ số không nguyên tố cùng nhau với modulus.

## 9. Liệt kê ước từ phân tích nguyên tố

Đếm và tính tổng không cần liệt kê, nhưng các bài chọn ước tối ưu, duyệt trạng thái là ước của n hoặc tìm ước thứ k có thể cần danh sách.

Bắt đầu với danh sách chỉ có 1. Khi thêm p^e, nhân **các ước cũ** với p,p^2,...,p^e.

Ví dụ n=12=2^2×3:

~~~text
ban đầu:       [1]
sau 2^2:       [1,2,4]
thêm ×3:       [3,6,12]
kết quả:       [1,2,4,3,6,12]
sắp xếp:       [1,2,3,4,6,12]
~~~

Các phần tử mới thêm không được trở thành “ước cũ” trong cùng lượt p; nếu không, sẽ tiếp tục nhân thêm p và tạo số mũ vượt e.

### 9.1. Hàm C++17

Dùng cùng kiểu factors và tiền điều kiện n<=10^12 như mục 6:

~~~cpp
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <utility>
#include <vector>
using namespace std;

using u64 = uint64_t;

vector<u64> enumerateDivisors(
    const vector<pair<u64, int>>& factors
) {
    vector<u64> divisors{1};

    for (auto [prime, exponent] : factors) {
        size_t oldSize = divisors.size();
        u64 power = 1;

        for (int a = 1; a <= exponent; ++a) {
            power *= prime;

            for (size_t j = 0; j < oldSize; ++j) {
                divisors.push_back(divisors[j] * power);
            }
        }
    }

    sort(divisors.begin(), divisors.end());
    return divisors;
}
~~~

oldSize được chốt một lần trước khi thêm mọi lũy thừa của prime. Các cơ số nguyên tố khác nhau bảo đảm không sinh trùng; không cần dùng set để che lỗi.

Mỗi tích divisors[j]×power là một ước của n, nên không vượt n trong miền hợp lệ. Điều này phụ thuộc việc factors thực sự là phân tích của số n vừa kiểu. Nếu đầu vào chỉ biểu diễn một n rất lớn như mục 8, không được tái dùng hàm này với uint64_t mà không xét chặn.

Nếu t=τ(n), có t−1 phần tử được thêm vào sau phần tử 1. Tổng số lần cập nhật power là Σei<=t−1 khi n>1. Vì thế phần sinh danh sách dùng O(t) phép toán với kiểu cố định, sau đó sắp xếp O(t log t). Bộ nhớ O(t), chưa tính danh sách thừa số. Nếu không cần thứ tự, bỏ sort.

Trước khi liệt kê, cần đánh giá t và giới hạn output/bộ nhớ. Có công thức đếm nhanh không có nghĩa có thể in mọi ước nhanh hơn số lượng phần tử phải in.

## 10. Nhiều truy vấn: sàng theo giới hạn chung

### 10.1. Dùng SPF cho nhiều n<=M

SPF[x] lưu thừa số nguyên tố nhỏ nhất của x, với x>=2. Sau khi tiền xử lý, phân tích từng n bằng cách lấy p=SPF[n], chia hết p để đếm số mũ, rồi tiếp tục phần dư.

Một sàng SPF theo kiểu Eratosthenes thường có thời gian tiền xử lý O(M log log M), bộ nhớ O(M); phân tích một truy vấn cần O(log n) phép chia theo chặn số thừa số có lặp. Cần chọn một cách dựng SPF đúng và dùng thống nhất với các chặn của nó.

Nếu n rất nhỏ nhưng có rất nhiều truy vấn, chi phí dựng bảng được chia cho cả bộ truy vấn. Nếu chỉ có một n gần 10^12, không thể cấp một mảng tới n chỉ để có SPF.

### 10.2. Tính τ và σ cho mọi số tới M

Một cách dễ chứng minh là đi theo từng ước d và cập nhật các bội:

~~~text
count[1..M] = 0
sum[1..M] = 0

for d = 1..M:
    for x = d,2d,3d,... <=M:
        count[x] += 1
        sum[x] += d
~~~

Với một x, vòng ngoài chạm x đúng khi d|x, nên count[x]=τ(x), sum[x]=σ(x).

Số lần cập nhật:

~~~text
floor(M/1)+floor(M/2)+...+floor(M/M) = O(M log M)
~~~

Bộ nhớ O(M). Kiểu của sum[x] phải được chọn theo giới hạn M; kiểu của biến x và phép tăng x+=d cũng phải không tràn trong vòng lặp.

Nếu truy vấn là tổng các giá trị σ trong đoạn, có thể xây prefix từ bảng:

~~~text
prefix[x] = σ(1)+σ(2)+...+σ(x)
~~~

prefix có thể lớn hơn nhiều từng σ(x), cần một chặn riêng hoặc lấy modulo theo đề. Với M quá lớn để tạo bảng, cần thuật toán khác.

### 10.3. Đọc đúng đại lượng đề yêu cầu

Ba yêu cầu sau khác nhau:

~~~text
σ(n)                     tổng ước của riêng n
Σ từ x=1 tới n của σ(x)   tổng hàm σ trên cả khoảng
Σ các d|n thỏa điều kiện d tổng một tập con của các ước
~~~

Không áp công thức tích cho σ(n) rồi kết luận đã giải tổng trên cả khoảng. Tương tự, nếu chỉ cần đếm ước chẵn, các số mũ được phép chọn đã thay đổi; cần mô hình lại các lựa chọn.


## 11. Khai thác số mũ để giải các biến thể

Khi điều kiện của đề liên quan đến chia hết, chính phương, gcd hoặc lcm, hãy dịch nó thành điều kiện trên từng số mũ trước khi nghĩ đến vòng lặp qua các ước.

### 11.1. Các ước là số chính phương

Một ước là chính phương khi mọi số mũ của nó chẵn. Với nguyên tố có số mũ e trong n, các lựa chọn hợp lệ là:

~~~text
0,2,4,...,2 floor(e/2)
~~~

Có floor(e/2)+1 lựa chọn. Do đó:

~~~text
số ước chính phương = ∏(floor(ei/2)+1)
~~~

Ví dụ 72=2^3×3^2 có 2×2=4 ước chính phương:

~~~text
1,4,9,36
~~~

Nếu cần tổng các ước chính phương, mỗi ngoặc chỉ giữ các lũy thừa chẵn:

~~~text
tổng ước chính phương
= ∏(1+pi^2+pi^4+...+pi^(2 floor(ei/2)))
~~~

Đó là tổng cấp số nhân với cơ số pi^2. Khi tính modulo, tính pi^2 mod m bằng phép nhân đủ rộng; khi tính chính xác, vẫn xét tràn trung gian.

Tổng quát, với k nguyên dương, số ước là lũy thừa bậc k của một số nguyên dương là:

~~~text
∏(floor(ei/k)+1)
~~~

Không dùng công thức này cho k=0.

### 11.2. Các ước không chứa bình phương nguyên tố

Một số square-free là số không chia hết cho bình phương của bất kỳ nguyên tố nào. Với một ước của n, mỗi số mũ chỉ được chọn 0 hoặc 1:

~~~text
số ước square-free = 2^r
tổng ước square-free = ∏(1+pi)
~~~

Số 1 được tính là square-free. Với 72, các ước này là 1,2,3,6; số lượng 4, tổng 12.

Cần phân biệt “ước là số chính phương” và “ước square-free”. Hai điều kiện tạo các tập số mũ khác nhau.

### 11.3. Ước phải là bội của a

Với a nguyên dương:

- Nếu a không chia n, không có ước d của n nào là bội của a.
- Nếu a|n, viết d=a×t. Khi đó d|n tương đương t|(n/a).

Suy ra khi a|n:

~~~text
số ước d|n có a|d = τ(n/a)
tổng các ước ấy = a×σ(n/a)
~~~

Ví dụ n=360, a=12:

~~~text
n/a=30
τ(30)=8
σ(30)=(1+2)(1+3)(1+5)=72

số ước cần tìm = 8
tổng = 12×72 = 864
~~~

Không cần a nguyên tố cùng nhau với n/a; đây là phép tương ứng d=a×t, không phải ứng dụng tính chất nhân của σ.

Nếu input cho bằng số mũ, kiểm tra mọi số mũ của a không vượt số mũ tương ứng trong n, rồi lấy hiệu để biểu diễn n/a. Nếu a có nguyên tố ngoài n, kết quả là không có.

### 11.4. Ước chung và điều kiện nguyên tố cùng nhau

Các số chia cả n và b chính là các ước của gcd(n,b):

~~~text
số ước chung dương = τ(gcd(n,b))
tổng ước chung dương = σ(gcd(n,b))
~~~

Về số mũ:

~~~text
v_p(gcd(n,b)) = min(v_p(n),v_p(b))
v_p(lcm(n,b)) = max(v_p(n),v_p(b))
~~~

v_p(x) là số mũ của nguyên tố p trong x; nguyên tố không xuất hiện có số mũ 0.

Nếu cần các d|n thỏa gcd(d,b)=1, mọi nguyên tố chia b phải có số mũ 0 trong d. Các nguyên tố của n không chia b vẫn được chọn tự do. Vì vậy chỉ giữ các ngoặc tương ứng p không chia b trong công thức τ và σ.

Ví dụ n=72, b=6: chỉ có d=1. Với b=5, mọi ước của 72 đều hợp lệ. Nếu cần gcd(d,b) bằng một giá trị cụ thể khác 1, viết điều kiện min(a_p,v_p(b)) theo từng nguyên tố; không suy diễn bằng cách chia đáp án tổng quát cho một hằng số.

### 11.5. Đếm ước của n^k mà không dựng n^k

Với k>=0:

~~~text
n^k = ∏pi^(k ei)
τ(n^k) = ∏(k ei+1)
σ(n^k) = ∏(1+pi+...+pi^(k ei))
~~~

Ví dụ n=12=2^2×3, k=3:

~~~text
12^3=2^6×3^3
τ(12^3)=7×4=28
σ(12^3)=(1+2+...+64)(1+3+9+27)
        =127×40
        =5080
~~~

k=0 cho n^0=1 và hai kết quả đều 1.

Nếu k×ei có thể tràn, không được nhân trong kiểu cũ rồi mới ép rộng. Để chỉ tính τ modulo m, có thể tính k×ei+1 modulo m bằng phép nhân modulo phù hợp. Nhưng khi gọi hàm tổng cấp số nhân, độ dài k×ei+1 vẫn phải được biểu diễn và xử lý đúng; không tự thay độ dài bằng phần dư modulo m.

### 11.6. Đếm ước của n! bằng số mũ nguyên tố

Không tính n! trước. Với mỗi nguyên tố p<=n, số mũ của p trong n! là:

~~~text
E_p = floor(n/p)+floor(n/p^2)+floor(n/p^3)+...
~~~

Các bội của p đóng góp ít nhất một p; bội của p^2 đóng góp thêm một p; tiếp tục tương tự. Tổng hữu hạn khi thương bằng 0.

Có thể tính bằng chia liên tiếp để tránh dựng p^j:

~~~cpp
uint64_t exponentInFactorial(uint64_t n, uint64_t prime) {
    // Tien dieu kien: prime la nguyen to, prime >= 2.
    uint64_t exponent = 0;
    while (n > 0) {
        n /= prime;
        exponent += n;
    }
    return exponent;
}
~~~

Sau khi sàng các nguyên tố <=n, tính:

~~~text
τ(n!) = ∏(E_p+1)
~~~

Ví dụ 10!:

~~~text
E_2=5+2+1=8
E_3=3+1=4
E_5=2
E_7=1

τ(10!)=9×5×3×2=270
~~~

Đáp án rất nhanh vượt kiểu máy; nếu đề hỏi modulo, nhân các E_p+1 modulo ngay. Việc tránh dựng n! không loại bỏ chi phí tìm các nguyên tố tới n; n vẫn phải đủ nhỏ cho cách sàng đã chọn.

### 11.7. Tổng ước thực sự và so sánh chính xác

Tổng các ước dương khác n là σ(n)−n:

~~~text
σ(n)−n = n: số hoàn hảo
σ(n)−n > n: số dư thừa
σ(n)−n < n: số thiếu
~~~

Ví dụ 6 có tổng các ước khác nó là 1+2+3=6; 12 có tổng ấy là 16.

Không dùng σ(n) mod m để kết luận σ(n)>2n hoặc bằng 2n. Lấy modulo làm mất thông tin thứ tự và có thể làm nhiều tổng khác nhau trùng phần dư. Nếu chỉ cần so sánh với một ngưỡng, có thể thiết kế phép cộng/nhân có chặn ngưỡng, nhưng phải kiểm tra tràn trước từng thao tác.

## 12. Thiết kế ca kiểm thử để tìm lỗi

Bảng sau là các đáp án kỳ vọng, phù hợp để tự kiểm tra cài đặt chính xác:

| n | Phân tích | τ(n) | σ(n) | Mục đích |
|---:|---|---:|---:|---|
| 1 | Tích rỗng | 1 | 1 | Khởi tạo và vòng lặp rỗng |
| 2 | 2 | 2 | 3 | Nguyên tố nhỏ nhất |
| 13 | 13 | 2 | 14 | Thừa số dư |
| 12 | 2^2×3 | 6 | 28 | Hai nguyên tố, số mũ khác nhau |
| 16 | 2^4 | 5 | 31 | Một nguyên tố lặp nhiều lần |
| 36 | 2^2×3^2 | 9 | 91 | Chính phương, số ước lẻ |
| 72 | 2^3×3^2 | 12 | 195 | Hai tổng cấp số nhân |
| 360 | 2^3×3^2×5 | 24 | 1170 | Ba nguyên tố |
| 720 | 2^4×3^2×5 | 30 | 2418 | Tăng một số mũ |

Với chương trình modulo, nên có thêm:

| Dữ liệu phân tích và modulus | Count mod m | Sum mod m | Mục đích |
|---|---:|---:|---|
| Không có thừa số, m=7 | 1 | 1 | n=1 |
| 2^2×3, m=1 | 0 | 0 | Modulus nhỏ nhất |
| 3^2, m=8 | 3 | 5 | p−1 không có nghịch đảo |
| 2^5, m=2 | 0 | 1 | p chia hết cho m |
| 11^4, m=5 | 0 | 0 | p≡1 mod m |
| 2^2×3, m=8 | 6 | 4 | Tích nhiều ngoặc |

Không chỉ kiểm thử modulo một số nguyên tố thuận tiện. Một lỗi chia modulo có thể bị che ở nhiều ví dụ rồi xuất hiện ngay khi modulus hợp số.

### 12.1. Đối chiếu bằng cách vét cạn độc lập

Với n nhỏ, một hàm đơn giản duyệt d=1..n là bộ đối chiếu dễ hiểu:

~~~text
count=0, sum=0
for d=1..n:
    if n%d==0:
        count+=1
        sum+=d
~~~

Đối chiếu nhiều n nhỏ giữa cách này và công thức. Cách vét cạn chậm nhưng không dùng phân tích thừa số, nên có thể phát hiện lỗi đếm số mũ hoặc quên phần dư mà một bản sao cùng công thức khó phát hiện.

Một cách khác duyệt d<=n/d và ghép cặp d,n/d. Khi hai số bằng nhau, chỉ cộng và đếm một lần. Nếu luôn cộng hai lần, các số chính phương sẽ sai.

Với hàm modulo, lấy kết quả nguyên của n nhỏ rồi %m để đối chiếu với thuật toán ghép khối. Thay đổi cả n và m, đặc biệt m=1 và modulus hợp số.

### 12.2. Các bất biến hữu ích khi đọc kết quả sai

Sau phân tích một n vừa kiểu:

- Mọi số mũ dương; các nguyên tố không lặp.
- Tích các p^e khôi phục n gốc, nếu phép khôi phục được thực hiện trong kiểu đủ rộng.
- Danh sách ước sau sinh có đúng τ(n) phần tử, chứa 1 và n.
- Mọi phần tử d của danh sách đều chia n.
- Tổng danh sách bằng σ(n).
- τ(n) lẻ đúng khi n chính phương.

Đây là những điều người học có thể đưa vào kiểm tra trong quá trình phát triển. Chúng không thay thế chứng minh độ phức tạp hoặc chặn số học.

Nếu hệ thống chấm trả Wrong Answer, xem trước n=1, nguyên tố còn dư, chính phương và phép chia modulo. Nếu Time Limit Exceeded, tính lại tổng chi phí phân tích cho **toàn bộ số truy vấn**, không chỉ cho một n. Nếu lỗi chạy hoặc kết quả âm bất thường, xem phép nhân trung gian, kích thước danh sách và điều kiện vòng lặp.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nhân e thay cho e+1 | Bỏ lựa chọn số mũ 0 | Viết rõ ai chạy từ 0 tới ei |
| Khởi tạo count hoặc sum bằng 0 | Mọi tích bằng 0 | Khởi tạo tích bằng 1 |
| Quên phần dư >1 | Sai với n nguyên tố và nhiều hợp số | Thêm cặp phần dư, số mũ 1 |
| Dừng thử chia bằng p*p trong kiểu hẹp | Tràn điều kiện | Dùng p<=x/p với x,p dương |
| Dùng pow số thực rồi ép nguyên | Sai vì làm tròn | Nhân nguyên hoặc lũy thừa nguyên |
| Tính dư tử rồi chia dư mẫu | Sai tổng cấp số nhân | Chỉ dùng nghịch đảo hợp lệ hoặc ghép khối |
| Dùng danh sách có prime lặp | Đếm trùng lựa chọn số mũ | Gộp số mũ trước |
| Gọi công thức với cơ số hợp số | Thiếu nhiều ước | Dùng phân tích nguyên tố đúng |
| Liệt kê ước chỉ để đếm | Tốn thời gian và bộ nhớ | Nhân số lựa chọn |
| Duyệt kích thước vector đang tăng | Sinh số mũ quá lớn hoặc vòng lặp kéo dài | Chốt oldSize trước từng prime |
| Bỏ điều kiện gcd khi dùng tính chất nhân | Sai khi chung nguyên tố | Gộp số mũ của nguyên tố chung |
| Dựng n từ đầu vào thừa số rất lớn | Tràn trước khi có đáp án | Tính trực tiếp trên p,e |
| Chỉ xét số phép toán của công thức | Ước lượng thiếu bước phân tích | Tách chi phí phân tích và chi phí khai thác |
| Dùng phần dư để so sánh tổng thật | Kết luận sai về độ lớn | Giữ giá trị chính xác hoặc dùng chặn có chứng minh |

## 14. Bài tập tự luyện

Các bài dưới đây độc lập. Hãy viết lời giải hoặc cài đặt trước khi đọc phần tự đối chiếu.

### Bài 1 — Từ số mũ tới số ước và tổng ước

Cho:

~~~text
n=2^4×3^2×5
~~~

Tính τ(n), σ(n), số ước chính phương và tổng các ước square-free. Không liệt kê tất cả các ước của n.

### Bài 2 — Điều kiện chia hết

Cho n=360. Tìm số lượng và tổng các ước d của n thỏa 12|d. Sau đó tính số lượng và tổng các ước chung dương của 360 và 84.

### Bài 3 — Không dựng lũy thừa lớn

n=12 và k=3. Tính số ước của n^k, rồi giải thích cách tính τ(n^k) mod m khi n được cho bằng các cặp nguyên tố–số mũ.

Chỉ rõ thao tác nào có thể tràn khi cả k và ei đều lớn.

### Bài 4 — Tổng modulo không có nghịch đảo

Tính:

~~~text
(1+3+3^2+...+3^5) mod 8
~~~

Giải bằng ghép khối hoặc nhận xét chu kỳ, rồi giải thích vì sao không dùng nghịch đảo của 3−1 modulo 8.

### Bài 5 — Tìm lỗi chuẩn hóa

Một lời giải nhận:

~~~text
(2,2), (2,3), (5,1)
~~~

rồi tính số ước bằng 3×4×2. Xác định n mà đầu vào biểu diễn, sửa phân tích và tính đáp án đúng.

### Bài 6 — Chọn cách tiền xử lý

Có 100 000 truy vấn, mỗi truy vấn hỏi số ước của x, với 1<=x<=1 000 000.

So sánh việc thử chia từng x, dựng SPF và sàng count theo bội. Nêu thời gian và bộ nhớ của phương án chọn, đồng thời giải thích vì sao không lấy n<=10^12 của chương trình mẫu làm lý do dùng thử chia cho mọi bộ truy vấn.

### Bài 7 — Ước của giai thừa

Tính số mũ của các nguyên tố trong 10! rồi suy ra τ(10!). Mở rộng thành thuật toán tính τ(n!) mod m khi n đủ nhỏ để sàng các nguyên tố tới n.

### Bài 8 — Tự xây bộ đối chiếu

Cài đặt một bộ đối chiếu nhỏ với:

~~~text
1<=n<=500
1<=m<=20
~~~

So sánh đếm/tổng nguyên bằng vét cạn với công thức, rồi so sánh phần dư với cách ghép khối. Nếu phát hiện khác biệt, in n,m và hai cặp kết quả để khoanh ca lỗi.

Đây là yêu cầu thực hành cho người học; bài viết không tuyên bố đã chạy bộ đối chiếu này.

## 15. Tự đối chiếu

**Bài 1.**

~~~text
τ(n)=5×3×2=30
σ(n)=31×13×6=2418
số ước chính phương=(floor(4/2)+1)(floor(2/2)+1)(floor(1/2)+1)
                  =3×2×1=6
tổng ước square-free=(1+2)(1+3)(1+5)=72
~~~

**Bài 2.**

Với 12|d và d|360, dùng 360/12=30:

~~~text
số lượng=τ(30)=8
tổng=12σ(30)=864
~~~

Với ước chung:

~~~text
gcd(360,84)=12
số lượng=τ(12)=6
tổng=σ(12)=28
~~~

**Bài 3.**

~~~text
12^3=2^6×3^3
τ(12^3)=7×4=28
~~~

Nhân các (k ei+1) modulo m, không dựng n^k. Phải tính tích k ei bằng kiểu rộng hoặc phép nhân modulo đúng. Với phần tổng ước, không thể truyền một độ dài đã tràn hoặc bị giảm modulo m tùy tiện vào hàm ghép khối.

**Bài 4.**

~~~text
1+3+9+27+81+243=364
364 mod 8=4
~~~

Các lũy thừa của 3 modulo 8 xen kẽ 1,3; sáu hạng tạo ba cặp, mỗi cặp tổng 4, nên tổng 12 mod 8=4. gcd(2,8)=2, vì thế 2 không có nghịch đảo modulo 8.

**Bài 5.**

~~~text
n=2^(2+3)×5=2^5×5=160
τ(n)=(5+1)(1+1)=12
~~~

Kết quả 3×4×2=24 sai do coi hai lần xuất hiện của cùng nguyên tố là hai lựa chọn độc lập.

**Bài 6.**

Có thể sàng SPF một lần, O(M log log M) với biến thể Eratosthenes thích hợp, O(M) bộ nhớ, rồi phân tích từng truy vấn bằng các phép chia. Hoặc sàng count theo bội trong O(M log M), O(M) bộ nhớ, mỗi truy vấn trả lời O(1). Với giới hạn chung nhỏ và số truy vấn lớn, hai cách tận dụng được tiền xử lý; cần đối chiếu thời gian thực tế với môi trường chấm.

Thử chia độc lập có chặn xấu nhất O(Q sqrt(M)). Chặn mỗi số x nhỏ hơn 10^12 không tự làm tổng công việc của 100 000 truy vấn phù hợp.

**Bài 7.**

~~~text
10!=2^8×3^4×5^2×7
τ(10!)=9×5×3×2=270
~~~

Sàng các p<=n, tính E_p bằng chia liên tiếp, nhân E_p+1 modulo m. Chặn bộ nhớ của sàng và kiểu của phép nhân modulo phải được xét theo n,m cụ thể.

**Bài 8.**

Với mỗi n, vét cạn thu được hai giá trị nguyên; phân tích và dùng công thức phải cho cùng hai giá trị. Với mỗi m, phần dư của hai giá trị nguyên phải trùng kết quả thuật toán modulo. Khi liệt kê ước để kiểm thêm, số chính phương phải được xử lý không trùng căn bậc hai.

## 16. Bài luyện có hệ thống chấm và tài liệu tham khảo

- [CSES — Counting Divisors](https://cses.fi/problemset/task/1713) có nhiều truy vấn, giá trị mỗi số bị chặn bởi 10^6. Dùng để luyện lựa chọn tiền xử lý theo giới hạn chung.
- [CSES — Divisor Analysis](https://cses.fi/problemset/task/2182) cho trực tiếp phân tích nguyên tố và hỏi số lượng, tổng, **cả tích** các ước modulo 10^9+7. Phần τ,σ của bài học là nền tảng; mã mẫu mục 8 có định dạng và chặn riêng, chỉ in hai đại lượng, nên cần điều chỉnh và bổ sung phần tích trước khi nộp đề này.
- [CSES — Sum of Divisors](https://cses.fi/problemset/task/1082) hỏi Σσ(i) với i từ 1 tới n, không chỉ hỏi σ(n). Đây là hướng mở rộng sang tổng trên khoảng, cần ý tưởng đếm theo bội hoặc gom nhóm thương khi n lớn.
- [CP-Algorithms — Sieve of Eratosthenes](https://cp-algorithms.com/algebra/sieve-of-eratosthenes.html) giải thích sàng nguyên tố và chặn O(M log log M), hữu ích khi chuẩn bị danh sách nguyên tố hoặc một biến thể lưu thừa số nhỏ nhất.
- [CP-Algorithms — Number of divisors / sum of divisors](https://cp-algorithms.com/algebra/divisors.html) là tài liệu tra cứu công thức và tính chất nhân; khi cài đặt, vẫn phải đặt giới hạn số học phù hợp với đề đang giải.

## 17. Quy trình áp dụng khi gặp đề

1. Xác định ước dương hay loại ước khác, có tính 1 và n không; xử lý n=1 theo định nghĩa.
2. Xác định đầu vào là n, nhiều số bị chặn chung hay danh sách (p,e). Chọn phương án lấy thừa số trước khi ước lượng tổng thời gian.
3. Biểu diễn mỗi ước bằng các số mũ. Nếu có điều kiện phụ, viết các lựa chọn số mũ còn hợp lệ.
4. Dùng tích số lựa chọn cho số lượng, tích các tổng lũy thừa cho tổng. Chỉ dùng tính chất nhân giữa các số nguyên tố cùng nhau.
5. Chọn kết quả nguyên hay modulo. Kiểm tra e+1, tích phần dư, tổng trung gian và mọi phép chia.
6. Chỉ liệt kê ước nếu bài toán thực sự cần từng giá trị. Ước lượng τ(n) và lượng bộ nhớ/output trước khi sinh.
7. Tự đối chiếu bằng n=1, nguyên tố, lũy thừa nguyên tố, chính phương và bộ vét cạn nhỏ; với modulo, thêm m=1 và các mẫu không khả nghịch.

Điểm cốt lõi là giữ đúng sự tương ứng giữa một ước và một bộ số mũ. Khi sự tương ứng đã rõ, các công thức đếm, cộng và lọc ước đều đi theo cùng một cách lập luận, còn lựa chọn thuật toán và kiểu số quyết định lời giải có chạy được trong giới hạn hay không.
