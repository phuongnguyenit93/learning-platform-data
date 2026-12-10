# Khảo sát độ dài, mẫu ký tự và khả năng chuyển đổi kiểu

## 1. Vị trí của bài học trong Data Profiling

Trong các hệ thống thu thập dữ liệu, không phải trường nào cũng đến dưới đúng kiểu cần dùng. File CSV có thể đưa số tiền, mã khách hàng và ngày giao dịch dưới dạng chuỗi; API đối tác có thể gửi số điện thoại chứa khoảng trắng; hệ thống cũ lưu ngày theo `DD/MM/YYYY`, hệ thống mới dùng `YYYY-MM-DD`. Một cột khai báo là `TEXT` không bảo đảm các giá trị trong đó có cấu trúc thống nhất.

**Data profiling** là bước khảo sát tập dữ liệu để hiểu hình dạng, phân phối và dấu hiệu lỗi trước khi xác lập hoặc điều chỉnh quy tắc chất lượng. Ba phép khảo sát nền tảng đối với trường văn bản là:

1. **Độ dài (length):** có bao nhiêu ký tự hoặc byte; giá trị có nằm trong khoảng dự kiến không?
2. **Mẫu ký tự (character pattern):** giá trị chứa chữ, số, dấu phân cách, ký tự đặc biệt hay ký tự không mong muốn nào; có khớp cấu trúc quy định không?
3. **Khả năng chuyển đổi kiểu (type convertibility):** chuỗi có chuyển **an toàn, xác định được** thành số, ngày, thời gian hoặc kiểu đích khác không?

Ba phép khảo sát này chủ yếu cung cấp bằng chứng cho chiều **hợp lệ (validity)** và một phần **đầy đủ (completeness)** của Data Quality. Chúng cũng hỗ trợ phát hiện vấn đề **nhất quán (consistency)** khi nguồn khác nhau dùng cách biểu diễn khác nhau. Tuy nhiên, một giá trị đúng độ dài, đúng regex và parse được vẫn có thể **không chính xác (accuracy)** so với thực tế, **bị trùng (uniqueness)** hoặc **đến muộn (timeliness)**. Vì vậy, profiling cần được đặt trong hệ thống chất lượng dữ liệu toàn diện gồm sáu chiều, không thay thế việc đối soát và giám sát pipeline.

Ví dụ xuyên suốt bài: nền tảng nhận dữ liệu khách hàng và giao dịch từ `WEB`, `POS`, `PARTNER`. Dữ liệu ban đầu được lưu vào `raw_customer_feed`; trong đó `customer_id_text`, `phone_text`, `amount_text` và `event_date_text` đều là chuỗi. Nhiệm vụ của chúng ta là nhận ra định dạng nào thực sự xuất hiện và đo khả năng chuyển đổi, trước khi đưa bản ghi sang bảng chuẩn hóa để phục vụ SQL, Java, BI và báo cáo.

### Kết quả học tập

Sau bài học, người học có thể: chọn đúng đơn vị đo độ dài; khảo sát phân phối độ dài và lớp ký tự; viết biểu thức SQL tìm các mẫu không hợp lệ; kiểm tra chuyển đổi số/ngày mà không làm hỏng cả batch; phân biệt giá trị thiếu, không chuyển đổi được và sai quy tắc nghiệp vụ; ghi metrics và định tuyến các bản ghi lỗi vào xử lý có kiểm soát.

## 2. Khảo sát độ dài: ký tự, byte và đơn vị hiển thị

Khi yêu cầu “mã khách hàng tối đa 20 ký tự”, phải xác định chính xác **ký tự** theo nghĩa nào. Các hệ thống thường có ba cách đo khác nhau:

| Đơn vị | Ý nghĩa | Tình huống cần dùng |
|---|---|---|
| **Byte** | Số byte khi mã hóa, thường là UTF-8. | Giới hạn payload, kích thước file, trường có giới hạn byte trong giao thức. |
| **Điểm mã Unicode (code point)** | Đơn vị ký tự Unicode logic. | Phần lớn quy tắc độ dài dữ liệu văn bản, nhưng chưa trùng với “ký tự nhìn thấy”. |
| **Cụm ký tự hiển thị (grapheme cluster)** | Một ký tự người dùng nhìn thấy, có thể gồm nhiều code point. | Giới hạn tên hiển thị và kiểm tra độ dài trong giao diện người dùng. |

Ví dụ chuỗi `A😀` có **2 code point**, **3 đơn vị UTF-16** (Java `String.length()`) và **5 byte UTF-8**. Hai biểu diễn `é` (một code point) và `e◌́` (chữ `e` + dấu kết hợp, hai code point) có thể hiển thị như cùng một ký tự. Nếu muốn so sánh chuỗi theo hình thức thống nhất, cân nhắc chuẩn hóa Unicode **NFC** theo contract; không được âm thầm xóa dấu trong tên người hay dữ liệu định danh.

Với PostgreSQL:

```sql
SELECT
    char_length('A😀') AS characters,     -- 2
    octet_length('A😀') AS utf8_bytes;    -- 5 với UTF-8
```

Trong Java 17:

```java
String text = "A😀";
System.out.println(text.length());                      // 3 đơn vị UTF-16
System.out.println(text.codePointCount(0, text.length())); // 2 code point
System.out.println(text.getBytes(java.nio.charset.StandardCharsets.UTF_8).length); // 5 byte
```

