# Chuyển câu tiếng Việt thành công thức logic

Một câu tiếng Việt thường lược bỏ miền đối tượng, dùng từ “một” với nhiều nghĩa hoặc để người đọc tự hiểu quan hệ giữa các vế. Công thức logic buộc ta làm rõ những điều đó: đang nói về ai, tính chất nào, có bao nhiêu đối tượng và điều kiện nào kéo theo điều kiện nào.

Ví dụ, “Mỗi người dùng có một quyền truy cập” có thể được hiểu là mỗi người có ít nhất một quyền hoặc mỗi người có đúng một quyền. Hai cách hiểu dẫn đến hai đặc tả khác nhau. Chọn đúng ký hiệu chỉ có ích sau khi ý nghĩa đã rõ.

Trong chương **Logic vị từ**, kỹ năng chuyển câu thành công thức là cầu nối giữa ngôn ngữ tự nhiên và lập luận toán học. Với nền tảng toán học cho khoa học máy tính, kỹ năng này giúp đọc yêu cầu, phát hiện chỗ thiếu rõ ràng, xây dựng điều kiện kiểm tra và diễn đạt tính đúng đắn của chương trình.

## 1. Bắt đầu từ ý nghĩa, không bắt đầu từ ký hiệu

Xét câu:

> Mọi sinh viên đã đăng ký đều được dự thi.

Trước khi viết công thức, cần xác định:

- Đối tượng được xét: sinh viên trong phạm vi nào, chẳng hạn sinh viên của một lớp.
- Tính chất thứ nhất: đã đăng ký kỳ thi đang xét.
- Tính chất thứ hai: được phép dự kỳ thi đó.
- Phạm vi khẳng định: mọi sinh viên trong miền đều phải đáp ứng quy tắc.
- Quan hệ điều kiện: đã đăng ký là điều kiện đủ để được dự thi theo đúng câu đã cho.

Nếu miền là tập sinh viên của lớp, đặt:

\[
R(x):\text{ “}x\text{ đã đăng ký kỳ thi”},
\qquad
E(x):\text{ “}x\text{ được dự thi”}.
\]

Công thức là:

\[
\forall x,\ R(x)\rightarrow E(x).
\]

Công thức này không nói người được dự thi nhất thiết đã đăng ký. Cũng không nói rằng mọi sinh viên thực sự đã đăng ký. Nếu những ý đó là yêu cầu bổ sung, cần viết chúng thành điều kiện bổ sung.

Một bản dịch tốt giữ đúng nội dung câu gốc, không tự thêm điều mà người viết cho là hợp lý trong thực tế.

## 2. Chuẩn bị bộ từ vựng logic

### 2.1. Miền đối tượng

Miền cho biết biến được phép nhận những đối tượng nào. Ví dụ:

- \(\mathbb Z\): các số nguyên.
- \(U\): người dùng của hệ thống.
- \(F\): các tệp trong một thư mục cụ thể.
- \(S\): sinh viên của một lớp.

Cùng một chuỗi ký hiệu có thể mang ý nghĩa khác nếu thay miền. Chẳng hạn:

\[
\exists x,\ x^2=2
\]

đúng trên miền số thực nhưng sai trên miền số nguyên. Vì thế, không nên để người đọc phải đoán miền.

### 2.2. Vị từ, quan hệ và hằng

Một vị từ biểu thị tính chất hoặc quan hệ:

| Ký hiệu | Ý nghĩa đã quy ước |
|---|---|
| \(Active(u)\) | Người dùng \(u\) đang hoạt động |
| \(Owns(u,f)\) | Người dùng \(u\) sở hữu tệp \(f\) |
| \(Enrolled(s,c)\) | Sinh viên \(s\) ghi danh khóa học \(c\) |
| \(Before(a,b)\) | Sự kiện \(a\) xảy ra trước sự kiện \(b\) |
| \(an\) | Một người cụ thể tên An |

Thứ tự đối số là một phần của định nghĩa. \(Owns(u,f)\) không có nghĩa giống \(Owns(f,u)\). Với một quan hệ không đối xứng như “xảy ra trước”, đảo đối số sẽ đảo ý nghĩa.

Hằng là tên của một đối tượng đã xác định. Biến như \(x,u,f\) là chỗ để lượng từ hoặc phép gán lựa chọn đối tượng. Không nên dùng cùng một ký hiệu vừa làm hằng vừa làm biến trong một bài dịch.

