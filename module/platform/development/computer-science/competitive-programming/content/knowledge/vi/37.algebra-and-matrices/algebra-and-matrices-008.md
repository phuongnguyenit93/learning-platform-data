# Nội suy đa thức và nhận diện điều kiện áp dụng

## 1. Bài toán mà nội suy giải quyết

Bạn biết giá trị của một hàm tại một số điểm và muốn tính giá trị tại một điểm khác. Trong lập trình thi đấu, điểm cần tính có thể rất lớn, còn số mẫu chỉ vài nghìn hoặc vài trăm nghìn.

Nội suy đa thức hữu ích khi có bảo đảm rằng hàm cần tìm là đa thức bậc nhỏ. Ví dụ:

- Tính một tổng lũy thừa tại chỉ số rất lớn.
- Tính giá trị của một đa thức khi đề cho các giá trị mẫu thay vì hệ số.
- Khai thác một công thức đếm đã được chứng minh là đa thức theo một tham số.

Điều quan trọng nhất không phải là thuộc công thức Lagrange, mà là trả lời đúng câu hỏi: **Vì sao dữ liệu này thật sự xác định đáp án cần tìm?**

Bài học tập trung vào nội suy chính xác trên trường số dư modulo số nguyên tố, đặc biệt khi các điểm mẫu là `0, 1, ..., d`.

### Mục tiêu

Sau bài này, bạn có thể:

1. Kiểm tra điều kiện tồn tại và tính duy nhất của đa thức nội suy.
2. Phân biệt một giả thuyết từ dữ liệu với một bảo đảm về bậc.
3. Dùng nội suy Lagrange tổng quát và nhận ra trường hợp có thể tối ưu xuống tuyến tính.
4. Cài đặt lời giải modulo an toàn, kể cả khi điểm hỏi trùng điểm mẫu.
5. Tự tạo ca kiểm thử để phát hiện lỗi dấu, chỉ số và điều kiện modulo.

## 2. Khi nào các giá trị mẫu là đủ?

Giả sử cần tìm đa thức `f` có bậc không quá `d`. Nếu biết `d + 1` giá trị:

```text
f(x_0) = y_0
f(x_1) = y_1
...
f(x_d) = y_d
```

và các hoành độ `x_i` đôi một khác nhau trong một trường, thì có đúng một đa thức bậc không quá `d` thỏa mãn các giá trị đó.

“Bậc không quá d” bao gồm cả đa thức bậc thấp hơn. Không cần bậc phải bằng đúng `d`.

### 2.1. Vì sao duy nhất?

Giả sử hai đa thức `f` và `g`, đều có bậc không quá `d`, cùng khớp mọi mẫu. Khi đó:

```text
h(x) = f(x) - g(x)
```

có ít nhất `d + 1` nghiệm phân biệt. Nhưng một đa thức khác không bậc không quá `d` trên một trường chỉ có tối đa `d` nghiệm. Vì thế `h = 0`, tức `f = g`.

Phần “trên một trường” rất quan trọng. Không được chuyển nguyên lập luận này sang mọi modulo hợp số.

### 2.2. Dữ liệu không tự chứng minh được bậc

Giả sử tất cả `d + 1` mẫu tại `0, 1, ..., d` đều bằng 0. Đa thức hằng 0 khớp dữ liệu, nhưng đa thức:

```text
q(x) = x(x - 1)...(x - d)
```

cũng khớp. Hai đa thức thường cho kết quả khác nhau tại điểm khác các nút mẫu.

Vì vậy:

- Nếu đề bảo đảm bậc không quá `d`, số mẫu trên là đủ.
- Nếu bạn đã chứng minh giới hạn bậc từ công thức hoặc cấu trúc bài toán, có thể dùng nội suy.
- Nếu chỉ nhìn vài số đầu rồi đoán, nội suy chỉ cho một đa thức khớp mẫu, chưa chắc cho đáp án đúng.

Kiểm tra thêm vài điểm giúp bác bỏ một giả thuyết sai, nhưng không thay thế chứng minh giới hạn bậc cho mọi đầu vào.

