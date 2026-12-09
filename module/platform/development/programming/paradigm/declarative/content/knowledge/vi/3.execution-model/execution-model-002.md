# Từ đặc tả đến biểu diễn trung gian và kế hoạch thực thi

## 1. Vì sao cần một bước trung gian?

Trong lập trình khai báo, người viết mô tả kết quả, quan hệ hoặc điều kiện cần thỏa mãn. Engine phải chuyển mô tả đó thành những thao tác cụ thể trên dữ liệu và tài nguyên. Giữa câu lệnh mà con người viết và các thao tác mà máy thực hiện thường có một hoặc nhiều lớp biểu diễn trung gian (intermediate representation, IR).

Ví dụ, câu SQL sau mô tả các đơn hàng đã thanh toán có tổng tiền trên một ngưỡng:

```sql
SELECT customer_id, SUM(total_amount) AS spent
FROM orders
WHERE payment_status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 1000000;
```

Người viết không chỉ định phải đọc tệp nào, dùng chỉ mục gì, gom nhóm trong bộ nhớ ra sao hay xử lý dữ liệu song song thế nào. Hệ quản trị cơ sở dữ liệu cần hiểu ý nghĩa câu lệnh, tìm một cách thực thi hợp lệ và lựa chọn chiến lược phù hợp với dữ liệu cùng môi trường hiện tại.

Quá trình này thường đi qua các lớp:

```text
Đặc tả nguồn
    |
    v
Phân tích cú pháp và kiểm tra ngữ nghĩa
    |
    v
Biểu diễn trung gian / mô hình logic
    |
    v
Tối ưu hóa và biến đổi kế hoạch
    |
    v
Kế hoạch thực thi vật lý
    |
    v
Runtime thực thi và trả kết quả
```

Đây là mô hình khái quát. Một số engine gộp các giai đoạn, lặp lại tối ưu trong lúc chạy hoặc dùng nhiều dạng IR cho các mục tiêu khác nhau. Điểm cốt lõi là đặc tả được chuyển dần từ cách mô tả gần với miền bài toán sang cách biểu diễn phù hợp với cơ chế thực thi.

## 2. Phân tích đặc tả trước khi lập kế hoạch

Trước khi tối ưu, engine phải xác định đặc tả có hợp lệ và có ý nghĩa trong môi trường hiện tại hay không. Một pipeline điển hình có các công việc sau.

### Phân tích cú pháp

Parser đọc chuỗi nguồn theo ngữ pháp và tạo cây cú pháp trừu tượng (abstract syntax tree, AST). AST giữ cấu trúc của câu lệnh, chẳng hạn phép chọn cột, điều kiện lọc, phép nối và phép nhóm. AST loại bỏ nhiều chi tiết trình bày như khoảng trắng hay cách xuống dòng, nhưng vẫn giữ quan hệ cấu trúc cần cho các bước tiếp theo.

Ví dụ, hai câu truy vấn khác cách viết khoảng trắng nhưng có cùng cấu trúc cú pháp có thể tạo ra AST tương đương. Nếu cú pháp sai, engine dừng ở giai đoạn phân tích và báo lỗi thay vì tạo kế hoạch thực thi.

### Phân giải tên và kiểm tra kiểu

Engine cần xác định `orders` là bảng hoặc nguồn dữ liệu nào, `total_amount` thuộc schema nào, hàm `SUM` nhận kiểu gì và biểu thức so sánh có hợp lệ hay không. Quá trình này thường được gọi là name resolution và type checking.

Các kiểm tra ngữ nghĩa khác có thể bao gồm quyền truy cập, tính hợp lệ của hàm, khả năng chuyển đổi kiểu, ràng buộc schema và các quy tắc riêng của ngôn ngữ. Một câu lệnh đúng cú pháp vẫn có thể sai ngữ nghĩa, ví dụ tham chiếu cột không tồn tại hoặc cộng hai kiểu không tương thích.

### Chuẩn hóa và làm rõ ngữ nghĩa

Engine có thể chuẩn hóa biểu thức, mở rộng bí danh, chèn phép chuyển kiểu tường minh, xử lý giá trị mặc định hoặc biến cú pháp rút gọn thành dạng chuẩn. Việc chuẩn hóa giúp các bước sau làm việc trên một số dạng biểu diễn nhất quán.

