# Kiểm thử padding, chỉ số đầu ra và chuẩn hóa kết quả

Một lời giải dùng FFT hoặc NTT có thể chạy đúng độ phức tạp nhưng vẫn nhận Wrong Answer vì ba chi tiết rất nhỏ: đệm thiếu số 0, đọc nhầm hệ số hoặc chuẩn hóa sai sau biến đổi ngược. Bài này xây dựng cách kiểm thử ba lớp đó trong lập trình thi đấu, trước khi tối ưu thời gian và bộ nhớ.

Trọng tâm là **tích chập tuyến tính của hai dãy hữu hạn** bằng FFT/NTT radix-2. Tích chập vòng sẽ được dùng để giải thích lỗi padding. Các phép biến đổi XOR/AND/OR có quy tắc miền chỉ số khác, không được áp dụng máy móc công thức độ dài của bài này.

## 1. Chốt hợp đồng đầu vào và đầu ra trước khi kiểm thử

Cho hai dãy đánh chỉ số từ 0:

- `a` có `m` phần tử.
- `b` có `n` phần tử.

Tích chập tuyến tính là:

\[
c_k=\sum_{\substack{0\le i<m\\0\le j<n\\i+j=k}}a_i b_j.
\]

Khi cả hai dãy không rỗng, độ dài logic của kết quả là:

\[
L=m+n-1,\qquad 0\le k\le m+n-2.
\]

Bài này dùng hợp đồng sau:

1. Nếu một đầu vào rỗng, kết quả là dãy rỗng.
2. Nếu hai đầu vào không rỗng, trả về **đúng `L` phần tử**, kể cả các hệ số cuối bằng 0.
3. Tích chập số nguyên trả về hệ số có dấu, không tự lấy modulo.
4. Tích chập modulo `p` trả về các đại diện chuẩn trong đoạn `[0,p)`.
5. Đầu vào không bị sửa, trừ khi API công khai cho phép thao tác tại chỗ.

Một thư viện có thể chọn hợp đồng khác, chẳng hạn loại các số 0 cuối. Điều quan trọng là thống nhất hợp đồng trước, rồi có lớp chuyển đổi rõ ràng khi đưa vào lời giải. Không sửa bộ kiểm thử để âm thầm chấp nhận một định dạng sai với phần còn lại của chương trình.

### Ví dụ mốc

Với:

\[
a=[1,2,3],\qquad b=[4,5,6],
\]

ta có:

\[
c=[4,13,28,27,18].
\]

Chẳng hạn:

\[
c_2=1\cdot6+2\cdot5+3\cdot4=28.
\]

Đây là một ví dụ đủ nhỏ để tính tay và đủ dài để lộ nhiều lỗi chỉ số. Tuy nhiên, không nên chỉ dùng một ví dụ “đẹp” toàn số dương.

## 2. Padding: phân biệt độ dài logic và độ dài biến đổi

Với FFT/NTT radix-2, chọn:

\[
N=2^{\lceil\log_2 L\rceil}.
\]

Nói cách khác, `N` là lũy thừa của 2 nhỏ nhất thỏa `N >= L`. Đệm `a` và `b` bằng 0 đến cùng độ dài `N`. Sau biến đổi ngược, chỉ lấy các vị trí `0..L-1` làm kết quả.

Có hai độ dài không được nhầm:

| Đại lượng | Ý nghĩa | Ví dụ `m=n=3` |
|---|---|---:|
| `L = m+n-1` | Số hệ số cần trả về | 5 |
| `N` | Số phần tử của mỗi biến đổi | 8 |

Đệm đến `N` không có nghĩa là trả về `N` hệ số. Ngược lại, việc chỉ cần `L` hệ số không có nghĩa có thể chạy biến đổi radix-2 trực tiếp ở độ dài `L`.

### 2.1. Vì sao thiếu padding gây cuộn chỉ số?

Biến đổi độ dài `N` nhân đa thức theo quan hệ:

\[
x^N=1.
\]

Vì vậy, phép nhân trong miền biến đổi tạo ra tích chập **vòng**:

\[
d_r=\sum_{\substack{0\le k<L\\k\equiv r\pmod N}}c_k,
\qquad 0\le r<N.
\]

Các hệ số có chỉ số cách nhau một bội của `N` bị cộng vào nhau.

Với ví dụ `[1,2,3] * [4,5,6]`, nếu chỉ dùng `N=4`:

\[
d=[4+18,13,28,27]=[22,13,28,27].
\]

Hệ số `c_4` quay về vị trí 0. Đây không phải lỗi làm tròn và cũng không sửa được bằng cách cắt bớt đầu ra.

