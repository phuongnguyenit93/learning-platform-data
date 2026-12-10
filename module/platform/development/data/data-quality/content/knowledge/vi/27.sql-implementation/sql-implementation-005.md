# Phát hiện bản ghi mồ côi bằng NOT EXISTS và phép nối

Một hệ thống có 17 đơn hàng đã xác nhận. Một số đơn chứa mã khách hàng nhưng **không có khách hàng tương ứng trong nguồn chuẩn**; một số có mã khách hàng rỗng; một mã tồn tại ở tenant khác; một khách hàng đã hết hiệu lực trước ngày phát sinh đơn; một khách hàng khác có hai hồ sơ đang hiệu lực chồng lấn. Nếu chỉ chạy phép nối thông thường (`INNER JOIN`), các đơn không có bản ghi cha có thể **biến mất khỏi kết quả**. Nếu chỉ đếm những hàng không nối được (`LEFT JOIN ... IS NULL`), các trường hợp **thiếu khóa, sai phạm vi tenant, chưa đến kỳ hiệu lực, nguồn tham chiếu chưa chốt** có thể bị báo cùng một loại lỗi.

Bài **“Phát hiện bản ghi mồ côi bằng NOT EXISTS và phép nối”** thuộc chương **Triển khai với SQL** của module **DATA_QUALITY**. Trọng tâm là cách dùng **`NOT EXISTS`, anti-join với `LEFT JOIN ... IS NULL` và các phép nối có điều kiện** để phát hiện **orphan records** chính xác, phân loại nguyên nhân và tạo số đo chất lượng dữ liệu đáng tin cậy. Người học thực hành **PostgreSQL** với ví dụ có thể tạo trong một phiên làm việc, đối chiếu tư duy bằng **Java 17**, kiểm soát chỉ số, bất thường và pipeline mà không nhầm kiểm tra định dạng với **tính toàn vẹn tham chiếu, tính hợp lệ, đầy đủ, chính xác, nhất quán, duy nhất và tính kịp thời**.

> **Ý chính:** Một bản ghi “không nối được” chưa đủ để kết luận “mồ côi”. Phải xác định **quan hệ cha–con, khóa nghiệp vụ/tenant, thời điểm hiệu lực, trạng thái cha, nguồn có thẩm quyền và độ hoàn chỉnh của snapshot**. Chỉ khi tất cả điều kiện này được công bố thì kết quả anti-join mới có ý nghĩa.

## 1. Kết quả học tập

Sau bài, người học có thể:

1. Giải thích **bản ghi cha, bản ghi con, khóa tham chiếu và orphan record**, phân biệt orphan với khóa ngoại NULL.
2. Xác định **grain**, khóa ghép và phạm vi tenant/source trước khi nối.
3. Viết `NOT EXISTS` để phát hiện các bản ghi con có khóa nonblank nhưng không tồn tại cha tương ứng.
4. Viết `LEFT JOIN ... IS NULL` tương đương khi phần `IS NULL` kiểm một cột khóa cha chắc chắn **NOT NULL**.
5. Giải thích vì sao `INNER JOIN` che mất các bản ghi mồ côi và `NOT IN` có thể cho kết quả sai khi xuất hiện `NULL`.
6. Hiểu **logic ba giá trị TRUE/FALSE/UNKNOWN** trong SQL và khác biệt giữa `IS NULL`, `= NULL`, chuỗi trống và chuỗi chứa khoảng trắng.
7. Đưa đầy đủ tenant, namespace, version, hiệu lực thời gian, trạng thái cha vào điều kiện nối.
8. Tách **missing child key**, **truly missing parent**, **expired/not-yet-effective parent**, **inactive parent**, **multiple active parents** và **reference not ready**.
9. Tránh tạo kết quả sai khi bảng cha có **nhiều phiên bản SCD Type 2**, bản ghi duplicate hoặc khoảng hiệu lực chồng lấn.
10. Đọc các tỷ lệ **orphan / eligible**, **valid reference / populated**, **reference coverage** mà không nhầm mẫu số.
11. Viết SQL phát hiện **anti-match**, **unexpected cross-tenant match** và **temporal ambiguity**.
12. Tối ưu anti-join bằng index phù hợp, predicates sargable, phân vùng và `EXPLAIN`.
13. Giải thích khi nào dùng constraint `FOREIGN KEY`, khi nào cần kiểm tra ngoại tuyến do dữ liệu đa hệ hoặc lịch sử.
14. Thiết kế kiểm soát pipeline: manifest, source-close, watermarks, reference freshness, retry/re-evaluation và quarantine.
15. Dùng Java 17 để tái lập phân loại của PostgreSQL trên cùng bộ dữ liệu synthetic.
16. Xây case test có số liệu xác định và giải bài tập có đáp án.

## 2. Các khái niệm cốt lõi

| Khái niệm | Định nghĩa | Ví dụ |
|---|---|---|
| **Parent (cha)** | Đối tượng được tham chiếu theo quy tắc nghiệp vụ | Customer trong MDM |
| **Child (con)** | Đối tượng lưu mã tham chiếu đến cha | Order có `customer_id` |
| **Reference key** | Khóa xác định đối tượng cha trong đúng phạm vi | `(tenant_id,customer_id)` |
| **Orphan (mồ côi)** | Con có khóa tham chiếu mà **không tìm được cha phù hợp** theo một hợp đồng được nêu rõ | T1/O003 → C999 không tồn tại |
| **Missing reference key** | Con thiếu giá trị khóa để thực hiện đối chiếu | O004 `customer_id IS NULL` |
| **Dangling reference** | Khóa có giá trị nhưng không dẫn tới đối tượng cha được yêu cầu | C009 chỉ tồn tại ở T2, không có tại T1 |
| **Temporal orphan** | Cha tồn tại trong lịch sử nhưng không hợp lệ vào **business date** của con | O007/C004 rơi vào khoảng trống hiệu lực |
| **Reference conflict** | Có **nhiều hơn một cha** cùng đủ điều kiện tại as-of | Hai bản C006 ACTIVE overlap |
| **Authority snapshot** | Phiên bản được công bố bởi nguồn tham chiếu có thẩm quyền | `MDM-20261210-01` |
| **UNKNOWN** | Không thể xác minh do nguồn chuẩn chưa sẵn sàng/không hoàn chỉnh | MDM thiếu partition tenant |
| **Rule outcome** | Kết luận trên entity/rule/snapshot | PASS, FAIL, UNKNOWN, SKIPPED |
| **Finding** | Bằng chứng vi phạm có key, type và reason | `ORPHAN_NO_PARENT` tại O003 |

Một orphan theo **điều kiện tồn tại khóa** có thể khác orphan theo **điều kiện nghiệp vụ**:

- Kiểm tồn tại vật lý: `customer_id` có bất kỳ row nào trong `customer_ref` không?
- Kiểm đúng tenant: `(tenant_id,customer_id)` có row không?
- Kiểm thời gian: row cha có hiệu lực tại `order_date` không?
- Kiểm trạng thái: row cha có `status='ACTIVE'` theo contract không?
- Kiểm tính duy nhất: **có đúng một** row cha phù hợp không?
- Kiểm authority: snapshot của MDM đã `CLOSED/EXHAUSTIVE` chưa?

Các câu hỏi này **không tương đương**. Một query `NOT EXISTS` chỉ trả lời đúng **predicate đặt bên trong nó**.

### 2.1. Không nhầm các chiều chất lượng

| Chiều DQ | Ví dụ | Vì sao không thay được bài toán orphan? |
|---|---|---|
| **Đầy đủ** | `customer_id` nonblank | Có ID không chứng minh ID tồn tại |
| **Hợp lệ** | Mã đúng pattern/độ dài | `C999` có thể đúng mẫu nhưng không có cha |
| **Toàn vẹn tham chiếu** | Có đúng một parent hợp lệ | Phải kiểm quan hệ, tenant và time |
| **Chính xác** | Mã gắn đúng **khách hàng thực** | Có parent trong bảng sai nguồn chưa chứng minh accuracy |
| **Nhất quán** | Order và Customer cùng tenant/status | Cần nhiều thuộc tính và rule riêng |
| **Duy nhất** | Không có nhiều parent hợp lệ overlap | `EXISTS` chỉ cần ít nhất một parent, dễ che conflict |
| **Kịp thời** | Parent snapshot mới hơn cutoff đúng SLA | Lookup từ MDM chưa đóng có thể báo orphan giả |

**Có khóa ngoại ở database** có thể chặn một số orphan ở **cùng database**, nhưng không tự đảm bảo mọi semantic temporal, cross-system, historical snapshot hay correctness của ID.

## 3. Mô hình dữ liệu và hướng nối phải đúng

~~~mermaid
flowchart TD
  A["Orders: child / source snapshot"] --> B["Normalize customer ID + tenant scope"]
  B --> C{"Reference snapshot CLOSED & exhaustive?"}
  C -- "Không" --> D["UNKNOWN reference status"]
  C -- "Có" --> E{"Child key NULL / blank?"}
  E -- "Có" --> F["MISSING_CHILD_KEY"]
  E -- "Không" --> G["Find scoped parent candidates"]
  G --> H{"Any scoped parent?"}
  H -- "Không" --> I["ORPHAN_NO_PARENT"]
  H -- "Có" --> J{"Effective at business date?"}
  J -- "Không" --> K["PARENT_NOT_EFFECTIVE"]
  J -- "Có" --> L{"Active parent count"}
  L -- "0" --> M["PARENT_INACTIVE"]
  L -- "1" --> N["PASS"]
  L -- "2+" --> O["AMBIGUOUS_PARENT"]
~~~

Trong sơ đồ, khóa con rỗng được xác định bằng **quy tắc completeness của child**, không kết luận mồ côi do thiếu bản ghi cha. Dù source MDM đang unavailable, vẫn có thể ghi finding **MISSING_CHILD_KEY** từ dữ liệu con; các con có khóa nhưng chưa thể lookup cần **UNKNOWN**.

### 3.1. Grain và khóa ghép

Trong ví dụ xuyên suốt:

- Một Order logic: `(tenant_id,order_id)`, source snapshot có một version của order.
- Một Customer identity: `(tenant_id,customer_id)`.
- Một Customer SCD2 physical row: `(snapshot_id,tenant_id,customer_id,valid_from)`.
- Một parent **hợp lệ theo thời điểm**: đúng tenant + ID, `valid_from ≤ business_date < valid_to` (hoặc `valid_to IS NULL`), `status='ACTIVE'`.
- Một rule evaluation: `(run_id,tenant_id,order_id,rule_id,rule_policy_version)`.
- Một finding: `(evaluation_id,issue_type,reference_snapshot)`.

Khóa ghép phải dùng **đủ các thành phần**. Nối chỉ theo `customer_id` sẽ biến O014/T1/C009 thành PASS giả vì C009 tồn tại ở tenant T2.

### 3.2. Cardinality quan trọng hơn số dòng trả về

Quan hệ kỳ vọng Order → Customer là **N:1 logical**: nhiều đơn có thể cùng tham chiếu một khách, nhưng **tại một business date chỉ một phiên bản Customer phải hợp lệ**. Bảng SCD2 có thể lưu nhiều row vật lý cho cùng ID, nên một `JOIN` không giới hạn thời gian có thể nhân một đơn thành nhiều rows. `COUNT(*)` sau `JOIN` lúc đó không còn là “số đơn”.

## 4. Các chiến lược SQL cần phân biệt

| Chiến lược | Trả về gì? | Rủi ro/phạm vi |
|---|---|---|
| `INNER JOIN` | Các cặp có match | **Che orphan** và có thể nhân kết quả |
| `LEFT JOIN` với `p.pk IS NULL` | Con không có match theo `ON` | Đúng anti-join nếu kiểm cột cha `NOT NULL` |
| `WHERE NOT EXISTS (SELECT 1 ...)` | Con không có bản cha thỏa predicate | Rõ ràng cho anti-semi join, không nhân theo số cha |
| `WHERE EXISTS (...)` | Con có ít nhất một cha thỏa predicate | Không phát hiện nhiều parent chồng lấn |
| `NOT IN (subquery)` | Anti-membership theo logic ba giá trị | Dễ sai nếu tập bên phải chứa NULL |
| `EXCEPT` | Chênh lệch hai tập khóa | Semantics set/dedup, có thể mất lineage của con |
| `GROUP BY ... HAVING COUNT(*)=0` sau left join | Không match hoặc ít match tùy predicate | Dễ sai nếu COUNT cột nullable, nhiều duplicates |
| `LEFT JOIN LATERAL` đếm candidates | Một row thống kê cho mỗi con | Tốt khi cần lý do và số candidate, có thể tốn chi phí |

**Dùng `NOT EXISTS`** khi câu hỏi là **“con này có ít nhất một cha đủ điều kiện không?”**. Dùng **`LEFT JOIN ... IS NULL`** khi muốn anti-join đơn giản/đọc trực quan và kiểm đúng ON. Dùng **candidate counts/LATERAL** khi cần phân biệt **0 – 1 – nhiều** matches.

## 5. Bộ dữ liệu mẫu và hợp đồng kiểm tra

Giả định một nguồn `ORDER_API` công bố **19 orders** trong snapshot `ORD-20261210-01`; trong đó **17 đơn CONFIRMED** thuộc phạm vi kiểm **required customer reference**, hai đơn `DRAFT/CANCELLED` không thuộc tập eligible. Đơn có thể có business date trước ngày công bố snapshot do late arrival/reprocess; date của mỗi Order phải dùng để kiểm effective-time.

Nguồn chuẩn **CUSTOMER_MDM** công bố snapshot `MDM-20261210-01` cho tenants `T1` và `T2`; trong fixture, cả hai tenant scopes đều **CLOSED và EXHAUSTIVE**. Các Customer SCD2 rows không nhất thiết active toàn thời gian; trạng thái ACTIVE được xét tại business date. Chính **tình trạng nguồn chuẩn đóng** làm cho việc `NOT_FOUND` trong phạm vi được kiểm có thể là bằng chứng âm.

### 5.1. Đơn hàng thuộc phạm vi required reference

| Order | Tenant | Customer raw | Business date | Kết luận kỳ vọng |
|---|---|---|---|---|
| O001 | T1 | C001 | 2026-12-09 | PASS |
| O002 | T1 | C002 | 2026-12-09 | PASS |
| **O003** | T1 | **C999** | 2026-12-09 | **ORPHAN_NO_PARENT** |
| **O004** | T1 | **SQL NULL** | 2026-12-09 | **MISSING_CHILD_KEY** |
| **O005** | T1 | **ba dấu cách** | 2026-12-09 | **MISSING_CHILD_KEY** |
| **O006** | T1 | **C003** | 2026-12-09 | **PARENT_NOT_EFFECTIVE** (hết hạn) |
| **O007** | T1 | **C004** | 2026-12-06 | **PARENT_NOT_EFFECTIVE** (gap) |
| O008 | T1 | C004 | 2026-12-09 | PASS |
| **O009** | T1 | **C005** | 2026-12-09 | **PARENT_INACTIVE** |
| **O010** | T1 | **C006** | 2026-12-09 | **AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS** |
| O011 | T1 | C007 | 2026-12-09 | PASS |
| O012 | T1 | C008 | 2026-12-09 | PASS |
| O013 | T1 | C001 | 2026-11-20 | PASS (as-of quá khứ) |
| **O014** | T1 | **C009** | 2026-12-09 | **ORPHAN_NO_PARENT**; C009 chỉ có ở T2 |
| O015 | T2 | C001 | 2026-12-09 | PASS |
| O016 | T2 | C002 | 2026-12-09 | PASS |
| **O017** | T2 | **C888** | 2026-12-09 | **ORPHAN_NO_PARENT** |

Hai đơn **O018/T1/C999/CANCELLED** và **O019/T2/NULL/DRAFT** có trong snapshot nhưng không thuộc `WHERE order_status='CONFIRMED'` của hợp đồng kiểm. Điều này **không có nghĩa** mọi trạng thái CANCELLED/DRAFT luôn không cần tham chiếu: đó chỉ là **policy applicability của bài**, cần version/owner trong hệ thực.

### 5.2. Parent SCD2 có 13 physical rows

| Tenant / Customer | `valid_from` | `valid_to` exclusive | Status | Ý nghĩa |
|---|---|---|---|---|
| T1 / C001 | 2026-01-01 | NULL | ACTIVE | Hợp lệ |
| T1 / C002 | 2026-01-01 | NULL | ACTIVE | Hợp lệ |
| T1 / C003 | 2026-01-01 | 2026-12-01 | ACTIVE | Hết hiệu lực trước O006 |
| T1 / C004 | 2026-01-01 | 2026-12-05 | ACTIVE | Phiên bản cũ |
| T1 / C004 | 2026-12-07 | NULL | ACTIVE | Khoảng trống ngày 05–06/12 |
| T1 / C005 | 2026-01-01 | NULL | INACTIVE | Có record nhưng không active |
| T1 / C006 | 2026-01-01 | 2026-12-31 | ACTIVE | Overlap C006 khác |
| T1 / C006 | 2026-12-01 | NULL | ACTIVE | Overlap từ 01–30/12 |
| T1 / C007 | 2026-01-01 | NULL | ACTIVE | Hợp lệ |
| T1 / C008 | 2026-01-01 | NULL | ACTIVE | Hợp lệ |
| T2 / C001 | 2026-01-01 | NULL | ACTIVE | ID giống T1 nhưng tenant khác |
| T2 / C002 | 2026-01-01 | NULL | ACTIVE | Hợp lệ |
| T2 / C009 | 2026-01-01 | NULL | ACTIVE | Không cứu orphan T1/O014 |

