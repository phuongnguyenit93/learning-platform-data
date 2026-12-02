# Điều tra lock, wait, connection và giới hạn tài nguyên

Ứng dụng có thể timeout khi CPU database vẫn thấp. Số kết nối có thể tăng vì một transaction giữ lock, khiến các request phía sau không trả connection về pool. Một connection pool hết chỗ cũng có thể làm request chờ trước khi SQL được gửi tới database.

Vì vậy, khi database chậm, câu hỏi đầu tiên không phải luôn là “cần tăng CPU bao nhiêu?”. Cần xác định hoạt động đang chờ ở đâu, ai giữ tài nguyên và giới hạn nào thực sự bị chạm.

Bài học thuộc phần **Cơ sở dữ liệu** trong chương trình học Datadog. Bạn sẽ phối hợp Database Monitoring, integration metrics, metrics hạ tầng, APM và logs để điều tra lock, waits, connections cùng các giới hạn tài nguyên.

Ví dụ SQL sử dụng PostgreSQL 18 và chỉ đọc trạng thái. Với engine khác, giữ phương pháp điều tra nhưng dùng đúng views, wait types và khả năng Datadog hỗ trợ cho engine đó.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt lock được giữ bình thường với lock đang gây blocking.
- Đọc waits theo loại thay vì coi mọi wait là cùng một vấn đề.
- Phân biệt connection được mở, session đang chạy SQL và connection đang được ứng dụng mượn.
- Xác định waiter, blocker trực tiếp và điểm đầu của chuỗi blocking.
- Kiểm tra tổng connection budget khi ứng dụng scale hoặc rollout.
- Đối chiếu CPU, memory, storage, I/O và các giới hạn cấu hình.
- Xây dựng kết luận có timeline, phạm vi và bằng chứng trước khi chọn cách xử lý.

Bài học tập trung vào điều tra. Những thay đổi như kết thúc session, đổi timeout hoặc tăng giới hạn cần một quyết định vận hành dựa trên tác động đã xác định.

## 2. Một request có thể chờ ở nhiều lớp

```mermaid
flowchart LR
    R[Request hoặc tác vụ] --> Q[Chờ thread hoặc hàng đợi ứng dụng]
    Q --> P[Chờ connection pool]
    P --> N[Kết nối và truyền dữ liệu]
    N --> D[Database nhận lệnh]
    D --> L[Lock, I/O, CPU hoặc hoạt động nội bộ]
    L --> O[Trả kết quả và hoàn tất transaction]
```

Các lớp có thể tạo ra triệu chứng tương tự:

| Điểm chờ | Triệu chứng có thể thấy |
|---|---|
| Pool ứng dụng | Request chậm nhưng database chưa nhận query tương ứng |
| Tạo kết nối | Lỗi connect, xác thực, mạng hoặc giới hạn connection |
| Lock | Query tồn tại nhưng phải đợi hoạt động khác |
| I/O | Query chờ đọc/ghi hoặc đường lưu trữ không đáp ứng |
| CPU | Nhiều hoạt động tranh năng lực xử lý |
| Client nhận dữ liệu | Database chờ phía client trong một trạng thái cụ thể |
| Transaction chưa kết thúc | Tài nguyên có thể tiếp tục bị giữ sau khi statement đã xong |

Đừng dùng một metric chung về latency để suy ra lớp chờ. Hãy tìm bằng chứng cho từng đoạn.

Một database span trong APM cũng cần được hiểu theo instrumentation cụ thể. Không mặc định nó bao phủ toàn bộ thời gian chờ lấy connection ở pool.

## 3. Xác định phạm vi trước khi mở biểu đồ

Ghi một bộ thông tin cố định:

```text
Sự cố:
Môi trường:
Database engine/version:
Database instance:
Writer hoặc replica:
Ứng dụng và phiên bản:
Khoảng thời gian, múi giờ:
Triệu chứng:
Thay đổi gần thời điểm sự cố:
```

Ví dụ:

> Checkout production bắt đầu timeout từ 10:12 đến 10:18 trên writer A sau một lần rollout.

Phạm vi này giúp tránh so CPU của replica B với query đang chờ trên writer A.