### 2.3. Một miền chung hay nhiều miền?

Có thể viết bằng lượng từ có giới hạn:

\[
\forall u\in U,\ \exists f\in F,\ Owns(u,f).
\]

Câu này nói mỗi người dùng sở hữu ít nhất một tệp. Biến \(u\) chạy trên \(U\), biến \(f\) chạy trên \(F\).

Nếu chỉ dùng một miền chung gồm nhiều loại đối tượng, phải bổ sung vị từ phân loại:

\[
\forall u,\ User(u)\rightarrow
\exists f,\ File(f)\land Owns(u,f).
\]

Hai cách ký hiệu đều có thể dùng nếu được giải thích nhất quán. Trong bài này, ký hiệu \(x\in S\) dưới lượng từ được dùng để giúp nhìn rõ miền từng biến.

## 3. Dịch các phép nối cơ bản

Giả sử \(A\) và \(B\) là những phát biểu đã được xác định rõ.

| Cấu trúc tiếng Việt | Công thức thường dùng |
|---|---|
| Không phải \(A\) | \(\neg A\) |
| \(A\) và \(B\) | \(A\land B\) |
| \(A\) hoặc \(B\), cho phép cả hai | \(A\lor B\) |
| Nếu \(A\) thì \(B\) | \(A\rightarrow B\) |
| \(A\) khi và chỉ khi \(B\) | \(A\leftrightarrow B\) |

Bảng này là điểm xuất phát. Từ trong câu tự nhiên không phải lúc nào cũng có một cách dịch cố định độc lập với ngữ cảnh.

### 3.1. “Hoặc” có cho phép cả hai không?

Phép tuyển \(A\lor B\) trong logic cổ điển là “hoặc” bao hàm: đúng khi ít nhất một vế đúng, kể cả khi cả hai vế cùng đúng.

Câu:

> Một người được liên hệ qua email hoặc điện thoại.

có thể cho phép cả hai phương thức. Khi đó dùng:

\[
EmailContact(u)\lor PhoneContact(u).
\]

Nếu yêu cầu là “chọn đúng một trong hai phương thức”, cần viết:

\[
\bigl(EmailContact(u)\lor PhoneContact(u)\bigr)
\land
\neg\bigl(EmailContact(u)\land PhoneContact(u)\bigr).
\]

Không được tự mặc định “hoặc” luôn loại trừ nhau.

### 3.2. “Nhưng” thường là phép hội về mặt chân trị

Câu “Tệp tồn tại nhưng không đọc được” có thể viết:

\[
Exists(f)\land\neg Readable(f).
\]

Từ “nhưng” còn gợi sự tương phản trong giao tiếp. Phép hội giữ nội dung đúng/sai của hai vế, không mô tả sắc thái ngôn ngữ đó.

## 4. Điều kiện đủ, điều kiện cần và từ “chỉ”

Đây là chỗ dễ đảo chiều nhất khi chuyển yêu cầu phần mềm thành công thức.

### 4.1. “Nếu A thì B”

\[
A\rightarrow B.
\]

\(A\) là điều kiện đủ cho \(B\); \(B\) là điều kiện cần cho \(A\). Câu này cấm trường hợp \(A\) đúng nhưng \(B\) sai.

Ví dụ:

> Nếu yêu cầu hợp lệ thì yêu cầu được chấp nhận.

\[
Valid(r)\rightarrow Accepted(r).
\]

Câu này chưa cấm hệ thống chấp nhận một yêu cầu không hợp lệ.

### 4.2. “A chỉ khi B”

\[
A\rightarrow B.
\]

“A chỉ khi B” nói rằng muốn có \(A\) thì bắt buộc phải có \(B\). Nó không nói có \(B\) là chắc chắn có \(A\).

Ví dụ:

> Yêu cầu được chấp nhận chỉ khi hợp lệ.

\[
Accepted(r)\rightarrow Valid(r).
\]

Từ “chỉ” trong câu này làm “hợp lệ” trở thành điều kiện cần. Hệ thống vẫn có thể từ chối một yêu cầu hợp lệ vì một lý do khác mà câu chưa đề cập.

### 4.3. “Chỉ người có B mới có A”

Câu:

> Chỉ quản trị viên mới được xóa tài khoản.

có dạng:

\[
\forall u\in U,\ CanDelete(u)\rightarrow Admin(u).
\]

Cách kiểm tra chiều kéo theo là tự hỏi: câu cấm ai? Nó cấm người không phải quản trị viên có quyền xóa. Vì vậy, nếu thấy một người có quyền xóa thì người đó phải là quản trị viên.

Công thức ngược lại:

\[
\forall u\in U,\ Admin(u)\rightarrow CanDelete(u)
\]

lại khẳng định mọi quản trị viên đều có quyền xóa. Đây là một yêu cầu khác, chưa được câu gốc bảo đảm.

### 4.4. “Khi và chỉ khi”

Câu:

> Một yêu cầu được chấp nhận khi và chỉ khi nó hợp lệ.

đòi hỏi cả hai chiều:

\[
Accepted(r)\leftrightarrow Valid(r).
\]

Tương đương:

\[
\bigl(Accepted(r)\rightarrow Valid(r)\bigr)
\land
\bigl(Valid(r)\rightarrow Accepted(r)\bigr).
\]

Trong yêu cầu thực tế, cần phân biệt việc đưa ra một điều kiện đủ, một điều kiện cần và một tiêu chuẩn đầy đủ theo cả hai chiều.

## 5. Dịch lượng từ phổ quát và tồn tại

### 5.1. “Mọi”, “mỗi”, “tất cả”

Câu:

> Mọi tệp trong thư mục đều đã được sao lưu.

Với \(F\) là tập tệp trong thư mục:

\[
\forall f\in F,\ BackedUp(f).
\]

Nếu miền nền gồm tất cả các tệp và \(InFolder(f)\) biểu thị việc thuộc thư mục đang xét:

\[
\forall f,\ InFolder(f)\rightarrow BackedUp(f).
\]

Dạng thường gặp là:

\[
\text{“Mọi }S\text{ đều có }P\text{”}
\quad\longrightarrow\quad
\forall x,\ S(x)\rightarrow P(x).
\]

Không viết \(\forall x,\ S(x)\land P(x)\) nếu miền nền có thể chứa những đối tượng không thuộc \(S\). Công thức đó còn đòi mọi đối tượng trong miền đều thuộc \(S\).

### 5.2. “Có”, “tồn tại”, “ít nhất một”

Câu:

> Có ít nhất một tệp trong thư mục chưa được sao lưu.

Với miền giới hạn:

\[
\exists f\in F,\ \neg BackedUp(f).
\]

Với miền nền rộng hơn:

\[
\exists f,\ InFolder(f)\land\neg BackedUp(f).
\]

Dạng thường gặp là:

\[
\text{“Có một }S\text{ có }P\text{”}
\quad\longrightarrow\quad
\exists x,\ S(x)\land P(x).
\]

Không dùng \(\exists x,\ S(x)\rightarrow P(x)\) để biểu đạt ý này. Nếu có một đối tượng không thuộc \(S\), phép kéo theo ở đối tượng đó đã đúng và có thể làm công thức tồn tại đúng mà chưa tìm được đối tượng \(S\) nào có \(P\).

### 5.3. “Một” chưa chắc là “đúng một”

Câu “Có một máy chủ còn hoạt động” thường chỉ khẳng định tồn tại ít nhất một máy chủ còn hoạt động. Muốn giới hạn chính xác số lượng, cần từ ngữ rõ ràng như “có đúng một máy chủ còn hoạt động”.

Khi không có ngữ cảnh bổ sung, nên nêu rõ cách hiểu được chọn. Không tự biến \(\exists\) thành yêu cầu duy nhất chỉ vì câu có từ “một”.

## 6. Phủ định và những câu có từ “không”

### 6.1. “Không có đối tượng nào”

> Không có người dùng nào bị khóa.

\[
\neg\exists u\in U,\ Locked(u).
\]

Tương đương:

\[
\forall u\in U,\ \neg Locked(u).
\]

### 6.2. “Không phải mọi đối tượng”

> Không phải mọi người dùng đều đã xác minh email.

\[
\neg\bigl(\forall u\in U,\ Verified(u)\bigr).
\]

Tương đương:

\[
\exists u\in U,\ \neg Verified(u).
\]

Câu này vẫn cho phép một số người dùng đã xác minh email. Nó khác với “Không có người dùng nào đã xác minh email”.