## 3. Chọn miền tính toán trước khi dùng công thức

### 3.1. Trên số thực hoặc số hữu tỉ

Với các hoành độ phân biệt, công thức nội suy có nghĩa trên số hữu tỉ hoặc số thực.

Tuy nhiên, `double` có sai số. Tích nhiều hiệu số, các số hạng rất lớn và phép cộng triệt tiêu có thể khiến kết quả sai đáng kể. Không nên nội suy bằng `double` rồi làm tròn để giải một bài yêu cầu đáp án nguyên chính xác nếu không có phân tích sai số phù hợp.

### 3.2. Modulo số nguyên tố p

Các số dư modulo một số nguyên tố `p` tạo thành một trường. Mọi phần tử khác 0 có nghịch đảo:

```text
a^(-1) ≡ a^(p - 2) (mod p), nếu a không chia hết cho p.
```

Trong miền này, “hai điểm khác nhau” nghĩa là **khác số dư modulo p**.

Ví dụ, hai số nguyên `2` và `p + 2` khác nhau trên trục số nguyên nhưng là cùng một phần tử modulo `p`. Không thể dùng chúng như hai nút mẫu độc lập.

Với các nút `0, 1, ..., d`, cần:

```text
d < p.
```

Điều kiện này bảo đảm:

- Có `d + 1` nút phân biệt modulo `p`.
- Các giai thừa `0!, 1!, ..., d!` đều khác 0 modulo `p`.
- Những mẫu số xuất hiện trong công thức đều khả nghịch.

Nếu `f` là đa thức trên trường này, việc tính `f(x)` chỉ phụ thuộc vào `x mod p`. Vì vậy một chỉ số nguyên rất lớn có thể được chuẩn hóa về số dư trước khi tính.

Điều này không có nghĩa mọi dãy số lấy modulo đều tuần hoàn chu kỳ `p`. Phải có mô hình đa thức phù hợp trước đã.

### 3.3. Modulo hợp số

Không được dùng `a^(m - 2)` để tìm nghịch đảo modulo một hợp số `m`.

Ví dụ, modulo 8, hai nút `0` và `2` cho hiệu bằng 2, không có nghịch đảo. Hai đa thức bậc nhất:

```text
f(x) = x
g(x) = 5x
```

cùng cho `f(0) = g(0) = 0`, `f(2) = g(2) = 2` modulo 8, nhưng khác nhau tại `x = 1`.

Nội suy Lagrange vẫn dùng được trong một số bài modulo hợp số nếu **mọi hiệu giữa hai nút đều là phần tử khả nghịch**, tức có gcd với modulo bằng 1. Khi đó phải tìm nghịch đảo đúng, chẳng hạn bằng Euclid mở rộng. Đây là điều kiện cần kiểm tra riêng, không thuộc phạm vi cài đặt modulo nguyên tố dưới đây.

## 4. Công thức Lagrange tổng quát

Với `d + 1` nút phân biệt, đặt:

$$
L_i(x)=\prod_{\substack{0\le j\le d\\j\ne i}}
\frac{x-x_j}{x_i-x_j}.
$$

Khi đó:

$$
f(x)=\sum_{i=0}^{d} y_iL_i(x).
$$

Trong tính toán modulo, mỗi phép chia được thay bằng phép nhân với nghịch đảo của mẫu số.

### Vì sao công thức đúng?

Mỗi `L_i` có bậc `d` và có tính chất:

```text
L_i(x_i) = 1
L_i(x_j) = 0 khi j khác i.
```

Do đó tổng `Σ y_i L_i(x)` có bậc không quá `d` và khớp mọi giá trị mẫu. Tính duy nhất ở phần trước chứng minh đây chính là đa thức cần tìm.

### Cách tính trực tiếp tại một điểm t

```text
answer = 0
với mỗi i từ 0 đến d:
    numerator = 1
    denominator = 1
    với mỗi j khác i:
        numerator *= t - x_j
        denominator *= x_i - x_j
    answer += y_i * numerator * inverse(denominator)
```

