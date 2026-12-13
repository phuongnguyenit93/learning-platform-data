# Đọc vị trí, đường dẫn dữ liệu và bằng chứng gây phát hiện

Một phát hiện từ Continuous Inspection thường chỉ ra một vị trí trong mã nguồn, nhưng vị trí được đánh dấu chưa chắc là nơi bắt đầu nguyên nhân. Với lỗi bảo mật, dòng được báo có thể là nơi dữ liệu đi tới thao tác nhạy cảm; dữ liệu không an toàn có thể bắt đầu từ request, file, message queue hoặc một hệ thống bên ngoài ở nơi khác. Với bug, vị trí báo có thể là nơi giá trị null được sử dụng, trong khi nguyên nhân nằm ở nhánh khởi tạo hoặc hợp đồng dữ liệu trước đó.

Để xử lý đúng, cần đọc cả **vị trí phát hiện**, **đường dẫn dữ liệu hoặc luồng điều khiển** và **bằng chứng mà rule cung cấp**. Việc này giúp xác định điều kiện gây vấn đề, đánh giá phát hiện có thể xảy ra trong thực tế hay không, chọn cách sửa đúng nguyên nhân và xác minh kết quả sau sửa.

## 1. Một finding thường chứa những thông tin nào?

Tùy công cụ phân tích, một finding (phát hiện) có thể bao gồm:

| Thành phần | Nội dung | Cách sử dụng |
|---|---|---|
| Finding ID | Mã định danh của phát hiện | Theo dõi trạng thái qua các lần phân tích |
| Rule ID / Rule name | Quy tắc đã phát hiện mẫu mã | Hiểu điều kiện mà công cụ đang kiểm tra |
| Message | Mô tả ngắn về vấn đề | Nắm tín hiệu ban đầu |
| Primary location | File và dòng được đánh dấu chính | Bắt đầu đọc đoạn mã liên quan |
| Secondary locations | Các vị trí bổ sung trong cùng finding | Theo dõi nơi dữ liệu bắt đầu, được biến đổi hoặc được sử dụng |
| Dataflow trace | Chuỗi bước dữ liệu đi qua, nếu công cụ hỗ trợ | Tìm source, sink và các bước trung gian |
| Severity / Confidence | Mức độ hậu quả và độ chắc chắn của phát hiện | Ưu tiên điều tra và xử lý |
| Status | Trạng thái như open, confirmed, false positive hoặc resolved | Theo dõi quyết định triage |
| Analysis context | Commit, branch, PR, thời điểm và phiên bản rule | Xác định đúng mã đã được phân tích |

Tên gọi và cấu trúc trường thay đổi theo sản phẩm. Một số công cụ chỉ hiển thị một vị trí và message; công cụ khác có thể cung cấp nhiều vị trí, trace, snippet hoặc liên kết tới mô tả rule.

Không nên chỉ đọc message rồi sửa ngay. Trước hết cần xác định finding thuộc đúng commit và rule nào, sau đó mở mã ở vị trí được chỉ ra và xem các bằng chứng đi kèm.

## 2. Đọc vị trí chính và các vị trí liên quan

### Primary location không nhất thiết là nguyên nhân gốc

Primary location thường là nơi công cụ muốn người review chú ý. Với một số rule, đó là dòng có mẫu mã vi phạm. Với phân tích luồng dữ liệu, đó có thể là sink — nơi dữ liệu đi vào thao tác nhạy cảm. Với lỗi null dereference, đó có thể là dòng truy cập thuộc tính trên một giá trị có khả năng null.

Ví dụ:

```java
String customerId = request.getParameter("customerId");
String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
statement.executeQuery(sql);
```

Công cụ có thể đánh dấu dòng gọi `executeQuery` vì đây là nơi câu truy vấn được thực thi. Nhưng nguyên nhân bắt đầu từ `request.getParameter`, sau đó giá trị được nối vào câu SQL mà không được truyền qua cơ chế tham số hóa phù hợp.