Chuẩn hóa phải giữ nguyên ý nghĩa. Chẳng hạn, đổi thứ tự hai biểu thức chỉ an toàn nếu phép toán và các biểu thức không có tác dụng phụ hay phụ thuộc thứ tự theo cách bị thay đổi. Các trường hợp null, số học dấu phẩy động, lỗi ép kiểu và hàm không thuần cần được xử lý theo ngữ nghĩa cụ thể của ngôn ngữ.

## 3. Biểu diễn trung gian là gì?

IR là một mô hình có cấu trúc để biểu diễn chương trình hoặc phép tính sau khi phân tích. Nó nằm giữa ngôn ngữ nguồn và cách thực thi cuối cùng. IR có thể là cây biểu thức, đồ thị luồng dữ liệu, đại số quan hệ, đồ thị toán tử, bytecode, mô hình logic hoặc một tập ràng buộc đã chuẩn hóa.

Một IR hữu ích thường có các đặc điểm:

- **Có ngữ nghĩa rõ:** mỗi nút hoặc toán tử có ý nghĩa xác định, ví dụ lọc, chiếu cột, nối, nhóm hoặc gọi hàm.
- **Có cấu trúc dễ phân tích:** engine có thể duyệt, so sánh, biến đổi và kiểm tra IR bằng chương trình.
- **Ít phụ thuộc cú pháp nguồn:** nhiều cách viết khác nhau có thể hạ về cùng một dạng logic.
- **Hỗ trợ tối ưu:** các phép biến đổi có thể áp dụng trên IR mà không phải phân tích lại chuỗi nguồn.
- **Có thể hạ cấp:** IR có thể được chuyển thành toán tử vật lý, mã máy, bytecode hoặc lệnh dành cho solver.

Không có một IR chung cho mọi nền tảng. Cơ sở dữ liệu có thể dùng đại số quan hệ; compiler có thể dùng SSA (static single assignment); hệ luật có thể dùng mạng khớp mẫu; solver có thể dùng mô hình biến và ràng buộc. Tên gọi “IR” chỉ lớp biểu diễn trung gian, còn cấu trúc cụ thể phụ thuộc bài toán và engine.

### AST, logical plan và physical plan khác nhau thế nào?

Ba dạng biểu diễn này thường bị gọi chung là “cây thực thi”, nhưng chúng phục vụ những mục đích khác nhau:

| Dạng | Trọng tâm | Ví dụ |
| --- | --- | --- |
| AST | Cấu trúc cú pháp của câu lệnh nguồn | `SELECT`, `WHERE`, biểu thức `SUM(...)` |
| Logical plan | Các phép toán cần thực hiện theo ngữ nghĩa | Scan, Filter, Project, Aggregate |
| Physical plan | Cách hiện thực các phép toán trên tài nguyên cụ thể | Index Scan, Hash Aggregate, Hash Join, Sort |

AST gần với cách người viết diễn đạt. Logical plan nói dữ liệu cần được biến đổi như thế nào. Physical plan chọn thuật toán và toán tử cụ thể để làm việc đó. Trong thực tế, engine có thể có nhiều IR ở giữa các lớp này.

## 4. Từ SQL đến logical plan

Xét truy vấn:

```sql
SELECT customer_id, SUM(total_amount) AS spent
FROM orders
WHERE payment_status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 1000000;
```

Một logical plan có thể được mô tả bằng cây toán tử:

```text
Filter: sum(total_amount) > 1000000
  |
Aggregate: group by customer_id, sum(total_amount)
  |
Filter: payment_status = 'PAID'
  |
Scan: orders
```

Đọc từ dưới lên: lấy dữ liệu từ `orders`, giữ các dòng đã thanh toán, nhóm theo `customer_id` và tính tổng, sau đó chỉ giữ các nhóm có tổng lớn hơn ngưỡng. Phép chiếu kết quả có thể được biểu diễn thành một toán tử riêng hoặc gộp với Aggregate tùy engine.

