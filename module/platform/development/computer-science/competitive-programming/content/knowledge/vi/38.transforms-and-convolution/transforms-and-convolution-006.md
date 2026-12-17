# Phân biệt tích chập thường với tích chập theo XOR, AND và OR

## 1. Điều quyết định thuật toán là cách ghép chỉ số

Trong lập trình thi đấu, nhiều bài có dạng: với hai bảng tần suất \(A\) và \(B\), hãy đếm số cách chọn một phần tử từ mỗi bảng sao cho kết quả ghép bằng \(k\). Các bài trông giống nhau, nhưng phép ghép chỉ số có thể hoàn toàn khác:

\[
\begin{aligned}
C_{\text{sum}}[k] &= \sum_{i+j=k} A[i]B[j],\\
C_{\text{xor}}[k] &= \sum_{i\oplus j=k} A[i]B[j],\\
C_{\text{and}}[k] &= \sum_{i\mathbin{\&}j=k} A[i]B[j],\\
C_{\text{or}}[k] &= \sum_{i\mathbin{|}j=k} A[i]B[j].
\end{aligned}
\]

Ở đây, \(A[i]\) có thể là số phần tử mang giá trị \(i\), hoặc một trọng số. Mỗi cặp chỉ số có thứ tự \((i,j)\) đóng góp trọng số \(A[i]B[j]\) vào đúng một ô kết quả.

**XOR, AND và OR trong tên tích chập chỉ là phép toán trên chỉ số.** Việc cộng các đóng góp và nhân trọng số vẫn là cộng, nhân số học, có thể lấy modulo. Không được thay dấu cộng các đóng góp bằng XOR chỉ vì đang tính tích chập XOR.

Sau bài này, bạn cần làm được ba việc:

- Viết đúng công thức tổng từ lời văn bài toán.
- Chọn FFT/NTT, biến đổi Walsh–Hadamard hoặc biến đổi zeta/Möbius đúng loại.
- Kiểm tra kích thước, điều kiện nghịch đảo và cách đếm cặp trước khi nộp.

## 2. Bảng nhận diện nhanh

Giả sử tích chập thường nhận hai mảng dài \(n_A,n_B\). Với tích chập bit, các giá trị chỉ số là mặt nạ \(m\) bit, thuộc \([0,N)\), \(N=2^m\).

| Loại | Điều kiện nhận đóng góp vào \(C[k]\) | Không gian chỉ số | Biến đổi phù hợp | Thời gian nhanh |
|---|---|---|---|---|
| Thường, còn gọi là tuyến tính | \(i+j=k\) | Số nguyên không âm | FFT hoặc NTT | \(O(L\log L)\) |
| XOR | \(i\oplus j=k\) | Mặt nạ \(m\) bit | Walsh–Hadamard cho XOR | \(O(m2^m)\) |
| AND | \(i\mathbin{\&}j=k\) | Mặt nạ \(m\) bit | Zeta trên các siêu tập, rồi Möbius | \(O(m2^m)\) |
| OR | \(i\mathbin{|}j=k\) | Mặt nạ \(m\) bit | Zeta trên các tập con, rồi Möbius | \(O(m2^m)\) |

Trong hàng đầu, \(L\) là độ dài biến đổi hợp lệ và ít nhất \(n_A+n_B-1\); với cài đặt radix-2, thường lấy lũy thừa hai nhỏ nhất đạt ngưỡng này. Các hàng còn lại có \(m2^m=N\log_2N\).

Các tài liệu có thể gọi cả ba biến đổi bit là FWT/FWHT. Đừng chọn theo tên viết tắt: hãy kiểm tra công thức butterfly và phép toán trên chỉ số.

## 3. Tích chập thường: cộng chỉ số có nhớ

Cho hai đa thức:

\[
P(x)=\sum_i A[i]x^i,\qquad Q(x)=\sum_j B[j]x^j.
\]

