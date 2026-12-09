# SAT, SMT và các mô hình tối ưu hóa ở mức khái niệm

## Mục tiêu

Sau bài này, bạn có thể:

- Mô tả bài toán bằng biến, miền giá trị và ràng buộc thay vì tự viết thuật toán thử từng khả năng.
- Phân biệt SAT, SMT và các mô hình tối ưu hóa.
- Hiểu công thức Boolean, dạng chuẩn hội (CNF), literal, clause và ý nghĩa của một nghiệm.
- Giải thích ở mức khái niệm cách SAT solver và SMT solver tìm nghiệm, phát hiện mâu thuẫn và học từ xung đột.
- Phân biệt ràng buộc cứng với ràng buộc mềm, bài toán khả thi với bài toán tối ưu.
- Nhận biết MaxSAT, Optimization Modulo Theories (OMT), MILP và CP-SAT.
- Đọc trạng thái kết quả của solver, kiểm tra model và phát hiện lỗi khi mã hóa bài toán.

## 1. Từ bài toán nghiệp vụ đến mô hình ràng buộc

Trong lập trình ràng buộc, người thiết kế mô tả bốn thành phần:

1. **Biến quyết định**: những giá trị cần tìm.
2. **Miền giá trị**: mỗi biến được phép nhận giá trị nào.
3. **Ràng buộc**: các điều kiện phải đồng thời được thỏa mãn.
4. **Mục tiêu** nếu cần tối ưu: đại lượng cần tối thiểu hóa hoặc tối đa hóa.

Solver nhận mô hình và tìm một phép gán thỏa mãn các ràng buộc, hoặc xác định rằng không tồn tại phép gán như vậy trong phạm vi mô hình.

Ví dụ, cần xếp hai công việc A và B vào một máy. A mất 3 giờ, B mất 2 giờ. Máy chỉ chạy một công việc tại một thời điểm. Ta có thể mô tả:

- Biến startA: thời điểm bắt đầu A.
- Biến startB: thời điểm bắt đầu B.
- Cả hai bắt đầu từ hoặc sau thời điểm 0.
- A chạy trước B hoặc B chạy trước A.
- Nếu cần, tối thiểu hóa thời điểm hoàn thành cả hai công việc.

Mô hình khái niệm:

~~~text
startA, startB là số nguyên

startA >= 0
startB >= 0

(startA + 3 <= startB)
    OR
(startB + 2 <= startA)

makespan >= startA + 3
makespan >= startB + 2

Minimize makespan
~~~

Người viết mô tả điều kiện của một lịch hợp lệ và mục tiêu cần đạt. Solver tự chọn cách tìm các giá trị phù hợp. Mô hình không yêu cầu người viết tự duyệt mọi hoán vị lịch, quay lui thủ công hoặc quyết định trước thứ tự thử từng giá trị.

Đây là tinh thần khai báo của constraint solving: **mô tả điều gì phải đúng, để engine tìm cách làm cho tất cả điều kiện cùng đúng**.

## 2. SAT là gì?

SAT (Boolean Satisfiability) là bài toán xác định xem một công thức logic Boolean có thể nhận giá trị TRUE hay không.

Công thức được xây dựng từ:

- **Biến Boolean**: chỉ nhận TRUE hoặc FALSE.
- **Literal**: một biến hoặc phủ định của biến.
- **Clause**: phép OR của một hoặc nhiều literal.
- **Công thức**: thường là phép AND của nhiều clause.

Một công thức SAT có thể được viết ở dạng chuẩn hội (Conjunctive Normal Form, CNF):

~~~text
(A OR B) AND (NOT A OR C) AND (NOT B OR NOT C)
~~~

Công thức SAT có nghiệm nếu tồn tại phép gán TRUE/FALSE cho các biến sao cho tất cả clause đều đúng.

### 2.1. Ví dụ chọn đúng một trong hai phương án

Giả sử:

- A: chọn phương án A.
- B: chọn phương án B.

Yêu cầu chọn ít nhất một phương án:

~~~text
A OR B
~~~

Yêu cầu không chọn đồng thời cả hai:

~~~text
NOT A OR NOT B
~~~

Kết hợp thành:

~~~text
(A OR B) AND (NOT A OR NOT B)
~~~

Các nghiệm hợp lệ là:

| A | B | Kết quả |
|---|---|---|
| TRUE | FALSE | Hợp lệ |
| FALSE | TRUE | Hợp lệ |
| TRUE | TRUE | Không hợp lệ |
| FALSE | FALSE | Không hợp lệ |

Solver có thể trả về một trong hai nghiệm. Một nghiệm không có nghĩa đó là nghiệm duy nhất hoặc tốt hơn nghiệm còn lại.

### 2.2. Biểu diễn CNF bằng DIMACS

Một số SAT solver nhận đầu vào theo định dạng DIMACS CNF. Biến được đánh số nguyên; số dương biểu diễn biến, số âm biểu diễn phủ định, số 0 kết thúc clause.

Công thức chọn đúng một trong hai biến A và B:

~~~text
p cnf 2 2
1 2 0
-1 -2 0
~~~

Ý nghĩa:

- Có 2 biến và 2 clause.
- Clause thứ nhất yêu cầu A hoặc B đúng.
- Clause thứ hai yêu cầu ít nhất một trong hai biến sai.

DIMACS chỉ là một định dạng mã hóa. Ý nghĩa nghiệp vụ của biến số 1 hoặc 2 phải được quản lý ở phía ứng dụng hoặc tài liệu mô hình.

### 2.3. SAT và UNSAT

