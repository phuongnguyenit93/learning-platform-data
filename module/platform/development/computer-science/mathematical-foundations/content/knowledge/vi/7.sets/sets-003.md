# Hợp, giao, hiệu và phần bù

Trong khoa học máy tính, ta thường cần kết hợp hoặc lọc nhiều nhóm đối tượng: tìm người dùng thuộc ít nhất một nhóm quyền, tìm bản ghi đồng thời thỏa hai điều kiện, loại bỏ những phần tử đã xử lý, hoặc xác định các đối tượng chưa xuất hiện trong một tập đã cho. Lý thuyết tập hợp cung cấp bốn phép toán cơ bản để mô tả những thao tác này: **hợp**, **giao**, **hiệu** và **phần bù**.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh và toán rời rạc. Nắm vững các phép toán tập hợp giúp mô hình hóa dữ liệu, chuyển điều kiện logic thành thao tác trên tập, chứng minh các tính chất và hiểu các phép lọc, truy vấn trong thuật toán.

## 1. Ôn lại khái niệm tập hợp

**Tập hợp** là một nhóm các đối tượng được xem như một chỉnh thể. Mỗi đối tượng trong tập được gọi là một **phần tử**. Nếu \(x\) là phần tử của tập \(A\), ta viết \(x\in A\); nếu không phải phần tử, ta viết \(x\notin A\).

Ví dụ:

\[
A=\{1,2,3,4,5\},\qquad B=\{2,4,6\}.
\]

Ta có \(2\in A\), \(6\in B\), nhưng \(6\notin A\). Thứ tự liệt kê phần tử không làm thay đổi tập hợp, và một phần tử chỉ được tính một lần:

\[
\{1,2,2,3\}=\{1,2,3\}.
\]

Hai tập hợp bằng nhau khi chúng có cùng các phần tử. Một cách kiểm tra là chứng minh mỗi tập chứa tập còn lại:

\[
A=B\iff (A\subseteq B)\land(B\subseteq A).
\]

Trong bài học này, \(U\) ký hiệu **tập vũ trụ** (universal set), tức miền đối tượng đang được xét. Khi nói đến phần bù, phải xác định rõ tập vũ trụ vì một phần tử chỉ có thể được xem là “ở ngoài \(A\)” trong phạm vi \(U\) đã chọn.

## 2. Phép hợp

**Hợp** của hai tập \(A\) và \(B\), ký hiệu \(A\cup B\), là tập gồm các phần tử thuộc \(A\), thuộc \(B\), hoặc thuộc cả hai:

\[
A\cup B=\{x\mid x\in A\lor x\in B\}.
\]

Điều kiện thành viên tương ứng:

\[
x\in A\cup B\iff (x\in A)\lor(x\in B).
\]

Ví dụ với:

\[
A=\{1,2,3,4,5\},\quad B=\{2,4,6\},
\]

ta có:

\[
A\cup B=\{1,2,3,4,5,6\}.
\]

Các phần tử \(2\) và \(4\) xuất hiện trong cả hai tập nhưng chỉ được liệt kê một lần trong hợp. Phép hợp không phải phép nối hai danh sách có thể giữ lại phần tử trùng; kết quả vẫn là một tập hợp.

Trong một hệ thống dữ liệu, nếu \(A\) là tập người dùng có quyền đọc và \(B\) là tập người dùng có quyền ghi, thì \(A\cup B\) là nhóm người dùng có ít nhất một trong hai quyền.

## 3. Phép giao

**Giao** của hai tập \(A\) và \(B\), ký hiệu \(A\cap B\), là tập gồm các phần tử đồng thời thuộc cả hai tập:

\[
A\cap B=\{x\mid x\in A\land x\in B\}.
\]

Điều kiện thành viên:

\[
x\in A\cap B\iff (x\in A)\land(x\in B).
\]

Với hai tập ở trên:

