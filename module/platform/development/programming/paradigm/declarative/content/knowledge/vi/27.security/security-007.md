# Giới hạn độ sâu, kích thước, thời gian và bộ nhớ của đặc tả

Đặc tả khai báo thường được xem như dữ liệu đầu vào: người dùng gửi SQL, DSL, biểu thức, quy tắc, constraint hoặc cấu hình desired state; engine phân tích rồi tự chọn cách thực thi. Nhưng một đặc tả hợp lệ về cú pháp vẫn có thể yêu cầu lượng công việc rất lớn. Một biểu thức lồng sâu có thể làm tràn stack parser; một phép join hoặc constraint search có thể tạo không gian tìm kiếm khổng lồ; một macro/include có thể mở rộng thành hàng triệu node; một pipeline có thể giữ state vượt bộ nhớ; một truy vấn có thể chạy vô hạn hoặc chiếm worker quá lâu.

Vì vậy, giới hạn tài nguyên là một phần của hợp đồng bảo mật và vận hành của ngôn ngữ. Engine cần giới hạn **độ sâu**, **kích thước**, **thời gian** và **bộ nhớ** ở từng giai đoạn; kết hợp kiểm tra tĩnh với ngân sách runtime; cô lập người dùng/tenant; và dừng công việc an toàn khi vượt ngưỡng. Mục tiêu là bảo vệ tính sẵn sàng của dịch vụ mà vẫn đưa ra lỗi rõ ràng để người viết đặc tả biết cần thay đổi điều gì.

## 1. Vì sao một đặc tả khai báo có thể gây cạn tài nguyên?

Một chương trình khai báo không nhất thiết chứa vòng lặp tường minh. Tuy nhiên, engine có thể phải thực hiện nhiều công việc để hiểu và thực thi nó:

- Phân tích cây cú pháp với nhiều cấp lồng nhau.
- Mở rộng macro, template, include hoặc module phụ thuộc.
- Phân giải tên và kiểm tra kiểu trên một AST lớn.
- Tạo logical plan và thử nhiều phương án tối ưu.
- Tìm lời giải trong không gian constraint lớn.
- Thực hiện join, sort, aggregate hoặc recursion trên lượng dữ liệu lớn.
- Giữ state, cache, buffer và intermediate result trong bộ nhớ.
- Gọi connector hoặc dịch vụ ngoài có thể chậm hoặc không phản hồi.

Các rủi ro có thể xuất hiện từ đầu vào cố ý độc hại hoặc từ một đặc tả hợp lệ nhưng vượt quy mô dự kiến. Một dịch vụ nhận đặc tả từ người dùng không tin cậy cần giả định rằng client có thể gửi đầu vào rất lớn, lồng sâu, tạo nhiều nhánh hoặc yêu cầu công việc đắt đỏ.

### 1.1. Resource exhaustion là vấn đề bảo mật

Khi một request tiêu thụ hết CPU, memory, thread, connection hoặc disk tạm, các request khác có thể bị chậm hoặc thất bại. Đây là một dạng từ chối dịch vụ (*denial of service*, DoS).

Ví dụ:

- Một biểu thức lồng hàng chục nghìn cấp làm parser tràn stack.
- Một file DSL nhỏ mở rộng qua include lặp thành cây cấu hình rất lớn.
- Một query tạo tích Descartes giữa hai bảng có cardinality lớn.
- Một constraint solver phải thử quá nhiều nhánh trước khi tìm được lời giải.
- Một regex hoặc UDF tiêu thụ CPU lâu bất thường.
- Một pipeline giữ state cho hàng triệu key mà không có TTL/cleanup.

Không thể chỉ giới hạn kích thước file đầu vào rồi coi hệ thống đã an toàn. Một đặc tả nhỏ vẫn có thể tạo ra công việc lớn sau khi phân tích hoặc khi chạy trên dữ liệu thật.

### 1.2. Bảo vệ cả hệ thống và người dùng hợp lệ

Giới hạn quá thấp có thể từ chối workload hợp lệ; giới hạn quá cao có thể làm một request ảnh hưởng toàn dịch vụ. Cần thiết kế theo loại workload, mức tin cậy, tier dịch vụ và tài nguyên sẵn có.

Giới hạn nên có:

- Giá trị mặc định an toàn.
- Mức tối đa do hệ thống quản trị.
- Khả năng cấu hình trong phạm vi được cấp quyền.
- Ngân sách riêng cho request/tenant và ngân sách tổng của worker.
- Diagnostic cho biết giới hạn nào bị vượt.
- Metric để điều chỉnh dựa trên tải thực tế.

## 2. Phân loại các ngân sách tài nguyên

Một engine nên phân biệt giới hạn theo giai đoạn và loại tài nguyên.

