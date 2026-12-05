# Vì sao số phép cộng đa thức chưa đủ để kết luận thời gian đa thức

Trong phân tích thuật toán số học, ta thường đếm số phép toán như cộng, trừ, nhân hoặc chia. Một thuật toán có thể thực hiện số phép toán số học đa thức theo kích thước đầu vào, nhưng điều đó **chưa tự động chứng minh thời gian chạy đa thức trên máy tính bit**. Mỗi phép toán phải xử lý các bit của toán hạng, và độ dài của những số trung gian có thể tăng trong quá trình tính toán.

Ví dụ, cộng hai số nguyên \(b\) bit cần thời gian tỷ lệ với \(b\) trong mô hình bit thông thường. Nếu một thuật toán thực hiện \(K\) phép cộng và mọi toán hạng đều có nhiều nhất \(B\) bit, chi phí cộng có thể được chặn bởi \(O(KB)\). Nhưng nếu các số được tạo ra trước đó có độ dài rất lớn, việc đếm mỗi phép cộng là một bước đơn vị sẽ che giấu chi phí đọc toán hạng, tính kết quả và ghi kết quả.

Cần phân biệt hai điều. Nếu thuật toán **chỉ dùng phép cộng** trên các số nguyên được cung cấp bằng biểu diễn nhị phân tường minh, thì một số phép cộng đa thức theo độ dài đầu vào cũng giới hạn độ dài các số trung gian ở mức đa thức. Nhưng khi thuật toán còn có phép nhân, lũy thừa, phép toán trên phân số, hoặc khi mô hình cho phép số nguyên lớn được xử lý như một đơn vị, số phép cộng đơn thuần không đủ để kết luận. Phải phân tích mọi phép toán và độ dài bit của mọi toán hạng.

Bài học này xây dựng mô hình độ phức tạp bit, phân tích chi phí cộng, trừ, nhân, chia và GCD; giải thích hiện tượng tăng trưởng số trung gian; minh họa bằng lũy thừa nhanh, số hữu tỉ và khử Gauss; rồi đưa ra quy trình chuyển từ số phép toán số học sang cận thời gian bit. Mục tiêu là biết khi nào một thuật toán có số phép toán đa thức thực sự chạy trong thời gian đa thức theo độ dài mã hóa đầu vào.

Bài học thuộc chương **Độ phức tạp bit** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Với bài toán số học, cần nêu rõ mô hình tính toán, độ dài biểu diễn, cách mã hóa số, kích thước giá trị trung gian và loại tài nguyên đang đo. Không có ghi chú bổ sung cho bài học này.

## 1. Mô hình số học đơn vị và mô hình bit

Có hai cách thường gặp để phân tích thuật toán trên số nguyên.

### 1.1. Mô hình số học đơn vị

Trong mô hình số học đơn vị (unit-cost arithmetic model), mỗi phép toán số học được tính là một bước: cộng, trừ, nhân, chia, so sánh hoặc một phép toán khác tùy mô hình.

Mô hình này tiện lợi khi nghiên cứu cấu trúc thuật toán, nhưng ngầm giả định rằng một số nguyên lớn cũng có chi phí xử lý như một số nhỏ. Giả định đó không phản ánh trực tiếp cách máy tính lưu số nguyên có độ dài tùy ý.

Ví dụ, nếu thuật toán cộng hai số có 8 bit và hai số có 8 triệu bit, cả hai phép cộng đều được tính là một bước trong mô hình đơn vị. Trên máy tính thực tế, phép cộng thứ hai cần xử lý nhiều bit hơn đáng kể.

### 1.2. Mô hình bit

Trong mô hình bit (bit model), thời gian được đo bằng số thao tác trên các bit của biểu diễn nhị phân. Một số nguyên không âm \(x\) có độ dài:

\[
\ell(x)=
\begin{cases}
1,&x=0,\\
\lfloor\log_2 x\rfloor+1,&x>0.
\end{cases}
\]

Với số nguyên có dấu, cần cộng thêm chi phí biểu diễn dấu theo quy ước mã hóa; điều này không làm thay đổi các bậc tiệm cận chính.

Một số có giá trị rất lớn có thể có nhiều bit. Ví dụ \(x=2^b\) có giá trị lớn theo \(b\), nhưng biểu diễn nhị phân chỉ cần \(b+1\) bit. Ngược lại, một số có \(N\) bit có thể có giá trị gần \(2^N\).

### 1.3. Độ dài đầu vào

Nếu đầu vào gồm các số nguyên \(a_1,\ldots,a_n\), độ dài biểu diễn nhị phân có dạng:

\[
L=\Theta\left(
n+\sum_{i=1}^{n}\ell(a_i)
\right),
\]

bỏ qua dấu phân cách và chi tiết định dạng.

Một thuật toán chạy đa thức theo \(n\) chưa chắc chạy đa thức theo \(L\) nếu nó thực hiện các thao tác có chi phí phụ thuộc vào độ dài của số nguyên. Ngược lại, vì \(n\le O(L)\) trong biểu diễn tường minh thông thường, một cận đa thức theo \(L\) cũng chặn số phần tử đầu vào.

### 1.4. Arithmetic complexity và bit complexity

- **Arithmetic complexity:** số phép toán số học trên các đối tượng như số nguyên hoặc số hữu tỉ.
- **Bit complexity:** tổng chi phí thao tác trên bit để thực hiện các phép toán đó, bao gồm xử lý dữ liệu trung gian.

Một thuật toán có \(O(n^3)\) phép toán số học có thể có bit complexity lớn hơn \(O(n^3)\), vì mỗi phép toán có thể làm việc trên số có nhiều bit. Muốn chứng minh thời gian bit đa thức, cần chặn cả số phép toán lẫn kích thước toán hạng.

