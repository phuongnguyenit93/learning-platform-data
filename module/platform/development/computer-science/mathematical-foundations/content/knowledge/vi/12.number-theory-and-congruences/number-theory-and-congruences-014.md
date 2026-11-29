# Ứng dụng đồng dư vào chu kỳ, kiểm tra và phân bố giá trị

Số học mô-đun xuất hiện khi một hệ thống chỉ giữ phần thông tin nằm trong một chu kỳ: giờ trong ngày, chỉ số mảng vòng, nhóm chứa một khóa hoặc phần kiểm tra của một dãy chữ số. Điểm chung là các giá trị khác nhau một bội của mô-đun được xem như cùng trạng thái.

Tuy vậy, ba câu hỏi ứng dụng cần được phân biệt. Một phép cập nhật có đi qua đủ các vị trí không? Một phần dư kiểm tra phát hiện được những thay đổi nào? Một phép chia nhóm có phân bố đều hay không? Quan hệ đồng dư giúp trả lời từng câu hỏi, nhưng không tự bảo đảm cả ba cùng lúc.

Bài học sử dụng định nghĩa và các tính chất chia hết để xây mô hình, chứng minh chu kỳ, phân tích khả năng phát hiện sai khác và chỉ ra khi nào việc lấy số dư tạo phân bố cân bằng.

## 1. Mô hình chung: chỉ giữ lớp số dư

Với mô-đun \(m>0\):

\[
a\equiv b\pmod m
\iff m\mid(a-b).
\]

Mỗi số nguyên có đúng một đại diện chuẩn trong:

\[
0,1,\ldots,m-1.
\]

Ký hiệu:

\[
\operatorname{mod}(a,m)=r
\quad\text{khi }a=qm+r,\ 0\leq r<m.
\]

Ví dụ:

\[
\operatorname{mod}(17,5)=2,
\qquad
\operatorname{mod}(-3,5)=2.
\]

Khi thay một số bằng số dư, ta chủ động bỏ đi thương \(q\), tức thông tin về số lần đã đi qua một chu kỳ. Điều này phù hợp với một số câu hỏi, nhưng không đủ nếu cần khôi phục toàn bộ giá trị ban đầu.

### 1.1. Vì sao có thể tính từng bước?

Phép cộng và nhân tương thích với đồng dư. Chẳng hạn:

\[
\operatorname{mod}(a+b,m)
=\operatorname{mod}\bigl(\operatorname{mod}(a,m)
+\operatorname{mod}(b,m),m\bigr).
\]

Công thức tương tự đúng cho phép nhân. Nhờ vậy, có thể giảm số dư sau mỗi bước thay vì giữ một biểu thức số nguyên ngày càng lớn. Trong chương trình vẫn cần bảo đảm phép tính trung gian chưa tràn trước khi lấy số dư.

## 2. Chu kỳ trên đồng hồ và mảng vòng

### 2.1. Đồng hồ

Trên đồng hồ 24 giờ, sau \(7\) giờ kể từ \(21\) giờ:

\[
21+7=28\equiv4\pmod{24}.
\]

Số dư \(4\) trả lời “mấy giờ trong ngày”, nhưng không cho biết ngày nào. Nếu câu hỏi còn yêu cầu ngày, phải giữ thêm thương hoặc một mốc thời gian đầy đủ.

### 2.2. Chỉ số mảng vòng

Với mảng có \(m>0\) phần tử, từ chỉ số \(i\) dịch \(s\) bước, vị trí mới là:

\[
i'=\operatorname{mod}(i+s,m).
\]

Ví dụ mảng dài \(5\), từ vị trí \(1\) dịch lùi \(3\) bước:

\[
1-3=-2\equiv3\pmod5.
\]

Kết quả phải là chỉ số \(3\), không phải \(-2\). Vì thế cách xử lý số âm của phép lấy dư có ý nghĩa trực tiếp đối với tính đúng của truy cập mảng.

### 2.3. Nhiều chu kỳ và các độ lệch

