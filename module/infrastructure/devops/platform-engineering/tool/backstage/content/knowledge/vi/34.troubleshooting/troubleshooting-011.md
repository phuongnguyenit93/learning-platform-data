# Xử lý migration cơ sở dữ liệu, pool kết nối và tác vụ chạy lặp

Backstage backend sử dụng cơ sở dữ liệu để lưu trạng thái của các plugin và hỗ trợ nhiều luồng xử lý như Software Catalog, Scaffolder, quyền truy cập và các tích hợp. Khi portal chạy trên nhiều Pod hoặc nhiều instance, một lỗi database có thể biểu hiện thành nhiều triệu chứng khác nhau: backend khởi động chậm, plugin không khởi tạo, API timeout, migration bị khóa, connection pool cạn hoặc scheduled task chạy trùng.

Bài học này tập trung vào ba nhóm sự cố thường liên quan chặt chẽ với nhau:

- **Database migration:** schema chưa được cập nhật, migration thất bại, chạy đồng thời hoặc bị khóa.
- **Connection pool:** backend không lấy được connection, giữ connection quá lâu, mở quá nhiều kết nối hoặc làm database quá tải.
- **Recurring task:** tác vụ định kỳ chạy lặp trên nhiều replica, chạy chồng lấn, timeout hoặc xử lý cùng một dữ liệu nhiều lần.

Mục tiêu là xác định đúng lớp lỗi, thu thập bằng chứng trước khi thay đổi trạng thái database, phục hồi dịch vụ mà không làm mất dữ liệu và thiết kế lại vận hành để sự cố không lặp lại. Các ví dụ dùng PostgreSQL, Kubernetes và Backstage backend; cần đối chiếu cấu hình với phiên bản Backstage, plugin và database driver đang triển khai.

Sau bài học, người học có thể:

- Phân biệt lỗi kết nối, pool exhaustion, lock contention, migration failure và lỗi truy vấn.
- Xác định plugin hoặc backend instance đang giữ connection và gây áp lực lên database.
- Đọc trạng thái migration, lịch sử migration và lock mà không sửa trực tiếp metadata một cách tùy tiện.
- Lập kế hoạch migration tương thích khi nhiều phiên bản Backstage chạy đồng thời.
- Tính ngân sách connection theo số replica, pool của plugin và giới hạn database.
- Chẩn đoán connection leak, idle-in-transaction, query chậm và pool timeout.
- Phân biệt scheduled task chạy local với task cần chạy duy nhất trên toàn cụm.
- Thiết kế task idempotent, có timeout, retry budget và cơ chế chống chạy chồng lấn.
- Phục hồi Backstage trên Kubernetes hoặc cloud theo runbook có kiểm soát.

## 1. Kiến trúc cần hiểu trước khi xử lý sự cố

Backstage là một portal gồm frontend và backend; backend có thể được mở rộng bằng các plugin và module. Nhiều plugin cần lưu trữ dữ liệu riêng. Trong triển khai production, database thường là PostgreSQL dùng chung ở cấp hạ tầng nhưng dữ liệu plugin có thể được tách theo database, schema hoặc namespace logic tùy cấu hình và phiên bản.

### 1.1. Những thành phần liên quan

| Thành phần | Vai trò | Dấu hiệu khi gặp sự cố database |
|---|---|---|
| Backstage backend | Khởi tạo plugin, phục vụ API và điều phối tác vụ | Startup fail, API timeout hoặc readiness fail |
| Database service/manager | Cấp database client cho plugin | Không tạo được client hoặc kết nối |
| Plugin database | Lưu trạng thái riêng của plugin | Một plugin lỗi trong khi plugin khác vẫn hoạt động |
| Knex migration | Quản lý thay đổi schema trong nhiều plugin | Migration pending, lock hoặc lỗi khi áp dụng |
| PostgreSQL | Lưu dữ liệu và quản lý transaction/connection | Too many connections, lock, slow query |
| Connection pool | Tái sử dụng connection từ backend tới database | Acquire timeout, pool đầy, connection idle |
| Scheduler/task runner | Lập lịch công việc định kỳ | Task chạy trùng, timeout hoặc không chạy |
| Kubernetes/VM platform | Chạy nhiều backend replica và restart/scale | Tăng connection đột ngột hoặc task lặp theo replica |

Không phải mọi plugin đều dùng chung một pool hoặc cùng một schema. Một số cấu hình có thể cấp connection riêng theo plugin. Khi điều tra, cần xác định pool thực tế của từng database client thay vì giả định một pool duy nhất cho toàn backend.

### 1.2. Migration thường diễn ra khi nào?

Backstage plugin có thể khai báo migration riêng. Trong nhiều backend setup, migration được kiểm tra và áp dụng khi plugin lấy database client hoặc trong quá trình plugin khởi tạo. Chi tiết phụ thuộc vào backend system, plugin và phiên bản Backstage. Vì vậy:

- Xác định plugin nào sở hữu migration.
- Xác định lifecycle hiện tại: chạy khi startup, khi khởi tạo plugin hay qua một release job riêng.
- Xác định database/schema và migration table thực tế.
- Kiểm tra có nhiều backend replica cùng khởi động và cùng yêu cầu migration không.
- Không tự giả định rằng mọi plugin đều chạy migration theo cùng một cách.

### 1.3. Vì sao sự cố thường xuất hiện lúc deploy?

Một lần rollout có thể đồng thời:

1. Tạo thêm Pod mới và mở thêm pool.
2. Khởi động plugin và kiểm tra migration.
3. Tạo kết nối mới trong khi Pod cũ vẫn phục vụ.
4. Khởi chạy recurring task ở từng replica.
5. Thay đổi query hoặc schema trong khi version cũ vẫn đang chạy.
6. Drain Pod cũ nhưng connection hoặc task chưa kết thúc.

