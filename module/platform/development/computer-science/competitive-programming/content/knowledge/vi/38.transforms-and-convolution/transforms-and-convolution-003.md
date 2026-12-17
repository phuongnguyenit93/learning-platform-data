# Sử dụng NTT với mô đun và độ dài phù hợp

Trong lập trình thi đấu, nhiều bài đếm có thể đưa về nhân hai đa thức hoặc đếm số cặp theo tổng. Phép nhân trực tiếp cần \(O(nm)\); NTT giúp tính tích chập trong \(O(L\log L)\), với \(L\) là độ dài biến đổi. Đổi lại, **không phải mô đun nào và độ dài nào cũng dùng được**.

Bài này tập trung vào việc chọn mô đun, chọn độ dài, cài đặt NTT radix-2 và kiểm tra kết quả dưới giới hạn thời gian, bộ nhớ. Mục tiêu là biết rõ khi nào một lời giải NTT hợp lệ, thay vì chỉ thay hằng số vào một đoạn mã mẫu.

## 1. Bài toán cần giải

Cho hai dãy hệ số:

\[
A(x)=\sum_{i=0}^{n-1}a_i x^i,\qquad
B(x)=\sum_{j=0}^{m-1}b_j x^j.
\]

Tích của chúng có \(n+m-1\) hệ số:

\[
c_k=\sum_{\substack{0\le i<n\\0\le j<m\\i+j=k}}a_i b_j.
\]

Ta cần tính \(c_k\bmod p\), không nhất thiết cần giá trị nguyên chính xác của \(c_k\).

Ví dụ:

\[
[1,2]*[3,4]=[3,10,8],
\]

vì \((1+2x)(3+4x)=3+10x+8x^2\).

Một ứng dụng trực tiếp: nếu \(a_i\) là số cách đạt tổng \(i\) bằng nhóm thứ nhất, \(b_j\) là số cách đạt tổng \(j\) bằng nhóm thứ hai, thì \(c_k\) đếm số cách chọn một phương án từ mỗi nhóm để có tổng \(k\). Hai nhóm phải độc lập theo đúng mô hình bài toán.

**Kiến thức cần có:** số học mô đun, lũy thừa nhị phân, nghịch đảo mô đun và biểu diễn đa thức bằng mảng hệ số. Không cần dùng số phức.

## 2. NTT làm việc trong một trường hữu hạn

NTT, viết tắt của Number Theoretic Transform, là phép biến đổi dùng các căn của đơn vị trong số học mô đun. Trong bài này, mô đun \(p\) là số nguyên tố, nên các phép tính được thực hiện trong trường \(\mathbb F_p\).

Với độ dài \(L\), ta cần một phần tử \(\omega\) có **cấp đúng bằng \(L\)**:

\[
\omega^L\equiv1\pmod p,\qquad
\omega^d\not\equiv1\pmod p\quad(1\le d<L).
\]

Khi đó, biến đổi thuận theo quy ước của bài là:

\[
\widehat a_k=\sum_{j=0}^{L-1}a_j\omega^{jk}\pmod p.
\]

Biến đổi nghịch là:

\[
a_j=L^{-1}\sum_{k=0}^{L-1}\widehat a_k\omega^{-jk}\pmod p.
\]

Cần đồng thời có căn \(\omega\) đúng cấp và nghịch đảo \(L^{-1}\). Việc chỉ tìm được một số thỏa \(\omega^L=1\) chưa đủ: \(\omega=1\) luôn thỏa đẳng thức này nhưng không thể tạo ra một biến đổi độ dài lớn hơn 1 có nghịch đảo.

### 2.1. Điều kiện chọn mô đun và độ dài

Nhóm nhân của các phần tử khác 0 trong \(\mathbb F_p\) có \(p-1\) phần tử. Do đó:

\[
L\mid(p-1)
\]

là điều kiện để có căn nguyên thủy bậc \(L\).

