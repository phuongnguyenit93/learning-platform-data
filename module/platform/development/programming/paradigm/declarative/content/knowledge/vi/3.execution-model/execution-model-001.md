# Vai trò của trình thông dịch, trình biên dịch và bộ máy suy diễn

Trong lập trình khai báo, người viết mô tả dữ liệu, kết quả, quan hệ, quy tắc, ràng buộc hoặc trạng thái mong muốn. Một engine phải đọc mô tả đó, hiểu ý nghĩa của nó và thực hiện công việc tương ứng. Tùy công nghệ, engine có thể thông dịch biểu thức, biên dịch chúng thành một dạng biểu diễn trung gian, tối ưu kế hoạch thực thi, suy diễn kết luận hoặc liên tục điều chỉnh trạng thái hệ thống.

Ba khái niệm **trình thông dịch (interpreter)**, **trình biên dịch (compiler)** và **bộ máy suy diễn (inference engine)** thường xuất hiện trong cùng một hệ thống nhưng đảm nhiệm những vai trò khác nhau:

- Trình thông dịch đánh giá một biểu diễn chương trình hoặc kế hoạch thực thi.
- Trình biên dịch chuyển mô tả ở một mức trừu tượng sang dạng biểu diễn khác để kiểm tra, tối ưu hoặc thực thi.
- Bộ máy suy diễn áp dụng sự kiện và quy tắc để tìm ra những kết luận phù hợp với câu hỏi.

Chúng không phải ba lựa chọn loại trừ lẫn nhau. Một hệ thống có thể phân tích và biên dịch quy tắc trước, sau đó dùng inference engine để suy luận; một DSL có thể được thông dịch trực tiếp hoặc biên dịch sang bytecode; cơ sở dữ liệu có thể tối ưu truy vấn thành kế hoạch vật lý rồi dùng executor để chạy kế hoạch đó.

## 1. Nhìn toàn bộ đường đi từ khai báo đến kết quả

Một chương trình khai báo thường đi qua nhiều lớp. Tên và ranh giới chính xác của các lớp thay đổi theo công nghệ, nhưng sơ đồ dưới đây giúp định vị vai trò của từng thành phần.

~~~mermaid
flowchart TD
    A["Khai báo nguồn: SQL, rule, DSL, cấu hình"] --> B["Phân tích cú pháp"]
    B --> C["AST hoặc biểu diễn cú pháp"]
    C --> D["Kiểm tra ngữ nghĩa và kiểu"]
    D --> E["Biểu diễn trung gian"]
    E --> F["Chuẩn hóa và tối ưu"]
    F --> G["Kế hoạch hoặc mã thực thi"]
    G --> H["Interpreter, runtime hoặc executor"]
    G --> I["Inference engine hoặc solver"]
    H --> J["Kết quả hoặc tác dụng phụ"]
    I --> J
    J --> K["Quan sát, kiểm thử và phản hồi"]
~~~

Đây là bản đồ khái niệm, không phải pipeline bắt buộc cho mọi sản phẩm. Một interpreter nhỏ có thể đi từ AST thẳng đến kết quả. Một bộ suy diễn có thể nhận facts và rules đã được nạp sẵn. Một controller có thể đọc cấu hình đã được giải mã rồi đi thẳng vào vòng đối soát. Một hệ thống lớn có thể có nhiều bước biên dịch và nhiều runtime khác nhau.

Có thể dùng bốn câu hỏi để hiểu một engine:

1. **Nó nhận đầu vào gì?** Văn bản truy vấn, cây cú pháp, bytecode, tập facts, mô hình ràng buộc hay cấu hình trạng thái?
2. **Nó chuyển đổi hoặc suy luận điều gì?** Phân tích cú pháp, kiểm tra kiểu, tối ưu kế hoạch, áp dụng quy tắc hay tìm nghiệm?
3. **Nó tạo ra điều gì?** Kế hoạch, mã thực thi, tập kết luận, một nghiệm, tập kết quả hoặc hành động thay đổi hệ thống?
4. **Điều gì được quan sát và kiểm soát?** Thời gian chạy, bộ nhớ, lỗi, tính đúng đắn, transaction và tác dụng phụ?

## 2. Trình biên dịch: chuyển mô tả sang dạng phù hợp hơn