Ở O007 ngày 06/12, cả hai bản C004 đều không hiệu lực: khoảng đầu kết thúc **trước 05/12** do `valid_to` exclusive, bản sau bắt đầu 07/12. Ở O008 ngày 09/12 chỉ một bản C004 hợp lệ. C006 có hai bản ACTIVE cùng hiệu lực vào 09/12, là **conflict**, không được chọn `LIMIT 1` để biến thành PASS.

### 5.3. Kết quả phân loại có thể kiểm chứng

| Outcome | Số đơn | IDs |
|---|---:|---|
| **PASS** | **8** | O001,O002,O008,O011,O012,O013,O015,O016 |
| **ORPHAN_NO_PARENT** | **3** | O003,O014,O017 |
| **MISSING_CHILD_KEY** | **2** | O004,O005 |
| **PARENT_NOT_EFFECTIVE** | **2** | O006,O007 |
| **PARENT_INACTIVE** | **1** | O009 |
| **AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS** | **1** | O010 |
| **Tổng eligible** | **17** | O001–O017 |

Trong 17 đơn eligible, **15 có khóa nonblank**, **3 hoàn toàn không tìm được parent theo đúng tenant**, **6 không có ACTIVE parent hợp lệ tại as-of** (`3 missing + 2 out-of-time + 1 inactive`), **8 có đúng một ACTIVE parent** và **1 có nhiều ACTIVE parents**. Phần tiếp theo dựng SQL chứng minh từng con số, đồng thời tránh nhầm **anti-match** với **ambiguity**.


## 6. PostgreSQL: tạo dữ liệu mẫu trong các TEMP TABLE

Toàn bộ SQL của bài sử dụng **PostgreSQL**. Các bảng có prefix `dq_orphan_` là **temporary objects** chỉ có trong session hiện tại. Thực hành nên chạy các đoạn theo thứ tự trong cùng phiên DB, không thực thi DDL này trên production. Không cần thay đổi master/customer thật.

### 6.1. Bảng Order – child reference

~~~sql
CREATE TEMP TABLE dq_orphan_orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    order_status TEXT NOT NULL CHECK (
      order_status IN ('CONFIRMED','DRAFT','CANCELLED')
    ),
    customer_id TEXT,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd>=0),
    PRIMARY KEY (tenant_id,order_id)
);

INSERT INTO dq_orphan_orders
    (tenant_id,order_id,source_snapshot_id,
     business_date,order_status,customer_id,amount_vnd)
VALUES
('T1','O001','ORD-20261210-01','2026-12-09','CONFIRMED','C001',100000),
('T1','O002','ORD-20261210-01','2026-12-09','CONFIRMED','C002',100000),
('T1','O003','ORD-20261210-01','2026-12-09','CONFIRMED','C999',100000),
('T1','O004','ORD-20261210-01','2026-12-09','CONFIRMED',NULL,100000),
('T1','O005','ORD-20261210-01','2026-12-09','CONFIRMED','   ',100000),
('T1','O006','ORD-20261210-01','2026-12-09','CONFIRMED','C003',100000),
('T1','O007','ORD-20261210-01','2026-12-06','CONFIRMED','C004',100000),
('T1','O008','ORD-20261210-01','2026-12-09','CONFIRMED','C004',100000),
('T1','O009','ORD-20261210-01','2026-12-09','CONFIRMED','C005',100000),
('T1','O010','ORD-20261210-01','2026-12-09','CONFIRMED','C006',100000),
('T1','O011','ORD-20261210-01','2026-12-09','CONFIRMED','C007',100000),
('T1','O012','ORD-20261210-01','2026-12-09','CONFIRMED','C008',100000),
('T1','O013','ORD-20261210-01','2026-11-20','CONFIRMED','C001',100000),
('T1','O014','ORD-20261210-01','2026-12-09','CONFIRMED','C009',100000),
('T2','O015','ORD-20261210-01','2026-12-09','CONFIRMED','C001',100000),
('T2','O016','ORD-20261210-01','2026-12-09','CONFIRMED','C002',100000),
('T2','O017','ORD-20261210-01','2026-12-09','CONFIRMED','C888',100000),
('T1','O018','ORD-20261210-01','2026-12-09','CANCELLED','C999',100000),
('T2','O019','ORD-20261210-01','2026-12-09','DRAFT',NULL,100000);
~~~

Các orders O007 và O013 có business date trước ngày đa số các bản khác. Đây là tình huống reprocessing trong source snapshot, nên **as-of join sử dụng business_date của từng order**, không cố định `2026-12-09` cho mọi row.

### 6.2. Bảng Customer reference – parent SCD2

~~~sql
CREATE TEMP TABLE dq_orphan_customer_ref (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    customer_status TEXT NOT NULL CHECK (
      customer_status IN ('ACTIVE','INACTIVE')
    ),
    PRIMARY KEY (
      snapshot_id,tenant_id,customer_id,valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO dq_orphan_customer_ref
(snapshot_id,tenant_id,customer_id,
 valid_from,valid_to,customer_status)
VALUES
('MDM-20261210-01','T1','C001','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C002','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C003','2026-01-01','2026-12-01','ACTIVE'),
('MDM-20261210-01','T1','C004','2026-01-01','2026-12-05','ACTIVE'),
('MDM-20261210-01','T1','C004','2026-12-07',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C005','2026-01-01',NULL,'INACTIVE'),
('MDM-20261210-01','T1','C006','2026-01-01','2026-12-31','ACTIVE'),
('MDM-20261210-01','T1','C006','2026-12-01',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C007','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T1','C008','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T2','C001','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T2','C002','2026-01-01',NULL,'ACTIVE'),
('MDM-20261210-01','T2','C009','2026-01-01',NULL,'ACTIVE');
~~~

Cột `valid_to` là **exclusive boundary**: một phiên bản có `valid_to='2026-12-05'` chỉ hiệu lực đến hết ngày **04/12**, không còn hiệu lực ngày 05/12. Bản kế tiếp của C004 bắt đầu ngày 07/12, nên 05–06/12 là khoảng trống hiệu lực.

### 6.3. Nguồn chuẩn đã chốt cho từng tenant

~~~sql
CREATE TEMP TABLE dq_orphan_ref_control (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    authority_id TEXT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    is_exhaustive BOOLEAN NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_id,tenant_id)
);

INSERT INTO dq_orphan_ref_control
(snapshot_id,tenant_id,authority_id,
 is_closed,is_exhaustive,published_at)
VALUES
('MDM-20261210-01','T1','CUSTOMER_MDM_AUTHORITY_V1',
 TRUE,TRUE,TIMESTAMPTZ '2026-12-10 08:00:00+07'),
('MDM-20261210-01','T2','CUSTOMER_MDM_AUTHORITY_V1',
 TRUE,TRUE,TIMESTAMPTZ '2026-12-10 08:00:00+07');
~~~

Đây là **giả định của fixture**, không phải chứng cứ rằng một MDM production đã hoàn chỉnh. Trong hệ thật, tính `closed/exhaustive` phải được xác nhận qua **source publication manifest, partition watermark, shard completeness và authority approval**. Nếu chỉ có một snapshot partial, `NOT EXISTS` có thể báo thiếu parent giả.

### 6.4. Chuẩn hóa khóa con và cố định eligible population

~~~sql
CREATE TEMP VIEW dq_orphan_scope AS
SELECT
    tenant_id,order_id,source_snapshot_id,
    business_date,order_status,customer_id,
    NULLIF(btrim(customer_id),'') AS customer_key,
    amount_vnd
FROM dq_orphan_orders
WHERE source_snapshot_id='ORD-20261210-01'
  AND order_status='CONFIRMED'
  AND tenant_id IN ('T1','T2');
~~~

`NULLIF(btrim(customer_id),'')` đưa `NULL` hoặc chuỗi toàn dấu cách thường thành `NULL` trong **normalized key**; nó **không làm thay đổi** source raw `customer_id`. PostgreSQL `btrim` mặc định loại dấu cách, không tương đương “xóa mọi Unicode whitespace”. Nếu nghiệp vụ cần Unicode normalization/case folding, phải công bố, version hóa, test parity với Java và bảo toàn raw.

~~~sql
SELECT
    (SELECT COUNT(*) FROM dq_orphan_orders)
      AS all_source_rows,
    COUNT(*) AS eligible_orders,
    COUNT(*) FILTER (WHERE customer_key IS NOT NULL)
      AS nonblank_child_keys,
    COUNT(*) FILTER (WHERE customer_key IS NULL)
      AS missing_child_keys
FROM dq_orphan_scope;
~~~

Kết quả dự kiến: **19 all, 17 eligible, 15 nonblank, 2 missing**.

## 7. Cách thứ nhất: dùng NOT EXISTS để tìm orphan đúng tenant

### 7.1. Anti-semi join cho tồn tại khóa thuần túy

~~~sql
SELECT
    o.tenant_id,o.order_id,
    o.customer_id,o.customer_key
FROM dq_orphan_scope AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_orphan_customer_ref AS p
      WHERE p.snapshot_id='MDM-20261210-01'
        AND p.tenant_id=o.tenant_id
        AND p.customer_id=o.customer_key
  )
ORDER BY o.tenant_id,o.order_id;
~~~

Kết quả là **ba bản ghi có khóa nonblank nhưng không tồn tại bất kỳ parent nào trong đúng tenant/snapshot**:

~~~text
T1  O003  C999  C999
T1  O014  C009  C009
T2  O017  C888  C888
~~~

Giải thích:

- Subquery là **correlated subquery**: predicate chứa `o.tenant_id` và `o.customer_key` của order bên ngoài.
- `EXISTS` chỉ cần **ít nhất một** parent matching; `NOT EXISTS` đảo thành **không có bất kỳ parent**.
- `SELECT 1` là convention vì danh sách cột trả về không được dùng để đánh giá EXISTS.
- Khi parent có hai phiên bản vật lý, `EXISTS` vẫn chỉ trả boolean; nó không nhân bản order.
- `o.customer_key IS NOT NULL` loại các order thiếu khóa con khỏi danh sách “missing parent”. Các bản thiếu khóa sẽ có **completeness finding riêng**.
- Hai cột `snapshot_id` và `tenant_id` là một phần của **reference scope**, không được bỏ để lấy một tỷ lệ PASS cao hơn.
- Query này chỉ kiểm **physical existence**, chưa kiểm active/effective-time. O006, O007, O009, O010 đều **có ít nhất một parent row**, dù chưa chắc đúng điều kiện nghiệp vụ.

### 7.2. NOT EXISTS với điều kiện ACTIVE và as-of

Nếu câu hỏi là **“Không có parent ACTIVE nào hợp lệ tại thời điểm của order?”**:

~~~sql
SELECT
    o.tenant_id,o.order_id,
    o.customer_key,o.business_date
FROM dq_orphan_scope AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_orphan_customer_ref AS p
      WHERE p.snapshot_id='MDM-20261210-01'
        AND p.tenant_id=o.tenant_id
        AND p.customer_id=o.customer_key
        AND p.customer_status='ACTIVE'
        AND p.valid_from<=o.business_date
        AND (
          p.valid_to IS NULL
          OR o.business_date<p.valid_to
        )
  )
ORDER BY o.tenant_id,o.order_id;
~~~

Kết quả **sáu orders**: **O003, O006, O007, O009, O014, O017**.

**Quan trọng:** đây là **“không có parent ACTIVE hợp lệ”**, không đồng nghĩa **“parent ID chưa bao giờ tồn tại”**. Hai con số có thể đều đúng:

\[
\mathrm{PhysicalMissingParent}=3,
\quad
\mathrm{NoEligibleActiveParent}=6.
\]

O010 **không nằm trong hai anti-join results** vì C006 có parent rows, thậm chí **hai rows ACTIVE cùng hiệu lực**. Muốn bảo đảm quan hệ N:1 theo business date cần **đếm matches** và phân loại **ambiguous** riêng.

## 8. Cách thứ hai: LEFT JOIN ... IS NULL

Dùng phép nối trái, giữ **tất cả order rows**, ghép cha nếu có, rồi lọc những order **không có match**.

### 8.1. Anti-join tương đương NOT EXISTS

~~~sql
SELECT
    o.tenant_id,o.order_id,
    o.customer_id,o.customer_key
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
WHERE o.customer_key IS NOT NULL
  AND p.customer_id IS NULL
ORDER BY o.tenant_id,o.order_id;
~~~

Kết quả cũng là **O003, O014, O017**, tương đương câu `NOT EXISTS` ở `7.1`.

Vì `dq_orphan_customer_ref.customer_id` là **NOT NULL**, điều kiện `p.customer_id IS NULL` **chỉ đúng với hàng do LEFT JOIN tạo ra khi không có match**. Nếu dùng một cột parent nullable, một row parent **có match nhưng cột ấy NULL** có thể bị nhầm là orphan.

### 8.2. Anti-join theo ngày hiệu lực

~~~sql
SELECT
    o.tenant_id,o.order_id,
    o.customer_key,o.business_date
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
 AND p.customer_status='ACTIVE'
 AND p.valid_from<=o.business_date
 AND (
   p.valid_to IS NULL
   OR o.business_date<p.valid_to
 )
WHERE o.customer_key IS NOT NULL
  AND p.customer_id IS NULL
ORDER BY o.tenant_id,o.order_id;
~~~

Trả cùng sáu orders như `7.2`. **Predicate status/time phải ở `ON`** khi muốn biết “không có parent thỏa toàn bộ điều kiện”, không đặt tùy tiện ở `WHERE`.

### 8.3. Đặt predicate vào WHERE có thể phá outer join

Sai:

~~~sql
-- CỐ Ý SAI: p.status ở WHERE loại các NULL-extended rows.
SELECT o.order_id
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
WHERE p.customer_status='ACTIVE'
  AND p.customer_id IS NULL;
~~~

Với unmatched rows, `p.customer_status` là SQL NULL; `NULL='ACTIVE'` là UNKNOWN, bị loại khỏi `WHERE`. Query có thể trả **0 rows** dù thực tế có orphan.

Đúng: đặt `p.customer_status='ACTIVE'` vào `ON`, còn `p.customer_id IS NULL` trong `WHERE`. Cũng cần đưa điều kiện hiệu lực ngày vào `ON` nếu đang kiểm **active-at-as-of**.

### 8.4. Khi nào NOT EXISTS dễ đọc hơn?

Nếu chỉ cần danh sách orphan, `NOT EXISTS` thường diễn đạt đúng **anti-semi join** và không cần chọn cột cha để kiểm NULL. Trong PostgreSQL, planner có thể tối ưu cả hai cú pháp thành **anti join** tùy thống kê, predicates và query plan; **không có bảo đảm NOT EXISTS luôn nhanh hơn LEFT JOIN**. Chọn cú pháp đúng/ngữ nghĩa trước, sau đó đo `EXPLAIN` trên workload thực.

## 9. Những bẫy NULL và NOT IN

SQL sử dụng **ba giá trị logic**: TRUE, FALSE và UNKNOWN. Trong điều kiện `WHERE`, chỉ TRUE được giữ lại.

### 9.1. So sánh với NULL

~~~sql
SELECT
    NULL = NULL AS equality_unknown,
    NULL IS NULL AS is_null_true,
    '' IS NULL AS empty_is_null_false,
    NULLIF(btrim('   '),'') IS NULL
        AS blank_normalizes_to_null_true;
~~~

Kết quả: `equality_unknown` là NULL (UNKNOWN), `is_null_true` TRUE, `empty_is_null_false` FALSE, `blank_normalizes_to_null_true` TRUE.

**Không dùng `customer_id = NULL`**; phải dùng `IS NULL`. Cần xem xét cả blank/padding/case/Unicode theo chính sách biểu diễn dữ liệu của domain.

### 9.2. NOT IN với NULL bên phải

~~~sql
SELECT
    'C999' NOT IN ('C001',NULL::TEXT)
        AS unsafe_not_in;
~~~

Kết quả là **NULL/UNKNOWN**, không phải TRUE. Vì `C999` không bằng `C001` nhưng phép so với NULL là UNKNOWN, phép `NOT IN` không xác nhận điều kiện TRUE. Đặt biểu thức đó trong `WHERE` sẽ không chọn dòng C999 dù nó không có trong danh sách known IDs.

Bảng reference chính của bài có `customer_id NOT NULL`, nên ví dụ này mô phỏng **một subquery hoặc staging source có giá trị NULL**, không khẳng định parent table đã vi phạm constraint. Trong pipeline, `UNION`, `LEFT JOIN`, mapping hoặc source chưa chuẩn hóa có thể đưa NULL vào tập `IN`.

### 9.3. NOT EXISTS an toàn hơn về sự hiện diện NULL bên trong

~~~sql
SELECT 'C999' AS customer_id
WHERE NOT EXISTS (
    SELECT 1
    FROM (
      VALUES ('C001'::TEXT),(NULL::TEXT)
    ) AS p(customer_id)
    WHERE p.customer_id='C999'
);
~~~

Query trả **C999**. `NOT EXISTS` kiểm số row matching trong subquery, không bị một row khác có NULL biến toàn bộ phép phủ định thành UNKNOWN.

**Nhưng `NOT EXISTS` không tự chuẩn hóa khóa NULL của con.** Nếu `o.customer_key=NULL`, predicate `p.customer_id=o.customer_key` không match và `NOT EXISTS` sẽ TRUE, nên phải **tách completeness trước khi gắn nhãn orphan**.

### 9.4. NOT IN trên khóa ghép còn khó hơn

Với composite `(tenant_id,customer_id)`, row-value comparisons cũng chịu logic NULL và có thể khiến người đọc khó kiểm chứng nếu dữ liệu có nulls hoặc keys bị normalize. Khuyến nghị thực hành: **`NOT EXISTS` với từng cột equality rõ ràng**, hoặc `LEFT JOIN` với `ON` đủ các thành phần, rồi kiểm cột PK cha NOT NULL.


## 10. Phân loại bằng một LEFT JOIN LATERAL với số candidate

Một `NOT EXISTS` trả lời **có/không có match**. Để phân biệt lý do mất match và phát hiện **nhiều parent hợp lệ**, cần đếm từng lớp candidates:

1. Có bao nhiêu row parent cùng `(snapshot,tenant,customer_key)` **bất kể status/time**?
2. Trong đó bao nhiêu row có **valid interval chứa business date**?
3. Trong đó bao nhiêu row vừa hợp lệ theo ngày vừa có **status ACTIVE**?
4. Control của reference snapshot có **CLOSED và EXHAUSTIVE** không?

### 10.1. View phân loại đúng một dòng cho mỗi Order eligible

~~~sql
CREATE TEMP VIEW dq_orphan_classified AS
SELECT
    o.tenant_id,o.order_id,o.source_snapshot_id,
    o.business_date,o.customer_id,o.customer_key,
    c.snapshot_id AS reference_snapshot_id,
    c.is_closed,c.is_exhaustive,
    stats.any_ref_rows,
    stats.effective_ref_rows,
    stats.active_ref_rows,
    CASE
      WHEN o.customer_key IS NULL
        THEN 'MISSING_CHILD_KEY'
      WHEN c.is_closed IS DISTINCT FROM TRUE
        OR c.is_exhaustive IS DISTINCT FROM TRUE
        THEN 'UNKNOWN_REFERENCE_NOT_READY'
      WHEN stats.any_ref_rows=0
        THEN 'ORPHAN_NO_PARENT'
      WHEN stats.effective_ref_rows=0
        THEN 'PARENT_NOT_EFFECTIVE'
      WHEN stats.active_ref_rows=0
        THEN 'PARENT_INACTIVE'
      WHEN stats.active_ref_rows=1
        THEN 'PASS'
      ELSE 'AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
    END AS outcome
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_ref_control AS c
  ON c.snapshot_id='MDM-20261210-01'
 AND c.tenant_id=o.tenant_id
LEFT JOIN LATERAL (
    SELECT
      COUNT(*) AS any_ref_rows,
      COUNT(*) FILTER (
        WHERE p.valid_from<=o.business_date
          AND (
            p.valid_to IS NULL
            OR o.business_date<p.valid_to
          )
      ) AS effective_ref_rows,
      COUNT(*) FILTER (
        WHERE p.customer_status='ACTIVE'
          AND p.valid_from<=o.business_date
          AND (
            p.valid_to IS NULL
            OR o.business_date<p.valid_to
          )
      ) AS active_ref_rows
    FROM dq_orphan_customer_ref AS p
    WHERE p.snapshot_id='MDM-20261210-01'
      AND p.tenant_id=o.tenant_id
      AND p.customer_id=o.customer_key
) AS stats ON TRUE;
~~~

**LATERAL** cho phép subquery nhìn thấy `o.business_date`, `o.tenant_id` và `o.customer_key` của Order bên ngoài. Vì subquery là một aggregate `COUNT(*)` không `GROUP BY`, nó trả **một row thống kê**, kể cả khi không tìm được parent. Nhờ vậy **không nhân số Order** dù bảng cha có nhiều SCD2 versions.

**Ưu tiên của CASE là một quyết định nghiệp vụ:**

- Đầu tiên: thiếu child key → lỗi completeness có thể xác nhận ngay từ dữ liệu con.
- Tiếp: parent key nonblank nhưng nguồn không đủ evidence → UNKNOWN, không gán absent giả.
- Sau khi reference sẵn sàng: không có bất kỳ row cùng key → orphan vật lý.
- Có row nhưng không hiệu lực → temporal failure.
- Có row hiệu lực nhưng không ACTIVE → inactive failure.
- Đúng một ACTIVE row → PASS.
- Nhiều ACTIVE rows → ambiguity/conflict.

Trong một contract khác, trạng thái INACTIVE **có thể là hợp lệ** cho một đơn lịch sử; khi đó phải đổi **policy/semantic predicate** và version hóa kết quả, không âm thầm đổi `CASE`.

### 10.2. Kết quả chi tiết

~~~sql
SELECT
    tenant_id,order_id,customer_key,business_date,
    any_ref_rows,effective_ref_rows,active_ref_rows,
    outcome
FROM dq_orphan_classified
ORDER BY tenant_id,order_id;
~~~

Các hàng đáng chú ý:

| Order | Physical refs | Effective refs | ACTIVE effective refs | Outcome |
|---|---:|---:|---:|---|
| O003 | 0 | 0 | 0 | ORPHAN_NO_PARENT |
| O004 | 0 | 0 | 0 | MISSING_CHILD_KEY |
| O005 | 0 | 0 | 0 | MISSING_CHILD_KEY |
| O006 | 1 | 0 | 0 | PARENT_NOT_EFFECTIVE |
| O007 | 2 | 0 | 0 | PARENT_NOT_EFFECTIVE |
| O008 | 2 | 1 | 1 | PASS |
| O009 | 1 | 1 | 0 | PARENT_INACTIVE |
| O010 | 2 | 2 | 2 | AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS |
| O014 | 0 | 0 | 0 | ORPHAN_NO_PARENT |
| O017 | 0 | 0 | 0 | ORPHAN_NO_PARENT |

**Ở O004/O005**, `any_ref_rows=0` chỉ là kết quả đếm vật lý từ predicate có `customer_key=NULL`; **outcome phải là thiếu khóa**, không phải ORPHAN_NO_PARENT. Đây là lý do check `customer_key IS NULL` đứng trước các điều kiện candidate count.

### 10.3. Bảng tổng hợp từ ledger

~~~sql
SELECT outcome,COUNT(*) AS order_count
FROM dq_orphan_classified
GROUP BY outcome
ORDER BY outcome;
~~~

Kỳ vọng:

~~~text
AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS   1
MISSING_CHILD_KEY                   2
ORPHAN_NO_PARENT                    3
PARENT_INACTIVE                     1
PARENT_NOT_EFFECTIVE                2
PASS                                8
~~~

**Tổng luôn bằng 17**, không bằng số physical parent rows, không bằng số dòng của raw join.

## 11. Những phép nối dễ khiến tỷ lệ sai

### 11.1. INNER JOIN che orphan

~~~sql
-- Query này KHÔNG phải báo cáo orphan.
SELECT o.order_id,p.customer_id
FROM dq_orphan_scope AS o
JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key;
~~~

Những Order không tìm được Customer bị loại. Đồng thời, O007 và O008 nối ra **hai rows mỗi đơn** vì C004 có hai SCD2 versions; O010 nối ra hai rows vì C006 overlap. Vì vậy **row count của join không phải số đơn hợp lệ**.

### 11.2. LEFT JOIN physical SCD2 cũng có thể nhân rows

~~~sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT (o.tenant_id,o.order_id))
      AS distinct_orders
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key;
~~~

