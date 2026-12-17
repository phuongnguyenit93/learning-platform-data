# Xây dựng rolling hash và truy vấn hash đoạn

## 1. Bài toán: so sánh nhiều đoạn mà không đọc lại từng ký tự

Cho một chuỗi S không đổi và nhiều truy vấn. Mỗi truy vấn chọn hai đoạn của S rồi hỏi chúng có bằng nhau không.

Ví dụ:

~~~text
S = abracadabra
~~~

Các đoạn nửa mở \([0,4)\) và \([7,11)\) đều là `abra`.

So trực tiếp hai đoạn dài L tốn \(O(L)\). Với nhiều truy vấn trên những đoạn dài, tổng thời gian có thể đạt \(O(Qn)\), trong đó n là độ dài chuỗi và Q là số truy vấn.

Rolling hash biểu diễn một dãy ký tự bằng một giá trị số. Nhờ tiền xử lý prefix hash và lũy thừa, có thể lấy hash của một đoạn bất kỳ trong \(O(1)\).

Ứng dụng thường gặp:

- So sánh nhiều đoạn con trên chuỗi tĩnh.
- Tìm mẫu bằng cách so hash các cửa sổ cùng độ dài.
- Ghép hash của hai dãy mà không ghép dữ liệu thật.
- Hỗ trợ tìm tiền tố chung dài nhất bằng tìm kiếm nhị phân.
- So đoạn với đoạn đảo để kiểm tra đối xứng.

Đổi lại, hash có thể va chạm: hai đoạn khác nhau vẫn có thể có cùng giá trị. Vì vậy phải hiểu rõ cả công thức, cách cài số học lẫn mức bảo đảm của lời giải.

## 2. Quy ước đoạn và mã hóa ký tự

Trong toàn bài:

- Chỉ số chuỗi bắt đầu từ 0.
- Đoạn \([l,r)\) chứa các vị trí \(l,l+1,\ldots,r-1\).
- Độ dài đoạn là \(r-l\).
- Điều kiện hợp lệ: \(0\le l\le r\le n\).
- Đoạn \([l,l)\) là đoạn rỗng.

Ví dụ:

~~~text
S = abac
~~~

| Đoạn | Nội dung | Độ dài |
|---|---|---:|
| [0,1) | a | 1 |
| [1,4) | bac | 3 |
| [0,4) | abac | 4 |
| [2,2) | Rỗng | 0 |

Nếu đề cho đoạn đóng \([L,R]\) đánh số từ 1, đổi một lần ở biên đầu vào:

\[
[L,R]_{\text{1-based}}
\longrightarrow
[L-1,R)_{\text{0-based}}.
\]

Sau đó dùng một quy ước thống nhất trong toàn bộ chương trình.

### 2.1. Ký tự phải được chuyển thành số nhất quán

Gọi \(c_i\) là mã số của S[i].

Nếu dữ liệu chỉ gồm chữ thường, có thể dùng:

\[
a\mapsto1,\ b\mapsto2,\ldots,z\mapsto26.
\]

Nếu dữ liệu gồm các byte bất kỳ, mã C++ có thể dùng:

~~~cpp
int value = static_cast<unsigned char>(s[i]) + 1;
~~~

Giá trị nằm trong khoảng 1 đến 256. Chuyển qua `unsigned char` tránh việc một byte lớn bị đọc thành số âm trên môi trường có `char` mang dấu.

Việc dùng mã khác 0 giúp tránh các trường hợp đệm số 0 đơn giản. Nó không loại bỏ va chạm và không làm điều kiện bằng độ dài trở nên thừa.

### 2.2. Byte khác ký tự hiển thị

Mã minh họa dùng `std::string`, nên n và các chỉ số được tính theo byte.

Với ASCII, một ký tự tương ứng một byte. Với UTF-8, một ký tự hiển thị có thể chiếm nhiều byte. Nếu đề yêu cầu chỉ số theo mã Unicode, cần giải mã thành một dãy phần tử phù hợp rồi áp dụng cùng công thức hash trên dãy đó.

Không tự đổi hoa/thường, bỏ dấu cách hoặc chuẩn hóa dữ liệu nếu đề yêu cầu so đúng nội dung ban đầu.

## 3. Hash đa thức theo cách Horner

Chọn:

- Một modulus M.
- Một base B.
- Cách mã hóa ký tự \(c_i\).

Định nghĩa hash của dãy dài k:

\[
h(c_0c_1\ldots c_{k-1})
=
c_0B^{k-1}+c_1B^{k-2}+\cdots+c_{k-2}B+c_{k-1}
\pmod M.
\]

Ký tự bên trái mang số mũ lớn hơn. Hash của dãy rỗng bằng 0.

Có thể tính lần lượt bằng Horner:

\[
h_{\text{mới}}
=
(h_{\text{cũ}}\cdot B+c_{\text{mới}})\bmod M.
\]

Ví dụ với mã a = 1, b = 2, c = 3:

\[
h(\text{abc})
=
(1\cdot B+2)\cdot B+3
=
B^2+2B+3
\pmod M.
\]

Đây là một đa thức được lấy giá trị tại B rồi rút gọn theo M. Không phải phép mã hóa một-một của mọi chuỗi.

### 3.1. Chọn base và modulus theo vai trò

Trong cách cài phổ biến:

- M là một số nguyên tố lớn.
- \(1<B<M\).
- B thường lớn hơn các mã ký tự để tránh một số trùng biểu diễn quá đơn giản trước khi lấy modulo.
- Có thể chọn B ngẫu nhiên trong một miền hợp lệ.

Mã trong bài dùng hai modulus:

\[
M_1=1\,000\,000\,007,\qquad
M_2=1\,000\,000\,009.
\]

Mỗi modulus đi kèm một base được chọn riêng. Mọi đoạn muốn so với nhau phải dùng **cùng bộ tham số tương ứng**.

Tính nguyên tố không cần thiết chỉ để thực hiện công thức cộng, nhân và truy vấn đoạn. Nó có ích cho các lập luận xác suất dựa trên đa thức trên trường và cho những biến thể cần nghịch đảo modulo.

### 3.2. Không nhầm hash với số nguyên biểu diễn chuỗi

Nếu không lấy modulo, giá trị đa thức tăng theo hàm mũ và nhanh chóng vượt kiểu số nguyên.

Lấy modulo giữ giá trị trong miền hữu hạn, nhưng chính việc nén vào miền hữu hạn làm va chạm không thể tránh hoàn toàn.

Có vô hạn chuỗi hữu hạn trên một bảng chữ cái không rỗng nhưng chỉ có M giá trị hash. Vì vậy không tồn tại bảo đảm “khác chuỗi thì khác hash” cho công thức một modulus này.

## 4. Prefix hash và bảng lũy thừa

Với chuỗi S dài n, tạo hai mảng dài \(n+1\).

### 4.1. Mảng lũy thừa

Đặt:

\[
P[0]=1,
\]

\[
P[i+1]=P[i]\cdot B\bmod M.
\]

Khi đó:

\[
P[k]=B^k\bmod M.
\]

Phải khởi tạo P[0] bằng 1. Nếu để mặc định 0, mọi lũy thừa sau đều bằng 0 và công thức truy vấn mất ý nghĩa.

### 4.2. Mảng hash tiền tố

Đặt:

\[
H[0]=0,
\]

