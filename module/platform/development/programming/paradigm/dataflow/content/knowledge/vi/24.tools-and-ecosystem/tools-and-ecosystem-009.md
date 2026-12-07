# Bảng tính như một ví dụ về phụ thuộc và tính toán lại

Bảng tính là một ví dụ trực quan và gần gũi về lập trình dataflow. Người dùng nhập dữ liệu vào các ô, viết công thức để tham chiếu những ô khác, rồi nhận kết quả được tính lại khi dữ liệu nguồn thay đổi. Mỗi ô chứa công thức có thể được xem như một phép tính; các tham chiếu trong công thức tạo ra quan hệ phụ thuộc giữa các phép tính.

Ví dụ, ô D2 chứa công thức nhân số lượng ở B2 với đơn giá ở C2. Ô E2 tính thuế dựa trên D2, còn F2 cộng tiền hàng và thuế. Khi B2 thay đổi, kết quả D2, E2 và F2 cần được cập nhật. Người dùng không phải tự tìm và chạy lại từng công thức theo đúng thứ tự; ứng dụng bảng tính theo dõi dependency và tổ chức việc tính toán lại.

Mô hình này thể hiện những ý tưởng cốt lõi của dataflow: giá trị được truyền qua các phép tính, đồ thị phụ thuộc quyết định thứ tự thực thi, thay đổi ở upstream có thể làm downstream trở nên lỗi thời, và chỉ phần liên quan cần được tính lại trong nhiều trường hợp.

Bài học thuộc chương **Công cụ và hệ sinh thái** của module DATAFLOW_PROGRAMMING. Trọng tâm là hiểu bảng tính như một dataflow graph, cách công thức tạo dependency, cách ứng dụng xác định vùng cần recalculation, và những giới hạn cần lưu ý khi dùng bảng tính làm mô hình cho một hệ thống dataflow lớn hơn.

## 1. Từ ô dữ liệu đến phép tính

Một bảng tính thường có ba loại ô:

- **Ô đầu vào:** chứa dữ liệu do người dùng nhập hoặc dữ liệu được nhập từ nguồn khác, ví dụ số lượng, đơn giá, ngày giao dịch.
- **Ô công thức:** chứa biểu thức tính toán dựa trên giá trị của các ô khác.
- **Ô kết quả:** hiển thị giá trị được tạo ra bởi công thức, có thể tiếp tục được công thức khác sử dụng.

Ví dụ một bảng tính đơn hàng:

| Ô | Nội dung | Vai trò |
|---|---|---|
| A2 | SKU-01 | Mã sản phẩm |
| B2 | 3 | Số lượng |
| C2 | 120000 | Đơn giá |
| D2 | =B2*C2 | Thành tiền |
| E2 | =D2*10% | Thuế |
| F2 | =D2+E2 | Tổng thanh toán |

B2 và C2 là nguồn dữ liệu. D2 là phép nhân. E2 phụ thuộc D2. F2 phụ thuộc cả D2 và E2. Công thức không chỉ mô tả một con số; nó mô tả cách kết quả được tạo ra từ các dependency.

Khi B2 đổi từ 3 thành 4, D2 phải được tính lại. Vì E2 và F2 sử dụng D2, chúng cũng cần được cập nhật. A2 không nằm trên đường phụ thuộc của các công thức này nên thay đổi A2 không nhất thiết làm D2, E2 hoặc F2 phải tính lại.

## 2. Công thức tạo ra cạnh phụ thuộc

Một công thức tham chiếu ô khác tạo ra quan hệ dependency. Nếu D2 chứa công thức nhân B2 với C2, ta có hai cạnh từ B2 và C2 tới D2.

Quy ước trong bài:
- Node là một ô hoặc một phép tính.
- Edge có hướng từ dependency tới node sử dụng dependency đó.
- Node downstream chỉ có thể tính khi các giá trị upstream cần thiết đã sẵn sàng.

~~~mermaid
flowchart LR
    B["B2: quantity"] --> D["D2: amount"]
    C["C2: unit price"] --> D
    D --> E["E2: tax"]
    D --> F["F2: total"]
    E --> F
~~~

Đồ thị cho thấy D2 có hai dependency; E2 có một dependency; F2 có hai dependency. Một thay đổi ở B2 lan truyền theo các cạnh tới D2, E2 và F2.

Chiều của cạnh rất quan trọng. Công thức tại F2 tham chiếu D2 và E2, vì vậy F2 phụ thuộc vào chúng. Khi xây đồ thị, không nên đảo chiều cạnh chỉ vì công thức được viết trong ô downstream.

## 3. Dependency graph khác với bố cục hàng và cột

Vị trí của ô trên màn hình không quyết định thứ tự tính toán. Một công thức ở hàng 100 có thể phụ thuộc vào một ô ở hàng 2; một ô ở sheet khác có thể là dependency của ô hiện tại. Các công thức có thể tham chiếu theo chiều ngang, chiều dọc hoặc qua nhiều sheet.