Kết quả cơ bản của bài toán SAT:

- **SAT**: tồn tại ít nhất một phép gán thỏa mãn công thức. Solver có thể trả về một model.
- **UNSAT**: không có phép gán nào thỏa mãn toàn bộ công thức.
- **UNKNOWN / không xác định**: một số hệ thống có trạng thái này khi solver không thể kết luận, chẳng hạn do giới hạn thời gian, tài nguyên hoặc giới hạn của thủ tục giải.

UNSAT không đồng nghĩa solver bị lỗi. Nó có thể cho biết các yêu cầu nghiệp vụ mâu thuẫn nhau. Ví dụ, một biến vừa bị yêu cầu TRUE vừa bị yêu cầu FALSE.

Một số solver có thể xuất chứng minh UNSAT hoặc thông tin về các clause gây mâu thuẫn nếu được cấu hình. Không phải giao diện nào cũng mặc định cung cấp chứng minh hoặc lời giải thích chi tiết.

## 3. Cách SAT solver tìm nghiệm

Không cần tự viết thuật toán tìm kiếm, nhưng hiểu cách solver hoạt động giúp ta thiết kế mô hình và chẩn đoán hiệu năng tốt hơn.

Các SAT solver hiện đại thường dựa trên họ thuật toán DPLL và CDCL.

### 3.1. Unit propagation

Nếu một clause chỉ còn một literal chưa được quyết định để có thể đúng, solver có thể buộc literal đó phải đúng.

Ví dụ:

~~~text
(A OR B)
(NOT A)
~~~

Vì A đã FALSE, clause đầu chỉ còn B có thể làm nó đúng. Solver suy ra B phải TRUE.

Quá trình suy diễn bắt buộc này được gọi là unit propagation. Nó có thể lan truyền qua nhiều clause để suy ra thêm giá trị mà không cần thử ngẫu nhiên.

### 3.2. Decision và branching

Khi unit propagation không suy ra được thêm, solver chọn một biến chưa biết và tạm quyết định giá trị của nó.

~~~text
Chọn A = TRUE
Lan truyền các hệ quả
Nếu mâu thuẫn, xem xét nhánh A = FALSE
~~~

Chiến lược chọn biến (branching heuristic) ảnh hưởng lớn tới thời gian giải. Solver hiện đại dùng các heuristic và thông tin học được từ các lần xung đột để ưu tiên biến có khả năng giúp tìm nghiệm hoặc phát hiện mâu thuẫn sớm.

### 3.3. Conflict analysis và clause learning

Nếu một quyết định dẫn đến mâu thuẫn, solver phân tích nguyên nhân và có thể tạo ra một clause mới để ghi nhớ điều kiện dẫn đến xung đột.

Clause học được giúp solver tránh lặp lại cùng một phần tìm kiếm vô ích. Trong CDCL (Conflict-Driven Clause Learning), solver thường quay lui không theo thứ tự đơn giản về quyết định ngay trước đó, mà quay về mức quyết định phù hợp để tiếp tục tìm kiếm.

Chu trình khái quát:

~~~text
Chọn biến
   |
   v
Gán giá trị
   |
   v
Unit propagation
   |
   +---- Không mâu thuẫn ----> tiếp tục
   |
   +---- Có mâu thuẫn
              |
              v
       Phân tích xung đột
              |
              v
       Học clause mới
              |
              v
       Backjump / quay lui
              |
              v
       Tiếp tục tìm kiếm
~~~

Đây là mô tả khái niệm. Các solver có thể bổ sung restart, preprocessing, heuristic và nhiều kỹ thuật khác.

### 3.4. Vì sao mô hình tốt quan trọng?

Solver có thể rất mạnh nhưng vẫn gặp khó khăn nếu mô hình:

- Có quá nhiều biến Boolean không cần thiết.
- Mã hóa một quan hệ phức tạp thành nhiều clause dư thừa.
- Thiếu ràng buộc giúp loại sớm các nhánh không thể có nghiệm.
- Tạo ra nhiều biến đối xứng khiến solver phải xét nhiều cách biểu diễn tương đương.
- Mã hóa sai ý nghĩa khiến solver giải một bài toán khác với yêu cầu thực tế.

Tối ưu mô hình thường bắt đầu từ việc làm rõ biến và ràng buộc, sau đó mới xem xét heuristic hoặc cấu hình solver.

## 4. SMT là gì?

SMT (Satisfiability Modulo Theories) mở rộng bài toán SAT bằng cách cho phép công thức sử dụng các lý thuyết về miền dữ liệu và phép toán.

SAT thuần chủ yếu làm việc với biến Boolean và công thức logic. SMT cho phép kết hợp logic Boolean với các biểu thức như:

- Số nguyên và số thực.
- Phép so sánh và số học.
- Bit-vector có độ rộng cố định.
- Mảng và phép đọc/ghi mảng.
- Hàm không diễn giải (uninterpreted functions).
- Một số cấu trúc và lý thuyết khác tùy solver.

Ví dụ, thay vì mã hóa mọi con số thành nhiều bit Boolean, ta có thể khai báo biến số nguyên và viết trực tiếp điều kiện:

~~~text
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y
~~~

Solver phải tìm giá trị cho x và y sao cho các điều kiện số học cùng đúng.

### 4.1. Ví dụ bằng SMT-LIB

SMT-LIB là một định dạng ngôn ngữ phổ biến để mô tả bài toán cho SMT solver.

~~~lisp
(set-logic QF_LIA)

(declare-const x Int)
(declare-const y Int)

