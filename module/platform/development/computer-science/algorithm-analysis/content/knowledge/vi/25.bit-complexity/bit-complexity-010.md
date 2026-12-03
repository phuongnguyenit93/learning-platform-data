# Vì sao số phép cộng đa thức chưa đủ để kết luận thời gian đa thức

Khi phân tích thuật toán, ta thường đếm số phép cộng, nhân, chia hoặc so sánh số nguyên. Nếu số phép toán là đa thức theo kích thước đầu vào, ta có thể nghĩ rằng thuật toán chạy trong thời gian đa thức. Kết luận đó chỉ đúng khi chi phí mỗi phép toán được chặn phù hợp.

Với số nguyên có độ dài tùy ý, một phép cộng hay nhân không nhất thiết tốn thời gian hằng số. Chi phí phụ thuộc số bit của các toán hạng. Hơn nữa, trong quá trình tính toán, số nguyên có thể dài lên rất nhanh dù số phép toán ít.

Vì vậy, cần phân biệt **số phép toán số học** với **độ phức tạp bit**. Một thuật toán chỉ được gọi là đa thức theo mô hình bit khi tổng số thao tác trên bit, kể cả chi phí đọc đầu vào và ghi đầu ra, bị chặn bởi một đa thức theo tổng số bit đầu vào.

## 1. Kích thước đầu vào là số bit, không phải giá trị số

Giả sử đầu vào là số nguyên dương \(N\). Nếu \(N\) được biểu diễn ở hệ nhị phân, độ dài biểu diễn là:

\[
\ell(N)=\lfloor\log_2 N\rfloor+1
\]

Ví dụ:

| Giá trị \(N\) | Biểu diễn nhị phân | Số bit |
|---:|---|---:|
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 15 | 1111 | 4 |
| 16 | 10000 | 5 |
| 1.000.000 | 11110100001001000000 | 20 |

Một số có giá trị gần một triệu chỉ cần 20 bit. Tổng quát, số có \(m\) bit có thể lớn đến gần \(2^m\).

Do đó:

- Thời gian \(O(N)\) là tuyến tính theo giá trị số \(N\).
- Nếu đầu vào mã hóa \(N\) bằng nhị phân, thời gian đó có thể là \(O(2^m)\) theo số bit \(m=\ell(N)\).

Khi phân tích tính đa thức, biến kích thước phải là độ dài mã hóa đầu vào, không phải giá trị của số nguyên được mã hóa.

## 2. Chi phí bit của các phép toán số nguyên

Gọi \(b\) là số bit của một số nguyên. Trong mô hình bit thông thường, mỗi bit được xử lý bằng một số thao tác cơ bản bị chặn bởi hằng số.

### Cộng và trừ

Cộng hai số có tối đa \(b\) bit cần đi qua các vị trí bit để xử lý bit nhớ. Chi phí là:

\[
T_{\text{add}}(b)=O(b)
\]

Kết quả có thể cần thêm một bit so với toán hạng lớn nhất. Ví dụ, tổng của hai số \(b\)-bit có thể cần \(b+1\) bit.

### So sánh

So sánh hai số nguyên cần xác định bit có ý nghĩa cao nhất khác nhau, nên chi phí worst-case là:

\[
T_{\text{compare}}(b)=O(b)
\]

### Nhân

Với phép nhân phổ thông kiểu nhân từng chữ số nhị phân, hai số \(b\)-bit cần:

\[
T_{\text{multiply}}(b)=O(b^2)
\]

Có các thuật toán nhân nhanh hơn, nhưng chi phí vẫn phụ thuộc độ dài toán hạng. Không thể mặc định phép nhân hai số nguyên tùy ý luôn là \(O(1)\).

### Chia và modulo

Phép chia dài cổ điển có chi phí đa thức theo số bit, thường được chặn thô bởi:

\[
T_{\text{divide}}(b)=O(b^2)
\]

Phép modulo thường được thực hiện cùng phép chia và cũng có chi phí phụ thuộc độ dài bit.

