# Giải hệ tuyến tính bằng khử Gauss

## Mục tiêu và phạm vi

Trong lập trình thi đấu, khử Gauss giúp giải một hệ phương trình tuyến tính khi các phương trình được cho trực tiếp hoặc được lập từ mô hình của bài toán. Sau bài này, bạn cần làm được bốn việc:

- Chuyển hệ phương trình thành ma trận mở rộng, kể cả khi số phương trình khác số ẩn.
- Phân biệt hệ vô nghiệm, có nghiệm duy nhất và có vô số nghiệm.
- Cài đặt khử Gauss trên số thực, đồng thời hiểu khi nào phải chuyển sang tính toán modulo.
- Chọn thuật toán theo ràng buộc, tạo ca kiểm thử và tìm nguyên nhân của các kết quả WA, TLE hoặc sai số.

Bài tập trung vào hệ tuyến tính dày và phương pháp Gauss/Gauss–Jordan cơ bản. Nó không mặc định rằng mọi hệ đều vuông, mọi phần tử đường chéo đều khác không hoặc mọi phép chia đều hợp lệ.

## 1. Từ phương trình đến ma trận

Một hệ gồm $m$ phương trình và $n$ ẩn có dạng:

$$
\begin{aligned}
a_{11}x_1+\cdots+a_{1n}x_n&=b_1,\\
&\vdots\\
a_{m1}x_1+\cdots+a_{mn}x_n&=b_m.
\end{aligned}
$$

Viết gọn:

$$
Ax=b,\qquad A\in\mathbb{R}^{m\times n}.
$$

Thay vì lưu riêng từng phương trình, ta thường lưu ma trận mở rộng:

$$
[A\mid b]=
\begin{bmatrix}
a_{11}&\cdots&a_{1n}&b_1\\
\vdots&&\vdots&\vdots\\
a_{m1}&\cdots&a_{mn}&b_m
\end{bmatrix}.
$$

Trong code chỉ số từ $0$, mỗi hàng có $n+1$ phần tử. Cột $0,\ldots,n-1$ là hệ số của các ẩn; cột $n$ là vế phải. **Không được chọn cột vế phải làm cột pivot của ma trận hệ số.**

Ví dụ:

$$
\begin{cases}
2x+y-z=8,\\
-3x-y+2z=-11,\\
-2x+y+2z=-3
\end{cases}
\quad\longleftrightarrow\quad
\begin{bmatrix}
2&1&-1&8\\
-3&-1&2&-11\\
-2&1&2&-3
\end{bmatrix}.
$$

Trước khi cài đặt, phải xác định miền giá trị:

| Đề bài yêu cầu | Cách tính phù hợp |
|---|---|
| Nghiệm thực, chấp nhận sai số | Số thực và pivoting |
| Nghiệm trong modulo một số nguyên tố | Phép toán trường modulo và nghịch đảo |
| Hệ trên bit, cộng là XOR | Khử Gauss trên $\mathrm{GF}(2)$ |
| Phân số chính xác | Số hữu tỉ hoặc phương pháp số học chính xác thích hợp |

Một hệ có hệ số nguyên không có nghĩa là nghiệm nguyên. Chẳng hạn $2x=1$ có nghiệm thực $x=1/2$, nhưng không có nghiệm nguyên.

## 2. Vì sao được phép khử?

Ba phép biến đổi hàng cơ bản bảo toàn tập nghiệm trên một trường:

1. Đổi chỗ hai phương trình.
2. Nhân một phương trình với một số khác không.
3. Cộng một bội của phương trình này vào phương trình khác.

Ví dụ, từ hai phương trình $E_1=0$ và $E_2=0$, thay $E_2$ bởi $E_2-cE_1$ không làm đổi tập nghiệm. Phép biến đổi có thể đảo ngược bằng cách cộng lại $cE_1$.

Phải áp dụng phép biến đổi cho **toàn bộ phương trình**, bao gồm vế phải. Nếu chỉ sửa các hệ số trong $A$ mà quên $b$, ta đã tạo ra một hệ khác.

### Pivot là gì?

Pivot là phần tử khác không được chọn để loại một ẩn khỏi các hàng khác. Khi xét cột $c$ và hàng pivot tiếp theo là $r$:

- Chỉ tìm hàng ứng viên trong đoạn $r,\ldots,m-1$.
- Nếu không có ứng viên khác không, bỏ qua cột $c$.
- Nếu có, đổi hàng đó lên hàng $r$, rồi khử theo pivot.

Số hàng pivot không nhất thiết bằng số cột đã xét. Đây là lý do phải dùng hai biến riêng: một biến cho cột, một biến cho hàng pivot tiếp theo.

## 3. Gauss và Gauss–Jordan

Hai phiên bản dùng cùng ý tưởng:

| Phiên bản | Khử ở đâu? | Lấy nghiệm thế nào? |
|---|---|---|
| Gauss | Chỉ khử các hàng phía dưới pivot | Thế ngược từ hàng cuối |
| Gauss–Jordan | Khử cả phía trên và phía dưới pivot | Đọc nghiệm trực tiếp khi cho các ẩn tự do bằng $0$ |

Gauss thường ít phép toán hơn. Gauss–Jordan thuận tiện khi cần phân loại hệ và biểu diễn các ẩn theo biến tự do. Cả hai đều có độ phức tạp bậc ba với hệ vuông dày.

Bài này dùng Gauss–Jordan trong code để giữ việc theo dõi pivot và nghiệm tổng quát rõ ràng.

### 3.1. Một lượt khử bằng tay

Với ví dụ ba ẩn ở trên, chọn $2$ ở hàng đầu làm pivot:

$$
R_2\leftarrow R_2+\frac32R_1,\qquad
R_3\leftarrow R_3+R_1.
$$

Ta được:

$$
\begin{bmatrix}
2&1&-1&8\\
0&1/2&1/2&1\\
0&2&1&5
\end{bmatrix}.
$$

Tiếp tục:

$$
R_3\leftarrow R_3-4R_2
\quad\Rightarrow\quad
\begin{bmatrix}
2&1&-1&8\\
0&1/2&1/2&1\\
0&0&-1&1
\end{bmatrix}.
$$

Thế ngược:

- $-z=1$, nên $z=-1$.
- $\frac12y+\frac12z=1$, nên $y=3$.
- $2x+y-z=8$, nên $x=2$.

Đây là trình tự thuận tiện để tính tay. Bản số thực trong code sẽ chọn hàng có trị tuyệt đối pivot lớn nhất trong các hàng còn lại, nên ma trận trung gian có thể khác nhưng nghiệm vẫn là $(2,3,-1)$.

## 4. Thuật toán Gauss–Jordan cho hệ chữ nhật

Gọi $r$ là hàng sẽ nhận pivot tiếp theo. Ban đầu $r=0$.

Duyệt từng cột $c$ từ $0$ đến $n-1$:

1. Tìm hàng $p\ge r$ có trị tuyệt đối phần tử tại cột $c$ lớn nhất.
2. Nếu giá trị tốt nhất được xem là $0$, cột này không tạo pivot; chuyển sang cột tiếp theo.
3. Đổi hàng $p$ với hàng $r$.
4. Chia hàng $r$ cho pivot để phần tử pivot thành $1$.
5. Với mọi hàng $i\ne r$, trừ đi $a_{ic}$ lần hàng $r$, để phần tử cột $c$ của hàng $i$ thành $0$.
6. Ghi nhận cột $c$ có pivot tại hàng $r$, rồi tăng $r$.

Dùng mảng $where$:

$$
where[c]=
\begin{cases}
\text{hàng chứa pivot của cột }c,&\text{nếu có},\\
-1,&\text{nếu không có}.
\end{cases}
$$

Nếu $where[c]=-1$, ẩn $x_c$ là ẩn tự do khi hệ có nghiệm.

### 4.1. Vì sao không dùng cùng một chỉ số cho hàng và cột?

Xét:

$$
0x+y=2.
$$

Cột của $x$ không có pivot, nhưng vẫn phải tiếp tục xét cột của $y$ tại hàng $0$. Kết quả đúng:

- $where[0]=-1$.
- $where[1]=0$.
- $x$ tự do, $y=2$.

Nếu bỏ cả hàng lẫn cột khi không tìm thấy pivot, thuật toán có thể bỏ mất phương trình này.

### 4.2. Tính đúng đắn trong số học chính xác

Có thể kiểm tra thuật toán qua các bất biến:

- Các hàng hiện tại luôn mô tả một hệ tương đương hệ ban đầu.
- Mỗi cột đã chọn pivot có một hàng pivot riêng.
- Trong Gauss–Jordan, cột pivot có giá trị $1$ tại hàng của nó và $0$ tại các hàng khác.
- Khi xử lý cột mới, các phép khử không phá các cột pivot trước đó, vì hàng pivot mới có giá trị $0$ ở những cột ấy.

Sau khi xét hết các cột hệ số, số pivot bằng hạng của $A$. Những hàng không có pivot chỉ còn khả năng biểu diễn một đẳng thức $0=0$ hoặc một mâu thuẫn $0=d$ với $d\ne0$.

Với số thực máy, các lập luận này được thực hiện gần đúng thông qua ngưỡng sai số, không phải bằng phép so sánh bằng tuyệt đối.

## 5. Phân loại nghiệm

Gọi $\operatorname{rank}(A)=r$.

