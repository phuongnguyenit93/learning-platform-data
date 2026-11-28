# Connection pool: bề mặt tấn công của kết nối cơ sở dữ liệu được tái sử dụng

**Connection pool** là cơ chế quản lý một nhóm kết nối cơ sở dữ liệu đã được tạo sẵn hoặc được tạo theo nhu cầu để nhiều request và tác vụ có thể dùng lại. Thay vì mở rồi đóng kết nối vật lý cho từng request, ứng dụng mượn một connection từ pool, thực hiện thao tác, trả connection về pool và để pool quản lý vòng đời kết nối. Cơ chế này giảm chi phí thiết lập kết nối, kiểm soát số lượng connection đồng thời và giúp ứng dụng hoạt động ổn định hơn khi có nhiều request.

Connection pool cũng là một ranh giới bảo mật và tài nguyên. Một connection có thể giữ trạng thái session, transaction, role, schema, biến cấu hình, temporary table, prepared statement hoặc quyền đã được thiết lập từ request trước. Nếu ứng dụng không trả connection đúng cách, không rollback transaction lỗi hoặc không reset session state, request tiếp theo có thể kế thừa trạng thái ngoài ý muốn. Pool quá lớn hoặc hàng đợi không giới hạn có thể làm cạn database; pool dùng credential chung có thể làm mất khả năng quy trách nhiệm; rotation credential không đồng bộ với connection đang mở có thể khiến quyền cũ tiếp tục tồn tại.

Trong quản lý data-store attack surface, cần kiểm kê pool theo từng workload và database: nơi khởi tạo, principal, credential source, số connection tối đa, số replica, queue/wait timeout, connection lifetime, session reset, transaction handling, TLS, proxy, metrics và owner. Cần đánh giá cả pool trong ứng dụng lẫn pooler/proxy ở giữa. Mục tiêu là bảo đảm connection được tái sử dụng đúng phạm vi, trạng thái được làm sạch, số lượng có giới hạn và quyền của mỗi workload vẫn được kiểm soát.

## Connection pool hoạt động như thế nào?

Một pool thường quản lý các trạng thái:

- **Idle connection:** kết nối đang mở nhưng chưa được request sử dụng.
- **Borrowed / in-use connection:** kết nối đã được cấp cho request hoặc worker.
- **Pending request:** request đang chờ connection được trả về hoặc được tạo mới.
- **Connection creation:** pool mở kết nối mới nếu còn dưới giới hạn.
- **Validation:** pool kiểm tra connection còn hoạt động và phù hợp trước khi cấp lại.
- **Return / release:** ứng dụng trả connection về pool sau khi hoàn tất thao tác.
- **Eviction / close:** pool đóng connection quá hạn, lỗi hoặc vượt cấu hình.

~~~mermaid
flowchart TD
    REQUEST[Request / worker task] --> BORROW[Borrow connection]
    BORROW --> AVAILABLE{Idle connection available?}
    AVAILABLE -->|Yes| VALIDATE[Validate connection]
    AVAILABLE -->|No| CAPACITY{Below pool maximum?}
    CAPACITY -->|Yes| CREATE[Create new connection]
    CAPACITY -->|No| WAIT[Wait in bounded queue]
    CREATE --> VALIDATE
    WAIT -->|Timeout| FAIL[Reject / timeout]
    WAIT -->|Connection released| VALIDATE
    VALIDATE -->|Healthy| USE[Run transaction / query]
    VALIDATE -->|Unhealthy| DISCARD[Discard and replace]
    DISCARD --> CREATE
    USE --> CLEANUP[Commit or rollback; reset session]
    CLEANUP --> RELEASE[Return to pool]
    RELEASE --> IDLE[Idle / available]
    IDLE --> BORROW
    POOL[Pool limits / metrics / lifecycle] -. control .-> BORROW
    POOL -. control .-> CREATE
    POOL -. control .-> RELEASE
~~~

Pool thường có giới hạn tối đa, số connection tối thiểu hoặc số idle mong muốn, thời gian chờ lấy connection, thời gian sống tối đa và chính sách kiểm tra connection. Tên tham số khác nhau theo thư viện. Không nên sao chép một cấu hình giữa các driver mà không kiểm tra semantics của từng tham số.

Connection pool không phải database proxy. Pool trong ứng dụng thường quản lý kết nối của một process hoặc một instance ứng dụng. Pooler/proxy như PgBouncer hoặc dịch vụ database proxy có thể nhận nhiều kết nối client rồi ghép chúng vào số kết nối backend ít hơn. Hai lớp có thể cùng tồn tại và phải được tính toán như một hệ thống.

## Vì sao connection pool thuộc attack surface?

Pool kiểm soát số lượng kết nối, danh tính kết nối và trạng thái được giữ giữa các request. Các lỗi cấu hình hoặc sử dụng có thể tạo ra:

