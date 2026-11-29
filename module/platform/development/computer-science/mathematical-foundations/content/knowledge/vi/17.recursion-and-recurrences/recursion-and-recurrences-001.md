# Định nghĩa đệ quy và điều kiện làm cho định nghĩa hợp lệ

Nhiều đối tượng trong khoa học máy tính được mô tả bằng cách quy về những đối tượng đơn giản hơn: một tổng được xây từ tổng ngắn hơn, một danh sách gồm phần tử đầu và danh sách còn lại, một cây gồm nút gốc và các cây con. Cách mô tả đó dẫn đến **định nghĩa đệ quy**.

Tuy nhiên, việc viết một tên ở cả hai vế của công thức chưa đủ tạo nên một định nghĩa đúng. Ta phải bảo đảm mọi đầu vào trong miền đều có một giá trị xác định, các quy tắc không mâu thuẫn và quá trình phụ thuộc không bị mắc trong một vòng chờ vô tận.

Bài học này trình bày cách đọc, xây dựng và kiểm tra tính hợp lệ của định nghĩa đệ quy. Các điều kiện này là nền tảng cho việc chứng minh tính đúng đắn, chứng minh dừng và thiết lập quan hệ truy hồi cho thuật toán.

## 1. Định nghĩa đệ quy gồm những gì?

Xét hàm giai thừa trên số nguyên không âm:

\[
f:\mathbb N_0\to\mathbb N,
\]

được cho bởi:

\[
f(0)=1,
\qquad
f(n)=n\,f(n-1)\quad(n\ge1).
\]

Trong bài, \(\mathbb N_0=\{0,1,2,\ldots\}\), còn \(\mathbb N=\{1,2,3,\ldots\}\).

Định nghĩa có ba phần quan trọng:

| Thành phần | Trong ví dụ giai thừa |
|---|---|
| Miền và miền giá trị | Đầu vào là số nguyên không âm, đầu ra là số nguyên dương |
| Trường hợp cơ sở | \(f(0)=1\) |
| Quy tắc đệ quy | \(f(n)=n f(n-1)\) khi \(n\ge1\) |

Để tính \(f(4)\), ta đi qua các phụ thuộc:

\[
f(4)\to f(3)\to f(2)\to f(1)\to f(0).
\]

Sau khi biết \(f(0)=1\), các giá trị được xác định ngược trở lại:

\[
f(1)=1,\quad f(2)=2,\quad f(3)=6,\quad f(4)=24.
\]

Tên hàm xuất hiện trong quy tắc của chính nó, nhưng giá trị ở `n` chỉ phụ thuộc vào giá trị ở một đầu vào nhỏ hơn. Đây là yếu tố giúp tránh vòng tròn.

## 2. Tự tham chiếu không đồng nghĩa với một định nghĩa hợp lệ

So sánh ba quy tắc trên miền \(\mathbb N_0\).

### Không có giá trị nào thỏa mãn

\[
f(n)=f(n)+1.
\]

Nếu đầu ra là số nguyên hoặc số thực thông thường, không giá trị nào thỏa mãn đẳng thức này. Quy tắc mâu thuẫn.

### Có quá nhiều giá trị có thể thỏa mãn

\[
f(n)=f(n).
\]

Đẳng thức đúng với mọi giá trị, nên không xác định được hàm cụ thể. Mỗi hàm trên miền đang xét đều thỏa mãn nó.

### Có phụ thuộc không đi tới cơ sở

\[
f(0)=0,
\qquad f(n)=f(n+1)+1\quad(n\ge1).
\]

Nếu muốn tính \(f(1)\) theo quy tắc, ta cần \(f(2)\), rồi \(f(3)\), và tiếp tục tăng mãi. Trường hợp cơ sở ở `0` không nằm trên đường phụ thuộc này.

Nếu miền giá trị là \(\mathbb R\), các phương trình trên cũng không xác định duy nhất hàm: với một hằng số tùy ý `C`, có thể đặt \(f(n)=C-n\) cho \(n\ge1\), đồng thời giữ \(f(0)=0\).

Vì vậy, “có một dòng cơ sở” chưa đủ. Cần kiểm tra xem các phụ thuộc thực tế có được dẫn tới những giá trị đã xác định hay không.

## 3. Điều kiện thứ nhất: xác định rõ miền

