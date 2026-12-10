# Kiểm tra trạng thái cuối cùng sau khi phục hồi

## Mục tiêu và phạm vi

Một quy trình có lỗi không nhất thiết kết thúc ngay tại thời điểm exception được ném ra. Hệ thống có thể retry một bước, khôi phục transaction, phát lại message, hoàn tác một phần thay đổi, đối soát với nhà cung cấp hoặc chuyển một trường hợp sang hàng đợi xử lý thủ công. Trong suốt quá trình đó, trạng thái tạm thời có thể thay đổi nhiều lần. Một test chỉ xác minh rằng exception đã được bắt, retry đã chạy hoặc recovery handler trả về không lỗi vẫn chưa chứng minh nghiệp vụ đã trở lại trạng thái an toàn.

Điều cần kiểm tra là trạng thái cuối cùng sau khi quy trình phục hồi kết thúc theo hợp đồng. Trạng thái đó có thể là thành công hoàn chỉnh, thất bại đã được xử lý an toàn, đã bù trừ, đang chờ đối soát với một mã theo dõi rõ ràng, hoặc cần con người can thiệp. Không phải mọi recovery đều phải biến thao tác ban đầu thành thành công. Recovery đúng nghĩa là đưa hệ thống tới một kết quả được phép, nhất quán và có thể giải thích; đồng thời không để lại side effect ngoài dự kiến, công việc bị mất hoặc dữ liệu ở trạng thái không thể tiếp tục.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào thiết kế test xác minh trạng thái cuối cùng sau recovery. Người kiểm thử cần xác định trạng thái đích, invariant phải đúng, thành phần nào là nguồn sự thật, những side effect cần tồn tại hoặc không được tồn tại, công việc còn pending có được phép hay không, và thời điểm nào được coi là recovery hoàn tất. Bài học cũng đề cập retry, compensation, reconciliation, eventual consistency, dead-letter queue, recovery lặp lại, fault injection và cách kiểm tra nhiều hệ thống mà không giả định có một transaction phân tán bao trùm tất cả.

Sau bài học, người học có thể:

- Phân biệt trạng thái cuối cùng với trạng thái trung gian trong quy trình recovery.
- Xác định các terminal state được phép theo requirement.
- Viết invariant nghiệp vụ phải đúng sau khi phục hồi.
- Phân biệt recovery hoàn tất với handler chạy xong hoặc retry được gọi.
- Kiểm tra dữ liệu bền vững sau commit, rollback và compensation.
- Kiểm tra side effect đã tạo, chưa tạo hoặc cần được bù trừ.
- Xác định nguồn sự thật cho từng trạng thái trong hệ thống phân tán.
- Kiểm tra eventual consistency bằng điều kiện hội tụ và deadline rõ ràng.
- Thiết kế test cho retry, duplicate recovery, crash và reconciliation.
- Xác minh dead-letter hoặc manual intervention không bị coi nhầm là thành công.
- Kiểm tra recovery idempotent và khả năng tiếp tục sau khi worker restart.
- Dùng fault injection và đồng bộ hóa xác định để tái hiện failure.
- Lưu bằng chứng đủ để truy vết trạng thái cuối về requirement và lịch sử recovery.

## 1. Trạng thái cuối cùng là gì?

### 1.1. Không đồng nhất trạng thái cuối với kết quả của một hàm

Một recovery handler có thể trả về SUCCESS trong khi:
- Bản ghi nghiệp vụ chưa commit.
- Một message cần phát lại vẫn còn trong queue.
- Provider bên ngoài đã thực hiện side effect nhưng local database chưa cập nhật.
- Compensation mới hoàn tất một nửa.
- Một bản ghi ở trạng thái IN_PROGRESS bị bỏ quên.
- Event cuối cùng chưa được consumer xử lý.
- Retry đã vượt giới hạn nhưng lỗi bị nuốt.

Vì vậy, giá trị trả về của handler chỉ là một tín hiệu. Test cần đọc trạng thái bền vững và quan sát boundary có liên quan để xác minh kết quả cuối.

### 1.2. Terminal state phụ thuộc nghiệp vụ

Terminal state là trạng thái mà quy trình hiện tại đã đạt một kết quả được định nghĩa và không còn bước tự động nào cần chạy trong phạm vi workflow đó. Các ví dụ:

- COMPLETED: thao tác hoàn tất.
- REJECTED: yêu cầu bị từ chối theo quy tắc.
- CANCELLED: thao tác được hủy và các hiệu ứng cần thiết đã được xử lý.
- COMPENSATED: các bước trước đã được bù trừ theo policy.
- FAILED_FINAL: thất bại không retry tự động và đã được ghi nhận.
- MANUAL_REVIEW: chuyển cho người có trách nhiệm xử lý.
- RECONCILED: trạng thái local đã được đối chiếu với hệ thống ngoài.

Các tên này chỉ là ví dụ. Một hệ thống có thể dùng tên khác hoặc có nhiều terminal state. Requirement phải xác định trạng thái nào được phép cho từng tình huống.

### 1.3. Terminal không có nghĩa là thành công

Một quy trình có thể phục hồi đúng bằng cách kết thúc ở REJECTED hoặc COMPENSATED. Ví dụ:
- Payment bị provider từ chối; order không được đánh dấu PAID.
- Hết hàng sau khi reservation thất bại; payment authorization được void.
- Một workflow không thể tiếp tục; tài nguyên đã giữ được release.
- Một message không hợp lệ được chuyển dead-letter và tạo incident theo policy.

Test không được yêu cầu trạng thái SUCCESS trong mọi trường hợp. Expected terminal state phải xuất phát từ business rule và recovery policy.

### 1.4. Trạng thái trung gian không phải terminal state

Các trạng thái thường biểu thị công việc còn tiếp diễn:
- PENDING.
- IN_PROGRESS.
- RETRY_WAIT.
- COMPENSATING.
- RECONCILING.
- OUTBOX_PENDING.
- ACK_PENDING.
- LEASED.

Nếu workflow có thể kết thúc ở một trạng thái chờ có chủ đích, ví dụ MANUAL_REVIEW, phải phân biệt trạng thái đó với công việc bị kẹt. Một trạng thái pending chỉ được coi là kết quả hợp lệ khi có owner, lý do, deadline hoặc quy trình tiếp theo theo contract.

### 1.5. Trạng thái cuối và trạng thái resource có thể khác nhau

Một operation có thể COMPLETED nhưng resource sau đó đổi trạng thái bởi thao tác khác. Ví dụ command tạo order đã hoàn tất, rồi order bị hủy. Khi kiểm tra recovery, cần phân biệt:
- Kết quả của operation ban đầu.
- Trạng thái hiện tại của resource.
- Lịch sử chuyển trạng thái.
- Trạng thái workflow hoặc saga.

