# Đặt giới hạn thời gian, tài nguyên và hành vi khi kiểm tra quá hạn

Một pipeline nhận 10 triệu bản ghi và chạy ba quy tắc chất lượng. Dashboard báo **100% PASS**, nhưng hai phép kiểm tốn tài nguyên đã bị hệ thống dừng vì quá hạn; chỉ kết quả từ các phép kiểm hoàn tất được đưa vào báo cáo. Kết luận dữ liệu có chất lượng tuyệt đối là **không có đủ bằng chứng**. Ngược lại, một truy vấn kiểm tra chạy quá lâu có thể chiếm CPU, I/O, bộ nhớ và kết nối của cơ sở dữ liệu nghiệp vụ, gây thiệt hại vận hành dù kiểm logic đúng.

Bài **“Đặt giới hạn thời gian, tài nguyên và hành vi khi kiểm tra quá hạn”** thuộc chương **Hiệu năng và quy mô** trong module **DATA_QUALITY**. Người học thiết kế **deadline, timeout, quota, admission control, retry budget, cancellation và publish gate** cho các phép kiểm **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Bài đi từ data profiling và chỉ số DQ đến PostgreSQL, Java 17, giám sát pipeline, phân tích sai lệch kết quả và quy trình xử lý kiểm tra quá hạn.

> **Nguyên tắc:** Timeout là một **trạng thái thực thi chưa hoàn thành**, không phải bằng chứng bản ghi PASS hay dữ liệu FAIL. Một hệ thống DQ đáng tin phải vừa **giới hạn tác động tài nguyên**, vừa **công bố trung thực độ phủ kiểm chứng còn thiếu**.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **query execution time**, queue wait, connection wait, lock wait, fetch time, run deadline, freshness lag và SLA nghiệp vụ.
2. Đặt giới hạn theo **rule, partition, run, tenant, nguồn và mức độ quan trọng**.
3. Tính ngân sách còn lại theo **monotonic time**, không reset deadline khi bắt đầu retry.
4. Phân biệt **PASS, FAIL, TIMEOUT, RESOURCE_EXHAUSTED, CANCELLED, NOT_EVALUATED, UNKNOWN và NOT_APPLICABLE**.
5. Thiết kế **evaluation manifest**, không dùng tập kết quả đã tới làm mẫu số planned checks.
6. Tính coverage, pass rate có điều kiện, tỷ lệ chưa xác minh và phạm vi giá trị khả dĩ của KPI.
7. Xây **bounded queue, concurrency cap, admission/backpressure, fair-share quotas và retry policies**.
8. Hiểu tác động của scan, sort, hash, connection pool, CPU, bộ nhớ, IOPS, network và disk spill.
9. Thiết lập và phân biệt các giới hạn PostgreSQL `statement_timeout`, `lock_timeout`, `work_mem`, `temp_file_limit` cùng transaction lifecycle.
10. Dùng Java 17 `ExecutorService`, `Future.get(timeout)`, `cancel(true)`, `System.nanoTime()`, bounded `ThreadPoolExecutor` và JDBC timeout.
11. Biết giới hạn của cancellation hợp tác, tài nguyên ngoài heap, timeout client khác timeout server.
12. Thiết kế **retry với backoff, jitter, budget chung, idempotency** và giới hạn tổng tải.
13. Xây ví dụ **12 phân vùng × 3 required rules = 36 checks**: 26 PASS, 4 FAIL, 4 TIMEOUT, 2 NOT_EVALUATED.
14. Giải thích vì sao `30/36=83,33%` coverage và `26/30=86,67%` pass rate **không cho phép** kết luận dữ liệu toàn tập đạt 86,67%.
15. Thiết kế chính sách **HOLD, QUARANTINE, PROVISIONAL, REPLAY, ESCALATE** theo rule severity.
16. Viết SQL/Java mô hình hóa thời gian, tài nguyên, kết quả và kiểm toán.
17. Thiết kế benchmark, load tests, circuit breaker, capacity review và monitoring P95/P99.
18. Áp dụng checklist cùng bài tập có đáp án để xử lý lỗi quá hạn đúng cách.

## 2. Vì sao giới hạn hiệu năng là một kiểm soát chất lượng?

Một DQ job là workload thực thụ; nó có thể cạnh tranh CPU, RAM, I/O, buffer cache, lock, kết nối và ngân sách mạng với giao dịch nghiệp vụ.

| Tình huống | Hậu quả | Cơ chế kiểm soát |
|---|---|---|
| Full scan chạy không có giới hạn | Chặn báo cáo hoặc làm chậm OLTP | Query deadline, tối ưu kế hoạch |
| Hàng trăm checks đồng thời | Cạn pool, memory, DB slots | Bounded concurrency và queue |
| Sort/Hash lớn | Tràn temp disk, IOPS cao | Index/partition, work_mem/temp limit |
| SQL chờ lock | Độ trễ cao nhưng không phải CPU cao | Lock timeout và wait metrics |
| Client timeout nhưng DB vẫn chạy | Query zombie vẫn chiếm tài nguyên | Server statement timeout, cancel xác nhận |
| Retry liên tục khi quá tải | Retry storm, hệ càng chậm | Backoff/jitter/circuit breaker |
| Chỉ báo PASS/FAIL hoàn tất | Bỏ mất TIMEOUT/UNKNOWN khỏi KPI | Evaluation ledger, planned denominator |
| TIMEOUT bị coi là FAIL dữ liệu | Quy kết sai chất lượng nguồn | Tách data result và execution result |
| Tắt rule nặng để giảm độ trễ | Quality KPI đẹp giả | Rule coverage và approval gate |
| Dùng latency trung bình | Che các phân vùng đuôi P99 | Histogram/percentile và slow cohort |

**Hai mục tiêu luôn song hành:** (1) bảo vệ hệ thống; (2) không làm sai ý nghĩa bằng chứng chất lượng dữ liệu.

## 3. Ngân sách thời gian nhiều lớp

Một check thường trải qua:

~~~mermaid
flowchart LR
  A["Planned check"] --> B["Admission / queue"]
  B --> C["Connection acquire"]
  C --> D["Lock + planning"]
  D --> E["Query execution"]
  E --> F["Fetch + evaluate"]
  F --> G["Persist outcome"]
  G --> H["Aggregate and publish"]
~~~

| Đại lượng | Khoảng đo | Mục đích |
|---|---|---|
| `queue_wait_ms` | Enqueue → worker nhận | Đo backlog/admission |
| `connection_wait_ms` | Xin pool → nhận connection | Đo pool saturation |
| `lock_wait_ms` | Bắt đầu chờ lock → được lock | Chẩn đoán contention |
| `db_statement_ms` | SQL bắt đầu → kết thúc/hủy | Tối ưu query |
| `fetch_ms` | Đọc resultset → đủ dữ liệu | Network/result size |
| `check_elapsed_ms` | Check admitted → terminal state | Ngân sách check |
| `partition_elapsed_ms` | Partition bắt đầu → hết checks | SLA partition |
| `run_elapsed_ms` | Run bắt đầu → quyết định publish | Deadline toàn run |
| `event_to_availability_ms` | Business event → dữ liệu sẵn sàng | Chiều timeliness |
| `source_close_to_publish_ms` | Chốt kỳ → KPI xuất bản | Độ mới báo cáo |

**Timeout** giới hạn một thao tác hoặc giai đoạn; **deadline** giới hạn công việc từ một mốc cố định; **quota** giới hạn tài nguyên/đồng thời; **SLO** là mục tiêu quan sát trong một population. Chúng không thay thế nhau. Query có thể chạy 200 ms nhưng chờ queue 20 phút; câu SQL không chậm, song deadline báo cáo vẫn đã vi phạm.

### 3.1. Deadline tính theo monotonic clock

Trong Java, đo elapsed duration bằng `System.nanoTime()`; không dùng hiệu hai giá trị wall clock làm đồng hồ deadline vì đồng hồ có thể thay đổi do NTP. Khi audit, lưu `Instant`/`TIMESTAMPTZ`, timezone và event-time policy. Không giả định hai máy có clock đồng bộ tuyệt đối để quy kết chậm.

Nếu mỗi check có per-rule limit `B_r`, còn partition và run có thời hạn kết thúc:

\[
B_{\mathrm{available}}=
\min\bigl(B_r,\ B_{\mathrm{partition,remaining}},\
B_{\mathrm{run,remaining}}\bigr).
\]

Dành thêm một `cleanup_reserve` cho cancellation, rollback và lưu evidence:

\[
B_{\mathrm{execution}}\leq
\max(0, B_{\mathrm{available}}-B_{\mathrm{cleanupReserve}}).
\]

Nếu partition còn 300 ms và cleanup dự trù 50 ms, rule dù có cap 1.100 ms chỉ có tối đa **250 ms thực thi**. Nếu không đủ minimum useful time, có thể ghi **NOT_EVALUATED_BUDGET** thay vì chạy chắc chắn quá hạn.

## 4. Ngân sách minh họa theo quy tắc, partition và run

Giả sử kỳ kiểm có **12 phân vùng**, ba required rules, **tối đa 3 worker**, deadline toàn run **9 giây**, partition budget **1.800 ms**. Những số này chỉ để minh họa, **không phải defaults production**.

| Rule | Công việc | Server-side cap | Parent condition |
|---|---|---:|---|
| `EXPECTED_COUNT` | Đếm/đối soát bản ghi với manifest | 250 ms | Independent |
| `CUSTOMER_ID_NONBLANK` | Xác nhận ID bắt buộc có mặt | 700 ms | Independent |
| `CUSTOMER_REFERENCE` | Kiểm ID với master authoritative | 1.100 ms | NONBLANK phải PASS |

~~~text
run_wall_deadline             = 9_000 ms
partition_wall_budget         = 1_800 ms
max_active_check_workers      = 3
max_active_database_queries   = 3
max_pending_checks            = 6
lock_wait_cap                 = 200 ms
max_attempts_per_check        = 2 (chỉ retry khi được duyệt)
retry_min_backoff             = 100 ms + bounded jitter
cleanup_reserve               = 50 ms
~~~

Tổng các caps của ba rules là **2.050 ms**, lớn hơn partition budget 1.800 ms. Điều này không mâu thuẫn nếu cap là **giới hạn tối đa từng rule**, không phải thời lượng được cấp lại. Scheduler phải kiểm `remaining` trước mỗi check, không khởi động rule cuối với 1.100 ms khi chỉ còn 300 ms.

### 4.1. Phân cấp theo tính quan trọng

- **Critical gate:** kiểm trước publish, nếu không xong phải HOLD hoặc fail-closed theo policy.
- **Important:** chậm thì gắn PROVISIONAL, mở incident, có thể cho downstream sử dụng có điều kiện.
- **Diagnostic/profiling:** có thể defer sang run riêng, sample có metadata hoặc giảm ưu tiên.
- **Expensive cross-dataset accuracy:** chạy trên source/reference snapshot được pin; không bỏ kiểm chính xác nếu nghiệp vụ buộc xác minh.

Tránh đặt timeout ngắn cho mọi rule bằng nhau: COUNT trên index, dedup toàn tập và reconciliation với authority có đặc tính tài nguyên và mức độ rủi ro khác nhau. **Hạn mức phải dựa trên đo thực tế và hợp đồng kinh doanh**, không dựa trên mong muốn dashboard luôn kết thúc sớm.


## 5. Outcome: dữ liệu FAIL khác kiểm tra quá hạn

Khi DQ rule hoàn thành, nó có thể kết luận **PASS** hoặc **FAIL**. Khi nó không thể hoàn thành, phải dùng trạng thái vận hành khác:

| Trạng thái | Rule đã xác minh đủ evidence? | Ý nghĩa |
|---|---|---|
| **PASS** | Có | Snapshot/policy thỏa rule |
| **FAIL** | Có | Vi phạm rule, lưu record-level evidence |
| **TIMEOUT** | Không | Hết thời gian trước khi trả outcome |
| **RESOURCE_EXHAUSTED** | Không | Cạn RAM/temp/connections/quota, hoặc bị hệ thống từ chối |
| **CANCELLED** | Không | Run/operator/upstream yêu cầu hủy |
| **NOT_EVALUATED_DEPENDENCY** | Không | Parent condition không đáp ứng |
| **NOT_EVALUATED_BUDGET** | Không | Chưa chạy vì không còn budget |
| **NOT_APPLICABLE** | Không cần | Rule không áp dụng theo scope đã phê duyệt |
| **UNKNOWN_REFERENCE** | Không | Master không sẵn sàng hoặc chưa xác minh được |
| **ERROR_INTERNAL** | Không | Bug code, SQL syntax, kết nối/serializing |
| **STALE_RESULT** | Có, nhưng cho snapshot/version cũ | Không dùng làm PASS của lần đánh giá mới |

**TIMEOUT không phải FAIL dữ liệu.** Một hệ thống có thể **chặn publication** nếu kiểm tra critical bị timeout; đó là kết quả `publish_gate=HOLD`, không phải `rule_outcome=FAIL`.

Nên lưu tách:

~~~text
data_outcome  = PASS | FAIL | NO_RESULT
exec_outcome  = COMPLETE | TIMEOUT | RESOURCE_EXHAUSTED
              | CANCELLED | ERROR | NOT_STARTED
applicability = REQUIRED | NOT_APPLICABLE
gate_decision = ALLOW | HOLD | QUARANTINE | PROVISIONAL
cause_class   = DATA | INFRA | RULE_CODE | REFERENCE | UNKNOWN
~~~

Không gộp tất cả thành `status=FAILED`: một SQL bị hủy và một giá trị nghiệp vụ sai cần **đội sửa, bằng chứng và hướng xử lý khác nhau**.

### 5.1. Khi nào được retry?

| Trường hợp | Retry? | Ràng buộc |
|---|---|---|
| Transient network error, service 503 | Có thể | Bounded, backoff, jitter, giữ deadline |
| Lock timeout do contention | Có thể khi có điều kiện | Chờ hợp lý, không lặp nhiều concurrent jobs |
| Query timeout do full scan quá lớn | Không retry y hệt ngay | Tối ưu/partition hoặc dùng phương án được duyệt |
| Memory/temporary disk exhausted | Không retry y hệt dưới cùng tải | Giảm concurrency/size; đánh giá resource |
| FAIL đã xác nhận | Không coi retry để biến thành PASS | Sửa data hoặc re-evaluate snapshot mới |
| UNKNOWN master outage | Retry theo SLA reference | Không biến UNKNOWN thành FAIL/PASS |
| CANCELLED bởi operator | Không tự retry | Cần run/cancel policy |
| Timeout chưa rõ server query đã dừng | Không tạo query thứ hai ngay | Xác nhận cancellation và cleanup |

Một retry phải dùng **cùng idempotent evaluation key**, ghi `attempt_number` và không tạo hai kết quả terminal cùng một run/rule/entity. Nếu cần chạy lại ở input snapshot mới, tạo **evaluation generation mới**.

## 6. Rule dependencies và hành vi khi check cha không hoàn tất

Fixture có ba rule:

~~~mermaid
flowchart TD
  A["EXPECTED_COUNT"] --> D["Completeness / arrival KPI"]
  B["CUSTOMER_ID_NONBLANK"] --> C["CUSTOMER_REFERENCE"]
  B --> E["Presence KPI"]
  C --> F["Referential integrity KPI"]
~~~

Policy minh họa quy định **CUSTOMER_REFERENCE** chạy trên toàn partition **chỉ khi CUSTOMER_ID_NONBLANK=PASS**. Vì vậy:

- NONBLANK **PASS** → reference đủ điều kiện chạy.
- NONBLANK **FAIL** → reference **NOT_EVALUATED_DEPENDENCY** theo chính sách toàn-partition.
- NONBLANK **TIMEOUT** → reference **NOT_EVALUATED_DEPENDENCY**, chưa biết dữ liệu gốc đúng sai.
- NONBLANK **UNKNOWN** → reference không được giả định khả thi.
- Reference timeout → NONBLANK vẫn PASS; không hồi tố đổi nó thành FAIL.

