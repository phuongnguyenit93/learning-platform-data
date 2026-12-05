# Phân biệt chân lý trong một mô hình với tính đúng phổ quát

Một phát biểu trong logic vị từ có thể đúng trong một mô hình cụ thể nhưng sai trong một mô hình khác. Điều đó không mâu thuẫn: mỗi mô hình quy định một miền đối tượng và cách diễn giải các ký hiệu, nên cùng một công thức có thể nhận giá trị chân lý khác nhau khi miền hoặc cách diễn giải thay đổi.

**Chân lý trong một mô hình** trả lời câu hỏi: “Công thức này có đúng theo cách diễn giải đang xét không?”. **Tính đúng phổ quát** (validity) trả lời câu hỏi mạnh hơn: “Công thức này có đúng trong mọi mô hình phù hợp với ngôn ngữ logic không?”. Phân biệt hai khái niệm này là điều kiện cần để đọc hiểu chứng minh, đánh giá đặc tả và lập luận về tính đúng đắn của chương trình.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Giải thích mô hình trong logic vị từ gồm miền đối tượng và cách diễn giải các ký hiệu.
- Xác định khi nào một câu là đúng trong một mô hình cụ thể.
- Phân biệt tính đúng trong một mô hình, tính thỏa được và tính đúng phổ quát.
- Dùng một mô hình phản ví dụ để bác bỏ tính đúng phổ quát.
- Liên hệ ngữ nghĩa mô hình với dữ liệu, đặc tả và kiểm thử phần mềm.

## 1. Mô hình trong logic vị từ

Logic vị từ diễn đạt các thuộc tính và quan hệ giữa những đối tượng. Để biết một công thức đúng hay sai, ta cần quy định các ký hiệu trong công thức đang nói đến những đối tượng nào và quan hệ nào. Một cách diễn giải đầy đủ như vậy được gọi là **mô hình**.

Một mô hình \(M\) thường gồm:

1. **Miền đối tượng** \(D_M\): tập hợp các đối tượng mà biến có thể nhận.
2. **Diễn giải hằng**: mỗi ký hiệu hằng đại diện cho một đối tượng trong miền.
3. **Diễn giải hàm**: mỗi ký hiệu hàm biểu diễn một hàm trên miền, với số lượng đối số xác định.
4. **Diễn giải vị từ**: mỗi ký hiệu vị từ biểu diễn một thuộc tính hoặc quan hệ trên miền.

Trong logic vị từ cổ điển bậc nhất, miền thường được giả định là không rỗng. Một vị từ một ngôi được diễn giải thành một tập con của miền; vị từ hai ngôi được diễn giải thành một tập các cặp đối tượng; tổng quát hơn, vị từ \(n\) ngôi được diễn giải thành một quan hệ con của \(D_M^n\).

### 1.1. Ví dụ về miền và cách diễn giải

Xét ngôn ngữ có hai vị từ:

- \(Student(x)\): “\(x\) là sinh viên”.
- \(HasID(x)\): “\(x\) có thẻ sinh viên”.

Ta xây dựng mô hình \(M_1\):

\[
\begin{aligned}
D_{M_1}&=\{An,Binh\},\\
Student^{M_1}&=\{An,Binh\},\\
HasID^{M_1}&=\{An,Binh\}.
\end{aligned}
\]

Trong mô hình này, cả An và Bình đều là sinh viên và đều có thẻ.

Ta cũng có thể xây dựng mô hình \(M_2\) với cùng miền và cùng cách diễn giải cho \(Student\), nhưng khác cách diễn giải cho \(HasID\):

\[
\begin{aligned}
D_{M_2}&=\{An,Binh\},\\
Student^{M_2}&=\{An,Binh\},\\
HasID^{M_2}&=\{An\}.
\end{aligned}
\]

Trong \(M_2\), An có thẻ nhưng Bình không có thẻ. Hai mô hình khác nhau ở cách diễn giải vị từ \(HasID\), dù miền đối tượng giống nhau.

