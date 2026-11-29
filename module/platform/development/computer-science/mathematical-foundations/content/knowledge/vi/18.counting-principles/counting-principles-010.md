# Phương pháp sao và vạch cho các nghiệm nguyên không âm

Phương pháp **sao và vạch** (*stars and bars*) biến bài toán tìm số nghiệm nguyên của một phương trình tổng thành bài toán chọn vị trí. Đây là một công cụ cơ bản của toán rời rạc, hữu ích khi đếm cách phân bổ tài nguyên, số cấu hình hoặc số lần xuất hiện của các loại dữ liệu.

Điểm quan trọng nhất không phải là nhớ một công thức tổ hợp, mà là thiết lập đúng sự tương ứng giữa **một nghiệm** và **một cách đặt vạch**. Khi sự tương ứng đó là song ánh, ta có thể tin rằng phép đếm không bỏ sót và không đếm lặp.

## 1. Bài toán chuẩn và điều kiện áp dụng

Cho hai số nguyên \(n\ge 0\) và \(k\ge 1\). Cần đếm các bộ có thứ tự

\[
(x_1,x_2,\ldots,x_k)\in\mathbb{Z}_{\ge0}^{k}
\]

thỏa mãn

\[
x_1+x_2+\cdots+x_k=n.
\]

Mỗi biến đại diện cho một nhóm đã được xác định. Chẳng hạn, \(x_1\), \(x_2\), \(x_3\) lần lượt là số đơn vị tài nguyên cấp cho dịch vụ A, B, C. Khi đó \((2,0,3)\) và \((3,0,2)\) là hai nghiệm khác nhau vì dịch vụ nhận tài nguyên đã thay đổi.

Mô hình phân phối tương đương là:

- Có \(n\) vật giống nhau, hoặc \(n\) đơn vị không phân biệt.
- Có \(k\) hộp phân biệt, được đánh số từ 1 đến \(k\).
- Mỗi vật thuộc đúng một hộp.
- Hộp được phép rỗng.
- Chưa có ràng buộc riêng về sức chứa hay quan hệ giữa các hộp.

“Các vật giống nhau” có nghĩa là trạng thái chỉ được xác định bởi **số lượng** trong từng hộp. Đổi chỗ hai vật cùng loại không tạo ra trạng thái mới.

Ví dụ, nếu cấp 7 đơn vị dung lượng cho 4 tiến trình đã đặt tên, và chỉ quan tâm mỗi tiến trình nhận bao nhiêu đơn vị, ta đang đếm nghiệm của

\[
x_1+x_2+x_3+x_4=7,\qquad x_i\ge0.
\]

Nếu cần biết chính xác địa chỉ của từng khối bộ nhớ được cấp, thông tin đó vượt ra ngoài mô hình này.

## 2. Mã hóa một nghiệm bằng sao và vạch

Mỗi dấu sao `*` biểu diễn một đơn vị. Dùng \(k-1\) dấu vạch `|` để chia dãy sao thành \(k\) vùng theo thứ tự. Số sao trong vùng thứ \(i\) chính là \(x_i\).

Với nghiệm

\[
(x_1,x_2,x_3,x_4)=(2,0,3,2),
\]

ta viết:

```text
**||***|**
```

Hai vạch đầu đứng cạnh nhau tạo ra vùng thứ hai không có sao, tương ứng với \(x_2=0\).

| Dãy sao và vạch | Nghiệm tương ứng |
|---|---|
| `**\|\|***\|**` | \((2,0,3,2)\) |
| `\|****\|*\|**` | \((0,4,1,2)\) |
| `*******\|\|\|` | \((7,0,0,0)\) |
| `\|\|\|*******` | \((0,0,0,7)\) |

Các vạch có thể đứng ở đầu, ở cuối hoặc sát nhau. Những vị trí này cần được cho phép vì đề bài chấp nhận nghiệm bằng 0.

Không cần thêm vạch ở hai đầu. Hai biên của dãy đã xác định điểm bắt đầu và kết thúc; chỉ cần \(k-1\) vạch bên trong để phân chia thành \(k\) vùng.

### Vì sao cách mã hóa không làm mất thông tin?

Từ một nghiệm, ta dựng dãy theo quy tắc duy nhất:

1. Viết \(x_1\) sao.
2. Viết một vạch, rồi \(x_2\) sao.
3. Tiếp tục cho đến vùng thứ \(k\).