Không kết luận recovery sai chỉ vì resource hiện tại khác kết quả ban đầu nếu một hành động nghiệp vụ hợp lệ đã xảy ra sau đó. Dùng operation ID, version hoặc event sequence để xác định phạm vi quan sát.

## 2. Xác định terminal state được phép

### 2.1. Bắt đầu từ requirement và recovery policy

Mỗi failure mode cần xác định:
- Điều kiện kích hoạt.
- Bước đã hoàn thành trước khi lỗi xảy ra.
- Side effect có thể đã xảy ra.
- Recovery action được phép.
- Trạng thái đích.
- Những trạng thái không được phép.
- Điều kiện kết thúc hoặc chuyển giao.
- Nguồn dữ liệu chứng minh kết quả.

Không tự suy luận rằng retry phải tiếp tục vô hạn hoặc compensation luôn có thể hoàn tác mọi thứ.

### 2.2. Ví dụ workflow đặt hàng

Giả sử quy trình gồm:
1. Reserve inventory.
2. Authorize payment.
3. Create order.
4. Confirm shipment request.

Nếu authorize payment thất bại:
- Reservation phải được release nếu đã tạo.
- Order không được chuyển sang CONFIRMED.
- Không được tạo shipment request.
- Workflow có thể kết thúc REJECTED hoặc FAILED_FINAL tùy policy.
- Audit record phải giữ nguyên nguyên nhân.

Nếu shipment request thất bại sau khi order đã được tạo:
- Workflow có thể retry shipment.
- Hoặc cancel order và void payment authorization.
- Hoặc chuyển MANUAL_REVIEW nếu provider không xác định kết quả.
Terminal state phụ thuộc quy tắc nghiệp vụ, không chỉ loại exception.

### 2.3. Ma trận failure mode và terminal state

| Failure mode | Recovery action | Terminal state có thể hợp lệ | Invariant chính |
|---|---|---|---|
| Validation fail trước side effect | Dừng | REJECTED | Không có business effect |
| Temporary database error | Retry transaction | COMPLETED hoặc FAILED_FINAL | Không có partial write |
| Payment decline | Dừng, xử lý kết quả nghiệp vụ | REJECTED | Không đánh dấu PAID |
| Shipment timeout, chưa rõ kết quả | Reconcile provider | RECONCILED hoặc MANUAL_REVIEW | Không tạo shipment trùng |
| Inventory reserved, payment fail | Release reservation | COMPENSATED | Không còn reservation active |
| Message payload không hợp lệ | Dead-letter và alert | QUARANTINED/MANUAL_REVIEW | Message không bị xử lý như thành công |
| Worker crash sau commit | Replay/recover | COMPLETED | Không lặp side effect |
| Compensation thất bại | Retry compensation hoặc manual | COMPENSATION_PENDING/MANUAL_REVIEW | Không tuyên bố đã bù trừ |

Bảng cần được điều chỉnh theo state model của sản phẩm. Một trạng thái như COMPENSATION_PENDING thường chưa phải terminal nếu còn retry tự động; chỉ coi là kết quả chuyển giao khi policy quy định rõ.

### 2.4. Định nghĩa điều kiện kết thúc

Một recovery được coi là kết thúc khi các điều kiện đã định được thỏa:
- State machine ở một terminal state được phép.
- Các transaction cần thiết đã commit hoặc rollback.
- Các side effect bắt buộc đã được xác nhận.
- Các side effect không được phép không xuất hiện.
- Không còn retry hoặc compensation tự động đang chạy cho operation đó.
- Các công việc pending còn lại đã được ghi rõ và giao cho owner hợp lệ nếu policy cho phép.
- Operation ID có thể truy vết tới kết quả và bằng chứng.

Đừng dùng “không còn exception” làm điều kiện duy nhất.

## 3. Viết invariant cho trạng thái cuối

### 3.1. Invariant mô tả điều phải luôn đúng

Invariant là điều kiện phải đúng ở trạng thái được kiểm tra, bất kể đường recovery nào đã dẫn đến đó. Ví dụ:
- Một payment command không tạo quá một capture.
- Order ở CANCELLED không còn reservation active.
- Order ở PAID có một payment reference hợp lệ.
- Shipment đã tạo phải liên kết đúng order.
- Tổng số lượng đã cấp phát không vượt tồn kho.
- Một workflow terminal không còn task tự động có thể thực thi.
- Mọi external operation không xác định phải có reconciliation record.

Invariant thường mạnh hơn một assertion trên field status. Một status có thể đúng trong khi các dữ liệu liên quan không nhất quán.

### 3.2. Invariant theo entity và quan hệ

Kiểm tra:
- Entity tồn tại hoặc không tồn tại đúng yêu cầu.
- Foreign key và association đúng.
- State của các entity liên quan tương thích.
- Không có record orphan.
- Version hoặc sequence tăng đúng.
- Các dòng chi tiết khớp tổng hợp.
- Resource ownership và tenant không bị đổi.

Ví dụ order COMPENSATED phải không còn inventory reservation đang active cho chính order đó, nhưng có thể vẫn giữ reservation history ở trạng thái RELEASED để audit.

### 3.3. Invariant theo số lượng và tiền

Với giao dịch tài chính hoặc kho:
- Tổng debit bằng tổng credit theo ledger rule.
- Số capture không vượt số authorization theo policy.
- Refund không vượt số tiền có thể hoàn.
- Inventory on-hand và reserved không âm.
- Tổng lượng release không vượt lượng đã reserve.
- Retry không tạo thêm ledger entry cho cùng command ID.

Dùng decimal hoặc minor unit theo contract. Không kiểm tra tiền bằng floating-point equality nếu domain yêu cầu precision chính xác.

### 3.4. Invariant theo lịch sử

Trạng thái cuối có thể đúng nhưng lịch sử sai:
- Order nhảy từ CREATED sang SHIPPED dù chưa CONFIRMED.
- Compensation được ghi hai lần.
- Audit log thiếu failure reason.
- Event sequence đảo thứ tự.
- Operation đã terminal nhưng tiếp tục nhận transition không hợp lệ.

Kiểm tra state history hoặc event log khi thứ tự và khả năng truy vết là requirement. Không assert mọi log nội bộ; chỉ kiểm tra audit evidence thuộc hợp đồng.

### 3.5. Invariant âm

Ngoài điều phải có, ghi rõ điều không được tồn tại:
- Không có payment capture thứ hai.
- Không có active reservation sau compensation.
- Không có event OrderConfirmed khi order bị rejected.
- Không có retry task sau FAILED_FINAL.
- Không có message bị mất giữa queue và dead-letter.
- Không có response success cho operation chưa commit.

Các assertion âm thường phát hiện lỗi mà kiểm tra terminal status bỏ sót.

## 4. Xác định nguồn sự thật và boundary quan sát

### 4.1. Mỗi trạng thái có thể có nguồn sự thật khác nhau