- **Resource exhaustion:** quá nhiều pool hoặc pool quá lớn vượt giới hạn database.
- **Queue exhaustion:** request chờ không giới hạn, tiêu thụ thread, memory và connection slot.
- **Connection leak:** code không release connection khiến pool hết connection dù database còn khỏe.
- **Session state leakage:** request sau nhận connection còn trạng thái từ request trước.
- **Cross-tenant data exposure:** role, schema, search_path hoặc session variable của tenant trước còn tồn tại.
- **Transaction leakage:** transaction chưa commit/rollback giữ lock hoặc trạng thái dữ liệu.
- **Credential persistence:** connection đã xác thực tiếp tục hoạt động sau rotation hoặc thu hồi password.
- **Stale connection:** connection tồn tại lâu hơn network, certificate hoặc credential lifetime.
- **Pool poisoning:** connection lỗi hoặc trạng thái không an toàn được đưa lại pool.
- **Availability and cost impact:** retry, reconnect storm hoặc pool multiplication làm tăng tải database và chi phí.

Một pool đúng cấu hình có thể giảm nguy cơ DoS do mở kết nối không kiểm soát, nhưng một pool sai cấu hình có thể trở thành bộ khuếch đại tải. Cần đánh giá cả số lượng kết nối và hành vi của request khi pool cạn.

## Phân biệt application pool và database proxy pooler

| Thành phần | Vai trò | Bề mặt cần kiểm soát |
|---|---|---|
| Application connection pool | Tái sử dụng kết nối trong một process hoặc instance | Pool size, wait queue, timeout, release, reset và principal |
| Database proxy | Nhận kết nối từ ứng dụng và chuyển tiếp đến database | Listener, authentication, routing, TLS, identity mapping và admin endpoint |
| Pooler | Ghép nhiều client connection vào ít backend connection hơn | Pooling mode, session semantics, transaction, prepared statement và reset |
| Cloud database proxy | Quản lý kết nối đến managed database, có thể tích hợp IAM | Proxy identity, target database, network path, TLS, quota và failover |
| Driver connection cache | Cơ chế cache kết nối ở thư viện hoặc runtime | Lifecycle, concurrency, stale connection và credential refresh |

Nếu ứng dụng có 20 replica, mỗi replica có pool tối đa 20 connection và proxy lại có pool backend riêng, tổng connection và hàng đợi cần được tính qua cả hai lớp. Không được coi giới hạn pool ở một lớp là giới hạn toàn hệ thống.

### Pooling mode của proxy

Một số pooler hỗ trợ nhiều chế độ:

- **Session pooling:** một client connection được gắn với backend connection trong suốt session. Tương thích tốt hơn với session state nhưng giảm khả năng ghép connection.
- **Transaction pooling:** backend connection được gán trong thời gian transaction; sau khi transaction kết thúc, nó có thể phục vụ client khác. Cần tránh phụ thuộc session state tồn tại ngoài transaction.
- **Statement pooling:** backend connection có thể được trả sau từng statement. Chế độ này hạn chế các tính năng phụ thuộc transaction/session và không phù hợp với mọi ứng dụng.

Chế độ transaction hoặc statement có thể làm hỏng giả định của ứng dụng nếu code dùng temporary table, session variable, session-level advisory lock, cursor hoặc prepared statement theo cách không tương thích. Cần kiểm tra tài liệu pooler và thử nghiệm driver cụ thể trước khi chuyển chế độ.

## Tính tổng số connection trên toàn hệ thống

Pool size thường được cấu hình theo từng process, không phải toàn bộ ứng dụng. Nếu một dịch vụ có nhiều replica, worker process hoặc background scheduler, số connection tối đa có thể tăng theo phép nhân.

Ví dụ:

- 8 replica của API, mỗi replica có pool tối đa 12 connection.
- 4 replica của worker, mỗi replica có pool tối đa 6 connection.
- Migration job có thể mở tối đa 3 connection.
- Reporting service có thể mở tối đa 5 connection.

Tổng giới hạn tiềm năng là:

\[
8 \times 12 + 4 \times 6 + 3 + 5 = 128
\]

Con số này chưa gồm DBA, monitoring, replication, failover, admin và các ứng dụng khác. Cần để lại headroom cho tác vụ vận hành và tình huống tăng tải.

Khi lập capacity model, cần tính:

- Số replica tối đa khi autoscaling hoặc rollout.
- Số process/worker trong mỗi pod hoặc VM.
- Pool tối đa của từng process và từng database endpoint.
- Kết nối từ migration, backup, reporting và công cụ vận hành.
- Connection backend mà proxy/pooler tạo ra.
- Giới hạn connection của database và mức dành riêng cho admin/replication.
- Tăng đột biến khi deployment rolling hoặc reconnect storm.

Không đặt pool max bằng toàn bộ giới hạn database. Nếu mỗi service tự dùng hết quota, tổng hệ thống sẽ vượt giới hạn. Nên phân bổ connection budget theo workload, ưu tiên service quan trọng và giới hạn autoscaling dựa trên capacity database.

## Pool size, queue và timeout

Ba nhóm cấu hình ảnh hưởng trực tiếp đến availability:

- **Pool maximum:** số connection đồng thời pool có thể cấp hoặc duy trì theo semantics của thư viện.
- **Acquire / connection timeout:** thời gian request chờ lấy connection.
- **Idle / max lifetime:** thời gian connection không hoạt động hoặc tổng thời gian tồn tại trước khi bị đóng.

