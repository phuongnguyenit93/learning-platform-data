# Expression injection surface

Nhiều ứng dụng cho phép cấu hình công thức, điều kiện, quy tắc nghiệp vụ, biểu thức lọc hoặc nội dung template để thay đổi hành vi mà không cần phát hành mã mới. Các tính năng này thường dùng một expression language hoặc engine để phân tích và tính toán biểu thức. Nếu dữ liệu do người dùng hoặc tenant kiểm soát được đưa thẳng vào engine với quyền quá rộng, một biểu thức được dự định chỉ để tính toán có thể truy cập thuộc tính nhạy cảm, gọi phương thức ngoài dự kiến, thay đổi luồng xử lý hoặc thực hiện hành động vượt quá mục đích ban đầu.

**Expression injection** xảy ra khi dữ liệu không tin cậy được xử lý như một phần của biểu thức có thể thực thi, hoặc được ghép vào biểu thức mà không có ranh giới an toàn giữa dữ liệu và cú pháp. Tùy engine và ngữ cảnh, tác động có thể gồm đọc dữ liệu ngoài phạm vi, vượt qua điều kiện nghiệp vụ, gọi chức năng không được phép, truy cập tài nguyên hệ thống hoặc thực thi mã.

**Expression injection surface** là tập hợp các điểm tiếp nhận, lưu trữ, biên dịch, đánh giá hoặc thực thi biểu thức trong ứng dụng và các dịch vụ liên quan. Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê bề mặt này giúp xác định biểu thức đến từ đâu, engine nào xử lý, context nào được cung cấp, quyền nào có thể được sử dụng và kết quả được áp dụng vào quyết định hoặc hành động nào.

## 1. Expression language là gì?

Expression language là ngôn ngữ có cú pháp để mô tả giá trị, phép tính, điều kiện, truy cập thuộc tính hoặc lời gọi trong một môi trường xác định. Engine thường phân tích biểu thức thành cấu trúc nội bộ rồi đánh giá cấu trúc đó với một context chứa dữ liệu và các đối tượng được phép truy cập.

Các ví dụ sử dụng hợp lệ:

- Công thức tính chiết khấu hoặc thuế.
- Điều kiện xác định một đơn hàng có đủ điều kiện chuyển trạng thái không.
- Quy tắc định tuyến ticket theo loại yêu cầu.
- Biểu thức lọc bản ghi trong một báo cáo.
- Chính sách quyết định một thao tác có được phép hay không.
- Biểu thức trong template để hiển thị một trường dữ liệu.
- Quy tắc workflow để chọn bước tiếp theo.

Một số engine và hệ sinh thái thường gặp:

| Engine/nhóm | Ngữ cảnh sử dụng | Điểm cần kiểm soát |
|---|---|---|
| Java Expression Language (EL) | Template, ứng dụng Java và truy cập bean/property | Bean được công khai, property resolver và method invocation |
| Spring Expression Language (SpEL) | Cấu hình, rule, annotation và logic ứng dụng Spring | Evaluation context, type access, constructor, method và bean resolver |
| OGNL | Binding, framework web và truy cập object graph | Member access, static access và đối tượng được đưa vào context |
| MVEL | Rule engine, công thức và biểu thức trong ứng dụng Java | Import, class access, method invocation và quyền của runtime |
| JEXL | Công thức, điều kiện và rule cấu hình | Permissions, namespaces, functions và context variables |
| JavaScript expression/runtime | Rule, automation hoặc logic tùy chỉnh | Global objects, built-ins, host APIs và sandbox boundary |
| Template expression | Template engine dùng biểu thức để truy cập dữ liệu hoặc điều khiển hiển thị | Template trust, object exposure và output encoding |
| Policy/rule DSL | Authorization, routing, workflow và quyết định nghiệp vụ | Ngữ nghĩa policy, quyền dữ liệu và khả năng gọi chức năng |

Không phải mọi expression language đều có cùng khả năng. Một engine có thể chỉ hỗ trợ số học và so sánh; engine khác có thể cho phép gọi phương thức, truy cập class hoặc tương tác với môi trường host. Đánh giá phải dựa trên cấu hình và API thực tế của engine, không chỉ dựa vào tên công nghệ.

## 2. Expression injection xảy ra như thế nào?

Rủi ro xuất hiện khi ứng dụng trộn dữ liệu với cú pháp biểu thức hoặc trao cho biểu thức không tin cậy một context quá rộng.

Một luồng điển hình:

1. Người dùng, tenant hoặc hệ thống khác cung cấp một công thức hay điều kiện.
2. Ứng dụng lưu hoặc chuyển tiếp giá trị đó.
3. Một thành phần phân tích hoặc đánh giá biểu thức.
4. Engine nhận context chứa dữ liệu, object, function hoặc service.
5. Kết quả được dùng để quyết định quyền, thay đổi trạng thái, truy vấn dữ liệu hoặc gọi hành động.