Một quy tắc có thể hợp lệ trên miền này nhưng không đủ trên miền khác.

Xét:

\[
f(0)=1,
\qquad f(n)=n f(n-1)\quad(n\ge1).
\]

Đây là định nghĩa hợp lệ trên \(\mathbb N_0\). Nhưng nếu tuyên bố miền là toàn bộ số nguyên \(\mathbb Z\), ta chưa định nghĩa gì cho `-1`, `-2`, v.v.

Ngược lại, nếu áp dụng quy tắc \(f(n)=n f(n-1)\) cho mọi số nguyên kể cả `0`, ta được:

\[
f(0)=0\cdot f(-1)=0,
\]

mâu thuẫn với \(f(0)=1\).

Đối với mỗi định nghĩa, cần biết:

- Đối tượng đầu vào là số, chuỗi, danh sách, cây hay cấu trúc nào khác?
- Những giá trị nào thuộc miền?
- Các biểu thức đầu vào của lời gọi đệ quy có còn nằm trong miền không?
- Quy tắc có thực sự cho giá trị thuộc miền đầu ra đã công bố không?

### Ví dụ: chia đôi chỉ số

Với \(n\in\mathbb N_0\), quy tắc:

\[
f(n)=f(n/2)+1
\]

không hợp lệ cho mọi số nguyên dương nếu đầu vào bắt buộc là số nguyên: khi `n` lẻ, \(n/2\) không thuộc miền.

Có thể sửa thành:

\[
f(0)=0,
\qquad
f(n)=f(\lfloor n/2\rfloor)+1\quad(n\ge1).
\]

Bây giờ \(\lfloor n/2\rfloor\) vẫn là số nguyên không âm và nhỏ hơn `n` với mọi \(n\ge1\).

## 4. Điều kiện thứ hai: các trường hợp phải bao phủ miền và nhất quán

### Thiếu trường hợp

Giả sử:

\[
a_0=1,
\qquad a_n=a_{n-2}+2\quad(n\ge2).
\]

Ta xác định được \(a_2,a_4,a_6,\ldots\), nhưng chưa biết \(a_1\), nên cũng chưa xác định được các chỉ số lẻ.

Cần thêm một điều kiện như \(a_1=3\), hoặc giới hạn miền chỉ gồm các chỉ số chẵn không âm.

Tương tự, truy hồi Fibonacci:

\[
F_n=F_{n-1}+F_{n-2}\quad(n\ge2)
\]

cần các giá trị khởi đầu cho cả \(F_0\) và \(F_1\) để xác định toàn bộ dãy theo hướng này.

### Các trường hợp chồng lấn và mâu thuẫn

Xét:

\[
f(0)=1,
\qquad f(n)=0\quad(n\ge0).
\]

Tại `0`, hai quy tắc cho hai giá trị khác nhau. Đây không phải một hàm được định nghĩa nhất quán.

Các miền áp dụng của quy tắc nên tách rời, hoặc nếu chồng lấn thì phải chứng minh chúng cho cùng giá trị trên phần giao.

### Thứ tự câu lệnh không sửa được mâu thuẫn toán học

Trong chương trình, hai nhánh `if` có thể được ưu tiên theo thứ tự thực thi. Nhưng một tập phương trình toán học được hiểu là các điều kiện cùng phải thỏa mãn. Nếu muốn có nhánh ưu tiên, hãy thể hiện rõ bằng một định nghĩa từng trường hợp với điều kiện chính xác.

## 5. Điều kiện thứ ba: phụ thuộc phải có nền tảng

Ý tưởng “đầu vào nhỏ hơn” cần được diễn đạt rõ. Một cách phổ biến là gắn mỗi đầu vào `x` với một số nguyên không âm \(m(x)\), gọi là **độ đo** hoặc **hạng**.

Với mọi lời gọi từ `x` tới `y`, yêu cầu:

\[
m(y)<m(x).
\]

Vì không tồn tại dãy giảm vô hạn trong \(\mathbb N_0\), đường phụ thuộc không thể giảm mãi. Nếu các trường hợp không còn phụ thuộc đã được định nghĩa trực tiếp, quá trình có nền tảng để bắt đầu.

### Ví dụ giai thừa

Chọn \(m(n)=n\). Khi \(n\ge1\):