Policy bảo thủ này **không bắt buộc cho mọi hệ**. Trong thực tế, có thể kiểm reference cho **những records có ID hợp lệ** ngay cả khi một số records thiếu ID, miễn có denominator/eligibility theo record grain và không che phần chưa đánh giá.

### 6.1. Vì sao không tạo thêm nhiều data failures?

Nếu một Customer ID trống gây **NONBLANK FAIL** và **REFERENCE SKIP**, không được tuyên bố “hai lỗi dữ liệu” từ một record khi kiểm reference chưa chạy. Ngược lại, nếu NONBLANK TIMEOUT, không có chứng cứ để tuyên bố Customer ID trống.

Một dependency DAG phải:

1. Có version và mô tả parent/child semantics.
2. Không có chu trình; kiểm graph trước deployment.
3. Được lưu trong evaluation ledger cùng `not_evaluated_reason`.
4. Có chiến lược khi parent kết thúc do timeout/cancel/resource.
5. Không biến tất cả skipped children thành **PASS**.
6. Có policy rõ cho **record-level partial evaluation** và **partition-level all-or-nothing**.
7. Tách unknown vì **thiếu nguồn master** với unknown vì **không chạy được query**.

## 7. Giới hạn tài nguyên ngoài timeout

| Tài nguyên | Dấu hiệu quá tải | Giới hạn/phòng vệ |
|---|---|---|
| CPU | DB runnable queue, high utilization | Admission, quota per job/tenant, off-peak |
| RAM JVM | GC pauses/OOM | `-Xmx`, streaming, bounded buffers |
| RAM DB | Sort/hash/worker memory tăng | Workload shaping, `work_mem` thận trọng |
| Temp disk | Hash/sort spill lớn, disk pressure | `temp_file_limit`, index/partition |
| Network | Result set lớn, slow fetch/socket stalls | Server aggregation, fetch size, I/O timeout |
| DB connections | Pool cạn, connection wait cao | Dedicated DQ pool, acquire deadline |
| Row/table locks | Lock wait/transaction contention | `lock_timeout`, short read-only tx |
| IOPS | Full scan làm OLTP chậm | Resource isolation, replica phù hợp, incremental checks |
| Queue | Backlog/age tăng | Bounded queue, rate limit, fair scheduling |
| Reference service | Lookup rate/429/503 | Batch queries, TTL/as-of, circuit breaker |

**Một giới hạn chỉ tốt khi có số đo cho biết nó đã bị chạm.** Nếu tất cả lỗi được gộp thành `TIMEOUT`, người vận hành không phân biệt lock wait, query scan chậm, pool saturation hay network trouble.

### 7.1. Bộ nhớ query PostgreSQL có tính nhân

`work_mem` là **ngưỡng bộ nhớ cho một số phép toán sort/hash** trong kế hoạch truy vấn, không phải tổng bộ nhớ tối đa cho một connection. Nhiều nodes và parallel workers có thể dùng nhiều lần giá trị này; hash còn có chính sách multiplier riêng tùy cấu hình. **Tăng `work_mem` cho mọi connection khi thêm parallelism có thể làm rủi ro OOM cao hơn.**

`temp_file_limit` hạn chế không gian các tệp tạm do một backend PostgreSQL tạo cho một số hoạt động truy vấn, **không** phải quota RAM, quota disk toàn cụm hay bảo đảm mọi loại I/O được chặn. Việc vượt mức có thể gây query error và transaction rollback, phải lưu là **RESOURCE_EXHAUSTED**, không phải data FAIL.

### 7.2. Mức đồng thời và tài nguyên phải được phối hợp

Giả sử mỗi check tốn tối đa 200 MB memory thực tế và chạy ba đồng thời, workload có thể cần gần 600 MB cho các check **chưa tính driver buffers, JVM, DB shared buffers, connection overhead và parallel query workers**. Đây là một **ước lượng**, không phải trần cứng. Không định cỡ chỉ bằng 3 × 200 nếu RAM phân bổ khác nhau giữa JVM và DB hoặc một SQL có nhiều sort/hash nodes.

**Concurrency cao không luôn giảm latency.** Khi vượt sức chứa của storage/database, thời gian mỗi check tăng, gây timeout hàng loạt và retry storm.

## 8. Admission control, backpressure và công bằng

Các jobs có thể đến nhanh hơn khả năng kiểm. Thay vì nhận vô hạn:

1. Chỉ cấp tối đa **3 active query slots** cho workload minh họa.
2. Giữ **bounded pending queue**, ví dụ 6 check jobs, không tạo thread cho mọi partition.
3. Nếu queue đầy, trả **REJECTED_CAPACITY / DEFERRED** có evidence; không chặn mãi hoặc hạ cấp thành PASS.
4. Theo dõi `queue_wait_ms` và **độ tuổi job** để không bỏ đói partition quan trọng.
5. Ưu tiên **critical gate** nhưng phải có fairness/quota để một tenant không chiếm mọi slots.
6. Bảo lưu absolute deadline của công việc khi xếp hàng; queue wait ăn vào ngân sách.
7. Chỉ launch khi đủ thời gian cho công việc hữu ích, cleanup và lưu outcome.
8. Hạn chế tốc độ nhận và tốc độ retry theo các nguồn có thẩm quyền.

### 8.1. Vì sao unbounded thread pool là nguy hiểm?

Với 1.000 planned checks, khởi tạo 1.000 threads/DB connections để “chạy song song” có thể làm memory, connection limit và context switching tăng đột ngột. Sau khi DB chậm, cả 1.000 cùng timeout và retry; hệ quá tải càng trầm trọng.

**Lợi ích của bounded executor** không phải tự động làm mọi check thành công, mà là **độ phức tạp tài nguyên có trần và trạng thái từ chối rõ ràng**.

### 8.2. Deadline có tính queue wait

Đừng bắt đầu đếm `timeout=1.100ms` chỉ khi worker đã nhận check nếu contract nói “kết thúc trong 1.100 ms kể từ lúc scheduled”. Lưu cả:

~~~text
scheduled_at / scheduled_mono_nanos
started_at
queue_wait_ms
execution_deadline_mono
completed_at
over_budget_ms
not_started_reason
~~~

Nếu scheduled workload không được nhận trước deadline, state hợp lý là `NOT_EVALUATED_BUDGET` hoặc `REJECTED_CAPACITY`, không phải PASS/FAIL.

## 9. Lựa chọn giữa full check, incremental check và sampling

| Chiến lược | Tài nguyên/độ đúng | Khi dùng |
|---|---|---|
| Full scan exact | Phủ toàn population, chi phí cao | Critical gate khi volume/budget cho phép |
| Indexed check | Exact cho predicate được index hỗ trợ | Key/null/uniqueness nếu index phù hợp |
| Incremental delta check | Chỉ đối tượng mới/đổi; cần lineage/baseline | Streaming/batch có change log tin cậy |
| Partitioned check | Chia theo ngày/tenant/hash | Workload lớn, có completeness manifest |
| Materialized aggregate | Truy vấn nhanh, có staleness/refresh policy | Dashboard và metric không đòi tức thì |
| Probabilistic/sketch | Tiết kiệm RAM, có sai số | Profiling/ước lượng distinct; không giả exact |
| Sampling | Rẻ, không đảm bảo 100% toàn tập | Cảnh báo drift, phân tích khám phá |
| Async deferred evaluation | Không chặn critical path nếu policy cho phép | Non-critical diagnostic/slow reference |

**Không được đổi từ full scan sang sample mà giữ nguyên nhãn “100% records validated”.** Cần ghi `sample_size`, sampling frame, phương pháp chọn, estimator và confidence/approximation limits. Nếu không thể hoàn thành một kiểm critical trong budget, lựa chọn đúng thường là **tối ưu, tách partition, tăng năng lực có kiểm soát hoặc HOLD** — không bỏ rule để đạt SLA hình thức.

### 9.1. Profiling giúp dự đoán chi phí

Trước khi đặt cap, ghi distribution theo partition:

- Rows, distinct keys, average/max payload size.
- Null fraction, string lengths, nested array depth.
- Join cardinality với reference, skew/hot keys.
- Query plan, row estimates so actual (trong staging).
- P50/P95/P99 query elapsed, CPU, temp bytes, cache miss.
- Connection acquisition và lock-wait distribution.
- Data drift theo tenant/source/time.
- Tỷ lệ retry, timeout, resource exhaustion theo rule.
- Tỷ lệ late/missing partitions trước source close.

**Skew** quan trọng: hai partitions cùng 1 triệu rows nhưng một partition có một khóa rất phổ biến hoặc nested payload cực lớn có thể đòi nhiều memory/CPU hơn nhiều.


## 10. Case study: 12 partition, ba rule và một run có giới hạn

Ta giả lập 12 partitions `P01`–`P12` thuộc tenant T1, business date `2026-12-09`. Mỗi partition kỳ vọng **10.000 đơn logic** từ một manifest nguồn đã đóng. Ba quy tắc kiểm như mục 4. Không có những rule `NOT_APPLICABLE` trong fixture.

- `P02`: observed count **9.998** thay vì 10.000 → `EXPECTED_COUNT=FAIL`.
- `P11`: observed count **10.010** thay vì 10.000 → `EXPECTED_COUNT=FAIL`.
- `P05`: 50 observed records có Customer ID trống → `CUSTOMER_ID_NONBLANK=FAIL`; reference bị skip theo dependency policy toàn partition.
- `P08`: ba Customer IDs có mặt nhưng không tồn tại tại MDM snapshot đã đóng → `CUSTOMER_REFERENCE=FAIL`.
- `P03`, `P06`, `P12`: `CUSTOMER_REFERENCE=TIMEOUT`.
- `P09`: `CUSTOMER_ID_NONBLANK=TIMEOUT`; reference là `NOT_EVALUATED_DEPENDENCY`.
- Những checks khác trong fixture là **PASS**.

### 10.1. Bảng trạng thái hoàn chỉnh

| Partition | EXPECTED_COUNT | CUSTOMER_ID_NONBLANK | CUSTOMER_REFERENCE |
|---|---|---|---|
| P01 | PASS | PASS | PASS |
| **P02** | **FAIL** | PASS | PASS |
| **P03** | PASS | PASS | **TIMEOUT** |
| P04 | PASS | PASS | PASS |
| **P05** | PASS | **FAIL** | **NOT_EVALUATED_DEPENDENCY** |
| **P06** | PASS | PASS | **TIMEOUT** |
| P07 | PASS | PASS | PASS |
| **P08** | PASS | PASS | **FAIL** |
| **P09** | PASS | **TIMEOUT** | **NOT_EVALUATED_DEPENDENCY** |
| P10 | PASS | PASS | PASS |
| **P11** | **FAIL** | PASS | PASS |
| **P12** | PASS | PASS | **TIMEOUT** |

Tổng cộng **36 planned evaluations**, có:

~~~text
PASS                      = 26
FAIL                      =  4
TIMEOUT                   =  4
NOT_EVALUATED_DEPENDENCY  =  2
TOTAL                     = 36
~~~

Các trạng thái ở bảng được **định trước trong fixture** để học reporting/operations, không phải kết quả timeout đã thực sự xảy ra trên một PostgreSQL đang quá tải. Nhiều phân vùng có thể hoàn tất các kiểm rẻ trong khi reference timeout; chính sách toàn-run phải phân biệt **partial results** và **run certification**.

### 10.2. Mỗi rule có số outcome khác nhau

| Rule | PASS | FAIL | TIMEOUT | SKIPPED | Total |
|---|---:|---:|---:|---:|---:|
| EXPECTED_COUNT | 10 | 2 | 0 | 0 | 12 |
| CUSTOMER_ID_NONBLANK | 10 | 1 | 1 | 0 | 12 |
| CUSTOMER_REFERENCE | 6 | 1 | 3 | 2 | 12 |
| **Tổng** | **26** | **4** | **4** | **2** | **36** |

Phần reference có **7/12** checks hoàn thành: tỷ lệ theo dữ liệu chưa đánh giá lớn, nên không thể công bố “referential integrity toàn kỳ đã được xác minh” dù cả những lần hoàn tất có nhiều PASS.

## 11. PostgreSQL: tạo fixture và kế hoạch kiểm theo manifest

Các ví dụ SQL dùng **TEMP TABLE/VIEW trong một session PostgreSQL**, không sửa production. Mục đích là **tạo ledger kết quả định trước**, tính KPI và minh họa control policy, không mô phỏng năng lực thực của scheduler/database. Một phiên bản production phải lấy partition manifest, applied rule list và snapshots từ các nguồn được phép và đã đóng.

### 11.1. Manifest 12 partitions

~~~sql
CREATE TEMP TABLE dq_perf_manifest (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    partition_id TEXT NOT NULL,
    source_snapshot TEXT NOT NULL,
    expected_rows INTEGER NOT NULL
        CHECK (expected_rows>=0),
    manifest_closed BOOLEAN NOT NULL,
    PRIMARY KEY (run_id,tenant_id,partition_id)
);

INSERT INTO dq_perf_manifest
    (run_id,tenant_id,business_date,partition_id,
     source_snapshot,expected_rows,manifest_closed)
SELECT
    'DQ-RUN-20261209',
    'T1',
    DATE '2026-12-09',
    'P'||lpad(n::TEXT,2,'0'),
    'ORD-SNAP-20261209',
    10000,
    TRUE
FROM generate_series(1,12) AS g(n);
~~~

`manifest_closed=TRUE` là giả định của bài học; production chỉ được final khi source manifest/partition close được xác minh. `expected_rows` là số bản ghi logic theo policy, không phải raw retry count.

### 11.2. Tóm tắt source observed với các lỗi có chủ đích

~~~sql
CREATE TEMP TABLE dq_perf_observed AS
SELECT
    m.run_id,m.tenant_id,m.partition_id,
    CASE
      WHEN m.partition_id='P02' THEN 9998
      WHEN m.partition_id='P11' THEN 10010
      ELSE 10000
    END::INTEGER AS actual_rows,
    CASE
      WHEN m.partition_id='P05' THEN 9950
      WHEN m.partition_id='P02' THEN 9998
      WHEN m.partition_id='P11' THEN 10010
      ELSE 10000
    END::INTEGER AS nonblank_customer_rows,
    CASE
      WHEN m.partition_id='P08' THEN 3
      ELSE 0
    END::INTEGER AS missing_mdm_refs
FROM dq_perf_manifest AS m;

ALTER TABLE dq_perf_observed
    ADD PRIMARY KEY (run_id,tenant_id,partition_id);
~~~

**Không coi summary fixture là oracle production.** Trong hệ thật, cần xác định source manifest, reference authority, effective-time snapshot và rule implementation độc lập. Những cột `nonblank_customer_rows` hay `missing_mdm_refs` ở đây là **synthetic ground truth** để minh họa; khi check bị TIMEOUT, chúng không được phép được lén dùng làm kết quả DQ đã kiểm.

### 11.3. Rule catalog và dependency

~~~sql
CREATE TEMP TABLE dq_perf_rules (
    rule_id TEXT PRIMARY KEY,
    execution_order INTEGER NOT NULL UNIQUE,
    per_rule_timeout_ms INTEGER NOT NULL CHECK (
      per_rule_timeout_ms>0
    ),
    depends_on_rule TEXT,
    severity TEXT NOT NULL CHECK (
      severity IN ('CRITICAL','HIGH','MEDIUM','LOW')
    )
);

INSERT INTO dq_perf_rules VALUES
('EXPECTED_COUNT',1,250,NULL,'CRITICAL'),
('CUSTOMER_ID_NONBLANK',2,700,NULL,'HIGH'),
('CUSTOMER_REFERENCE',3,1100,
 'CUSTOMER_ID_NONBLANK','HIGH');
~~~

Nên có rule policy version, eligibility, source/reference snapshot, rule owner và estimated cost trong registry production; fixture chỉ giữ các trường cần dùng ngay cho ví dụ.

### 11.4. Planned evaluation universe là nguồn mẫu số