### Tóm tắt

| Phép toán trên số nguyên \(b\)-bit | Chi phí bit điển hình |
|---|---:|
| Đọc hoặc ghi số | \(\Theta(b)\) |
| So sánh | \(O(b)\) |
| Cộng / trừ | \(O(b)\) |
| Nhân phổ thông | \(O(b^2)\) |
| Chia / modulo cổ điển | \(O(b^2)\) |

Các cận này dùng cho số nguyên độ dài tùy ý. Nếu toán hạng luôn vừa một từ máy có độ rộng cố định, phần cứng có thể thực hiện phép toán trong thời gian hằng số theo mô hình word-RAM; nhưng điều đó không còn đúng khi số nguyên vượt quá độ rộng từ.

## 3. Vì sao số phép toán đa thức vẫn có thể tốn thời gian siêu đa thức?

Giả sử thuật toán thực hiện \(q(n)\) phép toán số học, trong đó \(q(n)\) là đa thức theo kích thước đầu vào \(n\).

Nếu độ dài mọi toán hạng luôn bị chặn bởi một đa thức \(B(n)\), và mỗi phép toán có chi phí đa thức theo \(B(n)\), thì tổng thời gian bit cũng là đa thức.

Nhưng nếu độ dài toán hạng tăng theo hàm mũ, số phép toán ít không bảo đảm thời gian bit nhỏ.

### Ví dụ: bình phương lặp lại

Bắt đầu với:

\[
x_0=2
\]

và lặp \(n\) lần:

\[
x_{i+1}=x_i^2
\]

Ta có:

\[
x_0=2=2^{1}
\]

\[
x_1=4=2^{2}
\]

\[
x_2=16=2^{4}
\]

\[
x_3=256=2^{8}
\]

Tổng quát:

\[
x_i=2^{2^i}
\]

Độ dài nhị phân của \(x_i\) là:

\[
\ell(x_i)=2^i+1
\]

Sau \(n\) lần bình phương:

\[
\ell(x_n)=2^n+1
\]

Thuật toán chỉ thực hiện \(n\) phép nhân, tức số phép toán là tuyến tính theo \(n\). Tuy nhiên, kết quả cuối có \(\Theta(2^n)\) bit. Chỉ riêng việc ghi kết quả ra cũng cần:

\[
\Omega(2^n)
\]

thao tác bit.

Vì vậy, thuật toán không chạy trong thời gian đa thức theo \(n\), dù số phép nhân là \(O(n)\). Đây là ví dụ rõ ràng cho thấy phải theo dõi kích thước toán hạng và đầu ra.

## 4. Ví dụ: số vòng lặp phụ thuộc giá trị N

Xét bài toán tính:

\[
S=1+2+\cdots+N
\]

Một cách cài đặt là:

~~~text
S = 0
for i = 1 to N:
    S = S + i
~~~

Thuật toán thực hiện \(N\) phép cộng. Nếu \(N\) có \(m\) bit, ta có thể có:

\[
N=\Theta(2^m)
\]

Số phép cộng vì thế có thể là hàm mũ theo độ dài đầu vào.

Trong khi đó, dùng công thức:

\[
S=\frac{N(N+1)}2
\]

chỉ cần một số hằng phép toán số học. Các số trung gian có \(O(m)\) bit; với phép nhân phổ thông, chi phí bit là \(O(m^2)\), cộng thêm chi phí chia và xử lý đầu ra vẫn là đa thức.

Hai thuật toán giải cùng một bài toán nhưng khác nhau rất lớn khi đo theo số bit đầu vào.

Điều này cũng giải thích vì sao thời gian \(O(N)\) theo giá trị \(N\) không nhất thiết là thời gian đa thức theo đầu vào được mã hóa nhị phân.

## 5. Mô hình chi phí bit tổng quát

Gọi thuật toán thực hiện \(q\) phép toán số học. Ở phép toán thứ \(i\), độ dài các toán hạng là \(b_i\) và \(c_i\).

Chi phí bit tổng quát có dạng:

\[
T_{\text{bit}}
=\sum_{i=1}^{q}
C_{\text{op}_i}(b_i,c_i)
\]

Trong đó \(C_{\text{op}_i}\) là chi phí bit của loại phép toán tương ứng.

Ví dụ, nếu chỉ có phép cộng và độ dài toán hạng lớn nhất là \(B(n)\), ta có cận:

\[
T_{\text{bit}}=O(q(n)\cdot B(n))
\]

Nếu có phép nhân phổ thông:

\[
T_{\text{bit}}=O(q(n)\cdot B(n)^2)
\]

Đây là các cận thô khi mọi phép toán có thể xử lý toán hạng dài gần \(B(n)\). Nếu kích thước toán hạng thay đổi theo vòng lặp, nên cộng chi phí từng bước thay vì nhân số phép toán với một kích thước trung bình không được chứng minh.

### Điều kiện đủ để suy ra thời gian đa thức

Giả sử:

- Số phép toán \(q(n)\) bị chặn bởi một đa thức.
- Độ dài mọi toán hạng trong suốt quá trình tính toán bị chặn bởi một đa thức.
- Chi phí bit của mỗi phép toán là đa thức theo độ dài toán hạng.
- Đầu ra có độ dài đa thức.

Khi đó tổng thời gian bit là đa thức theo kích thước đầu vào.

Nếu không chứng minh được giới hạn độ dài toán hạng, chỉ đếm số phép cộng hoặc nhân là chưa đủ.

## 6. Phép cộng lặp lại có thể làm số bit tăng đến đâu?

Cộng hai số \(b\)-bit tạo ra kết quả nhiều nhất \(b+1\) bit. Nếu thuật toán cộng dồn \(n\) số nguyên, mỗi số có tối đa \(b\) bit và cùng dấu, tổng có thể cần thêm khoảng:

\[
\lceil\log_2 n\rceil
\]

bit so với độ dài mỗi số.

Do đó, độ dài tổng bị chặn bởi:

\[
B=O(b+\log n)
\]

Nếu có \(n\) phép cộng, mỗi phép có chi phí \(O(B)\), tổng là:

\[
O(n(b+\log n))
\]

Nếu \(b\) và \(n\) đều đa thức theo độ dài đầu vào, tổng thời gian bit là đa thức.

Ví dụ này cho thấy phép cộng lặp lại không tự động gây tăng trưởng hàm mũ. Vấn đề nằm ở cách độ dài toán hạng phát triển trong thuật toán cụ thể.

### Cộng dồn các số không âm

Nếu mỗi số đầu vào có tối đa \(b\) bit và có \(n\) số không âm, tổng lớn nhất nhỏ hơn:

\[
n\cdot2^b
\]

Độ dài tổng không vượt quá:

\[
b+\lceil\log_2 n\rceil
\]

Đây là cận giúp chứng minh chi phí cộng dồn là đa thức.

## 7. Nhân lặp lại và độ dài kết quả

Nhân có thể làm độ dài số tăng nhanh hơn cộng.

Nếu \(x\) có \(b_x\) bit và \(y\) có \(b_y\) bit, tích có độ dài tối đa xấp xỉ:

\[
\ell(xy)\leq b_x+b_y
\]

Khi nhân hai số có độ dài tương đương \(b\), kết quả có thể cần gần \(2b\) bit.

Nếu thuật toán nhân liên tục các số có độ dài tăng theo từng bước, phải theo dõi tổng độ dài chứ không chỉ số lần nhân.

### Ví dụ: giai thừa

\[
n!=1\cdot2\cdot3\cdots n
\]

Độ dài nhị phân của \(n!\) là:

\[
\ell(n!)=\Theta(n\log n)
\]

theo công thức Stirling. Tính giai thừa bằng \(n-1\) phép nhân có số toán hạng tăng dần. Dù có \(O(n)\) phép nhân, các phép nhân xử lý số có độ dài tăng lên đến \(O(n\log n)\) bit.

