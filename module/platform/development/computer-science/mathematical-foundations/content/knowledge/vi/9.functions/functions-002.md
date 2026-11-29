# Hàm toàn phần và hàm bộ phận

Phép nghịch đảo \(x\mapsto1/x\) có một giá trị xác định với mọi số thực khác \(0\), nhưng không có giá trị thực tại \(0\). Một bảng tra cứu có thể chứa tên của một số người dùng và không chứa tên của những người khác. Để mô tả những trường hợp này, cần phân biệt hàm toàn phần với hàm bộ phận.

Bài học thuộc chương **Hàm số**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là xác định chính xác miền đầu vào, phần miền thực sự có giá trị và kiểu kết quả. Ta sẽ dùng mô hình tập cặp, xét hợp thành và liên hệ với hợp đồng chương trình, tiền điều kiện và kết quả có thể không có giá trị.

## 1. Hàm luôn có yêu cầu về tính duy nhất

Một hàm gán cho mỗi đầu vào được xác định **đúng một** đầu ra. Điều này khác với quan hệ bất kỳ, nơi một đầu vào có thể liên hệ với nhiều đầu ra.

Cho hai tập \(A,B\). Đồ thị của một hàm được biểu diễn bằng tập cặp:

\[
G\subseteq A\times B.
\]

Điều kiện duy nhất là:

\[
\forall a\in A\;\forall b_1,b_2\in B,
\quad
((a,b_1)\in G\land(a,b_2)\in G)
\to b_1=b_2.
\]

Với điều kiện này, mỗi \(a\) có nhiều nhất một đầu ra. Sự khác biệt giữa toàn phần và bộ phận nằm ở việc có bắt buộc **mọi** \(a\in A\) đều có đầu ra hay không.

## 2. Hàm toàn phần

Một **hàm toàn phần** từ \(A\) đến \(B\), thường viết:

\[
f:A\to B,
\]

đáp ứng:

\[
\boxed{\forall a\in A\;\exists!b\in B,\quad f(a)=b.}
\]

Dấu \(\exists!\) nghĩa là tồn tại duy nhất.

Có hai phần:

1. Tồn tại đầu ra cho mọi đầu vào thuộc \(A\).
2. Đầu ra ấy là duy nhất.

Trong toán học cơ bản, từ “hàm” viết với ký hiệu \(A\to B\) thường đã mang nghĩa toàn phần trên miền \(A\) được khai báo.

### Ví dụ

\[
f:\mathbb Z\to\mathbb Z,
\qquad f(n)=n+1
\]

là toàn phần: mọi số nguyên \(n\) có đúng một số nguyên \(n+1\).

\[
s:\mathbb R\to\mathbb R,
\qquad s(x)=x^2
\]

cũng toàn phần trên \(\mathbb R\), dù không nhận giá trị âm.

Tính toàn phần nói về **đầu vào**, không yêu cầu mọi giá trị của tập đích đều được sử dụng.

## 3. Hàm bộ phận

Một **hàm bộ phận** từ \(A\) đến \(B\), ký hiệu trong bài:

\[
f:A\rightharpoonup B,
\]

chỉ cần mỗi \(a\in A\) có nhiều nhất một đầu ra. Hàm có thể chưa được xác định tại một số phần tử của \(A\).

Tập các đầu vào thực sự có giá trị được gọi là miền xác định thực sự:

\[
\boxed{dom(f)=\{a\in A\mid f(a)\text{ được xác định}\}.}
\]

Ta có:

\[
dom(f)\subseteq A.
\]

Có thể xem một hàm bộ phận là một cặp dữ liệu:

- Một tập \(D\subseteq A\).
- Một hàm toàn phần \(D\to B\).

Ở đây \(D=dom(f)\). Ngoài \(D\), hàm không có giá trị trong mô hình đang xét.

### 3.1. Hàm toàn phần là trường hợp đặc biệt

Theo quy ước này, khái niệm hàm bộ phận cho phép cả trường hợp \(dom(f)=A\). Khi đó hàm là toàn phần.

Nếu muốn nói hàm thực sự thiếu giá trị tại ít nhất một đầu vào, cần nêu:

\[
dom(f)\subsetneq A.
\]

Vì vậy, không nên mặc nhiên đọc “hàm bộ phận” là “chắc chắn không toàn phần” nếu tài liệu không nói rõ quy ước.