\[
m(n-1)=n-1<n=m(n).
\]

Đường phụ thuộc phải tới `0` sau hữu hạn bước.

### Ví dụ chuỗi

Để định nghĩa một hàm trên chuỗi hữu hạn, có thể chọn độ đo là độ dài chuỗi. Nếu mỗi lời gọi loại bỏ một ký tự, độ dài giảm `1`; chuỗi rỗng là trường hợp cơ sở.

### Giá trị số giảm chưa đủ trong mọi miền

Xét đầu vào thực dương:

\[
f(0)=0,
\qquad f(x)=f(x/2)+1\quad(x>0).
\]

Từ \(x=1\), các đầu vào lần lượt là:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

Chúng giảm và tiến tới `0`, nhưng không có bước hữu hạn nào bằng `0`. Trường hợp cơ sở không đạt được theo quy trình này.

Ngược lại, với số nguyên không âm và phép lấy phần nguyên \(\lfloor n/2\rfloor\), quá trình giảm thực sự đạt `0`.

Điểm cốt lõi không phải chỉ là “có giảm”, mà là giảm theo một quan hệ không cho phép chuỗi phụ thuộc vô hạn.

### Quan hệ có nền tảng

Một quan hệ “nhỏ hơn” được gọi là có nền tảng nếu không cho phép quá trình đi xuống vô hạn theo nghĩa phù hợp với các đối tượng đang xét. Trên các tập hợp quen thuộc ở đây, có thể hiểu qua việc mọi tập con không rỗng đều có phần tử tối tiểu.

Độ đo vào \(\mathbb N_0\) là một cách chứng minh có nền tảng rất thuận tiện. Định nghĩa đệ quy tổng quát còn có thể dựa vào những quan hệ có nền tảng khác, chẳng hạn quan hệ cây con thực sự trên cây hữu hạn.

## 6. Điều kiện thứ tư: mỗi bước phải xác định duy nhất giá trị

Ngay cả khi các phụ thuộc nhỏ hơn đã có giá trị, quy tắc mới vẫn phải tạo ra đúng một kết quả thuộc miền đầu ra.

Xét:

\[
a_0=0,
\qquad a_n^2=a_{n-1}+1\quad(n\ge1),
\]

với \(a_n\in\mathbb R\). Tại `n = 1`, ta có \(a_1^2=1\), cho hai khả năng \(a_1=1\) hoặc \(a_1=-1\). Quy tắc này chưa xác định duy nhất dãy.

Nếu muốn quy tắc cụ thể:

\[
a_n=\sqrt{a_{n-1}+1},
\]

cần nêu rõ căn bậc hai không âm và bảo đảm biểu thức dưới căn không âm ở mọi bước. Chẳng hạn, từ \(a_0=0\), quy tắc trên luôn tạo giá trị không âm, nên được xác định tiếp.

Một quy tắc xác định duy nhất nhưng có thể không thực hiện được tại một bước cũng chưa đủ. Ví dụ, phép chia cho giá trị đệ quy trước đó phải đi kèm chứng minh mẫu số không bằng `0`.

## 7. Vì sao các điều kiện trên cho tồn tại và duy nhất?

Trong dạng thường dùng, một định nghĩa đệ quy có các đặc điểm:

1. Mỗi đầu vào là trường hợp cơ sở hoặc được xử lý bằng một quy tắc rõ ràng.
2. Mỗi quy tắc chỉ phụ thuộc vào hữu hạn các đầu vào nhỏ hơn theo một quan hệ có nền tảng.
3. Khi các giá trị nhỏ hơn đã biết, quy tắc cho đúng một giá trị hợp lệ.
4. Các quy tắc áp dụng đồng thời không mâu thuẫn.

Khi đó ta có thể xác định hàm theo quan hệ nhỏ hơn.

### Ý tưởng về tồn tại

Bắt đầu từ các trường hợp không có phụ thuộc. Với mỗi đối tượng tiếp theo, những đối tượng mà nó cần đều nằm trước nó theo quan hệ có nền tảng. Áp dụng quy tắc để tạo giá trị mới.

Trong trường hợp độ đo là số tự nhiên, có thể hình dung việc xác định lần lượt các lớp có độ đo `0`, `1`, `2`, v.v.

### Ý tưởng về duy nhất

