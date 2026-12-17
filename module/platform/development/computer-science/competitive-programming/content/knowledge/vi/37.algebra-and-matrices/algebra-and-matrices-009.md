# Kiểm soát sai số số thực và phép chia hợp lệ trong trường số

Trong một bài lập trình thi đấu, dấu `/` không chỉ là một phép toán trong mã nguồn. Nó còn là một giả định: mẫu số có được phép chia không, kết quả thuộc miền số nào, và máy tính có giữ được độ chính xác cần thiết không?

Hai lỗi thường có cùng hình thức nhưng khác bản chất:

- Chia hai số thực rất nhỏ có thể hợp lệ về toán học nhưng làm sai số đầu vào bị khuếch đại.
- Chia theo modulo cho một phần tử khác `0` dưới dạng số nguyên có thể hoàn toàn không xác định, nếu phần tử đó bằng `0` sau khi lấy modulo.

Bài này xây dựng cách chọn miền số, kiểm soát sai số và kiểm tra điều kiện phép chia khi xử lý công thức đại số, hệ phương trình và ma trận trong giới hạn thời gian, bộ nhớ.

## 1. Chọn miền số trước khi chọn phép toán

Một **trường** là miền số có phép cộng, trừ, nhân và phép chia cho mọi phần tử khác không, thỏa các quy tắc đại số quen thuộc. Trong phạm vi bài này:

- \(\mathbb{Q}\), tập số hữu tỉ, là một trường.
- \(\mathbb{R}\), tập số thực, là một trường.
- \(\mathbb{F}_p\), các lớp dư modulo số nguyên tố \(p\), là một trường.
- \(\mathbb{Z}\), tập số nguyên, không là trường: \(1/2\) không còn là số nguyên.
- Các lớp dư modulo hợp số \(m\) không tạo thành trường với các phép toán modulo thông thường.

| Nhu cầu của đề | Miền biểu diễn thường phù hợp | Điều phải kiểm tra |
|---|---|---|
| Đếm chính xác, so sánh chỉ số, kiểm tra chia hết | Số nguyên | Tràn số, chia nguyên và phần dư |
| Phân số hoặc hệ tuyến tính cần kết quả chính xác | Số hữu tỉ | Mẫu khác không, độ lớn tử và mẫu |
| Đáp án có sai số tuyệt đối/tương đối được chấp nhận | Số thực dấu phẩy động | Sai số, độ lớn dữ liệu, độ ổn định |
| Đáp án modulo số nguyên tố \(p\) | \(\mathbb{F}_p\) | Mẫu khác \(0\) modulo \(p\) |
| Đáp án modulo hợp số \(m\) | Vành \(\mathbb{Z}/m\mathbb{Z}\) | Chỉ chia được cho phần tử khả nghịch |

Không chuyển sang số thực chỉ vì công thức có phân số. Ngược lại, không chuyển một bài yêu cầu giá trị thực sang modulo chỉ để tránh sai số: đó là một bài toán khác.

### Ví dụ: ba ý nghĩa của \(3/2\)

- Trong \(\mathbb{Q}\) hoặc \(\mathbb{R}\): kết quả là \(1.5\).
- Trong phép chia nguyên C++ với `3 / 2`: kết quả là `1`.
- Trong \(\mathbb{F}_7\): \(2^{-1}=4\), nên \(3/2=3\cdot4\equiv5\pmod7\).

Với số nguyên âm, C++ chia nguyên theo hướng về \(0\), chẳng hạn `-3 / 2 == -1`. Đây không phải phép lấy sàn toán học.

```cpp
double wrong = 3 / 2;                  // 1.0: đã chia nguyên trước
double right = 3.0 / 2.0;              // 1.5
double also_right = double(3) / 2;     // 1.5
```

Ép kiểu sau phép chia không thể khôi phục phần lẻ đã mất.

## 2. Số thực máy không phải số thực chính xác

Trong môi trường thi đấu dùng IEEE 754 binary64, kiểu `double` có 53 bit chính xác cho phần trị. Một số hệ quả quan trọng:

- Các số nguyên có trị tuyệt đối không vượt quá \(2^{53}\) đều biểu diễn chính xác.
- Không phải mọi số nguyên lớn hơn \(2^{53}\) đều biểu diễn được.
- Các số thập phân như \(0.1\) thường không có biểu diễn nhị phân hữu hạn.
- Khoảng cách giữa hai số biểu diễn liên tiếp tăng theo độ lớn của chúng.

Đối với binary64, khoảng cách từ \(1\) đến số biểu diễn kế tiếp là \(2^{-52}\), xấp xỉ \(2.22\cdot10^{-16}\). Khi làm tròn về số gần nhất, cận sai số tương đối cơ bản thường dùng là \(u=2^{-53}\).