## 2. Chi phí của phép cộng và phép trừ

Cộng và trừ là các phép toán cơ bản, nhưng thời gian của chúng phụ thuộc độ dài toán hạng.

### 2.1. Cộng hai số nhị phân

Cho hai số nguyên không âm \(a,b\), mỗi số có tối đa \(B\) bit. Thuật toán cộng từ bit thấp lên bit cao, duy trì bit nhớ (carry).

~~~text
ADD_BINARY(a, b):
    carry = 0
    result = empty

    for i = 0 to max(bit_length(a), bit_length(b)) - 1:
        s = bit(a, i) + bit(b, i) + carry
        result[i] = s mod 2
        carry = floor(s / 2)

    if carry != 0:
        append carry to result

    return result
~~~

Mỗi vị trí bit cần số thao tác hằng số. Có \(O(B)\) vị trí, nên:

\[
T_{\text{add}}(B)=O(B).
\]

Kết quả có nhiều nhất \(B+1\) bit:

\[
\ell(a+b)\le \max(\ell(a),\ell(b))+1.
\]

Vì vậy, một phép cộng không làm độ dài kết quả tăng quá một bit so với toán hạng dài nhất.

### 2.2. Trừ hai số

Phép trừ nhị phân xử lý từng bit và duy trì bit mượn (borrow). Với hai số \(B\) bit, thời gian cũng là:

\[
T_{\text{sub}}(B)=O(B).
\]

Nếu biểu diễn số có dấu, thuật toán phải xử lý dấu và trường hợp đổi thứ tự toán hạng, nhưng độ phức tạp vẫn tuyến tính theo số bit.

### 2.3. So sánh hai số

Để so sánh hai số nguyên không âm:

1. So sánh độ dài bit.
2. Nếu độ dài khác nhau, số có nhiều bit hơn lớn hơn.
3. Nếu độ dài bằng nhau, so sánh từ bit cao xuống bit thấp.

Thời gian worst-case là \(O(B)\).

Không nên xem so sánh hai số nguyên tùy ý là \(O(1)\) trong mô hình bit. Trong word-RAM, so sánh có thể \(O(1)\) nếu mỗi số vừa trong một word.

### 2.4. Cộng nhiều số

Giả sử cộng \(n\) số nguyên, mỗi số có tối đa \(B\) bit:

\[
S=\sum_{i=1}^{n}a_i.
\]

Giá trị tổng có nhiều nhất:

\[
B+\lceil\log_2 n\rceil
\]

bit, vì \(S<n2^B\).

Cộng tuần tự cần \(n-1\) phép cộng. Mỗi phép cộng làm việc trên tối đa \(O(B+\log n)\) bit, nên tổng chi phí bit có thể chặn bởi:

\[
O(n(B+\log n)).
\]

Nếu \(B\) và \(n\) đều bị chặn đa thức theo độ dài đầu vào, đây là thời gian đa thức.

### 2.5. Một thuật toán chỉ dùng phép cộng

Giả sử đầu vào gồm các số có tổng độ dài \(L\), thuật toán thực hiện \(K\) phép cộng và không dùng phép toán nào khác để tạo số lớn hơn. Mỗi phép cộng làm độ dài toán hạng lớn nhất tăng nhiều nhất một bit. Do đó, độ dài số trung gian không vượt quá:

\[
B_{\max}+K,
\]

trong đó \(B_{\max}\le L\) là độ dài lớn nhất của số đầu vào.

Nếu \(K=\operatorname{poly}(L)\), độ dài số trung gian cũng đa thức. Mỗi phép cộng có chi phí tuyến tính theo độ dài toán hạng, nên tổng chi phí bit là đa thức.

Đây là một kết quả quan trọng: **trong mô hình đầu vào tường minh, chỉ đếm phép cộng có thể đủ nếu thuật toán thực sự chỉ dùng phép cộng và số phép cộng là đa thức**.

Nhưng kết luận đó không thể mở rộng tùy tiện sang thuật toán có phép nhân, lũy thừa hoặc các phép toán khác làm số bit tăng nhanh hơn.

## 3. Chi phí của phép nhân

Nhân hai số \(B\) bit thường đắt hơn cộng hai số cùng độ dài.

### 3.1. Nhân kiểu phổ thông

Nhân hai số nhị phân theo từng chữ số giống phép nhân dài trong hệ thập phân:

- Với mỗi bit của số thứ nhất, tạo một hàng tích riêng.
- Dịch hàng tích theo vị trí bit.
- Cộng các hàng lại.

Có \(O(B)\) hàng, mỗi hàng dài \(O(B)\) bit. Thuật toán phổ thông có thời gian:

\[
\mathcal M(B)=O(B^2).
\]

Kết quả của hai số \(B\) bit có tối đa \(2B\) bit.

### 3.2. Thuật toán nhân nhanh

Có các thuật toán nhân nhanh hơn \(O(B^2)\), chẳng hạn Karatsuba và các phương pháp dựa trên biến đổi Fourier. Để phân tích tổng quát, ký hiệu \(\mathcal M(B)\) là chi phí nhân hai số có độ dài tối đa \(B\) bit.

Điểm quan trọng là chi phí nhân tăng theo số bit, không phải luôn là hằng số.

### 3.3. Tích của nhiều số

Nếu nhân \(n\) số nguyên có tối đa \(B\) bit, độ dài tích có thể đạt \(O(nB)\) bit:

\[
\ell\left(\prod_{i=1}^{n}a_i\right)
\le
\sum_{i=1}^{n}\ell(a_i).
\]