Trên Datadog, bắt đầu từ database instance cụ thể rồi xem các phần dữ liệu liên quan. Trang Database Hosts cung cấp các góc nhìn như metrics, active connections, blocking queries và calling services theo engine và cấu hình được hỗ trợ. [Exploring Database Hosts](https://docs.datadoghq.com/database_monitoring/database_hosts/).

Không phải mọi tab hoặc trường đều có ở mọi engine. Nếu thiếu, xác nhận khả năng và cấu hình trước khi coi đó là bằng chứng “không có blocking”.

## 4. Lock là cơ chế bình thường; blocking kéo dài mới cần ngữ cảnh

Database dùng locks để điều phối truy cập đồng thời. Sự tồn tại của nhiều locks không tự chứng minh hệ thống bị nghẽn.

Trong PostgreSQL, các lock modes có quy tắc xung đột khác nhau. Những locks tương thích có thể cùng tồn tại; yêu cầu xung đột phải chờ. Deadlock là trường hợp có vòng phụ thuộc chờ, khác với một chuỗi chờ chưa tạo vòng. [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

### 4.1. Phân biệt ba câu hỏi

| Câu hỏi | Ý nghĩa |
|---|---|
| Có bao nhiêu locks đang được giữ? | Quy mô hoạt động khóa hiện tại |
| Có bao nhiêu yêu cầu chưa được cấp lock? | Dấu hiệu đang có hoạt động chờ |
| Ai chặn ai và trong bao lâu? | Bằng chứng trực tiếp để điều tra tác động |

Một biểu đồ tổng locks tăng có thể đơn giản phản ánh workload tăng. Cần xem trạng thái granted/waiting, loại lock, transaction và tài nguyên liên quan.

Trong `pg_locks`, `granted=true` là lock đã được giữ; `false` là yêu cầu đang chờ. View này có thể có nhiều dòng cho cùng đối tượng hoặc process, nên số dòng không phải số query nghiệp vụ bị chặn. [PostgreSQL: pg_locks](https://www.postgresql.org/docs/18/view-pg-locks.html).

### 4.2. Waiter chậm nhất có thể là nạn nhân

Giả sử:

```text
Transaction A giữ tài nguyên
  ↓
Query B chờ A
  ↓
Request tiếp tục giữ connection trong pool
  ↓
Request C chờ lấy connection
```

C có thể timeout mà chưa gửi SQL. B có duration cao nhưng không phải tác nhân giữ tài nguyên đầu tiên.

Nếu chỉ chọn query chậm nhất rồi xử lý query đó, bạn có thể tác động vào waiter trong khi blocker vẫn tồn tại.

### 4.3. Một blocker không nhất thiết đang dùng CPU

Transaction A có thể thực hiện một thay đổi rồi chờ thao tác tiếp theo từ ứng dụng trong khi transaction chưa kết thúc.

Khi đó, CPU thấp không loại trừ tác động của A. Cần xem tuổi transaction, trạng thái session và quan hệ blocking, không chỉ top queries theo thời gian thực thi.

## 5. Wait: phải biết đang chờ điều gì

Với PostgreSQL, `state` và `wait_event` là hai thông tin độc lập. Một backend `active` vẫn có thể đang chờ. `query_start` của session không active có thể là thời điểm bắt đầu query trước đó, không phải một query vẫn đang chạy. [PostgreSQL: pg_stat_activity](https://www.postgresql.org/docs/18/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW).

Một bảng đọc nhanh:

| Trạng thái hoặc dấu hiệu | Cách đặt câu hỏi |
|---|---|
| Active và có wait | Query đang chờ ở điểm nào? |
| Active nhưng không có wait được báo | Cần đối chiếu CPU và hoạt động; chưa đủ để kết luận luôn đang chạy CPU |
| Idle | Connection đang chờ lệnh mới từ client |
| Idle in transaction | Transaction còn mở dù chưa chạy statement mới |
| Wait loại Lock | Có yêu cầu lock cần tìm blocker |
| Wait loại I/O | Cần xác định thao tác đọc/ghi cùng tài nguyên liên quan |
| Wait liên quan client | Cần xem trạng thái session và hành vi client |

Tên và ngữ nghĩa wait types khác nhau theo engine. Không dịch một wait name của PostgreSQL thành một wait name của SQL Server chỉ dựa trên từ giống nhau.

### 5.1. Không phải mọi wait đều bất thường

Một background process chờ công việc có thể là trạng thái bình thường. Một connection idle chờ lệnh cũng không tương đương query bị nghẽn.

Cần đánh giá:

- Wait thuộc session hoặc process loại nào?
- Có workload cần hoàn tất trong khoảng đó không?
- Wait kéo dài và tác động đến latency hay throughput thế nào?
- Mức đó khác baseline ra sao?

Nếu nhóm toàn bộ waits mà không xét trạng thái, bạn có thể biến sự nhàn rỗi bình thường thành cảnh báo giả.

### 5.2. Wait có thể là hệ quả của giới hạn khác

Ví dụ, chờ I/O có thể liên quan lượng dữ liệu đọc, storage latency, throughput hoặc công việc ghi khác. Wait type là điểm bắt đầu để phân loại, không phải toàn bộ nguyên nhân.

Tương tự, nhiều query chờ lock có thể bắt nguồn từ một transaction bị ứng dụng giữ mở, chứ không phải database thiếu khả năng cấp connection.

## 6. Đọc dữ liệu trong Datadog theo ba lớp

### 6.1. Lớp database activity và blocking

Trên instance cần điều tra:

1. Chọn đúng khoảng thời gian.
2. Xem hoạt động và nhóm connection theo chiều có sẵn.
3. Mở blocking queries nếu được hỗ trợ.
4. Chọn waiter hoặc blocker liên quan để xem ngữ cảnh.
5. Giữ instance, database và thời gian khi chuyển sang samples hoặc query details.

Lưu lại định danh query, trạng thái và thời điểm; đừng chỉ chụp một bảng không có bộ lọc.

### 6.2. Lớp integration metrics

Với PostgreSQL, các metrics hữu ích có thể gồm `postgresql.connections`, `postgresql.active_waiting_queries`, `postgresql.activity.xact_start_age` và `postgresql.max_connections`. Một số cần tùy chọn thu hoạt động tương ứng. `postgresql.percent_usage_connections` được mô tả theo đơn vị fraction, nên phải kiểm tra cách hiển thị trước khi đặt ngưỡng phần trăm. [Postgres Data Collected](https://docs.datadoghq.com/integrations/postgres/#data-collected).

Ví dụ, 0,8 theo fraction biểu diễn 80% theo phép quy đổi. Nếu widget đã chuyển đơn vị phần trăm, không nhân thêm một lần nữa.

Không cộng `max_connections` lặp theo từng database logic rồi coi đó là giới hạn tổng server.

### 6.3. Lớp ứng dụng và nền tảng

Đặt cùng trục thời gian:

- Request latency, error và throughput.
- Pool active/idle/pending hoặc dữ liệu tương ứng.
- Số replica ứng dụng.
- CPU, memory, I/O và storage của đúng database.
- Deployment, batch jobs hoặc thay đổi cấu hình.

Mục tiêu là tìm chuỗi xảy ra trước/sau, không chỉ tìm hai biểu đồ cùng tăng.

Một chuỗi giả thuyết:

```text
Transaction kéo dài
  → blocking tăng
  → thời gian giữ connection tăng
  → pool pending tăng
  → request timeout
```

Muốn kết luận, cần bằng chứng ở từng mũi tên quan trọng.

## 7. Kiểm tra PostgreSQL bằng truy vấn chỉ đọc

Các truy vấn sau dành cho môi trường có quyền xem trạng thái phù hợp. Một số trường có thể bị hạn chế bởi quyền. Kết quả là snapshot hiện tại, không thay thế lịch sử DBM.

### 7.1. Nhìn tổng connections theo trạng thái và client

```sql
SELECT datname,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       count(*) AS sessions
FROM pg_stat_activity
WHERE backend_type = 'client backend'
  AND pid <> pg_backend_pid()
GROUP BY datname,
         usename,
         application_name,
         state,
         wait_event_type,
         wait_event
ORDER BY sessions DESC;
```

Bộ lọc tập trung vào client backends và bỏ session chẩn đoán hiện tại. Đừng dùng tổng ở đây như toàn bộ mọi process của server.

Kết quả giúp đặt câu hỏi:

- Một ứng dụng có nhiều connections idle không?
- Có nhóm idle in transaction đáng chú ý không?
- Những session active đang chờ loại nào?
- Client nào thay đổi mạnh so với bình thường?

Một snapshot không chứng minh leak. Để đặt giả thuyết leak, cần xu hướng và ngữ cảnh vòng đời connection.

### 7.2. Phân biệt tuổi transaction và tuổi statement đang active

```sql
SELECT pid,
       datname,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       backend_start,
       xact_start,
       CASE
         WHEN xact_start IS NOT NULL
         THEN clock_timestamp() - xact_start
       END AS transaction_age,
       CASE
         WHEN state = 'active'
         THEN clock_timestamp() - query_start
       END AS active_query_age
FROM pg_stat_activity
WHERE backend_type = 'client backend'
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST;
```

Cột `active_query_age` chỉ được tính cho session active để tránh gọi tuổi của query cũ là “query đang chạy”.

Tuổi transaction lớn là một tín hiệu cần xem, chưa tự chứng minh transaction đang chặn người khác. Kết hợp với quan hệ blocking và mục đích tác vụ.

Không cần đưa SQL text vào mọi báo cáo. Khi cần statement cụ thể, dùng phạm vi và cách chia sẻ phù hợp với dữ liệu của tổ chức.

### 7.3. Tìm quan hệ blocking trực tiếp

```sql
SELECT blocked.pid AS waiting_pid,
       blocked.datname,
       blocked.application_name AS waiting_app,
       blocked.wait_event_type,
       blocked.wait_event,
       blockers.blocker_pid,
       blocker.application_name AS blocking_app,
       blocker.state AS blocking_state,
       blocker.xact_start AS blocking_transaction_start
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL
     unnest(pg_blocking_pids(blocked.pid))
     AS blockers(blocker_pid)
LEFT JOIN pg_stat_activity AS blocker
       ON blocker.pid = blockers.blocker_pid
WHERE blocked.wait_event_type = 'Lock'
ORDER BY blocked.pid, blockers.blocker_pid;
```

`pg_blocking_pids` cung cấp các PID chặn việc lấy lock, bao gồm tình huống liên quan thứ tự trong hàng đợi. Có trường hợp đặc biệt như prepared transaction được biểu diễn bằng PID 0 hoặc kết quả liên quan parallel query. Không dùng phép join này như một bộ phân tích toàn bộ lock manager. [PostgreSQL: pg_blocking_pids](https://www.postgresql.org/docs/18/functions-info.html).

Một dòng cho biết quan hệ trực tiếp tại thời điểm đọc. Nếu blocker cũng đang chờ, tiếp tục kiểm tra blocker đó để tìm chuỗi phụ thuộc.

Không gọi truy vấn chẩn đoán với tần suất cực cao trên mọi session. Việc quan sát cũng cần phù hợp tải hệ thống.

## 8. Đọc chuỗi blocking và nhận diện điểm tác động

Giả sử snapshot cho thấy:

```text
Session 301 chặn session 402
Session 402 chặn session 503
Session 402 chặn session 504
```

Bạn cần xem cả 301 và 402:

- 301 có phải điểm đầu đang giữ tài nguyên không?
- 402 đang chờ tài nguyên gì và đồng thời giữ gì?
- Các session bị ảnh hưởng thuộc ứng dụng nào?
- Transaction bắt đầu từ lúc nào?
- Có thay đổi hoặc job liên quan không?

Một sơ đồ phụ thuộc không tự nói lên ý định nghiệp vụ. Transaction dài có thể là tác vụ được thiết kế, hoặc có thể là lỗi giữ transaction qua một lời gọi bên ngoài.

### 8.1. Idle in transaction cần được xem đúng

Một transaction mở nhưng idle có thể giữ locks hoặc kéo dài những tác động liên quan vòng đời transaction. Chỉ nhìn query hiện tại có thể không đủ thấy statement đã tạo lock trước đó.

PostgreSQL có `idle_in_transaction_session_timeout` để giới hạn trạng thái này; nó khác `idle_session_timeout` cho session idle không ở trong transaction. Tài liệu cũng nêu tác động của transaction mở tới việc thu hồi tuples cũ. [Client Connection Defaults](https://www.postgresql.org/docs/18/runtime-config-client.html).

Khi điều tra, hỏi đội ứng dụng:

- Ranh giới transaction nằm ở đâu?
- Có HTTP call hoặc thao tác chờ người dùng bên trong transaction không?
- Nhánh exception có hoàn tất transaction đúng cách không?
- Connection được trả về pool với trạng thái nào?
- Job có thể bị treo giữa các statements không?

Đó là các giả thuyết kiểm tra, không phải kết luận tự động từ một dòng idle in transaction.

### 8.2. Deadlock khác blocking kéo dài

Deadlock có vòng chờ. Một chuỗi B chờ A trong thời gian dài chưa đủ để gọi là deadlock.

Khi có lỗi deadlock:

- Lấy thông tin lỗi và transaction liên quan.
- Xác định thứ tự truy cập tài nguyên.
- Kiểm tra retry ở ứng dụng.
- Đánh giá những lần lỗi có tạo thêm workload không.

Một snapshot sau khi database đã xử lý deadlock có thể không còn vòng chờ. Vì vậy, logs và dữ liệu lịch sử quan trọng.

## 9. Connection ở ứng dụng khác session active trong database

Một pool có thể đánh dấu connection là active vì nó đang được ứng dụng mượn, trong khi database đang thấy session đó idle giữa hai statements.

Ngược lại, một session database active có thể đang chờ lock. “Active” trong hai lớp không phải cùng một phép đo.

| Lớp | Active thường được dùng để mô tả |
|---|---|
| Connection pool | Connection đang được checkout cho code ứng dụng |
| Database activity | Session đang xử lý một query theo ngữ nghĩa engine |
| Request ứng dụng | Request chưa hoàn tất |

Khi báo cáo, luôn kèm nguồn và ý nghĩa thay vì chỉ viết “active tăng”.

### 9.1. Pool hết chỗ không luôn có nghĩa database hết connection

Nếu pool của một replica có giới hạn nhỏ và các connections đang bị giữ lâu, thread mới có thể chờ trong pool dù database còn nhiều slots.

Hướng điều tra:

1. Pool nào và replica nào có pending?
2. Connections đang được giữ bao lâu?
3. Có query chậm hoặc blocking tương ứng không?
4. Code có giữ connection trong lúc làm việc khác không?
5. Có timeout khi tạo connection mới hay chỉ khi chờ mượn?
6. Những replica khác có cùng triệu chứng không?

HikariCP integration có các metrics về active, idle, max, pending và timeout theo khả năng xuất của nguồn. Dùng đúng integration hoặc metric mapping của ứng dụng đang triển khai; không mặc định mọi bản Micrometer/JMX dùng cùng tên. [HikariCP integration](https://docs.datadoghq.com/integrations/hikaricp/).

### 9.2. Không tăng pool ngay khi thấy pending

Một pool lớn hơn có thể làm nhiều SQL đồng thời hơn. Nếu điểm nghẽn là lock hoặc I/O, điều đó có thể tăng số waiter mà không tăng throughput.

Trước khi tăng, xác nhận:

- Workload có thể hưởng lợi từ concurrency thêm không?
- Database còn năng lực ở tài nguyên liên quan không?
- Tổng connection budget có đủ không?
- Timeout và hành vi retry có phù hợp không?
- Có thể giảm thời gian giữ connection hoặc số calls không?

Chọn thay đổi dựa trên điểm chờ đã xác định.

## 10. Connection budget phải tính cả scale và rollout

Trong PostgreSQL, `max_connections` là giới hạn đồng thời ở cấp server; các reserved slots và giới hạn theo role/database cũng cần được xét theo phiên bản và cấu hình. Không coi tất cả slots danh nghĩa đều dành cho ứng dụng. [PostgreSQL Connection Settings](https://www.postgresql.org/docs/18/runtime-config-connection.html).

Một ví dụ lập kế hoạch, không phải cấu hình mặc định:

```text
Giới hạn server giả định:                  200
Phần dự phòng theo thiết kế đội vận hành:  20
Ngân sách client ứng dụng xem xét:         180
```

Giả sử:

| Thành phần | Số instance ứng dụng | Pool max mỗi instance | Tiềm năng connections |
|---|---:|---:|---:|
| Checkout bình thường | 8 | 20 | 160 |
| Jobs và công cụ khác | Theo thiết kế | Tổng hợp | 15 |
| Tổng bình thường | | | 175 |
| Checkout khi scale hoặc chồng rollout | 12 | 20 | 240 |
| Tổng khi mở rộng, gồm nhóm khác | | | 255 |

255 vượt ngân sách giả định 180.

Pool max là khả năng tối đa, không có nghĩa mọi connection luôn mở. Nhưng khi thiết kế capacity, cần biết điều gì xảy ra nếu nhiều pool cùng tăng tới mức đó.

### 10.1. Những thành phần hay bị bỏ quên

- Nhiều data sources trong cùng một process.
- Writer và reader pools khác nhau.
- Replica cũ và mới cùng tồn tại trong rollout.
- Jobs, migration, công cụ phân tích và tác vụ vận hành.
- Monitoring và quản trị.
- Proxy hoặc pooler trung gian có giới hạn riêng.
- Nhiều service cùng dùng một instance database.

Một phép nhân “replicas × pool max” chỉ đúng với tập pool mà bạn đã thực sự liệt kê.

### 10.2. Lỗi tạo kết nối có thể làm tình hình xấu hơn

Nếu nhiều client retry ngay khi bị từ chối, số connection attempts có thể tăng dù số connections thành công không tăng.

Cần xem logs và metrics của ứng dụng để phân biệt:

- Hết slot.
- Sai credential.
- Lỗi DNS hoặc mạng.
- TLS không phù hợp.
- Pool timeout.
- Database tạm thời không sẵn sàng.

Đừng gộp mọi lỗi thành “database max connections”.

## 11. Kiểm tra giới hạn cấu hình thực sự đang có hiệu lực

Một file cấu hình mong muốn không bảo đảm server đã áp dụng thay đổi. Một số tham số cần restart hoặc có phạm vi session riêng.

Ví dụ truy vấn đọc:

```sql
SELECT name,
       setting,
       unit,
       pending_restart
FROM pg_settings
WHERE name IN (
  'max_connections',
  'reserved_connections',
  'superuser_reserved_connections',
  'work_mem',
  'shared_buffers',
  'statement_timeout',
  'lock_timeout',
  'idle_in_transaction_session_timeout'
)
ORDER BY name;
```

Danh sách tham số cần điều chỉnh theo phiên bản. Các giá trị nhìn thấy cũng phải được hiểu theo phạm vi và quyền của session đang kiểm tra.

`pg_settings` cung cấp runtime parameters và thông tin như đơn vị, cùng trạng thái thay đổi cần restart. Không đọc một số setting thiếu unit rồi tự coi đó là MB hoặc giây. [PostgreSQL: pg_settings](https://www.postgresql.org/docs/18/view-pg-settings.html).

Nếu Datadog có thu settings của instance, có thể dùng nó để đối chiếu. Luôn xác nhận thời điểm cập nhật và server đích.

### 11.1. Timeout là những giới hạn khác nhau

| Loại | Mục đích cần phân biệt |
|---|---|
| Pool acquisition timeout | Giới hạn chờ mượn connection phía ứng dụng |
| Connect timeout | Giới hạn ở quá trình thiết lập kết nối theo client |
| Statement timeout | Giới hạn thời gian statement theo engine/configuration |
| Lock timeout | Giới hạn thời gian chờ lấy lock |
| Idle in transaction timeout | Giới hạn session nhàn trong transaction mở |

Không đặt mọi timeout bằng một con số rồi coi hệ thống đã được bảo vệ nhất quán.

Cần biết khi timeout xảy ra:

- Request hoặc transaction còn ở trạng thái nào?
- Ứng dụng có rollback hoặc đóng tài nguyên đúng không?
- Có retry không, và retry có an toàn với nghiệp vụ không?
- Timeout được ghi ở logs nào?
- Tổng thời gian xử lý có còn đáp ứng mục tiêu người dùng không?

Một timeout giúp giới hạn một kiểu chờ, nhưng không tự sửa nguyên nhân.

## 12. CPU, memory và I/O: tìm giới hạn có bằng chứng

### 12.1. CPU

Đối chiếu CPU với throughput, query activity và waits.

Các mẫu cần phân biệt:

| Mẫu quan sát | Hướng kiểm tra |
|---|---|
| CPU cao, throughput vẫn tăng | Workload có thể đang sử dụng tài nguyên hữu ích; xét mục tiêu và headroom |
| CPU cao, latency tăng, throughput không tăng | Có thể đang bão hòa hoặc làm nhiều công việc kém hiệu quả |
| CPU thấp, lock waits cao | Ưu tiên quan hệ blocking |
| CPU thấp, I/O waits cao | Ưu tiên đường lưu trữ và workload I/O |
| CPU trung bình vừa phải | Kiểm tra độ phân giải và phân bố; một số hoạt động vẫn có thể bị giới hạn |

Không dùng một ngưỡng CPU cố định cho mọi engine và workload. Cũng không xem CPU thấp là bằng chứng database khỏe khi người dùng đang timeout.

### 12.2. Memory

Database thường dùng memory cho nhiều mục đích: buffers, cache hệ điều hành, sessions và thao tác query. Một con số “used” cao chưa tự chứng minh leak.

Với PostgreSQL, `work_mem` không phải một trần memory đơn giản cho cả server hay mỗi connection. Một query có thể có nhiều thao tác sort/hash; nhiều sessions có thể chạy các thao tác đó đồng thời. [PostgreSQL Resource Consumption](https://www.postgresql.org/docs/18/runtime-config-resource.html).

Do đó, không tính:

```text
Memory server luôn bằng:
  max_connections × work_mem
```

Đó không phải công thức chính xác về tổng mức dùng. Cần xét workload, parallelism, các vùng memory khác và giới hạn thực tế.

Khi nghi áp lực memory, xem thêm dấu hiệu khả dụng, swap, lỗi, restart/OOM nếu nguồn có, cùng query activity và tác vụ nền.

Tăng `work_mem` để giảm spill có thể làm tăng áp lực tổng khi concurrency cao. Đánh giá cả hai phía trước khi chọn.

### 12.3. I/O và storage

Tách ít nhất:

- IOPS.
- Throughput.
- Latency đọc/ghi.
- Queue hoặc số yêu cầu đang chờ.
- Dung lượng trống.
- Các giới hạn hoặc credits có áp dụng cho loại tài nguyên đang dùng.

Ví dụ RDS có các metrics như CPUUtilization, ReadLatency, WriteLatency, DiskQueueDepth và FreeableMemory theo phạm vi hỗ trợ; đơn vị cloud console và CloudWatch cũng cần được đối chiếu. Không suy ra mọi instance đều có cùng credits hoặc khả năng storage. [Amazon RDS CloudWatch Metrics](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-metrics.html).

Nhiều IOPS không tự chứng minh disk bị bão hòa. Cần so với giới hạn thực của cấu hình và kiểm tra latency/queue cùng workload.

Ngược lại, latency cao với IOPS thấp vẫn cần điều tra đường storage hoặc kiểu thao tác; không loại trừ chỉ vì một biểu đồ chưa chạm trần.

### 12.4. Đúng host và đúng loại tài nguyên

Với managed database, Agent thường kết nối từ xa, còn metrics hệ thống cần nguồn cloud tương ứng. CPU máy chạy Agent không thay cho CPU database server. [DBM Setup Architectures](https://docs.datadoghq.com/database_monitoring/architecture/).

Với database trong container, phân biệt mức dùng host, container và giới hạn container. Một host còn tài nguyên không bảo đảm container chưa chạm giới hạn được cấp.

## 13. Runbook điều tra theo bằng chứng

### Bước 1: Xác nhận tác động

Ghi error rate, latency, throughput và nhóm request/tác vụ bị ảnh hưởng. Xác định đây là vấn đề người dùng, công việc nền hay chỉ biến động metric.

### Bước 2: Giữ instance và timeline

Chọn database đích, writer/replica, cửa sổ thời gian và phiên bản ứng dụng. Kiểm tra đường quan sát có còn dữ liệu mới không.

### Bước 3: Phân loại điểm chờ

- Pending ở pool?
- Lỗi tạo connection?
- Query đã tới database và đang chờ?
- Có blocking chain?
- Có dấu hiệu tài nguyên bị giới hạn?

Một sự cố có thể có nhiều lớp; ghi thứ tự phát sinh.

### Bước 4: Tìm đối tượng cụ thể

Lấy session/PID, query signature, application/client và transaction liên quan theo dữ liệu có sẵn.

PID có thể thay đổi hoặc được tái sử dụng qua thời gian. Khi báo cáo, giữ cả instance và timestamp; không dùng một PID đứng riêng làm định danh lâu dài.

### Bước 5: Đối chiếu nguồn khác

Khi đã cấu hình correlation phù hợp, Datadog có thể liên kết hoạt động database với APM services và traces. Việc có trace cụ thể vẫn phụ thuộc dữ liệu đã được thu. [Correlate DBM and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Dùng logs để xác nhận lỗi, timeout, retry hoặc nội dung thay đổi. Không mặc định database query samples ghi đầy đủ mọi hoạt động; collection có cơ chế chọn và sampling riêng. [DBM Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

### Bước 6: Chọn hành động có mục tiêu

| Bằng chứng | Hướng xử lý cần đánh giá |
|---|---|
| Transaction giữ mở gây blocking | Phối hợp chủ sở hữu hoàn tất transaction hoặc xử lý theo runbook |
| Pool giữ connection quá lâu | Kiểm tra ranh giới transaction và đoạn code giữ tài nguyên |
| Connection budget vượt thiết kế | Điều chỉnh kế hoạch concurrency, pool hoặc topology |
| Query workload tăng ngoài dự kiến | Điều tra callers, số calls/request hoặc batch |
| I/O có áp lực rõ | Kiểm tra workload, plan và giới hạn storage |
| CPU/memory thực sự bão hòa | Đánh giá tối ưu workload và cấp tài nguyên phù hợp |

Không dùng một thao tác thay thế cho mọi trường hợp.

### Bước 7: Xác nhận phục hồi

Sau thay đổi, kiểm tra cả:

- Blocking và waits.
- Pool pending và thời gian mượn connection.
- Errors, latency và throughput.
- Tài nguyên database.
- Workload chưa hoàn tất hoặc retry.
- Tính đúng đắn của kết quả nghiệp vụ.

Connections giảm vì mọi client bị mất kết nối chưa phải phục hồi thành công.

## 14. Khi cần can thiệp session

Hủy statement, kết thúc session và hoàn tất transaction là các tác động khác nhau. PostgreSQL có các hàm riêng cho cancel query và terminate session; quyền và ngữ nghĩa cần được đối chiếu trước khi sử dụng. [PostgreSQL Server Signaling Functions](https://www.postgresql.org/docs/18/functions-admin.html).

Trước một hành động can thiệp, biên bản nên có:

- Đúng instance, session và thời điểm hiện tại.
- Quan hệ blocking đã xác nhận.
- Chủ sở hữu và mục đích hoạt động.
- Tác động nghiệp vụ có thể xảy ra.
- Hành vi rollback/retry dự kiến.
- Bằng chứng cần giữ và tiêu chí phục hồi.

Một session idle in transaction không có statement đang chạy để việc cancel statement tự trở thành cách đóng transaction. Cần chọn đúng tác động cho trạng thái thực tế.

Nếu chỉ tăng giới hạn connections, các waiter có thể tăng thêm. Nếu chỉ khởi động lại ứng dụng, triệu chứng có thể tạm biến mất nhưng lỗi quản lý transaction vẫn còn.

Mục tiêu là khôi phục hoạt động và giải quyết nguyên nhân; không chỉ làm một biểu đồ giảm.

## 15. Cảnh báo và dashboard cho từng lớp

Một dashboard điều tra có thể có bốn nhóm:

| Nhóm | Nội dung |
|---|---|
| Tác động ứng dụng | Latency, errors, throughput, pool pending |
| Database activity | Connections theo trạng thái, active waits, transaction age |
| Blocking | Số waiter, blocker liên quan và thời gian |
| Tài nguyên | CPU, memory, I/O latency/queue, dung lượng và giới hạn |

Giữ các biến phạm vi instance, môi trường và thời gian thống nhất.

### 15.1. Ngưỡng cần gắn với tác động

Một connection utilization cao nhưng ổn định có ý nghĩa khác việc tăng nhanh kèm lỗi.

Cân nhắc:

- Mức sử dụng so với ngân sách thực.
- Tốc độ tăng.
- Thời gian kéo dài.
- Workload hoặc thời điểm theo lịch.
- Latency, pending và lỗi liên quan.
- Khả năng xử lý trước khi chạm trần.

Không lấy ngưỡng từ một ví dụ rồi áp dụng vào mọi database.

### 15.2. Monitor đang đếm loại dữ liệu nào?

DBM monitors có các tình huống như Waiting Queries hoặc Long Running Queries, dựa trên nguồn dữ liệu được chọn. Cần hiểu monitor đang đánh giá samples/events hay metrics, thay vì xem mọi count là số giao dịch duy nhất. [Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/).

Sự vắng mặt của một wait sample có thể là trạng thái bình thường. Tách cảnh báo hiệu năng khỏi việc phát hiện đường collection bị mất dữ liệu.

Thông báo nên ghi instance, môi trường, cửa sổ, điều kiện và đường tới ngữ cảnh điều tra, cùng đội chịu trách nhiệm.

## 16. Tình huống: CPU thấp nhưng checkout timeout

### 16.1. Dữ liệu ban đầu

Trong khoảng giả định:

- Request latency tăng.
- Pool pending tăng.
- Số connections tăng.
- CPU database khoảng mức thông thường.
- Nhiều sessions đang chờ lock.

Nhóm không tăng CPU ngay. Họ mở blocking activity trên đúng writer.

### 16.2. Tìm chuỗi nguyên nhân

Nhóm phát hiện một transaction của tác vụ đối soát giữ tài nguyên. Sau một thao tác ghi, ứng dụng chờ một lời gọi bên ngoài khi transaction chưa kết thúc.

Các query checkout cần tài nguyên đó bị chặn. Connections bị giữ lâu, làm pool hết khả năng phục vụ request mới.

Timeline được dựng:

| Mốc | Bằng chứng |
|---|---|
| 10:10 | Transaction tác vụ đối soát bắt đầu |
| 10:11 | Nhóm checkout bắt đầu có lock waits |
| 10:12 | Pool pending tăng |
| 10:13 | Request timeout và retry tăng |
| Sau xử lý transaction | Waits giảm, pool phục hồi và request hoàn tất trở lại |

Các mốc là dữ liệu minh họa; kết luận thật phải dựa vào timestamp đã thu.

### 16.3. Vì sao tăng connections không giải quyết?

Thêm connections không giải phóng tài nguyên mà transaction đang giữ. Nó có thể cho phép nhiều query hơn cùng chờ.

Hướng khắc phục bền vững cần xem lại ranh giới transaction và việc gọi bên ngoài, cùng timeout/retry phù hợp. Sau đó kiểm tra cả correctness và hiệu năng dưới tải tương đương.

### 16.4. Một tình huống khác có cùng triệu chứng

Nếu pool pending tăng nhưng database không có lock waits, connections còn trong ngân sách và query duration bình thường, hướng điều tra có thể nằm ở pool hoặc code giữ connection.

Nếu I/O latency và queue tăng trước khi connections dồn lại, giới hạn storage hoặc workload I/O có thể là giả thuyết mạnh hơn.

Triệu chứng giống nhau không có nghĩa nguyên nhân giống nhau.

## 17. Bài thực hành và tiêu chí hoàn thành

### Nhiệm vụ

Trong môi trường đã có quyền quan sát, chọn một khoảng hoạt động hoặc dữ liệu sự cố mẫu.

1. Ghi instance, engine và timeline.
2. Xác nhận trạng thái các nguồn quan sát.
3. Đọc connections theo trạng thái và ứng dụng.
4. Tìm waits và phân loại theo dữ liệu có.
5. Nếu có blocking, lập danh sách waiter/blocker trực tiếp.
6. Kiểm tra tuổi transaction và hoạt động của blocker.
7. Đối chiếu pool và replica ứng dụng.
8. Tính connection budget giả định hoặc thực tế đã xác nhận.
9. Kiểm tra CPU, memory, I/O và giới hạn tương ứng.
10. Nêu ít nhất hai giả thuyết rồi chỉ ra bằng chứng phân biệt.
11. Đề xuất một hành động có mục tiêu và tiêu chí phục hồi.
12. Ghi phần chưa đủ dữ liệu.

Không cần tạo deadlock hoặc làm đầy connection production để thực hành. Nếu không có môi trường, dùng tình huống giả lập và đánh dấu những phần chưa kiểm chứng.

### Mẫu biên bản

```text
Triệu chứng và tác động:
Instance / engine / môi trường:
Khoảng thời gian và múi giờ:
Connections và ngân sách:
Pool active / idle / pending:
Trạng thái session:
Wait type/event:
Waiter:
Blocker trực tiếp:
Điểm đầu chuỗi nếu xác định được:
Tuổi transaction:
Query signature hoặc thông tin hoạt động:
CPU/memory/I/O:
Giới hạn cấu hình có hiệu lực:
APM/logs liên quan:
Giả thuyết:
Bằng chứng ủng hộ:
Bằng chứng còn thiếu:
Hành động đề xuất:
Tiêu chí phục hồi:
Chủ sở hữu:
```

### Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- Không nhầm lock count với số query bị chặn.
- Phân biệt waiter và blocker bằng quan hệ cụ thể.
- Không coi session active luôn chạy CPU.
- Không tính tuổi query cũ của session idle thành thời gian query đang chạy.
- Phân biệt pool active với database active.
- Connection budget xét cả nhiều service, scale và rollout.
- Giới hạn tài nguyên có nguồn, đơn vị và phạm vi rõ.
- Hành động xử lý gắn với bằng chứng và tác động nghiệp vụ.
- Phục hồi được xác nhận bằng hoạt động thành công của hệ thống.

Kết quả của điều tra là một chuỗi giải thích có thể kiểm chứng: hoạt động nào bị chờ, đang chờ gì, ai hoặc giới hạn nào giữ nó lại và thay đổi nào giúp hệ thống hoàn tất công việc bình thường.
