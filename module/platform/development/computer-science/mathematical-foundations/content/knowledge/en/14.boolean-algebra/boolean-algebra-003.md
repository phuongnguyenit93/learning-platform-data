# Đẳng thức Boolean và biến đổi biểu thức

Một điều kiện trong chương trình có thể viết bằng nhiều biểu thức khác nhau. Chẳng hạn “có quyền đọc hoặc vừa có quyền đọc vừa có quyền ghi” luôn tương đương với “có quyền đọc”. Phần điều kiện bổ sung không làm thay đổi tập trường hợp được chấp nhận.

Đẳng thức Boolean cho phép chứng minh những sự tương đương như vậy bằng các quy luật đại số. Nhờ đó, ta có thể rút gọn điều kiện, loại phần dư thừa, chuyển biểu thức sang dạng dễ triển khai và kiểm tra rằng một phép sửa vẫn giữ nguyên kết quả cho mọi đầu vào.

Bài học trình bày các đẳng thức quan trọng, cách áp dụng từng bước và cách phân biệt biến đổi logic hợp lệ với việc thay đổi hành vi thực thi của một đoạn mã.

## 1. Ký hiệu và ý nghĩa của một đẳng thức

Trong bài, mỗi biến Boolean nhận một trong hai giá trị:

\[
0=\text{sai},\qquad1=\text{đúng}.
\]

Ta dùng các ký hiệu:

| Phép toán | Ký hiệu đại số | Ký hiệu logic | Java |
|---|---|---|---|
| AND | \(xy\), \(x\cdot y\) | \(x\land y\) | `x && y` |
| OR bao hàm | \(x+y\) | \(x\lor y\) | `x || y` |
| NOT | \(\overline{x}\), \(x'\) | \(\neg x\) | `!x` |

Phép \(+\) trong bài là OR, không phải cộng số nguyên. Vì vậy:

\[
1+1=1,
\]

không phải \(2\).

OR cũng khác XOR. Ta có \(x+x=x\), trong khi \(x\oplus x=0\).

### 1.1. Đẳng thức phải đúng với mọi cách gán

Đẳng thức:

\[
F(x_1,\ldots,x_n)=G(x_1,\ldots,x_n)
\]

có nghĩa hai biểu thức cho cùng kết quả với **mọi** bộ giá trị Boolean của các biến. Đôi khi cũng viết \(F\equiv G\) để nhấn mạnh tương đương logic.

Hai biểu thức cùng đúng trong một trường hợp chưa đủ để kết luận đẳng thức. Ngược lại, chỉ cần tìm một bộ đầu vào cho kết quả khác nhau là bác bỏ được một đẳng thức được đề xuất.

### 1.2. Thứ tự ưu tiên

Theo quy ước thông thường, NOT được thực hiện trước AND, rồi đến OR. Do đó:

\[
x+yz=x+(yz),
\]

còn \((x+y)z\) là một biểu thức khác. Khi biến đổi các biểu thức dài, dùng ngoặc rõ ràng giúp giữ chính xác phạm vi của phép toán.

## 2. Những đẳng thức nền tảng

Các luật dưới đây áp dụng với mọi \(x,y,z\in\{0,1\}\).

| Tên luật | Dạng OR | Dạng AND |
|---|---|---|
| Trung hòa | \(x+0=x\) | \(x\cdot1=x\) |
| Thống trị | \(x+1=1\) | \(x\cdot0=0\) |
| Lũy đẳng | \(x+x=x\) | \(xx=x\) |
| Bù | \(x+x'=1\) | \(xx'=0\) |
| Giao hoán | \(x+y=y+x\) | \(xy=yx\) |
| Kết hợp | \((x+y)+z=x+(y+z)\) | \((xy)z=x(yz)\) |
| Hấp thụ | \(x+xy=x\) | \(x(x+y)=x\) |
| Phân phối | \(x+yz=(x+y)(x+z)\) | \(x(y+z)=xy+xz\) |

Ngoài ra:

\[
(x')'=x,
\qquad0'=1,
\qquad1'=0.
\]

### 2.1. Lũy đẳng là điểm khác với đại số số học

Nếu một điều kiện đã đúng, OR thêm chính điều kiện đó không tạo thêm trường hợp đúng. Nếu một điều kiện sai, AND thêm chính nó cũng vẫn sai. Vì vậy \(x+x=x\) và \(xx=x\).

Không được suy luận theo kiểu \(x+x=2x\) hoặc coi \(x^2\) như một mức độ lớn hơn \(x\). Giá trị Boolean chỉ có hai khả năng.

### 2.2. Hai dạng phân phối đều dùng được

Ta quen với \(x(y+z)=xy+xz\) từ số học. Trong đại số Boolean còn có:

\[
x+yz=(x+y)(x+z).
\]

Chứng minh bằng khai triển:

\[
(x+y)(x+z)=xx+xz+xy+yz
=x+xz+xy+yz.
\]

Dùng hấp thụ \(x+xz=x\), rồi \(x+xy=x\), thu được \(x+yz\).

Ví dụ:

\[
a+bc=(a+b)(a+c).
\]

Không được chỉ thêm một ngoặc rồi bỏ mất thừa số, như viết sai thành \((a+b)c\).

## 3. Luật hấp thụ loại điều kiện dư thừa

Đẳng thức:

\[
x+xy=x
\]

có thể hiểu như sau: mọi trường hợp làm \(xy\) đúng đều đã làm \(x\) đúng. Vì thế OR thêm \(xy\) không mở rộng tập trường hợp được chấp nhận.

Một chứng minh đại số là:

\[
x+xy=x\cdot1+xy=x(1+y)=x\cdot1=x.
\]

Dạng đối ngẫu:

\[
x(x+y)=x
\]

nói rằng khi đã yêu cầu \(x\), việc yêu cầu thêm “\(x\) hoặc \(y\)” không tạo ràng buộc mới.

### 3.1. Ví dụ nhiều thừa số

\[
a+abc=a,
\]

vì có thể xem \(bc\) là một biểu thức Boolean duy nhất đóng vai trò \(y\).

Tương tự:

\[
(a+b)+(a+b)c=a+b.
\]

Một luật không chỉ dùng với biến đơn. Có thể thay \(x,y\) bằng các biểu thức bất kỳ, miễn giữ đúng vị trí và phạm vi ngoặc.

### 3.2. Một biến thể thường dùng

\[
\boxed{x+x'y=x+y.}
\]

Dùng phân phối OR trên AND:

\[
x+x'y=(x+x')(x+y)=1(x+y)=x+y.
\]

Trực giác: nếu \(x\) đúng, toàn biểu thức đúng; nếu \(x\) sai, \(x'\) đúng và kết quả do \(y\) quyết định. Đó cũng là hành vi của \(x+y\).

Dạng đối ngẫu là:

\[
\boxed{x(x'+y)=xy.}
\]

## 4. De Morgan và phạm vi của phép phủ định

Hai luật De Morgan là:

\[
\boxed{(x+y)'=x'y',}
\]

\[
\boxed{(xy)'=x'+y'.}
\]

Khi đưa phủ định qua một phép toán:

- OR đổi thành AND.
- AND đổi thành OR.
- Mỗi toán hạng đều được phủ định.

Ví dụ:

\[
(a+bc)'=a'(bc)'=a'(b'+c').
\]

Nếu cần dạng OR của các tích, phân phối tiếp:

\[
(a+bc)'=a'b'+a'c'.
\]

Phủ định chỉ riêng từng biến mà giữ nguyên phép toán sẽ cho kết quả khác.

### 4.1. Phủ định biểu thức lồng nhau

Rút gọn:

\[
F=((a+b')c)'.
\]

Áp dụng De Morgan cho phép AND ngoài cùng:

\[
F=(a+b')'+c'.
\]

Tiếp tục cho OR bên trong:

\[
F=a'(b')'+c'=a'b+c'.
\]

Làm từ phạm vi ngoài vào trong giúp tránh bỏ sót dấu phủ định kép.

### 4.2. Cách tìm phản ví dụ cho một luật phủ định sai

Giả sử có đề xuất sai:

\[
(xy)'=x'y'.
\]

Chọn \(x=0,y=1\). Vế trái bằng \(1\), còn vế phải bằng \(1\cdot0=0\). Một dòng này đủ bác bỏ đề xuất.

## 5. Nguyên lý đối ngẫu

Các luật Boolean thường xuất hiện theo cặp. Để lấy biểu thức đối ngẫu:

- Đổi OR thành AND và AND thành OR.
- Đổi \(0\) thành \(1\), \(1\) thành \(0\).
- Giữ nguyên biến và dấu phủ định của chúng.

Ví dụ, đối ngẫu của:

\[
x+0=x
\]

là:

\[
x\cdot1=x.
\]

Đối ngẫu của \(x+xy=x\) là \(x(x+y)=x\).

Hệ tiên đề Boolean đối xứng theo phép đổi này, nên một đẳng thức suy ra từ các luật Boolean có đẳng thức đối ngẫu tương ứng. Nguyên lý này giúp nhớ luật và kiểm tra sự cân xứng của phép biến đổi.

Lấy đối ngẫu không phải lấy phủ định toàn biểu thức. Khi lấy phủ định, phải dùng De Morgan và phủ định các toán hạng; khi lấy đối ngẫu, các biến không tự đổi thành phần bù.

## 6. Gom các trường hợp bù nhau

Một mẫu quan trọng là:

\[
xy+xy'=x(y+y')=x.
\]

Hai trường hợp \(y\) đúng và \(y\) sai đã bao phủ mọi khả năng, nên biến \(y\) không còn ảnh hưởng kết quả khi đã có \(x\).

Tương tự:

\[
(x+y)(x+y')=x+yy'=x.
\]

Ví dụ:

\[
ab+a'b=(a+a')b=b.
\]

Đây là cách loại một biến xuất hiện ở cả dạng trực tiếp và dạng phủ định trong những phần giống nhau còn lại.

Cần thật sự khớp phần chung. Từ \(ab+a'c\) không được suy ra \(b+c\): khi \(a=1,b=0,c=1\), biểu thức đầu bằng \(0\), còn \(b+c=1\).

## 7. Luật đồng thuận

Đẳng thức đồng thuận là:

\[
\boxed{xy+x'z+yz=xy+x'z.}
\]

Hạng \(yz\) là phần dư thừa. Khi \(yz=1\), cả \(y,z\) đều bằng \(1\): nếu \(x=1\), hạng \(xy\) đúng; nếu \(x=0\), hạng \(x'z\) đúng. Vì thế \(yz\) không tạo trường hợp đúng mới.

Một chứng minh đại số:

\[
\begin{aligned}
xy+x'z+yz
&=xy+x'z+yz(x+x')\\
&=xy+x'z+xyz+x'yz\\
&=xy(1+z)+x'z(1+y)\\
&=xy+x'z.
\end{aligned}
\]

Dạng đối ngẫu:

\[
(x+y)(x'+z)(y+z)=(x+y)(x'+z).
\]

Ví dụ:

\[
ab+a'c+bc=ab+a'c.
\]

Nhận diện phần đồng thuận giúp rút gọn các biểu thức không có ngay dạng hấp thụ đơn giản \(x+xy\).

## 8. Một ví dụ biến đổi đầy đủ

Rút gọn:

\[
F=(a+b)(a+b')+a'c+ac.
\]

Trước hết, dùng mẫu hai trường hợp bù nhau:

\[
(a+b)(a+b')=a+bb'=a.
\]

Do đó:

\[
F=a+a'c+ac.
\]

Gom hai hạng chứa \(c\):

\[
a'c+ac=(a'+a)c=1c=c.
\]

Vậy:

\[
\boxed{F=a+c.}
\]

Kết quả không còn phụ thuộc vào \(b\). Đây không chỉ là cách viết ngắn hơn: nó cho biết thay đổi \(b\), khi giữ \(a,c\) cố định, không làm đổi đầu ra.

### 8.1. Kiểm tra bằng bảng chân trị

| \(a\) | \(b\) | \(c\) | \((a+b)(a+b')+a'c+ac\) | \(a+c\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 1 |
| 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 1 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 0 | 1 | 1 | 1 |
| 1 | 1 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Hai cột kết quả trùng nhau trên đủ tám cách gán, nên bảng cũng xác minh đẳng thức.

### 8.2. Một ví dụ có phủ định

\[
G=(a'+b')'+ab'.
\]

Dùng De Morgan và phủ định kép:

\[
G=ab+ab'.
\]

Đặt \(a\) làm thừa số chung:

\[
G=a(b+b')=a.
\]

Mỗi bước đều là một đẳng thức, nên có thể nối chúng thành chuỗi chứng minh mà không thay đổi ý nghĩa.

## 9. Rút gọn điều kiện trong chương trình

Giả sử ba giá trị Boolean đã được xác định:

- `isBlocked`: tài khoản đang bị chặn.
- `hasRole`: có vai trò cho phép.
- `hasTicket`: có quyền truy cập thông qua vé hợp lệ.

Một điều kiện có thể được viết:

```java
boolean allowed = (!isBlocked && hasRole)
        || (!isBlocked && hasTicket)
        || (!isBlocked && hasRole && hasTicket);
```

Đặt \(u=\neg\texttt{isBlocked}\), \(r=\texttt{hasRole}\), \(t=\texttt{hasTicket}\). Ta có:

\[
ur+ut+urt.
\]

Hấp thụ \(ur+urt=ur\), rồi đặt \(u\) làm thừa số chung:

\[
ur+ut=u(r+t).
\]

Điều kiện tương đương là:

```java
boolean allowed = !isBlocked && (hasRole || hasTicket);
```

Biểu thức sau thể hiện rõ quy tắc nghiệp vụ: tài khoản phải không bị chặn và phải có ít nhất một trong hai căn cứ cho phép.

### 9.1. Tương đương giá trị và hành vi thực thi

Các đẳng thức trong bài xét các toán hạng như những giá trị Boolean đã xác định. Trong mã thực tế, một toán hạng có thể là lời gọi hàm, truy cập dữ liệu hoặc phép tính có thể ném ngoại lệ.

Java dùng đánh giá ngắn mạch cho `&&` và `||`. Biến đổi:

```java
(p() && q()) || (p() && r())
```

thành:

```java
p() && (q() || r())
```

có thể giảm số lần gọi `p()`. Nếu `p()` làm thay đổi trạng thái hoặc trả kết quả khác nhau giữa các lần gọi, hai đoạn mã không nhất thiết có cùng hành vi.

Tương tự, đổi thứ tự trong:

```java
value != null && value.isReady()
```

có thể làm mất điều kiện bảo vệ truy cập `null`. Luật giao hoán áp dụng cho giá trị logic, còn biểu thức có một phép tính chưa được xác định ở một số trạng thái cần được xét theo ngữ nghĩa thực thi.

Vì vậy, trước khi áp dụng biến đổi đại số vào mã, phải biết các toán hạng có ổn định, không có tác dụng phụ và được xác định trong những trường hợp đánh giá mới hay không.

## 10. Chứng minh bằng chương trình cho số biến nhỏ

Với \(n\) biến, có đúng \(2^n\) cách gán. Có thể duyệt hết để kiểm tra hai biểu thức cụ thể.

```java
public class BooleanIdentity {
    static boolean original(boolean a, boolean b, boolean c) {
        return ((a || b) && (a || !b))
            || (!a && c)
            || (a && c);
    }

    static boolean simplified(boolean a, boolean b, boolean c) {
        return a || c;
    }

    public static void main(String[] args) {
        for (int mask = 0; mask < 8; mask++) {
            boolean a = (mask & 4) != 0;
            boolean b = (mask & 2) != 0;
            boolean c = (mask & 1) != 0;

            if (original(a, b, c) != simplified(a, b, c)) {
                System.out.printf(
                    "Different at a=%s, b=%s, c=%s%n", a, b, c
                );
                return;
            }
        }
        System.out.println("Equivalent for all 8 assignments");
    }
}
```

Vì các hàm chỉ tính từ ba tham số Boolean và không có tác dụng phụ, phép duyệt này kiểm tra đầy đủ mọi đầu vào của chúng.

Với tổng kích thước biểu thức là \(L\), cách duyệt trực tiếp có chi phí khoảng \(O(2^nL)\) nếu mỗi lần đánh giá mất \(O(L)\). Vì thế bảng chân trị thích hợp cho ít biến, còn biến đổi đại số thường làm rõ cấu trúc hơn khi biểu thức lớn.

Một vài mẫu thử không thay thế được việc duyệt đủ hoặc chứng minh. Nếu muốn bác bỏ một phép rút gọn, chương trình chỉ cần tìm được một cách gán khác kết quả.

## 11. Biểu thức ngắn hơn theo tiêu chí nào?

Rút gọn không nhất thiết có một đáp án duy nhất. Hai biểu thức tương đương có thể phù hợp với những mục tiêu khác nhau:

- Ít lần xuất hiện của biến hoặc biểu thức con.
- Ít phép toán.
- Ít tầng tính toán.
- Dễ đọc và diễn đạt trực tiếp điều kiện của bài toán.
- Phù hợp một dạng cổng logic hoặc cách triển khai cụ thể.

Ví dụ:

\[
ab+ac=a(b+c).
\]

Nếu dùng cổng AND và OR hai đầu vào, biểu thức đầu có thể triển khai trực tiếp bằng hai cổng AND và một cổng OR; biểu thức sau bằng một cổng OR và một cổng AND. Theo cách đếm này, đặt thừa số chung giảm số cổng từ ba xuống hai.

Nhưng một tiêu chí khác có thể ưu tiên dạng tổng các tích để ghép với phần mạch xung quanh. Không nên gọi một dạng là “tối giản tuyệt đối” nếu chưa nêu tiêu chí và chưa chứng minh tính tối ưu theo tiêu chí đó.

Trong mã ứng dụng, một điều kiện ngắn nhưng khó hiểu hoặc làm mất ý nghĩa của các trường hợp có thể kém hữu ích hơn một biểu thức tương đương có tên biến rõ ràng.

## 12. Quy trình biến đổi có hệ thống

Một cách làm thực tế là:

1. **Chuẩn hóa ký hiệu và ngoặc.** Xác định rõ phạm vi mỗi phủ định, AND và OR.
2. **Đưa phủ định về vị trí dễ xử lý.** Dùng De Morgan và loại phủ định kép khi phù hợp.
3. **Tìm phần trùng hoặc bị bao phủ.** Áp dụng lũy đẳng và hấp thụ.
4. **Gom các trường hợp bù nhau.** Tìm \(xy+xy'\), \((x+y)(x+y')\) hoặc biến thể.
5. **Đặt thừa số chung hoặc dùng phân phối có mục tiêu.** Tránh khai triển khiến biểu thức lớn lên mà không tạo cơ hội rút gọn.
6. **Tìm hạng đồng thuận nếu còn phần dư thừa.** Kiểm tra đúng mẫu trước khi bỏ hạng.
7. **Xác minh kết quả.** Dùng chuỗi đẳng thức rõ ràng; với ít biến có thể thêm bảng chân trị.

Không phải lúc nào cũng làm theo đúng thứ tự này. Mục đích là mỗi bước có lý do và giữ được tương đương, thay vì biến đổi theo cảm giác.

### 12.1. Khi mắc kẹt, xem lại mục tiêu

Phân phối làm biểu thức thành nhiều hạng hơn có thể hữu ích nếu sau đó xuất hiện hấp thụ hoặc hai hạng bù nhau. Đặt thừa số chung có thể hữu ích nếu muốn giảm lặp lại một điều kiện.

Một bước làm biểu thức tạm thời dài hơn vẫn có thể đúng và có ích. Điều quyết định là nó mở ra quy luật nào ở bước tiếp theo, không chỉ độ dài ngay tại thời điểm đó.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Dấu \(+\) là cộng số nguyên | Ở đây là OR, có \(x+x=x\) |
| OR và XOR giống nhau | Với \(x=1\), \(x+x=1\) còn \(x\oplus x=0\) |
| Phủ định chỉ cần phủ định từng biến | Còn phải đổi AND và OR theo De Morgan |
| \(x+yz=(x+y)z\) | Dạng đúng là \((x+y)(x+z)\) |
| Từ \(xy=xz\) luôn khử được \(x\) | Khi \(x=0\), hai vế đều bằng \(0\) dù \(y\ne z\) |
| Hai biểu thức cùng kết quả ở vài mẫu thì là đẳng thức | Cần đúng với mọi cách gán |
| Mọi cách viết ngắn hơn đều là tối ưu | Tối ưu phụ thuộc tiêu chí và tập phép toán được dùng |
| Đổi biểu thức logic luôn giữ nguyên số lần gọi hàm | Ngắn mạch và tác dụng phụ có thể làm hành vi khác |
| Luật hai giá trị tự áp dụng cho mọi hệ logic | Nếu có giá trị chưa biết hoặc ngữ nghĩa khác, phải kiểm tra luật theo hệ đó |

## 14. Bài tập tự kiểm tra

### Bài 1. Hấp thụ

Rút gọn \(a+ab+abc\).

**Lời giải:** \(a+ab=a\), rồi \(a+abc=a\). Kết quả là \(a\).

### Bài 2. Hai trường hợp bù nhau

Rút gọn \(ab+ab'\).

**Lời giải:** \(a(b+b')=a\cdot1=a\).

### Bài 3. Một biến thể hấp thụ

Rút gọn \(a+a'b\).

**Lời giải:**

\[
a+a'b=(a+a')(a+b)=a+b.
\]

### Bài 4. De Morgan

Biến đổi \((ab+c)'\) thành biểu thức chỉ phủ định các biến đơn.

**Lời giải:**

\[
(ab+c)'=(ab)'c'=(a'+b')c'.
\]

### Bài 5. Đồng thuận

Rút gọn \(pq+p'r+qr\).

**Đáp án:** \(pq+p'r\), theo luật đồng thuận.

### Bài 6. Phân phối kép

Rút gọn \((a+b)(a+b')\).

**Lời giải:** \(a+bb'=a+0=a\).

### Bài 7. Tìm phản ví dụ

Có đúng rằng \(a(b+c)=ab+c\) không?

**Đáp án:** Không. Chọn \(a=0,b=0,c=1\): vế trái bằng \(0\), vế phải bằng \(1\). Phân phối đúng phải là \(ab+ac\).

### Bài 8. Biến có thật sự ảnh hưởng không?

Biểu thức \(xy+xy'+z\) có phụ thuộc vào \(y\) không?

**Đáp án:** Không. Nó rút gọn thành \(x+z\), nên giữ \(x,z\) cố định thì mọi thay đổi của \(y\) đều không đổi kết quả.

### Bài 9. Áp dụng vào mã

Có thể thay `check() || check()` bằng `check()` chỉ dựa vào luật \(x+x=x\) không?

**Đáp án:** Chưa đủ. Nếu lời gọi đầu trả `false`, biểu thức ban đầu gọi `check()` lần nữa. Cần biết hàm có kết quả ổn định và việc bỏ lời gọi thứ hai không đổi hành vi có ý nghĩa của chương trình.

## 15. Các mốc cần nắm

Đẳng thức Boolean là tương đương đúng với mọi cách gán giá trị. Các luật lũy đẳng, hấp thụ, bù, phân phối và De Morgan là công cụ chính để biến đổi; luật đồng thuận giúp loại các hạng dư thừa khó thấy hơn. Mỗi phép thay thế có thể áp dụng cho cả biểu thức con nếu giữ đúng phạm vi ngoặc.

Khi dùng trong khoa học máy tính, chuỗi đẳng thức cung cấp chứng minh cho việc rút gọn điều kiện hoặc thiết kế mạch. Với mã có lời gọi hàm hay truy cập có điều kiện, cần xét thêm ngữ nghĩa thực thi để phép biến đổi giá trị logic cũng giữ được hành vi chương trình cần thiết.