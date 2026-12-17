# Tiền xử lý giai thừa và nghịch đảo giai thừa với điều kiện phù hợp

## 1. Nhiều truy vấn tổ hợp cần dùng chung phép tính

Cho nhiều truy vấn:

\[
\binom nr\bmod p.
\]

Nếu tính lại n! rồi tìm nghịch đảo mẫu số cho từng truy vấn, nhiều phép nhân giống nhau bị lặp lại.

Ví dụ, hai truy vấn \(\binom{100000}{3}\) và \(\binom{100000}{50000}\) đều dùng cùng giai thừa của 100000. Khi có hàng trăm nghìn truy vấn trên một miền n vừa phải, có thể tiền xử lý hai bảng:

- fact[i] lưu \(i!\bmod p\).
- invFact[i] lưu nghịch đảo modulo của \(i!\), nếu nghịch đảo tồn tại.

Sau đó:

\[
\binom nr
\equiv
fact[n]\cdot invFact[r]\cdot invFact[n-r]
\pmod p.
\]

Mỗi truy vấn chỉ cần số phép nhân hằng số.

Nhưng công thức trên có điều kiện. Nếu một giai thừa bằng 0 hoặc không nguyên tố cùng nhau với modulus, không thể lấy nghịch đảo của nó.

Ví dụ:

\[
5!\equiv0\pmod5.
\]

Không tồn tại số x thỏa \(0x\equiv1\pmod5\). Một lời gọi lũy thừa nhanh vẫn có thể trả ra một số, nhưng số đó không phải nghịch đảo của 5!.

Mục tiêu của bài là xây bảng đúng, dùng bảng hiệu quả và nhận ra khi một bài toán nằm ngoài điều kiện của phương pháp này.

## 2. Giai thừa và các công thức đếm cơ bản

Với n không âm:

\[
n!=1\cdot2\cdot\ldots\cdot n.
\]

Quy ước:

\[
\boxed{0!=1}.
\]

Đây là tích rỗng và là giá trị cơ sở cần thiết cho các công thức tổ hợp ở biên.

### 2.1. Tổ hợp không thứ tự

Với \(0\le r\le n\):

\[
\boxed{
\binom nr=\frac{n!}{r!(n-r)!}
}.
\]

Nó đếm cách chọn r phần tử từ n phần tử **phân biệt**, không quan tâm thứ tự.

Các giá trị:

\[
\binom n0=\binom nn=1,
\]

\[
\binom nr=\binom n{n-r}.
\]

Với r<0 hoặc r>n, chương trình trong bài trả 0. Đây là quy ước thuận tiện cho tổng tổ hợp và không dẫn tới một truy cập mảng âm.

n vẫn phải không âm và nằm trong miền đã tiền xử lý.

### 2.2. Chỉnh hợp có thứ tự

Chọn r phần tử khác nhau từ n phần tử và xếp thứ tự:

\[
\boxed{
P(n,r)=\frac{n!}{(n-r)!}
}
\quad(0\le r\le n).
\]

Không có thừa số r! ở mẫu vì các thứ tự được phân biệt.

Ví dụ n=5,r=2:

\[
\binom52=10,\qquad P(5,2)=20.
\]

Tiền xử lý đúng chỉ giúp tính nhanh công thức đã chọn. Nó không sửa được việc dùng tổ hợp cho một bài phân biệt thứ tự.

### 2.3. Hoán vị của đa tập và hệ số đa thức

Nếu có k nhóm kích thước:

\[
a_1,\ldots,a_k,\qquad a_i\ge0,
\]

và:

\[
a_1+\cdots+a_k=n,
\]

thì số cách chia n phần tử phân biệt vào các nhóm có nhãn, hoặc số cách xếp một đa tập có các số lượng đó, được biểu diễn bởi:

\[
\boxed{
\frac{n!}{a_1!a_2!\cdots a_k!}
}.
\]

Ý nghĩa hai bài đếm khác nhau nhưng có cùng hệ số.

Khi dùng bảng modulo, mọi chỉ số phải trong miền và các giai thừa ở mẫu phải khả nghịch. Điều kiện tổng bằng n là một phần của mô hình, không chỉ là một phép kiểm kích thước mảng.

## 3. Chia trong số nguyên khác chia theo modulo

Trong số nguyên, \(n!/[r!(n-r)!]\) là một thương nguyên chính xác.

Lấy phần dư riêng từng số rồi dùng phép chia nguyên không giữ được thương đó.

Ví dụ:

\[
\binom62=\frac{720}{2\cdot24}=15.
\]

Modulo 7:

\[
6!\equiv6,\qquad2!\equiv2,\qquad4!\equiv3.
\]

Mẫu sau modulo là:

\[
2\cdot3\equiv6\pmod7.
\]

Nếu chia nguyên 6/6, nhận 1, tình cờ đúng với 15 modulo 7. Sự trùng này không phải quy tắc.

Xét tiếp:

\[
\binom52=10\equiv3\pmod7.
\]

Ta có:

\[
5!\equiv1,\qquad2!\cdot3!\equiv2\cdot6\equiv5\pmod7.
\]

Phép chia nguyên 1/5 cho 0, sai với 3.

Phép chia modulo, khi hợp lệ, phải được hiểu là nhân với một nghịch đảo.

### 3.1. Nghịch đảo modulo

Với modulus m>1, nghịch đảo của a là một số u thỏa:

\[
au\equiv1\pmod m.
\]

Nghịch đảo tồn tại khi và chỉ khi:

\[
\boxed{\gcd(a,m)=1}.
\]

Khi tồn tại, nó là duy nhất theo modulo m.

Nếu gcd khác 1, không có một giá trị inv[a] nào thay thế được phép chia bằng cách nhân thông thường.

### 3.2. Không khả nghịch không có nghĩa kết quả tổ hợp không tồn tại

\[
\binom42=6
\]

là một số nguyên xác định, nên modulo 8 có kết quả 6.

Nhưng:

\[
2!=2
\]

không có nghịch đảo modulo 8. Công thức sử dụng riêng invFact[2] không dùng được trong modulus đó.

Kết luận đúng là:

> Phương pháp giai thừa–nghịch đảo đang xét không đáp ứng truy vấn này.

Không kết luận rằng tổ hợp modulo 8 là “không xác định”, hoặc trả 0 chỉ vì một mẫu số không có nghịch đảo.

### 3.3. Rút gọn phân số trước và sau modulo là hai việc khác nhau

Trong số nguyên, các thừa số không khả nghịch ở tử và mẫu có thể khử nhau trước khi chia.

Sau khi chỉ giữ phần dư của n!, thông tin về số mũ các thừa số nguyên tố đã có thể bị mất. Ví dụ fact[n]=0 không cho biết nó chứa p đúng một lần hay nhiều lần.

Những phương pháp xử lý n lớn theo p hoặc modulus hợp số cần giữ thêm thông tin đó, hoặc dùng một công thức không đòi nghịch đảo của mẫu không khả nghịch.

## 4. Điều kiện cho toàn bộ bảng inverse factorial

Muốn có invFact[i] cho mọi \(0\le i\le N\), cần:

\[
\gcd(i!,m)=1
\]

cho mọi i trong miền.

Vì i! chia hết N! về số nguyên khi i≤N, điều kiện tương đương là:

\[
\boxed{\gcd(N!,m)=1}.
\]

Không được tính N! đầy đủ trong kiểu máy để kiểm điều kiện nếu nó quá lớn. Có thể dùng tính chất thừa số nguyên tố hoặc phần dư theo m.

### 4.1. Modulus nguyên tố: một điều kiện đơn giản

Nếu p nguyên tố và:

\[
\boxed{0\le N<p},
\]

không số nào trong 1,2,...,N chia hết cho p. Do đó mọi i! khác 0 modulo p và đều có nghịch đảo.

Đây là cấu hình chuẩn của bài:

\[
\boxed{p\text{ nguyên tố},\quad N<p}.
\]

Cần thêm:

- N vừa thời gian và bộ nhớ.
- Các phép nhân modulo được cài không tràn.
- Mọi truy vấn nằm trong miền N đã xây.

Hai điều kiện số học đầu không thay thế những điều kiện cài đặt sau.

### 4.2. Nếu N đạt p

Khi N≥p, N! chứa thừa số p:

\[
fact[N]=0\pmod p.
\]

Nếu gọi:

\[
fact[N]^{p-2}\bmod p,
\]

với p>2, kết quả là 0. Nhưng:

\[
0\cdot0\not\equiv1\pmod p.
\]

Kết quả đó không là nghịch đảo.

Nếu tiếp tục nhân ngược từ invFact[N]=0, mọi invFact nhỏ hơn cũng bị kéo về 0, kể cả invFact[0] đáng lẽ bằng 1. Một truy vấn rất nhỏ có thể sai chỉ vì bảng được xây quá xa.

### 4.3. Modulus hợp số có thể vẫn dùng bảng, nhưng điều kiện khác

Nếu m hợp số và gcd(N!,m)=1, mọi giai thừa trong miền vẫn khả nghịch.

Ví dụ m=35,N=4:

\[
4!=24,\qquad\gcd(24,35)=1.
\]

Bảng inverse factorial có thể xây được, nhưng không dùng định lý Fermat với số mũ m-2 như thể m nguyên tố. Có thể tìm một nghịch đảo bằng Euclid mở rộng rồi nhân ngược.

Điều kiện tương đương là mọi nguyên tố chia m đều lớn hơn N.

Ví dụ m=35 có các nguyên tố 5,7; N=4 chưa chạm chúng. Khi N=5, 5! không còn nguyên tố cùng nhau với 35.

### 4.4. Modulus 1 cần giao diện riêng

Theo đại diện chuẩn modulo 1, mọi kết quả nguyên đều bằng 0.

Không cần xây nghịch đảo để trả điều đó. Chương trình chính yêu cầu modulus ít nhất 2 và có các kiểm tra riêng cho phương pháp prime factorial.

