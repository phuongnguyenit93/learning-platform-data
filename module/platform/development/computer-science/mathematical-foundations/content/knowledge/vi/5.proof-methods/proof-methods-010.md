# Bác bỏ phát biểu bằng phản ví dụ

Trong toán học, một phát biểu tổng quát thường khẳng định rằng một tính chất đúng với mọi đối tượng thuộc một miền xác định. Để bác bỏ phát biểu như vậy, ta chỉ cần tìm một đối tượng nằm trong miền nhưng không thỏa tính chất được nêu. Đối tượng đó được gọi là **phản ví dụ**.

Phản ví dụ là một công cụ chứng minh có sức mạnh đặc biệt: một trường hợp vi phạm đủ bác bỏ một khẳng định phổ quát, dù khẳng định đó đúng với rất nhiều trường hợp khác. Tuy nhiên, phản ví dụ phải thỏa đúng các giả thiết và miền áp dụng của phát biểu. Một trường hợp nằm ngoài phạm vi hoặc không thỏa tiền đề không thể dùng để bác bỏ kết luận.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Giải thích phản ví dụ và vai trò của nó trong chứng minh toán học.
- Bác bỏ phát biểu phổ quát bằng một đối tượng cụ thể vi phạm tính chất.
- Tìm phản ví dụ cho phát biểu có điều kiện bằng cách giữ đúng tiền đề và làm sai kết luận.
- Phân biệt cách bác bỏ phát biểu phổ quát, tồn tại và duy nhất.
- Dùng phản ví dụ để phân tích thuật toán, đặc tả, dữ liệu và kết quả kiểm thử.

## 1. Phản ví dụ là gì?

Giả sử một phát biểu có dạng:

\[
\forall x\in D,\ P(x).
\]

Phát biểu này khẳng định tính chất \(P(x)\) đúng với mọi phần tử \(x\) thuộc miền \(D\).

Một phần tử \(a\) là **phản ví dụ** nếu:

\[
a\in D\qquad\text{và}\qquad P(a)=F.
\]

Nói cách khác, \(a\) thuộc đúng miền đang xét nhưng không thỏa tính chất được khẳng định. Khi tìm được một phản ví dụ, ta có thể kết luận:

\[
\neg\left(\forall x\in D,\ P(x)\right)
\]

hay tương đương:

\[
\exists x\in D,\ \neg P(x).
\]

Đây là lý do một phản ví dụ đủ bác bỏ phát biểu phổ quát. Phát biểu “mọi phần tử đều có tính chất \(P\)” thất bại ngay khi tồn tại một phần tử không có tính chất đó.

### 1.1. Ví dụ đơn giản

Xét phát biểu:

“Mọi số nguyên tố đều là số lẻ.”

Số 2 là số nguyên tố nhưng không phải số lẻ. Ta có:

\[
2\in\mathbb{P},\qquad 2\text{ là số chẵn}.
\]

Vì vậy, số 2 là phản ví dụ và phát biểu trên sai.

Lưu ý rằng có rất nhiều số nguyên tố lẻ như 3, 5, 7, 11. Những ví dụ đó không làm phát biểu trở thành đúng, vì chỉ cần một số nguyên tố không lẻ là đủ bác bỏ từ “mọi”.

### 1.2. Phản ví dụ phải nằm trong miền xác định

Xét phát biểu:

“Mọi số tự nhiên đều không âm.”

Nếu miền \(D=\mathbb{N}=\{0,1,2,\ldots\}\), phát biểu đúng. Giá trị \(n=-1\) không thể dùng làm phản ví dụ, dù \(-1\) không thỏa tính chất không âm, vì \(-1\notin D\).

Nếu thay miền bằng số nguyên \(\mathbb{Z}\), phát biểu trở thành:

\[
\forall n\in\mathbb{Z},\quad n\geq0.
\]

Lúc này \(n=-1\) thuộc miền và không thỏa kết luận \(n\geq0\), nên \(-1\) là phản ví dụ. Cùng một tính chất có thể đúng hoặc sai tùy theo miền được nêu trong phát biểu.