Nếu hai sự kiện cùng bắt đầu tại thời điểm \(0\), lặp sau \(m\) và \(n\) đơn vị, các lần cùng xảy ra là các bội của \(\operatorname{lcm}(m,n)\).

Nếu chúng có độ lệch khác nhau, phải giải:

\[
t\equiv a\pmod m,
\qquad t\equiv b\pmod n.
\]

Không thể chỉ lấy lcm rồi cho rằng luôn có lần gặp nhau. Điều kiện có nghiệm là:

\[
\gcd(m,n)\mid(b-a).
\]

Ví dụ một sự kiện chỉ ở các thời điểm chẵn, sự kiện khác ở các thời điểm đồng dư \(1\) mô-đun \(4\), thì chúng không bao giờ trùng nhau trong mô hình thời gian nguyên này.

## 3. Bước nhảy cố định có đi qua đủ mọi vị trí?

Xét dãy trạng thái:

\[
x_t\equiv x_0+ts\pmod m,
\qquad t=0,1,2,\ldots.
\]

Mỗi bước cộng cùng một độ dịch \(s\). Ta muốn tìm số bước dương nhỏ nhất để trở về \(x_0\).

Điều kiện trở về là:

\[
x_0+Ts\equiv x_0\pmod m
\iff m\mid Ts.
\]

Đặt:

\[
g=\gcd(|s|,m),
\qquad m=gm',\quad s=gs'.
\]

Khi đó \(\gcd(|s'|,m')=1\), nên:

\[
m\mid Ts
\iff m'\mid Ts'
\iff m'\mid T.
\]

Vậy chu kỳ nhỏ nhất là:

\[
\boxed{T=\frac{m}{\gcd(|s|,m)}.}
\]

Công thức bao gồm \(s=0\): khi đó gcd bằng \(m\), chu kỳ bằng \(1\) và trạng thái không đổi.

### 3.1. Ví dụ không đi hết vòng

Cho \(m=12\), \(s=8\), \(x_0=1\):

\[
1,9,5,1,9,5,\ldots.
\]

Ta có \(\gcd(8,12)=4\), nên chu kỳ là \(12/4=3\). Dãy chỉ thăm ba vị trí, không phải mười hai.

Mọi vị trí được thăm đều đồng dư \(1\) mô-đun \(4\). Bước nhảy không thay đổi lớp theo gcd, nên những lớp khác không thể được tiếp cận.

### 3.2. Điều kiện đi qua mọi vị trí

Dãy đi qua đủ \(m\) lớp trước khi lặp lại khi và chỉ khi:

\[
\gcd(|s|,m)=1.
\]

Ví dụ với \(m=12,s=5,x_0=1\):

\[
1,6,11,4,9,2,7,0,5,10,3,8,1,\ldots.
\]

Mỗi vị trí xuất hiện đúng một lần trước khi trở về \(1\).

### 3.3. Liên hệ với việc dò vị trí

Một cách dò các ô trong bảng có thể dùng:

\[
h_t=\operatorname{mod}(h_0+ts,m).
\]

Nếu bước nhảy không nguyên tố cùng nhau với kích thước bảng, việc dò có thể lặp lại dù vẫn còn ô chưa được thăm. Chứng minh chu kỳ chỉ ra chính xác điều kiện để tránh việc bỏ sót đó.

Đi qua mọi ô không tự quyết định chi phí tìm kiếm hay chất lượng phân bố khóa. Nó chỉ bảo đảm đường dò có khả năng tiếp cận mọi vị trí.

## 4. Kiểm tra chia hết bằng chữ số

Một số nguyên không âm có dạng thập phân:

\[
N=d_0+10d_1+10^2d_2+\cdots+10^kd_k,
\]

trong đó \(d_0\) là chữ số hàng đơn vị.

Các tiêu chuẩn chia hết có thể được suy ra bằng cách thay \(10\) bởi một đại diện đơn giản theo mô-đun cần kiểm tra.

### 4.1. Mô-đun \(9\) và \(3\)

Vì \(10\equiv1\pmod9\):

