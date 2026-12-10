# Khóa không được giải phóng khi tiến trình chết

Khóa (lock) bảo vệ tài nguyên dùng chung bằng cách giới hạn số tiến trình được phép thực hiện một thao tác tại cùng thời điểm. Nhưng tiến trình giữ khóa có thể chết, bị kill, mất kết nối hoặc bị treo trước khi gọi lệnh release. Nếu khóa vẫn tồn tại ở hệ thống quản lý khóa, các tiến trình khác có thể phải chờ đến hết timeout hoặc bị chặn vô thời hạn. Nếu hệ thống tự giải phóng khóa quá sớm, tiến trình cũ có thể tiếp tục chạy và cùng thao tác với chủ sở hữu mới.

Vì vậy, kiểm thử khóa không chỉ xác minh rằng tiến trình bình thường có thể acquire/release. Cần chứng minh khóa được thu hồi sau crash trong giới hạn đã định, chủ sở hữu cũ không thể tiếp tục ghi sau khi quyền đã hết hạn, và hệ thống vẫn bảo toàn dữ liệu khi failover hoặc network partition.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, trong phạm vi kiểm thử độ tin cậy, đồng thời và tranh chấp. Nội dung tập trung vào khóa bị bỏ lại khi tiến trình chết, lease, heartbeat, fencing token, phục hồi và bằng chứng SLI/SLO.

## 1. Điều gì xảy ra khi tiến trình giữ khóa chết

Một luồng thông thường có dạng:

1. Tiến trình A yêu cầu khóa cho tài nguyên R.
2. Lock manager xác nhận A là owner.
3. A thực hiện thao tác trên R.
4. A giải phóng khóa.
5. Tiến trình B có thể acquire và tiếp tục.

Nếu A chết giữa bước 2 và bước 4, khóa có thể còn tồn tại. B không thể biết A đã chết hay chỉ đang chậm, mất mạng hoặc tạm dừng. Trong hệ thống phân tán, không có cách tổng quát để phân biệt chắc chắn process crash với một process vẫn sống nhưng không thể liên lạc. Vì vậy, cơ chế khóa cần có quy tắc hết hạn hoặc thu hồi quyền có thể kiểm chứng.

Các kết quả có thể xảy ra:

- **Lock leak:** khóa không được release và không có expiry hữu hiệu; tài nguyên bị chặn lâu dài.
- **Orphaned lock:** lock record vẫn tồn tại nhưng owner không còn hoạt động.
- **Long-held lock:** tiến trình còn sống nhưng giữ khóa lâu hơn dự kiến do deadlock, I/O hoặc dependency chậm.
- **Premature expiry:** lease hết hạn trong khi owner cũ vẫn đang thực hiện thao tác.
- **Split ownership:** owner cũ và owner mới cùng tin rằng mình có quyền thao tác.
- **Stale write:** owner cũ tiếp tục ghi sau khi lease hết hạn và dữ liệu mới đã được owner khác cập nhật.

Lock leak chủ yếu gây vấn đề về liveness (hệ thống không tiến triển). Split ownership và stale write đe dọa safety (dữ liệu sai hoặc thao tác trùng). Thiết kế tốt phải đáp ứng cả hai.

## 2. Phân biệt các loại khóa và hành vi khi process chết

Không phải mọi loại khóa đều có cùng vòng đời. Trước khi thiết kế test, cần xác định lock nằm ở đâu và hệ thống nào chịu trách nhiệm thu hồi.

