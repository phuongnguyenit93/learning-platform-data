# Hoán vị của các phần tử không hoàn toàn phân biệt

Khi sắp xếp một tập hợp gồm các phần tử đôi một khác nhau, có \(n!\) thứ tự. Nhưng trong nhiều bài toán, một số phần tử có cùng loại và được xem là giống hệt nhau. Đổi chỗ hai phần tử giống nhau không tạo ra cách sắp xếp mới. Vì vậy, lấy \(n!\) sẽ đếm lặp một số kết quả.

Ta xử lý sự trùng lặp bằng cách chia số hoán vị của các phần tử được tạm xem là phân biệt cho số cách đổi chỗ bên trong từng nhóm phần tử giống nhau. Kết quả là công thức hoán vị của một đa tập, còn gọi là hệ số đa thức trong trường hợp có nhiều nhóm.

## 1. Mô hình bài toán

Giả sử có tổng cộng \(n\) phần tử thuộc \(r\) loại. Các phần tử cùng loại không phân biệt được với nhau, còn hai loại khác nhau vẫn được xem là khác nhau. Gọi:

- \(n_1\) là số phần tử thuộc loại thứ nhất;
- \(n_2\) là số phần tử thuộc loại thứ hai;
- \(\ldots\)
- \(n_r\) là số phần tử thuộc loại thứ \(r\).

Ta có:

\[
n_1+n_2+\cdots+n_r=n.
\]

Mỗi cách sắp xếp là một dãy gồm \(n\) vị trí. Hai dãy được xem là cùng một cách nếu tại mọi vị trí, chúng chứa cùng loại phần tử. Chẳng hạn, với hai chữ A giống nhau và một chữ B, các dãy AAB, ABA và BAA là ba cách khác nhau; đổi chỗ hai chữ A không tạo ra cách mới.

## 2. Công thức hoán vị có phần tử lặp

Số cách sắp xếp \(n\) phần tử, trong đó có \(r\) loại với số lượng tương ứng \(n_1,n_2,\ldots,n_r\), là:

\[
\boxed{P=\frac{n!}{n_1!\,n_2!\cdots n_r!}}
\]

Trong đó \(n=n_1+n_2+\cdots+n_r\). Mỗi thừa số ở mẫu là giai thừa của số phần tử thuộc một loại, không phải giai thừa của số loại.

### Vì sao phải chia cho các giai thừa?

Hãy tạm gắn nhãn cho từng phần tử, kể cả những phần tử vốn giống nhau. Khi tất cả đều có nhãn riêng, có \(n!\) cách sắp xếp.

Sau đó bỏ các nhãn để trở về bài toán ban đầu. Với một dãy đã bỏ nhãn, ta có thể gắn lại nhãn cho \(n_1\) vị trí thuộc loại thứ nhất theo \(n_1!\) cách, cho \(n_2\) vị trí thuộc loại thứ hai theo \(n_2!\) cách, và tương tự cho các loại còn lại. Do đó, mỗi dãy không phân biệt nhãn đã bị đếm đúng \(n_1!n_2!\cdots n_r!\) lần trong số \(n!\).

Chia số cách đếm có nhãn cho số lần lặp này, ta thu được:

\[
P=\frac{n!}{n_1!n_2!\cdots n_r!}.
\]

### Kiểm tra với AAB

Nếu tạm phân biệt hai chữ A thành A₁ và A₂, ba chữ A₁, A₂, B có \(3!=6\) cách sắp xếp. Nhưng mỗi dãy không gắn nhãn chỉ xuất hiện hai lần, vì A₁ và A₂ có thể đổi chỗ cho nhau. Số dãy khác nhau là:

\[
P=\frac{3!}{2!}=3.
\]

Ba kết quả là AAB, ABA và BAA.

## 3. Cách nhìn qua việc chọn vị trí

Ta cũng có thể đếm bằng cách chọn vị trí cho từng loại phần tử:

1. Chọn \(n_1\) trong \(n\) vị trí cho loại thứ nhất: \(\binom{n}{n_1}\) cách.
2. Chọn \(n_2\) trong \(n-n_1\) vị trí còn lại cho loại thứ hai: \(\binom{n-n_1}{n_2}\) cách.
3. Tiếp tục cho đến khi đã gán loại cho mọi vị trí.

Nhân các lựa chọn:

\[
\begin{aligned}
P
&=\binom{n}{n_1}
  \binom{n-n_1}{n_2}\cdots\\
&=\frac{n!}{n_1!(n-n_1)!}
  \cdot\frac{(n-n_1)!}{n_2!(n-n_1-n_2)!}
  \cdots\\
&=\frac{n!}{n_1!n_2!\cdots n_r!}.
\end{aligned}
\]

Cách nhìn này cho thấy công thức cũng chính là số cách phân chia \(n\) vị trí thành các nhóm có kích thước đã cho, trong đó thứ tự bên trong mỗi nhóm không quan trọng.

## 4. Ví dụ có lời giải

### Ví dụ 1: Sắp xếp các chữ trong BANANA

Từ BANANA có sáu chữ cái, gồm:

- A xuất hiện 3 lần;
- N xuất hiện 2 lần;
- B xuất hiện 1 lần.

Nếu xem cả sáu chữ là khác nhau thì có \(6!\) thứ tự. Tuy nhiên, đổi chỗ các chữ A với nhau có \(3!\) cách và đổi chỗ các chữ N với nhau có \(2!\) cách mà không làm thay đổi dãy chữ nhìn thấy. Vì vậy:

\[
P=\frac{6!}{3!\,2!\,1!}
 =\frac{720}{6\cdot2}
 =60.
\]

Có 60 cách sắp xếp khác nhau các chữ của BANANA.

### Ví dụ 2: Sắp xếp các chữ trong LEVEL

LEVEL có năm chữ cái: L xuất hiện 2 lần, E xuất hiện 2 lần và V xuất hiện 1 lần. Số cách sắp xếp là:

\[
P=\frac{5!}{2!\,2!\,1!}
 =\frac{120}{4}
 =30.
\]

### Ví dụ 3: Xâu nhị phân có số bit 0 và bit 1 cố định

Một xâu nhị phân dài 8 có đúng năm bit 0 và ba bit 1. Các bit 0 giống nhau, các bit 1 cũng giống nhau. Chỉ cần chọn ba vị trí đặt bit 1; năm vị trí còn lại tự động là bit 0:

\[
P=\frac{8!}{5!\,3!}=\binom{8}{3}=56.
\]

Do đó có 56 xâu nhị phân thỏa mãn điều kiện.

### Ví dụ 4: Xếp các thẻ thuộc ba màu

Có 9 thẻ được xếp thành một hàng, gồm 4 thẻ đỏ giống nhau, 3 thẻ xanh giống nhau và 2 thẻ vàng giống nhau. Số dãy màu khác nhau là:

\[
P=\frac{9!}{4!\,3!\,2!}=1260.
\]

Nếu các thẻ cùng màu có ký hiệu riêng và cần phân biệt từng thẻ, giả thiết của bài toán thay đổi; khi đó không được chia cho giai thừa số thẻ cùng màu.

## 5. Liên hệ với hoán vị thông thường và hệ số đa thức

Công thức tổng quát bao gồm các trường hợp quen thuộc:

- **Mọi phần tử khác nhau:** mỗi loại chỉ có một phần tử, nên \(n_i=1\) và \(P=n!\).
- **Mọi phần tử giống nhau:** chỉ có một loại với \(n_1=n\), nên \(P=n!/n!=1\).
- **Có một số nhóm lặp:** chia \(n!\) cho giai thừa số lượng của từng nhóm.

Biểu thức

\[
\binom{n}{n_1,n_2,\ldots,n_r}
=\frac{n!}{n_1!n_2!\cdots n_r!}
\]

được gọi là hệ số đa thức. Nó đếm số cách tạo một dãy có đúng \(n_i\) vị trí mang loại thứ \(i\), với mọi vị trí được sử dụng.

## 6. Quy trình giải bài toán

Khi gặp bài toán sắp xếp có phần tử lặp, hãy thực hiện lần lượt:

1. Xác định chính xác điều gì được xem là giống nhau. Hai phần tử chỉ được gộp vào một loại khi việc đổi chỗ chúng không tạo ra kết quả mới.
2. Đếm tổng số phần tử \(n\).
3. Liệt kê số lần xuất hiện \(n_1,n_2,\ldots,n_r\) của từng loại và kiểm tra tổng các số này bằng \(n\).
4. Thay vào công thức \(n!/(n_1!n_2!\cdots n_r!)\).
5. Kiểm tra các giả thiết: thứ tự có quan trọng không, mọi vị trí có được sử dụng không, và có điều kiện bổ sung nào hạn chế vị trí hay không.

