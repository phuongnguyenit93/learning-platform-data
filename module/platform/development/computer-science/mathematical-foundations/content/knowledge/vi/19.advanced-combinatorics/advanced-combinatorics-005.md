# Phân hoạch số nguyên và phân hoạch tập hợp

“Chia thành các nhóm” có thể dẫn đến hai bài toán tổ hợp rất khác nhau. Nếu chỉ quan tâm tổng các kích thước, ta gặp **phân hoạch số nguyên**. Nếu từng phần tử có danh tính và cần biết phần tử nào ở cùng nhau, ta gặp **phân hoạch tập hợp**.

Trong chương **Tổ hợp nâng cao**, bài này xây dựng hai mô hình, giải thích các công thức truy hồi và cách tính bằng quy hoạch động. Việc phân biệt danh tính phần tử, nhãn của nhóm và thứ tự liệt kê giúp mô hình hóa đúng các bài toán phân cụm, phân công công việc và đếm cấu hình.

## 1. Những câu hỏi phải trả lời trước khi đếm

Khi gặp yêu cầu chia \(n\) đối tượng thành các nhóm, hãy xác định:

1. Các đối tượng có phân biệt với nhau không?
2. Các nhóm có nhãn riêng không?
3. Có yêu cầu đúng \(k\) nhóm hay cho phép số nhóm thay đổi?
4. Nhóm có được rỗng không?
5. Chỉ kích thước nhóm quan trọng, hay thành phần của từng nhóm cũng quan trọng?

Ví dụ, hai cách chia tập \(\{A,B,C,D\}\):

\[
\{\{A,B\},\{C,D\}\},
\qquad
\{\{A,C\},\{B,D\}\}
\]

đều có hai nhóm kích thước 2, nhưng là hai phân hoạch tập hợp khác nhau. Nếu chỉ nhìn vào kích thước nhóm, cả hai cùng tương ứng với phân hoạch số nguyên:

\[
4=2+2.
\]

Điều này giải thích vì sao không thể chỉ thay tên ký hiệu rồi dùng chung một công thức cho hai bài toán.

## 2. Phân hoạch số nguyên

### 2.1. Định nghĩa

Một phân hoạch của số nguyên dương \(n\) là cách biểu diễn \(n\) thành tổng các số nguyên dương, trong đó **thứ tự các số hạng không quan trọng**.

Để mỗi phân hoạch có một cách viết chuẩn, ta sắp các số hạng không tăng:

\[
\lambda_1\ge\lambda_2\ge\cdots\ge\lambda_k\ge1,
\qquad
\lambda_1+\lambda_2+\cdots+\lambda_k=n.
\]

Các số \(\lambda_i\) gọi là các **phần** của phân hoạch. Có \(k\) phần và phần lớn nhất là \(\lambda_1\).

Ví dụ, các phân hoạch của 5 là:

\[
5,
\quad4+1,
\quad3+2,
\quad3+1+1,
\quad2+2+1,
\quad2+1+1+1,
\quad1+1+1+1+1.
\]

Có 7 phân hoạch. Ta ký hiệu:

\[
p(5)=7.
\]

Hai biểu thức \(3+2\) và \(2+3\) đại diện cho cùng một phân hoạch, không phải hai kết quả.

### 2.2. Phân biệt với hợp thành có thứ tự

Nếu thứ tự số hạng quan trọng, ta đang xét **hợp thành số nguyên**, còn gọi là phân tích thành tổng có thứ tự.

Với \(n=4\), có 5 phân hoạch:

\[
4,\quad3+1,\quad2+2,\quad2+1+1,\quad1+1+1+1.
\]

Nhưng có 8 hợp thành có thứ tự:

\[
4,\quad3+1,\quad1+3,\quad2+2,
\]

\[
2+1+1,\quad1+2+1,\quad1+1+2,\quad1+1+1+1.
\]

Với \(n\ge1\), số hợp thành có thứ tự là \(2^{n-1}\): viết \(n\) đơn vị thành một hàng và chọn có hoặc không đặt dấu ngăn ở mỗi trong \(n-1\) khoảng trống.

Công thức này không đếm phân hoạch số nguyên, vì nó phân biệt vị trí của các phần trong tổng.

### 2.3. Trường hợp n = 0

Quy ước:

\[
p(0)=1.
\]

Đây là một phân hoạch rỗng: không có phần nào và tổng bằng 0. Quy ước này đóng vai trò trường hợp cơ sở của các công thức truy hồi và thuật toán.

