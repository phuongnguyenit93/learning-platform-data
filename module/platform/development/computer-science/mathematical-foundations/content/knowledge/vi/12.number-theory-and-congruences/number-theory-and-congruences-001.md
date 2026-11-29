# Phép chia hết, ước số và bội số

Khi kiểm tra một khối dữ liệu có chứa đúng số bản ghi nguyên vẹn hay không, chia một mảng thành các nhóm bằng nhau, hoặc xác định các thời điểm một tác vụ định kỳ chạy, ta đang sử dụng quan hệ chia hết. Quan hệ này là một công cụ cơ bản để chuyển các yêu cầu như “không có phần dư”, “lặp theo chu kỳ” hay “được ghép từ các khối nguyên vẹn” thành mệnh đề toán học.

Bài học xây dựng phép chia hết trên số nguyên, phân biệt ước số với thương số, giải thích vai trò của số 0 và dấu âm, rồi dùng định nghĩa để chứng minh tính chất và thiết kế các phép kiểm tra trong chương trình.

## 1. Định nghĩa chia hết trên số nguyên

Cho \(a,b\in\mathbb Z\). Ta nói **\(a\) chia hết \(b\)**, hay **\(b\) chia hết cho \(a\)**, nếu tồn tại một số nguyên \(k\) sao cho:

\[
\boxed{b=ak}.
\]

Ký hiệu:

\[
a\mid b.
\]

Nếu không tồn tại số nguyên như vậy, viết \(a\nmid b\).

Trong phát biểu \(a\mid b\):

- \(a\) là một **ước số** của \(b\).
- \(b\) là một **bội số** của \(a\).
- \(k\) là số nguyên chứng kiến quan hệ chia hết; nếu \(a\ne0\), nó chính là thương chính xác \(b/a\).

Ví dụ:

\[
3\mid12\quad\text{vì}\quad12=3\cdot4,
\]

\[
5\nmid12\quad\text{vì không có }k\in\mathbb Z\text{ thỏa }12=5k.
\]

Điều kiện \(k\in\mathbb Z\) là thiết yếu. Nếu cho phép \(k\) là số hữu tỉ, mọi số nguyên khác 0 đều chia được mọi số nguyên theo dạng \(b=a(b/a)\), và ta sẽ đánh mất ý nghĩa của quan hệ chia hết.

### Cách đọc và hướng của ký hiệu

\(3\mid12\) và \(12\mid3\) là hai mệnh đề khác nhau. Mệnh đề thứ nhất đúng, mệnh đề thứ hai sai.

Để tránh đảo chiều, có thể đọc \(a\mid b\) là “\(b\) được tạo bởi một số nguyên lần \(a\)”. Ký hiệu \(\mid\) ở đây là một quan hệ cho kết quả đúng hoặc sai, không phải ký hiệu tính thương.

## 2. Dấu âm và các trường hợp liên quan đến số 0

### 2.1. Dấu âm không làm thay đổi khả năng chia hết

Ta có:

\[
a\mid b\iff(-a)\mid b\iff a\mid(-b)\iff(-a)\mid(-b).
\]

Ví dụ:

\[
-4\mid12\quad\text{vì}\quad12=(-4)(-3),
\]

\[
4\mid-12\quad\text{vì}\quad-12=4(-3).
\]

Nếu \(a,b\ne0\), điều này cũng cho:

\[
a\mid b\iff |a|\mid|b|.
\]

Khi liệt kê ước của một số nguyên dương trong bài toán phổ thông hoặc lập trình, ta thường chỉ liệt kê **ước dương**. Cần nêu rõ quy ước đó, vì trong \(\mathbb Z\), các ước âm cũng hợp lệ.

### 2.2. Mọi số nguyên đều chia hết số 0

Với mọi \(a\in\mathbb Z\):

\[
a\mid0,
\]

vì \(0=a\cdot0\).

Điều này bao gồm \(a=0\). Theo định nghĩa bằng sự tồn tại số nguyên \(k\), ta có:

\[
0\mid0.
\]

Tuy nhiên, \(0\mid b\) với \(b\ne0\) là sai, vì \(0\cdot k=0\) với mọi số nguyên \(k\). Tóm lại:

\[
\boxed{0\mid b\iff b=0}.
\]

### 2.3. Chia hết không đồng nghĩa phép chia cho 0 được định nghĩa

Mệnh đề \(0\mid0\) đúng theo định nghĩa quan hệ không cung cấp một giá trị cho phép chia \(0/0\). Có vô số số nguyên \(k\) thỏa \(0=0k\), nên không có một thương duy nhất.

Một số tài liệu quy ước từ đầu rằng “ước số” phải khác 0. Trong bài này, quan hệ \(a\mid b\) được định nghĩa cho mọi \(a,b\in\mathbb Z\) bằng \(b=ak\). Khi nói đến phép chia lấy thương và dư, số chia luôn được yêu cầu khác 0; khi liệt kê ước bằng thuật toán, ta sẽ dùng số đầu vào dương.

## 3. Ước số khác thương số

Xét phép chia:

\[
12=3\cdot4.
\]

Cả \(3\) và \(4\) đều là ước của \(12\). Nếu chọn số chia là \(3\), thương là \(4\); nếu chọn số chia là \(4\), thương là \(3\).

| Thuật ngữ | Vai trò trong \(12=3\cdot4\) khi chia cho \(3\) |
|---|---|
| Số bị chia | \(12\) |
| Số chia | \(3\) |
| Thương | \(4\) |
| Một ước của \(12\) | \(3\), đồng thời \(4\) cũng là một ước |
| Một bội của \(3\) | \(12\) |

“Ước” là một quan hệ giữa hai số; “thương” là kết quả của một phép chia cụ thể. Không nên dùng hai từ này thay thế cho nhau.

## 4. Tập các ước và tập các bội

### 4.1. Các ước dương của một số dương

Với \(n>0\), ký hiệu:

\[
D^+(n)=\{d\in\mathbb Z_{>0}\mid d\mid n\}.
\]

Ví dụ:

\[
D^+(12)=\{1,2,3,4,6,12\}.
\]

Trong toàn bộ \(\mathbb Z\), các ước của \(12\) là:

\[
\{-12,-6,-4,-3,-2,-1,1,2,3,4,6,12\}.
\]

Nếu \(d>0\) và \(d\mid n\) với \(n>0\), thì \(1\le d\le n\). Thật vậy, \(n=dk\) với \(k\) là số nguyên dương, nên \(n\ge d\). Vì vậy một số nguyên dương có hữu hạn ước dương.

Đối với số 0, mọi số nguyên dương đều là ước của nó, nên không có một danh sách hữu hạn tương tự.

### 4.2. Các bội nguyên

Tập các bội nguyên của \(a\) là:

\[
M(a)=\{ak\mid k\in\mathbb Z\}.
\]

Ví dụ:

\[
M(4)=\{\ldots,-12,-8,-4,0,4,8,12,\ldots\}.
\]

Nếu chỉ quan tâm bội không âm hoặc bội dương, phải giới hạn \(k\) tương ứng. Tập bội nguyên của một số khác 0 là vô hạn, còn:

\[
M(0)=\{0\}.
\]

Ta có thể viết ngắn:

\[
a\mid b\iff b\in M(a).
\]

### 4.3. Một số trường hợp nền tảng

Với mọi \(n\in\mathbb Z\):

\[
1\mid n,\qquad -1\mid n,\qquad n\mid n.
\]

Ngoài ra:

\[
a\mid1\iff a\in\{-1,1\}.
\]

Nếu chỉ xét số nguyên dương, số \(1\) có đúng một ước dương là chính nó. Những tính chất này thường là các trường hợp biên cần xét khi viết chứng minh hoặc thuật toán.

## 5. Phép chia có dư và tiêu chuẩn kiểm tra chia hết

### 5.1. Định lý chia có dư

Với mọi số nguyên \(b\) và mọi số nguyên dương \(d\), tồn tại duy nhất hai số nguyên \(q,r\) sao cho:

\[
\boxed{b=dq+r,\qquad0\le r<d}.
\]

Trong đó \(q\) là thương và \(r\) là số dư theo quy ước Euclid.

Ví dụ:

\[
17=5\cdot3+2,
\]

\[
-17=5\cdot(-4)+3.
\]