Ví dụ này nhấn mạnh rằng việc tìm phản ví dụ cần dựa vào miền và điều kiện toán học thực sự, không phải chỉ thử một giá trị có vẻ đặc biệt.

## 2. Phản ví dụ cho phát biểu có điều kiện

Nhiều phát biểu không chỉ nói \(P(x)\) đúng với mọi \(x\), mà có dạng:

\[
\forall x\in D,\quad A(x)\to B(x).
\]

Câu này nói rằng với mọi đối tượng thuộc miền, nếu điều kiện \(A(x)\) đúng thì kết luận \(B(x)\) cũng đúng.

Một phản ví dụ phải thỏa mãn đồng thời:

\[
a\in D,\qquad A(a)=T,\qquad B(a)=F.
\]

Nếu \(A(a)\) sai thì phép kéo theo \(A(a)\to B(a)\) vẫn đúng trong logic cổ điển, bất kể \(B(a)\) đúng hay sai. Do đó, một đối tượng không thỏa tiền đề không thể bác bỏ phát biểu có điều kiện.

### 2.1. Ví dụ: tích bằng không

Xét phát biểu:

“Với mọi số thực \(a,b\), nếu \(ab=0\) thì \(a=0\).”

Dạng ký hiệu:

\[
\forall a,b\in\mathbb{R},\quad ab=0\to a=0.
\]

Chọn:

\[
a=1,\qquad b=0.
\]

Khi đó:

\[
ab=1\cdot0=0
\]

nên tiền đề đúng, nhưng \(a=0\) sai vì \(a=1\). Đây là phản ví dụ hợp lệ.

Tính chất đúng phải là:

\[
\forall a,b\in\mathbb{R},\quad ab=0\to(a=0\lor b=0).
\]

Ví dụ này cho thấy khi bác bỏ một mệnh đề kéo theo, phải giữ cho điều kiện trước “nếu” đúng và làm kết luận sau “thì” sai.

### 2.2. Ví dụ: bình phương là số chẵn

Xét phát biểu:

“Nếu bình phương của một số nguyên là số chẵn thì số nguyên đó là số lẻ.”

Dạng ký hiệu:

\[
\forall n\in\mathbb{Z},\quad
2\mid n^2\to 2\nmid n.
\]

Chọn \(n=2\):

\[
n^2=4
\]

là số chẵn, nhưng \(n=2\) cũng là số chẵn, không phải số lẻ. Tiền đề đúng và kết luận sai, nên \(n=2\) là phản ví dụ.

Một phát biểu đúng gần với nội dung trên là: nếu bình phương của một số nguyên là số chẵn thì số nguyên đó cũng là số chẵn.

## 3. Phản ví dụ trong các lĩnh vực toán học

Phản ví dụ có thể xuất hiện trong số học, đại số, hình học, giải tích, tập hợp và nghiên cứu hàm. Mỗi lĩnh vực có những dạng đối tượng đặc biệt thường giúp tìm trường hợp vi phạm.

### 3.1. Số học: kiểm tra tính chẵn lẻ và chia hết

Xét phát biểu:

“Tổng của hai số nguyên lẻ luôn là số lẻ.”

Chọn hai số lẻ 1 và 3:

\[
1+3=4.
\]

Kết quả là số chẵn, nên phát biểu sai.

Có thể dùng định nghĩa số lẻ để xác định tính chất đúng thực sự:

\[
a=2m+1,\qquad b=2n+1,\qquad m,n\in\mathbb{Z}.
\]

Khi đó:

\[
a+b=2(m+n+1),
\]

nên tổng là số chẵn. Phản ví dụ đã bác bỏ khẳng định ban đầu; lập luận đại số cho thấy tính chất đúng thực sự là tổng hai số lẻ luôn chẵn.

### 3.2. Đại số: kiểm tra quy tắc biến đổi

Xét phát biểu:

“Nếu \(a^2=b^2\) thì \(a=b\) với mọi số thực \(a,b\).”

Chọn:

\[
a=2,\qquad b=-2.
\]

Ta có:

\[
a^2=4=b^2
\]

nhưng \(a\ne b\). Đây là phản ví dụ.

