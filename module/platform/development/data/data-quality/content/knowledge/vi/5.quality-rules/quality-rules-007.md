# Quản lý quy tắc có tham số và dữ liệu tham chiếu

## 1. Vì sao quy tắc chất lượng không nên chứa mọi giá trị cố định trong mã?

Một kiểm tra đơn hàng như “số tiền không âm” khá ổn định, nhưng nhiều yêu cầu chất lượng lại phụ thuộc **nguồn**, **khu vực**, **thời điểm** và **danh mục nghiệp vụ**:

- Đơn từ `WEB` phải đến hệ thống trong 10 phút, còn `PARTNER` được phép 30 phút.
- Đồng tiền trên đơn phải thuộc **danh mục tiền tệ được phép dùng ở ngày giao dịch**, không chỉ có ba chữ cái viết hoa.
- Một mã khu vực có thể hợp lệ trong giai đoạn trước rồi bị thay thế theo quy hoạch tổ chức.
- Mức tiền tối đa cần cảnh báo có thể khác giữa giao dịch bán lẻ và giao dịch doanh nghiệp.

Nếu viết `if (source.equals("WEB")) maxLag = 10` ở nhiều nơi, một thay đổi chính sách sẽ phải sửa và triển khai lại nhiều chương trình. Ngược lại, nếu lấy tham số từ tệp bất kỳ mà không có phiên bản hay kiểm soát, cùng một batch có thể cho kết quả khác nhau khi chạy lại sau vài ngày.

**Quy tắc có tham số (parameterized data quality rule)** tách **logic kiểm tra** khỏi **giá trị cấu hình**. **Dữ liệu tham chiếu (reference data)** là các bảng danh mục/ánh xạ đã được quản trị, dùng để xác định giá trị có được chấp nhận hoặc ánh xạ thế nào. Hai thành phần kết hợp với nhau để đánh giá sáu chiều chất lượng: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời. Trong đó, cấu hình và tra cứu danh mục đặc biệt hữu ích với kiểm tra **hợp lệ**, **nhất quán** và **kịp thời**; còn **chính xác** vẫn cần chứng cứ đối soát với thực tế.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt logic rule, tham số, dữ liệu tham chiếu, bằng chứng đối soát và ngưỡng quality gate.
2. Thiết kế quy tắc theo nguồn và phạm vi với tham số có kiểu, đơn vị, thứ tự ưu tiên, thời gian hiệu lực và phiên bản.
3. Chọn đúng phiên bản danh mục tham chiếu theo **thời điểm nghiệp vụ**, nhận diện mã không tồn tại, mã hết hiệu lực và danh mục chưa sẵn sàng.
4. Thực thi quy tắc bằng PostgreSQL và Java, xử lý `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`.
5. Đo coverage, theo dõi lỗi cấu hình/nguồn tham chiếu, kiểm soát tái xử lý và thay đổi quy tắc mà không làm sai lịch sử.

## 2. Bốn lớp cần quản lý độc lập

Ví dụ nghiệp vụ: “Đơn hàng phải dùng loại tiền tệ được cho phép tại thời điểm đặt, có số tiền trong giới hạn và phải được nhận đúng hạn theo kênh bán.”

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Logic rule** | Dữ liệu được so sánh thế nào? | `0 <= total_amount <= max_amount`; `lag_seconds <= max_lag_seconds`; currency tồn tại và đang hiệu lực. |
| **Tham số rule** | Mốc so sánh là bao nhiêu và áp dụng ở đâu? | `WEB.max_lag_seconds = 600`; `PARTNER.max_lag_seconds = 1800`. |
| **Dữ liệu tham chiếu** | Mã nào hợp lệ; danh mục nào là nguồn chuẩn? | Bảng tiền tệ, vùng bán, trạng thái đơn hàng với thời gian hiệu lực. |
| **Chính sách kiểm soát** | Bao nhiêu lỗi được chấp nhận và khi vượt ngưỡng làm gì? | Currency validity phải đạt 100% ở dataset tài chính; chặn publish khi thiếu snapshot danh mục. |

**Không nên đánh đồng ba điều kiện**: một số tiền phù hợp với giới hạn cấu hình chưa chắc **chính xác** so với hóa đơn; một mã tiền đúng cú pháp chưa chắc nằm trong danh mục được dùng; một danh mục **tồn tại** chưa chắc **sẵn sàng hoặc đầy đủ** để xác minh dữ liệu.

### Đơn vị dữ liệu xuyên suốt

Giả sử bảng `staging_orders` là snapshot của một batch, gồm:

| Cột | Ý nghĩa |
|---|---|
| `batch_id`, `ingest_row_id` | Đợt tiếp nhận và khóa kỹ thuật riêng từng dòng. |
| `source_system` | Kênh/nguồn: `WEB`, `POS`, `PARTNER`. |
| `order_id` | Khóa đơn nghiệp vụ trong nguồn. |
| `currency_code` | Tiền tệ gắn với đơn, ví dụ `VND`. |
| `total_amount` | Số tiền kiểu `numeric`; chưa được mặc định là hợp lệ. |
| `event_at` | Thời điểm giao dịch phát sinh (kiểu `timestamptz`). |
| `source_updated_at` | Thời điểm cập nhật bên nguồn. |
| `ingested_at` | Thời điểm pipeline ghi nhận bản ghi. |

Phạm vi các ví dụ là **một dòng trong snapshot batch**. Trùng khóa đơn giữa hai dòng vẫn là lỗi cần một rule uniqueness riêng; với CDC nhiều phiên bản, khóa và grain phải được xác định lại.

