# Rebalance, thay đổi consumer và gián đoạn xử lý

## Mục tiêu

Trong hệ thống xử lý sự kiện, consumer thường chạy thành một nhóm để chia tải trên các partition hoặc shard. Khi một consumer tham gia, rời nhóm, restart, mất heartbeat, bị scale hoặc thay đổi cấu hình, hệ thống có thể phân phối lại quyền sở hữu partition. Quá trình này gọi là rebalance. Trong khoảng chuyển giao, một số partition có thể tạm ngừng được xử lý; message đang chạy có thể bị hủy giữa chừng; consumer mới có thể đọc lại message cũ; và offset có thể được commit ở thời điểm không mong muốn.

Rebalance là hoạt động bình thường của hệ thống phân tán, nhưng nó tạo ra các cửa sổ lỗi cần được thiết kế. Nếu consumer commit offset trước khi business effect bền vững, message có thể bị mất khỏi luồng xử lý sau crash. Nếu business effect đã commit nhưng offset chưa được commit, message có thể được giao lại và tạo side effect trùng. Nếu consumer cũ vẫn tiếp tục ghi sau khi mất partition ownership, dữ liệu có thể bị cập nhật đồng thời hoặc sai thứ tự.

Bài học này thuộc chương **Queue và xử lý sự kiện** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách hiểu vòng đời rebalance, nguyên nhân consumer group thay đổi, xử lý in-flight message, phối hợp offset với business transaction, graceful shutdown, rollout và autoscaling, bảo vệ ordering/idempotency, quan sát gián đoạn và thiết kế fault injection. Mục tiêu là chứng minh việc thay đổi consumer không làm mất message, tạo duplicate không kiểm soát hoặc khiến backlog vượt giới hạn nghiệp vụ.

## 1. Rebalance là gì?

Rebalance là quá trình điều chỉnh việc phân công partition/shard cho các consumer thuộc cùng một nhóm. Khi membership hoặc metadata thay đổi, coordinator của hệ thống phân phối lại quyền xử lý để các consumer đang hoạt động nhận một tập partition phù hợp.

Ví dụ một topic có sáu partition và hai consumer:

~~~text
Trước khi rebalance

Consumer A: P0, P1, P2
Consumer B: P3, P4, P5

Consumer C tham gia nhóm

Sau khi rebalance

Consumer A: P0, P1
Consumer B: P2, P3
Consumer C: P4, P5
~~~

Sơ đồ chỉ minh họa một cách phân phối. Thuật toán thực tế phụ thuộc broker, partition assignor, subscription và trạng thái nhóm.

### Rebalance thay đổi điều gì?

- Consumer nào được quyền đọc từng partition.
- Consumer nào phải dừng đọc partition đã bị thu hồi.
- Offset tiếp tục đọc của từng partition.
- Cache/state cục bộ gắn với partition.
- Worker hoặc task đang xử lý message của partition.
- Mức song song và tải trên từng consumer.
- Thời gian hệ thống tạm dừng hoặc giảm throughput trong lúc chuyển giao.

Rebalance không nhất thiết có nghĩa toàn bộ nhóm ngừng hoạt động. Một số giao thức có thể chuyển từng phần assignment; một số giao thức cũ hơn có thể tạo khoảng dừng rộng hơn. Phải kiểm tra semantics của broker và client library đang dùng.

## 2. Partition ownership và giới hạn song song

Trong một consumer group, partition thường là đơn vị phân chia quyền đọc và xử lý. Tại một thời điểm theo contract của group, một partition được gán cho một consumer sở hữu. Nhiều consumer trong cùng group không thể tăng song song vô hạn nếu số partition không tăng.

Ví dụ:
- 4 partition và 2 consumer: mỗi consumer có thể nhận khoảng 2 partition.
- 4 partition và 4 consumer: mỗi consumer có thể nhận 1 partition.
- 4 partition và 8 consumer: một số consumer không nhận partition và không tăng được mức xử lý song song của group.

### Ownership không tự bảo vệ mọi side effect

Partition assignment là cơ chế phối hợp ở tầng consumer group. Một process bị pause hoặc đã mất kết nối có thể vẫn tiếp tục thực thi code đang chạy. Một request đã gửi tới database hoặc external API cũng có thể hoàn tất sau khi partition bị revoke.