| Loại khóa | Owner/authority | Khi process chết | Rủi ro cần kiểm tra |
|---|---|---|---|
| OS file lock | Kernel trên host | Thường được kernel giải phóng khi file descriptor/process đóng | Process còn sống ở host khác, file lock qua network filesystem và hành vi crash của filesystem |
| Database transaction lock | Database session/transaction | Thường được nhả khi connection/transaction kết thúc hoặc bị timeout | Connection bị treo, transaction idle lâu, session leak |
| Database advisory lock | Database session hoặc transaction tùy loại | Phụ thuộc session/transaction semantics; connection còn sống có thể giữ lock | Pool tái sử dụng connection và lock còn gắn với session |
| Distributed lock record | Redis, coordination service hoặc database | Có thể tồn tại đến khi explicit release hoặc TTL hết | Lock leak, expiry và owner cũ tiếp tục chạy |
| Lease/ephemeral node | Coordination service cấp quyền có thời hạn hoặc gắn với session | Hết hạn khi session/lease được xác định là mất | Detection delay, renewal failure và failover |
| In-process mutex | Bộ nhớ của một process | Biến mất khi process kết thúc | Không bảo vệ tài nguyên dùng chung giữa nhiều process |

Không suy luận hành vi từ tên thư viện. Đọc semantics của implementation đang dùng: khóa có gắn với connection/session không, TTL có tự gia hạn không, lease hết hạn dựa trên đồng hồ nào, và thao tác ghi có kiểm tra quyền sở hữu hay không.

## 3. Lock leak khác với deadlock và lock contention

Ba hiện tượng có thể cùng biểu hiện là request chờ khóa, nhưng cách điều tra khác nhau:

- **Lock leak:** owner đã chết hoặc không còn khả năng release, nhưng record/lease vẫn chặn người khác.
- **Deadlock:** hai hay nhiều tiến trình giữ một tập khóa và chờ khóa do nhau giữ, tạo chu trình chờ.
- **Contention:** nhiều tiến trình tranh cùng khóa; owner vẫn hợp lệ và cuối cùng có thể nhả khóa.

| Dấu hiệu | Lock leak | Deadlock | Contention bình thường |
|---|---|---|---|
| Owner process | Có thể không còn tồn tại | Các owner vẫn tồn tại | Owner tồn tại |
| Lock age | Thường tăng bất thường | Tăng đến khi deadlock được phát hiện | Phù hợp thời gian critical section hoặc tải |
| Waiter count | Tăng và không tiến triển | Tăng ở các khóa trong chu trình | Có thể cao nhưng có tiến triển |
| Recovery | Expiry/revoke/reconcile | Phát hiện chu trình và rollback/abort | Scheduler công bằng hoặc giảm tải |
| Bằng chứng | Owner ID, heartbeat/session, lease state | Wait-for graph, stack/transaction state | Wait time, queue depth và throughput |

Không được tự động xóa một lock chỉ vì nó “già”. Một thao tác hợp lệ có thể dài hơn bình thường. Cần xác minh owner, lease/heartbeat, fencing generation và trạng thái tài nguyên trước khi thu hồi.

## 4. Explicit release và vì sao không đủ

Mẫu `try/finally` giúp release trong các đường kết thúc bình thường:

```java
Lock lock = lockClient.lock(resourceKey);
boolean acquired = false;
try {
    acquired = lock.tryLock(waitTime, leaseTime);
    if (!acquired) {
        return Result.lockUnavailable();
    }
    updateResource(resourceKey);
} finally {
    if (acquired) {
        lock.unlock();
    }
}
```

`finally` xử lý exception và return trong luồng còn chạy. Nó không bảo đảm chạy khi process bị kill -9, host mất điện, runtime crash, kernel panic hoặc container bị dừng cứng. Hook shutdown cũng không phải cam kết tuyệt đối; shutdown hook có thể không chạy hoặc không hoàn tất trước deadline.

Vì vậy, hệ thống phân tán cần cơ chế thu hồi độc lập với việc owner có thực thi lệnh unlock hay không. TTL/lease có thể giải quyết lock tồn tại sau crash, nhưng cần thêm bảo vệ để owner cũ không tiếp tục thao tác khi lease đã hết.

## 5. TTL và lease: thu hồi khóa sau khi owner biến mất

