# Điều tra truy vấn chậm, khóa, deadlock và cạn connection pool

Một ứng dụng có thể báo “database timeout” vì rất nhiều nguyên nhân: truy vấn thực sự mất nhiều thời gian để đọc dữ liệu, giao dịch đang chờ khóa, hai transaction tạo thành vòng deadlock, hoặc request chưa lấy được kết nối từ **connection pool của ứng dụng**. Các tình huống này có triệu chứng bên ngoài giống nhau nhưng **cần cách xác minh và khống chế khác nhau**. Tăng số kết nối trong lúc database đã quá tải có thể khiến sự cố nghiêm trọng hơn; chấm dứt tùy tiện một phiên đang giữ transaction có thể làm mất công việc dở dang và kích hoạt retry trùng lặp.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**, tập trung vào phát hiện, đánh giá tác động, tổ chức Incident Command, điều tra và giảm thiểu, kiểm chứng khôi phục, truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cập nhật runbook và diễn tập.

> **Nguyên tắc:** Trước khi thay đổi connection pool, hủy phiên hoặc sửa truy vấn, hãy xác định **request đang chờ ở lớp nào**, **tài nguyên nào là điểm nghẽn**, **giao dịch nào giữ tài nguyên**, và **bằng chứng nào chứng minh người dùng đã phục hồi**. “Có timeout” không tự nói lên nơi xảy ra timeout; “có khóa” không có nghĩa deadlock; “pool đầy” không nhất thiết database đã hết kết nối.

Ví dụ SQL tập trung vào **PostgreSQL** để minh họa quan sát hệ thống bằng quyền đọc. Tên cột, phiên bản, công cụ và cú pháp khác nhau giữa PostgreSQL, MySQL, SQL Server, Oracle, các dịch vụ DB managed và connection proxy. Mọi query, biện pháp thao tác, SEV, giới hạn và thời hạn trong bài là **mẫu học tập**, không phải lệnh được phép chạy production hoặc SLA áp dụng sẵn.

## 1. Lập bản đồ toàn bộ thời gian của một request

### 1.1. “Chậm” xảy ra trước, trong hoặc sau database

```mermaid
flowchart LR
    U["Người dùng / Client"] --> GW["Gateway / API"]
    GW --> AQ["Queue xử lý ứng dụng"]
    AQ --> POOL["Chờ lấy connection từ app pool"]
    POOL --> DB["DB connection / truy vấn"]
    DB --> LOCK["Chờ khóa / I/O / CPU / plan"]
    LOCK --> OUT["Kết quả truy vấn"]
    OUT --> APP["Mapping / business logic / response"]
    APP --> U
```

Độ trễ end-to-end có thể biểu diễn theo các giai đoạn:

```text
T_user_journey
  = T_network_and_gateway
  + T_app_queue
  + T_pool_acquisition
  + T_db_network
  + T_db_execution_and_wait
  + T_app_processing
  + T_downstream_and_response
```

Đây là **mô hình phân rã**, không phải công thức đo hoàn chỉnh cho mọi request bất đồng bộ. Một hành trình có nhiều truy vấn song song, retry, hàng đợi hoặc gọi đối tác; tổng độ trễ không phải lúc nào cũng bằng tổng đơn giản của các metric thu riêng ở nhiều request khác nhau.

Ví dụ:

- API p95 = **5.200 ms**.
- Thời gian chờ lấy connection p95 = **4.500 ms**.
- DB query execution p95 của các query **đã vào DB** = **180 ms**.

Dấu hiệu chính là **nghẽn trước lúc thực thi truy vấn**. Không thể kết luận DB đang chạy query 5,2 giây. Cũng không cộng p95 giữa các tầng để tìm p95 end-to-end: các phân vị được đo trên những tập request khác nhau không cộng trực tiếp được.

### 1.2. Định nghĩa bốn triệu chứng cốt lõi

| Hiện tượng | Định nghĩa | Tín hiệu điển hình | Sai lầm thường gặp |
|---|---|---|---|
| **Truy vấn chậm (slow query)** | Thời gian thực thi/chờ của một hoặc nhiều câu SQL tăng so với kỳ vọng | Query duration tăng, query plan xấu, I/O hoặc CPU cao, sort spill | Mọi timeout ứng dụng đều do SQL chạy chậm |
| **Chờ khóa (lock contention)** | Transaction/statement không thể tiếp tục vì tài nguyên đang bị phiên khác giữ khóa xung đột | Wait event liên quan lock, blocking PID, transaction lâu | Thấy một lock là deadlock hoặc phải kill ngay |
| **Deadlock** | Có chu trình chờ giữa các transaction và không thể tự tiến nếu không phá vòng | DB phát hiện deadlock, rollback một victim, lỗi transaction tương ứng | Chỉ thấy hai phiên cùng chờ nghĩa là deadlock |
| **Cạn pool / chờ connection** | Request không lấy được connection trong thời hạn cấp phát; có thể ở pool ứng dụng/proxy hoặc giới hạn DB | Active/busy sát pool max, pending acquire tăng, acquisition timeout | Database chắc chắn hết `max_connections`; cứ tăng pool sẽ sửa được |

Bốn hiện tượng có thể tạo **chuỗi nhân quả**: một transaction chậm giữ lock lâu → nhiều transaction chờ → các request giữ connection lâu → pool ứng dụng đầy → request mới timeout. Khi đó **pool saturation là triệu chứng hạ nguồn**, còn transaction/lock là nơi cần điều tra.

### 1.3. Latency, throughput và concurrency tác động nhau

Một quan hệ gần đúng trong trạng thái ổn định là:

```text
L = lambda * W

L       : số request trung bình đang có mặt trong hệ thống
lambda  : thông lượng hoàn tất trung bình (request/giây)
W       : thời gian trung bình request ở trong hệ thống (giây)
```

Đây là **định luật Little** với các giả định về hệ thống và cửa sổ đo, không phải công thức suy trực tiếp từ p99. Khi thời gian giữ kết nối tăng trong khi arrival rate không giảm, số request đồng thời cần kết nối cũng tăng, làm pool chật. Retry không kiểm soát còn có thể làm arrival rate lớn hơn nhu cầu thật.

## 2. Triage đầu tiên: định nghĩa tác động trước khi xem nội tạng DB

### 2.1. Điều người dùng thực sự không làm được

Không chỉ ghi “PostgreSQL CPU 95%”. Hãy xác định:

- **Hành trình nào:** login, checkout, ghi đơn, đối soát, tìm kiếm, tải báo cáo, update tồn kho?
- **Tác động gì:** timeout, kết quả chậm không còn hữu ích, thất bại commit, retry trùng, dữ liệu sai hoặc đơn pending?
- **Phạm vi:** người dùng duy nhất, tenant, vùng, endpoint, phiên bản ứng dụng, partition hoặc loại thao tác?
- **Thời lượng và xu hướng:** bắt đầu lúc nào, liên tục hay theo đợt, có lan rộng hoặc đến hạn nghiệp vụ?
- **Khả năng quan sát:** telemetry còn mới, có mẫu số và phân tổ đủ không?
- **Rủi ro dữ liệu:** request timeout có thể đã commit chưa, có thao tác tiền hoặc side effect không thể đảo ngược không?

Một timeout phía client **không chứng minh transaction đã rollback**. Nếu response mất sau commit, retry thiếu idempotency có thể tạo giao dịch trùng. Vì vậy impact lead và data/business owner nên đối soát theo `transaction_id` hoặc `idempotency_key` trước khi cho chạy lại hàng loạt.

### 2.2. Severity và priority của hành động là hai trục khác nhau

Một query chậm ảnh hưởng báo cáo phụ có thể có severity thấp, nhưng query giữ lock chặn lệnh thanh toán trọng yếu có hậu quả lớn. Một batch mới đang khóa bảng và sắp tiếp tục tạo contention có thể đòi **ưu tiên cao để tạm dừng batch**, dù phạm vi hiện tại chưa rộng.