Một bài cho modulus 1 có thể xử lý ngay bằng nhánh trả 0 cho các số đếm. Không dùng các phát biểu về nhóm số dư khả nghịch cho m>1 một cách nhập nhằng trong giao diện đó.


## 5. Xây fact từ trái sang phải

Đặt:

\[
fact[0]=1\bmod p.
\]

Với i từ 1 tới N:

\[
\boxed{
fact[i]=fact[i-1]\cdot i\bmod p
}.
\]

Quy nạp trực tiếp cho:

\[
fact[i]\equiv i!\pmod p.
\]

Thời gian O(N), bộ nhớ O(N).

### 5.1. Không tính giai thừa nguyên đầy đủ rồi lấy modulo

Ngay cả 21! đã vượt miền signed 64 bit. Nếu n rất lớn, tính toàn bộ giai thừa trước không thể thực hiện trong một kiểu máy thông thường.

Ở mỗi bước, rút gọn modulo để fact[i] luôn dưới p. Nhưng tích fact[i-1]·i trước modulo vẫn phải vừa kiểu trung gian hoặc được thực hiện bằng hàm nhân modulo an toàn.

### 5.2. Nên chọn N từ dữ liệu thực tế khi có thể

Nếu đọc trước mọi truy vấn độc lập, có thể chọn:

\[
N=\max n
\]

trên các truy vấn cần xử lý, thay vì luôn xây tới cận lớn nhất mà đề cho.

Một bảng tới \(10^7\) không có ích nếu mọi truy vấn của lô chỉ cần n≤1000.

Với truy vấn không hợp lệ theo quy ước r<0 hoặc r>n, có thể trả 0 mà không cần bảng cho n đó. Chương trình minh họa chọn N từ mọi n để giữ giao diện đơn giản; một thiết kế khác có thể loại các truy vấn đó trước khi quyết định miền.

Nếu bài cần trả online, phải xác định cận trước hoặc dùng một cơ chế mở rộng đúng. Không thể dùng các truy vấn chưa được biết để chọn N.

## 6. Tính một nghịch đảo rồi suy ra toàn bộ invFact

Giả sử mọi giai thừa tới N đều khả nghịch.

Chỉ cần tìm nghịch đảo của fact[N]:

\[
invFact[N]=(N!)^{-1}\pmod p.
\]

Từ đẳng thức:

\[
i!=i\cdot(i-1)!,
\]

ta có:

\[
\boxed{
invFact[i-1]
=
i\cdot invFact[i]\bmod p
}
\quad(i=N,N-1,\ldots,1).
\]

### 6.1. Vì sao không cần nghịch đảo mới ở mỗi i?

Nhân đẳng thức cần chứng minh với (i-1)!:

\[
(i-1)!\cdot(i\cdot invFact[i])
=
i!\cdot(i!)^{-1}
\equiv1\pmod p.
\]

Vậy i·invFact[i] là nghịch đảo của (i-1)!.

Một nghịch đảo trên đỉnh bảng cùng N phép nhân đi xuống đủ cho toàn bộ các ô.

Nếu gọi lũy thừa nhanh riêng cho mỗi fact[i], thời gian thành O(N log p). Cách nhân ngược giảm phần đó xuống O(N+log p) khi dùng Fermat cho nghịch đảo duy nhất.

### 6.2. Fermat cho modulus nguyên tố

Với p nguyên tố và a không chia hết cho p:

\[
a^{p-1}\equiv1\pmod p.
\]

Suy ra:

\[
a^{p-2}\equiv a^{-1}\pmod p.
\]

Do N<p nên fact[N] khác 0. Có thể tính:

\[
\boxed{
invFact[N]=fact[N]^{p-2}\bmod p
}.
\]

Lũy thừa nhanh dùng O(log p) phép nhân.

Với p=2 và N<p, N chỉ có thể 0 hoặc 1. fact[N]=1; số mũ p-2=0 trả 1, là nghịch đảo đúng.

Không lấy việc số mũ 0 trả 1 làm bằng chứng một cơ số 0 có nghịch đảo: điều kiện fact[N] khác 0 vẫn phải có từ trước.

### 6.3. Duyệt ngược tới đúng ô 0

Vòng lặp:

~~~cpp
for (int i = N; i >= 1; --i) {
    invFact[i - 1] = 1LL * invFact[i] * i % p;
}
~~~

ghi đủ invFact[0].

Không dùng i>=0 rồi ghi invFact[i-1] ở i=0, vì chỉ số -1 không hợp lệ.

Nếu N=0:

- fact chỉ có fact[0]=1.
- Tính inverse của 1 được 1.
- Vòng ngược không chạy.
- Các truy vấn n=0,r=0 vẫn trả đúng.

Một vòng ngược dùng size_t với điều kiện i>=0 còn có vấn đề kiểu không dấu; cách dùng int theo cận N của bài tránh điều đó.

### 6.4. Chứng chỉ cục bộ cho bảng

Sau khi dựng, với mọi i trong miền:

\[
\boxed{fact[i]\cdot invFact[i]\equiv1\pmod p}.
\]

Đây là một bất biến dễ kiểm trên dữ liệu nhỏ.

Nếu fact[i]=0 ở một ô, không giá trị invFact nào làm tích thành 1. Hãy kiểm điều kiện N<p và tính nguyên tố của p trước khi sửa vòng ngược.

## 7. Theo dõi bảng modulo 17

Chọn:

\[
p=17,\qquad N=6.
\]

### 7.1. Bảng giai thừa

| i | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| fact[i] | 1 | 1 | 2 | 6 | 7 | 1 | 6 |

Ví dụ:

\[
fact[4]=6\cdot4\bmod17=7,
\]

\[
fact[5]=7\cdot5\bmod17=1.
\]

fact[5]=1 không có nghĩa 5!=1 trong số nguyên. Nó chỉ là phần dư của 120 modulo 17.

### 7.2. Từ nghịch đảo đỉnh về các ô trước

Nghịch đảo của fact[6]=6 là 3 vì:

\[
6\cdot3=18\equiv1\pmod{17}.
\]

Duyệt ngược:

\[
invFact[5]=3\cdot6\bmod17=1,
\]

\[
invFact[4]=1\cdot5\bmod17=5,
\]

\[
invFact[3]=5\cdot4\bmod17=3,
\]

\[
invFact[2]=3\cdot3\bmod17=9,
\]

\[
invFact[1]=9\cdot2\bmod17=1,
\]

\[
invFact[0]=1\cdot1\bmod17=1.
\]

Toàn bảng:

| i | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| invFact[i] | 1 | 1 | 9 | 3 | 5 | 1 | 3 |

### 7.3. Trả truy vấn

Với \(\binom62\):

\[
fact[6]\cdot invFact[2]\cdot invFact[4]
\equiv
6\cdot9\cdot5
\equiv15\pmod{17}.
\]

Với \(\binom53\):

\[
fact[5]\cdot invFact[3]\cdot invFact[2]
\equiv
1\cdot3\cdot9
\equiv10\pmod{17}.
\]

Với \(\binom60\):

\[
fact[6]\cdot invFact[0]\cdot invFact[6]
\equiv1.
\]

Các đầu biên r=0,r=n dùng chung công thức, không cần một bảng khác.

## 8. Gói giao diện truy vấn để giữ đúng chỉ số

Một hàm tổ hợp nên kiểm r trước khi lập chỉ số r hoặc n-r:

~~~cpp
int choose(int n, int r) const {
    if (r < 0 || r > n) {
        return 0;
    }

    // Sau đó mới đọc invFact[r] và invFact[n-r].
}
~~~

n cần thỏa tiền điều kiện:

\[
0\le n\le N.
\]

Một r ngoài miền đếm có thể trả 0. Một n vượt bảng là lỗi dùng cấu trúc, không tự có đáp án 0.

### 8.1. Rút gọn giữa các phép nhân

Không viết ba thừa số cỡ p thành một tích chưa modulo:

~~~cpp
fact[n] * invFact[r] * invFact[n - r] % p
~~~

dù dùng long long, tích ba số cỡ \(10^9\) có thể cỡ \(10^{27}\).

Làm hai bước:

~~~cpp
long long result = 1LL * fact[n] * invFact[r] % p;
result = result * invFact[n - r] % p;
~~~

Mỗi tích chỉ có hai phần dư dưới p.

Nếu p lớn hơn cận mà hai phần dư nhân vừa kiểu, cần thay cả hai phép nhân bằng mulMod phù hợp.

### 8.2. Mọi bảng cùng một modulus

fact và invFact phải được xây bằng cùng p.

Nếu đổi p giữa các truy vấn, các bảng cũ không còn mang đúng phần dư hoặc đúng nghịch đảo. Không chỉ đổi một biến mod trong hàm choose.

Một nhóm truy vấn có nhiều modulus cần tổ chức lại theo modulus, xây bảng theo nhóm hoặc dùng một phương pháp khác có cận tổng phù hợp.

### 8.3. Tên invFact không phải inv của chỉ số

invFact[i] là:

\[
(i!)^{-1}\pmod p,
\]

khác:

\[
i^{-1}\pmod p.
\]

Ví dụ modulo 17:

\[
invFact[4]=5,
\]

trong khi nghịch đảo của 4 là 13.

Thay invFact[r] bằng inv[r] làm công thức tổ hợp sai. Nếu một bài đồng thời dùng hai bảng, đặt tên và định nghĩa tách biệt.


## 9. Chương trình C++17 hoàn chỉnh

### 9.1. Đề bài minh họa và phạm vi phương pháp

Đọc:

- Modulus m và số truy vấn Q.
- Q cặp n,r.

Giới hạn dữ liệu đọc:

\[
1\le m\le10^9,\qquad0\le Q\le200\,000,
\]

\[
0\le n\le2\,000\,000,
\]

\[
-2\,000\,000\le r\le2\,000\,000.
\]

Chương trình minh họa **phương pháp bảng cho modulus nguyên tố và mọi n<m**.

Quy tắc đầu ra:

1. Nếu m không phải nguyên tố, in một dòng `INVALID_MODULUS` rồi kết thúc.
2. Nếu m nguyên tố nhưng giá trị n lớn nhất không nhỏ hơn m, in một dòng `UNSUPPORTED_RANGE` rồi kết thúc.
3. Trong các trường hợp còn lại, in \(\binom nr\bmod m\) cho từng truy vấn. r<0 hoặc r>n cho kết quả 0.

Hai thông báo đầu chỉ có nghĩa phương pháp được chọn không nhận miền đó. Chúng không nói tổ hợp modulo một modulus hợp số hoặc với n≥m không có kết quả.

Trong một đề đã bảo đảm p nguyên tố và mọi n<p, có thể dùng trực tiếp phần tiền xử lý/truy vấn, không cần một giao thức thông báo riêng. Các kiểm tra ở đây giúp thể hiện rõ điều kiện của cấu trúc.

### 9.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <vector>

using namespace std;

bool isPrime(int value) {
    if (value < 2) {
        return false;
    }

    for (
        int divisor = 2;
        divisor <= value / divisor;
        ++divisor
    ) {
        if (value % divisor == 0) {
            return false;
        }
    }

    return true;
}

int powerMod(long long base, long long exponent, int mod) {
    long long result = 1 % mod;
    base %= mod;

    while (exponent > 0) {
        if (exponent & 1LL) {
            result = result * base % mod;
        }

        base = base * base % mod;
        exponent >>= 1;
    }

    return static_cast<int>(result);
}

class PrimeCombinations {
public:
    // Điều kiện: primeMod đã được xác nhận nguyên tố.
    PrimeCombinations(int maximumN, int primeMod)
        : maximumN_(maximumN),
          mod_(primeMod),
          fact_(maximumN + 1, 0),
          inverseFact_(maximumN + 1, 0) {
        assert(mod_ >= 2);
        assert(0 <= maximumN_ && maximumN_ < mod_);

        fact_[0] = 1;

        for (int i = 1; i <= maximumN_; ++i) {
            fact_[i] = static_cast<int>(
                1LL * fact_[i - 1] * i % mod_
            );
        }

        inverseFact_[maximumN_] = powerMod(
            fact_[maximumN_],
            mod_ - 2,
            mod_
        );

        for (int i = maximumN_; i >= 1; --i) {
            inverseFact_[i - 1] = static_cast<int>(
                1LL * inverseFact_[i] * i % mod_
            );
        }
    }

    int choose(int n, int r) const {
        assert(0 <= n && n <= maximumN_);

        if (r < 0 || r > n) {
            return 0;
        }

        long long answer =
            1LL * fact_[n] * inverseFact_[r] % mod_;

        answer =
            answer * inverseFact_[n - r] % mod_;

        return static_cast<int>(answer);
    }

    int arrange(int n, int r) const {
        assert(0 <= n && n <= maximumN_);

        if (r < 0 || r > n) {
            return 0;
        }

        return static_cast<int>(
            1LL * fact_[n] * inverseFact_[n - r] % mod_
        );
    }

private:
    int maximumN_;
    int mod_;
    vector<int> fact_;
    vector<int> inverseFact_;
};

struct Query {
    int n;
    int r;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int mod, queryCount;

    if (!(cin >> mod >> queryCount)) {
        return 0;
    }

    vector<Query> queries(queryCount);
    int maximumN = 0;

    for (Query& query : queries) {
        cin >> query.n >> query.r;
        maximumN = max(maximumN, query.n);
    }

    if (!isPrime(mod)) {
        cout << "INVALID_MODULUS\n";
        return 0;
    }

    if (maximumN >= mod) {
        cout << "UNSUPPORTED_RANGE\n";
        return 0;
    }

    PrimeCombinations combinations(maximumN, mod);

    for (const Query& query : queries) {
        cout << combinations.choose(query.n, query.r) << '\n';
    }

    return 0;
}
~~~

### 9.3. Ví dụ truy vấn hợp lệ

Đầu vào:

~~~text
17 7
6 2
5 3
6 0
6 6
0 0
4 -1
4 7
~~~

Đầu ra:

~~~text
15
10
1
1
1
0
0
~~~

N chỉ bằng 6, dù cận cho phép tới hai triệu. r âm hoặc lớn hơn n không được dùng làm chỉ số mảng.

### 9.4. Ví dụ miền bảng không được hỗ trợ

Đầu vào:

~~~text
5 2
4 2
5 1
~~~

Đầu ra:

~~~text
UNSUPPORTED_RANGE
~~~

\(\binom51\bmod5=0\) vẫn có một kết quả đúng. Chương trình chỉ từ chối xây một bảng invFact tới 5 modulo 5, vì fact[5] không khả nghịch.

Truy vấn nhỏ \(\binom42\) có thể giải được bằng bảng tới 4. Giao diện minh họa chọn từ chối cả lô nếu cận chung không phù hợp; nó không tự chia lô thành nhiều thuật toán.

### 9.5. Ví dụ modulus hợp số

Đầu vào:

~~~text
35 1
4 2
~~~

Đầu ra:

~~~text
INVALID_MODULUS
~~~

Giá trị cần tìm là 6. Thậm chí bảng inverse factorial tới 4 modulo 35 có thể xây bằng Euclid mở rộng vì gcd(4!,35)=1.

Thông báo ở đây nói rằng lớp PrimeCombinations và bước Fermat trong chương trình nhận modulus nguyên tố. Không dùng sự từ chối đó như một phép kiểm “mọi tổ hợp modulo hợp số đều không tính được”.

### 9.6. Các biên nhỏ

Với p=2, N≤1, các giá trị hợp lệ đều xử lý được:

\[
\binom00=\binom10=\binom11=1\pmod2.
\]

Nếu Q=0 và modulus nguyên tố:

- maximumN giữ bằng 0.
- Hai bảng có một phần tử.
- Không có dòng truy vấn nào được in.

Nếu m=1, chương trình in INVALID_MODULUS theo hợp đồng phương pháp. Một chương trình cho đề tổ hợp modulo 1 nói chung có thể chỉ trả 0 cho từng số đếm.

### 9.7. Vì sao các phép nhân không tràn?

Mỗi phần dư dưới m≤\(10^9\), nên tích hai phần dư nhỏ hơn \(10^{18}\), vừa long long có dấu 64 bit.

Trong xây bảng, i≤N<m, nên fact[i-1]·i và inverseFact[i]·i cũng thuộc cùng cận.

Phép 1LL ở đầu biểu thức đưa tích vào long long trước khi thực hiện. Phép choose rút gọn giữa hai lần nhân, nên không có tích ba phần dư lớn cùng lúc.

Hàm powerMod chỉ nhận base không âm từ bảng và mod≥2 trong chương trình. Nó không phải một giao diện cơ số có dấu tổng quát chưa chuẩn hóa.

Nếu thay modulus bằng một giá trị 64 bit lớn, phải thay cách nhân trước khi tái dùng các hàm này.

## 10. Chi phí toàn bộ chương trình

Gọi:

\[
N=\max n
\]

trong lô.

- Đọc và giữ truy vấn: O(Q).
- Kiểm nguyên tố bằng chia thử trong mã: \(O(\sqrt m)\).
- Xây fact: O(N).
- Một nghịch đảo bằng lũy thừa: O(log m).
- Xây invFact ngược: O(N).
- Trả Q truy vấn: O(Q).

Tổng:

\[
\boxed{
O(Q+N+\sqrt m+\log m)
}.
\]

Nếu p nguyên tố đã là bảo đảm của đề và bỏ phép kiểm chia thử, phần cấu trúc có:

\[
\boxed{O(N+\log p)\text{ tiền xử lý},\quad O(1)\text{ mỗi truy vấn}}.
\]

Không gọi toàn bộ mã có kiểm nguyên tố là O(N+Q) mà bỏ công việc xác minh modulus.

### 10.1. Bộ nhớ

Hai vector int dài N+1. Nếu int chiếm 4 byte:

\[
8(N+1)
\]

byte cho dữ liệu hai bảng.

Với N=2 000 000, khoảng 16 triệu byte. Danh sách Q truy vấn có hai int mỗi bản ghi, khoảng 8Q byte theo cùng giả định, cùng phần quản lý vector và dữ liệu phụ.

Bộ nhớ:

\[
O(N+Q).
\]

Nếu N biết trước và đủ điều kiện từ đề, có thể xây bảng rồi đọc/trả từng truy vấn, không giữ Q bản ghi. Cách đó đổi việc lấy N từ dữ liệu thực tế sang dùng một cận đã biết.

### 10.2. So với tính lại nghịch đảo từng truy vấn

Sau một bảng fact, nếu mỗi truy vấn lấy riêng hai nghịch đảo bằng lũy thừa, chi phí có thể là:

\[
O(N+Q\log p).
\]

Một bảng invFact biến phần đó thành:

\[
O(N+\log p+Q),
\]

đổi lấy thêm O(N) bộ nhớ.

Nếu chỉ có một truy vấn nhỏ, tiền xử lý tới một cận lớn có thể chưa đáng. Cần chọn từ số truy vấn và miền n thật, không từ việc công thức O(1) mỗi truy vấn trông hấp dẫn.


## 11. Dùng bảng cho các công thức đếm khác

### 11.1. Chỉnh hợp

Đã có:

\[
P(n,r)=\frac{n!}{(n-r)!}.
\]

Trong cùng miền \(0\le n\le N<p\):

\[
\boxed{
P(n,r)\equiv fact[n]\cdot invFact[n-r]\pmod p
}.
\]

Hàm arrange trong chương trình thực hiện công thức này.

Với r=0, kết quả 1. Với r>n hoặc r<0, chương trình trả 0 theo cùng quy ước như choose.

Nếu đề cho chọn lặp, công thức có thể là \(n^r\), không phải P(n,r). Bảng giai thừa không thay thế bước xác định “được dùng lại phần tử không”.

### 11.2. Hoán vị một đa tập

Có n ký tự, ký tự thứ i xuất hiện c_i lần. Số cách xếp khác nhau:

\[
\frac{n!}{\prod_i c_i!},
\qquad\sum_i c_i=n.
\]

Nếu n≤N<p:

\[
\boxed{
answer=fact[n]\prod_i invFact[c_i]\pmod p
}.
\]

Rút gọn sau mỗi lần nhân, không tạo một tích dài chưa modulo.

Ví dụ các ký tự của `AABBC` có số lượng 2,2,1:

\[
\frac{5!}{2!2!1!}=30.
\]

Modulo 17, kết quả là 13.

Các bản sao của cùng ký tự được xem không phân biệt. Nếu bài đánh số từng bản sao riêng, đáp án có thể là 5! thay vì 30. Cần giữ đúng mô hình.

### 11.3. Chia phần tử vào nhóm có nhãn

Chia n phần tử phân biệt thành k nhóm có nhãn, kích thước lần lượt a1,...,ak:

\[
\binom{n}{a_1,a_2,\ldots,a_k}
=
\frac{n!}{a_1!\cdots a_k!}.
\]

Điều kiện:

\[
a_i\ge0,\qquad \sum_i a_i=n.
\]

Nếu nhóm không có nhãn, không tự chia thêm k! trong mọi trường hợp. Các kích thước trùng nhau, nhóm rỗng và quy tắc tương đương của đề có thể làm việc khử trùng khác đi.

Công thức modulo chỉ là bước tính số sau khi đã có một lập luận đếm đúng.

## 12. Phân phối số lượng và chỉ số cần tiền xử lý

### 12.1. Phân phối n vật giống nhau vào k hộp phân biệt

Cần đếm nghiệm nguyên không âm:

\[
x_1+\cdots+x_k=n,
\qquad x_i\ge0.
\]

Với n≥0 và k≥1, số nghiệm là:

\[
\boxed{
\binom{n+k-1}{k-1}
}.
\]

Lập luận dấu sao và vạch ngăn:

- n dấu sao biểu diễn vật.
- k-1 vạch ngăn chia thành k nhóm.
- Chọn vị trí của các vạch trong n+k-1 vị trí.

Vật giống nhau và hộp có nhãn là hai giả thiết của công thức.

### 12.2. Cận bảng là n+k-1, không chỉ n

Muốn gọi choose(n+k-1,k-1), cần:

\[
n+k-1\le N
\]

và trong phương pháp nguyên tố của bài:

\[
n+k-1<p.
\]

Dù mỗi tham số n,k riêng lẻ đều nhỏ hơn p, tổng của chúng vẫn có thể đạt hoặc vượt p.

Ví dụ p=7,n=4,k=4:

\[
n+k-1=7.
\]

Số cách là \(\binom73=35\equiv0\pmod7\), nhưng không được xây invFact[7] modulo 7.

Khi đọc trước một lô bài toán gốc, phải xác định **chỉ số tổ hợp sau biến đổi** rồi mới chọn N. Lấy N là giá trị lớn nhất của một trường đầu vào có thể cấp thiếu bảng.

Phép cộng n+k-1 cũng phải thực hiện trong kiểu đủ lớn trước khi kiểm giới hạn.

### 12.3. Miền rỗng của số hộp

Nếu k=0:

- n=0: có một phân phối rỗng.
- n>0: không có phân phối.

Không gọi \(\binom{n-1}{-1}\) rồi trông chờ quy ước r ngoài miền tự giải đúng cả hai trường hợp. Đặc biệt n=k=0 có đáp án 1 theo mô hình nhưng biểu thức sao–vạch thông thường không còn trong miền áp dụng.

Nếu n=0,k≥1, công thức cho \(\binom{k-1}{k-1}=1\), đúng với việc mọi hộp nhận 0.

### 12.4. Mỗi hộp phải nhận ít nhất một vật

Với:

\[
x_i\ge1,
\]

đặt y_i=x_i-1. Khi n≥k:

\[
\sum_i y_i=n-k,
\]

nên số cách là:

\[
\boxed{\binom{n-1}{k-1}}.
\]

Nếu n<k, đáp án 0. Kiểm điều kiện trước khi tạo chỉ số n-1 hoặc dùng bảng, nhất là khi n=0.

Nếu mỗi hộp có một cận dưới khác nhau L_i, đặt y_i=x_i-L_i và trừ tổng L_i khỏi n. Nếu tổng còn âm, không có nghiệm. Phép thay biến giữ hộp phân biệt và không thêm cận trên.

### 12.5. Có cận trên không còn là một tổ hợp đơn

Nếu thêm \(x_i\le U_i\), công thức sao–vạch không tự áp dụng nguyên vẹn.

Có thể cần bao hàm–loại trừ, quy hoạch động hoặc một phương pháp khác. Trong một công thức bao hàm–loại trừ, có thể xuất hiện nhiều tổ hợp với r ngoài miền; quy ước choose trả 0 hữu ích để bỏ các số hạng bất khả thi.

Tuy nhiên, n ngoài miền bảng không được xử lý như r ngoài miền. Nếu một số hạng còn hợp lệ nhưng chỉ số quá lớn, cần một cấu trúc hoặc thuật toán phù hợp hơn.

## 13. Đường đi lưới và phép nhân các chặng

Muốn đi từ (0,0) tới (x,y), với x,y không âm, mỗi bước chỉ đi phải hoặc lên.

Mọi đường có:

- x bước phải.
- y bước lên.
- Tổng x+y bước.

Chọn những vị trí của x bước phải:

\[
\boxed{\binom{x+y}{x}}.
\]

Cận bảng là x+y, không phải max(x,y).

### 13.1. Đi qua một điểm bắt buộc

Muốn đường qua (a,b), cần:

\[
0\le a\le x,\qquad0\le b\le y.
\]

Số cách:

\[
\boxed{
\binom{a+b}{a}
\binom{(x-a)+(y-b)}{x-a}
}.
\]

Hai lựa chọn chặng độc lập khi điểm trung gian cố định. Có một phép ghép duy nhất từ hai đường con thành một đường đầy đủ.

Nếu điểm không nằm trong miền theo từng tọa độ, đáp án 0; không dùng hiệu âm làm chỉ số bảng.

### 13.2. Nhiều điểm chặn

Với các điểm không được đi qua, tổng số đường không còn là một tổ hợp duy nhất. Có thể dùng:

- Quy hoạch động trên lưới nhỏ.
- Sắp các điểm chặn và trừ đóng góp đường đi qua chúng trong một cách đếm phù hợp.
- Bao hàm–loại trừ khi số điểm nhỏ.

Bảng factorial chỉ giúp tính nhanh từng hệ số tổ hợp trong thuật toán lớn hơn. Cần tính số lần gọi choose và chi phí các cặp điểm, không chỉ ghi O(1) mỗi công thức rồi bỏ số công thức.

Nếu tọa độ rất lớn, x+y có thể vượt p hoặc không vừa bộ nhớ tiền xử lý dù số điểm chặn ít. Khi đó phải chọn cách tính tổ hợp khác, thay vì cấp bảng theo toàn bộ tọa độ.

## 14. Khi n đạt hoặc vượt modulus nguyên tố

Nếu n≥p, một số \(\binom nr\) bằng 0 modulo p, một số khác không.

Ví dụ modulo 5:

\[
\binom51=5\equiv0,
\]

\[
\binom50=1,
\]

\[
\binom61=6\equiv1.
\]

Không thể trả 0 cho mọi n≥p. Việc fact[n]=0 chỉ nói một biểu diễn trung gian đã mất tính khả nghịch, không quyết định toàn bộ thương tổ hợp.

### 14.1. Lucas khi modulus nguyên tố phù hợp

Viết n và r ở cơ số p:

\[
n=n_0+n_1p+\cdots,
\]

\[
r=r_0+r_1p+\cdots,
\]

với \(0\le n_i,r_i<p\).

Định lý Lucas cho:

\[
\boxed{
\binom nr
\equiv
\prod_i\binom{n_i}{r_i}
\pmod p
}.
\]

Nếu có một chữ số r_i>n_i, tích bằng 0.

Mỗi tổ hợp chữ số dùng n_i<p, nên có thể dùng bảng factorial tới p-1 **nếu p đủ nhỏ để tiền xử lý**.

Ví dụ:

\[
n=8=(13)_5,\qquad r=3=(03)_5.
\]

\[
\binom83
\equiv
\binom33\binom10
=
1\pmod5.
\]

Đúng vì \(\binom83=56\).

### 14.2. Lucas không tự làm bảng tới p-1 khả thi

Nếu p khoảng một tỷ, cấp hai bảng tới p-1 cần nhiều tỷ ô và không phù hợp nhiều giới hạn thi đấu.

Có thể còn cách tính những tổ hợp chữ số theo r nhỏ, tiền xử lý một miền cần thiết hoặc một kỹ thuật khác. Nhưng phải phân tích chi phí theo các chữ số thật sự xuất hiện.

Không ghi “dùng Lucas” rồi bỏ chi phí của các phép \(\binom{n_i}{r_i}\).

Lucas là một cách phân rã số học, không phải một bảo đảm bộ nhớ hằng số cho mọi modulus nguyên tố.

### 14.3. n rất lớn nhưng r nhỏ và r<p

Có một công thức không cần toàn bộ n!:

\[
\binom nr
=
\frac{n(n-1)\cdots(n-r+1)}{r!}.
\]

Đặt \(k=\min(r,n-r)\) khi \(0\le r\le n\). Nếu:

\[
k<p,
\]

k! khả nghịch modulo p, dù n có thể lớn hơn p.

Có thể:

1. Nhân k thừa số tử, lấy modulo từng bước.
2. Nhân với invFact[k] đã có.
3. Chi phí O(k) mỗi truy vấn.

Ví dụ p=5,n=6,r=1:

\[
\binom61\equiv6\cdot1^{-1}\equiv1\pmod5.
\]

Không cần fact[6].

Nếu k≥p, mẫu k! không khả nghịch và lập luận này lại không dùng được. Không lấy tích tử bằng 0 rồi chia một mẫu bằng 0 modulo p.

