# Phân biệt biểu diễn xác suất bằng số thực và modulo theo đề

Trong lập trình thi đấu, một xác suất có thể được yêu cầu dưới dạng số thập phân, phân số hoặc một số nguyên theo modulo. Cùng một mô hình ngẫu nhiên có thể dẫn đến các đầu ra rất khác nhau. Chọn sai cách biểu diễn thì thuật toán đếm đúng vẫn bị hệ thống chấm từ chối.

Bài này thuộc chương **Tổ hợp và xác suất**, tập trung vào việc đọc yêu cầu đầu ra, chọn phép toán phù hợp, kiểm soát sai số và kiểm thử lời giải trong giới hạn thời gian, bộ nhớ.

## 1. Mục tiêu

Sau bài học, bạn cần làm được:

- Nhận ra đề đang yêu cầu giá trị xác suất thực hay mã hóa một phân số theo modulo.
- Phân biệt phép chia thông thường, phép chia nguyên và phép nhân nghịch đảo modulo.
- Kiểm tra điều kiện tồn tại nghịch đảo, kể cả khi mẫu số bằng 0 theo modulo.
- Viết hai phiên bản lời giải cho cùng một bài: dùng số thực và dùng modulo nguyên tố.
- Tạo ca kiểm thử phát hiện lỗi mô hình, tràn số, sai số và sai định dạng đầu ra.

## 2. Bắt đầu từ mô hình, không bắt đầu từ kiểu dữ liệu

Nếu mọi kết quả sơ cấp có cùng xác suất xuất hiện thì:

$$
P(E)=\frac{\text{số kết quả thuận lợi}}{\text{tổng số kết quả}}=\frac{A}{B}.
$$

Điều kiện “cùng xác suất” rất quan trọng. Chọn đều một hộp rồi chọn đều một viên trong hộp không nhất thiết tương đương với chọn đều một viên trong tất cả các hộp, nếu các hộp có số viên khác nhau.

Trước khi chọn `double` hay số nguyên modulo, hãy xác định:

1. Phép thử ngẫu nhiên là gì?
2. Những kết quả nào được coi là khác nhau?
3. Chúng có đồng xác suất không?
4. Biến cố cần tính là gì?
5. Nếu rút nhiều lần, có hoàn lại không? Các lần rút có độc lập không?

Chỉ sau khi có công thức hoặc trạng thái quy hoạch động đúng, ta mới chọn cách lưu và xuất giá trị.

### Ví dụ xuyên suốt

Có `n` viên bi, trong đó `k` viên đỏ và `n-k` viên xanh. Rút đều hai viên khác nhau, **không hoàn lại**. Tính xác suất rút được đúng một viên đỏ.

Nếu xét thứ tự rút:

- Tổng số kết quả: `n(n-1)`.
- Đỏ rồi xanh: `k(n-k)` kết quả.
- Xanh rồi đỏ: `(n-k)k` kết quả.

Do đó:

$$
P=\frac{2k(n-k)}{n(n-1)}.
$$

Nếu xét cặp không thứ tự, ta cũng được:

$$
P=\frac{k(n-k)}{\binom n2}.
$$

Hai cách đếm phải thống nhất trong cả tử và mẫu. Không được dùng tử của cặp có thứ tự với mẫu của cặp không thứ tự.

Với `n=5, k=2`:

$$
P=\frac{12}{20}=\frac35=0.6.
$$

Các phần sau vẫn dùng xác suất này, chỉ thay hợp đồng đầu ra.

## 3. Đọc yêu cầu đầu ra để chọn miền tính toán

