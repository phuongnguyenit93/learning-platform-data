# Phân biệt timeout kết nối, đọc và chờ tài nguyên

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt timeout khi thiết lập kết nối, timeout khi chờ dữ liệu phản hồi và timeout khi chờ lấy tài nguyên nội bộ.
- Xác định timeout xảy ra ở lớp nào trong đường đi của request: DNS, TCP/TLS, connection pool, queue, database, dependency hoặc client.
- Hiểu ý nghĩa và giới hạn của connect timeout, read/socket timeout, pool acquisition timeout và end-to-end deadline.
- Thiết kế ngân sách thời gian nhất quán giữa caller, service và dependency.
- Phân biệt lỗi chắc chắn chưa gửi request với kết quả không rõ do timeout sau khi provider có thể đã xử lý.
- Xây dựng fault injection và kiểm thử để xác minh từng loại timeout, khả năng giải phóng tài nguyên và hành vi retry an toàn.
- Thu thập metric, log và trace đủ để xác định bottleneck và đánh giá SLI/SLO.

## 1. Vì sao phải phân biệt các loại timeout

Một request đi qua nhiều bước trước khi hoàn tất. Client có thể phải phân giải DNS, mở TCP connection, thương lượng TLS, lấy connection từ pool, gửi request, chờ server xử lý, đọc response và có thể chờ thêm một dependency hoặc queue. Mỗi bước có thể bị chậm vì một nguyên nhân khác nhau.

Nếu tất cả đều được báo thành một lỗi chung như `timeout`, đội vận hành khó xác định nên xử lý DNS/network, connection pool, server, database hay dependency. Cấu hình timeout sai còn có thể làm lỗi nhỏ lan rộng: request giữ thread và connection quá lâu, caller retry, số request in-flight tăng và hệ thống càng quá tải.

Ba nhóm cần phân biệt trong bài này:

- **Connect timeout:** không thiết lập được kết nối tới endpoint trong thời hạn cho phép. Tùy client, thời gian DNS lookup và TLS handshake có thể được đo riêng hoặc nằm trong một phần của quá trình kết nối.
- **Read timeout:** đã có kết nối và request có thể đã được gửi, nhưng client không nhận được dữ liệu tiếp theo trong thời hạn đọc cho phép. Một số API định nghĩa timeout theo khoảng im lặng giữa các lần đọc, không phải tổng thời gian của toàn response.
- **Resource-wait timeout:** request phải chờ một tài nguyên nội bộ hoặc slot xử lý, ví dụ connection từ pool, thread, semaphore permit, queue capacity hoặc worker lease, nhưng không lấy được trong thời hạn.

Ba loại timeout có ý nghĩa khác nhau đối với retry và dữ liệu. Connect failure trước khi request được gửi thường có thể cho biết provider chưa nhận thao tác. Read timeout thường tạo kết quả chưa rõ vì provider có thể đã nhận hoặc commit. Resource-wait timeout có thể xảy ra trước khi request được gửi tới dependency, nhưng cần xác minh vị trí timeout và side effect đã xảy ra trước đó hay chưa.

## 2. Đường đi của request và các điểm có thể timeout

Một request đơn giản có thể đi qua các bước sau:

```text
Caller
  |
  v
DNS lookup
  |
  v
TCP connect
  |
  v
TLS handshake
  |
  v
Acquire connection / permit / worker
  |
  v
Send request
  |
  v
Provider xử lý và truy cập dependency
  |
  v
Read response
  |
  v
Parse / persist kết quả / trả caller
```

Thứ tự thực tế tùy runtime và thư viện. Ví dụ connection pool có thể được lấy trước khi thực hiện request; một số client quản lý DNS, TLS và connection reuse bên trong cùng một API. Khi điều tra, cần xác định chính xác timer nào bắt đầu ở đâu và kết thúc ở đâu.

