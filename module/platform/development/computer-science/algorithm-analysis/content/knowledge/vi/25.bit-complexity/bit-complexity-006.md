# Thuật toán Euclid: số vòng lặp khác với tổng chi phí bit

Thuật toán Euclid tìm ước chung lớn nhất (GCD) bằng phép chia có dư:

\[
\gcd(a,b)=\gcd(b,a\bmod b)
\]

Nếu chỉ đếm số vòng lặp, thuật toán cần \(O(\log b)\) phép chia khi \(a\ge b>0\). Nhưng với số nguyên lớn biểu diễn nhị phân, một phép chia có dư không phải thao tác miễn phí: nó phải xử lý các bit của số bị chia và số chia. Vì vậy, số vòng lặp và tổng số phép toán bit là hai thước đo khác nhau.

Với hai đầu vào có nhiều nhất B bit, Euclid cổ điển có \(O(B)\) lần chia. Khi dùng phép chia nhị phân cơ bản và cộng chi phí theo độ dài toán hạng ở từng bước, tổng chi phí bit là \(O(B^2)\). Nếu coi mỗi phép chia số nguyên lớn là O(1), ta đang dùng mô hình chi phí đơn vị cho số nguyên tùy ý; mô hình đó che khuất chi phí xử lý biểu diễn.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Độ phức tạp bit** và dùng Euclid để chuyển từ số thao tác cấp cao sang chi phí trên biểu diễn nhị phân.

Sau bài học, bạn có thể:

- Mô tả thuật toán Euclid và chứng minh bất biến GCD.
- Chứng minh số lần chia có dư là \(O(\log b)\) bằng lập luận Fibonacci.
- Phân biệt số vòng lặp, số phép chia và số phép toán bit.
- Phân tích chi phí phép chia theo độ dài bit của hai toán hạng.
- Giải thích cận \(O(B^2)\) của Euclid cổ điển với phép chia cơ bản.
- So sánh mô hình RAM chi phí đơn vị với mô hình bit.
- Đánh giá bộ nhớ, Euclid mở rộng, GCD nhị phân và GCD nhanh.
- Thiết kế benchmark phân biệt số vòng lặp với thời gian thực tế.

## 1. Đầu vào nhị phân và độ dài bit

Một số nguyên không âm x được biểu diễn bằng chuỗi bit. Độ dài biểu diễn:

\[
\ell(x)=
\begin{cases}
1,&x=0\\
\lfloor\log_2 x\rfloor+1,&x>0
\end{cases}
\]

Với hai đầu vào a và b, đặt:

\[
B=\max(\ell(|a|),\ell(|b|))
\]

B là độ dài bit lớn nhất của một toán hạng; tổng độ dài đầu vào không vượt quá \(2B\).

### 1.1. Giá trị số khác độ dài biểu diễn

Số 1.000.000 có giá trị lớn nhưng chỉ cần khoảng 20 bit để biểu diễn nhị phân. Một số có 1.000 bit có thể có giá trị cỡ \(2^{1000}\).

Độ phức tạp thuật toán thường được đo theo độ dài biểu diễn, không phải trực tiếp theo giá trị số. Một thuật toán O(a) có thể là thời gian mũ theo số bit của a, vì \(a\) có thể lớn theo hàm mũ của \(\ell(a)\).

Đối với GCD, số vòng lặp phụ thuộc logarit giá trị nhỏ hơn, tức phụ thuộc tuyến tính vào số bit của nó.

### 1.2. Độ dài toán hạng giảm qua các bước

Ở mỗi bước, cặp \((a,b)\) được thay bằng \((b,r)\), với:

\[
r=a\bmod b,\qquad 0\leq r<b
\]

Do đó:

\[
\ell(r)\leq\ell(b)
\]

Toán hạng lớn của bước tiếp theo chính là b của bước hiện tại. Độ dài các toán hạng không tăng và cuối cùng giảm về 0. Tính chất này sẽ giúp cộng chi phí các phép chia chính xác hơn.

### 1.3. Số âm và trường hợp zero