\[
A\cap B=\{2,4\}.
\]

Trong ví dụ quyền truy cập, \(A\cap B\) là nhóm người dùng vừa có quyền đọc vừa có quyền ghi. Phép giao thường tương ứng với việc kết hợp nhiều điều kiện bắt buộc bằng phép hội logic.

Nếu hai tập không có phần tử chung, giao của chúng là **tập rỗng**:

\[
A\cap B=\varnothing.
\]

Hai tập được gọi là rời nhau khi giao của chúng bằng tập rỗng.

## 4. Phép hiệu

**Hiệu** của \(A\) và \(B\), ký hiệu \(A\setminus B\), là tập gồm các phần tử thuộc \(A\) nhưng không thuộc \(B\):

\[
A\setminus B=\{x\mid x\in A\land x\notin B\}.
\]

Điều kiện thành viên:

\[
x\in A\setminus B\iff (x\in A)\land(x\notin B).
\]

Với ví dụ:

\[
A\setminus B=\{1,3,5\},
\qquad
B\setminus A=\{6\}.
\]

Phép hiệu **không có tính giao hoán**: nói chung \(A\setminus B\neq B\setminus A\). Thứ tự hai tập có ý nghĩa: tập đứng trước cung cấp các phần tử ban đầu, tập đứng sau xác định phần tử cần loại bỏ.

Trong xử lý dữ liệu, nếu \(A\) là tập đơn hàng đã thanh toán và \(B\) là tập đơn hàng đã hoàn tiền, thì \(A\setminus B\) là các đơn hàng đã thanh toán nhưng chưa hoàn tiền.

## 5. Phép phần bù

Cho tập vũ trụ \(U\) và tập con \(A\subseteq U\). **Phần bù của \(A\) trong \(U\)**, ký hiệu \(A^c\) hoặc \(U\setminus A\), là tập gồm những phần tử thuộc \(U\) nhưng không thuộc \(A\):

\[
A^c=U\setminus A=\{x\in U\mid x\notin A\}.
\]

Điều kiện thành viên:

\[
x\in A^c\iff (x\in U)\land(x\notin A).
\]

Ví dụ, chọn:

\[
U=\{1,2,3,4,5,6,7,8\},\quad A=\{1,2,3,4,5\}.
\]

Khi đó:

\[
A^c=\{6,7,8\}.
\]