| Giai đoạn | Giới hạn cần xem xét | Ví dụ rủi ro |
| --- | --- | --- |
| Nhận đầu vào | Byte, số dòng, số token, thời gian upload | File đặc tả quá lớn. |
| Parse | Độ sâu lồng, số token, số node AST, stack/depth budget | Cây cú pháp lồng sâu. |
| Expand/resolve | Số include, macro expansion, dependency count, tổng node sau mở rộng | Vòng lặp include hoặc expansion bùng nổ. |
| Analysis | Số symbol, độ sâu type, số constraint, thời gian compile | Phân giải và kiểm tra kiểu tốn CPU. |
| Planning | Số operator, số plan candidate, thời gian optimizer, memory planner | Search space quá lớn. |
| Solve | Search nodes, iterations, timeout, memory | Constraint solver tìm kiếm quá lâu. |
| Execution | Deadline, CPU, memory, rows/bytes, concurrency | Query hoặc pipeline chiếm tài nguyên. |
| Output | Số dòng, byte, kích thước record, tốc độ ghi | Kết quả quá lớn. |
| State lâu dài | Số key, state bytes, TTL, checkpoint size | State tăng không giới hạn. |

Không nên gom mọi giới hạn thành một tham số `max_size` hoặc `timeout`. Một file nhỏ có thể tạo AST lớn; một query nhanh ở planner có thể chạy lâu ở runtime; một tác vụ có memory thấp nhưng dùng CPU cao.

## 3. Giới hạn kích thước đầu vào

Giới hạn đầu vào là lớp bảo vệ sớm nhất và thường rẻ để kiểm tra.

Các giới hạn phổ biến:

- Tổng byte của request hoặc file.
- Số dòng hoặc số document trong một bundle.
- Số ký tự của một literal hoặc identifier.
- Số token sau lexical analysis.
- Số file/module được tham chiếu.
- Tổng byte sau khi giải nén.

### 3.1. Byte khác với ký tự

UTF-8 dùng số byte khác nhau cho các ký tự khác nhau. Nếu giới hạn lưu lượng mạng hoặc bộ nhớ buffer, byte thường là đơn vị phù hợp. Nếu giới hạn độ dài identifier theo semantics ngôn ngữ, có thể cần đếm code point hoặc quy tắc Unicode đã định nghĩa.

Tài liệu phải nêu rõ đơn vị. `maxLength = 256` có thể có nghĩa 256 byte, 256 Unicode code point hoặc 256 code unit; các lựa chọn không tương đương.

### 3.2. Giới hạn sau giải nén

Không chỉ kiểm tra kích thước file nén. Một payload nhỏ có thể giải nén thành dữ liệu lớn. Hãy giới hạn cả:

- Byte nhận vào.
- Byte sau giải nén.
- Tỷ lệ nén tối đa nếu phù hợp.
- Thời gian giải nén.
- Số entry trong archive.

Việc kiểm tra cần streaming và dừng ngay khi vượt ngưỡng, tránh giải nén toàn bộ vào memory rồi mới kiểm tra.

### 3.3. Giới hạn số lượng tài liệu và dependency

Một bundle có thể chứa nhiều file nhỏ nhưng tổng số file, tổng byte hoặc số dependency rất lớn. Hãy giới hạn cả số lượng lẫn tổng kích thước, đồng thời kiểm tra chu trình dependency.

## 4. Giới hạn độ sâu parse và cấu trúc AST

Parser có thể sử dụng đệ quy để xử lý biểu thức lồng nhau. Đầu vào như:

```text
((((((((((((amount + tax))))))))))))
```

có thể làm tăng call stack theo độ sâu. Với đầu vào được kiểm soát kém, nesting depth rất lớn có thể gây stack overflow hoặc làm parser tiêu tốn nhiều CPU.

### 4.1. Max nesting depth

Định nghĩa độ sâu tối đa cho các cấu trúc như:

- Dấu ngoặc biểu thức.
- Block hoặc nested statement.
- Object/list literal.
- Function call lồng nhau.
- Type generic hoặc schema lồng.
- Subquery và nested query.
- Recursive rule hoặc expression tree.

Diagnostic nên chỉ rõ cấu trúc nào vượt ngưỡng và vị trí bắt đầu lồng sâu.

### 4.2. Số node AST

Độ sâu thấp không có nghĩa AST nhỏ. Một biểu thức có hàng trăm nghìn node ở cùng mức vẫn có thể tốn nhiều memory và thời gian phân tích.

Hãy giới hạn:

- Tổng node AST.
- Số child trên một node.
- Số literal và identifier.
- Số function call.
- Số statement/declaration.
- Tổng kích thước chuỗi literal.

### 4.3. Parser đệ quy và parser lặp

Một parser dùng recursion cần depth guard trước khi gọi sâu hơn. Parser lặp với explicit stack có thể kiểm soát memory và phát hiện depth vượt giới hạn rõ ràng hơn, nhưng vẫn cần giới hạn node và token.