GCD thường được định nghĩa không âm:

\[
\gcd(a,b)=\gcd(|a|,|b|)
\]

Vì vậy có thể lấy trị tuyệt đối trước khi chạy thuật toán. Nếu b = 0, trả về |a|. Trường hợp \(\gcd(0,0)\) cần theo quy ước của ứng dụng hoặc thư viện; nhiều thư viện trả về 0.

## 2. Thuật toán Euclid và tính đúng đắn

Mã giả:

    function gcd(a, b):
        a = abs(a)
        b = abs(b)

        while b != 0:
            r = a mod b
            a = b
            b = r

        return a

Nếu b dương, phép chia có dư cho:

\[
a=qb+r,\qquad 0\leq r<b
\]

### 2.1. Ví dụ

Tính \(\gcd(1071,462)\):

| Bước | Phép chia | Số dư |
|---:|---|---:|
| 1 | \(1071=2\cdot462+147\) | 147 |
| 2 | \(462=3\cdot147+21\) | 21 |
| 3 | \(147=7\cdot21+0\) | 0 |

Khi số dư bằng 0, số chia cuối cùng là GCD:

\[
\gcd(1071,462)=21
\]

### 2.2. Bất biến GCD

Từ:

\[
a=qb+r
\]

nếu d chia hết cả a và b thì d cũng chia hết r = a − qb. Ngược lại, nếu d chia hết cả b và r thì d cũng chia hết a = qb + r.

Vì vậy hai cặp có cùng tập ước chung:

\[
\boxed{\gcd(a,b)=\gcd(b,a\bmod b)}
\]

Đây là bất biến của vòng lặp.

### 2.3. Thuật toán dừng và trả kết quả đúng

Mỗi số dư thỏa \(0\le r<b\), nên số thứ hai giảm nghiêm ngặt nếu còn dương. Thuật toán phải dừng.

Khi dừng, b = 0 và \(\gcd(a,0)=|a|\). Theo bất biến, GCD của cặp cuối bằng GCD của cặp ban đầu. Do a đã được chuẩn hóa không âm, giá trị trả về là kết quả đúng.

## 3. Số lần chia có dư: lập luận Fibonacci

Bắt đầu với a ≥ b > 0. Mỗi bước tạo:

\[
(a_{i+1},b_{i+1})=(b_i,a_i\bmod b_i)
\]

Số vòng lặp là số phép chia có dư cho đến khi số dư bằng 0.

### 3.1. Trường hợp chậm nhất

Thuật toán tiến triển chậm khi thương thường bằng 1. Khi đó:

\[
a_i=b_i+r_i
\]

và cặp kế tiếp là \((b_i,r_i)\). Các cặp Fibonacci liên tiếp tạo ra chuỗi số dư giảm chậm nhất theo bậc.

Dãy Fibonacci:

\[
F_0=0,\quad F_1=1,\quad F_{k+1}=F_k+F_{k-1}
\]

Ví dụ chuỗi:

\[
55,34,21,13,8,5,3,2,1,0
\]

### 3.2. Suy ra số bước

Nếu thuật toán thực hiện k phép chia trước khi dừng, trường hợp chậm nhất cần số nhỏ hơn ban đầu ít nhất bằng một số Fibonacci có chỉ số tỷ lệ với k. Với quy ước \(F_1=F_2=1\), ta có thể viết:

\[
b\geq F_{k+1}
\]

Mặt khác:

\[
F_k=\Theta(\varphi^k),\qquad
\varphi=\frac{1+\sqrt5}{2}
\]

Suy ra:

\[
k=O(\log b)
\]

Các cặp Fibonacci liên tiếp cũng cho thấy cận này đạt được theo bậc trong trường hợp xấu nhất:

\[
\boxed{k=\Theta(\log b)}
\]

Nếu b có B bit thì \(b<2^B\), do đó:

\[
\boxed{k=O(B)}
\]

Số lần chia tăng tuyến tính theo độ dài bit, dù giá trị số có thể rất lớn.

### 3.3. Ví dụ Fibonacci

Với \(\gcd(55,34)\):

