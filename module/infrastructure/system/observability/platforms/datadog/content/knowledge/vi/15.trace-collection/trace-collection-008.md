# Chuẩn hóa tên resource và tránh URL có cardinality cao

Một API đọc đơn hàng nhận các request `/orders/100001`, `/orders/100002` và `/orders/100003`. Nếu mỗi path trở thành một resource riêng, danh sách công việc trong APM sẽ tăng theo số đơn hàng. Người vận hành muốn biết thao tác đọc đơn chậm ở đâu, nhưng dữ liệu lại bị chia thành rất nhiều nhóm ít mẫu.

Chuẩn hóa resource giữ tên của **loại công việc** thay vì danh tính của từng lần thực hiện. Với HTTP server, route template cùng phương thức thường là một nguồn ngữ nghĩa phù hợp khi framework và tracer hỗ trợ. Ví dụ: `GET /orders/{order_id}`.

Bài học tập trung vào cách chọn, triển khai và kiểm chứng quy tắc. Tên mặc định, khả năng lấy route cùng cơ chế ghi đè resource phụ thuộc ngôn ngữ, framework và phiên bản tracer Datadog; không có một biến cấu hình dùng chung cho mọi ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt resource name, raw URL, operation và trace ID.
- Giải thích ảnh hưởng của ID cùng query string tới cardinality.
- Chọn route template mà không gom mất những thao tác khác nghĩa.
- Xử lý request chưa khớp route, 404 và những API có một endpoint chung.
- Đặt quy tắc ở đúng nơi biết ngữ nghĩa route và kiểm tra thứ tự cập nhật span.
- Đánh giá riêng resource của HTTP server cùng HTTP client.
- Kiểm chứng số nhóm, số request, thuộc tính nhạy cảm và downstream sau thay đổi.

Bạn nên biết một service có nhiều resource và một request có nhiều span. Bài không yêu cầu thay resource trên một dịch vụ production.

## 2. Resource mô tả công việc, không nhận diện request riêng

Một span HTTP có thể được mô tả theo các chiều:

```text
service:   order-api
operation: thao tác HTTP server theo instrumentation
resource:  GET /orders/{order_id}
env:       production
version:   2.4.0
```

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Service | Thành phần nào thực hiện? | `order-api` |
| Operation | Loại span nào đang được đo? | HTTP server theo tên integration |
| Resource | Công việc logic cụ thể nào? | `GET /orders/{order_id}` |
| Trace ID | Lần thực thi nào? | ID của một trace |
| Raw URL hoặc path | Địa chỉ request thực tế là gì? | `/orders/100001` cùng các thành phần liên quan |

Operation và resource có thể được instrumentation đặt theo quy ước riêng. Không cần ép mọi framework có cùng operation name để hiểu sự khác biệt này.

Resource không phải nơi chứa mã giao dịch hoặc trace ID để tìm từng request. Chi tiết riêng, nếu cần và được phép, nên nằm trong những thuộc tính logs hoặc traces phù hợp với chính sách dữ liệu.

## 3. Cardinality tăng như thế nào khi dùng URL thực?

Cardinality ở đây là số giá trị resource khác nhau trong một phạm vi, chẳng hạn một service, môi trường, operation và khoảng thời gian xác định.

Ví dụ giả định có 100.000 request:

| Nhóm công việc | Request | Resource nếu lấy path thực |
| --- | --- | --- |
| Đọc 80.000 đơn hàng khác nhau, mỗi đơn một lần | 80.000 | 80.000 tên khác nhau |
| Tạo đơn tại `POST /orders` | 10.000 | 1 tên |
| Đọc danh sách sản phẩm tại `GET /products` | 10.000 | 1 tên |

Theo các giả định đã cho, có 80.002 resource. Nếu chuẩn hóa đúng ba loại công việc, danh mục có thể còn ba tên ổn định.

Số request vẫn là 100.000. Giảm số tên resource không đồng nghĩa giảm số lần nghiệp vụ đã xảy ra hoặc tự loại những spans đó.

### Query string có thể làm số nhóm tăng thêm

Nếu resource chứa URL đầy đủ:

```text
GET /search?q=phone&page=1
GET /search?q=tablet&page=1
GET /search?q=phone&page=2
```

Danh mục có thể tăng theo từ tìm kiếm, trang và những tham số khác. Một request ID hoặc timestamp trong query có thể tạo giá trị mới gần như mỗi lần gọi.

Không nhân máy móc mọi số giá trị để gọi đó là cardinality thực tế. Cần đếm những tổ hợp đã xuất hiện và giữ rõ phạm vi đo.

## 4. Tác động không chỉ là một danh sách dài

Resource quá chi tiết có thể gây:

- Nhiều nhóm ít mẫu, khó đọc độ trễ hoặc tỷ lệ lỗi.
- Khó chọn công việc quan trọng trong APM.
- Query, dashboard và monitor phải xử lý nhiều giá trị động.
- Dễ gắn nhầm mỗi entity nghiệp vụ thành một loại endpoint.
- Nguy cơ dữ liệu nhạy cảm nằm trong tên được dùng rộng.
- Tăng mức sử dụng khi các chiều đó tham gia những dữ liệu hoặc metrics tương ứng.

Không suy cardinality resource thành hóa đơn bằng một công thức chung. Tác động cụ thể phụ thuộc sản phẩm APM, các metrics được tạo, cấu hình và điều khoản sử dụng.

### Độ tin cậy của phân tích có thể giảm

Một resource có một request sẽ có tỷ lệ lỗi 0% hoặc 100% trong tập đó. Nếu người trực cần sức khỏe của thao tác đọc đơn hàng, hàng chục nghìn nhóm riêng không cung cấp góc nhìn mong muốn.

Chuẩn hóa tạo tập quan sát có ý nghĩa hơn, nhưng vẫn cần xem lưu lượng, thời gian và độ bao phủ. Một tên đẹp không tự bảo đảm dữ liệu đầy đủ.

## 5. Ưu tiên route template từ framework

Framework routing thường biết một URL đã khớp mẫu nào. Đây thường là nguồn tốt hơn việc đoán ID từ chuỗi path.

| Request thực | Route template logic | Resource minh họa |
| --- | --- | --- |
| `GET /orders/100001` | `/orders/{order_id}` | `GET /orders/{order_id}` |
| `GET /orders/913002` | Cùng mẫu trên | Cùng resource |
| `POST /orders` | `/orders` | `POST /orders` |
| `GET /products/sku-blue-12` | `/products/{sku}` | `GET /products/{sku}` |
| `GET /orders/100001/items/7` | `/orders/{order_id}/items/{item_id}` | `GET /orders/{order_id}/items/{item_id}` |

Cú pháp `{...}` chỉ minh họa template. Framework có thể dùng `:id`, pattern hoặc biểu diễn khác; mục tiêu là tên ổn định cùng ngữ nghĩa.

### Giữ phương thức nếu nó phân biệt công việc

`GET /orders` và `POST /orders` có thể dùng cùng path nhưng thực hiện hai việc khác nhau. Nếu gom thành `/orders` mà bỏ mọi ngữ cảnh phương thức cần thiết, bạn có thể làm lẫn đọc và ghi.

Kiểm tra quy tắc mặc định cùng cách UI phân biệt method/resource của integration. Không thêm method hai lần nếu instrumentation đã biểu diễn đủ và hợp đồng không yêu cầu đổi.

## 6. Route có thể chỉ được biết sau khi request bắt đầu

Ở thời điểm middleware đầu tiên nhận request, framework có thể chưa chọn handler. Tracer có thể bắt đầu span với tên tạm rồi cập nhật resource khi route đã được xác định theo integration.

Mô hình:

```text
Nhận request
→ tạo server span
→ framework khớp route
→ instrumentation biết template
→ hoàn tất xử lý và kết thúc span.
```

Nếu mã thủ công đặt resource quá sớm, nó có thể chỉ biết raw path. Nếu đặt ở một bước khác, instrumentation tự động có thể tiếp tục cập nhật theo quy tắc của nó.

Cần xác nhận:

- Integration tự động đã hỗ trợ framework và phiên bản chưa?
- Route template có thực sự sẵn trong request context không?
- Bước nào chịu trách nhiệm resource cuối?
- Cơ chế tùy chỉnh có được hỗ trợ và có hiệu lực đúng lúc không?

Không dùng một quy tắc chung “bước cuối luôn thắng” cho mọi tracer. Kiểm tra output cuối trên trace và tài liệu cơ chế đang dùng khi triển khai thực tế.

## 7. Khi chưa có template: mapping có hợp đồng

Một dịch vụ tùy chỉnh có thể chưa có route metadata tương thích. Khi đó, cần một bảng route hoặc quy tắc mapping theo cơ chế hỗ trợ.

Ví dụ thiết kế logic, không phải cú pháp cấu hình tracer:

```text
GET  /orders/<một-segment-id>                 → GET /orders/{order_id}
GET  /orders/<một-segment-id>/items           → GET /orders/{order_id}/items
POST /orders                                 → POST /orders
GET  /health                                 → GET /health
Không khớp route được biết                    → nhóm chưa khớp theo chính sách
```

Mã giả thể hiện mục đích:

```text
# Mã giả; không phải API Datadog cụ thể.
if frameworkMatchedRouteExists():
    resource = method + " " + trustedRouteTemplate()
else if approvedRouteMappingMatches(method, path):
    resource = approvedRouteMappingResult()
else:
    resource = boundedUnmatchedResource(method)

setResourceUsingSupportedMechanism(resource)
```

Không tạo template từ một tham số do client tự khai rồi tin nó như metadata route chuẩn. Nguồn quy tắc cần do ứng dụng hoặc cấu hình tin cậy quản lý.

### Cụ thể trước tổng quát khi mapping yêu cầu thứ tự

Nếu cơ chế mapping có thứ tự, một pattern rộng có thể nuốt route đặc biệt. Thử cả giao giữa những mẫu, không chỉ mỗi mẫu riêng lẻ.

Cách biểu diễn wildcard, regex và thứ tự phụ thuộc khả năng tracer. Không chép mã giả như một file cấu hình có thể nạp trực tiếp.

## 8. Tránh chuẩn hóa quá rộng

Một quy tắc “đổi mọi chuỗi số thành `{id}`” có thể gom sai:

```text
/v1/orders
/v2/orders
/reports/2025
/reports/2026
```

Version API hoặc năm có thể là một chiều có ý nghĩa và có tập giá trị được quản lý, tùy thiết kế. Ngược lại, một ID có thể chứa chữ và dấu gạch, không bị quy tắc chỉ nhận số bắt được.

### Cần hiểu những đoạn path

| Loại segment | Cách xem xét |
| --- | --- |
| ID đối tượng | Thường đưa về placeholder theo route |
| Phiên bản API | Giữ nếu phân biệt công việc cần quan sát |
| Loại tài nguyên hữu hạn | Giữ hoặc phân loại theo hợp đồng |
| Slug tùy người dùng | Có thể cần chuẩn hóa như ID |
| Tên file hoặc object không giới hạn | Cần template cùng nhóm loại phù hợp |

Không chọn chỉ theo hình dạng ký tự. Route table và ý nghĩa của endpoint cung cấp cơ sở tốt hơn.

### Không đổi hoa thường hoặc decode tùy ý

Path có thể có quy tắc phân biệt hoa thường, encoded character hoặc slash theo framework. Một bước chuẩn hóa chuỗi không theo routing có thể làm tên resource không còn tương ứng thao tác thật.

Dùng biểu diễn route đã được framework xác nhận hoặc một mapping rõ ràng. Không tự decode nhiều lần rồi tạo template từ kết quả có nghĩa khác.

## 9. Query string cần tách khỏi resource ổn định

Trong phần lớn bài toán sức khỏe endpoint, resource nên thể hiện công việc, còn tham số biến đổi cần được đánh giá riêng.

Ví dụ:

```text
Request:
GET /search?q=phone&sort=price&page=2

Resource logic:
GET /search
```

