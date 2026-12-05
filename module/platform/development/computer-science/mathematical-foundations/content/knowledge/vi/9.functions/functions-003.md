# Hàm một biến, nhiều biến và hàm nhận giá trị có cấu trúc

Hàm số là một cách mô tả quy tắc gán cho mỗi đầu vào hợp lệ đúng một đầu ra. Trong toán học và khoa học máy tính, đầu vào có thể là một giá trị đơn, một bộ gồm nhiều thành phần hoặc một đối tượng phức tạp; đầu ra cũng có thể là một số, một vector, một bản ghi, một ma trận hay một cấu trúc dữ liệu.

Phân biệt hàm một biến, hàm nhiều biến và hàm nhận giá trị có cấu trúc giúp ta mô hình hóa dữ liệu chính xác, đọc kiểu của hàm và xác định rõ kết quả mà thuật toán cam kết trả về. Bài học này xây dựng các khái niệm từ miền xác định và miền đích, sau đó mở rộng sang tích Descartes, hàm nhiều biến và các kiểu đầu ra có cấu trúc.

## 1. Hàm số và cách ký hiệu

Cho hai tập hợp \(A\) và \(B\). Một **hàm số** từ \(A\) đến \(B\), ký hiệu:

\[
f:A\to B
\]

là một quy tắc gán cho mỗi phần tử \(a\in A\) đúng một phần tử \(b\in B\). Ta viết \(f(a)=b\).

Ba thành phần cần phân biệt:

- **Miền xác định (domain)** \(A\): tập hợp tất cả đầu vào mà hàm nhận.
- **Miền đích (codomain)** \(B\): tập hợp mà các đầu ra được quy định thuộc về.
- **Tập giá trị (image/range)** \(f(A)\): tập hợp các đầu ra thực sự xuất hiện khi đầu vào chạy qua \(A\).

Theo định nghĩa:

\[
f(A)=\{f(a)\mid a\in A\}\subseteq B
\]

Ví dụ, xét:

\[
f:\mathbb{R}\to\mathbb{R},\qquad f(x)=x^2
\]

Miền xác định và miền đích đều là \(\mathbb{R}\), nhưng tập giá trị là:

\[
f(\mathbb{R})=[0,+\infty)
\]

Vì bình phương một số thực không âm, hàm không tạo ra số âm. Miền đích không nhất thiết bằng tập giá trị.

### Điều kiện để một quy tắc là hàm

Một quy tắc từ \(A\) đến \(B\) phải thỏa hai yêu cầu:

1. Mỗi đầu vào thuộc \(A\) đều có đầu ra.
2. Mỗi đầu vào thuộc \(A\) chỉ có một đầu ra.

Nếu một đầu vào có hai đầu ra khác nhau, quy tắc đó không phải hàm. Nếu có đầu vào trong \(A\) không được gán đầu ra, quy tắc đó không phải hàm toàn phần trên \(A\).

Ví dụ, quan hệ:

\[
R=\{(1,a),(1,b),(2,a)\}
\]

không phải đồ thị của một hàm từ \(\{1,2\}\) đến \(\{a,b\}\), vì đầu vào 1 liên hệ với cả \(a\) và \(b\).

## 2. Hàm một biến

**Hàm một biến** nhận một đầu vào, thường ký hiệu:

\[
f:A\to B,\qquad y=f(x)
\]

Trong đó \(x\) là biến đầu vào và \(y\) là đầu ra tương ứng.

Ví dụ:

- \(f:\mathbb{R}\to\mathbb{R}\), \(f(x)=2x+3\).
- \(g:\mathbb{N}\to\mathbb{N}\), \(g(n)=n^2\).
- \(h:\mathbb{R}\setminus\{0\}\to\mathbb{R}\), \(h(x)=1/x\).

Hàm \(h\) có miền xác định loại bỏ 0 vì phép chia cho 0 không được xác định trong số thực.

### Một biểu thức có thể có nhiều miền xác định

Xét biểu thức \(p(x)=\sqrt{x-2}\). Nếu làm việc trên số thực, miền xác định tự nhiên là:

\[
A=[2,+\infty)
\]

Ta có thể xem \(p\) là hàm:

\[
p:[2,+\infty)\to\mathbb{R},\qquad p(x)=\sqrt{x-2}
\]

Tập giá trị của hàm là \([0,+\infty)\). Nếu đổi miền xác định hoặc miền đích, ta đang mô tả một hàm có đặc tả khác, dù công thức có thể giống nhau.

### Hàm đơn ánh, toàn ánh và song ánh

Các tính chất này mô tả cách hàm liên kết miền xác định với miền đích:

- **Đơn ánh (injective):** nếu \(f(a_1)=f(a_2)\) thì \(a_1=a_2\). Hai đầu vào khác nhau không thể có cùng đầu ra.
- **Toàn ánh (surjective):** với mọi \(b\in B\), tồn tại \(a\in A\) sao cho \(f(a)=b\). Mọi phần tử miền đích đều được đạt tới.
- **Song ánh (bijective):** vừa đơn ánh vừa toàn ánh. Mỗi phần tử của \(B\) tương ứng với đúng một phần tử của \(A\).

Ví dụ, \(f:\mathbb{R}\to\mathbb{R}\), \(f(x)=x^2\) không đơn ánh vì \(f(1)=f(-1)\), và không toàn ánh vì không có số thực nào được ánh xạ đến số âm. Nhưng hàm \(g:\mathbb{R}\to[0,+\infty)\), \(g(x)=x^2\) vẫn không đơn ánh, dù nó toàn ánh lên miền đích đã chọn.

Tính đơn ánh và toàn ánh phụ thuộc cả công thức lẫn miền xác định, miền đích.

## 3. Hàm nhiều biến

Một **hàm nhiều biến** nhận đồng thời nhiều đầu vào. Nếu các biến lần lượt thuộc \(A_1,A_2,\ldots,A_n\), miền đầu vào tự nhiên được biểu diễn bằng tích Descartes:

\[
A_1\times A_2\times\cdots\times A_n
\]

Một hàm \(n\) biến có dạng:

\[
f:A_1\times A_2\times\cdots\times A_n\to B
\]

và được viết:

\[
f(x_1,x_2,\ldots,x_n)
\]

Mỗi bộ đầu vào hợp lệ \((x_1,\ldots,x_n)\) phải được gán đúng một đầu ra trong \(B\).

### Ví dụ: khoảng cách trong mặt phẳng

Hàm tính bình phương khoảng cách từ điểm \((x,y)\) đến gốc tọa độ:

\[
d^2:\mathbb{R}\times\mathbb{R}\to\mathbb{R}
\]

\[
d^2(x,y)=x^2+y^2
\]

Ở đây đầu vào là một cặp số thực. Với \((3,4)\), ta có \(d^2(3,4)=9+16=25\), nên khoảng cách là \(5\).

Nếu muốn trả về khoảng cách thay vì bình phương khoảng cách, ta định nghĩa:

\[
d(x,y)=\sqrt{x^2+y^2}
\]

Hai hàm có cùng đầu vào nhưng biểu diễn hai đại lượng khác nhau.

### Ví dụ: giá trị phụ thuộc vào nhiều đại lượng

Giả sử chi phí giao hàng phụ thuộc vào quãng đường \(d\), khối lượng \(w\) và loại dịch vụ \(s\). Có thể mô hình hóa:

\[
Cost:D\times W\times S\to\mathbb{R}_{\ge0}
\]

\[
Cost(d,w,s)=Base(s)+Rate(s)\cdot d+WeightFee(w,s)
\]

Miền đầu vào là tích của ba tập: quãng đường hợp lệ, khối lượng hợp lệ và các loại dịch vụ. Việc nêu miền rõ ràng giúp tránh những đầu vào không có ý nghĩa như khối lượng âm hoặc loại dịch vụ không tồn tại.

### Nhiều biến là một bộ đầu vào

Về mặt tập hợp, hàm nhiều biến có thể xem là hàm nhận một bộ:

\[
f:A\times B\to C
\]