Vì vậy:
- Consumer cần ngừng khởi tạo công việc mới khi nhận tín hiệu revoke.
- Công việc đang chạy cần được drain hoặc hủy theo deadline.
- Side effect cần idempotency hoặc fencing/version check nếu có nguy cơ stale writer.
- Offset chỉ được commit theo quy tắc bảo đảm không bỏ qua công việc chưa hoàn tất.

Không giả định việc coordinator gán partition cho consumer mới sẽ tự dừng consumer cũ ngay lập tức.

## 3. Những nguyên nhân thường kích hoạt rebalance

Rebalance có thể xuất hiện khi:
- Consumer mới tham gia group.
- Consumer rời group một cách chủ động.
- Process hoặc container crash.
- Consumer không gửi heartbeat trong thời hạn cho phép.
- Consumer xử lý một message quá lâu và không poll/heartbeat đúng contract.
- Deployment rolling restart.
- Autoscaler tăng hoặc giảm replica.
- Subscription thay đổi.
- Partition count hoặc metadata thay đổi.
- Consumer group được thay đổi cấu hình assignment.
- Network partition làm coordinator mất liên lạc với member.
- Broker/coordinator failover.

### Phân biệt rebalance chủ động và bất ngờ

**Chủ động:** consumer biết trước khi rời nhóm, có thể báo readiness false, dừng nhận message mới và drain công việc.

**Bất ngờ:** process crash, node mất điện hoặc network partition. Consumer không có cơ hội cleanup; message đang xử lý có thể được giao lại.

Cần kiểm thử cả hai. Chỉ kiểm tra graceful shutdown không chứng minh hệ thống an toàn khi process bị kill đột ngột.

## 4. Vòng đời rebalance và các giai đoạn chuyển giao

Một vòng chuyển giao thường có các giai đoạn khái niệm:

~~~text
Group đang ổn định
       |
       v
Membership / metadata thay đổi
       |
       v
Coordinator bắt đầu rebalance
       |
       v
Consumer cũ nhận revoke hoặc mất assignment
       |
       v
Dừng fetch và xử lý công việc mới
       |
       v
Drain/cancel in-flight work theo deadline
       |
       v
Commit offset của phần công việc đã hoàn tất an toàn
       |
       v
Assignment mới được công bố
       |
       v
Consumer mới khởi tạo state và bắt đầu đọc
       |
       v
Group ổn định, backlog tiếp tục được xử lý
~~~

Trình tự callback, thời điểm commit và giao thức revoke/assign khác nhau giữa broker/client. Sơ đồ là trình tự trách nhiệm cần đạt, không phải mô tả chính xác một protocol cụ thể.

### Hai điểm cần xác minh

- Consumer cũ có ngừng tạo side effect sau khi mất quyền không?
- Consumer mới bắt đầu từ offset nào và có thể xử lý lại message nào?

Câu trả lời phải dựa trên offset, transaction và business state, không chỉ log “rebalance complete”.

## 5. Eager và cooperative rebalance

Một số hệ thống hỗ trợ các chiến lược chuyển assignment khác nhau.

### Eager rebalance

Trong mô hình eager, consumer có thể phải nhả toàn bộ assignment hiện tại trước khi assignment mới được áp dụng. Điều này đơn giản hóa chuyển giao nhưng có thể làm nhiều partition tạm ngừng cùng lúc.

Tác động thường gặp:
- Pause rộng hơn.
- Throughput giảm trong lúc chuyển giao.
- Nhiều partition có thể cần khởi tạo lại state.
- Cache/state local có thể phải tải lại.

### Cooperative hoặc incremental rebalance

Trong mô hình cooperative, chỉ những partition cần chuyển mới bị thu hồi theo từng bước; các partition không thay đổi có thể tiếp tục được xử lý. Điều này có thể giảm phạm vi gián đoạn, nhưng yêu cầu consumer tuân thủ protocol chuyển giao và xử lý assignment qua nhiều vòng.

Tác động cần quan sát:
- Partition nào bị revoke.
- Partition nào giữ nguyên owner.
- Có partition bị chuyển nhiều lần không.
- State initialization có tạo tải đột biến không.
- Throughput và latency trong từng vòng.