Nếu một tham số hữu hạn thực sự phân biệt hai loại công việc quan trọng, có thể giữ nó ở một thuộc tính đã được thiết kế hoặc một cơ chế phân loại phù hợp. Không đưa mọi query value vào resource theo thói quen.

### Dữ liệu nhạy cảm có thể nằm trong URL

Query có thể chứa token, email, từ tìm kiếm hoặc thông tin nghiệp vụ. Path cũng có thể chứa những dữ liệu đó.

Chuẩn hóa resource không tự xóa raw URL khỏi những span attributes, logs, proxy hoặc bản sao khác. Cần kiểm tra chính sách thu thập và xử lý riêng ở đúng nguồn.

Hash URL đầy đủ vẫn có thể tạo một giá trị riêng cho từng request và không tự giải quyết nhu cầu dữ liệu. Mục tiêu là nhóm theo công việc, không chỉ làm chuỗi khó đọc hơn.

## 10. Route hợp lệ trả 404 khác request không khớp route

Ví dụ:

```text
GET /orders/100001 → route /orders/{order_id}, đối tượng không tồn tại.
GET /random/path/xyz → không khớp route được ứng dụng công bố.
```

Cả hai có thể trả HTTP 404 nhưng khác ngữ nghĩa.

- Trường hợp đầu vẫn có route đọc đơn hàng; resource có thể giữ template đó.
- Trường hợp sau cần nhóm chưa khớp có giới hạn theo chính sách, thay vì biến mọi path lạ thành resource mới.

Không xác định route chỉ từ status code. Một route hợp lệ cũng có thể trả lỗi 500; một ứng dụng có fallback lại có thể trả 200 cho path không mong muốn.

### Giữ khả năng điều tra request lạ

Nhóm chưa khớp ổn định giúp kiểm soát danh mục, nhưng người vận hành có thể cần xem mẫu path qua logs hoặc span attributes được phép.

Chọn dữ liệu cùng quyền phù hợp và tránh đưa mọi path lạ thành tag custom metric. Một đợt quét nhiều URL không nên làm danh mục resource tăng không giới hạn.

## 11. Những API có một endpoint chung

### GraphQL

Mọi request có thể tới `POST /graphql`. Resource HTTP như vậy ổn định nhưng có thể quá tổng quát cho câu hỏi về từng loại operation.

Nếu instrumentation GraphQL được hỗ trợ, kiểm tra cách nó biểu diễn operation và resource. Tên operation có cần được giới hạn theo quy ước ứng dụng không? Query tùy ý hoặc variables có dữ liệu gì?

Không dùng toàn bộ query text hoặc variables làm resource chỉ để phân biệt request. Nếu operation name do client tự đặt tùy ý, nó cũng có thể có cardinality cao; tên có vẻ “logic” chưa chắc có tập giá trị được quản lý.

### RPC hoặc action endpoint

Một endpoint `/execute` có thể xử lý nhiều action. Nếu action là tập hữu hạn tin cậy, có thể cần một phân loại hoặc span tương ứng theo instrumentation. Nếu action lấy trực tiếp từ input không giới hạn, phải đánh giá trước khi dùng làm danh mục.

Mục tiêu là đủ phân biệt thao tác có ý nghĩa mà không quay lại một tên cho từng request.

## 12. Resource HTTP client cần một quyết định riêng

Server biết route table của chính nó. HTTP client gọi một dịch vụ khác có thể chỉ thấy URL thực và chưa biết template phía nhận.

Không mặc định quy tắc server tự áp lên client span. Cần kiểm tra cách instrumentation client đặt resource, những thuộc tính đích và khả năng mapping của phiên bản.

Ví dụ một lời gọi:

```text
https://payment.internal/charges/987654
```

Một hợp đồng client có thể hướng tới loại thao tác được phép nhận diện, không chứa ID charge riêng. Những thông tin như hệ phụ thuộc hoặc method cần được giữ ở vị trí phù hợp để vẫn biết đang gọi ai.

### Không mất danh tính phụ thuộc khi gom resource

Gom mọi lời gọi thành “HTTP” có thể tránh nhiều tên nhưng làm mất câu hỏi dịch vụ nào hoặc loại thao tác nào đang chậm.