Một pool có maximum cao không đồng nghĩa throughput tăng tuyến tính. Database có thể bị quá tải bởi nhiều query chạy đồng thời, lock contention, CPU, I/O hoặc context switching. Cần đo tải thực tế và xác định điểm bão hòa.

Hàng đợi chờ connection nên có giới hạn và timeout. Nếu pool cạn, ứng dụng cần trả lỗi có kiểm soát hoặc backpressure thay vì giữ request vô thời hạn. Retry cần có giới hạn và backoff; retry đồng loạt có thể tạo thundering herd khiến database càng khó phục hồi.

Các tham số cần inventory:

| Tham số | Ý nghĩa | Rủi ro nếu cấu hình sai |
|---|---|---|
| Maximum pool size | Số connection tối đa | Quá lớn gây cạn DB; quá nhỏ gây queue dài |
| Minimum idle | Số connection nhàn rỗi duy trì | Quá cao làm tăng connection nền trên nhiều replica |
| Acquire timeout | Thời gian chờ connection | Quá dài giữ request/thread; quá ngắn gây lỗi giả khi tải tăng |
| Connection timeout | Thời gian mở kết nối mới | Quá dài gây tích tụ request; quá ngắn làm fail khi mạng chậm |
| Idle timeout | Thời gian giữ connection nhàn rỗi | Quá dài giữ tài nguyên; quá ngắn tạo reconnect churn |
| Max lifetime | Tuổi tối đa connection | Quá dài giữ session/certificate cũ; quá ngắn gây churn |
| Validation timeout | Thời gian kiểm tra connection | Quá dài làm chậm borrow; quá ngắn loại connection khỏe |
| Leak detection threshold | Ngưỡng cảnh báo connection bị giữ lâu | Quá thấp tạo cảnh báo nhiễu; không phải cơ chế tự thu hồi |
| Queue / pending limit | Số request chờ connection | Không giới hạn có thể gây cạn memory và thread |
| Idle connection test | Cách xác minh connection nhàn rỗi | Kiểm tra quá thường xuyên tạo tải; không kiểm tra có thể cấp stale connection |

Tên và hành vi tham số phụ thuộc driver/pool implementation. Cần đọc đúng phiên bản thư viện đang triển khai, không suy luận từ tên tham số giống nhau.

## Connection leak và quản lý vòng đời

Connection leak xảy ra khi ứng dụng mượn connection nhưng không trả lại pool, thường do exception, return sớm hoặc quên đóng resource. Sau nhiều request, pool có thể hết connection và request mới phải chờ dù database không đạt giới hạn toàn cục.

Mẫu an toàn cần bảo đảm release trong mọi đường thực thi:

~~~javascript
async function loadOrder(pool, orderId) {
  const client = await pool.connect();
  try {
    const result = await client.query(
      "SELECT id, status FROM orders WHERE id = $1",
      [orderId]
    );
    return result.rows[0] ?? null;
  } finally {
    client.release();
  }
}
~~~

Trong ví dụ Node.js với pg, finally đảm bảo client được trả về pool kể cả khi query lỗi. Với transaction, cần rollback khi có lỗi trước khi release; không chỉ release một connection đang ở transaction mở.

~~~javascript
async function updateOrder(pool, orderId, newStatus) {
  const client = await pool.connect();
  let discardConnection = false;
  try {
    await client.query("BEGIN");
    await client.query(
      "UPDATE orders SET status = $1 WHERE id = $2",
      [newStatus, orderId]
    );
    await client.query("COMMIT");
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch {
      discardConnection = true;
    }
    throw error;
  } finally {
    client.release(discardConnection ? new Error("Connection state is uncertain after rollback failure") : undefined);
  }
}
~~~

Ví dụ minh họa cho API của pg-pool: connection được release đúng một lần trong finally; nếu rollback thất bại, truyền lỗi vào release để pool loại connection khỏi pool thay vì tái sử dụng trạng thái không xác định. Trong code production, cần giữ lại lỗi gốc, ghi log đã redaction và kiểm thử các nhánh lỗi/commit thất bại theo phiên bản thư viện đang dùng.

## Session state leakage giữa request và tenant

Connection được tái sử dụng có thể giữ trạng thái session tùy database và driver. Ví dụ:

- Current role hoặc role được thiết lập tạm thời.
- Search path/schema hiện hành.
- Session variable hoặc application context.
- Temporary table và temporary object.
- Session-level advisory lock.
- Isolation level, timezone hoặc cấu hình session.
- Prepared statement, cursor hoặc transaction state.
- Context dùng để áp dụng row-level security.

Nếu request A thiết lập tenant context rồi trả connection về pool mà không reset, request B có thể nhận connection với context của A. Tác động có thể là đọc nhầm dữ liệu tenant, áp dụng sai row-level security hoặc chạy query trong schema không dự kiến.

### Quy tắc bảo vệ

