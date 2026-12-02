# Số Stirling và các cách chia tập thành nhóm

Giả sử có một tập các đối tượng phân biệt và cần chia chúng thành những nhóm không rỗng. Mỗi đối tượng thuộc đúng một nhóm, nhưng các nhóm chưa có tên riêng. Bài toán này được mô tả bằng **phân hoạch tập hợp**, và số cách chia thành đúng \(k\) nhóm được đếm bởi **số Stirling loại hai**.

Trong khoa học máy tính, đây là mô hình cho các cách gom tác vụ thành cụm, phân nhóm bản ghi hoặc xét những quan hệ tương đương trên một tập hữu hạn. Điểm cần làm rõ trước khi tính là: đối tượng có phân biệt không, nhóm có nhãn không, và nhóm rỗng có được phép xuất hiện không?

## 1. Phân hoạch một tập là gì?

Cho tập hữu hạn \(X\) có \(n\) phần tử. Một phân hoạch của \(X\) thành \(k\) khối là một họ

\[
\{B_1,B_2,\ldots,B_k\}
\]

thỏa mãn:

- Mỗi \(B_i\) không rỗng.
- Các khối đôi một rời nhau: \(B_i\cap B_j=\varnothing\) khi \(i\ne j\).
- Các khối phủ toàn bộ tập: \(B_1\cup\cdots\cup B_k=X\).

Chỉ số \(B_i\) phục vụ việc trình bày; nó không gắn cho khối một tên riêng trong kết quả đếm. Đổi thứ tự liệt kê các khối không tạo ra phân hoạch mới. Thứ tự các phần tử bên trong một khối cũng không quan trọng.

Ví dụ, với \(X=\{a,b,c,d\}\):

\[
\{\{a,c\},\{b,d\}\}
\quad\text{và}\quad
\{\{d,b\},\{c,a\}\}
\]

là cùng một phân hoạch.

Ngược lại, \(\{\{a,b\},\{c,d\}\}\) là phân hoạch khác vì quan hệ cùng nhóm giữa các phần tử đã thay đổi.

Hai điều kiện không được nhầm:

- **Nhóm không có nhãn:** không phân biệt “nhóm số 1” và “nhóm số 2” nếu chỉ đổi tên chúng.
- **Phần tử phân biệt:** \(a\), \(b\), \(c\), \(d\) vẫn là những đối tượng khác nhau; đổi thành viên có thể tạo kết quả mới.

## 2. Định nghĩa số Stirling loại hai

Ký hiệu

\[
S(n,k)
\quad\text{hoặc}\quad
\left\{\begin{matrix}n\\k\end{matrix}\right\}
\]

là số phân hoạch của một tập có \(n\) phần tử phân biệt thành đúng \(k\) khối không rỗng, không có nhãn.

Các điều kiện biên:

\[
S(0,0)=1,
\]

\[
S(n,0)=0\quad(n\ge1),
\qquad
S(0,k)=0\quad(k\ge1),
\]

\[
S(n,k)=0\quad(k>n).
\]

Giá trị \(S(0,0)=1\) đếm một phân hoạch rỗng: không có phần tử và cũng không có khối. Không thể chia một tập không rỗng thành không khối, hoặc tạo nhiều khối không rỗng hơn số phần tử.

Với \(n\ge1\):

\[
S(n,1)=1,\qquad S(n,n)=1.
\]

Trường hợp đầu gộp tất cả phần tử vào một khối; trường hợp sau đặt mỗi phần tử trong một khối đơn.

### Ví dụ đầy đủ: \(S(4,2)=7\)

Với tập \(\{a,b,c,d\}\), bảy phân hoạch thành hai khối là:

```text
{a}       / {b, c, d}
{b}       / {a, c, d}
{c}       / {a, b, d}
{d}       / {a, b, c}
{a, b}    / {c, d}
{a, c}    / {b, d}
{a, d}    / {b, c}
```

Ký hiệu `/` chỉ dùng để ngăn cách hai khối trong cách viết. Không liệt kê thêm dòng đảo thứ tự khối vì đó vẫn là cùng một kết quả.

## 3. Hệ thức truy hồi và chứng minh

Với \(n\ge1\), \(k\ge1\):

\[
\boxed{S(n,k)=kS(n-1,k)+S(n-1,k-1)}.
\]