**Độ dài sau chuẩn hóa** và **độ dài nguyên bản** đều có giá trị: mã `" C002 "` dài 6 ký tự trước khi loại hai dấu cách biên, nhưng còn 4 ký tự sau đó. Nếu chỉ lưu giá trị đã làm sạch, nhóm phân tích sẽ không thấy nguồn nào liên tục gửi khoảng trắng thừa.

### Các chỉ số nên thu thập

- Số dòng có giá trị `NULL`; số dòng là chuỗi rỗng `''`; số dòng chỉ có dấu cách hoặc whitespace.
- Độ dài nhỏ nhất, lớn nhất, trung bình và các phân vị (p50, p95, p99); số dòng vượt ngưỡng.
- Phân phối theo khoảng, chẳng hạn `0`, `1–4`, `5–10`, `11–20`, `>20` ký tự.
- Chênh lệch độ dài trước và sau xử lý khoảng trắng, chuẩn hóa Unicode hoặc mapping.
- Độ dài theo `source_system`, `batch_id` và thời điểm để thấy thay đổi sau một bản phát hành nguồn.

Ví dụ với `customer_id_text`, contract yêu cầu **4–20 code point sau chuẩn hóa khoảng trắng biên**. Cần đo riêng tỷ lệ thiếu, tỷ lệ hiện diện nhưng ngoài khoảng, và tỷ lệ bản ghi chứa dấu cách biên. Trong PostgreSQL, `BTRIM(text)` mặc định loại ký tự khoảng trắng thông thường ở đầu/cuối theo cách triển khai hàm; **không nên giả định đã chuẩn hóa mọi loại whitespace Unicode**. Muốn xử lý dấu cách không ngắt (NBSP) hoặc tab, phải có quy tắc rõ ràng và kiểm thử theo nguồn.

## 3. SQL khảo sát phân phối độ dài

Giả sử đã có bảng:

| Cột | Kiểu ví dụ | Ý nghĩa |
|---|---|---|
| `batch_id` | `text` | Batch được kiểm tra. |
| `source_system` | `text` | Hệ thống phát sinh. |
| `record_id` | `text` | Mã truy vết dòng nhận. |
| `customer_id_text` | `text` | Mã khách hàng nguyên bản. |
| `email_text` | `text` | Email nguyên bản. |
| `phone_text` | `text` | Số liên hệ nguyên bản. |
| `amount_text` | `text` | Số tiền ở dạng chuỗi. |
| `event_date_text` | `text` | Ngày nghiệp vụ ở dạng chuỗi. |

Đơn vị quan sát của ví dụ: **một bản ghi của một lần nhận (ingestion record)**. `record_id` phục vụ truy vết; bản ghi gửi lại có thể xuất hiện nhiều lần và cần đánh giá duy nhất theo khóa nghiệp vụ trong bước khác.

Đo độ dài theo từng nguồn, đồng thời giữ nhóm thiếu nguồn:

```sql
WITH scoped AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        customer_id_text,
        NULLIF(BTRIM(customer_id_text), '') AS customer_id_norm
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
)
SELECT
    source_group,
    COUNT(*) AS rows_checked,
    COUNT(*) FILTER (WHERE customer_id_text IS NULL) AS null_count,
    COUNT(*) FILTER (WHERE customer_id_text = '') AS empty_count,
    COUNT(*) FILTER (
        WHERE customer_id_text IS NOT NULL AND customer_id_norm IS NULL
    ) AS blank_count,
    COUNT(*) FILTER (WHERE customer_id_norm IS NOT NULL) AS present_count,
    MIN(char_length(customer_id_norm)) AS min_length,
    MAX(char_length(customer_id_norm)) AS max_length,
    ROUND(AVG(char_length(customer_id_norm)), 2) AS avg_length,
    COUNT(*) FILTER (
        WHERE customer_id_norm IS NOT NULL
          AND char_length(customer_id_norm) NOT BETWEEN 4 AND 20
    ) AS out_of_range_count,
    COUNT(*) FILTER (
        WHERE customer_id_text IS NOT NULL
          AND customer_id_text <> BTRIM(customer_id_text)
    ) AS trim_changed_count
FROM scoped
GROUP BY source_group
ORDER BY source_group;
```

Ở đây `null_count`, `empty_count` và `blank_count` mô tả những hiện tượng khác nhau; `blank_count` **bao gồm** chuỗi rỗng, do đó không cộng các cột này để ra tổng thiếu. Nếu cần chỉ số tổng thiếu, dùng:

```sql
COUNT(*) FILTER (WHERE customer_id_norm IS NULL) AS missing_count
```

Trong tập dữ liệu rỗng, `GROUP BY` không trả dòng nào. Job cần kiểm tra **batch có đến đúng lịch và đủ số lượng dự kiến hay không** bằng manifest hoặc lịch ingestion; “không có dòng lỗi” không đồng nghĩa “đạt chất lượng”.

Để xem phân phối, có thể dùng nhóm độ dài:

```sql
WITH lengths AS (
    SELECT
        source_system,
        NULLIF(BTRIM(customer_id_text), '') AS normalized_value
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
)
SELECT
    COALESCE(source_system, 'UNKNOWN_SOURCE') AS source_group,
    CASE
        WHEN normalized_value IS NULL THEN 'MISSING'
        WHEN char_length(normalized_value) <= 4 THEN '01-04'
        WHEN char_length(normalized_value) <= 10 THEN '05-10'
        WHEN char_length(normalized_value) <= 20 THEN '11-20'
        ELSE 'GT-20'
    END AS length_bucket,
    COUNT(*) AS row_count
FROM lengths
GROUP BY 1, 2
ORDER BY 1, 2;
```