**TTL (time to live)** giới hạn thời gian một lock record được giữ. **Lease** biểu diễn quyền sở hữu có thời hạn; owner phải gia hạn để tiếp tục giữ quyền. Nếu gia hạn không thành công trước deadline, owner phải coi quyền đã mất và ngừng thao tác được bảo vệ.

Một lease thường có:

- Resource key: tài nguyên được bảo vệ.
- Owner identity: instance/process/session đang giữ lease.
- Lease duration: thời hạn quyền sở hữu.
- Expiry/deadline: thời điểm quyền hết hạn theo clock của authority.
- Renewal protocol: cách owner gia hạn trước expiry.
- Generation/fencing token: số thứ tự quyền sở hữu để phân biệt owner cũ và mới.

Lease cần được cấp và kiểm tra bởi một authority có semantics rõ ràng. Client không nên tự quyết định rằng lease còn hiệu lực chỉ dựa vào đồng hồ local, vì clock drift, pause dài hoặc network delay có thể làm hai bên hiểu khác nhau về expiry.

TTL cố định không tự động giải quyết correctness. Nếu TTL quá dài, lock leak chặn tài nguyên lâu. Nếu TTL quá ngắn, owner hợp lệ có thể mất lease trong một GC pause hoặc dependency stall. Khi owner cũ tiếp tục sau expiry, một owner mới có thể đã bắt đầu thao tác.

## 6. Heartbeat và gia hạn lease

Heartbeat cho lock manager biết owner còn hoạt động và muốn tiếp tục giữ lease. Gia hạn phải hoàn tất trước khi lease hết hạn, có đủ khoảng đệm cho network jitter và scheduling delay.

Một policy thường có:

- Lease duration đủ dài cho một số lần heartbeat bị trễ.
- Heartbeat interval ngắn hơn lease duration với margin đã đo.
- Renewal timeout nhỏ hơn thời gian còn lại của lease.
- Retry có giới hạn và jitter, không retry vô hạn.
- Owner chuyển sang trạng thái `LOST` khi không thể chứng minh renewal thành công.
- Tác vụ được bảo vệ kiểm tra fencing token hoặc quyền sở hữu tại nơi commit.

Ví dụ, lease duration 30 giây và heartbeat mỗi 8 giây chỉ là giá trị minh họa. Cần chọn theo latency distribution, GC pause, network behavior, scheduler delay và thời gian phát hiện failure. Không nên đặt interval quá sát expiry.

Quan trọng: heartbeat thành công không có nghĩa thao tác nghiệp vụ đã an toàn. Một owner có thể bị pause sau heartbeat, lease hết hạn, owner mới nhận quyền, rồi owner cũ resume. Fencing token tại resource là lớp bảo vệ cuối cùng.

## 7. Fencing token ngăn owner cũ ghi sau khi lease hết hạn

Khi cấp lease mới, lock authority cấp một token tăng đơn điệu (monotonic fencing token). Mọi thao tác ghi vào tài nguyên phải kèm token. Resource chỉ chấp nhận token lớn hơn hoặc bằng generation đã ghi nhận theo protocol; token cũ hơn bị từ chối.

Ví dụ:

1. Process A nhận lease với token 41.
2. A bị pause và không gia hạn được; lease hết hạn.
3. Process B nhận lease mới với token 42.
4. B ghi dữ liệu kèm token 42; resource ghi nhận generation 42.
5. A resume và thử ghi với token 41.
6. Resource từ chối thao tác của A vì token 41 đã cũ.

Nếu chỉ có TTL mà resource không kiểm tra token, bước 6 có thể ghi đè dữ liệu mới. Fencing phải được thực thi tại nơi có thể bảo vệ side effect, ví dụ database update có điều kiện, storage gateway hoặc service sở hữu tài nguyên.

Ví dụ SQL minh họa:

```sql
UPDATE protected_resource
SET value = :new_value,
    fencing_token = :token
WHERE resource_id = :id
  AND fencing_token <= :token;
```

