# Kiểm tra trường hợp không có nghiệm, nhiều nghiệm hoặc đặc tả mâu thuẫn

## 1. Vì sao phải kiểm thử số lượng nghiệm?

Một đặc tả khai báo mô tả điều kiện, quan hệ, quy tắc hoặc giới hạn mà kết quả phải thỏa mãn. Người viết thường quan tâm kết quả có đúng hay không, nhưng một câu hỏi quan trọng khác là: có bao nhiêu kết quả thỏa mãn đặc tả?

Một tập ràng buộc có thể:

- Không có nghiệm nào.
- Có đúng một nghiệm.
- Có nhiều nghiệm hữu hạn.
- Có vô số nghiệm.
- Có nghiệm nhưng bộ giải không thể kết luận trong ngân sách hiện tại.

Mỗi trường hợp mang một ý nghĩa khác nhau. Không có nghiệm có thể báo hiệu đặc tả mâu thuẫn hoặc dữ liệu đầu vào không hợp lệ. Nhiều nghiệm có thể là chủ ý, hoặc cho thấy đặc tả thiếu một điều kiện quyết định. Một bộ giải hết thời gian không chứng minh bài toán vô nghiệm.

Kiểm thử cần xác nhận cả tính khả thi, số lượng nghiệm theo ý nghĩa nghiệp vụ và khả năng giải thích khi đặc tả không thể được đáp ứng.

## 2. Đừng nhầm kết quả truy vấn rỗng với bài toán vô nghiệm

Trong SQL, một truy vấn trả về zero rows thường chỉ có nghĩa không có bản ghi nào trong snapshot hiện tại thỏa điều kiện:

~~~sql
SELECT id
FROM orders
WHERE status = 'PAID'
  AND total > 1000000;
~~~

Kết quả rỗng không chứng minh schema, constraint hoặc toàn bộ hệ thống mâu thuẫn. Có thể đơn giản là chưa có đơn hàng phù hợp.

Trong bài toán constraint, câu hỏi khác là có tồn tại assignment nào cho các biến sao cho tất cả ràng buộc đều đúng hay không.

Ví dụ:

~~~text
x is an integer
x >= 10
x <= 20
~~~

Tập ràng buộc này có nghiệm dù một bảng dữ liệu đang truy vấn có thể không chứa row nào thỏa điều kiện tương tự.

Luôn xác định đang kiểm thử:

- Số row của một truy vấn trên dữ liệu hiện có.
- Số đáp án được suy ra từ cơ sở tri thức.
- Số assignment thỏa tập constraint.
- Số phương án tối ưu theo một objective.

Đó là các loại kết quả khác nhau.

## 3. Mô hình hóa bài toán bằng miền và ràng buộc

Gọi D là miền giá trị hợp lệ của các biến, C là tập ràng buộc. Một nghiệm là một assignment cho mọi biến sao cho tất cả hard constraints trong C đều đúng.

Có thể mô tả:

\[
M = \{a \in D \mid \forall c \in C,\ c(a)=true\}
\]

Trong đó M là tập các model/solution thỏa đặc tả.

Số nghiệm phụ thuộc vào:

- Miền của từng biến.
- Kiểu dữ liệu và đơn vị.
- Các hard constraints.
- Những biến được xem là quyết định nghiệp vụ.
- Cách phân biệt hai nghiệm.

Nếu một biến được khai báo là số nguyên trong đoạn 1 đến 5, miền chỉ có năm giá trị. Nếu biến là số thực không bị giới hạn, miền có thể vô hạn.

Không thể kết luận có một hay nhiều nghiệm nếu miền và cách phân biệt nghiệm chưa được xác định.

## 4. Ba trường hợp cơ bản: zero, one và many

| Số nghiệm | Thuật ngữ | Câu hỏi kiểm thử |
| --- | --- | --- |
| 0 | Unsatisfiable / infeasible | Có ràng buộc nào khiến không thể đáp ứng đồng thời? |
| 1 | Unique solution | Nghiệm có duy nhất theo các biến nghiệp vụ không? |
| Nhiều hơn 1 | Multiple solutions | Nhiều phương án là chủ ý hay do thiếu ràng buộc? |

Nếu miền vô hạn, số nghiệm có thể vô hạn. Nếu bộ giải dừng do timeout, kết quả có thể là UNKNOWN thay vì một trong ba kết luận trên.

Một test suite tốt cần có fixture cho cả ba cardinality và ít nhất một trường hợp solver không thể kết luận trong giới hạn, nếu hệ thống có xử lý trạng thái đó.

## 5. Ví dụ xuyên suốt: phân công nhân sự trực

Một nhóm có ba nhân viên: An, Bình và Chi. Cần chọn người trực ngày thứ Hai:

- Mỗi ca có đúng một người.
- An không thể trực thứ Hai.
- Bình có thể trực.
- Chi có thể trực.

Đặc tả:

~~~text
on_call in {AN, BINH, CHI}
on_call != AN
~~~

Ở đây on_call là một biến enum đơn trị, nên mỗi assignment đã chọn đúng một nhân viên. Nếu mô hình dùng ba biến Boolean selected[AN], selected[BINH], selected[CHI], khi đó mới cần ràng buộc tổng số biến true bằng 1.

Hai nghiệm hợp lệ:

~~~text
on_call = BINH
on_call = CHI
~~~

Đây là trường hợp nhiều nghiệm. Nếu nghiệp vụ yêu cầu bất kỳ nhân viên đủ điều kiện nào cũng được, nhiều nghiệm là hợp lệ. Nếu cần một lịch duy nhất để gửi thông báo, đặc tả còn thiếu quy tắc chọn.

Không nên gọi nhiều nghiệm là lỗi trước khi biết hợp đồng nghiệp vụ yêu cầu một phương án hay cho phép nhiều phương án.

## 6. Tính khả thi (satisfiability)

Một tập hard constraints là satisfiable nếu tồn tại ít nhất một assignment thỏa tất cả ràng buộc.

Ví dụ:

~~~text
age >= 18
age <= 65
age is an integer
~~~

Có nhiều nghiệm. Một model như age = 30 là bằng chứng rằng tập ràng buộc có nghiệm.

Một tập constraints là unsatisfiable nếu không có assignment nào trong miền đã khai báo thỏa tất cả ràng buộc.

~~~text
age >= 70
age <= 65
~~~

Không có số nào đồng thời thỏa hai điều kiện trên.