Tên gọi, tính năng và giới hạn phụ thuộc broker, protocol version và client library. Không bật một strategy chỉ dựa trên tên; hãy xác minh compatibility giữa tất cả consumer member trong group.

## 6. In-flight message khi partition bị revoke

In-flight message là message đã được consumer lấy hoặc giao cho worker nhưng business processing chưa hoàn tất. Đây là vùng rủi ro lớn nhất khi rebalance hoặc shutdown.

Ví dụ:
1. Consumer A đọc message offset 120.
2. A gửi yêu cầu cập nhật database.
3. Partition bị revoke trong lúc request đang chạy.
4. Consumer A chưa biết database đã commit hay chưa.
5. Consumer B nhận partition và đọc lại từ offset đã commit gần nhất.

Nếu A đã commit business effect nhưng chưa commit offset, B có thể xử lý lại message 120. Nếu A commit offset 121 trước khi business effect bền vững, crash có thể khiến message bị bỏ qua.

### Các trạng thái cần phân biệt

- Fetched: message đã được lấy khỏi broker.
- Dispatched: message đã được giao cho worker.
- Processing: business logic đang chạy.
- Effect committed: side effect đã bền vững theo contract.
- Offset committed: consumer position đã được lưu.
- Acknowledged/completed: workflow đạt trạng thái cuối theo contract.
- Unknown: consumer không biết side effect đã commit hay chưa.

Fetched hoặc dispatched không đồng nghĩa completed. Chỉ commit offset khi semantics xử lý đã đạt điều kiện cho phép.

## 7. Offset commit và nguy cơ mất hoặc xử lý trùng

Offset thường biểu diễn vị trí tiếp theo consumer sẽ đọc trong partition. Khi commit offset, consumer thông báo rằng các message trước vị trí đó đã được xử lý theo semantics của ứng dụng.

### Commit trước business effect

~~~text
Đọc message
   |
   v
Commit offset
   |
   v
Ghi database
   |
   v
Process crash
~~~

Nếu offset đã tiến qua message nhưng database write chưa commit, message có thể không được đọc lại. Đây là cửa sổ mất business effect.

### Business effect trước offset commit

~~~text
Đọc message
   |
   v
Ghi database thành công
   |
   v
Process crash trước offset commit
   |
   v
Message được đọc lại
~~~

Đây là cửa sổ duplicate processing. Nếu consumer idempotent, lần xử lý lại có thể trả về kết quả đã có mà không tạo side effect mới.

### Nguyên tắc

Với at-least-once processing thông thường, ưu tiên commit business effect trước offset để tránh mất message, rồi bảo vệ việc giao lại bằng idempotency/deduplication. Nếu broker và datastore hỗ trợ transaction tích hợp, có thể có semantics mạnh hơn nhưng phải kiểm tra phạm vi transaction thực tế.

Không gọi hệ thống là exactly-once chỉ vì broker có transactional producer. Exactly-once thường có phạm vi cụ thể; side effect ở database hoặc external provider vẫn cần cơ chế phối hợp riêng.

## 8. Commit offset theo contiguous completed prefix

Khi một partition được xử lý song song, message có thể hoàn tất không theo thứ tự fetch. Offset commit không được nhảy qua một message chưa hoàn tất nếu làm như vậy khiến message đó bị bỏ qua sau restart.

Ví dụ partition có offset 10, 11, 12:
- 10 đang xử lý.
- 11 đã hoàn tất.
- 12 đã hoàn tất.

Consumer không nên commit offset 13 nếu 10 chưa hoàn tất. Điểm an toàn cao nhất vẫn nằm trước offset 10 theo semantics offset của broker.

Khi 10 hoàn tất, consumer có thể commit offset tiếp theo sau chuỗi liên tục đã hoàn tất.

### Theo dõi completion theo partition

Cần lưu:
- Offset đã fetch.
- Offset đang in-flight.
- Offset đã hoàn tất business effect.
- Contiguous completed offset.
- Offset đã commit.
- Assignment generation/epoch nếu client cung cấp.

Nếu dùng worker pool, completion callback cần cập nhật trạng thái theo partition và offset. Không dùng một biến “last processed offset” toàn cục khi nhiều partition được xử lý song song.

## 9. Ordering và partition key