Nếu chỉ thay đổi dòng được đánh dấu mà không hiểu nguồn dữ liệu và cách dữ liệu được truyền tới sink, bản sửa có thể không giải quyết được vấn đề.

### Secondary locations giúp dựng lại ngữ cảnh

Các vị trí bổ sung có thể chỉ ra:

- Nơi dữ liệu được lấy từ nguồn bên ngoài.
- Nơi biến được gán hoặc truyền qua tham số.
- Nơi dữ liệu được ghép, chuyển đổi hoặc lưu vào thuộc tính.
- Nơi dữ liệu đi tới thao tác nhạy cảm.
- Nơi một điều kiện hoặc nhánh quyết định có thể dẫn tới lỗi.

Khi mở từng vị trí, hãy đọc thêm đoạn mã xung quanh, chữ ký hàm, kiểu dữ liệu và các lời gọi liên quan. Một dòng riêng lẻ thường không đủ để hiểu hợp đồng của hàm hoặc điều kiện thực thi.

### Kiểm tra đúng phiên bản mã

Trước khi điều tra, xác nhận:

- Repository và branch.
- Commit SHA được phân tích.
- Pull request hoặc pipeline run liên quan.
- File và số dòng tại commit đó.
- Phiên bản scanner, rule profile và cấu hình có liên quan.

Số dòng có thể dịch chuyển sau khi có commit mới. Nếu mở finding cũ trên phiên bản mã mới, dòng được đánh dấu có thể trỏ tới đoạn mã khác. Luôn dùng commit gắn với kết quả phân tích hoặc tìm lại vị trí tương ứng trong commit hiện tại.

## 3. Hiểu đường dẫn dữ liệu: Source, Propagator và Sink

Trong phân tích luồng dữ liệu (dataflow analysis), công cụ theo dõi cách một giá trị được tạo, truyền qua chương trình và được sử dụng.

Ba khái niệm thường gặp:

- **Source:** nơi dữ liệu đi vào chương trình từ một nguồn cần xem xét, chẳng hạn HTTP request, tham số dòng lệnh, file, database, message queue hoặc biến môi trường.
- **Propagator:** thao tác truyền hoặc biến đổi dữ liệu, chẳng hạn gán biến, nối chuỗi, truyền tham số, trả về từ hàm hoặc lưu vào object.
- **Sink:** nơi dữ liệu được sử dụng trong một thao tác nhạy cảm, chẳng hạn thực thi câu SQL, dựng lệnh hệ điều hành, tạo HTML, mở file hoặc ghi log.

Một đường dẫn đơn giản có dạng:

`Source → Propagator(s) → Sink`

Ví dụ với truy vấn SQL:

```mermaid
flowchart LR
    A["HTTP request: customerId"] --> B["request.getParameter()"]
    B --> C["Nối chuỗi tạo SQL"]
    C --> D["executeQuery(sql)"]
    D --> E["Database"]
```

Source cho biết dữ liệu có thể chịu kiểm soát từ bên ngoài. Sink là thao tác cần bảo vệ. Các bước giữa chúng cho biết dữ liệu đã được biến đổi thế nào.

Không phải mọi source-to-sink trace đều là lỗ hổng. Cần xem dữ liệu có thực sự tới sink trong đường đi khả thi hay không, và có được xử lý bằng cơ chế phù hợp trước khi sử dụng không.

## 4. Đọc một dataflow trace từng bước

Khi công cụ cung cấp trace, nên đọc từ source tới sink hoặc lần ngược từ sink về source. Mỗi bước thường cho biết file, dòng, biến, lời gọi hàm hoặc thao tác truyền dữ liệu.

Một cách đọc có hệ thống:

1. **Tìm source:** xác định dữ liệu bắt đầu ở đâu và ai có thể kiểm soát nó.
2. **Theo dõi biến:** xem dữ liệu được gán, sao chép, truyền vào tham số hoặc lưu vào thuộc tính nào.
3. **Đọc các phép biến đổi:** xác định dữ liệu có được nối chuỗi, giải mã, chuẩn hóa, chuyển kiểu hoặc kết hợp với dữ liệu khác không.
4. **Tìm validation hoặc sanitizer:** xem có bước kiểm tra hoặc biến đổi an toàn nào trên đường đi không.
5. **Xác định sink:** hiểu thao tác cuối cùng sử dụng dữ liệu và ngữ cảnh của nó.
6. **Kiểm tra đường đi thực thi:** xác định các điều kiện, nhánh hoặc quyền truy cập cần có để trace xảy ra.
7. **Đối chiếu bằng chứng:** xem rule mô tả vì sao chuỗi thao tác đó bị coi là rủi ro.

Ví dụ, một trace có thể cho thấy request parameter được truyền qua ba hàm trước khi tới câu truy vấn. Nếu một hàm trung gian gọi phương thức tạo truy vấn tham số hóa, đó có thể là bằng chứng quan trọng. Nhưng phải xác minh đúng overload và cách truyền tham số; tên hàm nghe có vẻ an toàn chưa đủ để kết luận.

### Trace là bằng chứng của công cụ, không phải toàn bộ chương trình

Phân tích tĩnh có thể không theo dõi được mọi framework, reflection, dynamic dispatch, dependency hoặc luồng dữ liệu liên tiến trình. Một số trace bị cắt ngắn hoặc bỏ qua bước mà công cụ không mô hình hóa. Nếu trace không hiển thị sanitizer, điều đó chưa chứng minh không có kiểm soát ở nơi khác; ngược lại, nếu công cụ đánh dấu một hàm là sanitizer, vẫn cần xác nhận cách sử dụng thực tế đáp ứng yêu cầu của sink.

## 5. Phân biệt luồng dữ liệu và luồng điều khiển

Dataflow trả lời câu hỏi **giá trị đi từ đâu tới đâu**. Control flow trả lời câu hỏi **điều kiện nào khiến đoạn mã được thực thi**.

Một finding có thể cần cả hai loại bằng chứng:

- Dataflow xác định giá trị không an toàn có thể tới thao tác nhạy cảm.
- Control flow xác định nhánh nào cần xảy ra để thao tác đó được thực thi.
- Call graph hoặc call chain giúp biết hàm nào gọi hàm nào.
- State analysis giúp hiểu giá trị có thể null, chưa khởi tạo hoặc ở trạng thái không hợp lệ tại một điểm cụ thể.

Ví dụ với null dereference:

```java
Order order = orderRepository.findById(orderId);

if (includeDetails) {
    return order.getDetails();
}
return OrderSummary.empty();
```

Nếu `findById` có thể trả về null, finding tại `order.getDetails()` phụ thuộc ít nhất hai điều:

1. Repository không tìm thấy đơn hàng và trả về null.
2. `includeDetails` là true, khiến nhánh truy cập được thực thi.

Vị trí được đánh dấu là nơi dereference, nhưng bằng chứng cần xem cả hợp đồng trả về của repository và điều kiện điều khiển nhánh. Nếu có một invariant ở lớp gọi bảo đảm đơn hàng luôn tồn tại, cần kiểm tra invariant đó có thực sự áp dụng cho mọi đường đi hay không.

## 6. Validation, Sanitization và Encoding không giống nhau

Khi xem xét đường dẫn dữ liệu, cần phân biệt các biện pháp xử lý:

- **Validation:** kiểm tra dữ liệu có đáp ứng quy tắc cho phép hay không. Ví dụ, mã đơn hàng chỉ được chứa ký tự thuộc tập đã quy định.
- **Sanitization:** biến đổi hoặc loại bỏ thành phần không an toàn theo một quy tắc cụ thể.
- **Encoding / Escaping:** biểu diễn dữ liệu an toàn trong một ngữ cảnh nhất định, chẳng hạn HTML text, HTML attribute hoặc JavaScript string.
- **Parameterized API:** truyền dữ liệu như tham số riêng thay vì ghép dữ liệu vào cú pháp lệnh, ví dụ prepared statement cho SQL.

Một biện pháp không tự động an toàn cho mọi sink. HTML escaping không bảo vệ câu SQL; URL encoding không thay thế validation đường dẫn file; lọc một số ký tự không nhất thiết ngăn được injection.

