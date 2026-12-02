# Trace, span, parent span, service, resource và operation

Một request checkout có thể đi qua web server, kiểm tra tồn kho, gọi thanh toán và ghi database. Một biểu đồ độ trễ cho biết request chậm đến mức nào, nhưng không tự chỉ ra thời gian nằm ở bước nào. Tracing biểu diễn các thao tác cùng quan hệ giữa chúng để hỗ trợ câu hỏi đó.

Trong Datadog APM, những khái niệm trace, span, parent span, service, resource và operation tạo nên mô hình để đọc đường thực thi. Chúng có liên hệ nhưng không thay thế nhau: service nhận diện thành phần ứng dụng, operation mô tả loại thao tác, còn resource phân biệt công việc cụ thể trong loại đó.

Bài học dùng một hệ thống checkout tổng hợp để giải thích các khái niệm và giới hạn của bằng chứng tracing. Tên operation, resource và các trường trong ví dụ mang tính minh họa; giá trị thực tế phụ thuộc thư viện, framework và cách instrumentation được cấu hình.

## 1. Nhìn tổng thể sáu khái niệm

| Khái niệm | Ý nghĩa chính | Ví dụ minh họa |
| --- | --- | --- |
| Trace | Tập các span liên quan đến một công việc được theo dõi | Một lần xử lý checkout đi qua nhiều service |
| Span | Một thao tác có thời điểm, thời lượng và ngữ cảnh | Xử lý request, gọi thanh toán, truy vấn database |
| Parent span | Span có quan hệ cha với span đang xét | Span xử lý checkout là cha của thao tác kiểm tra giỏ hàng |
| Service | Danh tính ứng dụng hoặc thành phần theo mô hình instrumentation | `checkout-api`, `inventory-api` |
| Operation | Loại thao tác mà span biểu diễn | Xử lý HTTP, gọi HTTP client, truy vấn SQL |
| Resource | Danh tính công việc cụ thể trong ngữ cảnh thao tác | `POST /checkout`, một truy vấn được chuẩn hóa |

Có thể đọc một span bằng câu:

> Service nào thực hiện loại thao tác nào, cho resource nào, trong bao lâu và trong ngữ cảnh của công việc nào?

Đây là mô hình đọc dữ liệu, không phải quy tắc buộc mọi framework phát cùng tên trường hoặc cùng cách đặt giá trị.

## 2. Trace: một công việc được theo dõi qua nhiều thao tác

Một trace tập hợp những spans được nối bằng ngữ cảnh tracing. Nó có thể chỉ nằm trong một tiến trình hoặc đi qua nhiều service.

```mermaid
flowchart LR
    F[Frontend xử lý yêu cầu] --> C[Checkout API]
    C --> I[Inventory API]
    C --> P[Payment dependency]
    C --> D[Database]
```

Sơ đồ mô tả đường liên hệ, chưa thể hiện đầy đủ thời gian hay mọi span thực tế.

### 2.1. Một trace không bắt buộc là một thao tác của người dùng

Tracing có thể theo dõi HTTP request, job nền, xử lý message hoặc một công việc được instrument riêng. Một lần người dùng bấm nút có thể tạo nhiều request và nhiều traces, tùy mô hình quan sát.

Không mặc định một trace là toàn bộ hành trình người dùng hoặc chứa mọi công việc phát sinh từ hành trình đó. Cần biết điểm bắt đầu/kết thúc của instrumentation.

### 2.2. Trace ID nhận diện trace

Các spans được nối trong một trace dùng ngữ cảnh nhận diện trace đó. Trace ID khác định danh giao dịch hoặc request ID do ứng dụng tự tạo, trừ khi hệ thống có thiết kế liên hệ rõ ràng.

Một mã đơn hàng hữu ích cho nghiệp vụ nhưng không tự trở thành trace ID. Không sao chép mã tùy ý vào trường tracing chỉ để tạo một liên kết có vẻ hợp lệ.

### 2.3. Trace hiển thị có thể chưa đầy đủ

Có thể thiếu span vì:

- Một thư viện hoặc đoạn nghiệp vụ chưa được instrument.
- Ngữ cảnh không được truyền qua một ranh giới.
- Dữ liệu bị chọn mẫu, loại hoặc chưa được giữ theo chính sách.
- Một tuyến thu thập gặp lỗi.
- Người dùng không có quyền hoặc đang lọc sai phạm vi.