IC phân cấp theo **tác động người dùng, correctness/durability, phạm vi, deadline và khả năng khống chế**, không theo một ngưỡng CPU, số connection hay số deadlock cố định. Khi thiếu dữ liệu, ghi severity **tạm thời**, mức chắc chắn, owner và mốc xem lại; không đổi unknown thành 0.

### 2.3. Mẫu ghi sự cố trong vòng triage đầu

> **10:06 ICT — Checkout timeout tăng tại vùng Đông**
>
> **Đã xác nhận:** 18% lượt checkout đủ điều kiện timeout trong cửa sổ 10:00–10:05; số request chờ pool của phiên bản ứng dụng mới tăng mạnh.
>
> **Chưa rõ:** Query thực thi chậm hay chờ lock; có giao dịch đã commit nhưng mất response không; ảnh hưởng tenant B.
>
> **Đang làm:** App owner kiểm tra pool acquisition và retry; DBA kiểm tra session/lock bằng truy vấn đọc; payment owner đối soát các transaction ID timeout.
>
> **Quyết định:** IC mở incident với severity tạm thời theo policy, giữ nhịp cập nhật và đặt mốc kiểm chứng tiếp sau khi có bằng chứng độc lập.

Mỗi tín hiệu nên có **thời điểm sự kiện, thời điểm nhận dữ liệu, nguồn và phạm vi**, đặc biệt khi dashboard của DB và ứng dụng dùng múi giờ/cửa sổ tổng hợp khác nhau.

## 3. Phân biệt nơi nghẽn từ dấu vết và metric

### 3.1. Ma trận dấu hiệu theo tầng

| Tín hiệu | Gợi ý nguyên nhân | Cần kiểm tra thêm |
|---|---|---|
| Pool acquisition p95 tăng, DB query runtime bình thường cho request đã thực thi | Pool ứng dụng bận, leak, quá nhiều in-flight hoặc giới hạn DB/proxy | Active/idle/pending, connection hold time, số instance |
| DB `state=active` nhiều, CPU hoặc I/O saturation tăng | Query scan/join/sort nặng, thiếu capacity hoặc contention | SQL fingerprint, query plan, buffer/cache, IO wait |
| Nhiều phiên `wait_event_type=Lock` với chung blocking PID | Có chuỗi chờ khóa | Transaction blocker, lock mode, tuổi transaction và nguyên nhân |
| Deadlock event/log tăng, có transaction lỗi do victim bị hủy | Vòng chờ được DB phát hiện | Bản đồ thứ tự lấy lock, câu SQL và các transaction liên quan |
| Nhiều `idle in transaction` giữ transaction lâu | Client đã dừng query nhưng vẫn giữ transaction/lock/snapshot | Code path, request cancellation, thời điểm xact mở, owner |
| DB connection count sát giới hạn nhưng app pool ít pending ở một service | Các ứng dụng/worker khác hoặc proxy chiếm connection | Tổng pool lý thuyết, service khác, admin/reserved slots |
| Network timeout tăng trong khi DB session không thay đổi đáng kể | Kết nối, DNS, TLS, firewall, proxy hoặc request chưa tới DB | Network/connect telemetry, lỗi handshake, đường đi độc lập |
| DB ổn nhưng throughput nghiệp vụ giảm, queue age tăng | Công việc bị chặn ở ứng dụng/worker hoặc async pipeline | Hàng đợi, consumer concurrency, completion event, dependency |

Không suy ngay **nguyên nhân gốc** từ một metric. Ví dụ CPU cao có thể do query chậm làm tăng workload, nhưng cũng có thể do retry storm sau khi ứng dụng hết pool.

### 3.2. Cần lấy các timestamp khác nhau

Đối với một request và trace có khả năng liên kết, phân biệt:

- `received_at` và `handler_started_at`;
- `pool_acquire_started_at` / `pool_acquired_at`;
- `db_query_sent_at` / `db_query_completed_at`;
- `transaction_started_at` / `transaction_committed_at`;
- `response_sent_at`;
- `retry_attempt`, `idempotency_key` và `trace_id`.

Không phải công cụ nào cũng cung cấp đầy đủ; khi thiếu, ghi giới hạn chứng cứ. Query duration từ APM có thể bao gồm network, client-side queuing hoặc fetch rows tùy instrumentation; phải biết metric đo từ đâu đến đâu.

## 4. Truy vấn chậm: tìm SQL fingerprint và lý do thực thi lâu

### 4.1. Những nhóm nguyên nhân phổ biến

| Nhóm nguyên nhân | Ví dụ | Dấu hiệu/kiểm tra |
|---|---|---|
| **Query shape/plan** | Thiếu index phù hợp, join cardinality sai, sort/hash tốn tài nguyên | Plan, estimated vs actual rows ở môi trường an toàn, query fingerprints |
| **Thống kê truy vấn** | Statistics cũ sau khi dữ liệu phân bố đổi, plan chọn sai | Thời điểm ANALYZE, thay đổi cardinality và plan trước/sau |
| **I/O và bộ nhớ** | Đọc dữ liệu lạnh, random I/O, sort spill xuống disk | IO wait, temp files, cache hit theo ngữ cảnh |
| **CPU** | Biểu thức nặng, join/aggregate lớn, quá nhiều phiên chạy đồng thời | CPU host/DB và số query active |
| **Lock wait** | UPDATE đợi transaction khác hoặc DDL giữ lock | Wait event, blocking PIDs; đừng đổ cho index |
| **Replication/consistency wait** | Commit/read phải chờ đồng bộ hoặc quorum | Wait events tương ứng với cấu hình thực tế |
| **Resource interference** | Batch/report chiếm tài nguyên OLTP | Thời điểm batch, pool/CPU/IO, concurrency |
| **N+1 / query storm** | Mỗi request gọi hàng trăm query nhỏ | Trace count, DB call volume trên một hành trình |

Một truy vấn “chạy 8 giây” có thể dành 7 giây **chờ lock** và chỉ 1 giây chạy thật. Cần tách thời gian chờ khỏi chi phí tính toán trước khi đề xuất index hoặc thay SQL.

### 4.2. Điều tra theo cùng fingerprint và cửa sổ

Phân nhóm các query tương tự sau khi chuẩn hóa literal/parameter (theo khả năng APM, DB hoặc query statistics). Với mỗi nhóm xem:

- Số lần gọi, thông lượng, p50/p95/p99 và tổng thời gian chiếm tài nguyên.
- Tỷ lệ timeout, hủy query, retry và số rows/result size.
- Phiên bản ứng dụng, schema, feature flag, tenant và vùng.
- Thời điểm query plan hoặc dữ liệu thay đổi.
- Có chờ lock, I/O, CPU hoặc pool acquire trước khi SQL được gửi không?
- Query nào gây tác động tới hành trình trọng yếu?

Một query hiếm chạy 30 giây có thể ít tác động hơn query chạy 200 ms nhưng được gọi 20.000 lần trong một burst. **Tổng tải và tail latency** đều quan trọng.

### 4.3. SQL đọc để quan sát query đang chạy (PostgreSQL)

Các ví dụ sau chỉ dùng **SELECT** và phải thực thi với quyền được phép, trên hệ thống và phiên bản phù hợp. `pg_stat_activity` có thể lộ thông tin về query/session; không sao chép SQL, user ID hoặc connection details nhạy cảm lên kênh rộng. Các truy vấn giám sát vẫn tiêu thụ tài nguyên, nên lấy mẫu có giới hạn.

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS active_query_age,
    now() - xact_start  AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
  AND state = 'active'
