# Xác minh dữ liệu đã xác nhận không bị mất ngoài mục tiêu cho phép

Sau một sự cố database, broker hoặc storage, hệ thống có thể khởi động lại và tiếp tục nhận request nhưng vẫn đã mất một phần dữ liệu trước đó. Vì vậy, kiểm thử phục hồi phải xác minh điều gì đã được xác nhận với caller trước sự cố còn tồn tại sau recovery. Chỉ kiểm tra database healthy, replica đã lên primary hoặc API trả HTTP 200 không chứng minh dữ liệu đã được bảo toàn.

**Dữ liệu đã xác nhận** là dữ liệu mà hệ thống đã thông báo hoàn tất theo hợp đồng với caller, chẳng hạn transaction commit thành công, producer nhận acknowledgement có ý nghĩa durability đã định, hoặc API trả kết quả thành công sau khi ghi. Nếu dữ liệu đó biến mất sau crash/failover vượt quá mức mất dữ liệu cho phép, hệ thống đã vi phạm cam kết độ bền.

Bài kiểm thử cần xác định chính xác mốc nào được xem là xác nhận, ghi lại từng thao tác đã nhận xác nhận, tạo sự cố trong điều kiện có tải, phục hồi hệ thống và đối soát từng thao tác với source of truth. Kết luận phải phân biệt dữ liệu chưa gửi, đã gửi nhưng chưa được xác nhận, đã xác nhận, và kết quả chưa xác định do response bị mất.

## 1. Mục tiêu của kiểm thử dữ liệu đã xác nhận

Mục tiêu là chứng minh dữ liệu mà hệ thống đã xác nhận không bị mất vượt quá mục tiêu RPO và hợp đồng durability. Các câu hỏi chính:

- Khi nào caller được phép coi thao tác ghi là thành công?
- Acknowledgement có bảo đảm dữ liệu đã commit, flush xuống storage hay replicate đến quorum?
- Những thao tác nào đã nhận xác nhận trước thời điểm fault?
- Sau recovery, những thao tác đó còn tồn tại và đọc được không?
- Có thao tác nào bị mất, trùng, đảo thứ tự hoặc chỉ tồn tại ở một node đã hỏng?
- Dữ liệu nào chưa được xác nhận và được phép mất hoặc retry theo hợp đồng?
- Mốc bắt đầu và kết thúc của RPO được xác định thế nào?
- Có đủ bằng chứng độc lập để chứng minh kết quả không?

Không được suy ra durability từ status code chung. Một API có thể trả success ngay sau khi ghi vào memory buffer, trong khi một API khác chỉ trả success sau khi transaction đã commit theo cấu hình đồng bộ. Cùng một từ “success” có thể đại diện cho những mức bảo đảm khác nhau.

## 2. Phân biệt các giai đoạn của một thao tác ghi

Một thao tác ghi có thể đi qua nhiều trạng thái. Cần định nghĩa từng trạng thái theo hệ thống thực tế:

1. **Created:** ứng dụng tạo logical operation và operation ID.
2. **Submitted:** request được gửi đến database, broker hoặc service ghi dữ liệu.
3. **Received:** server đã nhận request.
4. **Accepted:** server chấp nhận request để xử lý, có thể mới nằm trong memory/queue.
5. **Committed:** transaction hoặc thao tác logic đã commit theo semantics của hệ thống.
6. **Durable locally:** dữ liệu đã được ghi bền vững trên storage theo guarantee được cấu hình.
7. **Replicated:** dữ liệu đã được truyền đến replica hoặc quorum theo chính sách.
8. **Acknowledged:** caller nhận xác nhận thành công theo hợp đồng API.
9. **Observed:** dữ liệu có thể được đọc lại từ read path hoặc source of truth.

Không phải hệ thống nào cũng có đủ các trạng thái này hoặc dùng cùng thứ tự. Ví dụ, một broker có thể acknowledge sau khi leader ghi local log nhưng trước khi follower replicate; một database có thể commit transaction với synchronous replication hoặc asynchronous replication. Gói kiểm thử phải ghi rõ semantics đang áp dụng.

### Những trạng thái không được đánh đồng

