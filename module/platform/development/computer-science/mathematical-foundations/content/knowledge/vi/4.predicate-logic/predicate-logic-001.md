# Vị từ, đối số và miền diễn giải

Trong toán học và khoa học máy tính, nhiều phát biểu không chỉ nói về một sự kiện đúng hoặc sai độc lập. Chúng mô tả thuộc tính của một đối tượng hoặc quan hệ giữa nhiều đối tượng: một số là số chẵn, một người dùng sở hữu một tài liệu, một đỉnh nối với đỉnh khác, hay một tác vụ phụ thuộc vào một tác vụ trước đó. Để biểu diễn những phát biểu như vậy, logic vị từ mở rộng logic mệnh đề bằng biến, vị từ, đối số và miền diễn giải.

Ba khái niệm trong tiêu đề bài học liên kết chặt chẽ với nhau. **Vị từ** nêu thuộc tính hoặc quan hệ cần xét. **Đối số** chỉ ra những đối tượng mà thuộc tính hoặc quan hệ đó áp dụng. **Miền diễn giải** xác định các đối tượng có thể được dùng làm giá trị cho biến và đối số. Nếu bỏ qua miền hoặc nhầm thứ tự đối số, một biểu thức có thể được hiểu sai dù các ký hiệu riêng lẻ đều quen thuộc.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, xây dựng nền tảng toán học để người học lập luận về tính đúng đắn, mô hình hóa dữ liệu và quan hệ, cũng như phân tích các vấn đề trong khoa học máy tính bằng ký hiệu chính xác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt một mệnh đề đã có giá trị đúng sai với một vị từ chứa biến.
- Nhận diện vị từ một ngôi, hai ngôi và nhiều ngôi; xác định số lượng và thứ tự đối số.
- Phân biệt vị từ, hằng, biến, hàm và đối số của một vị từ.
- Xác định miền diễn giải và giải thích vì sao miền ảnh hưởng đến ý nghĩa của công thức.
- Mô tả cách một diễn giải gán ý nghĩa cho ký hiệu vị từ, hằng và hàm.
- Đánh giá một công thức nguyên tử khi đã biết miền, diễn giải và giá trị của các biến.
- Chuyển một số phát biểu quen thuộc về dữ liệu, người dùng và đồ thị thành biểu thức vị từ.

## 1. Từ mệnh đề đến vị từ

Trong logic mệnh đề, ta làm việc với những phát biểu đã có giá trị chân lý, chẳng hạn:

- “7 là số nguyên tố” là phát biểu đúng.
- “10 nhỏ hơn 3” là phát biểu sai.

Ta có thể đặt tên cho các phát biểu này bằng các ký hiệu P và Q, rồi kết hợp chúng bằng các phép nối logic. Tuy nhiên, cách làm đó chưa cho thấy cấu trúc bên trong của phát biểu. Ta không thể nhìn vào ký hiệu P để biết nó nói về số nào, thuộc tính nào hay quan hệ giữa những đối tượng nào.

Logic vị từ biểu diễn cấu trúc đó. Xét phát biểu:

“x là số nguyên tố”.

Ta có thể viết:

\[
Prime(x)
\]

Ký hiệu Prime là **vị từ** và x là **đối số**. Biểu thức này nói rằng đối tượng được thay vào vị trí x có thuộc tính nguyên tố. Khi x được gán một giá trị cụ thể, biểu thức có thể được đánh giá đúng hoặc sai:

\[
Prime(7) \quad\text{đúng},\qquad Prime(8) \quad\text{sai}
\]

Ở đây, Prime(7) và Prime(8) là các công thức nguyên tử; chúng có giá trị chân lý theo miền và diễn giải đang dùng. Prime không phải là hàm số trả về số.

Một vị từ có thể biểu diễn thuộc tính của một đối tượng hoặc quan hệ giữa nhiều đối tượng:

- \(Even(x)\): x là số chẵn.
- \(Positive(x)\): x là số dương.
- \(GreaterThan(x,y)\): x lớn hơn y.
- \(Owns(user, document)\): người dùng sở hữu tài liệu.
- \(DependsOn(taskA, taskB)\): tác vụ thứ nhất phụ thuộc vào tác vụ thứ hai.

Khi tất cả đối số đã được xác định trong một miền diễn giải cụ thể, công thức nguyên tử tạo thành một mệnh đề có giá trị đúng hoặc sai. Trước khi biết giá trị của biến, nó thường được xem là một công thức mở.

### 1.1. Vị từ không phải là tên của một đối tượng

Hãy phân biệt ba cách viết:

| Ký hiệu | Vai trò | Cách hiểu |
|---|---|---|
| \(x\) | Biến | Đại diện cho một đối tượng chưa xác định trong miền |
| \(An\) | Hằng | Đại diện cho một đối tượng cụ thể theo diễn giải |
| \(Student(x)\) | Vị từ áp dụng lên đối số | Phát biểu x có thuộc tính là sinh viên |

Student không phải là tên của một sinh viên. Nó là ký hiệu cho một thuộc tính. An không phải là thuộc tính; đó là một hằng dùng để chỉ một đối tượng. Trong một diễn giải, hằng An có thể chỉ một người cụ thể, và công thức Student(An) nói rằng người đó là sinh viên.

Một vị từ có thể đúng với nhiều đối tượng, một đối tượng hoặc không đối tượng nào trong miền. Vì vậy, chỉ nhìn tên vị từ không thể kết luận nó đúng với trường hợp nào; cần biết diễn giải của nó.

### 1.2. Vị từ và hàm có vai trò khác nhau

Vị từ biểu diễn thuộc tính hoặc quan hệ và khi được áp dụng đầy đủ đối số sẽ tạo ra công thức có giá trị đúng sai. Hàm nhận đối số và trả về một đối tượng trong miền.

Ví dụ:

- \(Parent(x,y)\): x là cha hoặc mẹ của y. Đây là vị từ hai ngôi.
- \(MotherOf(x)\): mẹ của x. Đây là hàm một ngôi nếu kết quả của nó là một đối tượng.

Ta có thể diễn đạt quan hệ tương ứng bằng:

\[
Parent(MotherOf(x),x)
\]

Biểu thức này nói rằng đối tượng được hàm MotherOf trả về có quan hệ Parent với x. Một hàm không được đánh giá thành đúng hoặc sai; nó được đánh giá thành một đối tượng. Vị từ mới là thành phần tạo ra phát biểu để kiểm tra đúng sai.

Trong chương trình, có thể liên tưởng hàm với thao tác trả về giá trị và vị từ với điều kiện kiểm tra. Đây chỉ là phép liên tưởng về vai trò; ngữ nghĩa toán học của hàm và vị từ cần được xác định trong diễn giải.

## 2. Đối số và số lượng đối số

Số lượng đối số mà một vị từ nhận được được gọi là **số ngôi** (arity). Số ngôi là một phần của cấu trúc ký hiệu, giúp ta biết mỗi lần sử dụng vị từ cần cung cấp bao nhiêu đối tượng.

### 2.1. Vị từ một ngôi

Vị từ một ngôi mô tả thuộc tính của một đối tượng:

\[
Student(x),\quad Prime(n),\quad Active(user)
\]

Ví dụ, với miền các số nguyên:

- \(Even(4)\) là đúng.
- \(Even(5)\) là sai.

Trong mô hình người dùng, \(Active(u)\) có thể biểu diễn rằng tài khoản u đang hoạt động. Vị từ một ngôi thường tương ứng với một điều kiện lọc hoặc một thuộc tính của bản ghi.

### 2.2. Vị từ hai ngôi

Vị từ hai ngôi mô tả quan hệ giữa hai đối tượng:

\[
LessThan(x,y),\quad Owns(u,d),\quad Connected(u,v)
\]

Chẳng hạn, nếu LessThan biểu diễn quan hệ nhỏ hơn trên các số nguyên:

\[
LessThan(3,8) \quad\text{đúng}
\]

nhưng:

\[
LessThan(8,3) \quad\text{sai}
\]

Thứ tự đối số có ý nghĩa. Trong quan hệ Owns(user, document), đối số thứ nhất được hiểu là người dùng, đối số thứ hai là tài liệu. Đổi thành Owns(document, user) sẽ làm thay đổi ý nghĩa và có thể không phù hợp với kiểu đối tượng của quan hệ.

Một số quan hệ có tính đối xứng, nhưng không thể mặc định mọi vị từ hai ngôi đều như vậy. Nếu Connected biểu diễn kết nối vô hướng, Connected(a,b) có thể tương đương Connected(b,a). Nếu Follows biểu diễn việc tài khoản a theo dõi tài khoản b, thì Follows(a,b) không tự động kéo theo Follows(b,a).

### 2.3. Vị từ nhiều ngôi

Vị từ có thể nhận ba hoặc nhiều đối số khi một sự kiện cần nhiều thành phần để mô tả:

\[
Assigned(employee, project, role)
\]

Biểu thức này có thể diễn đạt nhân viên được phân công vào dự án với một vai trò cụ thể. Nếu chỉ viết Assigned(employee, project), ta đã bỏ mất thông tin vai trò và mô hình không còn biểu diễn đầy đủ sự kiện ban đầu.