### 5.1. Hệ vô nghiệm

Nếu sau khử có hàng:

$$
[0\quad0\quad\cdots\quad0\mid d],\qquad d\ne0,
$$

thì hệ yêu cầu $0=d$, nên vô nghiệm.

Ví dụ:

$$
\begin{cases}
x+y=1,\\
2x+2y=3.
\end{cases}
$$

Lấy phương trình thứ hai trừ hai lần phương trình đầu:

$$
0=1.
$$

Dưới góc nhìn hạng, hệ có nghiệm khi và chỉ khi:

$$
\operatorname{rank}(A)=\operatorname{rank}([A\mid b]).
$$

### 5.2. Có nghiệm duy nhất

Nếu không có hàng mâu thuẫn và $r=n$, mọi ẩn đều có pivot. Hệ có đúng một nghiệm.

Không cần $m=n$. Một hệ có nhiều phương trình hơn số ẩn vẫn có nghiệm duy nhất nếu các phương trình bổ sung nhất quán.

Ví dụ:

$$
\begin{cases}
x+y=3,\\
x-y=1,\\
2x=4
\end{cases}
$$

có nghiệm duy nhất $(x,y)=(2,1)$. Phương trình cuối không bổ sung một hướng độc lập mới.

### 5.3. Có vô số nghiệm trên số thực

Nếu hệ nhất quán và $r<n$, có $n-r$ ẩn tự do.

Ví dụ:

$$
\begin{cases}
x+2y-z=3,\\
2x+4y-2z=6.
\end{cases}
$$

Hai phương trình phụ thuộc tuyến tính, nên chỉ có một pivot. Đặt $y=s$, $z=t$:

$$
x=3-2s+t.
$$

Nghiệm tổng quát:

$$
\begin{bmatrix}x\\y\\z\end{bmatrix}
=
\begin{bmatrix}3\\0\\0\end{bmatrix}
+s\begin{bmatrix}-2\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\0\\1\end{bmatrix},
\qquad s,t\in\mathbb{R}.
$$

Nếu đề chỉ yêu cầu **một nghiệm bất kỳ**, có thể cho mọi ẩn tự do bằng $0$, rồi lấy các ẩn pivot bằng vế phải ở hàng tương ứng.

Nếu đề yêu cầu toàn bộ nghiệm hoặc cơ sở không gian nghiệm, một vector nghiệm riêng là chưa đủ.

### 5.4. Các kết luận nhanh từ kích thước

- Nếu $m<n$, hệ nhất quán không thể có nghiệm duy nhất.
- Nếu $m\ge n$, vẫn có thể có ít pivot hơn $n$.
- Ma trận toàn số $0$ với vế phải toàn $0$ cho mọi ẩn tự do.
- Chỉ một hàng $0=\text{số khác }0$ đã đủ kết luận vô nghiệm.

Các kết luận này giúp phát hiện giả định sai trước khi viết code.

## 6. Cài đặt C++17 trên số thực

Chương trình minh họa nhận:

- Dòng đầu: $m,n$, với $m,n\ge1$.
- $m$ dòng tiếp theo: mỗi dòng gồm $n$ hệ số và một vế phải.

Quy ước đầu ra của chương trình này:

- NONE: hệ vô nghiệm.
- UNIQUE: nghiệm duy nhất.
- INFINITE: có vô số nghiệm; dòng tiếp theo in một nghiệm riêng.

Đây là quy ước minh họa, **không phải định dạng chung của các hệ thống chấm**. Khi nộp bài, phải đổi đầu ra đúng yêu cầu đề.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

using ld = long double;

// Phu hop cho du lieu co thang do vua phai, khong qua kem dieu kien.
// Khong co mot EPS co dinh nao dung cho moi bo du lieu.
constexpr ld EPS = 1e-12L;

enum class Kind {
    NONE,
    UNIQUE,
    INFINITE
};

struct GaussResult {
    Kind kind;
    int rankA;
    vector<ld> x;  // Mot nghiem; rong neu vo nghiem.
};

