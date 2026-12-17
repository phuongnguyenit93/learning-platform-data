# Thiết kế nạp tăng dần bằng MERGE trong BigQuery và thử dữ liệu trùng, đến muộn hoặc sửa hồi tố

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết kế luồng nạp tăng dần trên Google Cloud từ nguồn batch/CDC đến **BigQuery staging** rồi dùng **GoogleSQL `MERGE`** để cập nhật bảng trạng thái đã phục vụ.
2. Phân biệt **thời điểm nghiệp vụ**, **thời điểm nhận dữ liệu** và **thứ tự thay đổi từ nguồn**; giải thích vì sao chỉ lọc theo ngày nghiệp vụ có thể bỏ sót dữ liệu đến muộn hoặc sửa hồi tố.
3. Chuẩn hóa khóa nghiệp vụ, kiểm tra nguồn và chọn **một hàng mới nhất theo version cho mỗi khóa** trước khi `MERGE`; nhận diện trường hợp nguồn không nhất quán.
4. Dùng `WHEN MATCHED` và `WHEN NOT MATCHED` để cập nhật, tạo mới hoặc giữ **tombstone** cho sự kiện xóa; thử retry/replay mà không nhân đôi số đơn và tiền.
5. Kiểm tra các thay đổi ngược ngày (`business_date`) và lựa chọn partition/clustering phù hợp để tối ưu chi phí mà vẫn giữ tính đúng.
6. Thiết kế watermark/checkpoint, quality gate, lineage, phân quyền và vận hành DataOps; viết ca kiểm thử cho trùng lặp, đến muộn, out-of-order, sửa hồi tố và delete.
7. Tự dựng tình huống BigQuery giả lập bằng SQL, dự đoán kết quả và so với bộ đáp án độc lập.

## 1. Bài toán: chạy lại một lô không được nhân đôi doanh thu

Trong hệ thống **DATA_ENGINEERING**, luồng thu thập có thể nạp từ PostgreSQL, hệ thống giao dịch hoặc file vào BigQuery, biến đổi bằng Spark/dbt và phục vụ kho dữ liệu, lakehouse, báo cáo. Khi dữ liệu nguồn có **INSERT/UPDATE/DELETE** hoặc các bản điều chỉnh hồi tố, cách đơn giản “đọc file mới rồi `INSERT` thêm vào bảng đích” không luôn đúng.

Giả sử đơn `O101` lúc đầu có số tiền **100 USD**, sau đó được sửa thành **110 USD**, rồi đối soát lại thành **130 USD** và đổi ngày nghiệp vụ sang hôm trước. Nếu ghi thêm cả ba bản vào bảng được BI hiểu là “trạng thái đơn hiện hành”, tổng doanh thu sẽ bị đếm lặp. Nếu chỉ quét partition ngày hôm nay, lần sửa ngày cũ có thể bị bỏ sót.

Một pipeline tốt phải đảm bảo:

- **Tính đúng:** mỗi khóa logic hiện hành chỉ có một trạng thái hợp lệ; phiên bản cũ không ghi đè mới.
- **Tính tái chạy:** một lô được gửi lại sau timeout không tạo tác động nghiệp vụ lần hai.
- **Tính đầy đủ:** dữ liệu trễ và sửa hồi tố được thu nạp theo chính sách, không biến mất vì bộ lọc ngày.
- **Tính kiểm chứng:** biết batch/run nào đã đọc và ghi dữ liệu, nguồn nào đáng tin, trước/sau có bao nhiêu đơn và bao nhiêu tiền.
- **Tính chi phí hợp lý:** xử lý tập thay đổi thay vì thường xuyên quét lại toàn bộ lịch sử, nhưng không đánh đổi tính đúng để giảm scan.

### 1.1. `MERGE` giải quyết gì, và không tự giải quyết gì?

`MERGE` là câu lệnh GoogleSQL kết hợp điều kiện **khớp** giữa nguồn `S` và đích `T` để thực hiện `UPDATE`, `DELETE`, `INSERT` theo quy tắc. Trong BigQuery, `MERGE` là một thao tác DML atomic ở phạm vi câu lệnh.

Tuy nhiên, `MERGE` **không tự biết**:

- `order_id` nào là khóa logic hoặc khóa phải gồm `tenant_id` không;
- giữa hai thay đổi trùng khóa, bản nào mới hơn;
- việc sửa tiền là cập nhật hợp lệ hay một bản ghi sai;
- một `DELETE` phải xóa vật lý hay giữ trạng thái xóa để chống phát lại;
- nguồn nào đã được nạp đủ đến offset/LSN nào;
- một dòng cũ có được dùng làm nguồn sự thật cho báo cáo mới không.

BigQuery cũng không tự cưỡng chế duy nhất mọi business key chỉ vì người thiết kế mong đợi. Trong hệ thống có khai báo primary/foreign key theo tính năng nền tảng, cần hiểu **ràng buộc khóa không phải cơ chế cưỡng chế dữ liệu như OLTP truyền thống**. Phải kiểm tra uniqueness bằng chất lượng dữ liệu và thiết kế pipeline.

### 1.2. Khi nào dùng `MERGE`, khi nào dùng append?

| Tài sản dữ liệu | Ngữ nghĩa chính | Cách ghi thường phù hợp |
| --- | --- | --- |
| Raw immutable change log | Lưu mọi sự kiện, kể cả replay có metadata | Append + lưu `event_id`, `source_version`, offset; có thể dedup ở lớp sau |
| Snapshot trạng thái `orders_current` | Mỗi khóa hiện hành có tối đa một dòng | `MERGE`/upsert có kiểm source version |
| Fact giao dịch bất biến | Mỗi giao dịch logic là một event hợp lệ duy nhất | Append có kiểm khóa sự kiện, hoặc `MERGE` để chống lặp theo event ID |
| Fact đã điều chỉnh hồi tố | Số liệu của đơn có thể đổi, xóa, backfill | `MERGE` theo khóa logic/phiên bản hoặc tái tạo partition được kiểm |
| Mart tổng hợp doanh thu | `SUM` theo ngày/khu vực từ trạng thái đã chuẩn hóa | Incremental recompute các nhóm bị ảnh hưởng; phải xử lý cả nhóm cũ và mới |
| Audit/history SCD Type 2 | Giữ lịch sử hiệu lực của các version | Logic mở/đóng khoảng hiệu lực riêng, không thay toàn bộ bằng snapshot current |

Không nên dùng `MERGE` trạng thái hiện hành làm cách duy nhất bảo tồn **toàn bộ lịch sử sự kiện**. Một hệ thống có thể giữ raw log bất biến và current snapshot riêng, mỗi tài sản có contract khác nhau.

## 2. Kiến trúc Google Cloud cho nạp tăng dần

Có nhiều đường vào BigQuery, tùy định dạng nguồn và SLA:

- **Batch:** xuất file vào Cloud Storage, rồi dùng load job/SQL orchestration đưa vào staging. Dùng lịch bằng Cloud Scheduler/Workflows hoặc công cụ điều phối phù hợp.
- **Streaming:** Pub/Sub và Dataflow xử lý/chuẩn hóa rồi đưa thay đổi tới staging hoặc sink phù hợp. Kiểm tra semantics delivery, checkpoint và failure handling của từng connector.
- **CDC:** dùng hệ thống ghi nhận thay đổi như Datastream hoặc connector phù hợp để nắm thứ tự/version, operation và khả năng replay. Chọn luồng đích và định dạng theo kiến trúc đã được phê duyệt.
- **Transform:** BigQuery SQL cho khử trùng và `MERGE`; Spark hoặc dbt có thể tạo bảng đã chuẩn hóa, test và mart downstream khi cần.
- **Vận hành:** Cloud Logging/Monitoring, job metadata, IAM, alert, lineage/catalog và bảng audit của pipeline.

