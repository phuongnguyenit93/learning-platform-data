# Bảo vệ dữ liệu trước lỗi xóa, ghi đè và thay đổi logic

## 1. Bối cảnh và mục tiêu học tập

Trong **DATA_ENGINEERING**, kỹ sư thiết kế kho dữ liệu và lakehouse, xây dựng luồng batch/streaming, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và vận hành với Spark, dbt cùng công cụ DataOps. Một sự cố không nhất thiết làm job thất bại: **job có thể kết thúc thành công nhưng xóa nhầm dữ liệu, ghi đè quá phạm vi hoặc thay đổi ý nghĩa chỉ số**.

Ba ví dụ thường gặp:

1. Một lệnh **DELETE** thiếu điều kiện hoặc điều kiện chọn sai key loại cả dữ liệu hợp lệ.
2. Một tác vụ Spark dùng **mode overwrite** nhằm làm mới một ngày nhưng vô tình thay thế dữ liệu lịch sử của cả bảng.
3. Một model dbt đổi điều kiện lọc từ **status = completed** sang **status IN (completed, pending)**; SQL vẫn chạy và NOT NULL vẫn đạt, nhưng doanh thu bị tăng giả.

Sau bài này, người học có thể:

- Phân biệt lỗi xóa, ghi đè, MERGE, backfill và semantic regression.
- Xây các guardrail theo **scope, quyền, số lượng bản ghi, partition, data contract và ý nghĩa nghiệp vụ**.
- Vận hành chu trình **preflight → staging → validation → publish → post-check**.
- Chọn snapshot/time travel, backup và restore phù hợp; hiểu giới hạn của từng cơ chế.
- Phát hiện bất thường qua row count, key uniqueness, business metric, lineage và downstream consumer.
- Viết runbook xử lý sự cố và phục hồi **không làm mất những thay đổi hợp lệ xảy ra sau lỗi**.

**Nguyên tắc:** Một kết quả **SUCCESS** của scheduler, Spark hay dbt chỉ xác nhận một phần quá trình kỹ thuật. Độ tin cậy dữ liệu đòi hỏi chứng minh **đúng đầu vào, đúng phạm vi ghi, đúng kết quả và có đường phục hồi**.

> Mọi tên dataset, giá trị, ngày, ngưỡng và cấu hình trong bài là **giả định để học tập**. Transaction, snapshot, VACUUM, MERGE, partition overwrite và restore khác nhau theo warehouse, Delta/Iceberg, Spark connector và phiên bản nền tảng. Không sử dụng lệnh phá hủy trên production khi chưa xác minh tính năng và chính sách thật.

## 2. Phân loại sự cố và hậu quả

| Nhóm lỗi | Nguyên nhân điển hình | Hậu quả | Dấu hiệu quan sát |
|---|---|---|---|
| **Accidental DELETE** | WHERE sai, TRUNCATE/DROP, retention job sai, cascade quá rộng | Mất bản ghi hoặc bảng | Deleted row count, số partition, snapshot diff |
| **Accidental OVERWRITE** | Writer ghi toàn path/bảng thay vì partition | Dữ liệu ngày cũ biến mất hoặc schema bị thay | Version diff, manifest partition, row count |
| **Unsafe MERGE** | Source trùng key, sai join condition, event cũ ghi đè event mới | Duplicate, sai trạng thái, mất record | Key uniqueness, version ordering, change log |
| **Semantic regression** | Đổi filter, JOIN, grain, timezone, currency, business rule | Metric sai dù job xanh | Golden fixture, semantic contract, aggregate diff |
| **Bad backfill/replay** | Dùng nguồn cũ, watermark sai, retry không idempotent | Đếm đôi, xóa nhầm hoặc hồi sinh dữ liệu | Run metadata, source version, lineage |
| **Bad restore** | Restore toàn bảng từ backup cũ không replay valid changes | Mất cập nhật mới, tái xuất hiện dữ liệu phải loại bỏ | Recovery audit, reconciliation, privacy guard |

### 2.1. Xóa không chỉ đến từ DELETE

**TRUNCATE**, **DROP**, một job dọn thư mục object storage, lifecycle expiration hoặc điều kiện **WHEN NOT MATCHED BY SOURCE THEN DELETE** trong MERGE cũng có thể xóa dữ liệu. Trong batch incremental, nguồn chỉ chứa **những record thay đổi**, nên các record không xuất hiện trong batch **không có nghĩa đã bị xóa**.

### 2.2. Ghi đè có thể thành công về kỹ thuật

~~~python
# VI DU NGUY HIEM: khong chay len production.
new_day_df.write.mode("overwrite").save("/lake/gold/fct_sales_daily")
~~~

Đường dẫn này có thể bị thay thế theo semantics datasource, **không được bảo đảm chỉ overwrite ngày đang xử lý**. Cần kiểm tra table format, writer option và phạm vi thực của API. Cú pháp đúng không đảm bảo đối tượng ghi đúng.

### 2.3. Thay đổi logic có thể vô hình với test kỹ thuật

~~~sql
-- Dinh nghia metric dang duoc cam ket:
WHERE status = 'completed'

-- Sai neu owner chua phe duyet doi nghia:
WHERE status IN ('completed', 'pending')
~~~

Không có gì buộc truy vấn thứ hai phải thất bại khi compile. Nếu chỉ kiểm tra **NOT NULL**, **UNIQUE** và exit code, biến động doanh thu có thể lọt tới dashboard.

## 3. Kiến trúc phòng vệ nhiều lớp

~~~mermaid
flowchart TD
    A["Commit hoặc yêu cầu backfill"] --> B["CI: contract, fixture, quality"]
    B --> C["Preflight: đúng asset, scope, version"]
    C --> D["Stage kết quả riêng theo run_id"]
    D --> E["Diff: key, count, partition, metric"]
    E --> F{"Đạt guardrail và approval?"}
    F -- "Không" --> X["Dừng và lưu bằng chứng"]
    F -- "Có" --> G["Publish/commit có kiểm soát"]
    G --> H["Post-check và consumer probes"]
    H --> I{"Bất thường?"}
    I -- "Có" --> R["Ngừng writer và phục hồi"]
    I -- "Không" --> J["Giám sát, hết hạn staging theo policy"]
~~~

Một pipeline production nên có tối thiểu:

| Lớp | Kiểm soát | Bằng chứng |
|---|---|---|
| **Identity & least privilege** | Chỉ job được cấp quyền ghi đúng schema, table/prefix | IAM/GRANT và test DENY |
| **Scope guard** | Chỉ đúng ngày, partition hoặc tập key | Target list, predicate, scope diff |
| **Change-impact guard** | Giới hạn biến động quá lớn, có đường phê duyệt ngoại lệ | Affected count, metric delta, approver |
| **Schema/semantic contract** | Kiểu dữ liệu, grain, logic và chỉ số không đổi tùy tiện | Contract version, fixture, quality tests |
| **Publish boundary** | Consumer không đọc dữ liệu nửa vời nếu engine hỗ trợ | Transaction/commit ID, versioned view |
| **Recovery** | Có snapshot/backup và phương án rollback đã thử | Restore drill, retention, recovery point |
| **Audit/observability** | Biết ai ghi, đã ghi gì, downstream có lỗi không | Run manifest, lineage, alerts |

**Lưu ý về atomicity:** Một giao dịch trong warehouse hoặc một commit của Delta/Iceberg có thể atomic **ở phạm vi bảng/transaction được hỗ trợ**. Nếu DAG ghi ba bảng, một topic và gọi API khác nhau, không tự có transaction nguyên tử xuyên tất cả. Cần thiết kế **publish theo release version**, quy trình bù hoặc phục hồi từng đích.

## 4. Xác định blast radius trước ghi

**Blast radius** là lượng tài sản dữ liệu/người dùng bị ảnh hưởng nếu một thay đổi sai. Đo theo:

- **Asset:** bảng, view, topic, file prefix, materialized view, data product.
- **Dữ liệu:** số partition, ngày, row, business key, tenant, số năm lịch sử.
- **Thời gian:** range event time, batch time và watermark được backfill.
- **Downstream:** dashboard, API, dbt model, Spark job, feature, export đối tác.
- **Recovery:** số version còn truy cập được, backup, RTO/RPO, phụ thuộc writer khác.

Ví dụ thay **một partition ngày 15/12** khác với **full refresh năm năm lịch sử**. Cùng lỗi logic, phạm vi càng rộng thì thiệt hại càng lớn.

### 4.1. Hợp đồng thay đổi có thể kiểm toán

~~~yaml
change_id: chg-example-2026-12-15
environment: prod
asset: prod.gold.fct_sales_daily
operation: replace_partition
target_partitions: ["2026-12-15"]
owner: team-data-commerce
purpose: update_after_valid_order_events
limits:
  max_touched_partitions: 1
  expected_current_rows: 1
  expected_new_rows: 1
checks:
  - no_changes_outside_target
  - unique_business_date
  - metric_reconciliation
  - downstream_impact_review
recovery:
  prior_version: obtain_and_verify_at_preflight
approval_required: true
~~~

Đây là **schema YAML minh họa**, không phải cơ chế tự động thực thi. Một field **max_touched_partitions: 1** chỉ an toàn nếu runner/engine **thực sự kiểm tra và chặn** khi ngoài phạm vi; không nên chỉ ghi tài liệu rồi giả định đã được bảo vệ.

### 4.2. Lineage và consumer

Trước DROP, rename, overwrite schema hoặc thay nghĩa một chỉ số, cần truy ra downstream bằng catalog, dbt manifest, Spark job lineage, lịch DAG và consumer registry. **Không nhìn thấy downstream** có thể nghĩa là **thiếu metadata**, không có nghĩa là chắc chắn không ai phụ thuộc.

## 5. Ví dụ xuyên suốt: đơn hàng và doanh thu

**Giả định:** **prod.silver.orders** có grain **một dòng cho mỗi order_id**, lưu trạng thái hiện hành. **prod.gold.fct_sales_daily** do dbt tạo, grain **một dòng cho mỗi ngày đặt hàng tại Asia/Ho_Chi_Minh**. **gross_sales_vnd** cộng tiền của đơn **completed**, không cộng pending, refunded, cancelled. Tất cả đơn trong bảng này thuộc cùng **ngày nghiệp vụ 2026-12-15**.

| order_id | Trạng thái ban đầu | total_amount_vnd | Tính vào doanh thu? |
|---|---|---:|---|
| O101 | completed | 120.000 | Có |
| O102 | completed | 80.000 | Có |
| O103 | pending | 50.000 | Không |
| O104 | completed | 300.000 | Có |

Trước thay đổi: **4 order_id**, **3 completed**, **gross_sales_vnd = 500.000 VND**.

Đến một lô sự kiện mới, hợp lệ:

1. **O101** đổi trạng thái sang **refunded**, số tiền gốc 120.000 VND không đổi.
2. **O105** mới, trạng thái **completed**, số tiền 40.000 VND.

Sau xử lý đúng: **5 order_id**, **3 completed** là O102/O104/O105, và **gross_sales_vnd = 80.000 + 300.000 + 40.000 = 420.000 VND**.

Chênh lệch là **−80.000 VND**, tương đương **−16%** so với 500.000 VND. Đó là **biến động đúng theo dữ kiện**. Nếu policy yêu cầu review mọi lần giảm trên 10%, chủ sở hữu phải **xác nhận lý do nghiệp vụ**, không tự ý sửa dữ liệu thành 500.000 để làm cảnh báo biến mất.

Ba sự cố có thể gây sai:

| Sự cố | Kết quả | Cách nhận ra |
|---|---|---|
| Xóa nhầm dữ liệu trước ngày 15/12 | Lịch sử thiếu | Diff partition ngoài target |
| Overwrite toàn bảng bằng kết quả của ngày 15/12 | Các ngày còn lại biến mất | Row/partition manifest trước sau |
| Đổi WHERE thành completed hoặc pending | Doanh thu ngày mục tiêu thành **470.000 VND** vì cộng O103 = 50.000 | Semantic golden fixture |

**470.000 VND** là tổng sau hai sự kiện nhưng dùng logic sai: **420.000 + 50.000**. Schema và uniqueness vẫn có thể hợp lệ, nên phải kiểm tra **định nghĩa** chứ không chỉ hình dạng dữ liệu.

## 6. Bảo vệ DELETE bằng preflight và điều kiện bất biến

### 6.1. Preview tập bản ghi đích

Nếu cần xóa một dòng synthetic trong **schema thử nghiệm**, kiểm tra trước bằng đúng predicate:

~~~sql
-- CHI PHUC VU KIEM TRA PREDICATE, CHUA THUC THI DELETE.
SELECT
    COUNT(*) AS candidate_rows,
    COUNT(DISTINCT order_id) AS candidate_orders,
    MIN(order_date) AS min_date,
    MAX(order_date) AS max_date
FROM test.silver.orders
WHERE order_id = 'O_TEST_001'
  AND source_system = 'synthetic_ci';

SELECT order_id, order_date, source_system
FROM test.silver.orders
WHERE order_id = 'O_TEST_001'
  AND source_system = 'synthetic_ci';
~~~

Nếu kỳ vọng **1 dòng** mà truy vấn cho **0 hoặc 100**, dừng điều tra. Trong một pipeline idempotent, 0 có thể là kết quả hợp lệ của lần chạy lại, nhưng phải được quy định bằng contract và audit từ trước.

### 6.2. Preview có thể lỗi thời

Khoảng cách giữa **SELECT preview** và **DELETE thật** có thể xảy ra **time-of-check/time-of-use (TOCTOU)**: một writer khác cập nhật dữ liệu. Tùy engine, có thể:

- Dùng **transaction và isolation** thích hợp, hoặc optimistic concurrency với expected version.
- Lưu tập khóa ứng viên tại **snapshot được xác nhận**, so với version trước commit.
- Tạm dừng writer cạnh tranh nếu engine không hỗ trợ consistency cần thiết.
- Ghi **affected row count thật** sau commit rồi so kế hoạch.

Không mặc định một transaction warehouse đồng thời bao phủ cả file object storage, Kafka, API và dashboard cache.

### 6.3. Không mở rộng quyền chỉ để hoàn thành xóa

Thao tác DELETE/TRUNCATE/DROP production phải được cấp cho danh tính đúng trách nhiệm. Không cho tài khoản ingest có khả năng DROP mọi bảng. Không xây SQL động bằng cách ghép identifier tùy ý chưa whitelist, và không bỏ WHERE hoặc nới predicate khi gặp lỗi query. Nếu cần thực hiện xóa thật theo chính sách retention/privacy, quy trình phê duyệt và audit có thể khác với xóa thử nghiệm.

## 7. Bảo vệ thao tác OVERWRITE

| Cách ghi | Dùng để | Nguy cơ |
|---|---|---|
| **Append** | Thêm bản ghi mới | Lặp khi retry hoặc backfill |
| **Full overwrite** | Thay toàn bộ bảng/path | Mất lịch sử không nằm trong batch |
| **Partition overwrite** | Thay tập partition xác định | Predicate/partition sai |
| **MERGE/upsert** | Cập nhật hoặc chèn theo key | Trùng key, sai match, nguồn không đầy đủ |
| **CTAS/replace table** | Xây mới hoặc thay cấu trúc bảng | Mất dữ liệu/quyền/metadata tùy engine |
| **dbt full-refresh** | Tính lại toàn model | Phạm vi lớn, chi phí cao, semantic drift |

### 7.1. Ví dụ giới hạn partition trong Delta Lake

Đoạn sau **chỉ mang tính minh họa cho Delta Lake có hỗ trợ replaceWhere**. Nó không phải cú pháp portable sang Iceberg hay mọi Spark datasource:

~~~python
from pyspark.sql import functions as F

target_day = "2026-12-15"

# new_day_df phai duoc tinh va kiem chung trong staging.
out_of_scope = new_day_df.filter(
    F.col("order_date") != F.lit(target_day).cast("date")
)
null_dates = new_day_df.filter(F.col("order_date").isNull())
assert out_of_scope.count() == 0
assert null_dates.count() == 0

(
    new_day_df.write
    .format("delta")
    .mode("overwrite")
    .option("replaceWhere", "order_date = '2026-12-15'")
    .save("/example-lake/gold/fct_sales_daily")
)
~~~

**Phải xác nhận trước khi triển khai:**

- Path là ví dụ, không chỉ tới production thật. Kiểm tra table location, format và cấu hình replaceWhere theo phiên bản engine.
- Tùy phiên bản/cấu hình Delta, phạm vi predicate, constraint checking và hành vi với dòng ngoài predicate khác nhau; **không tắt constraint checking chỉ để job chạy**.
- DataFrame có thể thay đổi giữa lần đếm và ghi nếu nguồn không được cố định theo version; dùng input snapshot/staging nhất quán.
- Một commit đúng partition chưa đảm bảo các view/BI cache, derived table, bảng khác được cập nhật đồng bộ.

### 7.2. Stage rồi publish

Một đường an toàn hơn:

1. Ghi kết quả mới vào **staging table/path** theo **run_id**.
2. Kiểm tra schema, grain, row/key count, aggregate, partition và downstream contract.
3. Ghi nhận phiên bản dữ liệu hiện hành và điểm phục hồi phù hợp.
4. Publish bằng **transaction, commit, view/pointer swap hoặc cơ chế được engine hỗ trợ**.
5. Chạy post-check, theo dõi consumer rồi dọn staging sau khi hết hạn cần giữ.

Nếu publish nhiều bảng, hãy dùng **release version thống nhất** khi có thể. Commit nguyên tử từng bảng không nhất thiết tạo một snapshot nhất quán cho cả data product nhiều bảng.

## 8. MERGE, incremental, event time và replay

Trong CDC/streaming, mỗi event có thể mang **order_id, source_version, event_time, ingested_at, status, amount**. Để MERGE đúng:

1. Kiểm tra order_id, version và payload hợp lệ.
2. Phân biệt **duplicate giống hệt** với **cùng key/version nhưng payload xung đột**.
3. Xếp bản mới theo thứ tự **được nguồn bảo đảm** (transaction sequence/version); chỉ dùng ingested_at như tie-breaker khi contract cho phép.
4. Không để event cũ cập nhật ngược trạng thái mới.
5. Test retry, replay/backfill, delete/tombstone và event đến muộn.

Ví dụ phát hiện nhiều bản cùng key/version:

~~~sql
SELECT
    order_id,
    source_version,
    COUNT(*) AS copies
FROM stage.order_events
GROUP BY order_id, source_version
HAVING COUNT(*) > 1;
~~~

Truy vấn chỉ báo trùng **key/version**, chưa cho biết payload có xung đột hay chỉ giao lại; phải bổ sung phép so payload đã chuẩn hóa.

### 8.1. Pseudo-SQL bảo vệ version khi MERGE

