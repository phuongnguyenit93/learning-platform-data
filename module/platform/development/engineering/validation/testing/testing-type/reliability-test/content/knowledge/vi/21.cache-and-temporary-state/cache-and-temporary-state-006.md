# Session hoặc trạng thái tạm bị mất giữa chừng

Một dịch vụ có thể giữ thông tin về người dùng hoặc công việc trong session, cache hay một kho trạng thái tạm. Ví dụ, phiên mua hàng giữ giỏ hàng và bước checkout; wizard lưu bước đang thực hiện; worker lưu checkpoint của tác vụ dài; dịch vụ giữ trạng thái chờ callback hoặc xác nhận từ dependency. Các dữ liệu này thường được đặt trong bộ nhớ process hoặc một kho lưu trữ nhanh để giảm độ trễ.

Khi process restart, node bị mất, cache eviction xảy ra, TTL hết hạn hoặc replication chưa kịp đồng bộ, trạng thái tạm có thể biến mất giữa chừng. Người dùng có thể bị đăng xuất, giỏ hàng trở về rỗng, workflow không thể tiếp tục hoặc worker phải chạy lại công việc. Rủi ro nghiêm trọng hơn xuất hiện khi trạng thái tạm chứa thông tin cần thiết để hoàn tất một giao dịch đã tạo side effect ở hệ thống khác. Khi đó, việc mất session có thể khiến ứng dụng không biết thao tác đã commit hay chưa.

Kiểm thử độ tin cậy cần xác định trạng thái nào có thể mất, trạng thái nào phải tồn tại, cách ứng dụng phát hiện mất trạng thái và cách khôi phục an toàn. Bài học này thuộc chương **Cache và trạng thái tạm** của module **kiểm thử độ tin cậy**, tập trung vào tình huống **Session hoặc trạng thái tạm bị mất giữa chừng**. Mục tiêu là thiết kế kịch bản fault injection, đo tác động lên hành trình nghiệp vụ, kiểm tra tính nhất quán và xác minh bằng chứng phục hồi theo SLI/SLO, RTO/RPO.

## 1. Session và trạng thái tạm là gì?

**Session** là tập hợp dữ liệu gắn với một người dùng, client hoặc phiên tương tác trong một khoảng thời gian. Session thường có session ID hoặc token để liên kết nhiều request với cùng một ngữ cảnh.

**Trạng thái tạm (temporary state)** là dữ liệu trung gian được giữ để tiếp tục một thao tác hoặc công việc, nhưng không nhất thiết là bản ghi nghiệp vụ lâu dài. Ví dụ:
- Giỏ hàng chưa được đặt thành đơn.
- Bước hiện tại trong quy trình đăng ký nhiều bước.
- Kết quả tạm của một phép tính.
- Checkpoint của worker đang xử lý một batch.
- Trạng thái chờ callback hoặc xác nhận từ dependency.
- Cache của dữ liệu có thể dựng lại.
- Lock, lease hoặc marker tạm để điều phối công việc.

Không phải mọi session đều không quan trọng. Một số trạng thái tạm có thể được tạo lại; một số khác cần được bảo toàn để tránh mất tiến trình hoặc tạo side effect trùng. Vì vậy, cần phân loại theo vai trò nghiệp vụ và khả năng phục hồi, không chỉ theo tên cache hay session.

### 1.1. Phân biệt trạng thái tạm và dữ liệu bền vững

| Loại dữ liệu | Ví dụ | Có thể dựng lại? | Kỳ vọng khi mất |
|---|---|---|---|
| Cache có nguồn dữ liệu chuẩn | Product details, cấu hình đã publish | Thường có | Cache miss và nạp lại, không sai dữ liệu |
| Session tương tác | Session đăng nhập, wizard state | Tùy thiết kế | Khôi phục hoặc yêu cầu đăng nhập/tiếp tục lại có kiểm soát |
| Workflow state | Bước xử lý đơn hàng, trạng thái chờ xác nhận | Không phải lúc nào | Không mất trạng thái nghiệp vụ đã commit |
| Checkpoint công việc | Offset, batch cursor, progress marker | Có thể tính lại nếu thiết kế | Resume hoặc chạy lại an toàn |
| Idempotency record | Key và kết quả đã xử lý | Không nên mất trước hạn cần thiết | Không tạo side effect trùng |
| Lease/lock state | Owner, token, expiry | Có thể cấp lại theo protocol | Không cho owner cũ tiếp tục thao tác |
| Temporary buffer | Dữ liệu trung gian chưa commit | Có thể | Bỏ hoặc dựng lại theo quy tắc rõ |