\[
H[i+1]=(H[i]\cdot B+c_i)\bmod M.
\]

Khi đó H[i] là hash của đoạn \([0,i)\), tức i ký tự đầu.

| Chỉ số mảng | Ý nghĩa |
|---|---|
| H[0] | Hash của tiền tố rỗng |
| H[1] | Hash của S[0] |
| H[2] | Hash của S[0..1] |
| H[n] | Hash của toàn bộ S |

Mảng H có thêm phần tử đầu cho tiền tố rỗng. Vì thế H[r] dùng trực tiếp cho đoạn kết thúc trước r.

Cả hai mảng được xây trong:

\[
O(n)\text{ thời gian},\qquad O(n)\text{ bộ nhớ}.
\]

## 5. Suy ra công thức hash đoạn

Ta muốn lấy hash của \([l,r)\) theo đúng cách biểu diễn như một chuỗi độc lập, không phụ thuộc vị trí l trong S.

Tiền tố \([0,r)\) là phép ghép:

\[
S[0..l-1]\ +\ S[l..r-1].
\]

Phần \([0,l)\) bị đẩy sang trái \(r-l\) bậc khi ghép thêm đoạn sau. Do đó:

\[
H[r]
\equiv
H[l]\cdot B^{r-l}+h(S[l..r-1])
\pmod M.
\]

Chuyển vế:

\[
\boxed{
h(l,r)
=
\left(H[r]-H[l]\cdot P[r-l]\right)\bmod M
}.
\]

Đây là công thức quan trọng nhất của truy vấn hash đoạn.

### 5.1. Vì sao hai đoạn ở hai vị trí khác nhau so được trực tiếp?

Trong h(l,r), ký tự đầu của đoạn mang số mũ \(r-l-1\), còn ký tự cuối mang số mũ 0.

Vì vậy hash đã được biểu diễn theo độ dài của chính đoạn, không còn phụ thuộc l. Hai đoạn bằng nhau và dùng cùng B, M, cách mã hóa sẽ cho cùng hash dù nằm ở hai vị trí khác nhau.

Không cần nhân thêm để căn vị trí và không cần nghịch đảo modulo trong cách đặt số mũ này.

### 5.2. Đoạn rỗng

Với l = r:

\[
h(l,l)=H[l]-H[l]\cdot P[0]=0.
\]

Mọi đoạn rỗng có cùng hash và cùng độ dài 0, đúng với ý nghĩa so sánh.

Đoạn không rỗng cũng có thể có hash bằng 0 do modulo. Do đó không dùng giá trị 0 để kết luận một đoạn là rỗng; dùng độ dài.

### 5.3. Cẩn thận với phần dư âm

Trong C++, phép `%` có thể cho phần dư âm khi số bị chia âm.

Sau khi tính tích đã modulo, dùng:

~~~cpp
long long removed = 1LL * H[l] * P[r - l] % MOD;
long long result = (H[r] - removed + MOD) % MOD;
~~~

Vì H[r] và removed đều trong \([0,M-1]\), hiệu nằm trong \([-(M-1),M-1]\). Cộng M một lần là đủ trước khi lấy phần dư.

Không suy rộng rằng “cộng M một lần luôn đủ” cho bất kỳ biểu thức nào. Nếu chưa rút gọn các số hạng, biểu thức có thể âm nhiều hơn M.

## 6. Ví dụ số nhỏ để kiểm tra bằng tay

Dùng:

\[
B=10,\qquad M=101
\]

và mã a = 1, b = 2, c = 3.

Đây là bộ tham số nhỏ để quan sát phép tính, không phải lựa chọn cho dữ liệu lớn.

Cho:

~~~text
S = abac
~~~

| i | Tiền tố [0,i) | H[i] | P[i] |
|---|---|---:|---:|
| 0 | Rỗng | 0 | 1 |
| 1 | a | 1 | 10 |
| 2 | ab | 12 | 100 |
| 3 | aba | 20 | 91 |
| 4 | abac | 1 | 1 |

Ví dụ H[3]:

\[
(12\cdot10+1)\bmod101=121\bmod101=20.
\]

### 6.1. Truy vấn [1,4), tức bac

Độ dài bằng 3:

\[
h(1,4)
=
(1-1\cdot91)\bmod101
=
-90\bmod101.
\]

Chuẩn hóa về \([0,100]\):

\[
h(1,4)=11.
\]

Tính trực tiếp:

\[
h(\text{bac})
=
2\cdot10^2+1\cdot10+3
=
213
\equiv11\pmod{101}.
\]

Hai cách khớp nhau.

### 6.2. Hai đoạn bằng nhau ở vị trí khác nhau

Đoạn \([0,1)\) và \([2,3)\) đều là a.

\[
h(0,1)=1,
\]

\[
h(2,3)
=
(20-12\cdot10)\bmod101
=
-100\bmod101
=
1.
\]

Điểm bắt đầu khác nhau không làm thay đổi hash của nội dung đoạn.

### 6.3. Kiểm tra đoạn rỗng

Với \([2,2)\):

\[
h(2,2)
=
12-12\cdot1
=
0.
\]

Ba phép tính trên nên được hiểu trước khi chuyển sang hai modulus hoặc ứng dụng tìm kiếm.


## 7. So sánh đoạn và hiểu đúng va chạm

Muốn so hai đoạn A, B:

1. Nếu độ dài khác nhau, kết luận khác nhau.
2. Nếu độ dài bằng nhau nhưng hash khác nhau, kết luận khác nhau.
3. Nếu độ dài và hash đều bằng nhau, coi là ứng viên bằng nhau; vẫn có khả năng va chạm.

Chiều suy luận chắc chắn là:

\[
A=B\implies h(A)=h(B).
\]

Chiều ngược lại không luôn đúng.

### 7.1. Ví dụ va chạm cùng độ dài

Dùng mã a = 1, b = 2, c = 3, base B = 5 và modulus M = 7.

\[
h(\text{aa})=(1\cdot5+1)\bmod7=6.
\]

\[
h(\text{bc})=(2\cdot5+3)\bmod7=6.
\]

Hai chuỗi khác nhau, cùng độ dài và cùng hash.

Vì thế kiểm tra độ dài là cần thiết nhưng không giải quyết hết va chạm. Một bộ tham số nhỏ có thể cho nhiều va chạm ngay trên các chuỗi rất ngắn.

### 7.2. Hash kép

Tính hai hash:

\[
h_1(X)\pmod{M_1},
\qquad
h_2(X)\pmod{M_2}.
\]

Đại diện một đoạn bằng:

\[
(\text{độ dài},h_1,h_2).
\]

Chỉ coi hai đoạn có thể bằng nhau khi cả ba thành phần bằng nhau.

Hai modulus làm miền giá trị lớn hơn và giảm rủi ro va chạm trong cách dùng thông thường. Tuy nhiên, đây vẫn là phép nén hữu hạn; không phải chứng minh hai chuỗi bằng nhau.

Không gộp hai hash bằng cách cộng đơn giản `h1 + h2` rồi chỉ so tổng. Nhiều cặp khác nhau có cùng tổng, làm mất thông tin của hash kép. Có thể giữ nguyên hai số trong một struct như chương trình ở mục 9.

### 7.3. Vai trò của base ngẫu nhiên

