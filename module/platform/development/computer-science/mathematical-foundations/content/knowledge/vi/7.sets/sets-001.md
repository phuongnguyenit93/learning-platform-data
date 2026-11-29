# Tập hợp, phần tử và các cách mô tả tập

Tập hợp là một cách mô hình hóa những đối tượng được xét như một nhóm, trong đó mỗi đối tượng được gọi là một phần tử. Hai đặc điểm nền tảng là: thứ tự liệt kê không quyết định tập hợp và việc viết lặp lại một phần tử không làm xuất hiện thêm phần tử mới.

Ví dụ, tập các mã người dùng đã đăng nhập có thể là \(\{17,23,41\}\). Nếu người dùng 17 đăng nhập nhiều lần, tập mã người dùng vẫn chỉ chứa 17 một lần. Nếu cần lưu số lần và thứ tự đăng nhập, ta cần một cấu trúc dữ liệu có thêm thông tin khác.

Bài mở đầu chương **Tập hợp** giới thiệu ký hiệu phần tử, tính bằng nhau và các cách mô tả tập. Đây là nền tảng để biểu diễn miền của biến, quan hệ, hàm và những cấu trúc rời rạc dùng trong khoa học máy tính.

## 1. Tập hợp và quan hệ thuộc

Nếu \(A\) là tập hợp và \(x\) là một đối tượng, viết:

\[
x\in A
\]

để nói “\(x\) là phần tử của \(A\)” hoặc “\(x\) thuộc \(A\)”.

Viết:

\[
x\notin A
\]

để nói “\(x\) không thuộc \(A\)”.

Ví dụ, với:

\[
A=\{2,4,6\},
\]

ta có \(2\in A\), \(4\in A\), nhưng \(3\notin A\).

Dấu ngoặc nhọn \(\{\ \}\) dùng để mô tả tập hợp. Các biểu thức bên trong chỉ những phần tử được đưa vào tập.

### 1.1. Phần tử có thể là nhiều loại đối tượng

Một tập có thể chứa số, ký tự, chuỗi, cặp có thứ tự, đối tượng của mô hình hoặc cả những tập hợp khác.

Ví dụ:

\[
V=\{\text{An},\text{Bình},\text{Chi}\}
\]

có thể là tập các đỉnh được đặt tên trong một đồ thị. Cần quy ước các tên đang chỉ người, nhãn văn bản hay các đỉnh; tên gọi không tự quyết định kiểu đối tượng.

Trong mô hình phần mềm, thường nên dùng miền phần tử nhất quán. Chẳng hạn, tập mã tài khoản chứa mã định danh, còn tập tài khoản chứa các đối tượng tài khoản. Không tự đồng nhất một mã với chính đối tượng mà nó nhận diện.

### 1.2. Tính chất xác định phần tử cần rõ ràng

Để dùng một mô tả tập trong lập luận, cần biết ý nghĩa của việc một đối tượng có thuộc tập hay không.

- “Các số nguyên lớn hơn 10” có điều kiện rõ ràng.
- “Các số khá lớn” chưa đủ rõ nếu không có quy ước cho “khá lớn”.

Một điều kiện được định nghĩa chính xác có thể vẫn khó kiểm tra bằng tính toán. Định nghĩa một tập, liệt kê các phần tử và thiết kế một phép kiểm tra hiệu quả là những công việc khác nhau.

## 2. Thứ tự và số lần viết không làm thay đổi tập

Ta có:

\[
\{2,4,6\}=\{6,2,4\}=\{2,2,4,6,6\}.
\]

Cả ba cách viết mô tả cùng các phần tử là 2, 4, 6.

Một tập không ghi lại phần tử nào được đưa vào trước. Nó cũng không ghi lại một phần tử đã được viết bao nhiêu lần. Vì thế, đếm số biểu thức trong một danh sách chưa chắc cho đúng số phần tử khác nhau.

Ví dụ:

