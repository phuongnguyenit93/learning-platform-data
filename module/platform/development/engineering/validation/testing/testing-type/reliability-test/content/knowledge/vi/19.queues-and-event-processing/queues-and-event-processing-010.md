# Đối chiếu số message được nhận với số nghiệp vụ hoàn tất

## Mục tiêu bài học

Trong hệ thống xử lý sự kiện, số message broker giao đến consumer không đồng nghĩa với số nghiệp vụ đã hoàn tất. Một message có thể được giao nhiều lần; nhiều message có thể cùng mô tả một nghiệp vụ; một message có thể tạo nhiều tác vụ con; hoặc một nghiệp vụ chỉ hoàn tất sau khi nhiều message từ các nguồn khác nhau được xử lý. Consumer cũng có thể xác nhận message trước khi side effect nghiệp vụ được commit, hoặc đã commit dữ liệu nhưng mất kết nối trước khi xác nhận. Nếu chỉ so sánh tổng số message nhận với tổng số response thành công, nhóm có thể bỏ sót nghiệp vụ chưa hoàn tất, đếm trùng, message bị cách ly hoặc side effect chưa được đối soát.

Bài học này hướng dẫn xây dựng phép đối chiếu có thể kiểm chứng giữa message được nhận và nghiệp vụ hoàn tất. Trọng tâm là xác định đơn vị đếm, mô hình quan hệ giữa message và business operation, trạng thái vòng đời, quy tắc deduplication và idempotency, xử lý retry/replay/DLQ, chọn nguồn dữ liệu có thẩm quyền, rồi đối soát các operation đã accepted với kết quả cuối. Mục tiêu là chứng minh mỗi yêu cầu nghiệp vụ được giải thích đầy đủ: đã hoàn tất đúng, thất bại cuối, bị hủy, còn chờ hoặc chưa rõ kết quả.

Sau bài học, bạn có thể:

- Phân biệt message delivery, message receipt, broker acknowledgement và business completion.
- Xác định message ID, event ID, correlation ID, idempotency key và business operation ID.
- Giải thích quan hệ một-một, một-nhiều và nhiều-một giữa message với nghiệp vụ.
- Thiết kế trạng thái và phép đếm không cộng trùng retry hoặc redelivery.
- Đối chiếu accepted, completed, rejected, failed, pending, expired và unknown.
- Xử lý fan-out, fan-in, batch, event aggregation và workflow nhiều bước.
- Dùng inbox/outbox, transaction boundary và idempotency để bảo vệ kết quả.
- Đối soát message bị trễ, DLQ, replay, poison message và partition lag.
- Xây dựng query, invariant và báo cáo reconciliation có thể chạy lại.
- Đánh giá dữ liệu, tài nguyên, SLI/SLO và thời gian phục hồi trong fault test.

## 1. Vì sao phải đối chiếu message với nghiệp vụ?

Message broker quản lý việc chuyển giao message. Ứng dụng quản lý ý nghĩa nghiệp vụ của message. Hai lớp có vòng đời và đơn vị đếm khác nhau.

Ví dụ, một hệ thống nhận yêu cầu đặt hàng. API ghi nhận yêu cầu và phát sự kiện OrderRequested. Consumer nhận message, kiểm tra tồn kho, tạo reservation, gọi payment service, cập nhật đơn hàng rồi phát OrderConfirmed. Trong quá trình đó:

- Broker có thể giao OrderRequested nhiều lần nếu consumer xử lý xong nhưng chưa commit acknowledgement.
- Consumer có thể nhận message và ghi inbox nhưng chưa xử lý nghiệp vụ.
- Một message có thể tạo nhiều reservation hoặc tác vụ gửi thông báo.
- Payment provider có thể đã xử lý giao dịch dù response timeout.
- Đơn hàng có thể ở trạng thái PENDING hoặc PAYMENT_UNKNOWN, chưa phải hoàn tất.
- Consumer có thể ack message sau khi chỉ enqueue tác vụ nội bộ, trong khi nghiệp vụ còn đang chờ.
- Một message bị đưa vào dead-letter queue nhưng vẫn cần có kết quả cuối hoặc quyết định vận hành.

Do đó, phép đếm “100.000 message đã nhận” không chứng minh có 100.000 đơn hàng hoàn tất. Cần nối message với business operation và trạng thái cuối của operation.

### 1.1 Bốn khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Bằng chứng thường dùng |
|---|---|---|
| Message delivered | Broker giao message đến consumer | Delivery tag, offset, partition, receive log |
| Message received/recorded | Ứng dụng đã nhận và ghi nhận message theo contract | Inbox/receipt record, message ID |
| Message acknowledged | Consumer đã xác nhận với broker theo semantics của broker | Ack/commit offset, consumer offset |
| Business operation completed | Kết quả nghiệp vụ đã đạt trạng thái cuối hợp lệ | Business record, transaction ID, invariant, external confirmation |

Một message có thể đã được ack nhưng business operation chưa hoàn tất nếu consumer ack sau khi đẩy công việc sang một queue khác. Điều này có thể hợp lệ nếu contract của tầng hiện tại chỉ là “đã chuyển giao bền vững”. Khi đó phải tiếp tục đối chiếu ở queue downstream; không được báo nghiệp vụ cuối cùng đã hoàn tất.

Ngược lại, business transaction có thể đã commit nhưng consumer chưa ack. Broker sẽ giao lại message, và consumer phải nhận diện lần xử lý lặp để không tạo side effect thứ hai.

### 1.2 Định nghĩa “hoàn tất” theo nghiệp vụ

Trạng thái hoàn tất phải được định nghĩa trước khi đo. Ví dụ:

- Đơn hàng: order record đã commit, các điều kiện bắt buộc được xác minh và trạng thái đạt CONFIRMED.
- Thanh toán: provider đã xác nhận kết quả và payment ledger nội bộ phản ánh đúng.
- Gửi thông báo: nhà cung cấp đã nhận yêu cầu theo contract; không nhất thiết có nghĩa người nhận đã đọc email.
- Đồng bộ dữ liệu: bản ghi đích đã được cập nhật đến version/watermark yêu cầu.
- Báo cáo: artifact đã được tạo, lưu bền vững và kiểm tra được.

Không dùng một trạng thái chung như SUCCESS nếu nó có ý nghĩa khác nhau ở các bước. Hãy phân biệt “message handled”, “operation accepted”, “side effect submitted” và “business completed”.

## 2. Xác định đơn vị đếm và định danh

Sai đơn vị đếm là nguyên nhân phổ biến nhất khiến reconciliation báo thiếu hoặc thừa. Trước khi viết query, cần xác định các ID và quan hệ.

### 2.1 Các loại ID