Một base cố định cho kết quả hoàn toàn xác định với mọi đầu vào. Không thể gán xác suất va chạm cho một cặp chuỗi cụ thể chỉ bằng câu “modulus khoảng một tỷ”.

Khi base được chọn ngẫu nhiên, có thể phân tích xác suất trên phép chọn base, với dữ liệu được xem là cố định độc lập với lựa chọn đó.

Cho hai chuỗi khác nhau cùng độ dài L. Hiệu hai đa thức hash là một đa thức khác 0, bậc không quá \(L-1\), trên trường modulo số nguyên tố M.

Nếu B được chọn đều từ một tập D các phần tử hợp lệ, số nghiệm của đa thức trong D không quá bậc. Suy ra:

\[
\Pr[h(A)=h(B)]
\le
\min\left(1,\frac{L-1}{|D|}\right).
\]

Đây là một cận trên; không khẳng định xác suất luôn bằng giá trị đó.

Với hai modulus và **hai lựa chọn base độc lập**, hai điều kiện va chạm của một cặp chuỗi cố định có thể được chặn bằng tích hai cận tương ứng. Nếu dùng cùng một base cho cả hai modulus, không tự nhân hai xác suất như thể chúng độc lập.

Mã trong bài lấy hai base riêng bằng bộ sinh giả ngẫu nhiên. Lập luận xác suất lý tưởng giả sử các lần chọn đều và độc lập; bộ sinh giả ngẫu nhiên phục vụ cách cài thực tế, không biến hash thành một phép kiểm chứng tuyệt đối.

### 7.4. Nhiều phép so làm tăng rủi ro tổng

Nếu một thuật toán thực hiện K phép so khác nhau, cần xét rủi ro có **ít nhất một** phép so bị va chạm.

Với một tập phép so cố định, có thể dùng cận hợp:

\[
\Pr[\text{có va chạm trong các phép so}]
\le
\sum_{i=1}^{K}
\Pr[\text{va chạm ở phép so }i].
\]

Không cần các sự kiện độc lập để dùng cận hợp.

Nếu phân nhóm N chuỗi bằng hash, số cặp có thể xung đột là tới \(N(N-1)/2\), không chỉ N. Vì vậy phải đánh giá theo cách sử dụng thực tế, độ dài chuỗi và số phép so, thay vì chỉ nhìn kích thước một modulus.

### 7.5. Khi nào cần xác minh trực tiếp?

Nếu đề bắt buộc kết quả chính xác tuyệt đối, có thể dùng hash để loại nhanh các trường hợp khác nhau rồi so từng phần tử khi hash bằng nhau.

Cách này loại va chạm khỏi kết quả cuối, nhưng thời gian tệ nhất có thể trở lại lớn: nhiều đoạn thật sự bằng nhau vẫn cần được so trực tiếp.

Với bài tìm một mẫu chính xác, KMP cung cấp một lựa chọn tuyến tính không có va chạm. Với nhiều truy vấn chuỗi tĩnh, những cấu trúc xác định khác có thể phù hợp hơn nếu đề không cho phép rủi ro của hashing.

Lựa chọn rolling hash cần được nêu đúng là lời giải dùng so khớp hash, không trình bày hash bằng nhau như một chứng minh toán học rằng nội dung bằng nhau.

## 8. Kiểu số và các bất biến khi cài đặt

### 8.1. Ép kiểu trước phép nhân

Với modulus khoảng \(10^9\), tích của hai số đã modulo có thể gần \(10^{18}\).

`int` không đủ cho tích. Dùng:

~~~cpp
1LL * a * b % MOD
~~~

Tiền tố `1LL` làm phép nhân được thực hiện trong `long long`.

Cách sau không an toàn:

~~~cpp
long long product = a * b;
~~~

Nếu a và b là `int`, phép nhân có thể tràn trong `int` trước khi gán sang `long long`.

Với hai modulus của bài, các tích của hai số trong \([0,M-1]\) và các phép cộng nhỏ trong công thức đều vừa `long long`.

Nếu đổi sang modulus gần giới hạn 64 bit, phải đánh giá lại phép nhân; không mang nguyên kết luận trên sang bộ tham số khác.

### 8.2. Giá trị lưu trong mảng luôn đã modulo

Sau mỗi lần cập nhật, giữ:

\[
0\le H[i]<M,\qquad 0\le P[i]<M.
\]

Điều này vừa giới hạn số trung gian, vừa làm phép chuẩn hóa hiệu dễ kiểm soát.

Không xây lũy thừa bằng số nguyên thông thường rồi chỉ lấy modulo lúc truy vấn. Lũy thừa đã tràn trước khi được rút gọn sẽ không còn đúng.

### 8.3. Các chuỗi muốn so phải có cùng tham số

Nếu xây hai đối tượng hash cho hai chuỗi khác nhau, phải truyền cùng:

- Cách mã hóa.
- Modulus thứ nhất và thứ hai.
- Base thứ nhất và thứ hai.
- Quy ước hướng số mũ.

Hai chuỗi giống nhau nhưng dùng base khác nhau thường có hash khác nhau. Việc mỗi đối tượng tự chọn base riêng sẽ làm phép so giữa chúng không còn có ý nghĩa.

Nên chọn bộ tham số một lần rồi truyền vào các đối tượng cần so. Trong chương trình dưới đây chỉ có một chuỗi, nhưng thiết kế constructor vẫn nhận base từ bên ngoài để thể hiện quy tắc đó.

## 9. Chương trình C++17 hoàn chỉnh

### 9.1. Đề bài minh họa

Đọc:

1. Dòng đầu là chuỗi S, có thể rỗng hoặc chứa dấu cách.
2. Số nguyên Q.
3. Q truy vấn, mỗi truy vấn gồm \(l_1,r_1,l_2,r_2\).

Các đoạn dùng chỉ số 0 và quy ước nửa mở. Mọi truy vấn hợp lệ:

\[
0\le l_i\le r_i\le n.
\]

Giới hạn:

\[
0\le n\le1\,000\,000,\qquad
0\le Q\le200\,000.
\]

Chuỗi gồm các ký tự ASCII in được; ký tự xuống dòng phân cách dữ liệu, không thuộc S.

Với mỗi truy vấn, in:

- `YES` nếu độ dài và cả hai hash bằng nhau.
- `NO` trong trường hợp còn lại.

Đây là chương trình so khớp bằng hash kép. Kết quả `YES` có rủi ro va chạm; `NO` xác nhận hai đoạn khác nhau nếu mã và tham số được dùng đúng.

### 9.2. Mã nguồn

~~~cpp
#include <cassert>
#include <chrono>
#include <iostream>
#include <random>
#include <string>
#include <utility>
#include <vector>

using namespace std;

struct HashValue {
    int length;
    int first;
    int second;

    bool operator==(const HashValue& other) const {
        return length == other.length
            && first == other.first
            && second == other.second;
    }
};

class RollingHash {
public:
    static constexpr int MOD1 = 1'000'000'007;
    static constexpr int MOD2 = 1'000'000'009;