Nếu dữ liệu không tin cậy có thể điều khiển cú pháp và engine có khả năng vượt quá phép tính dự kiến, ranh giới giữa cấu hình và mã thực thi bị suy yếu.

### Ví dụ thiết kế không an toàn

~~~~text
condition = request.parameter("condition")
result = expressionEngine.evaluate(condition, applicationContext)
~~~~

Trong ví dụ này, request parameter trở thành biểu thức được đánh giá trực tiếp và context được truyền vào có thể chứa nhiều đối tượng của ứng dụng. Rủi ro phụ thuộc khả năng của engine và nội dung context.

### Thiết kế an toàn hơn

~~~~text
ruleId = request.parameter("rule")
rule = approvedRuleCatalog.find(ruleId)

if rule is missing or disabled:
    reject request

context = buildMinimalRuleContext(currentUser, allowedRecord)
result = restrictedRuleEngine.evaluate(rule.compiledDefinition, context)
~~~~

Ví dụ thứ hai chọn một rule đã được quản lý, tạo context tối thiểu và dùng engine giới hạn. Đây vẫn cần xác minh quyền trên rule, phiên bản, dữ liệu và kết quả trước khi thực hiện hành động.

## 3. Phân biệt expression injection với các lỗi injection khác

Các loại injection có thể cùng xuất hiện trong một luồng nhưng khác nhau ở ngôn ngữ và nơi dữ liệu được diễn giải.

| Loại lỗi | Ngữ cảnh diễn giải | Ví dụ điểm tiếp nhận |
|---|---|---|
| SQL injection | Cú pháp truy vấn SQL | Bộ lọc, tìm kiếm, truy vấn database |
| Command injection | Cú pháp shell hoặc lệnh hệ điều hành | Tên tệp, tham số gọi công cụ |
| Template injection | Cú pháp template được render | Nội dung template hoặc trường template |
| Expression injection | Cú pháp expression language hoặc rule engine | Công thức, điều kiện, policy, biểu thức động |
| LDAP injection | Cú pháp filter hoặc truy vấn LDAP | Tìm kiếm directory |
| XPath injection | Cú pháp XPath | Truy vấn XML |
| Deserialization issue | Cấu trúc object được giải mã | Payload serialized từ nguồn không tin cậy |

Template injection và expression injection có thể chồng lấn. Một template engine có thể dùng expression language để truy cập biến hoặc gọi phương thức. Khi đó, cần phân tích cả quyền của template engine và quyền của expression evaluator. Không nên gộp mọi lỗi template thành expression injection hoặc mặc định rằng mọi expression engine đều có khả năng thực thi lệnh hệ điều hành.

## 4. Nguồn dữ liệu có thể điều khiển biểu thức

Khi lập bản đồ attack surface, hãy tìm tất cả nguồn có thể cung cấp hoặc thay đổi biểu thức:

- Form tạo công thức, rule hoặc điều kiện trong giao diện quản trị.
- API nhận filter, formula, query expression hoặc policy definition.
- Cấu hình do tenant tự quản lý trong sản phẩm SaaS.
- Template email, báo cáo, PDF hoặc trang nội dung.
- File import chứa công thức hoặc biểu thức.
- Bản ghi trong database được tạo từ trước hoặc được đồng bộ từ hệ thống khác.
- Webhook, message queue hoặc sự kiện tích hợp.
- Cấu hình workflow và automation.
- Feature flag, biến môi trường hoặc cấu hình triển khai.
- Biểu thức được tạo bởi một dịch vụ khác rồi chuyển sang engine nội bộ.

Không chỉ dữ liệu gửi trực tiếp trong request mới là nguồn không tin cậy. Một biểu thức đã lưu trong database vẫn có thể không đáng tin nếu người tạo không có quyền định nghĩa logic thực thi hoặc nếu dữ liệu được nhập từ đối tác mà chưa qua kiểm duyệt.

### Đánh giá mức tin cậy

| Nguồn | Câu hỏi cần xác minh |
|---|---|
| Mã nguồn do nhóm phát triển kiểm soát | Có được review, kiểm thử và phát hành theo quy trình không? |
| Cấu hình do quản trị viên nội bộ tạo | Vai trò nào được phép sửa và có phê duyệt không? |
| Cấu hình do tenant tạo | Có cách ly tenant và giới hạn engine không? |
| Nội dung do người dùng cuối nhập | Có được xem là dữ liệu thuần hay bị đánh giá như biểu thức? |
| Dữ liệu từ đối tác | Nguồn gửi có được xác thực, schema và phiên bản có được kiểm tra không? |
| Dữ liệu nhập từ tệp | Có được kiểm tra, phê duyệt và gắn nguồn gốc không? |

Trust level cần được ghi rõ. Không nên nâng mức tin cậy của một biểu thức chỉ vì nó đã được lưu vào database hoặc được một dịch vụ nội bộ chuyển tiếp.

