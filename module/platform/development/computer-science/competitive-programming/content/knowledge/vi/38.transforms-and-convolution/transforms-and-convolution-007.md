# Làm quen với Walsh-Hadamard transform và phép biến đổi nghịch

## 1. Bài toán mà phép biến đổi này giải quyết

Trong lập trình thi đấu, nhiều bài yêu cầu gộp hai bảng tần suất theo phép XOR thay vì cộng chỉ số. Với hai mảng `a`, `b` có độ dài `N = 2^k`, ta muốn tính:

\[
c[t] = \sum_{x \oplus y=t} a[x]b[y]
     = \sum_{x=0}^{N-1} a[x]b[x\oplus t],\qquad 0\le t<N.
\]

Đây là **tích chập XOR**. Ký hiệu `⊕` là XOR theo bit. Mỗi chỉ số là một mặt nạ gồm `k` bit; XOR hai mặt nạ vẫn nằm trong `[0, N)`.

Duyệt mọi cặp `(x, y)` cần `O(N²)` thời gian. Walsh-Hadamard transform, thường được cài dưới tên **FWHT** (Fast Walsh-Hadamard Transform), cho phép tính cả mảng `c` trong `O(N log N)` thời gian và `O(N)` bộ nhớ.

Bài này dùng phiên bản Walsh-Hadamard **không chuẩn hóa, theo thứ tự chỉ số nhị phân tự nhiên**, dành cho XOR. Trong một số tài liệu, FWT là tên chung cho các biến đổi phục vụ XOR, AND và OR. Công thức butterfly và phép nghịch trong bài này không được dùng nguyên xi cho AND hoặc OR.

### Mục tiêu

Sau bài học, bạn có thể:

- Tự biến đổi một mảng nhỏ bằng các phép cộng và trừ.
- Giải thích vì sao biến đổi hai lần thu được mảng ban đầu nhân `N`.
- Viết phép biến đổi nghịch trên số hữu tỉ hoặc modulo số nguyên tố lẻ.
- Dùng FWHT để tính tích chập XOR và thiết kế ca kiểm thử bắt lỗi.

Kiến thức cần có: XOR theo bit, mảng, vòng lặp và số học modulo. Phần cài đặt dùng lũy thừa nhị phân để tìm nghịch đảo modulo.

## 2. Bắt đầu bằng một cặp phần tử

Với mảng có hai phần tử `[u, v]`, biến đổi là:

\[
[u,v]\longmapsto [u+v,\;u-v].
\]

Ví dụ:

```text
[3, 1] → [4, 2]
```

Áp dụng cùng thao tác lần nữa:

\[
[u+v,u-v]\longmapsto [2u,2v].
\]

Vì vậy, muốn khôi phục mảng gốc từ kết quả biến đổi độ dài `2`, ta thực hiện lại butterfly rồi chia cả hai phần tử cho `2`.

Dạng ma trận giúp thấy rõ cấu trúc:

\[
H_2=\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad H_2^2=2I.
\]

Đầu ra thứ nhất đo tổng; đầu ra thứ hai đo chênh lệch giữa hai phần tử. Đó là hai thông tin đủ để phục hồi `u` và `v`, miễn phép chia cho `2` hợp lệ trong miền số đang dùng.

> Cần lưu đồng thời giá trị cũ của `u` và `v`. Nếu gán `u = u + v` trước rồi dùng `u` mới để tính `v = u - v`, phép biến đổi sẽ sai.

## 3. Từ butterfly đến mảng có độ dài bất kỳ là lũy thừa của 2

Với `N = 2^k`, ta xử lý lần lượt từng bit của chỉ số. Ở tầng có khoảng cách `len`, ghép từng phần tử thuộc nửa trái của một khối dài `2*len` với phần tử tương ứng ở nửa phải:

```text
len = 1: ghép các chỉ số khác nhau ở bit 0
len = 2: ghép các chỉ số khác nhau ở bit 1
len = 4: ghép các chỉ số khác nhau ở bit 2
...
```

Trong mỗi cặp, vẫn chỉ dùng:

```text
(u, v) → (u + v, u - v)
```

### Ví dụ đầy đủ với N = 4

Bắt đầu từ:

```text
a = [1, 2, 0, 1]
```

**Tầng `len = 1`:** ghép `(0, 1)` và `(2, 3)`.

```text
(1, 2) → (3, -1)
(0, 1) → (1, -1)

Mảng: [3, -1, 1, -1]
```

**Tầng `len = 2`:** ghép `(0, 2)` và `(1, 3)`.

```text
(3, 1)   → (4, 2)
(-1, -1) → (-2, 0)

W(a) = [4, -2, 2, 0]
```

Với quy ước này, ma trận độ dài `4` là:

\[
H_4=\begin{pmatrix}
1&1&1&1\\
1&-1&1&-1\\
1&1&-1&-1\\
1&-1&-1&1
\end{pmatrix}.
\]

Không có bước đảo bit chỉ số như một số cài đặt FFT/NTT. Tuy nhiên, bạn phải dùng nhất quán cùng một thứ tự đầu ra cho hai mảng đầu vào và phép nghịch.

### Số phép toán

Có `log₂N` tầng. Mỗi tầng xử lý `N/2` cặp, mỗi cặp cần một phép cộng và một phép trừ. Do đó:

- Một phép biến đổi: `O(N log N)` thời gian.
- Biến đổi tại chỗ: `O(1)` bộ nhớ phụ ngoài mảng đang chứa dữ liệu.
- Với `N = 1`, không có tầng butterfly nào; biến đổi giữ nguyên phần tử duy nhất.

## 4. Công thức tổng quát và lý do phép nghịch hoạt động

Cho `s`, `x` là hai mặt nạ `k` bit. Đặt:

\[
\chi_s(x)=(-1)^{\operatorname{popcount}(s\mathbin{\&}x)}.
\]

Ở đây `popcount` đếm số bit `1`, còn `&` là AND theo bit. Chỉ tính chẵn lẻ của số bit này ảnh hưởng đến dấu. Biến đổi là:

\[
W(a)[s]=\sum_{x=0}^{N-1}\chi_s(x)a[x].
\]

Mỗi bit của `s` quyết định cộng hay trừ theo bit tương ứng của `x`; chuỗi butterfly ở phần trước tính chính xác các tổng này.

### Tính trực giao của các dấu

Với một mặt nạ `z`:

\[
\sum_{s=0}^{N-1}\chi_s(z)=
\begin{cases}
N,&z=0,\\
0,&z\ne 0.
\end{cases}
\]

- Nếu `z = 0`, mọi số hạng đều bằng `1`.
- Nếu `z ≠ 0`, chọn một bit đang bật của `z`. Ghép mỗi `s` với mặt nạ thu được bằng cách đảo bit đó. Hai số hạng trong cặp trái dấu nên triệt tiêu.

Do đó, khi biến đổi hai lần:

\[
\begin{aligned}
W(W(a))[t]
&=\sum_x a[x]\sum_s\chi_s(t)\chi_s(x)\\
&=\sum_x a[x]\sum_s\chi_s(t\oplus x)\\
&=N\,a[t].
\end{aligned}
\]

Suy ra công thức quan trọng nhất:

\[
\boxed{W^{-1}(A)=\frac{1}{N}W(A)}.
\]

Phép nghịch có thể dùng **chính các tầng butterfly của phép thuận**, sau đó chia tất cả phần tử cho `N`. Không cần đảo thứ tự tầng trong cách cài đặt này.

### Kiểm tra phép nghịch bằng ví dụ

Lấy `A = [4, -2, 2, 0]` từ phần trước:

```text
Ban đầu:      [4, -2, 2, 0]
Sau len = 1:  [2,  6, 2, 2]
Sau len = 2:  [4,  8, 0, 4]
Chia cho 4:   [1,  2, 0, 1]
```

Mảng gốc được khôi phục đúng.

## 5. “Chia cho N” trong miền số nào?

### 5.1. Số thực hoặc số hữu tỉ

Có thể chia thông thường cho `N`. Nếu dùng số thực, cần tính đến sai số; không nên dùng so sánh bằng tuyệt đối để xác minh kết quả.