    RollingHash(const string& s, int base1, int base2)
        : n_(static_cast<int>(s.size())),
          base1_(base1),
          base2_(base2),
          prefix1_(n_ + 1, 0),
          prefix2_(n_ + 1, 0),
          power1_(n_ + 1, 0),
          power2_(n_ + 1, 0) {
        assert(256 < base1_ && base1_ < MOD1);
        assert(256 < base2_ && base2_ < MOD2);

        power1_[0] = 1;
        power2_[0] = 1;

        for (int i = 0; i < n_; ++i) {
            int value = static_cast<unsigned char>(s[i]) + 1;

            power1_[i + 1] = static_cast<int>(
                1LL * power1_[i] * base1_ % MOD1
            );
            power2_[i + 1] = static_cast<int>(
                1LL * power2_[i] * base2_ % MOD2
            );

            prefix1_[i + 1] = static_cast<int>(
                (1LL * prefix1_[i] * base1_ + value) % MOD1
            );
            prefix2_[i + 1] = static_cast<int>(
                (1LL * prefix2_[i] * base2_ + value) % MOD2
            );
        }
    }

    HashValue get(int left, int right) const {
        assert(0 <= left && left <= right && right <= n_);

        int length = right - left;

        long long removed1 =
            1LL * prefix1_[left] * power1_[length] % MOD1;
        long long removed2 =
            1LL * prefix2_[left] * power2_[length] % MOD2;

        int value1 = static_cast<int>(
            (prefix1_[right] - removed1 + MOD1) % MOD1
        );
        int value2 = static_cast<int>(
            (prefix2_[right] - removed2 + MOD2) % MOD2
        );

        return {length, value1, value2};
    }

    bool equal(
        int left1, int right1,
        int left2, int right2
    ) const {
        return get(left1, right1) == get(left2, right2);
    }

private:
    int n_;
    int base1_;
    int base2_;
    vector<int> prefix1_;
    vector<int> prefix2_;
    vector<int> power1_;
    vector<int> power2_;
};

pair<int, int> chooseBases() {
    mt19937_64 generator(
        chrono::steady_clock::now().time_since_epoch().count()
    );

    uniform_int_distribution<int> distribution1(
        257, RollingHash::MOD1 - 2
    );
    uniform_int_distribution<int> distribution2(
        257, RollingHash::MOD2 - 2
    );

    int base1 = distribution1(generator);
    int base2 = distribution2(generator);

    return {base1, base2};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    if (!getline(cin, s)) {
        return 0;
    }

    int queryCount;
    if (!(cin >> queryCount)) {
        return 0;
    }

    auto bases = chooseBases();
    RollingHash hash(s, bases.first, bases.second);

    for (int query = 0; query < queryCount; ++query) {
        int left1, right1, left2, right2;
        cin >> left1 >> right1 >> left2 >> right2;

        cout << (
            hash.equal(left1, right1, left2, right2)
                ? "YES"
                : "NO"
        ) << '\n';
    }

    return 0;
}
~~~

### 9.3. Ví dụ đầu vào

~~~text
abracadabra
5
0 4 7 11
0 3 7 10
0 4 3 7
2 2 11 11
0 1 0 2
~~~

Đầu ra mong đợi:

~~~text
YES
YES
NO
YES
NO
~~~

Giải thích:

- `abra` bằng `abra`.
- `abr` bằng `abr`.
- `abra` khác `acad`.
- Hai đoạn rỗng bằng nhau.
- Hai đoạn có độ dài khác nhau nên khác nhau, dù không cần xét hash.

Các dòng `YES` cho đoạn thật sự bằng nhau luôn nhất quán với hàm hash. Như mọi phép thử bằng hash, dòng `NO` cho hai đoạn khác nhau dựa vào việc không xảy ra va chạm của cặp hash trong lần chạy.

### 9.4. Các quyết định trong mã

- `getline` giữ dấu cách và biểu diễn được chuỗi rỗng.
- HashValue lưu cả độ dài, tránh quên kiểm tra điều kiện này khi so.
- Base được chọn một lần cho cả cấu trúc, không đổi giữa các truy vấn.
- Mảng có n + 1 phần tử cho cả tiền tố rỗng và lũy thừa \(B^n\).
- Các phép nhân được nâng lên `long long` trước khi thực hiện.
- Kết quả hiệu được chuẩn hóa về khoảng hợp lệ.
- Không tạo substring khi trả lời truy vấn.

`assert` biểu diễn điều kiện chỉ số và base hợp lệ trong quá trình phát triển. Đề bài đã bảo đảm các chỉ số hợp lệ; nó không thay thế việc thiết kế đúng quy ước đoạn.

Để tái hiện một lỗi cục bộ, có thể tạm dùng một cặp base cố định hợp lệ hoặc ghi lại cặp base đã chọn trong môi trường kiểm tra. Không in thông tin gỡ lỗi vào luồng kết quả mà hệ thống chấm yêu cầu.

## 10. Phân tích chi phí

Tiền xử lý bốn mảng mất \(O(n)\).

Mỗi lần lấy hash đoạn dùng số phép cộng, nhân và modulo cố định. So hai đoạn mất \(O(1)\).

Với Q truy vấn:

\[
\boxed{\text{thời gian}=O(n+Q)}.
\]

Bốn vector `int` có tổng \(4(n+1)\) phần tử. Nếu `int` chiếm 4 byte, riêng chúng dùng khoảng \(16(n+1)\) byte; còn có chuỗi đầu vào và chi phí nhỏ của đối tượng.

Do đó:

\[
\boxed{\text{bộ nhớ}=O(n)}.
\]

Với \(n=10^6\), bốn mảng khoảng 16 triệu byte, chưa gồm chuỗi và các phần phụ. Cần đối chiếu giới hạn bộ nhớ thật của đề, không chỉ ghi ký hiệu \(O(n)\).

Chương trình không lưu toàn bộ Q truy vấn hoặc Q kết quả; nó xử lý và xuất từng truy vấn.


## 11. Ghép hash của hai dãy

Với hai dãy A và B, cùng bộ tham số:

\[
\boxed{
h(A+B)
=
h(A)\cdot P[|B|]+h(B)
\pmod M
}.
\]

Phần A bị dịch sang trái \(|B|\) bậc; phần B giữ nguyên các bậc từ \(|B|-1\) đến 0.

Độ dài kết quả:

\[
|A+B|=|A|+|B|.
\]

Với hash kép, áp dụng công thức riêng cho từng modulus và base tương ứng.

### 11.1. Ví dụ

Dùng B = 10, M = 101, mã a = 1, b = 2, c = 3.

A = `ab` có hash 12. B = `ac` có hash 13, độ dài 2.

\[
h(\text{abac})
=
12\cdot100+13
=
1213
\equiv1\pmod{101}.
\]

Kết quả trùng H[4] trong ví dụ trước.

### 11.2. Công thức ghép giải thích cả truy vấn đoạn

Phương trình:

\[
H[r]=H[l]\cdot P[r-l]+h(l,r)\pmod M
\]

chính là công thức ghép tiền tố \([0,l)\) với đoạn \([l,r)\). Truy vấn đoạn chỉ tách phần sau khỏi phương trình ghép.

Nếu nhớ ý nghĩa này, sẽ dễ phát hiện lỗi dùng số mũ l hoặc r thay vì \(r-l\).

### 11.3. Phải giữ độ dài khi lưu một hash

Một giá trị hash đơn lẻ không cho biết cần dịch bao nhiêu bậc khi ghép. Vì vậy cấu trúc lưu hash nên đi kèm độ dài.

Khi ghép nhiều dãy mới, bảng lũy thừa phải đủ cho mọi số mũ được dùng. Độ dài kết quả có thể lớn hơn độ dài chuỗi ban đầu; nếu tiếp tục dùng kết quả đó làm phần B trong một phép ghép khác, có thể cần mở rộng bảng lũy thừa.

