# Đối soát số lượng bản ghi và tính toàn vẹn dữ liệu trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng, bảo vệ và vận hành ứng dụng trên Alibaba Cloud: tài khoản/RAM, VPC, ECS, OSS, RDS, container/serverless, sự kiện, giám sát và chi phí. Bài thuộc chương **Quản trị và di chuyển dữ liệu** này hướng dẫn cách chứng minh một đợt **migrate/synchronize dữ liệu** đã mang sang hệ thống đích **đúng tập bản ghi, đúng giá trị và đúng quy tắc nghiệp vụ** — không chỉ dựa vào thông báo “migration succeeded”.

Tình huống xuyên suốt: hệ thống học trực tuyến dùng Spring Boot và **MySQL** lưu học viên, khóa học, đơn hàng, đăng ký; cần chuyển từ MySQL tự vận hành trên ECS sang **ApsaraDB RDS for MySQL**, hoặc sang phiên bản/Region khác. **Alibaba Cloud Data Transmission Service (DTS)** chép dữ liệu ban đầu và thay đổi tăng dần; đội kỹ thuật cần kiểm tra trước khi chuyển API sang DB đích.

Giả sử bảng `orders` nguồn có **1.000.000 hàng** và bảng đích cũng có **1.000.000 hàng**. Đó **không phải bằng chứng** dữ liệu giống nhau: có thể **thiếu 10 orders nhưng thừa 10 orders khác**, hoặc toàn bộ khóa có đủ nhưng **amount/status khác**. Một bản đối soát đáng tin phải trả lời được ít nhất bốn câu hỏi: **đối chiếu cùng phạm vi và cùng thời điểm chưa; các khóa có giống nhau không; các giá trị có giống nhau không; quan hệ và bất biến nghiệp vụ còn đúng không?**

> **Giới hạn bài học:** các lệnh MySQL chỉ dành cho **database lab được ủy quyền** hoặc bản sao staging. Không mặc nhiên chạy `COUNT(*)` toàn bảng, `CHECKSUM TABLE`, `DELETE`, `UPDATE` hay sửa schema trên production. Kiểm chứng migration có thể tiêu tốn CPU/IOPS/network trên **cả nguồn và đích**; tài liệu DTS 2026 khuyến nghị làm ngoài giờ cao điểm và có giới hạn tốc độ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **row count**, **key-set equality**, **column-value equality**, **schema consistency** và **business integrity**.
2. Giải thích vì sao kiểm tra trên dữ liệu đang liên tục thay đổi có thể tạo **sai lệch giả** nếu nguồn/đích không ở cùng **logical cut/snapshot/checkpoint**.
3. Chọn giữa **DTS Full Data Verification, Incremental Data Verification và Schema Verification** theo chế độ migration/synchronization được cấu hình.
4. Nêu chính xác giới hạn DTS: bảng không có PK/unique, sampling, dữ liệu chỉ viết ở destination, đối tượng bị filter, task đã Completed, multi-table merging, tài nguyên đọc và phí.
5. Sử dụng các truy vấn MySQL để so **`COUNT(*)`**, tổng theo partition/status, **tập khóa PK** và **giá trị từng trường có NULL**.
6. Thiết kế đối soát bằng **chunk theo primary key** và **hash canonicalization** cho bảng lớn, hiểu trade-off collision/sampling.
7. Phát hiện thiếu/thừa/sai dữ liệu và **vi phạm ràng buộc nghiệp vụ** như orphan orders, duplicate business key, tiền giao dịch không khớp.
8. Kiểm tra **schema/charset/collation/timezone/DECIMAL/JSON/DDL** khi migrate đồng nhất hoặc khác engine.
9. Lập **cutover gate** với bằng chứng, ngưỡng sai lệch, giám sát CDC latency, freeze writes, rollback plan và trách nhiệm phê duyệt.
10. Tạo bảng báo cáo audit có **nguồn, đích, phạm vi, checkpoint, số liệu, kết quả, người xác nhận** mà không rò rỉ dữ liệu nhạy cảm.
11. Hoàn thành lab đối soát MySQL chứa tình huống **row count bằng nhau nhưng dữ liệu vẫn sai**, sửa lỗi và verify lại.
12. Đánh giá khả năng dùng **DataWorks Data Comparison** hoặc **Cloud Migration Hub Data Verification** khi yêu cầu/nguồn dữ liệu không phù hợp DTS.

## 2. Định nghĩa: “toàn vẹn” phải có nhiều lớp bằng chứng

### 2.1. Ma trận các mức kiểm tra

| Mức | Câu hỏi | Công cụ/bằng chứng | Điều **không chứng minh** |
| --- | --- | --- | --- |
| **L0 — Job status** | DTS task có chuyển dữ liệu mà không lỗi? | Trạng thái task, full/incremental progress | Tất cả bản ghi và giá trị đúng |
| **L1 — Record count** | Số hàng theo tập đối tượng có bằng nhau? | `COUNT(*)`; DTS row-count mode | Không thiếu/thừa bù trừ, không khác value |
| **L2 — Key-set** | Mỗi PK nguồn đều có ở đích, không có khóa thừa? | Anti-join, sort-merge compare, keyed diff | Các field phi khóa giống nhau |
| **L3 — Row values** | Các cột đã định nghĩa cho từng PK có giống nhau? | Null-safe compare, per-row hash/chunk diff, DTS field sampling | Mọi quy tắc nghiệp vụ, nếu rule chưa được kiểm |
| **L4 — Schema** | Types, nullability, defaults, indexes/constraints đúng? | DTS Schema Verification, `SHOW CREATE TABLE`/metadata diff | Nội dung rows hoặc app behavior |
| **L5 — Referential/business** | Tổng tiền, số dư, FK, uniqueness, trạng thái có hợp lệ? | Business invariants, integration tests | Không đảm bảo đúng nếu business rule xác định sai |
| **L6 — Ongoing consistency** | Thay đổi sau full load tiếp tục đồng bộ đúng? | DTS incremental checks, checkpoint, CDC lag, reconciliation | Không phát hiện mọi thay đổi chỉ ở destination |

Các lớp **không thay thế nhau**. Tối thiểu cho migration có giao dịch quan trọng: **L1 + L2/L3 + L4 + L5 + giám sát L6**. Mức kiểm tra theo mẫu có giá trị phát hiện sai lệch nhanh, nhưng **không phải bằng chứng tuyệt đối cho mọi hàng không được lấy mẫu**.

### 2.2. “Cùng phạm vi” có nghĩa cụ thể

Trước mọi phép tính, ghi một **scope contract**:

| Thành phần scope | Ví dụ | Nếu thiếu |
| --- | --- | --- |
| Source | `ecs-mysql-prod`/`learning.orders` | Không biết dữ liệu gốc nào làm chuẩn |
| Destination | `rds-mysql-new`/`learning.orders` | Dễ đọc nhầm replica, DB hoặc Region |
| Table mapping | `orders` → `orders_new`, danh sách cột đối chiếu | So sai object hoặc bỏ qua mapped fields |
| Filter | `tenant_id IN (...)`, `created_at < cutoff` | So tập rows khác nhau rồi kết luận lỗi |
| Logical cut | Binlog file/position hoặc GTID/checkpoint tương ứng | Nguồn/đích có thể đang ở hai mốc khác |
| Key | `order_id` (PK) hoặc unique business key được công nhận | Không ghép được record ổn định |
| Normalization | UTC, numeric scale, collation, JSON, NULL/empty | Báo sai lệch giả hoặc bỏ qua lỗi |
| Tolerance | 0 mismatch cho payment; sampling policy cho log telemetry | Không biết mức lỗi được chấp nhận |
| Run ID | `mig-2026-11-29-01` | Không thể audit và re-run đúng phạm vi |
| Owner | DBA, app owner, security, release lead | Không có người chịu trách nhiệm xác nhận |

**Cùng giờ đồng hồ** chưa chắc là **cùng snapshot logic**: hai DB ở hai kết nối khác nhau, có replication lag, isolation, transaction dài và clock drift. Đối soát có ý nghĩa khi source/destination đại diện **cùng tập thay đổi đã commit** hoặc khi đã **freeze writes** và DTS catch up.

### 2.3. Ba dạng sai lệch

- **Missing at destination:** PK có ở nguồn, chưa có ở đích; nguyên nhân có thể initial load thiếu, CDC lag, mapping/filter hoặc apply failure.
- **Unexpected/extra at destination:** PK chỉ có ở đích; nguyên nhân có thể dual write, app đã đổi endpoint, thao tác thủ công, replay hoặc scope khác.
- **Value mismatch:** PK tồn tại cả hai nhưng `status`, `amount`, `updated_at` hoặc field khác không khớp; có thể do transform, charset/precision/timezone hoặc event đến sai thứ tự.

**Định nghĩa bằng toán học**, với tập PK `S` và `D`:

\[
\text{missing}=|S\setminus D|,\qquad
\text{extra}=|D\setminus S|,\qquad
\text{keyMismatch}=|S\triangle D|.
\]

`|S| = |D|` **không kéo theo** `S=D`; ví dụ `S={101,102,103}` và `D={101,102,999}` có cùng 3 hàng mà khác 1 khóa.

### 2.4. Tại sao hash/count chỉ là phương tiện?

Hai bảng có cùng count vẫn có thể khác nội dung. Hai bảng có cùng `SUM(amount)` vẫn có thể bù trừ giá trị sai. Một **hash aggregate** yếu (XOR/sum of hashes) có thể trùng do hoán vị, duplicate hoặc collision. **Hash theo từng PK/chunk** dựa trên canonical serialization đáng tin hơn để **phát hiện**, nhưng khi thấy lệch vẫn nên drill-down từng PK và field để điều tra. Đối với dữ liệu kế toán cần **đối soát business invariants**, không chỉ so digest.

## 3. Bối cảnh Alibaba Cloud: DTS, DataWorks và Cloud Migration Hub

### 3.1. DTS làm gì trong migration?

~~~mermaid
flowchart TB
  SRC["MySQL nguồn: ECS / self-managed"] --> FULL["DTS full migration / snapshot"]
  SRC --> CDC["DTS incremental: binlog/CDC"]
  FULL --> DST["ApsaraDB RDS MySQL đích"]
  CDC --> DST
  SRC --> V["Data Verification"]
  DST --> V
  V --> C["Full count / row-field sampling"]
  V --> SC["Schema Verification"]
  V --> IV["Incremental DML verification"]
  C --> REPORT["Reports + alerts + manual reconciliation"]
  SC --> REPORT
  IV --> REPORT
  REPORT --> GATE{"Cutover gate đạt?"}
  GATE -->|"Đạt"| SW["Freeze writes, final compare, switch app"]
  GATE -->|"Chưa"| REPAIR["Điều tra scope/latency và sửa có phê duyệt"]
  REPAIR --> V
~~~

**Data Transmission Service (DTS)** thường chuyển data theo **schema → full → incremental** tùy loại task đã chọn. Theo tài liệu DTS, nếu tạo **full migration trước rồi mới tạo incremental migration riêng**, những thay đổi phát sinh **giữa hai giai đoạn** có thể bị bỏ sót. Để hỗ trợ migration ít downtime, nên tạo task với schema/full/incremental phù hợp ngay từ đầu và đảm bảo quyền/binlog/WAL đầy đủ.

### 3.2. Ba chế độ Data Verification (theo DTS 2026)

