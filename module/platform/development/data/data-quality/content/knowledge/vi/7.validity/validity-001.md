# Kiểm tra kiểu dữ liệu và khả năng chuyển đổi an toàn

## 1. Tại sao dữ liệu “chuyển được kiểu” chưa chắc hợp lệ?

Khi thu thập đơn hàng từ CSV, API và hệ thống đối tác, một trường số tiền có thể đến dưới dạng `"1250.50"`, `"1,250.50"`, `"12.345"` hoặc `"không xác định"`. Các chuỗi này không nhất thiết chuyển được sang cùng một kiểu số theo cùng một quy tắc. Tương tự, `"2026-02-30"` có đúng hình dạng ngày `YYYY-MM-DD` nhưng **không phải ngày tồn tại**; `"000123"` chuyển được thành số nguyên nhưng có thể làm mất số 0 đầu của **mã định danh**.

Trong module **DATA_QUALITY**, **tính hợp lệ (validity)** là mức độ dữ liệu tuân thủ kiểu, khuôn biểu diễn, miền giá trị và các ràng buộc đã công bố trong **data contract**. Kiểm tra kiểu dữ liệu và chuyển đổi an toàn là hai công việc quan trọng của validity, nhưng không đồng nghĩa với:

- **Đầy đủ (completeness):** trường bắt buộc có giá trị hay không?
- **Chính xác (accuracy):** giá trị có khớp thực tế hoặc chứng từ đáng tin không?
- **Nhất quán (consistency):** các cột và các hệ thống có tuân thủ cùng quan hệ nghiệp vụ không?
- **Duy nhất (uniqueness):** bản ghi có trùng theo khóa nghiệp vụ không?
- **Kịp thời (timeliness):** dữ liệu có đến và được công bố trong SLA không?

Ví dụ, số tiền `"1250.50"` đúng kiểu thập phân và nằm trong giới hạn vẫn có thể sai so với hóa đơn đã xác minh. Ngược lại, một đơn hàng có số tiền chính xác nhưng đến muộn có thể không phục vụ được báo cáo thời gian thực.

**Chuyển đổi an toàn** không chỉ là “gọi hàm parse mà không báo lỗi”. Nó cần đảm bảo rằng **không mất ý nghĩa, không làm tròn ngoài quy định, không đổi đơn vị/múi giờ tùy ý, không làm mất số 0 đầu của định danh** và **có thể giải thích vì sao từng giá trị được chấp nhận hoặc bị từ chối**.

### Mục tiêu bài học

Sau khi hoàn thành, người học có thể:

1. Phân biệt **kiểu vật lý**, **kiểu logic**, **biểu diễn nguồn** và **miền nghiệp vụ**.
2. Đặt quy tắc chuyển đổi rõ ràng cho số nguyên, decimal, boolean, ngày và timestamp.
3. Tách các lỗi **thiếu**, **sai cú pháp**, **vượt miền kiểu đích**, **ngày không tồn tại** và **vi phạm miền nghiệp vụ**.
4. Viết truy vấn PostgreSQL và mã Java 17 chuyển đổi có kiểm soát mà không làm hỏng cả batch.
5. Đo tỷ lệ chuyển đổi thành công, độ bao phủ kiểm tra và mức tác động theo nguồn/batch.
6. Thiết kế quality gate, quarantine, cảnh báo bất thường và replay có khả năng tái hiện.

## 2. Bốn lớp cần xét trước khi ép kiểu

Giả sử nhận trường `amount_text` dưới dạng chuỗi. Hệ thống cần trả lời tuần tự:

| Lớp kiểm tra | Câu hỏi | Minh họa |
|---|---|---|
| **1. Sự hiện diện** | Trường bắt buộc có bị `NULL`, rỗng, chỉ chứa khoảng trắng hoặc placeholder không? | `NULL` cần mã lỗi `MISSING`, không đổi thành `0`. |
| **2. Cú pháp/định dạng** | Chuỗi có tuân thủ khuôn biểu diễn được phép không? | Hợp đồng yêu cầu dấu chấm thập phân; `"1,250.50"` không đạt khuôn đó. |
| **3. Khả năng biểu diễn trong kiểu đích** | Giá trị có chuyển **chính xác** sang kiểu được chọn không, có tràn giới hạn không? | `"9999999999999999999"` không vừa `integer` 32 bit. |
| **4. Miền nghiệp vụ** | Giá trị đã parse có nằm trong phạm vi được phép cho loại giao dịch này không? | `-10.00` là số decimal hợp lệ nhưng có thể không hợp lệ với đơn bán thông thường. |

Với dữ liệu ngày, cần kiểm tra thêm **tính hợp lệ lịch**: regex chỉ cho biết ngày có hình dạng `YYYY-MM-DD`, còn parser nghiêm ngặt mới xác định `2026-02-30` không tồn tại.

**Quy tắc thực hành:** giữ cả `raw_value` và `typed_value` (nếu chuyển được), cùng `rule_id`, `reason_code`, `rule_version`, `batch_id` và ID bản ghi nguồn. Không ghi một giá trị mặc định vào cột chuẩn rồi xóa dấu vết lỗi.

### Kiểu vật lý và kiểu logic

| Trường nguồn | Kiểu vật lý lúc nhận | Kiểu logic hợp lý | Cảnh báo |
|---|---|---|---|
| `order_id = "000123"` | `text` | **Định danh** dạng text | Không chuyển thành số nguyên vì mất số 0 đầu. |
| `quantity_text = "3"` | `text` | Số nguyên dương | Kiểm tra số nguyên, phạm vi và có cho số 0 đầu hay không. |
| `amount_text = "1250.50"` | `text` | Decimal có precision/scale rõ ràng | Không mặc định dùng `float` hoặc `double` cho tiền. |
| `order_date_text = "2026-12-01"` | `text` | Ngày lịch (date-only) | Không tự thêm UTC hoặc múi giờ khi chỉ có ngày. |
| `active_text = "false"` | `text` | Boolean | Không dùng `0` hoặc `"yes"` nếu contract chưa cho phép. |
| `event_time_text` | `text` | Timestamp gắn offset/zone | Cần quy định múi giờ và cách xử lý thời gian không tồn tại/trùng giờ. |