Không nên dựa vào stack size mặc định của runtime như một chính sách bảo mật. Stack overflow thường xảy ra quá muộn và có thể làm hỏng worker.

### 4.4. Giới hạn riêng cho type và schema nesting

Schema đệ quy hoặc type lồng có thể làm type checker, serializer và renderer đi sâu vô hạn nếu không có quy tắc. Hãy quy định có hỗ trợ recursive type không; nếu có, cần cơ chế cycle detection và depth budget.

## 5. Giới hạn macro, template, include và expansion

Đặc tả có thể ngắn nhưng mở rộng thành cấu trúc rất lớn.

Ví dụ macro:

```text
macro pair(x) = [x, x]
macro quadruple(x) = pair(pair(x))
```

Nếu macro được lồng hoặc mở rộng lặp, số node có thể tăng nhanh hơn kích thước source.

Hãy giới hạn:

- Số lần macro expansion.
- Độ sâu expansion.
- Tổng số node được sinh ra.
- Tổng byte sau expansion.
- Số include/import và tổng kích thước nội dung.
- Độ sâu dependency graph.
- Chu trình import/include.

### 5.1. Phát hiện chu trình

Với dependency graph, dùng trạng thái thăm như `unvisited`, `visiting`, `visited` hoặc thuật toán phát hiện cycle tương đương. Chỉ kiểm tra độ sâu không đủ vì chu trình có thể xuất hiện ở độ sâu nhỏ.

### 5.2. Giới hạn tổng expansion, không chỉ mỗi macro

Nếu mỗi macro được phép mở rộng tối đa 1.000 node, một đặc tả gọi 10.000 macro vẫn có thể tạo 10 triệu node. Cần budget tổng trên toàn request, ngoài giới hạn cục bộ từng macro.

### 5.3. Source mapping

Khi expansion vượt giới hạn, diagnostic nên chỉ ra cả vị trí lời gọi macro/include và vị trí định nghĩa liên quan. Nếu chỉ báo vị trí trong AST đã mở rộng, người viết đặc tả khó tìm được chỗ sửa.

## 6. Giới hạn độ phức tạp của phân tích và lập kế hoạch

Sau parse, engine phải resolve symbol, kiểm tra type, xây dựng logical plan và tối ưu. Những bước này cũng cần ngân sách.

### 6.1. Giới hạn số symbol và constraint

Có thể đặt giới hạn cho:

- Số bảng, cột, alias và biến.
- Số function/operator trong biểu thức.
- Số constraint và số quan hệ phụ thuộc.
- Độ sâu scope hoặc type inference.
- Số candidate trong overload resolution.

### 6.2. Optimizer search space

Join reordering hoặc rule-based rewrite có thể tạo nhiều plan candidate. Với nhiều quan hệ join, số thứ tự kết hợp tăng rất nhanh. Optimizer cần:

- Giới hạn số candidate hoặc thời gian tối ưu.
- Dùng dynamic programming hoặc heuristic có kiểm soát.
- Dừng sớm khi đã có plan đủ tốt.
- Giữ fallback plan hợp lệ.
- Ghi nhận optimizer budget exhaustion riêng với query invalid.

Nếu optimizer hết thời gian nhưng vẫn có plan an toàn, engine có thể chọn plan đó theo contract. Nếu không có plan khả thi, cần báo lỗi planning rõ ràng.

### 6.3. Constraint solver

Một constraint solver có thể phải khám phá không gian tìm kiếm lớn. Giới hạn có thể gồm:

- Search nodes hoặc branches.
- Iterations.
- Solver time limit.
- Memory limit.
- Số biến, miền giá trị và constraint.

Kết quả `UNSAT` khác với `UNKNOWN` hoặc `TIMEOUT`. Hết ngân sách không chứng minh rằng bài toán vô nghiệm. API và diagnostic phải phân biệt các trạng thái đó.

### 6.4. Complexity guard không thay thế runtime budget

Ước lượng tĩnh có thể nhận diện một số query rủi ro, nhưng dữ liệu thực tế, skew và connector latency vẫn có thể khác dự đoán. Cần kết hợp planner estimate với giới hạn khi thực thi.

## 7. Giới hạn thời gian theo từng giai đoạn

Một timeout tổng thể duy nhất khó cho biết công việc bị kẹt ở đâu. Nên có deadline hoặc budget riêng cho các giai đoạn chính:

- Nhận và parse request.
- Analysis/type checking.
- Planning/optimization.
- Solver search.
- Đợi tài nguyên hoặc connection.
- Thực thi operator.
- Đọc/ghi connector.
- Commit output.

### 7.1. Deadline tổng thể và timeout từng bước