### 3.2. Ký hiệu giá trị có hoặc không được xác định

Có thể viết bằng lời:

- \(f(a)\) được xác định khi \(a\in dom(f)\).
- \(f(a)\) không được xác định khi \(a\notin dom(f)\).

Giá trị không xác định không phải một phần tử bí mật của \(B\). Muốn dùng một ký hiệu như `None` làm kết quả, phải đưa nó vào mô hình đầu ra một cách rõ ràng.

## 4. Các ví dụ cơ bản

### 4.1. Nghịch đảo trên số thực

\[
f:\mathbb R\rightharpoonup\mathbb R,
\qquad f(x)=\frac1x.
\]

Miền xác định thực sự:

\[
dom(f)=\mathbb R\setminus\{0\}.
\]

Tại \(x=0\), không có giá trị thực nào là kết quả của \(1/0\).

Nếu thay miền xuất phát bằng tập những số thực khác \(0\), ta có hàm toàn phần:

\[
f:\mathbb R\setminus\{0\}\to\mathbb R.
\]

Cùng quy tắc tính nhưng hai cách khai báo miền dẫn đến cách phân loại khác nhau.

### 4.2. Căn bậc hai thực không âm

Xét:

\[
g:\mathbb R\rightharpoonup\mathbb R,
\qquad g(x)=\sqrt{x},
\]

với \(\sqrt{x}\) là căn bậc hai không âm. Khi ấy:

\[
dom(g)=[0,\infty).
\]

Việc chọn căn không âm bảo đảm tính duy nhất. Nếu chỉ dùng điều kiện \(y^2=x\) để tạo tập cặp, một \(x>0\) có hai giá trị \(y\), nên quan hệ đó chưa là một hàm nếu không có thêm quy tắc chọn.

### 4.3. Tra cứu trong bảng hữu hạn

Giả sử tập mã người dùng là \(A=\{u_1,u_2,u_3\}\), nhưng bảng chỉ chứa:

\[
f=\{(u_1,\text{An}),(u_3,\text{Chi})\}.
\]

Đây là hàm bộ phận từ \(A\) đến tập tên, với:

\[
dom(f)=\{u_1,u_3\}.
\]

Tại \(u_2\), chưa có tên được gán trong hàm này.

### 4.4. Truy cập phần tử theo chỉ số

Với một mảng cố định \(A\) có độ dài \(n\), phép lấy phần tử theo chỉ số nguyên có miền thực sự:

\[
\{0,1,\ldots,n-1\}.
\]

Nếu miền khai báo là toàn \(\mathbb Z\), đây là hàm bộ phận. Nếu miền khai báo chỉ gồm các chỉ số hợp lệ, phép lấy phần tử là toàn phần trên miền ấy.

## 5. Miền khai báo, miền xác định và tập giá trị

Với \(f:A\rightharpoonup B\), cần phân biệt:

| Thành phần | Ý nghĩa |
|---|---|
| \(A\) | Miền đầu vào được khai báo hoặc đang xét |
| \(dom(f)\) | Các đầu vào thực sự có giá trị |
| \(B\) | Tập đích |
| \(ran(f)\) | Các giá trị đầu ra thực sự được nhận |

Định nghĩa:

\[
ran(f)=\{b\in B\mid\exists a\in dom(f),\ f(a)=b\}.
\]

Luôn có:

\[
dom(f)\subseteq A,
\qquad
ran(f)\subseteq B.
\]

Hàm toàn phần khi \(dom(f)=A\). Điều đó không ép \(ran(f)=B\).

### 5.1. Toàn phần không phải toàn ánh

Hàm \(s:\mathbb Z\to\mathbb Z\), \(s(n)=n^2\), toàn phần nhưng không toàn ánh vì không có đầu vào nào cho giá trị \(-1\).

Ngược lại, hàm bộ phận từ \(\{a,b\}\) đến \(\{0\}\) chỉ có cặp \((a,0)\) đã nhận mọi giá trị của tập đích, nhưng vẫn thiếu giá trị tại \(b\).

Hai tính chất trả lời hai câu hỏi khác nhau: có giá trị cho mọi đầu vào không, và có đạt mọi đầu ra trong tập đích không?

### 5.2. Nhiều đầu vào có thể có cùng đầu ra