(assert (and (<= 0 x) (<= x 10)))
(assert (and (<= 0 y) (<= y 10)))
(assert (= (+ x y) 10))
(assert (< x y))

(check-sat)
(get-model)
~~~

Giải thích:

- QF_LIA là logic số học tuyến tính trên số nguyên, không có lượng từ.
- declare-const khai báo biến.
- assert thêm ràng buộc.
- check-sat yêu cầu kiểm tra tính thỏa mãn.
- get-model yêu cầu trả về một phép diễn giải thỏa công thức nếu có nghiệm.

Một nghiệm hợp lệ có thể là x = 0, y = 10. Solver có thể trả về nghiệm khác, chẳng hạn x = 4, y = 6, vì công thức cho phép nhiều nghiệm.

### 4.2. Thêm một ràng buộc có thể làm bài toán vô nghiệm

Nếu thêm:

~~~lisp
(assert (> x 4))
~~~

vào mô hình số nguyên trên, bài toán trở thành UNSAT.

Lý do:

- x là số nguyên và x > 4 nên x ít nhất bằng 5.
- x + y = 10 nên y không lớn hơn 5.
- Điều kiện x < y không thể đồng thời đúng.

Ví dụ này cho thấy một thay đổi nhỏ trong mô hình có thể làm tập nghiệm biến mất. Khi bài toán đột ngột chuyển từ SAT sang UNSAT, cần kiểm tra các ràng buộc mới và mối quan hệ giữa chúng.

## 5. Các lý thuyết thường gặp trong SMT

SMT không chỉ là SAT có thêm số học. Mỗi lý thuyết có ngữ nghĩa và thủ tục quyết định riêng.

| Lý thuyết | Mô tả | Ví dụ sử dụng |
|---|---|---|
| Linear Integer Arithmetic (LIA) | Số nguyên với biểu thức tuyến tính | Ngân sách, số lượng, lịch làm việc |
| Linear Real Arithmetic (LRA) | Số thực với biểu thức tuyến tính | Tỷ lệ, thời lượng, phân bổ liên tục |
| Bit-vector | Số bit có độ rộng cố định | Thanh ghi, phép toán mức máy, mã hóa nhị phân |
| Arrays | Mảng với phép đọc và ghi | Mô hình bộ nhớ hoặc cấu trúc tra cứu |
| Uninterpreted Functions (UF) | Hàm chỉ có các quy tắc đồng nhất cơ bản | Ràng buộc quan hệ giữa các thành phần khi chưa cần định nghĩa hàm |
| Strings / sequences | Chuỗi và dãy, nếu solver hỗ trợ | Kiểm tra định dạng hoặc điều kiện chuỗi |

Không phải solver nào cũng hỗ trợ mọi lý thuyết, hoặc hỗ trợ với cùng mức độ đầy đủ và hiệu năng. Cần chọn logic phù hợp với biểu thức trong mô hình và kiểm tra tài liệu của solver.

### 5.1. Số nguyên khác số thực

Với biến Int:

~~~text
x + y = 10
x < y
~~~

x và y chỉ nhận số nguyên.

Với biến Real, x và y có thể nhận số thập phân. Một ràng buộc như x > 4 cùng x + y = 10 và x < y có thể có nghiệm thực, ví dụ x = 4.5 và y = 5.5, dù phiên bản số nguyên tương ứng có thể vô nghiệm khi thêm các điều kiện khác.

Chọn sai miền giá trị có thể làm thay đổi tập nghiệm. Nếu nghiệp vụ là số lượng sản phẩm, số nhân viên hoặc số ca làm, thường phải dùng số nguyên. Nếu là tỷ lệ hoặc thời gian liên tục, số thực có thể phù hợp hơn.

### 5.2. Bit-vector không giống số nguyên toán học

Bit-vector biểu diễn một giá trị bằng số bit cố định, ví dụ 8 bit hoặc 32 bit. Phép cộng có thể tuân theo số học modulo theo độ rộng, tức phần tràn được xử lý theo ngữ nghĩa bit-vector.

Ví dụ, cộng hai giá trị 8 bit có thể tạo kết quả quay vòng thay vì một số nguyên không giới hạn. Điều này phù hợp khi mô hình hành vi phần cứng hoặc kiểu số nguyên máy, nhưng không phù hợp nếu ta muốn số học toán học không tràn.

Trong SMT-LIB, các phép toán bit-vector có các toán tử riêng như bvadd; không nên nhầm với phép cộng số nguyên +.

### 5.3. Lượng từ và giới hạn của solver

Một số công thức SMT có lượng từ như FORALL hoặc EXISTS. Chúng biểu đạt điều kiện tổng quát trên một miền giá trị, nhưng có thể khó giải hơn công thức không lượng từ.

Nhiều logic SMT không có lượng từ được hỗ trợ tốt với các thủ tục quyết định chuyên biệt. Với lượng từ, solver có thể cần heuristic, instantiation hoặc thủ tục không đầy đủ cho một số lý thuyết. Kết quả UNKNOWN có thể xuất hiện.

Nếu mô hình có thể diễn đạt bằng miền hữu hạn và ràng buộc tường minh, đôi khi cách mã hóa đó dễ giải và dễ kiểm thử hơn. Tuy nhiên, việc mở rộng hữu hạn có thể làm mô hình lớn lên; cần cân nhắc.

## 6. SMT solver hoạt động như thế nào?

Một cách tiếp cận phổ biến là DPLL(T): kết hợp bộ giải SAT với các bộ giải lý thuyết (theory solver).

