# Đếm phần bù và tránh đếm trực tiếp phức tạp

Trong nhiều bài toán đếm, ta cần xác định số đối tượng thỏa một điều kiện như “có ít nhất một”, “xuất hiện một lần trở lên”, “không bị cô lập” hoặc “không chia hết cho một số nào đó”. Đếm trực tiếp các đối tượng thỏa điều kiện đôi khi buộc ta chia thành nhiều trường hợp chồng lấn, dễ bỏ sót hoặc đếm trùng.

Một cách tiếp cận thường gọn hơn là **đếm phần bù**: xác định toàn bộ không gian các đối tượng có thể có, đếm những đối tượng không thỏa điều kiện, rồi lấy tổng trừ đi số đó. Phương pháp này đặc biệt hiệu quả khi phần bù có cấu trúc đơn giản, chẳng hạn chỉ có một chuỗi toàn số 0, một tập con không chứa phần tử được chỉ định, hoặc một đồ thị không có cạnh.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Việc mô hình hóa đúng không gian đếm và lập luận bằng tập hợp giúp rèn khả năng chứng minh tính đúng đắn, phân tích thuật toán và giải quyết bài toán rời rạc.

Sau bài học, người học có thể:

- Xác định không gian mẫu hữu hạn phù hợp với một bài toán đếm.
- Biểu diễn điều kiện cần đếm bằng một tập con của không gian mẫu.
- Dùng công thức phần bù để đếm các đối tượng thỏa điều kiện.
- Nhận biết khi nào đếm phần bù đơn giản hơn đếm trực tiếp.
- Xử lý các điều kiện “ít nhất một” và “không có đối tượng nào”.
- Kết hợp phần bù với nguyên lý cộng và nguyên lý bao hàm – loại trừ khi các trường hợp bị cấm giao nhau.
- Kiểm tra kết quả bằng cách xét các trường hợp biên và một cách đếm độc lập.

## 1. Không gian mẫu và tập hợp cần đếm

Để đếm chính xác, trước tiên phải xác định rõ **đang đếm những đối tượng nào**.

Cho \(U\) là một tập hữu hạn gồm tất cả đối tượng được phép xét. Ta gọi \(U\) là **không gian mẫu** hoặc **tập vũ trụ** của bài toán. Nếu điều kiện cần đếm là \(P\), đặt:

\[
A=\{x\in U\mid x\text{ thỏa điều kiện }P\}.
\]

Số đối tượng thỏa điều kiện là lực lượng của tập \(A\), ký hiệu \(|A|\).

Ví dụ, xét tất cả chuỗi nhị phân độ dài 3:

\[
U=\{000,001,010,011,100,101,110,111\}.
\]

Có \(2^3=8\) chuỗi. Nếu \(A\) là tập chuỗi có ít nhất một chữ số 1, thì:

\[
A=\{001,010,011,100,101,110,111\}.
\]

Do đó \(|A|=7\).

Việc nêu rõ \(U\) rất quan trọng. Nếu thay đổi độ dài chuỗi, bảng chữ cái, tập đỉnh của đồ thị hoặc miền giá trị của hàm, số đối tượng trong không gian mẫu cũng thay đổi.

### 1.1. Phần bù của một tập hợp

Với \(A\subseteq U\), **phần bù của \(A\) trong \(U\)** là tập các phần tử thuộc \(U\) nhưng không thuộc \(A\):

\[
A^c=U\setminus A
=\{x\in U\mid x\notin A\}.
\]

Ký hiệu phần bù cũng có thể được viết là \(\overline A\) hoặc \(U-A\), tùy tài liệu. Trong bài học này, \(A^c\) luôn được hiểu là phần bù tương đối với không gian mẫu \(U\) đã xác định.

Ví dụ, nếu \(U\) là tập chuỗi nhị phân độ dài 3 và \(A\) là các chuỗi có ít nhất một chữ số 1, thì:

\[
A^c=\{000\}.
\]

Phần bù gồm đúng những chuỗi không thỏa điều kiện “có ít nhất một chữ số 1”.

### 1.2. Phần bù tạo thành một phân hoạch

Hai tập \(A\) và \(A^c\) có các tính chất:

\[
A\cap A^c=\varnothing
\]

và:

\[
A\cup A^c=U.
\]

Nghĩa là mỗi đối tượng trong \(U\) nằm trong đúng một trong hai tập: hoặc thỏa \(P\), hoặc không thỏa \(P\). Không có đối tượng nào bị bỏ sót hay thuộc đồng thời cả hai tập.

Vì \(U\) hữu hạn, nguyên lý cộng cho hai tập rời nhau cho ta:

\[
|U|=|A|+|A^c|.
\]

Suy ra công thức đếm phần bù:

\[
\boxed{|A|=|U|-|A^c|.}
\]

Đây là công thức nền tảng của phương pháp.

### 1.3. Ví dụ nhỏ bằng cách liệt kê

Trong tập:

\[
U=\{1,2,3,4,5,6,7,8,9,10\},
\]

gọi \(A\) là tập các số không chia hết cho 2. Phần bù là tập số chia hết cho 2:

\[
A^c=\{2,4,6,8,10\}.
\]

Vì \(|U|=10\) và \(|A^c|=5\), ta có:

\[
|A|=10-5=5.
\]

Kết quả là các số \(1,3,5,7,9\).

Ở ví dụ nhỏ này, liệt kê trực tiếp cũng dễ. Khi \(U\) có hàng triệu hoặc hàng tỷ đối tượng, việc mô tả phần bù thường giúp ta đếm mà không phải liệt kê từng đối tượng.

## 2. Công thức đếm phần bù và điều kiện sử dụng

Giả sử \(U\) là tập hữu hạn và \(A\subseteq U\). Khi đó:

\[
\boxed{|A|=|U|-|U\setminus A|.}
\]

Có ba yêu cầu cần kiểm tra trước khi áp dụng:

1. **Không gian mẫu phải được xác định đầy đủ.** Mỗi đối tượng hợp lệ của bài toán phải xuất hiện trong \(U\), và không đưa vào những đối tượng nằm ngoài phạm vi.
2. **Điều kiện cần đếm phải xác định rõ.** Mỗi đối tượng trong \(U\) phải được phân loại là thỏa hoặc không thỏa điều kiện.
3. **Số đối tượng trong phần bù phải đếm được.** Phương pháp hữu ích khi \(|U\setminus A|\) dễ tính hơn \(|A|\).

Ví dụ, nếu cần đếm số chuỗi độ dài \(n\) có ít nhất một chữ số 1, tổng số chuỗi là dễ tính. Phần bù chỉ có một chuỗi toàn số 0. Ngược lại, nếu điều kiện là “có đúng một chữ số 1”, phần bù gồm các chuỗi không có chữ số 1 hoặc có ít nhất hai chữ số 1; phần bù có thể khó đếm hơn đếm trực tiếp.

### 2.1. Không gian mẫu phải hữu hạn

Công thức:

\[
|A|=|U|-|A^c|
\]

được dùng trực tiếp trong bài toán đếm hữu hạn. Nếu \(U\) vô hạn, không thể tùy tiện lấy “vô hạn trừ vô hạn” để suy ra số lượng. Khi đó cần công cụ khác, chẳng hạn song ánh, lực lượng tập hợp hoặc các phương pháp giải tích tùy bài toán.

### 2.2. Không gian mẫu không được thay đổi giữa hai phép đếm

Cả \(|U|\) và \(|A^c|\) phải được tính trên cùng một không gian mẫu.

Ví dụ, khi đếm chuỗi độ dài 5 trên bảng chữ cái gồm 10 ký tự:

- Tổng số chuỗi là \(10^5\).
- Số chuỗi không chứa ký tự đặc biệt \(x\) là \(9^5\).

Không được lấy tổng số chuỗi độ dài 5 trừ số chuỗi độ dài 4 không chứa \(x\), vì hai số hạng không cùng đếm các đối tượng trong một không gian mẫu.

### 2.3. Phần bù là phần “không thỏa toàn bộ điều kiện”

Nếu điều kiện \(P\) là “có ít nhất một phần tử mang tính chất \(Q\)”, thì phủ định của \(P\) là “không có phần tử nào mang tính chất \(Q\)”.

Đây là phép phủ định logic:

\[
\neg(\exists x\ Q(x))\iff\forall x\ \neg Q(x).
\]

Ví dụ:

- “Có ít nhất một chữ số 0” có phần bù “không có chữ số 0”.
- “Có ít nhất một cạnh” có phần bù “không có cạnh nào”.
- “Có ít nhất một phần tử được chọn từ \(S\)” có phần bù “không chọn phần tử nào của \(S\)”.

Việc chuyển đúng điều kiện sang phủ định thường là bước quan trọng nhất của bài toán.

## 3. Đếm đối tượng có ít nhất một phần tử thỏa điều kiện

Một mẫu bài toán rất phổ biến là đếm các cấu hình có **ít nhất một** phần tử mang một tính chất nhất định. Đếm trực tiếp có thể phải chia thành các trường hợp có 1, 2, 3, ... phần tử thỏa điều kiện. Phần bù thường biến bài toán thành một trường hợp đơn giản: không có phần tử nào thỏa điều kiện.

### 3.1. Chuỗi nhị phân có ít nhất một chữ số 1

Một chuỗi nhị phân độ dài \(n\) có \(n\) vị trí, mỗi vị trí có hai lựa chọn 0 hoặc 1. Theo quy tắc nhân, tổng số chuỗi là:

\[
|U|=2^n.
\]

Gọi \(A\) là tập chuỗi có ít nhất một chữ số 1. Phần bù \(A^c\) là tập chuỗi không có chữ số 1, chỉ gồm một chuỗi:

\[
00\ldots0.
\]

Vì \(|A^c|=1\), ta được:

\[
\boxed{|A|=2^n-1.}
\]

Ví dụ với \(n=4\):

\[
|A|=2^4-1=15.
\]

Có 16 chuỗi nhị phân độ dài 4; chỉ chuỗi 0000 không có chữ số 1.

### 3.2. Chuỗi nhị phân có ít nhất một chữ số 0

Lập luận tương tự. Tổng số chuỗi là \(2^n\). Phần bù của tập chuỗi có ít nhất một chữ số 0 là tập chuỗi không có chữ số 0, chỉ gồm chuỗi toàn số 1.

Vậy số chuỗi có ít nhất một chữ số 0 là:

\[
\boxed{2^n-1.}
\]

Điểm cần chú ý: phần bù của “có ít nhất một số 0” là “mọi vị trí đều là 1”, chứ không phải “mọi vị trí đều là 0”.

### 3.3. Chuỗi trên bảng chữ cái tổng quát

Cho bảng chữ cái \(\Sigma\) có \(q\) ký tự. Số chuỗi độ dài \(n\) là:

\[
q^n.
\]

Chọn một ký tự đặc biệt \(x\in\Sigma\). Gọi \(A\) là tập chuỗi có ít nhất một lần xuất hiện \(x\).

Phần bù gồm các chuỗi không chứa \(x\). Mỗi vị trí chỉ còn \(q-1\) lựa chọn, nên:

\[
|A^c|=(q-1)^n.
\]

Do đó:

\[
\boxed{|A|=q^n-(q-1)^n.}
\]

Ví dụ, có bao nhiêu chuỗi độ dài 6 trên bảng chữ cái 26 chữ cái có ít nhất một chữ a?

\[
26^6-25^6.
\]

Không cần chia thành các trường hợp có đúng 1, 2, 3, 4, 5 hoặc 6 chữ a.

### 3.4. Có ít nhất một ký tự thuộc một nhóm ký tự

Giả sử bảng chữ cái có \(q\) ký tự, trong đó có một nhóm \(S\) gồm \(r\) ký tự. Ta muốn đếm chuỗi độ dài \(n\) có ít nhất một ký tự thuộc \(S\).

Phần bù là chuỗi không dùng bất kỳ ký tự nào trong \(S\). Mỗi vị trí còn \(q-r\) lựa chọn. Vì vậy:

\[
|U|=q^n,\qquad |A^c|=(q-r)^n.
\]

Suy ra:

\[
\boxed{|A|=q^n-(q-r)^n.}
\]

Ví dụ, bảng chữ cái gồm 10 chữ số từ 0 đến 9. Số chuỗi độ dài 5 có ít nhất một chữ số thuộc tập \(\{0,1,2\}\) là:

\[
10^5-7^5.
\]

Công thức giả định các vị trí độc lập và cho phép lặp ký tự. Nếu bài toán cấm lặp hoặc có ràng buộc vị trí đầu, phải điều chỉnh không gian mẫu và phần bù.

## 4. Đếm tập con có ít nhất một phần tử được chọn

Cho tập \(U\) có \(n\) phần tử. Mỗi phần tử có hai trạng thái: được chọn hoặc không được chọn. Vì thế, tổng số tập con là:

\[
2^n.
\]

### 4.1. Tập con không rỗng

Gọi \(A\) là tập các tập con không rỗng của \(U\). Phần bù của \(A\) trong tập tất cả các tập con chỉ có tập rỗng \(\varnothing\).

Do đó:

\[
|A|=2^n-1.
\]

Vậy số tập con không rỗng của tập \(n\) phần tử là:

\[
\boxed{2^n-1.}
\]

Ví dụ, tập có 5 phần tử có:

\[
2^5-1=31
\]

tập con không rỗng.

### 4.2. Tập con chứa ít nhất một phần tử thuộc tập được chỉ định

Cho \(U\) có \(n\) phần tử và \(S\subseteq U\) có \(k\) phần tử. Ta cần đếm số tập con \(X\subseteq U\) sao cho:

\[
X\cap S\ne\varnothing.
\]

Tổng số tập con của \(U\) là \(2^n\).

Phần bù là các tập con \(X\) không chứa bất kỳ phần tử nào của \(S\), nghĩa là:

\[
X\subseteq U\setminus S.
\]

Tập \(U\setminus S\) có \(n-k\) phần tử, nên có \(2^{n-k}\) tập con. Vậy:

\[
\boxed{2^n-2^{n-k}.}
\]

Ví dụ, một nhóm có 8 người, trong đó 3 người được đánh dấu là thành viên của đội hỗ trợ. Số cách chọn một nhóm con bất kỳ có ít nhất một thành viên đội hỗ trợ là:

\[
2^8-2^{8-3}=256-32=224.
\]

Kết quả bao gồm cả nhóm có một thành viên hỗ trợ và nhóm có nhiều thành viên hỗ trợ, đồng thời cho phép chọn nhóm rỗng trong không gian mẫu ban đầu; nhóm rỗng nằm trong phần bù.

