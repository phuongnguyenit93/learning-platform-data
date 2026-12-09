# Đánh giá chi phí xây DSL so với dùng API hoặc công cụ sẵn có

Một DSL riêng có thể giúp người dùng diễn đạt policy, truy vấn hoặc trạng thái mong muốn bằng ngôn ngữ của miền. Nhưng việc tạo ra một cú pháp mới cũng đồng nghĩa nhóm phát triển phải sở hữu parser, mô hình dữ liệu, semantics, validation, tài liệu, công cụ hỗ trợ, bảo mật và khả năng tương thích trong nhiều năm.

Vì vậy, câu hỏi đúng không chỉ là “có thể xây DSL không?” mà là “DSL có tạo đủ giá trị trong suốt vòng đời để bù chi phí xây dựng và sở hữu nó không?”. Nhiều nhu cầu có thể được giải quyết bằng API có kiểu, thư viện, SQL, cấu hình của nền tảng hoặc một công cụ đã được duy trì. Trong một số trường hợp, mở rộng một công cụ hiện có có chi phí thấp hơn đáng kể so với xây một ngôn ngữ mới.

Bài viết đưa ra cách so sánh bốn lựa chọn: dùng API, dùng công cụ sẵn có, mở rộng công cụ hiện có và tự xây DSL. Trọng tâm là tổng chi phí sở hữu (Total Cost of Ownership - TCO), chi phí cơ hội, lợi ích cho người dùng, rủi ro vận hành và điểm hòa vốn.

## 1. DSL giải quyết loại chi phí nào?

DSL thường có giá trị khi một miền có nhiều quy tắc hoặc cấu hình lặp lại, nhiều người cần đọc và thay đổi chúng, hoặc người dùng không nên phải viết mã tổng quát để diễn đạt một ý định chuyên biệt.

Ví dụ, nhiều nhóm bán hàng cần khai báo chính sách giảm giá:

~~~text
Áp dụng giảm giá 10% khi:
- Đơn hàng thuộc nhóm sản phẩm được khuyến mại.
- Khách hàng là thành viên ưu tiên.
- Đơn hàng chưa bị hủy.
~~~

Nếu không có DSL, mỗi nhóm có thể viết điều kiện riêng trong Java, SQL hoặc cấu hình ứng dụng. Theo thời gian, điều kiện bị sao chép, cách hiểu khác nhau và việc thay đổi cần đến lập trình viên.

Một DSL có thể đưa policy về một dạng chuẩn để người dùng có thẩm quyền chỉnh sửa, review, test và phát hành.

Tuy nhiên, DSL không tự loại bỏ chi phí. Nó chuyển chi phí từ việc viết từng quy tắc trong ứng dụng sang việc xây dựng và duy trì nền tảng diễn giải quy tắc.

### Giá trị tiềm năng của DSL

- Giảm lặp lại logic giữa nhiều ứng dụng.
- Cho phép chuyên gia miền chỉnh sửa policy mà không phải sửa code.
- Chuẩn hóa vocabulary và semantics.
- Hỗ trợ validation trước khi triển khai.
- Giải thích vì sao một rule được áp dụng hoặc bị từ chối.
- Tạo audit trail cho thay đổi policy.
- Tách policy khỏi vòng release của ứng dụng.

### Chi phí tiềm năng của DSL

- Khảo sát miền, thiết kế vocabulary và grammar.
- Parser, AST, type checking và semantic validation.
- Runtime engine, adapter và tích hợp.
- Editor, autocomplete, diagnostics và tài liệu.
- Bảo mật, sandbox, quota và kiểm soát quyền.
- Test, migration, versioning và tương thích ngược.
- Hỗ trợ người dùng, vận hành và xử lý sự cố.

Một DSL chỉ đáng đầu tư khi giá trị của nó lớn hơn tổng các chi phí này trong khoảng thời gian dự kiến.

## 2. Bốn lựa chọn cần so sánh

Trước khi quyết định tự xây, hãy so sánh ít nhất bốn hướng.

| Lựa chọn | Mô tả | Thường phù hợp khi |
|---|---|---|
| Dùng API hoặc thư viện | Gọi API có kiểu trong ngôn ngữ lập trình hiện tại | Người dùng chính là lập trình viên; nhu cầu tương đối nhỏ và ổn định |
| Dùng công cụ sẵn có | Dùng SQL, workflow engine, policy engine, cấu hình nền tảng hoặc sản phẩm thương mại | Công cụ đã đáp ứng phần lớn semantics và yêu cầu vận hành |
| Mở rộng công cụ hiện có | Thêm function, plugin, adapter, schema hoặc vocabulary lên nền tảng có sẵn | Nền tảng phù hợp nhưng còn thiếu một phần khả năng miền |
| Tự xây DSL | Xây cú pháp, semantics và engine chuyên biệt | Miền ổn định, nhu cầu lặp lại lớn và lợi ích tùy biến đủ cao |