Mỗi đầu vào là một cặp \((a,b)\). Cách viết \(f(a,b)\) chỉ là ký hiệu thuận tiện để nhấn mạnh hai thành phần của bộ.

Chẳng hạn, \(f(x,y)=x+y\) có thể xem là hàm trên các cặp số thực:

\[
f:\mathbb{R}^2\to\mathbb{R}
\]

Điều này hữu ích trong lập trình: hàm nhận hai tham số có thể được mô hình hóa như một hàm nhận một giá trị kiểu tuple chứa hai thành phần.

## 4. Miền xác định của hàm nhiều biến

Miền xác định của hàm nhiều biến thường là một tập con của tích Descartes, được giới hạn bởi các điều kiện trên từng biến hoặc điều kiện kết hợp giữa nhiều biến.

Ví dụ:

\[
f(x,y)=\frac{1}{x-y}
\]

Nếu xét trên số thực, mẫu số phải khác 0. Miền xác định là:

\[
D_f=\{(x,y)\in\mathbb{R}^2\mid x\ne y\}
\]

Một ví dụ khác:

\[
g(x,y)=\sqrt{9-x^2-y^2}
\]

Để căn bậc hai có nghĩa trong số thực, cần:

\[
x^2+y^2\le9
\]

Do đó miền xác định là hình tròn đặc bán kính 3, gồm cả đường biên.

Không nên mặc định miền xác định là toàn bộ tích Descartes. Phải xét các phép toán trong công thức và các ràng buộc nghiệp vụ của bài toán.

## 5. Hàm nhận giá trị có cấu trúc

Miền đích của một hàm không nhất thiết là tập số. Nó có thể là một tập gồm các đối tượng có nhiều thành phần. Một hàm như vậy vẫn gán đúng một giá trị cho mỗi đầu vào, nhưng giá trị đó là một cấu trúc.

### Hàm trả về một bộ (tuple)

Xét hàm:

\[
F:\mathbb{R}\to\mathbb{R}\times\mathbb{R},\qquad
F(t)=(t,t^2)
\]

Mỗi đầu vào \(t\) cho ra một cặp gồm hai thành phần: \(t\) và \(t^2\). Ví dụ:

\[
F(3)=(3,9)
\]

Đầu ra là một giá trị duy nhất thuộc \(\mathbb{R}\times\mathbb{R}\), dù giá trị đó chứa hai thành phần.

### Hàm vector

Một hàm có thể trả về vector \(m\) chiều:

\[
F:\mathbb{R}^n\to\mathbb{R}^m
\]

Ví dụ, phép biến đổi tuyến tính trong mặt phẳng:

\[
T(x,y)=(2x-y,\ x+3y)
\]

Hàm nhận một vector hai chiều và trả về một vector hai chiều khác. Ta có thể viết:

\[
T:\mathbb{R}^2\to\mathbb{R}^2
\]

và mô tả bằng ma trận:

\[
T(\mathbf{x})=
\begin{bmatrix}
2&-1\\
1&3
\end{bmatrix}
\mathbf{x}
\]

Với \(\mathbf{x}=(x,y)^T\), kết quả là vector có hai tọa độ.

### Hàm trả về bản ghi (record)

Trong phần mềm, đầu ra thường là một bản ghi có các trường mang tên. Ví dụ, hàm tính thông tin đơn hàng có thể trả về:

\[
Summary:\ Order\to
String\times\mathbb{N}\times\mathbb{R}_{\ge0}
\]

Giá trị trả về có thể chứa mã đơn hàng, số lượng sản phẩm và tổng tiền. Trong mã nguồn, cấu trúc này thường được biểu diễn bằng một record hoặc object:

~~~text
OrderSummary {
    orderCode: String
    itemCount: Integer
    total: Decimal
}
~~~

Record và tuple đều là cấu trúc nhiều thành phần. Tuple thường dựa vào vị trí của thành phần; record dựa vào tên trường, giúp ý nghĩa của từng thành phần rõ ràng hơn.

### Hàm trả về ma trận hoặc cấu trúc dữ liệu

