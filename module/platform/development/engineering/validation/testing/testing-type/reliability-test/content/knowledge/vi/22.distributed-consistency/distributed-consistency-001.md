# Thành công một phần khi một thao tác đi qua nhiều dịch vụ

Một thao tác nghiệp vụ thường đi qua nhiều dịch vụ trước khi hoàn tất. Ví dụ, tạo đơn hàng có thể gọi dịch vụ đơn hàng, giữ tồn kho, tính phí vận chuyển, thu tiền và phát sự kiện cho hệ thống giao hàng. Mỗi dịch vụ có thể chạy độc lập, lưu dữ liệu riêng và giao tiếp qua mạng. Vì vậy, một thao tác ở cấp người dùng có thể thành công ở một số bước nhưng thất bại hoặc chưa rõ kết quả ở bước khác.

Đây là tình huống thành công một phần (partial success). Nó tạo ra trạng thái phân tán không đồng nhất: đơn hàng đã được tạo nhưng tồn kho chưa giữ; thanh toán đã được thu nhưng dịch vụ đơn hàng chưa nhận được xác nhận; event đã được publish nhưng consumer chưa cập nhật dữ liệu. Không thể giải quyết các tình huống này chỉ bằng cách kiểm tra HTTP status của request cuối cùng. Cần theo dõi trạng thái xuyên suốt, xác định bước nào đã có tác dụng, bước nào chưa hoàn tất, bước nào có kết quả chưa xác định và cách đưa hệ thống về một trạng thái nghiệp vụ hợp lệ.

Trong kiểm thử độ tin cậy, mục tiêu là chứng minh hệ thống xử lý đúng khi một thao tác đi qua nhiều dịch vụ nhưng chỉ một phần hoàn tất. Bài học này trình bày cách mô hình hóa luồng phân tán, nhận diện trạng thái giao dịch, thiết kế saga và compensation, sử dụng idempotency/outbox/inbox, xây dựng fault matrix và đối soát dữ liệu sau sự cố.

## 1. Vì sao thành công một phần xảy ra?

Trong một hệ thống đơn khối với một transaction database, nhiều cập nhật có thể được commit hoặc rollback trong cùng một transaction. Khi thao tác được tách qua nhiều service và nhiều datastore, một transaction cục bộ thường chỉ bảo vệ dữ liệu trong một service. Không có bảo đảm mặc định rằng mọi bước ở các service khác nhau cùng commit hoặc cùng rollback.

Một luồng có thể thất bại giữa chừng vì:

- Service sau không khả dụng hoặc phản hồi chậm.
- Request đến service đích nhưng response bị mất trên đường về.
- Client timeout trong khi service đích vẫn tiếp tục xử lý.
- Database commit thành công nhưng publish event thất bại.
- Event đã publish nhưng consumer không nhận hoặc xử lý lỗi.
- Consumer ghi dữ liệu thành công nhưng mất kết nối trước khi ack.
- Retry tạo request lặp hoặc tác dụng phụ trùng.
- Một service đã hoàn tất nhưng service khác không thể thực hiện compensation.
- Failover làm mất một phần dữ liệu chưa được replicate.
- Schema, policy hoặc trạng thái nghiệp vụ giữa các service không tương thích.

Điểm quan trọng là lỗi mạng không luôn cho biết thao tác thất bại. Nếu caller gửi request, server commit dữ liệu, nhưng response bị mất, caller chỉ biết rằng nó không nhận được kết quả. Trạng thái thực tế có thể đã hoàn tất. Đây là kết quả chưa xác định (unknown outcome), khác với lỗi chắc chắn xảy ra trước khi thao tác bắt đầu.

## 2. Mô hình một thao tác xuyên nhiều dịch vụ

### 2.1. Ví dụ luồng tạo đơn hàng

Một luồng đơn hàng có thể gồm:

1. Order service tạo đơn ở trạng thái PENDING.
2. Inventory service giữ hàng.
3. Payment service thực hiện authorization hoặc charge theo chính sách.
4. Order service chuyển đơn sang CONFIRMED.
5. Event OrderConfirmed được phát để shipping service tạo lệnh giao hàng.
6. Notification service gửi thông báo cho người mua.

