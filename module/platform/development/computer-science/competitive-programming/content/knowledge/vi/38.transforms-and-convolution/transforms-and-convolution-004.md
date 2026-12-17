# Kết hợp nhiều mô đun khi miền kết quả vượt giới hạn

## 1. Vấn đề: NTT chính xác nhưng chỉ chính xác theo mô đun

Với hai dãy số nguyên `a[0..n-1]`, `b[0..m-1]`, tích chập tuyến tính là:

```text
c[k] = tổng a[i] * b[j] trên mọi cặp i + j = k
0 <= k < n + m - 1
```

NTT tính tích chập trong một trường hữu hạn. Chạy NTT theo số nguyên tố `p` cho ta `c[k] mod p`, không tự động cho hệ số nguyên `c[k]`.

Chẳng hạn, một hệ số bằng `p + 7` sẽ xuất hiện dưới dạng `7`. Đây không phải sai số làm tròn hay lỗi NTT: hai số đó có cùng phần dư. Khi kết quả là số cách, số cặp, hoặc hệ số đa thức lớn, một mô đun có thể không chứa đủ thông tin.

Cách xử lý là chạy cùng phép tích chập theo nhiều mô đun nguyên tố khác nhau, rồi ghép các phần dư bằng **định lý số dư Trung Hoa**, thường gọi là CRT. Điều quyết định không chỉ là số mô đun, mà là **tích các mô đun có lớn hơn miền kết quả cần phân biệt hay không**.

Bài này tập trung vào ba việc trong một lời giải thi đấu:

- Chứng minh cận của hệ số trước khi chọn mô đun.
- Khôi phục hệ số không âm hoặc có dấu mà không tràn số.
- Phân biệt khôi phục số nguyên với việc chỉ xuất kết quả theo một mô đun đích.

## 2. Phân loại đầu ra trước khi viết code

| Đề yêu cầu | Thông tin cần giữ |
|---|---|
| Tích chập modulo một số nguyên tố hỗ trợ NTT | Một lần tích chập theo đúng mô đun đó thường đủ |
| Hệ số nguyên không âm chính xác | Đủ mô đun để tích của chúng lớn hơn cận trên của hệ số |
| Hệ số nguyên có thể âm | Đủ mô đun để phân biệt toàn bộ khoảng âm và dương |
| Tích chập modulo một số bất kỳ `M` | Phải có cách chuyển kết quả sang `M` đúng về mặt đại số; CRT một cách máy móc chưa đủ |

Không nên dùng nhiều mô đun chỉ vì đầu vào “trông lớn”. Đầu vào lớn nhưng đầu ra được yêu cầu modulo `998244353` vẫn có thể giải bằng một NTT theo chính mô đun đó. Ngược lại, đầu vào nhỏ nhưng có rất nhiều số hạng cộng dồn vẫn có thể làm hệ số vượt một mô đun.

## 3. Từ ràng buộc đến cận hệ số

Đặt:

```text
A = max |a[i]|
B = max |b[j]|
K = min(n, m)
H = K * A * B
```

Mỗi hệ số có nhiều nhất `K` tích. Bất đẳng thức tam giác cho:

```text
|c[k]| <= H
```

Đây là cận an toàn, không nhất thiết chặt. Nếu cần giảm số lần NTT, có thể dùng thông tin mạnh hơn:

- Ở vị trí `k`, số tích thực sự là `min(n-1,k) - max(0,k-m+1) + 1`.
- Với dãy tần suất không âm có tổng lần lượt là `S_a`, `S_b`, mọi hệ số không vượt `S_a * S_b`.
- Với dữ liệu không âm, có thể kết hợp các cận và lấy giá trị nhỏ nhất đã chứng minh đúng.
- Không được suy ra cận từ vài ca mẫu hoặc giả định rằng các số âm sẽ luôn triệt tiêu nhau.

### 3.1. Hệ số không âm

Giả sử `0 <= c[k] <= H`. Nếu tích các mô đun là `P`, điều kiện đủ là:

```text
P > H
```

CRT trả về đại diện duy nhất trong `[0, P)`; đại diện này chính là hệ số cần tìm. Phải dùng bất đẳng thức nghiêm: nếu `P = H`, hai khả năng `0` và `P` có cùng các phần dư.

### 3.2. Hệ số có dấu

Giả sử `-H <= c[k] <= H`. Điều kiện đủ là:

```text
P > 2 * H
```

CRT trước hết trả về `x` trong `[0, P)`. Chuyển về đại diện có dấu:

```text
nếu x > P / 2: c[k] = x - P
ngược lại:     c[k] = x
```

Trong công thức này, `P / 2` là phép chia nguyên. Với các mô đun lẻ, `P` lẻ nên không có trường hợp nằm đúng nửa vòng.

Lý do duy nhất: nếu hai số trong `[-H, H]` có cùng phần dư theo mọi mô đun, hiệu của chúng chia hết cho `P`. Nhưng độ lớn hiệu không vượt `2H < P`, nên hiệu chỉ có thể bằng 0.

### 3.3. Ví dụ chọn số mô đun

Cho `n, m <= 200000` và `|a[i]|, |b[j]| <= 10^9`:

```text
H <= 200000 * 10^9 * 10^9 = 2 * 10^23
```

Hai số nguyên tố cỡ `10^9` chỉ có tích cỡ `10^18`, không đủ. Ba số nguyên tố cỡ đó có thể đủ, nhưng vẫn phải kiểm tra tích thật và độ dài NTT mà từng số hỗ trợ.

Cũng từ cận này, `long long` không đủ lưu mọi hệ số chính xác. Chạy NTT đúng nhưng ép kết quả CRT về 64 bit vẫn làm lời giải sai.

## 4. Chọn bộ mô đun: đủ miền giá trị và đủ độ dài

Một bộ dùng trong cài đặt bên dưới:

| Mô đun `p` | Phân tích `p - 1` | Căn nguyên thủy dùng | Độ dài NTT lũy thừa hai tối đa |
|---|---|---|---|
| 998244353 | 119 × 2^23 | 3 | 2^23 |
| 1004535809 | 479 × 2^21 | 3 | 2^21 |
| 469762049 | 7 × 2^26 | 3 | 2^26 |

Ba số nguyên tố khác nhau nên đôi một nguyên tố cùng nhau. Tích của chúng xấp xỉ `4.71 * 10^26`, đủ cho ví dụ ở trên kể cả khi có hệ số âm.

Đối với tích chập tuyến tính, đặt `L = n + m - 1` và chọn `N` là lũy thừa hai nhỏ nhất không dưới `L`. **Mọi mô đun tham gia đều phải hỗ trợ độ dài `N`.** Bộ trên chỉ dùng chung được đến `N = 2^21`, dù hai mô đun còn lại hỗ trợ dài hơn.

Quy trình lựa chọn:

1. Tính `L`, `N` và cận `H`.
2. Lọc các mô đun có `p - 1` chia hết cho `N`.
3. Chọn đủ mô đun để tích `P > H` hoặc `P > 2H`, tùy dấu.
4. Kiểm tra kiểu dữ liệu chứa được các phép nhân trong CRT.
5. Ước lượng tổng thời gian và bộ nhớ, không chỉ độ phức tạp ký hiệu.

Đừng nhầm hai giới hạn độc lập: CRT mở rộng miền **giá trị hệ số**, không mở rộng **độ dài biến đổi** của một mô đun.

## 5. Ghép hai mô đun

Cần tìm `x` thỏa:

```text
x ≡ r1 (mod p1)
x ≡ r2 (mod p2)
0 <= x < p1 * p2
```

Viết `x = r1 + p1 * t`. Thay vào đồng dư thứ hai:

```text
t = (r2 - r1) * inverse(p1 mod p2) mod p2
x = r1 + p1 * t
```

Ở đây `t` được chuẩn hóa vào `[0, p2)`. Nghịch đảo tồn tại vì hai mô đun nguyên tố cùng nhau. Với mô đun nguyên tố, có thể tính `inverse(u) = u^(p-2) mod p`.

**Chuẩn hóa số âm:** trong C++, `(-1) % p` vẫn âm. Với hiệu `d`, phải dùng `d %= p; if (d < 0) d += p;` trước khi coi nó là phần dư chuẩn.

Ví dụ chỉ để minh họa CRT, không phải bộ tham số NTT:

```text
p1 = 3, p2 = 5
r1 = 2, r2 = 2
inverse(3 mod 5) = 2

t = (2 - 2) * 2 mod 5 = 0
x12 = 2
```

Thông tin này xác định số cần tìm modulo 15, chưa đủ để biết đó là 2, 17, hay một số khác cùng lớp đồng dư.

## 6. Thêm mô đun thứ ba bằng biểu diễn hỗn hợp

Sau khi ghép hai mô đun, có:

```text
x12 = r1 + p1 * t2
0 <= x12 < p1 * p2
```

Đặt `P12 = p1 * p2`, rồi ghép `r3`:

```text
t3 = (r3 - x12 mod p3) * inverse(P12 mod p3) mod p3
x  = x12 + P12 * t3
P  = P12 * p3
```

Kết quả nằm trong `[0, P)` và khớp cả ba phần dư. Dạng:

```text
x = r1 + p1 * t2 + p1 * p2 * t3
```

là một biểu diễn cơ số hỗn hợp: mỗi chữ số `t2`, `t3` có miền riêng. Nghịch đảo chỉ phụ thuộc vào bộ mô đun nên tính **một lần**, không tính lại cho từng hệ số.

Tiếp ví dụ `p1=3, p2=5`, thêm `p3=7`, `r3=3`:

```text
P12 = 15
inverse(15 mod 7) = 1
t3 = (3 - 2) * 1 mod 7 = 1
x = 2 + 15 = 17
```

Nếu phần dư của một hệ số là `(2, 1, 3)` theo `(3, 5, 7)`, CRT trả về `101` trong `[0,105)`. Khi đã biết hệ số thuộc `[-H,H]` với `2H < 105`, đại diện có dấu là `101 - 105 = -4`.

### Vì sao không dùng công thức CRT tổng trực tiếp?

Công thức tổng với các tích `P / p_i` cũng đúng về đại số, nhưng các số hạng trung gian có thể lớn hơn nhiều so với chính `P`. Ghép từng mô đun giúp kiểm soát miền giá trị rõ ràng hơn.

Dù ghép tuần tự, vẫn cần kiểu rộng. Với bộ ba ở trên, tích hai mô đun vừa `long long`, nhưng tích ba mô đun cần `__int128`. Trong biểu thức C++, ép kiểu **trước phép nhân**:

```cpp
__int128 p12 = (__int128)p1 * p2; // đúng
// (__int128)(p1 * p2 * p3) vẫn có thể tràn trước khi ép kiểu
```

## 7. Nếu đề chỉ cần modulo M

Giả sử mô đun đích `M` không hỗ trợ độ dài NTT mong muốn. Có thể:

1. Tính tích chập theo các số nguyên tố NTT.
2. Khôi phục hệ số nguyên nhờ cận đã chứng minh.
3. Lấy hệ số đó modulo `M`.

Nếu đầu vào vốn là phần dư modulo `M`, có thể chuẩn hóa từng phần tử vào `[0,M)`. Khi ấy một cận không âm là:

```text
c[k] <= min(n,m) * (M - 1)^2
```

Phải chọn tích mô đun vượt cận này trước khi khôi phục. Đầu ra nhỏ hơn `M` **không có nghĩa** tích mô đun CRT chỉ cần lớn hơn `M`.

### Bẫy “CRT xong cứ lấy modulo M”

Theo các mô đun 3 và 5, hai số `1` và `16` cho cùng phần dư. Nhưng modulo 7:

```text
1 mod 7 = 1
16 mod 7 = 2
```

Vì thế, biết một số modulo 15 không xác định được nó modulo 7. Nếu không có cận đảm bảo duy nhất, CRT có thể khôi phục đại diện 1 trong khi hệ số thật là 16.

Thuật toán **Garner** tính các chữ số cơ số hỗn hợp và có thể đánh giá biểu diễn đó trực tiếp modulo `M`, tránh dựng số nguyên rất lớn. Tuy nhiên, Garner không tạo thêm thông tin: thông thường vẫn phải có cận để đại diện CRT đúng với hệ số thật. Trường hợp đặc biệt `P` chia hết cho `M` không cần điều kiện duy nhất để suy ra phần dư modulo `M`.

Với hệ số âm, phải khôi phục dấu trước rồi chuẩn hóa:

```cpp
long long r = (long long)(x % M); // x là hệ số có dấu đã khôi phục
if (r < 0) r += M;               // giả sử 1 <= M <= LLONG_MAX
```

Khi tích mô đun cần thiết quá lớn cho kiểu sẵn có, có thể dùng số nguyên lớn, Garner với cách xử lý dấu phù hợp, hoặc tách hệ số thành các chữ số theo một cơ số nhỏ và tích chập từng cặp chữ số. Cận phải được chứng minh lại cho từng cách.

## 8. Cài đặt C++17: ba NTT và CRT có dấu

Đoạn chương trình sau tự chứa và dùng cho miền rõ ràng:

- `|a[i]|, |b[j]| <= 10^9`.
- Hai dãy không rỗng và `n + m - 1 <= 2^21` với dữ liệu nhập.
- Trả về hệ số nguyên có dấu bằng `__int128`.
- Dùng trình biên dịch GNU C++17 hoặc môi trường khác có hỗ trợ `__int128`; đây không phải kiểu chuẩn ISO C++17.

Với miền này, `H <= 2^20 * 10^18`, nên `2H` nhỏ hơn tích ba mô đun. Code vẫn kiểm tra cận để điều kiện đúng nằm ngay cạnh bước khôi phục.

```cpp
#include <bits/stdc++.h>
using namespace std;
using i128 = __int128_t;

const int P1 = 998244353;
const int P2 = 1004535809;
const int P3 = 469762049;
const int MAX_N = 1 << 21;
const long long VALUE_LIMIT = 1000000000LL;

long long mod_pow(long long a, long long e, int mod) {
    long long ans = 1;
    while (e > 0) {
        if (e & 1) ans = ans * a % mod;
        a = a * a % mod;
        e >>= 1;
    }
    return ans;
}

long long norm(long long x, int mod) {
    x %= mod;
    if (x < 0) x += mod;
    return x;
}

void ntt(vector<int>& a, bool invert, int mod) {
    int n = (int)a.size();
    for (int i = 1, j = 0; i < n; ++i) {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) swap(a[i], a[j]);
    }

    for (int len = 2; len <= n; len <<= 1) {
        long long wlen = mod_pow(3, (mod - 1) / len, mod);
        if (invert) wlen = mod_pow(wlen, mod - 2, mod);
        for (int i = 0; i < n; i += len) {
            long long w = 1;
            for (int j = 0; j < len / 2; ++j) {
                long long u = a[i + j];
                long long v = a[i + j + len / 2] * w % mod;
                long long sum = u + v;
                long long diff = u - v;
                if (sum >= mod) sum -= mod;
                if (diff < 0) diff += mod;
                a[i + j] = (int)sum;
                a[i + j + len / 2] = (int)diff;
                w = w * wlen % mod;
            }
        }
    }
    if (invert) {
        long long inv_n = mod_pow(n, mod - 2, mod);
        for (int& x : a) x = (int)(x * inv_n % mod);
    }
}

vector<int> convolution_mod(const vector<long long>& a,
                            const vector<long long>& b,
                            int mod) {
    int need = (int)(a.size() + b.size() - 1);
    int N = 1;
    while (N < need) N <<= 1;
    if ((mod - 1) % N != 0)
        throw invalid_argument("Unsupported NTT length");

    vector<int> fa(N), fb(N);
    for (int i = 0; i < (int)a.size(); ++i)
        fa[i] = (int)norm(a[i], mod);
    for (int i = 0; i < (int)b.size(); ++i)
        fb[i] = (int)norm(b[i], mod);

    ntt(fa, false, mod);
    ntt(fb, false, mod);
    for (int i = 0; i < N; ++i)
        fa[i] = (int)(1LL * fa[i] * fb[i] % mod);
    ntt(fa, true, mod);
    fa.resize(need); // bỏ phần đệm của tích chập tuyến tính
    return fa;
}

vector<i128> convolution_exact(const vector<long long>& a,
                              const vector<long long>& b) {
    if (a.empty() || b.empty()) return {};
    if (a.size() > MAX_N || b.size() > MAX_N ||
        a.size() + b.size() - 1 > MAX_N)
        throw invalid_argument("Input is too long");

    long long A = 0, B = 0;
    for (long long v : a) {
        if (v < -VALUE_LIMIT || v > VALUE_LIMIT)
            throw invalid_argument("Coefficient is out of range");
        A = max(A, v < 0 ? -v : v);
    }
    for (long long v : b) {
        if (v < -VALUE_LIMIT || v > VALUE_LIMIT)
            throw invalid_argument("Coefficient is out of range");
        B = max(B, v < 0 ? -v : v);
    }

    i128 p12 = (i128)P1 * P2;
    i128 P = p12 * P3;
    i128 H = (i128)min(a.size(), b.size()) * A * B;
    if (2 * H >= P)
        throw invalid_argument("Insufficient CRT range");

    auto r1 = convolution_mod(a, b, P1);
    auto r2 = convolution_mod(a, b, P2);
    auto r3 = convolution_mod(a, b, P3);

    long long inv12 = mod_pow(P1 % P2, P2 - 2, P2);
    long long inv123 = mod_pow((long long)(p12 % P3),
                               P3 - 2, P3);

    vector<i128> c(r1.size());
    for (size_t k = 0; k < c.size(); ++k) {
        long long t2 = norm((long long)r2[k] - r1[k], P2);
        t2 = t2 * inv12 % P2;
        i128 x12 = r1[k] + (i128)P1 * t2;

        long long t3 = norm((long long)r3[k]
                           - (long long)(x12 % P3), P3);
        t3 = t3 * inv123 % P3;
        i128 x = x12 + p12 * t3;

        if (x > P / 2) x -= P;
        c[k] = x;
    }
    return c;
}

string to_string128(i128 x) {
    if (x == 0) return "0";
    bool negative = x < 0;
    // Trong miền của bài này, -x luôn nằm trong __int128.
    if (negative) x = -x;
    string s;
    while (x > 0) {
        s.push_back(char('0' + (int)(x % 10)));
        x /= 10;
    }
    if (negative) s.push_back('-');
    reverse(s.begin(), s.end());
    return s;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) return 0;
    if (n <= 0 || m <= 0 || n > MAX_N || m > MAX_N ||
        1LL * n + m - 1 > MAX_N) {
        cerr << "Invalid input length\n";
        return 1;
    }

    vector<long long> a(n), b(m);
    for (long long& x : a) if (!(cin >> x)) return 1;
    for (long long& x : b) if (!(cin >> x)) return 1;

    try {
        auto c = convolution_exact(a, b);
        for (size_t i = 0; i < c.size(); ++i) {
            if (i) cout << ' ';
            cout << to_string128(c[i]);
        }
        cout << '\n';
    } catch (const exception& e) {
        cerr << e.what() << '\n';
        return 1;
    }
}
```