Nếu nhân lần lượt, kích thước toán hạng tăng qua từng bước. Tổng chi phí cần được tính theo độ dài thực tế của từng tích trung gian.

### 3.4. Bình phương lặp

Bình phương một số là một trường hợp đặc biệt của phép nhân. Nếu:

\[
x_{i+1}=x_i^2,
\]

thì:

\[
\ell(x_{i+1})\approx 2\ell(x_i).
\]

Sau \(k\) lần bình phương, độ dài bit có thể tăng theo:

\[
\ell(x_k)=\Theta(2^k)
\]

khi bắt đầu từ một số thích hợp như \(x_0=2\).

Chỉ \(k\) phép nhân đã có thể tạo ra một số cần \(\Theta(2^k)\) bit để biểu diễn. Đây là lý do đếm số phép toán mà không theo dõi kích thước toán hạng có thể gây ra kết luận sai.

## 4. Phép chia, số dư và GCD

Phép chia số nguyên và thuật toán Euclid cũng có chi phí phụ thuộc độ dài toán hạng.

### 4.1. Chia số nguyên

Chia hai số nguyên \(B\) bit bằng thuật toán chia dài có thời gian đa thức theo \(B\). Một cận đơn giản thường dùng là \(O(B^2)\) với cách cài đặt phổ thông.

Các thuật toán chia nhanh có thể dựa trên thuật toán nhân nhanh \(\mathcal M(B)\), thường đạt cận gần \(O(\mathcal M(B))\) bỏ qua các chi tiết logarit và mô hình cụ thể.

Không nên ghi phép chia số nguyên tùy ý là \(O(1)\) trong mô hình bit.

### 4.2. Thuật toán Euclid

Thuật toán Euclid tính ước chung lớn nhất:

~~~text
GCD(a, b):
    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
~~~

Số vòng lặp của Euclid là \(O(B)\), trong đó \(B\) là số bit lớn nhất của hai đầu vào. Mỗi phép chia/số dư có chi phí phụ thuộc \(B\), nên một cận bit đơn giản là đa thức, chẳng hạn \(O(B^2)\) với phép chia phổ thông.

Đây là ví dụ cần phân biệt số vòng lặp Euclid, chi phí của mỗi phép chia và tổng chi phí bit.

### 4.3. Rút gọn phân số

Để rút gọn phân số \(a/b\), ta tính:

\[
g=\gcd(|a|,|b|)
\]

rồi chia tử và mẫu cho \(g\). Chi phí phụ thuộc số bit của tử, mẫu và phép chia.

Nếu phân số có tử và mẫu ngày càng lớn trong một thuật toán, không thể chỉ đếm số lần gọi GCD; cần chặn độ dài các số đó.

## 5. Vì sao số trung gian có thể tăng nhanh?

Độ dài bit của các số trung gian là một phần của trạng thái thuật toán. Nó không nhất thiết bị chặn bởi độ dài đầu vào.

### 5.1. Chỉ phép cộng: tăng trưởng có kiểm soát

Với phép cộng:

\[
\ell(a+b)\le \max(\ell(a),\ell(b))+1.
\]

Sau \(K\) phép cộng nối tiếp, độ dài lớn nhất tăng không quá \(K\) bit so với độ dài ban đầu. Vì vậy, nếu \(K\) đa thức theo \(L\), độ dài số trung gian cũng đa thức.

### 5.2. Phép nhân: độ dài cộng lại

Với phép nhân:

\[
\ell(ab)\le \ell(a)+\ell(b).
\]

Nếu hai toán hạng đều \(B\) bit, tích có thể gần \(2B\) bit. Nếu một số được bình phương nhiều lần, độ dài có thể nhân đôi qua mỗi bước.

### 5.3. Lũy thừa

Với \(x\ge2\):

\[
\ell(x^e)=\Theta(e\log x).
\]

Nếu số mũ \(e\) được mã hóa nhị phân, độ dài biểu diễn của \(e\) chỉ là \(\Theta(\log e)\), trong khi đầu ra \(x^e\) có thể cần \(\Theta(e)\) bit.

Một thuật toán có ít phép nhân vẫn có thể phải tạo và xuất một kết quả có kích thước rất lớn.

### 5.4. Đầu ra cũng có chi phí

Nếu kết quả cuối cùng có \(B\) bit, chỉ riêng việc ghi \(B\) bit ra đầu ra đã cần ít nhất:

\[
\Omega(B)
\]

thao tác trong mô hình bit.

Do đó, nếu thuật toán được yêu cầu in một số có \(2^n\) bit, không thể có thời gian đa thức theo \(n\), bất kể số phép toán số học nội bộ ít đến đâu.

## 6. Ví dụ: lũy thừa nhanh và kích thước đầu ra

Lũy thừa nhanh tính \(a^e\) bằng bình phương và nhân có điều kiện:

~~~text
POWER(a, e):
    result = 1
    base = a

    while e > 0:
        if e is odd:
            result = result * base

        base = base * base
        e = floor(e / 2)

    return result
~~~

Thuật toán dùng \(O(\log e)\) phép nhân số học. Nếu mỗi phép nhân được tính một bước, có thể kết luận arithmetic complexity là \(O(\log e)\).

Nhưng bit complexity phụ thuộc độ dài các số trung gian.

### 6.1. Kích thước kết quả

Nếu \(a\ge2\), kết quả \(a^e\) có:

\[
\ell(a^e)=\Theta(e\log a)
\]

bit.

Nếu \(e=2^n\), đầu vào biểu diễn số mũ chỉ cần \(n+1\) bit, nhưng kết quả có:

\[
\Theta(2^n\log a)
\]

bit.

Chỉ riêng việc xuất kết quả đã tốn thời gian hàm mũ theo \(n\).

