# Phân biệt null, chuỗi rỗng, khoảng trắng và giá trị thay thế

## 1. Tính đầy đủ không chỉ là đếm NULL

Giả sử bảng khách hàng có 10 dòng, chỉ một dòng có `customer_id IS NULL`. Nếu báo cáo ngay rằng “mã khách hàng đầy đủ 90%”, kết luận có thể sai: những dòng khác còn chứa `''` (chuỗi rỗng), `'   '` (chỉ dấu cách), tab, dấu cách không ngắt, `'N/A'` hoặc `'UNKNOWN'`. Các chuỗi đó đều có thể **không mang thông tin khách hàng thực sự** theo hợp đồng dữ liệu.

**Tính đầy đủ (completeness)** trong module **DATA_QUALITY** đo mức độ dữ liệu cần thiết **có mặt và có thể sử dụng theo mục đích đã xác định**. Nó là một trong sáu chiều chất lượng bên cạnh **hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Kiểm tra đơn thuần xem một cột có giá trị SQL `NULL` hay không mới chỉ là điểm khởi đầu.

Chủ đề này tập trung vào bốn hình thái thường bị gộp nhầm:

1. **`NULL`:** vắng giá trị ở tầng cơ sở dữ liệu; không phải một chuỗi văn bản.
2. **Chuỗi rỗng `''`:** giá trị text tồn tại nhưng có **0 ký tự**.
3. **Chuỗi toàn khoảng trắng:** có ký tự nhưng sau quy tắc cắt khoảng trắng được thỏa thuận thì không còn nội dung.
4. **Giá trị thay thế (placeholder/sentinel):** chuỗi như `'N/A'`, `'UNKNOWN'`, `'NULL'` hoặc `'-'` mà *từng trường, từng nguồn* dùng để biểu thị “không biết/không có”.

Một giá trị có thể **đầy đủ về sự hiện diện** nhưng **không hợp lệ về cấu trúc**: `customer_id = '0'` có một ký tự nên không được tự động coi là thiếu; tuy nhiên nó có thể thất bại ở rule yêu cầu mã khách hàng có dạng `C123`. Tương tự, mã hợp lệ về định dạng vẫn có thể sai so với hồ sơ khách hàng đã xác minh (accuracy) hoặc trùng khóa nghiệp vụ (uniqueness).

### Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại và đếm chính xác bốn dạng thiếu dữ liệu, không đếm lặp các nhóm.
- Phân biệt giá trị gốc, giá trị đã chuẩn hóa, giá trị không hợp lệ và tình huống không áp dụng.
- Xác định **mẫu số đủ điều kiện** cho trường bắt buộc có điều kiện theo nghiệp vụ.
- Viết PostgreSQL và Java 17 để profiling, kiểm tra độ đầy đủ và xuất lý do lỗi.
- Thiết lập ngưỡng, giám sát biến động theo nguồn, quarantine và replay mà không xóa dấu vết gốc.

## 2. Khái niệm và điểm khác biệt ở từng tầng dữ liệu

| Dữ liệu nhìn thấy | Giá trị thực | Trạng thái gợi ý | Lưu ý |
|---|---|---|---|
| `NULL` | SQL `NULL` | `NULL_VALUE` | Không có giá trị text; `IS NULL` nhận diện. |
| `''` | Text dài 0 ký tự | `EMPTY_STRING` | Trong PostgreSQL, `'' IS NULL` là false. |
| `'   '` | Ba dấu cách thông thường | `WHITESPACE_ONLY` | `LENGTH` lớn hơn 0 nhưng `BTRIM` cho chuỗi rỗng. |
| Tab, xuống dòng | Các ký tự whitespace khác dấu cách | `WHITESPACE_ONLY` theo contract | `BTRIM` mặc định của PostgreSQL không loại hết các kiểu này. |
| NBSP `U+00A0` | Khoảng trắng không ngắt | `WHITESPACE_ONLY` nếu contract bao gồm NBSP | Không thể giả định mọi hàm trim có cùng tập ký tự Unicode. |
| `'N/A'`, `'UNKNOWN'` | Text có chữ thật | `PLACEHOLDER` **theo từng trường** | Cần whitelist có phiên bản; có thể là nhãn hợp lệ ở ngữ cảnh khác. |
| `'NULL'` | Bốn ký tự `N U L L` | `PLACEHOLDER` nếu được khai báo | Không đồng nhất với giá trị SQL `NULL`. |
| `'0'`, `'false'` | Giá trị text đại diện số/boolean | `PRESENT` ban đầu | Có thể hoàn toàn hợp lệ; không tự coi là thiếu. |
| `' C123 '` | Mã có dấu cách ở biên | `PRESENT` sau trim | Ghi riêng lỗi chuẩn hóa; giữ raw để truy vết. |

**Không phải công cụ nào cũng có cùng cách biểu diễn.** Trong PostgreSQL, chuỗi rỗng và `NULL` là hai giá trị khác nhau. Một số hệ quản trị cơ sở dữ liệu, ví dụ Oracle với chuỗi ký tự độ dài bằng 0, xử lý khác; không mang nguyên giả định của PostgreSQL sang hệ khác mà không kiểm thử.