Trình biên dịch nhận một biểu diễn ở mức nguồn và chuyển nó sang một biểu diễn khác. Đầu vào có thể là ngôn ngữ lập trình, SQL, biểu thức DSL hoặc tập quy tắc. Đầu ra có thể là mã máy, bytecode, cây cú pháp đã chuẩn hóa, biểu diễn trung gian (IR), query plan hoặc một dạng dữ liệu mà runtime có thể xử lý.

### 2.1. Các công việc thường gặp

Một compiler có thể thực hiện những công việc sau:

- **Phân tích cú pháp:** kiểm tra chuỗi đầu vào có tuân theo grammar và tạo cấu trúc cú pháp hay không.
- **Phân tích ngữ nghĩa:** kiểm tra tên, kiểu, phạm vi biến, chữ ký hàm và các quy tắc ngữ nghĩa.
- **Chuẩn hóa:** chuyển nhiều cách viết tương đương về một dạng thống nhất để xử lý dễ hơn.
- **Tạo biểu diễn trung gian:** chuyển cấu trúc nguồn thành AST, IR hoặc một mô hình logic khác.
- **Tối ưu:** loại bỏ phép tính dư thừa, đẩy điều kiện lọc xuống sớm hơn, rút gọn biểu thức hoặc chọn cách biểu diễn hiệu quả.
- **Sinh mã hoặc kế hoạch:** tạo mã máy, bytecode, mã nguồn khác hoặc kế hoạch thực thi cho một engine.

Không phải compiler nào cũng thực hiện tất cả các bước. Một bộ xử lý SQL có thể tập trung tạo và tối ưu query plan; một compiler ngôn ngữ tổng quát có thể sinh mã máy; một DSL nhỏ có thể chỉ chuyển biểu thức thành AST đã kiểm tra kiểu.

### 2.2. Vì sao biểu diễn trung gian quan trọng?

Biểu diễn nguồn thường thuận tiện cho con người, còn runtime cần cấu trúc rõ ràng để xử lý. Ví dụ, truy vấn:

~~~sql
SELECT customer_id
FROM orders
WHERE status = 'PAID'
  AND total_amount > 1000000;
~~~

Mô tả các mã khách hàng lấy từ những dòng đơn hàng thỏa hai điều kiện; nếu một khách hàng có nhiều đơn phù hợp, kết quả SQL có thể chứa mã đó nhiều lần vì truy vấn chưa dùng DISTINCT. Bộ xử lý SQL có thể tạo một logical plan gồm phép lọc và phép chiếu. Bộ tối ưu có thể chuẩn hóa biểu thức, dùng thống kê và chỉ mục để chọn physical plan. Executor sau đó chạy các toán tử vật lý như scan, filter và projection.

~~~mermaid
flowchart LR
    A["SQL nguồn"] --> B["Logical plan"]
    B --> C["Optimizer"]
    C --> D["Physical plan"]
    D --> E["Executor"]
    E --> F["Các dòng kết quả"]
~~~

Logical plan nói về phép toán cần có ở mức logic. Physical plan mô tả cách cụ thể để thực hiện chúng, chẳng hạn quét bảng hay dùng index scan, hash join hay nested-loop join. Hai physical plan khác nhau có thể tạo cùng kết quả logic nhưng có chi phí khác nhau.

### 2.3. Compiler không đồng nghĩa với thực thi

Biên dịch thường tạo ra một thứ có thể được thực thi, nhưng compiler không nhất thiết chạy chương trình đó. Runtime, virtual machine, executor hoặc một hệ thống bên ngoài sẽ đảm nhiệm việc thực thi.

Điều này đặc biệt quan trọng trong lập trình khai báo: compiler có thể biến một mô tả thành kế hoạch, nhưng engine vẫn phải đánh giá dữ liệu, suy luận kết luận hoặc thực hiện hành động. Việc có compiler không làm mất vai trò của runtime.

## 3. Trình thông dịch: đánh giá biểu diễn và điều phối thực thi

Trình thông dịch nhận một biểu diễn đã phân tích hoặc một dạng mã trung gian rồi đánh giá nó. Tùy thiết kế, interpreter có thể đi trực tiếp trên AST, đọc bytecode hoặc điều phối một kế hoạch gồm nhiều toán tử.

### 3.1. Hai cách tổ chức phổ biến

**Thông dịch AST:** interpreter duyệt cây cú pháp và thực hiện ý nghĩa của từng nút. Ví dụ, một DSL biểu thức điều kiện có thể có nút so sánh, nút AND và nút tham chiếu trường. Interpreter lấy dữ liệu đầu vào, đánh giá từng nút rồi trả về true hoặc false.

