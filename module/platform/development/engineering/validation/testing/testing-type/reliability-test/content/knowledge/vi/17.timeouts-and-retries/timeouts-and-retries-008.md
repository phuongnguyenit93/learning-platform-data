# Công việc tiếp tục chạy sau khi phía gọi đã dừng chờ

Một request có thể hết thời gian chờ ở phía gọi trong khi công việc phía server vẫn đang chạy. Caller nhận timeout, đóng connection hoặc hủy future, nhưng database query, worker, external API call hay tác vụ nền có thể tiếp tục. Nếu client lập tức gửi lại request, hệ thống có thể thực hiện cùng một nghiệp vụ lần thứ hai trong khi lần đầu chưa kết thúc. Kết quả là hai job cùng chạy, dữ liệu bị cập nhật trùng, tài nguyên bị giữ lâu hoặc caller không biết thao tác đã thành công hay chưa.

Timeout và cancellation là hai sự kiện khác nhau. Timeout thường chỉ có nghĩa phía gọi không nhận được kết quả trong thời hạn. Nó không tự động chứng minh server đã dừng xử lý. Cancellation là yêu cầu hủy công việc, nhưng yêu cầu đó chỉ có hiệu lực nếu được truyền đến đúng thành phần và thành phần đó có khả năng dừng an toàn. Ngay cả khi cancellation được gửi, một thao tác đã commit hoặc side effect đã xảy ra cũng không thể được hoàn tác chỉ bằng cách đóng socket.

Kiểm thử độ tin cậy cần chứng minh hệ thống xử lý đúng trường hợp caller ngừng chờ nhưng công việc còn tiếp tục: công việc được hủy ở điểm an toàn, được phép hoàn tất và ghi nhận kết quả, hoặc được chuyển sang cơ chế theo dõi bền vững. Khi caller retry, hệ thống phải nhận diện cùng operation, tránh tạo tác dụng phụ trùng và cung cấp cách tra cứu kết quả. Bài học này tập trung vào vòng đời công việc, deadline, cancellation propagation, idempotency, orphan work, resource cleanup và cách thu bằng chứng.

## 1. Phân biệt timeout, cancellation và completion

Ba khái niệm cần được tách biệt:

| Khái niệm | Ý nghĩa | Điều không thể suy ra |
|---|---|---|
| Timeout | Một phía không nhận được kết quả trong thời hạn đã định | Không chứng minh server hoặc worker đã dừng |
| Cancellation | Một yêu cầu hủy thực thi được gửi đến công việc | Không chứng minh mọi thành phần đã dừng hoặc side effect đã được hoàn tác |
| Completion | Công việc đã đi đến trạng thái kết thúc theo hợp đồng | Không nhất thiết caller đã nhận được response |

Ví dụ, một API tạo báo cáo nhận request và đưa job vào worker. Caller chờ 2 giây rồi timeout. Worker vẫn xử lý thêm 30 giây và lưu file. Nếu client gửi lại request mà không có operation identity ổn định, hệ thống có thể tạo hai báo cáo và tiêu thụ gấp đôi CPU, I/O và storage.

### 1.1. Caller timeout không phải server timeout

Một request có thể có nhiều deadline:

- Caller hoặc browser timeout.
- API gateway timeout.
- Reverse proxy timeout.
- HTTP client response timeout.
- Server request deadline.
- Database statement timeout.
- External dependency timeout.
- Worker execution timeout.

Các timeout này có thể khác nhau. Nếu gateway timeout sau 10 giây nhưng server không nhận được deadline tương ứng, server có thể tiếp tục xử lý nhiều phút. Nếu database query có timeout dài hơn request, query có thể còn chạy sau khi client đã ngắt kết nối.

### 1.2. Cancellation là hợp tác

Nhiều runtime và thư viện dùng cancellation token, interrupt, context hoặc tín hiệu tương đương. Tín hiệu chỉ giúp công việc biết rằng không còn cần tiếp tục. Code phải kiểm tra tín hiệu tại các điểm thích hợp và dọn dẹp tài nguyên.

Một đoạn code không kiểm tra cancellation có thể tiếp tục chạy đến hết. Một lời gọi blocking hoặc thư viện native có thể không phản ứng ngay. Một external API đã nhận request có thể vẫn hoàn tất dù caller đóng connection.

### 1.3. Completion có thể xảy ra sau timeout

Nếu server hoàn tất sau khi caller timeout, hệ thống cần giữ khả năng xác định kết quả. Caller có thể truy vấn operation status, dùng idempotency key để lấy lại kết quả hoặc nhận event khi công việc hoàn tất. Không nên coi response bị mất là bằng chứng công việc thất bại.