~~~sql
CREATE TEMP VIEW dq_perf_plan AS
SELECT
    m.run_id,m.tenant_id,m.partition_id,
    m.business_date,m.source_snapshot,
    m.expected_rows,m.manifest_closed,
    r.rule_id,r.execution_order,
    r.per_rule_timeout_ms,r.depends_on_rule,
    r.severity
FROM dq_perf_manifest AS m
CROSS JOIN dq_perf_rules AS r;
~~~

~~~sql
SELECT rule_id,COUNT(*) AS planned_n
FROM dq_perf_plan
GROUP BY rule_id
ORDER BY rule_id;
~~~

Kết quả **12 rows cho mỗi rule, tổng 36**. **Không** tạo denominator bằng `COUNT(*)` trên bảng successful executions, vì các checks chưa từng được scheduler nhận sẽ biến mất khỏi KPI.

## 12. PostgreSQL: evaluation ledger với outcome tách bạch

### 12.1. Áp các outcome synthetic lên từng planned key

~~~sql
CREATE TEMP TABLE dq_perf_evaluations AS
WITH labeled AS (
    SELECT
        p.*,
        CASE
          WHEN p.rule_id='EXPECTED_COUNT'
           AND p.partition_id IN ('P02','P11')
            THEN 'FAIL'
          WHEN p.rule_id='CUSTOMER_ID_NONBLANK'
           AND p.partition_id='P05'
            THEN 'FAIL'
          WHEN p.rule_id='CUSTOMER_ID_NONBLANK'
           AND p.partition_id='P09'
            THEN 'TIMEOUT'
          WHEN p.rule_id='CUSTOMER_REFERENCE'
           AND p.partition_id IN ('P05','P09')
            THEN 'NOT_EVALUATED_DEPENDENCY'
          WHEN p.rule_id='CUSTOMER_REFERENCE'
           AND p.partition_id IN ('P03','P06','P12')
            THEN 'TIMEOUT'
          WHEN p.rule_id='CUSTOMER_REFERENCE'
           AND p.partition_id='P08'
            THEN 'FAIL'
          ELSE 'PASS'
        END AS outcome
    FROM dq_perf_plan AS p
)
SELECT
    run_id,tenant_id,partition_id,
    business_date,source_snapshot,
    rule_id,execution_order,depends_on_rule,
    severity,per_rule_timeout_ms,
    outcome,
    CASE
      WHEN outcome='NOT_EVALUATED_DEPENDENCY' THEN 0
      WHEN outcome='TIMEOUT' THEN per_rule_timeout_ms
      WHEN rule_id='EXPECTED_COUNT' THEN 120
      WHEN rule_id='CUSTOMER_ID_NONBLANK' THEN 280
      ELSE 450
    END::INTEGER AS elapsed_ms,
    CASE
      WHEN outcome='NOT_EVALUATED_DEPENDENCY' THEN 0
      ELSE 1
    END::INTEGER AS attempt_count,
    CASE
      WHEN outcome='TIMEOUT'
        THEN 'EXECUTION_DEADLINE'
      WHEN outcome='NOT_EVALUATED_DEPENDENCY'
        THEN 'PARENT_NOT_PASS'
      WHEN outcome='FAIL'
        THEN 'RULE_PREDICATE_VIOLATED'
      ELSE NULL
    END AS reason_code
FROM labeled;

ALTER TABLE dq_perf_evaluations
    ADD PRIMARY KEY (run_id,tenant_id,partition_id,rule_id);
~~~

Đây là ledger **được dựng bằng CASE**, không phải engine thực chạy `statement_timeout`. `elapsed_ms` và `attempt_count` cũng là số giả lập. Nó cho phép người học kiểm logic số đếm, xử lý missing outcomes và thiết kế dashboard mà không cần gây timeout thật trong DB.

### 12.2. Readback bằng SQL: quy tắc nào thiếu bằng chứng?

~~~sql
SELECT
    rule_id,outcome,
    COUNT(*) AS evaluation_n
FROM dq_perf_evaluations
GROUP BY rule_id,outcome
ORDER BY rule_id,outcome;
~~~

Kỳ vọng:

~~~text
CUSTOMER_ID_NONBLANK FAIL 1
CUSTOMER_ID_NONBLANK PASS 10
CUSTOMER_ID_NONBLANK TIMEOUT 1
CUSTOMER_REFERENCE FAIL 1
CUSTOMER_REFERENCE NOT_EVALUATED_DEPENDENCY 2
CUSTOMER_REFERENCE PASS 6
CUSTOMER_REFERENCE TIMEOUT 3
EXPECTED_COUNT FAIL 2
EXPECTED_COUNT PASS 10
~~~

### 12.3. Không nhân bản attempt thành nhiều outcomes

Một execution có thể có retry attempts, nhưng **terminal evaluation key** là `(run_id,tenant_id,partition_id,rule_id,policy_version)`. Mỗi attempt cần `attempt_id,attempt_number,started_at,finished_at,execution_outcome`. Nếu dùng bảng attempt để tính metrics mà không chọn đúng terminal record thì một TIMEOUT rồi PASS có thể bị đếm thành hai checks.

Fixture dùng primary key giản lược không có policy version vì chỉ một policy. Production cần **policy version trong key hoặc generation**, để các lần chấm lại không ghi đè nhau; giữ lịch sử theo retention/audit.


## 13. PostgreSQL: các KPI phải giữ tử số, mẫu số và phần chưa xác minh

### 13.1. Tổng hợp trạng thái và độ phủ

~~~sql
WITH counts AS (
    SELECT
      COUNT(*) AS planned_n,
      COUNT(*) FILTER (
        WHERE outcome IN ('PASS','FAIL')
      ) AS completed_n,
      COUNT(*) FILTER (WHERE outcome='PASS') AS pass_n,
      COUNT(*) FILTER (WHERE outcome='FAIL') AS fail_n,
      COUNT(*) FILTER (WHERE outcome='TIMEOUT') AS timeout_n,
      COUNT(*) FILTER (
        WHERE outcome='NOT_EVALUATED_DEPENDENCY'
      ) AS dependency_skip_n
    FROM dq_perf_evaluations
)
SELECT
    planned_n,completed_n,pass_n,fail_n,
    timeout_n,dependency_skip_n,
    planned_n-completed_n AS unverified_n,
    ROUND(
      100.0*completed_n/NULLIF(planned_n,0),2
    ) AS evaluation_coverage_pct,
    ROUND(
      100.0*pass_n/NULLIF(completed_n,0),2
    ) AS pass_among_completed_pct,
    ROUND(
      100.0*pass_n/NULLIF(planned_n,0),2
    ) AS known_pass_share_of_plan_pct
FROM counts;
~~~

Kết quả:

~~~text
planned_n = 36
completed_n = 30
pass_n = 26
fail_n = 4
timeout_n = 4
dependency_skip_n = 2
unverified_n = 6
evaluation_coverage_pct = 83.33
pass_among_completed_pct = 86.67
known_pass_share_of_plan_pct = 72.22
~~~

**Không dùng 86,67% làm quality score cuối cùng của toàn population.** Nó chỉ là **pass rate có điều kiện trên 30 checks hoàn tất**. Có sáu checks bắt buộc chưa thể xác minh và bốn FAIL đã biết. Đồng thời, một PASS ở một rule không có nghĩa toàn partition PASS tất cả các chiều chất lượng.

### 13.2. Một khoảng giá trị logic, không phải khoảng tin cậy thống kê

Trong 36 planned checks, có 26 PASS, 4 FAIL và 6 chưa biết. Tỷ lệ PASS trên toàn population **sau khi đánh giá đầy đủ** có thể nằm trong:

\[
\frac{26}{36} \leq
\operatorname{FullyResolvedPassShare}
\leq \frac{26+6}{36}.
\]

Tức:

\[
\boxed{72{,}22\% \leq
\operatorname{FullyResolvedPassShare}
\leq 88{,}89\%}.
\]

**Đây là biên logic** nếu sáu kết quả chưa biết cuối cùng đều FAIL hoặc đều PASS, với định nghĩa population giữ nguyên; **không phải confidence interval, không phải dự báo**. Nếu một số checks sau đó được chứng minh NOT_APPLICABLE, denominator có thể phải thay theo documented applicability policy; không tự trừ khỏi mẫu số chỉ vì timeout.

### 13.3. Độ phủ riêng cho từng rule

~~~sql
SELECT
    rule_id,
    COUNT(*) AS planned_n,
    COUNT(*) FILTER (
      WHERE outcome IN ('PASS','FAIL')
    ) AS completed_n,
    COUNT(*) FILTER (
      WHERE outcome='PASS'
    ) AS pass_n,
    COUNT(*) FILTER (
      WHERE outcome='FAIL'
    ) AS fail_n,
    COUNT(*) FILTER (
      WHERE outcome='TIMEOUT'
    ) AS timeout_n,
    COUNT(*) FILTER (
      WHERE outcome='NOT_EVALUATED_DEPENDENCY'
    ) AS dependency_skip_n,
    ROUND(
      100.0*COUNT(*) FILTER (
        WHERE outcome IN ('PASS','FAIL')
      )/NULLIF(COUNT(*),0),2
    ) AS coverage_pct
FROM dq_perf_evaluations
GROUP BY rule_id
ORDER BY rule_id;
~~~

| Rule | Planned | Completed | Pass | Fail | Timeout | Skip | Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| EXPECTED_COUNT | 12 | 12 | 10 | 2 | 0 | 0 | **100%** |
| CUSTOMER_ID_NONBLANK | 12 | 11 | 10 | 1 | 1 | 0 | **91,67%** |
| CUSTOMER_REFERENCE | 12 | 7 | 6 | 1 | 3 | 2 | **58,33%** |

Rule reference có độ phủ thấp rõ rệt, nên một tỷ lệ **6/7=85,71% PASS trên phần đã kiểm** sẽ đánh lừa nếu công bố thành “85,71% dữ liệu có tham chiếu đúng trên toàn kỳ”. Không có đủ bằng chứng để phân loại năm partitions reference còn lại.

### 13.4. Phân vùng có đủ bằng chứng cho cả ba rules

~~~sql
SELECT
    partition_id,
    COUNT(*) AS planned_n,
    COUNT(*) FILTER (
      WHERE outcome IN ('PASS','FAIL')
    ) AS completed_n,
    BOOL_AND(outcome='PASS') AS all_pass,
    BOOL_OR(outcome='FAIL') AS any_known_fail,
    BOOL_OR(outcome='TIMEOUT') AS any_timeout
FROM dq_perf_evaluations
GROUP BY partition_id
ORDER BY partition_id;
~~~

`BOOL_AND(outcome='PASS')` là TRUE **chỉ nếu cả ba rows đều PASS** trong fixture, nhưng production phải kiểm planned vs actually recorded row count trước khi dùng, vì bảng kết quả thiếu dòng có thể khiến `BOOL_AND` đánh lừa.

Trong ví dụ, có bốn partitions có đủ ba PASS: **P01, P04, P07, P10**. Các partitions còn lại có known fail, timeout hoặc dependency skipped. Đối với một **run certification policy “mọi required check phải PASS”**, run **không được công bố certified PASS**, dù một phần data có thể phục vụ phân tích nội bộ với nhãn PROVISIONAL.

## 14. PostgreSQL: bảo vệ DB bằng timeout và giới hạn tài nguyên

### 14.1. Giới hạn đúng transaction/session scope

Một mẫu dành cho **một check read-only**:

~~~sql
BEGIN;
SET TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '900ms';
SET LOCAL lock_timeout = '200ms';
SET LOCAL idle_in_transaction_session_timeout = '2s';
SET LOCAL work_mem = '16MB';
SET LOCAL temp_file_limit = '128MB';

SELECT COUNT(*) AS observed_partitions
FROM dq_perf_observed
WHERE run_id='DQ-RUN-20261209'
  AND tenant_id='T1';

COMMIT;
~~~

Các giá trị này **minh họa**, phải được review theo kết nối, nguồn và môi trường thực. `SET LOCAL` tồn tại trong transaction; sau `COMMIT` hoặc `ROLLBACK` các setting local được khôi phục.

- `statement_timeout`: giới hạn thời gian thực thi statement phía PostgreSQL. Nó không tự giới hạn **thời gian chờ queue trước khi SQL được gửi** hoặc toàn bộ việc xử lý ở Java.
- `lock_timeout`: giới hạn **thời gian chờ lock** trong phạm vi áp dụng; không thay `statement_timeout`. Thông thường nên ngắn hơn statement limit để phân biệt contention.
- `idle_in_transaction_session_timeout`: xử lý kết nối **nằm idle trong transaction**, không phải thời hạn tổng của một query. Nếu bị kích hoạt, session có thể bị chấm dứt.
- `work_mem`: giới hạn memory dùng bởi một số sort/hash operation, **không phải trần memory của session**.
- `temp_file_limit`: giới hạn tệp temp backend theo scope của tham số, **không giới hạn toàn bộ DB disk hoặc mọi loại I/O**.
- `SET TRANSACTION READ ONLY`: giảm rủi ro thay đổi dữ liệu, nhưng read-only query vẫn có thể tạo tải lớn lên CPU/I/O và giữ snapshot lâu.
- `BEGIN ... COMMIT`: nếu statement lỗi hoặc timeout, transaction thường **ở trạng thái aborted**, ứng dụng phải `ROLLBACK`; không cố tiếp tục dùng transaction như đã thành công.

**Tuyên bố “statement_timeout=900ms bảo đảm end-to-end <900ms” là sai.** Client queue/connection acquisition, result transfer, rollback, network failure và scheduler delay đều nằm ngoài hoặc có semantics khác với server-side statement limit.

### 14.2. Không biến lock timeout thành kết luận dữ liệu sai

Nếu `lock_timeout` kết thúc vì không lấy được lock, log cần ghi **LOCK_TIMEOUT/ERROR_EXECUTION**, query chưa đủ bằng chứng PASS/FAIL. Nếu `statement_timeout` hết trước do query quá lâu, ghi **TIMEOUT** cùng SQLSTATE, reason, query tag và effective deadline; phân tích DB wait events để xác định CPU vs lock vs I/O.

Lỗi cancellation có thể dùng cùng nhóm SQLSTATE ở một số ngữ cảnh; ứng dụng cần giữ **reason của deadline/cancel do chính nó yêu cầu** và thông báo server, không dựa vào một chuỗi error text duy nhất để gán nguyên nhân chắc chắn.

### 14.3. Vì sao transaction đọc vẫn cần cleanup

Khi một check hết hạn giữa transaction:

1. Client ghi **time budget exhausted** cùng evaluation key.
2. Yêu cầu cancellation bằng cơ chế driver/server khi có thể.
3. **ROLLBACK** transaction thay vì tiếp tục đọc kết quả đang dang dở.
4. Đảm bảo connection không còn query active hoặc trạng thái lỗi trước khi **trả pool**.
5. Nếu trạng thái connection không rõ, **loại bỏ/đóng connection**, không tái sử dụng một kết nối chưa biết.
6. Ghi một terminal outcome duy nhất cho evaluation generation.
7. Giải phóng concurrency slot khi backend đã sạch; theo dõi cancel/cleanup latency.
8. Retry chỉ theo policy và remaining deadline, không tạo truy vấn trùng trên cùng snapshot.

Đặt timeout bên client mà không kiểm server query đã dừng có thể dẫn đến “ghost workloads”: HTTP response đã timeout nhưng SQL vẫn chạy, làm tăng tải âm thầm.

## 15. PostgreSQL: indexes, kế hoạch truy vấn và thống kê tài nguyên

### 15.1. Khi nào tăng timeout không phải giải pháp?

Giả sử rule `CUSTOMER_REFERENCE` thường mất 100 ms nhưng P99 tăng lên 1.100 ms vì join với master thiếu index hoặc hash join spill. Tăng cap lên 10 giây có thể khiến một lỗi cấu trúc tồn tại lâu và chiếm memory. Quy trình hợp lý:

1. Xác minh manifest/snapshot/DB statistics phù hợp.
2. Kiểm cardinality của partition, distribution/skew và join keys.
3. Kiểm loại predicates có làm mất index usage không, chẳng hạn cast/function trên key.
4. Kiểm indexes hỗ trợ đúng filter và join của rule.
5. Đánh giá `EXPLAIN` và, trong môi trường được phép, `EXPLAIN (ANALYZE, BUFFERS)` trên **staging/controlled workload**.
6. Quan sát temp spill, locks, wait events, CPU, I/O, network.
7. Giới hạn concurrency để giảm contention; xem kế hoạch incremental/partitioned.
8. Sau tối ưu, đo latency distribution và điều chỉnh budget theo evidence.

**Không chạy `EXPLAIN ANALYZE` một truy vấn nguy hiểm trên production chỉ vì muốn xem kế hoạch**; nó thực sự thực thi query. Khi chưa rõ chi phí, dùng estimate-only `EXPLAIN`/stats/representative sample và review plan với DBA.

### 15.2. Index gợi ý cho bảng dữ liệu thật

Ví dụ một bảng canonical order theo tenant/date/partition:

~~~sql
-- DDL minh họa; chỉ áp dụng sau khi xem workload,
-- dung lượng/index maintenance và DBA review.
CREATE INDEX IF NOT EXISTS
    idx_orders_tenant_date_partition
ON canonical_orders (
    tenant_id,business_date,partition_id
);

CREATE INDEX IF NOT EXISTS
    idx_customer_master_identity_valid
ON customer_master (
    tenant_id,customer_id,valid_from
);
~~~

**Đây là schema giả định** và không được chạy trong bài STEP 4. Với history có effective intervals, cần kiểm overlapping, validity và snapshot version; một index bình thường không tự bảo đảm truy vấn `as-of` chính xác. Index có chi phí ghi và bộ nhớ riêng, không thể áp bừa lên mọi dataset.

### 15.3. Thống kê chi phí theo rule/partition

~~~sql
SELECT
    rule_id,
    COUNT(*) FILTER (
      WHERE attempt_count>0
    ) AS attempts,
    ROUND(AVG(elapsed_ms) FILTER (
      WHERE attempt_count>0
    ),2) AS mean_elapsed_ms,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
      ORDER BY elapsed_ms
    ) FILTER (
      WHERE attempt_count>0
    ) AS p50_elapsed_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
      ORDER BY elapsed_ms
    ) FILTER (
      WHERE attempt_count>0
    ) AS p95_elapsed_ms,
    MAX(elapsed_ms) FILTER (
      WHERE attempt_count>0
    ) AS max_elapsed_ms
FROM dq_perf_evaluations
GROUP BY rule_id
ORDER BY rule_id;
~~~

Đây là **latency trên các attempts của fixture**, chứa các TIMEOUT bị **kiểm duyệt ở cap**. P95 ở bộ này **không phải P95 thời gian tự nhiên mà query sẽ hoàn thành nếu không có cap**. Khi thực tế timeout cắt đuôi phân phối, phải báo **timeout rate và censored samples**, không giấu censored rows hoặc suy P99 completion time từ chúng.

### 15.4. Tổng thời gian các check không bằng wall time của run

Trong fixture:

- EXPECTED_COUNT: `12×120=1.440 ms`.
- CUSTOMER_ID_NONBLANK: `11×280+700=3.780 ms`.
- CUSTOMER_REFERENCE: `7×450+3×1.100=6.450 ms`.
- Tổng elapsed của các attempts: **11.670 ms**.

**11,67 giây là tổng thời gian check-attempt giả lập**, không phải thời gian wall của run. Nếu có ba workers độc lập, lower bound lý tưởng chỉ từ tổng work là khoảng `11.670/3=3.890 ms`, nhưng thực tế còn queue, dependency, lock, cleanup, network và contention. Do đó không thể tuyên bố run thực hoàn thành trong 3,89 giây chỉ bằng phép chia này. Deadline run 9 giây cần được kiểm bằng **elapsed thật của scheduler**.


## 16. Java 17: ledger độc lập để tái lập 36 kết quả

Mã `QualityBudgetLedgerDemo.java` dùng **JDK 17 chuẩn**, dựng cùng 36 outcomes như fixture SQL. Đây là **bộ kiểm tra tính nhất quán của dữ liệu mô phỏng**, **không tạo SQL thực hay gây timeout thật**. Nó cho phép người học kiểm denominator, dependency và số đếm độc lập với SQL.

### 16.1. Mã nguồn

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class QualityBudgetLedgerDemo {

    enum Rule {
        EXPECTED_COUNT,
        CUSTOMER_ID_NONBLANK,
        CUSTOMER_REFERENCE
    }

    enum Outcome {
        PASS,
        FAIL,
        TIMEOUT,
        NOT_EVALUATED_DEPENDENCY
    }

    record Evaluation(
        String partition,
        Rule rule,
        Outcome outcome,
        int limitMs,
        int elapsedMs,
        int attemptCount,
        String reason
    ) {}

    static Outcome decide(String partition, Rule rule) {
        return switch (rule) {
            case EXPECTED_COUNT ->
                partition.equals("P02")
                    || partition.equals("P11")
                        ? Outcome.FAIL : Outcome.PASS;

            case CUSTOMER_ID_NONBLANK ->
                partition.equals("P05")
                    ? Outcome.FAIL
                    : partition.equals("P09")
                        ? Outcome.TIMEOUT : Outcome.PASS;

            case CUSTOMER_REFERENCE -> {
                if (partition.equals("P05")
                    || partition.equals("P09")) {
                    yield Outcome.NOT_EVALUATED_DEPENDENCY;
                }

                if (partition.equals("P03")
                    || partition.equals("P06")
                    || partition.equals("P12")) {
                    yield Outcome.TIMEOUT;
                }

                yield partition.equals("P08")
                    ? Outcome.FAIL : Outcome.PASS;
            }
        };
    }

    static int capMs(Rule rule) {
        return switch (rule) {
            case EXPECTED_COUNT -> 250;
            case CUSTOMER_ID_NONBLANK -> 700;
            case CUSTOMER_REFERENCE -> 1100;
        };
    }

    static int elapsedMs(Rule rule, Outcome outcome) {
        if (outcome==Outcome.NOT_EVALUATED_DEPENDENCY) {
            return 0;
        }

        if (outcome==Outcome.TIMEOUT) {
            return capMs(rule);
        }

        return switch (rule) {
            case EXPECTED_COUNT -> 120;
            case CUSTOMER_ID_NONBLANK -> 280;
            case CUSTOMER_REFERENCE -> 450;
        };
    }

    static Evaluation evaluate(String partition,Rule rule) {
        Outcome outcome=decide(partition,rule);

        int attempts =
            outcome==Outcome.NOT_EVALUATED_DEPENDENCY
            ? 0 : 1;

        String reason=switch (outcome) {
            case PASS -> "RULE_SATISFIED";
            case FAIL -> "RULE_PREDICATE_VIOLATED";
            case TIMEOUT -> "EXECUTION_DEADLINE";
            case NOT_EVALUATED_DEPENDENCY ->
                "PARENT_NOT_PASS";
        };

        return new Evaluation(
            partition,rule,outcome,
            capMs(rule),
            elapsedMs(rule,outcome),
            attempts,reason
        );
    }

    static List<Evaluation> fixture() {
        List<Evaluation> result=new ArrayList<>();

        for (int n=1; n<=12; n++) {
            String partition=String.format(
                Locale.ROOT,"P%02d",n);

            for (Rule rule : Rule.values()) {
                result.add(evaluate(partition,rule));
            }
        }

        return List.copyOf(result);
    }

    static void check(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+": expected="+expected
                +", actual="+actual);
        }
    }

    static String pct(long n,long d) {
        if (d==0) return "N/A";

        return BigDecimal.valueOf(n)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(d),2,
                RoundingMode.HALF_UP
            )
            .toPlainString()+"%";
    }

    public static void main(String[] args) {
        List<Evaluation> rows=fixture();

        Map<Rule,EnumMap<Outcome,Integer>> matrix =
            new LinkedHashMap<>();

        for (Rule rule : Rule.values()) {
            EnumMap<Outcome,Integer> counters =
                new EnumMap<>(Outcome.class);

            for (Outcome o : Outcome.values()) {
                counters.put(o,0);
            }
            matrix.put(rule,counters);
        }

        int pass=0,fail=0,timeout=0,skipped=0;
        long elapsedTotal=0;
        int attemptsTotal=0;

        for (Evaluation e : rows) {
            matrix.get(e.rule()).merge(
                e.outcome(),1,Integer::sum);

            switch (e.outcome()) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case TIMEOUT -> timeout++;
                case NOT_EVALUATED_DEPENDENCY -> skipped++;
            }

            if (e.elapsedMs()<0
                || e.elapsedMs()>e.limitMs()) {
                throw new AssertionError(
                    "Bad elapsed fixture: "+e);
            }

            if (e.outcome()==Outcome.NOT_EVALUATED_DEPENDENCY
                && (e.attemptCount()!=0
                    || e.elapsedMs()!=0)) {
                throw new AssertionError(
                    "Skipped rule must not execute: "+e);
            }

            elapsedTotal+=e.elapsedMs();
            attemptsTotal+=e.attemptCount();
        }

        Map<String,Outcome> nonblank=new LinkedHashMap<>();

        for (Evaluation e : rows) {
            if (e.rule()==Rule.CUSTOMER_ID_NONBLANK) {
                nonblank.put(e.partition(),e.outcome());
            }
        }

        for (Evaluation e : rows) {
            if (e.rule()==Rule.CUSTOMER_REFERENCE) {
                boolean parentPass =
                    nonblank.get(e.partition())==Outcome.PASS;

                boolean childSkipped =
                    e.outcome()
                    ==Outcome.NOT_EVALUATED_DEPENDENCY;

                if (parentPass==childSkipped) {
                    throw new AssertionError(
                        "Dependency violation: "+e.partition());
                }
            }
        }

        check(rows.size(),36,"planned checks");
        check(pass,26,"PASS");
        check(fail,4,"FAIL");
        check(timeout,4,"TIMEOUT");
        check(skipped,2,"SKIPPED");
        check(attemptsTotal,34,"attempts");
        check(elapsedTotal,11670,"elapsed sum");

        check(matrix.get(Rule.EXPECTED_COUNT)
            .get(Outcome.PASS),10,"count pass");
        check(matrix.get(Rule.EXPECTED_COUNT)
            .get(Outcome.FAIL),2,"count fail");

        check(matrix.get(Rule.CUSTOMER_ID_NONBLANK)
            .get(Outcome.PASS),10,"nonblank pass");
        check(matrix.get(Rule.CUSTOMER_ID_NONBLANK)
            .get(Outcome.FAIL),1,"nonblank fail");
        check(matrix.get(Rule.CUSTOMER_ID_NONBLANK)
            .get(Outcome.TIMEOUT),1,"nonblank timeout");

        check(matrix.get(Rule.CUSTOMER_REFERENCE)
            .get(Outcome.PASS),6,"ref pass");
        check(matrix.get(Rule.CUSTOMER_REFERENCE)
            .get(Outcome.FAIL),1,"ref fail");
        check(matrix.get(Rule.CUSTOMER_REFERENCE)
            .get(Outcome.TIMEOUT),3,"ref timeout");
        check(matrix.get(Rule.CUSTOMER_REFERENCE)
            .get(Outcome.NOT_EVALUATED_DEPENDENCY),
            2,"ref skipped");

        int completed=pass+fail;
        int planned=rows.size();

        System.out.printf(Locale.ROOT,
            "planned=%d completed=%d pass=%d fail=%d "+
            "timeout=%d skipped=%d attempts=%d%n",
            planned,completed,pass,fail,timeout,
            skipped,attemptsTotal);

        System.out.printf(Locale.ROOT,
            "coverage=%d/%d=%s "+
            "pass_given_completed=%d/%d=%s "+
            "known_pass_share=%d/%d=%s%n",
            completed,planned,pct(completed,planned),
            pass,completed,pct(pass,completed),
            pass,planned,pct(pass,planned));

        System.out.printf(Locale.ROOT,
            "possible_pass_share=[%s,%s] "+
            "sum_attempt_elapsed_ms=%d%n",
            pct(pass,planned),
            pct(pass+timeout+skipped,planned),
            elapsedTotal);
    }
}
~~~

### 16.2. Kết quả đầu ra mong đợi

~~~text
planned=36 completed=30 pass=26 fail=4 timeout=4 skipped=2 attempts=34
coverage=30/36=83.33% pass_given_completed=26/30=86.67% known_pass_share=26/36=72.22%
possible_pass_share=[72.22%,88.89%] sum_attempt_elapsed_ms=11670
~~~

**Lưu ý về mã:** `attempts=34` là số checks đã được **attempted** (30 completed + 4 timeout), không phải 34 unique business records. Sáu checks chưa xác minh gồm **4 TIMEOUT** và **2 dependency skips**. `sum_attempt_elapsed_ms` không phải wall-time và không chứng minh run đáp ứng deadline 9 giây.

### 16.3. Khác biệt giữa fixture và engine thật

Mã trên **dùng CASE/switch tạo outcomes**, không chứa sleep/DB workload thật. Một production runner phải kiểm soát tài nguyên thật, đo elapsed monotonic, và lưu `attempt_id` cùng cancellation status từ từng thành phần. Việc Java và SQL đồng ý về số đếm của **cùng fixture đã tạo sẵn** chỉ là một bước học; không thay thế test runner hay content QA của bài.


## 17. Java 17: bounded executor, deadline và cancellation

Một runner thật phải giới hạn **số jobs đang chạy**, **queue**, **thời gian công việc** và **thời gian còn lại của run/partition**. Ví dụ độc lập sau dùng `ThreadPoolExecutor` có 3 worker, queue chứa tối đa 6 tasks. Mỗi task là `Callable<Boolean>`; TRUE/FALSE chỉ là kết quả dữ liệu khi **job thực sự hoàn tất**.