~~~mermaid
flowchart LR
    A["OLTP / giao dịch"] --> B["CDC hoặc batch extract"]
    B --> C["Cloud Storage / Pub/Sub"]
    C --> D["Dataflow / load / chuẩn hóa"]
    D --> E["BigQuery raw changes"]
    E --> F["Kiểm chất lượng + dedup staging"]
    F --> G["BigQuery MERGE: orders_current"]
    G --> H["dbt / SQL data marts"]
    H --> I["BI / consumers"]
    D -. "offset/ingest audit" .-> J["Run ledger + monitoring"]
    F -. "reject counts" .-> J
    G -. "MERGE job + reconciliation" .-> J
~~~

Trong sơ đồ, các bước là **lựa chọn logic**; không bắt buộc một pipeline dùng đồng thời Cloud Storage lẫn Pub/Sub. Quan trọng là có vùng **raw có thể kiểm toán**, bước **lọc/chốt nguồn** trước `MERGE` và một **bảng trạng thái ổn định** để downstream dùng.

### 2.1. Phân tầng dữ liệu

| Tầng | Lưu gì? | Điều kiện trước khi đi tiếp |
| --- | --- | --- |
| Landing/raw | Payload nguồn, operation, ID, source sequence, thời điểm phát sinh/nhận, vị trí/offset | Kiểm integrity, schema, đủ metadata để replay |
| Validated staging | Đúng type, khóa, version, operation, số tiền; ghi riêng reject | Không có khóa rỗng, version mơ hồ hoặc payload xung đột |
| Deduplicated change set | Tối đa một thay đổi mới nhất cho mỗi business key trong batch | Đã xử lý bản trùng/replay, thứ tự có bằng chứng |
| Current target | Một trạng thái cho mỗi key, giữ `source_version` và trạng thái xóa | Được `MERGE` với điều kiện chống ghi đè version cũ |
| Analytics mart | Dữ liệu theo quy tắc lọc/xóa, tổng tiền/chỉ số | Reconciliation với target đúng snapshot/cửa sổ |
| Audit/lineage | Run ID, watermark, snapshot, counts, reject, query job và outcome | Không chứa secret/PII không cần thiết |

**Raw giữ thay đổi** giúp điều tra; **current target** trả lời “hiện tại là gì”. Nếu chỉ còn một bảng đã `MERGE`, khó tái dựng nguồn nào đã làm số tiền đổi trong quá khứ.

## 3. Ba đồng hồ và một thứ tự thay đổi

Trong pipeline nạp tăng dần, ít nhất cần phân biệt:

1. **`business_date` hoặc `event_at`:** lúc đơn có hiệu lực theo nghiệp vụ; có thể thuộc ngày cũ và bị chỉnh hồi tố.
2. **`ingested_at`:** lúc hệ thống nhận thay đổi; cần cho vận hành, checkpoint theo luồng nhận và đo độ trễ.
3. **`loaded_at/committed_at`:** lúc BigQuery đã commit một batch hoặc phiên bản; có thể muộn hơn ingestion.
4. **`source_version`/sequence:** thứ tự thay đổi đáng tin do nguồn cung cấp theo **mỗi khóa**, quan trọng khi event đến sai thứ tự.

Một bản **sửa hồi tố** có thể đến lúc 16/12 nhưng đổi `business_date` từ 10/12 sang 09/12. Một sự kiện **đến muộn** có thể chứa giao dịch ngày 12/12 nhưng tới hệ thống ngày 16/12. Không lấy việc `event_at` mới hơn làm bằng chứng chắc chắn một bản cập nhật có version cao hơn, trừ khi hợp đồng nguồn nói như vậy.

### 3.1. Chọn watermark theo cái gì?

Đối với luồng thay đổi từ CDC hoặc ingestion log, có thể dùng **source offset/LSN hoặc ingest checkpoint** thay vì chỉ `MAX(business_date)`. Khi dùng `ingested_at` làm bộ lọc batch, cần:

- Mốc kiểm soát được ghi sau khi batch `MERGE` và các kiểm tra bắt buộc đã hoàn tất.
- Khoảng **lookback/overlap** hoặc cursor có thứ tự/khóa phân biệt khi timestamps trùng, để tránh mất dữ liệu ở ranh giới.
- Idempotency khi một số sự kiện bị đọc lại do overlap hoặc retry.
- Chính sách xử lý sự kiện đến rất trễ và backfill ngoài khoảng bình thường.
- Metadata nguồn cho biết event hợp lệ đã bị bỏ qua vì schema/permission hay không.

Một pseudo-query lấy landing rows có thể là:

~~~sql
-- Khái niệm: checkpoint do orchestrator nắm giữ, không tự nội suy.
-- @checkpoint_utc được ghi nhận sau batch thành công trước đó.
-- @lookback_minutes là mức overlap đã được duyệt.
SELECT *
FROM `project_id.raw.order_changes`
WHERE ingested_at >= TIMESTAMP_SUB(
    @checkpoint_utc, INTERVAL @lookback_minutes MINUTE
  )
  AND ingested_at < @batch_upper_bound_utc;
~~~

Ví dụ nêu **tham số** chứ không áp một mốc dùng được ngay: trong sản xuất, thay `project_id`, gắn kiểu parameter và dùng checkpoint đáng tin. Nếu dùng cursor nguồn có thứ tự tuyệt đối, có thể đọc theo offset/LSN, nhưng vẫn phải thiết kế để phản hồi commit bị mất không làm mất event.

### 3.2. Hai kiểu “đến muộn” cần xử lý khác nhau

| Kiểu | Ví dụ | Nguy cơ nếu lọc sai |
| --- | --- | --- |
| Event cũ mới đến | `O104` có `business_date=12/12` nhưng ingest 16/12 | Bộ lọc partition business_date hôm nay không thấy |
| Correction mới đối với ngày cũ | `O101` version 3 đến 16/12, chuyển doanh thu từ 10/12 về 09/12 | Chỉ rebuild 09/12 mà không xử lý đóng góp cũ ở 10/12 → đếm trùng |

Dữ liệu sửa hồi tố ảnh hưởng **tối thiểu những nhóm aggregate của trạng thái trước và sau**. Nếu chỉ lấy các group từ `S.business_date` mới, mart ngày cũ có thể giữ số tiền của bản cũ.

## 4. Hợp đồng nguồn trước khi viết `MERGE`

Một change record nên có:

| Trường | Loại minh họa | Vai trò |
| --- | --- | --- |
| `event_id` | STRING | Định danh sự kiện để nhận diện replay/duplicate |
| `order_id` | STRING | Khóa đơn hàng; trong hệ đa tenant có thể cần `tenant_id + order_id` |
| `source_version` | INT64 | Thứ tự tăng theo mỗi khóa; khi bằng version cần kiểm payload nhất quán |
| `op` | `UPSERT` hoặc `DELETE` | Mô tả thao tác ở nguồn |
| `business_date` | DATE nullable cho delete | Ngày nghiệp vụ, có thể đổi khi sửa hồi tố |
| `region` | STRING nullable cho delete | Thuộc tính phục vụ nhóm báo cáo/quyền |
| `amount_usd` | NUMERIC nullable cho delete | Số tiền Decimal theo đơn vị USD |
| `ingested_at` | TIMESTAMP | Đo trễ và chọn batch theo thời điểm hệ thống nhận |
| `source_position` | Theo connector | Gốc thứ tự và khôi phục, nếu hệ thống cung cấp |
| `batch_id` | STRING | Gắn ingest run và chứng cứ commit |

