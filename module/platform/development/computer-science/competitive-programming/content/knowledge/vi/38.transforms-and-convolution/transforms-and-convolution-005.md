# Áp dụng tích chập trong đếm, so khớp và tổng hợp phân bố

Trong lập trình thi đấu, phép tích chập thường xuất hiện dưới một đề bài không nhắc đến đa thức: trả lời nhiều truy vấn tổng của hai phần tử, tìm mọi vị trí khớp của mẫu, hoặc đếm số cách tạo ra từng tổng điểm. Phần khó nhất không phải gọi FFT/NTT, mà là xác định **mỗi hệ số đầu ra đang đếm cái gì**.

Bài này tập trung vào ba phép mô hình hóa ấy, cách giữ kết quả đếm chính xác và một cài đặt C++17 có thể dùng trực tiếp. Không giả định đã có sẵn thư viện biến đổi.

## 1. Công thức chung và cách đọc chỉ số

Cho hai dãy có độ dài lần lượt là `a` và `b`. Tích chập tuyến tính của chúng là dãy `C` dài `a+b-1`:

\[
C[k]=\sum_{\substack{0\le i<a\\0\le j<b\\i+j=k}} A[i]B[j].
\]

Có thể xem `A[i]`, `B[j]` là trọng số đặt ở các chỉ số. Từng cặp chỉ số đóng góp tích trọng số vào ô có chỉ số bằng tổng của chúng.

Ví dụ:

\[
[1,2]*[3,4]=[3,10,8].
\]

Hệ số giữa bằng `1·4 + 2·3 = 10`, chứ không phải tích hai phần tử cùng vị trí. Cũng có thể viết thành phép nhân đa thức:

\[
(1+2x)(3+4x)=3+10x+8x^2.
\]

Ba cách dùng chính:

| Câu hỏi gốc | Ý nghĩa của chỉ số | Ý nghĩa của hệ số |
|---|---|---|
| Có bao nhiêu cặp có tổng bằng `s`? | Giá trị phần tử | Tần suất xuất hiện |
| Mẫu khớp ở những độ dịch nào? | Vị trí trong chuỗi | Chỉ báo ký tự; phải đảo mẫu |
| Có bao nhiêu cách đạt tổng điểm `s`? | Điểm hoặc tổng con | Số cách hay xác suất |

Nếu chưa viết được công thức nối đáp án với `C[k]`, chưa nên cài phép biến đổi.

### Tích chập tuyến tính, không phải tuần hoàn

FFT/NTT độ dài `N` trực tiếp thực hiện tích chập theo chỉ số modulo `N`. Muốn nhận tích chập tuyến tính, phải thêm các số 0 sao cho:

\[
N\ge a+b-1,
\]

và thường chọn `N` là lũy thừa của 2 nhỏ nhất thỏa điều kiện này.

Nếu chọn `N=2` cho ví dụ `[1,2]*[3,4]`, hệ số bậc 2 bị cuộn về bậc 0, cho `[11,10]` thay vì `[3,10,8]`. Đây là lỗi có thể vượt qua những ca mẫu quá đơn giản.

## 2. Đếm cặp theo tổng bằng mảng tần suất

### 2.1. Hai danh sách độc lập

Cho hai danh sách `X` và `Y`, mỗi giá trị thuộc `[0,M]`. Đặt:

\[
F[v]=\#\{i:X_i=v\},\qquad
G[v]=\#\{j:Y_j=v\}.
\]

Khi đó:

\[
(F*G)[s]
=\sum_v F[v]G[s-v]
=\#\{(i,j):X_i+Y_j=s\}.
\]

Một cặp giá trị `v` và `s-v` tạo ra `F[v]G[s-v]` cặp **vị trí**, nên các giá trị trùng nhau vẫn được đếm đầy đủ. Chọn một vị trí trong mỗi danh sách đã phân biệt vai trò hai phía; không chia kết quả cho 2.

Ví dụ:

- `X=[0,1,1]`, nên `F=[1,2]`.
- `Y=[1,2]`, nên `G=[0,1,1]`.
- `F*G=[0,1,3,2]`.