| Dấu hiệu trong đề | Cách hiểu | Cách xử lý chính |
|---|---|---|
| In xác suất, chấp nhận sai số tuyệt đối hoặc tương đối | Cần xấp xỉ giá trị thực | Dùng số thực, phân tích sai số |
| In đúng một số chữ số sau dấu phẩy | Có yêu cầu định dạng số thập phân | Dùng `fixed` và độ chính xác phù hợp; đọc thêm quy tắc làm tròn |
| In phân số tối giản `A/B` | Cần biểu diễn hữu tỉ chính xác | Giữ tử, mẫu và rút gọn; cân nhắc số nguyên lớn |
| In `A · B^{-1} mod p` hoặc “probability modulo p” | Cần mã hóa phân số trong số học modulo | Dùng số nguyên và nghịch đảo modulo |
| In số cách modulo `m` | Đang đếm, chưa chắc đang tính xác suất | Không tự chia cho tổng số cách |
| Hỏi xác suất nào lớn hơn, có đạt ngưỡng hay không | Có phép so sánh trên giá trị thực | Không so sánh các phần dư modulo |

Một số nguyên như `998244353` hay `1000000007` thường xuất hiện trong bài modulo, nhưng **không phải căn cứ đủ** để suy ra định dạng đầu ra. Phải đọc phần Output và định nghĩa của kết quả.

Cũng không được tự đổi sang phần trăm. Xác suất `0.6` và tỷ lệ `60%` khác nhau về đơn vị trình bày.

## 4. Xác suất bằng số thực

### 4.1. Giá trị được lưu là một xấp xỉ

Các kiểu số thực nhị phân như `double` không biểu diễn chính xác mọi phân số hữu hạn theo hệ thập phân. Chẳng hạn, `0.1` thường được lưu bằng một giá trị gần nó.

Trong C++:

- `double` thường đủ cho nhiều bài có mức sai số khoảng `1e-6` hoặc `1e-9`, nhưng còn phụ thuộc số phép toán và độ ổn định của công thức.
- `long double` có thể cho độ chính xác cao hơn, tùy hệ thống biên dịch.
- Không thể kết luận “dùng `long double` là chắc chắn đúng” nếu thuật toán làm mất nhiều chữ số có nghĩa.

Có hai nguồn lỗi riêng:

1. **Lỗi làm tròn:** từng phép toán tạo ra một xấp xỉ.
2. **Lỗi do cách tính:** công thức tương đương về đại số nhưng khuếch đại sai số hoặc làm mất thông tin.

Ví dụ, lấy `1 - q` với `q` cực kỳ nhỏ có thể cho kết quả đúng bằng `1` trong kiểu đang dùng. Nếu sau đó lấy `1 - (1 - q)`, thông tin về `q` có thể đã mất. In thêm chữ số không khôi phục được thông tin ấy.

### 4.2. Hiểu sai số mà hệ thống chấm dùng

Giả sử kết quả đúng là `x` và kết quả in ra là `y`:

- Sai số tuyệt đối: `|x-y|`.
- Sai số tương đối, khi `x != 0`: `|x-y| / |x|`.

Đề có thể chấp nhận một trong hai, hoặc dùng một công thức kết hợp. Hãy theo đúng quy tắc của đề, không giả định mọi hệ thống chấm dùng cùng một cách.

Khi `x` rất gần 0, sai số tương đối có thể lớn dù sai số tuyệt đối nhỏ. Khi `x=0`, công thức sai số tương đối đơn thuần không dùng được.

Ví dụ với ngưỡng tuyệt đối `1e-9`, kết quả `0.600000000000` phù hợp để biểu diễn `3/5`. Tuy nhiên, việc in 12 chữ số sau dấu phẩy chỉ xử lý bước xuất kết quả; nó không chứng minh các phép tính bên trong đủ chính xác.

### 4.3. Tránh phép chia nguyên và tràn trước khi chuyển kiểu

Biểu thức sau sai:

~~~cpp
long long a = 3, b = 5;
double p = a / b;  // a / b được tính bằng phép chia nguyên, bằng 0
~~~

Cách sửa:

~~~cpp
double p = static_cast<double>(a) / b;
~~~

Biểu thức sau cũng có thể sai nếu tích vượt giới hạn số nguyên:

~~~cpp
long double p = static_cast<long double>(a * b) / c;
~~~

Phép nhân `a * b` đã được thực hiện trước phép chuyển kiểu. Nếu nó tràn thì chuyển sang số thực sau đó không sửa được. Có thể chuyển trước:

~~~cpp
long double p = static_cast<long double>(a) * b / c;
~~~

Hoặc sắp lại công thức thành các tỷ số để tránh tích lớn.

### 4.4. Cài đặt phiên bản số thực

**Hợp đồng đầu vào của ví dụ:**

- Một dòng chứa hai số nguyên `n, k`.
- `2 <= n <= 10^9`, `0 <= k <= n`.
- Rút đều hai viên khác nhau, không hoàn lại.
- In xác suất có đúng một viên đỏ; sai số tuyệt đối cho phép `1e-9`.

Ta dùng:

$$
P=2\cdot\frac{k}{n}\cdot\frac{n-k}{n-1}.
$$

Hai nhánh đỏ-xanh và xanh-đỏ có cùng xác suất. Đây không phải giả định độc lập: mẫu của lần rút thứ hai là `n-1`, không phải `n`.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long long n, k;
    cin >> n >> k;

    long double first_red = static_cast<long double>(k) / n;
    long double next_blue = static_cast<long double>(n - k) / (n - 1);
    long double answer = 2.0L * first_red * next_blue;

    cout << fixed << setprecision(12) << answer << '\n';
    return 0;
}
~~~

Đầu vào:

~~~text
5 2
~~~

Một đầu ra hợp lệ:

~~~text
0.600000000000
~~~

Độ phức tạp: `O(1)` thời gian và `O(1)` bộ nhớ.

Không cần chặn kết quả về đoạn `[0,1]` trong công thức này. Với thuật toán phức tạp hơn, chỉ nên hiệu chỉnh sai số cực nhỏ sau khi đã hiểu nguồn sai số. Chặn mọi kết quả âm hoặc lớn hơn 1 có thể che lỗi mô hình.

## 5. Xác suất theo modulo là gì?

### 5.1. Đó không phải là số thập phân của xác suất

Giả sử đề định nghĩa đáp án của phân số `A/B` theo modulo `m` là:

$$
R \equiv A\cdot B^{-1}\pmod m.
$$

Nghịch đảo `B^{-1}` là một số `x` sao cho:

$$
Bx\equiv1\pmod m.
$$

Khi nghịch đảo tồn tại, `R` được in dưới dạng số nguyên trong đoạn `[0,m-1]`.

Ví dụ với `m=1000000007`:

$$
2^{-1}\equiv500000004\pmod m.
$$

Vì vậy xác suất `1/2` được mã hóa thành `500000004`. Số đó **không có nghĩa** xác suất lớn hơn 1, cũng không phải phần trăm hay các chữ số thập phân của `0.5`.

Với `3/5`:

$$
5^{-1}\equiv400000003\pmod m,
$$

$$
3\cdot5^{-1}\equiv200000002\pmod m.
$$

Do đó, cùng ví dụ `n=5, k=2`:

| Hợp đồng đầu ra | Kết quả |
|---|---|
| Xác suất thực | `0.600000000000` |
| Phân số tối giản | `3/5` |
| Xác suất modulo `1000000007` | `200000002` |

Không thể dùng một đầu ra thay cho đầu ra khác.

### 5.2. Không tính bằng cách lấy phần dư của số thực

Không được làm theo chuỗi:

1. Tính `P` bằng `double`.
2. Nhân với modulo.
3. Làm tròn hoặc ép sang số nguyên.

Nó không tạo ra `A · B^{-1} mod m`. Số thực đã làm mất cấu trúc tử, mẫu; nhân thêm `m` không khôi phục được cấu trúc đó.

Cũng không được dùng:

~~~cpp
long long answer = (a / b) % mod;  // Chia nguyên, không phải chia modulo
~~~

Với `a=3, b=5`, kết quả trên bằng 0, không phải mã hóa của `3/5`.

## 6. Khi nào được chia trong modulo?

### 6.1. Điều kiện tổng quát

`B` có nghịch đảo theo modulo `m` khi và chỉ khi:

$$
\gcd(B,m)=1.
$$

Nếu `m=p` là số nguyên tố thì điều kiện trở thành:

$$
B\not\equiv0\pmod p.
$$

