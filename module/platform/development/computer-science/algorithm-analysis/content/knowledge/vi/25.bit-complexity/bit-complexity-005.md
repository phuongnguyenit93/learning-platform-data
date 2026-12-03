# Chia, lấy dư và chi phí phụ thuộc độ dài toán hạng

Trong nhiều bài toán, ta thường viết phép chia hoặc lấy dư như một thao tác có chi phí hằng số. Cách tính đó phù hợp với mô hình máy có từ kích thước cố định khi các toán hạng vừa trong một từ máy. Nhưng khi số nguyên có thể dài hàng trăm hoặc hàng triệu bit, phép chia phải xử lý nhiều bit của cả số bị chia và số chia. Khi ấy, chi phí phụ thuộc vào độ dài biểu diễn của toán hạng.

Độ phức tạp bit (bit complexity) đếm số thao tác trên bit hoặc trên các từ máy có độ dài được xác định. Với phép chia số nguyên không âm, thuật toán chia nhị phân kiểu phổ thông có thể cần thời gian bậc hai theo số bit khi hai toán hạng có độ dài tương đương. Phép lấy dư thường được tính cùng chi phí với phép chia vì cả hai cần xác định phần dư sau khi tìm thương.

Sau bài học, người học có thể:

- Xác định độ dài bit của số nguyên và phân biệt giá trị số với kích thước biểu diễn.
- Phân biệt mô hình unit-cost và mô hình bit-cost khi phân tích số học nguyên lớn.
- Mô tả thuật toán chia dài nhị phân và phân tích chi phí theo độ dài số bị chia, số chia.
- Giải thích vì sao phép lấy dư có cùng bậc chi phí với phép chia trong các thuật toán thông dụng.
- Phân tích chi phí khi chia cho số nhỏ, chia hai số lớn và thực hiện nhiều phép chia.
- Tính chi phí bit của thuật toán Euclid tìm ước chung lớn nhất.
- Nhận biết chi phí đọc, ghi và biểu diễn kết quả cũng phụ thuộc số bit.

## 1. Giá trị số và độ dài biểu diễn

Một số nguyên lớn có thể có giá trị rất lớn nhưng số bit cần để biểu diễn chỉ tăng theo logarithm của giá trị. Với số nguyên không âm \(x\), độ dài biểu diễn nhị phân là:

\[
\ell(x)=
\begin{cases}
1, & x=0,\\
\lfloor\log_2 x\rfloor+1, & x>0.
\end{cases}
\]

Nếu \(x\) có \(b\) bit thì:

\[
2^{b-1}\le x<2^b
\]

với \(b\ge1\), ngoại trừ cách quy ước riêng cho số 0.

Ví dụ:

| Số nguyên | Biểu diễn nhị phân | Số bit |
|---:|---|---:|
| 13 | 1101 | 4 |
| 255 | 11111111 | 8 |
| 256 | 100000000 | 9 |
| 1.000.000 | 11110100001001000000 | 20 |

Một thuật toán chạy \(O(x)\) theo giá trị số có thể rất chậm khi \(x\) được mã hóa bằng nhị phân, vì đầu vào chỉ cần \(\Theta(\log x)\) bit. Khi phân tích số học nguyên lớn, nên dùng \(b=\ell(x)\) làm tham số kích thước.

Với hai toán hạng \(a\) và \(d\), đặt:

- \(b=\ell(a)\): số bit của số bị chia.
- \(c=\ell(d)\): số bit của số chia.

Khi \(a\ge0\), \(d>0\), ta có \(c\le b\) nếu \(d\le a\). Nếu \(d>a\), thương bằng 0 và phép chia có thể được xử lý bằng so sánh độ dài hoặc một phép so sánh số học tương đương.

## 2. Hai mô hình chi phí số học

### Mô hình unit-cost

Trong mô hình unit-cost, một phép cộng, trừ, nhân, chia hoặc lấy dư trên một số nguyên được xem là một thao tác có chi phí \(O(1)\), miễn là các giá trị nằm trong phạm vi kiểu số máy được giả định.

Mô hình này tiện khi:

- Mỗi số nguyên vừa trong một từ máy cố định.
- Bài toán chỉ cần phân tích số thao tác mức cao.
- Chi phí số học không phải yếu tố chi phối.

