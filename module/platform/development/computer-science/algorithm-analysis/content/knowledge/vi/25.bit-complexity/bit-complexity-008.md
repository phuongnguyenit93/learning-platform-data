# Phép toán modulo và kích thước giá trị trung gian

Phép modulo xuất hiện trong kiểm tra chia hết, băm khóa, số học đồng dư, thuật toán Euclid, lũy thừa modulo và mật mã. Trong mô hình RAM đơn giản, ta thường xem phép chia dư là thao tác có chi phí hằng số. Giả định này phù hợp khi các số nằm trong một từ máy có độ rộng cố định. Với số nguyên có độ dài tùy ý, chi phí phải được tính theo số bit của toán hạng.

Một phép nhân có thể tạo ra tích dài gần gấp đôi các toán hạng. Phép chia dư có thể nhận số bị chia rất dài dù kết quả số dư ngắn. Vì vậy, muốn phân tích đúng, ta phải theo dõi cả kích thước đầu vào lẫn kích thước các giá trị trung gian trước khi rút gọn.

Với số nguyên \(x\), độ dài biểu diễn nhị phân được ký hiệu:

\[
\ell(x)=
\begin{cases}
1,&x=0,\\
\lfloor\log_2|x|\rfloor+1,&x\ne0.
\end{cases}
\]

Nếu \(a\) có \(n\) bit và môđun dương \(m\) có \(b\) bit, phép chia Euclid xác định duy nhất hai số nguyên \(q,r\) sao cho:

\[
a=qm+r,\qquad 0\le r<m.
\]

Số dư \(r=a\bmod m\) có không quá \(b\) bit, nhưng phép tính có thể phải xử lý số bị chia dài \(n\) bit và thương \(q\). Nếu nhân hai số dư nhỏ hơn \(m\), tích trung gian có thể cần tới \(2b\) bit trước khi lấy modulo lần nữa.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo kích thước mã hóa và mô hình chi phí. Ta sẽ định nghĩa modulo theo phép chia Euclid, phân tích kích thước thương và số dư, xây dựng cận chi phí phép chia dư, theo dõi giá trị trung gian trong phép cộng, nhân và lũy thừa modulo, rồi xử lý vấn đề tràn số trong số nguyên độ rộng cố định.

Sau bài học, bạn có thể:

- Định nghĩa phép modulo bằng phép chia Euclid và nêu điều kiện môđun khác không.
- Phân biệt giá trị số học với số bit cần để mã hóa giá trị đó.
- Ước lượng kích thước của thương, số dư, tổng và tích.
- Phân tích chi phí lấy dư theo độ dài bit của số bị chia và số chia.
- Giải thích vì sao toán tử lấy dư không tự động là \(O(1)\) trong mô hình bit.
- Rút gọn toán hạng trước khi nhân để kiểm soát kích thước trung gian.
- Phân tích phép cộng, trừ, nhân và lũy thừa modulo.
- Dùng lũy thừa nhị phân để tính \(a^e\bmod m\) với số phép nhân tỷ lệ với số bit của \(e\).
- Nhận diện nguy cơ tràn số dù kết quả modulo cuối cùng nhỏ.
- Chọn kiểu số hoặc phương pháp nhân modulo an toàn.
- Theo dõi vai trò của thuật toán Euclid và phép nghịch đảo modulo.
- Trình bày độ phức tạp theo số bit của đầu vào và giá trị trung gian.

## 1. Mô hình độ phức tạp bit

Trong mô hình RAM đơn giản, nhiều phép toán số học được giả định có chi phí hằng số. Giả định này tiện lợi khi mọi giá trị nằm trong một từ máy có độ rộng cố định. Nếu đầu vào chứa số nguyên lớn tùy ý, phép cộng, nhân, chia và modulo phải xử lý số lượng bit thay đổi theo đầu vào.

Mô hình độ phức tạp bit tính chi phí theo số bit được đọc, ghi và xử lý.

### Độ dài nhị phân

Với số nguyên không âm \(x\):

\[
\ell(x)=
\begin{cases}
1,&x=0,\\
\lfloor\log_2x\rfloor+1,&x>0.
\end{cases}
\]

Ví dụ:

| Giá trị | Biểu diễn nhị phân | Số bit |
|---:|---|---:|
| 0 | 0 | 1 |
| 1 | 1 | 1 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |
| 255 | 11111111 | 8 |

Một số có giá trị khoảng \(2^b\) cần khoảng \(b+1\) bit. Số bit tăng theo logarit của giá trị số học.

### Đầu vào thập phân và đầu vào nhị phân

Nếu một số dương có \(d\) chữ số thập phân, độ dài nhị phân xấp xỉ:

\[
\ell(x)\approx d\log_2 10\approx3.322d.
\]

Hai cách biểu diễn có độ dài tỷ lệ tuyến tính với nhau, nên bậc đa thức thường được bảo toàn khi chuyển đổi giữa biểu diễn thập phân và nhị phân. Tuy nhiên, phép chuyển đổi vẫn có chi phí và cần được tính nếu nó nằm trong đường chạy đang đo.

### Vì sao giá trị trung gian quan trọng?

Một chương trình có thể nhận hai số \(n\)-bit nhưng tạo tích dài gần \(2n\) bit. Một phép lũy thừa có thể tạo số với số bit tăng rất nhanh nếu không rút gọn. Nếu phân tích chỉ dựa trên độ dài đầu vào mà bỏ qua các số trung gian, ta có thể đánh giá thấp thời gian và bộ nhớ.

## 2. Phép modulo theo phép chia Euclid

Cho số nguyên \(a\) và môđun dương \(m>0\). Phép chia Euclid cho ta duy nhất hai số nguyên \(q,r\) thỏa mãn:

\[
\boxed{a=qm+r,\qquad 0\le r<m.}
\]

Số \(r\) được gọi là số dư Euclid của \(a\) khi chia cho \(m\), và viết \(r=a\bmod m\). Phép modulo theo môđun \(0\) không được định nghĩa.

### Ví dụ số dương

Với \(a=29\), \(m=6\):

\[
29=4\cdot6+5
\]

nên \(29\bmod6=5\).

### Ví dụ số âm

Với \(a=-29\), \(m=6\), số dư Euclid phải nằm trong đoạn \(0\le r<6\):