Một hàm có thể nhận ma trận và trả về ma trận đã biến đổi:

\[
Transpose:\mathbb{R}^{m\times n}\to\mathbb{R}^{n\times m}
\]

Hoặc một hàm phân loại có thể trả về tập nhãn:

\[
Labels:Input\to\mathcal{P}(Label)
\]

Trong đó \(\mathcal{P}(Label)\) là tập lũy thừa của \(Label\), tức tập hợp tất cả các tập con của tập nhãn. Mỗi đầu vào được ánh xạ đến một tập nhãn cụ thể.

Đầu ra là một tập hợp vẫn là một giá trị duy nhất của hàm. Điều này khác với một quan hệ đa trị tùy ý, trong đó một đầu vào có thể được liên hệ với nhiều đầu ra riêng biệt mà không gom chúng thành một giá trị có cấu trúc.

## 6. Hàm nhiều biến và hàm có đầu ra nhiều thành phần

Hai khái niệm này dễ bị nhầm vì đều có nhiều giá trị xuất hiện trong ký hiệu, nhưng chúng mô tả hai phía khác nhau của ánh xạ.

| Loại hàm | Cấu trúc đầu vào | Cấu trúc đầu ra | Ví dụ |
|---|---|---|---|
| Một biến, một đầu ra | Một giá trị \(x\) | Một giá trị \(y\) | \(f(x)=x^2\) |
| Nhiều biến, một đầu ra | Bộ \((x,y)\) | Một giá trị | \(g(x,y)=x+y\) |
| Một biến, đầu ra có cấu trúc | Một giá trị \(t\) | Một bộ \((u,v)\) | \(F(t)=(t,t^2)\) |
| Nhiều biến, đầu ra có cấu trúc | Bộ nhiều đầu vào | Bộ hoặc record | \(H(x,y)=(x+y,xy)\) |

Ví dụ:

\[
H:\mathbb{R}^2\to\mathbb{R}^2,\qquad
H(x,y)=(x+y,xy)
\]

Hàm này nhận hai số và trả về một cặp gồm tổng và tích. Với \((2,5)\), đầu ra là \((7,10)\).

Số lượng biến đầu vào không quyết định số thành phần đầu ra. Một hàm một biến có thể trả về vector; một hàm nhiều biến có thể chỉ trả về một số.

## 7. Phép chiếu và tách các thành phần đầu ra

Nếu một hàm trả về cặp:

\[
F:A\to B\times C
\]

ta có thể lấy riêng từng thành phần bằng các hàm chiếu:

\[
\pi_1:B\times C\to B,\qquad \pi_1(b,c)=b
\]

\[
\pi_2:B\times C\to C,\qquad \pi_2(b,c)=c
\]

Từ đó định nghĩa:

\[
f_1=\pi_1\circ F:A\to B
\]

\[
f_2=\pi_2\circ F:A\to C
\]

và:

\[
F(a)=(f_1(a),f_2(a))
\]

Như vậy, một hàm trả về cặp có thể được mô tả bằng hai hàm thành phần cùng miền xác định.

Ví dụ, với \(F(t)=(t,t^2)\), ta có:

\[
f_1(t)=t,\qquad f_2(t)=t^2
\]

Hai hàm thành phần cùng xác định đầu ra tuple. Cách phân tích này hữu ích khi một kết quả cần được kiểm tra hoặc xử lý riêng từng trường.

## 8. Biểu diễn trong lập trình

### Hàm nhận nhiều tham số

Trong nhiều ngôn ngữ lập trình, hàm nhiều biến được viết bằng nhiều tham số:

~~~text
function distance(x, y) {
    return sqrt(x * x + y * y);
}
~~~

Về mặt toán học, hàm có kiểu:

\[
distance:\mathbb{R}^2\to\mathbb{R}_{\ge0}
\]

với miền xác định là các cặp số thực.

### Hàm trả về cấu trúc

Một hàm có thể trả về một object chứa nhiều kết quả:

~~~text
function summarizeOrder(order) {
    return {
        code: order.code,
        itemCount: order.items.length,
        total: calculateTotal(order.items)
    };
}
~~~

