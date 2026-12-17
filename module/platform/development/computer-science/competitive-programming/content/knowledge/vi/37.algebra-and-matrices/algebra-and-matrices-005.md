# Xử lý hệ vô nghiệm, vô số nghiệm và suy biến

Trong lập trình thi đấu, khử Gauss không chỉ để tìm một bộ giá trị của các ẩn. Lời giải còn phải nhận ra khi dữ kiện mâu thuẫn, khi có ẩn được chọn tự do và khi phép chia cho pivot không hợp lệ. Nếu mặc định “mỗi cột đều có pivot”, chương trình có thể chia cho 0, trả một nghiệm giả hoặc bỏ sót trường hợp đề bài yêu cầu đếm nghiệm.

Bài này xét hệ tuyến tính \(Ax=b\), giải thích cách phân loại nghiệm từ dạng bậc thang, rồi cài đặt một bộ giải C++17 cho số thực. Cuối bài phân biệt cách xử lý số thực với hệ trên trường hữu hạn, vốn xuất hiện nhiều trong bài toán modulo và XOR.

## 1. Mô hình và mục tiêu

Giả sử:

- Có \(n\) phương trình và \(m\) ẩn \(x_0,\ldots,x_{m-1}\).
- \(A\) là ma trận hệ số kích thước \(n\times m\).
- \(b\) là vectơ vế phải có \(n\) phần tử.
- \([A\mid b]\) là ma trận mở rộng, kích thước \(n\times(m+1)\).

Ví dụ:

\[
\begin{cases}
x+y+z=3,\\
2x+2y+2z=6,\\
x-y+z=1
\end{cases}
\quad\longleftrightarrow\quad
\left[
\begin{array}{ccc|c}
1&1&1&3\\
2&2&2&6\\
1&-1&1&1
\end{array}
\right].
\]

Với hệ số thực, đầu ra về mặt toán học có đúng ba khả năng:

1. **Vô nghiệm:** không có vectơ \(x\) nào thỏa tất cả phương trình.
2. **Nghiệm duy nhất:** có đúng một vectơ \(x\).
3. **Vô số nghiệm:** có ít nhất một tham số thực được chọn tự do.

Ngoài phân loại, một bài toán có thể yêu cầu:

- Một nghiệm bất kỳ.
- Toàn bộ nghiệm dưới dạng tham số.
- Số chiều không gian nghiệm của hệ thuần nhất.
- Kiểm tra một tập ràng buộc có nhất quán không.

Đọc kỹ đầu ra trước khi cài đặt. Nếu chỉ cần một nghiệm bất kỳ, không nhất thiết phải lưu toàn bộ cơ sở nghiệm thuần nhất.

## 2. Ba phép biến đổi và ý nghĩa của hàng 0

Trên một trường, các phép biến đổi sau giữ nguyên tập nghiệm:

- Đổi chỗ hai hàng.
- Nhân một hàng với một số khác 0.
- Cộng vào một hàng một bội của hàng khác.

Chúng phải được thực hiện trên **cả hệ số lẫn vế phải**. Biến đổi riêng \(A\) mà quên cột \(b\) sẽ tạo ra một hệ khác.

Sau khử, hai dạng hàng sau có ý nghĩa hoàn toàn khác nhau:

\[
[0\quad 0\quad \cdots\quad 0\mid 0]
\]

biểu diễn \(0=0\). Đây là phương trình dư thừa, không thêm ràng buộc.

\[
[0\quad 0\quad \cdots\quad 0\mid c],\qquad c\ne0
\]

biểu diễn \(0=c\). Chỉ một hàng như vậy cũng đủ kết luận **toàn hệ vô nghiệm**.

### Ví dụ: cùng ma trận hệ số nhưng kết quả khác

Hệ thứ nhất:

\[
\begin{cases}
x+y=2,\\
2x+2y=4
\end{cases}
\]

cho hàng cuối \(0=0\), nên còn một ẩn tự do và có vô số nghiệm.

Hệ thứ hai:

\[
\begin{cases}
x+y=2,\\
2x+2y=5
\end{cases}
\]

cho hàng cuối \(0=1\), nên vô nghiệm.

Trong cả hai hệ, ma trận hệ số đều là cùng một ma trận suy biến. Vì thế không thể phân loại nghiệm chỉ bằng \(A\), bỏ qua \(b\).

## 3. Hạng, pivot và tiêu chuẩn phân loại

