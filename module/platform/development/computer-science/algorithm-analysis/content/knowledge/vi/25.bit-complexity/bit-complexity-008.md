# Phép toán modulo và kích thước giá trị trung gian

Phép toán modulo (lấy dư) xuất hiện trong số học nguyên, hàm băm, mật mã và nhiều thuật toán trên số lớn. Với số nguyên vừa trong một từ máy, phép lấy dư thường được xem là thao tác hằng số trong mô hình word-RAM. Nhưng khi toán hạng có hàng trăm hoặc hàng nghìn bit, phép lấy dư phải xử lý biểu diễn nhiều từ và chi phí phụ thuộc vào độ dài bit.

Cần chú ý cả kích thước giá trị trung gian. Dù kết quả \(a\bmod m\) luôn nhỏ hơn \(m\), phép tính có thể phải xử lý một số bị chia rất dài hoặc một tích \(a\cdot b\) có gần gấp đôi số bit của từng thừa số. Vì vậy, không thể chỉ nhìn vào kích thước kết quả cuối cùng để đánh giá chi phí.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Độ phức tạp bit**. Nội dung trình bày phép chia lấy dư theo mô hình bit, kích thước thương và số dư, chi phí cộng/nhân modulo, lũy thừa modulo, nguy cơ tràn số và quy trình phân tích giá trị trung gian.

## 1. Định nghĩa modulo và độ dài biểu diễn

Với số nguyên \(x\) và mô-đun \(m>0\), phép chia Euclid xác định duy nhất \(q,r\) sao cho:

\[
x=qm+r,\qquad 0\leq r<m
\]

Số \(r\) được gọi là phần dư:

\[
r=x\bmod m
\]

Ví dụ:

\[
1000=27\cdot37+1
\]

nên \(1000\bmod37=1\).

Hai số nguyên đồng dư modulo \(m\), ký hiệu \(a\equiv b\pmod m\), khi \(m\) chia hết \(a-b\). Điều này tương đương với việc \(a\) và \(b\) có cùng phần dư khi chia cho \(m\).

### Độ dài bit

Với số nguyên dương \(x\), độ dài biểu diễn nhị phân là:

\[
\ell(x)=\lfloor\log_2x\rfloor+1
\]

Quy ước \(\ell(0)=1\) khi đếm biểu diễn số nguyên có ít nhất một bit. Cần nêu rõ quy ước nếu bài toán dùng số bit có nghĩa và xem 0 có độ dài 0.

Gọi \(a=\ell(x)\) là số bit của số bị chia và \(b=\ell(m)\) là số bit của mô-đun. Với \(x\geq0,m>0\):

\[
0\leq r=x\bmod m<m<2^b
\]

Do đó số dư có không quá \(b\) bit. Nhưng số bị chia vẫn có thể dài \(a\) bit và thương có thể dài xấp xỉ \(a-b+1\) bit khi \(a\geq b\).

## 2. Phép modulo thực chất cần phép chia

Để tính \(x\bmod m\), thuật toán phải xác định phần dư trong phép chia \(x\) cho \(m\). Một cách triển khai tổng quát là phép chia nhị phân dài (binary long division):

1. Duyệt các bit của số bị chia từ cao xuống thấp.
2. Dịch phần dư tạm sang trái và đưa bit tiếp theo vào.
3. So sánh phần dư tạm với mô-đun.
4. Nếu phần dư tạm không nhỏ hơn mô-đun, trừ mô-đun.
5. Tiếp tục đến khi xử lý hết các bit.

Sau khi xử lý một prefix, phần dư tạm \(r\) nhỏ hơn \(m\). Khi đưa thêm bit \(c\in\{0,1\}\), giá trị mới \(2r+c\) nhỏ hơn \(2m\). Vì vậy, bước chuẩn hóa cần nhiều nhất một lần trừ \(m\).

### Mã giả

~~~text
remainder = 0
for bit in bits_of_x_from_most_significant_to_least:
    remainder = 2 * remainder + bit
    if remainder >= m:
        remainder = remainder - m
return remainder
~~~

Giá trị remainder tạm thời nhỏ hơn \(2m\), nên cần tối đa \(b+1\) bit nếu mô-đun có \(b\) bit.

### Chi phí theo mô hình bit

Với phép chia dài cơ bản, mỗi bit của số bị chia có thể cần so sánh và trừ một số có tối đa \(b+1\) bit. Với \(a\) bit của số bị chia, một cận đơn giản là:

\[
T_{\mathrm{mod}}(a,b)=O(ab)
\]

Nếu hai toán hạng có cùng độ dài \(b\), cận này trở thành \(O(b^2)\).

Đây là cận của thuật toán chia dài cơ bản, không phải cận tối ưu cho mọi thuật toán chia. Các thuật toán chia nhanh có thể khai thác phép nhân nhanh và cấu trúc toán hạng. Ký hiệu \(D(a,b)\) sẽ được dùng cho chi phí chia số \(a\) bit cho số \(b\) bit.

Nếu chỉ cần số dư, thuật toán không nhất thiết lưu toàn bộ thương, nhưng vẫn phải xử lý đủ thông tin để xác định phần dư chính xác.

## 3. Kích thước của thương và số dư

Giả sử \(x\) có \(a\) bit, \(m\) có \(b\) bit và \(x\geq m>0\).

Số dư thỏa \(0\leq r<m<2^b\), nên có không quá \(b\) bit. Thương:

\[
q=\left\lfloor\frac xm\right\rfloor
\]

có thể có đến khoảng \(a-b+1\) bit khi \(a\geq b\).

Ví dụ \(x=1000,m=37\):

- 1000 cần 10 bit.
- 37 cần 6 bit.
- Thương \(q=27\) cần 5 bit.
- Số dư \(r=1\) cần 1 bit.

Dù kết quả cuối chỉ là 1, phép tính vẫn phải xét số bị chia 10 bit và mô-đun 6 bit. Kích thước kết quả không phản ánh đầy đủ công việc.

Nếu \(0\leq x<m\), thì \(x\bmod m=x\). Thuật toán có thể trả về ngay \(x\) sau khi xác nhận điều kiện, không cần chia dài. Vì vậy phân tích worst-case và phân tích theo từng instance có thể khác nhau.

## 4. Cộng modulo và kích thước giá trị trung gian

Với \(m>0\), nếu hai toán hạng đã chuẩn hóa:

\[
0\leq a,b<m
\]

thì \((a+b)\bmod m\) có thể tính bằng cách cộng rồi trừ \(m\) nếu tổng không nhỏ hơn \(m\).

Do \(a,b<m\):

\[
a+b<2m
\]

Tổng tạm thời chỉ cần nhiều hơn độ dài bit của \(m\) tối đa một bit.

~~~text
add_mod(a, b, m):
    s = a + b
    if s >= m:
        s = s - m
    return s
~~~

Nếu đầu vào đã nằm trong \([0,m)\), một lần trừ là đủ để đưa kết quả về miền chuẩn.

### Ví dụ

Cho \(m=97,a=80,b=50\):

\[
a+b=130
\]

Vì \(130\geq97\):

\[
(80+50)\bmod97=130-97=33
\]

Mô-đun 97 có 7 bit; tổng tạm 130 có 8 bit. Kết quả 33 lại nhỏ hơn 97 và cần 6 bit.

Nếu \(a,b,m\) đều có không quá \(b\) bit, cộng, so sánh và trừ thông thường đều cần \(O(b)\) bit operations. Vì vậy cộng modulo có chi phí \(O(b)\). Trong word-RAM, nếu toán hạng vừa trong một từ, thao tác có thể được tính \(O(1)\); nếu chiếm \(q=\lceil b/w\rceil\) từ, chi phí thường là \(O(q)\) thao tác từ.

## 5. Nhân modulo và tích có thể dài gấp đôi

Xét:

\[
(a\cdot b)\bmod m
\]

Nếu \(a,b<m\) và \(m\) có \(b_m\) bit, tích thỏa:

\[
a\cdot b<m^2<2^{2b_m}
\]

Do đó tích trung gian có thể cần đến \(2b_m\) bit, dù số dư cuối nhỏ hơn \(m\) và chỉ cần không quá \(b_m\) bit.

### Ví dụ

Cho \(a=26,b=68,m=97\):

\[
26\cdot68=1768=18\cdot97+22
\]

nên:

\[
(26\cdot68)\bmod97=22
\]

Mô-đun 97 cần 7 bit, mỗi toán hạng cũng cần không quá 7 bit, nhưng tích 1768 cần 11 bit. Trong trường hợp tổng quát, tích hai số nhỏ hơn mô-đun \(b_m\) bit có thể cần gần \(2b_m\) bit.