Không nên so sánh “DSL riêng” với “không làm gì”. Đối chứng thực tế thường là API, thư viện hoặc công cụ mà nhóm đã có thể triển khai ngay.

### Dùng API

Một API có kiểu có thể biểu đạt rule mà không cần parser riêng:

~~~java
Specification<Order> eligible =
    where(Order::paymentStatus).is(PAID)
        .and(Order::customerIsActive)
        .and(Order::total).isAtLeast(minimumTotal);
~~~

Ưu điểm:

- Compiler kiểm tra nhiều lỗi kiểu dữ liệu.
- IDE hỗ trợ điều hướng, autocomplete và refactor.
- Không cần định nghĩa một grammar độc lập.
- Dễ tích hợp với code, test và dependency injection hiện có.

Giới hạn:

- Người viết cần biết ngôn ngữ lập trình.
- Policy thường nằm trong vòng release ứng dụng.
- Người dùng nghiệp vụ khó tự chỉnh sửa.
- API có thể lộ chi tiết mô hình code.

### Dùng công cụ sẵn có

Ví dụ:

- SQL cho truy vấn và thao tác dữ liệu.
- Kubernetes manifest cho desired state của workload.
- Terraform hoặc công cụ IaC cho hạ tầng.
- Workflow engine cho quy trình nhiều bước.
- Policy engine cho quyết định truy cập hoặc quy tắc.
- Công cụ BI cho truy vấn và báo cáo.

Ưu điểm là có sẵn hệ sinh thái, tài liệu, vận hành và cộng đồng. Chi phí ban đầu có thể thấp hơn đáng kể so với tự xây.

Giới hạn là vocabulary và semantics có thể không khớp miền. Tùy biến sâu có thể tạo lock-in, phụ thuộc phiên bản hoặc buộc nhóm chấp nhận mô hình dữ liệu của sản phẩm.

### Mở rộng công cụ hiện có

Một nền tảng có thể hỗ trợ plugin, custom function, provider hoặc extension. Nhóm chỉ cần bổ sung phần thiếu.

Đây thường là lựa chọn đáng kiểm tra trước khi viết parser và runtime mới. Tuy nhiên, cần xác định extension point có ổn định không, plugin được chạy ở đâu, quyền nào được cấp và nâng cấp nền tảng có làm hỏng extension không.

### Tự xây DSL

Tự xây cho phép kiểm soát vocabulary, semantics, UX và runtime. Đổi lại, nhóm trở thành chủ sở hữu ngôn ngữ và mọi công cụ xung quanh nó.

Chi phí không dừng ở phiên bản đầu tiên. Khi có policy đã lưu trong production, mọi thay đổi grammar, kiểu dữ liệu hoặc semantics đều có thể trở thành một bài toán tương thích và migration.

## 3. So sánh theo nhiệm vụ, không theo sở thích công nghệ

Một công nghệ có thể mạnh nhưng không phù hợp với người dùng hoặc công việc cụ thể.

Hãy đánh giá:

- Ai viết đặc tả?
- Ai đọc và review?
- Ai chịu trách nhiệm khi kết quả sai?
- Đặc tả được tạo một lần hay thay đổi hàng ngày?
- Có bao nhiêu ứng dụng hoặc nhóm cùng sử dụng?
- Người dùng cần khả năng biểu đạt đến đâu?
- Có cần preview, explain, audit và phê duyệt không?
- Hành vi có side effect hoặc ảnh hưởng đến dữ liệu quan trọng không?
- Nền tảng hiện tại có thể thực thi semantics cần thiết không?

Ví dụ, nếu chỉ có năm lập trình viên viết một số điều kiện cố định, một Java API có kiểu thường đơn giản hơn DSL riêng. Nếu có hàng trăm policy được chuyên gia nghiệp vụ cập nhật thường xuyên, một giao diện policy chuyên miền có thể đem lại giá trị lớn hơn.

### Ma trận phù hợp sơ bộ

| Nhu cầu | API | Công cụ sẵn có | DSL riêng |
|---|---|---|---|
| Người dùng chủ yếu là lập trình viên | Rất phù hợp | Phù hợp nếu có công cụ tương ứng | Chỉ khi API trở nên khó dùng |
| Người dùng nghiệp vụ tự sửa policy | Hạn chế | Phù hợp nếu UI/vocabulary đáp ứng | Có thể phù hợp |
| Nhu cầu chuẩn và phổ biến | Phù hợp | Thường ưu tiên | Thường khó biện minh |
| Vocabulary đặc thù của miền | Có thể mô hình hóa | Tùy khả năng mở rộng | Có lợi thế |
| Cần triển khai nhanh | Thường nhanh | Thường nhanh nếu đã có | Chậm hơn |
| Cần kiểm soát semantics rất riêng | Có thể | Phụ thuộc extension | Có lợi thế nhưng chi phí cao |
| Nhiều người dùng và policy lặp lại | Có thể khó quản lý | Phù hợp nếu đáp ứng | Có thể tạo giá trị dài hạn |