### 17.1. Mẫu `BoundedCheckRunner.java`

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class BoundedCheckRunner {

    static final long CLEANUP_RESERVE_NS =
        TimeUnit.MILLISECONDS.toNanos(50);

    static final ThreadPoolExecutor POOL =
        new ThreadPoolExecutor(
            3,3,
            0L,TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(6),
            new ThreadPoolExecutor.AbortPolicy()
        );

    enum Status {
        PASS,
        FAIL,
        TIMEOUT,
        NOT_EVALUATED_BUDGET,
        REJECTED_CAPACITY,
        CANCELLED,
        ERROR_INTERNAL
    }

    record Task(
        String checkId,
        long limitMs,
        Callable<Boolean> operation
    ) {}

    record Result(
        String checkId,
        Status status,
        String reason,
        long elapsedMs
    ) {}

    static Result result(
        Task task,Status status,String reason,long startNs
    ) {
        long elapsed=TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime()-startNs
        );
        return new Result(
            task.checkId(),status,reason,elapsed);
    }

    static Result execute(
        Task task,
        long partitionDeadlineNs,
        long runDeadlineNs
    ) {
        long startNs=System.nanoTime();
        long ruleDeadlineNs = startNs
            +TimeUnit.MILLISECONDS.toNanos(
                task.limitMs());

        long effectiveDeadlineNs = Math.min(
            ruleDeadlineNs,
            Math.min(
                partitionDeadlineNs,runDeadlineNs
            )
        )-CLEANUP_RESERVE_NS;

        if (effectiveDeadlineNs<=System.nanoTime()) {
            return result(
                task,Status.NOT_EVALUATED_BUDGET,
                "INSUFFICIENT_REMAINING_TIME",
                startNs
            );
        }

        Future<Boolean> future;
        try {
            future=POOL.submit(task.operation());
        } catch (RejectedExecutionException rejected) {
            return result(
                task,Status.REJECTED_CAPACITY,
                "BOUNDED_QUEUE_FULL",startNs);
        }

        try {
            long remainingNs =
                effectiveDeadlineNs-System.nanoTime();

            if (remainingNs<=0) {
                future.cancel(true);
                return result(
                    task,Status.TIMEOUT,
                    "QUEUE_OR_EXECUTION_BUDGET",
                    startNs);
            }

            boolean passes=future.get(
                remainingNs,TimeUnit.NANOSECONDS);

            if (System.nanoTime()>effectiveDeadlineNs) {
                // Result arrived after contract deadline:
                // keep evidence, but do not certify on-time.
                return result(
                    task,Status.TIMEOUT,
                    "COMPLETED_AFTER_DEADLINE",
                    startNs);
            }

            return result(
                task,
                passes ? Status.PASS : Status.FAIL,
                "COMPLETED",startNs
            );

        } catch (TimeoutException timeout) {
            future.cancel(true);
            return result(
                task,Status.TIMEOUT,
                "EXECUTION_OR_QUEUE_TIMEOUT",
                startNs);

        } catch (InterruptedException interrupted) {
            future.cancel(true);
            Thread.currentThread().interrupt();
            return result(
                task,Status.CANCELLED,
                "CALLER_INTERRUPTED",startNs);

        } catch (ExecutionException failed) {
            // Do not expose payload/PII in error logs.
            return result(
                task,Status.ERROR_INTERNAL,
                "TASK_EXCEPTION",startNs);
        }
    }

    public static void main(String[] args)
        throws InterruptedException {
        long runStartNs=System.nanoTime();
        long runDeadlineNs=runStartNs
            +TimeUnit.SECONDS.toNanos(9);

        long partitionDeadlineNs=runStartNs
            +TimeUnit.MILLISECONDS.toNanos(1800);

        try {
            Task quick=new Task(
                "P01/EXPECTED_COUNT",
                250,
                () -> {
                    TimeUnit.MILLISECONDS.sleep(20);
                    return true;
                }
            );

            Task slow=new Task(
                "P03/CUSTOMER_REFERENCE",
                300,
                () -> {
                    TimeUnit.MILLISECONDS.sleep(900);
                    return true;
                }
            );

            Task dataFail=new Task(
                "P02/EXPECTED_COUNT",
                250,
                () -> {
                    TimeUnit.MILLISECONDS.sleep(20);
                    return false;
                }
            );

            System.out.println(execute(
                quick,partitionDeadlineNs,runDeadlineNs));

            System.out.println(execute(
                slow,partitionDeadlineNs,runDeadlineNs));

            System.out.println(execute(
                dataFail,partitionDeadlineNs,runDeadlineNs));

        } finally {
            POOL.shutdownNow();
            boolean terminated=POOL.awaitTermination(
                1,TimeUnit.SECONDS);

            if (!terminated) {
                System.err.println(
                    "Workers still active after cancel");
            }
        }
    }
}
~~~

**Lưu ý về tính chính xác:** Ví dụ này minh họa timeout ở **lớp Future**, với `sleep` là workload giả. Nó không bảo vệ DB khi truy vấn JDBC **không phản hồi interrupt**. Sau `cancel(true)`, không được giả định server đã dừng SQL hay slot tài nguyên đã thực sự được giải phóng. Production cần đặt **server-side timeout** và dùng connection isolation/cleanup.

Kết quả quick thường PASS, slow thường TIMEOUT, dataFail thường FAIL nếu hệ được lập lịch bình thường; **không coi thứ tự thời gian tuyệt đối và số ms đo được là deterministic test** vì Java/OS scheduling khác nhau. Fixture ledger mục 16 mới là bộ kết quả số học cố định.

### 17.2. Vì sao `Future.get(timeout)` chưa đủ?

- Nó giới hạn **thời gian chờ của caller**, không đảm bảo công việc đã bị dừng vật lý.
- `Future.cancel(true)` **yêu cầu interrupt**; code phải hợp tác kiểm interrupt và đóng tài nguyên.
- JDBC driver, network hoặc native I/O có thể không ngắt tức thì theo Java interrupt.
- Một queue task có thể chưa bắt đầu; timeout vẫn làm mất khả năng hoàn thành trước deadline.
- Cancel race: task có thể hoàn tất gần thời điểm timeout. Hệ thống cần **một terminal state theo evaluation generation**, và có thể ghi late result riêng để audit.
- `shutdownNow()` trả danh sách jobs chưa bắt đầu và gửi interrupt, **không đảm bảo mọi thread kết thúc ngay**.
- ThreadPoolExecutor giới hạn **threads và queue**, không phải tổng DB-side resource cost nếu mỗi query tự dùng nhiều parallel workers.
- Không dùng `Thread.stop()`: cơ chế này không an toàn; phải dùng cancellation hợp tác và resource-specific timeout.

### 17.3. Deadline inheritance và retry

Mọi retry giữ **absolute end deadline** của original planned check/run. Không cấp lại 1.100 ms từ đầu cho mỗi attempt nếu contract yêu cầu hoàn tất trong 1.100 ms kể từ admission.

Giả sử cap 1.100 ms, attempt đầu đã mất 800 ms, còn 300 ms. Dành 50 ms cleanup, 100 ms backoff: attempt thứ hai tối đa 150 ms nếu không có giới hạn nhỏ hơn từ partition/run. Nếu DB query cần tối thiểu 500 ms để có ý nghĩa, **không retry**, ghi `NOT_ENOUGH_RETRY_BUDGET` và xử lý theo gate.

## 18. JDBC và PostgreSQL: nhiều lớp timeout phối hợp

Ví dụ dưới dùng API `java.sql` của JDK 17 và cần **PostgreSQL JDBC driver** có sẵn trong ứng dụng. Bảng `canonical_orders` là **bảng giả định trong môi trường ứng dụng**, không phải TEMP table của fixture SQL (TEMP table chỉ tồn tại trong chính session đã tạo). Đây là mã học, chưa chạy.

### 18.1. `JdbcRuleBudgetExample.java`

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class JdbcRuleBudgetExample {

    static long countPartition(
        String tenant,String partition
    ) throws SQLException {
        String url=System.getenv("DQ_JDBC_URL");
        String user=System.getenv("DQ_DB_USER");
        String pass=System.getenv("DQ_DB_PASSWORD");

        if (url==null || user==null || pass==null) {
            throw new IllegalStateException(
                "Missing DQ JDBC configuration");
        }

        try (Connection conn=
                DriverManager.getConnection(
                    url,user,pass)) {
            conn.setAutoCommit(false);

            try {
                try (Statement setup=
                        conn.createStatement()) {
                    setup.execute(
                        "SET TRANSACTION READ ONLY");
                    setup.execute(
                        "SET LOCAL statement_timeout = '900ms'");
                    setup.execute(
                        "SET LOCAL lock_timeout = '200ms'");
                    setup.execute(
                        "SET LOCAL work_mem = '16MB'");
                    setup.execute(
                        "SET LOCAL temp_file_limit = '128MB'");
                }

                String sql="""
                    SELECT COUNT(*) AS record_count
                    FROM canonical_orders
                    WHERE tenant_id=?
                      AND partition_id=?
                    """;

                long count;
                try (PreparedStatement ps=
                        conn.prepareStatement(sql)) {
                    // Seconds; driver-layer protection.
                    // Server statement_timeout=900ms is tighter.
                    ps.setQueryTimeout(2);
                    ps.setString(1,tenant);
                    ps.setString(2,partition);

                    try (ResultSet rs=ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                "No count result");
                        }
                        count=rs.getLong("record_count");
                    }
                }

                conn.commit();
                return count;

            } catch (SQLException ex) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }

    public static void main(String[] args) {
        try {
            long count=countPartition("T1","P01");
            System.out.println("count="+count);
        } catch (SQLException ex) {
            System.err.println(
                "DQ query incomplete; SQLSTATE="
                +ex.getSQLState());
        }
    }
}
~~~

### 18.2. Ba lớp bảo vệ cần thiết

| Lớp | Cơ chế | Giới hạn |
|---|---|---|
| **Run/scheduler** | Monotonic absolute deadline | Gồm queue, connection acquisition, DB, result, persistence |
| **JDBC client** | `PreparedStatement.setQueryTimeout(seconds)`, network/socket settings theo driver | Không đảm bảo server cancellation hay end-to-end exact deadline |
| **PostgreSQL server** | `statement_timeout`, `lock_timeout`, `temp_file_limit` | Không bao phủ queue trước SQL và logic client |

Ví dụ đặt `statement_timeout=900ms` thấp hơn JDBC queryTimeout 2 giây để server chủ động dừng query dài. **Hai lớp có thể xảy ra ở những thời điểm khác nhau**, cần ghi effective timeout và reason để phân tích.

**Cảnh báo:** `DriverManager.getConnection()` chưa có pool-acquire deadline trong ví dụ. Production cần **connection pool giới hạn**, acquisition timeout và kết nối/network timeout được cấu hình theo driver, không chỉ query timeout.

### 18.3. Xử lý lỗi PostgreSQL đúng nghĩa

- SQL bị hủy vì deadline không có kết quả hoàn chỉnh, không được trả PASS.
- Sau timeout trong transaction, cần `ROLLBACK`; nếu rollback thất bại, phải đánh dấu connection không dùng lại được.
- `SQLSTATE` giúp phân loại nhưng một mã có thể có nhiều nguồn cancel; log cần **explicit local reason, server message classification và request ID**.
- Không tự retry mọi `SQLException`: syntax error, permission denied, invalid SQL, schema mismatch có thể là lỗi cấu hình **không transient**.
- Không log SQL bind values chứa PII/secrets vào stdout chung.
- Nếu chạy trên pool, cần reset session/transaction settings và không để một job áp timeout cho job khác khi reuse connection.
- Không giả định driver query timeout có granularity dưới một giây; dùng server timeout hoặc deadline theo ứng dụng khi cần ms-level control.
- `Statement.setMaxRows` chỉ giới hạn số hàng trả về, không giới hạn full scan phía server; nó **không thay timeout hoặc cost limit**.
- `setFetchSize` có thể giúp kiểm soát bộ nhớ khi đọc nhiều rows, nhưng với PostgreSQL JDBC cần hiểu transaction/autocommit và cursor behavior; không xem fetch size là bảo đảm tổng memory cap.


## 19. Hành vi khi kiểm quá hạn: HOLD, PROVISIONAL hay tiếp tục?

Quyết định khi check không hoàn thành phải dựa trên **criticality, rủi ro nghiệp vụ, độ phủ, nguồn tham chiếu và fallback**, không hardcode toàn hệ thành một hành vi.

| Tình huống | Data outcome | Execution/coverage | Quyết định minh họa |
|---|---|---|---|
| Kiểm tiền bắt buộc của hóa đơn TIMEOUT | NO_RESULT | TIMEOUT | **HOLD** phát hành |
| Source manifest chưa chốt | NO_RESULT | INCOMPLETE_SOURCE | **PROVISIONAL** hoặc trì hoãn KPI |
| Kiểm SKU trong feed phân tích TIMEOUT | NO_RESULT | TIMEOUT | UNKNOWN và alert, không certified |
| Profiling phân vị dataset lớn quá hạn | NO_RESULT | TIMEOUT | DEFER/ASYNC diagnostic |
| Reference master unavailable | NO_RESULT | UNKNOWN_REFERENCE | HOLD/PROVISIONAL theo consumer contract |
| Noncritical rule có exception hợp lệ | NO_RESULT | TIMEOUT | CONTINUE_WITH_EXCEPTION, có hạn và owner |
| Queue đầy, job bị từ chối | NO_RESULT | REJECTED_CAPACITY | BACKPRESSURE/DEFER |
| Critical rule FAIL có evidence | FAIL | COMPLETED | QUARANTINE/HOLD |
| Critical rule PASS trên snapshot cũ | STALE_RESULT | COMPLETE_OLD_VERSION | Không chứng nhận run hiện tại |
| Operator cancel run | NO_RESULT | CANCELLED | ABORT/HOLD, ghi lý do |

### 19.1. Fail closed không đồng nghĩa data FAIL

Nếu policy yêu cầu không cho chạy nghiệp vụ khi thiếu bằng chứng kiểm:

~~~text
data_outcome    = UNKNOWN
exec_outcome    = TIMEOUT
publish_gate    = HOLD
incident_reason = REQUIRED_DQ_CHECK_UNVERIFIED
~~~

Không viết `data_outcome=FAIL` trừ khi rule đã chứng minh vi phạm. Giữ taxonomy giúp phân biệt **cải thiện dữ liệu nguồn** với **cải thiện năng lực kiểm tra**.

### 19.2. Provisional phải có điều kiện

Một báo cáo PROVISIONAL cần hiện:

- Source snapshot/window/manifest-close state.
- Planned, completed, PASS, FAIL, TIMEOUT, skipped, unknown.
- Partitions và critical rules chưa được xác minh.
- Phạm vi người dùng không được dùng báo cáo cho quyết định nhạy cảm.
- Owner, hạn điều tra và approved exception nếu có.
- Publication version và kết quả FINAL sau reprocess.
- Chứng cứ restatement/consumer notification.

Không cho PROVISIONAL tự thành FINAL chỉ vì đã hết giờ. Cần kiểm chứng hoặc approval theo hợp đồng.

## 20. Retry, backoff, circuit breaker và fairness

Retry chỉ có ích với lỗi **transient** khi còn đủ thời gian và tài nguyên. Retry hàng loạt trong lúc DB quá tải sẽ gây retry storm.

### 20.1. Retry với budget chung

Một policy ví dụ:

~~~text
initial_attempts = 1
maximum_extra_attempts = 1
retryable = transient_network | temporary_lock_wait
not_retryable = data_FAIL | syntax_error | huge_full_scan
                | operator_cancel | resource_exhausted_without_change
base_backoff_ms = 100
jitter_ms = bounded_random(0,100)
deadline = original_absolute_deadline
required_cleanup = verified_before_retry
idempotency_key = run+partition+rule+policy+snapshot
~~~

Không coi thời gian 100–200 ms là mặc định production. Backoff có jitter và global per-source retry budget giúp tránh hàng nghìn workers thức dậy cùng lúc.

Ví dụ cap 1.100 ms; attempt đầu tốn 800 ms, còn 300 ms. Dành 50 ms cleanup và 100 ms backoff, attempt thứ hai chỉ còn tối đa 150 ms nếu run/partition còn đủ. Nếu query cần tối thiểu 500 ms, **không retry**, ghi `NOT_ENOUGH_RETRY_BUDGET`.

### 20.2. Circuit breaker khi reference liên tục lỗi

Một authoritative reference service timeout/503 liên tục sẽ bị quá tải thêm nếu DQ cứ gọi lại. Circuit breaker có thể chuyển:

~~~mermaid
flowchart LR
 A["CLOSED: phép gọi bình thường"] --> B["OPEN: ngừng gọi trong cooldown"]
 B --> C["HALF_OPEN: một số probe giới hạn"]
 C --> A
 C --> B
~~~

Trong trạng thái OPEN, ghi `UNKNOWN_REFERENCE_CIRCUIT_OPEN` và coverage; không tự PASS. HALF_OPEN cho phép ít probe có giám sát trước khi phục hồi. Threshold error rate, minimum sample count và cooldown thuộc **policy version** có owner.

### 20.3. Fair-share admission

- Per-tenant concurrency quota, per-source rate limit.
- Priority bands cho critical rules.
- Weighted fair queue/round-robin theo tenant.
- Separate pool cho critical và diagnostic workload khi cần.
- Age-based promotion để tránh starvation.
- Rejection có reason, retry-after và remaining deadline.
- Đảm bảo backpressure không đẩy toàn bộ tải sang OLTP.

Fairness không thay sự thật deadline: một job đợi quá lâu vẫn là quá hạn ngay cả khi scheduler phân phối tương đối công bằng.


## 21. Chọn timeout từ quan sát thực, không đoán

Một quy trình capacity review:

1. Xác định **SLO** về latency, throughput, evaluation coverage và độ ảnh hưởng lên cơ sở dữ liệu nguồn.
2. Chọn workload đại diện theo tenant, partition size, source schema, skew và khả năng sẵn sàng của reference.
3. Đo trong môi trường kiểm soát, có tài nguyên và profile tải phù hợp.
4. Lấy P50/P90/P95/P99 của **end-to-end wall time**, query time, queue wait và cancellation cleanup.
5. Ghi CPU, JVM heap/GC, DB memory, connection usage, lock wait, IOPS, temp spill và network.
6. Phân loại index-supported, full scan, cross-table join, remote reference và profiling.
7. Chọn per-rule/per-partition caps và concurrency sao cho đạt run SLO **không vượt resource budget**.
8. Chạy ca xấu: 10× rows, skew/hot keys, lock contention, reference outage, retry storm, worker crash.
9. Version hóa resource/timeout policy với owner/approval, liên kết rule catalog.
10. Re-measure khi schema, data volume, index, engine hoặc reference latency thay đổi.

### 21.1. Không cộng P95 của từng đoạn rồi gọi là P95 tổng

Giả sử các P95 thành phần đo được trong staging:

| Thành phần | P95 minh họa |
|---|---:|
| Queue wait | 120 ms |
| Connection acquisition | 80 ms |
| Lock/planning | 40 ms |
| DB execution | 500 ms |
| Fetch + validation | 60 ms |
| Persist/cleanup | 50 ms |

Tổng bằng **850 ms** chỉ là một phép cộng ngân sách minh họa, **không tự là P95 end-to-end**. P95 của tổng có thể khác do tương quan và phân phối. Phải đo histogram end-to-end riêng, kèm sample size và nguồn.

### 21.2. Timeouts làm số đo completion latency bị kiểm duyệt

Nếu 5% query bị cắt tại 900 ms, không có bằng chứng rằng chúng sẽ hoàn tất ở 900 ms; chỉ biết **chưa hoàn tất trước cap**. Cần tách:

- `completed_latency_p95/p99` trên completed attempts, ghi rõ conditional.
- `timeout_rate` và tài nguyên/nhóm nguyên nhân.
- `queue_wait_p99`, `connection_wait_p99`, `cancel_cleanup_p95`.
- Censored observations khi diễn giải tail latency hoặc survival-style analysis.
- Source/rule/partition-size phân tầng để xem dữ liệu lệch/skew.
- `coverage_gap` phát sinh do timeout và số rule quan trọng bị ảnh hưởng.

Không dùng completed-only P99 để tuyên bố “mọi query tối đa 900 ms” khi các query quá hạn bị loại khỏi phép đo.

### 21.3. Little's law và capacity

Trong hệ ổn định, định luật Little mô tả:

\[
L=\lambda W,
\]

với \(L\) là số công việc trung bình trong hệ, \(\lambda\) là thông lượng hoàn tất và \(W\) là thời gian trung bình trong hệ. Đây là quan hệ trung bình, **không phải đảm bảo deadline** cho mọi check.

Ví dụ ba worker độc lập, mỗi check mất 0,5 giây có thể đạt khoảng 6 checks/giây **trong điều kiện lý tưởng**. Nếu DB IOPS hoặc connection pool là bottleneck, throughput thực thấp hơn, latency và queue time tăng. Cần đo capacity dưới tải thật thay vì tăng thread count vô hạn.

## 22. Giám sát chất lượng của chính bộ kiểm

Một dashboard DQ cần hai lớp độc lập.

### 22.1. Chất lượng dữ liệu quan sát được

- Known PASS/FAIL theo rule, source, partition, severity.
- Affected business records và issue IDs, không nhân theo retries.
- Source manifest/eligibility và reference authority snapshot.
- Sự phân phối bất thường, drift, duplicate, missing và timeliness.
- Rule/catalog version, input snapshot và as-of.
- Evidence của lỗi dữ liệu, không dùng timeout reason làm evidence dữ liệu sai.

### 22.2. Chất lượng vận hành của máy đo

| Metric | Định nghĩa cần ghi |
|---|---|
| `planned_check_count` | Required checks theo manifest và rule applicability |
| `attempted_unique_check_count` | Planned keys có ít nhất một attempt |
| `completed_check_count` | Keys terminal PASS hoặc FAIL |
| `execution_timeout_count` | Unique terminal TIMEOUT keys |
| `resource_exhausted_count` | Terminal resource guard errors |
| `dependency_skipped_count` | Keys chưa chạy do parent không PASS |
| `budget_skipped_count` | Keys không launch vì hết remaining budget |
| `queue_rejected_count` | Unique planned tasks bị từ chối admission |
| `evaluation_coverage` | Completed required / planned required |
| `completed_pass_rate` | PASS / (PASS+FAIL) có denominator rõ |
| `check_elapsed_p95/p99` | Phân tầng/censor policy |
| `queue_wait_p99` | Độ trễ chờ trước worker |
| `cancel_cleanup_p95` | Yêu cầu cancel → xác nhận backend sạch |
| `db_pool_active/wait` | Áp lực lên connection pool |
| `temp_spill_bytes` | Resource pressure |
| `reference_breaker_open` | Độ sẵn sàng master |
| `stale_publication_count` | Dashboard hiển thị metric quá cũ |
| `replay_success_coverage` | Tỷ lệ re-evaluation có evidence |

Khi bộ kiểm không đánh giá được một phần dữ liệu, **FAIL rate có thể giảm giả** vì không còn phát hiện được vi phạm. Vì vậy phải đặt `coverage` ngay bên cạnh pass/fail metrics.

### 22.3. Cảnh báo mẫu

~~~text
IF critical_rule_timeout > 0
  THEN incident=BLOCKING_DQ_EVIDENCE_MISSING
       publish_gate=HOLD

IF evaluation_coverage < approved_minimum
  THEN incident=DQ_COVERAGE_DEGRADED
       metric_state=PROVISIONAL

IF db_pool_wait_p99 > configured_threshold
  THEN incident=RESOURCE_SATURATION
       action=REDUCE_ADMISSION_AND_REVIEW

IF reference_circuit_open
  THEN incident=REFERENCE_UNAVAILABLE
       reference_result=UNKNOWN
~~~

Các ngưỡng cần version, owner, window, source/tenant scope. Không phải rule diagnostic nào cũng bắt buộc hard gate, nhưng một critical rule không chạy không thể bị ẩn chỉ vì nhiều rule khác PASS.

## 23. Runbook khi một phép kiểm quá hạn

| Bước | Hành động | Evidence/kết quả |
|---|---|---|
| **1. Xác nhận** | Kiểm run/partition/rule/version/snapshot | Chính xác planned key |
| **2. Phân loại** | TIMEOUT, lock wait, capacity reject, resource exhausted, reference outage | Execution reason |
| **3. Kiểm deadline** | Queue, connection, statement, partition, run còn bao nhiêu | Monotonic timing |
| **4. Bảo vệ hệ** | Chặn thêm job/retry, giữ bounded admission, ngừng query runaway | Resource saturation controls |
| **5. Cleanup** | Cancel, rollback, xác nhận DB backend/connection an toàn | Cancellation ACK, pool release |
| **6. Bảo toàn kết quả** | Ghi terminal NO_RESULT và data coverage gap | Evaluation ledger |
| **7. Kiểm dependency** | Đánh dấu children SKIPPED, không nhân FAIL | DAG state |
| **8. Quyết định gate** | HOLD, PROVISIONAL, defer hay exception | Business/control owner approval |
| **9. Tìm nguyên nhân** | Plan, skew, locks, RAM/temp, pool, network, reference | Observability evidence |
| **10. Khắc phục** | Index/partition, tối ưu SQL, giảm concurrency, sửa code | Change ID + replay plan |
| **11. Re-evaluate** | Dùng snapshot/policy có version, không overwrite lịch sử | New generation |
| **12. Reconcile** | So expected keys vs terminal outcomes và downstream consumers | Restatement/ACK |
| **13. Phòng tái phát** | Golden timeout tests, canary, resource alerting | CI/SLO |
| **14. Đóng** | Coverage/gate đạt, owner ký duyệt residual risk | Closure evidence |

### 23.1. Một TIMEOUT không được xóa bởi một PASS cũ

Ví dụ `P03/CUSTOMER_REFERENCE` TIMEOUT ở run mới nhưng đã PASS trong run hôm qua. Có thể **tham khảo** kết quả cũ theo chính sách caching có `snapshot/reference valid time` và TTL, nhưng không được tự đổi TIMEOUT hiện tại thành PASS để công bố FINAL nếu policy yêu cầu kiểm trên snapshot mới.

Nếu cho phép dùng last-known-good, phải lưu **data age, source/reference versions, risk approval, expiry và label STALE_PROVISIONAL**. Có những kiểm critical (đối soát thanh toán, regulatory) không được dùng fallback ấy.

### 23.2. Khi query vẫn chạy sau khi client hủy

- Tìm backend bằng **query tag / application_name / run ID** được ghi an toàn.
- Kiểm `pg_stat_activity` theo quyền phù hợp để xác nhận backend còn active hay đã hủy.
- Nếu được cấp quyền, cancellation/termination phải theo **quy trình DBA/on-call**, tránh kill nhầm giao dịch nghiệp vụ.
- Đóng/evict connection không biết trạng thái, rollback transaction còn mở.
- Theo dõi cancel latency, temp usage, locks và pool slots.
- Không launch replay cùng logical key cho tới khi có kế hoạch tránh overlap/double work.
- Giữ trace và incident evidence để điều tra nguyên nhân cancellation không hiệu quả.

## 24. Những sai lầm phổ biến về giới hạn và timeout

| Sai lầm | Vì sao sai | Cách phòng |
|---|---|---|
| TIMEOUT = data FAIL | Validator chưa xác minh | Tách execution/data outcomes |
| TIMEOUT = PASS để không báo lỗi | KPI đẹp giả | Coverage + UNKNOWN + gate |
| Reset deadline sau mỗi retry | Vượt run SLA | Absolute monotonic deadline |
| `Future.get` timeout nghĩa DB đã hủy | Task/backend có thể vẫn chạy | Server limit/cancel ACK/cleanup |
| Tăng `work_mem` toàn cluster | Memory per node/worker nhân lên | Review cost và concurrency |
| `temp_file_limit` được coi là giới hạn RAM | Chỉ giới hạn tệp temp phù hợp | Theo dõi memory riêng |
| `lock_timeout` thay toàn `statement_timeout` | Lock wait khác execution time | Nhiều guard phù hợp |
| Bỏ result chưa tới khỏi denominator | Coverage biến mất | Planned evaluation universe |
| Average completed latency bỏ timeouts | Tail bị kiểm duyệt | Báo timeout rate và censored samples |
| Retry cùng full scan nhiều lần | Tải cao hơn, vẫn timeout | Tối ưu/partition/schedule |
| Lấy mẫu rồi gọi full validated | Nguồn không được kiểm hết | Sample contract và sai số |
| Dùng raw retry rows làm rule count | Nhân attempts, sai KPI | Distinct evaluation key |
| Tăng worker count không đo IOPS | Contention và spill tăng | Load test, bottleneck analysis |
| Đặt tất cả rule budget giống nhau | Query costs/criticality khác | Per-rule classification |
| Bỏ children khi parent TIMEOUT không ghi | Thiếu evidence coverage | NOT_EVALUATED_DEPENDENCY |
| Parent FAIL tạo tất cả child FAIL | Double count và false evidence | Dependency policy |
| Chỉ lưu phần trăm 86,67% | Mất 6 unknown checks | Lưu 26/30 + 30/36 |
| Dùng query timeout thay queue deadline | Chờ 20 phút vẫn “query nhanh” | End-to-end scheduler deadline |
| Không rollback sau timeout | Pool có aborted transactions | Cleanup/connection eviction |
| Cho diagnostic timeout làm toàn hệ fail | Không tương xứng rủi ro | Severity-based gate |
| Cho financial-critical timeout đi tiếp | Business risk chưa kiểm | HOLD theo approved policy |
| Không version policy sau đổi timeout | KPI/coverage trends khó giải thích | Budget policy version |
| Dùng current reference cho historical run | Mismatched as-of | Snapshot/effective-time pin |
| Không đo resource của DQ worker | DQ gây chậm ứng dụng khác | Resource isolation/quota |
| Không kiểm nguồn trước khi kết luận missing | Dữ liệu có thể chưa source-close | Manifest/watermark readiness |

### 24.1. Ba câu hỏi khi nhìn một số liệu chất lượng

1. **Có bao nhiêu checks đáng lẽ phải chạy?** (planned denominator có được kiểm từ manifest/rule policy không?)
2. **Bao nhiêu checks đã hoàn tất và bao nhiêu quá hạn?** (coverage, timeout và dependency states có hiện không?)
3. **Nếu chưa đủ bằng chứng, ai có quyền quyết định hành vi?** (HOLD/PROVISIONAL/defer/exception có owner, lý do, phiên bản và hạn không?)

Một dashboard trả lời được ba câu hỏi này **đáng tin hơn** một dashboard chỉ có một phần trăm PASS.


## 25. Bài tập độc lập: 8 partitions, 3 required rules và hai worker

Một nguồn `PAYMENT_ORDERS` có tám partitions `Q01`–`Q08`, mỗi partition kỳ vọng **1.000 logical orders** theo một source manifest đã chốt. Một run DQ có ba rules áp cho tất cả các partitions:

- `EXPECTED_COUNT`: đối soát logical record count với manifest.
- `CUSTOMER_ID_NONBLANK`: Customer ID bắt buộc không được NULL/blank.
- `CUSTOMER_REFERENCE`: kiểm customer ID với authoritative snapshot, chỉ chạy nếu NONBLANK của partition **PASS** trong policy ví dụ.

Ngân sách minh họa:

~~~text
run_deadline              = 10_000 ms
partition_budget          = 1_900 ms
active_workers            = 2
pending_queue_capacity    = 4
cleanup_reserve           = 50 ms

EXPECTED_COUNT_timeout    = 300 ms
CUSTOMER_ID_timeout       = 800 ms
CUSTOMER_REFERENCE_timeout= 1_200 ms
~~~

Thời gian giả lập của completed checks: COUNT=100 ms, NONBLANK=300 ms, REFERENCE=500 ms. TIMEOUT ăn hết cap của rule tương ứng; SKIPPED có elapsed=0 ms. Đây là **dữ liệu cố định để giải bài**, không phải kết quả đo một DB thật.

### 25.1. Ma trận kết quả

| Partition | EXPECTED_COUNT | CUSTOMER_ID_NONBLANK | CUSTOMER_REFERENCE | Evidence |
|---|---|---|---|---|
| Q01 | PASS | PASS | PASS | Tất cả theo contract |
| **Q02** | PASS | **FAIL** | **NOT_EVALUATED_DEPENDENCY** | 10 ID trống |
| **Q03** | **FAIL** | PASS | PASS | 998 thay vì 1.000 records |
| **Q04** | PASS | PASS | **TIMEOUT** | Reference chạy hết 1.200 ms |
| **Q05** | PASS | **TIMEOUT** | **NOT_EVALUATED_DEPENDENCY** | Không đủ kết quả nonblank |
| **Q06** | PASS | PASS | **FAIL** | 2 Customer IDs không có trong reference |
| **Q07** | **FAIL** | PASS | PASS | 1.010 thay vì 1.000 records |
| Q08 | PASS | PASS | PASS | Tất cả theo contract |

### 25.2. Câu hỏi: số liệu và ngữ nghĩa