Với một phép toán cơ bản cho kết quả hữu hạn trong miền chuẩn hóa, mô hình thường dùng là:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),
\qquad |\delta|\le u.
\]

Mô hình này không có nghĩa mọi thuật toán đều chính xác đến \(10^{-16}\). Nó không bao quát đơn giản các trường hợp tràn số, số quá nhỏ dưới miền chuẩn hóa, hoặc việc sai số từ dữ liệu và nhiều phép toán bị khuếch đại.

### Ba nguồn sai số cần phân biệt

1. **Sai số đầu vào:** một số như \(0.1\) đã bị làm tròn khi lưu vào máy.
2. **Sai số tính toán:** mỗi phép toán có thể làm tròn thêm.
3. **Sai số phương pháp:** thuật toán xấp xỉ, chẳng hạn dừng lặp trước khi hội tụ đủ.

Ngoài ra, một bài toán có thể **nhạy với nhiễu đầu vào**. Khi đó, dù từng phép toán được cài đặt tốt, thay đổi rất nhỏ của dữ liệu vẫn có thể làm đáp án đổi lớn.

### Không dùng tính kết hợp để suy luận trên số thực máy

Về số thực chính xác, \((a+b)+c=a+(b+c)\). Trên máy, điều này có thể sai.

Với binary64, xét \(a=10^{16}\), \(b=-10^{16}\), \(c=1\):

- \((a+b)+c\) cho \(1\).
- \(a+(b+c)\) có thể cho \(0\), vì \(b+c\) bị làm tròn thành \(b\).

Thứ tự cộng và thứ tự khử trong ma trận vì thế có thể ảnh hưởng đến kết quả.

## 3. Sai số tuyệt đối, sai số tương đối và cách so sánh

Cho kết quả tính được là \(\hat{x}\), giá trị đúng là \(x\):

\[
E_{\mathrm{abs}}=|\hat{x}-x|.
\]

Khi \(x\ne0\), sai số tương đối là:

\[
E_{\mathrm{rel}}=\frac{|\hat{x}-x|}{|x|}.
\]

Sai số tuyệt đối hữu ích gần \(0\); sai số tương đối hữu ích khi độ lớn của giá trị thay đổi nhiều.

Ví dụ:

- Sai lệch \(10^{-7}\) là nhỏ đối với một giá trị cỡ \(10^8\).
- Cùng sai lệch đó là rất lớn đối với một giá trị cỡ \(10^{-10}\).

### 3.1. So sánh hai kết quả trung gian hữu hạn

Một chính sách so sánh thông dụng là:

\[
|a-b|
\le
\max\left(
\varepsilon_{\mathrm{abs}},
\varepsilon_{\mathrm{rel}}\max(|a|,|b|)
\right).
\]

```cpp
#include <algorithm>
#include <cmath>

bool nearly_equal(double a, double b,
                  double abs_tol, double rel_tol) {
    // Giả thiết: abs_tol hữu hạn và >= 0;
    //           rel_tol hữu hạn và 0 <= rel_tol < 1.
    if (!std::isfinite(a) || !std::isfinite(b)) {
        return false;
    }

    double scale = std::max(std::abs(a), std::abs(b));
    double tolerance = std::max(abs_tol, rel_tol * scale);
    return std::abs(a - b) <= tolerance;
}
```

Hàm này cố ý không coi `NaN` hoặc vô cực là một kết quả số thực hợp lệ để đối chiếu. Nếu phép tính vốn phải hữu hạn mà sinh ra chúng, cần tìm nguyên nhân thay vì cho qua bằng một phép so sánh.

Với \(\varepsilon_{\mathrm{abs}}=10^{-8}\), \(\varepsilon_{\mathrm{rel}}=10^{-12}\):

- \(0\) và \(5\cdot10^{-9}\) được coi là gần nhau.
- \(10^9\) và \(10^9+10^{-2}\) không gần nhau: ngưỡng tương đối chỉ khoảng \(10^{-3}\).

Đây là chính sách của chương trình, không phải một quan hệ bằng nhau toán học.

### 3.2. Ngưỡng chấm bài và ngưỡng trong thuật toán không giống nhau

Một đề có thể chấp nhận:

\[
|\hat{x}-x|\le10^{-6}
\quad\text{hoặc}\quad
\frac{|\hat{x}-x|}{|x|}\le10^{-6}.
\]

Đề khác có thể định nghĩa trực tiếp:

\[
\frac{|\hat{x}-x|}{\max(1,|x|)}\le10^{-6}.
\]