Giả sử có hai hàm `f` và `g` cùng thỏa mãn định nghĩa. Chúng bằng nhau trên các trường hợp cơ sở. Nếu chúng bằng nhau ở mọi đầu vào nhỏ hơn `x`, thì cùng một quy tắc xác định sẽ buộc chúng bằng nhau tại `x`.

Quy nạp theo quan hệ có nền tảng cho thấy:

\[
f(x)=g(x)
\]

với mọi `x` trong miền.

Đây là lý do định nghĩa đệ quy và chứng minh quy nạp đi cùng nhau: đệ quy xây giá trị theo cấu trúc nhỏ hơn, còn quy nạp chứng minh tính chất theo cùng hướng phụ thuộc.

## 8. Ví dụ: định nghĩa trên toàn bộ số nguyên

Muốn định nghĩa hàm biểu diễn khoảng cách từ số nguyên `n` đến `0`, ta có thể viết:

\[
d(n)=
\begin{cases}
0,&n=0,\\
1+d(n-1),&n>0,\\
1+d(n+1),&n<0.
\end{cases}
\]

Miền là \(\mathbb Z\), không có số nguyên nhỏ nhất theo thứ tự thông thường. Tuy nhiên, chọn:

\[
m(n)=|n|\in\mathbb N_0.
\]

- Nếu \(n>0\), thì \(|n-1|=|n|-1\).
- Nếu \(n<0\), thì \(|n+1|=|n|-1\).

Mọi lời gọi đều làm độ đo giảm `1`, nên tiến tới `0`. Các trường hợp bao phủ miền và tách rời. Kết quả duy nhất là:

\[
d(n)=|n|.
\]

Ví dụ này cho thấy “nhỏ hơn” trong đệ quy không nhất thiết là nhỏ hơn theo giá trị số. Điều quan trọng là một độ đo phù hợp thực sự giảm.

## 9. Đệ quy cấu trúc trên chuỗi và cây

### Đảo ngược chuỗi hữu hạn

Mọi chuỗi hữu hạn không rỗng đều có thể viết duy nhất thành \(xa\), trong đó `a` là ký tự cuối và `x` là phần trước nó. Gọi chuỗi rỗng là \(\varepsilon\).

Định nghĩa:

\[
R(\varepsilon)=\varepsilon,
\qquad
R(xa)=aR(x).
\]

Ví dụ:

\[
R(\text{abc})
=\text{c}R(\text{ab})
=\text{cb}R(\text{a})
=\text{cba}R(\varepsilon)
=\text{cba}.
\]

Định nghĩa hợp lệ vì:

- Mọi chuỗi là rỗng hoặc có phép tách cuối duy nhất.
- `x` ngắn hơn `xa`.
- Phép nối một ký tự với chuỗi đã biết cho đúng một chuỗi mới.

### Chiều cao cây nhị phân hữu hạn

Xét cây được tạo từ hai dạng:

- `Leaf`: một lá.
- `Node(left, right)`: một nút với hai cây con hữu hạn.

Định nghĩa:

\[
h(\text{Leaf})=0,
\]

\[
h(\text{Node}(L,R))=1+\max(h(L),h(R)).
\]

Mỗi cây con thực sự có ít nút hơn cây ban đầu. Do đó có thể dùng số nút làm độ đo. Dạng cấu tạo cây xác định những quy tắc nào được dùng và các lời gọi đệ quy nằm ở đâu.

Nếu thay cây hữu hạn bằng một đồ thị có chu trình, quan hệ “đi sang nút con” có thể quay lại nút cũ. Khi đó công thức trên không tự động tạo được một thủ tục đệ quy dừng; cần định nghĩa khác hoặc xử lý chu trình theo mục tiêu bài toán.

## 10. Định nghĩa đệ quy một tập hợp

Không chỉ hàm, một tập hợp cũng có thể được định nghĩa bằng cơ sở và quy tắc sinh.

Ví dụ, định nghĩa tập `E` các số nguyên không âm chẵn:

1. \(0\in E\).
2. Nếu \(x\in E\), thì \(x+2\in E\).
3. Không có phần tử nào khác ngoài những phần tử nhận được bằng hữu hạn lần áp dụng hai quy tắc trên.

Từ đó sinh ra:

\[
E=\{0,2,4,6,\ldots\}.
\]

### Vì sao cần điều kiện “không có phần tử nào khác”?