## 2. Vòng đời của một operation

Một operation có thể có các trạng thái:

```text
RECEIVED
   |
   v
ACCEPTED -> QUEUED -> RUNNING
                       |
             +---------+----------+
             |         |          |
             v         v          v
         COMPLETED   FAILED   CANCELLING
                                  |
                                  v
                           CANCELLED / COMPLETED
                                  |
                                  v
                         CLEANUP / RECONCILIATION
```

Sơ đồ chỉ minh họa. Trạng thái thật cần phản ánh semantics của hệ thống. Ví dụ, khi cancellation đến sau commit, kết quả nghiệp vụ có thể là COMPLETED dù caller đã timeout. Nếu công việc không thể dừng ngay, trạng thái CANCELLING nên được giữ cho đến khi worker xác nhận đã dừng hoặc đi đến điểm an toàn.

Một operation record bền vững nên có:

- Operation ID hoặc idempotency key.
- Chủ thể/tenant và loại nghiệp vụ.
- Trạng thái hiện tại.
- Thời điểm nhận, bắt đầu, hoàn tất và cập nhật cuối.
- Deadline hoặc thời hạn hiệu lực.
- Worker/attempt đang sở hữu công việc.
- Version hoặc fencing token.
- Kết quả hoặc mã lỗi có thể truy vấn.
- Thông tin cancellation và cleanup.

Không nhất thiết mọi hệ thống cần lưu mọi trường, nhưng phải có đủ thông tin để xác định operation đã được nhận, đang chạy, đã hoàn tất hay chưa rõ kết quả.

## 3. Công việc mồ côi (orphan work)

Orphan work là công việc tiếp tục tiêu thụ tài nguyên hoặc tạo tác dụng phụ trong khi không còn caller, workflow hoặc chủ thể nào theo dõi kết quả của nó. Ví dụ:

- Client đóng connection nhưng server vẫn chạy thuật toán tốn CPU.
- Gateway timeout nhưng database query chưa bị hủy.
- Request retry tạo job thứ hai trong khi job đầu còn chạy.
- Worker mất lease nhưng tiếp tục ghi dữ liệu.
- Process tạo subprocess nhưng không dừng subprocess khi request bị hủy.
- Tác vụ nền chạy sau khi tenant hoặc operation đã hết hiệu lực.

Orphan work có thể làm tăng tải mà không tạo giá trị cho người dùng. Nhiều orphan work tích tụ có thể chiếm thread, connection, memory, file descriptor, quota và worker slot, dẫn đến sự cố dây chuyền.

### 3.1. Dấu hiệu nhận biết

- Số job RUNNING cao hơn số operation còn hợp lệ.
- Worker chạy lâu hơn deadline nghiệp vụ.
- Database query tiếp tục sau request timeout.
- CPU hoặc I/O tăng nhưng không có request tương ứng.
- Job trùng operation ID hoặc cùng business key.
- Lease hết hạn nhưng worker cũ vẫn phát heartbeat hoặc ghi dữ liệu.
- Connection pool không giảm sau khi caller đã dừng chờ.
- Cancellation requested tăng nhưng cancellation acknowledged không tăng.

### 3.2. Phân biệt orphan với job nền hợp lệ

Một job nền có thể tiếp tục sau khi HTTP request kết thúc theo thiết kế. Ví dụ API trả 202 Accepted cùng operation ID và job được theo dõi độc lập. Đây không phải orphan work nếu:

- Việc nhận job đã được ghi bền vững.
- Caller có operation ID và cách truy vấn trạng thái.
- Job có owner, deadline hoặc retention policy.
- Có cơ chế retry, cancel hoặc reconciliation.
- Kết quả và side effect được ghi nhận.

Vấn đề không nằm ở việc công việc sống lâu hơn request, mà ở việc công việc không còn được quản lý theo một hợp đồng rõ ràng.

## 4. Deadline propagation xuyên các tầng

Deadline là thời điểm cuối cùng mà operation còn có giá trị hoặc được phép tiếp tục. Thay vì mỗi tầng tự đặt timeout độc lập, caller nên truyền thời gian còn lại hoặc deadline tuyệt đối xuống các dependency.

Ví dụ:

```text
Caller deadline: 5 giây
  API gateway còn 4,5 giây
    Application còn 4,2 giây
      Inventory call còn 1,0 giây
      Database transaction còn 2,0 giây
      Payment sandbox còn 1,0 giây
```

Các con số là minh họa. Tổng thời gian của các lời gọi tuần tự, retry, queue wait và cleanup phải nằm trong deadline tổng. Nếu mỗi tầng reset timeout về 5 giây, request có thể kéo dài lâu hơn dự kiến.