Cần xác định sink thuộc ngữ cảnh nào rồi chọn biện pháp phù hợp. Cũng cần kiểm tra thứ tự xử lý: dữ liệu có bị biến đổi lại sau khi đã validate hoặc encode không?

## 7. Ví dụ: xác minh phát hiện SQL Injection

### Mã có rủi ro

```java
String customerId = request.getParameter("customerId");
String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
ResultSet result = statement.executeQuery(sql);
```

Cách điều tra:

- **Source:** tham số `customerId` từ HTTP request.
- **Propagator:** giá trị được nối vào chuỗi SQL.
- **Sink:** câu truy vấn được thực thi.
- **Evidence:** dữ liệu từ request có thể ảnh hưởng trực tiếp cấu trúc câu truy vấn.
- **Điều kiện:** endpoint có thể được gọi và request parameter được đưa vào hàm này.

Nếu không có cơ chế tham số hóa hoặc kiểm soát phù hợp ở nơi khác, đây là bằng chứng mạnh cho rủi ro SQL injection.

### Cách sửa bằng parameterized query

```java
String customerId = request.getParameter("customerId");
String sql = "SELECT * FROM orders WHERE customer_id = ?";

PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerId);

ResultSet result = statement.executeQuery();
```

Giá trị được truyền như tham số dữ liệu riêng, không được ghép trực tiếp vào cấu trúc SQL. Sau khi sửa, cần xác minh:

- Đúng API prepared statement được sử dụng.
- Giá trị đầu vào được gán vào đúng placeholder.
- Không còn một đường truy vấn khác dùng chuỗi ghép từ cùng dữ liệu.
- Test bao gồm dữ liệu bình thường và đầu vào chứa ký tự đặc biệt.
- Phân tích lại trên commit mới không còn finding tương ứng hoặc cung cấp lý do rõ nếu công cụ vẫn báo.

Không nên chỉ đổi tên biến hoặc thêm một bước lọc ký tự tùy ý rồi đóng finding. Cần xử lý đúng ranh giới giữa dữ liệu và cú pháp truy vấn.

## 8. Ví dụ: xác minh lỗi truy cập giá trị có thể null

Một finding có thể đánh dấu dòng gọi phương thức trên biến có khả năng null:

```java
Customer customer = customerRepository.find(customerId);
String email = customer.getEmail();
sendReceipt(email);
```

Khi điều tra, cần xác định:

- Hàm `find` trả về null, Optional hay ném exception khi không tìm thấy?
- Có điều kiện nào bảo đảm customer tồn tại trước khi gọi không?
- Có caller nào truyền customerId không hợp lệ?
- Nhánh nào có thể bỏ qua bước kiểm tra?
- Hành vi mong muốn khi không tìm thấy customer là gì?

Một cách sửa tùy hợp đồng có thể là xử lý trường hợp không tồn tại:

```java
Customer customer = customerRepository.find(customerId);

if (customer == null) {
    return ReceiptResult.customerNotFound();
}

sendReceipt(customer.getEmail());
return ReceiptResult.sent();
```

Nếu repository dùng Optional, có thể thể hiện rõ hơn bằng API đó. Điều quan trọng là xác định hành vi nghiệp vụ mong đợi và bảo vệ mọi đường đi có thể dẫn tới dereference, không chỉ làm scanner im lặng.

## 9. Đánh giá bằng chứng để phân loại finding

Sau khi đọc vị trí và trace, có thể phân loại kết quả:

| Kết luận | Bằng chứng cần có | Hành động |
|---|---|---|
| True positive | Đường đi khả thi, điều kiện vi phạm thực sự tồn tại và có thể gây hậu quả | Sửa nguyên nhân, thêm test và phân tích lại |
| False positive | Có bằng chứng rằng điều kiện rule mô tả không xảy ra hoặc đã được bảo vệ đúng trong mọi đường đi liên quan | Ghi lý do, vị trí kiểm soát và bằng chứng; xử lý theo quy trình triage |
| Needs review / Security hotspot | Đoạn mã nhạy cảm tồn tại nhưng chưa đủ bằng chứng để kết luận có lỗ hổng | Nhờ reviewer phù hợp xác minh ngữ cảnh và cách sử dụng |
| Accepted risk | Rủi ro có thật nhưng được người có thẩm quyền chấp nhận có điều kiện | Ghi phạm vi, lý do, biện pháp giảm thiểu, owner và ngày xem xét |
| Unresolved | Chưa đủ dữ liệu để xác minh hoặc chưa tìm được nguyên nhân | Thu thập thêm trace, test, log hoặc thông tin hợp đồng |

Không được dùng false positive để mô tả một vấn đề có thật nhưng khó sửa. Nếu vấn đề tồn tại nhưng nhóm quyết định trì hoãn, cần ghi nhận trạng thái deferred hoặc accepted risk theo chính sách thay vì nói rằng phát hiện sai.

### Độ tin cậy và mức nghiêm trọng hỗ trợ quyết định

- Severity mô tả hậu quả tiềm tàng nếu vấn đề xảy ra.
- Confidence mô tả mức chắc chắn của bằng chứng về phát hiện.
- Likelihood mô tả khả năng vấn đề được kích hoạt hoặc khai thác trong môi trường cụ thể.

Một finding có severity cao nhưng confidence thấp vẫn cần được xác minh sớm. Không nên bỏ qua chỉ vì trace chưa đầy đủ. Ngược lại, confidence cao không tự chứng minh khả năng khai thác trong production; vẫn cần xem exposure, điều kiện thực thi và biện pháp giảm thiểu.

## 10. Từ finding tới bản sửa có thể kiểm chứng

Một quy trình xử lý finding có thể gồm:

1. **Xác nhận ngữ cảnh:** repository, commit, branch, PR, rule và phiên bản công cụ.
2. **Mở vị trí chính:** đọc dòng được đánh dấu và các dòng lân cận.
3. **Mở vị trí phụ:** lần theo source, propagator, sink hoặc các điểm liên quan.
4. **Đọc rule:** hiểu chính xác điều kiện mà rule kiểm tra và loại bằng chứng cần có.
5. **Dựng lại đường đi:** xem dataflow, control flow và call chain; xác định điều kiện khả thi.
6. **Đánh giá biện pháp bảo vệ:** xác minh validation, sanitizer, encoding hoặc API an toàn có thực sự áp dụng cho sink.
7. **Phân loại:** true positive, false positive, hotspot, accepted risk hoặc unresolved.
8. **Sửa đúng nguyên nhân:** thay đổi tại nơi kiểm soát dữ liệu hoặc logic, tránh chỉ che triệu chứng.
9. **Bổ sung kiểm thử:** tái hiện điều kiện gây lỗi và kiểm tra trường hợp bình thường, biên và không hợp lệ.
10. **Chạy lại inspection:** xác nhận kết quả trên commit mới và giữ liên kết với finding ban đầu.

### Bằng chứng tối thiểu nên lưu

- Finding ID và Rule ID.
- Commit SHA và pipeline run.
- Primary/secondary locations.
- Trace hoặc mô tả dataflow/control flow.
- Source, sink và các bước xử lý trung gian khi có.
- Điều kiện thực thi hoặc dữ liệu đầu vào liên quan.
- Kết luận triage và lý do.
- Thay đổi đã thực hiện và test xác minh.
- Người phụ trách và trạng thái cuối.

Việc lưu bằng chứng giúp reviewer khác có thể hiểu quyết định mà không phải lặp lại toàn bộ quá trình điều tra.

## 11. Khi công cụ không cung cấp trace đầy đủ

Không phải finding nào cũng có dataflow trace. Một số rule dựa trên mẫu cú pháp hoặc cấu trúc cục bộ. Khi đó, người điều tra cần tự dựng ngữ cảnh từ mã và test:

- Tìm nơi biến được khởi tạo hoặc nhận giá trị.
- Tìm caller và các vị trí truyền tham số.
- Dùng tìm kiếm tham chiếu để xem biến hoặc hàm được sử dụng ở đâu.
- Kiểm tra interface, kiểu trả về và hợp đồng của dependency.
- Đọc điều kiện trước khi vào nhánh và các guard clause.
- Tạo test tái hiện nếu có thể.
- Kiểm tra log hoặc telemetry nếu cần hiểu hành vi thực tế và dữ liệu nhạy cảm được xử lý an toàn.

Không nên giả định trace vắng mặt nghĩa là không có đường đi. Nó có thể chỉ nằm ngoài khả năng phân tích của rule hoặc công cụ.

## 12. Các lỗi thường gặp khi đọc finding

| Lỗi | Vì sao sai | Cách làm tốt hơn |
|---|---|---|
| Chỉ đọc dòng được đánh dấu | Bỏ qua source hoặc điều kiện gây vấn đề ở nơi khác | Mở secondary locations và lần theo call/data flow |
| Cho rằng source luôn là đầu vào người dùng | Dữ liệu có thể đến từ file, queue, database hoặc cấu hình | Xác định nguồn thực tế và ai kiểm soát nó |
| Coi mọi source-to-sink là lỗ hổng | Có thể tồn tại tham số hóa hoặc kiểm soát đúng ngữ cảnh | Xác minh sanitizer/validation và API ở sink |
| Tin hoàn toàn vào tên hàm an toàn | Tên không chứng minh implementation hoặc cách gọi an toàn | Đọc implementation, overload và dữ liệu thực tế |
| Bỏ qua control flow | Đường dữ liệu có thể không khả thi trong điều kiện hiện tại | Kiểm tra nhánh, guard, quyền và trạng thái |
| Sửa vị trí sink nhưng không sửa nguyên nhân | Đường đi không an toàn khác có thể còn tồn tại | Sửa ranh giới dữ liệu hoặc hợp đồng nguồn |
| Đóng finding trước khi chạy lại | Chưa có bằng chứng bản sửa giải quyết vấn đề | Chạy test và inspection trên commit mới |
| Đọc finding ở commit khác | Dòng và trace có thể không còn đúng | Xác nhận SHA và phiên bản phân tích |

## 13. Checklist đọc vị trí, đường dẫn dữ liệu và bằng chứng

- [ ] Finding gắn với đúng repository, commit SHA, branch và PR.
- [ ] Đã đọc Rule ID, message, severity và confidence.
- [ ] Đã mở primary location và đọc đủ ngữ cảnh xung quanh.
- [ ] Đã xem secondary locations hoặc trace nếu công cụ cung cấp.
- [ ] Đã xác định source, propagator và sink khi là finding dataflow.
- [ ] Đã kiểm tra control flow, call chain và điều kiện thực thi.
- [ ] Validation, sanitizer, encoding hoặc API an toàn được xác minh tại đúng ngữ cảnh.
- [ ] Đã phân biệt true positive, false positive, hotspot và accepted risk.
- [ ] Bản sửa xử lý nguyên nhân và có test tái hiện hoặc xác minh.
- [ ] Inspection được chạy lại trên commit mới.
- [ ] Finding có quyết định, owner và bằng chứng có thể truy nguyên.

## Kết luận

Vị trí được công cụ đánh dấu là điểm bắt đầu điều tra, không nhất thiết là nguyên nhân gốc. Đọc secondary locations, dataflow trace, control flow và mô tả rule giúp hiểu dữ liệu bắt đầu ở đâu, đi qua những bước nào và được sử dụng tại sink ra sao. Khi không có trace, có thể dựng lại đường đi bằng cách đọc caller, hợp đồng hàm, điều kiện và test.

Một quyết định triage đáng tin cậy cần dựa trên bằng chứng về đường đi khả thi, biện pháp bảo vệ và tác động thực tế. Sửa đúng nguyên nhân, bổ sung test và chạy lại Continuous Inspection trên commit mới giúp nhóm xác nhận finding đã được xử lý, đồng thời giữ được lịch sử quyết định rõ ràng trong vòng phản hồi chất lượng mã.