Ta dùng các điều kiện biên để hiểu những hạng không khả thi là 0.

### Chia trường hợp theo phần tử cuối

Xét tập \(\{1,2,\ldots,n\}\) và vị trí của phần tử \(n\) trong phân hoạch.

**Trường hợp 1: \(n\) nằm một mình trong một khối.**

Các phần tử còn lại phải được chia thành \(k-1\) khối không rỗng. Có \(S(n-1,k-1)\) cách. Thêm khối \(\{n\}\) khôi phục duy nhất phân hoạch ban đầu.

**Trường hợp 2: khối chứa \(n\) còn có phần tử khác.**

Bỏ \(n\) đi, khối đó vẫn không rỗng. Do đó, \(n-1\) phần tử còn lại tạo thành một phân hoạch có \(k\) khối. Có \(S(n-1,k)\) cách tạo phân hoạch này và \(k\) cách chọn khối để thêm \(n\) vào.

Mỗi lựa chọn tạo một phân hoạch khác nhau vì thành viên cùng nhóm với \(n\) đã thay đổi. Ngược lại, bỏ \(n\) khỏi kết quả sẽ xác định duy nhất phân hoạch trước đó và khối đã được chọn. Vì vậy có \(kS(n-1,k)\) cách.

Hai trường hợp rời nhau và bao phủ mọi phân hoạch, nên dùng quy tắc cộng thu được truy hồi.

### Vì sao nhóm không nhãn mà vẫn có \(k\) lựa chọn?

Không có nhãn không có nghĩa mọi khối là cùng một tập. Trong một phân hoạch cụ thể, các khối chứa những thành viên khác nhau. Ví dụ, thêm \(d\) vào \(\{a\}\) hoặc vào \(\{b,c\}\) tạo ra hai quan hệ cùng nhóm khác nhau.

## 4. Tam giác Stirling loại hai

Từ truy hồi, ta tính được bảng sau; dấu gạch biểu thị trường hợp \(k>n\), có giá trị 0:

| \(n\backslash k\) | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | — | — | — | — | — | — |
| 1 | 0 | 1 | — | — | — | — | — |
| 2 | 0 | 1 | 1 | — | — | — | — |
| 3 | 0 | 1 | 3 | 1 | — | — | — |
| 4 | 0 | 1 | 7 | 6 | 1 | — | — |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 | — |
| 6 | 0 | 1 | 31 | 90 | 65 | 15 | 1 |

Ví dụ:

\[
S(5,3)=3S(4,3)+S(4,2)=3\cdot6+7=25,
\]

\[
S(6,3)=3S(5,3)+S(5,2)=3\cdot25+15=90.
\]

Bảng có hình tam giác như tam giác Pascal, nhưng hệ số nhân \(k\) làm quy tắc khác đi. Không được dùng truy hồi Pascal để thay cho truy hồi Stirling.

## 5. Nhóm có nhãn và ánh xạ toàn ánh

Nếu \(k\) nhóm được đặt tên trước, chẳng hạn máy chủ A, B, C, việc gán tên cho các khối tạo ra kết quả khác nhau.

Mỗi phân hoạch thành \(k\) khối không rỗng có đúng \(k!\) cách gán \(k\) nhãn phân biệt cho các khối. Vì thế:

\[
\boxed{
\text{Số cách chia }n\text{ phần tử vào }k\text{ nhóm có nhãn, không rỗng}
=k!S(n,k)
}.
\]

Ví dụ, chia 4 công việc phân biệt cho 2 máy chủ phân biệt, máy chủ nào cũng nhận việc:

\[
2!S(4,2)=2\cdot7=14.
\]

Nếu cho phép máy chủ không nhận việc, số cách là \(2^4=16\). Hai cách bị loại khi yêu cầu không rỗng là dồn toàn bộ công việc vào một máy chủ.

### Liên hệ với toàn ánh

Một hàm \(f:X\to\{1,2,\ldots,k\}\) toàn ánh tạo ra các thớ

\[
f^{-1}(1),f^{-1}(2),\ldots,f^{-1}(k).
\]

Các thớ không rỗng, rời nhau và phủ \(X\). Đây là các khối được gắn nhãn bằng giá trị của hàm. Do đó, số toàn ánh từ một tập \(n\) phần tử vào một tập \(k\) phần tử chính là \(k!S(n,k)\).

