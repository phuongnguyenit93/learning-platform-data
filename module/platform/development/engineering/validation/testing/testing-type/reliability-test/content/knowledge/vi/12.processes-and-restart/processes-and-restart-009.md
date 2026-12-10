# Đối chiếu tài nguyên, khóa và dữ liệu tồn dư sau crash

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định những tài nguyên và trạng thái có thể còn tồn tại sau khi process, worker hoặc node bị crash.
- Phân biệt tài nguyên thuộc vòng đời process với tài nguyên phân tán có lease, TTL hoặc ownership độc lập.
- Kiểm tra orphan process, socket, file descriptor, temporary file, lock, lease, queue item và transaction chưa rõ kết quả.
- Thiết kế cơ chế ownership, fencing, timeout và cleanup để tiến trình mới không dùng nhầm tài nguyên của tiến trình cũ.
- Đối chiếu dữ liệu trước và sau crash bằng transaction ID, version, checkpoint, offset và business invariant.
- Tiêm lỗi tại các điểm khác nhau trong vòng đời xử lý để kiểm tra cleanup, retry và khả năng phục hồi.
- Thu thập bằng chứng rằng tài nguyên được giải phóng, trạng thái tồn dư được xử lý và nghiệp vụ không bị mất hoặc lặp.

## 1. Vì sao phải đối chiếu sau crash

Khi một process kết thúc bình thường, ứng dụng có thể chạy shutdown hook, đóng connection, flush dữ liệu, dừng worker và xóa temporary resource. Khi process bị crash, bị kill cưỡng bức, máy ảo mất nguồn hoặc node bị mất kết nối, những bước cleanup này có thể không chạy.

Hệ điều hành thường thu hồi một số tài nguyên gắn trực tiếp với process khi process thực sự kết thúc, chẳng hạn memory address space và file descriptor của process. Tuy nhiên, tài nguyên đã được tạo ở hệ thống khác có thể tiếp tục tồn tại: database lock, distributed lease, queue message, cloud resource, temporary object, transaction đang chờ, job đã đăng ký hoặc credential tạm. Một process con có thể tiếp tục chạy nếu nó không bị ràng buộc đúng với vòng đời process cha. Một request có thể đã commit tại database nhưng response chưa được gửi trước khi process crash.

Vì vậy, kiểm thử crash recovery cần xác minh hai mặt:

1. **Tài nguyên và trạng thái tồn dư:** thứ gì còn tồn tại, ai sở hữu, có còn hợp lệ không và được giải phóng hoặc tiếp quản như thế nào?
2. **Dữ liệu và nghiệp vụ:** thao tác nào đã commit, thao tác nào chưa hoàn tất, thao tác nào có kết quả chưa rõ và cách retry/reconcile có tránh mất hoặc lặp side effect không?

Chỉ thấy process mới chạy lên không chứng minh hệ thống đã sạch. Một stale lease có thể chặn worker mới; một process con mồ côi có thể tiếp tục ghi; một queue message có thể được giao lại; một file tạm có thể bị hiểu nhầm là kết quả hoàn chỉnh. Cần kiểm tra các trạng thái này bằng bằng chứng độc lập.

## 2. Phân loại tài nguyên và trạng thái có thể tồn dư

### 2.1 Tài nguyên cục bộ gắn với process

Các tài nguyên thường được hệ điều hành thu hồi khi process thực sự kết thúc:

- Memory của process và thread stack.
- File descriptor, socket descriptor và handle do process sở hữu.
- Thread của process.
- Một số lock cục bộ trong memory.
- Timer và callback chỉ tồn tại trong runtime của process.

Không nên suy rộng rằng mọi tài nguyên “cục bộ” đều tự biến mất. Một child process được tạo tách rời có thể vẫn chạy. Một file trên filesystem, Unix socket path, shared memory segment, named mutex hoặc temporary directory có thể tồn tại sau khi process dừng. Một socket phía peer có thể còn trạng thái half-open hoặc giữ connection state cho tới khi timeout.

### 2.2 Tài nguyên bên ngoài process

Các tài nguyên này thường có vòng đời độc lập và cần giao thức cleanup/expiry:

| Tài nguyên | Trạng thái có thể tồn dư | Cách đối chiếu |
| --- | --- | --- |
| Child process/worker | Process con còn chạy sau khi parent crash | PID, parent PID, process group, job ID, heartbeat và owner token. |
| TCP/socket connection | Peer còn giữ connection hoặc request đang xử lý | Connection state, idle timeout, pool metrics, request correlation ID. |
| Temporary file/object | File upload dở, artifact chưa publish hoặc object không còn tham chiếu | Run ID, object metadata, checksum, manifest và retention policy. |
| Database transaction | Transaction mở, prepared transaction hoặc commit outcome chưa rõ | Transaction/session ID, lock view, commit log và query trạng thái. |
| Database/advisory lock | Lock giữ bởi session còn sống hoặc lease chưa hết | Lock owner, session ID, timeout và fencing generation. |
| Distributed lease | Lease cũ chưa hết hạn hoặc owner không còn heartbeat | Lease key, expiry, owner ID, fencing token. |
| Queue/message | Message chưa ack hoặc được giao lại | Message ID, delivery count, ack state, visibility timeout và consumer offset. |
| Scheduler/job | Job đã đăng ký nhưng worker sở hữu đã chết | Job ID, lease, heartbeat, checkpoint và execution history. |
| Cloud resource | VM, volume, IP, snapshot hoặc task bị bỏ lại | Resource tag, creator/run ID, state và inventory. |
| Cache/session | Key, lock hoặc state tạm còn tồn tại | Namespace, TTL, version, owner và nguồn dữ liệu có thẩm quyền. |
| Temporary credential | Token/certificate còn hiệu lực sau khi worker dừng | Issuer, scope, expiry, revocation state và audit log. |

### 2.3 Dữ liệu tồn dư không đồng nghĩa dữ liệu hỏng

Một file tạm còn lại có thể là artifact hợp lệ đang chờ publish; một message chưa ack có thể được redeliver đúng theo semantics at-least-once; một lease chưa hết hạn có thể vẫn được bảo vệ bởi TTL. Không xóa mọi thứ chỉ vì chúng còn tồn tại sau crash.

Phải xác định trạng thái mong đợi theo từng loại tài nguyên:

- Còn tồn tại và vẫn hợp lệ.
- Còn tồn tại nhưng cần owner mới tiếp quản.
- Cần hết hạn hoặc được giải phóng.
- Cần giữ lại để retry/replay.
- Cần cách ly để điều tra vì trạng thái chưa rõ.
- Cần xóa sau khi đã xác minh không còn tham chiếu.

## 3. Ownership và định danh tài nguyên

Để nhận biết tài nguyên mồ côi, mỗi tài nguyên tạm hoặc tài nguyên được tạo bởi một lần xử lý nên có định danh và ownership rõ.

Thông tin hữu ích gồm:

- Service, process, worker hoặc job ID.
- Instance ID, host/pod ID và process start time.
- Run ID hoặc correlation ID của thao tác tạo tài nguyên.
- Resource type và resource key.
- Owner generation/epoch hoặc fencing token.
- Created time, last heartbeat và expiry time.
- Trạng thái: allocated, active, completing, released, expired hoặc unknown.

Không chỉ dùng PID làm owner lâu dài. PID có thể được tái sử dụng sau khi process kết thúc. Kết hợp PID với host/instance ID, process start time và một generation duy nhất. Với distributed lease, dùng owner token ngẫu nhiên hoặc epoch tăng đơn điệu do hệ thống có thẩm quyền cấp.

### 3.1 Resource registry hoặc inventory

Một hệ thống có nhiều loại resource tạm có thể duy trì registry ghi nhận việc cấp phát và giải phóng. Registry có thể là bảng database, API quản lý resource hoặc inventory từ nền tảng.

Ví dụ một bản ghi theo dõi:

```json
{
  "resourceId": "worker-temp-8f31",
  "resourceType": "temporary-object-prefix",
  "ownerId": "worker-42",
  "instanceId": "pod-a17",
  "runId": "recovery-test-2026-12-10-03",
  "generation": 18,
  "createdAt": "2026-12-10T03:10:00Z",
  "expiresAt": "2026-12-10T03:40:00Z",
  "state": "active"
}
```

Đây là ví dụ cấu trúc minh họa. Registry cần có quyền truy cập phù hợp, cập nhật trạng thái nguyên tử ở những bước quan trọng và không trở thành một dependency đơn lẻ khiến toàn bộ cleanup bị chặn.