Điều kiện \(a^2=b^2\) chỉ cho phép kết luận:

\[
a=b\quad\text{hoặc}\quad a=-b.
\]

Khi biến đổi phương trình hoặc rút gọn biểu thức, phản ví dụ giúp phát hiện bước suy luận đã bỏ mất một trường hợp nghiệm.

### 3.3. Hình học: kiểm tra khẳng định về mọi hình

Xét phát biểu:

“Với mọi tam giác, luôn có ít nhất hai cạnh bằng nhau.”

Một tam giác có độ dài ba cạnh 3, 4 và 5 là tam giác hợp lệ vì:

\[
3+4>5,\qquad 3+5>4,\qquad 4+5>3.
\]

Ba cạnh khác nhau nên tam giác này là tam giác thường, không cân. Nó là phản ví dụ cho phát biểu trên.

Khi tìm phản ví dụ hình học, cần kiểm tra hình được chọn có thực sự tồn tại và thỏa các điều kiện của đối tượng. Chẳng hạn, ba độ dài tùy ý chưa chắc tạo thành một tam giác; phải thỏa bất đẳng thức tam giác.

### 3.4. Giải tích: phân biệt tính liên tục và khả vi

Xét phát biểu:

“Mọi hàm số liên tục đều khả vi tại mọi điểm.”

Xét hàm:

\[
f(x)=|x|.
\]

Hàm này liên tục tại \(x=0\), vì:

\[
\lim_{x\to0}|x|=0=f(0).
\]

Nhưng đạo hàm tại 0 không tồn tại. Đạo hàm trái và phải lần lượt là:

\[
f'_-(0)=-1,\qquad f'_+(0)=1.
\]

Hai giá trị không bằng nhau, nên đạo hàm tại 0 không tồn tại. Vì vậy, hàm \(f(x)=|x|\) là phản ví dụ cho phát biểu “mọi hàm liên tục đều khả vi”.

### 3.5. Tập hợp: kiểm tra quan hệ bao hàm

Xét phát biểu:

“Nếu \(A\cap B=A\) thì \(B\subseteq A\).”

Chọn:

\[
A=\{1\},\qquad B=\{1,2\}.
\]

Ta có:

\[
A\cap B=\{1\}=A
\]

nhưng \(B\not\subseteq A\), vì \(2\in B\) và \(2\notin A\). Do đó, đây là phản ví dụ.

Lưu ý: điều kiện \(A\cap B=A\) thực ra cho biết \(A\subseteq B\). Muốn có \(B\subseteq A\), cần thêm điều kiện phù hợp, chẳng hạn \(A=B\).

### 3.6. Hàm số: kiểm tra tính chất đơn ánh

Một hàm \(f:A\to B\) là đơn ánh nếu:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\to x_1=x_2.
\]

Xét hàm \(f:\mathbb{Z}\to\mathbb{Z}\) được xác định bởi:

\[
f(x)=x^2.
\]

Chọn \(x_1=2\), \(x_2=-2\). Ta có:

\[
f(2)=4=f(-2)
\]

nhưng \(2\ne-2\). Do đó, hàm bình phương trên tập số nguyên không đơn ánh.

Một hàm có thể đơn ánh khi miền bị giới hạn. Ví dụ \(f(x)=x^2\) đơn ánh trên miền số thực không âm. Vì vậy, miền xác định của hàm là một phần quan trọng của phát biểu cần kiểm tra.

## 4. Bác bỏ phát biểu tồn tại và phát biểu duy nhất

Không phải phát biểu nào cũng có thể bị bác bỏ bằng một phản ví dụ đơn lẻ theo cùng một cách. Cần nhận diện lượng từ của câu trước khi chọn phương pháp.

### 4.1. Phát biểu phổ quát

Phát biểu phổ quát có dạng:

\[
\forall x\in D,\ P(x).
\]

Để bác bỏ, chỉ cần tìm một phần tử:

\[
\exists a\in D,\ \neg P(a).
\]

Đây là trường hợp sử dụng phản ví dụ trực tiếp.

### 4.2. Phát biểu tồn tại

Phát biểu tồn tại có dạng:

\[
\exists x\in D,\ P(x).
\]

Để chứng minh phát biểu này đúng, chỉ cần đưa ra một **nhân chứng** \(a\in D\) thỏa \(P(a)\).

Ngược lại, một phần tử không thỏa \(P\) không thể bác bỏ phát biểu tồn tại, vì có thể còn một phần tử khác thỏa tính chất. Muốn bác bỏ phát biểu tồn tại, cần chứng minh:

\[
\forall x\in D,\ \neg P(x).
\]

Ví dụ, phát biểu “Tồn tại một số nguyên có bình phương bằng 2” sai. Việc thử \(0\), \(1\), \(2\) chưa đủ bác bỏ; cần chứng minh không có số nguyên nào có bình phương bằng 2.

### 4.3. Phát biểu duy nhất

Phát biểu “có đúng một đối tượng thỏa \(P\)” có dạng:

\[
\exists!x\in D,\ P(x).
\]

Nó bao gồm hai điều kiện:

1. Tồn tại ít nhất một đối tượng thỏa \(P\).
2. Không có hai đối tượng khác nhau cùng thỏa \(P\).

Để bác bỏ tính duy nhất, chỉ cần tìm hai đối tượng phân biệt \(a,b\) sao cho:

\[
a\ne b,\qquad P(a),\qquad P(b).
\]

Ví dụ, phát biểu “phương trình \(x^2=1\) có đúng một nghiệm thực” sai, vì cả \(x=1\) và \(x=-1\) đều là nghiệm và hai nghiệm khác nhau.

Tuy nhiên, nếu phát biểu sai vì không có nghiệm nào, việc bác bỏ phải chứng minh không tồn tại nhân chứng. Vì vậy, cần phân biệt phản ví dụ cho tính duy nhất với việc bác bỏ phần tồn tại.

## 5. Phản ví dụ và miền áp dụng của định lý

Một phản ví dụ chỉ có giá trị khi nó thuộc đúng miền mà phát biểu đang đề cập. Nhiều sai lầm trong chứng minh xuất phát từ việc bỏ qua miền, giả thiết hoặc điều kiện biên.

### 5.1. Không được chọn đối tượng ngoài miền

Xét phát biểu:

“Với mọi số tự nhiên \(n\geq1\), \(n^2\geq n\).”

Chọn \(n=-1\) không thể bác bỏ phát biểu, vì \(-1\) không thuộc miền số tự nhiên dương.

Muốn bác bỏ, phải tìm \(n\in\mathbb{N}\), \(n\geq1\), sao cho \(n^2<n\). Không có số nào như vậy, nên phát biểu đúng.

### 5.2. Không được bỏ qua tiền đề

Xét:

“Với mọi số nguyên \(n\), nếu \(n\) chia hết cho 4 thì \(n\) là số chẵn.”

Chọn \(n=3\) không phải phản ví dụ, vì 3 không chia hết cho 4. Tiền đề sai nên phát biểu kéo theo vẫn đúng với trường hợp này.

Muốn bác bỏ phải tìm số nguyên chia hết cho 4 nhưng không chẵn. Không có số như vậy, nên phát biểu đúng.

### 5.3. Kiểm tra điều kiện biên

Các giá trị nhỏ, bằng 0, âm hoặc ở biên miền thường giúp phát hiện phát biểu thiếu điều kiện.

Ví dụ, xét phát biểu:

“Với mọi số thực \(x\), \(x^2>x\).”

Chọn \(x=0\):

\[
0^2=0
\]

nên \(0>0\) sai. Đây là phản ví dụ. Chọn \(x=1\) cũng cho \(1>1\) sai. Phát biểu đúng cần giới hạn miền, chẳng hạn \(x>1\) hoặc \(x<0\) với bất đẳng thức phù hợp.

Không nên mặc định giá trị biên là ngoại lệ có thể bỏ qua. Nếu phát biểu không loại trừ chúng, chúng vẫn thuộc phạm vi cần kiểm tra.

## 6. Quy trình tìm phản ví dụ

Khi cần bác bỏ một phát biểu, có thể áp dụng quy trình sau để tránh thử giá trị tùy tiện.