Có `O(d²)` phép nhân. Nếu mỗi mẫu số được nghịch đảo riêng bằng lũy thừa nhanh, thời gian là `O(d² + d log p)`, không phải chỉ riêng chi phí nhân.

Cách này thích hợp với số mẫu nhỏ hoặc các hoành độ không có cấu trúc đặc biệt. Nó cũng là một lời giải đối chiếu tốt khi kiểm thử thuật toán nhanh trên dữ liệu nhỏ.

Công thức tổng quát vẫn đúng khi `t` trùng một nút: tại nút đó, một đa thức cơ sở bằng 1 và các đa thức còn lại bằng 0. Tuy nhiên, một số cách biến đổi công thức có thể tạo ra phép nghịch đảo của 0; cần xử lý cẩn thận.

## 5. Tối ưu khi biết f(0), f(1), ..., f(d)

Đây là cấu hình thường gặp nhất trong lập trình thi đấu.

Ta có `x_i = i`, vì vậy:

$$
f(t)=\sum_{i=0}^{d} y_i
\frac{\prod_{j\ne i}(t-j)}
{\prod_{j\ne i}(i-j)}.
$$

Hai thành phần cần tối ưu là tử số và mẫu số.

### 5.1. Mẫu số trở thành giai thừa

Tách các chỉ số nhỏ hơn và lớn hơn `i`:

$$
\begin{aligned}
\prod_{j\ne i}(i-j)
&=(i-0)(i-1)\cdots(i-(i-1))\\
&\quad\cdot(i-(i+1))\cdots(i-d)\\
&=i!\,(-1)^{d-i}(d-i)!.
\end{aligned}
$$

Do đó nghịch đảo mẫu số là:

$$
(-1)^{d-i}\,(i!)^{-1}\,((d-i)!)^{-1}.
$$

Dấu phụ thuộc vào **d - i**, tức số lượng thừa số âm, không phải luôn phụ thuộc vào `i`.

Tiền xử lý:

```text
fact[i]    = i! mod p
invFact[i] = nghịch đảo của i! modulo p
```

Chỉ cần một lần lũy thừa nhanh:

```text
invFact[d] = fact[d]^(p - 2) mod p
invFact[i - 1] = invFact[i] * i mod p
```

Tổng chi phí là `O(d + log p)`.

### 5.2. Tử số từ tích tiền tố và hậu tố

Đặt:

$$
\mathrm{pre}[k]=\prod_{j=0}^{k-1}(t-j),
\qquad \mathrm{pre}[0]=1,
$$

và:

$$
\mathrm{suf}[k]=\prod_{j=k}^{d}(t-j),
\qquad \mathrm{suf}[d+1]=1.
$$

Khi đó:

$$
\prod_{j\ne i}(t-j)=\mathrm{pre}[i]\,\mathrm{suf}[i+1].
$$

Mỗi tử số được lấy trong `O(1)` sau khi xây hai mảng trong `O(d)`.

Không dùng trực tiếp biểu thức:

```text
tích tất cả (t - j) / (t - i)
```

nếu chưa xử lý trường hợp `t = i` trong trường modulo. Khi ấy cả tử và mẫu có thể bằng 0. Mảng tiền tố, hậu tố tránh việc phải nghịch đảo các hiệu `t - i`.

### 5.3. Công thức hoàn chỉnh

$$
f(t)=\sum_{i=0}^{d}
y_i\,\mathrm{pre}[i]\,\mathrm{suf}[i+1]\,
\mathrm{invFact}[i]\,\mathrm{invFact}[d-i]\,
(-1)^{d-i}
\pmod p.
$$

Tổng thời gian cho một lần đánh giá là `O(d + log p)`, bộ nhớ `O(d)`.

Nếu chuẩn hóa `t = x mod p` rồi thấy `0 ≤ t ≤ d`, trả ngay `y_t`. Đây vừa là tối ưu, vừa giúp nhìn rõ trường hợp điểm hỏi trùng nút.

## 6. Ví dụ tính tay

Xét đa thức bậc không quá 3, được cho bởi:

| i | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| f(i) | 0 | 1 | 5 | 14 |