ORDER BY query_start NULLS LAST
LIMIT 50;
```

**Cách đọc:** `active_query_age` ở đây có ý nghĩa cho các session `state='active'`; nếu query đang chờ lock, tuổi query bao gồm cả thời gian chờ. `transaction_age` có thể `NULL`. Dữ liệu là **ảnh chụp tại một thời điểm**, không thay thế chuỗi đo theo thời gian.

Nếu hệ thống cài và cấp quyền cho extension `pg_stat_statements`, có thể xem thống kê tích lũy:

```sql
SELECT
    queryid,
    calls,
    round(mean_exec_time::numeric, 2) AS mean_exec_ms,
    round(total_exec_time::numeric, 2) AS total_exec_ms,
    rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Ví dụ giả định phiên bản có các cột `mean_exec_time` / `total_exec_time` (thường ở PostgreSQL hiện đại) và extension đã được bật. Thống kê này **không phải p95 theo thời gian thực**; nó phụ thuộc thời gian tích lũy, reset, quyền và phạm vi database. Phải so snapshot/delta trong cửa sổ incident hoặc dữ liệu APM để tránh đổ lỗi nhầm một query vốn có tổng thời gian lớn từ trước.

### 4.4. Kiểm tra execution plan mà không tạo tải mới

- **Đọc plan hiện có** từ công cụ giám sát/plan capture trước.
- `EXPLAIN` thuần có thể giúp xem kế hoạch dự kiến nhưng vẫn cần quyền và có thể tương tác với catalog/locks; chỉ dùng khi phù hợp runbook.
- **Không chạy `EXPLAIN ANALYZE` vô điều kiện trên production**: nó thực sự thực thi truy vấn; với DML còn có rủi ro tác động dữ liệu nếu không được kiểm soát.
- Thử thay index, statistics, parameter hoặc SQL trong môi trường tách biệt/dữ liệu đại diện trước; xem ảnh hưởng đến những query khác.
- Một index mới có thể tăng chi phí ghi hoặc tạo lock khi DDL; không xem “thêm index” là hotfix không rủi ro.

## 5. Chờ khóa: tìm blocker thay vì chỉ nhìn các phiên đang chờ

### 5.1. Lock là công cụ bảo đảm đúng đắn, không mặc định là lỗi

Database cần lock để giữ tính nhất quán. Transaction cập nhật cùng một hàng có thể phải chờ nhau là bình thường nếu thời gian chờ ngắn và đáp ứng SLO. Vấn đề xuất hiện khi lock **giữ quá lâu**, nhiều request cùng tranh chấp hoặc timeout vượt ngưỡng nghiệp vụ.

Một số loại lock/wait:

- **Row-level contention:** nhiều transaction cập nhật cùng một bản ghi/hot key.
- **Table-level / DDL contention:** migration, thay đổi schema, maintenance hoặc transaction giữ lock không tương thích.
- **Advisory/application locks:** ứng dụng chủ động dùng khóa logic, có thể chặn cả workflow.
- **Transaction-level wait:** một phiên chờ transaction khác kết thúc; trong PostgreSQL, một row lock wait có thể xuất hiện qua `transactionid`, không nhất thiết một dòng `tuple` dễ đọc trong `pg_locks`.
- **Lock chain:** A chặn B; B giữ một tài nguyên khác làm C chờ. Hủy “waiter cuối” có thể không xử lý được blocker gốc.

Không dùng số lượng `pg_locks` lớn làm kết luận lỗi: đa số lock được cấp (`granted=true`) là trạng thái bình thường.

### 5.2. PostgreSQL: quan sát người chờ và PID đang chặn

```sql
SELECT
    a.pid AS waiting_pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS waiting_transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
  AND (
      a.wait_event_type = 'Lock'
      OR cardinality(pg_blocking_pids(a.pid)) > 0
  )
ORDER BY waiting_transaction_age DESC NULLS LAST
LIMIT 50;
```

`pg_blocking_pids` trả về các PID đang chặn theo logic của PostgreSQL; một session có thể có nhiều blocker. Tập đó là **quan sát hiện tại** và thay đổi nhanh. Nếu không đủ quyền, thông tin có thể bị hạn chế. Đừng tự động coi mọi PID được trả về là phiên “có lỗi”; tìm transaction đang giữ khóa và lý do nghiệp vụ của nó.

### 5.3. Quan sát chi tiết các phiên là blocker

```sql
WITH waiting AS (
    SELECT
        a.pid AS waiting_pid,
        unnest(pg_blocking_pids(a.pid)) AS blocking_pid
    FROM pg_stat_activity AS a
    WHERE a.datname = current_database()
      AND a.wait_event_type = 'Lock'
)
SELECT
    w.waiting_pid,
    w.blocking_pid,
    b.application_name AS blocker_application,
    b.state AS blocker_state,
    now() - b.xact_start AS blocker_transaction_age,
    b.wait_event_type AS blocker_wait_type
FROM waiting AS w
LEFT JOIN pg_stat_activity AS b ON b.pid = w.blocking_pid
ORDER BY blocker_transaction_age DESC NULLS LAST
LIMIT 50;
```

Mục tiêu là phân biệt **waiter** và **blocker**. Nếu blocker ở trạng thái `idle in transaction`, ứng dụng có thể đã hoàn tất câu SQL nhưng **chưa COMMIT/ROLLBACK**, nên vẫn giữ lock hoặc snapshot. Nếu blocker cũng đang chờ tài nguyên khác, phải đi tiếp chuỗi thay vì xử lý một PID tùy tiện.

### 5.4. Vì sao transaction giữ khóa lâu?

Các mẫu thường gặp:

- Mở transaction quá sớm, sau đó gọi HTTP/đối tác hoặc thực hiện thao tác dài.
- Lấy lock theo thứ tự khác giữa hai code path.
- Câu `UPDATE` ảnh hưởng quá nhiều hàng, thiếu predicate hoặc pagination.
- DDL/migration chạy cạnh traffic OLTP.
- Một worker bị treo nhưng connection/transaction chưa đóng.
- ORM giữ session qua nhiều bước hoặc transaction boundary không rõ.
- Quá nhiều writer cùng cập nhật một “hot row” (counter, balance, sequence của một entity).

Trước khi xử lý, đánh giá transaction có **tác động dữ liệu/side effect** hay không, ai sở hữu, khả năng rollback, và hành động nào được phê duyệt.

### 5.5. Đừng kill blocker theo phản xạ

Hủy query hoặc terminate session có thể làm DB rollback transaction, giải phóng khóa, nhưng:

- Ứng dụng có thể đã gọi đối tác hoặc gửi message trước khi rollback.
- Retry có thể phát sinh trùng nếu thiếu idempotency.
- Rollback một transaction lớn có thể tốn thời gian và tài nguyên.
- Một thao tác bảo trì hợp lệ có thể phải chạy để phục hồi hệ thống.
- Nếu nguyên nhân gây lock vẫn còn, một transaction khác sẽ sớm trở thành blocker.

Chỉ người có quyền theo runbook mới đánh giá **cancel/terminate/rollback**, có kế hoạch xác minh và truyền thông. **Các ví dụ trong bài cố ý không chứa lệnh terminate hoặc thao tác thay đổi dữ liệu production.**

## 6. Deadlock: phát hiện chu trình chờ, không nhầm với chờ khóa kéo dài

### 6.1. Ví dụ hai giao dịch

- Transaction **T1** khóa bản ghi order A, sau đó muốn khóa order B.
- Transaction **T2** khóa order B, sau đó muốn khóa order A.
- T1 chờ T2 nhả B; T2 chờ T1 nhả A → **vòng chờ**.

```mermaid
flowchart LR
    T1["Transaction T1"] -->|"Đang giữ lock"| A["Order A"]
    T2["Transaction T2"] -->|"Đang giữ lock"| B["Order B"]
    T1 -.->|"Chờ lock trên"| B
    T2 -.->|"Chờ lock trên"| A
```

Trong PostgreSQL, hệ thống phát hiện deadlock sau thời gian kiểm tra cấu hình và thường **hủy một transaction nạn nhân** để phá vòng. Vì vậy sau khi có deadlock error, vòng cụ thể có thể đã biến mất khỏi `pg_stat_activity`. Cần xem **deadlock log và transaction/query history**, không chỉ snapshot lúc sự cố đã qua.