Nếu đề bài có thêm điều kiện như hai phần tử cùng loại không được đứng cạnh nhau, công thức trên chỉ đếm mọi cách sắp xếp không ràng buộc. Cần kết hợp thêm phương pháp đếm phù hợp với điều kiện đó.

## 7. Một số lỗi thường gặp

- **Chỉ chia cho một nhóm lặp:** nếu có nhiều loại lặp, phải chia cho giai thừa số lượng của từng loại.
- **Chia cho số lượng thay vì giai thừa:** có 3 phần tử giống nhau thì số cách đổi nhãn là \(3!\), không phải 3.
- **Chia cho giai thừa số loại:** mẫu số phụ thuộc vào số phần tử của từng loại, không phụ thuộc trực tiếp vào số loại.
- **Gộp các phần tử chỉ trông giống nhau:** nếu bài toán xem từng phần tử là đối tượng riêng biệt, chúng vẫn phải được phân biệt khi đếm.
- **Bỏ qua điều kiện bổ sung:** công thức cơ bản giả định mọi thứ tự tuyến tính đều hợp lệ. Điều kiện về vị trí hoặc khoảng cách có thể làm thay đổi cách đếm.

## 8. Tính toán bằng chương trình

Trong bài toán lập trình, ta thường đã biết số lượng phần tử của từng loại. Có thể tính trực tiếp bằng giai thừa và phép chia nguyên:

~~~python
from math import factorial

def count_multiset_permutations(counts):
    if any(count < 0 for count in counts):
        raise ValueError("So luong phan tu khong the am")

    total = sum(counts)
    denominator = 1
    for count in counts:
        denominator *= factorial(count)

    return factorial(total) // denominator


print(count_multiset_permutations([3, 2, 1]))  # 60
print(count_multiset_permutations([5, 3]))     # 56
~~~

Danh sách counts chứa số lượng của từng loại phần tử. Chương trình dùng phép chia nguyên vì kết quả của công thức luôn là số nguyên. Với dữ liệu lớn, cần chú ý giới hạn kiểu số của ngôn ngữ lập trình; Python hỗ trợ số nguyên độ dài tùy ý, còn một số ngôn ngữ khác có thể cần kiểu số lớn hoặc cách tính theo tổ hợp để tránh tràn số.

## 9. Ý nghĩa trong khoa học máy tính

Hoán vị có phần tử lặp xuất hiện khi đếm các chuỗi ký hiệu, xâu nhị phân có số bit cố định, chuỗi sự kiện có nhiều sự kiện cùng loại, hoặc các cấu hình được biểu diễn bằng nhiều giá trị trùng nhau. Nhận diện đúng các nhóm phần tử tương đương giúp tránh đếm trùng khi phân tích không gian trạng thái và khi ước lượng số trường hợp cần duyệt.

Ví dụ, nếu một thuật toán cần xét mọi chuỗi gồm 4 ký hiệu X và 2 ký hiệu Y, số chuỗi khác nhau là:

\[
\frac{6!}{4!\,2!}=15,
\]

thay vì \(6!=720\) cách gán nhãn cho sáu vị trí. Mô hình đúng giúp ta ước lượng số trường hợp thực sự cần xét và chọn cách sinh dữ liệu phù hợp.

## 10. Tự kiểm tra

**Bài 1.** Có bao nhiêu cách sắp xếp các chữ trong MISS?

MISS có bốn chữ, trong đó S xuất hiện hai lần; M và I mỗi chữ xuất hiện một lần:

\[
\frac{4!}{2!\,1!\,1!}=12.
\]

**Bài 2.** Có bao nhiêu xâu độ dài 7 gồm đúng bốn bit 0 và ba bit 1?

\[
\frac{7!}{4!\,3!}=\binom{7}{3}=35.
\]

**Bài 3.** Một dãy gồm 10 ký hiệu có ba loại, lần lượt xuất hiện 4, 4 và 2 lần. Có bao nhiêu dãy khác nhau?

\[
\frac{10!}{4!\,4!\,2!}=3150.
\]

Trong cả ba bài, điều quan trọng là xác định số lần xuất hiện của mỗi loại trước khi áp dụng công thức. Khi các phần tử cùng loại được xem là không phân biệt, mỗi cách sắp xếp chỉ được tính một lần.