Ma trận chỉ giúp sàng lọc. Quyết định cuối cùng phải dựa trên thử nghiệm với dữ liệu, người dùng và quy trình thật.

## 4. Tính tổng chi phí sở hữu thay vì chỉ tính chi phí viết parser

TCO cần tính cả chi phí trước khi phát hành và sau khi hệ thống đi vào sử dụng.

Một mô hình đơn giản:

~~~text
TCO(horizon) =
    discovery and domain modeling
  + design and implementation
  + integration and migration
  + testing and security
  + documentation and user training
  + operation and support
  + maintenance and compatibility
  + incident and change costs
  + licensing or infrastructure
~~~

Trong đó horizon là khoảng thời gian đánh giá, chẳng hạn ba hoặc năm năm.

### Chi phí khám phá và mô hình hóa

Trước khi viết code, nhóm cần:

- Phỏng vấn người dùng và xác định persona.
- Thu thập policy, ví dụ và ngoại lệ.
- Xây glossary và mô hình miền.
- Xác định vocabulary, kiểu dữ liệu và semantics.
- Chọn ranh giới giữa query, rule, command và desired state.
- Làm rõ quyền, audit và trách nhiệm phê duyệt.

Nếu bỏ qua giai đoạn này, nhóm có thể xây một DSL đẹp về kỹ thuật nhưng không khớp cách người dùng làm việc. Việc đổi vocabulary sau khi có nhiều policy đã lưu thường tốn kém hơn.

### Chi phí triển khai

Một DSL ngoài parser thường cần:

- Lexer/parser hoặc parser generator.
- AST và cơ chế chuẩn hóa.
- Name resolution và type checking.
- Semantic validation.
- Interpreter, compiler hoặc query planner.
- Runtime adapter tới database, API hoặc engine.
- Error reporting và source mapping.
- Editor, formatter, autocomplete hoặc UI.

Không phải DSL nào cũng cần mọi thành phần. Nhưng nếu người dùng cần trải nghiệm viết và debug tốt, parser tối thiểu thường chưa đủ.

### Chi phí tích hợp

Tích hợp có thể gồm:

- Authentication và authorization.
- Multi-tenancy.
- Kho lưu policy và version.
- API quản lý, preview và publish.
- CI/CD và approval workflow.
- Observability và audit.
- Kết nối hệ thống dữ liệu.
- Tương thích với các ứng dụng hiện có.

Một DSL không thể tạo giá trị nếu người dùng không thể lưu, review, triển khai và theo dõi policy một cách an toàn.

### Chi phí vận hành và hỗ trợ

Sau khi phát hành, nhóm phải xử lý:

- Policy không parse hoặc không validate.
- Runtime chậm hoặc dùng quá nhiều tài nguyên.
- Người dùng hiểu sai semantics.
- Thay đổi schema hoặc field.
- Lỗi do provider hoặc dependency.
- Policy cũ cần chạy trên engine mới.
- Sự cố bảo mật hoặc phân quyền.
- Câu hỏi hỗ trợ và đào tạo người dùng.

Đây là chi phí lặp lại. Một DSL có thể rẻ ở năm đầu nhưng đắt ở năm thứ ba nếu vocabulary và semantics thay đổi liên tục.

## 5. Đừng bỏ sót chi phí ẩn

Chi phí ẩn thường là lý do một DSL nhỏ ban đầu biến thành nền tảng lớn.

| Chi phí ẩn | Vì sao phát sinh |
|---|---|
| Diagnostics | Người dùng cần biết lỗi nằm ở đâu và cách sửa |
| Editor/tooling | Cần autocomplete, syntax highlighting, formatter và schema support |
| Explainability | Cần giải thích vì sao rule được áp dụng hoặc không |
| Security | Đặc tả có thể truy cập dữ liệu hoặc kích hoạt hành động |
| Sandbox/resource limits | Ngăn rule tiêu thụ CPU, memory hoặc thời gian vô hạn |
| Versioning | Policy cũ phải tiếp tục đọc hoặc được migrate |
| Backward compatibility | Người dùng không muốn policy cũ đổi nghĩa sau nâng cấp |
| Test harness | Cần fixture, simulation và regression tests |
| Training | Người dùng cần học vocabulary và cách debug |
| Governance | Cần review, phê duyệt, audit và rollback |
| Incident response | Cần người hiểu parser, engine và policy để xử lý sự cố |
| Ownership | Cần nhóm chịu trách nhiệm lâu dài cho ngôn ngữ |