Có 3 cặp có tổng 2: phần tử 0 của `X` ghép với 2, và từng bản sao của 1 trong `X` ghép với 1.

**Khi nào đáng dùng?**

- Duyệt mọi cặp tốn `O(|X||Y|)`.
- Với một tổng mục tiêu duy nhất, dùng bảng tần suất hoặc hai con trỏ có thể đơn giản và nhanh hơn.
- Nếu cần phân bố của mọi tổng hoặc có rất nhiều truy vấn tổng, một lần tích chập cho phép trả lời mỗi truy vấn trong `O(1)`.
- Kích thước phép biến đổi phụ thuộc vào **miền giá trị**, không chỉ số phần tử. Một nghìn giá trị trải tới `10^9` không phù hợp với cách lập mảng tần suất đặc này.

Không được nén tọa độ bằng thứ hạng rồi cộng thứ hạng: nhìn chung thứ hạng không bảo toàn phép cộng. Tịnh tiến bằng một hằng số thì có bảo toàn, với một độ lệch chỉ số tính được.

### 2.2. Giá trị âm và độ lệch

Giả sử `X_i∈[L_X,R_X]`, `Y_j∈[L_Y,R_Y]`. Lưu:

\[
F[X_i-L_X]++,\qquad G[Y_j-L_Y]++.
\]

Sau tích chập, ô `k` ứng với tổng thật:

\[
s=k+L_X+L_Y.
\]

Vì thế truy vấn `s` phải đọc ô `s-L_X-L_Y`. Ngoài miền `[L_X+L_Y,R_X+R_Y]`, đáp án bằng 0.

Quy tắc tổng quát: **độ lệch gốc của hai phân bố được cộng lại**, giống như giá trị mà chúng biểu diễn.

### 2.3. Hai phần tử từ cùng một danh sách

Nếu dùng `F*F`, kết quả ban đầu đếm cặp có thứ tự `(i,j)` và cho phép `i=j`. Với bài yêu cầu `i<j`:

\[
U[s]=\frac{C[s]-D[s]}{2},
\]

trong đó:

\[
D[s]=
\begin{cases}
F[s/2],&s\text{ chẵn và }s/2\text{ nằm trong miền},\\
0,&\text{các trường hợp khác}.
\end{cases}
\]

Phải trừ `F[s/2]`, không phải `F[s/2]^2`: có đúng một cặp tự ghép `(i,i)` cho mỗi vị trí mang giá trị `s/2`. Sau đó mỗi cặp hai vị trí khác nhau đã được đếm hai lần, nên mới chia 2.

Ví dụ `X=[1,1,3]`:

| Tổng | `C[s]` từ `F*F` | Số tự ghép `D[s]` | Số cặp `i<j` |
|---|---:|---:|---:|
| 2 | 4 | 2 | 1 |
| 4 | 4 | 0 | 2 |
| 6 | 1 | 1 | 0 |

Công thức chia nguyên trên dùng cho **số đếm nguyên đã khôi phục chính xác**. Nếu đề yêu cầu kết quả modulo một số nguyên tố lẻ, phép chia 2 phải dùng nghịch đảo modular của 2; không chia nguyên đại diện phần dư.

### 2.4. Đếm hiệu cũng là tích chập sau khi đảo

Với giá trị thuộc `[0,M]`, muốn đếm `X_i-Y_j=d`, đặt:

\[
G_{\mathrm{rev}}[M-y]=G[y].
\]

Một cặp `x,y` đóng góp vào chỉ số:

\[
x+(M-y)=M+(x-y).
\]

Do đó:

\[
\#\{(i,j):X_i-Y_j=d\}
=(F*G_{\mathrm{rev}})[M+d].
\]

Đây cũng là ý tưởng đứng sau so khớp chuỗi: biến quan hệ chênh lệch vị trí thành quan hệ tổng chỉ số bằng cách đảo một phía.

## 3. Một lời giải C++17 hoàn chỉnh cho truy vấn tổng

### Đề thực hành

Cho hai danh sách `X`, `Y` và `q` truy vấn. Với mỗi số nguyên `s`, in số cặp vị trí `(i,j)` sao cho `X_i+Y_j=s`.