\[
A=\{1,1,2,2,2\}
\]

chỉ có hai phần tử.

Nếu viết \(\{a,b\}\), tập có hai phần tử khi \(a\ne b\), và chỉ có một phần tử khi \(a=b\). Không thể kết luận số phần tử chỉ từ số tên được viết mà chưa biết các đối tượng có khác nhau không.

## 3. Hai tập bằng nhau khi có cùng phần tử

Tập hợp được xác định bởi các phần tử của nó. Hai tập \(A,B\) bằng nhau khi mọi đối tượng thuộc tập này cũng thuộc tập kia và ngược lại.

Nếu cả hai là tập con của một miền \(U\), có thể viết:

\[
A=B
\quad\Longleftrightarrow\quad
\forall x\in U,\bigl(x\in A\leftrightarrow x\in B\bigr).
\]

Cách mô tả khác nhau vẫn có thể cho cùng một tập. Ví dụ:

\[
A=\{-1,1\},
\qquad
B=\{x\in\mathbb Z:x^2=1\}.
\]

Ta có \(A=B\), vì các nghiệm nguyên của \(x^2=1\) chính xác là \(-1\) và 1.

Ngược lại, một phần tử khác biệt là đủ để hai tập khác nhau:

\[
\{1,2\}\ne\{1,2,3\},
\]

vì 3 thuộc tập thứ hai nhưng không thuộc tập thứ nhất.

Dấu bằng không phụ thuộc vào tên tập, thứ tự liệt kê hay độ dài câu mô tả. Nó phụ thuộc vào những phần tử thực sự được xác định.

## 4. Tập rỗng và tập một phần tử

### 4.1. Tập rỗng

Tập không chứa phần tử nào được gọi là **tập rỗng**, ký hiệu:

\[
\varnothing
\]

hoặc \(\{\}\).

Ví dụ:

\[
\{x\in\mathbb R:x^2+1=0\}=\varnothing,
\]

vì với số thực, \(x^2\ge0\), nên \(x^2+1\ge1\).

Mọi tập không có phần tử đều bằng nhau, vì chúng có cùng phần tử: không có phần tử nào. Vì vậy chỉ có một tập rỗng, dù có nhiều cách mô tả nó.

### 4.2. Tập chứa tập rỗng

Hai tập sau khác nhau:

\[
\varnothing
\qquad\text{và}\qquad
\{\varnothing\}.
\]

- \(\varnothing\) không có phần tử.
- \(\{\varnothing\}\) có một phần tử, và phần tử đó là tập rỗng.

Do đó:

\[
\varnothing\in\{\varnothing\},
\qquad
\varnothing\ne\{\varnothing\}.
\]

Có thể hình dung một hộp không chứa gì và một hộp chứa một hộp rỗng. Hình dung này chỉ hỗ trợ đọc mức lồng nhau; ký hiệu vẫn cần được kiểm tra trực tiếp.

### 4.3. Tập một phần tử

Tập \(\{a\}\) có đúng một phần tử, gọi là tập đơn hay *singleton*. Phần tử \(a\) và tập \(\{a\}\) giữ vai trò khác nhau.

Ví dụ, với \(A=\{1,2\}\), số 1 là phần tử của \(A\), còn tập \(\{1\}\) không được liệt kê như một phần tử của \(A\).

## 5. Một tập có thể là phần tử của tập khác

Đặt:

\[
A=\{1,2\},
\qquad
B=\{\{1,2\}\}.
\]

Tập \(A\) có hai phần tử là 1 và 2. Tập \(B\) có một phần tử là toàn bộ tập \(A\).

Vì vậy:

\[
1\in A,
\qquad
A\in B,
\qquad
1\notin B.
\]

Không có quy tắc nói rằng nếu \(x\in A\) và \(A\in B\) thì \(x\in B\). Quan hệ thuộc không có tính bắc cầu đó trong trường hợp tổng quát.