Phải đọc đúng công thức của đề, đặc biệt khi đáp án bằng hoặc gần \(0\).

Không lấy ngay ngưỡng đầu ra làm ngưỡng để bỏ pivot, kết thúc vòng lặp hay gộp hai trạng thái. Những quyết định đó có thể ảnh hưởng đến nhiều phép toán sau. Ngưỡng nội bộ phải xét thang đo dữ liệu và mức khuếch đại sai số của thuật toán.

### 3.3. Không có một `EPS` dùng cho mọi bài

Đặt `EPS = 1e-9` không tự động làm lời giải đúng:

- Hệ số cỡ \(10^{-15}\) vẫn có thể mang thông tin quan trọng.
- Sai lệch \(10^{-9}\) ở số cỡ \(10^{15}\) có thể nhỏ hơn độ phân giải của `double` tại đó.
- Một hệ gần suy biến có thể cần độ chính xác cao hơn nhiều so với hệ thông thường.

Chỉ dùng một ngưỡng cố định khi đã có lý do từ ràng buộc và thang đo của bài.

### 3.4. Không đưa “gần bằng” vào comparator của `sort`

Ví dụ với ngưỡng tuyệt đối \(1\):

- \(0\) gần \(0.75\).
- \(0.75\) gần \(1.5\).
- Nhưng \(0\) không gần \(1.5\).

Quan hệ này không bắc cầu. Comparator kiểu “`a < b` nhưng không gần bằng” có thể không thỏa yêu cầu thứ tự yếu nghiêm ngặt của `std::sort`.

Với dữ liệu hữu hạn, hãy sắp xếp bằng thứ tự thông thường, rồi xử lý các nhóm gần nhau theo một quy tắc rõ ràng. Nếu cần nhóm theo ngưỡng, phải quy định so với phần tử đại diện, phần tử đầu nhóm hay phần tử kề trước; các quy tắc này không tương đương.

## 4. Thiết kế phép tính để ít mất độ chính xác hơn

### 4.1. Tránh trừ hai số gần bằng nhau khi có dạng tương đương tốt hơn

Xét \(x\ge0\):

\[
f(x)=\sqrt{x^2+1}-x.
\]

Khi \(x\) lớn, hai số ở vế phải gần nhau. Sai số có sẵn trong chúng có thể lấn át phần chênh lệch cần tìm.

Nhân liên hợp:

\[
f(x)=
\frac{1}{\sqrt{x^2+1}+x}.
\]

Với \(x=10^8\), giá trị đúng xấp xỉ \(5\cdot10^{-9}\), trong khi cách tính trực tiếp bằng `double` có thể trả về \(0\).

```cpp
// Với x >= 0 và độ lớn nằm trong phạm vi an toàn của biểu thức.
double stable_value(double x) {
    return 1.0 / (std::hypot(x, 1.0) + x);
}
```

`hypot(x, 1.0)` giúp tránh việc trực tiếp tạo `x*x` chỉ để tính căn tổng bình phương. Tuy nhiên, cả mẫu số `hypot(x, 1.0) + x` vẫn có thể tràn nếu \(x\) quá lớn. Biến đổi đại số không thay thế việc kiểm tra ràng buộc.

### 4.2. Cộng nhiều số: giữ phần nhỏ khỏi bị nuốt mất

Nếu tổng lớn hơn nhiều so với số hạng tiếp theo, số hạng đó có thể không làm thay đổi giá trị đang lưu.

Các hướng xử lý thường dùng:

- Nếu được phép đổi thứ tự, cộng từ số có trị tuyệt đối nhỏ đến lớn.
- Dùng cộng theo cặp để giảm độ sâu tích lũy sai số.
- Dùng cộng bù như Kahan cho tổng nhiều số.
- Dùng kiểu có độ chính xác cao hơn nếu môi trường chấm thực sự cung cấp.

```cpp
double kahan_sum(const std::vector<double>& a) {
    double sum = 0.0;
    double correction = 0.0;

    for (double value : a) {
        double y = value - correction;
        double next = sum + y;
        correction = (next - sum) - y;
        sum = next;
    }
    return sum;
}
```

Đoạn hàm cần thêm `#include <vector>`. Kahan vẫn chạy \(O(n)\) thời gian và \(O(1)\) bộ nhớ phụ. Nó thường giảm sai số tích lũy nhưng không bảo đảm sửa mọi tổng có triệt tiêu mạnh, tràn số hoặc điều kiện dữ liệu xấu.

`long double` cũng không phải lời hứa về một số bit cố định trên mọi nền tảng. Khi lựa chọn nó, phải biết môi trường chấm có cung cấp độ chính xác cao hơn `double` hay không.

