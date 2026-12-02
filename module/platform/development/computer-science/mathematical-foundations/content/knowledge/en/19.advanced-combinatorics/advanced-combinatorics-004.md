# Định lý đa thức (multinomial) và hệ số đa thức

## 1. Từ hai lựa chọn đến nhiều lựa chọn

Định lý nhị thức mô tả khai triển của \((x+y)^n\). Khi có nhiều hơn hai hạng tử, câu hỏi tự nhiên là:

> Trong khai triển \((x_1+x_2+\cdots+x_m)^n\), hệ số của một đơn thức đã cho bằng bao nhiêu?

Định lý đa thức, thường gọi là **multinomial theorem**, trả lời câu hỏi đó bằng **hệ số đa thức**. Cùng một hệ số xuất hiện trong các bài toán:

- Sắp xếp một dãy có các ký hiệu lặp lại.
- Chia một tập đối tượng phân biệt thành các nhóm có nhãn với kích thước định trước.
- Đếm các phép gán có số lần sử dụng từng giá trị đã biết.
- Tính xác suất số lần xuất hiện của nhiều loại kết quả trong các phép thử độc lập.

Trong chương **Tổ hợp nâng cao**, chủ đề này kết nối khai triển đại số với nguyên lý đếm. Đối với nền tảng toán học của khoa học máy tính, sự kết nối giúp ta đọc được ý nghĩa của hệ số, xây dựng cách tính chính xác và nhận diện các không gian phương án có cùng cấu trúc.

## 2. Ký hiệu và điều kiện

Cho số nguyên \(n\ge0\), số nguyên \(m\ge1\), và các số nguyên không âm

\[
n_1,n_2,\ldots,n_m
\]

thỏa mãn

\[
n_1+n_2+\cdots+n_m=n.
\]

**Hệ số đa thức** được định nghĩa bởi:

\[
\boxed{
\binom{n}{n_1,n_2,\ldots,n_m}
=\frac{n!}{n_1!n_2!\cdots n_m!}.
}
\]

Trong đó \(0!=1\). Một giá trị \(n_i=0\) có nghĩa là loại thứ \(i\) không xuất hiện; đây vẫn là trường hợp hợp lệ.

Ví dụ:

\[
\binom{6}{2,3,1}
=\frac{6!}{2!3!1!}=60.
\]

Nếu có một \(n_i<0\), hoặc tổng các \(n_i\) khác \(n\), bộ chỉ số không đáp ứng định nghĩa trên. Trong các công thức tổng và truy hồi, ta có thể mở rộng quy ước hệ số của bộ chỉ số không hợp lệ bằng 0, nhưng cần nêu rõ quy ước đó.

Với \(m=2\), hệ số đa thức trở thành hệ số nhị thức:

\[
\binom{n}{k,n-k}=\frac{n!}{k!(n-k)!}=\binom nk.
\]

## 3. Phát biểu định lý đa thức

Với các biến giao hoán \(x_1,\ldots,x_m\):

\[
\boxed{
(x_1+x_2+\cdots+x_m)^n
=
\sum_{\substack{n_1+\cdots+n_m=n\\n_1,\ldots,n_m\ge0}}
\binom{n}{n_1,\ldots,n_m}
\prod_{i=1}^{m}x_i^{n_i}.
}
\]

Mỗi bộ số mũ không âm có tổng \(n\) đóng góp đúng một đơn thức. Hệ số của đơn thức

\[
x_1^{n_1}\cdots x_m^{n_m}
\]

là \(\binom{n}{n_1,\ldots,n_m}\).

Khi \(n=0\), chỉ có bộ chỉ số \((0,\ldots,0)\), và hai vế đều bằng 1. Trong ngôn ngữ đa thức, mỗi \(x_i^0\) là nhân tử 1.

Điều kiện giao hoán cho phép gom các tích có cùng số lần xuất hiện của mỗi biến thành một đơn thức. Với các đối tượng không giao hoán, chẳng hạn ma trận tùy ý, \(AB\) và \(BA\) có thể khác nhau; không được áp dụng nguyên dạng công thức để gộp chúng.

## 4. Vì sao hệ số có dạng giai thừa?