### 4.3. Tập con chứa ít nhất một phần tử nhưng có kích thước cố định

Nếu tập con cần chọn có đúng \(m\) phần tử và phải chứa ít nhất một phần tử thuộc \(S\), có thể dùng phần bù theo cùng nguyên lý.

Tổng số tập con kích thước \(m\) là:

\[
\binom{n}{m}.
\]

Số tập con kích thước \(m\) không chứa phần tử nào của \(S\) là:

\[
\binom{n-k}{m}.
\]

Vậy số tập con kích thước \(m\) có ít nhất một phần tử thuộc \(S\) là:

\[
\boxed{\binom{n}{m}-\binom{n-k}{m}.}
\]

Quy ước \(\binom{a}{m}=0\) khi \(m>a\) hoặc \(m<0\) giúp công thức áp dụng nhất quán trong các trường hợp biên.

Ví dụ, từ 10 người có 4 người thuộc nhóm chuyên môn, chọn 3 người sao cho có ít nhất một người thuộc nhóm chuyên môn:

\[
\binom{10}{3}-\binom{6}{3}=120-20=100.
\]

Cách đếm trực tiếp phải xét có 1, 2 hoặc 3 người thuộc nhóm chuyên môn. Phần bù chỉ cần đếm các nhóm gồm toàn người ngoài nhóm chuyên môn.

## 5. Đếm hàm có ít nhất một giá trị được sử dụng

Phương pháp phần bù cũng rất hữu ích khi đếm hàm giữa hai tập hữu hạn.

Cho tập nguồn \(X\) có \(m\) phần tử và tập đích \(Y\) có \(q\) phần tử. Mỗi phần tử của \(X\) có \(q\) lựa chọn ảnh. Theo quy tắc nhân, tổng số hàm \(f:X\to Y\) là:

\[
q^m.
\]

### 5.1. Hàm nhận một giá trị đích cụ thể ít nhất một lần

Chọn một phần tử \(y_0\in Y\). Gọi \(A\) là tập hàm có ít nhất một \(x\in X\) sao cho \(f(x)=y_0\).

Phần bù là các hàm không bao giờ nhận giá trị \(y_0\). Khi đó, mỗi phần tử của \(X\) chỉ có \(q-1\) lựa chọn ảnh, nên số hàm trong phần bù là:

\[
(q-1)^m.
\]

Vì vậy:

\[
\boxed{|A|=q^m-(q-1)^m.}
\]

Ví dụ, số hàm từ tập 4 phần tử vào tập 3 phần tử mà có ít nhất một phần tử nguồn được ánh xạ đến giá trị đích \(y_0\) là:

\[
3^4-2^4=81-16=65.
\]

### 5.2. Hàm không toàn ánh

Một hàm \(f:X\to Y\) là **toàn ánh** nếu mọi phần tử của \(Y\) đều là ảnh của ít nhất một phần tử trong \(X\).

Do đó, hàm không toàn ánh là hàm bỏ sót ít nhất một giá trị đích. Gọi \(A\) là tập các hàm không toàn ánh. Phần bù của \(A\) là tập hàm toàn ánh.

Công thức:

\[
|A|=q^m-|\{\text{hàm toàn ánh }X\to Y\}|.
\]

Tuy nhiên, số hàm toàn ánh thường không thể đếm bằng một phép nhân đơn giản. Nếu muốn đếm hàm không toàn ánh, ta có thể cần nguyên lý bao hàm – loại trừ để xử lý việc bỏ sót một hoặc nhiều giá trị đích.

Điểm rút ra: **dùng phần bù không tự động làm bài toán dễ hơn**. Nó chỉ chuyển bài toán sang phần còn lại; cần kiểm tra phần còn lại có dễ đếm hay không.

## 6. Đếm đồ thị có ít nhất một cạnh

Một đồ thị đơn vô hướng trên \(n\) đỉnh có thể có hoặc không có mỗi cạnh giữa hai đỉnh phân biệt. Số cặp đỉnh là:

\[
\binom{n}{2}.
\]

Mỗi cặp có hai lựa chọn độc lập, nên số đồ thị đơn vô hướng có nhãn trên \(n\) đỉnh là:

\[
2^{\binom{n}{2}}.
\]

### 6.1. Đồ thị có ít nhất một cạnh

Gọi \(A\) là tập đồ thị có ít nhất một cạnh. Phần bù chỉ gồm đồ thị không có cạnh nào, còn gọi là đồ thị rỗng. Với tập đỉnh cố định và có nhãn, chỉ có đúng một đồ thị rỗng.

Vì vậy:

\[
\boxed{|A|=2^{\binom{n}{2}}-1.}
\]

Ví dụ với \(n=4\), có \(\binom42=6\) cặp đỉnh, tổng cộng \(2^6=64\) đồ thị. Có 63 đồ thị chứa ít nhất một cạnh.

### 6.2. Đồ thị có ít nhất một cạnh nối với đỉnh được chỉ định