\[
N\equiv d_0+d_1+\cdots+d_k\pmod9.
\]

Do đó \(N\) chia hết cho \(9\) khi và chỉ khi tổng chữ số chia hết cho \(9\). Lập luận tương tự đúng với \(3\).

Ví dụ \(7524\) có tổng chữ số \(18\), nên chia hết cho \(9\).

Tuy nhiên, cùng tổng chữ số mô-đun \(9\) không chứng minh hai số bằng nhau. Chẳng hạn \(123\) và \(132\) có cùng tổng chữ số nhưng là hai số khác nhau.

### 4.2. Mô-đun \(11\)

Vì \(10\equiv-1\pmod{11}\), ta có:

\[
N\equiv d_0-d_1+d_2-d_3+\cdots\pmod{11}.
\]

Số \(N\) chia hết cho \(11\) khi và chỉ khi tổng xen kẽ dấu này chia hết cho \(11\).

Ví dụ:

\[
583\equiv3-8+5=0\pmod{11},
\]

nên \(583\) chia hết cho \(11\).

Các quy tắc này không phải mẹo rời rạc: chúng là kết quả của việc tính đa thức biểu diễn chữ số trong các lớp số dư.

## 5. Phần dư kiểm tra và những sai khác có thể phát hiện

Giả sử dữ liệu là dãy chữ số \(d_1,\ldots,d_n\), và ta lưu thêm giá trị kiểm tra:

\[
C\equiv\sum_{i=1}^n w_i d_i\pmod q,
\]

trong đó \(q>1\) và các trọng số \(w_i\) được xác định trước.

Khi đọc lại dữ liệu, tính lại \(C\). Nếu hai giá trị khác nhau, dữ liệu hoặc phần kiểm tra đã thay đổi. Nếu chúng bằng nhau, chỉ có thể kết luận phép kiểm tra **chưa phát hiện sai khác**.

Do có hữu hạn lớp kiểm tra nhưng rất nhiều dãy dữ liệu, các dãy khác nhau có thể cho cùng giá trị. Cần phân tích loại thay đổi nào chắc chắn bị phát hiện.

### 5.1. Một chữ số thay đổi

Nếu chỉ chữ số ở vị trí \(j\) đổi một lượng \(\Delta\ne0\), thay đổi của giá trị kiểm tra là:

\[
\Delta C\equiv w_j\Delta\pmod q.
\]

Sai khác bị phát hiện khi và chỉ khi:

\[
q\nmid w_j\Delta.
\]

Nếu \(q=11\), \(w_j\not\equiv0\pmod{11}\), và dữ liệu là chữ số thập phân, thì một thay thế chữ số có:

\[
1\leq|\Delta|\leq9.
\]

Do \(11\) nguyên tố, không chia hết \(w_j\) hay \(\Delta\), nên không chia hết tích. Vì vậy phép kiểm tra phát hiện mọi thay thế một chữ số ở những vị trí có trọng số khác \(0\) theo mô-đun \(11\).

Giá trị kiểm tra lúc này nằm trong \(0,\ldots,10\); không phải mọi giá trị đều biểu diễn được bằng đúng một chữ số thập phân.

### 5.2. Đổi chỗ hai chữ số

Nếu hai chữ số \(d_i,d_j\) đổi chỗ, phần chênh lệch là:

\[
\Delta C\equiv(w_i-w_j)(d_j-d_i)\pmod q.
\]

Nếu mọi trọng số bằng nhau, biểu thức luôn bằng \(0\). Vì thế tổng chữ số không phát hiện việc hoán đổi vị trí.

Với mô-đun nguyên tố \(11\), nếu hai trọng số khác nhau theo mô-đun và hai chữ số khác nhau, tích không đồng dư \(0\). Khi đó việc đổi chỗ được phát hiện.

Điều kiện “khác nhau theo mô-đun” cần được kiểm tra. Nếu có nhiều vị trí và các trọng số bắt đầu lặp lại mô-đun \(11\), kết luận trên không còn áp dụng cho mọi cặp.