| Trạng thái | Ý nghĩa | Có thể kết luận đã bền vững không? |
| --- | --- | --- |
| Request đã gửi | Client đã phát request | Không |
| Server đã nhận | Request đến process/server | Không |
| Accepted/queued | Server nhận vào hàng đợi hoặc buffer | Không, trừ khi hợp đồng định nghĩa durability tại đây |
| Transaction commit | Logic transaction đã commit | Phụ thuộc commit/durability configuration |
| Local durable write | Đã flush theo guarantee local storage | Không chứng minh có bản sao ở failure domain khác |
| Quorum/replica acknowledged | Đã đạt điều kiện replication đã định | Phụ thuộc quorum, topology và failure model |
| Caller acknowledged | Caller nhận success | Đây là mốc kiểm thử nếu hợp đồng định nghĩa success là cam kết durability |
| Read-after-write visible | Có thể đọc thấy dữ liệu | Không tự chứng minh dữ liệu sống sót qua mọi failure |

Định nghĩa một trạng thái acknowledged có thể kiểm tra được. Nếu API trả success trước khi ghi durable, tài liệu phải mô tả rõ điều đó và không được dùng success đó làm bằng chứng về durability mạnh hơn hợp đồng.

## 3. Xác định RPO và mức mất dữ liệu cho phép

**Recovery Point Objective (RPO)** xác định mức dữ liệu có thể mất sau sự cố, thường biểu diễn bằng khoảng thời gian. Trong một bài test, cần chuyển mục tiêu thời gian thành quy tắc đối soát cụ thể.

Ví dụ:

- RPO = 0 cho các transaction đã được xác nhận theo durability contract.
- RPO = 5 giây cho một luồng dữ liệu asynchronous mà hợp đồng cho phép mất tối đa phần dữ liệu chưa replicate trong cửa sổ đó.
- Không cho phép mất bất kỳ operation ID nào đã được caller nhận success, dù RPO tổng thể được biểu diễn bằng thời gian.

Một giới hạn thời gian RPO không phải lúc nào cũng có nghĩa được phép mất mọi bản ghi trong khoảng đó. Nếu hợp đồng cam kết acknowledged write không mất, thì dữ liệu đã xác nhận phải được bảo toàn, kể cả khi các ghi chưa xác nhận trong vài giây cuối có thể không tồn tại.

Ghi rõ:

- RPO áp dụng cho database, queue, event stream hay toàn bộ luồng nghiệp vụ.
- Mốc thời gian bắt đầu sự cố là lúc fault có hiệu lực hay lúc hệ thống phát hiện.
- RPO tính theo thời gian, số operation, số byte hay một tập invariant.
- Dữ liệu acknowledged có hard gate riêng hay nằm trong giới hạn RPO chung.
- Mức consistency sau recovery: strong, read-your-writes, monotonic hoặc eventual.
- Có chấp nhận dữ liệu duplicate hoặc replay hay không.

Không đặt một RPO tùy ý chỉ để test có kết quả pass. Mục tiêu phải xuất phát từ yêu cầu dịch vụ và semantics mà hệ thống đã công bố.

## 4. Tạo operation ledger độc lập

Để biết thao tác nào đã được xác nhận, cần một **operation ledger** làm nguồn đối chiếu. Ledger ghi nhận logical operation, request ID, payload hash hoặc khóa nghiệp vụ, thời điểm gửi và kết quả acknowledgement.

Các trường gợi ý:

| Trường | Mục đích |
| --- | --- |
| run_id | Liên kết dữ liệu với một lần thử |
| operation_id | Định danh duy nhất một thao tác logic |
| idempotency_key | Nhận diện các lần gửi lại cùng thao tác |
| sequence_number | Xác định thứ tự tạo thao tác |
| submitted_at | Thời điểm client bắt đầu gửi |
| acknowledged_at | Thời điểm client nhận xác nhận thành công |
| acknowledgement_type | Commit, local durable, quorum hoặc semantics khác |
| payload_hash | Kiểm tra nội dung mà không cần lưu payload nhạy cảm |
| expected_state | Trạng thái dữ liệu mong đợi sau recovery |
| client_outcome | ACKNOWLEDGED, REJECTED, UNKNOWN hoặc CANCELLED |