Cần tính `f(10)`. Làm trên số hữu tỉ để dễ quan sát các hệ số:

```text
L_0(10) = (9 * 8 * 7) / ((-1) * (-2) * (-3)) = -84
L_1(10) = (10 * 8 * 7) / (1 * (-1) * (-2))    = 280
L_2(10) = (10 * 9 * 7) / (2 * 1 * (-1))       = -315
L_3(10) = (10 * 9 * 8) / (3 * 2 * 1)          = 120
```

Suy ra:

```text
f(10) = 0 * (-84) + 1 * 280 + 5 * (-315) + 14 * 120
      = 385.
```

Các giá trị mẫu này chính là tổng bình phương từ 1 đến `i`. Khi tính modulo `1 000 000 007`, các số âm được thay bằng số dư tương ứng và kết quả vẫn là 385.

Chỉ riêng bốn số trên không chứng minh một dãy bất kỳ là tổng bình phương. Trong ví dụ này, giả thiết bậc không quá 3 là một phần của bài toán.

## 7. Bài toán mẫu và cài đặt C++17

### Đề bài

Cho số nguyên `d`, một số nguyên `x`, cùng `d + 1` giá trị `y_0, ..., y_d`.

Biết rằng tồn tại đa thức `f` trên trường modulo `P = 1 000 000 007`, bậc không quá `d`, thỏa mãn:

```text
f(i) = y_i (mod P), với mọi i từ 0 đến d.
```

Hãy tính `f(x) mod P`.

Ràng buộc:

- `0 ≤ d ≤ 200 000`.
- `0 ≤ x ≤ 10^18`.
- `0 ≤ y_i < P`.
- Giới hạn bộ nhớ giả định: 256 MiB.

Đầu vào:

```text
d x
y_0 y_1 ... y_d
```

Đầu ra: một số dư trong đoạn `[0, P - 1]`.

Ví dụ:

```text
Input
3 10
0 1 5 14

Output
385
```

### Lời giải

1. Chuẩn hóa `t = x mod P`.
2. Nếu `t` nằm trong `0..d`, trả ngay giá trị mẫu.
3. Tính giai thừa và nghịch đảo giai thừa.
4. Xây tích tiền tố, hậu tố của các hiệu `t - i`.
5. Cộng các số hạng Lagrange, xử lý dấu theo `d - i`.

```cpp
#include <bits/stdc++.h>
using namespace std;

using int64 = long long;
constexpr int64 MOD = 1'000'000'007LL;

int64 modPow(int64 a, int64 e) {
    int64 result = 1;
    while (e > 0) {
        if (e & 1LL) result = result * a % MOD;
        a = a * a % MOD;
        e >>= 1LL;
    }
    return result;
}

// y[i] = f(i), i = 0..d.
// Tien dieu kien:
// - MOD la so nguyen to.
// - d < MOD.
// - Bac cua f khong vuot qua d.
// - Moi y[i] da nam trong [0, MOD - 1].
int64 interpolateConsecutive(const vector<int64>& y, int64 x) {
    const int d = static_cast<int>(y.size()) - 1;

    // Cung ho tro x am neu tai su dung ham o bai khac.
    int64 t = x % MOD;
    if (t < 0) t += MOD;

    if (t <= d) {
        return y[static_cast<size_t>(t)];
    }

    vector<int64> fact(d + 1), invFact(d + 1);
    fact[0] = 1;
    for (int i = 1; i <= d; ++i) {
        fact[i] = fact[i - 1] * i % MOD;
    }

    invFact[d] = modPow(fact[d], MOD - 2);
    for (int i = d; i >= 1; --i) {
        invFact[i - 1] = invFact[i] * i % MOD;
    }

    vector<int64> pre(d + 2), suf(d + 2);
    pre[0] = 1;
    for (int i = 0; i <= d; ++i) {
        const int64 diff = (t - i + MOD) % MOD;
        pre[i + 1] = pre[i] * diff % MOD;
    }

    suf[d + 1] = 1;
    for (int i = d; i >= 0; --i) {
        const int64 diff = (t - i + MOD) % MOD;
        suf[i] = suf[i + 1] * diff % MOD;
    }

    int64 answer = 0;
    for (int i = 0; i <= d; ++i) {
        int64 term = y[i] * pre[i] % MOD;
        term = term * suf[i + 1] % MOD;
        term = term * invFact[i] % MOD;
        term = term * invFact[d - i] % MOD;

        if ((d - i) & 1) {
            term = (MOD - term) % MOD;
        }

        answer += term;
        if (answer >= MOD) answer -= MOD;
    }
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int d;
    int64 x;
    cin >> d >> x;

    vector<int64> y(d + 1);
    for (int i = 0; i <= d; ++i) {
        cin >> y[i];
    }

    cout << interpolateConsecutive(y, x) << '\n';
    return 0;
}
```

