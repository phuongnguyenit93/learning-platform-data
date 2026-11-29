# Định lý giá trị trung bình và các giả thiết áp dụng

Một thay đổi hữu hạn của hàm số, từ \(f(a)\) đến \(f(b)\), được đo bằng hệ số góc của đường cát tuyến. Đạo hàm lại mô tả tốc độ thay đổi tại một điểm. Định lý giá trị trung bình nối hai đại lượng này: dưới những giả thiết thích hợp, tốc độ trung bình trên cả khoảng bằng tốc độ tức thời ở ít nhất một điểm bên trong.

Kết quả này là nền tảng để chứng minh tính đơn điệu, so sánh giá trị hàm, chặn sai số do nhiễu đầu vào và phân tích chênh lệch giữa các giá trị liên tiếp. Giá trị của định lý nằm cả ở kết luận lẫn cách kiểm tra giả thiết: liên tục trên khoảng đóng và khả vi trên khoảng mở đóng những vai trò khác nhau.

## 1. Từ tốc độ trung bình đến tốc độ tức thời

Cho hai điểm \(a<b\). Tốc độ thay đổi trung bình của \(f\) trên \([a,b]\) là

\[
m=\frac{f(b)-f(a)}{b-a}.
\]

Đây là hệ số góc của đường thẳng đi qua \((a,f(a))\) và \((b,f(b))\).

Nếu \(f\) có đạo hàm tại \(c\), tốc độ thay đổi tức thời tại đó là

\[
f'(c)=\lim_{h\to0}\frac{f(c+h)-f(c)}{h}.
\]

Định lý giá trị trung bình khẳng định, với điều kiện phù hợp, tồn tại \(c\in(a,b)\) sao cho

\[
f'(c)=m.
\]

Về hình học, có một tiếp tuyến song song với cát tuyến nối hai đầu mút. Về đại số,

\[
f(b)-f(a)=f'(c)(b-a).
\]

Cách viết sau thường thuận tiện hơn khi cần biến một thông tin về đạo hàm thành chặn cho độ thay đổi của hàm.

Nếu \(f(t)\) mô tả một vị trí theo thời gian, kết luận nói rằng có thời điểm vận tốc tức thời bằng vận tốc trung bình. Điều này cần đường đi liên tục và vận tốc tồn tại tại mọi thời điểm bên trong khoảng đang xét.

## 2. Phát biểu chính xác của định lý Lagrange

Cho hàm \(f:[a,b]\to\mathbb R\), trong đó \(a<b\) là hai số thực hữu hạn. Giả sử:

1. \(f\) liên tục trên \([a,b]\).
2. \(f\) khả vi tại mọi điểm của \((a,b)\).

Khi đó tồn tại ít nhất một điểm \(c\in(a,b)\) sao cho