## 5. Sink và engine cần kiểm kê

Sink là nơi dữ liệu được phân tích hoặc đánh giá như biểu thức. Các điểm thường gặp:

- API evaluate hoặc compile của expression engine.
- Template renderer và template compiler.
- Rule engine dùng để quyết định nghiệp vụ.
- Authorization policy engine.
- Workflow/automation engine.
- Công cụ tạo báo cáo hoặc truy vấn động.
- Bộ lọc dữ liệu cho dashboard.
- Hệ thống định tuyến, phân loại hoặc phân công ticket.
- Script adapter hoặc runtime cho plugin.
- Dịch vụ chuyển đổi công thức thành truy vấn hoặc hành động.

Với mỗi sink, ghi nhận:

- Tên engine, phiên bản và cấu hình.
- Cú pháp được hỗ trợ và khả năng thực thi.
- Nguồn biểu thức và quy trình phê duyệt.
- Context variables và object được cung cấp.
- Function, namespace, bean hoặc host API được mở.
- Quyền của process/runtime đang đánh giá.
- Dữ liệu có thể đọc hoặc thay đổi.
- Timeout, memory, recursion và giới hạn số lần đánh giá.
- Cách lưu kết quả, log, cache và xử lý lỗi.

Một engine có thể được dùng ở nhiều tính năng với context khác nhau. Vì vậy, không nên chỉ kiểm kê một lần ở cấp thư viện; cần liên kết từng cách sử dụng với endpoint, service và quyền thực tế.

## 6. Context và object exposure

Nhiều expression engine đánh giá biểu thức trong một context chứa biến, object, function hoặc dịch vụ. Context quyết định biểu thức có thể quan sát và tác động tới phần nào của ứng dụng.

Ví dụ context quá rộng có thể chứa:

- Application container hoặc dependency injection container.
- Service có quyền ghi database.
- User object chứa thông tin xác thực hoặc thuộc tính nội bộ.
- Request/response object.
- File, network hoặc process utility.
- Class loader, reflection API hoặc object có thể truy cập class.
- Bean quản trị hoặc service có quyền rộng.

Nếu biểu thức chỉ cần tính giá trị giảm giá từ số tiền và nhóm khách hàng, không có lý do để đưa toàn bộ application context vào engine.

### Context tối thiểu

Thiết kế context theo allowlist:

- Chỉ đưa primitive, immutable value hoặc DTO chỉ đọc.
- Chỉ cung cấp thuộc tính nghiệp vụ cần thiết.
- Không đưa request, response, session, application context hoặc service quản trị vào rule context.
- Không công khai reflection, class loading, file, network hoặc process APIs.
- Không cho biểu thức sửa object gốc hoặc gọi setter.
- Phân tách context theo tenant và theo từng operation.
- Giới hạn thời gian sống của context; không tái sử dụng dữ liệu nhạy cảm giữa các request.

Một context tối thiểu làm giảm cả khả năng đọc dữ liệu ngoài ý muốn và khả năng thay đổi trạng thái. Tuy nhiên, vẫn cần kiểm tra quyền trên từng record và tenant trước khi đưa dữ liệu vào context.

## 7. Truy cập thuộc tính, method và class

Khả năng truy cập property có vẻ vô hại nhưng có thể mở rộng thành đường đi tới object khác. Nếu engine hỗ trợ method invocation, static method, constructor, reflection hoặc class resolution, biểu thức có thể có quyền lớn hơn nhu cầu.

Các khả năng cần kiểm tra:

- Truy cập field/property công khai hoặc kế thừa.
- Gọi getter có side effect hoặc trả về object nhạy cảm.
- Gọi method làm thay đổi dữ liệu.
- Truy cập static member hoặc class.
- Tạo object mới bằng constructor.
- Truy cập bean, namespace hoặc function được đăng ký.
- Duyệt object graph qua nhiều quan hệ.
- Sử dụng reflection hoặc class loader.

Biện pháp:

- Tắt method invocation nếu use case chỉ cần phép tính và so sánh.
- Chỉ công khai getter trên DTO đã thiết kế cho biểu thức.
- Không đưa bean/service tùy ý vào context.
- Giới hạn class, constructor, namespace và function bằng allowlist.
- Tắt reflection, class loading và truy cập static nếu engine cho phép.
- Dùng property accessor hoặc resolver tùy chỉnh để chỉ cho phép các trường đã duyệt.
- Kiểm tra side effect và bảo đảm rule không thể gọi hành động thay đổi trạng thái ngoài mục đích.

Không nên cố tạo một blacklist dài các tên method nguy hiểm. API mới hoặc method được kế thừa có thể mở ra đường truy cập chưa được liệt kê. Allowlist các thao tác và kiểu dữ liệu được phép thường dễ kiểm soát hơn.

## 8. Thiết kế DSL và rule an toàn