SAT/UNSAT là kết luận về mô hình và miền được đưa cho solver. Nếu domain model thiếu giả định hoặc schema sai, solver vẫn có thể đưa ra kết luận chính xác cho một mô hình sai với thực tế.

## 7. Một model là bằng chứng có nghiệm, không phải bằng chứng duy nhất

Khi solver trả về SAT và một assignment, nó đã cung cấp một witness:

~~~text
age = 30
~~~

Assignment đó chứng minh có ít nhất một nghiệm nếu được kiểm tra lại trên toàn bộ constraints.

Nó không chứng minh chỉ có một nghiệm. Để xác định uniqueness, cần tìm xem có assignment khác theo các biến nghiệp vụ hay không.

Một API chỉ trả về nghiệm đầu tiên có thể che giấu nhiều nghiệm. Vì vậy kiểm thử không nên suy ra tính duy nhất từ việc solver trả đúng một model trong lần gọi đầu.

## 8. Nhiều nghiệm có thể là hợp lệ

Một đặc tả có thể cố ý mô tả một tập phương án:

~~~text
meeting_room in {ROOM_A, ROOM_B, ROOM_C}
capacity(meeting_room) >= attendees
has_projector(meeting_room)
~~~

Nếu cả ROOM_A và ROOM_C đều thỏa, hai nghiệm có thể đều hợp lệ.

Ứng dụng có thể:

- Hiển thị mọi phương án để người dùng chọn.
- Chọn một phương án theo tiêu chí phụ.
- Tối ưu chi phí hoặc khoảng cách.
- Giữ toàn bộ nghiệm cho bước lập kế hoạch tiếp theo.

Không tự ý thêm ràng buộc để ép còn một nghiệm nếu nghiệp vụ thực sự cần lựa chọn.

## 9. Nhiều nghiệm cũng có thể cho thấy đặc tả thiếu ràng buộc

Giả sử nghiệp vụ yêu cầu:

“Chọn một phòng họp gần nhóm nhất, đủ chỗ và có máy chiếu.”

Đặc tả chỉ có:

~~~text
capacity(room) >= attendees
has_projector(room)
~~~

Không có biến hoặc constraint biểu diễn khoảng cách. Solver có thể trả về mọi phòng đủ điều kiện, nhưng không thể biết “gần nhất” nghĩa là gì.

Nhiều nghiệm trong trường hợp này là dấu hiệu thiếu một phần ý định nghiệp vụ. Cần bổ sung:

- Vị trí của nhóm.
- Đơn vị đo khoảng cách.
- Hàm hoặc dữ liệu khoảng cách.
- Quy tắc xử lý khi nhiều phòng đồng hạng.

Đặc tả chỉ có thể kiểm tra điều nó đã mô tả. Solver không thể tự suy đoán ý định còn thiếu.

## 10. Phân biệt nhiều model kỹ thuật với nhiều kết quả nghiệp vụ

Một solver có thể dùng biến phụ trợ để mã hóa ràng buộc. Hai model có thể khác biến phụ trợ nhưng cùng biểu diễn một quyết định nghiệp vụ.

Ví dụ:

~~~text
business variable:
  assigned_room = ROOM_A

auxiliary variable:
  route_encoding = 0
~~~

và:

~~~text
business variable:
  assigned_room = ROOM_A

auxiliary variable:
  route_encoding = 1
~~~

Nếu hai assignment đều cho cùng quyết định assigned_room, nghiệp vụ có thể xem đó là một kết quả.

Do đó phải xác định uniqueness trên:

- Toàn bộ model, hay
- Projection gồm các biến quyết định nghiệp vụ.

Nếu mục tiêu là một phương án phân công duy nhất, uniqueness cần được kiểm tra trên các biến phân công, không nhất thiết trên mọi biến nội bộ.

## 11. Kiểm tra uniqueness bằng lần giải thứ hai

Một cách tổng quát để kiểm tra uniqueness:

1. Giải constraints C và nhận model M1.
2. Tạo blocking constraint loại đúng assignment nghiệp vụ của M1.
3. Giải lại C cùng blocking constraint.
4. Nếu lần hai UNSAT, nghiệm nghiệp vụ là duy nhất.
5. Nếu lần hai SAT, tồn tại ít nhất một nghiệm nghiệp vụ khác.
6. Nếu lần hai UNKNOWN hoặc TIMEOUT, chưa thể kết luận duy nhất.

Giả sử biến nghiệp vụ là x, y, z và nghiệm đầu là:

~~~text
x = 2
y = 5
z = RED
~~~

Blocking constraint:

~~~text
x != 2 OR y != 5 OR z != RED
~~~

Constraint này yêu cầu nghiệm tiếp theo khác ít nhất một biến nghiệp vụ.

Nếu chỉ block biến phụ trợ, solver có thể trả một model khác nhưng cùng phương án nghiệp vụ.

## 12. Đếm tất cả nghiệm có thể rất tốn kém

Kiểm tra có ít nhất hai nghiệm thường chỉ cần tìm model thứ hai. Đếm toàn bộ model có thể khó hơn nhiều, đặc biệt khi miền lớn hoặc vô hạn.

Các mức câu hỏi:

- Có ít nhất một nghiệm không?
- Có ít nhất hai nghiệm nghiệp vụ không?
- Có đúng một nghiệm nghiệp vụ không?
- Có tối đa N nghiệm không?
- Có chính xác bao nhiêu nghiệm?

Không cần đếm hết nếu hợp đồng chỉ yêu cầu uniqueness. Dừng sau model thứ hai thường đủ để chứng minh “nhiều hơn một”.

Nếu cần đếm số nghiệm chính xác, phải xác định miền hữu hạn và giới hạn tài nguyên. Với miền vô hạn, khái niệm đếm cần một cách diễn giải khác.

## 13. Đặc tả thiếu ràng buộc (underconstrained)

Một đặc tả underconstrained cho phép nhiều hành vi hoặc kết quả hơn dự định.

Ví dụ:

~~~text
discount_rate >= 0
~~~

Nếu discount_rate là số thực không giới hạn trên, mọi giá trị không âm đều được chấp nhận, kể cả 1000.

Nếu nghiệp vụ chỉ cho phép giảm từ 0% đến 30%, đặc tả thiếu:

~~~text
0 <= discount_rate
discount_rate <= 0.30
~~~