Một công thức chỉ có thể được đánh giá rõ ràng sau khi miền và các ký hiệu cần dùng đã được diễn giải. Cùng một ký hiệu \(Student\) có thể mang ý nghĩa khác trong hai mô hình khác nhau; không thể chỉ nhìn tên ký hiệu mà suy ra giá trị chân lý.

### 1.2. Diễn giải biến và công thức có biến tự do

Một mô hình cung cấp miền đối tượng, nhưng với công thức còn biến tự do, ta còn cần một **phép gán biến** \(s\). Phép gán này chỉ định mỗi biến nhận một phần tử trong miền.

Ký hiệu:

\[
M,s\models \varphi
\]

được đọc là “công thức \(\varphi\) đúng trong mô hình \(M\) dưới phép gán biến \(s\)”.

Ví dụ, trong mô hình \(M_2\), công thức \(HasID(x)\) có kết quả tùy theo giá trị của \(x\):

- Nếu \(s(x)=An\), thì \(M_2,s\models HasID(x)\).
- Nếu \(s(x)=Binh\), thì \(M_2,s\not\models HasID(x)\).

Do đó, công thức có biến tự do chưa có một giá trị chân lý độc lập với phép gán. Muốn đánh giá nó, phải biết cả mô hình lẫn giá trị của những biến tự do.

Một **câu** (sentence) là công thức không có biến tự do. Với câu \(\varphi\), giá trị chân lý trong mô hình không phụ thuộc vào phép gán biến. Khi đó có thể viết gọn:

\[
M\models\varphi.
\]

Ký hiệu này có nghĩa mô hình \(M\) thỏa mãn câu \(\varphi\), hay câu \(\varphi\) đúng trong \(M\).

## 2. Lượng từ được diễn giải trong mô hình

Lượng từ cho biết một thuộc tính được áp dụng cho bao nhiêu đối tượng trong miền.

- \(\forall x\,P(x)\): \(P\) đúng với mọi đối tượng trong miền.
- \(\exists x\,P(x)\): có ít nhất một đối tượng trong miền làm \(P\) đúng.

Ngữ nghĩa của lượng từ được xác định bằng cách thay đổi giá trị của biến trong miền:

\[
M,s\models\forall x\,\varphi
\]

khi và chỉ khi với mọi \(d\in D_M\), công thức \(\varphi\) đúng trong mô hình \(M\) dưới phép gán \(s[x\mapsto d]\).

Tương tự:

\[
M,s\models\exists x\,\varphi
\]

khi và chỉ khi tồn tại ít nhất một \(d\in D_M\) sao cho \(\varphi\) đúng dưới phép gán \(s[x\mapsto d]\).

Trong đó \(s[x\mapsto d]\) là phép gán giống \(s\), ngoại trừ biến \(x\) được gán thành \(d\).

### 2.1. Đánh giá lượng từ trong mô hình cụ thể

Trong mô hình \(M_1\) ở trên, xét câu:

\[
\forall x\,(Student(x)\to HasID(x)).
\]

Câu này nói rằng mọi sinh viên đều có thẻ. Trong \(M_1\):

- An là sinh viên và có thẻ.
- Bình là sinh viên và có thẻ.

Vì mọi đối tượng là sinh viên đều có thẻ, ta có:

\[
M_1\models\forall x\,(Student(x)\to HasID(x)).
\]

Trong mô hình \(M_2\), Bình là sinh viên nhưng không có thẻ. Khi chọn \(x=Binh\), phần kéo theo trở thành:

\[
Student(Binh)\to HasID(Binh)=T\to F=F.
\]

Vì tồn tại một đối tượng làm công thức bên trong sai, câu lượng từ phổ quát sai trong mô hình này:

\[
M_2\not\models\forall x\,(Student(x)\to HasID(x)).
\]

