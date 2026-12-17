# Nhân đa thức bằng FFT và phân tích sai số làm tròn

## 1. Mục tiêu và khi nào cần FFT

Trong lập trình thi đấu, nhân hai đa thức thường xuất hiện dưới dạng đếm số cặp có cùng tổng, ghép các phân bố số cách hoặc nhân các khối chữ số của số nguyên lớn. Điểm khó không chỉ là giảm thời gian chạy: nếu kết quả phải là số nguyên chính xác, ta còn phải kiểm soát sai số của số thực.

Sau bài này, bạn cần làm được bốn việc:

- Đưa phép nhân đa thức về tích chập tuyến tính của hai dãy hệ số.
- Chọn kích thước đệm và cài FFT lặp với độ phức tạp \(O(N\log N)\).
- Giải thích điều kiện để làm tròn hệ số về số nguyên là đúng.
- Nhận ra khi nào `double` không đủ tin cậy và cần tách hệ số hoặc chuyển sang phép tính chính xác.

Kiến thức nền: số phức, lũy thừa, mảng, phân tích độ phức tạp và biểu diễn số thực dấu phẩy động ở mức cơ bản. Bài dùng C++17.

## 2. Từ nhân đa thức đến tích chập

Cho hai đa thức, với hệ số được lưu từ bậc thấp lên bậc cao:

\[
A(x)=\sum_{i=0}^{n-1}a_i x^i,\qquad
B(x)=\sum_{j=0}^{m-1}b_j x^j.
\]

Tích \(C(x)=A(x)B(x)\) có dãy hệ số dài \(L=n+m-1\):

\[
c_k=\sum_{\substack{0\le i<n\\0\le k-i<m}}a_i b_{k-i},
\qquad 0\le k<L.
\]

Đây là **tích chập tuyến tính**. Nhân trực tiếp xét mọi cặp \((i,j)\), cộng \(a_i b_j\) vào \(c_{i+j}\), tốn \(O(nm)\) thời gian và \(O(n+m)\) bộ nhớ cho kết quả.

Ví dụ:

\[
(1-2x+3x^2)(4+5x)=4-3x+2x^2+15x^3.
\]

| Chỉ số \(k\) | Các tích đóng góp | \(c_k\) |
|---|---|---:|
| 0 | \(1\cdot4\) | 4 |
| 1 | \(1\cdot5+(-2)\cdot4\) | -3 |
| 2 | \((-2)\cdot5+3\cdot4\) | 2 |
| 3 | \(3\cdot5\) | 15 |

Nếu \(a_i\) và \(b_j\) là tần suất xuất hiện của hai nhóm giá trị, \(c_k\) đếm số cặp gồm một phần tử từ mỗi nhóm có tổng bằng \(k\). Nếu lấy cùng một nhóm nhân với chính nó, kết quả ban đầu đếm cặp có thứ tự và có thể gồm cả cặp một vị trí với chính nó; việc loại đường chéo hoặc chia đôi phải dựa vào đề bài, không phải do FFT tự xử lý.

## 3. Ý tưởng: đổi biểu diễn để phép nhân trở nên đơn giản

Một đa thức có thể biểu diễn bằng hệ số hoặc bằng giá trị tại nhiều điểm phân biệt. Tại mỗi điểm \(z\), ta có:

\[
C(z)=A(z)B(z).
\]

Vì vậy, nếu có thể chuyển nhanh từ hệ số sang giá trị và ngược lại, ta thực hiện:

1. Đánh giá \(A\) và \(B\) tại cùng \(N\) điểm.
2. Nhân từng cặp giá trị tương ứng.
3. Khôi phục hệ số của \(C\).

Biến đổi Fourier rời rạc, gọi tắt là DFT, chọn các điểm là căn bậc \(N\) của đơn vị. FFT là thuật toán tính DFT nhanh, không phải một phép biến đổi khác.

### 3.1. Quy ước dấu của bài

Đặt:

\[
\omega_N=e^{2\pi i/N}.
\]

Biến đổi thuận của dãy đã đệm đủ \(N\) phần tử là:

\[
\widehat a_t=\sum_{j=0}^{N-1}a_j\omega_N^{jt}.
\]

Biến đổi ngược là:

\[
a_j=\frac1N\sum_{t=0}^{N-1}\widehat a_t\omega_N^{-jt}.
\]