### 14.4. Số mũ của p trong giai thừa

Một công cụ để giữ phần bị mất là:

\[
v_p(n!)
=
\left\lfloor\frac np\right\rfloor
+
\left\lfloor\frac n{p^2}\right\rfloor
+\cdots.
\]

Số mũ p trong tổ hợp là:

\[
v_p\left(\binom nr\right)
=
v_p(n!)
-
v_p(r!)
-
v_p((n-r)!).
\]

Nếu số mũ dương, \(\binom nr\) chia hết cho p và phần dư modulo p là 0.

Nếu số mũ bằng 0, vẫn cần tính phần đơn vị còn lại; chỉ biết không chia hết chưa cho giá trị dư cụ thể.

Khi tính các lũy thừa p²,p³,... trong kiểu máy, nên dùng phép chia hoặc kiểm trước khi nhân để tránh tràn ở số hạng cuối không cần dùng.

## 15. Modulus hợp số: nghịch đảo có điều kiện, kết quả vẫn xác định

Có ba tình huống cần tách.

### 15.1. Toàn bộ N! còn nguyên tố cùng nhau với m

Nếu gcd(N!,m)=1:

- Xây fact modulo m.
- Tìm inverse của fact[N] bằng Euclid mở rộng.
- Nhân ngược để có invFact.
- Dùng cùng công thức choose.

Ví dụ m=35,N=4:

\[
fact[4]=24.
\]

Một nghịch đảo của 24 modulo 35 là 19 vì:

\[
24\cdot19=456\equiv1\pmod{35}.
\]

Nhân ngược cho:

\[
invFact[3]=6,\quad
invFact[2]=18,\quad
invFact[1]=invFact[0]=1.
\]

Khi đó:

\[
\binom42
\equiv
24\cdot18\cdot18
\equiv6\pmod{35}.
\]

Điều kiện nguyên tố của modulus là đủ để dùng Fermat trong miền N<p, nhưng không phải điều kiện cần cho mọi cách dựng invFact.

### 15.2. Một giai thừa không khả nghịch

Nếu N! có gcd lớn hơn 1 với m, không có bảng invFact đầy đủ tới N theo định nghĩa đang dùng.

Các lựa chọn có thể gồm:

- Pascal cho miền n nhỏ.
- Khử thừa số trong số nguyên trước modulo cho một truy vấn có miền phù hợp.
- Theo dõi số mũ từng nguyên tố chia modulus và phần không chứa nguyên tố đó.
- Tính theo các lũy thừa nguyên tố rồi ghép các số dư.

Cần chọn theo số truy vấn và giới hạn thật. Một lớp prime factorial không tự hỗ trợ các trường hợp này chỉ bằng thay pow bằng Euclid: Euclid cũng báo nghịch đảo không tồn tại khi gcd khác 1.

### 15.3. Lũy thừa nguyên tố và ghép số dư

Nếu:

\[
m=\prod_i p_i^{e_i},
\]

các modulus \(p_i^{e_i}\) đôi một nguyên tố cùng nhau.

Có thể tính tổ hợp modulo từng lũy thừa nguyên tố bằng một cách giữ:

- Số mũ của p_i trong tử và mẫu.
- Phần còn lại không chia hết cho p_i, là phần có thể lấy nghịch đảo.
- Đóng góp của \(p_i\) còn lại sau khử.

Sau đó ghép bằng định lý số dư Trung Hoa.

Đây là một phương pháp khác, với tiền xử lý và cận riêng theo các lũy thừa nguyên tố. Không cần triển khai nó nếu đề đã bảo đảm p nguyên tố và N<p, nhưng cần nhận diện nó khi điều kiện đơn giản không thỏa.

Giá trị modulus nhỏ không bảo đảm các giai thừa khả nghịch. Modulo 8 là một ví dụ rất nhỏ mà 2! đã không khả nghịch.

## 16. Pascal là một đối chứng và một lựa chọn cho miền nhỏ

Đẳng thức:

\[
\binom nr
=
\binom{n-1}{r-1}+\binom{n-1}r
\]

với hai đầu bằng 1 chỉ dùng phép cộng.

Vì vậy có thể tính theo modulo m bất kỳ dương, không cần nghịch đảo.

### 16.1. Chi phí bảng Pascal

Tính mọi ô tới N mất O(N²) thời gian. Lưu toàn bộ bảng mất O(N²) bộ nhớ; nếu chỉ cần một hàng, có thể giữ O(N) bộ nhớ.

Miền N vài nghìn có thể phù hợp theo giới hạn cụ thể. N tới hàng triệu thì O(N²) không còn hợp lý.

Đây là một ví dụ lựa chọn đánh đổi:

- Factorial/invFact rất nhanh khi điều kiện nghịch đảo thỏa.
- Pascal ít giả thiết số học hơn nhưng chi phí lớn hơn.

### 16.2. Một hàng cập nhật ngược

Muốn giữ một hàng:

~~~cpp
vector<long long> row(maximumN + 1, 0);
row[0] = 1 % mod;

for (int n = 1; n <= maximumN; ++n) {
    for (int r = n; r >= 1; --r) {
        row[r] = (row[r] + row[r - 1]) % mod;
    }
}
~~~

Duyệt r giảm để row[r-1] còn là giá trị hàng cũ. Duyệt tăng sẽ dùng một giá trị vừa cập nhật và không còn là Pascal.

Đoạn này cần một cận mod để phép cộng hai phần dư vừa long long, hoặc dùng cộng modulo an toàn khi modulus rất lớn.

Sau vòng ngoài cuối, row chứa hàng maximumN, không chứa mọi hàng trước. Nếu nhiều truy vấn có n khác nhau, có thể sắp truy vấn theo n rồi trả khi xây tới hàng đó, hoặc lưu toàn bộ bảng nếu đủ bộ nhớ.


## 17. Một bảng nghịch đảo số nguyên không thay thế invFact

Trong miền p nguyên tố và \(1\le i<p\), có thể xây nghịch đảo từng số i bằng công thức:

\[
inv[1]=1,
\]

\[
\boxed{
inv[i]
=
-\left\lfloor\frac pi\right\rfloor
inv[p\bmod i]
\pmod p
}
\quad(i\ge2).
\]

Sau đó có:

\[
invFact[0]=1,
\]

\[
invFact[i]=invFact[i-1]\cdot inv[i]\pmod p.
\]

Cách này cũng xây bảng trong O(N), nhưng giữ thêm bảng inv nếu cần nó cho các phép chia khác.

### 17.1. Suy công thức inv[i]

Viết:

\[
p=qi+r,\qquad q=\lfloor p/i\rfloor,\quad r=p\bmod i.
\]

Modulo p:

\[
r\equiv-qi.
\]

Với \(2\le i<p\) và p nguyên tố, r khác 0 và r<i. Nhân với inverse của r và inverse của i cho:

\[
i^{-1}\equiv-q\,r^{-1}\pmod p.
\]

Chỉ số p%i nhỏ hơn i, nên nghịch đảo cần dùng đã được tính.

Phép nhân q·inv[r] cũng cần kiểu rộng. Dấu âm cần được chuẩn hóa về [0,p-1].

### 17.2. Không áp công thức này vô điều kiện cho modulus hợp số

Dù i khả nghịch modulo m, r=m%i chưa chắc khả nghịch.

Ví dụ m=8,i=3:

\[
\gcd(3,8)=1,
\]

nhưng:

\[
8\bmod3=2,\qquad\gcd(2,8)=2.
\]

Công thức sẽ cần inv[2], không tồn tại modulo 8.

Một phương pháp Euclid mở rộng cho từng số khả nghịch là khác với công thức đệ quy theo p%i dành cho miền nguyên tố này.

### 17.3. Chọn một cách đủ nhu cầu

Nếu chỉ cần choose, cách một nghịch đảo fact[N] rồi nhân ngược thường gọn:

- Hai bảng.
- Một lần lũy thừa.
- Không cần bảng inv riêng.

Nếu bài còn cần nghịch đảo i cho nhiều thao tác khác, bảng inv có thể hữu ích. Cần tính thêm bộ nhớ và kiểm miền chỉ số dưới p.

Không lưu mọi bảng có thể nghĩ ra nếu chúng không được dùng.

## 18. Xác suất theo modulo và điều kiện của mẫu số

Một số đề hỏi một xác suất hữu tỉ dưới dạng số dư:

\[
\frac AB\bmod p
=
(A\bmod p)\cdot(B\bmod p)^{-1}\bmod p.
\]

Biểu diễn này chỉ dùng được khi:

\[
B\not\equiv0\pmod p
\]

với p nguyên tố, hoặc tổng quát gcd(B,m)=1.

Một số nguyên B dương không tự có nghịch đảo modulo m.

### 18.1. Ví dụ chọn không hoàn lại

Có 6 phần tử phân biệt, trong đó 3 phần tử tốt. Chọn ngẫu nhiên đều một tập 2 phần tử. Xác suất cả hai đều tốt:

\[
\frac{\binom32}{\binom62}
=
\frac3{15}
=
\frac15.
\]

Modulo 17:

\[
15^{-1}\equiv8,
\]

nên kết quả:

\[
3\cdot8\equiv7\pmod{17}.
\]

Đây là biểu diễn của 1/5 trong hệ số dư, không phải xác suất thực 7 và không phải 7%.

Các bảng factorial trong miền n<p cho phép tính hai số cách. Bước xác suất còn cần kiểm số cách ở mẫu có nghịch đảo.

### 18.2. Trong miền binomial chuẩn, mẫu tổ hợp hợp lệ khác 0

Với p nguyên tố, \(0\le r\le n<p\), các giai thừa tử và mẫu đều là phần tử khả nghịch. Vì vậy:

\[
\binom nr\not\equiv0\pmod p.
\]

Nếu không gian mẫu là một tổ hợp như vậy, nghịch đảo của số cách tồn tại.

Nhưng một không gian mẫu tổng quát có thể có số cách chia hết cho p. Ví dụ có đúng p kết quả đồng khả năng thì số lượng kết quả dương bằng p, phần dư bằng 0.