Khi đó, theo định lý Fermat nhỏ:

$$
B^{-1}\equiv B^{p-2}\pmod p.
$$

Lũy thừa nhị phân tính giá trị này trong `O(log p)` thời gian.

**Hai điều kiện phải kiểm tra cùng lúc:**

- Modulo thực sự là số nguyên tố.
- Mẫu đang nghịch đảo không bằng 0 theo modulo.

Không được dùng `powmod(B, m-2, m)` cho mọi `m` chỉ vì công thức ngắn.

### 6.2. Modulo hợp số

Ví dụ với modulo `8`:

- `3` có nghịch đảo là `3` vì `3 · 3 = 9 ≡ 1 (mod 8)`.
- `2` không có nghịch đảo vì `gcd(2,8)=2`.

Khi `gcd(B,m)=1`, có thể tìm nghịch đảo bằng thuật toán Euclid mở rộng, vì nó tìm được:

$$
Bx+my=1.
$$

Lấy modulo `m` sẽ có `Bx ≡ 1`.

Nếu không có nghịch đảo, phương trình `Bx ≡ A (mod m)` có thể không có nghiệm hoặc có nhiều nghiệm. Chẳng hạn, `2x ≡ 2 (mod 8)` có hai nghiệm `1` và `5` trong đoạn `[0,7]`. Nó không định nghĩa một phép chia duy nhất.

### 6.3. Mẫu bằng 0 theo modulo chưa đủ để kết luận về phân số tối giản

Phải phân biệt **mẫu của biểu thức đang tính** với **mẫu của phân số tối giản**.

Xét modulo `5`:

$$
\frac5{10}=\frac12.
$$

- `10 mod 5 = 0`, nên không thể nghịch đảo trực tiếp `10`.
- Sau khi rút gọn trên số nguyên, mẫu là `2`.
- `2^{-1} ≡ 3 (mod 5)`, nên mã hóa của `1/2` là `3`.

Ngược lại, `1/5` đã tối giản và mẫu vẫn chia hết cho `5`. Không có mã hóa theo định nghĩa dùng nghịch đảo mẫu.

Đề thường bảo đảm mẫu của đáp án tối giản không chia hết cho modulo. Bảo đảm này **không tự làm mọi mẫu trung gian có nghịch đảo**.

Một lỗi nguy hiểm là chỉ giữ:

$$
A\bmod p,\qquad B\bmod p
$$

rồi mới muốn rút gọn. Trong ví dụ `5/10` theo modulo `5`, cả hai phần dư đều bằng 0; thông tin cần để rút gọn đã mất.

Khi gặp tình huống này, phải thiết kế lại phép tính: rút gọn trước nếu có thể giữ các số nguyên chính xác, hoặc dùng phương pháp theo dõi thừa số của modulo phù hợp với bài toán. Không thể “sửa” bằng cách coi nghịch đảo của 0 là 0.

### 6.4. Cẩn thận với giai thừa và tổ hợp

Nếu tính xác suất bằng `số trường hợp thuận lợi / số trường hợp tổng cộng`, tổng số trường hợp có thể chia hết cho `p` dù xác suất thực hoàn toàn bình thường.

Tương tự, công thức:

$$
\binom nr=\frac{n!}{r!(n-r)!}
$$

không cho phép nghịch đảo mọi giai thừa sau khi lấy modulo. Khi `n >= p`, `n! mod p = 0`. Nếu một giai thừa ở mẫu chia hết cho `p`, cách dùng nghịch đảo giai thừa thông thường không áp dụng trực tiếp.

Các kỹ thuật cho miền lớn, như xử lý số mũ thừa số `p` hoặc tính tổ hợp theo cách khác, là vấn đề thuật toán riêng. Đừng để ký hiệu phân số che khuất điều kiện tồn tại phép chia.

## 7. Cài đặt phiên bản modulo cho cùng bài toán

### 7.1. Hợp đồng bài toán

Giữ nguyên phép thử và giới hạn:

- `2 <= n <= 10^9`.
- `0 <= k <= n`.
- `p = 1000000007`.
- In `P` theo định nghĩa `A · B^{-1} mod p`.

Ta có:

$$
P=\frac{2k(n-k)}{n(n-1)}.
$$

Vì `2 <= n <= 10^9 < p`, cả `n` và `n-1` đều không chia hết cho `p`. Do `p` nguyên tố, tích `n(n-1)` cũng không bằng 0 theo modulo. Vì vậy mẫu của chính biểu thức đang dùng chắc chắn có nghịch đảo.

Đây là kết luận từ **ràng buộc**, không phải một giả định ngầm.

### 7.2. Mã C++17

~~~cpp
#include <bits/stdc++.h>
using namespace std;

using int64 = long long;
const int64 MOD = 1000000007LL;

int64 mod_pow(int64 base, int64 exponent) {
    int64 result = 1;
    base %= MOD;

    while (exponent > 0) {
        if (exponent & 1LL) {
            result = result * base % MOD;
        }
        base = base * base % MOD;
        exponent >>= 1LL;
    }
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int64 n, k;
    cin >> n >> k;

    int64 numerator = 2 * (k % MOD) % MOD;
    numerator = numerator * ((n - k) % MOD) % MOD;

    int64 denominator = (n % MOD) * ((n - 1) % MOD) % MOD;

    // Hợp lệ vì MOD nguyên tố và denominator != 0 theo ràng buộc.
    int64 inverse_denominator = mod_pow(denominator, MOD - 2);
    int64 answer = numerator * inverse_denominator % MOD;

    cout << answer << '\n';
    return 0;
}
~~~

Đầu vào:

~~~text
5 2
~~~

Đầu ra:

~~~text
200000002
~~~

Độ phức tạp: `O(log MOD)` thời gian, `O(1)` bộ nhớ.

### 7.3. Vì sao phép nhân không tràn trong mã này?

Các thừa số sau phép lấy modulo nằm trong `[0, MOD-1]`. Bình phương lớn nhất nhỏ hơn khoảng `1.01 × 10^18`, trong giới hạn của số nguyên có dấu 64 bit.

Lập luận này chỉ đúng với modulo và kiểu dữ liệu đang dùng. Với modulo lớn hơn, phép nhân hai phần dư có thể tràn `long long`; khi đó cần kiểu rộng hơn như `__int128` nếu môi trường hỗ trợ, hoặc thuật toán nhân modulo phù hợp.

Không được viết một tích nhiều thừa số rồi mới lấy modulo ở cuối:

~~~cpp
// Có thể tràn trước phép % trong bài có giới hạn khác.
long long value = a * b * c % MOD;
~~~

Hãy lấy modulo sau từng phép nhân và vẫn kiểm tra giới hạn của mỗi tích trung gian.

## 8. Quy hoạch động xác suất: cùng công thức, khác phép toán

Giả sử `dp[i]` là xác suất đến trạng thái `i`, và một chuyển trạng thái có xác suất `a/b`:

$$
dp[j] \mathrel{+}= dp[i]\cdot\frac ab.
$$

### Trong miền số thực

Ta cập nhật bằng một tỷ số số thực:

~~~cpp
dp[j] += dp[i] * (static_cast<long double>(a) / b);
~~~

Cần phân tích số bước cộng, nhân; khả năng các xác suất rất nhỏ; và sai số tích lũy.

### Trong miền modulo nguyên tố

Nếu `b mod p != 0`:

~~~cpp
dp[j] = (dp[j] + dp[i] * a_mod % p * inverse_b % p) % p;
~~~

Ở đây `a_mod` và `inverse_b` là các phần dư đã tính đúng. Với modulo lớn, vẫn cần kiểm tra an toàn phép nhân.

Các phép cộng và nhân hữu hạn của những phân số có mẫu khả nghịch có thể thực hiện trong miền modulo mà không dùng số thực. Tuy nhiên:

- Không so sánh hai xác suất bằng cách so sánh phần dư.
- Không dùng phần dư để quyết định xác suất nào lớn nhất.
- Không dùng điều kiện “phần dư nhỏ hơn epsilon” để kiểm tra hội tụ.
- Không mặc định một hệ phương trình có nghiệm duy nhất trên số thực cũng có nghiệm duy nhất theo modulo.

