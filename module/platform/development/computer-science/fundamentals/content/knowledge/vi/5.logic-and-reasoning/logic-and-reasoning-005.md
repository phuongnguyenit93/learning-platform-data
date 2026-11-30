# Vị từ, miền xét và lượng từ với mọi, tồn tại

## 1. Từ mệnh đề cụ thể đến phát biểu về cả một tập đối tượng

Xét hai câu trong một nền tảng học tập:

- “Học viên An đã hoàn thành bài 5.”
- “Mọi học viên đã hoàn thành ít nhất một bài.”

Câu thứ nhất nói về **một học viên và một bài cụ thể**. Câu thứ hai nói về **toàn bộ học viên** và yêu cầu tìm **ít nhất một bài** cho mỗi người. Nếu chỉ sử dụng logic mệnh đề với các ký hiệu đúng/sai độc lập, ta khó mô tả ngắn gọn mối quan hệ này, đặc biệt khi số học viên thay đổi.

**Logic vị từ (predicate logic)** mở rộng logic mệnh đề bằng cách mô tả thuộc tính, quan hệ, biến và phạm vi đối tượng mà các biến có thể nhận. Hai lượng từ cơ bản là:

- **Với mọi** (universal quantifier): ký hiệu \(\forall\).
- **Tồn tại** (existential quantifier): ký hiệu \(\exists\).

Cùng với **miền xét (domain of discourse)**, chúng giúp viết phát biểu rõ nghĩa, kiểm tra đúng/sai và lập luận về chương trình, cấu trúc dữ liệu, cơ sở dữ liệu và thuật toán.

Mục tiêu của bài:

1. Hiểu vị từ khác mệnh đề như thế nào và vì sao cần xác định miền xét.
2. Dịch chính xác các câu có “mọi”, “có ít nhất một”, “không ai”, “duy nhất một” thành công thức.
3. Xác định phạm vi của lượng từ và phân biệt biến tự do với biến bị ràng buộc.
4. Hiểu vì sao thứ tự lượng từ có thể làm đổi hoàn toàn ý nghĩa.
5. Phủ định, chứng minh và bác bỏ những phát biểu có lượng từ.
6. Ứng dụng vào đặc tả thuật toán, kiểm tra dữ liệu và truy vấn SQL.

## 2. Vị từ: phát biểu có biến và điều kiện

Một **mệnh đề** là một phát biểu có thể được đánh giá đúng hoặc sai trong một cách diễn giải xác định. Ví dụ, “2 là số chẵn” là đúng; “7 chia hết cho 4” là sai.

Một **vị từ** là một biểu thức chứa biến, mô tả tính chất hoặc quan hệ. Khi gán giá trị thích hợp cho biến hoặc đưa biến vào phạm vi một lượng từ, biểu thức mới trở thành phát biểu có thể đánh giá đúng/sai.

Đặt:

\[
P(x):\quad x\text{ là số chẵn}.
\]

- `P(4)` đúng.
- `P(7)` sai.
- `P(x)` khi chưa biết `x` là gì vẫn là một **công thức mở**; chưa thể gán một giá trị chân lý duy nhất.

Vị từ có thể nhận nhiều đối số:

\[
Completed(s,l):\quad \text{học viên }s\text{ đã hoàn thành bài }l.
\]

\[
Greater(a,b):\quad a>b.
\]

Các ví dụ này có **hai đối số**; vị từ `P(x)` có một đối số. Số lượng đối số được gọi là **ngôi (arity)** của vị từ.

| Biểu thức | Ý nghĩa | Đã xác định đúng/sai chưa? |
| --- | --- | --- |
| `Even(x)` | x là số chẵn | Chưa, nếu x vẫn tự do |
| `Even(12)` | 12 là số chẵn | Có: đúng |
| `Completed(An, Bài5)` | An hoàn thành bài 5 | Có, khi dữ liệu và cách hiểu đã xác định |
| `Completed(s,l)` | s hoàn thành l | Chưa, nếu s và l còn tự do |
| `2 + 3 = 5` | Phép đẳng thức cụ thể | Có: đúng |

**Phân biệt phép gán và quan hệ:** trong mã lập trình, `x = 5` có thể là thao tác gán; trong công thức toán học, \(x=5\) là **mệnh đề về tính bằng nhau**. Không được suy luận tính đúng đắn của công thức logic chỉ bằng cách đọc theo cú pháp một ngôn ngữ lập trình bất kỳ.

### 2.1. Không phải mọi biểu thức có biến đều là vị từ

Biểu thức \(x+1\) trả về **một giá trị**, không tự khẳng định điều gì đúng hoặc sai. Trong khi đó \(x+1>5\) là **vị từ**, bởi với một giá trị hợp lệ của `x` ta có thể kiểm tra nó đúng hay sai.

Một hàm và một vị từ đôi khi được liên hệ qua kết quả Boolean trong lập trình:

~~~python
def la_so_chan(x: int) -> bool:
    return x % 2 == 0

print(la_so_chan(4))  # True
print(la_so_chan(7))  # False
~~~

Đây là một **cách cài đặt** vị từ; vị từ toán học không mặc nhiên đồng nghĩa với hàm Python. Hàm có thể gây ngoại lệ, chạy không kết thúc hoặc có tác dụng phụ, trong khi ký hiệu toán học thường được xét trong một mô hình đã xác định.

## 3. Miền xét quyết định phát biểu đang nói về ai hoặc cái gì

**Miền xét** là tập các đối tượng mà biến được phép nhận. Những ký hiệu thường gặp:

- \(\mathbb N\): số tự nhiên (cần nói rõ có bao gồm 0 hay không khi quan trọng).
- \(\mathbb Z\): số nguyên.
- \(\mathbb R\): số thực.
- `Students`: tập học viên trong một khóa hoặc trong toàn hệ thống.
- `Lessons(c)`: tập bài học thuộc khóa `c`.

Hãy xét phát biểu:

\[
\exists x,\quad x^2=4.
\]

Nếu `x` thuộc số nguyên, phát biểu đúng: `x = 2` hoặc `x = −2`. Nếu miền xét là số tự nhiên, phát biểu vẫn đúng vì `x = 2`. Nhưng nếu miền xét là tập số nguyên dương lớn hơn 5 thì phát biểu sai. **Cùng một công thức, khác miền xét có thể đổi giá trị chân lý.**

Ví dụ khác:

\[
\forall x,\quad x^2\ge 0.
\]

Phát biểu đúng khi `x` thuộc số thực; nhưng nếu thay miền thành số phức thì ký hiệu \(\ge\) không có cách hiểu thứ tự thông thường như trên số thực. Lúc này không nên đơn giản nói công thức “sai”; trước hết phải **làm rõ hoặc thay đổi cách diễn giải**.

### 3.1. Giới hạn miền bằng ký hiệu

Ta thường viết:

\[
\forall x\in D:\ P(x)
\]

nghĩa là “với mọi phần tử `x` của tập `D`, tính chất `P(x)` đều đúng”.

Tương tự:

\[
\exists x\in D:\ P(x)
\]

nghĩa là “có ít nhất một phần tử `x` của `D` làm `P(x)` đúng”.

Trong logic bậc nhất thông thường, lượng từ có thể chạy trên một miền nền không rỗng và ký hiệu `x ∈ D` được viết bằng một quan hệ thuộc tập. Khi đó, hai cách viết có giới hạn là dạng rút gọn:

\[
\forall x\in D:\ P(x)
\quad\equiv\quad
\forall x\,(x\in D\Rightarrow P(x)).
\]

\[
\exists x\in D:\ P(x)
\quad\equiv\quad
\exists x\,(x\in D\land P(x)).
\]

Sự khác nhau giữa **kéo theo** \(\Rightarrow\) và **và** \(\land\) là thiết yếu. Với “mọi phần tử thuộc D”, ta cần các phần tử ngoài `D` không làm phát biểu sai; với “tồn tại phần tử thuộc D”, nhân chứng bắt buộc phải thực sự thuộc `D`.

### 3.2. Miền xét trong phần mềm thường là một tập đã lọc

“**Mọi học viên đã đăng ký khóa C** có điểm từ 5 trở lên” khác với “mọi tài khoản trong hệ thống có điểm từ 5 trở lên”.

Nếu tập `Enrolled(C)` là những học viên đã đăng ký khóa `C`, ta viết:

\[
\forall s\in Enrolled(C):\ Score(s,C)\ge 5.
\]

Cách viết tránh lẫn phạm vi **toàn hệ thống**, **một khóa học** và **một nhóm học viên có trạng thái cụ thể**. Trong truy vấn dữ liệu hoặc đặc tả API, xác định đúng tập này thường quan trọng ngang với phép so sánh bên trong.

## 4. Lượng từ “với mọi”: \(\forall\)

Một phát biểu phổ quát có dạng:

\[
\forall x\in D:\ P(x).
\]

Nó đúng nếu **mọi** đối tượng trong `D` đều thỏa `P`. Chỉ cần **một phản ví dụ** thuộc `D` không thỏa `P` thì toàn bộ phát biểu sai.

Ví dụ với miền số nguyên:

\[
\forall x\in\mathbb Z:\ x^2\ge0.
\]

Phát biểu đúng. Trong khi đó:

\[
\forall x\in\mathbb Z:\ x>0
\]

sai vì `x = 0` (hoặc `x = −1`) là phản ví dụ.

### 4.1. Đọc chính xác “mọi A đều là B”

Câu “Mọi học viên đã đăng ký đều có mã học viên” tương ứng:

\[
\forall x:\ Registered(x)\Rightarrow HasStudentId(x).
\]

Không nên viết:

\[
\forall x:\ Registered(x)\land HasStudentId(x),
\]

vì công thức này yêu cầu **mọi đối tượng trong toàn miền vừa đăng ký vừa có mã**, mạnh hơn phát biểu ban đầu rất nhiều.

Nếu miền đã được giới hạn chính xác là `RegisteredStudents`, có thể viết gọn:

\[
\forall s\in RegisteredStudents:\ HasStudentId(s).
\]

**Mẹo dịch:** “Mọi A đều là B” thường dùng điều kiện “**nếu là A thì là B**” khi lượng từ chạy trên một miền rộng hơn nhóm A.

### 4.2. Trên tập hữu hạn: một phép hội lớn

Với `D = {a, b, c}`:

\[
\forall x\in D:\ P(x)
\quad\equiv\quad
P(a)\land P(b)\land P(c).
\]

Phát biểu chỉ đúng khi cả ba thành phần đều đúng. Cách mở rộng này giúp hiểu toán tử `all` trong lập trình.

### 4.3. Tập rỗng và tính đúng hiển nhiên

Nếu `D = ∅` thì:

\[
\forall x\in\varnothing:\ P(x)
\quad\text{là đúng}.
\]

Điều này gọi là **đúng một cách hiển nhiên do không có phản ví dụ (vacuous truth)**. Chẳng hạn “mọi học viên trong lớp trống đều đã hoàn thành bài” đúng theo định nghĩa logic, dù không có học viên nào đã thực sự hoàn thành.

Đây **không phải** khẳng định rằng có học viên tồn tại; nó chỉ nói “không có phần tử nào trong tập xét vi phạm điều kiện”. Trong ứng dụng, nếu nghiệp vụ đòi “có ít nhất một học viên và tất cả đều đạt”, ta phải bổ sung:

\[
\bigl(\exists s\in Students:\ \mathrm{True}\bigr)
\land
\bigl(\forall s\in Students:\ Passed(s)\bigr).
\]

Ở đây \(\mathrm{True}\) là vị từ luôn đúng, nên vế đầu chỉ kiểm tra tập `Students` không rỗng. Không nên dùng riêng lượng từ \(\forall\) để thể hiện yêu cầu tồn tại.

## 5. Lượng từ “tồn tại”: \(\exists\)

Một phát biểu tồn tại có dạng:

\[
\exists x\in D:\ P(x).
\]

Nó đúng khi tìm được **ít nhất một nhân chứng (witness)** thuộc `D` làm `P(x)` đúng.

Ví dụ:

\[
\exists x\in\mathbb Z:\ x^2=25.
\]

Đúng vì `x = 5` là một nhân chứng; `x = −5` cũng là nhân chứng.

Phát biểu:

\[
\exists x\in\mathbb N:\ x<0
\]

sai trong miền số tự nhiên vì không có nhân chứng hợp lệ.

### 5.1. “Có một” thường là “ít nhất một”

Trong ngôn ngữ tự nhiên, câu “Có một học viên đạt điểm tuyệt đối” thường được hiểu theo nghĩa **có ít nhất một**. Nó không loại trừ trường hợp nhiều người cùng đạt:

\[
\exists s\in Students:\ Score(s)=10.
\]

Nếu muốn nói **chính xác một người**, phải viết thêm điều kiện duy nhất (xem mục 6).

### 5.2. Trên tập hữu hạn: một phép tuyển lớn

Với `D = {a, b, c}`:

\[
\exists x\in D:\ P(x)
\quad\equiv\quad
P(a)\lor P(b)\lor P(c).
\]

Chỉ cần ít nhất một thành phần đúng. Với tập rỗng, không có thành phần nào để làm nhân chứng nên:

\[
\exists x\in\varnothing:\ P(x)
\quad\text{là sai}.
\]

### 5.3. Dùng dấu “và” để bảo đảm nhân chứng thuộc tập mong muốn

Câu “Có một học viên đã đăng ký và đạt điểm 10” có thể viết:

\[
\exists s:\ Registered(s)\land Score(s)=10.
\]

Nếu thay \(\land\) bằng \(\Rightarrow\):

\[
\exists s:\ Registered(s)\Rightarrow Score(s)=10,
\]

thì một đối tượng **chưa đăng ký** có thể khiến mệnh đề kéo theo đúng. Do đó công thức này không thể hiện đúng yêu cầu. Đây là lỗi dịch câu rất phổ biến.

## 6. “Đúng một”, “ít nhất k” và “tối đa k”

Hai lượng từ \(\forall\) và \(\exists\) đủ để xây dựng các yêu cầu số lượng phức tạp hơn khi có quan hệ bằng nhau.

### 6.1. Tồn tại duy nhất: \(\exists!\)

\[
\exists!x\in D:\ P(x)
\]

đọc là “có **đúng một** `x` thuộc `D` thỏa `P(x)`”.

Nó đồng thời yêu cầu:

1. **Tồn tại** ít nhất một `x` thỏa `P`.
2. **Không có hai** đối tượng khác nhau cùng thỏa `P`.