Underconstraint không phải lúc nào cũng là lỗi solver. Nó thường là lỗi chất lượng yêu cầu hoặc mô hình domain.

## 14. Đặc tả quá chặt (overconstrained)

Một đặc tả overconstrained đặt nhiều điều kiện đến mức loại bỏ mọi nghiệm hoặc loại bỏ những phương án hợp lệ.

Ví dụ:

~~~text
temperature >= 20
temperature <= 25
temperature >= 27
~~~

Không có giá trị nào thỏa cả ba điều kiện.

Overconstraint có thể xuất phát từ:

- Hai yêu cầu mâu thuẫn.
- Giới hạn mặc định sai.
- Đơn vị không thống nhất.
- Điều kiện cũ chưa được gỡ bỏ.
- Constraint được áp dụng cho sai nhóm đối tượng.
- Một điều kiện optional bị hiểu thành bắt buộc.

Solver có thể chứng minh UNSAT, nhưng cần thêm diagnostics để người viết biết phần nào gây mâu thuẫn.

## 15. Mâu thuẫn trực tiếp và mâu thuẫn gián tiếp

Mâu thuẫn trực tiếp dễ nhận ra:

~~~text
x > 10
x <= 10
~~~

Mâu thuẫn gián tiếp có thể đi qua nhiều quan hệ:

~~~text
A requires B
B requires C
C excludes A
A must be true
~~~

Không có cách chọn trạng thái A/B/C để thỏa cả ba.

Một ví dụ phân công:

~~~text
An must work Monday.
An is unavailable Monday.
~~~

Nhưng mâu thuẫn có thể ẩn trong dữ liệu:

~~~text
An is available Monday and unavailable Tuesday through Friday.
An is unavailable Monday through Friday.
~~~

Hai điều kiện availability về thứ Hai mâu thuẫn trực tiếp; các điều kiện còn lại cho thấy xung đột có thể đến từ nhiều nguồn dữ liệu hoặc policy khác nhau.

Kiểm thử cần cả ví dụ đơn giản lẫn các mâu thuẫn phát sinh từ tổ hợp nhiều constraint.

## 16. Phân biệt hard constraint và soft constraint

Hard constraint bắt buộc phải thỏa. Soft constraint thể hiện mong muốn có thể bị vi phạm với một mức phạt.

Ví dụ lịch trực:

Hard:

~~~text
An cannot work Monday.
Each shift has exactly one person.
~~~

Soft:

~~~text
Prefer not to assign the same person on consecutive days.
Prefer fewer total shifts for An.
~~~

Nếu coi soft constraint là hard constraint, hệ thống có thể báo vô nghiệm dù nghiệp vụ cho phép phương án ít lý tưởng hơn.

Soft constraints thường được mô hình hóa thành penalty hoặc objective. Cần công bố mức ưu tiên và cách so sánh các phương án.

## 17. Feasibility khác với optimization

Bài toán feasibility hỏi có phương án nào thỏa hard constraints không.

Bài toán optimization hỏi trong các phương án hợp lệ, phương án nào tối thiểu hoặc tối đa một objective.

Ví dụ:

~~~text
Hard:
  room.capacity >= attendees
  room.has_projector = true

Objective:
  minimize distance(team_location, room)
~~~

Nếu không có phòng thỏa hard constraints, bài toán infeasible. Nếu có phòng nhưng objective có thể giảm mãi mà không đạt giá trị nhỏ nhất, bài toán tối ưu có thể unbounded hoặc không có optimum tùy miền.

Nếu nhiều phương án cùng đạt objective tốt nhất, có nhiều optimal solutions dù bài toán đã được tối ưu thành công.

## 18. Feasible, optimal, unbounded và infeasible

Với bài toán tối ưu, cần phân biệt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Feasible | Có ít nhất một phương án thỏa hard constraints |
| Optimal | Đã tìm và chứng minh giá trị objective tốt nhất |
| Feasible but not proven optimal | Có phương án, nhưng chưa chứng minh tối ưu |
| Infeasible | Không có phương án thỏa hard constraints |
| Unbounded | Objective có thể cải thiện vô hạn theo hướng tối ưu |
| Unknown/timeout | Chưa đủ cơ sở kết luận |

Một solver tìm được incumbent tốt trước timeout không đồng nghĩa đã chứng minh optimal. API cần trả cả solution và trạng thái chứng minh nếu caller cần biết chất lượng bảo đảm.

## 19. Miền biến là một phần của đặc tả

Hai tập ràng buộc giống nhau có thể cho kết luận khác nếu miền biến khác.

Ví dụ:

~~~text
x > 0
x < 1
~~~

Nếu x là số thực, có vô số nghiệm. Nếu x là số nguyên, không có nghiệm.

Tương tự:

~~~text
quantity >= 1
quantity <= 3
~~~

Nếu quantity là số nguyên, có ba giá trị. Nếu là số thực, có vô số giá trị.

Luôn khai báo:

- Integer, real, decimal, Boolean, enum hay string.
- Miền hữu hạn hay vô hạn.
- Giới hạn min/max.
- Đơn vị.
- Nullability.
- Quy tắc làm tròn và overflow nếu có số học.

## 20. Kiểm tra đơn vị và kiểu dữ liệu

Ràng buộc có thể mâu thuẫn giả tạo nếu các đại lượng không cùng đơn vị:

~~~text
distance <= 5
distance is measured in kilometers
~~~

Một nguồn dữ liệu lại cung cấp distance bằng meters. Nếu không chuẩn hóa, giá trị 4000 có thể bị hiểu là 4000 km thay vì 4 km.

Các phép so sánh cần cùng dimension:

- Meter với kilometer có thể chuyển đổi.
- Kilogram với gram có thể chuyển đổi.
- Money USD với VND không thể đổi chỉ bằng hệ số cố định nếu cần tỷ giá theo thời điểm.
- Duration với Instant không thể so sánh trực tiếp.

Type checker nên phát hiện mismatch trước khi solver chạy. Kiểm thử cần có unit conversion và boundary values.

## 21. Null, missing và miền giá trị

Một biến có thể:

- Bắt buộc có giá trị.
- Có giá trị null.
- Không xuất hiện trong input.
- Có giá trị mặc định.

Đây là các trường hợp khác nhau.

Ví dụ nếu age bị thiếu, không thể tự coi age = 0 trừ khi schema quy định như vậy.