### 5.3. Ví dụ và giới hạn

Chọn \(q=11\), trọng số \((1,2,3)\). Với dữ liệu \((2,7,4)\):

\[
C\equiv1\cdot2+2\cdot7+3\cdot4
=28\equiv6\pmod{11}.
\]

Đổi chữ số giữa từ \(7\) thành \(8\), tổng mới là \(30\), số dư bằng \(8\); sai khác bị phát hiện.

Đổi chỗ chữ số đầu và cuối cho \((4,7,2)\), tổng mới là \(24\), số dư bằng \(2\); sai khác cũng bị phát hiện.

Nhưng dữ liệu \((4,6,4)\) có tổng:

\[
4+2\cdot6+3\cdot4=28,
\]

nên vẫn có giá trị kiểm tra bằng \(6\). Hai thay đổi đã bù nhau. Phép kiểm tra tuyến tính này không xác nhận dữ liệu hoàn toàn đúng và không thay thế cơ chế xác thực nguồn dữ liệu khi cần biết ai đã tạo hoặc sửa nó.

## 6. Phân bố số nguyên vào các nhóm

Một cách chia khóa nguyên vào \(m\) nhóm là:

\[
h(x)=\operatorname{mod}(x,m).
\]

Các nhóm chính là các lớp số dư. Có \(m\) nhóm không có nghĩa mọi tập đầu vào sẽ phân bố đều vào \(m\) nhóm đó.

### 6.1. Các số liên tiếp có phân bố gần đều

Xét \(N\) số liên tiếp bắt đầu từ một số nguyên bất kỳ. Mỗi khối \(m\) số liên tiếp chứa đúng một phần tử của mỗi lớp mô-đun \(m\).

Viết:

\[
N=qm+r,\qquad0\leq r<m.
\]

Sau \(q\) khối đầy đủ, mỗi nhóm có \(q\) phần tử. Phần còn lại thêm một phần tử vào \(r\) nhóm. Vì vậy, số lượng trong mỗi nhóm là \(q\) hoặc \(q+1\), chênh nhau nhiều nhất \(1\).

Nếu dãy bắt đầu từ \(0\), các nhóm \(0,\ldots,r-1\) nhận \(q+1\) phần tử, các nhóm khác nhận \(q\).

### 6.2. Dữ liệu có cấu trúc có thể dồn vào một nhóm

Nếu khóa là:

\[
0,m,2m,3m,\ldots,
\]

thì tất cả cùng vào nhóm \(0\).

Chọn \(m\) là số nguyên tố cũng không loại được mọi trường hợp này: nếu khóa là các bội của chính số nguyên tố đó, chúng vẫn dồn về một nhóm.

Vì vậy, đánh giá phân bố phải xét cả hàm ánh xạ lẫn cấu trúc hoặc giả thiết xác suất của đầu vào. Phép lấy số dư không tự tạo ra tính ngẫu nhiên.

## 7. Ánh xạ tuyến tính và số nhóm thực sự được sử dụng

Xét ánh xạ trên các lớp mô-đun \(m\):

\[
h(x)\equiv ax+b\pmod m.
\]

Hai đầu vào có cùng ảnh khi:

\[
a(x-y)\equiv0\pmod m.
\]

Đặt \(g=\gcd(|a|,m)\). Khử phần chung cho:

\[
h(x)=h(y)
\iff x\equiv y\pmod{m/g},
\]

trong đó \(h(x),h(y)\) được hiểu là các đại diện chuẩn.

Khi \(x\) chạy qua đủ \(m\) lớp đầu vào:

- Có đúng \(m/g\) lớp đầu ra được dùng.
- Mỗi lớp đầu ra đó nhận đúng \(g\) lớp đầu vào.
- Nếu \(g=1\), ánh xạ là một hoán vị của các lớp.

Ví dụ \(m=12,a=8,b=1\) chỉ tạo các giá trị \(1,5,9\). Với \(a=5,b=1\), vì \(\gcd(5,12)=1\), toàn bộ mười hai lớp được sử dụng đúng một lần.