Logical plan mô tả phép toán theo ngữ nghĩa, chưa quyết định cách đọc bảng hay cách nhóm dữ liệu. Chẳng hạn, `Scan` có thể được thực hiện bằng quét toàn bảng hoặc đọc chỉ mục; `Aggregate` có thể dùng hash aggregation hoặc sort-based aggregation.

## 5. Tối ưu logical plan

Sau khi có mô hình logic, optimizer tìm các cách viết hoặc sắp xếp toán tử khác mà vẫn giữ nguyên kết quả theo ngữ nghĩa được bảo đảm. Đây là bước quan trọng vì nhiều kế hoạch có thể tương đương về kết quả nhưng khác biệt rất lớn về thời gian, bộ nhớ và I/O.

### Đẩy điều kiện lọc xuống sớm

Predicate pushdown đưa điều kiện lọc đến gần nguồn dữ liệu hơn khi phép biến đổi là hợp lệ. Với ví dụ trên, điều kiện `payment_status = 'PAID'` có thể được thực hiện ngay tại nguồn quét. Nhờ đó, ít dòng hơn phải đi qua bước nhóm.

Nếu nguồn dữ liệu hỗ trợ lọc trực tiếp, engine có thể yêu cầu nguồn chỉ trả các dòng thỏa điều kiện. Điều này giảm dữ liệu truyền qua mạng và giảm công việc phía sau. Tuy nhiên, không phải mọi điều kiện đều có thể đẩy xuống: hàm không được nguồn hỗ trợ, chuyển kiểu có thể phát sinh lỗi, hoặc biểu thức phụ thuộc kết quả của bước trước có thể ngăn phép biến đổi.

### Loại bỏ cột không cần thiết

Projection pruning chỉ giữ những cột thật sự cần cho kết quả hoặc các phép tính trung gian. Nếu truy vấn chỉ cần `customer_id`, `total_amount` và `payment_status`, engine không cần đọc những cột lớn khác như ghi chú hay payload JSON nếu nguồn cho phép đọc chọn lọc.

Giảm số cột có thể giảm I/O, bộ nhớ, kích thước dữ liệu trao đổi và chi phí giải mã. Optimizer phải giữ lại các cột cần cho điều kiện lọc, khóa nối, nhóm, sắp xếp và biểu thức đầu ra.

### Gấp hằng và đơn giản hóa biểu thức

Constant folding tính trước biểu thức chỉ phụ thuộc hằng số. Ví dụ, điều kiện `amount > (100 * 10)` có thể được chuẩn hóa thành `amount > 1000`. Các biểu thức logic đơn giản cũng có thể được rút gọn, ví dụ `TRUE AND predicate` thành `predicate`.

Các biến đổi này cần chú ý kiểu số, tràn số, phép chia cho 0 và thời điểm phát sinh lỗi. Một biểu thức có thể ném lỗi không phải lúc nào cũng được phép tính sớm hơn nếu điều đó làm thay đổi việc lỗi có xảy ra trong trường hợp thực tế hay không.

### Đổi thứ tự phép nối

Với nhiều bảng, thứ tự nối có thể làm thay đổi kích thước dữ liệu trung gian rất lớn. Optimizer có thể chọn nối hai nguồn nhỏ trước, rồi mới nối với nguồn lớn, nếu các phép nối và điều kiện cho phép.

```text
Kế hoạch A:                 Kế hoạch B:
  Join                       Join
  /   \                      /   \
Join   C                    A    Join
/  \                            /   \
A   B                          B     C
```

Hai cây trên chỉ minh họa hai cách nhóm phép nối. Chúng tương đương trong những điều kiện thích hợp của phép nối quan hệ, nhưng không phải mọi phép nối đều có thể hoán đổi tùy ý. Outer join, điều kiện có null, hàm có tác dụng phụ và các ràng buộc thứ tự có thể làm giới hạn phép biến đổi.

### Khử trùng lặp và chia sẻ phép tính

Khi cùng một biểu thức xuất hiện nhiều lần, engine có thể chia sẻ hoặc tính một lần nếu ngữ nghĩa và chi phí cho phép. Common subexpression elimination tránh lặp phép tính giống nhau. Tuy nhiên, nếu biểu thức đọc đồng hồ, sinh số ngẫu nhiên hoặc có tác dụng phụ, hai lần gọi có thể được kỳ vọng tạo kết quả khác nhau; gộp chúng sẽ làm thay đổi hành vi.