Trong thực tế cần kiểm tra số dòng được cập nhật, transaction isolation và tính duy nhất của token. Không để client tự chọn token. Token phải do authority cấp và không quay lùi khi failover/recovery. Nếu authority có thể khôi phục counter về giá trị thấp hơn, fencing không còn bảo vệ đúng.

## 8. Owner identity, compare-and-delete và unlock an toàn

Không được xóa lock chỉ bằng resource key. Một process cũ có thể gửi unlock muộn sau khi lease hết hạn và B đã nhận khóa. Nếu lệnh unlock không kiểm tra owner, A có thể xóa lock của B.

Mỗi lần acquire cần owner token ngẫu nhiên hoặc operation identity duy nhất. Unlock phải nguyên tử: chỉ xóa nếu owner token hiện tại trùng với token của caller. Với lease có fencing, nên kiểm tra cả generation.

Pseudocode:

```text
acquire(resource):
    owner = random_unique_token()
    lease = lock_authority.try_acquire(resource, owner, duration)
    if lease.granted:
        return Lease(owner, lease.fencing_token, lease.expires_at)
    return NOT_ACQUIRED

release(resource, lease):
    lock_authority.delete_if_owner_matches(
        resource,
        lease.owner,
        lease.fencing_token
    )
```

Compare-and-delete phải chạy nguyên tử ở lock authority. Nếu unlock thất bại do network timeout, caller không được giả định lock đã được xóa hoặc tự xóa bằng một lệnh không có owner condition. Ghi lại kết quả chưa xác định và để lease expiry/reconciliation xử lý.

## 9. Crash giữa các bước và trạng thái không rõ

Process có thể chết ở bất kỳ điểm nào trong lifecycle. Thiết kế và test cần xem xét từng cửa sổ:

| Điểm crash | Trạng thái có thể còn lại | Hành vi cần kiểm chứng |
|---|---|---|
| Trước acquire | Không có lock | Process khác acquire bình thường |
| Sau acquire, trước khi bắt đầu công việc | Lock/lease tồn tại | Lease hết hạn hoặc được release an toàn |
| Trong critical section | Lock tồn tại; dữ liệu có thể đang dở dang | Transaction rollback hoặc operation recovery rõ ràng |
| Sau commit, trước unlock | Side effect đã hoàn tất; lock còn tồn tại | Lease tự thu hồi; retry không tạo side effect trùng |
| Unlock gửi đi nhưng response mất | Không rõ lock đã xóa chưa | Kiểm tra owner/lease state; không xóa nhầm owner mới |
| Sau expiry, owner cũ resume | Owner mới có thể đã nhận lock | Fencing chặn thao tác cũ |
| Lock authority failover | Lock state/counter có thể đổi | Không cấp trùng owner hoặc token quay lùi |

Đặc biệt, “không nhận được response unlock” không đồng nghĩa “unlock thất bại”. Có thể authority đã xử lý nhưng response bị mất. Đây là ambiguous outcome. API và runbook cần hỗ trợ truy vấn trạng thái theo owner token hoặc để lease tự hết hạn, thay vì gửi một lệnh release mù có thể tác động tới owner mới.

## 10. Khôi phục sau crash: không chỉ xóa lock

Thu hồi lock giúp hệ thống tiếp tục, nhưng chưa chắc công việc của owner cũ đã được xử lý đúng. Nếu process chết giữa một chuỗi side effect, cần xác định thao tác đã commit hay chưa.

Các cơ chế bổ trợ:

- **Database transaction:** giữ thay đổi dữ liệu và trạng thái operation trong một transaction khi cùng database.
- **Idempotency key:** retry cùng ý định không tạo side effect thứ hai.
- **Durable operation record:** lưu `PENDING`, `IN_PROGRESS`, `COMPLETED` hoặc `REQUIRES_REVIEW` để recovery biết trạng thái.
- **Transactional outbox/inbox:** liên kết ghi nghiệp vụ với phát/nhận event bền vững.
- **Checkpoint:** ghi tiến độ đủ để tiếp tục hoặc phát lại công việc an toàn.
- **Reconciliation:** đối chiếu tài nguyên và ledger để giải quyết trạng thái không rõ.
- **Compensation:** thực hiện hành động nghiệp vụ bù khi không thể rollback side effect bên ngoài.