Một số thư viện dùng dấu âm ở biến đổi thuận và dấu dương ở biến đổi ngược. Cả hai quy ước đều đúng nếu dùng nhất quán và chia cho \(N\) đúng một lần trong biến đổi ngược.

Công thức ngược dựa vào tính trực giao:

\[
\sum_{t=0}^{N-1}\omega_N^{rt}=
\begin{cases}
N,&r\equiv0\pmod N,\\
0,&r\not\equiv0\pmod N.
\end{cases}
\]

Trường hợp thứ hai là tổng cấp số nhân có công bội khác 1 nhưng lũy thừa bậc \(N\) bằng 1.

### 3.2. Tại sao cần đệm số 0?

Nhân theo từng điểm rồi DFT ngược thực chất tạo **tích chập vòng** độ dài \(N\): các chỉ số được lấy theo modulo \(N\). Ta cần tránh hệ số bậc cao quay về cộng vào bậc thấp.

Chọn:

\[
N=2^q\ge n+m-1,
\]

với \(N\) là lũy thừa của 2 nhỏ nhất thỏa điều kiện. Đệm số 0 vào cuối cả hai dãy đến độ dài \(N\). Khi đó mọi chỉ số tổng \(i+j\) đều nhỏ hơn \(N\), nên tích chập vòng trùng tích chập tuyến tính.

Ví dụ, \((1+x)^2\) có hệ số `[1, 2, 1]`. Nếu chỉ dùng \(N=2\), quan hệ vòng \(x^2=1\) khiến kết quả thành `[2, 2]`. Phải chọn \(N=4\).

Nếu \(n=1200,m=1800\), ta cần \(L=2999\), nên chọn \(N=4096\), không phải 2048.

## 4. FFT radix-2: chia chẵn lẻ và phép bướm

Tách các hệ số có chỉ số chẵn và lẻ:

\[
A(x)=A_{\mathrm{even}}(x^2)+xA_{\mathrm{odd}}(x^2).
\]

Vì \(\omega_N^2=\omega_{N/2}\), hai đa thức con chỉ cần DFT kích thước \(N/2\). Gọi kết quả của chúng là \(E_t,O_t\). Với \(0\le t<N/2\):

\[
\widehat a_t=E_t+\omega_N^tO_t,
\qquad
\widehat a_{t+N/2}=E_t-\omega_N^tO_t.
\]

Hai phép gộp dùng chung \(u=E_t\) và \(v=\omega_N^tO_t\), rồi tạo \(u+v,u-v\). Đây là **phép bướm**.

Độ phức tạp thỏa:

\[
T(N)=2T(N/2)+O(N)=O(N\log N).
\]

Bản lặp thường làm hai bước:

- Đảo thứ tự bit của các chỉ số để đưa các phần tử về thứ tự phù hợp với các nhóm con.
- Gộp các khối dài 2, 4, 8, ..., \(N\). Trong một khối dài `len`, dùng căn \(e^{2\pi i/\text{len}}\), hoặc căn liên hợp nếu đang biến đổi ngược.

Với \(N=8\), thứ tự chỉ số sau đảo 3 bit là `0, 4, 2, 6, 1, 5, 3, 7`. Đảo bit chỉ hoán vị phần tử, không làm thay đổi giá trị của chúng.

## 5. Theo dõi một phép nhân hoàn chỉnh

Với \(A=[1,-2,3]\), \(B=[4,5]\), chọn \(N=4\):

```text
A sau đệm: [1, -2, 3, 0]
B sau đệm: [4,  5, 0, 0]
```

Ở đây \(\omega_4=i\). Theo quy ước dấu dương của bài:

| \(t\) | \(\widehat a_t\) | \(\widehat b_t\) | Tích từng điểm |
|---|---|---|---|
| 0 | \(2\) | \(9\) | \(18\) |
| 1 | \(-2-2i\) | \(4+5i\) | \(2-18i\) |
| 2 | \(6\) | \(-1\) | \(-6\) |
| 3 | \(-2+2i\) | \(4-5i\) | \(2+18i\) |

Biến đổi ngược dãy tích cho `[4, -3, 2, 15]` trong số học chính xác. Chẳng hạn:

\[
c_0=\frac{18+(2-18i)-6+(2+18i)}4=4.
\]