~~~sql
-- PSEUDO-SQL: dieu chinh theo engine, schema va concurrency policy.
MERGE INTO prod.silver.orders AS target
USING stage.latest_valid_order_events AS source
  ON target.order_id = source.order_id
WHEN MATCHED
 AND source.source_version > target.source_version
THEN UPDATE SET
    status = source.status,
    total_amount_vnd = source.total_amount_vnd,
    source_version = source.source_version
WHEN NOT MATCHED
THEN INSERT (
    order_id, status, total_amount_vnd, source_version
) VALUES (
    source.order_id, source.status,
    source.total_amount_vnd, source.source_version
);
~~~

**Nguồn stage phải có một dòng cho mỗi order_id** và bảo đảm version hợp lệ. Ví dụ giản lược cột để nêu guard, không phải bảng production hoàn chỉnh. **Không dùng WHEN NOT MATCHED BY SOURCE THEN DELETE trên một batch incremental** vì nguồn không đại diện mọi order còn hoạt động.

**Idempotency:** chạy lại cùng event không được làm tăng số order hoặc doanh thu; các side effect qua API/topic phải có chiến lược dedup riêng, không giả định checkpoint bảo đảm đúng một lần xuyên mọi hệ.

### 8.2. Replay và khôi phục trạng thái

Khi stream khởi động từ checkpoint cũ hoặc Spark backfill bronze, dữ liệu lịch sử có thể được đưa vào silver lần nữa. Sử dụng version guard, dedup, checkpoint đã quản trị và **deletion/correction ledger** nếu có yêu cầu xóa/sửa hợp lệ. Không để replay hồi sinh record đã được xử lý theo chính sách.

## 9. Kiểm thử thay đổi logic bằng contract và fixture

| Thay đổi | Lỗi khó thấy | Cách bắt |
|---|---|---|
| **Filter** | Tính thêm pending vào completed | Golden expected aggregate |
| **JOIN** | JOIN 1-n làm nhân dòng hoặc INNER làm rơi orphan | Key cardinality, reconciliation |
| **Grain** | Một dòng/order biến thành dòng/order_item | Unique grain, contract review |
| **Timezone** | Ngày UTC thay ngày Asia/Ho_Chi_Minh | Boundary fixture cuối ngày/tháng |
| **Currency/unit** | Chuyển cents sang VND sai hệ số | Kiểm tra đơn vị, decimal precision |
| **Null handling** | null biến 0 khiến ý nghĩa thay đổi | Tri-state fixture và business rule |
| **Watermark** | Window quá ngắn bỏ late events | Replay/backfill tests |
| **Aggregation** | Đếm event thay vì unique order | COUNT DISTINCT, dedup assertion |

### 9.1. Data contract chứa cả nghĩa

~~~yaml
data_product: commerce_daily_sales
grain: one_row_per_business_date
business_timezone: Asia/Ho_Chi_Minh
columns:
  - name: order_date
    type: date
    unique: true
    nullable: false
  - name: completed_order_count
    type: bigint
    meaning: unique_orders_with_current_status_completed
  - name: gross_sales_vnd
    type: decimal
    unit: VND
    meaning: sum_amount_of_current_completed_orders
    included_statuses: [completed]
    excluded_statuses: [pending, refunded, cancelled]
change_control:
  semantic_change_requires_owner_approval: true
  regression_fixture_required: true
~~~

Đây là mô hình contract **tự định nghĩa**, không phải cấu hình mà dbt tự động thực thi. Cần chuyển thành test có chạy thật.

### 9.2. dbt và Spark phải kiểm tra hơn schema

- **dbt:** dùng seed/fixture, build ở schema test, kiểm tra not_null, unique, relationships, nhưng thêm **semantic assertion** về doanh thu 420.000 VND và excluded statuses; xem ảnh hưởng của full-refresh, incremental, unique_key và upstream lineage.
- **Spark:** kiểm tra partition, MERGE, duplicate, late arrival, data quality/quarantine và số liệu tổng hợp; tránh collect() toàn dataset để debug trên production.
- **Release:** chạy **shadow model** ở bảng riêng với cùng input snapshot; so before/after theo key, aggregate và ngày, không chép kết quả shadow đè bảng thật.

Nếu business owner **chủ động đổi công thức**, cần version hóa định nghĩa, đánh giá tính tương thích và kế hoạch backfill/downstream; không tiếp tục coi công thức cũ là test đúng cho version mới mà không có change record.

## 10. Data diff và reconciliation trước/sau ghi

### 10.1. So sánh nhiều lớp

| Cấp | Kiểm tra | Vì sao cần |
|---|---|---|
| **Hệ thống** | Run ID, commit ID, transaction status, lỗi retry | Chứng minh thao tác kỹ thuật được thực hiện |
| **Phạm vi** | Tập partition, min/max date, key range bị chạm | Tìm ghi đè ngoài ý định |
| **Schema** | Tên cột, kiểu, nullability, version | Tìm breaking change |
| **Quality** | Unique, not_null, valid status, orphan, quarantine | Chặn dữ liệu sai |
| **Business metric** | Tổng giá trị, completed count, tỷ lệ refund | Chặn sai lệch logic |
| **Key-level change** | INSERT/UPDATE/DELETE thực theo key | Phát hiện hoán đổi giá trị khi row count bằng nhau |
| **Downstream** | Số liệu dashboard, API query, freshness, SLO | Đảm bảo người tiêu thụ không bị phá |

**Row count bằng nhau không đồng nghĩa dữ liệu đúng.** Một job ghi 100 hàng sai thay 100 hàng cũ vẫn trả row count giống nhau. Ngược lại, row count thay đổi hợp lệ khi có đơn mới và cập nhật. Cần kết hợp **key diff, aggregate, contract và sự kiện nguồn**.

### 10.2. SQL tổng hợp hai phiên bản

Giả định có bảng staging **stage.orders_before** và **stage.orders_after**, được trích ở những mốc input đã xác nhận. SQL minh họa:

~~~sql
SELECT
    'before' AS release,
    COUNT(*) AS order_rows,
    COUNT(DISTINCT order_id) AS unique_orders,
    SUM(
        CASE WHEN status = 'completed' THEN 1 ELSE 0 END
    ) AS completed_orders,
    SUM(
        CASE WHEN status = 'completed'
             THEN total_amount_vnd ELSE 0 END
    ) AS gross_sales_vnd
