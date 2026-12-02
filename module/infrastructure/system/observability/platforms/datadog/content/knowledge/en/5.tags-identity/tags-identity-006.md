# Định danh service, resource, operation và phiên bản triển khai

Một request tạo đơn hàng có thể đi qua API, thao tác kiểm tra dữ liệu, lời gọi thanh toán và truy vấn cơ sở dữ liệu. Nếu mọi span đều mang tên “request”, bạn khó biết công việc nào đang được đo. Nếu mỗi request lại tạo một tên dịch vụ mới theo mã đơn hàng, dữ liệu bị chia vụn và khó sử dụng.

Trong Datadog APM, cần phân biệt bốn chiều: **service** xác định dịch vụ, **operation** mô tả loại thao tác của span, **resource** nhận diện công việc hoặc đích thao tác cụ thể ở mức phù hợp, còn **version** xác định phiên bản của dịch vụ phát dữ liệu.

Bài học giúp bạn xây dựng định danh ổn định để kết nối metrics, logs và traces, so sánh triển khai và điều tra lỗi hoặc độ trễ. Tên operation và resource cụ thể phụ thuộc instrumentation; các giá trị trong bài là ví dụ ngữ nghĩa, không phải danh sách tên mặc định của mọi thư viện Datadog.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Trả lời bốn câu hỏi khác nhau bằng service, operation, resource và version.
- Chọn tên dịch vụ ổn định qua nhiều instance và lần triển khai.
- Chuẩn hóa resource để giữ ý nghĩa mà tránh định danh từng request.
- Phân biệt operation name với resource name và trace ID.
- So sánh hai phiên bản trên cùng phạm vi công việc.
- Nhận diện tác động của đổi tên đối với dashboard, cảnh báo và lịch sử dữ liệu.

Bạn nên hiểu trace gồm nhiều span và một request có thể đi qua nhiều dịch vụ. Không cần sửa instrumentation production để làm bài tập.

## 2. Bốn câu hỏi, bốn chiều định danh

| Chiều | Câu hỏi chính | Ví dụ | Điều không nên dùng thay thế |
| --- | --- | --- | --- |
| Service | Dịch vụ nào chịu trách nhiệm thao tác này? | `checkout-api` | Tên pod hoặc request ID |
| Operation | Đây là loại thao tác gì theo instrumentation? | `http.server.request`, `order.step` | Mỗi URL đầy đủ có mã giao dịch |
| Resource | Span đang xử lý công việc hoặc đích logic nào? | `POST /orders`, `validate-order` | Định danh riêng của từng khách hàng |
| Version | Mã hoặc artefact nào của dịch vụ đang chạy? | `2.4.0`, `git-a1b2c3d` | Thời điểm tạo từng request |

Một span có thể được diễn giải như sau:

```text
service:   checkout-api
operation: http.server.request
resource:  POST /orders
env:       production
version:   2.4.0
```

Câu đọc tương ứng: dịch vụ checkout phiên bản 2.4.0 ở production đang thực hiện một thao tác HTTP phía server cho hành động tạo đơn hàng.

Tên trường thể hiện trong API, SDK và giao diện có thể khác nhau. Operation thường liên quan tên span; resource là một chiều riêng. Khi chuyển giữa công cụ hoặc mô hình tracing, đối chiếu ngữ nghĩa thay vì chỉ so tên trường.

### “Resource” trong APM khác tài nguyên cloud nói chung

Một máy ảo hoặc bucket cũng có thể được gọi là resource trong ngữ cảnh hạ tầng. Trong bài này, resource nói về tên công việc hoặc đích logic của span trong APM. Nó không mặc nhiên là ID của một tài nguyên cloud.

## 3. Service: danh tính ổn định của dịch vụ

Service nên giúp người vận hành hiểu thành phần nào đang cung cấp chức năng hoặc xử lý công việc. Một tên dịch vụ hữu ích thường ổn định qua việc thay pod, scale instance hoặc triển khai phiên bản mới.

```text
Tên ổn định:
checkout-api
checkout-worker
payment-api

Tên dễ gây chia vụn:
checkout-pod-7f89c
checkout-2.4.0-instance-12
checkout-request-482791
```

Pod và instance vẫn có thể được quan sát qua metadata riêng. Không cần đưa các định danh đó vào tên service để nhận diện nơi chạy.

### Chọn ranh giới dịch vụ