### Vì sao kiểu số không tràn?

Mọi toán hạng sau chuẩn hóa nhỏ hơn `MOD`. Tích lớn nhất của hai số dư nhỏ hơn `(MOD - 1)²`, vẫn nằm trong phạm vi của `long long` có dấu 64 bit.

Đoạn mã lấy modulo **sau từng phép nhân hai số**. Không gộp năm, sáu thừa số rồi mới lấy modulo.

Nếu chuyển sang modulo lớn hơn nhiều, lập luận này có thể không còn đúng. Khi đó cần kiểu trung gian rộng hơn như `__int128` hoặc kỹ thuật nhân modulo phù hợp.

### Độ phức tạp và bộ nhớ

- Đọc dữ liệu: `O(d)`.
- Tiền xử lý và xây tích: `O(d + log P)`.
- Cộng các số hạng: `O(d)`.
- Tổng: `O(d + log P)` thời gian, `O(d)` bộ nhớ.

Có năm mảng số nguyên 64 bit chính: `y`, `fact`, `invFact`, `pre`, `suf`. Với `d = 200 000`, chúng dùng khoảng 8 triệu byte, chưa tính chi phí nhỏ của các đối tượng và chương trình.

Khi hỏi nhiều điểm với cùng bộ mẫu, có thể tái sử dụng `fact` và `invFact`. Cách này vẫn cần `O(d)` cho mỗi điểm hỏi; nó không tự biến thành thuật toán `O(1)` mỗi truy vấn.

## 8. Chứng minh tính đúng đắn của cài đặt

**Bước 1: Chuẩn hóa điểm hỏi.** Vì `f` là đa thức trên trường modulo `P`, `f(x) = f(x mod P)`. Ta chỉ cần tính tại `t`.

**Bước 2: Điểm hỏi là nút mẫu.** Nếu `0 ≤ t ≤ d`, giả thiết cho trực tiếp `f(t) = y_t`, nên trả về giá trị đó là đúng.

**Bước 3: Giá trị của hai mảng tích.** Theo cách xây dựng, `pre[i]` là tích của `t - j` với `j < i`, còn `suf[i + 1]` là tích với `j > i`. Tích của chúng chính là tử số của đa thức cơ sở thứ `i`.

**Bước 4: Giá trị nghịch đảo mẫu số.** Vì `d < P`, mọi giai thừa cần dùng đều khác 0. Biểu thức `invFact[i] * invFact[d - i]` cùng dấu `(-1)^(d - i)` là nghịch đảo của `∏(i - j)` với `j ≠ i`.

**Bước 5: Cộng đóng góp.** Mỗi vòng lặp cộng đúng `y_i L_i(t)`. Theo công thức Lagrange, tổng là giá trị của đa thức duy nhất bậc không quá `d` khớp các mẫu, tức `f(t)`. Kết hợp với bước 1, kết quả là `f(x) mod P`.

## 9. Nhận diện ứng dụng: tổng lũy thừa

Xét:

$$
S_k(n)=\sum_{i=1}^{n} i^k,
\qquad S_k(0)=0.
$$

Với `k` là số nguyên không âm cố định, `S_k(n)` là một đa thức theo `n` trên số hữu tỉ, có bậc `k + 1`.

Một trực giác đến từ sai phân:

```text
S_k(n + 1) - S_k(n) = (n + 1)^k.
```