| Giai đoạn | Timeout thường gặp | Câu hỏi chẩn đoán |
| --- | --- | --- |
| DNS | DNS resolution timeout | Resolver có phản hồi không? Có retry hoặc cache stale không? |
| TCP/TLS | Connect/handshake timeout | Endpoint có reachable không? SYN, handshake hoặc certificate validation bị chậm ở đâu? |
| Connection pool | Pool acquisition timeout | Có connection rảnh không? Connection đang bị giữ lâu hay pool quá nhỏ? |
| Queue/semaphore/thread pool | Resource/queue wait timeout | Công việc đang chờ slot nào? Arrival có vượt completion rate không? |
| Request write | Write timeout | Socket có gửi được dữ liệu không? Peer có đọc không? |
| Response read | Read/socket timeout | Request đã được provider nhận hoặc commit chưa? Response có bị chậm hoặc mất không? |
| End-to-end | Overall deadline | Tổng thời gian từ caller tới kết quả nghiệp vụ có vượt ngân sách không? |

Một lỗi có thể tạo ra nhiều timeout nối tiếp. Ví dụ database chậm làm connection không được trả về pool; request mới timeout khi chờ pool dù database query của chính request đó chưa bắt đầu. Chỉ nhìn exception ở caller có thể dẫn tới chẩn đoán nhầm là database connect timeout.

## 3. Connect timeout: không thiết lập được kết nối

### 3.1 Connect timeout đo điều gì?

Connect timeout giới hạn thời gian client chờ thiết lập kết nối tới endpoint. Với TCP, phần này thường bao gồm việc hoàn tất handshake; với HTTPS, TLS handshake có thể có timeout riêng hoặc được tính chung tùy thư viện. DNS resolution thường có API và timeout riêng, nhưng một số abstraction gộp nó vào quá trình mở kết nối.

Nguyên nhân thường gặp:

- Endpoint hoặc port không reachable.
- Firewall, network policy, route hoặc security group chặn traffic.
- DNS trả chậm hoặc không phân giải được.
- Server không accept kịp vì backlog hoặc tài nguyên cạn.
- Packet loss, retransmission hoặc network congestion.
- TLS handshake chậm do certificate chain, OCSP, key exchange hoặc dependency xác thực.
- Connection pool phải tạo connection mới trong lúc nhiều request cùng khởi động.

Connect timeout thường xảy ra trước khi client gửi application request qua connection đó. Tuy nhiên, không được khẳng định provider chắc chắn chưa nhận thao tác nếu client có retry qua nhiều endpoint, proxy hoặc connection khác mà log chưa thể hiện đầy đủ.

### 3.2 Dấu hiệu quan sát

- Connect latency tăng trong khi thời gian xử lý server không tăng.
- DNS lookup duration hoặc failure tăng.
- TCP SYN retransmission, connection refused hoặc handshake chưa hoàn tất.
- TLS handshake duration cao.
- Số connection mới tăng đột biến, connection reuse giảm.
- Một vùng mạng hoặc một nhóm instance bị ảnh hưởng trong khi vùng khác bình thường.

### 3.3 Kiểm thử connect timeout

Các kịch bản phù hợp:

- Endpoint không reachable hoặc port không lắng nghe.
- Chặn route/network trong phạm vi test.
- DNS resolver chậm hoặc trả lỗi có kiểm soát.
- Thêm latency vào quá trình kết nối nếu công cụ hỗ trợ.
- TLS handshake thất bại hoặc chậm do certificate test.
- Server accept chậm khi connection burst.

Đo thời gian từ lúc bắt đầu connect tới lúc timeout, số lần thử, số socket được tạo, pool state và thời gian phục hồi sau khi network trở lại. Không dùng một response HTTP 500 để thay thế connect failure vì hai trường hợp xảy ra ở các lớp khác nhau.

## 4. Read timeout: đã kết nối nhưng chưa nhận đủ dữ liệu

### 4.1 Read timeout đo điều gì?

Read timeout giới hạn thời gian client chờ dữ liệu được đọc từ connection. Với socket API như `SO_TIMEOUT`, timeout thường áp dụng cho một thao tác đọc: nếu không có dữ liệu trong khoảng đó, thao tác đọc bị timeout. Nó không nhất thiết giới hạn tổng thời gian tải toàn bộ response nếu dữ liệu tiếp tục đến từng phần.