Ledger phải được lưu ở nơi độc lập với storage đang thử nghiệm. Nếu operation ledger nằm trong chính database có thể mất dữ liệu, bài test sẽ không còn nguồn chuẩn để xác định bản ghi nào đã được xác nhận. Có thể dùng test controller hoặc một kho bằng chứng độc lập có durability phù hợp.

Không ghi secret hoặc payload nhạy cảm vào ledger. Dùng operation ID, business key và hash để đối chiếu; nếu cần giữ payload, tuân thủ chính sách bảo vệ dữ liệu và thời hạn lưu.

## 5. Phân loại kết quả ở phía caller

Mỗi operation cần được xếp vào một trong các nhóm:

- **ACKNOWLEDGED:** caller nhận xác nhận thành công theo hợp đồng.
- **REJECTED:** server trả lỗi xác định và thao tác không được chấp nhận.
- **NOT_SENT:** request chưa rời client.
- **IN_FLIGHT:** request đang được xử lý khi fault xảy ra.
- **UNKNOWN:** request đã gửi nhưng client không biết server đã commit hay chưa vì response bị mất/timeout.
- **CANCELLED:** caller hủy trước khi thao tác được xác nhận.

Nhóm ACKNOWLEDGED là tập trọng tâm khi kiểm tra cam kết không mất dữ liệu. Nhóm UNKNOWN phải được đối soát riêng; không tự động tính là mất hoặc còn dữ liệu chỉ dựa trên timeout. Nhóm NOT_SENT/REJECTED không nên bị tính nhầm thành acknowledged loss.

Một thao tác có thể commit ở server nhưng caller không nhận response. Đây là kết quả UNKNOWN, không phải ACKNOWLEDGED ở phía caller. Nếu server commit rồi client retry, idempotency key cần ngăn tạo business effect trùng. Sau recovery, reconciliation có thể xác định thao tác đã commit.

## 6. Chuẩn bị workload có thể đối soát

Workload cần tạo đủ thao tác để quan sát dữ liệu trước, trong và sau sự cố:

- Dùng operation ID duy nhất, không tái sử dụng giữa các logical operations.
- Ghi sequence number để phát hiện thiếu hoặc đảo thứ tự.
- Phân biệt thao tác đọc và ghi.
- Có nhiều kích thước payload nếu kích thước ảnh hưởng durability/flush.
- Dùng transaction có nhiều bản ghi để kiểm tra atomicity.
- Ghi nhận thời điểm caller nhận acknowledgement.
- Có thể dùng checksum/hash để xác minh nội dung.
- Chạy tải ổn định trước fault để hệ thống ở trạng thái steady-state.
- Tiếp tục tạo thao tác trong thời gian fault nếu mục tiêu yêu cầu.

Không dùng timestamp đơn lẻ làm ID. Hai thao tác có thể cùng timestamp hoặc clock khác nhau. Kết hợp run ID, sequence number và operation ID để tạo thứ tự rõ.

### Ví dụ ledger ở phía test controller

```json
{
  "runId": "RPO-RUN-0042",
  "operationId": "op-000184",
  "sequence": 184,
  "submittedAt": "2026-12-10T09:15:00.120Z",
  "acknowledgedAt": "2026-12-10T09:15:00.148Z",
  "acknowledgementType": "transaction-commit",
  "payloadHash": "sha256:...",
  "clientOutcome": "ACKNOWLEDGED"
}
```

Đây là ví dụ cấu trúc, không phải bằng chứng của một lần chạy thật. Khi thực hiện test, manifest phải lưu giá trị thực và ghi rõ timezone, nguồn timestamp và semantics của acknowledgement.

## 7. Xác định durability contract của database

Database có thể xác nhận transaction theo những mức khác nhau:

- Transaction đã hoàn tất ở tầng ứng dụng nhưng chưa gửi commit.
- Database đã commit logic nhưng WAL/journal chưa được flush theo cấu hình.
- Commit record đã được ghi durable trên storage local.
- Commit đã được replicate đồng bộ đến một hoặc nhiều replica.
- Commit đã được xác nhận theo quorum hoặc điều kiện consensus.