Với phép nhân phổ thông, một cận trên thô cho tổng chi phí là đa thức, chẳng hạn:

\[
O(n(n\log n)^2)
\]

Cận này không tối ưu nhưng là đa thức theo \(n\). Nếu đầu vào thực sự là một danh sách gồm \(n\) phần tử, kích thước đầu vào ít nhất \(\Omega(n)\), nên cận này cũng đa thức theo độ dài đầu vào. Ngược lại, nếu đầu vào chỉ là số nguyên \(n\) được mã hóa nhị phân, thì \(n\) có thể lớn gần \(2^{\ell(n)}\). Khi đó đầu ra giai thừa có \(\Theta(n\log n)\) bit, nên riêng việc ghi kết quả đã không đa thức theo \(\ell(n)\).

Điểm quan trọng là phải xác định đầu vào thực tế là gì: một danh sách \(n\) phần tử, hay chỉ một số nguyên \(n\) mô tả số phần tử cần tạo.

## 8. Số mũ và đầu ra có thể quá lớn

Xét bài toán tính \(a^e\), với \(a\geq2\) và số mũ \(e\) được mã hóa nhị phân.

Lũy thừa nhanh dùng bình phương và nhân theo các bit của \(e\), nên thực hiện \(O(\log e)\) phép nhân.

Tuy nhiên, kết quả có độ dài xấp xỉ:

\[
\ell(a^e)=\Theta(e\log a)
\]

Nếu \(e\) có \(m\) bit, \(e\) có thể lớn gần \(2^m\). Khi đó đầu ra có thể cần \(\Theta(2^m)\) bit.

Vì thuật toán phải ghi toàn bộ đầu ra, không có thuật toán nào xuất biểu diễn nhị phân tường minh của \(a^e\) trong thời gian đa thức theo \(m\) cho mọi \(e\) như vậy.

Lũy thừa nhanh vẫn dùng số phép nhân rất ít, nhưng số bit của kết quả có thể quá lớn. Nếu bài toán chỉ yêu cầu \(a^e\bmod M\), tình hình khác: ta có thể giữ mọi giá trị trung gian trong phạm vi modulo \(M\), nên độ dài toán hạng bị chặn bởi \(O(\log M)\).

Đây là khác biệt quan trọng giữa:

- Tính toàn bộ số \(a^e\).
- Chỉ tính phần dư \(a^e\bmod M\).

Hai bài toán có thể dùng cùng ý tưởng lũy thừa nhanh nhưng có độ phức tạp bit rất khác nhau.

## 9. Thuật toán giả đa thức

Một thuật toán có thời gian đa thức theo giá trị số của tham số nhưng không đa thức theo độ dài mã hóa nhị phân được gọi là **giả đa thức** (*pseudo-polynomial*).

Ví dụ, quy hoạch động subset sum có thời gian:

\[
O(nT)
\]

và bộ nhớ \(O(T)\), với \(T\) là tổng mục tiêu.

Nếu \(T\) có giá trị nhỏ so với \(n\), thuật toán rất hữu ích. Nhưng nếu \(T\) được mã hóa bằng \(m\) bit, nó có thể lớn gần \(2^m\). Khi đó:

\[
O(nT)=O(n2^m)
\]

là hàm mũ theo độ dài biểu diễn của \(T\).

### Phân biệt đa thức và giả đa thức

| Thời gian | Ý nghĩa khi tham số \(T\) được mã hóa nhị phân |
|---|---|
| \(O(nT)\) | Giả đa thức |
| \(O(n\log T)\) | Đa thức theo độ dài bit của \(T\) |
| \(O(nT^2)\) | Vẫn giả đa thức |
| \(O(n^2(\log T)^3)\) | Đa thức theo kích thước bit |

Thuật toán giả đa thức có thể rất hiệu quả khi giá trị số nhỏ, nhưng không tự động chứng minh bài toán có thuật toán đa thức theo kích thước đầu vào.

## 10. Ví dụ: thuật toán Euclid tìm ước chung lớn nhất

Thuật toán Euclid tính:

\[
\gcd(a,b)
\]

bằng cách lặp:

\[
\gcd(a,b)=\gcd(b,a\bmod b)
\]

Số vòng lặp của thuật toán bị chặn bởi \(O(B)\), với \(B\) là số bit lớn nhất của hai đầu vào. Lý do là các số dư giảm nhanh; trường hợp số bước lớn liên quan đến các số Fibonacci liên tiếp.

Nếu dùng phép chia dài cổ điển, mỗi phép chia trên các số có tối đa \(B\) bit có thể tốn \(O(B^2)\) thao tác bit. Một cận thô cho tổng chi phí là:

\[
O(B^3)
\]

Đây là cận đa thức theo kích thước bit của đầu vào. Các thuật toán số học nhanh hơn có thể cải thiện cận, nhưng điểm chính là không thể chỉ nói “Euclid chạy \(O(B)\) vòng” rồi kết luận thời gian bit là \(O(B)\). Mỗi phép modulo có chi phí riêng.

## 11. Mô hình unit-cost và mô hình bit

Hai mô hình phổ biến có cách tính chi phí khác nhau.

### Unit-cost arithmetic

Trong mô hình unit-cost, các phép cộng, nhân, chia trên số nguyên được tính là một thao tác có chi phí \(O(1)\), bất kể số bit của toán hạng.

Mô hình này hữu ích cho một số phân tích trừu tượng, nhưng có thể đánh giá thấp chi phí khi số nguyên có độ dài tùy ý.

### Mô hình bit

Trong mô hình bit, thuật toán được tính theo số thao tác trên bit. Chi phí cộng, nhân, chia, so sánh và ghi kết quả phụ thuộc độ dài biểu diễn.

Mô hình này phù hợp khi:

- Đầu vào là số nguyên lớn.
- Các giá trị trung gian có thể tăng mạnh.
- Cần phân tích thuật toán số học chính xác.
- Đầu ra có thể lớn hơn nhiều so với đầu vào.

### Word-RAM

Trong mô hình word-RAM, một từ máy có \(w\) bit và một số phép toán trên từ được tính là \(O(1)\). Nếu số nguyên có nhiều hơn \(w\) bit, nó cần nhiều từ và phép toán phải được chia thành các thao tác trên từ.

Khi dùng mô hình này, cần nêu rõ \(w\) phụ thuộc kích thước đầu vào ra sao. Thông thường, chọn \(w=\Theta(\log n)\) giúp một từ chứa được chỉ số hoặc địa chỉ của cấu trúc có kích thước đa thức theo \(n\).

## 12. Khi nào đếm số phép toán là đủ?

Đếm số phép toán số học có thể đủ nếu ta chứng minh thêm giới hạn kích thước toán hạng.

Giả sử thuật toán:

- Thực hiện \(q(n)\) phép toán, với \(q(n)\) là đa thức.
- Mọi số nguyên trung gian có không quá \(B(n)\) bit.
- \(B(n)\) là đa thức theo kích thước đầu vào.
- Mỗi phép toán có chi phí đa thức theo \(B(n)\).

Khi đó:

\[
T_{\text{bit}}(n)
\leq q(n)\cdot\operatorname{poly}(B(n))
\]

là một đa thức.

Ngược lại, nếu số phép toán là đa thức nhưng \(B(n)\) có thể là hàm mũ, tổng thời gian bit có thể không đa thức.

### Checklist khi phân tích

1. Kích thước đầu vào đo bằng số bit hay giá trị số?
2. Mỗi số nguyên có độ dài bao nhiêu bit?
3. Độ dài toán hạng thay đổi thế nào qua từng vòng lặp?
4. Phép cộng, nhân, chia và modulo có chi phí bao nhiêu?
5. Có số mũ hoặc tích lũy khiến kết quả tăng nhanh không?
6. Đầu ra cần ghi bao nhiêu bit?
7. Có thể dùng modulo hoặc biểu diễn nén để tránh tạo số quá lớn không?
8. Thuật toán có phải giả đa thức không?
9. Mô hình unit-cost, bit hay word-RAM phù hợp với mục tiêu phân tích?
10. Cận thời gian cuối cùng có đa thức theo tổng số bit đầu vào không?

