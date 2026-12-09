# Sự kiện (fact), quan hệ và quy tắc suy diễn

Trong **Declarative Programming (lập trình khai báo)**, lập trình logic mô tả tri thức bằng các sự kiện, quan hệ và quy tắc. Người viết khai báo điều gì đang đúng và điều kiện nào cho phép suy ra một kết luận; bộ suy luận (inference engine) tìm các kết luận phù hợp khi có truy vấn. Cách tiếp cận này khác với việc viết tuần tự từng bước để tự duyệt dữ liệu và cập nhật kết quả.

Ba khái niệm nền tảng có thể hiểu như sau:

- **Fact (sự kiện):** một mệnh đề cụ thể được cung cấp như dữ liệu, ví dụ “An là nhân viên” hoặc “An quản lý Bình”.
- **Relation (quan hệ):** cách tổ chức các sự kiện thành những mối liên hệ có tên và số lượng đối số xác định, ví dụ `employee(an)` hoặc `manages(an, binh)`.
- **Rule (quy tắc suy diễn):** mô tả điều kiện để một mệnh đề khác được xem là đúng, ví dụ “X là đồng nghiệp của Y nếu X và Y cùng làm trong một phòng ban”.

Khi kết hợp, facts cung cấp dữ liệu nền, relations biểu diễn cấu trúc dữ liệu và rules mô tả tri thức có thể suy ra từ dữ liệu đó. Truy vấn đặt ra mục tiêu cần kiểm tra hoặc tìm lời giải. Engine áp dụng các quy tắc suy luận để trả lời.

```mermaid
flowchart TD
    F[Facts: sự kiện đã biết] --> E[Inference engine]
    R[Rules: điều kiện suy diễn] --> E
    Q[Query: câu hỏi cần trả lời] --> E
    E --> D[Derived facts: sự kiện suy ra]
    E --> A[Answers: kết quả truy vấn]
```

## 1. Fact: mô tả điều đã biết

Một **fact** là một mệnh đề cụ thể, thường không chứa biến chưa được gán. Trong Prolog, fact được viết như một mệnh đề kết thúc bằng dấu chấm:

```prolog
employee(an).
employee(binh).
employee(chi).

works_in(an, engineering).
works_in(binh, engineering).
works_in(chi, finance).
```

Các fact trên biểu diễn ba người là nhân viên và phòng ban của từng người. Mỗi fact là một khẳng định về dữ liệu. `employee(an)` nói rằng quan hệ `employee` đúng với đối số `an`; `works_in(an, engineering)` nói rằng An làm trong phòng kỹ thuật.

Fact thường được gọi là dữ liệu nền (base facts) hoặc dữ liệu được khẳng định (asserted facts). Chúng có thể đến từ tệp dữ liệu, cơ sở dữ liệu, sự kiện của ứng dụng hoặc được nhập trực tiếp trong chương trình. Trong một hệ thống thực tế, cần xác định nguồn gốc, thời điểm và quyền cập nhật facts để biết chúng còn đáng tin cậy hay không.

### Fact không phải là quy tắc

`employee(an).` khẳng định một sự kiện cụ thể. Trong khi đó, một rule có thể mô tả cách suy ra `colleague(an, binh)` từ các fact về phòng ban. Fact là dữ liệu đầu vào của suy luận; rule là tri thức chỉ ra mối liên hệ giữa dữ liệu và kết luận.

Fact có thể được thêm, sửa hoặc xóa khi thế giới thực thay đổi. Nếu Bình chuyển phòng ban, fact `works_in(binh, engineering)` cần được cập nhật phù hợp. Nếu dữ liệu cũ vẫn tồn tại, engine có thể suy ra kết luận không còn đúng. Vì vậy, chất lượng của kết quả phụ thuộc cả độ chính xác và độ mới của facts.

## 2. Relation: biểu diễn mối liên hệ giữa các đối tượng

Một **relation (quan hệ)** là một vị từ (predicate) có tên và một số lượng đối số xác định. Số lượng đối số được gọi là **arity**. Ví dụ:

| Biểu thức | Ý nghĩa | Arity |
|---|---|---:|
| `employee(an)` | An là nhân viên | 1 |
| `works_in(an, engineering)` | An làm ở phòng kỹ thuật | 2 |
| `reports_to(binh, an)` | Bình báo cáo cho An | 2 |
| `meeting(room_a, monday, 9)` | Cuộc họp ở phòng A vào thứ Hai lúc 9 giờ | 3 |