Trong hệ thống phân tán:
- Order state có thể được lưu trong order database.
- Payment result có thể do payment provider xác nhận.
- Message delivery state do broker quản lý.
- Outbox state do service publisher quản lý.
- Inventory state do inventory service quản lý.
- Workflow state do orchestrator lưu.

Không lấy một cache hoặc projection làm bằng chứng duy nhất nếu nó có thể stale. Xác định authoritative source cho từng invariant.

### 4.2. Đọc từ nơi có thẩm quyền

Ví dụ:
- Xác minh capture bằng provider operation ID hoặc ledger record.
- Xác minh transaction rollback bằng cách đọc database sau khi transaction kết thúc.
- Xác minh event publish bằng broker/outbox evidence phù hợp.
- Xác minh consumer effect bằng durable state của consumer.
- Xác minh reservation bằng inventory service hoặc storage có thẩm quyền.

Một mock call hoặc log “sent” không chứng minh provider đã thực hiện side effect. Log có thể hỗ trợ điều tra nhưng không thay authoritative state.

### 4.3. Consistency model

Xác định hệ thống đảm bảo:
- Strong consistency trong một transaction.
- Read-your-writes.
- Eventual consistency.
- At-least-once delivery.
- Ordered processing trong một key/partition.
- Một guarantee khác được mô tả trong contract.

Nếu projection cập nhật bất đồng bộ, test không nên đòi kết quả xuất hiện ngay trong cùng millisecond nếu contract cho phép trễ. Nhưng cũng không được đợi vô hạn; phải có deadline hoặc SLA.

### 4.4. Đọc nhiều nguồn cần correlation

Khi kiểm tra nhiều hệ thống, liên kết bằng:
- Operation ID.
- Business command ID.
- Correlation ID.
- External provider reference.
- Aggregate ID và version.
- Event ID hoặc outbox ID.

Không chỉ ghép theo timestamp gần nhau vì nhiều operation có thể xảy ra đồng thời. Test fixture nên dùng ID riêng và kiểm tra các quan hệ đúng.

### 4.5. Không nhầm trạng thái hiển thị với trạng thái authoritative

UI có thể hiển thị “Đang xử lý” trong khi backend đã hoàn tất nhưng projection chưa cập nhật. Hoặc UI hiển thị “Thành công” từ optimistic update trước khi server commit. Khi test trạng thái cuối, xác định đang kiểm tra:
- Durable business state.
- API read model.
- UI projection.
- Provider state.
- Workflow state.

Nếu sản phẩm cam kết UI hội tụ trong một khoảng thời gian, kiểm tra riêng guarantee đó.

## 5. Recovery hoàn tất và eventual consistency

### 5.1. Hội tụ là điều cần chứng minh

Với hệ thống bất đồng bộ, trạng thái cuối có thể đạt sau một khoảng thời gian. Test cần xác minh các thành phần hội tụ tới trạng thái tương thích:
- Producer đã ghi event.
- Broker đã nhận event.
- Consumer đã xử lý event.
- Projection đã cập nhật.
- Workflow đã đóng.
- External reference đã được lưu.

Một event được publish không có nghĩa consumer đã xử lý. Một message được ack không nhất thiết chứng minh business state đúng nếu consumer ack quá sớm.

### 5.2. Poll theo điều kiện, không sleep cố định

Dùng polling có deadline và điều kiện rõ:
1. Đọc trạng thái authoritative.
2. Kiểm tra invariant.
3. Nếu chưa hội tụ, chờ theo interval phù hợp.
4. Dừng khi tất cả điều kiện đạt hoặc deadline hết.
5. Khi timeout, in trạng thái từng boundary để chẩn đoán.

Không dùng sleep cố định rồi giả định mọi hệ thống đã cập nhật. Sleep dài làm test chậm; sleep ngắn gây flaky.

### 5.3. Deadline dựa trên contract

Deadline nên lấy từ SLA hoặc recovery policy:
- Consumer phải xử lý trong thời gian nào?
- Reconciliation chạy mỗi bao lâu?
- Retry tối đa trong bao lâu?
- Manual review phải được tạo ngay hay sau timeout?
- Projection có freshness target nào?

Nếu chưa có deadline, ghi requirement gap thay vì tự chọn giá trị và xem nó như cam kết sản phẩm.

### 5.4. Kiểm tra không chỉ trạng thái đạt mà còn trạng thái ổn định

Một projection có thể tạm thời đúng rồi bị event cũ ghi đè. Với yêu cầu về ordering/version, test cần:
- Quan sát version hoặc sequence.
- Đảm bảo event cũ không làm state lùi.
- Xác minh duplicate event không tạo hiệu ứng mới.
- Kiểm tra trạng thái vẫn đúng sau khi queue drain hoặc replay hoàn tất.

Có thể cần kiểm tra trạng thái sau khi tất cả event liên quan đã được xử lý, không chỉ ở lần đọc đầu tiên đạt điều kiện.

### 5.5. Eventual consistency không cho phép sai invariant

Một số field có thể trễ, nhưng invariant an toàn quan trọng vẫn phải giữ. Ví dụ:
- Dashboard cập nhật chậm được phép.
- Hai payment capture cho cùng command không được phép.
- Read model có thể pending.
- Ledger không được ghi hai lần.
- Email có thể gửi trễ theo SLA.
- Không được gửi email xác nhận thành công khi payment đã bị decline.

Tách điều kiện được phép trễ khỏi điều kiện phải đúng ngay.

## 6. Kiểm tra transaction, rollback và commit cuối cùng

### 6.1. Sau commit

Khi recovery thành công bằng transaction, đọc lại database trong transaction mới hoặc connection mới để xác minh dữ liệu đã bền vững:
- Bản ghi chính tồn tại.
- Bản ghi liên quan tồn tại.
- Status và version đúng.
- Unique constraints được giữ.
- Outbox/event intent được ghi đúng.
- Không có partial write.

Không chỉ đọc object trong memory hoặc persistence context còn cache.

### 6.2. Sau rollback

Khi recovery yêu cầu rollback:
- Không có row được commit một phần.
- Không có counter hoặc inventory update còn sót.
- Không có outbox event cho hành động chưa commit.
- Không có success response được lưu.
- Transaction connection đã được trả về pool ở trạng thái sạch.

Dùng connection độc lập để đọc state sau transaction. Một test đọc trong cùng transaction có thể nhìn thấy dữ liệu chưa commit và đưa ra kết luận sai.

### 6.3. Retry transaction

Nếu database serialization failure hoặc deadlock dẫn đến retry transaction:
- Mỗi lần retry phải dùng cùng logical command.
- Transaction thất bại không để lại partial data.
- Chỉ một transaction cuối cùng commit.
- Side effect ngoài transaction không được thực hiện lặp ngoài policy.
- Retry count và backoff tuân theo giới hạn.