### Bước 1: Viết lại phát biểu chính xác

Xác định:

- Miền đối tượng \(D\).
- Các giả thiết hoặc điều kiện đầu vào.
- Tính chất hoặc kết luận cần đúng.
- Phát biểu đang dùng lượng từ phổ quát, tồn tại hay duy nhất.

Ví dụ:

\[
\forall n\in\mathbb{Z},\quad n^2>n.
\]

Ở đây miền là số nguyên, không có giả thiết bổ sung.

### Bước 2: Xác định điều kiện để phát biểu sai

Với phát biểu phổ quát \(\forall x\in D,P(x)\), cần tìm:

\[
x\in D,\qquad \neg P(x).
\]

Với phát biểu có điều kiện \(\forall x\in D(A(x)\to B(x))\), cần tìm:

\[
x\in D,\qquad A(x),\qquad \neg B(x).
\]

Việc viết điều kiện sai giúp tập trung vào đúng trường hợp có khả năng bác bỏ.

### Bước 3: Thử các trường hợp đơn giản

Một số nhóm giá trị thường hữu ích:

- \(0\), \(1\), \(-1\).
- Số nhỏ nhất hoặc lớn nhất được phép.
- Số chẵn và số lẻ.
- Số âm và số dương.
- Hai giá trị bằng nhau hoặc đối nhau.
- Trường hợp tập rỗng, tập một phần tử hoặc hai phần tử.
- Mảng rỗng, mảng một phần tử, phần tử lặp hoặc dữ liệu đã sắp xếp ngược.

Đây là những gợi ý tìm kiếm, không phải bảo đảm rằng phản ví dụ luôn nằm trong các trường hợp nhỏ.

### Bước 4: Tính toán và kiểm tra từng điều kiện

Khi có một ứng viên \(a\), hãy xác nhận:

1. \(a\) có thuộc miền không?
2. \(a\) có thỏa mọi giả thiết không?
3. Tính chất cần chứng minh có thực sự sai tại \(a\) không?

Nếu bất kỳ điều kiện nào không thỏa, ứng viên đó không phải phản ví dụ.

### Bước 5: Trình bày kết luận

Một lời giải phản ví dụ rõ ràng thường có cấu trúc:

1. Nêu phát biểu cần bác bỏ.
2. Chọn đối tượng cụ thể.
3. Kiểm tra đối tượng thuộc miền và thỏa giả thiết.
4. Tính giá trị liên quan.
5. Chỉ ra kết luận bị vi phạm.
6. Kết luận phát biểu tổng quát là sai.

Ví dụ:

Xét phát biểu “Với mọi số nguyên \(n\), \(n^2>n\)”. Chọn \(n=1\), thuộc miền số nguyên. Khi đó \(n^2=1\), nên \(n^2>n\) trở thành \(1>1\), là sai. Vậy \(n=1\) là phản ví dụ và phát biểu đã cho sai.

## 7. Phản ví dụ trong khoa học máy tính

Trong khoa học máy tính, phản ví dụ giúp tìm đầu vào làm thuật toán thất bại, trạng thái vi phạm bất biến hoặc tình huống không thỏa đặc tả.

### 7.1. Phát hiện tiền điều kiện bị bỏ qua

Tìm kiếm nhị phân yêu cầu mảng đầu vào được sắp xếp. Nếu phát biểu “tìm kiếm nhị phân hoạt động đúng trên mọi mảng” được đưa ra mà không có điều kiện sắp xếp, ta có thể bác bỏ bằng mảng:

\[
A=[2,1],\qquad target=1.
\]

Với cách cài đặt tìm kiếm nhị phân thông thường, phần tử giữa ban đầu là 2. Vì \(2>1\), thuật toán loại bỏ nửa phải và có thể kết thúc mà không tìm thấy 1, dù phần tử này có ở vị trí thứ hai.

Đầu vào trên là phản ví dụ cho phát biểu không kèm điều kiện. Đặc tả đúng phải nêu tiền điều kiện mảng đã được sắp xếp theo thứ tự không giảm.

### 7.2. Phát hiện lỗi ở trường hợp biên