## 6. Chọn physical plan

Sau khi chọn logical plan, engine cần ánh xạ mỗi phép toán sang một cách thực hiện cụ thể. Physical plan thường nêu toán tử, nguồn dữ liệu, thứ tự thực hiện, cách truyền dữ liệu và các điểm trao đổi giữa luồng xử lý.

Một số lựa chọn phổ biến:

| Phép toán logic | Một số cách thực thi vật lý | Khi nào thường phù hợp |
| --- | --- | --- |
| Đọc dữ liệu | Table scan, index scan, partition scan | Phụ thuộc độ chọn lọc, chỉ mục, phân vùng và chi phí I/O |
| Join | Nested-loop, hash join, sort-merge join | Phụ thuộc kích thước hai phía, điều kiện nối và thứ tự dữ liệu |
| Aggregate | Hash aggregate, sort aggregate | Phụ thuộc số nhóm, bộ nhớ và dữ liệu đã sắp xếp hay chưa |
| Sort | In-memory sort, external sort | Phụ thuộc lượng dữ liệu và giới hạn bộ nhớ |
| Filter | Lọc tại nguồn, lọc trong engine | Phụ thuộc khả năng pushdown và vị trí dữ liệu |

Ví dụ, nếu một bảng rất lớn nhưng điều kiện lọc chỉ khớp một số ít dòng và có chỉ mục phù hợp, index scan có thể rẻ hơn table scan. Nếu điều kiện khớp phần lớn bảng, quét tuần tự có thể hiệu quả hơn vì đọc chỉ mục rồi truy cập từng dòng gây nhiều I/O ngẫu nhiên.

Không có toán tử vật lý nào luôn nhanh nhất. Lựa chọn phụ thuộc dữ liệu thực tế, thống kê, cache, phần cứng, phân phối dữ liệu và chi phí truyền tải.

## 7. Optimizer dựa vào chi phí và thống kê

Cost-based optimizer (CBO) ước lượng chi phí của các kế hoạch ứng viên rồi chọn một kế hoạch được dự đoán có chi phí thấp. Chi phí có thể bao gồm I/O, CPU, bộ nhớ, mạng, số lần truy cập nguồn và khả năng song song hóa.

Để ước lượng, engine có thể dùng:

- Số dòng ước lượng của bảng hoặc phân vùng.
- Số giá trị phân biệt của cột (NDV).
- Phân phối dữ liệu, histogram và tỷ lệ null.
- Thống kê chỉ mục và độ chọn lọc của điều kiện.
- Ước lượng số dòng sau mỗi phép lọc hoặc phép nối.
- Chi phí khởi tạo và chi phí xử lý từng dòng của toán tử.

Ví dụ, nếu optimizer ước lượng điều kiện lọc giữ lại 1% số dòng, nó có thể ưu tiên đọc chỉ mục và thực hiện phép nối với tập nhỏ trước. Nếu ước lượng sai và thực tế điều kiện giữ lại 80%, kế hoạch đó có thể chậm hơn nhiều so với quét tuần tự.

Thống kê cũ, dữ liệu lệch (skew), tương quan giữa các cột hoặc phân phối thay đổi có thể làm sai ước lượng. Vì vậy, một execution plan hợp lý trên dữ liệu thử nghiệm có thể không còn tốt khi dữ liệu sản xuất tăng trưởng hoặc thay đổi phân bố. Cập nhật thống kê và kiểm tra kế hoạch trên dữ liệu đại diện là một phần của vận hành.

## 8. Kế hoạch tĩnh, thực thi thích nghi và runtime

Một số engine tạo kế hoạch trước khi chạy (static planning). Engine khác có thể điều chỉnh trong lúc chạy khi quan sát được số dòng, độ lệch dữ liệu hoặc tài nguyên thực tế. Adaptive query execution có thể thay đổi chiến lược join, số partition hoặc cách xử lý shuffle sau khi có thống kê runtime.