Nếu mã nguồn đôi khi là chuỗi rỗng hoặc chỉ chứa khoảng trắng, hãy chuẩn hóa `source_system` cùng cách ở truy vấn đầu để không sinh các nhóm “trống” khác nhau. Chọn khoảng độ dài theo dữ liệu thực tế; phân phối có thể mang nhiều đỉnh hợp lệ nếu một nguồn có mã định danh 8 ký tự và nguồn khác có 16 ký tự.

## 4. Khảo sát mẫu ký tự: từ “trông giống” tới quy tắc kiểm tra

Mẫu ký tự giúp phát hiện dữ liệu lẫn định dạng: số điện thoại có dấu `+`, khoảng trắng hoặc dấu gạch; mã khách hàng lẫn chữ thường; email chứa dấu cách; mã bưu chính mất số 0 đầu; hoặc dấu phân cách thập phân khác nhau giữa các nguồn.

### Bốn lớp khảo sát

| Lớp | Mục tiêu | Minh họa |
|---|---|---|
| **Thống kê lớp ký tự** | Đếm chuỗi chỉ có số, chữ-số, có dấu/khoảng trắng. | `C001`, `c001`, `C-001`, ` C001 `. |
| **Cấu trúc (shape)** | Gom giá trị theo dạng khái quát như `LDDD`. | `A123` và `B456` cùng dạng một chữ + ba số. |
| **Regex theo contract** | Xác định hàng có đúng khuôn chuẩn. | `^[A-Z][0-9]{3,8}$` cho mã khách hàng ví dụ. |
| **Kiểm tra ngữ nghĩa** | Xác định giá trị có thực sự được phép. | Mã khách hàng có tồn tại, số điện thoại có thuộc danh mục hợp lệ. |

Trong regex:

- `^` và `$` là neo đầu/cuối chuỗi; khi cần khớp **toàn bộ giá trị**, không nên dùng regex không có neo.
- `[A-Z]` cho một chữ cái Latin viết hoa ASCII; `[0-9]{3,8}` cho 3–8 chữ số ASCII.
- `[+-]?` là một dấu tùy chọn; `\.` là dấu chấm **theo nghĩa ký tự**, khác với `.` khớp phần lớn ký tự bất kỳ.
- `\s` hoặc `\w` có thể có cách hiểu khác theo ngôn ngữ/công cụ; với dữ liệu liên hệ quốc tế, hãy xác định rõ quy tắc Unicode và miền ký tự.

Không có một regex ngắn nào đủ để chứng minh email hay số điện thoại **tồn tại** hoặc **liên hệ được**. Chẳng hạn `name@example.com` có thể đúng cấu trúc nhưng hộp thư không tồn tại; số điện thoại đúng 10 chữ số có thể là số không được cấp phát. Tránh đánh đồng **pattern validity** với accuracy.

### SQL kiểm tra mẫu và tìm định dạng lạ

Ví dụ contract tạm thời cho nguồn nội bộ:

- `customer_id_text` sau loại khoảng trắng biên có dạng một chữ hoa ASCII, tiếp theo 3–8 chữ số.
- `phone_text` sau loại khoảng trắng biên có dạng 10 chữ số, bắt đầu bằng `0`. Quy tắc này **chỉ dùng để minh họa** và không bao quát định dạng điện thoại quốc tế.
- `email_text` được khảo sát **dấu hiệu** có một phần trước và sau `@` và có dấu chấm ở phần tên miền; không xem đây là bộ xác thực email đầy đủ.

```sql
WITH norm AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        NULLIF(BTRIM(customer_id_text), '') AS customer_id_norm,
        NULLIF(BTRIM(phone_text), '') AS phone_norm,
        NULLIF(BTRIM(email_text), '') AS email_norm
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
)
SELECT
    source_group,
    COUNT(*) AS rows_checked,
    COUNT(*) FILTER (
        WHERE customer_id_norm IS NOT NULL
          AND customer_id_norm !~ '^[A-Z][0-9]{3,8}$'
    ) AS customer_id_pattern_fail,
    COUNT(*) FILTER (
        WHERE phone_norm IS NOT NULL
          AND phone_norm !~ '^0[0-9]{9}$'
    ) AS phone_pattern_fail,
    COUNT(*) FILTER (
        WHERE email_norm IS NOT NULL
          AND email_norm !~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'
    ) AS email_shape_fail
FROM norm
GROUP BY source_group;
```

**Chú ý mẫu số:** ba cột `*_pattern_fail` chỉ đếm các giá trị **có mặt** nhưng lệch cấu trúc; null/blank cần báo cáo bằng chỉ số completeness riêng. Khi đo **pass rate trên mọi dòng bắt buộc có giá trị**, hàng thiếu phải được tính là **không đạt**; không được lấy số đúng mẫu chia cho số có mặt rồi gắn nhãn “tỷ lệ hợp lệ của toàn bộ nguồn”.

Một cách khám phá dữ liệu mà không khóa ngay vào regex nghiệp vụ là phân nhóm theo mẫu độ dài và các dấu hiệu:

```sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
        AS source_group,
    CASE
        WHEN amount_text IS NULL OR BTRIM(amount_text) = ''
            THEN 'MISSING'
        WHEN BTRIM(amount_text) ~ '^[0-9]+$'
            THEN 'INTEGER_LIKE'
        WHEN BTRIM(amount_text) ~ '^[+-]?[0-9]+\.[0-9]+$'
            THEN 'DOT_DECIMAL'
        WHEN BTRIM(amount_text) ~ '^[0-9]+,[0-9]+$'
            THEN 'COMMA_DECIMAL_OR_SEPARATOR'
        ELSE 'OTHER'
    END AS observed_shape,
    COUNT(*) AS rows_seen
FROM raw_customer_feed
WHERE batch_id = :batch_id
GROUP BY 1, 2
ORDER BY 1, 2;
```

Chuỗi `1,250` có thể là **một nghìn hai trăm năm mươi** hoặc **một phẩy hai năm không**, tùy locale. Profiling chỉ nói rằng dấu phẩy xuất hiện; **không được tự đoán và thay dấu phẩy** trong dữ liệu tài chính khi chưa có contract theo nguồn.

## 5. Khả năng chuyển đổi kiểu khác với hợp lệ nghiệp vụ

Một chuỗi có thể **chuyển được** sang kiểu kỹ thuật nhưng vẫn sai với mục đích dùng. Ví dụ:

| Chuỗi nguồn | Chuyển đổi kỹ thuật | Kiểm tra nghiệp vụ |
|---|---|---|
| `"1250.00"` | Chuyển sang decimal theo quy ước dấu chấm. | Có thể hợp lệ nếu tiền không âm và đã chọn đơn vị. |
| `"-50.00"` | Chuyển sang decimal. | Có thể không hợp lệ với đơn bán thường; có thể hợp lệ nếu là hoàn tiền được định nghĩa rõ. |
| `"1,250.00"` | Không chuyển theo **khuôn số thuần dấu chấm** của ví dụ. | Cần xác định quy ước dấu phân tách hàng nghìn/locale. |
| `"12.345"` | Có thể chuyển thành số có 3 chữ số thập phân. | Không đáp ứng contract chỉ cho tối đa 2 chữ số thập phân. |
| `"2026-02-30"` | Khớp hình dạng `YYYY-MM-DD`. | Không phải ngày tồn tại; phải bị từ chối khi parse nghiêm ngặt. |
| `"2026/10/05"` | Có thể parse nếu có quy tắc format khác. | Không đạt contract yêu cầu ISO `YYYY-MM-DD`. |
| `"000123"` | Chuyển sang số nguyên được. | Nếu là mã định danh, chuyển số sẽ mất các số 0 đầu và có thể làm sai khóa. |

**Convertibility** gồm ít nhất ba kiểm tra độc lập:

1. **Cú pháp:** chuỗi có đúng biểu diễn được phép (dấu âm, dấu thập phân, chữ số, độ dài, định dạng ngày...)?
2. **Miền kiểu đích:** giá trị có nằm trong giới hạn của kiểu đích (ví dụ decimal với precision/scale đã quy định, ngày hợp lệ) không?
3. **Ngữ nghĩa nghiệp vụ:** số tiền có được âm không, ngày có quá xa trong tương lai không, định danh có nên được chuyển thành số không?

Khi đánh giá chuyển đổi, tách ít nhất ba trạng thái: **MISSING**, **PARSE_FAIL**, **PARSE_OK**. Sau đó mới xét **BUSINESS_RULE_FAIL** cho những giá trị đã parse được. Không biến lỗi parse thành `0` hoặc ngày mặc định; cách đó làm mất dấu vết và tạo số liệu chính xác giả.

### 5.1. Chuyển đổi số an toàn trong PostgreSQL

Không nên chạy trực tiếp:

```sql
-- Một giá trị 'abc' có thể làm cả câu lệnh thất bại.
SELECT amount_text::numeric(12,2)
FROM raw_customer_feed;
```

Trong ví dụ, contract chấp nhận dấu `+`/`-` tùy chọn, 1–9 chữ số ở phần nguyên, tối đa hai chữ số thập phân với dấu chấm. Regex giới hạn cả **số lượng chữ số** để phép ép sang `numeric(12,2)` không tràn precision. Việc chấp nhận số âm ở bước parse **không có nghĩa** số âm đạt quy tắc nghiệp vụ.

```sql
WITH norm AS (
    SELECT
        batch_id, source_system, record_id,
        NULLIF(BTRIM(amount_text), '') AS amount_norm
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
),
parsed AS (
    SELECT *,
           CASE
               WHEN amount_norm IS NULL THEN 'MISSING'
               WHEN amount_norm ~ '^[+-]?[0-9]{1,9}(\.[0-9]{1,2})?$'
                    THEN 'PARSE_OK'
               ELSE 'PARSE_FAIL'
           END AS parse_status
    FROM norm
)
SELECT
    batch_id, source_system, record_id, amount_norm, parse_status,
    CASE WHEN parse_status = 'PARSE_OK'
         THEN amount_norm::numeric(12,2)
         ELSE NULL END AS amount_value
FROM parsed;
```

Điểm cần lưu ý:

- `CASE` bảo vệ phép ép kiểu bằng điều kiện đã **giới hạn miền và độ dài số**, tránh lỗi thông thường do dữ liệu bẩn; thay đổi regex hoặc kiểu đích phải được kiểm tra lại đồng thời.
- `amount_norm = NULL` được ghi là `MISSING`, không phải số 0.
- `"1,250.00"` và `"12.345"` thành `PARSE_FAIL` theo **contract hiện tại**; nhóm nguồn phải xác nhận xem có bổ sung format hay không.
- Giá trị parse được nhưng nhỏ hơn 0 là **BUSINESS_RULE_FAIL** khi nghiệp vụ quy định tiền không âm; cần đo tỷ lệ này riêng.
- Trường tiền tệ nên dùng decimal chính xác, quy tắc làm tròn và `currency` nhất quán; không chuyển tiền tệ bằng cách loại ký hiệu `$`/`₫` tùy ý.

### 5.2. Chuyển đổi ngày nghiêm ngặt

Regex `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` chỉ phát hiện **hình dạng ngày**; nó vẫn chấp nhận `2026-02-30`. Với dữ liệu ngày tháng, phải parse thực sự.

Trong PostgreSQL có thể định nghĩa hàm chỉ phục vụ biểu diễn ngày ISO của contract. Ví dụ dành cho môi trường học tập/migration được kiểm soát:

```sql
CREATE OR REPLACE FUNCTION dq_try_iso_date(value_text text)
RETURNS date
LANGUAGE plpgsql
STABLE
STRICT
AS $$
BEGIN
    IF value_text !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN
        RETURN NULL;
    END IF;
    RETURN value_text::date;
EXCEPTION
    WHEN invalid_datetime_format OR datetime_field_overflow
        THEN RETURN NULL;
END;
$$;

-- Hàm trả NULL cho ngày không tồn tại hoặc sai dạng.
SELECT
    event_date_text,
    CASE
        WHEN NULLIF(BTRIM(event_date_text), '') IS NULL THEN 'MISSING'
        WHEN dq_try_iso_date(BTRIM(event_date_text)) IS NULL THEN 'PARSE_FAIL'
        ELSE 'PARSE_OK'
    END AS date_parse_status,
    dq_try_iso_date(BTRIM(event_date_text)) AS event_date
FROM raw_customer_feed
WHERE batch_id = :batch_id;
```

Hàm dùng phép ép `::date` sau khi đã kiểm tra khuôn và bắt các lỗi định dạng/ngày không tồn tại. Không nên coi `to_date` với định dạng cố định là bộ xác thực ngày nghiêm ngặt nếu chưa kiểm tra lại: một số cách chuyển đổi ngày có thể điều chỉnh/chuẩn hóa ngày sai. Đối với **timestamp**, cần phân biệt **thời điểm tuyệt đối**, **múi giờ** và **giờ địa phương**; ngày nghiệp vụ (date-only) không nên mặc nhiên xem là timestamp UTC.

## 6. Tổng hợp tỷ lệ chuyển đổi và ngưỡng chất lượng

Hai chỉ số thường bị nhầm lẫn:

\[
\mathrm{ParseRateAmongPresent} =
100\times\frac{\text{số giá trị parse thành công}}
{\text{số giá trị có mặt, thuộc phạm vi cần parse}}
\]

\[
\mathrm{UsableRateAmongExpected} =
100\times\frac{\text{số bản ghi có giá trị parse thành công}}
{\text{số bản ghi bắt buộc có giá trị trong phạm vi đánh giá}}
\]

Nếu một trường **bắt buộc**, usable rate tính cả giá trị thiếu vào mẫu số. Nếu trường tùy chọn, cần ghi rõ population đủ điều kiện, chẳng hạn chỉ đơn có chọn hình thức thanh toán tương ứng. Đừng chia cho `COUNT(value)` rồi ghi nhãn “tỷ lệ chất lượng toàn bộ”: `COUNT(value)` bỏ qua `NULL`, và `''` vẫn được tính là có giá trị.

Ví dụ SQL đếm theo nguồn, dựa trên các quy tắc parse số ở mục 5:

```sql
WITH normalized AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        NULLIF(BTRIM(amount_text), '') AS amount_norm
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
),
assessed AS (
    SELECT source_group, amount_norm,
           CASE WHEN amount_norm ~ '^[+-]?[0-9]{1,9}(\.[0-9]{1,2})?$'
                THEN 1 ELSE 0 END AS parse_ok
    FROM normalized
)
SELECT
    source_group,
    COUNT(*) AS rows_expected,
    COUNT(*) FILTER (WHERE amount_norm IS NULL) AS missing_count,
    COUNT(*) FILTER (WHERE amount_norm IS NOT NULL) AS present_count,
    SUM(parse_ok) AS parse_ok_count,
    COUNT(*) FILTER (
        WHERE amount_norm IS NOT NULL AND parse_ok = 0
    ) AS parse_fail_count,
    ROUND(
        100.0 * SUM(parse_ok)
        / NULLIF(COUNT(*) FILTER (WHERE amount_norm IS NOT NULL), 0), 2
    ) AS parse_rate_among_present_pct,
    ROUND(100.0 * SUM(parse_ok) / NULLIF(COUNT(*), 0), 2)
        AS usable_rate_among_expected_pct
FROM assessed
GROUP BY source_group
ORDER BY source_group;
```