Do đó, một rollout bị kẹt có thể là biểu hiện của database lock, pool saturation hoặc task concurrency chứ không nhất thiết là lỗi scheduler hay readiness probe.

## 2. Phân loại triệu chứng

Hãy bắt đầu bằng triệu chứng quan sát được và khoanh vùng thành phần bị ảnh hưởng.

| Triệu chứng | Nguyên nhân có thể | Bằng chứng ưu tiên |
|---|---|---|
| Backend startup treo ở bước plugin initialization | Migration chậm, lock hoặc DB không kết nối được | Startup logs, migration table, DB activity |
| Một plugin API lỗi, plugin khác bình thường | Schema/migration hoặc pool riêng của plugin | Plugin logs, schema, connection application_name |
| Nhiều API timeout cùng lúc | DB quá tải, pool cạn, network hoặc connection limit | Pool metrics, DB connections, latency |
| too many clients / connection limit | Tổng pool vượt giới hạn DB | pg_stat_activity, replica count, pool max |
| Pool acquire timeout | Không có connection rảnh hoặc query giữ connection lâu | Pool pending/used/free, query age |
| Migration báo lock | Migration khác đang chạy hoặc lần trước dừng bất thường | Migration lock table, active transaction |
| Task chạy nhiều lần | Mỗi replica đăng ký task local hoặc thiếu coordination | Task execution logs, replica identity |
| Task bị chạy chồng | Duration lớn hơn frequency hoặc không có overlap guard | Start/end time, task state |
| Database tăng CPU sau deploy | Query mới, migration hoặc task fan-out | Query stats, explain plan, task logs |
| Pod restart khi DB chập chờn | Liveness/readiness hoặc retry không phù hợp | Probe events, restart count, logs |

### 2.1. Phân biệt phạm vi ảnh hưởng

- **Một plugin:** ưu tiên kiểm tra database/schema riêng, migration và pool của plugin.
- **Toàn backend:** kiểm tra database endpoint, credentials, TLS, giới hạn connection và network.
- **Chỉ Pod mới:** kiểm tra migration/startup, config revision, pool initialization và image.
- **Chỉ Pod cũ:** kiểm tra version/schema compatibility và connection bị giữ lâu.
- **Một region/cluster:** kiểm tra network path, DNS, secret, database endpoint hoặc replica routing tại vùng đó.
- **Tác vụ định kỳ:** kiểm tra scheduler scope, số replica, overlap và idempotency.

## 3. Runbook chẩn đoán ban đầu

Trước khi sửa, lưu lại thời điểm bắt đầu, release ID, config revision, số replica, plugin bị ảnh hưởng và trạng thái database. Không restart toàn bộ backend hoặc xóa migration lock ngay khi thấy lỗi.

### 3.1. Kiểm tra backend trên Kubernetes

~~~bash
kubectl get pods -n <namespace> -l app=<backstage-label> -o wide
kubectl get deployment <backstage-deployment> -n <namespace> -o wide
kubectl describe deployment <backstage-deployment> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Đọc log từng Pod và lọc theo plugin hoặc thông báo database:

~~~bash
kubectl logs <pod-name> -n <namespace> --since=30m
kubectl logs <pod-name> -n <namespace> --previous
~~~

Nếu backend có nhiều container, chỉ rõ container. Tránh gửi secret hoặc connection string đầy đủ vào ticket/log chia sẻ.

### 3.2. Xác định release và replica

Ghi lại:

- Image digest và phiên bản Backstage.
- Danh sách plugin/module được bật.
- Config revision và secret version reference.
- Desired/ready/available replicas.
- HPA current/desired replicas.
- Thời điểm Pod mới bắt đầu khởi động.
- Pod nào đang chạy migration hoặc recurring task.

Nếu Pod mới được tạo đồng thời, pool connection có thể tăng trước khi Pod cũ bị terminate. Đối chiếu timeline rollout với connection count.

### 3.3. Kiểm tra tài nguyên

~~~bash
kubectl top pods -n <namespace>
kubectl top nodes
kubectl get hpa -n <namespace>
~~~

CPU thấp không chứng minh database khỏe. Một backend chờ connection hoặc lock có thể dùng ít CPU nhưng vẫn làm API timeout. Cần đọc cả pool metric và database activity.

## 4. Chẩn đoán database migration

Migration thay đổi cấu trúc dữ liệu để phiên bản plugin mới có thể hoạt động. Khi migration thất bại, cần biết migration đã bắt đầu chưa, có transaction đang chạy không, schema đã thay đổi một phần chưa và version cũ có còn sử dụng database đó không.

### 4.1. Kiểm tra migration history

Knex thường lưu lịch sử migration trong bảng metadata, thường có tên knex_migrations và bảng lock tương ứng knex_migrations_lock; tên/schema có thể thay đổi theo cấu hình. Một database có thể có bảng migration riêng cho từng plugin hoặc client.

Trước tiên xác định:

- Database và schema đang được plugin sử dụng.
- Tên migration table thực tế.
- Migration mới nhất đã được ghi nhận.
- Migration file nào đang pending.
- Có migration process đang chạy không.
- Có log nào cho biết migration đã fail ở bước cụ thể không.

Không sửa trực tiếp bảng migration để đánh dấu một migration là đã chạy. Thao tác đó có thể làm code tin rằng schema đã sẵn sàng dù DDL chưa hoàn tất.

### 4.2. Các nguyên nhân migration thất bại