Ở tầng truyền tải, **trường JSON vắng mặt**, **trường JSON có giá trị `null`**, **trường có giá trị `""`** và **trường có giá trị `"null"`** là bốn trường hợp có thể phân biệt. Nếu bộ nạp đã ép tất cả về SQL `NULL`, sự khác biệt này bị mất. Với CSV, ô trống, giá trị được bao dấu nháy kép và giá trị đại diện `NULL` còn phụ thuộc **cấu hình parser**; cần lưu metadata hoặc payload thô nếu sự khác biệt có ý nghĩa.

### Những trường hợp không nên tự động biến thành NULL

- **`0` và `0.00`:** số lượng tồn kho bằng 0, chiết khấu bằng 0, số tiền bằng 0 có thể hợp lệ theo nghiệp vụ. Chỉ đánh là thiếu nếu contract *cụ thể* dùng 0 làm sentinel.
- **`false`:** một lựa chọn phủ định thực sự, ví dụ `is_active = false`; không tương đương với “chưa trả lời”.
- **`'-'` hoặc `'N/A'`:** có thể là placeholder của một trường, nhưng là nội dung văn bản có ý nghĩa ở trường khác. Cần ánh xạ theo `dataset + field + source + version`.
- **`000123`:** là mã định danh có số 0 đầu; chuyển sang số rồi trả `123` có thể làm mất chính xác khóa.
- **Giá trị đã che `'***'`:** có thể là kết quả ẩn dữ liệu theo quyền truy cập, không chắc là dữ liệu nguồn bị thiếu. Cần tách trạng thái **masked/redacted** với missing nếu pipeline có chức năng bảo vệ thông tin.

## 3. Chọn trạng thái phân loại duy nhất, giữ dữ liệu thô

Thay vì lưu nhiều cờ chồng chéo không rõ quan hệ, có thể định nghĩa **các lớp loại trừ nhau** cho một giá trị chuỗi:

| Nhãn | Điều kiện theo thứ tự ưu tiên | Ví dụ |
|---|---|---|
| `NULL_VALUE` | Giá trị nguồn là SQL `NULL`. | `NULL` |
| `EMPTY_STRING` | Giá trị nguồn khác `NULL` và bằng `''`. | `''` |
| `WHITESPACE_ONLY` | Nguồn có ký tự nhưng sau phép trim **đã thống nhất** còn chuỗi rỗng. | `'  '`, tab, NBSP nếu được hỗ trợ. |
| `PLACEHOLDER` | Chuỗi sau trim khớp danh sách sentinel cho **đúng trường**. | `' n/a '` cho `customer_id`. |
| `PRESENT` | Không thuộc bốn lớp trên. | `'C123'`, `'0'`, `'C 123'`. |

Mức độ ưu tiên này giúp **mỗi dòng vào đúng một nhóm**. Nhờ đó tổng số lượng ở năm nhóm bằng tổng bản ghi trong population; không cộng `COUNT(NULL)`, `COUNT(empty)` và `COUNT(blank)` từ các cờ chồng lấn.

Không nên xóa raw ngay sau khi chuẩn hóa. Một pipeline tốt lưu:

```text
raw_value            = " N/A "
normalized_candidate = "N/A"
classification       = "PLACEHOLDER"
rule_id              = "DQ-COMP-CUSTOMER-001"
rule_version         = "2.0"
status               = "FAIL"  // nếu bắt buộc có mã khách
reason_code          = "PLACEHOLDER_VALUE"
```

Nếu giá trị thô là `' C123 '`, lớp phân loại có thể là `PRESENT` nhưng hệ thống vẫn ghi một rule khác `TRIM_NEEDED`. Việc phân loại thiếu thông tin và việc phát hiện **biến đổi định dạng cần làm sạch** là hai mục đích khác nhau.

### Unicode và khoảng trắng

Không nên cho rằng `trim()` hay `BTRIM()` loại được mọi khoảng trắng. Có nhiều ký tự nhìn giống dấu cách:

- **Space thường** `U+0020`: loại phổ biến ở biên.
- **Tab** `U+0009`, xuống dòng `U+000A`, carriage return `U+000D`: có thể xuất hiện trong dữ liệu copy/paste hoặc CSV.
- **Non-breaking space (NBSP)** `U+00A0`: thường xuất hiện trong văn bản từ giao diện hoặc bảng tính.
- **Ideographic space** `U+3000`: có thể có trong dữ liệu đa ngôn ngữ.
- **Zero-width space** `U+200B`: không phải khoảng trắng theo mọi thư viện; có thể ẩn trong định danh và cần rule riêng.

Với tên, địa chỉ và văn bản quốc tế, Unicode NFC giúp thống nhất một số biểu diễn tương đương, nhưng không được tùy tiện xóa dấu tiếng Việt, xóa mọi ký tự vô hình hay biến đổi nội dung thô khi chưa có contract. Độ dài tính theo **byte**, **Unicode code point** hay **ký tự hiển thị** cũng là các phép đo khác nhau.