Hệ số của \(x^k\) trong \(P(x)Q(x)\) chính là \(C_{\text{sum}}[k]\), vì \(x^ix^j=x^{i+j}\). Đây là lý do phép nhân đa thức, FFT và NTT liên quan đến tích chập thường.

Một tình huống quen thuộc: \(A[x]\) là số người nhóm thứ nhất đạt điểm \(x\), \(B[y]\) tương tự cho nhóm thứ hai. Số cặp có tổng điểm \(s\) là:

\[
C[s]=\sum_{x+y=s} A[x]B[y].
\]

### 3.1. Độ dài kết quả và đệm số 0

Nếu đầu vào dài \(n_A,n_B\), chỉ số lớn nhất có thể xuất hiện là:

\[
(n_A-1)+(n_B-1)=n_A+n_B-2.
\]

Vì vậy kết quả có \(n_A+n_B-1\) ô. Nếu dùng biến đổi độ dài quá ngắn, kết quả sẽ bị cuộn chỉ số theo modulo độ dài biến đổi, trở thành tích chập vòng thay vì tích chập tuyến tính.

Ví dụ, với hai mảng dài 4, kết quả tuyến tính cần 7 ô. Một NTT radix-2 phải dùng độ dài ít nhất 8, không phải 4.

### 3.2. Không thay cộng bằng XOR

Xét \(i=j=1\):

\[
1+1=2,\qquad 1\oplus1=0.
\]

Phép cộng nhị phân có nhớ, còn XOR không có nhớ. Do đó dùng FFT/NTT nhân hai đa thức thông thường không trực tiếp cho ra tích chập XOR.

Nếu chọn NTT, phải kiểm tra modulus và căn đơn vị hỗ trợ độ dài biến đổi. Nếu chọn FFT số thực, phải quan tâm sai số làm tròn và cỡ hệ số. Những điều kiện này khác với điều kiện của các biến đổi bit ở các phần dưới.

## 4. Tích chập XOR: ghép theo tính chẵn lẻ từng bit

Xem mặt nạ như một tập hợp. XOR giữ các bit xuất hiện trong đúng một trong hai mặt nạ, tức hiệu đối xứng của hai tập hợp.

Ví dụ:

\[
101_2\oplus110_2=011_2.
\]

Một bài yêu cầu đếm cặp có XOR bằng \(k\) phải dùng công thức:

\[
C[k]=\sum_{i\oplus j=k} A[i]B[j].
\]

Nếu \(i,j<N=2^m\), thì \(i\oplus j<N\). Không có bit mới vượt ngoài \(m\) bit, nên kết quả chỉ cần \(N\) ô.

### 4.1. Butterfly XOR

Với hai giá trị \(u,v\), biến đổi một bit là:

\[
(u,v)\longmapsto(u+v,\ u-v).
\]

Ma trận tương ứng là:

\[
H=
\begin{pmatrix}
1&1\\
1&-1
\end{pmatrix},
\qquad H^2=2I.
\]

Áp dụng trên từng chiều bit cho mảng dài \(N\) tạo ra biến đổi Walsh–Hadamard \(H_N\), thỏa mãn:

\[
H_N(H_N(A))=NA.
\]

Do đó biến đổi ngược là thực hiện cùng butterfly rồi chia toàn bộ mảng cho \(N\).

### 4.2. Vì sao có thể nhân từng điểm?

Với mặt nạ \(s\), đặt:

\[
\chi_s(x)=(-1)^{\operatorname{popcount}(s\mathbin{\&}x)}.
\]

Các dấu này có tính chất:

\[
\chi_s(i\oplus j)=\chi_s(i)\chi_s(j).
\]

Biến đổi XOR có thể viết thành:

\[
\widehat A[s]=\sum_x A[x]\chi_s(x).
\]

Từ tính chất trên:

\[
\begin{aligned}
\widehat C[s]
&=\sum_k C[k]\chi_s(k)\\
&=\sum_{i,j}A[i]B[j]\chi_s(i\oplus j)\\
&=\widehat A[s]\widehat B[s].
\end{aligned}
\]

Vậy quy trình là: biến đổi hai mảng, nhân từng điểm, biến đổi ngược.

### 4.3. Điều kiện chia cho \(N\)

Nếu làm modulo \(p\), phép chia cho \(N\) nghĩa là nhân với nghịch đảo của \(N\) modulo \(p\).

- Với một modulus nguyên tố lẻ, \(N=2^m\) luôn có nghịch đảo.
- Tổng quát hơn, cần \(\gcd(N,p)=1\) nếu modulus là \(p\), không nhất thiết nguyên tố.
- Với modulus chẵn và \(N>1\), không thể áp dụng trực tiếp công thức nghịch đảo này.
- Đặc biệt, modulo 2 thì \(u-v=u+v\), butterfly XOR không còn khả nghịch.

Không được chữa bằng phép chia nguyên thông thường trên các phần dư. Muốn làm việc với modulus không phù hợp phải dùng một phương pháp khác đã được chứng minh đúng, không chỉ đổi hằng số trong code.

## 5. Tích chập OR: hợp tập hợp và tổng trên tập con

Phép OR trên bitmask tương ứng với hợp hai tập hợp:

\[
101_2\mathbin{|}110_2=111_2.
\]

Định nghĩa:

\[
C[k]=\sum_{i\mathbin{|}j=k} A[i]B[j].
\]

Ký hiệu \(t\subseteq s\) nghĩa là mọi bit 1 của \(t\) cũng là bit 1 của \(s\), tương đương \((t\mathbin{\&}s)=t\). Đây là quan hệ tập con, không phải quan hệ so sánh số học \(t\le s\).

### 5.1. Biến đổi zeta trên tập con

Đặt:

\[
Z_{\subseteq}(A)[s]=\sum_{t\subseteq s} A[t].
\]

Xét biến đổi của kết quả:

\[
\begin{aligned}
Z_{\subseteq}(C)[s]
&=\sum_{k\subseteq s}\sum_{i\mathbin{|}j=k}A[i]B[j]\\
&=\sum_{\substack{i\subseteq s\\j\subseteq s}}A[i]B[j]\\
&=Z_{\subseteq}(A)[s]Z_{\subseteq}(B)[s].
\end{aligned}
\]

Bước quan trọng là:

\[
i\mathbin{|}j\subseteq s
\quad\Longleftrightarrow\quad
i\subseteq s\ \text{và}\ j\subseteq s.
\]

### 5.2. Butterfly OR và phép đảo

Trong một cặp chỉ số chỉ khác một bit, gọi ô không có bit đó là \(u\), ô có bit đó là \(v\). Biến đổi thuận:

\[
(u,v)\longmapsto(u,\ v+u).
\]

Đảo lại bằng:

\[
(u,v)\longmapsto(u,\ v-u).
\]

Lặp theo mọi bit tạo zeta; thay cộng bằng trừ tạo phép đảo Möbius. **Không chia cho \(N\)** ở cuối.

Do chỉ cần cộng, trừ và nhân, tích chập OR có thể thực hiện modulo một số nguyên bất kỳ lớn hơn 1, kể cả modulus chẵn hoặc hợp số. Cần xử lý số âm sau phép trừ và tránh tràn số.

## 6. Tích chập AND: giao tập hợp và tổng trên siêu tập

Phép AND tương ứng với giao hai tập hợp:

\[
101_2\mathbin{\&}110_2=100_2.
\]

Định nghĩa:

\[
C[k]=\sum_{i\mathbin{\&}j=k} A[i]B[j].
\]

Lần này dùng tổng trên các siêu tập:

\[
Z_{\supseteq}(A)[s]=\sum_{t\supseteq s}A[t].
\]

Vì:

\[
i\mathbin{\&}j\supseteq s
\quad\Longleftrightarrow\quad
i\supseteq s\ \text{và}\ j\supseteq s,
\]

ta có:

\[
Z_{\supseteq}(C)[s]
=
Z_{\supseteq}(A)[s]Z_{\supseteq}(B)[s].
\]

### 6.1. Butterfly AND và phép đảo

Vẫn gọi \(u\) là ô không có bit đang xét, \(v\) là ô có bit:

\[
\begin{array}{ll}
\text{Thuận:}&(u,v)\longmapsto(u+v,\ v),\\
\text{Ngược:}&(u,v)\longmapsto(u-v,\ v).
\end{array}
\]

AND truyền đóng góp từ mặt nạ có bit xuống mặt nạ không có bit. OR truyền theo chiều ngược lại.

Tương tự OR, phép đảo AND không cần chia và không đòi hỏi modulus nguyên tố.

### 6.2. Một quan hệ hữu ích để tự kiểm tra

Với \(\text{FULL}=N-1\), lấy bù trong đúng \(m\) bit:

\[
\overline x=\text{FULL}\oplus x.
\]

Định luật De Morgan cho biết:

\[
\overline{i\mathbin{\&}j}
=\overline i\mathbin{|}\overline j.
\]

Vì vậy, nếu đổi \(A'[x]=A[\overline x]\), \(B'[x]=B[\overline x]\), tính tích chập OR được \(D\), thì kết quả AND ban đầu là \(C[k]=D[\overline k]\).

Đây là cách đối chiếu hai cài đặt. Không dùng trực tiếp \(\sim x\) của C++ làm chỉ số: phép đó đảo cả những bit ngoài miền đang xét.

## 7. Một ví dụ phân biệt cả bốn loại

Cho hai bảng tần suất trên các giá trị từ 0 đến 3:

\[
A=[1,2,0,0],\qquad B=[0,1,1,0].
\]

Có một phần tử giá trị 0, hai phần tử giá trị 1 ở nhóm \(A\); nhóm \(B\) có một phần tử giá trị 1 và một phần tử giá trị 2. Các cặp giá trị có trọng số khác 0 là:

| \(i\) | \(j\) | Trọng số \(A[i]B[j]\) | \(i+j\) | \(i\oplus j\) | \(i\mathbin{\&}j\) | \(i\mathbin{|}j\) |
|---|---|---|---|---|---|---|
| 0 | 1 | 1 | 1 | 1 | 0 | 1 |
| 0 | 2 | 1 | 2 | 2 | 0 | 2 |
| 1 | 1 | 2 | 2 | 0 | 1 | 1 |
| 1 | 2 | 2 | 3 | 3 | 0 | 3 |

Cộng đóng góp theo từng cột:

\[
\begin{aligned}
C_{\text{sum}}&=[0,1,3,2,0,0,0],\\
C_{\text{xor}}&=[2,1,1,2],\\
C_{\text{and}}&=[4,2,0,0],\\
C_{\text{or}}&=[0,3,1,2].
\end{aligned}
\]

Kết quả tổng được giữ đủ 7 ô theo độ dài đầu vào; các ô cuối bằng 0. Ba kết quả bit dài 4. Tổng hệ số của mỗi kết quả đều bằng:

\[
(1+2)(1+1)=6.
\]

Riêng với OR, có thể kiểm tra bằng zeta:

\[
Z_{\subseteq}(A)=[1,3,1,3],\quad
Z_{\subseteq}(B)=[0,1,1,2].
\]

Nhân từng điểm được \([0,3,1,6]\). Đảo Möbius thu được \([0,3,1,2]\), đúng với bảng cặp.

## 8. Cài đặt C++17 cho ba tích chập bit

Đoạn code dưới đây dùng modulo nguyên tố lẻ \(998244353\), nên cả XOR, AND và OR đều dùng được. Đầu vào là các hệ số nguyên kiểu int; hàm chuẩn hóa chúng về \([0,\text{MOD})\).