Tên service nên phản ánh ranh giới vận hành có ý nghĩa. Các câu hỏi giúp xác định:

- Thành phần có vòng đời triển khai riêng không?
- Có nhóm chịu trách nhiệm và hợp đồng phục vụ rõ ràng không?
- Có cần theo dõi sức khỏe riêng không?
- Có thể có lỗi hoặc độ trễ riêng cần điều tra không?

Một API và một worker có thể được tách thành hai service nếu chúng có vai trò và vận hành riêng. Một monolith không nhất thiết phải biến từng endpoint thành một service; endpoint có thể được phân biệt bằng resource.

Thư viện dùng chung cũng không tự trở thành một dịch vụ chỉ vì nó xuất hiện trong nhiều stack trace. Instrumentation của phụ thuộc có thể có quy tắc đặt tên span hoặc service riêng; cần đọc theo mô hình đang sử dụng.

### Cùng dịch vụ qua nhiều môi trường

Một cách tổ chức thường dùng là giữ tên dịch vụ ổn định và phân biệt môi trường bằng `env`:

```text
service:checkout-api env:staging
service:checkout-api env:production
```

Điều này giúp thể hiện cùng một danh tính logic ở các môi trường khác nhau. Nếu tổ chức có quy ước khác, cần áp dụng nhất quán và biết cách truy vấn.

Tên service giống nhau giữa hai organization không tự tạo một tập dữ liệu chung. Organization và site vẫn là các phạm vi cần xác nhận trước khi điều tra.

## 4. Operation: loại thao tác của span

Operation mô tả loại công việc mà span đang biểu diễn theo instrumentation. Nó thường có mức khái quát hơn resource.

Ví dụ ngữ nghĩa:

| Operation minh họa | Các resource có thể phân biệt bên trong |
| --- | --- |
| `http.server.request` | `GET /products`, `POST /orders` |
| `http.client.request` | Những lời gọi ra ngoài được chuẩn hóa theo cơ chế hỗ trợ |
| `db.query` | Các mẫu truy vấn hoặc nhóm truy vấn đã chuẩn hóa |
| `queue.consume` | Công việc hoặc kênh xử lý phù hợp với instrumentation |
| `order.step` | `validate-order`, `reserve-stock` |

Các tên này không bắt buộc phải trùng tên mà thư viện của bạn phát ra. Một instrumentation servlet có thể dùng tên khác instrumentation HTTP server khác. Điều quan trọng là hiểu operation đang đại diện cho loại span nào.

### Operation không phải tên endpoint duy nhất

Nếu tất cả HTTP request phía server có cùng operation, resource vẫn có thể phân biệt từng route. Nhờ đó, bạn có thể xem tổng thể HTTP server hoặc đi sâu vào một công việc cụ thể.

Ngược lại, tạo một operation mới cho mỗi mã người dùng hoặc từng request làm mất tính ổn định. Những chi tiết đó thuộc dữ liệu sự kiện được quản lý phù hợp, không nên trở thành danh mục thao tác không giới hạn.

### Instrumentation có thể thay đổi cách đặt tên

Nâng cấp tracer, chuyển framework hoặc đổi mô hình đặt tên có thể làm operation hiển thị khác. Trước khi so sánh dữ liệu qua thay đổi, kiểm tra tên và phạm vi span có còn tương đương không.

Một biểu đồ giảm lưu lượng trên operation cũ có thể là hậu quả đổi tên hoặc thay đổi instrumentation, chưa chắc là lưu lượng ứng dụng giảm.

## 5. Resource: công việc cụ thể ở mức có thể tổng hợp

Resource giúp trả lời “trong loại thao tác này, công việc nào đang lỗi hoặc chậm?”. Với HTTP, resource thường liên quan phương thức và route đã chuẩn hóa theo instrumentation.

| Giá trị quan sát ban đầu | Resource logic mong muốn | Lý do |
| --- | --- | --- |
| `GET /orders/482791` | `GET /orders/{order_id}` | Gộp cùng một loại thao tác |
| `GET /orders/913002` | `GET /orders/{order_id}` | Tránh tách theo từng đơn hàng |
| `POST /orders` | `POST /orders` | Phân biệt tạo đơn với đọc đơn |
| Một tác vụ gửi email cho từng giao dịch | `send-confirmation` | Theo dõi loại công việc ổn định |