## 3. Phân hoạch số nguyên thành đúng k phần

Ký hiệu \(p(n,k)\) là số phân hoạch của \(n\) thành đúng \(k\) phần dương.

Ví dụ:

\[
p(5,2)=2
\]

vì chỉ có \(4+1\) và \(3+2\).

Ta có:

\[
p(n)=\sum_{k=0}^{n}p(n,k).
\]

Các điều kiện biên:

\[
p(0,0)=1,
\]

\[
p(n,0)=0\quad(n>0),
\qquad
p(0,k)=0\quad(k>0).
\]

Đặt \(p(n,k)=0\) khi \(n<0\), \(k<0\) hoặc \(k>n\). Với \(n\ge1\):

\[
p(n,1)=p(n,n)=1.
\]

### 3.1. Công thức truy hồi

Với \(n,k\ge1\):

\[
\boxed{p(n,k)=p(n-1,k-1)+p(n-k,k).}
\]

Chia các phân hoạch thành hai loại không giao nhau.

**Loại 1: có ít nhất một phần bằng 1.**

Bỏ đi một phần 1. Ta thu được phân hoạch của \(n-1\) thành \(k-1\) phần. Việc bỏ một số 1 không tạo nhiều kết quả khác nhau, vì các phần 1 giống nhau. Ngược lại, thêm một phần 1 khôi phục duy nhất phân hoạch ban đầu.

Có \(p(n-1,k-1)\) phân hoạch loại này.

**Loại 2: mọi phần đều ít nhất bằng 2.**

Trừ 1 ở từng phần. Tổng giảm \(k\), số phần vẫn là \(k\), và mỗi phần mới vẫn dương. Ta được phân hoạch của \(n-k\) thành \(k\) phần.

Phép cộng lại 1 vào mọi phần là phép đảo, nên có \(p(n-k,k)\) phân hoạch loại này.

Cộng hai loại cho công thức truy hồi.

### 3.2. Ví dụ dùng truy hồi

Tính \(p(7,3)\):

\[
p(7,3)=p(6,2)+p(4,3)=3+1=4.
\]

Bốn phân hoạch là:

\[
5+1+1,\quad4+2+1,\quad3+3+1,\quad3+2+2.
\]

Ba phân hoạch đầu có phần 1; phân hoạch cuối không có phần 1. Cách chia loại khớp với lập luận truy hồi.

## 4. Giới hạn kích thước phần và sơ đồ Ferrers

### 4.1. Đếm khi phần lớn nhất không vượt quá m

Gọi \(q(n,m)\) là số phân hoạch của \(n\) chỉ sử dụng các phần trong \(\{1,2,\ldots,m\}\).

Với \(n,m\ge1\):

\[
\boxed{q(n,m)=q(n,m-1)+q(n-m,m).}
\]

Hai loại là:

- Không có phần bằng \(m\): chỉ dùng các phần không vượt quá \(m-1\).
- Có phần bằng \(m\): bỏ một phần \(m\), phần còn lại có tổng \(n-m\) và vẫn được dùng phần \(m\).

Điều kiện biên:

\[
q(0,m)=1\quad(m\ge0),
\qquad
q(n,0)=0\quad(n>0).
\]

Đặt \(q(n,m)=0\) khi \(n<0\). Vì mọi phần của phân hoạch \(n\) không vượt quá \(n\), ta có:

\[
p(n)=q(n,n).
\]

### 4.2. Sơ đồ Ferrers và phân hoạch liên hợp

Biểu diễn phân hoạch bằng các hàng chấm căn trái. Phân hoạch \(7=4+2+1\) có sơ đồ:

```text
● ● ● ●
● ●
●
```

Đọc số chấm theo các cột, ta được:

\[
7=3+2+1+1.
\]

Đây là phân hoạch liên hợp của phân hoạch ban đầu. Đổi hàng và cột lần nữa sẽ khôi phục phân hoạch gốc, nên phép liên hợp là một song ánh.

Nó đổi vai trò:

- Số phần của phân hoạch ban đầu trở thành phần lớn nhất của phân hoạch liên hợp.
- Phần lớn nhất ban đầu trở thành số phần của phân hoạch liên hợp.

Do đó:

\[
\text{số phân hoạch thành đúng }k\text{ phần}
=
\text{số phân hoạch có phần lớn nhất đúng bằng }k.
\]