Deadline tổng thể giới hạn thời gian request được phép tồn tại. Timeout từng bước giới hạn một thao tác cụ thể, ví dụ kết nối database hoặc gọi HTTP.

Deadline tổng thể nên được truyền xuống các stage để stage con không tiếp tục làm việc sau khi request đã hết hạn. Không nên cộng timeout riêng của từng stage mà vô tình vượt deadline tổng thể.

### 7.2. Dùng monotonic clock để đo thời lượng

Đo elapsed time nên dùng monotonic clock. Wall clock có thể bị điều chỉnh bởi đồng bộ thời gian hoặc cấu hình hệ thống. Timestamp lịch vẫn hữu ích cho log, nhưng không nên dùng để tính timeout nếu đồng hồ có thể nhảy.

### 7.3. Timeout cần có semantics rõ

Khi hết thời gian, engine cần nói rõ:

- Request bị hủy hoàn toàn hay chỉ dừng stage hiện tại?
- Output đã ghi một phần chưa?
- Có thể retry an toàn không?
- Task con đã nhận cancellation chưa?
- State/checkpoint được giữ hay bỏ?
- Trạng thái kết quả là failed, cancelled, partial hay unknown?

Một timeout ở client không chứng minh server đã dừng. Cần cancellation protocol hoặc query/job status để biết trạng thái thực tế.

## 8. Cancellation phải truyền tới các công việc con

Khi người dùng hủy query hoặc deadline hết hạn, engine nên truyền cancellation qua operator, worker, connector và task con.

Các điểm cần lưu ý:

- Kiểm tra cancellation tại ranh giới batch/record hoặc điểm an toàn.
- Hủy future/task con và đóng resource.
- Gửi cancel tới database hoặc remote service nếu hỗ trợ.
- Ngăn task mới được lập lịch sau khi cancellation đã bắt đầu.
- Giải phóng buffer, temporary file và connection.
- Ghi trạng thái cancellation và lý do.

### 8.1. Cooperative cancellation

Một số tác vụ chỉ dừng khi code kiểm tra cancellation flag. Nếu một UDF hoặc plugin chạy vòng lặp không kiểm tra, nó có thể tiếp tục tiêu thụ CPU sau khi query bị hủy.

Với code không tin cậy, không nên chỉ dựa vào cooperative cancellation. Cần sandbox hoặc process/container isolation để có thể dừng execution ở ranh giới mạnh hơn.

### 8.2. Không coi interrupt là bảo đảm dừng

Java thread interruption là tín hiệu hợp tác. Code có thể bỏ qua hoặc nuốt interrupt; native call hoặc thư viện bên ngoài có thể không dừng ngay. Hệ thống cần deadline ở dependency và cơ chế kết thúc worker khi cần.

### 8.3. Cleanup sau cancellation

Cleanup cũng cần giới hạn thời gian. Nếu đóng resource bị treo, worker có thể tiếp tục bị chiếm. Cần timeout cho cleanup và metric để phát hiện resource leak.

## 9. Ngân sách bộ nhớ

Memory là tài nguyên dễ bị tiêu thụ lớn bởi AST, plan, cache, state, join, sort và intermediate result.

### 9.1. Phân biệt heap, off-heap và memory tổng

Trong JVM, heap không bao gồm mọi vùng nhớ mà tiến trình sử dụng. Buffer direct, native library, thread stack, memory-mapped file và các thành phần khác có thể dùng off-heap hoặc native memory.

Nếu chỉ giới hạn heap, tiến trình vẫn có thể vượt memory limit của container. Hãy theo dõi RSS/container memory và các pool liên quan.

### 9.2. Budget theo request và theo worker

Một request có thể được cấp memory budget riêng, nhưng tổng các request đồng thời vẫn phải nằm trong worker budget.

Ví dụ minh họa:

```text
Worker memory budget:       8 GiB
Reserved for runtime:       2 GiB
Available for query work:   6 GiB
Concurrent query slots:     3
Per-query soft budget:      1.5 GiB
Shared safety reserve:      1.5 GiB
```

Các con số phải được điều chỉnh theo runtime và workload. Không nên chia đều memory một cách cứng nhắc nếu query có profile khác nhau; scheduler có thể cấp quota động nhưng vẫn phải giữ hard limit.

### 9.3. Memory accounting

Engine nên theo dõi memory theo operator hoặc task:

- AST và logical/physical plan.
- Hash table của join/aggregate.
- Sort buffer và shuffle buffer.
- Cache và state.
- Serialization/deserialization buffer.
- UDF/plugin allocation nếu có thể đo.

Nếu một operator vượt budget, engine có thể spill ra disk khi semantics và cấu hình cho phép, giảm concurrency hoặc fail có kiểm soát.

### 9.4. Spill không phải giải pháp miễn phí