Chọn kiểu sai có thể tạo dữ liệu sai **ngay cả khi phép CAST chạy thành công**. Chẳng hạn mã số bưu chính `"00123"` không nên lưu kiểu số; một số tiền thập phân không nên bị làm tròn âm thầm khi ép sang `numeric(10,2)`.

## 3. Viết hợp đồng chuyển đổi trước khi viết code

Bài này sử dụng bảng nhận đơn `raw_orders` gồm các cột dạng text: `quantity_text`, `amount_text`, `order_date_text`, `active_text`. Mọi trường này là **bắt buộc** đối với tập đơn bán thông thường đang xét.

Chọn một hợp đồng mẫu:

| Trường | Cú pháp được phép sau chuẩn hóa | Kiểu đích | Miền nghiệp vụ |
|---|---|---|---|
| `quantity_text` | `^[1-9][0-9]{0,5}$` | `integer` | Từ 1 đến **100.000** sản phẩm. |
| `amount_text` | `^(0\|[1-9][0-9]{0,9})(\.[0-9]{1,2})?$` | `numeric(12,2)` | Từ 0 đến **1.000.000.000** đơn vị tiền. |
| `order_date_text` | `YYYY-MM-DD` đúng ngày lịch thực | `date` | Từ **2020-01-01** đến **ngày nghiệp vụ được chốt**. |
| `active_text` | `true` hoặc `false`, không phân biệt hoa/thường | `boolean` | Cả `true` và `false` đều hợp lệ. |

Các giới hạn trên là **giả định đào tạo**, không phải chuẩn ngành hoặc ngưỡng mặc định. Nếu module phục vụ giao dịch hoàn tiền, số tiền âm có thể hợp lệ; nếu giá trị lớn hơn 1 tỷ, cần loại decimal và policy tương ứng. Quan trọng là **hợp đồng nói rõ phạm vi**, tránh suy diễn từ một vài ví dụ sạch.

Chúng ta cho phép loại **dấu cách ASCII `U+0020` ở hai biên**, nhưng **không** tự đổi dấu phẩy thành dấu chấm, không cắt ký tự bên trong, không tự nhận các ký hiệu tiền tệ và không biến chữ `"null"` thành giá trị SQL `NULL` nếu chưa được khai báo là placeholder. Trong thực tế, Unicode whitespace phải có chính sách riêng; PostgreSQL `BTRIM` mặc định và Java `String.strip()` không hoàn toàn giống nhau.

### Vì sao phải chọn precision/scale cùng regex?

`numeric(12,2)` lưu tổng cộng **12 chữ số** trong đó **2 chữ số thập phân**, tức tối đa 10 chữ số nguyên. Regex cho tiền trong bài giới hạn **tối đa 10 chữ số nguyên và 2 chữ số thập phân**, nên chuỗi phù hợp cú pháp sẽ nằm trong khả năng biểu diễn của kiểu đích. Nếu chỉ dùng regex `^[0-9]+(\.[0-9]+)?$`, một giá trị rất dài có thể vượt giới hạn khi ép kiểu.

**Lưu ý:** PostgreSQL có thể **làm tròn** khi ép giá trị có quá nhiều chữ số thập phân sang `numeric(p,s)`. Vì vậy phải xác định **scale cho phép trước khi CAST**, thay vì trông chờ CAST tự trả lỗi cho mọi trường hợp mất chính xác.

## 4. Phân loại lỗi mà không làm mất dữ liệu

Một rule chuyển đổi có thể sinh kết quả:

| Mã nguyên nhân | Nghĩa | Ví dụ |
|---|---|---|
| `OK` | Chuyển đúng kiểu, không mất thông tin và đạt miền nghiệp vụ. | `amount_text = "10.50"`. |
| `MISSING` | Trường bắt buộc thiếu, chuỗi rỗng hoặc trắng theo contract. | `quantity_text = NULL`. |
| `FORMAT_FAIL` | Biểu diễn không đúng cú pháp được phép. | `"1,250.50"`, `"TRUE!"`, `"05"` khi cấm số 0 đầu. |
| `TYPE_RANGE_FAIL` | Cú pháp về nguyên tắc hợp lệ nhưng không biểu diễn được trong kiểu đích. | Số quá lớn cho `integer` nếu parser không giới hạn độ dài trước. |
| `INVALID_CALENDAR_DATE` | Chuỗi giống ngày ISO nhưng ngày không tồn tại. | `"2026-02-30"`. |
| `DOMAIN_FAIL` | Chuyển được, nhưng vi phạm quy tắc nghiệp vụ. | Số lượng `999999` vượt trần 100.000. |
| `NOT_APPLICABLE` | Rule không áp dụng theo loại bản ghi đã xác nhận. | Kiểm tra mã hoàn tiền không áp dụng cho đơn bán thường. |
| `NOT_EVALUATED` | Lẽ ra phải kiểm tra nhưng không có kết quả đáng tin. | Job parse timeout hoặc thiếu phiên bản danh mục. |

Trong kết quả rule có thể dùng hai trường độc lập: `outcome = PASS/FAIL/NOT_APPLICABLE/NOT_EVALUATED` và `reason_code` như trên. `MISSING` thường thuộc chiều **completeness**, trong khi `FORMAT_FAIL` hay `DOMAIN_FAIL` thuộc **validity**; một rule bắt buộc tổng hợp có thể ghi `FAIL + MISSING` nhưng không được nói “đã đo accuracy”.

Không chuyển **lỗi kỹ thuật thực thi** thành `FAIL` dữ liệu một cách tự động. Nếu toàn bộ bộ kiểm tra bị lỗi kết nối, nhiều dòng phải được ghi là **chưa đánh giá**, giảm độ bao phủ và chặn chứng nhận, thay vì kết luận tất cả dòng không hợp lệ.