Nếu \(g\) là căn nguyên thủy modulo \(p\), tức có cấp \(p-1\), thì:

\[
\omega=g^{(p-1)/L}\pmod p
\]

có cấp đúng \(L\).

Trong cài đặt radix-2, \(L\) phải là lũy thừa của 2. Nếu:

\[
p-1=q\cdot2^s,\qquad q\text{ lẻ},
\]

thì các độ dài hỗ trợ là \(1,2,4,\ldots,2^s\). Không được vượt quá \(2^s\), dù máy còn đủ bộ nhớ.

### 2.2. Mô đun thường gặp: 998244353

Ta có:

\[
998244353=119\cdot2^{23}+1.
\]

Với mô đun nguyên tố này, có thể dùng căn nguyên thủy \(g=3\). NTT radix-2 hỗ trợ tối đa:

\[
L_{\max}=2^{23}=8388608.
\]

Đây là giới hạn của **một lần biến đổi theo cấu hình này**, không phải lời hứa rằng mọi bài có độ dài đó đều chạy kịp thời gian.

| Mô đun nguyên tố | Phân tích \(p-1\) | Độ dài radix-2 lớn nhất |
|---|---:|---:|
| \(17\) | \(1\cdot2^4\) | \(16\) |
| \(998244353\) | \(119\cdot2^{23}\) | \(2^{23}\) |
| \(1000000007\) | \(500000003\cdot2\) | \(2\) |

Vì vậy, thay hằng số mô đun trong mã NTT từ \(998244353\) sang \(1000000007\) không tạo ra một thuật toán đúng cho các độ dài thông thường.

> Tất cả điều kiện trong bài này dùng giả thiết \(p\) nguyên tố. Không áp dụng trực tiếp công thức nghịch đảo \(x^{p-2}\) hay cách chọn căn trên cho mô đun hợp số.

## 3. Chọn độ dài: tránh tích chập vòng ngoài ý muốn

NTT độ dài \(L\), nhân từng điểm rồi biến đổi nghịch, cho tích đa thức **modulo \(x^L-1\)**. Đây là tích chập vòng:

\[
c^{\text{vòng}}_r=
\sum_{\substack{i,j\\i+j\equiv r\pmod L}}a_i b_j.
\]

Nếu chỉ cần nhân đa thức thông thường, mọi chỉ số \(i+j\) phải nhỏ hơn \(L\). Vì thế cần:

\[
L\ge n+m-1.
\]

Quy trình chọn:

1. Nếu một dãy rỗng, kết quả rỗng.
2. Tính \(\text{need}=n+m-1\).
3. Chọn \(L\) là lũy thừa của 2 nhỏ nhất không nhỏ hơn \(\text{need}\).
4. Kiểm tra \(L\mid p-1\), hoặc kiểm tra \(L\le2^s\) với mô đun radix-2 đã biết.
5. Thêm số 0 vào cuối cả hai dãy đến độ dài \(L\).
6. Sau biến đổi nghịch, chỉ giữ \(\text{need}\) hệ số.

Ví dụ với hai dãy dài \(200000\):

\[
\text{need}=399999,\qquad L=524288=2^{19}.
\]

Độ dài này phù hợp với mô đun \(998244353\).

| Số hệ số kết quả cần giữ | \(L\) được chọn | Dùng được với 998244353? |
|---:|---:|---|
| \(1\) | \(1\) | Có |
| \(3\) | \(4\) | Có |
| \(262145\) | \(524288\) | Có |
| \(2^{23}\) | \(2^{23}\) | Có |
| \(2^{23}+1\) | \(2^{24}\) | Không |

### Ví dụ lỗi do không thêm đủ số 0

Với \(A=[1,2]\), \(B=[3,4]\), nếu chọn \(L=2\), ta có:

\[
3+10x+8x^2\equiv11+10x\pmod{x^2-1}.
\]

Hệ số \(8x^2\) bị cộng vào vị trí 0. Kết quả trở thành \([11,10]\), không phải \([3,10,8]\), dù bản thân phép NTT độ dài 2 hoàn toàn hợp lệ.