\[
-29=(-5)\cdot6+1.
\]

Vì vậy, theo quy ước Euclid:

\[
-29\bmod6=1.
\]

Một số ngôn ngữ lập trình định nghĩa toán tử remainder có dấu theo dấu của số bị chia, nên phép tính phần dư của \(-29\) chia \(6\) có thể trả về \(-5\) thay vì \(1\). Cần phân biệt ngữ nghĩa toán học với ngữ nghĩa toán tử của ngôn ngữ đang dùng.

### Chuẩn hóa số dư âm

Nếu ngôn ngữ trả về phần dư \(r\) có thể âm, với \(m>0\), có thể chuẩn hóa:

~~~text
EUCLIDEAN-MOD(a, m):
    require m > 0
    r = remainder(a, m)
    if r < 0:
        r = r + m
    return r
~~~

Vì phần dư theo phép chia có dấu có độ lớn nhỏ hơn \(m\), nếu \(r<0\) thì \(r+m\) nằm trong khoảng \(0\) đến \(m-1\). Trong kiểu số cố định, vẫn phải kiểm tra ngữ nghĩa và giới hạn biểu diễn của phép toán cụ thể.

## 3. Số bit của thương và số dư

Giả sử \(a\ge0\) có \(n\) bit, \(m>0\) có \(b\) bit và \(n\ge b\). Từ phép chia:

\[
a=qm+r,\qquad0\le r<m.
\]

Ta có các giới hạn sau.

### Số dư

Vì \(r<m\), nên số bit của số dư không vượt quá số bit của môđun:

\[
\boxed{\ell(r)\le b.}
\]

Nếu \(m\) có \(b\) bit thì \(m<2^b\), do đó \(r<m<2^b\).

### Thương

Với \(a\ge0\), thương là \(q=\lfloor a/m\rfloor\). Khi \(a\) có \(n\) bit và \(m\) có \(b\) bit, thương cần nhiều nhất khoảng \(n-b+1\) bit nếu khác \(0\). Nếu \(a<m\), thương bằng \(0\), còn số dư chính là \(a\).

### Ví dụ

Giả sử \(a\) có 1000 bit và \(m\) có 100 bit. Sau phép chia:

- Thương có nhiều nhất khoảng 901 bit.
- Số dư có không quá 100 bit.
- Việc tính số dư vẫn phải đọc và xử lý số bị chia 1000 bit.

Số dư ngắn không có nghĩa phép tính tạo ra nó luôn rẻ. Chi phí còn phụ thuộc độ dài của các toán hạng trước khi rút gọn.

## 4. Kích thước của tổng và hiệu

Cho hai số nguyên không âm \(x,y\), có lần lượt \(u\) và \(v\) bit.

### Phép cộng

Ta có:

\[
x+y<2^{\max(u,v)+1}.
\]

Do đó:

\[
\boxed{\ell(x+y)\le\max(u,v)+1.}
\]

Phép cộng nhị phân xử lý từ phải sang trái và truyền bit nhớ. Với biểu diễn thông thường, chi phí là \(O(\max(u,v))\) phép toán bit.

### Phép trừ

Nếu \(x\ge y\), kết quả \(x-y\) không lớn hơn \(x\), nên không cần nhiều bit hơn toán hạng lớn nhất. Nếu cho phép kết quả âm, cần thêm quy ước biểu diễn dấu; độ dài vẫn là \(O(\max(u,v))\).

### Cộng nhiều số

Nếu cộng \(t\) số, mỗi số có không quá \(b\) bit và đều không âm, tổng có thể cần đến:

\[
b+\lceil\log_2t\rceil
\]

bit, vì tổng không vượt \(t(2^b-1)\). Điều này quan trọng trong các thuật toán cộng dồn nhiều tích hoặc nhiều trọng số: bộ tích lũy có thể dài hơn từng số hạng.

## 5. Kích thước của tích

Cho hai số nguyên \(x,y\) có lần lượt \(u\) và \(v\) bit. Khi đó:

\[
x<2^u,\qquad y<2^v.
\]

Suy ra:

\[
xy<2^{u+v}.
\]

Do đó:

\[
\boxed{\ell(xy)\le u+v.}
\]

Nếu hai toán hạng đều có \(b\) bit, tích có thể cần gần \(2b\) bit.

### Ví dụ

Hai số 64-bit có thể có tích cần tới 128 bit. Nếu chỉ giữ kết quả trong một biến 64-bit, phần cao có thể bị mất hoặc phép nhân có thể tràn tùy ngôn ngữ và kiểu dữ liệu.

### Phép nhân cổ điển

Nhân hai số nhị phân bằng phương pháp phổ thông có thể thực hiện bằng cách nhân từng bit của số này với số kia rồi cộng các kết quả dịch vị trí. Với hai toán hạng \(b\)-bit, số thao tác bit có bậc:

\[
O(b^2).
\]

Các thuật toán nhân nhanh cải thiện cận này khi số rất lớn. Gọi \(M(b)\) là chi phí nhân hai số có khoảng \(b\) bit; khi đó có thể biểu diễn các thuật toán số học lớn theo \(M(b)\) thay vì cố định dùng \(b^2\).

### Không được giả định tích vẫn có b bit

Nếu chương trình tính \((a\cdot b)\bmod m\), tích \(a\cdot b\) được hình thành trước khi lấy modulo trong biểu thức toán học. Nếu \(a,b<m\) và \(m\) có \(k\) bit, tích có thể cần gần \(2k\) bit. Một kiểu số chỉ đủ chứa \(k\) bit sẽ không bảo đảm phép nhân đúng.

## 6. Kích thước trung gian trong biểu thức có modulo

Xét biểu thức:

\[
(a\cdot b+c)\bmod m.
\]

Giả sử \(a,b,c\) đều có tối đa \(n\) bit.

- Tích \(a\cdot b\) có thể cần \(2n\) bit.
- Tổng \(a\cdot b+c\) có thể cần thêm một bit so với toán hạng lớn nhất.
- Chỉ sau khi thực hiện phép chia dư, kết quả mới bị giới hạn nhỏ hơn \(m\).

Vì vậy, kết quả cuối cùng có thể rất nhỏ trong khi giá trị trung gian rất lớn.

### Rút gọn toán hạng trước khi nhân