```mermaid
flowchart TD
    A["Raw text + metadata nguồn"] --> B{"Trường bắt buộc có mặt?"}
    B -->|Không| C["FAIL: MISSING"]
    B -->|Có| D{"Đúng khuôn cho kiểu đích?"}
    D -->|Không| E["FAIL: FORMAT_FAIL"]
    D -->|Có| F{"Parse được, không mất thông tin?"}
    F -->|Không| G["FAIL: TYPE_RANGE / INVALID_DATE"]
    F -->|Có| H{"Trong miền nghiệp vụ?"}
    H -->|Không| I["FAIL: DOMAIN_FAIL"]
    H -->|Có| J["PASS + typed_value"]
    C --> K["Reason + quarantine/repair"]
    E --> K
    G --> K
    I --> K
    J --> L["Bảng typed + metrics"]
    K --> L
```

## 5. PostgreSQL: kiểm tra trước khi ép kiểu

Giả định bảng nguồn đã tồn tại:

```text
raw_orders(
    batch_id          text,
    ingest_row_id     text,
    source_system     text,
    quantity_text     text,
    amount_text       text,
    order_date_text   text,
    active_text       text
)
```

Mỗi `(batch_id, ingest_row_id)` biểu diễn **một dòng nhận được**; đây là grain kỹ thuật để không làm mất hai dòng trùng khóa đơn hàng. `:batch_id` và `:business_date` là các **tham số bind do job truyền** (tham số ngày có kiểu `date`), không phải biến SQL tự có trong mọi trình chạy PostgreSQL.

### 5.1. Vì sao không nên CAST cả cột ngay?

```sql
-- Không dùng trực tiếp trên dữ liệu thô chưa xác minh:
SELECT amount_text::numeric(12,2)
FROM raw_orders
WHERE batch_id = :batch_id;
```

Nếu một dòng chứa `'abc'`, cả câu lệnh có thể thất bại. Nếu có `'12.345'`, phép ép sang `numeric(12,2)` có thể làm tròn theo scale thay vì báo lỗi. Cả hai tình huống đều nguy hiểm nếu pipeline **không ghi lại dòng và nguyên nhân vi phạm**.

### 5.2. Hàm thử parse ngày theo khuôn ISO nghiêm ngặt

Trong PostgreSQL, regex chỉ kiểm tra cấu trúc chuỗi; cần thêm phép chuyển ngày thực tế. Định nghĩa hàm chỉ nhận ngày lịch `YYYY-MM-DD`, trả `NULL` khi không hợp lệ:

```sql
CREATE OR REPLACE FUNCTION dq_try_iso_date(p_text text)
RETURNS date
LANGUAGE plpgsql
STABLE
STRICT
AS $$
DECLARE
    parsed_date date;
BEGIN
    IF p_text !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN
        RETURN NULL;
    END IF;

    parsed_date := p_text::date;
    -- Bảo đảm kết quả không bị diễn giải thành biểu diễn khác.
    IF TO_CHAR(parsed_date, 'YYYY-MM-DD') <> p_text THEN
        RETURN NULL;
    END IF;
    RETURN parsed_date;
EXCEPTION
    WHEN invalid_datetime_format OR datetime_field_overflow THEN
        RETURN NULL;
END;
$$;
```

Hàm trên là ví dụ cho PostgreSQL và môi trường chạy có quyền tạo hàm. Nếu môi trường không cho tạo hàm, thực hiện parse an toàn trong Java hoặc một tầng ETL thích hợp, rồi nạp kết quả và mã lỗi. Không dùng hàm chuyển ngày có thể tự điều chỉnh ngày ngoài miền mà không kiểm chứng tính hợp lệ của ngày gốc.

### 5.3. Phân loại và ép kiểu theo từng trường

Truy vấn dưới đây tách **chuẩn hóa có kiểm soát → parse → đánh giá miền → xuất kết quả rule**. Regex giới hạn số chữ số trước khi chuyển để không vượt miền kiểu `integer` và `numeric(12,2)`.

```sql
WITH normalized AS (
    SELECT
        batch_id,
        ingest_row_id,
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 'UNKNOWN_SOURCE') AS source_group,
        NULLIF(BTRIM(quantity_text), '') AS quantity_norm,
        NULLIF(BTRIM(amount_text), '') AS amount_norm,
        NULLIF(BTRIM(order_date_text), '') AS date_norm,
        NULLIF(BTRIM(active_text), '') AS active_norm
    FROM raw_orders
    WHERE batch_id = :batch_id
),
parsed AS (
    SELECT n.*,
        CASE WHEN quantity_norm ~ '^[1-9][0-9]{0,5}$'
             THEN quantity_norm::integer
             ELSE NULL END AS quantity_value,
        CASE WHEN amount_norm ~
                  '^(0|[1-9][0-9]{0,9})(\.[0-9]{1,2})?$'
             THEN amount_norm::numeric(12,2)
             ELSE NULL END AS amount_value,
        dq_try_iso_date(date_norm) AS order_date_value,
        CASE
            WHEN LOWER(active_norm) = 'true' THEN TRUE
            WHEN LOWER(active_norm) = 'false' THEN FALSE
            ELSE NULL
        END AS active_value
    FROM normalized AS n
),
assessed AS (
    SELECT p.*,
        CASE
            WHEN quantity_norm IS NULL THEN 'MISSING'
            WHEN quantity_value IS NULL THEN 'FORMAT_FAIL'
            WHEN quantity_value > 100000 THEN 'DOMAIN_FAIL'
            ELSE 'OK'
        END AS quantity_reason,
        CASE
            WHEN amount_norm IS NULL THEN 'MISSING'
            WHEN amount_value IS NULL THEN 'FORMAT_FAIL'
            WHEN amount_value > 1000000000 THEN 'DOMAIN_FAIL'
            ELSE 'OK'
        END AS amount_reason,
        CASE
            WHEN date_norm IS NULL THEN 'MISSING'
            WHEN date_norm !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                 THEN 'FORMAT_FAIL'
            WHEN order_date_value IS NULL THEN 'INVALID_CALENDAR_DATE'
            WHEN order_date_value < DATE '2020-01-01'
              OR order_date_value > CAST(:business_date AS date)
                 THEN 'DOMAIN_FAIL'
            ELSE 'OK'
        END AS date_reason,
        CASE
            WHEN active_norm IS NULL THEN 'MISSING'
            WHEN active_value IS NULL THEN 'FORMAT_FAIL'
            ELSE 'OK'
        END AS active_reason
    FROM parsed AS p
)
SELECT
    a.batch_id,
    a.ingest_row_id,
    a.source_group,
    r.rule_id,
    CASE WHEN r.reason_code = 'OK' THEN 'PASS'
         ELSE 'FAIL' END AS outcome,
    r.reason_code
FROM assessed AS a
CROSS JOIN LATERAL (
    VALUES
        ('DQ-VALID-QTY', a.quantity_reason),
        ('DQ-VALID-AMOUNT', a.amount_reason),
        ('DQ-VALID-DATE', a.date_reason),
        ('DQ-VALID-BOOL', a.active_reason)
) AS r(rule_id, reason_code)
ORDER BY a.ingest_row_id, r.rule_id;
```