## 4. Xác định “thiếu” theo mục đích sử dụng và điều kiện áp dụng

Hãy xét dữ liệu khách hàng từ `WEB` và `POS`:

| Trường | Điều kiện bắt buộc | Quy tắc completeness gợi ý |
|---|---|---|
| `order_id` | Mọi đơn bán. | Không `NULL`, rỗng, whitespace hoặc sentinel trong contract. |
| `customer_id` | Chỉ đơn `REGISTERED`. | Không thuộc các lớp thiếu; `GUEST` không bắt buộc có mã khách. |
| `phone` | Chỉ đơn chọn liên hệ bằng điện thoại. | Phải hiện diện nếu `contact_method = PHONE`; nếu có mặt mới chạy rule định dạng. |
| `discount_code` | Chỉ đơn thực sự áp mã ưu đãi. | Khi `discount_applied = true`, mã ưu đãi bắt buộc; không áp ưu đãi thì rule này không áp dụng. |
| `updated_at` | Mọi bản ghi đồng bộ thay đổi. | Phải có timestamp để đo kịp thời; sau đó kiểm tra miền thời gian bằng rule riêng. |

Giả sử `customer_type = GUEST` và `customer_id = NULL`. Đơn hàng có thể **đạt contract**: rule mã khách bắt buộc trả `NOT_APPLICABLE`. Với `REGISTERED` và `customer_id = NULL`, rule trả `FAIL`. Với `customer_type = UNKNOWN`, cần rule hợp lệ loại khách riêng; rule phụ thuộc loại khách có thể trả `NOT_EVALUATED` cho đến khi có thông tin để xác định điều kiện áp dụng.

Phân biệt **cấp bản ghi** với **cấp tập dữ liệu**:

- Một dòng `REGISTERED` thiếu mã khách là lỗi completeness ở cấp dòng.
- Một batch bị thiếu hoàn toàn, mất một partition, hoặc một nguồn không gửi dữ liệu đúng lịch là lỗi completeness **cấp batch/dataset**. Không có dòng thì không thể dùng `COUNT(*) FILTER (WHERE value IS NULL)` để phát hiện.
- Dữ liệu có đủ trường nhưng chậm cập nhật là vấn đề **timeliness**, cần giám sát freshness ở cấp ingestion và serving.

## 5. Công thức đo completeness và chọn đúng mẫu số

Với một trường bắt buộc cho tập bản ghi đủ điều kiện `R_req`:

\[
\text{Completeness Rate}(\%) =
100 \times \frac{\text{số dòng đủ điều kiện có giá trị sử dụng được}}
{\text{tổng số dòng đủ điều kiện phải có giá trị}}
\]

Theo quy tắc ví dụ, “giá trị sử dụng được về sự hiện diện” nghĩa là được phân loại **`PRESENT`**, chứ không phải đã đúng mọi quy tắc hợp lệ. Một mã `'0'` có thể đếm là **đủ dữ liệu hiện diện** nhưng vẫn là **không hợp lệ** theo regex mã khách.

Chỉ số quan trọng đi kèm:

| Chỉ số | Tử số | Mẫu số | Khi dùng |
|---|---|---|---|
| `Physical non-null rate` | Giá trị không phải SQL `NULL` | Tất cả dòng thuộc tập kiểm tra | Khảo sát hiện tượng null vật lý. |
| `Logical completeness rate` | Dòng bắt buộc có trạng thái `PRESENT` | Dòng thuộc phạm vi bắt buộc | Đo tính đầy đủ theo contract. |
| `NULL / empty / whitespace / placeholder rate` | Số dòng thuộc từng nhóm | Dòng thuộc phạm vi đã công bố | Tìm nguyên nhân từ nguồn/ETL. |
| `Rule evaluation coverage` | Lượt bắt buộc có kết quả `PASS` hoặc `FAIL` | Lượt bắt buộc dự kiến | Phát hiện rule không chạy hoặc không xác định áp dụng. |
| `Batch/partition presence` | Batch/partition nhận đủ | Batch/partition theo lịch hoặc manifest | Phát hiện thiếu dữ liệu toàn tập. |

Đặc biệt:

1. **Không dùng số dòng đã làm sạch làm mẫu số** nếu mục tiêu là đo chất lượng raw: lỗi đã bị loại sẽ biến mất.
2. **Không dùng `COUNT(field)` làm mẫu số của completeness**: SQL bỏ qua `NULL` nhưng vẫn đếm chuỗi rỗng và chuỗi whitespace.
3. **Không đặt completeness = 100% khi mẫu số bằng 0**: trả `NULL`/`N/A`; đồng thời kiểm tra có thiếu batch hay không.
4. Nếu field **tùy chọn** trên toàn bộ dữ liệu, không thể gọi các giá trị thiếu là lỗi nếu chưa có quy định bắt buộc theo bối cảnh.
5. Tỷ lệ tính theo nhóm nguồn/sản phẩm/khu vực nên được tổng hợp bằng **tổng tử số / tổng mẫu số**, không lấy trung bình đơn giản các tỷ lệ nhóm có quy mô khác nhau.