Ví dụ:
- Tổng doanh thu ở sheet Summary phụ thuộc vào vùng dữ liệu trong sheet Sales.
- Tỷ giá ở sheet Config được dùng bởi nhiều công thức chuyển đổi tiền tệ.
- Một bảng tra cứu sản phẩm cung cấp đơn giá cho nhiều dòng đơn hàng.
- Một ô tổng hợp có thể phụ thuộc vào cả một vùng, chẳng hạn SUM(B2:B100).

Do đó, nhìn bảng tính như một lưới hai chiều là chưa đủ. Khi phân tích dataflow, hãy chuyển sự chú ý từ vị trí ô sang các tham chiếu trong công thức. Đồ thị dependency phản ánh quan hệ tính toán thực tế, còn lưới hàng/cột chỉ là cách trình bày và địa chỉ hóa dữ liệu.

## 4. Ví dụ đầy đủ: bảng tính tính giá đơn hàng

Giả sử mỗi dòng đơn hàng có số lượng, đơn giá, chiết khấu, tiền hàng, thuế và tổng thanh toán:

| Cột | Tên | Công thức hoặc dữ liệu ở dòng 2 |
|---|---|---|
| A | SKU | SKU-01 |
| B | Quantity | 3 |
| C | Unit price | 120000 |
| D | Discount rate | 5% |
| E | Gross amount | =B2*C2 |
| F | Discount | =E2*D2 |
| G | Net amount | =E2-F2 |
| H | Tax | =G2*10% |
| I | Payable | =G2+H2 |

Đồ thị phụ thuộc:

~~~mermaid
flowchart TD
    B["B2 Quantity"] --> E["E2 Gross"]
    C["C2 Unit price"] --> E
    E --> F["F2 Discount"]
    D["D2 Discount rate"] --> F
    E --> G["G2 Net"]
    F --> G
    G --> H["H2 Tax"]
    G --> I["I2 Payable"]
    H --> I
~~~

Nếu số lượng B2 thay đổi, các node downstream trong graph đều có thể bị ảnh hưởng. Nếu chỉ tên SKU ở A2 thay đổi và không có công thức nào dùng A2, các phép tính tiền không cần chạy lại. Đây là khác biệt giữa cập nhật dữ liệu hiển thị và cập nhật dependency thực sự.

Ví dụ cũng cho thấy một node có thể có nhiều input và một input có thể cấp dữ liệu cho nhiều node. E2 là dependency dùng chung của F2 và G2. G2 tiếp tục được dùng bởi H2 và I2. Đó là cấu trúc fan-out/fan-in quen thuộc của dataflow.

## 5. Thứ tự tính toán và topological order

Nếu dependency graph là DAG (directed acyclic graph), ứng dụng có thể tính các node theo thứ tự topo. Một node chỉ được tính sau khi tất cả dependency cần thiết của nó đã có giá trị mới.

Với bảng tính đơn hàng:
1. Đọc B2, C2 và D2.
2. Tính E2.
3. Tính F2 từ E2 và D2.
4. Tính G2 từ E2 và F2.
5. Tính H2 từ G2.
6. Tính I2 từ G2 và H2.

Các node độc lập ở cùng một tầng có thể được tính theo bất kỳ thứ tự nào nếu không có dependency giữa chúng. Ví dụ, nếu hai công thức khác nhau cùng chỉ đọc B2 và C2, chúng có thể được tính độc lập. Trong một ứng dụng lớn, điều này mở ra cơ hội parallel execution.

Topological order chỉ xác định ràng buộc trước-sau; nó không bắt buộc runtime phải chạy từng node tuần tự. Scheduler có thể thực thi song song những node đã sẵn sàng, miễn là giữ đúng dependency và các quy tắc về side effect.

## 6. Điều gì xảy ra khi người dùng sửa một ô?

Giả sử B2 thay đổi. Ứng dụng cần nhận biết những công thức nào phụ thuộc trực tiếp hoặc gián tiếp vào B2.

Quá trình khái quát:
1. Ghi giá trị mới vào B2.
2. Đánh dấu các node downstream có thể bị ảnh hưởng là dirty.
3. Duyệt dependency để xác định tập node cần tính lại.
4. Tính các node theo dependency order.
5. Cập nhật giá trị hiển thị và trạng thái dirty.
6. Thông báo cho giao diện hoặc các thành phần phụ thuộc rằng kết quả đã thay đổi.

~~~mermaid
flowchart TD
    A["Edit B2"] --> D["Mark downstream dirty"]
    D --> S["Select affected formulas"]
    S --> O["Order by dependencies"]
    O --> R["Recalculate"]
    R --> V["Publish updated values"]
~~~

Đây là cơ chế incremental recalculation ở mức khái niệm. Thay vì tính lại mọi công thức trong workbook sau mỗi lần sửa, ứng dụng có thể tính lại vùng dependency bị ảnh hưởng. Mức tối ưu cụ thể phụ thuộc implementation, loại công thức và trạng thái dependency graph.