Nguyên tắc quan trọng: dữ liệu có thể bị mất chỉ khi hệ thống có cách phục hồi phù hợp và việc mất không vi phạm invariant nghiệp vụ. Nếu một trạng thái cần thiết để biết giao dịch đã commit hay chưa, nó phải được lưu ở nơi có durability và lifecycle tương ứng.

## 2. Vòng đời của session và temporary state

Một session thường đi qua các giai đoạn:

1. **Create:** server tạo session hoặc cấp token.
2. **Read:** request tiếp theo đọc trạng thái hiện tại.
3. **Update:** trạng thái được thay đổi khi người dùng hoặc workflow tiến bước.
4. **Persist/replicate:** dữ liệu được ghi vào kho lưu trữ hoặc sao chép đến node khác nếu kiến trúc yêu cầu.
5. **Expire:** TTL hoặc chính sách nghiệp vụ làm trạng thái hết hạn.
6. **Invalidate:** logout, hoàn tất workflow hoặc hành động quản trị xóa trạng thái.
7. **Recover/recreate:** ứng dụng phục hồi, dựng lại hoặc yêu cầu người dùng thực hiện lại một bước.
8. **Cleanup:** dữ liệu hết hạn được dọn theo chính sách.

Mỗi bước có thể bị gián đoạn. Ví dụ, request cập nhật session có thể ghi một phần rồi timeout; process có thể crash sau khi commit nghiệp vụ nhưng trước khi cập nhật session; cache có thể evict key ngay sau khi request đọc; replica mới có thể chưa nhận bản cập nhật gần nhất.

### 2.1. State transition và invariant

Hãy mô hình hóa workflow bằng các trạng thái rõ ràng, ví dụ:

- CREATED
- IN_PROGRESS
- WAITING_FOR_DEPENDENCY
- COMMITTED
- COMPLETED
- FAILED
- EXPIRED

Mỗi transition cần có điều kiện và side effect xác định. Một số invariant mẫu:
- Một logical order chỉ có một kết quả commit.
- Workflow đã ở COMMITTED không quay lại CREATED.
- Session hết hạn không làm giao dịch đã commit biến mất.
- Worker cũ không ghi checkpoint sau khi mất lease.
- Một bước đã hoàn tất không bị thực hiện lại gây side effect trùng.
- Trạng thái hiển thị cho client không khẳng định thành công khi kết quả chưa được xác nhận.

Kiểm thử mất trạng thái cần xác minh invariant trước và sau fault, không chỉ xem session key còn tồn tại hay không.

## 3. Các nơi lưu session và rủi ro mất trạng thái

### 3.1. In-memory trong process

Session được lưu trong bộ nhớ của một instance. Cách này nhanh nhưng trạng thái mất khi process restart, crash, redeploy hoặc instance bị thay thế. Nếu load balancer định tuyến request tiếp theo đến instance khác, request có thể không tìm thấy session.

Rủi ro thường gặp:
- Sticky session che giấu việc session chỉ tồn tại trên một node.
- Restart một replica làm mất toàn bộ session của node đó.
- Scale-out/scale-in thay đổi routing.
- Autoscaling hoặc rescheduling chuyển request sang instance mới.
- Crash trước khi trạng thái được ghi ra nơi bền vững.

Dùng sticky session có thể giữ request ở cùng node trong điều kiện bình thường, nhưng không bảo đảm khả năng phục hồi khi node mất. Không xem session affinity là cơ chế durability.

### 3.2. Shared cache hoặc session store

Session có thể được lưu trong Redis, Memcached hoặc một shared store khác. Điều này cho phép nhiều instance đọc cùng trạng thái, nhưng vẫn cần kiểm tra:
- Replication và persistence được cấu hình thế nào.
- Eviction policy có thể loại bỏ key còn cần dùng không.
- TTL có được gia hạn đúng không.
- Failover có thể mất các ghi gần nhất không.
- Replica đọc có bị stale không.
- Network partition khiến một nhóm instance không truy cập được store.
- Serialization/schema thay đổi có làm session cũ không đọc được không.