Tương tự, số phân hoạch có nhiều nhất \(k\) phần bằng số phân hoạch có mọi phần không vượt quá \(k\).

Cần giữ đúng từ “đúng” và “nhiều nhất”: hai loại điều kiện này không thể thay thế cho nhau.

## 5. Phân hoạch tập hợp

### 5.1. Định nghĩa

Một phân hoạch của tập \(X\) là một họ các tập con không rỗng:

\[
\Pi=\{B_1,B_2,\ldots,B_k\}
\]

thỏa mãn:

\[
B_i\cap B_j=\varnothing\quad(i\ne j),
\qquad
\bigcup_{i=1}^{k}B_i=X.
\]

Các tập \(B_i\) gọi là các **khối**. Mỗi phần tử của \(X\) thuộc đúng một khối.

Trong mô hình này:

- Các phần tử của \(X\) phân biệt với nhau.
- Các khối không có nhãn và không có thứ tự.
- Các khối đều không rỗng.

Do đó:

\[
\{\{A,B\},\{C\}\}
=
\{\{C\},\{B,A\}\}.
\]

Đổi thứ tự liệt kê khối hoặc đổi thứ tự viết phần tử bên trong khối không tạo phân hoạch mới.

### 5.2. Ví dụ với ba phần tử

Tập \(\{A,B,C\}\) có 5 phân hoạch:

\[
\{\{A,B,C\}\},
\]

\[
\{\{A\},\{B,C\}\},
\quad
\{\{B\},\{A,C\}\},
\quad
\{\{C\},\{A,B\}\},
\]

\[
\{\{A\},\{B\},\{C\}\}.
\]

Trong khi đó, số nguyên 3 chỉ có 3 phân hoạch:

\[
3,\quad2+1,\quad1+1+1.
\]

Kiểu kích thước \(2+1\) tạo ba phân hoạch tập hợp khác nhau vì có ba cách chọn phần tử đứng một mình.

### 5.3. Liên hệ với quan hệ tương đương

Mỗi phân hoạch tập hợp xác định một quan hệ:

\[
x\sim y
\quad\Longleftrightarrow\quad
x\text{ và }y\text{ nằm trong cùng một khối}.
\]

Quan hệ này phản xạ, đối xứng và bắc cầu, nên là quan hệ tương đương. Ngược lại, các lớp tương đương của một quan hệ tương đương tạo thành một phân hoạch.

Vì vậy, đếm phân hoạch tập hợp cũng là đếm những cách nhóm các phần tử thành các lớp tương đương.

## 6. Số Stirling loại hai

Ký hiệu:

\[
S(n,k)
\quad\text{hoặc}\quad
\left\{\begin{matrix}n\\k\end{matrix}\right\}
\]

là số phân hoạch của một tập \(n\) phần tử thành đúng \(k\) khối không rỗng. Đây là **số Stirling loại hai**.

Không nhầm \(S(n,k)\) với \(p(n,k)\): ký hiệu đầu theo dõi danh tính phần tử trong từng khối, ký hiệu sau chỉ theo dõi các kích thước.

Các điều kiện biên:

\[
S(0,0)=1,
\]

\[
S(n,0)=0\quad(n>0),
\qquad
S(0,k)=0\quad(k>0),
\]

\[
S(n,k)=0\quad(k>n).
\]

Với \(n\ge1\):

\[
S(n,1)=S(n,n)=1.
\]

### 6.1. Công thức truy hồi

Với \(n,k\ge1\):

\[
\boxed{S(n,k)=S(n-1,k-1)+kS(n-1,k).}
\]

Xét phần tử cuối cùng \(x\) trong tập \(n\) phần tử.

**Trường hợp 1: \(x\) đứng một mình trong một khối.**

Các phần tử còn lại phải tạo \(k-1\) khối. Có \(S(n-1,k-1)\) cách.

**Trường hợp 2: \(x\) cùng khối với ít nhất một phần tử khác.**

Bỏ \(x\) đi, còn một phân hoạch của \(n-1\) phần tử thành \(k\) khối. Có \(S(n-1,k)\) phân hoạch như vậy. Với mỗi phân hoạch, có \(k\) khối để đưa \(x\) vào, nên có \(kS(n-1,k)\) cách.