### 4.1. Deadline tuyệt đối và thời gian còn lại

Deadline tuyệt đối có thể được biểu diễn theo clock chung hoặc metadata của giao thức. Thời gian còn lại được tính tại mỗi hop để tránh cộng dồn timeout cố định. Khi truyền giữa máy, cần tính đến clock skew; nhiều RPC framework có cơ chế truyền deadline hoặc timeout budget riêng.

Trong cùng process, monotonic clock phù hợp để đo duration. Không so sánh monotonic timestamp giữa host khác nhau.

### 4.2. Không khởi động công việc đã hết deadline

Một request có thể chờ trong queue lâu đến mức deadline đã hết trước khi worker bắt đầu. Worker cần kiểm tra deadline trước khi thực hiện side effect. Nếu đã hết hạn, chuyển trạng thái EXPIRED hoặc REJECTED theo contract, không bắt đầu công việc tốn tài nguyên vô ích.

### 4.3. Deadline và cleanup

Dành một phần ngân sách cho cleanup: rollback transaction chưa commit, trả connection, release lease, đóng file, hủy subprocess và ghi trạng thái cuối. Nếu deadline không đủ để cleanup hoàn chỉnh, dùng cơ chế recovery bền vững thay vì giả định process sẽ luôn có thời gian.

## 5. Cancellation propagation

Cancellation cần được truyền từ caller đến các hoạt động con:

1. Caller timeout hoặc chủ động cancel.
2. API nhận biết request không còn được chờ hoặc có cancellation signal.
3. Application truyền signal đến service call, query và worker nếu hợp đồng cho phép.
4. Các thành phần kiểm tra signal tại điểm an toàn.
5. Hoạt động đang chờ được hủy hoặc kết thúc theo deadline.
6. Tài nguyên được cleanup.
7. Operation state được cập nhật thành CANCELLED, COMPLETED hoặc UNKNOWN theo kết quả thực tế.

Không phải mọi công việc đều có thể hủy. Một transaction có thể đã commit; một payment provider có thể đã nhận yêu cầu; một file upload có thể đã được ghi một phần. Cần phân biệt hủy thực thi với compensation nghiệp vụ.

### 5.1. Cancellation token

Token hoặc context cancellation nên được truyền rõ qua các hàm và dependency. Tránh tạo token mới ở mỗi lớp mà không liên kết với token của caller. Khi parent bị cancel, child operation cần nhận được signal theo chính sách.

### 5.2. Kiểm tra cancellation ở điểm an toàn

Ví dụ các điểm phù hợp:

- Trước khi lấy công việc từ queue.
- Trước khi bắt đầu transaction.
- Giữa các batch chunk.
- Trước khi gọi external API.
- Sau khi một lời gọi blocking trở về.
- Trước khi commit nếu transaction chưa commit.
- Trước khi phát event hoặc thực hiện side effect tiếp theo.

Không kiểm tra token chỉ ở đầu hàm rồi chạy một vòng lặp dài mà không kiểm tra lại.

### 5.3. Cancellation acknowledgement

Gửi cancellation không đồng nghĩa đã dừng. Nên có tín hiệu hoặc trạng thái xác nhận:

- Cancellation requested.
- Cancellation observed.
- Work stopped at safe point.
- Cleanup completed.
- Final state persisted.

Nếu worker không xác nhận trong thời hạn, hệ thống cần cảnh báo và có chính sách xử lý lease hoặc process. Không đánh dấu CANCELLED chỉ vì API đã gửi tín hiệu.

## 6. Hủy transaction và query database

Database query có thể tiếp tục chạy sau khi client connection bị đóng, tùy driver, server, transaction và cách hủy được triển khai. Kiểm thử cần xác minh cancellation đi đến database và tài nguyên được giải phóng.

### 6.1. Statement timeout

Statement timeout giới hạn thời gian một câu lệnh được phép chạy theo semantics của database. Nó khác với HTTP response timeout. Có thể cấu hình timeout ở session, transaction, driver hoặc query cụ thể.

Kiểm tra:

- Query thực sự bị dừng ở database.
- Lock được giải phóng.
- Transaction chưa commit được rollback.
- Connection trở lại pool hoặc bị loại bỏ nếu không còn an toàn.
- Không có query tiếp tục tiêu thụ CPU sau khi caller đã timeout vượt quá giới hạn.

### 6.2. Transaction đã commit

Nếu commit hoàn tất nhưng response bị mất, caller không thể kết luận transaction thất bại. Retry có thể thực hiện lần ghi thứ hai. Dùng transaction ID, idempotency key hoặc unique constraint để truy vấn kết quả.