Cùng một câu đúng trong \(M_1\) nhưng sai trong \(M_2\). Giá trị chân lý thay đổi theo cách diễn giải của mô hình.

### 2.2. Ví dụ với miền số

Xét vị từ \(Even(x)\): “\(x\) là số chẵn”, và câu:

\[
\forall x\,Even(x).
\]

Ta xét hai mô hình:

| Thành phần | Mô hình \(M_3\) | Mô hình \(M_4\) |
|---|---|---|
| Miền \(D\) | \(\{2,4,6\}\) | \(\{1,2,3\}\) |
| Diễn giải \(Even\) | \(\{2,4,6\}\) | \(\{2\}\) |
| Giá trị câu \(\forall x\,Even(x)\) | Đúng | Sai |

Trong \(M_3\), mọi phần tử của miền đều thuộc tập \(Even\), nên câu đúng. Trong \(M_4\), 1 và 3 không thuộc tập \(Even\), nên câu sai.

Không thể kết luận \(\forall x\,Even(x)\) đúng phổ quát chỉ vì nó đúng trong \(M_3\). Muốn kết luận đúng phổ quát, phải xét mọi mô hình hợp lệ, bao gồm cả \(M_4\).

## 3. Tính đúng trong một mô hình và tính đúng phổ quát

Hai khái niệm này có phạm vi kiểm tra khác nhau.

### 3.1. Chân lý trong một mô hình

Một câu \(\varphi\) đúng trong mô hình \(M\) khi mô hình đó thỏa mãn câu:

\[
M\models\varphi.
\]

Kết quả này phụ thuộc vào:

- Miền đối tượng được chọn.
- Cách diễn giải các ký hiệu hằng, hàm và vị từ.
- Các giả định đã dùng để xây dựng mô hình.

Khi thay đổi một trong các thành phần trên, câu có thể nhận giá trị chân lý khác.

Ví dụ, trong mô hình \(M_1\), mọi sinh viên đều có thẻ; trong \(M_2\), có một sinh viên không có thẻ. Câu \(\forall x(Student(x)\to HasID(x))\) đúng trong mô hình thứ nhất và sai trong mô hình thứ hai.

### 3.2. Tính đúng phổ quát

Một câu \(\varphi\) là **đúng phổ quát** hay **hợp lệ logic** (logically valid) nếu nó đúng trong mọi mô hình phù hợp với ngôn ngữ:

\[
\models\varphi
\quad\Longleftrightarrow\quad
\text{với mọi mô hình }M,\ M\models\varphi.
\]

Ký hiệu \(\models\varphi\) không nêu một mô hình cụ thể. Nó khẳng định câu đúng trong tất cả mô hình theo ngữ nghĩa đã chọn.

Với công thức có biến tự do, tính hợp lệ yêu cầu công thức đúng trong mọi mô hình và với mọi phép gán biến. Với câu không có biến tự do, chỉ cần nói câu đúng trong mọi mô hình.

Ví dụ, xét công thức:

\[
\forall x\,P(x)\to P(c),
\]

trong đó \(c\) là ký hiệu hằng. Công thức này đúng trong mọi mô hình:

- Nếu \(\forall x\,P(x)\) sai, phép kéo theo có tiền đề sai nên công thức đúng.
- Nếu \(\forall x\,P(x)\) đúng, \(P\) đúng với mọi phần tử miền. Vì \(c\) được diễn giải thành một phần tử trong miền, \(P(c)\) đúng.

Do đó:

\[
\models \forall x\,P(x)\to P(c).
\]

Đây là tính đúng phổ quát vì lập luận không phụ thuộc miền cụ thể hay cách diễn giải \(P\) và \(c\).

### 3.3. Một mô hình phản ví dụ bác bỏ tính đúng phổ quát

Nếu tìm được một mô hình \(M\) sao cho:

\[
M\not\models\varphi,
\]