Tính hợp lệ của invFact không tự chứng minh mọi tổng số cách được tạo từ nó đều khả nghịch.

### 18.3. Rút gọn phân số có thể là bước riêng

Một xác suất hữu tỉ có thể viết ở dạng A/B với A,B cùng chia hết cho p nhưng sau rút gọn lại có mẫu không chia hết cho p.

Nếu chỉ giữ hai phần dư A%p=B%p=0, không thể khôi phục phần đã khử.

Đề thường phải bảo đảm biểu diễn modulo tồn tại và cho một cách tính phù hợp. Nếu công thức trực tiếp tạo mẫu bằng 0, cần xem lại số học và cách rút gọn, không gán inverse(0)=0.

Bảng factorial tiêu chuẩn không giữ số mũ p cần thiết cho mọi trường hợp khử đó.

## 19. Quản lý bảng khi có nhiều nhóm hoặc mở rộng miền

### 19.1. Một nhóm có cùng modulus

Trong chương trình chính, toàn bộ truy vấn dùng cùng m. Hai bảng được xây một lần.

Nếu có nhiều modulus, có thể nhóm truy vấn theo modulus khi được phép xử lý offline. Với mỗi nhóm, cần:

- Xác minh điều kiện số học.
- Chọn N của nhóm.
- Xây bảng tương ứng.
- Trả đáp án về vị trí bản ghi gốc.

Tổng tiền xử lý theo các N của nhóm, không chỉ theo N lớn nhất toàn bộ.

Nếu giữ tất cả bảng đồng thời, bộ nhớ theo tổng kích thước nhóm. Có thể xử lý từng nhóm rồi bỏ bảng nếu đầu ra và tổ chức dữ liệu cho phép.

### 19.2. Mở rộng từ N tới M trong cùng modulus

Giả sử bảng cũ đúng, p không đổi và:

\[
N<M<p.
\]

Có thể:

1. Resize hai bảng.
2. Tính fact[N+1] tới fact[M] từ fact[N] đã có.
3. Lấy inverse của fact[M].
4. Nhân ngược để có các ô invFact mới và nối khớp với ô cũ.

Nếu duyệt i=M xuống N+1, sẽ ghi invFact[M-1] tới invFact[N]. Ô invFact[N] mới tính phải bằng ô cũ vì nghịch đảo là duy nhất modulo p. Các ô dưới N giữ đúng.

Không chỉ resize invFact rồi áp một công thức tiến chưa được suy ra.

### 19.3. Chi phí của nhiều lần mở rộng

Mở rộng từng bước có thể gây nhiều lần tính inverse trên đỉnh, mỗi lần O(log p), cùng các lần cấp phát.

Nếu biết trước N cuối, một lần xây thường đơn giản hơn.

Nếu online và muốn tăng dung lượng theo cấp số nhân, phải:

- Không vượt p-1.
- Không vượt cận bộ nhớ.
- Phân biệt kích thước đã tính đúng với dung lượng đã reserve.
- Tính tổng số lần xử lý lại và lấy nghịch đảo.

Reserve thêm ô chỉ là dành dung lượng, không tạo các giá trị factorial/inverse factorial đúng cho những ô chưa tính.

### 19.4. Đổi modulus phải xây lại

fact[i] modulo p và fact[i] modulo q khác nhau nói chung. Nghịch đảo cũng phụ thuộc modulus.

Không thể mở rộng bảng theo modulus mới bằng cách chỉ cập nhật một trường mod trong đối tượng. Một bảng hợp lệ cần cặp tham số:

\[
(\text{modulus},\text{miền chỉ số đã xây}).
\]

Ghi hai thông tin đó trong thiết kế giúp tránh dùng lại dữ liệu của một ca kiểm thử trước.

## 20. Những lỗi thường gặp

### 20.1. Quên 0!=1

Nếu fact[0]=0, công thức tiến kéo mọi fact về 0. Nếu invFact[0]=0, truy vấn r=0 hoặc r=n có thể sai dù các truy vấn giữa hàng trông đúng.

Dùng n=0,r=0 và hai đầu mỗi hàng để kiểm giá trị cơ sở.

### 20.2. Xây tới N≥p rồi lấy inverse của fact[N]

fact[N]=0, không khả nghịch. Nhân ngược từ một giá trị sai có thể phá toàn bộ bảng nhỏ hơn.

Kiểm N<p trước xây, không chỉ kiểm n của từng truy vấn sau khi bảng đã được tạo.

### 20.3. Dùng số mũ m-2 với modulus hợp số

Fermat yêu cầu modulus nguyên tố và cơ số không chia hết cho nó.

Ví dụ một phần tử vẫn có nghịch đảo modulo hợp số không làm công thức a^(m-2) thành đúng. Dùng Euclid trong miền khả nghịch hoặc một phương pháp khác có điều kiện được chứng minh.

### 20.4. Dùng phép chia nguyên cho các phần dư

fact[n]/fact[r] không phải nhân inverse modulo. Phần dư đã mất thông tin thương nguyên.

Không sửa bằng một phép ép double. Bài yêu cầu số dư chính xác, không phải một thương xấp xỉ.

### 20.5. Nhầm inv[i] với invFact[i]

Một bảng nghịch đảo của i không phải bảng nghịch đảo của i!.

Ghi rõ công thức của từng trường và kiểm một i như 4 modulo 17, nơi hai giá trị khác nhau.

### 20.6. Vòng nhân ngược sai chỉ số hoặc sai thừa số

Đúng là:

\[
invFact[i-1]=invFact[i]\cdot i.
\]

Không nhân i-1. Cũng không ghi invFact[i+1] khi đang đi xuống.

Dừng ở i=1 để ghi ô 0, không đi tới i=0 rồi lập chỉ số -1.

### 20.7. Nhân ba phần dư trước khi modulo

Tích ba số dưới \(10^9\) có thể vượt long long. Rút gọn sau tích hai số rồi nhân tiếp.

Nâng kiểu ở toán hạng trước phép nhân, không chỉ ở biến nhận.

### 20.8. Cấp bảng theo tham số gốc thay vì chỉ số tổ hợp

Bài phân phối cần n+k-1, bài đường đi cần x+y. Chỉ lấy max(n,k) hoặc max(x,y) là thiếu.

Tính chỉ số sau biến đổi bằng kiểu đủ lớn, kiểm điều kiện số học và bộ nhớ rồi mới ép thành chỉ số mảng.

### 20.9. Dùng quy ước r ngoài miền để che n vượt bảng

Trả 0 cho r<0 hoặc r>n là một quy ước đếm.

Nếu n>N mà r vẫn hợp lệ, cấu trúc chưa có dữ liệu cần thiết. Không trả 0 như thể bài toán không có cách chọn; phải chọn miền tiền xử lý đủ hoặc thuật toán khác.

### 20.10. Modulus đúng nhưng mô hình đếm sai

Các công thức sau có mục tiêu khác nhau:

\[
\binom nr,\quad P(n,r),\quad n^r.
\]

Bảng không quyết định thứ tự có quan trọng hoặc có được chọn lặp không.

Với đa tập, nhóm có nhãn và vật giống nhau, phải chứng minh riêng công thức trước khi đưa vào hàm choose.

### 20.11. Mở rộng hoặc đổi modulus làm dữ liệu cũ không nhất quán

Resize không tính giá trị mới. Đổi mod không tính lại các phần dư cũ.

Giữ rõ miền đã hoàn tất và không sử dụng các ô mới chỉ có giá trị mặc định 0.

### 20.12. Thấy factorial bằng 0 rồi trả tổ hợp bằng 0

Tử và mẫu có thể cùng chứa p, còn thương sau khử khác 0. Ví dụ \(\binom61\bmod5=1\).

Điều đó yêu cầu một cách tính khác trong miền n≥p, không phải một nhánh đoán từ riêng fact[n].


## 21. Bộ ca kiểm thử theo từng điều kiện

### 21.1. Các giá trị cơ sở

Với một p nguyên tố và miền hợp lệ, kiểm:

\[
\binom00=1,
\]

\[
\binom n0=\binom nn=1,
\]

\[
\binom n1=n,
\]

\[
\binom nr=0\quad(r<0\text{ hoặc }r>n).
\]

Trong chương trình, r ngoài miền phải được xử lý trước khi truy cập invFact[r].

N=0 cần một bảng một ô và vòng nhân ngược không chạy. Không cấp bảng rỗng chỉ vì không có hệ số lớn hơn 0.

### 21.2. Modulus nguyên tố nhỏ nhất

Với p=2:

- N=0 hoặc N=1 dùng được.
- N=2 bị từ chối bởi điều kiện N<p.
- Các truy vấn hợp lệ \(\binom00,\binom10,\binom11\) đều trả 1.

Ca này kiểm số mũ p-2=0 và cách xử lý miền hợp lệ, thay vì mặc định modulus luôn là một hằng số lớn.

### 21.3. Sát biên p

Với p=5:

- N=4: bảng khả nghịch.
- N=5: không được xây bảng invFact đầy đủ theo phương pháp chuẩn.

Trong miền N=4:

\[
\binom40=1,\quad
\binom41=4,\quad
\binom42=6\equiv1,
\]

\[
\binom43=4,\quad
\binom44=1.
\]

Nếu chọn N=5 rồi mọi truy vấn nhỏ trả 0, lỗi có thể nằm ở nghịch đảo đỉnh kéo hỏng bảng, không phải ở công thức choose cho n=4.

Một quan hệ bổ sung khi p nguyên tố:

\[
\binom{p-1}{r}\equiv(-1)^r\pmod p.
\]

Có thể dùng nó làm ca kiểm dài sát biên, nhưng không cần dùng nó trong cài đặt chính.

### 21.4. Modulus hợp số khả nghịch và không khả nghịch

Hai ca riêng:

- m=35,N=4: bảng khả nghịch theo gcd, nhưng cần Euclid thay Fermat.
- m=8,N=2: 2! không khả nghịch, không có bảng invFact theo định nghĩa.