### 3.2 Ownership phải được kiểm tra tại nơi nhận thao tác

Một worker cũ có thể tiếp tục chạy sau network partition và không biết lease đã được cấp cho worker mới. Chỉ ghi owner mới vào registry không ngăn worker cũ ghi dữ liệu. Hệ thống nhận thao tác cần kiểm tra fencing token hoặc generation để từ chối owner cũ.

Ví dụ:

1. Worker A giữ lease generation 17.
2. A mất kết nối và lease hết hạn.
3. Worker B nhận lease generation 18.
4. A hoạt động trở lại và gửi write với generation 17.
5. Database hoặc resource server từ chối write của A vì generation 17 đã cũ.

Nếu không có fencing ở nơi thực thi write, hai worker có thể cùng tin rằng mình là owner hợp lệ.

## 4. Kiểm tra child process và worker mồ côi

### 4.1 Parent crash không luôn kết thúc child

Một ứng dụng có thể khởi chạy subprocess, helper process hoặc worker riêng. Nếu child được tạo với process group/session độc lập hoặc không có cơ chế giám sát phù hợp, child có thể sống tiếp sau khi parent crash.

Các rủi ro:

- Child tiếp tục xử lý message hoặc job sau khi worker mới đã nhận cùng công việc.
- Hai process cùng ghi một file hoặc database record.
- Child giữ socket, port hoặc file lock khiến instance mới không khởi động được.
- Child dùng credential cũ và tiếp tục truy cập dependency.
- Child không còn được giám sát nên memory/CPU tăng dần.

### 4.2 Bằng chứng cần thu thập

Đối chiếu:

- Process tree, parent PID, process group và session.
- Process start time để tránh nhầm PID được tái sử dụng.
- Command line/executable và working directory theo chính sách bảo mật.
- Cgroup/container/job object membership.
- CPU, memory, open file descriptor và socket của process.
- Heartbeat, lease owner, job ID và worker generation.
- Log cuối cùng trước crash và hoạt động sau khi parent đã dừng.

Trên Linux, có thể dùng các công cụ quan sát phù hợp với quyền được cấp:

```bash
ps -eo pid,ppid,pgid,sid,stat,etime,cmd
pstree -ap <PID>
pgrep -af '<worker-pattern>'
lsof -p <PID>
```

Các lệnh chỉ để kiểm tra trong môi trường được phép. Tránh dựa vào tên process đơn thuần nếu nhiều test run hoặc service có cùng executable. Kết hợp PID, start time, cgroup và run ID.

### 4.3 Cleanup và supervisor

Supervisor/orchestrator cần biết process nào thuộc workload nào và có thể dừng cả process group khi job bị hủy. Child process nên có timeout, signal handling và cơ chế báo trạng thái. Khi parent chết bất thường, supervisor cần xác định child có được tiếp tục hay phải dừng.

Nếu child được phép sống độc lập, ownership của công việc phải được chuyển giao rõ. Không để child tiếp tục ghi chỉ vì nó chưa nhận được tín hiệu dừng.

## 5. Đối chiếu socket, connection và file descriptor

### 5.1 Phân biệt handle được thu hồi với trạng thái phía peer

Khi process chết, file descriptor của process thường được hệ điều hành đóng. Tuy nhiên, server peer có thể chưa nhận biết ngay client đã chết; TCP keepalive, FIN/RST, retransmission và timeout ảnh hưởng tới thời gian phát hiện. Connection pool ở process mới cũng có thể tái sử dụng connection stale nếu validation không đúng.

Kiểm tra:

- Socket state tại client và server.
- Connection pool active/idle/pending và validation failure.
- Số file descriptor trước/sau crash và sau recovery.
- TIME_WAIT, CLOSE_WAIT hoặc connection state bất thường theo ngữ cảnh.
- Request đang in-flight và kết quả commit ở server.
- Reconnect burst khi nhiều instance cùng khởi động.

Không kết luận rằng connection reset đồng nghĩa transaction rollback. Nếu server đã commit trước khi response bị mất, client cần tra cứu kết quả bằng transaction ID/idempotency key.

### 5.2 Port và file descriptor tồn dư

Một process mới có thể không bind được port nếu process cũ hoặc process con vẫn giữ socket. Trạng thái TIME_WAIT là một phần bình thường của TCP và không tự động chứng minh có process mồ côi. Cần xác định socket đang được process nào giữ và chính sách reuse/timeout của nền tảng.