### 6.2. Phân biệt ba tình huống

| Hiện tượng | Có chu trình chờ? | Cách hiểu |
|---|---|---|
| Lock wait thông thường | Không nhất thiết | Một transaction đợi transaction khác hoàn tất; có thể tự giải tỏa |
| Deadlock | **Có** | Vòng chờ không thể tiến nếu không phá; DB chọn victim hoặc cơ chế tương ứng |
| Lock timeout | Không nhất thiết | Một statement/transaction vượt thời hạn chờ khóa và bị hủy theo cấu hình |

Lỗi `lock_timeout` không đồng nghĩa hệ thống phát hiện deadlock. `statement_timeout` có thể bao gồm nhiều dạng chờ/thực thi; `pool acquisition timeout` thường phát sinh **trước khi query có connection**. Loại lỗi giúp chọn hướng kiểm chứng nhưng không thay thế trace.

### 6.3. Quan sát deadlock qua thống kê và log

Trong PostgreSQL, thống kê cấp database thường có bộ đếm deadlock tích lũy:

```sql
SELECT
    datname,
    deadlocks,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

Bộ đếm **không phải số deadlock trong 5 phút hiện tại**. Cần so mức tăng giữa hai mốc và xét `stats_reset`; thêm bằng chứng từ log error phù hợp, ứng dụng, transaction IDs và phiên bản triển khai. Log deadlock có thể chứa SQL hoặc tên đối tượng nhạy cảm, chỉ lưu ở kênh có phân quyền.

### 6.4. Nguyên nhân hệ thống và cách giảm nguy cơ

- Khác **thứ tự lấy khóa** giữa các thao tác cập nhật cùng entity.
- Transaction quá dài và giữ nhiều lock.
- Batch cập nhật nhiều bản ghi theo thứ tự không ổn định.
- Mẫu retry/parallelism khiến giao dịch va vào cùng tài nguyên.
- DDL và DML tranh chấp lock theo thứ tự khó dự đoán.
- Application lock kết hợp DB lock gây chu trình vượt nhiều lớp.

Cải tiến thường là chuẩn hóa **thứ tự cập nhật**, thu hẹp transaction, giảm contention trên hot key, tránh I/O bên ngoài bên trong transaction, chia batch và dùng retry có giới hạn **chỉ khi nghiệp vụ bảo đảm an toàn**.

### 6.5. Retry deadlock phải kiểm soát tính đúng đắn

Một deadlock victim có thể bị rollback transaction tại DB, nhưng công việc bên ngoài transaction (gửi email, gọi payment, phát event không qua outbox) **có thể đã xảy ra**. Trước khi retry:

1. Xác định lỗi và transaction boundary thực.
2. Kiểm tra kết quả nghiệp vụ của attempt trước, nhất là giao dịch tiền.
3. Dùng idempotency key hoặc cơ chế chống trùng đã được kiểm chứng.
4. Giới hạn số lần, exponential backoff và jitter theo policy.
5. Theo dõi tác động retry tới pool, lock và DB.
6. Nếu deadlock rate tăng nhanh, **không tăng retry vô hạn**; cần giảm cạnh tranh và sửa lock ordering.

## 7. Connection pool cạn: phân biệt pool ứng dụng, proxy và giới hạn DB

### 7.1. Ba tầng kết nối dễ bị nhầm

```mermaid
flowchart LR
    R["Request đang chờ"] --> P["App connection pool"]
    P --> X["Connection proxy / PgBouncer nếu có"]
    X --> DB["PostgreSQL server sessions"]
    DB --> Q["SQL thực thi hoặc chờ lock/IO"]
```

Ứng dụng có thể hết connection **trong pool của chính nó** khi tất cả connection đang bị giữ; DB server vẫn còn slot. Ngược lại, một ứng dụng không lấy được connection mới vì DB hoặc proxy đã đạt giới hạn; tăng `maxPoolSize` ở app có thể làm tình hình tệ hơn.

Nếu dùng proxy connection pooling như PgBouncer, cần phân biệt **client connections** và **server connections**. Pool mode (session/transaction/statement) ảnh hưởng semantics session, prepared statements và transaction; **không đổi mode trong incident mà chưa đánh giá tương thích**.

### 7.2. Metric bắt buộc của pool

| Metric | Diễn giải | Cần so với |
|---|---|---|
| **Pool max / configured size** | Giới hạn connection mỗi instance/pool | Số instance, autoscaling, DB/proxy capacity |
| **Active / borrowed** | Connection đang được application mượn | Hold time và số transaction hữu ích |
| **Idle / available** | Connection sẵn sàng cho request mới | Sự phân phối tải và khả năng leak |
| **Pending / waiters** | Request đang chờ mượn connection | Pool acquire latency, request concurrency |
| **Acquisition timeout/error** | Request không lấy được connection trước hạn | App SLI, error class, timeout setting |
| **Connection hold time** | Thời gian app giữ connection, kể cả lúc chưa query | DB query time, application code path |
| **New connection rate** | Nhịp mở/đóng connection | Kết nối churn, TLS/auth, DB CPU |
| **DB active/idle/idle-in-transaction** | Tình trạng session trên DB server | Lock waits, transaction age và pool/proxy mapping |

Lưu ý: connection trạng thái `idle` tại DB **không nhất thiết rảnh ở ứng dụng**. App có thể mượn connection rồi không trả, dù chưa gửi query và DB hiển thị `idle`. Muốn chẩn đoán leak phải có metric **borrowed/hold time** và trace ứng dụng, không chỉ `pg_stat_activity`.

### 7.3. Tính giới hạn lý thuyết qua nhiều instance

Giả sử 12 pod, mỗi pod có pool tối đa 20 connection:

```text
Potential application connections = 12 * 20 = 240

PostgreSQL max_connections = 200  (giả định)
Practical budget for this service < 200
  vì còn admin/reserved connections, các service khác và maintenance
```

Số 240 là **trần lý thuyết** nếu mọi pool mở hết, không phải số connection đang dùng thực tế. Với `max_connections=200`, hệ thống không thể mở 240 server sessions đồng thời từ service này nếu không có pooling/multiplexing hoặc cơ chế giới hạn khác. Tăng replicas từ 12 lên 20 có thể tăng trần lý thuyết lên 400, **làm nặng thêm connection pressure**.

Đánh giá capacity phải xem **tổng tất cả application pools, batch jobs, background workers, admin sessions và proxy** cùng phân bổ kết nối thực tế. Không tính riêng một deployment rồi cho rằng còn nhiều slot.

### 7.4. SQL đọc để quan sát trạng thái connection DB

```sql
SELECT
    application_name,
    state,
    wait_event_type,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type