Ví dụ, server gửi một byte mỗi 4 giây và client có read timeout 5 giây. Mỗi lần đọc có thể thành công dù tổng response kéo dài rất lâu. Nếu yêu cầu cần giới hạn toàn bộ request trong 10 giây, phải có overall deadline riêng.

Read timeout có thể xảy ra khi:

- Provider xử lý chậm hoặc bị treo.
- Provider đang chờ database hoặc dependency khác.
- Network truyền response bị nghẽn hoặc mất packet.
- Provider đã commit nhưng response chưa được gửi.
- Stream response bị ngắt giữa chừng.
- Proxy/load balancer có idle timeout khác với client.

### 4.2 Read timeout tạo kết quả không rõ

Đây là khác biệt quan trọng nhất so với connect timeout. Khi client đã gửi request và chờ response, provider có thể:

- Chưa bắt đầu xử lý.
- Đang xử lý nhưng chưa commit.
- Đã commit side effect nhưng chưa gửi response.
- Đã gửi response nhưng response bị mất trên đường truyền.

Caller chỉ thấy timeout và không thể tự suy ra trạng thái nghiệp vụ. Với thao tác ghi như tạo đơn, authorize payment hoặc phát lệnh, retry mù có thể tạo duplicate.

Thiết kế an toàn cần operation ID hoặc idempotency key ổn định, API tra cứu trạng thái và reconciliation cho kết quả unknown. Với thao tác không idempotent, cần xác định rõ contract trước khi retry.

### 4.3 Kiểm thử read timeout

Tiêm delay sau khi server nhận request, sau khi bắt đầu xử lý và sau khi commit nhưng trước response. Các điểm này kiểm tra những trạng thái khác nhau. Thu:

- Request/correlation ID và idempotency key.
- Thời điểm request được nhận, commit và response.
- Client read timeout và overall deadline.
- Provider state và transaction record.
- Số lần retry và side effect thực tế.
- Thời gian reconciliation sau timeout.

Một simulator chỉ delay response mà không lưu state không mô phỏng được timeout sau commit. Cần xác minh simulator có thực hiện đúng điểm tiêm lỗi và semantics mong muốn.

## 5. Resource-wait timeout: chờ tài nguyên không có sẵn

### 5.1 Connection pool acquisition timeout

Service thường tái sử dụng connection tới database, cache hoặc HTTP dependency qua pool. Khi mọi connection đang được sử dụng, request mới phải chờ connection rảnh. Nếu hết thời gian chờ, pool trả acquisition timeout.

Nguyên nhân thường gặp:

- Query hoặc request giữ connection quá lâu.
- Connection leak do không đóng/release trong mọi nhánh lỗi.
- Pool size quá nhỏ so với concurrency và service time.
- Database chậm hoặc lock wait làm connection không được trả về.
- Retry storm làm số request chờ tăng.
- Pool có connection stale hoặc validation chậm.
- Nhiều endpoint/tenant dùng chung pool mà không có bulkhead.

Pool acquisition timeout không đồng nghĩa database không reachable. Có thể database hoàn toàn khỏe nhưng tất cả connection đã bị giữ bởi request khác.

Ví dụ cấu hình HikariCP trong Java:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 24
      connection-timeout: 1500
      validation-timeout: 1000
      max-lifetime: 1800000
