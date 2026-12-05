# Quan hệ đồng dư và các lớp số dư

Khi chia một số nguyên cho một số nguyên dương, ta nhận được một thương và một số dư. Nhiều bài toán không cần phân biệt hai số nguyên có cùng số dư: ví dụ, hai thời điểm cách nhau đúng 24 giờ biểu thị cùng một giờ trên đồng hồ; hai số có cùng phần dư khi chia cho 2 đều có cùng tính chẵn lẻ. Toán học mô tả ý tưởng này bằng **quan hệ đồng dư** và **các lớp số dư**.

Quan hệ đồng dư là một quan hệ tương đương trên tập số nguyên. Mỗi lớp số dư gom tất cả các số nguyên có cùng số dư khi chia cho một mô-đun cố định. Cấu trúc này là nền tảng của số học modulo, thuật toán kiểm tra chia hết, hàm băm, lịch tuần hoàn và nhiều kỹ thuật trong khoa học máy tính.

## 1. Định nghĩa quan hệ đồng dư

Cho \(n\) là số nguyên dương. Hai số nguyên \(a,b\) được gọi là **đồng dư modulo \(n\)** nếu hiệu của chúng chia hết cho \(n\):

\[
a\equiv b\pmod n
\iff n\mid(a-b).
\]

Ký hiệu \(a\equiv b\pmod n\) được đọc là “\(a\) đồng dư với \(b\) theo mô-đun \(n\)”.

Vì \(n\mid(a-b)\) có nghĩa tồn tại số nguyên \(k\) sao cho:

\[
a-b=kn,
\]

nên có thể viết tương đương:

\[
a=b+kn\qquad\text{với }k\in\mathbb Z.
\]

Nói cách khác, hai số đồng dư modulo \(n\) khi chúng chỉ khác nhau một bội nguyên của \(n\).

**Ví dụ.**

\[
17\equiv5\pmod{12}
\]

vì \(17-5=12\), chia hết cho 12.

Tương tự:

\[
-8\equiv2\pmod5
\]

vì \(-8-2=-10\), là bội của 5.

Nhưng \(14\not\equiv5\pmod6\), vì \(14-5=9\) không chia hết cho 6.

## 2. Đồng dư và số dư khi chia

Theo định lý chia Euclid, với mọi số nguyên \(a\) và số nguyên dương \(n\), tồn tại duy nhất hai số nguyên \(q,r\) sao cho:

\[
a=qn+r,\qquad 0\le r<n.
\]

Số \(r\) là **số dư chuẩn** của \(a\) khi chia cho \(n\). Hai số nguyên đồng dư modulo \(n\) khi và chỉ khi chúng có cùng số dư chuẩn.

\[
a\equiv b\pmod n
\iff r_a=r_b.
\]

Ví dụ, khi chia cho 7:

- \(23=3\cdot7+2\), nên số dư chuẩn của 23 là 2.
- \(9=1\cdot7+2\), nên số dư chuẩn của 9 cũng là 2.

Do đó:

\[
23\equiv9\pmod7.
\]

### 2.1. Số dư của số âm

Quy ước số dư chuẩn luôn nằm trong khoảng \(0\le r<n\), kể cả khi số bị chia âm.

Ví dụ:

\[
-17=(-4)\cdot5+3.
\]

Vì vậy số dư chuẩn của \(-17\) modulo 5 là 3, và:

\[
-17\equiv3\pmod5.
\]

Trong lập trình, toán tử phần dư ở một số ngôn ngữ trả về phần dư mang dấu của toán hạng bên trái, nên phép tính -17 % 5 có thể cho kết quả -2, không phải số dư chuẩn 3. Nếu cần chuẩn hóa về khoảng \([0,n)\) với \(n>0\), có thể dùng:

~~~text
remainder = ((a % n) + n) % n
~~~

Trong đó cần bảo đảm phép toán không bị tràn theo kiểu dữ liệu đang dùng.

## 3. Quan hệ đồng dư là quan hệ tương đương

Với mô-đun \(n>0\), định nghĩa quan hệ \(R_n\) trên \(\mathbb Z\):

\[
aR_nb\iff a\equiv b\pmod n.
\]

Ta chứng minh \(R_n\) có ba tính chất phản xạ, đối xứng và bắc cầu.

### 3.1. Tính phản xạ

Với mọi \(a\in\mathbb Z\):

\[
a-a=0=0\cdot n.
\]

Vì \(n\mid0\), suy ra:

\[
a\equiv a\pmod n.
\]