### 6.2. Phép nhân trên các toán hạng tăng dần

Trong vòng lặp, biến cơ sở được bình phương, làm độ dài tăng nhanh. Vì thế tổng chi phí không phải đơn giản là \(O(\log e)\) lần một phép nhân có kích thước cố định.

Nếu ký hiệu \(\mathcal M(B)\) là chi phí nhân hai số \(B\) bit, tổng chi phí phải được viết theo độ dài toán hạng từng vòng. Cận thô có thể lấy số lần nhân nhân với chi phí của phép nhân lớn nhất, nhưng thường cần phân tích tổng chính xác hơn để có cận chặt.

### 6.3. Khi nào lũy thừa nhanh có thời gian đa thức?

Nếu kết quả có độ dài bit đa thức theo \(L\), và mọi phép nhân được thực hiện trên số có độ dài đa thức, thì thuật toán có thể chạy trong thời gian bit đa thức.

Ví dụ, nếu \(e\) có giá trị bị chặn đa thức theo \(L\), thì độ dài \(a^e\) cũng có thể đa thức theo \(L\), miễn độ dài của \(a\) được tính trong \(L\).

Nếu \(e\) được mã hóa nhị phân và có thể lớn theo hàm mũ của \(L\), việc yêu cầu xuất toàn bộ \(a^e\) có thể khiến bài toán không thể giải trong thời gian đa thức do kích thước đầu ra.

## 7. Số hữu tỉ và tăng trưởng tử/mẫu

Số hữu tỉ được biểu diễn bằng cặp số nguyên:

\[
\frac pq,
\qquad q\ne0.
\]

Độ dài biểu diễn phụ thuộc tổng số bit của tử \(p\) và mẫu \(q\), sau khi chọn quy ước biểu diễn và rút gọn.

### 7.1. Cộng hai phân số

Ta có:

\[
\frac ab+\frac cd
=
\frac{ad+bc}{bd}.
\]

Ngay cả khi mỗi tử và mẫu ban đầu có \(B\) bit, phép tính tạo ra các tích \(ad\), \(bc\), \(bd\) có thể có đến \(O(B)\) bit với hệ số lớn hơn; sau nhiều lần cộng, độ dài mẫu có thể tăng.

Nếu mẫu số được giữ dưới dạng tích mà không rút gọn, kích thước biểu diễn có thể tăng không cần thiết.

### 7.2. Cộng nhiều phân số

Giả sử cộng \(n\) phân số với mẫu số có tối đa \(B\) bit. Nếu lấy tích tất cả mẫu làm mẫu chung, độ dài mẫu có thể lên đến \(O(nB)\) bit.

Đây vẫn là đa thức theo \(n\) và \(B\), nhưng chi phí không phải hằng số mỗi lần cộng.

### 7.3. Rút gọn thường xuyên

Có thể dùng GCD để rút gọn tử và mẫu sau phép toán. Việc rút gọn làm giảm tăng trưởng biểu diễn, nhưng bản thân GCD và phép chia cũng có chi phí bit.

Phân tích đúng cần tính chi phí nhân chéo, cộng tử, tạo mẫu, GCD, chia để rút gọn và độ dài tử/mẫu trước/sau mỗi bước.

### 7.4. Phân số trong thuật toán

Các thuật toán đại số tuyến tính, hình học tính toán và tối ưu có thể tạo nhiều phân số trung gian. Một cận số phép toán hữu tỉ đa thức chỉ dẫn đến cận bit đa thức nếu độ dài tử/mẫu trung gian cũng được chặn đa thức.

## 8. Ví dụ: khử Gauss trên ma trận số nguyên

Xét hệ phương trình tuyến tính:

\[
Ax=b
\]

với ma trận \(A\) và vector \(b\) có các phần tử nguyên \(B\) bit.

Khử Gauss thực hiện \(O(n^3)\) phép toán số học trên các hệ số trong mô hình số học đơn vị. Nhưng nếu dùng số hữu tỉ chính xác, các hệ số trung gian có thể là phân số.

### 8.1. Vì sao đếm \(O(n^3)\) phép toán chưa đủ?

Một phép cập nhật có dạng:

\[
a_{ij}\leftarrow a_{ij}-\frac{a_{ik}}{a_{kk}}a_{kj}.
\]

Phép tính bao gồm chia, nhân và trừ trên các số hữu tỉ. Nếu tử/mẫu dài \(B'\) bit, chi phí của các phép toán phụ thuộc \(B'\).

Vì vậy, tổng thời gian bit không thể được suy ra chỉ bằng cách nhân \(O(n^3)\) với một hằng số.

### 8.2. Tăng trưởng hệ số

Các định thức con của ma trận nguyên có thể được chặn bằng bất đẳng thức Hadamard. Nếu phần tử đầu vào có độ lớn tối đa \(2^B\), độ dài bit của định thức con có thể được chặn bởi một đa thức theo \(n\) và \(B\), chẳng hạn cỡ \(O(nB+n\log n)\) theo một cách đặt cận đơn giản.

Điều này cho thấy có thể chứng minh kích thước số trung gian là đa thức nếu thuật toán được thiết kế và biểu diễn phù hợp.

### 8.3. Phương pháp fraction-free

Thuật toán Bareiss là một phương pháp khử không phân số (fraction-free elimination) sử dụng các phép chia chính xác để hạn chế tăng trưởng phân số không cần thiết.

Ý tưởng là duy trì các giá trị nguyên và thực hiện phép chia chính xác theo cấu trúc định thức. Cách này có thể kiểm soát kích thước số trung gian tốt hơn so với việc tạo các phân số chưa rút gọn ở mọi bước.

### 8.4. Kết luận về khử Gauss