Nếu chỉ có hai điều kiện đầu, tập \(\mathbb N_0\) cũng thỏa mãn: nó chứa `0` và đóng dưới phép cộng `2`. Nhưng đó không phải tập số chẵn mong muốn.

Điều kiện thứ ba nói `E` là **tập nhỏ nhất** chứa cơ sở và đóng dưới quy tắc sinh. Nó loại các phần tử được thêm vào tùy ý.

Tương tự, khi định nghĩa cấu trúc cây hữu hạn theo cơ sở và phép tạo nút, ta thường hiểu rằng mọi cây phải được tạo bằng hữu hạn bước. Cách hiểu quy nạp này loại bỏ những đối tượng vô hạn không được xây từ cơ sở bằng hữu hạn lần áp dụng quy tắc.

## 11. Đệ quy tương hỗ vẫn có thể hợp lệ

Hai hàm có thể gọi lẫn nhau mà không tạo vòng tròn vô hạn nếu mỗi lần gọi đều giảm một độ đo.

Định nghĩa hai mệnh đề Boolean `Even(n)` và `Odd(n)` trên \(\mathbb N_0\):

\[
\operatorname{Even}(0)=\text{true},
\qquad
\operatorname{Odd}(0)=\text{false},
\]

và với \(n\ge1\):

\[
\operatorname{Even}(n)=\operatorname{Odd}(n-1),
\]

\[
\operatorname{Odd}(n)=\operatorname{Even}(n-1).
\]

Từ `Even(3)`, ta đi qua:

\[
\operatorname{Even}(3)
\to\operatorname{Odd}(2)
\to\operatorname{Even}(1)
\to\operatorname{Odd}(0).
\]

Độ đo `n` giảm tại mỗi cạnh phụ thuộc. Việc tên hàm đổi qua lại không gây vấn đề.

Ngược lại, hai quy tắc `A(n) = B(n)` và `B(n) = A(n)` không cung cấp tiến triển hoặc giá trị cơ sở cho cùng đầu vào. Chỉ đổi tên hàm không làm đệ quy trở nên có nền tảng.

## 12. Từ định nghĩa toán học sang chương trình

Một cài đặt minh họa tổng các số nguyên từ `1` đến `n`:

```java
public final class RecursiveSum {
    static long sum(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }
        if (n == 0) {
            return 0;
        }
        return (long) n + sum(n - 1);
    }
}
```

Định nghĩa toán học tương ứng:

\[
S(0)=0,
\qquad S(n)=n+S(n-1)\quad(n\ge1).
\]

Ta có thể kiểm tra:

| Nghĩa vụ | Trong ví dụ |
|---|---|
| Miền | Chỉ chấp nhận `n` không âm |
| Cơ sở | `sum(0)` trả về `0` |
| Miền của lời gọi | `n - 1` vẫn không âm khi `n ≥ 1` |
| Tiến triển | Độ đo `n` giảm `1` |
| Kết quả mới | Cộng `n` với giá trị đã xác định |

### Đúng về định nghĩa chưa đồng nghĩa chạy được trên mọi máy

Về toán học, đường phụ thuộc hữu hạn với mọi số nguyên không âm. Trong chương trình, độ sâu lời gọi lớn vẫn có thể làm cạn ngăn xếp. Điều này là giới hạn tài nguyên của cách cài đặt, không phải mâu thuẫn trong định nghĩa toán học.

Cũng cần kiểm tra giới hạn kiểu dữ liệu. Với đầu vào `int` không âm trong ví dụ, tổng lớn nhất là:

\[
\frac{(2^{31}-1)2^{31}}2<2^{63}-1,
\]

nên giá trị toán học nằm trong `long`. Tuy nhiên, điều đó không bảo đảm chương trình đệ quy có đủ ngăn xếp để xử lý đầu vào lớn như vậy. Có thể tính cùng hàm bằng vòng lặp hoặc công thức đóng để thay đổi nhu cầu tài nguyên.

### Dừng và hiệu quả là hai câu hỏi khác nhau

Một định nghĩa Fibonacci có cơ sở đầy đủ và lời gọi giảm chỉ số là hợp lệ. Cài đặt trực tiếp vẫn có thể tính lặp lại rất nhiều bài toán con. Tính hợp lệ và tính dừng không tự động bảo đảm chi phí nhỏ.