Ở mức khái niệm:

1. Công thức được phân tích thành phần Boolean và các biểu thức thuộc lý thuyết.
2. SAT solver xem xét các tổ hợp đúng/sai của các biểu thức.
3. Theory solver kiểm tra các lựa chọn đó có nhất quán theo lý thuyết hay không.
4. Nếu có mâu thuẫn, thông tin xung đột được đưa trở lại SAT solver.
5. Solver tiếp tục tìm tổ hợp khác cho đến khi tìm được model hoặc chứng minh không thể có model theo logic đang giải.

Ví dụ:

~~~text
x > 5
x < 3
~~~

Hai biểu thức có thể được xem như hai literal Boolean. SAT solver có thể chọn cả hai là TRUE, nhưng theory solver cho số nguyên hoặc số thực phát hiện chúng mâu thuẫn.

Theory solver có thể truyền thêm hệ quả. Chẳng hạn từ x = y và x > 5, solver có thể suy ra y > 5.

Cách kết hợp này giúp SMT xử lý cấu trúc dữ liệu và số học ở mức cao hơn, trong khi vẫn tận dụng kỹ thuật tìm kiếm Boolean của SAT.

## 7. Model, nghiệm và giải thích kết quả

Trong SAT/SMT, **model** là một phép diễn giải cho các biến và ký hiệu sao cho công thức trở thành đúng. Model không nhất thiết là một đối tượng dữ liệu được lưu trong ứng dụng; nó là nghiệm của biểu thức logic.

Ví dụ:

~~~text
x = 4
y = 6
~~~

là một model của hệ ràng buộc:

~~~text
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y
~~~

Một mô hình có thể có nhiều nghiệm. Nếu ứng dụng chỉ cần một nghiệm, solver có thể trả về một nghiệm bất kỳ theo chiến lược của nó. Nếu cần nghiệm tốt nhất, phải đưa mục tiêu tối ưu vào mô hình.

### 7.1. Kiểm tra model độc lập

Sau khi nhận model, ứng dụng nên kiểm tra các điều kiện quan trọng bằng logic độc lập hoặc validator miền nghiệp vụ:

- Giá trị có nằm trong miền cho phép không?
- Tất cả ràng buộc cứng có được thỏa không?
- Các giá trị có đúng đơn vị và kiểu dữ liệu không?
- Có điều kiện nào chưa được đưa vào mô hình không?
- Có quy tắc nghiệp vụ nào chỉ được kiểm tra ở tầng ứng dụng không?

Solver chỉ bảo đảm các biểu thức đã được đưa vào mô hình. Nó không biết những yêu cầu chưa được mã hóa.

### 7.2. UNSAT core

Một số SMT solver có thể cung cấp **unsat core**: tập con các ràng buộc được đánh dấu, đủ để tạo ra mâu thuẫn trong công thức.

Ví dụ, một lịch làm việc có thể chứa các ràng buộc:

- Công việc A phải kết thúc trước 10 giờ.
- A bắt đầu không sớm hơn 9 giờ.
- A kéo dài 3 giờ.

Ba điều kiện này mâu thuẫn nếu thời gian được tính theo cùng đơn vị và không có ngắt quãng.

Unsat core giúp tìm nhóm ràng buộc liên quan đến mâu thuẫn. Tuy nhiên:

- Nó có thể không phải tập con nhỏ nhất.
- Nó không tự giải thích ý nghĩa nghiệp vụ của lỗi.
- Cần gắn tên hoặc nguồn gốc cho ràng buộc để thông báo có ích cho người dùng.
- Một số solver cần bật tùy chọn hoặc dùng API riêng để lấy unsat core.

### 7.3. UNKNOWN không phải UNSAT

Nếu solver hết thời gian, hết tài nguyên hoặc gặp lý thuyết chưa được hỗ trợ đầy đủ, kết quả có thể là UNKNOWN.

Không được coi UNKNOWN là không có nghiệm. Cũng không được sử dụng một nghiệm chưa được xác nhận tối ưu như thể nó đã là nghiệm tối ưu.

Ứng dụng nên phân biệt rõ SAT, UNSAT, UNKNOWN, timeout, feasible và optimal theo API solver.

## 8. Từ bài toán khả thi đến bài toán tối ưu

SAT và SMT cơ bản trả lời câu hỏi: **có tồn tại một phép gán thỏa tất cả ràng buộc không?**

Bài toán tối ưu bổ sung một hàm mục tiêu để chọn nghiệm tốt nhất trong tập nghiệm khả thi.

Ví dụ lịch làm việc có thể có hàng nghìn lịch hợp lệ. Ta có thể muốn:

- Hoàn thành sớm nhất.
- Dùng ít nhân viên nhất.
- Giảm tổng thời gian chờ.
- Giảm chi phí vận hành.
- Phân phối khối lượng công việc công bằng hơn.

Mô hình tối ưu gồm:

~~~text
Variables
Domains
Hard constraints
Objective function
~~~

Các ràng buộc xác định tập nghiệm khả thi. Hàm mục tiêu xếp hạng các nghiệm trong tập đó.

Nếu chỉ tìm một nghiệm SAT, solver không có nghĩa vụ chọn nghiệm rẻ nhất hoặc nhanh nhất.

### 8.1. Ví dụ tối thiểu hóa thời gian hoàn thành

Hai công việc:

- A kéo dài 3 đơn vị thời gian.
- B kéo dài 2 đơn vị thời gian.
- Chúng chạy trên cùng một máy nên không được chồng lấn.

Biến và ràng buộc:

~~~text
startA >= 0
startB >= 0

(startA + 3 <= startB)
    OR
(startB + 2 <= startA)

makespan >= startA + 3
makespan >= startB + 2

Minimize makespan
~~~

Nghiệm tối ưu có makespan bằng 5: hai công việc chạy nối tiếp, không có thời gian chờ. Nếu chỉ yêu cầu SAT mà không có hàm mục tiêu, solver có thể trả về lịch bắt đầu muộn hơn nhưng vẫn hợp lệ.

### 8.2. Tối ưu có thể có nhiều nghiệm tối ưu

Nếu nhiều lịch có cùng makespan bằng 5, solver có thể trả về một trong số đó. Nếu muốn ưu tiên công việc A trước B khi các nghiệm có cùng giá trị mục tiêu, cần bổ sung mục tiêu phụ hoặc ràng buộc phá hòa.

Không nên nhầm:

- **Feasible**: thỏa mọi ràng buộc.
- **Optimal**: feasible và không tồn tại nghiệm tốt hơn theo mục tiêu đã định nghĩa.
- **Unique optimum**: chỉ có một nghiệm đạt giá trị tối ưu.

Tìm được một nghiệm khả thi không chứng minh nghiệm đó tối ưu.

## 9. Ràng buộc cứng và ràng buộc mềm

Trong bài toán thực tế, không phải mọi mong muốn đều có mức bắt buộc như nhau.

- **Ràng buộc cứng** (hard constraint): bắt buộc phải thỏa. Vi phạm làm nghiệm không hợp lệ.
- **Ràng buộc mềm** (soft constraint): mong muốn được thỏa mãn nếu có thể; vi phạm tạo ra chi phí hoặc điểm phạt.

Ví dụ lập lịch:

| Điều kiện | Loại |
|---|---|
| Một nhân viên không thể làm hai ca cùng lúc | Cứng |
| Ca phải có ít nhất một người phụ trách | Cứng |
| Nhân viên thích ca sáng | Mềm |
| Hạn chế đổi ca liên tiếp | Mềm |
| Giảm tổng số giờ làm thêm | Mục tiêu hoặc ràng buộc mềm |

Nếu biến tất cả mong muốn thành hard constraint, mô hình có thể UNSAT dù vẫn tồn tại lịch làm việc chấp nhận được. Nếu biến mọi điều kiện thành soft constraint, solver có thể trả về một lịch vi phạm cả quy định bắt buộc.

Phân loại đúng là bước nghiệp vụ quan trọng trước khi chọn solver.

## 10. MaxSAT và Weighted MaxSAT

MaxSAT mở rộng SAT bằng cách tìm phép gán thỏa mãn nhiều clause nhất hoặc tối đa hóa trọng số của các clause được thỏa.

Có thể phân biệt:

- **Hard clauses**: bắt buộc phải đúng.
- **Soft clauses**: được khuyến khích đúng; nếu vi phạm sẽ chịu chi phí.
- **Weighted MaxSAT**: mỗi soft clause có trọng số; solver tối đa hóa tổng trọng số được thỏa hoặc tối thiểu hóa tổng trọng số bị vi phạm, tùy cách biểu diễn.

Ví dụ:

~~~text
Hard:
  A OR B
  NOT A OR NOT B

Soft:
  A       weight 10
  B       weight 4
~~~

Hard constraints yêu cầu chọn đúng một phương án. Soft constraints cho biết ưu tiên A hơn B. MaxSAT sẽ chọn A vì thỏa trọng số cao hơn, trong khi vẫn giữ các điều kiện cứng.

MaxSAT hữu ích khi các lựa chọn được biểu diễn bằng Boolean, chẳng hạn:

- Chọn tính năng hoặc gói dịch vụ.
- Lập lịch các nhiệm vụ có điều kiện.
- Chọn cấu hình phần cứng.
- Giải quyết các sở thích hoặc ưu tiên có thể xung đột.

Nếu chỉ có một số ràng buộc mềm, có thể dùng điểm phạt. Khi có trọng số, cần giải thích rõ ý nghĩa: trọng số 10 có phải quan trọng gấp đôi trọng số 5 không, hay chỉ thể hiện thứ tự ưu tiên tương đối?

## 11. Optimization Modulo Theories (OMT)

OMT kết hợp khả năng giải SMT với việc tối ưu một hoặc nhiều biểu thức trong các lý thuyết tương ứng.

Ví dụ, mô hình có:

~~~text
x, y là số nguyên
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y

Maximize x
~~~

Bài toán vừa phải thỏa các ràng buộc số học, vừa phải tìm giá trị x lớn nhất. Với miền số nguyên, nghiệm tối ưu là x = 4, y = 6.

OMT hữu ích khi biến và ràng buộc không chỉ là Boolean mà còn có số học, bit-vector hoặc lý thuyết khác được solver hỗ trợ.

Tùy solver, API tối ưu có thể trả về:

- Một nghiệm khả thi hiện tại.
- Giá trị mục tiêu tốt nhất đã tìm được.
- Trạng thái đã chứng minh tối ưu.
- Trạng thái chưa thể kết luận tối ưu do giới hạn thời gian hoặc tài nguyên.

Cần đọc rõ trạng thái của solver trước khi dùng kết quả cho quyết định nghiệp vụ.

## 12. MILP và CP-SAT trong bức tranh tối ưu hóa

SAT, SMT, MaxSAT và OMT không phải là các tên gọi khác nhau của cùng một thuật toán. Có nhiều họ mô hình và solver cùng giải quyết bài toán ràng buộc hoặc tối ưu.