Giữ đủ những chiều ổn định theo cơ chế hỗ trợ, chẳng hạn hệ phụ thuộc và loại công việc. Không tạo tên service mới cho từng URL hoặc hostname động mà chưa có hợp đồng.

Propagation context và resource naming là hai nhiệm vụ khác nhau. Resource đẹp không tự nối client span với server span nếu context chưa được truyền đúng.

## 13. Ngữ nghĩa đo phải giữ nguyên sau chuẩn hóa tên

Chuẩn hóa resource thường thay cách nhóm công việc, không được tùy tiện thay tập span đang đo.

Cần phân biệt:

```text
Đổi tên cùng một HTTP server span.

Thêm một span wrapper mới rồi dùng nó thay số request.

Gom cả server, client và method spans thành một resource.
```

Ba thay đổi có thể tạo số liệu khác nhau. Khi đo lưu lượng endpoint, chọn đúng loại span hoặc dữ liệu thống kê theo mô hình được hỗ trợ.

Một request có nhiều spans không có nghĩa có nhiều request đầu vào. Các span lồng nhau cũng không phải những duration độc lập để cộng thành thời gian người dùng chờ.

### Tỷ lệ lỗi cần cùng tập công việc

Sau chuẩn hóa, kiểm tra tử số và mẫu số có vẫn thuộc cùng service, môi trường, operation và resource logic không.

Không dùng số error logs của một nhóm chia cho tất cả HTTP spans rồi coi đó là tỷ lệ request lỗi nếu hai đại lượng không cùng định nghĩa.

## 14. Kiểm thử bằng bảng request kỳ vọng

Một fixture có thể gồm:

| Request hoặc tình huống | Resource mong muốn theo chính sách ví dụ |
| --- | --- |
| `GET /orders/100001` | `GET /orders/{order_id}` |
| `GET /orders/100002?include=items` | Cùng công việc đọc đơn theo hợp đồng |
| `POST /orders` | `POST /orders` |
| `GET /orders/100001/items/7` | Template có order và item |
| ID dạng UUID hoặc slug | Template tương ứng, không lọt qua vì không chỉ là số |
| `GET /v1/orders` và `GET /v2/orders` | Giữ khác biệt nếu đó là hai phiên bản API cần quan sát |
| Route đọc đơn trả 404 | Vẫn là route đọc đơn |
| URL lạ không có route | Nhóm chưa khớp hữu hạn |
| Query chứa token giả | Không xuất hiện trong resource, đồng thời thử các field phải che |
| Hai request đồng thời | Không lẫn resource do state dùng chung |

Kỳ vọng phải theo ứng dụng thật. Bảng không áp đặt một tên duy nhất cho mọi framework.

Dùng dữ liệu giả, số request nhỏ và những đường thử được phép. Không quét hàng nghìn URL production để xem danh mục có tăng hay không.

## 15. Kiểm chứng trên trace cuối cùng

Một quy trình:

1. Ghi phiên bản tracer, framework và cấu hình có hiệu lực.
2. Tạo một tập request lab có thời điểm rõ.
3. Xác nhận request thực sự đi qua đúng handler.
4. Tìm trace trong đúng site, organization, service, env và khoảng thời gian.
5. Đọc resource cuối trên span phù hợp.
6. Đối chiếu operation, method, status cùng những thuộc tính khác.
7. So những ID khác nhau có cùng template.
8. So các thao tác khác nghĩa còn được phân biệt.
9. Kiểm tra raw URL cùng những bản sao có dữ liệu cần che.

Không chỉ kiểm tra biến resource trong mã trước khi tracer kết thúc span. Integration tự động hoặc bước khác có thể tiếp tục tác động theo cơ chế của nó.

Nếu trace không được giữ do sampling hoặc đường export lỗi, cần giải quyết khả năng quan sát lab đó trước khi kết luận mapping không chạy.

### Một lần đúng chưa đại diện mọi nguồn

Một service có thể chạy nhiều version hoặc có replica chưa nhận cấu hình mới. Kiểm tra phạm vi rollout và không dùng một trace của bản mới để chứng minh mọi instance đã chuẩn hóa.