### 6.3. Xác định từ “không” phủ định phần nào

So sánh:

> Có một sinh viên không học môn nào.

và:

> Không có sinh viên nào học một môn nào.

Với \(S\) là tập sinh viên, \(C\) là tập môn và \(Studies(s,c)\) là quan hệ học môn:

\[
\exists s\in S,\ \forall c\in C,\ \neg Studies(s,c)
\]

biểu đạt câu thứ nhất: có một sinh viên không học bất kỳ môn nào.

\[
\neg\exists s\in S,\ \exists c\in C,\ Studies(s,c)
\]

biểu đạt câu thứ hai: không có cặp sinh viên–môn học nào có quan hệ học môn. Câu thứ hai không cho phép bất cứ sinh viên nào học bất cứ môn nào.

Khi câu có nhiều từ phủ định, nên viết cấu trúc có dấu ngoặc trước rồi mới rút gọn. Việc đếm số từ “không” không đủ xác định ý nghĩa.

## 7. Lượng từ lồng nhau và sự phụ thuộc giữa các đối tượng

### 7.1. Mỗi đối tượng có một lựa chọn riêng

> Mỗi sinh viên đều ghi danh ít nhất một khóa học.

\[
\forall s\in S,\ \exists c\in C,\ Enrolled(s,c).
\]

Khóa học \(c\) có thể phụ thuộc vào sinh viên \(s\). An có thể học Java, Bình có thể học Toán rời rạc; câu vẫn đúng dù hai người không học chung khóa nào.

### 7.2. Một lựa chọn chung cho tất cả

> Có ít nhất một khóa học mà mọi sinh viên đều ghi danh.

\[
\exists c\in C,\ \forall s\in S,\ Enrolled(s,c).
\]

Lần này phải chọn được một khóa học trước, rồi khóa đó phải dùng được cho mọi sinh viên.

Thứ tự \(\forall s\exists c\) và \(\exists c\forall s\) thường tạo ra hai yêu cầu khác nhau. Không được hoán đổi chỉ để câu nhìn gọn hơn.

### 7.3. Một ví dụ số học để đọc sự phụ thuộc

> Với mỗi số nguyên, có một số nguyên lớn hơn nó.

\[
\forall n\in\mathbb Z,\ \exists m\in\mathbb Z,\ m>n.
\]

Có thể chọn \(m=n+1\); lựa chọn phụ thuộc vào \(n\).

Đảo lượng từ sẽ được:

\[
\exists m\in\mathbb Z,\ \forall n\in\mathbb Z,\ m>n.
\]

Công thức này nói có một số nguyên lớn hơn mọi số nguyên, là một phát biểu sai. Hai công thức không cùng nội dung dù đều dùng các từ “mỗi”, “một” và “lớn hơn”.

### 7.4. Đại từ phải quay về đúng biến

Câu:

> Mỗi người dùng có thể đọc mọi tệp do chính họ sở hữu.

có thể viết:

\[
\forall u\in U,\ \forall f\in F,
\ Owns(u,f)\rightarrow CanRead(u,f).
\]

“Chính họ” quay về cùng người dùng \(u\). Nếu vô tình viết \(CanRead(v,f)\) với một biến \(v\) chưa được giải thích, công thức không còn nói đúng điều đã yêu cầu.

Câu này cũng chưa cấm người dùng đọc tệp không thuộc sở hữu của mình. Muốn diễn đạt “chỉ được đọc các tệp do mình sở hữu”, phải viết chiều:

\[
\forall u\in U,\ \forall f\in F,
\ CanRead(u,f)\rightarrow Owns(u,f).
\]

## 8. Biểu đạt số lượng bằng lượng từ và dấu bằng

Giả sử \(P(x)\) là một tính chất trên miền \(D\).

### 8.1. Ít nhất hai

> Có ít nhất hai đối tượng khác nhau thỏa \(P\).

\[
\exists x\in D,\ \exists y\in D,
\ x\ne y\land P(x)\land P(y).
\]

Điều kiện \(x\ne y\) là cần thiết. Nếu bỏ nó, có thể chọn cùng một đối tượng cho cả hai biến, nên chưa bảo đảm có hai đối tượng.

### 8.2. Nhiều nhất một

> Có nhiều nhất một đối tượng thỏa \(P\).