Không nên nói khử Gauss có thời gian bit \(O(n^3)\) chỉ vì nó có \(O(n^3)\) phép toán số học. Cần bổ sung độ dài bit của hệ số đầu vào, độ dài tử/mẫu hoặc số nguyên trung gian, chi phí nhân/chia/GCD, phương pháp kiểm soát tăng trưởng số, kích thước đầu ra và cách biểu diễn nghiệm.

Với các cận kích thước trung gian đa thức, khử Gauss chính xác có thể được triển khai trong thời gian bit đa thức. Cận cụ thể phụ thuộc thuật toán số học và mô hình.

## 9. Phép cộng đa thức: điều kiện nào đủ?

Tiêu đề bài học nhấn mạnh rằng số phép cộng đa thức chưa đủ để kết luận cho mọi thuật toán. Tuy nhiên, ta có thể nêu một điều kiện đủ rõ ràng cho trường hợp chỉ có phép cộng.

### 9.1. Mệnh đề cho thuật toán chỉ cộng

Giả sử:

- Đầu vào được biểu diễn nhị phân tường minh, có tổng độ dài \(L\).
- Thuật toán chỉ tạo số mới bằng phép cộng hai số nguyên đã có.
- Thuật toán thực hiện \(K(L)\) phép cộng.
- \(K(L)\) là đa thức theo \(L\).
- Chi phí đọc/ghi và điều khiển ngoài phép cộng cũng đa thức.

Khi đó độ dài lớn nhất của số trung gian không vượt quá:

\[
L+K(L)+O(1).
\]

Mỗi phép cộng có chi phí tuyến tính theo độ dài toán hạng, nên tổng chi phí bit là đa thức theo \(L\).

### 9.2. Chứng minh trực giác

Ban đầu mọi số có nhiều nhất \(L\) bit. Một phép cộng hai số \(B\) bit tạo kết quả có nhiều nhất \(B+1\) bit.

Sau \(K\) phép cộng, đường phụ thuộc dài nhất có thể tăng độ dài nhiều nhất \(K\) bit. Vì vậy, số trung gian có nhiều nhất \(L+K\) bit.

Mỗi phép cộng tốn \(O(L+K)\) bit thao tác. Với \(K\) phép cộng, tổng chi phí không vượt quá:

\[
O(K(L+K)).
\]

Nếu \(K=\operatorname{poly}(L)\), biểu thức này cũng là đa thức.

### 9.3. Phạm vi của mệnh đề

Mệnh đề trên không áp dụng nếu thuật toán có phép nhân hoặc lũy thừa; có phép toán trên số được biểu diễn nén hoặc qua oracle; đầu ra yêu cầu mở rộng một biểu diễn nén thành chuỗi bit rất dài; chi phí của thao tác khác bị bỏ qua; hoặc mô hình cho phép một số nguyên lớn được xem là một đơn vị chi phí.

Điều quan trọng là không kết luận “phép cộng đa thức luôn không đủ” trong mọi trường hợp. Với thuật toán chỉ cộng và đầu vào tường minh, số phép cộng đa thức thực sự cho một cận bit đa thức. Vấn đề là số phép cộng không mô tả toàn bộ thuật toán nói chung.

## 10. Một phản ví dụ: ít phép cộng nhưng kết quả rất lớn

Xét chương trình nhận số \(n\) ở dạng nhị phân và thực hiện:

~~~text
MAKE_HUGE_NUMBER(n):
    x = 2

    repeat n times:
        x = x * x

    y = x + 1
    output y
~~~

Sau \(n\) lần bình phương:

\[
x=2^{2^n}.
\]

Số \(x\) có \(2^n+1\) bit. Phép cộng cuối cùng chỉ có một lần, nhưng phải xử lý một toán hạng có \(\Theta(2^n)\) bit. Việc ghi kết quả cũng cần \(\Omega(2^n)\) thao tác bit.

Chương trình có \(n\) phép nhân, một phép cộng và đầu ra dài hàm mũ theo \(n\). Nếu chỉ báo cáo “một phép cộng” hoặc chỉ đếm số phép cộng, ta bỏ qua chi phí chủ yếu. Ngay cả khi đếm \(n+1\) phép toán số học, mô hình đơn vị vẫn che giấu kích thước toán hạng tăng theo hàm mũ.

Ví dụ này không nói rằng phép cộng tự nó tạo ra số bit hàm mũ sau số bước đa thức. Chính các phép nhân bình phương đã làm tăng kích thước số trung gian.

## 11. Cận tổng quát cho thuật toán số học

Một cách phân tích an toàn là xem thuật toán như một chuỗi phép toán:

\[
z_1,z_2,\ldots,z_K.
\]

Với mỗi phép toán \(z_i\), ghi loại phép toán, độ dài bit các toán hạng, độ dài bit kết quả và chi phí bit của phép toán.

Tổng thời gian có dạng:

\[
T_{\text{bit}}
=
\sum_{i=1}^{K}
C_i(B_{i,1},B_{i,2},\ldots),
\]

trong đó \(B_{i,j}\) là độ dài bit của toán hạng thứ \(j\), còn \(C_i\) là chi phí của phép toán tương ứng.

### 11.1. Nếu mọi số có tối đa \(B\) bit

Nếu thuật toán thực hiện \(A\) phép cộng/trừ, \(M\) phép nhân, \(D\) phép chia và \(G\) phép GCD, một cận đơn giản có dạng:

\[
T_{\text{bit}}
=
O\left(
AB+M\mathcal M(B)+D\mathcal D(B)+G\mathcal G(B)
\right),
\]

với \(\mathcal M(B)\), \(\mathcal D(B)\), \(\mathcal G(B)\) lần lượt là chi phí nhân, chia và GCD trên số \(B\) bit.