Runtime chịu trách nhiệm điều phối các toán tử vật lý. Nó quản lý iterator hoặc pipeline, bộ đệm, luồng, bộ nhớ, trao đổi dữ liệu và xử lý lỗi. Tùy engine, dữ liệu có thể được xử lý từng dòng, theo lô (vectorized/batch), hoặc qua các stage phân tán.

Hai kiểu thực thi thường gặp:

- **Materialization:** một bước tạo toàn bộ kết quả trung gian trước khi bước sau bắt đầu. Cách này có thể cần nhiều bộ nhớ hoặc đĩa tạm, nhưng hữu ích khi cần sắp xếp, chia sẻ dữ liệu hay tạo ranh giới stage.
- **Pipelining:** đầu ra của một toán tử được chuyển trực tiếp cho toán tử kế tiếp theo từng dòng hoặc từng lô. Cách này giảm lưu trữ trung gian và có thể giảm độ trễ, nhưng không áp dụng được cho mọi phép toán.

Ví dụ, Filter có thể chuyển ngay dòng thỏa điều kiện sang Project. Trong khi đó, Sort thường cần thu thập đủ dữ liệu hoặc ít nhất một phần dữ liệu trước khi phát đầu ra theo thứ tự. Hash Aggregate cần duy trì trạng thái nhóm; nếu vượt bộ nhớ, engine có thể spill dữ liệu ra đĩa.

## 9. Từ biểu diễn trung gian đến mã thực thi trong các mô hình khác

Pipeline AST → IR → plan không chỉ xuất hiện trong SQL. Các hệ thống khác nhau có thể dùng tên gọi và chiến lược riêng nhưng vẫn có ý tưởng chuyển đặc tả thành biểu diễn phù hợp cho engine.

### Java Stream