FROM stage.orders_before

UNION ALL

SELECT
    'after' AS release,
    COUNT(*) AS order_rows,
    COUNT(DISTINCT order_id) AS unique_orders,
    SUM(
        CASE WHEN status = 'completed' THEN 1 ELSE 0 END
    ) AS completed_orders,
    SUM(
        CASE WHEN status = 'completed'
             THEN total_amount_vnd ELSE 0 END
    ) AS gross_sales_vnd
FROM stage.orders_after;
~~~

Kết quả kỳ vọng từ ví dụ mục 5:

| release | order_rows | unique_orders | completed_orders | gross_sales_vnd |
|---|---:|---:|---:|---:|
| before | 4 | 4 | 3 | 500.000 |
| after | 5 | 5 | 3 | 420.000 |

**Điều kiện đối chiếu:** Hai bảng phải dùng cùng phạm vi ngày, cùng định nghĩa metric và nguồn sự kiện đã được biết. Nếu một snapshot còn thiếu event do ingestion lag, chênh lệch có thể do thời điểm chụp chứ không chỉ do thay đổi code.

### 10.3. Kiểm tra các partition không thuộc phạm vi

Một lần thay partition **2026-12-15** chỉ hợp lệ khi những partition khác **không thay đổi ngoài kế hoạch**. Một phương pháp:

1. Trước commit, tạo **manifest** theo ngày gồm số dòng, số key duy nhất, doanh thu và phiên bản.
2. Chạy thao tác trên bảng staging hoặc snapshot ổn định.
3. Tạo manifest sau commit rồi so các ngày **không nằm trong tập target**.
4. Nếu có ngày khác bị thay đổi, **dừng rollout, điều tra hoặc rollback**.

Hash/checksum có thể hỗ trợ so sánh, nhưng cần thống nhất serialization, thứ tự cột, null, decimal precision và timezone. Một checksum tổng đơn giản có thể trùng nhau dù các giá trị khác nhau; đối với asset quan trọng, hãy dùng **key-level diff kết hợp metrics**.

### 10.4. Đọc kết quả của metric guard

Với data product doanh thu giả định:

~~~text
target_date                  2026-12-15
before_gross_sales_vnd       500000
after_gross_sales_vnd        420000
absolute_delta_vnd          -80000
relative_delta              -0.16
threshold_for_review         0.10
business_reason              O101 refunded; O105 added
gate                         REVIEW_REQUIRED
~~~

**REVIEW_REQUIRED** không phải **FAIL_DATA_INCORRECT**. Nếu owner chứng minh hai thay đổi nguồn là hợp lệ và mọi phép kiểm khác đạt, hệ thống có thể publish theo phê duyệt đã lưu; nếu không giải thích được thì giữ ở staging.

## 11. Snapshot, time travel, backup và khả năng phục hồi

Không thể bảo vệ dữ liệu chỉ bằng một nút “re-run”. Cần hiểu các loại bản phục hồi:

| Cơ chế | Hỗ trợ | Không tự đảm bảo |
|---|---|---|
| **Delta/Iceberg snapshot** | Phiên bản bảng để so before/after hoặc đọc lại theo format | File tồn tại vô hạn hoặc có backup độc lập |
| **Time travel** | Truy vấn dữ liệu ở mốc trước khi sửa | Tồn tại sau VACUUM/snapshot expiration hoặc mất storage |
| **Object versioning** | Giữ một số phiên bản file theo chính sách storage | Cả bảng ACID được phục hồi nhất quán từ các object rời |
| **Backup / PITR** | Phục hồi theo mốc thời gian và RPO/RTO thiết kế | Dữ liệu đã xóa hợp lệ không bị hồi sinh |
| **Replica** | Tăng sẵn sàng hoặc phân phối | Replica không bị nhân bản lỗi ghi đè hoặc không có lag |
| **Staging release** | Thử trước khi consumer nhận dữ liệu | Publish nhiều bảng nguyên tử nếu nền tảng không hỗ trợ |

### 11.1. Trước thao tác có tính phá hủy

- Ghi **snapshot/version hiện hành, table location, schema, quyền và timestamp**.
- Kiểm tra **retention** của time travel, job VACUUM/expire snapshots, branch/tag giữ snapshot nếu có.
- Xác nhận **backup mới nhất và khả năng restore đã được kiểm tra**, không chỉ có một bản ghi “backup succeeded”.
- Lưu **run_id, commit, source versions, target partition/key và planned delta**.
- Xác định có **writer khác đang cập nhật** hoặc valid events sẽ đến trong thời gian triển khai.
- Với nhiều bảng, xác định **release set** để tránh consumer đọc bảng A version mới nhưng bảng B version cũ.

### 11.2. Đừng restore toàn bảng khi chỉ một ngày bị hỏng

Giả sử overwrite ngày **15/12** gây lỗi nhưng đến **16/12** hệ vẫn ghi thêm đơn hợp lệ. Nếu restore cả bảng về snapshot của **14/12**, các đơn hợp lệ sau đó sẽ biến mất. Các phương án cần cân nhắc theo engine:

1. **Khôi phục đúng partition/key** từ snapshot tốt, không đụng ngày khác.
2. Hoặc dựng **bảng phục hồi cô lập từ snapshot cũ**, sau đó replay/merge **valid writes sau mốc lỗi**.
3. Đối chiếu các mốc CDC, source_versions, key-level diff và consumer contract trước publish.

Không thực hiện một lệnh restore theo thói quen mà chưa tính **write mới phát sinh sau sự cố**.

### 11.3. Restore và quyền riêng tư

Backup cũ có thể chứa dữ liệu đã được xóa/sửa hợp lệ theo privacy hoặc retention. Quy trình:

1. Restore **vào môi trường cô lập**, chưa cho ứng dụng sản xuất đọc.
2. Nạp **deletion/correction ledger được bảo vệ độc lập với snapshot đang khôi phục**.
3. Tái áp dụng quyết định xóa/sửa hợp lệ, kiểm tra replay guard và derived assets.
4. Chạy data quality, privacy và access checks, rồi mới publish có phê duyệt.

Không dùng rollback để vô hiệu hóa nghĩa vụ xóa dữ liệu đã được chấp thuận. **RPO/RTO** đo khả năng phục hồi, **retention** quy định thời hạn giữ, còn **deletion state** mô tả dữ liệu không còn được phép phục vụ; ba khái niệm này không thay thế nhau.

