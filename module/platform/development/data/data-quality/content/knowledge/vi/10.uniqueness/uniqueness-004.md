# Kiểm tra tính duy nhất theo khóa ghép và phân vùng

Một pipeline xử lý đơn hàng có thể nhận hai dòng mang cùng mã đơn `O-105` mà **không hề có lỗi**: hai dòng có thể thuộc hai người bán khác nhau, hai nguồn phát hành mã độc lập, hai dòng hàng khác nhau hoặc hai snapshot theo ngày. Ngược lại, nếu **cùng một dòng đơn hàng** bị ghi hai lần trong **cùng phạm vi đáng lẽ chỉ có một dòng**, tổng số lượng và doanh thu có thể bị nhân đôi dù từng giá trị đều hợp lệ.

Trong chương **Tính duy nhất** của mô-đun **DATA_QUALITY**, bài học này trình bày cách định nghĩa và kiểm tra tính duy nhất **theo khóa ghép (composite key) và theo phân vùng**. Người học thực hành data profiling, thiết kế quy tắc/metric, SQL PostgreSQL, Java, giám sát pipeline, phát hiện bất thường và xử lý bản ghi lỗi. Tính duy nhất là một trong sáu chiều chất lượng bên cạnh **đầy đủ, hợp lệ, chính xác, nhất quán và kịp thời**; không thể đánh giá nó chỉ bằng việc xem có trùng một cột hay không.

> **Nguyên tắc:** Chỉ có thể gọi hai bản ghi là “trùng” sau khi xác định **đơn vị quan sát, khóa nghiệp vụ, phạm vi thời gian, phân vùng và chính sách phiên bản**. `DISTINCT` hoặc một ràng buộc `UNIQUE` không thay thế được định nghĩa nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt khóa vật lý, khóa nghiệp vụ, khóa ghép, khóa sự kiện và khóa dùng cho idempotency.
2. Xác định lúc nào uniqueness cần áp dụng **trong một snapshot/phân vùng**, lúc nào phải kiểm tra **xuyên phân vùng hoặc toàn lịch sử**.
3. Xử lý đúng `NULL`, chuỗi trống, chuẩn hóa chữ hoa/thường và thay đổi schema khi xây dựng khóa.
4. Viết SQL phát hiện nhóm khóa trùng, số **dòng dư** và số **dòng bị ảnh hưởng** mà không đếm nhầm.
5. Hiểu giới hạn của unique constraint trong bảng PostgreSQL partitioned và thiết kế kiểm tra global uniqueness bổ sung.
6. Kết hợp kiểm tra uniqueness với đối soát bảo toàn bản ghi, phát hiện retry/CDC và chính sách giải quyết xung đột.
7. Dùng Java 17+ để đánh giá khóa ghép, lưu bằng chứng và triển khai `PASS/WARN/BLOCK` theo tác vụ.

## 2. Định nghĩa “một bản ghi duy nhất” bắt đầu từ mức hạt

**Mức hạt (grain)** là điều mà **một dòng** đại diện. Ví dụ:

| Dataset | Một dòng đại diện cho | Phạm vi và khóa ứng viên |
|---|---|---|
| `order_line_snapshot` | Một dòng hàng của đơn trong **snapshot theo ngày** | `(snapshot_date, tenant_id, source_system, order_id, line_no)` |
| `order_events` | Một **sự kiện phát sinh bất biến** từ nguồn | `(tenant_id, source_system, event_id)` trên **toàn bộ lịch sử** |
| `customer_current` | Trạng thái hiện tại của một khách trong tenant | `(tenant_id, customer_id)` |
| `customer_history` (SCD Type 2) | Một phiên bản hiệu lực của khách | `(tenant_id, customer_id, valid_from)`; còn cần kiểm tra khoảng hiệu lực không chồng lấn |
| `payment_entries` | Một bút toán thanh toán, có thể nhiều bút toán cho một đơn | `(provider_id, ledger_entry_id)`, **không** chỉ theo `order_id` |

Vì vậy, hai sự kiện thanh toán cùng `order_id` chưa chắc là trùng; có thể một đơn có nhiều lần thanh toán hoặc hoàn tiền. Nhưng hai dòng hàng cùng `tenant_id`, `source_system`, `order_id`, `line_no`, `snapshot_date` trong mô hình snapshot một-dòng-mỗi-hàng là bất thường.

### 2.1. Năm loại khóa cần phân biệt

- **Khóa kỹ thuật (`source_row_id`):** định danh dòng nạp; giúp truy vết. Hai lần nhận lại cùng thực thể có thể được cấp hai `source_row_id` khác nhau.
- **Khóa nghiệp vụ (`order_id`, `line_no`):** định danh thực thể nghiệp vụ theo hợp đồng.
- **Khóa ghép:** tổ hợp nhiều trường mới đủ phân biệt, ví dụ `(tenant_id, source_system, order_id, line_no)`.
- **Khóa sự kiện (`event_id`):** định danh một hành động hoặc thông báo nguồn; một đơn có nhiều sự kiện khác nhau.
- **Idempotency key:** định danh một tác vụ/đơn vị đầu vào để một lần retry không tạo kết quả mới. Có thể giống khóa sự kiện, nhưng cần định nghĩa cụ thể theo hợp đồng.

**Đừng thay thế khóa nghiệp vụ bằng khóa kỹ thuật mới sinh ở mỗi lần nạp.** Nếu mỗi dòng trùng được tự động gán `row_id` khác nhau thì ràng buộc unique trên `row_id` luôn đạt, trong khi doanh thu vẫn bị nhân đôi.

## 3. Phạm vi duy nhất: cùng ngày, cùng nguồn hay toàn lịch sử?

Một quy tắc nên ghi công khai:

```text
unique_key = (snapshot_date, tenant_id,
              source_system, order_id, line_no)

valid_scope = mỗi snapshot_date đã hoàn tất
dedup_scope = chỉ các dòng cùng một snapshot và cùng định nghĩa khóa
```

Điều này có nghĩa:

- Cùng `order_id` ở **hai tenant** không tự động là trùng.
- Cùng `order_id` thuộc **hai nguồn độc lập** không tự động là trùng, nếu namespace của mã đơn theo nguồn.
- Cùng `order_id` có `line_no=1` và `line_no=2` trong một ngày là **hai dòng hàng hợp lệ**.
- Cùng khóa dòng hàng ở **ngày hôm qua và hôm nay** có thể hợp lệ vì đây là **hai snapshot** khác nhau.
- Cùng khóa đầy đủ xuất hiện **hai lần trong một snapshot** là lỗi theo hợp đồng của ví dụ.

