# Hàm toàn phần và hàm bộ phận

Trong toán học và khoa học máy tính, một hàm mô tả cách gán đầu ra cho đầu vào. Khi mô hình hóa một phép tính hoặc một thao tác trong chương trình, cần xác định rõ đầu vào nào được chấp nhận, đầu ra thuộc miền nào và trường hợp nào không tạo ra giá trị. Từ đó xuất hiện hai khái niệm quan trọng: **hàm toàn phần** và **hàm bộ phận**.

Hàm toàn phần có một đầu ra xác định cho mọi phần tử trong miền xác định đã công bố. Hàm bộ phận chỉ được định nghĩa trên một phần của tập đầu vào; với các phần tử còn lại, giá trị của hàm không được xác định. Phân biệt hai loại hàm giúp đặc tả chính xác phép toán, kiểm tra điều kiện đầu vào và lập luận về tính đúng đắn của chương trình.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, nơi người học dùng ký hiệu và cấu trúc toán học để mô hình hóa dữ liệu, quan hệ và thuật toán. Ta sẽ xem hàm như một quan hệ đặc biệt, xác định điều kiện toàn phần và bộ phận, rồi liên hệ với phép tính và chương trình.

## 1. Hàm là một quan hệ có tính duy nhất

Cho hai tập hợp \(A\) và \(B\). Một hàm từ \(A\) đến \(B\), ký hiệu:

\[
f:A\to B
\]

là một quy tắc gán cho mỗi phần tử \(a\in A\) đúng một phần tử \(b\in B\). Ta viết \(b=f(a)\).

Có hai yêu cầu độc lập:

1. **Tồn tại đầu ra:** với mỗi \(a\in A\), phải có ít nhất một \(b\in B\) sao cho \(f(a)=b\).
2. **Đầu ra duy nhất:** với mỗi \(a\in A\), không thể có hai đầu ra khác nhau cùng được gán cho \(a\).

Có thể biểu diễn hàm bằng tập các cặp có thứ tự:

\[
G_f=\{(a,f(a))\mid a\in A\}\subseteq A\times B
\]

Tập \(G_f\) được gọi là đồ thị của hàm. Trong ngữ cảnh này, “đồ thị của hàm” là tập cặp đầu vào-đầu ra, không nhất thiết là đường cong vẽ trên mặt phẳng tọa độ.

Nhìn dưới dạng quan hệ, một tập \(G\subseteq A\times B\) là đồ thị của một hàm toàn phần từ \(A\) đến \(B\) khi:

- Mỗi phần tử \(a\in A\) xuất hiện ở vị trí thứ nhất trong ít nhất một cặp.
- Nếu \((a,b_1)\in G\) và \((a,b_2)\in G\), thì \(b_1=b_2\).

Điều kiện thứ nhất bảo đảm mọi đầu vào đều có kết quả; điều kiện thứ hai bảo đảm kết quả không mơ hồ.

Ví dụ, với \(A=\{1,2,3\}\), \(B=\{a,b,c\}\), tập:

\[
G=\{(1,a),(2,b),(3,b)\}
\]

là đồ thị của một hàm toàn phần từ \(A\) đến \(B\). Hai đầu vào 2 và 3 cùng cho đầu ra \(b\) vẫn hợp lệ; hàm yêu cầu mỗi đầu vào có đúng một đầu ra, chứ không yêu cầu các đầu ra phải khác nhau.

Ngược lại:

\[
G'=\{(1,a),(1,b),(2,c)\}
\]

không phải đồ thị của một hàm vì đầu vào 1 có hai đầu ra khác nhau và đầu vào 3 không có đầu ra.

## 2. Hàm toàn phần

Một hàm \(f:A\to B\) là **toàn phần** (total function) khi nó được xác định với mọi phần tử của \(A\). Nói cách khác, miền xác định của hàm bằng toàn bộ tập nguồn:

\[
\operatorname{dom}(f)=A
\]

Mỗi đầu vào trong \(A\) có đúng một giá trị đầu ra trong \(B\).

Ví dụ, hàm:

\[
f:\mathbb{Z}\to\mathbb{Z},\qquad f(n)=2n+1
\]

là toàn phần vì với mọi số nguyên \(n\), biểu thức \(2n+1\) đều xác định và là một số nguyên.

Một ví dụ khác:

\[
g:\mathbb{R}\to\mathbb{R},\qquad g(x)=x^2
\]

cũng là toàn phần. Mọi số thực đều có bình phương là một số thực.

### 2.1. Tập nguồn và tập đích phải được công bố rõ

Ký hiệu \(f:A\to B\) không chỉ cho biết công thức tính. Nó còn khẳng định mọi phần tử của \(A\) đều được nhận làm đầu vào và mọi giá trị trả về đều thuộc \(B\).

Chẳng hạn:

\[
f:\mathbb{Z}\to\mathbb{Z},\qquad f(n)=n^2
\]

là toàn phần. Nếu đổi tập đích thành tập số nguyên âm:

\[
f:\mathbb{Z}\to\mathbb{Z}_{<0},\qquad f(n)=n^2
\]

thì cách khai báo này không xác định một hàm từ \(\mathbb{Z}\) đến \(\mathbb{Z}_{<0}\), vì bình phương không thuộc tập số nguyên âm.

Vì vậy, khi kiểm tra một hàm toàn phần, phải xác minh cả hai điều:

- Công thức có xác định với mọi đầu vào thuộc \(A\) hay không?
- Giá trị thu được có luôn thuộc tập đích \(B\) hay không?

Một công thức có thể tính được nhưng không phải là hàm từ tập nguồn đến tập đích đã khai báo nếu kết quả nằm ngoài tập đích.

### 2.2. Toàn phần không có nghĩa là phủ hết tập đích

Hàm toàn phần yêu cầu mọi đầu vào đều có đầu ra. Nó không yêu cầu mọi phần tử của tập đích đều được đạt tới.

Với:

\[
f:\mathbb{Z}\to\mathbb{Z},\qquad f(n)=n^2
\]

hàm được xác định cho mọi số nguyên, nhưng không có đầu ra âm. Ảnh của hàm là:

\[
\operatorname{Im}(f)=\{0,1,4,9,16,\ldots\}
\]

Đây chỉ là một tập con của \(\mathbb{Z}\). Hàm toàn phần có thể không toàn ánh; tính toàn phần và tính toàn ánh là hai thuộc tính khác nhau.

Cũng cần phân biệt toàn phần với đơn ánh. Hàm \(f(n)=n^2\) trên \(\mathbb{Z}\) không đơn ánh vì \(f(2)=f(-2)=4\), nhưng vẫn là hàm toàn phần.

## 3. Hàm bộ phận

Một **hàm bộ phận** (partial function) từ \(A\) đến \(B\) chỉ được định nghĩa trên một tập con \(D\subseteq A\). Ta thường ký hiệu:

\[
f:A\rightharpoonup B
\]

Tập \(D\) được gọi là miền xác định thực sự (domain of definition) của hàm bộ phận và được ký hiệu là \(D_f\). Cụ thể:

\[
D_f=\{a\in A\mid \exists b\in B,\ (a,b)\in G_f\}\subseteq A
\]

Với mọi \(a\in D_f\), hàm gán đúng một giá trị \(f(a)\in B\). Với \(a\in A\setminus D_f\), giá trị \(f(a)\) không được định nghĩa.

Đồ thị của hàm bộ phận vẫn là một tập cặp:

\[
G_f=\{(a,b)\in A\times B\mid b=f(a)\text{ được xác định}\}
\]

Điều kiện duy nhất vẫn phải được giữ: một đầu vào không thể có hai đầu ra khác nhau. Khác biệt so với hàm toàn phần là có thể có đầu vào trong \(A\) không xuất hiện trong bất kỳ cặp nào của đồ thị.

Ví dụ, xét quy tắc:

\[
f:\mathbb{R}\rightharpoonup\mathbb{R},\qquad f(x)=\frac{1}{x}
\]

Quy tắc này không xác định tại \(x=0\), nên miền xác định thực sự là:

\[
D_f=\mathbb{R}\setminus\{0\}
\]

Với mọi \(x\ne0\), có đúng một giá trị \(1/x\). Do đó đây là hàm bộ phận từ \(\mathbb{R}\) đến \(\mathbb{R}\).

Nếu khai báo miền nguồn ngay từ đầu là \(\mathbb{R}\setminus\{0\}\), ta có thể viết:

\[
f:\mathbb{R}\setminus\{0\}\to\mathbb{R},\qquad f(x)=\frac{1}{x}
\]

Khi đó cùng quy tắc tính trở thành hàm toàn phần trên miền nguồn đã thu hẹp. Việc một hàm là toàn phần hay bộ phận phụ thuộc vào tập nguồn được công bố, không chỉ phụ thuộc vào hình thức công thức.

### 3.1. Ví dụ căn bậc hai

Quy tắc lấy căn bậc hai thực trong miền số thực:

\[
s:\mathbb{R}\rightharpoonup\mathbb{R},\qquad s(x)=\sqrt{x}
\]

chỉ xác định với \(x\ge0\). Vì vậy:

\[
D_s=[0,+\infty)
\]

Nếu chọn tập nguồn là \([0,+\infty)\) và tập đích cũng là \([0,+\infty)\), ta có thể viết:

\[
s:[0,+\infty)\to[0,+\infty)
\]

và \(s(x)=\sqrt{x}\) là hàm toàn phần theo khai báo mới.

Cùng một quy tắc tính có thể được mô tả là hàm bộ phận trên một tập nguồn rộng hoặc hàm toàn phần trên một tập nguồn đã giới hạn phù hợp.

### 3.2. Ví dụ phép chia số nguyên

Cho hai đầu vào là các số nguyên \(a,b\). Quy tắc:

\[
q(a,b)=\frac{a}{b}
\]

không xác định trong số học thông thường khi \(b=0\). Nếu muốn mô hình hóa phép chia, có thể chọn miền:

\[
D_q=\{(a,b)\in\mathbb{Z}\times\mathbb{Z}\mid b\ne0\}
\]

Nếu tập đích là \(\mathbb{Q}\), phép chia:

\[
q:D_q\to\mathbb{Q},\qquad q(a,b)=\frac{a}{b}
\]

là toàn phần trên \(D_q\). Nếu xem tập nguồn là toàn bộ \(\mathbb{Z}\times\mathbb{Z}\), quy tắc chia cho 0 sẽ tạo ra một hàm bộ phận.

Ví dụ này cho thấy cần tách rõ miền nguồn của phép toán và điều kiện mà công thức có nghĩa.

## 4. So sánh hàm toàn phần và hàm bộ phận

| Tiêu chí | Hàm toàn phần \(f:A\to B\) | Hàm bộ phận \(f:A\rightharpoonup B\) |
|---|---|---|
| Miền xác định | Bằng toàn bộ \(A\) | Là một tập con \(D_f\subseteq A\) |
| Đầu ra với mỗi phần tử trong miền xác định | Có đúng một đầu ra | Có đúng một đầu ra |
| Đầu vào ngoài miền xác định | Không có vì miền bằng \(A\) | Hàm không được định nghĩa tại đó |
| Đồ thị quan hệ | Mỗi \(a\in A\) xuất hiện đúng một lần ở vị trí đầu | Mỗi \(a\in D_f\) xuất hiện đúng một lần; phần tử ngoài \(D_f\) không xuất hiện |
| Ví dụ | \(f(n)=2n+1\) trên \(\mathbb{Z}\) | \(g(x)=1/x\) trên \(\mathbb{R}\) |

Điểm chung quan trọng: cả hai đều có tính duy nhất của đầu ra. Một quan hệ cho phép cùng đầu vào liên hệ với nhiều đầu ra khác nhau không phải hàm, dù nó có thể được gọi là quan hệ hai ngôi.

## 5. Miền xác định, tập đích và ảnh của hàm

Ba khái niệm này cần được phân biệt:

- **Tập nguồn** \(A\): tập đầu vào được công bố trong kiểu của hàm.
- **Tập đích** \(B\): tập mà mọi giá trị đầu ra phải thuộc.
- **Ảnh** \(\operatorname{Im}(f)\): tập các giá trị thực sự được hàm tạo ra.

Với hàm toàn phần \(f:A\to B\):

\[
\operatorname{Im}(f)=\{f(a)\mid a\in A\}\subseteq B
\]

Với hàm bộ phận có miền xác định \(D_f\subseteq A\):

\[
\operatorname{Im}(f)=\{f(a)\mid a\in D_f\}\subseteq B
\]