Java Stream xây dựng pipeline từ nguồn, các thao tác trung gian như `filter`/`map` và thao tác kết thúc như `toList`/`reduce`. Các thao tác trung gian thường lazy: chúng mô tả pipeline và chỉ được thực hiện khi có terminal operation.

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();
```

Ở mức khái niệm, pipeline có thể được xem như một chuỗi stage mô tả cách biến đổi phần tử. Stream implementation phối hợp nguồn dữ liệu, Spliterator và các stage để duyệt dữ liệu. JIT compiler của JVM có thể tối ưu mã đã biên dịch trong runtime. Tuy nhiên, Java Stream không công bố một logical plan/physical plan kiểu cơ sở dữ liệu; không nên mặc định nó có optimizer truy vấn toàn cục hoặc tự đổi thứ tự mọi thao tác.

Các thao tác có encounter order, short-circuiting, stateful operation như `sorted`/`distinct`, và việc chạy song song ảnh hưởng cách thực thi. Hàm có tác dụng phụ hoặc trạng thái chia sẻ có thể làm kết quả phụ thuộc thứ tự và mức song song. Do đó, cần hiểu hợp đồng của từng operation thay vì suy ra hành vi chỉ từ cú pháp pipeline.

### Lập trình logic và hệ luật

Engine logic có thể chuyển các sự kiện và luật thành cấu trúc phục vụ khớp mẫu và suy diễn. Một số hệ dùng backward chaining để giải truy vấn từ mục tiêu; một số hệ dùng forward chaining và cơ chế như RETE để cập nhật các kết quả khớp khi dữ kiện thay đổi. Hệ Datalog có thể chuyển luật đệ quy thành các phép toán quan hệ và đánh giá đến điểm cố định (fixed point).

Ở đây, IR có thể là đồ thị phụ thuộc giữa luật, mạng điều kiện hoặc các quan hệ đã chuẩn hóa. Kế hoạch thực thi xác định cách tìm chứng cứ, thứ tự đánh giá và cách duy trì kết quả suy diễn. Thứ tự luật, chiến lược tìm kiếm và cơ chế xử lý phủ định có thể ảnh hưởng hiệu năng và đôi khi ảnh hưởng tính kết thúc.

### Ràng buộc và solver

Mô hình ràng buộc thường được chuyển thành biểu diễn nội bộ mà solver có thể xử lý, ví dụ biến, miền, biểu thức tuyến tính, mệnh đề Boolean hoặc ràng buộc toàn cục. Solver có thể thực hiện presolve để loại biến hoặc ràng buộc dư thừa, truyền ràng buộc để thu hẹp miền, rồi phân nhánh và tìm kiếm.

Với một bài toán lập lịch, IR có thể lưu thời điểm bắt đầu, thời lượng, quan hệ trước-sau và điều kiện không chồng lấn. Kế hoạch tìm kiếm có thể chọn biến theo mức độ ràng buộc, thử giá trị theo heuristic và quay lui khi gặp mâu thuẫn. Solver trả trạng thái như feasible, optimal, infeasible hoặc unknown tùy khả năng chứng minh và giới hạn thực thi.

### DSL và desired state

DSL có thể được parse và kiểm tra schema trước khi chuyển thành cấu trúc nội bộ. Với hệ thống desired state, cấu hình có thể được chuẩn hóa thành mô hình tài nguyên mong muốn. Controller so sánh mô hình đó với trạng thái thực tế rồi tạo các hành động cần thiết để hội tụ.

Không phải controller nào cũng biên dịch thành một physical plan cố định. Kế hoạch có thể là chuỗi hành động được tính lại sau mỗi lần quan sát trạng thái. Do đó, cần phân biệt kế hoạch thực thi của một truy vấn hữu hạn với vòng lặp reconciliation liên tục của một hệ thống điều khiển trạng thái.

## 10. Bảo toàn ngữ nghĩa khi biến đổi

Optimizer chỉ hữu ích nếu các phép biến đổi bảo toàn ý nghĩa của đặc tả trong phạm vi ngôn ngữ cam kết. Có thể biểu diễn yêu cầu này bằng:

\[
\llbracket P \rrbracket = \llbracket P' \rrbracket
\]

Trong đó \(P\) là kế hoạch trước biến đổi và \(P'\) là kế hoạch sau biến đổi. Dấu bằng ở đây có nghĩa là tương đương theo kết quả quan sát được và ngữ nghĩa được quy định, không nhất thiết là cùng thứ tự thao tác nội bộ hoặc cùng chi phí.

Một số yếu tố làm việc chứng minh tương đương trở nên khó hơn:

- **Null và logic ba giá trị:** luật biến đổi logic hai giá trị có thể không đúng khi có UNKNOWN.
- **Thứ tự và giới hạn:** đổi thứ tự thao tác có thể làm thay đổi kết quả khi có `LIMIT`, `OFFSET`, sắp xếp hoặc phép toán nhạy thứ tự.
- **Tác dụng phụ:** gọi API, ghi log, cập nhật biến hoặc sinh số ngẫu nhiên có thể khiến việc gộp, bỏ hoặc sắp xếp lại biểu thức thay đổi hành vi.
- **Lỗi và ép kiểu:** tính biểu thức sớm có thể khiến lỗi xảy ra trong trường hợp trước đây biểu thức không được đánh giá.
- **Số học gần đúng:** thay đổi cách nhóm phép cộng số dấu phẩy động có thể tạo sai khác do làm tròn.
- **Đồng thời:** thực thi song song có thể làm thay đổi thứ tự hoàn thành và cách quan sát trạng thái chia sẻ.

Vì vậy, engine cần có quy tắc rõ về hàm thuần, hàm xác định, thứ tự đánh giá, kiểu dữ liệu và tính nhất quán. Người phát triển cũng cần tránh đưa tác dụng phụ không được khai báo vào biểu thức mà engine có quyền tối ưu hoặc chạy song song.

## 11. Đọc và đánh giá execution plan

Với SQL, lệnh `EXPLAIN` hoặc công cụ tương đương thường hiển thị kế hoạch. Một số engine còn cung cấp dạng `EXPLAIN ANALYZE` để chạy truy vấn và ghi nhận số liệu thực tế. Cần phân biệt:

- **Estimated rows/cost:** số dòng và chi phí optimizer dự đoán.
- **Actual rows/time:** số dòng và thời gian quan sát được khi chạy.
- **Operator:** toán tử vật lý được chọn, ví dụ Seq Scan, Index Scan, Hash Join hoặc Sort.
- **Filter/Join condition:** điều kiện được áp dụng tại toán tử nào.
- **Buffers/I/O:** lượng dữ liệu đọc từ cache hoặc thiết bị lưu trữ, nếu engine cung cấp.
- **Loops/parallel workers:** số lần toán tử chạy và mức song song thực tế.

Khi đánh giá kế hoạch, hãy tìm nơi số dòng thực tế lệch nhiều so với ước lượng, toán tử tiêu tốn thời gian, bước đọc nhiều dữ liệu không cần thiết, phép nối tạo trung gian quá lớn hoặc thao tác spill ra đĩa. Sau đó kiểm tra nguyên nhân như thống kê cũ, thiếu chỉ mục, điều kiện không thể pushdown, phân phối lệch hoặc truy vấn chưa thể hiện đúng ý định.

Không nên tối ưu chỉ dựa vào một con số cost. Cost là ước lượng nội bộ của engine, không phải thời gian chạy thực tế hay đơn vị có thể so sánh trực tiếp giữa mọi hệ quản trị. Nên đo trên dữ liệu và tải gần với môi trường sử dụng, đồng thời kiểm tra tính đúng của kết quả sau mỗi thay đổi.

## 12. Quy trình xây dựng và kiểm tra pipeline thực thi

Khi phát triển một DSL, truy vấn hoặc engine riêng, có thể dùng trình tự sau:

1. **Xác định ngữ nghĩa nguồn:** quy định đầu vào, kiểu, null, thứ tự, lỗi và tác dụng phụ.
2. **Thiết kế AST:** biểu diễn cú pháp đủ rõ để kiểm tra và đưa ra thông báo lỗi hữu ích.
3. **Kiểm tra ngữ nghĩa:** phân giải tên, kiểu, quyền, schema và các tiền điều kiện.
4. **Thiết kế IR:** chọn cấu trúc biểu diễn độc lập tương đối với cú pháp, có thể duyệt và biến đổi.
5. **Tạo logical plan:** mô tả phép toán cần thực hiện theo ý nghĩa của đặc tả.
6. **Tối ưu có kiểm soát:** áp dụng các phép biến đổi đã xác định điều kiện hợp lệ; kiểm tra tương đương bằng kiểm thử hoặc chứng minh phù hợp.
7. **Hạ xuống physical plan:** chọn toán tử và chiến lược thực thi dựa trên dữ liệu, thống kê và tài nguyên.
8. **Thực thi và quan sát:** thu thập số liệu runtime, lỗi và trạng thái; hỗ trợ giải thích kế hoạch.
9. **Đánh giá lại:** so sánh ước lượng với số liệu thực tế, cập nhật thống kê và cải thiện heuristic khi cần.

Kiểm thử nên bao gồm cả từng tầng. Parser cần kiểm tra cú pháp; semantic analyzer cần kiểm tra kiểu và tên; optimizer cần kiểm tra tương đương trước/sau biến đổi; physical operator cần kiểm tra kết quả và xử lý tài nguyên; runtime cần kiểm tra hủy tác vụ, lỗi một phần và giải phóng bộ nhớ. Một kiểm thử đầu-cuối chỉ xác nhận kết quả tổng thể ở vài trường hợp, khó chỉ ra lớp nào đã gây sai lệch.

## Kết luận

Engine khai báo thường chuyển đặc tả qua nhiều lớp biểu diễn: từ AST và mô hình logic đến logical plan, rồi physical plan và runtime. IR giúp tách cú pháp nguồn khỏi các phép toán mà engine cần xử lý; optimizer tìm các kế hoạch tương đương có chi phí phù hợp; runtime thực hiện kế hoạch trên dữ liệu và tài nguyên thật.

Để pipeline đáng tin cậy, mỗi lớp cần có ngữ nghĩa rõ, các phép biến đổi phải bảo toàn hành vi được cam kết và kế hoạch cần được đánh giá bằng số liệu thực tế. Hiểu đường đi từ đặc tả đến kế hoạch thực thi giúp người phát triển giải thích engine đang làm gì, nhận ra giới hạn tối ưu và cải thiện hiệu năng mà vẫn giữ đúng kết quả.