Với `order_events`, câu chuyện khác: nếu `event_id` có nghĩa **một sự kiện nguồn duy nhất trọn vòng đời**, bản ghi xuất hiện ở phân vùng ngày thứ Hai rồi được nạp lại trong phân vùng thứ Ba vẫn là **sự kiện trùng toàn lịch sử**. Chỉ kiểm tra từng phân vùng sẽ bỏ sót.

### 3.1. Phân vùng vật lý không tự định nghĩa phạm vi nghiệp vụ

Phân vùng PostgreSQL theo `snapshot_date` là cách chia dữ liệu để lưu trữ, tối ưu truy vấn và quản trị vòng đời. Nó **không tự chứng minh** rằng uniqueness nghiệp vụ chỉ cần đúng trong một ngày. Phạm vi phải do hợp đồng dữ liệu quyết định.

Ngược lại, nếu hợp đồng quy định khóa chỉ duy nhất **trong từng ngày**, việc gộp mọi ngày rồi `GROUP BY order_id` có thể tạo hàng loạt cảnh báo giả. Đầu tiên hãy ghi rõ **mức hạt và phạm vi**; sau đó mới chọn thiết kế partition và SQL.

## 4. Khóa ghép và những trường hợp biên

### 4.1. `NULL` và giá trị trống

Với khóa gồm `(tenant_id, source_system, order_id, line_no)`:

- `NULL` ở **bất kỳ trường bắt buộc nào** phải được đo là **missing key**, không được coi tự động là khóa hợp lệ.
- `order_id = ''` hoặc chỉ chứa khoảng trắng có thể bị coi là thiếu sau `BTRIM` nếu hợp đồng cho phép chuẩn hóa.
- `line_no=0` hoặc âm phải bị từ chối nếu line number bắt đầu từ 1.
- Không dùng `COALESCE(order_id,'UNKNOWN')` để tạo khóa: nhiều đơn không rõ mã bị gộp thành một “thực thể” giả.

Trong PostgreSQL, ràng buộc `UNIQUE` thông thường **cho phép nhiều giá trị `NULL`** vì `NULL` được xem là phân biệt trong kiểm tra uniqueness mặc định. PostgreSQL 15+ hỗ trợ `UNIQUE NULLS NOT DISTINCT` khi cần coi `NULL` bằng nhau trong một ràng buộc. Tuy nhiên, với **khóa nghiệp vụ bắt buộc**, giải pháp đúng thường là **`NOT NULL` + kiểm tra giá trị trống/hợp lệ**; không dùng ngoại lệ `NULLS NOT DISTINCT` để hợp thức hóa dữ liệu thiếu.

### 4.2. Chuẩn hóa trước hay sau khi so khóa?

Hai mã `' O-100 '` và `'O-100'` có phải cùng đơn không? Hai mã `'ab12'` và `'AB12'` có phải cùng mã không? Câu trả lời phụ thuộc hợp đồng nguồn:

| Quy tắc | Phù hợp khi | Rủi ro nếu dùng không đúng |
|---|---|---|
| `BTRIM(order_id)` | Khoảng trắng hai đầu là nhiễu không có nghĩa | Có thể thay đổi mã mà nhà cung cấp thực sự phân biệt |
| `LOWER(order_id)` | ID được định nghĩa **không phân biệt hoa/thường** | Gộp hai thực thể nếu ID thực sự phân biệt hoa/thường |
| Chuẩn hóa Unicode theo quy ước | Nguồn có mã ký tự tương đương theo hợp đồng | Có thể làm mất khác biệt có ý nghĩa hoặc tạo false duplicate |
| Ghép chuỗi với dấu `|` | Chỉ để hiển thị/debug | Mơ hồ nếu giá trị trường chứa cùng dấu phân cách |

**Không dùng phép nối chuỗi thô** như `tenant_id || '|' || order_id` làm khóa đối soát chính nếu không có escape/encoding an toàn: hai tổ hợp khác nhau có thể tạo cùng chuỗi. Trong SQL, `GROUP BY` từng cột; trong Java, dùng **record/key object** với từng trường riêng.

### 4.3. Một dòng “trùng” có thể có nội dung xung đột

Hai dòng cùng khóa có thể:

1. **Trùng vật lý hoàn toàn** do retry.
2. Cùng khóa nhưng khác số tiền, trạng thái hoặc thời điểm cập nhật.
3. Là hai phiên bản hợp lệ của cùng thực thể trong luồng CDC, nhưng bị nạp sai vào bảng snapshot.
4. Là một dòng hợp lệ và một bản ghi sửa lỗi sau đó, cần chính sách chọn phiên bản.

Một query `SELECT DISTINCT *` chỉ loại bản sao giống mọi cột; nó **không giải quyết bản ghi cùng khóa nhưng sai khác nội dung**. Và `DISTINCT ON (business_key)` chọn một dòng tùy ý nếu không có quy tắc thứ tự đáng tin, có thể che lỗi tài chính.

## 5. Dữ liệu bài thực hành: snapshot dòng hàng

Giả sử PostgreSQL có bảng:

```sql
-- Cấu trúc minh họa, chưa áp constraint vì cần profiling dữ liệu thô.
CREATE TABLE order_line_snapshot (
    snapshot_date DATE,
    source_row_id TEXT,
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    line_no INTEGER,
    amount_vnd NUMERIC(18,2),
    source_updated_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
);
```

**Hợp đồng dữ liệu cho bài:**

1. Một dòng là một dòng hàng trong snapshot ngày theo múi giờ nghiệp vụ đã được xác nhận.
2. `snapshot_date` là **ngày snapshot**, khác với thời điểm nhận `ingested_at`. Một dòng nạp lại vào ngày hôm sau vẫn thuộc **snapshot gốc**, không được đổi `snapshot_date` theo ngày chạy lại.
3. `tenant_id`, `source_system`, `order_id` bắt buộc khác rỗng; `line_no > 0`; `source_row_id` định danh duy nhất **dòng đầu vào** trong mỗi snapshot và được lưu để truy vết.
4. Khóa nghiệp vụ phải duy nhất theo `(snapshot_date, tenant_id, source_system, order_id, line_no)`. Trong ví dụ, `order_id` **phân biệt hoa/thường** nhưng cho phép bỏ khoảng trắng hai đầu; quy ước khác phải có phiên bản rule riêng.
5. Snapshot phải đã hoàn tất trước khi đánh giá chính thức. Các batch `BACKFILL` phải được so với snapshot gốc, không gộp như một ngày mới.
6. Nếu bản ghi trùng nhau nhưng khác `amount_vnd`, không tự lấy dòng mới nhất theo `ingested_at`; phải kiểm tra nguồn có thẩm quyền hoặc chính sách phiên bản đã duyệt.

