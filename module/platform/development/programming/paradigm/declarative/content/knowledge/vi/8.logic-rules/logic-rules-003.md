# Truy vấn như một câu hỏi cần tìm các phép gán thỏa mãn

Trong lập trình logic, truy vấn thường được viết như một câu hỏi: có những giá trị nào cho các biến để các quan hệ và quy tắc đã khai báo cùng đúng? Bộ thực thi tìm các phép gán thỏa mãn câu hỏi rồi trả về chúng. Người viết nêu điều kiện cần đúng; engine đảm nhiệm việc suy luận và tìm kiếm.

Cách nhìn này khác với việc viết một quy trình chỉ dẫn máy phải duyệt dữ liệu theo từng bước. Một truy vấn như `grandparent(alex, Who)` không nói phải tìm người trung gian nào trước, phải duyệt bảng nào hay dùng cấu trúc dữ liệu gì. Nó hỏi: những giá trị nào của `Who` khiến quan hệ `grandparent(alex, Who)` đúng theo các facts và rules đã khai báo?

Ý tưởng tìm phép gán thỏa mãn xuất hiện trong Prolog, Datalog, các ngôn ngữ logic và constraint programming. SQL cũng có thể được hiểu như truy vấn tìm các bộ giá trị thỏa điều kiện trên các quan hệ. Mỗi hệ có ngữ nghĩa và chiến lược thực thi riêng, nhưng cùng giúp tách câu hỏi cần trả lời khỏi nhiều chi tiết tìm kiếm.

## 1. Biến và phép gán là trung tâm của truy vấn

Xét một quan hệ `parent(Parent, Child)`, biểu diễn rằng một người là cha hoặc mẹ của người khác. Ta có thể khai báo các sự kiện:

```prolog
parent(alex, bea).
parent(alex, chris).
parent(bea, dana).
parent(chris, eli).
```

Trong Prolog, các tên bắt đầu bằng chữ thường như `alex`, `bea` là atom (hằng logic). Tên bắt đầu bằng chữ hoa hoặc dấu gạch dưới như `Who`, `X`, `_Child` là biến. Một biến đại diện cho giá trị chưa biết cần tìm.

Truy vấn:

```prolog
?- parent(alex, Who).
```

đặt câu hỏi: có người con nào của `alex`? Engine có thể trả về các phép gán:

```text
Who = bea ;
Who = chris.
```

Mỗi dòng là một substitution (phép thế), tức một ánh xạ từ biến sang giá trị. Ở đây, `Who` được gán lần lượt bằng `bea` và `chris`. Khi người dùng yêu cầu tìm đáp án tiếp theo, Prolog tiếp tục tìm một phép gán khác nếu còn.

Nếu truy vấn không có biến, nó chỉ hỏi đúng/sai:

```prolog
?- parent(alex, bea).
true.

?- parent(dana, alex).
false.
```

Truy vấn có biến thường trả về các phép gán; truy vấn đã xác định toàn bộ đối số thường kiểm tra một mệnh đề có được suy ra hay không. Đây là hai cách dùng của cùng một cơ chế suy luận.

## 2. Facts, rules và query tạo thành mô hình logic

Một chương trình logic cơ bản có ba thành phần:

- **Facts:** các sự kiện được khai báo là đúng, ví dụ `parent(alex, bea).`
- **Rules:** các quan hệ được suy ra từ những quan hệ khác, ví dụ một người là ông/bà của người khác nếu họ là cha/mẹ của cha/mẹ người đó.
- **Query:** câu hỏi yêu cầu engine tìm phép gán hoặc kiểm tra quan hệ.

Ta có thể định nghĩa quan hệ ông/bà:

```prolog
grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
```

Đọc quy tắc như sau: `X` là ông/bà của `Z` nếu tồn tại một người `Y` sao cho `X` là cha/mẹ của `Y` và `Y` là cha/mẹ của `Z`. Dấu `:-` có nghĩa “đúng nếu”; dấu phẩy giữa các mục tiêu biểu diễn phép hội (AND).

