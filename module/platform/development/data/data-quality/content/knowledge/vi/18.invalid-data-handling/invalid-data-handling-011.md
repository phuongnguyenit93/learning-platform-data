# Lưu vết chỉnh sửa và hỗ trợ khôi phục khi sửa sai

Một nhân viên phát hiện đơn hàng **O103** có `amount_vnd=1.250.000` nhưng hóa đơn gốc xác nhận chỉ **125.000 VND**. Nhân viên sửa đúng lỗi và báo cáo trở nên khớp. Vài phút sau, một lần thao tác khác lại vô tình đổi số tiền **O104 từ 90.000 thành 900.000 VND**. Nếu hệ thống chỉ lưu **giá trị mới nhất**, làm sao biết ai đã sửa, vì sao sửa, dữ liệu trước khi sửa là gì, thay đổi nào chính xác và có thể **khôi phục O104** mà không xóa mất correction hợp lệ của O103?

Trong hệ thống **DATA_QUALITY**, thao tác xử lý bản ghi lỗi phải vừa cải thiện dữ liệu đang sử dụng vừa **bảo vệ lịch sử và khả năng giải thích**. Các kỹ thuật chính gồm **giữ raw bất biến, lưu change log dạng append-only, ghi before/after cùng phiên bản và bằng chứng, cập nhật nguyên tử trong transaction, idempotency, khóa lạc quan và hoàn tác bằng thay đổi bù trừ** (*compensating change*).

Bài **“Lưu vết chỉnh sửa và hỗ trợ khôi phục khi sửa sai”** thuộc chương **Xử lý dữ liệu lỗi**, trong module **DATA_QUALITY**. Người học sẽ đi từ nguyên tắc audit và provenance đến bài toán rollback sau khi đã commit, ví dụ có thể thực hành với **PostgreSQL và Java 17**, kiểm tra dữ liệu trước/sau, thiết kế quyền và quy trình xử lý sự cố. Bối cảnh xuyên suốt là đánh giá dữ liệu theo **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** chứ không dừng ở kiểm tra định dạng.

**Nguyên tắc quan trọng:** một hành động sửa dữ liệu **không được coi là đúng chỉ vì được ghi vào audit log**. Nhật ký chứng minh *đã xảy ra thay đổi nào*, còn chất lượng kết quả phải được kiểm chứng bằng **quy tắc nghiệp vụ và nguồn có thẩm quyền**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **raw/source event**, **canonical current state**, **change event**, **audit trail**, **lineage**, **snapshot** và **backup**.
2. Giải thích vì sao sửa dữ liệu phải lưu **before/after, lý do, bằng chứng, người yêu cầu, người phê duyệt, thời điểm, phiên bản và phạm vi ảnh hưởng**.
3. Phân biệt **ROLLBACK của transaction chưa commit**, **hoàn tác bằng sự kiện bù trừ sau commit**, **restatement**, **backfill** và **phục hồi hệ thống từ backup/PITR**.
4. Thiết kế **khóa định danh, điều kiện trước khi sửa, version check, idempotency key** để không ghi đè thay đổi đồng thời hoặc xử lý một request hai lần.
5. Dùng **PostgreSQL transaction** cập nhật current cùng audit log một cách nguyên tử; khi sửa sai, tạo sự kiện **ROLLBACK** tham chiếu thay đổi cần hoàn tác.
6. Tái lập ví dụ sáu đơn: raw total **2.080.000 VND**, sau sửa đúng **955.000 VND**, sau thao tác sai **1.765.000 VND**, sau hoàn tác trở lại **955.000 VND**.
7. Viết Java 17 minh họa state machine, khóa lạc quan và idempotent replay, hiểu khác biệt giữa mô phỏng trong RAM và độ bền của DB transaction.
8. Thiết kế **audit completeness, recovery tests, quality rechecks, impact checks, RPO/RTO và giám sát drift** sau correction.
9. Biết khi nào **không thể hoàn tác tự động** do có thay đổi hợp lệ mới hơn, side effect bên ngoài hoặc chưa đủ bằng chứng.
10. Thực hành điều tra một chuỗi sửa lỗi có nhiều version và đề xuất hành động khôi phục an toàn.

## 2. Sửa dữ liệu không chỉ là chạy UPDATE

Lệnh đơn giản:

~~~sql
UPDATE orders
SET amount_vnd = 125000
WHERE order_id = 'O103';
~~~

có thể làm giá trị current đúng hơn, nhưng riêng câu lệnh này không cho biết:

- Trước đó đơn O103 có giá trị **bao nhiêu**?
- **Ai** yêu cầu, **ai** thực hiện và **ai** phê duyệt?
- Bằng chứng nào xác nhận số **125.000**?
- Sửa trên **snapshot, source, tenant và version** nào?
- Có request khác đang sửa cùng đơn hay không?
- Thay đổi có bị chạy lại do **retry** hay không?
- Nếu sửa nhầm, **khôi phục trạng thái trước** bằng cách nào?
- Kết quả đã đi qua những bảng downstream, báo cáo hay giao dịch nào?

Vì vậy, hệ thống cần **quy trình correction có kiểm soát**, không chỉ thao tác UPDATE.

### 2.1. Phân biệt các tầng lưu trữ

| Tầng | Chức năng | Quy tắc thay đổi |
|---|---|---|
| **Raw/source** | Lưu nguyên trạng nguồn đã nhận, ID và metadata ingestion | Ưu tiên immutable/append-only; correction là event hoặc version mới |
| **Staging/validated** | Parse, chuẩn hóa, kiểm tra schema/miền/quan hệ | Có thể dựng lại từ raw và rule version |
| **Canonical/current** | Bản biểu diễn hiện hành được nghiệp vụ chấp nhận | Cho phép correction có transaction, version và audit |
| **Change/audit ledger** | Ghi **điều gì** đã đổi, **vì sao**, **ai**, **khi nào** | Append-only, không sửa/xóa log theo cách thông thường |
| **Issue/finding registry** | Chứa lỗi nghi vấn/xác nhận, bằng chứng và trạng thái xử lý | Cập nhật workflow có lịch sử, không nhầm finding với event sửa |
| **Downstream artifacts** | BI, data mart, mô hình, báo cáo, export | Cần lineage để retest, backfill hoặc restatement |
| **Backup/PITR archive** | Phục hồi sau hỏng dữ liệu/hệ thống trên phạm vi lớn | Phụ thuộc chiến lược backup/WAL, kiểm thử restore định kỳ |

Một **bản current đúng** vẫn chưa đủ để chứng minh **quy trình sửa đúng**, và một **audit log đầy đủ** vẫn không chứng minh **giá trị sau sửa đúng nghiệp vụ**.

### 2.2. Change log khác data lineage và CDC

- **Audit/change log:** tập trung vào một hành động sửa, người chịu trách nhiệm, yêu cầu, bằng chứng, before/after và phiên bản.
- **Data lineage:** cho biết giá trị đi từ source nào, qua transformation/job nào đến bảng hoặc báo cáo nào.
- **CDC (Change Data Capture):** ghi thay đổi hàng/cột từ nguồn DB, có thể có old/new image tùy cấu hình, nhưng thường **không tự chứa lý do kinh doanh và phê duyệt**.
- **Backup/PITR:** giúp phục hồi một hệ thống về checkpoint hoặc thời điểm, nhưng không thay thế audit có thể giải thích *từng correction nghiệp vụ*.

Trong hệ thống tốt, các cơ chế **bổ sung cho nhau**. Không suy rằng “đã có CDC thì không cần evidence” hoặc “đã có audit thì không cần backup”.

## 3. Phân loại sửa, khôi phục và hoàn tác

Từ **rollback** dễ bị dùng cho các thao tác rất khác nhau:

| Thao tác | Khi nào | Có xóa lịch sử hay không? |
|---|---|---|
| **Transaction ROLLBACK** | Transaction chưa commit hoặc thất bại | Thay đổi trong transaction không trở thành trạng thái committed; transaction lỗi không để lại business change log committed |
| **Compensating rollback/revert** | Correction sai **đã commit** và cần đảo lại | **Ghi thêm** event mới; giữ nguyên event sai để audit |
| **Forward correction** | Có bằng chứng giá trị mới phù hợp hơn giá trị hiện hành | Ghi event mới; không nhất thiết trở lại raw |
| **Backfill** | Cần dựng lại nhiều partition/kỳ từ nguồn/version đã duyệt | Giữ run/snapshot/version, có thể tạo nhiều correction events |
| **Restatement** | Báo cáo đã công bố cần phát hành lại theo số đúng | Giữ bản báo cáo cũ và liên kết với bản thay thế |
| **Point-in-time recovery (PITR)** | Phục hồi DB bị hỏng/xóa nhầm trên diện rộng | Restore DB/cụm vào thời điểm mục tiêu; cần reconcile thay đổi hợp lệ sau đó |
| **Retry/idempotent replay** | Client gửi lại một yêu cầu do timeout | Không được tạo hai correction cho cùng một request |
| **Quarantine/hold** | Chưa đủ chứng cứ để sửa/khôi phục tự động | Giữ trạng thái nghi vấn, chặn publish nếu cần |

**ROLLBACK transaction** và **hoàn tác sau commit** không giống nhau. Khi transaction đã commit và downstream đã dùng dữ liệu, một `ROLLBACK;` mới không quay lại quá khứ. Phải dùng **một correction mới** có lý do `REVERT_BAD_CHANGE`, liên kết với thay đổi sai, rồi **tái đánh giá ảnh hưởng**.

## 4. Một correction cần có những trường nào?

Với mỗi thay đổi, nên có **change contract** nhất quán:

| Nhóm | Metadata | Vai trò |
|---|---|---|
| **Định danh** | `change_id`, `request_id`, `incident_id`, `finding_id` | Nối với thao tác, idempotency và điều tra |
| **Đối tượng** | `tenant`, `source`, `record_id`, `business_key`, `field_path` | Tránh sửa nhầm entity/phiên bản |
| **Before/after** | `old_value`, `new_value`, `unit`, `datatype` | Tái lập một thay đổi |
| **Concurrency** | `expected_version`, `version_before`, `version_after` | Ngăn lost update và overwrite |
| **Nguồn sự thật** | `evidence_ref`, `source_snapshot_id`, `reference_version` | Xác minh giá trị sau sửa |
| **Ý định** | `change_kind`, `reason_code`, `change_summary` | Phân biệt repair, rollback, migration |
| **Danh tính/quyền** | `requested_by`, `executed_by`, `approved_by`, `authorization_ref` | Phân quyền và trách nhiệm |
| **Thời gian** | `event_at`, `recorded_at`, `committed_at`, `evaluated_at` | Hiểu thời gian nghiệp vụ và xử lý |
| **Khôi phục** | `reverts_change_id`, `supersedes_change_id`, `rollback_reason` | Tham chiếu change bị hoàn tác |
| **Hệ thống** | `rule_version`, `schema_version`, `deployment_id`, `trace_id` | Debug migration và pipeline |
| **Kết quả** | `validation_status`, `review_status`, `downstream_retest_id` | Theo dõi đã thực sự khắc phục lỗi chưa |

**Before và after phải mô tả cùng một đơn vị/ngữ nghĩa**. Ví dụ số `125000` VND và `125` nghìn VND là hai cách biểu diễn cùng khoản tiền; so chuỗi đơn thuần có thể tạo sự khác biệt giả. Khi có chuyển đơn vị, cần lưu cả **raw representation** và **canonical representation** cùng normalization version.

### 4.1. Event time không thay được recorded time

Một đơn phát sinh ngày 09/12 có thể được sửa vào ngày 10/12, nhưng sửa lại nhằm phản ánh **giá trị có hiệu lực vào ngày 09/12**. Nên lưu:

- **Business/event time:** khi đơn thực sự xảy ra.
- **Recorded/transaction time:** khi correction được ghi nhận vào hệ thống.
- **Valid-from/to:** khi giá trị có hiệu lực nghiệp vụ, nếu dùng mô hình bitemporal.
- **As-of snapshot:** ở một thời điểm kiểm toán, hệ thống đã biết những gì.

Không ghi đè một bản ghi cũ rồi sử dụng sự thật được biết hôm nay để giả vờ hệ thống **đã biết** điều đó trong báo cáo hôm qua.

## 5. Các bất biến an toàn phải giữ

Một quy trình correction đáng tin có thể kiểm tra bằng những **invariants**:

1. **Không làm mất raw:** bản ghi nguồn/snapshot ban đầu vẫn truy vết được.
2. **Định danh đúng:** thay đổi thuộc đúng tenant/source/business key/row version.
3. **Only authorized change:** chủ thể có quyền với loại dữ liệu và mục đích sửa.
4. **Có bằng chứng khi yêu cầu:** ví dụ amount sau sửa phải đối chiếu với hóa đơn hoặc nguồn có thẩm quyền.
5. **Atomic state + audit:** hoặc cả current và change log cùng commit, hoặc cả hai cùng rollback.
6. **Optimistic/row lock guard:** sửa chỉ khi current còn đúng **version và before value dự kiến**.
7. **Idempotency:** xử lý lại cùng `request_id` không nhân đôi thay đổi.
8. **Append-only provenance:** event sai không bị xóa khi đã tạo event sửa lại.
9. **Rollback có điều kiện:** không tự phục hồi nếu một thay đổi hợp lệ mới hơn đã xảy ra.
10. **Validation sau sửa:** kiểm tra miền, tham chiếu, doanh thu, uniqueness, time và các rule liên quan.
11. **Downstream reconciliation:** biết báo cáo nào bị ảnh hưởng, cần backfill/restatement không.
12. **Reproducibility:** có thể dựng lại state và kết quả kiểm tra tại một version/as-of cụ thể.

Không thể đạt tất cả chỉ bằng một trigger log tự động; một số điều kiện thuộc **quy trình nghiệp vụ, nguồn thẩm quyền, vận hành và an ninh**.

### 5.1. Vì sao transaction và audit phải chung biên commit?

Hai thiết kế nguy hiểm:

- **Update trước, ghi log sau:** nếu process chết giữa hai bước, dữ liệu đã thay nhưng không có dấu vết đầy đủ.
- **Ghi log trước, update sau:** nếu process chết, audit nói đã sửa nhưng current chưa đổi.

Giải pháp trong một PostgreSQL database là **cùng transaction**, có kiểm tra `UPDATE` ảnh hưởng **đúng một record** và đảm bảo `INSERT` audit thành công. Nếu bất kỳ bước nào lỗi, transaction thất bại, không để lại trạng thái nửa vời.

Nếu data current và audit nằm ở **hai service/DB khác nhau**, một transaction nội bộ không bảo đảm atomic cross-system. Cần **transactional outbox, idempotent consumer, saga/compensation** hoặc cơ chế phân tán được phê duyệt, không gọi hai HTTP API liên tiếp rồi coi là an toàn nguyên tử.

## 6. Tình huống thực hành: sáu đơn hàng và một lần sửa nhầm

Đây là **dữ liệu mô phỏng** theo đơn vị **VND**, không phải số tiền của một tổ chức thật. Mỗi `order_id` là một đơn được kiểm tra; bảng hóa đơn độc lập là **nguồn tham chiếu đã xác minh**.

| Order | Raw `amount_vnd` | Hóa đơn tham chiếu | Raw khớp chứng từ? |
|---|---:|---:|---|
| O101 | 120.000 | 120.000 | Có |
| O102 | 200.000 | 200.000 | Có |
| **O103** | **1.250.000** | **125.000** | **Không: sai đơn vị/hệ số** |
| O104 | 90.000 | 90.000 | Có |
| O105 | 180.000 | 180.000 | Có |
| O106 | 240.000 | 240.000 | Có |
| **Tổng** | **2.080.000** | **955.000** | **1/6 đơn không khớp** |

Trước bất kỳ correction nào:

\[
\mathrm{raw\_total}
=120000+200000+1250000+90000+180000+240000
=\boxed{2080000\text{ VND}}.
\]

\[
\mathrm{reference\_total}=\boxed{955000\text{ VND}}.
\]

Sai lệch ban đầu:

\[
2080000-955000=\boxed{1125000\text{ VND}}.
\]

Bây giờ diễn ra **ba sự kiện nối tiếp**:

| Sự kiện | Hành động | Version | Trạng thái sau sự kiện |
|---|---|---|---|
| **E1** | O103: **1.250.000 → 125.000** theo hóa đơn | O103 v1→v2 | Tổng current **955.000**, không còn lệch |
| **E2** | O104: **90.000 → 900.000**, nhân nhầm 10 | O104 v1→v2 | Tổng current **1.765.000**, một đơn lệch |
| **E3** | Hoàn tác E2: O104 **900.000 → 90.000** | O104 v2→v3 | Tổng current **955.000**, khớp tham chiếu |

**Không hoàn tác E1**: đó là correction có chứng cứ, vẫn hợp lệ. E3 chỉ đảo **một change sai cụ thể**. Raw O103 vẫn cho thấy nguồn ban đầu đã nạp `1.250.000`; canonical/current O103 là `125.000`. Chính sự phân biệt đó bảo vệ khả năng truy vết.

### 6.1. Đếm các loại “số lần sửa”

- **3 change events** đã commit: E1, E2, E3.
- **2 bản ghi từng được chạm tới:** O103 và O104.
- **1 bản ghi được chạm hai lần:** O104.
- **1 sự kiện hoàn tác:** E3.
- **1 correction hợp lệ ban đầu vẫn được giữ:** E1.
- **0 bản ghi không khớp hóa đơn ở current cuối cùng**, nhưng raw vẫn có lỗi đã nhận ban đầu trên O103.

Không biến 3 change events thành “3 lỗi nguồn” hay “3 bản ghi lỗi”. **Change count**, **finding count**, **affected-record count** và **incident count** có grain khác nhau.

## 7. Mô hình dữ liệu để vừa sửa vừa kiểm toán

Có hai hướng phổ biến:

| Hướng | Cơ chế | Lưu ý |
|---|---|---|
| **Mutable current + append-only log** | Current lưu trạng thái mới nhất; mỗi correction tạo event có before/after | Phù hợp truy vấn hiện hành, cần atomicity và audit chặt |
| **Event-sourced state** | Mọi thay đổi là event; state được dựng bằng cách fold/replay | Dễ audit lịch sử, nhưng cần versioned schemas, snapshots, event ordering và replay safety |

Bài chọn **mutable current + append-only change log**, vì phù hợp minh họa trực tiếp với PostgreSQL/Java và hầu hết warehouse/data-quality pipelines.

~~~mermaid
flowchart LR
    A["Nguồn/raw bất biến"] --> B["Validation + findings"]
    B --> C["Evidence + approval + correction request"]
    C --> D{"Version/identity/permission OK?"}
    D -- "Không" --> E["REJECT/REVIEW"]
    D -- "Có" --> F["DB transaction"]
    F --> G["UPDATE current version N→N+1"]
    F --> H["INSERT append-only change event"]
    H --> I["Outbox + downstream retest"]
    G --> I
    I --> J["Score/metrics/reconciliation"]
    J --> K{"Sửa có sai?"}
    K -- "Có" --> L["Compensating change + new version"]
    K -- "Không" --> M["Resolved / publish with lineage"]
    L --> F
~~~

### 7.1. Không biến audit log thành một bảng tùy tiện UPDATE/DELETE

Sau khi một change được commit:

- Ghi thêm event mới nếu cần sửa lại.
- Nếu phát hiện metadata trong event sai, cân nhắc **correction metadata event** hoặc thủ tục audit có quyền đặc biệt, không âm thầm chỉnh dòng cũ.
- Quản trị quyền truy cập và retention; **append-only ở tầng ứng dụng không thay thế quyền DB, bảo vệ chống sửa/xóa, sao lưu và giám sát integrity**.
- Với yêu cầu chống chỉnh sửa trái phép, cân nhắc quyền chỉ INSERT, logical replication sang kho kiểm toán riêng, chữ ký/hashing có phiên bản hoặc WORM storage theo yêu cầu. **Hash không tự chứng minh tính đúng của nội dung** nếu hệ thống cho phép kẻ có quyền sửa cả dữ liệu và hash.
- Không cho analyst bình thường xóa event sai chỉ để giảm số lỗi trên dashboard.

## 8. PostgreSQL: tạo bảng raw, current và hóa đơn tham chiếu

Các lệnh sau chạy trong **một session PostgreSQL**. Chúng sử dụng **TEMP TABLE**, không thay đổi bảng production. Toàn bộ ví dụ là một bản thiết kế giảng dạy, không phải migration áp dụng nguyên xi.

### 8.1. Raw/source snapshot

