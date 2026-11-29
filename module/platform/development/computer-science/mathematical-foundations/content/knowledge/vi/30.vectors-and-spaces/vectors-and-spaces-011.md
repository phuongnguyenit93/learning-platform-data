# Chuẩn vectơ, khoảng cách và các chuẩn thường gặp

Một vectơ có nhiều tọa độ, nhưng nhiều bài toán cần một con số mô tả độ lớn của nó. Ta cũng cần đo hai vectơ khác nhau đến mức nào, chẳng hạn sai số giữa dự đoán và dữ liệu thật, độ thay đổi của một bước cập nhật hoặc khoảng cách giữa hai bản ghi đặc trưng. **Chuẩn vectơ** cung cấp một cách đo độ lớn có các quy tắc đại số rõ ràng; từ đó có thể xây dựng khoảng cách.

Không có một lựa chọn đo lường phù hợp cho mọi bài toán. Chuẩn \(L_1\), \(L_2\) và \(L_\infty\) nhấn mạnh những khía cạnh khác nhau của cùng một vectơ. Bài học giải thích định nghĩa, chứng minh các tính chất nền tảng và chỉ ra ảnh hưởng của lựa chọn chuẩn đến mô hình và chương trình.

## 1. Vì sao cần đo độ lớn của một vectơ?

Xét vectơ:

\[
x=(3,-4).
\]

Có ít nhất ba cách tự nhiên để gộp hai tọa độ thành một độ lớn:

\[
|3|+|-4|=7,
\]

\[
\sqrt{3^2+(-4)^2}=5,
\]

\[
\max(|3|,|-4|)=4.
\]

Ba kết quả không mâu thuẫn: chúng trả lời các câu hỏi khác nhau. Tổng độ lớn của các thành phần là 7; độ dài Euclid là 5; độ lớn thành phần lớn nhất là 4.

Nếu các tọa độ là sai số của nhiều phép đo, có thể quan tâm tổng sai số tuyệt đối, mức sai số theo bình phương hoặc sai số tệ nhất trên một tọa độ. Cần chọn cách đo dựa trên ý nghĩa đó thay vì mặc nhiên coi mọi khái niệm độ lớn đều là độ dài Euclid.

## 2. Định nghĩa chuẩn vectơ

Trên một không gian vectơ thực \(V\), một chuẩn là một hàm:

\[
\|\cdot\|:V\longrightarrow[0,\infty)
\]

thỏa ba tiên đề với mọi \(x,y\in V\), \(\alpha\in\mathbb R\).

### Xác định dương

\[
\|x\|\ge0,\qquad\|x\|=0\iff x=0.
\]

Chỉ vectơ không có độ lớn bằng 0.

### Thuần nhất tuyệt đối

\[
\|\alpha x\|=|\alpha|\|x\|.
\]

Nhân vectơ với một hệ số làm độ lớn tăng theo giá trị tuyệt đối của hệ số. Dấu âm đảo hướng nhưng không tạo độ lớn âm.

### Bất đẳng thức tam giác

\[
\|x+y\|\le\|x\|+\|y\|.
\]

Độ lớn của tổng không vượt quá tổng các độ lớn. Các thành phần có thể hỗ trợ nhau hoặc triệt tiêu nhau, nên không được thay dấu \(\le\) bằng dấu bằng nói chung.

Ba tiên đề là điều kiện toán học, không phải mọi công thức cho một số không âm đều là chuẩn. Để kiểm tra một công thức là chuẩn, phải xét mọi vectơ và mọi vô hướng; một phản ví dụ vi phạm bất kỳ tiên đề nào đã đủ bác bỏ.

## 3. Chuẩn \(L_1\): tổng các giá trị tuyệt đối

Với \(x=(x_1,\ldots,x_n)\in\mathbb R^n\), định nghĩa:

\[
\boxed{\|x\|_1=\sum_{i=1}^n|x_i|.}
\]

Với \(x=(3,-4)\), ta có \(\|x\|_1=7\).

Đây là một chuẩn vì:

- Tổng các giá trị tuyệt đối không âm, và chỉ bằng 0 khi mọi tọa độ bằng 0.
- \(|\alpha x_i|=|\alpha||x_i|\), nên hệ số có thể được đưa ra ngoài tổng.
- Bất đẳng thức \(|x_i+y_i|\le|x_i|+|y_i|\) đúng ở từng tọa độ; cộng lại cho bất đẳng thức tam giác.

Nếu các tọa độ là các lượng thay đổi, \(L_1\) đo tổng độ lớn thay đổi. Trong hình học trên lưới hai chiều, khoảng cách sinh bởi \(L_1\) còn gọi là khoảng cách Manhattan: số bước ngang và dọc cần đi khi không được đi chéo.

Tên gọi đó là một diễn giải hình học trong điều kiện di chuyển cụ thể. Với dữ liệu đặc trưng bất kỳ, \(L_1\) vẫn được định nghĩa bằng công thức, không cần có đường phố hay lưới.