Phần bù luôn được hiểu tương đối với tập vũ trụ. Nếu đổi \(U\), phần bù có thể thay đổi dù \(A\) không đổi. Chẳng hạn, với \(U'=\{1,2,3,4,5,6\}\), phần bù của cùng tập \(A\) chỉ là \(\{6\}\).

Phần bù có thể được xem là trường hợp đặc biệt của hiệu:

\[
A^c=U\setminus A.
\]

Do đó, mọi phần tử trong phần bù đều phải thuộc tập vũ trụ đã công bố.

## 6. Ví dụ tổng hợp

Cho:

\[
\begin{aligned}
U&=\{1,2,3,4,5,6,7,8\},\\
A&=\{1,2,3,4,5\},\\
B&=\{2,4,6\}.
\end{aligned}
\]

Các phép toán cho kết quả:

| Phép toán | Kết quả |
|---|---|
| \(A\cup B\) | \(\{1,2,3,4,5,6\}\) |
| \(A\cap B\) | \(\{2,4\}\) |
| \(A\setminus B\) | \(\{1,3,5\}\) |
| \(B\setminus A\) | \(\{6\}\) |
| \(A^c\) trong \(U\) | \(\{6,7,8\}\) |
| \(B^c\) trong \(U\) | \(\{1,3,5,7,8\}\) |

Ta có thể kiểm tra một số quan hệ:

\[
A\setminus B=A\cap B^c=\{1,3,5\}.
\]

Và:

\[
(A\cup B)^c=\{7,8\}=A^c\cap B^c.
\]

Các kết quả này không chỉ đúng với ví dụ cụ thể; chúng là những luật tổng quát có thể chứng minh bằng cách xét một phần tử tùy ý.

## 7. Liên hệ giữa phép toán tập hợp và logic mệnh đề

Các phép toán tập hợp tương ứng trực tiếp với những phép toán logic trên điều kiện thành viên:

| Tập hợp | Logic của phần tử \(x\) | Ý nghĩa |
|---|---|---|
| \(A\cup B\) | \(x\in A\lor x\in B\) | Thuộc ít nhất một tập |
| \(A\cap B\) | \(x\in A\land x\in B\) | Thuộc cả hai tập |
| \(A\setminus B\) | \(x\in A\land\neg(x\in B)\) | Thuộc \(A\), không thuộc \(B\) |
| \(A^c\) trong \(U\) | \(x\in U\land\neg(x\in A)\) | Thuộc vũ trụ, không thuộc \(A\) |

Vì vậy, một đẳng thức tập hợp có thể được chứng minh bằng cách chuyển về điều kiện thành viên rồi dùng các luật logic.

Ví dụ, chứng minh:

\[
A\setminus B=A\cap B^c.
\]

Lấy phần tử \(x\) bất kỳ. Khi đó:

\[
\begin{aligned}
x\in A\setminus B
&\iff x\in A\land x\notin B\\
&\iff x\in A\land x\in B^c\\
&\iff x\in A\cap B^c.
\end{aligned}
\]

Hai tập có cùng phần tử, do đó chúng bằng nhau.

## 8. Các luật đại số của tập hợp

Các phép hợp, giao, hiệu và phần bù tuân theo những luật hữu ích khi biến đổi biểu thức.

### Giao hoán và kết hợp

\[
\begin{aligned}
A\cup B&=B\cup A,\\
A\cap B&=B\cap A,\\
(A\cup B)\cup C&=A\cup(B\cup C),\\
(A\cap B)\cap C&=A\cap(B\cap C).
\end{aligned}
\]

Thứ tự và cách nhóm các tập không làm thay đổi kết quả của phép hợp hoặc giao.

### Phân phối

\[
\begin{aligned}
A\cap(B\cup C)&=(A\cap B)\cup(A\cap C),\\
A\cup(B\cap C)&=(A\cup B)\cap(A\cup C).
\end{aligned}
\]

Hai luật này tương ứng với luật phân phối của phép hội và tuyển trong logic.

### Đồng nhất, lũy đẳng và hấp thụ

Với tập vũ trụ \(U\):

| Luật | Đẳng thức |
|---|---|
| Đồng nhất của hợp | \(A\cup\varnothing=A\) |
| Đồng nhất của giao | \(A\cap U=A\) |
| Thống trị bởi \(U\) | \(A\cup U=U\) |
| Thống trị bởi tập rỗng | \(A\cap\varnothing=\varnothing\) |
| Lũy đẳng | \(A\cup A=A\), \(A\cap A=A\) |
| Hấp thụ | \(A\cup(A\cap B)=A\) |
| Hấp thụ | \(A\cap(A\cup B)=A\) |

### Luật phần bù

\[
\begin{aligned}
A\cup A^c&=U,\\
A\cap A^c&=\varnothing,\\
(A^c)^c&=A,\\
\varnothing^c&=U,\\
U^c&=\varnothing.
\end{aligned}
\]

Các luật về phần bù luôn giả định phần bù được xét trong cùng tập vũ trụ \(U\).

## 9. Luật De Morgan

Hai luật De Morgan mô tả cách phần bù phân phối qua hợp và giao:

\[
\boxed{(A\cup B)^c=A^c\cap B^c}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c}
\]