~~~sql
CREATE TEMP TABLE dq_demo_orders_raw (
    snapshot_id TEXT NOT NULL,
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    amount_vnd BIGINT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_demo_orders_raw
    (snapshot_id,order_id,customer_id,amount_vnd,ingested_at)
VALUES
('raw-20261209','O101','C101',120000,'2026-12-10 08:00+07'),
('raw-20261209','O102','C102',200000,'2026-12-10 08:00+07'),
('raw-20261209','O103','C103',1250000,'2026-12-10 08:00+07'),
('raw-20261209','O104','C104',90000,'2026-12-10 08:00+07'),
('raw-20261209','O105','C105',180000,'2026-12-10 08:00+07'),
('raw-20261209','O106','C106',240000,'2026-12-10 08:00+07');
~~~

**Chính sách raw bất biến** ở ví dụ được tuân thủ bởi quy trình: các câu lệnh sau **không UPDATE/DELETE** bảng này. Vì nó chỉ là `TEMP TABLE`, ví dụ **chưa tự cưỡng chế** append-only ở tầng DB. Trong production cần ACL/retention hoặc object storage/snapshot phù hợp.

### 8.2. Canonical current có version

~~~sql
CREATE TEMP TABLE dq_demo_orders_current (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd > 0),
    row_version INTEGER NOT NULL
        CHECK (row_version >= 1),
    updated_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_demo_orders_current
    (order_id,customer_id,amount_vnd,row_version,updated_at)
SELECT
    order_id,customer_id,amount_vnd,
    1,ingested_at
FROM dq_demo_orders_raw;
~~~

**`row_version` là version của current record**, không phải ID của lần chạy batch. Nó được tăng **một lần cho mỗi correction đã commit** trên record trong ví dụ. Nếu một transaction thay đồng thời nhiều field, cần định nghĩa cả nhóm field thuộc **một row version** và log đầy đủ before/after tương ứng.

### 8.3. Hóa đơn tham chiếu độc lập

~~~sql
CREATE TEMP TABLE dq_demo_invoice_reference (
    order_id TEXT PRIMARY KEY,
    invoice_amount_vnd BIGINT NOT NULL
        CHECK (invoice_amount_vnd > 0),
    evidence_ref TEXT NOT NULL
);

INSERT INTO dq_demo_invoice_reference VALUES
('O101',120000,'invoice/O101'),
('O102',200000,'invoice/O102'),
('O103',125000,'invoice/O103'),
('O104',90000,'invoice/O104'),
('O105',180000,'invoice/O105'),
('O106',240000,'invoice/O106');
~~~

Ở production, hóa đơn cũng có **version, hiệu lực, độ tin cậy và quy trình sửa**. Bảng demo cố định chỉ phục vụ việc kiểm chứng công thức và trạng thái sau change.

### 8.4. Bảng change log chứa before/after và đường hoàn tác

~~~sql
CREATE TEMP TABLE dq_demo_order_changes (
    change_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    order_id TEXT NOT NULL
        REFERENCES dq_demo_orders_current(order_id),
    change_kind TEXT NOT NULL
        CHECK (change_kind IN ('CORRECTION','ROLLBACK')),
    before_amount_vnd BIGINT NOT NULL,
    after_amount_vnd BIGINT NOT NULL,
    version_before INTEGER NOT NULL,
    version_after INTEGER NOT NULL,
    reverts_change_id BIGINT
        REFERENCES dq_demo_order_changes(change_id),
    reason_code TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    CHECK (before_amount_vnd > 0 AND after_amount_vnd > 0),
    CHECK (before_amount_vnd <> after_amount_vnd),
    CHECK (version_after = version_before + 1),
    CHECK (
        (change_kind = 'CORRECTION'
         AND reverts_change_id IS NULL)
        OR
        (change_kind = 'ROLLBACK'
         AND reverts_change_id IS NOT NULL)
    ),
    UNIQUE (order_id,version_after)
);
~~~

Những ràng buộc trên giúp bắt một số lỗi cấu trúc: cùng `request_id` không thể insert hai lần, cùng một record không có hai event mang cùng `version_after`, rollback phải trỏ tới một change trước. Nhưng **CHECK/FOREIGN KEY không thể tự chứng minh lý do, hóa đơn hoặc người duyệt là đúng**.

Ở môi trường production cần thêm `tenant_id`, `source_system`, `business_date`, `field_path`, `change_request_hash`, phiên bản bằng chứng, workflow approval và quy định quyền/retention. Bài đơn giản hóa cho đúng **một field amount** trên mỗi record.

## 9. PostgreSQL: đo chất lượng trước khi sửa

~~~sql
SELECT
    COUNT(*) AS order_count,
    SUM(c.amount_vnd) AS current_total_vnd,
    SUM(r.invoice_amount_vnd) AS invoice_total_vnd,
    COUNT(*) FILTER (
        WHERE c.amount_vnd <> r.invoice_amount_vnd
    ) AS mismatch_orders,
    SUM(ABS(c.amount_vnd-r.invoice_amount_vnd))
        AS absolute_difference_vnd
FROM dq_demo_orders_current AS c
JOIN dq_demo_invoice_reference AS r
  USING (order_id);
~~~

Kết quả trước sửa:

| order_count | current_total_vnd | invoice_total_vnd | mismatch_orders | absolute_difference_vnd |
|---:|---:|---:|---:|---:|
| **6** | **2080000** | **955000** | **1** | **1125000** |

Với hệ thống thật, **INNER JOIN có thể làm mất record không có invoice**. Khi đo **referential-integrity coverage**, phải bắt đầu từ toàn bộ current bằng `LEFT JOIN`, phân loại `NO_REFERENCE` và số lượng khóa trùng, không chỉ đo trên những bản ghi join được. Ở dữ liệu demo cả sáu đơn đều có invoice.

**Bất thường không tự là bằng chứng sửa:** O103 có sai lệch lớn nhưng chỉ sau khi đối soát reference, đơn vị và chứng từ mới cho phép correction. Nếu hóa đơn chính nó lỗi hoặc có refund/adjustment hợp lệ, quy trình phải làm rõ **authority và business effective time**.

## 10. PostgreSQL: correction đúng O103 trong một transaction

Bài này giả định `invoice/O103` xác nhận **125.000 VND**. Chỉ được đổi O103 từ version 1 nếu **giá trị hiện tại vẫn là 1.250.000**. Việc kiểm cả **version lẫn before value** giúp phát hiện sửa đồng thời hoặc dữ liệu đã khác điều tra ban đầu.

Đoạn SQL dưới đây có thể chạy **sau phần tạo bảng** trong cùng session PostgreSQL.

~~~sql
BEGIN;

DO $$
DECLARE
    v_change_id BIGINT;
BEGIN
    -- Guard: tham chiếu xác nhận after value.
    IF NOT EXISTS (
        SELECT 1
        FROM dq_demo_invoice_reference
        WHERE order_id = 'O103'
          AND invoice_amount_vnd = 125000
          AND evidence_ref = 'invoice/O103'
    ) THEN
        RAISE EXCEPTION
            'Reference evidence for O103 not confirmed';
    END IF;

    WITH updated AS (
        UPDATE dq_demo_orders_current AS c
        SET amount_vnd = 125000,
            row_version = c.row_version + 1,
            updated_at = clock_timestamp()
        WHERE c.order_id = 'O103'
          AND c.row_version = 1
          AND c.amount_vnd = 1250000
        RETURNING c.order_id, c.row_version
    )
    INSERT INTO dq_demo_order_changes (
        request_id,order_id,change_kind,
        before_amount_vnd,after_amount_vnd,
        version_before,version_after,reverts_change_id,
        reason_code,evidence_ref,actor_id,approved_by
    )
    SELECT
        'req-fix-O103-1',order_id,'CORRECTION',
        1250000,125000,
        row_version-1,row_version,NULL,
        'INVOICE_RECONCILED','invoice/O103',
        'analyst-01','steward-01'
    FROM updated
    RETURNING change_id INTO v_change_id;

    IF v_change_id IS NULL THEN
        RAISE EXCEPTION
            'O103 guard failed: wrong version/before value';
    END IF;
END
$$;

COMMIT;
~~~

**Tại sao dùng `WITH updated AS (...) INSERT ... FROM updated`?**

- `UPDATE` chỉ chạm dòng thỏa cả **order_id, version và before value**.
- `INSERT` audit chỉ lấy dòng **đã thật sự được UPDATE**.
- Nếu không có dòng nào phù hợp, `v_change_id` không có giá trị, `RAISE EXCEPTION` làm transaction thất bại.
- Nếu insert audit bị vi phạm UNIQUE hoặc lỗi khác, PostgreSQL **rollback cả UPDATE** trong transaction.
- Sau commit thành công, `current(O103).amount_vnd=125000`, `row_version=2`, có **một change event**.

Điều kiện quan trọng: đoạn mẫu chạy với **một người thực thi có quyền**, không thay thế approval workflow của production. Ở production cần kiểm tra quyền actor, người duyệt, ticket, reference version và cần chặn **self-approval** nếu policy yêu cầu.

**Khi lỗi SQL giữa transaction:** cần hủy transaction đang lỗi bằng `ROLLBACK;` trong client trước khi thử lại với trạng thái mới. Không bỏ `RAISE EXCEPTION` chỉ để pipeline không báo lỗi: update ảnh hưởng 0 dòng là **một điều kiện cần điều tra**, không phải correction thành công.

### 10.1. Kết quả sau E1

~~~sql
SELECT order_id,amount_vnd,row_version
FROM dq_demo_orders_current
WHERE order_id = 'O103';

SELECT SUM(amount_vnd) AS current_total_vnd
FROM dq_demo_orders_current;
~~~

Kết quả:

| order_id | amount_vnd | row_version |
|---|---:|---:|
| O103 | **125000** | **2** |

Tổng current giờ là **955.000 VND**, khớp tổng hóa đơn tham chiếu. Dòng raw O103 vẫn có `amount_vnd=1250000`, bảo toàn bằng chứng lỗi nguồn.

## 11. PostgreSQL: một correction sai đã commit trên O104

Giả sử một thao tác thủ công khác gửi yêu cầu thay O104 **90.000 → 900.000 VND** dù hóa đơn thật vẫn là 90.000. Đó là **lỗi chỉnh sửa**, không phải lỗi nguồn ban đầu.

Đoạn sau cố ý mô phỏng **kiểm soát nghiệp vụ yếu**: có ticket và tên người duyệt được ghi nhận nhưng **không kiểm tra amount mới với invoice**. Nó nhằm cho thấy **audit đầy đủ không bảo đảm sửa đúng**, không phải mẫu cho phép bỏ qua validation trong production.

~~~sql
BEGIN;

DO $$
DECLARE
    v_change_id BIGINT;
BEGIN
    WITH updated AS (
        UPDATE dq_demo_orders_current AS c
        SET amount_vnd = 900000,
            row_version = c.row_version + 1,
            updated_at = clock_timestamp()
        WHERE c.order_id = 'O104'
          AND c.row_version = 1
          AND c.amount_vnd = 90000
        RETURNING c.order_id, c.row_version
    )
    INSERT INTO dq_demo_order_changes (
        request_id,order_id,change_kind,
        before_amount_vnd,after_amount_vnd,
        version_before,version_after,reverts_change_id,
        reason_code,evidence_ref,actor_id,approved_by
    )
    SELECT
        'req-mistake-O104-1',order_id,'CORRECTION',
        90000,900000,
        row_version-1,row_version,NULL,
        'MANUAL_OVERRIDE','ticket/T104',
        'analyst-02','steward-02'
    FROM updated
    RETURNING change_id INTO v_change_id;

    IF v_change_id IS NULL THEN
        RAISE EXCEPTION
            'O104 guard failed: wrong version/before value';
    END IF;
END
$$;

COMMIT;
~~~

Sau E2:

- O103 vẫn **125.000 VND, version 2**.
- O104 thành **900.000 VND, version 2**.
- Tổng current tăng **810.000** so với trạng thái sau E1:

\[
955000+(900000-90000)=\boxed{1765000\text{ VND}}.
\]

- Hóa đơn tham chiếu vẫn tổng **955.000 VND**.
- Chênh lệch mới do O104 là **+810.000 VND**, được rule accuracy/reconciliation phát hiện.

Điều ta muốn làm **không phải** phục hồi toàn bộ bảng về trước E1, vì như vậy **O103 lại sai**. Ta chỉ muốn đảo **E2 trên O104**, có kiểm tra rằng O104 **chưa bị ai sửa tiếp**.

## 12. Khôi phục đúng phạm vi: rollback event chứ không UPDATE lùi mù quáng

Khi E2 đã commit, một lần chạy `ROLLBACK;` ở transaction mới **không tác động đến E2**. Cần một change bù trừ:

~~~text
Event E2:
  order=O104, before=90000, after=900000,
  version=1→2, change_kind=CORRECTION

Event E3 (compensating change):
  order=O104, before=900000, after=90000,
  version=2→3, change_kind=ROLLBACK,
  reverts_change_id=E2.change_id
~~~

**Điều kiện rollback an toàn:**

1. Xác định đúng `change_id` gốc E2 và `order_id`.
2. E2 là change có thể hoàn tác theo policy, chưa có rollback trước đó.
3. **Current amount = after của E2**.
4. **Current version = version_after của E2**, tức không có sửa hợp lệ mới hơn.
5. Giá trị đưa trở lại **đúng theo ngữ nghĩa và bằng chứng hiện có**, không chỉ vì nó từng là before value.
6. Phạm vi downstream có thể cần compensation riêng: báo cáo, cache, thanh toán, message đã phát không tự đảo theo DB update.

**Nếu O104 đã có version 3 do một correction hợp lệ khác**, điều kiện 4 không còn đúng. **Không** dùng `UPDATE ... SET amount=90000` một cách mù quáng, vì nó có thể xóa mất giá trị mới đúng. Hãy mở review, tìm trạng thái hợp lệ mong muốn và thực hiện **forward correction có approval** nếu cần.
## 13. PostgreSQL: ghi event hoàn tác E3 an toàn

Đoạn SQL sau đọc E2 từ **nhật ký đã commit**, kiểm tra nó chưa được hoàn tác, xác minh amount **90.000 VND** khớp hóa đơn đang được chấp nhận, rồi cập nhật current **v2→v3** cùng event mới trong một transaction.

~~~sql
BEGIN;

DO $$
DECLARE
    v_original RECORD;
    v_compensating_change_id BIGINT;
BEGIN
    SELECT *
    INTO v_original
    FROM dq_demo_order_changes
    WHERE request_id = 'req-mistake-O104-1'
      AND order_id = 'O104'
      AND change_kind = 'CORRECTION';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Original O104 change not found';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM dq_demo_order_changes
        WHERE reverts_change_id = v_original.change_id
          AND change_kind = 'ROLLBACK'
    ) THEN
        RAISE EXCEPTION
            'O104 change was already compensated';
    END IF;

    -- Tránh phục hồi một before value đã không còn đúng
    -- theo nguồn thẩm quyền hiện hành.
    IF NOT EXISTS (
        SELECT 1
        FROM dq_demo_invoice_reference
        WHERE order_id = v_original.order_id
          AND invoice_amount_vnd =
              v_original.before_amount_vnd
    ) THEN
        RAISE EXCEPTION
            'Before value is not currently authoritative';
    END IF;

    WITH updated AS (
        UPDATE dq_demo_orders_current AS c
        SET amount_vnd = v_original.before_amount_vnd,
            row_version = c.row_version + 1,
            updated_at = clock_timestamp()
        WHERE c.order_id = v_original.order_id
          AND c.row_version = v_original.version_after
          AND c.amount_vnd =
              v_original.after_amount_vnd
        RETURNING c.order_id, c.row_version
    )
    INSERT INTO dq_demo_order_changes (
        request_id,order_id,change_kind,
        before_amount_vnd,after_amount_vnd,
        version_before,version_after,reverts_change_id,
        reason_code,evidence_ref,actor_id,approved_by
    )
    SELECT
        'req-rollback-O104-2',order_id,'ROLLBACK',
        v_original.after_amount_vnd,
        v_original.before_amount_vnd,
        row_version-1,row_version,
        v_original.change_id,
        'REVERT_BAD_EDIT','incident/INC-O104',
        'analyst-03','steward-03'
    FROM updated
    RETURNING change_id INTO v_compensating_change_id;

    IF v_compensating_change_id IS NULL THEN
        RAISE EXCEPTION
            'Cannot rollback: O104 state/version has changed';
    END IF;