Tính duy nhất của hàm nói rằng một đầu vào không có hai đầu ra khác nhau. Nó không cấm hai đầu vào khác nhau cùng cho một giá trị.

Tập cặp \(\{(1,a),(2,a)\}\) có thể biểu diễn hàm toàn phần từ \(\{1,2\}\) đến \(\{a,b\}\). Tập \(\{(1,a),(1,b)\}\), với \(a\ne b\), không biểu diễn ngay cả một hàm bộ phận.

## 6. Thu hẹp miền và mở rộng hàm

### 6.1. Thu hẹp miền để được hàm toàn phần

Nếu \(f:A\rightharpoonup B\), xét chính quy tắc ấy với miền \(dom(f)\). Khi đó ta có hàm toàn phần:

\[
f:dom(f)\to B.
\]

Ví dụ, phép nghịch đảo là toàn phần trên \(\mathbb R\setminus\{0\}\).

Đây là cách diễn đạt bằng tiền điều kiện: chỉ nhận những đầu vào bảo đảm phép tính có nghĩa.

### 6.2. Mở rộng hàm là một quyết định mới

Có thể thử bổ sung giá trị ở những điểm còn thiếu, nhưng đó là một hàm mở rộng, cần quy tắc mới.

Ví dụ, định nghĩa:

\[
\tilde f(x)=
\begin{cases}
1/x,&x\ne0,\\
0,&x=0
\end{cases}
\]

tạo một hàm toàn phần \(\mathbb R\to\mathbb R\). Nhưng \(\tilde f(0)=0\) không làm đẳng thức \(1/0=0\) trở nên đúng. Ta đã thêm một nhánh định nghĩa mới.

Nói chung, việc có thể mở rộng vào cùng tập đích còn phụ thuộc tập đích có phần tử để gán hay không. Không nên xem việc điền giá trị là một phép biến đổi tự động không thay đổi đặc tả.

## 7. Rút gọn biểu thức không được làm mất miền xác định

Xét hàm bộ phận:

\[
f:\mathbb R\rightharpoonup\mathbb R,
\qquad
f(x)=\frac{x^2-1}{x-1}.
\]

Ta có:

\[
dom(f)=\mathbb R\setminus\{1\}.
\]

Với \(x\ne1\):

\[
\frac{x^2-1}{x-1}
=\frac{(x-1)(x+1)}{x-1}
=x+1.
\]

Nhưng hàm toàn phần \(g(x)=x+1\) trên \(\mathbb R\) không phải đúng cùng một hàm bộ phận: \(g(1)=2\), còn \(f(1)\) không xác định.

Ta có:

\[
f(x)=g(x)\quad\text{với mọi }x\in dom(f),
\]

và \(g\) là một mở rộng của \(f\).

Khi so sánh hai hàm bộ phận có cùng miền khai báo và tập đích, cần cả hai điều kiện:

\[
dom(f)=dom(g),
\]

\[
\forall x\in dom(f),\quad f(x)=g(x).
\]

Chỉ bằng nhau tại nơi cả hai có nghĩa chưa bảo đảm chúng là cùng hàm bộ phận.

## 8. Hợp thành hàm bộ phận

Cho:

\[
f:A\rightharpoonup B,
\qquad
 g:B\rightharpoonup C.
\]

Định nghĩa:

\[
(g\circ f)(a)=g(f(a))
\]

chỉ khi cả hai bước đều có nghĩa. Vì vậy:

\[
\boxed{
dom(g\circ f)
=\{a\in dom(f)\mid f(a)\in dom(g)\}.
}
\]

Có hai điều kiện:

1. \(f(a)\) được xác định.
2. Giá trị ấy nằm trong miền thực sự xác định của \(g\).

### Ví dụ

Lấy:

\[
f(x)=1/x,
\qquad g(y)=\sqrt y,
\]

đều được xét như hàm bộ phận từ \(\mathbb R\) đến \(\mathbb R\). Khi đó:

\[
(g\circ f)(x)=\sqrt{1/x}.
\]

Cần \(x\ne0\) và \(1/x\ge0\), tương đương \(x>0\). Vậy:

\[
dom(g\circ f)=(0,\infty).
\]

Chỉ kiểm tra miền của \(f\) sẽ bỏ sót các đầu vào âm mà bước căn bậc hai không xử lý được trong số thực.

### 8.1. Hai hàm toàn phần hợp thành thành hàm toàn phần