**Hai kiểm tra độc lập:** độ dài phải đủ cho kết quả tuyến tính, và độ dài đó phải được mô đun hỗ trợ.

## 4. Vì sao nhân từng điểm cho ra tích chập?

Ở mỗi điểm \(\omega^k\):

\[
A(\omega^k)B(\omega^k)=(AB)(\omega^k).
\]

Vì vậy, sau khi biến đổi hai mảng:

\[
\widehat c_k=\widehat a_k\widehat b_k\pmod p.
\]

Biến đổi nghịch khôi phục các hệ số của tích chập vòng. Khi đã thêm đủ số 0 để \(\deg(AB)<L\), tích chập vòng trùng với tích đa thức cần tìm.

Công thức nghịch dựa vào tính trực giao:

\[
\sum_{k=0}^{L-1}\omega^{kt}=
\begin{cases}
L,&t\equiv0\pmod L,\\
0,&t\not\equiv0\pmod L.
\end{cases}
\]

Ở trường hợp thứ hai, tổng cấp số nhân bằng 0 vì \(\omega^t\ne1\) nhưng \((\omega^t)^L=1\). Do \(L\mid p-1\), \(L\) không chia hết cho \(p\), nên có thể nhân với \(L^{-1}\).

NTT không dùng xấp xỉ dấu phẩy động. Khi cài đặt đúng, các hệ số nhận được là **chính xác modulo \(p\)**. Điều đó không có nghĩa là nhận được hệ số nguyên trước khi lấy mô đun.

## 5. Một ví dụ nhỏ có thể tính bằng tay

Dùng \(p=17\), \(L=4\), \(\omega=4\). Ta có:

\[
4^2\equiv16\equiv-1,\qquad4^4\equiv1\pmod{17},
\]

nên \(\omega\) có cấp 4. Thêm số 0:

\[
a=[1,2,0,0],\qquad b=[3,4,0,0].
\]

Với quy ước biến đổi thuận dùng \(\omega^{jk}\):

\[
\widehat a=[3,9,16,10],\qquad
\widehat b=[7,2,16,4].
\]

Nhân từng vị trí modulo 17:

\[
\widehat c=[4,1,1,6].
\]

Biến đổi nghịch dùng \(\omega^{-1}=13\) và \(4^{-1}=13\) modulo 17, thu được:

\[
c=[3,10,8,0].
\]

Giữ ba phần tử đầu, đúng bằng tích đa thức ban đầu. Ví dụ này cũng giúp phân biệt hai nghịch đảo: nghịch đảo của căn biến đổi và nghịch đảo của độ dài là hai vai trò khác nhau, dù tình cờ cùng bằng 13 trong trường hợp này.

## 6. Từ công thức đến thuật toán radix-2

Tính trực tiếp một phép biến đổi cần \(O(L^2)\). Radix-2 tách các chỉ số chẵn và lẻ để giảm còn \(O(L\log L)\).

### 6.1. Butterfly

Ở một tầng có khối dài \(\text{len}\), căn dùng cho khối là:

\[
w_{\text{len}}=g^{(p-1)/\text{len}}\pmod p.
\]

Với \(w=w_{\text{len}}^j\), ghép hai phần tử:

\[
u=a_{i+j},\qquad
v=a_{i+j+\text{len}/2}\cdot w\pmod p.
\]

Sau đó ghi:

\[
a_{i+j}=u+v\pmod p,\qquad
a_{i+j+\text{len}/2}=u-v\pmod p.
\]

Phép trừ phải được chuẩn hóa về đoạn \([0,p-1]\).

### 6.2. Hoán vị đảo bit

Bản lặp tại chỗ thường hoán vị mảng theo thứ tự đảo bit trước khi xử lý các khối dài \(2,4,8,\ldots,L\).