**Điều quan trọng khi đọc SQL:**

1. `NULLIF(BTRIM(...), '')` gộp SQL `NULL` và chuỗi chỉ toàn **space ASCII ở biên** vào trạng thái thiếu; tab, NBSP và các Unicode whitespace khác cần chính sách riêng. Để điều tra nguồn, vẫn phải lưu **raw field** và đếm `NULL`, rỗng, whitespace riêng trong bước profiling.
2. `quantity_value` chỉ được ép nếu chuỗi có **1–6 chữ số**, bắt đầu từ 1 đến 9; vì vậy không tràn kiểu `integer`. `"05"` không đạt *khuôn biểu diễn* đã định dù có thể parse thành số 5 nếu dùng parser ít nghiêm ngặt hơn.
3. `amount_value` chỉ được tạo sau khi kiểm tra tối đa 10 chữ số nguyên và tối đa 2 chữ số thập phân. `"1,250.00"` và `"12.345"` không được âm thầm sửa/làm tròn.
4. `order_date_value` được parse thực sự, không chỉ kiểm tra regex. `"2026-02-30"` có dạng hợp lệ nhưng trả `INVALID_CALENDAR_DATE`.
5. `active_value = FALSE` **là kết quả hợp lệ**, không phải thiếu. Chỉ `active_value IS NULL` mới cho biết chưa parse được hoặc đầu vào không có.
6. Đây là bốn rule **bắt buộc trên mỗi dòng** của ví dụ. Một hệ thống có rule tùy chọn phải tách `NOT_APPLICABLE`; nếu bước parser gặp lỗi hạ tầng cần ghi `NOT_EVALUATED` thay vì tự động đánh `FAIL` dữ liệu.

### 5.4. Đưa giá trị typed sang bảng chuẩn

Sau khi phân loại, chỉ đưa vào bảng typed khi các quy tắc **bắt buộc để phục vụ mục đích sử dụng** đã đạt; phần còn lại được định tuyến vào quarantine hoặc hàng chờ xử lý. Một cách thiết kế là lưu kết quả ở bảng staging có cột typed và các mã lỗi:

```text
dq_order_cast_results(
    run_id, batch_id, ingest_row_id,
    source_system, rule_set_version,
    quantity_value integer,
    amount_value numeric(12,2),
    order_date_value date,
    active_value boolean,
    has_blocking_error boolean,
    checked_at timestamptz
)
```

Đừng sử dụng câu lệnh kiểu `CAST(amount_text AS numeric)` trực tiếp trong `INSERT` sản xuất nếu chưa đảm bảo toàn bộ bản ghi có thể chuyển đổi. Cần bảo toàn raw và idempotency: cùng `run_id` và `ingest_row_id` không sinh hai kết quả cuối cho một rule khi job retry.

## 6. Các trường hợp khó thường gây lỗi âm thầm

### 6.1. Số nguyên: dẫn đầu bằng 0, dấu và tràn

Đối với **số lượng sản phẩm**, hợp đồng ví dụ chỉ nhận `1` đến `100000`, không cho dấu `+`, khoảng cách bên trong hay số 0 đầu. `"05"` được gắn `FORMAT_FAIL`, không phải vì số 5 nằm ngoài miền, mà vì **biểu diễn không được phép**. Với **mã bưu chính hoặc mã đơn**, không nên parse thành số ngay từ đầu: số 0 đầu có thể mang ý nghĩa nhận diện.

Các số rất lớn cần được phát hiện **trước khi** ép `integer` trong SQL. Java `Integer.parseInt` sẽ ném `NumberFormatException` nếu tràn; không nên catch rồi gán 0 hoặc cắt bớt chữ số.

### 6.2. Decimal và tiền: precision, scale, locale

| Giá trị | Đánh giá với contract ví dụ | Lý do |
|---|---|---|
| `"0"` | Được phép | Không âm, tối đa hai chữ số thập phân. |
| `"10.5"` | Được phép | Có thể chuẩn hóa kiểu thành `10.50` mà không làm thay đổi giá trị. |
| `"12.345"` | `FORMAT_FAIL` | Có ba chữ số thập phân; không tự làm tròn. |
| `"1,250.00"` | `FORMAT_FAIL` | Dấu phẩy không thuộc contract. |
| `"-50.00"` | `FORMAT_FAIL` theo contract mẫu | Đơn bán không cho dấu âm; nếu hoàn tiền cần contract/rule riêng. |
| `"1e3"` | `FORMAT_FAIL` | Ký pháp mũ không được khai báo. |
| `"9999999999.99"` | `DOMAIN_FAIL` | Vừa `numeric(12,2)` nhưng vượt trần nghiệp vụ 1 tỷ. |