Nếu \(f:A\to B\), \(g:B\to C\) đều toàn phần, thì với mọi \(a\in A\), \(f(a)\in B\) và \(g\) xác định tại giá trị đó. Do đó \(g\circ f:A\to C\) toàn phần.

Chiều ngược lại không buộc \(g\) toàn phần trên toàn \(B\). Hàm \(g\) có thể chưa xác định tại những phần tử mà \(f\) không bao giờ nhận làm giá trị.

## 9. Biểu diễn việc không có giá trị bằng một kiểu kết quả

Có thể mô hình hóa một hàm bộ phận bằng hàm toàn phần trả kết quả có gắn nhãn:

\[
Option(B)=\{None\}\cup\{Some(b)\mid b\in B\}.
\]

Các nhãn được hiểu là phân biệt: `None` khác mọi `Some(b)`.

Từ \(f:A\rightharpoonup B\), định nghĩa:

\[
\widehat f:A\to Option(B),
\]

\[
\widehat f(a)=
\begin{cases}
Some(f(a)),&a\in dom(f),\\
None,&a\notin dom(f).
\end{cases}
\]

Đây là hàm toàn phần theo định nghĩa tập hợp, vì mỗi đầu vào được gán một kết quả trong tập đích mới.

### Ví dụ tra cứu

```text
function lookup_name(user_id):
    if user_id is in stored_names:
        return Some(stored_names[user_id])
    return None
```

Hàm trả một kết quả cho mọi mã người dùng trong miền đã khai báo, nhưng kết quả không luôn là một tên. Tập đích là kiểu có thể không có tên.

### 9.1. Tránh nhầm một giá trị hợp lệ với dấu hiệu không có kết quả

Nếu \(0\) là kết quả hợp lệ, dùng \(0\) để biểu thị cả thất bại sẽ mất phân biệt. Một kiểu kết quả có nhãn giữ rõ hai tình huống:

\[
Some(0)\ne None.
\]

Tương tự, `Some(empty_set)` khác `None`: một trường hợp có kết quả là tập rỗng, trường hợp kia không có giá trị theo hợp đồng.

### 9.2. Mô tả toán học không tự cung cấp thuật toán kết thúc

Công thức của \(\widehat f\) mô tả một hàm toàn phần về mặt tập hợp. Muốn có chương trình thực thi công thức này, còn phải có cách xác định nhánh phù hợp và tính kết quả trong thời gian hữu hạn với mọi đầu vào.

Với tra cứu hữu hạn hoặc kiểm tra mẫu số khác \(0\), các điều kiện có thể được quyết định trực tiếp. Với một chương trình có thể chạy mãi, không thể chỉ viết thêm nhánh `None` bằng lời rồi coi như đã chứng minh chương trình mới kết thúc.

## 10. Không xác định, lỗi và không kết thúc cần được mô hình hóa rõ

Trong toán học, “\(f(a)\) không xác định” nghĩa là hàm bộ phận không gán phần tử nào của tập đích tại \(a\). Trong chương trình, việc không có kết quả bình thường có thể xuất hiện dưới nhiều hình thức:

- Đầu vào vi phạm tiền điều kiện.
- Phép tính phát sinh lỗi.
- Chương trình không kết thúc.

Những hành vi này không giống nhau về thực thi. Một mô hình chỉ ghi quan hệ đầu vào–đầu ra bình thường có thể bỏ qua các khác biệt ấy; nếu bài toán cần phân biệt, phải đưa chúng vào đặc tả.

Có thể dùng kiểu kết quả phân nhánh:

\[
Result(B,E)=\{Success(b)\mid b\in B\}
\cup\{Error(e)\mid e\in E\}.
\]

Một chương trình kết thúc và trả đúng một nhánh `Success` hoặc `Error` cho mọi đầu vào có thể được mô hình hóa bằng hàm toàn phần vào tập đích mới. Điều đó không có nghĩa mọi đầu vào đều thành công.

Tính toàn phần là sự xác định trên miền được khai báo, không phải lời khẳng định mọi kết quả đều thuộc nhánh thành công của nghiệp vụ.

## 11. Tiền điều kiện và tính toàn phần tương đối với miền

Xét phép chia hai số thực:

\[
div(a,b)=a/b.
\]

Nếu miền đầu vào là \(\mathbb R\times\mathbb R\), đây là hàm bộ phận với miền thực sự:

\[
D=\{(a,b)\in\mathbb R^2\mid b\ne0\}.
\]

Có hai hợp đồng tự nhiên:

1. Hàm toàn phần \(D\to\mathbb R\), với tiền điều kiện mẫu khác \(0\).
2. Hàm toàn phần \(\mathbb R^2\to Result(\mathbb R,E)\), trả kết quả thành công hoặc lỗi có nhãn.

Hai hợp đồng có miền hoặc tập đích khác nhau. Không nên chỉ ghi một công thức chia rồi để người đọc tự đoán cách xử lý \(b=0\).

Tương tự, một hàm được gọi là “toàn phần trên đầu vào hợp lệ” phải nêu rõ tập đầu vào hợp lệ. Nếu không, khẳng định dễ che mất chính điều kiện giới hạn miền.

## 12. Liên hệ với đệ quy và chứng minh kết thúc

Xét mã giả trên số nguyên toán học:

```text
function factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
```

Trên miền \(\mathbb N=\{0,1,2,\ldots\}\), mỗi lời gọi giảm \(n\) một đơn vị và đến cơ sở \(0\). Kết hợp chứng minh theo quy nạp, có thể chứng minh thuật toán kết thúc và trả \(n!\) cho mọi đầu vào trong miền đó.

Nếu miền đầu vào được đổi thành toàn \(\mathbb Z\) mà giữ nguyên mã, một đầu vào âm tiếp tục giảm và không chạm cơ sở \(0\). Trong mô hình đệ quy lý tưởng này, nó không cho kết quả tại những đầu vào âm.

Điều đó cho thấy chứng minh toàn phần của một chương trình cần gắn với miền và một lập luận kết thúc. Việc công thức đúng khi chương trình trả về chỉ là tính đúng từng phần, chưa tự bảo đảm mọi đầu vào trong miền đều được gán kết quả bởi chương trình.

Hàm bộ phận và tính đúng từng phần là hai khái niệm liên quan nhưng khác nhau: một khái niệm mô tả nơi hàm có giá trị, khái niệm kia mô tả điều được bảo đảm nếu chương trình kết thúc.

## 13. Các trường hợp tập rỗng

### 13.1. Miền đầu vào rỗng

Có đúng một hàm từ \(\varnothing\) đến \(B\): đồ thị rỗng. Nó toàn phần, vì không có đầu vào nào thiếu giá trị.

Kết luận vẫn đúng khi \(B=\varnothing\). Hàm rỗng từ tập rỗng đến tập rỗng là toàn phần.

### 13.2. Miền không rỗng, tập đích rỗng

Nếu \(A\ne\varnothing\), không có hàm toàn phần \(A\to\varnothing\), vì mỗi đầu vào cần một đầu ra nhưng tập đích không có phần tử.

Vẫn có hàm bộ phận \(A\rightharpoonup\varnothing\): đồ thị rỗng, không xác định tại mọi đầu vào.

### 13.3. Đồ thị rỗng chưa cho biết có toàn phần không

Đồ thị \(\varnothing\) là toàn phần nếu miền khai báo rỗng, nhưng không toàn phần nếu miền khai báo không rỗng. Vì vậy, cần giữ thông tin miền bên cạnh tập cặp.

## 14. Những nhầm lẫn thường gặp

### 14.1. Chỉ nhìn công thức mà bỏ qua miền

\(1/x\) toàn phần trên miền số thực khác \(0\), nhưng bộ phận nếu miền đang xét là toàn số thực.

### 14.2. Coi không xác định là một giá trị thông thường

Muốn trả `None`, lỗi có nhãn hoặc giá trị mặc định, cần đưa chúng vào hợp đồng và tập đích thích hợp.

### 14.3. Nhầm thiếu đầu ra với nhiều đầu ra

Hàm bộ phận cho phép không có đầu ra tại một số điểm, nhưng không cho hai đầu ra khác nhau tại cùng một điểm.

### 14.4. Nhầm toàn phần với toàn ánh

Toàn phần nói về việc bao phủ đầu vào. Toàn ánh nói về việc nhận mọi giá trị của tập đích.

### 14.5. Rút gọn rồi âm thầm mở rộng miền

Khử một thừa số có thể tạo công thức đơn giản hơn trên miền ban đầu, nhưng không tự bổ sung giá trị tại những điểm bị loại.