Tên relation và vị trí các đối số cùng xác định ý nghĩa của fact. Chẳng hạn, `reports_to(binh, an)` khác với `reports_to(an, binh)` nếu quy ước đối số thứ nhất là người báo cáo và đối số thứ hai là quản lý.

Trong Prolog, tên predicate thường bắt đầu bằng chữ thường; hằng (atom) như `an`, `engineering` cũng viết chữ thường. Biến bắt đầu bằng chữ hoa hoặc dấu gạch dưới, chẳng hạn `Person`, `Department`, `_Value`.

```prolog
works_in(an, engineering).
works_in(binh, engineering).
works_in(chi, finance).
```

Ba fact trên cùng thuộc relation `works_in/2`, nghĩa là predicate tên `works_in` có hai đối số. Có thể hình dung chúng như các bộ dữ liệu (tuples) trong một bảng quan hệ, nhưng trong logic, quan hệ còn là đối tượng để suy luận và kết hợp với các rule.

### Quan hệ một ngôi, hai ngôi và nhiều ngôi

- Quan hệ một ngôi mô tả thuộc tính của một đối tượng: `student(lan)`.
- Quan hệ hai ngôi mô tả liên hệ giữa hai đối tượng: `enrolled_in(lan, databases)`.
- Quan hệ nhiều ngôi mô tả một sự kiện có nhiều thành phần: `teaches(mai, databases, semester_1)`.

Có thể tách một relation nhiều ngôi thành nhiều relation nhỏ nếu điều đó làm rõ mô hình, nhưng cần giữ đủ thông tin để không làm mất ý nghĩa của sự kiện. Ngược lại, gom nhiều thông tin không liên quan vào một predicate quá rộng khiến rule khó đọc và dễ sai.

## 3. Rule: mô tả điều kiện để suy ra sự kiện mới

Một **rule (quy tắc)** mô tả rằng một kết luận đúng khi các điều kiện trong phần thân của rule đều được thỏa mãn. Trong Prolog, rule có dạng:

```prolog
head :- body.
```

Có thể đọc `:-` là “nếu”. Phần bên trái là **head** (đầu quy tắc, kết luận); phần bên phải là **body** (thân quy tắc, điều kiện). Các mục tiêu trong body được phân cách bằng dấu phẩy, thể hiện phép hội logic (AND): tất cả điều kiện phải đúng.

Ví dụ, hai người là đồng nghiệp nếu họ làm cùng phòng ban và là hai người khác nhau:

```prolog
colleague(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    X \= Y.
```

Rule nói rằng `colleague(X, Y)` đúng nếu tồn tại một `Department` sao cho cả `X` và `Y` cùng làm ở phòng ban đó, đồng thời `X` và `Y` không hợp nhất được tại thời điểm kiểm tra. Trong rule này, hai mục tiêu `works_in` đứng trước sẽ lấy các giá trị cụ thể từ facts, nên `X \= Y` kiểm tra hai người đã được ràng buộc. Với facts đã khai báo, engine có thể suy ra `colleague(an, binh)` và `colleague(binh, an)`.

Trong Prolog, `\=/2` là phép **non-unifiability tại thời điểm gọi**, không phải ràng buộc khác nhau được trì hoãn. Nếu gọi `X \= Y` khi cả hai còn là biến tự do, mục tiêu thất bại vì chúng vẫn có thể hợp nhất. Khi cần ràng buộc hai term phải khác nhau và để điều kiện đó được kiểm tra khi các biến được ràng buộc về sau, có thể dùng `dif(X, Y)` nếu implementation hỗ trợ.

Các kết luận được suy ra từ rules và facts thường gọi là **derived facts** (sự kiện suy diễn). Chúng không nhất thiết phải được lưu thành các dòng dữ liệu mới; engine có thể tính chúng khi truy vấn.

### Một rule có thể có nhiều điều kiện

```prolog
eligible_for_bonus(Person) :-
    employee(Person),
    completed_training(Person),
    performance_score(Person, Score),
    Score >= 80.
```

Một người đủ điều kiện thưởng nếu là nhân viên, đã hoàn thành khóa đào tạo và có điểm đánh giá ít nhất 80. Rule này kết hợp dữ liệu từ nhiều relations. Nếu một điều kiện không được chứng minh, engine không thể chứng minh head bằng rule đó.