Mỗi bước có thể nằm trong transaction cục bộ riêng. Sự cố sau bước 3 có thể để lại đơn PENDING, hàng đã giữ và tiền đã được authorize. Nếu hệ thống chỉ trả lỗi chung, người dùng và hệ thống vận hành không biết cần tiếp tục, hoàn tác hay đối soát.

### 2.2. Ranh giới transaction

Một transaction database thường bảo vệ tính nguyên tử trong một datastore. Khi thao tác gọi nhiều service, mỗi service có thể commit riêng:

| Bước | Service | Tác dụng cục bộ | Rủi ro nếu bước sau lỗi |
|---|---|---|---|
| 1 | Order | Tạo đơn PENDING | Đơn có thể tồn tại dù chưa giữ hàng |
| 2 | Inventory | Tạo reservation | Hàng có thể bị giữ dù đơn không xác nhận |
| 3 | Payment | Authorize hoặc charge | Có thể đã phát sinh nghĩa vụ thanh toán |
| 4 | Order | Chuyển CONFIRMED | Có thể không cập nhật được dù payment thành công |
| 5 | Event publisher | Phát OrderConfirmed | Consumer có thể chưa nhận |
| 6 | Shipping | Tạo shipment | Có thể chưa có lệnh giao dù đơn đã xác nhận |

Mỗi transaction cục bộ có thể thành công độc lập. Tính nhất quán toàn luồng phải được xây dựng bằng giao thức điều phối, event, retry, compensation và đối soát.

### 2.3. Phân biệt trạng thái kỹ thuật và trạng thái nghiệp vụ

HTTP 200 hoặc message ack chỉ mô tả một phần kết quả kỹ thuật. Trạng thái nghiệp vụ cần phản ánh điều gì đã xảy ra với đơn hàng, thanh toán, tồn kho hoặc yêu cầu của người dùng.

Ví dụ:

- Payment API trả timeout không có nghĩa là payment chưa được thực hiện.
- Consumer ack message không chứng minh tác dụng nghiệp vụ đã được ghi bền vững nếu ack sai thứ tự.
- Order service trả lỗi sau khi tạo đơn có thể khiến client gửi lại và tạo đơn trùng nếu thiếu idempotency.
- Một event được publish hai lần không nhất thiết gây lỗi nếu consumer xử lý idempotent, nhưng có thể gây tác dụng phụ trùng nếu không có deduplication.

Thiết kế và kiểm thử cần có trạng thái nghiệp vụ tường minh, có thể truy vấn và đối chiếu.

## 3. Các trạng thái kết quả cần mô hình hóa

Một thao tác phân tán không nên chỉ có hai trạng thái SUCCESS và FAILED. Tùy nghiệp vụ, có thể cần các trạng thái:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| RECEIVED | Hệ thống đã nhận yêu cầu | Xác thực và khởi tạo workflow |
| IN_PROGRESS | Các bước đang được thực hiện | Theo dõi tiến độ và deadline |
| SUCCEEDED | Tất cả bước bắt buộc đã đạt trạng thái hoàn tất | Trả kết quả cuối |
| FAILED_BEFORE_EFFECT | Thất bại trước khi tạo tác dụng nghiệp vụ | Có thể thử lại nếu request còn hợp lệ |
| PARTIALLY_COMPLETED | Một số bước đã tạo tác dụng, các bước khác chưa hoàn tất | Tiếp tục, bù trừ hoặc điều tra theo policy |
| COMPENSATING | Đang thực hiện các hành động bù trừ | Theo dõi kết quả từng compensation |
| COMPENSATED | Các tác dụng đã thực hiện được bù trừ theo nghiệp vụ | Đóng workflow với kết quả đã hoàn tác |
| UNKNOWN | Chưa xác định được một hoặc nhiều kết quả | Tra cứu nguồn có thẩm quyền trước khi retry |
| MANUAL_REVIEW | Không thể tự động quyết định an toàn | Chuyển cho người có thẩm quyền |

Không phải mọi hệ thống cần đúng các tên trạng thái này. Điều cần thiết là định nghĩa đủ trạng thái để không nhầm một thao tác đang dở hoặc chưa rõ kết quả với thất bại hoàn toàn.

### 3.1. Trạng thái phải có chủ sở hữu và thời điểm

Mỗi workflow nên có:

- Workflow ID duy nhất.
- Business key như order ID hoặc payment reference.
- Trạng thái tổng thể và trạng thái từng bước.
- Service chịu trách nhiệm cho từng bước.
- Thời điểm bắt đầu, cập nhật và deadline.
- Attempt number và correlation ID.
- Idempotency key hoặc operation ID.
- Kết quả response, error category và trạng thái chưa xác định nếu có.
- Compensation đã chạy, đang chạy hoặc thất bại.

Nếu chỉ lưu trạng thái cuối trong một service, các service khác có thể không biết workflow đang dở. Lưu lịch sử chuyển trạng thái hoặc event log giúp điều tra và khôi phục sau restart.

## 4. Nhận diện unknown outcome

### 4.1. Timeout không đồng nghĩa với rollback

Xét một request charge payment:

1. Order service gửi yêu cầu charge.
2. Payment service nhận và gửi request đến cổng thanh toán.
3. Cổng thanh toán charge thành công.
4. Payment service ghi kết quả thành công vào database.
5. Response từ Payment service bị mất.
6. Order service timeout và không biết payment đã thành công hay chưa.

Nếu Order service gửi lại một yêu cầu charge mới, khách hàng có thể bị charge hai lần. Nếu Order service đánh dấu payment thất bại và bỏ qua, đơn hàng có thể ở trạng thái sai dù tiền đã bị thu.

Kết quả đúng là UNKNOWN cho đến khi truy vấn được trạng thái payment bằng cùng operation ID hoặc idempotency key.

### 4.2. Cách xử lý trạng thái chưa xác định

Một quy trình an toàn:

1. Không tạo operation mới ngay lập tức.
2. Tra cứu trạng thái theo idempotency key, transaction ID hoặc provider reference.
3. Nếu đã hoàn tất, cập nhật workflow theo kết quả có thẩm quyền.
4. Nếu chắc chắn chưa có tác dụng, retry cùng operation identity theo hợp đồng.
5. Nếu provider không thể xác định, giữ trạng thái UNKNOWN và chuyển sang reconciliation hoặc manual review.

Không dùng một timeout ngắn làm bằng chứng rằng service đích chưa commit. Cần biết điểm commit, chính sách retry và khả năng tra cứu trạng thái của dependency.

## 5. Saga: điều phối một workflow nhiều bước

Saga là một chuỗi transaction cục bộ, mỗi transaction có thể phát sinh một hành động bù trừ (compensating action) nếu workflow không thể tiếp tục theo kế hoạch. Saga giúp quản lý tính nhất quán nghiệp vụ trong hệ thống phân tán mà không cần một transaction database duy nhất bao phủ tất cả service.

### 5.1. Choreography

Trong choreography, các service phản ứng với event do service khác phát ra. Không có một coordinator trung tâm điều khiển từng bước.

Ví dụ:

1. Order service phát OrderCreated.
2. Inventory service nhận event, giữ hàng và phát InventoryReserved.
3. Payment service nhận InventoryReserved, thực hiện payment và phát PaymentAuthorized.
4. Order service nhận PaymentAuthorized và xác nhận đơn.
5. Shipping service nhận OrderConfirmed và tạo shipment.

Ưu điểm:

- Các service ít phụ thuộc trực tiếp vào coordinator.
- Luồng event có thể mở rộng theo domain.
- Mỗi service sở hữu transaction và dữ liệu của mình.

Rủi ro:

- Khó nhìn toàn bộ workflow nếu event và subscription phân tán.
- Vòng lặp event hoặc dependency vòng có thể khó phát hiện.
- Retry và duplicate delivery cần được xử lý ở từng consumer.
- Khó xác định owner khi một bước không phát event tiếp theo.
- Trạng thái tổng thể có thể cần projection hoặc process manager riêng.

Kiểm thử choreography cần xác minh event được phát đúng, consumer xử lý idempotent, workflow không bị kẹt và có thể tái dựng trạng thái từ event hoặc ledger.

### 5.2. Orchestration

Trong orchestration, một coordinator hoặc workflow engine điều khiển thứ tự các bước. Coordinator gửi command, nhận kết quả và quyết định bước tiếp theo hoặc compensation.

Ví dụ:

1. Coordinator yêu cầu tạo đơn.
2. Coordinator yêu cầu giữ hàng.
3. Coordinator yêu cầu authorize payment.
4. Coordinator yêu cầu xác nhận đơn.
5. Coordinator kết thúc workflow.