### 4.3. Kiểm soát tràn và quá nhỏ

Một biểu thức trung gian có thể tràn dù kết quả cuối cùng nằm trong phạm vi biểu diễn. Chẳng hạn, tính `sqrt(x*x + y*y)` có thể tràn ở phép bình phương trước khi lấy căn.

Tương tự, tích của nhiều số nhỏ có thể bị làm tròn thành \(0\). Sau đó, dùng giá trị này làm mẫu sẽ tạo lỗi hoàn toàn khác với phép tính trên số thực chính xác.

Trước khi cài đặt, ước lượng:

1. Độ lớn lớn nhất của đầu vào.
2. Độ lớn lớn nhất của tích, tổng và mẫu trung gian.
3. Số phép toán hoặc số bước lặp.
4. Mức nhạy của đáp án với sai lệch đầu vào.

Đổi công thức, chuẩn hóa thang đo hoặc dùng biểu diễn khác thường có ích hơn việc chỉ in thêm chữ số.

## 5. Phép chia trong khử Gauss trên số thực

Trong hệ \(Ax=b\), phép khử Gauss chia cho phần tử trụ, gọi là **pivot**. Có hai câu hỏi độc lập:

1. Pivot có bằng \(0\) trong bài toán toán học không?
2. Pivot đang dùng có đủ tin cậy về mặt số học không?

Một pivot rất nhỏ không nhất thiết bằng \(0\), nhưng chia cho nó có thể sinh hệ số khử rất lớn và khuếch đại sai số.

### 5.1. Đổi hàng để tránh pivot quá nhỏ

Xét hệ:

\[
\begin{cases}
10^{-20}x+y=1,\\
x+y=2.
\end{cases}
\]

Nghiệm chính xác là:

\[
x=\frac{1}{1-10^{-20}},\qquad
y=2-x,
\]

nên cả hai thành phần đều gần \(1\).

Nếu dùng ngay \(10^{-20}\) làm pivot, hệ số khử hàng dưới là \(10^{20}\). Các số trung gian rất lớn xuất hiện dù nghiệm nhỏ.

**Chọn pivot từng phần** làm như sau tại cột đang xét:

1. Tìm hàng còn lại có trị tuyệt đối hệ số ở cột đó lớn nhất.
2. Đổi hàng đó lên vị trí pivot.
3. Chỉ sau đó mới chia và khử.

Trong ví dụ, đổi hai hàng giúp bắt đầu bằng pivot \(1\). Việc đổi hàng không thay đổi tập nghiệm của hệ.

Nếu độ lớn các hàng chênh nhau nhiều, có thể xét chuẩn hóa hàng hoặc chọn pivot có xét thang đo của từng hàng. Khi đo thang hệ số, phải phân biệt ma trận \(A\) với vế phải \(b\): \(b\) lớn không tự chứng minh hệ số của \(A\) bằng \(0\).

### 5.2. Pivot nhỏ là cảnh báo, không phải bằng chứng vô nghiệm

Trong số học chính xác:

- Một hàng \(0=0\) không thêm ràng buộc.
- Một hàng \(0=c\) với \(c\ne0\) chứng minh vô nghiệm.

Trong số thực máy, các hệ số “gần \(0\)” chỉ cho phép kết luận theo chính sách dung sai và giả thiết của bài. Một ngưỡng tùy ý có thể biến hệ có nghiệm duy nhất thành hệ được nhận định là vô số nghiệm.

Nếu đề yêu cầu phân loại nghiệm chính xác và dữ liệu nguyên, cân nhắc phương pháp chính xác hoặc phương pháp đại số phù hợp với ràng buộc. Không dùng một ngưỡng số thực chưa được biện minh để khẳng định tính suy biến.

### 5.3. Phân biệt thuật toán không ổn định với bài toán nhạy

Xét \(\delta>0\):

\[
A=
\begin{bmatrix}
1&1\\
1&1+\delta
\end{bmatrix},
\qquad
b=
\begin{bmatrix}
2\\
2+\delta
\end{bmatrix}.
\]

Hệ có nghiệm \(x=y=1\). Nếu chỉ thay thành phần thứ hai của \(b\) thêm \(\eta\), nghiệm mới thỏa:

\[
y=1+\frac{\eta}{\delta},
\qquad
x=1-\frac{\eta}{\delta}.
\]

Với \(\delta=10^{-12}\), \(\eta=10^{-10}\), nghiệm mới là \(x=-99\), \(y=101\).