File descriptor tăng dần sau nhiều lần restart có thể chỉ ra leak ở process sống lâu hoặc cleanup không đầy đủ. So sánh baseline, số descriptor theo loại và trend qua nhiều chu kỳ, không chỉ chụp một thời điểm.

## 6. Đối chiếu lock, lease và ownership phân tán

### 6.1 Database lock và transaction tồn dư

Khi client mất kết nối hoặc process crash, database thường rollback transaction chưa commit khi session thực sự bị đóng. Tuy nhiên, việc phát hiện session mất kết nối có thể trễ; prepared transaction hoặc transaction được điều phối hai pha có thể tồn tại độc lập và cần xử lý theo quy trình riêng.

Các kiểm tra:

- Session/transaction ID và trạng thái active/idle-in-transaction.
- Lock owner, lock wait và blocker chain.
- Transaction age và thời gian từ lần hoạt động cuối.
- Prepared transaction hoặc distributed transaction chưa hoàn tất.
- Commit record/LSN và kết quả truy vấn trạng thái nghiệp vụ.
- Connection pool có tiếp tục giữ hoặc tái sử dụng connection không hợp lệ không.

Không tự động terminate session chỉ vì nó lâu. Một transaction dài có thể là thao tác hợp lệ. Cần đối chiếu owner, deadline, business operation và chính sách hủy.

### 6.2 Distributed lock không tự biến mất khi process chết

Lock trong Redis, database advisory lock, coordination service hoặc lease table có thể tồn tại sau khi process chết nếu lock không gắn với session đã đóng hoặc không có TTL. Một lock không có expiry có thể chặn công việc vô thời hạn.

Các cơ chế bảo vệ:

- Lease có TTL và heartbeat.
- Owner token duy nhất để chỉ owner hợp lệ mới được release.
- Fencing token/epoch tăng đơn điệu để chặn owner cũ.
- Deadline xử lý và recovery policy khi lease hết hạn.
- Quan sát lock age, owner heartbeat và số lần takeover.

Không release lock chỉ bằng key nếu key có thể đã được cấp cho owner mới. Ví dụ, owner A hết lease, owner B nhận cùng key; nếu A hoạt động lại và xóa key, A có thể vô tình xóa lock của B. Dùng compare-and-delete với owner token hoặc thao tác tương đương nguyên tử.

### 6.3 Lease expiry và clock

Lease cần một khái niệm thời gian nhất quán. Nếu owner và coordinator có clock skew, owner có thể nghĩ lease còn hiệu lực trong khi coordinator đã cấp lease mới. TTL phía server hoặc monotonic time trong clock domain phù hợp có thể giảm rủi ro, nhưng fencing tại resource server vẫn là lớp bảo vệ quan trọng.

Không dùng timestamp do client tự khai báo làm bằng chứng duy nhất về lease ownership. Dùng expiry do hệ thống quản lý và generation/token có thể kiểm tra.

## 7. Temporary file, object và dữ liệu dở dang

### 7.1 File tạm và atomic publish

Một tiến trình có thể ghi file theo nhiều bước: tạo file tạm, ghi nội dung, flush/fsync theo yêu cầu durability, kiểm tra checksum rồi rename/publish. Crash ở giữa có thể để lại file chưa hoàn chỉnh.

Mẫu xử lý an toàn thường gồm:

1. Ghi vào tên tạm có run ID hoặc transaction ID.
2. Hoàn tất nội dung và xác minh kích thước/checksum.
3. Đảm bảo durability theo semantics của filesystem/storage.
4. Publish bằng thao tác atomic phù hợp trên cùng filesystem hoặc dùng manifest/version pointer.
5. Ghi trạng thái hoàn tất trong registry/database.
6. Dọn file tạm sau khi đã xác minh không còn owner hoặc consumer tham chiếu.

Atomic rename không đồng nghĩa mọi thao tác đều durable trước mất điện; semantics phụ thuộc filesystem và cách flush. Với object storage, copy/delete hoặc update manifest có thể không atomic như rename cục bộ.

### 7.2 Multipart upload và object tạm