Khi \(A,M,D,G\) đều đa thức và \(B\) cũng đa thức theo \(L\), tổng thời gian bit là đa thức.

### 11.2. Nếu kích thước toán hạng thay đổi

Nếu độ dài số trung gian tăng qua các bước, không thể dùng một \(B\) cố định mà chưa chứng minh. Ta phải:

1. Chặn độ dài lớn nhất \(B_{\max}\).
2. Chặn số phép toán \(K\).
3. Dùng cận chi phí lớn nhất cho mỗi phép toán, hoặc cộng chi phí theo từng độ dài.
4. Cộng chi phí tạo, lưu, so sánh và xuất kết quả.

Nếu \(B_{\max}\) là hàm mũ theo \(L\), tổng thời gian có thể là hàm mũ ngay cả khi \(K\) đa thức.

## 12. Số phép toán đa thức và thời gian bit đa thức

Một kết luận thực hành thường dùng là:

> Nếu thuật toán thực hiện số phép toán số học đa thức theo \(L\), mọi số nguyên và số hữu tỉ trung gian có độ dài bit đa thức theo \(L\), và mỗi phép toán có chi phí bit đa thức theo độ dài toán hạng, thì thuật toán có thời gian bit đa thức theo \(L\).

Ba điều kiện này phải cùng đúng.

### 12.1. Điều kiện 1: số phép toán

Cần có:

\[
K(L)\le L^c
\]

với một hằng số \(c\).

### 12.2. Điều kiện 2: kích thước trung gian

Cần chứng minh:

\[
B_{\max}(L)\le L^d
\]

với một hằng số \(d\).

Cận này có thể đến từ quy tắc tăng trưởng của phép toán, bất đẳng thức đại số, cấu trúc đặc biệt của thuật toán, định lý về định thức hoặc nghiệm, hay phân tích invariant của các số trung gian.

### 12.3. Điều kiện 3: chi phí phép toán

Cần biết chi phí bit của cộng, trừ, nhân, chia, GCD, so sánh hoặc các phép toán đặc thù. Nếu mỗi phép toán trên \(B_{\max}\) bit tốn đa thức, và có đa thức phép toán, tổng chi phí cũng đa thức.

### 12.4. Không thể bỏ điều kiện nào

- Số phép toán đa thức nhưng \(B_{\max}\) hàm mũ: chưa đủ.
- \(B_{\max}\) đa thức nhưng số phép toán hàm mũ: chưa đủ.
- Cả hai đa thức nhưng một thao tác được xem là oracle có chi phí không kiểm soát: chưa đủ.

Đây là cách diễn đạt chính xác hơn câu “thuật toán có số phép toán đa thức nên chạy đa thức”.

## 13. So sánh các phép toán số học

Bảng dưới đây mô tả các cận phổ thông thường dùng cho số nguyên \(B\) bit. Thuật toán nhanh hơn có thể cải thiện một số cận.

| Phép toán | Chi phí bit phổ thông | Độ dài kết quả điển hình |
|---|---:|---:|
| Đọc/ghi số | \(\Omega(B)\) | \(B\) bit |
| So sánh | \(O(B)\) | Không tạo số mới |
| Cộng | \(O(B)\) | Tối đa \(B+1\) bit |
| Trừ | \(O(B)\) | Tối đa \(B\) bit theo miền giá trị |
| Nhân | \(O(B^2)\) | Tối đa \(2B\) bit |
| Chia/số dư | \(O(B^2)\) với chia dài | Thương và dư không quá \(O(B)\) bit |
| GCD | Đa thức theo \(B\), cận cổ điển đơn giản \(O(B^2)\) | Không vượt quá độ dài đầu vào |
| Lũy thừa \(a^e\) | Phụ thuộc số phép nhân và kích thước tích | \(\Theta(e\log a)\) bit khi \(a\ge2\) |

Bảng là cận minh họa theo thuật toán phổ thông; không phải tuyên bố mọi triển khai đều đạt đúng các cận này.

## 14. Tác động đến phân tích bộ nhớ

Độ phức tạp bit cũng ảnh hưởng đến không gian.

Nếu thuật toán lưu \(K\) số nguyên, mỗi số tối đa \(B\) bit, bộ nhớ lưu trữ có thể là:

\[
O(KB)
\]

bit, cộng phần quản lý cấu trúc dữ liệu.

Nếu số nguyên trung gian tăng lên \(B_{\max}\) bit, bộ nhớ cần tính theo \(B_{\max}\), không chỉ số lượng biến.

### 14.1. Một vài biến vẫn có thể rất lớn

Chương trình có thể chỉ dùng ba biến x, y, z, nhưng mỗi biến chứa số có hàng triệu bit. Đếm số biến cho kết luận \(O(1)\) words trong mô hình số học đơn vị, nhưng không có nghĩa bộ nhớ bit là hằng số.

### 14.2. Bộ nhớ và đầu ra

Nếu thuật toán cần lưu toàn bộ kết quả dài \(B\) bit, không gian đầu ra ít nhất là \(\Omega(B)\) bit. Nếu quy ước phân tích loại trừ bộ nhớ đầu ra, vẫn phải nêu rõ và tính chi phí ghi kết quả trong thời gian.

### 14.3. Nén không loại bỏ chi phí mở rộng

Một số lớn có thể được giữ dưới dạng biểu thức nén như \(2^{2^n}\). Nếu nhiệm vụ chỉ là trả về biểu thức nén, đầu ra có thể ngắn. Nếu nhiệm vụ yêu cầu in toàn bộ biểu diễn nhị phân, chi phí mở rộng là hàm mũ.