**Hạng** của ma trận là số hàng độc lập tuyến tính, cũng bằng số pivot sau khử đúng cách.

Gọi:

\[
r=\operatorname{rank}(A),\qquad
r'=\operatorname{rank}([A\mid b]).
\]

Tiêu chuẩn phân loại là:

| Điều kiện | Kết luận |
|---|---|
| \(r<r'\) | Vô nghiệm |
| \(r=r'=m\) | Nghiệm duy nhất |
| \(r=r'<m\) | Vô số nghiệm trên \(\mathbb R\), có \(m-r\) tham số |

Do chỉ thêm một cột, \(r'\) không vượt quá \(r+1\). Trong cài đặt, không cần khử hai ma trận riêng để tính hai hạng: tìm một hàng \(0=c\ne0\) ngay trên ma trận mở rộng là đủ phát hiện mâu thuẫn.

### Vì sao số tham số bằng \(m-r\)?

Mỗi pivot xác định một ẩn theo các ẩn chưa có pivot. Có \(r\) ẩn pivot và \(m-r\) ẩn tự do.

Nếu hệ nhất quán:

- Không còn ẩn tự do thì tất cả ẩn đều được xác định duy nhất.
- Có ẩn tự do thì mỗi cách chọn các tham số sinh một nghiệm.
- Trên số thực, chỉ cần một tham số tự do cũng đã có vô số cách chọn.

Số phương trình không tự quyết định số nghiệm:

- \(n>m\) vẫn có thể có nghiệm duy nhất nếu các phương trình còn lại là dư thừa.
- \(n=m\) vẫn có thể vô nghiệm hoặc vô số nghiệm.
- \(n<m\) không thể có nghiệm duy nhất trên một trường, nhưng vẫn có thể vô nghiệm.

## 4. “Suy biến” thực sự nói điều gì?

Với ma trận vuông \(A\) cấp \(m\), các phát biểu sau tương đương:

\[
\det(A)=0
\iff \operatorname{rank}(A)<m
\iff A\text{ không khả nghịch}.
\]

Khi đó gọi \(A\) là **suy biến**.

Nếu \(A\) suy biến thì hệ \(Ax=b\) có thể:

- Vô nghiệm khi \(b\) không thuộc không gian sinh bởi các cột của \(A\).
- Vô số nghiệm khi \(b\) thuộc không gian đó.

Đặc biệt, hệ thuần nhất \(Ax=0\) **không bao giờ vô nghiệm**, vì \(x=0\) luôn là một nghiệm. Khi \(A\) suy biến, hệ thuần nhất còn có nghiệm khác 0.

Đối với ma trận chữ nhật, nên nói rõ “thiếu hạng cột” hoặc “hạng bằng \(r\)” thay vì dùng định thức. Ma trận chữ nhật không có định thức theo nghĩa thông thường.

### Một pivot bằng 0 chưa chứng minh ma trận suy biến

Xét:

\[
A=\begin{bmatrix}0&1\\1&0\end{bmatrix}.
\]

Phần tử \(A_{0,0}=0\), nhưng chỉ cần đổi hai hàng là có hai pivot. Ma trận này khả nghịch.

Ngược lại, nếu cả phần còn lại của một cột đều bằng 0, ta **bỏ qua cột đó**, không tăng chỉ số hàng pivot. Cột sau vẫn có thể chứa pivot.

## 5. Khử với hai chỉ số độc lập

Sai lầm thường gặp là dùng cùng một chỉ số cho hàng và cột:

~~~text
for i = 0 .. m-1:
    chia hàng i cho a[i][i]
~~~

Cách này không xử lý được cột không có pivot, hệ chữ nhật và trường hợp cần đổi hàng.

Thay vào đó:

- `col`: cột ẩn đang xét, chạy từ \(0\) đến \(m-1\).
- `row`: hàng sẽ đặt pivot tiếp theo, chỉ tăng khi tìm thấy pivot.
- `where[col]`: hàng pivot của ẩn `col`, hoặc `-1` nếu ẩn này tự do.

Quy trình Gauss–Jordan:

~~~text
row = 0
where[0 .. m-1] = -1

với mỗi col từ 0 đến m-1, khi row < n:
    tìm hàng sel từ row đến n-1 có hệ số ở col khác 0
    nếu không có:
        bỏ qua col
    ngược lại:
        đổi hàng sel với row
        chuẩn hóa pivot thành 1
        khử cột col ở tất cả các hàng khác
        where[col] = row
        row tăng 1

nếu có hàng mọi hệ số bằng 0 nhưng vế phải khác 0:
    vô nghiệm
ngược lại nếu row == m:
    nghiệm duy nhất
ngược lại:
    có ẩn tự do
~~~

**Bất biến:** trước mỗi lần tìm pivot mới, các cột pivot đã xử lý là các cột đơn vị trên những hàng tương ứng. Các hàng còn lại có giá trị 0 ở các cột pivot trước đó.

Do đó, sau khi khử xong, mỗi phương trình pivot có dạng:

\[
x_p+\sum_{f\in F} a_{p,f}x_f=b_p,
\]

trong đó \(F\) là tập chỉ số ẩn tự do.

Không tìm pivot ở cột vế phải như thể đó là một ẩn. Cột này dùng để cập nhật phương trình và kiểm tra mâu thuẫn.

## 6. Truy ra toàn bộ nghiệm

Giả sử hệ nhất quán. Từ dạng Gauss–Jordan:

\[
x_p=b_p-\sum_{f\in F}a_{p,f}x_f.
\]

### 6.1. Tìm một nghiệm riêng

Đặt tất cả ẩn tự do bằng 0:

\[
x_f=0,\qquad x_p=b_p.
\]

Ta được một nghiệm riêng \(x^{(0)}\).

Đây là một lựa chọn hợp lệ, không có nghĩa các ẩn tự do bắt buộc bằng 0.

### 6.2. Tìm cơ sở của hệ thuần nhất

Với mỗi ẩn tự do \(f\), tạo vectơ \(v^{(f)}\):

- \(v_f^{(f)}=1\).
- Những thành phần tự do khác bằng 0.
- Với mỗi ẩn pivot \(p\), đặt \(v_p^{(f)}=-a_{p,f}\).

Khi đó:

\[
Av^{(f)}=0.
\]

Mọi nghiệm của hệ ban đầu được viết:

\[
x=x^{(0)}+\sum_{f\in F}t_fv^{(f)},\qquad t_f\in\mathbb R.
\]

Các vectơ này độc lập tuyến tính vì mỗi vectơ có giá trị 1 tại một tọa độ tự do riêng, và 0 tại các tọa độ tự do còn lại.

### 6.3. Ví dụ đầy đủ

Với hệ ở đầu bài, khử cho dạng:

\[
\left[
\begin{array}{ccc|c}
1&0&1&2\\
0&1&0&1\\
0&0&0&0
\end{array}
\right].
\]

Ta có \(r=2\), \(m=3\), \(z\) tự do:

\[
x=2-z,\qquad y=1.
\]

Đặt \(z=t\):

\[
(x,y,z)=(2,1,0)+t(-1,0,1).
\]

Kiểm tra trực tiếp:

- \(x+y+z=(2-t)+1+t=3\).
- \(2x+2y+2z=6\).
- \(x-y+z=(2-t)-1+t=1\).

Nếu đổi vế phải phương trình thứ hai từ 6 thành 7, phép trừ hai lần phương trình thứ nhất tạo \(0=1\). Khi đó phải báo vô nghiệm, không được tiếp tục xuất biểu diễn tham số trên.

## 7. Cài đặt C++17 cho số thực

Mã dưới đây dùng `double`, chọn pivot theo trị tuyệt đối lớn nhất trong cột và ngưỡng tuyệt đối `EPS`.

**Phạm vi sử dụng:** dữ liệu có độ lớn vừa phải, được điều chỉnh thang đo hợp lý và không quá gần tình huống đổi hạng. Đây là cách cài đặt thực dụng cho bài thi số thực thông thường, không phải bộ giải đảm bảo phân loại chính xác mọi hệ có điều kiện số xấu. Chỉ tăng độ chính xác kiểu số hoặc đổi `EPS` không tự giải quyết mọi trường hợp.

Hàm nhận ma trận mở rộng `a` và số ẩn `m`. Tham số `m` riêng cho phép biểu diễn cả hệ không có phương trình.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

enum class SystemType {
    NONE,
    UNIQUE,
    INFINITE
};

struct LinearSolution {
    SystemType type;
    int rank;                       // Hang so theo nguong EPS
    vector<int> where;               // where[col] = hang pivot, hoac -1
    vector<double> particular;       // Mot nghiem, neu he nhat quan
    vector<vector<double>> basis;   // Co so cua Ax = 0, neu nhat quan
};

LinearSolution solveLinear(vector<vector<double>> a, int m) {
    const double EPS = 1e-10;
    const int n = static_cast<int>(a.size());

    assert(m >= 0);
    for (const auto& line : a) {
        assert(static_cast<int>(line.size()) == m + 1);
    }

    vector<int> where(m, -1);
    int row = 0;

    for (int col = 0; col < m && row < n; ++col) {
        int sel = row;
        for (int i = row + 1; i < n; ++i) {
            if (abs(a[i][col]) > abs(a[sel][col])) {
                sel = i;
            }
        }

        if (abs(a[sel][col]) <= EPS) {
            // Khong co pivot du lon o cot nay.
            continue;
        }

        swap(a[sel], a[row]);
        where[col] = row;

        const double pivot = a[row][col];
        for (int j = col + 1; j <= m; ++j) {
            a[row][j] /= pivot;
        }
        a[row][col] = 1.0;

        for (int i = 0; i < n; ++i) {
            if (i == row) continue;

            const double factor = a[i][col];
            for (int j = col + 1; j <= m; ++j) {
                a[i][j] -= factor * a[row][j];
            }
            a[i][col] = 0.0;
        }

        ++row;
    }

    // Phat hien hang 0 = c, voi c khac 0 theo EPS.
    for (int i = 0; i < n; ++i) {
        bool allZero = true;
        for (int j = 0; j < m; ++j) {
            if (abs(a[i][j]) > EPS) {
                allZero = false;
                break;
            }
        }

        if (allZero && abs(a[i][m]) > EPS) {
            return {
                SystemType::NONE, row, where, {}, {}
            };
        }
    }

    vector<double> particular(m, 0.0);
    for (int col = 0; col < m; ++col) {
        if (where[col] != -1) {
            particular[col] = a[where[col]][m];
        }
    }

    vector<vector<double>> basis;
    for (int freeCol = 0; freeCol < m; ++freeCol) {
        if (where[freeCol] != -1) continue;

        vector<double> v(m, 0.0);
        v[freeCol] = 1.0;

        for (int col = 0; col < m; ++col) {
            if (where[col] != -1) {
                v[col] = -a[where[col]][freeCol];
            }
        }

        basis.push_back(move(v));
    }

    const SystemType type =
        (row == m ? SystemType::UNIQUE : SystemType::INFINITE);

    return {
        type, row, move(where), move(particular), move(basis)
    };
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<double>> a(n, vector<double>(m + 1));
    for (auto& line : a) {
        for (double& value : line) {
            cin >> value;
        }
    }

    auto result = solveLinear(a, m);

    if (result.type == SystemType::NONE) {
        cout << "NO SOLUTION\n";
        return 0;
    }

    if (result.type == SystemType::UNIQUE) {
        cout << "UNIQUE\n";
    } else {
        cout << "INFINITE\n";
    }

    // Dinh dang nay chi de minh hoa; khi nop bai phai theo de.
    cout << fixed << setprecision(10);
    for (int j = 0; j < m; ++j) {
        if (j) cout << ' ';
        cout << result.particular[j];
    }
    cout << '\n';

    // result.basis luu cac huong tu do neu can xuat toan bo nghiem.
}
~~~

### 7.1. Vì sao mã không bỏ qua các factor nhỏ?

Khi đã chọn được pivot, mã vẫn thực hiện phép khử cho mọi hàng khác. Một `factor` nhỏ có thể nhân với một phần tử rất lớn trong hàng pivot để tạo ra thay đổi đáng kể. Tự ý bỏ toàn bộ phép cập nhật chỉ vì `abs(factor) < EPS` có thể làm mất thay đổi đó.

Dù vậy, bản thân việc quyết định pivot bằng `EPS` vẫn là một xấp xỉ. Không nên diễn giải kết quả `rank` trong mã thành hạng chính xác nếu dữ liệu gần suy biến.

### 7.2. Độ phức tạp và giới hạn

Gọi \(r\le\min(n,m)\) là số pivot:

- Khử Gauss–Jordan: \(O(nmr)\).
- Trường hợp vuông \(n=m\): \(O(m^3)\).
- Lưu ma trận: \(O(nm)\).
- Dựng cơ sở: \(O(m(m-r))\) thời gian và bộ nhớ.

Nếu chỉ cần phân loại hoặc một nghiệm bất kỳ, có thể bỏ phần dựng `basis`. Với ma trận thưa rất lớn, khử trực tiếp có thể làm các phần tử 0 trở thành khác 0 và vượt giới hạn thời gian hoặc bộ nhớ. Khi đọc ràng buộc, cần kiểm tra kích thước ma trận trước khi chọn cách giải.

## 8. Số thực: phân biệt suy biến với gần suy biến

Trong số học chính xác, \(0\) và số khác \(0\) là hai trường hợp rõ ràng. Với `double`, phép trừ các số gần nhau có thể tạo ra sai số làm tròn; vì thế phép so sánh `value == 0.0` thường không phù hợp cho kết quả sau khử.

### 8.1. Một ví dụ không thể chữa chỉ bằng đổi tên biến

Xét:

\[
\begin{cases}
x+y=2,\\
x+(1+\delta)y=2+\delta.
\end{cases}
\]

Với mọi \(\delta\ne0\), hệ có nghiệm duy nhất \(x=y=1\).

Sau khử, phương trình thứ hai là:

\[
\delta y=\delta.
\]

Nếu \(\delta=10^{-12}\) nhưng dùng `EPS = 1e-10`, mã có thể coi hàng này là \(0=0\) và báo có ẩn tự do. Kết luận đó là phân loại theo ngưỡng số học, không phải kết luận chính xác về hệ được viết trên giấy.

### 8.2. Chọn pivot giúp gì?

Chọn hệ số có trị tuyệt đối lớn nhất trong phần còn lại của cột giúp tránh chia cho một số quá nhỏ khi có lựa chọn tốt hơn. Đó là **đổi hàng để chọn pivot**, không phải đổi cột.

Nếu đổi cột để chọn pivot, phải lưu hoán vị các ẩn rồi hoàn tác khi xuất nghiệm. Quên việc này có thể cho đúng tập giá trị nhưng gán sai tên ẩn.

Chọn pivot tốt thường cải thiện ổn định số, nhưng không biến hệ gần suy biến thành một hệ dễ phân loại chính xác.

### 8.3. Thang đo và kiểm tra phần dư

Ngưỡng tuyệt đối như trong mã giả định các con số có thang đo phù hợp. Chẳng hạn \(10^{-12}x=10^{-12}\) vẫn xác định \(x=1\), nhưng ngưỡng \(10^{-10}\) sẽ bỏ qua phương trình này.

Với dữ liệu nhiều thang đo, cần xem xét chuẩn hóa phương trình, dùng ngưỡng kết hợp tuyệt đối và tương đối dựa trên độ lớn dữ liệu, hoặc dùng thuật toán số học ổn định hơn. Không có một `EPS` cố định phù hợp cho mọi đề.

Giữ lại dữ liệu ban đầu để kiểm tra nghiệm riêng \(\hat x\):

\[
\rho_i=\sum_{j=0}^{m-1}A_{ij}\hat x_j-b_i.
\]

Một kiểm tra phần dư có xét thang đo là:

\[
|\rho_i|
\le
\tau_{\mathrm{abs}}
+\tau_{\mathrm{rel}}
\left(
|b_i|+\sum_j|A_{ij}|\,|\hat x_j|
\right).
\]

Hai ngưỡng \(\tau_{\mathrm{abs}},\tau_{\mathrm{rel}}\) phải được chọn theo dữ liệu và sai số đề cho phép.

Lưu ý:

- Phần dư nhỏ giúp xác nhận nghiệm xuất ra gần thỏa hệ.
- Nó **không chứng minh** hệ có nghiệm duy nhất.
- Với hệ gần suy biến, phần dư nhỏ không đảm bảo sai số của từng ẩn cũng nhỏ.
- Phần dư lớn sau khử số thực là dấu hiệu cần xem lại tính toán, không phải bằng chứng tự động rằng hệ chính xác vô nghiệm.
- Nếu phân loại chính xác là yêu cầu cốt lõi của đề, hãy chọn miền số học phù hợp thay vì chỉ điều chỉnh `EPS`.

## 9. Miền số học làm thay đổi cách triển khai

Các quy tắc về pivot và hạng ở trên áp dụng trực tiếp trên một **trường**. Cần xác định đề đang giải trên \(\mathbb R\), \(\mathbb Q\), \(\mathbb F_p\), hay một miền khác.

### 9.1. Hệ modulo số nguyên tố

Với modulo nguyên tố \(p\):

- So sánh với 0 là so sánh chính xác sau khi chuẩn hóa phần dư.
- Pivot khác 0 có nghịch đảo modulo \(p\).
- Thay phép chia cho pivot bằng nhân nghịch đảo của pivot.
- Hàng mâu thuẫn là tất cả hệ số bằng 0 modulo \(p\), nhưng vế phải khác 0 modulo \(p\).

Tiêu chuẩn hạng vẫn đúng. Tuy nhiên, khi \(r<m\), hệ nhất quán **không có vô số nghiệm** trên \(\mathbb F_p\). Nó có đúng:

\[
p^{m-r}
\]

nghiệm, vì mỗi ẩn tự do có \(p\) lựa chọn.

Tên trạng thái `INFINITE` trong mã số thực do đó phải đổi thành ý nghĩa “có ẩn tự do” hoặc “nhiều nghiệm” nếu chuyển sang trường hữu hạn.

Với \(p=2\), phép cộng và trừ đều là XOR. Gauss XOR thường dùng `bitset` để khử nhiều hệ số cùng lúc; việc kiểm tra hàng \(0=1\) và đếm \(m-r\) vẫn giữ nguyên.

### 9.2. Modulo hợp số không dùng máy móc cùng một thuật toán

Modulo 6, phần tử 2 khác 0 nhưng không có nghịch đảo. Ví dụ:

\[
2x\equiv2\pmod6
\]

có hai nghiệm \(x\equiv1,4\pmod6\). Không được “chia hai vế cho 2” như trong một trường rồi kết luận chỉ có \(x\equiv1\pmod6\).

Bài toán modulo hợp số cần xử lý thêm cấu trúc đồng dư, chẳng hạn tách theo các lũy thừa nguyên tố và ghép bằng định lý số dư Trung Hoa khi thích hợp. Đây không chỉ là thay kiểu số trong mã Gauss số thực.

### 9.3. Dữ liệu nguyên không có nghĩa nghiệm phải nguyên

Với hệ số nguyên, hệ:

\[
2x=1
\]

có nghiệm hữu tỉ và thực \(x=\tfrac12\), nhưng không có nghiệm nguyên.

Do đó:

- Nếu đề hỏi nghiệm thực hoặc hữu tỉ, phân loại bằng hạng trên trường tương ứng.
- Nếu đề bắt buộc nghiệm nguyên, hạng chỉ là một phần thông tin; cần thêm điều kiện chia hết hoặc phương pháp đại số số nguyên.
- Nếu cần phân loại chính xác trên \(\mathbb Q\), có thể dùng phân số chính xác hoặc khử tránh phân số với kiểu số đủ lớn. Phải tính đến tràn số và chi phí số nguyên lớn.
- Không được suy ra hạng chính xác trên \(\mathbb Q\) chỉ từ một modulo được chọn tùy ý, vì hạng có thể giảm khi lấy modulo.

## 10. Bộ ca kiểm thử nên tự tạo

Viết ca kiểm thử theo cấu trúc, không chỉ sinh ma trận ngẫu nhiên. Dưới đây đều xét nghiệm thực.

| Ca | Hệ hoặc cấu trúc | Kết quả cần có |
|---|---|---|
| Pivot đầu bằng 0 | \(y=2,\ x=3\) | Duy nhất \((3,2)\), cần đổi hàng |
| Hai phương trình độc lập | \(x+y=3,\ x-y=1\) | Duy nhất \((2,1)\) |
| Phương trình lặp | \(x+y=2,\ 2x+2y=4\) | Một tham số tự do |
| Mâu thuẫn do lặp | \(x+y=2,\ 2x+2y=5\) | Vô nghiệm |
| Cột đầu hoàn toàn 0 | \(y=2\), với hai ẩn \(x,y\) | \(x\) tự do, \(y=2\) |
| Toàn bộ hệ số 0 | \(0x+0y=0\) | Hai tham số tự do |
| Vế phải khác 0 | \(0x+0y=1\) | Vô nghiệm |
| Nhiều phương trình hơn ẩn | \(x=1,\ 2x=2,\ 3x=3\) | Duy nhất \(x=1\) |
| Thiếu phương trình | \(x+y+z=0\) | Hai tham số tự do |
| Thuần nhất thiếu hạng | \(x-y=0,\ 2x-2y=0\) | \((x,y)=t(1,1)\) |
| Gần suy biến | Hệ có \(\delta\) ở phần 8 | Kiểm tra giới hạn của ngưỡng số học |

Nếu định dạng đầu vào cho phép:

- Không có phương trình và \(m>0\): mọi vectơ đều là nghiệm, có \(m\) tham số.
- Không có ẩn: chỉ cần kiểm tra mọi phương trình \(0=b_i\). Nếu tất cả \(b_i=0\), có đúng một nghiệm là vectơ rỗng; ngược lại vô nghiệm.

### Tự tạo dữ liệu có lời giải biết trước

Chọn một vectơ \(x^\*\), chọn các hàng của \(A\), rồi tính \(b=Ax^\*\). Hệ tạo ra chắc chắn nhất quán, nhưng không nhất thiết có nghiệm duy nhất.

Để tạo trường hợp dư thừa, thêm một hàng là tổ hợp tuyến tính của các hàng cũ và áp dụng **cùng tổ hợp** cho vế phải.

Để tạo mâu thuẫn có kiểm soát, thêm một bản sao của một phương trình nhưng đổi riêng vế phải. Khi đó khử hai phương trình sẽ tạo hàng \(0=c\ne0\).

Với kết quả có tham số, kiểm tra thêm:

1. \(Ax^{(0)}=b\).
2. \(Av^{(f)}=0\) cho từng vectơ cơ sở.
3. Số vectơ cơ sở bằng \(m-r\).
4. Chọn vài bộ tham số và thế lại vào hệ ban đầu.

Trong kiểm thử số thực, dùng so sánh theo sai số phù hợp, không so sánh chuỗi in ra. Với phân số chính xác hoặc trường hữu hạn, có thể kiểm tra bằng đẳng thức chính xác.

## 11. Liên hệ với bài toán ràng buộc

Giả sử các biến \(x_u\) biểu diễn giá trị ở các đỉnh, còn ràng buộc có dạng:

\[
x_v-x_u=w.
\]

Nếu một nhóm đỉnh liên thông không được cố định giá trị tuyệt đối, cộng cùng một hằng số vào mọi \(x_u\) trong nhóm không làm đổi các hiệu. Đây là một hướng tự do của hệ.

- Những ràng buộc nhất quán có thể vẫn cho nhiều nghiệm.
- Nếu tổng chênh lệch quanh một chu trình mâu thuẫn, hệ vô nghiệm.
- Cố định một biến trong mỗi thành phần nhất quán sẽ loại bỏ tự do dịch chuyển của thành phần đó.

Mô hình tuyến tính giúp hiểu bản chất, nhưng với dạng ràng buộc hiệu đơn giản này, duyệt đồ thị hoặc DSU có trọng số thường hiệu quả hơn dựng ma trận rồi khử \(O(m^3)\). Trong thi đấu, nhận ra cấu trúc đặc biệt có thể quan trọng hơn việc có sẵn một bộ giải tổng quát.

## 12. Danh sách kiểm tra trước khi nộp

- Đã xác định đúng số phương trình, số ẩn và miền nghiệm chưa?
- Có tìm pivot bằng đổi hàng, thay vì chỉ nhìn đường chéo không?
- Khi thiếu pivot ở một cột, có bỏ qua cột mà không tăng hàng không?
- Mọi phép biến đổi có cập nhật cả cột vế phải không?
- Có kiểm tra hàng \(0=c\ne0\) trước khi xuất nghiệm không?
- Có phân biệt ẩn pivot và ẩn tự do bằng `where` không?
- Với hệ nhất quán, số tham số có bằng \(m-r\) không?
- Nếu dùng số thực, ngưỡng có phù hợp thang đo và độ chính xác đề yêu cầu không?
- Nếu dùng modulo, phép chia có thực sự hợp lệ trong miền đó không?
- Thời gian \(O(nm\min(n,m))\), bộ nhớ và định dạng đầu ra có đáp ứng hệ thống chấm không?

**Điểm cần nhớ:** pivot bằng 0 không tự động nghĩa là vô nghiệm; ma trận suy biến không tự động nghĩa là vô nghiệm; một nghiệm tìm được không tự động nghĩa là nghiệm duy nhất. Hãy kiểm tra mâu thuẫn trước, rồi dùng hạng và số ẩn tự do để quyết định cấu trúc tập nghiệm.