Nếu một thuật toán dùng chia thêm cho một biểu thức được suy ra, biểu thức đó cũng phải có nghịch đảo. Việc các xác suất đầu vào đều hợp lệ chưa đủ bảo đảm mọi phép biến đổi tiếp theo đều hợp lệ.

Khi một mẫu `b` dùng lại nhiều lần, có thể tính nghịch đảo một lần rồi tái sử dụng để giảm thời gian. Không cần gọi lũy thừa nhị phân ở từng cạnh nếu mẫu không đổi.

## 9. Những tính chất được giữ và không được giữ

### 9.1. Phép cộng và nhân được giữ khi các mẫu hợp lệ

Ví dụ:

$$
\frac13+\frac23=1.
$$

Theo modulo `1000000007`:

$$
333333336+666666672\equiv1.
$$

Tương tự, nếu `P(E)` được biểu diễn hợp lệ thì xác suất biến cố đối được tính bởi:

$$
1-P(E)
$$

và trong mã thường chuẩn hóa:

~~~cpp
long long complement = (1 - probability_mod + MOD) % MOD;
~~~

Dấu `+ MOD` xử lý trường hợp biểu thức âm ở ví dụ này. Với biểu thức tổng quát có nhiều số hạng âm, phải chuẩn hóa phù hợp; thêm một lần `MOD` không luôn đủ.

### 9.2. Thứ tự và độ lớn không được giữ

`1/2 < 3/5` trên số thực, nhưng:

~~~text
1/2 modulo 1000000007 = 500000004
3/5 modulo 1000000007 = 200000002
~~~

Phần dư của `1/2` lại lớn hơn. Vì vậy lấy `max` trên phần dư không tìm được xác suất lớn nhất.

Cũng không thể “chia phần dư cho modulo” để khôi phục xác suất. Chỉ một phần dư thường không xác định được phân số gốc. Ví dụ theo modulo `5`, cả `1/2` lẫn `1/7` đều có phần dư `3`, nhưng giá trị thực khác nhau.

### 9.3. Đúng modulo không thay thế cho kiểm chứng mô hình

Một lời giải sai có thể vô tình cho cùng phần dư trong vài ca kiểm thử. Tổng xác suất bằng 1 theo modulo là một kiểm tra hữu ích, nhưng không chứng minh mô hình ngẫu nhiên đúng.

Ngược lại, đầu ra modulo không nằm trong `[0,1]` là điều bình thường. Không được chặn nó như một xác suất số thực.

## 10. Kiểm thử theo từng lớp

### 10.1. Ca kiểm thử cho ví dụ xuyên suốt

| `n` | `k` | Xác suất chính xác | Mục đích |
|---:|---:|---|---|
| 2 | 0 | `0` | Không có viên đỏ |
| 2 | 1 | `1` | Chắc chắn đúng một đỏ |
| 2 | 2 | `0` | Tất cả đều đỏ |
| 5 | 2 | `3/5` | Ca thông thường, có rút gọn |
| 5 | 3 | `3/5` | Đổi vai đỏ và xanh |
| 3 | 1 | `2/3` | Phân số không có biểu diễn thập phân hữu hạn |
| `10^9` | 1 | `2/10^9` | Xác suất rất nhỏ |
| `10^9` | `5·10^8` | `n / (2(n-1))` | Kiểm tra số lớn và tích trung gian |

Với ca `n=3, k=1`:

- Bản số thực xấp xỉ `0.666666666667`.
- Bản modulo `1000000007` phải in `666666672`.

Với ca `n=10^9, k=1`, công thức rút gọn thành `2/n`, nên có thể dùng nó làm cách đối chiếu độc lập với biểu thức tử, mẫu ban đầu.

### 10.2. Đối chiếu bằng vét cạn nhỏ

Với `n` nhỏ, chẳng hạn từ 2 đến 9:

1. Gán nhãn từng viên, đánh dấu `k` viên đầu là đỏ.
2. Duyệt mọi cặp có thứ tự `(i,j)` với `i != j`.
3. Đếm số cặp có đúng một chỉ số thuộc nhóm đỏ.
4. Đối chiếu với `2k(n-k)` và tổng `n(n-1)`.
5. So sánh bản số thực với tỷ số của hai số đếm.
6. So sánh bản modulo với số đếm thuận lợi nhân nghịch đảo số đếm tổng.

Không nên lấy số thực đã làm tròn rồi chuyển sang modulo để tạo đáp án kiểm thử.

### 10.3. Kiểm tra bất biến

Với công thức ví dụ:

- `P(n,0)=P(n,n)=0`.
- `P(2,1)=1`.
- `P(n,k)=P(n,n-k)`.
- Trong miền số thực, `0 <= P <= 1`.

Ba tính chất đầu dùng được cho cả hai phiên bản. Tính chất cuối chỉ là kiểm tra độ lớn của xác suất thực, không áp lên phần dư modulo.

Ngoài ra, kiểm tra số token đầu ra và cách định dạng:

- Số thực dùng dấu chấm thập phân, không tự thêm ký hiệu `%`.
- Modulo in một số nguyên, không in dạng `200000002.000000`.
- Không in thêm lời giải thích hoặc dòng debug vào đầu ra nộp chấm.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai | Hướng sửa |
|---|---|---|
| Dùng `a/b` khi `a,b` là số nguyên để tính xác suất thực | Bị chia nguyên trước | Chuyển ít nhất một toán hạng trước phép chia |
| Dùng `(a/b)%p` | Đây không phải phép chia modulo | Nhân với nghịch đảo nếu nó tồn tại |
| Tính bằng `double` rồi làm tròn thành đáp án modulo | Mất thông tin phân số | Tính tử, mẫu hoặc chuyển trạng thái trong số học modulo |
| Dùng `b^(p-2)` với modulo hợp số | Điều kiện Fermat không được bảo đảm | Kiểm tra `gcd`, dùng Euclid mở rộng khi phù hợp |
| Nghịch đảo mẫu bằng 0 | 0 không có nghịch đảo | Xem lại rút gọn và thuật toán trước khi lấy modulo |
| Cho rằng `0/0` theo modulo bằng 0 | Có thể đã mất thừa số chung | Giữ thông tin cần thiết trước khi giảm modulo |
| Đổi `n-1` thành `n` khi rút không hoàn lại | Đã dùng mô hình có hoàn lại | Sửa công thức theo phép thử |
| So sánh hai phần dư để chọn xác suất lớn hơn | Modulo không giữ thứ tự | So sánh bằng mô hình số thực hoặc phân số phù hợp |
| Nhân nhiều số rồi mới lấy modulo | Có thể tràn số ở giữa | Lấy modulo từng bước, kiểm tra kiểu dữ liệu |
| Chỉ tăng số chữ số in ra khi bị Wrong Answer | Không sửa được lỗi mô hình hay sai số đã tích lũy | Đối chiếu công thức, kiểu phép toán và giới hạn |

## 12. Bài tập tự luyện

### Bài 1: Chọn cách biểu diễn

Với mỗi yêu cầu sau, nêu cách tính và đầu ra phù hợp:

1. In xác suất trúng thưởng, sai số tuyệt đối không quá `1e-8`.
2. In `A · B^{-1} mod 998244353`, đề bảo đảm mẫu tối giản không chia hết cho modulo.
3. In số cách chọn ba người modulo `1000000007`.
4. Chọn phương án có xác suất thành công lớn nhất.

### Bài 2: Kiểm tra phép chia

Theo modulo `7`:

1. Tìm mã hóa của `2/3`.
2. Giải thích vì sao không thể nghịch đảo `14`.
3. Phân số `7/14` có mã hóa sau khi rút gọn không?
4. Phân số `1/7` có mã hóa theo định nghĩa nghịch đảo mẫu không?

### Bài 3: Phát hiện lỗi cài đặt