| ID | Phạm vi | Mục đích |
|---|---|---|
| message_id | Một message cụ thể | Nhận diện message qua delivery/retry |
| event_id | Một sự kiện logic được phát | Deduplicate cùng một event |
| business_operation_id | Một yêu cầu nghiệp vụ | Đếm một lần cho nghiệp vụ |
| idempotency_key | Một ý định thao tác từ client hoặc producer | Ngăn thao tác gây side effect lặp |
| correlation_id | Một hành trình hoặc chuỗi liên quan | Nối log/trace giữa các service |
| causation_id | Message/sự kiện gây ra sự kiện hiện tại | Truy vết nguồn phát sinh |
| delivery_attempt_id | Một lần broker giao message | Phân biệt redelivery |
| batch_id | Một nhóm công việc | Đối chiếu batch và phần tử |
| child_operation_id | Một tác vụ con | Theo dõi fan-out hoặc workflow |

Không dùng message_id làm business key nếu cùng một nghiệp vụ có thể được biểu diễn bởi nhiều message. Cũng không dùng correlation_id làm idempotency key nếu một correlation bao gồm nhiều thao tác độc lập.

### 2.2 Một message có thể tương ứng nhiều nghiệp vụ

Ví dụ một message BulkImportRequested chứa 500 bản ghi. Consumer có thể tạo 500 business operation con. Nếu chỉ đếm message, hệ thống có 1 message nhận nhưng tối đa 500 kết quả nghiệp vụ. Cần bảng mapping từ message_id hoặc batch_id sang từng child_operation_id.

### 2.3 Nhiều message có thể tương ứng một nghiệp vụ

Ví dụ một đơn hàng cần InventoryReserved, PaymentAuthorized và AddressValidated. Mỗi event đến từ một service. Nghiệp vụ chỉ hoàn tất khi tất cả điều kiện bắt buộc được thỏa. Không cộng ba message thành ba đơn hàng hoàn tất.

### 2.4 Message trùng không phải nghiệp vụ trùng

Broker có thể giao cùng message nhiều lần. Nếu message_id giữ nguyên, các lần giao là nhiều delivery attempt của một message logic. Nếu producer retry publish và tạo message ID mới cho cùng ý định nghiệp vụ, cần business_operation_id hoặc idempotency_key để nhận diện cùng operation.

Reconciliation phải báo riêng:

- số delivery attempt;
- số message ID duy nhất;
- số event ID duy nhất;
- số business operation duy nhất;
- số operation có nhiều delivery hoặc event;
- số side effect thực tế.

## 3. Mô hình vòng đời message và business operation

Một mô hình trạng thái rõ giúp tránh coi mọi message đã nhận là đã hoàn tất.

### 3.1 Vòng đời message

Một message có thể đi qua:

1. PUBLISHED: producer phát message.
2. AVAILABLE: broker lưu và sẵn sàng giao.
3. DELIVERED: broker giao đến consumer.
4. RECEIVED: consumer ghi nhận message.
5. PROCESSING: consumer đang xử lý.
6. ACKNOWLEDGED: broker đã nhận acknowledgement hoặc offset commit.
7. RETRIED: message được giao lại hoặc retry theo policy.
8. DEAD_LETTERED: message được chuyển sang DLQ.
9. EXPIRED: message hết retention/deadline theo chính sách.
10. DISCARDED: message được loại bỏ theo quyết định có audit.

Các trạng thái có thể khác nhau tùy broker. Ví dụ Kafka dùng offset commit thay vì ack từng message theo cách của một số queue khác. Mô hình cần phản ánh semantics thực tế.

### 3.2 Vòng đời business operation

Một operation có thể có:

- REQUESTED: yêu cầu nghiệp vụ được tạo.
- ACCEPTED: hệ thống đã nhận trách nhiệm xử lý theo contract.
- PENDING: đang chờ các bước hoặc dependency.
- IN_PROGRESS: đang thực hiện.
- COMPLETED: đã đạt điều kiện hoàn tất.
- FAILED_FINAL: thất bại cuối, không còn retry tự động.
- REJECTED: không được chấp nhận ngay từ đầu.
- CANCELLED: bị hủy hợp lệ.
- EXPIRED: quá deadline và được xử lý theo policy.
- UNKNOWN: chưa xác định được kết quả cuối.
- COMPENSATING / COMPENSATED: đang hoặc đã thực hiện bù trừ cho side effect trước đó.

Không phải mọi operation đều cần mọi trạng thái. Quan trọng là các trạng thái phải có quy tắc chuyển tiếp và định nghĩa rõ.

### 3.3 Phân biệt accepted với completed

ACCEPTED thường có nghĩa hệ thống đã ghi bền vững yêu cầu hoặc message và sẽ tiếp tục xử lý. Nó không có nghĩa nghiệp vụ đã hoàn tất.

Ví dụ API trả 202 Accepted sau khi ghi outbox. Nếu consumer chưa xử lý, operation vẫn PENDING. Báo cáo cần thể hiện accepted count và completed count riêng, cùng tuổi của pending operation.

## 4. Các quan hệ cardinality giữa message và nghiệp vụ

Trước khi đối chiếu số lượng, xác định cardinality của từng luồng.

| Quan hệ | Ví dụ | Cách đếm |
|---|---|---|
| Một message → một operation | Event xác nhận một đơn | Một operation ID duy nhất |
| Một message → nhiều operation | Bulk import hoặc batch | Đếm từng child operation theo manifest |
| Nhiều message → một operation | Workflow cần nhiều điều kiện | Đếm operation sau khi mọi prerequisite hoàn tất |
| Một operation → nhiều message | Một đơn phát nhiều event | Đếm một operation, theo dõi riêng event |
| Nhiều message → nhiều operation | Fan-out theo tenant/partition | Dùng mapping và khóa nghiệp vụ |
| Message không tạo operation | Telemetry, invalid event, control message | Phân loại riêng, không cộng vào business accepted |
| Operation không có message | Được tạo trực tiếp hoặc qua API/database | Đưa vào phạm vi riêng của reconciliation |

### 4.1 Fan-out

Một message đầu vào có thể tạo N tác vụ con. Hãy lưu manifest hoặc mapping cho biết số child operation dự kiến. Khi đối chiếu:

\[
N_{\text{expected children}} =
N_{\text{completed}} +
N_{\text{failed final}} +
N_{\text{pending}} +
N_{\text{unknown}}
\]

Các nhóm phải loại trừ lẫn nhau và cùng thuộc một batch. Nếu có child bị hủy hoặc không cần xử lý, thêm trạng thái riêng và lý do.

### 4.2 Fan-in

Một operation có thể chờ nhiều event. Ví dụ một shipment chỉ được đánh dấu hoàn tất sau khi nhận xác nhận từ kho, hãng vận chuyển và hệ thống thanh toán. Cần theo dõi prerequisite đã nhận, prerequisite còn thiếu và deadline của workflow.