Ràng buộc của lời giải dưới đây:

- `1≤n,m≤20 000`; `1≤q≤200 000`.
- `-100 000≤X_i,Y_j≤100 000`.
- Mỗi tổng truy vấn đọc được trong kiểu `long long`.
- Cần số đếm nguyên chính xác, không phải số đếm modulo.

Định dạng: dòng đầu chứa `n m q`; hai dòng sau chứa hai danh sách; tiếp theo là `q` tổng cần hỏi.

Ví dụ:

~~~text
4 3 7
-1 0 0 2
-1 1 2
-2
-1
0
1
2
4
5
~~~

Kết quả:

~~~text
1
2
1
4
2
1
0
~~~

### Vì sao NTT một modulo đã đủ ở đây?

Dùng số nguyên tố `P=998244353` và căn nguyên thủy `3`. Modulo này hỗ trợ NTT với độ dài lũy thừa của 2 tới `2^23`.

Hai mảng tần suất dài `200001` cần kết quả dài `400001`, nên `N=524288` là đủ. Mỗi hệ số là một số đếm không âm và không vượt quá:

\[
nm\le 400\,000\,000<P.
\]

Vì vậy phần dư NTT của mỗi hệ số cũng chính là giá trị nguyên thật. Điều kiện này là một phần của chứng minh tính đúng, không phải chi tiết tối ưu.

### Cài đặt

~~~cpp
#include <bits/stdc++.h>
using namespace std;

namespace NTT {
    constexpr int MOD = 998244353;
    constexpr int ROOT = 3;
    constexpr int MAX_N = 1 << 23;

    int power(int a, int e) {
        int result = 1;
        while (e > 0) {
            if (e & 1)
                result = int(1LL * result * a % MOD);
            a = int(1LL * a * a % MOD);
            e >>= 1;
        }
        return result;
    }

    // a.size() la luy thua cua 2, khong vuot qua MAX_N.
    // Cac phan tu dau vao thuoc [0, MOD).
    void transform(vector<int>& a, bool inverse) {
        int n = int(a.size());

        for (int i = 1, j = 0; i < n; ++i) {
            int bit = n >> 1;
            for (; j & bit; bit >>= 1)
                j ^= bit;
            j ^= bit;
            if (i < j)
                swap(a[i], a[j]);
        }

        for (int len = 2; len <= n; len <<= 1) {
            int stepRoot = power(ROOT, (MOD - 1) / len);
            if (inverse)
                stepRoot = power(stepRoot, MOD - 2);

            for (int start = 0; start < n; start += len) {
                int w = 1;
                for (int j = 0; j < len / 2; ++j) {
                    int u = a[start + j];
                    int v = int(1LL * a[start + j + len / 2]
                                * w % MOD);

                    int plus = u + v;
                    if (plus >= MOD) plus -= MOD;
                    int minus = u - v;
                    if (minus < 0) minus += MOD;

                    a[start + j] = plus;
                    a[start + j + len / 2] = minus;
                    w = int(1LL * w * stepRoot % MOD);
                }
            }
        }

        if (inverse) {
            int invN = power(n, MOD - 2);
            for (int& x : a)
                x = int(1LL * x * invN % MOD);
        }
    }