Multipart upload bị bỏ dở có thể giữ storage và metadata. Temporary object có thể đã upload nhưng chưa được tham chiếu từ database. Cần đối chiếu upload ID, object version, manifest, checksum và transaction ID. Chỉ abort/xóa khi chắc chắn không còn tiến trình hợp lệ tiếp tục upload hoặc workflow cần object đó.

### 7.3 Temporary directory và cleanup

Mỗi test run hoặc job nên có thư mục riêng, có owner tag và thời gian hết hạn. Cleanup có thể chạy khi khởi động lại hoặc qua janitor job, nhưng cần:

- Chỉ xử lý resource có namespace/owner rõ.
- Bỏ qua resource có lease/heartbeat còn hợp lệ.
- Kiểm tra generation để tránh xóa tài nguyên đã được owner mới nhận.
- Ghi log/metric số resource phát hiện, giữ lại, xóa và lỗi cleanup.
- Có dry-run hoặc cơ chế review với tài nguyên có tác động lớn.

Không xóa theo wildcard rộng trên thư mục dùng chung khi chưa kiểm tra ownership.

## 8. Dữ liệu nghiệp vụ chưa hoàn tất sau crash

### 8.1 Phân loại transaction outcome

Sau crash, mỗi thao tác nên được phân loại:

- **Not started:** chưa nhận hoặc chưa bắt đầu xử lý.
- **In progress:** đang xử lý và chưa có kết quả durable.
- **Committed:** kết quả đã được ghi bền vững.
- **Acknowledged:** kết quả đã được xác nhận theo hợp đồng với caller/broker.
- **Unknown:** không thể xác định commit/ack đã xảy ra hay chưa.
- **Compensated:** side effect đã được bù trừ theo nghiệp vụ.

Unknown là trạng thái quan trọng. Nếu process crash sau database commit nhưng trước response, caller có thể retry. Không thể suy ra transaction chưa commit chỉ từ timeout phía caller.

### 8.2 Transaction ID và idempotency

Mỗi thao tác có side effect nên có ID ổn định qua retry. Khi worker mới tiếp quản:

1. Tra transaction/idempotency record.
2. Nếu đã committed, trả lại kết quả đã lưu hoặc hoàn tất bước ack còn thiếu.
3. Nếu chưa bắt đầu, xử lý mới.
4. Nếu đang ở trạng thái unknown, truy vấn nguồn có thẩm quyền hoặc reconciliation.
5. Chỉ retry side effect sau khi đã xác định semantics và khả năng deduplicate.

Đối với payment hoặc thao tác bên ngoài, cần tra provider reference trước khi gửi lại lệnh tạo side effect. Một idempotency key chỉ hiệu quả nếu provider hoặc consumer thực sự thực thi semantics đó.

### 8.3 Outbox/inbox và message redelivery

Nếu worker commit dữ liệu rồi crash trước khi ack message, broker có thể redeliver. Inbox/deduplication table giúp phát hiện message đã xử lý; outbox giúp event được phát lại sau khi transaction nghiệp vụ commit.

Đối chiếu:

- Message ID, delivery count và acknowledgment state.
- Consumer offset/checkpoint.
- Inbox record và transaction commit.
- Outbox event và trạng thái publish.
- Dead-letter queue và retry schedule.
- Business side effect đã xảy ra bao nhiêu lần.

Queue có thể giao message nhiều lần theo semantics at-least-once. Điều cần bảo đảm là side effect nghiệp vụ không bị lặp ngoài hợp đồng.

## 9. Kiểm tra tài nguyên sau restart

Sau khi process mới khởi động, thực hiện đối chiếu trước khi coi service đã ổn định:

1. Xác định process cũ và child process có còn chạy không.
2. Đối chiếu owner/generation của worker, job, lease và lock.
3. Kiểm tra connection pool, socket, file descriptor và port.
4. Kiểm tra temporary file/object và manifest dở dang.
5. Kiểm tra transaction, prepared state, queue message và checkpoint.
6. Đối chiếu transaction ledger với dữ liệu và side effect.
7. Xác minh worker mới chỉ nhận ownership sau fencing/takeover hợp lệ.
8. Theo dõi queue age, lock age, resource count và SLI trong cửa sổ ổn định.
9. Chạy cleanup/reconciliation có giới hạn và lưu kết quả.

Không chỉ đo số lượng tài nguyên tại một thời điểm. Hãy so sánh trước crash, ngay sau restart và sau khi cleanup/recovery hoàn tất. Một orphan resource có thể biến mất sau TTL nhưng vẫn gây lỗi trong cửa sổ ảnh hưởng.