END
$$;

COMMIT;
~~~

**Vì sao kiểm tra bản hiện hành trước khi hoàn tác?** Nếu ai đó đã sửa O104 lên version 3 trước lệnh trên, `WHERE row_version = v_original.version_after` sẽ không tìm được dòng, event E3 không được ghi, transaction báo lỗi. Đó là **hành vi đúng**: cần review bản mới trước khi quyết định bù trừ.

**Vì sao phải giữ E2?** Vì không có E2, người kiểm toán không biết O104 đã từng bị sửa sai và có thể đã ảnh hưởng downstream trong khoảng thời gian đó. **E3 không xóa E2**; nó ghi rõ một correction sau này đã đảo giá trị của E2.

**Giới hạn của demo:** kiểm tra `NOT EXISTS` cho event rollback cũ là một guard hữu ích nhưng trong production cần thêm **constraint/unique index hoặc lock theo change gốc** để chống hai rollback đồng thời. Ví dụ:

~~~sql
-- Gợi ý schema production, không chạy trên bảng TEMP
-- nếu muốn để nguyên dữ liệu bài sau khi thực hành:
CREATE UNIQUE INDEX dq_demo_one_rollback_per_change
ON dq_demo_order_changes (reverts_change_id)
WHERE change_kind = 'ROLLBACK';
~~~

Index này ngăn hai event rollback **cùng trỏ một `change_id`**. Nếu một rollback mới cần hoàn tác một rollback cũ, nghiệp vụ phải định nghĩa một **forward correction** hoặc chính sách chuỗi bù trừ riêng, không tự làm đảo qua đảo lại vô hạn.

### 13.1. Kết quả sau E3

~~~sql
SELECT order_id,amount_vnd,row_version
FROM dq_demo_orders_current
WHERE order_id IN ('O103','O104')
ORDER BY order_id;
~~~

| order_id | amount_vnd | row_version |
|---|---:|---:|
| **O103** | **125000** | **2** |
| **O104** | **90000** | **3** |

Current O103 vẫn giữ correction E1, O104 được sửa lại bằng E3.

## 14. PostgreSQL: đọc audit và kiểm tra sau hoàn tác

### 14.1. Dòng sự kiện phải còn nguyên

~~~sql
SELECT
    change_id,request_id,order_id,change_kind,
    version_before,version_after,
    before_amount_vnd,after_amount_vnd,
    reverts_change_id,reason_code
FROM dq_demo_order_changes
ORDER BY change_id;
~~~

Kết quả cốt lõi:

| change_id | order_id | kind | version | before | after | reverts_change_id |
|---:|---|---|---|---:|---:|---:|
| 1 | O103 | CORRECTION | 1 → 2 | 1.250.000 | 125.000 | NULL |
| 2 | O104 | CORRECTION | 1 → 2 | 90.000 | 900.000 | NULL |
| **3** | **O104** | **ROLLBACK** | **2 → 3** | **900.000** | **90.000** | **2** |

Trong bảng này số `change_id` là kỳ vọng của **session demo mới** khi chưa có event khác; ID trong hệ thống thật không nhất thiết liên tiếp và không được dùng làm mốc thời gian nghiệp vụ thay cho timestamp/version có hợp đồng.

### 14.2. Đối soát raw, current và hóa đơn

~~~sql
SELECT
    (SELECT COUNT(*)
     FROM dq_demo_orders_current) AS order_count,

    (SELECT SUM(amount_vnd)
     FROM dq_demo_orders_raw) AS raw_total_vnd,

    (SELECT SUM(amount_vnd)
     FROM dq_demo_orders_current) AS current_total_vnd,

    (SELECT SUM(invoice_amount_vnd)
     FROM dq_demo_invoice_reference)
         AS invoice_total_vnd,

    (SELECT COUNT(*)
     FROM dq_demo_orders_current AS c
     JOIN dq_demo_invoice_reference AS r
       USING (order_id)
     WHERE c.amount_vnd <> r.invoice_amount_vnd)
         AS current_mismatch_orders,

    (SELECT COUNT(*)
     FROM dq_demo_order_changes) AS change_events;
~~~

| order_count | raw_total_vnd | current_total_vnd | invoice_total_vnd | current_mismatch_orders | change_events |
|---:|---:|---:|---:|---:|---:|
| **6** | **2080000** | **955000** | **955000** | **0** | **3** |

**Không “sửa” raw để raw_total khớp current_total.** Raw khác current là điều có thể giải thích bằng **E1**, và E2/E3 triệt tiêu tác động ròng trên O104. Nếu muốn báo cả **raw quality** và **current quality**, cần hai bộ KPI khác biệt, có cùng snapshot được định nghĩa rõ.

### 14.3. Kiểm tra chuỗi before/after không bị đứt

Mỗi event trên cùng order phải nhận `before_amount` đúng bằng `after_amount` của event trước, trừ event đầu dùng raw/current version gốc. Dùng `LAG`:

~~~sql
WITH chain AS (
    SELECT
        order_id,change_id,version_before,version_after,
        before_amount_vnd,after_amount_vnd,
        LAG(version_after) OVER (
            PARTITION BY order_id
            ORDER BY version_after
        ) AS previous_version_after,
        LAG(after_amount_vnd) OVER (
            PARTITION BY order_id
            ORDER BY version_after
        ) AS previous_after
    FROM dq_demo_order_changes
)
SELECT
    order_id,change_id,
    CASE
        WHEN version_after <> version_before + 1
            THEN 'BROKEN_VERSION'
        WHEN previous_version_after IS NOT NULL
         AND version_before <> previous_version_after
            THEN 'VERSION_GAP'
        WHEN previous_after IS NOT NULL
         AND before_amount_vnd <> previous_after
            THEN 'BROKEN_AMOUNT_CHAIN'
        ELSE 'CHAIN_OK'
    END AS chain_check
FROM chain
ORDER BY order_id,version_after;
~~~

Kết quả demo: **ba hàng đều `CHAIN_OK`**.

Đây là kiểm tra **nội bộ change log**, chưa đủ để chứng minh toàn bộ lịch sử đáng tin. Nếu có UPDATE current **đi vòng qua log**, hoặc một sự kiện bị xóa/giả mạo cùng chuỗi, kết quả trên có thể vẫn đẹp. Production nên kiểm tra **version của current đối chiếu event cuối**, event đầu đối chiếu snapshot gốc, quyền/trigger/CDC độc lập và toàn vẹn nhật ký.

### 14.4. Cross-check trạng thái current với event cuối

~~~sql
WITH last_event AS (
    SELECT DISTINCT ON (order_id)
        order_id,version_after,after_amount_vnd
    FROM dq_demo_order_changes
    ORDER BY order_id,version_after DESC
)
SELECT
    c.order_id,c.row_version,c.amount_vnd,
    l.version_after AS logged_last_version,
    l.after_amount_vnd AS logged_last_amount,
    CASE
        WHEN l.order_id IS NULL
         AND c.row_version = 1 THEN 'UNCHANGED_FROM_RAW'
        WHEN l.version_after = c.row_version
         AND l.after_amount_vnd = c.amount_vnd
            THEN 'CURRENT_MATCHES_LAST_EVENT'
        ELSE 'REVIEW_AUDIT_GAP'
    END AS audit_state_check
FROM dq_demo_orders_current AS c
LEFT JOIN last_event AS l
  USING (order_id)
ORDER BY c.order_id;
~~~

Với demo, O103 và O104 khớp event cuối; bốn đơn không có correction còn ở version 1. Trong production, `UNCHANGED_FROM_RAW` chỉ đáng tin nếu **đối chiếu thêm raw state** và hệ thống bảo đảm mọi UPDATE được audit.

## 15. Tái lập các version trước đây mà không sửa current

Audit không chỉ để đếm sự kiện; nó còn giúp trả lời **“giá trị ở version N là gì?”**.

Vì raw ở ví dụ tương ứng **version 1**, mỗi event bổ sung một `version_after`. Có thể dựng lịch sử:

~~~sql
WITH history AS (
    SELECT
        order_id,
        1::INTEGER AS row_version,
        amount_vnd,
        'RAW'::TEXT AS source_kind
    FROM dq_demo_orders_raw

    UNION ALL

    SELECT
        order_id,
        version_after AS row_version,
        after_amount_vnd AS amount_vnd,
        change_kind AS source_kind
    FROM dq_demo_order_changes
)
SELECT
    order_id,row_version,amount_vnd,source_kind
FROM history
WHERE order_id IN ('O103','O104')
ORDER BY order_id,row_version;
~~~

Kết quả:

| order_id | row_version | amount_vnd | source_kind |
|---|---:|---:|---|
| O103 | 1 | 1250000 | RAW |
| O103 | 2 | 125000 | CORRECTION |
| O104 | 1 | 90000 | RAW |
| O104 | 2 | 900000 | CORRECTION |
| O104 | 3 | 90000 | ROLLBACK |

Từ đó có thể giải thích:

- **Ở version 2 của O104**, hệ thống từng tin amount = 900.000.
- **Ở version 3 của O104**, amount hiện hành là 90.000.
- Không làm mất giá trị **O103 v1** dù O103 đã được sửa đúng.

**Lưu ý:** version sequence không tự thay thế **transaction time**. Nếu muốn khôi phục toàn bộ bảng tại *10:35 ngày 10/12*, phải lưu đủ commit/recorded time và snapshot/CDC của **mọi nguồn**, xét transaction đồng thời. Một changelog mức record thiếu ngữ cảnh có thể không đủ để tái dựng **global database state**.

### 15.1. Event log và snapshot phải cùng chính sách schema version

Giả sử tháng sau trường `amount_vnd` đổi kiểu, hoặc tách thành `net_amount`, `tax_amount`. Replay event cũ trên schema mới không thể chỉ gán một số cũ vào cột mới. Cần:

- Lưu **event schema version** và **mapping version**.
- Có migration/replay adapter đã kiểm thử.
- Snapshot tại các checkpoint; replay sự kiện sau checkpoint.
- Hash/manifest theo version để so kết quả replay.
- Giữ raw representation và unit; tránh mất thông tin khi ép kiểu.
- Định nghĩa phép xử lý event cũ **không còn tương thích**: REVIEW/NOT_REPLAYABLE thay vì silently truncate.

**Event sourcing không miễn nhiễm với lỗi**: replay sai thứ tự, đổi schema không quản lý hoặc lặp event sẽ tạo current khác nhau giữa hai lần dựng.

## 16. Tránh mất cập nhật đồng thời và nhân đôi yêu cầu

### 16.1. Optimistic concurrency control

Giả sử hai nhân viên cùng đọc O104 ở version 2:

- Người A muốn hoàn tác sai lệch thành 90.000.
- Người B đã xác minh một giá trị mới, sửa thành giá trị khác theo policy và commit version 3 trước.

Nếu người A làm UPDATE không có guard, thao tác của A có thể **ghi đè** thay đổi đúng mới nhất của B. Với điều kiện:

~~~sql
UPDATE dq_demo_orders_current
SET amount_vnd = 90000,
    row_version = row_version + 1
WHERE order_id = 'O104'
  AND row_version = 2
  AND amount_vnd = 900000;
~~~

nếu row đã là v3, **0 rows** được update. Ứng dụng phải coi đó là **version conflict** và yêu cầu review, **không** báo correction thành công.

**Chỉ version check chưa đủ cho mọi trường hợp.** Cần xác minh **định danh và value expectation**, nhất là khi snapshot có thể bị thay/khôi phục hoặc khi thao tác cùng đối tượng nhưng field khác. Với hệ thống đa tenant, luôn mang `tenant_id` hoặc composite key vào điều kiện sửa.

### 16.2. Row locks và optimistic locking bổ sung cho nhau

- `UPDATE` PostgreSQL sẽ có khóa ghi ở row; các update cùng row không đồng thời sửa tự do.
- `SELECT ... FOR UPDATE` có thể dùng nếu cần đọc nhiều điều kiện rồi update trong một transaction.
- `WHERE row_version = expected` phát hiện **stale client state** ngay cả khi DB tuần tự hóa các update.
- Với sửa nhiều record/aggregate, phải xét **isolation level, lock order, deadlocks và write-skew**; một row version đơn lẻ không bảo đảm consistency giữa nhiều bảng.
- Khi retry một transaction bị lỗi do serialization/deadlock, phải **tính lại điều kiện và bằng chứng theo snapshot phù hợp**, không tự áp after value cũ lên trạng thái mới.

### 16.3. Idempotency key không chỉ là khóa UNIQUE

Trong bảng audit, `request_id` có `UNIQUE`. Điều đó ngăn lưu **hai events cùng request_id** vào ledger. Tuy nhiên, để API thật sự **idempotent** với retries:

1. Client tạo **`request_id` ổn định** cho một ý định sửa.
2. Server lưu **canonical request payload hoặc hash có version**.
3. Khi nhận request trùng, so payload: **trùng hệt** → trả lại kết quả đã commit, **không sửa lại**; cùng key nhưng payload khác → trả **CONFLICT**.
4. Kết quả và trạng thái phải được lưu **trong cùng transaction** với change.
5. Nếu request vẫn đang xử lý, quyết định rõ `IN_PROGRESS/RETRY_AFTER`.
6. Nếu client timeout sau commit, retry phải **truy vấn lại change đã commit** thay vì tạo correction mới.

Trong SQL demo, nếu cố chạy lại chính transaction E1, version guard hoặc `UNIQUE(request_id)` sẽ **từ chối**, thay vì phát lại thành công một cách idempotent. Đó là **at-most-once guard tại DB**, không phải API idempotency hoàn chỉnh. Phần Java sau minh họa việc **trả lại event cũ khi cùng payload**.

### 16.4. Một request tạo nhiều field changes

Nếu sửa đồng thời `amount`, `currency` và `tax`:

- Nên coi là **một correction request có scope nhiều field**, chấm validation cho toàn bộ record.
- Ghi `before_image` và `after_image` có schema version, hoặc từng field change với chung `transaction_id`.
- Không cho amount đổi nhưng currency cũ, làm record nửa sửa.
- Rollback phải xác minh **mọi field liên quan** chưa bị thay hợp lệ sau đó.
- Tách quyền phê duyệt cho thay đổi có rủi ro cao.

Không ép mô hình một cột `amount_vnd` của demo lên mọi loại dữ liệu. Nó minh họa một **đơn vị thay đổi**, không quy định mọi correction chỉ có một trường.

## 17. SQL transaction chưa xử lý được side effect ngoài DB

Giả sử sau E2, một consumer đã nhận event qua message broker và xuất báo cáo:

~~~text
Current DB: O104 = 900000 (E2 đã commit)
Message broker: "ORDER_UPDATED O104 amount=900000"
BI: snapshot ngày 10/12 có số tiền bị phóng đại
Payment API: có thể đã nhận lệnh dựa trên giá trị sai
~~~

E3 sửa current về 90.000 **không tự thu hồi** tất cả hậu quả này.

### 17.1. Transactional outbox

Một thiết kế thực tế:

1. Trong **cùng DB transaction** với UPDATE current và INSERT change log, INSERT một **outbox event** tham chiếu `change_id`.
2. Consumer/relay đọc outbox sau commit, publish lên broker.
3. Consumer downstream dùng **event ID/idempotency key** để xử lý trùng an toàn.
4. Khi E3 được commit, phát **compensating event mới**, không âm thầm xóa E2 khỏi queue.
5. Theo dõi **outbox lag, publish retries, dead letters và downstream ack**.

Schema phác thảo:

~~~sql
-- Phác thảo kiến trúc, không phải phần bắt buộc
-- để thực hiện ba transaction TEMP ở ví dụ trước.
CREATE TEMP TABLE dq_demo_outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    change_id BIGINT NOT NULL UNIQUE
        REFERENCES dq_demo_order_changes(change_id),
    topic_name TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    published_at TIMESTAMPTZ
);
~~~

Muốn có **atomicity**, INSERT outbox phải nằm trong **transaction tạo change**, không chạy riêng sau COMMIT. Bảng mẫu được nêu để giải thích kiến trúc; ba transaction demo phía trước **chưa ghi outbox**.

### 17.2. Khi downstream có side effect không đảo được

- **Báo cáo BI:** có thể backfill và phát hành restatement có phiên bản.
- **Cache/search index:** rebuild hoặc upsert bản mới theo event version.
- **ML feature store:** sửa feature snapshot/recompute model inputs với lineage.
- **Hệ thống thanh toán:** có thể cần **refund/adjustment nghiệp vụ** có phê duyệt; UPDATE bảng dữ liệu không hủy một khoản chuyển tiền đã thực hiện.
- **Thông báo cho khách hàng:** không thể “xóa ký ức” người đã nhận email; có thể gửi thông báo đính chính và audit.
- **External partner:** cần giao thức bù trừ, acknowledgments và SLA.

Không gọi một bản ghi được “khôi phục hoàn toàn” nếu chỉ current DB đã đúng mà downstream vẫn đang dùng giá trị sai.

## 18. Backup, PITR và rollback ứng dụng: không thay thế nhau

| Cơ chế | Phục hồi được gì | Hạn chế |
|---|---|---|
| **Application compensating change** | Một thay đổi nghiệp vụ cụ thể có before/after và điều kiện | Cần biết đúng change gốc, không đảo side effects tự động |
| **CDC log** | Thay đổi committed để replay/replicate theo cấu hình | Có thể thiếu reason/approval, retention có giới hạn |
| **Database backup** | Một snapshot dữ liệu ở thời điểm backup | Thường không đủ độ mịn để khôi phục đúng 1 record |
| **WAL/PITR** | DB vào một thời điểm trong phạm vi có backup+WAL đầy đủ | Có nguy cơ mất/thay đổi hợp lệ sau mốc restore nếu restore đè |
| **Versioned object storage** | Các object/snapshot trong data lake | Cần manifest và version của transformation |
| **Business replay/rebuild** | Tái dựng kết quả từ raw + rule + reference snapshots | Phụ thuộc reproducibility và input completeness |

### 18.1. RPO và RTO

- **RPO (Recovery Point Objective):** mức mất dữ liệu theo thời gian có thể chấp nhận khi phục hồi sau sự cố.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.

Hai chỉ số thuộc **kế hoạch phục hồi hệ thống**, khác với việc một nhân viên cần undo một correction cụ thể. Backup/PITR phải được **thử restore định kỳ**, kiểm tra cả dữ liệu, quyền, schema, encryption keys, index, liên kết bên ngoài và thời gian hoàn thành thực tế.

### 18.2. Vì sao không PITR production về trước E2?

Nếu E1 hợp lệ xảy ra trước E2 và hàng trăm thay đổi hợp lệ khác cũng đã commit sau E2, restore toàn DB về thời điểm trước E2 có thể **xóa nhiều sửa đổi đúng**. Với lỗi cục bộ O104 có lịch sử rõ, **compensating change** thường phù hợp hơn.

PITR hữu ích khi lỗi **xóa hỏng diện rộng**, mất các bảng thiết yếu hoặc audit/current đều không đáng tin, nhưng cần kế hoạch **reconcile/replay các thay đổi hợp lệ** sau mốc phục hồi, không bấm restore trực tiếp lên production mà không đánh giá blast radius.

## 19. Java 17: mô phỏng current, audit, version guard và replay

Đoạn Java dưới đây **không cần thư viện ngoài JDK 17** và tái lập chính xác ba sự kiện. Nó sử dụng `record`, `Map` và một phương thức `synchronized apply` để minh họa:

- **Raw** và **reference** giữ bất biến trong mô phỏng.
- **Current** có `version`, chỉ sửa khi khớp `expectedVersion` và `expectedBefore`.
- Mỗi change lưu **command, before/after, before/after version và ID event gốc được hoàn tác**.
- **Cùng request_id + cùng payload** → trả lại event cũ; **cùng request_id + payload khác** → từ chối.
- Không hoàn tác nếu current đã không còn ở đúng version/after của change gốc.
- In total/mismatch qua từng trạng thái để đối chiếu phần SQL.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class AuditedCorrectionDemo {
    enum Kind { CORRECTION, ROLLBACK }

    record State(long amountVnd, int version) {}

    record Command(
        String requestId,
        String orderId,
        int expectedVersion,
        long expectedBefore,
        long proposedAfter,
        Kind kind,
        String revertsRequestId,
        String reasonCode,
        String evidenceRef,
        String actorId,
        String approvedBy
    ) {}

    record Change(
        long changeId,
        Command command,
        long beforeAmount,
        long afterAmount,
        int versionBefore,
        int versionAfter,
        Long revertsChangeId
    ) {}

    static final class Ledger {
        private final Map<String, Long> raw;
        private final Map<String, Long> invoice;
        private final Map<String, State> current =
            new LinkedHashMap<>();
        private final List<Change> events = new ArrayList<>();
        private final Map<String, Change> byRequest =
            new HashMap<>();

        Ledger(
            Map<String, Long> rawValues,
            Map<String, Long> invoiceValues
        ) {
            raw = Map.copyOf(rawValues);
            invoice = Map.copyOf(invoiceValues);
            for (var entry : rawValues.entrySet()) {
                current.put(entry.getKey(),
                    new State(entry.getValue(), 1));
            }
        }

        synchronized Change apply(Command cmd) {
            Change already = byRequest.get(cmd.requestId());

            // Idempotent replay: cùng command, không nhân đôi.
            if (already != null) {
                if (!already.command().equals(cmd)) {
                    throw new IllegalStateException(
                        "Request ID reused with different payload");
                }
                return already;
            }

            State before = current.get(cmd.orderId());
            if (before == null) {
                throw new IllegalStateException(
                    "Unknown order: " + cmd.orderId());
            }
            if (before.version() != cmd.expectedVersion()
                    || before.amountVnd() != cmd.expectedBefore()) {
                throw new IllegalStateException(
                    "STALE_VERSION_OR_BEFORE_VALUE");
            }
            if (cmd.proposedAfter() <= 0
                    || cmd.proposedAfter() == before.amountVnd()) {
                throw new IllegalArgumentException(
                    "Invalid or no-op amount change");
            }
            if (cmd.evidenceRef() == null
                    || cmd.evidenceRef().isBlank()
                    || cmd.approvedBy() == null
                    || cmd.approvedBy().isBlank()) {
                throw new IllegalArgumentException(
                    "Missing evidence or approval reference");
            }

            Long revertsId = null;
            if (cmd.kind() == Kind.ROLLBACK) {
                Change original =
                    byRequest.get(cmd.revertsRequestId());
                if (original == null
                        || original.command().kind()
                            != Kind.CORRECTION
                        || !original.command().orderId()
                            .equals(cmd.orderId())
                        || original.afterAmount()
                            != cmd.expectedBefore()
                        || original.beforeAmount()
                            != cmd.proposedAfter()
                        || original.versionAfter()
                            != cmd.expectedVersion()) {
                    throw new IllegalStateException(
                        "Rollback target is not current");
                }

                for (Change e : events) {
                    if (e.revertsChangeId() != null
                        && e.revertsChangeId()
                            == original.changeId()) {
                        throw new IllegalStateException(
                            "Already compensated");
                    }
                }
                revertsId = original.changeId();

                // Demo: đối soát giá trị quay về với hóa đơn.
                if (invoice.getOrDefault(
                        cmd.orderId(), -1L)
                        != cmd.proposedAfter()) {
                    throw new IllegalStateException(
                        "Rollback amount not authoritative");
                }
            } else if (cmd.revertsRequestId() != null) {
                throw new IllegalArgumentException(
                    "Regular correction cannot carry revert ID");
            }

            // Chỉ chấp nhận reason có hợp đồng đối soát
            // nếu after amount thật sự khớp reference.
            if ("INVOICE_RECONCILED".equals(cmd.reasonCode())
                && invoice.getOrDefault(
                    cmd.orderId(), -1L)
                    != cmd.proposedAfter()) {
                throw new IllegalStateException(
                    "Invoice evidence mismatch");
            }

            Change event = new Change(
                events.size() + 1L,
                cmd,
                before.amountVnd(),
                cmd.proposedAfter(),
                before.version(),
                before.version() + 1,
                revertsId
            );

            current.put(cmd.orderId(),
                new State(cmd.proposedAfter(),
                    before.version() + 1));
            events.add(event);
            byRequest.put(cmd.requestId(), event);
            return event;
        }

        synchronized long rawTotal() {
            return raw.values().stream()
                .mapToLong(Long::longValue).sum();
        }

        synchronized long invoiceTotal() {
            return invoice.values().stream()
                .mapToLong(Long::longValue).sum();
        }

        synchronized long currentTotal() {
            return current.values().stream()
                .mapToLong(State::amountVnd).sum();
        }

        synchronized long mismatchCount() {
            return current.entrySet().stream()
                .filter(e ->
                    e.getValue().amountVnd()
                    != invoice.get(e.getKey()))
                .count();
        }

        synchronized State state(String orderId) {
            return current.get(orderId);
        }

        synchronized int eventCount() {
            return events.size();
        }

        synchronized long touchedOrders() {
            Set<String> ids = new HashSet<>();
            for (Change e : events) {
                ids.add(e.command().orderId());
            }
            return ids.size();
        }
    }

    static void printStatus(String label, Ledger ledger) {
        System.out.printf(Locale.ROOT,
            "%s total=%d mismatches=%d%n",
            label, ledger.currentTotal(),
            ledger.mismatchCount());
    }

    public static void main(String[] args) {
        Map<String, Long> raw = new LinkedHashMap<>();
        raw.put("O101", 120000L);
        raw.put("O102", 200000L);
        raw.put("O103", 1250000L);
        raw.put("O104", 90000L);
        raw.put("O105", 180000L);
        raw.put("O106", 240000L);

        Map<String, Long> invoices = Map.of(
            "O101", 120000L,
            "O102", 200000L,
            "O103", 125000L,
            "O104", 90000L,
            "O105", 180000L,
            "O106", 240000L
        );

        Ledger ledger = new Ledger(raw, invoices);
        System.out.printf(Locale.ROOT,
            "raw_total=%d invoice_total=%d%n",
            ledger.rawTotal(), ledger.invoiceTotal());
        printStatus("start", ledger);

        Command fix = new Command(
            "req-fix-O103-1","O103",1,1250000,125000,
            Kind.CORRECTION,null,"INVOICE_RECONCILED",
            "invoice/O103","analyst-01","steward-01"
        );
        ledger.apply(fix);
        printStatus("after_fix", ledger);

        // Demo một thay đổi sai đã có log nhưng thiếu
        // kiểm tra nghiệp vụ, phải tạo change bù trừ.
        Command mistaken = new Command(
            "req-mistake-O104-1","O104",1,90000,900000,
            Kind.CORRECTION,null,"MANUAL_OVERRIDE",
            "ticket/T104","analyst-02","steward-02"
        );
        ledger.apply(mistaken);
        printStatus("after_mistake", ledger);

        Command undo = new Command(
            "req-rollback-O104-2","O104",2,900000,90000,
            Kind.ROLLBACK,"req-mistake-O104-1",
            "REVERT_BAD_EDIT","incident/INC-O104",
            "analyst-03","steward-03"
        );
        Change rollbackEvent = ledger.apply(undo);
        printStatus("after_rollback", ledger);

        State o103 = ledger.state("O103");
        State o104 = ledger.state("O104");
        System.out.printf(Locale.ROOT,
            "O103 amount=%d version=%d%n",
            o103.amountVnd(), o103.version());
        System.out.printf(Locale.ROOT,
            "O104 amount=%d version=%d%n",
            o104.amountVnd(), o104.version());
        System.out.printf(Locale.ROOT,
            "events=%d touched_orders=%d%n",
            ledger.eventCount(), ledger.touchedOrders());

        // Retry trùng payload: không tạo event thứ 4.
        Change retried = ledger.apply(undo);
        System.out.println("replay_same_event="
            + (rollbackEvent.changeId() == retried.changeId()));

        // Một request mới dùng before/version đã cũ
        // phải bị từ chối thay vì ghi đè current v3.
        boolean staleRejected = false;
        try {
            ledger.apply(new Command(
                "req-stale-O104-3","O104",2,900000,80000,
                Kind.CORRECTION,null,"MANUAL_OVERRIDE",
                "ticket/stale","analyst-04","steward-04"
            ));
        } catch (IllegalStateException ex) {
            staleRejected = true;
        }
        System.out.println("stale_rejected=" + staleRejected);
    }
}
~~~

Kết quả dự kiến:

~~~text
raw_total=2080000 invoice_total=955000
start total=2080000 mismatches=1
after_fix total=955000 mismatches=0
after_mistake total=1765000 mismatches=1
after_rollback total=955000 mismatches=0
O103 amount=125000 version=2
O104 amount=90000 version=3
events=3 touched_orders=2
replay_same_event=true
stale_rejected=true
~~~

### 19.1. Điều quan trọng về độ bền của ví dụ Java

Đoạn Java này minh họa **quy tắc logic**, **không phải cơ chế lưu audit production**:

- `synchronized` chỉ bảo vệ truy cập giữa các thread **trên cùng một instance**.
- `Map` và `List` trong RAM **mất khi process chết**, không có durability.
- Thay current rồi thêm event trong RAM không có **crash-atomicity**.
- Không được dùng mô phỏng để tuyên bố đã đạt transaction, phục hồi hoặc audit bảo mật.
- Triển khai thực bằng **JDBC transaction** hoặc một hệ lưu trữ giao dịch với `commit/rollback`, cùng các constraint/permissions như SQL.
- Cần bổ sung signed identity, authorization policy, tenant scope, schema version, source reference version và event/outbox delivery.

Java 17 thực thi chương trình in-memory bằng `javac AuditedCorrectionDemo.java` rồi `java AuditedCorrectionDemo` trong môi trường có JDK 17. Mã không yêu cầu thư viện JDBC để chạy phần minh họa.

### 19.2. Phác thảo transaction JDBC khi dùng PostgreSQL thật

Đối với ứng dụng Java sử dụng JDBC, trình tự tối thiểu:

~~~java
// conn là java.sql.Connection đã cấu hình
// và được cấp quyền phù hợp.
conn.setAutoCommit(false);
try {
    // 1. Xác minh actor/approval và nguồn tham chiếu.
    // 2. SELECT row/version FOR UPDATE nếu cần.
    // 3. UPDATE ... WHERE id=? AND version=? AND old_value=?.
    // 4. Kiểm tra updateCount == 1.
    // 5. INSERT change event + request_id duy nhất.
    // 6. INSERT outbox nếu có consumer bên ngoài.
    // 7. Kiểm tra các ràng buộc và commit.
    conn.commit();
} catch (Exception ex) {
    conn.rollback();
    throw ex;
} finally {
    conn.setAutoCommit(true);
}
~~~

Đây chỉ là **khung mã minh họa trình tự**, không phải ví dụ JDBC hoàn chỉnh có thể chạy độc lập: cần datasource, PreparedStatement, parameters, xử lý SQL exceptions và driver PostgreSQL. Với production, phải quản trị transaction qua framework hoặc unit-of-work rõ ràng và **không swallow exception** sau khi updateCount bằng 0.

## 20. Audit là một phần chất lượng dữ liệu, không chỉ logging

Một số chỉ số nên theo dõi:

| KPI | Công thức hoặc đơn vị | Ý nghĩa |
|---|---|---|
| **Committed corrections** | Số event correction đã commit | Lưu lượng thay đổi |
| **Compensating rollback count** | Số event rollback đã commit | Khả năng có sửa nhầm hoặc chính sách hoàn tác |
| **Distinct touched records** | Số khóa record phân biệt có change | Không nhầm với số events |
| **Audit completeness** | Changes đã commit có log hợp lệ / changes committed kỳ vọng | Cần cơ chế đối chiếu độc lập |
| **Audit chain integrity** | Tỷ lệ chuỗi version/before-after khớp | Không chứng minh giá trị sau sửa đúng |
| **Idempotent retry success** | Duplicate requests được nhận diện/đáp đúng / duplicate requests | Ngăn nhân đôi change |
| **Version conflict rate** | Request bị chặn vì state thay đổi / requests | Phát hiện stale clients |
| **Approval/evidence coverage** | Events có bằng chứng/quyền hợp lệ / events cần có | Chống sửa tùy tiện |
| **Post-correction validity rate** | Record vượt qua domain/checks sau sửa / record đã sửa có thể kiểm | Sửa số sai nhưng tạo lỗi mới? |
| **Reference mismatch rate** | Số record lệch nguồn có thẩm quyền / record đối soát được | Accuracy đã xác minh |
| **Rollback latency** | Từ lúc phát hiện sửa sai đến lúc hoàn tất bù trừ | Tính kịp thời trong xử lý |
| **Downstream retest coverage** | Hệ thống/bảng affected đã tái kiểm / expected affected | Tránh sửa current nhưng bỏ quên BI |
| **Uncompensated external side effects** | Side effects chưa xử lý / side effects cần xử lý | Rủi ro còn tồn tại |
| **Restore test success/RTO/RPO** | Kết quả diễn tập, thời gian và mức khôi phục | Độ tin cậy của DR plan |