Ví dụ khác:

- \(Enrolled(student, course, semester)\): sinh viên đăng ký môn học trong học kỳ.
- \(Scheduled(room, course, timeSlot)\): phòng được bố trí cho môn học ở khung giờ.
- \(Transfer(fromAccount, toAccount, amount)\): giao dịch chuyển một số tiền giữa hai tài khoản.

Số ngôi phản ánh số thành phần cần thiết để mô tả quan hệ. Trong thiết kế mô hình, nên chọn số ngôi dựa trên ý nghĩa của dữ liệu, tránh thêm đối số không có vai trò rõ ràng hoặc gộp nhiều thông tin khác loại vào một đối số.

### 2.4. Đối số có thứ tự và kiểu đối tượng

Vị từ n ngôi được diễn giải như một quan hệ trên các bộ có thứ tự gồm n đối tượng. Do đó, thứ tự các vị trí đối số là quan trọng.

Ví dụ, định nghĩa:

\[
OlderThan(x,y)
\]

với ý nghĩa “x lớn tuổi hơn y”. Nếu An 30 tuổi và Bình 24 tuổi, OlderThan(An,Binh) đúng, còn OlderThan(Binh,An) sai.

Trong một số bài toán, các vị trí đối số còn có miền kiểu riêng. Chẳng hạn:

\[
CanRead(user, document)
\]

đối số đầu tiên phải là người dùng, đối số thứ hai phải là tài liệu. Một công thức CanRead(document, user) không hợp lệ theo ý nghĩa đã định, dù về mặt văn bản vẫn có hai đối số.

Logic vị từ cổ điển thường được trình bày với một miền đối tượng chung. Khi cần phân biệt kiểu, có thể:

- Dùng các vị từ kiểu như User(x), Document(x), Role(x) trong một miền chung.
- Dùng logic nhiều miền (many-sorted logic), trong đó biến của từng loại được lấy từ miền tương ứng, ví dụ miền người dùng, miền tài liệu và miền vai trò.

Việc nêu rõ kiểu đối số giúp mô hình dễ đọc và tránh các công thức vô nghĩa như gán một tài liệu vào vị trí dành cho người dùng.

## 3. Miền diễn giải

**Miền diễn giải** (domain of discourse, thường ký hiệu D) là tập hợp các đối tượng mà biến có thể nhận giá trị trong một mô hình. Miền cho biết ta đang nói về tất cả số nguyên, các người dùng của một hệ thống, các đỉnh của một đồ thị hay một nhóm đối tượng cụ thể.

Trong ngữ nghĩa chuẩn của logic vị từ cổ điển, miền diễn giải được giả định không rỗng. Điều này bảo đảm các lượng từ được diễn giải trên ít nhất một đối tượng. Khi xây dựng mô hình cho một ứng dụng, cần nêu rõ miền nào đang được xét và các giả định về miền đó.

### 3.1. Cùng một công thức, miền khác nhau có thể cho kết quả khác nhau

Xét công thức:

\[
\exists x\;(x < 0)
\]

Nếu miền D là tập số nguyên \(\mathbb{Z}\), công thức đúng vì tồn tại số nguyên âm, chẳng hạn -1.

Nếu miền D là tập số tự nhiên \(\mathbb{N}=\{0,1,2,\ldots\}\), công thức sai vì không có số tự nhiên nào nhỏ hơn 0.

Các ký hiệu trong công thức không thay đổi. Kết quả thay đổi vì miền đối tượng được dùng để đánh giá công thức thay đổi. Do đó, một phát biểu có lượng từ không thể được hiểu đầy đủ nếu chưa biết lượng từ đang chạy trên miền nào.

Một ví dụ khác là:

\[
\forall x\;(x^2 \geq 0)
\]

Mệnh đề này đúng trên cả số nguyên và số thực. Dù kết quả ở ví dụ này không đổi, miền vẫn là một phần của mô hình và có thể quyết định những phát biểu khác.

### 3.2. Miền hữu hạn và miền vô hạn

Miền hữu hạn có số lượng đối tượng hữu hạn và có thể liệt kê trong ví dụ nhỏ:

\[
D = \{An, Binh, Chi\}
\]

Miền vô hạn có vô số đối tượng, chẳng hạn:

\[
D = \mathbb{Z}
\]

Với miền hữu hạn, ta có thể kiểm tra một vị từ bằng cách xem lần lượt từng đối tượng hoặc từng bộ đối tượng. Với miền vô hạn, không thể luôn liệt kê tất cả trường hợp; ta cần lập luận toán học hoặc sử dụng cấu trúc của miền.