Chương trình prime-only đều in INVALID_MODULUS vì nó có hợp đồng hẹp hơn. Một phiên bản mở rộng cho modulus hợp số phải phân biệt hai ca bằng điều kiện gcd, không dựa vào việc mọi hợp số đều “cấm”.

### 21.5. Quan hệ của các bảng

Trên miền nhỏ, với mọi i:

\[
fact[0]=invFact[0]=1,
\]

\[
fact[i]=fact[i-1]i\bmod p\quad(i\ge1),
\]

\[
invFact[i-1]=invFact[i]i\bmod p\quad(i\ge1),
\]

\[
fact[i]invFact[i]\equiv1\pmod p.
\]

Các giá trị lưu phải nằm trong [0,p-1].

Một bảng toàn số 1 có thể vượt vài ca r=0 nhưng sẽ thất bại ở quan hệ factorial với i>1. Kiểm cả giá trị và truy vấn.

### 21.6. Quan hệ giữa các tổ hợp

Với các chỉ số nằm trong miền:

- Đối xứng:

\[
\binom nr=\binom n{n-r}.
\]

- Pascal:

\[
\binom nr
=
\binom{n-1}{r-1}+\binom{n-1}r.
\]

- Tổng một hàng:

\[
\sum_{r=0}^{n}\binom nr=2^n.
\]

Tất cả được so theo modulo p.

Với n=0, đẳng thức Pascal không cần được áp dụng với n-1 âm; dùng hàng cơ sở. Tổng hàng 0 vẫn bằng 1.

Các quan hệ là kiểm nhất quán, không thay hoàn toàn đối chứng độc lập: các hàm cùng sai theo một cách có thể thỏa một phần các tính chất.

### 21.7. Chỉ số sau biến đổi

Thử những bài mà:

- n+k-1 đúng bằng N.
- n+k-1 đúng bằng p.
- x+y đúng bằng N.
- Một nhóm đa thức có kích thước 0.
- Tổng kích thước nhóm khác n.
- Số hộp k=0.
- Một tọa độ hoặc số lượng âm ngoài miền mô hình.

Các ca này kiểm lớp chuyển đề về công thức. Một hàm choose đúng không ngăn người gọi tạo sai n,r.

### 21.8. Lô lớn và bộ nhớ

Thử:

- Q=0.
- Q lớn với nhiều truy vấn lặp.
- N ở cận cho phép.
- Một truy vấn cuối lô làm N lớn hơn các truy vấn trước.
- Nhiều r âm hoặc r>n.
- Modulus không nguyên tố.
- Modulus nguyên tố nhưng N≥p.

Các ca có thông báo từ chối phải tuân đúng giao diện của chương trình minh họa. Với một đề bảo đảm điều kiện hợp lệ, không tự thêm thông báo vào đầu ra mà đề không quy định.

## 22. Đối chứng bằng Pascal trên miền nhỏ

Pascal dùng cộng, không dùng nghịch đảo. Vì vậy nó là đối chứng độc lập cho phần số học bảng factorial.

Chọn một p nguyên tố nhỏ và N<p. Xây:

\[
C[0][0]=1,
\]

\[
C[n][0]=C[n][n]=1,
\]

\[
C[n][r]=(C[n-1][r-1]+C[n-1][r])\bmod p.
\]

So mọi ô hợp lệ với choose(n,r).

### 22.1. Kiểm cả phần ngoài tam giác

Thử r=-1 và r=n+1 cho mọi n nhỏ, kỳ vọng 0 theo hợp đồng.

Không đọc các ô ngoài tam giác Pascal chưa khởi tạo làm oracle. Bộ đối chứng phải tự xử lý r ngoài miền.

Cũng không dùng factorial số nguyên đầy đủ trong long long để đối chiếu tới N lớn: nó có thể tràn sớm dù kết quả tổ hợp còn vừa hoặc được lấy modulo.

### 22.2. Số nguyên chính xác cho vài ca nhỏ

Với n rất nhỏ, có thể tính tổ hợp bằng số nguyên chính xác hoặc liệt kê các tập con của một tập n phần tử:

1. Mỗi bitmask chọn một tập.
2. Đếm số bit 1.
3. Tăng số cách của kích thước đó.

Cách liệt kê tốn O(2^n) và chỉ dùng để kiểm mô hình trên n nhỏ. Nó xác nhận chọn không thứ tự và không lặp, thay vì chỉ kiểm phép tính modulo.

Nếu dùng một ngôn ngữ hoặc thư viện có số nguyên lớn làm oracle, chuyển kết quả sang modulo đúng và không đi qua số thực trung gian.

### 22.3. Kiểm đa thức bằng chuỗi các lựa chọn

Hệ số:

\[
\frac{n!}{a_1!\cdots a_k!}
\]

có thể được tính theo:

\[
\binom n{a_1}
\binom{n-a_1}{a_2}
\cdots
\binom{a_k}{a_k}.
\]

Trong cùng miền hợp lệ, hai cách phải bằng nhau.

Đây là một kiểm tra cấu trúc hữu ích, nhưng cả hai có thể dùng cùng bảng lỗi. Khi cần độc lập, đối chiếu thêm một ca nhỏ bằng liệt kê phân nhóm hoặc hoán vị đa tập thật.

### 22.4. Xác minh trường hợp không hỗ trợ

Một bài kiểm cho phương pháp prime factorial cần xác nhận:

- Không thử lấy inverse của fact[N]=0.
- Không dùng Fermat cho modulus hợp số.
- Không truy cập bảng trước khi đã xác nhận miền.
- Không trả một giá trị tổ hợp giả khi cấu trúc từ chối.

Nếu kiểm một thuật toán thay thế như Lucas hoặc Pascal, so nó với kết quả đúng của bài toán ở các ca n≥p. Việc phương pháp factorial từ chối không có nghĩa oracle phải trả “không có đáp án”.

## 23. Đọc phản hồi của hệ thống chấm

### 23.1. Wrong Answer ở n=0 hoặc r sát biên

Kiểm:

- fact[0]=1.
- Vòng ngược có ghi invFact[0] không.
- r âm/r>n được xử lý trước truy cập.
- n,r có bị đọc bằng kiểu không dấu khiến -1 biến thành một giá trị rất lớn không.
- Công thức có dùng đúng n-r không.

Nếu chỉ \(\binom n0\) và \(\binom nn\) sai, xem ô 0 và nghịch đảo factorial trước khi sửa các phép nhân còn lại.

### 23.2. Wrong Answer khi N gần modulus

Kiểm N<p và modulus thật sự nguyên tố nếu dùng Fermat.

Một bảng có fact[N]=0 không thể cứu bằng cách đặt invFact[N] về 1 hoặc một hằng số khác. Cần đổi miền bảng hoặc thuật toán.

Nếu đề cho n≥p nhưng mã không xử lý Lucas, số mũ p hoặc một phương pháp phù hợp khác, đó là thiếu điều kiện của lời giải, không phải một lỗi chỉ số nhỏ.

### 23.3. Wrong Answer với modulus hợp số

Kiểm sự tồn tại của các nghịch đảo, không chỉ cách tìm chúng.

Euclid thay Fermat giải được trường hợp nghịch đảo tồn tại; nó không tạo nghịch đảo cho 2 modulo 8.

Nếu bài cần kết quả dù mẫu factorial không khả nghịch, dùng một công thức/biểu diễn khác. Không chia các phần dư bằng phép chia nguyên.

### 23.4. Wrong Answer chỉ khi n lớn

Kiểm:

- Tích có được nâng kiểu trước không.
- Có nhân ba phần dư cùng lúc không.
- Bảng có đủ n+1 ô không.
- N chọn từ chỉ số biến đổi đầy đủ không.
- Dữ liệu của modulus trước có bị tái dùng không.

Nếu số cách cuối được lấy modulo, vẫn phải đảm bảo mọi phép trung gian vừa kiểu trước phép %.

### 23.5. Time Limit Exceeded

Kiểm có đang:

- Tính lại factorial cho mỗi truy vấn.
- Gọi pow riêng cho mọi ô invFact.
- Tính hai nghịch đảo bằng pow cho mỗi choose.
- Dựng lại bảng cho cùng modulus.
- Xây Pascal O(N²) trên miền N quá lớn.
- Thực hiện một thuật toán ngoài bảng có số lần gọi choose quá nhiều.

Phương pháp đúng có một lần xây fact, một lần lấy inverse đỉnh và một lượt nhân ngược. Phần truy vấn bảng không cần lũy thừa.

### 23.6. Memory Limit Exceeded hoặc Runtime Error

Kiểm số ô của hai bảng cùng các bản ghi đã lưu.

Nếu N quá lớn, một truy vấn O(1) sau bảng không phải phương pháp khả thi. Có thể cần công thức theo r nhỏ, xử lý offline theo hàng Pascal cho miền nhỏ, Lucas phù hợp hoặc một hướng khác.

Với lỗi truy cập, kiểm n-r, r âm, vòng ngược và cận n. Tăng bảng tùy ý không sửa được trường hợp n≥p làm nghịch đảo không tồn tại.

## 24. Bài tập tự thực hành

### 24.1. Đề bài

**Bài 1 — Xây bảng nhỏ.**

Với p=11,N=5:

1. Tính fact[0..5].
2. Tìm inverse của fact[5].
3. Nhân ngược để có invFact[0..5].
4. Tính \(\binom52\) và \(P(5,2)\) modulo 11.
5. Kiểm fact[i]·invFact[i] modulo 11 cho mọi i.

**Bài 2 — Kiểm điều kiện.**

Với từng cặp (m,N), xác định:

- Bảng factorial có xây được không?
- Bảng inverse factorial đầy đủ có tồn tại không?
- Nếu tồn tại, có dùng Fermat với số mũ m-2 được không?

Các cặp:

\[
(7,6),\quad(7,7),\quad(35,4),\quad(35,5),\quad(8,1),\quad(8,2).
\]

**Bài 3 — Chỉ số sau biến đổi.**