Chọn một đỉnh \(v\). Có \(n-1\) cạnh tiềm năng nối \(v\) với các đỉnh còn lại.

Ta muốn đếm số đồ thị có ít nhất một cạnh kề với \(v\), tức \(v\) không bị cô lập.

Tổng số đồ thị là:

\[
2^{\binom n2}.
\]

Phần bù là đồ thị trong đó \(v\) cô lập. Khi bỏ các cạnh kề với \(v\), chỉ còn các cạnh giữa \(n-1\) đỉnh khác, có:

\[
2^{\binom{n-1}{2}}
\]

cách chọn.

Vậy số đồ thị mà \(v\) không cô lập là:

\[
\boxed{
2^{\binom n2}-2^{\binom{n-1}{2}}.
}
\]

Đây là ví dụ cho thấy phần bù có thể đơn giản hơn việc đếm trực tiếp các đồ thị theo số cạnh kề với \(v\).

## 7. Khi phần bù gồm nhiều trường hợp cấm

Có những bài toán yêu cầu đối tượng thỏa nhiều điều kiện cùng lúc. Phần bù khi đó thường là hợp của nhiều tập hợp vi phạm.

Giả sử điều kiện hợp lệ là:

- Không vi phạm điều kiện \(P_1\).
- Không vi phạm điều kiện \(P_2\).
- ...
- Không vi phạm điều kiện \(P_k\).

Đặt \(B_i\) là tập các đối tượng vi phạm điều kiện \(P_i\). Tập đối tượng không hợp lệ là:

\[
B_1\cup B_2\cup\cdots\cup B_k.
\]

Số đối tượng hợp lệ là:

\[
\boxed{
|U|-\left|B_1\cup B_2\cup\cdots\cup B_k\right|.
}
\]

Nếu các tập \(B_i\) đôi một rời nhau, số đối tượng vi phạm bằng tổng các lực lượng:

\[
|B_1\cup\cdots\cup B_k|
=|B_1|+\cdots+|B_k|.
\]

Nhưng nếu các trường hợp vi phạm giao nhau, cộng trực tiếp sẽ đếm một đối tượng nhiều lần. Khi đó cần dùng nguyên lý bao hàm – loại trừ.

### 7.1. Hai điều kiện cấm có thể giao nhau

Cho \(U\) là tập các chuỗi độ dài \(n\) trên bảng chữ cái \(\Sigma\), có \(q\) ký tự. Giả sử có hai nhóm ký tự rời nhau:

- \(S_1\) có \(r_1\) ký tự.
- \(S_2\) có \(r_2\) ký tự.

Ta cần đếm chuỗi có ít nhất một ký tự thuộc \(S_1\) và ít nhất một ký tự thuộc \(S_2\).

Đặt:

- \(B_1\): chuỗi không chứa ký tự nào thuộc \(S_1\).
- \(B_2\): chuỗi không chứa ký tự nào thuộc \(S_2\).

Tập chuỗi không hợp lệ là \(B_1\cup B_2\). Theo bao hàm – loại trừ:

\[
|B_1\cup B_2|
=|B_1|+|B_2|-|B_1\cap B_2|.
\]

Ta có:

\[
|B_1|=(q-r_1)^n,
\]

\[
|B_2|=(q-r_2)^n,
\]

và vì hai nhóm ký tự rời nhau:

\[
|B_1\cap B_2|=(q-r_1-r_2)^n.
\]

Số chuỗi hợp lệ là:

\[
\boxed{
q^n-(q-r_1)^n-(q-r_2)^n+(q-r_1-r_2)^n.
}
\]

### 7.2. Ví dụ mật khẩu có ít nhất một chữ hoa và một chữ số

Giả sử một mật khẩu có độ dài \(n\), được tạo từ bảng ký tự gồm:

- 26 chữ cái thường.
- 26 chữ cái hoa.
- 10 chữ số.

Tổng cộng \(q=62\) ký tự. Ta cần đếm chuỗi có ít nhất một chữ hoa và ít nhất một chữ số.

Gọi:

- \(B_1\): không có chữ hoa, số cách là \(36^n\).
- \(B_2\): không có chữ số, số cách là \(52^n\).
- \(B_1\cap B_2\): không có chữ hoa lẫn chữ số, chỉ có chữ thường, số cách là \(26^n\).

Vậy số chuỗi hợp lệ là:

\[
\boxed{62^n-36^n-52^n+26^n.}
\]

Nếu đếm trực tiếp, ta phải phân loại theo số chữ hoa, số chữ số và vị trí của từng loại. Đếm phần bù kết hợp bao hàm – loại trừ giúp tránh việc phân loại dài dòng.

Công thức này giả định mọi ký tự đều có thể xuất hiện ở mọi vị trí và cho phép lặp. Nếu mật khẩu có quy tắc khác, chẳng hạn ký tự đầu không được là chữ số hoặc không cho phép lặp, phải xây dựng lại các số hạng đếm tương ứng.