Không dùng một bảng chỉ dài n cho phép truy cập \(P[k]\) với \(k>n\), dù hai hash đầu vào đã có sẵn.

## 12. Cửa sổ trượt cố định và ý nghĩa rolling

Prefix hash trả lời mọi đoạn, nhưng còn có cách cập nhật trực tiếp hash của một cửa sổ dài m khi nó dịch sang phải một ký tự.

Giả sử cửa sổ hiện tại có mã:

\[
c_0,c_1,\ldots,c_{m-1},
\]

và hash:

\[
h=c_0B^{m-1}+c_1B^{m-2}+\cdots+c_{m-1}.
\]

Bỏ \(c_0\), nhân phần còn lại với B rồi thêm ký tự mới d:

\[
\boxed{
h_{\text{mới}}
=
\left((h-c_0B^{m-1})\cdot B+d\right)\bmod M
}.
\]

Đây là cập nhật “lăn” qua các cửa sổ cùng độ dài.

### 12.1. Ví dụ cửa sổ dài 2

Với S = `abac`, B = 10, M = 101:

- `ab` có hash 12.
- Bỏ a rồi thêm a: \((12-1\cdot10)\cdot10+1=21\), hash của `ba`.
- Bỏ b rồi thêm c: \((21-2\cdot10)\cdot10+3=13\), hash của `ac`.

Các giá trị trùng với truy vấn prefix hash cho \([0,2)\), \([1,3)\), \([2,4)\).

Khi cài, rút gọn và chuẩn hóa hiệu trước khi nhân:

~~~cpp
long long remaining = (
    currentHash - 1LL * oldValue * power[m - 1] % MOD + MOD
) % MOD;

long long nextHash = (
    remaining * BASE + newValue
) % MOD;
~~~

Công thức này yêu cầu \(m>0\). Mẫu rỗng cần quy ước riêng; không truy cập `power[-1]`.

### 12.2. Tìm mẫu bằng hash cửa sổ

Cho mẫu P dài m và văn bản T dài n:

1. Nếu \(m>n\), không có cửa sổ đủ dài.
2. Tính hash P.
3. Tính hash mỗi cửa sổ dài m của T bằng prefix hoặc cập nhật trượt.
4. Những cửa sổ có hash bằng mẫu là ứng viên xuất hiện.

Thời gian tính và so hash là \(O(n+m)\).

Nếu so trực tiếp lại mọi ứng viên để loại va chạm, kết quả là chính xác nhưng thời gian tệ nhất có thể lên tới \(O(nm)\), kể cả khi nhiều ứng viên thật sự bằng mẫu.

Không gắn việc “xác minh trực tiếp” với kết luận vẫn luôn tuyến tính. Hai yêu cầu này cần được phân tích đồng thời.

### 12.3. Prefix hash và cửa sổ trượt phục vụ hai kiểu truy cập

| Nhu cầu | Cách phù hợp |
|---|---|
| Nhiều đoạn có độ dài và vị trí tùy ý trên chuỗi tĩnh | Prefix hash |
| Quét lần lượt các cửa sổ cùng độ dài | Hash trượt hoặc prefix hash |
| Cần quay lại truy vấn một đoạn cũ bất kỳ | Prefix hash thuận tiện hơn |
| Chỉ xử lý cửa sổ hiện tại | Có thể tránh mảng prefix nếu vẫn lấy được ký tự cần bỏ |

Nếu văn bản được đọc theo luồng, cách trượt vẫn cần biết ký tự rời cửa sổ. Có thể phải giữ bộ đệm vòng dài m. Không mặc định rằng chỉ giữ một số hash là đủ khi nguồn không cho đọc lại ký tự cũ.

## 13. Một số truy vấn xây trên hash đoạn

### 13.1. Tiền tố chung dài nhất của hai đoạn

Cho A = S[\(l_1,r_1\)) và B = S[\(l_2,r_2\)). Đặt:

\[
L=\min(r_1-l_1,r_2-l_2).
\]

Muốn tìm độ dài tiền tố chung dài nhất, có thể tìm kiếm nhị phân k trong \([0,L]\).

Kiểm tra k bằng:

\[
h(l_1,l_1+k)
\stackrel{?}{=}
h(l_2,l_2+k).
\]

Với phép so chuỗi thật, tính chất đơn điệu là:

- Nếu hai tiền tố độ dài k bằng nhau, mọi tiền tố ngắn hơn cũng bằng nhau.
- Nếu chúng khác nhau, mọi tiền tố dài hơn cũng khác nhau.

Mỗi bước dùng \(O(1)\) truy vấn hash, nên thời gian là:

\[
O(\log(L+2)).
\]

Tuy nhiên, va chạm có thể làm một phép kiểm tra hash nhận nhầm “bằng nhau”, thậm chí phá tính đơn điệu của các giá trị hash so được. Vì vậy LCP tìm theo hash vẫn có rủi ro, không trở thành xác định chỉ vì đã dùng tìm kiếm nhị phân.

Nếu tiếp tục dùng LCP để so thứ tự từ điển, rủi ro đó truyền sang kết quả so thứ tự.

### 13.2. Kiểm tra đoạn đối xứng

Gọi R là chuỗi đảo của S, có cùng độ dài n.

Đoạn:

\[
S[l,r)
\]

khi đảo tương ứng với đoạn:

\[
R[n-r,n-l).
\]

Do đó có thể so:

\[
h_S(l,r)
\stackrel{?}{=}
h_R(n-r,n-l).
\]

Phải xây hash S và R bằng cùng bộ base, modulus và mã hóa.

Ví dụ:

~~~text
S = xabac
n = 5
Đoạn [1,4) = aba
R = cabax
Đoạn tương ứng [5-4,5-1) = [1,4) = aba
~~~

Nếu hai hash khác nhau, đoạn không đối xứng. Nếu bằng nhau, kết luận theo mô hình xác suất của hash hoặc xác minh trực tiếp nếu cần bảo đảm tuyệt đối.

Đoạn rỗng và đoạn một ký tự đều đối xứng theo định nghĩa thông thường.

### 13.3. So hai chuỗi khác nhau

Với hai chuỗi A và B:

1. Chọn một bộ base chung.
2. Xây hai cấu trúc prefix riêng.
3. So hash chuẩn hóa của các đoạn có cùng độ dài.

Nếu dùng bảng lũy thừa chung để tiết kiệm bộ nhớ, cần tạo đủ tới độ dài lớn nhất được truy cập. Không để một cấu trúc giữ tham chiếu tới bảng đã hết thời gian sống hoặc bị thay thế ngoài dự kiến.

Các tham số thuộc một hệ hash chung; dữ liệu prefix thuộc từng chuỗi riêng.

## 14. Không trộn hai hướng đặt số mũ

Một định nghĩa khác thường gặp là:

\[
G[i]
=
\sum_{k=0}^{i-1}c_kB^k\pmod M.
\]

Trong định nghĩa này, ký tự bên trái mang số mũ nhỏ hơn. Hiệu:

\[
G[r]-G[l]
\]

giữ các số mũ bắt đầu từ l, nên chưa là hash chuẩn hóa độc lập với vị trí.