Với \(L=8\), chỉ số 3 có biểu diễn nhị phân \(011\), đảo lại thành \(110\), tương ứng chỉ số 6.

Hoán vị này sắp lại dữ liệu để các nhóm cần ghép nằm kề nhau. Nó không phải một phép đảo mảng thông thường.

### 6.3. Biến đổi nghịch

Dùng căn nghịch đảo cho từng tầng, rồi nhân **mọi hệ số** với:

\[
L^{-1}=L^{p-2}\pmod p.
\]

Một số thư viện chọn dấu hoặc thứ tự khác cho biến đổi thuận. Các quy ước đều có thể đúng, nhưng phải dùng cặp thuận/nghịch tương ứng. Không ghép hai nửa từ các thư viện có quy ước khác nhau mà chưa kiểm chứng.

## 7. Cài đặt C++17 hoàn chỉnh cho 998244353

### Đề thực hành

Cho \(1\le n,m\le200000\) và hai dãy hệ số nguyên \(a,b\), mỗi hệ số có trị tuyệt đối không vượt quá \(10^9\). In \(n+m-1\) hệ số tích đa thức modulo \(998244353\), dưới dạng số từ 0 đến \(998244352\).

**Đầu vào**

- Dòng 1: \(n,m\).
- Dòng 2: \(n\) hệ số của \(a\), từ bậc thấp đến bậc cao.
- Dòng 3: \(m\) hệ số của \(b\), từ bậc thấp đến bậc cao.

**Ví dụ**

~~~text
Input
2 2
1 2
3 4

Output
3 10 8
~~~

Cài đặt dưới đây cố định mô đun và căn nguyên thủy. Đây không phải một thư viện tự động hỗ trợ mô đun bất kỳ.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

namespace NTT {
constexpr int MOD = 998244353;
constexpr int ROOT = 3;
constexpr int MAX_N = 1 << 23;

int mod_pow(int a, int e) {
    int result = 1;
    while (e > 0) {
        if (e & 1) result = int(1LL * result * a % MOD);
        a = int(1LL * a * a % MOD);
        e >>= 1;
    }
    return result;
}

// a phải có độ dài là lũy thừa của 2 trong [1, MAX_N].
// Các phần tử của a phải nằm trong [0, MOD - 1].
void transform(vector<int>& a, bool invert) {
    if (a.empty() || a.size() > size_t(MAX_N) ||
        (a.size() & (a.size() - 1)) != 0) {
        throw invalid_argument("Unsupported NTT length");
    }
    int n = int(a.size());

    // Hoán vị đảo bit.
    for (int i = 1, j = 0; i < n; ++i) {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) swap(a[i], a[j]);
    }

    int base = invert ? mod_pow(ROOT, MOD - 2) : ROOT;
    for (int len = 2; len <= n; len <<= 1) {
        int wlen = mod_pow(base, (MOD - 1) / len);
        int half = len >> 1;
        for (int i = 0; i < n; i += len) {
            int w = 1;
            for (int j = 0; j < half; ++j) {
                int u = a[i + j];
                int v = int(1LL * a[i + j + half] * w % MOD);

                int sum = u + v;
                if (sum >= MOD) sum -= MOD;
                int diff = u - v;
                if (diff < 0) diff += MOD;

                a[i + j] = sum;
                a[i + j + half] = diff;
                w = int(1LL * w * wlen % MOD);
            }
        }
    }

    if (invert) {
        int inv_n = mod_pow(n, MOD - 2);
        for (int& x : a) x = int(1LL * x * inv_n % MOD);
    }
}