```

`connection-timeout` trong HikariCP là thời gian chờ lấy connection từ pool, không phải TCP connect timeout tới database. Nếu không lấy được connection trong thời hạn, caller nhận lỗi từ pool. Việc tăng `maximum-pool-size` cần căn cứ capacity database và workload; tăng pool vô hạn có thể làm database quá tải hơn.

### 5.2 Thread pool, semaphore và executor wait

Một request có thể chờ worker thread hoặc permit trước khi bắt đầu xử lý. Nếu executor queue đầy hoặc semaphore hết permit, hệ thống có thể reject ngay hoặc chờ trong một thời hạn.

Kiểm tra:

- Active thread và queue depth.
- Queue wait time và task service time.
- Rejection count và saturation duration.
- Thread bị block bởi I/O hoặc lock.
- Task bị hủy khi deadline hết hạn.
- Permit có được release trong `finally`/resource scope khi exception xảy ra không.

Tăng thread count không phải lúc nào cũng đúng. Nếu task chủ yếu chờ database hoặc dependency, thêm thread có thể tăng concurrency downstream và làm bottleneck nặng hơn.

### 5.3 Queue wait và worker lease

Một job có thể được nhận vào durable queue nhưng phải chờ consumer. Đây là queueing delay, khác với thời gian xử lý. Một worker có thể chờ lease hoặc lock trước khi xử lý; timeout ở đây không phải connect/read timeout.

Đo riêng:

- Enqueue/publish time.
- Thời điểm dequeue/claim/lease acquisition.
- Processing start/end.
- Ack/commit time.
- Message age và oldest pending age.

Nếu queue wait vượt business deadline, nhận thêm job có thể không còn giá trị. Admission control hoặc expiry policy có thể phù hợp hơn việc để backlog tăng vô hạn.

## 6. Phân biệt timeout và deadline tổng

Timeout của từng bước giúp giới hạn một thao tác. Deadline tổng (overall deadline) giới hạn thời gian còn lại cho toàn bộ request hoặc business operation.

Ví dụ ngân sách 2.000 ms:

| Giai đoạn | Ngân sách ví dụ |
| --- | ---: |
| DNS/connect/TLS | 250 ms |
| Chờ connection pool | 100 ms |
| Gửi request và chờ response | 1.000 ms |
| Parse và persist kết quả | 300 ms |
| Dự phòng/return path | 350 ms |
| **Tổng** | **2.000 ms** |

Đây chỉ là ví dụ phân bổ. Các bước có thể chồng lấp hoặc được thư viện gộp; cần đo thực tế và xác định boundary cụ thể.

Nếu mỗi dependency call có timeout 2 giây và service gọi tuần tự 4 dependency, request có thể kéo dài gần 8 giây, dù caller chỉ còn deadline 3 giây. Khi deadline tổng hết hạn, các lời gọi downstream cần được hủy hoặc ngừng chờ nếu API hỗ trợ. Nếu không, công việc tiếp tục chiếm tài nguyên dù caller đã bỏ cuộc.

### 6.1 Truyền deadline xuống dependency

Khi service nhận deadline còn lại 1.200 ms, nó không nên cấp 1.200 ms cho từng dependency. Phải trừ thời gian đã dùng và giữ ngân sách cho bước xử lý/response còn lại.

Pseudo-code:

```java
Duration remaining = deadline.remaining();
Duration reserve = Duration.ofMillis(150);
Duration dependencyBudget = remaining.minus(reserve);

if (dependencyBudget.isNegative() || dependencyBudget.isZero()) {
    throw new DeadlineExceededException();
}