## 3. Thiết kế tham số có kiểu, phạm vi và phiên bản

Tham số không chỉ là cặp tên–giá trị. Để có thể kiểm toán và chạy lại, mỗi tập tham số cần ít nhất các thuộc tính sau:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `rule_id` / `rule_version` | Quy tắc nào, logic phiên bản nào? | `DQ-TIME-001 / 1.2.0`. |
| `parameter_name` / kiểu | Giá trị thuộc loại gì? | `max_lag_seconds: integer`. |
| `unit` | Đơn vị đo; phải khớp logic. | `seconds`, không dùng giá trị “30” không rõ phút hay giây. |
| `scope` | Nguồn/sản phẩm/khu vực/loại bản ghi áp dụng. | `source=PARTNER`. |
| `effective_from` / `effective_to` | Giai đoạn chính sách có hiệu lực. | Khoảng nửa mở `[from, to)`. |
| `priority` | Thứ tự ưu tiên giữa nhiều cấp cấu hình. | Nguồn + vùng cụ thể ưu tiên hơn mặc định. |
| `config_version` / checksum | Xác định đúng bản cấu hình được duyệt. | `dq-config-2026-12-10-v3`. |
| `owner` / trạng thái duyệt | Ai chịu trách nhiệm thay đổi và chấp thuận? | Data owner + kỹ sư phụ trách. |

Giả sử ngưỡng thời gian được quy định theo từng nguồn:

| source_system | max_lag_seconds | max_amount_vnd | Ghi chú |
|---|---:|---:|---|
| `WEB` | 600 | 100.000.000 | Nhận trong 10 phút. |
| `POS` | 900 | 100.000.000 | Nhận trong 15 phút. |
| `PARTNER` | 1800 | 500.000.000 | Nhận trong 30 phút. |

Các ngưỡng và số tiền ở đây là **giả định đào tạo**. Khi áp dụng thực tế, cần định nghĩa rõ có trường hợp hoàn tiền hay đơn ngoại lệ không, tiền đã gồm thuế/phí chưa, đồng tiền có được chuyển đổi hay không, và cách xử lý đồng hồ nguồn sai.

### Chọn tham số theo phạm vi

Một quy tắc có thể định nghĩa ở nhiều cấp: **mặc định toàn hệ thống → khu vực → nguồn → nguồn và khu vực**. Cần chốt **một** thứ tự ưu tiên và cách xử lý xung đột. Chẳng hạn, chọn đúng cấu hình `source=WEB, region=SOUTH` thay vì mặc định `source=WEB` khi cả hai có hiệu lực.

Để tránh kết quả không xác định:

- Không cho phép hai bản cấu hình có **cùng mức ưu tiên, cùng phạm vi, khoảng hiệu lực chồng nhau** mà giá trị khác nhau.
- Nếu thiếu cấu hình bắt buộc, trả `NOT_EVALUATED` và báo **configuration coverage**, không tự dùng 0, 999999 hay một mặc định bí mật.
- Chỉ hỗ trợ giá trị hợp lệ: `max_lag_seconds >= 0`, `max_amount_vnd >= 0`, khoảng hiệu lực có `effective_to > effective_from`.
- Tách **giá trị cấu hình được công bố** khỏi **bản đã duyệt và kích hoạt**; pipeline không tùy tiện lấy giá trị bản nháp.
- Không dùng chuỗi SQL hoặc Java tùy ý trong cấu hình để tạo “rule động”; ưu tiên tập toán tử/kiểu dữ liệu định sẵn và tham số ràng buộc.

### Chốt cấu hình cho một lần chạy

Khi pipeline bắt đầu, nó nên **đóng băng một snapshot cấu hình** cho `run_id`, cùng `rule_set_version` và phiên bản danh mục tham chiếu. Cách triển khai đơn giản là bảng `dq_run_rule_params`, mỗi hàng ứng với một nguồn đã được giải quyết phạm vi:

```text
dq_run_rule_params(
    run_id, source_system, max_lag_seconds,
    max_amount_vnd, config_version
)
UNIQUE(run_id, source_system)
```

Trong bảng này các giá trị đã được resolve từ chính sách có phạm vi/thời gian hiệu lực; job đánh giá không phải tự đoán cấu hình ưu tiên vào mỗi lần đọc. Lưu cả metadata `resolved_from_scope` nếu cần giải thích ngưỡng đến từ quy tắc nào.

## 4. Dữ liệu tham chiếu là gì và khác dữ liệu giao dịch thế nào?

**Dữ liệu tham chiếu** là bộ giá trị được chuẩn hóa để các hệ thống sử dụng thống nhất: mã tiền tệ, vùng bán, loại trạng thái, danh mục sản phẩm, đơn vị đo, mã quốc gia. Nó khác dữ liệu giao dịch vì thường ít thay đổi hơn, nhưng **không phải bất biến**.

| Đối tượng | Dữ liệu tham chiếu | Dữ liệu giao dịch |
|---|---|---|
| Giá trị | `VND`, `USD`, danh mục trạng thái đơn. | Đơn `O-1002` dùng `VND`, tổng 1.250.000. |
| Câu hỏi | `VND` được phép dùng ngày đó không? | Đơn có khai đúng loại tiền và số tiền không? |
| Quản trị | Version, owner, thời gian hiệu lực, chất lượng danh mục. | Khóa bản ghi, nguồn, batch, lineage và quy tắc giao dịch. |
| Khi thay đổi | Một mã bị vô hiệu/đổi tên/ánh xạ vùng. | Đơn mới đến hoặc bản cũ được chỉnh sửa. |

