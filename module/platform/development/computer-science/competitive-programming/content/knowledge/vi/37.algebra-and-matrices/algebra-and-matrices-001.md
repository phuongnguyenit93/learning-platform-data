# Biểu diễn hệ truy hồi bằng trạng thái và ma trận chuyển

## 1. Từ mô phỏng từng bước đến nhảy nhiều bước

Trong lập trình thi đấu, nhiều bài toán mô tả một đại lượng qua các bước: số cách xây dựng một cấu hình, số lượng đối tượng sau mỗi vòng, hoặc giá trị của một dãy số. Một lời giải tự nhiên là tính lần lượt từ trạng thái ban đầu đến bước cần tìm.

Nếu chỉ số cần hỏi là \(n \le 10^6\), cách tính tuyến tính có thể phù hợp. Nhưng nếu \(n \le 10^{18}\), mô phỏng \(n\) bước không còn khả thi. Khi mỗi bước là cùng một phép biến đổi tuyến tính trên một trạng thái có số chiều nhỏ, ta có thể:

1. Gom đủ thông tin cần thiết thành một vectơ trạng thái.
2. Viết một bước chuyển bằng phép nhân ma trận.
3. Dùng lũy thừa nhị phân để thực hiện nhiều bước trong \(O(\log n)\) lần nhân ma trận.

Điểm quan trọng nhất không phải thuộc lòng ma trận Fibonacci, mà là **tự xây dựng đúng trạng thái và đúng một bước chuyển**. Một ma trận nhỏ nhưng sai thứ tự biến sẽ cho đáp án sai ở mọi chỉ số lớn.

### Mục tiêu bài học

Sau bài này, bạn có thể:

- Nhận biết truy hồi phù hợp với ma trận chuyển.
- Chọn trạng thái đủ thông tin và viết từng hàng của ma trận.
- Xử lý đúng điều kiện đầu, chỉ số và số mũ.
- Bổ sung biến hằng, tổng tiền tố hoặc chỉ số thời gian khi cần.
- Cài đặt lời giải và thiết kế ca kiểm thử để phát hiện lỗi mô hình hóa.

## 2. Trạng thái phải chứa những gì?

Một trạng thái tại thời điểm \(t\) phải chứa đủ dữ liệu để tính trạng thái tại \(t+1\), không cần quay lại lịch sử xa hơn.

Ví dụ:

\[
f_{t+1}=3f_t+2f_{t-1}.
\]

Biết riêng \(f_t\) chưa đủ, vì còn thiếu \(f_{t-1}\). Ta chọn:

\[
x_t=
\begin{bmatrix}
f_t\\
f_{t-1}
\end{bmatrix}.
\]

Từ hai thành phần này, ta tính được cả hai thành phần của trạng thái tiếp theo:

\[
x_{t+1}=
\begin{bmatrix}
3f_t+2f_{t-1}\\
f_t
\end{bmatrix}.
\]

Thành phần thứ hai không phải một công thức mới của dãy. Nó chỉ lưu lại giá trị hiện tại để dùng ở bước sau.

### Hai câu hỏi kiểm tra trạng thái

1. Với mọi thành phần của trạng thái mới, có viết được nó bằng các thành phần của trạng thái cũ không?
2. Đại lượng đề bài yêu cầu có lấy được từ trạng thái cuối không?

Nếu câu trả lời thứ nhất là “không”, trạng thái đang thiếu thông tin hoặc phép chuyển chưa có dạng phù hợp. Nếu câu trả lời thứ hai là “không”, có thể cần thêm một biến tích lũy vào trạng thái.

Trạng thái không bắt buộc là nhỏ nhất về mặt toán học. Trong phòng thi, một trạng thái hơi lớn hơn nhưng rõ nghĩa thường tốt hơn một biểu diễn khó kiểm chứng. Tuy nhiên, phải đối chiếu số chiều với giới hạn thời gian và bộ nhớ.

## 3. Quy ước vectơ cột và cách đọc ma trận

Trong toàn bài, trạng thái là **vectơ cột**, và ma trận chuyển nhân từ bên trái:

\[
x_{t+1}=T x_t.
\]

Với ví dụ trên:

\[
T=
\begin{bmatrix}
3&2\\
1&0
\end{bmatrix}.
\]

Phép nhân cho kết quả:

\[
\begin{bmatrix}
3&2\\
1&0
\end{bmatrix}
\begin{bmatrix}
f_t\\
f_{t-1}
\end{bmatrix}
=
\begin{bmatrix}
3f_t+2f_{t-1}\\
f_t
\end{bmatrix}.
\]

**Hàng thứ \(i\)** của \(T\) chứa các hệ số để tạo **thành phần thứ \(i\)** của trạng thái mới.

| Thành phần mới | Công thức theo trạng thái cũ | Hàng tương ứng |
|---|---|---|
| \(f_{t+1}\) | \(3f_t+2f_{t-1}\) | \([3,2]\) |
| Giá trị cũ \(f_t\) | \(1f_t+0f_{t-1}\) | \([1,0]\) |

Một số tài liệu dùng vectơ hàng, viết \(x_{t+1}=x_tT\). Quy ước đó cũng đúng, nhưng ma trận cần chuyển vị so với quy ước ở đây. Không ghép ma trận từ một quy ước với cách nhân của quy ước còn lại.

### Quy trình xây dựng đáng tin cậy

1. Ghi tên và thứ tự từng thành phần trong \(x_t\).
2. Ghi cùng thứ tự đó trong \(x_{t+1}\), với thời điểm mới.
3. Viết từng thành phần mới theo thành phần cũ.
4. Chép các hệ số thành từng hàng.
5. Nhân thử với một trạng thái nhỏ tính được bằng tay.

Chỉ nên viết code sau khi bước 5 đã khớp.

## 4. Vì sao lũy thừa ma trận thực hiện được nhiều bước?

Nếu ma trận \(T\) không đổi theo thời gian:

\[
x_{t+2}=T x_{t+1}=T(Tx_t)=T^2x_t.
\]

Tổng quát:

\[
x_{t+r}=T^r x_t,\qquad r\ge 0.
\]

Chứng minh bằng quy nạp:

- Với \(r=0\), \(T^0=I\), nên \(T^0x_t=x_t\).
- Giả sử đúng với \(r\). Khi đó
  \(x_{t+r+1}=T x_{t+r}=T(T^r x_t)=T^{r+1}x_t\).

Ma trận đơn vị \(I\) có số \(1\) trên đường chéo chính và số \(0\) ở các ô còn lại. Nó biểu diễn **không thực hiện bước chuyển nào**. Vì vậy hàm lũy thừa phải trả về \(I\) khi số mũ bằng \(0\), không phải ma trận không.

### Số mũ là số lần chuyển, không mặc định là chỉ số

Nếu biết \(x_b\) và cần \(x_n\), ta dùng:

\[
x_n=T^{n-b}x_b\qquad(n\ge b).
\]

Ví dụ, trạng thái chứa \(f_t,f_{t-1}\) thường bắt đầu tại \(t=1\). Khi đó cần \(T^{n-1}\), không phải \(T^n\). Với \(n=0\), phải trả điều kiện đầu trực tiếp hoặc dùng một trạng thái khởi đầu khác.

Không nên xử lý chỉ số nhỏ bằng số mũ âm. Nghịch đảo ma trận không phải lúc nào cũng tồn tại, đặc biệt khi tính theo modulo.

## 5. Ví dụ nền tảng: Fibonacci

Cho:

\[
F_0=0,\quad F_1=1,\quad F_{t+1}=F_t+F_{t-1}\quad(t\ge1).
\]

Chọn:

\[
x_t=
\begin{bmatrix}
F_t\\F_{t-1}
\end{bmatrix},
\qquad
T=
\begin{bmatrix}
1&1\\1&0
\end{bmatrix}.
\]

Trạng thái ban đầu:

\[
x_1=
\begin{bmatrix}
1\\0
\end{bmatrix}.
\]

Với \(n\ge1\):

\[
x_n=T^{n-1}x_1.
\]

Kiểm tra hai bước đầu:

\[
T x_1=
\begin{bmatrix}
1\\1
\end{bmatrix}
=x_2,
\qquad
T x_2=
\begin{bmatrix}
2\\1
\end{bmatrix}
=x_3.
\]

Đáp án là thành phần đầu tiên của \(x_n\). Khi \(n=0\), trả \(0\).

Việc kiểm tra một bước xác nhận công thức chuyển. Việc kiểm tra \(n=1\) xác nhận số mũ bằng \(0\). Cần cả hai: một ma trận đúng vẫn có thể bị dùng với số mũ sai.

