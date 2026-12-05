# Phép cộng, trừ, nhân và lũy thừa theo modulo

Trong nhiều bài toán, ta không cần biết chính xác một số nguyên lớn mà chỉ cần biết số dư của nó khi chia cho một số m cố định. Đồng hồ quay về giờ đầu sau một chu kỳ; chỉ số trong mảng vòng quay về đầu sau phần tử cuối; và nhiều thuật toán cần tính lũy thừa của số lớn nhưng chỉ giữ phần dư. Những tình huống này được mô tả bằng **số học modulo**.

Số học modulo cho phép thực hiện phép cộng, trừ, nhân và lũy thừa mà kết quả luôn được quy về một lớp số dư. Các phép toán này nhất quán vì quan hệ đồng dư tương thích với phép cộng, phép trừ và phép nhân. Nhờ đó, ta có thể rút gọn số trước hoặc sau khi tính mà vẫn nhận được cùng kết quả modulo m.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, số học modulo giúp mô hình hóa cấu trúc rời rạc và hỗ trợ lập luận về tính đúng đắn của thuật toán. Đây cũng là nền tảng cho băm, số học máy tính, bộ đếm vòng, thuật toán số học và một số thành phần của mật mã học.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa quan hệ đồng dư modulo m và lớp dư của một số nguyên.
- Giải thích vì sao có thể cộng, trừ và nhân các lớp dư một cách nhất quán.
- Thực hiện phép cộng, trừ, nhân và lũy thừa modulo bằng cách rút gọn số dư.
- Áp dụng các quy tắc kết hợp, giao hoán và phân phối trong số học modulo.
- Tính lũy thừa modulo bằng phương pháp bình phương và nhân.
- Phân biệt phép chia thông thường với phép nhân nghịch đảo modulo.
- Xác định khi nào một số có nghịch đảo modulo m bằng điều kiện ước chung lớn nhất.
- Viết thuật toán và kiểm tra kết quả của các phép toán modulo trong khoa học máy tính.

## 1. Đồng dư modulo và lớp dư

Cho số nguyên dương m. Hai số nguyên a và b được gọi là **đồng dư modulo m** nếu hiệu của chúng chia hết cho m:

\[
a\equiv b\pmod m
\quad\Longleftrightarrow\quad
m\mid(a-b)
\]

Điều này tương đương với việc a và b có cùng số dư khi chia cho m.

Ví dụ:

\[
17\equiv5\pmod{12}
\]

vì \(17-5=12\) chia hết cho 12. Tương tự:

\[
-1\equiv6\pmod7
\]

vì \(-1-6=-7\) chia hết cho 7.

### 1.1. Số dư chuẩn

Với m là số nguyên dương, định lý chia Euclid cho biết mỗi số nguyên a có thể viết duy nhất:

\[
a=qm+r,\qquad 0\leq r<m
\]

Trong đó q và r là số nguyên. Giá trị r được gọi là **số dư chuẩn** của a modulo m.

Ví dụ:

- Số dư chuẩn của 17 modulo 12 là 5.
- Số dư chuẩn của 26 modulo 7 là 5.
- Số dư chuẩn của -1 modulo 7 là 6, vì \(-1=(-1)\cdot7+6\).

Trong lập trình, toán tử phần dư ở một số ngôn ngữ có thể trả về số dư âm khi toán hạng âm. Khi cần số dư chuẩn trong khoảng từ 0 đến m−1, phải chuẩn hóa kết quả theo quy ước của ngôn ngữ.

### 1.2. Lớp dư

Lớp dư của a modulo m là tập tất cả số nguyên đồng dư với a:

\[
[a]_m=\{a+km\mid k\in\mathbb Z\}
\]

Ví dụ:

\[
[2]_5=\{\ldots,-8,-3,2,7,12,17,\ldots\}
\]

Hai số có cùng lớp dư khi và chỉ khi chúng đồng dư modulo m:

\[
a\equiv b\pmod m
\quad\Longleftrightarrow\quad
[a]_m=[b]_m
\]

Với modulo m, chỉ có m lớp dư khác nhau, có thể đại diện bằng:

\[
[0]_m,[1]_m,\ldots,[m-1]_m
\]