Muốn so đoạn ở các vị trí khác nhau, cần căn số mũ hoặc dùng nghịch đảo phù hợp nếu điều kiện số học cho phép.

Trong bài này, ta dùng Horner:

\[
H[i+1]=H[i]B+c_i,
\]

nên truy vấn:

\[
H[r]-H[l]B^{r-l}
\]

đã chuẩn hóa và không cần chia.

Cả hai hướng đều có thể xây thành phương pháp đúng. Lỗi xuất hiện khi:

- Dùng mảng prefix của hướng này.
- Dùng công thức truy vấn của hướng kia.
- So hai giá trị chưa được căn về cùng cách biểu diễn.

Trước khi chép một công thức hash, hãy viết ra đa thức của một chuỗi ba ký tự. Điều đó cho biết ký tự đầu đang có số mũ nào và công thức đoạn có phù hợp không.

## 15. Giới hạn của cấu trúc tĩnh

Prefix hash ở đây dành cho chuỗi không đổi.

Nếu sửa S[pos], mọi prefix kết thúc sau pos có thể thay đổi:

\[
H[pos+1],H[pos+2],\ldots,H[n].
\]

Vì vậy không thể chỉ sửa một ô H rồi kỳ vọng mọi truy vấn vẫn đúng.

Nếu có ít lần cập nhật, có thể cân nhắc xây lại. Nếu có nhiều cập nhật và truy vấn, cần cấu trúc phù hợp như cây phân đoạn hoặc một cách tổ chức tổng có trọng số, kèm quy tắc chuẩn hóa. Đó là một mô hình khác về chi phí.

Tương tự:

- Hash không tự làm số đoạn con từ \(O(n^2)\) giảm xuống \(O(n)\).
- Đếm mọi đoạn bằng cách liệt kê vẫn có thể tốn bậc hai.
- Lưu mọi hash đoạn vẫn có thể vượt bộ nhớ.
- Thao tác lấy hash \(O(1)\) chỉ giảm chi phí xử lý **một** đoạn, không giảm số đoạn mà thuật toán chọn xét.

Phải tính cả số ứng viên, số truy vấn và cấu trúc bên ngoài dùng hash.


## 16. Những lỗi làm truy vấn sai

### 16.1. Dùng sai độ dài trong số mũ

Với đoạn \([l,r)\), số mũ cần dùng là \(r-l\):

~~~cpp
prefix[r] - prefix[l] * power[r - l]
~~~

Không phải `power[l]`, `power[r]` hoặc `power[r - l + 1]`.

Nếu đề dùng đoạn đóng, phải đổi sang nửa mở trước. Không sửa công thức bằng cách thêm bớt 1 ở nhiều nơi.

### 16.2. Quên phần tử tiền tố rỗng

Nếu chỉ tạo n phần tử mà vẫn dùng H[n], chương trình vượt chỉ số.

Thiết kế nhất quán:

\[
H[0]=0,\quad H[i+1]=H[i]B+c_i.
\]

Khi đó đoạn bắt đầu ở 0 và đoạn kết thúc ở n không cần nhánh đặc biệt.

### 16.3. Tràn trước khi modulo

Phép nhân phải được nâng kiểu trước:

~~~cpp
1LL * prefix[left] * power[length] % MOD
~~~

Lấy modulo sau khi phép nhân `int` đã tràn không khôi phục được kết quả toán học. Chuyển riêng biến nhận sang `long long` cũng không đủ.

### 16.4. Giữ phần dư âm

Hai biểu thức toán học đồng dư có thể được lưu thành một số âm và một số không âm nếu chuẩn hóa không nhất quán.

Mọi giá trị trả về nên nằm trong \([0,M-1]\). Khi hai số hạng đều đã rút gọn, cộng M trước `% M` là cách trực tiếp.

Không dùng trị tuyệt đối của hiệu để “sửa” phần dư âm. Ví dụ \(-90\bmod101\) chuẩn hóa thành 11, không phải 90.

### 16.5. Dùng base khác giữa prefix và power

Mảng prefix và mảng power của một thành phần hash phải dùng cùng B và M.

Nếu prefix được tính bằng B1 mà power được tính bằng B2, phép trừ không còn loại đúng phần tiền tố.

Hash kép có hai hệ độc lập:

~~~text
prefix1 đi với power1, base1, MOD1
prefix2 đi với power2, base2, MOD2
~~~

Không tráo một mảng của hệ thứ hai sang công thức hệ thứ nhất.

### 16.6. Cho từng đối tượng tự chọn tham số khi cần so chéo

Hai đối tượng hash dùng để so hai chuỗi phải nhận cùng bộ base.

Nếu mỗi constructor gọi bộ sinh ngẫu nhiên riêng rồi tự chọn base, ngay cả hai đoạn giống hệt nhau cũng có thể cho giá trị khác nhau.

Ngẫu nhiên hóa được thực hiện ở cấp bộ tham số dùng chung, không phải mỗi truy vấn hoặc mỗi lần gọi get.

### 16.7. Bỏ qua độ dài

Hash bằng nhau không cho biết độ dài bằng nhau.

Dù mã ký tự đều khác 0, modulo vẫn cho phép các độ dài khác nhau trùng giá trị. HashValue trong chương trình lưu length để điều kiện này đi cùng phép so.

Nếu dùng hash làm khóa phân nhóm các đoạn, giữ cả độ dài trong khóa khi mục tiêu là phân nhóm theo nội dung chuỗi.

### 16.8. So với ví dụ dùng hệ mã khác

Các ví dụ tính tay dùng a = 1, b = 2, c = 3. Chương trình đầy đủ dùng mã byte cộng 1, nên a có giá trị khác.

Hai hệ đều dùng được nếu nhất quán. Nhưng hash số cụ thể của cùng một từ không giống nhau giữa hai hệ.

Khi tự đối chứng, hàm tính trực tiếp và cấu trúc prefix phải dùng cùng mã hóa, base và modulus. Không lấy một giá trị ví dụ từ hệ khác làm đáp án cho chương trình.

### 16.9. Xem việc đổi seed là cách sửa lỗi

Một lỗi chỉ số, sai số mũ hoặc tràn số không được sửa bằng cách đổi base hoặc chạy lại.

Nếu hai đoạn thật sự bằng nhau mà hash khác nhau trong cùng hệ tham số, đó là lỗi cài đặt hoặc lỗi đọc dữ liệu, không phải va chạm. Va chạm chỉ làm các dữ liệu khác nhau cùng giá trị.

Cần giữ lại đầu vào và bộ tham số gây lỗi để kiểm tra, thay vì chỉ chạy lại tới khi kết quả có vẻ đúng.

## 17. Kiểm thử công thức bằng một phép tính độc lập

### 17.1. Tính hash đoạn trực tiếp

Trên dữ liệu nhỏ, tính lại hash từ đầu cho từng đoạn:

~~~cpp
int directHash(
    const string& s,
    int left,
    int right,
    int base,
    int mod
) {
    long long value = 0;

    for (int i = left; i < right; ++i) {
        int code = static_cast<unsigned char>(s[i]) + 1;
        value = (value * base + code) % mod;
    }

    return static_cast<int>(value);
}
~~~

Sau đó kiểm tra:

\[
h_{\text{prefix}}(l,r)
=
h_{\text{trực tiếp}}(S[l,r))
\]

với mọi \(0\le l\le r\le n\) trên một chuỗi ngắn.