Viết:

\[
(x_1+\cdots+x_m)^n
=\underbrace{(x_1+\cdots+x_m)\cdots(x_1+\cdots+x_m)}_{n\text{ thừa số}}.
\]

Theo tính phân phối, mỗi tích ban đầu được tạo bằng cách chọn đúng một hạng tử từ mỗi thừa số. Muốn tạo ra

\[
x_1^{n_1}\cdots x_m^{n_m},
\]

ta phải:

- Chọn \(n_1\) vị trí thừa số cung cấp \(x_1\).
- Chọn \(n_2\) vị trí còn lại cung cấp \(x_2\).
- Tiếp tục cho đến loại cuối.

Số cách là:

\[
\binom{n}{n_1}
\binom{n-n_1}{n_2}
\cdots
\binom{n-n_1-\cdots-n_{m-1}}{n_m}.
\]

Rút gọn các giai thừa cho kết quả:

\[
\frac{n!}{n_1!n_2!\cdots n_m!}.
\]

Mỗi cách chọn vị trí tạo ra cùng một đơn thức sau khi đổi thứ tự các biến, nên số cách chọn vị trí chính là hệ số của đơn thức đó. Lập luận này đồng thời chứng minh định lý và giải thích vì sao hệ số đa thức luôn là số nguyên không âm.

## 5. Ví dụ khai triển với ba biến

Xét \((x+y+z)^3\). Các bộ số mũ có tổng 3 thuộc ba dạng:

1. Dạng \((3,0,0)\): hệ số \(3!/(3!0!0!)=1\).
2. Dạng \((2,1,0)\): hệ số \(3!/(2!1!0!)=3\).
3. Dạng \((1,1,1)\): hệ số \(3!/(1!1!1!)=6\).

Gắn các số mũ vào từng biến, ta được:

\[
\begin{aligned}
(x+y+z)^3={}&x^3+y^3+z^3\\
&+3x^2y+3x^2z+3xy^2\\
&+3y^2z+3xz^2+3yz^2\\
&+6xyz.
\end{aligned}
\]

Có 10 đơn thức khác nhau sau khi gom hạng tử. Tổng các hệ số là

\[
3\cdot1+6\cdot3+6=27=3^3.
\]

Số đơn thức khác nhau và tổng các hệ số là hai đại lượng khác nhau: một bộ số mũ có thể được tạo từ nhiều lựa chọn vị trí trong tích ban đầu.

## 6. Lấy hệ số mà không cần khai triển toàn bộ

Ký hiệu

\[
[x_1^{a_1}\cdots x_m^{a_m}]P
\]

là hệ số của đơn thức \(x_1^{a_1}\cdots x_m^{a_m}\) trong đa thức \(P\).

Với \((x_1+\cdots+x_m)^n\), trước hết kiểm tra tổng số mũ:

\[
[x_1^{a_1}\cdots x_m^{a_m}](x_1+\cdots+x_m)^n
=
\begin{cases}
\dfrac{n!}{a_1!\cdots a_m!},&a_i\ge0,\ \sum_i a_i=n,\\
0,&\text{nếu tổng số mũ không bằng }n.
\end{cases}
\]

Trong dòng thứ hai, các số mũ đang xét vẫn là số nguyên không âm của một đơn thức thông thường.

### Ví dụ 1: tổng số mũ khớp

Hệ số của \(x^2y^3z\) trong \((x+y+z)^6\) là:

\[
[x^2y^3z](x+y+z)^6
=\binom{6}{2,3,1}=60.
\]

### Ví dụ 2: tổng số mũ không khớp

Đơn thức \(x^2y^2z\) có tổng số mũ bằng 5, trong khi mọi đơn thức của \((x+y+z)^6\) có tổng số mũ bằng 6. Vì vậy hệ số cần tìm bằng 0.

### Ví dụ 3: có hệ số và dấu âm

Nếu các hạng tử là \(a_1x_1,\ldots,a_mx_m\), ta có:

\[
\boxed{
[x_1^{n_1}\cdots x_m^{n_m}]
(a_1x_1+\cdots+a_mx_m)^n
=
\binom{n}{n_1,\ldots,n_m}
\prod_{i=1}^{m}a_i^{n_i}.
}
\]