Một quyết định xây DSL cần có chủ sở hữu sản phẩm và kỹ thuật. Nếu không có ai chịu trách nhiệm nâng cấp và hỗ trợ, chi phí bảo trì sẽ chuyển thành rủi ro cho các nhóm sử dụng.

## 6. Tính cả chi phí của việc không xây DSL

Không xây DSL cũng có chi phí:

- Lập trình viên lặp lại điều kiện ở nhiều ứng dụng.
- Người dùng phải tạo ticket cho thay đổi nhỏ.
- Policy bị sao chép và lệch nhau.
- Mỗi thay đổi phải chờ release ứng dụng.
- Khó audit ai đã thay đổi quy tắc.
- Khó giải thích quyết định cũ.
- Chuyên gia miền trở thành nút thắt vì mọi câu hỏi phải qua họ.

Hãy đo các chi phí này thay vì mặc định chúng bằng không.

Ví dụ, nếu mỗi thay đổi policy cần hai ngày của lập trình viên và có 30 thay đổi mỗi quý, chi phí cơ hội có thể lớn hơn đáng kể so với việc xây một công cụ cho policy owner.

Ngược lại, nếu chỉ có một thay đổi mỗi năm, một DSL riêng có thể không bao giờ thu hồi được chi phí đầu tư.

## 7. Ví dụ ước tính TCO trong ba năm

Giả sử một tổ chức có 10 policy owner thường xuyên cập nhật quy tắc miễn phí vận chuyển. Các con số dưới đây chỉ là ví dụ để minh họa cách tính, không phải báo giá thị trường.

So sánh hai lựa chọn:

- API trong ứng dụng: 25 ngày công đầu tư, 10 ngày công mỗi năm để duy trì.
- DSL riêng: 110 ngày công đầu tư, 28 ngày công mỗi năm để duy trì.

Giả sử DSL giúp policy owner tiết kiệm tổng cộng 55 ngày công mỗi năm do tự chỉnh sửa, review và phát hành policy mà không cần chờ lập trình viên.

| Khoản mục | API | DSL riêng |
|---|---:|---:|
| Đầu tư ban đầu | 25 ngày | 110 ngày |
| Duy trì mỗi năm | 10 ngày | 28 ngày |
| Tổng chi phí 3 năm | 55 ngày | 194 ngày |
| Tiết kiệm thời gian người dùng nhờ DSL | 0 ngày | 165 ngày |

Chi phí tăng thêm ban đầu khi chọn DSL:

~~~text
110 - 25 = 85 ngày công
~~~

Chi phí duy trì tăng thêm mỗi năm:

~~~text
28 - 10 = 18 ngày công
~~~

Lợi ích ròng mỗi năm theo giả định:

~~~text
55 - 18 = 37 ngày công
~~~

Thời gian hòa vốn gần đúng:

~~~text
85 / 37 = 2.3 năm
~~~

Trong ba năm, lợi ích ròng ước tính:

~~~text
165 - (85 + 18 * 3) = 26 ngày công
~~~

Theo giả định này, DSL bắt đầu có lợi về thời gian trong khoảng năm thứ ba. Nhưng kết quả khá nhạy với số policy owner, tần suất thay đổi, chi phí bảo trì và mức tiết kiệm thực tế.

### Không quy đổi mọi lợi ích thành ngày công

Một số lợi ích khó định lượng:

- Giảm sai sót policy.
- Rút ngắn thời gian đưa thay đổi ra thị trường.
- Tăng khả năng audit.
- Giảm phụ thuộc vào một vài chuyên gia.
- Cải thiện khả năng giải thích quyết định.

Hãy ghi riêng các lợi ích này và cách đo chúng. Không nên cộng một con số lợi ích chủ quan vào TCO rồi gọi đó là ROI chính xác.

### Tính theo kịch bản

Ít nhất nên có ba kịch bản:

| Kịch bản | Giả định | Kết quả có thể xảy ra |
|---|---|---|
| Thấp | Ít policy, người dùng ít tự phục vụ, bảo trì cao | DSL không hòa vốn |
| Cơ sở | Tần suất thay đổi và mức tiết kiệm như ước tính | Hòa vốn gần cuối kỳ |
| Cao | Nhiều nhóm dùng chung, policy thay đổi thường xuyên | DSL có thể hoàn vốn sớm |

Nếu quyết định chỉ hợp lý trong kịch bản lạc quan, cần thử nghiệm thêm trước khi cam kết xây nền tảng.

## 8. Break-even không phải tiêu chí duy nhất

Công thức hòa vốn giúp trả lời khi nào lợi ích tích lũy bù phần đầu tư tăng thêm. Nhưng nó không phản ánh đầy đủ rủi ro.

Hãy xem thêm:

- Xác suất dự án hoàn thành đúng phạm vi.
- Khả năng người dùng thực sự chuyển sang DSL.
- Khả năng vocabulary ổn định.
- Chi phí nâng cấp dependency và runtime.
- Rủi ro bảo mật do mở rộng khả năng biểu đạt.
- Chi phí lock-in nếu chọn công cụ thương mại.
- Chi phí migration nếu sau này phải bỏ DSL.

### Chi phí cơ hội

Một nhóm có 100 ngày công để xây DSL cũng có thể dùng 100 ngày đó để cải thiện API, giảm lỗi dữ liệu hoặc hoàn thành tính năng sản phẩm.

Chi phí cơ hội là giá trị của công việc tốt nhất bị trì hoãn hoặc không thực hiện. Nếu DSL chỉ tiết kiệm một ít thời gian nhưng làm chậm tính năng cốt lõi, quyết định có thể không hợp lý dù phép tính TCO trực tiếp có vẻ dương.

### Rủi ro tập trung vào người sở hữu

Nếu chỉ một hoặc hai người hiểu grammar và runtime, họ trở thành điểm nghẽn. Khi nghỉ việc hoặc chuyển nhóm, tổ chức có thể không còn khả năng sửa lỗi hoặc nâng cấp DSL.

Đưa chi phí chuyển giao tri thức, tài liệu, test và đào tạo vào kế hoạch.

## 9. Khi nào nên dùng API?

API thường là lựa chọn tốt khi:

- Người sử dụng chính là lập trình viên.
- Số lượng quy tắc không lớn.
- Quy tắc thay đổi cùng nhịp release ứng dụng.
- Compiler và IDE đã cung cấp đủ hỗ trợ.
- Không cần cho người ngoài nhóm phát triển chỉnh sửa.
- Ngữ nghĩa có thể biểu đạt bằng kiểu và method thông thường.

Ví dụ, nếu ứng dụng chỉ có một vài loại điều kiện lọc, một Specification API hoặc Predicate composition trong Java có thể đủ.

~~~java
Predicate<Order> eligible =
    order -> order.isPaid()
        && order.customer().isActive()
        && order.total().compareTo(minimum) >= 0;
~~~

Không cần parser mới chỉ để cho phép lập trình viên viết cùng biểu thức đó trong một file riêng.

### Dấu hiệu API đang trở nên khó quản lý

- Nhiều nhóm sao chép cùng một policy.
- Điều kiện bị phân kỳ giữa các ứng dụng.
- Người dùng nghiệp vụ cần thay đổi mà không thể sửa code.
- API có quá nhiều overload và builder khó hiểu.
- Quy tắc cần lưu trữ, audit và đánh giá ngoài vòng đời process.
- Cần biểu diễn policy qua giao diện hoặc file có version.

Khi đó, có thể cân nhắc một lớp cấu hình hoặc DSL, nhưng trước tiên hãy thử mở rộng API và domain model hiện tại.

## 10. Khi nào nên dùng công cụ sẵn có?

Ưu tiên công cụ có sẵn khi nó đã đáp ứng semantics, quy mô và yêu cầu vận hành.

Ví dụ:

| Nhu cầu | Công cụ/chuẩn có thể xem xét |
|---|---|
| Truy vấn dữ liệu quan hệ | SQL và query builder |
| Desired state cho workload | Kubernetes API và manifest |
| Mô tả hạ tầng | Terraform hoặc công cụ IaC tương đương |
| Workflow nhiều bước | Workflow engine phù hợp |
| Policy truy cập | Policy engine chuyên dụng |
| Validation dữ liệu | Schema và validation framework |
| Báo cáo và khám phá dữ liệu | BI/query tool |

### Kiểm tra mức độ phù hợp thực chất

Đừng chỉ xem danh sách tính năng. Hãy thử một số tình huống đại diện:

- Policy thông thường.
- Ngoại lệ quan trọng.
- Dữ liệu thiếu hoặc trạng thái unknown.
- Chạy đồng thời.
- Timeout và retry.
- Audit và explain.
- Phân quyền theo tenant.
- Nâng cấp schema hoặc version.

Nếu công cụ xử lý tốt các tình huống đó mà không cần nhiều workaround, tự xây DSL có thể không đem lại lợi ích đủ lớn.

### Tính chi phí tích hợp và lock-in

Một sản phẩm sẵn có có thể có phí license, phí theo lượt chạy hoặc chi phí hạ tầng. Nó cũng có thể tạo lock-in vào schema, runtime và định dạng lưu trữ riêng.

Đánh giá:

- Dữ liệu và policy có thể export ở định dạng mở không?
- Có thể chuyển sang engine khác không?
- API và extension point có ổn định không?
- Vendor có chính sách hỗ trợ và vòng đời rõ không?
- Có giới hạn số người dùng, môi trường hoặc lượt thực thi không?
- Ai sở hữu dữ liệu và audit log?