Gọi \(M(b_m)\) là chi phí nhân hai số có không quá \(b_m\) bit, và \(D(2b_m,b_m)\) là chi phí chia số tối đa \(2b_m\) bit cho mô-đun \(b_m\) bit. Khi đó:

\[
T_{\mathrm{mulmod}}(b_m)
=
O\left(M(b_m)+D(2b_m,b_m)\right)
\]

Với phép nhân và chia dài cơ bản, một cận đơn giản là \(O(b_m^2)\). Thư viện số nguyên lớn có thể dùng thuật toán nhanh hơn; khi đó phải thay \(M,D\) bằng hàm chi phí tương ứng, thay vì mặc định modulo là \(O(1)\).

## 6. Rút gọn sau mỗi bước để giới hạn giá trị trung gian

Với \(m>0\), đồng dư được bảo toàn qua phép cộng và phép nhân:

\[
((a\bmod m)(b\bmod m))\bmod m
=
(ab)\bmod m
\]

\[
((a\bmod m)+(b\bmod m))\bmod m
=
(a+b)\bmod m
\]

Vì vậy, ta có thể rút gọn sau mỗi bước và giữ số dư trong miền \(0\leq r<m\). Điều này ngăn giá trị tích lũy tăng không giới hạn.

Tuy nhiên, ngay trong một phép nhân, tích tạm thời vẫn có thể dài gần \(2b_m\) bit trước khi được rút gọn. Rút gọn sớm giới hạn kích thước qua nhiều bước, nhưng không loại bỏ chi phí của tích trung gian ở từng bước.

## 7. Lũy thừa modulo bằng bình phương liên tiếp

Bài toán thường gặp là:

\[
a^e\bmod m
\]

với \(e\) không âm và \(m>0\).

Nếu tính \(a^e\) trực tiếp, với \(a\geq2\), độ dài bit của kết quả là:

\[
\ell(a^e)=\Theta(e\log a)
\]

Giá trị này tăng theo chính giá trị số học của \(e\), không chỉ theo số bit của \(e\). Nếu \(e\) có \(L\) bit, nó có thể lớn gần \(2^L\).

Lũy thừa nhị phân (binary exponentiation) tránh tạo số nguyên khổng lồ bằng cách rút gọn modulo sau mỗi phép nhân.

~~~text
pow_mod(a, e, m):
    require m > 0 and e >= 0
    result = 1 mod m
    base = a mod m

    while e > 0:
        if e is odd:
            result = (result * base) mod m
        base = (base * base) mod m
        e = floor(e / 2)

    return result
~~~

Mỗi vòng loại bỏ một bit thấp của số mũ. Nếu \(L=\ell(e)\), vòng lặp chạy \(O(L)=O(\log(e+1))\) lần. Mỗi vòng có tối đa hai phép nhân modulo.

### Ví dụ: tính \(7^{13}\bmod23\)

Ta có \(13=8+4+1\). Tính các lũy thừa theo bình phương và rút gọn:

\[
7^2\bmod23=49\bmod23=3
\]

\[
7^4\bmod23=3^2\bmod23=9
\]

\[
7^8\bmod23=9^2\bmod23=12
\]

Kết hợp các lũy thừa:

\[
12\cdot9\cdot7=756,\qquad756\bmod23=20
\]

Vậy \(7^{13}\bmod23=20\). Các số dư luôn nhỏ hơn 23; mỗi tích trung gian nhỏ hơn \(23^2=529\), nên cần không quá 10 bit. Không cần tạo số \(7^{13}\) đầy đủ.

### Phân tích chi phí

Gọi \(L=\ell(e)\), \(b_m=\ell(m)\), \(M(b_m)\) là chi phí nhân hai số \(b_m\) bit và \(D(2b_m,b_m)\) là chi phí rút gọn tích modulo. Một cận cho thuật toán:

\[
T_{\mathrm{powmod}}
=
O\left(
L\left(M(b_m)+D(2b_m,b_m)\right)
\right)
\]

Với phép nhân và chia dài cơ bản:

\[
T_{\mathrm{powmod}}=O(Lb_m^2)
\]

Cận này giả định cơ số đã được rút gọn modulo \(m\). Nếu cơ số ban đầu có \(a\) bit, cần cộng thêm chi phí ban đầu \(D(a,b_m)\).

## 8. Giá trị trung gian và nguy cơ tràn số