Trong máy tính, ta có thể nhận được các giá trị như `3.999999999999999` hoặc một phần ảo rất nhỏ. Việc lấy phần thực rồi làm tròn chỉ hợp lệ khi sai số đủ nhỏ.

## 6. Cài đặt C++17

Đoạn mã sau ưu tiên dễ đọc: dùng hai FFT thuận, một FFT ngược và hai mảng số phức. Không gộp hai dãy thực vào một FFT.

**Hợp đồng sử dụng:** đầu vào là hệ số nguyên, việc chuyển từng hệ số sang `double` không được mất thông tin; kết quả làm tròn phải nằm trong `long long`; quan trọng nhất, sai số tuyệt đối ở mỗi hệ số phải nhỏ hơn \(1/2\). Mã không tự chứng minh điều kiện sai số này. Kiểm tra phạm vi ép kiểu trong mã chỉ tránh ép một giá trị ngoài miền biểu diễn, không chứng nhận đáp án chính xác.

```cpp
#include <bits/stdc++.h>
using namespace std;

using cd = complex<double>;
const double PI = acos(-1.0);

// a.size() phai la luy thua cua 2 va khac 0.
// Thuan: dau +. Nguoc: dau - va chia cho n.
void fft(vector<cd>& a, bool inverse) {
    size_t n = a.size();

    for (size_t i = 1, j = 0; i < n; ++i) {
        size_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) swap(a[i], a[j]);
    }

    for (size_t len = 2; len <= n; len <<= 1) {
        double angle = 2.0 * PI / static_cast<double>(len);
        if (inverse) angle = -angle;
        cd root(cos(angle), sin(angle));

        for (size_t start = 0; start < n; start += len) {
            cd w(1.0, 0.0);
            for (size_t j = 0; j < len / 2; ++j) {
                cd u = a[start + j];
                cd v = a[start + j + len / 2] * w;
                a[start + j] = u + v;
                a[start + j + len / 2] = u - v;
                w *= root;
            }
        }
        if (len == n) break;  // Tranh dich trai sau tang cuoi.
    }

    if (inverse) {
        for (cd& x : a) x /= static_cast<double>(n);
    }
}

vector<long long> multiply_fft(const vector<long long>& a,
                               const vector<long long>& b) {
    if (a.empty() || b.empty()) return {};

    if (a.size() > numeric_limits<size_t>::max() - (b.size() - 1))
        throw length_error("Result length overflow");
    size_t need = a.size() + b.size() - 1;
    size_t n = 1;
    while (n < need) {
        if (n > numeric_limits<size_t>::max() / 2)
            throw length_error("FFT length overflow");
        n <<= 1;
    }

    vector<cd> fa(n), fb(n);
    for (size_t i = 0; i < a.size(); ++i) fa[i] = cd(a[i], 0.0);
    for (size_t i = 0; i < b.size(); ++i) fb[i] = cd(b[i], 0.0);

    fft(fa, false);
    fft(fb, false);
    for (size_t i = 0; i < n; ++i) fa[i] *= fb[i];
    fft(fa, true);

    vector<long long> c(need);
    // 2^63 la bien tren loai tru cua long long 64 bit.
    const double LIM = ldexp(1.0, 63);
    for (size_t i = 0; i < need; ++i) {
        double value = fa[i].real();
        if (!isfinite(value) || value < -LIM || value >= LIM)
            throw overflow_error("Rounded coefficient out of range");
        c[i] = llround(value);
    }
    return c;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;  // De bai cua chuong trinh nay: n, m >= 1.
    vector<long long> a(n), b(m);
    for (auto& x : a) cin >> x;
    for (auto& x : b) cin >> x;

    auto c = multiply_fft(a, b);
    for (size_t i = 0; i < c.size(); ++i) {
        if (i) cout << ' ';
        cout << c[i];
    }
    cout << '\n';
}
```

Ví dụ vào:

```text
3 2
1 -2 3
4 5
```

Kết quả:

```text
4 -3 2 15
```

### Chi phí thời gian và bộ nhớ

Ba lần FFT đều dài \(N\), nên thời gian tổng là \(O(N\log N)\), không phải \(O(n\log n+m\log m)\) với hai kích thước tùy ý. Bộ nhớ là \(O(N)\).