Ví dụ số âm vẫn có dư không âm, vì quy ước đang dùng là \(0\le r<d\).

### 5.2. Vì sao thương và dư là duy nhất?

Nếu đồng thời:

\[
b=dq+r=dq'+r',\qquad0\le r,r'<d,
\]

thì:

\[
d(q-q')=r'-r.
\]

Vế phải có trị tuyệt đối nhỏ hơn \(d\), trong khi một bội khác 0 của \(d\) phải có trị tuyệt đối ít nhất \(d\). Do đó hai vế phải bằng 0, suy ra \(q=q'\) và \(r=r'\).

Sự tồn tại có thể thấy bằng cách chọn số nhỏ nhất không âm trong các số dạng \(b-dq\). Nếu số đó còn lớn hơn hoặc bằng \(d\), trừ tiếp \(d\) tạo được số không âm nhỏ hơn, mâu thuẫn. Vì thế số nhỏ nhất đó nằm trong khoảng yêu cầu.

### 5.3. Chia hết tương đương dư bằng 0

Với \(d>0\):

\[
\boxed{d\mid b\iff r=0}.
\]

Nếu \(r=0\), đẳng thức \(b=dq\) trực tiếp cho quan hệ chia hết. Ngược lại, nếu \(b=dk\), thì \((k,0)\) là cặp thương–dư hợp lệ; tính duy nhất buộc \(r=0\).

Đây là cơ sở toán học của phép kiểm tra `b % d == 0` trong nhiều ngôn ngữ lập trình khi số chia khác 0.

## 6. Các tính chất cơ bản và chứng minh từ định nghĩa

### 6.1. Tính phản xạ

\[
a\mid a.
\]

Chứng minh: \(a=a\cdot1\).

### 6.2. Tính bắc cầu

Nếu \(a\mid b\) và \(b\mid c\), thì:

\[
a\mid c.
\]

**Chứng minh:** Có \(m,n\in\mathbb Z\) sao cho \(b=am\) và \(c=bn\). Thế vào:

\[
c=(am)n=a(mn).
\]

Vì \(mn\in\mathbb Z\), suy ra \(a\mid c\).

Trong mô hình khối dữ liệu, nếu mỗi trang gồm một số nguyên khối nhỏ và mỗi tệp gồm một số nguyên trang, thì mỗi tệp cũng gồm một số nguyên khối nhỏ.

### 6.3. Bảo toàn qua tổ hợp tuyến tính nguyên

Nếu \(a\mid b\) và \(a\mid c\), thì với mọi \(u,v\in\mathbb Z\):

\[
\boxed{a\mid(ub+vc)}.
\]

**Chứng minh:** Viết \(b=am\), \(c=an\). Khi đó:

\[
ub+vc=uam+van=a(um+vn).
\]

Hệ số \(um+vn\) là số nguyên.

Các trường hợp riêng quan trọng:

\[
a\mid(b+c),\qquad a\mid(b-c),\qquad a\mid kb
\]

khi các giả thiết tương ứng được thỏa mãn.

Ví dụ, vì \(6\mid18\) và \(6\mid30\), ta có:

\[
6\mid(2\cdot18-30)=6.
\]

### 6.4. Một phép biến đổi hai chiều

Với mọi \(k\in\mathbb Z\):

\[
a\mid b\quad\text{và}\quad a\mid c
\]

khi và chỉ khi:

\[
a\mid b\quad\text{và}\quad a\mid(c-kb).
\]

Chiều thuận dùng tính chất tổ hợp tuyến tính. Chiều ngược dùng:

\[
c=(c-kb)+kb.
\]

Đây là dạng lập luận thường xuất hiện khi thay một số bởi hiệu của nó với một bội của số khác để làm bài toán nhỏ hơn.

### 6.5. Nhân và khử một thừa số chung

Nếu \(a\mid b\), thì với mọi \(c\in\mathbb Z\):

\[
ac\mid bc.
\]

Vì từ \(b=ak\), suy ra \(bc=(ac)k\).

Chiều ngược cần \(c\ne0\):

\[
ac\mid bc\text{ và }c\ne0\quad\Longrightarrow\quad a\mid b.
\]

Thật vậy, \(bc=ack\); khử \(c\) trong đẳng thức số nguyên được \(b=ak\).

Nếu \(c=0\), giả thiết trở thành \(0\mid0\), luôn đúng theo định nghĩa của bài, và không cung cấp thông tin về \(a\mid b\). Chẳng hạn \(2\cdot0\mid3\cdot0\), nhưng \(2\nmid3\).

## 7. Chia hết và thứ tự

Với hai số nguyên dương \(a,b\), nếu \(a\mid b\) thì \(a\le b\). Tuy nhiên chiều ngược sai:

\[
4\le6\quad\text{nhưng}\quad4\nmid6.
\]

Trên \(\mathbb Z_{>0}\), quan hệ chia hết có:

- Phản xạ.
- Bắc cầu.
- Phản đối xứng: nếu \(a\mid b\) và \(b\mid a\), thì \(a=b\).

Vì vậy nó là một thứ tự bộ phận. Không phải mọi cặp đều so sánh được; chẳng hạn \(4\nmid6\) và \(6\nmid4\).

Trên toàn bộ \(\mathbb Z\), tính phản đối xứng không còn đúng:

\[
2\mid-2,\qquad-2\mid2,\qquad2\ne-2.
\]

Nếu hai số nguyên khác 0 chia hết lẫn nhau, điều ta kết luận được là \(|a|=|b|\). Việc thay không gian từ số nguyên dương sang toàn bộ số nguyên làm thay đổi tính chất của quan hệ.

Mối liên hệ này giúp thống nhất hai cách nhìn: chia hết vừa là một khái niệm số học, vừa có thể dùng làm quan hệ thứ tự để mô hình hóa các ràng buộc về ghép khối hay chu kỳ.

## 8. Ước chung và bội chung

Cho các số nguyên dương \(a,b\).

- Một **ước chung** là số nguyên dương \(d\) thỏa \(d\mid a\) và \(d\mid b\).
- Một **bội chung dương** là số nguyên dương \(m\) thỏa \(a\mid m\) và \(b\mid m\).

Ví dụ với \(12\) và \(18\):

\[
D^+(12)\cap D^+(18)=\{1,2,3,6\}.
\]

Các bội chung dương là:

\[
36,72,108,\ldots
\]

Trong chương trình lập lịch, nếu hai tác vụ chạy sau mỗi \(12\) và \(18\) đơn vị thời gian kể từ cùng mốc 0, thì một thời điểm dương cả hai cùng chạy phải là bội chung của hai chu kỳ.

Ước chung lớn nhất và bội chung nhỏ nhất là các lựa chọn đặc biệt trong những tập này. Trước khi tìm chúng, cần xác định đúng các điều kiện chia hết, thay vì chỉ so sánh độ lớn của các số.

## 9. Liệt kê ước bằng các cặp thừa số

Nếu \(d\mid n\) và \(n>0,d>0\), thì:

\[
n=dq,\qquad q=\frac nd\in\mathbb Z_{>0}.
\]

Hai số \(d,q\) tạo thành một cặp ước. Ít nhất một trong hai không vượt quá \(\sqrt n\), vì nếu cả hai đều lớn hơn \(\sqrt n\), tích của chúng sẽ lớn hơn \(n\).

Vì vậy, để tìm mọi ước dương, chỉ cần thử:

\[
1\le d\le\lfloor\sqrt n\rfloor.
\]

Mỗi khi \(d\mid n\), ghi nhận cả \(d\) và \(n/d\). Nếu hai số bằng nhau, chỉ ghi một lần.

Ví dụ với \(n=36\):

| Ước nhỏ \(d\) | Ước ghép cặp \(36/d\) |
|---:|---:|
| 1 | 36 |
| 2 | 18 |
| 3 | 12 |
| 4 | 9 |
| 6 | 6 |

Sắp tăng dần, ta được:

\[
D^+(36)=\{1,2,3,4,6,9,12,18,36\}.
\]

Các ước khác \(\sqrt n\) được ghép đôi. Do đó số ước dương là số lẻ khi và chỉ khi \(n\) là số chính phương: đúng lúc đó có một ước ghép với chính nó.

### Ví dụ Java

```java
import java.util.ArrayList;
import java.util.List;

public class Divisors {
    public static List<Long> positiveDivisors(long n) {
        if (n <= 0) {
            throw new IllegalArgumentException("n must be positive");
        }

        List<Long> small = new ArrayList<>();
        List<Long> large = new ArrayList<>();

        for (long d = 1; d <= n / d; d++) {
            if (n % d == 0) {
                small.add(d);
                long paired = n / d;
                if (paired != d) {
                    large.add(paired);
                }
            }
        }

        for (int i = large.size() - 1; i >= 0; i--) {
            small.add(large.get(i));
        }
        return small;
    }
}
```

Điều kiện `d <= n / d` tương đương \(d^2\le n\) với các số dương, nhưng tránh tính `d * d`, vốn có thể tràn kiểu `long`.

Danh sách `small` tăng dần; các phần tử `large` được phát hiện theo thứ tự giảm dần. Đảo thứ tự khi ghép cho kết quả đã sắp xếp mà không cần một bước sắp xếp riêng.

Thuật toán thực hiện \(O(\sqrt n)\) lần thử chia và dùng \(O(\tau(n))\) bộ nhớ để lưu kết quả, trong đó \(\tau(n)\) là số ước dương của \(n\). Đây là đánh giá theo giá trị số \(n\); nếu đầu vào có \(k\) bit, \(\sqrt n\) có thể tăng theo cỡ \(2^{k/2}\), nên không phải thời gian đa thức theo số bit đầu vào.

## 10. Kiểm tra chia hết trong Java

Với số chia khác 0, kiểm tra phần dư bằng 0 là cách trực tiếp:

```java
boolean divisible = dividend % divisor == 0;
```

Nếu muốn một hàm biểu diễn đúng quan hệ toán học \(a\mid b\) theo quy ước của bài, kể cả số 0:

```java
static boolean divides(long a, long b) {
    if (a == 0) {
        return b == 0;
    }
    return b % a == 0;
}
```

Ví dụ:

```text
divides(3, 12)   -> true
divides(5, 12)   -> false
divides(-4, 12)  -> true
divides(7, 0)    -> true
divides(0, 7)    -> false
divides(0, 0)    -> true
```

Nhánh `a == 0` thực hiện định nghĩa toán học; Java không cho phép tính phần dư với số chia 0.

### Số dư với đầu vào âm

Java chia số nguyên theo hướng làm tròn thương về 0, nên `%` không luôn trùng với số dư không âm trong định lý chia có dư:

```java
-17 % 5                 // -2
Math.floorMod(-17, 5)    // 3
```

Cả hai vẫn cho kết quả 0 đúng lúc \(5\) chia hết số bị chia. Vì vậy, kiểm tra chia hết bằng `% == 0` hợp lệ với số chia khác 0, kể cả khi có số âm; còn khi cần số dư chuẩn trong khoảng \([0,d)\) với \(d>0\), có thể dùng `Math.floorMod`.

Không nên kiểm tra chia hết bằng số thực, chẳng hạn so sánh `b / (double) a` với một số nguyên gần nó: việc làm tròn có thể làm mất tính chính xác. Cũng không cần tìm một \(k\) rồi tính lại `a * k`, vì phép nhân kiểu số nguyên cố định có thể tràn. Kiểm tra phần dư tránh được bước nhân đó.

## 11. Mô hình hóa: bản ghi cố định và căn chỉnh khối

### 11.1. Một vùng dữ liệu có chứa nguyên số bản ghi không?

Giả sử mỗi bản ghi chiếm \(d>0\) byte và vùng dữ liệu dài \(b\ge0\) byte. Vùng đó chứa nguyên số bản ghi, không có phần dư, khi và chỉ khi:

\[
d\mid b.
\]

Ví dụ với \(d=24\):

- \(b=168\): \(168=24\cdot7\), có đúng 7 bản ghi.
- \(b=170\): \(170=24\cdot7+2\), còn dư 2 byte.
- \(b=0\): có đúng 0 bản ghi; \(24\mid0\) phù hợp mô hình.

Điều kiện số học chỉ kiểm tra độ dài. Để kết luận nội dung hợp lệ, một chương trình còn phải kiểm tra các yêu cầu định dạng khác của bản ghi.

### 11.2. Tính phần đệm để đủ khối

Giả sử \(b=dq+r\), \(0\le r<d\). Số byte cần thêm ít nhất để độ dài chia hết cho \(d\) là:

\[
p=
\begin{cases}
0,&r=0,\\
d-r,&r>0.
\end{cases}
\]

Có thể viết:

\[
p=(d-r)\bmod d.
\]

Ví dụ \(b=130\), \(d=32\): có \(r=2\), nên thêm \(30\) byte để được \(160=32\cdot5\).

Tính nhỏ nhất được chứng minh vì khi \(r>0\), với mọi \(0\le t<d-r\), ta có \(0<r+t<d\), nên \(b+t\) chưa thể chia hết cho \(d\).

### 11.3. Bảo toàn căn chỉnh bằng phép cộng

Nếu vị trí đầu \(x\) và độ dài khối \(\ell\) đều là bội của \(d\), thì:

\[
d\mid x\text{ và }d\mid\ell
\quad\Longrightarrow\quad
 d\mid(x+\ell).
\]

Vì vậy vị trí đầu của khối kế tiếp vẫn căn chỉnh. Ngược lại, nếu đầu và cuối đều căn chỉnh thì độ dài cũng phải là bội của \(d\), nhờ tính chất hiệu hai bội.

Đây là một ví dụ về dùng tính chất chia hết làm bất biến trong lập luận về chương trình.

## 12. Chứng minh chẵn lẻ bằng quan hệ chia hết

Một số nguyên \(n\) là **chẵn** khi \(2\mid n\), tức có dạng \(n=2k\). Một số nguyên là **lẻ** khi có dạng \(n=2k+1\).

Theo định lý chia có dư với số chia 2, mọi số nguyên thuộc đúng một trong hai dạng này.

### Ví dụ: tổng hai số lẻ là số chẵn

Cho \(a=2m+1\), \(b=2n+1\). Khi đó:

\[
a+b=2(m+n+1).
\]

Vì \(m+n+1\in\mathbb Z\), ta có \(2\mid(a+b)\).

### Ví dụ: tích hai số nguyên liên tiếp là số chẵn

Nếu \(n\) chẵn thì \(2\mid n\), nên \(2\mid n(n+1)\). Nếu \(n\) lẻ thì \(n+1\) chẵn, cũng suy ra \(2\mid n(n+1)\).

Hai trường hợp bao phủ mọi số nguyên, nên:

\[
\forall n\in\mathbb Z,\qquad2\mid n(n+1).
\]

Các chứng minh này không dựa vào việc thử nhiều giá trị. Chúng dùng dạng đại số được bảo đảm bởi định nghĩa và phép chia có dư.

## 13. Những suy luận sai thường gặp

### 13.1. “Chia hết một tích thì chia hết một thừa số”

Mệnh đề sau sai nói chung:

\[
a\mid bc\quad\Longrightarrow\quad a\mid b\text{ hoặc }a\mid c.
\]

Phản ví dụ:

\[
6\mid(2\cdot3),\qquad6\nmid2,\qquad6\nmid3.
\]

Các kết luận mạnh hơn cần giả thiết bổ sung, chẳng hạn về số nguyên tố hoặc tính nguyên tố cùng nhau. Không được bỏ qua những giả thiết đó.

### 13.2. “Cùng chia hết cho một số thì tổng phải chia hết cho tích”

Từ \(a\mid b\) và \(a\mid c\), ta có \(a\mid(b+c)\), nhưng không thể suy ra một thừa số lớn hơn tùy ý. Chẳng hạn \(4\mid8\), \(4\mid12\), nhưng \(16\nmid20\).

### 13.3. “Nếu chia hết hai số thì tích hai ước cũng chia hết”

Mệnh đề:

\[
a\mid n\text{ và }b\mid n\quad\Longrightarrow\quad ab\mid n
\]

cũng sai. Ví dụ \(4\mid12\) và \(6\mid12\), nhưng \(24\nmid12\). Hai ước có thể dùng chung các thừa số của \(n\).

### 13.4. “Không chia hết thì số dư luôn dương trong chương trình”

Điều này đúng với số dư Euclid khi số chia dương, nhưng không đúng với mọi toán tử `%` của ngôn ngữ lập trình. Cần phân biệt quy ước toán học với quy tắc tính thương–dư của ngôn ngữ.

### 13.5. Quên miền và điều kiện khác 0

Các bước như viết \(b/a\), khử một thừa số hoặc suy ra \(a\le b\) cần điều kiện tương ứng. Quan hệ chia hết có thể xử lý số 0 bằng định nghĩa, nhưng các thao tác phép chia không tự được phép vì thế.

## 14. Từ chia hết đến đồng dư

Với môđun dương \(m\), hai số nguyên \(a,b\) được gọi là đồng dư theo môđun \(m\) khi:

\[
m\mid(a-b).
\]

Chẳng hạn:

\[
5\mid(17-2),
\]

nên \(17\) và \(2\) có cùng phần dư khi chia cho 5.

Điểm nối quan trọng là chuyển một so sánh về phần dư thành một mệnh đề chia hết của hiệu. Các tính chất về hiệu và tổ hợp tuyến tính ở trên vì thế tiếp tục được dùng khi lập luận về đồng dư, chỉ số tuần hoàn và chu kỳ.

## 15. Bài tập tự luyện có hướng dẫn

### Bài 1: Đọc đúng ký hiệu

Xác định đúng/sai và nêu một số nguyên làm chứng nếu đúng:

\[
4\mid28,\quad28\mid4,\quad-3\mid12,\quad7\mid0,\quad0\mid7.
\]

**Hướng dẫn:** Các mệnh đề đúng là \(4\mid28\) với \(k=7\), \(-3\mid12\) với \(k=-4\), \(7\mid0\) với \(k=0\). Hai mệnh đề còn lại sai.

### Bài 2: Tìm ước và tránh đếm trùng

Liệt kê mọi ước dương của \(49\), rồi giải thích vì sao số ước là lẻ.

**Hướng dẫn:** Các cặp là \((1,49)\), \((7,7)\). Danh sách là \(\{1,7,49\}\); ước \(7\) chỉ được tính một lần.

### Bài 3: Một tổ hợp tuyến tính

Cho \(d\mid a\) và \(d\mid b\). Chứng minh \(d\mid(5a-3b)\).

**Hướng dẫn:** Viết \(a=dx\), \(b=dy\). Khi đó \(5a-3b=d(5x-3y)\), với \(5x-3y\) là số nguyên.

### Bài 4: Số dư của số âm

Viết \(-23=7q+r\) với \(0\le r<7\). Sau đó xác định \(7\mid-23\) có đúng không.

**Hướng dẫn:** \(-23=7(-4)+5\). Số dư bằng 5, nên không chia hết. Trong Java, `-23 % 7` là \(-2\); kết quả khác quy ước Euclid nhưng vẫn khác 0.

### Bài 5: Căn chỉnh dữ liệu

Mỗi khối gồm 64 byte. Một vùng dữ liệu dài 1000 byte cần thêm ít nhất bao nhiêu byte để có độ dài là bội của 64?

**Hướng dẫn:** \(1000=64\cdot15+40\). Cần thêm \(64-40=24\) byte để đạt \(1024\).

### Bài 6: Kiểm tra điều kiện khử

Từ \(ac\mid bc\), có luôn suy ra \(a\mid b\) không?

**Hướng dẫn:** Chỉ bảo đảm khi \(c\ne0\). Với \(a=2,b=3,c=0\), giả thiết đúng nhưng kết luận sai.

### Bài 7: Chứng minh hai chiều

Với \(d>0\), chứng minh rằng nếu \(d\mid a\) thì:

\[
d\mid b\iff d\mid(a+b).
\]

**Hướng dẫn:** Chiều thuận dùng tổng hai bội của \(d\). Chiều ngược dùng \(b=(a+b)-a\). Phải chứng minh cả hai chiều để có dấu tương đương.

Khi xử lý một bài toán chia hết, điểm bắt đầu hữu ích nhất là viết rõ số nguyên làm chứng trong đẳng thức \(b=ak\). Từ đó, các tính chất, trường hợp biên và bất biến của thuật toán trở thành những bước biến đổi có thể kiểm tra trực tiếp.