Bộ ví dụ cho **20 joined rows nhưng chỉ có 17 distinct orders**:

- O007/C004 tăng thêm 1 dòng.
- O008/C004 tăng thêm 1 dòng.
- O010/C006 tăng thêm 1 dòng.
- Các Order còn lại vẫn tính một row (match hoặc null-extended).

Nếu tính KPI bằng `COUNT(*)` trên bảng này, mẫu số bị phóng đại, còn các số lượng lỗi theo bản ghi cũng có thể bị nhân. Giải pháp là xác định **entity grain** và đếm/nhóm đúng khóa, hoặc dùng `NOT EXISTS`/`LATERAL aggregate` thay vì join trực tiếp khi chỉ cần tồn tại.

### 11.3. Join thiếu tenant có thể biến mồ côi thành PASS giả

~~~sql
-- CỐ Ý SAI: bỏ tenant_id trong predicate.
SELECT o.tenant_id,o.order_id,o.customer_key,
       p.tenant_id AS false_parent_tenant
FROM dq_orphan_scope AS o
JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.customer_id=o.customer_key
WHERE o.order_id='O014';
~~~

Kỳ vọng có dòng `O014/T1/C009` nối **sai** sang `p.tenant_id='T2'`. Trong hệ thật còn có thể cần ghép `source_system`, `identity_namespace`, `region` hoặc `business_version` để xác định đúng parent authority scope.

### 11.4. Kiểm riêng các khóa có mặt ở tenant khác

~~~sql
SELECT
    o.tenant_id AS order_tenant,
    o.order_id,o.customer_key,
    p.tenant_id AS reference_tenant
FROM dq_orphan_scope AS o
JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.customer_id=o.customer_key
 AND p.tenant_id<>o.tenant_id
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_orphan_customer_ref AS scoped
      WHERE scoped.snapshot_id='MDM-20261210-01'
        AND scoped.tenant_id=o.tenant_id
        AND scoped.customer_id=o.customer_key
  )
ORDER BY o.order_id;
~~~

Fixture trả **O014** với reference tenant **T2**. Không tự suy “đơn O014 phải được chuyển sang T2”; đó là nghi vấn sai ID namespace hoặc sai mapping, cần xác minh với source owner và authority.

### 11.5. Một parent match không chứng minh uniqueness

~~~sql
SELECT
    o.order_id,
    COUNT(p.customer_id) AS eligible_active_parents
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
 AND p.customer_status='ACTIVE'
 AND p.valid_from<=o.business_date
 AND (
   p.valid_to IS NULL
   OR o.business_date<p.valid_to
 )
WHERE o.customer_key IS NOT NULL
GROUP BY o.order_id
HAVING COUNT(p.customer_id)>1;
~~~

Kết quả **O010, count=2**. `COUNT(p.customer_id)` chỉ đếm rows có parent ID (không đếm null-extended unmatched), trong khi `COUNT(*)` trên `LEFT JOIN` sẽ bằng ít nhất 1 ngay cả khi không match. Với nhiều tenant có thể trùng `order_id`, phải `GROUP BY o.tenant_id,o.order_id`; trong fixture Order IDs tình cờ duy nhất, nhưng production không dựa vào đó.

### 11.6. COUNT(DISTINCT) không sửa được mọi vấn đề

`COUNT(DISTINCT order_id)` có thể tránh một số lần nhân do SCD2, nhưng vẫn không giải quyết:

- Nối sai tenant và sai nguồn authority.
- Phân loại trạng thái ACTIVE/INACTIVE.
- Khoảng thời gian chồng lấn cần **báo conflict**, không chỉ dedupe.
- Một order đã nhận hai lần do raw retry nhưng có **mismatch payload**.
- Bản ghi thiếu khóa `NULL` cần completeness finding khác orphan.
- Trùng Order ID giữa tenants hoặc business versions.

**Sửa logic trước, dùng DISTINCT sau khi biết đúng grain.**

## 12. Chiều thời gian: hiệu lực SCD2, bản sửa và dữ liệu đến muộn

Một parent có thể tồn tại hôm nay nhưng chưa tồn tại vào business date lịch sử; hoặc hôm nay đã INACTIVE nhưng khi đơn được tạo thì ACTIVE. Vì vậy phải định nghĩa **as-of semantics**:

\[
\mathrm{validFrom}\leq t <\mathrm{validTo},
\]

với `validTo = NULL` là không có upper bound.

### 12.1. Kiểm khoảng hiệu lực chồng lấn

~~~sql
SELECT
    a.snapshot_id,a.tenant_id,a.customer_id,
    a.valid_from AS from_a,a.valid_to AS to_a,
    b.valid_from AS from_b,b.valid_to AS to_b
FROM dq_orphan_customer_ref AS a
JOIN dq_orphan_customer_ref AS b
  ON a.snapshot_id=b.snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.customer_id=b.customer_id
 AND a.valid_from<b.valid_from
 AND daterange(a.valid_from,a.valid_to,'[)')
     && daterange(b.valid_from,b.valid_to,'[)')
WHERE a.customer_status='ACTIVE'
  AND b.customer_status='ACTIVE'
ORDER BY a.tenant_id,a.customer_id;
~~~

Kỳ vọng phát hiện **hai ACTIVE phiên bản C006 bị overlap** (trả **một cặp**, không đếm hai chiều đối xứng). Hai bản C004 **không overlap**; có khoảng trống, nhưng khoảng trống **không thể được phát hiện chỉ bằng phép kiểm overlap**.

Trong hệ có hai rows cùng `valid_from`, primary key mẫu ngăn cùng snapshot/tenant/id/from bị lặp. Nếu production cho phép nhiều versions có cùng start nhưng khác `recorded_time`, phải có **bitemporal policy** và cách phân biệt superseded row, không dùng `LIMIT 1` tùy ý.

### 12.2. Tìm khoảng trống giữa các phiên bản hiệu lực

~~~sql
WITH ordered AS (
    SELECT
      tenant_id,customer_id,valid_from,valid_to,
      LEAD(valid_from) OVER (
        PARTITION BY snapshot_id,tenant_id,customer_id
        ORDER BY valid_from
      ) AS next_valid_from
    FROM dq_orphan_customer_ref
    WHERE snapshot_id='MDM-20261210-01'
)
SELECT
    tenant_id,customer_id,
    valid_to AS gap_from,
    next_valid_from AS gap_to_exclusive
FROM ordered
WHERE valid_to IS NOT NULL
  AND next_valid_from IS NOT NULL
  AND valid_to<next_valid_from;
~~~

Fixture phát hiện **C004/T1 có gap từ 2026-12-05 đến trước 2026-12-07**. `O007` có business date 06/12 trong gap. Lưu ý: việc có gap **chưa chắc là lỗi** nếu chính sách cho phép một entity không có hồ sơ hợp lệ trong giai đoạn ấy; đây là lý do cần authority/policy quyết định.

### 12.3. Bitemporal và correction

Hai thời gian khác nhau:

- **Valid/business time:** bản Customer có hiệu lực về nghiệp vụ khi nào.
- **System/recorded time:** phiên bản đó được hệ thống biết hoặc công bố khi nào.

Một correction hôm nay có thể ghi lại valid period của tháng trước. Muốn tái lập báo cáo đã phát hành ở thời điểm cũ, cần **reference snapshot ID** và đôi khi phải xét cả recorded-time. Dùng bảng master current một cách tùy tiện cho lịch sử sẽ làm KPI orphan thay đổi mà không có source-order changes.

### 12.4. Không tự gọi parent inactive là orphan vật lý

C005/T1 có row tại MDM snapshot nhưng trạng thái INACTIVE. Vì hợp đồng ví dụ yêu cầu ACTIVE tại business date, O009 **không có eligible ACTIVE parent**; tuy nhiên đây là **PARENT_INACTIVE**, không phải `ORPHAN_NO_PARENT`. Nếu cần thống kê “ID hoàn toàn không có trên master” để gửi team identity mapping, chỉ tính ba `ORPHAN_NO_PARENT` chứ không gộp thêm C005.


## 13. Chỉ số orphan: tử số, mẫu số và độ phủ

Các tỷ lệ dưới đây tính trên **17 Order CONFIRMED** trong nguồn đã chốt, không tính trên số dòng của phép nối SCD2. Nhãn KPI phải chỉ rõ “parent tồn tại vật lý” hay “parent ACTIVE hợp lệ tại business date”.

### 13.1. Tính counters đúng một row mỗi Order

~~~sql
WITH counts AS (
  SELECT
    COUNT(*) AS eligible_n,
    COUNT(*) FILTER (
      WHERE customer_key IS NOT NULL
    ) AS populated_n,
    COUNT(*) FILTER (
      WHERE outcome='MISSING_CHILD_KEY'
    ) AS missing_child_n,
    COUNT(*) FILTER (
      WHERE outcome='PASS'
    ) AS passed_n,
    COUNT(*) FILTER (
      WHERE outcome='ORPHAN_NO_PARENT'
    ) AS orphan_n,
    COUNT(*) FILTER (
      WHERE outcome='PARENT_NOT_EFFECTIVE'
    ) AS ineffective_n,
    COUNT(*) FILTER (
      WHERE outcome='PARENT_INACTIVE'
    ) AS inactive_n,
    COUNT(*) FILTER (
      WHERE outcome='AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
    ) AS ambiguous_n,
    COUNT(*) FILTER (
      WHERE outcome='UNKNOWN_REFERENCE_NOT_READY'
    ) AS unknown_n
  FROM dq_orphan_classified
)
SELECT
  eligible_n,populated_n,missing_child_n,
  passed_n,orphan_n,ineffective_n,inactive_n,
  ambiguous_n,unknown_n,
  ROUND(
    100.0*populated_n/NULLIF(eligible_n,0),2
  ) AS child_key_presence_pct,
  ROUND(
    100.0*orphan_n/NULLIF(populated_n,0),2
  ) AS strict_orphan_among_populated_pct,
  ROUND(
    100.0*(orphan_n+ineffective_n+inactive_n)
    /NULLIF(populated_n,0),2
  ) AS no_active_parent_pct,
  CASE WHEN unknown_n>0 THEN NULL
    ELSE ROUND(
      100.0*passed_n/NULLIF(populated_n,0),2
    )
  END AS unique_active_parent_among_populated_pct,
  CASE WHEN unknown_n>0 THEN NULL
    ELSE ROUND(
      100.0*passed_n/NULLIF(eligible_n,0),2
    )
  END AS verified_reference_across_eligible_pct
FROM counts;
~~~

Kết quả theo fixture:

| Chỉ số | Tử số | Mẫu số | Giá trị |
|---|---:|---:|---:|
| Tổng Order eligible | 17 | — | **17** |
| Khóa con nonblank | 15 | 17 | **88,24%** |
| Khóa con NULL/blank | 2 | 17 | **11,76%** |
| **Strict orphan: không có parent row** | 3 | 15 populated | **20,00%** |
| **Không có ACTIVE parent đúng ngày** | 6 | 15 populated | **40,00%** |
| Có hơn một ACTIVE parent | 1 | 15 populated | **6,67%** |
| **Đúng một ACTIVE parent / populated** | 8 | 15 populated | **53,33%** |
| Đúng một ACTIVE parent / eligible | 8 | 17 | **47,06%** |