Với SQL, predicate trên NULL có thể tạo UNKNOWN. Với constraint solver, null có thể được mô hình hóa thành một giá trị domain riêng hoặc bằng một Boolean presence variable.

Đặc tả cần nói rõ:

- Null có thuộc miền không?
- Missing có bị từ chối ở validation không?
- Constraint có áp dụng khi field absent không?
- Unknown có được xem là false, invalid hay một trạng thái riêng?

## 22. Ràng buộc số học và biên

Các lỗi biên thường tạo nghiệm thiếu hoặc vô nghiệm:

~~~text
age > 18
~~~

khác:

~~~text
age >= 18
~~~

Tương tự:

- Khoảng đóng [a, b].
- Khoảng mở (a, b).
- Khoảng nửa mở [a, b).
- Số nguyên so với số thực.
- Phép chia nguyên so với phép chia thập phân.
- Overflow và precision.

Test nên có giá trị ngay dưới, đúng bằng và ngay trên mỗi biên.

## 23. Ràng buộc quan hệ và cardinality

Nhiều đặc tả không chỉ giới hạn một biến mà giới hạn quan hệ giữa các biến:

~~~text
start_time < end_time
employee != reviewer
sum(allocated_hours) <= weekly_capacity
exactly_one(selected_option)
~~~

Các toán tử cardinality cần được định nghĩa:

- At least one.
- At most one.
- Exactly one.
- At least N.
- At most N.

Ví dụ exactly_one thường tương đương ít nhất một và nhiều nhất một. Nếu chỉ viết at_most_one, trường hợp không chọn ai vẫn hợp lệ.

Trong biểu thức exactly_one(selected_option), selected_option được hiểu là một tập biến Boolean, mỗi biến biểu thị một lựa chọn có được bật hay không.

Kiểm thử phải tạo trường hợp 0, 1 và 2 phần tử được chọn để phát hiện thiếu điều kiện.

## 24. Ví dụ phân công có mâu thuẫn

Giả sử ba nhân viên An, Bình, Chi có thể trực một ca. Đặc tả:

~~~text
on_call in {AN, BINH, CHI}
on_call != AN
on_call != BINH
on_call != CHI
~~~

on_call là biến enum đơn trị. Ba điều kiện loại trừ loại bỏ toàn bộ giá trị miền nên không còn assignment nào.

Không có nghiệm.

Đây là mâu thuẫn thực sự giữa miền và các điều kiện, không phải do solver chưa tìm đủ lâu.

## 25. Ví dụ phân công nhiều nghiệm

Nếu chỉ có:

~~~text
on_call in {AN, BINH, CHI}
on_call != AN
~~~

thì:

~~~text
on_call = BINH
on_call = CHI
~~~

đều hợp lệ.

Nếu hệ thống yêu cầu một phương án, cần thêm một tiêu chí:

~~~text
prefer employee with fewer assigned shifts
~~~

hoặc quy tắc tie-break ổn định. Không nên dùng thứ tự ngẫu nhiên của collection để tạo ra một kết quả tưởng như duy nhất.

## 26. Ví dụ thiếu ràng buộc về tính công bằng

Giả sử cần phân công 5 ca cho 3 nhân viên. Đặc tả chỉ yêu cầu:

~~~text
each shift has exactly one employee
employee is available for assigned shift
~~~

Một nghiệm có thể giao cả 5 ca cho An. Nghiệm khác chia 2-2-1.

Nếu yêu cầu nghiệp vụ là phân phối công bằng, cần mô hình hóa công bằng:

- Chênh lệch số ca giữa nhân viên không vượt quá 1.
- Hoặc tối thiểu hóa số ca lớn nhất.
- Hoặc giảm tổng độ lệch so với trung bình.

“Công bằng” phải được chuyển thành một quy tắc có thể kiểm tra. Nếu chỉ ghi trong mô tả tự nhiên, solver không thể bảo đảm điều đó.

## 27. Từ đặc tả tới test case cardinality

Một bộ test tối thiểu:

| Fixture | Kỳ vọng | Mục đích |
| --- | --- | --- |
| Miền rỗng hoặc constraints xung đột | 0 nghiệm | Kiểm tra infeasible |
| Một lựa chọn được phép | 1 nghiệm | Kiểm tra uniqueness |
| Hai lựa chọn được phép | Nhiều nghiệm | Kiểm tra ambiguity/cardinality |
| Objective có hai phương án đồng hạng | Nhiều optimal solutions | Kiểm tra tie |
| Ngân sách solver quá thấp | Unknown/timeout | Không nhầm với UNSAT |

Mỗi fixture nên nói rõ đang đếm model đầy đủ hay kết quả nghiệp vụ đã projection.

## 28. Kiểm thử ràng buộc bị bỏ sót

Một đặc tả có thể cho nghiệm nhưng nghiệm không hợp lệ theo nghiệp vụ vì một điều kiện chưa được đưa vào.

Ví dụ:

~~~text
employee is available
shift has exactly one employee
~~~

Nếu quên ràng buộc nhân viên không thể nhận hai ca trùng giờ, solver vẫn có thể tạo lịch không khả thi trong thực tế.

Các cách phát hiện:

- Checklist domain với chuyên gia nghiệp vụ.
- Test case vi phạm từng quy tắc quan trọng.
- Mutation testing: tạm bỏ một constraint và xem test có phát hiện không.
- So sánh với một oracle độc lập.
- Kiểm tra invariant trên mọi nghiệm trả về.

Mutation testing đặc biệt hữu ích để phát hiện test suite không nhạy với một constraint bị xóa.

## 29. Kiểm thử constraint bị đảo hoặc dùng sai toán tử

Một lỗi phổ biến là viết:

~~~text
age <= 18
~~~

trong khi yêu cầu là:

~~~text
age >= 18
~~~

Hoặc dùng OR thay AND:

~~~text
has_license OR age >= 18
~~~

thay vì:

~~~text
has_license AND age >= 18
~~~

Test nên có input làm hai biểu thức cho kết quả khác nhau. Một fixture mà cả hai vế đều true không phát hiện được lỗi AND/OR.

Tạo boundary cases và counterexample có chủ đích để phân biệt các cách viết gần giống nhau.

## 30. SAT, UNSAT và UNKNOWN