Có thể mô hình hóa:

\[
summarizeOrder:Order\to
OrderCode\times\mathbb{N}\times Money
\]

Hợp đồng kiểu này cho biết mỗi đơn hàng hợp lệ tạo ra một bản tóm tắt có đủ ba thành phần. Cần xác định rõ quy tắc tính tổng và miền giá trị hợp lệ của từng trường.

### Hàm có thể thất bại

Một hàm toán học toàn phần phải trả về một giá trị cho mọi đầu vào trong miền xác định. Trong chương trình, phép phân tích chuỗi hoặc tra cứu có thể thất bại. Thay vì bỏ qua trường hợp này, ta có thể mở rộng miền đích để biểu diễn kết quả có thể có:

\[
parseInt:String\to Option(\mathbb{Z})
\]

Trong đó Option có thể là Some(n) nếu phân tích thành công hoặc None nếu không hợp lệ. Hàm vẫn trả về đúng một giá trị thuộc kiểu Option cho mỗi chuỗi đầu vào.

Một cách mô hình hóa khác là:

\[
lookup:Key\to Result(Value,Error)
\]

Kết quả là một giá trị có cấu trúc biểu diễn thành công hoặc lỗi. Điều này khác với việc nói hàm không có đầu ra; ta đã đưa trạng thái thất bại vào miền đích của hàm.

### Hàm từng phần và hàm toàn phần

Trong toán học, một quy tắc chỉ xác định trên một phần của tập đầu vào có thể được mô hình hóa thành hàm từ miền con:

\[
f:A'\to B,\qquad A'\subseteq A
\]

Nếu muốn dùng toàn bộ \(A\) làm miền đầu vào, cần quy định rõ hành vi cho những trường hợp còn lại, chẳng hạn trả về Option, Result hoặc một giá trị mặc định có ý nghĩa. Không nên âm thầm xem một phép tính không xác định là đầu ra hợp lệ.

## 9. Các phép toán và tính chất của hàm

### Hợp thành hàm

Cho \(f:A\to B\) và \(g:B\to C\). Hàm hợp thành:

\[
g\circ f:A\to C
\]

được định nghĩa:

\[
(g\circ f)(a)=g(f(a))
\]

Ta thực hiện \(f\) trước rồi đưa kết quả vào \(g\). Phép hợp thành kết hợp:

\[
h\circ(g\circ f)=(h\circ g)\circ f
\]

miễn là miền và miền đích khớp nhau.

### Hàm bằng nhau

Hai hàm \(f:A\to B\) và \(g:A\to B\) bằng nhau khi chúng có cùng miền xác định, cùng miền đích và:

\[
\forall x\in A,\quad f(x)=g(x)
\]

Đây là nguyên tắc bằng nhau theo từng đầu vào (extensional equality). Hai cách cài đặt khác nhau có thể biểu diễn cùng một hàm nếu cho cùng đầu ra với mọi đầu vào thuộc miền xác định.

### Hàm hằng và hàm đồng nhất

- Hàm hằng \(c:A\to B\) luôn trả về một giá trị \(b_0\in B\): \(c(a)=b_0\).
- Hàm đồng nhất \(id_A:A\to A\) giữ nguyên đầu vào: \(id_A(a)=a\).

Hàm đồng nhất là phần tử đơn vị của phép hợp thành:

\[
f\circ id_A=f,\qquad id_B\circ f=f
\]

## 10. Quy trình mô hình hóa một hàm

Khi chuyển một yêu cầu thành định nghĩa hàm hoặc chữ ký hàm trong chương trình, hãy thực hiện:

1. **Xác định đầu vào:** có bao nhiêu thành phần, kiểu dữ liệu gì và mỗi thành phần thuộc miền nào?
2. **Xác định miền xác định:** có điều kiện nào như mẫu khác 0, số không âm hoặc mã định danh phải tồn tại?
3. **Xác định đầu ra:** hàm trả về một giá trị đơn, tuple, record, vector, ma trận, tập hợp hay kiểu kết quả có thể lỗi?
4. **Xác định miền đích:** mô tả kiểu và giới hạn của mọi đầu ra hợp lệ.
5. **Viết quy tắc ánh xạ:** nêu rõ mỗi đầu vào được chuyển thành đầu ra nào.
6. **Kiểm tra tính đơn trị:** cùng một đầu vào trong cùng điều kiện phải có đúng một kết quả theo định nghĩa hàm.
7. **Kiểm tra ví dụ và biên:** thử các giá trị thông thường, rỗng, cực trị và trường hợp lỗi để tìm điểm thiếu trong đặc tả.

Một chữ ký hàm rõ ràng có thể được xem như một hợp đồng toán học: nó mô tả những gì hàm nhận và loại kết quả mà hàm phải trả.

## 11. Những nhầm lẫn thường gặp

- **Nhầm miền đích với tập giá trị:** miền đích là tập đầu ra cho phép; tập giá trị chỉ gồm những đầu ra thực sự đạt được.
- **Không nêu miền xác định:** cùng công thức có thể tạo ra các hàm khác nhau khi miền đầu vào thay đổi.
- **Nhầm hàm nhiều biến với hàm nhiều đầu ra:** nhiều biến nói về đầu vào; cấu trúc đầu ra nói về giá trị được trả về.
- **Cho rằng tuple gồm nhiều kết quả riêng:** tuple là một giá trị duy nhất có nhiều thành phần.
- **Nhầm quan hệ với hàm:** một quan hệ có thể gán nhiều đầu ra cho cùng một đầu vào hoặc không gán đầu ra nào.
- **Bỏ qua kiểu của thành phần:** record trả về phải xác định kiểu và ý nghĩa của từng trường.
- **Ẩn lỗi ngoài miền:** phép tính không xác định cần được loại khỏi miền hoặc biểu diễn rõ bằng kiểu kết quả.
- **Cho rằng hàm ngược luôn tồn tại:** hàm ngược toàn phần cần hàm ban đầu song ánh.

## 12. Tự kiểm tra

**Bài 1.** Cho \(f:\mathbb{R}\to\mathbb{R}\), \(f(x)=x^2\). Miền xác định, miền đích và tập giá trị là gì?

Miền xác định là \(\mathbb{R}\), miền đích là \(\mathbb{R}\), tập giá trị là \([0,+\infty)\).

**Bài 2.** Hàm \(g(x,y)=x+y\) có bao nhiêu biến đầu vào và kiểu đầu ra là gì nếu \(x,y\in\mathbb{R}\)?

Hàm có hai biến đầu vào và một đầu ra thuộc \(\mathbb{R}\). Có thể viết \(g:\mathbb{R}^2\to\mathbb{R}\).

**Bài 3.** Hàm \(F(t)=(t,t^2)\) có phải là hàm hai biến không?

Không. Hàm chỉ nhận một biến \(t\); đầu ra là một cặp có hai thành phần. Có thể viết \(F:\mathbb{R}\to\mathbb{R}^2\).

**Bài 4.** Vì sao \(f(x)=1/x\) không phải hàm từ toàn bộ \(\mathbb{R}\) đến \(\mathbb{R}\) theo công thức đã cho?

Vì công thức không xác định tại \(x=0\). Có thể giới hạn miền xác định thành \(\mathbb{R}\setminus\{0\}\).

**Bài 5.** Một hàm trả về Result<Data, Error> có thể được xem là hàm toàn phần không?

Có, nếu với mọi đầu vào thuộc miền xác định, hàm luôn trả về đúng một giá trị thuộc kiểu Result<Data, Error>. Trường hợp lỗi được biểu diễn như một loại đầu ra hợp lệ.

Hàm một biến, hàm nhiều biến và hàm nhận giá trị có cấu trúc đều tuân theo cùng một nguyên tắc: mỗi đầu vào thuộc miền xác định phải được gán đúng một đầu ra thuộc miền đích. Khi mô tả rõ miền, kiểu đầu vào và cấu trúc đầu ra, ta có thể xây dựng công thức toán học, chữ ký hàm và hợp đồng chương trình chính xác hơn.