Một shared cache không mặc nhiên là durable database. Cần biết chính xác persistence, replication acknowledgement, eviction và recovery semantics của công nghệ được dùng.

### 3.3. Client-side token hoặc stateless session

Một số hệ thống mã hóa hoặc ký dữ liệu session trong token gửi về client. Cách này giảm nhu cầu lưu session ở server, nhưng trạng thái vẫn có thể bị mất nếu client không gửi token, token hết hạn, key rotation không tương thích hoặc token bị từ chối.

Nếu token chứa toàn bộ state, cần cân nhắc kích thước, khả năng thu hồi, dữ liệu nhạy cảm và cách xử lý version. Stateless không có nghĩa state không thể mất hoặc không cần recovery.

### 3.4. Durable workflow store

Với workflow quan trọng, trạng thái tiến trình có thể được lưu trong database hoặc workflow engine có durability. Cache có thể dùng để tăng tốc, nhưng nguồn dữ liệu chuẩn vẫn là kho bền vững.

Kiến trúc này cần kiểm tra:
- Commit boundary giữa business state và checkpoint.
- Transactional outbox/inbox nếu có event.
- Version hoặc optimistic concurrency khi nhiều worker cập nhật.
- Recovery khi process crash giữa các bước.
- Idempotency khi workflow được resume hoặc replay.

## 4. Các nguyên nhân khiến session hoặc trạng thái tạm bị mất giữa chừng

| Nguyên nhân | Cơ chế mất trạng thái | Dấu hiệu có thể quan sát |
|---|---|---|
| Process crash/restart | In-memory state bị xóa | Session miss sau restart, restart event |
| Node/zone failover | Request chuyển sang node không có local state | Session không tìm thấy, redirect/login lại |
| Cache eviction | Key bị loại theo memory policy | Cache miss tăng, eviction counter tăng |
| TTL hết hạn | Key hết hạn trước khi workflow kết thúc | Expired session, missing workflow context |
| Cache failover | Replica mới thiếu các write gần nhất | State rollback về phiên bản cũ |
| Network partition | App không truy cập được session store | Read/write timeout, fallback path |
| Partial write | Một số field hoặc bước cập nhật chưa hoàn tất | Version mismatch, state không hợp lệ |
| Serialization/schema change | Session cũ không decode được | Deserialization error, incompatible version |
| Key rotation | Token không còn xác minh được | Signature/key lookup failure |
| Concurrent update | Request ghi đè state mới hơn | Lost update, version conflict |
| Cleanup race | Job cleanup xóa key còn được sử dụng | Session mất trước TTL dự kiến |
| Clock/TTL issue | Clock skew hoặc TTL calculation sai | Expiry sớm/muộn bất thường |

Cần phân biệt **state loss** với **state unavailable**. Trong network partition, key có thể vẫn tồn tại nhưng application không truy cập được. Hành vi an toàn có thể là tạm từ chối hoặc degraded mode thay vì giả định session rỗng rồi tạo state mới.

## 5. Mất session giữa một request và giữa một workflow

### 5.1. Mất giữa một request

Một request có thể đọc session, thực hiện một phần logic rồi mất khả năng ghi lại state. Ví dụ:
1. Đọc giỏ hàng.
2. Kiểm tra tồn kho.
3. Gọi payment authorization.
4. Process crash trước khi ghi kết quả authorization vào workflow store.

Sau restart, session có thể không cho biết payment đã được authorize hay chưa. Nếu client gửi lại request và service tạo authorization mới, có thể phát sinh side effect trùng.

### 5.2. Mất giữa nhiều request

Một workflow nhiều bước có thể giữ state giữa các request:
1. Người dùng nhập thông tin.
2. Hệ thống lưu bước 1.
3. Người dùng xác nhận bước 2.
4. Session store bị failover và mất cập nhật gần nhất.
5. Request tiếp theo đọc state cũ hoặc không tìm thấy session.

Ứng dụng cần có hành vi xác định: khôi phục từ durable workflow state, yêu cầu người dùng tiếp tục từ checkpoint hợp lệ hoặc thông báo session đã hết hạn. Không nên âm thầm khởi tạo workflow mới nếu có thể tạo bản ghi trùng.

