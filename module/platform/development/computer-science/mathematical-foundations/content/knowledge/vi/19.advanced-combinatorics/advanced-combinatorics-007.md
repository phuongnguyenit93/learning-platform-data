# Số Bell và số phân hoạch của một tập

## 1. Phân nhóm khi các nhóm không có tên

Giả sử có ba đối tượng phân biệt \(a,b,c\). Ta muốn chia chúng thành các nhóm không rỗng, nhưng chưa quy định có bao nhiêu nhóm và cũng không đặt tên cho nhóm.

Các cách chia là:

\[
\{\{a,b,c\}\},
\]

\[
\{\{a,b\},\{c\}\},\quad
\{\{a,c\},\{b\}\},\quad
\{\{b,c\},\{a\}\},
\]

\[
\{\{a\},\{b\},\{c\}\}.
\]

Có đúng năm cách. Số 5 này là số Bell thứ ba, ký hiệu \(B_3\).

Số Bell trả lời câu hỏi:

> Có bao nhiêu cách phân hoạch một tập gồm \(n\) phần tử phân biệt thành các khối không rỗng, với số khối được phép thay đổi?

Trong chương **Tổ hợp nâng cao**, số Bell nối việc đếm với tập hợp, quan hệ tương đương và truy hồi. Đối với nền tảng toán học của khoa học máy tính, nó giúp mô hình hóa việc phân cụm đối tượng, đếm các cách gom trạng thái và đánh giá quy mô của một không gian tìm kiếm theo nhóm.

## 2. Định nghĩa phân hoạch của một tập

Một **phân hoạch** của tập hữu hạn \(U\) là một tập các khối

\[
\pi=\{C_1,C_2,\ldots,C_k\}
\]

thỏa mãn:

1. Mỗi khối không rỗng: \(C_i\ne\varnothing\).
2. Các khối đôi một rời nhau: \(C_i\cap C_j=\varnothing\) khi \(i\ne j\).
3. Các khối phủ hết tập ban đầu: \(C_1\cup\cdots\cup C_k=U\).

Mỗi phần tử thuộc đúng một khối. Thứ tự của các khối không có ý nghĩa và thứ tự bên trong mỗi khối cũng không có ý nghĩa.

Ví dụ:

\[
\{\{a,b\},\{c\}\}
=
\{\{c\},\{b,a\}\}.
\]

Đây là cùng một phân hoạch, dù cách viết các khối và phần tử khác nhau.

### Ba điểm cần giữ rõ

- **Phần tử có nhãn:** \(a,b,c\) là các đối tượng khác nhau.
- **Khối không có nhãn:** không có “khối số 1” hay “khối số 2” trong đối tượng toán học cuối cùng.
- **Số khối không cố định:** đối với số Bell, ta cộng tất cả số khối có thể có.

Đặt \(\mathcal P_n\) là tập các phân hoạch của một tập \(n\) phần tử. Khi đó:

\[
\boxed{B_n=|\mathcal P_n|.}
\]

Giá trị chỉ phụ thuộc vào số phần tử, vì đổi nhãn theo một song ánh giữa hai tập sẽ tạo song ánh giữa các phân hoạch của chúng.

## 3. Trường hợp tập rỗng và các giá trị đầu

Tập rỗng có đúng một phân hoạch: tập các khối rỗng, ký hiệu \(\varnothing\). Phân hoạch này có 0 khối. Nó không chứa một khối rỗng nào.

Do đó:

\[
\boxed{B_0=1.}
\]

Phải phân biệt:

- \(\varnothing\): tập không có khối, là phân hoạch hợp lệ của tập rỗng.
- \(\{\varnothing\}\): có một khối rỗng, không phải phân hoạch hợp lệ.

Các số Bell đầu tiên là:

| \(n\) | \(B_n\) |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 5 |
| 4 | 15 |
| 5 | 52 |
| 6 | 203 |
| 7 | 877 |
| 8 | 4140 |

