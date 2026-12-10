# Phân biệt khóa kỹ thuật và khóa nghiệp vụ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **khóa kỹ thuật (technical/surrogate key)**, **khóa nghiệp vụ (business key)**, **khóa tự nhiên (natural key)**, **khóa ứng viên (candidate key)**, **khóa chính (primary key)** và khóa ghép.
2. Xác định **grain** — một hàng biểu diễn một đối tượng, sự kiện hay phiên bản — trước khi kiểm tra **tính duy nhất (uniqueness)**.
3. Giải thích tại sao **100% khóa kỹ thuật khác nhau không đảm bảo 100% đối tượng nghiệp vụ duy nhất**, và tại sao cùng mã đơn hàng lặp lại ở bảng event log có thể hoàn toàn hợp lệ.
4. Thiết kế khóa nghiệp vụ theo **phạm vi tenant, nguồn, trạng thái, thời gian hiệu lực**; xử lý NULL, chuỗi rỗng, số 0 đầu và biến thể chữ hoa/thường.
5. Kiểm tra độ đầy đủ và tính duy nhất của khóa bằng **PostgreSQL**; sử dụng PK, UNIQUE, partial index và ràng buộc phù hợp.
6. Dùng **Java 17** với khóa ghép có kiểu rõ ràng để đo nhóm trùng, số hàng dư và tỷ lệ duy nhất.
7. Hiểu tác động của replay, idempotency, SCD Type 2, merge/split và cập nhật pipeline đến kết quả uniqueness, đồng thời xây metric/SLO và quy trình xử lý.

## 1. Vấn đề: có PRIMARY KEY mà vẫn trùng đơn hàng?

Trong module **DATA_QUALITY**, chất lượng cần đánh giá theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Chỉ kiểm tra kiểu dữ liệu hoặc có constraint trong cơ sở dữ liệu là chưa đủ.

Giả sử bảng `orders_current` được thiết kế để lưu **một hàng hiện hành cho mỗi đơn hàng nghiệp vụ**:

| `row_sk` | `tenant_id` | `source_system` | `order_number` | `amount_vnd` |
|---:|---|---|---|---:|
| 1001 | T1 | WEB | O-100 | 100.000 |
| 1002 | T1 | WEB | O-100 | 100.000 |

Cột `row_sk` không trùng: bảng vượt qua ràng buộc `PRIMARY KEY (row_sk)`. Tuy nhiên, cả hai hàng mang cùng `(tenant_id, source_system, order_number)`. Nếu tổ hợp này định danh **một đơn**, và bảng chỉ cho phép một hàng/đơn hiện hành, dữ liệu bị lỗi **business uniqueness**.

Ngược lại, bảng `order_events` có thể chứa nhiều hàng cùng `order_number` vì đơn hàng có các sự kiện `CREATED`, `PAID`, `SHIPPED`. Tại đó, `order_number` lặp **không phải lỗi**; cần kiểm tra trùng theo **định danh sự kiện logic**.

> Tính duy nhất luôn phụ thuộc vào **đơn vị logic được định danh và phạm vi áp dụng**, không phải chỉ vào việc mỗi hàng có một số ID mới.

Do đó, trước khi viết `COUNT(DISTINCT ...)`, cần hỏi: **Một hàng trong bảng là một đơn, một event, một lượt thử thanh toán, hay một phiên bản của đơn?**

## 2. Các khái niệm khóa cần phân biệt

| Khái niệm | Vai trò | Ví dụ | Không được suy diễn |
|---|---|---|---|
| **Technical / surrogate key** | Định danh hàng hoặc phiên bản do hệ thống quản lý | `order_sk BIGINT`, UUID nội bộ | Mỗi surrogate khác nhau không có nghĩa mỗi đối tượng nghiệp vụ khác nhau |
| **Business key** | Định danh đối tượng/sự kiện theo hợp đồng nghiệp vụ, trong scope đã thống nhất | `(tenant_id, source_system, order_number)` | Không tự giả định `order_number` là duy nhất toàn công ty |
| **Natural key** | Khóa dựa trên thuộc tính có ý nghĩa nghiệp vụ | Mã sản phẩm do doanh nghiệp quản trị | Thuộc tính tự nhiên không phải lúc nào cũng ổn định hoặc độc nhất |
| **Candidate key** | Tập thuộc tính tối thiểu có thể xác định một hàng duy nhất theo hợp đồng | `order_uuid` hoặc `(tenant_id, order_number)` khi cả hai được bảo đảm duy nhất | Một tập nhìn có vẻ unique trong mẫu không chứng minh nó là candidate key lâu dài |
| **Primary key (PK)** | Khóa được chọn làm định danh chính trong bảng | `order_sk` | PK không nhất thiết là business key |
| **Unique constraint** | Quy tắc cơ sở dữ liệu ngăn một tổ hợp khóa lặp trong phạm vi bảng/index | `UNIQUE(tenant_id, source_system, order_number)` | UNIQUE không thay thế kiểm tra NULL và ý nghĩa nguồn |
| **Composite key** | Khóa gồm nhiều thành phần | `(tenant_id, source, order_number)` | Ghép chuỗi tùy tiện không tương đương tuple có kiểu |
| **Canonical ID** | Định danh chuẩn sau khi xác minh/ánh xạ danh tính giữa nhiều nguồn | `customer_global_id` | Nhiều alias cùng canonical ID không tự động là duplicate |

### 2.1. Khóa kỹ thuật

Khóa kỹ thuật thường do database/application cấp:

~~~text
row_sk = 1001
row_sk = 1002
row_sk = 1003
~~~

Ưu điểm: thường gọn, dễ tham chiếu bằng foreign key, ít bị tác động khi mã nghiệp vụ đổi, phù hợp bảng lịch sử nhiều phiên bản. Nhưng mỗi lần insert có thể cấp một `row_sk` mới **cho đúng đối tượng đã tồn tại**.

Ví dụ backfill đọc lại cùng một đơn nhưng dùng `INSERT` thay vì upsert theo business key; các hàng có `row_sk` khác nhau đều qua PK nhưng business uniqueness bị vi phạm.

### 2.2. Khóa nghiệp vụ

Business key đến từ cách nghiệp vụ nhận diện đơn vị logic, ví dụ:

~~~text
tenant_id     = T1
source_system = WEB
order_number  = O-100

Business key = (T1, WEB, O-100)
~~~

Nó có thể là **một cột** hoặc **nhiều cột**. Một mã do phần mềm cấp (ví dụ `payment_id`) vẫn có thể là business key nếu hệ thống tiêu thụ dùng nó làm danh tính có hợp đồng.

**Loại dữ liệu không quyết định vai trò khóa.** UUID có thể là surrogate nội bộ hoặc identifier chính thức được dùng trong nghiệp vụ; một chuỗi có thể là business key hoặc chỉ là nhãn hiển thị.

### 2.3. Khóa tự nhiên có những rủi ro nào?

Những thông tin như tên, email, điện thoại hoặc địa chỉ thường **không phải khóa định danh bền vững**: có thể đổi, trùng, chia sẻ, thiếu hoặc bị nhập sai. Mã SKU, số chứng từ hoặc số định danh được quản lý có thể tốt hơn, nhưng cần xác minh **phạm vi duy nhất, hiệu lực, quy tắc cấp lại và mức bảo vệ riêng tư**.