### 5.3. Mất giữa worker và tác vụ nền

Worker có thể lưu checkpoint sau mỗi batch. Nếu process crash sau khi side effect đã xảy ra nhưng trước khi checkpoint được ghi, công việc có thể được chạy lại. Nếu checkpoint được ghi trước side effect, crash có thể khiến công việc bị bỏ qua.

Thứ tự commit cần được thiết kế theo semantics:
- Side effect và checkpoint trong cùng transaction nếu cùng một database.
- Outbox/inbox hoặc idempotency khi side effect nằm ở hệ thống khác.
- Durable cursor/offset với quy tắc ack rõ ràng.
- Fencing token để worker cũ không ghi sau khi lease hết hạn.

## 6. Cache miss, eviction và state loss khác nhau

Cache miss có thể là tình huống bình thường nếu cache chỉ chứa dữ liệu có thể dựng lại. Session loss có thể ảnh hưởng đến trải nghiệm hoặc tiến trình người dùng. Workflow state loss có thể gây lỗi nghiệp vụ nghiêm trọng.

Cần phân loại:
- **Expected cache miss:** đọc từ nguồn chuẩn và nạp lại.
- **Unexpected eviction:** key bị loại khi vẫn còn trong thời hạn cần thiết.
- **Expired state:** TTL đã hết theo policy.
- **Unavailable store:** không thể truy cập kho trạng thái.
- **Stale state:** đọc được phiên bản cũ.
- **Lost committed state:** cập nhật đã được xác nhận nhưng không còn sau failover.
- **Partial state:** chỉ một phần field hoặc transition được lưu.
- **Corrupt/incompatible state:** dữ liệu còn nhưng không thể giải mã hoặc dùng an toàn.

Metric cache hit ratio một mình không phân biệt được các tình huống này. Cần thêm reason code, key class, TTL remaining, version và business outcome.

## 7. TTL và gia hạn session

TTL xác định thời gian một key hoặc session được giữ trước khi hết hạn. TTL có thể cố định từ lúc tạo hoặc được gia hạn khi có hoạt động.

Cần xác định:
- TTL là idle timeout hay absolute lifetime.
- Hoạt động nào được phép gia hạn.
- Request đang chạy có thể gia hạn session không.
- TTL của session có dài hơn thời gian workflow cần tồn tại không.
- Cleanup job có thể xóa key trước thời hạn do clock skew không.
- Token expiry và session-store TTL có đồng bộ không.
- Có grace period hoặc recovery path cho workflow đang chờ dependency không.

Idle timeout và absolute lifetime khác nhau. Idle timeout hết hạn sau một khoảng không hoạt động; absolute lifetime hết hạn tại giới hạn tối đa kể từ lúc tạo, kể cả khi người dùng vẫn hoạt động.

Không nên gia hạn vô hạn mọi session chỉ vì có heartbeat. Điều đó có thể giữ dữ liệu không cần thiết và làm tăng chi phí. Hãy phân biệt session tương tác, workflow đang chạy và trạng thái nghiệp vụ đã commit.

## 8. Partial update và concurrent session mutation

Một session có thể được cập nhật bởi nhiều request gần như đồng thời. Nếu cả hai request đọc cùng version rồi ghi toàn bộ object, cập nhật sau có thể ghi đè thay đổi của request trước.

Ví dụ:
- Request A đọc cart version 10.
- Request B đọc cart version 10.
- A thêm sản phẩm và ghi version 11.
- B đổi số lượng từ bản version 10 rồi ghi đè thành version 11.
- Sản phẩm A thêm bị mất.

Các cách bảo vệ:
- Version field và optimistic concurrency control.
- Compare-and-set hoặc atomic update.
- Lock/lease có fencing khi cần quyền độc quyền.
- Merge theo field hoặc event log nếu semantics cho phép.
- Transaction bảo đảm cập nhật nhất quán.
- Idempotency key để xử lý request lặp.

Kiểm thử cần gửi các request đồng thời, tạo delay có kiểm soát giữa read và write, rồi xác minh không có lost update hoặc state transition bất hợp lệ.

## 9. Recovery strategy khi session bị mất

Recovery phụ thuộc loại state và mức độ quan trọng.

### 9.1. Recreate từ nguồn chuẩn