`"1,250"` có thể nghĩa là **một nghìn hai trăm năm mươi** hoặc **một phẩy hai năm không** tùy vùng. Không thay `,` thành `.` hoặc xóa dấu phẩy trước khi biết locale và ý nghĩa của nguồn. Nếu contract cho phép nhiều locale, xây bộ chuyển đổi **theo nguồn và phiên bản** với các ca kiểm thử đối chứng.

Không dùng `double` cho phép đối soát tiền khi cần chính xác theo chữ số thập phân; ưu tiên `BigDecimal` ở Java và `numeric` ở PostgreSQL, kèm quy tắc đơn vị/scale/rounding đã thống nhất.

### 6.3. Ngày và timestamp: parse đúng chưa đủ

`"2026-02-30"` có đúng khuôn nhưng sai lịch; `"2024-02-29"` là một ngày hợp lệ. `"2026/12/01"` có thể hợp lệ đối với nguồn dùng dấu `/`, nhưng không đạt **contract ISO** của ví dụ. `"2026-12-11"` là ngày tồn tại nhưng có thể vượt **ngày nghiệp vụ** `2026-12-10` và bị `DOMAIN_FAIL`.

Phân biệt:

- **Ngày nghiệp vụ (`LocalDate`/`date`):** không tự chứa múi giờ hay giờ trong ngày.
- **Thời điểm tuyệt đối (`Instant`/`timestamptz`):** cần một offset/múi giờ được quy định khi parse, không đoán từ môi trường máy chạy.
- **Giờ địa phương:** có thể không tồn tại hoặc lặp lại vào lúc đổi giờ mùa hè ở một số khu vực; cần quy tắc timezone và resolver.

Nếu thiếu offset trong chuỗi thời điểm nhưng loại dữ liệu đích là thời điểm tuyệt đối, **không tự gán UTC** trừ khi hợp đồng nói rõ dữ liệu nguồn luôn là UTC. Với dữ liệu timestamp, cần kiểm tra cả **độ chính xác thời gian**, **định dạng** và **SLA** riêng.

### 6.4. Boolean: không để parser nuốt lỗi

Một số thư viện tiện dụng diễn giải nhiều chuỗi như false hoặc truthy/falsy mà không báo lỗi. Ví dụ, Java `Boolean.parseBoolean("abc")` trả `false`, và `Boolean.parseBoolean(null)` cũng trả `false`. Điều đó đánh đồng giá trị sai và sự phủ định hợp lệ.

Với contract chỉ nhận `true`/`false`, hãy kiểm tra từ điển đã cho phép **trước** khi chuyển. `"false"` là `PASS` với giá trị `false`; `"0"` và `"yes"` là `FORMAT_FAIL` cho đến khi nghiệp vụ mở rộng contract.

## 7. Java 17: một bộ parser trả về cả giá trị và nguyên nhân

Ví dụ sau không sử dụng ngoại lệ để điều khiển luồng dữ liệu bình thường; nó kiểm tra cú pháp và miền trước khi xây giá trị typed. Phần ngày dùng `LocalDate` cùng `ResolverStyle.STRICT`. Cách chuẩn hóa loại **duy nhất space ASCII `U+0020` ở hai biên** để tương ứng với hợp đồng và `BTRIM` mặc định trong SQL.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;
import java.util.regex.Pattern;

public final class SafeTypeValidator {
    public enum Code {
        OK, MISSING, FORMAT_FAIL, INVALID_CALENDAR_DATE, DOMAIN_FAIL
    }

    public record Result<T>(T value, Code code) {
        public boolean passed() {
            return code == Code.OK;
        }
    }

    private static final Pattern QUANTITY =
        Pattern.compile("[1-9][0-9]{0,5}");
    private static final Pattern AMOUNT =
        Pattern.compile("(?:0|[1-9][0-9]{0,9})(?:\\.[0-9]{1,2})?");
    private static final Pattern DATE =
        Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");

    private static final DateTimeFormatter ISO_DATE =
        DateTimeFormatter.ISO_LOCAL_DATE
            .withResolverStyle(ResolverStyle.STRICT);
    private static final BigDecimal MAX_AMOUNT =
        new BigDecimal("1000000000");

    private static String normalizeAsciiSpaces(String raw) {
        if (raw == null) return null;
        int start = 0;
        int end = raw.length();
        while (start < end && raw.charAt(start) == ' ') start++;
        while (end > start && raw.charAt(end - 1) == ' ') end--;
        String candidate = raw.substring(start, end);
        return candidate.isEmpty() ? null : candidate;
    }

    public static Result<Integer> quantity(String raw) {
        String s = normalizeAsciiSpaces(raw);
        if (s == null) return new Result<>(null, Code.MISSING);
        if (!QUANTITY.matcher(s).matches()) {
            return new Result<>(null, Code.FORMAT_FAIL);
        }
        // Regex giới hạn tối đa sáu chữ số, Integer.parseInt không tràn.
        int value = Integer.parseInt(s);
        if (value > 100000) {
            return new Result<>(value, Code.DOMAIN_FAIL);
        }
        return new Result<>(value, Code.OK);
    }

    public static Result<BigDecimal> amount(String raw) {
        String s = normalizeAsciiSpaces(raw);
        if (s == null) return new Result<>(null, Code.MISSING);
        if (!AMOUNT.matcher(s).matches()) {
            return new Result<>(null, Code.FORMAT_FAIL);
        }
        BigDecimal value = new BigDecimal(s).setScale(2);
        if (value.compareTo(MAX_AMOUNT) > 0) {
            return new Result<>(value, Code.DOMAIN_FAIL);
        }
        return new Result<>(value, Code.OK);
    }