Nếu một nhóm không có giá trị nào được cung cấp, `parse_rate_among_present_pct` sẽ là `NULL` (không đủ mẫu số), nhưng `usable_rate_among_expected_pct` bằng `0%` nếu tập có dòng bắt buộc. Khi **batch rỗng hoàn toàn**, truy vấn `GROUP BY` không trả nhóm; một bước kiểm tra batch/manifest riêng phải báo **thiếu dữ liệu**, không giả định 100%.

**Ngưỡng minh họa** cho dataset có trường tiền bắt buộc:

| Quy tắc | Điều kiện | Ví dụ xử lý khi vi phạm |
|---|---|---|
| `DQ-LEN-01` | 100% mã khách hàng có 4–20 code point sau chuẩn hóa quy định. | Cách ly dòng lỗi hoặc cho sửa lại ở nguồn. |
| `DQ-PAT-01` | Mã nội bộ khớp `^[A-Z][0-9]{3,8}$`. | Lưu mẫu lỗi và phân tích nhóm nguồn vi phạm. |
| `DQ-NUM-01` | ≥ 99,9% tiền bắt buộc parse thành decimal theo contract. | Cảnh báo hoặc chặn publish theo mức quan trọng. |
| `DQ-DATE-01` | 100% ngày sự kiện bắt buộc là ngày thực, dạng ISO. | Cách ly bản ghi không thể gán ngày đáng tin. |
| `DQ-DOMAIN-01` | Số tiền không âm đối với giao dịch bán thông thường. | Xác minh ngoại lệ hoàn tiền; không âm thầm đổi dấu. |
| `DQ-VOL-01` | Batch và các nhóm nguồn dự kiến đều xuất hiện. | Cảnh báo missing batch/source; không xem tỷ lệ `NULL` là đạt. |

Các ngưỡng là **ví dụ đào tạo**; nhóm nghiệp vụ phải thống nhất ngưỡng theo mục đích sử dụng, mức độ rủi ro và tính chất hệ thống nguồn.

## 7. Kiểm tra tương đương trong Java 17

Java phù hợp để phân loại lỗi ngay tại bước nhận dữ liệu, trước khi ghi vào bảng chuẩn. Ví dụ sau sử dụng `BigDecimal` cho tiền, `LocalDate` với parser nghiêm ngặt cho ngày, `Pattern` cho mã khách hàng và trả mã lỗi có thể tổng hợp theo batch. Đây là **kiểm tra một bản ghi**; phát hiện trùng khóa hay đối soát với nguồn tin cậy vẫn cần quy tắc cấp tập dữ liệu.

```java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public final class RawTextProfiler {
    private static final Pattern CUSTOMER_CODE =
        Pattern.compile("[A-Z][0-9]{3,8}");
    private static final Pattern AMOUNT =
        Pattern.compile("[+-]?[0-9]{1,9}(?:\\.[0-9]{1,2})?");
    private static final Pattern DATE_SHAPE =
        Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");
    private static final DateTimeFormatter ISO_DATE =
        DateTimeFormatter.ISO_LOCAL_DATE
            .withResolverStyle(ResolverStyle.STRICT);

    public record RawRecord(
        String recordId,
        String customerIdText,
        String amountText,
        String eventDateText
    ) {}

    public record Result(
        String recordId,
        List<String> violations,
        BigDecimal parsedAmount,
        LocalDate parsedEventDate
    ) {}

    private static String normalize(String original) {
        if (original == null) return null;
        String cleaned = Normalizer.normalize(original, Normalizer.Form.NFC)
            .strip();
        return cleaned.isEmpty() ? null : cleaned;
    }

    public static Result inspect(RawRecord raw) {
        List<String> violations = new ArrayList<>();
        String id = normalize(raw.customerIdText());
        String amountText = normalize(raw.amountText());
        String dateText = normalize(raw.eventDateText());

        if (id == null) {
            violations.add("MISSING_CUSTOMER_ID");
        } else {
            int codePoints = id.codePointCount(0, id.length());
            if (codePoints < 4 || codePoints > 20) {
                violations.add("CUSTOMER_ID_LENGTH_FAIL");
            }
            if (!CUSTOMER_CODE.matcher(id).matches()) {
                violations.add("CUSTOMER_ID_PATTERN_FAIL");
            }
        }

        BigDecimal parsedAmount = null;
        if (amountText == null) {
            violations.add("MISSING_AMOUNT");
        } else if (!AMOUNT.matcher(amountText).matches()) {
            violations.add("AMOUNT_PARSE_FAIL");
        } else {
            // Regex và giới hạn độ dài bảo đảm chuỗi hợp với contract.
            parsedAmount = new BigDecimal(amountText);
            if (parsedAmount.signum() < 0) {
                violations.add("NEGATIVE_AMOUNT");
            }
        }

        LocalDate parsedDate = null;
        if (dateText == null) {
            violations.add("MISSING_EVENT_DATE");
        } else if (!DATE_SHAPE.matcher(dateText).matches()) {
            violations.add("EVENT_DATE_FORMAT_FAIL");
        } else {
            try {
                parsedDate = LocalDate.parse(dateText, ISO_DATE);
            } catch (DateTimeParseException ex) {
                violations.add("EVENT_DATE_VALUE_FAIL");
            }
        }

        return new Result(
            raw.recordId(), List.copyOf(violations),
            parsedAmount, parsedDate
        );
    }
}
```