Ví dụ nhận dạng:

| `snapshot_date` | `tenant_id` | `source_system` | `order_id` | `line_no` | Kết luận |
|---|---|---|---|---:|---|
| 2026-12-10 | T1 | WEB | O-100 | 1 | Dòng hợp lệ lần đầu |
| 2026-12-10 | T1 | WEB | O-100 | 2 | **Không trùng**: dòng hàng khác |
| 2026-12-10 | T1 | WEB | O-100 | 1 | **Trùng** dòng đầu tiên |
| 2026-12-10 | T2 | WEB | O-100 | 1 | **Không trùng**: tenant khác |
| 2026-12-10 | T1 | PARTNER | O-100 | 1 | **Không trùng** nếu ID có namespace riêng theo nguồn |
| 2026-12-11 | T1 | WEB | O-100 | 1 | **Không trùng** trong mô hình snapshot theo ngày |
| 2026-12-10 | T1 | WEB | `NULL` | 1 | **Thiếu khóa**, không dùng để kết luận uniqueness đạt |
| 2026-12-10 | T1 | WEB | O-100 | 0 | **`line_no` không hợp lệ**, cần xử lý riêng |

Các ví dụ sử dụng cùng mã `O-100` nhưng khác **mức hạt hoặc phạm vi**. Nếu tính chỉ số chỉ theo `order_id`, nhiều dòng hợp lệ sẽ bị gắn sai là duplicate.

## 6. PostgreSQL: kiểm tra khóa trước khi đo trùng

### 6.1. Profiling trường khóa bắt buộc

Trước khi đếm duplicate, cần biết có bao nhiêu dòng **không đủ điều kiện tạo khóa**:

```sql
-- $1: ngày bắt đầu (gồm), $2: ngày kết thúc (không gồm)
WITH scoped AS (
    SELECT
        snapshot_date,
        source_row_id,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(order_id), '') AS order_key,
        line_no
    FROM order_line_snapshot
    WHERE snapshot_date >= $1::date
      AND snapshot_date <  $2::date
)
SELECT
    snapshot_date,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE source_row_id IS NULL
           OR BTRIM(source_row_id) = ''
    ) AS missing_source_row_ids,
    COUNT(*) FILTER (
        WHERE tenant_key IS NULL
           OR source_key IS NULL
           OR order_key IS NULL
           OR line_no IS NULL
           OR line_no <= 0
    ) AS invalid_business_key_rows,
    COUNT(*) FILTER (
        WHERE tenant_key IS NULL
    ) AS missing_tenant_ids,
    COUNT(*) FILTER (
        WHERE source_key IS NULL
    ) AS missing_source_systems,
    COUNT(*) FILTER (
        WHERE order_key IS NULL
    ) AS missing_order_ids,
    COUNT(*) FILTER (
        WHERE line_no IS NULL OR line_no <= 0
    ) AS invalid_line_numbers
FROM scoped
GROUP BY snapshot_date
ORDER BY snapshot_date;
```

**Lưu ý:**

- Query dùng `WHERE snapshot_date >= ...` nên **không nhìn thấy dòng có `snapshot_date IS NULL`**. Phải có kiểm tra completeness/định tuyến riêng cho trường phân vùng trên vùng raw nhận dữ liệu.
- Nếu cột khóa trống, dòng vẫn được đếm là **invalid key** dù nhóm `GROUP BY` theo các trường `NULL` về sau có thể gộp nhiều dòng thiếu thành một nhóm.
- Vì `snapshot_date` xác định phân vùng, một ngày **không có dòng nào** sẽ không xuất hiện ở kết quả `GROUP BY`; so với lịch snapshot/manifest để phát hiện thiếu nguyên một phân vùng.

### 6.2. Đếm nhóm khóa trùng và số dòng dư

Chỉ đếm trùng trên tập **khóa hợp lệ**, cùng ngày và cùng định nghĩa chuẩn hóa:

```sql
WITH eligible AS (
    SELECT
        snapshot_date,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(order_id), '') AS order_key,
        line_no
    FROM order_line_snapshot
    WHERE snapshot_date >= $1::date
      AND snapshot_date <  $2::date
),
key_groups AS (
    SELECT
        snapshot_date, tenant_key, source_key, order_key, line_no,
        COUNT(*) AS occurrences
    FROM eligible
    WHERE tenant_key IS NOT NULL
      AND source_key IS NOT NULL
      AND order_key IS NOT NULL
      AND line_no > 0
    GROUP BY
        snapshot_date, tenant_key, source_key, order_key, line_no
)
SELECT
    snapshot_date,
    COUNT(*) AS distinct_business_keys,
    COUNT(*) FILTER (WHERE occurrences > 1)
        AS duplicated_key_groups,
    COALESCE(
        SUM(occurrences - 1) FILTER (WHERE occurrences > 1), 0
    ) AS duplicate_excess_rows,
    COALESCE(
        SUM(occurrences) FILTER (WHERE occurrences > 1), 0
    ) AS rows_in_duplicated_groups,
    SUM(occurrences) AS eligible_rows
FROM key_groups
GROUP BY snapshot_date
ORDER BY snapshot_date;
```

Ba số đếm **không tương đương**:

- **`duplicated_key_groups`:** có bao nhiêu tổ hợp khóa xuất hiện nhiều hơn một lần.
- **`duplicate_excess_rows`:** với mỗi khóa có `n` dòng, phần dư là `n-1`; đây là lượng dòng vật lý vượt quá một dòng cho mỗi khóa.
- **`rows_in_duplicated_groups`:** tất cả dòng thuộc những nhóm có trùng (kể cả dòng gốc). Nó thường lớn hơn số dòng dư.

Ví dụ một khóa có **4 dòng**, hai khóa khác mỗi khóa có **2 dòng**:

```text
Nhóm khóa bị trùng:        3
Số dòng thuộc nhóm trùng:  4 + 2 + 2 = 8
Số dòng dư:                (4-1) + (2-1) + (2-1) = 5
```