Viết tường minh:

\[
\exists x\in D:\left(
P(x)\land
\forall y\in D:\bigl(P(y)\Rightarrow y=x\bigr)
\right).
\]

Ví dụ: trong mô hình dữ liệu có khóa định danh duy nhất, yêu cầu “đúng một bản ghi mang mã `id = 42`” là một mệnh đề \(\exists!\) **nếu đồng thời biết mã 42 có tồn tại**. Ràng buộc khóa duy nhất thường chỉ bảo đảm **tối đa một** hàng mang mã đó, chưa bảo đảm **ít nhất một** hàng.

### 6.2. “Ít nhất hai”

\[
\exists x,y\in D:\ x\ne y\land P(x)\land P(y).
\]

Điều kiện \(x\ne y\) không thể bỏ nếu cần **hai đối tượng phân biệt**; nếu bỏ, cùng một đối tượng có thể làm chứng cho cả hai biến.

### 6.3. “Tối đa một”

\[
\forall x,y\in D:
\bigl(P(x)\land P(y)\bigr)\Rightarrow x=y.
\]

Nếu không có phần tử nào thỏa `P` thì phát biểu “tối đa một” vẫn đúng. Đây là điểm khác với “đúng một”.

### 6.4. “Đúng hai”

Kết hợp tồn tại ít nhất hai nhân chứng phân biệt với điều kiện mọi đối tượng thỏa `P` phải là một trong hai:

\[
\exists x,y\in D:\ 
x\ne y\land P(x)\land P(y)
\land\forall z\in D:\bigl(P(z)\Rightarrow(z=x\lor z=y)\bigr).
\]

Cùng cách xây dựng này có thể mô tả “ít nhất k”, “tối đa k”, “đúng k”, dù công thức có thể dài khi `k` lớn.

## 7. Phạm vi lượng từ, biến tự do và biến bị ràng buộc

Một lượng từ **ràng buộc** biến trong phần công thức thuộc phạm vi của nó.

Xét:

\[
\forall x\in\mathbb Z:\ \exists y\in\mathbb Z:\ y>x.
\]

Cả `x` và `y` đều bị ràng buộc; công thức không còn biến tự do và có thể đánh giá đúng/sai trong mô hình đã nêu.

Trong công thức:

\[
P(x)\land \exists y:\ R(x,y),
\]

`y` bị ràng buộc trong `R(x,y)`, còn `x` vẫn **tự do** nếu không có lượng từ ngoài nào ràng buộc nó. Công thức phụ thuộc vào giá trị `x`.

### 7.1. Dấu ngoặc quyết định phạm vi

So sánh:

\[
(\forall x\in D:\ P(x))\land Q(y)
\]

và

\[
\forall x\in D:\ \bigl(P(x)\land Q(x)\bigr).
\]

Ở công thức đầu, `Q(y)` nằm ngoài phạm vi lượng từ và `y` vẫn tự do. Công thức sau yêu cầu mỗi phần tử `x` thỏa cả `P` lẫn `Q`.

Khi dịch yêu cầu, hãy đặt ngoặc để tránh việc một lượng từ vô tình áp dụng cho quá nhiều hoặc quá ít thành phần.

### 7.2. Đổi tên biến bị ràng buộc

Nếu không làm ảnh hưởng tới biến tự do khác, các công thức sau tương đương:

\[
\forall x\in D:\ P(x)
\quad\equiv\quad
\forall t\in D:\ P(t).
\]

Đó là **đổi tên biến ràng buộc** (alpha-renaming). Tên `x` không mang ý nghĩa đặc biệt; cấu trúc liên hệ giữa các biến mới quan trọng.

Cần tránh **bắt giữ biến (variable capture)** khi đổi tên. Ví dụ, không được tùy tiện đổi tên biến bị ràng buộc thành tên vốn đang xuất hiện như biến tự do bên trong công thức, làm thay đổi phạm vi và ý nghĩa.

## 8. Nhiều lượng từ: thứ tự có thể thay đổi hoàn toàn ý nghĩa

Đây là phần quan trọng nhất khi chuyển yêu cầu tự nhiên thành logic.

### 8.1. “Ai cũng có một người giúp” khác “có một người giúp tất cả”

Gọi `Helps(y,x)` là “người `y` giúp người `x`”. So sánh:

\[
\forall x\in People:\ \exists y\in People:\ Helps(y,x).
\]

> Với **mỗi người x**, có **ít nhất một người y** giúp x. Người giúp **có thể khác nhau** theo x.

Với:

\[
\exists y\in People:\ \forall x\in People:\ Helps(y,x).
\]

> Có **một người y cố định** giúp **mọi người x**.

Phát biểu thứ hai thường mạnh hơn: nếu có một người giúp tất cả, thì mỗi người chắc chắn có người giúp, giả sử miền người đang xét không rỗng. Nhưng chiều ngược lại không đúng: mỗi người có thể được một người khác nhau giúp.

Ví dụ ba người An, Bình, Chi:

| Người cần giúp | Người giúp |
| --- | --- |
| An | Bình |
| Bình | Chi |
| Chi | An |

Mỗi người đều có ai đó giúp nên \(\forall x\exists y\,Helps(y,x)\) đúng. Không có một người duy nhất giúp cả ba trong bảng, nên \(\exists y\forall x\,Helps(y,x)\) sai.

### 8.2. Ví dụ toán học dễ kiểm chứng

Trên miền số nguyên:

\[
\forall x\in\mathbb Z:\ \exists y\in\mathbb Z:\ y>x
\]

đúng. Với mỗi `x`, có thể chọn `y = x + 1`.

Nhưng:

\[
\exists y\in\mathbb Z:\ \forall x\in\mathbb Z:\ y>x
\]

sai: không có một số nguyên cố định lớn hơn mọi số nguyên. Khi một người đề xuất `y`, chỉ cần lấy `x = y + 1` để bác bỏ.

### 8.3. Mô tả bằng bảng quan hệ học viên – bài học

Cho `Completed(s,l)` nghĩa là học viên `s` hoàn thành bài `l`.

\[
\forall s\in Students:\ \exists l\in Lessons:\ Completed(s,l)
\]

nghĩa là **mọi học viên đều đã hoàn thành ít nhất một bài**, nhưng mỗi học viên có thể hoàn thành bài khác nhau.

\[
\exists l\in Lessons:\ \forall s\in Students:\ Completed(s,l)
\]

nghĩa là **có ít nhất một bài mà tất cả học viên đều đã hoàn thành**.

Hai phát biểu này không tương đương. Chúng cũng khác với:

\[
\forall s\in Students:\ \forall l\in Lessons:\ Completed(s,l),
\]

nghĩa là **mọi học viên đều đã hoàn thành mọi bài**.

### 8.4. Hai lượng từ cùng loại

Trong trường hợp các miền cố định và cùng cách diễn giải:

\[
\forall x\in D:\ \forall y\in E:\ R(x,y)
\quad\equiv\quad
\forall y\in E:\ \forall x\in D:\ R(x,y).
\]

Tương tự:

\[
\exists x\in D:\ \exists y\in E:\ R(x,y)
\quad\equiv\quad
\exists y\in E:\ \exists x\in D:\ R(x,y).
\]