Một số tài liệu chuẩn hóa phép biến đổi bằng `1/√N`. Với quy ước đó, biến đổi là nghịch đảo của chính nó. **Không trộn quy ước ấy với phiên bản không chuẩn hóa trong bài này**, nếu không bạn sẽ nhân hoặc chia thừa một hệ số.

### 5.2. Số nguyên chính xác

Nếu `A` thực sự được tạo từ một mảng nguyên bằng `W`, thì `W(A)` chia hết cho `N` theo từng phần tử. Tuy nhiên, nghịch đảo của một vector nguyên tùy ý chưa chắc là vector nguyên. Ví dụ:

```text
A = [1, 0]
W(A) = [1, 1]
W⁻¹(A) = [1/2, 1/2]
```

Vì vậy, chia nguyên sẽ làm mất thông tin nếu điều kiện chia hết không được bảo đảm. Đặc biệt, không chia từng butterfly của phép thuận để “giữ số nhỏ”.

Các tổng, hiệu và tích trung gian cũng có thể vượt kiểu số, dù đáp án cuối nhỏ. Khi đề không yêu cầu modulo, phải phân tích riêng cận trị số và chọn kiểu dữ liệu phù hợp; `long long` không phải bảo đảm tự động.

### 5.3. Số học modulo

Trong modulo `M`, chia cho `N` nghĩa là nhân với nghịch đảo `N⁻¹`:

\[
a[i]\leftarrow a[i]\cdot N^{-1}\pmod M.
\]

Điều kiện là `gcd(N, M) = 1`. Với `N > 1` là lũy thừa của `2`, điều kiện này tương đương `M` lẻ. Riêng `N = 1`, biến đổi là đồng nhất nên không cần điều kiện đó.

Trong bài, chọn số nguyên tố:

```text
MOD = 998244353
```

Theo định lý Fermat nhỏ:

\[
N^{-1}\equiv N^{MOD-2}\pmod{MOD}.
\]

Lưu ý:

- Với modulo hợp số lẻ, phép nghịch vẫn tồn tại, nhưng không được mặc định dùng số mũ `M-2`; có thể tìm nghịch đảo bằng Euclid mở rộng.
- Với modulo chẵn và `N > 1`, butterfly này không khả nghịch nói chung. Chẳng hạn modulo `2`, dấu cộng và dấu trừ trùng nhau nên mất thông tin.
- Khác với NTT, FWHT này không cần căn nguyên thủy và không yêu cầu `MOD-1` chia hết cho `N`. Điều kiện độ dài lũy thừa của `2` xuất phát từ cấu trúc mặt nạ và butterfly.
- Số âm phải được chuẩn hóa về `[0, MOD)` trước khi dùng hàm cài đặt bên dưới.

## 6. Vì sao biến đổi giúp tính tích chập XOR?

Các dấu có tính chất:

\[
\chi_s(x\oplus y)=\chi_s(x)\chi_s(y).
\]

Đây là hệ quả của việc tính chẵn lẻ theo từng bit: hai bit cùng bật đóng góp dấu âm hai lần, nên kết quả là dấu dương.

Với `c[t] = Σ_{x⊕y=t} a[x]b[y]`, ta có:

\[
\begin{aligned}
W(c)[s]
&=\sum_{x,y} a[x]b[y]\chi_s(x\oplus y)\\
&=\left(\sum_x a[x]\chi_s(x)\right)
  \left(\sum_y b[y]\chi_s(y)\right)\\
&=W(a)[s]W(b)[s].
\end{aligned}
\]

Vậy tích chập được đổi thành **nhân theo từng vị trí** trong miền biến đổi:

```text
a ──FWHT──► A
                C[s] = A[s] * B[s] ──FWHT nghịch──► c
b ──FWHT──► B
```

Quy trình:

1. Chọn cùng độ dài `N = 2^k` cho cả hai mảng.
2. Tính `A = W(a)` và `B = W(b)`.
3. Tính `C[s] = A[s] * B[s]` với mọi `s`.
4. Tính `c = W(C) / N`.

### Ví dụ tự đối chiếu

Cho:

```text
a = [1, 2, 0, 1]
b = [0, 1, 3, 0]
```

Ta có:

```text
W(a)             = [ 4, -2,  2,  0]
W(b)             = [ 4,  2, -2, -4]
Nhân từng vị trí = [16, -4, -4,  0]
Biến đổi lần nữa = [ 8, 16, 16, 24]
Chia cho N = 4   = [ 2,  4,  4,  6]
```