## 10. Thiết kế fault injection theo điểm crash

### 10.1 Xác định các điểm dừng

Với một workflow, lập sơ đồ các bước và tiêm crash tại các ranh giới quan trọng:

```text
Nhận request/message
       |
       v
Tạo resource / lấy lease
       |
       v
Đọc và xử lý dữ liệu
       |
       v
Ghi database / external side effect
       |
       v
Commit / publish
       |
       v
Ack / trả response
       |
       v
Release resource / cleanup
```

Crash có thể xảy ra trước hoặc sau từng bước. Với mỗi điểm, xác định trạng thái durable nào đã thay đổi, tài nguyên nào được giữ, worker nào có thể tiếp quản và phép đối chiếu nào chứng minh kết quả.

### 10.2 Ma trận kịch bản

| Điểm crash | Rủi ro tồn dư | Hành vi mong đợi sau restart |
| --- | --- | --- |
| Sau khi tạo child process | Child mồ côi | Supervisor phát hiện và dừng hoặc chuyển ownership có kiểm soát. |
| Sau khi mở socket | Peer/connection state còn tồn tại | Pool mới loại connection stale và reconnect có giới hạn. |
| Sau khi lấy distributed lock | Lock/lease còn giữ | Lease hết hạn hoặc takeover an toàn; fencing chặn owner cũ. |
| Trong database transaction | Lock/session hoặc outcome chưa rõ | Transaction rollback/commit được xác định; lock được giải phóng theo semantics. |
| Sau commit trước response | Caller không biết kết quả | Tra transaction ID; retry không tạo duplicate. |
| Sau xử lý message trước ack | Message redelivery | Inbox/idempotency ngăn side effect lặp. |
| Trong file/object upload | Artifact dở dang | Manifest/checksum xác định trạng thái; resume hoặc cleanup đúng owner. |
| Sau checkpoint trước khi hoàn tất batch | Checkpoint và dữ liệu không khớp | Resume không bỏ dữ liệu; batch lặp được xử lý idempotent. |
| Trong cleanup | Một phần resource đã xóa | Cleanup có thể chạy lại an toàn và không xóa resource owner mới. |
| Parent chết khi child đang ghi | Hai owner có thể cùng hoạt động | Fencing hoặc supervisor ngăn child cũ ghi ngoài quyền. |

### 10.3 Điều kiện dừng

Đặt trước giới hạn về phạm vi, số process/target, thời lượng và mức tài nguyên. Dừng thử nghiệm khi:

- Có dấu hiệu duplicate hoặc mất dữ liệu nghiệp vụ ngoài phạm vi cho phép.
- Writer/worker cũ và mới cùng có thể ghi.
- Resource count, queue age hoặc lock wait vượt guardrail.
- Cleanup có nguy cơ xóa dữ liệu không thuộc test run.
- Dependency hoặc môi trường ngoài phạm vi bị ảnh hưởng.
- Không thể xác định hoặc gỡ fault an toàn.

Chỉ tiêm lỗi trong môi trường và phạm vi được phép. Lưu cách kích hoạt và gỡ fault, đồng thời xác minh trạng thái sau khi fault đã được loại bỏ.

## 11. Quy trình diễn tập đối chiếu sau crash

### Trước khi thử

1. Chọn một workflow có transaction ID hoặc job ID rõ.
2. Ghi baseline process, child process, socket, file descriptor, lock, lease, queue và temporary resource.
3. Tạo transaction ledger độc lập với target được thử nghiệm.
4. Ghi owner ID, generation, heartbeat và expiry cho resource liên quan.
5. Xác định các điểm crash và expected state cho từng điểm.
6. Đặt guardrail, thời lượng, số mục tiêu và điều kiện dừng.

### Trong khi thử

1. Bắt đầu workload đại diện và ghi request/job/message ID.
2. Kích hoạt crash tại một điểm đã chọn.
3. Ghi timestamp, process state, transaction state và resource inventory.
4. Khởi động recovery process theo runbook.
5. Kiểm tra ownership, fencing, lease takeover và cleanup.
6. Theo dõi retry, redelivery, queue, connection và temporary resource.
7. Thu log/metric/trace trước khi retention hoặc cleanup làm mất bằng chứng.

### Sau khi thử