## 7. Dirty propagation và tập node cần tính lại

Khi một input thay đổi, các công thức downstream có thể trở nên lỗi thời. Ứng dụng đánh dấu chúng là dirty hoặc invalidated để biết giá trị hiện tại không còn phản ánh input mới.

Trong ví dụ ở trên, sửa B2 làm E2 dirty. Vì F2 và G2 phụ thuộc E2, chúng cũng dirty; H2 và I2 phụ thuộc G2 nên cũng dirty. Các ô không có đường phụ thuộc từ B2 không cần được đưa vào tập này.

Có thể mô tả bằng reachability trên đồ thị:

~~~text
worklist = direct dependents of changed cell
affected = empty set

while worklist is not empty:
    node = remove one item
    if node is already in affected:
        continue
    add node to affected
    add all downstream dependents of node to worklist
~~~

Độ phức tạp của traversal trên adjacency list là O(V + E) trong trường hợp duyệt toàn bộ graph. Nếu chỉ một vùng nhỏ bị ảnh hưởng, công việc thực tế tỷ lệ với vùng reachable từ node thay đổi. Ứng dụng có thể dùng reverse dependency index để tìm downstream nhanh hơn.

Dirty propagation chỉ xác định node cần xem xét. Nó chưa quyết định giá trị mới, thứ tự thực thi hay cách xử lý lỗi. Những việc đó thuộc giai đoạn scheduling và evaluation.

## 8. Tính lại theo thứ tự dependency

Sau khi xác định tập dirty, ứng dụng phải tính các node theo thứ tự bảo đảm dependency đã sẵn sàng.

Với DAG, có thể:
- Lấy topological order của graph hoặc affected subgraph.
- Dùng indegree để xác định node không còn dependency chưa tính.
- Đưa các node sẵn sàng vào queue.
- Tính node, cập nhật các dependent node và giảm indegree.
- Tiếp tục tới khi hết node cần tính.

Một số node trong affected set có thể không cần tính nếu một nhánh điều kiện không được sử dụng hoặc kết quả đã được chứng minh không đổi. Đây là tối ưu nâng cao; logic cơ bản vẫn là tính lại downstream theo dependency.

Ứng dụng bảng tính thường có thể giữ calculation chain giữa các lần chỉnh sửa để giảm chi phí xây lại thứ tự. Khi công thức hoặc dependency thay đổi, chain có thể cần được cập nhật. Calculation chain là một cách tổ chức thực thi; dependency graph vẫn là căn cứ logic để xác định tính đúng.

## 9. Incremental recalculation và lợi ích hiệu năng

Giả sử workbook có 100.000 công thức nhưng một chỉnh sửa chỉ ảnh hưởng tới 40 ô downstream. Tính lại toàn workbook có thể lãng phí CPU và kéo dài thời gian phản hồi. Incremental recalculation giới hạn việc tính toán vào phần có thể bị ảnh hưởng.

Lợi ích:
- Giảm số lần đánh giá công thức.
- Giảm thời gian chờ sau thao tác nhập liệu.
- Giảm tải cho các công thức nặng hoặc vùng dữ liệu lớn.
- Giữ giao diện tương tác tốt hơn.
- Tận dụng kết quả upstream chưa thay đổi.

Tuy nhiên, số node dirty không phải lúc nào cũng bằng số node thực sự phải tính. Một công thức có thể được đánh giá lại nhưng cho cùng kết quả. Ngược lại, một thay đổi có thể ảnh hưởng tới một vùng rất lớn, khiến phần lớn workbook cần tính lại.

Không nên mặc định incremental luôn nhanh hơn. Khi dependency thay đổi nhiều, graph quá động hoặc một input chung có hàng nghìn downstream, chi phí invalidation và scheduling có thể đáng kể.

## 10. Chỉ tính lại khi giá trị thực sự đổi

Một tối ưu khác là so sánh kết quả mới với kết quả đã có. Nếu giá trị của node không đổi và semantics cho phép, các downstream node có thể không cần đánh giá lại.

Ví dụ, công thức chuẩn hóa tên phụ thuộc vào ô A2. Người dùng sửa A2 từ " Hanoi " thành "Hanoi"; sau TRIM, giá trị kết quả vẫn là "Hanoi". Nếu downstream chỉ phụ thuộc vào kết quả đã chuẩn hóa, có thể không cần lan truyền thay đổi tiếp.

Điều này cần phân biệt:
- Input đã thay đổi.
- Node bị đánh dấu dirty.
- Node đã được tính lại.
- Output của node thực sự thay đổi.

Với giá trị phức tạp, so sánh có thể cần equality theo kiểu dữ liệu, precision hoặc schema. Với công thức có side effect hoặc volatile behavior, chỉ so sánh output không đủ để kết luận có thể bỏ qua lần thực thi.

## 11. Thay đổi công thức cũng thay đổi graph