Trên môi trường thường gặp mà `complex<double>` chiếm 16 byte, riêng hai mảng phức dùng khoảng \(32N\) byte. Với \(N=2^{20}\), đó là 32 MiB, chưa tính đầu vào, kết quả và phần còn lại của chương trình. Cần xét giới hạn bộ nhớ trước khi chọn cách cài đặt.

Với dãy ngắn, nhân trực tiếp có thể nhanh hơn vì FFT có hằng số lớn. Ngưỡng chuyển nên dựa trên môi trường thi và phép đo, không phải một con số cố định áp dụng cho mọi bài.

## 7. Sai số đến từ đâu?

### 7.1. `double` không biểu diễn mọi số thực, cũng không biểu diễn mọi số nguyên

Với kiểu `double` IEEE 754 binary64 thông dụng, phần định trị có 53 bit chính xác. Mọi số nguyên có trị tuyệt đối không quá \(2^{53}\) đều biểu diễn chính xác. Trên mức đó, không phải mọi số nguyên liên tiếp đều còn biểu diễn được.

Khoảng cách giữa 1 và số biểu diễn tiếp theo là \(2^{-52}\), thường được gọi là machine epsilon. Với phép làm tròn về số gần nhất, đơn vị làm tròn là \(u=2^{-53}\). Trong điều kiện thông thường, không tràn hoặc rơi vào miền thiếu chuẩn, một phép toán cơ bản có mô hình:

\[
\operatorname{fl}(x\circ y)=(x\circ y)(1+\delta),\qquad |\delta|\le u.
\]

Mô hình này không có nghĩa toàn bộ FFT chỉ sai tương đối \(u\). FFT thực hiện nhiều phép cộng, trừ, nhân số phức; các căn đơn vị tính bằng `sin`, `cos` cũng là giá trị xấp xỉ. Cách sinh dãy căn bằng `w *= root` trong mã còn tích lũy sai số qua nhiều bước.

Một phản ví dụ rất nhỏ:

\[
A=[10^9+1],\qquad B=[10^9+1].
\]

Kết quả đúng là:

\[
(10^9+1)^2=1\,000\,000\,002\,000\,000\,001.
\]

Hai hệ số đầu vào đều biểu diễn chính xác bằng `double`, và kết quả đúng vẫn vừa `long long` 64 bit. Tuy nhiên, kết quả này không biểu diễn chính xác bằng `double`. Ngay cả phép nhân kích thước \(N=1\) cũng không thể giữ lại đơn vị cuối để `llround` khôi phục. Vì thế, **vừa `long long` không đồng nghĩa dùng FFT số thực là an toàn**.

### 7.2. Điều kiện quyết định là sai số tuyệt đối nhỏ hơn nửa đơn vị

Gọi hệ số nguyên đúng là \(c_k\), còn phần thực thu được sau FFT ngược là:

\[
\widetilde c_k=c_k+e_k.
\]

Làm tròn về số nguyên gần nhất trả đúng nếu:

\[
|e_k|<\frac12\quad\text{với mọi }k.
\]

Dấu bất đẳng thức phải là nghiêm ngặt: ở đúng nửa đơn vị, quy tắc xử lý điểm giữa có thể chọn sai hệ số cần khôi phục.

Dùng `llround`, không dùng `(long long)(x + 0.5)`. Biểu thức cộng 0.5 rồi ép kiểu không làm tròn đúng cho số âm, vì phép ép số thực sang số nguyên bỏ phần thập phân theo hướng về 0.

Sai số tương đối nhỏ vẫn có thể không đủ. Sai số tương đối cỡ \(10^{-12}\) ở một hệ số cỡ \(10^{12}\) đã tương ứng sai số tuyệt đối cỡ 1. Ngược lại, hệ số đúng bằng 0 không có sai số tương đối hữu ích; khi ấy chỉ nên xét sai số tuyệt đối.

### 7.3. Ước lượng biên độ trước khi chọn thuật toán

Nếu:

\[
|a_i|\le A_{\max},\qquad |b_j|\le B_{\max},
\]

thì mỗi hệ số gồm tối đa \(\min(n,m)\) số hạng, nên:

\[
|c_k|\le H=\min(n,m)A_{\max}B_{\max}.
\]