Trong hệ thống phần mềm, miền thường là tập các bản ghi hiện có tại một thời điểm. Khi dữ liệu thay đổi, miền có thể thay đổi theo. Ví dụ, miền người dùng có thể là tất cả tài khoản đang được quản lý trong một tổ chức. Nếu câu hỏi chỉ quan tâm người dùng đang hoạt động, có thể định nghĩa miền hẹp hơn hoặc giữ miền chung và dùng vị từ Active(u) để lọc.

### 3.3. Miền chung và miền theo kiểu

Có hai cách phổ biến để mô hình hóa các loại đối tượng.

**Một miền chung:** tất cả đối tượng được đặt trong cùng một miền D. Các vị từ một ngôi xác định loại của từng đối tượng:

\[
User(u),\quad Document(d),\quad Role(r)
\]

Các quan hệ kết nối chúng:

\[
HasRole(u,r),\quad Owns(u,d),\quad CanRead(u,d)
\]

Một công thức có thể viết:

\[
\forall u\forall d\;((User(u)\land Document(d)\land Owns(u,d))
\rightarrow CanRead(u,d))
\]

Ý nghĩa: với mọi đối tượng u và d trong miền chung, nếu u là người dùng, d là tài liệu và u sở hữu d, thì u có thể đọc d.

**Nhiều miền theo kiểu:** mỗi biến được xác định từ miền phù hợp. Chẳng hạn \(u \in D_{user}\), \(d \in D_{document}\), \(r \in D_{role}\). Khi đó, ta không cần lặp lại các điều kiện User(u), Document(d), Role(r) chỉ để xác định kiểu của biến.

Cả hai cách đều có thể mô hình hóa cùng một tình huống. Cách chọn phụ thuộc vào hệ ký hiệu và mức độ rõ ràng cần thiết. Khi dùng logic vị từ một miền, các vị từ kiểu thường giúp xác định miền con của từng loại đối tượng.

## 4. Diễn giải: gán ý nghĩa cho ký hiệu

Một công thức được viết bằng cú pháp hình thức, nhưng cú pháp tự nó chưa cho biết ký hiệu đang nói về đối tượng nào. **Diễn giải** (interpretation) cung cấp ý nghĩa cho các ký hiệu trong một miền.

Một diễn giải trong logic vị từ thường gồm:

- Một miền đối tượng D không rỗng.
- Mỗi hằng được gán một đối tượng thuộc D.
- Mỗi ký hiệu hàm n ngôi được gán một hàm từ \(D^n\) đến D.
- Mỗi ký hiệu vị từ n ngôi được gán một quan hệ, tức một tập con của \(D^n\).

Ký hiệu diễn giải thường được viết là \(\mathcal{I}\) hoặc I. Ta có thể hiểu I như bộ quy tắc cho biết từng ký hiệu hình thức tương ứng với dữ liệu toán học nào.

### 4.1. Diễn giải vị từ một ngôi

Giả sử miền:

\[
D = \{An, Binh, Chi\}
\]

Và vị từ Student(x) được diễn giải thành tập:

\[
Student^{\mathcal{I}} = \{An, Chi\}
\]

Ký hiệu \(Student^{\mathcal{I}}\) là phần mở rộng (extension) của vị từ Student trong diễn giải I. Nó gồm các đối tượng làm cho vị từ đúng.

Do đó:

- Student(An) đúng vì An thuộc tập diễn giải của Student.
- Student(Chi) đúng vì Chi thuộc tập diễn giải của Student.
- Student(Binh) sai vì Bình không thuộc tập đó.

Vị từ Student không tự chứa danh sách sinh viên. Diễn giải mới xác định danh sách đối tượng nào thỏa thuộc tính Student trong mô hình đang xét.

### 4.2. Diễn giải vị từ hai ngôi

Vẫn dùng miền \(D=\{An,Binh,Chi\}\). Giả sử Follows(x,y) được diễn giải thành quan hệ:

\[
Follows^{\mathcal{I}} =
\{(An,Binh),(An,Chi),(Chi,Binh)\}
\]

Khi đó:

- Follows(An,Binh) đúng.
- Follows(Chi,Binh) đúng.
- Follows(Binh,An) sai.

Quan hệ được biểu diễn bằng tập các cặp có thứ tự. Một cặp xuất hiện trong tập thì công thức nguyên tử tương ứng đúng; cặp không xuất hiện thì công thức sai. Nếu mô hình ứng dụng cho phép nhiều loại quan hệ, mỗi ký hiệu vị từ có một tập cặp riêng.