Ordering thường chỉ được bảo đảm trong phạm vi partition, không phải toàn topic hoặc toàn consumer group. Khi rebalance, message vẫn thuộc partition cũ nhưng consumer sở hữu thay đổi.

Cần xác định:
- Key nào bảo đảm cùng aggregate vào một partition.
- Có cần ordering theo customer/order/account không.
- Worker pool có làm đảo thứ tự xử lý trong một partition không.
- Retry có khiến message sau hoàn tất trước message trước không.
- Rebalance có làm hai worker xử lý cùng key đồng thời không.
- Có cần version/CAS để ngăn stale update không.

Nếu business invariant yêu cầu tuần tự theo key, có thể:
- Giữ một worker tuần tự cho mỗi partition.
- Dùng keyed executor để tuần tự theo key.
- Dùng version check hoặc optimistic concurrency.
- Dùng idempotency để xử lý redelivery.
- Không commit offset vượt qua message chưa hoàn tất.

Tăng concurrency mà không xét ordering có thể làm throughput cao hơn nhưng correctness thấp hơn.

## 10. Graceful shutdown và partition revocation

Một consumer được dừng có kiểm soát nên có quy trình chuyển giao rõ ràng.

### Trình tự shutdown tham khảo

1. Đánh dấu instance không nhận traffic mới nếu có endpoint liên quan.
2. Ngừng poll hoặc ngừng nhận message mới theo client API.
3. Nhận revoke/shutdown signal và chặn dispatch công việc mới cho partition sắp mất.
4. Drain in-flight work trong một khoảng thời gian hữu hạn.
5. Chỉ commit offset của contiguous completed prefix.
6. Hủy hoặc để timeout các task chưa hoàn tất theo policy.
7. Giải phóng resource và consumer membership.
8. Ghi trạng thái task chưa hoàn tất để consumer mới có thể xử lý lại an toàn.
9. Thoát process trước termination grace period.

### Deadline drain

Drain không được chờ vô hạn. Đặt:
- Tổng shutdown deadline.
- Thời gian tối đa cho mỗi operation.
- Thời gian reserve cho commit/cleanup.
- Hành vi khi dependency không phản hồi.
- Cách đánh dấu UNKNOWN.
- Điều kiện force termination.

Nếu drain timeout, để message chưa hoàn tất được đọc lại và dựa vào idempotency. Không commit offset để che việc task chưa xong.

## 11. Rolling deployment và thay đổi consumer

Rolling deployment làm consumer version cũ và mới cùng tồn tại trong một khoảng thời gian. Rebalance có thể xảy ra nhiều lần khi instance được thay thế.

Cần kiểm tra:
- Consumer version mới có đọc được message/schema cũ không.
- Config mới có tương thích với binary cũ trong thời gian rollout không.
- Group protocol/assignment strategy có tương thích giữa member không.
- Offset serialization và metadata có tương thích không.
- Consumer cũ có thể bị revoke khi đang xử lý message không.
- Rollback có đọc được message do phiên bản mới phát ra không.
- State store/changelog có được phục hồi đúng version không.

### Giảm gián đoạn khi deploy

- Triển khai theo batch nhỏ.
- Dùng readiness để không nhận traffic trước khi consumer sẵn sàng.
- Drain trước khi terminate.
- Tránh restart toàn bộ group cùng lúc.
- Giới hạn số member rời group đồng thời.
- Giữ backward compatibility cho message và state.
- Theo dõi rebalance count, pause time và backlog.
- Có rollback plan và ngưỡng dừng rollout.

Không giả định rolling update tự động an toàn. Nếu mọi consumer bị restart gần cùng lúc, group có thể mất toàn bộ processing capacity.

## 12. Autoscaling và rebalance liên tục

Autoscaling dựa trên CPU, queue depth hoặc lag có thể tạo vòng lặp:
1. Lag tăng.
2. Autoscaler thêm consumer.
3. Group rebalance.
4. Processing tạm dừng và state được khởi tạo lại.
5. Lag tăng thêm.
6. Autoscaler tiếp tục thêm consumer.
7. Rebalance lặp lại.

Đây là rebalance churn. Thêm consumer không luôn làm throughput tăng, đặc biệt khi partition count cố định hoặc bottleneck nằm ở database.