thì có thể kết luận ngay:

\[
\not\models\varphi.
\]

Mô hình làm câu sai được gọi là **mô hình phản ví dụ** (countermodel).

Chẳng hạn, câu:

\[
\forall x\,(Student(x)\to HasID(x))
\]

sai trong \(M_2\), nên \(M_2\) là mô hình phản ví dụ cho khẳng định rằng câu này đúng phổ quát.

Để bác bỏ một khẳng định “đúng trong mọi mô hình”, chỉ cần một mô hình không thỏa mãn. Ngược lại, việc kiểm tra câu đúng trong một vài mô hình không đủ chứng minh nó đúng phổ quát.

## 4. Tính thỏa được, bất khả thỏa và tính đúng phổ quát

Ngoài chân lý trong một mô hình và tính đúng phổ quát, logic vị từ còn dùng hai khái niệm quan trọng: **thỏa được** và **bất khả thỏa**.

### 4.1. Thỏa được

Một câu \(\varphi\) là **thỏa được** (satisfiable) nếu tồn tại ít nhất một mô hình làm câu đúng:

\[
\exists M:\ M\models\varphi.
\]

Ví dụ:

\[
\exists x\,Student(x)
\]

là thỏa được vì có mô hình chứa ít nhất một sinh viên. Nếu miền là \(\{An,Binh\}\) và diễn giải \(Student=\{An\}\), câu đúng.

Thỏa được không có nghĩa đúng trong mọi mô hình. Nó chỉ yêu cầu có ít nhất một mô hình thỏa mãn.

### 4.2. Bất khả thỏa

Một câu là **bất khả thỏa** (unsatisfiable) nếu không có mô hình nào làm câu đúng:

\[
\text{không tồn tại }M\text{ sao cho }M\models\varphi.
\]

Ví dụ:

\[
\exists x\,(P(x)\land\neg P(x))
\]

là bất khả thỏa trong logic cổ điển. Không có đối tượng nào vừa thỏa \(P\) vừa không thỏa \(P\) trong cùng một mô hình.

### 4.3. Quan hệ giữa ba khái niệm

| Khái niệm | Điều kiện ngữ nghĩa | Cách hiểu |
|---|---|---|
| Đúng trong mô hình \(M\) | \(M\models\varphi\) | Có đúng trong mô hình đang xét |
| Thỏa được | Có ít nhất một \(M\) sao cho \(M\models\varphi\) | Đúng trong một hoặc nhiều mô hình |
| Đúng phổ quát | Mọi \(M\) đều thỏa \(\varphi\) | Đúng trong tất cả mô hình |
| Bất khả thỏa | Không có \(M\) nào thỏa \(\varphi\) | Sai trong mọi mô hình |

Một câu đúng phổ quát luôn thỏa được (với ngữ nghĩa bậc nhất có miền không rỗng), nhưng một câu thỏa được chưa chắc đúng phổ quát. Một câu bất khả thỏa không thể đúng trong bất kỳ mô hình nào.

Ví dụ \(\exists x\,P(x)\) thỏa được nhưng không đúng phổ quát: có mô hình diễn giải \(P\) thành tập không rỗng, và cũng có mô hình diễn giải \(P\) thành tập rỗng.

Một câu thỏa được nhưng không đúng phổ quát thường được gọi là **câu ngẫu nhiên** (contingent): nó đúng trong ít nhất một mô hình và sai trong ít nhất một mô hình.

## 5. Phân biệt phạm vi của các phát biểu

Khi đọc một công thức, cần chú ý phát biểu đang nói về một mô hình đã cho hay toàn bộ mô hình có thể có.