Trong ngôn ngữ lập trình dùng kiểu số nguyên có độ rộng cố định, biểu thức nhân hai toán hạng rồi lấy dư không nhất thiết tính đúng tích modulo theo số học nguyên không giới hạn.

Nếu hai toán hạng đều vừa trong kiểu 64 bit nhưng tích cần 128 bit, phép nhân có thể tràn trước khi phép lấy dư được thực hiện. Khi đó toán tử lấy dư nhận giá trị đã bị tràn hoặc hành vi phụ thuộc ngôn ngữ, chứ không nhận tích toán học chính xác.

Cần phân biệt:

1. Kích thước toán hạng đầu vào.
2. Kích thước tích toán học.
3. Độ rộng kiểu dữ liệu lưu tích.
4. Giá trị thực sự được truyền vào phép lấy dư.

Các cách xử lý:

- Dùng kiểu rộng hơn nếu kiểu đó đủ chứa tích.
- Dùng thư viện số nguyên lớn có phép nhân và modulo chính xác.
- Dùng thuật toán nhân modulo an toàn như cộng-nhân-đôi, Barrett reduction hoặc Montgomery multiplication khi phù hợp.
- Kiểm tra điều kiện tràn trước phép nhân nếu giới hạn đầu vào cho phép.

Lấy modulo sau phép nhân không thể tự sửa được tràn số đã xảy ra trước đó.

## 9. Nhân modulo bằng cộng và nhân đôi

Nếu không có kiểu dữ liệu đủ rộng để chứa tích \(a\cdot b\), có thể tính tích modulo bằng phương pháp cộng và nhân đôi (double-and-add). Ý tưởng là viết số nhân \(b\) dưới dạng nhị phân; mỗi bit cho biết có cộng một lũy thừa của 2 lần \(a\) vào kết quả hay không.

~~~text
mul_mod(a, b, m):
    result = 0
    a = a mod m

    while b > 0:
        if b is odd:
            result = (result + a) mod m
        a = (a + a) mod m
        b = floor(b / 2)

    return result
~~~

Sau mỗi bước:

\[
0\leq result<m,\qquad0\leq a<m
\]

Do đó các tổng tạm result + a và a + a nhỏ hơn \(2m\), chỉ cần tối đa \(b_m+1\) bit nếu mô-đun có \(b_m\) bit.

Nếu \(b\) có \(L\) bit, thuật toán thực hiện \(O(L)\) vòng. Mỗi vòng có một số phép cộng, so sánh và trừ modulo trên các số \(b_m\) bit, nên:

\[
T_{\mathrm{mulmod}}=O(Lb_m)
\]

theo mô hình bit với cộng/trừ tuyến tính. Nếu \(b<m\), thì \(L=O(b_m)\), cho cận \(O(b_m^2)\). Cách này tránh tạo tích rộng gần gấp đôi mô-đun trong kiểu số cố định, đổi lại cần nhiều bước hơn so với phép nhân trực tiếp bằng số nguyên lớn.

## 10. Một số trường hợp modulo có thể rẻ hơn

Không phải mọi phép lấy dư đều có cùng chi phí. Cấu trúc mô-đun và kích thước toán hạng có thể giúp tối ưu.

### Mô-đun là lũy thừa của 2

Nếu \(m=2^k\), với số nguyên không âm:

\[
x\bmod2^k
\]

chính là \(k\) bit thấp nhất của \(x\). Trong word-RAM, nếu \(k\) nằm trong một từ, thao tác có thể dùng mask bit. Nếu cần tạo kết quả gồm \(k\) bit trong mô hình bit, vẫn phải tính chi phí biểu diễn hoặc ghi các bit đó.

### Số bị chia nhỏ hơn mô-đun

Nếu \(0\leq x<m\), kết quả là \(x\), không cần chia.

### Mô-đun vừa trong một từ

Nếu mô-đun chỉ có một từ máy, có thể quét các từ của số bị chia từ cao xuống thấp và duy trì phần dư. Mỗi bước xử lý một từ với phép chia một từ, nên chi phí thường tuyến tính theo số từ của số bị chia, thay vì chia hai số lớn có cùng độ dài.

Các tối ưu này phụ thuộc mô hình và biểu diễn. Không nên áp dụng cận modulo tổng quát cho trường hợp đặc biệt hoặc ngược lại.

## 11. Số âm và quy ước phần dư