Đây là độ nhạy của chính bài toán, không chỉ là lỗi cài đặt. Chọn pivot tốt giúp giảm sai số do quá trình tính, nhưng không thể làm một hệ vốn nhạy trở nên không nhạy.

### 5.4. Kiểm tra phần dư sau khi giải

Giữ bản gốc của \(A\) và \(b\), rồi tính:

\[
r=A\hat{x}-b.
\]

Có thể dùng chỉ số phần dư tương đối:

\[
\rho=
\frac{\|A\hat{x}-b\|_\infty}
{\|A\|_\infty\|\hat{x}\|_\infty+\|b\|_\infty},
\]

trong đó:

\[
\|v\|_\infty=\max_i|v_i|,
\qquad
\|A\|_\infty=\max_i\sum_j|a_{ij}|.
\]

Nếu mẫu bằng \(0\), xử lý riêng thay vì chia. Phần dư nhỏ cho thấy nghiệm tính được gần thỏa hệ đã nhập, nhưng không bảo đảm sai số của nghiệm nhỏ khi hệ nhạy.

Khử Gauss ma trận đặc thường tốn \(O(n^3)\) thời gian và \(O(n^2)\) bộ nhớ. Độ chính xác cao hơn có thể tăng hằng số thời gian, nên cần xét cả giới hạn tính toán lẫn yêu cầu sai số.

## 6. Phép chia hợp lệ trong \(\mathbb{F}_p\)

Với \(p\) nguyên tố, mỗi phần tử khác \(0\) modulo \(p\) có đúng một nghịch đảo.

Phép chia:

\[
\frac{a}{b}\pmod p
\]

có nghĩa là tìm \(x\) sao cho:

\[
bx\equiv a\pmod p.
\]

Nếu \(b\not\equiv0\pmod p\), nghiệm duy nhất là:

\[
x\equiv a\cdot b^{-1}\pmod p.
\]

Theo định lý Fermat nhỏ:

\[
b^{p-1}\equiv1\pmod p,
\]

nên:

\[
b^{-1}\equiv b^{p-2}\pmod p.
\]

Điều kiện \(b\not\equiv0\pmod p\) là bắt buộc.

### 6.1. Kiểm tra sau khi chuẩn hóa

Với \(p=7\):

- \(b=3\) có nghịch đảo \(5\).
- \(b=-1\equiv6\) có nghịch đảo \(6\).
- \(b=14\) là số nguyên khác \(0\), nhưng \(b\equiv0\pmod7\), nên không có nghịch đảo.

Vì thế, `if (b == 0)` trước khi lấy modulo là chưa đủ.

Cũng không được để hàm lũy thừa trả về một giá trị rồi coi đó là nghịch đảo của \(0\). Kết quả của `pow_mod(0, p - 2)` không làm phép chia cho \(0\) trở nên hợp lệ.

### 6.2. Ví dụ hoàn chỉnh: trả lời các phép chia modulo

**Đề bài.** Cho \(q\) truy vấn, \(1\le q\le2\cdot10^5\). Mỗi truy vấn gồm hai số nguyên \(a,b\), với \(|a|,|b|\le10^{18}\). Với \(P=1\,000\,000\,007\), hãy:

- In \(a/b\) trong \(\mathbb{F}_P\), dưới dạng số từ \(0\) đến \(P-1\), nếu phép chia xác định.
- In `UNDEFINED` nếu mẫu bằng \(0\) modulo \(P\).

Đây là phép chia trong trường hữu hạn, không phải phép chia nguyên.

**Input mẫu**

```text
4
3 2
-1 2
0 5
1 1000000007
```

**Output mẫu**

```text
500000005
500000003
0
UNDEFINED
```

**Cài đặt C++17**

```cpp
#include <bits/stdc++.h>
using namespace std;

using int64 = long long;
constexpr int64 P = 1000000007LL;

int64 normalize(int64 x) {
    x %= P;
    if (x < 0) x += P;
    return x;
}

int64 power_mod(int64 base, int64 exponent) {
    base = normalize(base);
    int64 result = 1;

    while (exponent > 0) {
        if (exponent & 1LL) {
            result = result * base % P;
        }
        base = base * base % P;
        exponent >>= 1;
    }
    return result;
}

optional<int64> divide_mod(int64 numerator, int64 denominator) {
    numerator = normalize(numerator);
    denominator = normalize(denominator);

    if (denominator == 0) {
        return nullopt;
    }

    int64 inverse = power_mod(denominator, P - 2);
    return numerator * inverse % P;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    cin >> q;

    while (q--) {
        int64 a, b;
        cin >> a >> b;

        auto answer = divide_mod(a, b);
        if (!answer.has_value()) {
            cout << "UNDEFINED\n";
        } else {
            cout << *answer << '\n';
        }
    }
}
```