Những gì nhìn thấy là bằng chứng quan sát được, không tự là bản ghi hoàn chỉnh của mọi hoạt động hệ thống.

## 3. Span: đơn vị thao tác trong trace

Một span thường có:

```text
Danh tính trace
Danh tính span
Quan hệ parent khi có
Thời điểm bắt đầu và thời lượng
Service, operation và resource theo mô hình nguồn
Thuộc tính, trạng thái lỗi và ngữ cảnh bổ sung
```

Đây là cấu trúc khái niệm, không phải payload API Datadog để gửi nguyên vẹn.

### 3.1. Một span có thể bao gồm thời gian chờ

Span của lời gọi HTTP dài 500 ms không có nghĩa CPU đã làm việc 500 ms. Thời gian có thể gồm chờ kết nối, chờ phản hồi, đọc dữ liệu hoặc các bước khác tùy phạm vi instrumentation.

Tương tự, span xử lý request bao ngoài có thể gồm thời gian của các span con. Thời lượng là thời gian thực trôi qua trong ranh giới được đo, không tự là tài nguyên CPU tiêu thụ.

### 3.2. Mức chi tiết phụ thuộc instrumentation

Một span `process_checkout` kéo dài hai giây có thể hữu ích nhưng chưa cho biết bên trong là CPU, khóa, queue hay I/O. Những span con hoặc tín hiệu khác có thể cần để phân biệt.

Không tạo span cho mọi dòng code chỉ để tăng số lượng. Chọn ranh giới có nghĩa như thao tác nghiệp vụ, lời gọi phụ thuộc hoặc phần xử lý cần chẩn đoán.

### 3.3. Span không phải log

Span mô tả thao tác theo thời gian và quan hệ. Log ghi một sự kiện hoặc thông điệp chi tiết tại một mốc. Chúng có thể được nối bằng ngữ cảnh trace/span khi cấu hình phù hợp.

Một span dài có thể không có log; một log có thể tồn tại ngoài trace. Không dùng số dòng log làm số span hoặc ngược lại.

## 4. Parent span và cây quan hệ

Xét cây minh họa:

```text
Frontend: xử lý checkout
└─ Frontend: gọi checkout-api
   └─ Checkout API: nhận request
      ├─ Kiểm tra giỏ hàng
      ├─ Gọi inventory-api
      │  └─ Inventory API: nhận request
      │     └─ Đọc tồn kho từ database
      ├─ Gọi payment dependency
      └─ Ghi đơn hàng
```

Mỗi mức biểu diễn quan hệ thực thi được instrumentation ghi nhận. Parent là một span, không phải tên service.

### 4.1. Parent span ID khác trace ID

Một span có span ID của chính nó và có thể có parent span ID trỏ tới span cha. Các span cùng trace chia sẻ danh tính trace nhưng không phải dùng chung một span ID.

Gán mọi child span cùng ID với cha sẽ làm sai mô hình. Cần để tracer tạo và truyền định danh theo cơ chế được hỗ trợ.

### 4.2. Root span của toàn trace

Root span là span không có cha trong mô hình trace tương ứng. Trong ví dụ, điểm bắt đầu có thể là request tại frontend.

Tuy nhiên, trace đang xem có thể thiếu một phần nguồn hoặc có giới hạn hiển thị. Span trông như đứng đầu dữ liệu đang có chưa chắc chứng minh đó là điểm bắt đầu của toàn bộ công việc thực tế.

### 4.3. Local root trong một service/tiến trình

Span nhận request của checkout có thể là điểm bắt đầu quan sát tại checkout, nhưng vẫn có parent từ lời gọi ở frontend.

Phân biệt local root và root toàn trace giúp tránh đếm sai. Nếu muốn đo request vào checkout, chỉ chọn global root có thể bỏ sót vì global root thuộc frontend.

### 4.4. Parent không đồng nghĩa cùng service

Quan hệ có thể đi qua service hoặc tiến trình. Một span cha ở frontend có thể dẫn tới span trong checkout thông qua truyền ngữ cảnh.