Với \(m>0\), tính chất đồng dư cho phép:

\[
(a\cdot b)\bmod m
=
((a\bmod m)(b\bmod m))\bmod m.
\]

Đặt \(a'=a\bmod m\), \(b'=b\bmod m\). Ta có:

\[
0\le a',b'<m
\]

và do đó:

\[
a'b'<m^2.
\]

Nếu \(m\) có \(k\) bit, tích sau rút gọn cần không quá khoảng \(2k\) bit, bất kể \(a,b\) ban đầu dài bao nhiêu bit.

### Lợi ích và giới hạn

Rút gọn trước khi nhân giúp giới hạn kích thước tích trung gian theo môđun. Nhưng hai phép tính \(a\bmod m\) và \(b\bmod m\) vẫn phải được thực hiện nếu các toán hạng ban đầu chưa nằm trong khoảng chuẩn. Nếu \(a,b\) rất dài còn \(m\) ngắn, chi phí hai phép chia dư đầu vào vẫn cần được tính.

## 7. Tính chất đồng dư và phép modulo

Với \(m>0\), hai số nguyên \(a,b\) đồng dư modulo \(m\) nếu:

\[
a\equiv b\pmod m,
\]

nghĩa là \(m\) chia hết hiệu \(a-b\).

Nếu \(a\equiv b\pmod m\) và \(c\equiv d\pmod m\), thì:

\[
a+c\equiv b+d\pmod m,
\]
\[
a-c\equiv b-d\pmod m,
\]
\[
ac\equiv bd\pmod m.
\]

Do đó, có thể thay một toán hạng bằng số dư tương đương mà không làm thay đổi kết quả modulo cuối cùng.

### Phép cộng và nhân modulo

\[
(a+b)\bmod m
=
((a\bmod m)+(b\bmod m))\bmod m,
\]

\[
(ab)\bmod m
=
((a\bmod m)(b\bmod m))\bmod m.
\]

Với số mũ nguyên không âm \(e\):

\[
a^e\bmod m
=
((a\bmod m)^e)\bmod m.
\]

Ta có thể rút gọn sau mỗi phép nhân trung gian để giữ số dư luôn nhỏ hơn môđun.

### Không có phép chia tùy ý trong đồng dư

Từ \(ac\equiv bc\pmod m\) không thể luôn chia hai vế cho \(c\). Phép khử \(c\) chỉ hợp lệ khi \(c\) khả nghịch modulo \(m\), tương đương:

\[
\gcd(c,m)=1.
\]

Đây là lý do phép nghịch đảo modulo cần điều kiện nguyên tố cùng nhau.

## 8. Chi phí phép chia và lấy dư trong mô hình bit

Phép modulo thường được tính bằng một thuật toán chia nguyên, dù ta chỉ cần số dư chứ không nhất thiết cần thương.

Giả sử số bị chia có \(n\) bit và số chia dương có \(b\) bit, với \(n\ge b\).

### Chia nhị phân kiểu phổ thông

Có thể xử lý từng bit của số bị chia từ trái sang phải:

1. Dịch số dư hiện tại sang trái một bit.
2. Đưa bit tiếp theo vào số dư.
3. So sánh với số chia.
4. Nếu số dư ít nhất bằng số chia, trừ số chia và ghi bit thương tương ứng.

Trong quá trình này, số dư tạm thời chỉ cần tối đa khoảng \(b+1\) bit. Mỗi bước có thể cần so sánh và trừ \(O(b)\) bit. Có \(n\) bit đầu vào, nên cận đơn giản là:

\[
\boxed{O(nb)}
\]

phép toán bit cho phép chia/lấy dư theo thuật toán phổ thông. Khi \(n\) và \(b\) cùng bậc \(N\), cận trở thành \(O(N^2)\).

Đây là cận cho cách chia nhị phân cơ bản. Các thuật toán chia nhanh có thể cải thiện khi số rất lớn.

### Môđun nhỏ và số chia một từ máy

Nếu \(m\) có ít bit hơn nhiều so với \(a\), chi phí lấy dư có thể thấp hơn so với chia hai số cùng độ dài. Cận \(O(nb)\) phản ánh điều này: số bị chia dài \(n\) bit, còn mỗi bước xử lý số dư có kích thước theo \(b\).

Nếu \(m\) nằm vừa trong một từ máy, có thể quét các từ của \(a\) và duy trì số dư từng bước. Với độ rộng từ cố định, chi phí thường tuyến tính theo số từ của \(a\), tức tuyến tính theo số bit của \(a\) nếu độ rộng từ được xem là hằng số.

### Thuật toán chia nhanh

Với hai số có kích thước gần bằng \(N\) bit, các thuật toán chia nhanh có thể đạt cận liên hệ với chi phí nhân \(M(N)\), thường được biểu diễn là \(O(M(N))\) hoặc một cận tương đương tùy thuật toán và giả thiết. Khi phân tích cụ thể, cần nêu thuật toán số học đang giả định.

## 9. Vì sao toán tử lấy dư không luôn là O(1)?

Trong ngôn ngữ lập trình, phép lấy dư thường được viết gọn thành một toán tử. Trên CPU, phép chia số nguyên độ rộng cố định có thể được thực hiện bằng một lệnh hoặc một chuỗi lệnh phần cứng. Nhưng độ rộng toán hạng của kiểu máy là hữu hạn.

Nếu thuật toán dùng số nguyên lớn tùy ý, độ dài toán hạng tăng theo đầu vào. Khi đó, phép lấy dư có chi phí phụ thuộc số bit.

| Mô hình | Giả định | Cách nhìn về modulo |
|---|---|---|
| RAM từ máy cố định | Số nguyên vừa trong từ máy, phép chia từ máy là thao tác cơ bản | Có thể xem là \(O(1)\) |
| Độ phức tạp bit | Số nguyên có độ dài tùy ý | Chi phí phụ thuộc độ dài toán hạng |

Một kết luận \(O(1)\) cho phép lấy dư chỉ đúng trong mô hình có độ rộng từ máy cố định và giả định phép chia phần cứng có chi phí hằng số.

Nếu \(a\) có một triệu bit và \(m\) có nửa triệu bit, phép lấy dư không thể được mô tả trung thực bằng một thao tác hằng số trong mô hình bit. Thuật toán phải xử lý dữ liệu có kích thước rất lớn.