Nếu transaction callback chứa external call, retry callback có thể lặp side effect. Test cần phát hiện và kiến trúc nên tách external side effect khỏi đoạn transaction có thể replay.

### 6.4. Commit thành công nhưng response thất lạc

Đây là trường hợp client có thể gửi lại. Test phải xác minh:
- Business state đã commit.
- Idempotency record hoặc operation result đã commit.
- Retry không tạo resource mới.
- Response được replay hoặc trạng thái hiện tại được trả theo contract.
- Audit cho thấy nhiều attempts nhưng một operation.

## 7. Kiểm tra compensation và rollback nghiệp vụ

### 7.1. Compensation không phải database rollback

Trong workflow nhiều bước, một hành động đã hoàn tất ở service A có thể cần một hành động bù ở service B. Ví dụ:
- Release inventory reservation.
- Void payment authorization.
- Cancel shipment.
- Revoke issued entitlement.

Compensation là một business action mới có thể có lỗi riêng, không xóa lịch sử đã xảy ra. Test cần kiểm tra trạng thái sau compensation và các record audit giữ đúng lịch sử.

### 7.2. Compensation có tính idempotent

Compensation có thể bị retry khi worker crash hoặc message được giao lại. Cùng compensation command không được release cùng reservation hai lần hoặc tạo refund lặp.

Kiểm tra:
- Cùng compensation ID được xử lý nhiều lần.
- State chỉ chuyển sang COMPENSATED một lần về mặt hiệu ứng.
- Compensation không chạy khi bước gốc chưa thành công.
- Compensation không vượt số lượng/giá trị đã thực hiện.
- Retry sau khi compensation đã hoàn tất replay kết quả.
- Compensation failure có trạng thái và recovery path rõ.

### 7.3. Thứ tự bù trừ

Nếu workflow có các bước phụ thuộc, compensation thường chạy theo thứ tự ngược hoặc theo policy. Không tự giả định mọi saga phải đảo ngược hoàn toàn; requirement có thể quy định cách khác.

Ví dụ:
- Reserve inventory.
- Authorize payment.
- Create shipment.

Nếu create shipment thất bại, policy có thể cancel shipment request nếu có, void authorization, rồi release inventory. Test cần xác minh quan hệ trước-sau chỉ ở các bước bắt buộc.

### 7.4. Compensation một phần

Nếu void payment thành công nhưng release inventory thất bại:
- Workflow chưa được coi là COMPENSATED hoàn toàn.
- State có thể là COMPENSATION_PENDING.
- Có retry hoặc manual task cho inventory.
- Payment authorization đã void không được void lần nữa ngoài policy.
- Order không được báo thành công.

Test cần xác minh trạng thái hỗn hợp được thể hiện rõ và không bị ép thành một terminal status sai.

### 7.5. Compensation không thể hoàn tác hoàn toàn

Một email đã gửi không thể thu hồi; một thông báo đã phát có thể đã được đọc. Trong trường hợp đó, compensation có thể là hành động khắc phục, ví dụ gửi thông báo đính chính. Requirement cần mô tả kết quả mong đợi. Test xác minh compensation được phát đúng và trạng thái audit giải thích được sự kiện ban đầu.

## 8. Kiểm tra reconciliation với hệ thống bên ngoài

### 8.1. Vì sao cần reconciliation?

Khi timeout hoặc mất kết nối, local service có thể không biết provider đã thực hiện thao tác hay chưa. Reconciliation đối chiếu local intent với authoritative provider state để quyết định:
- Xác nhận thành công.
- Đánh dấu thất bại.
- Retry an toàn.
- Thực hiện compensation.
- Chuyển manual review.

Không suy ra provider thất bại chỉ từ việc local không nhận response.

### 8.2. Dữ liệu đối chiếu

Có thể cần:
- Local operation ID.
- Provider operation ID.
- Idempotency key.
- Amount và currency.
- Resource/customer reference.
- Provider status.
- Timestamp và version.
- Correlation ID.

Test cần xác minh match đúng giao dịch và không đối chiếu nhầm hai thao tác có amount giống nhau.

### 8.3. Kết quả reconciliation

| Local state | Provider state | Kết quả cần xác định |
|---|---|---|
| PENDING_UNKNOWN | Captured | Cập nhật local thành PAID/COMPLETED |
| PENDING_UNKNOWN | Declined | Chuyển FAILED/REJECTED theo policy |
| PENDING_UNKNOWN | Not found | Retry hoặc tiếp tục query theo policy |
| COMPLETED | Captured | Không tạo capture mới |
| COMPLETED | Declined | Phát hiện inconsistency và xử lý theo policy |
| CANCEL_REQUESTED | Captured | Có thể cần refund/compensation |
| REFUND_PENDING | Refunded | Đóng refund operation |
| REFUND_PENDING | Still captured | Retry/reconcile, không báo refund hoàn tất |

Đây là các tình huống minh họa; trạng thái provider và cách xử lý phải theo contract của nhà cung cấp.

### 8.4. Reconciliation lặp lại

Reconciliation job có thể chạy nhiều lần:
- Cùng provider result không tạo update hoặc event trùng.
- Version cũ không ghi đè state mới.
- Hai job đồng thời không tạo duplicate compensation.
- Kết quả không rõ tiếp tục pending theo deadline.
- Khi provider state thay đổi, transition chỉ được phép theo state machine.

### 8.5. Không tự động sửa sai khi thiếu bằng chứng

Nếu local và provider state mâu thuẫn, hệ thống không nên tự chọn kết quả có lợi mà không có policy. Test có thể kỳ vọng:
- Đánh dấu RECONCILIATION_REQUIRED.
- Tạo case manual.
- Giữ nguyên bằng chứng gốc.
- Không phát event success.
- Không tạo side effect bù trừ nếu chưa đủ thông tin.

## 9. Kiểm tra retry và recovery lặp lại

### 9.1. Retry phải có giới hạn và điều kiện

Test xác minh:
- Chỉ lỗi được phân loại retryable mới được retry.
- Số lần thử tối đa rõ ràng.
- Backoff và deadline theo policy.
- Retry giữ nguyên operation ID/idempotency key.
- Terminal failure không bị retry tiếp.
- Hết retry chuyển sang trạng thái có thể quan sát.

### 9.2. Recovery handler có thể chạy nhiều lần

Một recovery job có thể được kích hoạt:
- Bởi scheduler lặp.
- Bởi queue redelivery.
- Sau worker restart.
- Bởi operator chạy lại.
- Bởi hai worker cùng claim.

Recovery nên an toàn khi được chạy lại theo cùng operation ID. Test:
1. Chạy recovery lần đầu.
2. Đọc durable state.
3. Chạy recovery lần hai.
4. Chạy thêm một lần sau restart mô phỏng.
5. So sánh state, side effect count và audit.
6. Xác minh không có hiệu ứng tăng thêm ngoài policy.

### 9.3. At-least-once và duplicate recovery

