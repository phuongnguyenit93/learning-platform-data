# Quan hệ đồng dư và các lớp số dư

Đồng hồ 24 giờ không phân biệt hai thời điểm chỉ khác nhau một số nguyên lần 24 giờ. Vị trí trong một mảng vòng cũng lặp lại sau mỗi số bước bằng độ dài mảng. Trong những mô hình đó, ta không cần giữ toàn bộ giá trị số nguyên; ta cần biết nó nằm ở đâu trong một chu kỳ.

**Quan hệ đồng dư** biểu diễn việc hai số khác nhau một bội của một mô-đun. Các **lớp số dư** gom những số như vậy vào cùng một đối tượng. Từ một tập số nguyên vô hạn, ta thu được một tập hữu hạn các lớp và có thể thực hiện phép cộng, phép nhân trên các lớp đó một cách nhất quán.

Bài học xây dựng quan hệ đồng dư từ chia hết, chứng minh đây là quan hệ tương đương, rồi giải thích lớp số dư và cách dùng chúng trong chương trình.

## 1. Định nghĩa quan hệ đồng dư

Cho một số nguyên dương \(m\), gọi là **mô-đun**. Với \(a,b\in\mathbb Z\), ta định nghĩa:

\[
a\equiv b\pmod m
\iff m\mid(a-b).
\]

Đọc là “\(a\) đồng dư với \(b\) mô-đun \(m\)”. Tương đương, tồn tại số nguyên \(k\) sao cho:

\[
a=b+km.
\]

Trong bài này luôn giả sử \(m>0\). Khi \(m=1\), mọi số nguyên đều đồng dư với nhau; những ví dụ có nhiều lớp sử dụng \(m\geq2\).

### 1.1. Ví dụ

\[
17\equiv5\pmod{12},
\]

vì \(17-5=12\) chia hết cho \(12\).

\[
-7\equiv5\pmod{12},
\]

vì \(-7-5=-12\) cũng chia hết cho \(12\). Số nguyên \(k\) trong định nghĩa có thể âm, bằng \(0\) hoặc dương.

Ngược lại:

\[
17\not\equiv6\pmod{12},
\]

vì \(17-6=11\) không chia hết cho \(12\).

### 1.2. Đồng dư khác đẳng thức số nguyên

Ta có \(17\ne5\) trong \(\mathbb Z\), nhưng \(17\equiv5\pmod{12}\).

Đồng dư không nói hai số bằng nhau. Nó nói hiệu của chúng là một bội của mô-đun đang xét. Bỏ mất mô-đun có thể làm phát biểu không rõ nghĩa: \(17\) và \(5\) đồng dư mô-đun \(12\), nhưng không đồng dư mô-đun \(7\).

## 2. Liên hệ với phép chia có dư

Với mỗi số nguyên \(a\) và mỗi \(m>0\), có duy nhất hai số nguyên \(q,r\) sao cho:

\[
a=qm+r,
\qquad0\leq r<m.
\]

Đây là phép chia có dư theo quy ước số dư không âm. Số \(q\) là thương, \(r\) là số dư chuẩn.

Vì \(a-r=qm\), ta có:

\[
a\equiv r\pmod m.
\]

Ví dụ:

\[
17=1\cdot12+5,
\qquad
-7=(-1)\cdot12+5.
\]

Cả hai có số dư chuẩn bằng \(5\) khi chia cho \(12\).

### 2.1. Tiêu chuẩn cùng số dư

Hai số đồng dư mô-đun \(m\) khi và chỉ khi chúng có cùng số dư chuẩn khi chia cho \(m\).

Để chứng minh, viết:

\[
a=qm+r,\qquad b=q'm+s,
\qquad0\leq r,s<m.
\]