**Không gọi 8/17 là Customer ID completeness**: đây là điều kiện mạnh hơn bao gồm có ID và xác minh reference đúng tenant, time và uniqueness. `3/15` (parent hoàn toàn không có) khác `6/15` (không có parent ACTIVE đúng as-of).

### 13.2. Phân tích theo tenant

~~~sql
SELECT
  tenant_id,
  COUNT(*) AS eligible_n,
  COUNT(*) FILTER (WHERE outcome='PASS') AS passed_n,
  COUNT(*) FILTER (
    WHERE outcome='ORPHAN_NO_PARENT'
  ) AS strict_orphan_n,
  COUNT(*) FILTER (
    WHERE outcome='MISSING_CHILD_KEY'
  ) AS missing_child_n,
  COUNT(*) FILTER (
    WHERE outcome IN (
      'PARENT_NOT_EFFECTIVE','PARENT_INACTIVE'
    )
  ) AS time_or_status_n,
  COUNT(*) FILTER (
    WHERE outcome='AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
  ) AS ambiguous_n
FROM dq_orphan_classified
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

| Tenant | Eligible | PASS | Orphan | Missing child key | Not effective/inactive | Ambiguous |
|---|---:|---:|---:|---:|---:|---:|
| T1 | 14 | 6 | 2 | 2 | 3 | 1 |
| T2 | 3 | 2 | 1 | 0 | 0 | 0 |
| **Tổng** | **17** | **8** | **3** | **2** | **3** | **1** |

Khi gộp tenant/source/cohort, tính **tổng tử số chia tổng mẫu số**, không lấy average đơn giản các tỷ lệ khi denominator khác nhau.

### 13.3. Tách phát hiện để chuyển đúng chủ sở hữu

~~~sql
SELECT
  tenant_id,order_id,customer_id,
  business_date,outcome
FROM dq_orphan_classified
WHERE outcome<>'PASS'
ORDER BY tenant_id,order_id;
~~~

Trả **9 Order cần điều tra**, nhưng không phải chín orphan vật lý. Mỗi type có owner và hành động khác: producer sửa child key; MDM owner sửa namespace/identity mapping; effective-time steward phân giải gap; business owner duyệt inactive semantics; reference owner xử lý overlap.

### 13.4. Sổ evidence cho mỗi evaluation

Một finding cần:

~~~text
evaluation_id, run_id, rule_id, rule_policy_version
tenant_id, order_id, source_snapshot_id, business_date
raw_customer_id, normalized_customer_key
reference_snapshot_id, reference_authority_id
reference_closed, reference_exhaustive
physical_candidate_count, effective_candidate_count
active_candidate_count, outcome, reason_code
evaluated_at, query_build_id, execution_status
source_owner, reference_owner, incident_id
correction_generation, superseded_result_id
~~~

Không dùng finding từ một snapshot cũ như kết quả FINAL của phiên hiện tại mà không kiểm version/as-of/lineage.


## 14. Reference chưa chốt: UNKNOWN, không phải orphan

`NOT EXISTS` trên một bảng MDM đang thiếu partition có thể trả “không có parent” dù parent thực tế tồn tại. Khi chưa chứng minh nguồn đã **CLOSED và EXHAUSTIVE trong đúng scope**, kết luận âm phải có trạng thái **UNKNOWN_REFERENCE_NOT_READY**.

### 14.1. Thử mô phỏng MDM T1 chưa hoàn chỉnh

Đoạn này chỉ thay đổi một **TEMP control** bên trong transaction và rollback về trạng thái ban đầu:

~~~sql
BEGIN;

UPDATE dq_orphan_ref_control
SET is_exhaustive=FALSE
WHERE snapshot_id='MDM-20261210-01'
  AND tenant_id='T1';

SELECT tenant_id,outcome,COUNT(*) AS order_n
FROM dq_orphan_classified
GROUP BY tenant_id,outcome
ORDER BY tenant_id,outcome;

ROLLBACK;
~~~

Trong transaction:

- T1 có **14 eligible**; hai bản **O004/O005 MISSING_CHILD_KEY** vẫn được phát hiện từ dữ liệu con.
- **12 Order T1 có customer key nonblank** trở thành **UNKNOWN_REFERENCE_NOT_READY**, không còn được kết luận PASS/ORPHAN/INACTIVE/AMBIGUOUS trong lần đánh giá chưa đủ nguồn.
- T2 không bị ảnh hưởng: **2 PASS, 1 ORPHAN_NO_PARENT**.
- Sau `ROLLBACK`, fixture trở lại trạng thái ban đầu.

**Không gán 12 Order T1 là orphan** khi snapshot T1 chưa đầy đủ. Nếu business cần kiểm reference trước khi publish, phải HOLD hoặc PROVISIONAL theo policy và chờ source-close/re-evaluation.

### 14.2. Checklist readiness của nguồn chuẩn

| Điều kiện | Câu hỏi |
|---|---|
| Authority | MDM có quyền xác minh customer identity theo tenant/namespace? |
| Snapshot completeness | Mọi shards/partitions của tenant đã đến đủ? |
| Closed/source watermark | Publisher có chứng cứ không còn thiếu dữ liệu trong kỳ? |
| Effective-time history | Snapshot có đủ bản lịch sử cho orders backfill? |
| Reference health | Không outage, replication gap hoặc timeout gây thiếu kết quả? |
| Uniqueness | Không có conflicting effective records chưa phân xử? |
| Mapping | Identity mapping across systems đã được phê duyệt? |
| Consumer eligibility | Orders/statuses thuộc đúng scope hợp đồng? |
| Evaluation execution | SQL thực sự hoàn tất, không timeout/resource exhausted? |
| Version consistency | Source/ref snapshot và rule policy tương thích? |

**Không có row trong một snapshot incomplete chỉ chứng minh “chưa quan sát thấy parent”**, không chứng minh “Customer không tồn tại”. Đây là ranh giới giữa data quality và **độ tin cậy đo lường**.

### 14.3. Source snapshot cũng cần ổn định

Một order đến muộn làm đổi denominator; một reference correction làm đổi match tại cùng business date. Vì vậy phải pin **source snapshot, reference snapshot, rule version, evaluation generation và publication version**. Khi đánh giá lại, giữ bản cũ và công bố thay đổi cùng reason/impact; không ghi đè im lặng số liệu lịch sử.

## 15. Kiểm uniqueness: EXISTS chưa đủ để bảo đảm một parent

### 15.1. Parent ACTIVE overlap

~~~sql
SELECT
  tenant_id,order_id,customer_key,
  active_ref_rows
FROM dq_orphan_classified
WHERE active_ref_rows>1
ORDER BY tenant_id,order_id;
~~~

Kết quả **O010**, active count=2. `EXISTS` của O010 là TRUE, nhưng quan hệ nghiệp vụ cần **đúng một** parent hợp lệ, nên phải có `AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS`.

### 15.2. LIMIT 1 có thể che lỗi

~~~sql
-- CỐ Ý SAI: chọn tùy ý latest version
-- không giải quyết overlap thực sự.
SELECT o.order_id,p.customer_id,p.valid_from
FROM dq_orphan_scope AS o
JOIN LATERAL (
  SELECT r.customer_id,r.valid_from
  FROM dq_orphan_customer_ref AS r
  WHERE r.snapshot_id='MDM-20261210-01'
    AND r.tenant_id=o.tenant_id
    AND r.customer_id=o.customer_key
  ORDER BY r.valid_from DESC
  LIMIT 1
) AS p ON TRUE
WHERE o.order_id='O010';
~~~

Một row được chọn không chứng minh **đó là nguồn sự thật duy nhất**. Nếu nghiệp vụ có policy supersession/priority, cần owner duyệt, lưu version và evidence của resolution. Không tự biến conflict thành PASS bằng cách chọn row đầu hoặc cuối.

### 15.3. Ràng buộc phòng overlap trong hệ thống nguồn

PostgreSQL có thể dùng **range exclusion constraints** với GiST và các kiểu operator phù hợp để ngăn overlapping ACTIVE intervals theo tenant/customer. Triển khai cần DBA review, có thể cần `btree_gist` và làm sạch dữ liệu trước. **Không áp constraint này lên fixture**, vì ví dụ cố tình tạo C006 overlap để dạy phát hiện xung đột.

### 15.4. Đếm affected orders, không nhân evidence rows

O010 có hai parent candidates, nhưng vẫn là **một Order ảnh hưởng**. Sổ findings có thể chứa hai linked reference records để điều tra; KPI `affected_order_count` phải đếm đúng `(tenant_id,order_id)`, không tự nhân thành hai lỗi nguồn.

## 16. FOREIGN KEY phòng ngừa và anti-join phát hiện

### 16.1. Ràng buộc database hỗ trợ trong một số mô hình

Nếu có bảng identity ổn định với khóa unique `(tenant_id,customer_id)` trong cùng database, có thể phòng orphan tại write time:

~~~sql
-- DDL THAM KHẢO cho một schema riêng,
-- không chạy trên fixture SCD2 của bài.
CREATE TABLE customer_identity_example (
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id,customer_id)
);

CREATE TABLE order_fk_example (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id,order_id),
    FOREIGN KEY (tenant_id,customer_id)
      REFERENCES customer_identity_example(
        tenant_id,customer_id
      )
);
~~~

Với `customer_id NOT NULL`, khóa được yêu cầu. Nếu cho nullable child key, `FOREIGN KEY` thông thường (MATCH SIMPLE) có thể **bỏ qua kiểm** khi thành phần khóa tham chiếu là NULL; cần một policy completeness/NOT NULL riêng. `MATCH FULL` xử lý partially-null composite keys theo quy tắc khác, nhưng vẫn không tự chứng minh parent ACTIVE hợp lệ tại business date.

### 16.2. Khi FOREIGN KEY không đủ

- Parent ở một database/service khác, không thể tạo FK xuyên hệ đáng tin.
- Input đến theo thứ tự không đồng bộ: child có trước parent tạm thời.
- Master SCD2 có nhiều rows cho cùng identity, không thể FK thường vào cặp tenant/ID nếu không unique.
- Parent hết hiệu lực sau khi child được tạo; static FK không tự kiểm as-of business time.
- Parent soft-deleted/inactive nhưng vẫn còn physical row.
- Dữ liệu tải từ CSV/data lake không giữ constraint của database.
- Các historical snapshots có corrections và versioning khác live tables.
- Policy yêu cầu **exactly one ACTIVE reference**, không chỉ physical existence.

Khi ấy vẫn cần `NOT EXISTS`/anti-join và **reference health + valid-time checks** để giám sát. Constraint và audit SQL **bổ sung**, không thay nhau.

### 16.3. Thực thi FK không chứng minh accuracy

Một `customer_id=C001` có thể hợp lệ theo FK nhưng bị gán nhầm khách hàng thực. FK xác minh **consistency với bảng reference đã chỉ định**, không xác minh **sự thật bên ngoài**. Muốn accuracy cần nguồn chứng cứ nghiệp vụ độc lập, ví dụ hồ sơ xác minh, ledger có thẩm quyền hoặc quy trình đối soát identity.

## 17. Hiệu năng anti-join trên dữ liệu lớn

Với hàng trăm triệu child rows và parent SCD2 lớn, query đúng nhưng quá nặng cũng có thể làm pipeline DQ quá hạn. Cần bảo vệ tài nguyên nhưng không được “giảm tải” bằng cách bỏ những records khó kiểm.

### 17.1. Khóa và chỉ mục theo predicate

Bảng parent fixture có primary key:

~~~sql
PRIMARY KEY (
  snapshot_id,tenant_id,customer_id,valid_from
)
~~~

PostgreSQL thường tạo B-tree index phục vụ việc lookup theo các cột đầu `(snapshot_id,tenant_id,customer_id)`. Với bảng nguồn thực cần xác minh query plan, độ chọn lọc, distribution và index maintenance. Không tạo index trùng hệt primary key chỉ vì một bài hướng dẫn.

Nếu consumer thường lọc:

~~~sql
WHERE source_snapshot_id = '...'
  AND order_status = 'CONFIRMED'
  AND tenant_id IN ('T1','T2')
~~~

có thể cân nhắc index theo **source_snapshot_id,order_status,tenant_id** trên child hoặc partition pruning theo tenant/date, nhưng phải xét write amplification và DBA policy.

### 17.2. Đọc kế hoạch thực thi

~~~sql
EXPLAIN (VERBOSE, COSTS)
SELECT o.tenant_id,o.order_id
FROM dq_orphan_scope AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM dq_orphan_customer_ref AS p
    WHERE p.snapshot_id='MDM-20261210-01'
      AND p.tenant_id=o.tenant_id
      AND p.customer_id=o.customer_key
  );
~~~

Planner có thể dùng **Hash Anti Join**, **Nested Loop Anti Join** hoặc kế hoạch tương đương tùy thống kê và dữ liệu. Không nên khẳng định `NOT EXISTS` luôn nhanh hơn `LEFT JOIN`; hai cách có thể được tối ưu giống nhau. Kiểm estimate rows, join keys, filters, scans và memory/temp spill.

**Không chạy `EXPLAIN (ANALYZE, BUFFERS)` vô điều kiện trên production**: `ANALYZE` thực thi query. Chỉ dùng khi đã đánh giá chi phí và có môi trường/scope được phép.

### 17.3. Tối ưu trước khi tăng timeout

1. Khoanh scope source/tenant/date bằng manifest và partition pruning.
2. Chỉ lấy cột khóa cần thiết; tránh `SELECT *` từ parent kích thước lớn.
3. Có index phục vụ join keys/filters, kiểm datatype/collation thống nhất.
4. Không bọc cột parent indexed trong hàm làm mất khả năng index nếu không có expression index/policy.
5. Chuẩn hóa khóa vào staging/materialized normalized column đã được duyệt thay vì tính tốn ở mỗi lần join.
6. Tránh ép `DATE` sang `TEXT` trong predicate thời gian.
7. Dùng `NOT EXISTS` để không nhân rows nếu chỉ cần anti-match.
8. Dùng `LATERAL` counts khi thật sự cần phân loại 0/1/nhiều; cân nhắc preaggregation nếu volume rất lớn.
9. Chia batch, dùng incremental keys và giữ change-log để giảm full rescan.
10. Đo P95/P99, CPU, IOPS, buffer/cache, temp bytes, pool wait và timeout rate.
11. Giới hạn worker concurrency/backpressure để DQ không chiếm hết tài nguyên OLTP.
12. Giữ query timeout và evaluation outcome khi không thể hoàn thành, không biến timeout thành orphan hoặc PASS.

### 17.4. Anti-join cần đúng dữ liệu trước khi nhanh

Nếu bỏ tenant để query nhanh hơn, kết quả có thể **false PASS** như O014. Nếu bỏ effective-time predicate, O006/O007/O009 có thể bị báo đã có parent hợp lệ. Một query cực nhanh nhưng sai ngữ nghĩa không tạo giá trị DATA_QUALITY.


## 18. SQL regression: kiểm đúng key set, các trường hợp biên và số liệu

Một bộ golden tests phải phát hiện khi người sửa SQL vô tình bỏ tenant, đảo phép so thời gian, chuyển predicate từ ON sang WHERE hoặc nhân dòng do SCD2.

### 18.1. So hai tập kết quả của NOT EXISTS và LEFT JOIN

~~~sql
WITH anti_exists AS (
    SELECT o.tenant_id,o.order_id
    FROM dq_orphan_scope AS o
    WHERE o.customer_key IS NOT NULL
      AND NOT EXISTS (
        SELECT 1
        FROM dq_orphan_customer_ref AS p
        WHERE p.snapshot_id='MDM-20261210-01'
          AND p.tenant_id=o.tenant_id
          AND p.customer_id=o.customer_key
      )
),
anti_left AS (
    SELECT o.tenant_id,o.order_id
    FROM dq_orphan_scope AS o
    LEFT JOIN dq_orphan_customer_ref AS p
      ON p.snapshot_id='MDM-20261210-01'
     AND p.tenant_id=o.tenant_id
     AND p.customer_id=o.customer_key
    WHERE o.customer_key IS NOT NULL
      AND p.customer_id IS NULL
),
only_exists AS (
    SELECT * FROM anti_exists
    EXCEPT
    SELECT * FROM anti_left
),
only_left AS (
    SELECT * FROM anti_left
    EXCEPT
    SELECT * FROM anti_exists
)
SELECT 'EXISTS_ONLY' AS mismatch_type,*
FROM only_exists
UNION ALL
SELECT 'LEFT_ONLY',*
FROM only_left;
~~~

**Kỳ vọng 0 rows**. `EXCEPT` kiểm khác biệt **tập logical keys**, không thay sổ lineage/finding gốc. Cần test tương đương với full ACTIVE-as-of predicate nếu hỗ trợ cả hai implementation trong production.

### 18.2. Golden assertion cho 17 Order và 20 raw join rows

~~~sql
DO $audit$
DECLARE
    n_total INTEGER;
    n_pass INTEGER;
    n_orphan INTEGER;
    n_missing INTEGER;
    n_ineffective INTEGER;
    n_inactive INTEGER;
    n_ambiguous INTEGER;
    n_unknown INTEGER;
    n_joined INTEGER;