### 12.1. Mixed Integer Linear Programming (MILP)

MILP dùng:

- Biến liên tục.
- Biến nguyên hoặc Boolean.
- Ràng buộc tuyến tính.
- Hàm mục tiêu tuyến tính.

Ví dụ:

~~~text
Minimize 5x + 3y

Subject to:
  2x + y >= 10
  x + 3y >= 12
  x >= 0
  y >= 0
  x, y are integers
~~~

MILP thường dùng các kỹ thuật như branch-and-bound, cutting planes và relaxation để tìm nghiệm tối ưu hoặc chứng minh cận.

MILP phù hợp với lập kế hoạch sản xuất, phân bổ nguồn lực, vận tải và các bài toán tối ưu tuyến tính có biến nguyên.

MILP là một họ mô hình tối ưu hóa riêng. Nó có thể liên hệ với SAT/SMT qua cách mã hóa hoặc các solver lai, nhưng không đồng nghĩa với SMT.

### 12.2. Constraint Programming và CP-SAT

Constraint Programming (CP) mô tả biến, miền giá trị và các ràng buộc. Solver dùng các thuật toán truyền ràng buộc, tìm kiếm và heuristic để thu hẹp miền hoặc thử nhánh.

CP-SAT là một hướng kết hợp SAT với constraint programming và tối ưu hóa số nguyên. Ví dụ, OR-Tools CP-SAT dùng biến Boolean và số nguyên cùng các ràng buộc chuyên biệt để giải các bài toán lập lịch, phân công và tổ hợp.

CP-SAT không phải solver SMT tổng quát. Nó có mô hình và giới hạn kiểu dữ liệu riêng; các biểu thức số nguyên phải tuân theo phạm vi và ngữ nghĩa của API.

### 12.3. So sánh khái quát

| Mô hình / solver | Biểu diễn chính | Câu hỏi điển hình |
|---|---|---|
| SAT | Biến Boolean và công thức logic | Có phép gán TRUE/FALSE thỏa mọi clause không? |
| SMT | Logic Boolean kết hợp các lý thuyết | Có giá trị số học, bit-vector, mảng... thỏa công thức không? |
| MaxSAT | Clause cứng và mềm | Làm sao thỏa tối đa các mong muốn Boolean? |
| OMT | SMT cộng hàm mục tiêu | Nghiệm thỏa lý thuyết nào tối ưu theo mục tiêu? |
| MILP | Biến liên tục/nguyên, ràng buộc tuyến tính | Phương án tuyến tính tối ưu nào thỏa giới hạn? |
| CP / CP-SAT | Biến miền hữu hạn, ràng buộc tổ hợp; CP-SAT kết hợp SAT và tối ưu số nguyên | Lịch hoặc phân công nào thỏa ràng buộc và tốt nhất? |

Không có một solver thắng trong mọi bài toán. Cấu trúc mô hình, miền giá trị, số biến, độ phức tạp ràng buộc và mục tiêu quyết định lựa chọn phù hợp.

## 13. Nhiều mục tiêu và chính sách ưu tiên

Một bài toán có thể có nhiều mục tiêu:

- Giảm chi phí.
- Rút ngắn thời gian.
- Tăng mức công bằng.
- Giảm số lần thay đổi lịch.
- Ưu tiên một số yêu cầu đặc biệt.

Có một số cách kết hợp mục tiêu.

### 13.1. Weighted sum

Gộp các mục tiêu thành một hàm có trọng số:

~~~text
Minimize:
  10 * cost
  + 3 * waiting_time
  + 2 * schedule_changes
~~~

Cách này dễ biểu diễn nhưng cần chọn trọng số cẩn thận. Nếu các đại lượng có đơn vị hoặc thang đo khác nhau, một mục tiêu có thể lấn át mục tiêu khác.

Trọng số cũng có thể làm chính sách khó giải thích với người dùng nghiệp vụ. Cần kiểm tra các kịch bản biên để biết thay đổi trọng số ảnh hưởng quyết định ra sao.

### 13.2. Lexicographic optimization

Tối ưu theo thứ tự ưu tiên:

1. Trước tiên giảm số vi phạm an toàn.
2. Trong các nghiệm tốt nhất theo mục tiêu một, giảm chi phí.
3. Nếu vẫn hòa, giảm thời gian hoàn thành.

Mục tiêu thứ hai chỉ được xét sau khi mục tiêu thứ nhất đã đạt giá trị tối ưu, thay vì đánh đổi tùy ý bằng trọng số.

### 13.3. Pareto trade-off

Một số bài toán không có một nghiệm tốt nhất duy nhất vì các mục tiêu xung đột. Ví dụ, chi phí thấp hơn có thể làm thời gian giao hàng dài hơn.

Một nghiệm Pareto tối ưu là nghiệm mà không thể cải thiện một mục tiêu mà không làm xấu ít nhất một mục tiêu khác. Khi đó, hệ thống có thể trả về tập phương án để người có thẩm quyền chọn theo chính sách hoặc hoàn cảnh.

Không nên ép mọi bài toán nhiều mục tiêu thành một con số duy nhất nếu nghiệp vụ cần nhìn thấy sự đánh đổi.

## 14. Thiết kế mô hình để solver giải được

### 14.1. Đặt tên biến theo ý nghĩa nghiệp vụ

Tên biến nên cho biết nó biểu diễn gì:

~~~text
start_time_task_A
assigned_employee_shift_3
selected_product_package
~~~