## 12. Release an toàn: shadow run, canary và publish theo version

### 12.1. Shadow run

Chạy logic mới trên **cùng input snapshot** với logic cũ nhưng ghi vào **bảng staging khác**. Consumer vẫn dùng bản cũ. So sánh:

- Schema, grain, unique key, row count và partition.
- Doanh thu, số đơn theo trạng thái, tỷ lệ null, error/quarantine.
- Key-level diff: dòng được thêm/sửa/xóa có đúng theo sự kiện nguồn?
- Thời gian chạy, resource, cost và việc hoàn tất SLO.
- Những consumer downstream nào bị đổi interface hoặc semantics.

Shadow phải có identity/retention phù hợp vì vẫn có thể đọc dữ liệu nhạy cảm. **Không viết shadow vào cùng path production**.

### 12.2. Canary

Nếu nền tảng hỗ trợ, publish logic mới cho **một tập partition, tenant hoặc consumer có kiểm soát** trước, so metrics với kỳ vọng rồi mở rộng dần. Canary cần đại diện được workload: một partition nhỏ không chứa refund/late event không đủ chứng minh an toàn cho xử lý cuối tháng.

### 12.3. Rollout và rollback flag

Có thể dùng view/pointer vào bảng versioned hoặc routing theo release. Điều kiện cần:

- Có thể **chuyển consumer về version trước** mà không xóa dữ liệu tốt.
- Bản cũ được giữ đủ thời hạn để phục hồi, có audit và thời điểm hết hạn.
- Side effect như API/export đã được phát ra phải được **xử lý riêng**; đổi pointer không thu hồi file đã gửi đối tác.

## 13. Observability và cảnh báo sau ghi

| Metric | Cách diễn giải | Hành động |
|---|---|---|
| **Rows deleted/inserted/updated** | So với kế hoạch và baseline | Chặn khi vượt scope cứng, cảnh báo biến động |
| **Touched partitions** | Đếm partition thực sự đổi | Fail nếu ngoài tập duyệt |
| **Unique keys** | Phát hiện duplicate/mất grain | Fail nếu vi phạm contract |
| **Business aggregates** | Doanh thu, đơn completed, refund | Review khi delta vượt ngưỡng |
| **Data freshness** | Giờ có dữ liệu so lịch phát hành | Theo dõi data product SLO |
| **Schema contract status** | Cột/kiểu/grain được giữ đúng | Block breaking change chưa phê duyệt |
| **Quality tests** | NOT NULL, FK, accepted_values, quarantine | Tùy policy: fail hoặc quarantine |
| **Recovery readiness** | Snapshot/backup có thể restore | Block thao tác rủi ro nếu thiếu |
| **Consumer health** | Dashboard/API query lỗi và phản ánh sai số | Dừng rollout, điều tra |

**Đừng dùng duy nhất một ngưỡng tỷ lệ**. Với bảng nhỏ, 2/10 dòng là 20% nhưng có thể do nghiệp vụ; với bảng hàng tỷ dòng, 0,1% có thể là hàng triệu record. Kết hợp **ngưỡng tuyệt đối, tỷ lệ, mùa vụ, giá trị nghiệp vụ, kế hoạch batch và độ quan trọng**.

### 13.1. Run manifest mẫu

~~~yaml
run_id: orders-gold-2026-12-15-v2
environment: prod
asset: prod.gold.fct_sales_daily
change_id: chg-example-2026-12-15
input_version: illustrative-silver-snapshot-123
target_scope:
  business_dates: ["2026-12-15"]
precommit:
  scope_validation: passed
  contract_validation: passed
  business_metric_review: approved
  recovery_point_verified: true
commit:
  status: success
  published_version: illustrative-gold-snapshot-124
postcommit:
  non_target_partitions_unchanged: passed
  target_completed_orders: 3
  target_gross_sales_vnd: 420000
  downstream_smoke_test: passed
~~~

Đây là **kết quả giả định để người học hiểu cấu trúc báo cáo**, không phải dữ liệu đã thực thi. Trong hệ thật, chỉ đặt **passed/approved/success** sau khi job hoặc chủ sở hữu thực sự cung cấp bằng chứng. Gắn timestamp, approver, output location và link audit để có khả năng truy nguyên.

## 14. Runbook sự cố xóa nhầm, ghi đè hoặc đổi logic

~~~mermaid
flowchart TD
    A["Phát hiện dữ liệu sai/mất"] --> B["Ghi incident ID, asset, mốc bắt đầu"]
    B --> C["Tạm dừng writer và backfill gây hại"]
    C --> D["Bảo toàn log, snapshot, backup, lineage"]
    D --> E{"Nguyên nhân?"}
    E -- "Xóa/ghi đè" --> F["Xác định partition/key và restore point"]
    E -- "Logic sai" --> G["Sửa công thức, recompute và diff"]
    E -- "Chưa biết" --> H["Điều tra input version và transaction log"]
    F --> I["Khôi phục cô lập và replay valid changes"]
    G --> I
    H --> I
    I --> J["Reconcile + privacy + downstream checks"]
    J --> K{"Đạt?"}
    K -- "Không" --> L["Giữ cô lập, sửa và chạy lại"]
    L --> J
    K -- "Có" --> M["Publish có phê duyệt"]
    M --> N["Postmortem và guardrail mới"]
~~~

### 14.1. Sáu bước khôi phục

**Bước 1 — Khoanh vùng.** Ghi **incident ID, run_id, commit, asset, partition, mốc thời gian, input version, consumer bị ảnh hưởng và SLO**. Phân biệt pipeline ngừng chạy với **pipeline đang phục vụ dữ liệu sai**; với trường hợp thứ hai có thể cần chặn xuất dữ liệu ngay.

**Bước 2 — Ngăn lan rộng.** Dừng writer/retry/backfill hoặc đường publish lỗi. Không để scheduler tự chạy lại lệnh DELETE nguy hiểm. Không tắt audit hoặc metrics.

**Bước 3 — Bảo toàn bằng chứng.** Giữ query ID, transaction log, snapshot/version, schema, metrics before/after, backup registry và thông tin lineage. Không chạy cleanup làm mất restore point cần thiết trong thời gian điều tra nếu chính sách cho phép giữ.