Kiểm tra riêng `t = 1` bằng định nghĩa:

\[
c[1]=a[0]b[1]+a[1]b[0]+a[2]b[3]+a[3]b[2]
=1+0+0+3=4.
\]

Kiểm tra tổng:

\[
\sum_t c[t]=\left(\sum_x a[x]\right)\left(\sum_y b[y]\right).
\]

Ở đây `2 + 4 + 4 + 6 = 4 · 4 = 16`. Đẳng thức tổng hữu ích để bắt một số lỗi, nhưng không đủ để chứng minh mọi hệ số đúng.

## 7. Chọn độ dài từ ràng buộc đề bài

Nếu giá trị là mặt nạ `k` bit, bảng tần suất phải có đủ `2^k` phần tử. Nếu đề chỉ cho giá trị lớn nhất là `V ≥ 0`, có thể chọn lũy thừa của `2` nhỏ nhất **lớn hơn `V`**, rồi thêm các số `0` vào những vị trí chưa dùng.

Ví dụ các giá trị nằm trong `[0, 5]`:

```text
Cần N = 8, các chỉ số từ 0 đến 7.
Không thể dùng N = 6 vì không phải lũy thừa của 2.
```

Khác với tích chập theo phép cộng chỉ số, XOR không cần độ dài ít nhất `len(a) + len(b) - 1`. Điều cần bảo đảm là cả hai bảng dùng chung một miền mặt nạ đầy đủ.

Không nén tọa độ các giá trị thành thứ hạng tùy ý rồi áp dụng FWHT: phép nén đó nói chung không bảo toàn XOR. Chẳng hạn, `2 XOR 4 = 6` không được suy ra bằng XOR thứ hạng của `2` và `4`.

### Khi không nên dùng

Nếu miền giá trị có `k = 30`, mảng `2^30` phần tử đã rất lớn dù chỉ có ít phần tử khác `0`. Độ phức tạp FWHT phụ thuộc **miền mặt nạ**, không phụ thuộc trực tiếp số phần tử trong dãy ban đầu. Hãy tính bộ nhớ trước; nếu số giá trị xuất hiện thực sự rất ít, duyệt các cặp xuất hiện có thể phù hợp hơn.

Với hai vector `int` dài `2^20`, riêng vùng phần tử chiếm khoảng `8 MiB` trên môi trường có `int` 4 byte. Còn phải tính thêm dữ liệu khác và chi phí chương trình khi so với giới hạn bộ nhớ.

## 8. Cài đặt C++17 hoàn chỉnh

### Đề minh họa

Nhập số nguyên `k` và hai mảng `a`, `b`, mỗi mảng dài `N = 2^k`. Tính tích chập XOR của chúng theo modulo `998244353`.

Ràng buộc cho chương trình này:

- `0 ≤ k ≤ 20`.
- `-10^9 ≤ a[i], b[i] ≤ 10^9`.
- Xuất `N` hệ số `c[0], ..., c[N-1]`, mỗi hệ số thuộc `[0, MOD)`.

Định dạng nhập:

```text
k
a[0] a[1] ... a[N-1]
b[0] b[1] ... b[N-1]
```

Định dạng xuất: một dòng chứa các hệ số của tích chập XOR.