Một công cụ có giá license thấp nhưng migration rất khó vẫn có thể đắt về TCO.

## 11. Khi nào nên mở rộng công cụ hiện có?

Mở rộng là lựa chọn trung gian nếu công cụ đã có parser, editor, runtime, authorization hoặc workflow quản lý.

Ví dụ:

- Thêm custom function cho một khái niệm miền.
- Thêm provider hoặc adapter cho một nguồn dữ liệu.
- Bổ sung schema validation.
- Thêm UI form trên API hiện có.
- Viết plugin giải thích kết quả.
- Đưa vocabulary miền vào một policy engine.

Trước khi mở rộng, hãy xác minh:

- Extension API có được hỗ trợ chính thức không?
- Extension có chạy trong process tin cậy hay sandbox?
- Có thể test độc lập không?
- Phiên bản nền tảng mới có tương thích không?
- Extension có được cấp quyền vượt quá nhu cầu không?
- Có thể thay thế hoặc gỡ extension mà không làm mất dữ liệu không?

Nếu extension point không ổn định và phải fork toàn bộ nền tảng, chi phí có thể gần bằng tự xây mà vẫn chịu thêm lock-in.

## 12. Khi nào DSL riêng đáng đầu tư?

DSL riêng có thể hợp lý khi nhiều điều kiện cùng đúng:

- Miền có vocabulary ổn định và khác biệt.
- Nhiều người hoặc nhiều ứng dụng cần cùng diễn đạt policy.
- Đặc tả thay đổi thường xuyên hơn vòng release ứng dụng.
- Người dùng cần chỉnh sửa nhưng không nên viết code tổng quát.
- Các công cụ hiện có không đáp ứng semantics quan trọng.
- Có thể giới hạn DSL vào một tập khả năng rõ.
- Có nhóm chịu trách nhiệm parser, runtime, tooling và migration lâu dài.
- Lợi ích đo được vượt TCO và chi phí cơ hội.

### Dấu hiệu chưa nên xây

- Chỉ có một use case nhỏ.
- Yêu cầu còn thay đổi liên tục.
- Người dùng thực tế vẫn là lập trình viên.
- API hiện tại đã đủ rõ và dễ test.
- Công cụ sẵn có đáp ứng phần lớn yêu cầu.
- Không có owner cho ngôn ngữ sau khi phát hành.
- Không có ngân sách cho versioning, diagnostics và bảo mật.
- Động lực chính chỉ là muốn có cú pháp “đẹp” hoặc “giống tiếng Anh”.

Một DSL không thành công chỉ vì cú pháp trông dễ đọc. Nó phải giúp người dùng hoàn thành công việc tốt hơn và tạo ra hệ thống có chi phí vòng đời hợp lý.

## 13. Prototype trước khi cam kết xây nền tảng

Không nên xây toàn bộ parser và runtime trước khi xác nhận người dùng cần gì. Hãy làm prototype nhỏ với một nhóm policy thật.

### Phạm vi prototype

Chọn một miền hẹp, chẳng hạn policy miễn phí vận chuyển:

- 5 đến 10 rule thực tế.
- 2 đến 3 nhóm người dùng.
- Một tập dữ liệu mẫu đã được phê duyệt.
- Các trường hợp null, ngoại lệ và xung đột.
- Một API hoặc công cụ hiện có làm baseline so sánh.

Prototype có thể dùng YAML hoặc UI đơn giản để tạo một AST nhỏ. Chưa cần xây ngôn ngữ tổng quát.

### Đặt tiêu chí thành công trước khi thử

Ví dụ:

- Policy owner có thể tạo hoặc sửa rule mà không cần lập trình viên.
- Người review hiểu được rule và các ngoại lệ.
- Engine giải thích được lý do pass/fail.
- Validation phát hiện lỗi kiểu và field không tồn tại.
- Không có side effect ngoài phạm vi được cấp quyền.
- Thời gian thay đổi policy giảm so với quy trình hiện tại.
- Chi phí hỗ trợ mỗi policy không tăng.

Đo bằng tác vụ, không chỉ hỏi người dùng có thích giao diện không.

### So sánh cùng một bài toán

Thực hiện cùng một thay đổi bằng:

1. API hiện tại.
2. Công cụ sẵn có.
3. Prototype DSL.

Đo:

- Thời gian hoàn thành.
- Số lỗi cú pháp và lỗi nghiệp vụ.
- Thời gian review.
- Số lần cần trợ giúp.
- Khả năng giải thích kết quả.
- Chi phí triển khai và rollback.

Nếu DSL không cải thiện đáng kể trải nghiệm hoặc độ đúng, hãy dừng ở prototype.

## 14. Ước tính effort theo thành phần

