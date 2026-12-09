# Khai báo điều kiện đúng bằng mệnh đề và biến logic

Lập trình logic biểu đạt tri thức bằng các mệnh đề, quan hệ và quy tắc. Người viết nêu những sự kiện đã biết, mô tả điều kiện để suy ra sự kiện mới, rồi đặt câu hỏi. Bộ máy suy diễn tìm các phép gán biến và kết luận làm cho câu hỏi đúng theo tập tri thức đã khai báo.

Thay vì viết tuần tự từng bước để tìm một người có quyền truy cập, ta có thể mô tả quan hệ thành viên, quan hệ quản lý và quy tắc kế thừa quyền. Engine suy luận xem một người có thỏa điều kiện hay không. Cách tiếp cận này hữu ích khi bài toán xoay quanh quan hệ, điều kiện, phụ thuộc và kết luận có thể suy ra.

Bài viết xây dựng nền tảng từ mệnh đề và giá trị đúng/sai đến predicate, biến, lượng từ, mệnh đề Horn, facts, rules và query. Các ví dụ dùng cú pháp gần Datalog/Prolog để minh họa ý tưởng; cú pháp thực tế và một số quy tắc ngữ nghĩa có thể khác giữa các engine.

## 1. Từ phát biểu đến mệnh đề logic

Một **mệnh đề logic (proposition)** là một phát biểu có thể xác định giá trị chân lý: đúng hoặc sai trong một cách diễn giải cụ thể.

Ví dụ:

- “Đơn hàng 5001 đã thanh toán” có thể đúng hoặc sai theo dữ liệu hiện có.
- “Số lượng trong đơn hàng lớn hơn 0” có thể kiểm tra được.
- “An là nhân viên của phòng Engineering” có thể đúng hoặc sai theo quan hệ nhân sự.

Ngược lại, câu hỏi “Đơn hàng nào đã thanh toán?” chưa phải một mệnh đề hoàn chỉnh vì chưa xác định đơn hàng cụ thể. Ta cần một biến hoặc một giá trị cụ thể để biểu đạt điều kiện tổng quát.

### 1.1. Mệnh đề nguyên tử và mệnh đề phức hợp

**Mệnh đề nguyên tử (atomic proposition)** là phát biểu đơn giản, không được phân tích thêm bằng các liên từ logic trong mô hình đang xét.

Ví dụ:

~~~text
paid(order_5001)
active(employee_an)
member(employee_an, engineering)
~~~

**Mệnh đề phức hợp (compound proposition)** được tạo bằng cách kết hợp các mệnh đề khác qua các phép logic:

- AND (hội): cả hai điều kiện đều đúng.
- OR (tuyển): ít nhất một điều kiện đúng.
- NOT (phủ định): điều kiện không đúng.
- IMPLIES (kéo theo): nếu điều kiện trước đúng thì điều kiện sau phải đúng.

Ví dụ:

~~~text
paid(order_5001) AND amount(order_5001) > 1000000
~~~

Phát biểu này đúng khi đơn hàng 5001 đã thanh toán và số tiền của nó lớn hơn một triệu.

### 1.2. Các phép nối logic

| Ký hiệu | Tên | Ý nghĩa | Ví dụ |
|---|---|---|---|
| ¬P | NOT P | P không đúng | Đơn hàng chưa thanh toán |
| P ∧ Q | P AND Q | P và Q đều đúng | Đã thanh toán và đủ giá trị |
| P ∨ Q | P OR Q | P hoặc Q đúng, có thể cả hai | Khách VIP hoặc có mã ưu đãi |
| P → Q | P IMPLIES Q | P đúng thì Q phải đúng | Có quyền quản lý kéo theo quyền xem báo cáo |
| P ↔ Q | P IFF Q | P và Q có cùng giá trị chân lý | Hai điều kiện tương đương |

Với AND và OR, cần chú ý ý nghĩa logic khác với cách ngôn ngữ lập trình có thể đánh giá biểu thức. Trong logic cổ điển, các phép nối được xác định bằng bảng chân trị; một engine có thể dùng chiến lược đánh giá khác nhau nhưng phải tôn trọng ngữ nghĩa mà nó công bố.

Ví dụ bảng chân trị:

| P | Q | P AND Q | P OR Q | P → Q |
|---|---|---|---|---|
| Đúng | Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Đúng | Sai |
| Sai | Đúng | Sai | Đúng | Đúng |
| Sai | Sai | Sai | Sai | Đúng |

Kéo theo P → Q chỉ sai trong trường hợp P đúng và Q sai. Khi P sai, mệnh đề kéo theo được xem là đúng trong logic cổ điển. Đây là quy ước logic, không có nghĩa rằng P sai đã “gây ra” Q.

## 2. Predicate: mô tả quan hệ có tham số

Mệnh đề nguyên tử thường cần nói về một đối tượng hoặc nhiều đối tượng. **Predicate (vị từ/quan hệ)** là biểu thức nhận các đối số và biểu đạt một thuộc tính hoặc quan hệ.

Ví dụ:

~~~text
paid(order_5001)
employee(an)
works_in(an, engineering)
manages(minh, an)
~~~

Trong đó:

- paid là predicate một đối số, biểu đạt trạng thái thanh toán của đơn.
- employee là predicate một đối số, biểu đạt một người là nhân viên.
- works_in là predicate hai đối số, biểu đạt quan hệ nhân viên và phòng ban.
- manages là predicate hai đối số, biểu đạt quan hệ quản lý.

Số đối số của predicate được gọi là **arity**. Ví dụ, works_in/2 có arity bằng 2; employee/1 có arity bằng 1. Cùng một tên có thể được dùng cho các arity khác nhau ở một số ngôn ngữ logic, nhưng trong mô hình dữ liệu nên quy định rõ để tránh nhập nhằng.

### 2.1. Predicate khác với tên hàm thông thường

Trong lập trình thủ tục, ta thường gọi hàm và nhận về một giá trị. Trong lập trình logic, predicate biểu đạt quan hệ có thể đúng với một số tổ hợp đối số.

Ví dụ:

~~~prolog
parent(mai, an).
parent(an, binh).
~~~

Hai mệnh đề cho biết Mai là cha/mẹ của An và An là cha/mẹ của Bình. Ta có thể hỏi:

~~~prolog
?- parent(mai, Who).
~~~

Engine tìm các giá trị Who sao cho parent(mai, Who) đúng. Kết quả là một phép gán biến, chẳng hạn Who = an.

Vì predicate mô tả quan hệ, biến có thể xuất hiện ở nhiều vị trí và được ràng buộc đồng thời. Điều này tạo nền tảng cho matching và unification.

## 3. Hằng, biến và cấu trúc biểu thức

Một biểu thức logic thường có các thành phần:

- **Hằng (constant):** tên một đối tượng hoặc giá trị cụ thể, ví dụ an, engineering, 5001.
- **Biến (variable):** đại diện cho giá trị chưa biết, ví dụ X, Employee, OrderId.
- **Predicate:** tên quan hệ cùng các đối số, ví dụ works_in(X, engineering).
- **Term:** một hằng, biến hoặc cấu trúc được dùng làm đối số.

Trong cú pháp Prolog/Datalog phổ biến, biến thường bắt đầu bằng chữ hoa hoặc dấu gạch dưới; hằng dạng atom thường bắt đầu bằng chữ thường. Quy tắc này phụ thuộc ngôn ngữ cụ thể. Một số DSL dùng ký hiệu hoặc quy ước khác.

Ví dụ:

~~~prolog
employee(an).
employee(binh).
works_in(an, engineering).

works_in(Employee, engineering).
~~~

Trong ba dòng đầu, an, binh, engineering là các hằng. Ở dòng cuối, Employee là biến. Biểu thức cuối là một mẫu quan hệ: nó có thể khớp với các facts works_in có đối số thứ hai là engineering.

### 3.1. Một biến có thể xuất hiện nhiều lần

Xét query:

~~~prolog
works_with(X, X).
~~~

Biến X xuất hiện ở cả hai vị trí. Query này yêu cầu hai đối số của quan hệ phải là cùng một giá trị. Nó khác với:

~~~prolog
works_with(X, Y).
~~~

Ở biểu thức thứ hai, X và Y có thể nhận các giá trị khác nhau. Việc lặp lại cùng một biến biểu đạt điều kiện bằng nhau giữa các vị trí.

### 3.2. Biến ẩn danh

Trong Prolog và nhiều cú pháp logic, dấu gạch dưới thường là biến ẩn danh: engine cần một giá trị ở vị trí đó nhưng người viết không cần dùng lại giá trị.

Ví dụ:

~~~prolog
has_any_order(Customer) :-
    order(_, Customer, _).
~~~

Quy tắc chỉ cần biết có ít nhất một order gắn với Customer; mã đơn và số tiền không được dùng ở phần còn lại. Mỗi lần xuất hiện dấu gạch dưới thường là một biến ẩn danh mới, không phải một tên biến dùng chung. Nếu cần buộc hai vị trí cùng giá trị, hãy dùng một tên biến tường minh.

## 4. Facts: khai báo những điều đã biết

**Fact (sự kiện)** là mệnh đề nguyên tử được đưa trực tiếp vào cơ sở tri thức. Fact không cần điều kiện suy ra từ fact khác.

Ví dụ:

~~~prolog
employee(an).
employee(binh).
employee(chi).

works_in(an, engineering).
works_in(binh, engineering).
works_in(chi, sales).

manager(minh).
manages(minh, an).
manages(minh, binh).
~~~

Các facts trên mô tả ba nhân viên, phòng ban của họ và quan hệ quản lý. Chúng là dữ liệu đầu vào của engine logic.

Một fact thường là ground fact, nghĩa là không chứa biến. works_in(an, engineering) là ground fact. works_in(X, engineering) là một mẫu có biến, thường được dùng trong rule hoặc query thay vì lưu như một sự kiện cụ thể.

### 4.1. Cơ sở tri thức

Tập facts cùng rules tạo thành **knowledge base (cơ sở tri thức)**. Engine dùng cơ sở tri thức để trả lời query.

~~~mermaid
flowchart TD
    F["Facts: sự kiện đã biết"] --> K["Knowledge base"]
    R["Rules: điều kiện suy ra"] --> K
    Q["Query: câu hỏi"] --> I["Inference engine"]
    K --> I
    I --> A["Kết luận hoặc các phép gán biến"]