| Nguyên nhân | Triệu chứng | Cách xác minh |
|---|---|---|
| DB credential/permission thiếu | Permission denied, authentication failed | Role grants, secret reference, DB logs |
| Schema/table đã tồn tại | Duplicate relation/column | So sánh schema thực với migration history |
| Migration lock | Chờ hoặc báo migration đang chạy | Lock table và active transaction |
| DDL chạy lâu | Startup kéo dài, lock wait | pg_stat_activity, pg_locks, query age |
| DB connection cạn | Không lấy được connection trước migration | Pool metrics và DB connection count |
| Migration không tương thích version cũ | API lỗi khi rollout mixed-version | Kiểm tra DDL và query của version cũ/mới |
| Migration không idempotent | Retry gây lỗi duplicate hoặc dữ liệu sai | Đọc migration code và trạng thái schema |
| Dung lượng/IO không đủ | Disk full, write failure, DB restart | Storage metrics và database logs |

### 4.3. Kiểm tra PostgreSQL activity

Các truy vấn sau là ví dụ đọc trạng thái. Chạy bằng role có quyền xem activity; không dùng truy vấn này để kết thúc session.

~~~sql
SELECT
  application_name,
  state,
  wait_event_type,
  wait_event,
  count(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type, wait_event
ORDER BY connections DESC;
~~~

Tìm query đang hoạt động lâu:

~~~sql
SELECT
  pid,
  usename,
  application_name,
  state,
  wait_event_type,
  wait_event,
  now() - query_start AS query_age,
  left(query, 300) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND state <> 'idle'
ORDER BY query_start
LIMIT 30;
~~~

Query text có thể chứa dữ liệu nhạy cảm. Chỉ lưu phần đã được che hoặc metadata cần thiết.

### 4.4. Kiểm tra lock

~~~sql
SELECT
  a.pid,
  a.application_name,
  a.state,
  a.wait_event_type,
  a.wait_event,
  now() - a.query_start AS query_age,
  left(a.query, 200) AS query_sample
FROM pg_stat_activity a
WHERE a.wait_event_type = 'Lock'
ORDER BY a.query_start;
~~~

Để xem quan hệ blocker/waiter, có thể dùng pg_blocking_pids(pid):

~~~sql
SELECT
  pid AS waiting_pid,
  pg_blocking_pids(pid) AS blocking_pids,
  application_name,
  now() - query_start AS wait_age,
  left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;
~~~

Nếu phiên bản PostgreSQL cũ không hỗ trợ hàm/biểu thức dùng trong ví dụ, điều chỉnh theo phiên bản đang chạy. Mục tiêu là xác định session chờ và session chặn; chưa đủ bằng chứng thì không terminate session.

### 4.5. Migration lock bị giữ

Một migration có thể bị gián đoạn khi Pod bị kill, node mất kết nối hoặc process timeout. Lock record có thể còn tồn tại tùy transaction và cơ chế migration.

Quy trình:

1. Xác định Pod/process đã khởi chạy migration.
2. Kiểm tra process đó còn hoạt động hay không.
3. Kiểm tra DB transaction và lock đang tồn tại.
4. Đọc log migration để xác định bước cuối thành công.
5. Xác minh schema thực tế và migration history.
6. Chỉ giải phóng lock bằng cơ chế được migration framework hỗ trợ sau khi chắc chắn không còn migration owner đang chạy.
7. Chạy lại theo quy trình release đã kiểm thử.

Không xóa row trong knex_migrations_lock chỉ để unblock startup. Nếu migration process còn chạy, việc xóa lock có thể cho phép một migration thứ hai chạy đồng thời và làm hỏng schema.

### 4.6. Migration đã thay đổi schema một phần

Một số DDL trong PostgreSQL có thể chạy trong transaction, nhưng không phải mọi thao tác hoặc mọi migration đều có cùng semantics. Migration có thể gồm nhiều bước, gọi external API hoặc thực hiện backfill dài.

Trước khi retry:

- So sánh schema thực tế với trạng thái trước/sau từng bước.
- Xác định thao tác nào đã commit.
- Xác định migration có thể chạy lại an toàn không.
- Xác định có cần repair/backfill riêng không.
- Sao lưu hoặc xác nhận point-in-time recovery trước thay đổi nguy hiểm.

Không tự động chạy lại migration nếu không biết nó có idempotent hay không.

## 5. Thiết kế migration an toàn khi deploy nhiều replica

Trong Rolling Update hoặc Blue-Green, version cũ và mới có thể cùng truy cập database. Migration phải bảo đảm cả hai version hoạt động trong khoảng thời gian chuyển tiếp.

### 5.1. Expand-and-contract

Một quy trình an toàn thường chia thành ba pha:

**Expand**

- Thêm bảng/cột/index mới theo cách không phá vỡ version cũ.
- Giữ nguyên field và contract cũ.
- Tạo index theo cách phù hợp với tải production.

**Migrate/Deploy**

- Deploy code có thể đọc schema cũ và mới.
- Backfill dữ liệu theo batch, có checkpoint và rate limit.
- Nếu dual-write, có cơ chế reconcile và phát hiện divergence.
- Chuyển read path bằng flag sau khi dữ liệu mới đủ tin cậy.

**Contract**

- Xác minh không còn instance/plugin/job dùng field cũ.
- Dừng dual-write và theo dõi đủ thời gian.
- Xóa field/index cũ trong release riêng.

Không gộp expand và destructive contract vào cùng một release nếu version cũ còn chạy.

### 5.2. Index và DDL dài

Tạo index trên bảng lớn có thể giữ lock hoặc tiêu tốn IO. Với PostgreSQL, CREATE INDEX CONCURRENTLY có thể giảm blocking so với tạo index thông thường nhưng có các giới hạn riêng, ví dụ không chạy bên trong transaction block và có thể để lại index invalid nếu thất bại. Chỉ dùng khi migration framework và quy trình release hỗ trợ.

Đo:

- Kích thước bảng/index.
- Thời gian DDL ở staging với dữ liệu tương đương.
- Lock mode và thời gian lock.
- WAL, replication lag và disk headroom.
- Tác động tới query latency.

### 5.3. Backfill dữ liệu

Backfill cần:

- Chạy theo batch giới hạn.
- Có checkpoint để resume.
- Có idempotency.
- Có throttle theo DB load và replication lag.
- Có metric tiến độ và số bản ghi lỗi.
- Có cách dừng an toàn.
- Có reconciliation trước khi chuyển read path.

Không chạy backfill toàn bảng trong startup của từng backend replica. Dùng một job được điều phối riêng hoặc cơ chế migration được kiểm soát.

### 5.4. Migration ownership

Mỗi migration nên có owner/plugin, mục đích, thời gian dự kiến, lock/transaction behavior, compatibility note và recovery plan. Tránh để nhiều service hoặc plugin cùng sửa một bảng mà không có contract và ownership rõ.

## 6. Chẩn đoán connection pool

Pool giữ một số connection mở và tái sử dụng chúng thay vì mở kết nối mới cho mọi request. Pool quá nhỏ làm request chờ; pool quá lớn làm database cạn connection hoặc tăng contention.

### 6.1. Triệu chứng pool exhaustion

- API latency tăng dù CPU backend thấp.
- Log báo timeout khi acquire connection.
- Pending acquire tăng và free connection bằng 0.
- Query duration bình thường nhưng request vẫn chậm trước khi query bắt đầu.
- Database connection count đạt gần giới hạn.
- Khi scale backend replica, DB bắt đầu từ chối kết nối.

### 6.2. Tính ngân sách connection

Ước lượng connection tối đa:

\[
C_{total}\approx R\times\sum_{p=1}^{P}PoolMax_p+C_{other}
\]

Trong đó:

- \(R\): số backend replica tối đa (kể cả surge trong rollout).
- \(P\): số pool/database client có thể tồn tại trên mỗi replica.
- \(PoolMax_p\): max connection của pool \(p\).
- \(C_{other}\): migration job, scheduled worker, admin, monitoring và service khác.

Đây là upper bound lập kế hoạch; thực tế còn phụ thuộc plugin nào khởi tạo database client và pool sharing. Phải kiểm tra cấu hình thật, không nhân số plugin một cách máy móc nếu chúng dùng chung client.

Ví dụ: 4 replica, mỗi replica có hai pool độc lập với max lần lượt 8 và 5, cộng 12 connection dành cho job/monitoring:

\[
C_{total}\approx4\times(8+5)+12=64
\]

Nếu rollout tạo thêm 2 replica surge, mức dự kiến có thể lên:

\[
C_{surge}\approx6\times13+12=90
\]

Database cần chừa headroom cho quản trị, failover, backup và các workload khác. Không cấu hình pool max bằng toàn bộ max_connections.

### 6.3. Pool nhỏ hay pool lớn?

| Điều chỉnh | Lợi ích | Rủi ro |
|---|---|---|
| Tăng pool max | Giảm thời gian chờ nếu DB còn capacity | Tăng connection, memory và contention ở DB |
| Giảm pool max | Bảo vệ DB, giảm số connection | Request queue lâu hơn nếu concurrency cao |
| Tăng backend replicas | Tăng khả năng xử lý request | Nhân số pool và scheduled task |
| Giảm replicas | Giảm connection tổng | Giảm app capacity và có thể tăng latency |
| Dùng PgBouncer | Multiplex client connection tùy pooling mode | Session semantics, prepared statement và transaction behavior cần kiểm tra |

Pool là một phần của capacity end-to-end. Tăng pool không làm database xử lý query nhanh hơn nếu bottleneck là CPU, lock, IO hoặc query plan.

### 6.4. Các metric cần theo dõi

Theo dõi ở cả backend và database:

- Pool used/free/pending.
- Acquire wait duration và acquire timeout count.
- Connection creation/destruction rate.
- Query duration và transaction duration.
- Active/idle/idle-in-transaction connections.
- Database max connection usage.
- Lock wait, deadlock và slow query.
- Backend request concurrency và queue.

Nếu framework không expose pool metrics mặc định, thêm instrumentation tại database client hoặc pool wrapper theo cách tương thích với Backstage version. Không suy luận pool exhaustion chỉ từ số connection trong PostgreSQL.

## 7. Tìm connection leak và query giữ connection lâu

Connection leak thường xảy ra khi code lấy connection/transaction nhưng không giải phóng trong mọi nhánh thành công/lỗi. Một số trường hợp không phải leak thật mà là transaction chạy lâu, query chậm hoặc task giữ connection trong lúc gọi external API.

### 7.1. Dấu hiệu

- Số connection active tăng dần theo thời gian.
- Pool used không trở về baseline sau khi traffic giảm.
- idle in transaction tồn tại lâu.
- Một plugin có nhiều connection hơn các plugin khác.
- Sự cố xuất hiện sau một code path hoặc scheduled task mới.

### 7.2. Nguyên nhân thường gặp

- Không commit/rollback transaction trong finally.
- Await external API trong khi giữ transaction.
- Cursor/stream không được đóng.
- Query không có timeout.
- Task chạy đồng thời và giữ nhiều connection.
- Retry tạo nhiều transaction chờ.
- Backend process bị treo nhưng connection vẫn được DB giữ.

### 7.3. Nguyên tắc xử lý trong code

~~~typescript
async function updateCatalogEntity(db, entity) {
  const trx = await db.transaction();
  try {
    await trx("entities")
      .where({ entity_id: entity.id })
      .update({ data: entity.data });
    await trx.commit();
  } catch (error) {
    await trx.rollback();
    throw error;
  }
}
~~~

Đây là ví dụ minh họa lifecycle transaction. Trong code thực tế, ưu tiên helper/transaction API của database client đang dùng và bảo đảm rollback không che mất lỗi gốc. Không thực hiện network call lâu hoặc xử lý file lớn bên trong transaction nếu không cần.

### 7.4. Kiểm tra idle transaction

~~~sql
SELECT
  pid,
  application_name,
  usename,
  state,
  now() - xact_start AS transaction_age,
  now() - state_change AS state_age,
  wait_event_type,
  wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND state = 'idle in transaction'
ORDER BY xact_start;
~~~

Một session idle in transaction có thể giữ lock và ngăn vacuum cleanup. Xác định owner và request/task liên quan trước khi terminate.

### 7.5. Khi nào terminate connection?

Chỉ xem xét pg_cancel_backend hoặc pg_terminate_backend khi:

- Đã xác định PID và owner.
- Đã hiểu transaction có thể rollback hay side effect nào đã xảy ra.
- Đã đánh giá tác động đến request/task.
- Có approval theo quy trình incident.
- Có kế hoạch xác minh sau khi terminate.

Ưu tiên cancel query trước khi terminate session nếu phù hợp. Không terminate tất cả connection idle hoặc tất cả session của một plugin để giải phóng pool; thao tác rộng có thể gây reconnect storm.

## 8. Điều tra recurring task chạy lặp

Backstage backend có thể đăng ký scheduled task để đồng bộ catalog, kiểm tra tích hợp hoặc chạy công việc định kỳ. Khi backend có nhiều replica, cần hiểu task được đăng ký ở scope nào.

### 8.1. Local và global scope

Task local thường chạy trên mỗi backend instance đã đăng ký task. Khi có 4 replica, cùng một task local có thể chạy 4 lần theo lịch. Task global được thiết kế để chỉ có một execution trong phạm vi backend cluster theo cơ chế coordination mà scheduler hỗ trợ.

API và semantics cụ thể của scheduler có thể thay đổi theo phiên bản Backstage và package đang dùng. Kiểm tra phiên bản @backstage/backend-tasks, cấu hình scheduler và tài liệu API tương ứng trước khi thay scope.

### 8.2. Triệu chứng duplicate task

- Log cùng task name xuất hiện gần như cùng thời điểm ở nhiều Pod.
- Catalog refresh hoặc import chạy nhiều lần.
- DB query/QPS tăng theo số replica.
- External API rate limit bị chạm.
- Nhiều job cùng xử lý một entity hoặc gửi thông báo trùng.
- Task duration tăng và các lần chạy chồng lấn.

### 8.3. Kiểm tra task identity

Mỗi lần chạy nên ghi:

- Task name và task execution ID.
- Backend instance/Pod identity.
- Scheduler scope.
- Scheduled time, actual start và end time.
- Duration, outcome và retry count.
- Batch/checkpoint hoặc resource range được xử lý.
- Lock/lease owner nếu dùng distributed coordination.

Không dùng tên task làm execution ID vì nhiều lần chạy sẽ có cùng tên.

### 8.4. Scheduler global không thay thế idempotency

Global scope giảm khả năng nhiều replica chạy cùng task theo scheduler contract, nhưng không bảo đảm tuyệt đối mọi side effect chỉ xảy ra một lần. Process có thể mất kết nối sau khi gửi request nhưng trước khi ghi nhận hoàn tất; scheduler có thể retry hoặc lease hết hạn.

Thiết kế task theo hướng **at-least-once safe**:

- Idempotency key theo task và resource.
- Upsert hoặc compare-and-set thay vì insert mù.
- Checkpoint theo batch.
- Unique constraint cho side effect quan trọng.
- Outbox/inbox hoặc deduplication cho event.
- Retry có backoff và giới hạn.

### 8.5. Task overlap

Nếu task chạy 20 phút nhưng frequency là 10 phút, lần kế tiếp có thể bắt đầu trước khi lần trước kết thúc nếu scheduler/task runner không chặn overlap. Chọn một hoặc kết hợp:

- Frequency lớn hơn duration dự kiến có margin.
- Timeout phù hợp với công việc.
- Overlap guard/lease.
- Batch nhỏ có checkpoint.
- Hủy hoặc bỏ qua lần chạy nếu lần trước vẫn active.

Không đặt timeout quá ngắn chỉ để ngăn overlap; task bị terminate giữa batch có thể tạo trạng thái dở dang nếu không idempotent.

### 8.6. Ví dụ scheduled task

~~~typescript
const taskRunner = scheduler.createScheduledTaskRunner({
  frequency: { minutes: 30 },
  timeout: { minutes: 10 },
  initialDelay: { seconds: 20 },
  scope: "global",
});

await taskRunner.run({
  id: "catalog-reconciliation",
  fn: async () => {
    await reconcileCatalogInBatches();
  },
});
~~~

Ví dụ minh họa API theo một số phiên bản Backstage; xác minh signature, enum scope và lifecycle registration trong package đang cài. Task function vẫn cần idempotency, checkpoint và metric. Không đặt scope global rồi mặc định rằng side effect bên ngoài đã exactly-once.

## 9. Scheduled task và Kubernetes CronJob

Một số công việc phù hợp với scheduler trong Backstage; công việc độc lập, dài hoặc cần resource riêng có thể phù hợp với Kubernetes CronJob hay hệ thống queue.

### 9.1. Khi dùng Backstage scheduler

Phù hợp khi task:

- Gắn chặt với plugin/backend lifecycle.
- Dùng service hoặc database client của plugin.
- Cần lịch chạy trong cùng runtime.
- Có thể dùng scheduler coordination đã được cấu hình.

### 9.2. Khi dùng Kubernetes CronJob

Phù hợp khi task:

- Có thể đóng gói thành process/job riêng.
- Cần resource limit và lifecycle độc lập.
- Cần lịch và retry do Kubernetes điều phối.
- Có thể truy cập database/API bằng identity riêng.

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: backstage-catalog-audit
  namespace: developer-portal
spec:
  schedule: "17 * * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 900
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: audit
              image: registry.example.test/backstage-maintenance@sha256:REPLACE_WITH_DIGEST
              args: ["catalog-audit"]
              resources:
                requests:
                  cpu: 100m
                  memory: 256Mi
                limits:
                  cpu: 500m
                  memory: 512Mi
~~~

Thay image digest và command bằng artifact đã kiểm thử. concurrencyPolicy Forbid ngăn một CronJob tạo Job mới khi Job trước của cùng CronJob vẫn active trong phạm vi controller; nó không chống trùng side effect do Job retry, controller outage hoặc một CronJob khác. Logic vẫn phải idempotent.

### 9.3. Không chạy cùng một lịch ở hai nơi

Nếu vừa đăng ký task trong Backstage vừa tạo CronJob cho cùng công việc, có thể có hai scheduler độc lập. Ghi rõ system of record cho lịch chạy và tắt cơ chế còn lại. Trước khi chuyển lịch, xử lý lần chạy đang hoạt động và xác minh checkpoint.

## 10. Phục hồi theo từng loại sự cố

### 10.1. Database không kết nối được

1. Xác định endpoint, DNS, port, TLS và network path từ backend tới DB.
2. Kiểm tra secret reference và credential rotation; không in password.
3. Kiểm tra DB health, failover event, maintenance và connection limit.
4. Xem backend retry có exponential backoff và jitter không.
5. Khôi phục network/credential/DB theo runbook hạ tầng.
6. Chỉ restart backend theo từng batch nếu connection cũ không tự phục hồi.
7. Xác minh API, pool và plugin health.

### 10.2. Too many connections

1. Đo connection theo application_name/user/database.
2. So sánh với replica count và tổng pool max.
3. Kiểm tra surge Pod, autoscaler và task worker.
4. Xác định idle, active và idle-in-transaction.
5. Giảm concurrency hoặc scale backend theo kế hoạch nếu DB đang quá tải.
6. Điều chỉnh pool max chỉ sau khi tính lại ngân sách tổng.
7. Cân nhắc PgBouncer nếu phù hợp driver và transaction semantics.
8. Theo dõi connection count sau phục hồi.

### 10.3. Migration bị treo

1. Pause rollout nếu Pod mới tiếp tục khởi chạy và tạo thêm migration attempts.
2. Xác định migration owner và active DB session.
3. Kiểm tra lock, DDL duration, disk/IO và schema state.
4. Xác minh Pod/process cũ có còn thực thi migration không.
5. Đánh giá transaction/partial changes.
6. Dùng migration framework/runbook để resume hoặc repair.
7. Xác minh migration history và schema thực tế trước khi resume rollout.

### 10.4. Recurring task chạy trùng

1. Ghi task ID, Pod identity, scope và timestamps.
2. Tạm dừng promotion hoặc ngừng registration ở replica dư thừa theo cách có kiểm soát.
3. Xác định side effect đã xảy ra và resource bị xử lý trùng.
4. Reconcile dữ liệu bằng idempotency key/checkpoint.
5. Chuyển sang global coordination hoặc một scheduler duy nhất nếu phù hợp.
6. Xác minh không còn overlap và metric trở lại bình thường.

### 10.5. Task timeout và backlog

1. Đo task duration, frequency và queue/backlog.
2. Tìm batch hoặc dependency chậm.
3. Kiểm tra pool wait và DB lock.
4. Giảm batch size hoặc concurrency.
5. Thêm checkpoint để resume.
6. Tăng timeout chỉ khi công việc có giới hạn và đã đo.
7. Không tăng replica task worker nếu database đang là bottleneck.

## 11. Cấu hình và triển khai an toàn

### 11.1. Ví dụ cấu hình PostgreSQL

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: ${POSTGRES_DB}
      ssl:
        rejectUnauthorized: true
    pool:
      min: 2
      max: 10
~~~

Đây là ví dụ cấu hình khái niệm. Kiểm tra config schema của phiên bản Backstage và database client đang dùng; cách khai báo TLS/SSL và pool có thể khác theo driver hoặc managed database. Dùng secret manager/Secret để cung cấp password, không commit secret vào repository.

### 11.2. Readiness và startup

Readiness của backend nên phản ánh khả năng phục vụ các API cần thiết, nhưng không nên làm mọi replica NotReady chỉ vì một tác vụ nền tùy chọn tạm lỗi. Startup probe cần đủ thời gian cho plugin initialization và migration đã được thiết kế chạy trong startup.

Không tăng probe timeout để che giấu migration treo. Nếu migration là bước release riêng, readiness cần phản ánh trạng thái schema compatibility và deployment workflow phải bảo đảm migration hoàn tất trước khi mở traffic tới code cần schema mới.

### 11.3. Rolling Update và connection surge

Khi deploy:

- Tính pool budget theo maxReplicas + maxSurge.
- Chừa connection cho migration job, task và admin.
- Giữ Pod cũ đủ lâu để drain request/task.
- Không để mọi replica cùng reconnect đồng thời sau DB failover.
- Dùng exponential backoff và jitter.
- Kiểm tra task global coordination trong mixed-version window.

### 11.4. Pre-deploy migration

Nếu plugin/framework hỗ trợ chạy migration qua backend initialization, hiểu rõ cách nó xử lý concurrency và lock. Nếu dùng migration job riêng:

1. Job phải dùng cùng artifact/migration bundle đã pin.
2. Chỉ có một migration owner tại một thời điểm.
3. Có quyền DB tối thiểu cần thiết.
4. Có timeout, logs và trạng thái rõ.
5. Migration tương thích với version đang chạy.
6. Backend mới chỉ nhận traffic khi schema gate đạt.

Không tạo một migration job riêng nếu Backstage/plugin đã tự chạy cùng migration mà chưa tắt/điều phối cơ chế cũ; điều này có thể gây hai migration owner.

## 12. Quan sát và cảnh báo

Một dashboard tốt cần ghép metric backend, pool, database và task trên cùng timeline.

### 12.1. Backend

- Request rate, error rate và p95/p99 latency.
- Startup duration và readiness transition.
- Pod restart/OOM/CPU throttling.
- Plugin initialization duration.
- Release ID, image digest và config revision.

### 12.2. Connection pool

- Active/idle/free/pending connection.
- Acquire wait p95/p99.
- Acquire timeout count.
- Connection create/destroy rate.
- Transaction duration và query duration.
- Pool metrics theo plugin/database client nếu có.

### 12.3. Database

- Total connections so với max_connections.
- Active, idle, idle-in-transaction.
- Lock wait, deadlock và long-running transaction.
- CPU, memory, IO, disk free và replication lag.
- Slow query và query plan thay đổi.
- Migration history/lock state.

### 12.4. Recurring task

- Task execution count theo task name/scope/instance.
- Start/end/duration và outcome.
- Missed schedule, retry, timeout và overlap.
- Task backlog/checkpoint.
- Duplicate side effect hoặc dedupe count.
- Last successful run và age.

### 12.5. Cảnh báo nên dựa trên hành vi

Ví dụ:

- Pool pending tăng liên tục và acquire timeout vượt ngưỡng.
- Database connection usage tiến gần budget đã phân bổ.
- Idle-in-transaction kéo dài.
- Migration chưa hoàn tất vượt thời gian dự kiến.
- Task chạy đồng thời trên nhiều replica khi được thiết kế global.
- Task chưa có lần thành công trong SLA.
- Queue/backlog tăng trong khi throughput giảm.

Đặt threshold dựa trên baseline và SLO. Không dùng một ngưỡng connection cố định cho mọi môi trường.

## 13. Runbook production: migration, pool và recurring task

### 13.1. Containment

1. Mở incident, ghi release ID và thời điểm.
2. Xác định phạm vi plugin/API/task bị ảnh hưởng.
3. Pause rollout hoặc ngừng tăng replica nếu điều đó đang làm tăng connection pressure.
4. Giữ một số backend healthy phục vụ nếu SLO cho phép.
5. Không xóa migration lock, không drop schema và không terminate hàng loạt session.
6. Bảo toàn log, task execution ID và DB evidence.

### 13.2. Triage

1. Nếu connection refused: kiểm tra network, TLS, credential và DB availability.
2. Nếu pool acquire timeout: kiểm tra pool used/pending và DB activity.
3. Nếu migration lock: xác định migration owner, transaction và schema state.
4. Nếu task duplicate: so sánh scope, instance ID và execution ID.
5. Nếu task chậm: kiểm tra overlap, DB query, dependency và batch size.
6. Nếu chỉ một plugin lỗi: xác minh DB/schema/config của plugin đó.

### 13.3. Recovery

1. Khôi phục DB/network/credential hoặc giải phóng bottleneck có owner.
2. Resume/repair migration bằng công cụ và quy trình được hỗ trợ.
3. Điều chỉnh pool/concurrency theo budget.
4. Đưa recurring task về một scheduler/coordination model rõ.
5. Resume rollout từng batch.
6. Chạy smoke test cho Software Catalog, Scaffolder và các plugin bị ảnh hưởng.
7. Xác minh task không chạy trùng và last-success timestamp cập nhật.

### 13.4. Verification

- Schema version đúng và migration history khớp schema thực.
- Không còn migration lock không có owner.
- Connection usage dưới budget với headroom.
- Pool pending/acquire timeout trở về baseline.
- API latency/error đạt SLO.
- Scheduled task có một execution theo scope dự kiến.
- Task idempotency/reconciliation không báo duplicate bất thường.
- Pod mới và cũ tương thích trong thời gian rollout.
- Backup/PITR và audit evidence được lưu.

## 14. Bài thực hành: mô phỏng sự cố trong Backstage

Thực hiện trên môi trường local/staging có database thử nghiệm. Không chạy migration phá hủy hoặc terminate connection trên production.

### Phần A — Migration

1. Xác định database client, plugin database và migration mechanism của Backstage lab.
2. Ghi migration history và schema hiện tại.
3. Tạo một migration additive đơn giản trong plugin thử nghiệm.
4. Deploy một replica và quan sát log migration.
5. Tăng backend lên nhiều replica và quan sát việc khởi tạo database client.
6. Mô phỏng migration chậm hoặc lỗi trong môi trường disposable.
7. Đọc pg_stat_activity, lock và migration metadata.
8. Khôi phục schema/migration state theo cách framework hỗ trợ.

### Phần B — Connection pool

1. Ghi pool min/max và số backend replica.
2. Tính connection budget ở trạng thái bình thường và lúc surge.
3. Tạo tải đọc có kiểm soát trong staging.
4. Theo dõi pool pending, acquire wait và DB connection.
5. Mô phỏng query chậm hoặc giữ transaction trong lab.
6. Phân biệt pool wait với query execution time.
7. Điều chỉnh concurrency/pool theo capacity và chạy lại.

### Phần C — Recurring task

1. Tạo một task định kỳ chỉ ghi log execution ID và Pod identity.
2. Chạy backend với hai replica.
3. Quan sát task scope local và xác nhận số execution dự kiến.
4. Chuyển sang scope global theo API của phiên bản đang dùng.
5. Mô phỏng task chạy lâu hơn frequency.
6. Thêm overlap guard/checkpoint/idempotency cho task.
7. Restart một replica trong khi task đang chạy và quan sát recovery.
8. Xác minh task không tạo side effect trùng.

### Bảng ghi nhận

| Kịch bản | Replica | Migration/task state | Pool/DB metric | Triệu chứng | Quyết định |
|---|---:|---|---|---|---|
| Baseline | … | … | … | … | … |
| Startup/migration | … | … | … | … | … |
| Pool pressure | … | … | … | … | … |
| Local task | … | … | … | … | … |
| Global task | … | … | … | … | … |
| Recovery | … | … | … | … | … |

### Tiêu chí hoàn thành

- Xác định được plugin/database sở hữu migration.
- Phân biệt migration lock với database connection failure.
- Tính được connection budget khi có surge replica.
- Chỉ ra được bằng chứng của pool exhaustion hoặc connection leak.
- Giải thích được vì sao local recurring task có thể chạy trên mỗi replica.
- Thiết kế task idempotent và chống overlap.
- Phục hồi migration/task bằng quy trình có kiểm soát.
- Chứng minh API và task hoạt động ổn định sau recovery.

## 15. Những thao tác nguy hiểm cần tránh

| Thao tác | Vì sao nguy hiểm | Thay thế an toàn |
|---|---|---|
| Xóa migration lock ngay | Có thể còn migration owner đang chạy | Xác minh process/transaction rồi dùng framework recovery |
| Sửa migration history thủ công | Schema và history có thể lệch | Repair theo migration code và schema evidence |
| Drop/recreate plugin schema | Có thể mất catalog/task/config data | Backup, restore plan và migration tương thích |
| Tăng pool max không tính toán | Có thể vượt DB connection limit | Tính tổng pool theo replica/surge/plugin |
| Restart tất cả backend | Reconnect storm và task/migration chạy lại | Roll theo batch, giới hạn concurrency |
| Terminate mọi idle session | Có thể cắt transaction hợp lệ hoặc gây reconnect spike | Xác định owner và session cụ thể |
| Chạy task trên mọi replica | Duplicate side effect và tăng DB load | Global coordination hoặc scheduler duy nhất |
| Tăng task frequency khi backlog cao | Làm backlog và pool pressure nặng hơn | Giảm batch, throttle và xử lý bottleneck |
| Retry vô hạn | Khuếch đại tải và làm lỗi kéo dài | Backoff, jitter, retry budget và dead-letter |

## 16. Checklist vận hành

### Trước migration

- [ ] Xác định plugin, database/schema và migration owner.
- [ ] Đọc migration code và đánh giá lock/transaction behavior.
- [ ] Kiểm tra backup/PITR và khả năng restore.
- [ ] Kiểm tra tương thích với version cũ còn chạy.
- [ ] Đo thời gian trên dữ liệu staging tương đương.
- [ ] Chỉ có một migration owner theo cơ chế đã chọn.
- [ ] Có plan pause, resume và repair.

### Trước scale hoặc rollout

- [ ] Tính tổng connection budget gồm surge replicas và job.
- [ ] Pool max không vượt phần DB capacity đã phân bổ.
- [ ] Có headroom cho failover/admin/monitoring.
- [ ] Retry có backoff và jitter.
- [ ] Startup/readiness không che giấu migration bị treo.
- [ ] Task scope và replica behavior đã được xác minh.
- [ ] Pod drain không cắt task/transaction không an toàn.

### Trước recurring task

- [ ] Chọn local/global scope đúng mục tiêu.
- [ ] Xác định một nguồn điều phối lịch chạy.
- [ ] Có execution ID, owner và metric.
- [ ] Task idempotent hoặc có deduplication.
- [ ] Có checkpoint cho batch dài.
- [ ] Timeout phù hợp và overlap được kiểm soát.
- [ ] Retry có giới hạn và backoff.
- [ ] Side effect có reconciliation/compensation khi cần.

### Sau phục hồi

- [ ] Migration history khớp schema thực tế.
- [ ] Không còn lock hoặc transaction bất thường.
- [ ] Pool pending/acquire wait trở về baseline.
- [ ] DB connection usage còn headroom.
- [ ] Software Catalog và plugin API chính hoạt động.
- [ ] Recurring task có last-success mới và không duplicate.
- [ ] SLO ổn định qua bake window.
- [ ] Incident evidence và follow-up được lưu.

**Nguyên tắc vận hành:** migration cần một owner và schema tương thích trong giai đoạn nhiều version cùng chạy; connection pool cần được tính trên toàn bộ replica/plugin/job; recurring task cần scope, idempotency và overlap control rõ ràng. Khi xảy ra sự cố, hãy tìm migration owner, pool pressure và task execution evidence trước khi restart, xóa lock hoặc thay đổi dữ liệu.