Nếu queue giao recovery command nhiều lần, consumer cần dedup hoặc idempotent transition. Test duplicate message ở:
- Trước khi claim.
- Khi IN_PROGRESS.
- Sau khi COMPLETED.
- Sau khi worker commit nhưng ack thất bại.

### 9.4. Recovery của recovery

Compensation hoặc reconciliation cũng có thể thất bại. Cần mô tả:
- Retry policy riêng.
- State machine riêng hoặc sub-state.
- Escalation.
- Manual owner.
- Deadline.
- Bằng chứng đã thực hiện một phần.

Không để một workflow giữ trạng thái “recovering” mãi mà không có cảnh báo hoặc lối thoát.

## 10. Dead-letter và manual intervention

### 10.1. Dead-letter không đồng nghĩa thành công

Message vào dead-letter queue có thể là kết quả terminal của consumer pipeline, nhưng business operation có thể chưa hoàn tất. Test cần phân biệt:
- Message đã được cách ly.
- Business command đã thất bại.
- Side effect nào đã xảy ra.
- Có manual case hay không.
- Có thể replay sau khi sửa dữ liệu hay không.

Không đánh dấu order COMPLETED chỉ vì message đã được ack sau khi chuyển dead-letter.

### 10.2. Manual review là trạng thái có chủ đích

Nếu policy chuyển MANUAL_REVIEW:
- Có case/ticket với operation ID.
- Có reason code và evidence.
- Có owner hoặc queue chịu trách nhiệm.
- Có thời điểm tạo và deadline nếu được quy định.
- Workflow tự động không tiếp tục side effect nguy hiểm.
- Người xử lý có thể quyết định resume, compensate hoặc close.

Test xác minh manual handoff đã được tạo bền vững và có thể truy vết.

### 10.3. Manual action và state transition

Các hành động thủ công cần:
- Authorization.
- Audit actor.
- Reason/comment nếu bắt buộc.
- Optimistic version hoặc concurrency guard.
- Chuyển trạng thái hợp lệ.
- Idempotency hoặc command ID nếu thao tác có thể gửi lại.

Test hai operator cùng xử lý một case, operator dùng version cũ, người không có quyền và hành động lặp.

### 10.4. Terminal state có pending manual task

Một workflow có thể được đóng phần tự động nhưng còn manual task. Ghi rõ hai khái niệm:
- Automation terminal: hệ thống tự động đã dừng và chuyển giao.
- Business terminal: toàn bộ nghĩa vụ nghiệp vụ đã được giải quyết.

Không gộp chúng nếu dashboard hoặc API cần hiển thị khác nhau.

## 11. Kiểm tra thứ tự event và projection sau recovery

### 11.1. Event history và current state

Event log có thể giữ cả event ban đầu và compensation event. Current state phải phản ánh tổng hợp đúng:
- ReservationCreated.
- PaymentAuthorized.
- ShipmentFailed.
- PaymentVoided.
- ReservationReleased.
- WorkflowCompensated.

Test có thể xác minh event sequence và state cuối. Không xóa event gốc để làm như side effect chưa từng xảy ra.

### 11.2. Duplicate và out-of-order event

Consumer có thể nhận duplicate hoặc event đến sai thứ tự theo guarantee của broker. Test:
- Duplicate event không tạo state transition lặp.
- Event cũ không ghi đè version mới.
- Event đến trước prerequisite được buffer/retry hoặc xử lý theo policy.
- Event không hợp lệ được cách ly.
- Sau khi xử lý hết event liên quan, projection hội tụ về expected state.

### 11.3. Version và sequence

Dùng aggregate version, event sequence hoặc monotonic revision để xác minh:
- Không bỏ sót version bắt buộc.
- Không áp dụng event hai lần.
- Không áp dụng event cũ sau event mới.
- Recovery event có quan hệ đúng với event trước.

Timestamp đơn thuần không phải lúc nào cũng đủ để xác định thứ tự nhân quả, đặc biệt khi các máy có clock khác nhau.

### 11.4. Projection rebuild

Nếu projection được rebuild từ event history, test:
- Replay toàn bộ event cho ra cùng business state.
- Duplicate event được xử lý theo policy.
- Compensation event đưa state về kết quả mong muốn.
- Event không hợp lệ được xử lý có kiểm soát.
- Rebuild không phát lại external side effect ngoài ý muốn.

Projection rebuild cần tách read model update khỏi command side effect; replay event để tái tạo view không nên vô tình gửi email hoặc capture payment lần nữa.

## 12. Kiểm thử fault injection để xác minh trạng thái cuối

### 12.1. Đặt failure point có chủ đích

Chèn lỗi tại các điểm:
- Trước transaction.
- Sau claim.
- Sau business write đầu tiên.
- Trước commit.
- Sau commit.
- Sau external provider response.
- Trước khi ghi provider reference.
- Sau khi publish nhưng trước ack.
- Trong compensation.
- Trong reconciliation.
- Trước khi đóng workflow.

Mỗi failure point có thể dẫn đến terminal state khác nhau. Ghi rõ state mong đợi và invariant cho từng điểm.

### 12.2. Crash và exception khác nhau

Exception được bắt trong process có thể cho phép cleanup. Process crash hoặc mất node không chạy finally handler. Test cần phân biệt:
- Exception đồng bộ.
- Timeout.
- Connection reset.
- Process termination.
- Worker restart.
- Broker redelivery.
- Database failover.

Không dùng một exception giả để tuyên bố đã kiểm tra crash recovery nếu process vẫn chạy và cleanup code đã được thực thi.

### 12.3. Kiểm tra restart

Sau khi dừng worker ở failure point:
1. Khởi động worker mới.
2. Đọc durable operation state.
3. Xác minh lease/claim có thể phục hồi.
4. Tiếp tục hoặc đối soát theo policy.
5. Đọc trạng thái cuối từ nguồn sự thật.
6. Xác minh không duplicate side effect và không mất task.

### 12.4. Deterministic fault injection

Ưu tiên hook, fake transport, controllable database failure, broker test harness hoặc provider simulator có trạng thái. Tránh dựa vào timing ngẫu nhiên hoặc mất mạng không kiểm soát khi cần tái hiện chính xác một failure window.

### 12.5. Ma trận failure point và assertion

| Failure point | Expected recovery | Final assertions |
|---|---|---|
| Trước commit | Rollback hoặc retry | Không partial write |
| Sau commit, trước response | Replay | Một business resource |
| Sau provider effect | Reconcile | Một external effect |
| Sau publish, trước ack | Redelivery an toàn | Một logical consumer effect |
| Trong compensation | Retry/hand-off | Không báo compensated sớm |
| Trong reconciliation | Tiếp tục hoặc manual | Không tự kết luận sai |
| Sau terminal commit | Không chạy lại effect | State và audit ổn định |

## 13. Thiết kế assertion cho trạng thái cuối