**Giả định của bài thực hành:** `order_id` duy nhất toàn bộ tập; `source_version` tăng đơn điệu cho từng `order_id`; giá trị `amount_usd` đã đúng USD; `DELETE` có thể thiếu cột tiền/ngày; bảng đích là trạng thái snapshot **một dòng cho mỗi khóa**, và giữ dấu xóa. Các giả định này cần đổi nếu nghiệp vụ thật có tenant, bản ghi đa phiên bản hoặc loại giao dịch khác.

### 4.1. Vì sao `SELECT DISTINCT` không đủ?

Nếu cùng `order_id=O101` có hai bản hợp lệ **v2** và **v3**, `DISTINCT` giữ cả hai vì số tiền khác. Nếu đưa cả hai vào `MERGE` có `WHEN MATCHED THEN UPDATE`, BigQuery có thể báo lỗi runtime do nhiều hàng nguồn khớp một hàng đích đang được cập nhật/xóa.

Nếu chỉ chọn theo `ingested_at` mới nhất, một bản cũ replay muộn có thể thắng bản mới. Vì vậy:

- Khử **duplicate event** để giảm lặp, kiểm `event_id` và payload.
- Chọn **version mới nhất theo business key** làm candidate trạng thái; dùng ingest time làm tie-break khi cùng version **đã được chứng minh tương đương**, không dùng để hợp thức hóa payload xung đột.
- Trong `MERGE`, chỉ cập nhật đích khi `S.source_version > T.source_version`.
- Test nguồn trùng key cùng version nhưng nội dung khác: đưa vào quarantine và không tự chọn một bản “may mắn”.

### 4.2. Khi nào không thể gộp mọi sự kiện theo khóa?

Một bảng current snapshot chỉ cần **trạng thái cuối** của mỗi key theo version. Nhưng một fact **đếm số lần thay đổi giá**, hoặc xử lý business event phát sinh tài chính riêng từng lần, có thể cần **mọi transition hợp lệ**, không được bỏ v2 chỉ vì trong batch đã có v3.

Vì thế chọn cách dedup dựa trên **hợp đồng tài sản đích**:

- `orders_current`: một bản cao version nhất/key cho batch đủ để cập nhật trạng thái.
- `order_change_history`: lưu các version hợp lệ cần audit và chống trùng theo event/version.
- `daily_revenue`: tính từ current snapshot hoặc xử lý delta trước/sau có idempotency; không cộng “giá trị mới” của mọi change event như đơn mới.

## 5. Bài thực hành BigQuery: nạp tăng dần có trùng, trễ, sửa hồi tố và xóa

### 5.1. Dữ liệu khởi tạo

Bài dùng **dữ liệu giả lập**. Chạy các câu lệnh ở **một BigQuery multi-statement script** để tạo **temporary tables**; không chạm bảng production. Tất cả timestamp ingest là UTC ngày **16/12/2026**. Bảng current tại đầu bài có ba đơn:

| order_id | source_version | business_date | region | amount_usd | is_deleted |
| --- | ---: | --- | --- | ---: | --- |
| O101 | 1 | 2026-12-10 | HN | 100.00 | FALSE |
| O102 | 1 | 2026-12-10 | HCM | 200.00 | FALSE |
| O103 | 1 | 2026-12-11 | HN | 50.00 | FALSE |

Ban đầu: **3 đơn active, tổng 350.00 USD**, chưa có tombstone.

~~~sql
-- Chạy cả script trong môi trường thực hành, không ở production.
CREATE TEMP TABLE orders_current (
    order_id STRING,
    source_version INT64,
    business_date DATE,
    region STRING,
    amount_usd NUMERIC,
    is_deleted BOOL,
    last_event_id STRING
);

INSERT INTO orders_current
    (order_id, source_version, business_date, region,
     amount_usd, is_deleted, last_event_id)
VALUES
    ('O101', 1, DATE '2026-12-10', 'HN', NUMERIC '100.00', FALSE, 'seed-101'),
    ('O102', 1, DATE '2026-12-10', 'HCM', NUMERIC '200.00', FALSE, 'seed-102'),
    ('O103', 1, DATE '2026-12-11', 'HN', NUMERIC '50.00', FALSE, 'seed-103');
~~~

### 5.2. Bảng thay đổi đến BigQuery

Đọc bảng dưới theo **thứ tự ingest**, không theo thứ tự source version:

| # | event_id | order_id | version | op | business_date | amount_usd | ingested_at (UTC) | Ý nghĩa |
| ---: | --- | --- | ---: | --- | --- | ---: | --- | --- |
| 1 | e101v2 | O101 | 2 | UPSERT | 2026-12-10 | 110.00 | 09:00 | Cập nhật tiền |
| 2 | e101v2 | O101 | 2 | UPSERT | 2026-12-10 | 110.00 | 09:01 | Phát lại cùng event |
| 3 | e102v2 | O102 | 2 | UPSERT | 2026-12-10 | 220.00 | 09:02 | Cập nhật trung gian |
| 4 | e102v3 | O102 | 3 | UPSERT | 2026-12-10 | 230.00 | 09:03 | Bản mới hơn |
| 5 | e101v3 | O101 | 3 | UPSERT | **2026-12-09** | 130.00 | 09:04 | **Sửa hồi tố** ngày và tiền |
| 6 | e104v1 | O104 | 1 | UPSERT | **2026-12-12** | 80.00 | 09:05 | **Đến muộn** |
| 7 | e103v2 | O103 | 2 | DELETE | — | — | 09:06 | Xóa logic |
| 8 | e105v1 | O105 | 1 | UPSERT | 2026-12-16 | 60.00 | 09:07 | Thêm đơn mới |
| 9 | e104v0 | O104 | 0 | UPSERT | 2026-12-12 | 70.00 | 09:08 | Event cũ đến sau |
| 10 | e103v1 | O103 | 1 | UPSERT | 2026-12-11 | 50.00 | 09:09 | Event cũ đến sau DELETE |
| 11 | e106v5 | O106 | 5 | DELETE | — | — | 09:10 | DELETE khi chưa có row đích |
| 12 | e105v1 | O105 | 1 | UPSERT | 2026-12-16 | 60.00 | 09:11 | Replay của sự kiện 8 |

Với `O101`, bản **v3** đến sau bản v2 nhưng mang ngày nghiệp vụ sớm hơn. Với `O104`, một bản version 0 đến **muộn hơn** v1; không được để nó thắng vì ingest time lớn hơn. Với `O106`, cần giữ tombstone để một UPSERT cũ hơn xuất hiện sau không tự “hồi sinh” dữ liệu.

### 5.3. SQL tạo nguồn thay đổi trong BigQuery

~~~sql
CREATE TEMP TABLE changes_raw (
    event_id STRING,
    order_id STRING,
    source_version INT64,
    op STRING,
    business_date DATE,
    region STRING,
    amount_usd NUMERIC,
    ingested_at TIMESTAMP
);