Không đánh dấu completed chỉ vì đã nhận message cuối cùng theo thời gian; cần kiểm tra toàn bộ điều kiện nghiệp vụ và version của từng nguồn.

### 4.3 Aggregation và coalescing

Một số message cập nhật cùng một đối tượng có thể được gộp. Ví dụ nhiều event CacheRefreshRequested cho cùng key có thể coalesce thành một lần refresh mới nhất. Trong trường hợp này, số message nhận lớn hơn số công việc thực hiện là hành vi dự kiến.

Phải ghi rõ policy coalescing và xác định message nào được bao phủ bởi công việc tổng hợp. Không coi phần chênh là lost message nếu có bằng chứng các yêu cầu đã được hợp nhất theo contract.

## 5. Xây dựng reconciliation invariant

Reconciliation cần có các phương trình hoặc quy tắc kiểm tra mà kết quả sai sẽ chỉ ra chênh lệch cụ thể.

### 5.1 Cân bằng operation đã accepted

Trong một phạm vi và cửa sổ đo đã đóng, các operation accepted phải được phân loại thành các trạng thái cuối hoặc trạng thái chưa hoàn tất:

\[
N_{\text{accepted}} =
N_{\text{completed}} +
N_{\text{failed-final}} +
N_{\text{cancelled}} +
N_{\text{expired}} +
N_{\text{pending}} +
N_{\text{unknown}}
\]

Điều kiện quan trọng:

- Mỗi operation ID chỉ được đếm một lần.
- Các nhóm trạng thái loại trừ lẫn nhau tại thời điểm snapshot.
- Chỉ tính operation đã được accepted theo contract.
- PENDING và UNKNOWN không được cộng vào completed.
- REJECTED thường không thuộc accepted; báo riêng.
- Operation được bù trừ vẫn cần quy tắc xác định trạng thái cuối.

Phương trình này không có nghĩa mọi operation phải hoàn tất ngay. Nó bảo đảm mọi operation accepted đều được giải thích.

### 5.2 Cân bằng message receipt

Ở cấp message logic, có thể phân loại message duy nhất đã ghi nhận:

\[
N_{\text{unique received}} =
N_{\text{business-linked}} +
N_{\text{control}} +
N_{\text{invalid}} +
N_{\text{ignored-by-policy}} +
N_{\text{unclassified}}
\]

business-linked là message được nối với một hoặc nhiều operation. control là heartbeat hoặc control event. invalid là message không hợp lệ. ignored-by-policy là message bị loại bỏ có chủ đích theo quy tắc. unclassified phải được điều tra, không được bỏ khỏi báo cáo.

Nếu một message có thể tạo nhiều operation, tổng operation không thể được so trực tiếp với tổng message.

### 5.3 Cân bằng publish và consume

Ở cấp event, có thể so sánh:

- số event producer ghi vào outbox;
- số event publisher xác nhận publish;
- số message broker lưu/giao;
- số message ID duy nhất consumer ghi inbox;
- số event đã được xử lý;
- số event pending, retry và DLQ.

Không yêu cầu các số này bằng nhau trong cùng một thời điểm vì có độ trễ, retry, retention và fan-out. Cần dùng watermark hoặc cửa sổ đã đủ thời gian để đối chiếu. Mọi chênh lệch cần được phân loại theo trạng thái, không chỉ báo một phép trừ tổng.

### 5.4 Không cộng các nhóm chồng lấn

Một message có thể vừa được delivered nhiều lần vừa đã được xử lý thành công một lần. Nếu cộng delivery count với completed count, cùng một message bị đếm hai lần. Hãy xác định mỗi bảng đo một loại thực thể:

- delivery attempt;
- message logic;
- business operation;
- side effect;
- child operation.

Dùng COUNT(DISTINCT business_operation_id) cho operation khi phù hợp; không dùng COUNT(*) trên join nhiều bảng mà không kiểm tra cardinality.

## 6. Nguồn dữ liệu có thẩm quyền

Không phải nguồn nào cũng trả lời cùng một câu hỏi. Broker metric có thể cho biết offset hoặc delivery, nhưng không chứng minh payment đã được xác nhận. Log consumer có thể ghi “processed” trước khi transaction commit.

### 6.1 Nguồn theo lớp

| Câu hỏi | Nguồn ưu tiên |
|---|---|
| Producer đã tạo event nào? | Transactional outbox hoặc producer event ledger |
| Broker đã nhận/lưu event chưa? | Broker metadata, publish confirmation, offset |
| Consumer đã nhận message nào? | Inbox/receipt ledger, consumer offset và delivery metadata |
| Operation đã được chấp nhận chưa? | Business operation table hoặc durable command record |
| Operation đã hoàn tất chưa? | Nguồn dữ liệu nghiệp vụ có thẩm quyền |
| Side effect ngoài đã xảy ra chưa? | External transaction reference, provider API/report |
| Message nào cần xử lý lại? | Retry/DLQ ledger, offset/watermark |
| Dữ liệu đã đồng bộ đến đâu? | Version, sequence, watermark hoặc replication position |

Nguồn có thẩm quyền phải được xác định cho từng loại nghiệp vụ. Ví dụ, payment provider là nguồn xác nhận khoản thanh toán bên ngoài, còn ledger nội bộ là nguồn ghi nhận tài chính của hệ thống. Hai bên cần được đối soát.

### 6.2 Không dùng log làm sổ cái duy nhất

Log hữu ích để chẩn đoán nhưng không phải lúc nào cũng bền vững hoặc đầy đủ. Log có thể bị sampling, rotate, mất trong outage hoặc được ghi trước commit. Dùng ledger/bảng trạng thái bền vững để đếm; dùng log/trace để giải thích chênh lệch.

### 6.3 Snapshot và consistency boundary

Khi đọc nhiều bảng hoặc nhiều hệ thống, dữ liệu có thể thay đổi trong lúc query. Đếm operation ở thời điểm T1 rồi message ở T2 có thể tạo chênh lệch giả.

Có thể dùng:

- transaction snapshot nhất quán trong database;
- event-time watermark;
- broker offset đã chốt;
- batch/run ID;
- high-water mark theo partition;
- cutoff timestamp với allowed lateness;
- reconciliation snapshot ID.

Ghi rõ thời điểm snapshot và phạm vi. Nếu nguồn không hỗ trợ snapshot chung, ghi nhận độ trễ và dùng trạng thái PENDING cho phần chưa đủ dữ liệu.

## 7. Idempotency, deduplication và redelivery

Hệ thống message thường cung cấp at-least-once delivery hoặc semantics tương tự. Consumer phải chịu được việc nhận lại message.

### 7.1 Delivery attempt không phải operation mới

Một message có thể được giao lại do:

- consumer crash trước ack;
- ack/offset commit thất bại;
- network mất response;
- visibility timeout hết hạn;
- rebalance partition;
- worker bị restart;
- retry policy đưa message trở lại queue.