\[
\forall x\in D,\ \forall y\in D,
\ \bigl(P(x)\land P(y)\bigr)\rightarrow x=y.
\]

Công thức này cho phép không có đối tượng nào thỏa \(P\). Nó chỉ cấm hai đối tượng khác nhau cùng thỏa tính chất.

### 8.3. Đúng một

> Có đúng một đối tượng thỏa \(P\).

\[
\exists x\in D,\
P(x)\land\forall y\in D,\bigl(P(y)\rightarrow y=x\bigr).
\]

Biến \(x\) cung cấp đối tượng tồn tại. Phần sau bảo đảm mọi đối tượng thỏa \(P\) đều chính là \(x\). Có thể ký hiệu ngắn là \(\exists!x\in D,\ P(x)\).

Ví dụ:

> Mỗi đơn hàng có đúng một người phụ trách.

Với \(O\) là tập đơn hàng, \(U\) là tập người dùng và \(Assigned(o,u)\) là quan hệ phân công:

\[
\forall o\in O,\ \exists u\in U,
\ Assigned(o,u)\land
\forall v\in U,\bigl(Assigned(o,v)\rightarrow v=u\bigr).
\]

Mỗi đơn hàng có thể có người phụ trách khác nhau. Công thức không khẳng định một người chỉ được phụ trách một đơn hàng.

### 8.4. Đúng hai

Nếu cần nói chính xác hai đối tượng thỏa \(P\), có thể viết:

\[
\exists x\in D,\ \exists y\in D,
\ x\ne y\land P(x)\land P(y)
\land
\forall z\in D,\bigl(P(z)\rightarrow(z=x\lor z=y)\bigr).
\]

Phần đầu bảo đảm có ít nhất hai; phần cuối bảo đảm không có đối tượng thứ ba thỏa tính chất. Cách xây dựng này cho thấy “ít nhất”, “nhiều nhất” và “đúng” là ba yêu cầu khác nhau.

## 9. Những chi tiết thường bị bỏ sót

### 9.1. Một khẳng định phổ quát không bảo đảm tồn tại

Câu:

> Mọi máy chủ đang hoạt động đều được giám sát.

\[
\forall s\in S,\ Active(s)\rightarrow Monitored(s).
\]

Công thức vẫn đúng nếu không có máy chủ nào đang hoạt động. Không có trường hợp thỏa tiền đề để vi phạm quy tắc.

Nếu yêu cầu còn đòi có ít nhất một máy chủ đang hoạt động, phải thêm:

\[
\bigl(\exists s\in S,\ Active(s)\bigr)
\land
\bigl(\forall s\in S,\ Active(s)\rightarrow Monitored(s)\bigr).
\]

Đây là điểm quan trọng khi viết điều kiện cho danh sách rỗng hoặc hệ thống chưa có dữ liệu.

### 9.2. Không để biến cần ràng buộc trở thành biến tự do

Công thức:

\[
\forall u\in U,\ Owns(u,f)
\]

vẫn có biến \(f\) tự do. Nếu chưa có ngữ cảnh gán \(f\), đây chưa phải một phát biểu kín xác định hoàn toàn nội dung về tệp nào.

Ba ý định khác nhau cần ba cách viết khác nhau:

- Mọi người sở hữu một tệp cụ thể \(f_0\): \(\forall u\in U,\ Owns(u,f_0)\).
- Mọi người sở hữu ít nhất một tệp: \(\forall u\in U,\exists f\in F,\ Owns(u,f)\).
- Có một tệp được mọi người sở hữu: \(\exists f\in F,\forall u\in U,\ Owns(u,f)\).

Một biến tự do có thể hoàn toàn hợp lệ khi đang định nghĩa một vị từ hoặc sử dụng công thức trong một ngữ cảnh đã có phép gán. Sai sót nằm ở việc để nó tự do ngoài ý định.

### 9.3. Không tự giả sử quan hệ có tính chất đặc biệt

Nếu \(Follows(a,b)\) nghĩa là \(a\) theo dõi \(b\), không được tự suy ra \(Follows(b,a)\). Nếu \(Friend(a,b)\) được mô hình hóa là quan hệ đối xứng, tính đối xứng phải được cho trong ngữ cảnh hoặc ghi bằng một tiên đề riêng.

Việc đặt tên vị từ giống một từ quen thuộc không tự mang toàn bộ kiến thức đời thường về từ ấy vào hệ thống logic.