Do đó quan hệ đồng dư có tính phản xạ.

### 3.2. Tính đối xứng

Giả sử \(a\equiv b\pmod n\). Khi đó tồn tại \(k\in\mathbb Z\) sao cho:

\[
a-b=kn.
\]

Suy ra:

\[
b-a=(-k)n.
\]

Vì \(-k\) vẫn là số nguyên, \(n\mid(b-a)\), nên:

\[
b\equiv a\pmod n.
\]

Do đó quan hệ đồng dư có tính đối xứng.

### 3.3. Tính bắc cầu

Giả sử \(a\equiv b\pmod n\) và \(b\equiv c\pmod n\). Khi đó tồn tại \(k,l\in\mathbb Z\) sao cho:

\[
a-b=kn,\qquad b-c=ln.
\]

Cộng hai đẳng thức:

\[
a-c=(k+l)n.
\]

Vì \(k+l\in\mathbb Z\), ta có \(n\mid(a-c)\), tức:

\[
a\equiv c\pmod n.
\]

Vậy quan hệ đồng dư có tính bắc cầu.

Vì có đủ ba tính chất phản xạ, đối xứng và bắc cầu, quan hệ đồng dư modulo \(n\) là **quan hệ tương đương** trên \(\mathbb Z\).

## 4. Lớp số dư

Với một số nguyên \(a\), **lớp đồng dư của \(a\) modulo \(n\)** là tập tất cả các số nguyên đồng dư với \(a\):

\[
[a]_n=\{b\in\mathbb Z\mid b\equiv a\pmod n\}.
\]

Từ định nghĩa quan hệ đồng dư:

\[
[a]_n=\{a+kn\mid k\in\mathbb Z\}.
\]

Ví dụ, modulo 5:

\[
[2]_5=\{\ldots,-8,-3,2,7,12,17,\ldots\}.
\]

Mọi phần tử trong lớp này đều có số dư chuẩn là 2 khi chia cho 5.

Một lớp đồng dư được xác định bởi bất kỳ phần tử nào của nó. Chẳng hạn:

\[
[2]_5=[7]_5=[-3]_5,
\]

vì 2, 7 và \(-3\) đều đồng dư modulo 5.

### 4.1. Hai lớp đồng dư bằng nhau hoặc rời nhau

Với mọi \(a,b\in\mathbb Z\):

\[
[a]_n=[b]_n
\iff a\equiv b\pmod n.
\]

Nếu \(a\not\equiv b\pmod n\), hai lớp \([a]_n\) và \([b]_n\) không có phần tử chung. Thật vậy, nếu có \(x\) thuộc cả hai lớp thì:

\[
x\equiv a\pmod n,\qquad x\equiv b\pmod n.
\]

Theo tính đối xứng và bắc cầu, suy ra \(a\equiv b\pmod n\), mâu thuẫn với giả thiết.

Vì vậy, hai lớp đồng dư bất kỳ hoặc trùng nhau hoàn toàn, hoặc không giao nhau.

## 5. Các lớp số dư tạo thành một phân hoạch của \(\mathbb Z\)

Một **phân hoạch** của tập \(X\) là một họ các tập con không rỗng, đôi một rời nhau và hợp của chúng bằng \(X\).

Các lớp đồng dư modulo \(n\) tạo thành một phân hoạch của \(\mathbb Z\), vì:

1. Mỗi số nguyên \(a\) thuộc lớp \([a]_n\), nên mọi số nguyên đều nằm trong ít nhất một lớp.
2. Hai lớp hoặc bằng nhau hoặc rời nhau, theo tính chất ở phần trước.
3. Mỗi lớp không rỗng vì chính đại diện \(a\) thuộc \([a]_n\).

Theo định lý chia Euclid, mọi số nguyên có đúng một số dư chuẩn trong:

\[
\{0,1,\ldots,n-1\}.
\]

Do đó chỉ có đúng \(n\) lớp đồng dư khác nhau:

\[
[0]_n,[1]_n,\ldots,[n-1]_n.
\]

Ta có thể viết tập các lớp đồng dư:

\[
\mathbb Z/n\mathbb Z
=\{[0]_n,[1]_n,\ldots,[n-1]_n\}.
\]

Ký hiệu này được gọi là tập thương của \(\mathbb Z\) theo quan hệ đồng dư modulo \(n\), thường gọi ngắn là các số nguyên modulo \(n\).

### 5.1. Ví dụ modulo 3

Có ba lớp:

\[
[0]_3=\{\ldots,-6,-3,0,3,6,9,\ldots\},
\]