### 6.3. Hủy giữa transaction

Nếu cancellation xảy ra trước commit, transaction thường cần rollback. Nếu một số side effect bên ngoài đã xảy ra trong lúc transaction mở, rollback database không thể tự hoàn tác chúng. Tránh gọi external API trong transaction dài nếu có thể; dùng outbox, saga hoặc compensation theo thiết kế.

## 7. External API và kết quả chưa xác định

Khi caller timeout trong lúc gọi payment, shipping hoặc identity provider, kết quả có thể ở trạng thái UNKNOWN:

- Request chưa đến provider.
- Provider nhận request nhưng chưa xử lý.
- Provider đã xử lý nhưng response bị mất.
- Provider đã xử lý và trả response nhưng proxy/client không nhận được.

Không retry thao tác ghi với operation ID mới chỉ vì caller timeout. Cần:

1. Dùng idempotency key ổn định qua retry.
2. Tra cứu operation ở provider nếu có API query status.
3. Đối chiếu webhook, ledger hoặc transaction reference.
4. Chỉ retry khi đã xác định operation chưa được thực hiện hoặc provider bảo đảm idempotency.
5. Giữ trạng thái UNKNOWN nếu chưa đủ bằng chứng.

### 7.1. Không coi timeout là thất bại nghiệp vụ

Timeout là kết quả của đường giao tiếp. Nó không cho biết chắc chắn tác dụng nghiệp vụ đã xảy ra hay chưa. UI và API nên thể hiện trạng thái “đang xác minh” hoặc “chưa rõ kết quả” nếu phù hợp, thay vì tự động báo thất bại rồi khuyến khích người dùng tạo giao dịch mới.

### 7.2. Reconciliation

Một reconciliation worker có thể tìm operation UNKNOWN, tra cứu nguồn có thẩm quyền và cập nhật trạng thái. Cần có giới hạn retry, audit trail và xử lý manual review khi provider không thể xác định kết quả.

## 8. Idempotency khi caller retry

Idempotency bảo đảm cùng một operation identity không tạo thêm tác dụng nghiệp vụ khi được gửi lại. Đây là cơ chế quan trọng khi caller timeout mà công việc đầu có thể còn chạy.

Một idempotency record nên ràng buộc:

- Key duy nhất trong phạm vi tenant/client và loại operation.
- Hash hoặc fingerprint của payload để phát hiện key bị dùng lại với dữ liệu khác.
- Trạng thái operation.
- Kết quả cuối hoặc tham chiếu đến kết quả.
- Thời hạn lưu key dài hơn cửa sổ retry có thể xảy ra.

### 8.1. Request trùng khi operation còn RUNNING

Khi request cùng key đến lần nữa:

- Nếu operation COMPLETED, trả lại kết quả đã lưu.
- Nếu operation RUNNING, trả trạng thái đang xử lý hoặc cùng operation ID.
- Nếu operation FAILED_RETRYABLE, chỉ cho retry theo policy.
- Nếu operation UNKNOWN, tra cứu trước khi thực hiện lại.
- Nếu payload khác với payload ban đầu, trả conflict.

Không tạo worker thứ hai chỉ vì caller gửi lại request khi lần đầu chưa có response.

### 8.2. Idempotency không thay thế cancellation

Idempotency ngăn tác dụng phụ trùng nhưng không tự giải phóng CPU, thread, connection hoặc lock của công việc mồ côi. Cần cả cancellation/timeout cleanup lẫn operation deduplication.

### 8.3. Retention của idempotency key

Nếu key bị xóa quá sớm, một retry muộn có thể tạo tác dụng phụ lần nữa. Chọn retention theo thời gian retry tối đa, client behavior, queue delay và thời gian reconciliation. Ghi rõ policy khi key hết hạn.

## 9. Queue, worker và job chạy sau request

Một API bất đồng bộ có thể trả 202 Accepted ngay sau khi ghi job bền vững. Caller không cần giữ connection đến khi job hoàn tất. Khi đó:

- Job có operation ID.
- Trạng thái job được lưu bền vững.
- Worker có lease hoặc ownership.
- Caller có endpoint/status event để theo dõi.
- Cancellation được biểu diễn thành yêu cầu đối với job.
- Retry và redelivery không tạo side effect trùng.

### 9.1. Worker không nhận được cancellation

Nếu HTTP request kết thúc nhưng job đã được enqueue, job có thể tiếp tục theo contract. Không nên tự động hủy mọi job chỉ vì connection đóng nếu API đã cam kết nhận xử lý bất đồng bộ.

Ngược lại, nếu công việc chỉ là xử lý đồng bộ gắn với request và caller đã cancel, worker cần nhận signal hoặc deadline và dừng tại điểm an toàn.