### 9.4. Từ chỉ thời gian cần mô hình rõ ràng

Câu “Mọi yêu cầu cuối cùng đều được xử lý” có yếu tố thời gian. Nếu chỉ viết \(\forall r,\ Processed(r)\) mà không giải thích, người đọc không biết đang nói đã xử lý ở thời điểm nào.

Trong một mô hình đơn giản dùng các bước thời gian \(t\in\mathbb N\), có thể định nghĩa \(ProcessedBy(r,t)\) là “yêu cầu \(r\) đã được xử lý không muộn hơn bước \(t\)”. Khi mọi yêu cầu trong miền đều đã được tiếp nhận tại một bước hữu hạn, ý “mỗi yêu cầu cuối cùng được xử lý” có thể diễn đạt:

\[
\forall r\in R,\ \exists t\in\mathbb N,\ ProcessedBy(r,t).
\]

Cách này cần một định nghĩa nhất quán về trục thời gian và phạm vi yêu cầu. Trong hệ thống phức tạp, có thể cần mô hình hoặc logic chuyên về thời gian; không nên bỏ mất ý “cuối cùng” chỉ để có công thức ngắn.

## 10. Xử lý câu mơ hồ bằng nhiều cách diễn giải

Xét câu:

> Có hai sinh viên học mọi môn.

Nếu ý là có hai sinh viên cụ thể cùng học toàn bộ các môn, viết:

\[
\exists a,b\in S,\ a\ne b\land
\forall c\in C,\bigl(Studies(a,c)\land Studies(b,c)\bigr).
\]

Nếu ý thực sự là mỗi môn có ít nhất hai sinh viên học, viết:

\[
\forall c\in C,\ \exists a,b\in S,
\ a\ne b\land Studies(a,c)\land Studies(b,c).
\]

Ở công thức thứ hai, hai sinh viên có thể thay đổi theo môn học. Một lớp có ba môn, mỗi môn do một cặp sinh viên khác nhau học có thể thỏa công thức thứ hai mà không thỏa công thức thứ nhất.

Một cách làm tốt khi ghi đặc tả là viết lại câu tự nhiên cho rõ:

- “Có ít nhất hai sinh viên, mỗi người trong số đó đều học tất cả các môn.”
- “Với mỗi môn, có ít nhất hai sinh viên học môn ấy; các sinh viên có thể khác nhau giữa các môn.”

Nếu không đủ ngữ cảnh để chọn, cần ghi nhận các cách hiểu thay vì âm thầm chọn một cách rồi xem đó là bản dịch duy nhất.

## 11. Ví dụ hoàn chỉnh: đặc tả quyền truy cập

Giả sử đang mô tả quyền truy cập ở một thời điểm cố định. Chọn:

- \(U\): tập người dùng.
- \(R\): tập tài nguyên.
- \(Active(u)\): tài khoản \(u\) đang hoạt động.
- \(Granted(u,r)\): \(u\) được cấp quyền đối với \(r\).
- \(CanAccess(u,r)\): \(u\) được hệ thống cho phép truy cập \(r\).

Ở đây, “được cấp quyền” là thông tin phân quyền, còn “được cho phép truy cập” là quyết định của hệ thống. Tách hai vị từ giúp mô tả quy tắc kiểm tra chúng.

### Yêu cầu 1: Điều kiện đủ

> Nếu tài khoản đang hoạt động và đã được cấp quyền đối với tài nguyên thì hệ thống cho phép truy cập tài nguyên đó.

\[
\forall u\in U,\ \forall r\in R,
\ \bigl(Active(u)\land Granted(u,r)\bigr)
\rightarrow CanAccess(u,r).
\]

### Yêu cầu 2: Điều kiện cần

> Hệ thống chỉ cho phép truy cập khi tài khoản đang hoạt động và được cấp quyền đối với tài nguyên.

\[
\forall u\in U,\ \forall r\in R,
\ CanAccess(u,r)
\rightarrow\bigl(Active(u)\land Granted(u,r)\bigr).
\]

### Kết hợp hai yêu cầu

\[
\forall u\in U,\ \forall r\in R,
\ CanAccess(u,r)
\leftrightarrow\bigl(Active(u)\land Granted(u,r)\bigr).
\]