Truy vấn:

```prolog
?- grandparent(alex, Who).
```

có thể trả về:

```text
Who = dana ;
Who = eli.
```

Người viết không phải tự duyệt từng quan hệ `parent`, giữ biến trung gian `Y`, rồi ghép kết quả bằng vòng lặp. Quy tắc mô tả quan hệ cần đúng; engine tìm những phép gán làm cho toàn bộ thân quy tắc đúng.

## 3. Unification: tìm phép gán làm hai biểu thức khớp nhau

Unification (hợp nhất) là cơ chế trung tâm trong nhiều ngôn ngữ logic. Engine tìm cách gán biến để hai biểu thức trở nên giống nhau về cấu trúc và giá trị.

Ví dụ:

```text
parent(alex, Who)
parent(alex, bea)
```

Hai biểu thức khớp nhau khi gán `Who = bea`. Nhưng nếu so sánh:

```text
parent(alex, Who)
parent(chris, bea)
```

thì không thể hợp nhất vì đối số thứ nhất khác nhau (`alex` và `chris`).

Unification không chỉ áp dụng cho atom. Nó có thể hợp nhất cấu trúc có nhiều thành phần:

```prolog
owns(alex, car(toyota, camry)).

?- owns(alex, car(Brand, Model)).
```

Kết quả là `Brand = toyota`, `Model = camry`. Cấu trúc `car(...)` được khớp theo functor và số lượng đối số, rồi các biến bên trong được gán tương ứng.

Khi hai biến được hợp nhất với nhau, engine có thể ghi nhận chúng phải có cùng giá trị. Khi một biến được hợp nhất với một hằng, biến nhận giá trị đó. Nếu các ràng buộc không thể cùng đúng, phép hợp nhất thất bại và nhánh tìm kiếm hiện tại không tạo ra đáp án.

## 4. Truy vấn có thể chứa nhiều điều kiện

Một câu hỏi thường yêu cầu nhiều quan hệ đồng thời đúng. Trong Prolog, dấu phẩy biểu diễn phép hội:

```prolog
employee(ann).
employee(binh).
knows(ann, sql).
knows(binh, sql).
schedule(ann, monday).
schedule(binh, monday).
on_leave(binh).

?- employee(Person),
   knows(Person, sql),
   schedule(Person, monday).
```

Truy vấn hỏi người nào vừa là nhân viên, vừa biết SQL, vừa được xếp lịch vào thứ Hai. Cả `Person = ann` và `Person = binh` đều thỏa mãn ba điều kiện này. Ở phần phủ định phía sau, ta sẽ bổ sung quy tắc để loại người đang nghỉ phép khỏi nhóm có thể nhận việc.

Dấu chấm phẩy biểu diễn phép tuyển (OR):

```prolog
?- schedule(Person, monday) ; schedule(Person, friday).
```

Truy vấn tìm người được xếp lịch vào thứ Hai hoặc thứ Sáu. Một biến có thể nhận nhiều phép gán; cùng một giá trị có thể được suy ra qua nhiều nhánh. Nếu muốn tập kết quả không trùng, có thể dùng cơ chế thu thập và loại trùng phù hợp, chẳng hạn `setof/3` trong Prolog.

Trong logic, thứ tự viết các điều kiện trong phép hội không thay đổi ý nghĩa toán học của phép AND. Tuy nhiên, trong Prolog truyền thống, mục tiêu thường được thực thi từ trái sang phải. Vì thế, thứ tự có thể ảnh hưởng đến hiệu năng, khả năng kết thúc và đôi khi hành vi quan sát được khi chương trình có negation hoặc đệ quy. Đây là khác biệt giữa ngữ nghĩa logic và chiến lược thực thi cụ thể.

## 5. Biến chưa được gán có ý nghĩa tồn tại