Phép so này kiểm tra đúng công thức số, không dựa vào giả thiết “hash khác nội dung phải khác nhau”. Vì vậy va chạm không làm thất bại một cài đặt prefix đúng trong phép kiểm tra này.

Với mỗi thành phần hash kép, đối chiếu riêng theo base và modulus của nó. Hai số cùng sai theo một cách không nên được che bởi việc chỉ so kết quả YES/NO cuối.

### 17.2. Phân biệt hai loại kết quả đối chứng

Có hai câu hỏi khác nhau:

| Phép kiểm tra | Nếu không khớp thì có ý nghĩa gì? |
|---|---|
| Hash đoạn prefix so với hash tính trực tiếp, cùng tham số | Có lỗi cài đặt hoặc dùng tham số/mã hóa không nhất quán |
| So hash cho rằng bằng, nhưng so nội dung trực tiếp thấy khác | Có thể là va chạm dù công thức được cài đúng |
| Nội dung bằng nhưng hash khác, cùng tham số | Có lỗi; không phải va chạm |

Sự phân biệt này giúp đọc phản ví dụ chính xác.

Dùng modulus nhỏ có chủ đích là một cách tốt để nhìn thấy va chạm và kiểm tra việc xác minh nội dung. Không kỳ vọng rằng giảm modulus vẫn giữ mọi kết quả so chuỗi đúng.

### 17.3. Bộ ca biên

| Ca | Nội dung cần kiểm tra |
|---|---|
| Chuỗi rỗng | Mảng dài 1; chỉ đoạn [0,0) hợp lệ; hash bằng 0 |
| Chuỗi một ký tự | Đoạn rỗng ở đầu/cuối và đoạn toàn bộ |
| Đoạn toàn bộ [0,n) | get(0,n) bằng prefix[n] |
| Đoạn bắt đầu ở 0 | Không có phần tiền tố cần loại |
| Đoạn kết thúc ở n | Không truy cập vượt mảng |
| Hai đoạn giống nhau ở hai vị trí | Hash chuẩn hóa bằng nhau |
| Hai đoạn chồng lấn | Phép so vẫn hợp lệ |
| Nhiều ký tự lặp | Các đoạn bằng nhau dài, nhiều lần so YES |
| Đoạn chứa dấu cách | Đọc và mã hóa giữ đúng nội dung |
| Độ dài khác nhau | Trả NO trước ý nghĩa so nội dung, dù hash số có thể trùng |
| Modulus nhỏ | Chủ động tìm và quan sát va chạm |
| n gần giới hạn | Kiểm tra số học, thời gian và bộ nhớ |

Ví dụ S = `aaaaa`:

- \([0,3)\), \([1,4)\), \([2,5)\) cùng nội dung.
- \([0,4)\) khác \([0,3)\) vì độ dài.
- \([0,0)\) bằng \([5,5)\) vì đều rỗng.

Đoạn chồng lấn không cần bị loại; chúng chỉ là hai vùng được đọc, không có ràng buộc chọn rời nhau.

### 17.4. Các bất biến hỗ trợ kiểm tra

Với mọi i:

\[
0\le H[i]<M,\qquad0\le P[i]<M.
\]

Với mọi đoạn:

\[
h(l,l)=0,
\]

\[
h(0,r)=H[r].
\]

Với \(l\le k\le r\):

\[
h(l,r)
\equiv
h(l,k)\cdot P[r-k]+h(k,r)
\pmod M.
\]

Đẳng thức cuối kiểm tra rằng cắt đoạn rồi ghép lại giữ nguyên hash.

Đổi các vị trí truy vấn nhưng giữ nguyên nội dung đoạn cũng phải giữ hash chuẩn hóa. Tuy nhiên, thay mã hóa hoặc base thì giá trị hash số có thể thay đổi; chỉ quan hệ “hai nội dung bằng nhau cho hai hash bằng nhau” vẫn được bảo toàn.

## 18. Đọc phản hồi của hệ thống chấm

### 18.1. Wrong Answer

Nếu sai chủ yếu ở đầu hoặc cuối chuỗi, kiểm tra quy ước đoạn và kích thước n + 1.

Nếu các đoạn giống nhau bị trả NO, kiểm tra:

- Tham số dùng chung.
- Power và prefix có cùng hệ không.
- Mã hóa ký tự.
- Phần dư âm.
- Đọc dữ liệu có giữ đúng dấu cách không.

Nếu chỉ có các đoạn khác nhau bị trả YES, có thể là lỗi công thức hoặc va chạm. Đối chiếu hash với hàm tính trực tiếp để phân biệt trước khi đổi chiến lược giảm va chạm.

Không kết luận ngay “do xác suất” khi chưa loại lỗi số học và chỉ số.

### 18.2. Runtime Error

Kiểm tra:

- Đọc \(P[r-l]\) với r < l.
- Dùng H[n] nhưng chỉ cấp phát n phần tử.
- Dùng chỉ số đầu vào 1-based trực tiếp vào mảng 0-based.
- Bảng power không đủ cho các chuỗi ghép mới.
- Ép một độ dài quá lớn sang int.

Với đầu vào hợp lệ của chương trình minh họa, các truy cập nằm trong \([0,n]\). Khi đổi hợp đồng đầu vào, cần kiểm tra lại miền đó.

### 18.3. Time Limit Exceeded

Một lần get đúng công thức là \(O(1)\), nhưng thuật toán tổng vẫn có thể chậm vì:

- Tạo substring trước mỗi truy vấn.
- Tính lũy thừa từ đầu cho mỗi lần get.
- Duyệt \(O(n^2)\) đoạn.
- Tìm kiếm nhị phân cho rất nhiều cặp đoạn.
- So trực tiếp lại quá nhiều ứng viên hash bằng nhau.

Tính trước power loại việc tính \(B^k\) riêng ở mỗi truy vấn. Nếu mỗi lần dùng lũy thừa nhanh \(O(\log n)\), truy vấn không còn là \(O(1)\), dù vẫn có thể đủ nhanh ở một số giới hạn.

### 18.4. Memory Limit Exceeded

Ước lượng số mảng theo byte. Mỗi đối tượng hash kép như mã minh họa có bốn mảng dài n + 1.

Nếu cần nhiều chuỗi dùng chung tham số, có thể dùng một bảng power chung theo độ dài lớn nhất, thay vì sao chép power cho mọi chuỗi. Prefix vẫn phải lưu theo từng chuỗi.

Không lưu hash của mọi đoạn chỉ vì lấy được chúng nhanh. Có \(n(n+1)/2\) đoạn không rỗng, nên bộ nhớ có thể tăng bậc hai.

## 19. Bài tập tự thực hành

### 19.1. Đề bài

Trong Bài 1 và Bài 2, dùng B = 10, M = 101, mã a = 1, b = 2, c = 3. Đây là hệ mã tính tay, không phải mã byte trong chương trình.

**Bài 1 — Xây bảng và lấy hash.**

Cho S = `cabab`.

1. Tính H[0..5] và P[0..5].
2. Lấy hash các đoạn \([1,3)\), \([3,5)\), \([0,2)\).
3. Tính hash \([2,2)\).
4. Nêu cặp đoạn bằng nhau trong các đoạn đã xét.

**Bài 2 — Ghép hash.**

Cho A = `ba` và B = `cab`.