vector<int> convolution(vector<int> a, vector<int> b) {
    if (a.empty() || b.empty()) return {};

    // Kiểm tra trước khi cộng kích thước và làm tròn độ dài.
    if (a.size() > size_t(MAX_N) || b.size() > size_t(MAX_N)) {
        throw length_error("Convolution is too large");
    }
    size_t need_size = a.size() + b.size() - 1;
    if (need_size > size_t(MAX_N)) {
        throw length_error("Convolution exceeds NTT modulus capacity");
    }

    int need = int(need_size);
    int n = 1;
    while (n < need) n <<= 1;

    for (int& x : a) {
        x %= MOD;
        if (x < 0) x += MOD;
    }
    for (int& x : b) {
        x %= MOD;
        if (x < 0) x += MOD;
    }

    a.resize(n, 0);
    b.resize(n, 0);
    transform(a, false);
    transform(b, false);
    for (int i = 0; i < n; ++i) {
        a[i] = int(1LL * a[i] * b[i] % MOD);
    }
    transform(a, true);
    a.resize(need);
    return a;
}
} // namespace NTT

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) return 0;
    vector<int> a(n), b(m);
    for (int& x : a) cin >> x;
    for (int& x : b) cin >> x;

    // Chuyển quyền sở hữu để không giữ thêm hai bản sao đầu vào.
    auto c = NTT::convolution(std::move(a), std::move(b));
    for (int i = 0; i < int(c.size()); ++i) {
        if (i) cout << ' ';
        cout << c[i];
    }
    cout << '\n';
}
~~~

### Các giả thiết quan trọng của mã

- Hệ số đầu vào của đề thực hành vừa kiểu **int**. Nếu đề cho hệ số 64 bit, hãy đọc bằng **long long**, lấy mô đun và chuẩn hóa trước khi chuyển sang **int**.
- Hàm **transform** yêu cầu dữ liệu đã chuẩn hóa. Hàm **convolution** thực hiện việc chuẩn hóa này.
- Độ dài 1 là hợp lệ; các vòng butterfly không chạy, nghịch đảo của độ dài bằng 1.
- Kiểm tra độ dài chỉ xác nhận điều kiện toán học, không kiểm tra hạn mức bộ nhớ của hệ thống chấm.
- Ngoại lệ ở các đầu vào không hỗ trợ giúp phát hiện dùng sai thư viện. Với ràng buộc đề thực hành, các nhánh đó không xảy ra.

## 8. Phân tích tính đúng đắn và chi phí

### 8.1. Tính đúng đắn

**Bổ đề 1.** Với mỗi độ dài khối \(\text{len}\), giá trị **wlen** có cấp đúng bằng \(\text{len}\).

Vì \(\text{len}\) là lũy thừa của 2 không vượt \(2^{23}\), nó chia hết \(p-1\). Căn 3 có cấp \(p-1\), nên lũy thừa được chọn có cấp đúng bằng \(\text{len}\). Khi biến đổi nghịch, căn nghịch đảo cũng có cùng cấp.

**Bổ đề 2.** Lệnh **transform(a, false)** tính các giá trị của đa thức tại các lũy thừa của căn bậc \(L\); lệnh **transform(a, true)** là phép nghịch đảo.

Mỗi butterfly thực hiện phép ghép hai biến đổi của phần chẵn và lẻ. Các tầng ghép tăng dần đến độ dài \(L\). Thay căn bằng căn nghịch đảo và nhân với \(L^{-1}\) cho công thức nghịch nhờ tính trực giao.

**Kết luận.** Sau hai biến đổi thuận và phép nhân từng điểm, mảng chứa các giá trị của \(AB\) tại \(L\) điểm biến đổi. Biến đổi nghịch khôi phục tích modulo \(x^L-1\). Do \(L\ge n+m-1\), không có hệ số nào bị cuộn vòng, nên hàm tích chập trả đúng tích chập tuyến tính modulo \(p\).

### 8.2. Thời gian

Có ba lần biến đổi, mỗi lần gồm \(\log_2 L\) tầng và \(L/2\) butterfly mỗi tầng. Phép nhân từng điểm cần \(O(L)\).

Với mô đun cố định, tổng thời gian là \(O(L\log L)\). Mã còn tính một căn mỗi tầng bằng lũy thừa nhị phân; chi phí phụ là \(O(\log L\log p)\) mỗi biến đổi. Có thể tiền tính căn khi cần xử lý nhiều phép nhân, nhưng không cần thêm độ phức tạp đó cho một phép nhân đơn lẻ.