Ngược lại, từ một dãy có \(n\) sao và \(k-1\) vạch, đọc số sao trong từng vùng sẽ thu được duy nhất một bộ \((x_1,\ldots,x_k)\). Các giá trị đều không âm, và tổng bằng \(n\).

Hai thao tác đảo ngược nhau. Vì vậy, tập nghiệm và tập các dãy sao–vạch có một **song ánh**. Đếm một tập cũng chính là đếm tập kia.

## 3. Suy ra công thức

Một dãy có tổng cộng

\[
n+(k-1)=n+k-1
\]

vị trí. Chỉ cần chọn \(k-1\) vị trí đặt vạch; những vị trí còn lại đều là sao.

Do đó, số nghiệm nguyên không âm của phương trình tổng là

\[
\boxed{
\#\{(x_1,\ldots,x_k)\in\mathbb{Z}_{\ge0}^{k}:x_1+\cdots+x_k=n\}
=\binom{n+k-1}{k-1}
=\binom{n+k-1}{n}
}
\]

với \(n\ge0\), \(k\ge1\).

Hai biểu thức tổ hợp bằng nhau vì chọn vị trí của vạch cũng tương đương với chọn vị trí của sao.

Ở đây \(\binom{N}{r}\) là số tập con gồm \(r\) vị trí trong \(N\) vị trí. Không nhân thêm với \(n!\) hoặc \((k-1)!\), vì các sao giống nhau và các vạch giống nhau. Danh tính của nhóm được xác định bằng thứ tự từ trái sang phải.

Một cách nhìn tương đương là sắp xếp một đa tập gồm \(n\) sao và \(k-1\) vạch:

\[
\frac{(n+k-1)!}{n!(k-1)!}
=\binom{n+k-1}{k-1}.
\]

### Các trường hợp biên

| Trường hợp | Diễn giải | Kết quả |
|---|---|---|
| \(n=0\), \(k\ge1\) | Mọi biến đều bằng 0; dãy chỉ có vạch | \(\binom{k-1}{k-1}=1\) |
| \(k=1\), \(n\ge0\) | Chỉ có nghiệm \(x_1=n\); không cần vạch | \(\binom{n}{0}=1\) |
| \(n<0\) | Tổng của các số không âm không thể âm | 0 nghiệm |

Công thức chuẩn giả định \(k\ge1\). Nếu một bài toán cho phép không có biến, tức \(k=0\), phải xử lý riêng: tổng rỗng bằng 0, nên có một bộ rỗng khi \(n=0\) và không có nghiệm khi \(n\ne0\).

## 4. Ví dụ cơ bản và kiểm tra bằng một cách đếm khác

### 4.1. Chia 7 đơn vị cho 4 dịch vụ

Giả sử có 7 đơn vị tài nguyên giống nhau, 4 dịch vụ phân biệt và dịch vụ được phép không nhận đơn vị nào.

Ta cần đếm nghiệm của

\[
x_1+x_2+x_3+x_4=7,\qquad x_i\in\mathbb{Z}_{\ge0}.
\]

Dùng 7 sao và 3 vạch, tổng cộng 10 vị trí:

\[
\binom{10}{3}=120.
\]

Đây là số **phương án số lượng**. Ví dụ \((7,0,0,0)\) được tính là một phương án, và \((0,7,0,0)\) là phương án khác.

### 4.2. Đếm nghiệm của \(x+y+z=5\)

Theo sao và vạch:

\[
\binom{5+3-1}{3-1}=\binom{7}{2}=21.
\]

Có thể kiểm tra bằng cách cố định \(x\). Khi \(x=t\), ta cần \(y+z=5-t\). Chọn \(y\) từ 0 đến \(5-t\) sẽ xác định duy nhất \(z\), nên có \(6-t\) nghiệm.

| \(x\) | Tổng còn lại cho \(y,z\) | Số nghiệm |
|---:|---:|---:|
| 0 | 5 | 6 |
| 1 | 4 | 5 |
| 2 | 3 | 4 |
| 3 | 2 | 3 |
| 4 | 1 | 2 |
| 5 | 0 | 1 |

Tổng là \(6+5+4+3+2+1=21\), khớp với công thức.

Việc đối chiếu bằng một cách đếm độc lập giúp phát hiện nhầm lẫn về điều kiện bằng 0, số biến hoặc vai trò của thứ tự.