### Vì sao không thể luôn lấy \(k^n/k!\)?

\(k^n\) đếm mọi hàm, kể cả hàm bỏ trống một số nhãn. Khi có nhóm rỗng, các phân hoạch với số khối khác nhau không có cùng số cách gán vào \(k\) nhãn.

Ví dụ, với 2 phần tử và 3 nhãn, \(3^2/3!=9/6\) không phải số nguyên. Phép chia này không thể là công thức đếm phân hoạch.

Muốn chia đều cho \(k!\), trước hết phải giới hạn vào các cách phân chia dùng đủ \(k\) nhóm không rỗng.

## 6. Công thức tường minh bằng bù trừ

Với \(n\ge1\), \(k\ge1\), đếm toàn ánh bằng cách loại các hàm bỏ trống ít nhất một nhãn:

\[
k!S(n,k)
=\sum_{j=0}^{k}(-1)^j\binom kj(k-j)^n.
\]

Do đó:

\[
\boxed{
S(n,k)=\frac1{k!}
\sum_{j=0}^{k}(-1)^j\binom kj(k-j)^n
}.
\]

Để hiểu một hạng trong tổng, chọn \(j\) nhãn bị cấm dùng, có \(\binom kj\) cách. Mỗi phần tử sau đó chỉ được ánh xạ vào \(k-j\) nhãn còn lại, có \((k-j)^n\) hàm. Dấu cộng trừ sửa việc một hàm có thể bỏ trống nhiều nhãn cùng lúc.

Ví dụ:

\[
S(5,3)
=\frac{3^5-3\cdot2^5+3\cdot1^5-0^5}{3!}
=\frac{243-96+3}{6}
=25.
\]

Công thức được nêu với \(n\ge1\) để không phải xử lý biểu thức \(0^0\). Khi \(n=0\), dùng trực tiếp điều kiện biên.

Về tính toán chính xác, tổng luân phiên có thể chứa các số rất lớn triệt tiêu nhau. Truy hồi dùng toàn phép cộng và nhân số nguyên thường thuận tiện hơn khi cần nhiều giá trị trong bảng.

## 7. Một số giá trị đặc biệt có cách đếm trực tiếp

### 7.1. Chia thành hai khối

Với \(n\ge1\):

\[
\boxed{S(n,2)=2^{n-1}-1}.
\]

Cố định một phần tử \(a\). Khối chứa \(a\) được xác định bằng cách chọn những phần tử nào trong \(n-1\) phần tử còn lại sẽ ở cùng \(a\). Có \(2^{n-1}\) tập con để chọn.

Phải loại trường hợp chọn tất cả, vì khi đó không còn phần tử cho khối thứ hai. Mọi lựa chọn khác xác định duy nhất hai khối: khối chứa \(a\) và phần bù không rỗng.

Ví dụ, \(S(6,2)=2^5-1=31\).

### 7.2. Chia thành \(n-1\) khối

Với \(n\ge2\), đúng một khối có hai phần tử và các khối còn lại là khối đơn. Chỉ cần chọn cặp được ghép:

\[
\boxed{S(n,n-1)=\binom n2}.
\]

### 7.3. Chia thành \(n-2\) khối

Với \(n\ge3\), có hai dạng:

- Một khối có ba phần tử, các khối khác là khối đơn.
- Hai khối có hai phần tử, các khối khác là khối đơn.

Dạng đầu có \(\binom n3\) cách. Dạng sau chọn 4 phần tử rồi ghép chúng thành hai cặp; với 4 phần tử phân biệt có 3 cách ghép cặp. Vì vậy:

\[
\boxed{S(n,n-2)=\binom n3+3\binom n4}.
\]

Trong công thức này, hiểu \(\binom n4=0\) khi \(n<4\). Ví dụ:

\[
S(5,3)=\binom53+3\binom54=10+15=25.
\]

## 8. Chia theo kích thước các khối

Số Stirling cho phép các khối có mọi kích thước dương. Nếu đề bài ấn định kích thước nhóm, cần đếm theo cấu trúc kích thước cụ thể.

Giả sử có \(m_s\) khối kích thước \(s\), với

\[
\sum_{s\ge1}s m_s=n,
\qquad
\sum_{s\ge1}m_s=k.
\]