1. Đối chiếu process/child process và tài nguyên còn tồn dư.
2. Phân loại resource hợp lệ, orphan, expired, pending cleanup hoặc unknown.
3. Đối chiếu transaction ledger với database, broker, object và external side effect.
4. Kiểm tra duplicate, missing, partial và unknown operation.
5. Chạy cleanup/reconciliation có giới hạn và kiểm tra idempotency.
6. Xác minh worker cũ không còn ghi và worker mới sở hữu đúng generation.
7. Theo dõi tới khi lock, queue, resource count và SLI trở về baseline/guardrail.
8. Lưu kết quả, thời gian phục hồi và action item.

## 12. Metric và bằng chứng cần theo dõi

| Nhóm | Metric/bằng chứng | Ý nghĩa |
| --- | --- | --- |
| Process | Process count, parent/child relation, start time, restart count | Có process mồ côi hoặc process cũ còn hoạt động không? |
| Resource | Open FD, socket state, port, temp file/object count | Tài nguyên có được giải phóng hoặc quản lý đúng không? |
| Lock/lease | Lock age, owner ID, heartbeat, expiry, generation | Có stale owner hoặc lease bị giữ quá lâu không? |
| Database | Active transaction, lock wait, prepared transaction, commit position | Transaction nào đã commit hoặc còn chưa rõ? |
| Queue/worker | In-flight, redelivery, ack, offset, checkpoint, DLQ | Công việc có bị mất hoặc xử lý lặp không? |
| Data correctness | Missing/duplicate/state mismatch, checksum, business invariant | Kết quả nghiệp vụ sau restart có đúng không? |
| Cleanup | Discovered/deleted/retained resource, cleanup failure, orphan age | Cleanup có đúng owner và có thể chạy lại không? |
| Recovery | Time to worker takeover, queue drain, service recovery | Hệ thống trở lại ổn định trong bao lâu? |
| Service level | Error rate, p95/p99, availability, business success | Người dùng bị ảnh hưởng thế nào? |

Metric nên có nhãn theo service, instance, resource type và test run khi phù hợp. Tránh đưa raw user ID, secret hoặc key có cardinality cao vào metric label. Log/trace có thể giữ ID chi tiết theo chính sách truy cập và retention.

## 13. Ví dụ: worker crash sau khi giữ lease và ghi dữ liệu

Giả sử một worker xử lý job tổng hợp trạng thái đơn hàng:

1. Worker A nhận job `J-901` và lấy lease generation 17.
2. A đọc batch đơn hàng và cập nhật một số record.
3. A crash trước khi ghi checkpoint cuối batch và trước khi release lease.
4. Lease còn hiệu lực thêm 30 giây.
5. Worker B nhận job sau khi lease hết hạn và được cấp generation 18.

Các rủi ro cần kiểm tra:

- A có child process hoặc thread ngoài process group tiếp tục chạy không?
- A có thể hoạt động lại và ghi với generation 17 không?
- Các record đã commit trước crash có bị cập nhật lần nữa không?
- Checkpoint có phản ánh đúng các batch đã commit không?
- B có thể resume từ checkpoint mà không bỏ sót record không?
- Job có side effect ngoài database như publish event hoặc cập nhật search index không?

Thiết kế an toàn có thể dùng:

- Lease TTL và heartbeat để phát hiện owner mất hoạt động.
- Fencing token generation 18 được kiểm tra tại nơi ghi.
- Transactional checkpoint hoặc batch ID duy nhất.
- Idempotent update theo job ID và entity version.
- Outbox để phát event sau commit.
- Reconciliation kiểm tra số record, trạng thái và event sau recovery.

Trong diễn tập, cố ý dừng A sau khi commit một batch nhưng trước checkpoint. Sau khi B tiếp quản, kiểm tra batch có thể chạy lại an toàn, event không bị phát trùng và A không thể ghi khi được khởi động lại với token cũ. Chỉ khi các bất biến này đạt mới kết luận recovery đúng.

## 14. Ví dụ: file tạm và publish artifact bị gián đoạn

Một service tạo báo cáo lớn bằng cách ghi file tạm rồi publish file hoàn chỉnh. Nếu process crash giữa lúc ghi, filesystem có thể còn file một phần. Một process mới nếu chỉ kiểm tra file tồn tại có thể publish nhầm artifact chưa hoàn chỉnh.