Ngược lại, nhiều span có cùng service nhưng thuộc những traces hoặc công việc khác nhau. Tên service giống nhau không tự tạo quan hệ cha con.

## 5. Truyền ngữ cảnh qua ranh giới

Để nối trace phân tán, phía gọi và phía nhận cần trao đổi ngữ cảnh tracing theo giao thức/thư viện được hỗ trợ.

```text
Span phía gọi
  → chèn ngữ cảnh vào phương tiện truyền
  → gửi request/message
  → phía nhận trích xuất ngữ cảnh
  → tạo span có quan hệ phù hợp
```

HTTP headers, metadata RPC hoặc thuộc tính message là những phương tiện có thể tham gia tùy hệ thống. Không tự chọn tên header hoặc định dạng ID theo trực giác.

### 5.1. Mất ngữ cảnh tạo trace rời

Nếu checkout nhận request nhưng không trích xuất được ngữ cảnh, nó có thể bắt đầu một trace khác theo cơ chế tracer. Cả hai service vẫn có spans nhưng đường nối bị mất.

Đổi chúng về cùng tên service không sửa quan hệ. Cần kiểm tra propagation, gateway/proxy, thư viện và cơ chế phía nhận.

### 5.2. Ngữ cảnh trong xử lý bất đồng bộ

Thread pool, coroutine hoặc tác vụ nền có thể cần cơ chế truyền context phù hợp. Một biến global chứa trace ID của request gần nhất không phải cách an toàn để liên hệ công việc đồng thời.

Nếu ngữ cảnh bị dùng lại sai, log/span có thể liên kết với request khác. Vì vậy, thấy ID có mặt chưa đủ; cần kiểm tra thao tác và thời gian có hợp lý không.

### 5.3. Message và tác vụ sống lâu

Một message có thể được xử lý sau khi request gửi đã kết thúc. Quan hệ thời gian không nhất thiết lồng gọn như một cây lời gọi đồng bộ.

Parenting hoặc span links có thể được sử dụng theo ngữ nghĩa và mức hỗ trợ của instrumentation. Không mặc định mọi quan hệ bất đồng bộ đều phải kéo dài root span cho tới khi mọi công việc về sau hoàn tất.

## 6. Service: danh tính ứng dụng trong dữ liệu tracing

Service nên phản ánh ranh giới ứng dụng/thành phần có ý nghĩa vận hành, chẳng hạn:

```text
frontend
checkout-api
inventory-api
```

Service có thể có nhiều instance, host, Pod và phiên bản. Các instance thay thế không nên làm tên service thay đổi liên tục.

### 6.1. Service khác hostname hoặc container ID

Host và container nhận diện nơi thực thi ở một thời kỳ. Service nhận diện logic ứng dụng mà người vận hành muốn theo dõi qua nhiều lần triển khai.

Một span có thể có service `checkout-api` và metadata container riêng. Không cần đưa container ID vào service để phân biệt hai instance.

### 6.2. Service, env và version bổ sung nhau

Ví dụ:

```text
service:checkout-api
env:lab
version:lab-v1
```

Datadog sử dụng những chiều này trong cách gắn tag thống nhất để hỗ trợ tương quan. Cách cấp chúng tùy thư viện và triển khai.

Giữ tên service nhất quán khi có nghĩa; dùng env phân biệt lab/prod và version nhận diện bản phát hành. Không gộp mọi service trong trace thành một tên để làm đường đi có vẻ thống nhất.

### 6.3. Tên service phía dependency cần được đọc theo instrumentation

Lời gọi tới database hoặc dịch vụ bên ngoài có thể được đặt service và các thuộc tính peer/dependency theo cách thư viện, schema và cấu hình hỗ trợ.

Không suy máy database có một Agent hoặc tracer chỉ vì có một client span ghi nhận lời gọi tới nó. Client span có thể được tạo hoàn toàn ở tiến trình gọi.

## 7. Operation: loại thao tác của span

Operation giúp nhóm những spans cùng loại công việc. Một số góc dữ liệu Datadog dùng span name/operation name để thể hiện chiều này theo mô hình instrumentation.

Ví dụ khái niệm:

```text
HTTP server request
HTTP client request
Database query
Background task execution
```

Giá trị cụ thể có thể là những tên do thư viện/framework tạo. Không bắt buộc mọi tracer dùng nguyên các chuỗi minh họa trên.

