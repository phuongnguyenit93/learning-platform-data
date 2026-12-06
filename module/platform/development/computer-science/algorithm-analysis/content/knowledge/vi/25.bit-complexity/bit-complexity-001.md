# Số bit của một số nguyên và tác động của dấu hoặc cách mã hóa

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Tính số bit cần thiết để biểu diễn số nguyên không âm và số nguyên có dấu.
- Giải thích vì sao số 0 và các lũy thừa của 2 cần quy ước độ dài rõ ràng.
- So sánh sign-magnitude, bù một, bù hai và mã số nguyên biến độ dài.
- Phân biệt độ dài bit với giá trị số của một số nguyên.
- Tính độ dài mã hóa của một dãy số và nhận diện chi phí dấu, dấu phân cách và header.
- Phân biệt mô hình word-RAM với mô hình độ phức tạp bit.
- Ước lượng chi phí cộng, so sánh, nhân và chia số nguyên lớn.
- Nhận diện thuật toán giả đa thức khi thời gian phụ thuộc vào giá trị số thay vì số bit.
- Phân tích ví dụ lũy thừa, giai thừa và Subset Sum dưới góc nhìn độ dài đầu vào và đầu ra.
- Trình bày giả định mã hóa khi phát biểu cận thời gian hoặc bộ nhớ.

## 1. Vì sao phải đếm số bit?

Trong phân tích thuật toán, kích thước đầu vào thường được đo bằng số ký hiệu cần đọc. Với dữ liệu số nguyên, số ký hiệu này phụ thuộc vào cách mã hóa.

Ví dụ, số nguyên dương:

\[
N=1024
\]

có biểu diễn nhị phân:

\[
1024=(10000000000)_2.
\]

Biểu diễn này cần 11 bit, dù giá trị số của \(N\) là 1024.

Một số lớn hơn rất nhiều có thể vẫn có biểu diễn ngắn. Chẳng hạn \(2^{1000}\) chỉ cần 1001 bit ở dạng nhị phân không dấu. Ngược lại, nếu viết cùng số đó bằng unary, số ký hiệu cần dùng tỷ lệ với \(2^{1000}\).

Do đó, khi nói thuật toán chạy đa thức theo kích thước đầu vào, ta phải hỏi kích thước ấy được đo bằng số bit hay bằng giá trị số. Sự khác biệt này quyết định một thuật toán có thật sự đa thức hay chỉ giả đa thức.

Độ phức tạp bit (bit complexity) đếm số thao tác trên bit hoặc trên các từ máy được quy đổi theo số bit. Nó đặc biệt quan trọng với số nguyên lớn, phân số chính xác, số học đa chính xác và các thuật toán số học.

## 2. Độ dài nhị phân của số nguyên không âm

Với số nguyên dương \(x\), độ dài biểu diễn nhị phân không dấu là:

\[
\boxed{
\ell(x)=\lfloor\log_2 x\rfloor+1
}
\]

Lý do là số có \(b\) bit nằm trong khoảng:

\[
2^{b-1}\leq x\leq2^b-1.
\]

Vì vậy, số bit tăng thêm một khi giá trị vượt qua một lũy thừa của 2.

Ví dụ:

| Giá trị \(x\) | Nhị phân | Số bit |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 3 | 11 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 15 | 1111 | 4 |
| 16 | 10000 | 5 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |

Với \(x=0\), biểu diễn chuẩn là một bit 0, nên thường quy ước:

\[
\ell(0)=1.
\]

Công thức logarit ở trên chỉ áp dụng trực tiếp cho \(x\geq1\).

Một cách tương đương để xác định độ dài là tìm số nguyên nhỏ nhất \(b\) sao cho:

\[
x<2^b.
\]

Đối với \(x>0\), số đó chính là \(\lfloor\log_2x\rfloor+1\).

## 3. Lũy thừa của 2 và ranh giới số bit

Các lũy thừa của 2 là những điểm mà độ dài nhị phân thay đổi:

\[
2^k-1
\]

có đúng \(k\) bit, còn:

\[
2^k
\]

có \(k+1\) bit.

Ví dụ:

\[
2^{10}-1=1023=(1111111111)_2
\]

cần 10 bit, trong khi:

\[
2^{10}=1024=(10000000000)_2
\]

cần 11 bit.

Vì vậy, xấp xỉ:

\[
\ell(x)=\Theta(\log(x+1)).
\]

Công thức tiệm cận này hữu ích khi phân tích thuật toán, nhưng khi cài đặt cần xử lý chính xác các trường hợp \(x=0\) và \(x\) là lũy thừa của 2.

## 4. Số nguyên âm cần mã hóa dấu

Một số nguyên có dấu cần phân biệt dấu và độ lớn. Có nhiều cách biểu diễn, và số bit cụ thể phụ thuộc vào quy ước.

Ba cách biểu diễn cổ điển là:

- Sign-magnitude: một bit dấu và phần trị tuyệt đối.
- Bù một (one's complement): số âm tạo bằng cách đảo các bit của số dương.
- Bù hai (two's complement): số âm tạo bằng cách lấy bù một rồi cộng 1.

Trong các hệ thống máy tính hiện đại, bù hai là biểu diễn số nguyên có dấu phổ biến nhất.

Không nên chỉ lấy độ dài nhị phân của trị tuyệt đối rồi khẳng định đó là số bit cần thiết trong mọi biểu diễn có dấu. Bit dấu, miền biểu diễn và quy tắc mã hóa đều ảnh hưởng đến độ rộng.

## 5. Sign-magnitude

Trong sign-magnitude, một bit riêng biểu thị dấu:

- 0 biểu thị không âm.
- 1 biểu thị âm.
- Các bit còn lại biểu diễn trị tuyệt đối.

Ví dụ với độ rộng 5 bit:

| Giá trị | Biểu diễn sign-magnitude |
|---:|---|
| +5 | 00101 |
| -5 | 10101 |
| +3 | 00011 |
| -3 | 10011 |

Nếu dùng một bit dấu riêng và phần trị tuyệt đối có \(b\) bit, tổng độ rộng là \(b+1\) bit.

Cách biểu diễn này có hai mã cho số 0 trong dạng cố định:

- +0: bit dấu 0, phần trị tuyệt đối 0.
- -0: bit dấu 1, phần trị tuyệt đối 0.

Hai mã có cùng giá trị toán học, nên xử lý số học phải có quy tắc chuẩn hóa. Đây là một nhược điểm của sign-magnitude.

## 6. Bù một và bù hai

### 6.1. Bù một

Trong bù một, số âm thu được bằng cách đảo mọi bit của biểu diễn số dương có cùng độ rộng.

Ví dụ với 4 bit:

\[
+5=0101.
\]

Đảo bit:

\[
-5=1010.
\]

Bù một cũng có hai cách biểu diễn số 0: toàn bit 0 và toàn bit 1.

### 6.2. Bù hai

Trong bù hai, số âm được tạo bằng cách đảo bit rồi cộng 1.

Với 4 bit:

\[
+5=0101.
\]

Đảo bit:

\[
1010.
\]

Cộng 1:

\[
-5=1011.
\]

Với độ rộng \(w\), miền số nguyên có dấu của bù hai là:

\[
\boxed{
-2^{w-1}\leq x\leq2^{w-1}-1.
}
\]

Miền âm có thêm một giá trị so với miền dương. Chẳng hạn, số nguyên có dấu 4 bit biểu diễn từ \(-8\) đến \(7\).

Đây là lý do độ rộng tối thiểu cho số dương và số âm có thể khác nhau.

## 7. Độ rộng bù hai tối thiểu

Với số nguyên \(x\geq0\), độ rộng bù hai tối thiểu \(w\) phải thỏa:

\[
x\leq2^{w-1}-1.
\]

Do đó:

\[
\boxed{
w=\lceil\log_2(x+1)\rceil+1
}
\]

với \(x\geq0\).

Với số nguyên \(x<0\), cần:

\[
|x|\leq2^{w-1}.
\]

Vì vậy:

\[
\boxed{
w=\lceil\log_2|x|\rceil+1
}
\]

với \(x<0\).

Các công thức này giả sử ta chọn độ rộng nhỏ nhất trong bù hai và không tính header hoặc padding của định dạng lưu trữ.

Ví dụ:

| Giá trị | Độ rộng bù hai tối thiểu | Lý do |
|---:|---:|---|
| 0 | 1 bit | Miền 1 bit chứa 0 |
| 1 | 2 bit | 1 bit chỉ chứa 0 và -1 |
| 7 | 4 bit | Miền 4 bit là -8 đến 7 |
| 8 | 5 bit | 8 không nằm trong miền 4 bit |
| -1 | 1 bit | Mã 1 bit có thể biểu diễn -1 |
| -7 | 4 bit | Miền 4 bit chứa -7 |
| -8 | 4 bit | Giá trị nhỏ nhất của miền 4 bit |
| -9 | 5 bit | -9 không nằm trong miền 4 bit |

Ta thấy:

- \(+8\) cần 5 bit.
- \(-8\) chỉ cần 4 bit.

Đây là tính bất đối xứng đặc trưng của bù hai.

## 8. Độ rộng cố định và số nguyên độ dài tùy ý

Trong phần cứng, một kiểu số nguyên thường có độ rộng cố định, chẳng hạn 8, 16, 32 hoặc 64 bit.

Nếu dùng số nguyên có dấu 32 bit bù hai, miền biểu diễn là:

\[
-2^{31}\leq x\leq2^{31}-1.
\]

Nếu phép tính vượt miền, ngôn ngữ hoặc môi trường thực thi có thể:

- Báo lỗi tràn.
- Thực hiện wraparound theo quy tắc xác định.
- Có hành vi không được bảo đảm, tùy ngôn ngữ và kiểu dữ liệu.

Ngược lại, thư viện số nguyên độ dài tùy ý (arbitrary-precision integer) có thể tăng số bit khi kết quả lớn hơn độ rộng hiện tại.

Khi phân tích thuật toán trên số nguyên độ dài tùy ý, chi phí thao tác phụ thuộc vào số bit của toán hạng. Không thể mặc định mọi phép cộng hoặc nhân đều có chi phí hằng số.

## 9. Mã hóa số nguyên biến độ dài

Một số định dạng không dành sẵn cùng một số bit cho mọi số. Chúng dùng mã biến độ dài để số nhỏ chiếm ít byte hơn.

Ví dụ, unsigned LEB128 chia biểu diễn số thành các nhóm 7 bit dữ liệu trong mỗi byte. Bit còn lại cho biết còn nhóm tiếp theo hay không.

Nếu số có độ dài nhị phân \(b\), số byte dữ liệu của unsigned LEB128 là:

\[
\left\lceil\frac b7\right\rceil
\]

với quy ước số 0 cần ít nhất một byte.

Ví dụ:

- Số nhỏ hơn \(2^7\) cần 1 byte.
- Số từ \(2^7\) đến \(2^{14}-1\) cần 2 byte.
- Số từ \(2^{14}\) đến \(2^{21}-1\) cần 3 byte.

Mã signed LEB128 cần xét thêm quy tắc mở rộng dấu. Một cách khác là dùng ZigZag để ánh xạ số âm và dương sang miền không âm trước khi mã hóa biến độ dài. Với số nguyên \(x\), một ánh xạ ZigZag thường dùng là:

\[
z(x)=
\begin{cases}
2x,&x\geq0,\\
-2x-1,&x<0.
\end{cases}
\]

Ánh xạ này đặt các số có độ lớn nhỏ, cả âm lẫn dương, gần nhau trong miền không âm; nhờ đó các số âm nhỏ không nhất thiết chiếm nhiều nhóm mã hơn chỉ vì bit dấu.

Độ dài thực tế vì thế phụ thuộc cả trị số, dấu và định dạng.

## 10. Mã hóa unary và nhị phân

Mã hóa unary biểu diễn số nguyên dương \(x\) bằng một chuỗi có độ dài tỷ lệ với \(x\), chẳng hạn \(x\) ký hiệu 1 và một dấu kết thúc.

Độ dài unary là:

\[
\ell_{\text{unary}}(x)=\Theta(x).
\]

Độ dài nhị phân là:

\[
\ell_{\text{binary}}(x)=\Theta(\log(x+1)).
\]

Ví dụ với \(x=1000\):

- Unary cần khoảng 1000 ký hiệu.
- Binary không dấu cần 10 bit.

Hai cách mã hóa không tương đương về độ dài theo một đa thức của nhau khi giá trị số không bị giới hạn. Chuyển từ unary sang binary có thể rút ngắn rất nhiều, nhưng chuyển từ binary sang unary có thể làm đầu vào phình ra theo hàm mũ của số bit ban đầu.

Đây là lý do một thuật toán đa thức theo unary có thể chỉ là giả đa thức theo binary.

## 11. Độ dài của một dãy số nguyên

Nếu đầu vào gồm nhiều số nguyên, kích thước đầu vào không chỉ là số phần tử.

Giả sử dãy có \(n\) số nguyên không âm:

\[
a_1,a_2,\ldots,a_n.
\]

Nếu mã hóa nhị phân, tổng số bit dữ liệu gần bằng:

\[
L=
\sum_{i=1}^{n}\ell(a_i)
\]

cộng thêm chi phí dấu phân cách, header, độ dài trường và metadata của định dạng.

Nếu mọi số có không quá \(b\) bit, ta có:

\[
L=O(nb).
\]

Nếu một thuật toán chạy \(O(n^2)\) theo số phần tử nhưng mỗi bước thực hiện phép toán trên số nguyên \(b\) bit, cận bit có thể lớn hơn đáng kể.

Với dữ liệu có dấu, cần cộng chi phí biểu diễn dấu hoặc sử dụng độ rộng bù hai đã bao gồm bit dấu. Không được cộng bit dấu hai lần.

## 12. Độ phức tạp bit và mô hình word-RAM

Trong mô hình word-RAM, một từ máy có độ rộng \(w\) bit và một số thao tác trên một từ được tính là \(O(1)\), với giả định toán hạng nằm trong một từ.

Mô hình này phù hợp với nhiều chương trình xử lý số nguyên máy có độ rộng cố định.

Trong mô hình bit, ta đếm các thao tác trên từng bit. Một số nguyên \(b\) bit có thể cần nhiều từ máy để lưu và xử lý nếu \(b>w\).

Nếu mỗi từ có \(w\) bit, số từ cần thiết để lưu một số \(b\) bit là:

\[
\left\lceil\frac bw\right\rceil.
\]

Phép cộng hai số dài \(b\) bit không còn là một thao tác hằng số theo bit; cần truyền carry qua các vị trí bit.

Vì vậy, khi bài toán chứa số nguyên lớn, cần nói rõ đang dùng word-RAM với số nguyên máy hay mô hình bit với số nguyên độ dài tùy ý.

## 13. Chi phí các phép toán số học cơ bản

Giả sử hai số nguyên có độ dài không vượt quá \(b\) bit. Với các thuật toán số học cổ điển:

| Phép toán | Chi phí bit điển hình |
|---|---:|
| So sánh | \(O(b)\) |
| Cộng | \(O(b)\) |
| Trừ | \(O(b)\) |
| Dịch bit và tạo kết quả tường minh | \(O(b)\) |
| Nhân kiểu phổ thông | \(O(b^2)\) |
| Chia dài kiểu phổ thông | \(O(b^2)\) |
| Lấy phần dư bằng chia dài | \(O(b^2)\) |

Các cận này giả sử toán hạng có độ dài tương đương và dùng thuật toán cơ bản. Với độ dài khác nhau, chi phí cần viết theo số bit từng toán hạng. Có các thuật toán nhân nhanh hơn bậc hai cho số rất lớn, nhưng không cần dùng chúng để hiểu mô hình cơ bản.

Điểm quan trọng là phép toán số học không có cùng chi phí. Một thuật toán thực hiện \(n\) phép nhân số nguyên lớn có thể tốn nhiều hơn rất nhiều so với \(n\) phép cộng trên số nguyên máy.

## 14. Cộng và so sánh số nguyên lớn

Để so sánh hai số không dấu có cùng độ dài:

1. So sánh số bit; số có nhiều bit hơn lớn hơn.
2. Nếu cùng độ dài, quét từ bit có trọng số cao xuống thấp.
3. Dừng ở vị trí khác nhau đầu tiên.

Trong trường hợp xấu nhất, cần xem \(O(b)\) bit.

Để cộng hai số \(b\) bit, ta cộng từ bit thấp lên bit cao và truyền carry:

~~~text
addBinary(A, B):
    carry = 0
    result = empty bit array

    for i from least significant bit to most significant bit:
        s = A[i] + B[i] + carry
        result[i] = s mod 2
        carry = floor(s / 2)

    if carry == 1:
        append carry

    return result
~~~

Mỗi vị trí dùng số phép toán hằng số, có \(b\) vị trí, nên:

\[
T_{\text{add}}(b)=O(b).
\]

Kết quả có thể cần \(b+1\) bit nếu xảy ra tràn sang bit mới.

## 15. Nhân và chia số nguyên lớn

Nhân kiểu phổ thông dùng phép nhân từng chữ số nhị phân và cộng các tích dịch trái.

Với hai số \(b\) bit, có khoảng \(b^2\) cặp bit cần xét. Do đó:

\[
T_{\text{multiply}}(b)=O(b^2).
\]

Chia dài cũng xử lý các vị trí bit của thương và phần dư. Với thuật toán cơ bản và hai toán hạng dài \(b\) bit, cận điển hình là:

\[
T_{\text{divide}}(b)=O(b^2).
\]

Các thuật toán nhanh hơn có thể cải thiện cận nhân và kéo theo cải thiện một số phép toán liên quan. Tuy nhiên, khi so sánh thuật toán, phải nêu rõ đang giả định phép nhân nào.

Một chương trình thực hiện \(O(n)\) phép nhân không tự động có thời gian \(O(n)\) trong mô hình bit. Nếu mỗi phép nhân xử lý số dài \(b(n)\) bit, cần nhân số phép toán với chi phí bit tương ứng.

## 16. Ví dụ: tính giai thừa

Xét việc tính:

\[
n!=1\cdot2\cdot3\cdots n.
\]

Giá trị giai thừa tăng rất nhanh. Theo công thức Stirling:

\[
\log_2(n!)
=
n\log_2 n-(\log_2e)n+O(\log n).
\]

Vì vậy, số bit cần để biểu diễn kết quả là:

\[
\boxed{
\ell(n!)=\Theta(n\log n).
}
\]

Ngay cả khi thuật toán có thể tính kết quả rất nhanh, nó vẫn phải xuất ra \(\Theta(n\log n)\) bit. Chỉ riêng việc ghi kết quả đã tạo cận dưới:

\[
\Omega(n\log n)
\]

bit thao tác đầu ra.

Nếu dùng cách nhân tuần tự và nhân kiểu phổ thông, ở bước nhân với \(i\), tích lũy có \(O(i\log i)\) bit còn số \(i\) chỉ có \(O(\log i)\) bit. Phép nhân hai toán hạng có độ dài lần lượt \(p\) và \(q\) bit bằng phương pháp phổ thông tốn \(O(pq)\), nên bước này tốn \(O(i\log^2 i)\). Cộng các chi phí:

\[
\sum_{i=1}^{n}O(i\log^2 i)
=
O(n^2\log^2 n).
\]

Đây là cận cho cách nhân tuần tự đơn giản dưới mô hình nhân phổ thông; các chiến lược nhân theo cây hoặc thuật toán nhân nhanh có thể cải thiện.

## 17. Ví dụ: lũy thừa và kích thước đầu ra

Xét việc tính:

\[
y=2^e.
\]

Nếu \(e\) được mã hóa nhị phân bằng \(b\) bit, thì:

\[
2^{b-1}\leq e<2^b
\]

với \(e>0\).

Kết quả \(2^e\) có đúng:

\[
e+1
\]

bit ở dạng nhị phân.

Vì \(e\) có thể gần \(2^b\), kích thước đầu ra có thể tăng theo hàm mũ của số bit đầu vào.

Do đó, nếu yêu cầu xuất toàn bộ biểu diễn nhị phân của \(2^e\), không thuật toán nào có thể chạy trong thời gian đa thức theo \(b\) trên mọi đầu vào, vì bản thân đầu ra đã có thể dài theo hàm mũ của \(b\).

Đây là ví dụ quan trọng về cận dưới theo kích thước đầu ra. Không thể đánh giá một thuật toán chỉ theo số phép toán số học mà bỏ qua số bit phải xuất.

Nếu chỉ cần trả lời một tính chất của \(2^e\), chẳng hạn nó có phải lũy thừa của 2 hay không, có thể trả lời bằng một kết quả ngắn mà không cần tạo toàn bộ số.

## 18. Độ dài bit của số âm và phép toán

Với số âm, nhiều phép toán cần xét cả dấu và độ lớn.

Ví dụ:

- So sánh hai số âm có thứ tự ngược với so sánh độ lớn tuyệt đối.
- Cộng hai số trái dấu có thể cần phép trừ độ lớn.
- Trừ hai số âm có thể biến thành phép cộng độ lớn.
- Nhân số có dấu có thể tách dấu kết quả và nhân trị tuyệt đối.
- Chia số có dấu phải quy định cách làm tròn thương và dấu của phần dư.

Trong biểu diễn bù hai, phép cộng và trừ có thể dùng cùng mạch cộng nhị phân, nhưng độ rộng cố định cần quy tắc xử lý overflow.

Trong thư viện số nguyên lớn, số âm thường được lưu bằng dấu cộng với các limb biểu diễn độ lớn, hoặc bằng một biểu diễn nội bộ khác. Không nên giả định mọi thư viện dùng đúng cùng một bố cục bit như số nguyên máy.

## 19. Tràn số là vấn đề của độ rộng

Với số nguyên có dấu bù hai \(w\) bit, miền giá trị là:

\[
[-2^{w-1},2^{w-1}-1].
\]

Nếu cộng hai số mà kết quả nằm ngoài miền, phép tính không thể được biểu diễn chính xác trong cùng độ rộng.

Ví dụ với số có dấu 8 bit:

\[
127+1=128
\]

nằm ngoài miền \([-128,127]\).

Tùy ngôn ngữ và kiểu dữ liệu, kết quả có thể wraparound, báo lỗi hoặc có hành vi không được bảo đảm.

Trong phân tích thuật toán, cần kiểm tra:

- Cận trên của giá trị trung gian.
- Độ rộng bit của kiểu số.
- Phép nhân có thể tạo kết quả dài gấp đôi hay không.
- Việc chuyển kiểu có làm mất bit hay không.
- Dấu và miền giá trị có được bảo toàn không.

Một thuật toán có thể đúng về toán học nhưng sai khi cài đặt do tràn số.

## 20. Từ giá trị số đến độ phức tạp giả đa thức

Xét Subset Sum với \(n\) số nguyên dương và mục tiêu \(T\). Quy hoạch động quen thuộc có:

\[
O(nT)
\]

thời gian và:

\[
O(T)
\]

bộ nhớ.

Nếu \(T\) được mã hóa nhị phân, số bit cần thiết chỉ là:

\[
\Theta(\log T).
\]

Vì thế, \(O(nT)\) là đa thức theo giá trị \(T\), nhưng chưa chắc đa thức theo độ dài mã hóa của đầu vào. Thuật toán này được gọi là giả đa thức.

Nếu \(T\) được mã hóa unary, độ dài đầu vào đã tỷ lệ với \(T\), nên cùng cận \(O(nT)\) là đa thức theo kích thước unary.

Ví dụ:

\[
T=2^{40}
\]

cần khoảng 41 bit trong binary, nhưng DP theo tổng cần khoảng \(2^{40}\) trạng thái. Đây là khoảng cách rất lớn giữa giá trị số và độ dài mã hóa.

## 21. Đếm chi phí bit trong thuật toán Euclid

Thuật toán Euclid tìm ước chung lớn nhất bằng phép chia lấy dư:

~~~text
gcd(a, b):
    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
~~~

Số vòng lặp của thuật toán là một đại lượng riêng với chi phí bit của mỗi phép chia.

Nếu \(a,b\) có tối đa \(B\) bit, số bước Euclid cổ điển là \(O(B)\). Nhưng mỗi bước phải tính phần dư trên các số nguyên có độ dài bit khác nhau.

Vì vậy, một phân tích bit cần tính tổng chi phí các phép chia theo độ dài toán hạng qua từng bước. Không nên kết luận thời gian bit là \(O(B)\) chỉ từ việc có \(O(B)\) vòng lặp.

Với thuật toán chia và số học nhiều độ chính xác, tổng chi phí vẫn là đa thức theo \(B\). Cận cụ thể phụ thuộc thuật toán chia được dùng và cách cộng dồn độ dài các toán hạng.

## 22. Định dạng dữ liệu và chi phí lưu trữ

Số bit của một số nguyên trong thuật toán không nhất thiết bằng số bit chiếm trên đĩa hoặc trong bộ nhớ.

Một định dạng có thể thêm:

- Bit dấu.
- Header cho biết kiểu dữ liệu.
- Trường độ dài.
- Dấu phân cách.
- Padding để căn hàng theo byte hoặc word.
- Checksum hoặc metadata.
- Mã hóa biến độ dài.

Ví dụ, số 5 cần 3 bit ở dạng nhị phân không dấu tối thiểu, nhưng một trường byte thông thường vẫn chiếm ít nhất 8 bit. Một số nguyên 64 bit cố định luôn chiếm 8 byte dù giá trị chỉ là 1.

Khi phân tích I/O, phải dùng kích thước bản ghi thực tế. Khi phân tích số học đa chính xác, phải dùng số bit có ý nghĩa của toán hạng. Hai mô hình này trả lời các câu hỏi khác nhau.

## 23. Mã hóa có thể thay đổi kết luận đa thức

Giả sử một thuật toán chạy \(O(x)\) bước theo giá trị số nguyên dương \(x\).

- Nếu \(x\) được mã hóa unary, độ dài đầu vào là \(\Theta(x)\), nên thời gian là tuyến tính theo độ dài.
- Nếu \(x\) được mã hóa binary, độ dài đầu vào là \(\Theta(\log x)\), nên \(O(x)\) có thể là hàm mũ theo độ dài đầu vào.

Ví dụ \(x=2^b\):

- Binary dùng khoảng \(b+1\) bit.
- Unary cần \(2^b\) ký hiệu.
- Thuật toán \(O(x)\) có thời gian \(O(2^b)\) theo độ dài binary nhưng là \(O(x)\) theo độ dài unary.

Đây không phải mâu thuẫn. Hai biểu diễn tạo ra hai kích thước đầu vào khác nhau.

Trong lý thuyết độ phức tạp, cần nêu rõ cách mã hóa chuẩn. Với nhiều bài toán số nguyên, mã hóa nhị phân là mặc định.

## 24. Quy trình phân tích độ phức tạp bit

Khi phân tích một thuật toán xử lý số nguyên, hãy thực hiện:

1. Xác định đầu vào gồm những số nguyên nào.
2. Nêu rõ mỗi số được mã hóa nhị phân, unary, fixed-width hay biến độ dài.
3. Tính số bit của từng số, kể cả dấu và header cần thiết.
4. Xác định tổng độ dài đầu vào \(L\).
5. Ghi rõ mô hình word-RAM hay mô hình bit.
6. Liệt kê các phép toán số học được sử dụng.
7. Ước lượng độ dài lớn nhất của toán hạng ở từng bước.
8. Gán chi phí bit cho phép so sánh, cộng, nhân, chia và lấy dư.
9. Cộng chi phí của tất cả phép toán, không chỉ đếm số lời gọi.
10. Kiểm tra kích thước đầu ra và cận dưới do việc ghi kết quả.
11. Kiểm tra overflow nếu dùng số nguyên độ rộng cố định.
12. Phân biệt thời gian đa thức với giả đa thức theo giá trị số.
13. Nếu có tham số, nêu riêng độ dài bit và giá trị tham số.
14. Ghi các giả định về thuật toán số học như nhân phổ thông hay nhân nhanh.

## 25. Những lỗi thường gặp

- **Dùng \(\log_2x\) mà quên cộng 1 bit.** Với \(x>0\), độ dài nhị phân là \(\lfloor\log_2x\rfloor+1\).
- **Không xử lý riêng số 0.** Quy ước biểu diễn chuẩn thường cần một bit 0.
- **Giả định số âm chỉ cần cùng số bit với trị tuyệt đối.** Bit dấu và biểu diễn bù hai có thể làm độ rộng khác nhau.
- **Quên miền bất đối xứng của bù hai.** Với \(w\) bit, miền là từ \(-2^{w-1}\) đến \(2^{w-1}-1\).
- **Coi số nguyên lớn có phép cộng và nhân chi phí hằng số.** Chi phí phụ thuộc độ dài bit.
- **Đếm số vòng lặp mà bỏ qua chi phí số học.** Một vòng lặp có thể xử lý số hàng nghìn bit.
- **Gọi \(O(nT)\) là đa thức mà không xét mã hóa \(T\).** Với binary, đây thường là cận giả đa thức.
- **Bỏ qua kích thước đầu ra.** Xuất một số có \(B\) bit cần ít nhất \(\Omega(B)\) thao tác ghi bit.
- **Nhầm độ rộng lưu trữ với độ dài có ý nghĩa.** Số 1 trong kiểu 64 bit vẫn chiếm 64 bit theo định dạng fixed-width.
- **Bỏ qua overflow.** Kết quả trung gian có thể vượt miền của kiểu số.
- **Không nêu mô hình word-RAM hoặc bit.** Hai mô hình có thể cho cận khác nhau.
- **Dùng một công thức độ dài cho mọi mã biến độ dài.** Signed LEB128, ZigZag và các định dạng khác có quy tắc riêng.

## 26. Tự kiểm tra

### Câu 1

Số nguyên dương \(x\) cần bao nhiêu bit ở dạng nhị phân không dấu?

**Đáp án:**

\[
\ell(x)=\lfloor\log_2x\rfloor+1.
\]

### Câu 2

Vì sao \(2^k-1\) cần \(k\) bit nhưng \(2^k\) cần \(k+1\) bit?

**Đáp án:** \(2^k-1\) là số lớn nhất biểu diễn được bằng \(k\) bit; \(2^k\) vượt miền đó và cần thêm một bit.

### Câu 3

Với bù hai 4 bit, số \(+8\) có biểu diễn được không? Còn \(-8\) thì sao?

**Đáp án:** Miền 4 bit là \([-8,7]\). Vì vậy \(-8\) biểu diễn được, còn \(+8\) không biểu diễn được.

### Câu 4

Vì sao phép cộng hai số nguyên \(b\) bit có chi phí \(O(b)\) trong mô hình bit?

**Đáp án:** Thuật toán cộng phải xử lý tối đa \(b\) vị trí bit và truyền carry qua các vị trí; mỗi vị trí có số thao tác hằng số.

### Câu 5

Vì sao thuật toán Subset Sum \(O(nT)\) có thể chỉ là giả đa thức?

**Đáp án:** Vì \(T\) có thể có giá trị lớn theo hàm mũ của số bit biểu diễn binary. Thời gian phụ thuộc vào giá trị \(T\), không chỉ vào \(\log T\).

### Câu 6

Nếu \(e\) được biểu diễn bằng \(b\) bit, vì sao không thể luôn xuất tường minh \(2^e\) trong thời gian đa thức theo \(b\)?

**Đáp án:** Kết quả \(2^e\) có \(e+1\) bit. Giá trị \(e\) có thể gần \(2^b\), nên kích thước đầu ra có thể là hàm mũ theo \(b\). Chỉ riêng việc ghi đầu ra đã cần thời gian tương ứng.

## Kết luận

Độ dài bit của một số nguyên phụ thuộc vào giá trị, dấu và cách mã hóa. Số dương \(x\) cần \(\lfloor\log_2x\rfloor+1\) bit ở dạng nhị phân không dấu; số có dấu cần xét bit dấu và miền biểu diễn, đặc biệt tính bất đối xứng của bù hai. Với số nguyên độ dài tùy ý, cộng và so sánh thường tốn tuyến tính theo số bit, còn nhân và chia kiểu phổ thông tốn bậc hai. Vì vậy, phân tích thuật toán số học phải đếm cả độ dài toán hạng, chi phí từng phép toán và kích thước đầu ra. Một thuật toán đa thức theo giá trị số như \(O(nT)\) có thể chỉ là giả đa thức khi \(T\) được mã hóa nhị phân. Khi phát biểu độ phức tạp, cần nêu rõ mã hóa, mô hình tính toán, độ rộng số và quy tắc xử lý dấu hoặc overflow.