Đếm mỗi lần receive như một operation mới sẽ thổi phồng số lượng. Ghi delivery_attempt riêng và giữ message/event ID ổn định khi redelivery nếu broker hỗ trợ.

### 7.2 Inbox pattern

Inbox lưu message ID đã xử lý hoặc đã ghi nhận trong cùng transaction với business update khi có thể. Unique constraint trên message ID/event ID giúp phát hiện duplicate.

Một luồng khái quát:

1. Consumer nhận message.
2. Mở transaction database.
3. Insert message ID vào inbox với unique key.
4. Nếu key đã tồn tại, nhận diện duplicate và không lặp side effect.
5. Nếu mới, áp dụng thay đổi nghiệp vụ.
6. Ghi trạng thái operation và outbox event nếu cần.
7. Commit transaction.
8. Sau commit, ack/commit offset theo semantics broker.

Nếu transaction rollback, inbox và business update cùng rollback. Nếu commit thành công nhưng ack thất bại, redelivery gặp inbox record và không thực hiện side effect lần nữa.

Inbox cần retention đủ dài để bao phủ retry/replay window. Xóa deduplication record quá sớm có thể khiến message cũ được xử lý lại như mới.

### 7.3 Idempotency theo business operation

Message ID chỉ chống lặp cùng message. Producer có thể phát hai message ID khác nhau cho cùng một yêu cầu. Khi đó cần business operation ID hoặc idempotency key duy nhất.

Ví dụ, client gửi yêu cầu thanh toán với key pay-req-742. Nếu timeout rồi retry, cả hai request phải được quy về cùng operation. Database cần unique constraint hoặc cơ chế tương đương để chỉ tạo một payment operation.

### 7.4 Exactly-once không phải giả định mặc định

Một broker có thể hỗ trợ exactly-once trong một phạm vi kỹ thuật nhất định, nhưng side effect qua database, HTTP provider hoặc nhiều hệ thống thường không tự động nằm trong cùng transaction. Thiết kế thực tế nên giả định duplicate có thể xảy ra và bảo vệ bằng idempotency, inbox/outbox, transaction boundary và reconciliation.

## 8. Acknowledgement và transaction boundary

Thời điểm ack quyết định liệu message có thể bị giao lại và liệu broker có tin consumer đã xử lý xong hay chưa.

### 8.1 Ack trước khi commit

Nếu consumer ack trước khi commit business transaction, process có thể crash sau ack nhưng trước commit. Broker không giao lại, trong khi nghiệp vụ chưa được lưu. Đây là nguy cơ mất xử lý.

Không dùng ack sớm trừ khi message đã được chuyển giao bền vững sang một hàng đợi hoặc ledger khác và contract của consumer chỉ là transfer responsibility.

### 8.2 Commit trước khi ack

Nếu business transaction commit nhưng consumer crash trước ack, broker có thể giao lại. Đây là lý do cần inbox/idempotency để ngăn side effect trùng.

### 8.3 Ack sau khi enqueue công việc downstream

Một consumer có thể nhận message, ghi durable job vào database/queue downstream rồi ack message gốc. Khi đó:

- message gốc đã được xử lý ở ranh giới transfer;
- operation nghiệp vụ có thể vẫn pending;
- queue downstream trở thành nơi tiếp tục reconciliation;
- không được tính business completion ở consumer đầu tiên.

Mỗi tầng cần một completion contract riêng.

### 8.4 Kafka offset và queue acknowledgement

Trong Kafka, commit offset thường biểu thị consumer đã xử lý đến vị trí nhất định trong partition. Commit offset quá sớm có thể bỏ qua record chưa được xử lý; commit quá muộn có thể dẫn đến redelivery sau restart. Khi xử lý song song, cần tránh commit vượt qua record chưa hoàn tất trước đó nếu semantics yêu cầu giữ thứ tự.

Với broker dùng acknowledgement từng message, xác định ack, nack, requeue và visibility timeout. Không áp dụng một quy tắc chung mà bỏ qua khác biệt của broker.

## 9. Fan-out, fan-in và workflow nhiều bước

Đối với workflow, business completion thường là kết quả của nhiều message và nhiều side effect.

### 9.1 Fan-out với manifest

Khi một message tạo N child operation, lưu manifest:

- parent operation ID;
- batch ID;
- expected child count;
- child operation IDs hoặc quy tắc sinh ID;
- trạng thái từng child;
- tổng số completed/failed/pending/unknown;
- thời điểm tạo và deadline.

Chỉ đánh dấu parent completed khi điều kiện aggregation đạt. Nếu cho phép partial success, lưu rõ số child thành công và thất bại, không dùng một boolean chung.

### 9.2 Fan-in và correlation

Khi nhiều message cần hội tụ vào một operation:

- dùng correlation/business operation ID;
- lưu prerequisite đã nhận;
- kiểm tra event version và causation;
- xử lý event đến trễ hoặc sai thứ tự;
- đặt deadline cho workflow;
- phát trạng thái hoàn tất khi đủ điều kiện.

Không giả định message đến theo thứ tự publish nếu broker hoặc nhiều partition không bảo đảm ordering toàn cục.

### 9.3 Saga và compensation

Một saga có thể gồm nhiều bước, mỗi bước commit ở service riêng. Nếu bước cuối thất bại, hệ thống có thể chạy compensation. Khi đó, message đã được xử lý không có nghĩa business operation thành công.

Theo dõi riêng:

- bước đã hoàn tất;
- bước đang chờ;
- bước thất bại;
- compensation đã yêu cầu;
- compensation đã hoàn tất;
- trạng thái cuối của saga.

Không cộng compensation như một business operation mới. Nó là một phần của lifecycle của operation gốc.

### 9.4 Partial completion

Nếu workflow cho phép một phần thành công, định nghĩa trạng thái PARTIALLY_COMPLETED và tiêu chí chấp nhận. Báo cáo cần nêu số phần tử thành công, thất bại và chưa xử lý. Không gộp partial vào completed hoàn toàn.

## 10. Batch, aggregation và nhiều loại message

Một batch có thể có một message cho cả lô hoặc một message cho từng item. Cách đối chiếu phải dựa vào manifest.

### 10.1 Một message chứa nhiều item

Ghi:

- batch ID;
- số item đầu vào;
- số item hợp lệ;
- số item bị từ chối;
- số item accepted;
- số item completed/failed/pending;
- số item bị duplicate;
- checksum hoặc tổng hợp dữ liệu đầu vào.

Nếu batch được xử lý từng phần, một batch message không thể được coi là completed chỉ vì worker đã đọc hết payload. Cần lưu kết quả của từng item.

### 10.2 Nhiều message gộp một batch

Nếu consumer gom message để xử lý bulk, ghi danh sách message ID hoặc offset range thuộc batch. Khi batch commit, mọi message trong batch cần có trạng thái tương ứng. Nếu batch thất bại một phần, xác định item nào có thể retry an toàn.