BEGIN
    SELECT
      COUNT(*),
      COUNT(*) FILTER (WHERE outcome='PASS'),
      COUNT(*) FILTER (
        WHERE outcome='ORPHAN_NO_PARENT'
      ),
      COUNT(*) FILTER (
        WHERE outcome='MISSING_CHILD_KEY'
      ),
      COUNT(*) FILTER (
        WHERE outcome='PARENT_NOT_EFFECTIVE'
      ),
      COUNT(*) FILTER (
        WHERE outcome='PARENT_INACTIVE'
      ),
      COUNT(*) FILTER (
        WHERE outcome='AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
      ),
      COUNT(*) FILTER (
        WHERE outcome='UNKNOWN_REFERENCE_NOT_READY'
      )
    INTO
      n_total,n_pass,n_orphan,n_missing,
      n_ineffective,n_inactive,n_ambiguous,n_unknown
    FROM dq_orphan_classified;

    SELECT COUNT(*) INTO n_joined
    FROM dq_orphan_scope AS o
    LEFT JOIN dq_orphan_customer_ref AS p
      ON p.snapshot_id='MDM-20261210-01'
     AND p.tenant_id=o.tenant_id
     AND p.customer_id=o.customer_key;

    IF n_total<>17 OR n_pass<>8 OR n_orphan<>3
       OR n_missing<>2 OR n_ineffective<>2
       OR n_inactive<>1 OR n_ambiguous<>1
       OR n_unknown<>0 OR n_joined<>20 THEN
        RAISE EXCEPTION
          'Orphan fixture changed: %/%/%/%/%/%/%/%/%',
          n_total,n_pass,n_orphan,n_missing,
          n_ineffective,n_inactive,n_ambiguous,
          n_unknown,n_joined;
    END IF;

    IF NOT EXISTS (
      SELECT 1 FROM dq_orphan_classified
      WHERE tenant_id='T1' AND order_id='O014'
        AND outcome='ORPHAN_NO_PARENT'
    ) THEN
      RAISE EXCEPTION
        'Cross-tenant false match at O014';
    END IF;

    IF NOT EXISTS (
      SELECT 1 FROM dq_orphan_classified
      WHERE tenant_id='T1' AND order_id='O010'
        AND active_ref_rows=2
        AND outcome='AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS'
    ) THEN
      RAISE EXCEPTION
        'Overlapping parent versions hidden';
    END IF;
END
$audit$;
~~~

Các hằng trên chỉ dành cho **golden fixture**. Với production, expected population phải lấy từ source manifest và rule catalog đúng scope, không hardcode con số mục tiêu để báo cáo luôn đẹp.

### 18.3. Kiểm ngoài phạm vi và row inflation

~~~sql
SELECT order_id,order_status,customer_id
FROM dq_orphan_orders
WHERE order_status<>'CONFIRMED'
ORDER BY order_id;
~~~

Trả **O018 CANCELLED C999** và **O019 DRAFT NULL**: không đưa vào 17 eligible Order của policy ví dụ.

~~~sql
SELECT
    COUNT(*) AS physical_join_rows,
    COUNT(DISTINCT (o.tenant_id,o.order_id))
      AS distinct_logical_orders
FROM dq_orphan_scope AS o
LEFT JOIN dq_orphan_customer_ref AS p
  ON p.snapshot_id='MDM-20261210-01'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key;
~~~

Kỳ vọng **20 physical rows / 17 logical orders**. Chỉ dùng `DISTINCT` sau khi biết đang đếm đúng grain; không dùng nó để che SCD2 overlap chưa giải quyết.


## 19. Từ anti-join đến pipeline: phát hiện, sửa và giám sát

Một query phát hiện orphan chỉ là một control trong vòng đời dữ liệu. Chương trình DATA_QUALITY cần vừa thu thập **bằng chứng của lỗi**, vừa kiểm khả năng hoàn tất công việc, xử lý bản ghi lỗi và theo dõi khôi phục.

~~~mermaid
flowchart TD
 A["Orders manifest/source snapshot"] --> C["Eligible keys + normalize"]
 B["Authoritative MDM CLOSED + SCD2"] --> D["Reference candidates"]
 C --> E["NOT EXISTS + temporal match counts"]
 D --> E
 E --> F["PASS / missing / ineffective / conflict / unknown"]
 F --> G["Evidence ledger + metric versions"]
 G --> H{"Blocking defect or unknown?"}
 H -- "Có" --> I["Hold / quarantine / incident"]
 H -- "Không" --> J["Publish certified metrics"]
 I --> K["Approved source/MDM correction"]
 K --> L["Versioned replay + re-evaluation"]
 L --> E
~~~

### 19.1. Chủ sở hữu của từng loại finding

| Finding | Bên có thể sửa nguyên nhân | Điều kiện đóng |
|---|---|---|
| MISSING_CHILD_KEY | Order producer/owner | Có ID hợp lệ và revalidation |
| ORPHAN_NO_PARENT | Producer mapping hoặc MDM owner | Có authoritative identity hoặc sửa ID |
| PARENT_NOT_EFFECTIVE | MDM validity owner/data steward | Valid-time được xác minh và approved |
| PARENT_INACTIVE | Business owner của status policy | Active semantics/exception được duyệt |
| AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS | MDM owner | Giải quyết overlap, đúng một bản hiệu lực |
| UNKNOWN_REFERENCE_NOT_READY | MDM publication/platform owner | Source-close và re-evaluation |
| CHECK_TIMEOUT | DQ runner/DB resource owner | Rerun đủ kết quả, không gán data FAIL |
| STALE_RESULT | DQ publication owner | Đúng snapshot/version và publication |

**Không chuyển cả chín Order có outcome khác PASS tới MDM với yêu cầu “tạo mới Customer”.** O004/O005 cần sửa child field; O010 cần giải quyết overlap; O006/O007 cần xem valid-time; O009 có parent inactive; O003/O014/O017 cần xác minh authority và source mapping.

### 19.2. Child đến trước parent trong pipeline bất đồng bộ

Một Order có thể đến trước CDC event của Customer. Nếu reference watermark chưa chốt, cần `PENDING_REFERENCE`/`UNKNOWN` và re-evaluate sau grace period thay vì tạo orphan FINAL ngay.

~~~text
10:00  Order O003 -> C999 được nhận
10:01  Cache MDM chưa thấy C999, watermark còn mở
10:03  CDC event C999 xuất hiện trong luồng tham chiếu
10:05  MDM publisher đóng partition/watermark
~~~

Nếu C999 là identity có hiệu lực tại business date và source authoritative xác nhận, run sau 10:05 có thể PASS. Nếu không có trong snapshot đã chốt và đủ dữ liệu, mới có chứng cứ để kết luận strict orphan.

### 19.3. Corrective action phải có version và idempotency

- Source Order sửa C999 → C007: tạo **correction version/event**, không sửa raw lịch sử không dấu vết.
- MDM bổ sung identity/hiệu lực: giữ **valid time và recorded time** cho báo cáo cũ.
- Re-evaluate theo **run/generation mới** và liên kết kết quả trước.
- Không tạo nhiều tickets trùng nhau mỗi lần cùng một orphan được quét lại.
- Nếu đã publish KPI, có **restate policy** và consumer notification.
- Không mặc định dùng current MDM để chấm lịch sử mà không pin reference snapshot.

### 19.4. HOLD, PROVISIONAL và retry

- **HOLD/QUARANTINE:** giao dịch quan trọng cần reference đúng mà có missing/ambiguous parent hoặc master chưa kiểm chứng.
- **PROVISIONAL:** consumer phân tích chấp nhận dữ liệu có ngoại lệ theo policy, phải nêu rõ coverage và giới hạn dùng.
- **DEFER:** profiling/diagnostic không critical, có owner và deadline hoàn thành.
- **RETRY:** lỗi transient của reference service, có backoff, idempotency và deadline.
- **CONTINUE_WITH_EXCEPTION:** ngoại lệ được duyệt, có thời hạn/scope, không tự đánh dấu data PASS.

Một trường hợp được phê duyệt ngoại lệ **không tự làm dữ liệu trở thành đúng**. Finding phải giữ exception ID, owner, lý do, thời hiệu lực và bằng chứng closure.


## 20. Java 17: tái lập phân loại orphan và kiểm tra temporal reference

Ví dụ `OrphanDetectionDemo.java` dùng **Java 17 JDK chuẩn**, không cần JDBC hoặc thư viện bên ngoài. Nó thực hiện cùng một logic với `dq_orphan_classified`:

1. Giữ raw Order và chỉ chọn 17 đơn `CONFIRMED`.
2. Chuẩn hóa `customer_id` theo policy đơn giản của fixture.
3. Ghép parent đúng `snapshot_id, tenant_id, customer_id`.
4. Đếm physical, effective và ACTIVE effective candidates.
5. Giữ trạng thái thiếu child key riêng.
6. Nếu reference không closed/exhaustive, trả UNKNOWN cho các Order có key.
7. Phân loại orphan vật lý, hết hiệu lực, inactive, ambiguity và PASS.
8. Kiểm assertions của fixture; không gán tùy ý một parent khi match nhiều.

### 20.1. Mã nguồn đầy đủ

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class OrphanDetectionDemo {

    static final String ORDER_SNAPSHOT =
        "ORD-20261210-01";
    static final String REFERENCE_SNAPSHOT =
        "MDM-20261210-01";

    record Order(
        String tenant,
        String orderId,
        String sourceSnapshot,
        LocalDate businessDate,
        String orderStatus,
        String rawCustomerId
    ) {}

    record CustomerVersion(
        String referenceSnapshot,
        String tenant,
        String customerId,
        LocalDate validFrom,
        LocalDate validTo,
        String customerStatus
    ) {
        boolean effectiveAt(LocalDate businessDate) {
            return !validFrom.isAfter(businessDate)
                && (validTo==null
                    || businessDate.isBefore(validTo));
        }

        boolean activeAt(LocalDate businessDate) {
            return effectiveAt(businessDate)
                && "ACTIVE".equals(customerStatus);
        }
    }

    record ReferenceHealth(
        String tenant,
        boolean closed,
        boolean exhaustive
    ) {
        boolean ready() {
            return closed && exhaustive;
        }
    }

    enum Outcome {
        PASS,
        ORPHAN_NO_PARENT,
        MISSING_CHILD_KEY,
        PARENT_NOT_EFFECTIVE,
        PARENT_INACTIVE,
        AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS,
        UNKNOWN_REFERENCE_NOT_READY
    }

    record Evaluation(
        Order order,
        String normalizedCustomerId,
        int physicalParents,
        int effectiveParents,
        int activeParents,
        Outcome outcome
    ) {}

    static Order order(
        String tenant,String id,String date,
        String status,String customerId
    ) {
        return new Order(
            tenant,id,ORDER_SNAPSHOT,
            LocalDate.parse(date),status,customerId);
    }

    static CustomerVersion parent(
        String tenant,String customer,
        String from,String to,String status
    ) {
        return new CustomerVersion(
            REFERENCE_SNAPSHOT,tenant,customer,
            LocalDate.parse(from),
            to==null?null:LocalDate.parse(to),
            status
        );
    }

    static List<Order> orders() {
        return List.of(
            order("T1","O001","2026-12-09","CONFIRMED","C001"),
            order("T1","O002","2026-12-09","CONFIRMED","C002"),
            order("T1","O003","2026-12-09","CONFIRMED","C999"),
            order("T1","O004","2026-12-09","CONFIRMED",null),
            order("T1","O005","2026-12-09","CONFIRMED","   "),
            order("T1","O006","2026-12-09","CONFIRMED","C003"),
            order("T1","O007","2026-12-06","CONFIRMED","C004"),
            order("T1","O008","2026-12-09","CONFIRMED","C004"),
            order("T1","O009","2026-12-09","CONFIRMED","C005"),
            order("T1","O010","2026-12-09","CONFIRMED","C006"),
            order("T1","O011","2026-12-09","CONFIRMED","C007"),
            order("T1","O012","2026-12-09","CONFIRMED","C008"),
            order("T1","O013","2026-11-20","CONFIRMED","C001"),
            order("T1","O014","2026-12-09","CONFIRMED","C009"),
            order("T2","O015","2026-12-09","CONFIRMED","C001"),
            order("T2","O016","2026-12-09","CONFIRMED","C002"),
            order("T2","O017","2026-12-09","CONFIRMED","C888"),
            order("T1","O018","2026-12-09","CANCELLED","C999"),
            order("T2","O019","2026-12-09","DRAFT",null)
        );
    }

    static List<CustomerVersion> parents() {
        return List.of(
            parent("T1","C001","2026-01-01",null,"ACTIVE"),
            parent("T1","C002","2026-01-01",null,"ACTIVE"),
            parent(
                "T1","C003","2026-01-01",
                "2026-12-01","ACTIVE"),
            parent(
                "T1","C004","2026-01-01",
                "2026-12-05","ACTIVE"),
            parent("T1","C004","2026-12-07",null,"ACTIVE"),
            parent("T1","C005","2026-01-01",null,"INACTIVE"),
            parent(
                "T1","C006","2026-01-01",
                "2026-12-31","ACTIVE"),
            parent("T1","C006","2026-12-01",null,"ACTIVE"),
            parent("T1","C007","2026-01-01",null,"ACTIVE"),
            parent("T1","C008","2026-01-01",null,"ACTIVE"),
            parent("T2","C001","2026-01-01",null,"ACTIVE"),
            parent("T2","C002","2026-01-01",null,"ACTIVE"),
            parent("T2","C009","2026-01-01",null,"ACTIVE")
        );
    }

    static Map<String,ReferenceHealth> closedReferences() {
        return Map.of(
            "T1",new ReferenceHealth("T1",true,true),
            "T2",new ReferenceHealth("T2",true,true)
        );
    }

    static String normalized(String raw) {
        if (raw==null) {
            return null;
        }

        // Only ASCII whitespace cases in the golden fixture.
        // Production must use a shared Unicode ID policy.
        String trimmed=raw.trim();
        return trimmed.isEmpty()?null:trimmed;
    }

    static List<Evaluation> classify(
        List<Order> allOrders,
        List<CustomerVersion> reference,
        Map<String,ReferenceHealth> health
    ) {
        List<Evaluation> output=new ArrayList<>();

        for (Order o : allOrders) {
            if (!ORDER_SNAPSHOT.equals(o.sourceSnapshot())
                || !"CONFIRMED".equals(o.orderStatus())
                || !(o.tenant().equals("T1")
                    || o.tenant().equals("T2"))) {
                continue;
            }

            String key=normalized(o.rawCustomerId());
            int physical=0,effective=0,active=0;

            if (key!=null) {
                for (CustomerVersion p : reference) {
                    if (!REFERENCE_SNAPSHOT.equals(
                            p.referenceSnapshot())
                        || !p.tenant().equals(o.tenant())
                        || !p.customerId().equals(key)) {
                        continue;
                    }

                    physical++;

                    if (p.effectiveAt(o.businessDate())) {
                        effective++;

                        if (p.activeAt(o.businessDate())) {
                            active++;
                        }
                    }
                }
            }

            ReferenceHealth status=health.get(o.tenant());
            Outcome outcome;

            if (key==null) {
                outcome=Outcome.MISSING_CHILD_KEY;
            } else if (status==null || !status.ready()) {
                outcome=Outcome.UNKNOWN_REFERENCE_NOT_READY;
            } else if (physical==0) {
                outcome=Outcome.ORPHAN_NO_PARENT;
            } else if (effective==0) {
                outcome=Outcome.PARENT_NOT_EFFECTIVE;
            } else if (active==0) {
                outcome=Outcome.PARENT_INACTIVE;
            } else if (active==1) {
                outcome=Outcome.PASS;
            } else {
                outcome=Outcome.AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS;
            }

            output.add(new Evaluation(
                o,key,physical,effective,active,outcome));
        }

        return List.copyOf(output);
    }

    static Map<Outcome,Integer> countOutcomes(
        List<Evaluation> evaluated
    ) {
        Map<Outcome,Integer> counts =
            new EnumMap<>(Outcome.class);

        for (Outcome outcome : Outcome.values()) {
            counts.put(outcome,0);
        }

        for (Evaluation e : evaluated) {
            counts.merge(e.outcome(),1,Integer::sum);
        }

        return counts;
    }

    static void require(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+" expected="+expected+
                " actual="+actual);
        }
    }

    static void requireOutcome(
        Map<String,Evaluation> byId,
        String id,Outcome expected
    ) {
        Evaluation actual=byId.get(id);
        if (actual==null || actual.outcome()!=expected) {
            throw new AssertionError(
                "Wrong outcome for "+id+": "+actual);
        }
    }

    static String pct(int numerator,int denominator) {
        if (denominator==0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            )
            .toPlainString()+"%";
    }


    public static void main(String[] args) {
        List<Order> source=orders();
        List<CustomerVersion> reference=parents();
        Map<String,ReferenceHealth> ready=closedReferences();

        List<Evaluation> results=
            classify(source,reference,ready);
        Map<Outcome,Integer> counts=countOutcomes(results);

        Map<String,Evaluation> byId=new LinkedHashMap<>();

        int populated=0;
        for (Evaluation e : results) {
            if (e.normalizedCustomerId()!=null) {
                populated++;
            }
            if (byId.putIfAbsent(
                e.order().orderId(),e)!=null) {
                throw new IllegalStateException(
                    "Duplicate Order in fixture");
            }
        }

        int pass=counts.get(Outcome.PASS);
        int orphan=counts.get(Outcome.ORPHAN_NO_PARENT);
        int missing=counts.get(Outcome.MISSING_CHILD_KEY);
        int ineffective=counts.get(
            Outcome.PARENT_NOT_EFFECTIVE);
        int inactive=counts.get(Outcome.PARENT_INACTIVE);
        int ambiguous=counts.get(
            Outcome.AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS);
        int unknown=counts.get(
            Outcome.UNKNOWN_REFERENCE_NOT_READY);
        int noActive=orphan+ineffective+inactive;

        require(source.size(),19,"source rows");
        require(reference.size(),13,"physical MDM rows");
        require(results.size(),17,"eligible orders");
        require(populated,15,"nonblank child keys");
        require(pass,8,"PASS");
        require(orphan,3,"strict orphan");
        require(missing,2,"missing child key");
        require(ineffective,2,"not effective");
        require(inactive,1,"inactive");
        require(ambiguous,1,"multiple active parents");
        require(unknown,0,"unknown reference");
        require(noActive,6,"no active parent");
        require(
            pass+orphan+missing+ineffective
              +inactive+ambiguous+unknown,
            results.size(),"classification conservation");

        requireOutcome(
            byId,"O003",Outcome.ORPHAN_NO_PARENT);
        requireOutcome(
            byId,"O004",Outcome.MISSING_CHILD_KEY);
        requireOutcome(
            byId,"O005",Outcome.MISSING_CHILD_KEY);
        requireOutcome(
            byId,"O006",Outcome.PARENT_NOT_EFFECTIVE);
        requireOutcome(
            byId,"O007",Outcome.PARENT_NOT_EFFECTIVE);
        requireOutcome(
            byId,"O008",Outcome.PASS);
        requireOutcome(
            byId,"O009",Outcome.PARENT_INACTIVE);
        requireOutcome(
            byId,"O010",
            Outcome.AMBIGUOUS_MULTIPLE_ACTIVE_PARENTS);
        requireOutcome(
            byId,"O014",Outcome.ORPHAN_NO_PARENT);
        requireOutcome(
            byId,"O015",Outcome.PASS);
        requireOutcome(
            byId,"O017",Outcome.ORPHAN_NO_PARENT);

        require(
            byId.get("O008").physicalParents(),2,
            "O008 SCD2 physical rows");
        require(
            byId.get("O008").activeParents(),1,
            "O008 effective active row");
        require(
            byId.get("O007").effectiveParents(),0,
            "O007 gap at 2026-12-06");
        require(
            byId.get("O010").activeParents(),2,
            "O010 overlapping active refs");
        require(
            byId.get("O014").physicalParents(),0,
            "O014 no parent in T1");

        if (byId.containsKey("O018")
            || byId.containsKey("O019")) {
            throw new AssertionError(
                "Out-of-scope orders leaked");
        }

        System.out.printf(Locale.ROOT,
            "orders_all=%d parents=%d eligible=%d "+
            "populated=%d missing_child=%d%n",
            source.size(),reference.size(),
            results.size(),populated,missing);

        System.out.printf(Locale.ROOT,
            "PASS=%d ORPHAN_NO_PARENT=%d "+
            "PARENT_NOT_EFFECTIVE=%d PARENT_INACTIVE=%d "+
            "AMBIGUOUS=%d UNKNOWN=%d%n",
            pass,orphan,ineffective,inactive,
            ambiguous,unknown);

        System.out.printf(Locale.ROOT,
            "key_presence=%d/%d=%s "+
            "strict_orphan=%d/%d=%s "+
            "no_active=%d/%d=%s%n",
            populated,results.size(),
            pct(populated,results.size()),
            orphan,populated,pct(orphan,populated),
            noActive,populated,pct(noActive,populated));

        System.out.printf(Locale.ROOT,
            "unique_active_populated=%d/%d=%s "+
            "verified_across_eligible=%d/%d=%s%n",
            pass,populated,pct(pass,populated),
            pass,results.size(),pct(pass,results.size()));

        // Source T1 becomes incomplete: do not infer
        // orphan, PASS or ambiguous from partial master.
        Map<String,ReferenceHealth> notReady=
            new HashMap<>(ready);
        notReady.put(
            "T1",new ReferenceHealth("T1",true,false));

        List<Evaluation> uncertain=
            classify(source,reference,notReady);
        Map<Outcome,Integer> afterOutage=
            countOutcomes(uncertain);

        require(
            afterOutage.get(
                Outcome.UNKNOWN_REFERENCE_NOT_READY),
            12,"T1 nonblank keys become UNKNOWN");
        require(
            afterOutage.get(
                Outcome.MISSING_CHILD_KEY),
            2,"child completeness remains visible");
        require(
            afterOutage.get(Outcome.PASS),
            2,"T2 pass unaffected");
        require(
            afterOutage.get(Outcome.ORPHAN_NO_PARENT),
            1,"T2 orphan unaffected");
    }
}
~~~