**Thông dịch bytecode hoặc IR:** compiler chuyển chương trình sang các lệnh trung gian đơn giản hơn. Một virtual machine đọc từng lệnh và cập nhật stack, thanh ghi hoặc trạng thái thực thi. Dạng này tách cú pháp nguồn khỏi runtime và có thể giúp triển khai nhiều ngôn ngữ trên cùng một máy ảo.

### 3.2. Ví dụ một DSL quy tắc

Giả sử ứng dụng có DSL đơn giản để xác định khách hàng được giảm giá:

~~~text
customer.tier == "gold" AND order.total >= 1000000
~~~

Một interpreter có thể:

1. Đọc AST của biểu thức.
2. Tra cứu giá trị customer.tier và order.total trong ngữ cảnh hiện tại.
3. Đánh giá phép so sánh thứ nhất.
4. Đánh giá phép so sánh thứ hai nếu cần.
5. Kết hợp kết quả theo quy tắc AND.
6. Trả về kết quả điều kiện cho phần xử lý nghiệp vụ.

Nếu biểu thức được đánh giá nhiều lần, hệ thống có thể cache AST hoặc biên dịch biểu thức sang bytecode để giảm chi phí. Dù vậy, ngữ nghĩa của điều kiện vẫn do DSL định nghĩa.

### 3.3. Interpreter không mặc nhiên chậm

Interpreter thường được mô tả là linh hoạt nhưng chậm hơn compiler. Đây chỉ là một xu hướng trong một số kiến trúc, không phải quy luật tuyệt đối. Hiệu năng phụ thuộc vào cách biểu diễn, tối ưu, cache, runtime, dữ liệu và chi phí gọi hàm. Interpreter có thể tối ưu biểu thức, cache kết quả phân tích hoặc dùng JIT để biên dịch những đoạn chạy thường xuyên.

Ngược lại, mã đã biên dịch cũng có thể chạy chậm nếu thuật toán, cấu trúc dữ liệu hoặc kế hoạch thực thi không phù hợp. Khi đánh giá, cần đo hành vi thực tế thay vì suy luận từ nhãn “compiled” hay “interpreted”.

## 4. Bộ máy suy diễn: áp dụng sự kiện và quy tắc để tìm kết luận

Bộ máy suy diễn nhận một tập sự kiện (facts), quy tắc (rules) và thường cả câu hỏi (query). Nó tìm những kết luận được hỗ trợ bởi các dữ kiện và quy tắc đó. Đây là thành phần trung tâm của lập trình logic và một số hệ thống rule-based.

### 4.1. Fact, rule và query

- **Fact:** một sự kiện hoặc quan hệ được cung cấp, chẳng hạn parent(mai, an).
- **Rule:** một mệnh đề cho biết có thể suy ra quan hệ nào khi các điều kiện khác đúng.
- **Query:** câu hỏi yêu cầu engine tìm các giá trị hoặc kết luận thỏa mãn.
- **Predicate:** tên của một quan hệ cùng danh sách đối số, ví dụ parent(X, Y).
- **Variable:** ký hiệu đại diện cho giá trị chưa biết.

Ví dụ theo phong cách Datalog:

~~~prolog
edge(a, b).
edge(b, c).
edge(c, d).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :- edge(X, Y), reachable(Y, Z).

?- reachable(a, Who).
~~~

Các facts mô tả các cạnh của đồ thị. Quy tắc đầu tiên cho biết một cạnh trực tiếp cũng là quan hệ reachable. Quy tắc thứ hai cho biết nếu có cạnh từ X đến Y và Y reachable đến Z thì X reachable đến Z. Câu hỏi cuối yêu cầu tìm các đỉnh có thể đến được từ a. Ví dụ minh họa ngữ nghĩa logic; cú pháp và thứ tự đánh giá thực tế tùy engine.

### 4.2. Unification và matching

**Unification** là quá trình tìm cách gán biến để hai biểu thức hoặc hai quan hệ tương thích với nhau. Khi engine xét một rule, nó phải tìm các giá trị khiến phần điều kiện của rule khớp với facts hoặc các kết luận đã có.

Ví dụ, với fact parent(mai, an) và mẫu parent(X, Y), engine có thể gán X = mai và Y = an. Phép gán đó được dùng để kiểm tra phần còn lại của rule hoặc tạo kết luận mới.

