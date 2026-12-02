# Phân phối đều rời rạc và phân phối đều liên tục

Chọn đều một máy chủ trong danh sách và chọn đều một thời điểm trong một khoảng đều diễn đạt ý tưởng “không ưu tiên”. Tuy nhiên, hai mô hình gán xác suất theo hai cách khác nhau: một mô hình chia đều cho các phần tử, mô hình kia chia theo độ dài khoảng.

**Phân phối đều rời rạc** gán cùng xác suất cho từng giá trị trong một tập hữu hạn. **Phân phối đều liên tục** có mật độ không đổi trên một khoảng, nên hai khoảng con cùng độ dài có cùng xác suất.

Trong chương **Phân phối xác suất**, bài học này phân biệt hai mô hình, xây dựng công thức xác suất, CDF và moment, rồi liên hệ với cách sinh số ngẫu nhiên trong chương trình. Trọng tâm là nói rõ đang chọn đều trên tập nào và theo đơn vị đo nào.

## 1. “Đều” luôn cần một tập lựa chọn cụ thể

Một phát biểu như “chọn ngẫu nhiên” chưa đủ để kết luận phân phối đều. Ta cần biết cơ chế có bảo đảm:

- Mỗi phần tử của một tập hữu hạn có xác suất như nhau hay không?
- Hay xác suất tỷ lệ với độ dài, diện tích hoặc một đại lượng khác?

Chọn đều một mục trong danh sách không nhất thiết làm các nhãn của mục đó đồng khả năng. Nếu danh sách có ba mục nhãn \(A\) và một mục nhãn \(B\), chọn đều theo vị trí cho:

\[
P(A)=\frac34,\qquad P(B)=\frac14.
\]

Tương tự, chia một khoảng thành các ô có độ dài khác nhau rồi chọn đều một ô không giống với chọn đều một điểm trong toàn khoảng.

Mô hình phải xác định đối tượng sơ cấp được đối xử ngang nhau.

## 2. Phân phối đều rời rạc trên một tập hữu hạn

Cho tập các giá trị phân biệt:

\[
S=\{x_1,x_2,\ldots,x_m\},\qquad m\ge1.
\]

Biến \(X\) có phân phối đều trên \(S\) nếu:

\[
\boxed{P(X=x_i)=\frac1m,\qquad i=1,\ldots,m.}
\]

Với các giá trị ngoài \(S\), xác suất bằng 0.

Nếu \(A\subseteq S\), thì:

\[
\boxed{P(X\in A)=\frac{|A|}{m}.}
\]

Ví dụ, chọn đều một số trong \(\{1,2,3,4,5,6\}\). Xác suất chọn số chẵn bằng \(3/6=1/2\).

### 2.1. Tập giá trị không cần cách đều

Các giá trị \(0,1,9\) vẫn có thể đồng khả năng, mỗi giá trị xác suất \(1/3\). Phân phối đều rời rạc nói về xác suất của từng phần tử, không bắt buộc khoảng cách giữa các giá trị bằng nhau.

Kỳ vọng trên tập hữu hạn bất kỳ là:

\[
\mathbb E[X]=\frac1m\sum_{i=1}^{m}x_i.
\]

Phương sai:

\[
\operatorname{Var}(X)
=\frac1m\sum_{i=1}^{m}(x_i-\mu)^2,
\qquad \mu=\mathbb E[X].
\]

Với tập \(\{0,1,9\}\), trung bình bằng \(10/3\), không bằng trung điểm \(4{,}5\) của hai đầu mút. Công thức trung điểm cần cấu trúc thích hợp của tập giá trị, không đúng cho mọi tập hữu hạn đều.

### 2.2. CDF trên tập hữu hạn

Với mọi ngưỡng \(t\):