Không gọi **8** là “dòng dư” và không gọi **5** là “số nhóm khóa trùng”. Tất cả chỉ số phải định nghĩa rõ tử số, mẫu số, mức hạt và nhóm.

### 6.3. Truy ra khóa và bằng chứng cụ thể

```sql
WITH normalized AS (
    SELECT
        snapshot_date,
        source_row_id,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(order_id), '') AS order_key,
        line_no,
        amount_vnd,
        source_updated_at,
        ingested_at
    FROM order_line_snapshot
    WHERE snapshot_date = $1::date
),
flagged AS (
    SELECT
        *,
        COUNT(*) OVER (
            PARTITION BY
                snapshot_date, tenant_key, source_key, order_key, line_no
        ) AS occurrences
    FROM normalized
    WHERE tenant_key IS NOT NULL
      AND source_key IS NOT NULL
      AND order_key IS NOT NULL
      AND line_no > 0
)
SELECT
    snapshot_date, tenant_key, source_key, order_key, line_no,
    source_row_id, amount_vnd, source_updated_at, ingested_at,
    occurrences
FROM flagged
WHERE occurrences > 1
ORDER BY
    tenant_key, source_key, order_key, line_no,
    source_updated_at NULLS LAST,
    ingested_at NULLS LAST,
    source_row_id;
```

Kết quả cần đưa vào vùng **điều tra/quarantine có phân quyền**; không đưa khóa giao dịch nhạy cảm vào nhãn metric cardinality cao. So `amount_vnd`, `source_updated_at`, log retry và ID sự kiện để phân biệt **bản sao giống nhau** với **xung đột nội dung**.

Khi query trên dữ liệu rất lớn, hãy lọc theo phân vùng và nguồn cần điều tra, tận dụng index phù hợp. `COUNT(*) OVER` có thể tốn bộ nhớ; có thể dùng `GROUP BY` tạo danh sách khóa trùng rồi JOIN lại nếu phù hợp với kế hoạch thực thi.

### 6.4. Đếm theo nguồn nhưng không làm thay đổi khóa

Nếu muốn biết nguồn nào gây nhiều dòng dư, giữ đủ khóa nghiệp vụ **bên trong nhóm**, rồi mới tổng hợp theo nguồn:

```sql
WITH groups AS (
    SELECT
        snapshot_date,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(order_id), '') AS order_key,
        line_no,
        COUNT(*) AS occurrences
    FROM order_line_snapshot
    WHERE snapshot_date = $1::date
    GROUP BY
        snapshot_date,
        NULLIF(BTRIM(tenant_id), ''),
        NULLIF(BTRIM(source_system), ''),
        NULLIF(BTRIM(order_id), ''),
        line_no
)
SELECT
    source_key,
    COALESCE(SUM(occurrences - 1), 0)
        AS duplicate_excess_rows,
    COUNT(*) FILTER (WHERE occurrences > 1)
        AS duplicated_key_groups
FROM groups
WHERE tenant_key IS NOT NULL
  AND source_key IS NOT NULL
  AND order_key IS NOT NULL
  AND line_no > 0
GROUP BY source_key
ORDER BY duplicate_excess_rows DESC;
```

Nếu ở đây bỏ `tenant_key`, `order_key` hoặc `line_no` khỏi `GROUP BY` bên trong, phép đo sẽ trở thành **quy tắc khác** và có thể gắn nhầm các dòng hợp lệ. Muốn tách thêm `region`, `app_version`, thời gian nạp hay tenant, cần xác định rõ những thuộc tính đó là **nhóm phân tích** hay **thành phần định danh thực thể**.

## 7. Uniqueness theo phân vùng và uniqueness xuyên phân vùng

### 7.1. Snapshot theo ngày: khóa có ngày là hợp lệ

Với `order_line_snapshot`, việc cùng khóa dòng hàng xuất hiện trong hai ngày khác nhau là **hợp lệ theo hợp đồng đã nêu**. Query đếm trùng phải bao gồm `snapshot_date`.

Một lỗi phổ biến:

```sql
-- SAI với mô hình snapshot theo ngày:
SELECT order_id, COUNT(*)
FROM order_line_snapshot
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Query này trộn tenant, nguồn, dòng hàng và nhiều ngày. Nó không đo uniqueness theo mức hạt của bảng. Query đúng phải dùng đủ khóa ghép, hoặc tạo cờ trùng theo `PARTITION BY` đủ thành phần.

### 7.2. Event stream: sự kiện trùng giữa các ngày vẫn là trùng

Bây giờ xét bảng khác:

```text
order_events(
    event_date DATE,
    tenant_id TEXT,
    source_system TEXT,
    event_id TEXT,
    order_id TEXT,
    event_type TEXT,
    payload_hash TEXT,
    ingested_at TIMESTAMPTZ
)
```

Giả sử nguồn cam kết `(tenant_id, source_system, event_id)` là **mã sự kiện duy nhất trên toàn bộ lịch sử**, không phụ thuộc `event_date`. Nếu cùng một sự kiện rơi vào phân vùng 10/12 và 11/12 do retry hoặc phân vùng sai, **mỗi phân vùng có thể riêng lẻ đạt uniqueness** nhưng toàn lịch sử vẫn lỗi.

```sql
-- Dùng toàn bộ phạm vi lịch sử phải kiểm tra theo hợp đồng.
-- Đảm bảo các cột khóa bắt buộc đã được kiểm tra NOT NULL/rỗng.
SELECT
    tenant_id,
    source_system,
    event_id,
    COUNT(*) AS occurrences,
    COUNT(DISTINCT event_date) AS distinct_event_dates,
    MIN(event_date) AS first_partition,
    MAX(event_date) AS last_partition