Các chi tiết phụ thuộc engine, cấu hình và topology. Cần kiểm tra:

- Commit acknowledgement được gửi ở thời điểm nào.
- Write-ahead log/journal được flush theo chính sách nào.
- Storage có write cache và power-loss protection ra sao.
- Replication synchronous hay asynchronous.
- Quorum/ack policy yêu cầu bao nhiêu node.
- Failover chọn replica nào và dựa trên thông tin commit nào.
- Có nguy cơ promote replica chưa nhận các transaction đã acknowledged không.

Với PostgreSQL, chẳng hạn, semantics commit và synchronous replication phụ thuộc cấu hình như `synchronous_commit`, synchronous standby và cơ chế failover được sử dụng. Không coi một giá trị cấu hình riêng lẻ là bằng chứng toàn hệ thống; cần kiểm tra cả storage, replication topology, failover manager và đường client acknowledgement.

## 8. Database replication và nguy cơ promote replica bị trễ

Trong asynchronous replication, primary có thể xác nhận commit trước khi replica nhận WAL/log record tương ứng. Nếu primary mất ngay sau đó và một replica bị trễ được promote, một số acknowledged transactions có thể không xuất hiện trên node mới.

Với synchronous replication, commit có thể chờ một hoặc nhiều replica xác nhận theo cấu hình. Tuy nhiên, “synchronous” có nhiều mức: xác nhận đã nhận WAL, đã ghi xuống disk hay đã replay để đọc được là những semantics khác nhau.

Test cần ghi:

- Replication mode và số replica.
- Commit/ack policy.
- Replication lag theo bytes, time hoặc LSN/sequence.
- Số replica đủ điều kiện promotion.
- Quy tắc chọn primary mới.
- Thời điểm primary cũ bị cô lập và thời điểm promote.
- Dữ liệu nào đã được replicate/flush/replay tại từng mốc.

Kịch bản quan trọng là tạo một nhóm acknowledged writes ngay trước failover, sau đó xác minh replica được promote có chứa toàn bộ nhóm đó theo contract. Không chỉ đo replication lag trung bình; cần quan sát đúng mốc fault và transaction cụ thể.

## 9. Broker acknowledgement và durability của message

Với queue hoặc event broker, producer acknowledgement có thể đại diện cho các guarantee khác nhau:

- Broker đã nhận request.
- Leader đã ghi vào local log hoặc queue storage.
- Message đã được replicate đến follower.
- Đã đạt quorum hoặc minimum in-sync replicas.
- Message đã được xác nhận theo publisher confirm hoặc producer acknowledgement policy.

Phải đọc đúng semantics của broker đang sử dụng. Với Kafka, producer `acks`, replication factor, `min.insync.replicas`, idempotent producer và leader election policy cùng ảnh hưởng đến guarantee. Với RabbitMQ, publisher confirms, queue type, persistence và replication policy quyết định ý nghĩa xác nhận. Các cấu hình này không thể thay thế cho nhau.

Kiểm thử cần lưu tập message ID đã nhận ack, gây lỗi broker/node theo failure model, rồi đọc lại message sau recovery. Phân biệt:

- Message đã ack và còn tồn tại.
- Message đã gửi nhưng chưa ack.
- Message ack không đến client nhưng broker có thể đã lưu.
- Message được redeliver.
- Message bị duplicate nhưng business effect được deduplicate.
- Message thực sự mất ngoài giới hạn cho phép.

Consumer chưa đọc hết backlog không đồng nghĩa message bị mất. Đối soát phải kiểm tra broker storage/source of truth và theo dõi queue depth/offset sau recovery.

## 10. Thiết kế fault injection cho durability

Fault phải nhắm đúng failure mode cần kiểm tra và có thể gỡ an toàn:

- Kill process ngay sau khi client nhận acknowledgement.
- Restart database/broker trong lúc có write traffic.
- Cô lập primary khỏi replica hoặc client.
- Mất một node trong cụm.
- Tạo network partition giữa các failure domains.
- Làm storage tạm thời unavailable hoặc trả I/O error trong môi trường chuyên biệt.
- Mô phỏng host restart hoặc mất power theo khả năng của môi trường test.
- Failover sang replica có replication lag được kiểm soát.
- Khởi động lại service trong lúc transaction/message đang in-flight.