Khi người dùng sửa giá trị B2, topology của graph có thể giữ nguyên. Nhưng nếu người dùng thay công thức ở F2 từ =D2+E2 thành =D2+E2+G2, dependency graph đã thay đổi: F2 có thêm dependency tới G2.

Ứng dụng cần:
1. Parse công thức mới.
2. Xác định tham chiếu mới và dependency cũ.
3. Cập nhật forward và reverse dependency index.
4. Kiểm tra cycle nếu graph có thể chứa tham chiếu vòng.
5. Đánh dấu node liên quan và downstream là dirty.
6. Tính lại theo graph mới.

Cần phân biệt **data update** với **graph update**. Data update thay giá trị của node đầu vào. Graph update thay công thức, named range, vùng tham chiếu hoặc quan hệ dependency. Graph update thường phức tạp hơn vì có thể làm thay đổi tập node downstream và thứ tự tính toán.

## 12. Dependency tới một vùng dữ liệu

Công thức có thể tham chiếu một ô đơn, một vùng, một bảng hoặc một sheet khác. Ví dụ:

~~~text
=SUM(B2:B100)
=VLOOKUP(A2,Products!A:D,4,FALSE)
=SUMIFS(Sales[Amount],Sales[Region],H2)
~~~

Ở mức logic, công thức SUM phụ thuộc vào các giá trị trong vùng B2:B100. VLOOKUP phụ thuộc vào giá trị tra cứu và vùng bảng Products. SUMIFS phụ thuộc vào các cột dữ liệu và điều kiện tương ứng.

Một engine có thể biểu diễn dependency theo từng ô hoặc theo vùng để tiết kiệm bộ nhớ. Nếu lưu mọi cạnh từ từng ô trong vùng lớn tới công thức, graph có thể phình to. Nếu lưu dependency theo range, khi một ô thay đổi engine phải xác định ô đó có nằm trong range đang được tham chiếu hay không.

Đây là trade-off giữa độ chi tiết của graph, chi phí cập nhật dependency và tốc độ invalidation.

## 13. Tham chiếu tương đối, tuyệt đối và copy công thức

Địa chỉ ô có thể thay đổi theo vị trí khi copy công thức. Ví dụ công thức =B2*C2 được kéo xuống dòng 3 có thể thành =B3*C3. Tham chiếu tuyệt đối như =$B$1 giữ nguyên địa chỉ khi copy; tham chiếu hỗn hợp như =B$1 hoặc =$B1 khóa một chiều.

Các quy tắc địa chỉ này quyết định dependency graph của từng công thức sau khi copy. Hai ô có cùng văn bản công thức tương đối có thể phụ thuộc vào các ô nguồn khác nhau do vị trí của chúng khác nhau.

Vì vậy, không nên dùng chuỗi công thức chưa chuẩn hóa làm identity của computation. Engine cần parse công thức trong context địa chỉ ô, giải quyết reference và xác định dependency thực tế.

## 14. Named range, table và cross-sheet dependency

Tên vùng (named range) và structured reference giúp công thức dễ đọc hơn, nhưng chúng không loại bỏ dependency. Một công thức tham chiếu Sales[Amount] vẫn phụ thuộc vào cột Amount của bảng Sales. Khi thêm dòng mới vào bảng, phạm vi dữ liệu có thể mở rộng và làm thay đổi tập dependency.

Cross-sheet reference cũng tạo edge giữa các node thuộc các sheet khác nhau. Một ô Summary!B2 có thể phụ thuộc vào Sales!F2 hoặc cả một vùng trong sheet Sales.

Khi workbook lớn, cần quản lý:
- Tên vùng có thể thay đổi phạm vi.
- Bảng có thể thêm hoặc xóa dòng/cột.
- Sheet có thể được đổi tên hoặc di chuyển.
- Công thức có thể tham chiếu workbook bên ngoài.
- Dependency có thể được tạo qua tên định nghĩa gián tiếp.

Những thay đổi cấu trúc này là graph update, cần cập nhật dependency index và đánh giá lại các công thức liên quan.

## 15. Hàm volatile và tính toán lại ngoài vùng thay đổi

Một số hàm có kết quả có thể thay đổi dù input được tham chiếu trực tiếp không đổi. Trong Excel, các ví dụ phổ biến gồm NOW, TODAY, RAND, RANDBETWEEN, OFFSET và INDIRECT. Những hàm volatile được đánh giá lại khi ứng dụng thực hiện recalculation theo quy tắc của nó.

Ví dụ:
- NOW trả thời điểm hiện tại.
- RAND tạo số ngẫu nhiên.
- TODAY phụ thuộc ngày hiện tại.
- OFFSET tạo tham chiếu dựa trên vị trí và kích thước được tính động.
- INDIRECT diễn giải chuỗi thành tham chiếu ô.

Các hàm này làm khó việc tối ưu chỉ dựa vào dirty propagation. Một node có thể cần tính lại dù không có input cell nào vừa đổi. Engine cần metadata về volatility hoặc quy tắc invalidation riêng.