FROM order_events
WHERE tenant_id IS NOT NULL
  AND source_system IS NOT NULL
  AND event_id IS NOT NULL
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC;
```

**Chỉ quét 7 ngày gần nhất không chứng minh uniqueness toàn lịch sử.** Một sự kiện trùng bản cũ từ 6 tháng trước sẽ bị bỏ sót. Để đảm bảo trên tập lớn, có thể duy trì **registry khóa sự kiện**, index toàn cục bằng kiến trúc thích hợp hoặc một phép kiểm tra đối soát history được lập lịch và có chính sách retention rõ ràng.

Nếu `event_date` được suy ra từ `event_at` theo ngày nghiệp vụ, cần kiểm tra sự kiện có bị định tuyến sai phân vùng:

```sql
-- Nếu hợp đồng quy định ngày theo Việt Nam:
SELECT
    event_id, event_date, event_at,
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS expected_event_date
FROM order_events
WHERE event_at IS NOT NULL
  AND event_date IS DISTINCT FROM
      (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE;
```

Query trên giả định `order_events` thực tế có `event_at TIMESTAMPTZ`, dù nó không nằm trong sơ đồ rút gọn phía trên. Nếu phân vùng theo **ngày nhận** chứ không phải ngày sự kiện, không áp quy tắc này. Đừng tự sửa ngày phân vùng trước khi xác nhận hợp đồng timezone và chính sách backfill.

### 7.3. Giới hạn UNIQUE constraint trong PostgreSQL partitioned tables

PostgreSQL hỗ trợ ràng buộc `UNIQUE`/`PRIMARY KEY` trên bảng partitioned theo điều kiện: **các cột phân vùng phải có mặt trong ràng buộc** (và thiết kế partition key phải phù hợp các hạn chế của PostgreSQL). Với phân vùng RANGE theo `event_date`, ta có thể khai báo:

```sql
-- Minh họa một bảng mới, không chạy trên bảng đang có dữ liệu.
CREATE TABLE order_events_partitioned (
    event_date DATE NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT
) PARTITION BY RANGE (event_date);

ALTER TABLE order_events_partitioned
ADD CONSTRAINT uq_event_per_date
UNIQUE (event_date, tenant_id, source_system, event_id);
```

Ràng buộc này bảo đảm **một khóa đầy đủ không lặp trong cùng ngày** (khi các phân vùng được cấu hình đúng), nhưng **không chặn** cùng `(tenant_id,source_system,event_id)` ở **hai ngày khác nhau**. Nó không thể thay thế yêu cầu uniqueness toàn lịch sử của `event_id`.

Để cưỡng chế uniqueness toàn lịch sử, các cách thiết kế cần cân nhắc:

- **Registry tập trung:** bảng `event_id_registry` có `PRIMARY KEY(tenant_id,source_system,event_id)`, được ghi **trong giao dịch** với quyết định nhận/phát hành. Phải xử lý retry, rollback và xung đột nội dung.
- **Partition theo khóa phù hợp:** trong một số mô hình hash partition theo khóa, phân vùng có thể đồng vị trí theo mã cần unique, nhưng vẫn phải thiết kế đúng khóa/constraint; không suy ra mọi schema partition đều hỗ trợ global uniqueness.
- **Kiểm tra tập trung khi nạp + kiểm toán lịch sử:** phù hợp các hệ thống lakehouse khi không có unique index toàn cục; cần mô tả rõ độ trễ phát hiện và cách xử lý sai lệch.

Ví dụ registry đơn giản:

```sql
CREATE TABLE event_id_registry (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);
```

Nếu dùng `INSERT ... ON CONFLICT DO NOTHING`, trạng thái không được chèn có thể là **retry cùng payload** hoặc **xung đột cùng ID nhưng nội dung khác**. Phải truy lại `payload_hash` và chính sách nguồn để phân biệt; không xem tất cả conflict là một trường hợp “đã xử lý xong”. Việc ghi registry và ghi dữ liệu chính cần xử lý transaction và idempotency đúng, không để registry ghi thành công còn dữ liệu chính thất bại rồi không thể chạy lại.

## 8. CDC, cập nhật và retry: đừng gắn nhầm bản ghi hợp lệ

Trong luồng **Change Data Capture (CDC)**, một đơn hàng có thể có các phiên bản:

| `order_id` | `operation` | `source_version` | `event_id` |
|---|---|---:|---|
| O-200 | INSERT | 1 | E-1 |
| O-200 | UPDATE | 2 | E-2 |
| O-200 | UPDATE | 3 | E-3 |

Ba dòng này **không phải ba bản ghi sự kiện trùng**, vì mỗi `event_id` khác nhau. Trong event log, chúng là ba sự kiện hợp lệ nếu `event_id` unique. Trong bảng `customer_current`/`order_current`, thường chỉ có **một dòng cho mỗi khóa thực thể**; pipeline phải chọn phiên bản cuối theo chính sách đáng tin rồi nạp idempotent.

**Sai lầm thường gặp:** `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ingested_at DESC) = 1` và coi đó là “làm sạch duplicates”. `ingested_at` chỉ là lúc nhận, có thể không phản ánh thứ tự cập nhật từ nguồn: một retry muộn của phiên bản cũ có thể ghi đè phiên bản mới.

Nếu có `source_version` tăng đơn điệu và đáng tin:

```sql
WITH versions AS (
    SELECT
        tenant_id, source_system, order_id, event_id,
        source_version, source_updated_at, ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, source_system, order_id
            ORDER BY source_version DESC, event_id DESC
        ) AS rn
    FROM order_cdc_events
    WHERE batch_id = $1
)
SELECT *
FROM versions
WHERE rn = 1;
```

Đây **chỉ là minh họa** cách chọn phiên bản: cần bảo đảm `source_version` đầy đủ, đơn điệu và không có xung đột; `event_id` chỉ được dùng làm thứ tự phụ khi nguồn bảo đảm nó ổn định và có nghĩa phù hợp. Nếu hai sự kiện cùng `source_version` nhưng nội dung khác nhau, phải báo **CONFLICTING_VERSION**, không dùng thứ tự chữ của `event_id` để che sự cố.

**Dedup khác conflict resolution**:

- *Dedup*: loại các lần nhận lặp lại của **cùng một đơn vị đầu vào** khi đã xác minh chúng tương đương.
- *Conflict resolution*: quyết định bản ghi nào có thẩm quyền khi **cùng khóa nhưng giá trị khác**.
- *Compaction*: tạo bảng trạng thái mới nhất từ chuỗi sự kiện hợp lệ.

Ba quá trình cần quy tắc, bằng chứng và phiên bản riêng; không thể gộp bằng một `DISTINCT`.

## 9. Đối soát source → accepted → fact

Một hệ thống có thể xử lý duplicate đúng ở đầu vào nhưng vẫn **nhân bản khi JOIN** sau staging. Vì vậy cần đo ở từng ranh giới:

```text
Source events
  │
  ├─► kiểm tra khóa bắt buộc và hợp lệ
  │
  ├─► nhóm trùng / xung đột ──► quarantine + reason_codes
  │
  └─► accepted rows
            │
            ├─► JOIN/transform
            ▼
         fact rows ─────────────► consumer/report
            │                         │
            └─► đối soát tập khóa, số tiền, tổng dòng, SLA