Thay vì viết “mỗi phép modulo là \(O(1)\)” một cách tuyệt đối, hãy nêu độ dài bit của số bị chia, độ dài bit của môđun, thuật toán chia được giả định, kiểu số đang dùng và mô hình chi phí.

## 10. Phép cộng và trừ modulo an toàn

Giả sử \(m>0\), và hai số dư chuẩn:

\[
0\le x,y<m.
\]

### Cộng modulo

Ta cần tính \(z=(x+y)\bmod m\). Vì \(0\le x+y<2m\), chỉ cần trừ \(m\) nhiều nhất một lần:

\[
z=
\begin{cases}
x+y-m,&x+y\ge m,\\
x+y,&x+y<m.
\end{cases}
\]

Tổng tạm có thể cần \(b+1\) bit nếu \(m\) có \(b\) bit.

Trong kiểu số cố định, phép tính \(x+y\) có thể tràn trước khi kiểm tra điều kiện. Có thể dùng dạng tương đương:

~~~text
ADD-MOD(x, y, m):
    require 0 <= x < m
    require 0 <= y < m
    require m > 0

    if x >= m - y:
        return x - (m - y)
    else:
        return x + y
~~~

Ở nhánh thứ hai, điều kiện bảo đảm \(x+y<m\). Ở nhánh đầu, ta tính \(x+y-m\) dưới dạng \(x-(m-y)\), không tạo tổng lớn có thể tràn.

### Trừ modulo

Ta cần tính \(z=(x-y)\bmod m\). Nếu \(x\ge y\), kết quả là \(x-y\). Nếu \(x<y\), cộng thêm \(m\):

\[
z=
\begin{cases}
x-y,&x\ge y,\\
x-y+m,&x<y.
\end{cases}
\]

Kết quả luôn nằm trong \([0,m-1]\).

### Chi phí bit

Cộng, trừ và so sánh các số \(b\)-bit cần \(O(b)\) thao tác bit theo thuật toán thông thường. Trong kiểu số cố định vừa một từ máy, chúng có thể là \(O(1)\) theo mô hình RAM.

## 11. Phép nhân modulo và kích thước tích

Giả sử \(0\le x,y<m\), môđun \(m\) có \(b\) bit. Ta muốn tính:

\[
z=(xy)\bmod m.
\]

Vì \(x,y<m\), ta có \(xy<m^2\). Do đó tích cần tối đa khoảng \(2b\) bit. Sau phép lấy dư, \(z<m\) nên chỉ cần \(b\) bit.

### Phân tích chi phí cổ điển

- Nhân hai số \(b\)-bit: \(O(b^2)\) thao tác bit bằng phép nhân phổ thông.
- Chia tích tối đa \(2b\) bit cho môđun \(b\)-bit: \(O(b^2)\) theo cận chia phổ thông.
- Kết quả: \(O(b^2)\) cho một phép nhân modulo trong mô hình cổ điển.

Có thể viết tổng quát hơn:

\[
T_{\mathrm{mulmod}}(b)=O(M(b)+D(2b,b)),
\]

trong đó \(M(b)\) là chi phí nhân và \(D(2b,b)\) là chi phí chia dư với số bị chia tối đa \(2b\) bit và số chia \(b\) bit.

### Vì sao phải giảm sau mỗi phép nhân?

Nếu nhân liên tiếp mà không lấy dư, số bit của tích tăng rất nhanh. Tích của \(t\) số \(b\)-bit có thể cần đến \(tb\) bit. Rút gọn modulo sau mỗi bước giữ các toán hạng tiếp theo dưới \(m\), nhờ đó giới hạn kích thước trung gian.

Từ tính chất đồng dư:

\[
xy\bmod m
=
((x\bmod m)(y\bmod m))\bmod m.
\]

Ta có thể chuẩn hóa cả hai toán hạng trước khi nhân. Nếu chúng đã là số dư chuẩn, không cần chia dư lại trước phép nhân.

## 12. Lũy thừa modulo bằng bình phương và nhân

Cho số nguyên \(a\), số mũ \(e\ge0\), môđun \(m>0\). Ta cần tính \(a^e\bmod m\).

Tính trực tiếp \(a^e\) rồi mới lấy modulo có thể tạo ra số có khoảng \(e\ell(a)\) bit, rất lớn. Thay vào đó, dùng lũy thừa nhị phân và rút gọn sau mỗi phép nhân.

### Ý tưởng

Viết số mũ dưới dạng nhị phân:

\[
e=\sum_{i=0}^{L-1}e_i2^i,\qquad e_i\in\{0,1\},
\]

trong đó \(L=\ell(e)\). Khi đó:

\[
a^e=\prod_{i:e_i=1}a^{2^i}.
\]

Các lũy thừa \(a^{2^i}\) được tạo bằng cách bình phương liên tiếp, nhưng mỗi lần đều lấy modulo \(m\).

### Pseudocode

~~~text
MOD-POW(a, e, m):
    require e >= 0
    require m > 0

    result = 1 mod m
    base = EUCLIDEAN-MOD(a, m)

    while e > 0:
        if e is odd:
            result = (result * base) mod m

        base = (base * base) mod m
        e = floor(e / 2)

    return result
~~~

Đoạn giả mã mô tả phép toán số học chính xác. Khi triển khai bằng kiểu số cố định, phép nhân trong hai dòng cập nhật phải dùng kiểu đủ rộng hoặc một thủ tục nhân modulo an toàn; chỉ lấy dư sau một phép nhân đã tràn sẽ cho kết quả sai.

### Tính đúng đắn

Ở mỗi vòng lặp, base biểu diễn \(a^{2^i}\bmod m\) tại vị trí bit hiện tại, còn result là tích modulo của các lũy thừa tương ứng với các bit đã xử lý bằng \(1\).

Nếu bit thấp nhất của \(e\) là \(1\), nhân result với base. Sau đó bình phương base để chuyển từ \(a^{2^i}\) sang \(a^{2^{i+1}}\), rồi dịch số mũ sang phải một bit. Khi \(e=0\), mọi bit đã được xử lý và result bằng \(a^e\bmod m\).

### Số phép nhân và độ phức tạp bit