Solver thường trả trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| SAT | Tìm được model thỏa constraints | Kiểm tra model và cardinality nếu cần |
| UNSAT | Đã chứng minh không có model | Phân tích constraint gây mâu thuẫn |
| UNKNOWN | Không kết luận được | Xem nguyên nhân, tăng ngân sách hoặc đổi cách giải |
| TIMEOUT | Hết thời gian cho phép | Không kết luận SAT/UNSAT |
| ERROR | Input/theory không hợp lệ hoặc lỗi solver | Sửa model hoặc xử lý lỗi |

Một số API dùng tên FEASIBLE, INFEASIBLE, OPTIMAL hoặc trạng thái riêng. Cần đọc contract cụ thể của solver.

Không được biến timeout thành UNSAT. Cũng không được xem một model tạm thời là chứng minh tối ưu.

## 31. Unsat core giúp tìm mâu thuẫn

Khi tập constraints UNSAT, một solver có thể trả về unsat core: một tập con các ràng buộc vẫn đủ để chứng minh mâu thuẫn.

Ví dụ:

~~~text
C1: age >= 18
C2: age <= 65
C3: age < 16
C4: name is not empty
~~~

Một unsat core có thể là:

~~~text
C1: age >= 18
C3: age < 16
~~~

C2 và C4 không cần thiết để chứng minh mâu thuẫn này.

Unsat core giúp thu hẹp vùng cần điều tra. Tuy nhiên, core không nhất thiết là tập nhỏ nhất và không tự giải thích ý nghĩa nghiệp vụ.

## 32. Minimal unsatisfiable subset

Minimal unsatisfiable subset (MUS) là một tập constraints UNSAT nhưng nếu bỏ bất kỳ constraint nào trong tập đó thì phần còn lại trở nên SAT.

MUS hữu ích để tìm nhóm điều kiện mâu thuẫn nhỏ nhất theo nghĩa inclusion-minimal.

Minimal không nhất thiết có ít phần tử nhất trên toàn bộ tập. Có thể tồn tại nhiều MUS khác nhau.

Tính MUS có thể tốn kém. Với hệ thống lớn, bắt đầu từ unsat core thường thực tế hơn, sau đó rút gọn nếu cần cho diagnostics.

## 33. Constraint labels và diagnostics

Để giải thích kết quả, gắn mỗi constraint với một mã và nguồn:

~~~text
C-AVAIL-01
  employee An is unavailable on Monday
  source: schedule.dsl:12

C-REQUIRED-02
  Monday shift must be assigned to An
  source: staffing-policy.dsl:8
~~~

Khi solver báo UNSAT, diagnostics có thể hiển thị:

~~~text
No valid schedule exists.

Conflicting constraints:
  C-AVAIL-01
  C-REQUIRED-02

Review availability and mandatory assignment rules.
~~~

Không nên chỉ trả về “invalid input” nếu hệ thống có thể xác định nhóm constraint gây xung đột.

## 34. Assumption literals và kiểm tra theo từng kịch bản

Một cách tổ chức model là gắn constraint tùy chọn với assumption literal:

~~~text
if scenario_A:
  enforce C1

if scenario_B:
  enforce C2
~~~

Solver có thể được gọi với các assumption khác nhau mà không phải xây lại toàn bộ model.

Kỹ thuật này hữu ích khi kiểm tra:

- Quy tắc theo tenant.
- Chính sách theo ngày.
- Điều kiện optional.
- Feature flag.
- Các kịch bản what-if.

Diagnostics có thể chỉ ra assumption nào khiến model chuyển từ SAT sang UNSAT.

## 35. Relaxation: nới lỏng để tìm phương án

Khi bài toán UNSAT, người dùng có thể muốn biết cần bỏ hoặc nới điều kiện nào để có nghiệm.

Ví dụ:

~~~text
max_hours_per_employee = 20
required_total_hours = 100
available_employees = 4
~~~

Nếu mỗi người tối đa 20 giờ, tổng công suất chỉ là 80 giờ. Có thể cần:

- Tăng max_hours.
- Thêm nhân viên.
- Giảm required_total_hours.

Relaxation phải được đề xuất rõ ràng, có cost hoặc priority. Không tự động bỏ hard constraint để tạo nghiệm rồi báo thành công.

## 36. Soft constraints và weighted optimization

Một mô hình có thể tối thiểu hóa tổng penalty:

~~~text
minimize:
  10 * consecutive_shifts
  + 5 * weekend_assignments
  + 2 * preference_violations
~~~

Trọng số thể hiện mức độ ưu tiên. Nhưng weighted sum có thể che khuất chính sách nếu scale không được thiết kế cẩn thận.

Một lựa chọn khác là lexicographic optimization:

1. Tối thiểu hóa vi phạm ưu tiên cao.
2. Giữ kết quả tốt nhất ở mức 1.
3. Tối thiểu hóa vi phạm ưu tiên tiếp theo.

Test cần xác minh cả feasibility lẫn objective/priority, không chỉ kiểm tra solver có trả một assignment.

## 37. Kiểm thử nhiều nghiệm tối ưu

Có thể có nhiều nghiệm feasible nhưng chỉ một nghiệm optimal, hoặc nhiều nghiệm cùng đạt optimum.

Ví dụ:

~~~text
minimize travel_distance
~~~

Hai phòng đều cách nhóm 100 mét. Nếu không có tie-break, cả hai là optimal.

Nếu ứng dụng cần một lựa chọn ổn định, có thể:

- Trả mọi nghiệm tối ưu.
- Thêm tiêu chí phụ có ý nghĩa nghiệp vụ.
- Sắp xếp theo ID ổn định sau khi đã xác định tập tối ưu.

Không nên giả vờ nghiệm đầu tiên solver trả về là duy nhất hoặc tốt hơn các nghiệm còn lại.

## 38. Kiểm thử bằng brute force trên miền nhỏ

Với miền nhỏ, có thể liệt kê mọi assignment và tự kiểm tra constraints:

~~~text
for each assignment in finite_domain:
  if every_constraint_is_true(assignment):
    collect assignment
~~~

Kết quả brute force có thể làm oracle cho solver:

- Brute force tìm 0 nghiệm, solver phải UNSAT.
- Brute force tìm 1 nghiệm, solver phải SAT và uniqueness check phải UNSAT.
- Brute force tìm nhiều nghiệm, solver phải SAT và uniqueness check phải SAT.

Phương pháp này đặc biệt hữu ích cho model nhỏ, logic phức tạp hoặc compiler chuyển DSL thành solver input.