Nếu người dùng cần cấu hình logic, hãy cân nhắc một DSL có phạm vi nhỏ thay vì cho phép nhập biểu thức của ngôn ngữ lập trình tổng quát.

Một DSL có thể chỉ hỗ trợ:

- Giá trị số, chuỗi, boolean và ngày tháng.
- Phép toán số học giới hạn.
- So sánh bằng, khác, lớn hơn và nhỏ hơn.
- Toán tử logic AND, OR và NOT.
- Truy cập các trường được khai báo rõ.
- Hàm thuần đã được đăng ký, không có side effect.
- Nhóm điều kiện có giới hạn độ sâu.

Ví dụ rule JSON khai báo điều kiện giảm giá:

~~~~json
{
  "ruleId": "discount-standard",
  "version": 3,
  "when": {
    "all": [
      { "field": "customerTier", "operator": "equals", "value": "gold" },
      { "field": "orderTotal", "operator": "greaterThanOrEqual", "value": 100 }
    ]
  },
  "then": {
    "action": "applyDiscount",
    "discountPercent": 5
  }
}
~~~~

Trong mô hình này, người dùng chọn field, operator và action từ danh sách cho phép. Server kiểm tra schema, kiểu dữ liệu, quyền tạo rule và mức giảm giá tối đa trước khi lưu. Action được ánh xạ tới handler cố định phía server; rule không thể tự gọi method hoặc truy cập hệ thống.

### Kiểm tra AST

Nếu vẫn cần expression language, có thể parse thành Abstract Syntax Tree (AST) rồi kiểm tra trước khi đánh giá:

1. Chỉ cho phép các node cần thiết như literal, identifier đã khai báo, toán tử và function đã duyệt.
2. Từ chối node truy cập class, constructor, reflection, assignment hoặc method invocation ngoài allowlist.
3. Kiểm tra kiểu dữ liệu và chuyển đổi kiểu rõ ràng.
4. Giới hạn số node, độ sâu và kích thước biểu thức.
5. Biên dịch thành dạng bất biến đã được phê duyệt.
6. Đánh giá trong context tối thiểu và runtime có giới hạn.

AST validation phải dựa trên parser chính thức của engine và phiên bản được hỗ trợ. Không kiểm tra cú pháp bằng regex rồi cho rằng đã loại bỏ mọi biểu thức nguy hiểm.

## 9. Sandbox và cô lập runtime

Sandbox là lớp hạn chế khả năng của biểu thức trong lúc đánh giá. Mục tiêu là bảo đảm lỗi trong rule hoặc giới hạn của engine không cho phép truy cập tài nguyên ngoài phạm vi.

Các lớp kiểm soát:

- Evaluation context chỉ chứa dữ liệu được phép.
- Property resolver và method resolver giới hạn theo allowlist.
- Không cung cấp class resolver, constructor, reflection hoặc host object nếu không cần.
- Không đăng ký function có side effect hoặc quyền rộng.
- Chạy với identity riêng và quyền hệ điều hành tối thiểu.
- Giới hạn CPU, memory, thời gian, số bước và recursion.
- Hạn chế filesystem, network và process access ở tầng runtime/container.
- Tách worker xử lý rule khỏi ứng dụng chính nếu mức rủi ro yêu cầu.
- Dùng engine/phiên bản được hỗ trợ và cập nhật bản vá.
- Dừng hoặc cô lập evaluation vượt giới hạn.

Không nên xem sandbox của một thư viện là ranh giới bảo mật duy nhất. Khả năng sandbox có thể thay đổi theo phiên bản, cấu hình hoặc API được mở. Với biểu thức do tenant không tin cậy cung cấp, cần đánh giá khả năng cô lập process/container và giới hạn tài nguyên ở cấp hệ điều hành hoặc nền tảng.

## 10. Biên dịch, cache và vòng đời biểu thức

Nhiều engine có thể parse hoặc compile biểu thức rồi cache để tái sử dụng. Điều này giúp hiệu năng nhưng cần kiểm soát nguồn gốc và phiên bản.

Các câu hỏi:

- Biểu thức được compile khi tạo, khi lưu hay mỗi lần request?
- Ai có quyền tạo và sửa biểu thức đã compile?
- Cache key có bao gồm tenant, phiên bản rule và cấu hình engine không?
- Rule đã bị thu hồi có thể tiếp tục được thực thi từ cache không?
- Thay đổi context hoặc schema có làm biểu thức cũ sai ngữ nghĩa không?
- Có thể phân biệt phiên bản đã phê duyệt với bản nháp không?
- Có audit trail cho người sửa, người duyệt và thời điểm phát hành không?

Nên gắn ID, version, owner, trạng thái và hash nội dung cho rule đã phê duyệt. Khi thay đổi rule, tạo phiên bản mới, review và phát hành theo quy trình; không ghi đè âm thầm biểu thức đang chạy.