Ưu điểm:

- Có một nơi thể hiện trạng thái workflow.
- Dễ xác định bước tiếp theo và deadline.
- Có thể quan sát rõ lỗi và compensation.

Rủi ro:

- Coordinator trở thành dependency quan trọng.
- Restart coordinator có thể làm mất tiến độ nếu state không bền vững.
- Retry command có thể tạo tác dụng phụ lặp nếu service đích không idempotent.
- Một coordinator tập trung có thể tạo bottleneck.

Kiểm thử orchestration cần restart coordinator giữa các bước, khôi phục state và xác minh không bỏ qua hoặc lặp một bước không an toàn.

### 5.3. Chọn mô hình

Không có mô hình đúng cho mọi hệ thống. Chọn theo độ phức tạp workflow, số service, khả năng quan sát, quyền sở hữu domain và yêu cầu điều phối. Dù dùng choreography hay orchestration, cần có workflow identity, trạng thái bền vững, idempotency, retry policy và quy trình xử lý unknown outcome.

## 6. Compensation không phải rollback vật lý

Rollback database có thể đưa một transaction chưa commit về trạng thái trước đó. Compensation là một hành động nghiệp vụ mới nhằm bù trừ tác dụng đã xảy ra.

Ví dụ:

- Inventory reserve thành công; compensation là release reservation.
- Payment authorization thành công; compensation là void authorization.
- Payment capture thành công; compensation có thể là refund, không phải xóa giao dịch charge.
- Shipment đã tạo; compensation có thể là cancel shipment nếu nhà vận chuyển còn cho phép.
- Email đã gửi; thường không thể thu hồi email, chỉ có thể gửi thông báo sửa sai.

Compensation không luôn đưa thế giới về trạng thái ban đầu. Một refund tạo thêm một giao dịch mới; một shipment đã rời kho có thể không hủy được. Vì vậy, phải định nghĩa compensation theo nghiệp vụ, không giả định mọi bước đều có thể hoàn tác hoàn toàn.

### 6.1. Compensation có thể thất bại

Nếu Payment service đang lỗi, yêu cầu refund có thể thất bại. Khi đó workflow không được đánh dấu COMPENSATED. Cần ghi compensation pending, retry có giới hạn, theo dõi deadline và chuyển manual review khi vượt chính sách.

### 6.2. Compensation cần idempotency

Một compensation có thể được gửi nhiều lần do timeout hoặc worker restart. Dùng compensation ID ổn định và idempotency key để tránh refund hoặc release reservation lặp.

### 6.3. Thứ tự bù trừ

Thông thường, compensation chạy theo thứ tự ngược với các bước đã hoàn tất, nhưng quy tắc phụ thuộc nghiệp vụ. Ví dụ, nếu đã tạo shipment sau khi thanh toán, có thể phải hủy shipment trước rồi mới hoàn tiền. Một số compensation có thể chạy song song nếu không phụ thuộc nhau; cần định nghĩa rõ điều kiện và xử lý khi một nhánh thất bại.

## 7. Idempotency và deduplication

Idempotency là tính chất khi thực hiện cùng một thao tác nhiều lần với cùng identity, kết quả nghiệp vụ cuối không bị nhân đôi. Nó rất quan trọng khi caller không biết request trước đã được xử lý hay chưa.

### 7.1. Idempotency key

Caller tạo một key ổn định cho một thao tác nghiệp vụ và gửi lại cùng key khi retry. Service đích lưu key cùng kết quả hoặc trạng thái operation.

Một thiết kế cần xác định:

- Phạm vi duy nhất của key: tenant, operation type hay toàn hệ thống.
- Thời hạn lưu key và kết quả.
- Cách xử lý hai request đồng thời cùng key.
- Điều gì xảy ra nếu cùng key nhưng payload khác.
- Cách khôi phục key store sau failover.
- Cách trả lại kết quả cũ cho request retry.

Không tạo key mới cho mỗi lần retry. Nếu mỗi lần thử dùng key mới, service đích có thể coi đó là các thao tác độc lập.

### 7.2. Deduplication phía consumer

Message broker thường có thể giao lại message. Consumer cần lưu event ID hoặc message ID đã xử lý cùng kết quả bền vững. Việc ghi dữ liệu nghiệp vụ và đánh dấu message đã xử lý cần được bảo vệ bằng transaction cục bộ hoặc một cơ chế tương đương.