Dạng `{order_id}` là minh họa route template. Instrumentation thực tế có thể dùng cú pháp chuẩn hóa khác.

### Resource cần giữ lại khác biệt có ý nghĩa

Chuẩn hóa không có nghĩa gom mọi thứ thành một tên. Nếu `POST /orders` và `GET /orders/{id}` có hành vi khác nhau, giữ khác biệt giúp phân tích đúng lỗi và độ trễ.

Đối với xử lý nền, resource có thể mô tả loại job. Đối với truy vấn dữ liệu, cơ chế chuẩn hóa có thể biểu diễn mẫu truy vấn thay vì literal riêng của mỗi lần gọi. Cần kiểm tra dữ liệu thực tế và khả năng bảo vệ thông tin của cơ chế đang dùng.

### Tránh đưa dữ liệu nhạy cảm vào tên

Không dùng token, email, số thẻ hoặc nội dung truy vấn nhạy cảm làm resource. URL đầy đủ có query string có thể chứa thông tin không được phép gửi.

Đừng suy ra rằng vì một thư viện có tính năng chuẩn hóa thì mọi dữ liệu nhạy cảm đã được loại bỏ. Cần kiểm tra mẫu đại diện và cấu hình xử lý trước khi mở rộng thu thập.

### Resource không phải trace ID

Nhiều request có cùng resource. Mỗi trace có ID để nhận diện một lần thực thi; các span cũng có ID riêng và quan hệ cha con.

```text
Resource:
Nhóm công việc để so sánh nhiều lần thực thi.

Trace ID:
Nhận diện một trace cụ thể.

Span ID:
Nhận diện một thao tác cụ thể trong trace.
```

Nếu đưa trace ID vào resource, bạn làm mất khả năng tổng hợp theo loại công việc và làm số lượng tên tăng rất nhanh.

## 6. Version: danh tính của artefact đang chạy

Version giúp liên hệ dữ liệu với bản phát hành hoặc artefact triển khai. Giá trị cần ổn định cho cùng một artefact và đủ rõ để tìm ngược về nguồn build.

Ví dụ:

```text
version:2.4.0
version:git-a1b2c3d
version:release-2026-02-10-01
```

Tổ chức có thể chọn quy ước phù hợp, nhưng phải biết cùng một giá trị có thực sự đại diện cùng mã và cấu hình artefact hay không. Nếu tái sử dụng một tag image cho nhiều nội dung khác nhau, chỉ nhìn tag đó có thể không đủ để nhận diện bản chạy.

### Version khác deployment instance

Một phiên bản có thể chạy trên nhiều pod. Một đợt triển khai có thể tạo nhiều instance của cùng artefact. Không cần đưa tên pod vào version để phân biệt instance.

Nếu cần theo dõi một đợt rollout riêng, có thể dùng metadata triển khai được quản trị phù hợp. Hãy phân biệt thông tin đó với phiên bản mã để tránh gộp hai ý nghĩa vào cùng một key.

### Version phải thuộc đúng service

Một trace có thể đi qua `checkout-api` phiên bản 2.4.0 và `payment-api` phiên bản 7.1.0. Không truyền version của checkout thành version của payment chỉ vì hai span nằm trong cùng trace.

Ví dụ ngữ nghĩa của các span:

| Service | Version | Operation minh họa | Resource minh họa |
| --- | --- | --- | --- |
| `checkout-api` | `2.4.0` | `http.server.request` | `POST /orders` |
| `checkout-api` | `2.4.0` | `order.step` | `validate-order` |
| `payment-api` | `7.1.0` | `http.server.request` | `POST /charges` |

Cách thể hiện span phụ thuộc vào instrumentation. Bảng nhấn mạnh phiên bản là thuộc tính của dịch vụ phát dữ liệu, không phải một giá trị toàn cục cho mọi thành phần trong trace.

## 7. Cấu hình nguồn định danh nhất quán

Bộ `env`, `service`, `version` là nền tảng quan trọng của unified service tagging trong Datadog. Với ứng dụng có tracer hoặc SDK hỗ trợ, một ví dụ cấu hình tiến trình là:

```text
DD_ENV=production
DD_SERVICE=checkout-api
DD_VERSION=2.4.0
```

Các biến phải được cung cấp cho đúng tiến trình. Một ứng dụng trong container cần nhận môi trường của chính container; sửa biến trong terminal host không tự sửa JVM đã chạy.

