# Ranh giới giữa phân tích hợp lệ, lập kế hoạch và chạy thực tế

## 1. Ba giai đoạn trả lời ba câu hỏi khác nhau

Một đặc tả khai báo mô tả kết quả, quy tắc hoặc trạng thái mong muốn. Để biến mô tả đó thành kết quả, engine thường phải đi qua ba nhóm công việc: **xác nhận đặc tả hợp lệ**, **lập kế hoạch thực hiện**, và **chạy kế hoạch trên dữ liệu cùng tài nguyên thực tế**.

Ba giai đoạn này trả lời ba câu hỏi:

- **Phân tích và xác thực:** Đặc tả có đúng cú pháp, đúng kiểu và có ý nghĩa trong ngữ cảnh hiện tại không?
- **Lập kế hoạch:** Có thể thực hiện đặc tả bằng những phép toán và chiến lược nào?
- **Thực thi:** Khi chạy với dữ liệu, trạng thái và tài nguyên hiện có, hệ thống thực sự tạo ra kết quả gì?

Có thể hình dung luồng tổng quát:

```text
Đặc tả + schema + cấu hình
          |
          v
Phân tích và xác thực
          |
          v
Biểu diễn logic / mô hình nội bộ
          |
          v
Lập kế hoạch và tối ưu
          |
          v
Kế hoạch thực thi
          |
          v
Runtime: đọc dữ liệu, tính toán, gọi dịch vụ, ghi kết quả
          |
          v
Kết quả / lỗi / trạng thái chưa hoàn tất
```

Đây là cách phân chia khái niệm. Engine thực tế có thể gộp hoặc lặp lại một số bước. Chẳng hạn, một truy vấn có thể được lập kế hoạch lại trong khi chạy; một controller có thể lập kế hoạch hành động mới sau mỗi lần quan sát trạng thái. Điều quan trọng là phân biệt điều đã được xác nhận trước khi chạy với điều chỉ có thể biết khi chạy thật.

## 2. Phân tích và xác thực: đặc tả có hợp lệ không?

Giai đoạn phân tích xác định đặc tả có thể được hiểu theo ngữ nghĩa của ngôn ngữ và môi trường hay không. Kết quả thường là một biểu diễn có cấu trúc đã được kiểm tra, chẳng hạn AST, biểu thức có kiểu, mô hình ràng buộc hoặc cấu hình đã chuẩn hóa.

### Kiểm tra cú pháp

Parser kiểm tra đầu vào có tuân theo ngữ pháp hay không. Ví dụ, câu SQL thiếu `FROM`, thiếu dấu ngoặc hoặc đặt từ khóa sai vị trí sẽ bị từ chối trước khi engine truy cập dữ liệu.

```sql
SELECT customer_id
FROM orders
WHERE payment_status = 'PAID';
```

Parser có thể tạo AST từ câu lệnh hợp lệ. Ở bước này, engine hiểu cấu trúc câu lệnh nhưng chưa nhất thiết đã xác nhận bảng tồn tại, người chạy có quyền đọc bảng hoặc dữ liệu có dòng phù hợp.

### Phân giải tên và kiểm tra kiểu

Engine phân giải tên bảng, cột, hàm, biến và tham số trong phạm vi hiện tại. Sau đó, nó kiểm tra kiểu dữ liệu, phép chuyển đổi và chữ ký hàm. Ví dụ, tham chiếu `orders.unknown_column` có thể sai dù câu SQL đúng cú pháp.

Trong một DSL, kiểm tra tương tự có thể xác nhận trường cấu hình có được khai báo trong schema hay không, giá trị có đúng kiểu không và một thuộc tính có được phép xuất hiện ở vị trí đó không.

### Kiểm tra ngữ nghĩa và hợp đồng

Một đặc tả đúng cú pháp và kiểu vẫn có thể vi phạm quy tắc nghiệp vụ. Ví dụ:

- Khoảng thời gian bắt đầu phải nhỏ hơn thời gian kết thúc.
- Số lượng phân bổ không được âm.
- Một khóa định danh phải duy nhất trong phạm vi tenant.
- Một biến ràng buộc phải có miền giá trị không rỗng.
- Một cấu hình chỉ được yêu cầu phiên bản API mà controller hỗ trợ.

Các điều kiện này có thể được kiểm tra khi phân tích nếu engine có đủ thông tin. Một số điều kiện chỉ kiểm tra được trên dữ liệu hoặc trạng thái thực tế, nên cần đợi đến runtime.

### Kiểm tra quyền và khả năng tham chiếu

Một số hệ thống xác thực quyền ngay khi phân tích hoặc lập kế hoạch. Ví dụ, cơ sở dữ liệu có thể kiểm tra quyền đọc bảng trước khi thực thi truy vấn. Một engine khác có thể kiểm tra quyền truy cập nguồn dữ liệu khi mở kết nối. Dù kiểm tra ở thời điểm nào, quyền có thể thay đổi trước hoặc trong lúc chạy; vì vậy, kiểm tra sớm không thay thế việc thực thi với quyền hợp lệ.

### Kết quả của giai đoạn xác thực

Kết quả tốt nhất của giai đoạn này là: đặc tả có thể được diễn giải theo ngữ nghĩa đã biết và có thể chuyển sang lập kế hoạch. Nó **không chứng minh** rằng dữ liệu tồn tại, có nghiệm, đủ tài nguyên hoặc các dịch vụ bên ngoài sẽ sẵn sàng.

Ví dụ, câu truy vấn có thể hợp lệ nhưng trả về 0 dòng. Mô hình constraint có thể hợp lệ nhưng vô nghiệm. Cấu hình desired state có thể đúng schema nhưng tài nguyên cần thiết chưa có hoặc quota đã hết.

## 3. Lập kế hoạch: có thể thực hiện bằng cách nào?

Sau khi hiểu đặc tả, engine xác định cách thực hiện. Kế hoạch mô tả các phép toán, thuật toán, thứ tự, phân vùng, luồng dữ liệu hoặc chiến lược tìm kiếm cần dùng.

### Kế hoạch logic và kế hoạch vật lý

Kế hoạch logic nói **cần làm những phép toán nào**. Kế hoạch vật lý nói **dùng thuật toán và tài nguyên nào để làm chúng**.

Ví dụ với truy vấn SQL lọc đơn hàng:

```text
Logical plan:
  Project(customer_id)
    Filter(payment_status = 'PAID')
      Scan(orders)

Possible physical plan:
  Index Scan(orders_payment_status_idx)
    -> Filter / Project
```

Nếu không có chỉ mục phù hợp, physical plan có thể dùng table scan. Hai kế hoạch vật lý có thể tạo cùng kết quả nhưng có chi phí khác nhau.

### Ước lượng chi phí và lựa chọn

Optimizer có thể dựa vào thống kê số dòng, phân phối dữ liệu, chỉ mục, bộ nhớ, CPU, I/O và chi phí mạng để so sánh các kế hoạch. Kế hoạch được chọn là kế hoạch được dự đoán phù hợp theo mô hình chi phí, không phải lời bảo đảm rằng nó sẽ nhanh nhất trong mọi lần chạy.

Ước lượng có thể sai vì thống kê cũ, dữ liệu lệch, tương quan giữa các cột hoặc trạng thái cache khác với giả định. Một kế hoạch tốt trên dữ liệu nhỏ có thể trở nên kém hiệu quả khi dữ liệu tăng mạnh.

### Kế hoạch có thể được tạo trước hoặc trong lúc chạy

Một số engine tạo toàn bộ kế hoạch trước khi thực thi. Một số engine lập kế hoạch từng phần, trì hoãn quyết định đến khi biết thêm dữ liệu hoặc điều chỉnh kế hoạch khi runtime phát hiện số dòng khác xa ước lượng.