    public static Result<LocalDate> orderDate(
        String raw, LocalDate businessDate
    ) {
        if (businessDate == null) {
            throw new IllegalArgumentException(
                "Business date must be fixed for the evaluation run");
        }
        String s = normalizeAsciiSpaces(raw);
        if (s == null) return new Result<>(null, Code.MISSING);
        if (!DATE.matcher(s).matches()) {
            return new Result<>(null, Code.FORMAT_FAIL);
        }
        final LocalDate value;
        try {
            value = LocalDate.parse(s, ISO_DATE);
        } catch (DateTimeParseException ex) {
            return new Result<>(null, Code.INVALID_CALENDAR_DATE);
        }
        if (value.isBefore(LocalDate.of(2020, 1, 1))
                || value.isAfter(businessDate)) {
            return new Result<>(value, Code.DOMAIN_FAIL);
        }
        return new Result<>(value, Code.OK);
    }

    public static Result<Boolean> active(String raw) {
        String s = normalizeAsciiSpaces(raw);
        if (s == null) return new Result<>(null, Code.MISSING);
        switch (s.toLowerCase(Locale.ROOT)) {
            case "true":
                return new Result<>(true, Code.OK);
            case "false":
                return new Result<>(false, Code.OK);
            default:
                return new Result<>(null, Code.FORMAT_FAIL);
        }
    }
}
```

### Cách dùng và kết quả

```java
import java.time.LocalDate;

class Demo {
    public static void main(String[] args) {
        LocalDate businessDate = LocalDate.of(2026, 12, 10);

        System.out.println(
            SafeTypeValidator.quantity(" 4 ").code());  // OK
        System.out.println(
            SafeTypeValidator.quantity("05").code());   // FORMAT_FAIL
        System.out.println(
            SafeTypeValidator.amount("12.345").code()); // FORMAT_FAIL
        System.out.println(
            SafeTypeValidator.orderDate(
                "2026-02-30", businessDate).code());     // INVALID_CALENDAR_DATE
        System.out.println(
            SafeTypeValidator.active("false").value()); // false, hợp lệ
        System.out.println(
            SafeTypeValidator.active("yes").code());    // FORMAT_FAIL
    }
}
```

Java `BigDecimal.setScale(2)` trong ví dụ chỉ **bổ sung số 0** vào phần thập phân vì regex đã bảo đảm giá trị có tối đa hai chữ số lẻ, nên không cần làm tròn. Nếu đổi regex để nhận nhiều chữ số lẻ, phải chọn rõ chính sách **từ chối**, **làm tròn đã được duyệt** hoặc **giữ scale**, không giữ nguyên thao tác mà không kiểm thử.

Ví dụ ném ngoại lệ khi **thiếu cấu hình bắt buộc `businessDate`**, vì đó là lỗi môi trường/rule execution, không phải lỗi giá trị `order_date_text`. Trong một pipeline thực, nên đánh dấu lượt kiểm tra là `NOT_EVALUATED`, thông báo owner và không chứng nhận batch; không chuyển ngoại lệ kỹ thuật thành `FORMAT_FAIL` của dữ liệu nguồn.

### Cần nhất quán SQL và Java

SQL và Java ở ví dụ có chung quy tắc cắt space ASCII ở biên, regex số nguyên, scale tiền, giới hạn số lượng, giới hạn số tiền và ngày nghiệp vụ. Khi đưa vào sản xuất, cần một bộ **golden test cases** chạy trên cả hai phiên bản. Không giả định rằng:

- `String.trim()`, `String.strip()` và PostgreSQL `BTRIM()` xử lý cùng mọi loại whitespace;
- parser boolean mặc định của thư viện luôn nghiêm ngặt;
- phép ép số tự động của PostgreSQL/JDBC giống hệt `BigDecimal`;
- timezone hoặc locale mặc định trên máy chạy là hợp đồng của dữ liệu.

Đặc biệt, trong JDBC, đọc cột SQL `NULL` qua một số getter kiểu nguyên thủy có thể cho giá trị mặc định; sau `ResultSet.getInt(...)` cần dùng `wasNull()` nếu cần phân biệt `NULL` với số 0, hoặc lấy kiểu đối tượng theo API thích hợp.

## 8. Đo kết quả và độ bao phủ theo đúng mẫu số

Một kiểm tra chuyển đổi cần công bố rõ **số đầu vào**, **số thiếu**, **số đúng cú pháp**, **số parse thành công**, **số đạt miền nghiệp vụ**. Đừng lấy tỷ lệ parse thành công rồi gọi ngay là tỷ lệ *đúng dữ liệu*: accuracy cần đối soát thực tế.

Hai tỷ lệ thường gặp:

\[
\text{Parse Success Among Present}(\%) =
100\times\frac{\text{số giá trị parse an toàn}}
{\text{số giá trị hiện diện thuộc phạm vi phải parse}}
\]

\[
\text{Usable Rate Among Required}(\%) =
100\times\frac{\text{số giá trị đạt kiểu và miền nghiệp vụ}}
{\text{số giá trị bắt buộc phải có trong population}}
\]

Nếu cả bốn trường đều bắt buộc ở mọi dòng thì **mẫu số của mỗi rule** bằng số dòng đầu vào. `COUNT(field)` **không phải** mẫu số đó: nó bỏ qua `NULL` nhưng vẫn đếm chuỗi rỗng. Nếu một rule chỉ áp dụng cho giao dịch đặc thù, phải xác định `applicable_when` trước khi tính.

Với bảng kết quả `dq_validity_results` có grain duy nhất `(run_id, ingest_row_id, rule_id, rule_version)`, một dòng mỗi quy tắc đã đánh giá, có `outcome` và `reason_code`:

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE outcome IN ('PASS', 'FAIL')
    ) AS evaluated_checks,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed_checks,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed_checks,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL' AND reason_code = 'MISSING'
    ) AS missing_values,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL' AND reason_code = 'FORMAT_FAIL'
    ) AS format_failures,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL' AND reason_code = 'DOMAIN_FAIL'
    ) AS domain_failures,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'PASS')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS rule_pass_rate_pct
FROM dq_validity_results
WHERE run_id = :run_id AND rule_version = :rule_version
GROUP BY rule_id
ORDER BY rule_id;
```