callDependency(dependencyBudget);
```

Deadline cần được truyền theo protocol hoặc context phù hợp. Không truyền timestamp monotonic từ máy này sang máy khác vì monotonic clock chỉ có ý nghĩa trong clock domain của process/host tương ứng. Với distributed deadline, dùng protocol semantics được thống nhất và tính tới clock skew; bên nhận nên áp dụng timeout tương đối từ thời gian còn lại đã xác minh.

### 6.2 Timeout từng bước phải nhỏ hơn deadline tổng

Nếu connect timeout dài hơn overall deadline, client có thể vẫn đang kết nối sau khi caller đã hết thời gian. Nếu read timeout dài hơn deadline còn lại, request có thể chiếm connection pool không cần thiết. Các timeout cần được ràng buộc bởi thời gian còn lại và cancellation phải được truyền tới thao tác có thể hủy.

## 7. Timeout, cancellation và giải phóng tài nguyên

Timeout không tự động bảo đảm công việc bên dưới dừng lại. Một client có thể ngừng chờ response trong khi server vẫn xử lý request. Một future bị cancel có thể chỉ đánh dấu kết quả không còn cần thiết, không nhất thiết dừng I/O hoặc rollback transaction.

Kiểm tra:

- Khi caller timeout, request downstream có được cancel không?
- Server có nhận được cancellation/deadline propagation không?
- Thread/connection/permit có được release không?
- Database query có bị cancel hay vẫn chạy?
- Worker có tiếp tục side effect sau khi job hết deadline không?
- Cleanup có chạy khi interrupt hoặc cancellation không?
- Công việc đã commit trước cancellation có được ghi nhận đúng không?

Với tài nguyên cục bộ, dùng `try-with-resources`, `finally` hoặc abstraction quản lý lifecycle. Với distributed lease, cần TTL, owner token và fencing; process bị cancel không thể bảo đảm cleanup luôn chạy.

Ví dụ semaphore:

```java
if (!semaphore.tryAcquire(200, TimeUnit.MILLISECONDS)) {
    throw new CapacityWaitTimeoutException();
}
try {
    return executeWork();
} finally {
    semaphore.release();
}
```

Trong ví dụ, permit chỉ được release nếu đã acquire thành công. Nếu công việc chạy bất đồng bộ, quyền sở hữu permit phải theo vòng đời task thực tế; không release ngay khi method trả về một future còn đang chạy.

## 8. Chọn timeout dựa trên contract và phân bố latency

Không chọn timeout chỉ bằng cách đặt một con số lớn để giảm lỗi. Timeout quá ngắn gây false timeout; timeout quá dài giữ tài nguyên, tăng queue và làm recovery chậm.

Khi chọn timeout, xem:

- SLI/SLO và deadline của caller.
- p50/p95/p99 latency trong workload đại diện.
- Biến động theo region, tenant, payload và dependency.
- Cold start, TLS handshake, connection creation và cache warm-up.
- Thời gian failover/retry/reconciliation.
- Tác động của timeout tới resource occupancy.
- Mức độ an toàn khi retry và khả năng tra cứu operation outcome.

Timeout cần có headroom phù hợp với mục tiêu, nhưng không nên dựa riêng vào p99 production nếu tail behavior hoặc sample size chưa đủ. Với thao tác dài hợp lệ, có thể dùng async job và polling trạng thái thay vì giữ HTTP connection lâu.

### 8.1 Phân biệt timeout với SLA/SLO

Client timeout là giới hạn chờ của một thao tác; SLO là mục tiêu chất lượng dịch vụ trong một cửa sổ đo. Nếu client timeout ở 2 giây, điều đó không có nghĩa service có SLO latency 2 giây. Service có thể có p99 target 500 ms, còn timeout 2 giây chỉ là ngưỡng bảo vệ cuối cùng.

Timeout rate cần được phân loại theo giai đoạn và dependency. Gộp connect, pool wait và read timeout thành một metric sẽ làm mất tín hiệu nguyên nhân.

## 9. Retry phải dựa trên loại timeout và trạng thái nghiệp vụ

Retry có thể cải thiện resilience khi lỗi tạm thời, nhưng có thể khuếch đại overload hoặc tạo duplicate nếu kết quả request chưa rõ.

### 9.1 Quy tắc phân loại ban đầu

| Tình huống | Provider có thể đã nhận request? | Hướng xử lý |
| --- | --- | --- |
| DNS/connect failure trước khi gửi request | Thường chưa | Có thể retry hữu hạn nếu endpoint/operation phù hợp. |
| Pool acquisition timeout trước khi lấy connection | Dependency chưa được gọi ở lần đó | Điều tra pool saturation; retry ngay có thể làm hàng chờ nặng hơn. |
| Thread/semaphore wait timeout trước khi chạy | Thường chưa có side effect của task | Reject/defer hoặc retry theo admission policy, không tạo retry storm. |
| Read timeout sau khi gửi request | Có thể đã nhận/commit | Tra operation status hoặc dùng idempotency trước retry. |
| Timeout khi chờ queue/worker | Job có thể đã được enqueue/claim | Tra job ID và lease/checkpoint trước khi gửi lại. |
| Overall deadline sau nhiều dependency call | Một số bước có thể đã hoàn tất | Reconcile từng bước; không retry toàn workflow một cách mù quáng. |

Đây là hướng phân loại, không phải bảo đảm tuyệt đối. Proxy, retry middleware hoặc client library có thể tự gửi lại request; cần quan sát attempt thực tế.

### 9.2 Backoff, jitter và retry budget

Khi retry được phép:

- Giới hạn số attempt.
- Dùng exponential backoff với jitter.
- Tôn trọng `Retry-After`/quota semantics khi phù hợp.
- Giữ một deadline tổng cho toàn operation.
- Phân biệt lỗi retryable và non-retryable.
- Giới hạn retry budget theo service/dependency.
- Không retry đồng thời ở mọi tầng nếu mỗi tầng đã có retry riêng.

Nếu 3 tầng đều retry 3 lần, một thao tác logic có thể tạo tới 27 lần gọi vật lý trong trường hợp xấu. Ghi attempt count và correlation ID để nhận diện retry amplification.

### 9.3 Idempotency và unknown outcome

Với thao tác ghi, giữ idempotency key ổn định qua retry. Khi read timeout xảy ra sau khi request có thể đã commit, tra cứu trạng thái theo operation ID/idempotency key trước khi gửi lệnh mới. Nếu provider không hỗ trợ tra cứu, cần quy trình reconciliation hoặc compensation theo contract.

Không đổi idempotency key cho mỗi lần retry; làm vậy khiến provider xem mỗi lần là một thao tác mới.

## 10. Thiết kế test riêng cho từng loại timeout

### 10.1 Ma trận fault injection

| Loại timeout | Cách tạo điều kiện | Bằng chứng mong đợi |
| --- | --- | --- |
| DNS timeout | Resolver test trả chậm/không phản hồi | DNS duration, resolver error, connect chưa bắt đầu. |
| TCP connect timeout | Chặn route hoặc dùng endpoint không reachable | Connect duration, socket/network evidence, không có request ID ở provider. |
| TLS handshake timeout | Fault proxy hoặc test server trì hoãn handshake | TLS duration, certificate/handshake log. |
| Pool acquisition timeout | Giữ toàn bộ connection trong thời gian có kiểm soát | Active/pending/idle pool, acquisition wait, query count. |
| Semaphore/thread wait timeout | Chiếm hết permit/worker và tạo request mới | Queue wait, active count, rejection và task start state. |
| Queue wait timeout | Tạm dừng consumer hoặc giới hạn worker | Enqueue time, dequeue time, oldest age, job ID. |
| Read timeout trước commit | Server nhận request nhưng trì hoãn xử lý/response trước commit | Provider state chưa commit, client timeout, retry outcome. |
| Read timeout sau commit | Server commit rồi trì hoãn hoặc reset response | Commit record tồn tại, caller timeout, idempotent lookup trả kết quả cũ. |
| Overall deadline | Kéo dài nhiều bước để vượt tổng ngân sách | Deadline propagation, cancellation, resource release và operation state. |

### 10.2 Trình tự thử nghiệm

1. Chọn một request/operation có correlation ID và transaction ID.
2. Ghi baseline latency theo từng giai đoạn, pool state và resource occupancy.
3. Kích hoạt đúng một fault profile với target, thời lượng và giới hạn rõ.
4. Ghi thời điểm bắt đầu, thời điểm timeout và exception/status cụ thể.
5. Kiểm tra provider đã nhận/commit request hay chưa.
6. Xác minh caller có retry đúng policy và giữ idempotency key.
7. Kiểm tra connection, thread, permit, queue và lease được giải phóng.
8. Gỡ fault, quan sát recovery và xác minh không có retry storm.
9. Đối chiếu business ledger để phát hiện missing, duplicate hoặc unknown outcome.
10. Lặp lại với các điểm timeout khác nhau, không gộp chúng thành một kịch bản.

### 10.3 Test phải kiểm tra cả lần thành công sau recovery

Một test chỉ xác minh exception đúng khi timeout xảy ra là chưa đủ. Sau khi dependency hoặc resource trở lại, xác minh:

- Request mới có thể kết nối và hoàn tất.
- Pool không còn giữ connection lỗi hoặc permit bị leak.
- Queue/worker tiếp tục xử lý công việc hợp lệ.
- Retry backlog không tạo burst vượt capacity.
- Operation trước đó được phân loại rõ, không mất hoặc lặp.
- Latency và error rate trở về ngưỡng trong stability window.

## 11. Code minh họa: phân biệt timeout ở các lớp

### 11.1 Java HTTP client

Ví dụ cấu hình `java.net.http.HttpClient`:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(300))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofMillis(1200))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
```