Không nên chỉ xóa orphan lock rồi cho một worker khác chạy lại công việc từ đầu. Worker cũ có thể đã hoàn thành side effect trước khi chết; chạy lại không có idempotency có thể tạo giao dịch trùng.

## 11. Phân tích clock, pause và network partition

Lease phụ thuộc vào thời gian và khả năng giao tiếp với authority. Những điều kiện sau cần được kiểm thử:

- Clock drift giữa client và lock manager.
- Long garbage collection pause hoặc process suspension.
- CPU starvation làm heartbeat không được schedule đúng hạn.
- Network partition khiến owner không liên lạc được lock manager nhưng vẫn truy cập resource.
- Latency spike làm renewal response đến sau khi client đã coi lease hết hạn.
- Lock manager failover làm session mất hoặc lease state cần phục hồi.

Một client mất kết nối không nhất thiết đã chết. Nếu hệ thống tự động cấp lock cho B sau khi timeout, A có thể vẫn chạy ở phía mạng còn lại. Do đó, owner phải fail closed khi không chứng minh được lease còn hiệu lực; resource phải enforce fencing để bảo vệ khỏi owner cũ.

Không dựa vào wall-clock local để so sánh trực tiếp expiry giữa nhiều máy. Dùng thời hạn do authority quản lý, monotonic clock cho duration trong process và token/version để xác định quyền ghi.

## 12. Thiết kế reliability test cho lock leak

Giả thuyết có thể kiểm chứng:

> Khi process giữ lock bị kill hoặc mất kết nối, lease được thu hồi trong giới hạn đã định; tiến trình khác có thể tiếp tục; owner cũ không thể thực hiện side effect sau khi mất quyền; trạng thái tài nguyên không bị trùng hoặc hỏng.

Trước test, xác định:

- Lock implementation và authority.
- Resource key và phạm vi khóa.
- Owner identity, lease duration, heartbeat interval và retry policy.
- Fencing token có được resource kiểm tra hay không.
- Side effect nào xảy ra trong critical section.
- Nguồn chuẩn để đối soát kết quả.
- RTO/lock recovery objective và stop condition.

Các bước test:

1. Tạo resource test riêng và ghi trạng thái ban đầu.
2. Process A acquire lock; lưu owner ID, fencing token và lease metadata.
3. Xác minh A đang ở critical section và giữ quyền.
4. Tiêm crash hoặc network partition tại điểm đã chọn.
5. Process B thử acquire; ghi thời gian chờ và thời điểm nhận lease.
6. Xác minh lease cũ đã hết/thu hồi theo policy.
7. Nếu có thể, cho A resume sau khi B đã nhận lock.
8. Xác minh resource từ chối mọi write mang fencing token cũ.
9. Đối soát operation record và side effect để đảm bảo không mất/trùng.
10. Lặp lại với các cửa sổ crash khác nhau và workload đồng thời.

Không chỉ kiểm tra lock record biến mất. Điều cần chứng minh là quyền sở hữu mới được cấp an toàn và owner cũ không còn khả năng làm hỏng tài nguyên.

## 13. Ma trận fault injection