### 13.1. Assert nhiều lớp

Một test recovery có thể cần kiểm tra:
1. API hoặc command result.
2. Workflow state.
3. Durable business records.
4. Quan hệ giữa các records.
5. External operation state.
6. Outbox/queue state.
7. Audit history.
8. Pending retry/manual task.

Không phải test nào cũng cần tất cả các lớp. Chọn các assertion chứng minh guarantee của condition, và ghi rõ những boundary chưa được kiểm tra.

### 13.2. Assert terminal state và invariant

Ví dụ:
- workflow.status == COMPENSATED.
- order.status == CANCELLED.
- reservation.active == false.
- payment.authorization.status == VOIDED.
- count(active_reservation for order) == 0.
- count(payment_capture for command) == 0.
- recovery_task.pending == false.

Đây là pseudo-assertion; schema và state name thực tế phải theo sản phẩm.

### 13.3. Assert không còn việc tự động ngoài dự kiến

Kiểm tra:
- Không còn retry task cho terminal operation.
- Không còn lease active.
- Không còn outbox item chưa xử lý nếu workflow yêu cầu publish xong.
- Không có message bị mất hoặc bị ack sai.
- Không có compensation đang pending khi state là COMPENSATED.
- Không có duplicate scheduled job.

Nếu manual review là terminal của automation, manual task phải tồn tại và automatic retry phải dừng.

### 13.4. Assert tính ổn định sau một khoảng quan sát

Với event-driven system, trạng thái có thể đạt rồi bị event cũ ghi đè. Khi requirement yêu cầu monotonic state hoặc terminal state không thể đảo ngược, kiểm tra:
- Sau khi queue drain, state vẫn terminal.
- Replay event cũ không làm state lùi.
- Retry recovery không tạo thêm side effect.
- Terminal transition không bị thay bởi stale worker.

Dùng version và deterministic replay để xác minh, không chỉ đợi một khoảng thời gian tùy ý.

### 13.5. Không assert dữ liệu ngoài phạm vi

Một test cho order recovery không nên kiểm tra toàn bộ log hệ thống hoặc mọi bảng không liên quan. Giữ assertion gắn với requirement để test dễ chẩn đoán và ít phụ thuộc cấu trúc implementation.

## 14. Ví dụ thực hành: phục hồi đơn hàng sau lỗi thanh toán

Giả sử workflow:
1. Reserve 2 sản phẩm.
2. Gửi yêu cầu authorize payment.
3. Provider trả decline.
4. Recovery release reservation.
5. Workflow đóng ở REJECTED.

### 14.1. Terminal state và invariant

| Boundary | Expected final state |
|---|---|
| Workflow | REJECTED |
| Order | Không được CONFIRMED |
| Inventory reservation | RELEASED hoặc không còn active |
| Payment | DECLINED, không có capture |
| Shipment | Không được tạo |
| Retry queue | Không còn retry authorize nếu decline là terminal |
| Audit | Có lý do decline và compensation release |

### 14.2. Test state cuối

~~~python
def test_declined_payment_releases_inventory_and_closes_order(system):
    order_id = system.place_order(items=[item("P-1", quantity=2)])
    system.payment_provider.set_next_result("DECLINED")

    system.run_recovery_until_terminal(order_id)

    assert system.workflow_state(order_id) == "REJECTED"
    assert system.order_state(order_id) != "CONFIRMED"
    assert system.active_reservation_quantity(order_id) == 0
    assert system.payment_capture_count(order_id) == 0
    assert system.shipment_count(order_id) == 0
    assert system.pending_automatic_tasks(order_id) == 0
    assert system.audit_has_reason(order_id, "PAYMENT_DECLINED")
~~~

Test này cần xác định run_recovery_until_terminal dùng deadline theo policy. Nếu release reservation là bất đồng bộ, cần đọc trạng thái inventory authoritative thay vì chỉ kiểm tra lệnh release đã được gửi.

### 14.3. Test compensation bị lỗi

Giả lập release reservation timeout:
- Workflow không được chuyển COMPENSATED.
- Reservation giữ trạng thái cần retry hoặc đối soát.
- Payment decline vẫn được ghi nhận.
- Không tạo shipment.
- Recovery task được lưu với retry policy.
- Khi release thành công ở lần tiếp theo, workflow chuyển terminal state theo contract.
- Chạy recovery thêm lần nữa không release hoặc audit effect trùng.

### 14.4. Test crash sau khi release nhưng trước khi ghi workflow state

Giả lập:
1. Inventory provider xác nhận release.
2. Worker crash trước khi ghi workflow transition.
3. Worker mới đọc state.
4. Reconciliation xác minh reservation đã RELEASED.
5. Workflow được cập nhật.
6. Không gửi một release command tạo effect thứ hai nếu provider không idempotent.

Test phải mô phỏng trạng thái provider bền vững qua restart. Một mock reset sau crash sẽ không chứng minh recovery thật.

## 15. Ví dụ thực hành: reconciliation payment timeout

Giả sử local service gửi capture, provider đã thực hiện nhưng response bị timeout. Local state là CAPTURE_PENDING_UNKNOWN.

### 15.1. Expected recovery

- Dùng provider operation ID hoặc idempotency key để query.
- Nếu provider báo CAPTURED, cập nhật local thành PAID.
- Ghi provider reference.
- Phát PaymentCaptured event đúng theo policy.
- Không gửi capture mới.
- Đóng reconciliation task.
- Retry cùng recovery command không tạo capture hoặc event trùng.

### 15.2. Test

~~~python
def test_reconciliation_confirms_capture_without_second_charge(system):
    operation = system.start_capture(order_id="O-9")
    system.provider.complete_capture_but_drop_response(operation.key)

    system.simulate_worker_crash(operation.id)
    system.restart_recovery_worker()
    system.reconcile(operation.id)

    assert system.order_state("O-9") == "PAID"
    assert system.provider_capture_count(operation.key) == 1
    assert system.local_provider_reference(operation.id) is not None
    assert system.payment_captured_event_count(operation.id) == 1
    assert system.reconciliation_state(operation.id) == "RESOLVED"
~~~

Nếu provider không hỗ trợ query hoặc idempotency, expected recovery có thể là MANUAL_REVIEW. Không tự retry capture khi kết quả trước đó chưa xác định.

## 16. Ví dụ thực hành: event consumer và dead-letter

Giả sử consumer nhận OrderConfirmed nhưng payload thiếu order ID. Policy yêu cầu cách ly message, tạo incident và không thay đổi order state.

### 16.1. Expected final state

- Message được chuyển vào dead-letter.
- Consumer không tạo shipment.
- Order state không đổi.
- Có incident record với message ID và reason.
- Message gốc được bảo toàn theo retention policy.
- Không retry vô hạn trên queue chính.
- Nếu message được sửa và replay, replay có audit và kiểm tra idempotency.