Đây là cùng cấu trúc với bài toán bước nhảy cố định: số \(a\) quyết định mức bao phủ, còn \(b\) dịch vị trí của các lớp được sử dụng.

Một hoán vị trên toàn miền không bảo đảm mọi tập con đầu vào sẽ phân bố đều. Nếu đầu vào đã tập trung vào một vài lớp, một hoán vị chỉ chuyển sự tập trung sang những lớp khác.

## 8. Lấy số dư của giá trị ngẫu nhiên có thể tạo độ lệch

Giả sử nguồn sinh đều một số nguyên trong:

\[
0,1,\ldots,N-1,
\]

và ta lấy số dư theo \(m\), với \(1\leq m\leq N\).

Viết \(N=qm+r\). Khi \(r\ne0\), có \(r\) nhóm nhận \(q+1\) giá trị nguồn, các nhóm còn lại nhận \(q\). Vì mỗi giá trị nguồn có xác suất bằng nhau, các nhóm đầu có xác suất lớn hơn.

### 8.1. Ví dụ một byte ánh xạ vào mười giá trị

Nguồn đều trên \(0,\ldots,255\) có \(256\) giá trị. Ta có:

\[
256=25\cdot10+6.
\]

Sau phép lấy dư mô-đun \(10\):

- Các giá trị \(0,1,2,3,4,5\) có \(26\) tiền ảnh mỗi giá trị.
- Các giá trị \(6,7,8,9\) có \(25\) tiền ảnh mỗi giá trị.

Các xác suất lần lượt là \(26/256\) và \(25/256\), không bằng \(1/10\).

Đây là **độ lệch do lấy dư**. Nguồn ban đầu đều chưa đủ để kết quả sau lấy dư đều; kích thước miền nguồn phải phù hợp.

### 8.2. Loại bỏ phần dư thừa bằng lấy mẫu loại bỏ

Đặt:

\[
L=N-(N\bmod m).
\]

Giá trị \(L\) là một bội của \(m\). Chỉ chấp nhận những mẫu nguồn nhỏ hơn \(L\):

```text
Yêu cầu: 1 <= m <= N
L = N - (N mod m)

lặp:
    x = lấy một số nguyên đều trong [0, N)
    nếu x < L:
        trả về x mod m
```

Trong ví dụ \(N=256,m=10\), ta có \(L=250\). Bỏ các mẫu \(250,\ldots,255\); trong \(0,\ldots,249\), mỗi số dư có đúng \(25\) tiền ảnh. Kết quả chấp nhận phân bố đều trên mười giá trị.

Lập luận giả sử mỗi lần rút là một mẫu đều mới từ miền nguồn. Phương pháp sửa độ lệch do kích thước miền, không sửa một nguồn vốn có phân bố sai hoặc quan hệ phụ thuộc không phù hợp.

Điều kiện \(m\leq N\) cũng quan trọng: nếu \(m>N\), công thức trên cho \(L=0\), không mẫu nào được chấp nhận.

## 9. Minh họa bằng Java

Đoạn mã sau dùng mô-đun `int` dương, chuẩn hóa số âm và tính chu kỳ bằng gcd.