Ví dụ, hàm toàn phần \(f:\mathbb{Z}\to\mathbb{Z}\), \(f(n)=2n\) có ảnh là tập các số nguyên chẵn. Tập đích là toàn bộ \(\mathbb{Z}\), nhưng ảnh không bao gồm số nguyên lẻ.

Với hàm bộ phận \(g:\mathbb{R}\rightharpoonup\mathbb{R}\), \(g(x)=1/x\), miền xác định là \(\mathbb{R}\setminus\{0\}\). Ảnh của hàm cũng là \(\mathbb{R}\setminus\{0\}\), vì mọi số thực khác 0 đều có thể viết thành \(1/x\) với một \(x\ne0\).

Không nên dùng từ “miền giá trị” mà không xác định đang nói đến tập đích hay ảnh, vì hai tập này có thể khác nhau.

## 6. Kiểm tra một quan hệ có phải hàm hay không

Cho \(R\subseteq A\times B\). Để xác định \(R\) là đồ thị của hàm toàn phần từ \(A\) đến \(B\), cần kiểm tra:

\[
\forall a\in A,\ \exists!b\in B:\ (a,b)\in R
\]

Ký hiệu \(\exists!b\) nghĩa là tồn tại duy nhất một \(b\) thỏa mãn điều kiện.

Để \(R\) là đồ thị của hàm bộ phận từ \(A\) đến \(B\), cần kiểm tra:

\[
\forall a\in A,\quad
\text{có nhiều nhất một }b\in B\text{ sao cho }(a,b)\in R
\]

Miền xác định thực sự là tập các \(a\in A\) có ít nhất một cặp trong \(R\).

Ví dụ, cho:

\[
A=\{1,2,3\},\qquad B=\{a,b,c\}
\]

và:

\[
R=\{(1,a),(2,b)\}
\]

Đây là đồ thị của một hàm bộ phận với miền xác định \(\{1,2\}\). Nó không phải hàm toàn phần từ \(A\) đến \(B\), vì đầu vào 3 chưa có đầu ra.

Nếu thêm \((3,c)\), ta được một hàm toàn phần. Nếu thay bằng:

\[
R'=\{(1,a),(1,b),(2,c)\}
\]