**Cảnh báo quan trọng:** truy vấn này đo **tỷ lệ trên các lượt đã có kết quả**, chưa biết có thiếu bản ghi hoặc rule kỳ vọng hay không. Để xác nhận coverage, đối chiếu `dq_run_rows` và tập expected checks với kết quả thực, bao gồm các lượt không có hàng kết quả. `NOT_APPLICABLE` không được tính thành PASS; `NOT_EVALUATED` và lượt bị thiếu phải hiện diện trong chỉ số độ bao phủ.

Tương tự, **record error rate** = số `ingest_row_id` có ít nhất một `FAIL` / tổng dòng trong batch, không phải tổng số lượt `FAIL` / số dòng. Khi một dòng sai cả ngày, số tiền và boolean, nó vẫn là **một bản ghi bị ảnh hưởng** nhưng **ba phép kiểm tra thất bại**.

## 9. Giám sát pipeline và xử lý bản ghi chuyển đổi lỗi

Một pipeline an toàn có thể vận hành theo luồng:

```mermaid
flowchart LR
    A["Raw: giữ nguyên chuỗi + source"] --> B["Data profiling: độ dài, ký tự, kiểu dự đoán"]
    B --> C["Xác định contract, locale và version"]
    C --> D["Parse an toàn + reason_code"]
    D -->|PASS| E["Bảng typed/curated"]
    D -->|FAIL| F["Quarantine + nguyên nhân"]
    D -->|NOT_EVALUATED| G["Sự cố rule/config/job"]
    F --> H["Sửa nguồn / mapping được phê duyệt"]
    H --> I["Replay idempotent"]
    I --> D
    E --> J["Metrics + giám sát freshness"]
    F --> J
    G --> J
```

### Phân biệt nguyên nhân để xử lý đúng

| Vấn đề | Hành động hợp lý | Không nên làm |
|---|---|---|
| `amount_text = "1,250.00"` từ nguồn có contract dấu chấm | Xác minh locale và nâng cấp parser có phiên bản nếu thật sự được phép. | Tự xóa mọi dấu phẩy trong số tiền. |
| `amount_text = "abc"` | Cách ly dòng, thông báo nguồn và giữ mã `FORMAT_FAIL`. | Chuyển thành 0 để downstream không lỗi. |
| `order_date_text = "2026-02-30"` | Ghi `INVALID_CALENDAR_DATE`, yêu cầu nguồn xác minh ngày. | “Sửa” thành 01/03 mà không có bằng chứng. |
| `quantity_text = "05"` | Ghi lỗi biểu diễn theo contract; xem có cho phép số 0 đầu không. | Âm thầm sửa nếu định danh hoặc ngữ nghĩa chưa rõ. |
| Rule yêu cầu nguồn tham chiếu nhưng danh mục bị lỗi | Ghi `NOT_EVALUATED`, cảnh báo owner cấu hình. | Gán mọi dòng là dữ liệu không hợp lệ. |
| Toàn bộ batch chưa đến | Kiểm tra SLA/manifest và job ingestion. | Báo 100% hợp lệ do không có dòng lỗi. |

**Dấu vết tối thiểu** của một lỗi: `dataset_id`, `batch_id`, `ingest_row_id`, `source_system`, `field_name`, `raw_value_reference`, `target_type`, `rule_id`, `rule_version`, `outcome`, `reason_code`, `checked_at` và owner. Trường nhạy cảm cần che hoặc chỉ lưu tham chiếu an toàn, không ghi dữ liệu cá nhân nguyên văn vào hệ thống cảnh báo công cộng.

Các dấu hiệu bất thường cần theo dõi theo nguồn, loại đơn, sản phẩm, khu vực và thời gian:

- Đột ngột tăng tỷ lệ `FORMAT_FAIL` sau khi đối tác cập nhật định dạng tiền.
- Tỷ lệ ngày sai lịch tăng ở các file xuất thủ công.
- Dữ liệu parse thành công nhưng `DOMAIN_FAIL` tăng, cho thấy thay đổi nghiệp vụ hoặc lỗi nguồn.
- Một nhóm dữ liệu có `0` dòng; số lỗi bằng 0 không chứng minh nhóm đó đạt.
- Rule mới có ít `FAIL` hơn nhưng nhiều `NOT_EVALUATED` hơn, tức coverage giảm.

Khi phát hiện sự cố, báo cả **số dòng bị ảnh hưởng, số lượt kiểm tra lỗi, tử số/mẫu số, phiên bản rule và SLA**. Với batch lớn, ưu tiên quarantine theo dòng hoặc partition liên quan thay vì dừng mọi dữ liệu không liên quan; nhưng dữ liệu tài chính trọng yếu có thể cần chặn publish cho đến khi đối soát.

## 10. Bài thực hành: chuyển đổi an toàn cho một batch

Giả sử batch có **8 bản ghi**. Mỗi bản ghi bắt buộc có `quantity_text`, `amount_text`, `order_date_text` và `active_text`. Áp dụng contract mục 3; ngày nghiệp vụ được chốt là **2026-12-10**. Các dấu cách ở `r8` là **space ASCII ở hai biên**.

| Dòng | quantity_text | amount_text | order_date_text | active_text |
|---|---|---|---|---|
| `r1` | `"3"` | `"1250.50"` | `"2026-12-01"` | `"true"` |
| `r2` | `"0"` | `"12.345"` | `"2026-02-30"` | `"yes"` |
| `r3` | SQL `NULL` | `"0"` | `"2026-11-30"` | `"false"` |
| `r4` | `"5"` | `"1,250.00"` | `"2026/12/01"` | `"TRUE"` |
| `r5` | `"999999"` | `"9999999999.99"` | `"2019-12-31"` | `"false"` |
| `r6` | `"05"` | `"10.00"` | `"2026-12-10"` | `"false"` |
| `r7` | `"10"` | SQL `NULL` | `"2026-12-11"` | `"1"` |
| `r8` | `" 4 "` | `"100"` | `"2026-12-09"` | `"true"` |