Không có một công thức “quality score sau sửa” phổ quát. Một bản ghi có **đủ audit metadata** vẫn có thể mang giá trị sai; ngược lại, bản ghi sửa đúng nhưng **không có trace** có thể không đạt tiêu chuẩn kiểm toán và phục hồi.

### 20.1. Các KPI cụ thể trong bộ ví dụ

| Chỉ số | Raw ban đầu | Current sau E1 | Current sau E2 | Current sau E3 |
|---|---:|---:|---:|---:|
| **Tổng VND** | 2.080.000 | 955.000 | 1.765.000 | **955.000** |
| **Số đơn lệch hóa đơn** | **1/6** | **0/6** | **1/6** | **0/6** |
| **Số event đã commit tích lũy** | 0 | 1 | 2 | **3** |
| **Version O103** | 1 | **2** | 2 | 2 |
| **Version O104** | 1 | 1 | **2** | **3** |
| **Số record touched tích lũy** | 0 | 1 | 2 | **2** |

Tỷ lệ mismatch theo số bản ghi của raw là **1/6 ≈ 16,67%**, của current cuối là **0/6 = 0%** trên những đơn đã đối soát. Không được suy ra “accuracy toàn hệ thống đã 100%” nếu sáu đơn chỉ là dataset demo hoặc nếu các thuộc tính khác chưa được kiểm.

### 20.2. Phân loại trạng thái issue và correction

Một workflow dễ audit có thể có:

~~~text
DETECTED
  -> TRIAGED
  -> EVIDENCE_REQUESTED
  -> APPROVED_FOR_CORRECTION
  -> APPLYING
  -> COMMITTED
  -> REVALIDATED
  -> CLOSED

Nếu phát hiện sửa sai sau COMMITTED:
  -> BAD_CHANGE_CONFIRMED
  -> COMPENSATION_APPROVED
  -> COMPENSATED
  -> DOWNSTREAM_RECONCILED
  -> CLOSED_WITH_RESTATED_RESULT

Các trạng thái khác:
  PENDING_EVIDENCE
  REJECTED_REQUEST
  VERSION_CONFLICT
  QUARANTINED
  RECOVERY_BLOCKED
~~~

**Không đồng nhất `COMMITTED` với `RESOLVED`.** Commit chỉ chứng minh giao dịch ghi xong. Resolved đòi hỏi **đối soát dữ liệu và kiểm tra downstream** thành công.

## 21. Quyền truy cập, bảo mật và nhật ký kiểm toán

Audit thường chứa thông tin có tính nhạy cảm: người sửa, mã khách hàng, giá trị tài chính, chứng từ và thời gian thực hiện. Bảo vệ chúng là một phần thiết kế.

### 21.1. Tối thiểu hóa dữ liệu và phân quyền

- Dùng **RBAC/ABAC** cho quyền sửa theo nguồn, loại dữ liệu và môi trường.
- Phân biệt **người yêu cầu**, **người phê duyệt**, **người thực thi** theo mức trọng yếu.
- Với tài chính/nhận dạng, cân nhắc **two-person approval** và kiểm soát xung đột lợi ích.
- Lưu **evidence reference** thay vì đính toàn bộ chứng từ, mật khẩu hoặc thông tin định danh vào log plaintext.
- Che/giới hạn xem before/after nhạy cảm; lưu hash hoặc encrypted value theo policy, nhưng phải bảo đảm có cơ chế khôi phục hợp pháp khi cần.
- Đặt retention, backup và quyền xóa theo nghĩa vụ pháp lý/riêng tư tương ứng.
- Không tin `actor_id` do client tự gửi nếu server không kiểm tra danh tính; dùng identity đã xác thực.
- Tách quyền **INSERT audit** khỏi quyền **UPDATE/DELETE audit**, và giám sát hoạt động quyền cao.

### 21.2. Giá trị hash có giúp chống sửa log?

Một **hash chain** trên các event có thể hỗ trợ phát hiện event bị thay khi có **điểm neo đáng tin**:

\[
h_i=H(h_{i-1}\parallel \mathrm{canonicalEvent}_i).
\]

Nhưng hash chain chỉ có ích nếu:

1. Canonicalization ổn định theo schema/version.
2. Hash được ghi nhận ở nơi hoặc với cơ chế **không thể âm thầm sửa đồng thời với log**.
3. Có bảo vệ khóa nếu dùng chữ ký/HMAC và có quản trị rotate/revoke.
4. Có kiểm tra định kỳ, alert khi chain đứt, và retained verification material.

**Chỉ tạo một cột SHA-256 cạnh payload không đủ để chứng minh tính bất biến** nếu người có quyền có thể sửa cả payload và hash. Cũng không nên đưa secret hoặc dữ liệu định danh chưa được bảo vệ vào log chỉ để đủ dấu vết.

## 22. Quy trình xử lý một correction sai ở production

~~~mermaid
flowchart TD
    A["Phát hiện current sai / rollback request"] --> B["Xác minh finding và phạm vi"]
    B --> C["Đọc raw, change log, reference, downstream lineage"]
    C --> D{"Change gốc và sự thật đã rõ?"}
    D -- "Chưa" --> U["HOLD / PENDING_EVIDENCE"]
    D -- "Rõ" --> E["Xác minh permission và approval"]
    E --> F["Kiểm tra current expected version/old value"]
    F --> G{"State còn đúng để undo?"}
    G -- "Không" --> H["VERSION_CONFLICT / forward correction review"]
    G -- "Có" --> I["DB transaction: update + compensating event + outbox"]
    I --> J["Re-run validity/accuracy/consistency/uniqueness rules"]
    J --> K{"Recheck PASS?"}
    K -- "Không" --> L["QUARANTINE + tiếp tục điều tra"]
    K -- "Có" --> M["Replay/backfill/restatement downstream"]
    M --> N["So metrics, close incident, audit review"]
    U --> N
    H --> N
    L --> N
~~~

Thứ tự hành động khuyến nghị:

1. **Khoanh vùng:** record nào, source/tenant/partition nào, đã publish tới đâu.
2. **Đóng băng bằng chứng:** raw snapshot, log, ticket, approval, reference và các output đã ảnh hưởng.
3. **Xác minh authority:** nguồn nào đúng tại thời điểm nghiệp vụ, có correction chồng nhau không.
4. **Chọn hành động:** transaction rollback nếu chưa commit; compensating change nếu đã commit; forward correction nếu current có version mới hơn; PITR nếu hỏng dữ liệu diện rộng và có kế hoạch.
5. **Bảo đảm idempotency/concurrency:** expected old/version, request ID, conflict handling.
6. **Thực hiện nguyên tử:** current + change event + outbox nếu cùng DB.
7. **Tái chạy rule chất lượng:** completeness, validity, accuracy, consistency, uniqueness, timeliness và referential integrity khi liên quan.
8. **Đối soát dữ liệu tổng hợp:** sums, counts, joins, invoice/reference và sự khác biệt do correction.
9. **Khôi phục downstream:** backfill, correction events, restatement, thông báo owner.
10. **Đóng vòng học tập:** postmortem root cause, thêm guard/bộ kiểm thử để lỗi chỉnh sửa không tái diễn.

### 22.1. Hard gate trước khi publish

Một số tình huống **không nên chờ tới khi có báo cáo sai**:

- Amount lớn hơn hoặc nhỏ hơn chứng từ có thẩm quyền vượt mức dung sai đã duyệt.
- ID người thụ hưởng/khách hàng chưa đối soát.
- Correction làm mất **uniqueness** của business key.
- Correction làm khóa ngoại không còn tham chiếu được.
- Nạp thiếu event/partition quan trọng hoặc chỉnh time khiến chuỗi sự kiện nghiệp vụ mâu thuẫn.
- Không có approval bắt buộc đối với một loại dữ liệu trọng yếu.

Khi hard gate FAIL, phải quyết định **rollback transaction chưa commit**, **quarantine** hoặc **chặn publish**, thay vì cứ commit rồi dự kiến sửa sau.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| UPDATE không có before/version guard | Lost update, sửa record đã thay đổi | Expected version + before value |
| Ghi current rồi mới ghi log ở transaction khác | State thay nhưng audit thiếu | Atomic transaction |
| Xóa audit event sau khi sửa nhầm | Mất bằng chứng và lịch sử | Append-only compensation |
| Dùng ROLLBACK sau khi đã COMMIT | Không hoàn tác gì | Compensating transaction |
| Phục hồi cả bảng để sửa một đơn | Làm mất correction đúng của đơn khác | Khôi phục đúng change/record |
| Undo E2 khi O104 đã có v3 hợp lệ | Ghi đè bản mới | Version guard; forward correction |
| Coi ticket/approval là chứng cứ accuracy | Người có quyền vẫn có thể nhập sai | Đối soát nguồn có thẩm quyền |
| Không có request ID | Retry tạo double correction | Stable idempotency key + payload check |
| Cùng request ID nhưng payload khác vẫn được nhận | Lịch sử không nhất quán | CONFLICT, không auto-reuse |
| Chỉ audit current DB, không audit downstream | BI/broker còn giá trị sai | Outbox + lineage + replay |
| Coi backup là audit log | Không biết ai sửa/vì sao | Giữ before/after/evidence |
| Coi CDC là đầy đủ approval | Không có reason/owner | Business audit riêng |
| Chỉ so tổng tiền, không so từng bản ghi | Sai số có thể bù trừ | Record-level reconciliation |
| Gộp mọi change thành một incident | Ẩn số record và finding | Đếm đúng grain |
| Không lưu source/tenant/version | Gộp nhầm thực thể | Composite identity + snapshot |
| Không version schema của event | Replay phá dữ liệu mới | Migration adapter có kiểm thử |
| Log PII và chứng từ plaintext quá rộng | Lộ dữ liệu nhạy cảm | ACL, encryption, reference, retention |
| Tự sửa raw cho khớp current | Mất dấu vết lỗi nguồn | Raw immutable, canonical versioned |
| Bỏ qua dữ liệu đến muộn | Correction sai khi nguồn thật đến sau | As-of + CDC + provenance |
| Không thử restore | Backup tồn tại nhưng không dùng được | DR exercise và RTO/RPO verification |
| Chấm CLOSED ngay khi COMMIT | Downstream vẫn sai | Revalidation + reconciliation |

## 24. Bài tập thực hành

Một đội dữ liệu vận hành ba đơn hàng trên bảng current. Raw snapshot và nguồn tham chiếu ban đầu:

| Order | Raw amount (VND) | Reference ban đầu |
|---|---:|---:|
| **O201** | **500.000** | **50.000** |
| **O202** | **750.000** | **750.000** |
| **O203** | **100.000** | **100.000** |

Mỗi order bắt đầu ở **version 1**. Ba event xảy ra lần lượt:

- **E1:** O201 sửa có chứng cứ từ **500.000 thành 50.000**, v1→v2.
- **E2:** O202 bị sửa nhầm từ **750.000 thành 700.000**, v1→v2.
- **E3:** sau một bản cập nhật nguồn tham chiếu có phê duyệt, O202 được **sửa đúng từ 700.000 thành 760.000**, v2→v3. Reference của O202 **hiện là 760.000**. E3 là **forward correction**, không phải `ROLLBACK` về giá trị v1.

### Câu hỏi