Cache phải cách ly tenant và scope. Không dùng cùng cache entry cho biểu thức của tenant khác nếu context, function hoặc quyền có thể khác nhau. Khi thu hồi rule, cần vô hiệu hóa cache và các bản biên dịch đang được worker giữ.

## 11. Expression injection trong authorization và policy engine

Biểu thức có thể được dùng để quyết định ai được phép thực hiện hành động. Đây là trường hợp có tác động trực tiếp tới kiểm soát truy cập.

Ví dụ, một policy engine có thể nhận điều kiện dựa trên role, tenant, resource owner và trạng thái workflow. Nếu người có quyền chỉnh sửa policy có thể thay đổi điều kiện, họ có thể vô tình hoặc cố ý mở quyền truy cập rộng hơn dự định.

Các nguyên tắc:

- Tách người tạo policy, người review và người phê duyệt khi tác động cao.
- Không để policy tự cấp quyền chỉnh sửa chính policy đó nếu không có kiểm soát độc lập.
- Dùng deny-by-default khi không có rule phù hợp hoặc evaluation thất bại.
- Không bỏ qua kiểm tra authorization khi engine lỗi, timeout hoặc trả kết quả không xác định.
- Kiểm tra tenant, resource owner và scope từ context được server xác minh.
- Ghi phiên bản policy và quyết định cho audit.
- Có kiểm thử regression cho quyền trước khi phát hành policy.
- Hỗ trợ rollback về phiên bản đã biết là an toàn.

Với authorization, kết quả lỗi hoặc không xác định không nên được hiểu thành allow. Hành vi khi engine không khả dụng phải được xác định rõ theo mức độ rủi ro của thao tác.

## 12. Biểu thức trong template và nội dung động

Template engine thường hỗ trợ placeholder, điều kiện, vòng lặp và expression để truy cập dữ liệu. Nếu người dùng có thể sửa template hoặc nội dung template được tạo từ dữ liệu không tin cậy, cần phân biệt rõ template đáng tin với giá trị dữ liệu.

Biện pháp:

- Không render template do người dùng cuối cung cấp bằng engine có quyền truy cập ứng dụng đầy đủ.
- Dùng template được quản lý, review và version hóa.
- Đưa dữ liệu qua biến riêng thay vì nối dữ liệu vào chuỗi template.
- Dùng auto-escaping và output encoding phù hợp với HTML, attribute, URL, JavaScript hoặc CSS context.
- Không tắt escaping chỉ để làm nội dung hiển thị thuận tiện.
- Chỉ cung cấp các biến/DTO cần thiết cho template.
- Tắt method invocation và host APIs nếu không cần.
- Tách rendering worker và giới hạn tài nguyên khi xử lý template không hoàn toàn tin cậy.

Output encoding ngăn dữ liệu hiển thị trở thành cú pháp ở ngữ cảnh đầu ra, nhưng không ngăn một expression engine đánh giá chính chuỗi đó như biểu thức trước khi render. Cần bảo vệ cả bước evaluation và bước xuất kết quả.

## 13. Giới hạn tài nguyên và biểu thức gây quá tải

Một biểu thức không cần thực thi mã hệ thống vẫn có thể gây cạn tài nguyên. Ví dụ, biểu thức có thể tạo phép tính lặp, duyệt collection lớn, gọi function tốn kém, tạo cấu trúc lồng sâu hoặc kích hoạt regex có thời gian xử lý tăng mạnh.

Các giới hạn cần cân nhắc:

- Kích thước chuỗi biểu thức và số node AST.
- Độ sâu ngoặc, nhóm điều kiện và object traversal.
- Số lần gọi function hoặc số bước evaluation.
- Thời gian CPU và wall-clock timeout.
- Bộ nhớ, số object và kích thước kết quả.
- Số phần tử collection được duyệt.
- Độ phức tạp và thời gian của regex.
- Số rule được đánh giá trên một request.
- Số evaluation đồng thời theo user/tenant.
- Hàng đợi và giới hạn worker.

Không chỉ dựa vào timeout của HTTP request. Một evaluation có thể tiếp tục chạy trong worker sau khi client ngắt kết nối. Cần cơ chế cancellation, giới hạn thời gian ở runtime và thu hồi tài nguyên khi task bị hủy.

## 14. Lỗi, logging và dữ liệu nhạy cảm

Lỗi parse hoặc evaluation có thể chứa tên class, property, method, đường dẫn hoặc cấu trúc nội bộ. Không trả stack trace hoặc thông tin chi tiết của runtime cho client.

Log nên ghi:

- Rule ID và version.
- Engine và phiên bản.
- Caller, tenant và endpoint.
- Thời gian bắt đầu/kết thúc và resource usage.
- Kết quả allow/deny hoặc success/failure ở mức cần thiết.
- Loại lỗi parse, validation, timeout hoặc sandbox violation.
- Approval/change ID và correlation ID.