Một ví dụ khác:

\[
C=\{\{1,2\},3\}.
\]

Tập này có hai phần tử: một tập và một số. Số 1 nằm trong phần tử thứ nhất, nhưng không phải phần tử trực tiếp của \(C\).

Khi đọc dấu ngoặc nhọn lồng nhau, nên xác định các phần tử ở **mức ngoài cùng** trước, rồi mới phân tích cấu trúc của từng phần tử.

## 6. Phân biệt thuộc tập và là tập con

Ký hiệu \(x\in A\) nói về một đối tượng là phần tử của tập. Ký hiệu:

\[
B\subseteq A
\]

nói rằng mọi phần tử của tập \(B\) đều thuộc \(A\); khi đó \(B\) là tập con của \(A\).

Ví dụ, với \(A=\{1,2,3\}\):

\[
1\in A,
\qquad
\{1\}\subseteq A,
\qquad
\{1\}\notin A.
\]

Hai ký hiệu biểu thị hai quan hệ khác nhau. Nếu muốn nói số 1 là phần tử, dùng \(1\in A\); đổi thành một biểu thức dùng \(\subseteq\) không giữ nguyên ý nghĩa ấy.

Với mọi đối tượng \(x\), ta có mối liên hệ:

\[
x\in A\quad\Longleftrightarrow\quad\{x\}\subseteq A.
\]

Tập rỗng là tập con của mọi tập vì không có phần tử nào của nó vi phạm điều kiện thuộc. Nhưng tập rỗng không tự là phần tử của mọi tập. Muốn \(\varnothing\in A\), chính \(A\) phải chứa tập rỗng như một phần tử.

## 7. Cách mô tả thứ nhất: Liệt kê phần tử

Với tập hữu hạn nhỏ, có thể viết toàn bộ các phần tử:

\[
A=\{2,3,5,7\}.
\]

Cách này dễ đọc khi danh sách ngắn và các phần tử đã được xác định rõ.

Với một mẫu quen thuộc, có thể dùng dấu ba chấm:

\[
B=\{0,1,2,3,\ldots\}.
\]

Tuy nhiên, dấu ba chấm cần một quy luật được hiểu rõ. Dãy biểu thức:

\[
\{1,2,4,\ldots\}
\]

chưa tự quyết định duy nhất một tập: người đọc có thể nghĩ đến lũy thừa của 2, nhưng nhiều quy luật khác cũng bắt đầu bằng ba số đó.

Khi có khả năng mơ hồ, hãy viết điều kiện hoặc công thức tạo phần tử. Chẳng hạn, tập các lũy thừa không âm của 2 nên được mô tả:

\[
\{2^k:k\in\mathbb N\}.
\]

Với tập vô hạn, dấu ba chấm không có nghĩa ta đã thực hiện một quá trình liệt kê hoàn tất. Nó là ký hiệu tóm tắt một mô tả toán học.

## 8. Cách mô tả thứ hai: Dùng điều kiện xác định

Dạng thường gặp là:

\[
A=\{x\in D:P(x)\}.
\]

Đọc là:

> Tập các \(x\) thuộc miền \(D\) sao cho điều kiện \(P(x)\) đúng.

Dấu hai chấm có thể được thay bằng dấu gạch đứng:

\[
\{x\in D\mid P(x)\}.
\]

Hai cách viết có cùng ý nghĩa trong ngữ cảnh này.

Ví dụ:

\[
A=\{x\in\mathbb Z:-2<x\le2\}
=\{-1,0,1,2\}.
\]

Thành viên của \(A\) phải thỏa **cả hai** điều kiện: là số nguyên và nằm trong khoảng giới hạn.

Quy tắc đọc quan hệ thuộc là:

\[
a\in\{x\in D:P(x)\}
\quad\Longleftrightarrow\quad
 a\in D\land P(a).
\]

Tên biến bên trong chỉ có vai trò đại diện. Hai cách viết:

\[
\{x\in\mathbb Z:x>3\}
\qquad\text{và}\qquad
\{n\in\mathbb Z:n>3\}
\]

mô tả cùng một tập.

### 8.1. Miền xét thay đổi tập kết quả

So sánh:

\[
A=\{x\in\mathbb Z:0<x<3\}
\]

và:

\[
B=\{x\in\mathbb R:0<x<3\}.
\]

Ta có \(A=\{1,2\}\), còn \(B\) chứa cả \(1/2\), \(\sqrt2\) và vô hạn số thực khác.

Chỉ viết \(\{x:0<x<3\}\) có thể chấp nhận nếu miền đã được quy định rõ ngay trước đó. Nếu chưa có ngữ cảnh, cách viết này dễ gây hiểu khác nhau.

### 8.2. Có thể có tham số bên ngoài

Với \(t\in\mathbb Z\) đã cố định, đặt:

\[
A_t=\{x\in\mathbb Z:x<t\}.
\]

Biến \(x\) bị ràng buộc trong mô tả tập, còn \(t\) là tham số xác định tập nào đang được xét. Khi thay \(t\), ta có thể thu được một tập khác.

Điều này hữu ích khi mô hình hóa trạng thái theo thời điểm: phải chỉ rõ thời điểm hoặc tham số thay vì để điều kiện phần tử thay đổi ngầm.

## 9. Cách mô tả thứ ba: Công thức tạo phần tử

Một dạng khác là:

\[
A=\{f(k):k\in D\}.
\]

Nó thu thập những giá trị nhận được khi cho \(k\) chạy trên \(D\).

Ví dụ:

\[
E=\{2k:k\in\mathbb Z\}
\]

là tập mọi số nguyên chẵn, bao gồm số âm, số 0 và số dương.

Trong khi đó:

\[
E_0=\{2k:k\in\mathbb N\}
=\{0,2,4,6,\ldots\}
\]

chỉ gồm các số nguyên chẵn không âm theo quy ước \(\mathbb N\) của bài.

Nếu muốn số chẵn dương không vượt quá 10:

\[
E_{10}=\{2k:k\in\mathbb Z,\ 1\le k\le5\}
=\{2,4,6,8,10\}.
\]

### Các tham số khác nhau có thể cho cùng một phần tử

Xét:

\[
S=\{k^2:k\in\{-2,-1,0,1,2\}\}.
\]

Các giá trị sinh ra là 4, 1, 0, 1, 4, nhưng tập kết quả là:

\[
S=\{0,1,4\}.
\]

Có năm tham số đầu vào nhưng chỉ có ba giá trị khác nhau. Không được đồng nhất số cách sinh với số phần tử của tập kết quả.

### Chuyển về dạng điều kiện

Ví dụ:

\[
\{2k:k\in\mathbb Z\}
=
\{x\in\mathbb Z:\exists k\in\mathbb Z,\ x=2k\}.
\]

Dạng bên trái nhấn mạnh cách tạo giá trị; dạng bên phải nhấn mạnh điều kiện để một số thuộc tập. Cả hai có thể mô tả cùng một tập mà không cần liệt kê từng phần tử.

## 10. Một số tập số và ký hiệu khoảng

Các miền thường dùng gồm:

| Ký hiệu | Tập được xét |
|---|---|
| \(\mathbb N\) | \(\{0,1,2,\ldots\}\) theo quy ước của bài |
| \(\mathbb Z\) | Các số nguyên |
| \(\mathbb Q\) | Các số hữu tỉ |
| \(\mathbb R\) | Các số thực |

Có thể mô tả số hữu tỉ bằng:

\[
\mathbb Q=\left\{\frac ab:a,b\in\mathbb Z,\ b\ne0\right\}.
\]

Nhiều cặp tử mẫu có thể biểu diễn cùng một số hữu tỉ, chẳng hạn \(1/2=2/4\). Chúng không tạo hai phần tử số khác nhau trong \(\mathbb Q\).