Với \((2x-y+3z)^4\), hệ số của \(x^2yz\) là:

\[
\frac{4!}{2!1!1!}\cdot2^2\cdot(-1)^1\cdot3^1
=12\cdot4\cdot(-1)\cdot3=-144.
\]

Hệ số đa thức vẫn là 12; hệ số sau khai triển là \(-144\) vì còn có trọng số và dấu từ các hạng tử.

## 7. Diễn giải 1: sắp xếp các ký hiệu lặp lại

Giả sử một dãy dài \(n\) gồm \(m\) loại ký hiệu, trong đó loại thứ \(i\) xuất hiện đúng \(n_i\) lần. Số dãy khác nhau là:

\[
\boxed{\frac{n!}{n_1!\cdots n_m!}.}
\]

Có thể tạm đánh nhãn riêng mọi bản sao rồi hoán vị \(n\) đối tượng, được \(n!\) dãy. Khi bỏ các nhãn tạm, việc đổi chỗ các bản sao cùng loại không làm thay đổi dãy quan sát được. Mỗi dãy bị tính đúng \(n_1!\cdots n_m!\) lần, nên phải chia cho tích đó.

**Ví dụ.** Số chuỗi từ các ký hiệu `A`, `A`, `A`, `B`, `B`, `C` là:

\[
\frac{6!}{3!2!1!}=60.
\]

Không phải \(6!=720\), vì các bản sao của `A` không phân biệt với nhau, tương tự đối với `B`.

Nếu chuỗi còn phải thỏa điều kiện như “không có hai ký hiệu `A` kề nhau”, hệ số đa thức tự nó chưa xử lý điều kiện đó. Cần thêm phương pháp đặt khoảng trống, truy hồi hoặc công cụ đếm thích hợp.

## 8. Diễn giải 2: chia đồ vật phân biệt vào các nhóm có nhãn

Cho \(n\) đồ vật phân biệt và \(m\) nhóm có tên. Nhóm thứ \(i\) phải nhận đúng \(n_i\) đồ vật. Không xét thứ tự bên trong nhóm. Số cách chia là:

\[
\boxed{\binom{n}{n_1,\ldots,n_m}.}
\]

Đây là cùng một phép đếm với việc chọn các vị trí cho từng loại ký hiệu: vị trí của chuỗi được thay bằng nhãn của đồ vật.

**Ví dụ.** Chia tám tác vụ có mã khác nhau cho ba máy chủ \(A,B,C\), với tải lần lượt 3, 3 và 2:

\[
\frac{8!}{3!3!2!}=560.
\]

Hai máy \(A\) và \(B\) vẫn khác nhau dù cùng nhận ba tác vụ. Không chia thêm cho \(2!\): chuyển toàn bộ nhóm tác vụ của \(A\) sang \(B\) và ngược lại thường tạo ra phương án gán khác.

Cũng không nhân thêm với \(3!\), vì tải đã gắn với tên từng máy. Nếu đề chưa chỉ định máy nào nhận tải 2, cần chọn máy đó bằng ba cách rồi mới dùng hệ số 560 cho mỗi lựa chọn.

## 9. Có bao nhiêu đơn thức sau khi gom?

Trong khai triển hình thức theo các biến độc lập \(x_1,\ldots,x_m\), mỗi đơn thức tương ứng với một nghiệm nguyên không âm của:

\[
n_1+\cdots+n_m=n.
\]

Theo phương pháp chia sao và vạch, số nghiệm là:

\[
\boxed{\binom{n+m-1}{m-1}.}
\]

Mỗi nghiệm có một hệ số đa thức dương nên thực sự tạo ra một đơn thức của \((x_1+\cdots+x_m)^n\).

Ví dụ, \((x+y+z)^3\) có

\[
\binom{3+3-1}{3-1}=\binom52=10
\]

đơn thức khác nhau, phù hợp với khai triển trước đó.

Cần phân biệt ba số đếm:

| Đại lượng | Công thức |
|---|---|
| Số lựa chọn một hạng tử từ mỗi thừa số trước khi gom | \(m^n\) |
| Số bộ số mũ, tức số đơn thức khác nhau sau khi gom | \(\binom{n+m-1}{m-1}\) |
| Số lựa chọn tạo ra một bộ số mũ cụ thể | \(n!/(n_1!\cdots n_m!)\) |

Nếu thay các biến độc lập bằng những biểu thức có liên hệ với nhau, một số đơn thức có thể nhập lại. Khi ấy số hạng khác nhau sau khi thay thế có thể ít hơn công thức đếm bộ số mũ.

## 10. Các đẳng thức quan trọng

### 10.1. Tổng các hệ số

Thay \(x_1=\cdots=x_m=1\) vào định lý:

\[
\boxed{
\sum_{\substack{n_1+\cdots+n_m=n\\n_i\ge0}}
\binom{n}{n_1,\ldots,n_m}=m^n.
}
\]

Diễn giải tổ hợp: mỗi vị trí của dãy dài \(n\) có \(m\) lựa chọn, tạo \(m^n\) dãy. Nếu phân loại các dãy theo số lần xuất hiện của từng ký hiệu, mỗi bộ số lượng đóng góp một hệ số đa thức.

### 10.2. Tổng có trọng số

Với các số \(a_1,\ldots,a_m\):

\[
\boxed{
\sum_{\substack{n_1+\cdots+n_m=n\\n_i\ge0}}
\binom{n}{n_1,\ldots,n_m}
\prod_{i=1}^{m}a_i^{n_i}
=(a_1+\cdots+a_m)^n.
}
\]

Đây chính là định lý đa thức sau khi thay giá trị các biến. Các trọng số có thể âm; khi đó tổng có thể xảy ra triệt tiêu nên không còn là tổng số lượng phương án không âm theo nghĩa thông thường.

### 10.3. Đối xứng theo các nhóm

Hoán vị các chỉ số dưới không đổi giá trị hệ số:

\[
\binom{n}{n_1,n_2,\ldots,n_m}
=
\binom{n}{n_{\sigma(1)},n_{\sigma(2)},\ldots,n_{\sigma(m)}}.
\]

Đây là đối xứng của giá trị số học. Trong một bài toán có nhóm mang tên, hai bộ tải hoán vị vẫn có thể mô tả hai tập phương án khác nhau, dù hai tập có cùng kích thước.

### 10.4. Truy hồi kiểu Pascal

Với \(n\ge1\) và \(\sum_i n_i=n\):

\[
\boxed{
\binom{n}{n_1,\ldots,n_m}
=
\sum_{i=1}^{m}
\binom{n-1}{n_1,\ldots,n_i-1,\ldots,n_m}.
}
\]

Quy ước số hạng có chỉ số âm bằng 0. Để chứng minh, phân các chuỗi theo ký hiệu ở vị trí cuối. Nếu ký hiệu cuối thuộc loại \(i\), phần đầu còn lại có \(n_i-1\) ký hiệu loại đó. Các trường hợp theo ký hiệu cuối loại trừ nhau và bao phủ mọi chuỗi.

## 11. Khi các hạng tử chứa cùng một biến

Với biểu thức như \((1+x+x^2)^3\), không thể chọn ngay một bộ số mũ đa thức rồi coi đó là hệ số cuối cùng của \(x^r\), vì nhiều bộ lựa chọn có thể tạo cùng tổng số mũ của \(x\).

Gọi:

- \(a\): số lần chọn hạng tử 1.
- \(b\): số lần chọn hạng tử \(x\).
- \(c\): số lần chọn hạng tử \(x^2\).

Ta có \(a+b+c=3\), và tích tạo ra là \(x^{b+2c}\). Vì vậy:

\[
[x^r](1+x+x^2)^3
=
\sum_{\substack{a+b+c=3\\b+2c=r\\a,b,c\ge0}}
\frac{3!}{a!b!c!}.
\]

Để tìm hệ số của \(x^3\), có hai bộ hợp lệ:

| \((a,b,c)\) | Cách tạo tổng số mũ 3 | Đóng góp |
|---|---|---:|
| \((0,3,0)\) | Chọn \(x\) trong cả ba thừa số | \(1\) |
| \((1,1,1)\) | Chọn một lần mỗi loại \(1,x,x^2\) | \(6\) |