Các khối không có nhãn nhưng vẫn là \(k\) tập con khác nhau, do đó việc chọn khối nhận \(x\) vẫn có đúng \(k\) lựa chọn. Không cần gắn nhãn cho khối để lập luận này đúng.

### 6.2. Bảng giá trị nhỏ

| \(n\) | \(S(n,0)\) | \(S(n,1)\) | \(S(n,2)\) | \(S(n,3)\) | \(S(n,4)\) | \(S(n,5)\) |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | 0 | 1 | 3 | 1 | 0 | 0 |
| 4 | 0 | 1 | 7 | 6 | 1 | 0 |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 |

Ví dụ:

\[
S(4,2)=S(3,1)+2S(3,2)=1+2\cdot3=7.
\]

Bảy phân hoạch có thể chia theo kích thước khối:

- Kiểu \(3+1\): có 4 cách chọn phần tử đứng một mình.
- Kiểu \(2+2\): có 3 cách ghép thành hai cặp không có thứ tự.

Tổng là \(4+3=7\).

## 7. Số Bell: cho phép số khối thay đổi

Số Bell \(B_n\) là tổng số phân hoạch của tập \(n\) phần tử:

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k).}
\]

Các giá trị đầu:

| \(n\) | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| \(B_n\) | 1 | 1 | 2 | 5 | 15 | 52 |

\(B_0=1\) biểu diễn một phân hoạch rỗng của tập rỗng. Phân hoạch này có 0 khối; không được hiểu là một khối rỗng, vì các khối trong phân hoạch phải không rỗng.

Một truy hồi khác là:

\[
\boxed{B_{n+1}=\sum_{j=0}^{n}\binom njB_j.}
\]

Để giải thích, chọn một phần tử đặc biệt \(x\) trong tập \(n+1\) phần tử. Nếu có đúng \(j\) phần tử nằm **ngoài** khối chứa \(x\):

1. Chọn \(j\) phần tử đó: \(\binom nj\) cách.
2. Phân hoạch chúng tùy ý: \(B_j\) cách.
3. Mọi phần tử còn lại cùng \(x\) tạo khối duy nhất đã xác định.

Cộng theo \(j\) cho công thức. Việc nói rõ \(j\) đếm phần tử ngoài khối giúp tránh nhầm với cách chọn các phần tử cùng khối với \(x\).

## 8. Từ kích thước khối đến số phân hoạch tập hợp

Một phân hoạch tập hợp của \(n\) phần tử tạo ra một phân hoạch số nguyên của \(n\) bằng cách lấy kích thước các khối. Tuy nhiên, một kiểu kích thước thường tương ứng với nhiều phân hoạch tập hợp.

Giả sử có \(m_j\) khối kích thước \(j\). Khi đó:

\[
\sum_{j\ge1}j m_j=n,
\qquad
\sum_{j\ge1}m_j=k.
\]

Số phân hoạch tập hợp có đúng kiểu kích thước đó là:

\[
\boxed{
\frac{n!}{\displaystyle\prod_{j\ge1}(j!)^{m_j}m_j!}.
}
\]

Giải thích mẫu số:

- Mỗi khối kích thước \(j\) có \(j!\) thứ tự viết phần tử; các thứ tự đó không tạo khối mới.
- \(m_j\) khối cùng kích thước có thể hoán đổi \(m_j!\) cách mà không tạo phân hoạch mới.

Các khối khác kích thước đã được phân biệt bằng vị trí trong kiểu kích thước chuẩn, nên không chia thêm một \(k!\) tùy ý.

### Ví dụ với n = 5 và k = 2

Có hai phân hoạch số nguyên thành hai phần:

\[
5=4+1,
\qquad
5=3+2.
\]

Với tập gồm 5 phần tử phân biệt:

- Kiểu \(4+1\): \(5!/(4!1!)=5\) phân hoạch.
- Kiểu \(3+2\): \(5!/(3!2!)=10\) phân hoạch.

Do đó:

\[
p(5,2)=2,
\qquad
S(5,2)=5+10=15.
\]

### Ví dụ với hai khối cùng kích thước

Với kiểu \(4=2+2\), ta có \(m_2=2\). Số phân hoạch tập hợp là:

\[
\frac{4!}{(2!)^2\,2!}=3.
\]

Thừa số \(2!\) cuối loại việc đổi chỗ hai khối. Nếu bỏ nó, cùng một phân hoạch sẽ bị đếm hai lần.

## 9. Nhóm có nhãn thay đổi bài toán thế nào?