Trong một truy vấn, biến có thể được hiểu là giá trị cần tìm. Ví dụ:

```prolog
?- parent(alex, Child), parent(Child, Grandchild).
```

Truy vấn này tìm các phép gán cho `Child` và `Grandchild` sao cho `alex` là cha/mẹ của `Child`, đồng thời `Child` là cha/mẹ của `Grandchild`.

Nếu chỉ quan tâm có tồn tại cháu hay không, có thể hỏi:

```prolog
?- parent(alex, Child), parent(Child, _).
```

Trong Prolog, mỗi lần xuất hiện của biến ẩn danh `_` là một biến mới mà giá trị không cần trả về. Ở đây, `_` chỉ biểu thị rằng phải tồn tại một người con của `Child`. Cách viết này minh họa ý nghĩa tồn tại: có một giá trị nào đó đáp ứng điều kiện, dù người hỏi không cần biết giá trị đó là gì. Biến có tên bắt đầu bằng dấu gạch dưới, như `_Grandchild`, vẫn là biến có tên và có thể xuất hiện trong kết quả; nó chỉ giúp báo hiệu rằng biến ít được quan tâm hoặc tránh cảnh báo singleton.

Trong logic vị từ, một biến được lượng hóa tồn tại khi ta nói “có ít nhất một giá trị”. Biến trong truy vấn Prolog thường được dùng để lấy các phép gán đáp ứng mục tiêu; các biến chỉ xuất hiện bên trong quy tắc có thể đóng vai trò biến trung gian tồn tại khi xác định quan hệ.

## 6. Quy tắc đệ quy: hỏi về quan hệ bắc cầu

Nhiều quan hệ không chỉ có một bước. Ví dụ, một người có thể là tổ tiên của người khác qua nhiều thế hệ. Có thể định nghĩa quan hệ tổ tiên bằng quy tắc đệ quy:

```prolog
ancestor(X, Y) :- parent(X, Y).

ancestor(X, Y) :-
    parent(X, Z),
    ancestor(Z, Y).
```

Quy tắc đầu là trường hợp cơ sở: cha/mẹ trực tiếp cũng là tổ tiên. Quy tắc thứ hai nói rằng `X` là tổ tiên của `Y` nếu `X` là cha/mẹ của `Z` và `Z` là tổ tiên của `Y`.

Giờ đây, truy vấn:

```prolog
?- ancestor(alex, Descendant).
```

có thể tìm hậu duệ qua một hoặc nhiều thế hệ. Người viết mô tả định nghĩa đệ quy; engine áp dụng quy tắc để tìm các phép gán.

Đệ quy cần trường hợp cơ sở và phải xét khả năng kết thúc. Dữ liệu có chu trình hoặc thứ tự mục tiêu không phù hợp có thể khiến một chiến lược tìm kiếm cụ thể lặp vô hạn hoặc không trả được đáp án dù có đáp án tồn tại. Vì vậy, không nên cho rằng chỉ cần viết quy tắc đúng về mặt logic thì mọi engine sẽ tự tìm ra kết quả hiệu quả trong mọi cấu hình.

## 7. Datalog và phép tính điểm cố định

Datalog là một ngôn ngữ logic quan hệ thường dùng facts, rules và queries. Khác với Prolog truyền thống, Datalog thường có ngữ nghĩa tập hợp và giới hạn cú pháp để hỗ trợ suy luận hữu hạn, phân tích và tối ưu tốt hơn.

Ví dụ, các facts cạnh của đồ thị:

```prolog
edge(a, b).
edge(b, c).
edge(c, d).
```

Quan hệ có thể đi tới được được định nghĩa bằng quy tắc:

```prolog
reachable(X, Y) :- edge(X, Y).

reachable(X, Z) :-
    reachable(X, Y),
    edge(Y, Z).
```

