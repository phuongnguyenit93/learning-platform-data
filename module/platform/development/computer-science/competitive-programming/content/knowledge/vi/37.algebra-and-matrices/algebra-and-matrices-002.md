# Lũy thừa ma trận cho số bước lớn

## 1. Khi vòng lặp không còn đủ nhanh

Một bài toán cho trạng thái ban đầu, một quy tắc cập nhật và số bước \(k\). Nếu mỗi bước tốn \(O(d)\), mô phỏng trực tiếp cần \(O(kd)\) thời gian. Với \(k\) cỡ \(10^{18}\), tối ưu vài phép cộng trong vòng lặp không thể cứu được lời giải.

Lũy thừa ma trận phù hợp khi:

- Trạng thái có thể biểu diễn bằng một vector kích thước nhỏ, cố định.
- Mỗi trạng thái mới là tổ hợp tuyến tính của trạng thái cũ.
- Cùng một phép chuyển được lặp lại nhiều lần.
- Chỉ cần trạng thái cuối hoặc một số đại lượng có thể đưa thêm vào trạng thái.

Nếu đặt trạng thái thành **vector cột** \(\mathbf{s}_t\), ta muốn tìm ma trận \(T\) sao cho

\[
\mathbf{s}_{t+1}=T\mathbf{s}_t.
\]

Khi \(T\) không đổi theo thời gian:

\[
\mathbf{s}_k=T^k\mathbf{s}_0.
\]

Thay vì thực hiện \(k\) lần chuyển, ta tính \(T^k\) bằng bình phương nhanh với \(O(\log k)\) phép nhân ma trận.

> Số bước lớn chưa đủ để kết luận phải dùng ma trận. Kích thước trạng thái và cấu trúc phép chuyển mới quyết định lời giải có chạy kịp hay không.

### Đọc ràng buộc trước khi chọn cách làm

| Dữ kiện trong đề | Điều cần kiểm tra |
|---|---|
| \(k\) rất lớn, chẳng hạn \(10^{18}\) | Không thể lặp theo từng bước |
| Truy hồi phụ thuộc vài giá trị trước | Có thể gom các giá trị này thành trạng thái |
| Số trạng thái \(d\) nhỏ | Nhân ma trận \(O(d^3)\) có thể phù hợp |
| Cần đếm cách, lấy modulo \(M\) | Dùng phép cộng và nhân modulo |
| Có nhiều truy vấn với cùng phép chuyển | Có thể tiền xử lý các lũy thừa \(T^{2^i}\) |
| Quy tắc thay đổi tùy thời điểm hoặc tùy trạng thái | Không được tự động thay tất cả bằng một ma trận cố định |

Ví dụ, \(d=20\) và số mũ có khoảng 60 bit chỉ cần khoảng một triệu phép cập nhật ô cho các phép bình phương. Nhưng \(d=500\) có thể cần hàng tỷ phép cập nhật. Đây chỉ là ước lượng bậc lớn; vẫn phải tính số lần nhân, chi phí modulo, số bộ dữ liệu và giới hạn thời gian thực tế.

## 2. Ba nền tảng cần nắm

### 2.1. Nhân ma trận là ghép các phép chuyển

Cho \(A\) kích thước \(r\times m\) và \(B\) kích thước \(m\times c\). Tích \(C=AB\) có kích thước \(r\times c\):

\[
C_{ij}=\sum_{p=0}^{m-1}A_{ip}B_{pj}.
\]

Nếu làm phép chuyển \(B\) trước, rồi làm \(A\):

\[
\mathbf{x}'=B\mathbf{x},\qquad
\mathbf{x}''=A\mathbf{x}'=AB\mathbf{x}.
\]

Với vector cột, **phép thực hiện sau nằm bên trái**.

Chẳng hạn \(B\) đổi \(x\) thành \(x+1\), còn \(A\) đổi \(x\) thành \(2x\). Làm \(B\) rồi \(A\) cho \(2x+2\); làm \(A\) rồi \(B\) cho \(2x+1\). Vì vậy, nói chung:

\[
AB\ne BA.
\]

Không đổi thứ tự các ma trận để “tiện tính”.

### 2.2. Tính kết hợp cho phép chia đôi số mũ

Phép nhân ma trận có tính kết hợp:

\[
(AB)C=A(BC).
\]

Vì thế:

\[
T^{2q}=(T^q)^2,\qquad
T^{2q+1}=(T^q)^2T.
\]

Bình phương nhanh dựa vào tính kết hợp, **không yêu cầu phép nhân giao hoán**.

### 2.3. Ma trận đơn vị xử lý số bước bằng không

Ma trận đơn vị \(I\) có số \(1\) trên đường chéo chính, số \(0\) ở các ô còn lại:

\[
I=
\begin{bmatrix}
1&0&0\\
0&1&0\\
0&0&1
\end{bmatrix}.
\]

Ta có \(I\mathbf{x}=\mathbf{x}\), \(IT=TI=T\), và định nghĩa

\[
T^0=I.
\]

Ý nghĩa rất trực tiếp: sau 0 bước, trạng thái vẫn là trạng thái ban đầu. Khởi tạo kết quả bằng ma trận không là sai, vì mọi tích sau đó vẫn bằng không.

## 3. Thiết kế trạng thái và dựng ma trận

Đây là phần quan trọng hơn việc nhớ hàm lũy thừa.

Một quy trình có thể dùng trong phòng thi:

1. Ghi rõ \(\mathbf{s}_t\) chứa gì và mỗi thành phần mang chỉ số thời gian nào.
2. Viết từng thành phần của \(\mathbf{s}_{t+1}\) theo các thành phần của \(\mathbf{s}_t\).
3. Đưa các hệ số của phương trình thứ \(i\) vào hàng thứ \(i\) của \(T\).
4. Tự nhân \(T\mathbf{s}_t\) đúng một lần để kiểm tra.
5. Xác định mốc ban đầu \(b\). Nếu biết \(\mathbf{s}_b\), công thức là \(T^{n-b}\mathbf{s}_b\), không mặc định là \(T^n\).

Trong bài này, chỉ số hàng và cột của code bắt đầu từ 0.

### 3.1. Ví dụ: Fibonacci

Cho

\[
F_0=0,\qquad F_1=1,\qquad
F_{t+2}=F_{t+1}+F_t.
\]

Chọn trạng thái:

\[
\mathbf{s}_t=
\begin{bmatrix}
F_{t+1}\\
F_t
\end{bmatrix}.
\]

Khi đó:

\[
\begin{bmatrix}
F_{t+2}\\
F_{t+1}
\end{bmatrix}
=
\underbrace{
\begin{bmatrix}
1&1\\
1&0
\end{bmatrix}}_{T}
\begin{bmatrix}
F_{t+1}\\
F_t
\end{bmatrix}.
\]

Do \(\mathbf{s}_0=[1,0]^T\):

\[
\mathbf{s}_n=T^n
\begin{bmatrix}
1\\0
\end{bmatrix}.
\]

Nhân với \([1,0]^T\) chọn cột đầu tiên của \(T^n\). Do đó \(F_n\) nằm ở hàng 1, cột 0 trong code.

Kiểm tra các bước đầu:

| \(n\) | \(\mathbf{s}_n\) | Đáp án \(F_n\) |
|---:|---|---:|
| 0 | \([1,0]^T\) | 0 |
| 1 | \([1,1]^T\) | 1 |
| 2 | \([2,1]^T\) | 1 |
| 3 | \([3,2]^T\) | 2 |

Cách đặt trạng thái này cho phép dùng \(T^n\) cho mọi \(n\ge0\), không cần tính \(n-1\). Điều đó tránh một lỗi phổ biến khi \(n=0\), đặc biệt nếu số mũ được lưu bằng kiểu không dấu.

### 3.2. Truy hồi tuyến tính bậc \(d\)

Xét:

\[
f_n=c_1f_{n-1}+c_2f_{n-2}+\cdots+c_df_{n-d},
\qquad n\ge d.
\]

Biết \(f_0,\ldots,f_{d-1}\), đặt:

\[
\mathbf{s}_t=
\begin{bmatrix}
f_t\\f_{t-1}\\\vdots\\f_{t-d+1}
\end{bmatrix},
\qquad t\ge d-1.
\]

Ma trận chuyển:

\[
T=
\begin{bmatrix}
c_1&c_2&c_3&\cdots&c_d\\
1&0&0&\cdots&0\\
0&1&0&\cdots&0\\
\vdots&&\ddots&\ddots&\vdots\\
0&\cdots&0&1&0
\end{bmatrix}.
\]