Nếu khóa tự nhiên dài/dễ thay đổi, có thể chọn surrogate PK để lưu hàng nhưng vẫn thiết lập **unique constraint trên business key** được nghiệp vụ duyệt.

## 3. Grain quyết định quy tắc duy nhất

**Grain** định nghĩa **một hàng đại diện cho gì**. Bảng dưới cho thấy cùng một mã có thể lặp hợp lệ ở bảng này nhưng là lỗi ở bảng khác:

| Dataset | Grain | Technical key | Quy tắc uniqueness cần đánh giá |
|---|---|---|---|
| `orders_current` | Một hàng/đơn hiện hành | `order_sk` | Một `(tenant, source, order_number)` |
| `order_events` | Một hàng/sự kiện logic | `event_row_sk` | Một `(source, event_id)` |
| `payment_attempts` | Một hàng/lần thử | `attempt_sk` | Một `(gateway, attempt_id)` |
| `order_items` | Một hàng/dòng sản phẩm | `line_sk` | `(order_id, line_number)` nếu line_number là số dòng duy nhất trong đơn |
| `customers_scd2` | Một hàng/phiên bản khách | `customer_sk` | Không quá một phiên bản hiện hành; các khoảng hiệu lực không chồng nhau |
| `source_alias_map` | Một hàng/alias mapping theo thời gian | `alias_sk` | Một alias không có nhiều mapping VERIFIED cùng hiệu lực |
| `inventory_snapshot` | Một hàng/SKU–kho–thời điểm | `snapshot_row_sk` | Một `(warehouse, sku, snapshot_at)` |

### 3.1. Namespace và phạm vi duy nhất

Hai nguồn có thể cùng cấp `order_number = 'O-100'` nhưng cho hai đơn khác nhau. Hai tenant cũng có thể làm vậy. Nếu business key được định nghĩa là `(tenant_id, source_system, order_number)`, các tuple sau **phân biệt**:

~~~text
(T1, WEB, O-100)
(T1, POS, O-100)
(T2, WEB, O-100)
~~~

Không được chỉ đếm `DISTINCT order_number` để kết luận có bao nhiêu đơn nghiệp vụ. Ngược lại, **không thêm source/tenant/ngày một cách tùy tiện** nếu nguồn cam kết mã đơn là duy nhất trên toàn nền tảng: thêm thành phần có thể che một lỗi trùng thật.

### 3.2. Scope: hàng hiện hành hay lịch sử?

Nếu dataset có cả hàng `CURRENT`, `SOFT_DELETED` và các phiên bản cũ, quy tắc uniqueness cần ghi rõ:

- Chỉ kiểm tra **current/active** hay toàn bộ lịch sử?
- Cho phép mã được cấp lại sau soft-delete không?
- Khi có nhiều phiên bản, mốc hiệu lực nào và khoảng nào được phép đồng tồn tại?
- Trạng thái hủy đơn có còn một hàng ở bảng current không?

Một `UNIQUE(customer_id)` trên bảng SCD2 thường **quá chặt**, vì cùng khách hàng có nhiều phiên bản hợp lệ. Nhưng chỉ dùng `PRIMARY KEY(customer_sk)` lại **quá lỏng** nếu hai phiên bản cùng đang current.

## 4. Tính duy nhất khác các chiều chất lượng còn lại

Trong DATA_QUALITY, uniqueness liên quan nhưng **không đồng nghĩa** với năm chiều còn lại:

| Chiều | Câu hỏi | Tương tác với khóa |
|---|---|---|
| **Đầy đủ** | Khóa bắt buộc có mặt chưa, sự kiện nguồn có đủ chưa? | `order_number IS NULL` là lỗi completeness; sự kiện chưa tới không có hàng để kiểm tra duplicate |
| **Hợp lệ** | ID đúng miền/định dạng đã công bố chưa? | `O-100` đúng mẫu không chứng minh đối tượng là duy nhất |
| **Chính xác** | Mã có gắn đúng đối tượng, số tiền có đúng nguồn chuẩn không? | Hai hàng trùng có thể mang số tiền khác nhau; xóa bừa có thể để lại hàng sai |
| **Nhất quán** | Mapping và quan hệ giữa hệ thống có đúng không? | Hai alias từ hai nguồn cùng canonical customer có thể hợp lệ |
| **Duy nhất** | Có hơn một hàng cho cùng đơn vị logic được phép một hàng không? | Phải xác định grain và business key |
| **Kịp thời** | Dữ liệu/phiên bản đã tới đúng lúc chưa? | Event được replay muộn có thể tạo duplicate sau cutoff |

Một tỷ lệ uniqueness cao không đảm bảo completeness/accuracy cao. Ví dụ pipeline **loại hết các hàng lỗi** trước khi đo sẽ làm uniqueness trên phần còn lại có vẻ tốt, nhưng có thể đánh mất nhiều đơn hàng kỳ vọng.

## 5. Ví dụ xuyên suốt: bảy hàng với khóa kỹ thuật khác nhau

Giả sử bảng staging cần được chuyển thành bảng **một đơn hiện hành/một business key**. Dữ liệu có:

| `row_sk` | Tenant | Source | Order number | Số tiền (VND) | Ý nghĩa |
|---:|---|---|---|---:|---|
| 1001 | T1 | WEB | O-100 | 100.000 | Đơn A |
| 1002 | T1 | WEB | O-100 | 100.000 | Nhóm trùng cần điều tra |
| 1003 | T1 | WEB | O-101 | 125.000 | Đơn B |
| 1004 | T1 | POS | O-100 | 70.000 | Khóa khác do source |
| 1005 | T2 | WEB | O-100 | 90.000 | Khóa khác do tenant |
| 1006 | T1 | WEB | NULL | 60.000 | Thiếu thành phần khóa |
| 1007 | T1 | WEB | `'  '` | 80.000 | Chuỗi chỉ có khoảng trắng |

Kết luận:

- Có **7/7 khóa kỹ thuật** `row_sk` duy nhất.
- Có **5/7 hàng** có business key đủ ba thành phần.
- Trong 5 hàng đủ khóa, có **4 business key phân biệt**.
- Một nhóm trùng là `(T1,WEB,O-100)`, chứa 2 hàng.
- Số hàng dư vượt quá một hàng/khóa là **1**.
- Có **3 business key chỉ xuất hiện một lần** trên 4 business key phân biệt.
- Tỷ lệ khóa singleton là **3/4 = 75%**.
- Tỷ lệ **hàng thuộc nhóm singleton trên hàng đủ khóa** là **3/5 = 60%**.

**75% và 60% là hai metric khác nhau**, không phải lỗi làm tròn. Metric 75% lấy mẫu số là **khóa logic phân biệt**; metric 60% lấy mẫu số là **hàng vật lý có khóa hợp lệ**.

Hai hàng thiếu khóa (1006 và 1007) **không tự động đạt uniqueness**. Chúng chưa đủ thông tin để ghép theo business identity. Phải báo **key completeness** riêng, không xóa khỏi báo cáo.