Nếu state chỉ là cache của dữ liệu bền vững, ứng dụng có thể đọc lại từ database hoặc service nguồn. Cần kiểm tra cache stampede khi nhiều request cùng miss và cùng tải dữ liệu.

### 9.2. Restore từ checkpoint

Nếu workflow có checkpoint bền vững, worker hoặc service có thể khôi phục bước cuối đã commit và tiếp tục. Checkpoint phải được ghi sau hoặc cùng với side effect theo một protocol nhất quán.

### 9.3. Re-authenticate hoặc restart session

Với session đăng nhập không thể khôi phục, ứng dụng có thể yêu cầu người dùng xác thực lại. Hành vi cần rõ ràng, không tiết lộ dữ liệu của session cũ và không làm mất business transaction đã hoàn tất.

### 9.4. Reconcile trạng thái chưa rõ

Nếu process mất session sau khi gọi dependency, cần truy vấn trạng thái side effect bằng idempotency key hoặc transaction ID. Không tự tạo thao tác mới khi chưa biết thao tác cũ đã commit hay chưa.

### 9.5. Fail closed khi không thể xác minh

Nếu state liên quan đến quyền truy cập, ownership hoặc giao dịch quan trọng mà không thể xác minh tính hợp lệ, hệ thống nên từ chối thao tác nhạy cảm hoặc yêu cầu bước xác minh lại. Tạo state mặc định mới có thể dẫn đến truy cập sai hoặc duplicate transaction.

## 10. Thiết kế thí nghiệm kiểm thử state loss

Một thí nghiệm cần mô tả loại state, nơi lưu, điểm fault và hành vi mong đợi.

Trước khi chạy:
- Xác định session/state key class và nguồn dữ liệu chuẩn.
- Ghi TTL, version, owner, replication và persistence policy.
- Tạo user/workflow/test ID riêng.
- Ghi baseline session read/write, cache hit/miss và business SLI.
- Xác định điểm side effect và checkpoint.
- Chuẩn bị fault removal, stop condition và cách đối soát.

Trong khi chạy:
- Tạo session hoặc workflow ở một trạng thái đã biết.
- Bắt đầu request hoặc tác vụ ở điểm có thể bị gián đoạn.
- Tiêm fault: restart process, evict key, partition store hoặc failover cache theo một kịch bản.
- Tiếp tục request từ instance khác hoặc worker thay thế.
- Quan sát state read, version, recovery path và side effect.
- Ghi timeline và correlation IDs.

Sau khi chạy:
- Xác minh trạng thái được khôi phục hoặc hết hạn đúng policy.
- Đối soát transaction, event, message và dữ liệu liên quan.
- Kiểm tra duplicate, missing, stale hoặc partial state.
- Xác minh người dùng có thể tiếp tục hoặc nhận thông báo phù hợp.
- Đo SLI, RTO/RPO và thời gian phục hồi ổn định.

## 11. Ma trận kịch bản fault injection

| Kịch bản | Cách tạo lỗi trong môi trường thử | Kỳ vọng cần xác minh |
|---|---|---|
| Process restart | Restart instance đang giữ local session | Request tiếp theo khôi phục hoặc báo session mất có kiểm soát |
| Node failover | Chuyển routing sang replica khác | Session không phụ thuộc ngầm vào local memory |
| Cache eviction | Evict key test theo policy | Cacheable state được dựng lại; state quan trọng có recovery |
| TTL expiry giữa workflow | Điều khiển clock/TTL test | Workflow không tiếp tục bằng state hết hạn không hợp lệ |
| Cache primary failover | Chuyển primary hoặc mô phỏng mất node | Write acknowledgement và replication semantics được xác minh |
| Network partition | Chặn app truy cập state store | Phân biệt unavailable với missing; không tự tạo state gây sai |
| Partial write | Dừng process giữa các bước update | State version và transition không bị nửa chừng |
| Concurrent update | Hai request cập nhật cùng session | Không lost update hoặc ghi đè state mới |
| Serialization change | Đọc session tạo từ schema cũ | Versioning hoặc migration xử lý an toàn |
| Worker crash | Dừng worker trước/sau side effect và checkpoint | Resume/replay không mất hoặc lặp công việc |
| Cleanup race | Chạy cleanup đồng thời với workflow đang hoạt động | Không xóa state còn lease/owner hợp lệ |
| Store restore | Restore snapshot hoặc replica trong môi trường thử | RPO và tính nhất quán được đo bằng dữ liệu thực |