Hàng đầu tính giá trị mới. Các hàng còn lại dịch những giá trị cũ xuống một vị trí.

Với \(n\ge d-1\):

\[
\mathbf{s}_n=T^{\,n-(d-1)}\mathbf{s}_{d-1}.
\]

Nếu \(n<d\), có thể trả thẳng giá trị ban đầu \(f_n\). Phải kiểm tra trường hợp này **trước khi** tính số mũ \(n-(d-1)\).

Ví dụ:

\[
f_n=2f_{n-1}+3f_{n-2}+f_{n-3},
\quad (f_0,f_1,f_2)=(1,2,4).
\]

Ta có:

\[
T=
\begin{bmatrix}
2&3&1\\
1&0&0\\
0&1&0
\end{bmatrix},
\qquad
\mathbf{s}_2=
\begin{bmatrix}
4\\2\\1
\end{bmatrix}.
\]

Một bước cho:

\[
T\mathbf{s}_2=
\begin{bmatrix}
15\\4\\2
\end{bmatrix}.
\]

Vì vậy \(f_3=15\). Tiếp theo \(f_4=2\cdot15+3\cdot4+2=44\). Đây là hai ca nhỏ tốt để phát hiện hàng hệ số hoặc số mũ bị lệch.

## 4. Bình phương nhanh ma trận

### 4.1. Tách số mũ theo bit

Ví dụ:

\[
13=8+4+1,\qquad T^{13}=T^8T^4T.
\]

Các ma trận \(T,T^2,T^4,T^8,\ldots\) được tạo bằng cách bình phương liên tiếp. Chỉ những lũy thừa ứng với bit 1 của số mũ mới được nhân vào kết quả.

Mã giả:

~~~text
power(T, k):
    result = I
    base = T
    exponent = k

    while exponent > 0:
        if exponent lẻ:
            result = result * base
        base = base * base
        exponent = floor(exponent / 2)

    return result
~~~

Với số mũ \(k=0\), vòng lặp không chạy và hàm trả về \(I\).

### 4.2. Bất biến để hiểu đúng thuật toán

Gọi \(K\) là số mũ ban đầu. Trong suốt vòng lặp:

\[
\text{result}\cdot\text{base}^{\text{exponent}}=T^K.
\]

- Ban đầu: \(\text{result}=I\), \(\text{base}=T\), \(\text{exponent}=K\).
- Nếu \(\text{exponent}=2q\), thay \(\text{base}\) bằng bình phương và số mũ bằng \(q\) không đổi tích.
- Nếu \(\text{exponent}=2q+1\), nhân thêm \(\text{base}\) vào bên phải kết quả, rồi bình phương cơ số và giảm số mũ xuống \(q\).
- Khi số mũ bằng 0, kết quả chính là \(T^K\).

Lập luận này giải thích cả thứ tự cập nhật và việc khởi tạo bằng \(I\).

### 4.3. Độ phức tạp

Với ma trận vuông \(d\times d\), cách nhân ba vòng lặp tốn:

- Thời gian: \(O(d^3)\) cho một phép nhân.
- Bộ nhớ cho một ma trận: \(O(d^2)\).

Bình phương nhanh cho \(k\ge1\) tốn \(O(d^3\log k)\) thời gian; có thể viết gọn cho cả \(k=0\) là \(O(d^3\log(k+1))\), cộng chi phí khởi tạo. Bản lặp chỉ giữ một số hữu hạn ma trận nên bộ nhớ phụ vẫn là \(O(d^2)\).

Sau khi có \(T^k\), nhân với vector ban đầu cần \(O(d^2)\), thường nhỏ hơn chi phí tính lũy thừa. Nếu vector ban đầu là vector đơn vị, có thể đọc trực tiếp cột tương ứng.

## 5. Cài đặt C++17 hoàn chỉnh

### Bài toán mẫu

Cho \(0\le n\le10^{18}\). Tính \(F_n\) modulo \(10^9+7\), với \(F_0=0\), \(F_1=1\).

**Input**

~~~text
10
~~~

**Output**

~~~text
55
~~~

Chương trình dưới đây dùng ma trận động để dễ tái sử dụng. Phép nhân dùng vòng lặp theo thứ tự \(i,p,j\), bỏ qua hệ số bằng 0 và trả về một ma trận mới.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

using int64 = long long;
using u64 = unsigned long long;

constexpr int64 MOD = 1'000'000'007LL;