Độ dài biến đổi là lũy thừa hai nhỏ nhất không nhỏ hơn độ dài mảng dài hơn. Chỉ thêm số 0, không thay đổi ý nghĩa các chỉ số mặt nạ.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

constexpr int MOD = 998244353;

enum class Kind { Xor, And, Or };

int addmod(int a, int b) {
    int s = a + b; // 2 * (MOD - 1) vẫn nằm trong int 32 bit
    if (s >= MOD) s -= MOD;
    return s;
}

int submod(int a, int b) {
    int s = a - b;
    if (s < 0) s += MOD;
    return s;
}

int modpow(int a, int e) {
    int r = 1;
    while (e > 0) {
        if (e & 1) r = int(1LL * r * a % MOD);
        a = int(1LL * a * a % MOD);
        e >>= 1;
    }
    return r;
}

// f.size() phải là lũy thừa hai dương.
// Mọi hệ số phải thuộc [0, MOD).
void transform(vector<int>& f, Kind kind, bool inverse) {
    const size_t n = f.size();
    assert(n > 0 && (n & (n - 1)) == 0);

    for (size_t half = 1; half < n; half <<= 1) {
        for (size_t base = 0; base < n; base += 2 * half) {
            for (size_t offset = 0; offset < half; ++offset) {
                size_t lo = base + offset;
                size_t hi = lo + half;
                int u = f[lo], v = f[hi];

                if (kind == Kind::Xor) {
                    f[lo] = addmod(u, v);
                    f[hi] = submod(u, v);
                } else if (kind == Kind::Or) {
                    f[hi] = inverse ? submod(v, u) : addmod(v, u);
                } else { // Kind::And
                    f[lo] = inverse ? submod(u, v) : addmod(u, v);
                }
            }
        }
    }

    if (kind == Kind::Xor && inverse) {
        // MOD nguyên tố lẻ; n là lũy thừa hai nên n != 0 (mod MOD).
        int inv_n = modpow(int(n % MOD), MOD - 2);
        for (int& x : f) x = int(1LL * x * inv_n % MOD);
    }
}

vector<int> bitwise_convolution(vector<int> a, vector<int> b, Kind kind) {
    if (a.empty() || b.empty()) return {};

    size_t need = max(a.size(), b.size());
    size_t n = 1;
    while (n < need) n <<= 1;

    a.resize(n, 0);
    b.resize(n, 0);

    for (int& x : a) {
        x %= MOD;
        if (x < 0) x += MOD;
    }
    for (int& x : b) {
        x %= MOD;
        if (x < 0) x += MOD;
    }

    transform(a, kind, false);
    transform(b, kind, false);
    for (size_t i = 0; i < n; ++i) {
        a[i] = int(1LL * a[i] * b[i] % MOD);
    }
    transform(a, kind, true);
    return a;
}

int main() {
    vector<int> a{1, 2, 0, 0};
    vector<int> b{0, 1, 1, 0};

    vector<int> cx = bitwise_convolution(a, b, Kind::Xor);
    vector<int> ca = bitwise_convolution(a, b, Kind::And);
    vector<int> co = bitwise_convolution(a, b, Kind::Or);

    assert((cx == vector<int>{2, 1, 1, 2}));
    assert((ca == vector<int>{4, 2, 0, 0}));
    assert((co == vector<int>{0, 3, 1, 2}));

    for (int x : cx) cout << x << ' ';
    cout << '\n'; // 2 1 1 2
}
~~~

### 8.1. Những chi tiết cần giữ đúng