GaussResult gaussJordan(vector<vector<ld>> a, int n) {
    const int m = static_cast<int>(a.size());
    vector<int> where(n, -1);
    int row = 0;

    for (int col = 0; col < n && row < m; ++col) {
        int selected = row;
        for (int i = row + 1; i < m; ++i) {
            if (fabs(a[i][col]) > fabs(a[selected][col])) {
                selected = i;
            }
        }

        // Khong tang row khi cot nay khong co pivot.
        if (fabs(a[selected][col]) <= EPS) {
            continue;
        }

        swap(a[selected], a[row]);

        const ld pivot = a[row][col];
        for (int j = col; j <= n; ++j) {
            a[row][j] /= pivot;
        }
        a[row][col] = 1;

        // Khu ca phia tren va phia duoi pivot.
        for (int i = 0; i < m; ++i) {
            if (i == row) {
                continue;
            }

            const ld factor = a[i][col];
            if (factor == 0) {
                continue;
            }

            for (int j = col + 1; j <= n; ++j) {
                a[i][j] -= factor * a[row][j];
            }
            a[i][col] = 0;
        }

        where[col] = row;
        ++row;
    }

    // Tim mot hang 0 = d voi d khac 0.
    for (int i = 0; i < m; ++i) {
        bool allZero = true;
        for (int j = 0; j < n; ++j) {
            if (fabs(a[i][j]) > EPS) {
                allZero = false;
                break;
            }
        }

        if (allZero && fabs(a[i][n]) > EPS) {
            return {Kind::NONE, row, {}};
        }
    }

    // Chon moi an tu do bang 0.
    vector<ld> x(n, 0);
    for (int col = 0; col < n; ++col) {
        if (where[col] != -1) {
            x[col] = a[where[col]][n];
        }
    }

    Kind kind = (row == n ? Kind::UNIQUE : Kind::INFINITE);
    return {kind, row, x};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int m, n;
    cin >> m >> n;

    vector<vector<ld>> a(m, vector<ld>(n + 1));
    for (int i = 0; i < m; ++i) {
        for (int j = 0; j <= n; ++j) {
            cin >> a[i][j];
        }
    }

    GaussResult result = gaussJordan(a, n);

    if (result.kind == Kind::NONE) {
        cout << "NONE\n";
        return 0;
    }

    cout << (result.kind == Kind::UNIQUE ? "UNIQUE\n" : "INFINITE\n");
    cout << fixed << setprecision(15);
    for (int j = 0; j < n; ++j) {
        if (j > 0) {
            cout << ' ';
        }
        cout << result.x[j];
    }
    cout << '\n';
}
~~~

### 6.1. Những chi tiết quan trọng trong code

- Hàm nhận ma trận bằng giá trị, nên bản sao được khử, còn ma trận đầu vào của bên gọi được giữ lại để kiểm tra nghiệm.
- Vòng lặp cột chỉ đến $n-1$, nhưng phép biến đổi hàng phải đi đến cột $n$ để cập nhật vế phải.
- $where$ lưu vị trí pivot theo **cột**, không theo thứ tự hàng.
- Với mỗi cột có pivot, việc khử được thực hiện trên mọi hàng khác.
- Việc gán phần tử vừa khử bằng $0$ tránh giữ lại phần dư rất nhỏ ở chính vị trí ấy.
- Điều kiện bỏ qua hệ số khử trong code là bằng $0$ đúng nghĩa. Không tùy tiện bỏ một hệ số nhỏ chỉ vì nó nhỏ hơn EPS: khi nhân với phần tử lớn của hàng pivot, ảnh hưởng của nó có thể vẫn đáng kể.
- Trong số học chính xác, các cột trước cột pivot mới đã bằng $0$ tại hàng pivot mới, nên chỉ cần cập nhật đoạn cột từ pivot trở đi. Với số thực, những giá trị đã được xem như $0$ là một phần của phép xấp xỉ.

Nếu cần xuất dạng tham số, có thể giữ lại ma trận đã khử cùng $where$, thay vì chỉ trả một nghiệm như chương trình này.

### 6.2. Đọc nghiệm tổng quát từ kết quả Gauss–Jordan

Gọi $F$ là tập các cột không có pivot. Với mỗi $f\in F$, đặt $x_f=t_f$. Nếu cột $c$ có pivot tại hàng $r=where[c]$, hàng đó có dạng:

$$
x_c+\sum_{f\in F}a_{rf}x_f=b_r.
$$

Do đó:

$$
x_c=b_r-\sum_{f\in F}a_{rf}t_f.
$$

Muốn tạo vector cơ sở ứng với một ẩn tự do $f$:

1. Đặt thành phần $f$ bằng $1$.
2. Đặt các thành phần tự do khác bằng $0$.
3. Với mỗi cột pivot $c$, đặt thành phần $c$ bằng $-a_{where[c],f}$.

Các vector này là nghiệm của hệ thuần nhất $Ax=0$. Cộng các tổ hợp tuyến tính của chúng vào một nghiệm riêng sẽ cho toàn bộ nghiệm của $Ax=b$.

## 7. Sai số: điều kiện áp dụng của bản số thực

### 7.1. Không kiểm tra số thực bằng đúng tuyệt đối

Sau nhiều phép chia và trừ, giá trị lý thuyết bằng $0$ có thể được lưu thành một số rất nhỏ. Nếu dùng phép so sánh bằng $0$ để quyết định có pivot hay không, chương trình có thể chọn một pivot thực chất chỉ là nhiễu tính toán.