Nếu \(n\) phần tử phân biệt được chia vào \(k\) nhóm **có nhãn**, mỗi nhóm không rỗng, ta có thể:

1. Chọn một phân hoạch thành \(k\) khối: \(S(n,k)\) cách.
2. Gán \(k\) nhãn khác nhau cho các khối: \(k!\) cách.

Vậy số cách là:

\[
\boxed{k!S(n,k).}
\]

Đây cũng là số hàm toàn ánh từ tập \(n\) phần tử vào tập \(k\) nhãn.

Nếu các nhóm có nhãn được phép rỗng, với \(k\ge1\), mỗi phần tử có \(k\) lựa chọn độc lập, nên số cách là:

\[
k^n.
\]

Không được lấy \(k^n/k!\) để đếm mọi phân hoạch thành đúng \(k\) khối: các hàm được đếm trong \(k^n\) có thể bỏ trống một số nhóm, nên không tương ứng với đúng \(k\) khối không rỗng và không có số lần lặp đồng đều theo cách chia đó.

### Bảng chọn mô hình cho đúng k nhóm không rỗng

Với \(n\ge1\), \(1\le k\le n\):

| Đối tượng | Nhóm | Số cách |
|---|---|---:|
| Không phân biệt | Không có nhãn | \(p(n,k)\) |
| Không phân biệt | Có nhãn | \(\binom{n-1}{k-1}\) |
| Phân biệt | Không có nhãn | \(S(n,k)\) |
| Phân biệt | Có nhãn | \(k!S(n,k)\) |

Ở dòng thứ hai, ta đang đếm các bộ kích thước dương có thứ tự, tổng bằng \(n\), nên dùng phương pháp dấu ngăn.

Nếu nhóm được phép rỗng hoặc chỉ yêu cầu nhiều nhất \(k\) nhóm, công thức cần điều chỉnh. Ví dụ, chia các phần tử phân biệt thành nhiều nhất \(k\) khối không có nhãn được đếm bởi:

\[
\sum_{j=0}^{\min(k,n)}S(n,j).
\]

## 10. Tính bằng quy hoạch động

### 10.1. Tính số phân hoạch số nguyên p(n)

Ta xem mỗi kích thước phần \(1,2,\ldots,n\) như một loại được dùng không giới hạn. Mảng `ways[total]` lưu số cách tạo tổng `total` bằng những kích thước đã xử lý.

```java
import java.math.BigInteger;
import java.util.Arrays;

public final class IntegerPartitions {
    public static BigInteger count(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n phai khong am");
        }

        BigInteger[] ways = new BigInteger[n + 1];
        Arrays.fill(ways, BigInteger.ZERO);
        ways[0] = BigInteger.ONE;

        for (int part = 1; part <= n; part++) {
            for (int total = part; total <= n; total++) {
                ways[total] = ways[total].add(ways[total - part]);
            }
        }
        return ways[n];
    }
}
```

Vòng ngoài đi qua kích thước phần, nên không tạo lại cùng một phân hoạch theo các thứ tự khác nhau. Vòng trong tăng dần cho phép dùng cùng kích thước nhiều lần.

Sau khi xử lý `part = m`, bất biến là:

> `ways[t]` bằng số phân hoạch của `t` chỉ dùng các phần không vượt quá `m`.

Nếu đổi vòng ngoài thành tổng rồi thử mọi phần cho từng tổng, một thuật toán cộng tương tự có thể đếm các tổng **có thứ tự**. Nếu giữ vòng ngoài là kích thước nhưng cho vòng trong giảm dần, mỗi kích thước chỉ được dùng một lần, dẫn đến bài toán các phần đôi một khác nhau.

Thứ tự vòng lặp thể hiện mô hình toán học, không phải một chi tiết có thể thay đổi tùy ý.

Thuật toán dùng \(O(n^2)\) phép cộng số nguyên lớn và \(O(n)\) ô nhớ. Chi phí bit của phép cộng tăng theo độ lớn các số; đây chưa phải một khẳng định rằng mỗi phép cộng có thời gian hằng số.

### 10.2. Tính số Stirling loại hai

Dùng truy hồi:

\[
S(i,j)=S(i-1,j-1)+jS(i-1,j).
\]

Mã giả tính \(S(n,k)\), với \(0\le k\le n\):