Đây là cận để xem kết quả có thể vượt kiểu nguyên hay rơi vào vùng độ chính xác thấp của `double`. Khi tự tính cận trong chương trình, phải dùng kiểu đủ rộng hoặc phép kiểm tra chống tràn, không để chính phép tính cận tràn trước.

Tuy nhiên, \(H<2^{53}\) **chưa chứng minh FFT làm tròn đúng**. Các giá trị trung gian có thể lớn hơn hệ số cuối:

\[
|\widehat a_t|\le\sum_i|a_i|\le nA_{\max},\qquad
|\widehat b_t|\le mB_{\max}.
\]

Tích tại miền tần số có thể có biên độ đến \(nmA_{\max}B_{\max}\). Khi biến đổi ngược, các số lớn có thể triệt tiêu để tạo ra một hệ số nhỏ. Sai số tuyệt đối từ các số lớn không biến mất theo sự triệt tiêu ấy.

Ví dụ, với \(n=1200,m=1800,A_{\max}=2000,B_{\max}=3000\), cận hệ số là \(7.2\times10^9\). Cận này hữu ích cho việc chọn kiểu lưu kết quả, nhưng bản thân nó không phải chứng minh sai số nhỏ hơn \(1/2\).

### 7.4. Nhìn sai số qua từng giai đoạn

Giả sử các phổ tính được là:

\[
\widetilde A_t=\widehat a_t+\alpha_t,\qquad
\widetilde B_t=\widehat b_t+\beta_t.
\]

Gọi \(\rho_t\) là sai số làm tròn phát sinh khi nhân hai số phức đã tính. Khi đó:

\[
\widetilde P_t-\widehat a_t\widehat b_t
=\widehat a_t\beta_t+\widehat b_t\alpha_t+\alpha_t\beta_t+\rho_t.
\]

Nếu \(E_{\mathrm{inv},k}\) chặn sai số của việc tính FFT ngược so với biến đổi ngược chính xác trên chính dãy \(\widetilde P\), thì có thể chặn:

\[
|e_k|\le\frac1N\sum_{t=0}^{N-1}
\left(
|\widehat a_t||\beta_t|+
|\widehat b_t||\alpha_t|+
|\alpha_t||\beta_t|+|\rho_t|
\right)+E_{\mathrm{inv},k}.
\]

Công thức cho thấy hai điều:

- Sai số phổ có thể bị khuếch đại khi nhân với một phổ có biên độ lớn.
- Phép chia \(N\) ở cuối không tự bảo đảm sai số nhỏ hơn \(1/2\), vì nó đi cùng tổng của \(N\) thành phần sai số.

FFT ổn định, với cách tính căn được kiểm soát, thường có phân tích sai số gắn với số tầng \(\log N\). Nhưng không được lấy một biểu thức kinh nghiệm kiểu “\(u\log N\) rất nhỏ” làm bảo đảm tuyệt đối cho mọi cài đặt, mọi hệ số. Hằng số, cách sinh căn, sai số nhân phức và biên độ dữ liệu đều ảnh hưởng đến kết quả.

## 8. Cách giảm rủi ro khi hệ số lớn

### 8.1. Tách hệ số thành các phần nhỏ

Chọn một cơ số nguyên \(S>1\), viết:

\[
a_i=a_i^{(0)}+Sa_i^{(1)},\qquad
b_i=b_i^{(0)}+Sb_i^{(1)}.
\]

Ví dụ trong C++, có thể dùng thương và số dư nguyên:

```cpp
low = value % S;
high = value / S;
```

Đẳng thức `value = low + S * high` vẫn đúng với số âm; `low` có thể âm và có trị tuyệt đối nhỏ hơn \(S\). Không được mặc nhiên giả sử số dư luôn nằm trong `[0, S)` nếu đang dùng cách tách này.

Tính bốn tích chập nhỏ:

\[
C_{00}=A^{(0)}*B^{(0)},\quad
C_{01}=A^{(0)}*B^{(1)},\quad
C_{10}=A^{(1)}*B^{(0)},\quad
C_{11}=A^{(1)}*B^{(1)}.
\]

Khôi phục bằng số nguyên:

\[
C=C_{00}+S(C_{01}+C_{10})+S^2C_{11}.
\]