## 4. Chuẩn \(L_2\): độ dài Euclid

Chuẩn Euclid là:

\[
\boxed{\|x\|_2=\sqrt{\sum_{i=1}^n x_i^2}.}
\]

Trong hai hoặc ba chiều với hệ trục vuông góc cùng thang đo, đây là công thức độ dài quen thuộc từ định lý Pythagore. Với \((3,-4)\):

\[
\|x\|_2=\sqrt{9+16}=5.
\]

Tính xác định dương và thuần nhất tuyệt đối đi trực tiếp từ bình phương và căn bậc hai. Bất đẳng thức tam giác cần thêm một lập luận.

Định nghĩa tích vô hướng Euclid:

\[
x\cdot y=\sum_i x_i y_i.
\]

Bất đẳng thức Cauchy–Schwarz cho:

\[
|x\cdot y|\le\|x\|_2\|y\|_2.
\]

Một cách chứng minh khi \(y\ne0\) là dùng tính không âm của:

\[
\left\|x-\frac{x\cdot y}{\|y\|_2^2}y\right\|_2^2
=\|x\|_2^2-\frac{(x\cdot y)^2}{\|y\|_2^2}
\ge0.
\]

Sắp xếp lại cho Cauchy–Schwarz; trường hợp \(y=0\) hiển nhiên. Từ đó:

\[
\begin{aligned}
\|x+y\|_2^2
&=\|x\|_2^2+2x\cdot y+\|y\|_2^2\\
&\le\|x\|_2^2+2\|x\|_2\|y\|_2+\|y\|_2^2\\
&=(\|x\|_2+\|y\|_2)^2.
\end{aligned}
\]

Lấy căn hai vế chứng minh bất đẳng thức tam giác. Vì vậy \(L_2\) đáp ứng đầy đủ định nghĩa chuẩn, không chỉ là một công thức độ dài trong hình vẽ.

## 5. Chuẩn \(L_\infty\): tọa độ lớn nhất

Chuẩn cực đại là:

\[
\boxed{\|x\|_\infty=\max_{1\le i\le n}|x_i|.}
\]

Với \((3,-4)\), ta có \(\|x\|_\infty=4\).

Chuẩn này phù hợp khi cần khống chế mọi tọa độ cùng lúc:

\[
\|x\|_\infty\le\varepsilon
\iff |x_i|\le\varepsilon\text{ với mọi }i.
\]

Tính không âm, xác định dương và thuần nhất đều rõ từ phép lấy cực đại. Với bất đẳng thức tam giác, ở mỗi tọa độ:

\[
|x_i+y_i|
\le|x_i|+|y_i|
\le\|x\|_\infty+\|y\|_\infty.
\]

Lấy cực đại theo \(i\) cho:

\[
\|x+y\|_\infty\le\|x\|_\infty+\|y\|_\infty.
\]

Một tọa độ rất lớn có thể quyết định hoàn toàn \(L_\infty\); các tọa độ còn lại không làm thay đổi kết quả nếu vẫn nhỏ hơn cực đại. Nó đo trường hợp tệ nhất theo tọa độ, thay vì tổng đóng góp.

## 6. Họ chuẩn \(L_p\)

Với \(1\le p<\infty\), định nghĩa:

\[
\|x\|_p=\left(\sum_{i=1}^n|x_i|^p\right)^{1/p}.
\]

Các trường hợp \(p=1\) và \(p=2\) là hai chuẩn đã xét. Với \(p\ge1\), bất đẳng thức tam giác của biểu thức này được gọi là bất đẳng thức Minkowski.

Khi \(p\) lớn, các tọa độ có trị tuyệt đối lớn đóng vai trò nổi bật hơn. Nếu \(M=\max_i|x_i|\), với \(x\ne0\):

\[
M^p\le\sum_i|x_i|^p\le nM^p.
\]

Lấy căn bậc \(p\):

\[
M\le\|x\|_p\le n^{1/p}M.
\]

Vì \(n^{1/p}\to1\) khi \(p\to\infty\):

\[
\lim_{p\to\infty}\|x\|_p=\|x\|_\infty.
\]

Trường hợp \(x=0\) cũng đúng. Ký hiệu \(\infty\) do đó mô tả một giới hạn có ý nghĩa, không có nghĩa kết quả là vô cực với một vectơ hữu hạn.

Trong không gian tọa độ hữu hạn, cũng thường dùng ký hiệu \(\ell_p\). Bài này dùng \(L_p\) để chỉ các công thức trên vectơ; những không gian hàm hoặc dãy vô hạn cần các điều kiện bổ sung riêng.

## 7. Những công thức gần giống nhưng không phải chuẩn

### Bình phương chuẩn Euclid

Đặt:

\[
f(x)=\sum_i x_i^2=\|x\|_2^2.
\]

Công thức này không âm và chỉ bằng 0 ở vectơ không, nhưng:

\[
f(\alpha x)=\alpha^2f(x),
\]