Truy vấn `reachable(a, Node)` yêu cầu tìm các nút có thể tới từ `a`. Engine Datalog có thể suy diễn quan hệ `reachable` lặp đi lặp lại cho đến khi không phát sinh fact mới. Trạng thái khi không còn fact mới được gọi là điểm cố định (fixed point).

Với miền dữ liệu hữu hạn và các quy tắc Datalog dương không sinh hàm (function-free), quá trình suy diễn có thể kết thúc vì số fact có thể tạo ra là hữu hạn. Khi đạt điểm cố định, tập quan hệ suy ra là kết quả theo ngữ nghĩa của chương trình. Engine có thể chọn cách đánh giá từ trên xuống, từ dưới lên hoặc các kỹ thuật tối ưu như semi-naive evaluation; chiến lược khác nhau nhưng phải bảo toàn kết quả logic.

## 8. Truy vấn logic và SQL cùng tìm các bộ thỏa điều kiện

Một câu hỏi logic có thể có hình thức tương tự truy vấn SQL. Với dữ liệu đơn hàng, giả sử có các quan hệ `purchase_order(order_id, customer_id, status)` và `customer(customer_id, name)`. Câu hỏi tìm tên khách hàng có đơn đã thanh toán có thể viết bằng SQL:

```sql
SELECT DISTINCT c.name
FROM customer c
JOIN purchase_order o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

Trong SQL, `SELECT` chỉ ra các giá trị cần trả về, `JOIN` kết hợp quan hệ và `WHERE` quy định điều kiện. Database tìm các bộ dòng thỏa điều kiện rồi trả về projection. Trong logic, ta có thể biểu diễn cùng ý định bằng quan hệ:

```prolog
paid_customer(Name) :-
    customer(CustomerId, Name),
    purchase_order(_, CustomerId, paid).

?- paid_customer(Name).
```

Truy vấn logic hỏi các phép gán `Name` làm cho cả quan hệ khách hàng và quan hệ đơn hàng cùng đúng. Dấu `_` bỏ qua mã đơn vì câu hỏi không cần trả trường đó.

SQL thường có ngữ nghĩa bag (đa tập), nên các dòng trùng có thể xuất hiện nhiều lần nếu không dùng `DISTINCT`. Datalog cơ bản thường dùng ngữ nghĩa set, mỗi fact chỉ xuất hiện một lần. Vì thế, hai truy vấn có cùng điều kiện nhưng có thể khác số lần lặp trong kết quả. Khi chuyển giữa các mô hình, phải xác định nghiệp vụ quan tâm tập giá trị duy nhất hay số lần xuất hiện.

## 9. Constraint programming: tìm phép gán còn phải thỏa ràng buộc miền giá trị

Trong lập trình logic thuần túy, unification chủ yếu khớp cấu trúc và giá trị. Constraint programming mở rộng ý tưởng bằng cách cho phép đặt ràng buộc trên miền giá trị của biến, chẳng hạn biến số nguyên phải nằm trong khoảng, hai biến phải khác nhau hoặc tổng phải bằng một giá trị cho trước.

Ví dụ, bài toán phân công ba công việc vào ba máy, mỗi máy nhận đúng một công việc:

```text
Biến:
  MachineA, MachineB, MachineC

Miền:
  mỗi biến thuộc {1, 2, 3}

Ràng buộc:
  MachineA khác MachineB
  MachineA khác MachineC
  MachineB khác MachineC
```

Một nghiệm có thể là `(MachineA=1, MachineB=2, MachineC=3)`. Các hoán vị khác cũng là nghiệm nếu không có điều kiện ưu tiên bổ sung. Truy vấn không hỏi máy nào được gán trước; nó yêu cầu tìm các phép gán thỏa miền và ràng buộc.

Với Prolog có thư viện CLP(FD), một ví dụ rút gọn:

```prolog
:- use_module(library(clpfd)).

assign(A, B, C) :-
    [A, B, C] ins 1..3,
    all_different([A, B, C]).