Ở đây `connectTimeout` giới hạn việc thiết lập connection theo semantics của JDK client; `HttpRequest.timeout` đặt giới hạn thời gian cho request theo API. Đây không phải một cấu hình độc lập cho mọi lần đọc socket. Với streaming hoặc thư viện HTTP khác, cần đọc semantics riêng của API.

### 11.2 Socket read timeout

```java
Socket socket = new Socket();
socket.connect(new InetSocketAddress(host, port), 300);
socket.setSoTimeout(800);

try (InputStream input = socket.getInputStream()) {
    int firstByte = input.read();
    // A read can throw SocketTimeoutException if no data arrives in time.
}
```

Trong ví dụ, `connect(..., 300)` giới hạn thời gian kết nối; `setSoTimeout(800)` giới hạn thời gian chờ cho thao tác đọc. Một response stream liên tục gửi dữ liệu có thể kéo dài hơn 800 ms tổng cộng mà không timeout, nếu từng lần đọc đều có dữ liệu trong khoảng cho phép.

### 11.3 Pool acquisition timeout

Với HikariCP, `connectionTimeout` là thời gian chờ lấy connection từ pool. Khi pool hết connection, request có thể timeout trước khi gửi query tới database. Để điều tra, cần xem active/idle/pending connection, connection usage duration và query latency, không chỉ database connectivity.