thay vì \(|\alpha|f(x)\). Vì vậy nó không phải chuẩn. Nó vẫn là một hàm mục tiêu rất hữu ích; việc không là chuẩn chỉ giới hạn những quy tắc có thể áp dụng cho nó.

### Công thức với \(0<p<1\)

Biểu thức \((\sum_i|x_i|^p)^{1/p}\) không thỏa bất đẳng thức tam giác nói chung. Với \(p=1/2\), \(u=(1,0)\), \(v=(0,1)\):

\[
\|u\|_{1/2}=\|v\|_{1/2}=1,
\qquad
\|u+v\|_{1/2}=(1+1)^2=4>2.
\]

Các biểu thức dạng này có thể được nghiên cứu dưới tên gần chuẩn, nhưng không phải chuẩn theo ba tiên đề đã nêu.

### “Chuẩn \(L_0\)” đếm tọa độ khác không

Ký hiệu phổ biến:

\[
\|x\|_0=|\{i:x_i\ne0\}|
\]

đếm số tọa độ khác không. Nó không thuần nhất: với \(x=(1,0)\), cả \(x\) và \(2x\) đều có một tọa độ khác không, trong khi tiên đề sẽ yêu cầu giá trị thứ hai bằng 2. Tên gọi thường dùng không làm nó trở thành một chuẩn thực sự.

### Chỉ quan sát một phần tọa độ

Trên \(\mathbb R^2\), hàm \(g(x_1,x_2)=|x_1|\) bằng 0 tại vectơ khác không \((0,1)\). Nó không là chuẩn trên toàn bộ \(\mathbb R^2\). Đây là ví dụ của một bán chuẩn: có tính thuần nhất và tam giác nhưng không phân biệt được mọi vectơ khác không với vectơ không.

## 8. Từ chuẩn đến khoảng cách

Một chuẩn tạo ra khoảng cách:

\[
\boxed{d(x,y)=\|x-y\|.}
\]

Khoảng cách này thỏa các tiên đề của một metric:

1. \(d(x,y)\ge0\), và bằng 0 khi và chỉ khi \(x=y\).
2. \(d(x,y)=d(y,x)\).
3. \(d(x,z)\le d(x,y)+d(y,z)\).

Tính đối xứng theo sau từ \(y-x=-(x-y)\) và tính thuần nhất tuyệt đối. Bất đẳng thức tam giác theo sau từ:

\[
x-z=(x-y)+(y-z).
\]

Một khoảng cách sinh bởi chuẩn còn bất biến qua phép tịnh tiến:

\[
d(x+a,y+a)=\|(x+a)-(y+a)\|=\|x-y\|.
\]

Khi cùng nhân hai vectơ với vô hướng:

\[
d(\alpha x,\alpha y)=|\alpha|d(x,y).
\]

Không phải mọi metric đều được sinh bởi một chuẩn. Ví dụ, trên \(\mathbb R^n\), số tọa độ khác nhau là một metric Hamming, nhưng không có tính co giãn theo \(|\alpha|\) như trên. Khi \(\alpha\ne0\), nó giữ nguyên số vị trí khác nhau thay vì nhân khoảng cách lên \(|\alpha|\) lần.

## 9. Tính ba khoảng cách trên cùng một cặp vectơ

Cho:

\[
x=(3,-4),\qquad y=(-1,2).
\]

Hiệu là:

\[
x-y=(4,-6).
\]

Do đó:

\[
d_1(x,y)=|4|+|-6|=10,
\]

\[
d_2(x,y)=\sqrt{4^2+(-6)^2}
=\sqrt{52}=2\sqrt{13}\approx7{,}211,
\]

\[
d_\infty(x,y)=\max(4,6)=6.
\]

Ba giá trị cùng hợp lệ dưới ba định nghĩa. Nếu không nêu lựa chọn chuẩn, câu hỏi “khoảng cách giữa hai vectơ là bao nhiêu?” chưa có một đáp án duy nhất trong ngữ cảnh dữ liệu tổng quát.

Cũng cần phân biệt chuẩn với khoảng cách: \(\|x\|\) đo một vectơ so với vectơ không, còn \(\|x-y\|\) đo sự khác biệt giữa hai vectơ. Tọa độ của mỗi vectơ và các tọa độ dùng để so sánh phải tương ứng với nhau.

## 10. Quả cầu đơn vị và hình học của từng chuẩn

Quả cầu đơn vị đóng của một chuẩn là:

\[
B=\{x:\|x\|\le1\}.
\]

Trong \(\mathbb R^2\):

| Chuẩn | Điều kiện thuộc quả cầu đơn vị | Hình dạng |
|---|---|---|
| \(L_1\) | \(|x_1|+|x_2|\le1\) | Hình thoi, đỉnh trên các trục |
| \(L_2\) | \(x_1^2+x_2^2\le1\) | Hình tròn gồm cả miền trong |
| \(L_\infty\) | \(|x_1|\le1,\ |x_2|\le1\) | Hình vuông có cạnh song song các trục |

Quả cầu tâm \(a\), bán kính \(r>0\) là:

\[
B_r(a)=\{x:\|x-a\|\le r\}=a+rB.
\]

Các quả cầu chuẩn đều đối xứng qua gốc khi tâm ở gốc, và là tập lồi. Thật vậy, với \(x,y\in B\), \(0\le t\le1\):

\[
\|tx+(1-t)y\|
\le t\|x\|+(1-t)\|y\|
\le1.
\]

Hình dạng quả cầu quyết định điều gì được coi là “cùng mức sai số” hoặc “cùng ngân sách thay đổi”. Một ràng buộc \(L_1\) cho phép phân phối một tổng ngân sách giữa các tọa độ; ràng buộc \(L_\infty\) đặt cùng một trần lên từng tọa độ; ràng buộc \(L_2\) kiểm soát tổng bình phương.

## 11. Những bất đẳng thức so sánh thường dùng

Với mọi \(x\in\mathbb R^n\):

\[
\boxed{\|x\|_\infty\le\|x\|_2\le\|x\|_1.}
\]

Bất đẳng thức đầu đúng vì tổng bình phương chứa bình phương tọa độ lớn nhất. Bất đẳng thức sau đúng vì:

\[
\left(\sum_i|x_i|\right)^2
=\sum_i x_i^2+2\sum_{i<j}|x_i||x_j|
\ge\sum_i x_i^2.
\]

Ngoài ra:

\[
\|x\|_1\le\sqrt n\|x\|_2,
\qquad
\|x\|_2\le\sqrt n\|x\|_\infty.
\]

Bất đẳng thức thứ nhất dùng Cauchy–Schwarz cho các vectơ \((|x_1|,\ldots,|x_n|)\) và \((1,\ldots,1)\). Bất đẳng thức thứ hai dùng \(x_i^2\le\|x\|_\infty^2\) ở mọi tọa độ.

Tổng quát, nếu \(1\le p\le q\le\infty\):

\[
\|x\|_q\le\|x\|_p
\le n^{1/p-1/q}\|x\|_q,
\]

với quy ước \(1/\infty=0\).

Các hằng số phụ thuộc số chiều. Vectơ \((1,\ldots,1)\) có chuẩn \(L_1\) bằng \(n\), \(L_2\) bằng \(\sqrt n\), \(L_\infty\) bằng 1. Không được bỏ qua các hệ số theo \(n\) khi so sánh dữ liệu nhiều chiều.

## 12. Bất đẳng thức tam giác đảo và sai số độ lớn

Từ bất đẳng thức tam giác:

\[
\|x\|=\|(x-y)+y\|\le\|x-y\|+\|y\|,
\]

suy ra \(\|x\|-\|y\|\le\|x-y\|\). Đổi vai \(x,y\) cho chiều còn lại. Do đó:

\[
\boxed{|\|x\|-\|y\||\le\|x-y\|.}
\]

Đây là bất đẳng thức tam giác đảo. Nếu hai vectơ gần nhau, độ lớn của chúng không thể khác nhau nhiều hơn khoảng cách giữa chúng.

Với một nhiễu \(e\):

\[
|\|x+e\|-\|x\||\le\|e\|.
\]

Ví dụ, nếu sai số đo theo \(L_2\) không vượt quá 0,1 thì sai số của độ dài \(L_2\) cũng không vượt quá 0,1. Kết luận dùng cùng một chuẩn ở các vị trí; nếu đổi chuẩn, cần thêm bất đẳng thức so sánh thích hợp.

Không có chiều đảo tổng quát theo nghĩa “hai vectơ có độ lớn gần nhau thì hai vectơ gần nhau”. Hai vectơ \((1,0)\) và \((-1,0)\) có cùng chuẩn Euclid bằng 1 nhưng cách nhau 2. Chuẩn mất thông tin về hướng.

## 13. Tương đương chuẩn trong số chiều hữu hạn

Các bất đẳng thức so sánh cho thấy \(L_1,L_2,L_\infty\) kiểm soát lẫn nhau với những hệ số hữu hạn khi \(n\) cố định. Chẳng hạn:

\[
\|e\|_\infty\le\|e\|_2\le\sqrt n\|e\|_\infty.
\]

Vì vậy, nếu một dãy sai số tiến về 0 theo một trong ba chuẩn này, nó cũng tiến về 0 theo hai chuẩn còn lại. Tổng quát hơn, trên một không gian hữu hạn chiều, mọi chuẩn đều tương đương theo nghĩa có các hằng số dương chặn chuẩn này bằng bội số chuẩn kia.

Tương đương không có nghĩa chúng cho cùng giá trị, cùng thứ tự láng giềng hay cùng nghiệm tối ưu. Xét khoảng cách đến gốc của:

\[
a=(3,0),\qquad b=(2,2).
\]

Theo \(L_1\):

\[
\|a\|_1=3<4=\|b\|_1,
\]

nên \(a\) gần gốc hơn. Theo \(L_2\):

\[
\|a\|_2=3>\sqrt8=\|b\|_2,
\]