Tuy nhiên, **không được tự ý đổi chỗ** \(\forall\) và \(\exists\). Nếu miền trong phụ thuộc vào biến ngoài, chẳng hạn `y ∈ Lessons(x)`, còn phải xét sự phụ thuộc ấy trước khi biến đổi.

### 8.5. Gợi ý đọc từ trái sang phải

Đối với công thức \(\forall x\exists y\,R(x,y)\):

1. Chọn **bất kỳ** `x` hợp lệ.
2. Sau khi biết `x`, được phép tìm một `y` thích hợp.
3. Kiểm tra `R(x,y)`.

Đối với \(\exists y\forall x\,R(x,y)\):

1. Phải chọn **một `y` trước**, khi chưa biết đối tượng `x` nào sẽ được xét.
2. Giữ **nguyên `y` đó** cho mọi `x`.
3. Kiểm tra `R(x,y)` trong mọi trường hợp.

Tư duy “ai được chọn trước, ai có thể phụ thuộc vào ai” là cách rất hiệu quả để tránh dịch sai thứ tự lượng từ.

## 9. Phủ định lượng từ: “không phải tất cả” và “không có ai”

Trong logic cổ điển hai giá trị, quy tắc nền tảng là:

\[
\neg(\forall x\in D:\ P(x))
\quad\equiv\quad
\exists x\in D:\ \neg P(x).
\]

\[
\neg(\exists x\in D:\ P(x))
\quad\equiv\quad
\forall x\in D:\ \neg P(x).
\]

Diễn đạt bằng lời:

- **Không phải mọi phần tử đều đạt** \(\Leftrightarrow\) **tồn tại ít nhất một phần tử không đạt**.
- **Không tồn tại phần tử nào đạt** \(\Leftrightarrow\) **mọi phần tử đều không đạt**.

Đây là quy tắc De Morgan cho lượng từ.

### 9.1. Ví dụ với điểm số

Phát biểu gốc:

\[
\forall s\in Students:\ Score(s)\ge5.
\]

Phủ định:

\[
\exists s\in Students:\ Score(s)<5.
\]

Nó **không tương đương** với câu “mọi học viên đều dưới 5”:

\[
\forall s\in Students:\ Score(s)<5.
\]

Một học viên không đạt đã đủ bác bỏ phát biểu “tất cả đạt”; không cần cả lớp đều trượt.

Ví dụ khác:

\[
\neg\bigl(\exists s\in Students:\ Score(s)=10\bigr)
\]

tương đương:

\[
\forall s\in Students:\ Score(s)\ne10.
\]

### 9.2. Phủ định công thức có nhiều lượng từ

Hãy phủ định:

\[
\forall s\in Students:\ \exists l\in Lessons:\ Completed(s,l).
\]

Dùng quy tắc lần lượt từ ngoài vào trong:

\[
\neg\forall s\exists l\,Completed(s,l)
\equiv
\exists s\neg\exists l\,Completed(s,l)
\equiv
\exists s\forall l\,\neg Completed(s,l).
\]

Kết quả đọc là:

> Có ít nhất một học viên **chưa hoàn thành bất kỳ bài nào**.

Đây là phủ định của “mỗi học viên đã hoàn thành ít nhất một bài”. Nó không có nghĩa “không có học viên nào hoàn thành bài”.

Với ba lượng từ:

\[
\neg\left(\forall x\ \exists y\ \forall z:\ R(x,y,z)\right)
\equiv
\exists x\ \forall y\ \exists z:\ \neg R(x,y,z).
\]

**Mỗi khi đi qua dấu phủ định, đổi \(\forall\leftrightarrow\exists\)** và đẩy phủ định vào phần mệnh đề bên trong.

### 9.3. Phủ định điều kiện kết hợp

Quy tắc De Morgan cho kết nối logic:

\[
\neg(P\land Q)\equiv\neg P\lor\neg Q
\]

\[
\neg(P\lor Q)\equiv\neg P\land\neg Q.
\]

Với kéo theo:

\[
\neg(P\Rightarrow Q)\equiv P\land\neg Q.
\]

Ví dụ, phủ định câu “mọi tài khoản đã đăng ký đều có email”:

\[
\neg\forall u:\ Registered(u)\Rightarrow HasEmail(u)
\]

chính là:

\[
\exists u:\ Registered(u)\land\neg HasEmail(u).
\]

Phản ví dụ phải **vừa đăng ký vừa không có email**. Một người chưa đăng ký và không có email **không phải** phản ví dụ cho yêu cầu gốc.

## 10. Từ công thức logic đến chứng minh và phản ví dụ

Viết công thức đúng mới là bước đầu. Để khẳng định phát biểu đúng, cần lập luận hoặc bằng chứng phù hợp với lượng từ.

| Phát biểu cần chứng minh | Cách tiếp cận chủ yếu |
| --- | --- |
| \(\forall x\in D:\ P(x)\) | Chọn một `x` **bất kỳ** thuộc `D`; chứng minh `P(x)` từ giả định |
| \(\exists x\in D:\ P(x)\) | Đưa ra một **nhân chứng cụ thể** và kiểm tra nó thuộc `D`, thỏa `P` |
| \(\neg\forall x\in D:\ P(x)\) | Tìm **một phản ví dụ** `x ∈ D` khiến `P(x)` sai |
| \(\neg\exists x\in D:\ P(x)\) | Chứng minh **mọi** `x ∈ D` đều không thỏa `P` |
| \(\forall x\exists y\,R(x,y)\) | Chọn `x` tùy ý, **xây dựng `y` phụ thuộc vào x** |
| \(\exists y\forall x\,R(x,y)\) | Đưa ra **một `y` cố định**, chứng minh đúng với mọi `x` |

### 10.1. Chứng minh tồn tại bằng nhân chứng

Phát biểu:

\[
\exists n\in\mathbb Z:\ n^2=49.
\]

Chọn `n = 7`. Ta có \(7^2=49\) và `7 ∈ ℤ`, nên phát biểu đúng. Không nhất thiết phải liệt kê mọi nhân chứng.

### 10.2. Chứng minh phổ quát bằng phần tử bất kỳ

Phát biểu:

\[
\forall n\in\mathbb Z:\ n(n+1)\text{ là số chẵn}.
\]

Lấy số nguyên `n` tùy ý. Hai số liên tiếp `n` và `n+1` luôn có một số chẵn; tích của chúng vì thế chẵn. Lập luận không dùng một giá trị đặc biệt nào của `n` nên kết luận áp dụng cho mọi số nguyên.

Việc kiểm tra 5 hay 5.000 giá trị bằng chương trình chỉ là **kiểm thử**, chưa phải chứng minh phổ quát trên tập vô hạn.

### 10.3. Bác bỏ phát biểu phổ quát bằng một phản ví dụ

Phát biểu:

\[
\forall n\in\mathbb N:\ n\text{ là số nguyên tố}.
\]

Sai. Số `n = 4` thuộc `ℕ` nhưng không nguyên tố. Một phản ví dụ hợp lệ đủ bác bỏ phát biểu.

### 10.4. Bác bỏ tồn tại bằng chứng minh bất khả

Phát biểu:

\[
\exists n\in\mathbb Z:\ 2n=1.
\]

Sai. Với mọi số nguyên `n`, `2n` là số chẵn, không thể bằng 1 là số lẻ. Ở đây không thể chỉ thử một vài số nguyên rồi kết luận “không tồn tại”.