?- assign(A, B, C), labeling([], [A, B, C]).
```

`ins 1..3` khai báo miền số nguyên. `all_different` ràng buộc các biến khác nhau. `labeling` yêu cầu tìm các giá trị cụ thể bằng chiến lược tìm kiếm; trước bước này, engine có thể giữ các miền chưa được gán hoàn toàn và lan truyền các hệ quả của ràng buộc.

Đây là điểm phân biệt quan trọng: ràng buộc định nghĩa nghiệm hợp lệ, còn `labeling` và heuristic quyết định cách khám phá các nghiệm. Nếu cần nghiệm tối ưu, phải bổ sung hàm mục tiêu hoặc cơ chế tối ưu hóa; chỉ đặt ràng buộc không tự xác định nghiệm nào tốt nhất.

## 10. Ràng buộc số học không phải lúc nào cũng là phép gán tức thời

Trong Prolog thông thường, `is` đánh giá biểu thức số học khi vế phải đã xác định:

```prolog
?- X is 2 + 3.
X = 5.
```

Nhưng `is` không phải phép giải phương trình tổng quát:

```prolog
?- 5 is X + 2.
```

Truy vấn này lỗi nếu `X` chưa được gán trước khi biểu thức bên phải được đánh giá. Unification cũng không tự giải số học: `X = 2 + 3` gán cho `X` một cấu trúc biểu thức, không nhất thiết tính ra `5`.

Với CLP(FD), có thể mô tả quan hệ số học bằng ràng buộc:

```prolog
?- X in 0..10, X #= Y + 2, Y in 1..5,
   labeling([], [X, Y]).
```

Ở đây, engine giữ các ràng buộc trên miền số nguyên và lan truyền để thu hẹp lựa chọn. Khi gọi `labeling`, solver tìm các phép gán cụ thể. Cách biểu đạt quan hệ `#=` linh hoạt hơn việc yêu cầu tính ngay một vế theo thứ tự cố định.

## 11. Phủ định và điều kiện không tồn tại cần dùng đúng ngữ nghĩa

Trong logic cổ điển, phủ định là một phép toán logic. Nhưng trong các ngôn ngữ logic thực thi như Prolog, `\+ Goal` thường biểu diễn negation as failure: mục tiêu `Goal` được xem là không đúng nếu engine thất bại khi cố chứng minh nó.

Ví dụ:

```prolog
on_leave(binh).

available(P, monday) :-
    employee(P),
    schedule(P, monday),
    \+ on_leave(P).

?- available(Person, monday).
Person = ann.
```

Quy tắc nói rằng một nhân viên được xem là rảnh thứ Hai nếu có lịch phù hợp và engine không chứng minh được người đó nghỉ phép. Đây là cách dùng phủ định theo thất bại, không phải chứng minh rằng mệnh đề phủ định đúng trong mọi mô hình logic có thể có.

Thứ tự mục tiêu và mức độ được gán của biến có thể ảnh hưởng đến kết quả của negation as failure. Ví dụ, kiểm tra `\+ on_leave(P)` khi `P` chưa được ràng buộc có thể không có ý nghĩa “tìm mọi người không nghỉ phép” như người mới học mong đợi. Thường nên ràng buộc biến bằng các điều kiện dương trước rồi mới dùng phủ định. Datalog có thể hỗ trợ stratified negation với các điều kiện an toàn về biến và tầng suy diễn; cần theo đúng quy tắc của hệ thống cụ thể.

Nếu nghiệp vụ cần khẳng định “không có bản ghi nào thỏa điều kiện”, hãy xác định rõ miền cần xét và ý nghĩa của dữ liệu thiếu. Không có fact trong cơ sở tri thức có thể nghĩa là chưa biết, chứ không nhất thiết là điều ngược lại đã được xác nhận.

## 12. Engine tìm kiếm thế nào?