**Hai mốc thời gian khác nhau cần tách bạch**:

1. **Thời điểm hiệu lực nghiệp vụ** (`valid_from`, `valid_to`): giá trị tham chiếu đúng cho sự kiện ở thời điểm nào.
2. **Thời điểm hệ thống biết hoặc công bố bản tham chiếu** (`published_at`, `reference_version`): pipeline nhận phiên bản danh mục nào.

Ví dụ một mã vùng `R-OLD` hợp lệ đến hết ngày 30/06, rồi không hợp lệ từ 01/07. Đơn tạo ngày 15/06 nhưng được nhập lại ngày 08/07 phải được đánh giá theo **ngày nghiệp vụ 15/06**, trong khi vẫn cố định **phiên bản danh mục** được dùng khi chạy. Nếu tổ chức cần “biết điều gì tại thời điểm quá khứ”, mô hình tham chiếu cần thêm lịch sử thời gian ghi nhận (bitemporal) thay vì chỉ hiệu lực nghiệp vụ.

### Bảng tham chiếu có hiệu lực theo thời gian

Giả sử `ref_currency_validity` có cấu trúc:

```text
ref_currency_validity(
    reference_version,
    currency_code,
    valid_from,
    valid_to,
    is_enabled,
    owner
)
```

Một bản ghi danh mục áp dụng khi:

\[
\text{event\_at} \geq \text{valid\_from}
\quad\land\quad
(\text{valid\_to IS NULL}\;\lor\;\text{event\_at} < \text{valid\_to})
\]

Sử dụng khoảng **nửa mở** `[valid_from, valid_to)` giúp hai thời kỳ liên tiếp không chồng lấn tại ranh giới. Kiểu `timestamptz` hoặc quy ước ngày địa phương phải được thống nhất. Đối với một `reference_version` và mã, không được có **hai khoảng hiệu lực chồng lấn** tạo hai bản ghi áp dụng tại cùng thời điểm; nếu có, phải sửa danh mục trước khi chạy.

Một bảng khác, ví dụ `dq_reference_release`, ghi `reference_version`, `published_at`, `approved_at`, `status`, `checksum`, kỳ vọng về số bản ghi và nguồn dữ liệu. **Sự tồn tại của mã trong bảng** chưa chứng minh **toàn bộ snapshot đã được phát hành đầy đủ**. Nếu danh mục nạp thiếu, nhiều mã thật sẽ bị kết luận sai là không hợp lệ.

## 5. Chất lượng của chính dữ liệu tham chiếu

Dữ liệu tham chiếu không phải “nguồn chân lý” theo nghĩa có thể bỏ qua mọi kiểm tra. Một danh mục tiền tệ có thể thiếu bản ghi, sai thời gian hiệu lực hoặc chứa hai bản trùng. Cần **đánh giá danh mục trước khi dùng nó đánh giá giao dịch**:

| Kiểm tra reference data | Câu hỏi | Nếu không đạt |
|---|---|---|
| **Completeness / coverage** | Có đủ danh mục kỳ vọng, đúng số bản ghi, đúng bản phát hành? | Đánh dấu `REF_UNAVAILABLE` hoặc `NOT_EVALUATED` ở rule phụ thuộc. |
| **Uniqueness** | Một mã có nhiều dòng hiệu lực chồng nhau trong cùng version không? | Chặn phát hành reference snapshot. |
| **Validity** | Mã, kiểu, thời gian hiệu lực và trạng thái có hợp lệ không? | Cách ly/sửa dữ liệu tham chiếu. |
| **Consistency** | Mã quốc gia, vùng, đơn vị có tương thích với mapping và danh mục liên quan không? | Điều tra ánh xạ và chuẩn hóa. |
| **Timeliness** | Phiên bản tham chiếu có được cập nhật trước deadline không? | Cảnh báo freshness của reference feed. |
| **Accuracy** | Giá trị có khớp danh mục được cơ quan/đơn vị sở hữu xác nhận không? | Đối soát với nguồn quản trị được phê duyệt. |

**Không trộn hai loại sự cố**:

- Mã đơn `XYZ` không có trong **snapshot đã được phê duyệt và đầy đủ** → có thể là `FAIL` của rule giá trị hợp lệ.
- Snapshot danh mục chưa tải xong hoặc phiên bản không khớp → rule phụ thuộc **chưa thể kết luận**; trả `NOT_EVALUATED`, ghi `REF_UNAVAILABLE` và chặn chứng nhận chất lượng nếu rule bắt buộc.

Một mã hiển thị “không có trong danh mục” khi snapshot thiếu có thể là **false positive**. Ngược lại, nếu dùng bản danh mục mới nhất khi replay lịch sử, hệ thống có thể làm một đơn trước đây hợp lệ trở thành “lỗi” dù dữ liệu không đổi.

## 6. SQL PostgreSQL: kiểm tra tham số, tiền tệ và độ trễ

Ví dụ dưới đây sử dụng ba bảng:

1. `staging_orders`: các đơn của `:batch_id`.
2. `dq_run_rule_params`: tham số đã được resolve, một hàng cho mỗi `(run_id, source_system)`.
3. `ref_currency_validity`: danh mục tiền tệ có `reference_version` và khoảng hiệu lực.