Sai phân làm giảm một bậc của đa thức không hằng trên số hữu tỉ; phép lấy tổng rời rạc tương ứng làm tăng một bậc. Có thể xây dựng điều này bằng cơ sở các đa thức nhị thức, không cần biết trước toàn bộ hệ số theo lũy thừa của `n`.

Để chuyển an toàn sang nội suy modulo nguyên tố bằng cách trong bài, dùng điều kiện đủ:

```text
k + 1 < p.
```

Khi ấy, các mẫu số giai thừa đến `(k + 1)!` trong biểu diễn Newton đều khả nghịch modulo `p`, nên đa thức tổng chuyển được sang trường số dư.

Cách giải:

1. Đặt `d = k + 1`.
2. Tính `y_0 = 0`.
3. Với `i = 1..d`, tính `y_i = (y_(i-1) + i^k) mod p`.
4. Dùng `d + 1 = k + 2` mẫu tại `0..k + 1` để đánh giá tại `n`.

Nếu tính từng `i^k` bằng lũy thừa nhanh, tạo mẫu mất `O((k + 1) log(k + 2))` thời gian; bước nội suy mất `O(k + log p)`.

Với `k = 2`, cần bốn mẫu `0, 1, 5, 14`. Đa thức là:

$$
S_2(n)=\frac{n(n+1)(2n+1)}{6}.
$$

Ở bài riêng này, dùng công thức đóng còn đơn giản hơn nội suy. Nội suy có giá trị khi bậc thay đổi theo đầu vào hoặc công thức hệ số không thuận tiện để viết trực tiếp.

Không áp dụng máy móc nếu `k + 1 ≥ p`: các nút sẽ trùng số dư hoặc giai thừa có thể bằng 0. Phải phân tích lại bài toán thay vì tiếp tục lấy nghịch đảo.

## 10. Sai phân hữu hạn: công cụ nhận diện, không phải bằng chứng từ ít mẫu

Với các nút cách đều, lập bảng:

```text
f:          0   1   5  14
sai phan 1:   1   4   9
sai phan 2:     3   5
sai phan 3:       2
```

Trên số hữu tỉ, đa thức bậc `d` có sai phân bậc `d` là hằng và sai phân bậc `d + 1` bằng 0. Trên trường modulo `p`, tính chất giảm đúng một bậc được dùng an toàn với bậc nhỏ hơn `p`; ngoài phạm vi này, hệ số đầu có thể triệt tiêu do đặc trưng của trường.

Một cách biểu diễn khác là công thức Newton:

$$
f(x)=\sum_{j=0}^{d}\Delta^j f(0)\binom{x}{j},
\qquad
\binom{x}{j}=\frac{x(x-1)\cdots(x-j+1)}{j!}.
$$

Trong trường modulo, đây là đa thức nhị thức với mẫu số `j!`, không phải yêu cầu `x` phải là số nguyên dương lớn hơn `j`. Điều kiện `d < p` bảo đảm các phép chia có nghĩa.

Bảng sai phân giúp:

- Kiểm tra kết quả lấy mẫu.
- Đưa ra giả thuyết về bậc để tìm chứng minh.
- Xây một cài đặt độc lập trên dữ liệu nhỏ để đối chiếu.

Nhưng một bảng hữu hạn có sai phân đẹp không chứng minh dãy tiếp tục như vậy mãi. Đặc biệt, chỉ có một phần tử ở hàng sai phân bậc cao nhất chưa cho thấy hàng đó là hằng trên toàn bộ dãy.

## 11. Chọn thuật toán theo dữ kiện