1. Có bao nhiêu partitions và tổng bao nhiêu **planned required checks**?
2. Rule EXPECTED_COUNT có bao nhiêu PASS/FAIL/TIMEOUT?
3. Rule NONBLANK có bao nhiêu PASS/FAIL/TIMEOUT?
4. Rule REFERENCE có bao nhiêu PASS/FAIL/TIMEOUT/SKIPPED?
5. Tính tổng PASS, FAIL, TIMEOUT và NOT_EVALUATED_DEPENDENCY.
6. Có bao nhiêu checks có kết quả data PASS hoặc FAIL? Tính evaluation coverage.
7. Tính tỷ lệ PASS **trong những checks hoàn tất**.
8. Tính known PASS share **trên toàn planned population**.
9. Tính known FAIL share trên toàn planned checks.
10. Tính số checks chưa xác minh.
11. Xác định biên thấp và cao có thể có của tỷ lệ PASS sau khi tất cả checks được đánh giá, nếu cùng applicability.
12. Tính tỷ lệ hoàn tất riêng cho CUSTOMER_REFERENCE.
13. Trong các reference checks đã hoàn tất, tỷ lệ PASS là bao nhiêu?
14. Vì sao không được gọi tỷ lệ này là “chất lượng tham chiếu của toàn bộ 8 partitions”?
15. Có bao nhiêu partitions chắc chắn đạt cả ba required rules?
16. Q03 thiếu hai bản ghi; có nên đổi NONBLANK và REFERENCE PASS của Q03 thành FAIL không?
17. Vì sao Q02 REFERENCE không phải một data FAIL thứ hai?
18. Vì sao Q05 REFERENCE không phải PASS?
19. Nếu critical publish policy yêu cầu mọi 24 required checks PASS, run có được certified không?
20. Nếu một báo cáo chỉ tính 16 PASS trên 20 completed checks, cần công bố thêm thông tin nào?

### 25.3. Câu hỏi: thời gian và tài nguyên

21. Tính tổng elapsed giả lập của tám EXPECTED_COUNT checks.
22. Tính tổng elapsed của tám NONBLANK checks.
23. Tính tổng elapsed của các REFERENCE checks có attempt.
24. Tính tổng elapsed của toàn bộ attempted checks.
25. Với hai workers, lower bound lý tưởng chỉ từ tổng work là bao nhiêu? Có bảo đảm wall time của run bằng giá trị ấy không?
26. Số checks đã attempted là bao nhiêu? Có bao nhiêu chưa chạy?
27. Rule REFERENCE cap 1.200 ms, nhưng partition chỉ còn 500 ms trước deadline và cleanup reserve 50 ms; available execution budget tối đa bao nhiêu?
28. Nếu một reference query cần tối thiểu 600 ms mới hữu ích trong điều kiện đó, nên launch hay skip?
29. Một check có per-rule timeout 800 ms, nhưng queue wait 700 ms rồi query 200 ms. Nếu hợp đồng yêu cầu ≤800 ms từ admission, check có đúng hạn không?
30. `Future.get(800ms)` timeout có đảm bảo PostgreSQL query đã ngừng không?
31. Vì sao `lock_timeout=200ms` không thay thế `statement_timeout=900ms`?
32. Nếu `work_mem` tăng 16 MB → 128 MB cho mỗi session, vì sao tăng số workers từ 2 lên 20 có thể gây OOM?
33. Nếu hai delivery retries cùng rule/snapshot tạo hai PASS, planned count và completed count có nên tăng thành 25 không?
34. Nếu reference service đang 503 và circuit breaker OPEN, nên đánh outcome cho Q04 thế nào?
35. Nếu Q04 đã PASS hôm trước, có được dùng PASS ấy làm current certified outcome khi hôm nay TIMEOUT không?

### 25.4. Câu hỏi: thiết kế và vận hành

36. Viết PostgreSQL phác thảo tính completed, PASS, FAIL, TIMEOUT và coverage từ evaluation ledger.
37. Viết điều kiện SQL phát hiện những required planned checks hoàn toàn thiếu evaluation row.
38. Thiết kế một policy retry có maximum attempts, jitter và deadline inheritance.
39. Nêu ít nhất 12 metadata fields cần lưu để audit một timeout.
40. Nêu các bước cleanup transaction khi PostgreSQL statement timeout.
41. Phân biệt `check_wall_elapsed_ms` và `db_statement_ms`.
42. Vì sao tăng timeout từ 900 ms lên 9.000 ms không phải luôn là giải pháp?
43. Khi nào có thể dùng sampling, và cần đổi những nhãn/metadata nào của KPI?
44. Thiết kế metric về sức khỏe **của chính bộ DQ checker**.
45. Phác thảo runbook khi reference checks timeout liên tục nhưng source business data chưa biết đúng hay sai.
46. Nêu trường hợp nên HOLD, trường hợp có thể PROVISIONAL và trường hợp được defer.
47. Dùng những checks nào làm positive/negative golden tests cho timeout/cancellation?
48. Nếu query client timeout nhưng DB backend vẫn chạy, xử lý ai, tài nguyên gì và những bằng chứng nào?
49. Có thể suy ra SLO run 10 giây đạt chỉ từ tổng elapsed 7.400 ms không?
50. Thiết kế thông điệp báo cáo cho người dùng dashboard khi có 16 PASS/4 FAIL/2 TIMEOUT/2 SKIPPED.

## 26. Đáp án và lời giải

### 26.1. Tử số, mẫu số và kết quả logic

**Câu 1.** Có 8 partitions và 3 required rules áp cho mỗi partition:

\[
8\times3=\boxed{24\ \text{planned checks}}.
\]

**Câu 2.** EXPECTED_COUNT: **6 PASS, 2 FAIL** (Q03, Q07), không TIMEOUT.

**Câu 3.** NONBLANK: **6 PASS**, **1 FAIL** (Q02), **1 TIMEOUT** (Q05).

**Câu 4.** REFERENCE: **4 PASS** (Q01, Q03, Q07, Q08), **1 FAIL** (Q06), **1 TIMEOUT** (Q04), **2 NOT_EVALUATED_DEPENDENCY** (Q02, Q05).

**Câu 5.** Tổng:

~~~text
PASS    = 6+6+4 = 16
FAIL    = 2+1+1 =  4
TIMEOUT = 0+1+1 =  2
SKIPPED = 0+0+2 =  2
TOTAL   = 24
~~~

**Câu 6.** Completed = PASS + FAIL = **20**; coverage:

\[
\frac{20}{24}=\boxed{83{,}33\%}.
\]

**Câu 7.** Pass rate **among completed**:

\[
\frac{16}{20}=\boxed{80\%}.
\]

**Câu 8.** Known PASS share **of planned**:

\[
\frac{16}{24}=\boxed{66{,}67\%}.
\]

**Câu 9.** Known FAIL share:

\[
\frac4{24}=\boxed{16{,}67\%}.
\]

**Câu 10.** Unverified required checks = TIMEOUT 2 + SKIPPED 2 = **4**; không coi chúng là PASS hay dữ liệu FAIL.

**Câu 11.** Biên logic nếu bốn checks chưa biết cuối cùng được đánh giá:

\[
\frac{16}{24}
\leq \mathrm{ResolvedPassShare}
\leq \frac{20}{24},
\]

tức **66,67% đến 83,33%**. Không phải statistical confidence interval.

**Câu 12.** Reference completed = 4 PASS + 1 FAIL = 5; planned 8:

\[
\frac58=\boxed{62{,}5\%}.
\]

**Câu 13.** Reference PASS among completed:

\[
\frac45=\boxed{80\%}.
\]

**Câu 14.** Ba trong tám reference checks chưa hoàn thành (Q02, Q04, Q05). `4/5` chỉ mô tả năm checks hoàn tất, không phải tám planned partitions. Không dùng một completed-only ratio làm total population result.

**Câu 15.** Chỉ **Q01 và Q08** có cả ba rules PASS. Q03 và Q07 dù reference và nonblank PASS vẫn **FAIL count**, không thể chứng nhận cả partition.

**Câu 16.** Không. EXPECTED_COUNT FAIL của Q03 là một finding về thiếu expected records; hai rules khác có thể PASS trong **phạm vi observed/eligible records đã kiểm**. Tuy vậy, một KPI end-to-end trên expected population vẫn không thể tuyên bố hoàn chỉnh. Phải ghi scope/denominator riêng.

**Câu 17.** Q02 nonblank FAIL vì ID trống, nên reference **không được thực thi** theo dependency contract. Không tạo một FAIL thứ hai không có evidence tham chiếu.

**Câu 18.** Q05 nonblank TIMEOUT, chưa biết đầu vào đạt hay không. Reference không chạy, nên không có bằng chứng PASS.

**Câu 19.** Không. Có bốn FAIL đã xác nhận và bốn unverified; một critical gate yêu cầu mọi rule PASS sẽ HOLD hoặc QUARANTINE theo policy, không thể certified PASS.

**Câu 20.** Phải công bố **20 completed / 24 planned = 83,33% coverage**, hai TIMEOUT, hai SKIPPED, bốn known FAIL, input snapshot, rule policy, partition scope, cùng risk/publish state. Nhãn phù hợp là **80% PASS trong checks hoàn tất**, không phải “80% dữ liệu toàn kỳ đúng”.


### 26.2. Ngân sách, tài nguyên và cancellation

**Câu 21.** Tám EXPECTED_COUNT checks đều có elapsed 100 ms, kể cả hai data FAIL đã hoàn thành:

\[
8\times100=\boxed{800\ \mathrm{ms}}.
\]

**Câu 22.** NONBLANK có bảy completed checks mỗi check 300 ms và một TIMEOUT 800 ms:

\[
7\times300+800=\boxed{2.900\ \mathrm{ms}}.
\]

**Câu 23.** REFERENCE có năm completed (4 PASS + 1 FAIL), mỗi check 500 ms; một TIMEOUT 1.200 ms; hai skips 0 ms:

\[
5\times500+1.200=\boxed{3.700\ \mathrm{ms}}.
\]

**Câu 24.** Tổng elapsed giả lập:

\[
800+2.900+3.700=\boxed{7.400\ \mathrm{ms}}.
\]

Đây là tổng elapsed của **attempts**, không phải CPU-seconds chính xác hay run wall time.

**Câu 25.** Lower bound lý tưởng từ hai workers:

\[
7.400/2=\boxed{3.700\ \mathrm{ms}}.
\]

Không thể đảm bảo run wall time =3.700 ms do dependency (REFERENCE chờ NONBLANK), queue, lock, DB contention, giao nhận result và cleanup. Cũng không thể suy từ tổng dưới 10 giây rằng run luôn đạt run deadline.

**Câu 26.** Attempted checks = 8 count + 8 nonblank + 6 reference = **22**; có **2 chưa được attempt** do dependency. Cả hai reference skips phải có terminal NOT_EVALUATED reason trong manifest/ledger.

**Câu 27.** Min(1.200 ms rule cap, 500 ms remaining partition) − 50 ms cleanup = **450 ms execution allowance**, còn có thể nhỏ hơn nếu run deadline tới sớm.

**Câu 28.** Không nên launch một query cần tối thiểu 600 ms nếu chỉ còn 450 ms. Ghi **NOT_EVALUATED_BUDGET** hoặc trạng thái deferred có policy, giữ planned key và quyết định HOLD/PROVISIONAL thích hợp.

**Câu 29.** Không đúng hạn. Queue 700 ms + query 200 ms = **900 ms từ admission**, vượt deadline 800 ms. Query 200 ms là nhanh, nhưng **end-to-end check đã chậm**.

**Câu 30.** Không. `Future.get` timeout giới hạn chờ caller; `cancel(true)` yêu cầu interrupt hợp tác. PostgreSQL query/backend có thể vẫn chạy; cần `statement_timeout`, cancellation, rollback và backend-clean verification.

**Câu 31.** `lock_timeout` chỉ giới hạn một phần **thời gian chờ khóa**, còn `statement_timeout` giới hạn thời gian statement phía server. Query không chờ lock vẫn có thể chạy CPU/I/O lâu. Cần các guard có semantics khác nhau.

**Câu 32.** `work_mem` dùng theo những operation sort/hash và có thể nhân theo nhiều plan nodes, parallel workers và sessions. Nếu tăng từ 16 lên 128 MB trong khi tăng concurrency 10 lần, tổng RAM có thể tăng nhiều lần, gây spill/OOM/competition. Đây không phải per-database memory cap.

**Câu 33.** Không. Planned key vẫn là một rule/entity/version, retry là một **attempt khác**. Cần idempotent terminal evaluation state, không tăng số planned hay completed vì duplicate attempts.

**Câu 34.** `UNKNOWN_REFERENCE_CIRCUIT_OPEN` hoặc execution-not-evaluated reason theo taxonomy. Không đổi thành FAIL dữ liệu hoặc PASS. Circuit breaker bảo vệ reference service và phải công bố coverage gap.

**Câu 35.** Không, trừ khi có fallback cache/last-known-good được phê duyệt với **snapshot equivalence, TTL, as-of và nhãn STALE/PROVISIONAL**. Với critical rule yêu cầu kiểm mới, phải HOLD khi hôm nay TIMEOUT.

### 26.3. SQL, audit và vận hành

**Câu 36.** SQL trên một evaluation ledger có một terminal row mỗi planned key:

~~~sql
WITH outcomes AS (
  SELECT
    COUNT(*) AS planned_n,
    COUNT(*) FILTER (
      WHERE status IN ('PASS','FAIL')
    ) AS completed_n,
    COUNT(*) FILTER (WHERE status='PASS') AS pass_n,
    COUNT(*) FILTER (WHERE status='FAIL') AS fail_n,
    COUNT(*) FILTER (WHERE status='TIMEOUT') AS timeout_n
  FROM evaluation_ledger
)
SELECT
  planned_n,completed_n,pass_n,fail_n,timeout_n,
  ROUND(
    100.0*completed_n/NULLIF(planned_n,0),2
  ) AS coverage_pct
FROM outcomes;
~~~

**Quan trọng:** Query này chỉ đúng khi ledger có **một hàng cho mọi planned required key**, bao gồm SKIPPED/NOT_STARTED. Nếu ledger chỉ lưu attempted checks, denominator sẽ sai; phải bắt đầu từ `planned_check_manifest` LEFT JOIN terminal evaluation view (như câu 37).

**Câu 37.** SQL dùng planned universe và `LEFT JOIN`:

~~~sql
SELECT
  p.run_id,p.partition_id,p.rule_id
FROM planned_checks AS p
LEFT JOIN evaluation_ledger AS e
  ON e.run_id=p.run_id
 AND e.partition_id=p.partition_id
 AND e.rule_id=p.rule_id
 AND e.rule_policy_version=p.rule_policy_version
WHERE e.run_id IS NULL;
~~~

Các bảng là schema giả định của bài tập. Khi có retries, `evaluation_ledger` phải là **terminal outcomes deduped** theo key/version; nếu không, trước đó cần chọn một terminal generation duy nhất.

**Câu 38.** Ví dụ policy: tối đa **1 original + 1 retry**, chỉ retry transient network/lock errors, backoff có jitter ngẫu nhiên, giữ original absolute deadline và partition/run budget, chờ cleanup/cancel backend, dùng idempotency key `(run,partition,rule,policy,snapshot)`. Full-scan timeout/resource exhausted không retry y hệt ngay khi chưa thay đổi tài nguyên/kế hoạch.

**Câu 39.** Ít nhất 12 fields: `run_id, tenant_id, partition_id, rule_id, rule_policy_version, input_snapshot_id, source_manifest_id, reference_snapshot_id, check_id, attempt_id, attempt_number, scheduled_at, started_at, finished_at, queue_wait_ms, connection_wait_ms, lock_wait_ms, db_elapsed_ms, effective_timeout_ms, remaining_run_budget_ms, execution_status, data_outcome, reason_code, sqlstate, query_tag, worker_id, cancel_requested_at, backend_cancel_confirmed_at, resource_usage, gate_decision, owner`.

**Câu 40.** Khi statement timeout: ghi reason/outcome, gửi cancel nếu cần, **ROLLBACK** transaction đang aborted, đóng/evict connection không chắc sạch, xác nhận backend không còn chạy, giải phóng slots và ghi cleanup latency. Chỉ retry khi policy và remaining deadline cho phép.

**Câu 41.** `check_wall_elapsed_ms` bao gồm thời gian từ lúc admission đến terminal evidence, có thể gồm queue/connection/query/cleanup; `db_statement_ms` đo riêng SQL phía server. Check có thể chậm vì queue dù DB execution nhanh.