### 4.3. Diễn giải hằng và hàm

Giả sử miền D là tập nhân viên của một tổ chức:

- Hằng manager được diễn giải thành đối tượng là người quản lý cụ thể.
- Hàm ManagerOf(x) được diễn giải thành một quy tắc trả về người quản lý trực tiếp của nhân viên x.
- Vị từ Manages(x,y) được diễn giải thành tập các cặp mà x quản lý y.

Nếu ManagerOf(An) trả về Bình, thì công thức Manages(Binh,An) có thể đúng theo quan hệ được diễn giải. Hàm trả về một đối tượng; vị từ xác nhận một quan hệ giữa các đối tượng.

Với một hàm n ngôi, mọi bộ n đối số hợp lệ trong miền phải được ánh xạ đến một giá trị trong miền theo định nghĩa hàm của logic vị từ cổ điển. Nếu bài toán có trường hợp “không xác định” hoặc “không có giá trị”, cần mô hình hóa riêng, ví dụ thêm một đối tượng đặc biệt hoặc dùng một hệ logic cho phép hàm từng phần.

### 4.4. Phần mở rộng và nội hàm

Hai cách nhìn hữu ích về một vị từ:

- **Nội hàm:** ý nghĩa hoặc điều kiện được dùng để giải thích thuộc tính, chẳng hạn “là sinh viên đang theo học”.
- **Phần mở rộng:** tập các đối tượng hoặc bộ đối tượng làm cho vị từ đúng trong một diễn giải cụ thể.

Trong mô hình toán học, phần mở rộng là đối tượng được dùng trực tiếp để xác định giá trị chân lý. Nội hàm giúp con người hiểu vì sao các phần tử thuộc tập đó. Hai diễn giải có thể dùng cùng tên vị từ nhưng có phần mở rộng khác nhau nếu dữ liệu hoặc quy tắc của mô hình khác nhau.

Ví dụ, Student(x) trong hệ thống A có thể bao gồm những người đã đăng ký học kỳ hiện tại; trong hệ thống B, nó có thể bao gồm tất cả người đang có hồ sơ sinh viên, kể cả người bảo lưu. Nếu không mô tả quy tắc, hai bên có thể dùng cùng ký hiệu nhưng hiểu khác nhau.

## 5. Đánh giá công thức nguyên tử

Một công thức nguyên tử có dạng:

\[
P(t_1,t_2,\ldots,t_n)
\]

Trong đó P là ký hiệu vị từ n ngôi, còn \(t_1,\ldots,t_n\) là các hạng thức (terms). Hạng thức có thể là biến, hằng hoặc biểu thức hàm được xây dựng từ các hạng thức khác.

Để đánh giá công thức, cần:

1. Xác định miền D.
2. Xác định diễn giải của ký hiệu P, các hằng và hàm xuất hiện trong công thức.
3. Xác định giá trị của các biến nếu công thức có biến tự do.
4. Tính giá trị của từng hạng thức để biết đối tượng ở mỗi vị trí đối số.
5. Kiểm tra bộ đối tượng thu được có thuộc quan hệ được diễn giải cho P hay không.

Ví dụ, với:

\[
D=\{1,2,3,4\}
\]

và diễn giải:

\[
LessThan^{\mathcal{I}}=\{(1,2),(1,3),(1,4),(2,3),(2,4),(3,4)\}
\]

Ta có:

- LessThan(1,3) đúng vì (1,3) thuộc quan hệ.
- LessThan(3,1) sai vì (3,1) không thuộc quan hệ.
- LessThan(2,4) đúng vì (2,4) thuộc quan hệ.

Ví dụ cho thấy đánh giá vị từ hai ngôi là kiểm tra một bộ có thứ tự trong quan hệ, không phải chỉ kiểm tra hai giá trị có cùng xuất hiện ở đâu đó.

## 6. Biến tự do, biến bị ràng buộc và câu đóng

Vị từ thường được dùng với biến. Khi một công thức chứa biến chưa được lượng từ ràng buộc, giá trị chân lý của nó còn phụ thuộc vào cách gán giá trị cho biến.

Ví dụ:

\[
Prime(x)
\]

Biểu thức này có biến tự do x. Nếu x được gán 7 thì công thức đúng; nếu x được gán 8 thì công thức sai.

Khi thêm lượng từ:

\[
\forall x\in\mathbb{N},\; Prime(x)\rightarrow x\geq 2
\]

biến x được ràng buộc bởi lượng từ phổ quát. Công thức không còn phụ thuộc vào một giá trị x tùy ý bên ngoài; nó khẳng định mệnh đề cho mọi phần tử trong miền được chỉ định.