Nhưng nếu số nguyên có độ dài không giới hạn, giả định mỗi phép chia tốn hằng số không còn phù hợp. Một phép chia hai số hàng triệu bit không thể xử lý cùng lượng thông tin như phép chia hai số 32 bit.

### Mô hình bit-cost

Trong mô hình bit-cost, chi phí được tính theo số bit mà thuật toán phải đọc, ghi và thao tác. Cộng hai số \(b\) bit cần xử lý các vị trí bit; nhân hoặc chia phải kết hợp nhiều bước trên các phần của toán hạng.

Một số cận phổ biến với số nguyên \(b\) bit:

| Phép toán | Thuật toán phổ thông | Chi phí điển hình |
|---|---|---:|
| So sánh | So sánh độ dài rồi quét bit | \(O(b)\) |
| Cộng/trừ | Cộng/trừ có nhớ hoặc mượn | \(O(b)\) |
| Nhân | Nhân từng cặp chữ số/bit | \(O(b^2)\) |
| Chia và lấy dư | Chia dài nhị phân | \(O(b^2)\) |

Các thuật toán nhanh hơn có thể cải thiện chi phí nhân và chia. Khi nêu một cận, cần nói rõ đang dùng thuật toán phổ thông hay thuật toán số học nhanh.

## 3. Bài toán chia nguyên

Với số bị chia \(a\ge0\) và số chia \(d>0\), phép chia Euclid tìm hai số nguyên \(q,r\) sao cho:

\[
a=qd+r,\qquad 0\le r<d.
\]

Trong đó:

- \(q=\lfloor a/d\rfloor\) là thương.
- \(r=a\bmod d\) là phần dư.

Ví dụ:

\[
137=9\cdot15+2.
\]

Do đó \(137/15\) có thương nguyên 9 và phần dư 2.

Đối với số nguyên có dấu, các ngôn ngữ lập trình có thể quy định phép chia làm tròn về 0 và phần dư mang dấu của số bị chia. Quy ước đó không phải lúc nào cũng giống phép chia Euclid với phần dư không âm. Khi chứng minh thuật toán, cần nêu rõ quy ước dấu; phần phân tích chi phí bit thường xét trị tuyệt đối của toán hạng.

## 4. Ý tưởng chia dài nhị phân

Chia dài nhị phân xử lý các bit của số bị chia từ trái sang phải. Ta duy trì phần dư tạm thời \(r\). Khi đọc thêm một bit \(x_i\), cập nhật:

\[
r'=2r+x_i.
\]

Nếu \(r'\ge d\), trừ \(d\) và ghi bit thương tương ứng bằng 1; nếu không, giữ \(r'\) và ghi bit thương bằng 0.

Giả mã khái quát:

    binaryDivide(a, d):
        require d > 0
        qBits = empty bit sequence
        r = 0

        for each bit x of a from most significant to least:
            r = 2 * r + x
            if r >= d:
                r = r - d
                qBits.append(1)
            else:
                qBits.append(0)

        return (integer represented by qBits, r)

Sau khi xử lý một tiền tố của số bị chia, bất biến là tiền tố đó bằng thương tạm nhân với \(d\), cộng phần dư tạm. Việc thêm bit tiếp theo nhân giá trị tiền tố với 2 rồi cộng bit mới, nên cập nhật \(r\) và \(q\) giữ nguyên bất biến. Cuối cùng thu được \(a=qd+r\) với \(0\le r<d\).

Trong cách mô tả trên, phép nhân với 2 là dịch trái một bit; với thương, ta chỉ nối thêm bit kết quả vào chuỗi bit thay vì thực hiện phép nhân số nguyên lớn ở mỗi vòng. Việc so sánh và trừ \(d\) vẫn có chi phí phụ thuộc độ dài của phần dư.

## 5. Phân tích chi phí theo độ dài hai toán hạng

Giả sử số bị chia có \(b\) bit và số chia có \(c\) bit, với \(1\le c\le b\). Chia dài xử lý \(b\) bit của số bị chia. Mỗi bước có thể cần:

- Dịch phần dư và thêm một bit: chi phí tỷ lệ với độ dài phần dư.
- So sánh phần dư với số chia.
- Trừ số chia nếu phần dư đủ lớn.
- Ghi một bit của thương.