## 16. Đánh giá cardinality trước và sau đúng phạm vi

Ghi:

```text
Metric hoặc tập tracing đang đánh giá.
Service, môi trường và loại thao tác.
Khoảng thời gian tương đương.
Số request hoặc quan sát.
Số resource khác nhau.
Những resource nhận phần lớn lưu lượng.
Những tên mới hoặc chưa chuẩn hóa còn xuất hiện.
```

Nếu nguồn có ít request hơn sau thay đổi, số resource ít hơn chưa đủ chứng minh quy tắc đã hiệu quả. Hãy so những request có ID khác nhau mà cùng loại thao tác.

### Kiểm tra cả chất lượng nhóm

Một quy tắc gom mọi request thành `request` có thể giảm cardinality mạnh nhưng làm dữ liệu ít giá trị. Tiêu chí phải gồm:

- Không còn ID hoặc query động ngoài ý định trong resource.
- Những thao tác cần phân biệt vẫn khác nhau.
- Số request và lỗi còn đúng theo định nghĩa.
- Duration cùng đơn vị không bị thay đổi bởi cách đo khác.
- Có đường điều tra chi tiết phù hợp nếu cần.

Giảm số tên là kết quả tốt khi câu hỏi vận hành vẫn được trả lời.

## 17. Ảnh hưởng tới metrics, dashboard và monitor

Resource có thể tham gia bộ lọc, nhóm hoặc dữ liệu thống kê APM theo cách sử dụng. Khi đổi tên, những tài sản phụ thuộc có thể không còn nhận dữ liệu mới.

Kiểm kê:

- Query theo resource name cũ.
- Dashboard lưu lượng, lỗi hoặc latency.
- Monitor theo route hoặc nhóm công việc.
- Saved view và tài liệu xử lý sự cố.
- Metric tùy chỉnh hoặc được tạo từ thuộc tính tracing.
- Báo cáo so sánh version hoặc lịch sử.

Nếu có khả năng đổi tên chỉ ở lớp truy vấn hoặc giao diện, nó có thể giúp cách xem nhưng không được mặc định đã thay dữ liệu phát ra hay số chiều được xử lý ở các chặng trước.

Muốn giảm danh mục tại nguồn, xác nhận vị trí chuẩn hóa có hiệu lực và dữ liệu đầu ra thực tế. Không chỉ bỏ group-by hoặc giới hạn top resource trên một biểu đồ.

## 18. Lịch sử và giai đoạn chuyển tiếp

Dữ liệu cũ thường vẫn phản ánh tên đã được gửi hoặc xử lý theo cơ chế tại thời điểm đó. Không mặc định đổi cấu hình tracer sẽ viết lại mọi resource trong lịch sử.

Trong rollout từng phần, có thể cùng tồn tại:

```text
GET /orders/100001
GET /orders/100002
GET /orders/{order_id}
```

Ghi mốc và những nguồn đã nhận cấu hình. Chuẩn bị cách truy vấn giai đoạn chuyển tiếp theo khả năng công cụ, tránh coi tổng giảm trên tên cũ là lưu lượng dịch vụ giảm.

### So sánh trước và sau cần hợp đồng tương đương

Nếu bản mới vừa đổi template vừa thay loại span hoặc cách sampling, khác biệt số liệu không chỉ do tên. Tách những thay đổi và kiểm chứng từng phần khi có thể.

Một đường lịch sử liên tục không tự chứng minh hai giai đoạn có cùng tập quan sát.

## 19. Bảng khoanh vùng lỗi

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Mỗi ID vẫn có resource riêng | Framework route metadata, phiên bản hỗ trợ và nguồn mapping có hiệu lực |
| Tên tùy chỉnh chỉ đúng ở một số request | Handler khác, route chưa khớp, exception sớm hoặc rollout chưa đủ |
| Resource bị đổi lại sau khi đặt | Thời điểm cập nhật và cơ chế instrumentation tự động |
| Mọi route bị gom thành một | Pattern quá rộng, fallback sai phạm vi hoặc mất method |
| Chỉ numeric ID được chuẩn hóa | Mapping đoán hình dạng thay vì route semantics |
| 404 tạo nhiều resource động | Chưa phân biệt matched route với unmatched path |
| Query không còn trong resource nhưng token vẫn thấy | Raw URL hoặc bản sao khác chưa được xử lý |
| Dashboard tên cũ mất lưu lượng | Resource mới hoặc thay schema, không tự là dịch vụ ngừng |
| Client resource vẫn nhiều trong khi server ổn | Hai integration có cơ chế cùng metadata khác nhau |