Nếu consumer ack trước khi commit dữ liệu, message có thể mất khi process crash. Nếu commit dữ liệu rồi crash trước ack, message có thể được giao lại. Deduplication giúp lần giao lại không tạo tác dụng phụ trùng.

### 7.3. Idempotency không giải quyết mọi xung đột

Idempotency ngăn lặp cùng một operation identity. Nó không tự giải quyết hai thao tác khác nhau cùng cập nhật một tài nguyên, thứ tự event sai hoặc hai service có quy tắc nghiệp vụ mâu thuẫn. Cần thêm concurrency control, versioning, invariant và reconciliation.

## 8. Transactional outbox và inbox

### 8.1. Vấn đề dual write

Một service thường cần ghi database và phát event. Nếu ghi database thành công nhưng publish event thất bại, service khác không biết thay đổi đã xảy ra. Nếu publish event trước rồi database rollback, consumer có thể nhận event cho một thay đổi không tồn tại.

Đây là vấn đề dual write: hai hệ thống độc lập không được cập nhật nguyên tử bằng một transaction cục bộ thông thường.

### 8.2. Outbox pattern

Trong outbox pattern, service ghi dữ liệu nghiệp vụ và một bản ghi outbox trong cùng transaction database. Một publisher riêng đọc outbox và gửi event đến broker. Sau khi publish, publisher đánh dấu hoặc checkpoint trạng thái gửi.

Lợi ích:

- Dữ liệu nghiệp vụ và ý định phát event được commit cùng nhau.
- Nếu publisher dừng, event còn trong outbox để gửi lại.
- Có thể khôi phục publisher sau restart.

Giới hạn:

- Publisher có thể gửi event rồi crash trước khi đánh dấu đã gửi, dẫn đến publish trùng.
- Outbox có thể tăng không giới hạn nếu publisher bị kẹt.
- Cần quản lý ordering, retention, cleanup và monitoring.

Do đó consumer vẫn cần idempotency/deduplication. Outbox giảm nguy cơ mất event nhưng không tự bảo đảm exactly-once end-to-end.

### 8.3. Inbox pattern

Inbox lưu event đã nhận hoặc đã xử lý ở phía consumer. Consumer có thể kiểm tra event ID trước khi áp dụng tác dụng nghiệp vụ. Ghi inbox và dữ liệu nghiệp vụ trong cùng transaction cục bộ giúp xử lý delivery lặp an toàn.

Kiểm thử cần tạo crash ở các điểm:

- Sau khi nhận message nhưng trước khi ghi inbox.
- Sau khi ghi inbox nhưng trước khi cập nhật dữ liệu.
- Sau khi cập nhật dữ liệu nhưng trước khi ack.
- Sau khi ack nhưng trước khi commit nếu implementation sai thứ tự.

Mục tiêu là chứng minh không mất event đã được nhận theo hợp đồng và không áp dụng tác dụng phụ nhiều lần.

## 9. Eventual consistency và read-your-writes

Trong nhiều hệ thống, dữ liệu được cập nhật bất đồng bộ. Một service có thể đã commit nhưng read model hoặc replica chưa bắt kịp. Đây là eventual consistency nếu hệ thống hội tụ sau khi các event được xử lý và không còn lỗi.

Các câu hỏi cần định nghĩa:

- Người dùng đọc ngay sau khi ghi có phải thấy dữ liệu mới không?
- Có chấp nhận trạng thái PENDING trong một khoảng thời gian không?
- Thời gian hội tụ tối đa là bao lâu?
- Nếu event bị trễ hoặc thất bại, cơ chế repair nào chạy?
- Khi một service không thể truy cập, hệ thống trả dữ liệu stale hay báo chưa sẵn sàng?

Read-your-writes là yêu cầu người dùng nhìn thấy thay đổi của chính mình sau khi ghi, trong phạm vi được định nghĩa. Có thể thực hiện bằng cách đọc từ primary, dùng version token hoặc chờ projection bắt kịp. Không nên tuyên bố strong consistency nếu hệ thống thực tế chỉ hội tụ sau một khoảng thời gian.

## 10. Xây dựng fault matrix cho partial success

Một fault matrix liệt kê điểm có thể lỗi và trạng thái mong đợi sau lỗi.