Không dùng một fault để đại diện cho tất cả failure mode. Process kill không mô phỏng mất điện nếu storage có cache; network partition không giống disk failure; restart container không nhất thiết kiểm tra quorum hoặc promotion. Mỗi bài test phải nói rõ failure model.

Chỉ thực hiện destructive fault trong môi trường thử nghiệm được cấp phép, có dữ liệu fixture và phương án reset. Xác định giới hạn dừng trước khi bắt đầu: replication lag, disk pressure, error rate, queue age hoặc ảnh hưởng đến hệ thống dùng chung.

## 11. Kịch bản: crash ngay sau acknowledgement

Đây là một kịch bản trực tiếp để kiểm tra cam kết durability:

1. Khởi động database/broker và chờ topology ổn định.
2. Tạo operation ledger độc lập.
3. Bắt đầu workload có operation ID và sequence number.
4. Với mỗi thao tác, chỉ ghi nhận ACKNOWLEDGED sau khi caller nhận success theo hợp đồng.
5. Ngay sau một acknowledgement đã chọn, kích hoạt fault đã định, ví dụ dừng node đang giữ vai trò primary/leader.
6. Chờ failover hoặc recovery hoàn tất.
7. Xác định source of truth và node được promote.
8. Đọc/đối soát toàn bộ operation ID đã acknowledged trước fault.
9. Kiểm tra payload hash, transaction state, uniqueness và quan hệ dữ liệu.
10. Đối soát nhóm UNKNOWN riêng bằng operation ID/idempotency key.
11. Ghi số acknowledged operations bị thiếu, duplicate hoặc sai nội dung.
12. Lưu timeline, topology, replication state và kết luận theo RPO.

Để giảm nguy cơ bỏ lỡ cửa sổ ngắn giữa acknowledgement và fault, có thể dùng test controller phối hợp với acknowledgement callback hoặc một trigger có điều kiện. Ghi timestamp thực tế của acknowledgement và fault có hiệu lực; không chỉ ghi thời điểm gửi lệnh dừng node.

## 12. Kịch bản: failover khi có ghi liên tục

Kịch bản này kiểm tra dữ liệu ở cả trước, trong và sau failover:

1. Chạy tải ghi ổn định và ghi ledger.
2. Bắt đầu fault primary hoặc failure domain đã chọn.
3. Tiếp tục gửi ghi trong giới hạn an toàn.
4. Phân loại response thành ACKNOWLEDGED, REJECTED, UNKNOWN và NOT_SENT.
5. Theo dõi leader election, promotion, replication lag và thời gian API phục hồi.
6. Sau khi primary mới sẵn sàng, tiếp tục ghi và đọc.
7. Đối soát tất cả acknowledged writes trước fault.
8. Đối soát UNKNOWN để xác định thao tác đã commit hay chưa.
9. Kiểm tra sequence gap, duplicate, stale read và transaction atomicity.
10. Đo RTO/RPO và thời gian đến khi consistency trở lại mục tiêu.

Không nên tiếp tục tải vô hạn nếu failover không tiến triển. Đặt deadline và điều kiện dừng rõ ràng để tránh biến test thành outage kéo dài.

## 13. Đối soát sau recovery

Sau khi hệ thống phục hồi, cần so sánh operation ledger với dữ liệu thực tế:

- **Missing:** operation ACKNOWLEDGED không tồn tại trong source of truth.
- **Duplicate:** một logical operation tạo nhiều business records ngoài hợp đồng.
- **Content mismatch:** ID tồn tại nhưng payload hash hoặc field quan trọng khác.
- **Ordering violation:** sequence hoặc version không tuân thủ yêu cầu.
- **Partial transaction:** chỉ một phần các thay đổi trong transaction xuất hiện.
- **Stale visibility:** dữ liệu tồn tại ở primary nhưng chưa thể đọc từ read path theo consistency contract.
- **Unknown resolved:** operation trước đó UNKNOWN được xác định là committed hoặc not committed.