### 5.1. Có nên tự xóa hàng 1002?

Chưa. Dữ liệu hiện có chưa chứng minh hàng nào là **bản ghi đúng**, hoặc vì sao chúng bị lặp:

- Retry/replay đã chèn lại đơn?
- Một bản là cập nhật hợp lệ có version, nhưng đích không mô hình hóa version?
- Có sự cố khi merge hai pipeline?
- Nguồn có hai đơn thật nhưng business key thiết kế thiếu thành phần?

Chỉ sau khi kiểm tra **source of truth, idempotency key, lịch sử version, ngữ nghĩa bản ghi và cutoff**, mới quyết định deduplicate, sửa mapping hay sửa hợp đồng khóa.

## 6. Định nghĩa rule uniqueness có thể kiểm toán

Một quy tắc nên nói rõ:

> Trong **dataset, phiên bản/snapshot, phạm vi trạng thái và thời gian** được chỉ định, mỗi **business key đúng grain** phải xuất hiện **đúng số lần được phép**.

Ví dụ hợp đồng minh họa:

~~~yaml
rule_id: DQ-ORDER-CURRENT-UNIQUE-01
dimension: UNIQUENESS
dataset: orders_current
owner: Order Data Owner
grain: one active current row per business order
technical_key: order_sk
business_key: [tenant_id, source_system, order_number]
key_completeness: all components required
normalization: exact text; case and leading zero significant
scope: active_current_rows
snapshot: finalized reconciliation snapshot
expected_count_per_business_key: 1
on_duplicate: quarantine and investigate; no arbitrary row selection
metrics:
  - missing_business_key_rows
  - duplicate_key_groups
  - extra_rows
  - singleton_key_ratio
rule_version: 1
~~~

Bản đặc tả trên là **ví dụ học thuật**, không phải YAML metadata của bài học.

**Thông tin quan trọng:**

1. **Grain:** một hàng biểu diễn gì?
2. **Đơn vị khóa:** tenant, source và order có đúng là identity nghiệp vụ không?
3. **Key completeness:** các thành phần được phép NULL/rỗng không?
4. **Scope:** tính cho active/current, lịch sử hay mọi event?
5. **Cutoff:** ảnh chụp nào, pipeline đã final chưa?
6. **Kết quả:** PASS/FAIL/UNKNOWN/NO_DATA và reason code?
7. **Hành động:** ai sở hữu sửa và có cần chặn công bố không?

Nếu business key chưa chắc chắn, đánh giá chỉ có thể là **PROVISIONAL/UNKNOWN**; không chọn một khóa khác để chỉ số đẹp hơn.

## 7. Thực hành PostgreSQL: tạo dữ liệu và profiling

Các câu lệnh dưới dùng **PostgreSQL** với bảng tạm. Chúng tạo đúng bảy hàng ở mục 5, chưa gắn unique constraint nghiệp vụ để nhìn thấy lỗi.

### 7.1. Tạo bộ dữ liệu

~~~sql
CREATE TEMP TABLE orders_current_raw (
    row_sk BIGINT PRIMARY KEY,
    tenant_id TEXT,
    source_system TEXT,
    order_number TEXT,
    amount_vnd BIGINT
);

INSERT INTO orders_current_raw
    (row_sk, tenant_id, source_system, order_number, amount_vnd)
VALUES
    (1001, 'T1', 'WEB', 'O-100', 100000),
    (1002, 'T1', 'WEB', 'O-100', 100000),
    (1003, 'T1', 'WEB', 'O-101', 125000),
    (1004, 'T1', 'POS', 'O-100',  70000),
    (1005, 'T2', 'WEB', 'O-100',  90000),
    (1006, 'T1', 'WEB', NULL,     60000),
    (1007, 'T1', 'WEB', '  ',     80000);
~~~

### 7.2. Đếm giá trị khóa thiếu

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
    ) AS tenant_missing,
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
    ) AS source_missing,
    COUNT(*) FILTER (
        WHERE order_number IS NULL OR BTRIM(order_number) = ''
    ) AS order_number_missing,
    COUNT(*) FILTER (
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND source_system IS NOT NULL
          AND BTRIM(source_system) <> ''
          AND order_number IS NOT NULL
          AND BTRIM(order_number) <> ''
    ) AS complete_business_key_rows
FROM orders_current_raw;
~~~

Kết quả: **7 hàng tổng**, không thiếu tenant/source, **2 hàng thiếu order_number**, **5 hàng có đầy đủ business key**.

Tổng số lỗi thiếu theo từng trường có thể lớn hơn số hàng thiếu khóa khi một hàng thiếu nhiều thành phần. Vì vậy cần một **cờ đánh giá đủ khóa trên từng hàng**, không chỉ cộng count NULL của ba cột.

### 7.3. Tìm business key bị lặp

~~~sql
WITH keyed AS (
    SELECT *
    FROM orders_current_raw
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND order_number IS NOT NULL
      AND BTRIM(order_number) <> ''
)
SELECT
    tenant_id, source_system, order_number,
    COUNT(*) AS copies,
    MIN(row_sk) AS min_row_sk,
    MAX(row_sk) AS max_row_sk
FROM keyed
GROUP BY tenant_id, source_system, order_number
HAVING COUNT(*) > 1
ORDER BY copies DESC, tenant_id, source_system, order_number;
~~~

Kết quả là **một nhóm**: `(T1,WEB,O-100)`, `copies = 2`, `min_row_sk = 1001`, `max_row_sk = 1002`.

**Không dùng `MIN(row_sk)` làm bằng chứng chọn bản ghi đúng.** ID kỹ thuật tăng dần không đồng nghĩa thứ tự hiệu lực nghiệp vụ, nhất là khi có replay hoặc backfill.

### 7.4. Đếm số nhóm trùng và số hàng dư

~~~sql
WITH keyed AS (
    SELECT tenant_id, source_system, order_number
    FROM orders_current_raw
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND order_number IS NOT NULL
      AND BTRIM(order_number) <> ''
),
per_key AS (
    SELECT
        tenant_id, source_system, order_number,
        COUNT(*) AS copies
    FROM keyed
    GROUP BY tenant_id, source_system, order_number
)
SELECT
    COUNT(*) AS distinct_business_keys,
    COUNT(*) FILTER (WHERE copies = 1)
        AS singleton_business_keys,
    COUNT(*) FILTER (WHERE copies > 1)
        AS duplicate_key_groups,
    COALESCE(SUM(GREATEST(copies - 1, 0)), 0)
        AS extra_rows,
    COALESCE(SUM(copies), 0)
        AS complete_key_rows,
    COALESCE(SUM(copies) FILTER (WHERE copies = 1), 0)
        AS rows_in_singleton_groups,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE copies = 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS singleton_key_pct,
    ROUND(
        100.0 * COALESCE(
            SUM(copies) FILTER (WHERE copies = 1), 0
        ) / NULLIF(SUM(copies), 0), 2
    ) AS singleton_row_pct
FROM per_key;
~~~