## 5. Đưa ràng buộc cận dưới về dạng chuẩn

### 5.1. Mỗi biến phải dương

Nếu đề bài yêu cầu

\[
x_1+\cdots+x_k=n,\qquad x_i\ge1,
\]

hãy cấp trước một đơn vị cho mỗi nhóm. Đặt

\[
y_i=x_i-1\ge0.
\]

Khi đó

\[
y_1+\cdots+y_k=n-k.
\]

Nếu \(n<k\), không đủ đơn vị để mỗi nhóm nhận ít nhất một, nên có 0 nghiệm. Nếu \(n\ge k\), số nghiệm là

\[
\binom{(n-k)+k-1}{k-1}
=\boxed{\binom{n-1}{k-1}}.
\]

Ví dụ, chia 7 đơn vị cho 4 dịch vụ và mỗi dịch vụ nhận ít nhất 1:

\[
\binom{6}{3}=20.
\]

Điều kiện “không âm” và “dương” dẫn tới hai đáp án khác nhau: 120 và 20. Cần xác định điều kiện trước khi thay số.

### 5.2. Cận dưới khác nhau

Xét

\[
x_1+\cdots+x_k=n,\qquad x_i\ge a_i,
\]

trong đó các \(a_i\) là số nguyên không âm đã cho. Đặt

\[
y_i=x_i-a_i\ge0,
\qquad
R=n-\sum_{i=1}^{k}a_i.
\]

Khi \(R<0\), bài toán vô nghiệm. Khi \(R\ge0\), ta được

\[
\boxed{\binom{R+k-1}{k-1}}.
\]

Phép dịch biến là song ánh vì từ nghiệm \(y\) ta khôi phục được duy nhất \(x_i=y_i+a_i\).

**Ví dụ:** đếm nghiệm của

\[
x_1+x_2+x_3=12,
\qquad x_1\ge2,\quad x_2\ge1,\quad x_3\ge4.
\]

Các mức tối thiểu tiêu thụ \(2+1+4=7\) đơn vị. Phần còn lại là \(R=5\), chia tự do cho 3 biến mới, nên số nghiệm bằng

\[
\binom{5+3-1}{2}=\binom{7}{2}=21.
\]

## 6. Tổng không vượt quá một giới hạn

Sao và vạch cũng xử lý được bất phương trình

\[
x_1+\cdots+x_k\le n,\qquad x_i\ge0.
\]

Thêm một **biến dư**

\[
s=n-(x_1+\cdots+x_k)\ge0.
\]

Ta có phương trình với \(k+1\) biến:

\[
x_1+\cdots+x_k+s=n.
\]

Mỗi nghiệm ban đầu xác định duy nhất \(s\), nên việc thêm biến không làm tăng số phương án tùy ý. Số nghiệm là

\[
\boxed{\binom{n+k}{k}}.
\]

Ví dụ, một cấu hình có ba loại tài nguyên A, B, C, tổng số đơn vị được dùng không quá 8. Số bộ số lượng \((x_A,x_B,x_C)\) là

\[
\binom{8+3}{3}=\binom{11}{3}=165.
\]

Biến dư ghi nhận số đơn vị chưa dùng. Trong bài toán này, cấu hình \((0,0,0)\) hợp lệ và tương ứng với \(s=8\).

Một cách đếm khác là cộng theo tổng thực sự đã dùng:

\[
\sum_{t=0}^{n}\binom{t+k-1}{k-1}
=\binom{n+k}{k}.
\]

Đẳng thức này được giải thích trực tiếp bằng cùng một tập cấu hình: vế trái chia theo tổng \(t\), vế phải dùng biến dư.

## 7. Có cận trên: phải loại các nghiệm vi phạm

Công thức chuẩn cho phép một biến nhận toàn bộ \(n\) đơn vị. Vì thế, nếu có điều kiện \(x_i\le b_i\), không được áp dụng công thức rồi dừng lại.

Ví dụ:

\[
x_1+x_2+x_3=7,\qquad 0\le x_i\le3.
\]

Nếu bỏ cận trên, có

\[
\binom{9}{2}=36
\]

nghiệm. Gọi \(A_i\) là tập nghiệm có \(x_i\ge4\). Để đếm \(A_1\), đặt \(y_1=x_1-4\ge0\). Khi đó