Scheduler truyền **tham số bind có kiểu**: `:batch_id`, `:run_id`, `:reference_version` và `:reference_ready` (Boolean). `reference_ready` chỉ được `TRUE` sau khi kiểm tra release, uniqueness, completeness và checksum của danh mục. Ví dụ giả định đồng tiền của bảng là VND để so với tham số `max_amount_vnd`; đơn mang đồng tiền khác được rule tiền tệ đánh giá riêng, còn giá trị tiền chưa thể so với trần VND khi chưa quy đổi có kiểm soát.

```sql
WITH scoped AS (
    SELECT *
    FROM staging_orders
    WHERE batch_id = :batch_id
),
evaluated AS (
    SELECT
        s.batch_id,
        s.ingest_row_id,
        s.source_system,
        s.order_id,
        s.currency_code,
        p.config_version,
        CASE
            WHEN NOT :reference_ready THEN 'NOT_EVALUATED'
            WHEN s.currency_code IS NULL OR BTRIM(s.currency_code) = ''
                THEN 'FAIL'
            WHEN s.event_at IS NULL THEN 'NOT_EVALUATED'
            WHEN c.currency_code IS NOT NULL AND c.is_enabled
                THEN 'PASS'
            ELSE 'FAIL'
        END AS currency_status,
        CASE
            WHEN p.run_id IS NULL THEN 'NOT_EVALUATED'
            WHEN s.total_amount IS NULL THEN 'FAIL'
            WHEN s.currency_code <> 'VND'
                OR s.currency_code IS NULL THEN 'NOT_APPLICABLE'
            WHEN s.total_amount >= 0
                AND s.total_amount <= p.max_amount_vnd THEN 'PASS'
            ELSE 'FAIL'
        END AS amount_status,
        CASE
            WHEN p.run_id IS NULL THEN 'NOT_EVALUATED'
            WHEN s.source_updated_at IS NULL
                 OR s.ingested_at IS NULL THEN 'FAIL'
            WHEN s.ingested_at >= s.source_updated_at
             AND EXTRACT(EPOCH FROM
                 s.ingested_at - s.source_updated_at
             ) <= p.max_lag_seconds THEN 'PASS'
            ELSE 'FAIL'
        END AS timeliness_status
    FROM scoped AS s
    LEFT JOIN dq_run_rule_params AS p
      ON p.run_id = :run_id
     AND p.source_system = s.source_system
    LEFT JOIN ref_currency_validity AS c
      ON c.reference_version = :reference_version
     AND c.currency_code = s.currency_code
     AND s.event_at >= c.valid_from
     AND (c.valid_to IS NULL OR s.event_at < c.valid_to)
)
SELECT
    e.batch_id, e.ingest_row_id, e.source_system,
    e.order_id, e.config_version,
    x.rule_id, x.outcome
FROM evaluated AS e
CROSS JOIN LATERAL (
    VALUES
        ('DQ-CURRENCY-001', e.currency_status),
        ('DQ-AMOUNT-001', e.amount_status),
        ('DQ-TIME-001', e.timeliness_status)
) AS x(rule_id, outcome)
ORDER BY e.ingest_row_id, x.rule_id;
```

### Cách diễn giải trạng thái

- `currency_status = FAIL` khi mã thiếu hoặc không nằm trong danh mục **đã xác nhận đầy đủ và sẵn sàng** tại thời điểm giao dịch, hoặc mã đã bị vô hiệu. Kiểm tra này không chứng minh số tiền là đúng.
- `currency_status = NOT_EVALUATED` khi snapshot tham chiếu chưa sẵn sàng hoặc thiếu `event_at` để chọn thời gian hiệu lực. Quy tắc completeness của `event_at` cần phát hiện riêng việc thiếu thời điểm.
- `amount_status = NOT_APPLICABLE` với mã tiền khác VND trong ví dụ vì trần `max_amount_vnd` không áp được trực tiếp. Nếu chính sách yêu cầu chặn mọi tiền tệ khác VND, phải có **một rule riêng trả FAIL**, không dùng `NOT_APPLICABLE` để che lỗi.
- `timeliness_status = FAIL` khi thiếu timestamp bắt buộc, timestamp nhận trước timestamp nguồn hoặc độ trễ vượt tham số.
- Nếu thiếu hàng `dq_run_rule_params` cho nguồn, hai rule phụ thuộc tham số trả `NOT_EVALUATED`; hệ thống phải cảnh báo **missing configuration**, không công bố dữ liệu đã chứng nhận.

**Ràng buộc bắt buộc:** các bảng `dq_run_rule_params` và `ref_currency_validity` phải có cơ chế bảo đảm **không nhân dòng** khi join. Ngoài uniqueness trên `(run_id, source_system)`, danh mục cần kiểm tra không chồng lấn hiệu lực theo `(reference_version, currency_code)`. Dùng `LIMIT 1` để giấu danh mục trùng sẽ cho kết quả không xác định và làm mất dấu vết lỗi quản trị.

### 6.1. Kiểm tra thiếu tham số cho các nguồn có dữ liệu

```sql
SELECT
    s.source_system,
    COUNT(*) AS affected_rows
FROM staging_orders AS s
LEFT JOIN dq_run_rule_params AS p
  ON p.run_id = :run_id
 AND p.source_system = s.source_system
WHERE s.batch_id = :batch_id
  AND p.run_id IS NULL
GROUP BY s.source_system
ORDER BY affected_rows DESC;
```

Truy vấn trả các nguồn chưa được cấu hình. Nếu `source_system` là `NULL`, phải có **rule completeness của nguồn** riêng; việc không tìm được tham số không tự chứng minh mã nguồn hợp lệ hay sai. Một batch hoàn toàn rỗng cần được phát hiện bằng lịch/manifest, vì các truy vấn dựa trên dòng không thể tự xác định sự thiếu vắng của batch.