### 20.2. Kết quả kỳ vọng từ Java

~~~text
orders_all=19 parents=13 eligible=17 populated=15 missing_child=2
PASS=8 ORPHAN_NO_PARENT=3 PARENT_NOT_EFFECTIVE=2 PARENT_INACTIVE=1 AMBIGUOUS=1 UNKNOWN=0
key_presence=15/17=88.24% strict_orphan=3/15=20.00% no_active=6/15=40.00%
unique_active_populated=8/15=53.33% verified_across_eligible=8/17=47.06%
~~~

Các assertions sau cùng không có output trên màn hình khi PASS; chúng chứng minh logic policy của fixture **trong trường hợp mô phỏng T1 reference incomplete**: 12 Orders nonblank của T1 chuyển thành UNKNOWN, hai missing child key ở T1 vẫn hiện, T2 có hai PASS và một orphan không đổi.

### 20.3. So sánh logic với SQL và giới hạn production

- `List<Order>` và `List<CustomerVersion>` mô phỏng các source snapshots; chương trình **không truy cập MDM thực** và không xác nhận tình trạng `CLOSED` từ publisher thật.
- `String.trim()` (Java) và `btrim()` (PostgreSQL) **không hoàn toàn tương đương với mọi Unicode whitespace**. Fixture dùng duy nhất dấu cách ASCII; production phải chọn normalization chung và thêm golden Unicode tests.
- `LocalDate` biểu diễn ngày nghiệp vụ với valid interval **[from,to)**, không phải `Instant` timestamp; với event thời gian trong ngày cần as-of timestamp/tz policy.
- Query SQL dùng primary key trên order identity; Java demo dùng map theo `orderId` vì 19 IDs tình cờ không trùng tenant. Production phải key theo **(tenant,orderId,version)** để tránh đụng ID giữa tenants.
- `REFERENCE_SNAPSHOT` được pin, không tự dùng record mới nhất để nâng KPI PASS.
- `activeParents>1` được phân loại conflict, không chọn một parent.
- Các tỷ số gắn với denominator rõ, không gộp parent physical rows vào affected Order count.
- Java là **minh họa thuật toán độc lập**, không phải bộ kiểm thử integration chạy cùng PostgreSQL; các câu lệnh và code chưa được thực thi trong bước viết bài STEP 4.

## 21. Kiểm parity giữa hai công nghệ

Khi triển khai thật, cần chạy SQL và Java trên **cùng immutable source/reference snapshot và rule policy** rồi so:

| Kiểm tra | PostgreSQL | Java 17 | Điều kiện PASS |
|---|---|---|---|
| Eligible child keys | `dq_orphan_scope` | `classify` filters | Cùng 17 logical orders |
| Raw child key normalization | `NULLIF(btrim(...),'')` | `normalized(...)` | Cùng NULL/blank outcomes |
| Parent authority scope | Snapshot+tenant join | Matching snapshot+tenant | Cùng candidate set |
| Temporal interval | `valid_from≤date<valid_to` | `effectiveAt` | Cùng intervals |
| ACTIVE status | `status='ACTIVE'` | `activeAt` | Cùng semantics |
| Number of parents | LATERAL counts | Count loop | Cùng 0/1/2 |
| Outcome taxonomy | CASE in view | Outcome enum | Cùng classification |
| Metrics | COUNT FILTER | EnumMap counters | Cùng numerators/denominators |
| Reference health | Control rows | ReferenceHealth | UNKNOWN khi incomplete |
| Cross-tenant collision | O014 T1/C009 | O014 assert physical=0 | Không false PASS |
| Duplicate SCD2 | O010 active=2 | O010 assert active=2 | Không che conflict |

Đừng chỉ so một tỷ lệ cuối cùng. Hai chương trình có thể trả **8/17** giống nhau do sai lệch **bù trừ** ở nhiều Order. Cần so **tập khóa, reason codes, parent candidate counts, version, source/ref readiness và evidence**.


## 22. Trường hợp nâng cao: khóa ghép, soft delete và dữ liệu phân cấp

Các tình huống thực tế phức tạp hơn một `orders.customer_id` liên kết một bảng `customers`. Cần xác định **đúng grain của từng quan hệ** trước khi áp anti-join.

### 22.1. Khóa ghép có nhiều thuộc tính bắt buộc

Một `order_line` có thể tham chiếu Product bằng `(tenant_id,catalog_id,product_code)`. Nếu bỏ `catalog_id`, một SKU giống tên ở catalog khác sẽ tạo false PASS.

~~~sql
-- Schema giả định, không phải bảng TEMP fixture.
SELECT
    l.tenant_id,l.order_id,l.line_no,
    l.catalog_id,l.product_code
FROM order_lines AS l
WHERE l.product_code IS NOT NULL
  AND l.catalog_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM product_catalog AS p
      WHERE p.tenant_id=l.tenant_id
        AND p.catalog_id=l.catalog_id
        AND p.product_code=l.product_code
  );
~~~

Nếu `catalog_id IS NULL` hoặc `product_code IS NULL`, phải có **missing composite key finding** riêng. Không coi `NOT EXISTS` trên một phần NULL là bằng chứng product không tồn tại.

### 22.2. Soft deletion và parent status

Bảng Customer có row `deleted_at` nhưng row ấy chưa bị xóa vật lý. `NOT EXISTS` chỉ kiểm ID sẽ PASS dù parent đã bị soft-deleted, nếu không thêm policy:

~~~sql
AND p.deleted_at IS NULL
~~~

Tuy nhiên có thể có đơn lịch sử trước khi Customer bị xóa. Chính sách **as-of** phải quyết định liệu status/deletion hiện tại có hiệu lực hồi tố hay không. Không thêm điều kiện `deleted_at IS NULL` tùy tiện cho mọi historical validation.

### 22.3. Quan hệ tự tham chiếu và cây phân cấp

Một `category.parent_category_id` có thể tham chiếu chính bảng Category. Anti-join phát hiện node có parent ID nhưng không có parent row; nó **không** tự phát hiện:

- Node tham chiếu chính nó.
- Chu trình A → B → C → A.
- Độ sâu bất thường.
- Hai node cùng business identity nhưng khác physical IDs.
- Node có parent nhưng ở tenant/namespace khác.

Để phát hiện cycle cần recursive CTE/graph traversal với quản lý visited nodes, không thể thay bằng một `NOT EXISTS` đơn giản.

### 22.4. Một con có nhiều tham chiếu trong JSON/array

Một Order chứa nhiều `participants[*].customer_id`. Khi mở rộng array, grain trở thành `(order_id,json_path_or_array_index)`. Nếu chỉ đếm `DISTINCT order_id`, nhiều orphan ở các thành viên khác nhau có thể bị che; nếu đếm tất cả array elements làm “số orders bị lỗi”, lại bị nhân.

~~~sql
-- Schema giả định.
WITH references AS (
    SELECT
      o.tenant_id,o.order_id,
      member.ordinality AS participant_position,
      NULLIF(
        btrim(member.value->>'customer_id'),''
      ) AS customer_key
    FROM order_payloads AS o
    CROSS JOIN LATERAL jsonb_array_elements(
      o.participants_json
    ) WITH ORDINALITY AS member(value,ordinality)
)
SELECT
    r.tenant_id,r.order_id,
    r.participant_position,r.customer_key
FROM references AS r
WHERE r.customer_key IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM customer_identity AS p
    WHERE p.tenant_id=r.tenant_id
      AND p.customer_id=r.customer_key
  );
~~~

Đây chỉ là ví dụ cách xác định **reference edge grain**; cần kiểm JSON type/null/missing field và source schema trước khi gọi hàm JSON. Một empty array có thể là **missing required participants**, không tạo một orphan edge.

### 22.5. Polymorphic reference

Một `source_entity_id` có thể trỏ Customer hoặc Supplier tùy `source_entity_type`. Phải dùng **đúng bảng/namespace theo type**, hoặc union một reference registry có `entity_type` là phần khóa. Nối mọi ID vào bảng Customer có thể báo false orphan cho Supplier hoặc false PASS khi hai loại dùng ID giống nhau.

### 22.6. Quan hệ nhiều–nhiều và bridge tables

Ở `order_product_bridge`, mỗi row bridge là một **link**. Có thể có:
- Product orphan nhưng Order hợp lệ.
- Order orphan nhưng Product hợp lệ.
- Cả hai missing.
- Duplicate bridge row.

Cần kiểm từng cạnh, không chỉ tổng hợp một nhãn `orphan`. **Affected Order**, **affected bridge links** và **number of missing parent keys** là ba KPI khác nhau.

### 22.7. Không đồng nhất orphan với lỗi chính xác thực tế

Một Customer ID có parent ACTIVE trong MDM có thể vẫn thuộc người khác do source order nhập sai ID. `NOT EXISTS` không phát hiện nhầm người **nếu ID được chọn có tồn tại**. Đây là giới hạn của kiểm **referential integrity**, cần kiểm accuracy bằng authority/evidence nghiệp vụ độc lập.

## 23. Sai lầm SQL thường gặp và biện pháp phòng ngừa

| Sai lầm | Hậu quả | Cách phòng |
|---|---|---|
| Dùng `INNER JOIN` để liệt kê orphan | Bản không match biến mất | `NOT EXISTS` hoặc anti LEFT JOIN |
| `NOT IN` khi bên phải có NULL | Kết quả UNKNOWN, bỏ sót orphan | `NOT EXISTS` hoặc chứng minh RHS non-NULL |
| `customer_id = NULL` | Không tìm được NULL | `IS NULL` và normalized key |
| NULL child bị gộp với missing parent | Đổ lỗi sai cho MDM | Kiểm completeness trước |
| Chỉ kiểm format/regex | `C999` vẫn có thể không tồn tại | Existence + authority |
| Nối Customer không có tenant | False PASS cross-tenant O014 | Ghép khóa composite |
| Nối không có source/namespace | False parent ở hệ khác | Authority scope đầy đủ |
| Bỏ time predicate | PASS dù parent expired/gap | Valid-time as-of join |
| Dùng master current cho lịch sử | Sai reports/reprocessing | Pin snapshot, as-of, recorded-time |
| Lấy `LIMIT 1` để giải SCD2 overlap | Che conflict O010 | Đếm eligible refs, steward resolve |
| Chỉ dùng `EXISTS` để chứng minh N:1 | Không phát hiện 2 ACTIVE rows | `COUNT=1` cho uniqueness |
| `p.status` ở WHERE sau LEFT JOIN | Outer join thành inner/filter | Đặt match predicates vào ON |
| Kiểm `p.nullable_field IS NULL` | Row có match vẫn bị gắn orphan | Kiểm PK parent NOT NULL |
| `COUNT(*)` sau LEFT JOIN SCD2 | 20 rows thay vì 17 orders | Đếm đúng grain/candidate aggregate |
| `COUNT(*)` parent thay cho `COUNT(p.pk)` | Null-extended row cũng được đếm | Count cột PK NOT NULL |
| Dùng `DISTINCT` để giấu mọi duplicate | Mất chứng cứ SCD2 conflict | Phân loại 0/1/nhiều trước |
| Gộp thiếu key con và inactive parent | Khắc phục sai team | Reason codes phân biệt |
| Bỏ scope status CONFIRMED | DRAFT/CANCELLED làm lệch KPI | Policy applicability |
| MDM chưa closed vẫn chấm orphan FINAL | False orphan do lag | Snapshot readiness gate |
| Không kiểm snapshot version | Kết quả không tái lập | Pin source/ref version |
| So 17 orders với 13 physical MDM rows | Khác grain | Dùng đúng mẫu số |
| Chạy anti-join full table không index | I/O và timeout | Index/partition/capacity review |
| Tăng timeout thay sửa JOIN sai | Query vẫn sai, tốn thêm tải | Semantics rồi performance |
| Sample 1% rồi báo full orphan count | Sai phạm vi đo | Đánh dấu sampled/estimated |
| Retry tạo nhiều findings same key | Nhân issue count | Idempotent evaluation key |
| Timeout query được báo PASS | Score đẹp giả | UNKNOWN và coverage monitoring |
| Sửa raw order để “xóa orphan” | Mất evidence/audit | Versioned correction |
| Dùng authority được sao từ cùng source | Circular accuracy verification | Kiểm reference provenance |
| Log toàn bộ Customer PII vào finding | Rủi ro bảo mật | Mask/token, least privilege |
| Không có owner và action khi phát hiện | KPI có nhưng lỗi tồn đọng | Steward/incident SLA |

### 23.1. Nguyên tắc kiểm tra hai tầng

Để một KPI orphan đáng tin, cần đồng thời:

- **Đúng phép đo:** anti-join/normalization/predicates/temporal matching chính xác.
- **Đúng bằng chứng:** source/reference snapshot có thẩm quyền, đủ độ phủ, rule execution hoàn tất, không conflict chưa xử lý.

Chỉ khi hai tầng đạt, mới nên công bố **certified orphan findings**. Nếu một tầng không đạt, cần báo **UNKNOWN, PROVISIONAL hoặc CHECK_ERROR** với lý do và owner.


## 24. Bài tập độc lập: Order – Customer đa tenant và SCD2

Một dịch vụ `ORDER_EDGE` có **16 Order rows** trong một source snapshot đã chốt, nhưng policy chỉ kiểm **14 Orders CONFIRMED**. Mỗi Order tham chiếu một Customer bằng `(tenant_id,customer_id)`. Hai tenants `T9` và `T8` có reference master snapshot `REF-20261210` đã **CLOSED/EXHAUSTIVE** cho cả hai tenants, trừ khi đề bài chỉ rõ thay giả định.

### 24.1. Bộ child Order để phân tích