Thay vì ước tính một con số chung “xây DSL”, hãy tách theo workstream.

| Workstream | Câu hỏi cần trả lời |
|---|---|
| Domain discovery | Vocabulary và policy đã ổn định chưa? |
| Language design | Grammar, type system và semantics gồm những gì? |
| Parser/AST | Cần parser riêng hay schema adapter là đủ? |
| Validation | Kiểm tra syntax, type, reference và semantic ra sao? |
| Runtime | Interpreter, compiler hay adapter tới engine sẵn có? |
| UX/tooling | Người dùng cần editor, preview, autocomplete hay chỉ file config? |
| Security | Giới hạn field, function, tenant và side effect thế nào? |
| Integration | Lưu, version, publish và rollback policy ra sao? |
| Testing | Có test harness, fixture và regression suite không? |
| Operations | Ai trực, theo dõi latency, quota và lỗi runtime? |
| Evolution | Migration và backward compatibility được quản lý ra sao? |

Với mỗi workstream, ước tính:

- Chi phí ban đầu.
- Chi phí mỗi lần phát hành.
- Chi phí vận hành mỗi tháng/năm.
- Mức độ bất định.
- Người hoặc nhóm sở hữu.

Hãy dùng khoảng ước tính và ghi rõ giả định thay vì tạo cảm giác chính xác giả bằng một số duy nhất.

## 15. Quy trình ra quyết định build, buy, extend hay reuse

Một quy trình có thể thực hiện theo các bước:

1. Mô tả nhiệm vụ người dùng và kết quả cần đạt.
2. Xác định vocabulary, semantics và yêu cầu không thể thương lượng.
3. Kiểm tra API hoặc thư viện hiện tại.
4. Khảo sát công cụ sẵn có và extension point.
5. Tạo một prototype cho phương án có tiềm năng nhất.
6. So sánh cùng dữ liệu và tác vụ thực tế.
7. Tính TCO trong khoảng thời gian phù hợp.
8. Tính chi phí cơ hội và rủi ro migration/lock-in.
9. Xác định owner, ngân sách và năng lực vận hành.
10. Chọn phương án nhỏ nhất đáp ứng đầy đủ hợp đồng.
11. Đặt tiêu chí dừng hoặc mở rộng sau thử nghiệm.

### Cây quyết định sơ bộ

~~~text
Người dùng chính là lập trình viên?
        |
   Yes  |  No
    |       |
    v       v
API có đủ?  Công cụ có sẵn có vocabulary/UX phù hợp?
    |                  |
 Yes|No             Yes|No
    |                  |
    v                  v
 Dùng API       Dùng hoặc mở rộng công cụ
                       |
                       v
                Vẫn thiếu semantics quan trọng?
                       |
                  Yes  |  No
                   |      |
                   v      v
             Prototype DSL  Dừng ở công cụ
                   |
                   v
             TCO và lợi ích có đạt?
                   |
              Yes  |  No
               |      |
               v      v
          Đầu tư có kiểm soát  Dừng hoặc quay lại API/tool
~~~

Đây là cây sàng lọc. Một công cụ vẫn có thể phù hợp dù người dùng không phải lập trình viên; API vẫn có thể là lớp nội bộ phía sau một UI.

## 16. Quản lý rủi ro khi chọn DSL riêng

Nếu quyết định đầu tư, cần giảm rủi ro bằng cách giới hạn phạm vi và quản lý vòng đời.

### Giữ DSL nhỏ

- Chỉ thêm construct phục vụ use case đã xác nhận.
- Tránh biến DSL thành ngôn ngữ đa mục đích.
- Ưu tiên vocabulary ổn định.
- Giữ AST và semantics độc lập với parser.
- Không expose arbitrary code hoặc truy cập tài nguyên tùy ý.

### Có kế hoạch vận hành từ đầu

- Version schema và policy.
- Lưu lịch sử thay đổi.
- Có validation trước publish.
- Có preview và explain.
- Có canary hoặc rollout theo nhóm.
- Có rollback policy.
- Theo dõi lỗi, latency và tài nguyên.
- Có quy trình incident và người sở hữu.

### Không để policy cũ trở thành gánh nặng

Khi semantics thay đổi, cần biết policy nào bị ảnh hưởng, có thể migrate tự động không và ai phê duyệt. Không thay đổi nghĩa của policy đã lưu một cách âm thầm.

### Đặt ngưỡng dừng

Trước prototype, ghi rõ điều kiện dừng, ví dụ:

- Người dùng vẫn cần lập trình viên cho phần lớn thay đổi.
- TCO dự kiến vượt lợi ích đo được.
- Không thể giới hạn quyền hoặc side effect đủ an toàn.
- Công cụ hiện có đã đáp ứng sau khi cấu hình.
- Không có owner dài hạn.