struct Matrix {
    int n;
    vector<vector<int64>> a;

    explicit Matrix(int n_, bool identity = false)
        : n(n_), a(n_, vector<int64>(n_, 0)) {
        if (identity) {
            for (int i = 0; i < n; ++i) {
                a[i][i] = 1;
            }
        }
    }
};

// Tien dieu kien:
// - A va B la ma tran vuong cung kich thuoc.
// - Moi phan tu nam trong [0, MOD).
Matrix multiply(const Matrix& A, const Matrix& B) {
    assert(A.n == B.n);
    int d = A.n;
    Matrix C(d);

    for (int i = 0; i < d; ++i) {
        for (int p = 0; p < d; ++p) {
            if (A.a[i][p] == 0) continue;

            for (int j = 0; j < d; ++j) {
                C.a[i][j] = static_cast<int64>(
                    (static_cast<__int128>(A.a[i][p]) * B.a[p][j]
                     + C.a[i][j]) % MOD
                );
            }
        }
    }

    return C;
}

Matrix power(Matrix base, u64 exponent) {
    Matrix result(base.n, true);

    while (exponent > 0) {
        if (exponent & 1ULL) {
            result = multiply(result, base);
        }
        base = multiply(base, base);
        exponent >>= 1;
    }

    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    u64 n;
    cin >> n;

    Matrix T(2);
    T.a[0][0] = 1;
    T.a[0][1] = 1;
    T.a[1][0] = 1;
    T.a[1][1] = 0;

    Matrix P = power(T, n);

    // [F_(n+1), F_n]^T = P * [1, 0]^T.
    cout << P.a[1][0] << '\n';
    return 0;
}
~~~

Với \(d=2\), thời gian là \(O(\log(n+1))\), bộ nhớ là \(O(1)\).

### Những chi tiết cài đặt không nên bỏ qua

**Kiểu của số mũ.** Kiểu **int** không chứa được \(10^{18}\). Mẫu dùng **unsigned long long**; **long long** cũng đủ cho giới hạn này. Không dùng hàm **pow** của thư viện số thực để tính lũy thừa ma trận hay xử lý số mũ nguyên lớn.

**Tràn số trước khi modulo.** Viết \((x\cdot y)\bmod M\) không tự ngăn tràn ở phép nhân. Mẫu ép sang **__int128** trước khi nhân. Đây là kiểu mở rộng có trên nhiều môi trường chấm dùng GCC/Clang, không phải kiểu chuẩn của C++17; cần kiểm tra trình biên dịch của đề.

Với riêng \(M=10^9+7\), nếu mọi số đã nằm trong \([0,M)\) và modulo ngay sau mỗi phép cộng tích, thì \((M-1)^2+(M-1)\) vẫn nằm trong **long long**. Nhưng không được suy rộng điều này cho modulo lớn hơn hoặc cho cách cộng cả một hàng rồi mới lấy modulo.

**Hệ số âm.** Nếu truy hồi có hệ số âm, chuẩn hóa trước khi đi vào hàm nhân:

~~~cpp
int64 normalize(int64 x) {
    x %= MOD;
    if (x < 0) x += MOD;
    return x;
}
~~~

Trong C++, phần dư của số âm có thể âm. Giữ mỗi ô trong \([0,M)\) giúp toàn bộ phần cài đặt nhất quán.

**Không nhân tại chỗ.** Không ghi đè lần lượt các ô của \(A\) khi đang tính \(A B\), vì những ô chưa tính có thể vẫn cần giá trị cũ của \(A\). Hàm **multiply** phải dùng vùng kết quả riêng.

**Modulo không cần nguyên tố.** Thuật toán ở đây chỉ dùng cộng, nhân và phần tử đơn vị. Không cần nghịch đảo modulo, nên \(M\) không phải số nguyên tố vẫn dùng được. Nếu tự tổng quát hóa cho \(M=1\), ma trận đơn vị cũng phải lưu đường chéo là \(1\bmod M=0\); mẫu trên cố định \(M=10^9+7\).

## 6. Đếm số cách đi đúng \(k\) cạnh trên đồ thị

Lũy thừa ma trận còn dùng cho các bài đếm dãy chuyển trạng thái.

Cho đồ thị có \(d\) đỉnh. Theo quy ước vector cột, đặt:

\[
A_{v,u}=\text{số cạnh đi từ }u\text{ đến }v.
\]