Spill giảm memory pressure nhưng tăng I/O, latency và disk usage. Cần giới hạn dung lượng tạm, kiểm tra quyền thư mục, quota và cleanup sau lỗi.

### 9.5. State cần TTL và cleanup

Trong stream processing hoặc rule engine, state có thể tăng theo số key và thời gian. Hãy định nghĩa TTL, watermark cleanup, maximum keys hoặc maximum state bytes khi phù hợp. TTL có thể làm mất dữ liệu state cũ; semantics của việc hết hạn phải được công bố.

## 10. Ngân sách CPU và giới hạn công việc

CPU budget có thể được biểu diễn bằng thời gian CPU, số instruction, số operation hoặc quota của container. Không phải runtime nào cũng cung cấp một bộ đếm CPU chính xác cho từng request.

Các biện pháp:

- Giới hạn concurrency và worker pool.
- Giới hạn số operator/task được tạo.
- Hạn chế UDF hoặc code tùy ý.
- Đặt deadline và cancellation.
- Dùng cost estimate/admission control.
- Dùng cgroup/container quota hoặc cơ chế cô lập tương đương.

CPU quota của container bảo vệ node, nhưng không tự bảo đảm công bằng giữa các tenant trong cùng container. Cần scheduler hoặc quota ở cấp tenant/request.

## 11. Giới hạn dữ liệu trung gian và kết quả đầu ra

Một query có thể nhận input nhỏ nhưng tạo output hoặc intermediate result rất lớn.

Ví dụ tích Descartes:

```sql
SELECT *
FROM customers c
CROSS JOIN products p;
```

Nếu có 100.000 khách hàng và 50.000 sản phẩm, kết quả lý thuyết có 5 tỷ cặp dòng. Cú pháp hợp lệ nhưng có thể vượt memory, network, disk hoặc thời gian.

Hãy xem xét:

- Max rows/bytes trung gian.
- Max output rows/bytes.
- Max group cardinality hoặc distinct keys.
- Max join expansion factor nếu có thể ước lượng.
- Max array/map/list elements.
- Max record size.
- Max shuffle/spill bytes.

### 11.1. Không dùng LIMIT như biện pháp bảo vệ duy nhất

`LIMIT 100` có thể giới hạn output cuối nhưng engine vẫn có thể phải scan, join hoặc sort một lượng lớn dữ liệu trước khi trả 100 dòng. Chỉ một số plan mới có thể push limit xuống nguồn an toàn.

Giới hạn cần đặt tại operator và giai đoạn tạo dữ liệu trung gian, không chỉ tại output.

### 11.2. Partial result cần được gắn nhãn

Nếu engine dừng do budget và trả partial result, caller phải biết kết quả chưa đầy đủ. Không được trả một tập dòng thiếu nhưng đánh dấu thành công như thể đó là kết quả hoàn chỉnh.

Hợp đồng nên phân biệt `SUCCESS`, `PARTIAL`, `CANCELLED`, `TIMED_OUT` và `FAILED`.

## 12. Admission control và cost-based guard

Admission control quyết định có nhận công việc mới vào hệ thống hay không dựa trên tài nguyên và policy.

Một luồng quyết định đơn giản:

```mermaid
flowchart TD
    A[Receive specification] --> B[Static validation]
    B --> C[Estimate cost]
    C --> D{Within policy and capacity?}
    D -->|No| E[Reject or queue with reason]
    D -->|Yes| F[Reserve budget]
    F --> G[Execute under runtime limits]
    G --> H[Release budget and report usage]
```

Cost estimate có thể dùng:

- Số node và depth của AST.
- Số relation, join và candidate plan.
- Statistics về rows/bytes.
- Kích thước state dự kiến.
- CPU/memory profile lịch sử của workload tương tự.
- Capability và giới hạn của connector.

Estimate không chính xác tuyệt đối. Vì vậy, admission control cần kết hợp quota cứng khi runtime và có thể điều chỉnh concurrency theo observed usage.

### 12.1. Reject hay queue?

Nếu tài nguyên tạm thời bận, hệ thống có thể queue công việc với giới hạn queue depth và thời gian chờ. Nếu đặc tả vi phạm hard limit hoặc policy, nên reject sớm thay vì giữ trong queue.

Queue cũng tiêu thụ memory và có thể tạo latency lớn. Cần giới hạn số request, tổng byte và thời gian chờ.

### 12.2. Fairness giữa tenant

Một tenant không nên chiếm hết worker bằng một nhóm query đắt. Có thể dùng:

- Concurrent job quota.
- CPU/memory budget theo tenant.
- Weighted fair scheduling.
- Queue riêng hoặc priority class.
- Rate limit theo thời gian.
- Per-tenant state/output quota.

Giới hạn phải được áp dụng ở server; không tin giá trị quota do client tự gửi.

## 13. Giới hạn cho UDF, plugin và extension