### 9.2. Lease và worker ownership

Worker có thể giữ lease để chứng minh quyền xử lý. Nếu lease hết hạn, worker mới có thể nhận job. Worker cũ có thể vẫn chạy sau pause hoặc network partition; cần fencing token hoặc kiểm tra version tại nơi ghi để worker cũ không ghi sau khi mất quyền.

### 9.3. Job cancellation

Hủy job cần phân biệt:

- Chưa bắt đầu: có thể chuyển CANCELLED ngay.
- Đang chạy và chưa có side effect: yêu cầu worker dừng.
- Đã tạo side effect: cần compensation hoặc trạng thái hoàn tất.
- Đang ở điểm commit: xác minh kết quả trước khi kết luận.
- Worker mất liên lạc: giữ trạng thái CANCELLING/UNKNOWN cho đến khi lease hoặc reconciliation giải quyết.

## 10. Subprocess, thread và tài nguyên cục bộ

Một request có thể tạo subprocess, thread, file hoặc temporary artifact. Khi caller timeout:

- Subprocess có thể tiếp tục chạy.
- Thread có thể giữ reference và memory.
- File descriptor có thể không được đóng.
- Temporary file có thể tồn tại mãi.
- Lock hoặc semaphore có thể không được release.
- Connection pool có thể giữ socket đến dependency.

### 10.1. Quản lý vòng đời

Gắn child process/task với operation owner. Khi cancel, gửi tín hiệu dừng, chờ trong grace period, xác minh process kết thúc và dọn tài nguyên. Nếu buộc phải terminate, ghi exit reason và trạng thái công việc.

### 10.2. Không nuốt interrupt/cancellation

Trong một số runtime, interrupt là tín hiệu hợp tác. Code bắt exception rồi bỏ qua có thể làm công việc tiếp tục vô hạn. Nếu cần bắt để cleanup, phải truyền lại cancellation hoặc kết thúc theo hợp đồng.

### 10.3. Cleanup phải idempotent

Cleanup có thể được gọi nhiều lần do timeout, retry hoặc process shutdown. Nó nên an toàn khi chạy lặp: đóng connection đã đóng, xóa artifact tạm đúng owner, release lease đúng version và không xóa dữ liệu đã commit.

## 11. Grace period và điểm không thể hủy

Một công việc có thể cần thời gian để dừng an toàn. Grace period cho phép hoàn tất bước hiện tại, rollback hoặc ghi trạng thái cuối. Nếu grace period quá ngắn, process có thể bị kill giữa side effect; nếu quá dài, orphan work giữ tài nguyên quá lâu.

Xác định:

- Thời gian tối đa để quan sát cancellation.
- Thời gian tối đa để dừng dependency call.
- Thời gian rollback/cleanup.
- Thời gian xác nhận trạng thái cuối.
- Thời điểm buộc terminate.

### 11.1. Điểm không thể hủy (point of no return)

Một số bước không thể hủy hoặc đảo ngược sau khi thực hiện:

- Payment provider đã capture.
- Email đã gửi.
- Event đã publish đến consumer ngoài phạm vi kiểm soát.
- File đã được chia sẻ hoặc tải xuống.
- Transaction đã commit.

Trước điểm đó, cancellation có thể dừng công việc. Sau điểm đó, cần hoàn tất và ghi kết quả hoặc chạy compensation. Không báo CANCELLED nếu side effect không thể đảo ngược đã xảy ra.

### 11.2. Compensation không phải rollback

Rollback transaction hoàn tác thay đổi trong một transaction chưa commit. Compensation là một nghiệp vụ mới nhằm bù trừ tác dụng đã xảy ra, ví dụ refund sau payment capture. Compensation có thể thất bại và cần retry hoặc manual review; không nên trình bày như thể trạng thái ban đầu được khôi phục tức thì.

## 12. Kiểm thử công việc tiếp tục sau caller timeout

### 12.1. Xác định giả thuyết và invariant

Ví dụ giả thuyết: khi caller timeout sau 500 ms, worker vẫn có thể hoàn tất job trong 5 giây. Retry cùng idempotency key phải tham chiếu operation cũ, không tạo job mới.

Invariant:

- Một operation identity chỉ có một tác dụng nghiệp vụ.
- Caller timeout không tự chuyển operation sang FAILED nếu kết quả chưa biết.
- Cancellation request được ghi nhận và worker xác nhận theo deadline.
- Job không tiếp tục giữ tài nguyên sau khi kết thúc.
- Kết quả cuối có thể truy vấn được.

### 12.2. Tạo điểm đồng bộ trong test