Tập các lớp dư này được ký hiệu \(\mathbb Z/m\mathbb Z\), thường đọc là “Z modulo m”.

### 1.3. Vì sao có thể thay số bằng số dư?

Nếu \(a\equiv r\pmod m\), thì a và r đại diện cho cùng một lớp dư. Khi chỉ quan tâm kết quả modulo m, ta có thể thay a bằng r trong những phép toán tương thích với đồng dư.

Ví dụ, thay 38 bằng 3 khi tính modulo 5 vì:

\[
38\equiv3\pmod5
\]

Do đó:

\[
38+9\equiv3+4\equiv2\pmod5
\]

Thay số lớn bằng số dư nhỏ giúp tránh tính toán với các giá trị không cần thiết.

## 2. Phép cộng modulo

Với các số nguyên a, b và m dương, phép cộng modulo được định nghĩa bằng:

\[
(a+b)\bmod m
\]

Ta có thể rút gọn từng số trước khi cộng:

\[
a+b\equiv
(a\bmod m)+(b\bmod m)\pmod m
\]

Nói theo lớp dư:

\[
[a]_m+[b]_m=[a+b]_m
\]

### 2.1. Ví dụ

Tính \(38+29\pmod7\). Ta có:

\[
38\equiv3\pmod7,\qquad29\equiv1\pmod7
\]

Do đó:

\[
38+29\equiv3+1=4\pmod7
\]

Số dư chuẩn là 4. Ta cũng có thể cộng trước: \(38+29=67\equiv4\pmod7\).

### 2.2. Các tính chất của phép cộng

Phép cộng modulo có các tính chất:

**Giao hoán:**

\[
a+b\equiv b+a\pmod m
\]

**Kết hợp:**

\[
(a+b)+c\equiv a+(b+c)\pmod m
\]

**Phần tử không:**

\[
a+0\equiv a\pmod m
\]

**Phần tử đối:**

\[
a+(-a)\equiv0\pmod m
\]

Vì vậy, các lớp dư modulo m tạo thành một nhóm giao hoán đối với phép cộng.

### 2.3. Cộng nhiều số

Khi cộng nhiều số, có thể rút gọn sau mỗi bước:

\[
a_1+a_2+\cdots+a_n\pmod m
\]

Ví dụ:

\[
123+456+789\pmod{10}
\]

Chỉ cần xét chữ số hàng đơn vị:

\[
3+6+9=18\equiv8\pmod{10}
\]

Kết quả là 8.

## 3. Phép trừ modulo

Phép trừ modulo được định nghĩa:

\[
(a-b)\bmod m
\]

Ta có:

\[
a-b\equiv
(a\bmod m)-(b\bmod m)\pmod m
\]

Phép trừ tương đương với cộng số đối:

\[
a-b\equiv a+(-b)\pmod m
\]

### 3.1. Ví dụ có kết quả âm trước khi chuẩn hóa

Tính:

\[
3-8\pmod7
\]

Ta có \(3-8=-5\). Vì:

\[
-5\equiv2\pmod7
\]

nên số dư chuẩn là 2.

Một cách khác là rút gọn 8 trước:

\[
8\equiv1\pmod7
\]

suy ra:

\[
3-8\equiv3-1=2\pmod7
\]

### 3.2. Chuẩn hóa số dư âm

Với số nguyên x và m dương, số dư chuẩn là phần tử r trong \(\{0,1,\ldots,m-1\}\) đồng dư với x.

Trong ngôn ngữ lập trình có phép phần dư trả về số dư cùng dấu với toán hạng bên trái, có thể chuẩn hóa bằng:

~~~text
normalize(x, m):
    r = x % m
    if r < 0:
        r = r + m
    return r
~~~

Đoạn mã giả giả định m dương. Sau khi chuẩn hóa, kết quả luôn thuộc khoảng từ 0 đến m−1.

### 3.3. Ví dụ đồng hồ

Giả sử đồng hồ hiển thị giờ từ 0 đến 11. Nếu hiện tại là 3 giờ và lùi 8 giờ, ta tính:

\[
3-8\equiv-5\equiv7\pmod{12}
\]