### 10.3 Filter và business rule

Một message có thể bị bỏ qua có chủ đích vì không thuộc tenant, version cũ hoặc không còn cần thiết. Phân loại thành IGNORED_BY_POLICY với reason code và bằng chứng. Không coi filter là business completion trừ khi contract định nghĩa như vậy.

Message invalid cần được ghi nhận, cách ly hoặc DLQ. Không âm thầm bỏ message khiến reconciliation chỉ thấy thiếu.

## 11. Retry, DLQ, replay và message đến trễ

Các luồng retry có thể làm số message nhận lớn hơn số message logic và kéo dài thời gian hoàn tất.

### 11.1 Retry có giới hạn

Ghi mỗi attempt riêng nhưng giữ operation ID. Theo dõi:

- attempt count;
- retry reason;
- thời điểm retry;
- backoff;
- dependency/error category;
- deadline;
- kết quả cuối.

Retry chỉ phù hợp với lỗi tạm thời. Lỗi validation hoặc schema incompatibility cần cách ly thay vì retry vô hạn.

### 11.2 Dead-letter queue

Message vào DLQ chưa đồng nghĩa operation đã thất bại cuối. DLQ chỉ cho biết xử lý tự động đã dừng theo policy. Cần xác định:

- message có business operation ID không;
- lý do DLQ;
- có thể sửa và replay không;
- operation đã có side effect một phần chưa;
- ai được phép replay;
- replay có idempotency và audit không;
- khi nào được đánh dấu failed-final hoặc cancelled.

Báo cáo riêng DLQ count, oldest age và số operation liên quan. Không cộng message DLQ như business failed nếu chưa đánh giá lifecycle.

### 11.3 Replay

Replay có thể xảy ra do phục hồi broker, backfill, consumer bug fix hoặc vận hành thủ công. Mỗi replay cần run ID và lý do. Nếu cùng event được replay, consumer phải nhận diện đã xử lý hoặc xác định đây là lần xử lý có chủ đích.

Không xóa inbox/deduplication record chỉ để replay chạy lại. Nếu cần reprocess có chủ đích, dùng processing version hoặc replay namespace riêng và xác định side effect nào được phép lặp.

### 11.4 Late arrival và watermark

Message có thể đến trễ vì retry, network hoặc upstream outage. Reconciliation theo cửa sổ thời gian cần có allowed lateness. Một cửa sổ chưa đủ thời gian không nên được chốt là thiếu message.

Có thể dùng:

- event timestamp;
- processing timestamp;
- partition offset/watermark;
- deadline;
- late-arrival window;
- reconciliation status PROVISIONAL và FINAL.

Ghi rõ cửa sổ nào đã đóng và vì sao. Nếu late message đến sau khi đã chốt, mở reconciliation adjustment có audit thay vì âm thầm sửa số liệu lịch sử.

## 12. Quy trình reconciliation thực tế

Một quy trình tốt tạo ra danh sách operation cụ thể cần điều tra, không chỉ một con số chênh lệch tổng.

### 12.1 Bước 1 — Chốt phạm vi

Xác định:

- test run hoặc batch ID;
- topic/queue và consumer group;
- khoảng event time và processing time;
- partition và offset/watermark;
- tenant hoặc loại operation;
- phiên bản producer/consumer;
- fault window;
- deadline và allowed lateness.

Không đối chiếu hai tập dữ liệu khác phạm vi.

### 12.2 Bước 2 — Chọn nguồn có thẩm quyền

Xác định nơi ghi nhận:

- message logic đã nhận;
- operation được accepted;
- trạng thái business cuối;
- side effect bên ngoài;
- retry/DLQ/replay;
- watermark và offset.

Ghi nguồn và thời điểm snapshot. Nếu hai nguồn chưa đồng bộ, đánh dấu provisional.

### 12.3 Bước 3 — Chuẩn hóa ID và loại bỏ duplicate delivery

Chuẩn hóa business operation ID, event ID và message ID. Đếm delivery attempt riêng. Dùng unique key hoặc deduplication ledger để phân biệt:

- cùng message giao nhiều lần;
- producer publish lại cùng operation với message ID mới;
- nhiều event hợp lệ thuộc một operation;
- event khác nhau nhưng trùng correlation ID.

Không loại duplicate chỉ bằng payload hash nếu hai operation độc lập có payload giống nhau.

### 12.4 Bước 4 — Phân loại operation

Với mỗi unique accepted operation, gán một trạng thái tại snapshot:

- completed;
- failed-final;
- rejected (nếu chưa accepted, báo riêng);
- cancelled;
- expired;
- pending/in-progress;
- unknown;
- compensating/compensated;
- partial nếu nghiệp vụ cho phép.

Mỗi trạng thái cần reason code, timestamp và nguồn bằng chứng.

### 12.5 Bước 5 — Tìm phần chênh

Tạo danh sách:

- message received nhưng không có business operation;
- accepted operation không có message liên quan;
- operation pending quá deadline;
- operation unknown sau timeout;
- message trong DLQ có side effect một phần;
- completed operation nhưng message chưa ack;
- message ack nhưng operation downstream chưa hoàn tất;
- duplicate business operation;
- event hoặc child operation bị thiếu.

Mỗi dòng cần ID để có thể điều tra và xử lý.

### 12.6 Bước 6 — Xử lý và xác nhận lại

Hành động có thể gồm:

- chờ message đến trong allowed lateness;
- retry an toàn;
- replay có kiểm soát;
- cập nhật trạng thái sau khi tra cứu external provider;
- chạy compensation;
- đánh dấu failed-final theo quy tắc;
- sửa mapping hoặc dữ liệu;
- cách ly message lỗi;
- mở incident nếu có mất dữ liệu hoặc side effect trùng.

Sau xử lý, chạy reconciliation lại với cùng snapshot policy và ghi adjustment. Không sửa trực tiếp số liệu báo cáo để làm cho hai tổng bằng nhau.

## 13. Ví dụ query và cấu trúc dữ liệu

Ví dụ dưới đây minh họa cách tổ chức ledger để đối chiếu. Tên bảng và cú pháp cần điều chỉnh theo database thực tế.

### 13.1 Mô hình dữ liệu đơn giản