```text
dp[0] = 1
 dp[1..k] = 0

for i = 1..n:
    for j = min(i, k) down to 1:
        dp[j] = dp[j - 1] + j * dp[j]
    dp[0] = 0

return dp[k]
```

Vòng lặp trong giảm dần để cả `dp[j - 1]` và `dp[j]` ở vế phải còn là giá trị của hàng trước. Sau mỗi hàng có ít nhất một phần tử, đặt `dp[0] = 0` vì không thể phân hoạch một tập không rỗng thành 0 khối.

Với các đầu vào biên, nên xử lý trực tiếp \(S(0,0)=1\), \(S(n,0)=0\) khi \(n>0\), và \(S(n,k)=0\) khi \(k>n\).

Đối với \(1\le k\le n\), thuật toán dùng \(O(nk)\) bước số học và \(O(k)\) ô nhớ. Để tính \(B_n\), có thể tính hàng \(S(n,0),\ldots,S(n,n)\) rồi cộng lại.

### 10.3. Hàm sinh của phân hoạch số nguyên

Một cách mô tả khác của \(p(n)\) là:

\[
\sum_{n\ge0}p(n)x^n
=
\prod_{j\ge1}\frac{1}{1-x^j}.
\]

Vì:

\[
\frac{1}{1-x^j}=1+x^j+x^{2j}+x^{3j}+\cdots,
\]

việc chọn \(x^{m_jj}\) ở thừa số thứ \(j\) tương ứng với dùng đúng \(m_j\) phần có kích thước \(j\). Tổng số mũ là tổng các phần.

Có thể hiểu công thức dưới dạng chuỗi lũy thừa hình thức: để lấy hệ số của \(x^n\), chỉ các thừa số \(j\le n\) và các số mũ không vượt quá \(n\) mới có ảnh hưởng. Không cần giả thiết hội tụ giải tích để dùng lập luận hệ số hữu hạn này.

## 11. Ứng dụng và giới hạn của mô hình

### 11.1. Chia các công việc có danh tính

Nếu từng công việc có mã riêng và chỉ cần biết các công việc được gom cùng nhau, số cách chia thành \(k\) nhóm là \(S(n,k)\).

Nếu mỗi nhóm được gán cho một máy chủ có tên cụ thể và mọi máy đều nhận ít nhất một công việc, số cách là \(k!S(n,k)\).

Công thức đếm không phản ánh thời gian xử lý, dung lượng hay ràng buộc phụ thuộc giữa các công việc. Các điều kiện bổ sung có thể loại một phần các cách chia đã đếm.

### 11.2. Chia các đơn vị giống nhau

Nếu có \(n\) đơn vị giống nhau và chỉ quan tâm kích thước các nhóm không có nhãn, ta dùng phân hoạch số nguyên.

Nếu các vùng chứa có nhãn, các bộ kích thước khác thứ tự là khác nhau. Khi có \(k\ge1\) vùng có nhãn và cho phép rỗng, số cách phân bổ là:

\[
\binom{n+k-1}{k-1}.
\]

Công thức dấu ngăn này khác \(p(n,k)\) vì nó theo dõi vị trí của từng vùng và cho phép kích thước bằng 0.

### 11.3. Phân cụm và quan hệ tương đương

Một kết quả phân cụm của các điểm có danh tính có thể được mô hình hóa bằng phân hoạch tập hợp nếu mỗi điểm thuộc đúng một cụm không rỗng.

Mô hình này không phù hợp trực tiếp với phân cụm chồng lấn, nơi một điểm được phép thuộc nhiều cụm. Khi đó điều kiện các khối đôi một rời nhau không còn đúng.

Số Bell đếm mọi phân hoạch, không phải chỉ những phân hoạch thỏa một tiêu chuẩn khoảng cách hoặc chất lượng phân cụm cụ thể.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Coi \(3+2\) và \(2+3\) là hai phân hoạch số nguyên | Sắp phần theo thứ tự chuẩn; phân hoạch không xét thứ tự |
| Coi hai nhóm có cùng kích thước là cùng một phân hoạch tập hợp | Kiểm tra danh tính các phần tử trong từng khối |
| Cho phép khối rỗng trong định nghĩa phân hoạch tập hợp | Khối phải không rỗng; tập rỗng có phân hoạch rỗng |
| Dùng \(p(n,k)\) thay cho \(S(n,k)\) | Phân biệt kích thước nhóm với thành phần nhóm |
| Quên nhãn của máy hoặc vai trò của nhóm | Nhóm có nhãn và nhóm không nhãn là hai không gian kết quả khác nhau |
| Chia \(k^n\) cho \(k!\) mà không kiểm tra nhóm rỗng | Muốn đúng \(k\) khối phải xét các hàm toàn ánh |
| Đổi thứ tự vòng lặp trong DP mà không đổi giải thích | Viết bất biến để xác định thuật toán đang đếm gì |
| Chỉ dùng kiểu số nhỏ cho mọi \(n\) | Số phân hoạch tăng nhanh; chọn kiểu số phù hợp |