INSERT INTO changes_raw (
    event_id, order_id, source_version, op, business_date,
    region, amount_usd, ingested_at
)
VALUES
    ('e101v2','O101',2,'UPSERT',DATE '2026-12-10','HN',
       NUMERIC '110.00',TIMESTAMP '2026-12-16 09:00:00+00'),
    ('e101v2','O101',2,'UPSERT',DATE '2026-12-10','HN',
       NUMERIC '110.00',TIMESTAMP '2026-12-16 09:01:00+00'),
    ('e102v2','O102',2,'UPSERT',DATE '2026-12-10','HCM',
       NUMERIC '220.00',TIMESTAMP '2026-12-16 09:02:00+00'),
    ('e102v3','O102',3,'UPSERT',DATE '2026-12-10','HCM',
       NUMERIC '230.00',TIMESTAMP '2026-12-16 09:03:00+00'),
    ('e101v3','O101',3,'UPSERT',DATE '2026-12-09','HN',
       NUMERIC '130.00',TIMESTAMP '2026-12-16 09:04:00+00'),
    ('e104v1','O104',1,'UPSERT',DATE '2026-12-12','HCM',
       NUMERIC '80.00',TIMESTAMP '2026-12-16 09:05:00+00'),
    ('e103v2','O103',2,'DELETE',NULL,NULL,NULL,
       TIMESTAMP '2026-12-16 09:06:00+00'),
    ('e105v1','O105',1,'UPSERT',DATE '2026-12-16','HN',
       NUMERIC '60.00',TIMESTAMP '2026-12-16 09:07:00+00'),
    ('e104v0','O104',0,'UPSERT',DATE '2026-12-12','HCM',
       NUMERIC '70.00',TIMESTAMP '2026-12-16 09:08:00+00'),
    ('e103v1','O103',1,'UPSERT',DATE '2026-12-11','HN',
       NUMERIC '50.00',TIMESTAMP '2026-12-16 09:09:00+00'),
    ('e106v5','O106',5,'DELETE',NULL,NULL,NULL,
       TIMESTAMP '2026-12-16 09:10:00+00'),
    ('e105v1','O105',1,'UPSERT',DATE '2026-12-16','HN',
       NUMERIC '60.00',TIMESTAMP '2026-12-16 09:11:00+00');
~~~

Đây là dữ liệu cho **một batch**. Trong thực tế, staging có thể là bảng persistent được partition theo `DATE(ingested_at)`, còn script phải gắn `batch_id` và dùng phạm vi thay đổi xác định. Các bảng temporary chỉ nhằm tránh chi phí hoặc rủi ro của việc thử trên bảng thật; BigQuery vẫn áp cách tính chi phí sử dụng theo môi trường được dùng.

## 6. Trước `MERGE`: kiểm nguồn và chọn phiên bản hợp lệ

### 6.1. Ba kiểm tra đầu vào

**Kiểm 1 – khóa và version:** `order_id` không rỗng, `source_version` có giá trị, `op` thuộc tập được hỗ trợ; UPSERT cần `business_date,region,amount_usd` theo contract.

~~~sql
SELECT *
FROM changes_raw
WHERE order_id IS NULL
   OR TRIM(order_id) = ''
   OR source_version IS NULL
   OR op NOT IN ('UPSERT', 'DELETE')
   OR op IS NULL
   OR (
      op = 'UPSERT'
      AND (business_date IS NULL OR region IS NULL OR amount_usd IS NULL)
   );
-- Bài thực hành: 0 hàng vi phạm.
~~~

**Kiểm 2 – cùng khóa và version nhưng payload khác:** không thể tự chọn theo `ingested_at` nếu hai nội dung mâu thuẫn.

~~~sql
SELECT
    order_id,
    source_version,
    COUNT(DISTINCT TO_JSON_STRING(
      STRUCT(op, business_date, region, amount_usd)
    )) AS payload_variants
FROM changes_raw
GROUP BY order_id, source_version
HAVING payload_variants > 1;
-- Bài thực hành: 0 hàng xung đột.
~~~

Bản ghi `e101v2` và `e105v1` bị phát lại có **cùng payload** nên không phải xung đột. Nếu nguồn gửi cùng `source_version` với hai số tiền khác nhau, phải quarantine/điều tra hợp đồng version. Lệnh `ROW_NUMBER` ở bước kế tiếp chỉ hợp lệ sau khi đã kiểm nguồn không mâu thuẫn.

**Kiểm 3 – đích đã đúng uniqueness chưa?**

~~~sql
SELECT order_id, COUNT(*) AS copies
FROM orders_current
GROUP BY order_id
HAVING COUNT(*) > 1;
-- Bài thực hành: 0 hàng.
~~~

Nếu đích đã có hai hàng cho cùng key, `MERGE` không phải công cụ thần kỳ “sửa hết” sai lệch. Phải xử lý trùng đích từ nguồn chứng cứ đúng và kiểm mart downstream trước khi dùng bảng này.

### 6.2. Chọn hàng có source version cao nhất mỗi key

~~~sql
CREATE TEMP TABLE changes_dedup AS
SELECT
    event_id, order_id, source_version, op,
    business_date, region, amount_usd, ingested_at
FROM changes_raw
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY order_id
    ORDER BY source_version DESC, ingested_at DESC, event_id DESC
) = 1;

SELECT order_id, source_version, op
FROM changes_dedup
ORDER BY order_id;
~~~

Kết quả staging có **6 khóa**:

| order_id | source_version | op | Kết quả được giữ |
| --- | ---: | --- | --- |
| O101 | 3 | UPSERT | 130 USD, ngày 09/12 |
| O102 | 3 | UPSERT | 230 USD, ngày 10/12 |
| O103 | 2 | DELETE | Tombstone |
| O104 | 1 | UPSERT | 80 USD, ngày 12/12 |
| O105 | 1 | UPSERT | 60 USD, ngày 16/12 |
| O106 | 5 | DELETE | Tombstone |

**Không hiểu `ingested_at DESC` là tiêu chí version chính.** Nó chỉ giúp câu lệnh chọn một dòng ổn định trong cùng version đã được kiểm nhất quán. Một bản event cũ được replay vào 09:09 vẫn thua version 2 dù đến sau.

### 6.3. Nếu source có cùng key/version với bản trong target

Một trường hợp khác phải kiểm: `S.source_version = T.source_version` nhưng payload có số tiền khác. `MERGE` dưới đây sẽ **không cập nhật** và nhờ thế không ghi đè trái version, nhưng nguồn/đích đang **mâu thuẫn**. Cần alert và reconciliation, không âm thầm “pass” vì số hàng sau `MERGE` không đổi.

Có thể bổ sung quality gate so content fingerprint theo key/version với bản đã lưu, nhất là khi ứng dụng nguồn có bug phát lại version nhưng thay đổi payload. Với `DELETE`, kiểm `is_deleted` trước khi so các trường payload có thể null.

## 7. `MERGE` current snapshot có version và tombstone

Trong bài thực hành, một `DELETE` chỉ làm trạng thái `is_deleted=true`; các giá trị cũ của hàng đã tồn tại được giữ phục vụ đối chiếu minh họa và phải được bảo vệ theo retention. Trong sản xuất có yêu cầu xóa nhạy cảm, cần chính sách vật lý/ẩn/xóa riêng; không giữ PII trái quy định chỉ vì muốn audit.

~~~sql
MERGE orders_current AS T
USING changes_dedup AS S
ON T.order_id = S.order_id

WHEN MATCHED AND S.source_version > T.source_version THEN
  UPDATE SET
    source_version = S.source_version,
    business_date = IF(S.op = 'DELETE', T.business_date, S.business_date),
    region = IF(S.op = 'DELETE', T.region, S.region),
    amount_usd = IF(S.op = 'DELETE', T.amount_usd, S.amount_usd),
    is_deleted = (S.op = 'DELETE'),
    last_event_id = S.event_id

WHEN NOT MATCHED THEN
  INSERT (
    order_id, source_version, business_date,
    region, amount_usd, is_deleted, last_event_id
  )
  VALUES (
    S.order_id,
    S.source_version,
    IF(S.op = 'DELETE', NULL, S.business_date),
    IF(S.op = 'DELETE', NULL, S.region),
    IF(S.op = 'DELETE', NULL, S.amount_usd),
    (S.op = 'DELETE'),
    S.event_id
  );
~~~

**Điểm then chốt của câu lệnh:**