### 14.6. Quên miền của bước sau khi hợp thành

Muốn tính \(g(f(a))\), việc \(f(a)\) tồn tại chưa đủ. Giá trị đó còn phải thuộc \(dom(g)\).

## 15. Bài tập có lời giải

### Bài 1: Phân loại theo miền

Hàm \(f(x)=1/x\) là toàn phần hay bộ phận nếu miền khai báo là \(\mathbb R\)? Nếu miền là \(\mathbb R\setminus\{0\}\)?

**Lời giải:** bộ phận ở cách khai báo thứ nhất, vì thiếu giá trị tại \(0\); toàn phần ở cách khai báo thứ hai.

### Bài 2: Kiểm tra tính duy nhất

Tập cặp \(\{(1,a),(1,b)\}\), với \(a\ne b\), có biểu diễn hàm bộ phận từ \(\{1,2\}\) đến \(\{a,b\}\) không?

**Lời giải:** không. Đầu vào \(1\) có hai đầu ra khác nhau. Hàm bộ phận chỉ cho phép thiếu giá trị, không cho phép mất tính duy nhất.

### Bài 3: Tính tập giá trị

Cho \(f:\{1,2,3\}\rightharpoonup\{a,b,c\}\), đồ thị \(\{(1,a),(3,a)\}\). Tìm \(dom(f)\), \(ran(f)\), và cho biết có toàn phần không.

**Lời giải:** \(dom(f)=\{1,3\}\), \(ran(f)=\{a\}\). Hàm không toàn phần trên miền đã khai báo vì thiếu giá trị tại \(2\).

### Bài 4: Miền của hợp thành

Cho \(f(x)=1/x\), \(g(y)=\sqrt y\), xét trên số thực. Tại \(x=-1\), vì sao \(g(f(x))\) không xác định?

**Lời giải:** \(f(-1)=-1\) có nghĩa, nhưng \(-1\notin dom(g)=[0,\infty)\). Bước thứ hai không cho giá trị thực.

### Bài 5: Hai công thức có cùng hàm không?

So sánh \((x^2-1)/(x-1)\) với \(x+1\), đều có miền khai báo \(\mathbb R\).

**Lời giải:** chúng bằng nhau với \(x\ne1\), nhưng hàm bộ phận thứ nhất không xác định tại \(1\), còn hàm thứ hai có giá trị \(2\). Hai miền xác định khác nhau, nên không là cùng hàm bộ phận.

### Bài 6: Some của tập rỗng

`Some(empty_set)` có đồng nghĩa `None` không?

**Lời giải:** không. Trường hợp đầu có kết quả hợp lệ là tập rỗng; trường hợp sau biểu thị không có giá trị theo kiểu kết quả. Nhãn phân biệt hai tình huống.

### Bài 7: Hàm rỗng

Đồ thị rỗng từ \(A=\{1\}\) đến \(B=\varnothing\) có toàn phần không? Nếu đổi \(A=\varnothing\) thì sao?

**Lời giải:** với \(A=\{1\}\), không toàn phần vì \(1\) thiếu đầu ra. Với \(A=\varnothing\), hàm rỗng toàn phần vì không có đầu vào nào cần gán.

### Bài 8: Toàn phần hay toàn ánh?

Hàm \(f:\mathbb Z\to\mathbb Z\), \(f(n)=0\), có toàn phần không? Có toàn ánh không?

**Lời giải:** toàn phần, vì mọi đầu vào có đúng một đầu ra là \(0\). Không toàn ánh, vì những số nguyên khác \(0\) không được nhận làm giá trị.

## 16. Điều cần giữ khi đặc tả hàm

Tính duy nhất là yêu cầu chung của cả hàm toàn phần lẫn hàm bộ phận. Tính toàn phần bổ sung việc có đầu ra cho mọi phần tử của miền đã khai báo. Vì vậy, mỗi phát biểu về toàn phần phải gắn với một miền cụ thể.

Khi xây hợp đồng, hãy nêu rõ đầu vào hợp lệ, miền thực sự xác định và cách biểu diễn tình huống không có giá trị. Khi rút gọn hoặc hợp thành, giữ nguyên các điều kiện miền. Với chương trình, chứng minh kết quả đúng cần đi cùng chứng minh kết thúc nếu muốn bảo đảm toàn bộ đầu vào trong miền đều được xử lý.