thì \(R'\) không phải đồ thị của hàm bộ phận, vì đầu vào 1 có hai đầu ra khác nhau.

Quy trình kiểm tra nên tách hai câu hỏi: có đầu ra hay không và có nhiều hơn một đầu ra hay không. Hàm toàn phần phải đạt cả hai với mọi đầu vào; hàm bộ phận chỉ yêu cầu tính duy nhất ở những đầu vào thuộc miền xác định.

## 7. Biến một hàm bộ phận thành hàm toàn phần

Có hai cách thường gặp, tùy mục tiêu mô hình hóa.

### 7.1. Thu hẹp tập nguồn

Nếu một quy tắc chỉ có nghĩa trên tập con \(D\subseteq A\), ta có thể khai báo hàm với tập nguồn chính là \(D\):

\[
f:D\to B
\]

Nếu quy tắc được xác định tại mọi phần tử của \(D\), nó là hàm toàn phần trên miền đã thu hẹp.

Ví dụ, \(f(x)=1/x\) là hàm toàn phần:

\[
f:\mathbb{R}\setminus\{0\}\to\mathbb{R}
\]

Cách này thích hợp khi đầu vào không hợp lệ nằm ngoài phạm vi mà ứng dụng cho phép.

### 7.2. Mở rộng tập đích để biểu diễn trường hợp không có kết quả

Trong lập trình, đôi khi ta muốn một thao tác luôn trả về một giá trị, kể cả khi phép tính không cho kết quả. Có thể mở rộng tập đích bằng một kiểu biểu diễn trường hợp thiếu kết quả.

Ví dụ, thay vì mô tả phép tra cứu bộ phận:

\[
lookup:Key\rightharpoonup Value
\]

ta có thể định nghĩa hàm toàn phần:

\[
lookupOption:Key\to Option(Value)
\]

Trong đó:

- \(Some(v)\) biểu thị tìm thấy giá trị \(v\).
- \(None\) biểu thị không có kết quả.

Minh họa:

~~~text
function lookup(key):
    if key exists:
        return Some(value)
    else:
        return None
~~~

Với cách thiết kế này, mọi khóa đều nhận một kết quả thuộc kiểu Option, nhưng kết quả đó có thể là Some hoặc None. Việc không tìm thấy được biểu diễn thành một giá trị rõ ràng thay vì để hàm không xác định.

Cách làm tương tự xuất hiện với các kiểu Optional, Maybe, Option, kiểu kết quả Result hoặc các kiểu dữ liệu đại diện cho thành công và thất bại. Một hàm trả về Result<Value, Error> vẫn có thể là hàm toàn phần nếu mọi đầu vào đều tạo ra đúng một giá trị Result, kể cả khi giá trị đó mô tả lỗi.

Cần phân biệt hàm toán học bộ phận với một hàm chương trình có thể ném ngoại lệ hoặc không kết thúc. Ngoại lệ, lỗi và không kết thúc là hành vi thực thi; để mô hình hóa chúng chính xác, cần xác định rõ kiểu kết quả và ngữ nghĩa của chương trình.

## 8. Hạn chế miền và mở rộng hàm

Cho hàm \(f:A\to B\) và một tập con \(C\subseteq A\). **Hạn chế** của \(f\) trên \(C\), ký hiệu \(f|_C\), là hàm chỉ giữ lại đầu vào thuộc \(C\):

\[
f|_C:C\to B,\qquad f|_C(x)=f(x)
\]

Nếu \(f\) là hàm toàn phần trên \(A\), thì \(f|_C\) là hàm toàn phần trên \(C\). Nếu \(f\) là hàm bộ phận trên \(A\) với miền xác định \(D_f\), thì miền xác định của hạn chế là \(C\cap D_f\).

Ví dụ, hàm \(f:\mathbb{Z}\to\mathbb{Z}\), \(f(n)=n^2\) có thể được hạn chế trên tập số nguyên dương:

\[
f|_{\mathbb{Z}_{>0}}:\mathbb{Z}_{>0}\to\mathbb{Z}_{\ge0}
\]

Một hàm \(g:C\to B\) được gọi là mở rộng của \(f:D\to B\) khi \(D\subseteq C\) và \(g(x)=f(x)\) với mọi \(x\in D\). Hàm mở rộng phải giữ nguyên giá trị trên miền cũ; các giá trị mới chỉ được bổ sung cho đầu vào ngoài miền cũ.

Ví dụ, quy tắc \(1/x\) trên \(\mathbb{R}\setminus\{0\}\) không thể được mở rộng thành hàm \(\mathbb{R}\to\mathbb{R}\) bằng cách chỉ chọn một giá trị tùy ý tại 0 mà vẫn giữ nguyên ý nghĩa phép chia nghịch đảo thông thường. Nếu cần một hàm toàn phần, phải thay đổi mô hình hoặc tập đích, chẳng hạn dùng kiểu kết quả có biểu diễn trường hợp không xác định.

## 9. Hợp thành của các hàm bộ phận

Với hai hàm toàn phần:

\[
f:A\to B,\qquad g:B\to C
\]

hợp thành \(g\circ f:A\to C\) được xác định bởi:

\[
(g\circ f)(x)=g(f(x))
\]

Vì \(f\) luôn trả về phần tử của \(B\), và \(g\) được định nghĩa trên toàn bộ \(B\), hợp thành cũng toàn phần trên \(A\).

Với hàm bộ phận, cần kiểm tra thêm miền xác định. Giả sử:

\[
f:A\rightharpoonup B,\qquad
g:B\rightharpoonup C
\]

có các miền xác định \(D_f\subseteq A\) và \(D_g\subseteq B\). Hợp thành chỉ xác định tại những \(x\) mà:

1. \(f(x)\) được xác định, tức \(x\in D_f\).
2. Giá trị \(f(x)\) thuộc miền xác định của \(g\), tức \(f(x)\in D_g\).

Do đó:

\[
D_{g\circ f}=
\{x\in D_f\mid f(x)\in D_g\}
\]

Ví dụ, đặt:

\[
f:\mathbb{R}\to\mathbb{R},\quad f(x)=x-2
\]

và:

\[
g:\mathbb{R}\rightharpoonup\mathbb{R},\quad g(y)=\frac{1}{y}
\]

Hàm \(f\) toàn phần trên \(\mathbb{R}\), còn \(g\) không xác định tại 0. Vì vậy:

\[
(g\circ f)(x)=\frac{1}{x-2}
\]

chỉ xác định khi \(x\ne2\). Miền xác định của hợp thành là \(\mathbb{R}\setminus\{2\}\).

Một lỗi thường gặp là chỉ kiểm tra \(f(x)\) có xác định hay không mà quên kiểm tra đầu ra đó có nằm trong miền xác định của \(g\) hay không.

## 10. Hàm toàn phần và bộ phận trong chương trình

Một hàm chương trình có thể được xem như một mô hình toán học, nhưng cần phân biệt hợp đồng đầu vào, kết quả và hành vi thực thi.

### 10.1. Phép tính có điều kiện đầu vào

Xét hàm tính trung bình:

\[
avg(S)=\frac{\sum_{x\in S}x}{|S|}
\]

Nếu \(S\) là tập số thực hữu hạn, công thức không xác định khi \(S=\varnothing\) vì mẫu số bằng 0. Có thể mô hình hóa theo hai cách:

- Chỉ cho phép đầu vào là tập hữu hạn không rỗng. Khi đó hàm trung bình là toàn phần trên miền đầu vào đã giới hạn.
- Cho phép mọi tập hữu hạn, nhưng định nghĩa hàm bộ phận với miền xác định là các tập không rỗng.

Trong chương trình, một lựa chọn khác là trả về None khi tập rỗng. Khi đó thao tác có thể được mô hình hóa thành hàm toàn phần trả về kiểu tùy chọn.

### 10.2. Tra cứu phần tử trong mảng

Một thao tác truy cập phần tử mảng theo chỉ số thường có điều kiện:

\[
0\le i<n
\]

nếu mảng có \(n\) phần tử và chỉ số bắt đầu từ 0. Nếu mô hình hóa thao tác đọc phần tử là:

\[
read:Array\times\mathbb{Z}\rightharpoonup Element
\]

thì hàm bộ phận chỉ xác định trên các cặp mảng-chỉ số hợp lệ.

Một API có thể thay bằng kết quả tường minh:

~~~text
read(array, index) -> Option<Element>
~~~

Khi đó mọi cặp đầu vào đều nhận một giá trị Option: Some(element) nếu chỉ số hợp lệ, None nếu chỉ số không hợp lệ.

### 10.3. Tính kết thúc và hàm bộ phận trong lý thuyết tính toán

Trong lý thuyết tính toán, một chương trình có thể được xem là tính một hàm bộ phận nếu nó trả về giá trị trên một số đầu vào và không trả về giá trị trên những đầu vào khác. Trường hợp không trả về có thể do chương trình không kết thúc.

Điều này khác với một hàm bộ phận trong mô hình toán học trừu tượng, nơi ta chỉ xác định rõ tập đầu vào mà hàm có giá trị. Khi thiết kế phần mềm, cần mô tả rõ đầu vào ngoài miền sẽ bị từ chối, tạo lỗi, trả về giá trị thiếu hay có thể không kết thúc. Những hành vi này không nên bị gộp thành một khái niệm mơ hồ.

## 11. Các nghĩa vụ khi đặc tả và chứng minh một hàm

Khi xác định một quy tắc có phải hàm từ \(A\) đến \(B\) hay không, có thể tách các nghĩa vụ sau:

**Nghĩa vụ 1 — Đầu ra thuộc tập đích.** Với mọi đầu vào hợp lệ, giá trị trả về phải thuộc \(B\).

**Nghĩa vụ 2 — Tính duy nhất.** Với cùng một đầu vào, không thể có hai đầu ra khác nhau.

**Nghĩa vụ 3 — Tính toàn phần (nếu yêu cầu).** Với mọi \(a\in A\), phải tồn tại một đầu ra. Nếu chỉ chứng minh được điều này trên \(D\subseteq A\), ta có một hàm bộ phận trên \(A\), hoặc một hàm toàn phần khi chọn \(D\) làm tập nguồn.

**Nghĩa vụ 4 — Miền xác định rõ ràng.** Nếu hàm bộ phận, phải nêu điều kiện chính xác để \(f(a)\) có nghĩa.

Ví dụ, với quy tắc \(f(x)=\sqrt{x}\):

- Nếu tập nguồn là \(\mathbb{R}\), cần chỉ ra miền xác định là \(x\ge0\); quy tắc là bộ phận trên \(\mathbb{R}\).
- Nếu tập nguồn là \([0,+\infty)\) và tập đích là \([0,+\infty)\), quy tắc là hàm toàn phần.
- Nếu tập đích được khai báo là \(\mathbb{Z}\) nhưng đầu vào là số thực không âm bất kỳ, kết quả không luôn thuộc tập đích; khai báo đó không hợp lệ.

Việc tách các nghĩa vụ giúp phát hiện lỗi đặc tả trước khi triển khai.

## 12. Những nhầm lẫn thường gặp

1. **Nhầm toàn phần với toàn ánh:** toàn phần nói mọi đầu vào có kết quả; toàn ánh nói mọi phần tử tập đích được đạt tới.
2. **Nhầm toàn phần với đơn ánh:** đầu ra của các đầu vào khác nhau có thể trùng nhau mà hàm vẫn toàn phần.
3. **Chỉ nhìn công thức mà quên tập nguồn:** \(1/x\) là bộ phận trên \(\mathbb{R}\), nhưng toàn phần trên \(\mathbb{R}\setminus\{0\}\).
4. **Quên tập đích:** một công thức có thể xác định với mọi đầu vào nhưng trả về giá trị nằm ngoài tập đích đã khai báo.
5. **Cho rằng hàm bộ phận có thể có nhiều đầu ra:** hàm bộ phận vẫn phải có tính duy nhất tại mọi đầu vào thuộc miền xác định.
6. **Nhầm tập đích với ảnh:** ảnh chỉ gồm các giá trị thực sự được tạo ra, có thể nhỏ hơn tập đích.
7. **Coi lỗi chương trình và giá trị không xác định là một:** ngoại lệ, kết quả lỗi, không kết thúc và miền toán học không xác định cần được mô hình hóa riêng.
8. **Hợp thành mà không kiểm tra miền:** đầu ra của hàm thứ nhất phải thuộc miền xác định của hàm thứ hai.
9. **Không nói rõ điều kiện đầu vào:** người dùng API không biết khi nào phép toán hợp lệ và phải xử lý trường hợp nào.

## 13. Quy trình mô hình hóa một phép tính bằng hàm

Khi thiết kế hoặc phân tích một phép tính, hãy làm theo trình tự:

1. **Xác định tập nguồn:** đầu vào có thể thuộc miền nào?
2. **Xác định tập đích:** kết quả phải thuộc kiểu hoặc tập nào?
3. **Viết quy tắc ánh xạ:** đầu vào nào được gán với đầu ra nào?
4. **Kiểm tra tính duy nhất:** một đầu vào có thể tạo ra hai kết quả hợp lệ khác nhau không?
5. **Kiểm tra tính toàn phần:** mọi đầu vào trong tập nguồn có tạo ra kết quả không?
6. **Nếu bộ phận, mô tả miền xác định:** viết điều kiện đầu vào làm cho phép tính có nghĩa.
7. **Phân biệt tập đích và ảnh:** xác định những giá trị nào thực sự có thể được tạo ra.
8. **Xác định cách biểu diễn trường hợp ngoài miền:** loại đầu vào, trả về giá trị tùy chọn, báo lỗi hay hành vi khác.
9. **Với hợp thành, kiểm tra miền của từng bước:** đầu ra của bước trước phải nằm trong miền xác định của bước sau.

## Kết luận

Hàm toàn phần từ \(A\) đến \(B\) gán đúng một đầu ra trong \(B\) cho mọi phần tử của \(A\). Hàm bộ phận vẫn bảo đảm tính duy nhất, nhưng chỉ được định nghĩa trên một tập con của \(A\). Vì vậy, tính toàn phần phụ thuộc vào tập nguồn được công bố và điều kiện xác định của quy tắc, không chỉ phụ thuộc vào biểu thức tính.

Trong khoa học máy tính, phân biệt hai loại hàm giúp mô tả phép chia, căn bậc hai, tra cứu mảng, API và các phép tính có điều kiện đầu vào. Khi đặc tả một hàm, cần nêu rõ tập nguồn, tập đích, miền xác định và ảnh; khi hợp thành các hàm bộ phận, phải kiểm tra miền của từng bước. Những điều này tạo cơ sở để xây dựng chương trình có hợp đồng đầu vào-đầu ra rõ ràng và lập luận đúng đắn về hành vi của nó.