1. `ON T.order_id = S.order_id` dùng khóa logic, **không** gắn thêm `T.business_date=S.business_date` vì bản sửa hồi tố có thể chuyển ngày.
2. Nguồn đã có **một hàng cho mỗi `order_id`**, tránh nhiều bản nguồn cùng cập nhật một hàng đích.
3. `WHEN MATCHED AND S.source_version > T.source_version` chỉ cho cập nhật khi version cao hơn, chống event cũ hoặc replay.
4. `DELETE` đã khớp tạo trạng thái tombstone, không đưa hàng này vào tính doanh thu active; không nhất thiết xóa vật lý ngay.
5. `DELETE` cho key **chưa có trong target** (`O106`) vẫn **INSERT tombstone version 5**. Nếu bỏ nhánh này, một bản UPSERT version 4 đến muộn có thể tự tạo O106 mới.
6. Bản UPSERT version 0 cho O104 không được ghi đè version 1; bản UPSERT version 1 cho O103 không được hồi sinh sau DELETE version 2.
7. Retry cùng staging sau commit tạo kết quả logic **không đổi**. Việc no-op có giữ cả metadata hay không tùy trường được thay đổi; ở câu lệnh này, bản bằng version không vào nhánh UPDATE.

**Giới hạn kỹ thuật:** code mẫu giả định version được cấp tăng theo mỗi order và mỗi version có trạng thái xác định. Nó không xử lý partial patch, multi-tenant key, conflict resolution đa nguồn, CDC delete với pháp lý xóa, hoặc concurrent writers mà không được kiểm riêng. Nếu bảng thật cần `tenant_id`, cả staging, uniqueness test và điều kiện `ON` phải dùng khóa ghép đó.

### 7.1. Vì sao không `WHEN MATCHED THEN DELETE` luôn?

Một hard delete có thể phù hợp với yêu cầu xóa, nhưng nếu xóa mất thông tin `source_version`, một event cũ đến muộn sẽ **không tìm được target** và đi qua `WHEN NOT MATCHED THEN INSERT`, làm đơn sống lại.

Các giải pháp tùy chính sách:

- Giữ **tombstone tối thiểu** với khóa và version đủ lâu để chống replay.
- Nếu phải xóa bản ghi nhạy cảm, tách **deletion fence/ledger** an toàn chỉ chứa metadata được phép giữ, có retention rõ.
- Khi hệ thống có nguồn truy vấn lại được, xác nhận trạng thái/version hiện tại trước khi tạo lại key.
- Với reactivation hợp lệ ở version cao hơn, quy tắc phải nói rõ có được mở lại sau delete hay không. Không mặc định mọi UPSERT cao version đều được phép sau một yêu cầu xóa pháp lý.

## 8. Đáp án bài thực hành: trạng thái cuối, tổng tiền và thay đổi ngày

### 8.1. Kết quả của `MERGE`

Sau `MERGE` từ dữ liệu mục 5–7:

| order_id | source_version | business_date | region | amount_usd lưu | is_deleted | Có tính doanh thu active? |
| --- | ---: | --- | --- | ---: | --- | --- |
| O101 | **3** | **2026-12-09** | HN | 130.00 | FALSE | Có |
| O102 | **3** | 2026-12-10 | HCM | 230.00 | FALSE | Có |
| O103 | **2** | 2026-12-11 | HN | 50.00 | **TRUE** | **Không** |
| O104 | **1** | 2026-12-12 | HCM | 80.00 | FALSE | Có |
| O105 | **1** | 2026-12-16 | HN | 60.00 | FALSE | Có |
| O106 | **5** | NULL | NULL | NULL | **TRUE** | **Không** |

Kiểm đếm:

- `changes_raw`: **12 hàng**, có hai event IDs được replay (`e101v2`, `e105v1`).
- `changes_dedup`: **6 hàng, 6 khóa logic**.
- `orders_current`: **6 hàng vật lý**, gồm **4 active** và **2 tombstone**.
- Tổng số tiền active sau merge: `130 + 230 + 80 + 60 = 500.00 USD`.
- Số tiền tăng so ban đầu: `500.00 - 350.00 = 150.00 USD`. Đây là chênh lệch trạng thái current, không đồng nghĩa doanh nghiệp nhận thêm tiền trong ngày 16/12.

Một cách đối chiếu theo từng thay đổi: O101 từ 100 lên 130 (**+30**); O102 từ 200 lên 230 (**+30**); O103 bị xóa khỏi tập active (**−50**); O104 thêm **+80**; O105 thêm **+60**; O106 tombstone chưa có tiền (**0**). Tổng `30 + 30 - 50 + 80 + 60 = 150`, khớp.

### 8.2. Query kiểm tra số liệu sau merge

~~~sql
SELECT
    COUNT(*) AS physical_rows,
    COUNTIF(NOT is_deleted) AS active_orders,
    COUNTIF(is_deleted) AS tombstone_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    SUM(IF(NOT is_deleted, amount_usd, 0)) AS active_amount_usd
FROM orders_current;

SELECT business_date, COUNT(*) AS active_orders,
       SUM(amount_usd) AS total_amount_usd
FROM orders_current
WHERE is_deleted = FALSE
GROUP BY business_date
ORDER BY business_date;
~~~

Kết quả theo ngày nghiệp vụ:

| business_date | Active orders | total_amount_usd |
| --- | ---: | ---: |
| 2026-12-09 | 1 | 130.00 |
| 2026-12-10 | 1 | 230.00 |
| 2026-12-12 | 1 | 80.00 |
| 2026-12-16 | 1 | 60.00 |
| **Tổng** | **4** | **500.00** |

Ngày **2026-12-11** không có hàng active vì O103 đã bị xóa logic. Ngày 10/12 không còn đóng góp của O101; tiền của O101 đã chuyển về **09/12**.

### 8.3. Thử idempotency

Chạy **lại cùng câu lệnh `MERGE` ở mục 7** với cùng `changes_dedup`. Vì mọi `source_version` trong staging bằng version đang lưu ở target tương ứng, không có `WHEN MATCHED AND S.source_version > T.source_version` nào áp dụng.

Kỳ vọng sau lần thứ hai:

- Vẫn **6 hàng vật lý / 6 order IDs**.
- Vẫn **4 active, 2 tombstone**.
- Tổng tiền active vẫn **500.00 USD**.
- O103 giữ version 2/xóa; O106 giữ version 5/xóa.
- Không có bản ghi mới do một sự kiện cũ hoặc sự kiện trùng.

Nếu không giữ metadata version, retry append có thể làm số hàng tăng dù job vẫn báo thành công. **BigQuery job success chỉ chứng minh thao tác hoàn thành theo engine**, không tự chứng minh hợp đồng nghiệp vụ được giữ.

### 8.4. Trường hợp nên chặn merge trước khi chạy

Ví dụ thêm **một nguồn mới** `O102 source_version=3 amount_usd=999.00` vào cùng batch, trong khi đã có `O102 v3 amount_usd=230.00`. Kiểm xung đột version ở mục 6.1 phải trả **1 khóa/version có payload mâu thuẫn**; pipeline nên fail hoặc quarantine, không dùng `ROW_NUMBER ... ingested_at DESC` để tự chọn 999.00.

Tương tự, nếu một sự kiện `DELETE` thiếu `order_id`, không cho `MERGE` với `ON NULL` vì `NULL = NULL` không thành TRUE. Dữ liệu sai phải bị giữ lại để xử lý, không tự tạo tombstone với khóa rỗng.

## 9. Sửa hồi tố và nguy cơ dùng partition key trong điều kiện `ON`

BigQuery hỗ trợ **partitioned tables** và **clustering** để kiểm soát scan/chi phí trong nhiều workload. Nhưng cách partition không được làm thay đổi semantics của phép upsert.

### 9.1. Bẫy khi ngày nghiệp vụ có thể đổi

Giả sử target được partition theo `business_date`. O101 ban đầu thuộc ngày **2026-12-10**, sau correction v3 phải thuộc **2026-12-09**. Nếu viết:

~~~sql
-- SAI khi business_date có thể sửa hồi tố.
MERGE target_orders T
USING changes_dedup S
ON T.order_id = S.order_id
   AND T.business_date = S.business_date