## 6. Truy hồi tuyến tính bậc \(k\)

Xét truy hồi với hệ số cố định:

\[
f_{t+1}=c_1f_t+c_2f_{t-1}+\cdots+c_kf_{t-k+1}.
\]

Giả sử đã biết \(f_0,f_1,\ldots,f_{k-1}\). Chọn:

\[
x_t=
\begin{bmatrix}
f_t\\
f_{t-1}\\
\vdots\\
f_{t-k+1}
\end{bmatrix},
\qquad t\ge k-1.
\]

Ma trận chuyển là:

\[
T=
\begin{bmatrix}
c_1&c_2&\cdots&c_{k-1}&c_k\\
1&0&\cdots&0&0\\
0&1&\cdots&0&0\\
\vdots&\vdots&\ddots&\vdots&\vdots\\
0&0&\cdots&1&0
\end{bmatrix}.
\]

- Hàng đầu áp dụng công thức truy hồi.
- Các hàng sau dịch các giá trị cũ xuống một vị trí.
- Hệ số của biến không xuất hiện phải bằng \(0\).

Ví dụ:

\[
f_{t+1}=2f_t+3f_{t-2}
\]

có trạng thái \([f_t,f_{t-1},f_{t-2}]^{\mathsf T}\) và ma trận:

\[
\begin{bmatrix}
2&0&3\\
1&0&0\\
0&1&0
\end{bmatrix}.
\]

Không được bỏ \(f_{t-1}\) chỉ vì hệ số trực tiếp của nó bằng \(0\): ở bước kế tiếp, nó sẽ trở thành giá trị cách hai thời điểm.

Với \(n\ge k-1\):

\[
x_n=T^{n-(k-1)}x_{k-1}.
\]

Nếu \(n<k-1\), đáp án đã có trong dữ liệu ban đầu.

## 7. Mở rộng trạng thái

### 7.1. Truy hồi có hằng số

Xét:

\[
f_{t+1}=af_t+bf_{t-1}+c.
\]

Đây là phép biến đổi affine theo hai biến ban đầu. Thêm một thành phần luôn bằng \(1\), ta đưa nó về phép biến đổi tuyến tính trên trạng thái mở rộng:

\[
x_t=
\begin{bmatrix}
f_t\\f_{t-1}\\1
\end{bmatrix},
\qquad
T=
\begin{bmatrix}
a&b&c\\
1&0&0\\
0&0&1
\end{bmatrix}.
\]