Ngược lại, EPS quá lớn có thể xóa mất một hệ số nhỏ nhưng có ý nghĩa. Ví dụ:

$$
10^{-14}x=10^{-14}
$$

có nghiệm $x=1$, nhưng một thuật toán dùng ngưỡng tuyệt đối $10^{-12}$ có thể coi cả hàng là $0=0$.

Vì vậy, EPS trong code minh họa chỉ phù hợp khi dữ liệu có thang đo vừa phải và không quá gần suy biến. Không nên sao chép nó như một hằng số đúng cho mọi đề.

### 7.2. Partial pivoting giúp gì?

Trong cột hiện tại, chọn phần tử có trị tuyệt đối lớn nhất trong các hàng còn lại. Cách này tránh chia cho một phần tử rất nhỏ khi đang có lựa chọn tốt hơn trong cùng cột.

Nó cải thiện độ ổn định, nhưng không biến một hệ gần suy biến thành một hệ dễ giải.

Ví dụ:

$$
\begin{cases}
x+y=2,\\
x+(1+\delta)y=2+\delta
\end{cases}
$$

với $\delta$ rất nhỏ. Khi $\delta\ne0$, nghiệm lý thuyết là $(1,1)$. Nhưng sai lệch rất nhỏ trong dữ liệu hoặc làm tròn có thể làm nghiệm thay đổi đáng kể.

### 7.3. Các biện pháp cần cân nhắc

- Dùng kiểu số thực đủ chính xác cho yêu cầu đề; không mặc định mọi nền tảng đều cho long double nhiều chữ số hơn double.
- Xem phạm vi hệ số và dung sai chấm trước khi chọn ngưỡng.
- Có thể chuẩn hóa từng phương trình theo độ lớn các hệ số để giảm chênh lệch thang đo, nhưng vẫn phải xử lý hàng có toàn hệ số $0$ và vẫn có thể gặp hệ kém điều kiện.
- Ngưỡng tương đối theo thang đo hàng/cột có thể phù hợp hơn ngưỡng tuyệt đối, nhưng phải thiết kế nhất quán.
- Nếu đề yêu cầu số học chính xác, hãy dùng đúng miền số học thay vì hy vọng tăng số chữ số in sẽ sửa được lỗi.

In nhiều chữ số chỉ giảm mất mát ở bước xuất, không sửa sai số đã phát sinh khi khử.

### 7.4. Kiểm tra nghiệm trên hệ ban đầu

Giữ bản gốc $A,b$ và tính phần dư:

$$
e_i=\sum_{j=0}^{n-1}A_{ij}x_j-b_i.
$$

Một chỉ số tương đối hữu ích khi tự kiểm tra là:

$$
\eta=
\max_i
\frac{|e_i|}
{1+|b_i|+\sum_j|A_{ij}x_j|}.
$$

$\eta$ nhỏ cho biết nghiệm thỏa các phương trình theo một phép đo sai số chuẩn hóa. Tuy nhiên, với hệ kém điều kiện, phần dư nhỏ vẫn không đảm bảo nghiệm gần nghiệm thật theo sai số từng tọa độ.

Không tự đổi kết luận thành “vô nghiệm” chỉ vì một phép kiểm tra phần dư thất bại. Đó cũng có thể là dấu hiệu phương pháp số thực hoặc ngưỡng đang không phù hợp.

## 8. Khử Gauss modulo số nguyên tố

Nếu đề hỏi nghiệm trong $\mathbb{F}_p$ với $p$ nguyên tố, mọi phép toán được thực hiện modulo $p$.

Các thay đổi so với số thực:

- Kiểm tra pivot bằng $0$ chính xác, không dùng EPS.
- Không có khái niệm chọn pivot lớn nhất theo trị tuyệt đối; chọn bất kỳ hàng có pivot khác $0$.
- Chia cho pivot $v$ bằng cách nhân với nghịch đảo $v^{-1}\pmod p$.
- Chuẩn hóa phép trừ để kết quả thuộc $[0,p-1]$.

Với $v\not\equiv0\pmod p$, định lý Fermat cho:

$$
v^{-1}\equiv v^{p-2}\pmod p.
$$

Đoạn giả mã chuẩn hóa và khử tại cột $c$:

~~~text
Chọn hàng p >= r sao cho a[p][c] != 0
Nếu không có: bỏ qua cột c
Đổi hàng p và r
inv = powmod(a[r][c], prime - 2, prime)
Với j từ c đến n:
    a[r][j] = a[r][j] * inv mod prime
Với từng i khác r:
    factor = a[i][c]
    Với j từ c đến n:
        a[i][j] = (a[i][j] - factor * a[r][j]) mod prime
    Chuẩn hóa các giá trị âm