~~~sql
CREATE TABLE message_inbox (
    message_id        VARCHAR(200) PRIMARY KEY,
    event_id          VARCHAR(200),
    business_operation_id VARCHAR(200),
    received_at       TIMESTAMP NOT NULL,
    processing_state  VARCHAR(40) NOT NULL,
    delivery_attempts INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE business_operation (
    business_operation_id VARCHAR(200) PRIMARY KEY,
    accepted_at       TIMESTAMP NOT NULL,
    status            VARCHAR(40) NOT NULL,
    completed_at      TIMESTAMP,
    final_reason      VARCHAR(200)
);

CREATE TABLE operation_message (
    business_operation_id VARCHAR(200) NOT NULL,
    message_id        VARCHAR(200) NOT NULL,
    relation_type     VARCHAR(40) NOT NULL,
    PRIMARY KEY (business_operation_id, message_id)
);
~~~

Bảng message_inbox ghi message logic duy nhất; delivery_attempts lưu số lần giao/nhận nếu cập nhật đúng cách. Bảng business_operation là nguồn trạng thái nghiệp vụ. Bảng mapping cho phép một operation có nhiều message và một message liên quan nhiều operation nếu domain cho phép.

Trong hệ thống thật, cần transaction boundary, foreign key, index theo run/time/status và retention phù hợp. Không nhất thiết phải dùng đúng ba bảng này; điều quan trọng là có thể truy ngược message ↔ operation.

### 13.2 Đếm operation theo trạng thái

~~~sql
SELECT
    status,
    COUNT(*) AS operation_count
FROM business_operation
WHERE accepted_at >= :window_start
  AND accepted_at <  :window_end
GROUP BY status
ORDER BY status;
~~~

Vì business_operation_id là khóa chính, mỗi operation chỉ được đếm một lần. Cần xác định cửa sổ theo accepted time, không trộn với event time hoặc completed time nếu mục tiêu là cohort operation đã nhận trong một khoảng.

### 13.3 Tìm operation accepted nhưng chưa có trạng thái cuối

~~~sql
SELECT
    business_operation_id,
    accepted_at,
    status
FROM business_operation
WHERE accepted_at < :cutoff
  AND status IN ('PENDING', 'IN_PROGRESS', 'UNKNOWN')
ORDER BY accepted_at;
~~~

Kết quả này tạo danh sách cần điều tra. Không tự động chuyển mọi operation cũ thành failed; có thể message đến trễ hoặc external provider vẫn đang xử lý.

### 13.4 Tìm message không nối được với operation

~~~sql
SELECT
    i.message_id,
    i.event_id,
    i.received_at,
    i.processing_state
FROM message_inbox i
LEFT JOIN operation_message m
    ON m.message_id = i.message_id
WHERE m.message_id IS NULL
  AND i.processing_state NOT IN ('CONTROL', 'INVALID', 'IGNORED');
~~~

Các dòng còn lại cần được phân loại. Một số message có thể là control event hợp lệ; một số khác có thể bị thiếu mapping hoặc consumer chưa tạo operation.

### 13.5 Tránh đếm trùng khi join

Nếu một operation có ba message, join trực tiếp operation với inbox rồi COUNT(*) sẽ đếm operation ba lần. Dùng COUNT(DISTINCT business_operation_id) hoặc aggregate mapping trước khi join. Tốt hơn, đếm business operation từ ledger riêng và dùng query khác cho message.

### 13.6 Đối chiếu cohort

Để đo tỷ lệ hoàn tất của các operation được accepted trong một cửa sổ, dùng cùng cohort:

~~~sql
SELECT
    COUNT(*) AS accepted_operations,
    SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END)
        AS completed_operations,
    SUM(CASE WHEN status = 'FAILED_FINAL' THEN 1 ELSE 0 END)
        AS failed_final_operations,
    SUM(CASE WHEN status IN ('PENDING', 'IN_PROGRESS') THEN 1 ELSE 0 END)
        AS pending_operations,
    SUM(CASE WHEN status = 'UNKNOWN' THEN 1 ELSE 0 END)
        AS unknown_operations
FROM business_operation
WHERE accepted_at >= :window_start
  AND accepted_at <  :window_end;
~~~

Nếu còn CANCELLED, EXPIRED, COMPENSATING hoặc PARTIAL, bổ sung cột riêng. Kiểm tra tổng các nhóm có bằng accepted count hay không; nếu không, có trạng thái chưa được phân loại hoặc nhóm bị chồng lấn.

## 14. Kiểm thử reconciliation trong fault scenario

Reconciliation cần được kiểm thử khi hệ thống bình thường và khi fault làm gián đoạn publish, consume, commit hoặc acknowledgement.

| Kịch bản | Điều kiện | Kết quả cần xác minh |
|---|---|---|
| Consumer crash trước commit | Message đã nhận nhưng transaction chưa commit | Broker redelivery; operation không bị tính completed |
| Commit xong, ack thất bại | Business update đã commit | Redelivery không tạo side effect trùng |
| Ack sớm trước durable handoff | Consumer crash sau ack | Test phát hiện nguy cơ mất operation |
| Producer retry publish | Cùng operation tạo nhiều delivery/message | Một business operation, duplicate được nhận diện |
| Message đến trễ | Consumer outage hoặc network delay | Operation pending rồi hoàn tất trong allowed lateness |
| Poison message | Deserialize/validation luôn lỗi | DLQ có reason; operation được giải thích |
| DLQ replay | Message được phát lại sau sửa lỗi | Idempotency và audit giữ đúng |
| Fan-out một phần | Một số child operation thất bại | Parent không bị báo completed toàn phần |
| Fan-in thiếu event | Một prerequisite chưa đến | Workflow pending/expired đúng policy |
| External timeout | Provider có thể đã thực hiện side effect | Operation unknown được reconciliation |
| Broker failover | Offset/replication chuyển trạng thái | Không bỏ sót hoặc đếm trùng logical operation |
| Partition lag | Một partition xử lý chậm | Chênh lệch được phân tích theo partition |
| Duplicate delivery | Cùng message được giao nhiều lần | Message ID và operation ID được deduplicate |
| Worker restart | In-flight task bị gián đoạn | Lease/retry và operation state nhất quán |

### 14.1 Fault injection theo điểm gián đoạn

Với mỗi luồng, chọn các điểm:

1. Trước khi consumer ghi nhận message.
2. Sau khi ghi inbox nhưng trước business update.
3. Trong business transaction.
4. Sau commit nhưng trước ack/offset commit.
5. Sau ack nhưng trước downstream handoff nếu có.
6. Sau external side effect nhưng trước khi ghi kết quả nội bộ.
7. Trong lúc phát outbox event.
8. Trong lúc replay hoặc reconciliation.

Tạo fault ở một điểm mỗi lần để xác định chính xác semantics. Không gộp nhiều fault nếu không thể biết nguyên nhân chênh lệch.

### 14.2 Tiêu chí đạt

- Mọi operation accepted đều có trạng thái được giải thích.
- Không có operation completed nếu thiếu bằng chứng nghiệp vụ bắt buộc.
- Redelivery không tạo side effect trùng.
- Message ack chỉ xảy ra sau khi trách nhiệm được lưu bền vững theo contract.
- DLQ và retry được phản ánh trong reconciliation.
- Operation pending/unknown có deadline, owner hoặc quy trình xử lý.
- Fan-out/fan-in được đối chiếu theo manifest/prerequisite.
- Sau fault, backlog drain và reconciliation hoàn tất trong mục tiêu.
- Không có missing, duplicate hoặc partial operation chưa được giải thích.