**Phân biệt kết quả:** một chuỗi `"-50.00"` tạo `parsedAmount = -50.00`, đồng thời nhận mã `NEGATIVE_AMOUNT` khi quy tắc kinh doanh không cho giá trị âm. Ngược lại, `"abc"` có `AMOUNT_PARSE_FAIL` và `parsedAmount = null`; không thể đánh giá miền số cho giá trị chưa parse được.

Java `String.length()` trả số đơn vị UTF-16, nên code dùng `codePointCount` cho quy tắc độ dài dựa trên code point. `String.strip()` xử lý nhiều loại whitespace Unicode nhưng không tất cả dạng khoảng trắng như NBSP; bộ chuẩn hóa phải được định nghĩa và kiểm thử theo nguồn. Nếu contract yêu cầu **grapheme cluster**, cần công cụ đếm cụm ký tự phù hợp thay vì dùng `codePointCount`.

Trong môi trường thực, cấu hình nên tách khỏi code: định dạng ngày, locale, độ dài, mã lỗi, mức nghiêm trọng và phiên bản rule được lưu trong catalog. Đừng ghi toàn bộ email/số điện thoại gốc vào log theo cách không kiểm soát; dùng `record_id` và tham chiếu dữ liệu đã được bảo vệ.

## 8. Khảo sát theo nguồn, nhận diện dị thường và phân luồng lỗi

Khi tổng hợp theo `source_system`, số liệu có thể cho thấy lỗi chỉ phát sinh ở một API hoặc một khu vực. Ví dụ `WEB` gửi số tiền có dấu chấm, còn `PARTNER` gửi số tiền có dấu phẩy. Nếu tất cả nguồn bị ép dùng cùng parser trước khi được phân loại, pipeline sẽ biến lỗi biểu diễn thành lỗi dữ liệu dù đối tác đang tuân thủ contract riêng.

Quy trình thường dùng:

```mermaid
flowchart LR
    A["Raw: giữ nguyên payload"] --> B["Đếm null, độ dài, pattern"]
    B --> C["Phân loại format theo nguồn"]
    C --> D["Parse nghiêm ngặt theo contract"]
    D -->|PARSE_OK| E["Kiểm tra miền nghiệp vụ"]
    D -->|MISSING / PARSE_FAIL| F["Quarantine + reason code"]
    E -->|Hợp lệ| G["Bảng chuẩn hóa"]
    E -->|Vi phạm| F
    F --> H["Điều tra, sửa nguồn/mapping, replay"]
    H --> D
    G --> I["DQ metrics + giám sát pipeline"]
    F --> I
```

Các hiện tượng đáng theo dõi:

- p95 độ dài `customer_id` đột ngột tăng từ 8 lên 120 ký tự sau khi nguồn triển khai API mới;
- tỷ lệ mã khách hàng chứa chữ thường tăng, cho thấy thay đổi cách sinh khóa;
- xuất hiện thêm nhóm định dạng số tiền có dấu phẩy hoặc kí tự tiền tệ;
- tỷ lệ ngày đúng hình dạng nhưng **không parse được** tăng sau khi nguồn đổi timezone/format;
- tệp vẫn có số dòng như thường nhưng tăng mạnh tỷ lệ `NULL` ở trường bắt buộc;
- tỷ lệ `PARSE_OK` không đổi nhưng giá trị tiền âm tăng, thể hiện lỗi **miền nghiệp vụ** chứ không phải lỗi format.

Phân tích biến động nên so sánh với baseline cùng loại nguồn, ngày trong tuần và lịch chạy. Số lượng lỗi tuyệt đối tăng có thể chỉ do khối lượng dữ liệu tăng; phải theo dõi cả **tử số, mẫu số và tỷ lệ**. Với nhóm ít dòng, hiển thị `n` và tránh kết luận mạnh chỉ từ một vài trường hợp, nhưng lỗi bắt buộc nghiêm trọng vẫn cần xử lý từng bản ghi.

### Lưu bằng chứng và xử lý

Một vi phạm nên có `dataset_id`, `batch_id`, `source_system`, `record_id`, `field_name`, `rule_id`, `rule_version`, `observed_shape`, độ dài quan sát được, `reason_code`, thời điểm đánh giá và tham chiếu đến raw payload có phân quyền. Với giá trị nhạy cảm, chỉ ghi bản che/mã băm có kiểm soát hoặc thống kê hình dạng, không đổ toàn bộ nội dung vào dashboard.

**Cách ly (quarantine)** bản ghi không thể chuyển đổi theo quy tắc bắt buộc, đồng thời cho phép sửa nguồn, sửa mapping được phê duyệt hoặc replay idempotent. Các biến đổi có thể làm mất thông tin (bỏ số 0 đầu mã, thay dấu phẩy theo phỏng đoán, ép ngày không hợp lệ về ngày kế tiếp) cần được xem là rủi ro, không phải hành động “làm sạch” mặc định.

## 9. Bài thực hành với bộ dữ liệu nhỏ

Giả sử batch `B-1210` có 8 dòng, số tiền được yêu cầu dùng dấu chấm thập phân với **tối đa 2 chữ số thập phân**, ngày theo `YYYY-MM-DD` và `customer_id` có khuôn `^[A-Z][0-9]{3,8}$` sau loại khoảng trắng biên.