Một ca bắt lỗi rõ hơn:

\[
[0,0,1]*[0,0,1]=[0,0,0,0,1].
\]

Nếu dùng `N=4`, số 1 xuất hiện ở vị trí 0 thay vì vị trí 4. Ca chỉ có một tích khác 0 này giúp tách lỗi padding khỏi các lỗi cộng dồn khác.

### 2.2. Các ca nằm sát biên lũy thừa của 2

Phải thử cả hai phía của một ngưỡng:

| `m` | `n` | `L` | `N` đúng | Mục đích |
|---:|---:|---:|---:|---|
| 1 | 1 | 1 | 1 | Ca nhỏ nhất |
| 2 | 2 | 3 | 4 | Bắt cuộn hệ số cuối |
| 5 | 4 | 8 | 8 | Độ dài vừa khít |
| 5 | 5 | 9 | 16 | Vượt ngưỡng đúng một hệ số |
| 9 | 1 | 9 | 16 | Hai đầu vào lệch độ dài |

Với trường hợp vừa khít `L=8`, dùng `N=16` vẫn đúng kết quả nhưng tốn thêm tài nguyên. Một vòng lặp `while (N <= L)` thay vì `while (N < L)` có thể làm lời giải vượt giới hạn thời gian hoặc bộ nhớ ở ca lớn.

Ngoài việc đối chiếu kết quả, nên ghi nhận `N` thực tế trong chế độ debug để phát hiện cấp phát dư.

### 2.3. Kiểm tra vùng đệm được xóa sạch

Nếu tái sử dụng bộ nhớ giữa nhiều truy vấn, phải bảo đảm mọi vị trí ngoài dữ liệu thật đều trở về 0.

Một bài kiểm thử trạng thái hữu ích là gọi liên tiếp trên cùng đối tượng hoặc bộ đệm:

1. Một tích chập có nhiều hệ số khác 0.
2. Một tích chập nhỏ toàn số 0.
3. Một tích chập chỉ có hệ số đầu khác 0.
4. Một tích chập lớn trở lại.

Mỗi kết quả phải giống kết quả khi chạy riêng. Lỗi chỉ xuất hiện từ truy vấn thứ hai thường liên quan đến dữ liệu cũ, độ dài cũ hoặc bảng căn đơn vị dùng sai kích thước.

Ở dữ liệu sát giới hạn, kiểm tra thêm phép tính `m+n-1` và thao tác nhân đôi `N` không tràn kiểu số. Trường hợp rỗng phải được xử lý trước để tránh `m+n-1` bị tràn dưới khi dùng kiểu không dấu.

## 3. Chỉ số đầu ra: luôn viết phương trình ánh xạ

Tích chập trả về hệ số đa thức. Ý nghĩa của hệ số trong đề bài do cách mã hóa đầu vào quyết định.

### 3.1. Tần suất tổng hai giá trị

Giả sử:

- `a[i]` đếm số phần tử có giá trị `i`.
- `b[j]` đếm số phần tử có giá trị `j`.

Khi đó:

\[
c[s]=\sum_{i+j=s}a[i]b[j]
\]

đếm số cặp có tổng bằng `s`, với một phần tử lấy từ mỗi dãy.

Nếu giá trị có thể âm, thường lưu:

\[
a[v-\alpha]=\operatorname{freq}_A(v),\qquad
b[w-\beta]=\operatorname{freq}_B(w).
\]

Khi đó:

\[
k=(v-\alpha)+(w-\beta)=s-(\alpha+\beta).
\]

Vì vậy, số cặp có tổng `s` nằm tại:

\[
c[s-(\alpha+\beta)].
\]

**Ví dụ:** miền giá trị của dãy thứ nhất bắt đầu ở `-2`, dãy thứ hai bắt đầu ở `-1`. Tổng `-3` nằm ở `c[0]`, không phải `c[-3]` và cũng không phải `c[3]`.

Một ca kiểm thử tốt chỉ đặt một giá trị ở mỗi dãy. Nếu hai giá trị là `-2` và `3`, hệ số duy nhất khác 0 phải ánh xạ về tổng `1`.

Nếu hai tần suất cùng lấy từ một tập và đề yêu cầu cặp không thứ tự hoặc cấm chọn cùng phần tử, còn cần xử lý đường chéo và số lần đếm. Đó là bước diễn giải bài toán, không phải lỗi chuẩn hóa FFT/NTT.

### 3.2. Tương quan và thao tác đảo dãy

Định nghĩa tương quan theo độ dịch `s` là:

\[
R(s)=\sum_{\substack{0\le j<n\\0\le j+s<m}}a[j+s]b[j].
\]

Đảo `b` thành:

\[
b^{rev}[j]=b[n-1-j],
\]

rồi tính:

\[
d=a*b^{rev}.
\]

Ta có ánh xạ:

\[
R(s)=d[n-1+s],
\qquad -(n-1)\le s\le m-1.
\]

Đây là quy ước cụ thể của bài này. Nếu định nghĩa độ dịch theo chiều ngược lại, dấu của `s` cũng đổi.

**Ví dụ:**

\[
a=[3,1,4],\qquad b=[2,5],\qquad b^{rev}=[5,2].
\]

Kết quả:

\[
d=[15,11,22,8].
\]

| Độ dịch `s` | Chỉ số `n-1+s` | `R(s)` |
|---:|---:|---:|
| -1 | 0 | `3·5 = 15` |
| 0 | 1 | `3·2 + 1·5 = 11` |
| 1 | 2 | `1·2 + 4·5 = 22` |
| 2 | 3 | `4·2 = 8` |

Dãy bất đối xứng trong ví dụ là có chủ ý. Dùng hai dãy đối xứng có thể che giấu lỗi quên đảo hoặc đảo sai dãy.

### 3.3. Dãy cơ sở là “đèn chỉ thị” của chỉ số

Gọi `e_i` là dãy chỉ có phần tử thứ `i` bằng 1, các phần tử còn lại bằng 0. Khi đó:

\[
e_i*e_j=e_{i+j}.
\]

Giữ nguyên độ dài đầu vào và lần lượt đặt số 1 ở:

- Hai vị trí đầu.
- Hai vị trí cuối.
- Một vị trí đầu, một vị trí cuối.
- Hai vị trí ở giữa.

Kết quả phải có đúng một số 1 ở chỉ số tổng. Đây là cách kiểm tra chỉ số trực tiếp hơn so với nhìn một dãy kết quả gồm nhiều số khác 0.

## 4. Chuẩn hóa: tách ba việc khác nhau

“Chuẩn hóa kết quả” có thể chỉ ba thao tác độc lập:

1. Chia cho `N` hoặc nhân nghịch đảo của `N` sau biến đổi ngược.
2. Chuyển số thực gần số nguyên thành số nguyên.
3. Đưa số modulo về đại diện chuẩn trong `[0,p)`.

Không dùng một thao tác để thay thế cho thao tác khác.

### 4.1. FFT: hệ số `1/N`

Một quy ước thường dùng là:

\[
F_k=\sum_{j=0}^{N-1}a_j e^{-2\pi i jk/N},
\]

\[
a_j=\frac1N\sum_{k=0}^{N-1}F_k e^{2\pi i jk/N}.
\]

Nếu vòng butterfly của biến đổi ngược chưa chia cho `N`, kết quả thô sẽ bằng `N` lần dữ liệu mong đợi.

Một thư viện có thể dùng quy ước dấu hoặc phân bố hệ số chuẩn hóa khác. Hãy kiểm tra hợp đồng của thư viện, không mặc định rằng hàm có tên `inverse` đã chia cho `N`.

**Ca phát hiện thiếu chia:**

\[
[1,0]*[1,0]=[1,0,0],
\qquad L=3,\ N=4.
\]

Nếu đầu ra bắt đầu bằng 4, khả năng cao thiếu hệ số `1/4`. Chỉ thử `[1]*[1]` chưa đủ vì khi đó `N=1`, thiếu chuẩn hóa vẫn không lộ.

Cũng cần kiểm tra chiều ngược lại: chia hai lần làm kết quả nhỏ đi `N` lần. Nếu làm tròn ngay, nhiều hệ số nhỏ sẽ biến mất.

### 4.2. FFT: làm tròn số âm đúng cách

Sau chuẩn hóa, FFT tính bằng số thực có thể cho giá trị như:

- `5.9999999998` thay vì 6.
- `-3.0000000001` thay vì -3.

Nếu đầu ra lý thuyết là số nguyên và sai số đã đủ nhỏ, có thể dùng:

~~~cpp
long long value = llround(z.real());
~~~

Không dùng:

~~~cpp
long long value = (long long)(z.real() + 0.5);
~~~

Cách thứ hai sai với số âm do phép ép kiểu cắt về 0. Ví dụ `-3 + 0.5 = -2.5` bị cắt thành `-2`.

Ca số âm ngắn:

\[
[-1,2]*[3,-4]=[-3,10,-8].
\]

Trong chế độ debug, nên quan sát thêm:

\[
\max_k |\operatorname{Im}(z_k)|,
\]

và:

\[
\max_k |\operatorname{Re}(z_k)
-\operatorname{round}(\operatorname{Re}(z_k))|.
\]

Các đại lượng này giúp tìm lỗi dấu, chuẩn hóa hoặc độ chính xác. Tuy nhiên:

- Không có một ngưỡng sai số cố định phù hợp mọi độ dài và độ lớn hệ số.
- Khoảng cách nhỏ đến số nguyên gần nhất không chứng minh số nguyên đó là đúng.
- Muốn làm tròn về số nguyên đúng, cần sai số thực so với hệ số đúng nhỏ hơn `1/2`.
- Hệ số phải nằm trong miền biểu diễn của kiểu đầu ra trước khi gọi `llround`.

Vì thế, ở ca nhỏ, vẫn phải so sánh với phép nhân trực tiếp bằng số nguyên. Nếu hệ số quá lớn khiến FFT mất độ chính xác, thay epsilon không giải quyết tận gốc; cần xem xét tách hệ số hoặc dùng phương pháp chính xác phù hợp.

### 4.3. NTT: nghịch đảo độ dài trong trường modulo

Với NTT modulo số nguyên tố `p`, biến đổi ngược thường cần nhân:

\[
N^{-1}\pmod p.
\]

Nếu `N` hợp lệ và `p` nguyên tố:

\[
N^{-1}\equiv N^{p-2}\pmod p.
\]

Không dùng phép chia nguyên `x / N` để thay cho phép nhân nghịch đảo modulo.

Với NTT radix-2 thông thường, phải có:

\[
N\mid(p-1),
\]

và căn dùng cho biến đổi phải có đúng cấp `N`. Không phải mọi modulo của đề bài đều dùng trực tiếp được với NTT.

Ví dụ, với `p=998244353=119\cdot2^{23}+1`, các độ dài lũy thừa của 2 đến `2^{23}` có thể được hỗ trợ khi chọn căn đúng. Đây là điều kiện đại số, chưa phải bảo đảm rằng máy chấm đủ thời gian hoặc bộ nhớ cho độ dài lớn nhất.

Dấu hiệu thiếu nhân `N^{-1}` là hệ số bị nhân thêm `N` modulo `p`. Vì phép modulo có thể làm kết quả trông không giống “gấp `N` lần” theo số nguyên, hãy kiểm tra bằng số học modulo, không bằng tỷ số số thực.

### 4.4. NTT: biểu diễn chuẩn và kiểu trung gian

Trong C++, số dư của một số âm có thể âm. Chuẩn hóa đầu vào hoặc đầu ra bằng:

~~~cpp
long long norm(long long x, long long p) {
    x %= p;
    if (x < 0) x += p;
    return x;
}
~~~

Ca:

\[
[-1,2]*[3,-4]
\]

phải cho:

\[
[p-3,10,p-8]
\]

khi `p>10` và API yêu cầu đại diện chuẩn.

Một ca kiểm tra phép nhân modulo:

\[
[p-1,p-1]*[p-1,p-1]=[1,2,1]\pmod p.
\]

Với `p=998244353`, tích của hai số dư vừa trong `long long` nhưng không vừa trong `int`. Nếu các toán hạng vẫn là `int`, phải ép kiểu **trước** phép nhân:

~~~cpp
long long product = 1LL * x * y % p;
~~~

Ép kiểu sau `x * y` là quá muộn nếu phép nhân `int` đã tràn. Với modulo lớn hơn, cần chứng minh giới hạn kiểu trung gian hoặc dùng cách nhân modulo phù hợp.

Không nên tự chuẩn hóa đầu ra của hàm đang kiểm thử rồi mới so sánh, vì làm như vậy sẽ che lỗi trả về số âm. Trước tiên kiểm tra từng giá trị thuộc `[0,p)`; sau đó mới đối chiếu với đáp án.

## 5. Bộ ca tối thiểu nên có trước khi nộp