nên \(b\) gần gốc hơn. Một thuật toán tìm láng giềng có thể trả kết quả khác khi đổi chuẩn.

Các hằng số tương đương cũng có thể tăng theo số chiều. Khi phân tích một họ bài toán mà \(n\) tăng, không được xem chúng như những hằng số chung độc lập với kích thước dữ liệu.

## 14. Chuẩn hóa một vectơ về độ lớn bằng 1

Với \(x\ne0\), có thể chuẩn hóa theo một chuẩn đã chọn:

\[
u=\frac{x}{\|x\|}.
\]

Nhờ tính thuần nhất:

\[
\|u\|=\frac{\|x\|}{\|x\|}=1.
\]

Với \(x=(3,-4)\), chuẩn hóa theo \(L_2\) cho:

\[
u=(3/5,-4/5).
\]

Vectơ này có \(\|u\|_2=1\), nhưng \(\|u\|_1=7/5\) và \(\|u\|_\infty=4/5\). Một vectơ đơn vị luôn gắn với chuẩn cụ thể; không có nghĩa mọi chuẩn của nó đều bằng 1.

Không thể chia vectơ không cho chuẩn của nó, vì mẫu bằng 0. Chương trình cần có quy tắc riêng cho trường hợp đó. Chuẩn hóa cũng không buộc tọa độ không âm hay làm tổng tọa độ bằng 1.

Với các vectơ đơn vị Euclid \(u,v\):

\[
\|u-v\|_2^2=2-2u\cdot v.
\]

Công thức liên hệ khoảng cách giữa các vectơ đã chuẩn hóa với độ tương đồng theo tích vô hướng. Tuy nhiên, bước chuẩn hóa đã loại bỏ thông tin về độ lớn ban đầu: \((1,0)\) và \((100,0)\) trở thành cùng một vectơ đơn vị.

Trong dữ liệu, cần phân biệt chuẩn hóa từng vectơ về độ dài 1 với điều chỉnh từng đặc trưng theo thang đo. Hai thao tác này tác động theo hai hướng khác nhau trong bảng dữ liệu và có mục đích khác nhau.

## 15. Thang đo, đơn vị và chuẩn có trọng số

Giả sử vectơ đặc trưng là `(thời gian mili giây, dung lượng byte)`. Nếu cộng trực tiếp trị tuyệt đối hoặc bình phương của các con số, tọa độ có thang số lớn có thể chi phối khoảng cách. Đổi byte sang kilobyte sẽ thay đổi kết quả số dù đối tượng thực tế không thay đổi.

Một cách mô hình hóa là chọn các thang dương \(s_i>0\) rồi đo:

\[
\|x\|_{p,s}
=\left(\sum_i\left|\frac{x_i}{s_i}\right|^p\right)^{1/p},
\qquad1\le p<\infty.
\]

Với \(p=\infty\), dùng \(\max_i|x_i/s_i|\). Các \(s_i\) có thể phản ánh đơn vị quy chiếu, mức sai số chấp nhận hoặc thang đo đã chọn cho từng đặc trưng.

Trường hợp \(p=2\) tương đương chuẩn có trọng số:

\[
\|x\|_{2,w}=\sqrt{\sum_i w_i x_i^2},
\qquad w_i=\frac1{s_i^2}>0.
\]

Đây là một chuẩn. Đặt phép biến đổi tuyến tính khả nghịch:

\[
T(x)=(x_1/s_1,\ldots,x_n/s_n).
\]

Khi đó \(\|x\|_{p,s}=\|T(x)\|_p\). Tính tuyến tính giữ các quy tắc thuần nhất và tam giác; tính khả nghịch bảo đảm chỉ \(x=0\) mới có độ lớn bằng 0.

Nếu một trọng số bằng 0, một hướng có thể bị bỏ qua hoàn toàn, làm mất tính xác định dương trên toàn không gian. Nếu một trọng số âm trong công thức bình phương có trọng số, biểu thức có thể không còn là số thực không âm. Điều kiện trọng số không phải chi tiết có thể bỏ qua.

Việc trừ cùng một vectơ trung tâm \(\mu\) khỏi hai bản ghi không thay đổi hiệu của chúng:

\[
(x-\mu)-(y-\mu)=x-y.
\]

Ngược lại, chia theo các thang khác nhau làm thay đổi hình học của khoảng cách. Cần ghi rõ cách xác định các thang, đặc biệt khi một đặc trưng có độ biến thiên bằng 0 và không thể dùng nó làm mẫu chia.

## 16. Bình phương khoảng cách Euclid không phải metric

Trong nhiều thuật toán, người ta dùng:

\[
D(x,y)=\|x-y\|_2^2
\]

để tránh căn bậc hai hoặc làm hàm mục tiêu. Tuy nhiên \(D\) không thỏa bất đẳng thức tam giác.

Ngay trên đường thẳng, lấy các điểm \(0,1,2\):

\[
D(0,2)=4,
\qquad
D(0,1)+D(1,2)=1+1=2.
\]