Số phân hoạch có cấu trúc kích thước này là

\[
\boxed{
\frac{n!}{\displaystyle\prod_{s\ge1}(s!)^{m_s}m_s!}
}.
\]

Chỉ hữu hạn \(m_s\) khác 0. Các thừa số ở mẫu có ý nghĩa:

- Chia cho \(s!\) ở mỗi khối để bỏ thứ tự các phần tử bên trong khối.
- Chia cho \(m_s!\) để bỏ thứ tự giữa các khối cùng kích thước.

Không chia thêm cho \(k!\) một lần nữa; việc bỏ thứ tự các khối đã được xử lý theo từng kích thước trong công thức.

### Ví dụ: 6 phần tử thành 3 khối

Các cấu trúc kích thước có thể là:

| Kích thước các khối | Số phân hoạch |
|---|---:|
| \(4,1,1\) | \(6!/(4!\,2!)=15\) |
| \(3,2,1\) | \(6!/(3!\,2!\,1!)=60\) |
| \(2,2,2\) | \(6!/((2!)^3\,3!)=15\) |

Tổng là \(15+60+15=90=S(6,3)\).

Nếu đề bài yêu cầu mỗi nhóm có đúng hai phần tử, chỉ giữ cấu trúc \((2,2,2)\), nên đáp án là 15. Dùng ngay \(S(6,3)=90\) sẽ đếm thừa các nhóm có kích thước khác 2.

## 9. Số Bell và quan hệ tương đương

Nếu số khối không bị cố định, tổng số phân hoạch của một tập \(n\) phần tử là **số Bell**:

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k)}.
\]

Những giá trị đầu tiên:

| \(n\) | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| \(B_n\) | 1 | 1 | 2 | 5 | 15 | 52 | 203 |

Ví dụ, với 4 phần tử:

\[
B_4=S(4,1)+S(4,2)+S(4,3)+S(4,4)=1+7+6+1=15.
\]

### Phân hoạch tương ứng với quan hệ tương đương

Từ một phân hoạch, định nghĩa \(x\sim y\) khi \(x,y\) ở cùng khối. Quan hệ này phản xạ, đối xứng và bắc cầu.

Ngược lại, các lớp tương đương của một quan hệ tương đương tạo thành một phân hoạch. Hai quá trình đảo ngược nhau, nên:

- Có \(B_n\) quan hệ tương đương trên một tập \(n\) phần tử.
- Có \(S(n,k)\) quan hệ tương đương có đúng \(k\) lớp.

Đây là cách nối một bài toán đếm nhóm với cấu trúc quan hệ. Một cấu hình chia cụm chỉ quan tâm đối tượng nào cùng cụm cũng có thể được biểu diễn bằng quan hệ tương đương này.

## 10. Phân rã mọi ánh xạ theo số nhóm thực sự được dùng

Cho một tập \(n\) phần tử và \(m\) nhãn đích. Để đếm mọi hàm vào tập nhãn, ta có thể chia theo số nhãn thực sự xuất hiện trong ảnh.

Nếu dùng đúng \(j\) nhãn:

1. Chia tập nguồn thành \(j\) khối thớ không rỗng: \(S(n,j)\) cách.
2. Chọn \(j\) nhãn từ \(m\) nhãn và gán chúng cho các khối: \(\binom mjj!\) cách.

Do đó:

\[
\boxed{
m^n=\sum_{j=0}^{\min(n,m)}\binom mjj!S(n,j)
},\qquad n,m\ge1.
\]

Ví dụ, với 3 đối tượng và 2 nhãn:

\[
2^3=\binom21 1!S(3,1)+\binom22 2!S(3,2)
=2+6=8.
\]

Cách phân rã này giải thích cụ thể vì sao các phân hoạch có số khối khác nhau được gán vào một tập nhãn với những hệ số khác nhau.

## 11. Tính số Stirling bằng quy hoạch động trong Java

Truy hồi chỉ cần hàng trước, nên có thể dùng một mảng và cập nhật từ phải sang trái. Dùng `BigInteger` để lưu số đếm chính xác khi kết quả vượt giới hạn kiểu số nguyên cố định.