Mỗi vòng lặp xử lý một bit của số mũ. Có \(L=\ell(e)\) vòng lặp, với tối đa hai phép nhân modulo mỗi vòng. Do đó, số phép nhân modulo là \(O(L)=O(\log(e+1))\).

Nếu môđun có \(b\) bit và một phép nhân modulo tốn \(D_{\mathrm{mod}}(b)\), thì:

\[
\boxed{T_{\mathrm{modpow}}=O(\ell(e)D_{\mathrm{mod}}(b))}
\]

cộng chi phí chuẩn hóa ban đầu của \(a\).

Với phép nhân và chia phổ thông, \(D_{\mathrm{mod}}(b)=O(b^2)\), nên:

\[
T_{\mathrm{modpow}}=O(\ell(e)b^2).
\]

Sau mỗi lần cập nhật, result và base được chuẩn hóa thành số nhỏ hơn \(m\), nên mỗi số có tối đa \(b\) bit. Tuy nhiên, trước bước modulo, tích của hai số này có thể cần gần \(2b\) bit.

## 13. Ví dụ tính lũy thừa modulo

Tính:

\[
3^{13}\bmod17.
\]

Ta dùng bình phương và nhân:

- \(3^1\bmod17=3\).
- \(3^2\bmod17=9\).
- \(3^4\bmod17=9^2\bmod17=81\bmod17=13\).
- \(3^8\bmod17=13^2\bmod17=169\bmod17=16\).

Vì \(13=8+4+1\), nên:

\[
3^{13}\bmod17=(3^8\cdot3^4\cdot3)\bmod17.
\]

Tính lần lượt:

\[
16\cdot13=208,\qquad208\bmod17=4,
\]

\[
4\cdot3=12,\qquad12\bmod17=12.
\]

Vậy:

\[
\boxed{3^{13}\bmod17=12.}
\]

Giá trị \(3^{13}=1\,594\,323\) còn nhỏ nên có thể tính trực tiếp trong ví dụ. Nhưng nếu số mũ có hàng triệu bit, giá trị lũy thừa có số bit tăng theo giá trị của số mũ, khiến cách tính trực tiếp không thực tế. Lũy thừa nhị phân chỉ cần số phép nhân tỷ lệ với số bit của \(e\), đồng thời giữ các số dư dưới môđun.

## 14. Tính modulo của tổng nhiều tích

Một dạng phổ biến là:

\[
S=\left(\sum_{i=1}^{t}a_ib_i\right)\bmod m.
\]

Nếu tính toàn bộ tổng trước rồi mới lấy dư, tổng có thể rất lớn. Ta có thể rút gọn từng tích và từng lần cộng:

\[
S_0=0,
\]

\[
S_i=(S_{i-1}+(a_i\bmod m)(b_i\bmod m))\bmod m.
\]

Mỗi số dư sau bước chuẩn hóa nhỏ hơn \(m\). Tích trung gian nhỏ hơn \(m^2\), tức tối đa khoảng \(2b\) bit nếu \(m\) có \(b\) bit.

### Pseudocode

~~~text
MODULAR-DOT-PRODUCT(A, B, m):
    require length(A) == length(B)
    require m > 0

    total = 0

    for i = 0 to length(A) - 1:
        x = EUCLIDEAN-MOD(A[i], m)
        y = EUCLIDEAN-MOD(B[i], m)
        product = (x * y) mod m
        total = (total + product) mod m

    return total
~~~

Gọi \(t\) là số cặp phần tử và \(b=\ell(m)\). Nếu các phần tử đã là số dư \(b\)-bit, mỗi vòng cần một phép nhân modulo và một phép cộng modulo. Với phép toán phổ thông, tổng chi phí là \(O(tb^2)\).

Nếu các phần tử đầu vào có tối đa \(N\) bit và \(N\ge b\), cần cộng chi phí rút gọn từng phần tử đầu vào. Với phép chia nhị phân phổ thông, tổng chi phí có cận \(O(tNb+tb^2)\). Nếu \(N<b\) và các phần tử không âm, mỗi phần tử đã nhỏ hơn môđun có \(b\) bit nên không cần bước chia dư đầu vào.

Ứng dụng gồm tích vô hướng modulo, nhân ma trận modulo, checksum số học, các bước tính toán mật mã và quy hoạch động có lấy modulo. Trong mọi trường hợp, cần xác định thời điểm rút gọn và kiểu số dùng để lưu tích tạm.

## 15. Thuật toán Euclid và phép nghịch đảo modulo

Thuật toán Euclid tính ước chung lớn nhất bằng phép chia dư:

\[
\gcd(a,b)=\gcd(b,a\bmod b).
\]

Lặp lại cho đến khi số dư bằng \(0\). Phép modulo là thao tác trung tâm nên độ dài bit của các toán hạng cần được theo dõi.

### Pseudocode

~~~text
GCD(a, b):
    a = abs(a)
    b = abs(b)

    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
~~~

### Vì sao thuật toán dừng?

Ở mỗi vòng, số mới \(b\) thỏa \(0\le a\bmod b<b\). Do đó, số thứ hai giảm nghiêm ngặt nếu nó khác \(0\). Dãy số nguyên không âm không thể giảm nghiêm ngặt vô hạn, nên thuật toán kết thúc.

### Số vòng lặp và chi phí bit

Hai số liên tiếp trong dãy Fibonacci tạo ra trường hợp nhiều bước của thuật toán Euclid. Vì số Fibonacci tăng theo hàm mũ theo chỉ số, số vòng lặp bị chặn bởi \(O(b)\) khi đầu vào có tối đa \(b\) bit.

Đây là số vòng lặp, chưa phải toàn bộ chi phí bit. Mỗi phép chia dư có chi phí phụ thuộc kích thước các toán hạng. Khi cần cận bit chặt, phải cộng chi phí của các phép chia trên dãy toán hạng giảm dần thay vì nhân số vòng với một chi phí cố định không giải thích.

### Nghịch đảo modulo

Một số \(a\) có nghịch đảo modulo \(m\) nếu tồn tại \(x\) sao cho:

\[
ax\equiv1\pmod m.
\]

Điều kiện cần và đủ là:

\[
\boxed{\gcd(a,m)=1.}
\]

Thuật toán Euclid mở rộng tìm các số nguyên \(x,y\) thỏa:

\[
ax+my=\gcd(a,m).
\]

Nếu \(\gcd(a,m)=1\), lấy modulo \(m\) được \(ax\equiv1\pmod m\). Vì vậy \(x\bmod m\) là nghịch đảo modulo của \(a\).

Không được chia hai vế của một đồng dư cho một số bất kỳ nếu số đó không khả nghịch modulo \(m\).

## 16. Tràn số trong phép nhân modulo

Một lỗi thường gặp là nghĩ rằng vì kết quả cuối cùng nhỏ hơn \(m\), phép nhân trước modulo cũng an toàn.

Xét:

\[
z=(x\cdot y)\bmod m.
\]

Ngay cả khi \(0\le x,y<m\), tích có thể gần \(m^2\). Nếu \(m\) có 64 bit, tích có thể cần tới 128 bit. Một kiểu số chỉ chứa 64 bit có thể không biểu diễn được tích chính xác.

### Tràn xảy ra trước modulo

Phép tính trong chương trình thường thực hiện theo thứ tự:

1. Nhân hai toán hạng theo kiểu dữ liệu của chúng.
2. Nhận giá trị tích hoặc giá trị đã bị tràn.
3. Lấy phần dư của giá trị đang có.

Nếu bước 1 đã tràn, phép modulo ở bước 3 không thể khôi phục các bit đã mất.

### Phương án xử lý

- Dùng kiểu rộng hơn nếu nó chứa được tích tối đa.
- Dùng số nguyên độ dài tùy ý (big integer).
- Dùng thuật toán nhân modulo an toàn không tạo tích vượt giới hạn.
- Dùng kỹ thuật giảm nhanh như Barrett hoặc Montgomery khi mô hình và điều kiện phù hợp.

Không được giả định kiểu dữ liệu rộng hơn luôn có sẵn trên mọi nền tảng. Hãy kiểm tra giới hạn kiểu số và ngữ nghĩa tràn của ngôn ngữ.

## 17. Nhân modulo bằng cộng và nhân đôi

Nếu không có kiểu số đủ rộng để chứa tích \(xy\), có thể tính \(xy\bmod m\) bằng phương pháp cộng và nhân đôi.

Với \(0\le x,y<m\), biểu diễn \(y\) theo nhị phân. Duy trì result là tổng các phần đã chọn modulo \(m\), x là giá trị \(x_0\cdot2^i\bmod m\), còn y là phần số mũ nhị phân chưa xử lý.

### Pseudocode

~~~text
MUL-MOD-ADD-DOUBLE(x, y, m):
    require 0 <= x < m
    require 0 <= y < m
    require m > 0

    result = 0

    while y > 0:
        if y is odd:
            result = ADD-MOD(result, x, m)

        x = ADD-MOD(x, x, m)
        y = floor(y / 2)

    return result
~~~

### Tính đúng đắn

Bất biến sau mỗi bước là:

\[
result+x\cdot y\equiv x_0y_0\pmod m,
\]

với \(x_0,y_0\) là hai đầu vào ban đầu. Nếu \(y\) lẻ, ta chuyển một phần \(x\) sang result; sau đó thay \(x\) bằng \(2x\) và \(y\) bằng \(\lfloor y/2\rfloor\). Tổng đồng dư không đổi. Khi \(y=0\), ta có \(result\equiv x_0y_0\pmod m\).

### Chi phí

Vòng lặp chạy \(O(\ell(y))\) lần. Trên số nguyên cố định đủ rộng, phép cộng và so sánh có thể là \(O(1)\) theo mô hình từ máy. Trên số nguyên lớn \(b\)-bit, mỗi phép cộng modulo cần \(O(b)\) thao tác bit, nên cận đơn giản là \(O(b\ell(y))\).

Phương pháp này tránh tích \(2b\)-bit nhưng có thể chậm hơn phép nhân phần cứng hoặc thuật toán nhân nhanh.

## 18. Rút gọn nhanh bằng Barrett và Montgomery

Trong các ứng dụng thực hiện rất nhiều phép nhân modulo với cùng môđun, chi phí chia dư lặp lại có thể đáng kể. Một số kỹ thuật tiền xử lý giúp thay phép chia tổng quát bằng các phép nhân, dịch bit và hiệu chỉnh.

### Barrett reduction

Barrett reduction tiền tính một giá trị xấp xỉ nghịch đảo của môđun theo cơ số lũy thừa của hai. Khi có tích cần rút gọn, thuật toán dùng phép nhân với hằng số đã chuẩn bị để ước lượng thương, rồi hiệu chỉnh số dư bằng một số phép trừ.

Ý tưởng:

- Tiền xử lý một lần cho môđun \(m\).
- Dùng giá trị tiền tính để ước lượng thương của \(x/m\).
- Trừ bội ước lượng của \(m\).
- Hiệu chỉnh để thu số dư chuẩn.

Chi tiết cận phụ thuộc độ rộng toán hạng và cách chọn cơ số. Không nên dùng một công thức Barrett mà chưa kiểm tra điều kiện giới hạn của tích và thương xấp xỉ.

### Montgomery multiplication

Montgomery multiplication biểu diễn số theo một hệ dư đặc biệt dựa trên \(R\), thường chọn \(R=2^w\) sao cho \(\gcd(R,m)=1\). Phép nhân trong biểu diễn Montgomery cho phép rút gọn bằng thao tác trên từ và dịch bit, tránh phép chia tổng quát ở mỗi lần nhân.

Kỹ thuật này thường phù hợp khi môđun cố định qua nhiều phép nhân, môđun lẻ để thỏa điều kiện phổ biến của Montgomery, và có nhiều phép lũy thừa modulo hoặc phép nhân lặp. Chi phí chuyển đổi vào/ra biểu diễn Montgomery cần được bù bởi số phép toán tiếp theo.

Barrett và Montgomery tối ưu hằng số hoặc cải thiện cách thực hiện phép rút gọn trong một mô hình cụ thể. Khi phân tích độ phức tạp bit, vẫn phải tính số bit của các toán hạng, chi phí nhân và chi phí tiền xử lý.

## 19. Mô hình số nguyên cố định và số nguyên lớn

### Số nguyên độ rộng cố định