### 6.2. Kiểm tra xung đột khoảng hiệu lực trong danh mục

Giả sử `valid_to` cho phép `NULL` nếu mã chưa có ngày kết thúc. Trước khi phát hành một `reference_version` mới, có thể truy vấn các khoảng thời gian chồng lấn:

```sql
SELECT
    a.currency_code,
    a.valid_from AS first_from,
    a.valid_to AS first_to,
    b.valid_from AS second_from,
    b.valid_to AS second_to
FROM ref_currency_validity AS a
JOIN ref_currency_validity AS b
  ON a.reference_version = b.reference_version
 AND a.currency_code = b.currency_code
 AND a.valid_from < b.valid_from
 AND a.valid_from < COALESCE(
     b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
     a.valid_to, 'infinity'::timestamptz)
WHERE a.reference_version = :reference_version;
```

Đoạn này phát hiện các cặp có **`valid_from` khác nhau** và khoảng chồng nhau; cần kiểm tra **trùng hoàn toàn cùng `valid_from`** bằng uniqueness riêng, ví dụ khóa `(reference_version, currency_code, valid_from)`. Ngoài ra phải xác nhận từng dòng có `valid_to > valid_from` nếu `valid_to` khác null, và `valid_from` không null. Các điều kiện đó nên được thực thi bằng ràng buộc/schema và kiểm tra trước phát hành.

## 7. Trạng thái và độ bao phủ của phép kiểm tra

Một rule có tham số hoặc dữ liệu tham chiếu cần phân biệt kết quả dữ liệu với khả năng kiểm tra:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| `PASS` | Quy tắc áp dụng và kiểm tra đạt. | `VND` có hiệu lực tại `event_at`. |
| `FAIL` | Quy tắc áp dụng và kiểm tra không đạt. | Dữ liệu dùng mã đã hết hiệu lực trong snapshot hợp lệ. |
| `NOT_APPLICABLE` | Theo contract, rule không áp dụng. | Rule giới hạn số tiền VND cho đơn không dùng VND. |
| `NOT_EVALUATED` | Phải kiểm tra nhưng thiếu điều kiện/đầu vào đáng tin. | Thiếu bản tham số, danh mục chưa nạp đủ hoặc hệ thống tham chiếu lỗi. |

Không coi `NOT_EVALUATED` là `PASS`. Khi đo:

\[
\mathrm{FailureRate} =
100\times\frac{\text{số lượt FAIL}}
{\text{số lượt PASS + FAIL}}
\]

\[
\mathrm{CheckCoverage} =
100\times\frac{\text{số lượt bắt buộc đã có PASS hoặc FAIL}}
{\text{số lượt bắt buộc được kỳ vọng}}
\]

**Cần có danh sách expected checks độc lập** để phát hiện cả các lượt **không được ghi kết quả**. Các rule `NOT_APPLICABLE` đúng nghĩa được loại khỏi mẫu số applicable, còn lượt `NOT_EVALUATED` làm coverage giảm. Cũng cần đo **record error rate** bằng số dòng có ít nhất một `FAIL` / tổng dòng đầu vào; không cộng các lượt lỗi rồi coi đó là số dòng lỗi.

Ngoài chỉ số ở bảng giao dịch, nên giám sát riêng:

- **Parameter coverage:** phần trăm nhóm nguồn/khu vực thực sự có cấu hình hợp lệ trong run.
- **Reference readiness:** phiên bản danh mục đã được duyệt, tải đầy đủ, có checksum đúng, không chồng lấn hiệu lực.
- **Reference lookup fail rate:** số dòng có mã không khớp khi snapshot *đã sẵn sàng* / số dòng đủ điều kiện tra cứu.
- **Reference freshness:** danh mục có được cập nhật đúng SLA, có bao gồm thay đổi gần nhất của chủ danh mục hay chưa?
- **Rule outcome:** số `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED` theo nguồn, batch, rule/version.

Các phép kiểm tra trên phù hợp với SQL/Java nhưng cần được đưa vào dashboard pipeline với `run_id`, `rule_set_version` và `reference_version` để phân biệt lỗi nguồn với lỗi cấu hình.

## 8. Java 17: thực thi rule từ snapshot cấu hình bất biến

Trong Java, đừng dùng string nối SQL hoặc diễn giải biểu thức cấu hình tùy ý. Nên chuyển dữ liệu cấu hình đã xác minh sang các kiểu cố định: `Duration` cho độ trễ, `BigDecimal` cho tiền và `Instant` cho mốc thời gian. Ví dụ sau chỉ minh họa ba kiểm tra của mục 6 với **một bản ghi**, trong đó `params` và `currencies` là snapshot bất biến đã chọn cho một run.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;

public final class ParameterizedOrderRules {
    enum Status { PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED }

    record Params(Duration maxLag, BigDecimal maxAmountVnd) {
        Params {
            if (maxLag == null || maxLag.isNegative()
                    || maxAmountVnd == null
                    || maxAmountVnd.signum() < 0) {
                throw new IllegalArgumentException("Invalid parameters");
            }
        }
    }

    record CurrencyInterval(
        Instant from, Instant to, boolean enabled
    ) {
        boolean contains(Instant time) {
            return time != null && from != null
                && !time.isBefore(from)
                && (to == null || time.isBefore(to));
        }
    }

    record Order(
        String source, String currency, BigDecimal amount,
        Instant eventAt, Instant sourceUpdatedAt, Instant ingestedAt
    ) {}