Một truy vấn logic có thể tạo ra nhiều nhánh suy luận. Engine cần chọn quy tắc nào để áp dụng, mục tiêu nào để chứng minh trước, giá trị nào để thử và khi nào quay lui.

Trong Prolog truyền thống, một chiến lược phổ biến là:

- Chọn mục tiêu bên trái trước.
- Chọn clause phù hợp theo thứ tự chương trình.
- Hợp nhất đối số của mục tiêu với head của clause.
- Tiếp tục chứng minh các mục tiêu trong body.
- Nếu một nhánh thất bại, quay lui để thử clause hoặc phép gán khác.

Chiến lược này thường được mô tả là SLD resolution với tìm kiếm depth-first và clause order. Nó là cơ chế thực thi cụ thể của nhiều Prolog system, không phải toàn bộ ý nghĩa toán học của quan hệ logic.

Trong constraint solver, engine có thể lan truyền ràng buộc trước khi phân nhánh. Khi cần chọn giá trị, solver dùng heuristic như chọn biến có miền nhỏ nhất, chọn giá trị ít hạn chế các biến khác hoặc phân chia miền thành các khoảng. Những quyết định này ảnh hưởng tốc độ và thứ tự tìm thấy nghiệm.

Trong Datalog, engine có thể đánh giá bottom-up và lặp đến điểm cố định. Trong SQL, query planner chọn join order, index và thuật toán truy cập dữ liệu. Mỗi engine có chiến lược khác nhau; điều quan trọng là kết quả cuối cùng phải tuân theo ngữ nghĩa truy vấn và các bảo đảm mà ứng dụng yêu cầu.

## 13. Tập đáp án khác với thứ tự tìm thấy đáp án

Nếu một truy vấn có nhiều phép gán hợp lệ, tập đáp án là nội dung logic quan trọng. Thứ tự engine tìm thấy chúng thường là chi tiết thực thi, trừ khi ngôn ngữ hoặc ứng dụng cam kết thứ tự cụ thể.

Ví dụ, với ba máy có thể hoán đổi, solver có thể tìm `(1,2,3)` trước hoặc `(3,1,2)` trước tùy heuristic và thứ tự miền. Nếu ứng dụng chỉ cần một phân công hợp lệ, điều đó có thể không quan trọng. Nếu cần ưu tiên máy có chi phí thấp nhất, hãy thêm dữ liệu chi phí và mục tiêu tối ưu. Nếu cần kết quả tái lập, hãy định nghĩa quy tắc phá hòa thay vì dựa vào nghiệm đầu tiên tình cờ được tìm thấy.

Một số hệ logic trả kết quả theo thứ tự chiến lược tìm kiếm; một số engine có thể song song hóa hoặc tối ưu làm thứ tự thay đổi. Không nên xem thứ tự hiển thị ở một lần chạy thử là hợp đồng nếu tài liệu của hệ thống không bảo đảm điều đó.

## 14. Khi nào truy vấn logic không kết thúc hoặc quá tốn kém?

Tính khai báo không tự bảo đảm truy vấn luôn kết thúc nhanh. Một quy tắc đệ quy có thể tạo chu trình, một nhánh tìm kiếm có thể đi vô hạn, miền giá trị quá lớn có thể tạo không gian nghiệm khổng lồ hoặc phủ định không an toàn có thể làm kết quả khó hiểu.

Ví dụ, quy tắc:

```prolog
loop :- loop.
```

không có trường hợp cơ sở tạo thành lời gọi đệ quy vô hạn. Một truy vấn cần chứng minh `loop` có thể không bao giờ thất bại hoặc thành công trong chiến lược depth-first thông thường.

Các cách kiểm soát gồm:

- Thiết kế quy tắc có miền dữ liệu và trường hợp cơ sở rõ ràng.
- Giới hạn miền biến trong constraint programming khi nghiệp vụ cho phép.
- Dùng chiến lược đánh giá phù hợp với đệ quy và đồ thị có chu trình.
- Theo dõi giới hạn thời gian, bộ nhớ hoặc số nút tìm kiếm.
- Đọc trạng thái kết thúc của solver để phân biệt có nghiệm, vô nghiệm và chưa kết luận.
- Đo trên dữ liệu đại diện, không suy ra hiệu năng chỉ từ ví dụ nhỏ.