Ví dụ, adaptive query execution có thể đổi chiến lược join sau khi một stage đã chạy và số dòng thực tế đã rõ. Solver có thể chạy presolve rồi chọn heuristic phân nhánh dựa trên cấu trúc bài toán. Controller có thể tính hành động tiếp theo sau mỗi lần quan sát trạng thái tài nguyên.

Do đó, “đã có kế hoạch” không phải lúc nào cũng có nghĩa là mọi quyết định thực thi đã được cố định từ đầu.

### Kế hoạch không bảo đảm thành công

Kế hoạch chỉ cho biết engine dự định thực hiện công việc ra sao. Trong lúc chạy, chỉ mục có thể không còn phù hợp, kết nối có thể mất, bộ nhớ có thể cạn, solver có thể hết thời gian hoặc tài nguyên đích có thể không sẵn sàng. Kế hoạch còn có thể bị hủy trước khi hoàn tất.

## 4. Thực thi: điều gì xảy ra trên dữ liệu và tài nguyên thật?

Runtime thực hiện các toán tử đã chọn, tương tác với nguồn dữ liệu và quản lý tài nguyên. Tùy loại engine, hoạt động có thể bao gồm đọc bản ghi, áp dụng hàm, duyệt luật, tìm nghiệm, gọi API, ghi trạng thái hoặc chờ sự kiện.

Những yếu tố chỉ lộ rõ khi chạy gồm:

- Số dòng thực tế và phân phối dữ liệu thực tế.
- Độ trễ mạng, trạng thái kết nối và phản hồi từ dịch vụ ngoài.
- Bộ nhớ, CPU, I/O, quota và giới hạn đồng thời.
- Xung đột giao dịch, khóa, dữ liệu thay đổi đồng thời và mức nhất quán.
- Tác dụng phụ như ghi cơ sở dữ liệu, gửi thông báo hoặc thay đổi tài nguyên.
- Thời gian hoàn tất, khả năng hủy và khả năng phục hồi sau lỗi.

Kết quả runtime có thể là thành công, thành công một phần, không có kết quả, không có nghiệm, trạng thái chưa biết, timeout hoặc lỗi hạ tầng. Hệ thống cần biểu diễn các trạng thái này đủ rõ để bên gọi không hiểu nhầm.

## 5. Những điều không thể kết luận chỉ từ phân tích và lập kế hoạch

Một số nhầm lẫn phổ biến xuất hiện khi gộp ba giai đoạn thành một:

| Quan sát trước khi chạy | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| Câu lệnh parse thành công | Cú pháp phù hợp ngữ pháp | Bảng có dữ liệu hoặc truy vấn sẽ thành công |
| Kiểu và tên đều hợp lệ | Biểu thức phù hợp schema và kiểu | Giá trị thực tế thỏa điều kiện nghiệp vụ |
| Có execution plan | Engine tìm được chiến lược thực thi | Kế hoạch sẽ hoàn tất trong giới hạn thời gian |
| Optimizer ước lượng chi phí thấp | Kế hoạch có vẻ tốt theo thống kê | Thời gian thực tế chắc chắn thấp |
| Constraint model hợp lệ | Mô hình có thể được solver xử lý | Bài toán có nghiệm hoặc đã chứng minh tối ưu |
| Desired state đúng schema | Cấu hình có thể được chấp nhận | Trạng thái thực tế đã hội tụ |

Phân biệt này đặc biệt quan trọng khi thiết kế API. Một API có thể trả `accepted` sau khi xác thực cấu hình, trong khi công việc hội tụ diễn ra bất đồng bộ. Nếu trả `success` ngay ở bước tiếp nhận, người gọi có thể hiểu sai rằng trạng thái đích đã đạt.

## 6. SQL: parse và plan thành công vẫn có thể lỗi khi chạy

Xét truy vấn:

```sql
SELECT customer_id, SUM(total_amount) AS spent
FROM orders
WHERE payment_status = 'PAID'
GROUP BY customer_id;
```