**Bước 4 — Phục hồi phù hợp.** Chọn restore partition, dựng snapshot cô lập, replay valid events hoặc sửa logic và rebuild. Đối chiếu concurrent writes, late events và các yêu cầu xóa/sửa hợp lệ.

**Bước 5 — Xác minh và mở phục vụ.** Kiểm tra schema/grain, row count, key diff, business totals, privacy/retention, access và các dashboard/API. Người có thẩm quyền xác nhận đạt trước publish.

**Bước 6 — Postmortem.** Mô tả nguyên nhân, blast radius, tác động, MTTD/MTTR, dữ liệu nào khôi phục được, điểm thiếu guard, regression tests cần thêm, owner và thời hạn thực hiện.

### 14.2. Điều không nên làm khi đang có sự cố

- Không chạy **overwrite lần hai** chỉ để thử trong production.
- Không nới lỏng quality tests nhằm có pipeline xanh.
- Không restore toàn bảng về mốc cũ mà chưa xem những valid writes sau đó.
- Không xóa snapshot/backup duy nhất có thể giúp điều tra và phục hồi.
- Không xuất dữ liệu từ staging phục hồi trước khi privacy và consumer tests đạt.
- Không xóa/sửa audit log của thao tác gây lỗi.

## 15. Quyền, phê duyệt và phân tách nhiệm vụ

| Danh tính | Quyền thường cần | Quyền cần hạn chế |
|---|---|---|
| **Ingest job** | Append/ingest vào đúng bronze | DROP silver/gold hoặc sửa policy |
| **Spark transform** | Đọc bronze, MERGE đúng silver schema | Ghi domain khác hoặc xóa audit |
| **dbt gold builder** | Đọc view nguồn, ghi model thuộc schema dự án | DROP mọi schema khác |
| **BI consumer** | SELECT data product được công bố | UPDATE/DELETE bảng |
| **CI/CD deploy identity** | Triển khai version được duyệt, gán runtime role trong whitelist | Đọc dữ liệu nhạy cảm chỉ vì quyền deploy |
| **Data steward/owner** | Phê duyệt metric definition, retention và scope | Không cần quyền admin thường trực |
| **Incident recovery role** | Quyền tạm thời có audit theo incident | Tránh shared admin vĩnh viễn |

Với thao tác phá hủy quy mô lớn, nên có **second review**, thay đổi policy qua CI, environment protection và quyền nâng cao **just-in-time, có TTL**. Runtime không được tự thay quyền để ghi ngoài phạm vi.

Kiểm tra **cả SQL engine lẫn object storage**: cấm DROP qua warehouse mà vẫn cho service principal xóa mọi object ở bucket chứa bảng sẽ làm guard không còn ý nghĩa.

## 16. Chính sách kiểm soát write có ngưỡng

Một mô hình **policy-as-code nội bộ** minh họa:

~~~yaml
policy_id: prod-data-write-guard-v1
scope:
  environment: prod
  asset_groups: [commerce-silver, commerce-gold]
defaults:
  deny_unscoped_delete: true
  deny_unscoped_overwrite: true
  require_run_id: true
  require_change_id_for_destructive_ops: true
  require_verified_recovery_reference: true
write_guard:
  max_partitions_without_approval: 1
  max_deleted_rows_without_approval: 100
  max_relative_business_metric_change_without_review: 0.10
  require_non_target_unchanged_check: true
  require_contract_tests: true
change_control:
  semantic_change_requires_business_owner: true
  emergency_override_requires_ttl: true
  log_policy_decisions: true
~~~

Đây **không phải policy native** của Delta, Spark, dbt hay một cloud. Phải xây cơ chế enforcement thực và test rằng thao tác vượt ngưỡng bị chặn. Những con số **1 partition, 100 dòng, 10%** chỉ để minh họa, không áp dụng cho mọi dataset.

### 16.1. Hard stop, review và alert

- **Hard stop:** thao tác ngoài schema/prefix được phép, thiếu bản phục hồi cần thiết, thay đổi partition không thuộc target, breaking contract chưa duyệt.
- **Review required:** metric thay đổi trên 10% nhưng có thể do refund, kỳ đóng sổ, mùa vụ hoặc thay đổi định nghĩa được đề xuất.
- **Alert:** resource tăng, freshness trễ, quality gần ngưỡng; chưa chắc cần rollback nhưng phải có người nhận.

Ở ví dụ ngày 15/12, doanh thu giảm **16%**, do đó theo policy 10% sẽ **cần chủ sở hữu xác nhận**, không tự động fail vì kết quả 420.000 VND có thể hoàn toàn đúng.

## 17. KPI đánh giá độ tin cậy

| KPI | Cách tính với mẫu số rõ ràng | Ý nghĩa |
|---|---|---|
| **Protected write coverage** | Tác vụ ghi production có preflight/scope/post-check đã thực thi / tổng tác vụ ghi thuộc phạm vi | Độ phủ guardrail |
| **Recoverability coverage** | Asset quan trọng có restore drill đạt / tổng asset quan trọng | Khả năng phục hồi đã kiểm chứng |
| **Out-of-scope write incidents** | Số run thực sự thay đổi ngoài phạm vi trong kỳ | Mục tiêu hướng tới 0 |
| **Semantic escape rate** | Lỗi logic lọt tới production / tổng thay đổi logic triển khai trong kỳ | Hiệu quả semantic tests |
| **MTTD** | Trung bình thời gian từ lỗi phát sinh đến lúc phát hiện | Năng lực cảnh báo |
| **MTTR** | Trung bình từ khi sự cố được ghi nhận tới khi phục hồi đạt tiêu chí | Năng lực khôi phục |
| **Rollback drill pass rate** | Lần diễn tập đạt các test phục hồi / tổng lần diễn tập | Độ tin cậy của runbook |
| **Pending approval changes** | Thay đổi vượt ngưỡng đang chờ review | Đánh giá tắc nghẽn quy trình |

Ví dụ có **200 run ghi production** trong tháng và **170 run** có đủ preflight, scope validation và post-check đã xác minh: **protected write coverage = 170/200 = 85%**. Không thể tuyên bố 100% chỉ vì code có khối bắt ngoại lệ; phải đo **bằng chứng guard thật sự chạy**.

**KPI rollback thấp không tự chứng minh an toàn**: hệ thống có thể không phát hiện lỗi. Cần phối hợp data quality, incident reports, người tiêu thụ và diễn tập recovery.