Kết quả là 7 giờ. Mô hình modulo diễn tả việc quay vòng qua điểm đầu của chu kỳ.

## 4. Phép nhân modulo

Phép nhân modulo được định nghĩa:

\[
(ab)\bmod m
\]

Tính chất tương thích cho phép rút gọn cả hai thừa số trước khi nhân:

\[
ab\equiv
(a\bmod m)(b\bmod m)\pmod m
\]

Theo lớp dư:

\[
[a]_m\cdot[b]_m=[ab]_m
\]

### 4.1. Ví dụ

Tính:

\[
37\cdot24\pmod{11}
\]

Ta có:

\[
37\equiv4\pmod{11},\qquad24\equiv2\pmod{11}
\]

Do đó:

\[
37\cdot24\equiv4\cdot2=8\pmod{11}
\]

Số dư chuẩn là 8.

### 4.2. Các tính chất của phép nhân

Phép nhân modulo có các tính chất:

**Giao hoán:**

\[
ab\equiv ba\pmod m
\]

**Kết hợp:**

\[
(ab)c\equiv a(bc)\pmod m
\]

**Phần tử đơn vị:**

\[
a\cdot1\equiv a\pmod m
\]

**Phân phối đối với phép cộng:**

\[
a(b+c)\equiv ab+ac\pmod m
\]

Phép nhân modulo cùng phép cộng modulo tạo thành một vành giao hoán \(\mathbb Z/m\mathbb Z\). Nếu m là số nguyên tố, cấu trúc này còn là một trường; khi m hợp số, không phải mọi phần tử khác 0 đều có nghịch đảo.

### 4.3. Tích nhiều thừa số

Với tích nhiều số, có thể rút gọn sau mỗi phép nhân:

\[
a_1a_2\cdots a_n\pmod m
\]

Ví dụ:

\[
12\cdot13\cdot14\pmod5
\]

Rút gọn:

\[
12\equiv2,\quad13\equiv3,\quad14\equiv4\pmod5
\]

Nên:

\[
12\cdot13\cdot14
\equiv2\cdot3\cdot4=24
\equiv4\pmod5
\]

Việc rút gọn sau từng bước đặc biệt hữu ích khi tích ban đầu rất lớn.

## 5. Quy tắc chung và tính nhất quán của phép toán

Các phép toán modulo hoạt động tốt vì đồng dư tương thích với phép cộng, trừ và nhân.

Nếu:

\[
a\equiv a'\pmod m,\qquad
b\equiv b'\pmod m
\]

thì:

\[
a+b\equiv a'+b'\pmod m
\]

\[
a-b\equiv a'-b'\pmod m
\]

và:

\[
ab\equiv a'b'\pmod m
\]

### 5.1. Chứng minh tính tương thích

Từ giả thiết đồng dư, tồn tại các số nguyên k và l sao cho:

\[
a-a'=km,\qquad b-b'=lm
\]

Với phép cộng:

\[
(a+b)-(a'+b')=(k+l)m
\]

Vì hiệu chia hết cho m, hai tổng đồng dư modulo m.

Với phép trừ:

\[
(a-b)-(a'-b')=(k-l)m
\]

Hai hiệu cũng đồng dư modulo m.

Với phép nhân, viết:

\[
ab-a'b'=a(b-b')+b'(a-a')
\]

Thay các biểu thức từ giả thiết:

\[
ab-a'b'=a(lm)+b'(km)=m(al+b'k)
\]

Vì \(al+b'k\) là số nguyên, hiệu chia hết cho m. Do đó:

\[
ab\equiv a'b'\pmod m
\]

Các chứng minh này bảo đảm kết quả không phụ thuộc vào việc ta chọn đại diện nào cho một lớp dư.

### 5.2. Vì sao tính nhất quán quan trọng?

Lớp dư [a] có vô hạn đại diện: a, a+m, a−m, a+2m, v.v. Nếu cộng hoặc nhân các lớp dư mà kết quả thay đổi tùy đại diện, phép toán trên lớp dư sẽ không có ý nghĩa xác định.

Tính tương thích chứng minh rằng dù thay mỗi đại diện bằng một số đồng dư với nó, lớp dư của kết quả vẫn không đổi. Vì vậy, phép cộng và phép nhân được định nghĩa tốt trên \(\mathbb Z/m\mathbb Z\).

## 6. Lũy thừa modulo

Với số nguyên a, số nguyên không âm n và m dương, lũy thừa modulo là:

\[
a^n\bmod m
\]

Ta có thể rút gọn cơ số trước khi nâng lũy thừa:

\[
a^n\equiv(a\bmod m)^n\pmod m
\]

### 6.1. Ví dụ cơ bản

Tính:

\[
3^4\pmod7
\]

Ta có:

\[
3^2=9\equiv2\pmod7
\]

Do đó:

\[
3^4=(3^2)^2\equiv2^2=4\pmod7
\]

Vậy số dư là 4.

### 6.2. Quy tắc lũy thừa

Với các số nguyên không âm r, s:

\[
a^{r+s}\equiv a^r a^s\pmod m
\]

Với r, s không âm:

\[
(a^r)^s\equiv a^{rs}\pmod m
\]

Với hai cơ số a, b và số mũ n không âm:

\[
(ab)^n\equiv a^n b^n\pmod m
\]

Các quy tắc này là hệ quả của tính tương thích của phép nhân và định nghĩa lũy thừa bằng phép nhân lặp.

### 6.3. Lũy thừa bằng 0

Theo quy ước:

\[
a^0=1
\]

Vì vậy:

\[
a^0\equiv1\pmod m
\]

với m dương. Khi m = 1, số dư chuẩn của 1 là 0; công thức đồng dư vẫn đúng.

## 7. Tính lũy thừa nhanh bằng bình phương và nhân

Nếu n lớn, nhân a với chính nó n−1 lần có thể rất chậm. Ta có thể sử dụng biểu diễn nhị phân của số mũ và liên tục bình phương để giảm số phép nhân.

Ý tưởng:

- Nếu n chẵn, \(a^n=(a^{n/2})^2\).
- Nếu n lẻ, \(a^n=a\cdot a^{n-1}\).

Trong mỗi bước, rút gọn kết quả modulo m để giữ số trung gian nhỏ.

### 7.1. Thuật toán lũy thừa nhị phân

~~~text
modPow(a, n, m):
    result = 1 mod m
    base = normalize(a, m)

    while n > 0:
        if n is odd:
            result = (result * base) mod m

        base = (base * base) mod m
        n = floor(n / 2)

    return result
~~~

Thuật toán giả định n là số nguyên không âm và m là số nguyên dương. Trong triển khai thực tế, cần dùng kiểu số hoặc phép nhân an toàn để tích trung gian không tràn trước khi lấy modulo.

### 7.2. Ví dụ tính \(3^{13}\bmod7\)

Ta có thể tính lần lượt các bình phương:

\[
3^1\equiv3\pmod7
\]

\[
3^2=9\equiv2\pmod7
\]

\[
3^4\equiv2^2=4\pmod7
\]

\[
3^8\equiv4^2=16\equiv2\pmod7
\]

Vì:

\[
13=8+4+1
\]

nên:

\[
\begin{aligned}
3^{13}
&=3^8\cdot3^4\cdot3\\
&\equiv2\cdot4\cdot3\\
&=24\\
&\equiv3\pmod7
\end{aligned}
\]

Vậy:

\[
3^{13}\bmod7=3
\]

### 7.3. Độ phức tạp

Ở mỗi vòng lặp, số mũ n được chia đôi lấy phần nguyên. Vì vậy số vòng lặp là \(O(\log n)\). Mỗi vòng thực hiện một số phép nhân modulo hằng định.

Nếu phép nhân số nguyên có chi phí không hằng do số bit lớn, cần tính thêm chi phí của phép nhân theo độ dài biểu diễn. Tuy vậy, so với nhân lặp tuyến tính theo n, lũy thừa nhị phân giảm mạnh số phép nhân.

## 8. Nghịch đảo modulo và điều kiện chia

Phép chia modulo không thể được thực hiện tùy ý như phép chia số thực. Muốn chia cho b modulo m, ta cần một phần tử nghịch đảo của b.

Một số nguyên \(b^{-1}\) được gọi là **nghịch đảo modulo m** của b nếu:

\[
bb^{-1}\equiv1\pmod m
\]

Nghịch đảo modulo tồn tại khi và chỉ khi:

\[
\gcd(b,m)=1
\]

Nói cách khác, b phải nguyên tố cùng nhau với m.

### 8.1. Ví dụ có nghịch đảo

Tìm nghịch đảo của 3 modulo 7. Ta thấy:

\[
3\cdot5=15\equiv1\pmod7
\]

Vậy:

\[
3^{-1}\equiv5\pmod7
\]

Nếu cần giải:

\[
3x\equiv2\pmod7
\]

nhân hai vế với 5:

\[
x\equiv10\equiv3\pmod7
\]

Nghiệm lớp dư là [3] modulo 7.

### 8.2. Ví dụ không có nghịch đảo

Xét 2 modulo 6. Không có số nguyên x nào thỏa:

\[
2x\equiv1\pmod6
\]

Vì \(\gcd(2,6)=2\ne1\). Do đó 2 không có nghịch đảo modulo 6.

Không thể “chia hai vế cho 2” trong đồng dư modulo 6 một cách tùy ý. Chẳng hạn:

\[
2\cdot1\equiv2\cdot4\pmod6
\]

nhưng:

\[
1\not\equiv4\pmod6
\]

Khử thừa số 2 ở hai vế đã làm mất thông tin vì 2 không khả nghịch modulo 6.

### 8.3. Tìm nghịch đảo bằng thuật toán Euclid mở rộng

Thuật toán Euclid mở rộng tìm các số nguyên x, y sao cho:

\[
bx+my=\gcd(b,m)
\]

Nếu \(\gcd(b,m)=1\), ta có:

\[
bx+my=1
\]

Lấy modulo m:

\[
bx\equiv1\pmod m
\]

Vì vậy x là nghịch đảo của b modulo m. Nếu x âm, chuẩn hóa x về số dư chuẩn.

### 8.4. Phép chia khi m là số nguyên tố

Nếu m là số nguyên tố, mọi lớp dư khác 0 đều có nghịch đảo modulo m. Vì vậy \(\mathbb Z/m\mathbb Z\) là một trường.

Nếu m hợp số, một số lớp dư khác 0 có thể không có nghịch đảo. Ví dụ 2 khác 0 modulo 6 nhưng không có nghịch đảo modulo 6.

## 9. Ví dụ tổng hợp các phép toán

Xét modulo 9. Tính:

\[
(17+25)\cdot(14-8)^2\pmod9
\]

Rút gọn các thành phần:

\[
17\equiv8,\quad25\equiv7,\quad14\equiv5,\quad8\equiv8\pmod9
\]

Do đó:

\[
17+25\equiv8+7=15\equiv6\pmod9
\]

và:

\[
14-8\equiv5-8=-3\equiv6\pmod9
\]

Tiếp theo:

\[
6^2=36\equiv0\pmod9
\]

Vậy:

\[
(17+25)(14-8)^2
\equiv6\cdot0=0\pmod9
\]

Kết quả là 0. Ví dụ này minh họa cách rút gọn sau từng phép toán. Ta không cần tính biểu thức nguyên đầy đủ rồi mới lấy số dư.

## 10. Ứng dụng trong khoa học máy tính

### 10.1. Chỉ số vòng trong mảng

Với mảng có n phần tử và chỉ số bắt đầu từ 0, phép tăng chỉ số vòng có thể viết:

\[
next(i)=(i+1)\bmod n
\]

Nếu \(n>0\), chỉ số cuối cùng n−1 sẽ quay về 0. Tương tự, lùi một vị trí:

\[
prev(i)=(i-1)\bmod n
\]

Trong triển khai, cần chuẩn hóa kết quả để chỉ số không âm. Cấu trúc này được dùng trong queue vòng, buffer vòng và bộ lập lịch tuần hoàn.

### 10.2. Băm và phân phối khóa

Một hàm băm đơn giản có thể ánh xạ khóa nguyên k vào một trong m ô:

\[
h(k)=k\bmod m
\]

Kết quả được dùng làm chỉ số bảng băm. Nhiều khóa có thể cho cùng số dư nên cần cơ chế xử lý va chạm. Việc chọn m và thiết kế hàm băm ảnh hưởng đến phân bố khóa; chỉ dùng modulo không bảo đảm phân bố đều.

### 10.3. Tính tổng kiểm tra

Một bộ kiểm tra đơn giản có thể cộng các giá trị rồi giữ phần dư:

\[
checksum=(x_1+x_2+\cdots+x_n)\bmod m
\]

Khi dữ liệu được chia thành nhiều phần, tính tương thích của phép cộng cho phép tính checksum từng phần rồi cộng các checksum modulo m. Đây là nguyên lý của một số phép kiểm tra tổng đơn giản, dù checksum modulo nhỏ không phát hiện được mọi lỗi.

### 10.4. Mật mã học và số học lớn

Nhiều thuật toán số học trong mật mã sử dụng phép nhân và lũy thừa modulo với số nguyên rất lớn. Ví dụ, các hệ thống khóa công khai có thể dựa trên lũy thừa modulo và các bài toán số học khó.

Phép lũy thừa nhanh giúp tính \(a^n\bmod m\) hiệu quả mà không cần tạo số \(a^n\) khổng lồ. Trong triển khai mật mã thực tế, ngoài tính đúng của phép toán, còn phải quan tâm đến số học độ chính xác cao, chống tràn, thời gian thực thi phụ thuộc dữ liệu và các yêu cầu bảo mật khác.

### 10.5. Bộ đếm và lịch tuần hoàn

Một bộ đếm hữu hạn có thể quay vòng qua m trạng thái:

\[
c_{t+1}=(c_t+1)\bmod m
\]

Mô hình này dùng cho đồng hồ, chu kỳ lấy mẫu, bộ đếm phần cứng và giao thức có số thứ tự tuần hoàn. Khi so sánh hai bộ đếm đã quay vòng, cần quy tắc bổ sung nếu muốn suy ra thứ tự thời gian; quan hệ đồng dư chỉ cho biết chúng cùng lớp dư.

## 11. Những lỗi thường gặp

**Quên lấy số dư chuẩn.** Một kết quả như -2 modulo 7 đồng dư với 5, nhưng nếu cần chỉ số hoặc đại diện chuẩn thì phải chuẩn hóa về khoảng 0 đến 6.

**Dùng số dư âm như số dư chuẩn.** Quy tắc phần dư khác nhau giữa các ngôn ngữ. Cần biết ngữ nghĩa của toán tử và chuẩn hóa khi cần.

**Nhân số lớn trước rồi mới lấy modulo.** Tích trung gian có thể tràn kiểu số hữu hạn. Nên rút gọn sau từng bước và dùng kiểu số đủ rộng hoặc phép nhân modulo an toàn.

**Chia modulo như chia số thực.** Chỉ được nhân với nghịch đảo modulo khi nghịch đảo tồn tại, tương đương \(\gcd(b,m)=1\).

**Khử một thừa số mà không kiểm tra điều kiện.** Từ \(ac\equiv bc\pmod m\) không thể luôn suy ra \(a\equiv b\pmod m\). Có thể khử c khi c khả nghịch modulo m.

**Nhầm đồng dư với bằng nhau.** \(17\equiv5\pmod{12}\) không có nghĩa 17 bằng 5; nó nói hai số có cùng lớp dư modulo 12.

**Dùng công thức lũy thừa với số mũ âm mà không xét nghịch đảo.** Lũy thừa âm modulo m chỉ được định nghĩa khi cơ số có nghịch đảo modulo m.

**Dùng định lý về modulo nguyên tố cho modulo hợp số.** Không phải mọi phần tử khác 0 modulo m đều có nghịch đảo nếu m hợp số.

**Quên điều kiện m dương.** Các định nghĩa số dư chuẩn và phép modulo trong bài học giả định m là số nguyên dương.

## 12. Quy trình tính toán modulo

Khi giải một biểu thức modulo, hãy làm theo các bước:

1. **Xác định modulo m.** Kiểm tra m là số nguyên dương.
2. **Rút gọn đầu vào.** Đưa mỗi số về số dư chuẩn trong \(\{0,\ldots,m-1\}\).
3. **Áp dụng phép toán.** Dùng quy tắc cộng, trừ, nhân hoặc lũy thừa tương ứng.
4. **Rút gọn sau từng bước.** Không giữ các giá trị lớn hơn mức cần thiết.
5. **Với lũy thừa lớn, dùng bình phương và nhân.** Chia đôi số mũ và bình phương cơ số modulo m.
6. **Với phép chia, kiểm tra nghịch đảo.** Chỉ nhân với nghịch đảo nếu ước chung lớn nhất với m bằng 1.
7. **Chuẩn hóa kết quả.** Nếu cần số dư chuẩn, đưa kết quả về khoảng từ 0 đến m−1.
8. **Kiểm tra bằng cách khác.** Với ví dụ nhỏ, có thể tính trực tiếp rồi lấy modulo để đối chiếu.

## 13. Bài tập tự kiểm tra

### Bài 1: Phép cộng

Tính:

\[
48+37\pmod9
\]

**Đáp án:** \(48\equiv3\), \(37\equiv1\pmod9\). Tổng \(3+1=4\), nên kết quả là 4.

### Bài 2: Phép trừ

Tính:

\[
5-12\pmod8
\]

**Đáp án:** \(5-12=-7\equiv1\pmod8\). Số dư chuẩn là 1.

### Bài 3: Phép nhân

Tính:

\[
26\cdot19\pmod7
\]

**Đáp án:** \(26\equiv5\), \(19\equiv5\pmod7\). Tích \(25\equiv4\pmod7\). Kết quả là 4.

### Bài 4: Lũy thừa

Tính:

\[
2^{10}\pmod7
\]

**Đáp án:** \(2^3=8\equiv1\pmod7\). Vì \(2^{10}=2^9\cdot2=(2^3)^3\cdot2\), kết quả đồng dư với 2 modulo 7.

### Bài 5: Lũy thừa nhanh

Tính:

\[
3^{13}\pmod7
\]

**Đáp án:** \(3^2\equiv2\), \(3^4\equiv4\), \(3^8\equiv2\pmod7\). Vì \(13=8+4+1\), ta có \(3^{13}\equiv2\cdot4\cdot3=24\equiv3\pmod7\).

### Bài 6: Nghịch đảo modulo

Số 5 có nghịch đảo modulo 12 không? Nếu có, hãy tìm một nghịch đảo.

**Đáp án:** Có vì \(\gcd(5,12)=1\). Ta có \(5\cdot5=25\equiv1\pmod{12}\), nên nghịch đảo của 5 modulo 12 là 5.

### Bài 7: Phát hiện phép chia không hợp lệ

Từ \(2x\equiv2y\pmod6\), có thể suy ra \(x\equiv y\pmod6\) không?

**Đáp án:** Không. Chọn x = 1, y = 4 thì \(2x=2\), \(2y=8\), và \(2\equiv8\pmod6\), nhưng \(1\not\equiv4\pmod6\). Không thể khử 2 vì \(\gcd(2,6)\ne1\).

### Bài 8: Chỉ số vòng

Một buffer có 10 vị trí, chỉ số hiện tại là 8. Chỉ số tiếp theo sau 5 bước là bao nhiêu?

**Đáp án:** \((8+5)\bmod10=13\bmod10=3\). Chỉ số tiếp theo là 3.

## Kết luận

Đồng dư modulo gom các số nguyên có cùng số dư thành các lớp dư. Tính tương thích của đồng dư bảo đảm phép cộng, trừ và nhân không phụ thuộc vào đại diện được chọn, nên các phép toán này có thể thực hiện trực tiếp trên lớp dư. Lũy thừa modulo được tính bằng phép nhân lặp hoặc hiệu quả hơn bằng bình phương và nhân. Phép chia cần nghịch đảo modulo và chỉ hợp lệ khi số chia nguyên tố cùng nhau với modulo. Những quy tắc này giúp xử lý số lớn, chỉ số vòng, băm, checksum và các phép tính số học trong thuật toán một cách có kiểm soát.