## 6. PostgreSQL: khảo sát riêng NULL, rỗng, whitespace và sentinel

Giả định có bảng `raw_customer_feed` với:

```text
raw_customer_feed(
    batch_id          text,
    ingest_row_id     text,
    source_system     text,
    customer_type     text,    -- REGISTERED / GUEST
    customer_id_text  text,
    email_text        text,
    phone_text        text
)
```

Ví dụ dưới đây dùng PostgreSQL và tham số job `:batch_id`. Đối với `customer_id_text`, policy đã phê duyệt xem `'N/A'`, `'NA'`, `'UNKNOWN'`, `'NULL'` và `'-'` là placeholder (không phân biệt chữ hoa/thường, chỉ sau trim ở biên).

Để minh họa, phép trim loại **khoảng trắng ở biên thuộc lớp POSIX `[:space:]`** và chuyển NBSP `U+00A0` thành space trước khi trim. Cần kiểm thử theo encoding/collation của môi trường. `U+200B` không tự bị loại trong ví dụ; nếu có yêu cầu về ký tự này, thiết kế rule riêng.

```sql
WITH scoped AS (
    SELECT
        batch_id,
        ingest_row_id,
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        customer_type,
        customer_id_text
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
),
normalized AS (
    SELECT *,
        BTRIM(
            REGEXP_REPLACE(
                REPLACE(customer_id_text, CHR(160), ' '),
                '^[[:space:]]+|[[:space:]]+$',
                '', 'g'
            )
        ) AS candidate
    FROM scoped
),
classified AS (
    SELECT *,
        CASE
            WHEN customer_id_text IS NULL THEN 'NULL_VALUE'
            WHEN customer_id_text = '' THEN 'EMPTY_STRING'
            WHEN candidate = '' THEN 'WHITESPACE_ONLY'
            WHEN LOWER(candidate) IN
                 ('n/a', 'na', 'unknown', 'null', '-')
                 THEN 'PLACEHOLDER'
            ELSE 'PRESENT'
        END AS value_class
    FROM normalized
)
SELECT
    source_group,
    value_class,
    COUNT(*) AS rows_in_class
FROM classified
GROUP BY source_group, value_class
ORDER BY source_group, value_class;
```

Mỗi dòng thuộc **một** lớp vì `CASE` được đánh giá theo thứ tự. Tổng `rows_in_class` của các lớp theo cùng nguồn bằng số dòng đầu vào thuộc nguồn đó. `NULL` trong `customer_id_text` vẫn giữ nguyên là `NULL` qua các phép chuẩn hóa; không bị nhầm với chuỗi `'NULL'`.

### 6.1. Khảo sát nhiều trường bằng cấu trúc kết quả chuẩn

Khi kiểm tra nhiều trường có cùng logic phân loại, có thể chuyển chúng thành danh sách `(field_name, raw_value)`, rồi áp chính sách sentinel **theo từng trường**:

```sql
WITH values_by_field AS (
    SELECT
        s.batch_id, s.ingest_row_id, s.source_system,
        f.field_name, f.raw_value
    FROM raw_customer_feed AS s
    CROSS JOIN LATERAL (
        VALUES
            ('customer_id', s.customer_id_text),
            ('email', s.email_text),
            ('phone', s.phone_text)
    ) AS f(field_name, raw_value)
    WHERE s.batch_id = :batch_id
),
normalized AS (
    SELECT *,
        BTRIM(REGEXP_REPLACE(
            REPLACE(raw_value, CHR(160), ' '),
            '^[[:space:]]+|[[:space:]]+$', '', 'g'
        )) AS candidate
    FROM values_by_field
)
SELECT
    field_name,
    COUNT(*) AS total_field_observations,
    COUNT(*) FILTER (WHERE raw_value IS NULL) AS null_count,
    COUNT(*) FILTER (WHERE raw_value = '') AS empty_count,
    COUNT(*) FILTER (
        WHERE raw_value IS NOT NULL
          AND raw_value <> ''
          AND candidate = ''
    ) AS whitespace_only_count,
    COUNT(*) FILTER (
        WHERE candidate IS NOT NULL
          AND candidate <> ''
    ) AS nonblank_count
FROM normalized
GROUP BY field_name
ORDER BY field_name;
```

Ở truy vấn này `nonblank_count` **bao gồm placeholder**, vì chưa áp danh sách sentinel cho từng trường. Không lấy kết quả này để khẳng định logical completeness. Nếu gắn placeholder, cần một bảng cấu hình theo `dataset, field_name, source_system, rule_version, token_normalized` để áp đúng phạm vi, thay vì một danh sách toàn cục có thể phân loại nhầm dữ liệu hợp lệ.

## 7. PostgreSQL: kiểm tra completeness theo điều kiện nghiệp vụ

Xét rule: **chỉ đơn có `customer_type = REGISTERED` bắt buộc có `customer_id` có nội dung; các placeholder trong danh sách trên không được tính là nội dung.** Đơn `GUEST` không áp dụng rule. Loại khách khác hai giá trị cho trước phải được kiểm tra bởi rule hợp lệ của `customer_type`; completeness phụ thuộc được đánh dấu `NOT_EVALUATED`.