Một công thức không có biến tự do được gọi là **câu đóng** (closed formula hoặc sentence). Trong một diễn giải đã cho, câu đóng có giá trị chân lý xác định. Công thức có biến tự do thường được đánh giá tương đối với một phép gán biến.

Ví dụ:

| Công thức | Biến tự do | Trạng thái |
|---|---|---|
| \(Even(x)\) | x | Công thức mở |
| \(\forall x\;Even(x)\) | Không có | Câu đóng |
| \(\exists y\;Owns(x,y)\) | x | Công thức mở |
| \(\forall x\exists y\;Owns(x,y)\) | Không có | Câu đóng |

Chú ý rằng lượng từ chỉ ràng buộc biến nằm trong phạm vi của nó. Trong \(\exists y\;Owns(x,y)\), y bị ràng buộc còn x vẫn tự do. Phân biệt này giúp tránh hiểu nhầm một công thức chỉ nói về một đối tượng cụ thể với một công thức khẳng định điều gì đó cho toàn bộ miền.

## 7. Vị từ trong mô hình khoa học máy tính

Logic vị từ là một công cụ để mô tả dữ liệu và quan hệ ở mức trừu tượng. Nó không phụ thuộc vào một ngôn ngữ lập trình hay hệ quản trị cơ sở dữ liệu cụ thể.

### 7.1. Mô hình người dùng và quyền truy cập

Giả sử hệ thống có các loại đối tượng User, Document và Role. Ta có thể sử dụng các vị từ:

| Vị từ | Số ngôi | Ý nghĩa |
|---|---:|---|
| \(User(u)\) | 1 | u là người dùng |
| \(Document(d)\) | 1 | d là tài liệu |
| \(Role(r)\) | 1 | r là vai trò |
| \(HasRole(u,r)\) | 2 | u được gán vai trò r |
| \(Owns(u,d)\) | 2 | u sở hữu tài liệu d |
| \(CanRead(u,d)\) | 2 | u có quyền đọc tài liệu d |

Một quy tắc đơn giản có thể được viết:

\[
\forall u\forall d\;((User(u)\land Document(d)\land Owns(u,d))
\rightarrow CanRead(u,d))
\]

Quy tắc này diễn đạt rằng mọi người dùng sở hữu một tài liệu đều có quyền đọc tài liệu đó. Nếu hệ thống có thêm quy tắc như tài liệu công khai hoặc quyền được cấp theo vai trò, ta có thể bổ sung các điều kiện tương ứng.

Trong mô hình này, User và Document là vị từ kiểu một ngôi; Owns và CanRead là quan hệ hai ngôi. Các đối số được đặt theo thứ tự đã thống nhất, giúp người đọc hiểu rõ ai sở hữu hoặc có quyền trên tài liệu nào.

### 7.2. Mô hình đồ thị

Một đồ thị có thể được mô tả bằng miền các đỉnh và vị từ hai ngôi Edge(x,y):

\[
Vertex(v),\qquad Edge(u,v)
\]

Vertex(v) nói rằng v là một đỉnh. Edge(u,v) nói rằng có cạnh từ u đến v. Với đồ thị có hướng, thứ tự u, v thể hiện hướng cạnh. Với đồ thị vô hướng, quan hệ có thể được mô hình hóa đối xứng:

\[
\forall u\forall v\;(Edge(u,v)\leftrightarrow Edge(v,u))
\]

Nếu muốn biểu diễn đồ thị vô hướng bằng tập cạnh không có thứ tự, ta cũng có thể định nghĩa cạnh là cặp không thứ tự. Khi dùng công thức vị từ hai ngôi, cách diễn giải đối xứng thường thuận tiện hơn.

Quan hệ có đường đi giữa hai đỉnh có thể được đặt tên Reachable(u,v). Nó là một quan hệ khác với Edge(u,v): hai đỉnh có thể reachable qua nhiều cạnh trung gian dù không có cạnh trực tiếp nối chúng. Sự phân biệt này rất hữu ích khi mô tả thuật toán tìm kiếm.

### 7.3. Mô hình phụ thuộc tác vụ

Trong pipeline xây dựng phần mềm, ta có thể định nghĩa:

- Task(t): t là một tác vụ.
- DependsOn(t1,t2): t1 phụ thuộc vào t2.
- Completed(t): t đã hoàn thành.

Điều kiện để một tác vụ được phép bắt đầu có thể diễn đạt:

\[
\forall t\;(Task(t)\rightarrow
(\,Ready(t)\leftrightarrow
\forall p(DependsOn(t,p)\rightarrow Completed(p))\,))
\]