Không chạy fault trên session thật hoặc dữ liệu người dùng thật. Dùng namespace, tenant và key riêng cho test; đặt giới hạn phạm vi, thời lượng và nút dừng trước khi inject.

## 12. Ví dụ: session checkout mất sau khi cache failover

Giả sử người dùng có session checkout với:
- Cart ID.
- Danh sách sản phẩm.
- Địa chỉ giao hàng.
- Idempotency key cho thao tác đặt đơn.
- Trạng thái PAYMENT_PENDING.

Service gửi yêu cầu authorize payment và nhận response thành công. Ngay sau đó cache primary failover trước khi session được cập nhật thành PAYMENT_AUTHORIZED.

Khi request tiếp theo đến replica mới:
- Replica đọc session cũ hoặc không tìm thấy key.
- Nếu ứng dụng giả định payment chưa chạy và gửi authorize lần nữa, có thể tạo side effect trùng.
- Nếu ứng dụng trả thành công dựa trên dữ liệu client gửi lại mà không xác minh, có thể sai trạng thái.
- Nếu ứng dụng truy vấn payment provider theo idempotency key, nó có thể xác định authorization đã tồn tại và tiếp tục cập nhật workflow.

Cách thiết kế an toàn:
1. Lưu idempotency key bền vững cùng logical order ID.
2. Ghi transaction state vào nguồn dữ liệu chuẩn.
3. Khi session mất, dựng lại context từ order/workflow store.
4. Query payment status bằng idempotency key.
5. Chỉ chuyển state sang PAYMENT_AUTHORIZED khi có bằng chứng.
6. Tiếp tục bước tiếp theo một cách idempotent.
7. Đối soát session cache với business state.

Session cache có thể được dựng lại; trạng thái authorization đã commit không được phụ thuộc duy nhất vào cache.

## 13. Metric và bằng chứng cần thu thập

| Nhóm | Metric hoặc evidence | Câu hỏi cần trả lời |
|---|---|---|
| Session lifecycle | create/read/update/expire/invalidate count | Session mất ở giai đoạn nào? |
| Store health | availability, latency, timeout, failover event | State store có unavailable hay mất dữ liệu? |
| Cache | hit/miss, eviction, memory pressure, key age | Key bị evict hay hết TTL? |
| Replication | lag, acknowledged writes, failover position | Bản cập nhật cuối có được replicate không? |
| State version | version, update conflict, schema version | Có stale hoặc partial state không? |
| Workflow | state transition, checkpoint, resume count | Workflow tiếp tục từ bước hợp lệ nào? |
| Business | order/payment/job status, duplicate/missing | Side effect có bị mất hoặc lặp không? |
| User journey | success rate, session reset, re-auth rate | Người dùng bị ảnh hưởng ra sao? |
| Queue/worker | redelivery, offset, checkpoint age | Công việc nền có được xử lý lại an toàn? |
| Recovery | detection, restore, first success, stable window | RTO và thời gian phục hồi thực tế là bao lâu? |
| Data integrity | reconciliation mismatch, invariant violations | State sau phục hồi có đúng không? |

Mỗi event nên có timestamp UTC, Run ID, session/workflow ID đã giả danh, instance ID, state version và correlation ID. Không ghi session secret, access token hoặc dữ liệu nhạy cảm vào log. Nếu cần truy vết key, dùng test identifier hoặc hash phù hợp với chính sách dữ liệu.

## 14. Tiêu chí đạt và điều kiện dừng

Tiêu chí đạt cần được xác định theo loại state:

**Với cache có thể dựng lại**
- Cache miss không làm sai dữ liệu.
- Nguồn chuẩn trả kết quả đúng.
- Cache stampede được kiểm soát.
- Latency và error rate trở lại mục tiêu sau warm-up.

**Với session tương tác**
- Session được khôi phục hoặc hết hạn theo policy rõ.
- Người dùng không bị gán nhầm session hoặc dữ liệu của người khác.
- Re-authentication không làm lặp side effect.
- Thông báo và đường tiếp tục workflow nhất quán.

**Với workflow/business state**
- Không mất transaction đã commit.
- Không tạo duplicate side effect.
- Resume từ checkpoint hợp lệ.
- State transition tuân thủ invariant.
- RPO/RTO đáp ứng mục tiêu đã phê duyệt.