Trong `convolution_mod`, các phép nhân hai phần dư nhỏ hơn khoảng `1.01 * 10^18`, nằm trong `long long`. Các bước dựng `x12`, `P`, `x` được thực hiện bằng `__int128`. Hai nhóm phép toán này không nên bị đánh đồng.

**Ví dụ nhập:**

```text
3 2
2 -1 3
-2 4
```

**Kết quả:**

```text
-4 10 -10 12
```

Có thể tự đối chiếu:

```text
c[0] = 2 * (-2) = -4
c[1] = 2 * 4 + (-1) * (-2) = 10
c[2] = (-1) * 4 + 3 * (-2) = -10
c[3] = 3 * 4 = 12
```

## 9. Độ phức tạp và giới hạn thực tế

Với `s` mô đun và độ dài đệm `N`:

- Mỗi mô đun cần hai NTT thuận và một NTT nghịch.
- Tổng thời gian là `O(s * N log N)`, cộng `O(s * L)` để ghép CRT.
- Bộ nhớ của cách lưu tất cả phần dư là `O(s * L + N)`; với bộ ba cố định, thường viết gọn là `O(N)`.
- Vector đã `resize` nhỏ hơn có thể vẫn giữ dung lượng cấp phát cũ. Khi sát giới hạn bộ nhớ, tính theo dung lượng thật chứ không chỉ số phần tử đang dùng.
- Đầu ra `__int128` tốn 16 byte mỗi hệ số trên môi trường GNU thông dụng, chưa tính các mảng phần dư và đầu vào.

Nếu hai mô đun đã đủ cận và độ dài, dùng ba mô đun sẽ tăng chi phí không cần thiết. Nếu một trong hai dãy rất ngắn, tích chập trực tiếp `O(nm)` có thể nhanh hơn việc chạy nhiều NTT. Quyết định dựa trên giới hạn đề và hằng số cài đặt.

Nếu cần nhiều hơn ba mô đun, không được chỉ thêm số nguyên tố rồi giữ nguyên kiểu `__int128`: tích chung có thể vượt kiểu này. Khi đó phải thay chiến lược biểu diễn hoặc dùng số nguyên lớn.

## 10. Tự tạo ca kiểm thử trước khi nộp

Nên viết một lời giải vét cạn dùng `__int128` cho các dãy nhỏ và so từng hệ số với lời giải nhanh. Phép nhân trong vét cạn cũng phải ép kiểu trước khi nhân.

### Các nhóm ca có mục đích riêng