ORDER BY sessions DESC
LIMIT 50;
```

Khi cần xem transaction mở quá lâu, có thể dùng:

```sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start
LIMIT 50;
```

Đây là **snapshot toàn database đang kết nối tới tên DB hiện tại**, không chứng minh pool nào đã “leak”. Các phiên có quyền hạn khác hoặc chạy qua connection proxy có thể cần dữ liệu mapping ngoài DB. Một transaction lâu không nhất thiết sai nếu là job hợp lệ, nhưng cần owner và tác động.

### 7.5. Những nguyên nhân pool saturation thường gặp

- Query/lock wait làm connection bị giữ lâu.
- Code không trả connection về pool ở mọi nhánh lỗi/cancellation.
- Mở transaction rồi chờ API/đối tác.
- Burst traffic cao hơn năng lực xử lý.
- Retry storm sau timeout tạo nhiều request hơn tải thật.
- Autoscaling tăng số pool riêng, gây bùng nổ server connections.
- Proxy/DB từ chối thêm server connections.
- Connection churn do lifetime, reset, lỗi mạng hoặc credential.
- Một tuyến service chậm khiến request phía trước giữ connection quá lâu.
- Pool được phân mảnh theo tenant/role/database; mỗi pool nhỏ nhưng tổng slot lớn.

**Không mặc định tăng pool size là mitigation.** Nếu bottleneck là DB CPU, lock, I/O hoặc throughput, tăng concurrency có thể tăng contention và tail latency.

## 8. Timeout: phân loại theo nơi phát sinh và hậu quả

### 8.1. Nhiều timeout với ý nghĩa khác nhau

| Timeout | Nơi thường phát sinh | Có thể xảy ra khi chưa gửi SQL? | Điều cần kiểm tra |
|---|---|---|---|
| **Pool acquisition timeout** | Ứng dụng chờ mượn connection | **Có** | Pool busy/idle/waiters, hold time |
| **Connection/connect timeout** | Khi tạo kết nối tới DB/proxy | **Có** | DNS/network/TLS/auth, server slots, proxy |
| **Lock wait timeout** | DB khi SQL chờ lock | Không | Blockers, lock mode, transaction length |
| **Statement/query timeout** | DB hoặc driver chặn query chạy quá lâu | Thường sau khi gửi query | SQL runtime, wait event, cancellation semantics |
| **Request/client timeout** | Gateway, HTTP client, ứng dụng | **Có** | Toàn bộ trace; DB vẫn có thể đang xử lý |
| **Transaction timeout** | Hệ thống/framework giới hạn transaction | Tùy triển khai | Transaction boundary, rollback và side effects |
| **Idle-in-transaction timeout** | DB chấm dứt session giữ transaction không hoạt động quá lâu | Không phải query duration | Code path để mở transaction rồi bỏ idle |

Một `request timeout` không đảm bảo đã hủy query hoặc rollback ở DB. Nếu client bỏ kết nối, DB có thể tiếp tục công việc trong một khoảng thời gian; cần xác minh trạng thái transaction, đặc biệt trước retry thao tác ghi.

### 8.2. Đừng “sửa” bằng cách tăng mọi timeout

Tăng timeout có thể làm request treo lâu hơn, giữ pool lâu hơn và chuyển vấn đề từ lỗi nhanh thành nghẽn trên diện rộng. Giảm timeout quá mạnh cũng có thể gây nhiều retry và tăng tải.

Trước khi thay đổi, cần biết:

1. **Ai đang chờ ai?**
2. **Timeout nào nổ đầu tiên?**
3. **Hệ thống có khả năng cancel/rollback thực sự không?**
4. **Retry có idempotency và giới hạn không?**
5. **Deadline nghiệp vụ** còn đáp ứng nếu đợi lâu hơn không?

Thay đổi cấu hình phải có owner, phạm vi, thời điểm áp dụng, phương án rollback và đo lường tác động.

## 9. Cây quyết định điều tra khi thời gian rất hạn chế

```mermaid
flowchart TD
    A["Người dùng báo DB timeout / latency cao"] --> B["Xác nhận journey, nhóm ảnh hưởng và chất lượng telemetry"]
    B --> C{"Pool acquisition wait cao trước khi gửi query?"}
    C -->|"Có"| D["Xem borrowed/idle/pending, hold time, connection budget"]
    C -->|"Không hoặc chưa rõ"| E["Xem DB active query, wait event và query fingerprint"]
    D --> F{"Connection giữ lâu do query/lock?"}
    F -->|"Có"| E
    F -->|"Không/không rõ"| G["Xem leak, connect errors, proxy, autoscaling/retry storm"]
    E --> H{"Có lock wait/blocking PID?"}
    H -->|"Có"| I["Tìm root blocker và transaction/owner"]
    H -->|"Không"| J["Xem plan, CPU, IO, query storm và capacity"]
    I --> K{"Có deadlock error/log?"}
    K -->|"Có"| L["Phân tích vòng chờ, victim, thứ tự lock và retry"]
    K -->|"Không"| M["Phân tích contention và thời gian giữ lock"]
    G --> N["Chọn mitigation có owner và quyền"]
    J --> N
    L --> N
    M --> N
    N --> O["Xác minh user journey, pool/DB metrics và dữ liệu"]
    O --> P{"Tác động giảm bền vững và correctness đạt?"}
    P -->|"Chưa"| B
    P -->|"Đạt"| Q["Monitoring/resolution theo policy; lưu timeline và hậu kiểm"]