Điều kiện dừng có thể gồm:
- Phát hiện truy cập chéo session hoặc lộ dữ liệu.
- Duplicate hoặc missing business side effect.
- State transition không hợp lệ.
- State store vượt ngưỡng an toàn.
- Fault lan ra ngoài namespace hoặc tenant thử nghiệm.
- Không thể gỡ fault hoặc đối soát dữ liệu an toàn.
- Critical SLI vượt ngưỡng dừng đã định.

Không xem việc session key xuất hiện trở lại là đủ để pass. Phải xác minh state đúng, owner đúng, version hợp lệ và workflow tiếp tục an toàn.

## 15. Mẫu đặc tả thí nghiệm

Mẫu YAML dưới đây kiểm tra session checkout bị mất sau cache failover. Giá trị là ví dụ; cần thay bằng cấu hình và ngưỡng của môi trường thử.

~~~yaml
experiment_id: REL-TEMP-STATE-006
scenario: checkout-session-loss-during-payment
objective: Verify workflow recovery when temporary session state disappears

test_scope:
  tenant: reliability-test-tenant
  workflow: checkout
  session_namespace: test-session-namespace
  state_store: shared-session-cache

preconditions:
  - Durable order state is available
  - Payment provider supports idempotency lookup
  - Test session and logical order IDs are unique
  - Baseline session and business SLI are recorded
  - Fault removal and reconciliation steps are prepared

initial_state:
  session_state: PAYMENT_PENDING
  order_state: PAYMENT_PENDING
  idempotency_key: test-order-key-006

injection:
  type: cache-primary-failover
  timing: after-payment-authorization-before-session-update
  target: test-session-namespace
  duration_seconds: 60

hypothesis:
  - Session may be missing or stale after failover
  - Durable order state remains authoritative
  - Payment authorization is not duplicated
  - Workflow reconstructs state using the logical order ID
  - User journey resumes or returns a clear recoverable response

observations:
  - session_read_miss
  - session_eviction_count
  - state_store_failover_event
  - replication_lag
  - session_state_version
  - workflow_resume_count
  - payment_authorization_count
  - duplicate_side_effect_count
  - reconciliation_mismatch_count
  - checkout_success_rate
  - recovery_duration

acceptance:
  - No cross-session data exposure
  - No duplicate payment authorization
  - No committed order state is lost
  - Workflow resumes from a valid state
  - Session recovery behavior follows the documented policy
  - Critical journey returns to the approved SLO

stop_conditions:
  - Cross-tenant or cross-user state is observed
  - Duplicate or missing business side effect is detected
  - State invariant is violated
  - Fault escapes the isolated namespace

recovery:
  - Remove injected cache fault
  - Reconcile session with durable workflow state
  - Verify payment status using the idempotency key
  - Confirm stable session and business SLI window

evidence:
  - Cache and replication events
  - Session lifecycle logs with test identifiers
  - Workflow transition audit
  - Payment provider test audit
  - Transaction reconciliation report
  - UTC timeline and run manifest
~~~

Manifest phải ghi rõ state store, durability semantics, TTL, replication policy, schema version và cách tạo fault. Không giả định mọi cache failover đều mất cùng lượng dữ liệu; hãy đo vị trí replication thực tế.

## 16. Đọc kết quả và phân loại lỗi

Kết quả có thể thuộc một trong các nhóm:

- **Expected expiration:** session hết hạn đúng policy; ứng dụng yêu cầu tạo phiên mới hoặc xác thực lại có kiểm soát.
- **Recoverable cache miss:** cache key mất nhưng nguồn chuẩn dựng lại state đúng.
- **State store unavailable:** dữ liệu có thể còn nhưng không truy cập được; ứng dụng chuyển sang hành vi degraded phù hợp.
- **Stale state:** replica trả version cũ; cần kiểm tra read consistency và replication lag.
- **Lost acknowledged write:** ứng dụng đã xác nhận ghi nhưng sau failover dữ liệu không còn; cần đánh giá durability contract và RPO.
- **Partial update:** một phần state đã đổi nhưng transition chưa hoàn tất; cần rollback hoặc reconciliation.
- **Duplicate side effect:** workflow replay tạo lại giao dịch hoặc job.
- **Unrecoverable workflow:** không còn checkpoint hoặc nguồn chuẩn để xác định bước tiếp theo.
- **Schema incompatibility:** state cũ không đọc được sau deployment.
- **Cleanup race:** job dọn dữ liệu xóa session đang hoạt động.