1. Không dựa vào session state được thiết lập một lần rồi giả định luôn đúng cho request sau.
2. Thiết lập context trong transaction của request và dùng cơ chế local-to-transaction khi database hỗ trợ.
3. Commit hoặc rollback trước khi release.
4. Reset session state theo cơ chế được driver/pooler hỗ trợ.
5. Loại connection khỏi pool nếu không thể xác minh trạng thái sạch.
6. Không chia sẻ cùng connection giữa hai request đồng thời.
7. Kiểm thử riêng tình huống tenant A và tenant B dùng lại cùng một pool.

Với PostgreSQL, có thể dùng SET LOCAL bên trong transaction để thiết lập giá trị chỉ có hiệu lực trong transaction đó. Cần bảo đảm transaction luôn kết thúc và RLS policy lấy context từ nguồn được bảo vệ. Không dùng một giá trị tenant do client tự khai báo mà chưa được xác minh.

~~~sql
BEGIN;
SET LOCAL app.current_tenant = 'tenant-from-authenticated-context';
SELECT id, total
FROM app.orders
WHERE tenant_id = current_setting('app.current_tenant')::uuid;
COMMIT;
~~~

Đây là ví dụ minh họa session context; cần bảo đảm giá trị tenant được backend xác định từ principal đã xác thực, không lấy trực tiếp từ payload không tin cậy. Custom setting trong PostgreSQL có thể được session role đặt lại; vì vậy mẫu này giúp tránh rò trạng thái giữa transaction trong ứng dụng được kiểm soát, nhưng không phải ranh giới cô lập tenant độc lập trước attacker có khả năng chạy SQL dưới cùng DB role. Không dựa riêng vào giá trị GUC để chống SQL injection hoặc truy cập chéo tenant. Với yêu cầu cô lập mạnh, cân nhắc DB principal riêng theo tenant, cơ chế identity được DB/proxy bảo vệ mà role ứng dụng không tự giả mạo được, hoặc thiết kế quyền và hàm truy cập dữ liệu chuyên biệt; vẫn phải kiểm thử RLS và quyền thực tế.

## Transaction boundary và connection reuse

Một transaction phải được bắt đầu, commit hoặc rollback trên cùng connection. Nếu ứng dụng trả connection về pool khi transaction còn mở, connection có thể bị giữ lock, giữ snapshot hoặc làm request sau kế thừa transaction chưa kết thúc.

Các lỗi cần tránh:

- Bắt đầu transaction rồi return sớm mà không rollback.
- Xử lý exception nhưng quên rollback.
- Commit một phần logic rồi retry toàn bộ operation không có idempotency.
- Giữ transaction mở trong khi gọi API bên ngoài hoặc chờ người dùng.
- Thực hiện query trên connection khác với connection đang giữ transaction.
- Dùng transaction dài để bao trùm nhiều tác vụ không liên quan.

Nên giữ transaction ngắn, thực hiện công việc mạng bên ngoài ngoài transaction nếu có thể, và dùng outbox/inbox hoặc workflow phù hợp khi cần phối hợp database với message broker. Nếu transaction thất bại, release connection chỉ sau khi rollback thành công hoặc loại bỏ connection.

## Credential rotation và connection pool

Thay password, token hoặc certificate không nhất thiết làm connection đã xác thực bị ngắt ngay. Pool có thể tiếp tục dùng connection cũ cho tới khi connection đóng, bị idle timeout hoặc hết max lifetime. Điều này quan trọng khi credential bị lộ hoặc khi cần thu hồi quyền nhanh.

Cần xác định:

- Pool đọc credential lúc khởi động hay mỗi lần tạo connection?
- Connection đang mở có tiếp tục hoạt động sau khi credential bị thu hồi không?
- Token hết hạn ảnh hưởng connection hiện tại hay chỉ lần xác thực mới?
- Certificate mới có được dùng khi pool tạo connection tiếp theo không?
- Pool có thể refresh secret và thay connection theo version không?
- Có cách drain pool và đóng connection cũ không?
- Proxy/pooler có giữ backend session sau khi client disconnect không?

### Rotation theo kế hoạch

- Tạo credential/certificate mới hoặc cập nhật workload identity binding.
- Cập nhật secret provider và xác minh consumer đọc được version mới.
- Tạo connection mới bằng credential mới và kiểm tra đúng principal.
- Drain hoặc thay dần connection cũ theo max lifetime và khả năng chịu tải.
- Xác minh pool không còn connection dùng credential cũ.
- Thu hồi credential cũ và kiểm tra audit.

### Thu hồi khẩn cấp

Khi credential bị lộ, cần đánh giá khả năng attacker còn dùng session đã mở. Chỉ đổi password có thể ngăn kết nối mới nhưng không nhất thiết kết thúc session hiện tại. Cần phối hợp disable role, terminate session, revoke token/certificate, chặn network path hoặc dừng workload theo quy trình ứng phó. Trước thao tác terminate diện rộng, xác định tác động lên giao dịch và khả năng phục hồi.

## TLS, certificate và kết nối đến proxy

Pool thường giữ connection lâu hơn một request. Vì vậy cần hiểu cách driver và proxy xử lý TLS, certificate rotation và failover:

- TLS được bật cho mọi kết nối nhạy cảm.
- Client xác minh certificate chain và hostname của database/proxy.
- CA bundle được cập nhật theo kế hoạch và có overlap khi đổi CA.
- Không tắt certificate verification để khắc phục lỗi tạm thời.
- Xác định TLS termination ở client-to-proxy và proxy-to-database.
- Nếu dùng mTLS, identity của client certificate được ánh xạ đúng principal.
- Khi endpoint failover hoặc DNS đổi, connection cũ được phát hiện và thay thế.
- Không để connection pool tái sử dụng socket đã lỗi hoặc peer không còn được tin cậy.

Một kết nối được mã hóa không tự bảo đảm authorization. Pool cần dùng principal có quyền đúng, và database vẫn phải kiểm tra quyền trên thao tác.

## Proxy, PgBouncer và pooling mode

Pooler có thể giảm số backend connection và hỗ trợ nhiều ứng dụng chia sẻ database. Tuy nhiên, proxy bổ sung một điểm tin cậy và một lớp cấu hình:

- Listener và admin console có thể bị công bố ngoài dự kiến.
- Authentication ở proxy và authentication ở database có thể khác nhau.
- Proxy có thể ánh xạ nhiều client thành một DB user chung, làm giảm khả năng audit theo workload.
- Transaction pooling có thể làm session state biến mất giữa các transaction.
- Prepared statement, temporary object và advisory lock có thể không tương thích với một số mode.
- Backend pool có thể bị cạn dù client connection vẫn được chấp nhận.
- Proxy có thể giữ kết nối backend sau khi client ngắt.
- Failover và DNS refresh có thể tạo reconnect storm.

Nên dùng user/identity riêng hoặc metadata đáng tin cậy để truy vết caller khi kiến trúc hỗ trợ. Admin endpoint chỉ mở cho operator được phép; credential proxy được quản lý riêng; backend không được cho phép kết nối trực tiếp bỏ qua policy nếu điều đó làm mất kiểm soát cần thiết.

## Serverless, autoscaling và connection storm

Serverless function hoặc workload autoscaling có thể tạo nhiều instance trong thời gian ngắn. Nếu mỗi instance khởi tạo pool riêng, tổng connection có thể tăng đột biến vượt khả năng database.

Các tình huống:

- Scale-out tạo hàng trăm pool cùng lúc.
- Cold start khiến mỗi instance mở nhiều connection ngay lập tức.
- Rolling deployment làm phiên bản cũ và mới cùng tồn tại.
- Retry khi database chậm tạo thêm request và connection.
- Function giữ pool lâu hơn vòng đời invocation hoặc tạo pool mới cho mỗi invocation.
- Failover làm mọi instance reconnect cùng thời điểm.

Biện pháp:

- Tính connection budget theo số instance tối đa, không theo số instance trung bình.
- Dùng pool size nhỏ cho function ngắn hạn hoặc dùng proxy/pooler phù hợp.
- Reuse pool qua các invocation khi runtime hỗ trợ và vòng đời process ổn định.
- Giới hạn concurrency và batch size.
- Dùng backoff có jitter khi reconnect.
- Giới hạn acquire timeout và pending queue.
- Dùng circuit breaker hoặc backpressure phù hợp để tránh retry storm.
- Theo dõi số connection theo service, instance, principal và database.

Không nên tạo pool mới cho mỗi request hoặc invocation nếu runtime có thể tái sử dụng pool. Ngược lại, không giữ pool hoặc connection sau khi runtime đã hết vòng đời nếu nền tảng không hỗ trợ.

## Pool exhaustion và bảo vệ availability

Pool exhaustion có thể đến từ query chậm, lock contention, leak, pool max quá nhỏ hoặc tải tăng đột biến. Khi pool cạn, request mới xếp hàng; nếu queue không giới hạn, memory/thread có thể bị tiêu thụ trước khi database phục hồi.

Các kiểm soát:

- Giới hạn pool size và tổng connection budget.
- Đặt acquire timeout và pending queue limit.
- Đặt query timeout và transaction timeout phù hợp.
- Theo dõi active, idle, pending, wait time và connection creation rate.
- Dùng bulkhead để tách pool của tác vụ quan trọng và tác vụ nền khi cần.
- Giới hạn concurrency của worker và batch job.
- Dùng backpressure thay vì retry ngay lập tức.
- Giới hạn connection leak bằng finally/try-with-resources và cảnh báo leak.
- Phân tích slow query và lock wait thay vì chỉ tăng pool size.
- Để lại connection budget cho DBA, monitoring, replication và failover.

Pool timeout có thể là triệu chứng chứ không phải nguyên nhân. Cần đối chiếu pool metrics với database CPU, I/O, active query, lock, connection count và downstream latency.

## Observability và audit của connection pool

Metrics hữu ích:

| Chỉ số | Ý nghĩa | Tín hiệu cần chú ý |
|---|---|---|
| Active connections | Connection đang được mượn | Luôn sát max hoặc tăng không giảm |
| Idle connections | Connection sẵn sàng | Quá nhiều trên nhiều replica |
| Pending borrowers | Request chờ connection | Tăng kéo dài hoặc không về 0 |
| Acquire wait time | Thời gian lấy connection | P95/P99 tăng bất thường |
| Acquire timeout count | Số lần không lấy được connection | Tăng đột biến hoặc theo workload |
| Connection creation rate | Tốc độ mở connection mới | Reconnect storm hoặc churn |
| Connection lifetime | Tuổi connection | Connection cũ vượt policy |
| Validation failure | Connection không khỏe | Stale socket, failover hoặc network issue |
| Leak warning | Connection bị giữ lâu | Code path không release hoặc transaction dài |
| Query / transaction duration | Thời gian sử dụng connection | Query chậm giữ pool |
| DB connection count | Tổng kết nối phía database | Vượt budget hoặc tăng không giải thích được |

Log nên có service identity, database endpoint reference, pool name, request/correlation ID, acquire/release result, timeout và trạng thái transaction cần thiết. Không ghi password, token, connection string nguyên văn hoặc payload nhạy cảm.

Không dùng user ID, tenant ID hoặc request ID làm metric label có cardinality cao nếu điều đó gây cạn hệ thống monitoring. Có thể dùng log/trace đã kiểm soát hoặc aggregate theo service, environment và operation.

## Thiết kế Connection pool inventory

Mỗi pool nên có bản ghi riêng theo workload và database endpoint, vì hai instance cùng service có thể dùng cấu hình hoặc principal khác nhau.

| Trường | Nội dung cần ghi |
|---|---|
| Pool ID | Định danh pool |
| Application / workload | Service, worker, function hoặc job sở hữu pool |
| Owner | Nhóm chịu trách nhiệm |
| Environment | Dev, staging, production hoặc môi trường khác |
| Database endpoint | Cluster, host reference, database và region |
| Driver / pool library | Tên và phiên bản driver/pool |
| Principal / identity | DB role, workload identity hoặc proxy identity |
| Credential source | Secret manager, IAM token, certificate hoặc proxy |
| Pool maximum / minimum | Số connection tối đa và idle tối thiểu |
| Replica / process count | Số instance/process tối đa và autoscaling ceiling |
| Connection budget | Phần quota DB được phân bổ cho workload |
| Acquire / connect timeout | Thời gian chờ lấy và mở connection |
| Queue limit | Số request chờ tối đa và hành vi khi đầy |
| Idle / max lifetime | Chính sách đóng connection nhàn rỗi hoặc quá tuổi |
| Validation / leak detection | Cách kiểm tra connection và phát hiện leak |
| Transaction / reset | Rollback, session reset và tenant context handling |
| Proxy / pooling mode | Proxy, pooler, session/transaction/statement mode |
| TLS / certificate | TLS, hostname verification, CA và rotation |
| Retry / backpressure | Retry, jitter, circuit breaker và concurrency limit |
| Metrics / audit | Active/idle/pending, wait, timeout, DB audit và alert |
| Lifecycle / evidence | Active/deprecated, config reference, test và ngày xác minh |

Không lưu secret value hoặc connection string nguyên văn trong inventory. Dùng secret reference và cấu hình đã được redaction. Ghi rõ pool được tạo một lần theo process hay theo request; đây là khác biệt quan trọng khi tính connection budget.

## Quy trình khám phá và đánh giá connection pool

### 1. Xác định phạm vi

Liệt kê database cluster, endpoint, proxy, workload, process, pod, serverless function, environment và owner. Bao gồm API runtime, worker, migration, reporting, backup, monitoring và công cụ quản trị.

### 2. Khám phá pool implementation

Đối chiếu source code, dependency, runtime configuration, deployment manifest và proxy settings để tìm nơi tạo pool. Xác định driver/library version, pool lifecycle, pool per process hay per request, và nơi credential được lấy.

### 3. Tính connection budget

Ghi pool max/min, replica ceiling, process count, autoscaling, rolling deployment và connection khác. Tính tổng kết nối tiềm năng trên toàn hệ thống; so với database limit, proxy backend limit và headroom vận hành.

### 4. Đánh giá queue và timeout

Xác minh acquire timeout, connect timeout, pending queue, idle timeout, max lifetime, validation và retry. Kiểm tra backpressure, concurrency, query timeout và hành vi khi pool/database cạn.

### 5. Đánh giá session và transaction

Rà soát mọi session state, role, schema, tenant context, temporary table, prepared statement, transaction và advisory lock. Xác minh release/reset ở cả success và exception path; kiểm tra không có trạng thái request trước rò sang request sau.

### 6. Đánh giá identity, credential và TLS

Xác định principal, secret source, token/certificate lifetime, server certificate verification, proxy identity và rotation behavior. Kiểm tra connection cũ có tồn tại sau revoke và cách drain pool.

### 7. Kiểm thử và quan sát

Dùng database thử nghiệm và workload test. Xác minh pool limit, wait timeout, leak warning, rollback, reset, tenant isolation, credential rotation, failover và reconnect backoff. Đối chiếu pool metrics với database metrics.

### 8. Ghi nhận và cập nhật inventory