```

Với mô hình snapshot, nếu **mỗi dòng accepted phải có đúng một dòng fact**, có ba bất biến:

1. Mỗi khóa nguồn hợp lệ được phân loại **đúng một lần** vào accepted hoặc quarantine.
2. Mỗi khóa accepted được đưa tới fact **đúng một lần** theo mức hạt fact đã công bố.
3. Không có khóa ngoài tập accepted được tạo thêm ở fact (trừ trường hợp có **quy tắc sinh dữ liệu được duyệt riêng**).

Ví dụ kiểm tra số lần xuất hiện của khóa accepted tại fact:

```sql
WITH accepted_keys AS (
    SELECT
        snapshot_date, tenant_id, source_system, order_id, line_no,
        COUNT(*) AS accepted_n
    FROM accepted_order_lines
    WHERE snapshot_date = $1::date
    GROUP BY
        snapshot_date, tenant_id, source_system, order_id, line_no
),
fact_keys AS (
    SELECT
        snapshot_date, tenant_id, source_system, order_id, line_no,
        COUNT(*) AS fact_n
    FROM fact_order_lines
    WHERE snapshot_date = $1::date
    GROUP BY
        snapshot_date, tenant_id, source_system, order_id, line_no
)
SELECT
    a.tenant_id, a.source_system, a.order_id, a.line_no,
    a.accepted_n,
    COALESCE(f.fact_n, 0) AS fact_n
FROM accepted_keys AS a
LEFT JOIN fact_keys AS f
  ON f.snapshot_date = a.snapshot_date
 AND f.tenant_id = a.tenant_id
 AND f.source_system = a.source_system
 AND f.order_id = a.order_id
 AND f.line_no = a.line_no
WHERE a.accepted_n <> 1
   OR COALESCE(f.fact_n, 0) <> 1;
```

Query này bắt được accepted trùng, fact thiếu hoặc fact nhân đôi đối với **khóa đã có ở accepted**. Muốn kiểm tra **fact mồ côi**, phải làm anti-join chiều ngược (fact → accepted). Kiểm tra khóa `NULL` trước khi JOIN vì phép so `=` không match `NULL`. Với các khóa có chuẩn hóa khác nhau giữa tầng, phải áp cùng phiên bản logic chuẩn hóa trước khi đối soát.

Một phép JOIN một-nhiều có thể làm số dòng tăng dù các khóa nguồn không trùng. Nếu bảng tham chiếu lưu nhiều phiên bản, cần điều kiện thời gian hiệu lực và uniqueness của bản ghi tham chiếu, thay vì lấy `DISTINCT` ở bảng fact để che việc nhân dòng.

## 10. Java 17+: kiểm tra khóa ghép theo snapshot

Ví dụ Java tự chứa sau kiểm tra các dòng snapshot trước khi công bố, phân biệt **khóa không hợp lệ** với **dòng dư do trùng khóa**. `record SnapshotKey` có cấu trúc từng trường, tránh ghép chuỗi dễ gây va chạm.

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class CompositeUniquenessCheck {
    public record OrderLine(
        LocalDate snapshotDate,
        String sourceRowId,
        String tenantId,
        String sourceSystem,
        String orderId,
        Integer lineNo
    ) {}

    public record SnapshotKey(
        LocalDate date,
        String tenant,
        String source,
        String order,
        int lineNo
    ) {}

    public record TraceKey(
        LocalDate date,
        String tenant,
        String source,
        String sourceRowId
    ) {}

    public record Profile(
        long checkedRows,
        long invalidKeyRows,
        long duplicateTraceRows,
        long duplicateExcessRows,
        List<String> duplicateSourceRowIds
    ) {}

    private static String cleaned(String value) {
        if (value == null) return null;
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    public static Profile profile(List<OrderLine> input) {
        if (input == null)
            throw new IllegalArgumentException("Input list is null");

        Set<SnapshotKey> seen = new HashSet<>();
        Set<TraceKey> seenSourceIds = new HashSet<>();
        List<String> duplicatedRows = new ArrayList<>();
        long invalid = 0;
        long duplicatedTrace = 0;
        long excess = 0;

        for (OrderLine row : input) {
            if (row == null) {
                invalid++;
                continue;
            }

            String sourceRowId = cleaned(row.sourceRowId());
            String tenant = cleaned(row.tenantId());
            String source = cleaned(row.sourceSystem());
            String order = cleaned(row.orderId());

            if (row.snapshotDate() == null
                    || sourceRowId == null
                    || tenant == null || source == null
                    || order == null || row.lineNo() == null
                    || row.lineNo() <= 0) {
                invalid++;
                continue;
            }

            // Kiểm tra khóa vết nguồn độc lập với khóa nghiệp vụ.
            // Một dòng có thể vi phạm cả hai quy tắc.
            TraceKey traceKey = new TraceKey(
                row.snapshotDate(), tenant, source, sourceRowId
            );
            if (!seenSourceIds.add(traceKey)) duplicatedTrace++;

            SnapshotKey key = new SnapshotKey(
                row.snapshotDate(), tenant, source,
                order, row.lineNo()
            );
            if (!seen.add(key)) {
                excess++;
                duplicatedRows.add(sourceRowId);
            }
        }

        return new Profile(
            input.size(),
            invalid,
            duplicatedTrace,
            excess,
            List.copyOf(duplicatedRows)
        );
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 12, 10);
        List<OrderLine> rows = List.of(
            new OrderLine(day, "r1", "T1", "WEB", "O-100", 1),
            new OrderLine(day, "r2", "T1", "WEB", "O-100", 2),
            new OrderLine(day, "r3", "T1", "WEB", "O-100", 1),
            new OrderLine(day, "r4", "T2", "WEB", "O-100", 1)
        );
        System.out.println(profile(rows));
        // checkedRows=4, invalidKeyRows=0, duplicateTraceRows=0,
        // duplicateExcessRows=1, duplicateSourceRowIds=[r3]
    }
}
```

**Giới hạn và lưu ý:**

