# Định lý đa thức (multinomial) và hệ số đa thức

Định lý nhị thức mô tả khai triển của tổng hai số hạng. Khi tổng có từ ba số hạng trở lên, ta cần một công thức tổng quát hơn: **định lý đa thức** (multinomial theorem). Các hệ số xuất hiện trong khai triển được gọi là **hệ số đa thức** (multinomial coefficients). Chúng cũng đếm số cách sắp xếp một tập phần tử có nhiều loại trùng nhau, hoặc số cách phân các vị trí vào nhiều nhóm có kích thước đã định.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Hệ số đa thức giúp mô hình hóa các cấu hình có nhiều nhóm, đếm chuỗi có số lần xuất hiện ký hiệu được quy định và phân tích số trường hợp trong thuật toán.

## 1. Hệ số đa thức

Cho \(n\) phần tử và \(r\) số nguyên không âm \(k_1,k_2,\ldots,k_r\) thỏa:

\[
k_1+k_2+\cdots+k_r=n.
\]

**Hệ số đa thức** tương ứng được ký hiệu:

\[
\binom{n}{k_1,k_2,\ldots,k_r}
\]

và được định nghĩa bởi:

\[
\boxed{
\binom{n}{k_1,k_2,\ldots,k_r}
=\frac{n!}{k_1!k_2!\cdots k_r!}.
}
\]

Các giá trị \(k_i\) cho biết số phần tử thuộc nhóm thứ \(i\). Mẫu số loại bỏ những hoán đổi bên trong từng nhóm không tạo ra kết quả mới.

### Ví dụ tính trực tiếp

Giả sử có 7 vị trí cần điền, trong đó:

- 3 vị trí nhận ký hiệu A;
- 2 vị trí nhận ký hiệu B;
- 2 vị trí nhận ký hiệu C.

Số chuỗi khác nhau là:

\[
\binom{7}{3,2,2}
=\frac{7!}{3!\,2!\,2!}
=\frac{5040}{24}
=210.
\]

Thứ tự vị trí được giữ nguyên; các ký hiệu cùng loại không phân biệt với nhau. Chẳng hạn, nếu đổi chỗ hai chữ A, chuỗi hiển thị không thay đổi.

## 2. Vì sao công thức có dạng phân số giai thừa?

Hãy xem \(n\) vị trí là phân biệt. Nếu tạm gắn nhãn riêng cho tất cả phần tử, có \(n!\) cách sắp xếp chúng.

Nhưng trong kết quả cuối cùng, \(k_1\) phần tử thuộc loại thứ nhất giống nhau, \(k_2\) phần tử thuộc loại thứ hai giống nhau, và tương tự cho các loại còn lại. Với một chuỗi hiển thị cố định:

- Có \(k_1!\) cách hoán đổi các nhãn tạm bên trong nhóm thứ nhất.
- Có \(k_2!\) cách hoán đổi các nhãn tạm bên trong nhóm thứ hai.
- ...
- Có \(k_r!\) cách hoán đổi các nhãn tạm bên trong nhóm thứ \(r\).

Những hoán đổi này không tạo chuỗi mới. Vì các nhóm độc lập, mỗi chuỗi hiển thị bị đếm đúng \(k_1!k_2!\cdots k_r!\) lần. Chia \(n!\) cho số lần đếm lặp đó, ta được:

\[
\binom{n}{k_1,\ldots,k_r}
=\frac{n!}{\prod_{i=1}^{r}k_i!}.
\]

### Cách hiểu bằng cách chọn nhóm lần lượt

Ta cũng có thể chọn vị trí cho từng loại theo thứ tự:

1. Chọn \(k_1\) vị trí trong \(n\) vị trí.
2. Chọn \(k_2\) vị trí trong \(n-k_1\) vị trí còn lại.
3. Tiếp tục cho đến nhóm cuối.

Số cách là:

\[
\binom{n}{k_1}
\cdot\binom{n-k_1}{k_2}
\cdots
\binom{n-k_1-\cdots-k_{r-1}}{k_r}.
\]

Rút gọn tích các hệ số nhị thức:

\[
\begin{aligned}
&\frac{n!}{k_1!(n-k_1)!}
\cdot
\frac{(n-k_1)!}{k_2!(n-k_1-k_2)!}
\cdots\\
&\qquad=\frac{n!}{k_1!k_2!\cdots k_r!}.
\end{aligned}
\]

Hai cách đếm dẫn đến cùng công thức.

## 3. Định lý đa thức

Với \(n\) là số nguyên không âm và \(x_1,x_2,\ldots,x_r\) là các biến giao hoán, ta có:

\[
\boxed{
(x_1+x_2+\cdots+x_r)^n
=
\sum_{\substack{k_1+\cdots+k_r=n\\k_i\geq0}}
\binom{n}{k_1,k_2,\ldots,k_r}
x_1^{k_1}x_2^{k_2}\cdots x_r^{k_r}.
}
\]

Tổng được lấy trên mọi bộ số nguyên không âm \((k_1,\ldots,k_r)\) có tổng bằng \(n\).

Mỗi hạng tử ứng với một cách phân bổ \(n\) lần chọn giữa \(r\) biến. Số mũ \(k_i\) cho biết biến \(x_i\) được chọn bao nhiêu lần; hệ số đa thức đếm số thứ tự tạo ra cùng bộ số mũ đó.

### Trường hợp nhị thức

Khi \(r=2\), ta có \(k_2=n-k_1\), vì vậy:

\[
(x+y)^n
=\sum_{k=0}^{n}\binom{n}{k}x^{n-k}y^k.
\]

Đây chính là định lý nhị thức. Như vậy, định lý đa thức mở rộng định lý nhị thức từ hai số hạng sang bất kỳ số lượng hữu hạn số hạng nào.

## 4. Chứng minh định lý đa thức bằng cách đếm

Viết lũy thừa thành tích:

\[
(x_1+\cdots+x_r)^n
=\underbrace{(x_1+\cdots+x_r)\cdots(x_1+\cdots+x_r)}_{n\text{ thừa số}}.
\]

Khi khai triển, từ mỗi thừa số ta chọn đúng một biến. Vì có \(n\) thừa số, mỗi cách chọn tạo ra một tích gồm \(n\) biến.

Xét hạng tử:

\[
x_1^{k_1}x_2^{k_2}\cdots x_r^{k_r},
\qquad k_1+\cdots+k_r=n.
\]

Để tạo ra hạng tử này, cần chọn:

- \(k_1\) trong \(n\) thừa số để lấy \(x_1\);
- \(k_2\) trong các thừa số còn lại để lấy \(x_2\);
- tiếp tục tương tự cho các biến khác.

Số cách chọn là:

\[
\binom{n}{k_1}
\cdot\binom{n-k_1}{k_2}
\cdots
=\frac{n!}{k_1!k_2!\cdots k_r!}.
\]

Do đó hệ số của hạng tử đã xét chính là hệ số đa thức. Mọi hạng tử trong khai triển đều có dạng này, nên định lý được chứng minh.

## 5. Ví dụ khai triển ba số hạng

Khai triển:

\[
(x+y+z)^3.
\]

Các bộ số mũ không âm có tổng bằng 3 gồm:

- Một biến có số mũ 3: \((3,0,0)\) và các hoán vị.
- Một biến có số mũ 2, một biến có số mũ 1: \((2,1,0)\) và các hoán vị.
- Ba biến đều có số mũ 1: \((1,1,1)\).

Hệ số tương ứng:

\[
\binom{3}{3,0,0}=1,\qquad
\binom{3}{2,1,0}=3,\qquad
\binom{3}{1,1,1}=6.
\]

Vì vậy:

\[
\begin{aligned}
(x+y+z)^3
={}&x^3+y^3+z^3\\
&+3x^2y+3x^2z+3xy^2\\
&+3xz^2+3y^2z+3yz^2\\
&+6xyz.
\end{aligned}
\]

Hạng tử \(xyz\) có hệ số \(6=3!\), vì ba biến có thể xuất hiện theo \(3!\) thứ tự trong ba thừa số.

### Một ví dụ với số mũ không bằng nhau

Xét hạng tử \(x^2y^3z\) trong khai triển \((x+y+z)^6\). Bộ số mũ là \((2,3,1)\), nên hệ số của nó bằng:

\[
\binom{6}{2,3,1}
=\frac{6!}{2!\,3!\,1!}
=60.
\]

Do đó hạng tử này là \(60x^2y^3z\).

## 6. Các tính chất quan trọng của hệ số đa thức

### Tính nguyên và tính đối xứng

Với các \(k_i\) không âm có tổng \(n\), hệ số đa thức là số nguyên không âm. Công thức không thay đổi nếu hoán vị các \(k_i\):

\[
\binom{n}{k_1,k_2,\ldots,k_r}
=
\binom{n}{k_{\pi(1)},k_{\pi(2)},\ldots,k_{\pi(r)}}
\]

với mọi hoán vị \(\pi\) của các chỉ số. Điều này phản ánh việc đổi tên các nhóm không làm thay đổi số cách phân chia vị trí khi kích thước nhóm được đổi theo cùng cách.

### Trường hợp biên

Nếu một nhóm có kích thước \(0\), ta có \(0!=1\), nên:

\[
\binom{n}{k_1,\ldots,k_{r-1},0}
=\binom{n}{k_1,\ldots,k_{r-1}}.
\]

Nếu chỉ một \(k_i=n\) và các số còn lại bằng \(0\), hệ số bằng \(1\). Chỉ có một cách gán tất cả vị trí cho cùng một loại.

### Tổng tất cả hệ số trong một hàng

Cho mọi biến bằng \(1\) trong định lý đa thức:

\[
(1+1+\cdots+1)^n
=
\sum_{\substack{k_1+\cdots+k_r=n\\k_i\geq0}}
\binom{n}{k_1,\ldots,k_r}.
\]

Vế trái có \(r\) số hạng bằng \(1\), do đó:

\[
\boxed{
\sum_{\substack{k_1+\cdots+k_r=n\\k_i\geq0}}
\binom{n}{k_1,\ldots,k_r}
=r^n.
}
\]

Ý nghĩa đếm: mỗi trong \(n\) vị trí được gán độc lập một trong \(r\) loại, có \(r^n\) chuỗi. Vế tổng chia các chuỗi theo số lần xuất hiện của từng loại.

### Công thức truy hồi đa thức

Với \(n\geq1\) và \(k_1+\cdots+k_r=n\), ta có:

\[
\boxed{
\binom{n}{k_1,\ldots,k_r}
=
\sum_{j=1}^{r}
\binom{n-1}{k_1,\ldots,k_j-1,\ldots,k_r}.
}
\]

Quy ước một hệ số ở vế phải bằng \(0\) nếu một chỉ số bị giảm thành số âm. Có thể chứng minh bằng cách xét loại của phần tử ở vị trí cuối cùng: nó thuộc đúng một trong \(r\) loại. Nếu phần tử cuối thuộc loại \(j\), còn \(k_j-1\) phần tử loại đó cần xếp trong \(n-1\) vị trí đầu.

### Số bộ số mũ và số hạng khác nhau

Số bộ số nguyên không âm \((k_1,\ldots,k_r)\) thỏa tổng bằng \(n\) là:

\[
\boxed{\binom{n+r-1}{r-1}.}
\]

Đây là bài toán chia \(n\) vật giống nhau vào \(r\) nhóm có nhãn, có thể có nhóm rỗng (phương pháp ngôi sao và vạch ngăn). Nếu các biến \(x_1,\ldots,x_r\) là các biến hình thức độc lập, đây cũng là số đơn thức có thể xuất hiện trong khai triển sau khi gộp các hạng tử đồng dạng. Một số hệ số có thể lớn hơn \(1\), nhưng mỗi bộ số mũ chỉ tạo một đơn thức.

## 7. Hệ số đa thức đếm những gì?

Hệ số đa thức có nhiều cách diễn giải tương đương.

### Sắp xếp một đa tập

Giả sử có \(n\) ký hiệu, trong đó ký hiệu loại \(i\) xuất hiện \(k_i\) lần. Số chuỗi phân biệt là:

\[
\frac{n!}{k_1!k_2!\cdots k_r!}.
\]

Ví dụ, từ TOANHOC có 7 chữ cái, trong đó chữ O xuất hiện hai lần và các chữ còn lại xuất hiện một lần. Số chuỗi khác nhau là:

\[
\frac{7!}{2!}=2520.
\]

Công thức đa thức áp dụng trực tiếp khi các ký hiệu cùng loại không phân biệt.

### Chia vị trí thành các nhóm có nhãn

Cho \(n\) tác vụ phân biệt và \(r\) máy chủ có nhãn. Cần giao đúng \(k_i\) tác vụ cho máy chủ \(i\), với tổng số tác vụ là \(n\). Số cách phân công là:

\[
\binom{n}{k_1,\ldots,k_r}.
\]

Máy chủ có nhãn nên đổi tác vụ giữa hai máy chủ tạo ra cách phân công khác.

### Đếm chuỗi có số lần xuất hiện xác định

Một chuỗi độ dài \(n\) dùng \(r\) ký hiệu, trong đó ký hiệu thứ \(i\) xuất hiện đúng \(k_i\) lần, có số cách:

\[
\binom{n}{k_1,\ldots,k_r}.
\]

Ví dụ, chuỗi dài 8 dùng A ba lần, B ba lần và C hai lần có:

\[
\binom{8}{3,3,2}
=\frac{8!}{3!\,3!\,2!}
=560
\]

cách.

### Đếm kết quả của nhiều lựa chọn loại trừ nhau

Trong khai triển \((x_1+\cdots+x_r)^n\), mỗi vị trí chọn đúng một trong \(r\) loại. Hệ số đa thức đếm số cách có cùng số lượng từng loại. Cách nhìn này hữu ích khi chia các trường hợp của một thuật toán thành các loại thao tác hoặc trạng thái.

## 8. Phân biệt hệ số đa thức với tổ hợp lặp

Hai công thức có thể xuất hiện trong bài toán nhiều nhóm nhưng mô tả hai đối tượng khác nhau:

| Bài toán | Công thức | Đối tượng được phân biệt |
|---|---|---|
| Sắp xếp \(n\) phần tử có \(k_i\) phần tử cùng loại | \(\frac{n!}{k_1!\cdots k_r!}\) | Vị trí trong chuỗi; thứ tự có ý nghĩa |
| Chọn số lượng từ \(r\) loại sao cho tổng là \(n\), không xét thứ tự | \(\binom{n+r-1}{r-1}\) | Chỉ số lượng của mỗi loại |

Ví dụ, với 3 loại ký hiệu A, B, C và tổng cộng 4 ký hiệu:

- Số cách chọn số lượng A, B, C là 4: \(\binom{4+3-1}{3-1}=\binom{6}{2}=15\) bộ số lượng.
- Nếu số lượng đã cố định là 2 A, 1 B, 1 C, số chuỗi sắp xếp là \(\frac{4!}{2!1!1!}=12\).

Một công thức đếm các bộ số lượng; công thức kia đếm thứ tự sắp xếp cho một bộ số lượng cố định.

## 9. Ứng dụng trong khoa học máy tính

### Đếm chuỗi và dữ liệu phân loại

Khi cần sinh hoặc kiểm thử các chuỗi có số lần xuất hiện ký hiệu đã quy định, hệ số đa thức cho biết chính xác số chuỗi cần xét. Ví dụ, kiểm thử chuỗi dài 8 với ba ký hiệu có tần suất \(3,3,2\) cần xét 560 chuỗi nếu mọi chuỗi phân biệt theo vị trí đều được xem là trường hợp khác nhau.

### Phân công tác vụ vào các máy chủ

Giả sử có 12 tác vụ phân biệt cần chia cho ba máy chủ A, B, C theo số lượng lần lượt là 5, 4 và 3. Số cách giao tác vụ là:

\[
\binom{12}{5,4,3}
=\frac{12!}{5!\,4!\,3!}
=27.720.
\]

Nếu các máy chủ không có nhãn hoặc có những ràng buộc khác, mô hình phải thay đổi; không được dùng trực tiếp công thức trên mà bỏ qua nhãn.

### Phân tích số trạng thái theo loại