**Câu 42.** Query full scan kém tối ưu, chờ lock, spill temp, OOM hoặc overload vẫn tồn tại; tăng timeout có thể tăng cạnh tranh, kéo dài incident và làm chậm OLTP. Trước khi tăng, xem explain plan, index, skew, lock, CPU/I/O, concurrency, sampling alternatives và risk/SLO.

**Câu 43.** Sampling phù hợp profiling hoặc cảnh báo xu hướng nếu business contract cho phép ước lượng; phải ghi `sample_size, sampling_frame, selection_method, estimator, uncertainty` và label **estimated**. Không được gọi “full validated/exact pass rate” khi chỉ sample.

**Câu 44.** Monitor `planned/attempted/completed, timeout rate, dependency skips, resource exhausted, evaluation coverage, queue wait P99, cancel cleanup P95, DB pool saturation, temp spill, last successful reference snapshot, stale publication và alert delivery ACK`.

**Câu 45.** Kiểm master health/source close, giảm/constrain lookup rate, mở breaker theo policy, đánh reference outcome UNKNOWN, không giả data FAIL, HOLD/PROVISIONAL các consumers cần authority, ưu tiên cache/batch/incremental lookup được phê duyệt, thu trace và chạy lại khi service phục hồi; giữ generation/audit.

**Câu 46.** **HOLD:** critical check của tiền/hóa đơn hoặc dữ liệu nhạy cảm chưa xác minh. **PROVISIONAL:** phân tích không critical khi policy cho phép và dashboard thể hiện coverage. **DEFER:** profiling phân vị/diagnostic expensive không chặn nghiệp vụ, có owner và thời hạn. Mọi hành vi do approved policy quyết định.

**Câu 47.** Golden tests: completed PASS/FAIL ở mốc thấp hơn timeout; task ngủ/quá tải tới deadline; queue đầy; parent FAIL/TIMEOUT khiến child SKIPPED; fake JDBC query cancellation; transaction rollback; reference circuit OPEN; resource exhaustion; repeated retries không tăng terminal rows; run deadline và cleanup reserve; stale snapshot không certifiable.

**Câu 48.** Incident on-call/DBA và runner owner kiểm query tag, backend ID, pool connection, `pg_stat_activity`, cancellation/rollback, locks/temp resource. Thu source/run/rule IDs, SQLSTATE, scheduled/start/timeout/cancel timestamps, server/backend logs, resource metrics. Không kill nhầm nghiệp vụ hoặc mở replay chồng trước khi backend sạch.

**Câu 49.** Không. Tổng attempted elapsed **7.400 ms** không tính chính xác queue wait, network, dependency, persist/cleanup hoặc contention. Có hai workers, actual wall phụ thuộc thứ tự và tài nguyên. Phải đo run elapsed từ scheduler, xác minh source close và publication.

**Câu 50.** Thông điệp mẫu:

> Kỳ Q01–Q08, policy v1, source manifest CLOSED: **24 kiểm bắt buộc; 20 hoàn tất (83,33% coverage)**. Trong phần đã hoàn tất: **16 PASS (80%), 4 FAIL**. Còn **2 TIMEOUT và 2 kiểm chưa chạy do phụ thuộc**; kết quả toàn kỳ **chưa đủ chứng cứ để chứng nhận PASS**, trạng thái **HOLD/PROVISIONAL theo hợp đồng**, owner đang xử lý và sẽ công bố một evaluation generation mới sau khi đánh giá lại.

Không tự bỏ bốn checks chưa xác minh khỏi mẫu số và không dùng một tỷ lệ PASS đẹp hơn làm bằng chứng đã giải quyết timeout.


## 27. Mẫu hợp đồng ngân sách tài nguyên và xử lý quá hạn

Ngân sách hiệu năng nên được quản lý như metadata **có version, người chịu trách nhiệm và nguồn số đo**, không chỉ là hằng số trong code.

### 27.1. Ví dụ policy dạng YAML (minh họa trong bài)

~~~yaml
policy_id: DQ_CHECK_EXECUTION_BUDGET
policy_version: "1.0.0"
service: DATA_QUALITY
scope:
  tenant: T1
  source: PAYMENT_ORDERS
  business_window: daily
  priority: HIGH
  source_manifest_required_closed: true

evaluation:
  entity_grain: "tenant + partition + rule + run"
  required_rules:
    - EXPECTED_COUNT
    - CUSTOMER_ID_NONBLANK
    - CUSTOMER_REFERENCE
  dependency:
    CUSTOMER_REFERENCE:
      - CUSTOMER_ID_NONBLANK

deadlines:
  run_wall_ms: 9000
  partition_wall_ms: 1800
  cleanup_reserve_ms: 50
  rule_server_ms:
    EXPECTED_COUNT: 250
    CUSTOMER_ID_NONBLANK: 700
    CUSTOMER_REFERENCE: 1100
  lock_wait_ms: 200

resources:
  max_active_workers: 3
  max_active_database_queries: 3
  max_pending_checks: 6
  postgres_work_mem_mb: 16
  postgres_temp_file_limit_mb: 128
  connection_pool_acquire_deadline_required: true

retry:
  max_attempts: 2
  allowed_error_classes:
    - TRANSIENT_NETWORK
    - TRANSIENT_LOCK_WAIT
  backoff_base_ms: 100
  jitter_max_ms: 100
  inherit_original_deadline: true
  require_cancel_cleanup_confirmation: true

outcome_policy:
  pass_fail_only_if_evaluated: true
  timeout_as_data_failure: false
  dependency_not_pass: NOT_EVALUATED_DEPENDENCY
  budget_exhausted: NOT_EVALUATED_BUDGET
  reference_unavailable: UNKNOWN_REFERENCE
  critical_unverified_gate: HOLD
  noncritical_unverified_gate: PROVISIONAL
  retry_or_replay_requires_new_attempt_audit: true

governance:
  business_owner: DataQualityOwner
  rule_owner: DQEngineering
  resource_owner: DatabasePlatformOwner
  monitoring_owner: DQOnCall
  approval_state: EXAMPLE_NOT_APPROVED
~~~

**Các giá trị trên chỉ có tác dụng minh họa và chưa được phê duyệt cho một môi trường thật.** Phải có deployment config, rollback/version và approval. Nếu DBA định cấu hình ít memory/connections hơn, resource budget của scheduler phải thấp tương ứng.

### 27.2. Quy trình đề xuất thay đổi budget

Một change request cần:

| Metadata | Ví dụ |
|---|---|
| `change_id` | `DQ-BUDGET-REF-20261209-01` |
| Rule/source/tenant | `CUSTOMER_REFERENCE`, T1 |
| Current cap | 1.100 ms |
| Proposed cap | 1.500 ms (chưa duyệt) |
| Evidence | P95/P99 có timeout censoring, DB wait và plan |
| Cause hypothesis | Skew, missing index, reference throttling |
| Impact | Delay run, memory/CPU, coverage, OLTP load |
| Alternatives | Partitioning, batch lookup, index, reduce concurrency |
| Acceptance | Coverage/latency/DB health và no critical regression |
| Test plan | Golden + load + cancellation + rollback |
| Owners/approvers | DQ, DBA/resource owner, business risk owner |
| Effective window | Policy version/date và rollout |
| Historical data | Không xóa prior terminal outcomes |
| Rollback trigger | Pool wait/temp spill/OLTP latency threshold |

**Không tăng timeout chỉ vì quality score đang giảm**: trước hết kiểm metric coverage, source/reference health và lý do query chậm. Khi tăng timeout, phải đo cả tác động đến hệ chia sẻ, không chỉ số check được hoàn tất.

## 28. Checklist trước, trong và sau khi chạy kiểm tra

### 28.1. Trước khi chạy

- [ ] Có source manifest, source close/watermark và partition expected keys.
- [ ] Rule applicability, dependency DAG, grain và policy version rõ ràng.
- [ ] Rule catalog phân loại critical/important/diagnostic.
- [ ] Có **run deadline**, **partition deadline** và **per-rule timeout** không tự reset.
- [ ] Đã dự phòng cancellation/rollback/persistence overhead.
- [ ] Query/resource caps đã được DBA/resource owner review.
- [ ] Có dedicated/bounded connection pool, max active queries, max pending queue.
- [ ] Có timeout khi acquire connection và xử lý queue rejection.
- [ ] Có read-only transaction khi phù hợp; không chạy query tùy tiện trên DB production.
- [ ] Có index/partition strategy và profiling cardinality/skew.
- [ ] Có source-of-truth/reference snapshot theo valid time.
- [ ] Có logic handling NULL, unknown, non-applicable, missing input.
- [ ] Có idempotency key cho attempts, re-evaluations và data corrections.
- [ ] Có gate policy HOLD/PROVISIONAL/defer cho từng mức severity.
- [ ] Có owner, SLA, escalation, approval và audit/version của budget.
- [ ] Golden tests gồm timeout, resource exhausted, queue full, parent skipped và client cancel.

### 28.2. Trong khi chạy

- [ ] Duy trì **planned check ledger** ngay cả khi chưa có kết quả.
- [ ] Admission giữ bounded queue/workers, không tạo vô hạn threads.
- [ ] Đo queue wait, connection wait, DB statement và end-to-end elapsed riêng.
- [ ] Truyền remaining deadline xuống từng check/hop; không cấp lại từ đầu.
- [ ] Set server timeout trước query, không chỉ Future timeout.
- [ ] Kiểm remaining budget và cleanup reserve trước khi launch/retry.
- [ ] Parent FAIL/TIMEOUT được ghi, dependent child có trạng thái NOT_EVALUATED rõ.
- [ ] TIMEOUT/ERROR/UNKNOWN không tự biến thành PASS hoặc data FAIL.
- [ ] Client cancellation đi kèm server-side cleanup/transaction rollback.
- [ ] DB connections không rõ trạng thái bị đóng/evict thay vì trả pool.
- [ ] Resource/queue/lock stats được thu với run/rule/partition tags an toàn.
- [ ] Retry có jitter, max attempts, global cap và remaining deadline.
- [ ] Theo dõi circuit breaker và reference health.
- [ ] Critical rule timeout kích hoạt HOLD/alert như policy quy định.
- [ ] Không làm mất raw/manifest/correction evidence chỉ để giảm thời gian.
- [ ] Không tạo duplicate terminal evaluation outcome sau retry.

### 28.3. Sau khi chạy và khi phát hành

- [ ] Đối soát **planned vs terminal** bằng key-set, không chỉ count.
- [ ] Có đầy đủ PASS, FAIL, TIMEOUT, CANCELLED, RESOURCE_EXHAUSTED, SKIPPED.
- [ ] Kiểm terminal result đúng input/reference snapshot và rule policy version.
- [ ] Công bố **numerator, denominator, evaluation coverage và data pass rate có điều kiện**.
- [ ] Có N/A khi denominator=0, không tự báo 0%/100%.
- [ ] Có rule-specific coverage, đặc biệt các critical/reference rules.
- [ ] Dashboard không dùng stale/last-known-good làm FINAL nếu không được duyệt.
- [ ] Timeouts được phân loại theo queue, DB, lock, network, reference, resource.
- [ ] P95/P99 ghi cỡ mẫu và chính sách xử lý timeouts bị kiểm duyệt.
- [ ] Monitoring xác nhận không còn ghost queries/transactions/locks.
- [ ] Reprocess/replay dùng version mới, giữ old attempt history.
- [ ] Nếu metric đổi sau re-evaluation, có publication generation và consumer notification.
- [ ] Kiểm downstream đã nhận kết quả sửa/restatement nếu cần.
- [ ] Có incident owner, action, due date và triage root cause.
- [ ] Chạy load/canary benchmark sau fix; không đánh giá bằng một run duy nhất.
- [ ] Kiểm policy mới không làm tăng tác động lên OLTP hoặc reference authority.
- [ ] Gate được đóng/mở theo decision evidence, không theo màu dashboard.
- [ ] Lưu lại regression cases cho những timeout đã được điều tra.

### 28.4. Kiểm nhanh bằng sáu câu hỏi

Trước khi chấp nhận một con số DQ score, tự hỏi:

1. Planned population có được xác nhận từ manifest và rule policy không?
2. Có bao nhiêu checks **thực sự hoàn tất**, bao nhiêu chỉ đã được attempt?
3. Những checks còn lại là timeout, skipped vì dependency, reference unknown hay không applicable?
4. Deadline thuộc queue, check, partition hay run, và có đo đúng mốc không?
5. Khi timeout, tài nguyên DB/worker đã được cleanup chưa và ai chịu trách nhiệm?
6. Có thể publish FINAL không, hay phải HOLD/PROVISIONAL với owner và điều kiện đánh giá lại?

## 29. Tổng kết: giới hạn an toàn phải đi cùng trung thực về độ phủ

- **Timeout là thiếu kết quả thực thi**, không phải một giá trị chất lượng của bản ghi. Phải phân biệt FAIL đã có chứng cứ với TIMEOUT/RESOURCE_EXHAUSTED/UNKNOWN.
- **Deadline end-to-end** bao gồm queue, kết nối, SQL, fetch, cleanup và lưu outcome; `statement_timeout` chỉ bảo vệ một phần phía DB.
- **Giới hạn nhiều tầng** theo run/partition/rule và cleanup reserve tránh một check chiếm trọn ngân sách của những check khác.
- **Concurrency, queue, CPU, RAM, temp disk, lock và connections** đều cần budget; tăng worker hoặc timeout có thể làm hiệu năng tổng tệ hơn.
- **Một planned evaluation key** chỉ có một terminal outcome trong cùng generation; attempts/retries không được làm tăng mẫu số.
- **Dependency skips** phải có lý do và không bị nhân thành nhiều data FAIL hoặc PASS giả.
- Bộ demo có **12 partitions × 3 rules = 36 planned checks**, trong đó **26 PASS, 4 FAIL, 4 TIMEOUT, 2 NOT_EVALUATED_DEPENDENCY**.
- **Evaluation coverage=30/36=83,33%**; **pass rate có điều kiện=26/30=86,67%**; known pass share trên toàn plan chỉ **26/36=72,22%**.
- Biên logic của tỷ lệ PASS sau khi đánh giá đầy đủ là **72,22%–88,89%** trong đúng fixture và applicability giả định, không phải khoảng tin cậy thống kê.
- **PostgreSQL** có `statement_timeout`, `lock_timeout`, `temp_file_limit` và transaction cleanup; **Java 17** có bounded executor, monotonic deadline và cooperative cancellation. Hai tầng không thay thế nhau.
- **Future timeout không đảm bảo truy vấn server đã dừng**; phải quan sát cancel/rollback, pool cleanup và ghost workload.
- **Retry chỉ khi transient, còn budget và có idempotency**; dùng jitter/circuit breaker để không làm hệ quá tải thêm.
- **Chọn caps từ benchmark có phân tầng và timeout rate**, không chỉ mean hay P99 của những query hoàn tất.
- **Fail closed** đối với critical checks không có nghĩa ghi data FAIL; đó là quyết định publish gate có owner.
- **Sampling, incremental processing và asynchronous profiling** có thể giảm tải, nhưng phải đổi semantics/metadata thích hợp; không gọi “toàn tập đã PASS” khi một phần chưa kiểm.
- **Khi thiếu evidence**, dữ liệu phải giữ trạng thái HOLD/PROVISIONAL/UNKNOWN tương ứng; về sau re-evaluate có version và công bố lại minh bạch.

**Câu hỏi quan trọng nhất:** *“Nếu một kiểm tra bị dừng do hết thời gian hoặc tài nguyên, hệ thống có bảo vệ được nguồn dữ liệu, biết chính xác kiểm tra nào chưa hoàn thành, không suy PASS/FAIL khi thiếu bằng chứng, và có người chịu trách nhiệm khôi phục – xác minh – công bố lại không?”* Nếu trả lời được, bộ kiểm tra trong **DATA_QUALITY** mới vừa **đủ nhanh để vận hành ở quy mô lớn**, vừa **đủ trung thực để tin cậy khi ra quyết định**.