## 8. Liên hệ giữa phần bù và xác suất

Nếu chọn ngẫu nhiên đều một phần tử từ tập hữu hạn \(U\), xác suất một phần tử thuộc \(A\) là:

\[
P(A)=\frac{|A|}{|U|}.
\]

Vì \(A\) và \(A^c\) phân hoạch \(U\), ta có:

\[
P(A)+P(A^c)=1.
\]

Suy ra:

\[
\boxed{P(A)=1-P(A^c).}
\]

Đây là quy tắc xác suất của biến cố đối.

Ví dụ, chọn ngẫu nhiên một chuỗi nhị phân độ dài \(n\). Xác suất chuỗi có ít nhất một chữ số 1 là:

\[
1-\frac{1}{2^n},
\]

vì chỉ có một chuỗi toàn số 0 trong tổng số \(2^n\) chuỗi.

Xác suất và đếm có quan hệ gần gũi, nhưng cần phân biệt:

- Đếm phần tử: kết quả là số nguyên \(|A|\).
- Xác suất: kết quả là tỷ lệ giữa số trường hợp thuận lợi và tổng số trường hợp khi chọn đều.

Nếu các phần tử không được chọn với xác suất như nhau, không thể lấy số lượng chia tổng số lượng để tính xác suất.

## 9. Quy trình giải bài toán bằng phần bù

Khi gặp một bài toán đếm, có thể sử dụng quy trình sau.

**Bước 1 — Xác định đối tượng.** Viết rõ một đối tượng được tạo thành từ những thành phần nào: chuỗi, tập con, hàm, đồ thị, số nguyên hay cấu hình khác.

**Bước 2 — Xác định không gian mẫu \(U\).** Đếm tổng số đối tượng có thể có mà chưa áp dụng điều kiện cần đếm.

**Bước 3 — Viết điều kiện cần đếm bằng lời và ký hiệu.** Chẳng hạn “có ít nhất một vị trí mang tính chất \(P\)” tương ứng với tồn tại một vị trí thỏa \(P\).

**Bước 4 — Phủ định điều kiện.** Dùng quy tắc phủ định lượng từ và mệnh đề. “Có ít nhất một” chuyển thành “không có”; “tất cả đều” chuyển thành “có ít nhất một phần tử không”.

**Bước 5 — Đánh giá độ khó.** So sánh việc đếm trực tiếp với việc đếm phần bù. Chọn phần có cấu trúc đơn giản hơn.

**Bước 6 — Đếm phần bù.** Dùng quy tắc nhân, quy tắc cộng, tổ hợp hoặc các công cụ phù hợp.

**Bước 7 — Xử lý giao nhau.** Nếu phần không hợp lệ là hợp của nhiều tập và chúng có thể giao nhau, dùng bao hàm – loại trừ hoặc phân hoạch thành các trường hợp rời nhau.

**Bước 8 — Lấy hiệu và kiểm tra.** Tính \(|U|-|A^c|\), kiểm tra kết quả không âm, không vượt \(|U|\), và thử các trường hợp biên.

### 9.1. Cách viết lời giải có thể kiểm chứng

Một lời giải tốt nên nêu đủ bốn nội dung:

1. Không gian mẫu có bao nhiêu phần tử.
2. Phần bù gồm những đối tượng nào.
3. Vì sao công thức đếm phần bù là đúng.
4. Phép trừ cuối cùng cho kết quả cần tìm.

Ví dụ, với chuỗi nhị phân độ dài \(n\) có ít nhất một chữ số 1:

- Không gian mẫu có \(2^n\) chuỗi.
- Chuỗi không có chữ số 1 chỉ có chuỗi toàn 0.
- Phần bù có đúng 1 phần tử.
- Số chuỗi cần tìm là \(2^n-1\).

Lời giải này giải thích được cả mô hình lẫn phép tính, nên dễ kiểm tra hơn một phép trừ không có lý do.

## 10. Khi nào không nên dùng phần bù?

Phần bù là công cụ, không phải lựa chọn bắt buộc cho mọi bài toán.

### 10.1. Phần bù khó đếm hơn tập cần tìm

Nếu phần bù gồm nhiều loại cấu hình phức tạp, còn tập cần tìm có một công thức tổ hợp đơn giản, nên đếm trực tiếp.

Ví dụ, đếm chuỗi nhị phân độ dài \(n\) có đúng \(k\) chữ số 1 có đáp án:

\[
\binom nk.
\]

Phần bù gồm chuỗi có 0, 1, 2, ..., hoặc ít nhất \(k+1\) chữ số 1; tổng các trường hợp này thường phức tạp hơn công thức trực tiếp.

### 10.2. Điều kiện “đúng một” khác với “ít nhất một”

Phủ định của “có đúng một phần tử thỏa \(P\)” là:

- Không có phần tử nào thỏa \(P\), hoặc
- Có ít nhất hai phần tử thỏa \(P\).