\[
[1]_3=\{\ldots,-5,-2,1,4,7,10,\ldots\},
\]

\[
[2]_3=\{\ldots,-4,-1,2,5,8,11,\ldots\}.
\]

Mọi số nguyên thuộc đúng một trong ba lớp này. Không có số nguyên nào vừa có số dư 1 vừa có số dư 2 khi chia cho 3.

### 5.2. Trường hợp mô-đun bằng 1

Nếu \(n=1\), mọi số nguyên đều đồng dư với nhau vì hiệu của hai số nguyên bất kỳ chia hết cho 1. Chỉ có một lớp:

\[
\mathbb Z/1\mathbb Z=\{[0]_1\}=\{\mathbb Z\}.
\]

Đây là trường hợp biên hợp lệ của định nghĩa.

## 6. Phép toán trên các lớp đồng dư

Ta có thể cộng, trừ và nhân các lớp đồng dư bằng cách thực hiện phép toán trên đại diện:

\[
[a]_n+[b]_n=[a+b]_n,
\]

\[
[a]_n-[b]_n=[a-b]_n,
\]

\[
[a]_n\cdot[b]_n=[ab]_n.
\]

Các phép toán này cần được định nghĩa tốt: nếu thay đại diện bằng một số khác trong cùng lớp, kết quả phải thuộc cùng lớp kết quả.

### 6.1. Vì sao phép cộng được định nghĩa tốt?

Giả sử:

\[
a\equiv a'\pmod n,\qquad b\equiv b'\pmod n.
\]

Khi đó \(n\mid(a-a')\) và \(n\mid(b-b')\). Cộng hai hiệu:

\[
(a+b)-(a'+b')=(a-a')+(b-b').
\]

Vế phải chia hết cho \(n\), nên:

\[
a+b\equiv a'+b'\pmod n.
\]

Vì vậy \([a+b]_n=[a'+b']_n\). Kết quả phép cộng không phụ thuộc vào đại diện được chọn.

### 6.2. Vì sao phép nhân được định nghĩa tốt?

Vẫn giả sử \(a\equiv a'\pmod n\) và \(b\equiv b'\pmod n\). Ta có:

\[
ab-a'b'=a(b-b')+b'(a-a').
\]

Mỗi số hạng bên phải chia hết cho \(n\), nên tổng cũng chia hết cho \(n\). Do đó:

\[
ab\equiv a'b'\pmod n.
\]

Vậy phép nhân trên các lớp đồng dư cũng được định nghĩa tốt.

## 7. Tính toán modulo và ví dụ

Vì chỉ cần quan tâm đến lớp đồng dư, ta có thể rút gọn số lớn về số dư chuẩn trước khi tính.

**Ví dụ 1: cộng modulo 7**

\[
38+29\equiv3+1\equiv4\pmod7.
\]

Ta có \(38\equiv3\pmod7\), \(29\equiv1\pmod7\), nên tổng đồng dư với 4.

**Ví dụ 2: nhân modulo 10**

\[
23\cdot17\equiv3\cdot7=21\equiv1\pmod{10}.
\]

**Ví dụ 3: lũy thừa modulo 5**

\[
2^{10}\equiv(2^4)\cdot2^4\cdot2^2
\equiv1\cdot1\cdot4
\equiv4\pmod5.
\]

Trong thực tế, để tính lũy thừa modulo với số mũ lớn, thuật toán bình phương và nhân (exponentiation by squaring) rút gọn modulo sau mỗi phép nhân, tránh phải tạo ra số nguyên khổng lồ.

## 8. Không thể chia tùy ý trong số học modulo

Phép cộng và nhân luôn tương thích với đồng dư, nhưng phép chia không phải lúc nào cũng thực hiện được.

Một số nguyên \(a\) có **nghịch đảo nhân modulo \(n\)** nếu tồn tại \(x\) sao cho:

\[
ax\equiv1\pmod n.
\]

Nghịch đảo đó tồn tại khi và chỉ khi:

\[
\gcd(a,n)=1.
\]

Ví dụ modulo 7, số 3 có nghịch đảo là 5 vì:

\[
3\cdot5=15\equiv1\pmod7.
\]

Nhưng modulo 8, số 2 không có nghịch đảo vì \(\gcd(2,8)=2\ne1\).

Do đó, khi giải phương trình đồng dư hoặc rút gọn một thừa số ở hai vế, cần kiểm tra điều kiện nguyên tố cùng nhau. Ví dụ:

\[
2\cdot1\equiv2\cdot7\pmod{12}
\]

vì hai vế là 2 và 14, chênh nhau 12. Nhưng:

\[
1\not\equiv7\pmod{12}.
\]

Không thể khử thừa số 2 trong đồng dư modulo 12 như khi chia hai vế của một đẳng thức số thực.

## 9. Đồng dư của đa thức

Nếu \(a\equiv b\pmod n\), thì với mọi đa thức \(p(x)\) có hệ số nguyên:

\[
p(a)\equiv p(b)\pmod n.
\]

Lý do là phép cộng và phép nhân đều bảo toàn quan hệ đồng dư, còn hệ số nguyên cũng có thể nhân với các lớp đồng dư.

Ví dụ, nếu \(x\equiv2\pmod5\), thì:

\[
x^2+3x+1
\equiv2^2+3\cdot2+1
=11
\equiv1\pmod5.
\]

Ta có thể thay một số bằng số dư tương ứng trước khi tính đa thức modulo \(n\).

## 10. Ứng dụng trong khoa học máy tính

### 10.1. Đồng hồ và chu kỳ

Đồng hồ 24 giờ hoạt động theo modulo 24. Nếu hiện tại là 22 giờ và sau 5 giờ nữa:

\[
(22+5)\bmod24=3.
\]

Kết quả là 3 giờ. Hai thời điểm cách nhau bội số của 24 giờ thuộc cùng một lớp đồng dư modulo 24.

Tương tự, ngày trong tuần có thể mô hình hóa bằng modulo 7. Tăng 10 ngày tương đương tăng 3 ngày modulo 7.

### 10.2. Kiểm tra tính chẵn lẻ

Hai số nguyên có cùng tính chẵn lẻ khi chúng đồng dư modulo 2:

\[
a\equiv b\pmod2.
\]

Chỉ có hai lớp:

- \([0]_2\): các số chẵn.
- \([1]_2\): các số lẻ.

Nhiều phép kiểm tra điều kiện trong chương trình chỉ cần xét số dư modulo 2.

### 10.3. Hàm băm

Với số lượng vị trí \(m>0\), một hàm băm đơn giản có thể ánh xạ khóa nguyên \(k\) vào một trong \(m\) vị trí bằng số dư chuẩn:

\[
h(k)=k\bmod m.
\]

Các khóa đồng dư modulo \(m\) sẽ được ánh xạ vào cùng vị trí. Điều này tạo ra va chạm; cấu trúc dữ liệu băm cần có chiến lược xử lý va chạm như chaining hoặc open addressing. Nếu khóa có thể âm, cần dùng số dư chuẩn trong khoảng \(0,\ldots,m-1\) để chỉ số luôn hợp lệ.

### 10.4. Số học trong bộ đếm hữu hạn

Một bộ đếm \(n\) trạng thái có thể được mô hình hóa bằng các lớp đồng dư modulo \(n\). Khi tăng trạng thái cuối cùng, bộ đếm quay về trạng thái đầu:

\[
(n-1)+1\equiv0\pmod n.
\]

Đây là mô hình phù hợp cho vòng đệm (circular buffer), chỉ số quay vòng và bộ đếm tuần hoàn.

### 10.5. Mật mã và chữ ký số

Nhiều hệ mật mã khóa công khai sử dụng phép toán trên các lớp đồng dư modulo một số nguyên lớn. Tính chất số học modulo giúp định nghĩa phép nhân, lũy thừa và nghịch đảo trong cấu trúc hữu hạn. Việc xây dựng hệ mật mã an toàn cần thêm các kết quả về số nguyên tố, nhóm và độ khó tính toán; chỉ biết phép đồng dư là chưa đủ để đánh giá an toàn.

## 11. Quy trình kiểm tra hai số có đồng dư không

Với \(a,b\in\mathbb Z\) và \(n>0\), có thể kiểm tra theo một trong hai cách:

1. Tính hiệu \(a-b\) và kiểm tra \(n\mid(a-b)\).
2. Tính số dư chuẩn của \(a\) và \(b\), rồi so sánh hai số dư.

Ví dụ kiểm tra modulo 9:

\[
2026=225\cdot9+1,\qquad
154=17\cdot9+1.
\]

Hai số đều có số dư chuẩn 1, nên:

\[
2026\equiv154\pmod9.
\]

Khi lập trình với số nguyên có giới hạn, cần chú ý phép trừ \(a-b\) có thể tràn dù từng toán hạng vẫn biểu diễn được. So sánh số dư đã chuẩn hóa hoặc dùng kiểu số đủ rộng có thể tránh lỗi này.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Khắc phục |
|---|---|---|
| Nhầm đồng dư với bằng nhau | Hai số có thể khác nhau nhưng chênh nhau một bội của \(n\) | Dùng điều kiện \(n\mid(a-b)\) |
| Cho phép mô-đun bằng 0 | Quan hệ chia hết theo mô-đun được định nghĩa ở đây với \(n>0\) | Kiểm tra \(n\) là số nguyên dương |
| Cho rằng số dư âm là số dư chuẩn | Quy ước số dư chuẩn yêu cầu \(0\le r<n\) | Chuẩn hóa phần dư âm |
| Nghĩ mỗi số nguyên tạo một lớp khác nhau | Nhiều số nguyên cùng thuộc một lớp | Dùng đúng \(n\) đại diện \(0,\ldots,n-1\) |
| Nhầm lớp đồng dư với một số dư đơn lẻ | Lớp là tập vô hạn các số nguyên | Viết \([a]_n=\{a+kn\mid k\in\mathbb Z\}\) |
| Chia hai vế của đồng dư tùy ý | Thừa số có thể không có nghịch đảo modulo \(n\) | Kiểm tra \(\gcd(a,n)=1\) trước khi khử |
| Coi toán tử phần dư trong mọi ngôn ngữ đều cho số dư chuẩn | Quy tắc phần dư âm khác nhau giữa ngôn ngữ | Chuẩn hóa kết quả về \([0,n)\) |
| Bỏ qua tràn số khi tính hiệu | \(a-b\) có thể vượt miền kiểu dữ liệu | Dùng kiểu đủ rộng hoặc so sánh phần dư chuẩn |

## 13. Bài tập tự kiểm tra

**Câu 1.** Viết định nghĩa \(a\equiv b\pmod n\) bằng quan hệ chia hết.

**Câu 2.** Chứng minh quan hệ đồng dư modulo \(n\) có tính phản xạ, đối xứng và bắc cầu.

**Câu 3.** Liệt kê ba lớp đồng dư modulo 3 và giải thích vì sao chúng phân hoạch \(\mathbb Z\).

**Câu 4.** Tìm số dư chuẩn của \(-29\) khi chia cho 6.

**Câu 5.** Tính \(1234+5678\) modulo 9 bằng cách rút gọn từng số trước khi cộng.

**Câu 6.** Vì sao không thể khử thừa số 3 từ hai vế của \(3x\equiv3y\pmod{12}\) mà không có điều kiện bổ sung?

**Câu 7.** Tìm nghịch đảo nhân của 4 modulo 9.

### Gợi ý đáp án

1. \(a\equiv b\pmod n\iff n\mid(a-b)\), với \(n>0\).
2. Phản xạ vì \(n\mid0\); đối xứng vì \(a-b\) chia hết cho \(n\) kéo theo \(b-a\) chia hết cho \(n\); bắc cầu vì tổng hai bội của \(n\) vẫn là bội của \(n\).
3. \([0]_3,[1]_3,[2]_3\). Mỗi số nguyên có đúng một số dư chuẩn trong \(\{0,1,2\}\), nên mọi số thuộc đúng một lớp.
4. \(-29=(-5)\cdot6+1\), nên số dư chuẩn là 1.
5. \(1234\equiv1\pmod9\), \(5678\equiv2\pmod9\), nên tổng đồng dư \(1+2=3\pmod9\).
6. Vì \(\gcd(3,12)=3\ne1\), 3 không có nghịch đảo modulo 12. Chẳng hạn \(3\cdot1\equiv3\cdot5\pmod{12}\), nhưng \(1\not\equiv5\pmod{12}\).
7. \(4\cdot7=28\equiv1\pmod9\), nên nghịch đảo là 7.

## Kết luận

Quan hệ đồng dư modulo \(n\) gom các số nguyên có hiệu chia hết cho \(n\) vào cùng một lớp. Đây là quan hệ tương đương, nên các lớp số dư phân hoạch toàn bộ \(\mathbb Z\) thành đúng \(n\) lớp, có thể đại diện bằng \(0,1,\ldots,n-1\). Phép cộng và nhân được định nghĩa nhất quán trên các lớp, còn phép chia cần kiểm tra điều kiện tồn tại nghịch đảo modulo. Các khái niệm này là nền tảng cho số học modulo, bộ đếm tuần hoàn, hàm băm và nhiều thuật toán trong khoa học máy tính.