| Dữ kiện | Hướng phù hợp |
|---|---|
| Đã có hệ số của đa thức | Dùng Horner, thường `O(d)` mỗi điểm, không cần nội suy |
| Ít nút mẫu, hoành độ bất kỳ và phân biệt trong trường | Lagrange tổng quát |
| Nút là `0, 1, ..., d`, bậc không quá `d < p` | Lagrange với giai thừa, tích tiền tố và hậu tố |
| Nút là `a, a+h, ..., a+dh`, `h ≠ 0 mod p` | Đổi biến `u = (x-a)/h`, rồi dùng nút `0..d` |
| Có rất nhiều nút và rất nhiều điểm hỏi | Đánh giá tổng chi phí `O(qd)`; có thể cần thuật toán đa thức nhanh ngoài phạm vi bài |
| Chưa có giới hạn bậc đáng tin cậy | Chưa đủ cơ sở dùng nội suy để dự đoán |
| Đáp án thuộc một truy hồi hoặc hàm mũ | Xét truy hồi, lũy thừa ma trận hoặc cách riêng; không mặc định là đa thức |
| Modulo hợp số, có hiệu nút không khả nghịch | Công thức chuẩn trong bài không áp dụng |

Với đổi biến trên cấp số cộng, đặt `g(u) = f(a + hu)`. Khi `h` khả nghịch, `g` có cùng giới hạn bậc và `g(i)` chính là mẫu thứ `i`. Chỉ đổi biến điểm hỏi; không cần nội suy tại các hoành độ cũ bằng công thức tổng quát.

## 12. Lỗi thường gặp và cách tự kiểm tra

| Lỗi | Biểu hiện hoặc cách sửa |
|---|---|
| Dùng `d` mẫu cho đa thức bậc không quá `d` | Cần `d + 1` mẫu, trừ khi có thêm thông tin độc lập |
| Nhầm số mẫu với bậc | Với `m` mẫu tại `0..m-1`, đặt `d = m - 1` |
| Chỉ đoán bậc từ vài giá trị | Tìm chứng minh hoặc bảo đảm từ đề trước khi dùng |
| Hai nút khác nhau ở số nguyên nhưng trùng modulo | Chuẩn hóa và kiểm tra tính phân biệt trong trường |
| Dùng `(-1)^i` thay cho `(-1)^(d-i)` | Suy lại số thừa số âm của mẫu số |
| Dùng `suf[i]` thay cho `suf[i+1]` | Tử số phải bỏ đúng thừa số `t - i` |
| Chia cho `t-i` khi điểm hỏi là nút | Trả ngay mẫu hoặc dùng tích tiền tố, hậu tố |
| Quên dấu âm của phần dư trong C++ | Chuẩn hóa số dư về `[0, p-1]` |
| Tính tích bằng `int` rồi mới ép kiểu | Dùng toán hạng 64 bit ngay trước phép nhân |
| Nhân nhiều thừa số rồi mới lấy modulo | Lấy modulo sau từng phép nhân |
| `d ≥ p` nhưng vẫn nghịch đảo `fact[d]` | Không tiếp tục công thức này; điều kiện trường và nút đã hỏng |
| Kết quả đúng tại các mẫu nhưng sai ngoài mẫu | Kiểm tra dấu, giả thiết bậc và dùng điểm ngoài mẫu trong test |
| Nhiều truy vấn nhưng chỉ tính chi phí một lần | Ước lượng cả `q * d`, không chỉ tiền xử lý |

### Bộ kiểm thử tối thiểu

1. **Đa thức hằng:** `d = 0`, `y = [7]`, `x = 10^18`. Đáp án: 7.
2. **Đa thức không:** mọi `y_i = 0`. Mọi điểm hỏi đều cho 0.
3. **Đúng nút mẫu:** `d = 3`, `y = [0, 1, 5, 14]`, `x = 2`. Đáp án: 5.
4. **Trùng nút sau modulo:** cùng bộ mẫu, `x = 1 000 000 009`. Đáp án: 5 vì `x mod P = 2`.
5. **Ngoài vùng mẫu:** cùng bộ mẫu, `x = 10`. Đáp án: 385.
6. **Bậc chẵn để bắt lỗi dấu:** `d = 2`, `y = [1, 6, 17]`, `x = 3`. Đáp án: 34, từ `f(x) = 3x² + 2x + 1`.
7. **Hệ số âm dưới dạng số dư:** `d = 1`, `y = [0, P-1]`, `x = 2`. Đáp án: `P-2`, ứng với `f(x) = -x`.
8. **Giới hạn lớn:** `d = 200 000`, mọi mẫu bằng 7, điểm hỏi ngoài các nút. Kết quả vẫn là 7; dùng để đo thời gian và bộ nhớ.