Tên operation và resource thường được instrumentation xác định từ loại span, route, thư viện hoặc cấu hình hỗ trợ. Nếu cần tùy chỉnh, sử dụng cơ chế của đúng tracer và framework; không áp dụng một tên biến hoặc API tùy chỉnh cho mọi ngôn ngữ.

### Một nguồn triển khai, nhiều nơi cần nhận

Các giá trị service và version có thể cần xuất hiện trong:

- Cấu hình tracer hoặc SDK ứng dụng.
- Metadata container hoặc pod theo cơ chế hỗ trợ.
- Logs hoặc cấu hình nguồn logs.
- Metrics ứng dụng khi phù hợp.
- Bản ghi triển khai để đối chiếu thời gian.

Nên phát những giá trị đó từ nguồn triển khai chung thay vì nhập thủ công ở từng nơi. Đồng thời kiểm tra tag trên từng loại dữ liệu; không giả định metadata ở một lớp tự phủ mọi tín hiệu.

### Logs cùng service chưa tự liên kết từng request

Cùng service, env và version giúp thu hẹp tập dữ liệu. Để chuyển từ một log sang đúng trace của request, còn cần trace context hoặc ID tương thích và dữ liệu liên quan còn được giữ.

Không thay trace ID bằng service name hoặc resource name. Chúng có mức định danh khác nhau.

## 8. Một trace, nhiều góc tổng hợp

Giả sử người dùng gọi `POST /orders`:

```text
Trace của một lần tạo đơn
└─ checkout-api: POST /orders
   ├─ checkout-api: validate-order
   ├─ checkout-api: reserve-stock
   └─ payment-api: POST /charges
```

Bạn có thể đặt những câu hỏi khác nhau:

| Nhóm theo | Câu hỏi |
| --- | --- |
| Service | Dịch vụ nào có dấu hiệu lỗi hoặc chậm? |
| Resource trong service | Công việc nào trong checkout gặp vấn đề? |
| Operation | Loại span nào đang được phân tích? |
| Version | Hành vi có khác giữa các bản chạy không? |
| Trace ID | Một lần thực thi cụ thể đã đi qua đâu? |

Cần biết tập span nào đang được đếm. Một request có thể sinh nhiều span cùng service. Nếu đếm tất cả các span rồi gọi đó là số request đầu vào, bạn có thể đếm trùng công việc theo nghĩa vận hành.

Tương tự, không cộng mọi thời lượng span để suy ra thời gian người dùng chờ. Các span có thể lồng nhau hoặc chạy song song.

## 9. So sánh hai phiên bản một cách có ý nghĩa

Giả sử sau rollout, version 2.4.0 có P95 cao hơn version 2.3.0. Trước khi kết luận phiên bản mới chậm hơn do mã mới, kiểm tra các nhóm có tương đương không.

Giữ rõ:

```text
Organization / site:
Environment:
Service:
Resource hoặc tập công việc:
Operation hoặc loại span:
Khoảng thời gian:
Lưu lượng và điều kiện triển khai:
Cách tính lỗi và độ trễ:
Nguồn dữ liệu được dùng để so sánh:
```

### Khác biệt lưu lượng có thể làm sai kết luận

Nếu canary nhận một nhóm request nặng hơn, P95 cao hơn có thể phản ánh khác biệt công việc. Nếu một phiên bản có rất ít request, tỷ lệ lỗi có thể biến động mạnh chỉ vì một số nhỏ sự kiện.

Xem cả số lượng và tỷ lệ, phân tách theo resource phù hợp và đối chiếu điều kiện triển khai. Không lấy trung bình các P95 rồi gọi đó là P95 toàn dịch vụ.

### Traces mẫu và số liệu tổng hợp có phạm vi khác nhau

Các trace được giữ là những mẫu để điều tra. Không mặc định đếm những trace nhìn thấy sẽ bằng tổng request của dịch vụ. Sampling và chính sách dữ liệu có thể ảnh hưởng tập quan sát.

Khi dùng metrics hoặc thống kê APM, cần biết chúng được tạo và tổng hợp theo phạm vi nào. Khi mở trace, dùng nó để hiểu cơ chế cụ thể và đối chiếu với dữ liệu tổng hợp.

### Triển khai trùng thời gian là manh mối