\[
\begin{aligned}
55&=1\cdot34+21\\
34&=1\cdot21+13\\
21&=1\cdot13+8\\
13&=1\cdot8+5\\
8&=1\cdot5+3\\
5&=1\cdot3+2\\
3&=1\cdot2+1\\
2&=2\cdot1+0
\end{aligned}
\]

Có tám phép chia. Đây là nhóm đầu vào làm số bước gần tối đa so với độ dài bit.

## 4. Số vòng lặp không phải tổng chi phí bit

Trong mỗi vòng có phép chia:

\[
r=a\bmod b
\]

Với số nguyên lớn, phép chia xử lý nhiều bit. Một phép chia hai số 1.000 bit không có cùng chi phí với phép chia hai số 32 bit trong mô hình bit.

| Thước đo | Đang đếm | Euclid |
|---|---|---|
| Số vòng lặp | Số lần cập nhật cặp | \(O(B)\) |
| Số phép chia số nguyên | Số lần gọi phép chia có dư | \(O(B)\) |
| Số phép toán bit | Công việc trên biểu diễn nhị phân | \(O(B^2)\) với phép chia cơ bản |

Câu “Euclid chạy O(log b)” thường nói về số phép chia có dư hoặc giả định phép chia là thao tác đơn vị. Với số nguyên lớn, cần nêu rõ giả định này.

### 4.1. Mô hình RAM chi phí đơn vị

Trong mô hình RAM đơn giản, thao tác số học trên một từ máy được tính O(1). Nếu a và b vừa trong một từ w bit, phép chia phần cứng có thể được xem là một thao tác đơn vị.

Mô hình này hữu ích cho số nguyên có độ rộng cố định. Nó không mô tả chi phí xử lý số nguyên tùy ý dài hàng nghìn hoặc hàng triệu bit.

### 4.2. Mô hình bit

Trong mô hình bit, ta đếm các thao tác trên từng bit:
- Đọc và ghi bit.
- So sánh chuỗi bit.
- Cộng hoặc trừ nhị phân.
- Dịch bit.
- Chia các số nhiều bit.

Mô hình này phù hợp khi độ dài số nguyên tăng theo kích thước đầu vào.

### 4.3. Cận O(B³) thô và phân tích chặt hơn

Nếu lấy cận O(B²) cho mọi phép chia rồi nhân với O(B) vòng lặp, ta thu được O(B³). Đây là cận thô vì giả định mọi phép chia đều xử lý hai toán hạng B bit và thương B bit.

Trên thực tế, độ dài thương và độ dài toán hạng thay đổi qua các bước. Cộng chi phí theo kích thước thật của từng phép chia cho cận tốt hơn O(B²).

## 5. Chi phí một phép chia nhị phân

Xét phép chia a cho b, với \(a\geq b>0\). Đặt:

\[
m=\ell(a),\qquad n=\ell(b)
\]

Thương có nhiều nhất:

\[
m-n+1
\]

bit.

Trong phép chia dài nhị phân, ta căn chỉnh b với từng vị trí bit của thương, so sánh với phần dư tạm thời và trừ khi phù hợp.

### 5.1. Cận chi phí theo độ dài thương

Có nhiều nhất \(m-n+1\) vị trí thương cần xử lý. Mỗi vị trí có thể cần so sánh/trừ trên O(m) bit. Do đó một cận cho phép chia dài cơ bản là:

\[
\boxed{D(m,n)=O(m(m-n+1))}
\]

Đây là số thao tác bit, không phải số phép chia máy.

Nếu m và n gần bằng nhau, thương chỉ có ít bit; phép chia có thể chỉ cần một số ít lần so sánh/trừ trên chuỗi bit dài O(m), nên chi phí là O(m).

Nếu m-n lớn, thương có thể dài và phép chia đắt hơn. Nhưng sau khi lấy dư, số dư nhỏ hơn b nên bước tiếp theo xử lý toán hạng ngắn hơn.

### 5.2. Vì sao phép chia đắt không lặp lại với cùng kích thước?

Sau phép chia:

\[
(a_{i+1},b_{i+1})=(b_i,r_i)
\]

và:

\[
\ell(a_{i+1})=\ell(b_i)
\]

Số dư r_i nhỏ hơn b_i. Vì vậy một phép chia có thương dài thường làm giảm đáng kể kích thước toán hạng lớn ở bước tiếp theo. Ngược lại, khi kích thước gần bằng nhau và phép chia rẻ, số vòng lặp có thể nhiều hơn.

Đây là mối quan hệ cần khai thác khi tính tổng chi phí.

## 6. Tổng chi phí bit của Euclid cổ điển

Gọi cặp ở bước i là \((a_i,b_i)\), với \(a_i\geq b_i>0\). Đặt:

\[
m_i=\ell(a_i),\qquad n_i=\ell(b_i)
\]

Theo phép chia dài cơ bản, chi phí bước i là:

\[
O(m_i(m_i-n_i+1))
\]

Vì cặp tiếp theo là \((b_i,r_i)\), nếu còn bước tiếp theo:

\[
m_{i+1}=n_i
\]

### 6.1. Tổng chênh lệch độ dài triệt tiêu liên tiếp

Xét:

\[
\sum_{i=0}^{k-1}(m_i-n_i)
\]

Vì \(m_{i+1}=n_i\), tổng có dạng telescoping:

\[
\begin{aligned}
&(m_0-n_0)+(m_1-n_1)+\cdots+(m_{k-1}-n_{k-1})\\
&=m_0-n_{k-1}
\end{aligned}
\]

Tổng này không vượt quá B.

Số bước k cũng là O(B) theo lập luận Fibonacci. Do đó:

\[
\sum_{i=0}^{k-1}(m_i-n_i+1)=O(B)
\]

### 6.2. Cộng chi phí mọi bước

Vì \(m_i\leq B\):

\[
m_i(m_i-n_i+1)
\leq B(m_i-n_i+1)
\]

Cộng qua mọi bước:

\[
\begin{aligned}
T_{\text{bit}}(B)
&=O\left(\sum_i m_i(m_i-n_i+1)\right)\\
&=O\left(B\sum_i(m_i-n_i+1)\right)\\
&=O(B\cdot B)\\
&=\boxed{O(B^2)}
\end{aligned}
\]

Vậy với phép chia nhị phân cơ bản và đầu vào tối đa B bit:

- Số phép chia có dư: \(O(B)\).
- Tổng chi phí bit: \(O(B^2)\).
- Bộ nhớ làm việc: \(O(B)\) bit, bỏ qua buffer phụ của thư viện.

Đây là cận cho Euclid cổ điển trong mô hình số học đã nêu. Một thư viện big integer có thể dùng thuật toán chia khác.

## 7. Ví dụ hai mô hình chi phí

Giả sử hai số đầu vào có độ dài khoảng B bit.

Nếu mỗi phép chia được tính O(1), ta có:

\[
T_{\text{unit}}(B)=O(B)
\]

Đây là kết quả theo số phép chia.

Nếu đếm thao tác trên bit và dùng phép chia dài cơ bản:

\[
T_{\text{bit}}(B)=O(B^2)
\]

Hai kết quả không mâu thuẫn vì chúng đo hai loại công việc khác nhau.

Nguyên tắc chung: khi thuật toán lặp thao tác trên đối tượng có kích thước thay đổi, hãy cộng chi phí theo kích thước ở từng bước thay vì chỉ đếm vòng lặp.

## 8. Bộ nhớ

Euclid cổ điển chỉ cần giữ một số lượng hằng các số nguyên:
- a hiện tại.
- b hiện tại.
- số dư r.
- thương hoặc vùng tạm của phép chia.

Mỗi số có nhiều nhất O(B) bit, nên bộ nhớ làm việc là:

\[
\boxed{S(B)=O(B)\text{ bit}}
\]

nếu cập nhật tại chỗ và không lưu lịch sử.