Công thức cuối xác định đầy đủ tiêu chuẩn cho phép truy cập theo hai thuộc tính đã nêu. Nó chỉ phù hợp nếu mô hình thực sự không còn điều kiện nào khác, chẳng hạn tài nguyên đang bảo trì hoặc quyền đã hết hạn. Khi có điều kiện khác, cần đưa chúng vào đặc tả.

### Yêu cầu 3: Mỗi tài khoản hoạt động có ít nhất một tài nguyên được cấp quyền

\[
\forall u\in U,\ Active(u)\rightarrow
\exists r\in R,\ Granted(u,r).
\]

Đây là một yêu cầu bổ sung về dữ liệu phân quyền. Nó không tự suy ra từ công thức hai chiều trước đó: một tài khoản đang hoạt động nhưng chưa được cấp quyền với tài nguyên nào vẫn có thể thỏa quy tắc quyết định truy cập bằng cách không được truy cập tài nguyên nào.

### Đọc ngược để kiểm tra

Với yêu cầu 2, thử giả sử có một cặp \((u,r)\) sao cho \(CanAccess(u,r)\) đúng nhưng \(Active(u)\) sai. Khi đó vế trước của kéo theo đúng và vế sau sai, nên quy tắc bị vi phạm. Điều này phù hợp với câu “chỉ cho phép truy cập khi tài khoản đang hoạt động”.

Cách kiểm tra bằng một tình huống nhỏ thường phát hiện nhanh việc đảo chiều kéo theo hoặc đặt sai phạm vi lượng từ.

## 12. Một quy trình chuyển câu thành công thức

1. **Viết lại câu cho rõ ý.** Tách các từ “mọi”, “có”, “chỉ”, “đúng một”, “không” và các đại từ chỉ về đối tượng trước đó.
2. **Chọn miền.** Ghi miền của từng biến và xác định có cần phân loại đối tượng không.
3. **Định nghĩa vị từ.** Mỗi ký hiệu cần có ý nghĩa, số đối số và thứ tự đối số rõ ràng.
4. **Xác định khung lượng từ.** Ai được chọn trước? Đối tượng nào được phép phụ thuộc vào lựa chọn trước?
5. **Ghép điều kiện bên trong.** Phân biệt hội với kéo theo, điều kiện cần với điều kiện đủ, hoặc bao hàm với hoặc loại trừ.
6. **Đóng phạm vi bằng dấu ngoặc.** Kiểm tra mỗi biến đã được ràng buộc hoặc được giải thích trong ngữ cảnh.
7. **Đọc ngược công thức.** Diễn đạt lại bằng một câu tiếng Việt rõ ràng và so với ý định ban đầu.
8. **Thử mô hình nhỏ.** Xét một vài đối tượng, trường hợp rỗng, một phản ví dụ và trường hợp biên để kiểm tra bản dịch.

Việc thử mô hình nhỏ giúp kiểm tra ý nghĩa của bản dịch. Nó không tự chứng minh hai công thức tương đương trên mọi miền, cũng không thay thế việc làm rõ yêu cầu khi câu gốc mơ hồ.

## 13. Bài tập có lời giải

### Bài 1: Số chẵn

Chuyển câu: “Mọi số nguyên chẵn đều là bội của 2”. Miền là \(\mathbb Z\).

**Lời giải:** Đặt \(Even(n)\) là “\(n\) chẵn”. Có thể viết:

\[
\forall n\in\mathbb Z,\ Even(n)\rightarrow
\exists k\in\mathbb Z,\ n=2k.
\]

Nếu định nghĩa “chẵn” chính là tồn tại \(k\in\mathbb Z\) sao cho \(n=2k\), công thức diễn đạt trực tiếp nội dung của định nghĩa. Không viết rằng mọi số nguyên đều bằng \(2k\) với một \(k\) nào đó, vì câu chỉ nói về những số nguyên chẵn.

### Bài 2: “Chỉ”

Chuyển câu: “Chỉ người dùng đã xác minh mới được rút tiền”.

**Lời giải:** Với miền \(U\):

\[
\forall u\in U,\ CanWithdraw(u)\rightarrow Verified(u).
\]

Câu không khẳng định mọi người đã xác minh đều được rút tiền; có thể còn điều kiện khác như số dư.

### Bài 3: Hai đối tượng khác nhau

Chuyển câu: “Có ít nhất hai bài kiểm thử thất bại”.