## 15. Quan sát, SLI/SLO và tài nguyên

Reconciliation không chỉ là tác vụ hậu kiểm. Các metric cần được theo dõi trong thời gian test để phát hiện chênh lệch sớm.

### 15.1 Message metrics

- publish rate;
- unique message ID count;
- delivery attempt count;
- consumer receive rate;
- acknowledgement/offset commit rate;
- redelivery rate;
- retry rate;
- DLQ count và oldest age;
- partition lag;
- message age;
- event schema/version rejection.

### 15.2 Business metrics

- accepted operation rate;
- completed operation rate;
- completion latency;
- pending/unknown count và age;
- failed-final/expired/cancelled count;
- duplicate operation count;
- partial workflow count;
- reconciliation mismatch count;
- compensation count;
- external side effect confirmation rate.

### 15.3 Resource metrics

- consumer active/in-flight;
- worker concurrency;
- thread và connection pool;
- database transaction/lock wait;
- inbox/outbox table growth;
- broker disk and retention;
- queue depth and oldest age;
- CPU, memory, GC and network;
- backlog drain rate.

Nếu consumer receive rate cao nhưng business completion rate thấp, cần xác định message đang bị retry, đang chờ downstream hay bị ack trước khi operation hoàn tất. Nếu broker lag thấp nhưng pending operation cao, có thể consumer đã chuyển trách nhiệm sang queue khác hoặc workflow bị kẹt ngoài broker.

### 15.4 SLI/SLO cho nghiệp vụ bất đồng bộ

Ví dụ SLI:

- tỷ lệ operation accepted có kết quả cuối hợp lệ trong deadline;
- p95/p99 thời gian từ accepted đến completed;
- tỷ lệ operation unknown quá thời hạn;
- tỷ lệ duplicate side effect;
- tỷ lệ message được xử lý hoặc phân loại trong thời hạn;
- tuổi lớn nhất của pending operation.

SLO cần phân biệt accepted và completed. Một API có thể đáp ứng latency SLO khi trả 202 Accepted, nhưng hệ thống vẫn vi phạm SLO xử lý nền nếu operation hoàn tất quá muộn.

## 16. Đo recovery, RTO và RPO qua reconciliation

Sau fault, broker có thể hoạt động trở lại trước khi mọi business operation hoàn tất. Vì vậy, recovery time phải có nhiều mốc.

### 16.1 Các mốc phục hồi

- fault bắt đầu;
- consumer hoặc broker bị ảnh hưởng;
- fault được phát hiện;
- producer bị backpressure hoặc từ chối;
- fault được gỡ;
- consumer sẵn sàng;
- backlog bắt đầu giảm;
- message cuối cùng trong fault window được xử lý;
- operation pending/unknown được đối soát;
- business completion rate trở lại SLO;
- reconciliation mismatch về 0 hoặc trạng thái được chấp thuận.

### 16.2 RTO

RTO nghiệp vụ nên được đo đến khi các operation quan trọng hoàn tất hoặc đạt trạng thái phục vụ được định nghĩa. Broker healthy hoặc consumer running không đồng nghĩa business recovery hoàn tất.

Có thể báo riêng:

- broker recovery time;
- consumer recovery time;
- backlog drain time;
- business operation recovery time;
- reconciliation completion time.

### 16.3 RPO

RPO cần dựa trên operation cuối cùng được xác nhận và dữ liệu/event có thể phục hồi. Ghi:

- producer outbox sequence cuối;
- broker offset/watermark;
- consumer committed offset;
- business transaction cuối đã commit;
- operation accepted nhưng chưa hoàn tất;
- message/event bị mất hoặc cần replay;
- side effect ngoài đã xác minh.

Không kết luận RPO bằng 0 chỉ vì broker không báo mất message. Cần chứng minh mọi operation đã được accepted hoặc xác nhận đều có thể tìm thấy và đối soát.

## 17. Ví dụ tổng hợp: đối chiếu đơn hàng bất đồng bộ

Giả sử Order API ghi yêu cầu vào database và outbox trong cùng transaction. Publisher phát OrderRequested. Consumer kiểm tra inventory, gọi payment service và cập nhật order state.

Trong một test run có:

- 10.000 request gửi đến API;
- 9.700 operation được accepted;
- 300 request bị reject trước acceptance;
- 9.700 outbox event được tạo;
- broker ghi nhận 9.700 message logic;
- consumer nhận 10.050 delivery attempt do redelivery;
- 9.500 order hoàn tất;
- 100 order thất bại cuối;
- 70 order còn pending;
- 30 order có kết quả payment chưa rõ.

Phép đối chiếu đúng:

\[
9.700 = 9.500 + 100 + 70 + 30
\]

Delivery attempt 10.050 không phải 10.050 đơn hàng. Có 350 delivery attempt dư so với unique message count; cần kiểm tra redelivery và duplicate handling. 300 request bị reject không thuộc accepted cohort và báo riêng.

### 17.1 Điều tra 30 operation UNKNOWN

1. Lấy business operation ID và idempotency key.
2. Tra cứu payment provider bằng external reference.
3. Phân loại đã authorize, chưa authorize hoặc vẫn chưa rõ.
4. So sánh provider result với payment ledger nội bộ.
5. Nếu đã authorize, cập nhật nội bộ idempotently.
6. Nếu chưa authorize, quyết định retry theo policy.
7. Nếu vẫn không rõ, giữ trạng thái UNKNOWN và tiếp tục reconciliation.
8. Không gửi payment request mới bằng key khác để “thử lại”.

### 17.2 Điều tra 70 operation pending

Phân loại theo vị trí:

- message chưa được consumer nhận;
- consumer đã nhận nhưng chưa xử lý;
- đang chờ inventory;
- đang chờ payment;
- outbox chưa publish;
- retry đang chờ;
- message trong DLQ;
- operation đã hoàn tất downstream nhưng chưa cập nhật order.

Mỗi operation cần một next action và deadline. Không chỉ báo tổng pending 70.

### 17.3 Kết luận run

Báo cáo cần nêu:

- 9.700 operation accepted được phân loại đầy đủ;
- 9.500 completed;
- 100 failed-final;
- 70 pending;
- 30 unknown;
- 300 rejected trước acceptance;
- 10.050 delivery attempt và 9.700 message logic;
- nguyên nhân của 350 delivery attempt dư;
- trạng thái DLQ/retry;
- thời gian xử lý pending và unknown;
- dữ liệu và side effect được đối soát;
- RTO/RPO thực tế.

Nếu 30 unknown chưa được giải quyết, test có thể chưa đạt dù broker và consumer đã healthy. Trạng thái cần được giữ rõ trong báo cáo.