| Điểm lỗi | Tác dụng có thể đã xảy ra | Trạng thái cần xác định | Hành động mong đợi |
|---|---|---|---|
| Trước khi Order commit | Chưa có đơn | FAILED_BEFORE_EFFECT | Có thể retry theo cùng request identity |
| Sau Order commit, trước Inventory | Đơn PENDING tồn tại | PARTIALLY_COMPLETED | Resume workflow hoặc hủy đơn theo policy |
| Inventory commit, response mất | Reservation có thể đã tạo | UNKNOWN | Tra cứu reservation theo operation ID |
| Payment charge thành công, response mất | Tiền có thể đã bị thu | UNKNOWN | Tra cứu provider reference trước retry |
| Payment thành công, Order update lỗi | Payment đã hoàn tất | PARTIALLY_COMPLETED | Resume Order hoặc compensation theo policy |
| Database commit, event publish lỗi | Dữ liệu đã đổi, event chưa phát | PARTIALLY_COMPLETED | Publisher gửi lại từ outbox |
| Event publish, publisher crash trước checkpoint | Event có thể đã được gửi | UNKNOWN ở publisher | Publish lại; consumer deduplicate |
| Consumer commit, ack mất | Tác dụng đã xảy ra | UNKNOWN ở broker | Redelivery an toàn nhờ inbox/idempotency |
| Compensation timeout | Bù trừ có thể đã xảy ra | UNKNOWN | Tra cứu trạng thái compensation |
| Coordinator restart | Các bước trước có thể đã commit | IN_PROGRESS/UNKNOWN | Khôi phục workflow state bền vững |

Với mỗi dòng, ghi rõ nguồn dữ liệu có thẩm quyền và phép kiểm tra để phân biệt “chưa xảy ra” với “đã xảy ra nhưng response mất”.

## 11. Thiết kế kiểm thử end-to-end

### 11.1. Chuẩn bị dữ liệu và quan sát

Tạo các giao dịch thử có business key, workflow ID, idempotency key và event ID duy nhất. Ghi baseline:

- Trạng thái ban đầu ở từng service.
- Số reservation, payment, order và shipment.
- Outbox/inbox state.
- Queue depth, consumer offset và retry count.
- Thời gian xử lý mỗi bước.
- Các invariant nghiệp vụ.

Dùng correlation ID xuyên suốt request và event. Mỗi service nên ghi service name, operation, workflow ID, attempt, trạng thái và timestamp. Không đưa secret hoặc dữ liệu nhạy cảm vào log.

### 11.2. Tạo fault tại từng ranh giới

Thử riêng các điểm:

1. Trước khi service đích nhận request.
2. Sau khi service đích nhận nhưng trước transaction.
3. Sau commit nhưng trước response.
4. Sau publish nhưng trước checkpoint.
5. Sau consumer commit nhưng trước ack.
6. Trong lúc compensation.
7. Khi coordinator hoặc worker restart.

Có thể dùng network fault injection, process termination trong môi trường test, proxy delay, broker pause hoặc database failover. Ghi rõ fault được áp dụng ở đâu và thời điểm nào.

### 11.3. Xác minh trạng thái từng service

Sau mỗi fault:

- Truy vấn trạng thái order.
- Truy vấn reservation và trạng thái release.
- Truy vấn payment authorization/charge/refund.
- Kiểm tra outbox/inbox và broker event.
- Kiểm tra shipment hoặc tác dụng phụ tiếp theo.
- Xác minh workflow state và attempt history.

Không dựa riêng vào response của caller. Caller có thể timeout trong khi service đích đã commit.

### 11.4. Thử retry và restart

Gửi lại cùng thao tác với cùng idempotency key. Restart service hoặc worker ở các điểm đã chọn. Xác minh:

- Không tạo order trùng.
- Không giữ hàng hai lần.
- Không charge hai lần.
- Event được phát lại an toàn.
- Consumer không áp dụng event hai lần.
- Workflow tiếp tục từ trạng thái bền vững.
- Compensation không chạy lặp gây tác dụng phụ.

### 11.5. Đối soát cuối cùng

Sau khi workflow kết thúc, kiểm tra:

- Mọi order có trạng thái cuối hợp lệ.
- Payment và order status khớp nhau.
- Reservation đã được giữ hoặc giải phóng theo kết quả.
- Không có event bị thiếu hoặc xử lý lặp.
- Không còn workflow quá hạn ở IN_PROGRESS hoặc UNKNOWN mà không có owner.
- Các outbox, inbox, retry và DLQ có trạng thái hợp lệ.
- Các invariant nghiệp vụ được giữ.

## 12. Đo lường độ tin cậy của workflow phân tán

Ngoài SLI ở từng service, cần đo kết quả ở cấp workflow:

| Chỉ số | Ý nghĩa |
|---|---|
| Workflow completion rate | Tỷ lệ workflow đạt trạng thái cuối hợp lệ |
| Partial completion rate | Tỷ lệ workflow dừng ở trạng thái đã có một phần tác dụng |
| Unknown outcome count | Số workflow có một hoặc nhiều bước chưa xác định |
| Compensation success rate | Tỷ lệ compensation hoàn tất theo policy |
| Compensation duration | Thời gian từ khi bắt đầu đến khi bù trừ hoàn tất |
| Workflow age | Tuổi workflow chưa có trạng thái cuối |
| Step retry count | Số lần thử lại theo từng bước |
| Duplicate suppression count | Số lần deduplication ngăn tác dụng phụ lặp |
| Outbox lag | Độ trễ từ commit đến publish |
| Consumer lag | Độ trễ xử lý event ở consumer |
| Reconciliation backlog | Số giao dịch cần đối soát |

Định nghĩa mẫu số rõ ràng. Ví dụ, completion rate nên tính trên các workflow đã đủ thời gian để hoàn tất hoặc dùng phân tích thời gian đến hoàn tất; không loại các workflow quá hạn chỉ vì chúng chưa kết thúc.

Theo dõi phân vị thời gian hoàn tất, không chỉ trung bình. Một số workflow có thể bị kẹt lâu do dependency hoặc compensation không thành công.

## 13. Ví dụ: đặt hàng với payment và inventory

Giả sử người dùng tạo đơn hàng 2 sản phẩm:

1. Order service tạo đơn ORD-501 ở trạng thái PENDING.
2. Inventory service giữ 2 sản phẩm và trả reservation RES-501.
3. Payment service gửi charge với idempotency key PAY-501.
4. Payment provider charge thành công nhưng response về Payment service bị timeout.
5. Payment service ghi kết quả provider sau khi truy vấn lại trạng thái.
6. Order service chuyển đơn sang CONFIRMED và outbox phát OrderConfirmed.

Trong một lượt fault injection khác, bước 4 có thể trả timeout và không thể truy vấn provider ngay. Workflow phải chuyển sang UNKNOWN, giữ reservation trong thời hạn hợp lý và không gửi một charge mới bằng key khác. Reconciliation worker truy vấn provider theo PAY-501:

- Nếu charge đã thành công, workflow tiếp tục xác nhận đơn.
- Nếu charge chưa xảy ra, workflow có thể retry theo cùng idempotency key.
- Nếu provider không xác định được, workflow giữ trạng thái cần điều tra; không giả định thành công hoặc thất bại.

Nếu sau khi payment thành công, Order service không thể commit CONFIRMED, hệ thống có thể tiếp tục retry bước cập nhật order. Nếu chính sách yêu cầu hủy đơn, compensation có thể void authorization hoặc refund charge tùy trạng thái payment. Inventory reservation chỉ được release sau khi xác định rõ đơn không tiếp tục.

Kiểm thử phải chứng minh:

- Một order ID không tạo nhiều order do retry.
- Một payment key không tạo nhiều charge.
- Reservation chỉ được giữ hoặc giải phóng theo workflow state.
- Event OrderConfirmed được phát ít nhất một lần và consumer xử lý idempotent.
- Workflow không đóng khi còn unknown outcome.
- Mọi compensation có ID, trạng thái và kết quả tra cứu.

## 14. Các lỗi thiết kế thường gặp