Biểu thức này mô tả Ready(t) đúng khi mọi tác vụ mà t phụ thuộc đều đã hoàn thành. Nếu một tác vụ không có phụ thuộc, mệnh đề phổ quát bên trong đúng theo quy ước logic cổ điển, vì không có phần tử nào vi phạm điều kiện. Do đó, tác vụ không phụ thuộc có thể sẵn sàng ngay khi các điều kiện khác của hệ thống cho phép.

Mô hình này cho thấy vị từ giúp diễn đạt quy tắc tổng quát trên nhiều đối tượng. Khi triển khai, hệ thống có thể dùng bảng dữ liệu, danh sách kề hoặc trạng thái tác vụ để kiểm tra quy tắc đó.

### 7.4. Liên hệ với cơ sở dữ liệu

Một quan hệ trong mô hình dữ liệu có thể xem như một tập các bộ (tuples). Ví dụ, bảng ENROLLMENT với các cột student_id, course_id và semester có thể được mô hình hóa bằng vị từ ba ngôi:

\[
Enrolled(student, course, semester)
\]

Mỗi dòng hợp lệ trong bảng tương ứng với một bộ thuộc quan hệ được diễn giải cho Enrolled. Một truy vấn lọc dữ liệu có thể tương ứng với việc chọn những bộ thỏa một vị từ; phép nối bảng thường tương ứng với việc kết hợp các quan hệ qua những thuộc tính chung.

Đây là kết nối ở mức mô hình. SQL có quy tắc riêng về giá trị NULL, logic ba giá trị trong một số biểu thức và cách xử lý tập kết quả; vì vậy không nên giả định mọi chi tiết vận hành SQL trùng hoàn toàn với logic vị từ cổ điển hai giá trị.

## 8. Quy trình xây dựng một vị từ rõ nghĩa

Khi chuyển một yêu cầu tự nhiên thành công thức vị từ, hãy làm rõ các bước sau:

1. **Xác định đối tượng được nói đến.** Liệt kê các loại đối tượng như người dùng, tài liệu, vai trò, tác vụ hoặc đỉnh.
2. **Chọn miền diễn giải.** Xác định biến lấy giá trị từ miền nào và miền có bao gồm mọi trạng thái hay chỉ một nhóm con.
3. **Xác định thuộc tính và quan hệ.** Nếu phát biểu nói về một đối tượng, cân nhắc vị từ một ngôi; nếu nói về quan hệ giữa nhiều đối tượng, chọn số ngôi phù hợp.
4. **Đặt tên và ghi ý nghĩa.** Tên vị từ nên phản ánh thuộc tính hoặc quan hệ; mô tả rõ ý nghĩa của từng vị trí đối số.
5. **Kiểm tra số ngôi và kiểu.** Mỗi lần dùng vị từ phải có đủ đối số và mỗi đối số phải thuộc đúng loại.
6. **Xác định cách diễn giải.** Ghi rõ các đối tượng hoặc bộ đối tượng nào làm cho vị từ đúng.
7. **Kiểm tra công thức bằng ví dụ.** Thử một trường hợp đúng, một trường hợp sai và trường hợp biên để phát hiện cách hiểu mơ hồ.

Ví dụ, yêu cầu “nhân viên A quản lý nhân viên B” không nên chỉ được ghi thành một tên chung chung như Relation(A,B). Một biểu thức rõ hơn là Manages(A,B), kèm theo định nghĩa A và B đều thuộc miền nhân viên, đối số thứ nhất là người quản lý và đối số thứ hai là người được quản lý.

Nếu yêu cầu đổi thành “A quản lý B trong dự án P”, cần quyết định liệu dự án có phải là một phần của quan hệ. Nếu có, dùng vị từ ba ngôi Manages(A,B,P). Cách biểu diễn phải giữ lại các thành phần làm thay đổi ý nghĩa của sự kiện.

## 9. Những nhầm lẫn thường gặp

**Xem vị từ như một mệnh đề đã có giá trị chân lý.** \(Even(x)\) chưa có giá trị chân lý cố định nếu x chưa được gán hoặc chưa bị lượng từ ràng buộc. Khi thay x bằng một giá trị trong miền, ta mới đánh giá được công thức.

**Bỏ qua miền diễn giải.** Phát biểu có lượng từ phụ thuộc vào miền. Công thức \(\exists x(x<0)\) đúng trên số nguyên nhưng sai trên số tự nhiên không âm.