```

Sơ đồ không buộc chọn đúng một nguyên nhân. Có thể **đồng thời** có plan chậm, lock contention và pool wait; phân tích phải tìm **điểm nghẽn gốc có thể thay đổi an toàn** thay vì chỉ làm đẹp metric hạ nguồn.

### 9.1. Các câu hỏi nên trả lời trong vài phút đầu

- API chậm **trước** hay **sau** khi mượn connection?
- Nếu đã vào DB, session đang active vì CPU/I/O hay đang chờ resource?
- Có cụm waiter và root blocker không, blocker thuộc service/transaction nào?
- Deadlock log có vòng chờ hoặc victim rollback không?
- Pool nào đang saturated: service/pod/tenant? DB slots có thực sự hết?
- Gần đây có migration, batch, rollout, tăng traffic, thay đổi index/config hoặc autoscale không?
- Truy vấn timeout có thể đã commit hoặc gây side effect bên ngoài không?
- Làm gì **ít rủi ro nhất** để giảm hậu quả người dùng trước khi tìm root cause đầy đủ?

## 10. Giảm thiểu an toàn theo nguyên nhân

### 10.1. Bảng quyết định mitigation

| Nhóm sự cố | Biện pháp có thể cân nhắc | Tác dụng kỳ vọng | Rủi ro/điều kiện |
|---|---|---|---|
| Query nặng sau rollout | Tạm dừng rollout/feature, giới hạn query tốn tài nguyên, quay về đường đã kiểm chứng | Giảm tài nguyên bị chiếm | Rollback code không tự giải quyết dữ liệu sai hoặc migration |
| Report/batch chiếm tài nguyên OLTP | Hoãn/giới hạn batch, chuyển lịch hoặc nguồn đọc phù hợp | Trả capacity cho giao dịch trọng yếu | Backlog/deadline báo cáo và replica staleness |
| Lock chain do transaction dài | Phối hợp owner để hoàn tất/rollback an toàn, thu hẹp transaction theo quy trình | Giải phóng lock và giảm waiter | Transaction có side effects; hủy tùy tiện có thể tạo lỗi dữ liệu |
| Deadlock tăng | Giảm concurrency ở đường gây tranh chấp, sửa lock order, retry có giới hạn/idempotency | Giảm vòng chờ lặp lại | Retry không an toàn có thể trùng thanh toán |
| Pool thiếu vì connection bị giữ lâu | Tìm hold-time, leak hoặc transaction kéo dài, giới hạn tải mới, sửa release path | Giải phóng pool đúng nguồn | Đóng phiên có thể làm rollback, retry hoặc gián đoạn |
| DB sắp hết connection | Giảm pool tổng/scale hợp lý, giảm connection churn, tối ưu proxy theo policy | Tránh vượt giới hạn DB | Giảm pool quá đột ngột gây acquisition wait; tăng max có rủi ro bộ nhớ |
| Retry storm | Cấu hình backoff/jitter/circuit-breaker/admission control đã thử | Giảm tải khuếch đại | Có thể từ chối thêm request; cần thông báo người dùng |
| DDL/migration tạo contention | Pause/đánh giá migration theo runbook, chọn phương án đổi schema an toàn | Giảm lock ảnh hưởng OLTP | Dừng migration giữa chừng có thể để lại trạng thái cần phục hồi |

**Không dùng “kill tất cả query dài” như một nguyên tắc.** Query hợp lệ có thể đang khôi phục dữ liệu, tạo checkpoint hoặc xử lý giao dịch trọng yếu. Mọi thao tác cancel/terminate, đổi pool, thay index hoặc DDL cần xem quyền, blast radius, side effects và đường rollback.

### 10.2. Quản lý retry và admission

Một request timeout có thể kích hoạt nhiều lớp retry: client → gateway → application → DB driver → worker. Nếu mỗi lớp tự retry ba lần, tải có thể nhân lên rất nhiều (phụ thuộc logic thực tế). Đội ứng cứu cần biết **lớp nào được phép retry**, độ trễ ngẫu nhiên (jitter), tổng số attempts và idempotency.

Trong một sự cố pool/lock, giảm concurrent arrivals hoặc **ngừng batch phụ** đôi khi an toàn hơn tăng pool hoặc số worker. Tuy nhiên load shedding gây tác động tới người dùng thật; cần đo nhóm bị từ chối, ưu tiên hành trình trọng yếu và truyền thông rõ degraded mode.

### 10.3. Biện pháp “chạy được” chưa đủ để giảm severity

Sau rollback, pool pending về 0 nhưng vẫn còn giao dịch pending cần đối soát; query lock đã hết nhưng dashboard đơn hàng vẫn stale; app đã reconnect nhưng ghi vẫn lỗi. IC không hạ mức chỉ vì metric kỹ thuật cải thiện. Điều kiện phục hồi phải xét **availability, latency, correctness, backlog và độ bền mitigation**.

## 11. Phối hợp Incident Command khi DB đang nghẽn

### 11.1. Chia vai trò để không gây thay đổi chồng chéo

| Vai trò | Nhiệm vụ chính |
|---|---|
| **Incident Commander** | Điều phối severity/priority, tập trung giảm hại, quản lý quyết định, stakeholder và mốc review |
| **App / Service On-call** | Đo pool wait, trace request, retry, application release; xác minh journey sau mitigation |
| **DBA / Database SME** | Phân tích `pg_stat_activity`, blockers, capacity, plan, deadlock, failover; tư vấn thao tác DB đúng quyền |
| **Technical Lead** | Đánh giá lựa chọn và trade-off, phân công người thay đổi, tránh nhiều thao tác cạnh tranh |
| **Impact / Observability Lead** | Phân tổ user/tenant/region, đối chiếu metric app và DB, kiểm tra chất lượng telemetry |
| **Data / Business Owner** | Kiểm tra transaction đã commit, hậu quả tiền/đơn/đối soát, nghĩa vụ nghiệp vụ |
| **Comms / Scribe** | Ghi timeline, bằng chứng, thông báo trạng thái và điều chưa biết |

IC không cần tự chẩn đoán mọi query; DBA có thể đề xuất thao tác kỹ thuật, nhưng hành động thay đổi production hoặc gây rollback dữ liệu phải có **người có thẩm quyền**.

### 11.2. Decision log tối thiểu

Một bản ghi nên có:

- **Điều được quan sát:** thời điểm, nguồn, phạm vi, tỷ lệ lỗi và độ tin cậy.
- **Định vị nghẽn:** app pool acquire, DB execution, lock chain, deadlock hay chưa xác định.
- **Hành động chọn:** ví dụ giới hạn concurrency report, rollback release, pause batch.
- **Lý do và trade-off:** giảm ảnh hưởng cho checkout, nhưng báo cáo có thể trễ.
- **Người ra quyết định và người thực thi** theo quyền.
- **Bằng chứng hậu thao tác:** pool wait, blocking sessions, journey success, DB resource và correctness.
- **Mốc đánh giá tiếp và điều kiện rollback** nếu mitigation không đạt.

Giữ lịch sử severity đỉnh, ngay cả khi dịch vụ khôi phục. Không âm thầm sửa timeline theo nguyên nhân biết được sau sự cố.

## 12. Bảy tình huống ứng cứu minh họa

### Tình huống A — API timeout do connection pool ứng dụng bão hòa

**Quan sát:** API checkout p95 6 giây; pool max mỗi pod là 16, active 16, pending requests tăng; DB query đã thực thi có p95 dưới 120 ms.

**Giả thuyết:** Connection bị giữ lâu bởi code path hoặc transaction/trace không đo đúng; chưa đủ bằng chứng DB SQL chậm.

**Kiểm tra:** App acquisition wait, hold time, trace `getConnection` → `release`, DB sessions, số pod và các request đang chờ.

**Mitigation:** Giới hạn concurrency/retry theo policy, kiểm tra release path và các request đang giữ connection; không mặc định tăng pool.

**Xác minh:** Acquisition latency giảm, checkout end-to-end thành công, không phát sinh trùng thanh toán từ các request timeout trước đó.

### Tình huống B — Migration chặn cập nhật bảng giao dịch

**Quan sát:** Sau migration, nhiều `UPDATE orders` chờ `Lock`; các waiter có chung blocker transaction từ tác vụ schema.

**Giả thuyết:** DDL hoặc transaction của migration đang giữ khóa xung đột.

**Kiểm tra:** `pg_blocking_pids`, transaction age, migration timeline, mode lock, trạng thái commit/rollback và quyền owner.

**Mitigation:** DBA/Technical Lead đánh giá có thể chờ hoàn tất, dừng từng bước hoặc xử lý phiên gây chặn theo runbook; không tự terminate migration.

**Xác minh:** Lock wait giảm, giao dịch ghi hoàn tất, schema/data consistency còn đúng và migration state rõ ràng.

### Tình huống C — Deadlock do cập nhật hai ví theo thứ tự ngược nhau

**Quan sát:** Hai code path chuyển tiền khóa tài khoản nguồn/đích theo thứ tự khác nhau; deadlock errors tăng.

**Giả thuyết:** Vòng chờ theo khóa của các account IDs, victim transaction rollback.

**Kiểm tra:** Deadlock logs, transaction IDs, đường code, thứ tự khóa và tính idempotency của chuyển tiền.

**Mitigation:** Hạn chế concurrency ở đường lỗi nếu được phép, chuẩn hóa thứ tự khóa theo policy, retry chỉ khi nghiệp vụ an toàn.

**Xác minh:** Deadlock delta giảm, sổ cái và giao dịch không trùng, chuyển tiền end-to-end đúng.

### Tình huống D — `idle in transaction` giữ lock sau khi gọi bên thứ ba

**Quan sát:** Một service mở transaction, cập nhật order rồi gọi API bên ngoài; network treo, transaction vẫn mở và giữ lock.

**Giả thuyết:** External network call nằm bên trong transaction làm tăng thời gian giữ lock, tạo hàng dài waiter.

**Kiểm tra:** Transaction age, blocker state, trace ứng dụng, ảnh hưởng của việc rollback và side effect đã gọi.

**Mitigation:** Tùy tình huống, owner kết thúc/rollback an toàn transaction; giải pháp dài hạn là tách external I/O khỏi transaction hoặc dùng outbox/saga đã thiết kế.

**Xác minh:** Không còn lock wait kéo dài, order/payment state đã đối soát, không có retry trùng.

### Tình huống E — Autoscale làm cạn DB server sessions

**Quan sát:** Dịch vụ scale từ 8 lên 24 pod, mỗi pod pool max 25; DB `max_connections` giả định 400, còn các dịch vụ khác dùng cùng DB. Kết nối mới thất bại.

**Giả thuyết:** Trần kết nối lý thuyết tăng từ 200 lên 600; DB không đủ slot nếu các pool mở đồng thời. Chưa chứng minh tất cả 600 connection thực tế đang mở.

**Kiểm tra:** Actual sessions theo application_name, pool active/idle từng pod, connection errors, proxy mode, reserved slots và các service còn lại.

**Mitigation:** Phối hợp giới hạn pool/concurrency/autoscale hoặc dùng cơ chế pooling phù hợp đã thử; tránh chỉ tăng `max_connections` trong lúc DB thiếu memory.

**Xác minh:** Tạo connection ổn định, acquisition wait giảm, CPU/RAM DB không quá tải và user journeys phục hồi.

### Tình huống F — Query plan thay đổi sau rollout

**Quan sát:** Truy vấn báo cáo trên bảng lớn vốn chạy 300 ms, sau triển khai có lúc 20 giây; I/O tăng, query fingerprint tăng tổng thời gian.

**Giả thuyết:** Plan/cấu trúc dữ liệu/thống kê hoặc thay đổi parameter shape gây quét lớn; có thể cạnh tranh với OLTP.

**Kiểm tra:** Fingerprint, plan trước/sau, data distribution, phiên bản SQL và thời điểm có batch; kiểm tra lock wait trước khi kết luận CPU/IO.

**Mitigation:** Hạn chế report nặng, rollback đúng phạm vi hoặc điều chỉnh query/index đã kiểm chứng trong môi trường an toàn. Không chạy `EXPLAIN ANALYZE` DML vô điều kiện trên production.

**Xác minh:** Runtime và resource về ngưỡng, báo cáo không thiếu dữ liệu, checkout không còn suy giảm do chia sẻ DB.

### Tình huống G — Pool và lock bình thường nhưng người dùng vẫn chậm

**Quan sát:** `pg_stat_activity` không thấy nhiều waiters, query time bình thường, pool acquisition ổn, nhưng p99 API vẫn rất cao ở một vùng.

**Giả thuyết:** Nghẽn ngoài DB: DNS, API gateway, network, app queue, serialization, downstream hoặc telemetry không bao phủ nhóm lỗi.

**Kiểm tra:** Trace end-to-end, metrics edge/client, request rate, synthetic ở vùng bị ảnh hưởng, timestamp và coverage.

**Mitigation:** Mời owner đúng đường nghẽn; không tự đổi DB config chỉ vì người dùng nói “database chậm”.

**Xác minh:** Journey theo vùng và người dùng hồi phục, queue và dữ liệu downstream đúng.

## 13. Mẫu runbook và ghi nhận bằng chứng

### 13.1. YAML hồ sơ incident minh họa

Mẫu dưới đây dùng để thiết kế **hồ sơ điều tra**, không phải cấu hình production:

```yaml
incident_id: INC-DB-LATENCY-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: investigating
severity:
  current: "Theo chính sách tổ chức"
  provisional: true
  confidence: medium