WHEN MATCHED THEN UPDATE SET amount_usd = S.amount_usd
WHEN NOT MATCHED THEN INSERT (
  order_id, business_date, amount_usd
) VALUES (S.order_id, S.business_date, S.amount_usd);
~~~

Dòng O101 cũ ở partition 10/12 **không khớp** với dòng mới 09/12. Nhánh `NOT MATCHED` có thể tạo **O101 thứ hai**, làm mất uniqueness toàn bảng và nhân đôi doanh thu.

**Quy tắc:** `ON` phải biểu diễn khóa logic ổn định. Không thêm ngày, trạng thái hoặc thuộc tính có thể thay đổi vào key chỉ để buộc partition pruning. Nếu business key thực sự bao gồm ngày (chẳng hạn một event ID duy nhất trong ngày), đó là **một hợp đồng khác**, cần kiểm rõ uniqueness scope.

### 9.2. Tối ưu scan đúng cách

| Cách | Lợi ích | Điều kiện/rủi ro |
| --- | --- | --- |
| Bảng current không partition, clustered theo `order_id` | Dễ giữ uniqueness logic, có thể giảm lượng scan tùy workload | Chi phí/hiệu quả tùy kích cỡ và điều kiện truy vấn |
| Bảng current partitioned + clustered | Tốt khi consumer lọc partition và dữ liệu rất lớn | Upsert theo key phải tìm được hàng **ở partition cũ**, kể cả khi ngày đổi |
| Thu hẹp phạm vi `MERGE` theo tập partition **cũ + mới** đã xác định | Có thể giảm scan target | Phải tìm partition hiện tại của key; bỏ sót cũ sẽ tạo hàng trùng |
| Tách bảng key-state và fact theo business_date | Giữ mapping key→trạng thái/version, tái tính nhóm có liên quan | Thêm dữ liệu/logic đồng bộ và chi phí |
| Recompute các partition bị ảnh hưởng từ nguồn đã xác minh | Dễ kiểm sum/count, hợp sửa hồi tố quy mô lô | Có thể cần đọc nhiều dữ liệu hơn; phải tránh mất cập nhật đồng thời |

Một chiến lược tốt cho mart ngày là lập **affected dates** từ **trạng thái trước merge** và **trạng thái sau merge**. Trong ví dụ O101, tập ngày ảnh hưởng gồm **10/12 và 09/12**; O103 làm **11/12** cần cập nhật; các ngày có O104/O105 cũng cần xử lý. Chỉ lấy ngày từ source mới là chưa đủ.

### 9.3. Không có bảo đảm pruning chỉ vì SQL có vẻ hẹp

BigQuery tối ưu `MERGE` theo partition/cluster dựa trên cấu trúc truy vấn, điều kiện filter và khả năng pushdown; **không phải mọi biểu thức dynamic join đều bảo đảm chỉ quét đúng các partition kỳ vọng**. Khi triển khai:

1. Xem execution plan và query job statistics: bytes processed/billed, slot usage, số partition dự kiến.
2. Chạy dry run hoặc estimate trong điều kiện phù hợp, so với baseline trước khi mở rộng production.
3. Chỉ thêm pruning predicates khi chứng minh không bỏ sót **old partition** và thỏa khóa logic.
4. Đặt cảnh báo chi phí/quota và giữ test correction đổi ngày.
5. Với BigQuery dynamic partition/pruning, thử với version cú pháp và workload thật; không dựa vào phỏng đoán của một truy vấn nhỏ.

Một lỗi không được chấp nhận: **merge scan nhanh hơn nhưng dữ liệu O101 sai**. Tối ưu phải đi sau hợp đồng correctness.

## 10. Nạp tăng dần trong batch và CDC: kiểm checkpoint, retry, backfill

### 10.1. Vòng đời một batch

~~~mermaid
flowchart TD
    A["Đọc checkpoint đã xác nhận"] --> B["Lấy raw changes tới upper bound"]
    B --> C["Kiểm schema, khóa, version, conflicts"]
    C --> D{"Quality gate đạt?"}
    D -->|Không| E["Quarantine + alert, không advance checkpoint"]
    D -->|Có| F["Dedup staging theo source version"]
    F --> G["MERGE vào current target"]
    G --> H["Reconcile + downstream impact"]
    H --> I{"Kiểm thử đạt?"}
    I -->|Không| J["Giữ incident/repair, không công bố kết quả"]
    I -->|Có| K["Ghi run ledger + advance checkpoint"]
    K --> L["Công bố snapshot/mart + monitoring"]
~~~

Sơ đồ nói về **hợp đồng kết thúc logic**, không khẳng định mọi hoạt động (chẳng hạn ghi checkpoint ở orchestrator ngoài BigQuery) là một transaction xuyên dịch vụ. Khi ghi đích thành công nhưng ghi checkpoint thất bại, lần sau có thể đọc lại batch: `MERGE` phải idempotent. Nếu checkpoint được ghi **trước** khi đích commit thành công, lỗi giữa hai bước có thể làm bỏ mất thay đổi.

### 10.2. Bảng run ledger nên lưu gì?

| Trường | Ý nghĩa |
| --- | --- |
| `batch_id`, `run_id`, `attempt` | Liên kết trigger, retry và logs |
| `source_from_position`, `source_to_position` | Phạm vi nguồn đã đọc; phân biệt offset/LSN/time |
| `batch_upper_bound_utc` | Mốc chốt nguồn của batch |
| `raw_rows`, `dedup_keys`, `rejected_rows` | Chứng cứ đầu vào và chất lượng |
| `merge_job_id`, `target_snapshot/version` | Tìm thao tác ghi BigQuery đã commit |
| `active_count_before/after` | Phát hiện thay đổi đáng ngờ |
| `amount_before/after`, `reconciliation_diff` | Kiểm tác động và sai đơn vị/duplicate |
| `affected_business_dates` | Xác định các nhóm cần rebuild |
| `code_version`, `schema/contract_version` | Tái lập logic |
| `status`, `verified_at`, `checkpoint_committed_at` | Phân biệt chạy xong với đã xác minh |

Không lưu mã truy cập, payload PII hoặc toàn bộ SQL chứa dữ liệu nhạy cảm trong một bảng audit có quyền rộng. Bảng run ledger cần được quản lý retention và quyền xem phù hợp.

### 10.3. Retry, backfill và multi-writer

- **Retry:** cùng batch được chạy lại sau timeout phải không tạo tác động logic mới. Mã version trong target là một cơ chế hỗ trợ, nhưng cần kiểm cả downstream, audit và event emission.
- **Backfill:** dùng lại raw snapshot có version, ghi `backfill_id`, kiểm những key/ngày bị ảnh hưởng và không ghi đè version mới bằng bản cũ.
- **Concurrent writers:** hai batch có thể chứa thay đổi cho cùng khóa; cần kiểm chính sách serializing jobs, source ordering và BigQuery DML concurrency behavior. Không mặc định lệnh `MERGE` của hai job song song được thực thi theo thứ tự ý nghĩa nghiệp vụ.
- **CDC deletes:** giữ `op` và `source_version`; không coi thiếu hàng trong snapshot nguồn là DELETE nếu hợp đồng không xác định đầy đủ phạm vi snapshot.
- **Nguồn replay sau quá hạn:** nếu stream retention hết, cần có snapshot/CDC bootstrap với checkpoint continuity, không tự suy rằng event không xuất hiện nghĩa là không còn.

### 10.4. Chính sách lookback không thay thế sửa hồi tố