Với hai phần tử \(a,b\), hai phân hoạch là \(\{\{a,b\}\}\) và \(\{\{a\},\{b\}\}\), nên \(B_2=2\).

## 4. Liên hệ với số Stirling loại hai

Số Stirling loại hai \(S(n,k)\) đếm phân hoạch của tập \(n\) phần tử thành **đúng \(k\) khối không rỗng**.

Mỗi phân hoạch có duy nhất một số khối. Vì vậy:

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k).}
\]

Các điều kiện đầu là:

\[
S(0,0)=1,
\]

\[
S(n,0)=0\quad(n>0),\qquad S(0,k)=0\quad(k>0).
\]

Với \(n\ge1\), \(k\ge1\), ta có truy hồi:

\[
\boxed{S(n,k)=kS(n-1,k)+S(n-1,k-1).}
\]

Để giải thích, xét phần tử cuối cùng:

- Nếu nó nằm trong một khối đã có phần tử khác, bỏ nó đi còn một phân hoạch của \(n-1\) phần tử thành \(k\) khối. Có \(k\) khối để thêm nó vào.
- Nếu nó tự tạo thành một khối đơn, những phần tử còn lại phải được chia thành \(k-1\) khối.

Hai trường hợp loại trừ nhau và bao phủ mọi phân hoạch.

### Ví dụ với bốn phần tử

| Số khối \(k\) | \(S(4,k)\) | Ý nghĩa |
|---:|---:|---|
| 1 | 1 | Tất cả phần tử cùng một khối |
| 2 | 7 | Chia thành hai khối không rỗng |
| 3 | 6 | Một cặp và hai khối đơn |
| 4 | 1 | Mỗi phần tử tự thành một khối |

Suy ra \(B_4=1+7+6+1=15\).

Nếu bài toán yêu cầu “không quá \(r\) nhóm”, số cách là \(\sum_{k=0}^{\min(r,n)}S(n,k)\), không phải luôn là \(B_n\).

## 5. Truy hồi trực tiếp cho số Bell

Một công thức không cần nhắc đến số khối là:

\[
\boxed{
B_{n+1}=\sum_{k=0}^{n}\binom nk B_k
\qquad(n\ge0).
}
\]

### Chứng minh bằng khối chứa phần tử đặc biệt

Xét tập \(U\cup\{u\}\), trong đó \(|U|=n\) và \(u\notin U\). Trong mỗi phân hoạch, có duy nhất một khối chứa \(u\).

Gọi \(k\) là số phần tử của \(U\) **không nằm** trong khối chứa \(u\):

1. Chọn \(k\) phần tử đó bằng \(\binom nk\) cách.
2. Phân hoạch chúng tùy ý bằng \(B_k\) cách.
3. Toàn bộ \(n-k\) phần tử chưa chọn cùng với \(u\) tạo thành một khối duy nhất.

Đối với mỗi \(k\), có \(\binom nkB_k\) phân hoạch. Các trường hợp theo \(k\) không giao nhau, nên cộng lại được công thức.

Ví dụ khi \(n=3\):

\[
\begin{aligned}
B_4
&=\binom30B_0+\binom31B_1+\binom32B_2+\binom33B_3\\
&=1+3+6+5=15.
\end{aligned}
\]

Nếu thay vì chọn phần tử ngoài khối, ta chọn \(j\) phần tử đi cùng \(u\), công thức tương đương là:

\[
B_{n+1}=\sum_{j=0}^{n}\binom njB_{n-j}.
\]

Hai biểu thức chỉ khác cách đặt chỉ số. Cần nêu rõ chỉ số đếm những phần tử nào để tránh nhầm \(B_k\) với \(B_{n-k}\).

## 6. Đếm theo kích thước các khối

Ta cũng có thể phân loại phân hoạch theo số khối của từng kích thước. Gọi \(a_j\) là số khối có đúng \(j\) phần tử. Khi đó:

\[
a_1+2a_2+\cdots+na_n=n.
\]

Tổng số khối là \(a_1+\cdots+a_n\). Với một bộ \((a_1,\ldots,a_n)\) đã cho, số phân hoạch là:

\[
\boxed{
\frac{n!}{\displaystyle\prod_{j=1}^{n}(j!)^{a_j}a_j!}.
}
\]

Để hiểu mẫu số, tưởng tượng xếp \(n\) phần tử thành một dãy rồi cắt thành các khối theo kích thước đã định:

- Mỗi khối kích thước \(j\) có \(j!\) hoán vị nội bộ không làm thay đổi khối, nên chia cho \((j!)^{a_j}\).
- Có \(a_j\) khối cùng kích thước \(j\). Hoán đổi thứ tự những khối đó không tạo phân hoạch mới, nên chia thêm cho \(a_j!\).

Thứ tự các nhóm kích thước trong cách cắt đã được cố định, chẳng hạn đặt mọi khối kích thước 1 trước, rồi kích thước 2, và tiếp tục. Vì vậy không cần một thừa số hoán vị bổ sung giữa các kích thước khác nhau.

### Kiểm tra \(B_4\) bằng các dạng kích thước

| Kích thước các khối | Số phân hoạch |
|---|---:|
| \(4\) | \(4!/4!=1\) |
| \(3+1\) | \(4!/(3!1!)=4\) |
| \(2+2\) | \(4!/((2!)^2\cdot2!)=3\) |
| \(2+1+1\) | \(4!/(2!\cdot2!)=6\) |
| \(1+1+1+1\) | \(4!/4!=1\) |
| Tổng | \(15\) |

Từ đó có biểu thức tổng quát:

\[
B_n=
\sum_{\substack{a_1+2a_2+\cdots+na_n=n\\a_j\ge0}}
\frac{n!}{\prod_{j=1}^{n}(j!)^{a_j}a_j!}.
\]

Công thức theo kích thước hữu ích khi có yêu cầu như “chỉ cho phép khối kích thước 1 hoặc 2”: ta chỉ cộng các bộ thỏa thêm \(a_j=0\) với \(j\ge3\).

## 7. Tam giác Bell: tính chỉ bằng phép cộng

Có thể tạo số Bell bằng một bảng tam giác:

1. Hàng 0 chỉ có số 1.
2. Phần tử đầu hàng mới bằng phần tử cuối hàng trước.
3. Mỗi phần tử tiếp theo của hàng mới bằng phần tử bên trái nó cộng phần tử phía trên bên trái, thuộc hàng trước.

Đặt phần tử hàng \(r\), cột \(c\) là \(A(r,c)\), với \(0\le c\le r\). Quy tắc là:

\[
A(0,0)=1,
\]

\[
A(r,0)=A(r-1,r-1),
\]

\[
A(r,c)=A(r,c-1)+A(r-1,c-1)\quad(1\le c\le r).
\]

Các hàng đầu:

```text
r = 0:   1
r = 1:   1    2
r = 2:   2    3    5
r = 3:   5    7   10   15
r = 4:  15   20   27   37   52
r = 5:  52   67   87  114  151  203
```

Phần tử đầu hàng \(r\) là \(B_r\); phần tử cuối hàng \(r\) là \(B_{r+1}\).

### Vì sao bảng này sinh ra số Bell?

Từ quy tắc cộng dồn, có thể chứng minh theo \(c\) rằng:

\[
A(r,c)=\sum_{j=0}^{c}\binom cj B_{r-j}.
\]

Giả sử các hàng trước đã được tính đúng. Với \(c=0\), phần tử đầu hàng bằng số Bell tiếp theo lấy từ cuối hàng trước. Khi tăng \(c\), dùng quy tắc cộng của bảng và đẳng thức Pascal để nhận được công thức trên.

Ở cuối hàng \(c=r\):

\[
A(r,r)=\sum_{j=0}^{r}\binom rjB_{r-j}=B_{r+1},
\]