Một hệ quản trị có thể thực hiện các bước:

1. Parse câu lệnh và tạo AST.
2. Phân giải `orders`, `customer_id`, `total_amount` và `payment_status` theo schema.
3. Kiểm tra kiểu, quyền và các quy tắc SQL liên quan.
4. Tạo logical plan gồm Scan, Filter, Aggregate và Project.
5. Chọn physical plan, ví dụ Seq Scan kết hợp Hash Aggregate hoặc một phương án khác.
6. Mở snapshot/giao dịch cần thiết, đọc dữ liệu và thực thi toán tử.
7. Trả kết quả hoặc lỗi runtime.

Truy vấn có thể được phân tích và lập kế hoạch thành công nhưng vẫn gặp lỗi khi mở kết nối, đọc đĩa, thực hiện hàm, cấp phát bộ nhớ hoặc bị hủy. Nó cũng có thể chạy hoàn tất nhưng trả về tập rỗng. Tập rỗng là kết quả hợp lệ, không phải lỗi thực thi.

`EXPLAIN` thường hiển thị kế hoạch ước lượng mà không chạy toàn bộ truy vấn. `EXPLAIN ANALYZE` ở nhiều hệ quản trị thực sự chạy truy vấn để thu thập số liệu thực tế; vì vậy cần chú ý tác dụng phụ nếu truy vấn hoặc hàm được gọi có ghi dữ liệu. Tên lệnh và hành vi chi tiết phụ thuộc hệ quản trị.

## 7. Java Stream: tạo pipeline khác với chạy pipeline

Java Stream minh họa rõ sự khác nhau giữa việc xây dựng mô tả phép biến đổi và việc thực hiện nó:

```java
Stream<String> pipeline = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName);

List<String> names = pipeline.toList();
```

Các thao tác trung gian như `filter` và `map` thường lazy. Khi tạo pipeline, chương trình chưa duyệt toàn bộ nguồn và chưa gọi các hàm cho từng phần tử. Terminal operation `toList()` kích hoạt quá trình duyệt và thực thi các stage.

Một số khác biệt cần nhớ:

- Lỗi biên dịch Java và kiểm tra kiểu lambda xảy ra trước runtime.
- Lỗi phát sinh bên trong `isPaid` hoặc `customerName` chỉ xuất hiện khi phần tử tương ứng được xử lý.
- Nguồn dữ liệu có thể thay đổi hoặc ném lỗi trong lúc duyệt.
- Pipeline có thể dừng sớm với thao tác short-circuit như `findFirst` hoặc `anyMatch`.
- Chạy song song có thể làm thay đổi cách phân chia công việc và thứ tự hoàn thành; tác dụng phụ trên trạng thái chia sẻ có thể gây lỗi.

Vì vậy, việc tạo được một Stream pipeline không chứng minh mọi phần tử đều có thể xử lý thành công.

## 8. Logic và hệ luật: luật hợp lệ chưa chắc truy vấn kết thúc

Trong lập trình logic, parser và compiler có thể xác nhận cú pháp luật, quan hệ và biến hợp lệ. Engine có thể xây dựng cấu trúc phục vụ suy diễn, chẳng hạn chỉ mục quan hệ, đồ thị phụ thuộc hoặc mạng khớp mẫu.

Tuy nhiên, một truy vấn cụ thể có thể:

- Không có chứng minh nào và trả về thất bại logic.
- Có một hoặc nhiều chứng minh.
- Tìm kiếm rất lâu do không gian suy diễn lớn.
- Không kết thúc với chương trình đệ quy hoặc chiến lược tìm kiếm không phù hợp.
- Gặp lỗi runtime khi gọi hàm ngoài hoặc truy cập dữ liệu.