Đối soát phải đọc từ nguồn có thẩm quyền. Một cache hoặc read replica đang stale có thể khiến dữ liệu tồn tại bị báo nhầm là mất. Nếu read path eventual consistency, chờ trong freshness window đã định và ghi thời điểm dữ liệu hội tụ.

### Bảng kết quả tối thiểu

| Nhóm operation | Số lượng | Kết quả cần xác minh |
| --- | ---: | --- |
| ACKNOWLEDGED trước fault | N | Tất cả tồn tại và đúng nội dung theo contract |
| REJECTED trước fault | N | Không có business effect ngoài hợp đồng |
| NOT_SENT | N | Không bị tính là acknowledged loss |
| IN_FLIGHT/UNKNOWN | N | Đối soát riêng, không tự kết luận |
| ACKNOWLEDGED sau recovery | N | Tồn tại và đúng sau khi caller nhận success |
| Redelivered/retried | N | Không tạo business effect trùng |

Báo cáo nên có số lượng chính xác, không chỉ tỷ lệ phần trăm. Một acknowledged write bị mất có thể là hard failure dù tỷ lệ tổng thể rất nhỏ.

## 14. Tính toàn vẹn transaction và atomicity

Một transaction có thể chứa nhiều bản ghi hoặc nhiều thay đổi liên quan. Kiểm thử durability phải xác minh transaction được bảo toàn như một đơn vị:

- Nếu commit đã được xác nhận, toàn bộ thay đổi thuộc transaction phải tồn tại.
- Nếu transaction chưa commit và bị rollback, không được xuất hiện một phần dữ liệu.
- Nếu kết quả commit không rõ, tra cứu theo transaction/operation ID.
- Foreign key, unique constraint và invariant nghiệp vụ vẫn được giữ.
- Outbox/inbox record và business state phải nhất quán theo thiết kế.

Ví dụ, một thao tác đặt hàng có thể ghi order, order items và payment intent trong cùng transaction. Sau crash, không được chỉ còn order header mà thiếu items nếu hợp đồng yêu cầu atomicity.

Nếu transaction trải qua nhiều service hoặc database, atomicity có thể được thực hiện bằng saga/outbox thay vì một transaction phân tán. Khi đó, test phải xác minh trạng thái trung gian, retry, compensation và eventual completion theo workflow contract.

## 15. Kiểm tra dữ liệu đọc sau khi ghi

Read-after-write có thể đi qua cache, replica hoặc read model khác với nơi ghi. Một bản ghi chưa xuất hiện ngay trên read path không đồng nghĩa dữ liệu đã mất.

Phân biệt:

- **Durability:** dữ liệu có tồn tại sau crash/recovery hay không.
- **Visibility:** dữ liệu xuất hiện khi đọc ở đâu và sau bao lâu.
- **Consistency:** thứ tự/quan hệ dữ liệu mà caller quan sát được.

Nếu API cam kết read-your-writes, caller cần đọc được revision đã xác nhận trong giới hạn đã định. Nếu API cho eventual consistency, xác định freshness window và cách kiểm tra hội tụ. Sau failover, kiểm tra cả primary/source of truth và read path.

Không dùng một lần đọc ngay lập tức từ replica để kết luận RPO nếu hệ thống cho phép replication/replay lag. Ngược lại, không chờ vô hạn để dữ liệu xuất hiện; deadline hội tụ phải được định nghĩa.

## 16. Các trường hợp đặc biệt cần đưa vào ma trận

| Kịch bản | Câu hỏi durability |
| --- | --- |
| Crash ngay sau ACK | Dữ liệu đã xác nhận có còn không? |
| Crash trước ACK | Caller có phân loại UNKNOWN đúng không? |
| Mất response sau commit | Retry có tạo duplicate không? |
| Primary mất, replica promote | Replica có mọi acknowledged commits theo contract không? |
| Network partition | Có hai primary hoặc split-brain không? |
| Quorum giảm dưới ngưỡng | Hệ thống từ chối ghi hay ACK không an toàn? |
| Storage I/O error | Commit có bị báo thành công sai không? |
| Disk full | Write fail có giữ nguyên dữ liệu trước đó không? |
| Broker leader thay đổi | Message đã ack có còn trong log/queue không? |
| Consumer crash sau side effect trước ACK | Redelivery có tạo side effect trùng không? |
| Transaction nhiều bản ghi | Commit/rollback có atomic không? |
| Backup restore | Acknowledged writes trong phạm vi backup/RPO có được phục hồi không? |
| Replica lag cao | Promotion policy có chọn replica quá cũ không? |
| Repeated failover | Nhiều lần chuyển vai trò có làm mất thêm dữ liệu không? |