Thư viện big integer thường lưu số nguyên thành các limb có độ rộng cố định. Một số B bit cần O(B/w) limb nếu mỗi limb chứa w bit. Phép chia có thể cần buffer tạm cho thương, số dư và bản sao toán hạng.

Nếu lưu mọi cặp (a,b) qua O(B) bước, bộ nhớ có thể tăng lên O(B²) bit. Euclid không cần lưu lịch sử để tính GCD.

## 9. Euclid mở rộng và hệ số Bézout

Euclid mở rộng tìm GCD cùng hai số nguyên x,y sao cho:

\[
ax+by=\gcd(a,b)
\]

Đây là đồng nhất thức Bézout.

Nếu:

\[
a=qb+r
\]

và:

\[
bx_1+ry_1=g
\]

thì thay r = a − qb:

\[
ay_1+b(x_1-qy_1)=g
\]

Do đó:

\[
x=y_1,\qquad y=x_1-qy_1
\]

là hệ số cho cặp (a,b).

### 9.1. Mã giả

    function extended_gcd(a, b):
        if b == 0:
            return (abs(a), sign(a), 0)

        (g, x1, y1) = extended_gcd(b, a mod b)
        q = floor(a / b)

        x = y1
        y = x1 - q * y1

        return (g, x, y)

Mã giả này minh họa cho đầu vào không âm; với số âm cần chuẩn hóa dấu và quy ước chia nhất quán.

### 9.2. Nghịch đảo modulo

Nếu \(\gcd(a,m)=1\), Euclid mở rộng cho:

\[
ax+my=1
\]

Lấy modulo m:

\[
ax\equiv1\pmod m
\]

Vì vậy x là nghịch đảo modulo của a.

### 9.3. Chi phí bit

Ngoài phép chia có dư, Euclid mở rộng còn nhân q với hệ số và trừ các hệ số. Cần tính chi phí bit của các hệ số Bézout, vốn có độ dài O(B) trong phân tích chuẩn cho đầu vào B bit. Với số học cơ bản, biến thể cổ điển vẫn có chi phí bit bậc đa thức và thường được chặn ở mức O(B²).

## 10. GCD nhị phân và GCD nhanh

### 10.1. GCD nhị phân (Stein)

GCD nhị phân dùng kiểm tra chẵn lẻ, dịch bit và trừ thay cho phép chia tổng quát.

Các quy tắc:
- \(\gcd(0,b)=|b|\).
- Nếu a,b đều chẵn: \(\gcd(a,b)=2\gcd(a/2,b/2)\).
- Nếu chỉ a chẵn: \(\gcd(a,b)=\gcd(a/2,b)\).
- Nếu chỉ b chẵn: \(\gcd(a,b)=\gcd(a,b/2)\).
- Nếu cả hai lẻ và a ≥ b: \(\gcd(a,b)=\gcd((a-b)/2,b)\).

Dịch bit trên số nhiều limb và phép trừ nhiều bit vẫn có chi phí theo kích thước toán hạng. Vì vậy không thể coi mọi thao tác là O(1) trong mô hình bit. GCD nhị phân có thể thuận tiện trên một số kiến trúc, nhưng không mặc nhiên nhanh hơn trong mọi môi trường.

### 10.2. Lehmer và half-GCD

Các thuật toán kiểu Lehmer hoặc half-GCD dùng một phần bit đầu của toán hạng để dự đoán và gom nhiều phép biến đổi Euclid. Mục tiêu là giảm số lần phải xử lý toàn bộ chuỗi bit dài.

Gọi \(M(B)\) là chi phí nhân hai số B bit. Một số thuật toán GCD nhanh đạt cận dạng:

\[
O(M(B)\log B)
\]

dưới các giả định chuẩn về hàm nhân và thuật toán chia. Không được gán cận này cho vòng lặp Euclid cổ điển dùng phép chia dài cơ bản.

### 10.3. Khi nào cần biến thể nhanh?

- Số vài chục hoặc vài trăm bit: Euclid cổ điển thường đủ.
- Số hàng nghìn hoặc hàng triệu bit: chi phí số học có thể chi phối.
- Thư viện big integer có thể tự chọn thuật toán theo kích thước toán hạng.
- Ứng dụng mật mã có thể cần tính ổn định thời gian và tính an toàn theo dữ liệu, ngoài độ phức tạp worst-case.