Không đổi API key để sửa mapping tên. Không hash toàn bộ URL như biện pháp thay cho chuẩn hóa loại công việc.

## 20. Mẫu hợp đồng resource

```text
Service / env / framework:
Tracer và phiên bản:
Loại span: server / client / nội bộ:
Operation liên quan:

Nguồn ngữ nghĩa route:
Quy tắc method và template:
Những segment cần giữ:
Những ID hoặc query phải bỏ khỏi resource:
Matched route lỗi và unmatched path:
GraphQL hoặc endpoint chung nếu có:

Cơ chế tùy chỉnh được hỗ trợ:
Thời điểm cập nhật resource:
Tương tác với instrumentation tự động:
Dữ liệu chi tiết còn ở thuộc tính nào và có được phép không:

Fixture cùng tên mong đợi:
Trace cuối đã kiểm tra:
Số resource và số request trước/sau:
Dashboard / monitor phụ thuộc:
Mốc rollout và lịch sử:
Giới hạn còn tồn tại:
```

Mẫu là ghi chú thiết kế, không phải schema cấu hình tracer. Không điền URL có secret hoặc dữ liệu người dùng thật vào fixture.

## 21. Bài tập thực hành tư duy

Một API dùng full URL làm resource. Developer bỏ query string rồi thay mọi số bằng `{id}`. Resource giảm nhưng `/v1/orders` và `/v2/orders` bị gộp, UUID vẫn tạo tên riêng, các path lạ trả 404 tiếp tục làm danh mục tăng. Token giả không còn ở resource nhưng vẫn nằm trong URL attribute.

Hãy đề xuất:

1. Nguồn route metadata nào nên được ưu tiên?
2. Vì sao quy tắc thay số vừa quá rộng vừa chưa đủ?
3. Cần phân biệt matched route trả 404 với unmatched path ra sao?
4. Token giả cần được kiểm tra ở những bản sao nào ngoài resource?
5. Bảng fixture nào chứng minh đúng những ID khác nhau cùng route?
6. Những thao tác nào cần giữ riêng dù có cùng path gần giống?
7. Cần kiểm tra client span riêng như thế nào?
8. Dashboard, monitor và dữ liệu lịch sử cần được ghi nhận ra sao sau thay đổi?

Bài làm đạt yêu cầu khi giảm giá trị động mà không mất loại công việc, không nhầm đổi tên với che toàn dữ liệu và kiểm chứng span cuối cùng.

## 22. Tự kiểm tra

1. Resource name khác URL thực và trace ID ở mức định danh nào?
2. Vì sao route template thường đáng tin hơn regex đoán ID từ path?
3. Giữ hoặc bỏ method cần dựa trên câu hỏi ngữ nghĩa nào?
4. Route metadata có thể chỉ sẵn sau bước xử lý nào?
5. Những segment hữu hạn nào không nên bị thay tùy ý như ID?
6. Query string cùng dữ liệu nhạy cảm cần được đánh giá ngoài resource ra sao?
7. API một endpoint như GraphQL có những rủi ro phân loại nào?
8. Giảm resource cardinality có tự giảm request hoặc bảo đảm chi phí theo một tỷ lệ không?
9. Những bằng chứng nào xác nhận chuẩn hóa vẫn giữ đúng metrics cùng khả năng điều tra?

Hãy trả lời bằng một request thực tế giả định, template mong muốn và một thao tác phải giữ khác biệt. Resource ổn định giúp Datadog nhóm đúng công việc qua nhiều request, replica và phiên bản mà vẫn giữ rõ những dữ liệu chi tiết cần được quản lý riêng.