đúng theo truy hồi số Bell. Điều này cũng bảo đảm phần tử đầu hàng tiếp theo là \(B_{r+1}\). Hàng 0 tạo cơ sở quy nạp.

## 8. Cài đặt Java với số nguyên lớn

Số Bell tăng nhanh, nên kiểu `int` hoặc `long` chỉ phù hợp với các chỉ số nhỏ. Đoạn mã sau dùng `BigInteger` và chỉ giữ hai hàng liên tiếp của tam giác Bell:

```java
import java.math.BigInteger;

public final class BellNumbers {
    public static BigInteger bell(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }

        BigInteger[] row = { BigInteger.ONE };
        for (int r = 1; r <= n; r++) {
            BigInteger[] next = new BigInteger[r + 1];
            next[0] = row[r - 1];
            for (int c = 1; c <= r; c++) {
                next[c] = next[c - 1].add(row[c - 1]);
            }
            row = next;
        }
        return row[0];
    }
}
```

Ví dụ:

```java
System.out.println(BellNumbers.bell(0)); // 1
System.out.println(BellNumbers.bell(4)); // 15
System.out.println(BellNumbers.bell(8)); // 4140
```

Các vị trí trong `next` được điền từ trái sang phải, nên `next[c - 1]` luôn đã có giá trị khi được sử dụng. `BigInteger` là bất biến, do đó việc gán tham chiếu ở `next[0]` không làm thay đổi hàng cũ.

Thuật toán thực hiện \(1+2+\cdots+n=O(n^2)\) phép cộng số nguyên lớn và lưu \(O(n)\) giá trị ở một thời điểm. Chi phí theo bit còn phụ thuộc vào số chữ số của các số Bell; một phép cộng số nguyên lớn không có chi phí hằng số khi \(n\) tăng.

Tính một số đếm bằng quy hoạch động không có nghĩa là đã liệt kê mọi đối tượng được đếm. Thuật toán trên tính \(B_n\) thông qua các số lượng tổng hợp, tránh sinh từng phân hoạch.

## 9. Phân hoạch và quan hệ tương đương

Mỗi phân hoạch \(\pi\) của \(U\) xác định một quan hệ:

\[
x\sim y
\quad\Longleftrightarrow\quad
x\text{ và }y\text{ nằm trong cùng một khối của }\pi.
\]

Quan hệ này có ba tính chất:

- Phản xạ: mỗi phần tử nằm cùng khối với chính nó.
- Đối xứng: nếu \(x\) cùng khối với \(y\), thì \(y\) cùng khối với \(x\).
- Bắc cầu: nếu \(x,y\) cùng khối và \(y,z\) cùng khối thì \(x,z\) cùng khối, vì các khối của phân hoạch không giao nhau.

Ngược lại, các lớp tương đương của một quan hệ tương đương tạo thành một phân hoạch. Hai quá trình khôi phục nhau, nên có song ánh giữa phân hoạch và quan hệ tương đương trên cùng tập nền.

Vì vậy:

\[
\boxed{\text{Số quan hệ tương đương trên tập }n\text{ phần tử là }B_n.}
\]

Khi \(n=0\), quan hệ rỗng là quan hệ tương đương duy nhất trên tập rỗng, phù hợp với \(B_0=1\).

Trong khoa học máy tính, một trạng thái của cấu trúc quản lý các tập rời nhau mô tả một phân hoạch của các đối tượng. Tuy nhiên, số trạng thái nội bộ của một cách cài đặt cụ thể còn có thể phụ thuộc vào cấu trúc cây và dữ liệu phụ; số Bell đếm các phân hoạch trừu tượng được biểu diễn.

## 10. Phân biệt với những bài toán có hình thức gần nhau

### 10.1. Phân hoạch tập khác phân hoạch số nguyên

Phân hoạch số nguyên của 4 là các cách viết 4 thành tổng các số nguyên dương, không xét thứ tự:

\[
4,\quad3+1,\quad2+2,\quad2+1+1,\quad1+1+1+1.
\]

Có năm dạng kích thước, nhưng có \(B_4=15\) phân hoạch của tập bốn phần tử. Dạng \(3+1\), chẳng hạn, có bốn cách chọn phần tử nằm riêng.

Vì vậy số Bell không phải số phân hoạch của số nguyên \(n\).

### 10.2. Khối không nhãn khác hộp có nhãn

Nếu phải phân \(n\) phần tử vào đúng \(k\) hộp mang nhãn và không hộp nào rỗng, số cách là:

\[
k!S(n,k).
\]

Mỗi phân hoạch \(k\) khối có \(k!\) cách ghép các khối với các hộp có nhãn.

Nếu có \(m\) hộp mang nhãn và cho phép hộp rỗng, số cách là \(m^n\). Một phân hoạch có \(k\) khối tương ứng với

\[
m(m-1)\cdots(m-k+1)
\]

cách đặt các khối vào \(m\) hộp. Hệ số này phụ thuộc vào \(k\), nên không thể lấy \(m^n\) chia cho một giai thừa cố định để nhận \(B_n\).

### 10.3. Nhóm tùy ý khác đoạn liên tiếp

Nếu \(n\ge1\) phần tử đã xếp thành một dãy và mỗi nhóm bắt buộc là một đoạn liên tiếp, ta chỉ quyết định cắt hay không cắt ở \(n-1\) khoảng giữa các phần tử. Khi đó có \(2^{n-1}\) cách chia đoạn.

Số Bell cho phép một khối chứa các phần tử không liền nhau trong dãy, nên đếm một tập phương án rộng hơn.

### 10.4. Có ràng buộc bổ sung thì phải đếm lại

Yêu cầu kích thước khối tối đa, không có khối đơn, hai phần tử nhất định phải khác khối hoặc mỗi khối phải liên thông trong một đồ thị đều thay đổi tập phân hoạch hợp lệ. Số Bell thông thường không tự xử lý các điều kiện này.

## 11. Hàm sinh mũ của số Bell

Phần này cung cấp một góc nhìn đại số; có thể đọc sau khi đã quen với hàm sinh mũ.

Đặt:

\[
B(x)=\sum_{n=0}^{\infty}B_n\frac{x^n}{n!}.
\]

Đây là **hàm sinh mũ**, khác với hàm sinh thường \(\sum_nB_nx^n\). Đối với số Bell:

\[
\boxed{B(x)=\exp(e^x-1).}
\]

Một cách giải thích là xem mỗi khối như một tập không rỗng của các phần tử có nhãn. Với đúng \(k\) khối, biểu thức tương ứng là:

\[
\frac{(e^x-1)^k}{k!}.
\]

Vì:

\[
e^x-1=\sum_{j\ge1}\frac{x^j}{j!},
\]

mỗi nhân tử chọn một kích thước khối dương. Sau khi nhân hệ số của \(x^n\) với \(n!\), ta phân các nhãn vào những vị trí khối theo hệ số đa thức. Chia cho \(k!\) loại bỏ thứ tự của các khối. Mỗi phân hoạch có \(k\) khối không rỗng thật sự có đúng \(k!\) cách sắp thứ tự các khối, kể cả khi một số khối có cùng kích thước.

Cộng theo mọi \(k\ge0\):

\[
\sum_{k\ge0}\frac{(e^x-1)^k}{k!}
=\exp(e^x-1).
\]

Lập luận có thể hiểu theo chuỗi lũy thừa hình thức: để tìm hệ số bậc \(n\), chỉ cần xét \(k\le n\), nên không cần giải quyết câu hỏi hội tụ để dùng nó cho phép đếm hữu hạn.

## 12. Số Bell và quy mô tìm kiếm

Một thuật toán thử mọi cách chia \(n\) đối tượng thành các cụm không có nhãn phải xem xét \(B_n\) phân hoạch trước khi áp dụng các điều kiện loại bỏ.