Với hai dãy rất ngắn, nhân trực tiếp có thể nhanh hơn do không có chi phí biến đổi. Nếu dùng ngưỡng chuyển thuật toán, hãy đo trên môi trường phù hợp thay vì giả định một ngưỡng luôn tối ưu.

### 8.3. Bộ nhớ

Hai mảng biến đổi chứa tổng cộng \(2L\) số **int**, tức khoảng \(8L\) byte khi **int** rộng 4 byte:

- \(L=2^{19}\): khoảng 4 MiB cho hai mảng chính.
- \(L=2^{23}\): khoảng 64 MiB cho hai mảng chính.

Đây chưa phải bộ nhớ toàn chương trình: còn bộ đệm nhập xuất, đối tượng khác, dung lượng đã cấp phát và các bản sao nếu người gọi giữ lại đầu vào. Thao tác **resize** xuống số hệ số cần giữ cũng không bảo đảm giảm dung lượng đã cấp phát. Vì vậy, giới hạn mô đun \(2^{23}\) có thể vẫn quá lớn cho bài chỉ cho 64 MiB.

## 9. Tràn số và chuẩn hóa mô đun

### 9.1. Phép nhân phải được nâng kiểu trước

Với \(p=998244353\), tích hai phần dư có thể gần \(10^{18}\). Dùng:

~~~cpp
int z = int(1LL * x * y % MOD);
~~~

Không dùng:

~~~cpp
long long z = x * y % MOD; // Sai: x * y có thể tràn int trước.
~~~

Gán sang **long long** sau phép nhân không sửa được phần tràn đã xảy ra.

### 9.2. Vì sao phép cộng trong mã vẫn dùng int?

Vì:

\[
u+v\le2(p-1)=1996488704<2147483647.
\]

Do đó, phép cộng vừa **int** có dấu 32 bit trong môi trường thi thông dụng. Nếu đổi sang một mô đun lớn hơn, tính chất này có thể không còn đúng. Cần đánh giá lại cả phép cộng, không chỉ phép nhân.

### 9.3. Hệ số âm

Trong C++, phép tính **-1 % MOD** vẫn âm. Chuẩn hóa bằng:

~~~cpp
x %= MOD;
if (x < 0) x += MOD;
~~~

Ví dụ:

\[
[-1,2]*[3,-4]=[-3,10,-8].
\]

Khi in modulo \(998244353\), kết quả là:

~~~text
998244350 10 998244345
~~~

Không cần khôi phục dấu nếu đề chỉ yêu cầu phần dư không âm.

## 10. Kết quả modulo p không phải kết quả nguyên

Giả sử hệ số thật là \(p+5\). NTT modulo \(p\) trả về 5. Không có cách phân biệt \(5\), \(p+5\), \(2p+5\) chỉ từ phần dư này.

Nếu \(a_i,b_j\) không âm và:

\[
a_i\le A,\qquad b_j\le B,
\]

thì mỗi hệ số có chặn trên:

\[
c_k\le\min(n,m)AB.
\]

Chỉ khi chứng minh chặn này nhỏ hơn \(p\), ta mới được coi phần dư NTT là hệ số nguyên chính xác. Đây là một điều kiện đủ, không phải điều kiện cần cho mọi dữ liệu cụ thể.

Nếu đề yêu cầu modulo một số khác \(q\), không được tính modulo \(998244353\) rồi lấy tiếp modulo \(q\) một cách tùy ý:

\[
(c\bmod p)\bmod q
\]

không nhất thiết bằng \(c\bmod q\).

Các hướng xử lý mô đun khác gồm tách hệ số hoặc chạy NTT dưới nhiều mô đun phù hợp rồi ghép bằng định lý số dư Trung Hoa (CRT). Khi muốn khôi phục số nguyên từ nhiều mô đun:

- Với \(0\le c_k\le C\), tích các mô đun đôi một nguyên tố cùng nhau phải lớn hơn \(C\).
- Với \(|c_k|\le C\), tích đó phải lớn hơn \(2C\) để xác định duy nhất đại diện có dấu.

**Chỉ có tích mô đun lớn hơn \(q\) chưa đủ** để suy ra kết quả modulo \(q\) từ một hệ số nguyên không có chặn phù hợp. Việc ghép CRT và tránh tràn khi ghép là một phần thuật toán riêng, không có sẵn trong đoạn mã một mô đun ở trên.

## 11. Tự tạo ca kiểm thử trước khi nộp

Đừng chỉ dùng ví dụ của đề. Hãy kiểm tra riêng phần biến đổi và phần tích chập.

### 11.1. Tính chất thuận rồi nghịch

Với một mảng phần dư chuẩn hóa có độ dài hợp lệ:

~~~text
b = a
transform(b, false)
transform(b, true)
assert(b == a)
~~~

Phép kiểm tra này dễ phát hiện thiếu nhân \(L^{-1}\), căn nghịch đảo sai hoặc hoán vị đảo bit sai. Tuy nhiên, nó không thay thế kiểm tra tích chập: hai hàm thuận/nghịch tương thích nhưng dùng sai ý nghĩa vẫn có thể vượt qua phép kiểm tra này.

### 11.2. Các ca có đáp án dễ biết

| Mục tiêu kiểm tra | \(a\) | \(b\) | Kết quả |
|---|---|---|---|
| Độ dài 1 | \([5]\) | \([7]\) | \([35]\) |
| Phần tử đơn vị | \([1]\) | \([2,0,4]\) | \([2,0,4]\) |
| Toàn số 0 | \([0,0]\) | \([8,9]\) | \([0,0,0]\) |
| Kiểm tra cuộn vòng | \([1,2]\) | \([3,4]\) | \([3,10,8]\) |
| Giá trị sát mô đun | \([p-1]\) | \([p-1]\) | \([1]\) |
| Dãy nhiều số 1 | \([1,1,1]\) | \([1,1]\) | \([1,2,2,1]\) |

Ngoài ra, thử \(\text{need}=2^k\) và \(\text{need}=2^k+1\). Trường hợp thứ hai khiến độ dài biến đổi tăng gấp đôi, rất dễ bộc lộ lỗi chọn kích thước hoặc vượt bộ nhớ.

### 11.3. Đối chiếu với lời giải chậm

Với \(n,m\) ngẫu nhiên từ 1 đến khoảng 30:

1. Tạo hệ số nhỏ, hệ số âm và các phần dư gần \(p-1\).
2. Tính tích chập bằng hai vòng lặp.
3. Chuẩn hóa modulo sau mỗi lần cộng trong lời giải chậm để tránh cộng dồn gây tràn.
4. So sánh tất cả \(n+m-1\) vị trí với NTT.
5. Lưu lại hạt giống ngẫu nhiên hoặc dữ liệu đầu vào của ca sai.

Cách này phù hợp để tìm lỗi cài đặt. Nó không thay cho việc chứng minh độ dài và mô đun phù hợp với ràng buộc lớn.

## 12. Đọc kết quả từ hệ thống chấm

| Kết quả chấm | Kiểm tra có trọng tâm |
|---|---|
| Wrong Answer ngay trên ca nhỏ | Thứ tự hệ số, căn thuận/nghịch, nhân \(L^{-1}\), phép trừ âm |
| Wrong Answer khi kích thước tăng | \(L\ge n+m-1\), \(L\mid p-1\), giới hạn \(2^{23}\) |
| Wrong Answer với hệ số lớn | Nâng kiểu trước phép nhân, nhầm phần dư với số nguyên, hệ số âm |
| Time Limit Exceeded | Kích thước sau làm tròn, số lần gọi NTT, bản sao thừa, thời gian đọc ghi |
| Memory Limit Exceeded | Hai mảng dài \(L\), bản sao đầu vào, bảng căn/đảo bit nếu có |
| Runtime Error | Truy cập vượt mảng, độ dài không hợp lệ, cấp phát thất bại, ngoại lệ chưa xử lý |