Không dùng brute force cho miền lớn hoặc vô hạn. Khi đó cần solver phù hợp và test theo properties.

## 39. Property-based testing cho constraint

Property-based testing sinh nhiều input hoặc assignment để kiểm tra invariant.

Ví dụ:

- Mọi lịch trả về đều gán đúng một người cho mỗi ca.
- Không nhân viên nào được phân công khi unavailable.
- Tổng giờ không vượt giới hạn.
- Mọi cặp ca trùng thời gian không thuộc cùng nhân viên.
- Mọi nghiệm trả về đều thỏa toàn bộ hard constraints.

Nếu solver trả nhiều model, kiểm tra từng model theo một evaluator độc lập giúp phát hiện lỗi encoding.

Generator nên tạo cả trường hợp miền rỗng, biên, duplicate, dữ liệu thiếu và constraint tương tác.

## 40. Metamorphic testing

Metamorphic testing kiểm tra quan hệ giữa các lần chạy thay vì chỉ so với một output cố định.

Ví dụ:

- Thêm một constraint dư thừa không làm thay đổi tập nghiệm.
- Thu hẹp miền biến không thể làm tăng tập nghiệm.
- Nới lỏng một hard constraint không thể làm giảm tập nghiệm.
- Thêm một biến phụ trợ không ảnh hưởng projection nghiệp vụ nếu biến đó được mô hình hóa đúng.
- Đổi tên biến nhất quán không làm thay đổi kết quả.
- Hoán đổi thứ tự khai báo constraints không làm thay đổi semantics.

Các properties này hữu ích để kiểm tra compiler, normalizer và solver adapter.

## 41. Mutation testing cho đặc tả

Mutation testing cố ý tạo lỗi nhỏ trong model:

- Xóa một constraint.
- Đổi AND thành OR.
- Đổi >= thành >.
- Đảo một implication.
- Bỏ một domain bound.
- Đổi hard constraint thành soft constraint.
- Xóa uniqueness rule.

Test suite tốt cần phát hiện được những mutation có thể làm thay đổi hành vi nghiệp vụ.

Nếu xóa constraint “employee unavailable” mà mọi test vẫn pass, có thể test chưa bao phủ trường hợp nhân viên không khả dụng.

Không phải mutation nào cũng phải bị phát hiện: constraint có thể dư thừa. Cần phân tích xem mutation có thay đổi semantics hay không.

## 42. Differential testing giữa solver và evaluator

Nếu DSL được compile thành SMT/SAT/CP model, có thể viết evaluator tham chiếu cho miền nhỏ:

~~~text
DSL source
   |                  |
   v                  v
Reference evaluator   Solver compiler
   |                  |
   v                  v
Expected models       Solver models
   |                  |
   +--------+---------+
            |
            v
       Compare projections
~~~

So sánh trên projection nghiệp vụ để tránh coi biến phụ trợ là quyết định khác.

Nếu solver tìm model không thỏa evaluator, có thể có lỗi trong:

- Parser.
- Name resolution.
- Type conversion.
- Constraint encoding.
- Domain bounds.
- Null handling.
- Solver adapter.

## 43. Kiểm thử SQL query và constraint riêng biệt

SQL SELECT trả về relation có thể rỗng hoặc nhiều row. Constraint kiểm tra một tập điều kiện trên miền biến. Không nên dùng số row của một query để kết luận số model của constraint.

SQL cũng có các constraint trong schema:

- PRIMARY KEY.
- UNIQUE.
- FOREIGN KEY.
- CHECK.
- NOT NULL.

Chúng kiểm soát dữ liệu được ghi vào database theo semantics của database. Chúng không nhất thiết mô tả toàn bộ bài toán tìm assignment như SAT/SMT/CP.

Ví dụ CHECK có thể từ chối một row không hợp lệ, còn solver có thể tìm một assignment mới thỏa nhiều quan hệ giữa các biến.

## 44. SQL NULL và CHECK constraint

Trong SQL, biểu thức CHECK thường chỉ từ chối row khi điều kiện là FALSE; UNKNOWN do NULL có thể được chấp nhận tùy semantics chuẩn/database. Vì vậy:

~~~sql
CHECK (age >= 18)
~~~

không nhất thiết cấm age là NULL.

Nếu age bắt buộc có giá trị, cần thêm NOT NULL:

~~~sql
age INTEGER NOT NULL CHECK (age >= 18)
~~~

Kiểm thử schema phải bao gồm:

- Giá trị hợp lệ.
- Giá trị dưới biên.
- NULL.
- Thiếu field khi insert.
- Duplicate key.
- Vi phạm foreign key.

Không giả định CHECK tương đương một Boolean constraint hai giá trị nếu chưa xét NULL.

## 45. UNIQUE không giống yêu cầu chỉ có một model

UNIQUE constraint trên một cột hoặc nhóm cột bảo đảm các row được lưu không trùng theo quy tắc của database.

Nó không bảo đảm một bài toán lập lịch chỉ có một phương án hợp lệ.

Ví dụ bảng:

~~~sql
CREATE TABLE employee (
    employee_id INTEGER PRIMARY KEY,
    email TEXT UNIQUE
);
~~~

Bảng có thể chứa hàng nghìn nhân viên miễn email không trùng. Điều này khác với yêu cầu solver phải tìm đúng một assignment cho một ca trực.

Phải xác định uniqueness đang nói về:

- Giá trị của một field.
- Khóa của một relation.
- Số row trong query result.
- Số model của constraint system.
- Số quyết định nghiệp vụ khác nhau.

## 46. Java Predicate và số lượng kết quả

Java Stream có thể lọc collection:

~~~java
List<Employee> eligible = employees.stream()
    .filter(Employee::isAvailable)
    .toList();
~~~

Danh sách rỗng nghĩa là không có phần tử trong collection hiện tại thỏa predicate. Nhiều phần tử nghĩa là nhiều candidate.

Nếu nghiệp vụ yêu cầu đúng một candidate, phải kiểm tra cardinality rõ:

~~~java
if (eligible.isEmpty()) {
    throw new NoEligibleEmployeeException();
}

if (eligible.size() > 1) {
    throw new AmbiguousAssignmentException();
}

Employee selected = eligible.get(0);
~~~

Không dùng findFirst để che giấu nhiều candidate nếu thứ tự collection không phải tie-break được công bố.