| Nhóm | Đầu vào hoặc cách tạo | Điều cần kiểm tra |
|---|---|---|
| Rỗng | `[]` và `[1,2]` | Không tính độ dài âm hoặc cấp phát bất thường |
| Một phần tử | `[7] * [-3]` | Kết quả `[-21]` |
| Toàn 0 | `[0,0] * [0,0,0]` | Đúng 4 số 0, không trả dãy rỗng |
| Đơn vị | `a * [1]` | Giữ nguyên nội dung và độ dài `a` |
| Xung cuối | `[0,0,1] * [0,0,1]` | Số 1 ở chỉ số 4, không cuộn về 0 |
| Bất đối xứng | `[1,2,3] * [4,5,6]` | `[4,13,28,27,18]` |
| Có dấu | `[-1,2] * [3,-4]` | `[-3,10,-8]` |
| Cuối bằng 0 | `[2,0] * [3,0]` | `[6,0,0]`, không tự cắt đuôi |
| Hai độ dài lệch | Một dãy dài, một dãy dài 1 hoặc 2 | Không đọc vượt hoặc dùng nhầm một độ dài |
| Sát ngưỡng | `L=2^q-1,2^q,2^q+1` | Chọn `N` đúng và trả đúng `L` |
| Modulo lớn | Hai dãy `[p-1,p-1]` | `[1,2,1]`, không tràn `int` |
| Gọi liên tiếp | Lớn → nhỏ → lớn | Không giữ rác ở vùng padding |

Đối với dãy toàn 1 có độ dài 3 và 4:

\[
[1,1,1]*[1,1,1,1]=[1,2,3,3,2,1].
\]

Dạng tăng, bằng phẳng rồi giảm giúp phát hiện một vùng hệ số bị lệch hoặc mất. Tuy nhiên, vì dãy này đối xứng, vẫn phải đi cùng ca bất đối xứng.

## 6. Oracle độc lập bằng phép nhân trực tiếp

Với ca nhỏ, phép nhân hai vòng lặp có chi phí `O(mn)` là đáp án đối chiếu đáng tin cậy. Không nên tạo đáp án mẫu bằng một bản FFT khác sao chép cùng công thức chỉ số: hai bản có thể cùng mắc một lỗi.

Đoạn mã dưới đây là **bộ kiểm thử**, không phải cài đặt FFT. Hàm `conv` được truyền vào là hàm tích chập số nguyên cần kiểm tra, theo hợp đồng ở mục 1.

Mã dùng GNU C++17 và `__int128` để cộng dồn đáp án trước khi kiểm tra miền `long long`. Các ca ngẫu nhiên có hệ số nhỏ để không biến kiểm thử logic thành kiểm thử giới hạn độ chính xác.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

using i64 = long long;
using Vec = vector<i64>;

Vec naiveInteger(const Vec& a, const Vec& b) {
    if (a.empty() || b.empty()) return {};

    vector<__int128> tmp(a.size() + b.size() - 1, 0);
    for (size_t i = 0; i < a.size(); ++i)
        for (size_t j = 0; j < b.size(); ++j)
            tmp[i + j] += (__int128)a[i] * b[j];

    Vec result(tmp.size());
    for (size_t k = 0; k < tmp.size(); ++k) {
        if (tmp[k] < (__int128)LLONG_MIN ||
            tmp[k] > (__int128)LLONG_MAX)
            throw overflow_error("Oracle result exceeds int64");
        result[k] = (i64)tmp[k];
    }
    return result;
}

string show(const Vec& a) {
    ostringstream out;
    out << '[';
    for (size_t i = 0; i < a.size(); ++i) {
        if (i) out << ',';
        out << a[i];
    }
    out << ']';
    return out.str();
}

template<class Conv>
void checkOne(Conv& conv, const Vec& a, const Vec& b,
              const string& label) {
    Vec expected = naiveInteger(a, b);
    Vec got = conv(a, b);

    if (got == expected) return;

    cerr << "FAILED: " << label << '\n';
    cerr << "a = " << show(a) << '\n';
    cerr << "b = " << show(b) << '\n';
    cerr << "expected = " << show(expected) << '\n';
    cerr << "got      = " << show(got) << '\n';

    if (got.size() != expected.size()) {
        cerr << "Length mismatch: " << got.size()
             << " instead of " << expected.size() << '\n';
    } else {
        for (size_t k = 0; k < got.size(); ++k) {
            if (got[k] != expected[k]) {
                cerr << "First wrong coefficient: k=" << k << '\n';
                break;
            }
        }
    }
    throw runtime_error("Convolution test failed");
}