    vector<int> convolution(vector<int> a, vector<int> b) {
        if (a.empty() || b.empty()) return {};
        int need = int(a.size() + b.size() - 1);
        if (need > MAX_N)
            throw length_error("NTT length exceeds supported limit");

        int n = 1;
        while (n < need) n <<= 1;
        a.resize(n);
        b.resize(n);

        transform(a, false);
        transform(b, false);
        for (int i = 0; i < n; ++i)
            a[i] = int(1LL * a[i] * b[i] % MOD);
        transform(a, true);
        a.resize(need);
        return a;
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;

    constexpr int SHIFT = 100000;
    constexpr int WIDTH = 2 * SHIFT + 1;
    vector<int> f(WIDTH, 0), g(WIDTH, 0);

    for (int i = 0, x; i < n; ++i) {
        cin >> x;
        ++f[x + SHIFT];
    }
    for (int j = 0, y; j < m; ++j) {
        cin >> y;
        ++g[y + SHIFT];
    }

    auto countBySum = NTT::convolution(move(f), move(g));

    while (q--) {
        long long s;
        cin >> s;

        // Kiem tra truoc khi cong SHIFT de tranh tran o truy van rat lon.
        if (s < -2LL * SHIFT || s > 2LL * SHIFT) {
            cout << 0 << '\n';
        } else {
            int index = int(s + 2LL * SHIFT);
            cout << countBySum[index] << '\n';
        }
    }
}
~~~

### Lập luận tính đúng

1. `f[x+SHIFT]` là số vị trí mang giá trị `x`; `g` có ý nghĩa tương tự.
2. Cặp giá trị `x,y` đóng góp đúng `f[x+SHIFT]g[y+SHIFT]` cặp vị trí vào hệ số `x+y+2SHIFT`.
3. Cộng các đóng góp ở hệ số `s+2SHIFT` cho đúng tất cả và chỉ các cặp có tổng `s`.
4. Thêm 0 đủ dài ngăn cuộn chỉ số. Chặn `nm<P` bảo đảm hệ số modulo không làm mất số đếm.
5. Tổng ngoài miền khả dĩ không có cặp nào.

Thời gian: `O(n+m+N log N+q)`. Bộ nhớ phụ: `O(N)`. Không lưu toàn bộ truy vấn nên `q` không làm tăng bộ nhớ theo tuyến tính.

Đây không phải hàm nhân số nguyên tùy ý: `NTT::convolution` trả **phần dư modulo P**. Kết luận “phần dư bằng số đếm thật” chỉ hợp lệ nhờ chặn riêng của đề thực hành.

## 4. So khớp mẫu bằng tương quan

Cho chuỗi văn bản `T` dài `n` và mẫu `P` dài `m`, với `1≤m≤n`. Ở độ dịch `k`, mẫu so với đoạn `T[k..k+m-1]`.

### 4.1. Mỗi ký tự là một kênh chỉ báo

Với mỗi ký tự `c`, tạo:

\[
A_c[i]=[T_i=c],\qquad
B_c[m-1-j]=[P_j=c].
\]

Ký hiệu `[điều kiện]` bằng 1 khi điều kiện đúng, bằng 0 khi sai. Chú ý `B_c` là chỉ báo của **mẫu đã đảo**.

Đặt `C_c=A_c*B_c`. Khi đọc hệ số `k+m-1`:

\[
\begin{aligned}
C_c[k+m-1]
&=\sum_{j=0}^{m-1} A_c[k+j]B_c[m-1-j]\\
&=\sum_{j=0}^{m-1}[T_{k+j}=c][P_j=c].
\end{aligned}
\]

Cộng trên bảng chữ cái:

\[
\operatorname{match}[k]
=\sum_c C_c[k+m-1]
=\#\{j:T_{k+j}=P_j\}.
\]

Từ đó:

- Khớp hoàn toàn khi `match[k]=m`.
- Khoảng cách Hamming là `m-match[k]`.
- Có nhiều nhất `h` vị trí sai khi `m-match[k]≤h`.

Với `T="ababa"` và `P="aba"`, số vị trí khớp tại các độ dịch 0, 1, 2 lần lượt là `3,0,3`. Đọc các hệ số 2, 3, 4, không đọc các hệ số 0, 1, 2.

### 4.2. Ký tự đại diện ở mẫu

Giả sử chỉ mẫu có ký tự `?`, khớp với bất kỳ ký tự thường nào. Không đưa `?` vào kênh nào. Đặt `K` là số ký tự không phải `?` trong mẫu.

Khi đó:

\[
\text{khớp tại }k\iff \operatorname{match}[k]=K.
\]

Nếu mẫu toàn `?` thì mọi độ dịch hợp lệ đều khớp. Nếu văn bản cũng có `?` và đề định nghĩa nó là đại diện, cần mô hình lại; không áp dụng nguyên xi công thức chỉ cho đại diện phía mẫu.

Đoạn mã dưới dùng lại namespace `NTT` ở trên. Đầu vào gồm chữ thường `a..z`, `?` chỉ xuất hiện ở mẫu và `m≤200000`. Mỗi hệ số theo kênh không vượt quá `m<P`, nên các hệ số lấy từ NTT là số đếm chính xác.

~~~cpp
vector<int> findMatches(const string& text, const string& pattern) {
    int n = int(text.size());
    int m = int(pattern.size());
    if (m == 0 || m > n) return {}; // Ham nay khong xu ly mau rong.

    int required = 0;
    for (char c : pattern)
        required += (c != '?');

    vector<int> hits(n - m + 1, 0);

    for (char c = 'a'; c <= 'z'; ++c) {
        if (pattern.find(c) == string::npos) continue;

        vector<int> a(n, 0), b(m, 0);
        for (int i = 0; i < n; ++i)
            a[i] = (text[i] == c);
        for (int j = 0; j < m; ++j)
            b[m - 1 - j] = (pattern[j] == c);

        auto conv = NTT::convolution(move(a), move(b));
        for (int k = 0; k + m <= n; ++k)
            hits[k] += conv[k + m - 1];
    }

    vector<int> answer;
    for (int k = 0; k + m <= n; ++k)
        if (hits[k] == required)
            answer.push_back(k);
    return answer; // Chi so bat dau 0-based.
}
~~~

Cần thêm điều kiện `n+m-1≤2^23` cho backend NTT đã cho. Hàm cố ý không có `main` riêng; có thể đặt sau namespace `NTT` để dùng trong bài chuỗi.

Nếu có `σ` ký tự khác nhau thật sự xuất hiện trong mẫu, độ phức tạp là `O(σN log N)`, với `N` là kích thước biến đổi sau thêm 0. Xử lý từng ký tự rồi bỏ kết quả trung gian giữ bộ nhớ ở `O(N)`, thay vì giữ đồng thời mọi kênh.

**Không phải bài so khớp nào cũng cần tích chập.** Với một mẫu khớp chính xác không có đại diện, KMP hoặc Z giải được trong `O(n+m)`. Tích chập có ích hơn khi cần số vị trí sai ở mọi độ dịch, ràng buộc theo ký tự, hoặc đại diện làm mất cấu trúc so khớp thông thường.

### 4.3. Vì sao không gán mã ký tự rồi nhân trực tiếp?

Tích `code(T_i)·code(P_j)` không phải chỉ báo bằng nhau. Tổng các tích có thể trùng nhau dù những vị trí khớp khác nhau, nên không thể so với một hằng số rồi kết luận mẫu khớp.

Một biến thể cho dãy số dùng:

\[
E[k]=\sum_{j=0}^{m-1}(T_{k+j}-P_j)^2.
\]

Khai triển cho một tích tương quan và các tổng bình phương; trong số nguyên thật, `E[k]=0` khi và chỉ khi mọi phần tử bằng nhau. Nhưng nếu chỉ tính `E[k] mod p`, một giá trị dương chia hết cho `p` cũng thành 0. Phải chặn `E` và khôi phục chính xác hoặc dùng thiết kế nhiều modulo phù hợp; không mặc định một lần kiểm tra bằng 0 modulo là chứng minh không có sai khác.

## 5. Tổng hợp phân bố: nhân các hàm sinh

### 5.1. Phân bố số cách

Giả sử một lựa chọn có thể tạo ra điểm `s` theo `A[s]` cách; một lựa chọn độc lập khác tạo điểm `t` theo `B[t]` cách. Mỗi cách của lựa chọn thứ nhất ghép được với mỗi cách của lựa chọn thứ hai, nên:

\[
C[u]=\sum_{s+t=u}A[s]B[t].
\]

`C[u]` là số cách đạt tổng `u`.

Ví dụ mỗi trong hai xúc xắc phân biệt có ba mặt ghi `1,2,3`. Hàm sinh của một xúc xắc là:

\[
D(x)=x+x^2+x^3.
\]

Hai xúc xắc cho:

\[
D(x)^2=x^2+2x^3+3x^4+2x^5+x^6.
\]

Có 3 kết quả cho tổng 4: `(1,3),(2,2),(3,1)`. Tổng mọi hệ số là 9, đúng bằng số kết quả đồng khả năng của hai xúc xắc.

Nếu chỉ muốn biết tổng nào đạt được, vẫn có thể tích chập chỉ báo rồi kiểm tra hệ số nguyên lớn hơn 0. Tuy nhiên, không kiểm tra “phần dư khác 0” thay cho “hệ số thật lớn hơn 0” khi hệ số có thể đạt hay vượt modulo.

### 5.2. Phân bố xác suất và tính độc lập

Nếu `A[s]=Pr(X=s)` và `B[t]=Pr(Y=t)`, với `X,Y` độc lập:

\[
Pr(X+Y=u)=\sum_s Pr(X=s)Pr(Y=u-s).
\]

Trong ví dụ xúc xắc trên, chia các hệ số cho 9 được các xác suất tổng.

Có hai hướng tính khác nhau:

- **Đếm chính xác trước:** dùng số cách và mẫu số thích hợp; số nguyên có thể rất lớn.
- **Tính xác suất gần đúng:** dùng số thực và FFT khi cần tăng tốc; phải xét sai số và độ chính xác đầu ra.

NTT tính toán trong trường hữu hạn không trực tiếp trả xác suất số thực. Nếu đề yêu cầu “xác suất modulo p”, chia cho tổng số kết quả bằng nghịch đảo modular chỉ khi mẫu số khả nghịch modulo `p`. Đó là một loại đáp án khác với xác suất thập phân.

Không có tính độc lập, hai phân bố biên không đủ để tìm phân bố tổng. Ví dụ `X` là một bit công bằng và `Y=X`. Tổng thật chỉ là 0 hoặc 2, mỗi giá trị xác suất `1/2`. Tích chập hai phân bố biên lại cho xác suất `1/2` ở tổng 1, một kết quả không thể xảy ra. Khi các lựa chọn phụ thuộc, cần phân bố đồng thời hoặc trạng thái DP giữ được thông tin phụ thuộc.

### 5.3. Ghép nhiều phân bố

Với `r` lựa chọn độc lập có đa thức `D_1,...,D_r`:

\[
D_{\mathrm{total}}(x)=\prod_{i=1}^{r}D_i(x).
\]

Hệ số của `x^s` là số cách đạt tổng `s`. Phép nhân đa thức có tính kết hợp nên có thể chọn thứ tự ghép để giảm thời gian.

- Các phân bố giống nhau: có thể dùng lũy thừa nhị phân của một đa thức.
- Các phân bố có độ dài tương đương: ghép theo cây cân bằng thường tránh việc liên tục nhân một đa thức đã rất dài với một đa thức nhỏ.
- Độ dài chênh lệch lớn: cân nhắc ghép các đa thức nhỏ trước, đồng thời dùng nhân thường khi một phía rất ngắn. Không mặc định mọi phép ghép NTT đều tốt hơn nhân thường.
- Tổng chi phí cần tính theo từng nút ghép: `Σ O(N_v log N_v)` cho các nút dùng NTT, không phải chỉ một lần `O(N log N)` cho toàn bài.

Với phân bố chứa giá trị âm, có thể lưu cặp `(base, coeff)`, trong đó `coeff[i]` ứng với giá trị `base+i`. Ghép hai phân bố sẽ cộng hai `base` và tích chập hai mảng hệ số.

### 5.4. Khi nào được cắt bậc?

Nếu mọi điểm đều không âm và chỉ hỏi các tổng `0..S`, sau mỗi phép nhân có thể bỏ các hệ số bậc lớn hơn `S`. Các hạng đã vượt `S` không thể quay về miền cần hỏi trong những lần ghép sau.

Tuy vậy:

1. Khi dùng NTT thông thường, vẫn phải thêm 0 đủ cho tích tuyến tính của **hai mảng đầu vào đang có**, rồi mới cắt kết quả. Chỉ chọn `N≥S+1` có thể gây cuộn hệ số cao về hệ số thấp.
2. Nếu có điểm âm, không được bỏ tổng trung gian chỉ vì nó lớn hơn mục tiêu: tổng 10 vẫn có thể ghép với -9 để đạt 1.
3. Khi dùng độ lệch, chỉ số đa thức không còn là tổng thật; phải xét ý nghĩa `base+i` trước khi quyết định bỏ gì.

## 6. Chọn công cụ và giữ kết quả đúng

### 6.1. Đếm nguyên không đồng nghĩa đếm modulo

Nếu đề hỏi số đếm chính xác, NTT một modulo chỉ đủ khi đã chứng minh mọi hệ số thật nằm trong miền có thể khôi phục duy nhất.

Các chặn thường dùng:

- Hai danh sách: hệ số tối đa không vượt `nm`.
- Mỗi kênh so khớp: hệ số tối đa không vượt số vị trí mẫu có ký tự đó, nên cũng không vượt `m`.
- Ghép phân bố số cách: hệ số tối đa không vượt tích tổng các hệ số đầu vào, nhưng chặn này có thể tăng rất nhanh.

Khi một modulo không đủ, các phương án gồm:

- Nhiều modulo NTT và định lý số dư Trung Hoa (CRT), với tích các modulo **lớn hơn chặn hệ số không âm**.
- Với hệ số có dấu và trị tuyệt đối không vượt `B`, tích modulo lớn hơn `2B` cho phép khôi phục đại diện có dấu duy nhất.
- FFT số thực kèm phân tích sai số, chia hệ số nếu cần. Không xem thao tác làm tròn là bảo đảm đúng với mọi độ lớn.
- Đổi thuật toán nếu miền nhỏ theo một chiều khác, chẳng hạn DP theo tổng mục tiêu.

Mỗi modulo dùng trong CRT phải hỗ trợ độ dài biến đổi cần thiết. Bước CRT và các tích trung gian cũng có thể tràn `long long`, ngay cả khi kết quả cuối vừa kiểu này; cần kiểu rộng hoặc phép nhân modular phù hợp.

### 6.2. Chọn thuật toán theo ràng buộc

| Tình huống | Hướng nên xét trước |
|---|---|
| Hai mảng hệ số rất ngắn | Nhân thường `O(ab)` |
| Một tổng mục tiêu của hai danh sách | Tần suất, băm hoặc hai con trỏ |
| Nhiều tổng trên miền giá trị đủ hẹp | Tích chập tần suất |
| Khớp chính xác một mẫu thường | KMP/Z |
| Số sai khác theo mọi độ dịch, bảng chữ cái nhỏ | Tương quan nhiều kênh |
| Nhiều lựa chọn, tổng mục tiêu nhỏ | DP, có thể không cần biến đổi |
| Phân bố dày, bậc lớn | Nhân đa thức nhanh và chọn thứ tự ghép |

“Dùng FFT/NTT” chưa phải phân tích độ phức tạp. Cần ghi rõ độ dài thật sau thêm 0, số kênh, số phép ghép, giới hạn modulo và bộ nhớ của các bộ đệm.

## 7. Tự tạo kiểm thử trước khi nộp

### Kiểm tra bằng lời giải chậm

Với dữ liệu nhỏ, tính trực tiếp:

~~~text
C = mang 0 dai a+b-1
for i = 0..a-1:
    for j = 0..b-1:
        C[i+j] += A[i]*B[j]
~~~

So từng hệ số với tích chập nhanh; nếu backend trả modulo, so với `C[k] mod P`. Riêng lời giải đếm chính xác phải kiểm tra thêm rằng chặn hệ số đủ nhỏ hoặc bước khôi phục số nguyên đúng.

Cho bài so khớp, duyệt từng độ dịch và từng ký tự. Cho bài phân bố nhỏ, liệt kê mọi bộ lựa chọn. Sinh nhiều ca ngẫu nhiên nhỏ thường tìm ra lỗi đảo mẫu và lệch chỉ số nhanh hơn chỉ chạy một ca lớn.

### Các ca bắt buộc

| Ca | Lỗi dễ phát hiện |
|---|---|
| Một phần tử mỗi phía | Bậc 0, độ dài biến đổi 1 |
| Mọi giá trị bằng nhau | Trùng lặp, tự ghép, tràn hoặc cuộn modulo |
| Giá trị nhỏ nhất và lớn nhất | Thiếu một ô ở cuối kết quả, sai độ lệch |
| Tổng truy vấn ngoài miền | Truy cập vượt mảng |
| Mẫu dài 1, mẫu dài bằng văn bản | Biên độ dịch |
| Mẫu toàn `?` | Nhầm ngưỡng từ `K` thành `m` |
| Khớp chỉ ở độ dịch cuối | Đọc sai `k+m-1` hoặc bỏ sót biên |
| Độ dài kết quả vừa vượt một lũy thừa 2 | Thêm 0 thiếu |
| `X=[1,1,3]`, đếm `i<j` | Trừ sai số tự ghép |
| Các biến ngẫu nhiên phụ thuộc | Dùng sai giả định tích chập phân bố |

### Bất biến để tự đối chiếu

Trong số nguyên chính xác:

\[
\sum_k (A*B)[k]
=\left(\sum_i A[i]\right)\left(\sum_j B[j]\right).
\]

Suy ra:

- Phân bố tổng của hai danh sách có tổng hệ số bằng `nm`.
- Phân bố tổng xác suất độc lập có tổng xấp xỉ 1 nếu tính bằng số thực.
- Số ký tự khớp ở mỗi độ dịch luôn thuộc `[0,K]` khi chỉ mẫu có đại diện.

Nếu nhận WA, kiểm tra định nghĩa hệ số, đảo mảng, độ lệch, tự ghép và giới hạn hệ số trước. Nếu nhận TLE, tính lại số lần biến đổi và kích thước miền. Nếu nhận MLE, kiểm tra có giữ cả 26 kênh hoặc sao chép quá nhiều bộ đệm hay không.

## 8. Bài tập tự luyện

### Đề bài

1. Cho `X=[-1,-1,2]` và `Y=[0,3]`. Lập toàn bộ phân bố tổng của một phần tử từ mỗi danh sách.
2. Với `T="ababa"` và `P="a?a"`, tìm mọi vị trí bắt đầu khớp, đánh số từ 0.
3. Có ba lựa chọn độc lập và phân biệt; mỗi lựa chọn cho điểm 0 hoặc 1, mỗi điểm theo đúng một cách. Viết phân bố tổng, số cách đạt tổng 2 và tổng số kết quả.
4. Một danh sách dài `50000` chứa toàn số 0. Có thể dùng một lần NTT modulo `998244353` rồi đọc trực tiếp để nhận số cặp có thứ tự, cho phép tự ghép, có tổng 0 hay không?

### Tự đối chiếu

1. Tổng -1 có 2 cách, tổng 2 có 3 cách, tổng 5 có 1 cách; các tổng khác có 0 cách. Tổng hệ số bằng `3·2=6`.
2. `K=2`; các vị trí khớp là 0 và 2. Độ dịch 1 có hai ký tự bắt buộc đều sai.
3. `(1+x)^3=1+3x+3x^2+x^3`. Tổng 2 có 3 cách; toàn bộ có 8 kết quả.
4. Không. Hệ số thật là `50000^2=2500000000`, vượt modulo. NTT chỉ trả phần dư; cần khôi phục nguyên với đủ thông tin hoặc dùng trực tiếp công thức vì đây là ca đặc biệt.

## Kết luận

Hãy bắt đầu từ một câu rõ ràng: **hệ số `k` biểu diễn đáp án nào?** Sau đó mới chọn backend.

- Đếm tổng: nhân các tần suất và sửa lại quy ước cặp nếu cần.
- So khớp: đảo mẫu để đổi chênh lệch vị trí thành tổng chỉ số.
- Tổng hợp phân bố: nhân các hàm sinh khi các lựa chọn ghép độc lập.

Cuối cùng, chứng minh cả độ dài thêm 0 và khả năng khôi phục hệ số. Một phép biến đổi đúng nhưng đọc sai chỉ số hoặc nhầm phần dư thành số đếm thật vẫn là một lời giải sai.