## 11. Cận trên, cận dưới và các thuật toán khác

Cận O(B²) là cận trên cho Euclid cổ điển trong mô hình bit với phép chia cơ bản. Nó không chứng minh rằng mọi thuật toán GCD cần \(\Omega(B²)\).

Cần phân biệt:

- “Euclid cổ điển có O(B²) bit operations” — cận cho một thuật toán.
- “Có thuật toán GCD nhanh hơn” — kết quả về một biến thể khác.
- “Mọi thuật toán GCD cần ít nhất L(B)” — tuyên bố cận dưới, phải có chứng minh riêng.

Ngay cả việc đọc hai đầu vào B bit cũng cần \(\Omega(B)\) chi phí trong mô hình đọc bit/byte thông thường. Nhưng cận đọc đầu vào không suy ra cận \(\Omega(B²)\).

## 12. Bài học cho các phép toán số nguyên lớn khác

### 12.1. Lũy thừa modulo

Tính \(a^e\bmod m\) bằng bình phương và nhân có O(log e) vòng lặp. Tuy nhiên, mỗi phép nhân modulo số B bit có chi phí phụ thuộc B. Với phép nhân cơ bản, nhân hai số B bit tốn O(B²) bit operations; phép giảm modulo cũng có chi phí riêng.

Không thể chỉ báo cáo số lần nhân mà bỏ qua độ dài toán hạng.

### 12.2. Phân số

Khi cộng hoặc nhân phân số, tử và mẫu có thể tăng độ dài bit. Gọi GCD để rút gọn có chi phí phụ thuộc độ dài các số trung gian.

Một thuật toán có O(n) phép toán phân số vẫn có thể tốn nhiều hơn O(n) thao tác bit nếu số nguyên tăng kích thước theo từng bước.

### 12.3. Dãy số nguyên lớn

Một dãy có thể cần O(n) phép cộng, nhưng số bit của phần tử thứ n tăng theo n hoặc nhanh hơn. Phân tích cần theo dõi số phép toán, độ dài toán hạng, kích thước kết quả và tổng chi phí qua các bước.

### 12.4. Đếm tổ hợp

Giai thừa, tổ hợp và số Catalan có giá trị lớn. Thuật toán tính chúng phải tính số bit của kết quả và chi phí nhân/chia số nguyên lớn, không chỉ số vòng lặp.

## 13. Đo thực nghiệm thuật toán Euclid

Benchmark giúp kiểm tra cài đặt và hiểu ảnh hưởng của thư viện số nguyên lớn, nhưng không thay thế chứng minh cận.

### 13.1. Ghi các đại lượng riêng

Nên ghi:
- Số phép chia có dư.
- Độ dài bit của a và b ở đầu mỗi bước.
- Độ dài bit của thương và số dư.
- Tổng thời gian.
- Bộ nhớ đỉnh.
- Phiên bản thư viện số nguyên lớn.

Điều này phân biệt nhiều vòng lặp rẻ với ít vòng lặp nhưng phép chia đắt.

### 13.2. Tập đầu vào

Dùng nhiều nhóm:
- Hai số ngẫu nhiên cùng độ dài bit.
- Hai số chênh lệch độ dài lớn.
- Hai số Fibonacci liên tiếp.
- Một số là bội của số kia.
- Một đầu vào bằng 0.
- Hai số có GCD lớn.
- Hai số có nhiều limb.

Cặp Fibonacci liên tiếp tạo số vòng lặp gần tối đa theo độ dài bit.

### 13.3. Đo thời gian

Lặp lại nhiều lần với seed cố định và báo cáo trung vị hoặc phân vị. Ghi cấu hình phần cứng, phiên bản trình biên dịch/thư viện và tải hệ thống nếu cần so sánh.

Thời gian còn chịu ảnh hưởng của cache, cấp phát bộ nhớ, parse đầu vào và tối ưu của thư viện.