Dùng barrier, latch hoặc controllable dependency để giữ worker ở một điểm xác định:

1. Gửi request tạo operation với ID riêng.
2. Worker bắt đầu và báo RUNNING.
3. Test giữ worker trước side effect hoặc trước commit.
4. Caller timeout hoặc gửi cancellation.
5. Quan sát cancellation signal đến worker.
6. Cho worker tiếp tục hoặc dừng theo nhánh test.
7. Gửi retry cùng idempotency key.
8. Kiểm tra operation count, side effect và final state.

Không dựa hoàn toàn vào sleep cố định. Dùng trạng thái, latch hoặc event để xác định đúng thời điểm.

### 12.3. Các nhánh cần kiểm tra

- Timeout trước khi server nhận request.
- Timeout sau khi server nhận nhưng trước khi worker bắt đầu.
- Timeout khi worker đang chạy nhưng chưa tạo side effect.
- Timeout ngay trước commit.
- Timeout ngay sau commit nhưng trước response.
- Cancellation trong khi chờ dependency.
- Cancellation khi job đang chờ queue.
- Caller disconnect nhưng API đã trả 202 và job được nhận bền vững.
- Worker mất lease rồi tiếp tục chạy.
- Process restart khi operation ở trạng thái RUNNING/CANCELLING.

## 13. Ví dụ: timeout sau khi tạo báo cáo

Giả sử API tạo báo cáo lớn. Request có operation ID và idempotency key. Worker đọc dữ liệu, tạo file và lưu metadata.

Kịch bản:

1. Caller gửi POST với key K-100.
2. Server ghi operation K-100 ở trạng thái ACCEPTED.
3. Worker chuyển trạng thái RUNNING.
4. Caller timeout sau 2 giây.
5. Worker tiếp tục tạo file và hoàn tất sau 20 giây.
6. Caller retry cùng key K-100.
7. Server trả operation ID hiện có hoặc kết quả đã hoàn tất.
8. Chỉ có một report artifact hợp lệ và một business operation.

Nếu caller gửi key khác cho cùng yêu cầu nghiệp vụ, hệ thống không thể tự biết đó là retry trừ khi có business uniqueness rule. Idempotency key cần được giữ ổn định bởi client hoặc một operation identity được tạo trước và truy vấn lại được.

### 13.1. Nhánh cancellation thực sự

Nếu caller có quyền hủy report:

- API ghi cancellation requested.
- Worker kiểm tra token ở ranh giới batch.
- Worker dừng đọc dữ liệu mới.
- Temporary file được đóng hoặc xóa.
- Operation chuyển CANCELLED sau khi cleanup.
- Không publish artifact hoàn chỉnh.

Nếu file đã được publish hoặc metadata đã commit, có thể cần chuyển sang COMPLETED hoặc COMPENSATING thay vì CANCELLED. Tiêu chí phụ thuộc điểm không thể hủy của nghiệp vụ.

## 14. Ví dụ: payment timeout với kết quả UNKNOWN

Caller gửi yêu cầu thanh toán. Payment provider xử lý nhưng response không đến trước client timeout.

Không được giả định payment thất bại và gửi một payment mới. Quy trình an toàn:

1. Ghi operation ID và idempotency key trước khi gọi provider.
2. Khi timeout, chuyển operation sang UNKNOWN hoặc VERIFYING.
3. Tra cứu provider bằng reference hoặc idempotency key.
4. Nếu provider xác nhận thành công, cập nhật trạng thái COMPLETED.
5. Nếu provider xác nhận chưa nhận/thất bại, retry theo policy.
6. Nếu provider chưa thể xác định, giữ UNKNOWN và đưa vào reconciliation.
7. Chỉ thông báo kết quả cuối khi có bằng chứng đủ tin cậy.

Kiểm thử cần mô phỏng response bị mất sau khi provider đã xử lý, sau đó xác minh không tạo capture thứ hai. Có thể dùng sandbox hoặc stub có state; không tạo giao dịch thật để thử.

## 15. Metrics, log và trace để phát hiện orphan work

### 15.1. Metrics

Theo dõi:

- Active operation count theo trạng thái.
- Operation age và số operation vượt deadline.
- Cancellation requested, observed, acknowledged và completed.
- Worker active, idle, blocked và queue wait.
- Job retry, duplicate suppression và unknown outcome.
- Database query còn chạy sau request timeout.
- Connection pool active/idle/waiting.
- Thread count, subprocess count, file descriptor và memory.
- Lease expiry và fencing rejection.
- Temporary artifact count/age.
- Reconciliation backlog và thời gian xử lý UNKNOWN.