Vậy \(4\le2\) là sai. Không thể áp dụng một chứng minh hoặc cấu trúc dữ liệu phụ thuộc vào metric chỉ vì đang dùng bình phương của một khoảng cách hợp lệ.

Mặt khác, với một điểm truy vấn cố định và các khoảng cách không âm, bình phương là hàm tăng. So sánh hai khoảng cách Euclid cho cùng thứ tự với so sánh bình phương của chúng. Vì thế có thể tránh tính căn trong một số phép tìm cực tiểu mà vẫn giữ đúng thứ tự.

Hai điều này cùng đúng: bình phương giữ thứ tự so sánh khoảng cách riêng lẻ, nhưng thay đổi các đẳng thức, bất đẳng thức và bài toán tối ưu có tổng nhiều hạng. Ví dụ, tổng khoảng cách và tổng bình phương khoảng cách là hai hàm mục tiêu khác nhau.

## 17. Chọn chuẩn theo ý nghĩa của sai số

Không nên chọn chuẩn chỉ vì công thức quen thuộc. Có thể bắt đầu từ câu hỏi cần khống chế điều gì:

| Nhu cầu mô hình | Lựa chọn thường phù hợp để xem xét |
|---|---|
| Tổng độ lớn sai số trên các tọa độ | \(L_1\) |
| Độ dài hình học hoặc tổng bình phương có ý nghĩa | \(L_2\), hoặc bình phương \(L_2\) nếu đó là hàm mục tiêu |
| Không tọa độ nào được vượt ngưỡng | \(L_\infty\) |
| Các đặc trưng có mức quan trọng hoặc đơn vị khác nhau | Chuẩn sau phép đổi thang hoặc chuẩn có trọng số |

Nếu \(e\) là vectơ gồm \(n\) sai số:

\[
\frac{\|e\|_1}{n}
\]

là trung bình sai số tuyệt đối, còn:

\[
\frac{\|e\|_2}{\sqrt n}
=\sqrt{\frac1n\sum_i e_i^2}
\]

là căn trung bình bình phương sai số. Chuẩn \(L_\infty\) chính là sai số tuyệt đối lớn nhất. Những hệ số theo \(n\) giúp phân biệt tổng với trung bình khi so sánh tập dữ liệu khác kích thước.

Một giá trị rất lớn có ảnh hưởng mạnh trong hàm tổng bình phương vì nó bị bình phương trước khi cộng. Chuẩn \(L_1\) cộng trực tiếp độ lớn; \(L_\infty\) chỉ giữ mức lớn nhất. Sự khác biệt này cần được liên hệ với mức quan trọng của sai số lớn trong bài toán.

Trong tối ưu, ràng buộc hoặc phạt \(L_1\) thường có thể khuyến khích nghiệm thưa nhờ hình học của quả cầu đơn vị. Nhưng chuẩn \(L_1\) không phải số đếm tọa độ khác không, và không phải mọi bài toán dùng \(L_1\) đều tự cho nghiệm thưa. Nghiệm còn phụ thuộc toàn bộ hàm mục tiêu và ràng buộc.

## 18. Tính chuẩn Euclid ổn định hơn với Java

Công thức toán học \(\sqrt{\sum_i x_i^2}\) có thể gặp vấn đề khi cài đặt trực tiếp bằng `double`. Nếu tọa độ cỡ \(10^{200}\), phép bình phương có thể tràn dù chuẩn cuối vẫn nằm trong miền biểu diễn. Nếu tọa độ rất nhỏ, bình phương có thể bị làm tròn về 0.

Có thể tích lũy bằng `Math.hypot`, vốn tính độ dài hai thành phần với việc tránh tràn hoặc hụt trung gian không cần thiết:

```java
public class NormExample {
    static double norm2(double[] values) {
        double result = 0.0;
        for (double value : values) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException(
                    "Coordinates must be finite"
                );
            }
            result = Math.hypot(result, value);
        }
        if (!Double.isFinite(result)) {
            throw new ArithmeticException("Norm exceeds double range");
        }
        return result;
    }

    static double distance2(double[] left, double[] right) {
        if (left.length != right.length) {
            throw new IllegalArgumentException("Dimensions must match");
        }
        double result = 0.0;
        for (int i = 0; i < left.length; i++) {
            if (!Double.isFinite(left[i])
                    || !Double.isFinite(right[i])) {
                throw new IllegalArgumentException(
                    "Coordinates must be finite"
                );
            }
            double difference = left[i] - right[i];
            if (!Double.isFinite(difference)) {
                throw new ArithmeticException(
                    "Coordinate difference exceeds double range"
                );
            }
            result = Math.hypot(result, difference);
        }
        if (!Double.isFinite(result)) {
            throw new ArithmeticException(
                "Distance exceeds double range"
            );
        }
        return result;
    }

    public static void main(String[] args) {
        double[] x = {3.0, -4.0};
        double[] y = {-1.0, 2.0};

        System.out.println(norm2(x));       // 5.0
        System.out.println(distance2(x, y)); // Xap xi 2 * sqrt(13)
        System.out.println(norm2(new double[]{1e200, 1e200}));
        // Xap xi 1.414213562373095e200, van huu han.
    }
}
```