| Cách diễn đạt | Phạm vi | Bằng chứng cần có |
|---|---|---|
| “Câu \(\varphi\) đúng trong \(M\)” | Một mô hình cụ thể | Đánh giá \(\varphi\) theo diễn giải của \(M\) |
| “Có một mô hình mà \(\varphi\) đúng” | Ít nhất một mô hình | Đưa ra một mô hình thỏa mãn |
| “Câu \(\varphi\) đúng trong mọi mô hình” | Tất cả mô hình | Chứng minh ngữ nghĩa tổng quát |
| “Câu \(\varphi\) sai trong mọi mô hình” | Tất cả mô hình | Chứng minh không tồn tại mô hình thỏa mãn |
| “\(\varphi\) không đúng phổ quát” | Có ít nhất một mô hình phản ví dụ | Chỉ ra một mô hình làm \(\varphi\) sai |

Cần đặc biệt tránh chuyển từ “đã quan sát thấy đúng” sang “luôn đúng”. Hai câu có phạm vi lượng hóa khác nhau:

- “Thuộc tính đúng với mọi bản ghi trong cơ sở dữ liệu hiện tại” nói về một trạng thái dữ liệu cụ thể.
- “Thuộc tính đúng với mọi cơ sở dữ liệu hợp lệ” nói về toàn bộ lớp mô hình thỏa mãn các điều kiện hợp lệ.

Câu thứ hai mạnh hơn đáng kể và cần chứng minh tổng quát.

## 6. Tính đúng tương đối với một tập giả thiết

Trong nhiều bài toán, ta không yêu cầu một công thức đúng trong mọi mô hình có thể có. Ta chỉ quan tâm đến những mô hình thỏa mãn một tập giả thiết hoặc tiên đề \(T\).

Một mô hình \(M\) là **mô hình của \(T\)** nếu mọi câu trong \(T\) đều đúng trong \(M\). Ký hiệu:

\[
M\models T.
\]

Một công thức \(\varphi\) là **hệ quả ngữ nghĩa** của \(T\) nếu mọi mô hình thỏa \(T\) cũng thỏa \(\varphi\):

\[
T\models\varphi
\quad\Longleftrightarrow\quad
\forall M,\ (M\models T\Rightarrow M\models\varphi).
\]

Đây là tính đúng tương đối với tập giả thiết. Nó khác với tính đúng phổ quát tuyệt đối:

- \(\models\varphi\): \(\varphi\) đúng trong mọi mô hình.
- \(T\models\varphi\): \(\varphi\) đúng trong mọi mô hình thỏa các giả thiết \(T\).

Ví dụ, đặt:

\[
T=\{\forall x\,(Student(x)\to HasID(x))\}.
\]

Nếu mô hình \(M\) thỏa \(T\), ta có thể suy ra:

\[
M\models\forall x\,(Student(x)\to HasID(x)).
\]

Tuy nhiên, câu này không đúng phổ quát nếu xét mọi mô hình không có ràng buộc. Mô hình \(M_2\) ở phần trước là phản ví dụ khi không áp đặt giả thiết \(T\).

Trong thực tế, tập giả thiết có thể biểu diễn quy tắc nghiệp vụ, ràng buộc dữ liệu hoặc tiền điều kiện của một thuật toán. Khi kết luận phụ thuộc vào những giả thiết đó, cần nêu rõ chúng thay vì trình bày kết luận như một chân lý không điều kiện.

## 7. Ứng dụng trong khoa học máy tính

Phân biệt chân lý trong một mô hình với tính đúng phổ quát giúp xác định chính xác phạm vi mà một thuộc tính phần mềm được bảo đảm.

### 7.1. Cơ sở dữ liệu và ràng buộc toàn vẹn

Giả sử một hệ thống quản lý đơn hàng có vị từ:

- \(Order(x)\): \(x\) là một đơn hàng.
- \(HasCustomer(x)\): đơn hàng \(x\) có khách hàng hợp lệ.

Quy tắc nghiệp vụ:

\[
\forall x\,(Order(x)\to HasCustomer(x)).
\]