Làm tròn từng tích chập thành số nguyên **trước** khi ghép. Dùng kiểu đủ rộng, chẳng hạn `__int128` trên hệ thống chấm hỗ trợ, cho các phép nhân với \(S\) và \(S^2\). Nếu chỉ cần kết quả modulo một số, có thể ghép theo modulo với phép nhân trung gian chống tràn.

Tách giúp giảm biên độ mỗi phép nhân FFT, đổi lại nhiều lần biến đổi hơn. Phải xét cả phần thấp lẫn phần cao: chọn \(S\) quá nhỏ có thể khiến phần cao vẫn lớn. Không có một cơ số tách cố định bảo đảm an toàn với mọi \(N\) và mọi cận hệ số; mỗi tích chập con vẫn cần thỏa điều kiện làm tròn.

### 8.2. Tăng độ chính xác hoặc đổi phương pháp

- `long double` có thể giúp trên nền tảng có nhiều bit định trị hơn `double`, nhưng có nền tảng hai kiểu có cùng độ chính xác. Kiểm tra `numeric_limits<long double>::digits`; không chỉ nhìn tên kiểu hoặc số byte.
- NTT thực hiện biến đổi trên số nguyên modulo một số nguyên tố phù hợp, tránh sai số dấu phẩy động. Nếu cần hệ số nguyên chính xác, có thể cần nhiều modulo và khôi phục bằng CRT, với tích các modulo đủ lớn so với cận hệ số, kể cả dấu.
- Nhân trực tiếp bằng kiểu nguyên đủ rộng là lựa chọn đơn giản, chính xác khi số cặp hệ số còn nhỏ.

Khi đề yêu cầu chắc chắn chính xác với hệ số lớn, nên ưu tiên một phương pháp có bảo đảm toán học thay vì chỉ tăng số lần thử ngẫu nhiên cho FFT.

## 9. Tạo kiểm thử và đọc lỗi từ hệ thống chấm

### 9.1. Các nhóm ca cần chuẩn bị

| Nhóm ca | Mục đích |
|---|---|
| Hai đa thức hằng | Bắt lỗi \(N=1\), chia chuẩn hóa, miền số lớn |
| Một dãy toàn 0 | Kiểm tra kết quả 0 và xử lý nhiễu số thực |
| `[1, 1]` nhân `[1, 1]` | Bắt thiếu đệm chống tích chập vòng |
| `[1, -2, 3]` nhân `[4, 5]` | Bắt sai dấu và làm tròn số âm |
| Dãy chỉ có một hệ số khác 0 ở cuối | Bắt mất hệ số bậc cao và sai độ dài kết quả |
| Dãy toàn 1 | Kết quả tăng rồi giảm theo số cặp đóng góp |
| Hệ số lớn trái dấu, xen kẽ | Gây triệt tiêu, thử độ nhạy sai số tuyệt đối |
| \(n+m-1\) ngay trên một lũy thừa của 2 | Bắt lỗi chọn \(N\), quan sát thời gian/bộ nhớ tăng |

Với kích thước nhỏ, viết lời giải \(O(nm)\) dùng kiểu đủ rộng làm đối chứng. Sinh nhiều dãy ngẫu nhiên có hệ số âm, 0 và dương rồi so sánh **từng hệ số**, không chỉ tổng hay vài vị trí. Đây là cách tìm lỗi cài đặt và phản ví dụ số học, không phải chứng minh đúng cho mọi dữ liệu lớn.

Có thể bổ sung các tính chất:

\[
C(1)=A(1)B(1),\qquad C(-1)=A(-1)B(-1).
\]

Tính kiểm tra bằng kiểu nguyên đủ rộng hoặc modulo để tránh tràn. Hai đẳng thức này chỉ là bộ lọc lỗi: một dãy sai vẫn có thể thỏa cả hai.

### 9.2. Hai chỉ số chẩn đoán dễ bị hiểu nhầm

Sau FFT ngược, có thể quan sát:

- Phần ảo lớn nhất: \(\max_k|\operatorname{Im}(\widetilde c_k)|\).
- Khoảng cách lớn nhất đến số nguyên gần nhất: \(\max_k|\operatorname{Re}(\widetilde c_k)-\operatorname{round}(\operatorname{Re}(\widetilde c_k))|\).