Nếu \(\mathbf{x}_t[u]\) là số cách đang ở đỉnh \(u\) sau đúng \(t\) cạnh:

\[
\mathbf{x}_{t+1}[v]
=\sum_u A_{v,u}\mathbf{x}_t[u].
\]

Suy ra:

\[
\mathbf{x}_{t+1}=A\mathbf{x}_t,\qquad
\mathbf{x}_k=A^k\mathbf{x}_0.
\]

Bắt đầu tại đỉnh \(s\), đặt \(\mathbf{x}_0[s]=1\), các thành phần khác bằng 0. Số cách kết thúc tại \(t\) sau đúng \(k\) cạnh là:

\[
(A^k)_{t,s}.
\]

Ở đây đếm **hành trình cho phép lặp đỉnh, lặp cạnh**. Không phải số đường đi đơn. Nếu có nhiều cạnh song song và mỗi cạnh là một lựa chọn riêng, ô ma trận phải chứa số cạnh, không chỉ 0 hoặc 1.

### Ví dụ hai đỉnh

Có các cạnh có hướng \(1\to1\), \(1\to2\), \(2\to1\). Khi đó:

\[
A=
\begin{bmatrix}
1&1\\
1&0
\end{bmatrix},
\qquad
A^2=
\begin{bmatrix}
2&1\\
1&1
\end{bmatrix}.
\]

Có 2 hành trình dài đúng 2 cạnh từ đỉnh 1 về đỉnh 1:

- \(1\to1\to1\).
- \(1\to2\to1\).

Với \(k=0\), \(A^0=I\): có một hành trình rỗng từ một đỉnh về chính nó, không có hành trình rỗng đến đỉnh khác.

Một số tài liệu định nghĩa \(A_{u,v}\) theo cạnh \(u\to v\), rồi dùng vector hàng \(\mathbf{x}_{t+1}=\mathbf{x}_tA\). Quy ước đó cũng đúng. Lỗi phát sinh khi dựng ma trận theo một quy ước nhưng đọc đáp án theo quy ước kia.

> Lũy thừa \(A^k\) đếm số cách đi **đúng** \(k\) cạnh. Muốn đếm không quá \(k\) cạnh, cần thêm mô hình tính tổng; không được đọc thẳng một ô của \(A^k\).

## 7. Mở rộng trạng thái để biểu diễn điều cần tính

Một quy tắc nhìn có vẻ không tuyến tính thuần nhất đôi khi trở thành tuyến tính sau khi thêm thành phần vào vector.

### 7.1. Cộng một hằng số: thêm tọa độ 1

Với:

\[
x_{t+1}=ax_t+b,
\]

không thể dùng ma trận \(1\times1\) chỉ chứa \(a\), vì sẽ mất phần \(b\). Đặt:

\[
\mathbf{s}_t=
\begin{bmatrix}
x_t\\1
\end{bmatrix},
\qquad
T=
\begin{bmatrix}
a&b\\
0&1
\end{bmatrix}.
\]

Khi đó:

\[
T\mathbf{s}_t=
\begin{bmatrix}
ax_t+b\\1
\end{bmatrix}.
\]

Ví dụ \(x_0=2\), \(x_{t+1}=3x_t+4\). Các giá trị đầu là \(2,10,34\). Sau 2 bước:

\[
\begin{bmatrix}
3&4\\0&1
\end{bmatrix}^2
\begin{bmatrix}
2\\1
\end{bmatrix}
=
\begin{bmatrix}
34\\1
\end{bmatrix}.
\]

Thêm một tọa độ hằng thường tốt hơn dùng công thức cấp số nhân có phép chia, nhất là trong modulo khi mẫu số có thể không có nghịch đảo.

### 7.2. Tính cả tổng tiền tố

Cần tính:

\[
S_t=F_0+F_1+\cdots+F_t.
\]

Đặt:

\[
\mathbf{s}_t=
\begin{bmatrix}
F_t\\F_{t-1}\\S_t
\end{bmatrix},
\qquad t\ge1.
\]

Ta có:

\[
F_{t+1}=F_t+F_{t-1},
\]

\[
S_{t+1}=S_t+F_{t+1}=S_t+F_t+F_{t-1}.
\]

Vì vậy:

\[
T=
\begin{bmatrix}
1&1&0\\
1&0&0\\
1&1&1
\end{bmatrix},
\qquad
\mathbf{s}_1=
\begin{bmatrix}
1\\0\\1
\end{bmatrix}.
\]

Với \(n\ge1\), tính \(T^{n-1}\mathbf{s}_1\); thành phần thứ ba là \(S_n\). Với \(n=0\), trả \(S_0=0\).

Chú ý hàng cuối phải cộng \(F_{t+1}\), không phải chỉ cộng \(F_t\). Viết phương trình trước khi điền hệ số sẽ tránh lỗi này.

### 7.3. Quy tắc tuần hoàn theo thời gian

Nếu mỗi bước có ma trận khác nhau:

\[
\mathbf{s}_{t+1}=T_t\mathbf{s}_t,
\]

thì không thể dùng tùy ý \(T_0^k\). Tuy nhiên, nếu các phép chuyển lặp lại theo chu kỳ \(p\), có thể gộp một chu kỳ:

\[
P=T_{p-1}T_{p-2}\cdots T_0.
\]

Với \(k=qp+r\), \(0\le r<p\), giả sử bước đầu bắt đầu ở pha 0:

\[
\mathbf{s}_k=
\left(T_{r-1}\cdots T_0\right)P^q\mathbf{s}_0.
\]

Nếu \(r=0\), tích tiền tố bên trái là \(I\). Thứ tự này quan trọng: làm đủ \(q\) chu kỳ trước, rồi mới làm \(r\) bước dư.

Cách gộp chỉ hợp lệ khi chu kỳ thật sự lặp lại. Nếu quy tắc tùy thuộc trạng thái theo cách phi tuyến, cần một mô hình khác hoặc bổ sung trạng thái phù hợp.

## 8. Nhiều truy vấn và giới hạn hiệu năng

### Cùng \(T\), nhiều số mũ

Tiền xử lý:

\[
P_0=T,\qquad P_{i+1}=P_iP_i.
\]

Nếu \(0\le k\le10^{18}\), các bit từ 0 đến 59 là đủ. Có thể cấp 64 mức cho kiểu số mũ 64 bit.

Có hai dạng truy vấn:

- **Cần cả ma trận \(T^k\):** ghép các \(P_i\) tương ứng bit 1, tốn \(O(d^3\log k)\) cho mỗi truy vấn.
- **Chỉ cần \(T^k\mathbf{s}\):** bắt đầu từ vector \(\mathbf{s}\), với mỗi bit 1 cập nhật \(\mathbf{s}\leftarrow P_i\mathbf{s}\). Mỗi truy vấn tốn \(O(d^2\log k)\).

Cách thứ hai đúng vì tất cả \(P_i\) đều là lũy thừa của cùng \(T\). Không dùng lập luận này để đảo thứ tự những ma trận chuyển bất kỳ.

Tiền xử lý tốn \(O(d^3\log K_{\max})\) thời gian, lưu các lũy thừa tốn \(O(d^2\log K_{\max})\) bộ nhớ. Nếu chỉ có một truy vấn, bản bình phương nhanh giữ ít ma trận hơn có thể tiết kiệm bộ nhớ đáng kể.

### Tối ưu có căn cứ

- Với kích thước 2 hoặc 3 cố định, mảng tĩnh thường có chi phí nhỏ hơn nhiều lớp **vector**.
- Bỏ qua hệ số \(A_{i,p}=0\) có ích khi ma trận còn thưa, nhưng các lần bình phương có thể làm ma trận trở nên dày.
- Tránh sao chép không cần thiết bằng tham chiếu hằng ở hàm nhân.
- Ước lượng cả chi phí **__int128** và phép chia lấy dư, không chỉ số phép nhân.
- Với số bộ dữ liệu lớn, tổng thời gian là tổng chi phí của tất cả bộ, không chỉ bộ lớn nhất.

Lũy thừa ma trận không phải lúc nào cũng là lựa chọn tốt nhất. Fibonacci có thể dùng phương pháp nhân đôi nhanh; truy hồi bậc lớn có thể cần thuật toán chuyên biệt tốt hơn \(O(d^3\log k)\). Nếu \(k\) nhỏ, DP hoặc mô phỏng thường đơn giản và ít lỗi hơn.

## 9. Tự tạo ca kiểm thử và đọc kết quả chấm

### 9.1. Bộ kiểm thử tối thiểu