Có thể hiểu luật thứ nhất như sau: một phần tử không thuộc hợp \(A\cup B\) khi và chỉ khi nó không thuộc \(A\) **và** cũng không thuộc \(B\). Luật thứ hai nói rằng một phần tử không thuộc giao \(A\cap B\) khi và chỉ khi nó không thuộc \(A\) **hoặc** không thuộc \(B\).

Chứng minh luật thứ hai bằng điều kiện thành viên:

\[
\begin{aligned}
x\in(A\cap B)^c
&\iff x\notin A\cap B\\
&\iff \neg(x\in A\land x\in B)\\
&\iff (x\notin A)\lor(x\notin B)\\
&\iff x\in A^c\cup B^c,
\end{aligned}
\]

với \(x\in U\) trong toàn bộ lập luận. Vì hai vế có cùng phần tử, hai tập bằng nhau.

Các luật De Morgan rất hữu ích khi đảo điều kiện lọc dữ liệu. Ví dụ, “không thuộc nhóm có quyền đọc và ghi” tương đương với “không có quyền đọc hoặc không có quyền ghi”.

## 10. Phép hiệu và phần bù trong lọc dữ liệu

Giả sử một hệ thống có tập \(U\) gồm tất cả tài khoản. Đặt:

- \(A\): các tài khoản đang hoạt động.
- \(B\): các tài khoản đã xác minh email.
- \(C\): các tài khoản có quyền quản trị.

Ta có thể mô tả các nhóm:

- Tài khoản vừa hoạt động vừa xác minh: \(A\cap B\).
- Tài khoản hoạt động hoặc đã xác minh: \(A\cup B\).
- Tài khoản hoạt động nhưng chưa xác minh: \(A\setminus B\).
- Tài khoản chưa hoạt động: \(A^c=U\setminus A\).
- Tài khoản hoạt động, đã xác minh và chưa có quyền quản trị: \((A\cap B)\setminus C\).

Các biểu thức này có thể chuyển thành truy vấn hoặc bộ lọc:

~~~sql
-- Tài khoản đang hoạt động và đã xác minh email
SELECT *
FROM accounts
WHERE active = TRUE
  AND email_verified = TRUE;

-- Tài khoản đang hoạt động nhưng chưa xác minh email
SELECT *
FROM accounts
WHERE active = TRUE
  AND email_verified = FALSE;
~~~

Trong ví dụ này, tập \(U\) là miền tài khoản được hệ thống xem xét. Cần xác định cách xử lý giá trị **NULL** trong cơ sở dữ liệu vì logic ba giá trị của SQL có thể khiến điều kiện **= FALSE** không tương đương với phủ định Boolean thông thường cho mọi bản ghi. Khi mô hình hóa bằng tập hợp cổ điển, ta giả định mỗi phần tử có trạng thái thành viên rõ ràng; khi triển khai truy vấn, phải tính đến ngữ nghĩa của hệ quản trị dữ liệu.

## 11. Số lượng phần tử và nguyên lý bao hàm – loại trừ

Với tập hữu hạn \(A\), ký hiệu \(|A|\) là số phần tử của tập. Số phần tử của hợp hai tập hữu hạn được tính bởi:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Ta trừ \(|A\cap B|\) vì các phần tử chung đã bị đếm hai lần khi cộng \(|A|\) và \(|B|\).

Ví dụ: một nhóm có \(20\) người biết Java, \(15\) người biết Python và \(8\) người biết cả hai. Số người biết ít nhất một ngôn ngữ là:

\[
20+15-8=27.
\]

Nếu \(A\subseteq U\) và \(U\) hữu hạn, số phần tử của phần bù là:

\[
|A^c|=|U|-|A|.
\]

Với ba tập hữu hạn, công thức bao hàm – loại trừ là:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

Công thức này cộng các tập riêng lẻ, trừ những giao đôi bị đếm thừa, rồi cộng lại giao ba vì nó đã bị trừ quá nhiều lần.

## 12. Phân biệt các phép toán và lỗi thường gặp