### 16.2. Test

~~~python
def test_invalid_event_is_quarantined_without_business_effect(system):
    message = invalid_order_confirmed_event(order_id=None)

    system.publish(message)
    system.drain_consumer()

    assert system.dead_letter_contains(message.id)
    assert system.shipment_count_for_message(message.id) == 0
    assert system.incident_exists(message.id, reason="MISSING_ORDER_ID")
    assert system.main_queue_retry_count(message.id) == 0
~~~

Nếu broker dead-letter operation là bất đồng bộ, cần đợi điều kiện bằng polling có deadline. Kiểm tra dead-letter record không đồng nghĩa workflow nghiệp vụ đã được giải quyết; incident có thể cần manual review.

## 17. Mức kiểm thử phù hợp

### 17.1. Unit test

Dùng unit test để kiểm tra:
- Recovery decision theo failure category.
- State transition hợp lệ/không hợp lệ.
- Compensation plan được tạo đúng.
- Retry eligibility.
- Mapping từ provider status sang domain state.
- Terminal-state predicate.
- Không cho terminal state chuyển ngược theo policy.

Unit test không chứng minh transaction, broker, provider hoặc persistence thật đã hội tụ.

### 17.2. Integration test

Dùng integration test để kiểm tra:
- Transaction commit/rollback.
- Recovery state được lưu bền vững.
- Outbox và queue phối hợp.
- Consumer duplicate handling.
- Retry sau worker restart.
- Compensation với persistence thật.
- Reconciliation query và cập nhật local state.
- Lease, lock và concurrency.
- Durable state sau khi connection/process kết thúc.

### 17.3. Contract test

Dùng contract test để kiểm tra:
- Provider response/status semantics.
- External operation lookup.
- Compensation API request/response.
- Message schema và error code.
- Dead-letter/replay metadata nếu là contract.
- Status và error response mà consumer dựa vào.

Contract test không chứng minh toàn bộ workflow đã hội tụ. Cần integration test cho phối hợp nhiều thành phần.

### 17.4. End-to-end hoặc workflow test

Dùng khi cần xác minh một luồng quan trọng từ command tới terminal state qua nhiều service. Giữ số lượng tập trung vì test rộng thường chậm và khó chẩn đoán. Các unit/integration/contract test chuyên biệt vẫn cần thiết để xác định nguyên nhân khi workflow test fail.

### 17.5. Bảng chọn phạm vi

| Điều kiện | Unit | Integration | Contract/E2E |
|---|---|---|---|
| Chọn recovery action theo error type | Chính | Không bắt buộc | Không |
| State transition rule | Chính | Persistence state | Contract nếu public |
| Rollback local transaction | Không đủ | Chính | Không |
| Compensation qua service | Decision logic | Chính | Contract API liên quan |
| Provider outcome reconciliation | Mapping logic | Chính | Provider contract |
| Consumer dead-letter behavior | Decision logic | Broker integration | Message contract |
| Workflow terminal state | Hỗ trợ | Chính | E2E cho luồng trọng yếu |
| Eventual consistency deadline | Không đủ | Chính | SLA/contract khi công bố |
| Manual handoff | Policy logic | Persistence/task integration | API contract nếu có |

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ assert handler không ném exception | Bỏ sót dữ liệu hoặc side effect sai | Đọc durable state và invariant |
| Coi retry đã chạy là recovery thành công | Retry có thể thất bại hoặc lặp effect | Kiểm tra terminal state |
| Coi mọi recovery phải thành SUCCESS | Ép sai nghiệp vụ khi phải reject/compensate | Định nghĩa terminal state theo failure mode |
| Chỉ kiểm tra field status | Quan hệ và side effect vẫn có thể sai | Kiểm tra invariant liên quan |
| Dùng cache làm nguồn sự thật | Đọc trạng thái stale | Xác định authoritative source |
| Dùng sleep cố định cho eventual consistency | Test chậm và flaky | Poll condition với deadline |
| Đợi vô hạn đến khi hội tụ | Che lỗi kẹt workflow | Dùng SLA/deadline rõ |
| Coi message ack là business completion | Consumer có thể ack trước commit | Kiểm tra durable consumer state |
| Coi dead-letter là thành công nghiệp vụ | Workflow có thể chưa được xử lý | Kiểm tra incident/manual handoff |
| Coi compensation là rollback | Side effect gốc vẫn tồn tại trong lịch sử | Kiểm tra bù trừ và audit |
| Không kiểm tra compensation một phần | Báo terminal quá sớm | Kiểm tra từng resource và pending task |
| Không mô phỏng crash thật | Cleanup path che failure window | Fault injection/process restart |
| Mock provider để chứng minh provider effect | Không phát hiện external duplicate | Provider simulator bền vững hoặc sandbox |
| Recovery không idempotent | Retry recovery tạo thêm side effect | Chạy lặp cùng operation ID |
| Không kiểm tra stale worker | Worker cũ ghi đè kết quả mới | Fencing/version/concurrency test |
| Chỉ kiểm tra state ngay sau một lần đọc | State có thể bị event cũ ghi đè | Kiểm tra sau drain/replay và version |
| Không truy vết terminal state | Không rõ vì sao operation đóng | Lưu reason, operation ID và audit |

## 19. Quy trình thiết kế test trạng thái cuối sau recovery

1. **Đọc requirement:** xác định failure mode và recovery policy.
2. **Phân rã condition:** tách từng failure point và hành động phục hồi.
3. **Xác định terminal state:** liệt kê các kết quả được phép và trạng thái bị cấm.
4. **Viết invariant:** entity, quan hệ, số lượng, tiền, event và side effect.
5. **Xác định authoritative source:** database, provider, broker, workflow store hoặc ledger.
6. **Xác định consistency model:** strong, read-your-writes hoặc eventual consistency.
7. **Đặt điều kiện kết thúc:** terminal predicate và deadline.
8. **Phân tích pending work:** retry, compensation, outbox, reconciliation hoặc manual task.
9. **Thiết kế failure injection:** trước/sau claim, write, commit, external effect và ack.
10. **Thiết kế recovery lặp:** retry, redelivery, worker restart và duplicate command.
11. **Kiểm tra state cuối:** đọc bằng connection hoặc client độc lập.
12. **Kiểm tra side effect âm/dương:** effect phải có và effect không được có.
13. **Kiểm tra lịch sử/version:** transition hợp lệ, audit và event ordering.
14. **Chọn test level:** unit cho decision, integration cho persistence/workflow, contract cho external boundary.
15. **Thu thập bằng chứng:** state snapshot, operation IDs, provider references và trace.
16. **Đánh giá giới hạn:** ghi rõ guarantee chưa được test.
17. **Truy vết:** gắn test với requirement, recovery policy và failure mode.

## 20. Mẫu biểu dùng trong thực tế

### 20.1. Mẫu recovery requirement