Không ghi toàn bộ biểu thức nếu nó có thể chứa dữ liệu cá nhân, secret hoặc logic nghiệp vụ nhạy cảm. Có thể ghi hash, ID và phần thông tin đã được lọc để truy vết. Log cần được bảo vệ khỏi sửa/xóa và chỉ cấp quyền cho nhóm có nhu cầu.

Không nên trả lỗi chi tiết như “không tìm thấy class nội bộ X” hoặc “method Y không được phép” cho người dùng cuối nếu điều đó giúp khám phá cấu trúc ứng dụng. Trả thông báo chung và dùng correlation ID để đội vận hành tra cứu.

## 15. Kiểm kê expression injection surface

Một bản ghi inventory nên nối được nguồn dữ liệu, engine, context, quyền và hành động downstream.

| Trường | Nội dung cần ghi |
|---|---|
| Surface ID | Mã định danh ổn định |
| Application/service | Dịch vụ sở hữu |
| Entry point | Endpoint, form, import, template editor hoặc configuration API |
| Expression purpose | Công thức, rule, filter, template hay policy |
| Source/trust level | Người dùng, tenant, admin, partner hoặc mã được review |
| Engine/version | Tên engine, phiên bản và cấu hình |
| Parser/evaluator | Thành phần compile và evaluate |
| Context | Biến, DTO, object, function và namespace được cung cấp |
| Capabilities | Property, method, class, file, network hoặc host API được mở |
| Runtime identity | Danh tính và quyền của process/worker |
| Downstream effect | Quyết định, truy vấn, cập nhật hoặc hành động được điều khiển |
| Limits | Timeout, memory, AST size, recursion và concurrency |
| Approval/lifecycle | Owner, reviewer, version, trạng thái và thời hạn |
| Logging/monitoring | Audit event, metric và cảnh báo |
| Evidence | Cấu hình, test, nguồn và thời điểm xác minh |

### Nguồn khám phá

- API specification và route configuration.
- Mã nguồn gọi các hàm evaluate, compile, parse hoặc render.
- Cấu hình expression engine và dependency injection.
- Template catalog, workflow definition và rule repository.
- Cấu hình tenant và giao diện quản trị.
- Log evaluation, audit trail và danh sách function đã đăng ký.
- IAM/runtime identity của worker.
- Build manifest và dependency inventory.

Khi tìm trong mã nguồn, tập trung vào nơi dữ liệu đi vào parser/evaluator và nơi kết quả điều khiển hành động. Chỉ tìm tên thư viện không đủ vì một dependency có thể được dùng an toàn ở chỗ này và không an toàn ở chỗ khác.

## 16. Quy trình rà soát có kiểm soát

Chỉ đánh giá hệ thống, tenant, rule và môi trường nằm trong phạm vi được phê duyệt. Ưu tiên kiểm tra cấu hình, unit test và staging; không đưa biểu thức có tác động vào production hoặc môi trường của bên thứ ba ngoài phạm vi.

Các bước:

1. Liệt kê entry point nhận hoặc sửa biểu thức.
2. Xác định engine, phiên bản, cấu hình và khả năng được bật.
3. Theo dõi nguồn dữ liệu tới parser/evaluator và các sink downstream.
4. Xem context variables, object, bean, function, namespace và resolver.
5. Xác minh biểu thức có thể truy cập class, method, reflection hoặc tài nguyên hệ thống không.
6. Kiểm tra authorization trên rule, tenant, record và hành động được kích hoạt.
7. Kiểm tra AST validation, type checking, allowlist và sandbox policy.
8. Xác minh timeout, memory, recursion, collection size và concurrency limits.
9. Kiểm tra cache, versioning, approval, rollback và thu hồi rule.
10. Đối chiếu log, alert và hành vi khi evaluation lỗi hoặc timeout.
11. Ghi bằng chứng, giới hạn và owner cho từng phát hiện.

### Kiểm tra an toàn

- Biểu thức hợp lệ trong DSL được phép cho kết quả như mong đợi.
- Identifier hoặc field ngoài allowlist bị từ chối.
- Method, class, namespace hoặc function không được phép không thể truy cập.
- Tenant không thể đọc dữ liệu hoặc rule của tenant khác.
- Rule không thể thay đổi dữ liệu gốc nếu chỉ được cấp quyền tính toán.
- Biểu thức vượt giới hạn kích thước, độ sâu hoặc thời gian bị dừng.
- Evaluation lỗi không biến thành quyết định allow.
- Rule đã bị thu hồi không còn được lấy từ cache hoặc worker.
- Template output được encode đúng context.
- Log không tiết lộ biểu thức nhạy cảm, stack trace hoặc secret.

Không cần thử gọi API hệ điều hành hoặc truy cập tài nguyên thật để xác minh sandbox. Có thể kiểm tra cấu hình resolver, unit test với object giả lập và test harness cô lập để xác nhận khả năng bị chặn.

## 17. Lỗi thiết kế thường gặp và biện pháp giảm thiểu