**Lời giải:** Với \(T\) là tập bài kiểm thử và \(Failed(t)\) là “\(t\) thất bại”:

\[
\exists a,b\in T,\ a\ne b\land Failed(a)\land Failed(b).
\]

Hai biến thôi chưa đủ; cần điều kiện khác nhau.

### Bài 4: Mỗi đối tượng có đúng một liên kết

Chuyển câu: “Mỗi nhân viên có đúng một người quản lý”.

**Lời giải:** Với \(E\) là tập nhân viên, \(M\) là tập người có thể làm quản lý và \(Manages(m,e)\) là “\(m\) quản lý \(e\)”:

\[
\forall e\in E,\ \exists m\in M,
\ Manages(m,e)\land
\forall n\in M,\bigl(Manages(n,e)\rightarrow n=m\bigr).
\]

Công thức cho phép một người quản lý nhiều nhân viên. Không tự thêm điều kiện một người quản lý chỉ có một nhân viên.

### Bài 5: Không phải tất cả

Chuyển câu: “Không phải mọi thuật toán trong danh sách đều kết thúc trên mọi đầu vào hợp lệ”.

**Lời giải:** Gọi \(A\) là tập thuật toán trong danh sách, \(D\) là tập đầu vào, \(Valid(a,x)\) là “\(x\) hợp lệ cho \(a\)” và \(Terminates(a,x)\) là “\(a\) kết thúc trên \(x\)”:

\[
\neg\Bigl(
\forall a\in A,\ \forall x\in D,
\ Valid(a,x)\rightarrow Terminates(a,x)
\Bigr).
\]

Tương đương:

\[
\exists a\in A,\ \exists x\in D,
\ Valid(a,x)\land\neg Terminates(a,x).
\]

Cần có một thuật toán và một đầu vào hợp lệ làm nó không kết thúc. Không cần mọi thuật toán đều có lỗi.

### Bài 6: Một nhân chứng chung

Chuyển câu: “Có một tài nguyên mà mọi tài khoản đang hoạt động đều được cấp quyền truy cập”.

**Lời giải:**

\[
\exists r\in R,\ \forall u\in U,
\ Active(u)\rightarrow Granted(u,r).
\]

Tài nguyên \(r\) được chọn chung cho mọi tài khoản hoạt động. Nếu không có tài khoản hoạt động, phần phổ quát không đòi hỏi ai được cấp quyền, nhưng lượng từ \(\exists r\in R\) vẫn đòi hỏi ít nhất một tài nguyên tồn tại.

### Bài 7: Tính duy nhất không kèm tồn tại

Chuyển câu: “Hai tài khoản có cùng mã định danh thì chúng là cùng một tài khoản”.

**Lời giải:** Với \(SameId(u,v)\) nghĩa là hai tài khoản có cùng mã định danh:

\[
\forall u\in U,\ \forall v\in U,
\ SameId(u,v)\rightarrow u=v.
\]

Đây là ràng buộc không trùng mã giữa hai tài khoản khác nhau. Công thức không khẳng định hệ thống có tài khoản nào, cũng không khẳng định mọi mã có sẵn đều được sử dụng.

## 14. Những câu hỏi nên tự kiểm tra

Trước khi xem một bản dịch là hoàn chỉnh, hãy kiểm tra:

- Người đọc có biết miền và ý nghĩa từng ký hiệu không?
- Từ “mọi” đang giới hạn đúng nhóm đối tượng hay vô tình áp dụng cho toàn miền?
- Từ “có” có thực sự cung cấp một đối tượng thuộc đúng nhóm cần tìm không?
- Từ “chỉ” đã được dịch đúng chiều điều kiện cần chưa?
- Các đối tượng tồn tại được chọn riêng cho từng trường hợp hay phải dùng chung?
- Tính duy nhất, sự khác nhau và yêu cầu tồn tại đã được phát biểu đủ chưa?
- Có biến tự do hoặc đại từ nào quay về nhầm đối tượng không?
- Một trường hợp nhỏ có làm công thức đúng trong khi câu dự định phải sai, hoặc ngược lại không?

Đích đến của quá trình dịch là một phát biểu có ý nghĩa kiểm tra được: mỗi lượng từ xác định phạm vi, mỗi vị từ có định nghĩa và mỗi phép nối giữ đúng quan hệ giữa các điều kiện trong câu gốc.