Một trạng thái có \(n\) vị trí, mỗi vị trí thuộc một trong \(r\) loại. Nếu thuật toán chỉ quan tâm số lượng phần tử của từng loại, số bộ đếm tần suất có thể có là \(\binom{n+r-1}{r-1}\). Nếu thuật toán quan tâm vị trí cụ thể, tổng số chuỗi là \(r^n\). Hệ số đa thức cho biết có bao nhiêu chuỗi cùng chia sẻ một bộ tần suất.

### Phân tích xác suất nhiều kết quả loại

Nếu mỗi vị trí độc lập nhận một trong \(r\) kết quả và xác suất của loại \(i\) là \(p_i\), với \(\sum_i p_i=1\), xác suất có đúng \(k_i\) lần xuất hiện của mỗi loại là:

\[
\binom{n}{k_1,\ldots,k_r}
\prod_{i=1}^{r}p_i^{k_i}.
\]

Hệ số đa thức đếm số chuỗi có cùng tần suất; tích xác suất của một chuỗi cụ thể được nhân với số chuỗi đó. Đây là công thức phân phối đa thức trong xác suất.

## 10. Tính hệ số đa thức trong chương trình

Có thể tính bằng công thức giai thừa, nhưng cần tránh kiểu số nguyên có giới hạn vì \(n!\) tăng rất nhanh. Với Java, lớp BigInteger lưu số nguyên có độ dài tùy ý.

Một cách tính trực tiếp bằng giai thừa:

~~~java
import java.math.BigInteger;

static BigInteger factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    BigInteger result = BigInteger.ONE;
    for (long i = 2; i <= n; i++) {
        result = result.multiply(BigInteger.valueOf(i));
    }
    return result;
}

static BigInteger multinomial(int... counts) {
    if (counts.length == 0) {
        throw new IllegalArgumentException("at least one category is required");
    }

    int total = 0;
    for (int count : counts) {
        if (count < 0) {
            throw new IllegalArgumentException("counts must be non-negative");
        }
        total = Math.addExact(total, count);
    }

    BigInteger result = factorial(total);
    for (int count : counts) {
        result = result.divide(factorial(count));
    }
    return result;
}
~~~

Hàm kiểm tra mọi số lượng không âm, cộng tổng bằng Math.addExact để phát hiện tràn khi cộng kiểu int, sau đó tính:

\[
\frac{(k_1+\cdots+k_r)!}{k_1!\cdots k_r!}.
\]

Phép chia là chính xác vì hệ số đa thức luôn là số nguyên. BigInteger tránh tràn ở các phép nhân giai thừa và giữ kết quả chính xác.

Một cách khác là nhân các hệ số nhị thức tuần tự:

\[
\binom{n}{k_1}
\cdot\binom{n-k_1}{k_2}
\cdots
=\binom{n}{k_1,\ldots,k_r}.
\]

Cách này có thể giảm kích thước một số giá trị trung gian so với việc tạo riêng toàn bộ giai thừa, nhất là khi dùng hàm tính tổ hợp bằng tích rút gọn.

## 11. Quy trình giải bài toán hệ số đa thức

Khi gặp bài toán có nhiều loại phần tử, hãy thực hiện:

1. Xác định tổng số vị trí hoặc phần tử \(n\).
2. Xác định có bao nhiêu loại \(r\), và các phần tử cùng loại có được xem là giống nhau không.
3. Ghi số lượng mỗi loại \(k_1,\ldots,k_r\).
4. Kiểm tra điều kiện \(k_i\geq0\) và \(\sum_i k_i=n\).
5. Xác định kết quả có phân biệt vị trí hay chỉ phân biệt số lượng từng loại.
6. Nếu đếm chuỗi hoặc phân công vào nhóm có nhãn với kích thước cố định, dùng hệ số đa thức.
7. Nếu chỉ đếm bộ số lượng, cân nhắc công thức ngôi sao và vạch ngăn.
8. Kiểm tra bằng một trường hợp nhỏ hoặc bằng cách cộng tất cả hệ số theo tính chất tổng \(r^n\).

Đặc biệt, cần xác định nhóm có nhãn hay không. Hệ số đa thức đang đếm các nhóm loại được phân biệt bởi chỉ số \(i\). Nếu hoán đổi hai nhóm được xem là cùng kết quả, phải phân tích thêm số lần đếm trùng.

## 12. Những lỗi thường gặp