Hàng cuối giữ nguyên thành phần hằng: \(1'=1\). Nếu bỏ hàng này hoặc đặt sai giá trị khởi đầu, phần cộng thêm \(c\) sẽ không còn được thực hiện đúng qua nhiều bước.

### 7.2. Tính đồng thời tổng tiền tố

Đặt:

\[
S_t=\sum_{i=0}^{t}f_i.
\]

Nếu \(f_{t+1}=af_t+bf_{t-1}\), thì:

\[
S_{t+1}=S_t+f_{t+1}
=af_t+bf_{t-1}+S_t.
\]

Chọn trạng thái:

\[
x_t=
\begin{bmatrix}
f_t\\f_{t-1}\\S_t
\end{bmatrix},
\qquad
T=
\begin{bmatrix}
a&b&0\\
1&0&0\\
a&b&1
\end{bmatrix}.
\]

Hàng thứ ba cộng **giá trị mới** \(f_{t+1}\), không phải giá trị cũ \(f_t\). Đây là lỗi lệch chỉ số thường gặp khi thêm tổng tiền tố.

Một khi có hàm tính \(S_n\), tổng trên đoạn đóng \([l,r]\) là:

\[
\sum_{i=l}^{r}f_i=S_r-S_{l-1}.
\]

Nếu \(l=0\), dùng trực tiếp \(S_r\), không gọi hàm với chỉ số âm. Khi tính modulo \(M\), chuẩn hóa hiệu về khoảng \([0,M-1]\).

### 7.3. Phần cộng phụ thuộc vào thời gian

Xét:

\[
f_{t+1}=2f_t+t.
\]

Hằng số \(1\) chưa đủ để tái tạo \(t\), vì \(t\) thay đổi sau mỗi bước. Chọn:

\[
x_t=
\begin{bmatrix}
f_t\\t\\1
\end{bmatrix}.
\]

Khi đó:

\[
x_{t+1}=
\begin{bmatrix}
2f_t+t\\t+1\\1
\end{bmatrix}
=
\begin{bmatrix}
2&1&0\\
0&1&1\\
0&0&1
\end{bmatrix}x_t.
\]

Thành phần thời gian phải được khởi tạo bằng đúng chỉ số của trạng thái ban đầu. Chẳng hạn, bắt đầu ở \(t=0\) thì dùng \([f_0,0,1]^{\mathsf T}\).

Nếu phần cộng là đa thức bậc nhỏ theo \(t\), có thể thêm \(1,t,t^2,\ldots\), vì \((t+1)^j\) khai triển thành tổ hợp tuyến tính của các lũy thừa cũ. Mỗi biến bổ sung làm tăng kích thước ma trận, nên chỉ đưa vào thông tin thật sự cần thiết.

## 8. Bài toán hoàn chỉnh: dãy có hằng số và tổng tích lũy

### Đề bài

Cho dãy:

\[
f_0=2,\quad f_1=3,
\]

\[
f_{t+1}=2f_t+f_{t-1}+1\qquad(t\ge1).
\]

Nhập một số nguyên \(n\), \(0\le n\le10^{18}\). In:

1. \(f_n \bmod 1\,000\,000\,007\);
2. \(S_n \bmod 1\,000\,000\,007\), với \(S_n=\sum_{i=0}^{n}f_i\).

Hai giá trị được in trên cùng một dòng, cách nhau một dấu cách.

### Phân tích ràng buộc

- Mô phỏng \(O(n)\) không phù hợp với \(n\le10^{18}\).
- Truy hồi có hệ số cố định và chỉ phụ thuộc hai giá trị trước.
- Ta cần thêm tổng tiền tố và biến hằng.
- Trạng thái có \(4\) chiều, phù hợp với lũy thừa ma trận.

### Xây dựng trạng thái và ma trận

Với \(t\ge1\), đặt:

\[
x_t=
\begin{bmatrix}
f_t\\f_{t-1}\\S_t\\1
\end{bmatrix}.
\]

Viết đủ bốn công thức:

\[
\begin{aligned}
f_{t+1}&=2f_t+f_{t-1}+1,\\
\text{giá trị trước mới}&=f_t,\\
S_{t+1}&=2f_t+f_{t-1}+S_t+1,\\
1'&=1.
\end{aligned}
\]

Suy ra:

\[
T=
\begin{bmatrix}
2&1&0&1\\
1&0&0&0\\
2&1&1&1\\
0&0&0&1
\end{bmatrix},
\qquad
x_1=
\begin{bmatrix}
3\\2\\5\\1
\end{bmatrix}.
\]

Với \(n\ge1\):

\[
x_n=T^{n-1}x_1.
\]

Nếu \(n=0\), trả trực tiếp \(f_0=S_0=2\).

### Kiểm tra một bước bằng tay

\[
T
\begin{bmatrix}
3\\2\\5\\1
\end{bmatrix}
=
\begin{bmatrix}
9\\3\\14\\1
\end{bmatrix}.
\]

Điều này khớp với \(f_2=2\cdot3+2+1=9\) và \(S_2=2+3+9=14\).

### Chứng minh tính đúng đắn

**Bổ đề.** Nếu vectơ đầu vào đúng là \(x_t=[f_t,f_{t-1},S_t,1]^{\mathsf T}\), thì \(Tx_t=x_{t+1}\).

**Chứng minh.** Hàng đầu cho đúng truy hồi của \(f_{t+1}\). Hàng hai lưu lại \(f_t\). Hàng ba cho \(S_t+f_{t+1}=S_{t+1}\). Hàng cuối giữ nguyên \(1\). Vì vậy cả bốn thành phần đều đúng.

**Kết luận.** \(x_1=[3,2,5,1]^{\mathsf T}\) đúng theo điều kiện đầu. Áp dụng bổ đề \(n-1\) lần cho \(n\ge1\), ta được \(T^{n-1}x_1=x_n\). Hai thành phần được in lần lượt là \(f_n\) và \(S_n\). Trường hợp \(n=0\) được xử lý đúng riêng.

Việc giảm modulo sau mỗi phép cộng và nhân không đổi kết quả cuối theo modulo, vì các phép toán này bảo toàn quan hệ đồng dư. Không cần modulo là số nguyên tố cho lời giải chỉ dùng cộng và nhân này.

### Cài đặt C++17

```cpp
#include <bits/stdc++.h>
using namespace std;

using int64 = long long;
using uint64 = unsigned long long;

constexpr int D = 4;
constexpr int64 MOD = 1'000'000'007LL;

struct Matrix {
    array<array<int64, D>, D> a{};

    static Matrix identity() {
        Matrix result;
        for (int i = 0; i < D; ++i) {
            result.a[i][i] = 1;
        }
        return result;
    }
};

Matrix multiply(const Matrix& A, const Matrix& B) {
    Matrix C;

    // C[i][j] = sum_k A[i][k] * B[k][j].
    for (int i = 0; i < D; ++i) {
        for (int k = 0; k < D; ++k) {
            if (A.a[i][k] == 0) continue;

            for (int j = 0; j < D; ++j) {
                C.a[i][j] = (
                    C.a[i][j] + A.a[i][k] * B.a[k][j]
                ) % MOD;
            }
        }
    }
    return C;
}

Matrix power(Matrix base, uint64 exponent) {
    Matrix result = Matrix::identity();

    while (exponent > 0) {
        if (exponent & 1ULL) {
            result = multiply(result, base);
        }
        base = multiply(base, base);
        exponent >>= 1;
    }
    return result;
}

array<int64, D> applyMatrix(
    const Matrix& A,
    const array<int64, D>& state
) {
    array<int64, D> result{};

    for (int i = 0; i < D; ++i) {
        for (int j = 0; j < D; ++j) {
            result[i] = (
                result[i] + A.a[i][j] * state[j]
            ) % MOD;
        }
    }
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    uint64 n;
    cin >> n;

    if (n == 0) {
        cout << 2 << ' ' << 2 << '\n';
        return 0;
    }

    Matrix transition;
    transition.a = {{
        {{2, 1, 0, 1}},
        {{1, 0, 0, 0}},
        {{2, 1, 1, 1}},
        {{0, 0, 0, 1}}
    }};

    const array<int64, D> initial = {{3, 2, 5, 1}};
    Matrix jump = power(transition, n - 1);
    auto answer = applyMatrix(jump, initial);

    cout << answer[0] << ' ' << answer[2] << '\n';
    return 0;
}
```

### Vì sao kiểu dữ liệu này đủ?

Trong đoạn code, mỗi phần tử luôn thuộc \([0,\text{MOD}-1]\). Mỗi lần cập nhật chỉ tính một tích và cộng một phần dư:

\[
(\text{MOD}-1)^2+(\text{MOD}-1)<2^{63}-1.
\]

Vì vậy `long long` đủ cho phép nhân và cộng trước khi lấy modulo ở đây. Không được áp dụng kết luận này cho mọi giá trị modulo:

- Nếu modulo lớn hơn nhiều, có thể cần `__int128` hoặc cách nhân modulo an toàn khác.
- Nếu cộng dồn nhiều tích rồi mới lấy modulo, tổng trung gian có thể tràn dù từng tích không tràn.
- Nếu hệ số âm, chuẩn hóa hệ số bằng `(c % MOD + MOD) % MOD` trước khi lưu vào ma trận.

Chỉ số \(n\le10^{18}\) vừa trong `unsigned long long`. Nhánh `n==0` xuất hiện trước phép trừ `n-1`, tránh hiện tượng trừ dưới \(0\) trên kiểu không dấu.

### Độ phức tạp

Với ma trận kích thước \(d\times d\):

- Một lần nhân hai ma trận: \(O(d^3)\).
- Lũy thừa nhị phân: \(O(d^3\log n)\) cho \(n\ge2\).
- Nhân ma trận cuối với vectơ: \(O(d^2)\).
- Bộ nhớ phụ: \(O(d^2)\).

Ở bài này, \(d=4\); vòng lặp lũy thừa chỉ có tối đa khoảng \(60\) lượt với miền chỉ số đã cho. Với các trường hợp đầu, chi phí là hằng số.

Ma trận ban đầu có nhiều số \(0\), nhưng các lũy thừa có thể trở nên dày đặc. Không nên mặc định độ phức tạp nhân ma trận thưa sẽ giữ nguyên sau mọi lần bình phương.

## 9. Tự tạo ca kiểm thử

### Các ca nhỏ có đáp án tính tay

Mỗi dòng trong bảng là một lần chạy độc lập của chương trình:

| \(n\) | \(f_n\) | \(S_n\) | Điều được kiểm tra |
|---:|---:|---:|---|
| 0 | 2 | 2 | Nhánh điều kiện đầu |
| 1 | 3 | 5 | Số mũ \(0\), ma trận đơn vị |
| 2 | 9 | 14 | Một bước chuyển |
| 3 | 22 | 36 | Nhiều bước và tổng mới |
| 4 | 54 | 90 | Dịch giá trị cũ |
| 5 | 131 | 221 | Tiếp tục đối chiếu truy hồi |

Ví dụ đầu vào:

```text
3
```

Đầu ra mong đợi:

```text
22 36
```

### Đối chiếu với lời giải chậm

Trong lúc tự luyện, viết thêm bản mô phỏng cho \(n\) nhỏ, chẳng hạn \(0\le n\le1000\), cũng lấy modulo ở từng bước. So sánh **mọi chỉ số** với bản ma trận, không chỉ một trường hợp lớn.

Với một thư viện ma trận tổng quát, nên thử thêm các truy hồi có hệ số bất đối xứng, chẳng hạn \(2f_t+3f_{t-1}\). Fibonacci có nhiều hệ số bằng nhau nên một số lỗi đảo vị trí có thể khó lộ hơn.

### Khi hệ thống chấm trả kết quả lỗi

| Kết quả | Điều nên kiểm tra trước |
|---|---|
| Wrong Answer | Trạng thái đầu, \(n-b\), thứ tự thành phần, hàng tổng tiền tố |
| Runtime Error | Kích thước ma trận, chỉ số truy cập, cấp phát không cần thiết |
| Time Limit Exceeded | Số chiều quá lớn, có đang mô phỏng từng bước không, số lượng truy vấn |
| Sai chỉ ở chỉ số lớn | Tràn số, modulo quá muộn, kiểu dữ liệu của số mũ |

Đây là hướng kiểm tra, không phải chẩn đoán chắc chắn. Ví dụ Wrong Answer cũng có thể do hiểu sai định nghĩa \(S_n\), như bỏ \(f_0\).

## 10. Phạm vi áp dụng và giới hạn

### Khi nên nghĩ tới ma trận chuyển

- Chỉ số cần tính rất lớn.
- Mỗi bước có cùng công thức tuyến tính.
- Số chiều trạng thái nhỏ.
- Có nhiều đại lượng tuyến tính cần cập nhật đồng thời.
- Cần tính tổng tích lũy cùng với giá trị của dãy.

Nếu \(n\) nhỏ, mô phỏng thường đơn giản hơn và có hằng số chạy thấp hơn. Nếu bậc truy hồi rất lớn, \(O(k^3\log n)\) có thể không đạt giới hạn; khi đó cần cân nhắc thuật toán chuyên biệt cho truy hồi tuyến tính thay vì cố dùng nhân ma trận thông thường.

### Không phải truy hồi nào cũng có ma trận nhỏ cố định

Các biểu thức như \(f_t^2\), \(f_tf_{t-1}\) không tuyến tính theo trạng thái chỉ gồm các giá trị cũ. Thêm một biến tích chưa chắc giải quyết được, vì bước sau có thể cần tích bậc cao hơn và tiếp tục mở rộng không hữu hạn.

Các phép `min`, `max` cũng không phải phép cộng thông thường trong công thức nhân ma trận ở bài này. Có những mô hình nhân ma trận trên hệ phép toán khác, nhưng phải định nghĩa và chứng minh riêng.

Nếu ma trận thay đổi theo thời gian:

\[
x_{t+1}=T_t x_t,
\]

thì:

\[
x_n=T_{n-1}T_{n-2}\cdots T_0x_0.
\]

Không được thay tích này bằng \(T^{n}\) khi chưa có một ma trận cố định phù hợp. Với vectơ cột, **bước xảy ra sau nằm bên trái**. Nhân ma trận có tính kết hợp nhưng nhìn chung không có tính giao hoán.

Nếu các ma trận lặp lại theo chu kỳ, có thể gom một chu kỳ thành một ma trận rồi lũy thừa ma trận đó. Phần bước dư vẫn phải được áp dụng đúng thứ tự. Đây là một mô hình mở rộng, không phải lý do để bỏ qua sự thay đổi của hệ số.

## 11. Bài tập tự xây dựng mô hình

Hãy viết trạng thái, ma trận, trạng thái đầu và số mũ trước khi xem phần đối chiếu.

### Bài 1: Truy hồi bậc ba

Cho \(g_0=1,g_1=2,g_2=4\) và:

\[
g_{t+1}=2g_t+g_{t-2}\qquad(t\ge2).
\]

Cần tính \(g_n\bmod M\), với \(M>0\). Xử lý thế nào khi \(n<2\)?

### Bài 2: Tăng theo chỉ số

Cho \(h_0=1\) và:

\[
h_{t+1}=3h_t+2t+1\qquad(t\ge0).
\]

Dùng một trạng thái ba chiều để tính \(h_n\bmod M\). Kiểm tra \(h_1,h_2,h_3\).

### Bài 3: Tổng tiền tố Fibonacci

Dùng trạng thái chứa đồng thời \(F_t,F_{t-1},S_t\), với:

\[
S_t=\sum_{i=0}^{t}F_i.
\]

Tự xây dựng ma trận chuyển, không dùng trước công thức rút gọn của tổng Fibonacci.

## 12. Tự đối chiếu

### Bài 1

\[
x_t=
\begin{bmatrix}
g_t\\g_{t-1}\\g_{t-2}
\end{bmatrix},
\qquad
T=
\begin{bmatrix}
2&0&1\\
1&0&0\\
0&1&0
\end{bmatrix},
\qquad
x_2=
\begin{bmatrix}
4\\2\\1
\end{bmatrix}.
\]

Với \(n\ge2\), dùng \(x_n=T^{n-2}x_2\). Với \(n=0,1\), trả dữ liệu đầu tương ứng, sau khi lấy modulo \(M\). Kiểm tra: \(g_3=9\), \(g_4=20\).

### Bài 2

\[
x_t=
\begin{bmatrix}
h_t\\t\\1
\end{bmatrix},
\qquad
T=
\begin{bmatrix}
3&2&1\\
0&1&1\\
0&0&1
\end{bmatrix},
\qquad
x_0=
\begin{bmatrix}
1\\0\\1
\end{bmatrix}.
\]

Dùng \(x_n=T^n x_0\). Các giá trị đầu là \(h_1=4,h_2=15,h_3=50\).

### Bài 3

Với \(t\ge1\):

\[
x_t=
\begin{bmatrix}
F_t\\F_{t-1}\\S_t
\end{bmatrix},
\qquad
T=
\begin{bmatrix}
1&1&0\\
1&0&0\\
1&1&1
\end{bmatrix},
\qquad
x_1=
\begin{bmatrix}
1\\0\\1
\end{bmatrix}.
\]

Với \(n\ge1\), dùng \(T^{n-1}x_1\). Với \(n=0\), \(F_0=S_0=0\). Kiểm tra \(n=4\): \(F_4=3\), \(S_4=7\).

## 13. Checklist trước khi nộp

- [ ] Đã ghi rõ ý nghĩa và thứ tự của từng thành phần trạng thái.
- [ ] Mỗi hàng ma trận tạo đúng một thành phần mới từ trạng thái cũ.
- [ ] Đã thống nhất vectơ cột và cách nhân từ bên trái.
- [ ] Trạng thái đầu có đầy đủ tổng tích lũy, chỉ số thời gian và biến hằng nếu dùng.
- [ ] Số mũ đúng bằng số lần chuyển từ trạng thái đầu đến trạng thái cần hỏi.
- [ ] Đã xử lý chỉ số nhỏ trước khi trừ trên kiểu không dấu.
- [ ] Lũy thừa \(0\) trả ma trận đơn vị.
- [ ] Tích và tổng trung gian không tràn kiểu dữ liệu.
- [ ] Đã đối chiếu một bước bằng tay và nhiều bước với mô phỏng nhỏ.
- [ ] Độ phức tạp theo cả số chiều và số truy vấn phù hợp ràng buộc.

**Ý chính:** hãy xây dựng đúng một bước trước. Khi trạng thái đủ thông tin và ma trận chuyển đã đúng, lũy thừa ma trận chỉ là cách thực hiện bước đó nhiều lần một cách hiệu quả.