| Nhóm | Ca gợi ý | Lỗi có thể phát hiện |
|---|---|---|
| Số bước 0 | Fibonacci \(n=0\), đồ thị \(k=0\) | Sai ma trận đơn vị, số mũ âm |
| Một bước | So sánh \(T\mathbf{s}_0\) với tính tay | Sai hướng hoặc thứ tự trạng thái |
| Mốc truy hồi | \(n=d-1,d,d+1\) | Sai số mũ \(n-(d-1)\) |
| Số mũ chẵn/lẻ | \(2,3,4,5\) | Sai xử lý bit hoặc bình phương |
| Bit cao | \(2^{40}\), \(2^{40}+1\) | Dùng **int**, vòng xử lý bit quá ngắn |
| Ma trận đơn vị | \(I^k=I\) | Sai phép nhân hoặc khởi tạo |
| Ma trận không | \(0^k=0\) với \(k>0\) | Sai tích hoặc dữ liệu cũ |
| Hệ số âm | Truy hồi có \(-1\), lấy modulo nhỏ | Không chuẩn hóa phần dư |
| Nhiều cạnh song song | Hai cạnh cùng hướng giữa một cặp đỉnh | Gán 1 thay vì cộng số cạnh |

Với chương trình Fibonacci mẫu, các đáp án nhỏ phải là:

~~~text
n:    0 1 2 3 4 5 10
F_n:  0 1 1 2 3 5 55
~~~

Với truy hồi \(f_n=2f_{n-1}+3f_{n-2}+f_{n-3}\), dữ liệu đầu \(1,2,4\), kiểm tra \(f_3=15\), \(f_4=44\).

### 9.2. So sánh với lời giải chậm

Khi tự kiểm tra trước khi nộp:

1. Viết một bản mô phỏng đúng quy tắc, chỉ chạy với số bước nhỏ.
2. Tạo nhiều ma trận nhỏ, vector ban đầu nhỏ và \(k\) khoảng 0 đến 30.
3. Tính cùng kết quả bằng mô phỏng và bằng lũy thừa ma trận.
4. Dùng cùng modulo và cùng quy ước hàng/cột.
5. Nếu lệch, in ma trận, vector, số bước và tìm bước nhỏ nhất bắt đầu sai.

Để thử riêng thứ tự ghép phép chuyển, chọn hai ma trận **không giao hoán**. Chỉ dùng một ma trận \(T\) rồi kiểm tra các lũy thừa của nó có thể không phát hiện lỗi đảo thứ tự trong bài dùng nhiều phép chuyển khác nhau.

Một quan hệ hữu ích khác là:

\[
T^{a+b}\mathbf{s}=T^a(T^b\mathbf{s}),
\]

với \(a,b\) nhỏ hoặc vừa. Quan hệ này hỗ trợ kiểm thử nhưng không thay thế việc đối chiếu với mô phỏng độc lập.

### 9.3. Khi hệ thống chấm báo lỗi

- **Wrong Answer:** xem lại định nghĩa trạng thái, chỉ số đáp án, \(k=0\), số mũ so với mốc ban đầu, chiều cạnh và modulo âm.
- **Time Limit Exceeded:** tính lại \(d^3\log k\), số bộ dữ liệu và số truy vấn; kiểm tra có lỡ lặp \(k\) lần hoặc tính lại lũy thừa cho từng truy vấn không.
- **Memory Limit Exceeded:** kiểm tra số ma trận đang giữ, bảng lũy thừa cho nhiều bit và các bản sao lớn không cần thiết.
- **Runtime Error:** kiểm tra kích thước, chỉ số mảng, việc dựng vector khi \(d\) chưa hợp lệ, và số mũ bị trừ tràn kiểu không dấu.

Không sửa ngẫu nhiên số mũ \(n\) thành \(n-1\) chỉ vì đáp án lệch một vài ca. Hãy viết lại ý nghĩa của \(\mathbf{s}_b\) và đếm chính xác số lần chuyển từ \(b\) đến \(n\).

## 10. Bài tập tự luyện

### Bài A: Truy hồi bậc hai

Cho \(f_0=2\), \(f_1=3\) và

\[
f_n=2f_{n-1}+f_{n-2}\quad(n\ge2).
\]

Với \(0\le n\le10^{18}\), tính \(f_n\bmod(10^9+7)\).

Yêu cầu: tự chọn trạng thái, nêu ma trận chuyển, xác định số mũ và xử lý \(n=0\).