### Nhiều rule có thể suy ra cùng một relation

Trong Prolog, một predicate có thể có nhiều clause (mệnh đề). Ví dụ, một người có thể được xem là người liên quan trực tiếp nếu là quản lý hoặc là thành viên cùng nhóm:

```prolog
related(Person, Other) :- manages(Person, Other).
related(Person, Other) :- member_of(Person, Team), member_of(Other, Team), Person \= Other.
```

Mỗi clause là một cách khác nhau để chứng minh `related/2`. Khi truy vấn, engine thử các clause theo cơ chế thực thi của ngôn ngữ và có thể tìm nhiều lời giải.

## 4. Biến và truy vấn: đặt câu hỏi về dữ liệu

Một truy vấn (query) là mục tiêu mà chương trình yêu cầu engine kiểm tra hoặc tìm giá trị phù hợp. Trong Prolog, truy vấn thường bắt đầu bằng `?-`:

```prolog
?- employee(an).
```

Nếu fact `employee(an).` tồn tại, truy vấn thành công. Nếu không có fact hoặc rule nào chứng minh được mục tiêu, truy vấn thất bại theo cơ chế suy luận của hệ thống.

Biến cho phép đặt câu hỏi tổng quát:

```prolog
?- works_in(Person, engineering).
```

Engine có thể trả lời:

```text
Person = an ;
Person = binh.
```

Ký hiệu `;` trong giao diện tương tác Prolog thường yêu cầu tìm lời giải tiếp theo. Một truy vấn có thể có không lời giải, một lời giải hoặc nhiều lời giải.

### Biến là đại diện cho giá trị chưa biết

Trong rule:

```prolog
manages(Manager, Employee) :-
    reports_to(Employee, Manager).
```

`Manager` và `Employee` là biến. Rule không khẳng định một người cụ thể quản lý một người cụ thể; nó mô tả quan hệ tổng quát giữa hai đối tượng dựa trên dữ liệu `reports_to/2`.

Truy vấn:

```prolog
?- manages(an, Who).
```

đặt câu hỏi “An quản lý những ai?”. Engine tìm các giá trị `Who` sao cho mục tiêu có thể được chứng minh.

Biến bắt đầu bằng `_` là biến ẩn danh (anonymous variable) nếu chỉ dùng `_`, hoặc là biến có tên bắt đầu bằng `_` nếu cần tham chiếu nhiều lần. Mỗi lần xuất hiện riêng của `_` đại diện cho một giá trị không cần quan tâm. Ví dụ:

```prolog
?- reports_to(Employee, _).
```

Truy vấn chỉ hỏi có nhân viên nào có người quản lý hay không; nó không cần lấy giá trị người quản lý.

## 5. Unification: ghép các biểu thức để tìm giá trị phù hợp

**Unification (hợp nhất)** là cơ chế tìm một phép thay thế biến sao cho hai term trở nên giống nhau. Đây là thao tác nền tảng để Prolog khớp truy vấn với facts và rules.

Ví dụ, mục tiêu `works_in(Person, engineering)` có thể hợp nhất với fact `works_in(an, engineering)` bằng phép thay thế:

```text
Person = an
```

Đối số thứ hai đã giống nhau (`engineering`), nên không cần thay thế. Nếu truy vấn là `works_in(Person, finance)`, fact của An không khớp ở đối số thứ hai; fact của Chi có thể khớp và tạo `Person = chi`.

Unification không phải là phép gán biến theo kiểu mệnh lệnh. Nó tìm một phép thay thế thỏa cấu trúc của hai term. Ví dụ:

```text
pair(X, 2)  và  pair(an, Y)
```

có thể hợp nhất với `X = an` và `Y = 2`. Nhưng `pair(X, X)` không thể hợp nhất với `pair(an, binh)` nếu `an` và `binh` là hai atom khác nhau.

Trong Prolog chuẩn, unification có thể áp dụng **occurs check** để ngăn một biến bị ràng buộc thành cấu trúc chứa chính nó. Nhiều implementation Prolog mặc định không thực hiện occurs check trong phép hợp nhất thông thường vì lý do hiệu năng; điều này có thể tạo các term vòng (rational trees). Khi cần mô hình dữ liệu hữu hạn nghiêm ngặt, hãy hiểu rõ hành vi của implementation hoặc dùng phép hợp nhất có occurs check.