**Yêu cầu:**

1. Với mỗi ô, gắn mã `OK`, `MISSING`, `FORMAT_FAIL`, `INVALID_CALENDAR_DATE` hoặc `DOMAIN_FAIL`. Giải thích vì sao `"05"` chuyển thành 5 được ở một parser thông thường nhưng vẫn không đạt contract.
2. Tính **record error rate** trên 8 dòng và **check failure rate** trên 4 rule bắt buộc, với giả định mọi lượt đều thực thi xong.
3. Tính số lỗi `MISSING`, `FORMAT_FAIL`, `INVALID_CALENDAR_DATE` và `DOMAIN_FAIL` theo từng loại, rồi kiểm tra tổng khớp số lượt `FAIL`.
4. Viết SQL dùng `CASE` + regex để chỉ CAST `quantity_text` nếu có thể biểu diễn an toàn trong `integer`. So sánh với cách CAST trực tiếp cả cột.
5. Viết Java dùng `BigDecimal` cho tiền và `LocalDate` cho ngày. Nêu vì sao `Boolean.parseBoolean("yes")` không thích hợp với contract này.
6. Giả sử nguồn `PARTNER` bắt đầu gửi `"1.250,50"`; đề xuất cách khảo sát tỷ lệ lỗi theo nguồn, xác nhận locale và thay đổi rule có phiên bản mà không làm sai số tiền lịch sử.
7. Giả sử không có bản ghi nào đến từ nguồn `POS` dù lịch dự kiến 500 đơn: giải thích vì sao kiểm tra kiểu trên các dòng nhận được không thể phát hiện vấn đề này và thiết kế rule cấp batch.

### Kết quả đối chiếu

| Dòng | quantity | amount | date | active | Số lượt FAIL |
|---|---|---|---|---|---:|
| `r1` | OK | OK | OK | OK | 0 |
| `r2` | FORMAT_FAIL | FORMAT_FAIL | INVALID_CALENDAR_DATE | FORMAT_FAIL | 4 |
| `r3` | MISSING | OK | OK | OK | 1 |
| `r4` | OK | FORMAT_FAIL | FORMAT_FAIL | OK | 2 |
| `r5` | DOMAIN_FAIL | DOMAIN_FAIL | DOMAIN_FAIL | OK | 3 |
| `r6` | FORMAT_FAIL | OK | OK | OK | 1 |
| `r7` | OK | MISSING | DOMAIN_FAIL | FORMAT_FAIL | 3 |
| `r8` | OK | OK | OK | OK | 0 |

Có **6/8 dòng** chứa ít nhất một lỗi, nên **record error rate = 75%**. Bốn rule chạy trên 8 dòng tạo **32 lượt kiểm tra**, trong đó có **14 lượt FAIL**, do đó **check failure rate = 14/32 = 43,75%**. Số lượt PASS = 18.

Theo mã nguyên nhân: **MISSING = 2** (`r3.quantity`, `r7.amount`); **FORMAT_FAIL = 7** (`r2` có 3, `r4` có 2, `r6` có 1, `r7` có 1); **INVALID_CALENDAR_DATE = 1** (`r2.date`); **DOMAIN_FAIL = 4** (`r5` có 3, `r7.date` có 1). Tổng `2 + 7 + 1 + 4 = 14`, khớp số lượt FAIL. `"false"` ở `r3`, `r5` và `r6` vẫn là boolean hợp lệ, không phải giá trị thiếu.

## 11. Checklist chuyển đổi kiểu an toàn trong thực tế

1. **Chọn kiểu logic trước:** trường là định danh, số đo, tiền, ngày hay thời điểm tuyệt đối? Không parse mã có số 0 đầu thành số.
2. **Chốt hợp đồng nguồn:** cú pháp/locale, whitespace, đơn vị, precision, scale, ngày nghiệp vụ và quy tắc miền.
3. **Phân biệt thiếu và sai:** ghi `MISSING`, `FORMAT_FAIL`, `TYPE_RANGE_FAIL`, `INVALID_CALENDAR_DATE`, `DOMAIN_FAIL` thay vì âm thầm mặc định.
4. **Parse có rào chắn:** giới hạn số chữ số trước CAST, parse ngày nghiêm ngặt, xác minh boolean thuộc từ điển được phép và tránh làm tròn ngoài contract.
5. **Giữ cả raw và typed:** lưu giá trị gốc, kết quả có kiểu nếu hợp lệ, `reason_code`, dòng nguồn, run và phiên bản rule.
6. **Đo đúng mẫu số:** theo dõi số dòng đầu vào, số dòng lỗi, lượt kiểm tra thất bại, các rule chưa đánh giá và batch/nguồn vắng mặt.
7. **Kiểm thử SQL/Java đồng nhất:** dùng ca biên, null/empty, Unicode, locale, overflow, số 0 đầu, ngày nhuận và timestamp lệch múi giờ.
8. **Quyết định vận hành:** quarantine, cảnh báo, quality gate, owner, replay idempotent và giám sát thay đổi phân phối theo nguồn/sản phẩm/khu vực.

**Ghi nhớ:** Kiểm tra kiểu dữ liệu đúng cách không phải là cố gắng biến mọi chuỗi thành một giá trị nào đó. Mục tiêu là **chỉ chuyển khi có căn cứ chắc chắn rằng giá trị phù hợp với kiểu đích và hợp đồng nghiệp vụ; nếu không, giữ nguyên bằng chứng, phân loại lỗi và xử lý có kiểm soát**. Đó là nền tảng của tính hợp lệ dữ liệu trong pipeline SQL/Java đáng tin cậy.