Phần dư luôn nhỏ hơn \(d\) sau mỗi bước hoàn chỉnh, nên có không quá \(c\) bit. Phần cập nhật và so sánh/trừ trong một bước có chi phí \(O(c)\) với biểu diễn bit thông thường. Có \(b\) bước, do đó:

\[
T_{\mathrm{divide}}(b,c)=O(bc).
\]

Khi hai toán hạng có độ dài cùng bậc, \(c=\Theta(b)\), ta được:

\[
T_{\mathrm{divide}}(b,b)=O(b^2).
\]

Đây là cận của thuật toán chia dài phổ thông. Nếu \(d\) rất nhỏ, chẳng hạn vừa trong một từ máy, có thể chia theo từng khối bit và đạt chi phí tuyến tính theo số khối, thường là \(O(b)\) trong mô hình từ máy cố định.

Nếu \(d>a\), thương bằng 0 và phần dư là \(a\). Thuật toán có thể nhận ra điều này sau một phép so sánh; chi phí so sánh tổng quát là \(O(\max(b,c))\), vì phải xét độ dài của cả hai toán hạng.

## 6. Vì sao lấy dư có cùng bậc chi phí?

Phép lấy dư yêu cầu tìm \(r=a\bmod d\). Trong thuật toán chia dài, phần dư được duy trì xuyên suốt quá trình xác định thương. Vì vậy, có thể tính cả thương và phần dư trong cùng một lượt chia với cận \(O(bc)\).

Nếu chỉ cần phần dư, vẫn cần xử lý đủ thông tin để xác định số lần trừ \(d\) tương ứng với các bit của thương. Thuật toán chuyên biệt có thể tránh lưu toàn bộ thương, nhưng không loại bỏ chi phí xử lý các bit của số bị chia và số chia.

Với thuật toán chia phổ thông:

\[
T_{\mathrm{mod}}(b,c)=O(bc).
\]

Khi \(b\) và \(c\) cùng bậc:

\[
T_{\mathrm{mod}}(b)=O(b^2).
\]

Không nên xem phép lấy dư là \(O(1)\) chỉ vì toán tử trong mã nguồn có một ký hiệu. Chi phí phụ thuộc kích thước biểu diễn của toán hạng.

## 7. Chia cho một số nhỏ

Nếu số chia vừa trong một từ máy có \(w\) bit cố định, ta có thể xử lý số bị chia theo từng khối \(w\) bit. Mỗi bước kết hợp phần dư hiện tại với khối tiếp theo, rồi thực hiện phép chia một số có tối đa khoảng \(2w\) bit cho số chia \(w\) bit.

Vì \(w\) là hằng số của mô hình, mỗi khối có chi phí \(O(1)\). Số khối tỷ lệ với \(b/w\), nên:

\[
T_{\mathrm{divide\ by\ word}}(b)=O(b).
\]

Ví dụ, để chia một số nguyên lớn cho 10 hoặc 1.000.000.007, thư viện số nguyên lớn thường quét các khối từ cao xuống thấp, duy trì phần dư nhỏ ở mỗi bước.

Điều này không mâu thuẫn với cận \(O(b^2)\) của phép chia hai số \(b\) bit. Khi số chia chỉ có độ dài hằng số, chi phí mỗi bước nhỏ hơn nhiều. Cần phân biệt:

- Chia số \(b\) bit cho số \(c\) bit: cận phổ thông \(O(bc)\).
- Chia số \(b\) bit cho số có độ dài cố định: \(O(b)\).
- Chia hai số đều \(b\) bit: \(O(b^2)\).

## 8. Thuật toán chia nhanh

Chia dài không phải cách nhanh nhất khi số nguyên rất lớn. Các thư viện số học có thể dùng phép nhân nhanh, ước lượng nghịch đảo và hiệu chỉnh thương để giảm số phép toán bit.

Gọi \(M(b)\) là chi phí nhân hai số \(b\) bit. Với các thuật toán chia nhanh, có thể đạt cận cùng bậc với phép nhân:

\[
T_{\mathrm{divide}}(b)=O(M(b))
\]

trong các mô hình và thuật toán phù hợp. Nếu dùng phép nhân phổ thông \(M(b)=O(b^2)\), ta quay về cận bậc hai. Nếu dùng các thuật toán nhân nhanh, phép chia cũng có thể nhanh hơn bậc hai về mặt tiệm cận.