Khi dùng bảng tính làm mô hình dataflow, hãy phân biệt:
- Dependency theo giá trị ô.
- Dependency theo thời gian hoặc trạng thái môi trường.
- Dependency được tạo động khi công thức chạy.
- Hàm có kết quả không ổn định giữa hai lần đánh giá.

Nếu kết quả cần tái lập, nên đưa timestamp, seed hoặc version vào input tường minh thay vì phụ thuộc ngầm vào đồng hồ hay bộ sinh ngẫu nhiên.

## 16. Tham chiếu động và dependency khó phân tích tĩnh

Một công thức có thể tạo địa chỉ tham chiếu từ chuỗi hoặc phép tính. Ví dụ INDIRECT có thể nhận chuỗi tham chiếu B2 và đọc giá trị tại B2. Địa chỉ thật chỉ được xác định khi đánh giá biểu thức.

Điều này tạo ra một thách thức: dependency không phải lúc nào cũng xác định đầy đủ chỉ bằng cách đọc cú pháp công thức. Engine có thể phải:
- Đánh dấu dependency rộng hơn để bảo đảm tính đúng.
- Đánh giá lại công thức động khi các thành phần tạo địa chỉ thay đổi.
- Dùng runtime dependency tracking.
- Hạn chế một số tối ưu khi không chứng minh được dependency chính xác.

Một dependency graph càng tĩnh và tường minh thì càng dễ lập lịch, incremental recalculation và kiểm tra cycle. Công thức tham chiếu động mang lại tính linh hoạt nhưng có thể làm giảm khả năng tối ưu và khả năng giải thích vì sao một ô được tính lại.

## 17. Vòng tham chiếu và cyclic dependency

Một DAG không có cycle. Nhưng bảng tính có thể cho phép công thức tham chiếu vòng, ví dụ A1 phụ thuộc B1 và B1 lại phụ thuộc A1. Khi đó không tồn tại topological order thông thường cho hai node.

~~~mermaid
flowchart LR
    A["A1"] --> B["B1"]
    B --> A
~~~

Có hai hướng xử lý:
- Từ chối circular reference và báo lỗi.
- Cho phép iterative calculation với giới hạn vòng lặp và điều kiện hội tụ.

Iterative calculation thường lặp đánh giá một vùng công thức cho tới khi sai khác đủ nhỏ hoặc đạt số vòng tối đa. Kết quả phụ thuộc initial value, thứ tự đánh giá, precision, max iterations và convergence threshold.

Không phải mọi vòng lặp đều hội tụ. Ví dụ x = x + 1 không thể hội tụ tới một giá trị cố định. Một vòng lặp dao động giữa hai giá trị cũng có thể không đạt điều kiện dừng. Vì vậy, bật iterative calculation cần được xem là một lựa chọn semantics rõ ràng, không phải cách sửa mọi lỗi circular reference.

Trong dataflow engine tổng quát, vòng lặp thường cần một mô hình riêng như fixed-point iteration, feedback operator hoặc strongly connected component. Không thể áp dụng topological sort DAG trực tiếp lên graph có cycle.

## 18. Lỗi công thức cũng là một phần của dataflow

Kết quả một ô có thể là giá trị hoặc lỗi. Ví dụ chia cho 0 có thể tạo #DIV/0!, tham chiếu không hợp lệ có thể tạo #REF!, kiểu dữ liệu không phù hợp có thể tạo #VALUE!, và tên hàm không được nhận diện có thể tạo #NAME?.

Nếu F2 phụ thuộc E2 mà E2 có lỗi, F2 có thể truyền lỗi đó hoặc xử lý theo công thức riêng. Lỗi vì thế đi theo dependency graph giống dữ liệu, nhưng có semantics riêng.

~~~mermaid
flowchart LR
    A["A2 = 100"] --> C["C2 = A2 / B2"]
    B["B2 = 0"] --> C
    C --> D["D2 = C2 + 10"]
    C --> E["E2 = IFERROR(C2, 0)"]
~~~

IFERROR có thể chuyển lỗi thành fallback, nhưng fallback phải đúng nghiệp vụ. Chuyển lỗi giá sản phẩm thành 0 có thể làm báo cáo doanh thu sai mà không còn dấu hiệu rõ ràng. Với mô hình tài chính hoặc dữ liệu vận hành, nên phân biệt dữ liệu thiếu, lỗi nguồn, lỗi công thức và giá trị mặc định.

Khi kiểm thử workbook, đừng chỉ so sánh các ô thành công. Hãy kiểm tra đường lan truyền lỗi, công thức xử lý lỗi và trường hợp dependency bị thiếu.

## 19. Calculation mode: tự động và thủ công

Nhiều ứng dụng bảng tính có chế độ tự động và thủ công cho recalculation. Ở chế độ tự động, thay đổi input thường kích hoạt tính lại các công thức phụ thuộc theo semantics của ứng dụng. Ở chế độ thủ công, workbook có thể giữ một số kết quả cũ cho tới khi người dùng yêu cầu tính lại.