Trong một trạng thái cơ sở dữ liệu cụ thể, câu đúng nếu mọi bản ghi đơn hàng đều tham chiếu đến khách hàng hợp lệ.

Nếu cơ sở dữ liệu hiện tại có 100 đơn hàng và cả 100 đều hợp lệ, ta chỉ xác nhận câu đúng trong mô hình biểu diễn trạng thái dữ liệu hiện tại. Một lần nhập dữ liệu sau đó có thể tạo ra đơn hàng thiếu khách hàng, khiến câu sai trong mô hình mới.

Nếu hệ thống có ràng buộc bảo đảm quy tắc này ở mọi trạng thái hợp lệ, ta có thể xem nó là một giả thiết của lớp mô hình được phép. Khi đó, thuộc tính đúng trong mọi mô hình thỏa mãn ràng buộc.

### 7.2. Kiểm thử và xác minh thuộc tính

Một bộ kiểm thử chạy trên các đầu vào cụ thể tạo ra một số trạng thái hoặc mô hình được quan sát. Nếu thuộc tính đúng trong tất cả trường hợp đã chạy, ta có bằng chứng thực nghiệm cho những trường hợp đó.

Tuy nhiên, điều này khác với chứng minh thuộc tính đúng với mọi đầu vào hợp lệ:

- **Kiểm thử:** kiểm tra một tập hữu hạn trường hợp cụ thể.
- **Phản ví dụ:** một trường hợp cụ thể làm thuộc tính sai.
- **Chứng minh tổng quát:** lập luận cho toàn bộ miền đầu vào theo giả thiết đã xác định.

Ví dụ, kiểm thử một hàm sắp xếp với các mảng mẫu có thể xác nhận kết quả của các mảng đó. Để chứng minh hàm sắp xếp đúng với mọi mảng thuộc miền đầu vào, cần lập luận rằng kết quả luôn là hoán vị của đầu vào và luôn có thứ tự không giảm.

### 7.3. Đặc tả thuật toán

Giả sử đặc tả của một thuật toán tìm kiếm là:

\[
\forall A,x,\ (Sorted(A)\land x\in A)\to Found(Search(A,x)).
\]

Câu này khẳng định rằng với mọi mảng đã sắp xếp \(A\) và mọi giá trị \(x\) thuộc mảng, thuật toán tìm kiếm trả về kết quả tìm thấy.

Nếu chỉ xét một mảng cụ thể, ta đang kiểm tra câu trong một mô hình hoặc trạng thái cụ thể. Để xác nhận đặc tả đúng phổ quát, cần chứng minh cho mọi mảng và giá trị thỏa điều kiện đầu vào. Nếu tìm được một mảng đã sắp xếp và một phần tử thuộc mảng nhưng thuật toán trả về “không tìm thấy”, đó là phản ví dụ cho đặc tả.

### 7.4. Mô hình hóa hệ thống và giả định

Trong thiết kế hệ thống, mô hình thường giản lược thực tế. Một mô hình mạng có thể chỉ chứa một số nút và cạnh; một mô hình người dùng có thể chỉ mô tả vai trò và quyền; một mô hình thuật toán có thể bỏ qua thời gian thực thi hoặc lỗi phần cứng.

Một kết luận đúng trong mô hình không tự động đúng trong hệ thống thực nếu mô hình đã bỏ qua yếu tố ảnh hưởng đến kết luận. Cần ghi rõ:

- Miền đối tượng gồm những gì.
- Các vị từ và quan hệ được diễn giải ra sao.
- Giả thiết nào được áp dụng.
- Kết luận đúng trong một mô hình, trong mọi mô hình thỏa giả thiết, hay trong mọi mô hình nói chung.

Cách trình bày này giúp người đọc đánh giá được phạm vi và giới hạn của kết luận.

## 8. Quy trình kiểm tra một khẳng định logic

Khi gặp câu hỏi “công thức này đúng hay không?”, hãy xác định phạm vi trước khi đánh giá:

1. **Xác định công thức:** công thức có biến tự do hay là một câu hoàn chỉnh?
2. **Xác định mô hình:** miền đối tượng và cách diễn giải các ký hiệu là gì?
3. **Đánh giá trong mô hình:** nếu chỉ hỏi về một mô hình, tính giá trị chân lý theo diễn giải đó.
4. **Xác định phạm vi tổng quát:** câu hỏi yêu cầu tồn tại một mô hình, mọi mô hình, hay mọi mô hình thỏa một tập giả thiết?
5. **Tìm mô hình phản ví dụ:** nếu cần bác bỏ tính đúng phổ quát, hãy xây dựng một mô hình làm câu sai.
6. **Nêu rõ giả thiết:** nếu kết luận chỉ đúng trong lớp mô hình bị ràng buộc, hãy ghi tập giả thiết tương ứng.
7. **Trình bày kết luận đúng phạm vi:** không suy rộng kết quả của một mô hình thành kết luận cho mọi mô hình.

Ví dụ, khi kiểm tra câu \(\forall x\,P(x)\), hãy hỏi:

- Miền đang xét là gì?
- \(P\) được diễn giải thành tập con nào của miền?
- Mọi phần tử trong miền có thuộc tập đó không?
- Nếu muốn khẳng định đúng phổ quát, có mô hình nào khác làm câu sai không?

## 9. Những nhầm lẫn thường gặp

**Đồng nhất đúng trong một mô hình với đúng phổ quát.** Một câu đúng trong một mô hình chưa chắc đúng trong các mô hình khác. Cần phân biệt \(M\models\varphi\) với \(\models\varphi\).

**Cho rằng mô hình phản ví dụ phải có miền khác.** Chỉ cần thay đổi cách diễn giải một vị từ hoặc hằng cũng có thể làm giá trị chân lý thay đổi. Hai mô hình có thể dùng cùng miền nhưng vẫn cho kết quả khác nhau.

**Bỏ qua phép gán biến với công thức mở.** Công thức có biến tự do cần được đánh giá theo một phép gán biến. Chỉ câu không có biến tự do mới có giá trị chân lý độc lập với phép gán.

**Nhầm thỏa được với đúng phổ quát.** Thỏa được chỉ yêu cầu có ít nhất một mô hình làm câu đúng. Đúng phổ quát yêu cầu mọi mô hình đều làm câu đúng.

**Coi một bộ kiểm thử thành công là chứng minh tổng quát.** Các trường hợp kiểm thử là những trạng thái cụ thể. Muốn kết luận về mọi đầu vào hoặc mọi trạng thái hợp lệ, cần chứng minh hoặc một phương pháp xác minh bao phủ toàn bộ miền.

**Bỏ qua giả thiết của mô hình.** Kết luận có thể đúng trong mọi mô hình thỏa tập giả thiết \(T\), nhưng không đúng trong mọi mô hình không bị ràng buộc. Hãy ghi rõ phạm vi của \(T\models\varphi\).

## 10. Bài tập tự kiểm tra

**Bài 1 — Chân lý trong mô hình.** Cho miền \(D=\{1,2,3,4\}\), vị từ \(Even(x)\) được diễn giải là tập \(\{2,4\}\). Câu \(\forall x\,Even(x)\) đúng hay sai trong mô hình này? Vì sao?

**Bài 2 — Thay đổi mô hình.** Giữ nguyên miền \(D=\{1,2,3,4\}\), nhưng diễn giải \(Even(x)\) thành tập \(\{1,2,3,4\}\). Giá trị của câu \(\forall x\,Even(x)\) thay đổi thế nào?

**Bài 3 — Mô hình phản ví dụ.** Một người khẳng định \(\forall x(Student(x)\to HasID(x))\) đúng trong mọi mô hình. Hãy xây dựng một mô hình có miền hai phần tử để bác bỏ khẳng định này.