Chọn tình huống dựa trên failure model và yêu cầu của dịch vụ. Không cần chạy mọi fault cùng lúc; tách kịch bản để xác định nguyên nhân nếu có dữ liệu mất.

## 17. Định nghĩa tiêu chí pass/fail

Tiêu chí phải được xác định trước khi chạy:

**Hard gates**

- Số acknowledged operations bị mất không vượt mức hợp đồng cho phép.
- Không có acknowledged transaction bị partial commit.
- Không có acknowledged business effect bị duplicate ngoài hợp đồng.
- Không có dữ liệu sai tenant hoặc sai resource.
- Không có split-brain làm hai node chấp nhận ghi xung đột.

**RPO**

- Khoảng mất dữ liệu nằm trong RPO đã phê duyệt.
- Acknowledged writes có guarantee mạnh hơn RPO tổng phải được giữ nguyên.
- UNKNOWN được đối soát, không bị tính nhầm thành lost hoặc present.

**Recovery**

- Database/broker trở lại trạng thái phục vụ trong RTO.
- Read/write path phục hồi theo thời hạn.
- Replication lag hoặc queue backlog hội tụ trong giới hạn.
- SLI/SLO ổn định sau recovery.

Kịch bản FAIL nếu có acknowledged data loss ngoài hợp đồng, sai transaction atomicity, duplicate side effect hoặc vi phạm RPO/RTO. INCONCLUSIVE nếu operation ledger, acknowledgement evidence hoặc source of truth bị thiếu/không đáng tin. Không chuyển INCONCLUSIVE thành PASS chỉ vì database báo healthy.

## 18. Observability và bằng chứng cần thu thập

Gói bằng chứng nên có:

- Run ID, experiment ID và fault ID.
- Application/database/broker version và image digest.
- Topology, replication mode, quorum và durability configuration.
- Operation ledger và acknowledgement timestamps.
- Fault request time và fault-effective time.
- Database WAL/LSN hoặc broker offset/sequence tại các mốc.
- Replication lag, leader/primary changes và failover timeline.
- Client response, retry và UNKNOWN operation list.
- Source-of-truth reconciliation output.
- Payload hash, transaction ID và duplicate/missing report.
- RTO/RPO calculation cùng định nghĩa mốc đo.
- Raw logs, metrics, traces và checksum manifest.

Timestamp liên máy cần timezone và clock synchronization. Đo elapsed time trong cùng process bằng monotonic clock. Giữ dữ liệu gốc; bảng tổng hợp và biểu đồ là dữ liệu dẫn xuất, không thay thế operation ledger hoặc kết quả đối soát.

Metric hữu ích:

- Acknowledged writes count.
- Acknowledged writes missing after recovery.
- Unknown operations pending reconciliation.
- Duplicate business effects.
- Commit-to-replica lag.
- Recovery time to writable/readable state.
- Replication/quorum state.
- Transaction rollback/commit outcome.
- Queue/message acknowledged and retained counts.

Tránh đưa operation ID hoặc user ID vào metric label có cardinality cao; giữ chúng trong ledger, log hoặc trace.

## 19. Quy trình tổng quát để chạy bài test