Java Predicate chỉ đánh giá điều kiện trên từng object; nó không tự giải một hệ constraint liên kết nhiều biến.

## 47. Logic programming và nhiều lời giải

Trong logic programming, một query có thể có:

- Không có proof/answer.
- Một answer.
- Nhiều answer.

Ví dụ quan hệ:

~~~prolog
eligible(anna).
eligible(binh).
eligible(chi).
~~~

Query:

~~~prolog
?- eligible(Person).
~~~

có thể sinh nhiều lời giải khi engine backtrack.

Không có answer có thể do fact chưa được khai báo hoặc rule không suy ra được kết quả. Trong cơ sở tri thức không đầy đủ, điều đó không tự chứng minh mệnh đề là sai trong thế giới thực.

Phải phân biệt failure to prove với proof of falsehood nếu hệ thống dùng giả định thế giới mở.

## 48. SAT/SMT/CP solver và model enumeration

Các bộ giải có thể hỗ trợ:

- SAT: tìm assignment Boolean.
- SMT: giải công thức có arithmetic, bit-vector, array hoặc theory khác.
- Constraint Programming: giải biến miền hữu hạn và ràng buộc tổ hợp.
- Optimization solver: tìm nghiệm tối ưu theo objective.

Để liệt kê nhiều nghiệm, một quy trình phổ biến:

1. Solve để tìm model đầu.
2. Ghi nhận projection nghiệp vụ.
3. Thêm blocking constraint loại projection đó.
4. Solve tiếp.
5. Lặp tới khi UNSAT, đạt giới hạn số nghiệm hoặc hết ngân sách.

Nếu dừng vì giới hạn, kết quả là “đã tìm ít nhất N nghiệm”, không phải “chỉ có N nghiệm”.

## 49. Kiểm thử giới hạn liệt kê nghiệm

API có thể chỉ trả tối đa 20 phương án để tránh output quá lớn.

Kết quả cần phân biệt:

- Có 0 nghiệm và đã chứng minh UNSAT.
- Có 1 nghiệm và đã chứng minh unique.
- Đã tìm 20 nghiệm, còn có thể có thêm.
- Đã tìm 20 nghiệm và solver chứng minh không còn nghiệm.
- Dừng do timeout khi mới tìm được 7 nghiệm.

Không được ghi số nghiệm trả về trong trang kết quả thành tổng số nghiệm nếu enumeration bị giới hạn.

## 50. Kiểm thử tính xác định và tie-break

Nếu hệ thống chỉ cần một kết quả, quy tắc chọn phải ổn định:

- Thứ tự ưu tiên nghiệp vụ.
- Objective rõ ràng.
- Tie-break theo ID hoặc thứ tự có contract.
- Version của dữ liệu đầu vào.

Không dựa vào:

- Thứ tự hash map.
- Thứ tự thread.
- Thứ tự solver tình cờ trả model.
- Thời điểm process chạy.

Test nên chạy nhiều lần với cùng input và xác minh kết quả theo contract. Nếu cho phép bất kỳ nghiệm nào, test nên xác minh validity thay vì ép một assignment cụ thể.

## 51. Test API và thông báo cho caller

Caller cần nhận trạng thái có ý nghĩa:

~~~json
{
  "status": "UNSAT",
  "solutionCount": 0,
  "diagnostics": [
    "C-AVAIL-01 conflicts with C-REQUIRED-02"
  ]
}
~~~

Trường hợp nhiều nghiệm:

~~~json
{
  "status": "MULTIPLE",
  "solutionsFound": 2,
  "exhaustive": false
}
~~~

Đây là cấu trúc minh họa. API thực tế cần phân biệt solutionsFound với total count và exhaustive.

Không trả HTTP 200 cùng một object rỗng cho mọi tình huống nếu caller cần phân biệt no-match, UNSAT, timeout và input invalid.

## 52. Phân loại lỗi để xử lý đúng

| Loại | Ý nghĩa | Hành động |
| --- | --- | --- |
| Empty query result | Snapshot không có row phù hợp | Có thể là kết quả bình thường |
| UNSAT | Không có assignment thỏa constraints | Phân tích mâu thuẫn |
| Multiple solutions | Có nhiều assignment hợp lệ | Chấp nhận, hỏi thêm hoặc tối ưu |
| Underconstrained | Thiếu điều kiện theo ý định | Bổ sung domain rule |
| Invalid model | Source/schema/type sai | Sửa đặc tả hoặc dữ liệu |
| UNKNOWN/TIMEOUT | Chưa kết luận | Điều chỉnh ngân sách hoặc solver |
| Infeasible optimization | Không có nghiệm hard constraints | Xem hard rules |
| Unbounded objective | Objective cải thiện không giới hạn | Bổ sung bounds hoặc xem lại objective |

Phân loại rõ giúp tránh tự động nới lỏng constraint hoặc chọn đại một nghiệm khi hệ thống gặp lỗi.

## 53. Quy trình điều tra khi không có nghiệm

Một quy trình thực tế:

1. Xác nhận miền và kiểu của mọi biến.
2. Xác nhận input snapshot/version.
3. Kiểm tra constraint được bật theo scenario nào.
4. Chạy solver và xác nhận UNSAT, không phải UNKNOWN.
5. Lấy unsat core nếu hỗ trợ.
6. Liên kết constraint với source location và owner.
7. Kiểm tra đơn vị, null, boundary và dữ liệu mặc định.
8. Thảo luận với domain owner về hard/soft requirement.
9. Thử relaxation trên bản sao model để đánh giá tác động.
10. Sửa source có review và thêm regression test.

Không sửa bằng cách xóa constraint ngay trên production model để “cho có nghiệm”.

## 54. Quy trình điều tra khi có nhiều nghiệm

Khi số nghiệm lớn hơn dự kiến:

1. Xác định uniqueness cần áp dụng trên model hay business projection.
2. Lấy hai nghiệm khác nhau và so sánh biến nghiệp vụ.
3. Tìm biến chưa bị ràng buộc hoặc domain quá rộng.
4. Kiểm tra constraint optional có bị bỏ qua không.
5. Xác minh objective và tie-break.
6. Hỏi domain owner xem nhiều phương án có được chấp nhận không.
7. Nếu cần một phương án, bổ sung quy tắc lựa chọn.
8. Thêm test chứng minh không còn ambiguity ngoài dự kiến.

Không nên thêm constraint tùy tiện chỉ để làm solver trả một model.