Suy ra:

\[
\boxed{[x^3](1+x+x^2)^3=7.}
\]

Nguyên tắc chung là thiết lập cả điều kiện về số lần chọn hạng tử lẫn điều kiện về số mũ cuối cùng, rồi cộng tất cả hệ số đa thức đáp ứng đồng thời các điều kiện đó.

## 12. Liên hệ với phân phối đa thức trong xác suất

Giả sử thực hiện \(n\) phép thử độc lập. Mỗi phép thử cho đúng một trong \(m\) loại kết quả, với xác suất cố định:

\[
p_1,p_2,\ldots,p_m,\qquad p_i\ge0,\quad\sum_i p_i=1.
\]

Gọi \(N_i\) là số lần xuất hiện kết quả loại \(i\). Với \(\sum_i n_i=n\):

\[
\boxed{
\Pr(N_1=n_1,\ldots,N_m=n_m)
=
\binom{n}{n_1,\ldots,n_m}
\prod_{i=1}^{m}p_i^{n_i}.
}
\]

Lý do:

1. Mỗi dãy kết quả có số lượng loại đã cho đều có xác suất \(\prod_i p_i^{n_i}\), do tính độc lập.
2. Có \(\binom{n}{n_1,\ldots,n_m}\) dãy như vậy.
3. Các dãy là những kết quả loại trừ nhau, nên cộng xác suất của chúng.

**Ví dụ.** Trong năm phép thử độc lập, xác suất ba loại kết quả lần lượt là \(1/2,1/3,1/6\). Xác suất số lần xuất hiện lần lượt bằng \(2,2,1\) là:

\[
\frac{5!}{2!2!1!}
\left(\frac12\right)^2
\left(\frac13\right)^2
\left(\frac16\right)
=\frac{5}{36}.
\]

Tổng xác suất của mọi bộ số lượng bằng 1 vì định lý đa thức cho:

\[
\sum_{\sum_i n_i=n}
\binom{n}{n_1,\ldots,n_m}\prod_i p_i^{n_i}
=(p_1+\cdots+p_m)^n=1.
\]

Nếu lấy mẫu không hoàn lại từ một tập hữu hạn, các phép thử thường không độc lập và xác suất từng loại thay đổi theo lịch sử. Không được áp dụng ngay công thức trên cho mô hình đó.

## 13. Tính hệ số bằng số nguyên lớn

Giá trị giai thừa tăng nhanh. Tính \(n!\) bằng số nguyên có kích thước cố định có thể tràn trước khi thực hiện phép chia, kể cả khi kết quả cuối cùng nhỏ hơn đáng kể.

Một cách tính chính xác là dùng tích các hệ số nhị thức:

\[
\binom{n}{n_1,\ldots,n_m}
=\prod_{i=1}^{m}
\binom{n-\sum_{j<i}n_j}{n_i}.
\]

Đoạn mã Java sau dùng `BigInteger`. Tham số `counts` chứa số lượng của từng loại; tổng của chúng xác định \(n\).

```java
import java.math.BigInteger;

public final class Multinomial {
    private static BigInteger choose(int n, int k) {
        k = Math.min(k, n - k);
        BigInteger value = BigInteger.ONE;
        for (int i = 1; i <= k; i++) {
            value = value.multiply(BigInteger.valueOf(n - k + i))
                         .divide(BigInteger.valueOf(i));
        }
        return value;
    }

    public static BigInteger coefficient(int... counts) {
        if (counts.length == 0) {
            throw new IllegalArgumentException("Need at least one category");
        }
        int total = 0;
        for (int count : counts) {
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
            total = Math.addExact(total, count);
        }
        BigInteger result = BigInteger.ONE;
        int remaining = total;
        for (int count : counts) {
            result = result.multiply(choose(remaining, count));
            remaining -= count;
        }
        return result;
    }
}
```

Ví dụ sử dụng:

```java
System.out.println(Multinomial.coefficient(2, 3, 1)); // 60
System.out.println(Multinomial.coefficient(3, 3, 2)); // 560
System.out.println(Multinomial.coefficient(0, 0, 0)); // 1
```