Ví dụ, một luật đệ quy có thể hợp lệ về cú pháp nhưng tạo ra không gian tìm kiếm vô hạn nếu không có điều kiện dừng phù hợp. Việc hệ luật được nạp thành công chỉ xác nhận bước nạp/biên dịch; nó không bảo đảm mọi truy vấn trên hệ luật đều trả lời được trong thời gian hữu hạn.

## 9. Constraint solver: hợp lệ, khả thi và tối ưu là các trạng thái khác nhau

Một mô hình ràng buộc có thể vượt qua kiểm tra cấu trúc, kiểu biến và miền giá trị, sau đó được solver chuyển thành dạng nội bộ và chạy presolve. Khi tìm kiếm, solver có thể trả nhiều trạng thái khác nhau:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Feasible / SAT | Đã tìm thấy ít nhất một nghiệm thỏa ràng buộc |
| Optimal | Đã tìm thấy nghiệm và chứng minh tối ưu theo hàm mục tiêu |
| Infeasible / UNSAT | Đã chứng minh không tồn tại nghiệm trong mô hình |
| Unknown | Chưa xác định được có nghiệm hay không trong giới hạn đã chạy |
| Feasible, chưa tối ưu | Có nghiệm khả thi, nhưng chưa chứng minh tối ưu |

Nếu solver hết thời gian sau khi tìm được nghiệm tốt, kết quả có thể vẫn hữu ích nhưng không được gọi là tối ưu nếu chưa có chứng minh. Nếu hết thời gian trước khi tìm được nghiệm, không thể kết luận mô hình vô nghiệm. Cần giữ nguyên trạng thái và giới hạn thực thi trong kết quả API.

## 10. Desired state: chấp nhận cấu hình khác với hội tụ trạng thái

Với hệ thống desired state, quy trình thường có hai nhịp:

1. **Tiếp nhận và xác thực:** kiểm tra schema, quyền, chính sách và khả năng hiểu cấu hình.
2. **Reconciliation:** controller quan sát trạng thái thực tế, so sánh với trạng thái mong muốn, thực hiện hành động rồi quan sát lại.

Ví dụ cấu hình:

```yaml
service:
  name: checkout
  replicas: 3
```

Việc API chấp nhận cấu hình chỉ nói rằng yêu cầu đã được ghi nhận. Controller còn phải tạo hoặc điều chỉnh tài nguyên. Quá trình có thể bị trì hoãn vì thiếu quota, node không đủ tài nguyên, image không tải được hoặc phụ thuộc chưa sẵn sàng.

Một trạng thái vận hành nên phân biệt ít nhất `Accepted`, `Reconciling`, `Ready` và `Failed` (tên cụ thể tùy nền tảng). Cần có điều kiện readiness, thông tin lỗi và thời điểm cập nhật để người dùng biết hệ thống đang ở giai đoạn nào.

Vì reconciliation có thể chạy lặp, hành động cần được thiết kế an toàn khi thử lại. Controller phải xử lý trạng thái lệch, lỗi một phần và trường hợp bị khởi động lại giữa chừng.

## 11. Lỗi thuộc giai đoạn nào?

Phân loại lỗi theo giai đoạn giúp xác định nơi cần sửa và cách phản hồi cho người gọi.

| Giai đoạn | Ví dụ lỗi | Hướng xử lý thường gặp |
| --- | --- | --- |
| Parse | Sai cú pháp, thiếu dấu ngoặc, YAML sai cấu trúc | Sửa đặc tả nguồn và báo vị trí lỗi |
| Semantic validation | Cột không tồn tại, kiểu không tương thích, thiếu trường bắt buộc | Sửa schema, kiểu hoặc hợp đồng đầu vào |
| Authorization | Không có quyền đọc bảng hoặc tạo tài nguyên | Kiểm tra danh tính và chính sách truy cập |
| Planning | Không tìm được toán tử hỗ trợ, thiếu thống kê hoặc không tạo được kế hoạch | Kiểm tra tính năng, connector, thống kê và cấu hình engine |
| Runtime | Mất kết nối, hết bộ nhớ, timeout, lỗi hàm, deadlock | Khắc phục tài nguyên, dữ liệu, phụ thuộc hoặc chiến lược thực thi |
| Result validation | Kết quả vi phạm hậu điều kiện hoặc trạng thái đích chưa đạt | Kiểm tra mô hình, dữ liệu, luật và hành động điều khiển |