| DTS mode | Nội dung đối chiếu | Phù hợp | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Full Data Verification** | Toàn bộ dữ liệu trong scope; có **row count** hoặc **row sampling full-field** | Kiểm tra hậu full load, backfill | Row-count không so field; sampling không kiểm toàn bộ rows |
| **Incremental Data Verification** | Các hàng đã thay đổi trong luồng DML incremental | Theo dõi CDC sau khi initial catch-up | **Không** tự phát hiện row chỉ bị thay đổi thủ công ở đích |
| **Schema Verification** | Cấu trúc DB/table/column tương ứng | Trước/đầu cutover và sau schema migration | Không kiểm dữ liệu hàng; hidden columns/column-order có thể tạo báo khác |

Trong tài liệu **Configure data verification**, DTS liệt kê:

- **Full field validation by row sampling:** chọn tỷ lệ **10–100%**; với tập nhỏ có thể kiểm **100%** bất kể tỷ lệ; cần tính phí theo lượng dữ liệu kiểm.
- **Verify based on the number of table rows:** chỉ so row count, **không kiểm nội dung**; theo tài liệu giá đây là chế độ **miễn phí**.
- **Full calibration reference:** `Default` dùng **union source + destination**, `Source` lấy source làm chuẩn (không kiểm hàng thừa ở dest), `Destination` lấy dest làm chuẩn (không kiểm hàng chỉ có ở source).
- **Rate limits:** có thể giới hạn **RPS** và **MBps** mà full verification đọc; giá trị `0` được định nghĩa **không giới hạn**, không phải “không đọc”.
- **Alerts:** trạng thái thất bại, số bản ghi lệch, incremental lag; phải **subscribe** alert trong CloudMonitor nếu muốn nhận thông báo.
- Full/schema verification thường khởi động sau full data write; nếu có incremental write thì khi replication latency lần đầu đạt mức bắt đầu theo điều kiện task (thường **0**).
- Incremental verification chỉ có khi đi cùng **DTS migration/synchronization** thích hợp; **không tạo standalone incremental verification từ list**.

Không suy rằng **mọi instance/engine/version/Region** đều hỗ trợ mọi mode. Cần kiểm tra **supported links/migration types** của DTS và Console tại thời điểm tạo.

### 3.3. Những hạn chế không được bỏ qua

Theo hướng dẫn DTS **12/10/2026**:

1. DTS **không verify bảng có hơn 10.000 rows mà thiếu PK hoặc unique index**.
2. Incremental verification **không thực hiện** cho dữ liệu không có PK/unique constraint.
3. DTS **không verify empty destination table** và **materialized views** theo những giới hạn được tài liệu công bố.
4. DTS không hỗ trợ verification với **multi-table merging** được bật.
5. Incremental data verification không hỗ trợ DB instances dùng **classic network**.
6. Không verify DTS instances có trạng thái **Completed**; lập kế hoạch verification trước khi hoàn tất migration instance.
7. Trong full verification, nếu một bảng có **hơn 100.000 inconsistent records**, DTS có thể **dừng verify bảng đó**; sửa nguyên nhân rồi chạy lại.
8. Full verification bị pause và resumed có thể phải chạy lại; mỗi lần restart migration/sync module có thể làm **full verification khởi động lại**.
9. **Incremental verification có phí kể cả khi task đang Pause** theo tài liệu; không quên cleanup.
10. Khi bật **ETL transformation**, row sampling hoặc schema comparison có thể báo khác biệt được mong đợi nếu không có scope/normalization tương ứng.

Bởi vậy, bảng không PK lớn là **điểm nghẽn chất lượng dữ liệu ngay trước migration**. Hãy bổ sung stable key/unique constraint sau khi kiểm tra uniqueness và tác động DDL, hoặc xây cơ chế kiểm riêng; đừng ghi “DTS verify PASS toàn DB” khi tool đã **skip** nhiều objects.

## 4. Kiểm tra theo cùng thời điểm: snapshot, CDC và cutover

### 4.1. Tại sao chạy `COUNT(*)` hai lần liên tiếp dễ sai?

Giả sử 10:00:00 chạy:

~~~text
Source COUNT(*) = 1000000  (snapshot T1)
10:00:01 có 200 orders mới được commit vào source
10:00:02 chạy Destination COUNT(*) = 1000000 (snapshot T2, CDC đang trễ)
~~~

Count trùng có thể là **ngẫu nhiên**; cũng có thể source đã tăng và dest chưa nhận. Ngược lại, hai count khác nhau cũng chưa chứng minh mất dữ liệu nếu source đang nhận giao dịch mà dest trễ vài giây.

### 4.2. Consistent snapshot và watermark

~~~mermaid
sequenceDiagram
  participant APP as Spring Boot
  participant S as Source MySQL
  participant DTS as DTS full + incremental
  participant D as Destination RDS
  participant V as Verification
  APP->>S: Giao dịch đang ghi liên tục
  DTS->>S: Snapshot + chọn binlog/GTID checkpoint
  DTS->>D: Full load
  DTS->>D: Replay incremental changes
  DTS-->>V: Latency giảm dần
  APP->>S: Freeze writes / read-only cutover gate
  S-->>DTS: Nguồn không phát sinh business writes mới
  DTS->>D: Apply hết changes đến final watermark
  V->>S: Đọc snapshot sau freeze
  V->>D: Đọc snapshot sau catch-up
  V-->>APP: Row count + PK + field + business checks
~~~

**Tính nhất quán theo mốc** cần ghi:

- **Source snapshot identity**: thời điểm/GTID/binlog checkpoint được DTS xác nhận, không chỉ timestamp trên laptop.
- **Target applied checkpoint**: đã apply tới cùng mốc chưa; latency metric là chỉ báo nhưng không thay phép kiểm.
- **Bảng/scope/version của schema**: DDL có thể diễn ra trong migration làm comparison sai.
- **Giao dịch chưa commit**: bị loại khỏi snapshot theo isolation phù hợp, không tính như rows có thật.

Với MySQL InnoDB, `START TRANSACTION WITH CONSISTENT SNAPSHOT` giúp lấy một snapshot ổn định **trong một instance/transaction** (khi isolation phù hợp). Nó **không tạo distributed snapshot chung** giữa hai MySQL instances hoặc tự chờ DTS catch up. Để có đối chiếu cuối an toàn, kết hợp **pause/freeze writes ở ứng dụng, theo dõi watermark/catch-up, snapshot ổn định và cutover gate**.

### 4.3. Freeze writes phải làm thật

Trước cutover:

1. Đưa ứng dụng và batch jobs vào **maintenance/read-only mode** có kiểm chứng, chặn **mọi luồng ghi** vào source: API, scheduler, ETL, queue consumers, admin scripts.
2. Drain requests/transactions đang chạy; đảm bảo các side effects và event producer được xử lý đúng.
3. Ghi **final source checkpoint** và số transactions đã commit.
4. Đợi DTS incremental apply hết log đến checkpoint, kiểm tra **latency** và job status, không chỉ nhìn số 0 thoáng qua.
5. Chạy **final reconciliation** trên scope đã freeze và đưa kết quả vào quyết định.
6. Chuyển backend database endpoint/secrets/config có kiểm soát, xác nhận không có service nào còn ghi nguồn cũ.
7. Giữ nguồn read-only theo thời hạn rollback nếu điều kiện cho phép; không vô tình cho cả hai nguồn nhận ghi.

Tài liệu DTS **Workload switchover procedure** khuyến nghị cutover ngoài giờ cao điểm và **dừng business writes**; có hướng dẫn chờ incremental lag nhỏ trước khi chuyển. Chi tiết pause/restart của từng loại task cần theo đúng playbook/version — **không tùy tiện pause/resume DTS** vì một số quy trình không an toàn khi resume migration task đã pause.

### 4.4. Sai số kỳ vọng, sai số tạm và sai số không chấp nhận

| Loại mismatch | Ví dụ | Hành động |
| --- | --- | --- |
| **Transient due to lag** | Source order 301 vừa commit, dest chưa apply | Chờ CDC catch up, re-verify cùng checkpoint |
| **Expected transform** | `phone` masked, rename field, UTC normalization | Chuẩn hóa so sánh theo mapping đã duyệt |
| **Out of scope** | Bảng audit cũ không được chọn migration | Ghi explicit exclusion, không tính là dữ liệu “đã kiểm” |
| **Real loss** | Order paid có ở source nhưng không ở dest sau freeze | **No-go**, điều tra và repair |
| **Extra unauthorized writes** | Order chỉ có ở đích do worker ghi thẳng | **No-go** cho transactional dataset |
| **Value drift** | `amount` 120000 → 12000 do scale/DECIMAL | **No-go**, sửa transform |
| **Schema drift** | Unique index/FK mất, timezone/charset khác | No-go khi ảnh hưởng correctness; đánh giá rule |
| **Known tolerated telemetry** | 0,01% event log bị loại theo retention policy | Chỉ cho phép nếu scope/rule được owner phê duyệt |

Không tự cho phép ngưỡng “99% rows match” với tiền/đơn hàng chỉ vì báo cáo trông đẹp. **Ngưỡng chấp nhận phụ thuộc classification và business invariant**, không chỉ tỷ lệ phần trăm.

## 5. Đối soát theo lớp: từ count tới bằng chứng có thể truy vết

### 5.1. Vì sao nên kiểm theo nhiều tầng?

Thứ tự kinh tế thường là:

1. **Inventory:** nguồn/đích có đủ bảng, cột, object, permissions?
2. **Row count tổng:** sàng lọc nhanh khác biệt lớn.
3. **Row count theo scope/chunk:** khoanh vùng tenant/time/PK range.
4. **Key-set diff:** thiếu/thừa PK.
5. **Full field compare/hash:** tìm value mismatch theo PK.
6. **Business checks:** total amount, orphan, uniqueness, state machine, application smoke tests.
7. **Ongoing change validation:** CDC incremental, alerts và reconciliation.

~~~mermaid
flowchart TD
  A["Migration task reports success"] --> B["Inventory & schema check"]
  B --> C["COUNT(*) total và theo scope"]
  C --> D{"Counts match?"}
  D -->|"Không"| E["Khoanh vùng tenant/time/PK range"]
  D -->|"Có"| F["PK set compare"]
  E --> F
  F --> G{"PK sets equal?"}
  G -->|"Không"| H["Missing/extra report + root cause"]
  G -->|"Có"| I["Field values/hash canonicalization"]
  I --> J{"Mismatch?"}
  J -->|"Có"| H
  J -->|"Không"| K["Business invariants, CDC lag & cutover gate"]
  H --> L["Repair có phê duyệt, rerun verification"]
  L --> C
  K --> M{"GO / NO-GO"}
~~~

**Đừng lập biên bản "PASS" dựa trên một nguồn**: điều kiện PASS cần biết chính xác **đã kiểm bảng nào, rule nào, sample bao nhiêu %, thời điểm và bao nhiêu lỗi bị loại khỏi scope**.

### 5.2. Metadata để ghi evidence

Mỗi lần đối soát nên ghi:

~~~yaml
# Ví dụ manifest kiểm thử, không chứa bí mật và KHÔNG phải DTS API payload.
run_id: "migration-check-2026-11-29-001"
source:
  engine: "MySQL"
  logical_name: "ecs-mysql-source"
  schema: "learning"
destination:
  engine: "MySQL"
  logical_name: "rds-mysql-target"
  schema: "learning"
scope:
  tables: ["students", "courses", "orders", "enrollments"]
  key_column: "id"
  filter: "all rows; no exclusions"
consistency:
  writes_frozen: true
  source_watermark: "captured and stored outside this manifest"
  target_applied_watermark: "confirmed equivalent to source"
verification:
  row_count: "planned"
  primary_key_set: "planned"
  field_compare: "planned"
  business_rules: "planned"