| record_id | source | customer_id_text | amount_text | event_date_text |
|---|---|---|---|---|
| `r1` | `WEB` | `C001` | `1250.00` | `2026-10-01` |
| `r2` | `WEB` | ` C002 ` | `1,250.00` | `2026-10-02` |
| `r3` | `WEB` | `C003` | `abc` | `2026-02-30` |
| `r4` | `WEB` | `C004` | `-50.00` | `2026-09-12` |
| `r5` | `POS` | `NULL` | `NULL` | `NULL` |
| `r6` | `POS` | `C006` | `0` | `2026-12-01` |
| `r7` | `POS` | `C007` | `12.345` | `2026/10/05` |
| `r8` | `POS` | `C008` | `+70.5` | `2026-11-30` |

Trong bảng minh họa, `NULL` ký hiệu **giá trị null thật**, không phải chuỗi ký tự `"NULL"`. Hai dấu cách trong ` C002 ` thuộc dữ liệu thô và cần được giữ trong bản raw để kiểm tra.

**Yêu cầu thực hành:**

1. Tính `NULL`, độ dài nhỏ nhất/lớn nhất của `customer_id_text` trước và sau loại khoảng trắng biên. Nêu vì sao `r2` có độ dài khác nhau.
2. Viết truy vấn PostgreSQL phân loại `amount_text` thành `MISSING`, `PARSE_FAIL` và `PARSE_OK`. Tính tỷ lệ parse được trong các dòng có giá trị và tỷ lệ usable trong toàn bộ 8 dòng.
3. Kiểm tra `event_date_text`: tách lỗi **khác hình dạng** khỏi lỗi **hình dạng đúng nhưng ngày không tồn tại**. Không dùng chỉ regex để kết luận ngày hợp lệ.
4. Với quy tắc tiền bán hàng không âm, xác định dòng chuyển được thành decimal nhưng vẫn phải gắn `BUSINESS_RULE_FAIL`.
5. Viết Java dùng `BigDecimal` và `LocalDate` để phân loại ba nhóm lỗi; bảo đảm `NULL` không được tự biến thành 0 hoặc một ngày mặc định.
6. Giả sử `PARTNER` bắt đầu gửi `1,250.00` nhiều hơn từ hôm nay. Đề xuất cách nhận biết thay đổi mẫu theo nguồn, sửa contract/mapping và replay mà không tạo giao dịch trùng.

**Kết quả tham chiếu:**

- `customer_id_text` bị thiếu ở **1/8** dòng (`r5`); riêng `r2` dài **6** code point trước trim và **4** sau trim. Các mã còn lại đều đúng mẫu sau trim.
- Có **7/8** dòng có `amount_text`; đúng khuôn số ví dụ ở `r1, r4, r6, r8`, tức **4/7 ≈ 57,14%** trong các dòng có giá trị và **4/8 = 50%** trên toàn tập bắt buộc. `r2` dùng dấu phẩy, `r3` không phải số, `r7` có ba chữ số thập phân, `r5` thiếu.
- Có **7/8** dòng có ngày; ngày parse thành công ở `r1, r2, r4, r6, r8`, tức **5/7 ≈ 71,43%** trong các dòng có giá trị. `r3` đúng hình dạng nhưng ngày **30/02/2026 không tồn tại**; `r7` sai mẫu phân cách; `r5` thiếu.
- `r4` chuyển số thành công nhưng có `-50.00`, không đạt **miền số tiền không âm** trong giả định bài tập. **Không** cộng lỗi này vào `PARSE_FAIL`.

## 10. Checklist khi triển khai thực tế

1. **Xác định grain và contract:** trường nào là định danh, số đo, ngày hoặc text tự do; trường nào bắt buộc; độ dài tính theo byte, code point hay grapheme; contract có phụ thuộc nguồn/locale không?
2. **Giữ raw:** lưu payload gốc và metadata theo batch để kiểm tra chênh lệch trước/sau chuẩn hóa; bảo vệ dữ liệu nhạy cảm.
3. **Khảo sát trước khi ép kiểu:** đo null, blank, phân phối độ dài, mẫu ký tự và định dạng được thấy trên dữ liệu thật.
4. **Tách nhiều tầng kết quả:** `MISSING`, `PARSE_FAIL`, `PARSE_OK` và `BUSINESS_RULE_FAIL`; phân biệt format với accuracy và tính kịp thời.
5. **Chọn mẫu số đúng:** công bố cùng lúc số dòng kỳ vọng, số có mặt, số chuyển được và số không đạt; phát hiện batch hoặc nguồn không xuất hiện.
6. **Kiểm soát thay đổi:** phiên bản regex/parser, mapping Unicode/locale, giới hạn precision/scale và hợp đồng ngày; xem lại baseline khi nguồn nâng cấp.
7. **Gắn với vận hành:** ghi rule ID, owner, lý do lỗi, quarantine, quality gate, cảnh báo thay đổi phân phối và replay idempotent.

Khảo sát độ dài, mẫu ký tự và khả năng chuyển đổi kiểu giúp trả lời **“dữ liệu đang được biểu diễn như thế nào, có chuyển an toàn sang kiểu đích được không, và lỗi nằm ở nguồn hoặc quy tắc nào?”**. Khi kết hợp kết quả này với đối soát độ chính xác, kiểm tra duy nhất, nhất quán và giám sát thời gian cập nhật, nhóm vận hành có đủ bằng chứng để kiểm soát chất lượng dữ liệu xuyên suốt pipeline thay vì chỉ kiểm tra định dạng.