- Trong butterfly, phải lưu cả \(u,v\) trước khi ghi đè. Dùng giá trị vừa cập nhật cho nhánh còn lại có thể làm sai biến đổi.
- XOR thuận và ngược dùng cùng butterfly, nhưng ngược phải nhân thêm \(N^{-1}\).
- OR chỉ cập nhật ô có bit; AND chỉ cập nhật ô không có bit.
- Zeta/Möbius được thực hiện theo từng chiều bit. Các toán tử trên những chiều khác nhau giao hoán, nên vòng lặp ngược có thể dùng cùng thứ tự chiều như vòng thuận trong code này.
- Nhân hệ số cần nâng lên long long trước. Với MOD đã chọn, tích của hai phần dư vừa kiểu long long.
- Không đổi MOD tùy tiện: hàm modpow với số mũ MOD - 2 dựa trên MOD nguyên tố; độ an toàn của addmod cũng dựa trên cỡ MOD.

Điểm đáng chú ý: \(998244353\) thường xuất hiện trong NTT, nhưng **ba biến đổi bit trong code không dùng căn đơn vị của modulus này**. Không áp giới hạn độ dài NTT của modulus vào FWT/zeta; giới hạn thực tế ở đây thường là thời gian và bộ nhớ.

### 8.2. Chi phí trong bài thi

Ba biến đổi, mỗi biến đổi có \(m\) tầng và \(N/2\) butterfly mỗi tầng, cùng một lượt nhân từng điểm:

\[
T=O(mN),\qquad M=O(N).
\]

Với \(m=20\), mỗi mảng int dài \(2^{20}\) chiếm khoảng 4 MiB. Riêng hai buffer biến đổi cần khoảng 8 MiB; các bản sao đầu vào hoặc kết quả được giữ ngoài hàm sẽ tăng mức dùng bộ nhớ thực tế.

Với \(m\) lớn, \(2^m\) tăng rất nhanh. Ít phần tử đầu vào không đồng nghĩa miền mặt nạ nhỏ. Nếu có rất ít giá trị khác nhau nhưng miền quá lớn, duyệt các cặp giá trị xuất hiện có thể tốt hơn biến đổi toàn miền.

## 9. Đừng nhầm với các phép toán có tên gần giống

### 9.1. OR convolution không phải subset convolution

Tích chập OR cho phép hai mặt nạ chồng lấp bit. Ví dụ, cặp \((1,1)\) đóng góp vào ô 1.

Trong một dạng subset convolution thường gặp:

\[
D[S]=\sum_{T\subseteq S} A[T]B[S\setminus T],
\]

hai tập được ghép phải rời nhau và có hợp bằng \(S\). Cặp \((1,1)\) không hợp lệ. Chỉ nhân các zeta rồi đảo như phần OR sẽ đếm thừa những cặp giao nhau; không giải được trực tiếp bài này.

### 9.2. Tính một tổng SOS không đồng nghĩa đã tính tích chập

Sau zeta tập con, \(F[S]=\sum_{T\subseteq S}A[T]\) chỉ là bảng tổng trên tập con. Để có tích chập OR từ hai mảng, còn phải:

1. Biến đổi cả hai mảng.
2. Nhân theo cùng chỉ số.
3. Đảo Möbius để trở về hệ số chính xác cho từng kết quả OR.

Dừng ở bước nhân sẽ cho tổng các đóng góp có OR là tập con của \(S\), không phải OR đúng bằng \(S\).

### 9.3. Đếm cặp có thứ tự khác cặp không thứ tự

Nếu lấy tích chập một bảng tần suất \(f\) với chính nó, phép nhân đếm các cặp phần tử có thứ tự, kể cả ghép một phần tử với chính nó.

Giả sử cần các cặp phần tử khác nhau và không có thứ tự:

- Với XOR, mọi cặp tự ghép có kết quả 0. Trừ tổng số phần tử khỏi \(C[0]\), rồi chia mọi ô cho 2.
- Với OR hoặc AND, phần tử giá trị \(x\) tự ghép ra \(x\). Trừ \(f[k]\) khỏi từng \(C[k]\), rồi chia cho 2.
- Với tích chập tổng, tự ghép giá trị \(x\) ra \(2x\). Ở ô \(k\) chẵn, trừ \(f[k/2]\), rồi chia cho 2.