Ghi pool ID, workload, endpoint, principal, library, connection budget, timeout, reset, proxy mode, TLS, owner, evidence và mức ưu tiên. Cập nhật khi thay replica, driver, pool config, proxy, credential hoặc database limit.

## Ví dụ: API đa tenant dùng PostgreSQL pool

Một API phục vụ nhiều tenant và dùng một application pool đến PostgreSQL. Mỗi request được xác thực ở tầng ứng dụng, sau đó backend xác định tenant từ principal đã xác thực. Connection được mượn từ pool, mở transaction, thiết lập tenant context cục bộ, chạy query và commit/rollback trước khi trả connection.

~~~javascript
async function listOrders(pool, authenticatedPrincipal) {
  const client = await pool.connect();
  let discardConnection = false;
  try {
    await client.query("BEGIN");
    await client.query(
      "SELECT set_config('app.current_tenant', $1, true)",
      [authenticatedPrincipal.tenantId]
    );
    const result = await client.query(
      "SELECT id, status, total FROM app.orders ORDER BY created_at DESC"
    );
    await client.query("COMMIT");
    return result.rows;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch {
      discardConnection = true;
    }
    throw error;
  } finally {
    client.release(discardConnection ? new Error("Connection state is uncertain after rollback failure") : undefined);
  }
}
~~~

Ví dụ dùng set_config với tham số thứ ba là true để giới hạn setting trong transaction PostgreSQL. Tenant ID phải được lấy từ principal đã xác thực và được backend kiểm soát. Cần có RLS policy phù hợp, quyền DB không cho caller tự vô hiệu hóa policy và transaction phải luôn kết thúc. Connection được release đúng một lần; nếu rollback thất bại, pool loại connection khỏi pool.

### Các tình huống cần xác minh

| Tình huống | Kết quả mong đợi |
|---|---|
| Tenant A mượn connection rồi trả pool | Transaction kết thúc; context của A không còn hiệu lực |
| Tenant B mượn lại cùng connection | Chỉ truy cập dữ liệu B theo principal/context mới |
| Query phát sinh exception | Rollback thành công trước khi release |
| Rollback thất bại | Connection bị loại khỏi pool |
| Request giữ connection quá lâu | Leak warning/timeout và telemetry được ghi |
| Tải tăng vượt pool max | Queue có giới hạn; request timeout hoặc backpressure có kiểm soát |
| Credential được rotate | Connection mới dùng credential mới; connection cũ được drain theo kế hoạch |
| Database failover | Connection lỗi bị loại và reconnect có backoff |

## Ưu tiên rủi ro connection pool

Các yếu tố cần xem xét khi xếp hạng:

- Tổng pool capacity có thể vượt database/proxy connection limit không?
- Pool có queue không giới hạn hoặc timeout quá dài không?
- Có connection leak, transaction dài hoặc query chậm không?
- Session state, tenant context hoặc role có được reset không?
- Nhiều tenant hoặc service dùng chung principal/connection không?
- Credential rotate/revoke nhưng connection cũ vẫn hoạt động không?
- Pool có được tạo theo request hoặc mỗi invocation serverless không?
- Retry/reconnect có thể tạo storm sau failover không?
- Proxy pooling mode có tương thích với session feature của ứng dụng không?
- Metrics có đủ để phân biệt pool exhaustion với database saturation không?

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Session/tenant state rò giữa request, quyền cũ vẫn hoạt động sau thu hồi hoặc pool gây gián đoạn database | Cô lập workload/connection liên quan, chặn truy cập sai và xử lý session/credential theo quy trình sự cố |
| Cao | Pool multiplication vượt budget, queue không giới hạn, leak hoặc transaction không được rollback | Giới hạn capacity, sửa lifecycle và bổ sung backpressure |
| Trung bình | Timeout, lifetime, reset, metrics hoặc rotation chưa đầy đủ | Hoàn thiện cấu hình và kiểm thử theo thời hạn |
| Thấp | Pool có budget, reset, timeout, identity và monitoring rõ ràng | Duy trì rà soát định kỳ |

Đây là khung tham khảo. Mức ưu tiên thực tế cần dựa trên dữ liệu, tác động availability, khả năng truy cập chéo tenant và quyền còn hiệu lực.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử nên chứng minh pool giới hạn tài nguyên và không làm lẫn trạng thái giữa các request:

- Tổng connection ở mức replica tối đa không vượt budget đã phân bổ.
- Pool không được tạo mới cho từng request nếu thiết kế yêu cầu reuse theo process.
- Khi pool đầy, pending queue và acquire timeout hoạt động đúng.
- Mọi code path trả connection trong success, exception và cancellation.
- Transaction được commit/rollback trước khi release.
- Connection lỗi hoặc rollback thất bại bị loại khỏi pool.
- Session state, role, schema, tenant context và temporary state không rò sang request tiếp theo.
- Tenant A và B dùng lại pool không thể đọc chéo dữ liệu.
- Connection pool không dùng principal có quyền rộng hơn nhiệm vụ.
- TLS xác minh certificate và hostname.
- Credential rotation làm connection mới dùng credential mới và connection cũ được drain.
- Revocation xử lý session đang mở theo policy.
- Proxy pooling mode tương thích với prepared statement, temporary object và transaction behavior.
- Failover không tạo reconnect storm; retry có backoff/jitter.
- Metrics thể hiện active, idle, pending, wait, timeout, leak và DB connection count.
- Log không chứa password, token hoặc connection string.