### 10.5. Lưu ý khi suy luận từ một đối tượng tùy ý

Từ “đã chứng minh `P(a)` cho một phần tử `a` tùy ý, không có giả định riêng về nó” ta có thể tổng quát hóa thành \(\forall x\,P(x)\). Nhưng không được dùng **một nhân chứng đặc biệt** rồi kết luận mọi đối tượng đều thỏa.

Ví dụ, “`P(2)` đúng” không suy ra “\(\forall n\in\mathbb Z:\ P(n)\) đúng”. Tương tự, khi chứng minh \(\exists y\), việc chọn nhân chứng phải đáp ứng phạm vi và các giả định đã xác định; không được coi nhân chứng do một lượng từ tồn tại cấp ra là tùy ý để suy ra kết luận phổ quát.

## 11. Ba mẫu logic thường dùng trong đặc tả chương trình

Khi chuyển yêu cầu sang kiểm tra trên dữ liệu, ba cấu trúc sau xuất hiện liên tục.

### 11.1. Tất cả phần tử đều thỏa điều kiện

\[
\forall x\in D:\ Valid(x).
\]

Dùng cho dữ liệu đầu vào hợp lệ, quyền truy cập, tính có thứ tự, bất biến và ràng buộc chung.

Ví dụ: “Mọi điểm trong danh sách nằm trong khoảng 0–10”.

\[
\forall d\in Scores:\ 0\le d\le10.
\]

### 11.2. Có ít nhất một phần tử thỏa điều kiện

\[
\exists x\in D:\ Match(x).
\]

Dùng cho tìm kiếm, kiểm tra có kết quả, phát hiện lỗi hoặc yêu cầu ít nhất một đối tượng.

Ví dụ: “Có ít nhất một học viên chưa hoàn tất bài bắt buộc”.

\[
\exists s\in Students:\ \exists l\in RequiredLessons:\ \neg Completed(s,l).
\]

### 11.3. Không phần tử nào thỏa điều kiện

\[
\neg\exists x\in D:\ Forbidden(x)
\quad\equiv\quad
\forall x\in D:\ \neg Forbidden(x).
\]

Ví dụ: “Không bản ghi nào có số lượng âm”.

\[
\neg\exists r\in Records:\ Quantity(r)<0.
\]

Trong thiết kế hệ thống, phát biểu này có thể tương ứng với một ràng buộc dữ liệu được kiểm tra mỗi lần cập nhật.

## 12. Python: `all`, `any` và hành vi trên tập rỗng

Python có hai hàm gần với lượng từ trên một dãy hữu hạn:

- `all(iterable)`: trả về `True` khi **mọi** phần tử của iterable được xét là đúng.
- `any(iterable)`: trả về `True` khi **có ít nhất một** phần tử được xét là đúng.

~~~python
diem = [8, 7, 9]

tat_ca_dat = all(d >= 5 for d in diem)
co_diem_tuyet_doi = any(d == 10 for d in diem)
co_diem_duoi_5 = any(d < 5 for d in diem)

print(tat_ca_dat)         # True
print(co_diem_tuyet_doi)  # False
print(co_diem_duoi_5)     # False
~~~

Các biểu thức trên lần lượt biểu diễn:

\[
\forall d\in diem:\ d\ge5
\]

\[
\exists d\in diem:\ d=10
\]

\[
\exists d\in diem:\ d<5.
\]

### 12.1. Dãy rỗng là trường hợp cần kiểm tra có chủ đích

~~~python
print(all([]))  # True
print(any([]))  # False
~~~

Điều này khớp với ngữ nghĩa logic:

\[
\forall x\in\varnothing:\ P(x)\text{ là đúng}
\]

và

\[
\exists x\in\varnothing:\ P(x)\text{ là sai}.
\]

Nếu quy tắc nghiệp vụ là “bài kiểm tra hợp lệ phải có ít nhất một điểm và tất cả điểm ≥ 5”, nên viết rõ:

~~~python
def danh_sach_diem_hop_le(diem: list[int]) -> bool:
    return len(diem) > 0 and all(0 <= d <= 10 for d in diem)

def du_dieu_kien_qua_mon(diem: list[int]) -> bool:
    return len(diem) > 0 and all(d >= 5 for d in diem)
~~~

Hai hàm trả lời **hai câu hỏi khác nhau**; trong hệ thống thực tế có thể cần ghép kiểm tra miền điểm hợp lệ và điều kiện qua môn.

### 12.2. Phủ định `all` và `any`

~~~python
diem = [8, 4, 9]

khong_phai_tat_ca_dat = not all(d >= 5 for d in diem)
co_it_nhat_mot_diem_truot = any(d < 5 for d in diem)

assert khong_phai_tat_ca_dat == co_it_nhat_mot_diem_truot
~~~

Tương ứng với:

\[
\neg\forall d\in diem:\ d\ge5
\quad\equiv\quad
\exists d\in diem:\ d<5.
\]

Có thể dùng quy tắc này để biến một điều kiện khó đọc thành cách kiểm tra lỗi trực tiếp hơn.

### 12.3. Ngắn mạch và chi phí thuật toán

`all` có thể dừng ngay khi gặp điều kiện sai; `any` có thể dừng ngay khi gặp điều kiện đúng. Vì vậy với `n` phần tử và vị từ kiểm tra có chi phí hằng số, số lần kiểm tra trong trường hợp xấu nhất là `O(n)`, nhưng nhiều dữ liệu có thể dừng sớm.

Nếu vị từ tốn chi phí cao, ví dụ truy vấn mạng, cần tính thêm chi phí ấy. Hơn nữa, không nên dựa vào tác dụng phụ khi dùng generator cho `all`/`any`: vì đánh giá ngắn mạch nên **không phải mọi phần tử đều nhất thiết được xử lý**.

## 13. Tính có thứ tự của mảng dưới dạng lượng từ

Một mảng được sắp xếp không giảm nếu mỗi cặp phần tử kề nhau đều đúng thứ tự.

Với mảng `a` có độ dài `n`:

\[
\forall i\in\{0,\ldots,n-2\}:\ a[i]\le a[i+1].
\]

Đây là điều kiện tương đương với:

\[
\forall i,j:\ 0\le i<j<n\Rightarrow a[i]\le a[j].
\]

Điều kiện chỉ xét cặp kề nhau là đủ nhờ tính bắc cầu của quan hệ \(\le\). Với mảng 0 hoặc 1 phần tử, không có cặp kề nhau nào vi phạm, nên mảng được coi là có thứ tự.

~~~python
def da_sap_xep_khong_giam(a: list[int]) -> bool:
    return all(a[i] <= a[i + 1] for i in range(len(a) - 1))

print(da_sap_xep_khong_giam([1, 2, 2, 5]))  # True
print(da_sap_xep_khong_giam([1, 4, 3]))     # False
print(da_sap_xep_khong_giam([]))            # True
~~~

Điều kiện tồn tại của mảng **chưa sắp xếp** là phủ định tương ứng:

\[
\exists i\in\{0,\ldots,n-2\}:\ a[i]>a[i+1].
\]

~~~python
def co_nghich_the_ke_nhau(a: list[int]) -> bool:
    return any(a[i] > a[i + 1] for i in range(len(a) - 1))
~~~