## 18. Bài thực hành: tránh mất dữ liệu lịch sử khi cập nhật doanh thu

### 18.1. Đề bài

Bạn vận hành pipeline **bronze.order_events → Spark silver.orders → dbt gold.fct_sales_daily**. Gold có một dòng cho mỗi ngày nghiệp vụ **Asia/Ho_Chi_Minh**, tổng tiền của những đơn **completed**.

Dữ liệu trước cập nhật thuộc ngày **2026-12-15**:

| order_id | status | total_amount_vnd |
|---|---|---:|
| O101 | completed | 120.000 |
| O102 | completed | 80.000 |
| O103 | pending | 50.000 |
| O104 | completed | 300.000 |

Hai sự kiện mới:

- **O101** đổi thành **refunded**.
- **O105** mới, **completed**, 40.000 VND.

Một pull request có hai đoạn code đáng nghi:

~~~python
# VI DU NGUY HIEM: khong chay len production.
daily_df.write.mode("overwrite").save("/lake/gold/fct_sales_daily")
~~~

~~~sql
-- Logic dang de xuat sai voi data contract ban dau.
SELECT order_date, SUM(total_amount_vnd) AS gross_sales_vnd
FROM silver_orders
WHERE status IN ('completed', 'pending')
GROUP BY order_date;
~~~

**Chính sách giả định:** chỉ được thay ngày 15/12; không được đổi dữ liệu của ngày khác. Biến động gross sales lớn hơn **10%** cần owner duyệt. Hệ thống có snapshot trước khi ghi và backup đã thử khôi phục. Mọi tên bảng và giá trị trong đề là minh họa.

### 18.2. Yêu cầu

1. Xác định lỗi overwrite và semantic, blast radius của mỗi lỗi, và vì sao job có thể vẫn SUCCESS.
2. Tính **số order/unique key, số completed và doanh thu** trước/sau khi xử lý đúng hai sự kiện.
3. Tính doanh thu nếu query sai cộng cả **pending**; giải thích vì sao NOT NULL/UNIQUE không phát hiện.
4. Viết kế hoạch preflight gồm **target partition, snapshot, row/key count, metric expected và người phê duyệt**.
5. Thiết kế cách stage, kiểm tra và publish đúng ngày 15/12, không thay toàn bộ bảng.
6. Đề xuất ít nhất **ba assertion tự động** cho business metric, grain, vùng ngoài target và idempotency.
7. Giả sử toàn bộ lịch sử đã bị overwrite, soạn runbook dừng writer, bảo toàn chứng cứ, phục hồi cô lập, replay valid changes, kiểm tra privacy/downstream rồi publish.
8. Giải thích vì sao mức giảm 16% cần review nhưng không nhất thiết là lỗi, và người nào có quyền quyết định.

### 18.3. Gợi ý tự đối chiếu

- **Trước:** 4 order_id, 3 completed, **500.000 VND**.
- **Sau đúng:** 5 order_id, 3 completed (O102, O104, O105), **420.000 VND**.
- **Sau sai logic:** cộng pending O103 50.000 VND thành **470.000 VND**.
- **Chênh lệch đúng:** −80.000/500.000 = **−16%**, vượt ngưỡng **review 10%** nhưng giải thích được bằng refund và đơn mới.
- **Overwrite cả path** có thể làm mất những ngày khác; phạm vi ghi phải được engine giới hạn bằng predicate/partition hoặc publish từ staging đã xác minh.
- Restore cần giữ **các valid writes sau restore point** và **không hồi sinh dữ liệu bị xóa hợp lệ theo privacy/retention**.
- Báo cáo đáng tin cần **run_id, commit, input/snapshot version, scope, diff, owner approval, pre/post metrics và downstream evidence**.

## 19. Checklist dùng trước mỗi release

Đối với pipeline có quyền sửa/xóa/ghi đè production:

- [ ] Xác định asset, environment, owner và consumer downstream.
- [ ] Chọn đúng hành động append, DELETE, MERGE, partition replace hay full refresh.
- [ ] Đã duyệt tập **key/partition/business time** và kiểm chứng predicate.
- [ ] Preflight có affected row/key count và giới hạn phạm vi.
- [ ] Có phương án chống concurrent modification giữa preview và commit.
- [ ] Có snapshot/backup phù hợp, retention đã biết và restore drill nếu rủi ro cao.
- [ ] Dữ liệu mới được stage và kiểm tra trước publish; hiểu rõ phạm vi atomicity.
- [ ] Có schema, grain, uniqueness, semantic metric và key-level diff.
- [ ] Có regression fixture cho refund, pending, duplicate, late event, timezone khi liên quan.
- [ ] dbt/Spark tests chứng minh đúng **định nghĩa chỉ tiêu**, không chỉ job chạy.
- [ ] Runtime chỉ có quyền sửa đúng schema/path; không thể xóa data ngoài domain.
- [ ] Thao tác vượt ngưỡng phải được review, ghi audit và có đường ngoại lệ có kiểm soát.
- [ ] Post-check xác minh những partition ngoài target giữ nguyên.
- [ ] Có runbook dừng writer, rollback/recompute và khôi phục có kiểm soát.
- [ ] Restore không vô hiệu hóa những quyết định xóa/sửa hợp lệ.
- [ ] Có giám sát consumer, cleanup staging và lịch hết hạn bản phục hồi.

## 20. Tổng kết

Bảo vệ dữ liệu khỏi **xóa nhầm, ghi đè quá phạm vi và thay đổi logic** đòi hỏi các lớp kiểm soát phối hợp: **quyền tối thiểu, preflight scope, data contract, test semantic, reconciliation, publish có kiểm soát, snapshot/backup và runbook phục hồi**. Một lần ghi thành công không chứng minh dữ liệu đúng; một snapshot sẵn có không bảo đảm có thể rollback an toàn cho toàn bộ hệ.

Trong data warehouse/lakehouse vận hành bằng **Spark, dbt và DataOps**, cách làm đáng tin là **cố định nguồn và phạm vi → chuẩn bị bản mới ở staging → so sánh và phê duyệt → publish phiên bản nhỏ nhất có thể → theo dõi → phục hồi chỉ phần bị ảnh hưởng và giữ mọi thay đổi hợp lệ**. Khi kiểm soát được cả **tính đúng đắn và khả năng khôi phục**, hệ thống dữ liệu mới thực sự có độ tin cậy vận hành.