Giả sử một hàm tính trung bình được mô tả là “trả về trung bình cộng của mọi danh sách số”.

Danh sách rỗng là trường hợp cần xem xét. Công thức trung bình:

\[
\bar{x}=\frac{x_1+x_2+\cdots+x_n}{n}
\]

không xác định khi \(n=0\). Nếu đặc tả không loại trừ danh sách rỗng hoặc không quy định cách xử lý, hàm không thể đáp ứng yêu cầu như đã viết cho mọi danh sách.

Đây có thể là phản ví dụ cho đặc tả phổ quát “mọi danh sách đều có trung bình cộng được xác định”, hoặc là dấu hiệu đặc tả cần bổ sung miền đầu vào và cách xử lý trường hợp rỗng.

### 7.3. Phản ví dụ cho bất biến vòng lặp

Một bất biến vòng lặp là thuộc tính được kỳ vọng đúng tại những điểm nhất định trong quá trình thực thi. Nếu có một trạng thái đạt tới mà bất biến sai, trạng thái đó là phản ví dụ cho khẳng định bất biến.

Ví dụ, với thuật toán duyệt mảng, ta có thể phát biểu:

“Sau khi xử lý \(i\) phần tử đầu tiên, biến tổng bằng tổng của đúng \(i\) phần tử đó.”

Một phản ví dụ có thể xuất hiện nếu vòng lặp bắt đầu từ chỉ số sai, cộng trùng phần tử đầu hoặc bỏ sót phần tử cuối. Để chứng minh bất biến, cần kiểm tra nó đúng trước vòng lặp, được bảo toàn sau mỗi lần lặp và đủ để suy ra kết quả khi vòng lặp kết thúc.

### 7.4. Kiểm thử dựa trên thuộc tính

Trong kiểm thử dựa trên thuộc tính (property-based testing), người kiểm thử mô tả tính chất cần đúng trên một miền đầu vào rồi sinh nhiều đầu vào để tìm trường hợp vi phạm.

Ví dụ, với hàm sắp xếp \(sort(A)\), có thể kiểm tra các thuộc tính:

- Kết quả có cùng số phần tử với đầu vào.
- Kết quả chứa đúng các phần tử của đầu vào, kể cả số lần xuất hiện.
- Kết quả được sắp xếp không giảm.

Một đầu vào khiến một trong các thuộc tính sai là phản ví dụ thực nghiệm cho hàm trên miền đã xét. Công cụ kiểm thử thường cố gắng **thu nhỏ phản ví dụ** (shrinking) để tìm đầu vào đơn giản hơn nhưng vẫn làm thuộc tính thất bại. Đầu vào nhỏ giúp người phát triển hiểu nguyên nhân lỗi nhanh hơn.

Kiểm thử có thể tìm phản ví dụ nhưng việc không tìm thấy lỗi sau nhiều lần chạy không tự động chứng minh thuộc tính đúng với mọi đầu vào. Muốn có bảo đảm tổng quát, cần chứng minh hoặc dùng phương pháp xác minh phù hợp.

### 7.5. Phân biệt lỗi thuật toán với lỗi đặc tả

Một trường hợp không thỏa yêu cầu có thể cho thấy thuật toán sai, nhưng cũng có thể cho thấy yêu cầu đã mô tả sai miền áp dụng.

Ví dụ, tìm kiếm nhị phân thất bại trên mảng chưa sắp xếp không chứng minh thuật toán tìm kiếm nhị phân sai theo đặc tả chuẩn, vì tiền điều kiện của thuật toán đã bị vi phạm. Nó chỉ bác bỏ phát biểu rộng hơn rằng thuật toán hoạt động đúng với mọi mảng.

Khi phân tích phản ví dụ, hãy xác định đang kiểm tra:

- Tính đúng đắn của thuật toán theo tiền điều kiện đã nêu.
- Tính đầy đủ của đặc tả.
- Tính đúng đắn của chương trình cài đặt.
- Hay một thuộc tính của dữ liệu hoặc trạng thái hệ thống.

## 8. Phản ví dụ và các phương pháp chứng minh khác