Dùng database thử nghiệm, dữ liệu giả lập và workload giới hạn. Không tạo tải lớn hoặc cố tình cạn connection trên production. Khi cần kiểm tra capacity, thống nhất concurrency, thời lượng, ngưỡng dừng và owner của môi trường thử nghiệm.

## Duy trì inventory theo vòng đời

Connection pool thay đổi khi ứng dụng scale, thêm worker, đổi driver, thay database proxy hoặc điều chỉnh credential. Cần cập nhật inventory khi:

- Thêm hoặc xóa API, worker, migration job hoặc serverless function.
- Thay số replica, process count, autoscaling ceiling hoặc rollout strategy.
- Thay pool library, driver, version hoặc lifecycle.
- Thay pool max/min, acquire timeout, queue, idle timeout hoặc max lifetime.
- Thay database endpoint, proxy, pooler hoặc pooling mode.
- Thay principal, secret provider, token, certificate hoặc TLS trust bundle.
- Thay session reset, transaction helper, tenant context hoặc RLS policy.
- Thay database connection limit, failover hoặc replication topology.
- Phát hiện leak, pool exhaustion, reconnect storm hoặc session state leakage.

Nên review pool config trong code review và IaC/deployment review. Theo dõi drift giữa cấu hình ứng dụng và capacity database thực tế. Khi service ngừng hoạt động, đóng pool, thu hồi principal/secret, xóa proxy mapping và xác minh không còn connection hoặc session.

Các chỉ số hữu ích gồm connection budget theo workload, số pool được tạo theo process/request, active/idle/pending, acquire wait P95/P99, timeout rate, connection creation rate, leak warning, connection age, DB max utilization, số session tồn tại sau rotation và số phát hiện tenant/session leakage.

## Những nhầm lẫn thường gặp

- **Pool max là tổng connection của ứng dụng.** Thường đó là giới hạn theo process hoặc instance; cần nhân với replica và worker.
- **Tăng pool size luôn tăng throughput.** Database có thể bão hòa CPU, I/O hoặc lock trước khi xử lý được nhiều query hơn.
- **Connection release đồng nghĩa session sạch.** Một số session state và transaction có thể còn tồn tại nếu không reset/rollback.
- **Đổi password lập tức ngắt mọi connection.** Session đã xác thực có thể tiếp tục hoạt động tùy database.
- **Pool timeout luôn là lỗi pool.** Query chậm, lock hoặc database saturation cũng có thể làm pool cạn.
- **Transaction pooling tương thích với mọi ứng dụng.** Session-level state, temporary table và prepared statement có thể không hoạt động như mong đợi.
- **Leak detection tự động sửa connection leak.** Nó thường chỉ cảnh báo; code vẫn phải release đúng cách.
- **Một pool dùng chung cho nhiều tenant luôn an toàn.** Chỉ an toàn khi session/transaction context được cô lập và reset chính xác.
- **Serverless có ít request nên không cần connection budget.** Scale-out và cold start có thể tạo connection storm.
- **TLS đã bật là đủ.** Client còn phải xác minh server certificate và hostname.
- **Proxy giảm mọi rủi ro kết nối.** Proxy thêm listener, identity mapping, pool mode và quyền quản trị cần bảo vệ.
- **Không có cảnh báo timeout nghĩa là pool khỏe.** Cần theo dõi pending, wait time, active, idle và DB saturation.

## Tự kiểm tra

1. Connection pool giải quyết vấn đề gì và tạo ra những rủi ro bảo mật nào?
2. Phân biệt application pool với database proxy/pooler.
3. Vì sao phải nhân pool max với replica và process count?
4. Pool exhaustion, connection leak và reconnect storm khác nhau thế nào?
5. Session state leakage có thể làm lộ dữ liệu tenant ra sao?
6. Vì sao transaction phải được commit/rollback trước khi release connection?
7. Rotation credential ảnh hưởng connection đang mở như thế nào?
8. Transaction pooling có thể không tương thích với những session feature nào?
9. Những metrics nào giúp phân biệt pool saturation với database saturation?
10. Những thay đổi nào cần kích hoạt rà soát lại connection pool inventory?

## Kết luận

Connection pool là lớp quản lý tài nguyên và trạng thái giữa ứng dụng với database. Quản lý an toàn cần tính tổng connection trên toàn bộ replica/process, giới hạn hàng đợi và timeout, bảo đảm mọi đường code release connection, rollback transaction và reset session state. Cần đặc biệt kiểm tra tenant context, role, credential rotation, TLS, proxy pooling mode và hành vi khi failover hoặc autoscaling. Khi pool được gắn với workload identity riêng, connection budget rõ ràng, telemetry đầy đủ và inventory được cập nhật theo vòng đời, tổ chức có thể giảm nguy cơ cạn tài nguyên, rò rỉ trạng thái và duy trì quyền truy cập database đúng phạm vi.