### Bài B: Cập nhật có hằng số

Cho \(x_0=5\) và

\[
x_{t+1}=2x_t+3.
\]

Tính \(x_k\bmod1000\), \(0\le k\le10^{18}\). Không dùng phép chia modulo.

Yêu cầu: giải thích vì sao cần tọa độ hằng và tìm kết quả cho \(k=0,1,2\).

### Bài C: Hành trình trên ba đỉnh

Đồ thị có hướng gồm các cạnh:

\[
1\to2,\quad 2\to3,\quad 3\to1,\quad 1\to3.
\]

Cho \(0\le k\le10^{18}\), đếm số hành trình từ đỉnh 1 đến đỉnh 3 sau **đúng** \(k\) cạnh, modulo \(10^9+7\).

Yêu cầu: dùng vector cột, dựng ma trận đúng hướng và tự tìm đáp án cho \(k=0,1,2,3\).

## 11. Tự đối chiếu

Chỉ xem phần này sau khi đã tự dựng trạng thái và tính các ca nhỏ.

### Bài A

Có thể chọn:

\[
\mathbf{s}_t=
\begin{bmatrix}
f_{t+1}\\f_t
\end{bmatrix},
\qquad
T=
\begin{bmatrix}
2&1\\1&0
\end{bmatrix},
\qquad
\mathbf{s}_0=
\begin{bmatrix}
3\\2
\end{bmatrix}.
\]

Tính \(T^n\mathbf{s}_0\), lấy thành phần thứ hai. Khi \(n=0\), nhận đúng \(f_0=2\). Các giá trị đầu: \(2,3,8,19\).

### Bài B

Dùng:

\[
T=
\begin{bmatrix}
2&3\\0&1
\end{bmatrix},
\qquad
\mathbf{s}_0=
\begin{bmatrix}
5\\1
\end{bmatrix}.
\]

Thành phần đầu của \(T^k\mathbf{s}_0\) là đáp án modulo 1000. Với \(k=0,1,2\), kết quả lần lượt là \(5,13,29\). Modulo 1000 không nguyên tố vẫn dùng được.

### Bài C

Theo thứ tự đỉnh \(1,2,3\):

\[
A=
\begin{bmatrix}
0&0&1\\
1&0&0\\
1&1&0
\end{bmatrix},
\qquad
\mathbf{x}_0=
\begin{bmatrix}
1\\0\\0
\end{bmatrix}.
\]

Đáp án là \((A^k)_{3,1}\) nếu đánh số toán học từ 1, tương ứng ô hàng 2, cột 0 của ma trận kết quả trong code.

Các vector sau 0, 1, 2, 3 bước:

\[
\begin{bmatrix}1\\0\\0\end{bmatrix},
\quad
\begin{bmatrix}0\\1\\1\end{bmatrix},
\quad
\begin{bmatrix}1\\0\\1\end{bmatrix},
\quad
\begin{bmatrix}1\\1\\1\end{bmatrix}.
\]

Vì vậy đáp án cho \(k=0,1,2,3\) là \(0,1,1,1\).

## 12. Checklist trước khi nộp

- [ ] Trạng thái có kích thước nhỏ, cố định và đủ thông tin cho bước tiếp theo.
- [ ] Đã ghi rõ dùng vector cột hay vector hàng.
- [ ] Mỗi hàng ma trận khớp với một phương trình cập nhật.
- [ ] Đã xác định trạng thái ban đầu ở mốc thời gian nào.
- [ ] Số mũ bằng số lần chuyển, không phải số chỉ số xuất hiện trong đề.
- [ ] Ma trận đơn vị xử lý đúng số bước 0.
- [ ] Kiểu số mũ đủ lớn; không trừ gây tràn khi dùng kiểu không dấu.
- [ ] Tích trung gian không tràn trước khi lấy modulo.
- [ ] Đã thử đối chiếu với mô phỏng ở các ca nhỏ.
- [ ] Đã ước lượng thời gian \(O(d^3\log k)\) và bộ nhớ theo toàn bộ dữ liệu đầu vào.

**Ý chính:** trước hết hãy biến bài toán thành một phép chuyển đúng. Bình phương nhanh chỉ làm phép chuyển ấy chạy qua rất nhiều bước; nó không sửa được một trạng thái thiếu thông tin hay một ma trận dựng sai.