Phản ví dụ thường được dùng để bác bỏ khẳng định, trong khi chứng minh trực tiếp, phản chứng và quy nạp thường được dùng để xác nhận khẳng định. Chúng bổ sung cho nhau trong quá trình lập luận.

| Mục tiêu | Phương pháp phù hợp | Điều cần chỉ ra |
|---|---|---|
| Bác bỏ \(\forall x\,P(x)\) | Phản ví dụ | Một \(a\) sao cho \(\neg P(a)\) |
| Chứng minh \(\exists x\,P(x)\) | Đưa ra nhân chứng | Một \(a\) sao cho \(P(a)\) |
| Bác bỏ \(A\to B\) | Phản ví dụ có điều kiện | \(A\) đúng và \(B\) sai |
| Chứng minh \(\forall x\,P(x)\) | Chứng minh tổng quát | \(P(a)\) với một đối tượng tùy ý trong miền |
| Chứng minh không tồn tại đối tượng | Chứng minh phủ định tồn tại | \(\forall x\,\neg P(x)\) |

Một phản ví dụ không thay thế chứng minh cho các phát biểu đúng. Nếu đã thử hàng nghìn trường hợp mà không thấy phản ví dụ, ta vẫn chưa có chứng minh tổng quát trừ khi miền hữu hạn đã được kiểm tra đầy đủ hoặc có lập luận bảo đảm.

Ngược lại, nếu tìm thấy một phản ví dụ hợp lệ, không cần tiếp tục kiểm tra những trường hợp khác để bác bỏ phát biểu phổ quát. Các trường hợp còn lại có thể hữu ích để tìm hiểu phạm vi đúng của tính chất, nhưng không thay đổi kết luận rằng phát biểu ban đầu sai.

## 9. Những lỗi thường gặp khi dùng phản ví dụ

**Chọn đối tượng ngoài miền.** Một số âm không thể bác bỏ phát biểu chỉ nói về số tự nhiên dương. Luôn kiểm tra miền trước khi tính toán.

**Không thỏa tiền đề.** Đối với phát biểu dạng nếu-thì, trường hợp làm tiền đề sai không phải phản ví dụ. Phải làm tiền đề đúng và kết luận sai.

**Chỉ đưa ví dụ đúng.** Một ví dụ thỏa tính chất không chứng minh tính chất đúng với mọi đối tượng. Muốn chứng minh phổ quát cần lập luận tổng quát.

**Nhầm phản ví dụ với nhân chứng tồn tại.** Một phần tử thỏa \(P\) chứng minh \(\exists xP(x)\), không bác bỏ nó. Một phần tử không thỏa \(P\) cũng không đủ bác bỏ phát biểu tồn tại.

**Không tính toán đầy đủ.** Cần chỉ ra giá trị cụ thể và xác nhận kết luận thực sự sai. Một ví dụ được nêu mà không kiểm tra điều kiện có thể không có sức thuyết phục.

**Bỏ qua giả thiết ẩn.** Một định lý có thể yêu cầu số nguyên dương, hàm liên tục, ma trận vuông hoặc mảng đã sắp xếp. Nếu bỏ qua giả thiết, ta có thể bác bỏ một phát biểu khác với phát biểu thực sự cần kiểm tra.

**Khái quát từ một phản ví dụ quá mức.** Một phản ví dụ bác bỏ phát biểu phổ quát đang xét, nhưng không tự chứng minh mệnh đề thay thế nào đúng. Sau khi bác bỏ, cần phát biểu lại điều kiện hoặc tính chất phù hợp và chứng minh riêng nếu cần.

## 10. Bài tập tự kiểm tra

Với mỗi phát biểu, hãy xác định miền, tìm phản ví dụ nếu có và giải thích vì sao trường hợp đó hợp lệ.

**Bài 1 — Số học.** “Mọi số nguyên tố đều lớn hơn 2.”

**Bài 2 — Chẵn lẻ.** “Tổng của hai số nguyên lẻ luôn là số lẻ.”

**Bài 3 — Đại số.** “Nếu \(a^2=b^2\) thì \(a=b\) với mọi số thực \(a,b\).”