```sql
WITH scoped AS (
    SELECT
        batch_id, ingest_row_id,
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        customer_type, customer_id_text
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
),
normalized AS (
    SELECT *,
        BTRIM(REGEXP_REPLACE(
            REPLACE(customer_id_text, CHR(160), ' '),
            '^[[:space:]]+|[[:space:]]+$', '', 'g'
        )) AS candidate
    FROM scoped
),
assessed AS (
    SELECT *,
        CASE
            WHEN customer_type = 'GUEST' THEN 'NOT_APPLICABLE'
            WHEN customer_type = 'REGISTERED' THEN
                CASE
                    WHEN candidate IS NOT NULL
                     AND candidate <> ''
                     AND LOWER(candidate) NOT IN
                         ('n/a', 'na', 'unknown', 'null', '-')
                         THEN 'PASS'
                    ELSE 'FAIL'
                END
            ELSE 'NOT_EVALUATED'
        END AS completeness_status
    FROM normalized
)
SELECT
    source_group,
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
        WHERE customer_type = 'REGISTERED'
    ) AS expected_registered,
    COUNT(*) FILTER (
        WHERE completeness_status = 'PASS'
    ) AS passed_required,
    COUNT(*) FILTER (
        WHERE completeness_status = 'FAIL'
    ) AS failed_required,
    COUNT(*) FILTER (
        WHERE completeness_status = 'NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(*) FILTER (
        WHERE completeness_status = 'NOT_EVALUATED'
    ) AS not_evaluated,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE completeness_status = 'PASS'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE customer_type = 'REGISTERED'
            ), 0
        ), 2
    ) AS registered_completeness_pct
FROM assessed
GROUP BY source_group
ORDER BY source_group;
```

**Mẫu số ở đây là số đơn REGISTERED**, không phải toàn bộ dòng và cũng không phải chỉ các dòng có mã khách. Nếu nguồn chứa nhiều loại `customer_type` không được nhận diện, không thể coi toàn bộ batch đã được đánh giá đủ chỉ vì chỉ số completeness của nhóm REGISTERED cao; hãy theo dõi `not_evaluated` cùng rule hợp lệ cho `customer_type`.

Nếu chỉ cần **cảnh báo dữ liệu bất thường**, nên thêm truy vấn nhóm theo `batch_id`, `source_group`, `value_class`; dùng dữ liệu thô để phát hiện nguồn nào bắt đầu gửi `N/A` thay cho `NULL`. Khi tính tỷ lệ tổng toàn bộ dataset, giữ **tử số/mẫu số gốc** từ các nhóm.

## 8. Java 17: phân loại khoảng trắng Unicode và placeholder

Java giúp phát hiện giá trị thiếu ở API hoặc consumer của message stream. Cần chú ý:

- `String.length()` đo số **đơn vị UTF-16**, không phải số ký tự người dùng nhìn thấy.
- `String.trim()` và `String.strip()` có quy tắc khác nhau, và `Character.isWhitespace` không bao phủ mọi Unicode space, ví dụ NBSP.
- Với các quy tắc theo hợp đồng, hãy viết rõ tập ký tự được xử lý, dùng code point khi cần và **giữ lại raw**.

Ví dụ Java 17 phân loại theo logic tương ứng với policy của `customer_id_text` ở phần SQL. Hàm `isTrimSpace` bao gồm cả `Character.isWhitespace` và `Character.isSpaceChar` (để nhận NBSP). Phần mềm sản xuất nên có cấu hình whitelist sentinel riêng cho từng field/nguồn/version.

```java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

public final class CompletenessClassifier {
    enum ValueClass {
        NULL_VALUE, EMPTY_STRING, WHITESPACE_ONLY,
        PLACEHOLDER, PRESENT
    }

    enum CheckStatus {
        PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED
    }

    record Classified(
        ValueClass valueClass, String normalizedCandidate
    ) {}

    private static final Set<String> CUSTOMER_ID_SENTINELS =
        Set.of("n/a", "na", "unknown", "null", "-");

    private static boolean isTrimSpace(int codePoint) {
        return Character.isWhitespace(codePoint)
            || Character.isSpaceChar(codePoint);
    }

    private static String trimWhitespace(String text) {
        int start = 0;
        int end = text.length();
        while (start < end) {
            int cp = text.codePointAt(start);
            if (!isTrimSpace(cp)) break;
            start += Character.charCount(cp);
        }
        while (end > start) {
            int cp = text.codePointBefore(end);
            if (!isTrimSpace(cp)) break;
            end -= Character.charCount(cp);
        }
        return text.substring(start, end);
    }

    static Classified classifyCustomerId(String raw) {
        if (raw == null) {
            return new Classified(ValueClass.NULL_VALUE, null);
        }
        if (raw.isEmpty()) {
            return new Classified(ValueClass.EMPTY_STRING, "");
        }

        String normalized = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String candidate = trimWhitespace(normalized);

        if (candidate.isEmpty()) {
            return new Classified(
                ValueClass.WHITESPACE_ONLY, candidate);
        }
        if (CUSTOMER_ID_SENTINELS.contains(
                candidate.toLowerCase(Locale.ROOT))) {
            return new Classified(ValueClass.PLACEHOLDER, candidate);
        }
        return new Classified(ValueClass.PRESENT, candidate);
    }

    static CheckStatus checkRequiredCustomerId(
        String customerType, String rawCustomerId
    ) {
        if ("GUEST".equals(customerType)) {
            return CheckStatus.NOT_APPLICABLE;
        }
        if (!"REGISTERED".equals(customerType)) {
            return CheckStatus.NOT_EVALUATED;
        }
        return classifyCustomerId(rawCustomerId).valueClass()
            == ValueClass.PRESENT
            ? CheckStatus.PASS : CheckStatus.FAIL;
    }
}
```