## 18. Mẫu báo cáo reconciliation

Một báo cáo có thể chia thành các phần:

### 18.1 Phạm vi

- Test run ID:
- Topic/queue:
- Producer/consumer version:
- Consumer group:
- Partition/offset hoặc watermark:
- Event-time/processing-time window:
- Fault ID và thời gian:
- Reconciliation snapshot ID:
- Allowed lateness/deadline:

### 18.2 Message ledger

| Metric | Count | Nguồn | Ghi chú |
|---|---:|---|---|
| Published logical events | | Outbox/publisher | |
| Broker accepted | | Broker confirmation | |
| Delivery attempts | | Consumer telemetry | Có thể lớn hơn unique messages |
| Unique messages received | | Inbox | |
| Retried | | Retry ledger | |
| Dead-lettered | | DLQ | |
| Expired/ignored/control | | Policy ledger | |

### 18.3 Business operation ledger

| Trạng thái | Count | Tuổi lớn nhất | Bằng chứng |
|---|---:|---:|---|
| Accepted | | | Durable operation record |
| Completed | | | Business source of truth |
| Failed-final | | | Final reason |
| Pending/in-progress | | | Current workflow step |
| Unknown | | | Reconciliation reference |
| Cancelled/expired | | | Policy/audit |
| Partial/compensating | | | Child operation/saga ledger |

### 18.4 Chênh lệch và hành động

| Nhóm chênh lệch | Count | Nguyên nhân | Hành động | Trạng thái |
|---|---:|---|---|---|
| Message không có operation | | | | |
| Accepted operation không có message | | | | |
| Pending quá deadline | | | | |
| Duplicate delivery | | | | |
| Duplicate business effect | | | | |
| DLQ cần xử lý | | | | |
| External outcome unknown | | | | |
| Fan-out child thiếu | | | | |

### 18.5 Kết luận

- Tổng accepted operations:
- Tổng completed đúng:
- Tổng failed-final:
- Pending/unknown còn lại:
- Duplicate/missing/partial chưa giải thích:
- Reconciliation status: PROVISIONAL / FINAL / BLOCKED
- SLI/SLO:
- RTO/RPO:
- Evidence references:
- Owner và due date cho từng chênh lệch:

## 19. Sai lầm thường gặp

- **So sánh message count với business count như hai đại lượng bằng nhau:** cardinality có thể là một-nhiều hoặc nhiều-một. Xác định mapping trước.
- **Đếm mỗi delivery là một message mới:** redelivery làm phồng số lượng. Tách delivery attempt và message ID duy nhất.
- **Đếm ack là business completion:** ack có thể chỉ xác nhận durable handoff. Định nghĩa completion theo nghiệp vụ.
- **Đếm HTTP 202 là completed:** accepted/pending không phải kết quả cuối. Theo dõi operation đến terminal state.
- **Dùng message ID làm business key:** producer có thể phát message ID mới cho cùng operation. Dùng business operation ID/idempotency key.
- **Join nhiều bảng rồi COUNT(*)**: quan hệ một-nhiều làm đếm trùng. Aggregate theo đúng entity hoặc dùng distinct key.
- **Bỏ qua fan-out/fan-in:** số message không phản ánh số child hoặc workflow hoàn tất. Dùng manifest và prerequisite ledger.
- **Coi DLQ là failed-final:** message có thể còn được sửa và replay. Theo dõi disposition riêng.
- **Ack trước durable handoff:** crash có thể làm mất operation. Xác định transaction boundary.
- **Commit xong nhưng không idempotent:** redelivery có thể tạo side effect trùng. Dùng inbox và business idempotency.
- **Chốt cửa sổ quá sớm:** message trễ bị tính là mất. Dùng watermark và allowed lateness.
- **Dùng log làm nguồn đếm duy nhất:** log có thể thiếu hoặc không phản ánh commit. Dùng ledger và nguồn nghiệp vụ có thẩm quyền.
- **Gộp pending và unknown vào completed:** che giấu backlog và giao dịch chưa rõ. Báo từng trạng thái.
- **Tự sửa số tổng để cân bằng:** làm mất dấu chênh lệch thực. Tạo adjustment có audit và chạy lại reconciliation.
- **Kết luận RPO bằng 0 từ broker metric:** broker không chứng minh business side effect. Đối chiếu outbox, offset, transaction và external provider.

## 20. Checklist hoàn tất

Trước khi kết luận số message nhận đã được đối chiếu đầy đủ với nghiệp vụ hoàn tất, hãy xác nhận:

- [ ] Đã định nghĩa message received, acknowledged, accepted và business completed.
- [ ] Có message ID, event ID, business operation ID và idempotency key phù hợp.
- [ ] Đã xác định cardinality một-một, một-nhiều và nhiều-một.
- [ ] Delivery attempt được đếm riêng với unique message và business operation.
- [ ] Operation accepted được phân loại completed, failed-final, cancelled, expired, pending hoặc unknown.
- [ ] Các nhóm trạng thái loại trừ lẫn nhau và cùng snapshot/cutoff.
- [ ] Fan-out có manifest và child operation reconciliation.
- [ ] Fan-in/workflow có prerequisite và deadline rõ.
- [ ] Retry, redelivery, DLQ và replay có ledger/audit.
- [ ] Inbox/outbox và idempotency bảo vệ transaction boundary.
- [ ] Ack/offset commit xảy ra theo durable handoff contract.
- [ ] Message trễ và watermark được xử lý theo allowed lateness.
- [ ] Nguồn có thẩm quyền cho business completion và external side effect đã được xác định.
- [ ] Query tránh đếm trùng do join cardinality.
- [ ] Mọi accepted operation chưa hoàn tất có ID, reason, age và next action.
- [ ] Missing, duplicate, partial và unknown outcome được đối soát.
- [ ] Backlog drain, SLI/SLO, RTO/RPO và tài nguyên được đo trong fault/recovery.
- [ ] Báo cáo có snapshot, counts, evidence references và owner cho chênh lệch.

## Kết luận

Đối chiếu message được nhận với nghiệp vụ hoàn tất đòi hỏi đếm đúng thực thể và theo dõi đúng vòng đời. Delivery attempt, message logic, business operation và side effect là các đơn vị khác nhau; quan hệ giữa chúng có thể là một-một, một-nhiều hoặc nhiều-một. Khi dùng business operation ID, inbox/outbox, idempotency, trạng thái pending/unknown rõ ràng, watermark và reconciliation ledger, nhóm có thể giải thích mọi operation đã accepted mà không nhầm ack với hoàn tất. Kết hợp đối soát dữ liệu với queue metrics, fault timeline, SLI/SLO và RTO/RPO giúp chứng minh luồng sự kiện đã phục hồi đúng về nghiệp vụ, không chỉ healthy ở tầng broker.