Với \(a<b\) là các số thực, ký hiệu khoảng là cách viết gọn của mô tả bằng điều kiện:

\[
[a,b]=\{x\in\mathbb R:a\le x\le b\},
\]

\[
(a,b)=\{x\in\mathbb R:a<x<b\},
\]

\[
[a,b)=\{x\in\mathbb R:a\le x<b\}.
\]

Dấu ngoặc vuông lấy đầu mút, dấu ngoặc tròn loại đầu mút. Ví dụ, 1 thuộc \([1,3)\), còn 3 không thuộc khoảng đó.

Khoảng không bị chặn có thể viết:

\[
[2,+\infty)=\{x\in\mathbb R:x\ge2\}.
\]

Ký hiệu \(+\infty\) ở đây mô tả việc không có cận trên hữu hạn; nó không phải một số thực được đưa vào tập như một phần tử.

Cần đọc ngữ cảnh: \((a,b)\) có thể là ký hiệu khoảng số thực hoặc cặp có thứ tự. Hai đối tượng này khác nhau; định nghĩa xung quanh sẽ xác định cách hiểu.

## 11. Tập hữu hạn, tập vô hạn và số phần tử

Nếu một tập \(A\) có đúng \(n\) phần tử khác nhau, với \(n\in\mathbb N\), ta gọi nó là tập hữu hạn và viết:

\[
|A|=n.
\]

Ví dụ:

\[
|\varnothing|=0,
\qquad
|\{\varnothing\}|=1,
\qquad
|\{2,4,6\}|=3.
\]

Một tập không hữu hạn được gọi là vô hạn. Chẳng hạn, \(\mathbb N\) và \(\mathbb Z\) là các tập vô hạn.

Một tập có rất nhiều phần tử nhưng vẫn có một số lượng hữu hạn xác định thì vẫn là hữu hạn. Tập tất cả chuỗi bit dài đúng 32 là hữu hạn, dù số phần tử lớn. Tập các chuỗi bit hữu hạn với độ dài không bị giới hạn là một tập khác.

Khái niệm số lượng của tập vô hạn có những nội dung riêng. Ở bước này, chỉ cần phân biệt số phần tử hữu hạn với việc không có một số tự nhiên nào đếm hết toàn bộ tập.

## 12. Tập hợp khác những cấu trúc có thứ tự hoặc số lần xuất hiện

| Cấu trúc | Thứ tự có ý nghĩa? | Số lần xuất hiện có ý nghĩa? |
|---|---|---|
| Tập hợp | Không | Không |
| Dãy hoặc danh sách | Có | Có |
| Đa tập | Không | Có |
| Cặp có thứ tự | Có vị trí thứ nhất, thứ hai | Mỗi vị trí được giữ riêng |

Ví dụ:

- Tập các loại sản phẩm trong giỏ hàng chỉ cần biết loại nào xuất hiện.
- Đa tập sản phẩm cần biết mỗi loại có bao nhiêu đơn vị.
- Danh sách sự kiện cần giữ thứ tự xảy ra và có thể chứa nhiều sự kiện giống nhau.
- Cặp \((u,r)\) có thể biểu diễn người dùng \(u\) và tài nguyên \(r\), với vai trò mỗi vị trí đã quy định.

Hai tập \(\{a,b\}\) và \(\{b,a\}\) bằng nhau. Hai cặp \((a,b)\) và \((b,a)\) không bằng nhau khi \(a\ne b\).

Chọn cấu trúc là chọn thông tin được giữ lại. Nếu chuyển một danh sách đăng nhập thành tập mã người dùng, thứ tự và số lần đăng nhập không còn được biểu diễn trong tập kết quả.

## 13. Ví dụ mô hình hóa người dùng trong hệ thống

Cho \(U\) là tập người dùng của một hệ thống tại thời điểm đang xét. Định nghĩa:

\[
Active(u):\text{ “tài khoản }u\text{ đang hoạt động”},
\]

\[
Verified(u):\text{ “tài khoản }u\text{ đã xác minh”}.
\]

Tập người dùng vừa hoạt động vừa đã xác minh là:

\[
A=\{u\in U:Active(u)\land Verified(u)\}.
\]

Muốn kiểm tra \(v\in A\), cần đủ ba điều:

\[
v\in U,
\qquad Active(v),
\qquad Verified(v).
\]

Một tài khoản chỉ thỏa một trong hai tính chất chưa thuộc tập này.

Nếu trạng thái phụ thuộc thời điểm \(t\), có thể viết rõ:

\[
A_t=\{u\in U_t:Active(u,t)\land Verified(u,t)\}.
\]

Đây là một họ tập theo tham số thời gian. Việc ghi tham số giúp tránh dùng trạng thái ở thời điểm này như thể nó cũng đúng ở thời điểm khác.

Trong mô hình, cũng cần quyết định điều gì làm hai người dùng được xem là cùng một phần tử. Thường mã định danh ổn định được dùng để phân biệt tài khoản; hai bản ghi có cùng tên hiển thị chưa chắc là cùng một tài khoản.

## 14. Liên hệ với Set trong Java

Một ví dụ với mã số nguyên:

```java
import java.util.HashSet;
import java.util.Set;

Set<Integer> userIds = new HashSet<>();
userIds.add(17);
userIds.add(23);
userIds.add(17);

System.out.println(userIds.size());        // 2
System.out.println(userIds.contains(23));  // true
```

Mã 17 được thêm hai lần nhưng chỉ được giữ như một phần tử trong tập. Không nên dựa vào thứ tự duyệt của `HashSet` để diễn đạt thứ tự đăng nhập.

Tập hợp toán học là mô hình trừu tượng, còn một đối tượng `Set` trong chương trình là một cách biểu diễn có giới hạn bộ nhớ và quy tắc xác định sự bằng nhau của phần tử. Với kiểu đối tượng do mình định nghĩa, cần giữ quy tắc bằng nhau của chương trình phù hợp với ý nghĩa phần tử trong mô hình.

Một mô tả như \(\{2k:k\in\mathbb N\}\) không yêu cầu tạo một cấu trúc chứa sẵn vô hạn số. Trong chương trình, có thể cần một phép kiểm tra điều kiện hoặc một cách sinh từng giá trị tùy mục đích. Việc chọn biểu diễn là bước thiết kế bổ sung.

## 15. Những lỗi thường gặp

### 15.1. Đếm phần tử lặp nhiều lần

\(\{a,a,b\}\) chỉ có hai phần tử nếu \(a\ne b\). Tập hợp không lưu tần suất.

### 15.2. Xem thứ tự liệt kê là thuộc tính của tập

\(\{1,2,3\}=\{3,2,1\}\). Nếu cần phần tử đầu hoặc thứ hai theo vị trí, phải cung cấp một cấu trúc có thứ tự thích hợp.

### 15.3. Lẫn các mức dấu ngoặc

\(\{1,2\}\) có hai phần tử, còn \(\{\{1,2\}\}\) có một phần tử. Luôn đếm các phần tử ở mức ngoài cùng.

### 15.4. Nhầm tập rỗng với tập chứa tập rỗng

\(\varnothing\) có 0 phần tử; \(\{\varnothing\}\) có 1 phần tử. Tên hoặc cách mô tả phần tử không làm nó biến mất khỏi tập ngoài.

### 15.5. Bỏ miền trong điều kiện

\(\{x:x^2=2\}\) chưa cho biết \(x\) là số nguyên, hữu tỉ hay thực nếu không có ngữ cảnh. Miền có thể quyết định tập kết quả có rỗng không.

### 15.6. Dùng dấu ba chấm khi quy luật chưa rõ