| Metric | Giá trị | Diễn giải |
|---|---:|---|
| distinct_business_keys | **4** | Khóa ghép phân biệt đầy đủ |
| singleton_business_keys | **3** | Khóa có đúng một hàng |
| duplicate_key_groups | **1** | Nhóm khóa có hơn một hàng |
| extra_rows | **1** | Số hàng vượt một hàng/khóa |
| complete_key_rows | **5** | Năm hàng đủ thành phần khóa |
| rows_in_singleton_groups | **3** | Ba hàng không nằm trong nhóm trùng |
| singleton_key_pct | **75,00%** | 3/4 khóa phân biệt |
| singleton_row_pct | **60,00%** | 3/5 hàng đủ khóa |

Nếu tập `per_key` rỗng, hai tỷ lệ trả `NULL`; không được tự đổi thành **100% PASS**. Tùy hợp đồng, trả `NO_EVALUABLE_KEYS` hoặc `NO_DATA`, đồng thời kiểm tra vì sao không có khóa hợp lệ.

### 7.5. Truy nguyên mọi hàng thuộc nhóm trùng

~~~sql
WITH keyed AS (
    SELECT *
    FROM orders_current_raw
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND order_number IS NOT NULL
      AND BTRIM(order_number) <> ''
),
duplicate_keys AS (
    SELECT tenant_id, source_system, order_number,
           COUNT(*) AS copies
    FROM keyed
    GROUP BY tenant_id, source_system, order_number
    HAVING COUNT(*) > 1
)
SELECT
    o.row_sk, o.tenant_id, o.source_system,
    o.order_number, o.amount_vnd, d.copies
FROM keyed AS o
JOIN duplicate_keys AS d
  ON d.tenant_id = o.tenant_id
 AND d.source_system = o.source_system
 AND d.order_number = o.order_number
ORDER BY o.tenant_id, o.source_system,
         o.order_number, o.row_sk;
~~~

Kết quả chứa **cả hàng 1001 lẫn 1002**. Giữ danh sách này làm bằng chứng cùng nguồn/batch, phiên bản và thông tin đối soát; không tự xóa chỉ vì hai số tiền giống nhau.

### 7.6. Vì sao COUNT(DISTINCT) dễ đánh lạc hướng?

~~~sql
SELECT COUNT(DISTINCT order_number)
FROM orders_current_raw;
~~~

Truy vấn này chỉ đếm giá trị phân biệt **một cột**; `O-100` của tenant/source khác nhau bị gộp lại. `COUNT(DISTINCT order_number)` cũng bỏ qua `NULL`, trong khi khoảng trắng vẫn là chuỗi có giá trị.

Ngay cả với `COUNT(DISTINCT (tenant_id, source_system, order_number))`, phải định nghĩa cách xử lý các thành phần thiếu và grain. Dùng `GROUP BY` trên **các hàng có khóa đầy đủ** như trên làm tử/mẫu dễ kiểm toán.

## 8. Dùng constraint để bảo vệ hai loại khóa

### 8.1. PK kỹ thuật và UNIQUE nghiệp vụ bổ sung cho nhau

Một bảng trạng thái hiện hành có thể dùng:

~~~sql
CREATE TEMP TABLE orders_current_checked (
    order_sk BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL
        CHECK (BTRIM(tenant_id) <> ''),
    source_system TEXT NOT NULL
        CHECK (BTRIM(source_system) <> ''),
    order_number TEXT NOT NULL
        CHECK (BTRIM(order_number) <> ''),
    amount_vnd BIGINT NOT NULL,
    CONSTRAINT uq_order_business
        UNIQUE (tenant_id, source_system, order_number)
);
~~~

Trong đó:

- `PRIMARY KEY(order_sk)` ngăn hai hàng trùng **khóa kỹ thuật**.
- `NOT NULL` và `CHECK` kiểm soát **đầy đủ, hợp lệ** của business key.
- `UNIQUE(tenant_id, source_system, order_number)` ngăn trùng **đơn nghiệp vụ** đúng phạm vi.
- `amount_vnd NOT NULL` là quy tắc đầy đủ thuộc tính tiền, không tự chứng minh accuracy.

Không thể chèn nguyên bảy hàng có lỗi vào bảng này. Trước khi áp constraint vào bảng thật, cần xác minh quy tắc, thống kê lỗi hiện hữu và có phương án xử lý; không tự loại bản ghi lỗi khỏi hệ thống.

### 8.2. UNIQUE gặp NULL

Trong PostgreSQL, ràng buộc `UNIQUE` thông thường **có thể cho phép nhiều bản ghi có NULL** ở một thành phần. Như vậy nếu chỉ tạo `UNIQUE(tenant_id, source_system, order_number)` mà không có `NOT NULL`, các bản ghi thiếu `order_number` vẫn có thể không bị từ chối.

PostgreSQL 15+ hỗ trợ `UNIQUE NULLS NOT DISTINCT`, xem NULL là không phân biệt trong ràng buộc unique. Nhưng dù chỉ cho **một hàng có NULL**, business key bắt buộc vẫn đang **thiếu**. Ràng buộc loại này không thay thế `NOT NULL` và rule đánh giá completeness.

`NULL`, chuỗi `''`, chuỗi `'  '` và placeholder `'UNKNOWN'` là các trường hợp khác nhau. Nếu nghiệp vụ chưa quy định, không được tự gom tất cả thành một mã giả rồi kết luận đó là một đối tượng.

### 8.3. Khi nào cần partial unique index?

Nếu bảng có nhiều phiên bản/hàng soft-delete và hợp đồng chỉ yêu cầu một bản ghi **active** trên mỗi khóa:

~~~sql
-- Mẫu áp dụng cho bảng orders_with_history đã tồn tại:
CREATE UNIQUE INDEX uq_active_order_business
ON orders_with_history (
    tenant_id, source_system, order_number
)
WHERE deleted_at IS NULL;
~~~

Chỉ đúng nếu `deleted_at IS NULL` thực sự có nghĩa là **active**, và nghiệp vụ cho phép cùng khóa xuất hiện lại trong lịch sử. Nhiều hệ thống **không cho phép tái sử dụng** order number, ngay cả khi đơn đã xóa mềm; dùng unique index chỉ trên active có thể quá lỏng.

**Partial unique index không tự bảo đảm khoảng hiệu lực lịch sử không chồng nhau.** Với SCD2 cần kiểm tra thêm quan hệ thời gian.

## 9. SCD Type 2: cùng business key ở nhiều hàng là hợp lệ khi nào?

Giả sử dimension lịch sử khách hàng có:

| `customer_sk` | `tenant_id` | `customer_business_id` | `valid_from` | `valid_to` |
|---:|---|---|---|---|
| 301 | T1 | C-01 | 01/01/2026 | 01/06/2026 |
| 302 | T1 | C-01 | 01/06/2026 | NULL |
| 303 | T1 | C-02 | 01/01/2026 | NULL |

Hai hàng 301 và 302 cùng customer `C-01` **không phải duplicate sai**: chúng đại diện cho **hai phiên bản khác nhau** và các khoảng hiệu lực **[from,to)** không chồng nhau.

Quy tắc cần bảo đảm:

1. Các `customer_sk` là PK của từng phiên bản.
2. Một business customer có **không quá một bản current** nếu đó là hợp đồng.
3. Không có **hai phiên bản cùng business key đang hiệu lực ở cùng thời điểm**.
4. `valid_from`/`valid_to` là timestamp nhất quán và có chính sách thời gian rõ.