```cpp
#include <bits/stdc++.h>
using namespace std;

constexpr int MOD = 998244353;

int mod_pow(int a, int e) {
    int result = 1;
    while (e > 0) {
        if (e & 1) result = 1LL * result * a % MOD;
        a = 1LL * a * a % MOD;
        e >>= 1;
    }
    return result;
}

// Tien dieu kien: n la luy thua cua 2, a[i] thuoc [0, MOD).
// inverse=false: W(a); inverse=true: W(a) / n theo modulo MOD.
void fwht(vector<int>& a, bool inverse) {
    int n = static_cast<int>(a.size());
    assert(n > 0 && (n & (n - 1)) == 0);

    for (int len = 1; len < n; len <<= 1) {
        for (int base = 0; base < n; base += 2 * len) {
            for (int j = 0; j < len; ++j) {
                int x = a[base + j];
                int y = a[base + j + len];

                int sum = x + y;
                if (sum >= MOD) sum -= MOD;

                int diff = x - y;
                if (diff < 0) diff += MOD;

                a[base + j] = sum;
                a[base + j + len] = diff;
            }
        }
    }

    if (inverse) {
        int inv_n = mod_pow(n, MOD - 2);
        for (int& x : a) x = 1LL * x * inv_n % MOD;
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int k;
    cin >> k;
    int n = 1 << k;
    vector<int> a(n), b(n);

    auto read_array = [&](vector<int>& v) {
        for (int& x : v) {
            long long value;
            cin >> value;
            value %= MOD;
            if (value < 0) value += MOD;
            x = static_cast<int>(value);
        }
    };
    read_array(a);
    read_array(b);

    fwht(a, false);
    fwht(b, false);

    for (int i = 0; i < n; ++i) {
        a[i] = 1LL * a[i] * b[i] % MOD;
    }

    fwht(a, true);

    for (int i = 0; i < n; ++i) {
        cout << a[i] << (i + 1 == n ? '\n' : ' ');
    }
    return 0;
}
```

Trong code, `a` được dùng lại để chứa kết quả nên không cần cấp phát vector thứ ba. Các mảng gốc không được giữ lại.

`1LL` buộc phép nhân sang `long long` trước khi lấy modulo. Với `MOD` cố định này, tích của hai số trong `[0, MOD)` nằm trong `long long`; tổng hai số cũng nằm trong `int` 32 bit. Nếu đổi modulo, phải kiểm tra lại cả hai kết luận, không chỉ thay hằng số.

Chương trình thực hiện ba phép biến đổi, `N` phép nhân và một lần tính nghịch đảo bằng lũy thừa. Tổng thời gian là `O(N log N + log MOD)`, bộ nhớ là `O(N)`; với modulo cố định thường viết gọn thời gian là `O(N log N)`.

### Ca mẫu

Đầu vào:

```text
2
1 2 0 1
0 1 3 0
```

Đầu ra:

```text
2 4 4 6
```

## 9. Tự tạo ca kiểm thử trước khi nộp

### 9.1. Kiểm tra phép thuận và phép nghịch riêng biệt

Với vài mảng nhỏ, lưu một bản sao rồi thực hiện:

```text
fwht(a, false)
fwht(a, true)
```

Mảng phải trở về đúng bản sao đã chuẩn hóa modulo. Hãy thử cả `N = 1`, mảng toàn `0`, mảng có số âm trước chuẩn hóa và mảng chỉ có một phần tử khác `0`.

Một kiểm tra khác là biến đổi thuận hai lần: kết quả phải bằng `N * a[i] mod MOD` ở mọi vị trí. Phép này dễ phát hiện việc chuẩn hóa nhầm ở phép thuận.

### 9.2. Các ca tích chập có đáp án dễ suy ra

| Ca | Dữ liệu | Kết quả cần có |
|---|---|---|
| Miền một phần tử | `a=[7]`, `b=[9]` | `[63]` |
| Phần tử đơn vị | `a=[1,0,0,0]`, `b` tùy ý | Đúng bằng `b` |
| Hai xung | `a[1]=2`, `b[3]=5`, còn lại bằng `0`, `N=4` | Chỉ `c[2]=10`, vì `1 XOR 3 = 2` |
| Toàn số một | `a=b=[1,1,1,1]` | `[4,4,4,4]` |
| Số âm | `a=[1,-1]`, `b=[1,1]` | `[0,0]` sau lấy modulo |

### 9.3. Đối chiếu với lời giải chậm

Đoạn tham chiếu sau nhận hai vector cùng độ dài và đã chuẩn hóa modulo:

```cpp
vector<int> slow_xor_convolution(const vector<int>& a,
                                 const vector<int>& b) {
    int n = static_cast<int>(a.size());
    vector<int> c(n, 0);
    for (int x = 0; x < n; ++x) {
        for (int y = 0; y < n; ++y) {
            int t = x ^ y;
            c[t] = (c[t] + 1LL * a[x] * b[y]) % MOD;
        }
    }
    return c;
}
```