1. Tính hash A và B.
2. Tính hash A + B chỉ từ hai hash và độ dài.
3. Tính hash B + A.
4. Giải thích vì sao số mũ trong hai phép ghép khác nhau.

**Bài 3 — Quan sát va chạm.**

Dùng B = 5, mã a = 1, b = 2, c = 3.

1. Tính hash `aa` và `bc` modulo 7.
2. Tính lại modulo 11.
3. Việc thêm modulus thứ hai có chứng minh không bao giờ va chạm không?

**Bài 4 — Đổi chỉ số và đảo đoạn.**

Một chuỗi có n = 9. Đề cho đoạn đóng \([3,6]\), đánh số từ 1.

1. Đổi sang đoạn nửa mở 0-based.
2. Tính độ dài.
3. Xác định đoạn tương ứng trên chuỗi đảo.

**Bài 5 — Tìm lỗi số học.**

Giả sử pref, power và MOD có kiểu int, MOD khoảng \(10^9\). Đoạn mã:

~~~cpp
long long value =
    (pref[r] - pref[l] * power[r - l]) % MOD;
~~~

có những vấn đề gì? Viết lại phép tính đúng khi các phần tử mảng đều đã modulo.

**Bài 6 — Tham số và dữ liệu động.**

Đánh giá các phát biểu:

1. Hai chuỗi giống nhau có thể cho hash khác nếu dùng base khác.
2. Hash kép bằng nhau là chứng minh nội dung bằng nhau.
3. Đổi một ký tự chỉ cần sửa một ô prefix hash.
4. Hai đoạn có hash khác nhau, cùng tham số, chắc chắn khác nội dung.
5. Công thức Horner của bài cần nghịch đảo modulo để lấy hash đoạn.

### 19.2. Gợi ý

- Bài 1: cập nhật H theo Horner sau từng ký tự và rút gọn ngay.
- Bài 2: độ dài của phần đứng sau quyết định số mũ dịch phần đứng trước.
- Bài 3: tính số nguyên trước rồi lấy phần dư.
- Bài 4: đoạn \([l,r)\) đảo thành \([n-r,n-l)\).
- Bài 5: kiểu của biến nhận không quyết định kiểu của phép nhân phía phải.
- Bài 6: phân biệt một phép nén dữ liệu với một phép kiểm chứng nội dung.

### 19.3. Lời giải đối chiếu

**Bài 1.**

\[
P=[1,10,100,91,1,10].
\]

Tính các prefix:

\[
H[0]=0,
\]

\[
H[1]=3,
\]

\[
H[2]=31,
\]

\[
H[3]=312\bmod101=9,
\]

\[
H[4]=91,
\]

\[
H[5]=912\bmod101=3.
\]

Vậy:

\[
H=[0,3,31,9,91,3].
\]

Đoạn \([1,3)\) là `ab`:

\[
h(1,3)
=
9-3\cdot100
=
-291
\equiv12\pmod{101}.
\]

Đoạn \([3,5)\) cũng là `ab`:

\[
h(3,5)
=
3-9\cdot100
=
-897
\equiv12\pmod{101}.
\]

Đoạn \([0,2)\) là `ca`, hash bằng 31.

Đoạn \([2,2)\) rỗng, hash bằng 0.

Hai đoạn `ab` bằng nhau, và công thức đã loại ảnh hưởng của vị trí bắt đầu.

**Bài 2.**

\[
h(A)=h(\text{ba})=21.
\]

\[
h(B)=h(\text{cab})=312\bmod101=9.
\]

Vì B dài 3:

\[
h(A+B)
=
21\cdot91+9
=
1920
\equiv1\pmod{101}.
\]

Vì A dài 2:

\[
h(B+A)
=
9\cdot100+21
=
921
\equiv12\pmod{101}.
\]

Phần đứng trước phải được dịch theo số ký tự của phần đứng sau. Ghép chuỗi không có tính giao hoán, nên không thể đổi thứ tự mà giữ nguyên công thức số mũ.

**Bài 3.**

Modulo 7:

\[
h(\text{aa})=6,\qquad h(\text{bc})=13\bmod7=6.
\]

Có va chạm.

Modulo 11:

\[
h(\text{aa})=6,\qquad h(\text{bc})=13\bmod11=2.
\]

Modulus thứ hai phân biệt được cặp cụ thể này. Nó không chứng minh mọi cặp chuỗi khác nhau đều được phân biệt.

**Bài 4.**

Đổi chỉ số:

\[
[3,6]_{\text{1-based}}
\longrightarrow
[2,6)_{\text{0-based}}.
\]

Độ dài:

\[
6-2=4.
\]

Trên chuỗi đảo:

\[
[9-6,9-2)=[3,7).
\]

Độ dài vẫn bằng 4.

**Bài 5.**

Có hai vấn đề:

- Tích pref[l] * power[r-l] được thực hiện bằng int và có thể tràn trước khi gán sang long long.
- Kết quả % MOD có thể âm.

Viết:

~~~cpp
long long removed =
    1LL * pref[l] * power[r - l] % MOD;

long long value =
    (pref[r] - removed + MOD) % MOD;
~~~

Các số hạng đã modulo nên cộng MOD một lần đủ để chuẩn hóa hiệu.

**Bài 6.**

1. **Đúng.** Hash phụ thuộc tham số; không so chéo hai hệ khác nhau.
2. **Sai.** Hash kép vẫn có va chạm.
3. **Sai.** Một ký tự ảnh hưởng nhiều tiền tố phía sau nó.
4. **Đúng.** Cùng nội dung phải cho cùng hash trong cùng hệ; hash khác bác bỏ bằng nhau.
5. **Sai.** Công thức \(H[r]-H[l]B^{r-l}\) chỉ cần nhân và trừ modulo.

## 20. Quy trình áp dụng trong bài thi

1. Chốt đơn vị dữ liệu và quy ước đoạn.
2. Viết rõ đa thức hash, gồm hướng số mũ.
3. Chọn mã hóa, base, modulus và cách quản lý tham số dùng chung.
4. Xây power và prefix, giữ mọi giá trị đã modulo.
5. Dùng kiểu rộng trước phép nhân và chuẩn hóa hiệu.
6. So cả độ dài lẫn các thành phần hash.
7. Tính số truy vấn, số ứng viên và bộ nhớ của toàn thuật toán.
8. Đối chiếu công thức với hash tính trực tiếp trên dữ liệu nhỏ.
9. Quyết định cách xử lý rủi ro va chạm theo yêu cầu chính xác của bài.
10. Nếu dữ liệu thay đổi, đánh giá lại cấu trúc thay vì tiếp tục dùng prefix tĩnh.

Ba công thức cần gắn với ý nghĩa:

\[
\boxed{H[i+1]=(H[i]B+c_i)\bmod M}
\]

mở rộng một tiền tố;

\[
\boxed{h(l,r)=\left(H[r]-H[l]B^{r-l}\right)\bmod M}
\]

tách một đoạn đã chuẩn hóa;

\[
\boxed{h(A+B)=\left(h(A)B^{|B|}+h(B)\right)\bmod M}
\]

ghép hai dãy.

Rolling hash cho truy vấn đoạn nhanh khi công thức, chỉ số và số học được giữ nhất quán. Tính đúng của một lời giải còn phụ thuộc cách nó sử dụng phép so hash và cách nó chấp nhận hoặc loại bỏ khả năng va chạm.