Một số hệ rule dùng matching giữa mẫu điều kiện và dữ liệu sự kiện. Với hệ thống nhiều facts và nhiều rules, engine có thể dùng cấu trúc chỉ mục hoặc mạng matching như RETE để tránh so khớp lại toàn bộ dữ liệu sau mỗi thay đổi.

### 4.3. Forward chaining và backward chaining

Hai chiến lược suy diễn thường gặp là:

| Chiến lược | Cách bắt đầu | Cách hoạt động | Phù hợp khi |
|---|---|---|---|
| Forward chaining (suy diễn tiến) | Từ facts đã biết | Kích hoạt các rule có điều kiện thỏa mãn, sinh facts mới và tiếp tục | Có dữ liệu sự kiện liên tục đến và muốn cập nhật các kết luận liên quan |
| Backward chaining (suy diễn lùi) | Từ mục tiêu hoặc query | Tìm rule có thể chứng minh mục tiêu, rồi truy ngược các điều kiện cần chứng minh | Có câu hỏi cụ thể và muốn chỉ tìm những gì cần thiết để trả lời |

Ví dụ, hệ thống phân quyền có thể dùng forward chaining để cập nhật các quyền suy ra khi một quan hệ thành viên thay đổi. Một truy vấn logic kiểu Prolog thường dùng backward chaining để chứng minh mục tiêu từ các facts và rules.

Đây là hai chiến lược phổ biến, không phải toàn bộ các thuật toán suy luận. Một engine có thể kết hợp nhiều chiến lược hoặc tổ chức đánh giá theo mô hình khác.

### 4.4. Fixed point và đệ quy

Trong Datalog dương trên một miền dữ liệu hữu hạn, engine có thể áp dụng rules lặp đi lặp lại để bổ sung các facts mới cho đến khi không còn kết luận mới. Tập facts ổn định đó là một **fixed point** (điểm bất động) của phép suy diễn.

Ý tưởng tổng quát:

1. Bắt đầu từ facts ban đầu.
2. Tìm các rule có điều kiện đúng.
3. Sinh các kết luận mới.
4. Thêm kết luận mới vào tập facts.
5. Lặp đến khi không còn kết luận mới.

Với quy tắc đệ quy, engine cần kiểm soát việc lặp và tránh xử lý lại vô ích. Một số engine dùng semi-naive evaluation để tập trung vào facts mới sinh ở vòng trước. Khi có phủ định, hàm ngoài hoặc các cấu trúc mạnh hơn, điều kiện để suy luận kết thúc và ý nghĩa của kết quả có thể phức tạp hơn; không thể mặc định mọi chương trình logic đều kết thúc.

### 4.5. Inference engine khác constraint solver

Inference engine tập trung suy ra kết luận từ facts và rules. Constraint solver tập trung tìm cách gán giá trị cho biến sao cho các ràng buộc cùng đúng.

Ví dụ:

- Hỏi “An có phải hậu duệ của Mai không?” là một câu hỏi suy luận quan hệ.
- Hỏi “Có thể xếp 12 nhân viên vào 6 ca mà không ai bị trùng lịch không?” là bài toán tìm nghiệm ràng buộc.

Solver cũng có thể thực hiện constraint propagation để suy ra miền giá trị nào không còn khả thi. Tuy nhiên, mục tiêu và mô hình tính toán của nó khác với việc suy diễn quan hệ từ facts và rules. Một hệ thống lớn có thể kết hợp cả hai.

## 5. Ba vai trò khác nhau nhưng có thể phối hợp

| Thành phần | Câu hỏi chính | Đầu vào thường gặp | Kết quả trực tiếp |
|---|---|---|---|
| Compiler | Chuyển mô tả sang biểu diễn nào để kiểm tra, tối ưu hoặc thực thi? | Source, AST, rules, query | AST đã chuẩn hóa, IR, bytecode, mã máy hoặc kế hoạch |
| Interpreter/runtime | Đánh giá biểu diễn này như thế nào? | AST, bytecode, IR hoặc execution plan | Giá trị, dòng dữ liệu, kết quả thao tác hoặc hành động |
| Inference engine | Những kết luận nào suy ra được từ facts và rules? | Facts, rules, query | Các binding, kết luận hoặc tập facts mới |
| Constraint solver | Có cách gán biến nào thỏa các điều kiện? | Biến, miền giá trị, constraints, objective | Một hoặc nhiều nghiệm, trạng thái vô nghiệm hoặc chưa xác định |
| Controller/reconciler | Cần làm gì để trạng thái thực tế tiến tới trạng thái đích? | Desired state và observed state | Các hành động điều chỉnh cùng trạng thái mới |