Mốc triển khai giúp đặt giả thuyết. Nó chưa tự chứng minh nguyên nhân. Cần đối chiếu resource, phiên bản, phụ thuộc và các thay đổi cùng thời điểm.

Nếu rollback đi kèm phục hồi, có thêm bằng chứng về hiệu quả giảm tác động và mối liên hệ với thay đổi. Nguyên nhân chi tiết vẫn có thể cần phân tích tiếp.

## 10. Cardinality và tính ổn định của danh mục

Service và operation thường cần tập giá trị tương đối ổn định. Resource cần đủ chi tiết để phân biệt công việc nhưng tránh phát sinh một giá trị cho từng thực thể hoặc request. Version thay đổi theo phát hành, vì vậy cũng cần quy ước và hiểu cách nó được dùng trên từng loại dữ liệu.

| Chiều | Thiết kế có ích | Thiết kế dễ gây vấn đề |
| --- | --- | --- |
| Service | Một tên cho một dịch vụ logic | Một tên cho mỗi pod hoặc bản phát hành |
| Operation | Một loại thao tác theo instrumentation | Một tên cho từng người dùng |
| Resource | Route template hoặc loại job | URL chứa mã giao dịch và query nhạy cảm |
| Version | Định danh artefact có thể truy ngược | Giá trị thay đổi theo từng lần gọi |

Tác động chi phí phụ thuộc sản phẩm và dữ liệu. Không dùng một công thức duy nhất cho mọi loại APM, logs và custom metrics. Tuy vậy, danh mục tăng không kiểm soát thường làm việc tìm kiếm, phân nhóm và vận hành khó hơn.

Đặc biệt, nếu đưa những chiều này vào custom metrics, đánh giá số tổ hợp thực tế và nhu cầu truy vấn. Việc một thuộc tính có ích trong trace không có nghĩa nó nên là tag của mọi metric.

## 11. Đổi tên là một thay đổi dữ liệu

Đổi `checkout` thành `checkout-api` có thể là quyết định hợp lý, nhưng cần đánh giá những nơi đang phụ thuộc tên cũ:

- Dashboard và bộ lọc.
- Monitor và thông báo.
- Tài liệu xử lý sự cố.
- Tự động hóa hoặc truy vấn API.
- Liên kết với logs, metrics và bản ghi triển khai.

Dữ liệu đã gửi thường vẫn mang định danh cũ theo phạm vi xử lý và lưu giữ. Không giả định sửa cấu hình sẽ đổi toàn bộ lịch sử.

### Kế hoạch đổi tên

1. Xác định tên chuẩn và lý do thay đổi.
2. Kiểm kê nơi đang phát và nơi đang truy vấn tên cũ.
3. Chuẩn bị cách xem giai đoạn chuyển tiếp và cập nhật các phụ thuộc.
4. Triển khai tới đúng nguồn dữ liệu.
5. Xác nhận dữ liệu mới và cảnh báo hoạt động theo tên mới.
6. Ghi mốc chuyển đổi để giải thích các biểu đồ lịch sử.

Không gắn hai giá trị service hoặc env mâu thuẫn để mong mọi nơi tự chọn đúng. Cách kết hợp hoặc ưu tiên phụ thuộc pipeline; cần có thiết kế rõ cho giai đoạn chuyển tiếp.

Operation và resource đổi tên cũng có thể chia tách chuỗi so sánh. Nếu thay instrumentation, kiểm tra sự tương đương trước và sau thay đổi.

## 12. Tình huống: version bị đưa vào service name

Một ứng dụng triển khai như sau:

```text
Bản cũ: service=checkout-2.3.0
Bản mới: service=checkout-2.4.0
```

Sau mỗi lần phát hành, xuất hiện một service mới. Dashboard chọn tên cũ không nhìn thấy lưu lượng mới; monitor có thể báo thiếu dữ liệu; việc so sánh các bản chạy phải nối nhiều service bằng quy tắc riêng.

Thiết kế dễ vận hành hơn cho nhu cầu này:

```text
service=checkout-api
version=2.3.0
```

Và:

```text
service=checkout-api
version=2.4.0
```

Giữ `env` riêng để phân biệt môi trường. Khi chuyển đổi, cập nhật những truy vấn phụ thuộc service name và ghi mốc dữ liệu đổi tên.

Không chỉ sửa ở tracer rồi bỏ qua logs hoặc metrics ứng dụng. Những tín hiệu đó cũng cần được đối chiếu để tránh cùng một dịch vụ mang hai danh tính trong giai đoạn sau triển khai.