| Tình huống | Rủi ro | Biện pháp |
|---|---|---|
| Đánh giá trực tiếp expression từ request | Caller điều khiển cú pháp được thực thi | Dùng DSL, rule catalog hoặc validation AST |
| Truyền toàn bộ application context | Biểu thức có thể tiếp cận service và dữ liệu rộng | Context tối thiểu, DTO chỉ đọc |
| Cho phép method/class access không giới hạn | Có thể gọi chức năng ngoài mục đích | Allowlist property, function và class |
| Tenant tự sửa authorization policy không review | Có thể mở quyền truy cập vượt phạm vi | Approval, separation of duties và regression test |
| Dùng blacklist method | Bỏ sót API mới hoặc đường truy cập kế thừa | Allowlist capabilities và kiểm soát AST |
| Template không tin cậy chạy với host APIs | Có thể truy cập dữ liệu hoặc chức năng ứng dụng | Template tin cậy, sandbox và context hẹp |
| Không có timeout hoặc giới hạn recursion | Biểu thức gây cạn tài nguyên | CPU/memory/time limits và cancellation |
| Cache rule dùng chung giữa tenant | Rule hoặc context bị trộn lẫn | Cache key theo tenant, rule version và scope |
| Evaluation lỗi được hiểu là allow | Bỏ qua kiểm soát truy cập | Deny-by-default và xử lý lỗi rõ |
| Rule sửa không có audit trail | Khó truy nguyên thay đổi và rollback | Version, owner, reviewer và immutable audit |
| Lưu biểu thức như cấu hình đáng tin | Dữ liệu nhập từ nguồn khác được thực thi | Gắn provenance và trust level |
| Chỉ kiểm tra input bằng regex | Parser có thể diễn giải cú pháp khác dự kiến | Parser chính thức, AST validation và type checking |

## 18. Ưu tiên rủi ro

Mức độ ưu tiên phụ thuộc vào ai có thể sửa biểu thức, khả năng của engine, context và quyền runtime, cũng như tác động của kết quả.

| Tình huống | Nhận định | Hướng ưu tiên |
|---|---|---|
| Người dùng cuối nhập công thức số học với context chỉ có số | Rủi ro thấp hơn nếu engine thật sự giới hạn phép toán | Xác minh DSL, type checking và resource limits |
| Tenant quản trị rule với object chứa thông tin người dùng khác | Có nguy cơ đọc chéo tenant hoặc dữ liệu nhạy cảm | Tách context, kiểm tra object authorization và sandbox |
| Rule engine có thể gọi service ghi database | Biểu thức có thể tạo side effect ngoài mục đích | Tách evaluation khỏi action handler và giới hạn function |
| Policy engine điều khiển authorization | Sai rule có thể cấp quyền vượt mức | Review độc lập, deny-by-default, regression test và rollback |
| Template do người dùng cung cấp chạy với quyền ứng dụng | Có nguy cơ truy cập object hoặc chức năng host | Tách template trust, sandbox và render worker |
| Engine không có timeout hoặc giới hạn AST | Có thể cạn CPU/memory | Giới hạn runtime và concurrency |
| Rule cache không cách ly tenant/version | Có thể dùng nhầm rule hoặc context | Cache key theo tenant, version và policy scope |

Một biểu thức có thể chỉ trả về boolean nhưng vẫn có tác động lớn nếu boolean đó điều khiển quyền, thanh toán hoặc triển khai. Cần đánh giá downstream effect chứ không chỉ xem giá trị trả về.

## 19. Quản lý thay đổi và vòng đời rule

Rule và biểu thức là một dạng cấu hình có khả năng điều khiển hành vi. Chúng cần quy trình quản lý tương tự thay đổi mã ở những trường hợp có tác động cao.

Vòng đời đề xuất:

| Giai đoạn | Việc cần làm |
|---|---|
| Tạo | Chọn DSL/engine, khai báo mục đích, owner và phạm vi |
| Kiểm tra | Parse, type check, AST allowlist và resource limit |
| Review | Xem logic, quyền dữ liệu, side effect và tác động downstream |
| Phê duyệt | Người có thẩm quyền xác nhận; tách người tạo và người duyệt khi cần |
| Phát hành | Gắn version, trạng thái và cấu hình runtime |
| Giám sát | Theo dõi evaluation, lỗi, timeout và thay đổi kết quả |
| Điều chỉnh | Tạo version mới và kiểm tra regression |
| Thu hồi | Disable rule, purge cache và dừng worker dùng version cũ |

Không cho phép sửa trực tiếp rule production mà không có audit trail. Với policy authorization, rule tài chính hoặc automation có thể thay đổi trạng thái quan trọng, cần phê duyệt độc lập và phương án rollback đã thử.

## 20. Ví dụ áp dụng: rule tính chiết khấu theo tenant