Vì vậy, định nghĩa đầu ra là một phần của bài toán.

## 15. Các ứng dụng khác

### 15.1. Lũy thừa modulo

Trong mật mã và số học, thường tính:

\[
a^e\bmod m.
\]

Giá trị trung gian được rút gọn modulo \(m\), nên các số giữ lại có tối đa \(O(\log m)\) bit. Lũy thừa nhị phân dùng \(O(\log e)\) phép nhân modulo.

Nếu \(e,m\) được mã hóa nhị phân, số phép nhân và kích thước toán hạng đều đa thức theo độ dài đầu vào. Vì vậy thuật toán có thời gian bit đa thức theo độ dài của \(a,e,m\), với chi phí nhân modulo phù hợp.

Điểm khác biệt với lũy thừa không modulo là kết quả \(a^e\) có thể dài \(\Theta(e\log a)\) bit.

### 15.2. Thuật toán Euclid mở rộng

Euclid mở rộng tính \(g=\gcd(a,b)\) cùng các hệ số \(x,y\) sao cho:

\[
ax+by=g.
\]

Các hệ số Bézout có thể có dấu và cần được lưu dưới dạng số nguyên. Độ dài của chúng được chặn đa thức theo độ dài đầu vào; chi phí các phép nhân, chia và cập nhật phải được tính theo bit.

### 15.3. Định thức và hệ tuyến tính

Tính định thức hoặc giải hệ phương trình trên số nguyên/hữu tỉ cần kiểm soát kích thước định thức con, tử, mẫu và kết quả. Phân tích chỉ đếm phép toán ma trận mà bỏ qua số bit sẽ thiếu một bước quan trọng.

### 15.4. Hình học tính toán chính xác

Các phép kiểm tra hướng, giao đoạn hoặc dấu định thức có thể thực hiện trên số nguyên lớn. Một phép kiểm tra dấu có thể cần phép nhân và cộng các tích. Nếu tọa độ có \(B\) bit, độ dài biểu thức trung gian có thể lớn hơn \(B\); cần chặn nó để bảo đảm thời gian bit.

## 16. Quy trình phân tích bit complexity

Khi một thuật toán thao tác trên số nguyên hoặc phân số, hãy theo quy trình:

1. Xác định cách mã hóa đầu vào: nhị phân, đơn phân hay biểu diễn nén.
2. Gọi \(L\) là tổng độ dài bit đầu vào.
3. Liệt kê mọi loại phép toán số học.
4. Đếm số lần thực hiện từng phép toán.
5. Theo dõi độ dài bit của từng toán hạng.
6. Chặn độ dài bit của kết quả trung gian.
7. Chọn thuật toán cộng, nhân, chia, GCD phù hợp và ghi chi phí.
8. Tính tổng chi phí theo từng phép toán.
9. Tính kích thước bộ nhớ lưu số trung gian.
10. Tính chi phí ghi đầu ra.
11. Kiểm tra mọi cận đều đa thức theo \(L\).
12. Ghi rõ giả định của mô hình như word-RAM, bit model hoặc arithmetic RAM.

Một bảng phân tích có thể có dạng:

| Giai đoạn | Số phép toán | Độ dài toán hạng | Chi phí bit |
|---|---:|---:|---:|
| Tạo dữ liệu | \(K_1\) | \(B_1\) | \(K_1C_1(B_1)\) |
| Cập nhật | \(K_2\) | \(B_2\) | \(K_2C_2(B_2)\) |
| Chuẩn hóa/GCD | \(K_3\) | \(B_3\) | \(K_3C_3(B_3)\) |
| Xuất kết quả | — | \(B_{\text{out}}\) | \(\Omega(B_{\text{out}})\) |

## 17. Những lỗi thường gặp

- **Đếm mỗi phép cộng là \(O(1)\) trong mô hình bit.** Cộng hai số \(B\) bit thường cần \(O(B)\) thao tác.
- **Đếm số phép toán nhưng không chặn độ dài trung gian.** Một số ít phép nhân có thể tạo ra số có rất nhiều bit.
- **Cho rằng phép cộng đa thức luôn không đủ.** Với thuật toán chỉ cộng trên đầu vào nhị phân tường minh, số phép cộng đa thức cũng chặn độ dài trung gian và cho thời gian bit đa thức.
- **Khái quát kết quả chỉ-cộng sang phép nhân.** Phép nhân có thể làm độ dài kết quả gần bằng tổng độ dài toán hạng.
- **Bỏ qua chi phí phép chia và GCD.** Các phép toán này xử lý nhiều bit và không mặc nhiên có chi phí hằng số.
- **Coi số nguyên lớn là một word.** Điều này chỉ hợp lệ nếu mô hình và giới hạn word cho phép.
- **Quên chi phí xuất kết quả.** Đầu ra \(B\) bit cần ít nhất \(\Omega(B)\) thời gian ghi.
- **Dùng số phép nhân lũy thừa nhanh làm cận bit.** Kích thước toán hạng thay đổi qua từng vòng.
- **Bỏ qua tử và mẫu phân số.** Các giá trị hữu tỉ có thể tăng kích thước dù số biến không đổi.
- **Dùng cận \(O(n^3)\) phép toán cho khử Gauss như cận thời gian bit.** Phải phân tích độ dài hệ số và chi phí phép toán.
- **Quên số dư và phép so sánh.** Vòng lặp Euclid có số bước bị chặn nhưng mỗi bước vẫn có chi phí bit.
- **Nhầm biểu diễn nén với biểu diễn tường minh.** Trả một công thức ngắn và in toàn bộ số là hai bài toán khác nhau.
- **Bỏ qua bộ nhớ số lớn.** Một số ít biến có thể chiếm rất nhiều bit.
- **Không nêu mô hình.** Unit-cost arithmetic và bit model trả lời hai câu hỏi khác nhau.