Các thành phần này có thể xếp thành một chuỗi. Ví dụ, một DSL chính sách có compiler chuyển biểu thức thành IR, interpreter đánh giá IR cho từng giao dịch, còn inference engine bổ sung các quan hệ tư cách thành viên được suy ra từ dữ liệu tổ chức. Nếu chính sách còn cần phân bổ tài nguyên, constraint solver có thể giải bài toán phân công.

Không nên gọi mọi thành phần thực thi là interpreter, hoặc gọi mọi thuật toán tự động tạo kết quả là inference engine. Hãy dựa vào đầu vào, phép biến đổi và kết quả mà thành phần đảm nhiệm.

## 6. Nhìn vai trò của engine trong các họ khai báo

### 6.1. SQL: compiler-like planner và query executor

Với SQL, hệ quản trị cơ sở dữ liệu thường phân tích câu truy vấn, kiểm tra tên bảng/cột và kiểu, tạo logical plan, tối ưu rồi chọn physical plan. Executor thực hiện các toán tử và trả về dòng kết quả.

Compiler và optimizer có thể được tách thành nhiều module hoặc cùng nằm trong query processor. Executor có thể chạy các toán tử vật lý theo dạng iterator, vectorized execution hoặc mã được sinh riêng. Vì thế, nói SQL được “biên dịch” chỉ mô tả một phần đường đi; cần xem engine cụ thể dùng cách thực thi nào.

Điểm cần quan sát là query plan. Nó cho biết engine chọn scan, join, sort hay aggregate ra sao. Nếu truy vấn chậm, hãy xem số dòng ước lượng và thực tế, chỉ mục, phép join và chi phí từng toán tử trước khi sửa câu SQL một cách cảm tính.

### 6.2. Java Stream: compiler của Java và runtime của pipeline

Java compiler biên dịch mã Java và lambda thành bytecode theo cơ chế của ngôn ngữ và phiên bản Java. Khi chạy, JVM thực thi bytecode; JIT compiler có thể biên dịch những đoạn nóng sang mã máy.

Java Stream API bổ sung một mô hình pipeline. Các phép trung gian như filter và map thường được khai báo trước; thao tác kết thúc như count, collect hoặc reduce mới kích hoạt việc duyệt dữ liệu. Runtime của Stream phối hợp các bước xử lý, còn lambda cung cấp hành vi cho từng phép.

Do đó có nhiều lớp cùng tham gia: Java compiler biên dịch chương trình, JVM runtime thực thi bytecode, JIT có thể tối ưu mã nóng và Stream runtime điều phối pipeline. Không nên nhầm Stream pipeline với một inference engine: nó biến đổi và tổng hợp phần tử theo các hàm được cung cấp, không tự suy ra facts từ một tập logic rules.

### 6.3. Logic và rule engine: inference engine

Trong Prolog hoặc Datalog, parser đọc facts, rules và query; hệ thống có thể chuẩn hóa hoặc biên dịch chúng thành cấu trúc nội bộ. Inference engine sau đó thực hiện unification, matching, tìm kiếm, chaining hoặc đánh giá fixed point tùy mô hình.

Một business rule engine có thể dùng mô hình production rules: khi dữ kiện khớp điều kiện, rule được kích hoạt và có thể tạo kết quả hoặc phát sinh hành động. Đây là cách dùng rules trong nghiệp vụ, có thể khác đáng kể với ngữ nghĩa logic thuần. Cần kiểm tra cơ chế ưu tiên, thứ tự kích hoạt, khả năng lặp và tác dụng phụ của từng rule.

### 6.4. Constraint: mô hình hóa, propagation và search

Người dùng khai báo biến, miền giá trị, ràng buộc và đôi khi cả hàm mục tiêu. Solver xây dựng cấu trúc nội bộ, truyền bá ràng buộc để thu hẹp miền, sau đó tìm kiếm các cách gán còn khả thi.