Không thể thay phần bù bằng “không có phần tử nào thỏa \(P\)”.

Tương tự:

- Phủ định của “ít nhất hai” là “không hoặc chỉ có một”.
- Phủ định của “tất cả đều thỏa” là “có ít nhất một phần tử không thỏa”.
- Phủ định của “không có phần tử nào thỏa” là “có ít nhất một phần tử thỏa”.

Phải phủ định toàn bộ mệnh đề, không chỉ thay một từ khóa.

### 10.3. Phần bù có nhiều trường hợp chồng lấn

Nếu đếm các trường hợp vi phạm riêng rẽ rồi cộng, một đối tượng vi phạm nhiều điều kiện có thể bị đếm nhiều lần.

Ví dụ, mật khẩu không có chữ hoa và không có chữ số vừa thuộc tập “không có chữ hoa”, vừa thuộc tập “không có chữ số”. Khi cộng hai tập này, các mật khẩu chỉ có chữ thường bị đếm hai lần. Phải trừ phần giao theo nguyên lý bao hàm – loại trừ.

### 10.4. Không gian mẫu không đồng nhất hoặc không đầy đủ

Nếu một cấu hình có thể được biểu diễn bằng nhiều cách, việc đếm các cách biểu diễn có thể không bằng đếm các đối tượng. Cần quyết định đang đếm cấu hình hay cách mô tả cấu hình.

Ví dụ, một nhóm người không có thứ tự. Nếu dùng hoán vị để biểu diễn nhóm, cùng một nhóm có thể được đếm nhiều lần theo các thứ tự khác nhau. Phần bù không sửa được lỗi mô hình hóa ban đầu.

## 11. Những lỗi thường gặp

**Không xác định không gian mẫu.** Phép trừ chỉ có ý nghĩa khi tổng số và số phần bù đếm cùng một loại đối tượng, với cùng ràng buộc.

**Phủ định sai điều kiện.** “Có ít nhất một” phủ định thành “không có”; “tất cả” phủ định thành “có ít nhất một trường hợp không”.

**Nhầm phần bù với một tập con tùy ý.** Phần bù phải gồm toàn bộ phần tử trong \(U\) không thuộc \(A\), không được bỏ sót một loại vi phạm.

**Cộng các trường hợp cấm có giao nhau.** Nếu một đối tượng có thể vi phạm nhiều điều kiện, cộng số lượng từng loại sẽ đếm trùng. Cần trừ giao hoặc phân hoạch thành các trường hợp rời nhau.

**Đếm sai số lựa chọn ở mỗi vị trí.** Với chuỗi trên bảng chữ cái \(q\) ký tự, nếu cấm một ký tự thì mỗi vị trí còn \(q-1\) lựa chọn, nhưng chỉ khi các vị trí độc lập và không có ràng buộc khác.

**Quên điều kiện về lặp.** Công thức \(q^n\) giả định được phép lặp ký tự. Nếu không cho lặp, số chuỗi có thể là \(q(q-1)\cdots(q-n+1)\).

**Quên điều kiện vị trí đầu.** Nếu chuỗi là biểu diễn số có \(n\) chữ số, chữ số đầu không được bằng 0. Không thể dùng \(q^n\) như với chuỗi ký tự thông thường mà không điều chỉnh.

**Trừ nhầm một đối tượng.** Trong bài toán tập con không rỗng hoặc chuỗi có ít nhất một ký tự đặc biệt, phần bù có thể chỉ có đúng một đối tượng. Cần xác định chính xác đối tượng đó.

**Dùng phần bù cho tập vô hạn mà không có lập luận phù hợp.** Không thể áp dụng phép trừ số lượng hữu hạn theo cách thông thường cho các tập vô hạn.

**Không kiểm tra trường hợp biên.** Khi \(n=0\), \(k=0\), \(k=n\) hoặc nhóm ký tự bị cấm rỗng, công thức cần cho kết quả phù hợp với cách định nghĩa bài toán.

## 12. Bài tập tự kiểm tra

**Bài 1 — Chuỗi nhị phân.** Có bao nhiêu chuỗi nhị phân độ dài 8 có ít nhất một chữ số 1?

**Bài 2 — Bảng chữ cái.** Một bảng chữ cái có 12 ký tự. Có bao nhiêu chuỗi độ dài 5 chứa ít nhất một lần ký tự \(x\) được chỉ định?

**Bài 3 — Nhóm ký tự.** Bảng chữ cái có 10 chữ số. Có bao nhiêu chuỗi độ dài 4 có ít nhất một chữ số thuộc tập \(\{0,1,2,3\}\)?

**Bài 4 — Tập con không rỗng.** Một tập có 9 phần tử. Có bao nhiêu tập con không rỗng?

**Bài 5 — Tập con giao với tập được chỉ định.** Tập \(U\) có 10 phần tử, tập \(S\subseteq U\) có 3 phần tử. Có bao nhiêu tập con \(X\subseteq U\) sao cho \(X\cap S\ne\varnothing\)?