| Kịch bản | Cách tiêm lỗi | Kết quả mong đợi |
|---|---|---|
| Kill ngay sau acquire | Dừng cứng process A sau khi authority cấp lease | Lease hết hạn; B nhận lock trong recovery objective |
| Kill giữa critical section | Dừng A sau một phần thao tác | Transaction rollback hoặc operation record cho phép recovery an toàn |
| Kill sau commit trước release | Dừng A sau commit | B nhận lock sau expiry; retry không lặp side effect |
| Mất response unlock | Cho authority xử lý unlock nhưng drop response | Caller không xóa nhầm owner mới; trạng thái được xác minh |
| Network partition | Chặn A tới lock manager nhưng vẫn cho A truy cập resource | A fail closed; fencing chặn stale write |
| GC/process pause | Tạm dừng A lâu hơn lease duration | A không được tiếp tục ghi với token cũ sau resume |
| Renewal response trễ | Delay response gia hạn | Owner xử lý lease state không chắc chắn an toàn |
| Lock manager failover | Restart/failover authority | Lease không cấp trùng; fencing token không quay lùi |
| Clock skew | Tạo lệch clock trong môi trường test | Quyết định expiry dựa trên authority; không có double ownership |
| Owner cũ unlock muộn | A gửi release sau khi B đã acquire | Compare-and-delete không xóa lease của B |
| Burst contention | Nhiều worker cùng acquire một key | Một owner hợp lệ; wait time và fairness nằm trong giới hạn |

Fault phải được xác minh bằng log/event độc lập. Nếu lệnh kill không tác động đúng PID/container hoặc network rule không tạo partition, test không chứng minh được failure mode.

## 14. Đo thời gian thu hồi và khả năng tiến triển

Định nghĩa rõ các mốc:

- `lock_acquired`: authority xác nhận owner A.
- `owner_failure_injected`: crash/partition/pause bắt đầu.
- `lease_expired_or_revoked`: authority xác nhận quyền A không còn hiệu lực.
- `new_owner_acquired`: B nhận token mới.
- `resource_operation_resumed`: B thực hiện được thao tác hợp lệ.
- `invariants_verified`: dữ liệu được đối soát và không có stale write.

Có thể đo:

\[
T_{reclaim} = t_{lease\_expired\_or\_revoked} - t_{owner\_failure\_injected}
\]

\[
T_{recovery} = t_{resource\_operation\_resumed} - t_{owner\_failure\_injected}
\]

`T_reclaim` đo thời gian thu hồi quyền cũ; `T_recovery` đo thời gian hệ thống có thể tiếp tục thao tác. Hai mốc này khác nhau vì B còn cần acquire, khôi phục operation state và kiểm tra dependency.

Nếu mục tiêu là đo user-visible recovery, đo thêm thời gian hành trình nghiệp vụ đạt SLO. Không dùng thời điểm lock record biến mất làm đại diện cho toàn bộ RTO.

## 15. Metric và SLI/SLO cho lock lifecycle

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Ownership | Active locks, owner count, lock age, lease remaining | Có khóa nào tồn tại quá lâu hoặc nhiều owner cùng lúc không? |
| Renewal | Heartbeat success/failure, renewal latency, missed renewal | Owner có gia hạn đúng hạn không? |
| Contention | Acquire wait time, waiter count, timeout/reject count | Worker phải chờ bao lâu và có tiến triển không? |
| Recovery | Orphan lock count, reclaim duration, time to next owner | Khóa được thu hồi và công việc tiếp tục nhanh đến đâu? |
| Safety | Stale fencing rejection, concurrent owner violation, duplicate side effect | Owner cũ có bị ngăn và dữ liệu có an toàn không? |
| Authority | Failover duration, session expiry, token monotonicity | Lock manager có phục hồi đúng không? |
| Workload | Throughput, success/error rate, p95/p99 operation latency | Lock có làm giảm SLI của hành trình không? |

SLO cần xác định phạm vi và mẫu số. Ví dụ minh họa: 99,9% lease của owner đã crash được thu hồi trong 45 giây; không có hai fencing generation cùng được chấp nhận cho một tài nguyên; p99 acquire wait dưới ngưỡng trong workload được duyệt. Giá trị thực tế phải dựa trên lease duration, failure detection và business deadline.