template<class Conv>
void runIntegerTests(Conv conv) {
    vector<pair<Vec, Vec>> fixed = {
        {{}, {1, 2}},
        {{1, 2}, {}},
        {{7}, {-3}},
        {{0, 0}, {0, 0, 0}},
        {{1, 2, 3}, {1}},
        {{0, 0, 1}, {0, 0, 1}},
        {{1, 2, 3}, {4, 5, 6}},
        {{-1, 2}, {3, -4}},
        {{2, 0}, {3, 0}},
        {{1, 0}, {1, 0}},
        {{1, 1, 1}, {1, 1, 1, 1}}
    };

    for (size_t t = 0; t < fixed.size(); ++t)
        checkOne(conv, fixed[t].first, fixed[t].second,
                 "fixed #" + to_string(t));

    // Thu ca vua khit va vuot nguong padding.
    for (int L : {7, 8, 9, 15, 16, 17, 31, 32, 33}) {
        int m = L / 2 + 1;
        int n = L - m + 1;
        Vec a(m, 1), b(n, 1);
        checkOne(conv, a, b, "boundary L=" + to_string(L));
    }

    // Moi cap vi tri phai anh xa den dung tong chi so.
    for (int m = 1; m <= 7; ++m) {
        for (int n = 1; n <= 7; ++n) {
            for (int i = 0; i < m; ++i) {
                for (int j = 0; j < n; ++j) {
                    Vec a(m, 0), b(n, 0);
                    a[i] = 1;
                    b[j] = 1;
                    checkOne(conv, a, b, "basis vectors");
                }
            }
        }
    }

    mt19937 rng(123456789);
    uniform_int_distribution<int> length(0, 30);
    uniform_int_distribution<int> value(-50, 50);

    for (int t = 0; t < 2000; ++t) {
        Vec a(length(rng)), b(length(rng));
        for (i64& x : a) x = value(rng);
        for (i64& x : b) x = value(rng);
        checkOne(conv, a, b, "random #" + to_string(t));
    }

    // Chuoi goi tren cung mot callable, de lo bo dem cu.
    Vec largeA(33, 2), largeB(32, -3);
    checkOne(conv, largeA, largeB, "reuse: large");
    checkOne(conv, Vec(2, 0), Vec(2, 0), "reuse: zeros");
    checkOne(conv, Vec{1, 0}, Vec{1, 0}, "reuse: impulse");
    checkOne(conv, largeA, largeB, "reuse: large again");
}
~~~

Cách nối với hàm của lời giải:

~~~cpp
// convolutionInteger la ham FFT/NTT+CRT cua ban,
// tra ve vector<long long> theo hop dong so nguyen.
runIntegerTests(convolutionInteger);
~~~

Nếu API nhận tham chiếu không `const` hoặc cần chuyển kiểu, dùng một lambda làm adapter. Nếu thuật toán được phép thay đổi đầu vào, adapter nên tạo bản sao để bộ kiểm thử vẫn dùng được dữ liệu gốc.

Nếu muốn kiểm tra chính điều kiện “không sửa đầu vào”, hãy thêm phép so sánh bản sao trước và sau lời gọi; bộ kiểm thử trên chủ yếu kiểm tra giá trị trả về.

### 6.1. Oracle modulo phải kiểm tra theo modulo

Không áp dụng nguyên bộ kiểm thử số nguyên cho NTT modulo rồi kỳ vọng các hệ số âm giữ nguyên. Có thể xây oracle riêng:

~~~cpp
i64 normalize(i64 x, i64 p) {
    x %= p;
    if (x < 0) x += p;
    return x;
}

Vec naiveMod(const Vec& a, const Vec& b, i64 p) {
    if (a.empty() || b.empty()) return {};
    Vec c(a.size() + b.size() - 1, 0);
    for (size_t i = 0; i < a.size(); ++i) {
        i64 x = normalize(a[i], p);
        for (size_t j = 0; j < b.size(); ++j) {
            i64 y = normalize(b[j], p);
            c[i + j] = (i64)(((__int128)c[i + j] +
                             (__int128)x * y) % p);
        }
    }
    return c;
}

template<class ConvMod>
void checkMod(ConvMod& conv, const Vec& a, const Vec& b, i64 p) {
    Vec got = conv(a, b);
    Vec expected = naiveMod(a, b, p);

    for (i64 x : got) {
        if (x < 0 || x >= p)
            throw runtime_error("Non-canonical modular output");
    }
    if (got != expected)
        throw runtime_error("Modular convolution mismatch");
}
~~~

Ở đây, `conv` phải dùng đúng modulo `p` đã cấu hình. Với `p=998244353`, ít nhất thử:

- `a=[-1,2]`, `b=[3,-4]`.
- `a=[p-1,p-1]`, `b=[p-1,p-1]`.
- Các ca padding và dãy cơ sở như trên.
- Các dãy ngẫu nhiên nhỏ, có cả số âm và số gần `p`.

Nếu so sánh NTT với kết quả số nguyên, phải đưa hệ số số nguyên về modulo trước. Một hệ số có dư `p-3` có thể là `-3`, `p-3` hoặc nhiều số nguyên khác. NTT một modulo không tự khôi phục hệ số số nguyên tổng quát.