| Order | Tenant | Status | Customer ID | Business date |
|---|---|---|---|---|
| Y01 | T9 | CONFIRMED | A01 | 2026-12-09 |
| Y02 | T9 | CONFIRMED | A99 | 2026-12-09 |
| Y03 | T9 | CONFIRMED | SQL NULL | 2026-12-09 |
| Y04 | T9 | CONFIRMED | ba dấu cách | 2026-12-09 |
| Y05 | T9 | CONFIRMED | A02 | 2026-12-09 |
| Y06 | T9 | CONFIRMED | A03 | 2026-12-09 |
| Y07 | T9 | CONFIRMED | A04 | 2026-12-09 |
| Y08 | T9 | CONFIRMED | A05 | 2026-12-06 |
| Y09 | T9 | CONFIRMED | A05 | 2026-12-09 |
| Y10 | T9 | CONFIRMED | A06 | 2026-12-09 |
| Y11 | T9 | CONFIRMED | A07 | 2026-12-09 |
| Y12 | T9 | CONFIRMED | A08 | 2026-12-09 |
| Y13 | T8 | CONFIRMED | A01 | 2026-12-09 |
| Y14 | T8 | CONFIRMED | A06 | 2026-12-09 |
| Y15 | T9 | DRAFT | A99 | 2026-12-09 |
| Y16 | T8 | CANCELLED | SQL NULL | 2026-12-09 |

### 24.2. Reference Customer có 11 physical versions

| Tenant / Customer | Valid from | Valid to (exclusive) | Status |
|---|---|---|---|
| T9 / A01 | 2026-01-01 | NULL | ACTIVE |
| T9 / A02 | 2026-01-01 | 2026-12-01 | ACTIVE |
| T9 / A03 | 2026-01-01 | NULL | INACTIVE |
| T9 / A04 | 2026-01-01 | 2026-12-31 | ACTIVE |
| T9 / A04 | 2026-12-01 | NULL | ACTIVE |
| T9 / A05 | 2026-01-01 | 2026-12-05 | ACTIVE |
| T9 / A05 | 2026-12-07 | NULL | ACTIVE |
| T9 / A07 | 2026-01-01 | NULL | ACTIVE |
| T9 / A08 | 2026-01-01 | NULL | ACTIVE |
| T8 / A01 | 2026-01-01 | NULL | ACTIVE |
| T8 / A06 | 2026-01-01 | NULL | ACTIVE |

Trong bài, một parent đủ điều kiện khi **đúng tenant + customer ID, ACTIVE, valid_from ≤ business_date < valid_to** (hoặc upper bound NULL). Kết luận **PASS** chỉ khi có **đúng một** parent đủ điều kiện. Missing child key và UNKNOWN reference readiness phải được phân loại trước khi gọi parent missing.

### 24.3. Câu hỏi lý thuyết và số liệu

1. Có bao nhiêu source Order rows? Có bao nhiêu Order eligible?
2. Grain của Order, parent identity và parent SCD2 physical row là gì?
3. Có bao nhiêu Customer reference physical rows? Bao nhiêu distinct `(tenant,customer_id)`?
4. Có bao nhiêu Order eligible có customer key NULL/blank?
5. Có bao nhiêu Order eligible có customer key nonblank?
6. Dùng `NOT EXISTS` kiểm physical parent đúng tenant, có bao nhiêu strict orphan? Liệt kê key.
7. Có bao nhiêu Order không có ACTIVE parent đúng business date? Liệt kê.
8. Có bao nhiêu Order có đúng một ACTIVE parent? Liệt kê.
9. Có bao nhiêu Order có nhiều ACTIVE parents? Chỉ rõ ID.
10. Có bao nhiêu Order có parent vật lý nhưng không hiệu lực tại business date?
11. Có bao nhiêu Order có parent đúng ngày nhưng INACTIVE?
12. Có bao nhiêu Order có Customer chỉ tồn tại ở tenant khác? Chỉ rõ trường hợp.
13. Giải thích khác biệt giữa Y08 và Y09 dù cùng tham chiếu A05.
14. Tại sao Y07 không xuất hiện trong anti-join active reference?
15. Tại sao Y03 và Y04 không nên nằm trong strict orphan rate?
16. Tính child key completeness trong eligible population.
17. Tính strict orphan among populated.
18. Tính no ACTIVE parent among populated.
19. Tính đúng một ACTIVE parent among populated.
20. Tính đúng một ACTIVE parent across all eligible Orders.
21. Tính ambiguous parent share trong populated Orders.
22. Nếu nối trái 14 eligible Order tới 11 physical Customer versions chỉ bằng tenant và ID, có bao nhiêu joined rows? Vì sao?
23. Có bao nhiêu PASS trong T9, T8?
24. Vì sao không lấy average đơn giản tỷ lệ PASS của T9 và T8 để ra toàn tập?
25. Nếu Y15/Y16 bị đưa vào eligible scope, mẫu số sẽ sai ra sao?
26. Nếu bỏ điều kiện tenant trong join, Y10 có thể bị phân loại sai như thế nào?
27. Nếu dùng `NOT IN` mà RHS có NULL, kết quả sẽ ra sao với Y02/A99?
28. Giải thích khi nào kiểm `p.pk IS NULL` sau LEFT JOIN là an toàn.
29. Nếu đặt `p.status='ACTIVE'` vào WHERE cùng `p.pk IS NULL`, query có vấn đề gì?
30. Nếu dùng `INNER JOIN`, các Orphans/missing keys sẽ được báo cáo như thế nào?

### 24.4. Câu hỏi SQL, vận hành và governance

31. Viết SQL phác thảo physical orphan dùng `NOT EXISTS` với khóa ghép và nonblank child.
32. Viết SQL tương đương dùng `LEFT JOIN ... IS NULL`.
33. Viết SQL lọc Order không có parent ACTIVE tại business date.
34. Viết SQL phát hiện parent intervals overlap theo tenant/ID.
35. Viết SQL đếm có bao nhiêu parent hợp lệ cho mỗi child mà không làm tăng số Order logical.
36. Viết SQL tách source missing key và missing parent bằng `CASE`.
37. Nếu reference T9 bị đánh dấu incomplete, bao nhiêu Order trở thành UNKNOWN, bao nhiêu vẫn MISSING_CHILD_KEY?
38. Khi T9 incomplete, T8 còn bao nhiêu PASS? Có được công bố global orphan rate FINAL không?
39. Giải thích tại sao dùng master snapshot ngày nay kiểm Order ngày 06/12 cần valid-time và possibly recorded-time.
40. Đề xuất một policy xử lý Y07 overlapping references, không dùng `LIMIT 1` tùy ý.
41. Khi Y02/A99 được MDM bổ sung sau kỳ chốt, cần lưu những version/evidence nào để restate KPI?
42. Nếu query anti-join quá chậm, hãy nêu tối thiểu năm biện pháp tối ưu mà không làm sai kết quả.
43. Nếu chỉ lấy mẫu 10% Orders để chạy anti-join, có được báo “đã xác minh 100% reference” không?
44. Tối thiểu 12 trường metadata cần lưu trong một finding để người khác tái lập.
45. Nêu các golden tests chống NULL trap, join sai tenant, SCD2 overlap, time-gap và source incomplete.
46. Nếu FK vật lý được bật nhưng Customer inactive, FK có bảo đảm rule active-at-date PASS không?
47. Ai chịu trách nhiệm sửa child ID, parent time/status và nguồn reference chưa chốt?
48. Làm sao tránh cùng một orphan tạo nhiều incidents trùng khi reprocess mỗi giờ?
49. Một bảng tham chiếu được dựng bằng `SELECT DISTINCT customer_id FROM orders` có đủ chứng minh Customer ID **chính xác** không?
50. Thiết kế checklist trước khi công bố orphan KPI cho nhiều consumer với nhu cầu nghiệp vụ khác nhau.

## 25. Đáp án bài tập: kết quả định lượng

### 25.1. Population, physical vs logical grain

**Câu 1.** Có **16** source rows, trong đó **14** thuộc `status=CONFIRMED` và do đó eligible. Y15 DRAFT, Y16 CANCELLED không được tính theo policy ví dụ.

**Câu 2.** Order grain là `(tenant_id,order_id)` trong một source snapshot. Parent identity grain là `(tenant_id,customer_id)`. Parent physical SCD2 grain là `(snapshot_id,tenant_id,customer_id,valid_from)`; có thể có nhiều rows cho một logical Customer ID.

**Câu 3.** Có **11 physical rows**; hai IDs T9/A04 và T9/A05 có hai versions mỗi ID. Vì vậy unique tenant+customer identities = **11−2=9**.

**Câu 4.** **Hai**: Y03 SQL NULL và Y04 toàn dấu cách.

**Câu 5.** **12** nonblank child keys trong 14 eligible.

**Câu 6.** **Hai** strict physical orphan: **Y02/T9/A99** và **Y10/T9/A06** (A06 chỉ có ở T8).

**Câu 7.** **Năm** Order không có ACTIVE parent tại as-of: **Y02, Y05, Y06, Y08, Y10**. Bao gồm hai không có parent vật lý, một expired, một inactive và một gap.

**Câu 8.** **Sáu PASS**: **Y01, Y09, Y11, Y12, Y13, Y14**.

**Câu 9.** **Một** ambiguous: **Y07/T9/A04**, có hai ACTIVE parent rows hiệu lực ngày 09/12.

**Câu 10.** **Hai**: Y05/A02 hết hạn trước 09/12, Y08/A05 rơi vào gap ngày 06/12.

**Câu 11.** **Một**: Y06/A03 có reference effective nhưng status INACTIVE.

**Câu 12.** **Y10/T9/A06**, vì A06 chỉ có trong T8.

**Câu 13.** Y08 date 06/12 nằm trong gap giữa hai phiên bản A05; Y09 date 09/12 match version bắt đầu 07/12, vì vậy Y08 NOT_EFFECTIVE còn Y09 PASS.

**Câu 14.** Anti-join chỉ tìm **0 matches**, còn Y07 có **2 ACTIVE matches**. Muốn N:1 phải đếm và báo conflict.

**Câu 15.** Child key của Y03/Y04 thiếu; lookup không được đánh giá như một khóa khách hàng có giá trị. Chúng thuộc **completeness** chứ không phải strict physical orphan.

### 25.2. Tỷ lệ và cardinality

**Câu 16.** Key completeness \(12/14\approx\boxed{85{,}71\%}\).

**Câu 17.** Strict orphan among populated \(2/12\approx\boxed{16{,}67\%}\).

**Câu 18.** No ACTIVE parent among populated \(5/12\approx\boxed{41{,}67\%}\).

**Câu 19.** Exactly one ACTIVE reference among populated \(6/12=\boxed{50\%}\).

**Câu 20.** Exactly one ACTIVE reference across eligible \(6/14\approx\boxed{42{,}86\%}\). Đây không phải Customer ID completeness; nó gồm điều kiện reference và uniqueness.

**Câu 21.** Ambiguous among populated \(1/12\approx\boxed{8{,}33\%}\).

**Câu 22.** Có **17 physical joined rows** dù chỉ 14 eligible Orders: Y07/A04 có hai versions tăng 1; Y08/A05 và Y09/A05 đều nối hai versions, mỗi Order tăng 1. Không được đếm `COUNT(*)=17` làm số Order.

**Câu 23.** T9 có **4 PASS** trên 12 eligible (Y01,Y09,Y11,Y12); T8 có **2 PASS** trên 2 eligible (Y13,Y14).

**Câu 24.** T9 pass across eligible \(4/12=33{,}33\%\); T8 là \(2/2=100\%\). Average đơn giản hai tỷ lệ là 66,67%, không bằng toàn tập \(6/14=42{,}86\%\). Phải dùng ratio of sums với đúng mẫu số.

**Câu 25.** Khi đưa Y15/Y16 vào population, denominator từ 14 lên 16 dù policy chỉ kiểm CONFIRMED; có thể phát sinh findings ngoài phạm vi. Phải định nghĩa eligibility trước khi tính.

**Câu 26.** JOIN thiếu tenant sẽ lấy A06 của T8 để xác nhận Y10/T9, khiến strict orphan **false PASS**.

**Câu 27.** `NOT IN` có RHS NULL có thể trả UNKNOWN, khiến Y02/A99 **không được chọn** bởi WHERE dù không có match; dùng NOT EXISTS hoặc chứng minh RHS non-NULL.

**Câu 28.** An toàn khi `p.pk` chắc chắn **NOT NULL** và tất cả predicates cấu thành parent match đều nằm trong `ON`, nên NULL chỉ là null-extended row của unmatched left join.

**Câu 29.** Với null-extended row, `p.status='ACTIVE'` là UNKNOWN trong WHERE, khiến unmatched rows bị loại. Phải đặt status vào `ON` khi kiểm anti-join theo status.

**Câu 30.** `INNER JOIN` chỉ trả matched rows, không báo Y02/Y10 và Y03/Y04 là unmatched; đồng thời có nguy cơ nhân rows bởi SCD2 và tạo mẫu số sai.


## 26. Đáp án bài tập: SQL và xử lý vận hành

### 26.1. SQL mẫu cho physical và temporal orphan

**Câu 31.** Với `eligible_orders` và `customer_ref` là bảng giả định của bài tập, đã có `customer_key` normalized:

~~~sql
SELECT o.tenant_id,o.order_id,o.customer_key
FROM eligible_orders AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
    SELECT 1
    FROM customer_ref AS p
    WHERE p.snapshot_id='REF-20261210'
      AND p.tenant_id=o.tenant_id
      AND p.customer_id=o.customer_key
  );
~~~

Kỳ vọng hai keys Y02, Y10. Chưa có check ACTIVE hoặc valid-time; đây là strict physical orphan.

**Câu 32.** Tương đương bằng anti LEFT JOIN:

~~~sql
SELECT o.tenant_id,o.order_id,o.customer_key
FROM eligible_orders AS o
LEFT JOIN customer_ref AS p
  ON p.snapshot_id='REF-20261210'
 AND p.tenant_id=o.tenant_id
 AND p.customer_id=o.customer_key
WHERE o.customer_key IS NOT NULL
  AND p.customer_id IS NULL;
~~~

Giả định `p.customer_id` là `NOT NULL` trong parent table và JOIN dùng đầy đủ keys.

**Câu 33.** Không có **ACTIVE reference hợp lệ tại business date**:

~~~sql
SELECT o.tenant_id,o.order_id
FROM eligible_orders AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM customer_ref AS p
    WHERE p.snapshot_id='REF-20261210'
      AND p.tenant_id=o.tenant_id
      AND p.customer_id=o.customer_key
      AND p.status='ACTIVE'
      AND p.valid_from<=o.business_date
      AND (
        p.valid_to IS NULL
        OR o.business_date<p.valid_to
      )
  );
~~~

Kỳ vọng năm keys **Y02,Y05,Y06,Y08,Y10**. Y07 không xuất hiện vì nó có hai active parents.

**Câu 34.** Tìm overlapping ACTIVE versions:

~~~sql
SELECT
    a.tenant_id,a.customer_id,
    a.valid_from AS from_a,a.valid_to AS to_a,
    b.valid_from AS from_b,b.valid_to AS to_b
FROM customer_ref AS a
JOIN customer_ref AS b
  ON a.snapshot_id=b.snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.customer_id=b.customer_id
 AND a.valid_from<b.valid_from
 AND daterange(a.valid_from,a.valid_to,'[)')
     && daterange(b.valid_from,b.valid_to,'[)')
WHERE a.status='ACTIVE'
  AND b.status='ACTIVE';
~~~

Trả một cặp versions T9/A04. Mẫu giả định primary key ngăn duplicate cùng `valid_from`; ở production cần kiểm thêm trường hợp same-start và recorded-time nếu schema cho phép.

**Câu 35.** Đếm candidate theo từng Order, không tăng số Order:

~~~sql
SELECT o.tenant_id,o.order_id,
       candidates.active_count
FROM eligible_orders AS o
LEFT JOIN LATERAL (
  SELECT COUNT(*) AS active_count
  FROM customer_ref AS p
  WHERE p.snapshot_id='REF-20261210'
    AND p.tenant_id=o.tenant_id
    AND p.customer_id=o.customer_key
    AND p.status='ACTIVE'
    AND p.valid_from<=o.business_date
    AND (
      p.valid_to IS NULL
      OR o.business_date<p.valid_to
    )
) AS candidates ON TRUE;
~~~

`COUNT(*)` trong aggregate LATERAL đếm parent rows matching, trả một thống kê cho mỗi Order; `Y07 active_count=2`. Nếu muốn đánh giá reference rule, phải loại/tách các Orders có missing child key và kiểm reference snapshot readiness.

**Câu 36.** Một bước phân loại ngắn (chưa bao gồm time/active):

~~~sql
SELECT o.tenant_id,o.order_id,
  CASE
    WHEN o.customer_key IS NULL
      THEN 'MISSING_CHILD_KEY'
    WHEN c.is_closed IS DISTINCT FROM TRUE
      OR c.is_exhaustive IS DISTINCT FROM TRUE
      THEN 'UNKNOWN_REFERENCE_NOT_READY'
    WHEN NOT EXISTS (
      SELECT 1
      FROM customer_ref AS p
      WHERE p.snapshot_id='REF-20261210'
        AND p.tenant_id=o.tenant_id
        AND p.customer_id=o.customer_key
    )
      THEN 'ORPHAN_NO_PARENT'
    ELSE 'HAS_PHYSICAL_PARENT_CHECK_TIME_STATUS'
  END AS preliminary_outcome
FROM eligible_orders AS o
LEFT JOIN ref_control AS c
  ON c.snapshot_id='REF-20261210'
 AND c.tenant_id=o.tenant_id;
~~~