### 13.4. Không kết luận quá mức

- Chạy nhanh trên số ngẫu nhiên không chứng minh worst-case ít vòng lặp hơn.
- GCD nhị phân nhanh hơn trên một máy không chứng minh nó tốt hơn trên mọi kiến trúc.
- Thời gian tăng gần bậc hai trong benchmark không phải chứng minh O(B²) hay \(\Omega(B²)\).

## 14. Song song hóa và I/O

Một cặp GCD có phụ thuộc tuần tự vì bước tiếp theo cần số dư của bước hiện tại:

\[
(a_{i+1},b_{i+1})=(b_i,a_i\bmod b_i)
\]

Không thể chia các vòng lặp của cùng một cặp thành các tác vụ độc lập tùy ý. Các thuật toán GCD nhanh có thể gom nhiều bước thành phép biến đổi khối.

Nếu cần tính GCD cho nhiều cặp độc lập, từng cặp có thể được phân phối cho worker. Tổng work là tổng chi phí của mọi cặp; thời gian tường phụ thuộc số worker, phân phối kích thước đầu vào, bộ nhớ và chi phí điều phối.

Nếu số được đọc từ tệp hoặc cơ sở dữ liệu, cần tách chi phí đọc, parse, tính GCD và ghi kết quả. Benchmark chỉ đo vòng lặp GCD không phản ánh đầy đủ thông lượng toàn hệ thống.

## 15. Quy trình phân tích độ phức tạp bit

Khi phân tích thuật toán số nguyên lớn:

1. **Xác định biểu diễn.** Nhị phân, thập phân, từ máy hay nhiều limb?
2. **Định nghĩa kích thước.** Dùng số bit B hoặc tổng độ dài biểu diễn.
3. **Đếm thao tác cấp cao.** Bao nhiêu vòng lặp, phép chia, nhân và so sánh?
4. **Theo dõi toán hạng.** Độ dài bit thay đổi thế nào qua từng bước?
5. **Chọn mô hình.** RAM chi phí đơn vị, word-RAM hay mô hình bit?
6. **Phân tích từng phép toán.** Cộng, trừ, nhân, chia, modulo và so sánh có chi phí nào?
7. **Cộng chi phí toàn bộ.** Khai thác sự giảm kích thước thay vì nhân với cận thô.
8. **Phân tích bộ nhớ.** Số bit cần giữ, vùng tạm và lịch sử.
9. **Tính I/O.** Đọc, parse và ghi dữ liệu nếu liên quan.
10. **Đối chiếu cài đặt.** Xác định thư viện dùng số nguyên cố định hay big integer.
11. **Đo thực nghiệm.** Ghi số vòng lặp, kích thước toán hạng và thời gian.
12. **Phát biểu cận có điều kiện.** Nêu rõ mô hình, thuật toán số học và giả định.

## 16. Bài tập tự kiểm tra

### Bài 1: Số lần chia

Euclid bắt đầu với a ≥ b > 0. Số phép chia có dư trong trường hợp xấu nhất tăng theo hàm nào của b?

**Đáp án:** \(O(\log b)\), vì các cặp Fibonacci liên tiếp tạo chuỗi giảm chậm nhất theo bậc.

### Bài 2: Độ dài bit

Nếu b có B bit, cận số vòng lặp theo B là gì?

**Đáp án:** \(O(B)\), vì \(\log b=O(B)\).

### Bài 3: Bất biến GCD

Vì sao \(\gcd(a,b)=\gcd(b,a\bmod b)\)?

**Đáp án:** Từ \(a=qb+r\), ước chung của a,b chia r; ước chung của b,r chia a. Hai cặp có cùng tập ước chung.

### Bài 4: Độ dài thương

Nếu a có m bit, b có n bit và a ≥ b, thương có nhiều nhất bao nhiêu bit?

**Đáp án:** \(m-n+1\) bit.

### Bài 5: Tổng chi phí bit

Với phép chia dài cơ bản, cận tổng chi phí bit của Euclid cổ điển trên đầu vào B bit là gì?