Trong chương trình này:

- \(P\) là số nguyên tố đã biết, không phải một modulo tùy ý từ đầu vào.
- Mọi thừa số trước phép nhân đều nhỏ hơn \(P\).
- \((P-1)^2\) nằm trong miền số nguyên có dấu 64 bit, nên phép nhân ở đây an toàn.
- Mỗi truy vấn tốn \(O(\log P)\) thời gian; tổng là \(O(q\log P)\).
- Bộ nhớ phụ là \(O(1)\), vì xử lý từng truy vấn.

Nếu thay \(P\) bằng một modulo lớn hơn, phải kiểm tra lại tràn số ở phép nhân. `long long` không tự làm cho `a*b % mod` an toàn. Trên môi trường hỗ trợ, có thể cần kiểu trung gian rộng hơn như `__int128` hoặc thuật toán nhân modulo phù hợp.

### 6.3. Không có `EPS` trong phép tính modulo

Các phần tử trong \(\mathbb{F}_p\) được biểu diễn chính xác bằng số nguyên, miễn không tràn trước khi lấy modulo:

- Kiểm tra zero bằng `x == 0` sau chuẩn hóa.
- Kiểm tra bằng nhau bằng các đại diện đã chuẩn hóa.
- Không dùng `abs(x) < EPS`.
- Không so sánh “pivot lớn nhất” theo nghĩa ổn định số học.

Trong khử Gauss modulo số nguyên tố, bất kỳ pivot khác \(0\) nào đều có nghịch đảo. Chọn pivot khác \(0\), đổi hàng nếu cần, tính nghịch đảo rồi khử.

Với ma trận đặc, khử Gauss có \(O(n^3)\) phép toán trường. Nếu dùng lũy thừa để tính nghịch đảo, nên tính một lần cho mỗi pivot rồi dùng lại; chi phí tương ứng là \(O(n^3+n\log p)\), thay vì tính lại nghịch đảo trong từng lần cập nhật ô.

Một ma trận khả nghịch trên \(\mathbb{R}\) có thể không khả nghịch modulo \(p\). Ví dụ:

\[
A=
\begin{bmatrix}
1&0\\
0&7
\end{bmatrix}
\]

có định thức \(7\), nên khả nghịch trên \(\mathbb{Q}\) và \(\mathbb{R}\), nhưng suy biến trong \(\mathbb{F}_7\).

## 7. Modulo hợp số: khác không chưa chắc chia được

Trong modulo \(m\), phần tử \(b\) có nghịch đảo khi và chỉ khi:

\[
\gcd(b,m)=1.
\]

Nếu \(\gcd(b,m)=1\), định lý Bézout cho các số nguyên \(u,v\) sao cho:

\[
ub+vm=1.
\]

Lấy modulo \(m\) suy ra \(ub\equiv1\pmod m\), nên \(u\) là nghịch đảo của \(b\). Có thể tìm \(u\) bằng thuật toán Euclid mở rộng.

Ví dụ modulo \(8\):

- \(3^{-1}=3\), vì \(3\cdot3\equiv1\pmod8\).
- \(2\ne0\pmod8\), nhưng \(2\) không có nghịch đảo vì \(\gcd(2,8)=2\).

Phương trình:

\[
2x\equiv4\pmod8
\]

có hai nghiệm modulo \(8\): \(x=2\) và \(x=6\). Không tồn tại một giá trị duy nhất gọi là \(4/2\) trong miền này.

Tổng quát, với \(d=\gcd(b,m)\), phương trình \(bx\equiv a\pmod m\):

- Không có nghiệm nếu \(d\nmid a\).
- Có đúng \(d\) nghiệm khác nhau modulo \(m\) nếu \(d\mid a\).

Đây là giải đồng dư tuyến tính, không phải phép chia bằng một nghịch đảo không tồn tại. Không dùng công thức \(b^{m-2}\) làm nghịch đảo cho modulo hợp số.

## 8. Rút gọn phân số trước hay sau modulo?

Phép giảm modulo chỉ bảo toàn phép chia khi mẫu có nghịch đảo trong miền đích.

Ví dụ, trên số hữu tỉ:

\[
\frac{14}{7}=2.
\]

Nhưng nếu giảm riêng tử và mẫu modulo \(7\) trước, ta nhận \(0/0\), không xác định trong \(\mathbb{F}_7\).

Hai yêu cầu phải được phân biệt:

- “Tính phân số hữu tỉ \(14/7\), rồi lấy kết quả nguyên modulo \(7\)” cho \(2\).
- “Chia phần tử \(14\bmod7\) cho phần tử \(7\bmod7\) trong \(\mathbb{F}_7\)” là không xác định.