Không chỉ theo dõi số lượng lock đang tồn tại. Một lock lâu có thể là hợp lệ; cần kết hợp age, owner heartbeat, lease state, waiter count và progress. Tránh đưa raw resource key hoặc owner ID cardinality cao thành metric label; dùng log/event có sampling hoặc aggregate theo loại tài nguyên.

## 16. Ví dụ thực hành: worker xử lý một tác vụ có side effect

Giả sử nhiều worker lấy cùng một job từ queue. Lock theo `job_id` đảm bảo chỉ một worker xử lý tại một thời điểm. Worker A acquire lock và gọi dịch vụ bên ngoài để tạo shipment. Dịch vụ đã tạo shipment nhưng response bị mất; sau đó A chết trước khi cập nhật job thành `COMPLETED` và release lock.

Một thiết kế an toàn cần:

- Lease có thời hạn để lock không chặn job mãi mãi.
- Owner token để release chỉ xóa lock của chính A.
- Fencing token để worker cũ không thể ghi sau khi B nhận quyền.
- Idempotency key ổn định theo job/operation khi gọi dịch vụ shipment.
- Durable operation record lưu trạng thái và provider reference.
- Recovery/reconciliation để B tra cứu shipment đã tạo trước khi retry.

Kịch bản test: kill A sau khi provider tạo shipment nhưng trước khi local commit. Chờ lease hết hạn, cho B acquire và xử lý tiếp. B phải truy vấn theo idempotency key/provider reference, phát hiện shipment đã tồn tại và hoàn tất trạng thái local mà không tạo shipment thứ hai. Sau đó cho A resume nếu có thể; mọi thao tác của A với fencing token cũ phải bị từ chối.

Nếu chỉ xác minh rằng B nhận được lock, test chưa đủ. Phải kiểm tra provider có đúng một shipment, job có trạng thái cuối hợp lệ và không có stale update từ A.

## 17. Điều kiện dừng và an toàn

Lock test có thể ảnh hưởng đến tài nguyên dùng chung. Trước khi chạy, giới hạn resource key, tenant, worker count, thời gian fault và dependency được phép tác động.

Điều kiện dừng có thể gồm:
- Phát hiện hai owner cùng thực hiện side effect không thể đảo ngược.
- Fencing không được enforce ở resource.
- Operation có nguy cơ mất dữ liệu hoặc tạo giao dịch thật ngoài phạm vi test.
- Lock authority mất quorum hoặc có dấu hiệu token quay lùi.
- Waiter/queue vượt ngưỡng an toàn.
- Fault injector tác động nhầm process hoặc môi trường.
- Không thể xác định nguồn chuẩn để reconciliation.

Khi dừng, ngắt fault theo runbook, giữ lock/lease timeline và operation evidence, để owner hợp lệ phục hồi trong phạm vi test, rồi đối soát resource. Không xóa lock record thủ công trong production để “giải phóng” tài nguyên nếu chưa xác minh owner và fencing; thao tác đó có thể tạo hai chủ sở hữu.

## 18. Mẫu kế hoạch kiểm thử lock recovery

```yaml
lock_recovery_experiment:
  experiment_id: worker-lock-owner-crash-01
  resource:
    type: job
    key_scope: isolated_test_job_id
  lock:
    authority: approved_lock_manager
    lease_duration: approved_duration
    heartbeat_interval: approved_interval
    owner_token: unique_per_acquire
    fencing_token: monotonic_from_authority
    release: compare_and_delete
  workload:
    concurrent_workers: approved_count
    operation_id: stable_idempotency_key
  fault:
    type:
      - process_kill_after_acquire
      - pause_owner_past_lease
      - delayed_unlock_response
    fault_id: lock-owner-crash-01
  measurements:
    - lease_reclaim_duration
    - time_to_next_owner
    - acquire_wait_time
    - heartbeat_renewal_failures
    - stale_fencing_rejections
    - duplicate_side_effect_count
    - final_resource_invariant
  acceptance:
    one_valid_owner_at_a_time: true
    old_owner_write_rejected: true
    orphan_reclaimed_within_slo: true
    no_duplicate_or_lost_operation: true
  stop_conditions:
    - concurrent_irreversible_side_effect
    - fencing_not_enforced
    - out_of_scope_resource_impact
```