**Bài 4 — Phát biểu có điều kiện.** “Với mọi số nguyên \(n\), nếu \(n^2\) là số chẵn thì \(n\) là số lẻ.”

**Bài 5 — Hình học.** “Với mọi tam giác, luôn có ít nhất hai cạnh bằng nhau.”

**Bài 6 — Hàm số.** “Hàm \(f:\mathbb{Z}\to\mathbb{Z}\), \(f(x)=x^2\), là đơn ánh.”

**Bài 7 — Tập hợp.** “Nếu \(A\cap B=A\) thì \(B\subseteq A\).”

**Bài 8 — Tồn tại.** “Tồn tại số nguyên \(n\) sao cho \(n^2=2\).” Một vài giá trị không thỏa có đủ bác bỏ phát biểu này không? Hãy nêu cách chứng minh thích hợp.

**Bài 9 — Thuật toán.** “Tìm kiếm nhị phân hoạt động đúng trên mọi mảng số nguyên.” Hãy đưa ra một đầu vào phản ví dụ nếu thuật toán không có tiền điều kiện sắp xếp.

**Bài 10 — Phân tích phạm vi.** Một thuật toán được chứng minh đúng với mọi mảng đã sắp xếp. Có thể dùng mảng chưa sắp xếp làm phản ví dụ cho định lý đó không? Giải thích.

**Đáp án gợi ý:**

1. Chọn số 2. Đây là số nguyên tố nhưng không lớn hơn 2.
2. Chọn \(1\) và \(3\). Tổng bằng \(4\), là số chẵn.
3. Chọn \(a=2,b=-2\). Bình phương bằng nhau nhưng hai số khác nhau.
4. Chọn \(n=2\). Bình phương bằng 4 là số chẵn nhưng \(n\) không lẻ.
5. Chọn tam giác có ba cạnh 3, 4 và 5. Các bất đẳng thức tam giác đều thỏa mãn nhưng ba cạnh khác nhau, nên đây là phản ví dụ.
6. Chọn \(x_1=2,x_2=-2\). Hai đầu vào khác nhau nhưng cùng cho kết quả 4, nên hàm không đơn ánh.
7. Chọn \(A=\{1\}\), \(B=\{1,2\}\). Khi đó \(A\cap B=A\) nhưng \(B\not\subseteq A\).
8. Không. Một số giá trị không thỏa không chứng minh không tồn tại số nguyên nào. Giả sử \(n^2=2\). Khi đó \(n^2\) chẵn nên \(n\) chẵn; đặt \(n=2k\), ta được \(4k^2=2\), hay \(2k^2=1\), vô lý vì vế trái chẵn còn vế phải lẻ. Do đó không có số nguyên \(n\) thỏa mãn.
9. Chọn mảng \([2,1]\), tìm giá trị 1. Với cách cài đặt nhị phân thông thường, thuật toán có thể loại bỏ nửa chứa giá trị cần tìm do mảng chưa sắp xếp.
10. Không. Mảng chưa sắp xếp nằm ngoài miền đầu vào của định lý, nên không thể bác bỏ định lý. Nó chỉ cho thấy không được bỏ tiền điều kiện sắp xếp khi áp dụng thuật toán.

## 11. Kết luận học tập

Phản ví dụ là một đối tượng cụ thể thỏa miền và giả thiết nhưng làm tính chất được khẳng định trở thành sai. Với phát biểu phổ quát, chỉ một phản ví dụ hợp lệ đã đủ bác bỏ. Với phát biểu có điều kiện, phải giữ tiền đề đúng và làm kết luận sai. Với phát biểu tồn tại hoặc duy nhất, cần xét đúng cấu trúc lượng từ trước khi chọn cách bác bỏ.

Trong khoa học máy tính, phản ví dụ giúp phát hiện đầu vào làm thuật toán thất bại, trạng thái vi phạm bất biến và điều kiện bị thiếu trong đặc tả. Một phản ví dụ tốt luôn đi kèm miền, giả thiết, phép tính và phần chỉ rõ kết luận bị vi phạm. Kỹ năng này giúp đánh giá lập luận một cách chặt chẽ và xây dựng những khẳng định chính xác hơn.