Solver có thể trả về một nghiệm, nhiều nghiệm, chứng minh vô nghiệm hoặc báo chưa tìm được kết luận trong giới hạn tài nguyên. Cần phân biệt trạng thái **infeasible** (mô hình không có nghiệm) với **unknown/timeout** (chưa xác định được trong thời gian cho phép).

### 6.5. DSL: lựa chọn thông dịch hay biên dịch

DSL không quy định cách thực thi. Một DSL nhỏ có thể được thông dịch trực tiếp từ AST. DSL lớn hơn có thể biên dịch sang IR hoặc bytecode. DSL truy vấn có thể được chuyển thành query plan; DSL chính sách có thể được chuyển thành cây biểu thức hoặc rules cho một inference engine.

Khi thiết kế DSL, cần xác định rõ:

- Cú pháp hợp lệ và cách báo lỗi.
- Kiểu dữ liệu, phạm vi tên và ngữ nghĩa biểu thức.
- Thời điểm kiểm tra: lúc nạp cấu hình, lúc biên dịch hay lúc chạy.
- Biểu diễn đích và runtime chịu trách nhiệm thực thi.
- Quyền truy cập dữ liệu và các tác dụng phụ mà DSL cho phép.

### 6.6. Desired state: controller và vòng đối soát

Trong cấu hình desired state, người dùng mô tả trạng thái đích. Một controller đọc cấu hình, kiểm tra tính hợp lệ, quan sát trạng thái thực tế rồi tính hành động để giảm chênh lệch. Controller lặp lại chu trình này vì trạng thái thực tế có thể thay đổi sau lần xử lý trước.

Controller không nhất thiết là compiler hay inference engine. Nó là thành phần điều phối một vòng phản hồi. Bên trong controller vẫn có thể dùng parser, validator, solver hoặc rule engine. Các hành động như tạo, sửa và xóa tài nguyên cần được thiết kế để retry an toàn và có thể quan sát.

## 7. Ví dụ xuyên suốt: từ chính sách đến kết quả

Giả sử một cửa hàng có chính sách: khách hàng hạng vàng được giảm giá 10% nếu đơn hàng đạt ít nhất một triệu đồng; hạng vàng được suy ra từ tổng chi tiêu trong lịch sử.

Ta có thể chia trách nhiệm:

1. **Nguồn dữ liệu:** lưu các đơn hàng và thông tin khách hàng.
2. **Truy vấn:** SQL lấy tổng chi tiêu theo khách hàng.
3. **Suy luận:** rule engine áp dụng quy tắc để kết luận khách hàng có hạng vàng hay không.
4. **Đánh giá biểu thức:** interpreter hoặc runtime đánh giá điều kiện đơn hàng và tỷ lệ giảm giá.
5. **Thực thi giao dịch:** ứng dụng tính giá cuối cùng và ghi kết quả trong transaction phù hợp.

Một phần rule minh họa:

~~~prolog
gold_customer(Customer) :-
    total_spent(Customer, Amount),
    Amount >= 10000000.
~~~

Một phần biểu thức chính sách minh họa:

~~~text
gold_customer(customer)
AND order.total >= 1000000
THEN discount_rate = 0.10
~~~

Hai đoạn trên là minh họa ý tưởng, không phải cú pháp chuẩn của một engine cụ thể. Phần suy luận xác định tư cách khách hàng dựa trên dữ liệu; phần đánh giá chính sách dùng kết luận đó để quyết định tỷ lệ giảm. Nếu trộn toàn bộ vào một khối mã khó phân biệt, việc kiểm tra và thay đổi chính sách sẽ khó hơn.

Khi thiết kế hệ thống thật, cần làm rõ dữ liệu tổng chi tiêu được cập nhật khi nào, giao dịch đọc dữ liệu ở thời điểm nào, rule nào có ưu tiên nếu chính sách chồng lấn và việc áp dụng giảm giá có được lặp lại an toàn hay không.

## 8. Tối ưu hóa: compiler, interpreter và inference engine tối ưu những gì?

Mỗi thành phần có mục tiêu tối ưu riêng:

| Thành phần | Ví dụ tối ưu | Điều kiện phải giữ |
|---|---|---|
| Compiler | Rút gọn biểu thức, loại mã không thể chạy, chuẩn hóa IR | Giữ nguyên ngữ nghĩa quan sát được |
| Query optimizer | Đổi thứ tự join, chọn index scan, đẩy filter xuống sớm | Trả về kết quả đúng theo ngữ nghĩa truy vấn |
| Interpreter/runtime | Cache AST, cache kết quả phân tích, giảm cấp phát, JIT | Không làm thay đổi kết quả hoặc hành vi được bảo đảm |
| Inference engine | Index facts, chia sẻ phép matching, semi-naive evaluation | Không bỏ sót kết luận hợp lệ và không sinh kết luận sai |
| Constraint solver | Propagation mạnh hơn, heuristic chọn biến, cắt nhánh | Chỉ loại các nhánh đã chứng minh không thể tạo nghiệm hợp lệ |
| Controller | Bỏ qua hành động khi tài nguyên đã đúng, gom thay đổi, retry có kiểm soát | Đưa trạng thái về đích an toàn và có thể lặp |

Tối ưu hóa phải tôn trọng ngữ nghĩa. Ví dụ, đổi thứ tự hai phép lọc thuần có thể an toàn trong nhiều trường hợp; đổi thứ tự các phép có tác dụng phụ có thể làm thay đổi hành vi. Một inference engine có thể chọn thứ tự rule khác nếu ngữ nghĩa bảo đảm cùng tập kết luận, nhưng business rule engine có thể có thứ tự kích hoạt quan sát được. Khi đó, đổi thứ tự không còn là thay đổi nội bộ vô hại.

Với solver, heuristic có thể làm thay đổi thời gian tìm ra nghiệm hoặc nghiệm đầu tiên được trả về. Nếu chỉ yêu cầu một nghiệm bất kỳ, điều này có thể chấp nhận được; nếu yêu cầu nghiệm tối ưu, engine phải có cơ chế chứng minh tối ưu hoặc báo rõ giới hạn tìm kiếm.

## 9. Kiểm thử và gỡ lỗi theo đúng lớp

Khi kết quả sai, đừng chỉ nhìn dòng khai báo. Hãy xác định sai lệch xuất hiện ở lớp nào.

| Lớp | Câu hỏi kiểm tra | Bằng chứng hữu ích |
|---|---|---|
| Cú pháp | Đầu vào có được phân tích đúng không? | Parser error, AST |
| Ngữ nghĩa | Tên, kiểu và điều kiện có ý nghĩa như dự định không? | Type error, validation result, normalized expression |
| Biên dịch/tối ưu | IR hoặc kế hoạch có giữ đúng ý định không? | IR, logical plan, physical plan |
| Thực thi | Runtime có đánh giá đúng dữ liệu và toán tử không? | Trace, log, profiler, kết quả trung gian |
| Suy diễn | Facts và rules nào tạo ra kết luận? | Explanation trace, rule activation, proof hoặc binding |
| Giải ràng buộc | Vì sao có hoặc không có nghiệm? | Solver status, constraint conflict, search statistics |
| Đối soát trạng thái | Vì sao controller tạo hành động? | Desired state, observed state, diff và reconciliation log |

Một bộ kiểm thử hữu ích nên bao gồm:

- **Kiểm thử cú pháp:** đầu vào hợp lệ và không hợp lệ được nhận diện đúng.
- **Kiểm thử ngữ nghĩa:** kiểu, tên, phạm vi và điều kiện biên được xử lý đúng.
- **Kiểm thử tương đương:** các cách viết được cho là tương đương tạo cùng kết quả quan sát được.
- **Kiểm thử quy tắc:** có kết luận cần có và không suy ra kết luận không được phép.
- **Kiểm thử solver:** có nghiệm, nhiều nghiệm, vô nghiệm và trường hợp hết thời gian.
- **Kiểm thử tác dụng phụ:** xác nhận dữ liệu hoặc tài nguyên chỉ thay đổi theo chính sách đã định.
- **Kiểm thử lặp:** chạy lại cùng đầu vào để kiểm tra tính idempotent ở nơi cần có.

Đối với inference engine, một câu trả lời đúng chưa đủ nếu không thể giải thích nó đến từ facts và rules nào. Explanation trace hoặc proof giúp người phát triển truy vết nguồn gốc kết luận. Đối với controller, cần biết trạng thái mong muốn, trạng thái quan sát và hành động đã chọn để hiểu vì sao hệ thống liên tục tạo thay đổi.

## 10. Lộ trình học và thực hành

Có thể học theo thứ tự từ cấu trúc chương trình đến các engine chuyên biệt:

### Chặng 1: Hiểu parser, AST và ngữ nghĩa