Có 8 vật giống nhau và 4 hộp phân biệt.

1. Số cách phân phối không âm là tổ hợp nào?
2. Cần bảng tới chỉ số bao nhiêu?
3. Nếu mọi hộp phải có ít nhất một vật, công thức đổi thế nào?
4. Với p=11, cách factorial chuẩn có nhận toàn bộ truy vấn câu 1 không?
5. Với p=13, tính hai số cách modulo p.

**Bài 4 — Đường đi.**

Đi từ (0,0) tới (4,3) chỉ bằng bước phải hoặc lên.

1. Tổng số đường là bao nhiêu?
2. Có bao nhiêu đường đi qua (2,1)?
3. Tính hai kết quả modulo 11.
4. Chỉ cần bảng tới max(4,3)=4 có đủ không?
5. Nếu điểm bắt buộc là (5,1), số đường qua đó là bao nhiêu?

**Bài 5 — Khi factorial không khả nghịch.**

Modulo 5:

1. Vì sao invFact[5] không tồn tại?
2. Tính \(\binom50,\binom51,\binom61\) bằng giá trị nguyên.
3. Có thể trả 0 cho mọi n≥5 không?
4. Dùng Lucas tính \(\binom83\bmod5\).
5. Vì sao dùng Lucas với p khoảng một tỷ chưa tự cho một bảng khả thi?

**Bài 6 — Hoán vị đa tập và xác suất.**

1. Tính số cách xếp AABBC rồi lấy modulo 17.
2. Chọn đều một tập 2 phần tử trong 6 phần tử phân biệt, có 3 phần tử tốt. Tính xác suất hai phần tử đều tốt dưới dạng phân số tối giản.
3. Tính biểu diễn xác suất đó modulo 17.
4. Số dư ở câu 3 có phải một xác suất thập phân hoặc phần trăm không?
5. Nếu mẫu số nguyên dương chia hết cho modulus nguyên tố, có được gán nghịch đảo của phần dư 0 bằng 0 không?

**Bài 7 — Sửa một đoạn mã.**

Một tác giả viết:

~~~cpp
fact[0] = 1;
for (int i = 1; i <= N; ++i) {
    fact[i] = fact[i - 1] * i % mod;
}

invFact[N] = powerMod(fact[N], mod - 2, mod);

for (int i = N; i >= 0; --i) {
    invFact[i - 1] = invFact[i] * (i - 1) % mod;
}

return fact[n] * invFact[r] * invFact[n - r] % mod;
~~~

Các mảng có kiểu int.

Nêu những điều kiện còn phải kiểm và những lỗi cài đặt cần sửa, không chỉ sửa một dấu bằng trong vòng lặp.

### 24.2. Gợi ý

- Bài 1: 5!=120≡10 modulo 11.
- Bài 2: bảng factorial luôn là dãy phần dư; câu hỏi nghịch đảo là một điều kiện khác.
- Bài 3: công thức không âm có n+k-1 ở hàng trên.
- Bài 4: đường qua điểm là tích hai chặng.
- Bài 5: n≥p không có nghĩa mọi tổ hợp đều chia hết p.
- Bài 6: số dư của một phân số là phép biểu diễn đại số, không phải giá trị thực.
- Bài 7: kiểm modulus, miền N, kiểu phép nhân, vòng ngược và chỉ số truy vấn.

### 24.3. Lời giải đối chiếu

**Bài 1.**

\[
fact=[1,1,2,6,2,10].
\]

Nghịch đảo của 10 modulo 11 là 10. Nhân ngược:

\[
invFact=[1,1,6,2,6,10].
\]

Ví dụ:

\[
invFact[4]=10\cdot5\bmod11=6,
\]

\[
invFact[3]=6\cdot4\bmod11=2.
\]

\[
\binom52=10\pmod{11},
\]

\[
P(5,2)=20\equiv9\pmod{11}.
\]

Mỗi tích tương ứng fact[i]·invFact[i] bằng 1 modulo 11, kể cả i=0.

**Bài 2.**

Bảng factorial theo modulo có thể xây cho mọi cặp bằng nhân và lấy phần dư, nếu kích thước và số học phù hợp. Điều kiện khác nhau nằm ở bảng nghịch đảo:

| m,N | InvFact đầy đủ tồn tại? | Dùng Fermat m-2? |
|---|---|---|
| 7,6 | Có | Có |
| 7,7 | Không | Không |
| 35,4 | Có | Không; dùng Euclid phù hợp |
| 35,5 | Không | Không |
| 8,1 | Có, mọi factorial bằng 1 | Không áp dụng định lý Fermat cho modulus 8 |
| 8,2 | Không | Không |

Ở m=8,N=1, lũy thừa của 1 có thể tình cờ cho đúng 1, nhưng điều đó không làm quy tắc Fermat thành một định lý cho modulus hợp số.

**Bài 3.**

Không âm:

\[
\binom{8+4-1}{4-1}=\binom{11}{3}=165.
\]

Cần bảng tới 11.

Mỗi hộp ít nhất một vật:

\[
\binom{8-1}{4-1}=\binom73=35.
\]

Với p=11, truy vấn đầu không thuộc miền N<p. Điều đó không phủ nhận phần dư 165 modulo 11 bằng 0.

Với p=13, hai hàng trên 11 và 7 đều dưới p:

\[
165\bmod13=9,
\]

\[
35\bmod13=9.
\]

Hai kết quả cùng dư không có nghĩa hai số cách nguyên bằng nhau.

**Bài 4.**

Tổng:

\[
\binom74=35.
\]

Qua (2,1):

\[
\binom32\binom42=3\cdot6=18.
\]

Modulo 11:

\[
35\equiv2,\qquad18\equiv7.
\]

Cần bảng tới 7, không chỉ 4. Điểm (5,1) nằm ngoài miền tọa độ cần đi tới, nên không có đường chỉ phải/lên nào đi qua rồi trở về (4,3).

**Bài 5.**

5! chứa thừa số 5, phần dư 0 không có nghịch đảo modulo 5.

Các giá trị:

\[
\binom50=1,\qquad
\binom51\equiv0,\qquad
\binom61\equiv1\pmod5.
\]

Không thể trả 0 cho mọi n≥5.

Với \(8=(13)_5\) và \(3=(03)_5\):

\[
\binom83
\equiv\binom33\binom10=1\pmod5.
\]

Nếu p khoảng một tỷ, bảng tới p-1 cần quá nhiều ô cho nhiều giới hạn thi đấu. Lucas chỉ phân rã truy vấn thành các tổ hợp chữ số; còn phải chọn cách tính các tổ hợp chữ số trong thời gian và bộ nhớ cho phép.

**Bài 6.**

Số cách xếp:

\[
5!/(2!2!)=30\equiv13\pmod{17}.
\]

Xác suất:

\[
\frac{\binom32}{\binom62}=\frac3{15}=\frac15.
\]

Modulo 17, inverse của 5 là 7, nên biểu diễn bằng 7.

Số 7 đó là một phần tử của hệ số dư, không phải 7% hoặc một xác suất thực lớn hơn 1.

Không có nghịch đảo của phần dư 0 modulo p>1. Nếu một cách viết phân số tạo 0/0 theo modulo, cần giữ thêm thông tin khử hoặc chọn phương pháp phù hợp; không tự quy định inverse(0)=0.

**Bài 7.**

Cần kiểm modulus nguyên tố nếu dùng Fermat và bảo đảm \(0\le N<mod\), đồng thời bảng có N+1 ô. Trong một phiên bản hợp số, cần kiểm gcd(N!,mod)=1 và dùng cách lấy inverse phù hợp.

Các lỗi mã:

- Tích hai int có thể tràn; nâng kiểu trước nhân.
- Vòng ngược chỉ chạy i≥1, không ghi ô -1.
- Nhân ngược với i, không phải i-1.
- Kiểm r<0 hoặc r>n trước truy cập.
- Kiểm n nằm trong bảng.
- Rút gọn giữa các phép nhân truy vấn, tránh tích ba phần dư.
- Giữ fact[0]=1 và invFact[0] đúng sau vòng ngược.
- Với modulus lớn hơn cận nhân 64 bit an toàn, dùng mulMod phù hợp.

Sửa riêng vòng lặp không giải quyết nghịch đảo không tồn tại nếu N≥mod hoặc modulus không thỏa điều kiện.

## 25. Quy trình áp dụng trong bài thi

1. Chứng minh công thức đếm và xác định có phân biệt thứ tự, bản sao hay nhóm không.
2. Tính chỉ số tổ hợp lớn nhất sau mọi phép biến đổi.
3. Kiểm modulus và tính khả nghịch của các giai thừa cần dùng.
4. Với cấu hình chuẩn, giữ p nguyên tố và N<p.
5. Chọn kiểu nhân theo modulus, rút gọn giữa các tích.
6. Xây fact tiến, lấy inverse một lần ở đỉnh và nhân invFact ngược.
7. Trả r ngoài miền bằng 0 trước khi lập chỉ số; giữ n trong miền bảng.
8. Tái dùng bảng chỉ khi modulus và dữ liệu của nó nhất quán.
9. Nếu điều kiện không thỏa, chọn một phương pháp khác theo n,r,p và số truy vấn.
10. Đối chiếu Pascal trên miền nhỏ cùng các ca n=0,N=p-1,N=p.

Ba quan hệ cần nhớ cùng điều kiện là:

\[
\boxed{fact[i]=fact[i-1]i\bmod p}
\]

\[
\boxed{invFact[i-1]=invFact[i]i\bmod p}
\]

và:

\[
\boxed{
\binom nr
\equiv fact[n]\,invFact[r]\,invFact[n-r]\pmod p
}
\]

khi các giai thừa trong mẫu khả nghịch và các chỉ số nằm trong bảng.

Tiền xử lý biến nhiều phép tính tổ hợp lặp lại thành truy vấn nhanh. Tính đúng của nó bắt đầu từ việc các nghịch đảo thật sự tồn tại, rồi mới tới công thức, vòng lặp và kích thước mảng.