| Ca kiểm thử | Kết quả hoặc tính chất cần kiểm tra |
|---|---|
| `[0] * [7]` | `[0]`, nhánh độ dài NTT bằng 1 |
| `[5] * [-3]` | `[-15]`, khôi phục dấu |
| `[1,0,0] * [0,1]` | `[0,1,0,0]`, đúng độ dài và vị trí |
| `[10^9] * [10^9]` | `[10^18]`, vượt một mô đun |
| Hai dãy gồm 10 phần tử đều bằng `10^9` | Hệ số giữa bằng `10^19`, vượt 64 bit có dấu |
| `[1,-1,1,-1] * [1,1]` | `[1,0,0,0,-1]`, triệt tiêu và hệ số âm |
| `L` ngay dưới, bằng, trên một lũy thừa hai | Phát hiện thiếu phần đệm hoặc chọn sai `N` |
| Dãy nhỏ ngẫu nhiên với giá trị trong `[-5,5]` | So sánh trực tiếp toàn bộ hệ số với vét cạn |

Ca mười phần tử có hệ số dạng `1,2,...,10,9,...,1` nhân với `10^18`. Đây là một ca ngắn nhưng bắt được lỗi lưu kết quả bằng `long long`.

### Các bất biến bổ sung

- `convolution(a,b) = convolution(b,a)`.
- Hệ số đầu bằng `a[0] * b[0]`; hệ số cuối bằng tích hai phần tử cuối.
- Tổng các hệ số bằng `sum(a) * sum(b)`.
- Với từng mô đun đã dùng, `normalize(c[k] mod p)` phải bằng phần dư NTT tương ứng.
- Kết quả có dấu phải nằm trong cận `[-H,H]` đã chứng minh.

Bất biến kiểm tra phần dư chỉ phát hiện lỗi ghép hoặc cài đặt; nó **không chứng minh đủ miền CRT**. Một kết quả sai khác hệ số thật đúng bội của `P` vẫn khớp mọi phần dư.

## 11. Đọc phản hồi hệ thống chấm theo nhóm lỗi

**Wrong Answer chỉ ở dữ liệu lớn:**

- Cận tính bằng kiểu 64 bit đã tràn trước khi so với `P`.
- Chọn hai mô đun trong khi `H` lớn hơn tích của chúng.
- Ép hệ số CRT về `long long`.
- Đổi sang mô đun đích khi chưa xác định được hệ số nguyên thật.

**Wrong Answer chỉ khi có số âm:**

- Không chuẩn hóa đầu vào cho từng mô đun.
- Không chuẩn hóa hiệu `r2-r1` hoặc `r3-x12`.
- Dùng `P > H` thay vì `P > 2H`.
- Lấy đại diện không âm CRT làm kết quả có dấu.

**Sai từ một ngưỡng độ dài:**

- Một mô đun không hỗ trợ `N`.
- Chọn `N >= max(n,m)` thay vì `N >= n+m-1`.
- Chỉ đổi mô đun nhưng vẫn giữ căn nguyên thủy không phù hợp.

**Time Limit Exceeded hoặc Memory Limit Exceeded:**

- Dùng nhiều mô đun hơn cần thiết.
- Tính nghịch đảo CRT cho từng hệ số.
- Giữ bản sao của các mảng biến đổi hoặc không tính dung lượng vector còn giữ.
- Chọn NTT cho một phép nhân rất lệch kích thước mà vét cạn đã đủ nhanh.

Không nên sửa bằng cách đổi ngẫu nhiên bộ mô đun. Trước hết xác định lỗi thuộc miền giá trị, độ dài biến đổi, số âm, kiểu số, hay chi phí tài nguyên.

## 12. Tóm tắt quy trình áp dụng

1. Viết công thức hệ số và chứng minh cận từ ràng buộc đề.
2. Phân biệt đầu ra nguyên chính xác, có dấu, và modulo đích.
3. Chọn độ dài đệm của tích chập tuyến tính.
4. Chọn các số nguyên tố đôi một nguyên tố cùng nhau, đều hỗ trợ độ dài đó.
5. Kiểm tra tích mô đun vượt toàn bộ miền cần phân biệt.
6. Chạy các NTT độc lập, ghép CRT bằng kiểu đủ rộng.
7. Khôi phục dấu trước khi chuyển sang modulo đích nếu cần.
8. So với vét cạn trên ca nhỏ và thêm ca cố ý vượt một mô đun, vượt 64 bit.

Điểm cốt lõi: **nhiều mô đun chỉ khôi phục được một lớp đồng dư lớn hơn. Chính cận của bài toán mới biến lớp đồng dư đó thành một đáp án duy nhất.**