```java
import java.math.BigInteger;
import java.util.Arrays;

public class StirlingNumbers {
    public static BigInteger secondKind(int n, int k) {
        if (n < 0 || k < 0) {
            throw new IllegalArgumentException("n and k must be nonnegative");
        }
        if (k > n) {
            return BigInteger.ZERO;
        }
        if (k == 0) {
            return n == 0 ? BigInteger.ONE : BigInteger.ZERO;
        }

        BigInteger[] dp = new BigInteger[Math.addExact(k, 1)];
        Arrays.fill(dp, BigInteger.ZERO);
        dp[0] = BigInteger.ONE; // S(0, 0)

        for (int processed = 0; processed < n; processed++) {
            int upper = Math.min(processed + 1, k);
            for (int groups = upper; groups >= 1; groups--) {
                dp[groups] = dp[groups]
                        .multiply(BigInteger.valueOf(groups))
                        .add(dp[groups - 1]);
            }
            dp[0] = BigInteger.ZERO;
        }
        return dp[k];
    }

    public static void main(String[] args) {
        System.out.println(secondKind(0, 0)); // 1
        System.out.println(secondKind(4, 2)); // 7
        System.out.println(secondKind(5, 3)); // 25
        System.out.println(secondKind(6, 3)); // 90
        System.out.println(secondKind(3, 5)); // 0
    }
}
```

### Bất biến của mảng

Trước khi thêm phần tử tiếp theo, `dp[j]` chứa số cách chia những phần tử đã xử lý thành \(j\) khối. Công thức cập nhật gồm:

- `groups * dp[groups]`: thêm phần tử mới vào một trong các khối đã có.
- `dp[groups - 1]`: cho phần tử mới tạo khối đơn.

Cập nhật từ phải sang trái bảo đảm `dp[groups - 1]` vẫn là số của hàng trước. Sau mỗi hàng không rỗng, đặt `dp[0] = 0` để giữ đúng điều kiện biên.

Thuật toán dùng \(O(nk)\) bước cập nhật và \(O(k)\) ô chứa số khi \(k\le n\). Mỗi bước có phép nhân và cộng số nguyên lớn; chi phí theo bit phụ thuộc độ dài số, nên không coi các phép toán này luôn có thời gian hằng số.

Hàm đếm số phân hoạch, không liệt kê toàn bộ phân hoạch. Liệt kê mọi kết quả có chi phí phụ thuộc vào chính số kết quả và kích thước biểu diễn của chúng.

## 12. Biểu diễn chuẩn để tránh sinh lặp khi liệt kê

Nếu cần sinh phân hoạch, việc gán tùy ý các nhãn nhóm rồi bỏ nhãn ở cuối dễ tạo ra nhiều bản sao của cùng một phân hoạch.

Một cách biểu diễn chuẩn là đặt các phần tử theo thứ tự \(1,2,\ldots,n\), rồi đánh số khối theo **lần đầu xuất hiện**. Khối chứa phần tử 1 mang số 0. Khi gặp một phần tử chưa thuộc khối cũ nào, khối mới nhận số tiếp theo.

Dãy nhãn \(a_1,\ldots,a_n\) thỏa mãn:

\[
a_1=0,
\qquad
0\le a_i\le1+\max(a_1,\ldots,a_{i-1})\quad(i\ge2).
\]

Với \(n\ge1\), phân hoạch có đúng \(k\) khối khi nhãn lớn nhất bằng \(k-1\). Các phần tử cùng nhãn nằm trong cùng khối.

Ví dụ, ba phân hoạch của \(\{1,2,3\}\) thành hai khối có các dãy chuẩn:

| Dãy nhãn | Phân hoạch |
|---|---|
| `001` | \(\{\{1,2\},\{3\}\}\) |
| `010` | \(\{\{1,3\},\{2\}\}\) |
| `011` | \(\{\{1\},\{2,3\}\}\) |

Dãy `110` không phải một kết quả mới: đổi tên nhóm theo lần xuất hiện sẽ đưa nó về `001`.

Biểu diễn chuẩn biến yêu cầu “nhóm không nhãn” thành một quy tắc cụ thể có thể dùng trong thuật toán sinh và so sánh cấu hình.

## 13. Phân biệt các mô hình chia nhóm