Viết một biểu thức số học hoặc điều kiện nhỏ. Quan sát parser tạo AST, sau đó tự đánh giá cây bằng một interpreter đơn giản. Thử đầu vào sai cú pháp và đầu vào đúng cú pháp nhưng sai kiểu để phân biệt hai loại lỗi.

**Mục tiêu:** hiểu vì sao văn bản nguồn phải được phân tích thành cấu trúc trước khi thực thi.

### Chặng 2: Hiểu compiler và biểu diễn trung gian

Lấy một biểu thức, chuyển AST thành một dạng IR đơn giản. Thực hiện một phép tối ưu an toàn như gộp hằng số, rồi so sánh kết quả trước và sau tối ưu.

**Mục tiêu:** hiểu compiler chuyển đổi biểu diễn và phải giữ nguyên ngữ nghĩa.

### Chặng 3: Đọc query plan và runtime

Viết vài truy vấn SQL có filter, join và aggregation. Xem logical plan và physical plan nếu hệ quản trị hỗ trợ; thay đổi dữ liệu hoặc chỉ mục rồi so sánh kế hoạch.

**Mục tiêu:** phân biệt ý định truy vấn với cách executor thực hiện nó.

### Chặng 4: Xây tập facts và rules

Mô tả quan hệ thành viên, quản lý và quyền truy cập. Viết rule suy ra quan hệ bắc cầu, rồi đặt query để lấy kết luận. Thêm dữ liệu mới và quan sát forward hoặc backward chaining nếu engine hỗ trợ.

**Mục tiêu:** hiểu matching, unification, đệ quy và nguồn gốc của kết luận.

### Chặng 5: Thử một constraint solver

Mô hình hóa bài toán phân ca nhỏ với biến, miền giá trị và ràng buộc. Tạo trường hợp có nghiệm, vô nghiệm và nhiều nghiệm. Thử thay heuristic hoặc giới hạn thời gian nếu solver cho phép.

**Mục tiêu:** phân biệt suy diễn quan hệ với tìm kiếm nghiệm và hiểu trạng thái kết quả của solver.

### Chặng 6: Đọc một DSL hoặc controller thực tế

Tìm hiểu một DSL trong miền quen thuộc. Xác định parser, validator, compiler hoặc interpreter của nó. Với desired state, theo dõi một thay đổi từ cấu hình đích qua diff đến hành động đối soát.

**Mục tiêu:** xác định đúng vai trò của từng thành phần trong hệ thống hoàn chỉnh.

## 11. Chọn cách thực thi cho một hệ thống

Khi xây dựng hệ thống khai báo, lựa chọn interpreter, compiler hay inference engine cần dựa vào loại công việc.

- Dùng **interpreter** khi cần đánh giá biểu thức linh hoạt, cú pháp nhỏ, phản hồi nhanh khi nạp cấu hình hoặc dễ mở rộng hành vi.
- Dùng **compiler** khi cần kiểm tra sớm, chuẩn hóa, tối ưu, chuyển đổi sang runtime hiện có hoặc thực thi lặp lại với chi phí thấp hơn.
- Dùng **inference engine** khi bài toán có facts, rules, quan hệ suy ra và query cần chứng minh hoặc tìm kết luận.
- Dùng **constraint solver** khi bài toán cần tìm cách gán biến thỏa nhiều điều kiện hoặc tối ưu một tiêu chí.
- Dùng **controller** khi phải duy trì trạng thái đích trước một môi trường luôn có thể thay đổi.

Nhiều hệ thống thực tế kết hợp các cách này. Ví dụ, compiler kiểm tra và chuyển DSL chính sách thành IR; interpreter đánh giá IR; inference engine cung cấp các quan hệ đã suy ra; solver giải một bài toán phân bổ; controller duy trì worker cần thiết để xử lý công việc. Ranh giới rõ ràng giúp kiểm thử từng phần, quan sát chi phí và xác định nguồn gốc lỗi.

Khi đọc một công nghệ mới, hãy lần theo đường đi của một khai báo cụ thể: nó được phân tích ở đâu, chuyển thành biểu diễn gì, được tối ưu bởi thành phần nào, ai thực thi hoặc suy diễn, và kết quả được quan sát ra sao. Đó là cách thực tế nhất để hiểu vai trò của trình thông dịch, trình biên dịch và bộ máy suy diễn trong lập trình khai báo.