impact:
  journey: checkout
  region: East
  eligible_attempts_window: "10:00-10:05 ICT"
  timeout_rate_percent: 18
  unique_users_affected: unknown
  data_correctness: "Đang đối soát payment transaction IDs"
observed:
  app_pool:
    active_at_limit: true
    acquire_wait_increased: true
    acquisition_timeout_seen: true
  database:
    active_query_cost: unknown
    lock_waits: "Đang kiểm tra"
    deadlock_delta: unknown
    connections_near_server_limit: unknown
    telemetry_freshness: "Đã kiểm tra trong scope ứng dụng"
hypotheses:
  - "Pool hold time tăng do transaction chờ lock"
  - "Retry storm làm tăng concurrency"
  - "DB connection budget không đủ sau autoscale"
tasks:
  - owner: app-oncall
    action: "Phân tích acquire/hold time và retry"
    evidence: "APM span IDs và pool metrics"
  - owner: database-oncall
    action: "Quan sát blocker, query, DB sessions"
    evidence: "Snapshot pg_stat_activity / stats"
  - owner: payment-owner
    action: "Đối soát các giao dịch timeout"
    evidence: "Transaction IDs từ hệ thống thanh toán"
decision:
  owner: incident-commander
  action: "Chưa tăng maxPoolSize khi chưa xác định bottleneck"
  next_review: "Sau khi có chứng cứ app và DB cùng cửa sổ"
recovery_gates:
  - "Checkout end-to-end đạt ngưỡng"
  - "Pool acquire wait và DB waits ổn định"
  - "Không còn transaction pending chưa có hướng xử lý"
  - "Backlog, retries và correctness được đối soát"
```

Mỗi chỉ số `unknown` phải được giữ cho đến khi có bằng chứng; không điền `false` hay `0` khi telemetry mất. Timestamps thực tế cần biểu diễn tuyệt đối kèm timezone và link chứng cứ có kiểm soát quyền.

### 13.2. Mã giả chẩn đoán theo lớp

```text
impact = verify_user_journey_and_business_outcomes()
timeline = correlate_app_db_gateway_evidence()

if app_pool_acquire_wait_is_high:
    inspect_borrowed_idle_pending_and_hold_time()
    check_total_connection_budget_across_instances()
    inspect_long_transactions_and_retries()

if db_wait_event_is_lock_or_blocking_pids_exist:
    map_waiters_to_root_blockers()
    assess_transaction_owner_and_side_effects()
    request_authorized_safe_mitigation()

if deadlock_errors_increase:
    reconstruct_lock_order_from_logs()
    review_idempotency_before_retry()
    assign_code_path_and_transaction_boundary_fix()

if db_execution_time_and_io_or_cpu_increase:
    identify_fingerprints_and_plan_changes()
    prioritize_safe_query_load_reduction()

if signals_do_not_explain_impact:
    inspect_network_gateway_app_queue_and_telemetry_coverage()