Sau khi xác định đúng hàm, ta mới phân tích số lời gọi, quan hệ truy hồi chi phí và các cách tránh tính lặp như ghi nhớ kết quả.

## 13. Danh sách kiểm tra khi gặp định nghĩa đệ quy

1. **Miền là gì?** Có bao gồm số âm, đối tượng rỗng hoặc cấu trúc vô hạn không?
2. **Cơ sở ở đâu?** Mọi kiểu đầu vào cần thiết đã có điểm khởi đầu chưa?
3. **Các trường hợp có bao phủ miền không?** Có bỏ sót chỉ số hoặc dạng cấu trúc nào không?
4. **Có chồng lấn mâu thuẫn không?** Nếu nhiều quy tắc cùng áp dụng, kết quả có nhất quán không?
5. **Phụ thuộc có hợp lệ không?** Đối số mới còn thuộc miền và phép toán có được xác định không?
6. **Độ đo nào giảm?** Nó có loại bỏ đường phụ thuộc vô hạn không?
7. **Mỗi bước có cho đúng một kết quả không?** Có dấu tùy ý, phép chia cho `0` hoặc lựa chọn chưa được quy định không?
8. **Đang định nghĩa hàm hay tập hợp?** Với tập sinh đệ quy, có yêu cầu nhỏ nhất hoặc “không có phần tử nào khác” không?
9. **Nếu là chương trình, tài nguyên có đủ không?** Kiểm tra thêm ngăn xếp, tràn số và số lần tính lặp.

Danh sách này giúp chuyển cảm giác “công thức có vẻ đệ quy” thành những nghĩa vụ cụ thể để kiểm tra.

## 14. Bài tập tự luyện

### Bài 1: tìm điều kiện còn thiếu

Cho:

\[
a_0=2,
\qquad a_n=3a_{n-2}\quad(n\ge2).
\]

Định nghĩa đã xác định duy nhất dãy trên mọi \(n\in\mathbb N_0\) chưa? Có thể sửa theo hai cách nào?

**Gợi ý:** xét riêng các chỉ số chẵn và lẻ; cân nhắc thêm cơ sở hoặc thu hẹp miền.

### Bài 2: chọn độ đo

Với hàm trên số nguyên:

\[
f(0)=0,
\quad f(n)=f(n-1)+1\text{ khi }n>0,
\quad f(n)=f(n+1)+1\text{ khi }n<0,
\]

hãy nêu một độ đo giảm tại mọi lời gọi và xác định hàm nhận được.

### Bài 3: giảm nhưng không tới cơ sở

Vì sao quy tắc \(f(x)=f(x/2)+1\) với cơ sở ở `0` không cho một quy trình tính hữu hạn bắt đầu từ mọi số thực dương? Nếu thay miền bằng số nguyên không âm, cần sửa đối số ra sao?

### Bài 4: kiểm tra tính duy nhất

Cho \(a_0=0\), \(a_n^2=a_{n-1}+1\). Hãy chỉ ra một bước có nhiều lựa chọn giá trị và đề xuất điều kiện bổ sung để chọn một quy tắc xác định.

### Bài 5: tập hợp được sinh hay tập hợp bất kỳ?

Một tập `S` chứa chuỗi rỗng và nếu chứa chuỗi `x` thì chứa chuỗi `xa`, với `a` là ký tự cố định. Hai điều kiện này đã đủ kết luận `S` chỉ gồm các chuỗi tạo hoàn toàn từ ký tự `a` chưa? Cần bổ sung cách hiểu nào?

## 15. Điều cần nắm vững

Một định nghĩa đệ quy hợp lệ phải xác định được giá trị cho toàn bộ miền một cách nhất quán và duy nhất. Trong dạng xây dựng quen thuộc, các trường hợp cơ sở cùng một quan hệ phụ thuộc có nền tảng bảo đảm ta có thể đi từ đối tượng nhỏ hơn tới đối tượng lớn hơn mà không mắc vòng tròn.

Khi viết hoặc đọc đệ quy, hãy chỉ rõ miền, cơ sở, quy tắc và độ đo tiến triển. Từ nền tảng đó, ta mới chứng minh tính chất bằng quy nạp, cài đặt chương trình và phân tích chi phí một cách đáng tin cậy.