\[
\boxed{f'(c)=\frac{f(b)-f(a)}{b-a}.}
\]

Đây là định lý giá trị trung bình Lagrange, thường được gọi ngắn là định lý giá trị trung bình hoặc MVT.

Mỗi phần trong phát biểu đều cần được đọc đúng:

| Thành phần | Yêu cầu |
|---|---|
| \(a<b\) | Khoảng có độ dài dương, mẫu \(b-a\) khác không |
| Liên tục trên \([a,b]\) | Kể cả liên tục phải tại \(a\), liên tục trái tại \(b\) |
| Khả vi trên \((a,b)\) | Đạo hàm hữu hạn tồn tại tại mọi điểm bên trong |
| \(c\in(a,b)\) | Điểm được bảo đảm nằm nghiêm ngặt giữa hai đầu |
| Tồn tại \(c\) | Không mặc nhiên duy nhất hoặc biết trước vị trí |

Không cần đạo hàm tồn tại tại hai đầu mút. Cũng không cần \(f'\) liên tục trên khoảng. Khả vi bên trong tự kéo theo liên tục bên trong; phần liên tục ở hai đầu mút vẫn là giả thiết cần được kiểm tra riêng.

## 3. Định lý Rolle: trường hợp hai đầu có cùng giá trị

Định lý Rolle phát biểu: nếu \(f\) liên tục trên \([a,b]\), khả vi trên \((a,b)\), và

\[
f(a)=f(b),
\]

thì tồn tại \(c\in(a,b)\) sao cho

\[
\boxed{f'(c)=0.}
\]

Về hình học, có ít nhất một tiếp tuyến nằm ngang bên trong khoảng.

### Vì sao Rolle đúng?

Do liên tục trên khoảng đóng, hàm đạt giá trị lớn nhất và nhỏ nhất. Có hai trường hợp.

Nếu hàm hằng, đạo hàm bằng không tại mọi điểm bên trong.

Nếu hàm không hằng mà hai đầu mút có cùng giá trị, phải có một giá trị bên trong lớn hơn hoặc nhỏ hơn giá trị chung đó. Vì thế, ít nhất một trong hai cực trị toàn cục được đạt tại điểm bên trong. Theo tính chất Fermat, tại một cực trị trong mà hàm có đạo hàm, đạo hàm bằng không.

Tính chất Fermat có thể hiểu từ các thương sai phân: ở một cực đại trong, thương sai phân phía phải không dương, còn phía trái không âm. Nếu cả hai phía hội tụ đến cùng một đạo hàm, đạo hàm ấy phải bằng không. Cực tiểu được xét tương tự.

Như vậy, tính liên tục giúp có điểm đạt cực trị; khả vi ở điểm cực trị bên trong giúp suy ra đạo hàm bằng không.

### Ví dụ

Với \(f(x)=x^2-1\) trên \([-1,1]\), hai giá trị đầu mút đều bằng không. Hàm liên tục và khả vi, nên Rolle áp dụng. Giải \(f'(c)=2c=0\) cho \(c=0\), đúng là điểm bên trong.

## 4. Chứng minh định lý giá trị trung bình bằng cách trừ đường cát tuyến

Đặt

\[
m=\frac{f(b)-f(a)}{b-a}
\]

và xây dựng hàm phụ

\[
g(x)=f(x)-\bigl(f(a)+m(x-a)\bigr).
\]

Biểu thức trong ngoặc là phương trình đường cát tuyến. Ta có

\[
g(a)=0,
\qquad
g(b)=f(b)-f(a)-m(b-a)=0.
\]

Do các giả thiết của \(f\), hàm \(g\) liên tục trên \([a,b]\) và khả vi trên \((a,b)\). Theo Rolle, tồn tại \(c\in(a,b)\) sao cho

\[
g'(c)=0.
\]

Mặt khác,

\[
g'(x)=f'(x)-m.
\]

Do đó \(f'(c)-m=0\), chính là kết luận cần chứng minh.

```mermaid
flowchart TD
    A["f liên tục trên đoạn, khả vi bên trong"] --> B["Trừ đường cát tuyến để được g"]
    B --> C["g có hai giá trị đầu mút bằng nhau"]
    C --> D["Áp dụng Rolle: g′(c) = 0"]
    D --> E["f′(c) bằng hệ số góc cát tuyến"]
```

Cách chứng minh cho thấy việc trừ một hàm tuyến tính là một kỹ thuật hữu ích: đưa bài toán có hai đầu khác giá trị về bài toán có hai đầu bằng nhau.

## 5. Ví dụ áp dụng và cách tìm điểm c

### 5.1. Một điểm thỏa mãn

Cho \(f(x)=x^2\) trên \([1,3]\). Hàm đa thức nên thỏa cả hai giả thiết. Hệ số góc cát tuyến là

\[
\frac{f(3)-f(1)}{3-1}=\frac{9-1}{2}=4.
\]

Vì \(f'(x)=2x\), phương trình \(2c=4\) cho \(c=2\in(1,3)\).

### 5.2. Có thể có nhiều điểm thỏa mãn

Cho \(f(x)=x^3\) trên \([-1,1]\). Hệ số góc là

\[
\frac{1-(-1)}{1-(-1)}=1.
\]

Điều kiện \(f'(c)=1\) trở thành \(3c^2=1\), nên có hai điểm

\[
c=\pm\frac1{\sqrt3}.
\]

Cả hai thuộc \((-1,1)\). Định lý không bảo đảm tính duy nhất.

### 5.3. Không cần khả vi tại đầu mút

Cho \(f(x)=\sqrt{x}\) trên \([0,1]\). Hàm liên tục trên đoạn và khả vi tại mọi \(x\in(0,1)\), dù không có đạo hàm hữu hạn bên phải tại \(0\).

Hệ số góc cát tuyến bằng \(1\). Giải

\[
\frac1{2\sqrt{c}}=1
\]

cho \(c=1/4\). MVT áp dụng đầy đủ vì không yêu cầu khả vi tại đầu mút.

Định lý cho phép kết luận tồn tại ngay cả khi phương trình xác định \(c\) khó giải tường minh. Trong nhiều chứng minh, không cần tìm chính xác điểm đó.

## 6. Thiếu tính liên tục ở đầu mút có thể làm kết luận sai

Xét hàm trên \([0,1]\):

\[
f(x)=
\begin{cases}
1,&x=0,\\
x,&0<x\le1.
\end{cases}
\]

Hàm có đạo hàm \(f'(x)=1\) tại mọi \(x\in(0,1)\). Tuy nhiên, không liên tục tại \(0\), vì giới hạn phải bằng \(0\) còn \(f(0)=1\).

Hai giá trị đầu mút đều bằng \(1\), nên hệ số góc cát tuyến bằng

\[
\frac{f(1)-f(0)}{1-0}=0.
\]

Không có \(c\in(0,1)\) nào thỏa \(f'(c)=0\). Chỉ biết khả vi bên trong chưa đủ; phải kiểm tra cả hai đầu mút.

Đặc biệt, phát biểu “khả vi kéo theo liên tục” chỉ áp dụng tại những điểm mà ta đã biết khả vi. Nó không tự thêm tính liên tục tại đầu mút chưa được xét.

## 7. Thiếu khả vi tại một điểm bên trong cũng có thể làm kết luận sai

Xét \(f(x)=|x|\) trên \([-1,1]\). Hàm liên tục trên cả khoảng và có hai giá trị đầu mút bằng \(1\). Hệ số góc cát tuyến bằng không.

Nhưng

\[
f'(x)=
\begin{cases}
-1,&x<0,\\
1,&x>0,
\end{cases}
\]

và không có đạo hàm tại \(0\). Không có điểm khả vi nào trong khoảng mà đạo hàm bằng không.

Một điểm không khả vi duy nhất đã đủ làm giả thiết của định lý không được thỏa mãn. Không thể thay yêu cầu “khả vi tại mọi điểm bên trong” bằng “khả vi ở hầu hết các điểm” trong phát biểu MVT thông thường.

Nếu một giả thiết chưa được thỏa mãn, kết luận đúng là **không thể viện dẫn định lý này**. Điều đó không có nghĩa kết luận tồn tại điểm \(c\) nhất thiết sai cho mọi hàm ngoài giả thiết; nó chỉ không còn được bảo đảm chung.

## 8. Đạo hàm không cần liên tục

Xét

\[
f(x)=
\begin{cases}
x^2\sin(1/x),&x\ne0,\\
0,&x=0.
\end{cases}
\]

Tại \(0\), thương sai phân là

\[
\frac{f(h)-f(0)}h=h\sin(1/h),
\]

có trị tuyệt đối không vượt quá \(|h|\), nên \(f'(0)=0\).

Với \(x\ne0\),

\[
f'(x)=2x\sin(1/x)-\cos(1/x).
\]

Đạo hàm này dao động khi \(x\to0\), không liên tục tại \(0\). Chẳng hạn, theo các dãy làm \(\cos(1/x)\) lần lượt bằng \(1\) và \(-1\), giá trị đạo hàm tiến đến \(-1\) và \(1\).

Tuy vậy, \(f\) khả vi trên toàn trục số, do đó liên tục. Trên bất kỳ khoảng hữu hạn \([a,b]\), các giả thiết của MVT vẫn thỏa mãn.

Yêu cầu \(f'\) liên tục là một điều kiện mạnh hơn mức cần thiết. Nó có thể hữu ích trong những bài toán khác, nhưng không thuộc giả thiết của định lý giá trị trung bình Lagrange.

## 9. Hệ quả: dấu đạo hàm và tính đơn điệu

Giả sử \(f\) liên tục trên một khoảng đóng và khả vi bên trong. Với hai điểm bất kỳ \(x<y\) của khoảng, áp dụng MVT trên \([x,y]\):

\[
f(y)-f(x)=f'(c)(y-x)
\]

với một \(c\in(x,y)\). Vì \(y-x>0\), dấu của độ thay đổi được kiểm soát bởi dấu đạo hàm.

- Nếu \(f'(t)\ge0\) tại mọi điểm bên trong, \(f\) không giảm.
- Nếu \(f'(t)\le0\) tại mọi điểm bên trong, \(f\) không tăng.
- Nếu \(f'(t)>0\) tại mọi điểm bên trong, \(f\) tăng nghiêm ngặt.
- Nếu \(f'(t)<0\) tại mọi điểm bên trong, \(f\) giảm nghiêm ngặt.
- Nếu \(f'(t)=0\) tại mọi điểm bên trong, \(f\) hằng trên khoảng.

Đây là các phát biểu về cả khoảng, không phải kết luận từ dấu đạo hàm tại chỉ một điểm.

Điều kiện \(f'>0\) ở mọi điểm là đủ để tăng nghiêm ngặt, nhưng không cần thiết. Hàm \(f(x)=x^3\) tăng nghiêm ngặt trên \(\mathbb R\), dù \(f'(0)=0\).

Nếu \(f'=g'\) trên một khoảng, áp dụng kết quả cho \(f-g\) cho thấy hai hàm khác nhau một hằng số trên khoảng đó. Đây là nền tảng cho tính không duy nhất theo hằng số của nguyên hàm.

### Vì sao miền phải là một khoảng?

Một hàm có đạo hàm bằng không trên từng phần của miền rời rạc không nhất thiết hằng trên toàn miền. Ví dụ,

\[
h(x)=
\begin{cases}
0,&x<0,\\
1,&x>0
\end{cases}
\]

trên \(\mathbb R\setminus\{0\}\) có đạo hàm bằng không ở mọi điểm thuộc miền, nhưng không hằng trên toàn miền. Không thể áp dụng MVT qua một khoảng chứa \(0\), vì hàm không được xác định ở đó.

## 10. Hệ quả: chặn độ thay đổi bằng chặn đạo hàm

Nếu

\[
m\le f'(t)\le M
\]

trên phần trong của khoảng, thì với \(x<y\),

\[
\boxed{m(y-x)\le f(y)-f(x)\le M(y-x).}
\]

Đặc biệt, nếu \(|f'(t)|\le L\), thì

\[
\boxed{|f(y)-f(x)|\le L|y-x|.}
\]

Hàm có tính Lipschitz với hằng số \(L\) trên khoảng. Công thức biến một chặn về tốc độ thay đổi tức thời thành một bảo đảm về sai lệch hữu hạn.

### Ví dụ: sai số đầu vào của hàm sin

Vì \(|(\sin t)'|=|\cos t|\le1\), ta có với mọi số thực \(x,y\),

\[
|\sin y-\sin x|\le|y-x|.
\]

Nếu đầu vào theo đơn vị radian sai không quá \(10^{-3}\), đầu ra hàm sin sai không quá \(10^{-3}\), trong mô hình tính toán giá trị hàm chính xác. Sai số tính toán của máy, nếu có, là một nguồn khác cần được cộng vào phân tích phù hợp.

### Ví dụ: hàm bình phương trên miền bị chặn

Với \(f(x)=x^2\) trên \([-R,R]\), \(R>0\), ta có \(|f'(x)|=2|x|\le2R\), nên

\[
|y^2-x^2|\le2R|y-x|.
\]

Không có một hằng số \(L\) hữu hạn dùng được cho hàm bình phương trên toàn \(\mathbb R\). Vì vậy, miền đầu vào là một phần của bảo đảm sai số, không phải chi tiết có thể bỏ qua.

## 11. Chặn dưới của đạo hàm và độ nhạy của bài toán ngược

Giả sử \(f'(t)\ge m>0\) trên phần trong của khoảng. MVT cho

\[
f(y)-f(x)\ge m(y-x)\quad\text{khi }x<y.
\]

Do đó,

\[
\boxed{|f(y)-f(x)|\ge m|y-x|.}
\]

Hàm tăng nghiêm ngặt, nên mỗi mức đầu ra có nhiều nhất một đầu vào. Trên tập giá trị của hàm, ánh xạ ngược có chặn

\[
|y-x|\le\frac1m|f(y)-f(x)|.
\]

Chặn dưới \(m\) đo mức độ hàm tránh bị quá phẳng. Nếu \(m\) rất nhỏ, một sai lệch đầu ra có thể tương ứng với sai lệch đầu vào lớn hơn.

### Chặn sai số nghiệm từ phần dư

Giả sử \(r\) là nghiệm của \(f(r)=0\), và cả \(x,r\) nằm trong khoảng có chặn đạo hàm ở trên. Khi đó,

\[
\boxed{|x-r|\le\frac{|f(x)|}{m}.}
\]

Đây là một cách chuyển phần dư của phương trình thành sai số vị trí, với giả thiết định lượng rõ ràng.

Ví dụ, \(f(x)=x^3+x-1\) liên tục trên \([0,1]\), đổi dấu ở hai đầu và có

\[
f'(x)=3x^2+1\ge1.
\]

Phương trình có đúng một nghiệm \(r\in(0,1)\). Với \(x=0.68\),

\[
f(0.68)=-0.005568,
\]

nên

\[
|0.68-r|\le0.005568.
\]

Nếu chỉ biết \(f(x)\) nhỏ mà không có chặn dưới thích hợp của đạo hàm, không thể mặc nhiên kết luận sai số vị trí có cùng độ lớn.

## 12. Dùng MVT để chứng minh bất đẳng thức

Xét \(f(t)=\ln(1+t)\) trên \([0,x]\), với \(x>0\). Hàm liên tục trên đoạn và khả vi bên trong. MVT cho một \(c\in(0,x)\) sao cho

\[
\ln(1+x)-\ln1=\frac{x}{1+c}.
\]

Vì \(1<1+c<1+x\), ta suy ra

\[
\frac{x}{1+x}<\ln(1+x)<x.
\]

Nếu thêm \(x=0\), hai vế bằng nhau, nên có thể viết chung

\[
\boxed{\frac{x}{1+x}\le\ln(1+x)\le x,\qquad x\ge0.}
\]

Một ví dụ khác là \(f(t)=e^t\). Với \(x>0\), tồn tại \(c\in(0,x)\) sao cho

\[
e^x-1=xe^c.
\]

Từ \(1<e^c<e^x\), suy ra

\[
x<e^x-1<xe^x.
\]

Các lập luận này không cần tìm được chính xác \(c\). Chỉ cần biết \(c\) nằm trong khoảng để chặn \(f'(c)\).

## 13. Liên hệ với sai phân và phân tích các đại lượng rời rạc

Khi dữ liệu chỉ được xét tại các số nguyên, chênh lệch

\[
f(n+1)-f(n)
\]

là một sai phân. Nếu có một hàm mở rộng khả vi phù hợp, MVT cho

\[
f(n+1)-f(n)=f'(c_n),
\qquad c_n\in(n,n+1).
\]

Điểm \(c_n\) phụ thuộc vào khoảng đang xét; không có một điểm cố định chung cho mọi \(n\).

Ví dụ, lấy \(f(x)=x\ln x\) trên \([n,n+1]\), với số nguyên \(n\ge1\). Vì

\[
f'(x)=1+\ln x,
\]

và logarit tăng, ta có

\[
1+\ln n
\le(n+1)\ln(n+1)-n\ln n
\le1+\ln(n+1).
\]

Như vậy, độ tăng khi thêm một đơn vị đầu vào được chặn bởi các đại lượng cỡ \(\ln n\). Đây là một cách dùng giải tích để hỗ trợ lập luận về tăng trưởng của mô hình chi phí rời rạc.

MVT nói rằng thương sai phân bằng đạo hàm ở **một điểm bên trong chưa biết**. Nó không nói thương sai phân bằng đạo hàm tại đầu trái, đầu phải hoặc trung điểm. Nếu cần đánh giá độ chính xác của một công thức sai phân tại một điểm cụ thể, phải có thêm thông tin về sự thay đổi của đạo hàm.

Ví dụ, với \(f(x)=x^3\) trên \([0,1]\), thương sai phân bằng \(1\), nhưng đạo hàm tại trung điểm bằng \(3/4\). Điểm MVT là \(1/\sqrt3\), không phải \(1/2\).

## 14. Dạng Cauchy và điều kiện khi dùng tỷ số

Một mở rộng hữu ích xét đồng thời hai hàm \(f,g\). Nếu cả hai liên tục trên \([a,b]\) và khả vi trên \((a,b)\), thì tồn tại \(c\in(a,b)\) sao cho

\[
\boxed{
(f(b)-f(a))g'(c)
=(g(b)-g(a))f'(c).}
\]

Đây là định lý giá trị trung bình Cauchy. Khi \(g(x)=x\), nó trở về dạng Lagrange.

Có thể chứng minh bằng Rolle với hàm phụ

\[
h(x)=(f(b)-f(a))g(x)-(g(b)-g(a))f(x).
\]

Hai giá trị \(h(a),h(b)\) bằng nhau, nên có \(h'(c)=0\), cho công thức trên.

Dạng tích không cần chia. Nếu muốn viết

\[
\frac{f(b)-f(a)}{g(b)-g(a)}
=\frac{f'(c)}{g'(c)},
\]

phải bảo đảm các mẫu số khác không. Một điều kiện đủ thuận tiện là \(g'(x)\ne0\) tại mọi điểm trong \((a,b)\). Khi đó, Rolle cũng bảo đảm \(g(b)\ne g(a)\).

Không được biến một đẳng thức dạng tích thành tỷ số khi chưa kiểm tra mẫu số. Đây là ví dụ cho việc một phép biến đổi đại số có thể tạo thêm giả thiết so với phát biểu định lý ban đầu.

## 15. Quy trình áp dụng có thể kiểm tra được

Khi muốn dùng định lý giá trị trung bình, có thể thực hiện theo thứ tự sau:

1. **Xác định hàm và khoảng.** Ghi rõ \(a<b\), miền xác định và công thức ở các điểm ghép nếu có.
2. **Kiểm tra liên tục trên cả \([a,b]\).** Chú ý hai đầu mút, mẫu số bằng không và cách gán giá trị riêng.
3. **Kiểm tra khả vi trên toàn \((a,b)\).** Chú ý góc nhọn, điểm ghép và những điểm đạo hàm không tồn tại hữu hạn.
4. **Viết kết luận tồn tại.** Ghi \(c\in(a,b)\) cùng phương trình đúng của đạo hàm.
5. **Dùng vị trí của \(c\).** Giải phương trình để tìm \(c\), hoặc chặn \(f'(c)\) bằng các thông tin có trên khoảng.
6. **Chỉ kết luận trong phạm vi đã chứng minh.** Tồn tại không kéo theo duy nhất; chặn trên một đoạn không tự mở rộng ra toàn miền.

Với hàm nhiều nhánh, việc từng nhánh là đa thức chỉ giải quyết phần bên trong từng nhánh. Điểm nối vẫn cần được kiểm tra riêng cả về liên tục và đạo hàm.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Chỉ cần hàm liên tục | Còn cần khả vi tại mọi điểm bên trong |
| Chỉ cần khả vi ở bên trong | Còn cần liên tục tại hai đầu mút |
| Đạo hàm phải tồn tại ở \(a,b\) | MVT chỉ yêu cầu khả vi trên \((a,b)\) |
| Đạo hàm phải liên tục | Đạo hàm chỉ cần tồn tại hữu hạn ở mọi điểm bên trong |
| Điểm \(c\) là trung điểm | Định lý chỉ cho biết \(a<c<b\) |
| Có đúng một điểm \(c\) | Có thể có nhiều điểm hoặc vô số điểm |
| Không thỏa giả thiết nghĩa là kết luận chắc chắn sai | Chỉ có thể nói định lý không bảo đảm kết luận |
| \(f'(c)=0\) tại một điểm thì hàm hằng | Phải có đạo hàm bằng không trên cả khoảng mới suy ra hằng bằng MVT |
| Đạo hàm dương tại một điểm thì hàm tăng trên toàn đoạn | Kết luận toàn đoạn cần kiểm soát đạo hàm trên toàn phần trong |
| Hàm tăng nghiêm ngặt thì đạo hàm phải dương mọi nơi | \(x^3\) tăng nghiêm ngặt nhưng đạo hàm bằng không tại \(0\) |
| Phần dư nhỏ luôn cho sai số nghiệm nhỏ tương đương | Cần một chặn dưới phù hợp cho độ lớn tốc độ thay đổi |
| Có thể chia tự do trong dạng Cauchy | Mỗi mẫu số phải được kiểm tra khác không |

## 17. Bài tập tự kiểm tra

### Bài 1: Một áp dụng trực tiếp

Áp dụng MVT cho \(f(x)=x^2+2x\) trên \([0,2]\). Tìm tất cả điểm \(c\) thỏa kết luận.

**Lời giải:** Hàm đa thức nên liên tục và khả vi. Hệ số góc là \((8-0)/2=4\). Vì \(f'(c)=2c+2\), suy ra \(c=1\), thuộc \((0,2)\).

### Bài 2: Kiểm tra giả thiết trước khi tính

Có thể áp dụng MVT cho \(f(x)=1/x\) trên \([-1,1]\) không?

**Lời giải:** Không. Hàm không được xác định tại \(0\), nên không liên tục trên cả đoạn và không khả vi tại mọi điểm bên trong. Hai giá trị đầu mút vẫn tính được không có nghĩa các giả thiết đã đủ.

### Bài 3: Đầu mút không có đạo hàm hữu hạn

Có thể áp dụng MVT cho \(f(x)=\sqrt{x}\) trên \([0,4]\) không? Nếu có, tìm \(c\).

**Lời giải:** Có. Hàm liên tục trên đoạn, khả vi trên \((0,4)\). Hệ số góc là \((2-0)/4=1/2\). Giải \(1/(2\sqrt c)=1/2\) cho \(c=1\). Không cần khả vi tại \(0\).

### Bài 4: Chặn thay đổi bằng đạo hàm

Giả sử \(f\) liên tục trên \([1,5]\), khả vi bên trong và \(|f'(x)|\le3\). Hãy chặn \(|f(4.2)-f(4)|\).

**Lời giải:** Áp dụng MVT trên \([4,4.2]\), được

\[
|f(4.2)-f(4)|\le3\cdot0.2=0.6.
\]

### Bài 5: Đạo hàm bằng không trên miền không liên thông

Một hàm có đạo hàm bằng không tại mọi điểm của \((-2,-1)\cup(1,2)\). Có thể kết luận nó nhận một giá trị hằng chung trên toàn miền không?

**Lời giải:** Không. Nó phải hằng trên từng khoảng riêng, nhưng hai hằng số có thể khác nhau. Không có một khoảng nằm trọn trong miền nối một điểm âm với một điểm dương để áp dụng MVT.

### Bài 6: Sai số nghiệm từ phần dư

Biết \(f(r)=0\), \(f'(x)\ge2\) trên khoảng chứa \(r\) và một giá trị gần đúng \(x_0\), với các giả thiết liên tục, khả vi phù hợp. Nếu \(|f(x_0)|\le10^{-3}\), hãy chặn sai số vị trí.

**Lời giải:**

\[
|x_0-r|\le\frac{|f(x_0)|}{2}\le5\cdot10^{-4}.
\]

### Bài 7: Không cần đạo hàm liên tục

Một hàm liên tục trên \([a,b]\), có đạo hàm hữu hạn tại mọi điểm của \((a,b)\), nhưng đạo hàm gián đoạn ở một điểm bên trong. MVT có còn áp dụng không?

**Lời giải:** Có. Các giả thiết của MVT không yêu cầu đạo hàm liên tục. Điều cần phân biệt là đạo hàm gián đoạn với đạo hàm không tồn tại; trường hợp thứ hai có thể làm mất giả thiết khả vi.

## 18. Những điểm cần ghi nhớ

Định lý giá trị trung bình nối độ thay đổi hữu hạn của hàm với đạo hàm ở một điểm bên trong. Hai giả thiết chính là liên tục trên \([a,b]\) và khả vi trên \((a,b)\); không cần đạo hàm ở hai đầu mút hay tính liên tục của đạo hàm.

Rolle cung cấp trường hợp hai đầu có cùng giá trị. Bằng cách trừ đường cát tuyến, ta đưa về Rolle và thu được công thức \(f(b)-f(a)=f'(c)(b-a)\).

Khi dùng định lý, điều hữu ích thường là biết \(c\) nằm trong một khoảng có thể kiểm soát đạo hàm. Từ đó suy ra đơn điệu, chặn sai lệch, bất đẳng thức và độ chính xác của nghiệm gần đúng, với các giả thiết được giữ rõ ràng trong từng kết luận.