## 6. Suy diễn từ facts và rules

Engine có thể kết hợp facts và rules để chứng minh mục tiêu. Ví dụ, xét quan hệ tổ tiên:

```prolog
parent(mai, lan).
parent(lan, minh).
parent(minh, nam).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

Hai rules định nghĩa `ancestor/2`:

- Trường hợp cơ sở: X là tổ tiên của Y nếu X là cha/mẹ trực tiếp của Y.
- Trường hợp đệ quy: X là tổ tiên của Y nếu X là cha/mẹ của Z và Z là tổ tiên của Y.

Truy vấn:

```prolog
?- ancestor(mai, nam).
```

có thể thành công qua chuỗi suy diễn: Mai là cha/mẹ của Lan; Lan là cha/mẹ của Minh; Minh là cha/mẹ của Nam. Quan hệ tổ tiên được suy ra qua nhiều bước dù không có fact `ancestor(mai, nam)` được khai báo trực tiếp.

### Suy diễn tiến (forward chaining)

Suy diễn tiến bắt đầu từ facts đã biết, áp dụng rules để tạo ra các facts mới, rồi tiếp tục cho đến khi không còn kết luận mới hoặc đạt điều kiện dừng. Cách này hữu ích khi cần tính trước nhiều kết luận, duy trì tập tri thức hoặc phản ứng với dữ liệu mới.

Ví dụ:

1. Có fact `parent(mai, lan)`.
2. Rule cơ sở suy ra `ancestor(mai, lan)`.
3. Có fact `parent(lan, minh)` và `ancestor(mai, lan)`.
4. Rule đệ quy suy ra `ancestor(mai, minh)`.

Trong cơ sở dữ liệu suy diễn, facts ban đầu thường được gọi là **EDB (Extensional Database)**, còn các quan hệ được định nghĩa bởi rules là **IDB (Intensional Database)**.

### Suy diễn lùi (backward chaining)

Suy diễn lùi bắt đầu từ câu hỏi cần chứng minh, sau đó tìm rule có head phù hợp và biến mục tiêu thành các mục tiêu con. Prolog thường dùng cơ chế suy diễn lùi kết hợp phân giải SLD (Selective Linear Definite clause resolution).

Với truy vấn `ancestor(mai, nam)`, engine thử rule phù hợp. Nếu dùng rule đệ quy, mục tiêu được chia thành `parent(mai, Z)` và `ancestor(Z, nam)`. Engine tìm giá trị `Z` từ facts, rồi tiếp tục chứng minh mục tiêu còn lại.

| Đặc điểm | Suy diễn tiến | Suy diễn lùi |
|---|---|---|
| Bắt đầu từ | Facts đã biết | Truy vấn/mục tiêu |
| Hướng xử lý | Facts → kết luận mới | Mục tiêu → các điều kiện cần chứng minh |
| Hữu ích khi | Cần tính hoặc duy trì nhiều kết luận | Cần trả lời một nhóm câu hỏi cụ thể |
| Rủi ro chính | Có thể tạo nhiều kết luận không cần dùng | Có thể lặp sâu hoặc đi vào nhánh tìm kiếm không kết thúc |

Hai cách suy diễn có thể cùng mô tả một hệ rules nhưng tạo ra chiến lược thực thi khác nhau. Lựa chọn phụ thuộc số lượng truy vấn, kích thước dữ liệu, khả năng lập chỉ mục và yêu cầu cập nhật.

## 7. Đệ quy trong rules

Đệ quy cho phép định nghĩa quan hệ có độ dài hoặc chiều sâu không cố định. Ví dụ, tìm đường đi trong đồ thị:

```prolog
edge(a, b).
edge(b, c).
edge(c, d).
edge(a, e).