### 9.1. Tìm hai bản current

~~~sql
SELECT
    tenant_id,
    customer_business_id,
    COUNT(*) AS current_versions
FROM customer_dim
WHERE valid_to IS NULL
GROUP BY tenant_id, customer_business_id
HAVING COUNT(*) > 1;
~~~

Đây là truy vấn cho bảng `customer_dim` trong môi trường có SCD2, không phải bảng tạm `orders_current_raw` ở mục 7. Phải kiểm tra business key thiếu riêng: NULL hoặc rỗng không được gọi là danh tính khách hàng duy nhất.

Nếu hợp đồng chỉ cho một current row/business key:

~~~sql
CREATE UNIQUE INDEX uq_customer_current
ON customer_dim (tenant_id, customer_business_id)
WHERE valid_to IS NULL;
~~~

Index này chỉ phù hợp sau khi xử lý dữ liệu lịch sử lỗi và xác nhận quy tắc `valid_to IS NULL` là current. Nó **không ngăn overlap** giữa hai hàng đều đã có `valid_to` khác NULL.

### 9.2. Phát hiện overlap lịch sử

~~~sql
SELECT
    a.tenant_id,
    a.customer_business_id,
    a.customer_sk AS first_sk,
    b.customer_sk AS second_sk
FROM customer_dim AS a
JOIN customer_dim AS b
  ON b.tenant_id = a.tenant_id
 AND b.customer_business_id = a.customer_business_id
 AND b.customer_sk > a.customer_sk
 AND a.valid_from < COALESCE(
       b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
       a.valid_to, 'infinity'::timestamptz)
WHERE a.customer_business_id IS NOT NULL
  AND BTRIM(a.customer_business_id) <> '';
~~~

Theo các khoảng nửa mở **[from,to)**, hai hàng kết thúc và bắt đầu **đúng cùng mốc** không overlap. Truy vấn giả định `valid_to IS NULL` là vô hạn tương lai và các khoảng thời gian đã qua kiểm tra `valid_to > valid_from`.

Khi các phiên bản chồng hiệu lực, một event join vào dimension theo business key + thời gian có thể khớp **hai hàng**, làm tăng count hoặc tổng tiền. Cần kết hợp constraint/range exclusion và transaction để ngăn lỗi concurrent update, không chỉ chạy query sau đó.

### 9.3. Rekey, merge và split

Một source ID có thể được đổi, tái sử dụng hoặc ánh xạ tới canonical ID mới do xác minh lại danh tính. Những tình huống này phải được quản lý bằng:

- **Source namespace** và ID gốc.
- **Canonical identity** được quản trị, có chủ sở hữu.
- **Crosswalk mapping** có trạng thái VERIFIED và khoảng hiệu lực.
- **Version** để tái lập báo cáo trước và sau khi merge/split.

Hai alias từ CRM và Billing cùng một canonical customer có thể **đúng**, không phải duplicate. Nhưng một alias đang có hiệu lực mà trỏ tới **hai canonical customer mâu thuẫn** là lỗi mapping/consistency cần điều tra.

## 10. Event log, retry và idempotency

Một đơn O-100 phát ba logical events:

~~~text
event_id = EVT-01; order = O-100; type = CREATED
event_id = EVT-02; order = O-100; type = PAID
event_id = EVT-03; order = O-100; type = SHIPPED
~~~

Đây là ba sự kiện logic hợp lệ. Nhưng nếu EVT-02 được chuyển phát lại ba lần:

~~~text
event_id = EVT-02; delivery_attempt = 1
event_id = EVT-02; delivery_attempt = 2
event_id = EVT-02; delivery_attempt = 3
~~~

thì:

- Ở **transport log**, ba lần gửi có thể là ba hàng hợp lệ nếu mỗi lần có khóa `delivery_attempt_id`.
- Ở **logical event table**, EVT-02 phải xuất hiện **một lần** theo event ID.
- Ở **orders_current**, O-100 vẫn chỉ có **một trạng thái hiện hành** theo business key.

**Idempotency** nghĩa là xử lý lại cùng một thao tác **không tạo tác dụng phụ bổ sung ngoài dự kiến**. Khóa idempotency phải ổn định qua retry; UUID mới được sinh cho từng lần retry không giúp hệ thống nhận ra cùng yêu cầu nghiệp vụ.

### 10.1. Chống race trong cơ sở dữ liệu

Kiểm tra trùng bằng `SELECT` rồi `INSERT` ở ứng dụng có thể thất bại khi **hai tiến trình đồng thời** cùng thấy “chưa có hàng”. Ràng buộc unique ở database giúp bảo vệ tính duy nhất tốt hơn.

Ví dụ:

~~~sql
INSERT INTO orders_current_checked
    (tenant_id, source_system, order_number, amount_vnd)
VALUES
    ('T1', 'WEB', 'O-101', 125000)
ON CONFLICT (tenant_id, source_system, order_number)
DO NOTHING;
~~~

`ON CONFLICT DO NOTHING` ngăn bản sao được chèn vào bảng này, **nhưng không chứng minh payload của lần gửi lại giống payload đang lưu**. Nếu cùng khóa nhưng `amount_vnd` khác nhau, cần cảnh báo **CONFLICTING_PAYLOAD**, đối soát nguồn và áp dụng chính sách version/update được phê duyệt.

Tương tự, `ON CONFLICT DO UPDATE` không tự đúng: bản đến muộn có thể là bản cũ. Không ghi đè dữ liệu authoritative mà không xác minh **sequence/version và điều kiện thắng-thua**.

### 10.2. DISTINCT không phải cách sửa trùng toàn năng

~~~sql
SELECT DISTINCT tenant_id, source_system, order_number
FROM orders_current_raw;
~~~

Truy vấn chỉ trả tuple khóa phân biệt, **không giải thích vì sao bản ghi trùng**, không so nội dung tiền hoặc chỉ ra bản có hiệu lực. Nếu dùng `SELECT DISTINCT *`, hai hàng có `row_sk` khác nhau **vẫn không trùng hoàn toàn theo tất cả cột**.

`ROW_NUMBER()` để chọn “mới nhất” cũng không tự đủ: `ingested_at` mới có thể là replay của event cũ. Cần thứ tự nghiệp vụ và nguồn có thẩm quyền, ghi version và giữ lịch sử để audit.

## 11. NULL, cách chuẩn hóa và bẫy khóa ghép

### 11.1. NULL không có nghĩa hai bản ghi là cùng đối tượng

Trong SQL:

~~~sql
SELECT
    NULL = NULL AS unknown_comparison,
    NULL IS NULL AS is_missing,
    NULL IS NOT DISTINCT FROM NULL AS null_safe_equal;
~~~

`NULL = NULL` cho UNKNOWN, còn `IS NOT DISTINCT FROM` coi hai NULL tương đương **để so giá trị**, không phải bằng chứng hai bản ghi chưa có order_number là **cùng một đơn**.