## 12. Metric, log và trace cần có

### 12.1 Metric theo giai đoạn

| Nhóm | Metric | Mục đích |
| --- | --- | --- |
| DNS | Lookup duration, failure rate, cache hit | Tách lỗi phân giải tên khỏi TCP. |
| Connect/TLS | Connect duration, handshake duration, connection failure | Xác định endpoint/network/TLS bottleneck. |
| Pool | Acquisition wait, pending, active, idle, timeout count | Phát hiện pool exhaustion và connection leak. |
| Executor | Queue wait, active thread, queue depth, rejected task | Xác định thiếu worker hoặc thread bị block. |
| Queue/worker | Message age, claim wait, lease wait, processing duration | Phân biệt chờ công việc với xử lý công việc. |
| Read | Time to first byte, inter-read gap, response duration, reset | Xác định provider/network response behavior. |
| Retry | Attempt per logical operation, backoff, retry budget used | Phát hiện retry amplification. |
| Business | Confirmed, pending, unknown, duplicate, missing | Xác minh outcome nghiệp vụ. |
| SLI/SLO | End-to-end latency, availability, correctness, freshness | Đánh giá trải nghiệm và độ tin cậy. |

### 12.2 Log và trace

Mỗi timeout nên ghi:

- Timeout type/stage và tên dependency.
- Configured timeout, elapsed duration và remaining deadline.
- Correlation ID, operation ID và attempt number.
- Connection/pool/queue state có liên quan.
- Service version, instance/region và fault profile nếu đang test.
- Provider outcome nếu có thể truy vấn.

Trace nên có span riêng cho DNS/connect, pool acquisition, dependency request, response read và persistence nếu instrumentation hỗ trợ. Không ghi credential, token hoặc payload nhạy cảm vào log.

## 13. Ví dụ thực tế: request thanh toán timeout

Một order service gọi payment provider. Trong một lần chạy, API client báo read timeout sau 1,2 giây.

Chỉ từ exception này chưa thể biết payment đã được authorize chưa. Quy trình điều tra:

1. Tìm operation ID và idempotency key của lần authorize.
2. Kiểm tra trace xem connection đã được thiết lập và request đã gửi chưa.
3. Tra provider state theo idempotency key/reference.
4. Nếu provider đã authorize, lưu kết quả và không gửi lệnh authorize mới.
5. Nếu provider xác nhận chưa nhận request, retry theo budget và deadline.
6. Nếu provider trả trạng thái unknown, tiếp tục reconciliation hoặc chờ webhook theo contract.
7. Đối chiếu payment ledger với order state và webhook delivery.