Đừng chỉ đếm cancellation request. Cần đo tỷ lệ cancellation được xác nhận và thời gian từ request đến khi tài nguyên thực sự được giải phóng.

### 15.2. Log và trace

Gắn operation ID, request ID, trace ID, attempt number, worker ID, lease version và transaction ID. Ghi các mốc:

- Accepted.
- Queued.
- Started.
- Caller timeout/disconnect.
- Cancellation requested/observed.
- Side effect started/committed.
- Cleanup started/completed.
- Final state persisted.
- Retry received.

Không đưa ID có cardinality cao vào metric label; dùng log và trace để truy vết chi tiết. Không ghi token, secret hoặc dữ liệu nhạy cảm.

### 15.3. Đo tài nguyên sau khi caller dừng chờ

Sau timeout, đo số worker, query, connection, file descriptor và subprocess còn hoạt động. So sánh với baseline và chờ đến khi operation hoàn tất hoặc bị hủy. Nếu tài nguyên không giảm sau final state, kiểm tra cleanup leak.

## 16. Ma trận kiểm thử

| Tình huống | Hành vi mong đợi | Bằng chứng đạt |
|---|---|---|
| Caller timeout trước khi server nhận | Không có operation hoặc side effect | Access log và operation store |
| Timeout khi queued | Job được giữ hoặc hủy theo contract | Operation state và queue record |
| Timeout khi running | Worker tiếp tục có quản lý hoặc dừng theo cancellation | Worker state, deadline và final state |
| Cancellation trước side effect | Dừng tại điểm an toàn | Không có transaction/event/file được tạo |
| Cancellation sau commit | Kết quả được xác minh, không giả báo CANCELLED | Transaction ID và operation state |
| Response mất sau commit | Retry lấy lại kết quả cũ | Một operation và một side effect |
| Retry khi RUNNING | Tham chiếu operation hiện có | Không tạo worker/job thứ hai |
| Worker mất lease | Worker cũ bị fencing tại nơi ghi | Token/version và rejected stale write |
| Dependency không phản hồi | Query/call bị timeout hoặc cancellation theo deadline | Dependency log, pool và query state |
| Process restart | Operation được resume, reconcile hoặc đánh dấu UNKNOWN | Recovery log và final state |
| Cancellation không được acknowledge | Alert và recovery policy được kích hoạt | Cancellation age và alert |
| Cleanup lỗi | Resource leak được phát hiện và xử lý | FD, thread, file, connection và cleanup log |

## 17. Quy trình kiểm thử từ đầu đến cuối

**Bước 1 — Chọn operation.** Xác định endpoint, job hoặc workflow có thể sống lâu hơn caller.

**Bước 2 — Định nghĩa contract.** Caller timeout có nghĩa gì; job được tiếp tục hay hủy; trạng thái nào có thể truy vấn; point of no return nằm ở đâu?

**Bước 3 — Xác định invariant.** Một operation không tạo side effect trùng; kết quả UNKNOWN không bị coi là thất bại; resource phải được giải phóng.

**Bước 4 — Thiết lập quan sát.** Ghi operation ID, request ID, worker ID, transaction ID, trạng thái và resource metrics.

**Bước 5 — Tạo baseline.** Chạy operation bình thường và ghi thời gian, tài nguyên, trạng thái cùng side effect.

**Bước 6 — Giữ công việc tại điểm kiểm soát.** Dùng barrier hoặc dependency controllable để giữ worker trước/sau side effect.

**Bước 7 — Gây caller timeout/disconnect.** Xác minh caller dừng chờ và xác định server/worker có tiếp tục không.

**Bước 8 — Thử cancellation.** Gửi cancellation, theo dõi propagation, acknowledgement, safe point và cleanup.

**Bước 9 — Thử retry.** Gửi lại cùng operation identity; xác minh deduplication và kết quả.

**Bước 10 — Thử crash/restart hoặc lease expiry.** Kiểm tra operation được resume, reconcile hoặc fencing.

**Bước 11 — Đối soát.** Kiểm tra transaction, event, file, payment sandbox, queue và side effect.

**Bước 12 — Đánh giá tài nguyên và SLO.** Xác minh orphan work không tồn tại quá giới hạn, resource trở về baseline và latency/throughput ổn định.

**Bước 13 — Lưu bằng chứng.** Giữ timeline, logs, traces, metrics, operation records và kết luận.

## 18. Các lỗi thiết kế và đánh giá thường gặp