\[
y_1+x_2+x_3=3,
\]

nên \(|A_1|=\binom{5}{2}=10\). Tương tự, mỗi \(A_i\) có 10 nghiệm.

Không thể có hai biến đồng thời ít nhất 4 vì tổng sẽ ít nhất 8, vượt quá 7. Do đó các tập vi phạm không giao nhau trong ví dụ này, và số nghiệm hợp lệ là

\[
36-3\cdot10=6.
\]

Có thể kiểm tra: các nghiệm là những hoán vị khác nhau của \((3,3,1)\) và \((3,2,2)\), mỗi dạng có 3 hoán vị.

Trong bài toán khác, các tập vi phạm có thể giao nhau. Khi đó cần nguyên lý bù trừ; chỉ trừ từng tập vi phạm sẽ có nguy cơ trừ lặp.

Với cận trên chung \(0\le x_i\le b\), ta có thể viết:

\[
\sum_{j=0}^{k}
(-1)^j\binom{k}{j}
F\bigl(n-j(b+1),k\bigr),
\]

trong đó

\[
F(r,k)=
\begin{cases}
\binom{r+k-1}{k-1},&r\ge0,\\
0,&r<0.
\end{cases}
\]

Ý nghĩa của \(b+1\) là ngưỡng bắt đầu vi phạm. Chọn \(j\) biến vi phạm, trừ \(b+1\) khỏi từng biến, rồi dùng sao và vạch cho tổng còn lại. Công thức này là phần mở rộng bằng bù trừ; công thức cơ bản vẫn là công cụ đếm từng phần.

## 8. Liên hệ với cấu hình và dữ liệu trong khoa học máy tính

### 8.1. Vector tần suất

Cho bảng chữ cái gồm \(k\) ký hiệu. Một chuỗi độ dài \(n\) tạo ra vector tần suất \((x_1,\ldots,x_k)\), trong đó \(x_i\) là số lần xuất hiện của ký hiệu thứ \(i\).

Các vector tần suất khả dĩ thỏa mãn \(x_1+\cdots+x_k=n\), nên có

\[
\binom{n+k-1}{k-1}
\]

vector. Đây cũng là số đa tập kích thước \(n\) chọn từ \(k\) loại, khi mỗi loại được chọn lặp tùy ý.

Chẳng hạn, với ký hiệu A, B, C và độ dài 4, có

\[
\binom{6}{2}=15
\]

vector tần suất. Tuy nhiên, có \(3^4=81\) chuỗi vì vị trí các ký hiệu trong chuỗi cũng mang thông tin.

Một vector như \((2,1,1)\) đại diện cho

\[
\frac{4!}{2!1!1!}=12
\]

chuỗi khác nhau. Số chuỗi ứng với từng vector không nhất thiết bằng nhau, nên không thể nhân số vector với một hệ số chung tùy ý.

### 8.2. Đơn thức có tổng bậc cố định

Một đơn thức theo \(k\) biến có dạng

\[
z_1^{x_1}z_2^{x_2}\cdots z_k^{x_k}.
\]

Tổng bậc bằng \(n\) khi \(x_1+\cdots+x_k=n\). Vì các số mũ là nguyên không âm, số đơn thức khác nhau có tổng bậc \(n\) là

\[
\binom{n+k-1}{k-1}.
\]

Ví dụ, với hai biến và tổng bậc 3, có \(\binom{4}{1}=4\) đơn thức: \(z_1^3\), \(z_1^2z_2\), \(z_1z_2^2\), \(z_2^3\).

### 8.3. Ước lượng không gian tìm kiếm

Nếu một thuật toán duyệt mọi vector tần suất có tổng \(n\) trên \(k\) loại, số trạng thái cần duyệt là \(\binom{n+k-1}{k-1}\).

Khi \(k\) được giữ cố định và \(n\) tăng, biểu thức này có bậc tăng trưởng \(\Theta(n^{k-1})\). Thật vậy, với \(k\ge2\):

\[
\binom{n+k-1}{k-1}
=\frac{(n+1)(n+2)\cdots(n+k-1)}{(k-1)!}.
\]

Với \(k=1\), số trạng thái luôn là 1. Kết luận theo \(n\) với \(k\) cố định không có nghĩa bài toán vẫn dễ khi cả \(n\) và \(k\) đều tăng.