Nếu bài yêu cầu một biểu thức nguyên có chứa phép chia trung gian, có thể phải khử các thừa số trên số nguyên trước khi lấy modulo. Việc khử phải được chứng minh đúng; không được tùy tiện bỏ các thừa số bằng \(0\) modulo \(p\).

Một ứng dụng thường gặp là:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}.
\]

Nếu mẫu chia hết cho \(p\), không thể áp dụng trực tiếp phép nhân nghịch đảo của mẫu modulo \(p\), dù hệ số nhị thức vẫn là số nguyên. Cần phương pháp xử lý các thừa số của \(p\) hoặc một công thức phù hợp với ràng buộc khác. Điều kiện \(n<p\) là một điều kiện đủ đơn giản để mọi giai thừa trong công thức trên khác \(0\) modulo \(p\).

## 9. Khi cần số hữu tỉ chính xác

Nếu đề yêu cầu phân số tối giản, hoặc cần quyết định đại số chính xác, có thể biểu diễn:

\[
x=\frac{a}{b},\qquad b>0,\quad \gcd(|a|,b)=1.
\]

Các quy tắc cơ bản:

- Không cho phép mẫu bằng \(0\).
- Chuẩn hóa dấu về tử.
- Rút gọn bằng ước chung lớn nhất.
- Trước phép nhân, có thể khử chéo để giảm độ lớn trung gian.
- Khi so sánh hai phân số, chỉ dùng nhân chéo sau khi xử lý dấu và bảo đảm không tràn.

Với \(b,d>0\):

\[
\frac{a}{b}<\frac{c}{d}
\quad\Longleftrightarrow\quad
ad<cb.
\]

Tính chính xác về mặt công thức không đồng nghĩa tính an toàn trong kiểu số máy: `a*d` và `c*b` vẫn có thể tràn.

Trong khử Gauss trên phân số, tử và mẫu có thể tăng rất nhanh. Khi đó, chi phí mỗi phép toán không còn là hằng số. Cần xét giới hạn kích thước số nguyên, khả năng dùng số nguyên lớn và thuật toán tránh phình phân số, thay vì chỉ nhìn vào số vòng lặp \(O(n^3)\).

## 10. Quy trình kiểm tra trước khi nộp

### Bước 1: Đọc đúng yêu cầu kết quả

- Cần đáp án nguyên, phân số, số thực hay modulo?
- Nếu là số thực, công thức chấp nhận sai số là gì?
- Nếu là modulo, modulo có được bảo đảm nguyên tố không?

### Bước 2: Liệt kê mọi phép chia

Với mỗi mẫu số, ghi rõ:

- Điều gì bảo đảm nó khác \(0\)?
- Nếu dùng modulo, điều gì bảo đảm nó khả nghịch?
- Nếu dùng số thực, nó có quá nhỏ so với thang đo liên quan không?
- Nếu không chia được, đề yêu cầu báo lỗi, đổi pivot hay giải một trường hợp khác?

### Bước 3: Kiểm tra biểu diễn và phép toán trung gian

- Có phép chia nguyên xảy ra trước khi ép kiểu không?
- Có tích tràn trước `% mod` không?
- Có số nguyên lớn được chuyển sang `double` và mất đơn vị không?
- Có phép trừ hai số gần bằng nhau không?
- Có giá trị không hữu hạn phát sinh không?

### Bước 4: Tạo các nhóm ca kiểm thử có chủ đích

| Nhóm | Ca cần thử | Lỗi có thể lộ ra |
|---|---|---|
| Gần \(0\) | Hai giá trị đều rất nhỏ | Chỉ dùng sai số tương đối |
| Thang đo lớn | Số cỡ \(10^{16}\) cộng \(1\) | Mất đơn vị khi dùng `double` |
| Triệt tiêu | \(\sqrt{x^2+1}-x\) với \(x=10^8\) | Mất chữ số có nghĩa |
| Pivot nhỏ | Hệ ở mục 5.1 | Không đổi hàng trước khi khử |
| Hệ nhạy | Hệ ở mục 5.3 | Nhầm phần dư nhỏ với nghiệm chính xác |
| Mẫu âm | \(a=-1,b=2\) modulo \(P\) | Chuẩn hóa phần dư âm sai |
| Mẫu là bội của modulo | \(b=P\) | Chỉ kiểm tra mẫu nguyên khác \(0\) |
| Modulo hợp số | \(b=2,m=8\) | Giả định mọi phần tử khác \(0\) đều có nghịch đảo |
| Khác miền số | Ma trận \(\operatorname{diag}(1,7)\) | Mang kết luận từ \(\mathbb{R}\) sang \(\mathbb{F}_7\) |