- **Coi caller timeout là cancellation:** server vẫn chạy nhưng không ai theo dõi.
- **Đóng socket để dừng công việc:** query hoặc external API có thể tiếp tục.
- **Tạo cancellation token mới ở mỗi tầng:** tín hiệu không đến child operation.
- **Bắt interrupt rồi bỏ qua:** worker tiếp tục chạy sau khi được yêu cầu dừng.
- **Đánh dấu CANCELLED ngay khi gửi signal:** không có xác nhận công việc đã dừng.
- **Retry với operation ID mới:** tạo side effect trùng.
- **Coi timeout payment là thất bại:** có thể capture đã hoàn tất.
- **Hủy sau point of no return:** trạng thái nghiệp vụ bị báo sai.
- **Không có operation status:** caller không thể tra cứu kết quả sau timeout.
- **Không kiểm tra worker mất lease:** worker cũ có thể ghi sau worker mới.
- **Không cleanup subprocess/file/connection:** tài nguyên rò rỉ.
- **Không giới hạn orphan age:** công việc vô chủ tiếp tục chiếm capacity.
- **Chỉ đo API latency:** bỏ qua query, job và side effect còn chạy phía sau.
- **Không test process restart:** operation RUNNING có thể bị kẹt vĩnh viễn.

## 19. Checklist báo cáo

| Nhóm | Câu hỏi xác minh |
|---|---|
| Contract | Caller timeout, cancellation và completion được định nghĩa riêng chưa? |
| Operation identity | Có operation ID/idempotency key ổn định qua retry không? |
| Deadline | Deadline có truyền xuyên gateway, app, DB, worker và dependency không? |
| Cancellation | Child operation nhận signal và kiểm tra ở safe point không? |
| Acknowledgement | Có bằng chứng worker đã dừng và cleanup xong không? |
| Transaction | Query/transaction có dừng hoặc commit/rollback theo trạng thái thật không? |
| External side effect | Kết quả UNKNOWN được tra cứu trước retry không? |
| Worker | Lease, ownership và fencing có ngăn worker cũ ghi không? |
| Resource | Thread, connection, subprocess, FD và temporary file có được giải phóng không? |
| Retry | Retry cùng operation có deduplicate và trả kết quả nhất quán không? |
| Recovery | Process restart hoặc worker crash có resume/reconcile được không? |
| Observability | Operation age, cancellation lag và orphan work có metric/log/trace không? |
| Correctness | Không mất, trùng hoặc báo sai trạng thái nghiệp vụ không? |
| SLI/SLO | Timeout, latency, resource và completion time có đạt mục tiêu không? |

## 20. Mẫu kết luận

**Operation và phạm vi:** [endpoint, job, workflow, dependency].

**Contract:** [caller timeout, cancellation semantics, operation status và point of no return].

**Deadline:** [caller, gateway, application, database, worker và dependency].

**Kịch bản:** [điểm giữ công việc, thời điểm timeout, cancellation, retry, restart hoặc lease expiry].

**Cancellation:** [requested, observed, acknowledged, safe point và cleanup].

**Operation result:** [COMPLETED, CANCELLED, FAILED, UNKNOWN hoặc trạng thái riêng].

**Idempotency:** [key, số operation, số side effect và kết quả retry].

**Data correctness:** [transaction, event, file, payment sandbox và reconciliation].

**Resource:** [worker, query, connection, thread, FD, subprocess và memory sau timeout].

**SLI/SLO:** [latency, completion, orphan age, cancellation lag và error rate].

**Bằng chứng và giới hạn:** [log, trace, metric, ID, môi trường và nhánh chưa thử].

**Kết luận:** [đạt/không đạt, rủi ro còn lại, owner và hành động tiếp theo].

## 21. Ghi nhớ

Caller timeout chỉ cho biết phía gọi đã dừng chờ; công việc phía server, database, worker hoặc external provider có thể vẫn chạy. Cancellation là tín hiệu hợp tác và cần được truyền đến child operation, kiểm tra tại điểm an toàn, xác nhận đã dừng và cleanup tài nguyên. Một operation đã commit hoặc tạo side effect không thể được coi là CANCELLED chỉ vì connection đóng.

Thiết kế đáng tin cậy cần deadline propagation, operation identity ổn định, idempotency, trạng thái có thể truy vấn, fencing cho worker có lease và reconciliation cho kết quả UNKNOWN. Kiểm thử phải tạo timeout trước/sau side effect, thử cancellation, retry, worker crash và process restart; sau đó đối soát dữ liệu và đo resource còn tồn tại. Khi caller dừng chờ, hệ thống vẫn phải biết công việc nào tiếp tục hợp lệ, công việc nào đã dừng và công việc nào cần xác minh. Chỉ khi không có orphan work ngoài chính sách, không có tác dụng phụ trùng và kết quả cuối có bằng chứng, hành vi sau timeout mới được xem là đáng tin cậy.