verify_mitigation_in_user_journey_and_data_correctness()
update_severity_roles_communications_and_next_review()
```

Mã giả không thực thi bất kỳ thao tác thay đổi dữ liệu. **Không nên tự động terminate sessions** từ một rule chỉ thấy `transaction_age` lớn, vì cần phân biệt công việc hợp lệ và side effects.

## 14. Xác nhận phục hồi và không hạ SEV quá sớm

### 14.1. Các cổng kiểm chứng

| Cổng | Cần chứng minh | Chưa đủ |
|---|---|---|
| **G1 — User journey** | Nhóm người dùng/vùng/tenant đã lỗi hoàn tất thao tác trong ngưỡng chất lượng | Chỉ DB health check hoặc một query nhanh |
| **G2 — Resource stability** | DB CPU/IO, pool wait, queue và số session ổn định qua cửa sổ phù hợp | Chỉ một snapshot `pg_stat_activity` đẹp |
| **G3 — Lock/deadlock** | Không còn chuỗi lock gây chặn nghiêm trọng; deadlock/error không tái tăng trên tập quan sát đủ | Một deadlock victim đã rollback |
| **G4 — Correctness** | Các request timeout đã được đối soát; không có giao dịch mất/trùng/sai chưa quản lý | API `200` hoặc client hết retry |
| **G5 — Residual work** | Job/batch bị hoãn, queue backlog, migration state và việc còn lại có owner/hạn | “Đã đóng connection” hoặc “đã restart DB” |
| **G6 — Process/communication** | IC/chủ dữ liệu xác nhận trạng thái, phần chưa biết và mốc thông báo | Ticket tự động chuyển `resolved` |

Trong hệ thống có tính chất lịch sử severity, IC có thể chuyển `state=monitoring` sau khi phục hồi nhưng **giữ peak severity**. Nếu policy cho phép điều chỉnh current severity, phải ghi bằng chứng. Không coi việc giảm `maxPoolSize` hay rollback app là phục hồi đầy đủ khi còn giao dịch thanh toán pending.

### 14.2. Điều kiện tái escalation

Đặt trước trigger như:

- Pool acquire wait và timeout tăng lại khi traffic hồi phục.
- DB active/waiting sessions hoặc lock chain lan sang tenant khác.
- Deadlock rate tăng do retry hoặc batch chạy lại.
- Backlog/retention, nghiệp vụ hoặc deadline tăng rủi ro.
- Query load quay lại khi cache hết TTL hay báo cáo chạy tiếp.
- Phát hiện giao dịch trùng, sai tiền hoặc mất dữ liệu từ các request timeout.
- Telemetry mất freshness/coverage khiến không chứng minh được điều kiện an toàn.

Khi có trigger, quay lại điều tra có kiểm soát và đánh giá severity/priority theo chính sách, không chờ đến lúc toàn hệ thống outage.

## 15. Truyền thông trong sự cố performance có hậu quả dữ liệu

### 15.1. Cấu trúc cập nhật không gây hiểu nhầm

Một bản cập nhật nên có: **điều đã xác nhận**, **tác động đối với người dùng**, **phân loại nguyên nhân đang điều tra**, **biện pháp và hiệu quả đã kiểm chứng**, **rủi ro dữ liệu chưa rõ**, **người chịu trách nhiệm** và **mốc tiếp theo**.

Ví dụ:

> **10:24 ICT — Checkout vùng Đông đang phục hồi sau nghẽn DB**
>
> **Đã xác nhận:** Tỷ lệ timeout trên lượt checkout đủ điều kiện đã giảm trong cửa sổ 10:18–10:23. Pool acquisition wait của ứng dụng giảm sau khi tạm hoãn batch report có kiểm soát.
>
> **Đang xác minh:** Một số request trước đó có thể đã commit nhưng không trả response; payment owner đang đối soát theo transaction ID. Nguyên nhân gốc của lock waits chưa kết luận.
>
> **Mitigation:** Batch phụ đang tạm hoãn, on-call theo dõi lock wait và thời gian giữ connection; chưa thay đổi DB connection limit.
>
> **Trạng thái:** IC giữ severity/state theo policy cho đến khi xác minh checkout end-to-end và correctness.
>
> **Cập nhật tiếp:** Sau vòng đối soát và khi có kết quả theo dõi qua cửa sổ tải tiếp.

Không nói “dữ liệu an toàn” chỉ vì query trở nên nhanh; không nói “đã xảy ra deadlock” chỉ vì có lock waits. Nếu tác động liên quan thanh toán, dữ liệu nhạy cảm hoặc nghĩa vụ pháp lý, đầu mối tương ứng cần phê duyệt thông điệp theo quy định.

### 15.2. Giao tiếp giữa ứng dụng và DBA

Tránh các yêu cầu mơ hồ như “DB đang chậm, kill giúp”. Một yêu cầu hữu ích:

> “INC-DB-EXAMPLE, checkout timeout 18% vùng Đông từ 10:00. Pool wait tăng, app đang giữ connection lâu. Cần DBA xác minh chuỗi blocker và transaction owner trong cửa sổ 10:05–10:10, đề xuất lựa chọn ít rủi ro nhất để giảm lock wait. App on-call đang giảm retry; payment owner đối soát transaction IDs. Không hủy session trước khi xác định side effects và người có quyền phê duyệt.”

Thể hiện **mục tiêu, phạm vi, nguồn chứng cứ, người ra quyết định và điều kiện an toàn**; có backup route nếu người chuyên môn không ACK.

## 16. Diễn tập và postmortem không đổ lỗi

### 16.1. Bài tập tabletop

**Diễn tập A — Pool đầy nhưng DB chưa hết kết nối.** Cung cấp metric 16/16 borrowed, 70 pending, DB chỉ 40 active sessions và một số app connection hold time dài. Nhóm phải tránh vội tăng `max_connections` và truy trace trả connection.

**Diễn tập B — Một transaction chặn 200 request.** Cung cấp `pg_blocking_pids`, blocker ở `idle in transaction` và một cuộc gọi HTTP bên ngoài đang treo. Nhóm xác định chủ transaction, đánh giá rollback/side effects và lựa chọn containment có quyền.

**Diễn tập C — Deadlock sau retry.** Chỉ số deadlocks tích lũy tăng, nhiều request tiền bị retry. Nhóm phân biệt deadlock với lock timeout, phân tích lock ordering và bảo đảm idempotency.

**Diễn tập D — Autoscale tạo connection storm.** Từ 8 lên 24 pod làm tăng trần pool lý thuyết vượt DB capacity. Nhóm tính budget, chọn giảm concurrency/rate và kiểm tra impact theo vùng.

**Diễn tập E — Query bị chậm vì plan đổi.** Truy vấn dùng index trước đây chuyển sang scan lớn sau dữ liệu tăng; nhóm kiểm tra SQL fingerprint/plan và chọn mitigation không gây DDL nguy hiểm.

**Diễn tập F — Metric đẹp nhưng hậu quả còn.** Pool và lock trở lại bình thường, nhưng 35 thanh toán chưa biết đã commit hay không. Nhóm phải giữ workstream correctness, xây cổng recovery và thông báo khách hàng đúng căn cứ.

### 16.2. Câu hỏi postmortem

- Vì sao app không ghi **pool acquisition wait và connection hold time** cùng trace?
- Có **thời gian transaction mở** hoặc trạng thái `idle in transaction` được giám sát không?
- Vì sao một batch/report có thể cạnh tranh tài nguyên với OLTP mà không có giới hạn?
- Có alert về **blocker chain/deadlock delta**, không chỉ query duration không?
- Tổng pool max qua các pod, job và proxy có vượt budget DB được thiết kế không?
- Retry storm có khuếch đại tải và làm đứt cam kết idempotency không?
- DBA và app owner có thống nhất **timeout semantics** và thời điểm commit của các giao dịch quan trọng không?
- Có thao tác hủy query hoặc restart thiếu xem xét side effects hay không?
- Tiêu chí `resolved` có yêu cầu **đối soát giao dịch timeout**, độ bền mitigation và backlog không?
- Handoff/communication có truyền đạt **confirmed/suspected/unknown**, owner và thời điểm xét lại không?

Cải tiến nên có **owner, hạn và tiêu chí nghiệm thu**: tracing theo tầng, pool budget và autoscale guardrail, alert lock wait, transaction boundary, chuẩn hóa lock ordering, workload isolation, retry/idempotency test, SQL plan regression test, dashboard business journey và diễn tập.

## 17. Checklist điều tra và ứng cứu nhanh

- [ ] Đã xác định **user journey, nhóm ảnh hưởng, thời điểm và business deadline**.
- [ ] Đã tách **pool wait, connect time, query execution/wait, application queue và client timeout**.
- [ ] Đã kiểm tra telemetry freshness, sample count và các vùng/tenant chưa đo.
- [ ] Đã nhận diện query fingerprint, plan/cost, lock/IO/CPU wait thay vì đoán từ `5xx`.
- [ ] Đã phân biệt **lock wait thường, root blocker, deadlock và timeout**.
- [ ] Đã dùng bằng chứng phiên giao dịch, `pg_blocking_pids`, log và transaction owner theo quyền.
- [ ] Không suy deadlock chỉ từ **một PID đang chờ**.
- [ ] Đã kiểm tra **pool active/idle/pending/hold time**, app release và connection lifecycle.
- [ ] Đã tính **tổng giới hạn pool qua instance, service và proxy** so với DB connection budget.
- [ ] Đã kiểm tra **retry storms, worker concurrency, batch và autoscaling**.
- [ ] Không tăng pool, timeout hoặc `max_connections` khi chưa biết bottleneck thật.
- [ ] Mọi thao tác dừng query/transaction, đổi schema, pause batch đều có **thẩm quyền, trade-off, kế hoạch xác minh và rollback**.
- [ ] Đã giữ **transaction IDs, trace IDs, log/metric snapshots**, không lộ SQL hoặc dữ liệu nhạy cảm.
- [ ] Đã kiểm tra **request timeout có thể đã commit** và hậu quả trùng giao dịch trước retry.
- [ ] Đã giao **IC, app on-call, DBA, data/business owner và comms** khi phù hợp.
- [ ] Sau mitigation, đã xác minh **user journey, pool/DB stability, correctness, backlog và recurrence**.
- [ ] Đã cập nhật severity/state theo policy và **giữ lịch sử severity đỉnh**.
- [ ] Có truyền thông về **điều đã xác nhận, điều chưa biết, hành động và mốc tiếp theo**.
- [ ] Đã ghi việc cải tiến có owner từ postmortem và diễn tập.

**Ghi nhớ:** “Database chậm” là **triệu chứng**, không phải chẩn đoán. Đi theo đường request từ ứng dụng tới pool, connection, query, lock và nguồn lực DB; phân biệt lock wait với deadlock; tìm blocker trước khi thay đổi timeout hoặc pool; và chỉ xác nhận phục hồi khi **người dùng thực sự hoàn thành công việc, dữ liệu đúng và hệ thống ổn định**.