Với Datalog hữu hạn và ngữ nghĩa phù hợp, fixed-point evaluation thường cho bảo đảm kết thúc khi tập fact có thể sinh ra là hữu hạn. Với Prolog tổng quát hoặc constraint solver có miền không giới hạn, không nên mặc định có bảo đảm đó.

## 15. Kiểm thử câu hỏi và mô hình logic

Kiểm thử nên xác nhận cả facts/rules lẫn ý nghĩa của query:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Có đúng một phép gán | Query trả đúng substitution |
| Có nhiều phép gán | Không bỏ sót nghiệm và không trả trùng ngoài ngữ nghĩa mong muốn |
| Không có nghiệm | Engine báo thất bại/vô nghiệm đúng theo API |
| Biến đã được gán hoàn toàn | Query hoạt động như kiểm tra đúng/sai |
| Quy tắc có nhiều điều kiện | Mọi điều kiện đều cần thỏa, không chỉ một nhánh |
| Có dữ liệu đệ quy | Kết quả bao gồm quan hệ trực tiếp và bắc cầu theo định nghĩa |
| Có chu trình | Không lặp vô hạn ngoài dự kiến; xử lý đúng theo engine |
| Có phủ định | Miền biến và giả định về dữ liệu thiếu được nêu rõ |
| Có constraint | Mọi nghiệm trả về thỏa miền và ràng buộc; trạng thái tối ưu được phân biệt với khả thi |

Với bài toán nhỏ, có thể liệt kê thủ công toàn bộ phép gán để làm oracle rồi so sánh kết quả engine. Với bài toán lớn, kiểm tra mỗi nghiệm trả về đều thỏa ràng buộc, đồng thời kiểm tra tính đầy đủ hoặc trạng thái chứng minh theo khả năng của solver. Không nên chỉ kiểm tra một nghiệm đầu tiên nếu yêu cầu là liệt kê mọi nghiệm.

## 16. Cách diễn đạt một truy vấn tốt

Trước khi viết query, hãy trả lời các câu hỏi:

1. **Biến nào cần tìm?** Những giá trị nào phải xuất hiện trong đáp án?
2. **Facts nào đã biết?** Dữ liệu nền nào được xem là đúng?
3. **Rules nào định nghĩa quan hệ?** Quan hệ phức hợp được suy ra từ những điều kiện nào?
4. **Điều kiện kết hợp ra sao?** Các mục tiêu cần đồng thời đúng hay chỉ cần một nhánh đúng?
5. **Có cần ràng buộc miền không?** Biến có thuộc một tập giá trị hữu hạn, phải khác nhau hoặc thỏa quan hệ số học không?
6. **Có cần tất cả nghiệm hay chỉ một nghiệm?** Nếu có nhiều nghiệm, có mục tiêu hoặc quy tắc phá hòa không?
7. **Engine có bảo đảm gì?** Kết quả là nghiệm khả thi, đã chứng minh tối ưu, vô nghiệm hay chưa kết luận?

Truy vấn như một câu hỏi tìm phép gán giúp người viết tập trung vào quan hệ cần đúng và các giá trị cần tìm. Facts cung cấp dữ liệu nền, rules định nghĩa cách suy luận, constraints giới hạn miền nghiệm và query xác định điều người dùng muốn biết. Engine có thể tự chọn cách hợp nhất, lan truyền, phân nhánh và tìm kiếm trong phạm vi ngữ nghĩa của hệ thống. Khi tách rõ điều kiện hợp lệ khỏi chiến lược tìm kiếm, chương trình dễ giải thích, kiểm thử và thay đổi cách thực thi hơn.