Một vài phần tử đầu không xác định duy nhất mọi phần tử còn lại. Hãy viết công thức tạo hoặc điều kiện đủ chính xác khi cần lập luận.

### 15.7. Nhầm số tham số với số giá trị khác nhau

Trong \(\{k^2:k\in D\}\), hai giá trị \(k\) đối nhau có thể cho cùng bình phương. Số phần tử tập kết quả phải đếm các giá trị khác nhau, không đếm cách biểu diễn.

## 16. Bài tập có lời giải

### Bài 1: Bằng nhau và số phần tử

Cho \(A=\{2,4,4,6\}\), \(B=\{6,2,4\}\). Hai tập có bằng nhau không, và có bao nhiêu phần tử?

**Lời giải:** \(A=B\) vì cùng chứa 2, 4, 6. Cả hai có ba phần tử; phần tử 4 viết lặp không làm tăng số lượng.

### Bài 2: Từ điều kiện sang liệt kê

Liệt kê:

\[
C=\{x\in\mathbb Z:-2<x\le2\}.
\]

**Lời giải:** \(C=\{-1,0,1,2\}\). Giá trị \(-2\) bị loại vì bất đẳng thức nghiêm, còn 2 được lấy. Nếu thay miền bằng \(\mathbb R\), kết quả là khoảng \((-2,2]\), không còn chỉ bốn phần tử.

### Bài 3: Tập chứa tập

Cho \(D=\{\{1,2\},3\}\). Các phát biểu \(1\in D\), \(\{1,2\}\in D\), \(3\in D\) đúng hay sai?

**Lời giải:** Lần lượt sai, đúng, đúng. Tập \(D\) có hai phần tử ở mức ngoài cùng: tập \(\{1,2\}\) và số 3.

### Bài 4: Công thức tạo phần tử

Tìm:

\[
E=\{k^2:k\in\{-2,-1,0,1,2\}\}.
\]

**Lời giải:** \(E=\{0,1,4\}\), nên \(|E|=3\). Hai tham số \(k=-1,1\) cùng tạo 1; hai tham số \(k=-2,2\) cùng tạo 4.

### Bài 5: Tập rỗng lồng nhau

So sánh số phần tử của \(\varnothing\), \(\{\varnothing\}\) và \(\{\{\varnothing\}\}\).

**Lời giải:** Số phần tử lần lượt là 0, 1, 1. Tập cuối có phần tử duy nhất là \(\{\varnothing\}\); nó không có tập rỗng như một phần tử trực tiếp.

### Bài 6: Viết một mô tả chính xác

Mô tả tập các số nguyên chẵn dương không vượt quá 10 theo hai cách ngoài liệt kê.

**Lời giải:** Dùng điều kiện:

\[
\{x\in\mathbb Z:0<x\le10\land\exists k\in\mathbb Z,\ x=2k\}.
\]

Dùng công thức tạo:

\[
\{2k:k\in\mathbb Z,\ 1\le k\le5\}.
\]

Cả hai đều cho \(\{2,4,6,8,10\}\). Nếu cho \(k=0\), số 0 sẽ xuất hiện và không còn đúng yêu cầu “dương”.

## 17. Cách đọc một mô tả tập trước khi sử dụng

Hãy xác định phần tử là loại đối tượng nào, miền xét nằm ở đâu và điều kiện để thuộc tập là gì. Nếu có dấu ngoặc lồng nhau, đọc mức ngoài cùng trước. Nếu có công thức tạo, kiểm tra các tham số khác nhau có thể cho cùng một giá trị không. Nếu có dấu ba chấm, cần biết quy luật đủ rõ để tiếp tục lập luận.

Những thao tác này giúp chuyển một mô tả tập thành các phát biểu thành viên chính xác. Từ đó, ta có nền để học các quan hệ giữa tập hợp, phép toán tập hợp và cách dùng tập hợp để định nghĩa các cấu trúc toán học trong khoa học máy tính.