UDF hoặc plugin có thể mở rộng khả năng DSL nhưng cũng mở rộng bề mặt rủi ro.

Nếu cho phép code tùy ý:

- Chạy trong process/container sandbox phù hợp.
- Giới hạn CPU, memory, file/network access.
- Giới hạn thời gian gọi và số lần gọi.
- Xác định quyền capability cần thiết.
- Kiểm soát version và nguồn cung cấp plugin.
- Hạn chế native library hoặc reflection không cần thiết.
- Dừng plugin bị treo theo cơ chế cô lập.

### 13.1. Pure function không có nghĩa là rẻ

Một UDF thuần vẫn có thể chạy thuật toán có độ phức tạp rất cao. Purity giúp optimizer hiểu semantics, nhưng không phải giới hạn tài nguyên. Cần budget riêng cho thời gian, bộ nhớ và kích thước input.

### 13.2. Regex và biểu thức có độ phức tạp xấu

Một số regex engine có thể gặp catastrophic backtracking với pattern và input nhất định. Nếu DSL cho phép regex từ người dùng:

- Chọn engine có giới hạn hoặc đặc tính thời gian an toàn.
- Giới hạn pattern length và input length.
- Đặt timeout hoặc operation budget nếu thư viện hỗ trợ.
- Tránh chạy regex không tin cậy trên thread dùng chung không thể dừng.
- Cân nhắc một tập regex an toàn hoặc RE2-style engine khi phù hợp.

Không nên giả định giới hạn độ dài pattern nhỏ sẽ luôn bảo đảm thời gian tuyến tính.

## 14. Định nghĩa semantics khi vượt giới hạn

Giới hạn chỉ hữu ích nếu hành vi khi vượt ngưỡng rõ ràng và nhất quán.

Một diagnostic nên có:

- Mã lỗi ổn định.
- Resource và limit bị vượt.
- Giá trị quan sát được nếu an toàn để tiết lộ.
- Phase/operator liên quan.
- Request/job/tenant reference.
- Hành động: reject, cancel, spill, queue hoặc truncate nếu được phép.
- Hướng điều tra hoặc cách giảm workload.

Ví dụ:

```text
error[RESOURCE-DEPTH-001]: Đặc tả vượt giới hạn lồng.
  resource: parser nesting depth
  configured limit: 256
  observed depth: 257
  location: rules.dsl:84:19
  action: request rejected before planning
  help: giảm mức lồng hoặc tách biểu thức thành các khai báo có tên.
```

### 14.1. Không âm thầm cắt bớt đặc tả

Nếu AST bị cắt ở node thứ 10.000 rồi engine vẫn chạy phần còn lại, kết quả có thể khác điều người dùng đã khai báo. Trừ khi ngôn ngữ định nghĩa rõ truncation semantics, vượt hard limit nên tạo lỗi rõ ràng.

### 14.2. Không biến timeout thành kết quả hợp lệ

Nếu solver dừng trước khi chứng minh tối ưu hoặc khả thi, phải trả trạng thái `UNKNOWN`, `FEASIBLE_NOT_PROVEN_OPTIMAL` hoặc trạng thái tương ứng của solver. Không được trình bày kết quả chưa được chứng minh như tối ưu toàn cục.

### 14.3. Phân biệt hard limit và soft budget

- **Hard limit:** vượt ngưỡng thì phải từ chối hoặc dừng để bảo vệ hệ thống.
- **Soft budget:** ngưỡng cảnh báo hoặc mục tiêu; engine có thể tiếp tục nếu policy và capacity cho phép.
- **Admission estimate:** ước lượng trước khi chạy; không thay thế hard runtime limit.

## 15. Cấu hình giới hạn an toàn

Một cấu hình ví dụ:

```yaml
specification_limits:
  max_input_bytes: 1048576
  max_tokens: 200000
  max_ast_nodes: 100000
  max_nesting_depth: 256
  max_expansion_nodes: 150000

planning_limits:
  timeout_ms: 5000
  max_plan_candidates: 10000

execution_limits:
  timeout_ms: 60000
  max_memory_bytes: 2147483648
  max_output_rows: 1000000
  max_intermediate_bytes: 4294967296
```

Đây là ví dụ minh họa. Giá trị thực tế cần dựa trên benchmark, tài nguyên và loại workload. Không nên sao chép các con số này vào production mà không đánh giá.

### 15.1. Default, maximum và tenant override

Một thiết kế tốt phân biệt:

- Default của hệ thống.
- Maximum do administrator đặt.
- Quota được cấp cho tenant.
- Request-level option trong phạm vi cho phép.

Client không được tự nâng hard limit. Nếu cho phép request chọn timeout thấp hơn, đó có thể là một quyền an toàn; nếu cho phép chọn cao hơn, cần policy kiểm soát.

### 15.2. Versioning của limit policy