\[
F_X(t)=P(X\le t)
=\frac{\#\{i:x_i\le t\}}m.
\]

CDF là hàm bậc thang, nhảy lên \(1/m\) tại mỗi giá trị phân biệt trong \(S\).

## 3. Trường hợp các số nguyên liên tiếp

Giả sử:

\[
X\in\{a,a+1,\ldots,b\},
\]

với \(a,b\) là số nguyên, \(a\le b\), và mọi giá trị đồng khả năng. Số giá trị là:

\[
m=b-a+1.
\]

Vì bao gồm cả hai đầu mút, phải có số hạng \(+1\).

Hàm khối xác suất:

\[
P(X=k)=\frac1{b-a+1},\qquad k=a,a+1,\ldots,b.
\]

CDF:

\[
F_X(t)=
\begin{cases}
0,&t<a,\\
\dfrac{\lfloor t\rfloor-a+1}{m},&a\le t<b,\\
1,&t\ge b.
\end{cases}
\]

Khi \(a=b\), biến là hằng; khoảng giữa trong công thức không có điểm nào.

### 3.1. Kỳ vọng và phương sai

Các số được sắp đối xứng quanh trung điểm, nên:

\[
\boxed{\mathbb E[X]=\frac{a+b}{2}.}
\]

Phương sai là:

\[
\boxed{\operatorname{Var}(X)=\frac{m^2-1}{12},\qquad m=b-a+1.}
\]

Có thể suy ra bằng cách viết \(X=a+J\), với \(J\) đều trên \(\{0,1,\ldots,m-1\}\), rồi dùng:

\[
\sum_{j=0}^{m-1}j=\frac{m(m-1)}2,
\]

\[
\sum_{j=0}^{m-1}j^2=\frac{m(m-1)(2m-1)}6.
\]

Từ đó \(\mathbb E[J]=(m-1)/2\) và \(\operatorname{Var}(J)=(m^2-1)/12\). Cộng hằng số \(a\) không đổi phương sai.

Ví dụ, với xúc xắc cân bằng:

\[
\mathbb E[X]=3{,}5,
\qquad
\operatorname{Var}(X)=\frac{35}{12}.
\]

Trung bình 3,5 không phải một mặt của xúc xắc; kỳ vọng không bắt buộc thuộc tập giá trị.

### 3.2. Các giá trị cách đều một bước \(d\)

Nếu:

\[
X=a+dJ,
\qquad J\text{ đều trên }\{0,1,\ldots,m-1\},
\]

thì:

\[
\mathbb E[X]=a+d\frac{m-1}{2},
\]

\[
\operatorname{Var}(X)=d^2\frac{m^2-1}{12}.
\]

Đây là cách chuyển công thức số nguyên sang các lựa chọn như thời gian chờ 0, 10, 20, 30 mili giây.

## 4. Phân phối đều liên tục trên một khoảng

Cho hai số thực \(a<b\). Ta viết:

\[
X\sim\operatorname{Unif}(a,b)
\]

nếu \(X\) có mật độ:

\[
\boxed{
f_X(x)=
\begin{cases}
\dfrac1{b-a},&a<x<b,\\
0,&\text{ngoài khoảng}.
\end{cases}
}
\]

Giá trị mật độ tại đúng hai đầu mút không ảnh hưởng phân bố, vì một điểm không tạo diện tích trong tích phân.

Tổng diện tích dưới mật độ là:

\[
(b-a)\frac1{b-a}=1.
\]

Đều ở đây nghĩa là mật độ theo độ dài không đổi: hai khoảng con cùng độ dài có cùng xác suất.

### 4.1. Xác suất một khoảng con

Nếu \(a\le c<d\le b\):

\[
\boxed{P(c\le X\le d)=\frac{d-c}{b-a}.}
\]

Với một khoảng \([c,d]\) bất kỳ, \(c\le d\), chỉ phần giao với \([a,b]\) có đóng góp. Độ dài phần giao là:

\[
\max\bigl(0,\min(d,b)-\max(c,a)\bigr).
\]

Do đó:

\[
P(c\le X\le d)
=\frac{\max(0,\min(d,b)-\max(c,a))}{b-a}.
\]

### 4.2. Xác suất tại một điểm bằng 0

Với mọi \(x\in\mathbb R\):

\[
P(X=x)=0.
\]

Một điểm có độ dài bằng 0. Điều này không ngăn \(X\) nhận giá trị thực nào đó khi phép thử diễn ra; nó nói mỗi điểm cố định mang xác suất 0.

Vì thế, với phân bố này, các dấu \(<\) và \(\le\) ở hai biên không làm thay đổi xác suất khoảng. Viết đều trên \([a,b]\), \((a,b)\) hoặc khoảng nửa kín tạo cùng phân bố xác suất lý tưởng.

### 4.3. Mật độ có thể lớn hơn 1

Nếu \(X\) đều trên \([0,0{,}1]\), mật độ bên trong khoảng bằng 10. Đây không phải xác suất 1.000%.

Một khoảng con dài 0,02 có xác suất:

\[
10\cdot0{,}02=0{,}2.
\]

Mật độ phải được tích phân trên miền giá trị để có xác suất.

## 5. CDF và moment của đều liên tục

Với \(X\sim\operatorname{Unif}(a,b)\):

\[
\boxed{
F_X(t)=
\begin{cases}
0,&t<a,\\
\dfrac{t-a}{b-a},&a\le t<b,\\
1,&t\ge b.
\end{cases}
}
\]

CDF tăng tuyến tính từ 0 đến 1 và liên tục tại mọi điểm. Mật độ là một hình chữ nhật, còn CDF là một đoạn dốc; không nhầm hai đồ thị này.

Kỳ vọng và phương sai:

\[
\boxed{\mathbb E[X]=\frac{a+b}{2},}
\]

\[
\boxed{\operatorname{Var}(X)=\frac{(b-a)^2}{12}.}
\]

Độ lệch chuẩn bằng \((b-a)/\sqrt{12}\).

### Suy ra qua biến chuẩn trên \([0,1]\)

Với \(U\sim\operatorname{Unif}(0,1)\):

\[
\mathbb E[U]=\int_0^1u\,du=\frac12,
\]

\[
\mathbb E[U^2]=\int_0^1u^2\,du=\frac13.
\]

Do đó:

\[
\operatorname{Var}(U)=\frac13-\frac14=\frac1{12}.
\]

Viết \(X=a+(b-a)U\), dùng công thức biến đổi affine sẽ cho hai moment trên.

Điều kiện \(a<b\) là bắt buộc cho mật độ. Nếu \(a=b\), ta có thể định nghĩa một biến hằng tại \(a\), nhưng đó là phân bố suy biến, không dùng công thức \(1/(b-a)\).

## 6. So sánh trực tiếp hai loại phân phối đều

Xét hai cách tạo thời gian chờ:

- \(D\): chọn đều một trong bốn giá trị 0, 10, 20, 30 ms.
- \(C\): chọn theo phân bố đều liên tục trên \([0,30]\) ms.

| Đại lượng | \(D\) rời rạc | \(C\) liên tục |
|---|---:|---:|
| Tập giá trị | Bốn điểm | Một khoảng |
| Trung bình | 15 ms | 15 ms |
| Phương sai | \(125\text{ ms}^2\) | \(75\text{ ms}^2\) |
| Xác suất đúng 10 ms | \(1/4\) | 0 |
| Xác suất không quá 10 ms | \(1/2\) | \(1/3\) |
| Xác suất trong \([10,20]\) ms | \(1/2\) | \(1/3\) |

Cùng hai đầu mút và cùng trung bình chưa tạo cùng phân bố. Mô hình rời rạc chia theo **số điểm**; mô hình liên tục chia theo **độ dài**.

Đặc biệt, \(\{0,1,\ldots,10\}\) có 11 phần tử, còn khoảng \([0,10]\) có độ dài 10. Dùng mẫu số 10 cho cả hai mô hình là một lỗi đếm biên thường gặp.

## 7. Điều kiện hóa và các phép biến đổi

### 7.1. Giới hạn vào một tập con trong mô hình rời rạc

Nếu \(X\) đều trên tập hữu hạn \(S\), biết \(X\in A\), với \(A\subseteq S\) không rỗng, thì phân bố có điều kiện đều trên \(A\):

\[
P(X=x\mid X\in A)=\frac1{|A|},\qquad x\in A.
\]

Mọi điểm ban đầu có cùng khối xác suất và được chuẩn hóa bởi cùng xác suất điều kiện.

### 7.2. Giới hạn vào một khoảng con liên tục

Nếu \(X\) đều trên \([a,b]\), và \(a\le c<d\le b\), thì khi biết \(c\le X\le d\), phân bố mới đều trên \([c,d]\).

Với khoảng con \([u,v]\subseteq[c,d]\):

\[
P(u\le X\le v\mid c\le X\le d)
=\frac{(v-u)/(b-a)}{(d-c)/(b-a)}
=\frac{v-u}{d-c}.
\]

### 7.3. Biến đổi affine giữ dạng đều

Nếu \(X\) đều liên tục trên \([a,b]\), và \(Y=cX+d\), với \(c\ne0\), thì \(Y\) đều trên khoảng có hai đầu mút \(ca+d\), \(cb+d\), sắp lại theo thứ tự tăng.

Một ánh xạ một-một trên tập hữu hạn cũng chuyển phân bố đều thành phân bố đều trên tập ảnh. Nhưng nếu nhiều phần tử bị gộp vào cùng một giá trị, tính đều chỉ được giữ khi các nhóm tiền ảnh có cùng số phần tử.

### 7.4. Biến đổi phi tuyến có thể phá tính đều

Nếu \(U\) đều trên \([0,1]\), đặt \(Y=U^2\). Với \(0\le y\le1\):

\[
P(Y\le y)=P(U\le\sqrt y)=\sqrt y.
\]

CDF này khác \(y\), nên \(Y\) không đều trên \([0,1]\). Cùng miền giá trị không có nghĩa là cùng phân bố.

## 8. Đều không đồng nghĩa độc lập

Hai biến có thể cùng đều nhưng phụ thuộc hoàn toàn. Ví dụ:

\[
U\sim\operatorname{Unif}(0,1),\qquad V=1-U.
\]

Cả \(U,V\) đều trên \([0,1]\). Nhưng biết \(U\) là xác định được \(V\), nên chúng không độc lập.

Tương tự, rút hai thẻ không hoàn lại từ một tập thẻ phân biệt: mỗi vị trí có thể có phân bố đều riêng lẻ, nhưng hai kết quả phụ thuộc vì không thể trùng thẻ.

Khi một thuật toán cần nhiều lựa chọn độc lập và đều, phải kiểm tra cả hai yêu cầu:

- Phân bố của từng lựa chọn có đều không?
- Các lựa chọn có độc lập với nhau theo mô hình không?

Cộng các biến đều cũng không tự tạo biến đều. Tổng hai xúc xắc cân bằng là ví dụ: tổng 7 có nhiều cặp tạo ra hơn tổng 2.

## 9. Sinh mẫu: từ đều trên \([0,1)\) đến các mô hình khác

### 9.1. Sinh một giá trị đều liên tục trên khoảng

Với biến lý tưởng \(U\) đều trên \([0,1)\), đặt:

\[
X=a+(b-a)U.
\]

Khi \(a<b\), \(X\) có phân bố đều liên tục trên khoảng từ \(a\) tới \(b\). Cách chọn đóng hay mở hai đầu không đổi phân bố lý tưởng vì xác suất đầu mút bằng 0.

### 9.2. Sinh một chỉ số nguyên

Với số nguyên \(n\ge1\), đặt:

\[
J=\lfloor nU\rfloor.
\]

Khi đó \(J\in\{0,1,\ldots,n-1\}\). Mỗi chỉ số \(j\) ứng với khoảng:

\[
\frac jn\le U<\frac{j+1}{n},
\]

có độ dài \(1/n\), nên:

\[
P(J=j)=\frac1n.
\]

Để sinh số nguyên đều từ \(a\) đến \(b\), gồm cả hai đầu:

\[
X=a+\left\lfloor(b-a+1)U\right\rfloor.
\]

Mô hình dùng \(U<1\) để tránh sinh chỉ số vượt miền ở đầu phải.

### 9.3. Mô hình liên tục và số máy tính

Máy tính chỉ biểu diễn hữu hạn các giá trị trong một kiểu số cố định. Một bộ sinh số thực máy vì thế tạo một phân bố rời rạc trên một lưới giá trị, không phải một mẫu liên tục chính xác theo nghĩa toán học.

Phép \(\lfloor nU\rfloor\) đúng trong mô hình \(U\) liên tục lý tưởng. Với một lưới hữu hạn cụ thể, các ô chỉ số có thể chứa số điểm lưới khác nhau. Muốn bảo đảm chỉ số nguyên đều chính xác, phải xét cả cơ chế sinh hữu hạn được dùng.

## 10. Sai lệch do phép chia dư và cách loại bỏ

Giả sử \(R\) đều trên \(\{0,1,\ldots,9\}\). Ta cần một chỉ số trong \(\{0,1,2,3\}\), và thử dùng:

\[
J=R\bmod4.
\]

Các nhóm tiền ảnh là:

| Chỉ số \(J\) | Giá trị \(R\) dẫn tới nó | Xác suất |
|---:|---|---:|
| 0 | 0, 4, 8 | \(3/10\) |
| 1 | 1, 5, 9 | \(3/10\) |
| 2 | 2, 6 | \(2/10\) |
| 3 | 3, 7 | \(2/10\) |

Đầu vào đều nhưng đầu ra không đều, vì 10 không chia hết cho 4.

### 10.1. Loại bỏ phần dư

Chỉ nhận \(R<8\), bỏ 8 và 9 rồi sinh lại độc lập. Trong tập được nhận, mỗi phần dư có đúng hai tiền ảnh. Khi đó \(R\bmod4\) đều.

Tổng quát, nếu nguồn tạo số nguyên đều trên \(\{0,\ldots,M-1\}\), với \(M\ge n\ge1\), đặt:

\[
L=M-(M\bmod n).
\]

Lặp việc sinh cho tới khi \(R<L\), rồi trả \(R\bmod n\).

```text
function uniformIndex(n):
    // Nguồn tạo độc lập R đều trên {0, ..., M-1}
    // Yêu cầu 1 <= n <= M
    limit = M - (M mod n)

    repeat:
        R = drawBaseInteger()
    until R < limit

    return R mod n
```

Có đúng \(L/n\) giá trị được nhận cho mỗi phần dư, nên đầu ra đều. Phương pháp này minh họa nguyên lý lấy mẫu loại bỏ: hy sinh một số lần sinh để giữ phân bố đúng.

Việc dùng phép chia dư không luôn sai. Nếu \(n\) chia hết \(M\), các nhóm tiền ảnh bằng nhau và không cần loại bỏ.

## 11. Chọn đều theo tham số chưa chắc đều theo đối tượng

Một ví dụ hình học làm rõ ý nghĩa của “đều”. Muốn chọn đều theo diện tích trong đĩa bán kính \(R\), không nên chọn bán kính đều từ 0 đến \(R\) rồi chọn góc đều.

Nếu điểm đều theo diện tích, xác suất nằm trong đĩa nhỏ bán kính \(r\) phải là tỷ lệ diện tích:

\[
P(\text{bán kính}\le r)=\frac{\pi r^2}{\pi R^2}=\frac{r^2}{R^2}.
\]

Chọn bán kính đều lại cho \(r/R\), khác yêu cầu. Với \(r=R/2\), hai giá trị là \(1/4\) và \(1/2\).

Một cách đúng trong mô hình lý tưởng là lấy \(U,V\) độc lập, đều trên \([0,1)\), rồi đặt:

\[
r=R\sqrt U,
\qquad
\theta=2\pi V.
\]

Khi đó CDF bán kính đúng bằng \(r^2/R^2\), và góc được chọn đều độc lập. Ví dụ cho thấy một biểu diễn bằng tọa độ hoặc tham số có thể cần biến đổi xác suất, không chỉ chọn đều mọi tọa độ.

## 12. Cách chọn mô hình và kiểm tra kết quả

Một quy trình rõ ràng gồm:

1. Xác định đối tượng được chọn: phần tử, số nguyên, điểm thời gian hay điểm hình học.
2. Nêu tập hỗ trợ và cơ chế bảo đảm tính đều.
3. Chọn cách đo phù hợp: số phần tử, độ dài hoặc diện tích.
4. Viết hàm khối hoặc mật độ, kiểm tra tổng hoặc tích phân bằng 1.
5. Tính xác suất biến cố bằng số phần tử thuận lợi hoặc độ dài phần giao.
6. Kiểm tra các phép biến đổi có gom các tiền ảnh không đều hay không.

Các phép kiểm tra nhanh:

- Biến rời rạc có \(m\) giá trị đều phải có xác suất điểm \(1/m\).
- Biến đều liên tục phải cho xác suất điểm bằng 0.
- Tăng gấp đôi độ dài một khoảng con nằm trong miền hỗ trợ phải tăng gấp đôi xác suất.
- Đổi đơn vị của biến và ngưỡng tương ứng phải giữ cùng xác suất sự kiện.
- Tổng xác suất các ô trong một phân hoạch phải bằng 1.

Đối chiếu tần suất qua dữ liệu có thể giúp phát hiện sai lệch, nhưng một mẫu hữu hạn trông cân bằng chưa phải chứng minh cơ chế sinh thực sự đều.

## 13. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Đồng nhất chọn ngẫu nhiên với chọn đều | Tính đều cần được bảo đảm bởi mô hình hoặc cơ chế. |
| Dùng \(b-a\) làm số số nguyên từ \(a\) tới \(b\) | Nếu gồm cả hai đầu, số lượng là \(b-a+1\). |
| Gán xác suất điểm bằng \(1/(b-a)\) cho đều liên tục | Đó là mật độ; xác suất mỗi điểm bằng 0. |
| Mật độ lớn hơn 1 thì phân bố sai | Chỉ tổng diện tích phải bằng 1; mật độ có thể lớn. |
| Dùng trung điểm cho mọi tập hữu hạn đều | Trung bình là trung bình cộng các giá trị; tập không cách đều có thể cho kết quả khác. |
| Cùng hai đầu mút thì đều rời rạc và liên tục giống nhau | Cách phân bổ xác suất khác nhau và các moment có thể khác. |
| Biến đổi phi tuyến một biến đều vẫn đều | Cần tính lại CDF hoặc các nhóm tiền ảnh. |
| Hai biến đều thì độc lập | Phân bố biên không quyết định phân bố chung. |
| Lấy số nguyên đều rồi chia dư luôn cho chỉ số đều | Cần các nhóm phần dư có cùng số tiền ảnh hoặc dùng loại bỏ. |
| Chọn tọa độ đều luôn cho điểm đều theo diện tích | Cần xét cách tham số hóa phân bố khối lượng trên miền. |

## 14. Bài tập tự kiểm tra

### Bài 1: Đếm điểm nguyên

Chọn đều một số nguyên từ 3 đến 9, gồm cả hai đầu. Tính xác suất số được chọn ít nhất là 7.

**Gợi ý đối chiếu:** Có bảy giá trị tất cả và ba giá trị thuận lợi \(7,8,9\), nên xác suất \(3/7\).

### Bài 2: Khoảng liên tục

Cho \(X\sim\operatorname{Unif}(2,8)\). Tính \(P(3<X<5)\), trung bình và phương sai.

**Gợi ý đối chiếu:** Xác suất \(2/6=1/3\), trung bình 5, phương sai \(6^2/12=3\).

### Bài 3: Điểm và khoảng

Với \(X\) ở Bài 2, so sánh \(P(X=4)\) với \(P(4\le X\le4{,}1)\).

**Gợi ý đối chiếu:** Xác suất điểm bằng 0; xác suất khoảng bằng \(0{,}1/6=1/60\).

### Bài 4: Tập hữu hạn không cách đều

Chọn đều một giá trị trong \(\{1,2,10\}\). Tính trung bình và xác suất giá trị lớn hơn 5.

**Gợi ý đối chiếu:** Trung bình \(13/3\), xác suất \(1/3\). Không dùng trung điểm \((1+10)/2\) cho kỳ vọng.

### Bài 5: Chia dư

Một nguồn sinh đều các số từ 0 đến 7. Lấy phần dư khi chia cho 3 có tạo phân bố đều không?

**Gợi ý đối chiếu:** Không. Ba nhóm phần dư có lần lượt 3, 3, 2 tiền ảnh. Có thể bỏ 6, 7, rồi chia dư trên các giá trị được nhận từ 0 đến 5.

### Bài 6: Biến đổi phi tuyến

Cho \(U\) đều trên \([0,1]\), \(Y=U^2\). Tính \(P(Y\le1/4)\).

**Gợi ý đối chiếu:** Điều kiện tương đương \(U\le1/2\), nên xác suất bằng \(1/2\), không phải \(1/4\).

## 15. Những điều cần nắm vững

Đều rời rạc chia xác suất bằng nhau cho các phần tử của một tập hữu hạn. Đều liên tục có mật độ không đổi trên một khoảng, nên xác suất tỷ lệ với độ dài và mỗi điểm riêng lẻ có xác suất 0.

Các công thức phải đi kèm đúng mô hình: số nguyên liên tiếp có số lượng \(b-a+1\), còn khoảng liên tục có độ dài \(b-a\). Hai loại có thể cùng trung bình nhưng khác phương sai và khác xác suất ở từng ngưỡng.

Khi sinh mẫu hoặc đổi biểu diễn, cần kiểm tra số tiền ảnh và cách khối xác suất được chuyển qua phép biến đổi. Phân bố đều không tự bảo đảm độc lập, không được giữ qua mọi hàm phi tuyến và không thể suy ra chỉ từ việc một thuật toán sử dụng số ngẫu nhiên ở đầu vào.