Điểm đáng chú ý:

- `null`, `""`, dấu cách, tab, NBSP và `" N/A "` có thể thuộc những lớp khác nhau, nhưng với đơn `REGISTERED` đều tạo `FAIL` của rule có mã khách.
- `"0"` ban đầu thuộc `PRESENT`, nên đạt **completeness**; một rule **validity** riêng phải kiểm tra mã khách theo mẫu cho phép.
- Chuỗi chỉ chứa zero-width space `U+200B` không nhất thiết được các hàm Unicode space nhận diện; nếu xuất hiện trong dữ liệu nguồn, phải bổ sung rule rõ ràng sau khi đánh giá tác động.
- Java dùng `Normalizer.Form.NFC` ở bước tạo candidate; SQL ở trên không tự thực hiện Unicode normalization. Nếu muốn **kết quả SQL và Java tương đương trên mọi Unicode**, hãy chuẩn hóa tập dữ liệu qua một cơ chế thống nhất, có kiểm thử và phiên bản, hoặc giới hạn contract vào tập ký tự đã xác định. Không tự tuyên bố hai cách cắt chuỗi hoàn toàn giống nhau với mọi ký tự Unicode.

**Kiểm tra ở API không thay thế kiểm tra theo tập dữ liệu.** SQL vẫn cần phát hiện bản ghi trùng, tổng batch thiếu, phép đối soát và freshness của bảng phục vụ; lỗi parse/định dạng và lỗi chính xác phải có rule độc lập với completeness.

## 9. Từ biểu hiện thiếu dữ liệu đến cách xử lý

Trong vận hành, không nên tự động biến mọi placeholder thành `NULL` rồi loại dòng. Nên phân loại để tìm nguyên nhân và giữ khả năng truy nguyên:

```mermaid
flowchart TD
    A["Raw payload + batch/source/row id"] --> B["Phân loại giá trị thô"]
    B --> C{"Trường có bắt buộc trong ngữ cảnh này?"}
    C -->|Không áp dụng| D["NOT_APPLICABLE; giữ dữ liệu gốc"]
    C -->|Không xác định| E["NOT_EVALUATED; báo thiếu metadata"]
    C -->|Bắt buộc| F{"Có nội dung thật theo contract?"}
    F -->|Có| G["PASS completeness; kiểm tra validity/accuracy riêng"]
    F -->|Không| H["FAIL + reason_code"]
    H --> I["Quarantine / phản hồi nguồn / làm sạch được duyệt"]
    I --> J["Replay idempotent và đánh giá lại"]
    G --> K["Metrics, lineage và giám sát"]
    E --> K
    J --> K
```

**Mã nguyên nhân nên tách rõ**: `MISSING_NULL`, `EMPTY_STRING`, `WHITESPACE_ONLY`, `PLACEHOLDER_TOKEN`, `INVALID_APPLICABILITY`. Với một bản ghi có nhiều field vi phạm, giữ mỗi vi phạm theo `(run_id, ingest_row_id, rule_id, rule_version)`; không đếm mọi lần retry thành lỗi mới.

| Trường hợp | Cách xử lý thường phù hợp | Điều cần giữ |
|---|---|---|
| `order_id` bắt buộc bị `NULL`/rỗng. | Cách ly dòng, không cộng giao dịch khi thiếu khóa. | Raw payload, ID dòng, batch, nguồn, rule và lý do. |
| `customer_id` là placeholder trên đơn `REGISTERED`. | Yêu cầu nguồn sửa hoặc đối soát với hồ sơ có thẩm quyền. | Token gốc và phiên bản danh sách sentinel. |
| `customer_id` thiếu trên `GUEST`. | Có thể chấp nhận theo contract. | Trạng thái `NOT_APPLICABLE` để mẫu số đúng. |
| `phone` chỉ có whitespace, nhưng trường tùy chọn. | Ghi nhận profiling; không tự đánh trượt completeness chung. | Quy tắc/điều kiện áp dụng và tần suất hiện tượng. |
| Nguồn đổi từ `NULL` sang `'UNKNOWN'` đột ngột. | Cảnh báo thay đổi biểu diễn; điều tra mapping hoặc API. | Chỉ số theo lớp, source, schema version, thời điểm đổi. |
| Toàn bộ batch không có dòng. | Kiểm tra lịch, manifest, trạng thái ingestion. | Kỳ vọng volume/partition, SLA và sự cố pipeline. |