policy:
  monetary_mismatch_allowed: 0
  missing_primary_keys_allowed: 0
approvals: []
~~~

**Các giá trị source/destination/checkpoint là minh họa**; phải thay bằng giá trị thực từ bản ghi DTS/DB admin. Không ghi AccessKey, DB password, raw PII hoặc những SQL chứa literals nhạy cảm vào manifest.

## 6. Đối soát số lượng bản ghi và phạm vi

### 6.1. `COUNT(*)` so với thống kê ước lượng

Với MySQL InnoDB:

~~~sql
-- Hai lệnh ví dụ; chạy ở đúng schema nguồn và đích riêng.
SELECT COUNT(*) AS exact_count FROM learning.orders;

-- Metadata InnoDB có thể chỉ là ước lượng, không dùng để nghiệm thu.
SELECT table_rows AS estimated_rows
FROM information_schema.tables
WHERE table_schema = 'learning' AND table_name = 'orders';
~~~

`COUNT(*)` trả số hàng tại snapshot mà transaction nhìn thấy. Nhưng trên bảng rất lớn, phép đếm chính xác có thể tiêu tốn I/O/CPU. `information_schema.TABLES.TABLE_ROWS`, `SHOW TABLE STATUS` và nhiều màn hình metrics có thể chứa **ước tính**, không dùng thay row count để quyết định cutover.

**Lưu ý hai instances khác nhau:** phải chạy query trên **hai kết nối khác nhau**, lưu kết quả với snapshot/checkpoint tương ứng. Chỉ có thể join `source_db.orders` và `target_db.orders` trực tiếp khi chúng là **hai schemas trên cùng một MySQL instance**, như lab Mục 14.

### 6.2. Count theo tenant, status và khoảng thời gian

~~~sql
SELECT tenant_id, status,
       COUNT(*) AS row_count,
       SUM(amount_minor) AS amount_sum
FROM learning.orders
WHERE created_at >= '2026-11-01 00:00:00'
  AND created_at <  '2026-12-01 00:00:00'
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
~~~

Đối chiếu **cùng filter**, cùng mốc và cùng mapping giữa nguồn/đích. Nhóm count giúp phát hiện sai lệch tập trung ở một **tenant, status hoặc partition**, dù count toàn bảng bằng nhau. **Count và sum vẫn có thể bằng nhau** trong khi keys hoặc nội dung khác; nhóm này chỉ là bước khoanh vùng.

Các thước đo bổ sung: `MIN/MAX(PK)`, `MIN/MAX(created_at)`, `SUM(amount_minor)`, `COUNT(DISTINCT external_ref)` (nếu business key phù hợp). Với tiền tệ, `amount_minor` biểu diễn đơn vị nhỏ nhất để tránh lỗi float; ngay cả tổng tiền bằng nhau cũng chưa chứng minh từng giao dịch đúng.

### 6.3. Chunk theo dải khóa

~~~sql
-- Một trong các chunk không trùng nhau: [100000, 200000).
SELECT COUNT(*) AS cnt,
       MIN(order_id) AS first_id,
       MAX(order_id) AS last_id,
       SUM(amount_minor) AS sum_minor
FROM learning.orders
WHERE order_id >= 100000
  AND order_id < 200000;
~~~

Các chunk phải **không chồng và không hở** trên cùng PK domain. PK có lỗ hổng là bình thường nên 100.000 vị trí ID không tương đương 100.000 hàng. Với composite PK, chunk theo tuple/index key phù hợp; với UUID phân phối ngẫu nhiên, dùng sorted keyset ranges có thể dễ kiểm hơn chia theo trị số.

Đừng dùng `LIMIT 100000 OFFSET 20000000` để chia bảng lớn: offset sâu thường vẫn phải duyệt nhiều hàng. Tối ưu index/PK range, giới hạn RPS/MBps và đo tác động trên **nguồn lẫn đích**.

### 6.4. Sampling có chứng minh toàn bộ dữ liệu đúng không?

Không. Nếu sai lệch chiếm tỷ lệ `p` và lấy mẫu ngẫu nhiên độc lập `n` hàng, xác suất không bắt được một lỗi xấp xỉ:

\[
P(\text{miss})\approx(1-p)^n.
\]

Đây là mô hình xác suất theo giả định độc lập; trong thực tế lỗi có thể tập trung ở **một bảng, tenant hoặc time range**, khiến random sample bỏ sót. Sampling 10% không cho phép viết “90% còn lại chắc chắn đúng”. Đối với giao dịch tài chính, cần yêu cầu **full field/key verification** hoặc chiến lược kiểm đầy đủ có bằng chứng.

## 7. Đối soát tập khóa: missing, extra và duplicate

### 7.1. Anti-join chỉ dùng khi cùng MySQL instance

Nếu nguồn/đích là **hai schemas lab trong cùng một MySQL**:

~~~sql
-- PK có ở source nhưng thiếu ở destination.
SELECT s.order_id AS missing_at_destination
FROM verify_src_lab.orders s
LEFT JOIN verify_dst_lab.orders d ON d.order_id = s.order_id
WHERE d.order_id IS NULL
ORDER BY s.order_id;

-- PK chỉ có ở destination.
SELECT d.order_id AS extra_at_destination
FROM verify_dst_lab.orders d
LEFT JOIN verify_src_lab.orders s ON s.order_id = d.order_id
WHERE s.order_id IS NULL
ORDER BY d.order_id;

-- Tương đương phía missing, an toàn với NULL hơn NOT IN.
SELECT s.order_id
FROM verify_src_lab.orders s
WHERE NOT EXISTS (
  SELECT 1 FROM verify_dst_lab.orders d
  WHERE d.order_id = s.order_id
)
ORDER BY s.order_id;
~~~

Nếu là **hai RDS/ECS DB instances khác nhau**, dùng DTS verification, DataWorks compare hoặc verifier riêng đọc hai **sorted streams** để so PK. Đừng mở remote table links hoặc cấp quyền DB rộng chỉ để chạy anti-join.

### 7.2. Identity và unique business key

| Key | Khi sử dụng | Rủi ro |
| --- | --- | --- |
| Stable source PK `order_id` | MySQL → MySQL giữ nguyên ID | Không còn phù hợp nếu dest re-generates IDs |
| `tenant_id + external_order_ref` | Khi PK thay nhưng business key không đổi | Phải có unique semantics rõ |
| `student_id + course_id` | Enrollment logic | Cần xử lý re-enrollment, duplicate, soft delete |
| Email / phone | Không mặc định là business key | Có thể đổi, trùng và chứa PII |
| Target UUID mới | Cần mapping PK source↔target | Không đối chiếu theo ID trực tiếp |

Kiểm tra duplicate business key trên từng phía:

~~~sql
SELECT tenant_id, external_order_ref, COUNT(*) AS n
FROM learning.orders
GROUP BY tenant_id, external_order_ref
HAVING COUNT(*) > 1;
~~~

Nếu business key có thể NULL, định nghĩa rõ NULL được phép và cách kiểm; **PRIMARY KEY uniqueness không tự bảo đảm external payment reference không trùng**.

### 7.3. Khi có filter/transform

Đối soát phải áp dụng **expected target representation** chứ không chỉ so vật lý:

~~~text
Source scope:
  orders where created_at >= cutover_retention_date

Source -> destination mapping:
  source.orders.order_id -> destination.orders.id
  source.name -> destination.masked_name (policy-defined)
  source.updated_at local time -> destination UTC timestamp

Acceptance:
  Every eligible source business key represented once at destination;
  no unexpected destination business key;
  status and amount match after documented transformation;
  no raw sensitive name data leaked.
~~~

DTS Full calibration reference = Source có thể **bỏ qua rows thừa ở destination**, khác với Default (union). Nếu mục tiêu **đích không chứa bản ghi ngoài dự kiến**, chọn reference và rule phù hợp để kiểm tra cả **extra rows**.

## 8. So giá trị từng trường: NULL, kiểu dữ liệu và hashing

### 8.1. NULL-safe compare trong MySQL

MySQL phép `=` trả UNKNOWN nếu có NULL; dùng `<=>`:

~~~sql
-- Hai schema cùng MySQL instance trong lab.
SELECT s.order_id,
       s.amount_minor AS source_amount,
       d.amount_minor AS target_amount,
       s.status AS source_status,
       d.status AS target_status,
       s.note AS source_note,
       d.note AS target_note
FROM verify_src_lab.orders s
JOIN verify_dst_lab.orders d ON d.order_id = s.order_id
WHERE NOT (
    (s.tenant_id <=> d.tenant_id)
    AND (s.amount_minor <=> d.amount_minor)
    AND (s.status <=> d.status)
    AND (CAST(s.note AS BINARY) <=> CAST(d.note AS BINARY))
    AND (s.updated_at <=> d.updated_at)
)
ORDER BY s.order_id;
~~~

`CAST(... AS BINARY)` với note kiểm bytes của string khi policy yêu cầu. Nếu collation nguồn không phân biệt hoa/thường, so text bằng `=` có thể coi `'Java'` và `'java'` bằng nhau. Ngược lại, nếu business chủ ý cho phép Unicode normalization/case folding, phải **chuẩn hóa theo policy trước** chứ không tự đòi byte-exact.

### 8.2. Những trường hợp gây sai lệch giả hoặc sai lệch thật

| Kiểu | Ví dụ | Cách giải thích/normalize |
| --- | --- | --- |
| DATETIME/TIMESTAMP | `2026-11-29T02:00:00Z` vs `09:00:00+07:00` | Cùng instant UTC, cùng microsecond precision |
| DECIMAL | `120.00` vs `120.0` | So số với scale/chính sách tiền đã thống nhất |
| FLOAT/DOUBLE | `0.1` round-trip khác | Đặt tolerance có phê duyệt; tránh cho ledger |
| Unicode | NFC vs NFD, tiếng Việt có dấu | Chọn canonical normalization rõ |
| VARCHAR | `'Java'` vs `'java'` | Byte-exact hay collation-based theo business |
| NULL/empty | `NULL` vs `''` | Không tự coi bằng nhau |
| BINARY/BLOB | Bytes khác encoding text | Hash raw bytes và size |
| JSON | Key order/whitespace khác | Canonical JSON nếu chỉ quan tâm semantic |
| ENUM | `'PAID'` vs `'paid'` | Mapping trạng thái và allowed transitions |
| PK UUID | PK bị cấp mới ở target | Dùng stable source↔target key mapping |

**Khác engine**: PostgreSQL dùng `IS NOT DISTINCT FROM`, SQL Server có cách xử lý NULL theo phiên bản. Đừng sao chép cú pháp `<=>` sang PostgreSQL.

### 8.3. Fingerprint của từng dòng

\[
h_i=SHA256(\operatorname{canonical}(PK_i,c_{1i},\ldots,c_{mi})).
\]

Canonical encoding cần: thứ tự field cố định, type tags, length-prefix, phân biệt NULL/empty/0, timezone UTC, DECIMAL normalized, Unicode NFC nếu policy cho phép, JSON semantic canonicalization khi cần. **`CONCAT_WS('|',...)` không phải serialization an toàn**: nó có thể bỏ qua NULL và delimiter có thể nằm trong dữ liệu.

Nếu chỉ truyền digests từ hai DB, verifier có thể phát hiện mismatch mà không vận chuyển mọi giá trị PII, nhưng **digest vẫn có thể mang rủi ro suy luận dữ liệu**; hạn chế access/retention. Với từng digest lệch, lấy đúng PK và so fields bằng secure channel để xác nhận.

### 8.4. Sorted-stream compare trên hai kết nối