| Phép toán | Câu hỏi cần đặt ra | Lỗi dễ mắc |
|---|---|---|
| \(A\cup B\) | Phần tử thuộc \(A\) hoặc \(B\)? | Chỉ lấy phần tử chung |
| \(A\cap B\) | Phần tử có mặt trong cả hai? | Lấy mọi phần tử của hai tập |
| \(A\setminus B\) | Thuộc \(A\) nhưng không thuộc \(B\)? | Đảo thứ tự thành \(B\setminus A\) |
| \(A^c\) | Thuộc \(U\) nhưng không thuộc \(A\)? | Không xác định tập vũ trụ |

Một số lưu ý:

- Hợp và giao có tính giao hoán; hiệu thì không.
- \(A\setminus B\) không có nghĩa là xóa tập \(B\) khỏi một tập lưu trữ tại chỗ; đây là phép tạo ra tập kết quả gồm các phần tử thỏa điều kiện.
- Phần bù luôn phụ thuộc tập vũ trụ. Viết \(A^c\) mà không có ngữ cảnh về \(U\) có thể gây mơ hồ.
- Trong tập hợp, phần tử trùng chỉ xuất hiện một lần. Nếu cần giữ số lần xuất hiện, phải dùng đa tập (multiset) hoặc danh sách thay vì tập hợp thông thường.
- Luật De Morgan đổi phép hợp thành giao và ngược lại khi lấy phần bù; không chỉ thêm dấu phủ định vào từng phần tử của biểu thức.

## 13. Bài tập tự kiểm tra

Cho tập vũ trụ:

\[
U=\{1,2,3,4,5,6,7,8,9,10\},
\]

và:

\[
A=\{1,2,3,4,5,6\},\qquad B=\{2,4,6,8\}.
\]

**Bài 1.** Tính \(A\cup B\) và \(A\cap B\).

**Bài 2.** Tính \(A\setminus B\) và \(B\setminus A\). Hai kết quả có bằng nhau không?

**Bài 3.** Tính \(A^c\) và \(B^c\) trong \(U\).

**Bài 4.** Kiểm tra luật De Morgan \((A\cup B)^c=A^c\cap B^c\) bằng cách liệt kê hai vế.

**Bài 5.** Một lớp có \(30\) sinh viên, \(18\) người học Java, \(16\) người học Python và \(10\) người học cả hai. Có bao nhiêu sinh viên học ít nhất một trong hai ngôn ngữ? Có bao nhiêu người không học ngôn ngữ nào trong hai ngôn ngữ đó?

### Đáp án gợi ý

1. \(A\cup B=\{1,2,3,4,5,6,8\}\); \(A\cap B=\{2,4,6\}\).
2. \(A\setminus B=\{1,3,5\}\); \(B\setminus A=\{8\}\). Hai tập không bằng nhau.
3. \(A^c=\{7,8,9,10\}\); \(B^c=\{1,3,5,7,9,10\}\).
4. \((A\cup B)^c=\{7,9,10\}\) và \(A^c\cap B^c=\{7,9,10\}\), nên hai vế bằng nhau.
5. Số sinh viên học ít nhất một ngôn ngữ là \(18+16-10=24\). Số người không học ngôn ngữ nào là \(30-24=6\).

## Kết luận

Hợp lấy các phần tử thuộc ít nhất một tập, giao lấy các phần tử chung, hiệu giữ phần tử của tập thứ nhất sau khi loại phần tử thuộc tập thứ hai, còn phần bù lấy các phần tử trong tập vũ trụ không thuộc tập đang xét. Các phép toán này liên hệ trực tiếp với phép tuyển, hội và phủ định trong logic. Khi xác định đúng miền, điều kiện thành viên và các luật đại số, ta có thể biến đổi biểu thức tập hợp, kiểm tra tính chất, đếm phần tử và mô hình hóa các thao tác lọc dữ liệu trong khoa học máy tính.