Trên dữ liệu nhỏ, có thể đối chiếu lời giải tối ưu với cách tính chính xác đơn giản hơn. Không dùng một lời giải số thực cùng công thức và cùng lỗi làm nguồn đối chiếu duy nhất.

### Bước 5: Đọc phản hồi của hệ thống chấm đúng hướng

- **Wrong Answer ở vài ca số thực:** kiểm tra miền giá trị, điều kiện dừng, triệt tiêu và hệ nhạy, không chỉ tăng `EPS`.
- **Wrong Answer ở modulo:** kiểm tra mẫu sau chuẩn hóa, tính nguyên tố của modulo và tràn số trước phép lấy dư.
- **Time Limit Exceeded:** tìm việc tính nghịch đảo lặp lại không cần thiết, hoặc chi phí số nguyên lớn tăng mạnh.
- **Runtime Error hoặc giá trị `NaN`:** kiểm tra chia cho \(0\), truy cập ngoài mảng và phép toán ngoài miền xác định.

In nhiều chữ số hơn chỉ làm lộ nhiều chữ số đã tính, không sửa được chữ số sai. Với số thực, chọn định dạng và số chữ số xuất đủ cho yêu cầu đề, nhưng phải giải quyết sai số từ thuật toán trước.

## 11. Bài tập tự kiểm tra

### Đề bài

1. Dùng tiêu chí ở mục 3.1 với \(\varepsilon_{\mathrm{abs}}=10^{-8}\), \(\varepsilon_{\mathrm{rel}}=10^{-12}\). Các cặp \(0\) và \(5\cdot10^{-9}\); \(10^9\) và \(10^9+10^{-2}\) có gần nhau không?
2. Vì sao công thức \(\sqrt{x^2+1}-x\) dễ mất chính xác khi \(x\) lớn? Viết một dạng tương đương tốt hơn cho \(x\ge0\).
3. Trong \(\mathbb{F}_7\), giải \(3x=2\). Có thể chia cho số nguyên \(14\) trong trường này không?
4. Trong modulo \(8\), giải \(2x\equiv4\pmod8\). Vì sao không thể nhân hai vế với \(2^{-1}\)?
5. Ma trận \(\begin{bmatrix}1&0\\0&7\end{bmatrix}\) có nghịch đảo trên \(\mathbb{R}\) và trên \(\mathbb{F}_7\) không?
6. Với hệ ở mục 5.3, lấy \(\delta=10^{-6}\). Muốn sai lệch của mỗi thành phần nghiệm do nhiễu \(\eta\) không vượt quá \(10^{-3}\), cần \(|\eta|\) không vượt quá bao nhiêu?

### Tự đối chiếu

1. Cặp đầu gần nhau vì sai lệch nhỏ hơn \(10^{-8}\). Cặp sau không gần nhau vì sai lệch khoảng \(10^{-2}\), lớn hơn ngưỡng khoảng \(10^{-3}\).
2. Hai số gần nhau bị trừ, khiến sai số có sẵn lấn át hiệu nhỏ. Dùng \(\frac{1}{\sqrt{x^2+1}+x}\), đồng thời kiểm tra độ lớn trung gian.
3. \(3^{-1}=5\), nên \(x\equiv2\cdot5\equiv3\pmod7\). Không chia được cho \(14\), vì \(14\equiv0\pmod7\).
4. Có hai nghiệm \(x=2,6\) modulo \(8\). Phần tử \(2\) không có nghịch đảo vì \(\gcd(2,8)\ne1\).
5. Khả nghịch trên \(\mathbb{R}\), vì định thức là \(7\ne0\). Không khả nghịch trên \(\mathbb{F}_7\), vì định thức bằng \(0\) trong trường đó.
6. Sai lệch có độ lớn \(|\eta|/\delta\). Do đó cần \(|\eta|\le10^{-3}\cdot10^{-6}=10^{-9}\).

## Kết luận

Trước một phép chia, hãy xác định miền số và điều kiện tồn tại của nghịch đảo. Trước một phép tính số thực, hãy xét thang đo, sai số và độ nhạy của bài toán.

Trong số thực, ưu tiên công thức ổn định, pivot hợp lý và kiểm tra phần dư. Trong trường modulo nguyên tố, kiểm tra mẫu khác \(0\) sau chuẩn hóa và dùng nghịch đảo chính xác. Không dùng `EPS` để chữa một phép chia đại số không hợp lệ, cũng không dùng nghịch đảo modulo để thay thế một đáp án số thực.