**Làm sạch có kiểm soát:** sau khi phân loại, có thể ánh xạ placeholder đã phê duyệt về `NULL` trong bảng chuẩn hóa, nhưng phải giữ **raw value**, `reason_code`, `rule_version` và lý do biến đổi. Không nên chuyển `0` thành `NULL`, xóa dấu trong tên người hoặc áp token sentinel của một nguồn cho toàn bộ nguồn khác.

## 10. Giám sát và phát hiện bất thường theo thời gian

Metrics nên được lưu theo `dataset_id`, `batch_id`, `source_system`, `field_name`, `rule_version`, `checked_at`, gồm **tổng số dòng**, **số dòng bắt buộc**, **số dòng đạt**, **số dòng thiếu theo từng lớp** và **số lượt chưa đánh giá**. Có thể bổ sung phân nhóm theo khu vực/sản phẩm nếu có ý nghĩa nghiệp vụ.

Các tín hiệu nên theo dõi:

- **Physical null giảm nhưng logical completeness không tăng:** nguồn đã thay `NULL` bằng `'N/A'` hoặc chuỗi rỗng.
- **Whitespace-only tăng sau thay đổi giao diện:** ứng dụng lưu giá trị người dùng chỉ nhấn dấu cách; validation ở phía nhập liệu có thể bị bỏ qua.
- **Placeholder tăng riêng ở một đối tác:** cần kiểm tra mapping, biểu diễn CSV và bản phát hành API.
- **Phân phối độ dài bất thường:** chuỗi `'0'`, ký tự vô hình hoặc mã hàng loạt ngắn hơn hợp đồng.
- **Chênh lệch giữa các nhóm:** nguồn ít dữ liệu có thể có tỷ lệ lỗi cao nhưng chỉ vài dòng; luôn công bố cả `n`, số lỗi và tỷ lệ.
- **Batch vắng mặt:** không được báo “0 lỗi” khi chưa nhận dữ liệu; theo dõi lịch và freshness.

Các chỉ số phần trăm phải gắn **tử số và mẫu số**, tránh chỉ lưu tỷ lệ đã làm tròn. Khi thay danh sách sentinel, so sánh lịch sử phải cố định rule version hoặc chạy đánh giá lại có ghi phiên bản mới, vì số đo có thể đổi dù dữ liệu thô không thay đổi.

### Ngưỡng quality gate minh họa

| Quy tắc | Mục đích | Hành động ví dụ |
|---|---|---|
| `DQ-COMP-ORDER-ID`: mọi đơn có mã đơn thật. | Đảm bảo mỗi giao dịch có khóa nhận diện. | Cách ly mọi dòng không đạt; không publish phần chưa giải quyết. |
| `DQ-COMP-CUSTOMER-ID`: đơn `REGISTERED` có mã khách. | Đảm bảo join được với dữ liệu khách hàng. | Gắn reason; cảnh báo/quality gate theo mức tác động. |
| `DQ-COMP-CONTACT`: đơn yêu cầu gọi điện có số liên hệ. | Phục vụ luồng giao hàng. | Đưa vào hàng chờ bổ sung thông tin. |
| `DQ-COMP-BATCH`: nhận đúng các nguồn/partition dự kiến. | Tránh bảng báo cáo thiếu cả ngày hoặc nhóm. | Chặn chứng nhận batch và cảnh báo ingestion. |
| `DQ-RULE-COVERAGE`: rule bắt buộc đã chạy đủ. | Tránh đánh giá “sạch” khi chưa kiểm tra. | Giữ trạng thái incomplete, xử lý lỗi pipeline. |

Ngưỡng thật phải do data owner xác nhận theo **mục đích sử dụng và mức quan trọng**, không tự đặt 100% cho tất cả field. Một trường tùy chọn có tỷ lệ thiếu 90% vẫn có thể đúng contract; ngược lại, một khóa tài chính thiếu 0,1% có thể không được chấp nhận.

## 11. Bài thực hành: nhìn sâu hơn tỷ lệ NULL

Một batch gồm **10 đơn `REGISTERED`**, trường `customer_id_text` có các giá trị sau:

| Dòng | Giá trị thô | Phân loại theo policy bài học |
|---|---|---|
| `r1` | `'C101'` | `PRESENT` |
| `r2` | SQL `NULL` | `NULL_VALUE` |
| `r3` | `''` | `EMPTY_STRING` |
| `r4` | `'   '` (3 dấu cách) | `WHITESPACE_ONLY` |
| `r5` | Chỉ có tab (`U+0009`) | `WHITESPACE_ONLY` |
| `r6` | Chỉ có NBSP (`U+00A0`) | `WHITESPACE_ONLY` |
| `r7` | `'N/A'` | `PLACEHOLDER` |
| `r8` | `' unknown '` | `PLACEHOLDER` |
| `r9` | `'0'` | `PRESENT` |
| `r10` | `'C999'` | `PRESENT` |