Đối với business key bắt buộc bị thiếu, nên báo **FAIL_REQUIRED_KEY** ở phép đo completeness và **UNKNOWN_KEY** khi chưa đủ bằng chứng đánh giá uniqueness. Không cho PASS chỉ vì `COUNT(DISTINCT order_number)` bỏ qua NULL.

### 11.2. Không tự ép mã nguồn sang số

~~~text
"00042"  !=  "42"    (nếu source phân biệt hai mã này)
"ab-01"  !=  "AB-01" (nếu source phân biệt chữ hoa/thường)
~~~

Mã khách hàng hay đơn hàng thường là **identifier**, không phải số học. Ép `"00042"` thành integer `42` có thể gộp nhầm hai đối tượng. Cần giữ giá trị gốc, namespace và quy tắc chuẩn hóa có version. Không tự xóa dấu gạch nối, dấu tiếng Việt hoặc toàn bộ khoảng trắng nếu không có hợp đồng.

Nếu nguồn quy định `" ab-01 "` và `"AB-01"` tương đương, hãy chuẩn hóa có chủ đích rồi **kiểm tra collision** trước khi dùng làm khóa. Chính sách chuẩn hóa có thể khác nhau giữa CRM, Billing và POS.

### 11.3. Đừng ghép khóa bằng delimiter không escape

Hai tuple:

~~~text
(T1, "A|B", "C")
(T1, "A", "B|C")
~~~

có thể đều trở thành `T1|A|B|C` nếu ghép chuỗi bằng dấu `|` mà không escape. Trong PostgreSQL hãy `GROUP BY tenant_id, source_system, order_number` trực tiếp; trong Java dùng `record BusinessKey` có ba trường.

Một hash từ chuỗi khóa không đủ để chứng minh danh tính, nhất là khi cách serialize không đơn trị hoặc có rủi ro collision. Phải bảo toàn cấu trúc khóa, phiên bản và dữ liệu gốc.

### 11.4. JOIN fan-out biến uniqueness thành sai số tiền

Nếu `orders_current_raw` có hai hàng cho `(T1,WEB,O-100)`, `JOIN` một payment của đơn đó vào bảng orders có thể sinh **hai hàng payment**. Khi `SUM(amount)` sau join, tiền bị cộng đôi. Vì vậy nên kiểm tra **cardinality** mỗi phía trước các phép join nghiệp vụ, nhất là khi tính KPI tài chính.

## 12. Java 17: đo số business key trùng

Dùng một `record BusinessKey` để giữ tuple `(tenant,source,orderNumber)`. Không ghép chuỗi hoặc ép ID sang số. Ví dụ chạy được với Java 17:

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class BusinessKeyUniqueness {
    record Row(
            long rowSk, String tenant, String source,
            String orderNumber
    ) {}

    record BusinessKey(
            String tenant, String source, String orderNumber
    ) {}

    record Summary(
            long totalRows,
            long technicalUnique,
            long completeBusinessKeyRows,
            long missingBusinessKeyRows,
            long distinctBusinessKeys,
            long singletonKeys,
            long duplicateKeyGroups,
            long extraRows
    ) {
        double singletonKeyPercentage() {
            if (distinctBusinessKeys == 0) return Double.NaN;
            return 100.0 * singletonKeys / distinctBusinessKeys;
        }
    }

    static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    static Summary evaluate(List<Row> rows) {
        Set<Long> technicalIds = new HashSet<>();
        Map<BusinessKey, Long> perKey = new HashMap<>();
        long complete = 0;
        long missing = 0;

        for (Row row : rows) {
            if (!technicalIds.add(row.rowSk())) {
                throw new IllegalStateException(
                        "Duplicate technical ID: " + row.rowSk());
            }

            if (!present(row.tenant())
                    || !present(row.source())
                    || !present(row.orderNumber())) {
                missing++;
                continue;
            }

            BusinessKey businessKey = new BusinessKey(
                    row.tenant(), row.source(), row.orderNumber());
            perKey.merge(businessKey, 1L, Long::sum);
            complete++;
        }

        long singleton = 0;
        long duplicateGroups = 0;
        long extra = 0;

        for (long copies : perKey.values()) {
            if (copies == 1) {
                singleton++;
            } else {
                duplicateGroups++;
                extra += copies - 1;
            }
        }

        return new Summary(
                rows.size(), technicalIds.size(),
                complete, missing, perKey.size(),
                singleton, duplicateGroups, extra);
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row(1001, "T1", "WEB", "O-100"),
            new Row(1002, "T1", "WEB", "O-100"),
            new Row(1003, "T1", "WEB", "O-101"),
            new Row(1004, "T1", "POS", "O-100"),
            new Row(1005, "T2", "WEB", "O-100"),
            new Row(1006, "T1", "WEB", null),
            new Row(1007, "T1", "WEB", "  ")
        );

        Summary result = evaluate(rows);
        System.out.println(result);
        System.out.printf(java.util.Locale.ROOT,
                "Singleton key ratio = %.2f%%%n",
                result.singletonKeyPercentage());
    }
}
~~~

Giá trị kết quả (record có thể được in dưới dạng `Summary[...]`):

~~~text
totalRows = 7
technicalUnique = 7
completeBusinessKeyRows = 5
missingBusinessKeyRows = 2
distinctBusinessKeys = 4
singletonKeys = 3
duplicateKeyGroups = 1
extraRows = 1
Singleton key ratio = 75.00%
~~~

### 12.1. Ý nghĩa và giới hạn của ví dụ Java

- Chương trình **từ chối khóa kỹ thuật trùng** nhưng vẫn **phát hiện khóa nghiệp vụ lặp**.
- T1/WEB/O-100 khác T1/POS/O-100 và T2/WEB/O-100.
- `isBlank()` chỉ là chính sách **phát hiện thiếu** trong ví dụ; chương trình không tự trim rồi đổi ID nguồn.
- Dữ liệu chưa có khóa đầy đủ được đếm riêng, không nhập nhằng với trường hợp business key unique.
- Nó không suy ra bản ghi nào trong nhóm trùng là đúng. Cần **source of truth, event version và quy trình đối soát**.
- Nó giữ dữ liệu trong RAM; khối lượng lớn có thể dùng SQL `GROUP BY`, stateful streaming có checkpoint và shard theo **khóa**, tránh một business key nằm ở nhiều partition mà bị đếm thiếu.
- Trên dữ liệu lớn, cần kiểm soát overflow của bộ đếm; giữ `snapshot_id`, `rule_version` và reason code trong kết quả giám sát.

## 13. Đo chỉ số uniqueness và thiết lập SLO

Định nghĩa:

- \(N\): tổng số hàng trong snapshot thuộc phạm vi.
- \(M\): số hàng có business key đầy đủ, đủ điều kiện đánh giá trùng.
- \(K\): số business key phân biệt từ những hàng đó.
- \(S\): số business key có đúng một hàng.
- \(D\): số business key có hơn một hàng.
- \(E=M-K\): tổng số **hàng dư** so với quy tắc một hàng/khóa.

Khi mẫu số dương:

\[
\operatorname{KeyCompleteness}=\frac{M}{N}
\]

\[
\operatorname{SingletonKeyRatio}=\frac{S}{K}
\]

\[
\operatorname{ExtraRowRate}=\frac{E}{M}
\]