```java
public class ModuloApplications {
    static int mod(long value, int modulus) {
        if (modulus <= 0) {
            throw new IllegalArgumentException("Positive modulus required");
        }
        return (int) Math.floorMod(value, (long) modulus);
    }

    static int advance(int current, int step, int size) {
        // Chuyển kiểu trước phép cộng để tránh tràn int.
        return mod((long) current + step, size);
    }

    static long gcd(long a, long b) {
        while (b != 0) {
            long remainder = a % b;
            a = b;
            b = remainder;
        }
        return a;
    }

    static int cycleLength(int step, int modulus) {
        if (modulus <= 0) {
            throw new IllegalArgumentException("Positive modulus required");
        }
        long magnitude = Math.abs((long) step);
        long common = gcd(magnitude, modulus);
        return (int) (modulus / common);
    }

    static int weightedChecksum(int[] digits, int modulus) {
        if (modulus <= 0) {
            throw new IllegalArgumentException("Positive modulus required");
        }
        long total = 0;
        for (int i = 0; i < digits.length; i++) {
            if (digits[i] < 0 || digits[i] > 9) {
                throw new IllegalArgumentException("Invalid decimal digit");
            }
            long weight = (long) i + 1;
            total = (total + weight * digits[i]) % modulus;
        }
        return (int) total;
    }

    public static void main(String[] args) {
        System.out.println(advance(1, -3, 5)); // 3
        System.out.println(cycleLength(8, 12)); // 3
        System.out.println(cycleLength(5, 12)); // 12

        System.out.println(weightedChecksum(new int[]{2, 7, 4}, 11));
        // 6
        System.out.println(weightedChecksum(new int[]{4, 6, 4}, 11));
        // 6: dữ liệu khác vẫn có thể cùng phần kiểm tra
    }
}
```

Hàm `gcd` ở đây được sử dụng với hai đầu vào không âm. Khi lấy trị tuyệt đối của `step`, việc chuyển từ `int` sang `long` được thực hiện trước, nên cả giá trị `int` âm nhỏ nhất cũng được xử lý đúng.

Hàm kiểm tra giả định mảng khác `null`. Tổng được giảm sau mỗi chữ số; với chỉ số mảng kiểu `int`, trọng số nhân một chữ số và cộng số dư vẫn nằm trong giới hạn `long`.

Trong Java, `%` với số âm có thể trả kết quả âm. `Math.floorMod` với mô-đun dương thích hợp khi cần chỉ số chuẩn từ \(0\) đến \(m-1\). Một công thức toán học đúng chỉ trở thành cài đặt đúng khi các chi tiết biểu diễn này được giữ nhất quán.

## 10. Cách chọn và kiểm chứng mô hình

Với một ứng dụng mới, có thể thực hiện theo trình tự:

1. **Nói rõ thông tin cần giữ.** Chỉ cần vị trí trong chu kỳ, cần phát hiện một loại sai khác, hay cần phân nhóm đều?
2. **Chọn mô-đun và đại diện.** Mô-đun phải dương; chỉ số thường dùng đại diện không âm.
3. **Viết điều kiện bằng chia hết.** Chẳng hạn trở về vị trí đầu tương đương \(m\mid Ts\).
4. **Chứng minh tính chất cần dùng.** Chu kỳ dùng gcd; kiểm tra sai khác dùng độ thay đổi phần dư; phân bố dùng đếm tiền ảnh hoặc giả thiết xác suất.
5. **Đối chiếu với chương trình.** Xem số âm, tràn trung gian, giới hạn dữ liệu và thông tin đã bị bỏ đi.

Không nên chỉ quan sát vài kết quả rồi kết luận “đã đi đủ vòng” hoặc “đã phân bố đều”. Các công thức cho biết điều kiện bao quát toàn bộ đầu vào thuộc mô hình.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Cộng bước \(s\) trên vòng dài \(m\) luôn có chu kỳ \(m\) | Chu kỳ là \(m/\gcd(|s|,m)\) |
| Có chu kỳ dài nghĩa là kết quả ngẫu nhiên | Chu kỳ chỉ mô tả thời điểm lặp, không chứng minh tính ngẫu nhiên |
| Tổng chữ số phát hiện mọi lỗi vị trí | Mọi hoán đổi chữ số giữ nguyên tổng |
| Giá trị kiểm tra trùng nhau chứng minh dữ liệu bằng nhau | Các dữ liệu khác nhau có thể có cùng phần kiểm tra |
| Chọn mô-đun nguyên tố luôn phân bố đều mọi bộ khóa | Các khóa là bội mô-đun vẫn tập trung vào một nhóm |
| Nguồn ngẫu nhiên đều thì lấy dư luôn đều | Cần xét số tiền ảnh của mỗi số dư; có thể cần lấy mẫu loại bỏ |
| `%` luôn cho chỉ số hợp lệ | Với số âm trong Java, cần chuẩn hóa phù hợp |
| Lấy dư sau cùng xử lý được mọi tràn số | Giá trị trung gian phải đúng trước khi giảm mô-đun |