### 7.1. Operation nên ổn định theo loại công việc

Nếu operation đổi theo từng user ID hoặc URL đầy đủ, dữ liệu sẽ có rất nhiều tên thao tác và khó so sánh.

Chi tiết từng lần thực hiện nên ở thuộc tính phù hợp theo chính sách dữ liệu, không làm danh tính thao tác mới cho mọi request.

### 7.2. Operation không phải HTTP method trong mọi trường hợp

Một operation HTTP có thể bao gồm nhiều method hoặc resource tùy instrumentation. Một custom operation cũng có thể là công việc không liên quan HTTP.

Đọc operation cùng service và resource để biết nó đại diện điều gì, thay vì coi một nhãn riêng lẻ là mô tả đầy đủ.

## 8. Resource: công việc cụ thể trong một loại thao tác

Resource giúp phân biệt những đối tượng hoặc tuyến thực thi trong cùng operation. Với HTTP, resource thường liên quan method và route được chuẩn hóa theo thư viện hỗ trợ.

Ví dụ:

```text
Operation: loại xử lý HTTP của framework
Resource: POST /checkout

Operation: cùng loại xử lý HTTP
Resource: GET /orders/{order_id}
```

Đây là hai tài nguyên thao tác logic, không phải resource cloud như VM hoặc bucket.

### 8.1. Chuẩn hóa route

Các URL:

```text
GET /orders/1001
GET /orders/1002
GET /orders/1003
```

thường cần một nhóm route như `GET /orders/{order_id}` nếu mục tiêu là so hành vi endpoint. Giữ mọi mã riêng trong resource có thể làm tăng cardinality và che mất thống kê theo route.

Một route chuẩn hóa cần được nhận diện từ framework hoặc cấu hình phù hợp. Không thay thế mọi đoạn URL bằng regex rộng làm gộp các endpoint khác nghĩa mà chưa kiểm chứng.

### 8.2. Resource database

Client spans database có thể biểu diễn resource bằng truy vấn hoặc dạng được chuẩn hóa theo instrumentation. Cần hiểu những gì được thu và khả năng che/chuẩn hóa của nguồn.

Không đưa mật khẩu, token hoặc dữ liệu cá nhân vào tên resource. Truy vấn chứa literal có thể cần kiểm soát riêng theo chính sách dữ liệu và khả năng thư viện.

### 8.3. Resource không tự là đơn vị nghiệp vụ hoàn chỉnh

`POST /checkout` có thể tạo nhiều kết quả nghiệp vụ hoặc nhiều bước bất đồng bộ. Resource nhận diện thao tác, không tự định nghĩa “đơn hàng đã thanh toán thành công”.

Nếu cần kết quả nghiệp vụ, dùng thuộc tính hoặc tín hiệu có hợp đồng phù hợp và hiểu điểm phát dữ liệu.

## 9. Đọc service–operation–resource cùng nhau

Một bảng khái niệm:

| Service | Operation minh họa | Resource minh họa | Ý nghĩa |
| --- | --- | --- | --- |
| `checkout-api` | Xử lý HTTP | `POST /checkout` | Nhận và xử lý endpoint checkout |
| `checkout-api` | Thao tác nghiệp vụ | `validate_cart` | Kiểm tra giỏ hàng bên trong service |
| `checkout-api` | Gọi HTTP client | Lời gọi tới payment endpoint | Phía checkout thực hiện lời gọi phụ thuộc |
| `inventory-api` | Xử lý HTTP | `GET /inventory/{sku}` | Phía inventory xử lý request nhận được |

Cột service của dependency spans thực tế có thể khác theo cách thư viện cấu hình; bảng chỉ minh họa cách đọc các chiều theo nghĩa.

Hai spans có thể cùng resource nhưng khác service. Hai spans cùng service và operation có thể khác resource. Những chiều này giúp phân nhóm nhưng không thay trace/span ID để liên kết từng lần thực thi.

## 10. Timeline và việc không cộng mọi span

Giả sử một span checkout bao ngoài dài 600 ms. Các thao tác con:

| Span | Bắt đầu tương đối | Kết thúc | Thời lượng | Quan hệ |
| --- | --- | --- | --- | --- |
| Checkout request | 0 ms | 600 ms | 600 ms | Span bao ngoài |
| Validate cart | 0 ms | 30 ms | 30 ms | Con của checkout |
| Inventory call | 30 ms | 210 ms | 180 ms | Chạy song song với payment |
| Payment call | 30 ms | 430 ms | 400 ms | Chạy song song với inventory |
| Save order | 440 ms | 560 ms | 120 ms | Con của checkout |

Cộng tất cả:

```text
600 + 30 + 180 + 400 + 120 = 1330 ms
```

1330 ms không phải độ trễ request. Nó cộng cả thời gian span cha đã bao gồm span con và thời gian hai thao tác chạy song song.

### 10.1. Đường chặn hoàn thành

Trong ví dụ, đoạn song song cần chờ payment 400 ms nếu kết quả của cả hai lời gọi đều bắt buộc. Inventory hoàn tất sớm hơn không làm tổng thời gian chờ của đoạn thành 580 ms.

Khái niệm đường thực thi ảnh hưởng thời gian hoàn thành giúp chọn nơi tối ưu. Một span con rất tốn thời gian có thể không luôn là thao tác duy nhất đang chặn kết quả.

### 10.2. Khoảng trống không tự là CPU

Khoảng từ 430 đến 440 hoặc 560 đến 600 ms chưa được các span con trên mô tả. Có thể là xử lý chưa instrument, scheduling, chờ hoặc công việc khác.

Không coi toàn bộ phần ngoài child spans là thời gian CPU. Có thể cần custom spans, profiles hoặc dữ liệu runtime để hiểu.

### 10.3. Thời lượng bản thân và thời lượng bao gồm con

Một số góc phân tích có thể cung cấp các thống kê về phần thời gian của span hoặc các thao tác con theo khả năng hỗ trợ. Cần đọc định nghĩa, nhất là khi có chồng lấp và async.

Không tự lấy thời lượng cha trừ tổng mọi con trong một trace song song rồi coi số âm hoặc số còn lại là kết quả có nghĩa.

## 11. Span lỗi, trace lỗi và ảnh hưởng người dùng

Một span có thể ghi nhận lỗi hoặc exception theo instrumentation. Điều này cho biết thao tác đó gặp điều kiện được phân loại là lỗi, nhưng cần đọc kết quả trong ngữ cảnh.

Ví dụ:

```text
Request checkout
├─ Payment attempt 1: timeout
├─ Payment attempt 2: thành công
└─ Kết quả request: thành công
```

Có lỗi attempt nhưng người dùng có thể nhận kết quả cuối thành công với độ trễ tăng. Ngược lại, lỗi nghiệp vụ có thể được trả theo cách ứng dụng không gắn error flag nếu hợp đồng instrumentation không coi đó là lỗi kỹ thuật.

Đối chiếu:

- Span nào lỗi và ở mốc nào.
- Có retry hoặc xử lý phục hồi không.
- Span request/result cuối biểu diễn điều gì.
- Log và trạng thái nghiệp vụ có bổ sung thông tin gì.

Không đếm mọi error span thành request lỗi. Một request có thể có nhiều error spans và các lớp có thể ghi cùng một lỗi.

## 12. Dùng trace để điều tra cùng các tín hiệu khác

Một luồng điều tra thường là:

1. Metrics cho biết độ trễ/lỗi/lưu lượng thay đổi ở phạm vi nào.
2. Chọn traces của service/env/resource và khoảng thời gian phù hợp.
3. Đọc parent–child cùng timeline để xác định thao tác đáng kiểm tra.
4. Dùng logs liên quan để hiểu thông báo, retry và điều kiện cụ thể.
5. Xem tài nguyên hoặc profiles khi câu hỏi còn nằm trong tiến trình.
6. Đối chiếu version và sự kiện thay đổi trước khi kết luận.

Một trace chậm nhất không tự đại diện mọi request. Tập trace được tiếp nhận hoặc giữ để tìm có thể chịu các cơ chế lựa chọn khác với metrics tổng thể.

Dùng trace để hiểu cơ chế của những trường hợp quan sát được; dùng nguồn thống kê có hợp đồng phù hợp để đo mức phổ biến.

## 13. Kiểm chứng bằng một thao tác tổng hợp