## 13. Bài tập tự luyện có lời giải

### Bài 1. So sánh hai loại phân hoạch

Tính \(p(4,2)\) và \(S(4,2)\).

**Lời giải:** phân hoạch số nguyên thành hai phần là \(3+1\), \(2+2\), nên:

\[
p(4,2)=2.
\]

Với bốn phần tử phân biệt, có 4 cách cho kiểu \(3+1\) và 3 cách cho kiểu \(2+2\), nên:

\[
S(4,2)=7.
\]

### Bài 2. Dùng truy hồi Stirling

Tính \(S(5,3)\), biết \(S(4,2)=7\) và \(S(4,3)=6\).

**Lời giải:**

\[
S(5,3)=S(4,2)+3S(4,3)=7+18=25.
\]

Hạng đầu tương ứng với phần tử thứ năm đứng một mình; hạng sau tương ứng với việc đưa nó vào một trong ba khối có sẵn.

### Bài 3. Đếm theo kiểu kích thước

Có 6 phần tử phân biệt. Có bao nhiêu phân hoạch thành ba khối, mỗi khối có đúng hai phần tử?

**Lời giải:** có \(m_2=3\), nên:

\[
\frac{6!}{(2!)^3\,3!}=15.
\]

Mỗi \(2!\) loại thứ tự trong một cặp; \(3!\) loại thứ tự liệt kê ba cặp.

### Bài 4. Nhóm có nhãn

Phân 5 công việc phân biệt cho 2 máy chủ A và B sao cho máy nào cũng nhận ít nhất một việc. Có bao nhiêu cách?

**Lời giải:**

\[
2!S(5,2)=2\cdot15=30.
\]

Cũng có thể lấy mọi cách phân công rồi trừ hai trường hợp một máy nhận hết:

\[
2^5-2=30.
\]

Hai máy có tên cụ thể nên đổi công việc giữa A và B có thể tạo cách phân công mới.

### Bài 5. Phân hoạch số nguyên hay phân bổ có nhãn?

Có 5 vật giống nhau, chia vào 2 hộp có nhãn, mỗi hộp không rỗng. Kết quả có phải \(p(5,2)=2\) không?

**Lời giải:** không. Các bộ số lượng là:

\[
(1,4),(2,3),(3,2),(4,1).
\]

Có 4 cách, cũng bằng \(\binom41\). Nếu hai hộp không có nhãn và chỉ quan tâm hai kích thước, mới có hai kết quả \(4+1\) và \(3+2\).

### Bài 6. Đọc điều kiện nhiều nhất k khối

Một tập 4 phần tử phân biệt được chia thành nhiều nhất 2 khối không rỗng. Có bao nhiêu phân hoạch?

**Lời giải:**

\[
S(4,1)+S(4,2)=1+7=8.
\]

Không cộng thêm một kết quả “0 khối” vì tập ban đầu không rỗng.

## 14. Các ý cần ghi nhớ

- Phân hoạch số nguyên theo dõi các kích thước dương có tổng bằng \(n\), không xét thứ tự.
- Phân hoạch tập hợp theo dõi những phần tử phân biệt nằm cùng nhau trong các khối không rỗng, không có nhãn.
- \(p(n,k)\) và \(S(n,k)\) đếm hai loại đối tượng khác nhau.
- Truy hồi phân hoạch số nguyên có thể dựa vào việc có phần 1 hay không; truy hồi Stirling dựa vào vị trí của một phần tử đặc biệt.
- Số Bell \(B_n\) cộng các số Stirling theo mọi số khối.
- Gắn nhãn cho đúng \(k\) khối không rỗng tạo hệ số \(k!\); cho phép nhóm rỗng làm thay đổi không gian cần đếm.
- Khi chuyển công thức thành DP, thứ tự cập nhật phải khớp với bất biến và quy tắc cho phép lặp của mô hình.