Các giá trị `approved_*` cần thay bằng cấu hình lock và giới hạn đã được duyệt. Template không phải cấu hình production mặc định.

## 19. PASS, FAIL và INCONCLUSIVE

**PASS** khi:
- Fault được xác minh tại đúng điểm trong lock lifecycle.
- Lease/lock cũ được thu hồi trong recovery objective.
- Owner mới acquire và tiếp tục công việc trong giới hạn.
- Owner cũ không thể ghi hoặc release khóa của owner mới.
- Fencing token tăng đơn điệu và được resource enforce.
- Không mất hoặc tạo trùng side effect; final invariant đạt.
- SLI/SLO, lock reclaim time và RTO liên quan đạt mục tiêu.

**FAIL** khi:
- Lock leak chặn tài nguyên vượt deadline.
- Hai owner cùng được chấp nhận cho một critical section.
- Owner cũ ghi sau khi lease hết hạn hoặc xóa lock của owner mới.
- Fencing token quay lùi hoặc không được kiểm tra.
- Crash/retry gây mất hoặc trùng side effect.
- Hệ thống không phục hồi trong RTO hoặc waiter/queue không tiến triển.

**INCONCLUSIVE** khi:
- Fault injector không tạo đúng crash/partition/pause.
- Không thu được owner/lease/fencing evidence.
- Resource không cung cấp nguồn chuẩn để đối soát.
- Workload không đạt concurrency đã định hoặc telemetry bị mất.
- Test bị dừng vì điều kiện an toàn trước khi xác minh được kết quả.

Không kết luận PASS chỉ vì lock record đã biến mất. Cần chứng minh owner mới có thể tiến triển và owner cũ không còn quyền gây side effect.

## 20. Những sai lầm thường gặp

- **Chỉ dùng `finally` để unlock.** Không chạy khi process bị kill cứng hoặc host mất.
- **Không có TTL/lease.** Orphan lock có thể chặn tài nguyên vô hạn.
- **TTL quá ngắn.** Owner hợp lệ có thể mất lease trong pause hoặc network delay.
- **TTL quá dài.** Thời gian recovery sau crash vượt mục tiêu.
- **Heartbeat thành công được coi là đủ.** Owner có thể pause ngay sau heartbeat và resume sau expiry.
- **Không dùng fencing token.** Owner cũ có thể ghi sau khi owner mới nhận lock.
- **Unlock chỉ theo resource key.** Owner cũ có thể xóa lock của owner mới.
- **Dùng local clock để quyết định expiry.** Clock skew làm hai owner hiểu khác nhau.
- **Xóa lock thủ công theo tuổi.** Có thể thu hồi nhầm lock hợp lệ.
- **Chỉ kiểm tra lock state, không đối soát side effect.** Job có thể đã chạy một phần hoặc hoàn tất trước crash.
- **Coi timeout unlock là unlock thất bại.** Authority có thể đã xử lý nhưng response bị mất.
- **Không test owner cũ resume.** Bỏ qua tình huống nguy hiểm nhất của lease expiry.

Khóa không được giải phóng khi tiến trình chết là failure mode về liveness, nhưng cách khắc phục không thể chỉ là xóa khóa sau một khoảng thời gian. Lease và heartbeat giúp thu hồi quyền; owner token bảo đảm release đúng chủ; fencing token ngăn process cũ tiếp tục ghi; operation record, idempotency và reconciliation bảo vệ side effect khi crash giữa chừng. Reliability test phải kiểm tra cả thời gian thu hồi lẫn invariant cuối cùng, đặc biệt khi owner cũ resume sau khi quyền đã chuyển sang tiến trình mới.