### Chính sách scale cần xem

- Scale-up threshold và stabilization window.
- Scale-down cooldown.
- Số consumer tối đa so với partition count.
- Warm-up/startup time.
- Rebalance duration.
- State restoration cost.
- Dependency capacity.
- Consumer processing concurrency.
- Lag và oldest message age.

Dùng hysteresis hoặc stabilization để tránh scale lên/xuống liên tục. Đo verified goodput sau mỗi lần scale, không chỉ số replica.

## 13. Heartbeat, poll interval và xử lý dài

Nhiều consumer protocol dùng heartbeat hoặc cơ chế tương tự để xác định member còn hoạt động. Một consumer có thể bị loại khỏi group nếu heartbeat bị trễ hoặc client không tiến triển theo giới hạn poll/progress.

Cần phân biệt:
- Heartbeat chứng minh member còn liên lạc với coordinator theo protocol.
- Poll/progress cho biết application tiếp tục tham gia vòng đọc/consumer lifecycle.
- Business processing cho biết message đã hoàn tất.
- Offset commit cho biết vị trí đã lưu.

Heartbeat khỏe không chứng minh message đang xử lý đã hoàn tất. Ngược lại, xử lý message lâu không nhất thiết là process chết, nhưng có thể vượt giới hạn của client và kích hoạt rebalance.

### Xử lý tác vụ dài

- Không block event loop/consumer thread quá lâu nếu client yêu cầu poll định kỳ.
- Chuyển xử lý sang worker pool có giới hạn.
- Duy trì heartbeat/poll theo contract.
- Theo dõi task duration và oldest in-flight age.
- Có timeout và cancellation.
- Không dispatch vô hạn làm cạn memory.
- Giữ offset commit theo contiguous completion.
- Nếu task vượt deadline, đưa vào trạng thái retry/recovery có kiểm soát.

Thông số cụ thể như heartbeat interval, session timeout hoặc maximum poll interval phụ thuộc broker/client; không sao chép giá trị mặc định từ một hệ thống sang hệ thống khác mà không kiểm tra.

## 14. State store và khởi tạo sau assignment

Một số consumer giữ state cục bộ theo partition: aggregation window, deduplication cache, local index hoặc stream-processing state store. Khi partition chuyển sang consumer khác, state cần được khôi phục từ changelog, snapshot hoặc nguồn bền vững.

Cần kiểm tra:
- State có gắn partition identity và version không.
- Restore hoàn tất trước khi xử lý message mới chưa.
- State snapshot có nhất quán với committed offset không.
- Restore có tạo tải đột biến lên broker/storage không.
- Consumer có xử lý message trong lúc state chưa sẵn sàng không.
- Rebalance lặp có khiến restore bị restart liên tục không.
- State cũ có được cleanup an toàn sau revoke không.

Không xử lý message yêu cầu state chưa restore đầy đủ. Có thể đánh dấu partition chưa ready và giới hạn số restore song song.

## 15. Poison message và retry trong lúc rebalance

Một message lỗi lặp lại có thể giữ partition tiến triển chậm hoặc chặn message sau nếu ordering cần được giữ. Rebalance có thể khiến poison message được giao lại nhiều lần cho consumer mới.

Cần:
- Phân loại lỗi permanent và transient.
- Giới hạn delivery/processing attempts.
- Backoff có jitter.
- Dead-letter theo policy.
- Ghi original partition/offset và event ID.
- Bảo toàn payload/evidence cần điều tra.
- Không ACK hoặc skip im lặng nếu business contract yêu cầu xử lý.
- Có replay với idempotency và audit.

Nếu DLQ publish thành công nhưng offset của message gốc chưa được commit, message có thể được giao lại và publish DLQ lần nữa. Dùng idempotent DLQ key hoặc transaction nếu broker hỗ trợ, và kiểm thử failure window giữa publish DLQ với offset commit.

## 16. Fault model cho consumer rebalance

Các lỗi cần kiểm thử gồm:

| Failure mode | Cách tạo điều kiện | Rủi ro chính |
|---|---|---|
| Consumer crash | Kill process khi message đang xử lý | Redelivery, duplicate side effect |
| Graceful shutdown | Gửi termination signal | Drain không hoàn tất hoặc commit sai |
| Revoke trong flight | Kích hoạt rebalance khi task đang chạy | Stale worker tiếp tục ghi |
| Network partition | Chặn consumer khỏi coordinator | Member bị loại nhưng process còn chạy |
| Heartbeat delay | CPU starvation hoặc pause | Rebalance ngoài dự kiến |
| Slow handler | Dependency chậm hơn poll/progress budget | Member bị coi là không tiến triển |
| Scale-up | Thêm nhiều consumer | Pause và assignment churn |
| Scale-down | Giảm member | Partition revoke và drain |
| Rolling deploy | Thay binary theo batch | Mixed-version incompatibility |
| Coordinator failover | Restart/failover coordinator | Group recovery và offset behavior |
| State restore chậm | Giới hạn storage throughput | Partition assigned nhưng chưa ready |
| Poison message | Lặp lại message lỗi | Partition bị kẹt, DLQ duplicate |
| Offset commit timeout | Mất response commit | Outcome không rõ và replay |
| Rebalance lặp | Membership thay đổi liên tục | Backlog và latency tăng |

Mỗi scenario cần có:
- Group ID và partition scope.
- Consumer version/config.
- Message ID và offset.
- Side effect dự kiến.
- Fault start/end.
- Expected assignment và offset.
- Stop condition.
- Evidence cần thu.

## 17. Test case mẫu: revoke partition khi message chưa hoàn tất

**ID:** QUEUE-REBALANCE-INFLIGHT-01

**Mục tiêu:** chứng minh message đang xử lý được giao lại an toàn khi consumer mất partition ownership, không mất business effect và không tạo duplicate.

**Tiền điều kiện:**
- Có consumer group với ít nhất hai partition.
- Có thể tạo consumer join/leave hoặc rebalance có kiểm soát.
- Message có event ID ổn định.
- Business datastore có unique/idempotency constraint theo event ID.
- Có thể quan sát offset, assignment và transaction state.
- Có fault controller và stop condition.

**Thực hiện:**
1. Chạy baseline với consumer group ổn định.
2. Publish message M vào partition P và ghi event ID/offset.
3. Consumer A nhận M và bắt đầu xử lý.
4. Dừng hoặc trì hoãn một dependency để giữ M ở trạng thái in-flight.
5. Kích hoạt rebalance bằng cách thêm consumer B hoặc revoke A.
6. Xác minh A ngừng dispatch message mới cho P.
7. Theo dõi A drain hoặc hủy M theo deadline.
8. Xác minh offset commit không vượt qua M nếu business effect chưa hoàn tất.
9. Consumer B nhận P và đọc lại M nếu offset yêu cầu.
10. Cho B xử lý M và commit business effect.
11. Gây crash hoặc mất commit acknowledgement ở một biến thể test.
12. Đọc lại datastore và đối soát event ID, side effect và offset.
13. Xác minh group ổn định và backlog tiếp tục giảm.

**Tiêu chí đạt:**
- Không có message bị bỏ qua do commit offset quá sớm.
- M có thể được giao lại khi cần.
- Một logical event chỉ tạo một business effect theo contract.
- Consumer A không ghi stale result sau khi mất ownership.
- Offset commit chỉ tiến qua contiguous completed prefix.
- Rebalance hoàn tất trong giới hạn mục tiêu.
- Backlog và oldest message age trở lại ngưỡng.
- Evidence liên kết được event ID, partition, offset, consumer và run.

## 18. Kiểm thử offset commit và side effect

Cần có các fault point riêng:

### Trường hợp A: crash trước business commit

- Consumer đọc message.
- Consumer bắt đầu transaction.
- Process crash trước commit.
- Message được đọc lại.
- Không có partial business state.

### Trường hợp B: crash sau business commit, trước offset commit

- Business effect đã bền vững.
- Process crash trước offset commit.
- Message được giao lại.
- Idempotency ngăn side effect trùng.
- Consumer commit offset sau khi xác minh effect đã có.

### Trường hợp C: offset commit response bị mất

- Consumer gửi commit offset.
- Broker có thể đã lưu offset.
- Response bị mất.
- Consumer restart và đọc từ vị trí có thể đã tiến.
- Cần đối soát business effect và offset state; không giả định timeout đồng nghĩa commit thất bại.