**Bài 6 — Chọn nhóm có kích thước cố định.** Trong 12 người có 5 người thuộc nhóm tình nguyện. Có bao nhiêu cách chọn 4 người sao cho có ít nhất một người tình nguyện?

**Bài 7 — Hàm nhận giá trị được chỉ định.** Có bao nhiêu hàm từ tập 5 phần tử vào tập 4 phần tử nhận một giá trị đích \(y_0\) ít nhất một lần?

**Bài 8 — Đồ thị.** Có bao nhiêu đồ thị đơn vô hướng có nhãn trên 5 đỉnh có ít nhất một cạnh?

**Bài 9 — Đỉnh không cô lập.** Trên tập đỉnh cố định gồm 6 đỉnh, có bao nhiêu đồ thị đơn vô hướng trong đó một đỉnh \(v\) được chỉ định không cô lập?

**Bài 10 — Hai nhóm ký tự.** Bảng chữ cái có 20 ký tự, gồm 5 ký tự thuộc nhóm \(A\), 4 ký tự thuộc nhóm \(B\), hai nhóm rời nhau. Có bao nhiêu chuỗi độ dài 3 chứa ít nhất một ký tự nhóm \(A\) và ít nhất một ký tự nhóm \(B\)?

**Bài 11 — Số nguyên không chia hết cho 2.** Trong các số từ 1 đến 100, có bao nhiêu số không chia hết cho 2?

**Bài 12 — Chọn phương pháp.** Với mỗi yêu cầu sau, giải thích nên đếm trực tiếp hay dùng phần bù:
- Chuỗi nhị phân độ dài \(n\) có đúng 3 chữ số 1.
- Chuỗi nhị phân độ dài \(n\) có ít nhất một chữ số 1.
- Tập con có đúng \(k\) phần tử.
- Tập con không rỗng.

**Đáp án gợi ý:**

1. Tổng số chuỗi là \(2^8\), phần bù chỉ có chuỗi toàn 0. Kết quả \(2^8-1=255\).
2. Tổng số chuỗi là \(12^5\), chuỗi không chứa \(x\) có \(11^5\) cách. Kết quả \(12^5-11^5\).
3. Có 10 chữ số, ngoài tập cấm còn 6 chữ số. Kết quả \(10^4-6^4=8704\).
4. \(2^9-1=511\).
5. Tổng số tập con là \(2^{10}\). Tập con không chứa phần tử của \(S\) có \(2^7\) cách. Kết quả \(2^{10}-2^7=896\).
6. Tổng số cách chọn là \(\binom{12}{4}\). Không có tình nguyện viên nghĩa là chọn cả 4 người từ 7 người còn lại. Kết quả \(\binom{12}{4}-\binom74=495-35=460\).
7. Tổng số hàm là \(4^5\). Hàm tránh \(y_0\) có \(3^5\) cách. Kết quả \(4^5-3^5=781\).
8. Có \(\binom52=10\) cặp đỉnh, nên tổng số đồ thị là \(2^{10}\). Trừ đồ thị rỗng, được \(2^{10}-1=1023\).
9. Tổng số đồ thị là \(2^{\binom62}=2^{15}\). Nếu \(v\) cô lập, chỉ còn đồ thị trên 5 đỉnh khác, có \(2^{\binom52}=2^{10}\) cách. Kết quả \(2^{15}-2^{10}=31744\).
10. Dùng bao hàm – loại trừ: \(20^3-15^3-16^3+11^3=8000-3375-4096+1331=1860\).
11. Phần bù là các số chẵn từ 1 đến 100, có 50 số. Kết quả \(100-50=50\).
12. Chuỗi đúng 3 số 1 và tập con đúng \(k\) phần tử nên đếm trực tiếp bằng tổ hợp; chuỗi có ít nhất một số 1 và tập con không rỗng nên phần bù đơn giản hơn.

## 13. Kết luận học tập

Đếm phần bù dựa trên việc chia không gian mẫu hữu hạn thành hai tập rời nhau: đối tượng thỏa điều kiện và đối tượng không thỏa điều kiện. Vì tổng số đối tượng là tổng của hai phần, ta có thể lấy tổng trừ phần bù để tìm kết quả mong muốn.

Phương pháp đặc biệt hiệu quả với các điều kiện “ít nhất một”, khi phần bù chuyển thành “không có phần tử nào”. Những ví dụ điển hình gồm chuỗi có ít nhất một ký tự được chỉ định, tập con không rỗng, hàm nhận một giá trị đích và đồ thị có ít nhất một cạnh.

Khi phần không hợp lệ gồm nhiều điều kiện cấm có thể giao nhau, phải xử lý phần giao bằng nguyên lý bao hàm – loại trừ hoặc phân hoạch các trường hợp để tránh đếm trùng. Trước khi tính, hãy xác định cùng một không gian mẫu, phủ định chính xác điều kiện và kiểm tra xem phần bù có thật sự dễ đếm hơn hay không.