Một số cận nhân thường gặp:

- Nhân phổ thông: \(O(b^2)\).
- Karatsuba: \(O(b^{\log_2 3})\), xấp xỉ \(O(b^{1.585})\).
- Các thuật toán nhân nhanh hơn có thể tiến gần \(O(b\log b)\) nhân các thừa số logarithm chậm hơn tùy thuật toán và miền kích thước.

Không cần giả định mọi thư viện đều dùng cùng một thuật toán. Chúng thường chuyển ngưỡng giữa nhiều phương pháp tùy độ dài toán hạng. Khi phân tích một chương trình cụ thể, cần dựa vào mô hình số học hoặc thư viện được dùng.

## 9. Kích thước thương và phần dư

Nếu \(a\) có \(b\) bit và \(d>0\) có \(c\) bit:

- Phần dư \(r\) luôn nhỏ hơn \(d\), nên có không quá \(c\) bit.
- Nếu \(a\ge d\), thương \(q\) có không quá \(b-c+1\) bit.
- Nếu \(a<d\), thương bằng 0.

Do đó, kết quả phép chia không nhất thiết có cùng độ dài với số bị chia. Khi chỉ cần phần dư, đầu ra có kích thước không quá \(c\) bit. Khi cần thương và phần dư, tổng số bit đầu ra có thể được chặn bởi \(O(b)\).

Chi phí ghi kết quả cũng phải được tính. Nếu chương trình in một số nguyên \(b\) bit dưới dạng nhị phân, riêng việc xuất cần \(\Omega(b)\) thời gian. Nếu in dưới dạng thập phân, số chữ số là \(\Theta(b)\) vì \(\log_{10}2\) là hằng số, nhưng chuyển đổi cơ số cũng có chi phí tính toán cần được xem xét.

## 10. Nhiều phép chia và lấy dư trong một thuật toán

Giả sử thuật toán thực hiện \(k\) phép chia trên các toán hạng có độ dài tối đa \(b\) bit. Với chia dài phổ thông:

\[
T_{\mathrm{total}}=O(kb^2).
\]

Nếu mỗi phép chia có độ dài khác nhau \(b_i,c_i\), biểu thức chi tiết hơn là:

\[
T_{\mathrm{total}}=O\left(\sum_{i=1}^{k}b_i c_i\right).
\]

Không nên lấy số lần gọi toán tử chia làm toàn bộ chi phí. Hai vòng lặp có cùng \(k\) phép chia nhưng một vòng chia các số 32 bit, vòng kia chia các số hàng triệu bit có thể có chi phí rất khác.

Nếu toán hạng giảm dần qua các vòng, có thể cộng chi phí theo kích thước thực tế từng vòng thay vì nhân \(k\) với cận lớn nhất. Đây là cách thường dùng khi phân tích thuật toán Euclid.

## 11. Thuật toán Euclid và chi phí bit

Thuật toán Euclid tìm ước chung lớn nhất của hai số nguyên dương:

    gcd(a, b):
        while b != 0:
            r = a mod b
            a = b
            b = r
        return a

Mỗi vòng lặp thực hiện phép lấy dư. Sau bước:

\[
(a,b)\leftarrow(b,a\bmod b),
\]

giá trị mới của số thứ hai nhỏ hơn \(b\). Vì vậy dãy số giảm và thuật toán kết thúc.

### Số vòng lặp

Trường hợp có nhiều vòng nhất xảy ra với các số Fibonacci liên tiếp. Nếu:

\[
(a,b)=(F_{k+1},F_k),
\]

thì các phần dư lần lượt tạo ra các số Fibonacci nhỏ hơn:

\[
F_{k+1}\bmod F_k=F_{k-1}.
\]

Số Fibonacci tăng theo hàm mũ theo chỉ số:

\[
F_k=\Theta(\varphi^k),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Vì vậy, nếu đầu vào có tối đa \(b\) bit, chỉ số Fibonacci lớn nhất có thể là \(O(b)\). Số vòng lặp của Euclid là \(O(b)\).

### Tổng chi phí bit

Nếu dùng cận chia phổ thông \(O(b_i c_i)\) cho từng vòng, độ dài các toán hạng giảm dần theo quá trình Euclid. Một cận đơn giản là có \(O(b)\) vòng và mỗi vòng không quá \(O(b^2)\), cho cận thô \(O(b^3)\). Cận này đúng nhưng lỏng.

Với các trường hợp có nhiều vòng, các phần dư giảm theo quy luật Fibonacci: sau một số vòng hằng số, độ dài bit giảm ít nhất một lượng hằng số. Nếu chặn mỗi phép chia theo bình phương độ dài lớn nhất của toán hạng trong vòng đó, tổng chi phí có dạng:

\[
O(b^2+(b-1)^2+\cdots+1^2)=O(b^3)
\]

với cách cộng cận bình phương theo từng độ dài bit giảm từng đơn vị. Đây vẫn là cận bảo thủ \(O(b^3)\) của cách phân tích này, không phải khẳng định cận chặt nhất cho mọi cài đặt Euclid. Muốn khẳng định cận tốt hơn cần phân tích chính xác chi phí chia theo độ dài thương và phần dư ở từng vòng, hoặc nêu thuật toán GCD nhanh cụ thể. Không thể suy ra cận chặt hơn chỉ từ số vòng lặp.

## 12. Phân biệt chi phí theo giá trị và theo số bit

Giả sử \(a\) và \(d\) đều xấp xỉ \(2^b\). Giá trị của chúng tăng theo hàm mũ của \(b\), nhưng biểu diễn chỉ dài \(b\) bit.

Một vòng lặp thực hiện \(a\) lần chia có thể có thời gian rất lớn theo số bit vì \(a\) có thể gần \(2^b\). Ngược lại, một thuật toán thực hiện \(b\) phép chia trên số \(b\) bit có thể có cận đa thức theo độ dài biểu diễn.

Ví dụ:

- Lặp từ 1 đến \(a\): thời gian \(\Theta(a)=\Theta(2^b)\), là hàm mũ theo độ dài bit.
- Chia một số \(b\) bit cho một số \(b\) bit bằng chia dài: \(O(b^2)\), là đa thức theo độ dài bit.
- Thực hiện \(b\) phép chia dài trên số tối đa \(b\) bit: cận thô \(O(b^3)\).

Đây là lý do phân tích bit complexity quan trọng trong mật mã, số học chính xác, thuật toán trên số nguyên lớn và các bài toán có tham số được mã hóa nhị phân.

## 13. Phép chia trong các ngôn ngữ lập trình

Một biểu thức như:

    q = a / d
    r = a % d

có thể được biên dịch thành một hoặc nhiều lệnh máy nếu \(a,d\) vừa trong kiểu số nguyên phần cứng. Khi đó chi phí thường được mô hình hóa là hằng số theo kích thước từ máy cố định.

Với thư viện số nguyên tùy ý (arbitrary-precision integers), phép chia được cài đặt bằng thuật toán trên các mảng chữ số hoặc khối từ máy. Số khối tăng theo số bit của toán hạng, nên chi phí tăng theo độ dài biểu diễn.

Khi phân tích mã:

1. Xác định kiểu số nguyên có độ rộng cố định hay tùy ý.
2. Xác định toán hạng có thể vượt số bit của một từ máy không.
3. Nếu dùng big integer, tra mô hình chi phí của thư viện hoặc dùng cận thuật toán phù hợp.
4. Đếm số phép chia và lấy dư.
5. Ước lượng độ dài bit lớn nhất và sự thay đổi độ dài trong từng vòng.

Một thuật toán có thể dùng số phép toán số học ít nhưng vẫn chậm nếu mỗi phép toán làm việc trên số rất dài.

## 14. Chi phí số học trong thuật toán mật mã

Nhiều thuật toán mật mã thao tác với số nguyên hàng trăm hoặc hàng nghìn bit:

- RSA dùng lũy thừa modulo trên số nguyên lớn.
- Kiểm tra đồng dư thực hiện nhiều phép lấy dư.
- Thuật toán Euclid mở rộng tính ước chung lớn nhất và hệ số Bézout.
- Số học trên trường hữu hạn có thể dùng phép chia hoặc nghịch đảo modulo.

Một phép lũy thừa modulo thường được triển khai bằng bình phương và nhân có lấy dư. Nếu số mũ có \(e\) bit, thuật toán bình phương-nhân dùng \(O(e)\) phép nhân modulo. Nếu mô-đun có \(b\) bit và mỗi phép nhân modulo có chi phí \(O(M(b))\), tổng chi phí có dạng:

\[
O(e\,M(b))
\]

theo mô hình nhân nhanh, cộng chi phí khởi tạo và các thao tác phụ. Với nhân phổ thông, \(M(b)=O(b^2)\), nên cận tương ứng là \(O(eb^2)\).

Nếu số mũ cũng có \(b\) bit, cận này trở thành \(O(b^3)\) với nhân phổ thông. Cận thực tế phụ thuộc thuật toán nhân, thuật toán giảm modulo, số bit của mô-đun và cách xử lý số mũ.

## 15. Chia và lấy dư khi toán hạng có dấu

Với số âm, cần phân biệt phép chia làm tròn về 0 và phép chia Euclid. Ví dụ:

\[
-17 = (-3)\cdot 5 + (-2)
\]

theo quy tắc chia làm tròn về 0 thường gặp trong một số ngôn ngữ, trong khi phép chia Euclid với phần dư không âm viết:

\[
-17 = (-4)\cdot5+3.
\]

Hai quy ước tạo thương và phần dư khác nhau. Nếu thuật toán dùng phần dư để xác định chỉ số, phân hoạch hoặc đồng dư, sai khác này có thể làm thay đổi tính đúng đắn.

Về chi phí bit, xử lý dấu chỉ cần một lượng trạng thái hằng số bổ sung ngoài phép toán trên trị tuyệt đối. Tuy nhiên, việc chuẩn hóa phần dư về miền mong muốn có thể cần một phép cộng hoặc trừ thêm số nguyên có cùng độ dài, nên vẫn có chi phí \(O(b)\) với toán hạng \(b\) bit.

## 16. Quy trình phân tích phép chia và lấy dư

Khi gặp phép chia hoặc lấy dư trong một thuật toán, hãy làm theo các bước:

1. **Xác định mô hình số học.** Số nguyên có độ rộng cố định hay độ dài tùy ý?
2. **Đo độ dài toán hạng.** Gọi \(b\) là số bit của số bị chia và \(c\) là số bit của số chia.
3. **Xác định trường hợp đặc biệt.** Số chia bằng 0 có bị loại không? Số chia có thể nhỏ hơn số bị chia rất nhiều không?
4. **Chọn thuật toán chia.** Chia dài phổ thông, chia cho một từ máy hay thuật toán chia nhanh?
5. **Tính chi phí một phép.** Dùng \(O(bc)\), \(O(b)\) cho chia một từ, hoặc cận phù hợp với \(M(b)\).
6. **Tính số lần thực hiện.** Nếu có vòng lặp, theo dõi độ dài toán hạng qua từng vòng.
7. **Tách thương và phần dư.** Nếu chỉ cần phần dư, nêu thuật toán có thể dùng chung quá trình chia nhưng không mặc định chi phí hằng số.
8. **Tính chi phí đầu ra.** Số bit của thương, phần dư hoặc biểu diễn thập phân cũng cần được ghi.
9. **Cộng chi phí phụ.** Đọc đầu vào, chuẩn hóa dấu, cấp phát bộ nhớ cho số nguyên lớn và chuyển cơ số có thể đáng kể.
10. **Nêu cận và giả định.** Phân biệt cận của thuật toán phổ thông với cận dùng phép nhân/chia nhanh.

## 17. Những lỗi phân tích thường gặp

**Coi phép chia và lấy dư luôn là \(O(1)\).** Điều này chỉ hợp lý khi toán hạng vừa trong từ máy có độ rộng cố định. Với big integer, chi phí phụ thuộc số bit.

**Dùng giá trị số làm kích thước đầu vào.** Một số có giá trị \(2^b\) chỉ cần \(b+1\) bit. Phân tích theo giá trị có thể che giấu thời gian mũ theo độ dài biểu diễn.

**Chỉ đếm số phép chia mà không xét độ dài toán hạng.** Chia hai số 64 bit và hai số một triệu bit không có cùng chi phí.

**Cho rằng phép lấy dư rẻ hơn nhiều phép chia.** Trong thuật toán chia dài, phần dư được duy trì trong quá trình xác định thương; bậc chi phí thường giống phép chia.

**Áp dụng \(O(b^2)\) cho mọi trường hợp.** Chia cho số nhỏ có thể là \(O(b)\); hai toán hạng có độ dài khác nhau cần cận theo cả \(b\) và \(c\).

**Bỏ qua quy ước số âm.** Các ngôn ngữ có thể định nghĩa thương và phần dư khác nhau. Cần thống nhất quy ước để chứng minh tính đúng đắn.

**Nhân số vòng lặp với cận lớn nhất mà không kiểm tra kích thước giảm.** Cách đó có thể cho cận đúng nhưng lỏng. Với Euclid, độ dài toán hạng giảm qua các vòng nên cần cộng chi phí theo từng độ dài nếu muốn cận chặt.

**Bỏ qua chi phí ghi kết quả.** Xuất một số nguyên rất lớn cần thời gian ít nhất tỷ lệ với số bit hoặc số ký tự đầu ra.

## 18. Bài tập tự kiểm tra

### Bài 1. Độ dài toán hạng

Một số nguyên dương \(a\) có 1.024 bit và số chia \(d\) có 256 bit. Dùng thuật toán chia dài phổ thông, hãy nêu cận \(O(bc)\) và cận đơn giản khi hai toán hạng có cùng độ dài.

**Gợi ý:** Thay \(b=1.024\), \(c=256\) vào biểu thức; không cần tính số thao tác chính xác.

### Bài 2. Chia cho số nhỏ

Một số nguyên có 10.000 bit được chia cho một số nguyên 32 bit. Vì sao cận \(O(b)\) có thể phù hợp hơn \(O(b^2)\) khi độ rộng 32 bit được xem là hằng số?

**Gợi ý:** Xử lý theo các khối từ máy, mỗi khối có chi phí hằng số.

### Bài 3. Nhiều phép lấy dư

Một vòng lặp thực hiện \(n\) phép lấy dư, mỗi lần trên hai toán hạng tối đa \(b\) bit. Hãy viết cận tổng với phép chia dài phổ thông. Nếu độ dài toán hạng giảm dần, cần thay đổi cách cộng chi phí thế nào?

**Gợi ý:** Dùng \(O(nb^2)\) làm cận thô; cận chặt hơn cần cộng theo \(b_i,c_i\) từng vòng.

### Bài 4. Euclid

Vì sao các số Fibonacci liên tiếp tạo ra trường hợp có nhiều vòng lặp của thuật toán Euclid? Nếu đầu vào có \(b\) bit, số vòng lặp có bậc bao nhiêu?

**Gợi ý:** Mỗi phép lấy dư trên hai số Fibonacci liên tiếp trả về số Fibonacci đứng trước; giá trị Fibonacci tăng theo hàm mũ của chỉ số.

### Bài 5. Unit-cost và bit-cost

Một thuật toán thực hiện \(b\) phép chia trên số nguyên \(b\) bit. Hãy so sánh cách ước lượng trong mô hình unit-cost và bit-cost với chia dài phổ thông. Vì sao hai kết quả có thể khác bậc?

**Gợi ý:** Unit-cost tính mỗi phép chia là một thao tác; bit-cost tính chi phí xử lý các bit của toán hạng.

## 19. Kết luận

Phép chia và lấy dư trên số nguyên lớn có chi phí phụ thuộc độ dài bit của số bị chia và số chia. Với chia dài nhị phân phổ thông, cận theo hai độ dài là \(O(bc)\); khi hai toán hạng cùng cỡ, cận là \(O(b^2)\). Chia cho số có độ dài cố định có thể thực hiện trong \(O(b)\), còn thuật toán chia nhanh có thể đạt cận liên hệ với chi phí nhân nhanh \(M(b)\).

Khi phân tích một thuật toán có số học nguyên lớn, hãy thay giả định mỗi phép chia là hằng số bằng cận theo độ dài toán hạng, cộng chi phí qua mọi lần gọi và tính cả biểu diễn đầu vào/đầu ra. Cần nêu rõ mô hình số học, thuật toán chia và quy ước phần dư để kết luận vừa đúng về tính toán vừa sát với chi phí thực tế.