Contract cho completeness xem `'N/A'`, `'NA'`, `'UNKNOWN'`, `'NULL'`, `'-'` là placeholder, bỏ khoảng trắng ở biên theo chính sách đã thống nhất. **Rule validity riêng** yêu cầu customer ID có dạng `^C[0-9]{3}$`.

**Yêu cầu thực hành:**

1. Tính tỷ lệ **physical non-null** và **logical completeness** trên 10 đơn. Giải thích vì sao hai tỷ lệ chênh lệch.
2. Tính số lượng và tỷ lệ riêng của `NULL_VALUE`, `EMPTY_STRING`, `WHITESPACE_ONLY`, `PLACEHOLDER` và `PRESENT`. Kiểm tra tổng năm nhóm bằng 10.
3. Xác định dòng nào đạt completeness nhưng **không đạt validity** theo regex `^C[0-9]{3}$`.
4. Viết SQL `CASE` phân loại bốn dạng thiếu theo thứ tự, gồm trường hợp chuỗi `'NULL'` và tab, rồi tính tỷ lệ đạt với mẫu số là **toàn bộ 10 đơn REGISTERED**.
5. Bổ sung hai đơn `GUEST` không có mã khách: completeness theo `REGISTERED` có đổi không? Nếu tính `NULL` trên toàn batch thì số đo có ý nghĩa gì?
6. Từ Java `CompletenessClassifier`, giải thích tại sao `"0"` được phân loại `PRESENT` nhưng có thể `FAIL` ở rule khác; đề xuất cách nhận diện U+200B khi xuất hiện trong mã.
7. Giả sử ngày hôm sau không có đơn từ nguồn `POS` dù lịch yêu cầu 500 đơn: rule cấp dòng có thể phát hiện không? Đề xuất cảnh báo completeness cấp batch và thông tin manifest cần có.

### Đáp án đối chiếu

- `NULL_VALUE = 1`, `EMPTY_STRING = 1`, `WHITESPACE_ONLY = 3`, `PLACEHOLDER = 2`, `PRESENT = 3`; tổng `1+1+3+2+3=10`.
- **Physical non-null = 9/10 = 90%** vì chỉ `r2` là SQL `NULL`. **Logical completeness = 3/10 = 30%** vì chỉ `r1`, `r9` và `r10` thuộc `PRESENT`. **Tỷ lệ logic thiếu = 7/10 = 70%**.
- `r9` có giá trị `'0'` và được xem là **có nội dung**, nhưng không khớp regex `^C[0-9]{3}$`. Nếu lấy validity trên toàn 10 đơn, chỉ `r1` và `r10` đạt, tức `2/10 = 20%`; cần tách nguyên nhân thiếu và sai mẫu.
- Nếu thêm hai đơn `GUEST` có mã rỗng/NULL, **mẫu số completeness của khách REGISTERED vẫn là 10**; hai đơn khách vãng lai trả `NOT_APPLICABLE` cho rule mã khách bắt buộc. Tỷ lệ null trên 12 dòng thô trả lời một câu hỏi **profiling vật lý khác**, không phản ánh trực tiếp việc tuân thủ rule.
- Nếu `POS` không gửi batch, cần so số bản ghi thực nhận với manifest/lịch giao dự kiến; báo **missing source/partition** và freshness breach, không lấy “0 dòng lỗi cấp dòng” làm bằng chứng đạt.

## 12. Checklist đưa quy tắc completeness vào pipeline

1. **Có định nghĩa thiếu rõ ràng:** tách SQL `NULL`, chuỗi rỗng, whitespace theo tập Unicode đã công bố và sentinel theo trường/nguồn.
2. **Xác định applicability:** trường bắt buộc với nhóm nào, mốc thời gian nào, có ngoại lệ nghiệp vụ nào?
3. **Giữ dữ liệu nguồn:** raw payload, trường có mặt hay vắng mặt, parser config và `ingest_row_id` để truy vết.
4. **Phân biệt dimensions:** completeness chỉ đo thông tin hiện diện; validity, accuracy, uniqueness, consistency và timeliness có rule riêng.
5. **Mẫu số chính xác:** số dòng thực sự phải có giá trị; báo `N/A` với mẫu số 0 và giám sát batch rỗng/nguồn vắng mặt.
6. **Dùng trạng thái rõ ràng:** `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`; ghi reason code và đo rule coverage.
7. **Nhất quán SQL/Java:** kiểm thử Unicode/whitespace/placeholder, có rule version và tập dữ liệu đối chứng chung.
8. **Vận hành được:** dashboard có count/rate, owner, cảnh báo theo nguồn, quarantine, xử lý bản ghi lỗi và replay idempotent.

Phân biệt **null, chuỗi rỗng, khoảng trắng và giá trị thay thế** giúp nhóm dữ liệu nhìn thấy lỗi bị che khuất dưới những chuỗi “có ký tự” nhưng không mang thông tin hữu ích. Khi kết hợp phân loại nguyên bản, điều kiện bắt buộc theo nghiệp vụ, chỉ số có mẫu số đúng và kiểm soát pipeline bằng SQL/Java, tính đầy đủ trở thành một phép đo có thể giải thích, truy vết và cải thiện liên tục.