reachable(X, Y) :- edge(X, Y).
reachable(X, Y) :- edge(X, Z), reachable(Z, Y).
```

Rule thứ nhất mô tả đường đi trực tiếp. Rule thứ hai mô tả đường đi qua một nút trung gian. Truy vấn `reachable(a, d)` có thể thành công qua `a -> b -> c -> d`.

Đệ quy cần có trường hợp cơ sở để tạo điểm dừng về mặt logic. Nhưng có trường hợp cơ sở không bảo đảm mọi truy vấn đều kết thúc: đồ thị có chu trình, thứ tự rule và chiến lược tìm kiếm có thể khiến engine đi vào một nhánh vô hạn. Prolog truyền thống thường tìm kiếm theo chiều sâu; một rule đệ quy đặt sai thứ tự có thể gây lặp vô hạn trước khi tìm thấy lời giải ở nhánh khác.

Trong Datalog hoặc engine có đánh giá theo tập hợp và xử lý fixed point, đệ quy thường được thực hiện bằng cách lặp áp dụng rules đến khi không phát sinh facts mới. Với miền dữ liệu hữu hạn và các rule Datalog phù hợp, quá trình này có thể kết thúc sau hữu hạn vòng lặp.

## 8. Phân biệt fact, relation và rule qua ví dụ quản lý học tập

Giả sử hệ thống cần trả lời câu hỏi sinh viên nào đủ điều kiện tham gia kỳ thi cuối kỳ. Dữ liệu ban đầu:

```prolog
student(an).
student(binh).
student(chi).

enrolled(an, declarative_programming).
enrolled(binh, declarative_programming).
enrolled(chi, declarative_programming).

attendance(an, declarative_programming, 0.92).
attendance(binh, declarative_programming, 0.68).
attendance(chi, declarative_programming, 0.85).

completed_assignments(an, declarative_programming, 8).
completed_assignments(binh, declarative_programming, 9).
completed_assignments(chi, declarative_programming, 7).
```

Các facts mô tả sinh viên, đăng ký môn học, tỷ lệ tham dự và số bài tập đã hoàn thành. Các relation có arity khác nhau: `student/1`, `enrolled/2`, `attendance/3`, `completed_assignments/3`.

Rule xác định điều kiện đủ tư cách:

```prolog
eligible_for_exam(Student, Course) :-
    student(Student),
    enrolled(Student, Course),
    attendance(Student, Course, Rate),
    Rate >= 0.80,
    completed_assignments(Student, Course, Count),
    Count >= 7.
```

Truy vấn:

```prolog
?- eligible_for_exam(Student, declarative_programming).
```

Engine có thể suy ra An và Chi đủ điều kiện. Bình có tỷ lệ tham dự dưới 80%, nên không thỏa rule dù đã hoàn thành nhiều bài tập.

Điểm quan trọng là ngưỡng 80% và số bài tập tối thiểu 7 nằm trong rule. Nếu chính sách thay đổi, cần cập nhật rule hoặc tham số chính sách có liên quan; không phải sửa từng fact của sinh viên. Facts mô tả dữ liệu cụ thể, còn rule mô tả chính sách áp dụng lên dữ liệu.

## 9. Quan hệ logic và bảng SQL

Fact có thể được hình dung như một dòng trong bảng, relation giống bảng có tên và arity giống số cột. Ví dụ:

```sql
CREATE TABLE works_in (
    person TEXT,
    department TEXT
);

INSERT INTO works_in VALUES
    ('an', 'engineering'),
    ('binh', 'engineering'),
    ('chi', 'finance');
```

Truy vấn SQL:

```sql
SELECT a.person, b.person
FROM works_in AS a
JOIN works_in AS b
  ON a.department = b.department