## 55. Ví dụ end-to-end: kiểm thử lịch trực

### Đặc tả

~~~text
Employees = {AN, BINH, CHI}
Days = {MON, TUE}

For each day:
  assign exactly one employee.

Availability:
  AN unavailable MON.
  AN available TUE.
  BINH available MON and TUE.
  CHI available MON and TUE.

No employee works both days.
~~~

### Biểu diễn ràng buộc

~~~text
availableEmployees[MON] = {BINH, CHI}
availableEmployees[TUE] = {AN, BINH, CHI}

assigned[day] in availableEmployees[day]
assigned[MON] != assigned[TUE]
~~~

Mỗi assigned[day] là một biến enum đơn trị, nên tự nó biểu diễn đúng một nhân viên cho ngày đó. Miền của biến theo từng ngày chính là tập nhân viên có thể trực ngày đó.

### Trường hợp A: nhiều nghiệm

Các lịch hợp lệ có thể gồm:

~~~text
MON = BINH, TUE = CHI
MON = CHI, TUE = BINH
~~~

Kỳ vọng:

- SAT.
- Ít nhất hai business solutions.
- Nếu policy không có tie-break, trả trạng thái MULTIPLE.

### Trường hợp B: không có nghiệm

Trong fixture B, thay tập nhân viên đủ điều kiện của thứ Hai bằng tập rỗng:

~~~text
availableEmployees[MON] = {}
~~~

Không nhân viên nào có thể trực thứ Hai nên không có assignment hợp lệ cho ngày đó.

Kỳ vọng:

- UNSAT.
- Diagnostics chỉ ra các availability constraints liên quan.

### Trường hợp C: đúng một nghiệm

Trong fixture C, thay các tập nhân viên đủ điều kiện bằng:

~~~text
availableEmployees[MON] = {BINH}
availableEmployees[TUE] = {CHI}
~~~

Khi đó lịch duy nhất là:

~~~text
MON = BINH
TUE = CHI
~~~

Kỳ vọng:

- SAT.
- Blocking constraint trên assigned[MON] và assigned[TUE] làm lần solve thứ hai trả UNSAT.
- Nghiệm nghiệp vụ là duy nhất.

### Trường hợp D: solver timeout

Để kiểm tra hợp đồng API một cách tất định, dùng solver adapter giả lập trạng thái TIMEOUT/UNKNOWN. Trong integration test riêng, có thể chạy một model lớn với time budget thấp, nhưng không giả định mọi lần chạy đều phải timeout vì solver có thể tìm ra kết luận sớm.

Kỳ vọng:

- UNKNOWN hoặc TIMEOUT theo API.
- Không báo UNSAT.
- Nếu đã có incumbent, phân biệt nghiệm khả thi với chứng minh tối ưu.

## 56. Kiểm thử thay đổi đặc tả theo version

Khi constraint thay đổi:

- Lưu version của source.
- Lưu version schema/domain data.
- Lưu solver và encoding version nếu ảnh hưởng kết quả.
- Chạy lại fixture SAT/UNSAT/MULTIPLE.
- So sánh business projection của nghiệm.
- Kiểm tra unsat core và diagnostics.
- Ghi nhận thay đổi hard/soft constraints.

Một thay đổi nhỏ như đổi <= thành < có thể làm mất nghiệm ở đúng boundary. Regression suite cần chứa giá trị biên để phát hiện.

## 57. Logging và bảo vệ dữ liệu

Diagnostics hữu ích nhưng model có thể chứa dữ liệu nhạy cảm:

- Lương.
- Lịch làm việc.
- Địa chỉ.
- Số tài khoản.
- Điều kiện sức khỏe hoặc thông tin cá nhân.

Nên log:

- Model ID và version.
- Constraint ID.
- Solver status.
- Runtime và resource usage.
- Source location.
- Hash hoặc reference tới input snapshot.

Chỉ log giá trị biến khi cần thiết và được phép. Unsat core thường có thể được chia sẻ an toàn hơn toàn bộ model, nhưng tên constraint cũng có thể tiết lộ quy tắc nội bộ.

## 58. Checklist review kiểm thử nghiệm

Trước khi chấp nhận một đặc tả, hãy hỏi:

- Miền của mọi biến đã rõ chưa?
- Hard và soft constraints đã tách chưa?
- Nghiệm được phân biệt theo toàn model hay business projection?
- Có fixture 0, 1 và nhiều nghiệm không?
- Có trường hợp nhiều nghiệm tối ưu không?
- Có kiểm tra underconstraint và overconstraint không?
- Có kiểm tra trực tiếp và gián tiếp mâu thuẫn không?
- Có boundary, null, missing, unit và type tests không?
- Có phân biệt SAT, UNSAT, UNKNOWN, TIMEOUT và ERROR không?
- Có uniqueness check bằng blocking constraint không?
- Có unsat core hoặc diagnostics theo source location không?
- Có test bỏ constraint hoặc đảo toán tử không?
- Có brute force oracle cho miền nhỏ không?
- Có property, metamorphic và differential tests không?
- API có phân biệt empty result với infeasible không?
- Enumeration có báo rõ kết quả đầy đủ hay bị giới hạn không?
- Optimization có phân biệt feasible với optimal không?
- Regression có theo dõi version của model và input không?

## Kết luận

Kiểm thử đặc tả khai báo cần xác nhận không chỉ một nghiệm có thỏa điều kiện hay không, mà còn số lượng nghiệm và ý nghĩa của cardinality đó. Không có nghiệm có thể là mâu thuẫn thật, miền khai báo sai hoặc dữ liệu đầu vào không phù hợp. Nhiều nghiệm có thể là kết quả hợp lệ, dấu hiệu thiếu constraint hoặc nhiều phương án tối ưu đồng hạng.

Hãy xác định miền biến, hard/soft constraints và các biến quyết định nghiệp vụ trước khi kiểm thử. Dùng model đầu tiên để chứng minh có nghiệm, blocking constraint để kiểm tra uniqueness, unsat core để điều tra mâu thuẫn và property/mutation/differential tests để phát hiện constraint bị thiếu hoặc mã hóa sai. Phân biệt rõ UNSAT với UNKNOWN/TIMEOUT, feasibility với optimization và empty query result với constraint inconsistency. Nhờ vậy, hệ thống có thể trả kết quả đúng, giải thích được và không che giấu sự mơ hồ của đặc tả.