Chế độ thủ công hữu ích khi workbook rất lớn và mỗi lần sửa đều gây recalculation tốn kém. Nhưng nó tạo ra rủi ro: giá trị hiển thị có thể chưa phản ánh công thức hiện tại. Người dùng cần nhận biết workbook đang ở trạng thái dirty hoặc chưa được recalculated.

Trong một dataflow runtime, điều tương tự là phân biệt:
- Input mới đã được nhận.
- Computation downstream đã được invalidated.
- Recalculation đã bắt đầu.
- Kết quả mới đã commit và được công bố.

Không nên coi giá trị cache là kết quả mới nhất nếu graph đang có node dirty chưa tính xong. Với báo cáo quan trọng, cần có quy trình xác nhận recalculation hoàn tất trước khi xuất hoặc chia sẻ kết quả.

## 20. External links, import và dữ liệu từ nguồn khác

Workbook có thể phụ thuộc vào dữ liệu ngoài: file khác, database query, web import, add-in hoặc custom function. Khi đó dependency graph vượt ra ngoài một workbook.

Một số câu hỏi cần làm rõ:
- Nguồn ngoài được refresh khi nào?
- Giá trị đang hiển thị là snapshot nào?
- Khi nguồn không truy cập được, dùng cache cũ hay báo lỗi?
- Refresh có bất đồng bộ không?
- Người dùng có thể hủy refresh không?
- Kết quả được cập nhật theo transaction hay từng phần?
- Workbook có ghi lại thời điểm và version nguồn không?

Nếu dữ liệu ngoài thay đổi nhưng workbook không refresh, công thức nội bộ có thể được tính đúng trên một snapshot đã cũ. Recalculation không đồng nghĩa với refresh external source. Đây là hai thao tác khác nhau: một thao tác lấy dữ liệu mới, thao tác kia tính lại công thức dựa trên dữ liệu hiện có.

Trong pipeline dataflow, source refresh là một node/operation có lifecycle, lỗi và retry riêng. Các node downstream chỉ nên nhận dữ liệu mới khi source update được chấp nhận theo consistency policy.

## 21. Tổ chức workbook để dependency dễ hiểu

Một workbook dễ bảo trì nên làm cho luồng dữ liệu có thể quan sát và kiểm tra. Có thể chia sheet theo vai trò:
- Input: dữ liệu nhập hoặc dữ liệu được import.
- Reference: danh mục, tỷ giá, thuế suất và cấu hình.
- Calculation: các phép tính trung gian.
- Output: báo cáo, biểu đồ và kết quả cuối.

Không bắt buộc mỗi vai trò phải nằm trên một sheet riêng. Mục tiêu là làm rõ nguồn dữ liệu, công thức biến đổi và nơi tiêu thụ kết quả. Đặt tên vùng có ý nghĩa, tránh công thức quá dài và tránh lặp lại cùng một phép tính ở nhiều nơi.

Ví dụ, thay vì lặp phép nhân số lượng với đơn giá trong nhiều công thức, tạo một cột Gross amount rồi để Discount, Tax và Payable cùng tham chiếu cột đó. Một node trung gian dùng chung giúp graph dễ đọc và giảm nguy cơ các công thức trùng nhau bị sửa lệch.

Những quy tắc hữu ích:
- Tách input và output để giảm ghi đè ngoài ý muốn.
- Dùng data validation cho trường nhập quan trọng.
- Khóa hoặc bảo vệ vùng công thức nếu nhiều người cùng chỉnh sửa.
- Ghi rõ đơn vị, currency, timezone và quy tắc làm tròn.
- Tránh tham chiếu toàn cột nếu chỉ cần một vùng nhỏ và workbook chịu ảnh hưởng hiệu năng.
- Dùng bảng có header rõ ràng cho dữ liệu dạng record.
- Ghi nguồn, thời điểm refresh và version của dữ liệu import.

## 22. Kiểm thử một workbook như kiểm thử dataflow graph

Không nên chỉ kiểm tra một vài ô output bằng mắt. Hãy kiểm thử cả dependency và cách recalculation phản ứng với thay đổi.

Các nhóm kiểm thử:
1. Formula correctness: công thức cho kết quả đúng với bộ input đã biết.
2. Dependency correctness: công thức tham chiếu đúng ô, vùng và sheet.
3. Change propagation: thay đổi input làm cập nhật đúng downstream.
4. Unrelated branch: thay đổi một input không làm sai kết quả ở nhánh độc lập.
5. Cycle handling: circular reference bị từ chối hoặc được xử lý theo iterative policy đã chọn.
6. Error propagation: lỗi nguồn và lỗi công thức đi tới output đúng cách.
7. Volatile behavior: công thức volatile được đánh giá lại theo kỳ vọng.
8. External refresh: dữ liệu mới chỉ được công bố sau khi refresh thành công.
9. Boundary values: số âm, 0, giá trị rất lớn, ô trống và dữ liệu thiếu.
10. Rounding and precision: kết quả tiền tệ tuân theo quy tắc làm tròn.