Ví dụ quy định đầu vào là các mảng khác `null`; tọa độ phải hữu hạn. Nếu kết quả vượt miền của `double`, hàm báo lỗi thay vì trả về một giá trị vô cực có thể bị dùng như dữ liệu thông thường. Với mảng rỗng, vòng lặp trả về 0 theo quy ước tổng rỗng.

`Math.hypot` không biến số học dấu phẩy động thành số học thực chính xác. Vẫn có làm tròn, mất thông tin từ dữ liệu đầu vào và giới hạn miền biểu diễn. Chính sách so sánh khoảng cách hoặc kiểm tra ngưỡng vẫn cần một mức chính xác phù hợp.

## 19. Chi phí tính toán và biểu diễn dữ liệu

Với một vectơ đặc \(n\) chiều:

- \(L_1\) cần xét mọi trị tuyệt đối và cộng chúng.
- \(L_2\) cần tổng hợp đóng góp của mọi tọa độ, có thể dùng một phương pháp ổn định về số.
- \(L_\infty\) cần xét mọi tọa độ để tìm cực đại.

Theo mô hình mỗi thao tác số có chi phí hằng số, cả ba có thời gian \(\Theta(n)\). Có thể tính lần lượt với vùng nhớ phụ \(O(1)\), không cần tạo mảng trung gian.

Khoảng cách giữa hai vectơ đặc cũng có thể tính trong một vòng lặp, lấy hiệu từng tọa độ rồi tích lũy. Không cần lưu toàn bộ vectơ hiệu nếu chỉ cần một con số cuối cùng.

Với vectơ thưa, các tọa độ bằng 0 không cần lưu. Tính chuẩn có thể chỉ duyệt những phần tử khác không. Tính khoảng cách cần hợp nhất các chỉ số xuất hiện ở ít nhất một trong hai vectơ; chi phí phụ thuộc cách lưu và truy cập chỉ số.

Tổng nhiều giá trị có thể tích lũy sai số làm tròn. Thay đổi thứ tự cộng hoặc tính song song có thể làm kết quả máy khác đôi chút. Khi báo độ phức tạp và độ chính xác, cần nêu cả mô hình số, biểu diễn đặc hay thưa và tiêu chí chấp nhận.

## 20. Một quy trình lựa chọn và sử dụng

Có thể đi theo các bước sau:

1. Xác định ý nghĩa, số chiều và đơn vị của từng tọa độ.
2. Nêu rõ cần đo độ lớn của một vectơ hay khoảng cách giữa hai vectơ.
3. Xác định việc tổng sai số, sai số bình phương hay sai số lớn nhất phù hợp với yêu cầu.
4. Chọn cách đổi thang hoặc trọng số nếu các tọa độ không cùng mức ý nghĩa.
5. Kiểm tra công thức có thật là chuẩn hay metric nếu thuật toán cần các tính chất đó.
6. Quy định cách xử lý vectơ không, dữ liệu thiếu, số không hữu hạn và sai số tính toán.
7. Kiểm tra ảnh hưởng của lựa chọn chuẩn đến thứ tự gần–xa hoặc điều kiện dừng của thuật toán.

Nếu một thuật toán dừng khi \(\|x_{k+1}-x_k\|\le\varepsilon\), đó là điều kiện về độ thay đổi giữa hai bước. Nó không tự chứng minh khoảng cách đến nghiệm thật nhỏ hơn \(\varepsilon\). Muốn có kết luận về sai số nghiệm, cần thêm tính chất của thuật toán và bài toán.

Tương tự, dùng cùng một ngưỡng số cho \(L_1\), \(L_2\) và \(L_\infty\) không tạo ra cùng một tập chấp nhận. Có thể dùng các bất đẳng thức so sánh để chuyển một bảo đảm từ chuẩn này sang chuẩn khác với hệ số phù hợp.

## 21. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chuẩn của tổng luôn bằng tổng các chuẩn | Chỉ có bất đẳng thức tam giác nói chung |
| Hai vectơ có cùng chuẩn thì bằng nhau hoặc gần nhau | Chuẩn giữ độ lớn và mất thông tin hướng |
| Chuẩn \(L_\infty\) cho giá trị vô cực | Nó lấy trị tuyệt đối tọa độ lớn nhất |
| Bình phương \(L_2\) cũng là một chuẩn | Nó không thuần nhất theo giá trị tuyệt đối của hệ số |
| Bình phương khoảng cách vẫn là metric | Nó có thể vi phạm bất đẳng thức tam giác |
| Mọi \(L_p\) với \(p>0\) đều là chuẩn | Công thức với \(0<p<1\) không thỏa tam giác nói chung |
| Chuẩn hóa luôn biến dữ liệu thành xác suất | Độ dài bằng 1 không có nghĩa tọa độ không âm, tổng bằng 1 |
| Tương đương chuẩn nghĩa là mọi thuật toán cho cùng kết quả | Nó không bảo toàn thứ tự gần–xa hay nghiệm tối ưu |
| Cùng ngưỡng trên các chuẩn là cùng yêu cầu | Cần xét quan hệ giữa chuẩn và số chiều |