## 18. Bài tập tự kiểm tra

1. Phân biệt arithmetic complexity và bit complexity.
2. Một số nguyên \(x>0\) cần bao nhiêu bit để biểu diễn theo bậc tiệm cận?
3. Vì sao cộng hai số \(B\) bit có thời gian \(O(B)\) trong mô hình bit?
4. Độ dài kết quả của tổng hai số \(B\) bit tối đa là bao nhiêu?
5. Nếu thuật toán chỉ cộng \(K\) lần trên đầu vào có độ dài \(L\), vì sao độ dài trung gian không vượt quá \(L+K+O(1)\)?
6. Vì sao mệnh đề ở câu 5 không áp dụng nguyên xi cho phép nhân?
7. Nhân hai số \(B\) bit bằng thuật toán phổ thông cần thời gian bao nhiêu?
8. Sau \(k\) lần bình phương \(x_0=2\), độ dài bit của \(x_k\) tăng như thế nào?
9. Vì sao một phép cộng cuối cùng có thể tốn thời gian hàm mũ trong ví dụ tạo số lớn?
10. Lũy thừa \(a^e\) có bao nhiêu bit khi \(a\ge2\), theo bậc?
11. Vì sao xuất một số có \(B\) bit cần ít nhất \(\Omega(B)\) thời gian?
12. Chi phí bit của thuật toán Euclid phụ thuộc những đại lượng nào?
13. Vì sao đếm \(O(n^3)\) phép toán khử Gauss chưa đủ?
14. Số hữu tỉ cần theo dõi những thành phần nào?
15. Phương pháp fraction-free giúp gì trong khử Gauss?
16. Nêu ba điều kiện để số phép toán số học đa thức suy ra thời gian bit đa thức.
17. Vì sao lũy thừa modulo có thể tránh tạo số trung gian dài như lũy thừa chính xác?
18. Một chương trình dùng ba biến số nguyên lớn có thể dùng bộ nhớ bit rất lớn không?
19. Khi nào biểu diễn nén làm thay đổi chi phí đầu ra?
20. Hãy lập bảng số phép toán, độ dài toán hạng và chi phí bit cho một thuật toán số học bạn biết.

**Đáp án gợi ý**

1. Arithmetic complexity đếm phép toán trên số; bit complexity đếm thao tác trên các bit của toán hạng và kết quả.
2. \(\Theta(\log x)\) bit.
3. Phải xử lý từng vị trí bit và bit nhớ.
4. Tối đa \(B+1\) bit.
5. Mỗi phép cộng chỉ làm độ dài lớn nhất tăng tối đa một bit; sau \(K\) phép cộng tăng tối đa \(K\) bit.
6. Phép nhân có thể làm độ dài kết quả bằng tổng độ dài toán hạng; bình phương lặp có thể nhân đôi số bit mỗi bước.
7. \(O(B^2)\) với phép nhân phổ thông.
8. \(\ell(x_k)=\Theta(2^k)\) cho \(x_0=2\).
9. Vì toán hạng cuối đã có \(\Theta(2^n)\) bit; phép cộng và ghi kết quả phải xử lý các bit đó.
10. \(\Theta(e\log a)\) bit.
11. Mỗi bit đầu ra phải được ghi hoặc truyền ít nhất một lần.
12. Số vòng lặp, độ dài toán hạng ở từng vòng và chi phí phép chia/số dư.
13. Các hệ số trung gian có thể là số hữu tỉ lớn; chi phí nhân, chia và chuẩn hóa phụ thuộc số bit.
14. Độ dài bit của tử, mẫu và chi phí rút gọn GCD.
15. Giúp kiểm soát tăng trưởng phân số trung gian bằng cách duy trì phép tính nguyên và chia chính xác theo cấu trúc.
16. Số phép toán đa thức; độ dài mọi số trung gian đa thức; chi phí bit mỗi phép toán đa thức theo độ dài toán hạng.
17. Mỗi bước lấy modulo \(m\), nên số giữ lại có tối đa \(O(\log m)\) bit.
18. Có. Số biến không cho biết số bit lưu trong mỗi biến.
19. Khi nhiệm vụ chỉ cần giữ/trả biểu thức nén, nhưng nếu phải mở rộng và ghi toàn bộ chuỗi bit thì phải trả chi phí theo độ dài mở rộng.
20. Câu trả lời cần liệt kê từng phép toán, số lần, độ dài toán hạng và cộng các chi phí bit.

## 19. Ghi nhớ

Số phép toán số học và thời gian bit là hai đại lượng khác nhau. Cộng hai số \(B\) bit thường tốn \(O(B)\), nhân phổ thông tốn \(O(B^2)\), còn chia và GCD cũng có chi phí phụ thuộc số bit. Vì vậy, khi thuật toán dùng số nguyên hoặc phân số lớn, phải theo dõi kích thước các giá trị trung gian.

Có một ngoại lệ cần nhớ: nếu đầu vào được biểu diễn tường minh và thuật toán chỉ dùng phép cộng, \(K\) phép cộng làm độ dài số trung gian tăng tối đa \(K\) bit; do đó \(K\) đa thức theo độ dài đầu vào đủ để suy ra thời gian bit đa thức. Nhưng một thuật toán có phép nhân hoặc lũy thừa có thể tạo ra số dài hàm mũ sau chỉ một số đa thức phép toán. Kết luận thời gian bit đa thức chỉ vững khi cả số phép toán, kích thước trung gian và chi phí từng phép toán đều được chặn đa thức theo độ dài đầu vào.