Nếu `N=0`, `M=0` hoặc `K=0` ở phép đo tương ứng, trả **NO_DATA/NO_EVALUABLE_KEYS** theo hợp đồng, **không gán 100%**.

Với ví dụ:

| Metric | Công thức | Kết quả |
|---|---:|---:|
| Đầy đủ business key | 5/7 | **71,43%** |
| Tỷ lệ khóa singleton | 3/4 | **75,00%** |
| Nhóm khóa bị trùng | D | **1 nhóm** |
| Hàng dư | E | **1 hàng** |
| Tỷ lệ hàng dư trên hàng đủ khóa | 1/5 | **20,00%** |

**Không lấy 75% để che 2 hàng thiếu khóa.** Hai metric “có thể đánh giá” và “đạt duy nhất trên phần đánh giá được” phải đi cùng nhau.

### 13.1. SLO minh họa

> Trong cửa sổ 30 ngày, trên các snapshot đã final, ít nhất **99,99% business key hợp lệ của bảng đơn hiện hành** chỉ có một hàng, đồng thời **100% hàng thuộc phạm vi đo** phải có các thành phần business key bắt buộc.

Trước khi sử dụng, cần làm rõ:

- Snapshot theo ngày hay một snapshot cuối kỳ?
- Nếu mỗi ngày có cùng một đơn, đơn đó có được tính nhiều lần theo **business_key × snapshot_date** không?
- Nguồn có bao gồm event đang chờ ingest, soft-delete hay dữ liệu test không?
- Tỷ lệ theo **key**, theo **hàng** hay theo **snapshot**?
- Có hard gate cho thanh toán/định tuyến/quyền truy cập không?
- Owner nào xử lý dữ liệu trùng và tái công bố bản sửa?

Đừng trộn nhiều snapshot vào một bảng rồi áp `UNIQUE(business_key)` nếu grain được thiết kế là **một bản ghi/khóa/snapshot**.

### 13.2. Guardrail và cảnh báo

Với dữ liệu trọng yếu, ngoài SLO toàn cục nên có:

- `duplicate_key_groups > 0` tại bộ dữ liệu settlement có quy tắc zero-tolerance.
- Tăng đột biến `extra_rows` ở một nguồn, tenant, batch hoặc partition.
- Tăng `missing_business_key_rows` sau cập nhật mapper.
- Nhiều `ON CONFLICT` nhưng payload mâu thuẫn.
- Hai phiên bản current hoặc lịch sử SCD2 overlap.
- Số ID nguồn kỳ vọng không có ở đích (completeness).
- Độ trễ backfill/khắc phục duplicate vượt thời gian nghiệp vụ cho phép.

Một tỷ lệ lỗi nhỏ có thể cần chặn ngay nếu liên quan **lệnh chi trả, khóa tài khoản hoặc quyền truy cập nhạy cảm**. Error budget không có nghĩa được quyền bỏ qua mọi loại duplicate.

## 14. Pipeline: phát hiện, phân loại, sửa và đo lại

~~~mermaid
flowchart LR
    A["Nguồn / manifest / stream"] --> B["Xác định grain và business key"]
    B --> C["Profile khóa thiếu và chuẩn hóa theo contract"]
    C --> D["Đếm theo business key ở snapshot"]
    D --> E{"Có lỗi?"}
    E -->|Không| F["Kiểm tra DQ còn lại, công bố"]
    E -->|Có| G["Lưu ID và reason code"]
    G --> H["Phân loại retry, version, mapping, join fan-out"]
    H --> I["Cách ly / idempotent merge / sửa nguồn"]
    I --> J["Đối soát nguồn và đo lại"]
    J --> D
~~~

### 14.1. Điều tra theo thứ tự

1. **Xác minh grain và namespace:** bản ghi current, event log, attempt, snapshot hay lịch sử?
2. **Cố định phép đo:** snapshot, cutoff, trạng thái, partition và version quy tắc.
3. **Phân loại khóa:** NULL, blank, placeholder, thay đổi case, số 0 đầu, ID bị cấp lại.
4. **Tách lỗi nguồn với lỗi xử lý:** kiểm tra source manifest, retry, dead-letter, ingest, backfill và join.
5. **Lấy đầy đủ nhóm bị trùng:** tất cả `row_sk`, payload, sequence/version nghiệp vụ và nguồn tham chiếu.
6. **Chọn cách xử lý đúng:** xác minh bản nào authoritative, sửa mapping, dùng idempotent upsert hoặc cách ly khi còn mâu thuẫn.
7. **Đánh giá tác động:** tổng tiền, số đơn, KPI, độ đầy đủ, nhất quán và kịp thời có thay đổi không?
8. **Đo lại và lưu lịch sử:** ghi phiên bản kết quả trước/sau, affected IDs, owner, thời điểm và trạng thái xử lý.

### 14.2. Bảng phân loại tình huống

| Tình huống | Khả năng | Hành động |
|---|---|---|
| Cùng business key, row_sk khác, một bản replay | Duplicate do ingest | Thiết lập idempotency và đối soát nội dung |
| Cùng order_number nhưng source/tenant khác | Có thể hợp lệ | Kiểm tra namespace, không gộp tùy tiện |
| Cùng order_number ở event log | Có thể hợp lệ | Kiểm tra duy nhất theo event_id |
| Cùng business key trong SCD2 nhiều phiên bản | Có thể hợp lệ | Kiểm tra current và khoảng hiệu lực |
| Cùng business key nhưng amount khác | Xung đột nội dung | Giữ sự kiện/quyết toán, xác minh nguồn chuẩn |
| ID từ `00042` bị ép thành `42` | Collision do chuẩn hóa | Khôi phục ID gốc và sửa chuyển đổi |
| Cùng payment bị nhân sau JOIN | Cardinality sai | Sửa join/grain, không DISTINCT amount |
| Duplicate tăng sau nạp bù | Retry/backfill thiếu idempotency | Kiểm tra khóa và nhật ký nạp |
| Duplicate giảm khi lọc lỗi | Có thể che mất dữ liệu | Đo completeness nguồn–đích cùng lúc |

### 14.3. Mẫu kết quả kiểm tra có truy vết

~~~text
rule_id: DQ-ORDER-CURRENT-UNIQUE-01
rule_version: 1
dataset: orders_current
snapshot_id: snap-20261210-0200
tenant_id: T1
source_system: WEB
order_number: O-100
technical_row_ids: [1001, 1002]
expected_rows_per_business_key: 1
observed_rows: 2
result: FAIL
reason_code: DUPLICATE_BUSINESS_KEY
owner: Order Data Owner
disposition: INVESTIGATE_AND_QUARANTINE
~~~

Dữ liệu nhạy cảm nên được tham chiếu bằng khóa và phân quyền phù hợp, không đưa trực tiếp thông tin khách hàng hoặc chứng từ vào log chung.

## 15. Bài tập thực hành có lời giải

### Bài tập A — Đếm đúng số khóa

Dùng bảng bảy hàng ở mục 5.

**Câu hỏi:**