Điểm quan trọng trong suy luận là dùng đúng tiên đề của đúng đối tượng. Một hàm đo lỗi vẫn có thể hữu ích dù không là chuẩn hay metric, nhưng không được tự áp dụng các kết luận cần những cấu trúc đó.

## 22. Bài tập tự kiểm tra

### Bài 1: tính ba chuẩn

Với \(x=(1,-2,2)\), tính \(\|x\|_1\), \(\|x\|_2\), \(\|x\|_\infty\).

**Gợi ý lời giải:** Ba kết quả lần lượt là 5, 3 và 2. Chúng thỏa \(\|x\|_\infty\le\|x\|_2\le\|x\|_1\).

### Bài 2: khoảng cách từ hiệu

Cho \(x=(3,-4)\), \(y=(-1,2)\). Tính các khoảng cách \(L_1,L_2,L_\infty\).

**Gợi ý lời giải:** Hiệu là \((4,-6)\); kết quả lần lượt là 10, \(\sqrt{52}\) và 6.

### Bài 3: kiểm tra tiên đề

Hàm \(f(x)=\sum_i x_i^2\) vi phạm tiên đề nào của chuẩn? Hãy đưa ra một ví dụ số.

**Gợi ý lời giải:** Vi phạm thuần nhất tuyệt đối. Với \(x=(1,0)\), \(f(2x)=4\), trong khi \(2f(x)=2\). Một vi phạm đã đủ kết luận không phải chuẩn.

### Bài 4: một bán chuẩn

Trên \(\mathbb R^2\), \(g(x)=|x_1|\) có phải chuẩn không?

**Gợi ý lời giải:** Không, vì \(g(0,1)=0\) dù \((0,1)\ne0\). Nó bỏ qua hoàn toàn tọa độ thứ hai nên không xác định dương trên toàn không gian.

### Bài 5: chuyển ngưỡng sai số

Với \(e\in\mathbb R^{100}\), biết \(\|e\|_\infty\le0{,}01\). Có thể bảo đảm cận nào cho \(\|e\|_2\) và \(\|e\|_1\)?

**Gợi ý lời giải:** \(\|e\|_2\le\sqrt{100}\cdot0{,}01=0{,}1\), còn \(\|e\|_1\le100\cdot0{,}01=1\). Các cận đạt được khi mọi trị tuyệt đối tọa độ đều bằng 0,01.

### Bài 6: đổi chuẩn có thể đổi láng giềng

Đến gốc tọa độ, so sánh \(a=(3,0)\), \(b=(2,2)\) theo \(L_1\) và \(L_2\).

**Gợi ý lời giải:** \(L_1\) chọn \(a\) gần hơn vì \(3<4\); \(L_2\) chọn \(b\) gần hơn vì \(\sqrt8<3\).

### Bài 7: chuẩn hóa

Chuẩn hóa \((3,-4)\) theo \(L_2\). Kết quả có chuẩn \(L_1\) bằng 1 không?

**Gợi ý lời giải:** Kết quả \((3/5,-4/5)\) có \(L_2=1\), nhưng \(L_1=7/5\). Cần ghi rõ chuẩn dùng để chuẩn hóa.

### Bài 8: trọng số bằng không

Với \(h(x_1,x_2)=\sqrt{x_1^2+0\cdot x_2^2}\), vì sao không phải chuẩn trên \(\mathbb R^2\)? Nếu thay trọng số 0 bằng một số dương thì sao?

**Gợi ý lời giải:** Trọng số 0 làm \(h(0,1)=0\), vi phạm xác định dương. Nếu cả hai trọng số đều dương, công thức là chuẩn Euclid sau một phép đổi thang khả nghịch, nên là một chuẩn.

## 23. Những điểm cần ghi nhớ

Chuẩn đo độ lớn và phải thỏa xác định dương, thuần nhất tuyệt đối, bất đẳng thức tam giác. Từ một chuẩn, công thức \(d(x,y)=\|x-y\|\) tạo ra khoảng cách có các tính chất metric.

Chuẩn \(L_1\) cộng các giá trị tuyệt đối, \(L_2\) đo độ dài Euclid, còn \(L_\infty\) lấy độ lớn tọa độ lớn nhất. Chúng tương đương trong số chiều hữu hạn về khả năng kiểm soát hội tụ, nhưng có thể tạo ra những thứ tự gần–xa và mục tiêu tối ưu khác nhau.

Một lựa chọn chuẩn có ý nghĩa phải gắn với đơn vị, thang đo và yêu cầu sai số. Khi cài đặt, cần phân biệt công thức toán học với giới hạn của số học máy, đồng thời xử lý rõ vectơ không, các giá trị không hữu hạn và chính sách kiểm tra ngưỡng.