## 7. Kiểm tra từng lớp để khoanh vùng lỗi

Chỉ nhìn thông báo Wrong Answer từ hệ thống chấm thường không đủ để biết lỗi nằm ở đâu. Chia kiểm thử thành ba lớp.

### Lớp A: biến đổi thuận rồi nghịch

Với nhiều `N` hợp lệ, kiểm tra:

\[
T^{-1}(T(a))=a.
\]

- FFT: so sánh sai số với dữ liệu gốc trước khi làm tròn.
- NTT: so sánh bằng nhau modulo sau chuẩn hóa.
- Thử `N=1,2,4,8,\ldots`, không chỉ một kích thước.
- Dùng xung đầu, xung cuối, toàn 1 và dữ liệu bất đối xứng.

Lớp này hữu ích để tìm sai dấu, sai căn, hoán vị bit, sai vòng butterfly và thiếu chuẩn hóa.

Nhưng round-trip đúng **chưa đủ**: một cặp hàm thuận/nghịch có thể khử lỗi cho nhau mà không thực hiện phép biến đổi cần cho định lý tích chập. Ví dụ, hai hàm cùng là phép đồng nhất sẽ qua round-trip nhưng nhân từng vị trí không tạo ra tích chập.

### Lớp B: tích chập đầy đủ với oracle

So sánh toàn bộ vector, bao gồm độ dài và các số 0 cuối. Không chỉ kiểm tra một vài hệ số mà đề bài cuối cùng sử dụng.

Nếu lớp A qua nhưng lớp B hỏng, tập trung vào:

- Padding và độ dài biến đổi.
- Nhân từng điểm ở miền biến đổi.
- Cắt kết quả về `L`.
- Tràn số khi nhân modulo.
- Sai số FFT khi hệ số hoặc độ dài tăng.
- Trạng thái bộ nhớ giữa nhiều lần gọi.

### Lớp C: ánh xạ sang đáp án của đề bài

Sau khi tích chập đã đúng, kiểm tra riêng:

- Giá trị có dấu được dịch chỉ số thế nào.
- Độ dịch tương quan ứng với chỉ số nào.
- Có cần bỏ cặp tự ghép hoặc chia đôi số cách không.
- Đáp án cần hệ số số nguyên, số dư hay biểu diễn theo cơ số.

Nếu lớp B qua nhưng đáp án đề bài hỏng, thay cài đặt FFT thường không giải quyết vấn đề. Cần quay lại phương trình ánh xạ của bài toán.

## 8. Các tính chất hỗ trợ khi không có đáp án lớn

Với dãy không rỗng, một tích chập đúng phải thỏa:

### Giao hoán

\[
a*b=b*a.
\]

Tính chất này có thể phát hiện dùng nhầm độ dài của một đầu vào, nhưng không đủ bắt mọi lỗi vì nhiều cài đặt sai vẫn đối xứng.

### Tổng hệ số

\[
\sum_k c_k=
\left(\sum_i a_i\right)
\left(\sum_j b_j\right).
\]

Trong NTT, kiểm tra đẳng thức modulo `p`. Với số nguyên, dùng kiểu đủ rộng cho cả tổng và tích.

Lưu ý: thiếu padding tạo tích chập vòng vẫn bảo toàn tổng hệ số. Vì vậy, kiểm tra này có thể qua dù chỉ số đầu ra đã sai hoàn toàn.

### Hai đầu kết quả

\[
c_0=a_0b_0,\qquad
c_{m+n-2}=a_{m-1}b_{n-1}.
\]

Ca xung cuối đặc biệt mạnh vì kiểm tra đồng thời chỉ số cuối và việc không cuộn về đầu.

### Dịch bằng số 0 ở đầu

Nếu thêm `t` số 0 vào đầu `a`, tích chập phải bằng kết quả cũ được thêm `t` số 0 ở đầu. Đây là phép thử trực tiếp cho mối quan hệ giữa vị trí đầu vào và vị trí đầu ra.

### Phân phối

\[
a*(b+d)=a*b+a*d.
\]

Khi dùng định dạng vector cố định, hãy chọn `b` và `d` cùng độ dài để phép cộng từng phần tử và độ dài kết quả không mơ hồ. Không để phép cộng hoặc oracle tràn số.

Các tính chất này hỗ trợ kiểm thử dữ liệu lớn, nhưng không thay thế oracle độc lập ở dữ liệu nhỏ.

## 9. Đọc dấu hiệu lỗi thay vì sửa ngẫu nhiên