Phép đếm cho biết kích thước tập trạng thái. Thời gian chạy còn phụ thuộc vào công việc thuật toán thực hiện trên mỗi trạng thái và cách biểu diễn kết quả.

## 9. Tính kết quả trong Java bằng BigInteger

Kết quả tổ hợp có thể vượt giới hạn `long`. Tính bằng giai thừa rồi chia cũng có thể làm tràn các giá trị trung gian dù đáp án còn nhỏ. Có thể dùng `BigInteger` và công thức nhân chia tuần tự:

\[
\binom{N}{r}
=\prod_{i=1}^{r}\frac{N-r+i}{i},
\qquad r=\min(n,k-1),\quad N=n+k-1.
\]

Sau vòng thứ \(i\), biến kết quả bằng \(\binom{N-r+i}{i}\), nên mỗi phép chia đều chia hết.

```java
import java.math.BigInteger;

public class StarsAndBars {
    // Đếm nghiệm x1 + ... + xk = n với mọi xi là nguyên không âm.
    public static BigInteger countNonnegative(int n, int k) {
        if (n < 0 || k < 1) {
            throw new IllegalArgumentException("Require n >= 0 and k >= 1");
        }

        // Ép kiểu trước khi cộng để tránh tràn số int.
        long totalPositions = (long) n + k - 1L;
        long r = Math.min((long) n, (long) k - 1L);

        BigInteger result = BigInteger.ONE;
        for (long i = 1; i <= r; i++) {
            long factor = totalPositions - r + i;
            result = result.multiply(BigInteger.valueOf(factor))
                           .divide(BigInteger.valueOf(i));
        }
        return result;
    }

    public static void main(String[] args) {
        System.out.println(countNonnegative(7, 4)); // 120
        System.out.println(countNonnegative(5, 3)); // 21
        System.out.println(countNonnegative(0, 4)); // 1
        System.out.println(countNonnegative(5, 1)); // 1
    }
}
```

Thuật toán thực hiện \(O(\min(n,k-1))\) bước nhân chia số nguyên lớn. Đây là số bước, không phải khẳng định mỗi bước có thời gian hằng số: chi phí tính toán còn phụ thuộc vào số bit của các số tham gia phép toán.

Hàm trả về số lượng nghiệm, không sinh toàn bộ nghiệm. Với tổng âm hoặc số biến nhỏ hơn 1, hàm chủ động từ chối đầu vào vì các giá trị đó nằm ngoài miền của bài toán chuẩn đã chọn.

## 10. Những mô hình dễ bị nhầm

| Bài toán | Công cụ hoặc kết quả phù hợp |
|---|---|
| \(n\) vật giống nhau vào \(k\) hộp phân biệt, cho phép rỗng | \(\binom{n+k-1}{k-1}\) |
| \(n\) vật giống nhau vào \(k\) hộp phân biệt, mỗi hộp có ít nhất một vật | \(\binom{n-1}{k-1}\) nếu \(n\ge k\) |
| \(n\) vật phân biệt vào \(k\) hộp phân biệt, không có giới hạn | \(k^n\), mỗi vật tự chọn một hộp |
| \(n\) vật giống nhau vào các hộp không phân biệt | Bài toán phân hoạch số nguyên, cần xét điều kiện cụ thể |
| Có cận trên cho từng hộp | Kết hợp sao và vạch với bù trừ, quy hoạch động hoặc công cụ khác |
| Tổng có trọng số, như \(2x+3y+z=n\) | Không áp dụng trực tiếp công thức tổng đơn vị |
| Có điều kiện thứ tự như \(x_1\le x_2\le\cdots\le x_k\) | Tập nghiệm là một tập con có cấu trúc bổ sung; phải đếm riêng |

Một số lỗi thường gặp:

- **Dùng \(k\) vạch:** \(k\) nhóm chỉ cần \(k-1\) vạch ngăn.
- **Cấm vạch đứng cạnh nhau:** thao tác này loại các biến bằng 0.
- **Đếm thứ tự của sao:** các sao giống nhau, đổi chỗ sao không tạo nghiệm mới.
- **Quên thứ tự của biến:** các nhóm phân biệt nên đổi giá trị giữa hai biến có thể tạo nghiệm mới.
- **Không kiểm tra tổng sau khi dịch biến:** phải trừ tổng các mức tối thiểu trước khi áp dụng công thức.
- **Dùng công thức cho tổng \(\le n\) như tổng \(=n\):** cần thêm một biến dư hoặc cộng theo từng tổng.
- **Bỏ qua cận trên:** công thức chuẩn đếm cả các nghiệm vượt sức chứa.
- **Tính bằng kiểu số quá nhỏ:** kết quả đếm chính xác có thể cần `BigInteger`.