Tránh dùng tên quá ngắn hoặc mã số không có tài liệu ánh xạ. Khi solver trả model, người dùng cần hiểu được nghiệm.

### 14.2. Khai báo miền giá trị chặt chẽ

Nếu số nhân viên là số nguyên không âm và tối đa 100, hãy khai báo miền tương ứng. Miền càng phù hợp, solver càng ít phải xét các giá trị không thể xảy ra.

Không đặt giới hạn tùy tiện chỉ để solver chạy nhanh. Một bound sai có thể loại bỏ nghiệm hợp lệ.

### 14.3. Phân biệt implication và equivalence

Hai biểu thức sau khác nhau:

~~~text
A -> B
A <-> B
~~~

- Implication: nếu A đúng thì B phải đúng; B vẫn có thể đúng khi A sai.
- Equivalence: A đúng khi và chỉ khi B đúng; hai phía phải có cùng giá trị chân lý.

Khi mã hóa điều kiện nghiệp vụ, nhầm hai quan hệ này có thể tạo ra ràng buộc quá mạnh hoặc quá yếu.

### 14.4. Tránh overconstraint và underconstraint

- **Overconstraint**: thêm điều kiện không có trong nghiệp vụ, làm mất nghiệm hợp lệ hoặc khiến bài toán UNSAT.
- **Underconstraint**: bỏ sót điều kiện cần, khiến solver trả về nghiệm hợp lệ theo mô hình nhưng sai theo nghiệp vụ.

Ví dụ, lập lịch nhân viên có thể quên ràng buộc số giờ nghỉ tối thiểu. Solver vẫn tìm được lịch SAT, nhưng lịch không hợp lệ trong thực tế.

### 14.5. Giảm đối xứng khi cần

Nếu hai nhân viên có cùng kỹ năng và điều kiện, việc hoán đổi tên họ có thể tạo ra hai nghiệm tương đương. Solver có thể phải xét nhiều biến thể chỉ khác cách gán nhãn.

Symmetry breaking thêm các ràng buộc hợp lệ để loại bớt các biểu diễn tương đương, ví dụ buộc một nhân viên có ID nhỏ hơn được xét trước trong trường hợp hai người hoàn toàn tương đương.

Chỉ áp dụng khi chứng minh được việc loại đối xứng không loại mất phương án khác biệt về nghiệp vụ.

### 14.6. Gắn nguồn gốc cho ràng buộc

Mỗi ràng buộc nên có thể truy về yêu cầu hoặc chính sách tạo ra nó. Điều này hỗ trợ:

- Giải thích vì sao một nghiệm được chọn.
- Phân tích UNSAT core.
- Xác định yêu cầu gây mâu thuẫn.
- Kiểm tra thay đổi chính sách.
- Audit và tái hiện kết quả.

Một mô hình có hàng nghìn ràng buộc vô danh rất khó bảo trì.

## 15. Kiểm thử và xác minh mô hình

### 15.1. Kiểm thử tính đúng của encoding

Tạo các trường hợp nhỏ có thể tính kết quả bằng tay. So sánh tập nghiệm của mô hình với kết quả kỳ vọng.

Ví dụ chọn đúng một trong hai phương án:

| Đầu vào | Kết quả mong đợi |
|---|---|
| A và B đều được phép | Có hai nghiệm: chọn A hoặc B |
| A bị cấm, B được phép | Chỉ còn nghiệm chọn B |
| Cả A và B bị cấm | UNSAT |
| Bắt buộc chọn cả hai nhưng không được chọn đồng thời | UNSAT |

Những trường hợp nhỏ giúp phát hiện lỗi encoding trước khi chạy mô hình lớn.

### 15.2. Kiểm tra model bằng validator độc lập

Khi solver trả về model, kiểm tra lại các điều kiện nghiệp vụ bằng một validator độc lập. Không nên dùng lại nguyên xi cùng đoạn mã tạo ràng buộc làm validator vì cùng một lỗi có thể xuất hiện ở cả hai phía.

Validator nên kiểm tra các bất biến quan trọng:

- Không có hai công việc trùng tài nguyên cùng thời điểm.
- Tổng phân bổ không vượt năng lực.
- Mọi yêu cầu bắt buộc đều được đáp ứng.
- Các giá trị nằm trong miền và đúng đơn vị.
- Mục tiêu được tính lại từ kết quả thực tế.

### 15.3. Kiểm thử trạng thái solver

Ứng dụng nên xử lý riêng:

- SAT với model hợp lệ.
- UNSAT với thông tin giải thích nếu có.
- UNKNOWN.
- Timeout hoặc hủy do giới hạn tài nguyên.
- Feasible nhưng chưa chứng minh optimal.
- Optimal đã được chứng minh.
- Unbounded nếu mô hình tối ưu không có cận phù hợp và solver hỗ trợ trạng thái này.

Không biến mọi trạng thái khác SAT thành “không có phương án”. UNKNOWN và timeout không chứng minh bài toán vô nghiệm.

### 15.4. Kiểm thử độ nhạy

Thay đổi một số tham số đầu vào:

- Tăng số nhiệm vụ.
- Giảm năng lực tài nguyên.
- Thay đổi thời hạn.
- Thêm một ràng buộc cứng.
- Thay đổi trọng số mục tiêu.
- Cho phép hoặc cấm một lựa chọn.

Quan sát xem trạng thái SAT/UNSAT, thời gian giải và nghiệm tối ưu thay đổi thế nào. Đây là cách phát hiện mô hình quá nhạy hoặc một ràng buộc bị thiếu.