## 12. Bài tập tự kiểm tra

### Bài 1. Vị trí vòng

Một vòng có \(7\) vị trí. Từ vị trí \(2\), dịch lùi \(5\) bước thì đến đâu?

**Đáp án:** \(2-5=-3\equiv4\pmod7\), nên đến vị trí \(4\).

### Bài 2. Độ dài chu kỳ

Với \(m=18,s=12\), chu kỳ của \(x_t\equiv x_0+ts\pmod{18}\) là bao nhiêu? Có đi qua đủ mọi vị trí không?

**Đáp án:** \(\gcd(12,18)=6\), nên chu kỳ bằng \(18/6=3\). Chỉ có ba vị trí được thăm trước khi lặp.

### Bài 3. Bước nhảy đầy đủ

Trên vòng dài \(15\), những bước trong tập \(\{2,3,4,5,6\}\) nào đi qua đủ mọi vị trí?

**Đáp án:** \(2\) và \(4\), vì chỉ hai số này nguyên tố cùng nhau với \(15\).

### Bài 4. Phép kiểm tra không phát hiện hoán đổi

Vì sao phép kiểm tra \(C\equiv\sum_i d_i\pmod9\) không phát hiện việc đổi chỗ hai chữ số?

**Đáp án:** Phép cộng giao hoán, nên tổng không đổi khi đổi vị trí. Trong công thức độ thay đổi, hai trọng số đều bằng \(1\), khiến \((w_i-w_j)(d_j-d_i)=0\).

### Bài 5. Đếm phần tử trong các nhóm

Chia các số \(0,1,\ldots,22\) vào \(5\) nhóm theo số dư. Mỗi nhóm có bao nhiêu phần tử?

**Đáp án:** Có \(23=4\cdot5+3\) số. Các nhóm \(0,1,2\) có \(5\) phần tử mỗi nhóm; nhóm \(3,4\) có \(4\) phần tử mỗi nhóm.

### Bài 6. Độ lệch lấy dư

Nguồn đều trên \(0,\ldots,15\) được lấy dư theo \(6\). Kết quả có đều không? Nếu dùng lấy mẫu loại bỏ, giữ những giá trị nguồn nào?

**Đáp án:** Không đều, vì \(16=2\cdot6+4\). Các số dư \(0,1,2,3\) có ba tiền ảnh, còn \(4,5\) có hai. Giữ các mẫu \(0,\ldots,11\), bỏ \(12,\ldots,15\); mỗi số dư còn đúng hai tiền ảnh.

### Bài 7. Ánh xạ tuyến tính

Hàm \(h(x)\equiv6x+2\pmod{15}\) sử dụng bao nhiêu lớp đầu ra khi \(x\) chạy qua đủ các lớp đầu vào?

**Đáp án:** \(\gcd(6,15)=3\), nên có \(15/3=5\) lớp đầu ra; mỗi lớp được dùng nhận ba lớp đầu vào.

## 13. Các mốc cần nắm

Đồng dư giúp thay một miền số nguyên vô hạn bằng các trạng thái hữu hạn theo chu kỳ. Với bước cộng cố định, gcd quyết định chính xác chu kỳ và mức bao phủ. Với phần kiểm tra, khả năng phát hiện phụ thuộc vào việc thay đổi dữ liệu có tạo phần dư khác \(0\) hay không. Với phân nhóm, độ đều phụ thuộc số lượng tiền ảnh và cấu trúc đầu vào.

Trong cả ba loại ứng dụng, cần xác định điều muốn chứng minh trước khi chọn mô-đun. Khi đó các định nghĩa chia hết, nguyên tố cùng nhau và số dư trở thành công cụ để thiết kế thuật toán, chứng minh hành vi và hiểu rõ phần thông tin mà chương trình đang giữ hoặc bỏ đi.