### Trường hợp D: revoke trong lúc async worker chạy

- Consumer thread nhận revoke.
- Worker vẫn chạy.
- Assignment chuyển sang consumer mới.
- Worker cũ có thể hoàn tất side effect.
- Resource cần idempotency/version/fencing để ngăn xung đột.
- Offset chỉ commit theo trạng thái đã xác minh.

## 19. Đo lường rebalance và gián đoạn xử lý

Cần theo dõi cả group-level, partition-level và business-level.

### Group metrics

- Rebalance count/rate.
- Rebalance duration.
- Group stable/unstable time.
- Member count.
- Assignment changes.
- Join/leave/failure count.
- Coordinator errors.
- Rebalance reason nếu client cung cấp.

### Partition/consumer metrics

- Partition ownership theo member.
- Time without owner hoặc time paused.
- Consumer lag và oldest message age.
- Fetch rate và processing rate.
- In-flight count/age.
- Processing duration.
- Offset commit latency/failure.
- State restore duration.
- Revoked/assigned partition count.
- Worker cancellation/drain duration.

### Business metrics

- Verified goodput.
- Logical event completion.
- Duplicate/dedup hit.
- Failed/unknown operation.
- DLQ count.
- Business invariant violation.
- Workflow deadline miss.
- Backlog drain time.

Không chỉ nhìn rebalance count. Một rebalance nhanh nhưng làm duplicate payment là không đạt; một rebalance lâu nhưng không ảnh hưởng journey có thể là rủi ro thấp hơn, tùy SLO/RTO.

## 20. Evidence và khả năng truy nguyên

Mỗi test run nên lưu:
- Experiment ID, Run ID và Fault ID.
- Group ID, topic/stream và partition.
- Consumer instance ID, build và config.
- Assignment trước/sau.
- Event ID, offset và key.
- Fetch, dispatch, processing, commit và acknowledgement timestamps.
- Business transaction/reference.
- Revoke/assign callback events.
- Consumer lag và queue age.
- Error, retry, cancellation và DLQ record.
- Data reconciliation.
- SLO/RTO/RPO target và actual.

### Correlation

Dùng event ID hoặc logical operation ID xuyên producer, broker, consumer và datastore. Ghi attempt ID riêng cho từng lần xử lý. Không dùng event ID có cardinality cao làm metric label; dùng log/trace để điều tra.

Nếu đồng hồ giữa broker, consumer và datastore lệch nhau, ghi clock offset hoặc dùng sequence/offset làm thứ tự có thẩm quyền. Không suy ra thứ tự tuyệt đối chỉ từ timestamp wall-clock.

## 21. Tiêu chí đạt/rớt

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Assignment | Partition có owner hợp lệ theo group contract | Hai member cùng được xem là owner hợp lệ |
| Revoke | Consumer ngừng dispatch mới cho partition bị thu hồi | Tiếp tục nhận message mới sau revoke |
| In-flight | Task drain/cancel hoặc được replay an toàn | Task bị bỏ quên hoặc stale worker ghi đè |
| Offset | Chỉ commit contiguous completed prefix | Commit vượt message chưa hoàn tất |
| Delivery | Redelivery không làm mất logical event | Message bị bỏ qua |
| Idempotency | Một logical event tạo effect theo contract | Duplicate business effect |
| Ordering | Invariant ordering được giữ trong key/partition scope | State transition sai thứ tự |
| Recovery | Group ổn định và backlog giảm trong deadline | Rebalance churn hoặc backlog tăng kéo dài |
| State restore | Partition chỉ xử lý khi state sẵn sàng | Xử lý với state thiếu/stale |
| Observability | Event, offset, owner và side effect truy nguyên được | Không xác định được message đã xử lý tới đâu |

Một message được giao lại không tự động là lỗi nếu hệ thống dùng at-least-once semantics và deduplication đúng. Điều kiện fail là mất message, duplicate side effect ngoài contract, sai ordering hoặc không phục hồi trong giới hạn yêu cầu.

## 22. Những sai lầm thường gặp

**Cho rằng rebalance tự dừng consumer cũ.** Process có thể tiếp tục chạy sau revoke. Chặn dispatch và bảo vệ resource bằng idempotency/version/fencing.