~~~text
Preconditions:
  Stable comparable snapshots or frozen writes + matched CDC watermark;
  Same source/destination scope and canonical mapping;
  Read-only credentials, TLS and approved resource limits.

For each disjoint PK key range [lo,hi):
  open source cursor ORDER BY PK
  open target cursor ORDER BY PK
  while either has remaining row:
    if source_key < target_key:
      report MISSING(destination, source_key)
      advance source
    else if target_key < source_key:
      report EXTRA(destination, target_key)
      advance target
    else:
      if sha256(canonical(source_row)) != sha256(canonical(target_row)):
        report FIELD_MISMATCH(source_key)
        compare individual fields with approved normalization
      advance both
  checkpoint this range only after successful comparison

After last range:
  compare aggregates, business invariants and replication checkpoint;
  sign/redact/store reconciliation evidence;
  pass cutover gate only when critical mismatches == 0.
~~~

Phương pháp này dùng memory **O(1)** cho hai cursor tại một thời điểm, và dải PK giúp retry từng phần. Nhưng một verifier chạy vài giờ **không tự giữ được snapshot giữa hai instances**: nếu writes còn diễn ra, cần snapshot/CDC strategy hoặc freeze để đảm bảo thời điểm.

### 8.5. Chunk hashes không phải thần dược

Với bảng lớn, có thể so count + keyed digests theo **PK ranges**, rồi drill-down các ranges mismatch. **CRC32, XOR hoặc SUM(hash)** chỉ là heuristic khi chưa chứng minh khả năng chống collision/duplicate. Với dữ liệu critical, cần per-key equality/full comparison ở scope có yêu cầu 0 lỗi.

Một vài kích thước chunk để **thử nghiệm**, không phải cấu hình tối ưu mặc định:

| Chunk rows | Lợi ích | Rủi ro |
| --- | --- | --- |
| 1.000–10.000 | Dễ retry, query ngắn | Nhiều round trips |
| 100.000 | Cân đối ở một số DB | IOPS/CPU đáng kể |
| 1.000.000 | Ít requests | Snapshot dài, timeout hoặc lock/resource pressure |
| Theo tenant/time | Dễ quản trị scope | Skew tenant, chunk không đều |
| Theo PK range | Dễ dùng index | UUID/composite key cần thiết kế riêng |

**`CHECKSUM TABLE` của DB engine không được coi là bằng chứng logic cross-engine**: MySQL, PostgreSQL và các phiên bản/engine khác nhau có thể dùng representation/checksum semantics khác. Dùng canonical logical rows hoặc công cụ verification có chứng minh hỗ trợ.

## 9. Tính toàn vẹn schema, constraints và quan hệ

### 9.1. Dữ liệu đúng nhưng schema sai vẫn là migration lỗi

Nếu dữ liệu được chép đủ nhưng đích **mất unique constraint**, một lần retry sau cutover có thể tạo duplicate payment. Nếu cột `DECIMAL(18,2)` bị đổi thành `FLOAT`, giá trị hiện tại có thể hiển thị gần đúng nhưng giao dịch sau này sai. Nếu cột `tenant_id` mất `NOT NULL`, app có thể vô tình tạo row không có owner.

Bảng kiểm schema:

| Thành phần | Phải so gì | Rủi ro nếu lệch |
| --- | --- | --- |
| Table/column inventory | Tên object, danh sách và vị trí columns có mapping | Bỏ cột, đọc sai ETL projection |
| Data type | `BIGINT` vs `INT`, `DECIMAL(p,s)`, dates/JSON/BLOB | Overflow, làm tròn, loss of precision |
| Nullability | `NULL/NOT NULL` | Vi phạm business invariant |
| Defaults | Default hiện tại, `CURRENT_TIMESTAMP`, generated columns | Dữ liệu ghi sau cutover khác |
| Primary/unique | Keys và index fields đúng thứ tự | Duplicate, CDC key mapping không ổn định |
| Foreign keys | Constraint, cascade action, referenced table | Orphan hoặc xóa cascade không mong muốn |
| Check constraints | Expression/validity theo engine | Status ngoài tập hợp |
| Charset/collation | Unicode, case/accent sensitivity, sort | Search/unique khác, lỗi tiếng Việt |
| Timezone/time precision | TIMESTAMP/DATETIME, fractional seconds | Lệch sự kiện và báo cáo |
| Indexing/performance | Index/partition strategy | Query regression, timeouts |
| Triggers/procedures | Behavior, side effects, privileges | Double write, không cập nhật derived data |
| Account permissions | DML/DDL/grants và application auth | App lỗi hoặc quyền quá rộng |

### 9.2. Truy vấn metadata MySQL

~~~sql
-- Chạy trong MySQL lab: hai schema chung instance.
SELECT table_schema, table_name, ordinal_position,
       column_name, data_type, column_type,
       is_nullable, column_default,
       character_set_name, collation_name
FROM information_schema.columns
WHERE table_schema IN ('verify_src_lab','verify_dst_lab')
  AND table_name = 'orders'
ORDER BY column_name, table_schema;

-- Xem index và unique, cần so cả hai schemas.
SELECT table_schema, table_name, index_name,
       non_unique, seq_in_index, column_name
FROM information_schema.statistics
WHERE table_schema IN ('verify_src_lab','verify_dst_lab')
  AND table_name = 'orders'
ORDER BY index_name, table_schema, seq_in_index;

-- Hiển thị CREATE TABLE nguồn và đích để DBA rà soát.
SHOW CREATE TABLE verify_src_lab.orders;
SHOW CREATE TABLE verify_dst_lab.orders;
~~~

Metadata comparison cần loại bỏ **khác biệt có chủ đích** như tên schema, storage engine option, generated identifiers hoặc collation migration được duyệt. Đừng chỉ dùng so chuỗi `SHOW CREATE TABLE` byte-to-byte rồi báo mọi khác biệt là lỗi; chuẩn hóa cấu trúc theo **logical schema contract**.

### 9.3. Schema verification của DTS không so dữ liệu rows

DTS **Schema Verification** phát hiện khác biệt cấu trúc theo supported link. Theo tài liệu, hidden columns có thể làm chênh **column ordinal positions**, dẫn tới cảnh báo; mapping tên cột có thể cũng bị đánh dấu không nhất quán. Phải mở **Check Details** và đánh giá đúng semantic differences, không tắt hết cảnh báo.

**Đừng coi một báo cáo schema PASS là bằng chứng record values/PK sets bằng nhau.** Tương tự, row count PASS không đảm bảo constraints được triển khai đúng.

## 10. Đối soát ràng buộc nghiệp vụ và tính toàn vẹn tham chiếu

### 10.1. Business rules vượt khả năng kiểm từng byte

Một hệ thống đào tạo có ít nhất:

- **Không duplicate enrollment** cho cùng `(student_id, course_id, enrollment_attempt)` theo quy tắc hệ thống.
- **Không có enrollment trỏ tới student/course không tồn tại** nếu policy không cho orphan.
- **Đơn hàng PAID phải có thanh toán đã xác nhận**, không chỉ trùng chuỗi trạng thái.
- `amount_minor` không âm khi là charge (refund dùng dòng/loại giao dịch riêng).
- Tổng tiền trong ledger phải theo đối soát debit/credit, không chỉ sum rows.
- `tenant_id` của order, student và course phải phù hợp scope quyền.
- Các trạng thái chuyển hợp lệ (`PENDING → PAID → REFUNDED` theo policy).
- Mốc thời gian bắt đầu/kết thúc và timezone phải hợp lý.

### 10.2. Kiểm tra orphan và duplicate

~~~sql
-- Ví dụ schema nghiệp vụ có enrollments, students, courses.
SELECT e.student_id, e.course_id
FROM learning.enrollments e
LEFT JOIN learning.students s ON s.student_id = e.student_id
LEFT JOIN learning.courses c ON c.course_id = e.course_id
WHERE s.student_id IS NULL OR c.course_id IS NULL
LIMIT 100;

-- Với nhiều lần đăng ký hợp lệ, khóa business phải bao gồm attempt/version.
SELECT student_id, course_id, enrollment_attempt, COUNT(*) AS n
FROM learning.enrollments
GROUP BY student_id, course_id, enrollment_attempt
HAVING COUNT(*) > 1
LIMIT 100;

-- Chỉ là invariant minh họa; phải xác nhận business rule trước.
SELECT order_id, tenant_id, amount_minor, status
FROM learning.orders
WHERE amount_minor < 0
   OR status NOT IN ('PENDING','PAID','REFUNDED','CANCELLED')
LIMIT 100;
~~~

Các bảng `learning.enrollments/students/courses` là **schema ví dụ**, không được tạo bởi lab `verify_*` ở Mục 14. Không chạy các câu trên nếu tên bảng/constraints thật khác. Với PII, báo cáo chỉ lưu **hashed IDs/mismatch count**, không export full rows không cần thiết.

### 10.3. Tổng theo business state và quyết toán

~~~sql
-- Chạy ở nguồn và đích với cùng mốc, scope, timezone và currency.
SELECT tenant_id, status,
       COUNT(*) AS orders,
       SUM(amount_minor) AS total_minor
FROM learning.orders
WHERE created_at >= '2026-11-01 00:00:00'
  AND created_at <  '2026-12-01 00:00:00'
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
~~~

**Không lấy phép cộng giá trị theo trạng thái làm “tổng doanh thu” nếu business chưa định nghĩa**. Ví dụ refund có thể phải bù bằng ledger riêng; currency có thể khác, giá có VAT/tỷ giá, pending không tạo doanh thu. Đối soát dòng tiền phải dùng **quy tắc kế toán/business đã được phê duyệt**, và nếu cần **double-entry ledger**, kiểm tra từng bút toán cân bằng theo currency/tenant/batch.

### 10.4. Referential integrity sau migration heterogeneous

Nếu chuyển MySQL → PostgreSQL, constraint semantics, sequence values, collation, `ON DELETE CASCADE` và các trigger có thể thay đổi. Phải kiểm **trạng thái dữ liệu hiện tại + behavior cho dữ liệu mới**:

1. Dữ liệu trước cutover không có orphan/duplicate ngoài policy.
2. Constraints thật ở đích đang **ENABLED/VALIDATED**, không chỉ định nghĩa trên giấy.
3. Sequence/identity generator ở đích lớn hơn các IDs đã migrate, tránh duplicate khi insert tiếp.
4. App integration tests: tạo đơn, hoàn tiền, đăng ký, xóa/hủy theo policy.
5. Các event/trigger không làm **double-apply** khi CDC hoặc app retry.

Nếu constraint bị tắt khi bulk load cho hiệu năng, **phải re-enable và validate sau load** trước khi GO.

## 11. DTS Data Verification: cấu hình, đọc báo cáo, sửa và chạy lại

### 11.1. Chuẩn bị trước khi bật DTS verification

- DTS migration/synchronization task đã cấu hình đúng **source/target Region, databases, table mapping, migration types**.
- Network: DTS server CIDR được phép qua source/dest whitelist, các quyền read được cấp; tránh mở `0.0.0.0/0`.
- PK/unique keys tồn tại và đã xem coverage; bảng hơn 10.000 rows thiếu key có thể **bị skip**.
- Có CPU/IOPS headroom ở **cả nguồn/đích**; tài liệu chính thức khuyên **off-peak** và nêu ví dụ load CPU dưới 30% khi verification.
- Xác định **Default union benchmark** hay Source/Destination benchmark; không chọn Source nếu yêu cầu phát hiện extra target.
- Chọn mức nghiệm thu: row count miễn phí hay field sampling có phí, tỷ lệ mẫu theo criticality.
- Với DTS task có incremental replication, xác nhận mode incremental verification **thực sự có trong options**, không giả định standalone support.
- Đặt budget, giới hạn **rows per second** và **MB/s** cho full verification.