**Nhầm vị từ với hàm.** \(Parent(x,y)\) kiểm tra một quan hệ và tạo ra giá trị đúng sai. \(ParentOf(x)\), nếu được định nghĩa là hàm, trả về một đối tượng. Không nên dùng lẫn hai vai trò này.

**Đổi thứ tự đối số.** Owns(user, document) và Owns(document, user) không có cùng ý nghĩa. Định nghĩa thứ tự đối số ngay khi giới thiệu vị từ.

**Không ghi số ngôi.** Một tên vị từ được dùng lúc một đối số, lúc hai đối số sẽ làm mô hình khó hiểu. Hãy xác định số ngôi nhất quán.

**Dùng một miền nhưng quên kiểu đối tượng.** Nếu miền gồm người dùng và tài liệu, công thức cần xác định rõ biến nào là người dùng và biến nào là tài liệu, bằng vị từ kiểu hoặc hệ nhiều miền.

**Nhầm ký hiệu với phần mở rộng của nó.** Student là tên vị từ; \(Student^{\mathcal{I}}\) là tập đối tượng làm cho vị từ đúng trong diễn giải I. Hai mô hình có thể diễn giải cùng một ký hiệu bằng những tập khác nhau.

**Cho rằng mọi quan hệ đều đối xứng.** Kết nối vô hướng có thể đối xứng, nhưng quan hệ theo dõi, sở hữu, quản lý hoặc phụ thuộc thường có hướng. Tính đối xứng phải được xác định từ ý nghĩa của mô hình.

## 10. Bài tập tự kiểm tra

### Bài 1: Nhận diện vai trò

Cho biểu thức:

\[
GreaterThan(score, threshold)
\]

Hãy xác định vị từ, số ngôi và các đối số.

**Đáp án:** GreaterThan là vị từ hai ngôi; score và threshold là hai đối số. Nếu score và threshold là biến thì giá trị chân lý phụ thuộc vào giá trị được gán cho chúng và diễn giải của GreaterThan.

### Bài 2: Xác định miền

Xét công thức \(\exists x(x<0)\). Công thức đúng hay sai nếu miền là:

- Các số nguyên.
- Các số tự nhiên không âm.

**Đáp án:** Đúng trên các số nguyên vì có số nguyên âm; sai trên các số tự nhiên không âm vì miền không có phần tử nhỏ hơn 0.

### Bài 3: Thứ tự đối số

Định nghĩa Follows(a,b) là “a theo dõi b”. Nếu tài khoản Mai theo dõi tài khoản Nam nhưng Nam không theo dõi Mai, hãy cho biết công thức nào đúng.

**Đáp án:** Follows(Mai,Nam) đúng; Follows(Nam,Mai) sai. Quan hệ theo dõi không mặc nhiên đối xứng.

### Bài 4: Chọn số ngôi

Một bản ghi cho biết nhân viên nào được phân công vào dự án nào và giữ vai trò gì. Nên dùng vị từ bao nhiêu ngôi?

**Đáp án:** Vị từ ba ngôi như Assigned(employee, project, role), vì sự kiện cần ba thành phần để xác định đầy đủ.

### Bài 5: Diễn giải vị từ

Cho miền \(D=\{A,B,C\}\) và:

\[
Connected^{\mathcal{I}}=\{(A,B),(B,C)\}
\]

Đánh giá Connected(A,B), Connected(B,A) và Connected(B,C).

**Đáp án:** Connected(A,B) đúng; Connected(B,A) sai; Connected(B,C) đúng. Quan hệ đã cho là tập các cặp có thứ tự.

### Bài 6: Phân biệt vị từ và hàm

Giải thích sự khác nhau giữa ReportsTo(employee, manager) và ManagerOf(employee).

**Đáp án:** ReportsTo là vị từ hai ngôi, kiểm tra quan hệ giữa nhân viên và người quản lý. ManagerOf là hàm một ngôi nếu nó trả về đối tượng là người quản lý của nhân viên.

## Kết luận

Vị từ cung cấp cách biểu diễn thuộc tính và quan hệ; đối số xác định những đối tượng tham gia vào phát biểu; miền diễn giải xác định phạm vi các đối tượng được xét. Diễn giải gán ý nghĩa cụ thể cho các ký hiệu, nhờ đó công thức nguyên tử có thể được đánh giá đúng hoặc sai. Khi xác định rõ số ngôi, thứ tự và kiểu đối số cùng miền diễn giải, người học có thể mô tả dữ liệu, quyền truy cập, đồ thị và phụ thuộc tác vụ bằng một ngôn ngữ toán học nhất quán. Đây là nền tảng để tiếp tục học lượng từ, quan hệ, chứng minh và đặc tả tính đúng đắn trong khoa học máy tính.