Đoạn mã sau có ít nhất hai vấn đề cần kiểm tra. Hãy sửa cho hợp đồng đầu ra số thực:

~~~cpp
int favorable, total;
cin >> favorable >> total;
double probability = favorable / total;
cout << probability << '\n';
~~~

Giả sử `0 <= favorable <= total` và `total > 0`. Sau đó giải thích vì sao không thể chỉ thêm `% MOD` để biến chương trình thành lời giải cho đầu ra modulo.

### Bài 4: Thay đổi ràng buộc

Nếu bài rút bi cho phép `n = 1000000007`, lập luận nào trong bản modulo đã mất hiệu lực? Với `k=0`, xác suất thực bằng bao nhiêu? Vì sao điều đó không hợp thức hóa việc gọi nghịch đảo của `n(n-1) mod p`?

## 13. Tự đối chiếu

**Bài 1**

1. Dùng số thực với độ chính xác và định dạng đủ theo sai số của đề.
2. Dùng số nguyên modulo; mọi phép chia trong thuật toán phải được kiểm tra điều kiện nghịch đảo.
3. Đây là bài đếm; không tự chia cho tổng số lựa chọn.
4. Cần so sánh giá trị xác suất, không so sánh phần dư.

**Bài 2**

- `3^{-1} ≡ 5 (mod 7)`, nên `2/3` có mã hóa `2·5 mod 7 = 3`.
- `14 mod 7 = 0`, không có nghịch đảo.
- `7/14 = 1/2`, có mã hóa `4` theo modulo `7` sau khi rút gọn trên số nguyên.
- `1/7` không có mã hóa theo định nghĩa này vì mẫu tối giản không khả nghịch.

**Bài 3**

Phải chuyển kiểu trước phép chia và xuất đủ chữ số, chẳng hạn:

~~~cpp
long double probability =
    static_cast<long double>(favorable) / total;
cout << fixed << setprecision(12) << probability << '\n';
~~~

Độ chính xác cần thiết cuối cùng vẫn do đề quy định. Nếu đầu vào lớn hơn miền `int`, còn phải đổi kiểu đọc. Đầu ra modulo yêu cầu tính nghịch đảo của mẫu hợp lệ, không phải lấy phần dư của một xấp xỉ số thực.

**Bài 4**

Với `n=p`, `n mod p=0`, nên mẫu đang dùng không còn khả nghịch. Riêng `k=0`, biến cố bất khả thi nên xác suất là `0=0/1`, có mã hóa là 0. Đây là kết quả từ mô hình hoặc rút gọn hợp lệ, không phải vì `0` có nghịch đảo. Các giá trị `k` khác phải được phân tích riêng theo định nghĩa và bảo đảm của đề.

## 14. Checklist trước khi nộp

- [ ] Đã xác định đúng phép thử, có hay không hoàn lại và điều kiện đồng xác suất.
- [ ] Đã đọc chính xác yêu cầu: số thực, phân số, số cách hay xác suất modulo.
- [ ] Bản số thực không chia nguyên ngoài ý muốn và không tràn trước khi chuyển kiểu.
- [ ] Số chữ số đầu ra phù hợp với quy tắc chấm, không chỉ với ví dụ.
- [ ] Mọi mẫu cần nghịch đảo đều được chứng minh nguyên tố cùng nhau với modulo.
- [ ] Không dùng Fermat cho một modulo chưa được bảo đảm nguyên tố.
- [ ] Không làm mất thông tin rút gọn bằng cách giảm tử, mẫu về 0 quá sớm.
- [ ] Tích trung gian an toàn với kiểu số nguyên đang dùng.
- [ ] Đã thử xác suất 0, xác suất 1, phân số lặp và giới hạn lớn.
- [ ] Không dùng thứ tự phần dư để suy ra thứ tự xác suất.

**Ghi nhớ:** Số thực xấp xỉ độ lớn của xác suất; modulo mã hóa một phân số bằng phép nhân nghịch đảo. Chúng phục vụ hai hợp đồng đầu ra khác nhau và không thể tùy ý chuyển đổi cho nhau.