Ranh giới có thể khác giữa các engine. Ví dụ, một số lỗi quyền chỉ được phát hiện khi truy cập tài nguyên; một số engine chuẩn bị nguồn dữ liệu ngay trong lúc lập kế hoạch. Khi điều tra, hãy dùng log và trạng thái thực tế để xác định giai đoạn phát sinh thay vì chỉ dựa vào tên loại lỗi.

## 12. Quan sát và báo trạng thái qua từng giai đoạn

Một hệ thống dễ vận hành cần cho biết công việc đang ở giai đoạn nào, đã hoàn thành phần nào và điều gì ngăn nó tiến tiếp.

Thông tin hữu ích thường gồm:

- **Validation:** mã lỗi, vị trí trong đặc tả, trường sai, schema/phiên bản được dùng.
- **Planning:** kế hoạch được chọn, ước lượng dòng/chi phí, thời điểm lập kế hoạch và lý do thay đổi kế hoạch nếu có.
- **Execution:** thời gian chạy, số dòng thực tế, CPU, bộ nhớ, I/O, số lần thử lại, stage hoàn tất và lỗi phát sinh.
- **Desired state:** trạng thái quan sát, trạng thái mong muốn, hành động đang chờ, điều kiện readiness và lần reconciliation gần nhất.
- **Correlation:** mã yêu cầu hoặc mã job để liên kết log, metric và trace qua nhiều dịch vụ.

Không phải hệ thống nào cũng cần công khai toàn bộ chi tiết nội bộ. Nhưng API và giao diện vận hành nên phân biệt rõ “đã nhận”, “đã lập kế hoạch”, “đang chạy”, “đã hoàn tất”, “không có kết quả” và “thất bại”. Điều này giúp tránh việc bên gọi thử lại một thao tác đã thành công một phần hoặc hiểu nhầm trạng thái đang chờ là trạng thái hoàn tất.

## 13. Tác dụng phụ, giao dịch và khả năng thử lại

Trong các phép tính thuần, việc đánh giá thường chỉ tạo giá trị mới. Nhưng một engine khai báo cũng có thể gọi hàm do người dùng định nghĩa, ghi dữ liệu, gửi thông báo hoặc thay đổi tài nguyên. Những tác dụng phụ này làm cho ranh giới giữa lập kế hoạch và thực thi đặc biệt quan trọng.

Một số nguyên tắc thiết kế:

1. Giữ biểu thức dùng cho tối ưu càng thuần và xác định càng tốt.
2. Đưa thao tác ghi hoặc gọi dịch vụ ra một bước có hợp đồng rõ ràng.
3. Xác định ranh giới giao dịch và hành vi khi lỗi giữa chừng.
4. Dùng idempotency key hoặc cơ chế tương đương khi một thao tác có thể được thử lại.
5. Không giả định một lệnh đã được lập kế hoạch thì tác dụng phụ chắc chắn đã xảy ra.
6. Ghi nhận kết quả từng bước để có thể tiếp tục hoặc bù trừ sau lỗi.

Ví dụ, một workflow có thể tính danh sách người nhận bằng các phép biến đổi thuần, sau đó gửi thông báo ở bước riêng. Nếu gửi thông báo lỗi giữa chừng, hệ thống cần biết người nhận nào đã được gửi để tránh gửi trùng khi retry. Một transaction trong cơ sở dữ liệu có thể bảo vệ thay đổi dữ liệu trong phạm vi của nó, nhưng không tự động hoàn tác email hoặc API đã gọi ở dịch vụ ngoài.

## 14. Cách thiết kế hợp đồng API cho ba giai đoạn