### 11.2. Workflow cấu hình trong DTS Console

Theo **Configure data verification — 12/10/2026**:

1. Mở **Data Transmission Service → Data Verification** hoặc trong **Data Migration/Data Synchronization task** chọn instance ID → **Task Management/Basic Information → Create Verification Task**.
2. Chọn đúng **Data Verification Mode**: Full, Incremental, Schema theo task/migration types.
3. Với **Full**, chọn **Verify based on number of table rows** hoặc **Full field validation by row sampling (10–100%)**, đặt benchmark và RPS/MBps.
4. Xác định **Verification Objects**; kiểm bảng/tên đã mapping, excluded tables, filters và biến đổi ETL.
5. Thiết lập **Full/Incremental verification alerts** theo task failed, mismatch threshold và incremental lag theo tài liệu.
6. Trong **CloudMonitor**, **subscribe alert rule** để thật sự nhận thông báo (chỉ bật rule ở DTS chưa chắc gửi notification).
7. Bắt đầu task và xem **Progress/Check Details** khi đã đến trạng thái cho phép.
8. Xuất báo cáo và xác định mismatches theo table/PK; chỉ tạo repair request nếu đã xác minh nguyên nhân.

DTS có thể tự khởi động **full/schema** sau full load, hoặc sau khi incremental latency lần đầu đạt 0 khi task có incremental. Không tự ép đối soát ở thời điểm CDC đang trễ rồi diễn giải mismatch là mất dữ liệu.

### 11.3. Ba loại kết quả và cách đọc

| Kết quả trên DTS | Có thể kết luận gì? | Cần làm tiếp |
| --- | --- | --- |
| `Full row-count PASS` | Counts theo scope được DTS kiểm khớp | Vẫn cần field/PK/business validation |
| `Full field sampling PASS` | Các sampled rows/fields trong scope khớp | Ghi sample %, xác định còn phần chưa kiểm |
| `Incremental PASS` | Thay đổi **source-side DML** trong khoảng kiểm không có mismatch được phát hiện | Không chứng minh destination-only writes đúng |
| `Schema PASS` | Các schema objects được hỗ trợ trong scope khớp | Kiểm constraints/behavior và field values |
| `Inconsistent Records > 0` | Có mismatch thực hoặc tạm do lag/transform | Mở report, xác minh mốc và drill-down |
| `Failed/Skipped` | **Không được xác nhận PASS** | Sửa PK/network/permissions/threshold hoặc dùng alternative |
| `Completed job nhưng verification chưa chạy` | Data moving status không tương đương QA dữ liệu | Lập verification bổ sung theo hỗ trợ, không tự claim migrated data verified |

**Một chi tiết dễ nhầm theo trang View data verification details (17/09/2026):** `Total Number of Records` trong view có thể là **estimate**, còn `Number of records completed by verification` là **số đã kiểm thực**. Không lấy estimated progress denominator làm row-count audit chính thức. Incremental verification có thể **gộp nhiều thay đổi trên cùng row** trong một khoảng, nên số records hiển thị thấp hơn tổng số DML events.

### 11.4. Khi nào xem Check Details?

- Full/schema verification: mở **Check Details khi task Complete**.
- Incremental: mở khi **Current Offset đã đi qua thời điểm change** cần kiểm.
- Với incremental, DTS tự **re-verify mismatch khoảng mỗi 10 phút** theo tài liệu; khoảng thời gian có thể lâu hơn nếu mismatch nhiều.
- **Inconsistent data report mặc định giữ 30 ngày**; phải xuất audit report vào nơi bảo mật theo retention policy nếu cần lưu lâu hơn.
- Khi mismatch count = 0, có thể không có report rows xuất ra — không coi việc “không có report” là lỗi.
- Khi mismatch khác 0, chọn **View Report/Download Report**; một số full verification task cho tải **revised SQL**.

**Rất quan trọng:** DTS báo **cẩn trọng với DELETE trong revised SQL**. **Không chạy SQL sửa tự động** trên production chỉ vì công cụ sinh ra; phải review source-of-truth, cutover state, constraints, backup và approval. Sửa sai trên **đúng phía** theo authority contract, sau đó **chạy lại verification**.

### 11.5. DTS verification cost và vòng đời task

| Mode | Giá/ghi chú theo docs 2026 |
| --- | --- |
| Schema verification | **Miễn phí** theo bảng billing DTS |
| Full row-count verification | **Miễn phí** |
| Full field validation by row sampling | **Có phí**, theo lượng dữ liệu verify |
| Incremental verification | **Pay-as-you-go**, phụ thuộc Region/shards/runtime; **có phí khi paused** |
| Full comparison tự xây | Tính tài nguyên RDS/ECS/network/OSS/logs, dù DTS mode miễn phí |

Đơn giá cụ thể **không cố định** theo bài học; xem trang mua/giá theo Region/SKU. **Miễn phí DTS service cho row-count không đồng nghĩa truy vấn đọc từ RDS miễn tài nguyên**.

### 11.6. Khi DTS verification không đáp ứng nhu cầu

- **DataWorks Data Comparison** (2026) có **metric-based comparison** như count/MAX/MIN/SUM và **full-text/row-by-row** theo PK. Theo tài liệu 2026, **Data Comparison node chỉ dùng Serverless resource groups** và phần lưu **full-text comparison results** dùng **MaxCompute** được liên kết.
- **Cloud Migration Hub (CMH) Data Verification** hướng tới kiểm chứng dữ liệu DB và OSS sau migration; agent chạy gần dữ liệu, khuyến nghị ECS để bảo vệ thông tin và có thể sampling/cutover checks.
- **Verifier tự xây** dùng JDBC/DB-specific snapshot, sorted-key streams, canonical hashes và DLQ/report khi cần business rules đặc thù.
- Với **OSS object migration**, kiểm object key/count/size, ETag/checksum metadata phù hợp, content digest cho đối tượng có chính sách và permissions/versioning; **không đồng nhất ETag mọi trường hợp với MD5 nội dung** (multipart/encryption khác). Nội dung bài này tập trung database, nhưng tư duy **cùng scope/key/content/metadata** có thể áp dụng cho object storage.

## 12. GO/NO-GO cutover, rollback và hồ sơ nghiệm thu

### 12.1. Gate có ngưỡng theo criticality

| Tiêu chí | Ví dụ cho bảng đơn hàng thanh toán | Trạng thái |
| --- | --- | --- |
| Source writes frozen thực sự | API, worker, cron và admin jobs không còn ghi source | Phải PASS |
| DTS task healthy và caught up | Áp dụng tới final checkpoint, lag ổn định | Phải PASS |
| Table scope/object inventory | Đủ bảng, exclusions được duyệt | Phải PASS |
| Counts per table/tenant | `abs(src-dst)=0` tại cùng mốc | Phải PASS |
| PK missing/extra | `0/0` | Phải PASS |
| Critical value mismatch | `0` trên các cột tiền/owner/status | Phải PASS |
| Schema/constraints | PK, unique, FK, precision, collation phù hợp | Phải PASS |
| Business invariants | Ledger/enrollment/access rules | Phải PASS |
| Application smoke test | Read/write/transaction path trên target staging | Phải PASS |
| Backup/rollback | Restore point, owner, timeout, side effects plan | Phải PASS |
| Monitoring/alerts | SQL errors, CDC lag, DB saturation, billing | Phải PASS |
| Low-criticality telemetry | Tolerance có chữ ký owner, rõ scope/retention | Có điều kiện |

**Mọi task Failed/Skipped ảnh hưởng bảng critical đều là NO-GO**, dù màn hình tổng hợp có hiển thị 100% process hoặc mọi counts được kiểm trùng nhau.

### 12.2. Quy trình cutover tham chiếu

~~~mermaid
flowchart TD
  P["Preflight: schema/PK, backup, DTS sync enabled"] --> F["Initial full migration"]
  F --> I["Incremental catch-up, preliminary verify"]
  I --> Q{"Mismatches critical?"}
  Q -->|"Có"| FIX["Root cause + repair có duyệt + reverify"]
  FIX --> I
  Q -->|"Không"| FREEZE["Freeze all source writers"]
  FREEZE --> WAIT["Drain in-flight, capture checkpoint, wait apply"]
  WAIT --> V["Final count + PK + field + invariants"]
  V --> G{"GO/NO-GO gate"}
  G -->|"NO-GO"| STOP["Giữ source authoritative, không switch"]
  G -->|"GO"| SWITCH["Switch app DB endpoint/credentials"]
  SWITCH --> SMOKE["Smoke + metrics + business validation"]
  SMOKE --> DONE{"Stable SLO?"}
  DONE -->|"Có"| MON["Monitor, preserve rollback window, audit"]
  DONE -->|"Không"| RB["Escalate rollback decision and target writes reconciliation"]
~~~

**Rollback không chỉ là đổi DNS trở lại nguồn** nếu sau cutover đích đã có writes mới. Trước khi đổi ngược phải xác định **destination-only committed transactions**, cách chuyển/đối soát về source hoặc bù trừ nghiệp vụ; nếu không có thể mất giao dịch đã được người dùng xác nhận.

### 12.3. Hồ sơ chứng minh migration đã được xác nhận

~~~yaml
# Minh họa report manifest, không chứa dữ liệu nhạy cảm.
run_id: "mig-check-2026-11-29-001"
job_type: "DTS MySQL to RDS MySQL"
phase: "final-cutover-check"
source: "source-instance-id-redacted"
destination: "target-instance-id-redacted"
scope:
  tables_total: 4
  tables_verified: 4
  excluded_tables: []
checkpoints:
  source_log_position: "recorded-in-secure-audit"
  target_applied_position: "matched"
results:
  row_count_mismatch_tables: 0
  missing_primary_keys: 0
  extra_primary_keys: 0
  critical_field_mismatches: 0
  unresolved_schema_errors: 0
  unresolved_business_invariants: 0
  verification_failures_or_skips: 0
decision:
  recommendation: "GO"
  approval_required_from: ["db-owner", "app-owner", "release-lead"]
  approved: false
artefacts:
  data_verification_report_location: "restricted-evidence-storage"
  backup_restore_evidence: "restricted-evidence-storage"
~~~

Đây chỉ là **biểu mẫu**, không phải báo cáo migration thật. `recommendation: GO` trong ví dụ **không thay thế approval**; `approved: false` nghĩa chưa được phép cutover.

### 12.4. Observability sau cutover

Theo dõi ít nhất:

- RDS CPU/IOPS/latency, active DB connections và MySQL errors.
- API error rate, p95/p99 latency, failed payments/enrollments, retry duplicate rates.
- Số writes/giờ trên **source cũ**: nếu còn, đây là điều kiện cảnh báo nghiêm trọng.
- Destination business totals/chunk checks, row-count drift.
- DTS task status và CDC/checkpoint nếu vẫn phục vụ rollback/dual-run theo runbook.
- Số inconsistent records mới, tự recheck và DLQ.
- Chi phí DTS validation paused, RDS instances/proxies, backup retention, ECS verifier, SLS/CloudMonitor.
- Chính sách bảo vệ dữ liệu/PII trong verification reports và thời hạn giữ evidence.

**Không kết thúc migration và xóa source ngay khi API trả HTTP 200**. Duy trì **observation/rollback window** theo RPO/RTO và dữ liệu đã ghi sau cutover; đóng task/giải phóng nguồn theo kế hoạch được duyệt.

## 13. Lab MySQL: count bằng nhau nhưng PK và giá trị sai