Ở mỗi bước của `choose`, giá trị đang tính là một hệ số nhị thức nguyên nên phép chia cho `i` là chia hết. `Math.addExact` phát hiện trường hợp tổng số lượng vượt phạm vi `int`; nó không cho phép tổng âm do tràn số âm thầm.

Phần lặp trong cách tính trên thực hiện không quá \(n\) bước nhân–chia số nguyên lớn. Đây là số phép toán số học, chưa phải chi phí theo bit: các phép nhân và chia tốn thêm thời gian khi kết quả có nhiều chữ số.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Quên điều kiện tổng các số mũ bằng \(n\) | Mọi đơn thức của \((x_1+\cdots+x_m)^n\) có tổng số mũ bằng \(n\) |
| Dùng \(n!\) cho chuỗi có ký hiệu lặp | Phải chia cho giai thừa số lần lặp của từng loại |
| Chia thêm do hai nhóm có cùng kích thước | Nếu nhóm có nhãn thì đổi nhóm thường tạo phương án khác |
| Đồng nhất số đơn thức với tổng các hệ số | Một đơn thức có thể xuất hiện nhiều lần trước khi gom |
| Bỏ trọng số của các hạng tử | Với \(a_ix_i\), phải nhân thêm \(\prod_i a_i^{n_i}\) |
| Lấy một bộ chỉ số khi nhiều hạng tử chứa cùng biến | Cần cộng mọi bộ cho cùng đơn thức cuối cùng |
| Dùng xác suất đa thức cho các phép thử phụ thuộc | Cần kiểm tra tính độc lập và xác suất loại cố định |
| Dùng kiểu số nguyên nhỏ để tính giai thừa | Có thể tràn; dùng số nguyên lớn hoặc phương pháp tính phù hợp |

## 15. Bài tập tự kiểm tra

### Bài 1 — Hệ số của một đơn thức

Tìm hệ số của \(x^2y^2z^2\) trong \((x+y+z)^6\).

**Lời giải.** Tổng số mũ là 6, nên:

\[
\frac{6!}{2!2!2!}=90.
\]

### Bài 2 — Trọng số và dấu

Tìm hệ số của \(xy^2z^2\) trong \((x+2y-z)^5\).

**Lời giải.** Cần chọn hạng tử thứ nhất một lần, thứ hai hai lần và thứ ba hai lần:

\[
\frac{5!}{1!2!2!}\cdot1\cdot2^2\cdot(-1)^2
=30\cdot4=120.
\]

### Bài 3 — Tạo chuỗi có số lượng định trước

Có bao nhiêu chuỗi dài bảy trên bảng ký hiệu \(\{A,B,C\}\), trong đó `A` xuất hiện ba lần, `B` hai lần và `C` hai lần?

**Lời giải.**

\[
\binom{7}{3,2,2}=\frac{7!}{3!2!2!}=210.
\]

### Bài 4 — Số đơn thức và tổng hệ số

Trong \((w+x+y+z)^5\), có bao nhiêu đơn thức khác nhau? Tổng các hệ số bằng bao nhiêu?

**Lời giải.** Có:

\[
\binom{5+4-1}{4-1}=\binom83=56
\]

đơn thức khác nhau. Tổng các hệ số là \(4^5=1024\).

### Bài 5 — Nhiều cách tạo cùng số mũ

Tìm hệ số của \(x^2\) trong \((1+x+x^2)^3\).

**Lời giải.** Gọi \(a,b,c\) là số lần chọn \(1,x,x^2\). Cần \(a+b+c=3\) và \(b+2c=2\). Hai bộ hợp lệ là \((1,2,0)\) và \((2,0,1)\), mỗi bộ đóng góp 3. Hệ số cần tìm là \(3+3=6\).

Định lý đa thức xuất phát từ một quyết định đơn giản lặp lại \(n\) lần: chọn loại nào ở từng vị trí. Khi chỉ quan tâm số lần xuất hiện của mỗi loại, nhiều dãy lựa chọn được gom lại và hệ số đa thức đo chính xác số dãy trong mỗi nhóm đó.