Chọn service lab đã có instrumentation phù hợp, tạo một số request hữu hạn với hành vi biết trước.

### Trường hợp bình thường

Xác định span vào service, một child operation và một lời gọi phụ thuộc. Ghi service, operation, resource, trace ID và quan hệ parent theo thông tin thực tế.

### Trường hợp chậm

Tạo thời gian chờ có kiểm soát ở phụ thuộc thử. Kiểm tra span nào dài hơn và span cha thay đổi thế nào. Không kỳ vọng CPU phải tăng khi thay đổi chỉ tạo chờ.

### Trường hợp retry

Nếu lab có hành vi retry, xác nhận số lần thử và kết quả cuối. Phân biệt error span của một attempt với request thất bại.

### Ranh giới service

Kiểm tra spans hai phía có nằm trong cùng trace theo thiết kế không. Nếu mất liên kết, kiểm tra propagation thay vì đổi tên service.

### Tiêu chí quan sát

| Nội dung | Cần ghi |
| --- | --- |
| Phạm vi | Organization, service/env/version và thời gian |
| Trace | Định danh và công việc được theo dõi |
| Span | Một thao tác cụ thể, thời điểm và duration |
| Parent | Quan hệ được thể hiện và có qua service không |
| Operation/resource | Giá trị thật cùng ý nghĩa, không suy từ tên chung |
| Giới hạn | Span thiếu, sampling, dữ liệu chưa giữ hoặc quyền |

Không cần ghi ID thật vào mọi tài liệu chia sẻ. Giữ dữ liệu được phép, query và bằng chứng cần cho việc tái hiện.

## 14. Những lỗi hiểu khái niệm thường gặp

| Hiểu nhầm | Cách hiểu phù hợp |
| --- | --- |
| Một trace luôn bằng một lần người dùng bấm nút | Instrumentation có ranh giới công việc riêng |
| Span dài nghĩa CPU làm việc suốt thời gian đó | Span có thể gồm nhiều loại chờ |
| Parent là tên service phía trước | Parent là một span cụ thể |
| Root trong service luôn là root toàn trace | Nó có thể có parent từ service khác |
| Cùng service tự nối thành trace | Cần ngữ cảnh tracing hợp lệ |
| Resource là máy hoặc cloud resource | Trong span, nó phân biệt công việc theo mô hình APM |
| Operation nên chứa URL/request ID cụ thể | Cần tên loại thao tác ổn định |
| Cộng mọi span ra tổng latency | Có lồng nhau và chạy song song |
| Không có child span nghĩa không có công việc bên trong | Instrumentation có thể chưa thấy đoạn đó |
| Error child span đồng nghĩa request cuối lỗi | Retry hoặc xử lý phục hồi có thể đổi kết quả |
| Có trace ID trong log nghĩa trace chắc chắn còn tìm được | Thu thập, lưu giữ, định dạng và quyền còn ảnh hưởng |

## 15. Bài thực hành phân tích mô hình trace

Trong một trace lab hoặc mô hình được giao:

1. Viết công việc mà trace đại diện và ranh giới chưa được quan sát.
2. Chọn ba spans, mô tả service, operation và resource của từng span.
3. Vẽ quan hệ parent–child, chỉ ra một quan hệ qua ranh giới service nếu có.
4. Phân biệt root toàn trace với điểm bắt đầu cục bộ của service.
5. Dùng timeline để chỉ ra lồng nhau hoặc song song.
6. Giải thích vì sao tổng mọi duration không phải latency request.
7. Chọn một khoảng thời gian chưa giải thích được và tín hiệu cần bổ sung.
8. Kiểm tra một error span trong ngữ cảnh kết quả cuối.
9. Nêu cách chuẩn hóa resource để không tạo giá trị riêng cho mọi request.
10. Ghi giới hạn của trace được giữ và không dùng nó để suy quy mô toàn traffic ngoài bằng chứng.

Bài học hoàn tất khi người học đọc được ai thực hiện thao tác gì, thao tác liên hệ với công việc nào và thời gian có nghĩa ra sao. Mô hình trace–span cùng service, operation và resource giúp sử dụng Datadog APM để thu hẹp điều tra bằng đường thực thi thực tế, đồng thời giữ rõ giới hạn của instrumentation và tập dữ liệu đang có.