### 13.1. Mục tiêu và quy tắc an toàn

**Mục tiêu:** tái tạo 3 sai lệch **missing PK, extra PK, value mismatch** trên **hai schemas trong cùng một MySQL lab instance**, quan sát `COUNT(*)` không phát hiện đủ lỗi, dùng anti-join + `<=>` tìm nguyên nhân, sửa đúng các bản ghi lab và re-verify.

**Điều kiện:**

- MySQL 8.0/8.4 trên một RDS/ECS **lab đã được phê duyệt**, không phải production.
- Người thao tác có quyền tạo **hai schemas riêng do lab sở hữu** và quyền DML, nhưng không cần full admin trên các DB khác.
- Kết nối từ DMS hoặc ECS bastion/VPC với TLS/auth theo policy; không mở DB public để tiện thử.
- Các tên `verify_src_lab` và `verify_dst_lab` **chỉ là schema giả lập**, không phải hai RDS instances thật.
- Không lưu dữ liệu thật; tất cả rows dùng ID/amount/notes giả.
- **Không chạy lại DDL/DML khi resource đã có** trừ khi xác minh đúng schema/lab; mọi cleanup cần xác nhận ownership.

### 13.2. Bước 1 — Tạo hai schemas sạch

~~~sql
-- CHỈ chạy trên MySQL lab instance. Dừng nếu schema đã thuộc người khác.
CREATE DATABASE verify_src_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE DATABASE verify_dst_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE TABLE verify_src_lab.orders (
  order_id BIGINT NOT NULL,
  tenant_id INT NOT NULL,
  amount_minor BIGINT NOT NULL,
  status VARCHAR(16) NOT NULL,
  note VARCHAR(100) NULL,
  updated_at DATETIME(6) NOT NULL,
  PRIMARY KEY (order_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

-- Cùng cấu trúc/indices, chưa có rows.
CREATE TABLE verify_dst_lab.orders LIKE verify_src_lab.orders;
~~~

Nếu một schema đã tồn tại, lệnh `CREATE DATABASE` cố ý báo lỗi thay vì xóa dữ liệu cũ; **không thêm `DROP DATABASE` vào đầu script chỉ để chạy lại**. Việc copy schema bằng `LIKE` không copy rows, triggers hoặc mọi cấu trúc engine-specific khác; trong lab này chỉ cần bảng đơn giản.

### 13.3. Bước 2 — Nạp 6 dòng ở nguồn

~~~sql
INSERT INTO verify_src_lab.orders
 (order_id, tenant_id, amount_minor, status, note, updated_at)
VALUES
 (101,42,1299000,'PAID','Java','2026-11-20 08:30:00.000000'),
 (102,42, 890000,'PAID',NULL,'2026-11-20 09:00:00.000000'),
 (103,42, 490000,'PENDING','Chờ xác nhận','2026-11-20 09:15:00.000000'),
 (104,99, 250000,'PAID','C#','2026-11-21 10:00:00.000000'),
 (105,99, 120000,'REFUNDED',NULL,'2026-11-22 11:00:00.000000'),
 (106,99, 300000,'PAID','Python','2026-11-23 12:00:00.000000');

-- Đối chiếu số lượng ban đầu.
SELECT order_id, tenant_id, amount_minor, status
FROM verify_src_lab.orders ORDER BY order_id;
~~~

`amount_minor` là **đơn vị tiền nhỏ nhất minh họa**, không dùng kiểu float. `note` có hai NULL để kiểm logic so sánh; `updated_at` có precision microsecond theo schema.

### 13.4. Bước 3 — Giả lập migration và cố ý tạo ba lỗi ở đích

~~~sql
-- Giả lập full load (CHỈ trong lab):
INSERT INTO verify_dst_lab.orders
SELECT * FROM verify_src_lab.orders;

-- Lỗi 1: row nguồn 104 bị thiếu ở đích.
DELETE FROM verify_dst_lab.orders WHERE order_id = 104;

-- Lỗi 2: thay bằng row 107 có cùng tenant/status/amount,
-- khiến cả total count và count theo tenant/status VẪN TRÙNG.
INSERT INTO verify_dst_lab.orders
  (order_id, tenant_id, amount_minor, status, note, updated_at)
VALUES
  (107,99,250000,'PAID','C#','2026-11-21 10:00:00.000000');

-- Lỗi 3: row 102 tồn tại cả hai nhưng bị giảm 10 lần số tiền.
UPDATE verify_dst_lab.orders
SET amount_minor = 89000
WHERE order_id = 102;
~~~

**Đây là DML gây sai dữ liệu có chủ đích trong lab.** Tuyệt đối không thực hiện trên database thật đã migrate hoặc nguồn giao dịch. Nếu bạn đang làm việc trong session không chắc kết nối tới đâu, **dừng và xác minh Instance ID/schema trước**.

### 13.5. Bước 4 — Kiểm đếm: hai phía cùng 6 rows

~~~sql
SELECT 'source' AS db_side, COUNT(*) AS n,
       SUM(amount_minor) AS sum_minor
FROM verify_src_lab.orders
UNION ALL
SELECT 'destination' AS db_side, COUNT(*) AS n,
       SUM(amount_minor) AS sum_minor
FROM verify_dst_lab.orders;
~~~

**Kết quả dự kiến từ dữ liệu ví dụ (không phải phép chạy thực tế):**

| Bên | Count | SUM(amount_minor) |
| --- | ---: | ---: |
| Source | 6 | 3.349.000 |
| Destination | 6 | 2.548.000 |

**Điểm cần nhớ:** `COUNT(*)=6` ở cả hai phía nhưng source/dest **không giống nhau**.

### 13.6. Bước 5 — Group counts cũng có thể gây yên tâm giả

~~~sql
SELECT 'source' AS db_side, tenant_id, status, COUNT(*) AS cnt
FROM verify_src_lab.orders
GROUP BY tenant_id, status
UNION ALL
SELECT 'destination' AS db_side, tenant_id, status, COUNT(*) AS cnt
FROM verify_dst_lab.orders
GROUP BY tenant_id, status
ORDER BY tenant_id, status, db_side;
~~~

**Kết quả dự kiến:** cả hai bên có cùng số rows theo từng nhóm `tenant_id/status`: tenant 42 có PAID 2, PENDING 1; tenant 99 có PAID 2, REFUNDED 1. Tại sao? **Order 104 và 107** có cùng tenant/status, nên lệch **PK set** không xuất hiện trong grouped counts. Đây là lý do cần thêm bước khóa và value.

### 13.7. Bước 6 — Tìm missing/extra keys

~~~sql
SELECT s.order_id AS missing_at_target
FROM verify_src_lab.orders s
LEFT JOIN verify_dst_lab.orders d ON d.order_id=s.order_id
WHERE d.order_id IS NULL
ORDER BY s.order_id;

SELECT d.order_id AS extra_at_target
FROM verify_dst_lab.orders d
LEFT JOIN verify_src_lab.orders s ON s.order_id=d.order_id
WHERE s.order_id IS NULL
ORDER BY d.order_id;
~~~

Kết quả dự kiến:

| Kiểu sai | Order ID |
| --- | ---: |
| Missing at destination | **104** |
| Extra at destination | **107** |

### 13.8. Bước 7 — So field values có NULL

~~~sql
SELECT s.order_id,
       s.amount_minor AS source_amount_minor,
       d.amount_minor AS destination_amount_minor,
       s.note AS source_note,
       d.note AS destination_note
FROM verify_src_lab.orders s
JOIN verify_dst_lab.orders d ON s.order_id=d.order_id
WHERE NOT (
  (s.tenant_id <=> d.tenant_id)
  AND (s.amount_minor <=> d.amount_minor)
  AND (s.status <=> d.status)
  AND (CAST(s.note AS BINARY) <=> CAST(d.note AS BINARY))
  AND (s.updated_at <=> d.updated_at)
)
ORDER BY s.order_id;
~~~

Kết quả dự kiến: **một row order_id=102** với `source_amount_minor=890000` và `destination_amount_minor=89000`.

Nếu dùng `s.note <> d.note` khi cả hai là NULL, biểu thức trả UNKNOWN; `<=>` đảm bảo hai NULL là bằng nhau theo so sánh null-safe. Lưu ý `CAST(note AS BINARY)` kiểm bytes khi business policy yêu cầu; trong lab source/dest có cùng charset/collation.

### 13.9. Bước 8 — Sửa chỉ ở destination lab, không áp tự động

**Dừng trước thao tác này để kiểm tra:** các schema đều bắt đầu bằng `verify_*_lab` và Instance ID là lab được ủy quyền. Dưới đây là **script minh họa**; đối với production phải review root cause, fix DTS mapping/CDC/retry, backup và phê duyệt, không copy-paste.

~~~sql
-- Chỉ sửa ba lỗi lab, chỉ ở đích.
START TRANSACTION;

INSERT INTO verify_dst_lab.orders
SELECT * FROM verify_src_lab.orders WHERE order_id = 104;

UPDATE verify_dst_lab.orders d
JOIN verify_src_lab.orders s ON s.order_id = d.order_id
SET d.amount_minor = s.amount_minor
WHERE d.order_id = 102;

DELETE FROM verify_dst_lab.orders WHERE order_id = 107;

COMMIT;
~~~

**Vì sao có transaction?** Các sửa đổi cùng một database instance có thể được commit cùng nhau; điều này không có nghĩa source/target migration thật có distributed transaction. Với production, sửa dữ liệu phải theo **authoritative source + DDL/CDC state** và không được tạo xung đột với replication đang chạy.

### 13.10. Bước 9 — Chạy lại tất cả các phép kiểm

~~~sql
SELECT 'source' AS db_side, COUNT(*) AS n,
       SUM(amount_minor) AS sum_minor
FROM verify_src_lab.orders
UNION ALL
SELECT 'destination' AS db_side, COUNT(*) AS n,
       SUM(amount_minor) AS sum_minor
FROM verify_dst_lab.orders;

-- Hai tập khóa không còn missing/extra:
SELECT s.order_id
FROM verify_src_lab.orders s
WHERE NOT EXISTS (
  SELECT 1 FROM verify_dst_lab.orders d WHERE d.order_id=s.order_id
);

SELECT d.order_id
FROM verify_dst_lab.orders d
WHERE NOT EXISTS (
  SELECT 1 FROM verify_src_lab.orders s WHERE s.order_id=d.order_id
);

-- Giá trị mismatch còn lại:
SELECT s.order_id
FROM verify_src_lab.orders s
JOIN verify_dst_lab.orders d ON d.order_id=s.order_id
WHERE NOT (
    (s.tenant_id <=> d.tenant_id)
    AND (s.amount_minor <=> d.amount_minor)
    AND (s.status <=> d.status)
    AND (CAST(s.note AS BINARY) <=> CAST(d.note AS BINARY))
    AND (s.updated_at <=> d.updated_at)
);
~~~

**Kết quả dự kiến sau repair:** source count 6, target count 6, SUM cả hai bằng **3.349.000**, và **cả ba mismatch queries trả 0 rows**. Ghi số rows đã đối chiếu, scope, timestamp và người thực hiện; không chỉ ghi một ô “PASS”.

### 13.11. Bước 10 — Kiểm lại schema và thử một lỗi nghiệp vụ

~~~sql
SHOW CREATE TABLE verify_src_lab.orders;
SHOW CREATE TABLE verify_dst_lab.orders;

-- Lab rule: amount_minor >= 0 và status thuộc tập được hỗ trợ.
SELECT COUNT(*) AS invalid_business_rows
FROM verify_dst_lab.orders
WHERE amount_minor < 0
   OR status NOT IN ('PENDING','PAID','REFUNDED','CANCELLED');
~~~

**Lưu ý:** kết quả 0 chỉ xác nhận rule đã viết, không kiểm tra mọi ràng buộc thanh toán hay học viên ngoài bảng lab. Nếu thử nghiệm chuyển MySQL → PostgreSQL thật, phải mở rộng schema/constraint/charset/sequence checks tương ứng.

### 13.12. Bước 11 — Cleanup đúng tài nguyên được sở hữu

Chỉ khi đã xác minh ownership và không có ai khác dùng:

~~~sql
-- DDL HỦY DỮ LIỆU, chỉ chạy trên MY SQL LAB đã phê duyệt!
DROP TABLE verify_dst_lab.orders;
DROP TABLE verify_src_lab.orders;

-- KHÔNG tự động DROP DATABASE vì có thể được dùng chung.
-- DBA/chủ lab kiểm tra tiếp trước khi xóa hai schemas.
~~~

Nếu dùng RDS pay-as-you-go riêng cho lab, hãy release instance/snapshot/backup/DTS verification tasks **theo approval và retention policy**; đừng xóa VPC/vSwitch/shared assets. Kiểm tra phí còn lại của instance, DTS validation paused, OSS evidence hoặc log retention.

## 14. Một công cụ khác: DataWorks, CMH và verifier riêng

### 14.1. Khi nào chọn DataWorks Data Comparison?

**DataWorks Data Comparison** hỗ trợ:

- **Metric-based comparison**: count, `MAX/MIN/AVG/SUM` và **custom SQL metrics**, ngưỡng tuyệt đối/phần trăm.
- **Full-text comparison**: source-contained-in-destination hoặc **row-by-row**, mapping fields và matching primary keys.
- So sánh các data sources khác nhau theo hỗ trợ, có điều kiện permissions và network.
- Theo tài liệu cập nhật **21/06/2026**, node cần **Serverless resource group**; để lưu kết quả **full-text comparison** cần **MaxCompute** data source.
- Cho phép quy tắc ignore như **NULL vs 0**, **NULL vs empty**, numeric precision, trailing zero; những rule này phải **được phê duyệt**, không bật chỉ để báo cáo chuyển PASS.

Đây là một lựa chọn khi có lịch DataWorks, data sources/pipeline và nhu cầu đối soát đa bảng/metrics. Nó không tự giải quyết vấn đề **cùng logical snapshot**: vẫn phải chọn scope/checkpoint hoặc freeze thích hợp.

### 14.2. Khi nào dùng Cloud Migration Hub Data Verification?

Theo **Cloud Migration Hub — Data Verification (02/06/2026)**, công cụ:

1. Cài **verification agent** ở máy truy cập được nguồn/đích (khuyến nghị ECS để bảo vệ dữ liệu).
2. Cấu hình data source, verification plan, phương pháp và agent.
3. Chạy verification, nhận kết quả tự động.
4. Xem reports trong CMH Console.

Áp dụng tốt cho yêu cầu kiểm chứng dữ liệu **database và object storage** khi môi trường được CMH hỗ trợ; CMH mô tả kiểm nhẹ/sampling và verification nhanh lúc cutover. Không mặc định CMH chứng minh **100% record-level equality** trừ khi plan/method thật hỗ trợ và được thực thi.

### 14.3. Khi nào cần một verifier riêng?

Một verifier tự xây dùng JDBC/SQL drivers, read-only credentials, chunk ranges và canonical hash là hợp lý khi:

- Cần business rule rất đặc thù (multi-table ledger, tenant isolation, composite keys).
- Có mapping MySQL → PostgreSQL phức tạp, schema transforms hoặc tokenization.
- Cần bảo vệ PII đặc biệt và không đưa dữ liệu raw sang bên thứ ba.
- Cần replay/chunk checkpoint custom, idempotent repair ticket và evidence format.
- DTS verification bị skip object, ví dụ không có PK/unique hoặc link chưa hỗ trợ.

**Verifier không được trở thành nguồn gây outage.** Test với dữ liệu nhỏ, giới hạn concurrency/RPS, query timeout, chỉ đọc, TLS, báo cáo không chứa secrets và có giám sát tải nguồn/đích.

## 15. Troubleshooting, giám sát và kiểm soát chi phí

### 15.1. Bảng xử lý sai lệch phổ biến

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Count source > destination trong migration đang chạy | Incremental lag hoặc full load chưa hoàn tất | Kiểm trạng thái module và checkpoint, không sửa dữ liệu vội |
| Count bằng nhau nhưng business báo thiếu orders | Missing PK bù bằng extra PK hoặc value mismatch | So key sets và field values |
| Count by tenant khớp nhưng status/amount sai | PK khác trong cùng tenant, transform logic | Row-by-row compare và business invariants |
| DTS row-count PASS, sampled fields mismatch | Row count không kiểm nội dung | Dùng full-field verification và drill-down PK |
| Full verify báo mismatch ngay khi CDC lag | Hai phía ở hai mốc khác | Chờ catch-up và reverify cùng logical cut |
| Incremental verify không thấy row chỉ được chỉnh ở đích | DTS incremental source-based | Audit destination writes, full verification/reconciliation |
| DTS skip bảng lớn | Hơn 10.000 rows nhưng không có PK/unique | Thiết kế stable key hoặc verifier riêng |
| Không có incremental verification | Không có PK/unique, link/mode/task không hỗ trợ | Kiểm supported link/migration types và schema |
| Empty destination table không được verify | Giới hạn DTS | Đối soát độc lập sau full load, kiểm tình trạng task |
| Verification không tạo được sau task Completed | Product limitation | Lập lịch trước Completed hoặc dùng phương án khác |
| DTS full verification bị restart | Đã restart/pause module; lifecycle behavior | Xem Task Management, chạy lại off-peak |
| Một bảng dừng sau nhiều mismatches | Vượt 100.000 inconsistent rows | Sửa nguyên nhân migration/filter rồi re-verify |
| Row count trên Console khác SQL count | Metadata `TABLE_ROWS` estimate, snapshot khác | Dùng `COUNT(*)` dưới cùng scope/snapshot |
| Duplicate business key chỉ ở đích | Unique constraint/index không được migrate | Xác minh schema, sửa record, enforce constraint |
| Rows trùng PK nhưng tiền khác | Precision/scale/transform, event ordering | So DECIMAL/integer minor units, review CDC |
| Timestamps lệch 7 giờ | UTC vs local timezone/`TIMESTAMP` semantics | Compare instants theo UTC và fractional precision |
| Text tiếng Việt bị đổi | Charset/collation/Unicode normalization | So bytes và semantic normalization theo policy |
| `NULL` so không ra lỗi | Dùng `=`/`<>` không null-safe | MySQL `<=>`, cross-engine semantics tương ứng |
| JSON khác chuỗi nhưng cùng semantic | Key order/whitespace thay đổi | Canonical JSON theo approved semantics |
| Schema verify báo hidden columns | Column ordinals/trường ẩn ảnh hưởng | So logical schema và investigate báo cáo DTS |
| Field name mapping gây schema mismatch | DTS rename mapping theo column | Xác minh expected mapping, không tắt warning bừa |
| Sau freeze còn writes ở nguồn | Cron/queue/ETL/admin chưa dừng | NO-GO, chặn tất cả writers và capture checkpoint mới |
| DTS lag gần 0 nhưng PK vẫn thiếu | Lag metric không thay data equality, apply lỗi/filter | Manual PK/field verify, kiểm task errors |
| Target có bản ghi thêm ngoài nguồn | Dual writes hoặc thao tác thủ công | Xác định authority, no-go và audit target writes |
| Download repair SQL có DELETE | Công cụ đề nghị dọn row thừa | **Không chạy tự động**, DBA review/approval và backup |
| Audit report trống khi mismatch=0 | DTS không có inconsistent rows để báo | Lưu metadata/pass coverage và checkpoint |
| Incremental report counts thấp hơn events | DTS gộp nhiều DML trên cùng row | Đừng so trực tiếp với tổng binlog operations |
| Verification gây slow SQL/CPU cao | Full scan/chunk đọc nhiều, quá nhiều concurrency | Giảm RPS/MBps, chạy off-peak, chọn index |
| Tốn phí dù task paused | Incremental verification tính phí khi pause | Kiểm tra billing, kết thúc task theo runbook |
| DataWorks comparison thiếu results | Chưa cấu hình MaxCompute result store hoặc resource group | Dùng Serverless group và storage theo docs |
| Cutover hoàn tất nhưng rollback có nguy cơ mất đơn mới | Target đã có destination-only writes | Lập reverse reconciliation/compensation trước khi switch |

### 15.2. Monitoring dashboard tối thiểu

| Nhóm | Metric/alert | Ý nghĩa |
| --- | --- | --- |
| **DTS progress** | Full load %, incremental latency, task state | Data moving còn chạy đúng không |
| **DTS verification** | Status, full/field mismatches, incremental inconsistency | Có bằng chứng đối soát gì? |
| **Coverage** | Tables verified/selected, failed/skipped, sampled % | Báo cáo PASS có bao phủ mục tiêu không |
| **Database source** | CPU, IOPS, active connections, slow SQL, replication retention | Đối soát có ảnh hưởng ứng dụng không |
| **Database destination** | Apply rate, CPU/IOPS, errors, disk headroom | Có thể catch up và nhận traffic không |
| **Business** | Orders/tenant/day, ledger totals, orphan/duplicate count | Tính toàn vẹn nghiệp vụ |
| **Cutover** | Source writes after freeze, target writes after GO | Có split-brain hoặc ghi nhầm không |
| **Security** | Unauthorized login, whitelist changes, DMS/DTS grants | Bảo vệ dữ liệu/report |
| **Cost** | DTS verification, RDS CPU/storage/backup, ECS verifier, logs | Không phát sinh phí quên cleanup |
| **Audit** | Last successful full/checkpoint comparison, approvals, report expiry | Chứng cứ có còn và truy vết được không |

### 15.3. Bảo mật của verification pipeline

- **Read-only DB accounts** cho verifier, chỉ được `SELECT` trên bảng cần kiểm; tài khoản DTS migration có quyền khác theo tính năng.
- **RAM least privilege** cho người xem DTS/DMS/CMH, tách read reports và modify/delete tasks.
- **VPC/private connectivity + TLS**, chỉ whitelist DTS server CIDR chính thức và verifier ECS phù hợp; không mở DB public.
- **KMS/Secrets Manager** cho DB credentials, rotate sau migration nếu policy yêu cầu; không lưu trong YAML hoặc code ví dụ.
- Báo cáo sai lệch có thể lộ **PII, tiền và secret fields**: ưu tiên PK đã mask/hash, counts, reason codes; dữ liệu cần điều tra phải đặt ở kho giới hạn quyền, có retention và audit.
- **DTS download repair SQL** phải qua code review, kiểm nơi thực thi và backup; thực thi nhầm ở nguồn chính có thể gây mất dữ liệu.
- Có **data residency** theo Region/scope của cả data moved, report storage và ECS agent.
- Không vô tình gửi toàn bộ dữ liệu RDS qua một API công khai hoặc lưu canonical rows/DB dumps trong logs.

### 15.4. Ước lượng chi phí

Tổng chi phí không chỉ gồm dịch vụ verification:

\[
C_{\text{total}} \approx
C_{\text{DTS validation}}+
C_{\text{RDS read/IO capacity}}+
C_{\text{compute verifier}}+
C_{\text{network}}+
C_{\text{reports/backup storage}}+
C_{\text{operations}}.
\]

DTS **row-count mode** và **schema check** có thể miễn phí dịch vụ theo pricing docs, nhưng **tăng tải đọc DB, IOPS và duration** vẫn có chi phí tài nguyên. Full-field sampling và incremental verification có phí; incremental **paused** vẫn có thể bị tính phí. Với DataWorks/CMH, chi phí Serverless resource groups, MaxCompute, ECS agent hoặc storage phải kiểm theo tài khoản/Region.

**Không cấp tốc độ verification tối đa khi database đang phục vụ kỳ thi hoặc giao dịch**. Tối ưu tốc độ cần cân bằng **RPO/cutover deadline** với nguy cơ làm gián đoạn source of truth.

## 16. Bài tập tình huống và câu hỏi tự kiểm tra

### 16.1. Case study: di chuyển hệ thống học trực tuyến

Một doanh nghiệp chuyển 200 triệu bản ghi từ MySQL trên ECS sang Alibaba Cloud RDS MySQL, chạy DTS full + incremental. Các bảng chính gồm `students`, `courses`, `enrollments`, `orders` và `payments`. Có 100 tenant, một tenant chiếm 60% dữ liệu. Đội phát triển muốn tối thiểu downtime; RPO mục tiêu gần 0 tại thời điểm cutover, RTO phải được diễn tập. DTS báo full migration 100%, incremental latency dao động 0–2 giây. Full data verification row-count bằng nhau cho tất cả bảng đã được DTS chọn; **bảng `audit_events` 3 triệu rows không có PK đã bị skip**. Một batch job ở đích đã ghi 250 rows vào `orders` mà nguồn chưa có.

**Nhiệm vụ phân tích:**

1. Vì sao **full migration 100% + row count 100%** chưa đủ ký GO?
2. Những bảng nào không được verification bao phủ, xử lý `audit_events` thiếu PK ra sao?
3. Trình bày **scope contract**, checkpoint, schema mapping và business invariants.
4. Phân biệt DTS **full/field sampling/incremental/schema** và loại sai lệch mỗi mode không thấy.
5. Chọn benchmark **Default union** hay **Source only** nếu mục tiêu không cho extra destination rows; giải thích.
6. Lập chiến lược chunk theo tenant/PK khi một tenant nắm 60% rows.
7. Thiết kế hash/field comparison cho tiền, JSON, timestamp và NULL.
8. Phân tích tác động của batch job ghi 250 destination-only rows; tại sao incremental DTS có thể không phát hiện?
9. Vạch ra quy trình freeze toàn bộ writers, đợi CDC tới final checkpoint và so 2 DB tại cùng mốc.
10. Thiết kế báo cáo gồm table counts, missing/extra PK, field mismatches, skipped/failed coverage.
11. Lập tiêu chí GO cho `payments` (0 mismatch) và retention logs khác nếu policy cho phép.
12. Phác thảo rollback sau khi target đã nhận đơn hàng mới: xử lý destination-only commits và external side effects.
13. Thiết lập DTS/CloudMonitor alerts, reconcile jobs và retention của reports mặc định 30 ngày.
14. Dự trù CPU/IOPS/network và chi phí task incremental verification khi paused.
15. Xây quy trình approval của DBA, app owner và release lead.

**Kết luận kỳ vọng:** **NO-GO** khi có **250 destination-only orders** chưa được điều tra và bảng critical nào bị skip/không có verification thay thế. Chỉ ký GO sau khi xác định authority, sửa đúng nguồn, reverify và hoàn tất cutover gate có audit.

### 16.2. Tiêu chí chấm lab/bài tập

| Tiêu chí | Bằng chứng |
| --- | --- |
| Hiểu row count | Nêu được ví dụ count bằng nhau nhưng dữ liệu khác |
| Phạm vi/mốc | Có scope/PK mapping/snapshot/CDC watermark |
| Kiểm số lượng | `COUNT(*)` đúng và so theo tenant/chunk |
| Kiểm PK | Phát hiện chính xác missing/extra |
| Kiểm field | Null-safe và kiểm monetary values |
| Hashing | Encoding canonical, chunking và collision caveat |
| Schema | Types/keys/defaults/collation/constraints |
| Business | Orphan, duplicate, amount/ledger invariants |
| DTS | Full/incremental/schema, limitations và billing |
| Cutover | Freeze writers, final check, GO/NO-GO, rollback |
| Security | Read-only, private network, redacted report |
| Operations | Alerts, performance, cleanup, audit report |

### 16.3. Câu hỏi tự kiểm tra

1. Tại sao `COUNT(*)` bằng nhau không đảm bảo hai bảng giống nhau?
2. Ba dạng mismatch theo khóa và giá trị là gì?
3. `information_schema.TABLE_ROWS` của InnoDB có luôn là count chính xác không?
4. Khi source tiếp tục ghi, so row count cùng phút có đảm bảo cùng snapshot logic không?
5. Với MySQL, làm thế nào so hai giá trị có NULL?
6. Tại sao `NOT IN` có NULL trong subquery dễ gây kết quả không mong muốn?
7. Một PK ở đích chỉ có ở nguồn là missing hay extra?
8. Nếu PK bị đổi khi chuyển engine, phải dùng key nào để ghép?
9. Row sampling 10% có chứng minh 90% còn lại không sai không?
10. DTS Full Data Verification có những chế độ kiểm nào?
11. DTS Incremental Data Verification có phát hiện row chỉ bị sửa ở destination không?
12. Bảng 20.000 rows không PK/unique có được DTS full verify không?
13. Vì sao cần số `tables verified` và `tables skipped` trong biên bản?
14. DTS Incremental Verification có thể tạo standalone từ Data Verification list không?
15. Vì sao phải chú ý CloudMonitor subscription khi bật DTS alerts?
16. Incremental verification paused còn phí không?
17. `Number of Records Completed` trong Check Details khác `Total Number of Records` ước lượng thế nào?
18. Vì sao một checksum theo `CONCAT_WS('|',...)` có thể sai?
19. `SUM(amount)` bằng nhau có chứng minh mọi order không bị thay đổi không?
20. RDS source và target ở hai instances có thể dùng `JOIN source_table,target_table` trực tiếp không?
21. Vì sao snapshot isolation trong từng DB chưa tự tạo distributed snapshot?
22. Vì sao DTS progress 100% không thay thế business integrity checks?
23. Nếu rollback sau cutover khi target đã nhận writes, chỉ đổi DNS về source có an toàn không?
24. DataWorks Data Comparison có thể so row count và full field; cần những tài nguyên/giới hạn nào?
25. Báo cáo DTS inconsistencies được giữ mặc định bao lâu theo tài liệu 2026?
26. Tại sao SQL repair do DTS sinh ra cần review đặc biệt với `DELETE`?
27. Chính sách nào nên áp dụng cho dữ liệu payment so với telemetry?
28. Những signals nào chứng minh source thật sự được freeze trước cutover?
29. Tại sao dùng `CHECKSUM TABLE` không phải bằng chứng logic cross-engine?
30. Nếu DTS báo mismatch khi replication lag 2 giây, nên điều tra theo thứ tự gì?

**Định hướng đáp án:** (1) thiếu/thừa bù trừ hoặc value khác; (2) missing, extra, field mismatch; (3) không, có thể estimate; (4) không; (5) `<=>`; (6) 3-valued logic của NULL; (7) missing tại đích; (8) stable business/mapping key; (9) không; (10) count hoặc full fields sampled; (11) không; (12) thường skip nếu hơn 10.000 và thiếu key; (13) coverage; (14) không; (15) rule chưa chắc gửi notification nếu chưa subscribe; (16) có; (17) estimate vs actual verified; (18) bỏ NULL/ambiguous delimiters; (19) không; (20) không nếu không có federation/linked mechanism; (21) mỗi snapshot chỉ ở một DB; (22) migration status khác data correctness; (23) không, target-only transactions; (24) Serverless resource group/MaxCompute lưu full compare report; (25) 30 ngày; (26) có thể xóa dữ liệu thật; (27) payment 0 critical mismatch, telemetry tolerance phải duyệt; (28) stop/drain writers, kiểm audit/CDC checkpoint; (29) engine-dependent; (30) xác minh scope/time, chờ catch-up/reverify, drill-down PK/field.

## 17. Tổng kết và nguồn tài liệu chính thức

### 17.1. Kết luận

**Đối soát dữ liệu không phải chỉ hỏi “có đủ bao nhiêu rows” mà phải chứng minh nguồn và đích tương đương ở cùng mốc và đúng quy tắc nghiệp vụ.** Cách làm có thể kiểm chứng:

1. Xác định **source of truth, scope, mapping, logical cut**.
2. Kiểm count theo bảng/tenant/chunk để sàng lọc.
3. So PK missing/extra và row values với NULL-safe/canonical rules.
4. Kiểm schema, constraints, FK, ledger/business invariants.
5. Kết hợp DTS Full/Incremental/Schema Verification hoặc công cụ phù hợp, theo dõi **skipped** và chi phí.
6. Freeze source writes, đợi apply checkpoint, chạy final reconciliation và ký gate.
7. Khi cutover, giữ audit/rollback plan và theo dõi destination-only writes.
8. Chỉ kết thúc task/xóa nguồn sau **reconciliation + approval + observation window**.

**Một báo cáo `PASS` không có snapshot/checkpoint, scope hay tỷ lệ coverage không đủ làm chứng cứ nghiệm thu.** Sai lệch có thể tạm thời do CDC lag hoặc thực sự do mất dữ liệu, mapping lỗi hay dual-write; phân biệt bằng **so cùng logical cut và phân tích record-level**.

### 17.2. Tài liệu Alibaba Cloud DTS

- [DTS — Configure data verification (12/10/2026)](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification)
- [DTS — View data verification details (17/09/2026)](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details)
- [DTS — What is data verification?](https://www.alibabacloud.com/help/en/dts/user-guide/what-is-data-verification)
- [DTS — Data verification billing methods](https://www.alibabacloud.com/help/en/dts/user-guide/billing-method-of-data-verification)
- [DTS — Data verification issues and common causes](https://www.alibabacloud.com/help/en/dts/support/data-validation-problem-set)
- [DTS — Data verification error codes](https://www.alibabacloud.com/help/en/dts/support/common-errors-and-troubleshooting/)
- [DTS — Data migration guide and process](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task)
- [DTS — Workload switchover procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1)
- [DTS — Switch workloads to the destination database](https://www.alibabacloud.com/help/en/dts/use-cases/switch-workloads-to-the-destination-database)
- [DTS — Incremental migration latency monitoring](https://www.alibabacloud.com/help/en/dts/user-guide/view-the-connection-status-and-performance-of-incremental-data-migration)
- [DTS — FAQ, schema/full/incremental task interplay](https://www.alibabacloud.com/help/en/dts/faq)

### 17.3. DataWorks, Cloud Migration Hub và database references

- [DataWorks — Data Comparison node (21/06/2026)](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-comparison)
- [DataWorks — How to configure Data Comparison node](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-comparison-new-node)
- [Cloud Migration Hub — Data Verification (02/06/2026)](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/data-verification)
- [MySQL — InnoDB consistent nonlocking reads](https://dev.mysql.com/doc/refman/8.4/en/innodb-consistent-read.html)
- [MySQL — Comparison operators and NULL-safe equality](https://dev.mysql.com/doc/refman/8.4/en/comparison-operators.html)
- [MySQL — TABLE_ROWS in Information Schema](https://dev.mysql.com/doc/refman/8.4/en/information-schema-tables-table.html)
- [PostgreSQL — IS DISTINCT FROM/NULL comparison semantics](https://www.postgresql.org/docs/current/functions-comparison.html)