Cả hai phương pháp duyệt tối đa `n − 1` cặp nên có thời gian `O(n)` trong mô hình truy cập phần tử mảng hiệu quả. Đây là ví dụ trực tiếp cho thấy **logic về mọi/tồn tại** vừa giúp mô tả tính đúng, vừa dẫn đến một thuật toán kiểm tra.

### 13.1. Liên hệ với điều kiện trước của thuật toán

Tìm kiếm nhị phân đòi dữ liệu được sắp xếp theo quy tắc so sánh. Điều kiện trước có thể biểu diễn bằng lượng từ như trên.

Nếu một hàm `binary_search` được gọi trên dữ liệu không thỏa điều kiện này, chứng minh về tính đúng của nó không còn áp dụng. Trong hệ thống thực, có thể kiểm tra điều kiện trước khi tìm nếu cần an toàn, nhưng việc kiểm tra toàn mảng `O(n)` làm mất lợi ích độ phức tạp `O(log n)` của một truy vấn riêng. Vì vậy thiết kế thường xác định rõ **ai chịu trách nhiệm duy trì tính có thứ tự**.

## 14. Cơ sở dữ liệu: lượng từ và truy vấn trên quan hệ

Trong SQL, ta thường không viết trực tiếp \(\forall\) và \(\exists\) theo cú pháp logic, nhưng vẫn liên tục giải các câu hỏi tương ứng.

Giả sử có ba bảng:

~~~text
students(student_id, name)
lessons(lesson_id, required)
completions(student_id, lesson_id)
~~~

Một hàng trong `completions` nghĩa là học viên đã hoàn thành bài tương ứng; giả sử bảng được quản lý nhất quán để không có hàng “hoàn thành” giả hoặc trùng lặp sai nghiệp vụ.

### 14.1. “Có ít nhất một bài đã hoàn thành”

\[
\exists l\in Lessons:\ Completed(s,l).
\]

Có thể dùng `EXISTS`:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE EXISTS (
    SELECT 1
    FROM completions AS c
    WHERE c.student_id = s.student_id
);
~~~

Truy vấn trả về những học viên có ít nhất một hàng `completions`.

### 14.2. “Chưa hoàn thành bài nào”

\[
\neg\exists l\in Lessons:\ Completed(s,l).
\]

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM completions AS c
    WHERE c.student_id = s.student_id
);
~~~

`NOT EXISTS` diễn đạt trực tiếp việc **không có nhân chứng**.

### 14.3. “Đã hoàn thành mọi bài bắt buộc”

Đây là lượng từ với mọi:

\[
\forall l\in RequiredLessons:\ Completed(s,l).
\]

Bằng phủ định lượng từ:

\[
\neg\exists l\in RequiredLessons:\ \neg Completed(s,l).
\]

Đọc bằng lời: **không có bài bắt buộc nào mà học viên chưa hoàn thành**.

Có thể chuyển thành hai lần `NOT EXISTS`:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM lessons AS l
    WHERE l.required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM completions AS c
          WHERE c.student_id = s.student_id
            AND c.lesson_id = l.lesson_id
      )
);
~~~

Lưu ý: nếu **không có bài bắt buộc nào**, tất cả học viên đều thỏa phát biểu “hoàn thành mọi bài bắt buộc” theo quy tắc tập rỗng. Nếu nghiệp vụ yêu cầu tồn tại ít nhất một bài bắt buộc, cần kiểm tra thêm sự tồn tại của bài bắt buộc.

### 14.4. SQL có `NULL`: tránh áp dụng máy móc logic hai giá trị

Logic vị từ trong các ví dụ toán học ở trên sử dụng **đúng/sai**. SQL còn có trạng thái **UNKNOWN** trong nhiều phép so sánh khi gặp `NULL`. Chẳng hạn, `score >= 5` có thể là UNKNOWN nếu `score` là `NULL`.

Do đó, việc chuyển một điều kiện toán học sang SQL phải định nghĩa rõ `NULL` có nghĩa là “chưa có điểm”, “không áp dụng” hay dữ liệu thiếu, rồi dùng `IS NULL`, `IS NOT NULL` hoặc các ràng buộc dữ liệu khi phù hợp. `NOT EXISTS` kiểm tra **sự tồn tại của hàng**, không tự khắc phục mọi vấn đề của dữ liệu thiếu; các trường khóa, điều kiện lọc và mô hình dữ liệu vẫn cần chính xác.

Các truy vấn trên là mô hình minh họa; hệ thống thực cần xét khóa, quan hệ, chỉ mục, quyền truy cập và trạng thái đồng thời của dữ liệu.

## 15. Lượng từ trong đặc tả hệ thống và bất biến

Logic vị từ giúp diễn đạt điều kiện trước, điều kiện sau và bất biến của chương trình.

### 15.1. Điều kiện của một thao tác

Ví dụ, hàm xử lý danh sách điểm được yêu cầu chỉ nhận điểm nguyên từ 0 đến 10:

\[
Precondition:\quad
\forall d\in Scores:\ 0\le d\le10.
\]

Nếu còn yêu cầu danh sách không rỗng:

\[
Scores\ne\varnothing
\land
\forall d\in Scores:\ 0\le d\le10.
\]

Sau khi tính điểm cao nhất, điều kiện sau có thể viết:

\[
result\in Scores
\land
\forall d\in Scores:\ d\le result.
\]

Điều kiện “`result ∈ Scores`” rất quan trọng: nếu chỉ yêu cầu “mọi `d` đều không lớn hơn `result`”, hàm trả về một số vô cùng lớn hoặc một giá trị không xuất hiện trong danh sách cũng có thể thỏa.

### 15.2. Bất biến của dữ liệu

Giả sử mỗi đơn hàng trong bảng `Orders` phải có tổng tiền không âm:

\[
\forall o\in Orders:\ Total(o)\ge0.
\]

Đây là một bất biến mong muốn của hệ thống. Cách thực thi có thể gồm kiểm tra tại ứng dụng, ràng buộc của cơ sở dữ liệu và quản lý những thao tác cập nhật đồng thời.

Ví dụ ràng buộc khác:

\[
\forall u,v\in Users:
\bigl(UserId(u)=UserId(v)\bigr)\Rightarrow u=v.
\]

Phát biểu này yêu cầu không có hai đối tượng người dùng **phân biệt** có cùng định danh. Nếu tập `Users` bao gồm các bản ghi có thể phân biệt bằng bản sắc hàng, nó mô tả tính duy nhất của `UserId`.

### 15.3. Quan hệ giữa hai tập

Trong hệ thống khóa học, yêu cầu “mỗi bài học thuộc ít nhất một khóa học” là:

\[
\forall l\in Lessons:\ \exists c\in Courses:\ BelongsTo(l,c).
\]

Nhưng “mỗi bài học thuộc đúng một khóa học” là:

\[
\forall l\in Lessons:\ \exists!c\in Courses:\ BelongsTo(l,c).
\]

Khác biệt một ký hiệu lượng từ thể hiện khác biệt thiết kế dữ liệu rất lớn, ảnh hưởng khóa ngoại, bảng liên kết và quy tắc chỉnh sửa.

### 15.4. Phát biểu an toàn và yêu cầu tiến triển

Một bất biến như “không tồn tại bản ghi tồn kho âm” thuộc loại **điều kiện an toàn**:

\[
\neg\exists p\in Products:\ Stock(p)<0.
\]

Còn “mọi yêu cầu hợp lệ cuối cùng được xử lý hoặc nhận lỗi” có yếu tố **thời gian**. Không thể biểu diễn trọn vẹn khái niệm “cuối cùng” chỉ bằng một lượng từ trên đối tượng ở một thời điểm cố định; khi cần chứng minh các tính chất tiến triển, có thể phải bổ sung mô hình thời gian, trạng thái và giả định lập lịch. Nhận ra giới hạn biểu đạt giúp tránh nhầm một công thức tĩnh với bảo đảm vận hành theo thời gian.

## 16. Khi nào cần cẩn trọng với miền xét và dữ liệu thực?

Lập luận trên bảng hữu hạn dễ dùng, nhưng phần mềm thực có nhiều điều kiện có thể làm sai diễn giải:

| Tình huống | Rủi ro | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Tập học viên rỗng | `all` đúng dù không ai tham gia | Có yêu cầu ít nhất một học viên không? |
| Học viên bị lọc sai | Kết luận “mọi học viên” chỉ đúng trên tập thiếu | Miền xét đã bao gồm đủ đối tượng chưa? |
| Bài học thay đổi giữa các lần đọc | Hai kiểm tra có thể xét hai tập khác nhau | Có cần ảnh chụp nhất quán hoặc giao dịch không? |
| Dữ liệu `NULL` | So sánh không còn đơn giản đúng/sai | Giá trị thiếu được hiểu thế nào? |
| Dữ liệu bị trùng | Đếm “hai hàng” thành “hai đối tượng” | Đối tượng có định danh duy nhất không? |
| Thứ tự lượng từ sai | “Mỗi người có một bài” bị hiểu thành “một bài cho tất cả” | Đối tượng nào được chọn trước? |
| Không có phản ví dụ trong kiểm thử | Ngộ nhận đã chứng minh \(\forall\) | Tập thử có hữu hạn và đầy đủ không? |
| Điều kiện kéo theo dùng sai | Một đối tượng không thuộc nhóm A làm công thức tồn tại đúng | Với \(\exists\), có cần `A(x) ∧ B(x)` không? |

### 16.1. Giữ ổn định miền xét qua một phép kiểm tra

Giả sử chương trình duyệt danh sách học viên và kiểm tra “ai cũng đã nộp bài”, trong khi người khác có thể thêm học viên mới. Kết quả đúng với **ảnh chụp danh sách tại thời điểm t** chưa đủ kết luận “mọi học viên hiện tại đều đã nộp” sau khi dữ liệu thay đổi.

Khi đặc tả hệ thống, đôi lúc phải viết rõ thời điểm:

\[
\forall s\in Students(t):\ Submitted(s,t)
\]

với `Students(t)` là tập học viên ở thời điểm `t`. Cần xác định cách hệ thống tạo ra một phiên bản dữ liệu nhất quán nếu kết quả có ý nghĩa nghiệp vụ quan trọng.

### 16.2. Lượng từ không thay thế quy tắc quyền truy cập

Một truy vấn có thể chứng minh “mọi bản ghi trả về đều được sở hữu bởi người dùng `u`”, nhưng chỉ hữu ích nếu **tập bản ghi được phép xét** đã được xác định và các trường dùng để kiểm tra quyền không bị giả mạo. Mối quan hệ giữa lượng từ, tiền điều kiện và dữ liệu tin cậy là điều cần xem xét khi chuyển logic thành mã.

## 17. Chiến lược dịch câu tiếng Việt thành công thức

Một quy trình đơn giản nhưng có thể áp dụng cho phần lớn yêu cầu:

1. **Khoanh đối tượng:** học viên, bài học, điểm số, tài khoản, đơn hàng hoặc phần tử của mảng.
2. **Ghi miền xét:** `Students`, `Lessons`, \(\mathbb Z\), các chỉ số từ 0 đến `n−1`.
3. **Viết vị từ:** `Passed(s)`, `Completed(s,l)`, `Valid(x)`, `Greater(x,y)`.
4. **Nhận diện từ khóa:** “mọi”, “bất kỳ”, “không có ai”, “ít nhất một”, “đúng một”, “có một ... cho mọi ...”.
5. **Xác định thứ tự lượng từ:** câu có “mỗi ... có một ...” thường là \(\forall\exists\); “có một ... mà mọi ...” thường là \(\exists\forall\).
6. **Dùng liên kết phù hợp:** “mọi A là B” thành \(\forall x(A(x)\Rightarrow B(x))\), còn “có A là B” thành \(\exists x(A(x)\land B(x))\).
7. **Thử miền rỗng, dữ liệu nhỏ và phản ví dụ:** công thức có diễn đạt đúng yêu cầu ở các trường hợp biên không?
8. **Phủ định để kiểm tra ngược:** “điều gì cụ thể sẽ làm yêu cầu sai?” Nếu không diễn đạt được phản ví dụ, có thể công thức chưa rõ.

### Ví dụ chuyển ngữ từng bước

Yêu cầu: “Mỗi khóa học có ít nhất một bài bắt buộc mà mọi học viên đã đăng ký khóa ấy phải hoàn thành.”

Đặt:

- `Courses`: tập khóa học.
- `Lessons(c)`: tập bài thuộc khóa `c`.
- `Enrolled(c)`: tập học viên đăng ký khóa `c`.
- `Required(l)`: bài `l` là bắt buộc.
- `Completed(s,l)`: học viên `s` đã hoàn thành bài `l`.

Một cách biểu diễn là:

\[
\forall c\in Courses:\ 
\exists l\in Lessons(c):
\left(
Required(l)\land
\forall s\in Enrolled(c):\ Completed(s,l)
\right).
\]

Cách đọc: với mỗi `c`, tìm một bài `l` trong khóa đó; bài ấy phải bắt buộc và tất cả học viên đã đăng ký `c` đều hoàn thành bài đó. Bài được chọn **có thể khác nhau giữa các khóa**.

Nếu miền `Enrolled(c)` rỗng, phần “mọi học viên đã đăng ký đều hoàn thành” đúng hiển nhiên, nhưng vẫn **phải có một bài bắt buộc** để lượng từ \(\exists l\) đúng. Nếu nghiệp vụ đòi có ít nhất một học viên đăng ký, cần bổ sung điều kiện tồn tại học viên trong mỗi khóa.

## 18. Bài tập có gợi ý và đáp án

### Bài 1. Chọn miền xét

**Đề:** Cho \(P(x):x^2=9\). Xác định giá trị chân lý của \(\exists x\,P(x)\) trong ba miền:
- \(D_1=\mathbb Z\).
- \(D_2=\{0,1,2\}\).
- \(D_3=\{-3,0,4\}\).

**Lời giải:** Trong \(D_1\), đúng nhờ `x = 3` hoặc `x = −3`. Trong \(D_2\), sai vì không giá trị nào có bình phương bằng 9. Trong \(D_3\), đúng nhờ `x = −3`.

### Bài 2. Phát biểu phổ quát và phản ví dụ

**Đề:** Kiểm tra:

\[
\forall n\in\mathbb Z:\ n^2>n.
\]

**Lời giải:** Sai. Chọn `n = 0` thì `0 > 0` sai; chọn `n = 1` thì `1 > 1` cũng sai. Một trong hai phản ví dụ đã đủ.