Một nền tảng bán hàng cho phép mỗi tenant định nghĩa điều kiện khuyến mãi. Ban đầu, hệ thống nhận một chuỗi expression từ API quản trị và đánh giá bằng engine có context chứa toàn bộ application services.

Khi lập inventory, nhóm xác định:

| Thành phần | Hiện trạng | Kiểm soát được thiết kế |
|---|---|---|
| Entry point | API quản trị khuyến mãi | Chỉ role được cấp quyền tạo rule |
| Source | Biểu thức do tenant nhập | DSL có schema và version |
| Engine | Expression evaluator | Chỉ phép so sánh và toán tử số học cần thiết |
| Context | Application context rộng | DTO chỉ đọc gồm tier, order total và currency |
| Action | Kết quả có thể gọi handler khuyến mãi | Map tới action cố định, kiểm tra mức giảm tối đa |
| Runtime | Worker dùng identity ứng dụng | Identity riêng, quyền chỉ đọc dữ liệu cần thiết |
| Limits | Chưa có giới hạn độ sâu | Giới hạn AST, timeout và concurrency |
| Governance | Rule sửa trực tiếp | Draft, review, approve và publish theo version |

Nhóm thay biểu thức tự do bằng cấu trúc rule có field/operator/value. Server kiểm tra field nằm trong allowlist, kiểu dữ liệu đúng và mức giảm giá nằm trong chính sách. Engine chỉ đánh giá trên DTO đã chuẩn bị; handler thực hiện hành động sau khi kiểm tra quyền và trạng thái đơn hàng.

Kiểm thử trong staging dùng hai tenant và dữ liệu giả lập. Nhóm xác minh tenant A không thể đọc dữ liệu hoặc rule của tenant B, field ngoài allowlist bị từ chối, rule vượt giới hạn bị dừng và lỗi evaluation không tạo khuyến mãi. Khi rule được cập nhật, cache cũ được vô hiệu hóa và audit ghi lại người tạo, reviewer, version và thời điểm phát hành.

Ví dụ cho thấy kiểm soát cần bao phủ cả biểu thức, context, runtime và hành động được kích hoạt. Chỉ lọc ký tự đầu vào sẽ không đủ nếu engine vẫn được cấp quyền rộng.

## 21. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số expression entry point và engine theo service.
- Tỷ lệ engine có owner, phiên bản được hỗ trợ và cấu hình đã review.
- Tỷ lệ rule có provenance, version và người phê duyệt.
- Số lần evaluation bị từ chối do AST, type hoặc allowlist.
- Số timeout, memory limit và sandbox violation.
- Số rule có quyền hoặc context vượt chuẩn.
- Số policy authorization thay đổi và rollback.
- Tỷ lệ rule hết hạn hoặc không còn owner.
- Thời gian thu hồi rule tới khi cache và worker không còn sử dụng.
- Số lỗi evaluation được xử lý theo deny-by-default.

Định nghĩa mẫu số và phạm vi rõ ràng. Không dùng số lượng rule bị từ chối làm chỉ số thành công duy nhất; tỷ lệ cao có thể do tấn công, nhưng cũng có thể do DSL khó dùng hoặc cấu hình sai.

## 22. Danh sách tự kiểm tra

Trước khi coi expression injection surface đã được quản lý, hãy kiểm tra:

1. Đã liệt kê mọi nơi nhận, lưu, compile hoặc evaluate biểu thức chưa?
2. Mỗi nguồn có trust level, owner và quy trình phê duyệt rõ ràng không?
3. Engine, phiên bản, parser và khả năng thực thi đã được xác định chưa?
4. Context chỉ chứa dữ liệu và object tối thiểu cần thiết không?
5. Method, class, reflection, constructor, namespace và host API có bị giới hạn không?
6. Có DSL hoặc AST allowlist thay cho expression tổng quát khi phù hợp không?
7. Type checking và validation được thực hiện bằng parser chính thức không?
8. Runtime có timeout, memory, recursion, AST size và concurrency limits không?
9. Worker có identity, filesystem và network permission tối thiểu không?
10. Rule authorization có review độc lập, deny-by-default và rollback không?
11. Cache có cách ly tenant, rule version và policy scope không?
12. Template có trust boundary, context hẹp và output encoding đúng không?
13. Log có đủ audit nhưng không lộ biểu thức, dữ liệu hoặc secret nhạy cảm không?
14. Kiểm thử có phạm vi, dữ liệu giả lập và bằng chứng phù hợp không?
15. Thay đổi, thu hồi và hết hạn rule có được đồng bộ tới cache và worker không?

Nếu chưa thể trả lời, hãy ghi rõ nguồn biểu thức, engine, context, runtime identity, hành động downstream và người chịu trách nhiệm. Một expression injection inventory hữu ích phải cho biết ai có thể cung cấp logic, logic được đánh giá với quyền nào, dữ liệu nào có thể bị truy cập và cách hệ thống ngăn một biểu thức vượt quá mục đích đã được phê duyệt.