~~~

Phải dùng kiểu trung gian đủ rộng cho tích. Việc hai số đều nhỏ hơn modulo không đảm bảo tích của chúng vừa kiểu số đang dùng. Tùy giới hạn và trình biên dịch, có thể cần số nguyên rộng hơn hoặc phép nhân modulo an toàn.

Ví dụ modulo $5$:

$$
\begin{cases}
x+y\equiv1,\\
2x+3y\equiv4.
\end{cases}
$$

Trừ hai lần phương trình đầu khỏi phương trình thứ hai:

$$
y\equiv2,\qquad x\equiv1-2\equiv4\pmod5.
$$

Nghiệm là $(4,2)$ trong $\mathbb{F}_5$.

### 8.1. Đếm nghiệm trên trường hữu hạn

Nếu hệ nhất quán, có $n-r$ ẩn tự do. Mỗi ẩn tự do có $p$ lựa chọn, nên số nghiệm là:

$$
p^{n-r}.
$$

Đây là số nghiệm **hữu hạn**, không phải “vô số nghiệm” như trên $\mathbb{R}$. Nếu hệ mâu thuẫn thì số nghiệm bằng $0$.

Nếu đề yêu cầu số lượng lấy modulo một số khác, dùng lũy thừa nhanh để tính kết quả theo modulo đầu ra. Đừng nhầm modulo của miền nghiệm với modulo để in số lượng.

### 8.2. Vì sao modulo hợp số không thay trực tiếp được?

Trong modulo hợp số, một phần tử khác $0$ có thể không có nghịch đảo.

Ví dụ modulo $6$:

$$
2x\equiv2\pmod6
$$

có hai nghiệm $x\equiv1$ và $x\equiv4$. Không được “chia cả hai vế cho $2$ modulo $6$” bằng công thức nghịch đảo Fermat.

Vì vậy, Gauss trường như trên không phải lời giải tổng quát cho hệ đồng dư modulo hợp số.

### 8.3. Trường hợp $\mathrm{GF}(2)$

Trên $\mathrm{GF}(2)$:

- Phần tử chỉ là $0$ hoặc $1$.
- Pivot khác $0$ luôn bằng $1$.
- Cộng và trừ đều là XOR.

Một phép khử hàng trở thành XOR hai hàng. Có thể đóng gói hàng bằng bitset để xử lý nhiều cột trong một phép toán máy. Vẫn phải giữ riêng cột vế phải, đếm pivot và kiểm tra hàng mâu thuẫn.

## 9. Phân tích ràng buộc và độ phức tạp

Gọi $r$ là số pivot được chọn.

- Mỗi pivot khử tối đa $m$ hàng, mỗi hàng có tối đa $n+1$ phần tử.
- Tổng thời gian của bản cơ bản được chặn bởi $O(mn\min(m,n))$.
- Với $m=n$, thời gian là $O(n^3)$.
- Bộ nhớ lưu ma trận là $O(mn)$, cộng $O(n)$ cho thông tin pivot và nghiệm.

Code nhận ma trận bằng giá trị nên giữ thêm một bản sao cỡ $O(mn)$; bậc độ phức tạp không đổi, nhưng hệ số bộ nhớ tăng.

Nếu dựng tường minh toàn bộ cơ sở không gian nghiệm, riêng đầu ra đó có thể cần $O(n(n-r))$ bộ nhớ và thời gian để ghi các thành phần.

### Khi nào nên chọn khử Gauss?

- Hệ dày, kích thước vừa phải và không có cấu trúc đặc biệt: Gauss là ứng viên tự nhiên.
- Số ẩn lên đến hàng chục hoặc vài trăm: nên ước lượng số phép toán cụ thể cùng giới hạn thời gian.
- Số ẩn rất lớn: không mặc định thuật toán bậc ba sẽ qua được.
- Ma trận thưa: khử có thể làm xuất hiện nhiều phần tử khác $0$ mới, nên lưu thưa ban đầu chưa chắc giúp đủ.
- Hệ tam giác, ba đường chéo hoặc có cấu trúc chuyên biệt: nên tận dụng cấu trúc trước khi dùng Gauss tổng quát.
- Hệ nhị phân lớn: cân nhắc Gauss XOR với biểu diễn đóng gói bit.

Với trường modulo và nghịch đảo tính bằng lũy thừa nhanh, còn có chi phí tính nghịch đảo cho các pivot. Không nên coi chi phí phép chia số thực và phép nghịch đảo modulo là giống nhau.

## 10. Nhận diện mô hình trong bài thi

### 10.1. Hệ phương trình được cho trực tiếp

Đây là trường hợp rõ nhất. Cần đọc kỹ:

- Có bảo đảm nghiệm duy nhất không?
- Số phương trình có bằng số ẩn không?
- Hệ số và nghiệm thuộc miền nào?
- Chỉ cần một nghiệm, toàn bộ nghiệm hay số lượng nghiệm?

Nếu đề bảo đảm duy nhất, vẫn nên có cơ chế phát hiện pivot không tìm được để hỗ trợ tự kiểm tra.

### 10.2. Kỳ vọng trên các trạng thái

Giả sử từ trạng thái $i$, ta trả chi phí $c_i$, rồi chuyển sang $j$ với xác suất $P_{ij}$. Phương trình kỳ vọng thường có dạng:

$$
E_i=c_i+\sum_jP_{ij}E_j.
$$

Chuyển vế:

$$
E_i-\sum_jP_{ij}E_j=c_i.
$$

Đây là hệ tuyến tính theo các ẩn $E_i$.

Tuy nhiên, phải lập điều kiện biên cho trạng thái kết thúc và kiểm tra mô hình có kỳ vọng hữu hạn hay không. Một thành phần trạng thái không thể đi tới kết thúc có thể làm giả định nghiệm hữu hạn bị sai. “Nhìn thấy phương trình tuyến tính” chưa đủ để kết luận cứ khử là có đáp án hợp lệ.

### 10.3. Tìm hệ số đa thức

Nếu:

$$
f(t)=c_0+c_1t+\cdots+c_{k-1}t^{k-1},
$$

mỗi dữ kiện $f(t_i)=y_i$ tạo một phương trình tuyến tính theo các hệ số $c_j$.

Gauss có thể giải hệ nhỏ. Nhưng với kích thước lớn, cấu trúc nội suy có thể cho phương pháp tốt hơn; không nên bỏ qua ràng buộc chỉ vì đã lập được một ma trận.

## 11. Tự tạo ca kiểm thử

Không chỉ thử một hệ vuông có nghiệm duy nhất. Một bộ kiểm thử nhỏ cần cố tình tác động đến từng nhánh của thuật toán.

| Ca kiểm thử | Hệ hoặc đặc điểm | Kết quả cần kiểm tra |
|---|---|---|
| Cần đổi hàng | $y=2,\ x+y=3$ | Duy nhất: $x=1,y=2$ |
| Cột đầu không có pivot | $0x+y=2$ | Một ẩn tự do, không bỏ mất hàng |
| Phương trình phụ thuộc | $x+2y-z=3,\ 2x+4y-2z=6$ | Hai ẩn tự do |
| Mâu thuẫn | $x+y=1,\ 2x+2y=3$ | Vô nghiệm |
| Toàn hệ số và vế phải bằng $0$ | Hai phương trình $0x+0y=0$ | Mọi cặp $(x,y)$ là nghiệm |
| Hàng vô lý độc lập | $0x+0y=1$ | Vô nghiệm ngay cả khi hàng khác hợp lệ |
| Thừa phương trình nhất quán | $x+y=3,\ x-y=1,\ 2x=4$ | Duy nhất: $(2,1)$ |
| Khác thang đo | Nhân một phương trình với hệ số rất nhỏ hoặc lớn | Phát hiện hạn chế của EPS |
| Gần suy biến | Hai phương trình gần phụ thuộc | Quan sát độ nhạy, không chỉ số chữ số in |
| Modulo nguyên tố | Hệ ví dụ modulo $5$ | Nghiệm $(4,2)$ |

### Sinh test có nghiệm biết trước

1. Chọn một vector $x^\ast$.
2. Sinh ma trận $A$.
3. Tính $b=Ax^\ast$ trong đúng miền số học.
4. Giải hệ rồi thay nghiệm trả về vào các phương trình ban đầu.

Lưu ý: sinh $b=Ax^\ast$ chỉ bảo đảm hệ có nghiệm, **không bảo đảm nghiệm duy nhất**. Nếu $A$ thiếu hạng, nghiệm trả về khác $x^\ast$ vẫn có thể hoàn toàn đúng.

Có thể chủ động tạo hàng phụ thuộc bằng cách thêm một tổ hợp tuyến tính của các hàng cũ. Để tạo mâu thuẫn chính xác, thêm hai phương trình có cùng vế trái nhưng vế phải khác nhau. Với số thực, chọn dữ kiện đủ rõ để mâu thuẫn không bị lẫn với nhiễu làm tròn.

Với hệ modulo rất nhỏ, có thể liệt kê toàn bộ $p^n$ vector để đối chiếu tập nghiệm và số lượng nghiệm. Đây là cách hữu ích để bắt lỗi dấu âm, nghịch đảo và đếm biến tự do.

## 12. Đọc kết quả từ hệ thống chấm để sửa lỗi

### WA ở test thường

Kiểm tra trước các lỗi logic phổ biến:

- Quên cập nhật vế phải khi biến đổi hàng.
- Dùng cột $n$ như một cột ẩn.
- Tăng hàng pivot khi bỏ qua cột không có pivot.
- Không đổi hàng khi phần tử đường chéo bằng $0$.
- Kết luận duy nhất chỉ vì $m=n$.
- Quên xét hàng $0=d$ sau khử.
- Trả một nghiệm cho đề yêu cầu tất cả nghiệm hoặc số nghiệm.
- Trong modulo, để số dư âm hoặc tràn tích trung gian.

### WA ở test có sai số

- Thay nghiệm vào hệ gốc để đo phần dư.
- Xem lại cách chọn pivot và phạm vi hệ số.
- Kiểm tra EPS đang quá lớn hay quá nhỏ so với dữ liệu.
- Kiểm tra số chữ số in và cách chấm sai số tuyệt đối/tương đối.
- Không che lỗi bằng cách làm tròn mọi số nhỏ về $0$ trong toàn bộ quá trình.

Chỉ xử lý dấu âm của số gần $0$ ở bước hiển thị nếu định dạng đầu ra thực sự cần. Đó không phải một biện pháp tăng độ chính xác.

### TLE hoặc MLE

- Tính lại kích thước $m,n$ và bậc ba của thuật toán.
- Kiểm tra có vô tình chạy Gauss trong một vòng lặp lớn bên ngoài không.
- Xem đề có cấu trúc đặc biệt hoặc miền $\mathrm{GF}(2)$ để tối ưu không.
- Tránh lưu toàn bộ cơ sở nghiệm nếu đề chỉ yêu cầu một nghiệm.
- Chú ý bản sao ma trận nếu giới hạn bộ nhớ chặt.

## 13. Bài tập tự luyện

Hãy giải hoặc phân loại trước khi xem phần đối chiếu.

### Bài 1: Bắt buộc đổi hàng

$$
\begin{cases}
0x+y=2,\\
x+y=3.
\end{cases}
$$

Xác định số pivot và nghiệm.

### Bài 2: Nghiệm tổng quát

$$
\begin{cases}
x+2y-z=3,\\
2x+4y-2z=6.
\end{cases}
$$

Tìm hạng, số ẩn tự do, một nghiệm riêng và dạng tham số.

### Bài 3: Mâu thuẫn sau khử

$$
\begin{cases}
x+y=2,\\
2x+2y=5.
\end{cases}
$$

Chỉ ra hàng chứng minh kết luận của bạn.

### Bài 4: Đổi miền số học

Giải hệ sau trong $\mathbb{F}_5$:

$$
\begin{cases}
x+y=1,\\
2x+3y=4.
\end{cases}
$$

Có bao nhiêu nghiệm?

### Bài 5: Số phương trình không quyết định số nghiệm

Một hệ có $m=5,n=4$, sau khử ma trận hệ số có $3$ pivot.

- Nếu không có hàng mâu thuẫn, hệ trên $\mathbb{R}$ có dạng nghiệm nào?
- Nếu chuyển sang $\mathbb{F}_7$ và hệ vẫn nhất quán, có bao nhiêu nghiệm?
- Nếu xuất hiện hàng $[0\ 0\ 0\ 0\mid1]$, kết luận thay đổi ra sao?

## 14. Tự đối chiếu

1. Có $2$ pivot. Nghiệm duy nhất là $x=1,y=2$.
2. Hạng bằng $1$, có $2$ ẩn tự do. Một nghiệm riêng là $(3,0,0)$; dạng tổng quát là $(3-2s+t,s,t)$.
3. Lấy phương trình thứ hai trừ hai lần phương trình thứ nhất được $0=1$, nên vô nghiệm.
4. $y=2$, $x=4$ trong modulo $5$. Có đúng một nghiệm.
5. Trên $\mathbb{R}$, hệ nhất quán có vô số nghiệm với $1$ tham số tự do. Trên $\mathbb{F}_7$, có $7^{4-3}=7$ nghiệm. Nếu có hàng mâu thuẫn, hệ vô nghiệm trong cả hai miền này.

## Ghi nhớ trước khi nộp bài

- Xác định đúng miền số học và định dạng đầu ra.
- Tách hàng pivot khỏi cột đang xét.
- Chỉ chọn pivot trong các cột hệ số.
- Biến đổi cả vế phải.
- Kiểm tra mâu thuẫn trước khi kết luận dựa vào số pivot.
- Trên số thực, hiểu giới hạn của EPS và kiểm tra phần dư trên hệ gốc.
- Trên modulo nguyên tố, dùng nghịch đảo đúng và tránh tràn số.
- Đối chiếu độ phức tạp với ràng buộc thay vì mặc định Gauss luôn đủ nhanh.