**Bài 4 — Tính đúng phổ quát.** Giải thích vì sao công thức \(\forall x\,P(x)\to P(c)\), với \(c\) là ký hiệu hằng, đúng trong mọi mô hình.

**Bài 5 — Thỏa được và đúng phổ quát.** Xét câu \(\exists x\,P(x)\). Hãy nêu một mô hình làm câu đúng và một mô hình làm câu sai. Từ đó xác định câu có thỏa được và có đúng phổ quát hay không.

**Bài 6 — Hệ quả theo giả thiết.** Cho tập giả thiết \(T=\{\forall x\,(Student(x)\to HasID(x))\}\). Câu \(\forall x\,(Student(x)\to HasID(x))\) có phải hệ quả ngữ nghĩa của \(T\) không? Giải thích.

**Bài 7 — Ứng dụng phần mềm.** Một bộ kiểm thử xác nhận hàm sắp xếp đúng với 50 mảng đã chọn. Có thể kết luận hàm đúng với mọi mảng đầu vào không? Cần thêm loại bằng chứng nào để đưa ra kết luận tổng quát?

**Đáp án gợi ý:**

1. Sai. Các phần tử 1 và 3 không thuộc tập diễn giải của \(Even\), nên không phải mọi phần tử đều chẵn.
2. Đúng. Theo cách diễn giải mới, mọi phần tử của miền đều thuộc \(Even\).
3. Chọn miền \(D=\{An,Binh\}\), \(Student^M=\{An,Binh\}\), \(HasID^M=\{An\}\). Với \(x=Binh\), phần kéo theo sai; do đó câu phổ quát sai trong mô hình này.
4. Nếu tiền đề \(\forall x\,P(x)\) sai thì phép kéo theo đúng. Nếu tiền đề đúng thì \(P\) đúng với mọi phần tử trong miền, bao gồm phần tử được diễn giải bởi \(c\). Vì vậy kết luận \(P(c)\) đúng.
5. Chọn miền \(\{a,b\}\). Nếu \(P^M=\{a\}\), câu đúng; nếu \(P^M=\varnothing\), câu sai. Câu thỏa được nhưng không đúng phổ quát.
6. Có. Theo định nghĩa hệ quả ngữ nghĩa, mọi mô hình thỏa \(T\) đều thỏa chính câu được đưa vào \(T\).
7. Không. 50 trường hợp chỉ cung cấp bằng chứng cho các đầu vào đã kiểm tra. Muốn kết luận tổng quát cần chứng minh thuật toán đúng với mọi mảng thuộc miền đầu vào, hoặc dùng một phương pháp xác minh có bảo đảm bao phủ miền đó.

## 11. Kết luận học tập

Chân lý trong một mô hình và tính đúng phổ quát khác nhau ở phạm vi đánh giá. \(M\models\varphi\) cho biết câu \(\varphi\) đúng theo một miền và cách diễn giải cụ thể; \(\models\varphi\) khẳng định câu đúng trong mọi mô hình phù hợp với ngôn ngữ. Nếu chỉ cần tìm một mô hình làm câu sai, ta đã bác bỏ được tính đúng phổ quát.

Tính thỏa được chỉ yêu cầu tồn tại một mô hình làm câu đúng, còn tính bất khả thỏa có nghĩa không có mô hình nào làm câu đúng. Khi kết luận phụ thuộc vào các giả thiết, ký hiệu \(T\models\varphi\) diễn đạt rằng mọi mô hình thỏa \(T\) đều thỏa \(\varphi\).

Trong khoa học máy tính, phân biệt các phạm vi này giúp tránh suy rộng kết quả kiểm thử, phát biểu chính xác ràng buộc dữ liệu và chứng minh thuộc tính thuật toán. Một kết luận đáng tin cậy cần nêu rõ mô hình, miền đối tượng, cách diễn giải và các giả thiết làm nền cho kết luận đó.