### 15.5. Theo dõi hiệu năng

Ghi nhận:

- Số biến và số ràng buộc.
- Thời gian preprocessing và solving.
- Số quyết định, xung đột hoặc node tìm kiếm nếu solver cung cấp.
- Trạng thái kết quả.
- Giá trị mục tiêu và cận tối ưu.
- Bộ nhớ và thời gian timeout.
- Phiên bản solver cùng cấu hình.

Khi so sánh hai mô hình, phải dùng cùng dữ liệu, cùng giới hạn tài nguyên và cùng điều kiện dừng.

## 16. Những hiểu lầm thường gặp

**“SAT và SMT là cùng một thứ.”** Không hoàn toàn. SAT làm việc với công thức Boolean; SMT mở rộng bằng các lý thuyết như số học, bit-vector và mảng.

**“SAT trả về phương án tốt nhất.”** Không đúng. SAT cơ bản chỉ cần tìm một phép gán thỏa mãn. Muốn tối ưu phải có mô hình và hàm mục tiêu.

**“UNSAT nghĩa là solver không chạy được.”** Không đúng. UNSAT là kết luận không tồn tại nghiệm trong mô hình. UNKNOWN hoặc timeout mới là trường hợp chưa kết luận được.

**“Model solver trả về là duy nhất.”** Không đúng. Có thể có nhiều model cùng thỏa ràng buộc.

**“Thêm càng nhiều ràng buộc thì solver càng nhanh.”** Không luôn đúng. Ràng buộc đúng và có ích có thể giúp thu hẹp tìm kiếm; ràng buộc dư thừa hoặc mã hóa phức tạp có thể làm tăng chi phí.

**“Số nguyên và số thực có thể thay thế cho nhau.”** Không đúng. Miền giá trị và ngữ nghĩa số học khác nhau, nên tập nghiệm có thể thay đổi.

**“MaxSAT, OMT và MILP chỉ khác tên.”** Không đúng. Chúng có cách biểu diễn, ngữ nghĩa và họ thuật toán khác nhau.

**“Solver tìm được model nghĩa là nghiệp vụ đã đúng.”** Không đúng. Solver chỉ giải những gì được mã hóa. Ràng buộc bị bỏ sót hoặc mã hóa sai vẫn có thể tạo ra model hợp lệ nhưng không dùng được.

**“Một nghiệm feasible là nghiệm optimal.”** Không đúng. Muốn kết luận optimal phải có chứng nhận hoặc trạng thái tối ưu theo hợp đồng solver.

## 17. Quy trình chọn mô hình và solver

Khi bắt đầu một bài toán mới, hãy đi theo các bước:

1. **Xác định câu hỏi**: chỉ cần biết có phương án hay cần phương án tốt nhất?
2. **Xác định biến**: giá trị nào cần tìm, kiểu gì và miền nào?
3. **Viết ràng buộc cứng**: các điều kiện bắt buộc phải đúng.
4. **Phân loại mong muốn mềm**: điều kiện nào có thể vi phạm và chi phí vi phạm là gì?
5. **Chọn mô hình**:
   - Boolean thuần và clause: cân nhắc SAT.
   - Boolean kết hợp số học hoặc lý thuyết dữ liệu: cân nhắc SMT.
   - Boolean với ưu tiên mềm: cân nhắc MaxSAT.
   - SMT có hàm mục tiêu: cân nhắc OMT.
   - Tuyến tính với biến nguyên/liên tục: cân nhắc MILP.
   - Lập lịch và ràng buộc tổ hợp miền hữu hạn: cân nhắc CP hoặc CP-SAT.
6. **Mã hóa mô hình**: đặt tên biến, giới hạn miền và gắn nguồn gốc cho ràng buộc.
7. **Giải bài toán nhỏ trước**: kiểm tra SAT/UNSAT và model bằng tay.
8. **Chạy solver trên dữ liệu đại diện**: theo dõi thời gian, bộ nhớ và trạng thái.
9. **Xác minh nghiệm độc lập**: kiểm tra các bất biến nghiệp vụ.
10. **Xử lý kết quả chưa kết luận**: UNKNOWN, timeout hoặc feasible chưa optimal phải được thể hiện rõ cho ứng dụng.
11. **Lưu dấu vết**: dữ liệu đầu vào, phiên bản mô hình, solver, cấu hình và mục tiêu để tái hiện kết quả.

## Kết luận

SAT kiểm tra khả năng thỏa mãn công thức Boolean. SMT mở rộng mô hình bằng các lý thuyết như số nguyên, số thực, bit-vector và mảng. Các mô hình tối ưu hóa bổ sung hàm mục tiêu để chọn phương án tốt nhất trong tập nghiệm khả thi.

MaxSAT xử lý các mong muốn Boolean có trọng số; OMT tối ưu biểu thức trong mô hình SMT; MILP và CP-SAT giải các lớp bài toán tối ưu tổ hợp theo mô hình và thuật toán riêng. Chọn công cụ phù hợp phụ thuộc vào kiểu biến, dạng ràng buộc, mục tiêu và quy mô dữ liệu.

Chất lượng lời giải bắt đầu từ chất lượng mô hình. Hãy xác định đúng miền biến, phân biệt ràng buộc cứng và mềm, tránh điều kiện thừa hoặc thiếu, hiểu trạng thái SAT/UNSAT/UNKNOWN và xác minh model bằng các quy tắc nghiệp vụ độc lập. Khi đó solver mới trở thành một engine đáng tin cậy để biến mô tả khai báo thành phương án có thể kiểm chứng.