1. Tính tổng raw ban đầu và số record lệch reference ban đầu.
2. Tính tổng current sau E1, E2 và E3.
3. Bảng current cuối có giá trị/version của O201, O202, O203 như thế nào?
4. Có bao nhiêu **change events**, bao nhiêu **distinct touched orders**?
5. Nếu một worker cố hoàn tác E2 bằng cách gán O202 trở về **750.000** sau E3, vì sao phải từ chối?
6. Nếu O202 đang ở v3, điều kiện `WHERE version=2 AND amount=700000` ảnh hưởng bao nhiêu dòng?
7. E3 có nên `DELETE` event E2 khỏi audit log không? Tại sao?
8. Nếu UPDATE current commit thành công nhưng INSERT audit thất bại, transaction đúng phải có kết quả gì?
9. Trình bày sự khác nhau giữa `ROLLBACK;` trước commit, compensating change sau commit và PITR.
10. Nếu retry E3 dùng **cùng request ID nhưng amount khác**, API cần phản hồi thế nào?
11. Nếu E3 làm đúng current nhưng report BI trước đó đã dùng 700.000, quy trình khôi phục cần làm gì?
12. Viết SQL phác thảo có **expected version + old value guard**, audit insert và transaction.
13. Đề xuất ít nhất 12 metadata của một change event để giải thích được sau 6 tháng.
14. Nêu ít nhất năm kiểm thử tự động cho cơ chế correction/rollback.
15. Nếu không còn hóa đơn hay nguồn thẩm quyền để xác minh after value của một record tài chính, có được tự động dùng raw before để hoàn tác không?
16. Tính tỷ lệ mismatch raw và cuối theo mẫu số ba order với reference tương ứng ở từng thời điểm; tại sao không thể suy quality của toàn tổ chức?
17. Khi một correction làm ảnh hưởng 50 bản ghi trong một batch, điều gì khác nhau giữa **change request count**, **change event count**, **affected-record count** và **root-cause incident count**?
18. Phác thảo thiết kế idempotent replay khi request bị timeout ngay sau DB commit.

### 24.1. Đáp án gợi ý

**Câu 1.** Tổng raw:

\[
500000+750000+100000=\boxed{1350000\text{ VND}}.
\]

Reference ban đầu tổng \(\,50000+750000+100000=\boxed{900000\text{ VND}}\). Chỉ **O201** lệch, tức **1/3 ≈ 33,33%** record trong bộ mẫu có mismatch.

**Câu 2.**

- Sau E1: \(\,1350000-(500000-50000)=\boxed{900000}\).
- Sau E2: \(\,900000-(750000-700000)=\boxed{850000}\).
- Sau E3: \(\,850000+(760000-700000)=\boxed{910000}\) VND.

**Câu 3.**

| Order | Current cuối | Version |
|---|---:|---:|
| O201 | **50.000** | **2** |
| O202 | **760.000** | **3** |
| O203 | **100.000** | **1** |

**Câu 4.** Có **3 change events**; **2 distinct touched orders** O201 và O202. O202 có hai event, O203 chưa sửa.

**Câu 5–6.** E2 kết thúc ở version 2, nhưng E3 đã tạo version 3 **với giá trị tham chiếu mới được xác minh**. Undo mù quáng về v1=750.000 sẽ ghi đè correction hợp lệ E3 và có thể tạo thêm mismatch. Điều kiện version=2/amount=700000 ảnh hưởng **0 dòng**, cần báo VERSION_CONFLICT và điều tra, không tự tăng version.

**Câu 7.** **Không.** Giữ E2 để giải thích vì sao từng có current 700.000 và báo cáo đã dùng giá trị ấy. E3 ghi change mới, nối lineage với issue và reference mới.

**Câu 8.** Cần **rollback cả UPDATE và INSERT**. Nếu audit INSERT lỗi mà current vẫn commit, hệ thống đã vi phạm atomicity. Trong cùng PostgreSQL transaction, exception làm transaction thất bại; ứng dụng phải ROLLBACK.

**Câu 9.** `ROLLBACK` của transaction chưa commit làm những thay đổi chưa commit không có hiệu lực; compensating change tạo **event mới sau commit** để sửa current có lịch sử; PITR phục hồi DB ở mốc backup/WAL, có phạm vi lớn và nguy cơ mất thay đổi hợp lệ sau mốc restore nếu dùng sai.

**Câu 10.** **CONFLICT** vì `request_id` bị tái sử dụng với **payload khác**. Cùng request ID + cùng payload → trả kết quả committed cũ, không tạo event mới. Phải so canonical payload hoặc hash có version chứ không chỉ nhìn request ID.

**Câu 11.** Xác định report sử dụng O202 v2, lập downstream lineage, tạo bản report thay thế hoặc restatement theo policy, cập nhật cache/data mart, ghi `supersedes_report_id`, thông báo owner và đối soát totals/version sau khi backfill.

**Câu 12.** Phác thảo ý tưởng:

~~~sql
BEGIN;

-- Application/DO phải kiểm tra update ảnh hưởng đúng 1 row.
WITH changed AS (
    UPDATE orders_current
    SET amount_vnd = 760000,
        row_version = row_version + 1
    WHERE order_id = 'O202'
      AND row_version = 2
      AND amount_vnd = 700000
    RETURNING order_id,row_version
)
INSERT INTO changes (
    request_id,order_id,before_amount,after_amount,
    version_before,version_after,reason,evidence_ref
)
SELECT
    'req-O202-E3',order_id,700000,760000,
    row_version-1,row_version,
    'REFERENCE_UPDATED','invoice/O202-v2'
FROM changed;

-- Không COMMIT nếu chưa xác minh có đúng 1 change log
-- đã tạo, actor/approval đạt và downstream outbox phù hợp.
COMMIT;
~~~

Đây là **phác thảo kiến trúc**, không phải SQL độc lập chạy được (giả định đã có bảng `orders_current`, `changes`). Trong production cần kiểm `UPDATE row count == 1` và `INSERT audit count == 1`, quyền, unique request ID, full metadata. Đoạn SQL hoàn chỉnh có transaction và `RAISE EXCEPTION` đã được trình bày ở mục 10–13.

**Câu 13.** Ví dụ: `change_id`, `request_id`, `tenant_id`, `source_system`, `record_id`, `field_path`, `before_value`, `after_value`, `unit`, `row_version_before`, `row_version_after`, `reason_code`, `evidence_ref`, `reference_version`, `actor_id`, `approved_by`, `recorded_at`, `business_effective_at`, `rule_version`, `schema_version`, `reverts_change_id`, `incident_id`, `result_version`, `downstream_retest_id`.

**Câu 14.** Ít nhất: updateCount 0 gây lỗi/rollback; audit insert UNIQUE lỗi thì current rollback; duplicate request không nhân event; stale version ngăn overwrite; rollback gốc đã hoàn tác bị từ chối; after value không đúng reference bị chặn; chain continuity và current-last-event integrity; nhiều field thay nguyên tử; outbox relay xử lý duplicate; replay trên schema version cũ; PITR restore rehearsal.

**Câu 15.** **Không tự động.** Before value không nhất thiết là sự thật; có thể chính nó là nguồn lỗi. Cần `PENDING_EVIDENCE`, hạn chế sử dụng, tìm nguồn có thẩm quyền hoặc quyết định của data owner theo mức rủi ro.

**Câu 16.** Với reference ban đầu, raw lệch O201: **1/3 = 33,33%**. Sau E3 và reference O202 đã được cập nhật hợp lệ thành 760.000, current O201/O202/O203 đều khớp reference có hiệu lực: **0/3 = 0%**. Đây chỉ là ba dòng mô phỏng đã có reference, không phản ánh accuracy của các nguồn khác, trường khác hoặc dữ liệu chưa đối soát.

**Câu 17.** Có thể **1 change request** cho batch, **nhiều change events** nếu log từng row, **50 affected records**, và **1 root-cause incident** nếu cùng sự cố nguồn gây sai. Mẫu số và grain phải công bố; không tự coi 50 events là 50 incidents.

**Câu 18.** Client giữ `request_id` ổn định; server kiểm tra request cũ có **payload khớp** rồi trả lại `change_id/status` từ DB, không update lại. Nếu chưa có request, tạo state+audit+outbox trong **một transaction**, với UNIQUE request ID và expected version. Khi timeout, retry truy vấn record committed hoặc chờ request đang in-flight; cùng key/payload khác phải trả CONFLICT.

## 25. Checklist triển khai

- [ ] Đã xác định đúng **raw/source, canonical/current, audit ledger và finding**.
- [ ] Đã giữ **raw immutable/versioned**, không sửa nguồn chỉ để qua rule chất lượng.
- [ ] Đã có **actor, approver, reason, evidence, before/after, timestamp và scope**.
- [ ] Đã chọn **record/business key, tenant/source và row_version** phù hợp.
- [ ] Đã bảo đảm **UPDATE current + INSERT audit** cùng transaction, có kiểm tra đúng một row.
- [ ] Đã có **idempotency key + payload comparison + UNIQUE guard** cho retry.
- [ ] Đã có **expected version và old value guard** cho concurrency.
- [ ] Đã phân biệt **uncommitted transaction rollback** với **compensating change sau commit**.
- [ ] Đã yêu cầu rollback tham chiếu đúng **change gốc và evidence mới nhất**, không ghi đè version mới.
- [ ] Đã chốt chính sách **rollback nhiều field, nhiều record, external side effects**.
- [ ] Đã có audit chain check, current-last-event reconciliation và kiểm soát **bypass updates**.
- [ ] Đã lưu **schema/rule/reference version và snapshot/as-of** để replay được.
- [ ] Đã triển khai **outbox/retry/consumer idempotency** nếu có hệ thống bên ngoài.
- [ ] Đã có **phê duyệt, quyền truy cập, PII minimization và retention**.
- [ ] Đã thử **restore/PITR**, đo RPO/RTO và diễn tập xử lý khẩn cấp.
- [ ] Đã tái kiểm **validity/accuracy/consistency/uniqueness/completeness/timeliness** và quan hệ tham chiếu liên quan.
- [ ] Đã theo dõi **số event, distinct affected records, rollback latency, audit coverage và downstream status**.
- [ ] Đã có khả năng **backfill, restatement, rollback/recovery report** với owner và bằng chứng.

## 26. Ghi nhớ

- **Sửa đúng hiện tại chưa đủ:** phải giải thích được **giá trị cũ, giá trị mới, ai sửa, vì sao và dựa trên chứng cứ nào**.
- **Raw/source bất biến**, current có version và audit có before/after là ba lớp khác nhau; đừng gộp thành một UPDATE mất lịch sử.
- **Audit log không chứng minh sửa đúng nghiệp vụ**; vẫn phải đối soát hóa đơn/nguồn có thẩm quyền và chạy lại quality rules.
- **Cập nhật current và ghi log phải nguyên tử.** Nếu audit insert thất bại, current update không được commit.
- **Sau commit, rollback là một change bù trừ**, không phải xóa event sai hoặc gọi `ROLLBACK;` của transaction mới.
- **Version + expected old value** ngăn ghi đè correction hợp lệ mới hơn. Cùng `request_id` và cùng payload chỉ được xử lý một lần.
- **Đếm đúng grain:** số change events khác số record touched, khác số finding và root incident.
- Ví dụ có **3 event trên 2 đơn**, tổng raw **2.080.000**, total sau E1 **955.000**, sau sửa nhầm E2 **1.765.000**, sau E3 trở lại **955.000 VND**; O103 được sửa đúng và không bị undo.
- **Backup/PITR, CDC, change log và data lineage** hỗ trợ các mục đích khác nhau; cần phối hợp khi phục hồi dữ liệu và downstream.
- Hệ thống chỉ thật sự khép vòng correction khi **current, audit, các nguồn tham chiếu và downstream outputs** đã được kiểm tra và các báo cáo cần thiết được phát hành lại có phiên bản.

Trong **DATA_QUALITY**, lưu vết chỉnh sửa và hỗ trợ khôi phục khi sửa sai giúp biến một phép sửa dữ liệu có rủi ro thành một **quy trình có thể kiểm chứng, giải thích và phục hồi**. Khi mọi correction mang before/after, quyền, bằng chứng, phiên bản và kết quả tái kiểm; mỗi sự kiện sai được đảo bằng một sự kiện bù trừ an toàn; và các ảnh hưởng downstream được xử lý, hệ thống có thể sửa lỗi mà không đánh mất **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu.