Việc dừng một prototype không đạt tiêu chí là một kết quả có ích: nó tránh biến thử nghiệm thành nền tảng phải bảo trì.

## 17. Mẫu bảng so sánh để review

Có thể dùng mẫu sau cho quyết định kiến trúc:

| Tiêu chí | API | Công cụ sẵn có | Mở rộng công cụ | DSL riêng |
|---|---|---|---|---|
| Chi phí ban đầu |  |  |  |  |
| Chi phí duy trì |  |  |  |  |
| Thời gian đưa vào dùng |  |  |  |  |
| Phù hợp vocabulary miền |  |  |  |  |
| Khả năng người dùng tự phục vụ |  |  |  |  |
| Type checking/validation |  |  |  |  |
| Explainability |  |  |  |  |
| Security và isolation |  |  |  |  |
| Versioning/migration |  |  |  |  |
| Tích hợp hệ thống hiện có |  |  |  |  |
| Lock-in |  |  |  |  |
| Owner dài hạn |  |  |  |  |

Chấm điểm chỉ có ý nghĩa khi mỗi điểm có bằng chứng hoặc giả định được ghi rõ. Không nên cộng các điểm số tùy ý rồi coi phương án cao nhất là đáp án khách quan.

## 18. Những sai lầm thường gặp

### Chỉ tính thời gian viết parser

Parser có thể là phần nhỏ so với tooling, migration, security và support. Tính TCO theo vòng đời.

### So sánh DSL với không làm gì

Baseline nên là API, công cụ hiện tại hoặc quy trình đang chạy. Không dùng đối chứng yếu để làm DSL có vẻ hấp dẫn.

### Coi công cụ miễn phí là không tốn chi phí

License bằng không không có nghĩa tích hợp, vận hành, đào tạo và migration bằng không.

### Bỏ qua chi phí cơ hội

Nhóm xây DSL không thể đồng thời dùng cùng năng lực đó cho sản phẩm khác. Đưa công việc bị trì hoãn vào quyết định.

### Xây quá rộng từ đầu

Một DSL tổng quát có nhiều construct sẽ làm tăng parser, semantics, security và compatibility. Bắt đầu từ miền nhỏ và mở rộng dựa trên nhu cầu đã chứng minh.

### Không đo việc người dùng thực sự tự phục vụ

Nếu policy owner vẫn phải nhờ kỹ sư sửa file, lợi ích chính của DSL có thể chưa đạt.

### Không có người sở hữu sau khi phát hành

DSL là một sản phẩm nội bộ. Cần owner, roadmap, hỗ trợ và ngân sách bảo trì.

### Không tính chi phí thoát khỏi lựa chọn

Policy có thể được lưu trong định dạng riêng và phụ thuộc semantics riêng. Cần export, migration và khả năng đọc lại khi thay công cụ.

## 19. Checklist trước khi phê duyệt đầu tư

- Người dùng và nhiệm vụ chính đã được xác định chưa?
- Vấn đề hiện tại có xảy ra thường xuyên và đủ tốn kém không?
- API hoặc thư viện hiện tại đã được đánh giá chưa?
- Công cụ sẵn có và extension point đã được thử chưa?
- Có yêu cầu semantics nào mà các lựa chọn hiện tại không đáp ứng?
- Có bằng chứng người dùng sẽ thực sự dùng DSL không?
- TCO đã tính discovery, tooling, security, migration và support chưa?
- Đã tính chi phí cơ hội và chi phí lock-in chưa?
- Đã có prototype và tiêu chí thành công/thất bại chưa?
- Có owner và ngân sách bảo trì nhiều năm không?
- Có kế hoạch versioning, compatibility và rollback không?
- Có giới hạn quyền và side effect không?
- Có thể export hoặc chuyển policy sang định dạng khác không?
- Có cách đo giá trị sau khi phát hành không?

## Kết luận

Tự xây DSL chỉ hợp lý khi giá trị của vocabulary chuyên miền, khả năng người dùng tự phục vụ, tính nhất quán và tốc độ thay đổi lớn hơn chi phí xây dựng cùng sở hữu nền tảng. API thường phù hợp khi người dùng là lập trình viên và nhu cầu nhỏ; công cụ sẵn có phù hợp khi semantics và quy trình đã được hỗ trợ; mở rộng là lựa chọn trung gian khi nền tảng còn thiếu một phần khả năng. Hãy so sánh bằng TCO nhiều năm, tính cả chi phí ẩn, chi phí không xây và chi phí cơ hội. Prototype trên tác vụ thật, đặt tiêu chí dừng và chỉ đầu tư khi có người dùng, lợi ích đo được cùng owner dài hạn. Một DSL thành công không phải là ngôn ngữ có nhiều cú pháp nhất, mà là lựa chọn giúp người dùng hoàn thành công việc với tổng chi phí và rủi ro hợp lý.