- **Coi timeout là thất bại chắc chắn:** service đích có thể đã commit.
- **Retry bằng identity mới:** tạo giao dịch hoặc tác dụng phụ trùng.
- **Chỉ lưu trạng thái cuối:** không thể tái dựng bước nào đã hoàn tất.
- **Không có workflow timeout:** trạng thái PARTIALLY_COMPLETED tồn tại vô thời hạn.
- **Compensation được coi như rollback:** một số tác dụng không thể đảo ngược hoàn toàn.
- **Không idempotent compensation:** retry refund hoặc release gây sai lệch.
- **Publish event ngoài transaction mà không outbox:** database commit nhưng event bị mất.
- **Ack trước khi ghi bền vững:** message có thể mất sau crash.
- **Không deduplicate consumer:** redelivery tạo tác dụng phụ lặp.
- **Không có reconciliation:** unknown outcome bị bỏ quên.
- **Chỉ kiểm tra từng service riêng:** không phát hiện trạng thái toàn workflow không đồng nhất.
- **Đóng workflow quá sớm:** còn backlog hoặc compensation pending.
- **Không quản lý event ordering:** trạng thái cũ ghi đè trạng thái mới.
- **Không theo dõi workflow age:** giao dịch bị kẹt không được phát hiện.

## 15. Checklist cho báo cáo kiểm thử

| Nhóm | Câu hỏi xác minh |
|---|---|
| Workflow | Có workflow ID, business key và trạng thái từng bước không? |
| Transaction boundary | Mỗi service commit ở đâu; tác dụng nào đã xảy ra trước fault? |
| Unknown outcome | Timeout được tra cứu từ nguồn có thẩm quyền trước retry chưa? |
| Saga | Choreography/orchestration, timeout và điều kiện kết thúc có rõ không? |
| Compensation | Hành động bù trừ có đúng nghiệp vụ, idempotent và có thể theo dõi không? |
| Idempotency | Retry cùng key có trả lại kết quả và tránh tác dụng phụ trùng không? |
| Outbox/inbox | Commit, publish, receive, apply và ack có an toàn qua crash không? |
| Eventual consistency | Thời gian hội tụ và hành vi read-your-writes có được định nghĩa không? |
| Fault matrix | Đã thử lỗi trước/sau commit, response loss, publish, ack và compensation chưa? |
| Data correctness | Order, payment, inventory, event và shipment có khớp không? |
| Observability | Log, trace, metric liên kết được theo workflow ID không? |
| Recovery | Workflow quá hạn, UNKNOWN, retry và reconciliation backlog có owner không? |

## 16. Mẫu kết luận

**Phạm vi workflow:** [nghiệp vụ, service tham gia, datastore, broker và dependency].

**Điểm fault:** [service/bước, trước hay sau commit, request/response/event bị ảnh hưởng].

**Trạng thái quan sát:** [trạng thái từng service và trạng thái workflow tổng thể].

**Unknown outcome:** [các operation chưa xác định và nguồn đã dùng để tra cứu].

**Retry/idempotency:** [key, attempt, kết quả deduplication và tác dụng phụ].

**Compensation:** [hành động, thứ tự, trạng thái, thời lượng và kết quả].

**Event consistency:** [outbox/inbox, publish, consumer lag, duplicate và ordering].

**Đối soát:** [business key, transaction ID, invariant, dữ liệu thiếu/trùng và repair].

**SLI/SLO:** [workflow completion, partial completion, unknown count và thời gian hoàn tất].

**Kết luận:** [tiêu chí đạt/không đạt, trạng thái còn tồn, owner và bước tiếp theo].

## 17. Ghi nhớ

Khi một thao tác đi qua nhiều service, mỗi service có thể commit riêng nên một lỗi ở giữa luồng có thể để lại thành công một phần. Timeout không chứng minh thao tác chưa xảy ra; cần phân biệt FAILED_BEFORE_EFFECT với UNKNOWN. Workflow phải có trạng thái bền vững, identity ổn định, retry an toàn và cách tra cứu kết quả.

Saga giúp điều phối các transaction cục bộ; compensation tạo hành động nghiệp vụ bù trừ chứ không phải rollback vật lý. Idempotency, outbox và inbox giúp xử lý retry, publish và redelivery an toàn hơn nhưng vẫn cần reconciliation. Kiểm thử cần tạo fault ở từng ranh giới trước/sau commit, response, publish, ack và compensation; sau đó đối soát dữ liệu từ nguồn có thẩm quyền. Chỉ khi mọi bước có trạng thái rõ, tác dụng phụ không bị nhân đôi và workflow đạt kết quả nghiệp vụ hợp lệ, ta mới có bằng chứng rằng hệ thống xử lý đúng thành công một phần.