Một cách thiết kế:

1. Tạo path tạm có run ID duy nhất.
2. Ghi dữ liệu và tính checksum.
3. Flush theo durability requirement.
4. Xác minh kích thước và checksum.
5. Publish manifest/version pointer đánh dấu artifact hoàn tất.
6. Consumer chỉ đọc artifact có manifest trạng thái complete.
7. Janitor chỉ xóa file tạm đã hết lease và không được tham chiếu.

Test crash tại bước 2, 3, 4 và 5. Sau restart, xác minh consumer không đọc file partial; process mới có thể resume hoặc tạo artifact mới; cleanup không xóa artifact đã publish; resource count trở về baseline sau retention window.

## 15. Những lỗi thường gặp khi đối chiếu sau crash

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Giả định OS thu hồi mọi thứ | Bỏ sót child process, file, distributed lock và cloud resource. | Phân loại theo ownership và failure domain. |
| Dùng PID làm owner duy nhất | PID có thể được tái sử dụng; nhận nhầm process. | Kết hợp host, start time, instance ID và generation. |
| Xóa lock theo key mà không kiểm tra owner | Owner cũ có thể xóa lock của owner mới. | Compare-and-delete bằng owner token hoặc thao tác nguyên tử. |
| Dùng TTL mà không có fencing | Worker cũ vẫn ghi sau khi lease hết hạn. | Kiểm tra fencing token tại resource server/database. |
| Xem timeout là transaction thất bại | Retry tạo duplicate sau khi commit đã xảy ra. | Tra transaction ID và phân loại unknown outcome. |
| Ack trước khi dữ liệu bền vững | Crash làm mất message và nghiệp vụ. | Commit trước ack theo semantics đã chọn. |
| Cleanup theo wildcard rộng | Xóa nhầm resource đang được owner khác sử dụng. | Namespace, owner tag, generation và dry-run. |
| Chỉ kiểm tra ngay sau restart | Bỏ qua resource hết TTL muộn hoặc backlog chưa drain. | Theo dõi qua toàn bộ recovery/stability window. |
| Chỉ đếm file hoặc row | Không phát hiện nội dung partial hoặc trạng thái nghiệp vụ sai. | Checksum, version, transaction ledger và invariant. |
| Không lưu baseline trước crash | Không biết resource nào mới tồn dư. | Snapshot inventory trước, ngay sau và sau cleanup. |

## 16. Checklist trước khi chấp nhận kết quả

- [ ] Tài nguyên cục bộ và tài nguyên bên ngoài process được phân loại riêng.
- [ ] Process/child process có owner, process start time và run ID.
- [ ] Socket, connection pool, file descriptor và port được đối chiếu.
- [ ] Database transaction, lock và prepared state có kết quả rõ.
- [ ] Distributed lease có TTL, owner token và fencing generation.
- [ ] Temporary file/object có manifest, checksum, owner và expiry.
- [ ] Message, acknowledgment, offset và checkpoint được đối chiếu.
- [ ] Transaction có ID/idempotency key và trạng thái confirmed/unknown rõ.
- [ ] Cleanup không xóa tài nguyên của owner mới và có thể chạy lại an toàn.
- [ ] Worker cũ không thể tiếp tục ghi sau takeover.
- [ ] Missing, duplicate, partial và unknown operation được kiểm tra bằng ledger.
- [ ] Resource count, queue age, lock age và SLI được theo dõi tới khi ổn định.
- [ ] Có bằng chứng trước crash, ngay sau restart và sau cleanup/reconciliation.
- [ ] Điều kiện dừng, cách gỡ fault và giới hạn môi trường được ghi lại.

## Kết luận

Crash có thể kết thúc process nhưng không nhất thiết kết thúc vòng đời của child process, distributed lock, lease, queue item, temporary object hoặc transaction đã được gửi tới hệ thống khác. Cần đối chiếu tài nguyên theo owner/generation, dùng fencing để ngăn worker cũ ghi, phân loại transaction đã commit và chưa rõ kết quả, đồng thời làm cleanup có thể chạy lại an toàn. Một bài reliability test đạt yêu cầu phải chứng minh cả tài nguyên tồn dư được xử lý đúng lẫn dữ liệu nghiệp vụ không bị mất, lặp hoặc để ở trạng thái không thể giải thích sau restart.