Thay đổi giới hạn có thể làm một đặc tả trước đây chạy được bị từ chối. Hãy version hóa policy, ghi effective configuration vào job metadata và công bố thay đổi có ảnh hưởng tới compatibility.

### 15.3. Tránh cấu hình không nhất quán

Nếu `max_expansion_nodes` lớn hơn rất nhiều `max_ast_nodes` nhưng không có giới hạn tổng sau expansion, engine có thể vẫn tạo cấu trúc khổng lồ. Cần kiểm tra quan hệ giữa các ngưỡng và ngân sách tổng.

## 16. Observability cho việc sử dụng tài nguyên

Không thể điều chỉnh giới hạn tốt nếu không biết workload đang dùng gì.

Các metric hữu ích:

| Nhóm | Metric |
| --- | --- |
| Input | Request bytes, token count, parse duration, AST node count/depth |
| Expansion | Include count, expansion nodes, expanded bytes, cycle count |
| Analysis | Analysis duration, symbol count, type-check nodes |
| Planning | Planning duration, candidate count, plan nodes, optimizer timeout |
| Solver | Search nodes, iterations, solve duration, result status |
| Execution | CPU time, wall time, rows/bytes scanned, output bytes |
| Memory | Peak heap/RSS, operator memory, state bytes, spill bytes |
| Scheduling | Queue depth, queue wait, concurrency, rejected admission |
| Tenant | Usage/quota, throttled jobs, budget exhaustion |

### 16.1. Theo dõi gần giới hạn

Không chỉ đếm số lần vượt hard limit. Hãy xem phân phối usage so với limit, ví dụ p50/p95/p99 của AST depth, planning time và peak memory. Nếu phần lớn workload nằm sát ngưỡng, cần điều chỉnh hoặc tối ưu trước khi người dùng gặp lỗi.

### 16.2. Log có ngữ cảnh nhưng không làm lộ dữ liệu

Ghi request ID, tenant ID phù hợp, phase, resource type, configured limit và measured usage. Tránh ghi toàn bộ source hoặc payload nếu có thể chứa secret hoặc dữ liệu nhạy cảm.

### 16.3. Alert theo xu hướng

Alert có thể dựa trên tỷ lệ budget exhaustion, queue growth, memory pressure, spill rate hoặc số tenant bị throttle. Một alert chỉ dựa trên một request vượt limit có thể tạo noise nếu đó là hành vi được dự kiến.

## 17. Kiểm thử giới hạn và khả năng chống DoS

Giới hạn cần được kiểm thử tại biên, không chỉ kiểm tra trường hợp bình thường.

### 17.1. Boundary tests

Với mỗi giới hạn `L`, kiểm tra:

- Giá trị `L - 1` được chấp nhận nếu các điều kiện khác hợp lệ.
- Giá trị `L` có semantics đúng theo quy ước inclusive/exclusive.
- Giá trị `L + 1` bị từ chối hoặc xử lý theo policy.
- Diagnostic chỉ đúng resource và vị trí.
- Resource được giải phóng sau khi reject.

### 17.2. Depth và size tests

- Nesting sâu hơn parser limit.
- AST nhiều node nhưng độ sâu thấp.
- Identifier/string literal rất dài.
- Nhiều include và macro expansion.
- Dependency graph có cycle.
- Archive nén có expanded size rất lớn.

### 17.3. Time-budget tests

- Parser/optimizer/solver vượt deadline.
- Connector không phản hồi.
- UDF chạy lâu.
- Cancellation trong lúc operator đang chạy.
- Client ngắt kết nối nhưng server cần dừng job.
- Cleanup sau timeout cũng bị giới hạn.

### 17.4. Memory tests

- AST/plan lớn.
- Join hoặc aggregate có cardinality cao.
- State có nhiều key.
- Spill vượt disk quota.
- Nhiều query đồng thời cùng dùng memory.
- Worker bị dừng và resource được giải phóng.

### 17.5. Fuzzing và adversarial input

Fuzz parser, type checker và serializer với đầu vào ngẫu nhiên hoặc có chủ đích. Kiểm tra crash, stack overflow, hang, memory growth và diagnostic không kiểm soát.

Fuzzing cần chạy trong môi trường cô lập có timeout và memory limit để bản thân test không gây ảnh hưởng hệ thống dùng chung.

### 17.6. Multi-tenant isolation tests

Tạo workload của một tenant tiêu thụ nhiều tài nguyên và xác nhận tenant khác vẫn có thể hoàn thành công việc trong giới hạn SLO/quota đã định. Kiểm tra fairness, cancellation, queue isolation và quota accounting.