WHERE a.person <> b.person;
```

có thể tạo các cặp đồng nghiệp theo cùng phòng ban. Rule logic:

```prolog
colleague(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    X \= Y.
```

diễn đạt quan hệ tương tự. Tuy nhiên, SQL thường truy vấn các hàng hiện có theo ngữ nghĩa đa tập; lập trình logic tập trung vào việc chứng minh mệnh đề và tìm phép thay thế cho biến. Một số hệ logic coi các facts như tập hợp, còn một số engine có quy tắc riêng về trùng lặp và thứ tự lời giải.

## 10. Quy tắc phủ định và giả định thế giới đóng

Trong cơ sở dữ liệu và hệ logic, cần phân biệt “không biết là đúng” với “biết là sai”. Một hệ logic có thể dùng **closed-world assumption (giả định thế giới đóng)**: nếu một fact không thể được chứng minh từ dữ liệu và rules hiện có, hệ thống xem mục tiêu đó là sai trong phạm vi mô hình.

Prolog thường cung cấp `\+ Goal` với ý nghĩa **negation as failure** (phủ định theo thất bại): mục tiêu `Goal` không chứng minh được thì `\+ Goal` thành công. Điều này không phải lúc nào cũng tương đương với phủ định logic cổ điển.

Đặc biệt, nên gọi `\+ Goal` khi các biến trong `Goal` đã được ràng buộc đủ để phép kiểm tra có ý nghĩa. Nếu truy vấn phủ định còn biến tự do, kết quả có thể phản ánh thứ tự thực thi và trạng thái tìm kiếm hơn là câu “không tồn tại đối tượng nào” mà người viết dự định diễn đạt. Trong Datalog, điều kiện an toàn và phân tầng của phủ định giúp xác định miền dữ liệu và ý nghĩa của phép phủ định rõ hơn.

Ví dụ:

```prolog
has_access(User) :- active_user(User), \+ suspended(User).
```

Rule cho rằng người dùng đang hoạt động có quyền truy cập nếu không chứng minh được họ bị đình chỉ. Nếu dữ liệu đình chỉ chưa được đồng bộ, kết luận có thể sai so với thế giới thực. Vì thế, với quyết định nhạy cảm như phân quyền, cần bảo đảm dữ liệu đầy đủ, có nguồn tin cậy và hiểu rõ giả định phủ định của engine.

Trong Datalog, phủ định thường được giới hạn bằng điều kiện an toàn và phân tầng (stratified negation) để tránh các định nghĩa phủ định vòng gây ngữ nghĩa mơ hồ. Không nên đưa phủ định vào rule mà không hiểu hệ thống xử lý thiếu dữ liệu và phụ thuộc vòng như thế nào.

## 11. Quy tắc an toàn và phạm vi biến

Trong các hệ rule trên cơ sở dữ liệu như Datalog, một rule thường cần **range-restricted/safe**: biến xuất hiện trong head hoặc trong điều kiện phủ định phải được ràng buộc bởi các quan hệ dương ở body. Điều này giúp engine chỉ xét miền giá trị hữu hạn từ dữ liệu đã biết, thay vì tạo ra vô số giá trị không có cơ sở.

Ví dụ:

```prolog
eligible(Person) :-
    student(Person),
    completed_training(Person).
```

`Person` xuất hiện trong các quan hệ dữ liệu dương nên được giới hạn bởi các sinh viên đã biết. Một rule có biến tự do không được ràng buộc có thể không an toàn hoặc không có ý nghĩa thực thi trong một số hệ Datalog.

Trong Prolog tổng quát, biến tự do có thể được dùng theo nhiều cách, nhưng vẫn cần kiểm soát miền giá trị và hành vi tìm kiếm. Một rule quá tổng quát có thể sinh ra rất nhiều lời giải hoặc không kết thúc.

## 12. Tính đúng đắn, dữ liệu mới và tác dụng phụ

Rules thường được xem là mô tả quan hệ logic giữa dữ liệu và kết luận. Khi facts thay đổi, tập kết luận có thể thay đổi theo. Một số engine tính lại toàn bộ; một số engine hỗ trợ incremental maintenance để cập nhật những kết luận bị ảnh hưởng.

Ví dụ, nếu Bình chuyển sang phòng tài chính, cập nhật fact `works_in(binh, engineering)` thành `works_in(binh, finance)` sẽ làm thay đổi kết luận `colleague/2`. Hệ thống cần loại bỏ kết luận cũ và tính các kết luận mới phù hợp với dữ liệu hiện tại.

Bản thân việc suy luận có thể thuần túy, nhưng ứng dụng xung quanh vẫn có tác dụng phụ: ghi kết quả vào cơ sở dữ liệu, gửi thông báo, cập nhật quyền truy cập hoặc kích hoạt workflow. Nên tách bước tính kết luận khỏi hành động thực thi để có thể kiểm tra, giải thích và kiểm soát hành vi.

Khi rules phụ thuộc thời gian, dữ liệu bên ngoài hoặc dịch vụ từ xa, kết quả còn phụ thuộc thời điểm và trạng thái của các nguồn đó. Cần xác định snapshot dữ liệu, thời hạn hiệu lực và chính sách khi nguồn dữ liệu không sẵn sàng.

## 13. Cách kiểm thử facts, relations và rules

Kiểm thử một hệ logic nên bao gồm cả dữ liệu nền, từng quan hệ và các đường suy diễn:

1. **Kiểm tra facts:** xác nhận dữ liệu đúng, không thiếu, không trùng ngoài dự kiến và có nguồn gốc rõ ràng.
2. **Kiểm tra arity và vị trí đối số:** bảo đảm các predicate được dùng nhất quán; đảo vị trí hai đối số có thể làm thay đổi ý nghĩa.
3. **Kiểm tra rule cơ sở:** dùng một bộ facts nhỏ để xác nhận từng điều kiện và kết luận.
4. **Kiểm tra rule kết hợp:** xác nhận kết luận chỉ được suy ra khi tất cả điều kiện cần thiết đều thỏa.
5. **Kiểm tra nhiều lời giải:** xác nhận engine tìm đủ các giá trị phù hợp khi truy vấn yêu cầu nhiều kết quả.
6. **Kiểm tra phủ định:** thử trường hợp fact có mặt, không có mặt và dữ liệu chưa đồng bộ để hiểu closed-world assumption.
7. **Kiểm tra đệ quy:** thử đường đi ngắn, đường đi dài, nút cô lập và chu trình để phát hiện lặp vô hạn hoặc thiếu kết luận.
8. **Kiểm tra khi dữ liệu thay đổi:** thêm, sửa, xóa fact rồi xác nhận các kết luận phụ thuộc được cập nhật đúng.
9. **Đánh giá hiệu năng:** đo số fact được xét, số rule được kích hoạt, số lời giải và thời gian suy luận trên dữ liệu đại diện.

Với hệ thống cần giải thích kết quả, nên lưu dấu vết suy luận hoặc thông tin provenance: kết luận nào được suy ra từ facts và rules nào. Điều này giúp người vận hành tìm nguyên nhân khi một quyết định không như mong đợi.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Fact và rule là một | Fact khẳng định dữ liệu cụ thể; rule mô tả điều kiện suy ra mệnh đề khác. |
| Relation chỉ là tên bảng | Relation là vị từ có tên, arity và ngữ nghĩa; nó có thể được định nghĩa bằng facts hoặc rules. |
| Rule là một hàm được gọi tuần tự | Rule mô tả điều kiện logic; engine quyết định cách tìm lời giải và thứ tự áp dụng. |
| Mọi truy vấn chỉ có một kết quả | Truy vấn có thể thất bại, có một lời giải hoặc nhiều lời giải. |
| Biến trong rule là biến có thể gán tùy ý | Biến được ràng buộc qua unification và các mục tiêu trong body. |
| Không tìm thấy fact nghĩa là ngoài đời sự kiện chắc chắn sai | Điều đó phụ thuộc giả định thế giới đóng, độ đầy đủ và độ mới của dữ liệu. |
| Đệ quy luôn kết thúc khi có rule cơ sở | Chu trình và chiến lược tìm kiếm có thể khiến một nhánh không kết thúc. |
| Kết luận suy ra luôn tự cập nhật khi fact đổi | Chỉ engine có cơ chế cập nhật hoặc tính lại mới bảo đảm duy trì kết luận. |

## 15. Câu hỏi tự kiểm tra

Cho các facts:

```prolog
parent(mai, lan).
parent(lan, minh).
parent(minh, nam).
parent(hoa, binh).
```

Hãy định nghĩa rules để:

- Suy ra quan hệ `ancestor/2` cho cả cha/mẹ trực tiếp và tổ tiên nhiều thế hệ.
- Trả lời câu hỏi “Mai là tổ tiên của những ai?”.
- Trả lời câu hỏi “Ai là tổ tiên của Nam?”.
- Phân biệt dữ liệu được khai báo trực tiếp với quan hệ được suy ra.

Sau đó suy nghĩ thêm:

- Nếu thêm fact `parent(nam, mai)`, đồ thị quan hệ có chu trình; điều gì có thể xảy ra khi engine tìm kiếm đệ quy?
- Nếu một fact bị xóa, những kết luận nào cần được tính lại?
- Nếu truy vấn dùng phủ định để tìm người “không bị đình chỉ”, dữ liệu thiếu có thể ảnh hưởng kết quả ra sao?
- Khi cần trả lời một truy vấn cụ thể, suy diễn lùi có lợi thế gì so với việc sinh mọi kết luận bằng suy diễn tiến?

Khi phân biệt được facts là dữ liệu đã biết, relations là cấu trúc mối liên hệ và rules là điều kiện suy diễn, ta có thể mô tả tri thức một cách khai báo. Engine sẽ kết hợp các thành phần đó để trả lời câu hỏi, tìm lời giải và tạo ra những kết luận có căn cứ từ dữ liệu.