Một pipeline batch có thể chọn lại `N` ngày nghiệp vụ để bắt late arrivals thông thường. Nhưng correction có thể xảy ra **ngoài N ngày**. Nếu nguồn cung cấp change log/version, tốt hơn là lấy theo **thời điểm hoặc vị trí thay đổi được phát hiện**, rồi xác định business dates thực sự bị ảnh hưởng.

Nếu chỉ có snapshot định kỳ mà không có CDC, cần một quy tắc **so diff theo key** trên phạm vi đủ đáng tin, hoặc lịch full reconcile, thay vì hứa “nhìn lại 7 ngày chắc chắn bắt mọi correction”.

## 11. Data quality và bảo mật cho BigQuery pipeline

### 11.1. Quality gates trước merge

| Gate | Trường hợp phát hiện | Kỳ vọng với bài tập |
| --- | --- | --- |
| Source schema/type | `amount_usd` không phải NUMERIC, ngày không parse được | 0 reject |
| Business key | Null/blank key, tenant ID mất | 0 reject |
| Version monotonicity | Bản cũ bị chọn thay bản mới | Latest per key đúng |
| Same-version conflict | Cùng key/version khác payload | 0 conflict |
| Source uniqueness trong `USING` | Nhiều dòng trúng một target row | 6 distinct keys |
| Target uniqueness | Đích có duplicate key tồn tại trước merge | 0 duplicate |
| Tombstone behavior | DELETE key tồn tại/chưa tồn tại, replay cũ | O103/O106 vẫn deleted |
| Reconciliation | Sum/count theo cùng key, trạng thái, đơn vị | 4 active, 500 USD |
| Retroactive date shift | Ngày cũ được loại và ngày mới được tính | O101 thuộc 09/12, không còn ở 10/12 |
| Idempotency | Chạy lại cùng batch | Không đổi số hàng/số tiền |
| Downstream rebuild | Mart ngày old+new được sửa | Không giữ đóng góp lịch sử sai |
| Security | Service account không đọc/ghi ngoài phạm vi | Deny theo IAM/test |

Đối với các bộ dữ liệu có `NOT NULL` ở BigQuery, ràng buộc schema giúp chặn một số dữ liệu lỗi, nhưng **không thay** các business rules như uniqueness, version monotonicity hay tổng tiền.

### 11.2. IAM, phân loại và kiểm toán

- Cấp quyền thấp nhất cần thiết cho pipeline service account để đọc nguồn raw/staging và ghi đúng bảng target; hạn chế quyền của runner CI và account người dùng.
- Tách staging/quarantine, báo cáo phục vụ và dữ liệu nhạy cảm theo dataset/schema/authorized views hoặc policy được nền tảng hỗ trợ.
- Kiểm partition/log/export và các đường truy cập ngoài SQL: Cloud Storage landing, BigQuery extract, logs và job artifacts.
- Không thử trên bảng production để “xem có trùng không”; dùng temporary hoặc dataset CI tách biệt.
- Ghi job/query metadata và lineage nhưng tránh đưa secret/token, thông tin cá nhân không cần vào log.
- Với xóa dữ liệu cá nhân theo nghĩa vụ áp dụng, **tombstone đơn thuần không tương đương hoàn tất xóa**; cần kế hoạch làm sạch payload, downstream, backup/retention và bằng chứng phù hợp.

## 12. Kiểm thử tự động và triển khai an toàn với dbt, Spark, DataOps

Nếu pipeline sử dụng dbt incremental model `incremental_strategy='merge'`, tính đúng vẫn phụ thuộc `unique_key`, SQL chọn nguồn, adapter/config và quyền target. Một `unique_key` được khai báo **không tự sửa duplicate trong source**. Nếu model là fact có sửa hồi tố, phải test trường hợp `business_date` đổi và partition cũ mất đóng góp.

Nếu Spark chuẩn hóa change log trước khi nạp BigQuery, kiểm:

- Key/version có giữ đúng kiểu và thứ tự;
- `amount_usd` giữ Decimal, không dùng float ngây thơ cho đơn vị tiền;
- CDC delete có op/version dù không có payload đầy đủ;
- Không ghi thiếu trường hoặc che lỗi parse vào DLQ mà vẫn advance watermark;
- Test chạy lại batch Spark cho cùng output logic, kể cả có retry sau sink commit.

### 12.1. Ma trận integration tests

| Test | Thao tác | Kết quả chấp nhận |
| --- | --- | --- |
| Duplicate event | Phát lại `e101v2`, `e105v1` | Không tạo dòng trùng current |
| Out-of-order | O104 v1 rồi O104 v0 | O104 vẫn version 1/80 USD |
| Late arrival | O104 ngày 12/12 ingest 16/12 | O104 vẫn được nạp |
| Retroactive correction | O101 v3 chuyển 10/12 → 09/12 | Old partition/group loại 100; new có 130 |
| Multiple source rows/key | O102 v2 và v3 cùng batch | Staging chọn v3; MERGE không lỗi multi-match |
| Delete existing | O103 DELETE v2 | Is_deleted TRUE, không tính tiền |
| Delete unknown | O106 DELETE v5 | Tombstone tồn tại, không có active amount |
| Resurrection attempt | O103 v1 sau v2 DELETE | Không hồi sinh |
| Same-version conflict | O102 v3 payload khác nhau | Gate fail/quarantine |
| Retry after commit | Chạy lại source batch | State/sum không đổi |
| Wrong partition key | Gắn date equality vào `ON` trong test âm | Bị test uniqueness/retro correction phát hiện |
| Model reconciliation | Tạo mart từ current | 4 active và 500 USD |

### 12.2. Tự động hóa CI/CD

Một quy trình minh họa:

1. **PR:** lint/parse SQL, kiểm schema của staging, unit test comparator version và type conversion.
2. **Integration:** dựng temporary tables trên BigQuery từ fixture mục 5, chạy `MERGE` hai lần, so kết quả theo key và tổng; thêm case conflict.
3. **Security:** scan cấu hình IAM/IaC, credentials, dataset access và đường export/quarantine.
4. **Contract:** đối chiếu định nghĩa `orders_current`, `business_date` và `is_deleted` với consumer; kiểm model dbt/Spark downstream.
5. **Rollout:** cho pipeline chạy trên staging/canary hoặc một batch kiểm soát; theo dõi bytes processed, DML errors, conflict rates, audit.
6. **Post-deploy:** kiểm drift, completeness, event lag, chênh số tiền, late-correction frequency và trạng thái checkpoint; có runbook rollback/backfill.

Không coi test trên 12 thay đổi giả lập là bằng chứng hiệu năng cho bảng hàng tỷ dòng. Cần benchmark với partition cardinality, concurrency và data size phù hợp workload thực tế.

## 13. Đề bài mở rộng: tự kiểm thiết kế

Dựa trên dữ liệu mục 5 (không thêm bản ghi ngoài đề):