Một cách kiểm thử hữu ích là giữ workbook gốc, thay đổi một input có kiểm soát, rồi so sánh tập output dự kiến. Cần kiểm tra cả giá trị và trạng thái lỗi. Với workbook quan trọng, lưu một bộ test input/output chuẩn để phát hiện regression khi công thức hoặc cấu trúc bảng thay đổi.

## 23. Quan sát và chẩn đoán recalculation

Khi workbook chậm, cần biết thời gian nằm ở đâu: parse công thức, cập nhật dependency, đánh dấu dirty, đánh giá công thức, refresh dữ liệu ngoài hay vẽ lại giao diện.

Các chỉ số và dấu hiệu nên theo dõi:
- Số công thức trong workbook.
- Số node bị đánh dấu dirty sau một thay đổi.
- Số công thức thực sự được đánh giá lại.
- Thời gian recalculation theo sheet hoặc vùng.
- Số công thức volatile.
- Số dependency tới vùng lớn hoặc workbook ngoài.
- Số circular reference và iteration count nếu bật iterative calculation.
- Thời gian refresh external source.
- Số lỗi công thức theo loại.

Nếu một input chung làm hàng chục nghìn công thức dirty, hãy xem lại phạm vi dependency và cách tổ chức workbook. Nếu chỉ một vài công thức nặng chiếm phần lớn thời gian, hãy tách biểu thức, giảm vùng tham chiếu hoặc tính trước dữ liệu trung gian khi phù hợp.

## 24. Bảng tính và dataflow engine tổng quát

| Khía cạnh | Bảng tính | Dataflow engine tổng quát |
|---|---|---|
| Đơn vị tính toán | Ô, công thức, vùng dữ liệu | Node, operator, task hoặc record |
| Dependency | Tham chiếu ô/vùng/sheet | Edge và dependency metadata |
| Kích hoạt | Người dùng sửa, refresh hoặc recalculate | Event, input arrival, schedule hoặc trigger |
| Recalculation | Thường theo công thức bị ảnh hưởng | Incremental, streaming hoặc batch theo runtime |
| Scheduling | Do ứng dụng bảng tính quản lý | Có thể cấu hình executor, worker và partition |
| State | Cell value, formula, workbook state | Operator state, keyed state, checkpoint |
| Backpressure | Không phải protocol chính của cell grid | Có thể là năng lực cốt lõi của streaming runtime |
| Failure/recovery | Error value, file save và version history | Retry, checkpoint, replay và recovery policy |
| Phân tán | Chủ yếu là mô hình workbook và dịch vụ cộng tác | Có thể chạy trên nhiều worker/máy |

Bảng tính là ví dụ tốt để học dependency và recalculation vì đồ thị công thức có thể nhìn thấy qua địa chỉ ô. Nhưng một workbook không tự động có đầy đủ semantics của một runtime phân tán: backpressure, durable event log, retry theo partition, checkpoint nhất quán hoặc scheduling qua cluster cần được cung cấp bởi hệ thống khác.

## 25. Thực hành: theo dõi một thay đổi qua workbook

Tạo một sheet Order với các cột A đến I như ví dụ ở mục 4. Nhập dữ liệu:

| Ô | Giá trị |
|---|---:|
| B2 Quantity | 3 |
| C2 Unit price | 120000 |
| D2 Discount rate | 5% |

Nhập công thức:
- E2: =B2*C2
- F2: =E2*D2
- G2: =E2-F2
- H2: =G2*10%
- I2: =G2+H2

Kết quả ban đầu:

| Ô | Phép tính | Kết quả |
|---|---|---:|
| E2 | 3 × 120000 | 360000 |
| F2 | 360000 × 5% | 18000 |
| G2 | 360000 − 18000 | 342000 |
| H2 | 342000 × 10% | 34200 |
| I2 | 342000 + 34200 | 376200 |

**Thử nghiệm A: đổi B2 từ 3 thành 4.**

E2, F2, G2, H2 và I2 đều phải được tính lại. Kết quả mới lần lượt là 480000, 24000, 456000, 45600 và 501600. C2 và D2 không đổi; A2 không tham gia các công thức này.

**Thử nghiệm B: đổi D2 từ 5% thành 10%.**

E2 không phụ thuộc D2 nên giá trị 480000 được giữ nguyên. F2, G2, H2 và I2 cần tính lại. Kết quả mới lần lượt là 48000, 432000, 43200 và 475200.

**Thử nghiệm C: đổi A2 từ SKU-01 thành SKU-02.**

Nếu không công thức nào tham chiếu A2, thay đổi này không làm các ô E2:I2 dirty. Nếu đơn giá được tra bằng SKU qua bảng Products, công thức C2 có thể phụ thuộc A2 và vùng Products; khi đó thay đổi SKU sẽ làm C2 và toàn bộ downstream của C2 được tính lại.