Định nghĩa Euclid thường chọn phần dư chuẩn \(0\leq r<m\) khi \(m>0\), kể cả khi số bị chia âm. Tuy nhiên, toán tử lấy dư trong ngôn ngữ lập trình có thể dùng quy tắc khác.

Ví dụ với \(x=-8,m=5\):

- Phần dư Euclid chuẩn là 2, vì \(-8=(-2)\cdot5+2\).
- Một số ngôn ngữ định nghĩa phần dư có dấu theo số bị chia, nên phép lấy dư có thể cho kết quả \(-3\).

Trong Python, phép lấy dư với mô-đun dương cho phần dư không âm; trong C/C++, phần dư của phép chia số nguyên có dấu mang dấu của số bị chia theo quy tắc chia làm tròn về 0.

Nếu thuật toán cần đại diện chuẩn trong \([0,m)\), phải chuẩn hóa rõ ràng. Với \(m>0\), có thể dùng:

\[
r=((x\bmod m)+m)\bmod m
\]

trong môi trường có quy ước phần dư âm. Cần bảo đảm phép cộng trung gian cũng không tràn.

Modulo với \(m=0\) không được xác định. Trường hợp \(m=1\) luôn có phần dư bằng 0.

## 12. Bảng tổng hợp kích thước và chi phí

Giả sử các số nguyên không âm, mô-đun \(m\) có \(b\) bit và toán hạng modulo đã chuẩn hóa nhỏ hơn \(m\).

| Phép toán | Kích thước giá trị trung gian | Cận bit cơ bản |
|---|---:|---:|
| \(a+b\) | Tối đa \(b+1\) bit nếu \(a,b<m\) | \(O(b)\) |
| \((a+b)\bmod m\) | Tổng nhỏ hơn \(2m\) | \(O(b)\) |
| \(a\cdot b\) | Tối đa khoảng \(2b\) bit nếu \(a,b<m\) | \(O(M(b))\) |
| \((a\cdot b)\bmod m\) | Tích tối đa khoảng \(2b\) bit; dư không quá \(b\) bit | \(O(M(b)+D(2b,b))\) |
| \(x\bmod m\), \(x\) có \(a\) bit | Dividend \(a\) bit; dư không quá \(b\) bit | \(O(D(a,b))\) |
| \(a^e\bmod m\) | Dư không quá \(b\) bit; tích tạm tối đa khoảng \(2b\) bit | \(O(\ell(e)(M(b)+D(2b,b)))\) |

Trong bảng, \(M(b)\) là chi phí nhân hai số \(b\) bit; \(D(a,b)\) là chi phí chia số \(a\) bit cho số \(b\) bit. Với thuật toán nhân/chia dài cơ bản, \(M(b)=O(b^2)\) và \(D(b,b)=O(b^2)\).

Nếu toán hạng vừa trong một từ máy, word-RAM có thể xem một số phép toán là \(O(1)\). Nếu mô-đun có cấu trúc đặc biệt, có thể có thuật toán nhanh hơn.

## 13. Quy trình phân tích phép modulo và giá trị trung gian

Khi gặp biểu thức có phép lấy dư:

1. **Xác định mô hình:** bit model, word-RAM hay kiểu số nguyên cố định của ngôn ngữ.
2. **Đo độ dài toán hạng:** ghi số bit của số bị chia, mô-đun, các thừa số và số mũ.
3. **Tách phép toán:** xác định phép nhân/cộng nào diễn ra trước phép modulo.
4. **Tính kích thước trung gian:** hai số \(b\) bit nhân nhau có thể tạo tích gần \(2b\) bit.
5. **Tính kích thước kết quả:** với \(m>0\), số dư chuẩn nhỏ hơn \(m\).
6. **Chọn mô hình chi phí:** dùng \(M(b)\), \(D(a,b)\) hoặc cận chia dài cơ bản.
7. **Kiểm tra tràn:** bảo đảm kiểu dữ liệu chứa được giá trị trung gian trước khi phép lấy dư chạy.
8. **Xem xét rút gọn sớm:** lấy dư sau từng phép nhân/cộng nếu phép biến đổi bảo toàn kết quả.
9. **Kiểm tra trường hợp biên:** mô-đun bằng 0 hoặc 1, số âm, số bị chia nhỏ hơn mô-đun.
10. **Báo cáo cả thời gian và độ dài giá trị:** không chỉ ghi số phép lấy dư mà bỏ qua độ dài toán hạng.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng phép lấy dư luôn là \(O(1)\):** điều đó chỉ phù hợp với toán hạng vừa trong một từ ở mô hình word-RAM.
- **Chỉ xét kích thước số dư:** số dư nhỏ hơn mô-đun, nhưng số bị chia và thương có thể lớn hơn nhiều.
- **Quên tích trung gian:** hai số \(b\) bit có thể tạo tích gần \(2b\) bit trước khi lấy dư.
- **Nghĩ lấy modulo sau phép nhân sẽ khắc phục tràn:** nếu tích đã tràn, phép lấy dư không khôi phục được tích chính xác.
- **Tính lũy thừa đầy đủ rồi mới lấy dư:** số trung gian có thể cực lớn; nên rút gọn theo từng bước.
- **Nhầm số vòng lặp với độ phức tạp bit:** \(O(\log e)\) phép nhân modulo vẫn cần nhân và chia các số \(b\) bit.
- **Dùng cùng một cận cho mọi mô-đun:** mô-đun lũy thừa của 2 hoặc mô-đun một từ có thể cho cách tính rẻ hơn.
- **Bỏ qua quy ước số âm:** kết quả lấy dư có thể khác phần dư Euclid chuẩn giữa các ngôn ngữ.
- **Không nêu trường hợp mô-đun bằng 0:** phép chia lấy dư khi đó không xác định.
- **Coi kết quả nhỏ đồng nghĩa thao tác rẻ:** chi phí phụ thuộc các toán hạng và giá trị trung gian được xử lý.

## 15. Tự kiểm tra

**Câu 1.** Với \(m>0\), phần dư Euclid \(r=x\bmod m\) thỏa điều kiện nào?

Đáp án:

\[
0\leq r<m
\]

**Câu 2.** Nếu \(x\) có \(a\) bit và \(m\) có \(b\) bit, số dư có tối đa bao nhiêu bit?

Đáp án: không quá \(b\) bit.

**Câu 3.** Vì sao phép lấy dư tổng quát không tự động là \(O(1)\) trong bit model?

Đáp án: vì cần xử lý biểu diễn của số bị chia và mô-đun; phép chia dài cơ bản có thể tốn \(O(ab)\) bit operations với dividend \(a\) bit và divisor \(b\) bit.

**Câu 4.** Nếu \(a,b<m\) và \(m\) có \(b_m\) bit, tích \(ab\) có thể cần bao nhiêu bit?

Đáp án: tối đa gần \(2b_m\) bit.

**Câu 5.** Vì sao \((a\cdot b)\bmod m\) có thể tính bằng cách rút gọn từng thừa số trước?

Đáp án: vì đồng dư được bảo toàn qua phép nhân:

\[
((a\bmod m)(b\bmod m))\bmod m=(ab)\bmod m
\]

**Câu 6.** Lũy thừa nhị phân modulo cần bao nhiêu phép nhân modulo theo số bit của số mũ?

Đáp án: \(O(\ell(e))=O(\log(e+1))\) phép nhân modulo.

**Câu 7.** Vì sao nhân hai số rồi lấy dư có thể sai trong kiểu số nguyên 64 bit?

Đáp án: tích có thể cần nhiều hơn 64 bit và tràn trước khi phép lấy dư được thực hiện.

**Câu 8.** Nếu \(m=2^k\), phép \(x\bmod m\) có đặc điểm gì?

Đáp án: với \(x\) không âm, kết quả chính là \(k\) bit thấp của \(x\).

## 16. Kết nối với phân tích thuật toán

Phép modulo cho thấy chi phí của một toán tử phụ thuộc vào độ dài biểu diễn của các toán hạng và giá trị trung gian, không chỉ vào số phép lấy dư trong mã nguồn. Một phép chia lấy dư trên số nguyên nhiều bit có thể tốn thời gian đáng kể; một phép nhân trước modulo có thể tạo tích gần gấp đôi độ dài của mô-đun.

Trong các thuật toán số học, đặc biệt là lũy thừa modulo, việc rút gọn sau mỗi phép toán giữ các số dư trong miền nhỏ và ngăn số nguyên tăng kích thước không kiểm soát. Khi phân tích, hãy ghi riêng độ dài số bị chia, mô-đun, tích trung gian, thương, số dư và số mũ; sau đó áp dụng chi phí bit phù hợp và kiểm tra khả năng tràn của kiểu dữ liệu.