## 18. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách cải thiện |
| --- | --- | --- |
| Chỉ giới hạn file đầu vào | Expansion hoặc runtime vẫn có thể bùng nổ | Giới hạn từng phase và tổng ngân sách. |
| Chỉ giới hạn depth | AST rộng vẫn quá lớn | Giới hạn cả node count, token và byte. |
| Chỉ có timeout tổng | Không biết phase bị kẹt và khó hủy đúng | Budget theo stage và deadline propagation. |
| Chỉ giới hạn JVM heap | Native/off-heap/container memory vẫn cạn | Theo dõi RSS và giới hạn tiến trình/container. |
| Dựa vào thread interrupt | UDF hoặc native call có thể không dừng | Sandbox và deadline ở dependency. |
| Chỉ dùng LIMIT | Intermediate join/sort vẫn khổng lồ | Giới hạn operator, intermediate bytes và scan budget. |
| Retry khi hết quota | Tăng tải và tạo retry storm | Phân biệt capacity, transient và hard policy error. |
| Trả partial result như success | Caller dùng dữ liệu không đầy đủ | Gắn trạng thái PARTIAL/TIMED_OUT rõ ràng. |
| Tin quota do client gửi | Người dùng tự nâng giới hạn | Enforce policy ở server. |
| Chỉ kiểm thử giới hạn ở mức unit | Bỏ sót tranh chấp nhiều tenant | Có load và isolation test. |

## 19. Quy trình thiết kế resource limits

Khi triển khai một DSL hoặc engine nhận đặc tả không tin cậy, hãy làm theo các bước:

1. **Lập threat model:** xác định ai gửi đặc tả, quyền gì và tài nguyên dùng chung nào có thể bị ảnh hưởng.
2. **Liệt kê giai đoạn:** ingress, parse, expand, analysis, planning, solve, execute, output và state.
3. **Chọn đơn vị:** byte, token, node, depth, CPU time, wall time, memory, rows, bytes hoặc concurrency.
4. **Đặt hard limit:** bảo vệ stack, heap/RSS, worker, disk và dependency.
5. **Đặt soft budget:** cảnh báo và admission threshold trước khi chạm hard limit.
6. **Truyền deadline:** bảo đảm stage con và connector nhận cùng deadline còn lại.
7. **Triển khai cancellation:** dừng task, đóng resource và xác định partial side effect.
8. **Cô lập tenant/plugin:** quota, scheduler, sandbox và quyền capability.
9. **Định nghĩa failure semantics:** reject, queue, cancel, spill hoặc partial result có nhãn.
10. **Instrument usage:** ghi measured usage, limit, phase và correlation ID.
11. **Kiểm thử biên/adversarial:** depth, size, timeout, memory, expansion và multi-tenant.
12. **Điều chỉnh bằng dữ liệu:** xem phân phối usage và cập nhật policy có version.

## 20. Liên hệ với lập trình khai báo

Lập trình khai báo cho phép người viết mô tả kết quả, quy tắc hoặc trạng thái mong muốn; engine chịu trách nhiệm tìm cách thực hiện. Sự tách biệt này làm cho đặc tả có thể ngắn nhưng chi phí thực thi không nhất thiết nhỏ.

Một engine an toàn cần bảo vệ toàn bộ vòng đời:

- Đặc tả không thể làm parser tràn stack hoặc tạo AST vô hạn.
- Expansion và dependency graph phải có giới hạn tổng.
- Analysis, optimizer và solver phải có ngân sách thời gian/công việc.
- Runtime phải có deadline, CPU/memory budget và cancellation.
- Intermediate data, output và state phải có quota.
- Tenant và plugin không được chiếm tài nguyên dùng chung ngoài policy.
- Khi vượt ngưỡng, hệ thống phải báo trạng thái rõ và không giả vờ rằng kết quả chưa hoàn chỉnh là thành công.

Giới hạn tài nguyên không làm mất tính khai báo. Chúng xác định miền mà engine cam kết xử lý và giúp hệ thống duy trì tính sẵn sàng khi gặp đặc tả lớn, dữ liệu bất thường hoặc đầu vào cố ý gây quá tải.

## Kết luận

Hãy giới hạn độ sâu và kích thước ở cả source lẫn cấu trúc sau expansion; đặt deadline riêng cho parse, planning, solving và execution; quản lý memory/CPU theo request, worker và tenant; giới hạn intermediate result, output và state; đồng thời hỗ trợ cancellation và cleanup thực sự.

Static validation và cost estimate giúp từ chối sớm công việc rõ ràng vượt policy, nhưng không thay thế runtime enforcement. Diagnostic cần nêu resource, limit, phase và hành động; trạng thái timeout, partial, unknown và unsatisfiable phải được phân biệt. Khi các giới hạn được đo, kiểm thử ở biên và áp dụng công bằng giữa tenant, engine có thể tiếp nhận đặc tả không tin cậy mà vẫn bảo vệ tính sẵn sàng và tính đúng đắn của hệ thống.