| Đối tượng và nhóm | Số cách hoặc mô hình |
|---|---|
| \(n\) phần tử phân biệt, đúng \(k\) nhóm không nhãn, không rỗng | \(S(n,k)\) |
| \(n\) phần tử phân biệt, \(k\) nhóm có nhãn, mọi nhóm không rỗng | \(k!S(n,k)\) |
| \(n\) phần tử phân biệt, \(k\) nhóm có nhãn, cho phép rỗng | \(k^n\), với \(n,k\ge1\) |
| \(n\) phần tử phân biệt, số nhóm không nhãn tùy ý | \(B_n\) |
| \(n\) đơn vị giống nhau, \(k\) hộp có nhãn, cho phép rỗng | Sao và vạch: \(\binom{n+k-1}{k-1}\), với \(k\ge1\) |
| \(n\) đơn vị giống nhau, nhóm không nhãn | Phân hoạch số nguyên, cần xét thêm điều kiện số nhóm |
| Phần tử phân biệt nhưng kích thước nhóm được ấn định | Đếm theo cấu trúc kích thước, không dùng ngay toàn bộ \(S(n,k)\) |

### Số Stirling loại một là một đối tượng khác

Số Stirling loại một không dấu thường ký hiệu \(c(n,k)\) hoặc \(\left[\begin{smallmatrix}n\\k\end{smallmatrix}\right]\), đếm hoán vị của \(n\) phần tử có đúng \(k\) chu trình. Trong một chu trình, thứ tự vòng của các phần tử có ý nghĩa; một khối của phân hoạch tập hợp không mang cấu trúc thứ tự đó.

Ví dụ, với 4 phần tử và 2 khối, \(S(4,2)=7\), còn số hoán vị có 2 chu trình là \(c(4,2)=11\). Ngoài ra còn có quy ước số Stirling loại một có dấu. Vì thế cần đọc rõ loại số và quy ước ký hiệu trước khi áp dụng công thức.

## 14. Bài tập tự luyện có lời giải

### Bài 1. Áp dụng truy hồi

Tính \(S(5,2)\) từ hàng \(n=4\).

**Lời giải:**

\[
S(5,2)=2S(4,2)+S(4,1)=2\cdot7+1=15.
\]

### Bài 2. Chia vào máy chủ có nhãn

Có 5 tác vụ phân biệt và 3 máy chủ A, B, C. Mỗi tác vụ thuộc đúng một máy chủ và mọi máy chủ phải nhận ít nhất một tác vụ. Có bao nhiêu cách?

**Lời giải:** chia thành ba khối không nhãn có \(S(5,3)=25\) cách, rồi gán ba nhãn máy chủ có \(3!=6\) cách. Tổng là \(25\cdot6=150\).

### Bài 3. Các nhóm chỉ có hai phần tử

Chia 6 người phân biệt thành 3 cặp không đặt tên. Có bao nhiêu kết quả?

**Lời giải:** cấu trúc kích thước là \((2,2,2)\). Số cách:

\[
\frac{6!}{(2!)^3 3!}=15.
\]

Không dùng \(S(6,3)=90\) vì số đó còn bao gồm các cấu trúc \((4,1,1)\) và \((3,2,1)\).

### Bài 4. Quan hệ tương đương

Trên tập có 4 phần tử, có bao nhiêu quan hệ tương đương có đúng 2 lớp? Có bao nhiêu quan hệ tương đương tất cả?

**Lời giải:** đáp án lần lượt là \(S(4,2)=7\) và \(B_4=15\), nhờ song ánh giữa quan hệ tương đương và phân hoạch thành các lớp của nó.

### Bài 5. Mỗi nhóm ít nhất hai phần tử

Chia 5 phần tử phân biệt thành 2 khối không nhãn, mỗi khối có ít nhất 2 phần tử.

**Lời giải:** kích thước bắt buộc là \((2,3)\). Chọn 2 phần tử cho khối nhỏ xác định duy nhất khối còn lại, nên có \(\binom52=10\) cách. Có thể đối chiếu từ \(S(5,2)=15\): loại 5 phân hoạch dạng \((1,4)\), còn 10.

Sau bài học, người học cần có thể chuyển một yêu cầu chia nhóm thành đúng mô hình phân hoạch, chứng minh truy hồi bằng việc thêm một phần tử và giải thích tác động của nhãn nhóm. Những bước đó giúp đếm chính xác các cấu hình gom nhóm và hiểu mối liên hệ giữa tập hợp, hàm và quan hệ tương đương.