## 11. Quy trình giải một bài toán bằng sao và vạch

1. **Định nghĩa biến:** mỗi \(x_i\) đếm điều gì, và vì sao các biến là nguyên?
2. **Xác định đối tượng:** các đơn vị có giống nhau không, các nhóm có phân biệt không?
3. **Viết ràng buộc:** tổng chính xác, tổng tối đa, cận dưới, cận trên hay điều kiện khác.
4. **Chuẩn hóa:** dịch biến để loại cận dưới; thêm biến dư nếu tổng có dấu \(\le\).
5. **Kiểm tra tính khả thi:** tổng còn lại có âm không; các điều kiện có thể đồng thời thỏa mãn không?
6. **Thiết lập song ánh:** giải thích vì sao mỗi nghiệm tương ứng đúng một dãy sao–vạch.
7. **Đếm vị trí:** dùng số sao còn lại và số biến sau chuẩn hóa để lập tổ hợp.
8. **Xử lý điều kiện bổ sung:** loại nghiệm vi phạm nếu còn cận trên hoặc các ràng buộc khác.
9. **Đối chiếu một trường hợp nhỏ hoặc trường hợp biên:** kết quả cần phù hợp với ý nghĩa của mô hình.

## 12. Bài tập tự luyện có lời giải

### Bài 1. Tổng nguyên không âm

Đếm nghiệm của \(x_1+x_2+x_3+x_4=6\), với mọi \(x_i\ge0\).

**Lời giải:** dùng 6 sao và 3 vạch:

\[
\binom{9}{3}=84.
\]

### Bài 2. Các cận dưới hỗn hợp

Đếm nghiệm của \(a+b+c=10\), biết \(a\ge2\), \(b\ge0\), \(c\ge3\).

**Lời giải:** đặt \(u=a-2\), \(v=b\), \(w=c-3\). Ta có \(u+v+w=5\), với ba biến không âm. Số nghiệm là

\[
\binom{7}{2}=21.
\]

### Bài 3. Tổng không quá giới hạn

Một cấu hình được xác định bởi ba số nguyên không âm \((a,b,c)\), với \(a+b+c\le5\). Có bao nhiêu cấu hình?

**Lời giải:** thêm \(s=5-a-b-c\ge0\), được phương trình bốn biến có tổng 5. Kết quả:

\[
\binom{8}{3}=56.
\]

### Bài 4. Ít nhất một nhóm rỗng

Đếm các nghiệm không âm của \(x+y+z=6\) có ít nhất một biến bằng 0.

**Lời giải:** toàn bộ tập nghiệm có \(\binom{8}{2}=28\) phần tử. Tập nghiệm không có biến bằng 0 chính là tập nghiệm dương, có \(\binom{5}{2}=10\) phần tử. Lấy phần bù, được

\[
28-10=18.
\]

Cách lấy phần bù tránh việc cộng riêng ba trường hợp rồi đếm lặp những nghiệm có hai biến bằng 0.

### Bài 5. Phát hiện mô hình sai

Có 4 yêu cầu xử lý phân biệt và 3 máy chủ phân biệt. Mỗi yêu cầu phải được gán cho đúng một máy chủ, không giới hạn sức chứa. Có thể dùng \(\binom{6}{2}=15\) để đếm các cách gán không?

**Lời giải:** không. Công thức đó chỉ đếm các vector số lượng yêu cầu trên ba máy. Một cách gán còn phải chỉ ra danh tính của từng yêu cầu. Mỗi yêu cầu có 3 lựa chọn độc lập, nên số cách gán là \(3^4=81\).

Sau bài học, người học cần có thể nhận ra đúng mô hình phân phối, chứng minh công thức bằng song ánh, chuẩn hóa cận dưới và tổng tối đa, đồng thời chỉ rõ khi nào cần thêm một công cụ đếm khác. Đây là cơ sở để lập luận chính xác về số cấu hình và kích thước không gian tìm kiếm trong các bài toán khoa học máy tính.