### Kiểm thử ngẫu nhiên có đáp án chuẩn

Trên dữ liệu nhỏ:

1. Chọn ngẫu nhiên bậc `r ≤ d` và các hệ số modulo `P`.
2. Dùng Horner tính `f(0), ..., f(d)`.
3. Chọn nhiều điểm hỏi, gồm điểm mẫu và điểm ngoài mẫu.
4. So sánh nội suy với Horner tại từng điểm.
5. Nếu sai, in `d`, bộ hệ số, các mẫu và điểm hỏi để tái hiện.

Chọn cả `r < d` để kiểm tra trường hợp dữ liệu có nhiều mẫu hơn mức tối thiểu. Để thử điều kiện nút gần kích thước trường, có thể viết bản kiểm thử riêng với số nguyên tố nhỏ, nhưng vẫn phải giữ `d < p`.

## 13. Bài tập tự luyện

### Phần đề

1. Một đa thức bậc không quá 2 có `f(0) = 2`, `f(1) = 5`, `f(2) = 10`. Tính `f(4)` và nêu số mẫu tối thiểu cần có.
2. Modulo 7, có thể dùng công thức liên tiếp với `d = 7` không? Chỉ ra hai nút trùng nhau và một mẫu số không khả nghịch.
3. Đề cho `f(5), f(8), f(11), f(14)`, bảo đảm bậc không quá 3, modulo `P = 1 000 000 007`. Muốn tính `f(x)`, đổi biến thế nào?
4. Bạn thấy `a_0 = 1, a_1 = 2, a_2 = 4, a_3 = 8`. Nội suy bậc 3 cho `a_4 = 15`. Vì sao không thể kết luận đáp án của dãy là 15?
5. Cần tính `S_5(n) = 1^5 + ... + n^5` modulo `1 000 000 007`. Chọn `d`, khoảng chỉ số lấy mẫu và số mẫu.

### Tự đối chiếu

1. `f(x) = x² + 2x + 2`, nên `f(4) = 26`. Cần ít nhất 3 mẫu phân biệt nếu không có thông tin bổ sung.
2. Không. Nút 0 và 7 trùng nhau modulo 7; `7! ≡ 0`, không có nghịch đảo. Ngay công thức tổng quát cũng có hiệu hai nút bằng 0.
3. Đặt `g(u) = f(5 + 3u)`. Các mẫu trở thành `g(0)..g(3)`; điểm hỏi là `u = (x - 5) * 3^(-1) mod P`.
4. Bốn mẫu không bảo đảm dãy là đa thức bậc không quá 3. Dãy `2^n` cũng khớp bốn mẫu và cho `a_4 = 16`. Số 15 chỉ đúng nếu có thêm bảo đảm về đa thức.
5. `d = 6`; lấy mẫu `S_5(0)..S_5(6)`, tổng cộng 7 mẫu. Điều kiện `6 < P` được thỏa mãn.

## 14. Checklist trước khi nộp bài

- Đã có bảo đảm hoặc chứng minh hàm là đa thức với giới hạn bậc cụ thể?
- Có đủ `d + 1` nút và các nút phân biệt trong đúng miền tính toán?
- Mọi mẫu số cần dùng có nghịch đảo?
- Nếu dùng giai thừa liên tiếp, đã bảo đảm `d < p`?
- Đã chuẩn hóa điểm hỏi và xử lý việc trùng nút sau modulo?
- Đã kiểm tra dấu `d-i`, chỉ số hậu tố `i+1` và các tích 64 bit?
- Tổng chi phí, gồm tạo mẫu và mọi truy vấn, có nằm trong giới hạn?
- Đã thử điểm ngoài mẫu và so sánh với một cách tính độc lập?

Nội suy không tạo ra cấu trúc đa thức từ một dãy bất kỳ. Nó khai thác cấu trúc đã được bảo đảm để biến một chỉ số rất lớn thành một phép tính phụ thuộc chủ yếu vào bậc.