Một kiểu số \(w\)-bit chỉ biểu diễn được một miền giá trị hữu hạn. Phép toán có thể báo lỗi khi vượt giới hạn, bão hòa ở giá trị cực đại/cực tiểu, quấn vòng theo modulo \(2^w\), hoặc có hành vi không xác định trong một số ngôn ngữ và trường hợp.

Phải xem tài liệu ngôn ngữ và kiểu dữ liệu đang dùng. Không được giả định mọi kiểu số đều xử lý tràn giống nhau.

### Số nguyên độ dài tùy ý

Big integer mở rộng số bit khi cần. Phép nhân, chia và modulo trả về kết quả toán học chính xác, nhưng thời gian và bộ nhớ phụ thuộc độ dài toán hạng.

Nếu một phép modulo nhận số \(n\)-bit và môđun \(b\)-bit, chi phí không còn là hằng số. Phân tích phải dùng cận số học bit phù hợp.

| Tình huống | Mô hình phù hợp |
|---|---|
| Bộ đếm và chỉ số luôn nằm trong từ máy | RAM từ máy |
| Đầu vào là số nguyên rất lớn | Độ phức tạp bit |
| Thuật toán mật mã xử lý khóa lớn | Độ phức tạp bit và mô hình triển khai số học lớn |
| Chỉ phân tích số phép toán trừu tượng | Mô hình số học đã được nêu rõ |
| Cần đo hiệu năng CPU thực tế | Benchmark trên kiểu dữ liệu và phần cứng cụ thể |

## 20. Ví dụ tổng hợp: tính \(a^e\bmod m\) với đầu vào lớn

Giả sử \(a\) có \(N\) bit, \(e\) có \(L\) bit, \(m\) có \(b\) bit và \(m>1\). Ta muốn tính \(a^e\bmod m\).

### Bước 1: chuẩn hóa cơ số

Tính \(a_0=a\bmod m\). Với phép chia dư phổ thông, nếu \(N\ge b\), chi phí có cận \(O(Nb)\). Kết quả \(a_0\) có tối đa \(b\) bit.

### Bước 2: lũy thừa nhị phân

Chạy thuật toán bình phương và nhân trên \(a_0\). Số vòng lặp là \(L\), vì số mũ có \(L\) bit. Mỗi phép nhân modulo xử lý hai số dư dưới \(m\), tạo tích tối đa khoảng \(2b\) bit rồi rút gọn.

### Bước 3: tổng chi phí

Với phép nhân và chia phổ thông, mỗi phép nhân modulo tốn \(O(b^2)\). Có \(O(L)\) phép nhân modulo, nên:

\[
\boxed{T(N,L,b)=O(Nb+Lb^2).}
\]

Đây là cận đơn giản theo mô hình chia và nhân phổ thông. Nếu dùng thuật toán số học nhanh, thay các hạng tương ứng bằng cận \(M\) và \(D\) phù hợp.

### Bộ nhớ

Thuật toán giữ một số lượng hằng các số có tối đa khoảng \(2b\) bit trong mỗi phép nhân, cùng số mũ \(L\) bit. Vì vậy bộ nhớ phụ có thể được giữ ở mức \(O(L+b)\) bit, ngoài vùng làm việc của phép nhân/chia. Thuật toán không cần lưu toàn bộ \(a^e\).

## 21. Quy trình phân tích một biểu thức modulo

Khi đọc một công thức hoặc đoạn mã có phép lấy dư, hãy làm theo các bước sau:

1. **Xác định môđun:** kiểm tra \(m\ne0\), và nếu dùng số dư chuẩn Euclid thì quy ước \(m>0\).
2. **Ghi độ dài đầu vào:** đặt \(n=\ell(a)\), \(b=\ell(m)\), cùng độ dài các toán hạng khác.
3. **Xác định ngữ nghĩa dấu:** kiểm tra toán tử remainder của ngôn ngữ và chuẩn hóa nếu cần.
4. **Theo dõi từng phép toán:** tính số bit của tổng, tích, thương và số dư trước/sau mỗi bước.
5. **Xác định điểm rút gọn:** xem có lấy modulo sau từng phép nhân/cộng hay chỉ ở cuối.
6. **Chọn thuật toán số học:** phép chia phổ thông, nhân phổ thông, nhân nhanh, Barrett, Montgomery hoặc cộng-nhân-đôi.
7. **Tính chi phí bit:** cộng chi phí của từng phép toán theo độ dài toán hạng tại thời điểm thực hiện.
8. **Kiểm tra tràn:** xác định kiểu dữ liệu có chứa được giá trị trung gian hay không.
9. **Phân tích bộ nhớ:** tính số bit cần lưu cho toán hạng và vùng làm việc.
10. **Nêu giả thiết:** ghi rõ cận là theo bit, từ máy, xấu nhất hay kỳ vọng.

### Mẫu trình bày

“Đặt \(b=\ell(m)\). Trước mỗi phép nhân, hai toán hạng đã được chuẩn hóa vào khoảng \([0,m-1]\), nên tích có tối đa \(2b\) bit. Dùng phép nhân và chia phổ thông, mỗi phép nhân modulo cần \(O(b^2)\) thao tác bit. Thuật toán thực hiện \(O(\ell(e))\) phép nhân modulo, nên phần lũy thừa tốn \(O(\ell(e)b^2)\) bit operations, cộng chi phí rút gọn cơ số đầu vào.”

## 22. Những lỗi thường gặp

**Coi phép lấy dư luôn là \(O(1)\).** Chỉ phù hợp trong mô hình từ máy cố định. Với số nguyên lớn, chi phí phụ thuộc số bit.

**Chỉ xét số dư cuối cùng.** Tích trước modulo có thể cần gần gấp đôi số bit của môđun.

**Nhân trước rồi mới rút gọn.** Nếu tích tràn kiểu số cố định, phép modulo sau đó không khôi phục được kết quả đúng.

**Không chuẩn hóa số âm.** Các ngôn ngữ có thể khác nhau về dấu của phần dư. Hãy nêu quy ước và đưa kết quả về \([0,m-1]\) nếu cần.

**Quên điều kiện môđun khác không.** Chia dư cho \(0\) không được định nghĩa.

**Cho rằng số dư có b bit đồng nghĩa phép tính chỉ xử lý b bit.** Số bị chia có thể dài \(n\) bit; chi phí lấy dư vẫn phụ thuộc \(n\).