**Commit offset ngay khi fetch.** Crash trước business commit có thể làm mất effect. Commit theo processing semantics.

**Commit offset lớn nhất đã hoàn tất khi xử lý song song.** Có thể bỏ qua offset thấp hơn chưa hoàn tất. Commit contiguous completed prefix.

**Cho rằng redelivery là lỗi broker.** At-least-once có thể giao lại sau crash. Consumer phải idempotent.

**ACK trước khi side effect bền vững.** Message có thể mất sau crash. Định nghĩa commit/ack boundary rõ.

**Chờ drain vô hạn khi shutdown.** Deployment có thể treo hoặc bị force kill. Đặt deadline và để message chưa hoàn tất được replay an toàn.

**Scale consumer liên tục theo lag.** Rebalance churn có thể làm lag tăng thêm. Dùng stabilization và đo goodput.

**Không kiểm tra mixed-version rollout.** Consumer mới có thể không đọc được message cũ hoặc state cũ. Kiểm thử compatibility.

**Dùng heartbeat như bằng chứng business progress.** Member còn sống không có nghĩa message đã hoàn tất. Theo dõi in-flight age và business completion.

**Xử lý song song làm đảo ordering.** Cùng partition không tự bảo đảm worker pool xử lý tuần tự. Giữ ordering theo key nếu invariant yêu cầu.

**Không kiểm thử crash sau commit trước offset.** Đây là cửa sổ duplicate phổ biến. Dùng idempotency và fault injection.

**Chỉ xem group đã stable.** Group stable không chứng minh dữ liệu đúng hoặc backlog đã xả. Đối soát business effect và goodput.

## 23. Checklist rebalance, thay đổi consumer và gián đoạn xử lý

### Thiết kế

- [ ] Partition ownership và assignment strategy được xác định.
- [ ] Rebalance trigger và protocol version được ghi.
- [ ] Eager/cooperative behavior được kiểm tra theo client thực tế.
- [ ] Consumer revoke handler dừng dispatch công việc mới.
- [ ] In-flight task có drain/cancel deadline.
- [ ] Offset commit theo contiguous completed prefix.
- [ ] Business effect và offset commit có failure policy rõ.
- [ ] Idempotency/deduplication bảo vệ redelivery.
- [ ] Ordering theo partition/key được định nghĩa.
- [ ] State restore hoàn tất trước khi xử lý.
- [ ] Rolling deployment và autoscaling có stabilization.
- [ ] Retry, DLQ và poison message có giới hạn.

### Kiểm thử

- [ ] Consumer join/leave và scale-up/scale-down.
- [ ] Graceful shutdown trong lúc message in-flight.
- [ ] Kill process đột ngột trong lúc xử lý.
- [ ] Network partition và heartbeat delay.
- [ ] Slow handler vượt poll/progress budget.
- [ ] Offset commit timeout và response loss.
- [ ] Crash trước/sau business commit.
- [ ] Rebalance lặp và coordinator failover.
- [ ] Mixed-version consumer rollout/rollback.
- [ ] State restore chậm và poison message.
- [ ] Duplicate delivery và ordering theo key.

### Bằng chứng

- [ ] Assignment trước/sau và revoke/assign timeline.
- [ ] Event ID, partition, offset và consumer identity.
- [ ] In-flight, completed và committed offset.
- [ ] Business transaction và deduplication result.
- [ ] Rebalance duration và group stability.
- [ ] Lag, oldest message age và verified goodput.
- [ ] DLQ, retry, cancellation và unresolved operation.
- [ ] Data invariant và side effect được đối soát.
- [ ] RTO/SLO và giới hạn phục hồi được đánh giá.
- [ ] Acceptance criteria, limitation và runbook được lưu.

Rebalance, thay đổi consumer và gián đoạn xử lý là những sự kiện bình thường trong vòng đời của một consumer group. Độ tin cậy phụ thuộc vào cách consumer chuyển giao partition, xử lý message đang chạy, commit offset sau business effect, bảo vệ redelivery bằng idempotency và khôi phục state có kiểm soát. Khi các cửa sổ lỗi này được fault-inject và đối soát bằng event ID, offset cùng business evidence, nhóm có thể scale hoặc deploy consumer mà không đánh đổi tính toàn vẹn của luồng sự kiện.