## 13. Những lỗi thường gặp

**Đếm phép cộng rồi kết luận thời gian đa thức.** Phải tính số bit mà mỗi phép cộng xử lý.

**Dùng giá trị số làm kích thước đầu vào.** Một số có \(m\) bit có thể lớn gần \(2^m\).

**Bỏ qua tăng trưởng của số trung gian.** Một số phép nhân lặp lại có thể tạo số có độ dài hàm mũ.

**Bỏ qua chi phí ghi đầu ra.** Nếu kết quả có \(2^n\) bit, riêng việc xuất kết quả đã cần thời gian hàm mũ.

**Coi phép nhân số nguyên tùy ý là \(O(1)\).** Chỉ hợp lý khi mô hình và độ rộng từ máy cho phép.

**Nhầm thuật toán giả đa thức với thuật toán đa thức.** \(O(nT)\) không đa thức theo số bit của \(T\) nếu \(T\) có thể lớn gần \(2^{\ell(T)}\).

**Không tính chi phí modulo hoặc chia.** Số vòng lặp ít không có nghĩa mỗi vòng rẻ.

**Không phân biệt tính toàn bộ số với tính modulo.** Giữ giá trị trong một miền modulo có thể chặn độ dài trung gian.

**Bỏ qua tràn số ở kiểu cố định.** Nếu dùng số nguyên 32-bit hoặc 64-bit, cần bảo đảm kết quả nằm trong miền biểu diễn hoặc dùng kiểu số lớn.

**Dùng mô hình unit-cost mà không nêu giả định.** Kết luận có thể không phản ánh chi phí bit thực tế.

## 14. Tự kiểm tra

**Câu 1.** Nếu \(N\) được mã hóa bằng \(m\) bit, giá trị của \(N\) có thể lớn đến cỡ nào?

**Gợi ý:** Gần \(2^m\).

**Câu 2.** Chi phí bit điển hình của phép cộng hai số \(b\)-bit là bao nhiêu?

**Gợi ý:** \(O(b)\).

**Câu 3.** Vì sao \(n\) lần bình phương liên tiếp có thể tạo đầu ra dài hàm mũ?

**Gợi ý:** Với \(x_0=2\) và \(x_{i+1}=x_i^2\), ta có \(x_i=2^{2^i}\), nên độ dài bit là \(2^i+1\).

**Câu 4.** Vì sao thuật toán lặp \(N\) lần có thể không đa thức theo kích thước đầu vào?

**Gợi ý:** Nếu \(N\) được mã hóa bằng \(m\) bit thì \(N\) có thể gần \(2^m\); số vòng lặp khi đó là hàm mũ theo \(m\).

**Câu 5.** Thời gian \(O(nT)\) của subset sum DP là đa thức hay giả đa thức khi \(T\) được mã hóa nhị phân?

**Gợi ý:** Giả đa thức, vì \(T\) có thể lớn gần \(2^{\ell(T)}\).

**Câu 6.** Vì sao lũy thừa nhanh tính \(a^e\) vẫn có thể cần thời gian hàm mũ theo số bit của \(e\)?

**Gợi ý:** Số phép nhân chỉ \(O(\log e)\), nhưng đầu ra có \(\Theta(e\log a)\) bit và phải được ghi ra.

**Câu 7.** Muốn suy ra thời gian bit đa thức từ số phép toán đa thức, cần chứng minh thêm điều gì?

**Gợi ý:** Độ dài mọi toán hạng và đầu ra phải bị chặn bởi một đa thức theo kích thước đầu vào.

**Câu 8.** Tại sao tính \(a^e\bmod M\) có thể dễ hơn tính toàn bộ \(a^e\)?

**Gợi ý:** Các giá trị trung gian được rút gọn modulo \(M\), nên độ dài bit bị chặn bởi \(O(\log M)\).