| Dấu hiệu | Kiểm tra ưu tiên |
|---|---|
| Hệ số cuối xuất hiện ở đầu | Thiếu padding, đang nhận tích chập vòng |
| Đúng các hệ số nhưng thừa đuôi 0 | Trả `N` thay vì `L` |
| Mất các số 0 cuối theo hợp đồng | Cắt đa thức thay vì giữ độ dài logic |
| Sai chủ yếu khi `L` vượt lũy thừa của 2 | Tính `N` hoặc cập nhật bảng biến đổi sai |
| FFT trả gần `N` lần đáp án | Thiếu chia `N` sau biến đổi ngược |
| NTT trả `N` lần đáp án modulo `p` | Thiếu nhân nghịch đảo độ dài |
| Chỉ số âm bị làm tròn sai | Ép kiểu sau cộng `0.5` |
| Chỉ sai với số dư gần `p` | Tràn phép nhân hoặc chuẩn hóa số âm |
| Tích chập đúng, độ dịch đúng độ lớn nhưng ngược dấu | Quy ước tương quan hoặc đảo dãy sai |
| Chỉ sai từ lần gọi thứ hai | Padding chưa xóa, độ dài hoặc bảng căn còn trạng thái cũ |
| Ca nhỏ đúng, ca dài/hệ số lớn sai | Độ chính xác FFT, giới hạn NTT, tràn số hoặc giới hạn tài nguyên |

Bảng này là hướng khoanh vùng, không phải kết luận tự động. Ví dụ, lỗi căn đơn vị cũng có thể tạo các hệ số sai vị trí; phải tái hiện bằng một ca nhỏ trước khi sửa.

## 10. Bài tập tự kiểm tra

### Đề bài

1. Với `a=[2,-1,3]`, `b=[1,4]`, tính toàn bộ tích chập, độ dài logic và độ dài FFT radix-2 nhỏ nhất.
2. Với `a=b=[0,0,1]`, điều gì xảy ra nếu dùng biến đổi độ dài 4?
3. Một biến đổi ngược FFT chưa chia cho `N`. Với `a=b=[1,0]`, giá trị thô tại vị trí 0 là bao nhiêu?
4. Với định nghĩa `R(s)=Σ a[j+s]b[j]` và `n=5`, độ dịch `s=-2` phải đọc ở chỉ số nào của `a*reverse(b)`?
5. Với `p=17`, tích chập modulo của `[-1,2]` và `[3,-4]` theo đại diện chuẩn là gì?

### Tự đối chiếu

1. Kết quả là `[2,7,-1,12]`. Ta có `L=4` và `N=4`.
2. Hệ số `c_4=1` cuộn về chỉ số 0, tạo `[1,0,0,0]` thay vì kết quả tuyến tính dài 5.
3. `L=3` nên `N=4`; giá trị thô tại vị trí 0 là 4.
4. Chỉ số `n-1+s=5-1-2=2`.
5. Kết quả số nguyên là `[-3,10,-8]`; chuẩn hóa modulo 17 được `[14,10,9]`.

## 11. Checklist trước khi nộp

- [ ] Đã phân biệt tích chập tuyến tính với tích chập vòng.
- [ ] Đầu vào rỗng có nhánh xử lý riêng.
- [ ] Đã chọn `N >= m+n-1` và đúng loại độ dài mà biến đổi hỗ trợ.
- [ ] Vùng ngoài dữ liệu thật được đệm 0 ở mỗi lần gọi.
- [ ] Đầu ra có đúng độ dài logic theo hợp đồng.
- [ ] Có ca xung cuối, ca có dấu, ca bất đối xứng và ca sát ngưỡng padding.
- [ ] Biến đổi ngược được chuẩn hóa đúng một lần.
- [ ] FFT làm tròn số âm đúng; giới hạn hệ số và sai số đã được cân nhắc.
- [ ] NTT dùng modulo/căn/độ dài hợp lệ và kiểu trung gian đủ rộng.
- [ ] Đã so sánh toàn bộ kết quả với oracle độc lập ở nhiều ca nhỏ.
- [ ] Đã viết phương trình nối chỉ số hệ số với đại lượng mà đề yêu cầu.
- [ ] Đã kiểm tra giới hạn thời gian, bộ nhớ và trạng thái giữa nhiều truy vấn.

Điểm cốt lõi là kiểm tra riêng **độ dài**, **vị trí** và **giá trị**. Khi ba lớp này có hợp đồng rõ ràng và ca thử độc lập, kết quả chấm sai sẽ dễ khoanh vùng hơn nhiều so với việc thay ngẫu nhiên công thức FFT/NTT.