1. Có bao nhiêu `row_sk` phân biệt?
2. Có bao nhiêu hàng thiếu business key?
3. Bao nhiêu business key hoàn chỉnh, phân biệt?
4. Nhóm trùng nào có bao nhiêu hàng? Bao nhiêu hàng dư?
5. Tính key completeness, singleton key ratio và extra row rate.
6. Vì sao `COUNT(DISTINCT order_number)` không phản ánh đúng số đơn khác nhau?

**Đáp án:**

1. **7** technical key.
2. **2** hàng, vì `order_number` là NULL hoặc chuỗi khoảng trắng.
3. **4** khóa ghép phân biệt trong **5** hàng có khóa đầy đủ.
4. `(T1,WEB,O-100)` chứa 2 hàng, **1** hàng dư.
5. `5/7 ≈ 71,43%`; `3/4 = 75%`; `1/5 = 20%`.
6. Vì cùng order_number có thể thuộc **tenant/source khác nhau**; muốn đếm đơn phải dùng đúng business key và scope.

### Bài tập B — Chọn constraint đúng hợp đồng

Nguồn quy định `order_number` duy nhất trong từng **tenant + channel** và **không cấp lại giữa các ngày**. Bảng lưu một hàng/đơn hiện hành, có `order_sk` do database tạo.

**Câu hỏi:** PK nào hợp lý, UNIQUE nào cần thêm? Có nên đưa `business_date` vào unique không?

**Đáp án:** Dùng `order_sk` làm PK kỹ thuật; unique nghiệp vụ là `(tenant_id, channel, order_number)`. Không thêm `business_date` vì nguồn đã cam kết mã không cấp lại qua ngày; thêm ngày sẽ cho phép một đơn lặp ở hai ngày mà không bị phát hiện.

### Bài tập C — Event và retry

~~~text
event_id   order_number   event_type
EV-01      O-100          CREATED
EV-02      O-100          PAID
EV-02      O-100          PAID        <- retry
EV-03      O-100          SHIPPED
~~~

**Câu hỏi:**

1. Tại grain logical event, hàng nào trùng?
2. Nếu bảng dùng grain delivery attempt, cả bốn hàng có thể hợp lệ không?
3. Có nên `UNIQUE(order_number)` cho event log không?
4. Làm sao ngăn tiền từ PAID bị cộng hai lần?

**Đáp án:** EVT-02 là duplicate logical event. Trong transport log, các lần giao có thể hợp lệ nếu có **attempt_id riêng**. `order_number` không unique cho event log vì đơn có nhiều event. Cần idempotency key/event identity ổn định, xử lý transaction và kiểm soát payload nếu xung đột.

### Bài tập D — SCD2 với hai hàng current

| customer_sk | tenant | customer_id | valid_from | valid_to |
|---:|---|---|---|---|
| 301 | T1 | C-01 | 01/01/2026 | 01/06/2026 |
| 302 | T1 | C-01 | 01/06/2026 | NULL |
| 303 | T1 | C-01 | 15/05/2026 | NULL |

**Câu hỏi:** PK kỹ thuật có trùng không? Có bao nhiêu current row cho C-01? Có overlap nào? Tại sao `UNIQUE(customer_id)` trên toàn bộ bảng SCD2 không phù hợp?

**Đáp án:** Ba surrogate PK khác nhau nhưng **2 hàng current**, vi phạm quy tắc một current/customer. Hàng 303 chồng hiệu lực với 301 từ 15/05 tới trước 01/06 và với 302 từ 01/06 trở đi. `UNIQUE(customer_id)` trên toàn bảng sẽ cấm cả những phiên bản lịch sử hợp lệ; cần uniqueness có điều kiện và kiểm tra khoảng hiệu lực.

### Bài tập E — ID bị mất số 0 đầu

BILLING có hai khách được cấp mã `"00042"` và `"42"`, là **hai đối tượng khác nhau**. ETL ép cả hai thành integer 42.

**Câu hỏi:** ETL đã sửa lỗi trùng hay tạo lỗi mới? Có thể ảnh hưởng những chiều nào?

**Đáp án:** ETL đã **gộp nhầm hai danh tính**, tạo collision, không cải thiện chất lượng. Có thể gây mất đối tượng ở đích (completeness), sai ánh xạ (consistency/accuracy), đếm khách sai (uniqueness theo đối tượng) và sai KPI. Cần giữ ID dạng chuỗi, khôi phục dữ liệu nguồn, sửa mapping có version, đối soát và nạp lại.

## 16. Checklist trước khi đưa quy tắc vào production

- [ ] Đã xác nhận **grain và loại dataset**: current/event/attempt/SCD2/snapshot.
- [ ] Đã phân biệt **technical PK, business key, natural/candidate key và canonical ID**.
- [ ] Business key có scope **tenant, source, thời gian/trạng thái** theo hợp đồng nguồn.
- [ ] Có quy tắc **NOT NULL/blank/placeholder**, báo riêng key completeness và uniqueness.
- [ ] Không tự xóa số 0 đầu, đổi case, ép string sang integer hoặc nối khóa không escape.
- [ ] Có truy vấn phát hiện **duplicate key groups, extra rows, rows in singleton groups**.
- [ ] Mẫu số metric nêu rõ **key, hàng, snapshot hoặc đơn vị nguồn kỳ vọng**.
- [ ] PK kỹ thuật và unique constraint nghiệp vụ **bổ sung nhau**, không thay thế nhau.
- [ ] Với bảng lịch sử, kiểm tra **current và overlap**; không cấm phiên bản hợp lệ.
- [ ] Với event, phân biệt **logical event, delivery attempt và replay**.
- [ ] Khi upsert, xử lý **race và conflicting payload**, không tự bỏ qua mọi conflict.
- [ ] Không dùng `DISTINCT` hoặc `ROW_NUMBER` tùy tiện để sửa lỗi.
- [ ] Kiểm tra `JOIN` fan-out trước khi đếm đơn hoặc tổng hợp tiền.
- [ ] Có guardrail theo **nguồn, tenant, kỳ, CDE quan trọng**, kể cả khi SLO tổng đang đạt.
- [ ] Lưu **snapshot, rule version, affected keys, nguyên nhân và bằng chứng sửa**.
- [ ] Theo dõi đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán và kịp thời**.

## Ghi nhớ

- **Khóa kỹ thuật phân biệt các hàng hoặc phiên bản; khóa nghiệp vụ phân biệt các đối tượng hoặc sự kiện logic theo phạm vi đã cam kết.** PK surrogate khác nhau không chứng minh business key duy nhất.
- **Uniqueness phụ thuộc grain**: cùng một đơn có nhiều event hợp lệ, nhưng chỉ nên có một hàng current nếu hợp đồng quy định vậy.
- Business key có thể là **khóa ghép**, và phải bảo toàn tenant/source, chuỗi gốc, số 0 đầu, quy tắc thời gian và trạng thái.
- **SCD2 cho phép nhiều phiên bản của một đối tượng**; cần kiểm tra một current row khi bắt buộc và không chồng khoảng hiệu lực.
- PostgreSQL, Java 17 và unique constraint giúp đo/ngăn trùng, nhưng để dữ liệu đáng tin còn cần **nguồn chuẩn, idempotency, kiểm tra ảnh hưởng, xử lý ngoại lệ và giám sát các chiều chất lượng khác**.