Có thể thấy số lượng này tăng ít nhất theo hàm mũ bằng cận đơn giản, với \(n\ge1\):

\[
\boxed{2^{n-1}\le B_n\le n^n.}
\]

**Cận dưới.** Cố định phần tử \(u\). Chọn tùy ý một tập con của \(n-1\) phần tử còn lại để ghép chung khối với \(u\); những phần tử không chọn tự tạo các khối đơn. Có \(2^{n-1}\) lựa chọn, và các lựa chọn khác nhau tạo phân hoạch khác nhau.

**Cận trên.** Đánh số các phần tử từ 1 đến \(n\). Với mỗi phân hoạch, gán cho phần tử \(i\) nhãn bằng phần tử nhỏ nhất trong khối chứa nó. Ta được một hàm từ tập \(n\) phần tử vào chính nó. Có thể khôi phục phân hoạch bằng cách gom những phần tử có cùng nhãn, nên phép mã hóa này đơn ánh. Có \(n^n\) hàm, suy ra cận trên.

Các cận này chưa mô tả chính xác tốc độ tăng của số Bell, nhưng đủ cho thấy liệt kê mọi phân hoạch không phải cách tiếp cận đa thức theo \(n\). Một thuật toán chỉ tính số lượng có thể nhanh hơn rất nhiều so với thuật toán xuất toàn bộ danh sách.

## 13. Bài tập tự kiểm tra

### Bài 1 — Tính số Bell bằng truy hồi

Từ \(B_0=1,B_1=1,B_2=2,B_3=5,B_4=15\), tính \(B_5\).

**Lời giải.**

\[
B_5=\sum_{k=0}^{4}\binom4kB_k
=1+4+12+20+15=52.
\]

### Bài 2 — Không quá hai khối

Có bao nhiêu phân hoạch của tập bốn phần tử thành không quá hai khối?

**Lời giải.** Tập không rỗng nên không có phân hoạch 0 khối. Kết quả là:

\[
S(4,1)+S(4,2)=1+7=8.
\]

Không dùng \(B_4=15\), vì số Bell còn tính các phân hoạch có ba hoặc bốn khối.

### Bài 3 — Hai phần tử phải cùng khối

Trong các phân hoạch của tập \(\{a,b,c,d,e\}\), có bao nhiêu phân hoạch mà \(a,b\) nằm cùng khối?

**Lời giải.** Gộp \(a,b\) thành một đối tượng mới \(u\). Ta được song ánh với các phân hoạch của tập \(\{u,c,d,e\}\): khi giải mã, thay \(u\) bằng cả \(a,b\) trong cùng khối. Do đó có \(B_4=15\) phân hoạch.

### Bài 4 — Hai phần tử phải khác khối

Với cùng tập năm phần tử, có bao nhiêu phân hoạch mà \(a,b\) nằm khác khối?

**Lời giải.** Tổng cộng có \(B_5=52\) phân hoạch. Trừ 15 phân hoạch có \(a,b\) cùng khối, được \(52-15=37\).

### Bài 5 — Chỉ có các cặp

Có bao nhiêu phân hoạch của tập sáu phần tử thành ba khối, mỗi khối có đúng hai phần tử?

**Lời giải.** Có \(a_2=3\), các \(a_j\) khác bằng 0. Theo công thức dạng kích thước:

\[
\frac{6!}{(2!)^3\,3!}=15.
\]

Thừa số \((2!)^3\) bỏ thứ tự trong từng cặp; thừa số \(3!\) bỏ thứ tự của ba cặp.

Số Bell đếm mọi cách hình thành các nhóm không có nhãn từ những phần tử có nhãn. Khi mô hình bài toán, hãy xác định số nhóm có cố định không, nhóm có tên không và có ràng buộc bổ sung nào không; ba câu trả lời đó quyết định liệu cần số Bell, số Stirling hay một phép đếm khác.