Đây là danh sách hướng điều tra, không phải kết luận chỉ từ nhãn chấm. Chẳng hạn, Wrong Answer ở ca lớn có thể do tràn số chứ không nhất thiết do căn biến đổi. Hãy tạo một ca nhỏ tái hiện được lỗi và đối chiếu với phép nhân trực tiếp.

## 13. Bài tập tự đối chiếu

### Đề bài

1. Với mô đun \(998244353\), hai dãy dài 6 và 5 cần độ dài biến đổi nào? Có hợp lệ không?
2. Với mô đun 17 và cài đặt radix-2, hai dãy dài 9 và 9 có nhân bằng một phép tích chập NTT như trên được không?
3. Một chương trình chọn \(L=\max(n,m)\), sau đó làm tròn lên lũy thừa của 2. Tìm một đầu vào nhỏ khiến kết quả sai.
4. Nếu \(n=m=1000\), hệ số không âm không vượt 1000, có thể bảo đảm khôi phục hệ số nguyên chính xác bằng một NTT modulo \(998244353\) không?
5. Vì sao thay mô đun thành \(1000000007\) nhưng giữ nguyên phần còn lại của mã không đúng?

### Gợi ý và đáp án

1. Cần \(6+5-1=10\) hệ số; chọn \(L=16\). Vì \(16\mid998244352\), độ dài hợp lệ.
2. Cần 17 hệ số, nên \(L=32\), trong khi modulo 17 chỉ hỗ trợ radix-2 đến 16. Không thực hiện được bằng một phép tích chập với cấu hình này.
3. \(a=[1,2]\), \(b=[3,4]\) khiến chương trình chọn \(L=2\), nhưng phải chọn \(L=4\). Hệ số bậc 2 bị cuộn vào vị trí 0.
4. Chặn trên là \(1000\cdot1000\cdot1000=10^9>998244353\), nên không thể bảo đảm. Nếu tất cả hệ số bằng 1000, hệ số giữa thực sự đạt \(10^9\), vượt mô đun.
5. \(1000000007-1\) chỉ có một thừa số 2. Không có căn đúng cấp cho các độ dài radix-2 từ 4 trở lên; thay hằng số không sửa được điều kiện toán học này.

## 14. Checklist trước khi nộp

- [ ] Đã xác định đề cần phần dư modulo nào hay cần số nguyên chính xác.
- [ ] Mô đun nguyên tố và căn nguyên thủy khớp với cài đặt.
- [ ] \(L\) là lũy thừa của 2, \(L\ge n+m-1\) và \(L\mid p-1\).
- [ ] Hai mảng được thêm số 0 đến đúng cùng độ dài \(L\).
- [ ] Hệ số được chuẩn hóa; phép nhân được nâng kiểu trước khi thực hiện.
- [ ] Biến đổi nghịch dùng căn nghịch đảo và nhân mọi hệ số với \(L^{-1}\).
- [ ] Chỉ in đúng \(n+m-1\) hệ số, theo thứ tự bậc tăng dần.
- [ ] Đã tính bộ nhớ và thời gian theo \(L\) sau làm tròn, không chỉ theo \(n,m\).
- [ ] Đã thử ca độ dài 1, ca sát ranh giới lũy thừa 2 và đối chiếu ngẫu nhiên với lời giải chậm.

Điểm cốt lõi: **đủ chỗ cho tích đa thức, có đúng căn trong mô đun, và không nhầm phần dư với giá trị nguyên**. Khi ba điều này được kiểm tra từ ràng buộc, NTT trở thành một công cụ đáng tin cậy thay vì một đoạn mã chỉ đúng ở một số ca.