**Đáp án:** \(O(B^2)\), nhờ cộng chi phí theo độ dài thương và tính chất telescoping của độ dài toán hạng.

### Bài 6: Cận O(B³) thô

Vì sao nhân O(B²) cho mỗi phép chia với O(B) lần lặp là cận thô?

**Đáp án:** Nó giả định mọi phép chia đều có hai toán hạng B bit và thương B bit. Trên thực tế, độ dài thương và toán hạng giảm qua các bước.

### Bài 7: Fibonacci

Vì sao các cặp Fibonacci liên tiếp xấu cho số vòng lặp?

**Đáp án:** Thương liên tiếp chủ yếu bằng 1, nên số dư giảm theo dãy Fibonacci.

### Bài 8: Mô hình đơn vị

Nếu coi phép chia số nguyên tùy ý là O(1), ta bỏ qua điều gì?

**Đáp án:** Chi phí đọc, so sánh, dịch và xử lý các bit của toán hạng.

### Bài 9: Bộ nhớ

Euclid giữ một số lượng hằng các số nguyên B bit. Bộ nhớ làm việc là bao nhiêu?

**Đáp án:** O(B) bit, không tính lịch sử.

### Bài 10: Euclid mở rộng

Nếu \(ax+my=1\), x có ý nghĩa gì modulo m?

**Đáp án:** x là nghịch đảo modulo của a vì \(ax\equiv1\pmod m\).

### Bài 11: GCD nhị phân

Nếu a và b đều chẵn, quan hệ nào đúng?

**Đáp án:** \(\gcd(a,b)=2\gcd(a/2,b/2)\).

### Bài 12: Song song

Có thể chạy các vòng lặp Euclid của cùng một cặp song song độc lập không?

**Đáp án:** Không trực tiếp, vì bước sau phụ thuộc số dư bước trước. Nhiều cặp độc lập có thể chạy song song.

### Bài 13: Benchmark

Vì sao dùng cặp Fibonacci liên tiếp khi đo số vòng lặp?

**Đáp án:** Chúng tạo trường hợp có số vòng lặp gần tối đa theo độ dài bit.

### Bài 14: Cận dưới

Cận trên O(B²) của Euclid có chứng minh mọi thuật toán GCD cần \(\Omega(B²)\) không?

**Đáp án:** Không. Đây là cận trên cho một thuật toán cụ thể; thuật toán GCD nhanh có thể tốt hơn.

## 17. Ghi nhớ

Euclid duy trì bất biến:

\[
\gcd(a,b)=\gcd(b,a\bmod b)
\]

và dừng khi số dư bằng 0. Lập luận Fibonacci cho thấy số phép chia có dư trong trường hợp xấu nhất là \(\Theta(\log b)\), tức O(B) khi toán hạng nhỏ hơn có B bit.

Số vòng lặp không phải tổng chi phí bit. Phép chia số nguyên lớn xử lý nhiều bit và có chi phí phụ thuộc độ dài toán hạng và thương. Với phép chia dài cơ bản, chi phí bước i có thể chặn bởi \(O(m_i(m_i-n_i+1))\). Vì độ dài toán hạng giảm qua các bước và tổng chênh lệch độ dài có tính chất telescoping, tổng chi phí bit của Euclid cổ điển là O(B²).

Kết quả O(B) phép chia và O(B²) bit operations không mâu thuẫn; chúng đo hai loại công việc khác nhau. Mô hình RAM chi phí đơn vị phù hợp với số nguyên vừa một từ máy, còn mô hình bit phù hợp với số nguyên lớn có độ dài tăng theo đầu vào.

Euclid mở rộng cập nhật hệ số Bézout; GCD nhị phân thay phép chia bằng dịch và trừ; Lehmer hoặc half-GCD gom nhiều bước để xử lý số rất lớn. Khi phân tích hoặc đo thực nghiệm, cần nêu rõ biến thể, độ dài bit, mô hình số học, bộ nhớ và I/O. Không biến cận trên của một thuật toán thành cận dưới của toàn bộ bài toán GCD.