1. Đọc durability contract và xác định semantics acknowledgement.
2. Định nghĩa RPO, RTO, hard gates và consistency expectation.
3. Dựng topology và xác minh replication/quorum/storage settings.
4. Tạo operation ledger độc lập với hệ thống đang thử.
5. Chạy workload có operation ID và sequence number.
6. Ghi acknowledgement ở phía caller, không suy ra từ log server.
7. Kích hoạt fault theo profile và ghi thời điểm fault có hiệu lực.
8. Chờ failover/recovery theo deadline an toàn.
9. Xác định source of truth sau recovery.
10. Đối soát acknowledged, rejected, unknown và in-flight operations.
11. Kiểm tra payload, transaction atomicity, uniqueness, ordering và visibility.
12. Tính RPO/RTO, phân loại PASS/FAIL/INCONCLUSIVE.
13. Lưu manifest, ledger, raw evidence và báo cáo.
14. Reset fixture và xác nhận môi trường đã trở lại trạng thái bình thường.

Nếu có nhiều vòng fault, mỗi vòng cần Run ID hoặc fault ID riêng và phải lưu trạng thái sau từng vòng. Không reset dữ liệu trước khi hoàn tất đối soát và lưu bằng chứng.

## 20. Những lỗi thường gặp

- Coi HTTP 200 hoặc broker ACK là bằng chứng durability mà không đọc contract.
- Không phân biệt accepted, committed, durable, replicated và acknowledged.
- Lưu operation ledger trong chính database đang thử.
- Chỉ đếm số bản ghi sau recovery mà không biết tập nào đã được xác nhận.
- Tính request timeout là data loss dù server có thể đã commit.
- Coi read replica stale là dữ liệu đã mất.
- Đánh giá RPO chỉ từ replication lag trung bình.
- Không ghi nhận fault-effective time.
- Chỉ test process restart, bỏ qua storage và failure-domain failure.
- Không kiểm tra transaction atomicity hoặc unique business effect.
- Promote replica chưa có acknowledged commits mà không phát hiện.
- Không tính retry/duplicate ở consumer sau reconnect.
- Gộp UNKNOWN vào PASS hoặc FAIL mà không reconciliation.
- Chỉ lưu dashboard cuối, thiếu ledger và raw timeline.
- Cho rằng RPO theo thời gian tự động cho phép mất acknowledged writes.

## 21. Checklist nghiệm thu

- [ ] Durability contract và ý nghĩa acknowledgement được mô tả rõ.
- [ ] RPO/RTO và hard gate về acknowledged data được định nghĩa trước.
- [ ] Các trạng thái submitted, accepted, committed, durable, replicated và acknowledged được phân biệt.
- [ ] Operation ledger độc lập có operation ID, sequence và acknowledgement time.
- [ ] ACKNOWLEDGED, REJECTED, NOT_SENT và UNKNOWN được phân loại riêng.
- [ ] Database/broker replication, quorum và storage settings được ghi nhận.
- [ ] Fault profile mô tả đúng failure model và có điều kiện dừng.
- [ ] Có test crash ngay sau ACK và failover trong lúc ghi.
- [ ] Tập acknowledged writes được đối soát đầy đủ sau recovery.
- [ ] UNKNOWN được reconciliation bằng operation ID/idempotency key.
- [ ] Transaction atomicity, uniqueness, ordering và payload integrity được xác minh.
- [ ] Read visibility được đánh giá theo consistency contract.
- [ ] RPO được tính từ mốc và tập dữ liệu đã định nghĩa.
- [ ] RTO đo đến mốc nghiệp vụ phục hồi, không chỉ process healthy.
- [ ] Raw evidence, timeline, manifest và checksum được lưu.
- [ ] Không có secret hoặc dữ liệu nhạy cảm trong artifact.
- [ ] Kết luận PASS/FAIL/INCONCLUSIVE dựa trên hard gates và bằng chứng.

Độ bền dữ liệu chỉ được chứng minh khi có thể chỉ ra chính xác thao tác nào đã được xác nhận, xác nhận đó mang ý nghĩa gì, và toàn bộ thao tác thuộc phạm vi cam kết vẫn tồn tại sau fault và recovery. Kết hợp operation ledger độc lập, fault injection có kiểm soát và reconciliation theo source of truth giúp phân biệt dữ liệu thực sự bị mất với request chưa xác định hoặc read path đang trễ. Đây là cơ sở để đánh giá RPO, durability và tính toàn vẹn của dịch vụ bằng bằng chứng có thể truy nguyên.