- Khóa vết dùng `TraceKey` gồm **snapshot, tenant, source và sourceRowId**; đây là quy tắc riêng với `SnapshotKey`. Một dòng có thể bị đếm ở cả `duplicateTraceRows` và `duplicateExcessRows`, nên **không cộng hai metric thành số dòng lỗi khác nhau**.
- `String.trim()` không giống `BTRIM()` trong mọi trường hợp Unicode; SQL và Java phải dùng **cùng quy tắc chuẩn hóa được kiểm thử**, hoặc chuẩn hóa ở một tầng duy nhất. Đoạn code minh họa giả định ID chỉ có khoảng trắng ASCII ở hai đầu và **phân biệt hoa/thường**.
- Hàm đánh dấu **dòng thứ hai trở đi** của cùng khóa là duplicate, nhưng **không xác nhận dòng đầu tiên là bản ghi đúng**; không nên dùng thứ tự nhận làm chính sách chọn “winner” khi có xung đột tiền, trạng thái hoặc phiên bản.
- Nếu hàng triệu dòng, giữ toàn bộ `HashSet` trong bộ nhớ sẽ tốn tài nguyên. Dùng SQL trên phân vùng, state store có kiểm soát hoặc hệ thống hỗ trợ unique index cho quy mô lớn.
- Chức năng thật cần ghi `run_id`, `rule_version`, lý do lỗi, metric theo nguồn, quyết định gate và cách phục hồi; không chỉ in `Profile` ra console.

## 11. Thiết kế metric và quality gate

Đừng chỉ lưu một tỷ lệ `duplicate_pct` không có giải thích. Bộ chỉ số tối thiểu nên gồm:

| Metric | Định nghĩa | Ý nghĩa |
|---|---|---|
| `total_rows` | Tổng dòng trong snapshot/phân vùng | Mẫu số ban đầu |
| `invalid_key_rows` | Dòng thiếu trường khóa hoặc mã khóa sai | Completeness/validity của khóa |
| `eligible_rows` | Dòng có đầy đủ khóa hợp lệ | Mẫu số đo uniqueness |
| `distinct_business_keys` | Số tổ hợp khóa hợp lệ khác nhau | Số thực thể theo mức hạt |
| `duplicated_key_groups` | Nhóm khóa có `COUNT(*) > 1` | Số nhóm bị ảnh hưởng |
| `duplicate_excess_rows` | `SUM(COUNT(*)-1)` trên các nhóm trùng | Số dòng vật lý dư |
| `rows_in_duplicated_groups` | Tổng dòng thuộc các nhóm khóa trùng | Phạm vi dòng cần xác minh |
| `cross_partition_duplicate_keys` | Khóa sự kiện bị lặp qua nhiều phân vùng | Lỗi uniqueness toàn lịch sử |
| `conflicting_duplicates` | Khóa trùng nhưng payload/value khác | Rủi ro xung đột bản ghi |
| `dedup_quarantined_rows` | Dòng đã cách ly hoặc chặn | Theo dõi ảnh hưởng đến completeness |
| `source_to_target_key_mismatches` | Khóa mất, thừa, nhân bản sau biến đổi | Đối soát tính đúng pipeline |

Tỷ lệ minh họa:

```text
duplicate_excess_pct
    = 100 × duplicate_excess_rows / eligible_rows

affected_rows_pct
    = 100 × rows_in_duplicated_groups / eligible_rows
```

Hai tỷ lệ khác nhau; **không lấy tổng của chúng**. Nếu `eligible_rows = 0`, tỷ lệ là `UNKNOWN/NOT_MEASURED`; nếu batch được kỳ vọng có dữ liệu nhưng rỗng, cần kiểm tra nguồn/manifest. Để tổng hợp nhiều ngày, chỉ cộng **tử số và mẫu số của các tập không giao nhau** và có cùng định nghĩa khóa. Không tính trung bình đơn giản của các tỷ lệ ngày có kích thước khác nhau.

### 11.1. Chính sách PASS/WARN/BLOCK theo rủi ro

| Consumer | Kiểm tra | Hành động minh họa |
|---|---|---|
| Báo cáo doanh thu/đối soát thanh toán | Một dòng hàng hợp lệ chỉ được tính **một lần** | **BLOCK** tập dữ liệu ảnh hưởng khi có duplicate chưa giải quyết hoặc xung đột số tiền |
| Dashboard vận hành thử nghiệm | Duplicate ít, đã xác minh là retry và có quy tắc loại lặp an toàn | Có thể **WARN** kèm phạm vi, số dòng loại và nhãn chất lượng |
| Kho sự kiện dùng cho replay | `event_id` phải duy nhất toàn lịch sử theo namespace | **BLOCK/quarantine** sự kiện trùng hoặc khác payload theo hợp đồng |
| Phân tích snapshot lịch sử | Cùng thực thể được phép xuất hiện qua nhiều ngày | **PASS** đối với lặp xuyên ngày, vẫn kiểm tra trùng **trong từng snapshot** |

Ngưỡng là **quyết định của người sử dụng dữ liệu và chủ nghiệp vụ**, không phải mặc định kỹ thuật. Với thanh toán, một dòng trùng có thể nghiêm trọng hơn hàng nghìn dòng hợp lệ; không dùng điểm chất lượng bình quân để bù lỗi bắt buộc.

### 11.2. Giám sát thay đổi theo thời gian

Nên phân tích `duplicate_excess_rows`, `invalid_key_rows` và `conflicting_duplicates` theo:

- `source_system`, `tenant_id`, phiên bản API, ngày snapshot;
- loại run (`NORMAL`, `RETRY`, `BACKFILL`, `REPLAY`);
- phiên bản rule, phiên bản pipeline, loại JOIN và bảng tham chiếu;
- tỷ lệ tăng đột ngột sau khi deploy, sự kiện retry hoặc thay đổi lịch ingestion.

Khi so với baseline, chọn **cùng phạm vi và mức hạt**. Nếu sau bản deploy số dòng dư tăng gấp 10, đó là tín hiệu điều tra JOIN, retry hoặc thay đổi nguồn; chưa đủ để xác định nguyên nhân. Cần lưu bằng chứng cụ thể từ các nhóm khóa trùng.

## 12. Xử lý bản ghi trùng và vòng đời sự cố

Một quy trình an toàn thường gồm:

1. **Phát hiện:** profiling khóa, phân vùng, số nhóm trùng, dòng dư và xung đột payload.
2. **Khoanh vùng:** nhận diện nguồn, tenant, ngày, loại run, bảng tham chiếu hoặc bước biến đổi xuất hiện lỗi lần đầu.
3. **Phân loại:** `EXACT_RETRY`, `CONFLICTING_DUPLICATE`, `INVALID_KEY`, `EXPECTED_VERSION` hoặc `CROSS_PARTITION_DUPLICATE` theo chứng cứ.
4. **Chọn hành động:** cách ly, chặn, hoặc gộp bản ghi theo **chính sách có phiên bản** và nguồn có thẩm quyền; không chọn tùy tiện theo thứ tự đến.
5. **Giữ dấu vết:** bảo toàn raw, khóa vết, hash payload, hai phiên bản xung đột, `reason_code`, `run_id` và người phê duyệt.
6. **Khắc phục:** sửa retry/idempotency, thiết kế JOIN, khóa partition, logic upsert hoặc CDC; chạy lại trên snapshot đã chốt.
7. **Đối soát sau sửa:** kiểm tra khóa, số dòng, tổng tiền, số bản ghi cách ly và SLA; không chỉ yêu cầu `duplicate_excess_rows = 0` mà bỏ qua dòng bị mất.
8. **Ngăn tái diễn:** thêm kiểm tra nguồn, constraint phù hợp, registry khóa sự kiện, cảnh báo theo nguồn và kiểm thử hồi quy.

**Không xóa dữ liệu raw để làm metric đẹp hơn.** Nếu một dòng bị cách ly, tổng phải thể hiện số dòng raw, accepted, quarantined và số thực thể hợp lệ. Với các hệ thống cần audit, giữ bản ghi nguồn và trạng thái giải quyết thay vì chỉ lưu dòng được chọn.

## 13. Bài thực hành: khóa ghép, snapshot và global event ID

Một batch snapshot đã chốt có **12.000 dòng**. Trong đó **20 dòng không có khóa nghiệp vụ hợp lệ**, còn lại **11.980 dòng có khóa hợp lệ**.

Trong tập hợp lệ:

- **9 nhóm khóa** có **2 dòng/nhóm**.
- **1 nhóm khóa** có **4 dòng**.
- Những khóa khác có đúng một dòng.

Cùng một thực thể có thể xuất hiện ở hai `snapshot_date` khác nhau; điều này hợp lệ với bảng snapshot. Tuy nhiên, kho `order_events` lại yêu cầu `(tenant_id, source_system, event_id)` duy nhất trên toàn lịch sử. Hai phân vùng ngày đã nhận cùng `event_id = E-900` của tenant T1, nguồn WEB.

**Câu hỏi:**

1. Có bao nhiêu nhóm khóa trùng trong snapshot? Có bao nhiêu dòng thuộc nhóm trùng và bao nhiêu dòng dư?
2. Có bao nhiêu **khóa nghiệp vụ phân biệt** trong 11.980 dòng hợp lệ?
3. Tính `duplicate_excess_pct` và `affected_rows_pct` trên các dòng hợp lệ. Vì sao hai tỷ lệ khác nhau?
4. Hai snapshot ở hai ngày có cùng `order_id`, cùng tenant, nguồn, `line_no` có nhất thiết là lỗi không?
5. Hai event partition có cùng `E-900` nhưng ngày khác nhau: có thể coi là đạt chỉ vì mỗi phân vùng không có duplicate riêng không?
6. Nếu hai dòng trùng khóa có số tiền khác nhau, nên dùng `DISTINCT` hay chọn bản ghi đến sau cùng không?
7. Báo cáo doanh thu yêu cầu mỗi dòng hàng hợp lệ được tính đúng một lần. Cần kiểm tra gì sau khi dedup/replay?

### Đáp án và giải thích

1. Có **10 nhóm khóa trùng** (`9 + 1`). Các nhóm chứa **`9×2 + 4 = 22` dòng**. Số dòng dư = `9×(2-1) + (4-1) = 12`.
2. Số khóa nghiệp vụ phân biệt = **`11.980 - 12 = 11.968`**. Đây là đếm khóa hợp lệ trong snapshot, không tính 20 dòng lỗi khóa.
3. `duplicate_excess_pct = 12 / 11.980 × 100 ≈ 0,1002%`; `affected_rows_pct = 22 / 11.980 × 100 ≈ 0,1836%`. Tỷ lệ thứ nhất đo dòng dư; tỷ lệ thứ hai đo tất cả dòng cần điều tra vì nằm trong nhóm trùng.
4. **Không.** Với snapshot hàng ngày, `snapshot_date` là một thành phần khóa; cùng dòng hàng có thể có một bản ghi trong mỗi snapshot. Đừng dùng uniqueness toàn lịch sử cho bảng này.
5. **Không.** `event_id` phải duy nhất **trên toàn bộ lịch sử** theo namespace nguồn. `E-900` xuất hiện ở hai ngày là lỗi cross-partition, dù unique constraint bao gồm ngày không báo lỗi.
6. **Không chọn tùy tiện.** Cần xác minh phiên bản có thẩm quyền, sự kiện cập nhật/CDC, hash payload và chính sách giải quyết xung đột. Có thể cách ly/chặn cho tới khi xác nhận; `DISTINCT` không sửa được nội dung xung đột.
7. Kiểm tra khóa nguồn được phân loại đúng một lần; số dòng accepted/quarantine; mỗi khóa accepted có đúng một dòng ở fact; không có fact mồ côi; công thức tiền và tổng doanh thu khớp; nạp lại idempotent và trạng thái SLA được theo dõi. `duplicate_excess_rows = 0` ở fact **chưa đủ** nếu pipeline vô tình làm mất đơn hàng.

## 14. Ghi nhớ

**Tính duy nhất theo khóa ghép và phân vùng** không bắt đầu từ `COUNT(DISTINCT ...)` mà bắt đầu từ **mức hạt, namespace và phạm vi**. Hãy định nghĩa đúng các trường khóa, kiểm tra khóa bắt buộc trước, đếm **nhóm trùng/dòng dư/dòng bị ảnh hưởng** riêng, phân biệt snapshot hợp lệ lặp xuyên ngày với event ID phải unique toàn lịch sử, và hiểu giới hạn của unique constraint trong bảng partitioned. Khi gặp retry hoặc CDC, áp dụng **idempotency và giải quyết xung đột có bằng chứng**, không xóa trùng mù quáng. Cuối cùng, đối soát cả **khóa, số dòng, tiền và thời gian** từ nguồn đến đích để bảo đảm dữ liệu thật sự đáng tin.