- **Quên điều kiện tổng:** các số \(k_i\) phải không âm và tổng bằng \(n\).
- **Nhầm hệ số đa thức với tổ hợp lặp:** một bên đếm cách sắp xếp vị trí, bên kia đếm bộ số lượng.
- **Chỉ chia cho một giai thừa:** phải chia cho giai thừa của số lần xuất hiện ở từng loại.
- **Coi các phần tử cùng loại là phân biệt:** làm kết quả bị đếm nhiều lần.
- **Bỏ qua nhãn nhóm:** máy chủ A và B có tên khác nhau nên hoán đổi tác vụ giữa hai máy chủ có thể tạo cách phân công mới.
- **Quên trường hợp một loại có số lượng bằng 0:** dùng \(0!=1\), không loại bỏ nhóm đó khỏi công thức một cách sai lệch.
- **Nhầm số đơn thức với tổng hệ số:** số bộ số mũ là \(\binom{n+r-1}{r-1}\), còn tổng hệ số là \(r^n\).
- **Dùng kiểu số nguyên nhỏ:** giai thừa và hệ số đa thức có thể vượt giới hạn kiểu số nguyên thông thường.

## 13. Bài tập tự kiểm tra

**Bài 1.** Tính:

\[
\binom{6}{2,2,2}.
\]

**Bài 2.** Có bao nhiêu chuỗi dài 5 gồm đúng hai ký hiệu A, hai ký hiệu B và một ký hiệu C?

**Bài 3.** Khai triển \((x+y+z)^3\), giải thích vì sao hệ số của \(xyz\) bằng 6.

**Bài 4.** Tính hệ số của \(a^2b^3c^2\) trong khai triển \((a+b+c)^7\).

**Bài 5.** Chứng minh tổng các hệ số đa thức trong khai triển \((x_1+\cdots+x_r)^n\) bằng \(r^n\).

**Bài 6.** Có 10 tác vụ phân biệt cần giao cho ba máy chủ có nhãn, lần lượt nhận 4, 3 và 3 tác vụ. Có bao nhiêu cách phân công?

**Bài 7.** Với 4 loại ký hiệu và chuỗi dài 6, có bao nhiêu bộ tần suất không âm có thể có?

**Bài 8.** Phân biệt số chuỗi có đúng 2 A, 2 B, 1 C với số bộ số lượng có tổng bằng 5 từ ba loại A, B, C.

### Đáp án gợi ý

1. \(\frac{6!}{2!2!2!}=90\).
2. \(\frac{5!}{2!2!1!}=30\) chuỗi.
3. \((x+y+z)^3=x^3+y^3+z^3+3x^2y+3x^2z+3xy^2+3xz^2+3y^2z+3yz^2+6xyz\). Ba biến phải được chọn một lần từ ba thừa số, có \(3!=6\) thứ tự.
4. \(\frac{7!}{2!3!2!}=210\).
5. Đặt mọi biến bằng \(1\) trong định lý đa thức. Vế trái thành \(r^n\), vế phải là tổng tất cả hệ số đa thức.
6. \(\frac{10!}{4!3!3!}=4.200\) cách.
7. Số bộ tần suất là \(\binom{6+4-1}{4-1}=\binom{9}{3}=84\).
8. Số chuỗi có bộ tần suất cố định \((2,2,1)\) là \(\frac{5!}{2!2!1!}=30\). Số bộ tần suất bất kỳ là \(\binom{5+3-1}{3-1}=\binom{7}{2}=21\).

## Kết luận

Hệ số đa thức \(\frac{n!}{k_1!\cdots k_r!}\) đếm số cách sắp xếp \(n\) vị trí thành \(r\) loại có số lượng cố định, hoặc số chuỗi có tần suất ký hiệu đã cho. Định lý đa thức dùng các hệ số này để khai triển \((x_1+\cdots+x_r)^n\). Các tính chất đối xứng, truy hồi và tổng hệ số \(r^n\) cung cấp công cụ tính toán và kiểm tra. Cần phân biệt việc đếm thứ tự sắp xếp với việc đếm bộ số lượng, đồng thời xác định rõ các nhóm có nhãn hay không trước khi áp dụng công thức.