    record Outcome(
        String ruleId, Status status, String reason
    ) {}

    public static List<Outcome> evaluate(
        Order order,
        Map<String, Params> paramsBySource,
        Map<String, List<CurrencyInterval>> currencyRef,
        boolean referenceReady
    ) {
        Params params = paramsBySource.get(order.source());

        Status currencyStatus;
        String currencyReason;
        if (!referenceReady) {
            currencyStatus = Status.NOT_EVALUATED;
            currencyReason = "REF_UNAVAILABLE";
        } else if (order.currency() == null || order.currency().isBlank()) {
            currencyStatus = Status.FAIL;
            currencyReason = "MISSING_CURRENCY";
        } else if (order.eventAt() == null) {
            currencyStatus = Status.NOT_EVALUATED;
            currencyReason = "MISSING_EVENT_TIME";
        } else {
            long matches = currencyRef.getOrDefault(
                order.currency(), List.of()
            ).stream().filter(x -> x.contains(order.eventAt())).count();
            if (matches == 0) {
                currencyStatus = Status.FAIL;
                currencyReason = "UNKNOWN_OR_EXPIRED_CURRENCY";
            } else if (matches > 1) {
                // Lỗi danh mục, không gán lỗi dữ liệu cho đơn.
                currencyStatus = Status.NOT_EVALUATED;
                currencyReason = "AMBIGUOUS_REFERENCE";
            } else {
                boolean enabled = currencyRef.get(order.currency()).stream()
                    .filter(x -> x.contains(order.eventAt()))
                    .findFirst().orElseThrow().enabled();
                currencyStatus = enabled ? Status.PASS : Status.FAIL;
                currencyReason = enabled ? "OK" : "DISABLED_CURRENCY";
            }
        }

        Status amountStatus;
        if (params == null) {
            amountStatus = Status.NOT_EVALUATED;
        } else if (order.amount() == null) {
            amountStatus = Status.FAIL;
        } else if (!"VND".equals(order.currency())) {
            amountStatus = Status.NOT_APPLICABLE;
        } else {
            amountStatus = order.amount().signum() >= 0
                && order.amount().compareTo(params.maxAmountVnd()) <= 0
                ? Status.PASS : Status.FAIL;
        }

        Status timeStatus;
        if (params == null) {
            timeStatus = Status.NOT_EVALUATED;
        } else if (order.sourceUpdatedAt() == null
                || order.ingestedAt() == null) {
            timeStatus = Status.FAIL;
        } else {
            Duration lag = Duration.between(
                order.sourceUpdatedAt(), order.ingestedAt());
            timeStatus = !lag.isNegative()
                && lag.compareTo(params.maxLag()) <= 0
                ? Status.PASS : Status.FAIL;
        }

        return List.of(
            new Outcome("DQ-CURRENCY-001",
                currencyStatus, currencyReason),
            new Outcome("DQ-AMOUNT-001", amountStatus,
                params == null ? "MISSING_PARAMETERS" : "EVALUATED"),
            new Outcome("DQ-TIME-001", timeStatus,
                params == null ? "MISSING_PARAMETERS" : "EVALUATED")
        );
    }
}
```

**Điều kiện trước khi dùng:** `paramsBySource` phải được tạo từ bảng cấu hình của đúng run; `currencyRef` chỉ chứa **một `reference_version` đã được kiểm tra và duyệt**. Map có thể là `Map.copyOf(...)` và các danh sách có thể là `List.copyOf(...)` để tránh bị sửa trong khi xử lý. Đoạn ví dụ dùng `BigDecimal` cho số tiền và `Duration` cho thời gian; không sử dụng `double` để so sánh giới hạn tiền.

Ví dụ cố ý không thực hiện lookup tự động qua Internet mỗi khi kiểm tra đơn. Tra cứu mạng trực tiếp khiến kết quả phụ thuộc trạng thái dịch vụ tham chiếu và nội dung hiện tại; nên tải snapshot có version trước, kiểm tra checksum/completeness rồi đánh giá tập dữ liệu trên snapshot đó.

## 9. Quy trình thay đổi tham số và danh mục mà không làm hỏng dữ liệu lịch sử

Thay đổi có thể bắt nguồn từ quy định nghiệp vụ mới, hệ thống nguồn thay đổi SLA hoặc danh mục tham chiếu cập nhật. Quy trình quản lý cần có:

1. **Đề xuất:** data owner mô tả vấn đề, nguồn áp dụng, giá trị cũ/mới, thời điểm hiệu lực, lợi ích và tác động dự kiến.
2. **Kiểm tra kiểu và xung đột:** tham số có đơn vị đúng; không chồng khoảng hiệu lực; danh mục hợp lệ, đầy đủ và không trùng.
3. **So sánh trên dữ liệu mẫu:** chạy quy tắc mới ở chế độ quan sát (*shadow evaluation*) trên mẫu hoặc batch lịch sử, đếm `PASS`/`FAIL`/`NOT_EVALUATED` trước và sau.
4. **Phê duyệt:** owner nghiệp vụ và kỹ thuật kiểm soát phiên bản, thay đổi có ảnh hưởng lớn phải được xác nhận.
5. **Phát hành bất biến:** gắn `config_version` và `reference_version`, tạo checksum, mốc hiệu lực; không sửa trực tiếp bản đã phát hành.
6. **Áp dụng theo run:** lưu đúng snapshot và rule version; gắn `run_id`, `batch_id` cho bằng chứng kiểm tra.
7. **Giám sát:** theo dõi phát sinh lỗi sau khi thay đổi, mức ảnh hưởng theo nguồn/sản phẩm/khu vực và tình trạng pipeline.
8. **Khôi phục hoặc sửa mới:** nếu phát hiện cấu hình lỗi, phát hành phiên bản hiệu chỉnh và chạy lại có kiểm soát; giữ dấu vết bản cũ.

**Tái xử lý (replay) có hai chế độ khác nhau:**

- **Reproduce:** dùng cùng raw data, rule version, config version và reference version để tái tạo kết quả kiểm tra cũ.
- **Re-evaluate:** chủ động dùng phiên bản rule/config/reference mới cho dữ liệu cũ và ghi kết quả như **một đợt đánh giá khác**. Cần nêu rõ vì sao kết quả thay đổi.

Nếu thay rule mà ghi đè metrics cũ không có phiên bản, dashboard xu hướng dễ hiểu sai việc “chất lượng cải thiện” hoặc “đột nhiên xấu đi”. Giữ cả **tử số/mẫu số** và **phiên bản được dùng** sẽ giúp so sánh đúng.

## 10. Quality gate, quarantine và xử lý sự cố

Một hệ thống quản trị tốt phải phân biệt **dữ liệu nguồn vi phạm** với **cơ chế kiểm soát chưa đủ điều kiện hoạt động**:

| Tình huống | Trạng thái rule | Quyết định vận hành minh họa |
|---|---|---|
| Đơn dùng mã tiền không nằm trong danh mục đã duyệt, đầy đủ, có hiệu lực. | `FAIL` | Cách ly dòng, ghi `UNKNOWN_CURRENCY`, thông báo owner nguồn. |
| Đơn có tiền âm nhưng contract chỉ cho đơn bán dương. | `FAIL` | Cách ly hoặc chặn tổng hợp doanh thu của dòng đó. |
| Nguồn chưa có cấu hình SLA phù hợp. | `NOT_EVALUATED` | Cảnh báo `MISSING_PARAMETERS`, không chứng nhận chất lượng. |
| Danh mục tiền tệ đang tải hoặc có mã chồng hiệu lực. | `NOT_EVALUATED` | Chặn publish tham chiếu, cảnh báo owner danh mục và kiểm tra pipeline. |
| Rule áp dụng riêng cho VND gặp đơn USD. | `NOT_APPLICABLE` | Chạy rule giá trị/số tiền dành cho USD hoặc xử lý theo policy; không tự đánh đạt. |
| Kiểm tra dữ liệu thành công nhưng bảng công bố đến muộn. | Rule bản ghi có thể `PASS`, freshness công bố `FAIL`. | Cảnh báo SLA công bố ở cấp dataset. |

Quarantine record nên có `run_id`, `batch_id`, `ingest_row_id`, `rule_id`, `rule_version`, `config_version`, `reference_version`, `reason_code`, thời điểm đánh giá, owner và tham chiếu tới raw payload. Đối với dữ liệu cá nhân, chỉ lưu thông tin cần thiết trong log theo quyền truy cập; không làm lộ nguyên payload trong thông báo chung.

**Idempotency:** replay cùng một batch không được làm tăng số đơn hoặc tổng doanh thu lần nữa. Cần khóa nghiệp vụ/sự kiện, `run_id` rõ ràng, cơ chế upsert/merge phù hợp và phân biệt *kết quả kiểm tra cuối cùng* với *nhiều lần thử thực thi*. Nếu quy tắc thất bại do tham chiếu hỏng, việc tải lại danh mục và đánh giá lại phải tạo kết quả có thể truy vết.

## 11. Bài thực hành: quy tắc cùng logic, khác tham số và danh mục

Giả sử pipeline có cấu hình đã duyệt:

| Nguồn | max_lag_seconds | max_amount_vnd |
|---|---:|---:|
| `WEB` | 600 | 100.000.000 |
| `PARTNER` | 1800 | 500.000.000 |

Snapshot tham chiếu `ref-v3`: `VND` và `USD` hợp lệ trong toàn bộ ngày của bài tập; `XYZ` không tồn tại. Rule số tiền trần chỉ áp dụng cho đơn `VND`. Mọi bản ghi dưới đây có `event_at` hợp lệ, trừ khi được ghi chú. Giả định tất cả là đơn bán thường, không có hoàn tiền.

| Dòng | Nguồn | Tiền tệ | Số tiền | Độ trễ nhận | Kết quả đáng chú ý |
|---|---|---|---:|---:|---|
| `r1` | `WEB` | `VND` | 50.000.000 | 8 phút | Cả ba rule `PASS`. |
| `r2` | `WEB` | `VND` | 120.000.000 | 12 phút | Số tiền và timeliness `FAIL`. |
| `r3` | `PARTNER` | `XYZ` | 100.000.000 | 20 phút | Currency `FAIL`; amount `NOT_APPLICABLE`; timeliness `PASS`. |
| `r4` | `PARTNER` | `USD` | 200 | 28 phút | Currency `PASS`; amount `NOT_APPLICABLE`; timeliness `PASS`. |
| `r5` | `MOBILE` | `VND` | 10.000.000 | 3 phút | Currency `PASS`; amount/time `NOT_EVALUATED` vì thiếu cấu hình nguồn. |
| `r6` | `WEB` | `VND` | 10.000.000 | 1 phút | Currency `NOT_EVALUATED` nếu `event_at` thiếu; amount/time có thể `PASS`. |

**Bài tập:**

1. Liệt kê `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED` cho ba rule ở từng dòng, xác định rõ nguyên nhân. Với `r3`, giải thích vì sao currency `FAIL` nhưng rule amount VND không được tự trả `PASS`.
2. Tính **tỷ lệ bản ghi lỗi quan sát được** trong sáu dòng (dựa trên `FAIL`) và **tỷ lệ lượt kiểm tra thất bại** trên số lượt đã có `PASS`/`FAIL`. Kèm mẫu số và tỷ lệ coverage, lưu ý những lượt `NOT_APPLICABLE` không được kỳ vọng đánh giá.
3. Viết truy vấn `LEFT JOIN` tham số theo `run_id`, `source_system`; tìm mọi nguồn có dữ liệu nhưng chưa có cấu hình, và nêu bước bảo đảm uniqueness của bảng tham số.
4. Tạo hai khoảng hiệu lực cho mã `VND`: `[2026-01-01, 2026-07-01)` và `[2026-07-01, NULL)`. Kiểm tra một đơn có `event_at = 2026-07-01 00:00:00 UTC` khớp đúng **một** khoảng. Thử tạo khoảng chồng và chỉ ra lỗi quality gate tham chiếu.
5. Giả sử replay batch vào ngày khác sau khi đổi `max_lag_seconds` của `WEB` từ 600 lên 900. So sánh mục tiêu **reproduce** với **re-evaluate**, và đề xuất cách lưu kết quả để không ghi đè lịch sử.
6. Thiết kế cảnh báo riêng cho `MISSING_PARAMETERS`, `REF_UNAVAILABLE`, tỷ lệ `UNKNOWN_CURRENCY` và batch không có dữ liệu. Chỉ ra người chịu trách nhiệm xử lý từng loại.

### Đối chiếu kết quả gợi ý

Giả sử `r6` thiếu `event_at` đúng như ghi chú và chỉ một rule currency chưa được đánh giá; `r5` thiếu cấu hình và hai rule phụ thuộc tham số chưa chạy. **Số dòng có ít nhất một `FAIL`** là `r2` và `r3`, tức **2/6 = 33,33%**. **Tổng lượt `FAIL`** là 3: hai ở `r2`, một ở `r3`.

Có tối đa `6 × 3 = 18` cặp dòng–rule; `NOT_APPLICABLE` là hai lượt amount ở `r3` và `r4`; `NOT_EVALUATED` là ba lượt: hai ở `r5`, một ở `r6`. Vậy các lượt đã có kết quả `PASS`/`FAIL` là **18 − 2 − 3 = 13**, dẫn tới **check failure rate = 3/13 ≈ 23,08%**. Số lượt áp dụng kỳ vọng là `18 − 2 = 16`, nên **check coverage = 13/16 = 81,25%**. Các con số này chỉ có ý nghĩa nếu tập áp dụng được chốt trước khi đánh giá và snapshot tham chiếu thực sự sẵn sàng.

Đối với `r5`, thay vì mặc định cấu hình WEB, cần xác nhận ngưỡng cho MOBILE và phát hành snapshot cấu hình mới. Với `r6`, cần xử lý `event_at` thiếu theo contract; không dùng ngày hệ thống hiện tại làm thời điểm giao dịch. Khi replay, lưu rõ run mới, rule/config/reference version và giá trị trước/sau.

## 12. Checklist triển khai thực tế

1. **Định nghĩa rule:** logic kiểm tra độc lập với tham số; ghi rõ dimension, grain, population và điều kiện áp dụng.
2. **Tham số đúng kiểu:** giá trị, đơn vị, phạm vi, thứ tự ưu tiên, khoảng hiệu lực, validation và phiên bản.
3. **Danh mục có quản trị:** chủ sở hữu, nguồn chuẩn, mã canonical, release/checksum, khoảng hiệu lực và thay đổi lịch sử.
4. **Khóa và tính duy nhất:** chỉ một cấu hình được resolve cho mỗi run/scope, chỉ một mã tham chiếu có hiệu lực tại thời điểm tra cứu.
5. **Phản hồi theo trạng thái:** phân biệt `FAIL` dữ liệu với `NOT_EVALUATED` do thiếu cấu hình/danh mục, và `NOT_APPLICABLE` theo contract.
6. **Đo đủ và đúng:** giữ tử số/mẫu số, check coverage, reference readiness, reference freshness và batch presence.
7. **Triển khai an toàn:** dùng bind parameters/kiểu dữ liệu cố định, không nối câu SQL từ tham số tùy ý; kiểm soát quyền sửa cấu hình.
8. **Tái hiện được:** gắn `run_id`, `rule_set_version`, `config_version`, `reference_version`, hash và thời điểm đánh giá.
9. **Kiểm thử và vận hành:** ca biên, mã hết hiệu lực, overlap, missing config, nguồn tham chiếu lỗi, quality gate, quarantine và replay idempotent.

Quản lý tốt **quy tắc có tham số và dữ liệu tham chiếu** giúp cùng một logic được tái sử dụng cho nhiều nguồn, sản phẩm và khu vực, đồng thời vẫn bảo đảm kết quả đánh giá chất lượng có thể giải thích và tái tạo. Khi biết rõ **giá trị nào được chọn, danh mục phiên bản nào được dùng, tại thời điểm nào và vì sao một bản ghi đạt hoặc lỗi**, nhóm dữ liệu có thể kiểm soát pipeline bằng SQL/Java một cách nhất quán, thay vì sửa ngưỡng thủ công rồi mất dấu vết lịch sử.