1. Nếu chỉ chạy `INSERT INTO orders_current SELECT ... FROM changes_raw`, bảng có bao nhiêu hàng vật lý sau nạp và vì sao con số đó không phải số đơn hiện hành? **Đáp án:** từ 3 + 12 = **15 hàng vật lý**, gồm bản ghi trùng, các version và tombstone chưa có semantics chính xác.
2. Nếu chọn latest theo `ingested_at` chứ không theo `source_version`, O104 và O103 dễ cho sai gì? **Đáp án:** O104 bị chọn **v0/70 USD** thay vì v1/80; O103 bị chọn **v1 UPSERT** đến 09:09 thay vì **v2 DELETE** 09:06.
3. Nếu bỏ `S.source_version > T.source_version`, chạy lại batch nào nguy hiểm? **Đáp án:** một batch cũ hoặc source replay có thể ghi đè target mới; target thiếu version bảo vệ.
4. Nếu chỉ lấy source có `business_date = 2026-12-16`, bản nào bị bỏ? **Đáp án:** correction O101 (09/12), O102 (10/12), O104 late (12/12), O103 delete (ngày NULL) và các bản khác không thuộc 16/12; chỉ thấy O105 ở 16/12.
5. Nếu xóa vật lý O103/O106 thay vì tombstone, cần thêm gì để không bị hồi sinh? **Đáp án:** nguồn quyền/trạng thái mới nhất hoặc deletion fence có version/replay guard, đồng thời xử lý privacy retention.
6. Nếu mart tính tổng theo từng ngày từ bảng current sau merge, nên rebuild ngày nào? **Đáp án:** ít nhất **09/12, 10/12, 11/12, 12/12 và 16/12**, là các ngày có đóng góp bị thay đổi hoặc thêm/bỏ; cần lấy cả ngày trước lẫn sau correction.
7. Vì sao O101 tăng 30 USD nhưng ngày 10/12 mất đóng góp 100 USD? **Đáp án:** tổng toàn bảng tăng **30**, nhưng theo ngày, 10/12 **trừ 100** và 09/12 **cộng 130**.
8. Trong run ledger, vì sao phải ghi `batch_id`, checkpoint và snapshot/version target? **Đáp án:** phân biệt replay, truy chứng cứ commit và tái lập đầu vào/đầu ra.
9. Kiểm thử nào giúp phát hiện một bản cùng key/version nhưng payload khác? **Đáp án:** source conflict gate theo key/version và content fingerprint, không chọn ngẫu nhiên.
10. Nếu BigQuery job `MERGE` thành công nhưng dashboard vẫn sai ngày 10/12, lớp nào cần điều tra? **Đáp án:** mart incremental affected-dates, cache/semantic model, version serving và reconciliation, không chỉ trạng thái job.

### 13.1. Checklist nghiệm thu

- [ ] Source cursor/ingest watermark bảo phủ cả dữ liệu đến muộn; có logic checkpoint an toàn.
- [ ] Khóa logic và thứ tự version được xác định từ nguồn đáng tin.
- [ ] Source không có same-version conflict chưa xử lý; batch `USING` duy nhất mỗi key.
- [ ] Target uniqueness và schema đúng trước/sau merge.
- [ ] `MERGE` xử lý UPSERT, DELETE, unknown DELETE và stale replay theo contract.
- [ ] Retry cùng batch không tăng logical count hoặc total amount.
- [ ] Sửa hồi tố di chuyển ngày mà không tạo duplicate key.
- [ ] Mart tính lại cả partition/group cũ và mới; có reconciliation.
- [ ] Logs, metric, audit, IAM, classification và runbook được kiểm thử.
- [ ] Có kế hoạch chi phí và hiệu năng dựa trên BigQuery job statistics.
- [ ] Consumer được thông báo khi schema, định nghĩa ngày hoặc delete semantics thay đổi.
- [ ] Gói bài thực hành độc lập với production và có thể chạy lại trong dataset/temporary scope đã duyệt.

## 14. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Coi `MERGE` là tự động dedup | Nhiều source rows khớp một target có thể lỗi hoặc sai | Kiểm version và dedup source trước MERGE |
| Chọn record mới nhất theo ingest time | Replay cũ ghi đè bản nghiệp vụ mới | So source_version/sequence đáng tin |
| Dùng `SELECT DISTINCT *` cho trạng thái current | Giữ nhiều version khác payload | Lấy latest version/key theo contract |
| Chỉ lấy `business_date = hôm nay` | Mất late arrival hoặc correction ngày cũ | Đọc theo source change cursor/ingest và xác định affected dates |
| Gắn `business_date` vào `ON` chỉ để pruning | Correction đổi ngày tạo dòng trùng | `ON` theo logical key ổn định; tối ưu có chứng cứ |
| Không xử lý DELETE khi chưa thấy row đích | Stale UPSERT có thể hồi sinh key | Giữ tombstone/deletion fence |
| Không bảo vệ source version ở target | Batch cũ ghi đè dữ liệu mới | Condition `S.version > T.version` |
| Advance checkpoint trước khi commit | Thay đổi có thể bị bỏ mất khi job lỗi | Chỉ xác nhận sau commit và kiểm tra, retry idempotent |
| Rebuild chỉ partition mới | Doanh thu ngày cũ vẫn giữ bản cũ | Rebuild old+new impacted groups |
| Coi `row_count` bằng nhau là đúng | Tiền/đơn bị sai nhưng không đổi count | Đối soát khóa, state, amount, version |
| Bật nhiều writer không kiểm xung đột | Source updates có thể ghi sai thứ tự | Serializing/idempotent policy và test concurrency |
| Dùng `FLOAT64` cho tiền không cần thiết | Sai lệch nhị phân/làm tròn | `NUMERIC`/decimal theo contract và test |
| Không tách raw/current/audit | Khó truy nguyên sửa hồi tố và replay | Giữ provenance và hợp đồng từng tài sản |
| Tin vào `SUCCESS` của job như tính đúng | Silent data corruption vượt qua CI | Gate chất lượng, reconciliation, monitoring |
| Giữ PII trong tombstone/audit vô hạn | Rủi ro privacy/retention | Tombstone tối thiểu, phân quyền và chính sách xóa |

## 15. Câu hỏi ôn tập

1. Phân biệt event time, ingest time, commit time và source version trong nạp tăng dần.
2. Vì sao `MERGE` có thể lỗi khi nguồn chứa nhiều dòng khớp cùng một hàng đích cần `UPDATE`?
3. Khi nào `DISTINCT` đủ loại replay byte-identical, và vì sao không đủ để chọn current state?
4. O104 v0 đến sau v1: nên chọn theo version hay ingest timestamp, và bằng chứng gì cho phép lựa chọn đó?
5. Khi DELETE một khóa chưa có trong target, vì sao vẫn cần lưu tombstone trong hệ thống có replay?
6. O101 được sửa từ 100 USD/10-12 thành 130 USD/09-12: ngày nào ở mart cần điều chỉnh và vì sao?
7. Vì sao `ON T.order_id=S.order_id AND T.business_date=S.business_date` có thể phá uniqueness?
8. Nếu cần giảm bytes scanned trong BigQuery, những điều kiện gì phải đúng trước khi thu hẹp target partitions?
9. Một batch `MERGE` đã commit nhưng orchestrator timeout: chạy lại an toàn cần những cơ chế nào?
10. BigQuery `MERGE` atomic có đồng nghĩa transaction bao trùm Pub/Sub checkpoint, Cloud Storage và BI refresh không?
11. Điều gì làm một bản UPSERT cùng key/version với payload khác trở thành lỗi hợp đồng?
12. Cần lưu metadata gì để tái lập việc một correction đã đi vào snapshot nào?
13. Những kiểm thử nào chứng minh ngày cũ không còn đóng góp và ngày mới nhận đủ tiền sau sửa hồi tố?
14. Khi nào nên xây current-state table rồi tái tính mart, thay vì cộng từng event vào daily revenue?
15. Làm sao phân biệt “đơn hàng thật sự tăng” với “số hàng tăng do replay/append trùng”?

**Ghi nhớ:** Nạp tăng dần bằng `MERGE` trong BigQuery phải bắt đầu từ **khóa nghiệp vụ, version đáng tin và hợp đồng trạng thái**, không bắt đầu từ một câu SQL cập nhật. Với dữ liệu trùng, đến muộn, sửa hồi tố hoặc delete, cần staging kiểm chứng, dedup theo version, điều kiện chống ghi đè, tombstone và đối soát theo **cả trạng thái cũ lẫn mới**. Khi tích hợp Google Cloud, Spark/dbt và DataOps, hãy giữ checkpoint có thể replay, audit/lineage, bảo mật và các phép thử idempotency để mỗi lần chạy lại vẫn cho **cùng kết quả nghiệp vụ hợp lệ**.