| Field | Nội dung |
|---|---|
| Requirement ID | REC-001 |
| Operation ID | Logical operation |
| Failure point | Bước xảy ra lỗi |
| Failure category | Retryable / Terminal / Unknown |
| Completed steps | Những bước đã hoàn tất |
| Possible side effects | Side effect có thể đã xảy ra |
| Recovery action | Retry / Compensate / Reconcile / Manual |
| Allowed terminal states | Các state được phép |
| Forbidden states | Các state không được phép |
| Completion condition | Điều kiện kết thúc |
| Deadline | Theo SLA/policy |
| Authoritative source | Nơi xác minh |

### 20.2. Mẫu terminal invariant

| Field | Nội dung |
|---|---|
| Invariant ID | INV-REC-001 |
| Requirement ID | REC-001 |
| Terminal state | COMPENSATED |
| Entity conditions | Order state, reservation state |
| Relationship conditions | Foreign key/resource linkage |
| Count/value conditions | Capture count, stock, amount |
| Required side effects | Release event/audit |
| Forbidden side effects | Shipment, duplicate capture |
| Pending work | Không còn auto task hoặc có manual task |
| Evidence source | DB/provider/broker/workflow |
| Observation deadline | SLA/policy |

### 20.3. Mẫu recovery test case

| Field | Nội dung |
|---|---|
| Test ID | TC-REC-001 |
| Requirement ID | REC-001 |
| Initial state | State trước failure |
| Injected failure | Điểm và loại lỗi |
| Recovery trigger | Retry/restart/reconcile |
| Expected terminal state | State cuối |
| Required invariants | Điều phải đúng |
| Forbidden effects | Side effect không được có |
| Pending work | Trạng thái task còn lại |
| Observation boundary | DB/provider/broker |
| Deadline | Giới hạn hội tụ |
| Evidence | State snapshot, trace, IDs |

### 20.4. Mẫu state snapshot

| Component | Expected | Actual | Source |
|---|---|---|---|
| Workflow | COMPENSATED | Giá trị đọc được | Workflow store |
| Order | CANCELLED | Giá trị đọc được | Order DB |
| Inventory | No active reservation | Giá trị đọc được | Inventory service |
| Payment | VOIDED | Giá trị đọc được | Provider/ledger |
| Outbox | Drained | Giá trị đọc được | Outbox store |
| Manual task | None | Giá trị đọc được | Case management |

### 20.5. Mẫu failure evidence

| Field | Nội dung |
|---|---|
| Failure ID | REC-FAIL-001 |
| Requirement/Condition | REC-001 |
| Operation ID | Logical command |
| Failure injection point | Trước/sau commit hoặc external call |
| Recovery attempts | Số lần và timestamp |
| Expected terminal state | State được yêu cầu |
| Actual state | State quan sát |
| Violated invariant | Điều kiện sai |
| Pending work | Retry/compensation/manual |
| Authoritative evidence | DB/provider/broker |
| Trace references | Correlation và event IDs |
| Classification | Product defect / Environment / Requirement gap |

### 20.6. Mẫu terminal-state review

| Câu hỏi | Kết quả |
|---|---|
| Terminal state có được requirement cho phép? | Yes / No |
| Mọi invariant nghiệp vụ đã đúng? | Yes / No |
| Side effect bắt buộc đã được xác nhận? | Yes / No |
| Side effect bị cấm không xuất hiện? | Yes / No |
| Nguồn sự thật đã được đọc? | Yes / No |
| Eventual consistency đã hội tụ trong deadline? | Yes / No / N/A |
| Retry/compensation tự động còn pending? | Yes / No |
| Manual handoff có owner và evidence? | Yes / No / N/A |
| Recovery chạy lặp có an toàn? | Yes / No |
| Audit và correlation đầy đủ? | Yes / No |
| Giới hạn bằng chứng đã ghi? | Yes / No |

## 21. Checklist trước khi bàn giao

- [ ] Failure mode và recovery policy được xác định.
- [ ] Terminal state được phép được liệt kê rõ.
- [ ] Trạng thái trung gian không bị coi nhầm là terminal.
- [ ] Recovery hoàn tất được phân biệt với handler return hoặc retry invocation.
- [ ] Invariant nghiệp vụ được viết rõ.
- [ ] Kiểm tra cả điều phải có và điều không được có.
- [ ] Entity, relation, count, amount và version được xác minh.
- [ ] Authoritative source cho từng state được xác định.
- [ ] Cache/projection không bị dùng làm bằng chứng duy nhất khi có thể stale.
- [ ] Consistency model và deadline hội tụ được ghi.
- [ ] Transaction commit/rollback được đọc từ connection độc lập.
- [ ] Compensation được kiểm tra theo từng bước.
- [ ] Compensation một phần không bị báo hoàn tất.
- [ ] Reconciliation xác minh đúng provider operation.
- [ ] Unknown outcome không bị coi là thất bại chắc chắn.
- [ ] Retry và recovery lặp không tạo side effect trùng.
- [ ] Crash/restart được kiểm tra ở failure windows quan trọng.
- [ ] Dead-letter có incident hoặc manual handoff theo policy.
- [ ] Manual task có owner, reason và authorization.
- [ ] Event duplicate/out-of-order không làm state lùi.
- [ ] Projection được kiểm tra sau khi event liên quan đã xử lý.
- [ ] Không còn automatic task ngoài dự kiến ở terminal state.
- [ ] Manual pending work được thể hiện rõ nếu được phép.
- [ ] Test dùng synchronization/polling xác định, không phụ thuộc sleep tùy tiện.
- [ ] Mỗi assertion truy vết được tới requirement và boundary.
- [ ] Evidence đủ để điều tra nhưng không làm lộ dữ liệu nhạy cảm.
- [ ] Giới hạn của test được ghi lại.

## Kết luận

Kiểm tra recovery phải chứng minh hệ thống đã đạt một kết quả cuối cùng được phép và mọi invariant nghiệp vụ đều đúng. Kết quả đó có thể là COMPLETED, REJECTED, COMPENSATED, RECONCILED hoặc một trạng thái chuyển giao như MANUAL_REVIEW theo policy. Một handler trả về thành công, một retry đã chạy hay một message đã được ack chưa đủ chứng minh workflow đã phục hồi.

Hãy xác định terminal state, nguồn sự thật, side effect cần có hoặc bị cấm, công việc còn pending và deadline hội tụ. Kiểm tra dữ liệu bền vững qua transaction, provider, broker và workflow store; dùng fault injection để bao phủ crash windows; chạy recovery lặp để xác minh không tạo hiệu ứng trùng. Với eventual consistency, đợi theo điều kiện có deadline và kiểm tra state sau khi các event liên quan đã được xử lý. Mỗi test cần gắn trạng thái cuối với invariant, failure mode và bằng chứng cụ thể để kết quả có thể truy vết.