~~~

Nếu thêm hoặc xóa fact, tập kết luận có thể thay đổi. Nếu thay đổi rule, ngữ nghĩa của tri thức cũng thay đổi. Vì vậy, facts và rules nên được quản lý, kiểm thử và phiên bản hóa như dữ liệu và mã nguồn quan trọng.

## 5. Rules: khai báo điều kiện để suy ra điều mới

**Rule (quy tắc)** mô tả rằng một kết luận đúng khi một hoặc nhiều điều kiện cùng đúng. Một cách viết phổ biến trong Prolog/Datalog là:

~~~prolog
head :- condition_1, condition_2, condition_3.
~~~

Có thể đọc :- là “đúng khi” hoặc “được suy ra nếu”. Dấu phẩy thường biểu đạt AND trong phần thân rule.

Ví dụ:

~~~prolog
colleague(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    dif(X, Y).
~~~

Quy tắc nói rằng X và Y là đồng nghiệp nếu cả hai cùng làm ở một phòng ban và X khác Y. dif/2 là cách biểu đạt ràng buộc hai term khác nhau trong nhiều hệ Prolog. Một số dialect Datalog dùng toán tử != thay cho dif/2; hãy dùng cú pháp mà engine hỗ trợ. Từ các facts ở phần trước, engine có thể suy ra colleague(an, binh) và colleague(binh, an).

### 5.1. Phần đầu và phần thân

Một rule có hai phần:

- **Head (đầu quy tắc):** quan hệ được kết luận nếu phần thân thỏa mãn.
- **Body (thân quy tắc):** tập điều kiện cần chứng minh hoặc kiểm tra.

Ví dụ:

~~~prolog
senior_employee(X) :-
    employee(X),
    years_of_service(X, Years),
    Years >= 5.
~~~

Head là senior_employee(X). Body gồm ba điều kiện: X là nhân viên, số năm làm việc của X được xác định và số năm ít nhất bằng 5.

Một rule có thể chứa nhiều điều kiện. Nếu dùng dấu phẩy, tất cả điều kiện trong body phải được thỏa mãn theo ngữ nghĩa của ngôn ngữ.

### 5.2. Quy tắc tương đương mệnh đề kéo theo

Rule:

~~~prolog
eligible(X) :-
    employee(X),
    active(X),
    training_complete(X).
~~~

Có thể hiểu tương đương:

\[
\forall X,\; employee(X) \land active(X) \land training\_complete(X)
\rightarrow eligible(X)
\]

Các biến trong rule kiểu Horn thường được hiểu là phổ quát (universal) trong phạm vi rule. Nghĩa là rule áp dụng cho mọi giá trị X thỏa phần thân.

Điều này không khẳng định chiều ngược lại. Từ eligible(X) không thể tự suy ra employee(X), active(X) và training_complete(X) trừ khi có rule khác định nghĩa chiều đó. Rule chỉ cung cấp chiều kéo theo được viết.

### 5.3. Một kết luận có thể được hỗ trợ bởi nhiều rule

Một người có thể có quyền xem báo cáo qua nhiều con đường:

~~~prolog
can_view_report(User) :-
    role(User, analyst).

can_view_report(User) :-
    manages(User, _).
~~~

Rule thứ nhất cho phép analyst xem báo cáo; rule thứ hai cho phép người quản lý xem báo cáo. Kết luận can_view_report(User) đúng nếu ít nhất một rule có thể chứng minh nó. Các rule cùng head thường kết hợp theo OR, còn các điều kiện trong một body thường kết hợp theo AND.

## 6. Mệnh đề Horn và dạng chuẩn của rule

**Mệnh đề Horn (Horn clause)** là mệnh đề logic có tối đa một literal dương. Một rule dạng:

\[
A \land B \land C \rightarrow D
\]

có thể viết thành:

\[
\neg A \lor \neg B \lor \neg C \lor D
\]

Đây là một Horn clause vì chỉ có một literal dương là D. Facts cũng có thể được xem là các mệnh đề Horn chỉ có một literal dương, chẳng hạn employee(an).

Trong nhiều ngôn ngữ logic, một cơ sở tri thức có thể được biểu diễn bằng các fact và rule dạng Horn. Hình thức này thuận tiện cho suy diễn tự động và là nền tảng của Prolog, Datalog cùng nhiều hệ rule.

### 6.1. Fact, rule và query khác nhau

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Fact | Ghi nhận một quan hệ đã biết | employee(an). |
| Rule | Định nghĩa quan hệ có thể suy ra | active_employee(X) :- employee(X), active(X). |
| Query | Yêu cầu engine tìm một kết luận hoặc binding | ?- active_employee(Who). |

Không nên nhầm query với rule. Query hỏi xem một điều kiện có thể được chứng minh hay không; rule bổ sung cách suy ra quan hệ mới trong cơ sở tri thức.

### 6.2. Rule an toàn trong Datalog

Trong Datalog, một rule thường phải thỏa điều kiện an toàn (range-restricted): biến xuất hiện trong head và các điều kiện so sánh cần được ràng buộc bởi các predicate dương trong body. Điều này giúp miền giá trị cần xét được giới hạn bởi dữ liệu đã biết.

Ví dụ:

~~~prolog
eligible(X) :-
    employee(X),
    active(X).
~~~

Biến X được ràng buộc bởi employee(X). Ngược lại, một rule như:

~~~prolog
eligible(X) :-
    active(Y).
~~~

không có điều kiện nào xác định miền của X; trong nhiều engine Datalog, rule này không an toàn hoặc không hợp lệ.

Quy tắc an toàn cụ thể khác nhau giữa các hệ thống. Khi học một dialect, cần kiểm tra quy định về biến trong head, phủ định, phép so sánh và hàm.

## 7. Query: đặt câu hỏi bằng biến

Query là một mục tiêu logic mà engine cần kiểm tra. Biến trong query đại diện cho giá trị cần tìm.

Với facts:

~~~prolog
works_in(an, engineering).
works_in(binh, engineering).
works_in(chi, sales).
~~~

Các câu hỏi:

~~~prolog
?- works_in(an, engineering).
?- works_in(Who, engineering).
?- works_in(Who, Department).
~~~

Ý nghĩa:

- Query thứ nhất hỏi một mệnh đề cụ thể có được chứng minh không.
- Query thứ hai tìm những người làm ở Engineering.
- Query thứ ba tìm các cặp người và phòng ban đã khai báo.

Một engine có thể trả về true/false cho query ground hoặc trả về nhiều phép gán biến. Khi có nhiều lời giải, cách engine liệt kê và thứ tự kết quả phụ thuộc hệ thống.

### 7.1. Biến trong query và biến trong rule

Trong rule, biến được dùng để mô tả quan hệ tổng quát. Trong query, biến là chỗ trống cần engine tìm giá trị phù hợp.

~~~prolog
same_department(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    dif(X, Y).
~~~

Query:

~~~prolog
?- same_department(an, Who).
~~~

Engine tìm các binding cho Who sao cho có một Department khiến cả hai điều kiện works_in đúng và an khác Who.

Ký hiệu truy vấn bắt đầu bằng ?- là cách viết quen thuộc ở giao diện tương tác Prolog. Datalog và các rule engine khác có thể dùng cú pháp query hoặc API riêng; phần quan trọng là mục tiêu được hỏi và các biến cần tìm.

### 7.2. Phân biệt tồn tại và tìm tất cả lời giải

Đôi khi chỉ cần biết có ít nhất một người trong phòng ban:

~~~prolog
?- works_in(_, engineering).
~~~

Đây là câu hỏi tồn tại: có một binding nào làm query đúng hay không. Nếu cần danh sách người cụ thể, dùng biến:

~~~prolog
?- works_in(Person, engineering).
~~~

Engine có thể tìm một lời giải rồi tiếp tục tìm các lời giải khác khi được yêu cầu. Cách yêu cầu lời giải tiếp theo khác nhau giữa Prolog, Datalog và các API rule engine.

## 8. Lượng từ: nói về mọi đối tượng hoặc ít nhất một đối tượng

Trong logic vị từ, hai lượng từ cơ bản là:

- **∀ (for all):** với mọi đối tượng trong miền xét, mệnh đề đều đúng.
- **∃ (there exists):** tồn tại ít nhất một đối tượng trong miền xét làm mệnh đề đúng.

Ví dụ:

\[
\forall x,\; employee(x) \rightarrow has\_id(x)
\]

Đọc là: mọi nhân viên đều có mã định danh.

\[
\exists x,\; employee(x) \land manager(x)
\]

Đọc là: tồn tại ít nhất một người vừa là nhân viên vừa là quản lý.

### 8.1. Phủ định và lượng từ

Phủ định lượng từ tuân theo hai quy tắc:

\[
\neg \forall x\; P(x) \equiv \exists x\; \neg P(x)
\]

\[
\neg \exists x\; P(x) \equiv \forall x\; \neg P(x)
\]

Nói cách khác:

- “Không phải mọi nhân viên đều đã hoàn thành đào tạo” tương đương “Có ít nhất một nhân viên chưa hoàn thành đào tạo”.
- “Không có nhân viên nào thiếu mã định danh” tương đương “Mọi nhân viên đều có mã định danh”.

Hai câu “không phải tất cả đều đúng” và “tất cả đều sai” không giống nhau. Phân biệt này rất quan trọng khi viết rule kiểm tra điều kiện nghiệp vụ.

### 8.2. Biến tự do và biến bị ràng buộc

Một biến nằm trong phạm vi của lượng từ tương ứng được gọi là biến bị ràng buộc (bound variable). Biến chưa được lượng từ hoặc cấu trúc rule ràng buộc có thể là biến tự do (free variable).

Ví dụ:

\[
\forall x,\; employee(x) \rightarrow has\_id(x)
\]

Biến x được lượng từ ∀ ràng buộc.

Trong:

\[
employee(x) \land works\_in(x, y)
\]

nếu không có lượng từ hoặc ngữ cảnh gán biến, x và y là biến tự do. Một mệnh đề có biến tự do thường được xem là công thức mở; giá trị đúng/sai của nó phụ thuộc vào cách gán biến.

Trong ngôn ngữ logic lập trình, quy tắc về phạm vi biến thường được biểu đạt ngầm qua cấu trúc clause. Cần hiểu quy ước của ngôn ngữ thay vì áp dụng máy móc cú pháp lượng từ của logic hình thức.

## 9. Unification: tìm phép gán để hai biểu thức khớp nhau

**Unification (hợp nhất)** là quá trình tìm phép thế (substitution) cho các biến để hai term hoặc hai biểu thức trở nên giống nhau.

Ví dụ:

~~~text
parent(X, an)
parent(mai, Y)
~~~

Hai biểu thức có thể hợp nhất với phép thế:

~~~text
X = mai
Y = an
~~~

Sau khi thay thế, cả hai cùng trở thành parent(mai, an).

Một ví dụ khác:

~~~text
works_in(Employee, engineering)
works_in(an, Department)
~~~

Phép thế hợp nhất là:

~~~text
Employee = an
Department = engineering
~~~

Nếu hai biểu thức mâu thuẫn ở hằng:

~~~text
works_in(an, engineering)
works_in(an, sales)
~~~

thì không thể hợp nhất hai biểu thức này trong logic vị từ thông thường vì engineering và sales là hai hằng khác nhau.

### 9.1. Vì sao unification quan trọng?

Khi engine áp dụng rule, nó phải khớp head của rule với mục tiêu đang cần chứng minh hoặc khớp các predicate trong body với facts. Mỗi lần khớp, engine tạo ra các binding cho biến. Binding đó được truyền sang các điều kiện tiếp theo.

Ví dụ:

~~~prolog
works_in(an, engineering).
works_in(binh, engineering).

colleague(X, Y) :-
    works_in(X, Department),
    works_in(Y, Department),
    X != Y.
~~~

Để chứng minh colleague(an, Who), engine có thể:

1. Khớp mục tiêu với head colleague(X, Y).
2. Gán X = an và Y = Who.
3. Tìm Department sao cho works_in(an, Department) đúng.
4. Tìm Who sao cho works_in(Who, Department) đúng.
5. Kiểm tra Who khác an.
6. Trả về binding Who = binh.

Đây là mô tả khái niệm; thứ tự đánh giá và cách xử lý lời giải phụ thuộc chiến lược của engine.

## 10. Suy diễn tiến và suy diễn lùi

Facts và rules có thể được khai thác theo nhiều chiến lược.

### 10.1. Forward chaining (suy diễn tiến)

Suy diễn tiến bắt đầu từ facts đã biết, áp dụng các rule có body thỏa mãn để sinh facts mới, rồi tiếp tục cho đến khi không còn kết luận mới hoặc đạt điều kiện dừng.

~~~mermaid
flowchart TD
    A["Facts ban đầu"] --> B["Tìm rule có body thỏa mãn"]
    B --> C["Sinh kết luận mới"]
    C --> D["Bổ sung vào tập facts"]
    D --> E{"Còn kết luận mới?"}
    E -->|Có| B
    E -->|Không| F["Tập kết luận ổn định"]
~~~

Phù hợp khi dữ liệu sự kiện liên tục thay đổi và hệ thống muốn cập nhật các kết luận liên quan, ví dụ tính quyền hiệu lực hoặc trạng thái tuân thủ.

### 10.2. Backward chaining (suy diễn lùi)

Suy diễn lùi bắt đầu từ mục tiêu cần chứng minh. Engine tìm rule có head khớp mục tiêu, sau đó biến các điều kiện trong body thành những mục tiêu con cần chứng minh.

Ví dụ query:

~~~prolog
?- colleague(an, Who).
~~~

Engine tìm rule có head colleague(X, Y), sau đó cần chứng minh các mục tiêu works_in(an, Department), works_in(Who, Department) và an != Who.

Suy diễn lùi phù hợp khi có một câu hỏi cụ thể và muốn chỉ khám phá những quan hệ cần thiết để trả lời.

### 10.3. So sánh

| Tiêu chí | Suy diễn tiến | Suy diễn lùi |
|---|---|---|
| Bắt đầu từ | Facts đã biết | Query hoặc mục tiêu |
| Hướng xử lý | Từ dữ liệu đến kết luận | Từ kết luận cần chứng minh về điều kiện |
| Kết quả | Có thể sinh nhiều kết luận | Tập trung vào mục tiêu đang hỏi |
| Phù hợp | Cập nhật tri thức khi facts thay đổi | Trả lời câu hỏi cụ thể |
| Rủi ro | Sinh nhiều kết luận không cần dùng | Có thể lặp hoặc tìm kiếm sâu nếu rule không được thiết kế tốt |

Một engine có thể kết hợp các chiến lược hoặc dùng kỹ thuật lập chỉ mục và lập lịch khác. Không nên suy ra thuật toán chỉ từ cú pháp của ngôn ngữ.

## 11. Đệ quy và quan hệ bắc cầu

Rule có thể gọi lại predicate mà chính nó định nghĩa. Đây là cách mô tả quan hệ đệ quy.

Ví dụ quan hệ tổ tiên:

~~~prolog
parent(mai, an).
parent(an, binh).
parent(binh, chi).

ancestor(X, Y) :-
    parent(X, Y).

ancestor(X, Z) :-
    parent(X, Y),
    ancestor(Y, Z).
~~~

Rule thứ nhất xác định tổ tiên trực tiếp là cha/mẹ. Rule thứ hai xác định X là tổ tiên của Z nếu X là cha/mẹ của Y và Y là tổ tiên của Z.

Query:

~~~prolog
?- ancestor(mai, Who).
~~~

Engine có thể suy ra An, Bình và Chi là hậu duệ của Mai. Đệ quy giúp mô tả quan hệ bắc cầu mà không cần viết riêng một rule cho từng độ sâu.

### 11.1. Điều kiện kết thúc và chu trình

Rule đệ quy cần có trường hợp cơ sở, như ancestor(X, Y) :- parent(X, Y). Nếu chỉ có rule tự gọi lại mà không có cơ sở tạo kết luận, engine không thể suy ra quan hệ hữu ích.

Đồ thị quan hệ có chu trình có thể làm chiến lược tìm kiếm lặp lại. Một số engine có cơ chế tabling/memoization để lưu các mục tiêu đã xét và tránh tính lại vô hạn trong những trường hợp hỗ trợ. Datalog trên miền hữu hạn với rules dương có thể đạt fixed point; Prolog tổng quát không tự động bảo đảm mọi chương trình đệ quy kết thúc.

## 12. Phủ định và giả định về thế giới đóng

Phủ định trong hệ logic cần được hiểu theo ngữ nghĩa của engine. Trong logic cổ điển, ¬P là phủ định của P. Trong Prolog, cú pháp \+ Goal thường biểu đạt **negation as failure**: mục tiêu Goal không chứng minh được sau khi tìm kiếm thì phép phủ định được xem là thành công.

Ví dụ:

~~~prolog
has_access(User) :-
    employee(User),
    \+ suspended(User).
~~~

Có thể đọc là: User có quyền truy cập nếu là nhân viên và engine không chứng minh được User đang bị đình chỉ.

Điều này thường dựa trên **closed-world assumption (giả định thế giới đóng)**: điều không có trong cơ sở tri thức được xem là không đúng trong miền dữ liệu đang xét. Đây là giả định vận hành của một số hệ thống, không phải chân lý phổ quát.

Trong miền mà dữ liệu có thể thiếu hoặc chưa đồng bộ, “không tìm thấy sự kiện” không đồng nghĩa với “sự kiện chắc chắn sai”. Ví dụ, không có fact suspended(an) có thể do An chưa bị đình chỉ, hoặc do dữ liệu đình chỉ chưa được nạp. Cần xác định rõ nguồn dữ liệu và chính sách khi thiếu thông tin.

### 12.1. Phủ định trong Datalog và Prolog

Một số hệ Datalog hỗ trợ phủ định có điều kiện và yêu cầu biến trong literal phủ định phải được ràng buộc bởi các literal dương trước đó. Một số hệ dùng stratified negation để tránh vòng phụ thuộc phủ định gây ngữ nghĩa không rõ.

Không nên xem \+ trong Prolog là phép phủ định cổ điển áp dụng cho mọi công thức. Nó là cơ chế thất bại của quá trình chứng minh trong một mô hình thực thi cụ thể. Khi viết rule có phủ định, cần kiểm tra điều kiện an toàn và thứ tự/ràng buộc biến theo engine.

## 13. Ví dụ xuyên suốt: suy ra quyền truy cập báo cáo

Giả sử hệ thống có các dữ kiện:

~~~prolog
employee(an).
employee(binh).
employee(chi).

role(an, analyst).
role(binh, staff).
role(chi, staff).

manages(binh, an).
active(an).
active(binh).
active(chi).
~~~

Chính sách:

- Analyst đang hoạt động có quyền xem báo cáo.
- Người quản lý đang hoạt động có quyền xem báo cáo của nhân viên mình quản lý.
- Người bị đình chỉ không được xem báo cáo.

Các rule minh họa:

~~~prolog
can_view_report(User) :-
    employee(User),
    role(User, analyst),
    active(User),
    \+ suspended(User).

can_view_report(User) :-
    employee(User),
    manages(User, _),
    active(User),
    \+ suspended(User).
~~~

Query:

~~~prolog
?- can_view_report(Who).
~~~

Engine có thể tìm An theo rule analyst và Bình theo rule manager. Chi không có role analyst hoặc quan hệ manages, nên không thỏa hai rule trên.

Ví dụ này chỉ minh họa logic. Một hệ thống phân quyền thật cần xác định thêm phạm vi báo cáo, quyền kế thừa, thời điểm hiệu lực, nguồn dữ liệu đình chỉ, cách thu hồi quyền và cách xử lý khi không thể xác minh trạng thái active. Không nên biến một ví dụ rule đơn giản thành chính sách bảo mật hoàn chỉnh nếu chưa kiểm tra các trường hợp biên.

## 14. Chuyển yêu cầu ngôn ngữ tự nhiên thành rule

Khi nhận một yêu cầu nghiệp vụ, có thể đi qua các bước:

1. **Xác định đối tượng:** người dùng, đơn hàng, tài khoản, phòng ban hay tài nguyên?
2. **Xác định quan hệ:** ai thuộc nhóm nào, ai quản lý ai, đơn hàng thuộc khách hàng nào?
3. **Tách điều kiện nguyên tử:** trạng thái hoạt động, vai trò, giá trị ngưỡng, thời gian hiệu lực.
4. **Kết hợp điều kiện:** điều kiện nào cần đồng thời đúng, điều kiện nào là các con đường thay thế?
5. **Xác định kết luận:** predicate nào sẽ được suy ra?
6. **Xác định miền biến:** biến đại diện cho đối tượng nào và được ràng buộc bởi fact nào?
7. **Xác định cách xử lý thiếu dữ liệu:** thiếu fact có nghĩa là sai, chưa biết hay cần báo lỗi?
8. **Viết query kiểm tra:** tạo các câu hỏi cho trường hợp đúng, sai và biên.

Ví dụ câu “Nhân viên đang hoạt động thuộc phòng Engineering và đã hoàn thành đào tạo được phép triển khai”:

~~~prolog
can_deploy(User) :-
    employee(User),
    active(User),
    works_in(User, engineering),
    training_complete(User).
~~~

Các điều kiện trong body kết hợp theo AND. Nếu nghiệp vụ cho phép nhân viên thuộc Engineering hoặc nhóm Platform được triển khai, có thể dùng hai rule cùng head:

~~~prolog
can_deploy(User) :-
    employee(User),
    active(User),
    works_in(User, engineering),
    training_complete(User).

can_deploy(User) :-
    employee(User),
    active(User),
    works_in(User, platform),
    training_complete(User).
~~~

Hai rule biểu đạt hai con đường thay thế, tức OR ở mức kết luận.

## 15. Kiểm thử facts và rules

Kiểm thử logic không chỉ xác nhận một query trả lời đúng. Cần kiểm tra các facts đầu vào, đường suy luận, binding biến và những kết luận không được phép xuất hiện.

| Loại kiểm thử | Câu hỏi | Ví dụ |
|---|---|---|
| Fact | Sự kiện có được nạp đúng không? | works_in(an, engineering) |
| Rule dương | Điều kiện đúng có suy ra kết luận không? | Nhân viên active và đã đào tạo được cấp quyền |
| Điều kiện thiếu | Thiếu một điều kiện AND thì kết luận có bị loại không? | Chưa hoàn thành training |
| Rule thay thế | Một trong nhiều rule đúng có đủ suy ra kết luận không? | Analyst hoặc manager |
| Unification | Binding có khớp đúng vị trí và giá trị không? | works_in(X, engineering) |
| Đệ quy | Quan hệ nhiều tầng có được suy ra không? | ancestor |
| Chu trình | Engine có lặp không kiểm soát không? | Quan hệ quản lý tạo vòng |
| Phủ định | Không chứng minh được fact được hiểu như thế nào? | Không có fact suspended |
| Miền biến | Biến có được ràng buộc an toàn không? | Rule Datalog range-restricted |
| Nguồn gốc kết luận | Kết luận dựa trên facts và rules nào? | Explanation/proof trace |

### 15.1. Kiểm thử dương và âm

Với mỗi rule cấp quyền, nên có ít nhất:

- Một trường hợp mọi điều kiện đều đúng.
- Một trường hợp sai từng điều kiện một.
- Một trường hợp thiếu fact.
- Một trường hợp hai rule cùng có thể suy ra kết luận.
- Một trường hợp phủ định bị ảnh hưởng bởi dữ liệu chưa đầy đủ.

Ví dụ, nếu can_deploy(User) yêu cầu active và training_complete, hãy kiểm tra người inactive nhưng đã hoàn thành đào tạo và người active nhưng chưa hoàn thành đào tạo. Cả hai đều không được suy ra quyền.

### 15.2. Giải thích kết luận

Với các hệ thống quan trọng, nên giữ khả năng truy vết:

- Fact nào đã được dùng?
- Rule nào đã được kích hoạt?
- Biến được gán giá trị nào?
- Điều kiện nào không chứng minh được?
- Có nhiều proof khác nhau cho cùng một kết luận không?

Explanation trace giúp gỡ lỗi và hỗ trợ kiểm toán chính sách. Nếu engine không cung cấp trace, có thể thiết kế kiểm thử hoặc công cụ phụ để tái hiện chuỗi suy luận trên dữ liệu mẫu.

## 16. Phân biệt lập trình logic với biểu thức điều kiện thông thường

Một biểu thức điều kiện trong ngôn ngữ thủ tục thường kiểm tra một giá trị cụ thể:

~~~java
boolean canDeploy =
    employee.isActive()
    && employee.department().equals("Engineering")
    && employee.isTrainingComplete();
~~~

Đoạn Java nhận một Employee cụ thể và trả về boolean. Nó mô tả điều kiện cho đối tượng đó.

Trong lập trình logic:

~~~prolog
can_deploy(User) :-
    employee(User),
    active(User),
    works_in(User, engineering),
    training_complete(User).
~~~

Rule mô tả quan hệ tổng quát. Engine có thể dùng rule để kiểm tra một User cụ thể hoặc tìm mọi User thỏa điều kiện. Biến logic được ràng buộc bởi facts và các điều kiện khác trong quá trình suy diễn.

Hai cách có thể biểu đạt cùng một nghiệp vụ, nhưng khác nhau về mô hình tính toán:

| Khía cạnh | Biểu thức điều kiện | Rule logic |
|---|---|---|
| Đối tượng xét | Thường là giá trị đã có | Có thể là biến cần tìm |
| Hướng tính toán | Chương trình gọi hàm với dữ liệu cụ thể | Engine tìm binding và chứng minh mục tiêu |
| Quan hệ | Thường được mã hóa trong cấu trúc object hoặc hàm | Được biểu đạt trực tiếp bằng predicate |
| Kết quả | Giá trị trả về | Kết luận, binding hoặc nhiều lời giải |
| Mở rộng | Thường thêm nhánh điều kiện hoặc hàm | Có thể thêm facts và rules trong cùng mô hình |

Không phải bài toán nào cũng cần logic engine. Nếu chỉ kiểm tra vài điều kiện trên một object, biểu thức thông thường có thể đơn giản hơn. Lập trình logic có lợi khi quan hệ và suy luận là phần cốt lõi của bài toán.

## 17. Những giới hạn cần hiểu trước khi dùng

Một cơ sở tri thức chỉ suy ra được điều mà facts, rules và ngữ nghĩa engine cho phép. Một số giới hạn thường gặp:

- **Dữ liệu không đầy đủ:** không có fact không nhất thiết có nghĩa điều ngược lại đúng.
- **Mâu thuẫn:** có thể tồn tại facts hoặc rules dẫn đến kết luận xung đột; cách xử lý phụ thuộc logic và engine.
- **Đệ quy không kết thúc:** rule tự gọi lại có thể tạo vòng tìm kiếm hoặc sinh vô hạn kết quả.
- **Không gian tìm kiếm lớn:** nhiều biến và quan hệ có thể tạo rất nhiều phép gán cần xét.
- **Thứ tự đánh giá:** trong Prolog, thứ tự goal và clause có thể ảnh hưởng mạnh đến hiệu năng và khả năng kết thúc.
- **Tác dụng phụ:** một số business rule engine cho phép rule thực hiện hành động; cần tách phần suy luận khỏi phần thay đổi hệ thống khi có thể.
- **Phiên bản tri thức:** thay đổi facts hoặc rules có thể làm thay đổi kết luận; cần quản lý nguồn và thời điểm hiệu lực.

Với Datalog dương trên miền hữu hạn, tập kết luận có thể được tính đến fixed point. Với Prolog tổng quát, có hàm, phủ định và đệ quy, không nên giả định chương trình luôn kết thúc hoặc luôn có một mô hình duy nhất theo cách người viết mong đợi.

## 18. Bài tập tự kiểm tra

### Bài 1: Viết facts và query

Khai báo ba nhân viên và phòng ban tương ứng. Viết query tìm tất cả nhân viên thuộc một phòng ban cụ thể. Sau đó viết query hỏi một nhân viên cụ thể có thuộc phòng đó không.

### Bài 2: Tạo rule có AND

Viết rule eligible_for_bonus(User) yêu cầu User là nhân viên, đang hoạt động và có doanh số đạt ngưỡng. Xác định mỗi điều kiện tương ứng với predicate nào.

### Bài 3: Tạo rule có OR

Một nhân viên được phép xem báo cáo nếu là analyst hoặc là manager. Viết hai rule cùng head và giải thích quan hệ OR giữa chúng.

### Bài 4: Dùng biến nhiều lần

Viết rule tìm hai nhân viên cùng phòng ban nhưng khác người. Giải thích vì sao cần dùng cùng một biến Department ở hai predicate works_in.

### Bài 5: Đệ quy

Từ quan hệ parent, viết rule ancestor gồm trường hợp trực tiếp và gián tiếp. Kiểm tra một người có thể có nhiều thế hệ hậu duệ.

### Bài 6: Phủ định và dữ liệu thiếu

Viết rule cho phép truy cập nếu người dùng active và không có fact suspended. Nêu một tình huống mà thiếu fact suspended không đủ để kết luận người dùng an toàn.

### Bài 7: Truy vết suy luận

Với một query cấp quyền, liệt kê các facts và rules cần dùng để chứng minh kết quả. Tạo một trường hợp thiếu một fact và dự đoán query còn thành công hay không.

## 19. Ghi nhớ

Mệnh đề biểu đạt điều có thể đúng hoặc sai; predicate mở rộng mệnh đề thành quan hệ có tham số; biến đại diện cho giá trị chưa biết; fact ghi nhận sự kiện; rule mô tả điều kiện suy ra; query yêu cầu engine chứng minh một mục tiêu hoặc tìm các binding.

Khi viết rule, hãy tách điều kiện nguyên tử, xác định rõ AND và OR, ràng buộc biến bằng các predicate phù hợp và làm rõ cách xử lý phủ định. Sau đó kiểm thử cả trường hợp đúng, sai, thiếu dữ liệu và đệ quy. Đây là nền tảng để dùng lập trình logic như một cách mô tả tri thức và quan hệ thay vì tự viết từng bước tìm kiếm kết luận.