Sinh nhiều mảng nhỏ với `N` thuộc `{1, 2, 4, 8, 16}` và so sánh **tất cả** hệ số. Lời giải chậm chỉ dùng trong kiểm thử, không chạy trên miền lớn của đề thật.

## 10. Các lỗi thường dẫn đến WA, TLE hoặc MLE

| Lỗi | Biểu hiện hoặc nguyên nhân | Cách sửa |
|---|---|---|
| Quên nhân `inv_n` | Đáp án bị nhân thừa `N` | Chuẩn hóa đúng một lần sau phép nghịch |
| Dùng `/ n` trên phần dư modulo | Chia nguyên không phải chia modulo | Nhân nghịch đảo modulo |
| Ghi đè `x` trước khi tính hiệu | Butterfly không còn dùng hai giá trị gốc | Lưu `x`, `y` vào biến tạm |
| Có số âm chưa chuẩn hóa | Phép `%` trong C++ có thể trả phần dư âm | Chuẩn hóa đầu vào và hiệu |
| Nhầm `x ^ y` với `x + y` | Lời giải tham chiếu hoặc định nghĩa sai | Viết đúng điều kiện tích chập XOR |
| Dùng FWHT XOR cho AND/OR | Thu được một phép tích chập khác | Chọn đúng biến đổi theo phép gộp |
| Chọn `N` theo số phần tử dãy | Không đủ chỗ cho các giá trị mặt nạ | Chọn theo miền giá trị |
| Nhân hai `int` rồi mới ép kiểu | Tràn trước khi lấy modulo | Dùng `1LL * x * y` |
| Tăng `N` quá lớn | TLE/MLE dù dãy đầu vào ngắn | Ước lượng `N log N` và dung lượng mảng trước |

Nếu bảng đầu vào là tần suất của **cùng một dãy**, tích chập `freq *xor freq` đếm cặp chỉ số **có thứ tự**, gồm cả một chỉ số ghép với chính nó. FWHT không tự chuyển kết quả thành cặp `i < j`. Ví dụ với XOR bằng `0`, muốn đếm cặp `i < j` phải bỏ `n` cặp tự ghép rồi mới chia `2`; với XOR khác `0`, không có cặp tự ghép nhưng vẫn phải chia `2`. Nếu chỉ cần đáp án modulo lẻ, dùng nghịch đảo của `2` cho bước chia này.

## 11. Bài tập ngắn

Tự làm trước khi xem phần đối chiếu.

1. Tính biến đổi thuận của `[2, 1]`, rồi khôi phục mảng bằng công thức nghịch.
2. Tính `W([1, 0, 1, 0])` bằng hai tầng butterfly.
3. Cho `N = 8`, `a[5] = 3`, `b[6] = 4`, mọi phần tử khác bằng `0`. Tích chập XOR có phần tử khác `0` tại đâu, bằng bao nhiêu?
4. Tại sao modulo `2` không thể khôi phục `[u, v]` từ `[u+v, u-v]` nói chung?

### Đối chiếu

1. Biến đổi là `[3, 1]`. Biến đổi lần nữa được `[4, 2]`; chia `2` trả về `[2, 1]`.
2. Tầng đầu cho `[1, 1, 1, 1]`; tầng sau cho `[2, 2, 0, 0]`.
3. `5 XOR 6 = 3`, nên chỉ `c[3] = 12` khác `0`.
4. Modulo `2`, hai đầu ra bằng nhau. Cả `[0, 0]` và `[1, 1]` đều biến thành `[0, 0]`, nên phép biến đổi không một-một.

## 12. Ghi nhớ khi vào phòng thi

- FWHT XOR biến tổng theo `x XOR y` thành nhân từng hệ số.
- Butterfly là `(u+v, u-v)`; độ dài phải là lũy thừa của `2`.
- Với quy ước không chuẩn hóa: `W(W(a)) = N*a`.
- Phép nghịch là biến đổi lại rồi chia `N`; trong modulo, chia bằng nghịch đảo.
- Chọn miền mặt nạ trước, kiểm tra giới hạn bộ nhớ, rồi mới cài đặt.
- Dùng phép khôi phục và lời giải `O(N²)` trên ca nhỏ để phát hiện lỗi trước khi nộp.