Nếu \(r=s\), hiệu \(a-b=(q-q')m\), nên hai số đồng dư.

Nếu hai số đồng dư, từ:

\[
a-b=(q-q')m+(r-s)
\]

suy ra \(m\mid(r-s)\). Nhưng \(|r-s|<m\), và bội duy nhất của \(m\) có giá trị tuyệt đối nhỏ hơn \(m\) là \(0\). Vì vậy \(r=s\).

Tiêu chuẩn này giải thích vì sao có thể thay một số rất lớn bằng một số đại diện trong đoạn \(0,\ldots,m-1\) khi chỉ quan tâm đến đồng dư.

## 3. Đồng dư là quan hệ tương đương

Để gom các số nguyên thành những lớp nhất quán, quan hệ đồng dư phải có ba tính chất.

### 3.1. Phản xạ

Với mọi \(a\):

\[
a-a=0=m\cdot0,
\]

nên \(a\equiv a\pmod m\).

### 3.2. Đối xứng

Nếu \(a\equiv b\pmod m\), thì \(m\mid(a-b)\). Do \(b-a=-(a-b)\), ta cũng có \(m\mid(b-a)\), suy ra:

\[
b\equiv a\pmod m.
\]

### 3.3. Bắc cầu

Nếu \(a\equiv b\pmod m\) và \(b\equiv c\pmod m\), thì \(m\) là ước của cả \(a-b\) lẫn \(b-c\). Nó cũng là ước của tổng:

\[
(a-b)+(b-c)=a-c.
\]

Vì vậy \(a\equiv c\pmod m\).

Ba tính chất trên chứng minh đồng dư mô-đun \(m\) là một **quan hệ tương đương** trên \(\mathbb Z\). Quan hệ này tạo ra một phép phân hoạch: mỗi số thuộc đúng một lớp và hai lớp khác nhau không có phần tử chung.

## 4. Lớp số dư là gì?

Lớp tương đương của \(a\) theo đồng dư mô-đun \(m\), ký hiệu \([a]_m\), là:

\[
[a]_m=\{x\in\mathbb Z\mid x\equiv a\pmod m\}.
\]

Dùng định nghĩa chia hết:

\[
[a]_m=\{a+km\mid k\in\mathbb Z\}.
\]

Đây là một tập vô hạn các số nguyên. Chỉ số \(m\) cho biết mô-đun; khi mô-đun đã rõ, đôi khi viết ngắn \([a]\).

### 4.1. Các lớp mô-đun \(4\)

| Lớp | Một số phần tử |
|---|---|
| \([0]_4\) | \(\ldots,-8,-4,0,4,8,\ldots\) |
| \([1]_4\) | \(\ldots,-7,-3,1,5,9,\ldots\) |
| \([2]_4\) | \(\ldots,-6,-2,2,6,10,\ldots\) |
| \([3]_4\) | \(\ldots,-5,-1,3,7,11,\ldots\) |

Chẳng hạn:

\[
[1]_4=[5]_4=[-3]_4.
\]

Ba ký hiệu dùng ba phần tử đại diện khác nhau nhưng chỉ cùng một tập số nguyên.

### 4.2. Khi nào hai lớp bằng nhau?

Ta có:

\[
[a]_m=[b]_m
\iff a\equiv b\pmod m.
\]

Nếu hai lớp có chung một phần tử \(x\), thì \(a\equiv x\equiv b\pmod m\), nên \(a\equiv b\pmod m\) và hai lớp bằng nhau.

Ngược lại, nếu \(a\equiv b\pmod m\), bất kỳ số nào đồng dư với \(a\) cũng đồng dư với \(b\) theo bắc cầu. Vì vậy hai lớp chứa đúng cùng các phần tử.

Đặc biệt, hai lớp hoặc bằng nhau hoàn toàn, hoặc rời nhau; không có trường hợp chỉ giao nhau một phần.

### 4.3. Lớp không phải là phần tử đại diện

Cần phân biệt ba đối tượng:

| Đối tượng | Ví dụ mô-đun \(5\) |
|---|---|
| Số nguyên ban đầu | \(13\) |
| Số dư chuẩn | \(3\) |
| Lớp số dư | \([13]_5=[3]_5=\{3+5k\mid k\in\mathbb Z\}\) |

Số \(3\) là một đại diện tiện lợi của lớp, còn lớp gồm vô hạn phần tử. Khi chương trình lưu `3`, nó thường dùng số đó để **biểu diễn** cả lớp, chứ không lưu trực tiếp tập vô hạn.

## 5. Có đúng \(m\) lớp số dư

Mọi số nguyên có một số dư chuẩn trong:

\[
0,1,\ldots,m-1.
\]

Vì vậy mọi lớp đều trùng với một lớp trong danh sách:

\[
[0]_m,[1]_m,\ldots,[m-1]_m.
\]

Các lớp này đôi một khác nhau: nếu \(0\leq r,s<m\) và \([r]_m=[s]_m\), thì \(m\mid(r-s)\); do \(|r-s|<m\), phải có \(r=s\).

Do đó, có đúng \(m\) lớp. Tập các lớp được ký hiệu:

\[
\mathbb Z/m\mathbb Z
=\{[0]_m,[1]_m,\ldots,[m-1]_m\}.
\]

Với \(m=1\), tập này chỉ có một lớp \([0]_1=\mathbb Z\).

### 5.1. Hệ đại diện không bắt buộc bắt đầu từ \(0\)

Bộ \(0,1,\ldots,m-1\) là hệ đại diện chuẩn, nhưng không phải cách chọn duy nhất. Bất kỳ bộ \(m\) số chứa đúng một phần tử từ mỗi lớp đều là một **hệ đại diện đầy đủ**.

Chẳng hạn với mô-đun \(5\), cả hai bộ:

\[
\{0,1,2,3,4\},
\qquad
\{-2,-1,0,1,2\}
\]

đều đại diện đủ năm lớp. Trong khi đó, \(\{0,1,2,3,5\}\) không phải hệ đại diện đầy đủ: \(0,5\) cùng lớp và thiếu lớp của \(4\).

## 6. Phép cộng, trừ và nhân trên các lớp

Ta muốn định nghĩa:

\[
[a]_m+[b]_m=[a+b]_m,
\]

\[
[a]_m-[b]_m=[a-b]_m,
\]

\[
[a]_m\cdot[b]_m=[ab]_m.
\]

Nhưng mỗi lớp có nhiều đại diện. Để đây là các phép toán thật sự trên lớp, kết quả phải không phụ thuộc đại diện được chọn.

### 6.1. Chứng minh phép cộng được xác định tốt

Giả sử:

\[
a\equiv a'\pmod m,
\qquad b\equiv b'\pmod m.
\]

Khi đó \(m\) là ước của \(a-a'\) và \(b-b'\), nên cũng là ước của:

\[
(a+b)-(a'+b')=(a-a')+(b-b').
\]

Vì vậy:

\[
a+b\equiv a'+b'\pmod m.
\]

Hai cách chọn đại diện cho cùng lớp đầu vào tạo ra cùng lớp kết quả. Phép trừ được chứng minh bằng hiệu của hai biểu thức tương tự.

### 6.2. Chứng minh phép nhân được xác định tốt

Ta có:

\[
ab-a'b'=a(b-b')+b'(a-a').
\]

Mỗi hạng ở vế phải đều chia hết cho \(m\), nên:

\[
ab\equiv a'b'\pmod m.
\]

Đây là lý do được phép rút gọn số dư của từng thừa số trước khi nhân, miễn là các phép tính trong chương trình vẫn được thực hiện đúng và không tràn.

### 6.3. Ví dụ tính mô-đun \(5\)

\[
[4]_5+[3]_5=[7]_5=[2]_5,
\]

\[
[4]_5\cdot[4]_5=[16]_5=[1]_5.
\]

Nếu dùng \(9\) thay cho \(4\) trong phép nhân thứ hai:

\[
[9]_5\cdot[9]_5=[81]_5=[1]_5,
\]

kết quả không đổi vì \([9]_5=[4]_5\).

Phép cộng và phép nhân trên các lớp kế thừa tính kết hợp, giao hoán và phân phối từ số nguyên. Lớp \([0]_m\) là phần tử trung hòa của phép cộng, còn \([1]_m\) là phần tử trung hòa của phép nhân. Lớp đối của \([a]_m\) theo phép cộng là \([-a]_m\).

## 7. Các quy tắc biến đổi đồng dư

Với cùng mô-đun \(m\), nếu:

\[
a\equiv b\pmod m,
\qquad c\equiv d\pmod m,
\]

thì:

\[
a+c\equiv b+d\pmod m,
\]

\[
a-c\equiv b-d\pmod m,
\]

\[
ac\equiv bd\pmod m.
\]

Với số nguyên \(k\geq1\), từ \(a\equiv b\pmod m\) cũng suy ra:

\[
a^k\equiv b^k\pmod m.
\]

Quy tắc lũy thừa có thể chứng minh bằng quy nạp và quy tắc nhân.

Ví dụ:

\[
38\equiv3\pmod7,
\qquad25\equiv4\pmod7,
\]

nên:

\[
38\cdot25\equiv3\cdot4=12\equiv5\pmod7.
\]

Không cần nhân hai số ban đầu để tìm lớp của tích.

### 7.1. Giảm mô-đun khi có quan hệ chia hết

Nếu \(d>0\), \(d\mid m\) và \(a\equiv b\pmod m\), thì:

\[
a\equiv b\pmod d.
\]

Vì \(m\mid(a-b)\) và \(d\mid m\), tính bắc cầu của chia hết cho \(d\mid(a-b)\).

Chiều ngược lại không đúng nói chung. Chẳng hạn \(1\equiv3\pmod2\), nhưng \(1\not\equiv3\pmod4\).

Các quy tắc cộng và nhân ở trên giả sử cùng mô-đun. Nếu các giả thiết có mô-đun khác nhau, phải xác định mô-đun kết luận và chứng minh nó phù hợp trước khi ghép chúng.

## 8. Phép chia và khử cần điều kiện bổ sung

Từ:

\[
ca\equiv cb\pmod m,
\]

không phải lúc nào cũng khử được \(c\) để kết luận \(a\equiv b\pmod m\).

Ví dụ:

\[
2\cdot1\equiv2\cdot4\pmod6,
\]

vì \(2-8=-6\). Nhưng \(1\not\equiv4\pmod6\).

Với \(m\geq2\), điều kiện cho phép khử \(c\) mà giữ nguyên mô-đun là:

\[
\gcd(c,m)=1.
\]

Khi đó \(m\mid c(a-b)\) và nguyên tố cùng nhau cho \(m\mid(a-b)\).

Tương ứng, lớp \([c]_m\) có nghịch đảo nhân khi và chỉ khi \(\gcd(c,m)=1\). Không thể mặc định chia cho mọi lớp khác \([0]_m\).

Trong mô-đun \(6\):

\[
[2]_6\cdot[3]_6=[0]_6,
\]

dù cả \([2]_6\) và \([3]_6\) khác lớp \([0]_6\). Đây là một khác biệt rõ với phép nhân trên số nguyên.

Nếu mô-đun là số nguyên tố \(p\), mọi lớp khác \([0]_p\) đều có nghịch đảo vì đại diện từ \(1\) đến \(p-1\) nguyên tố cùng nhau với \(p\). Việc giải chi tiết các phương trình đồng dư dựa trên những điều kiện này.

## 9. Số âm và toán tử `%` trong Java

Quan hệ đồng dư là một khái niệm toán học. Toán tử `%` của một ngôn ngữ có quy tắc cụ thể và không nhất thiết trả số dư chuẩn không âm.

Trong Java:

```java
System.out.println(-7 % 5);             // -2
System.out.println(Math.floorMod(-7, 5)); // 3
```

Phép `%` gắn với phép chia nguyên làm tròn thương về \(0\):

\[
-7=(-1)\cdot5+(-2).
\]

Số \(-2\) vẫn đồng dư với \(-7\) mô-đun \(5\), nhưng không nằm trong đoạn chuẩn \([0,5)\).

Với mô-đun dương, `Math.floorMod` cho đại diện chuẩn:

\[
-7=(-2)\cdot5+3.
\]

Vì vậy, nếu có số âm, không nên kiểm tra đồng dư bằng cách so trực tiếp hai kết quả `%` mà chưa chuẩn hóa. Chẳng hạn \(-1\equiv4\pmod5\), nhưng Java cho `-1 % 5 == -1` và `4 % 5 == 4`.

### 9.1. Cài đặt nhất quán bằng đại diện chuẩn

Đoạn mã sau nhận giá trị dạng `long` và mô-đun là một `int` dương:

```java
public class ResidueClasses {
    static int residue(long value, int modulus) {
        if (modulus <= 0) {
            throw new IllegalArgumentException("modulus must be positive");
        }
        return (int) Math.floorMod(value, (long) modulus);
    }

    static boolean sameClass(long a, long b, int modulus) {
        return residue(a, modulus) == residue(b, modulus);
    }

    static int addMod(long a, long b, int modulus) {
        long ra = residue(a, modulus);
        long rb = residue(b, modulus);
        return (int) ((ra + rb) % modulus);
    }

    static int multiplyMod(long a, long b, int modulus) {
        long ra = residue(a, modulus);
        long rb = residue(b, modulus);
        return (int) ((ra * rb) % modulus);
    }

    public static void main(String[] args) {
        System.out.println(residue(-7, 5));       // 3
        System.out.println(sameClass(-7, 8, 5));  // true
        System.out.println(addMod(4, 4, 5));      // 3
        System.out.println(multiplyMod(4, 4, 5)); // 1
    }
}
```

Hàm `sameClass` so sánh các đại diện đã chuẩn hóa thay vì tính `a - b`, vì hiệu của hai giá trị `long` có thể tràn.

Trong `multiplyMod`, mỗi đại diện nhỏ hơn một mô-đun `int` dương. Vì vậy tích của hai đại diện nhỏ hơn \(2^{62}\) và nằm trong miền `long`. Bảo đảm này phụ thuộc vào giới hạn mô-đun của giao diện hàm. Nếu mở rộng mô-đun sang toàn bộ miền `long` dương, không thể giữ nguyên lập luận tránh tràn cho phép nhân.

### 9.2. Chia lấy dư sau khi tràn không khôi phục kết quả đúng

Công thức toán học cho phép tính tích rồi lấy số dư. Nhưng trong kiểu số nguyên cố định, nếu phép nhân đã tràn, `%` chỉ xử lý giá trị sau khi tràn.

Vì vậy, việc thiết kế biểu diễn phải đi cùng chứng minh giới hạn trung gian, như đoạn mã trên, hoặc dùng phương pháp nhân mô-đun phù hợp hay số nguyên độ dài tùy ý khi phạm vi lớn hơn.

## 10. Ứng dụng: vị trí vòng và chu kỳ

### 10.1. Đồng hồ 24 giờ

Sau \(5\) giờ kể từ \(22\) giờ, giá trị số học là \(27\), nhưng trên chu kỳ ngày:

\[
27\equiv3\pmod{24}.
\]

Lớp số dư biểu diễn giờ trong ngày; thương trong phép chia còn chứa thông tin về số ngày. Nếu chỉ lưu lớp, ta chủ động bỏ thông tin về số chu kỳ đã qua.

### 10.2. Mảng vòng

Với mảng có \(n>0\) phần tử, vị trí sau khi dịch \(k\) bước từ chỉ số \(i\) được xác định bởi:

\[
[i+k]_n.
\]

Đại diện chuẩn cho chỉ số nằm trong \(0,\ldots,n-1\). Số bước có thể âm để biểu diễn dịch lùi.

Ví dụ với \(n=5\), bắt đầu từ \(i=1\), dịch \(k=-3\) bước:

\[
i+k=-2\equiv3\pmod5.
\]

Khi `i` và `k` là `int`, có thể chuyển sang `long` trước khi cộng rồi dùng `Math.floorMod` với mô-đun dương. Chuyển kiểu sau phép cộng sẽ không sửa được trường hợp phép cộng `int` đã tràn.

### 10.3. Phân nhóm theo số dư

Nếu chia các bản ghi vào \(m\) nhóm theo số dư của một mã nguyên, hai mã đồng dư được đưa vào cùng nhóm. Vì mỗi lớp chứa vô hạn số nguyên, việc cùng nhóm không chứng minh hai mã bằng nhau.

Chẳng hạn \(12\) và \(22\) cùng thuộc lớp \([2]_{10}\). Một cấu trúc tra cứu dùng nhóm như vậy vẫn phải so sánh khóa thực khi cần xác định hai bản ghi có cùng khóa hay không.

## 11. Ứng dụng: kiểm tra chia hết bằng chữ số

Một số nguyên không âm có biểu diễn thập phân:

\[
N=d_0+10d_1+10^2d_2+\cdots+10^kd_k.
\]

Vì \(10\equiv1\pmod9\), ta có \(10^i\equiv1\pmod9\), nên:

\[
N\equiv d_0+d_1+\cdots+d_k\pmod9.
\]

Do đó một số chia hết cho \(9\) khi và chỉ khi tổng chữ số của nó chia hết cho \(9\).

Ví dụ \(7524\) có tổng chữ số \(7+5+2+4=18\), nên \(7524\equiv0\pmod9\).

Lập luận tương tự đúng với mô-đun \(3\), vì \(10\equiv1\pmod3\). Đây là ví dụ việc thay từng thừa số bằng đại diện đồng dư giúp đơn giản hóa một biểu thức mà vẫn giữ thông tin cần thiết.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| \(a\equiv b\pmod m\) nghĩa là \(a=b\) | Hai số có thể khác nhau một bội khác \(0\) của \(m\) |
| Mỗi số nguyên tạo một lớp khác nhau | Các số đồng dư tạo cùng một lớp |
| \([a]_m\) chỉ là một số dư | Nó là tập vô hạn; số dư chuẩn là một đại diện |
| Mô-đun \(m\) có \(m+1\) lớp, từ \(0\) đến \(m\) | \([m]_m=[0]_m\), nên chỉ có \(m\) lớp |
| Tập gồm \(m\) số bất kỳ là hệ đại diện đầy đủ | Phải có đúng một số trong mỗi lớp |
| Có thể khử mọi thừa số khác \(0\) trong đồng dư | Muốn giữ mô-đun cần thừa số nguyên tố cùng nhau với mô-đun |
| `%` luôn cho số dư không âm | Với số âm, Java có thể cho kết quả âm; dùng đại diện chuẩn phù hợp |
| Lấy `%` sau cùng loại được mọi tràn số | Giá trị trung gian có thể đã sai trước khi lấy số dư |
| Cùng số dư chứng minh hai khóa bằng nhau | Chỉ chứng minh chúng thuộc cùng lớp theo mô-đun đang xét |

## 13. Bài tập tự kiểm tra

### Bài 1. Kiểm tra đồng dư

Những phát biểu nào đúng?

\[
31\equiv7\pmod8,
\qquad
-10\equiv4\pmod7,
\qquad
20\equiv5\pmod6.
\]

**Đáp án:** Hai phát biểu đầu đúng vì các hiệu lần lượt là \(24\), \(-14\), đều chia hết cho mô-đun tương ứng. Phát biểu cuối sai vì \(20-5=15\) không chia hết cho \(6\).

### Bài 2. Đại diện chuẩn

Tìm đại diện chuẩn của \(-17\) và \(29\) mô-đun \(6\).

**Đáp án:**

\[
-17=(-3)\cdot6+1\Rightarrow[-17]_6=[1]_6,
\]

\[
29=4\cdot6+5\Rightarrow[29]_6=[5]_6.
\]

### Bài 3. Đếm và nhận diện lớp

Trong mô-đun \(7\), các ký hiệu \([2]_7,[9]_7,[-5]_7,[3]_7\) biểu diễn bao nhiêu lớp khác nhau?

**Đáp án:** Hai lớp. Ba ký hiệu đầu cùng biểu diễn lớp của \(2\), còn lớp của \(3\) khác lớp đó.

### Bài 4. Hệ đại diện

Bộ \(\{-1,0,1,2,3\}\) có là hệ đại diện đầy đủ mô-đun \(5\) không?

**Đáp án:** Có. Các đại diện chuẩn tương ứng là \(4,0,1,2,3\), bao phủ đủ năm lớp không trùng lặp.

### Bài 5. Tính trên lớp

Tính \([8]_{11}+[9]_{11}\) và \([8]_{11}\cdot[9]_{11}\).

**Đáp án:**

\[
[17]_{11}=[6]_{11},
\qquad
[72]_{11}=[6]_{11}.
\]

### Bài 6. Phép khử sai

Từ \(3x\equiv3y\pmod9\), một người suy ra \(x\equiv y\pmod9\). Tìm phản ví dụ.

**Đáp án:** Chọn \(x=0,y=3\). Ta có \(0\equiv9\pmod9\), nhưng \(0\not\equiv3\pmod9\). Thừa số \(3\) không nguyên tố cùng nhau với mô-đun \(9\).

### Bài 7. Số dư của lũy thừa

Tìm số dư chuẩn của \(12^3\) khi chia cho \(5\) mà không tính trực tiếp \(12^3\).

**Lời giải:** \(12\equiv2\pmod5\), nên \(12^3\equiv2^3=8\equiv3\pmod5\). Số dư chuẩn là \(3\).

## 14. Các mốc cần nắm

Đồng dư mô-đun \(m>0\) có nghĩa hiệu hai số chia hết cho \(m\), tương đương với việc chúng có cùng số dư chuẩn. Đây là quan hệ tương đương chia \(\mathbb Z\) thành đúng \(m\) lớp; mỗi lớp vô hạn và có đúng một đại diện trong đoạn \(0,\ldots,m-1\).

Cộng, trừ và nhân các đại diện cho kết quả lớp không phụ thuộc cách chọn đại diện. Khi đưa mô hình này vào chương trình, cần phân biệt số nguyên, lớp số dư và số đại diện đang lưu; đồng thời xử lý đúng số âm, điều kiện khử và giới hạn của các phép tính trung gian.