**Bỏ qua kích thước thương.** Khi phân tích phép chia, thương có thể dài nhiều bit và thuật toán chia phải xác định các bit thương hoặc tương đương.

**Tính lũy thừa trực tiếp.** Giá trị \(a^e\) có thể có số bit tỷ lệ với \(e\), trong khi lũy thừa nhị phân giữ các số dư nhỏ.

**Rút gọn sau quá ít bước.** Trong tích nhiều thừa số hoặc tổng nhiều tích, bộ tích lũy có thể lớn nhanh. Hãy rút gọn thường xuyên khi tính chất đồng dư cho phép.

**Chia trong đồng dư mà không kiểm tra khả nghịch.** Chỉ được khử một thừa số khi nó có nghịch đảo modulo, tương đương nguyên tố cùng nhau với môđun.

**Nhầm số bit với giá trị số học.** Một vòng lặp \(m\) lần không phải là đa thức theo \(\ell(m)\) nếu \(m\) được mã hóa nhị phân và có thể rất lớn.

**Dùng cận thời gian mà không nêu thuật toán số học.** Cận nhân/chia phụ thuộc thuật toán phổ thông hay nhanh và độ dài toán hạng.

## 23. Bài tập tự kiểm tra

### Bài 1 — Định nghĩa modulo

Với \(m>0\), điều kiện nào xác định số dư Euclid \(r=a\bmod m\)?

**Đáp án:**

\[
a=qm+r,\qquad0\le r<m
\]

với \(q,r\) là các số nguyên duy nhất thỏa mãn điều kiện.

### Bài 2 — Số bit của số dư

Môđun \(m\) có \(b\) bit. Số dư chuẩn \(r\) cần tối đa bao nhiêu bit?

**Đáp án:** Không quá \(b\) bit vì \(0\le r<m<2^b\).

### Bài 3 — Kích thước tích

Hai số đều có \(b\) bit. Tích của chúng cần tối đa bao nhiêu bit?

**Đáp án:** Không quá \(2b\) bit.

### Bài 4 — Chi phí chia dư

Số bị chia có \(n\) bit, số chia có \(b\) bit. Cận đơn giản của phép chia nhị phân phổ thông là gì?

**Đáp án:** \(O(nb)\) thao tác bit khi \(n\ge b\), vì có \(n\) bước xử lý bit và mỗi bước so sánh/trừ tối đa \(O(b)\) bit.

### Bài 5 — Modulo số âm

Theo phép chia Euclid, \(-29\bmod6\) bằng bao nhiêu?

**Đáp án:** \(1\), vì \(-29=(-5)\cdot6+1\) và \(0\le1<6\).

### Bài 6 — Rút gọn trước khi nhân

Vì sao có thể thay \(ab\bmod m\) bằng \(((a\bmod m)(b\bmod m))\bmod m\)?

**Đáp án:** Vì phép đồng dư bảo toàn phép nhân; thay một số bằng số đồng dư với nó không làm đổi lớp dư của tích.

### Bài 7 — Kích thước tích sau chuẩn hóa

Hai số dư đều nhỏ hơn môđun \(m\) có \(b\) bit. Tích trước modulo có thể cần bao nhiêu bit?

**Đáp án:** Tối đa khoảng \(2b\) bit.

### Bài 8 — Lũy thừa nhị phân

Số mũ \(e\) có \(L\) bit. Thuật toán bình phương và nhân cần bao nhiêu phép nhân modulo?

**Đáp án:** \(O(L)\), vì mỗi vòng xử lý một bit số mũ và thực hiện tối đa hai phép nhân modulo.

### Bài 9 — Độ phức tạp lũy thừa modulo

Nếu một phép nhân modulo \(b\)-bit tốn \(O(b^2)\), lũy thừa modulo với số mũ \(L\)-bit tốn bao nhiêu?

**Đáp án:** \(O(Lb^2)\), cộng chi phí chuẩn hóa cơ số đầu vào.

### Bài 10 — Tràn số

Vì sao tích \(x\cdot y\) lấy modulo \(m\) có thể sai dù kết quả toán học nhỏ hơn \(m\)?

**Đáp án:** Tích có thể tràn trước khi phép lấy dư được thực hiện. Phần dư được tính từ giá trị đã tràn, không phải tích toán học thật.

### Bài 11 — Nghịch đảo modulo

Khi nào \(a\) có nghịch đảo modulo \(m\)?

**Đáp án:** Khi và chỉ khi \(\gcd(a,m)=1\).

### Bài 12 — Nhân modulo không tràn

Phương pháp cộng và nhân đôi cần số vòng lặp tỷ lệ với đại lượng nào?

**Đáp án:** Số bit của toán hạng nhân \(y\), tức \(O(\ell(y))\), vì mỗi vòng dịch phải \(y\) một bit.

## 24. Tiêu chí hoàn thành bài học

Bạn đã nắm được phép modulo và kích thước giá trị trung gian khi có thể:

- Định nghĩa số dư Euclid và xử lý đúng môđun dương.
- Phân biệt modulo toán học với remainder có dấu trong ngôn ngữ lập trình.
- Tính số bit của số dư, thương, tổng và tích.
- Giải thích chi phí phép chia dư trong mô hình độ phức tạp bit.
- Phân biệt giả định \(O(1)\) của từ máy với số nguyên lớn.
- Dùng tính chất đồng dư để rút gọn toán hạng trước khi nhân.
- Phân tích phép nhân modulo theo kích thước tích trung gian.
- Phân tích lũy thừa modulo theo số bit của số mũ và môđun.
- Nhận diện tràn số trước bước lấy dư.
- Mô tả phương pháp cộng-nhân-đôi để nhân modulo an toàn.
- Giải thích vai trò của thuật toán Euclid và nghịch đảo modulo.
- Viết cận thời gian và bộ nhớ theo số bit của các toán hạng.

Phép modulo đưa kết quả về một khoảng nhỏ, nhưng không tự động làm cho phép tính trở nên rẻ. Muốn phân tích chính xác, hãy theo dõi độ dài bit của từng toán hạng và giá trị trung gian trước khi rút gọn, chọn mô hình chi phí phù hợp, và bảo đảm kiểu số có thể biểu diễn tích hoặc có một thuật toán thay thế an toàn.