Để chấm đủ rule **N:1 ACTIVE-as-of**, tiếp tục đếm effective/active candidates giống `dq_orphan_classified` ở bài chính. Không coi `HAS_PHYSICAL_PARENT_CHECK_TIME_STATUS` là PASS.

### 26.2. Snapshot, hiệu lực và quản trị dữ liệu

**Câu 37.** T9 có 12 eligible Orders; hai Y03/Y04 missing key, **10 T9 Orders có key nonblank trở thành UNKNOWN_REFERENCE_NOT_READY** khi T9 MDM incomplete. Missing key là lỗi ở dữ liệu con, vẫn phát hiện được.

**Câu 38.** T8 còn **2 PASS**. Không công bố global reference KPI FINAL vì 10 T9 Orders chưa xác minh, dù T8 đủ evidence; có thể công bố metric riêng T8 với scope rõ, còn metric toàn tập ở trạng thái UNKNOWN/PROVISIONAL/HOLD theo policy.

**Câu 39.** Valid time của Y08 là 06/12; master ngày 10/12 chứa bản A05 active từ 07/12 nhưng **không hợp lệ hôm 06/12**. Ngoài valid time, nếu cần tái lập quyết định lịch sử phải xét snapshot/recorded time đã biết khi báo cáo cũ được phát hành.

**Câu 40.** Y07/A04 có hai active versions overlap; Data Steward/MDM owner phải điều tra nguồn và policy, xác minh intended effective interval, sửa bằng versioned correction có approval. Cho đến lúc giải quyết, báo **AMBIGUOUS_PARENT**, không chọn row mới hơn chỉ bằng `ORDER BY ... LIMIT 1`.

**Câu 41.** Khi A99 được thêm sau source-close, cần lưu old/new **reference snapshots, customer valid-time, recorded-time, source order snapshot, rule policy version, original finding/evaluation ID, new evaluation generation, correction/approval ID và publication/restatement version**. Có thể re-evaluate Y02 thành PASS nếu authority xác nhận A99 tồn tại đúng tenant và as-of; không ghi đè silent historical KPI.

**Câu 42.** Tối ưu có thể gồm: (1) index theo snapshot/tenant/customer; (2) partition pruning theo tenant/date; (3) chỉ project join keys; (4) tránh cast/function trên indexed parent columns; (5) precompute normalized child keys theo policy; (6) incremental changed-key checks; (7) kiểm `EXPLAIN`/row cardinality; (8) giảm concurrency và temp spill; (9) batch workload; (10) kiểm source/reference statistics. **Không bỏ tenant/as-of vì muốn nhanh**.

**Câu 43.** Không. Sampling 10% chỉ kiểm 10% sample, phải ghi sample frame, sample size, selection method, uncertainty/estimator và nhãn **estimated**. Critical FK check có thể đòi full population, không thể đổi ngữ nghĩa rồi giữ certified 100%.

**Câu 44.** Ít nhất: `run_id, rule_id, rule_policy_version, tenant_id, order_id, business_date, source_snapshot_id, raw_customer_id, normalized_customer_key, reference_snapshot_id, reference_authority_id, reference_health, physical_candidate_count, active_candidate_count, outcome, reason_code, evaluated_at, SQL_build_id, owner, correction_version`.

**Câu 45.** Golden tests: right-side NULL làm `NOT IN` UNKNOWN; child NULL/blank phải missing key; Y10 cross-tenant phải orphan; Y07 active overlap phải ambiguous; Y08 gap không hiệu lực còn Y09 PASS; Y06 inactive; T9 incomplete → UNKNOWN; Y15/Y16 không eligible; `NOT EXISTS` và LEFT JOIN anti cho cùng keys; joined-row count không dùng làm denominator.

**Câu 46.** Không. FK vật lý chỉ kiểm tồn tại parent key trong bảng được ràng buộc, không tự kiểm `status='ACTIVE'`, temporal interval hoặc source/reference snapshot đã chốt.

**Câu 47.** Producer/source Order owner xử lý child ID thiếu/sai; MDM/reference owner xử lý identity mapping, valid-time/status và overlapping versions; MDM publication/platform owner xử lý snapshot chưa chốt; business data owner/steward phê duyệt semantics và exceptions; DQ owner theo dõi evaluation, metrics và revalidation.

**Câu 48.** Sử dụng stable issue identity theo `(rule_type,tenant,order_key,source_version,reference_scope)` với lifecycle OPEN/RESOLVED/REOPENED, dedup notifications, liên kết attempts/runs và retention. Khi snapshot/policy thay đổi và một issue thực sự mới, tạo new generation và liên kết lineage, không nhân tickets mỗi giờ.

**Câu 49.** Không. Danh sách Customer IDs được sinh bằng `DISTINCT` từ chính `orders` chỉ chứng minh dữ liệu tự tham chiếu, không xác nhận ID tồn tại ở authority độc lập hoặc thuộc đúng khách hàng thật. Cần kiểm reference provenance, domain và quyền xác nhận.

**Câu 50.** Trước khi publish: định nghĩa scope/eligible statuses; xác nhận source manifest và reference closed; pin business as-of/valid-time; chuẩn hóa null/blank; ghép đầy đủ tenant/namespace; tách missing child, strict orphan, expired/inactive, ambiguous; giữ 0/1/many counts; chứng minh query hoàn tất; so SQL/Java golden keys; lưu metric numerator/denominator; đánh giá severity theo consumer; phân owner/action/SLA; bật correction/restate; bảo vệ PII; thông báo thay đổi rule/authority với các hệ phụ thuộc.

### 26.3. Bài tập mở rộng: đổi giả định thì kết quả đổi ra sao?

- **Y10 chuyển sang tenant T8:** Có thể PASS nếu source/authority cho phép sửa tenant và source snapshot/correction được phê duyệt; không tự thay tenant chỉ để né orphan.
- **Y08 đổi business date từ 06 sang 09/12:** A05 có một ACTIVE row hợp lệ ngày 09/12; NOT_EFFECTIVE → PASS trong một input version mới.
- **Y07 được MDM điều chỉnh để hai intervals không overlap vào 09/12:** Nếu còn đúng một ACTIVE row, conflict → PASS sau approved correction.
- **Y02 được gán NULL thay cho A99:** Strict orphan 2→1, missing child 2→3, còn 14 eligible; KPI orphan among populated cũng đổi mẫu số từ 12→11. Đừng so tỷ lệ thay đổi mà không công bố cả numerator và denominator.
- **Reference T9 chưa closed:** 10 Orders có populated keys trở thành UNKNOWN, không được vẫn báo 2 strict orphan của T9 là FINAL.
- **Thêm T9/A06 master row nhưng chưa hiệu lực tại 09/12:** Y10 không còn strict physical orphan nhưng vẫn có thể NOT_EFFECTIVE; parent existence và active-at-date là hai rule khác nhau.

Mỗi thay đổi cần ghi rõ **input/reference snapshot, policy, correction reason, expected affected keys và kết quả đánh giá lại**. Không giữ nguyên KPI history mà xóa dấu vết phương pháp.


## 27. Checklist triển khai phát hiện orphan bằng SQL

### 27.1. Kiểm bối cảnh và nguồn trước khi chạy

- [ ] Xác định đúng **quan hệ cha–con** và ý nghĩa Customer/Order tại business domain.
- [ ] Có **data owner** của source Order và authority owner của MDM.
- [ ] Chốt **entity grain** của child, logical parent và physical SCD2 versions.
- [ ] Khóa tham chiếu gồm đủ **tenant, namespace, source/type, business key** khi áp dụng.
- [ ] Xác định rule áp dụng với statuses/events/tenants nào; không đưa DRAFT/CANCELLED vào mẫu số nếu contract không yêu cầu.
- [ ] Source manifest và reference snapshot có **ID, watermark, close/completeness** đáng tin.
- [ ] Source và reference có valid-time coverage phù hợp với dữ liệu backfill/correction.
- [ ] Trạng thái nguồn chuẩn incomplete sẽ dẫn đến **UNKNOWN**, không coi missing như definitive orphan.
- [ ] Có policy normalization rõ: NULL, blank, dấu cách, Unicode, case, encoding và leading zeros.
- [ ] Có nguồn evidence độc lập khi mục tiêu là **accuracy** thay vì chỉ referential consistency.
- [ ] Quy định business date/as-of, valid-to exclusive và recorded-time khi cần.
- [ ] Có rule/catalog version, owner, severity, expected run window và SLO.

### 27.2. Kiểm logic SQL của anti-join

- [ ] Dùng `NOT EXISTS`/`LEFT JOIN ... IS NULL` với đủ predicates của quan hệ.
- [ ] Với anti LEFT JOIN, cột cha kiểm `IS NULL` phải **NOT NULL** khi có match.
- [ ] Các predicate về status/as-of nằm đúng **`ON`** khi tìm hàng không có parent thỏa điều kiện.
- [ ] Không sử dụng `NOT IN` nếu chưa chứng minh RHS không chứa NULL hoặc chưa kiểm logic ba giá trị.
- [ ] Tách `MISSING_CHILD_KEY` trước khi kết luận `ORPHAN_NO_PARENT`.
- [ ] Tách physical existence với active/effective-time match.
- [ ] Đếm eligible ACTIVE parents để phát hiện `0/1/nhiều`; không cho nhiều match tự PASS.
- [ ] Không chọn `LIMIT 1` để che SCD2 ambiguity.
- [ ] Không dùng `COUNT(*)` trên raw physical JOIN làm child denominator.
- [ ] Phát hiện reference overlap và gaps nếu business rule yêu cầu coverage liên tục.
- [ ] Kiểm wrong-tenant false match và wrong-reference-source false match.
- [ ] Kiểm parent soft delete/inactive semantics theo lịch sử nghiệp vụ.
- [ ] Với composite keys có NULL, giữ finding completeness riêng.
- [ ] Với JSON arrays/bridge tables, xác định đúng **reference-edge grain** và affected entity grain.
- [ ] Kiểm `NOT EXISTS` và LEFT anti-join trả cùng logical key set trên golden fixture.
- [ ] Có regression cho NULL, blank, wrong tenant, expired, inactive, conflict, missing reference và outdated snapshot.

### 27.3. Kiểm khả năng chạy ở quy mô lớn

- [ ] Có index/stats theo actual join/filter predicates; không tự tạo nhiều index trùng PK.
- [ ] Dùng `EXPLAIN` trước khi thử workload lớn; không chạy `EXPLAIN ANALYZE` trên production không được phép.
- [ ] Tránh cast/function tùy tiện trên parent index keys.
- [ ] Giới hạn partition/source/window theo manifest nhưng vẫn giữ đầy đủ eligible population.
- [ ] Đánh giá partition skew, high-cardinality keys và SCD2 fan-out.
- [ ] Có concurrency cap, bounded queue, DB connection pool và statement timeout hợp lý.
- [ ] Theo dõi CPU/I/O/temp spill, lock waits và query latency P95/P99.
- [ ] TIMEOUT/RESOURCE_EXHAUSTED không được chuyển thành data PASS hoặc orphan FAIL.
- [ ] Incremental CDC/key-change processing có completeness/replay policy, không tự bỏ records chưa kiểm.
- [ ] Sampling chỉ dùng khi metric contract cho phép estimated result; không gọi exact/full.
- [ ] Có privacy guard: không đưa Customer PII/raw identifiers vào log công khai hoặc cảnh báo không cần thiết.

### 27.4. Khi công bố KPI và xử lý finding

- [ ] Dashboard có **metric ID, definition version, numerator/denominator, snapshot, business window**.
- [ ] Có các tỷ lệ phân biệt **child key presence**, **strict orphan**, **no active parent**, **unique active parent**.
- [ ] Có số **UNKNOWN/NOT_EVALUATED/CHECK_ERROR** và required-rule coverage.
- [ ] Có cohort theo tenant/source/status/time để tránh tổng che phân vùng có vấn đề.
- [ ] Một logical order chỉ được tính một lần trong affected order count.
- [ ] Candidate reference rows được giữ làm evidence nhưng không nhân finding tùy tiện.
- [ ] Có incident owner, severity, action, due date và điều kiện đóng từng issue type.
- [ ] Có policy HOLD/PROVISIONAL/QUARANTINE hoặc approved exception theo risk.
- [ ] Correction/replay được version hóa, idempotent và giữ history evaluation.
- [ ] Restatement có approval/consumer notice nếu KPI đã công bố thay đổi.
- [ ] Nguồn chuẩn và data contract được rà soát khi quy tắc cũ không còn phù hợp.
- [ ] Có alert khi reference snapshot thiếu partition hoặc evaluation engine không chạy.
- [ ] SQL/Java parity test so **từng affected key và reason**, không chỉ tổng tỷ lệ.
- [ ] Mọi finding có thể truy ngược tới source key/snapshot, reference authority và SQL/rule version.

### 27.5. Năm câu hỏi trước khi kết luận “orphan”

1. **Khóa con có tồn tại và đúng dạng/namespace không**, hay đang NULL/blank?
2. **Đã tìm đúng nguồn có thẩm quyền** theo tenant/source/key và snapshot chưa?
3. **Nguồn chuẩn đã đóng và đủ độ phủ** để kết luận “không có row” chưa?
4. **Đã xét business date, status và số phiên bản ACTIVE** chưa, hay chỉ kiểm physical row?
5. **Đã kiểm query hoàn tất, không nhân JOIN rows và lưu đủ evidence** để tái lập chưa?

Chỉ khi trả lời rõ năm câu hỏi ấy, một finding `ORPHAN_NO_PARENT` hoặc `PARENT_NOT_EFFECTIVE` mới có thể được diễn giải và chuyển xử lý đúng người.

## 28. Tổng kết: anti-join là kỹ thuật, phân loại đúng là chất lượng

1. **`NOT EXISTS`** là cách diễn đạt trực tiếp “không có parent thỏa predicate”, phù hợp phát hiện orphan mà không nhân row con.
2. **`LEFT JOIN ... p.pk IS NULL`** cho kết quả tương đương nếu các điều kiện ghép nằm đúng `ON` và cột parent kiểm NULL chắc chắn NOT NULL khi match.
3. **`INNER JOIN`** chỉ trả các bản có match; không dùng nó để liệt kê orphan vì những bản cần tìm bị loại bỏ.
4. **`NOT IN` và `NULL`** dễ tạo UNKNOWN theo logic ba giá trị, khiến orphan không được chọn.
5. **Khóa con NULL/blank là missing child key**, không phải bằng chứng Customer thực sự không tồn tại.
6. **Tenant, identity namespace, source và business key** là thành phần quan trọng của quan hệ. Bỏ tenant khiến O014/T1/C009 sai thành PASS vì C009 chỉ có tại T2.
7. **Time validity và status** quyết định parent có phù hợp tại business date. O006 hết hiệu lực, O007 ở gap, O009 inactive — không đồng nghĩa strict physical orphan.
8. **`EXISTS` xác nhận ít nhất một match, không xác nhận đúng một match**. O010 có hai ACTIVE parent rows overlap và phải báo conflict.
9. **SCD2 physical join có thể nhân Order count**: bộ chính có 17 Order eligible nhưng 20 joined rows khi ghép parent bằng key không xét ngày.
10. Với fixture chính, có **8 PASS, 3 strict orphan, 2 missing child keys, 2 parent not effective, 1 inactive và 1 ambiguous**, tổng đúng **17**.
11. Trong 15 Order có khóa nonblank, **3/15=20% strict orphan**, **6/15=40% không có ACTIVE parent**, **8/15=53,33% có đúng một ACTIVE parent**.
12. **8/17=47,06%** là tỷ lệ được xác minh reference trên tất cả Order eligible, không phải tỷ lệ customer key completeness. Key completeness là **15/17=88,24%**.
13. Nguồn MDM chưa **CLOSED/EXHAUSTIVE** thì thiếu row chưa phải bằng chứng orphan; phải báo **UNKNOWN_REFERENCE_NOT_READY** theo scope tương ứng.
14. **Source of truth/reference integrity không tự chứng minh business accuracy**. Một ID tồn tại có thể vẫn được gán nhầm người.
15. PostgreSQL `NOT EXISTS`, anti LEFT JOIN, `LATERAL` counts, temporal self-join và golden assertions giúp vừa tìm missing parent vừa phát hiện các dạng sai khác.
16. **Java 17** có thể tái lập predicate và counters để đối chiếu, nhưng production cần dùng cùng snapshot, normalization, recorded/valid time và governance policy.
17. **Khóa ngoại** là phòng ngừa hữu ích khi quan hệ ở cùng database/unique key; với SCD2, dữ liệu đa nguồn hoặc CDC bất đồng bộ vẫn cần DQ audit.
18. **Tối ưu bằng index/partition/incremental và profiling**, không làm nhanh bằng cách bỏ điều kiện tenant/as-of hoặc giảm phạm vi kiểm mà không công bố.
19. Khi orphan được sửa, dùng **versioned correction + idempotent re-evaluation + audit**; không thay raw hoặc historical KPI âm thầm.
20. Một hệ thống **DATA_QUALITY** đáng tin vừa phát hiện đúng bản ghi thiếu quan hệ, vừa giải thích được **tại sao, trong phạm vi nào, theo nguồn và thời điểm nào, ai sửa và bằng chứng nào xác nhận đã khắc phục**.

**Câu hỏi quan trọng nhất:** *“Một đơn hàng không nối được với khách hàng vì thật sự thiếu bản ghi cha, vì con thiếu khóa, vì sai tenant, vì master chưa đồng bộ, vì parent đã hết hiệu lực hay vì có nhiều phiên bản mâu thuẫn?”* Trả lời được bằng SQL, source/reference snapshots, rule policy và evidence ledger là nền tảng để biến kỹ thuật **`NOT EXISTS` và phép nối** thành quy trình **đánh giá chất lượng dữ liệu có thể kiểm toán và hành động được**.