Đây là trừ số cặp tự ghép theo danh tính phần tử, không phải xóa mọi cặp có cùng giá trị. Hai phần tử khác nhau nhưng bằng giá trị vẫn có thể tạo một cặp hợp lệ.

Các phép sửa trên áp dụng khi hai vai trò cùng lấy từ một tập phần tử và yêu cầu bài toán đúng như đã nêu. Nếu là hai nhóm độc lập \(A,B\), không tự động chia đôi hoặc trừ đường chéo.

## 10. Tự tạo ca kiểm thử trước khi nộp

### 10.1. Lời giải chậm làm đối chứng

Với miền nhỏ, duyệt tất cả cặp là một đặc tả trực tiếp:

~~~text
C[0 .. N-1] = 0
for i = 0 .. N-1:
    for j = 0 .. N-1:
        k = i XOR j       // hoặc i AND j, i OR j
        C[k] += A[i] * B[j]
        C[k] %= MOD
~~~

Độ phức tạp \(O(N^2)\) quá chậm cho miền lớn nhưng rất hữu ích ở \(m\le 5\). Sinh nhiều mảng nhỏ ngẫu nhiên, so toàn bộ kết quả nhanh với lời giải chậm cho từng loại. Đây là cách bắt lỗi chiều cập nhật AND/OR và quên chuẩn hóa XOR.

Với tích chập thường, lời giải chậm dùng \(k=i+j\) và mảng kết quả dài \(n_A+n_B-1\), không phải \(N\).

### 10.2. Các tính chất kiểm thử

1. **Đảo được:** biến đổi rồi biến đổi ngược một mảng phải khôi phục mảng modulo MOD.
2. **Tổng đóng góp được bảo toàn:**
   \[
   \sum_k C[k]=\left(\sum_i A[i]\right)\left(\sum_j B[j]\right)
   \]
   trong số học đang dùng. Mỗi cặp xuất hiện đúng một lần.
3. **Phần tử đơn vị:** đặt \(\delta_t[t]=1\), các ô còn lại bằng 0.
   - Tích chập thường, XOR và OR với \(\delta_0\) trả lại mảng.
   - AND với \(\delta_{\text{FULL}}\) trả lại mảng.
4. **Một ô khác 0:** nếu chỉ \(A[x]=a\), \(B[y]=b\), kết quả chỉ có một đóng góp \(ab\) tại chỉ số phép ghép tương ứng.
5. **Đối xứng hai đầu vào:** đổi chỗ \(A,B\) không đổi kết quả trong cả bốn loại.

Tổng hệ số đúng chưa đủ kết luận thuật toán đúng: dùng nhầm OR thay AND vẫn bảo toàn tổng. Luôn đối chiếu từng ô trên miền nhỏ.

### 10.3. Ca biên có chủ đích

- \(N=1\): chỉ có mặt nạ 0; mọi loại cho đúng một hệ số là tích hai hệ số.
- Hai mảng toàn số 0.
- Hai độ dài đầu vào khác nhau và không phải lũy thừa hai.
- Chỉ mặt nạ FULL có hệ số khác 0.
- Có hệ số MOD - 1 để kiểm tra phép trừ và nhân modulo.
- Hai phần tử có chung bit 1: phân biệt OR với trường hợp đòi tập rời nhau.
- \(i=j=1\): phân biệt tổng, XOR, AND và OR ngay trên một cặp.

Khi hệ thống chấm báo Wrong Answer, trước hết kiểm tra công thức phép ghép, kích thước miền, phép đảo và cách đếm cặp. Khi Time Limit Exceeded hoặc Memory Limit Exceeded, tính lại \(2^m\), số buffer và khả năng dùng miền thưa; đừng chỉ tối ưu cú pháp vòng lặp.

## 11. Bài tập tự đối chiếu

### Đề