API thực thi đặc tả nên thể hiện rõ việc nào đồng bộ, việc nào bất đồng bộ và trạng thái nào đã được xác nhận. Một mẫu phản hồi minh họa:

```json
{
  "requestId": "job-123",
  "validation": {
    "status": "PASSED"
  },
  "planning": {
    "status": "CREATED",
    "planVersion": "v4"
  },
  "execution": {
    "status": "RUNNING"
  },
  "result": null
}
```

Đây chỉ là cấu trúc ví dụ. Hệ thống thực tế cần định nghĩa schema, enum trạng thái, cách trả lỗi và quy tắc chuyển trạng thái. Nếu API trả về ngay sau khi xác thực, nó nên nói rõ công việc đã được tiếp nhận và cung cấp mã theo dõi. Khi runtime hoàn tất, một lần truy vấn trạng thái hoặc sự kiện callback có thể cung cấp kết quả cuối.

Một hợp đồng tốt cũng cần xác định:

- Thời điểm nào yêu cầu được xem là đã tiếp nhận.
- Có thể hủy sau khi lập kế hoạch hoặc khi đã bắt đầu chạy hay không.
- Retry có tạo job mới hay tiếp tục job cũ.
- Timeout là giới hạn chờ của API hay giới hạn chạy của engine.
- Kết quả một phần được lưu, hoàn tác hay trả về như thế nào.
- Trạng thái cuối có thể được cập nhật lại hay không, đặc biệt với desired state liên tục.

## 15. Quy trình chẩn đoán khi kết quả không như mong đợi

Khi một đặc tả không tạo ra kết quả mong muốn, hãy kiểm tra theo thứ tự:

1. **Xác thực đặc tả:** cú pháp, schema, kiểu, tên, quyền và tiền điều kiện có hợp lệ không?
2. **Kiểm tra kế hoạch:** engine đã chọn toán tử hoặc chiến lược nào? Có bước nào bị bỏ qua hoặc không được hỗ trợ không?
3. **Đối chiếu ước lượng:** số dòng và chi phí dự kiến có hợp lý với dữ liệu không?
4. **Quan sát runtime:** lỗi xảy ra ở toán tử/stage nào? Có timeout, thiếu tài nguyên, xung đột hoặc phụ thuộc ngoài bị lỗi không?
5. **Kiểm tra kết quả:** kết quả rỗng là hợp lệ hay dữ liệu đầu vào không như kỳ vọng? Hậu điều kiện có được thỏa mãn không?
6. **Đánh giá tác dụng phụ:** thao tác nào đã thực sự xảy ra, thao tác nào chưa, có thể retry an toàn không?

Trình tự này giúp khoanh vùng nguyên nhân. Ví dụ, nếu một truy vấn trả rỗng, cần kiểm tra điều kiện lọc và dữ liệu trước khi kết luận optimizer sai. Nếu solver trả `unknown`, cần xem timeout và giới hạn tìm kiếm trước khi sửa mô hình. Nếu controller báo `Accepted` nhưng chưa `Ready`, cần xem sự kiện reconciliation và tài nguyên phụ thuộc.

## Kết luận

Phân tích và xác thực xác nhận đặc tả có thể được hiểu; lập kế hoạch chọn cách thực hiện; runtime mới cho biết điều gì xảy ra trên dữ liệu và tài nguyên thực tế. Ba giai đoạn liên hệ chặt chẽ nhưng không thay thế nhau: hợp lệ không đồng nghĩa có nghiệm, có kế hoạch không đồng nghĩa chạy thành công, và được tiếp nhận không đồng nghĩa trạng thái mong muốn đã đạt.

Khi tách rõ các giai đoạn, hệ thống có thể báo lỗi đúng chỗ, quan sát tiến trình tốt hơn, xử lý retry và tác dụng phụ an toàn hơn. Người phát triển cũng có cơ sở để xác định nên sửa đặc tả, thay đổi kế hoạch hay khắc phục điều kiện runtime.