Nếu cùng request chỉ bị pool acquisition timeout trước khi có connection, payment provider chưa được gọi ở attempt đó. Tuy nhiên, nếu middleware đã retry trước đó, vẫn phải tra operation ID trước khi kết luận không có side effect.

## 14. Những lỗi thường gặp khi cấu hình timeout

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng một timeout cho mọi giai đoạn | Khó chẩn đoán và có thể chờ quá lâu ở lớp sai | Đặt timeout theo stage và một deadline tổng. |
| Nhầm pool wait với database connect | Sửa network trong khi pool đang cạn | Theo dõi acquisition wait và pool state. |
| Xem read timeout là request chưa được xử lý | Retry có thể tạo duplicate side effect | Tra operation outcome và dùng idempotency. |
| Read timeout chỉ là inactivity nhưng coi như total timeout | Stream chậm kéo dài vượt business deadline | Đặt overall deadline riêng. |
| Timeout downstream dài hơn deadline caller | Công việc tiếp tục chiếm tài nguyên sau khi caller bỏ cuộc | Propagate remaining deadline và cancellation. |
| Tăng pool size để hết acquisition timeout | Database bị quá tải hơn | Đo query/connection hold time và capacity DB. |
| Tăng timeout để giảm alert | Request giữ thread/connection lâu và recovery chậm | Điều chỉnh theo SLO, latency distribution và resource cost. |
| Retry mọi timeout | Retry storm hoặc duplicate | Phân loại stage, retry budget, backoff và idempotency. |
| Không đo timeout theo stage | Không biết bottleneck thực sự | Span/metric riêng cho DNS, connect, pool, queue và read. |
| Chỉ test lúc fault đang bật | Bỏ sót leak và trạng thái tồn dư sau recovery | Kiểm tra giải phóng tài nguyên và stability window. |

## 15. Checklist trước khi chấp nhận kết quả

- [ ] Connect, read, pool/resource wait và overall deadline được phân biệt rõ.
- [ ] DNS và TLS được đo riêng hoặc ghi rõ nằm trong giai đoạn nào.
- [ ] Mỗi timeout có điểm bắt đầu/kết thúc và semantics theo client library.
- [ ] Timeout từng bước không vượt thời gian còn lại của deadline tổng.
- [ ] Pool, thread, semaphore và queue wait có metric riêng.
- [ ] Read timeout được coi là unknown outcome khi provider có thể đã xử lý.
- [ ] Retry có phân loại, attempt limit, backoff, jitter và deadline.
- [ ] Idempotency key/operation ID được giữ qua retry và có thể tra cứu.
- [ ] Cancellation/timeout giải phóng tài nguyên hoặc có cơ chế cleanup/lease.
- [ ] Fault injection tạo đúng điểm lỗi trước/sau connect, receive và commit.
- [ ] Test kiểm tra cả hành vi trong fault và sau khi dependency phục hồi.
- [ ] Business ledger không có missing/duplicate ngoài contract.
- [ ] SLI/SLO được đo end-to-end và theo giai đoạn phù hợp.
- [ ] Báo cáo ghi rõ giới hạn của client library, môi trường và fault simulator.

## Kết luận

Connect timeout cho biết client không thiết lập được kết nối; read timeout cho biết client đã kết nối nhưng chưa nhận được dữ liệu trong thời hạn đọc; resource-wait timeout cho biết request không lấy được connection, thread, permit hoặc worker đúng hạn. Chúng xảy ra ở các giai đoạn khác nhau và có ý nghĩa khác nhau đối với retry, side effect và phục hồi. Hãy đo từng stage, ràng buộc chúng bằng deadline tổng, kiểm tra cancellation và giải phóng tài nguyên, đồng thời coi read timeout sau khi gửi request là kết quả có thể chưa rõ. Reliability test chỉ đạt khi chứng minh được nguyên nhân timeout, hành vi retry an toàn, không mất/lặp nghiệp vụ và hệ thống trở lại trạng thái ổn định sau khi fault được gỡ.