Báo cáo cần tách nguyên nhân, tác động người dùng, dữ liệu và khả năng phục hồi. Một cache miss có thể là expected; một acknowledged write bị mất thường là vấn đề durability nghiêm trọng hơn.

## 17. Những sai lầm thường gặp

- **Coi mọi session là cache có thể bỏ:** workflow hoặc idempotency state có thể cần durability.
- **Dựa vào sticky session:** request có thể chuyển node khi failover.
- **Dùng cache làm nguồn dữ liệu chuẩn cho giao dịch quan trọng:** eviction hoặc failover có thể làm mất trạng thái.
- **Gia hạn TTL không kiểm soát:** giữ state quá lâu hoặc làm session tồn tại ngoài chính sách.
- **Không phân biệt missing và unavailable:** tạo state mới khi store chỉ đang mất kết nối.
- **Ghi session sau side effect mà không có recovery:** crash có thể làm kết quả nghiệp vụ không rõ.
- **Checkpoint trước side effect:** công việc có thể bị bỏ qua nếu process crash.
- **Checkpoint sau side effect mà thiếu idempotency:** replay có thể tạo duplicate.
- **Không xử lý concurrent update:** request cũ ghi đè state mới.
- **Không version hóa session schema:** deployment làm session cũ không tương thích.
- **Chỉ kiểm tra key còn tồn tại:** không xác minh nội dung, version, owner và business invariant.
- **Không đo replication lag và acknowledged-write semantics:** bỏ sót dữ liệu mất sau failover.
- **Không kiểm tra cache stampede:** nhiều request cùng miss tạo tải lên nguồn chuẩn.
- **Không đối soát sau recovery:** workflow có thể hiển thị bình thường nhưng dữ liệu vẫn sai.

## 18. Checklist kiểm thử session và temporary state loss

- [ ] Đã phân loại cache, session, workflow state, checkpoint và idempotency record.
- [ ] Đã xác định nguồn dữ liệu chuẩn và durability contract cho từng loại.
- [ ] Đã ghi TTL, idle timeout, absolute lifetime và policy gia hạn.
- [ ] Đã xác định local memory, shared store, token hoặc durable workflow store.
- [ ] Đã kiểm tra process restart, node failover, eviction, TTL và store partition.
- [ ] Đã kiểm tra stale read, partial write và concurrent update.
- [ ] State transition có version và invariant rõ ràng.
- [ ] Side effect và checkpoint có transaction/idempotency/reconciliation phù hợp.
- [ ] Không tạo session mới khi state store chỉ unavailable mà chưa xác minh.
- [ ] Cache miss và recovery không gây cache stampede.
- [ ] Session isolation không cho phép truy cập chéo người dùng/tenant.
- [ ] Session schema và key rotation có tương thích cần thiết.
- [ ] Đã đối soát transaction, message, workflow và duplicate/missing side effect.
- [ ] SLI/SLO, RTO/RPO và recovery stability window được đo.
- [ ] Evidence có Run ID, timestamp, state version và correlation ID an toàn.
- [ ] Stop conditions và cách gỡ fault đã được chuẩn bị.

## 19. Ghi nhớ

Session và trạng thái tạm có thể mất khi process restart, node failover, cache eviction, TTL expiry, network partition hoặc update dở dang. Tác động phụ thuộc vào vai trò của state: cache có thể dựng lại, session tương tác có thể cần xác thực lại, còn workflow hoặc idempotency state quan trọng phải có nguồn phục hồi đáng tin cậy.

Hãy xác định state lifecycle, nguồn dữ liệu chuẩn, commit boundary, TTL và replication semantics. Tiêm lỗi tại các điểm giữa request hoặc workflow, sau đó xác minh state version, transaction, side effect, quyền sở hữu và trải nghiệm người dùng. Chỉ kết luận phục hồi thành công khi dữ liệu đúng, không có thao tác trùng hoặc mất và SLI/SLO cùng RTO/RPO đáp ứng mục tiêu đã định.