## 13. Tình huống: mỗi đơn hàng tạo một resource

Ứng dụng ghi resource bằng URL thực:

```text
GET /orders/100001
GET /orders/100002
GET /orders/100003
```

Người vận hành muốn biết thao tác đọc đơn hàng có chậm không nhưng dữ liệu đã bị chia theo từng mã đơn. Nếu query string chứa thông tin nhạy cảm, tên resource còn có thể tạo rủi ro dữ liệu.

Thiết kế cần hướng tới một mẫu ổn định, ví dụ:

```text
GET /orders/{order_id}
```

Mã đơn hàng chỉ được đưa vào dữ liệu chi tiết khi có nhu cầu, được phép và có cơ chế bảo vệ phù hợp. Không tự chuyển mã đơn thành tag metric để bù cho việc đã chuẩn hóa resource.

Sau thay đổi, tạo một ít request lab với các mã khác nhau và kiểm tra chúng được nhóm theo mẫu mong muốn. Đồng thời xác nhận những route có ý nghĩa khác nhau vẫn được phân biệt.

## 14. Mẫu quy ước định danh

```text
Service:
- Phạm vi chức năng và người sở hữu:
- Tên chuẩn:
- Cách phân biệt môi trường:

Operation:
- Nguồn instrumentation:
- Các loại span cần theo dõi:
- Tên nào do thư viện quyết định:

Resource:
- Quy tắc chuẩn hóa HTTP / job / thao tác:
- Những giá trị động phải loại bỏ:
- Những thông tin nhạy cảm không được gửi:

Version:
- Nguồn build hoặc artefact:
- Cách truy ngược từ version tới bản chạy:
- Cách phát cùng giá trị tới tracer, logs và metadata:

Kiểm chứng:
- Dữ liệu mẫu:
- Dashboard và monitor phụ thuộc:
- Mốc áp dụng hoặc đổi tên:
```

Mẫu này không phải cấu hình Datadog. Nó giúp đội phát triển và vận hành có cùng cách hiểu trước khi triển khai.

## 15. Bài tập thực hành tư duy

Một trace có các span sau:

```text
service=orders-pod-abc, version=unknown,
operation=GET /orders/123, resource=request-991

service=payment-api, version=2.4.0,
operation=http.server.request, resource=POST /charges
```

Trong thực tế, orders chạy bản 2.4.0 còn payment chạy bản 7.1.0. Version của orders đã được sao chép nhầm sang payment.

Hãy đề xuất:

1. Service name ổn định cho ứng dụng orders.
2. Cách phân biệt operation và resource của thao tác đọc đơn hàng.
3. Nơi lưu định danh lần thực thi nếu thực sự cần điều tra riêng.
4. Version đúng cho từng service và nguồn cấp giá trị.
5. Bộ ngữ cảnh cần giữ khi so sánh bản mới với bản cũ.
6. Những dashboard hoặc monitor cần kiểm tra khi đổi tên.
7. Phép thử nhỏ để xác nhận resource không còn thay đổi theo mã đơn hàng.

Bài làm đạt yêu cầu khi tách pod khỏi service, dùng resource theo mẫu công việc, giữ version theo đúng dịch vụ và không biến ID từng request thành danh mục thao tác.

## 16. Tự kiểm tra

1. Service, operation, resource và version trả lời bốn câu hỏi nào?
2. Vì sao service không nên đổi tên theo mỗi pod hoặc mỗi lần phát hành?
3. Operation name có nhất thiết giống nhau giữa mọi instrumentation không?
4. Resource template giúp phân tích và kiểm soát dữ liệu như thế nào?
5. Trace ID khác resource ở mức định danh ra sao?
6. Vì sao version của một dịch vụ không được áp cho mọi span trong trace phân tán?
7. Cần giữ những điều kiện nào để so sánh độ trễ giữa hai version?
8. Đổi tên có thể ảnh hưởng dữ liệu lịch sử và cảnh báo như thế nào?
9. Vì sao một thuộc tính có ích trong trace chưa chắc phù hợp làm tag cho mọi metric?

Hãy trả lời bằng một hành trình cụ thể. Định danh rõ ràng giúp dữ liệu Datadog giữ đúng ý nghĩa qua nhiều môi trường, nhiều instance và nhiều lần triển khai.