### Bài 3. Dịch câu có hai lượng từ

**Đề:** Viết công thức cho hai câu:
- “Mỗi học viên thích ít nhất một ngôn ngữ lập trình.”
- “Có một ngôn ngữ lập trình được mọi học viên yêu thích.”

**Lời giải:** Nếu `Likes(s,l)` là “`s` thích `l`”, `S` là học viên và `L` là ngôn ngữ:

\[
\forall s\in S:\ \exists l\in L:\ Likes(s,l)
\]

và

\[
\exists l\in L:\ \forall s\in S:\ Likes(s,l).
\]

Hai công thức không tương đương.

### Bài 4. Phủ định chính xác

**Đề:** Phủ định mệnh đề “Mọi đơn hàng đều có ít nhất một sản phẩm”.

\[
\forall o\in Orders:\ \exists p\in Products:\ Contains(o,p).
\]

**Lời giải:**

\[
\exists o\in Orders:\ \forall p\in Products:\ \neg Contains(o,p).
\]

Đọc là “có ít nhất một đơn hàng không chứa bất kỳ sản phẩm nào”.

### Bài 5. Đúng một người

**Đề:** Viết phát biểu “Có đúng một học viên đạt điểm 10”.

**Lời giải:**

\[
\exists s\in Students:
\left(
Score(s)=10
\land
\forall t\in Students:
\bigl(Score(t)=10\Rightarrow t=s\bigr)
\right).
\]

Lưu ý phần sau loại trừ mọi học viên **khác** `s` cũng đạt 10.

### Bài 6. Tập rỗng

**Đề:** Cho `D = ∅`. Xác định giá trị:

\[
A=\forall x\in D:\ x>5,
\quad
B=\exists x\in D:\ x>5.
\]

**Lời giải:** `A` đúng; `B` sai. Đây là định nghĩa của lượng từ trên tập rỗng, không phụ thuộc vào điều kiện `x > 5`.

### Bài 7. Dịch logic sang Python

**Đề:** Viết điều kiện “có ít nhất một số âm và mọi phần tử đều khác 0”.

**Lời giải:**

~~~python
def thoa_dieu_kien(a: list[int]) -> bool:
    return any(x < 0 for x in a) and all(x != 0 for x in a)
~~~

Với mảng rỗng, hàm trả về `False` vì không có số âm; điều này phù hợp yêu cầu.

### Bài 8. Phát hiện công thức sai

**Đề:** Một người muốn biểu diễn “có học viên đang học và chưa nộp bài” bằng:

\[
\exists s:\ Enrolled(s)\Rightarrow\neg Submitted(s).
\]

Vì sao công thức có thể đúng mà không có học viên như yêu cầu?

**Lời giải:** Một đối tượng `s` không đăng ký khiến `Enrolled(s)` sai, dẫn tới kéo theo đúng bất kể trạng thái nộp bài. Công thức đúng phải dùng:

\[
\exists s:\ Enrolled(s)\land\neg Submitted(s).
\]

### Bài 9. Đánh giá hai thứ tự lượng từ

**Đề:** Trong miền số tự nhiên \(\mathbb N=\{0,1,2,\ldots\}\), xét:

\[
A:\forall x\in\mathbb N\ \exists y\in\mathbb N:\ y=x+1,
\]

\[
B:\exists y\in\mathbb N\ \forall x\in\mathbb N:\ y=x+1.
\]

**Lời giải:** `A` đúng: chọn `y = x+1` cho mỗi `x`. `B` sai: không thể có một `y` vừa bằng 1 khi `x=0`, vừa bằng 2 khi `x=1`.

### Bài 10. Phân tích điều kiện sau của thuật toán

**Đề:** Hàm trả về số lớn nhất của mảng số nguyên không rỗng. Điều kiện nào đủ chặt hơn?

\[
Q_1:\forall x\in a:\ result\ge x,
\]

hay

\[
Q_2:(result\in a)\land(\forall x\in a:\ result\ge x)?
\]

**Lời giải:** `Q₂` đúng và chặt hơn. `Q₁` chỉ nói `result` là **một cận trên**, có thể lớn hơn mọi phần tử nhưng không xuất hiện trong mảng; `Q₂` yêu cầu vừa là phần tử của mảng vừa không nhỏ hơn phần tử nào.

## 19. Bảng tóm lược ký hiệu và lỗi cần tránh

| Ký hiệu | Cách đọc | Điều kiện đúng |
| --- | --- | --- |
| \(P(x)\) | x thỏa tính chất P | Phụ thuộc x và miền diễn giải |
| \(\forall x\in D:P(x)\) | Với mọi x trong D, P(x) | Không có phần tử nào của D làm P sai |
| \(\exists x\in D:P(x)\) | Có ít nhất một x trong D thỏa P | Có một nhân chứng hợp lệ |
| \(\exists!x\in D:P(x)\) | Có đúng một x thỏa P | Tồn tại và duy nhất |
| \(\neg\forall x\,P(x)\) | Không phải mọi x thỏa P | Có một x làm P sai |
| \(\neg\exists x\,P(x)\) | Không có x nào thỏa P | Mọi x làm P sai |
| \(\forall x\exists y\,R(x,y)\) | Với mỗi x có thể chọn một y | y được phép phụ thuộc x |
| \(\exists y\forall x\,R(x,y)\) | Có một y dùng cho mọi x | Một y cố định thỏa tất cả |

Những điểm cần tự kiểm tra:

1. **Miền xét** có được ghi rõ và đầy đủ không?
2. Lượng từ **tồn tại** có thực sự yêu cầu một **nhân chứng thuộc miền** không?
3. Lượng từ **với mọi** có bị nhầm với một danh sách ví dụ đã kiểm tra không?
4. Với “mọi A đều B”, có dùng **kéo theo** nếu miền rộng hơn A không?
5. Với “có A là B”, có dùng **hội** để bắt buộc vừa là A vừa thỏa B không?
6. Với nhiều lượng từ, thứ tự và phạm vi biến có phản ánh ai được chọn trước không?
7. Trường hợp **tập rỗng**, **dữ liệu thiếu** và **dữ liệu đồng thời thay đổi** có ý nghĩa gì?
8. Khi phủ định, đã **đổi \(\forall\leftrightarrow\exists\)** và phủ định đúng phần bên trong chưa?
9. Khi chứng minh, đã dùng phần tử **bất kỳ** cho \(\forall\) và **nhân chứng** cho \(\exists\) chưa?
10. Khi chuyển sang mã hoặc SQL, mô hình thực thi có làm thay đổi giả định logic nào không?

Logic vị từ cung cấp một ngôn ngữ chính xác để diễn đạt những điều mà phần mềm phải tuân thủ. **Vị từ** nói đối tượng cần thỏa tính chất gì; **miền xét** nói đối tượng nào được tính; **lượng từ** nói tính chất ấy phải đúng với tất cả hay ít nhất một đối tượng. Khi sử dụng đúng ba thành phần này, người phát triển có thể biến yêu cầu ngôn ngữ tự nhiên thành đặc tả kiểm chứng được, thiết kế thuật toán và truy vấn dữ liệu ít mơ hồ hơn, đồng thời biết rõ cần tìm nhân chứng, phản ví dụ hay lập luận tổng quát để đánh giá tính đúng đắn.