**Bài 1.** Mỗi người có một mặt nạ kỹ năng. Cần đếm số cặp giữa hai nhóm mà các kỹ năng có ở ít nhất một người đúng bằng mặt nạ \(S\). Chọn loại tích chập và phép biến đổi. Nếu yêu cầu đổi thành “các kỹ năng cả hai đều có”, câu trả lời đổi thế nào?

**Bài 2.** Cho \(A=[0,1,0,0]\), \(B=[0,0,1,0]\). Tính kết quả cho cả bốn loại và chỉ ra ô nhận đóng góp.

**Bài 3.** Dùng modulus \(10^9+6\), có thể giữ nguyên cách nghịch đảo XOR trong code không? OR và AND có gặp cùng trở ngại toán học không?

**Bài 4.** Một tập có ba phần tử mang giá trị \(1,1,2\). Dùng tích chập XOR của bảng tần suất với chính nó. Hãy đổi kết quả sang số cặp phần tử khác nhau, không có thứ tự.

### Đáp án và giải thích

**Bài 1.** “Ít nhất một người” là hợp tập hợp, dùng OR, zeta tập con, nhân từng điểm rồi Möbius. “Cả hai đều có” là giao tập hợp, dùng AND và zeta siêu tập.

**Bài 2.** Chỉ có cặp \((1,2)\), trọng số 1:

\[
\begin{aligned}
C_{\text{sum}}&=[0,0,0,1,0,0,0],\\
C_{\text{xor}}&=[0,0,0,1],\\
C_{\text{and}}&=[1,0,0,0],\\
C_{\text{or}}&=[0,0,0,1].
\end{aligned}
\]

XOR và OR trùng nhau trên cặp này vì hai chỉ số không chung bit 1. Không được suy ra chúng tương đương cho mọi đầu vào.

**Bài 3.** Không. Với \(N>1\), \(N\) chẵn nên không có nghịch đảo modulo \(10^9+6\); hơn nữa số mũ MOD - 2 trong code không phải công thức nghịch đảo cho modulus hợp số này. OR và AND không cần phép chia, nên vẫn có thể dùng phép biến đổi tương ứng. Khi đổi modulus, vẫn phải điều chỉnh và kiểm tra code số học.

**Bài 4.** Bảng tần suất là \(f=[0,2,1,0]\). Tích chập XOR có thứ tự là \([5,0,0,4]\). Trừ ba cặp tự ghép ở ô 0, rồi chia 2, được \([1,0,0,2]\): một cặp giữa hai phần tử giá trị 1 và hai cặp giữa giá trị 1 với giá trị 2.

## 12. Checklist chọn thuật toán

Trước khi cài đặt, hãy viết một câu trả lời cho từng câu hỏi:

- Một cặp \((i,j)\) đóng góp vào \(i+j\), \(i\oplus j\), \(i\mathbin{\&}j\) hay \(i\mathbin{|}j\)?
- Đang cần kết quả chính xác bằng mặt nạ, hay tổng trên tập con/siêu tập?
- Kết quả cần \(n_A+n_B-1\) ô hay \(2^m\) ô?
- Với XOR, \(N\) có nghịch đảo trong số học đang dùng không?
- Với AND/OR, đã dùng đúng chiều zeta và đã đảo Möbius chưa?
- Đầu ra tính modulo hay đòi số nguyên chính xác? Nếu cần chính xác, một modulus đơn lẻ có thể làm mất thông tin.
- Bài đếm cặp có thứ tự, cặp khác nhau, hay cặp không thứ tự?
- Đã đối chiếu từng ô với lời giải \(O(N^2)\) trên miền nhỏ chưa?

**Quy tắc nhớ:** cộng chỉ số dùng tích chập thường; XOR dùng cộng–trừ Hadamard và chuẩn hóa; OR gom từ tập con; AND gom từ siêu tập. Hình thức “biến đổi, nhân từng điểm, biến đổi ngược” giống nhau không có nghĩa các phép biến đổi thay thế được cho nhau.