Giá trị lớn là tín hiệu đáng ngờ, nhưng giá trị nhỏ **không chứng nhận đúng**. Một hệ số đúng bằng 100 nhưng bị tính thành 101 vẫn có khoảng cách đến số nguyên bằng 0 và có thể có phần ảo bằng 0. Phản ví dụ đa thức hằng ở mục 7 cũng có thể sai dù cả hai chỉ số đều bằng 0.

### 9.3. Phân loại kết quả chấm

- **Wrong Answer ở cả ca nhỏ:** kiểm tra thứ tự hệ số, đệm số 0, dấu của biến đổi, chia \(N\), chỉ số phép bướm và cách làm tròn số âm.
- **Wrong Answer chỉ ở ca lớn hoặc hệ số lớn:** xem lại tràn kiểu nguyên, độ chính xác của `double`, giá trị trung gian và điều kiện làm tròn. Tự tạo ca căng theo đúng cận đề bài.
- **Time Limit Exceeded:** xem \(N\) thực tế, số lần FFT, các bản sao mảng, và liệu nhánh nhân trực tiếp cho dãy ngắn có cần thiết không.
- **Memory Limit Exceeded:** tính bộ nhớ theo \(N\) sau đệm, không theo riêng \(n\) hoặc \(m\); tránh giữ các mảng tạm không cần thiết.

Một lần được Accepted chỉ xác nhận đã qua bộ kiểm thử của lần nộp đó. Nó không thay thế việc hiểu miền hệ số mà thuật toán số thực đang xử lý.

## 10. Bài tập tự kiểm tra

### Đề bài

1. Tính tích của hai dãy hệ số `[2, 0, -1]` và `[3, 4]`. Chọn độ dài FFT nhỏ nhất của cách cài radix-2 ở bài này.
2. Với \(n=1200,m=1800\), \(|a_i|\le2000\), \(|b_j|\le3000\), xác định \(L,N\), cận \(H\), và bộ nhớ riêng của hai mảng phức nếu mỗi phần tử chiếm 16 byte. Những con số đó đã chứng minh làm tròn đúng chưa?
3. Hệ số đúng là -7, kết quả phần thực lần lượt là -6.8 và -6.4. Trường hợp nào `llround` khôi phục đúng? Vì sao không dùng ép kiểu sau khi cộng 0.5?
4. Một chương trình có phần ảo tối đa bằng 0 và mọi phần thực đều là số nguyên. Có thể kết luận phép nhân đúng tuyệt đối không?

### Tự đối chiếu

1. Kết quả `[6, 8, -3, -4]`, \(L=4,N=4\).
2. \(L=2999,N=4096,H=7\,200\,000\,000\). Hai mảng phức dùng \(32\cdot4096=131\,072\) byte, tức 128 KiB. Chưa có chứng minh sai số nhỏ hơn \(1/2\).
3. -6.8 làm tròn thành -7 và đúng; -6.4 làm tròn thành -6 và sai. Cộng 0.5 rồi ép kiểu không phải quy tắc làm tròn số âm về số nguyên gần nhất.
4. Không. Kết quả có thể đã lệch một hay nhiều đơn vị nguyên mà hai chỉ số chẩn đoán vẫn bằng 0; cần đối chứng hoặc một lập luận chính xác phù hợp với miền dữ liệu.

## 11. Checklist trước khi nộp

- Lưu hệ số theo đúng thứ tự bậc thấp đến cao; dãy rỗng có quy ước xử lý rõ ràng.
- Đệm tới lũy thừa của 2 không nhỏ hơn \(n+m-1\).
- Biến đổi thuận và ngược dùng dấu nhất quán; chỉ chia \(N\) đúng một lần.
- Cắt kết quả về đúng \(n+m-1\) hệ số, không tự ý bỏ các số 0 cuối nếu đề yêu cầu độ dài cố định.
- Dùng `llround` cho hệ số nguyên có thể âm; kiểm tra miền kết quả và tràn trung gian.
- Phân biệt cận độ lớn hệ số với bảo đảm sai số tuyệt đối nhỏ hơn \(1/2\).
- Nếu không bảo đảm độ chính xác với ràng buộc đề bài, tách hệ số hoặc dùng phương pháp số nguyên chính xác.
- Ước tính thời gian và bộ nhớ theo kích thước \(N\) thực sự sau khi đệm.