Ba thử nghiệm cho thấy tập affected nodes phụ thuộc vào graph thực tế, không phụ thuộc vào việc ô nằm gần nhau trên lưới.

## 26. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ nhìn vị trí hàng/cột để suy dependency | Bỏ sót tham chiếu chéo sheet hoặc vùng | Đọc công thức và dựng dependency graph |
| Lặp công thức ở nhiều ô | Logic dễ lệch khi sửa | Tạo phép tính trung gian dùng chung |
| Dùng tham chiếu động quá mức | Khó xác định dependency tĩnh | Ưu tiên tham chiếu rõ ràng và giới hạn INDIRECT/OFFSET |
| Bỏ qua volatile functions | Recalculation rộng và khó tái lập | Ghi rõ volatility và đưa thời gian/seed thành input khi phù hợp |
| Bật iterative calculation mà không có tiêu chí hội tụ | Kết quả không ổn định hoặc lặp quá lâu | Đặt max iterations và convergence threshold |
| Che mọi lỗi bằng IFERROR(...,0) | Dữ liệu lỗi bị biến thành số hợp lệ giả | Phân biệt lỗi, missing value và fallback |
| Dùng manual calculation nhưng quên recalculate | Output hiển thị giá trị cũ | Hiển thị trạng thái dirty và kiểm tra trước khi xuất |
| Không refresh external source | Công thức đúng trên snapshot đã cũ | Quản lý refresh/version riêng với recalculation |
| Dùng vùng tham chiếu quá rộng | Tăng graph size và thời gian tính | Thu hẹp range hoặc dùng table có cấu trúc |
| Không ghi đơn vị và precision | Tổng tiền hoặc tỷ lệ bị hiểu sai | Chuẩn hóa đơn vị, currency và rounding policy |

## 27. Bài tập vận dụng

Một workbook theo dõi chi phí chiến dịch có các ô:
- B2: số lượt hiển thị.
- C2: tỷ lệ click.
- D2: tỷ lệ chuyển đổi.
- E2: chi phí mỗi click.
- F2: số click, công thức =B2*C2.
- G2: số chuyển đổi, công thức =F2*D2.
- H2: tổng chi phí, công thức =F2*E2.
- I2: chi phí mỗi chuyển đổi, công thức =H2/G2.

**Câu hỏi:**

1. Những ô nào là input và những ô nào là formula node?
2. Vẽ dependency graph cho F2, G2, H2 và I2.
3. Nếu B2 thay đổi, ô nào cần được đánh dấu dirty?
4. Nếu E2 thay đổi, có cần tính lại F2 hoặc G2 không?
5. Nếu G2 bằng 0, I2 có thể tạo lỗi gì và nên xử lý theo policy nào?
6. Nếu C2 được lấy từ một external query, refresh query và recalculate workbook khác nhau thế nào?
7. Nếu I2 được dùng trong nhiều sheet báo cáo, điều gì xảy ra khi một input upstream thay đổi?
8. Nếu một công thức dùng RAND để mô phỏng tỷ lệ chuyển đổi, điều đó ảnh hưởng khả năng tái lập ra sao?

**Đáp án gợi ý:**

1. B2, C2, D2 và E2 là input; F2, G2, H2 và I2 là formula node.
2. B2 và C2 đi vào F2; F2 và D2 đi vào G2; F2 và E2 đi vào H2; H2 và G2 đi vào I2.
3. F2, G2, H2 và I2 cùng downstream phụ thuộc B2 nên cần tính lại.
4. H2 và I2 cần tính lại. F2 và G2 không phụ thuộc E2 nên có thể giữ nguyên.
5. Phép chia cho 0 có thể tạo #DIV/0!. Có thể biểu diễn trạng thái không xác định hoặc hiển thị thông báo; không nên tự đổi thành 0 nếu nghiệp vụ không quy định.
6. Refresh lấy dữ liệu mới từ query/source; recalculation tính lại công thức từ giá trị hiện có. Hai bước có lifecycle và failure riêng.
7. Các formula node ở những sheet khác cũng là downstream dependency và cần được invalidated/recalculated theo graph.
8. RAND là volatile và tạo giá trị khác giữa các lần đánh giá; kết quả khó tái lập nếu không kiểm soát seed hoặc snapshot.

### Ghi nhớ

**Bảng tính là một dataflow graph có thể quan sát qua công thức và tham chiếu ô.** Ô đầu vào cung cấp dữ liệu, công thức tạo node tính toán, tham chiếu tạo cạnh dependency và recalculation cập nhật các node downstream sau thay đổi. Incremental recalculation dựa vào dirty propagation và thứ tự dependency để tránh tính lại phần không liên quan. Khi có tham chiếu động, volatile function, circular reference hoặc external source, graph cần semantics bổ sung. Bảng tính giúp học dependency và tính toán lại, còn scheduling phân tán, backpressure, checkpoint và recovery cần một runtime chuyên dụng khi workload vượt khỏi phạm vi workbook.
