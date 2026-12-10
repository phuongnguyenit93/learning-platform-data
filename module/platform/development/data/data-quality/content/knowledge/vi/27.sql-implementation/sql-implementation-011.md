# Kiểm chứng khác biệt về NULL, so sánh chuỗi và thời gian giữa hệ quản trị

**Chương:** Triển khai với SQL  
**Module:** `DATA_QUALITY`  
**Ngôn ngữ:** Tiếng Việt

Một phép kiểm tra chất lượng dữ liệu có thể chạy thành công trên PostgreSQL, sau đó được chuyển sang MySQL, SQL Server, Oracle hay BigQuery và vẫn trả về số dòng, tỷ lệ lỗi hoặc tập bản ghi **khác nhau**. Nguyên nhân không nhất thiết nằm ở dữ liệu nguồn: cách hệ quản trị hiểu `NULL`, chuỗi rỗng, kiểu `CHAR`, collation, so sánh chữ hoa/chữ thường, Unicode, `DATE`, `TIMESTAMP` và múi giờ có thể khác nhau. Với hệ thống kiểm tra thanh toán, định danh khách hàng hoặc dữ liệu vận hành, một sự khác biệt rất nhỏ về ngữ nghĩa có thể khiến hàng nghìn bản ghi được chấp nhận sai, đánh dấu lỗi sai, bị trùng giả hoặc bị bỏ khỏi đối soát.

Ví dụ, câu `WHERE email <> 'a@example.test'` **không** chọn các dòng `email IS NULL`; Oracle thường xử lý chuỗi ký tự rỗng `''` như `NULL` trong cột kiểu ký tự truyền thống; một collation case-insensitive có thể coi `'ABC' = 'abc'` trong khi collation khác phân biệt; ngày địa phương bắt đầu/kết thúc lúc nửa đêm có thể tương ứng với **23, 24 hoặc 25 giờ** thực tế khi múi giờ đổi DST. Nếu chỉ kiểm số dòng sau khi migrate mà không so từng khóa và từng loại lỗi, bảng điều khiển `DATA_QUALITY` dễ xanh giả.

`DATA_QUALITY` đánh giá sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; người học thực hành profiling, quy tắc, chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng **SQL/Java**. Vì vậy mục tiêu bài này không phải học thuộc một bảng “dialect A khác dialect B” rồi đổi vài hàm. Mục tiêu là xây **hợp đồng ngữ nghĩa (semantic contract)**, xác minh bằng **dữ liệu golden cases**, chạy **test đối chiếu đa hệ quản trị** và chỉ chấp nhận thay đổi SQL khi các findings/decisions quan trọng vẫn tương đương hoặc sự khác biệt đã được duyệt.

> **Phạm vi kỹ thuật:** Ví dụ minh họa hướng tới PostgreSQL 14+, MySQL 8.0+, SQL Server 2019+/2022+, Oracle Database với kiểu ký tự và timestamp truyền thống, GoogleSQL cho BigQuery và SQLite hiện đại. Những khác biệt có thể phụ thuộc chính xác phiên bản, kiểu dữ liệu, connection/session settings, collation, locale, timezone database và cả client/driver. Khi thông tin không có tính thống nhất qua mọi phiên bản, bài sẽ chỉ ra cách **kiểm nghiệm trực tiếp** thay vì đưa kết luận tuyệt đối. Các truy vấn chạy minh họa thuộc dialect được ghi rõ, không mặc định copy nguyên cú pháp sang mọi engine.

**Dữ liệu ví dụ đều là synthetic**, không phải thông tin khách hàng thật. Không chạy các thay đổi collation, schema, timezone, unique constraint hay phép cập nhật hàng loạt trên production chỉ để thử nghiệm bài học. Không ghi raw identifier/token vào shared logs hoặc file xuất khi kiểm soát chất lượng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **logic SQL ba giá trị**: `TRUE`, `FALSE`, `UNKNOWN`; diễn giải `IS NULL`, `= NULL`, `<>`, `NOT IN`, `NOT EXISTS`, `JOIN`, `CHECK` và `COUNT`.
2. Phân biệt **missing**, `NULL`, chuỗi rỗng, chuỗi chỉ có khoảng trắng, một Unicode whitespace, giá trị không áp dụng và checker không đo được.
3. Thiết kế phép đối chiếu **null-safe equality** theo dialect, không dùng sentinel dễ va chạm để thay `NULL`.
4. Nhận diện khác biệt trong `UNIQUE`/`GROUP BY`/`DISTINCT`/`ORDER BY` khi cột có `NULL`, trailing spaces hoặc collation khác.
5. Tách **byte identity**, Unicode code points, chuẩn hóa NFC/NFKC, case folding, accent folding và **business canonical identity**; phát hiện va chạm khi migrate.
6. So sánh string equality, case sensitivity, padding và collation ở PostgreSQL, MySQL, SQL Server, Oracle, BigQuery và SQLite theo cách có thể kiểm chứng.
7. Phân biệt **instant**, local date-time, local date, offset, timezone ID, business date, event time, ingestion time và deadline.
8. Viết khoảng thời gian **nửa mở** và chuyển đúng local-day boundaries sang instants, kể cả trường hợp DST, ambiguous/nonexistent local times.
9. Nhận diện sự khác nhau giữa PostgreSQL `timestamptz`, MySQL `TIMESTAMP/DATETIME`, SQL Server `datetime2/datetimeoffset`, Oracle timestamp variants, BigQuery `TIMESTAMP/DATETIME` và SQLite storage conventions.
10. Viết SQL kiểm chứng theo từng hệ và tạo **golden semantic test matrix** trước/sau thay đổi môi trường.
11. Dùng Java 17+ `java.time`, `Normalizer` và JDBC typed parameters để tránh vô tình đổi ngữ nghĩa qua client.
12. Giữ đúng mẫu số, grain và **measurement state**; không gọi `CHECK_ERROR`, nguồn vắng hoặc bản ghi `NULL` bị bỏ khỏi `WHERE` là dữ liệu PASS.
13. Xây kế hoạch kiểm tra migration có source/reference snapshots, keyset reconciliation, outcome comparison, checker coverage và rollout/rollback.

## 1. Đầu tiên phải chốt “đúng” nghĩa là gì

### 1.1. Một business rule không thể chỉ là một câu SQL

Lấy rule `CUSTOMER_EMAIL_REQUIRED`. Câu `WHERE email IS NULL` tìm được `NULL`, nhưng có tìm được `''`, `' '` hoặc `U+00A0` (non-breaking space) không? Nếu cột Oracle lưu rỗng thành `NULL`, còn PostgreSQL giữ rỗng khác `NULL`, hai engine sẽ cho kết quả khác nếu không định nghĩa **đầu vào nào được coi là missing**.

Hợp đồng rule tối thiểu:

~~~text
rule_id / rule_version
asset / source / tenant / business identity grain
required/optional applicability
input schema and type
nullability and missing semantics
normalization/canonicalization policy
collation and comparison contract
timestamp/timezone/business calendar contract
reference snapshot / data snapshot
expected source/manifest / window finality
reason codes / severity / decision
measurement state and evidence
~~~

Ví dụ một policy được duyệt:

~~~text
Rule: CUSTOMER_EMAIL_REQUIRED v2
Applicability: current customer record; email mandatory
missing:
  NULL -> MISSING
  empty STRING -> MISSING
  ASCII spaces only -> MISSING
  U+00A0 -> INVALID_WHITESPACE (not auto-trimmed)
  other non-empty values -> evaluate format
Normalization:
  no implicit email casefold in raw evidence
  field-specific canonicalization for dedup only
Metric grain:
  distinct (tenant_id, source_system, customer_id)
Outcome:
  missing/invalid count; denominator all eligible IDs
~~~

Policy này cố tình phân biệt **missing** và **invalid whitespace**; tổ chức khác có thể chọn policy khác, nhưng phải version hóa và kiểm nhất quán. Không dùng một chuỗi `TRIM` tùy ý để thay quyết định nghiệp vụ.

### 1.2. Ba loại “không có” không giống nhau

| Hiện tượng | Ví dụ | Ngữ nghĩa cần giữ |
| --- | --- | --- |
| **Không có giá trị trường** | SQL `NULL` | Unknown/absent tại cột, cần applicability. |
| **Giá trị hiện diện nhưng rỗng** | `''` | Có thể là missing hoặc valid value theo contract; Oracle có khác biệt. |
| **Không có bản ghi mong đợi** | Source không gửi customer ID | Không thể phát hiện bằng `WHERE` trên actual rows; cần expected registry. |
| **Không áp dụng** | `middle_name` optional | `NOT_APPLICABLE` khác `PASS`; không tự vào denominator. |
| **Không đo được** | DB timeout, parse/checker error | `CHECK_ERROR/UNKNOWN`, không chuyển thành “không lỗi”. |
| **Chưa đến finality** | Late source hoặc pending manifest | `PENDING/UNKNOWN` đến khi chốt window. |

### 1.3. Định nghĩa tập tương đương khi chuyển engine

Chuyển từ engine A sang B chỉ có thể gọi **không đổi nghiệp vụ** khi, với cùng authoritative source/reference snapshots và policy:

\[
E_A=E_B,\quad
V_A=V_B,\quad
F_A=F_B,\quad
D_A=D_B.
\]

Trong đó \(E\) là **expected keys**, \(V\) là **eligible keys**, \(F\) là **tập findings kèm reason/version**, \(D\) là **release/quarantine decisions**. Nếu hai SQL trả cùng `COUNT(*)` nhưng chọn khác customer IDs, phép đo **không tương đương**.

## 2. SQL có ba giá trị logic: TRUE, FALSE, UNKNOWN

### 2.1. Vì sao NULL không thể thay bằng một giá trị giả

SQL `NULL` thường biểu thị **thiếu hoặc chưa biết giá trị**, không phải chuỗi `'NULL'` hay số 0. Theo semantics chuẩn:

~~~sql
-- PostgreSQL syntax; các điều kiện 3VL có cùng ý nghĩa nền tảng.
SELECT
    (NULL = NULL)              AS null_equals_null,
    (NULL <> 10)               AS null_not_ten,
    (10 = 10)                  AS ten_equals_ten,
    (10 IS NULL)               AS ten_is_null,
    (NULL IS NULL)             AS null_is_null;
~~~

Kỳ vọng trong PostgreSQL: `null_equals_null` và `null_not_ten` trả `NULL` (tương đương logic `UNKNOWN`), `ten_equals_ten=TRUE`, `ten_is_null=FALSE`, `null_is_null=TRUE`. Ở client có thể hiển thị `NULL` dưới dạng trống; cần đọc type và dùng explicit CASE trong test để tránh nhầm.

### 2.2. Bảng chân trị SQL 3VL

| A | B | A AND B | A OR B |
| --- | --- | --- | --- |
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Và:

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

`WHERE` chỉ giữ rows có predicate **TRUE**; **FALSE và UNKNOWN đều bị loại**. Vì thế:

~~~sql
-- Không tìm ra các records value=NULL.
SELECT *
FROM some_table
WHERE value <> 'OK';

-- Tìm khác OK, cộng NULL theo business rule.
SELECT *
FROM some_table
WHERE value <> 'OK' OR value IS NULL;
~~~

**Không suy ra** “WHERE không trả bản ghi” là rule PASS khi `NULL` là một trường hợp cần báo lỗi hoặc measurement chưa chạy.

### 2.3. CASE phân loại rõ thay vì so sánh ngầm

~~~sql
-- Ví dụ PostgreSQL, dùng dữ liệu giả lập.
SELECT
  CASE
    WHEN CAST(NULL AS TEXT) IS NULL
      THEN 'MISSING_SQL_NULL'
    WHEN CAST(NULL AS TEXT) = 'OK'
      THEN 'MATCHED'
    ELSE 'OTHER_VALUE'
  END AS classification;
~~~

Kỳ vọng `MISSING_SQL_NULL`. Thứ tự nhánh `IS NULL` trước `=` giúp tránh rơi vào nhánh ELSE do `UNKNOWN`. Cần thêm trạng thái `UNKNOWN_SOURCE/CHECK_ERROR` ở **run-level**, không nhét vào trường giá trị nếu check không được thực thi.

### 2.4. CHECK constraint cũng phải xét UNKNOWN

Theo SQL, một `CHECK (price >= 0)` chỉ từ chối biểu thức **FALSE**; đối với `price=NULL`, điều kiện là UNKNOWN và thường **không bị CHECK từ chối**. Muốn bắt buộc có giá trị phải thêm `NOT NULL` hoặc check rõ ràng.

~~~sql
-- PostgreSQL.
CREATE TEMP TABLE demo_price (
    price_minor BIGINT CHECK (price_minor >= 0)
);
INSERT INTO demo_price VALUES (100), (NULL);
-- Cả 100 và NULL có thể được chấp nhận.

CREATE TEMP TABLE demo_price_required (
    price_minor BIGINT NOT NULL CHECK (price_minor >= 0)
);
-- INSERT NULL vào bảng thứ hai phải bị từ chối.
~~~

Một migration chỉ copy `CHECK (amount >= 0)` mà quên `NOT NULL` có thể làm completeness suy giảm dù schema trông đã có rule validity.

### 2.5. AND/OR với UNKNOWN có thể làm điều kiện “lọc qua”

~~~text
email=NULL

email = 'a@example.test'        -> UNKNOWN
email <> 'a@example.test'       -> UNKNOWN
email IS NULL                  -> TRUE
email='a@example.test' OR TRUE -> TRUE
email='a@example.test' AND FALSE -> FALSE
NOT (email='a@example.test')  -> UNKNOWN
~~~

Trong test harness phải phân biệt `TRUE/FALSE/UNKNOWN` bằng `CASE WHEN ... THEN 'TRUE' WHEN NOT (...) THEN 'FALSE' ELSE 'UNKNOWN' END`, nhưng **không đưa arbitrary SQL predicates từ user input** vào query production.

## 3. NULL trong IN, NOT IN và anti-join

### 3.1. “NULL poisoning” trong NOT IN

~~~sql
-- PostgreSQL; chạy trên chính fixture inline.
WITH expected(id) AS (
  VALUES (1),(2),(3)
),
observed(id) AS (
  VALUES (1),(NULL)
)
SELECT id
FROM expected
WHERE id NOT IN (SELECT id FROM observed);
~~~

Một số người mong đợi 2 và 3, nhưng kết quả thường là **0 rows**: đối với id=2, điều kiện tương đương `2<>1 AND 2<>NULL` = `TRUE AND UNKNOWN = UNKNOWN`. `WHERE` loại UNKNOWN.

### 3.2. NOT EXISTS làm anti-join rõ nghĩa

~~~sql
WITH expected(id) AS (
  VALUES (1),(2),(3)
),
observed(id) AS (
  VALUES (1),(NULL)
)
SELECT e.id
FROM expected AS e
WHERE NOT EXISTS (
  SELECT 1 FROM observed AS o
  WHERE o.id=e.id
);
~~~

Kỳ vọng `2,3`. Nếu **NULL chính nó là một business key có nghĩa** (thường không được phép), cần quy định null-safe matching riêng. Nếu key phải `NOT NULL`, tốt nhất xác thực key contract và báo `INVALID_NULL_KEY` thay vì coi NULL là một key hợp lệ.

### 3.3. Anti-join và ba loại finding

Trong `DATA_QUALITY`, nên phân:

- `MISSING_EXPECTED_KEY`: expected key không có actual key tương ứng.
- `EXTRA_OBSERVED_KEY`: actual key không thuộc expected set.
- `INVALID_NULL_KEY`: actual receipt có key null, không có khả năng đối chiếu.

Nếu chỉ bỏ null keys trước anti-join và không đếm `INVALID_NULL_KEY`, bạn có thể làm mất một chiều validity/completeness. Với dữ liệu lớn, đặt full tenant/source/date scope ở cả hai đầu và dùng composite indexes khi phù hợp; **đúng keyset là ưu tiên trước hiệu năng**.

### 3.4. SQL generic check dùng COALESCE NULL sentinel có thể sai

~~~sql
-- Phản ví dụ: sentinel có thể là dữ liệu thật.
SELECT COALESCE(value, 'UNKNOWN') AS join_key
FROM some_table;
~~~

Nếu data thực có `value='UNKNOWN'`, cả NULL lẫn giá trị thật bị gộp thành một key. Điều này có thể tạo false duplicates, false parent matches, và làm accuracy/uniqueness sai. Dùng null-safe equality của dialect hoặc phân loại NULL riêng; không biến sentinel thành “canonical key” nếu chưa chứng minh sentinel nằm ngoài domain.

## 4. Null-safe equality: cùng ý định, cú pháp khác nhau

### 4.1. Hợp đồng so sánh hai giá trị có thể NULL

Giả sử cần đối chiếu `source.email` và `reference.email`. Một chính sách **null-safe equal** muốn:

| Source | Reference | Bằng nhau theo “NULL = NULL”? | Ghi chú |
| --- | --- | --- | --- |
| `'A'` | `'A'` | TRUE | Chưa xét collation/case. |
| `'A'` | `'B'` | FALSE | Khác giá trị. |
| NULL | `'A'` | FALSE | Một bên thiếu. |
| `'A'` | NULL | FALSE | Một bên thiếu. |
| NULL | NULL | TRUE | **Chỉ** khi rule coi cả hai thiếu là tương đương. |

Quy định cuối cùng không nhất thiết là “NULL bằng NULL”: với một field **bắt buộc** như `customer_email`, cả source và reference cùng NULL vẫn là **completeness FAIL**, dù phép so chiếu equality trả TRUE. Tách **presence validation** khỏi **accuracy reconciliation**.

### 4.2. Các công cụ theo dialect

| Hệ quản trị/phiên bản | Cách null-safe equal | Cách null-safe different | Cần ghi nhớ |
| --- | --- | --- | --- |
| **PostgreSQL** | `a IS NOT DISTINCT FROM b` | `a IS DISTINCT FROM b` | Trả TRUE/FALSE kể cả NULL. |
| **MySQL** | `a <=> b` | `NOT (a <=> b)` | Operator MySQL; so chuỗi vẫn chịu collation. |
| **SQL Server 2022+** | `a IS NOT DISTINCT FROM b` | `a IS DISTINCT FROM b` | Không dùng cú pháp này cho SQL Server 2019 nếu chưa kiểm hỗ trợ. |
| **SQL Server trước 2022** | `a=b OR (a IS NULL AND b IS NULL)` trong `ON` | `a<>b OR (a IS NULL AND b IS NOT NULL) OR (a IS NOT NULL AND b IS NULL)` | Biểu thức equality dạng OR có thể UNKNOWN ở case một bên NULL; trong JOIN/WHERE vẫn không match, nhưng dùng CASE nếu cần boolean 2 giá trị. |
| **BigQuery GoogleSQL** | `a IS NOT DISTINCT FROM b` | `a IS DISTINCT FROM b` | Phải thống nhất type, collation và timezone ngoài NULL. |
| **SQLite** | `a IS b` hoặc syntax DISTINCT tùy phiên bản | `a IS NOT b` | `IS`/`IS NOT` có null-safe behavior trong SQLite, **không phải** portable SQL. |
| **Oracle** | Explicit CASE/OR cho null pairs | Explicit CASE | Không giả định mọi Oracle version hỗ trợ một cú pháp DISTINCT FROM giống nhau; kiểm release version. |

Hai giá trị **cùng NULL** được null-safe equal không làm cả record tự thành “đầy đủ” hoặc “chính xác”. Đó chỉ là một predicate phục vụ một rule cụ thể.

### 4.3. PostgreSQL và BigQuery: IS DISTINCT FROM

~~~sql
-- PostgreSQL (có operator này), minh họa hai chiều.
SELECT
  (NULL::TEXT IS NOT DISTINCT FROM NULL::TEXT)
      AS both_missing_equal,
  (NULL::TEXT IS DISTINCT FROM 'A'::TEXT)
      AS one_side_missing,
  ('A'::TEXT IS DISTINCT FROM 'B'::TEXT)
      AS different_values;
~~~

Kỳ vọng cả ba expressions đều TRUE. Dùng `IS DISTINCT FROM` cho cột có thể NULL trong đối soát **sau** khi đã xác nhận source/reference và eligibility.

### 4.4. MySQL: operator <=> 

~~~sql
-- MySQL 8.0+.
SELECT
  (NULL <=> NULL) AS both_null_equal,
  (NULL <=> 'A') AS one_null_not_equal,
  ('A' <=> 'A') AS same_value,
  NOT ('A' <=> 'B') AS different_values;
~~~

Kỳ vọng `1,0,1,1`. Nhưng `'A'<=>'a'` có thể TRUE dưới case-insensitive collation; null-safe **không có nghĩa binary-string-safe**.

### 4.5. SQL Server: phân biệt 2019 và 2022+

~~~sql
-- SQL Server 2022+.
SELECT
  CASE WHEN CAST(NULL AS varchar(10))
                IS NOT DISTINCT FROM
                CAST(NULL AS varchar(10))
       THEN 'EQUAL' ELSE 'NOT_EQUAL' END AS verdict;
~~~

Với SQL Server 2019 hoặc khi không chắc version:

~~~sql
-- SQL Server 2019+ compatible pattern trong WHERE/JOIN.
-- Khi cần outcome 2 giá trị, ưu tiên CASE từng trường hợp.
SELECT
  CASE
    WHEN a IS NULL AND b IS NULL THEN 'EQUAL'
    WHEN a IS NULL OR b IS NULL THEN 'NOT_EQUAL'
    WHEN a = b THEN 'EQUAL'
    ELSE 'NOT_EQUAL'
  END AS verdict
FROM (
  SELECT CAST(NULL AS varchar(10)) AS a,
         CAST('A' AS varchar(10)) AS b
) AS x;
~~~

Kiểm collation của `a` và `b` riêng. Trường hợp SQL Server `a=b` với một bên NULL có thể phụ thuộc cú pháp/legacy mode trong các môi trường rất cũ, nhưng các hệ hiện đại nên yêu cầu `ANSI_NULLS ON` và không dùng cấu hình legacy để “sửa” logic.

### 4.6. Oracle: CASE rõ cả NULL lẫn giá trị

~~~sql
-- Oracle Database: SELECT từ DUAL.
SELECT
  CASE
    WHEN a IS NULL AND b IS NULL THEN 'EQUAL'
    WHEN a IS NULL OR b IS NULL THEN 'NOT_EQUAL'
    WHEN a = b THEN 'EQUAL'
    ELSE 'NOT_EQUAL'
  END AS verdict
FROM (
  SELECT CAST(NULL AS VARCHAR2(10)) AS a,
         CAST('A' AS VARCHAR2(10)) AS b
  FROM dual
);
~~~

Do Oracle thường chuyển `VARCHAR2 ''` thành `NULL`, khác biệt rỗng/NULL phải được **đánh giá từ ingestion/source metadata** trước khi dữ liệu đã bị chuyển kiểu; một khi hai giá trị đã nhập thành NULL, query trên cột không thể tự phân biệt lịch sử “chuỗi rỗng” với “không có giá trị”.

### 4.7. Không lấy COALESCE để né predicate NULL

~~~sql
-- SAI khi sentinel có thể xuất hiện thật.
WHERE COALESCE(a,'NOT_SET') = COALESCE(b,'NOT_SET')
~~~

Nếu business domain bao gồm `'NOT_SET'`, `a=NULL,b='NOT_SET'` bị coi là bằng nhau. `COALESCE` còn có thể gây implicit type conversions và thay plan sử dụng index. Thay bằng null-safe equality/explicit CASE và kiểm indexes theo dialect.

## 5. Tổng hợp, grouping, distinct và nullable uniqueness

### 5.1. COUNT(*) khác COUNT(column)

~~~sql
-- PostgreSQL.
WITH demo(value) AS (
  VALUES ('A'::TEXT),('A'),('B'),(NULL),('')
)
SELECT
  COUNT(*) AS physical_rows,
  COUNT(value) AS non_null_values,
  COUNT(DISTINCT value) AS distinct_non_null_values,
  COUNT(*) FILTER (WHERE value IS NULL)
    AS null_rows
FROM demo;
~~~

PostgreSQL mong đợi `physical_rows=5`, `non_null_values=4`, `distinct_non_null_values=3` (A, B, chuỗi rỗng) và `null_rows=1`. Với Oracle VARCHAR2, `''` thường trở thành NULL nên cùng ý định data-fixture sẽ cho **phân bố khác**; còn cách tạo fixture trong Oracle phải dùng cú pháp riêng.

`COUNT(column)` bỏ NULL; `COUNT(DISTINCT column)` thường bỏ NULL. `COUNT(*)` tính cả rows có NULL. Không dùng `COUNT(non_nullable_key)` nếu contract/engine có thể cho key null do migration sai; đếm cả invalid-null keys ở phép kiểm riêng.

### 5.2. GROUP BY thường gom các NULL vào cùng một nhóm

~~~sql
-- PostgreSQL.
WITH demo(value) AS (
  VALUES ('A'::TEXT),(NULL),(NULL),('')
)
SELECT value,COUNT(*) AS n
FROM demo
GROUP BY value
ORDER BY value NULLS FIRST;
~~~

Kỳ vọng nhóm `NULL→2`, `''→1`, `'A'→1`. Dù `NULL = NULL` là UNKNOWN, `GROUP BY` và `DISTINCT` có quy tắc grouping riêng cho NULL. Không áp trực giác phép so `=` vào toàn bộ SQL operators.

### 5.3. UNIQUE và NULL khác nhau giữa engines

| Hệ quản trị | Nullable UNIQUE key (một cột) | Lưu ý |
| --- | --- | --- |
| PostgreSQL mặc định | Cho phép nhiều NULL. | PostgreSQL 15+ hỗ trợ `UNIQUE NULLS NOT DISTINCT` nếu muốn NULL trùng bị từ chối. |
| MySQL | Thường cho nhiều NULL với UNIQUE index. | Collation ảnh hưởng trùng chuỗi non-NULL. |
| SQL Server | Unique index/constraint thông thường thường chỉ cho một NULL trên một khóa unique một cột. | Có thể dùng **filtered unique index** `WHERE col IS NOT NULL` để cho nhiều NULL khi policy muốn. |
| Oracle | Một UNIQUE một cột thường cho nhiều NULL; `''` trên character column thành NULL. | Với composite unique keys có phần NULL, phải kiểm semantics thực; không suy từ một cột. |
| SQLite | UNIQUE cho phép nhiều NULL. | Type affinity/collation ảnh hưởng equality non-NULL. |
| BigQuery | Primary/foreign-key declarations hiện có thuộc loại **NOT ENFORCED** trong các tình huống hỗ trợ. | Không coi khai báo key là bằng chứng chống duplicate; phải chạy DQ uniqueness rules. |

Đối với composite nullable unique key, hãy thực thi **đúng fixture thực** trên từng engine; không suy “vì một cột cho nhiều NULL thì mọi tổ hợp nhiều cột cũng như vậy”. Bản thân constraint phục vụ storage-integrity, còn duplicate business event có thể phụ thuộc source revision, tenant, business date và external side effects.

### 5.4. PostgreSQL 15+: NULLS NOT DISTINCT

~~~sql
-- Chỉ dùng cho PostgreSQL 15+ và trong môi trường test.
CREATE TEMP TABLE demo_nullable_business_key (
    tenant_id TEXT NOT NULL,
    external_ref TEXT,
    UNIQUE NULLS NOT DISTINCT (tenant_id,external_ref)
);

INSERT INTO demo_nullable_business_key VALUES
 ('A',NULL);

-- Một row nữa ('A',NULL) phải bị unique violation
-- nếu NULLS NOT DISTINCT hoạt động như contract.
~~~

`NULLS NOT DISTINCT` có thể phù hợp một số business keys nhưng **không thay** `NOT NULL` khi external reference bắt buộc: cho phép 1 giá trị NULL vẫn là completeness gap. Với bảng raw có retries/revisions hợp lệ, không dùng UNIQUE business key để chặn evidence đầu vào mà không hiểu source contract.

### 5.5. SQL Server filtered unique index

~~~sql
-- SQL Server, chỉ minh họa DDL trên bảng đã được tạo.
CREATE UNIQUE INDEX UX_TestExternalRefNonNull
ON dbo.DemoCustomer (tenant_id,external_ref)
WHERE external_ref IS NOT NULL;
~~~

Index này kiểm uniqueness **trong tập external_ref không NULL**, nhưng không bắt buộc external_ref có giá trị. Rule `external_ref IS NULL` phải là phép kiểm completeness riêng.

### 5.6. NULL sorting không nhất quán mặc định

Một số engines mặc định sắp NULL trước khi `ASC`, số khác sau; kết quả còn phụ thuộc dialect, collation và chỉ thị `NULLS FIRST/NULLS LAST` được hỗ trợ. Không dựa vào `ORDER BY nullable_timestamp DESC LIMIT 1` để chọn latest revision mà không kiểm NULL ordering.

Trong cross-dialect SQL, có thể dùng explicit priority:

~~~sql
ORDER BY
  CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END ASC,
  updated_at DESC,
  stable_tie_breaker ASC
~~~

Nhưng phải xác nhận các engines đang so **cùng kiểu timestamp/instant** và tie-breaker thật sự ổn định. Nếu `updated_at=NULL` là data error, cần log finding riêng, không chỉ đẩy row cuối rồi quên.

## 6. Golden fixture: khác biệt phải được nhìn thấy trước khi migrate

Một bộ golden cases cần bao phủ **đủ lớp giá trị**:

| Case ID | Raw value dạng ý niệm | Mục đích |
| --- | --- | --- |
| N01 | SQL NULL | Missing. |
| N02 | `''` (zero-length string) | Empty khác NULL? |
| N03 | `' '` (ASCII space) | Blank-only. |
| N04 | `'  A  '` | Leading/trailing whitespace. |
| N05 | `'A'` | Uppercase. |
| N06 | `'a'` | Lowercase. |
| N07 | `'Á'` / `'A'` | Accent-insensitive collation? |
| N08 | `'é'` (composed) | Unicode NFC form. |
| N09 | `'e' + U+0301` (decomposed) | Canonical equivalence, byte difference. |
| N10 | `U+00A0` (NBSP) | Unicode whitespace vs regular trim. |
| N11 | `U+200B` (zero-width space) | Invisible but non-empty. |
| N12 | `'A' + trailing spaces` trong CHAR/VARCHAR | Padding/collation. |
| N13 | `'NULL'` literal string | Sentinel-collision test. |
| N14 | `'İ'`, `'I'`, `'ı'`, `'i'` | Locale-sensitive case mapping. |
| N15 | `'ß'` / `'ss'` | Full case fold khác simple lowercase. |

Không đặt tất cả Unicode fixtures bằng copy/paste không kiểm code points: trình soạn thảo có thể tự normalize hoặc đổi encoding. Lưu **expected bytes/code point sequence** trong fixtures và test outputs; quyền dữ liệu vẫn áp dụng nếu golden test từng được thay bằng dữ liệu thật.

### 6.1. Chuẩn hóa phép đo test theo các cột kết quả

~~~text
case_id
input_logical_type
input_codepoints_or_instant
expected_presence_class
expected_binary_equality
expected_business_canonical_equality
expected_collation_equality
expected_order/group behavior
expected_outcome_and_reason
engine/version/collation/session_timezone
observed_output
comparison_status (MATCH / INTENDED_DIFF / REGRESSION / CHECK_ERROR)
~~~

Một engine trả `INTENDED_DIFF` không nhất thiết lỗi. Ví dụ Oracle character empty-string semantics khác PostgreSQL là **khác biệt đã biết**; khi contract cần phân biệt NULL và empty, phải thiết kế provenance/ingestion representation khác, không “vá” bằng một query có vẻ tương tự.

### 6.2. PostgreSQL fixture tái chạy được

~~~sql
CREATE TEMP TABLE dq_string_cases (
  case_id TEXT PRIMARY KEY,
  raw_value TEXT
);

INSERT INTO dq_string_cases(case_id,raw_value) VALUES
 ('N01',NULL),
 ('N02',''),
 ('N03',' '),
 ('N04','  A  '),
 ('N05','A'),
 ('N06','a'),
 ('N07','Á'),
 ('N08',U&'\00E9'),
 ('N09',U&'e\0301'),
 ('N10',U&'\00A0'),
 ('N11',U&'\200B'),
 ('N12','A   '),
 ('N13','NULL');

SELECT case_id,
  raw_value IS NULL AS is_null,
  COALESCE(char_length(raw_value),-1) AS codepoint_count,
  COALESCE(octet_length(raw_value),-1) AS byte_count,
  (raw_value='A') AS equals_a_by_default_collation,
  (raw_value='a') AS equals_a_lowercase
FROM dq_string_cases
ORDER BY case_id;
~~~

Trong PostgreSQL, string `N02` có length 0 nhưng **không NULL**; `N01` NULL (đã map length thành -1 để dễ hiển thị), và `N10`/`N11` có code points không nhìn thấy rõ. `U&'\00E9'` và `U&'e\0301'` tạo hai Unicode sequences (precomposed vs decomposed). Kết quả equality phụ thuộc collation; không mặc định rằng hai sequences là byte-equal.

### 6.3. Không chuyển byte count thành character count

Trong UTF-8, `octet_length('Á')` có thể lớn hơn `char_length('Á')`. Khi rule yêu cầu “tối đa 40 ký tự” cần chốt nghĩa:

- 40 **bytes** trong wire format?
- 40 Unicode **code points**?
- 40 **grapheme clusters** (kí tự người dùng nhìn thấy)?
- 40 units theo storage engine/driver?

Các khái niệm không tương đương với emoji, combining characters, surrogate pairs; migration từ `VARCHAR(40)` của engine này sang engine khác không tự bảo đảm cùng giới hạn nghiệp vụ.

## 7. Chuỗi rỗng, khoảng trắng, CHAR và VARCHAR

### 7.1. Ma trận so sánh theo hệ

| Engine | `''` và NULL | Khoảng trắng / độ dài | Lưu ý |
| --- | --- | --- | --- |
| **PostgreSQL** | Chuỗi rỗng khác NULL trên TEXT/VARCHAR. | `btrim` không tự loại mọi Unicode whitespace. | `CHAR(n)` padding khác TEXT/VARCHAR ở một số phép so; kiểm fixture. |
| **MySQL** | Chuỗi rỗng khác NULL. | Có PAD SPACE và NO PAD collations. | Collation/SQL mode/type ảnh hưởng comparison. |
| **SQL Server** | Chuỗi rỗng khác NULL. | Equality thường coi trailing ASCII spaces tương đương; `LEN` không đếm trailing blanks. | `LIKE` có ngoại lệ; kiểm từng pattern/type. |
| **Oracle** | `VARCHAR2 ''` thường trở thành NULL. | Một khoảng trắng `' '` vẫn không NULL. | `CHAR` blank-padding và mixed VARCHAR2 cần test. |
| **BigQuery** | STRING rỗng khác NULL. | LENGTH và BYTE_LENGTH khác nhau với Unicode. | Không tự normalize mọi strings. |
| **SQLite** | TEXT rỗng khác NULL. | Type affinity và collations ảnh hưởng comparison. | `CHAR(30)` declaration thường không ép độ dài như RDBMS strict. |

Không thể viết `TRIM(col)=''` và coi đó là portable check cho mọi kiểu missing. Cần phân loại `NULL`, empty, ASCII blank, Unicode whitespace và invalid encoding theo hợp đồng.

### 7.2. Hai lớp đánh giá giá trị

**Dữ liệu:** phân loại đầu vào:

~~~text
SQL_NULL
EMPTY_STRING
ASCII_SPACE_ONLY
UNICODE_WHITESPACE_ONLY
NONEMPTY_VALUE
INVALID_ENCODING
TYPE_MISMATCH
~~~

**Business policy:** ánh xạ các lớp vào `MISSING`, `INVALID`, `ACCEPT` và rule applicability. Nếu engine đã collapse empty thành NULL, provenance phải được thu ở ingestion nếu contract cần phân biệt.

### 7.3. PostgreSQL: presence CASE rõ ràng

~~~sql
SELECT case_id,
  CASE
    WHEN raw_value IS NULL THEN 'SQL_NULL'
    WHEN raw_value = '' THEN 'EMPTY_STRING'
    WHEN btrim(raw_value,' ') = '' THEN 'ASCII_SPACE_ONLY'
    ELSE 'NONEMPTY_VALUE'
  END AS presence_class
FROM dq_string_cases
ORDER BY case_id;
~~~

`N01→SQL_NULL`, `N02→EMPTY_STRING`, `N03→ASCII_SPACE_ONLY`; NBSP `N10` và zero-width space `N11` không tự bị coi là ASCII blanks. `btrim(...,' ')` chỉ nhắm U+0020.

### 7.4. Oracle: empty đã bị chuyển thành NULL

~~~sql
-- Oracle Database.
SELECT
  CASE WHEN CAST('' AS VARCHAR2(10)) IS NULL
       THEN 'NULL' ELSE 'NON_NULL' END AS empty_class,
  CASE WHEN CAST(' ' AS VARCHAR2(10)) IS NULL
       THEN 'NULL' ELSE 'NON_NULL' END AS space_class
FROM dual;
~~~

Trong Oracle character semantics phổ biến, `''→NULL`, `' '→NON_NULL`. Nếu sản phẩm cần phân biệt source absent vs empty, lưu thêm `source_value_kind` từ ingest **trước** khi chuyển kiểu; không tự dùng sentinel trùng business domain.

### 7.5. SQL Server: trailing-space và độ dài

~~~sql
-- SQL Server.
SELECT
  CASE WHEN 'abc' = 'abc ' THEN 1 ELSE 0 END
    AS equals_trailing_space,
  DATALENGTH(CAST('abc ' AS varchar(10)))
    AS stored_bytes,
  LEN(CAST('abc ' AS varchar(10)))
    AS length_without_trailing_spaces;
~~~

Trong cấu hình thường gặp, `equals_trailing_space=1`; `DATALENGTH` tính bytes của value, còn `LEN` bỏ trailing blanks. Đừng dùng LEN để chứng minh không có trailing spaces. `LIKE` phải kiểm riêng.

### 7.6. MySQL PAD SPACE và NO PAD

~~~sql
-- MySQL 8.0+: xác minh thuộc tính collation.
SELECT COLLATION_NAME,CHARACTER_SET_NAME,PAD_ATTRIBUTE
FROM information_schema.COLLATIONS
WHERE COLLATION_NAME IN (
  'utf8mb4_0900_ai_ci','utf8mb4_unicode_ci'
);
~~~

Các collation hiện đại `utf8mb4_0900_*` thường là NO PAD, còn collations cũ có thể là PAD SPACE; dùng kết quả metadata/version, không đoán theo tên. Thuộc tính padding ảnh hưởng equality/UNIQUE/GROUP BY của `'abc'` và `'abc '`.

~~~sql
-- MySQL, trong schema lab được xác định collation.
SELECT
  @@collation_connection AS connection_collation,
  ('abc' = 'abc ') AS default_equal,
  (BINARY 'abc' = BINARY 'abc ') AS byte_equal;
~~~

Connection collation chưa chắc là column collation; literal coercion và collation precedence có thể làm khác kết quả. Byte-equality hữu ích để chẩn đoán nhưng không tự là business canonical equality.

### 7.7. SQLite collation và type affinity

~~~sql
-- SQLite.
SELECT
  ('ABC' = 'abc') AS default_equal,
  ('ABC' COLLATE NOCASE = 'abc') AS ascii_nocase_equal,
  ('abc ' COLLATE RTRIM = 'abc') AS rtrim_equal,
  length('abc ') AS length_with_space;
~~~

SQLite NOCASE built-in chủ yếu hỗ trợ ASCII; không phải Unicode casefold tổng quát. Kiểu VARCHAR(30) khai báo thông thường không tự ép tối đa 30 ký tự: dùng CHECK hoặc validation tại ingest.

### 7.8. BigQuery STRING và bytes

~~~sql
-- BigQuery GoogleSQL.
SELECT
  '' IS NULL AS empty_is_null,
  LENGTH(' ') AS one_space_length,
  BYTE_LENGTH('Á') AS utf8_bytes,
  LENGTH('Á') AS unicode_character_count,
  'ABC' = 'abc' AS default_case_equal;
~~~

BigQuery phân biệt empty STRING với NULL; `LENGTH(STRING)` và `BYTE_LENGTH` không cùng đại lượng khi có Unicode. Không xem khác biệt bytes/code points là lỗi khi contract giới hạn ký tự theo loại khác.

## 8. Case, accent, Unicode normalization và collation

### 8.1. Bốn mức equality cần tách biệt

1. **Byte equality:** cùng dãy bytes.
2. **Unicode code-point equality:** cùng dãy code points; khác encoding vẫn có thể cùng code points.
3. **Normalized/casefold equality:** áp quy tắc Unicode/locale trước khi so; nhiều giá trị đầu vào có thể thành một.
4. **Collation equality/order:** hệ quản trị sử dụng locale, collation và version để so/sắp xếp.

Ký tự `é` có thể được mã hóa là **U+00E9** hoặc **U+0065 U+0301**. Dưới collation này hai chuỗi có thể equal, dưới so bytes thì không. Chữ `İ` của tiếng Thổ Nhĩ Kỳ và `ß` tiếng Đức là phản ví dụ cho giả định lowercase ASCII giải quyết mọi tình huống.

### 8.2. PostgreSQL: ILIKE không portable

~~~sql
-- PostgreSQL.
SELECT
  ('ABC' = 'abc') AS default_equal,
  ('ABC' ILIKE 'abc') AS ilike_match,
  lower('ABC') = lower('abc') AS lowercase_equal;
~~~

`ILIKE` là cú pháp PostgreSQL riêng. `LOWER` có thể phụ thuộc collation/locale. PostgreSQL hỗ trợ collations deterministic/nondeterministic, trong đó ICU nondeterministic collation có thể đổi semantics equality/unique; cần ghi exact collation provider/version. **Không** kết luận PostgreSQL luôn case-sensitive trong mọi deployment.

### 8.3. MySQL: đọc collation của cột

Tên collation phổ biến dùng:

~~~text
_ci = case-insensitive
_cs = case-sensitive
_ai = accent-insensitive
_as = accent-sensitive
_bin = binary-oriented
~~~

Nhưng suffix không thay test: thay `utf8mb4_0900_ai_ci` bằng một collation case/accent-sensitive có thể đổi grouping/unique counts. Kiểm actual column collation, không chỉ `@@collation_connection`.

~~~sql
-- MySQL 8.0+, chọn collation hiện có trong environment.
SELECT
  (_utf8mb4'ABC' COLLATE utf8mb4_0900_ai_ci =
   _utf8mb4'abc' COLLATE utf8mb4_0900_ai_ci)
     AS case_insensitive_equal;
~~~

Với Unicode combining marks và locale special casing, phải chạy golden fixtures, không tự suy mọi output từ hậu tố `_ci`.

### 8.4. SQL Server: cùng câu SQL, hai collation

~~~sql
-- SQL Server: tên collation được hỗ trợ trên hệ mục tiêu.
SELECT
  CASE WHEN 'ABC' COLLATE Latin1_General_100_CI_AS
        = 'abc' COLLATE Latin1_General_100_CI_AS
       THEN 1 ELSE 0 END AS ci_equal,
  CASE WHEN 'ABC' COLLATE Latin1_General_100_CS_AS
        = 'abc' COLLATE Latin1_General_100_CS_AS
       THEN 1 ELSE 0 END AS cs_equal;
~~~

Thông thường `ci_equal=1`, `cs_equal=0`. Hệ thống có thể có collation ở mức database, column, expression và linked database khác nhau. Khi migrate, kiểm tất cả **join keys, unique indexes và GROUP BY fields**; không chỉ kiểm cách ORDER BY trông như thế nào.

### 8.5. Oracle: NLS settings và declarative collations

Oracle có so sánh dựa trên collation/linguistic configuration tùy version và sử dụng `NLS_SORT`, `NLS_COMP` hoặc declarative collation. Không thể khẳng định mọi session Oracle đều có cùng case/accent behavior.

~~~sql
-- Oracle: lấy cấu hình session cho test evidence.
SELECT parameter,value
FROM nls_session_parameters
WHERE parameter IN (
  'NLS_COMP','NLS_SORT','NLS_DATE_FORMAT',
  'NLS_TIMESTAMP_FORMAT','NLS_TIMESTAMP_TZ_FORMAT'
)
ORDER BY parameter;
~~~

Nếu DQ executor không có quyền xem settings, lấy từ approved deployment metadata; thiếu thông tin môi trường cần báo `UNKNOWN_ENVIRONMENT/CHECK_ERROR`, không giả đã xác minh.

### 8.6. BigQuery và SQLite không copy mặc định từ SQL Server

BigQuery GoogleSQL có các chức năng chuẩn hóa/casefold và các collation được hỗ trợ theo context; mặc định STRING không tự tương đương với `CI_AI` trong SQL Server. SQLite built-in NOCASE chủ yếu ASCII. Với business identifier dùng xuyên engines, tốt nhất là **versioned canonicalization** ở một boundary được kiểm soát, rồi kiểm lại database equality cho canonical result.

### 8.7. Canonicalization là quyết định có thể làm mất thông tin

~~~text
raw identifiers:
  "ABC"
  "abc"
  "ÁBC"
  "A" + U+0301 + "BC"

candidate canonicalizer:
  Unicode NFC + lowercase

risks:
  formerly distinct keys can collide,
  formerly collation-equal keys can diverge,
  uniqueness and reference joins may change.
~~~

Không tự áp `LOWER(TRIM(NORMALIZE(x)))` cho mọi identifier: case có thể có nghĩa với external IDs, một số email local parts, passwords, product codes. Cần owner phê duyệt domain, input type, normalization form, Unicode/collation version, collisions và rollback.

### 8.8. Unicode whitespace là nhiều nhóm khác nhau

~~~text
U+0020 SPACE
U+0009 TAB
U+000A LF
U+00A0 NBSP
U+2009 THIN SPACE
U+200B ZERO WIDTH SPACE
U+FEFF ZERO WIDTH NO-BREAK SPACE / BOM context
~~~

`TRIM` và `strip` khác nhau theo SQL dialect/Java API. Một ký tự không nhìn thấy không đồng nghĩa thuộc Unicode White_Space property. Khi rule yêu cầu “chỉ cho phép ký tự in được”, phải có chính sách Unicode riêng, không chỉ so `TRIM(x)=''`.

### 8.9. Canonical collision audit trước khi tạo UNIQUE

~~~text
1. Determine exact business identity grain and purpose.
2. Compute candidate canonical key with recorded version.
3. Group canonical keys, count distinct raw representations.
4. Review collisions under protected evidence access.
5. Decide merge/reject/quarantine/tenant scoping with owner.
6. Recheck referential integrity, duplicate business effects.
7. Version index/constraint rollout and rollback.
~~~

Đừng đưa raw PII/customer identifiers vào shared dashboard để debug collation; dùng canary synthetic và opaque evidence refs.

## 9. Kiểu thời gian: instant khác local date-time và business date

### 9.1. Những “thời gian” không thể hoán đổi

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Instant** | Điểm duy nhất trên dòng thời gian. | `2026-12-09T02:00:00Z`. |
| **Offset date-time** | Date/time với UTC offset cụ thể. | `2026-12-09T09:00:00+07:00`. |
| **Zoned date-time** | Local time gắn timezone region/rules. | `2026-12-09T09:00 Asia/Ho_Chi_Minh`. |
| **Local date-time** | Local wall-clock fields, chưa có timezone. | `2026-12-09 09:00:00`. |
| **Local date** | Một ngày lịch không có giờ. | `2026-12-09`. |
| **Business date** | Ngày nghiệp vụ theo contract/cutoff. | Settlement day có thể khác local event date. |
| **Event time** | Thời điểm sự kiện phát sinh. | `occurred_at`. |
| **Ingestion time** | Thời điểm hệ thống nhận. | `ingested_at`. |
| **Usable-ready time** | Khi dữ liệu đủ kiểm và có thể phục vụ. | `ready_at`. |

Một hệ thống thanh toán nhận event lúc 00:10 ngày 10/12 nhưng business date vẫn 09/12. Không đổi filter `business_date=09` thành `DATE(ingested_at)=09` chỉ để tận dụng index mà vẫn gọi là cùng một rule.

### 9.2. Ma trận kiểu thời gian theo engine

| Engine | Instant/offset | Local date-time và date | Rủi ro |
| --- | --- | --- | --- |
| **PostgreSQL** | `timestamptz` là instant, hiển thị theo session TZ. | `timestamp without time zone`, `date`. | Ép literal có offset về timestamp without TZ có thể bỏ offset. |
| **MySQL** | `TIMESTAMP` chuyển theo session TZ lúc ghi/đọc. | `DATETIME` là local fields, `DATE` là ngày. | Connection time_zone và phạm vi kiểu TIMESTAMP phụ thuộc version. |
| **SQL Server** | `datetimeoffset` giữ offset, `AT TIME ZONE`. | `datetime2`, `date`; `datetime` cũ có độ chính xác khác. | Offset không phải timezone ID; DATEDIFF đếm boundaries. |
| **Oracle** | `TIMESTAMP WITH TIME ZONE` và `WITH LOCAL TIME ZONE`. | `TIMESTAMP`, `DATE` (Oracle DATE chứa cả giờ). | Session TZ và database normalization làm đổi hiển thị. |
| **BigQuery** | `TIMESTAMP` là UTC instant. | `DATETIME` là local fields, `DATE`. | DATE(timestamp) có thể lấy UTC day khi không truyền zone. |
| **SQLite** | Thường dùng TEXT ISO, INTEGER epoch, REAL Julian day. | Không có một storage timestamp cố định tương đương. | Date modifiers, localtime, string formats theo contract. |

Tên kiểu **TIMESTAMP** không bảo đảm cùng semantics xuyên engines. Migration phải ghi rõ logical type, actual SQL type, precision, offset/zone policy, storage representation và connection timezone.

### 9.3. Hợp đồng lưu/kiểm thời gian

~~~text
occurred_instant_utc
ingested_instant_utc
business_date
business_timezone_id
calendar_policy_version
input_timezone_provenance
timestamp_precision
source_snapshot_id
~~~

Giữ raw representation/provenance trong protected evidence theo retention policy. Nếu source chỉ gửi local time mà không timezone hoặc offset, đó là **AMBIGUOUS_TIME** cho tới khi có policy giải nghĩa; không tự giả UTC.

## 10. Khoảng thời gian nửa mở và DST

### 10.1. Không dùng BETWEEN với cuối ngày 23:59:59

~~~sql
-- PostgreSQL, minh họa điều kiện sai khi có fractional seconds.
SELECT COUNT(*)
FROM events
WHERE occurred_at BETWEEN
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND TIMESTAMPTZ '2026-12-09 23:59:59+07';
~~~

Event lúc `23:59:59.500` vẫn thuộc ngày 09/12 nhưng bị bỏ. Dùng half-open interval:

~~~sql
-- PostgreSQL, ngày ví dụ trong Asia/Ho_Chi_Minh.
SELECT COUNT(*)
FROM events
WHERE occurred_at >=
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND occurred_at <
      TIMESTAMPTZ '2026-12-10 00:00:00+07';
~~~

Khoảng `[start,nextStart)` bao phủ mọi fractional instants trong ngày và không chồng ngày kế tiếp. Trong timezone có DST, **không** cộng cứng 24 giờ vào UTC instant để tìm local next-day boundary.

### 10.2. Local day không nhất thiết là 24 giờ

Ví dụ timezone `America/New_York` năm 2026:

**DST bắt đầu 08/03/2026: local-day dài 23 giờ.**

~~~text
2026-03-08 00:00:00 -05:00
    = 2026-03-08 05:00:00Z
2026-03-09 00:00:00 -04:00
    = 2026-03-09 04:00:00Z
elapsed = 23 hours
~~~

**DST kết thúc 01/11/2026: local-day dài 25 giờ.**

~~~text
2026-11-01 00:00:00 -04:00
    = 2026-11-01 04:00:00Z
2026-11-02 00:00:00 -05:00
    = 2026-11-02 05:00:00Z
elapsed = 25 hours
~~~

Các mốc phản ánh timezone rules ví dụ; tzdb/OS rules có thể cập nhật. Ghi rõ phiên bản timezone rules khi test, đặc biệt với deadlines lịch sử.

### 10.3. Local time không tồn tại hoặc lặp lại

Trong `America/New_York`:

- `2026-03-08 02:30` là **nonexistent local time** do đồng hồ nhảy từ 02:00 sang 03:00.
- `2026-11-01 01:30` là **ambiguous local time**, xảy ra hai lần với offset khác nhau.

Nếu source gửi local time không offset, một câu CAST thành timestamp không thể tự xác minh instant duy nhất. Business policy phải quyết định reject/quarantine, yêu cầu explicit offset hoặc quy tắc lựa chọn có evidence; không dựa vào default timezone resolution của engine/driver.

### 10.4. Calendar deadline khác elapsed lag

Hai rule khác nhau:

- “Usable trước 08:00 ngày nghiệp vụ tiếp theo”: dựa calendar + timezone.
- “Ingest tối đa 10 phút sau event instant”: dựa elapsed seconds thực.

Vào ngày DST, “cùng giờ ngày hôm sau” khác “sau 24 giờ thực”. `DATEDIFF(day,...)`, `DATE_ADD(INTERVAL 1 DAY)` và `+INTERVAL '24 hours'` có thể cho semantics khác nhau theo engine/type. Phải ghi rule là **calendar** hay **elapsed** trước khi so SQL.

### 10.5. Metadata phải lưu cho kết quả kiểm ngày giờ

~~~text
engine/version
session_timezone / server_timezone where applicable
time zone ID (IANA or Windows)
tzdb/OS rules version
input SQL type / precision
local date and calculated UTC bounds
expected included/excluded instant keys
source/reference snapshot IDs
outcome/measurement state
~~~

Nếu hai environments không thống nhất timezone rules, kết quả khác nhau có thể là expected semantic difference hoặc configuration regression; phải phân loại bằng evidence, không tự coi là data fail.

## 11. PostgreSQL: timestamp không timezone và timestamptz

### 11.1. Cùng literal, hai logical types

~~~sql
-- PostgreSQL. Nếu không có offset ở input, semantics
-- của timestamp without time zone chỉ là local fields.
SELECT
  TIMESTAMP '2026-12-09 09:00:00'
      AS local_fields,
  TIMESTAMPTZ '2026-12-09 09:00:00+07'
      AS instant_with_explicit_offset;
~~~

`TIMESTAMP WITHOUT TIME ZONE` không lưu offset/timezone, trong khi `TIMESTAMPTZ` biểu diễn instant. Khi render `timestamptz`, PostgreSQL dùng session `TimeZone` để hiển thị local fields, **không thay instant lưu trữ**.

### 11.2. Test chuyển instant sang local date

~~~sql
-- PostgreSQL: kết quả không phụ thuộc session
-- khi dùng explicit IANA zone trong expression.
SELECT
  TIMESTAMPTZ '2026-12-09 23:30:00+00'
      AS event_instant,
  (TIMESTAMPTZ '2026-12-09 23:30:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh')
      AS local_datetime,
  (TIMESTAMPTZ '2026-12-09 23:30:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
      AS local_date;
~~~

Kỳ vọng `local_date=2026-12-10`: 23:30 UTC +07 = 06:30 ngày sau. Nếu `occurred_at::date` chạy dưới session UTC, kết quả là 09/12; chạy dưới session +07 có thể là 10/12. **Business calendar phải explicit.**

### 11.3. Hai hướng AT TIME ZONE không đối xứng về input type

~~~sql
-- PostgreSQL:
-- timestamp without TZ AT TIME ZONE zone -> timestamptz instant
SELECT
  TIMESTAMP '2026-12-09 09:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
      AS local_interpreted_as_instant;

-- timestamptz AT TIME ZONE zone -> timestamp without TZ
SELECT
  TIMESTAMPTZ '2026-12-09 02:00:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
      AS instant_rendered_as_local;
~~~

Hai câu có thể biểu diễn cùng một sự kiện nhưng **kiểu trả về khác nhau**; nếu Java/JDBC đọc nhầm thành `LocalDateTime` trong khi muốn `Instant`, có thể gây lệch 7 giờ.

### 11.4. Test timezone session hiện hành

~~~sql
SHOW TIME ZONE;

-- Chạy trong session thử nghiệm riêng; đừng đổi TZ
-- của connection pool production để debug.
SET TIME ZONE 'UTC';
SELECT TIMESTAMPTZ '2026-12-09 02:00:00+00';

SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT TIMESTAMPTZ '2026-12-09 02:00:00+00';
~~~

Giờ hiển thị đổi, instant không đổi. Khi dùng connection pool, đừng để session timezone thay đổi không được reset giữa jobs.

### 11.5. PostgreSQL: kiểm ngày local qua half-open instants

~~~sql
-- Tìm mọi occurred_at trong local day 09/12 tại HCM.
-- Các biểu thức AT TIME ZONE trên local midnight
-- tạo đúng UTC instants theo zone rules.
SELECT *
FROM dq_events_with_timestamptz
WHERE occurred_at >= (
    TIMESTAMP '2026-12-09 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh')
  AND occurred_at < (
    TIMESTAMP '2026-12-10 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh');
~~~

Đây là ví dụ query pattern trên **bảng giả định** `dq_events_with_timestamptz`, không phải table fixture đã tạo. Nếu dữ liệu/partition key dùng `business_date` từ settlement calendar khác local timestamp, không tự thêm `business_date=09` mà chưa chứng minh tương đương.

## 12. MySQL: TIMESTAMP khác DATETIME theo session timezone

### 12.1. Lab điều khiển session timezone có chủ đích

~~~sql
-- MySQL 8.0+ trong connection lab cô lập.
CREATE TEMPORARY TABLE mysql_time_demo (
  id INT PRIMARY KEY,
  instant_ts TIMESTAMP NULL,
  local_dt DATETIME NULL
);

SET time_zone = '+07:00';
INSERT INTO mysql_time_demo VALUES
  (1,'2026-12-09 09:00:00','2026-12-09 09:00:00');

SET time_zone = '+00:00';
SELECT id,instant_ts,local_dt
FROM mysql_time_demo;
~~~

Trong điều kiện minh họa: `instant_ts` có thể hiển thị `02:00:00` dưới session UTC, trong khi `local_dt` vẫn `09:00:00`. `DATETIME` giữ wall-clock fields, không mang offset; `TIMESTAMP` lưu/chuyển instant liên quan timezone session. Không dùng `CAST(DATETIME AS TIMESTAMP)` bừa bãi để “sửa” instant.

### 12.2. Session timezone, named zones và environment

~~~sql
-- MySQL: ghi lại settings vào test evidence.
SELECT
  @@session.time_zone AS session_time_zone,
  @@global.time_zone AS global_time_zone,
  @@system_time_zone AS system_time_zone,
  @@sql_mode AS sql_mode;
~~~

Named timezone support phụ thuộc timezone tables/installation. Session `'+07:00'` có fixed offset không tự phản ánh DST tại vùng như New York; named zones cần timezone rules được nạp/cập nhật. Không kết luận MySQL đã kiểm DST chỉ từ một phép thử fixed-offset.

### 12.3. DATE và zero dates

MySQL có lịch sử cho phép/điều chỉnh xử lý zero dates như `'0000-00-00'` tùy version, SQL mode và strictness; ứng dụng hiện đại nên định nghĩa chúng là **INVALID_DATE** nếu xuất hiện trong nguồn và không coi là NULL hay một ngày có thật. Có môi trường lỗi ngay lúc insert/cast, cần giữ typed `PARSE_ERROR` mà không biến thành 0 records.

### 12.4. Comparisons đừng trộn DATETIME và UTC instant

Nếu `occurred_at_local DATETIME` và `ingested_at TIMESTAMP`, một phép trừ trực tiếp không có contract về source timezone có thể sai nhiều giờ. Chuyển local time thành instant trong trusted ingestion boundary có timezone ID và DST policy; sau đó đo elapsed lag giữa hai instants. Không dùng session timezone hiện hành như mặc định ngầm cho dữ liệu lịch sử đa quốc gia.

## 13. SQL Server: datetime2, datetimeoffset và DATEDIFF

### 13.1. Offset-aware value

~~~sql
-- SQL Server 2019+.
SELECT
  CAST('2026-12-09T09:00:00+07:00'
       AS datetimeoffset(6)) AS event_with_offset,
  SWITCHOFFSET(
    CAST('2026-12-09T09:00:00+07:00'
         AS datetimeoffset(6)),
    '+00:00') AS same_instant_utc;
~~~

Kỳ vọng instant được biểu diễn thành `2026-12-09T02:00:00+00:00` sau SWITCHOFFSET. Một `datetime2` tương ứng `09:00:00` chỉ là local fields, không tự biết +07. `datetimeoffset` giữ offset, **không tự giữ original IANA/Windows timezone region** cho các quyết định DST tương lai.

### 13.2. AT TIME ZONE và Windows timezone IDs

~~~sql
-- SQL Server, local naive timestamp + Windows time zone.
SELECT
  CAST('2026-12-09T09:00:00' AS datetime2(6))
    AT TIME ZONE 'SE Asia Standard Time'
      AS interpreted_offset_datetime;
~~~

Windows timezone ID không đồng nhất với IANA `Asia/Ho_Chi_Minh` về tên và đôi khi mapping/rules; test platform/OS timezone updates. Với local time ambiguous/nonexistent, SQL Server có resolution behavior riêng; một dữ liệu nguồn mơ hồ nên được business policy xử lý trước, không coi default resolution là chứng cứ event-time validity.

### 13.3. DATEDIFF đếm boundaries, không là elapsed duration chính xác

~~~sql
-- SQL Server: hai instants cách nhau 0.2 giây
-- nhưng có thể băng qua một second boundary.
SELECT
  DATEDIFF(
    second,
    CAST('2026-12-09T09:00:00.900' AS datetime2(3)),
    CAST('2026-12-09T09:00:01.100' AS datetime2(3))
  ) AS second_boundaries;
~~~

Kỳ vọng `1` theo boundary-count semantics, nhưng elapsed thực chỉ `0,2 giây`. Với DQ timeliness ngưỡng milliseconds, dùng phép tính trên instants/precision phù hợp và không mặc định `DATEDIFF(second)` là số giây thực có fractional precision. `DATEDIFF_BIG` mở rộng phạm vi integer, không tự đổi boundary semantics.

### 13.4. DATE vs datetime2

SQL Server `date` là ngày; `datetime2` giữ time fields với fractional precision; `datetime` cũ có rounding behavior. Nếu một source dùng `datetime` rồi migrate sang `datetime2`, những records gần ngưỡng cuối ngày có thể phân vào bucket khác so với pipeline cũ, phải kiểm boundary fixtures và cách sinh business date.

## 14. Oracle: DATE có giờ; timestamp variants khác nhau

### 14.1. DATE ở Oracle không giống DATE thuần ngày ở mọi engine

Oracle `DATE` lưu thành phần **năm/tháng/ngày/giờ/phút/giây**. Vì vậy:

~~~sql
-- Oracle Database.
SELECT
  TO_CHAR(
    TO_DATE('2026-12-09 09:30:45',
            'YYYY-MM-DD HH24:MI:SS'),
    'YYYY-MM-DD HH24:MI:SS'
  ) AS oracle_date_with_time,
  TO_CHAR(DATE '2026-12-09',
          'YYYY-MM-DD HH24:MI:SS')
    AS date_literal_midnight
FROM dual;
~~~

Kỳ vọng giá trị đầu vẫn có `09:30:45` và literal DATE có `00:00:00`. Khi migrate Oracle DATE sang PostgreSQL DATE, time-of-day có thể **bị mất** nếu không chọn đúng target logical type.

### 14.2. TIMESTAMP WITH TIME ZONE

~~~sql
-- Oracle Database.
SELECT
  FROM_TZ(
    TIMESTAMP '2026-12-09 09:00:00',
    '+07:00'
  ) AS event_with_offset,
  FROM_TZ(
    TIMESTAMP '2026-12-09 09:00:00',
    '+07:00'
  ) AT TIME ZONE 'UTC' AS event_as_utc
FROM dual;
~~~

Hai biểu diễn là cùng một instant, nhưng mang offset hiển thị khác. `TIMESTAMP WITH LOCAL TIME ZONE` có normalization và hiển thị chịu session timezone; nó không bảo tồn nguyên bản source timezone region giống evidence input. Ghi raw source offset/zone trước khi chuyển để có thể đối chiếu.

### 14.3. TRUNC(date) có thể làm mất phạm vi time-of-day

~~~sql
-- Oracle: tiện để phân nhóm theo ngày.
SELECT TRUNC(
  TO_DATE('2026-12-09 23:59:59',
          'YYYY-MM-DD HH24:MI:SS')
) AS day_bucket
FROM dual;
~~~

Nhưng query `WHERE TRUNC(occurred_at)=DATE '2026-12-09'` áp hàm lên cột và có thể làm mất cơ hội dùng ordinary index trên cột timestamp/date, nếu không có function-based index/optimizer rewrite thích hợp. Viết half-open filter trên **cùng logical time contract** khi đúng:

~~~sql
-- Oracle: tốt cho DATE đang chứa local date-time fields.
SELECT *
FROM oracle_local_events
WHERE local_occurred_at >= DATE '2026-12-09'
  AND local_occurred_at < DATE '2026-12-10';
~~~

Đây là query pattern trên bảng giả định. **Không** so trực tiếp local date-time của nhiều timezones như instant UTC; local time semantics cần source timezone trước.

### 14.4. FORMAT không phải data semantics

`NLS_DATE_FORMAT` và `NLS_TIMESTAMP_FORMAT` ảnh hưởng hiển thị/implicit parsing, không biến Oracle DATE thành kiểu chỉ lưu ngày. Dùng typed bind parameters, explicit format masks và tránh implicit string-to-date trong joins/filters.

## 15. BigQuery GoogleSQL: TIMESTAMP là instant, DATETIME là local

### 15.1. Cùng local time, explicit timezone tạo instant

~~~sql
-- BigQuery GoogleSQL.
SELECT
  DATETIME '2026-12-09 09:00:00' AS local_fields,
  TIMESTAMP(
    DATETIME '2026-12-09 09:00:00',
    'Asia/Ho_Chi_Minh'
  ) AS event_instant_utc,
  DATE(
    TIMESTAMP '2026-12-09 23:30:00+00',
    'Asia/Ho_Chi_Minh'
  ) AS hcm_local_date;
~~~

Kỳ vọng `event_instant_utc=2026-12-09 02:00:00 UTC` và `hcm_local_date=2026-12-10`. Nếu gọi `DATE(timestamp)` mà không chỉ zone, ngày theo UTC có thể khác business calendar mong muốn.

### 15.2. Half-open filter với local date boundaries

~~~sql
-- BigQuery GoogleSQL, bảng giả định project.dataset.events.
SELECT COUNT(*) AS local_day_events
FROM `project.dataset.events`
WHERE occurred_at >= TIMESTAMP(
    DATETIME '2026-12-09 00:00:00',
    'Asia/Ho_Chi_Minh')
  AND occurred_at < TIMESTAMP(
    DATETIME '2026-12-10 00:00:00',
    'Asia/Ho_Chi_Minh');
~~~

Chú ý khi viết vào thực tế: tên bảng BigQuery trong SQL cần identifier quoting phù hợp và quyền dataset; **đừng** biến table name hoặc project name do user truyền thành chuỗi SQL arbitrary. Nếu `occurred_at` dùng partitioned TIMESTAMP, giới hạn rõ time range có thể hỗ trợ partition pruning và giảm bytes scanned, nhưng tính đúng nghiệp vụ luôn phải được kiểm cùng expected source scopes.

### 15.3. SAFE_CAST không phải PASS

~~~sql
-- BigQuery GoogleSQL.
WITH raw AS (
  SELECT '2026-12-09' AS date_text UNION ALL
  SELECT 'not-a-date' AS date_text UNION ALL
  SELECT CAST(NULL AS STRING) AS date_text
)
SELECT date_text,
       SAFE_CAST(date_text AS DATE) AS parsed_date,
       CASE
         WHEN date_text IS NULL THEN 'MISSING'
         WHEN SAFE_CAST(date_text AS DATE) IS NULL
           THEN 'INVALID_DATE_TEXT'
         ELSE 'VALID'
       END AS date_rule
FROM raw;
~~~

Kỳ vọng 1 VALID, 1 INVALID_DATE_TEXT và 1 MISSING. Nếu chỉ `WHERE SAFE_CAST(date_text AS DATE) IS NOT NULL` rồi tính `COUNT(*)`, lỗi parse và NULL **biến mất khỏi denominator**. Safe parse giúp query tiếp tục và phân loại lỗi, không tự xác nhận format đúng.

### 15.4. TIMESTAMP_DIFF và precision

`TIMESTAMP_DIFF(end,start,SECOND)` trả số đơn vị integer theo quy tắc hàm, không thay được subsecond elapsed threshold. Với deadline 500ms, cần đơn vị MICROSECOND phù hợp range/precision và kiểm overflow/rounding, không lấy integer seconds 0 rồi kết luận không trễ.

### 15.5. Cluster/partition ảnh hưởng chi phí, không nghĩa

Một query BigQuery nhanh/rẻ hơn nhờ partition pruning/cluster pruning phải cho cùng exact eligible keyset và findings. Nếu thêm filter ingestion date vào event-time/business-date rule làm mất late arrivals, đó là **lỗi semantic** dù bytes scanned giảm 99%.

## 16. SQLite: tự quy định storage representation cho thời gian

### 16.1. Ba cách biểu diễn ngày giờ

SQLite thường lưu time dưới dạng:

~~~text
TEXT    "2026-12-09T02:00:00Z"
INTEGER 1796781600  (Unix seconds, chỉ ví dụ)
REAL    Julian day number
~~~

Số `1796781600` ở bảng trên chỉ mang tính minh họa cho kiểu INTEGER; khi làm phép kiểm, **không tin số epoch gõ tay**, phải tính từ instant chuẩn rồi xác minh. SQLite không có storage class DATETIME có timezone tự động giống PostgreSQL `timestamptz`; cần schema contract về ISO format, UTC offset, precision và unit.

### 16.2. Hàm datetime và offset

~~~sql
-- SQLite: input có offset +07, kết quả thường chuẩn về UTC.
SELECT
  datetime('2026-12-09 09:00:00+07:00')
      AS converted_utc,
  strftime('%s','2026-12-09 09:00:00+07:00')
      AS unix_epoch_seconds,
  date('2026-12-09T23:30:00Z')
      AS utc_calendar_date;
~~~

Kỳ vọng `converted_utc='2026-12-09 02:00:00'`. Nhưng function output kiểu TEXT không tự chứa timezone region/provenance. Đối với multi-region local-day reporting, khuyến nghị application đã pin `ZoneId`, tính half-open UTC bounds rồi bind như instants theo storage policy, thay vì phụ thuộc host `localtime` modifier.

### 16.3. Chuỗi ISO lexicographic sort chỉ có nghĩa khi canonical

ISO-8601 timestamps cùng UTC timezone, fixed precision và fixed width có thể sắp lexicographic tương ứng chronology. Nhưng:

~~~text
"2026-12-09 09:00:00+07:00"
"2026-12-09 02:00:00Z"
~~~

biểu diễn cùng instant mà text khác, sort theo string có thể sai chronological order. Nếu có mixed formats/offsets, bắt buộc parse và chuẩn hóa về cùng instant/epoch đơn vị **theo contract**, rồi so; invalid parse ghi finding, không bỏ qua.

### 16.4. Unix seconds, milliseconds, microseconds

Giá trị INTEGER có thể là Unix **seconds**, **milliseconds** hoặc **microseconds**; cùng số mà lệch đơn vị khiến data timeliness sai ba/sáu bậc độ lớn. Mỗi field cần `epoch_unit` trong schema/contract; trước migration kiểm plausible range và cross-check raw ISO timestamps. Không dựa vào “độ dài số” làm rule chính thức khi có historical/future dates.

## 17. Sai khác time zone có thể làm lệch cả sáu chiều DQ

| Chiều DQ | Điều có thể lệch do time semantics | Cách kiểm đúng |
| --- | --- | --- |
| **Completeness** | Một local-day filter bỏ records sát nửa đêm. | Authoritative day-specific expected IDs và half-open instant bounds. |
| **Validity** | Invalid local gap/ambiguous wall clock được tự ép thành instant. | Parse/type + timezone consistency + explicit resolution policy. |
| **Accuracy** | So settlement_amount tại sai business date hoặc FX as-of. | Same business calendar, currency, reference as-of snapshot. |
| **Consistency** | Child event ở 23:30 UTC join sai SCD parent ngày địa phương. | Temporal referential join với cùng zone/instant contract. |
| **Uniqueness** | Một operation chia sang hai partitions khi migrate TZ. | Stable business key, dedup cross-partition theo contract. |
| **Timeliness** | `DATE_DIFF`/`DATEDIFF` dùng calendar boundaries thay elapsed seconds. | Instant-based lag và deadline calendar-based riêng. |

Một migration SQL được xem thành công chỉ khi **tập source keys, tính áp dụng, sai khác và thời hạn** được giữ đúng, không chỉ dữ liệu “convert mà không có lỗi cú pháp”.

## 18. Một fixture DATA_QUALITY để chạy đối chiếu theo khóa

### 18.1. Expected source snapshot và golden labels

Giả sử expected source manifest xác nhận **9 logical IDs** với source snapshot `S1` và policy `DQ-STRING-TIME-v3`:

| ID | Raw identifier | Raw local date-time | Intended finding |
| --- | --- | --- | --- |
| K01 | SQL NULL | `2026-12-09 09:00:00` | MISSING_IDENTIFIER. |
| K02 | `''` | `2026-12-09 09:00:00` | MISSING_IDENTIFIER theo policy. |
| K03 | `' '` | `2026-12-09 09:00:00` | MISSING_IDENTIFIER theo policy. |
| K04 | `ABC` | `2026-12-09 09:00:00` | Present. |
| K05 | `abc` | `2026-12-09 09:00:00` | Collision K04 nếu case-insensitive. |
| K06 | `ÁBC` | `2026-12-09 09:00:00` | Distinct/collision theo policy. |
| K07 | `'NULL'` literal | `2026-12-09 09:00:00` | Present; không phải SQL NULL. |
| K08 | NBSP U+00A0 | `2026-12-09 09:00:00` | INVALID_UNICODE_WHITESPACE. |
| K09 | `XYZ` | `2026-03-08 02:30:00`, New York | NONEXISTENT_LOCAL_TIME. |

**K02 trong Oracle:** nếu ký tự rỗng đã thành NULL lúc lưu `VARCHAR2`, phải giữ provenance `source_value_kind=EMPTY_STRING` từ ingest mới có thể tách K01/K02. Không thể truy lại lịch sử giá trị rỗng từ một column đã bị collapse.

### 18.2. PostgreSQL fixture tái chạy được

~~~sql
CREATE TEMP TABLE dq_crossdb_raw (
  logical_id TEXT PRIMARY KEY,
  identifier_value TEXT,
  source_kind TEXT NOT NULL,
  local_time_text TEXT NOT NULL,
  event_zone_id TEXT NOT NULL
);

INSERT INTO dq_crossdb_raw VALUES
 ('K01',NULL,'SQL_NULL',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K02','','EMPTY_STRING',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K03',' ','ASCII_SPACE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K04','ABC','VALUE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K05','abc','VALUE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K06','ÁBC','VALUE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K07','NULL','VALUE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K08',U&'\00A0','UNICODE_SPACE',
  '2026-12-09 09:00:00','Asia/Ho_Chi_Minh'),
 ('K09','XYZ','VALUE',
  '2026-03-08 02:30:00','America/New_York');
~~~

`source_kind` là fixture provenance; production phải kiểm tính xác thực của nguồn. Bộ data cho phép giữ input intent khi target engine có cách lưu chuỗi rỗng khác.

### 18.3. Presence rule có kết quả độc lập với SQL default collation

~~~sql
-- PostgreSQL, áp cùng policy lên 9 eligible IDs.
SELECT logical_id,
  CASE
    WHEN source_kind='SQL_NULL' OR identifier_value IS NULL
      THEN 'MISSING_SQL_NULL'
    WHEN source_kind='EMPTY_STRING' OR identifier_value=''
      THEN 'MISSING_EMPTY_STRING'
    WHEN source_kind='ASCII_SPACE'
         OR btrim(identifier_value,' ')=''
      THEN 'MISSING_ASCII_SPACE'
    WHEN source_kind='UNICODE_SPACE'
      THEN 'INVALID_UNICODE_WHITESPACE'
    ELSE 'PRESENT_FOR_NEXT_RULE'
  END AS presence_result
FROM dq_crossdb_raw
ORDER BY logical_id;
~~~

Kỳ vọng **3 missing IDs K01–K03**, **1 invalid whitespace K08**, **5 present K04–K07,K09**. Trong 5 present, K04/K05 có thể canonical-collide và K09 có invalid local time. Không coi `PRESENT` là PASS của toàn bộ validity/accuracy.

### 18.4. Metric tách đủ mẫu số

~~~sql
WITH classified AS (
  SELECT logical_id,
    CASE
      WHEN source_kind IN (
        'SQL_NULL','EMPTY_STRING','ASCII_SPACE'
      ) THEN 'MISSING'
      WHEN source_kind='UNICODE_SPACE' THEN 'INVALID'
      ELSE 'PRESENT'
    END AS presence_class
  FROM dq_crossdb_raw
)
SELECT COUNT(*) AS eligible_ids,
       COUNT(*) FILTER (WHERE presence_class='MISSING')
         AS missing_ids,
       COUNT(*) FILTER (WHERE presence_class='INVALID')
         AS invalid_ids,
       COUNT(*) FILTER (WHERE presence_class='PRESENT')
         AS present_ids
FROM classified;
~~~

Kỳ vọng `9/3/1/5`. `COUNT(identifier_value)` không có cùng ý nghĩa với contract-driven presence count, đặc biệt khi target import đã thay đổi empty-string representation. Nếu target import làm mất K02 hoặc thêm một duplicate ID, expected-keyset/multiplicity check phải FAIL.

## 19. Ảnh hưởng tới từng chiều của DATA_QUALITY

### 19.1. Completeness

Chỉ dùng `IS NULL`:

- PostgreSQL, MySQL, BigQuery và SQLite có thể chỉ phân loại K01 là NULL.
- Oracle có thể cho K01 và K02 cùng NULL sau khi lưu VARCHAR2.
- Theo policy, K03 blank cũng missing bất kể engine.

Phép đo hợp đồng đúng là **3 missing/9 eligible IDs**, không phải chọn engine có `COUNT(identifier)` lớn hơn rồi kết luận dữ liệu “đầy đủ hơn”. Missing expected records ngoài bảng actual phải dựa vào **source registry/keyset độc lập**.

### 19.2. Validity

Một checker regex hoặc safe cast chỉ lọc success rows làm invalid dates biến mất. Phân:

~~~text
input SQL NULL        -> MISSING
empty date_text       -> MISSING or INVALID per contract
date_text 2026-02-30 -> INVALID_DATE (calendar impossible)
local DST gap         -> INVALID_LOCAL_TIME
parse library crashed -> CHECK_ERROR / UNKNOWN
~~~

`2026-02-30` có dạng YYYY-MM-DD nhưng là một ngày không tồn tại. Hãy parse calendar values có kiểm soát; regular expression không tự đủ để xác nhận ngày có thật.

### 19.3. Accuracy

Hai amount fields cùng NULL có thể null-safe equal nhưng bắt buộc có amount thì **completeness FAIL**; accuracy không tự PASS:

~~~text
source_amount=NULL
ledger_amount=NULL
null_safe_equal=TRUE
completeness=FAIL
accuracy=NOT_EVALUABLE or FAIL by policy
~~~

Khi so amount, currency, units, effective reference time và snapshot phải đồng nhất. Khác session timezone không được đổi source/reference as-of ngày nghiệp vụ.

### 19.4. Consistency

Một nullable foreign key cần tách:

~~~text
INVALID_NULL_REFERENCE_KEY
MISSING_PARENT_AFTER_FINALITY
REFERENCE_PENDING
AMBIGUOUS_PARENT_MULTI_MATCH
~~~

Không đặt parent filter sai vào outer `WHERE` của `LEFT JOIN` khiến missing records bị loại. Nếu child/parent dùng hai collations/canonicalizers khác nhau, join có thể tạo false orphan hoặc false match; phải cùng contract và xem evidence.

### 19.5. Uniqueness

Một UNIQUE constraint có thể cho nhiều NULL (PostgreSQL/MySQL/SQLite), có thể chỉ cho một NULL (SQL Server single nullable unique key), còn collation có thể gộp `ABC/abc`. DQ uniqueness phải kiểm **business identity + tenant/source/revision policy**, không đo bằng số database constraint violations đơn thuần. Chỉ có receipts trùng không đồng nghĩa double business side effect.

### 19.6. Timeliness

Nếu event local time nằm trong DST gap/overlap hoặc không có timezone, instant chưa rõ:

~~~text
event_instant = UNKNOWN / AMBIGUOUS
ingested_instant = known UTC instant
elapsed_lag = UNKNOWN until event time is resolved
~~~

Không lấy hiệu hai local date-time fields rồi báo timeliness PASS. Với calendar deadline, phải chuyển business local deadline thành instant theo zone/rules và so với usable-ready instant; giữ cả historical deadline và current result.

### 19.7. Critical regression không được weighted score bù

Một migration có 99,9% records giống cũ nhưng gộp sai một account/customer ID hoặc bỏ một expected event có thể tạo hậu quả nghiêm trọng. Critical key collisions, missing source, wrong timestamp cutoff và mandatory checker gaps là **hard gates**; không được bù bằng aggregate DQ score.

## 20. Query patterns cho portability và exact reconciliation

### 20.1. So tập khóa theo cả hai chiều

~~~text
source key = tenant/source/business_date/logical_id
target key = tenant/source/business_date/logical_id

compare:
  source_minus_target
  target_minus_source
  multiplicity per full business key
  null/blank/invalid keys
  canonicalization collisions
  per-rule outcomes and reason codes
  source/reference snapshot IDs
~~~

Hai bảng có cùng COUNT có thể một missing + một extra bù nhau. Set operators khác nhau theo dialect/version (EXCEPT, MINUS, EXCEPT ALL); **đừng** giả mọi engine hỗ trợ cùng một cú pháp hoặc cùng NULL/collation behavior.

### 20.2. PostgreSQL: EXCEPT hai chiều

~~~sql
WITH old_keys(id) AS (
  VALUES ('K01'),('K02'),('K03')
),
new_keys(id) AS (
  VALUES ('K01'),('K03'),('K99')
),
missing AS (
  SELECT id FROM old_keys
  EXCEPT SELECT id FROM new_keys
),
extra AS (
  SELECT id FROM new_keys
  EXCEPT SELECT id FROM old_keys
)
SELECT 'MISSING' AS finding,id FROM missing
UNION ALL
SELECT 'EXTRA',id FROM extra
ORDER BY finding,id;
~~~

Kỳ vọng `MISSING K02` và `EXTRA K99` dù hai bên cùng 3 records. `EXCEPT` dạng set không giữ multiplicity của duplicate keys; kiểm `COUNT(*) GROUP BY full key` hoặc `EXCEPT ALL` trong engine hỗ trợ khi cần.

### 20.3. NOT EXISTS thường phù hợp hơn NOT IN

~~~sql
-- Conceptual query pattern; :tenant/:day là bind placeholders
-- mang tính minh họa, không phải cú pháp chung của mọi driver.
SELECT e.logical_id
FROM expected_keys AS e
WHERE e.tenant_id=:tenant
  AND e.business_date=:day
  AND NOT EXISTS (
    SELECT 1 FROM observed_keys AS o
    WHERE o.tenant_id=e.tenant_id
      AND o.source_system=e.source_system
      AND o.business_date=e.business_date
      AND o.logical_id=e.logical_id
  );
~~~

JDBC thường dùng placeholders `?`, BigQuery có named parameters, SQL Server tooling dùng dạng khác. Bind types đúng và kiểm nguồn expected. Null business keys phải được phân loại riêng trước khi dùng equality; không dùng null-safe JOIN để match hai invalid missing keys.

### 20.4. Denominator phải là business population, không là SQL convenience

\[
\text{missing rate}=
\frac{\text{distinct eligible business IDs marked missing}}
     {\text{distinct eligible business IDs}}.
\]

Một pipeline lấy mẫu số từ `COUNT(non_null_column)` trên target có thể thay đổi chỉ vì Oracle xử lý empty string khác PostgreSQL. Expected eligible business IDs phải được xác định theo contract/source snapshot độc lập, rồi kiểm bao phủ từng key.

### 20.5. NULL-safe compare trên JOIN không tự là solution

Thay `child.key=parent.key` bằng null-safe compare sẽ khiến **hai NULL keys có thể join với nhau**, tạo false parent. Với foreign-key DQ, NULL key phải được phân loại invalid/not-applicable theo policy trước; null-safe compare thường phù hợp hơn cho **value reconciliation** nếu rule nêu rõ NULL-pair semantics. Join-key equality, missing field và missing parent là ba câu hỏi riêng.

## 21. Java 17+: phân loại null và Unicode theo hợp đồng

### 21.1. SQL dialect adapter không thay business contract

Một số nhóm cố giải bài toán bằng cách đổi `LOWER` thành `ILIKE`, `NVL` thành `COALESCE` hoặc `timestamp` thành `datetime`. Những phép đổi tên này **chưa đủ**: dữ liệu đã bị target cast, collation hay timezone thay đổi trước khi query cũng có thể gây sai lệch. Java có thể làm **trusted canonicalization/classification boundary** chung, nhưng phải định nghĩa policy/version và kiểm đồng nhất Java runtime Unicode/tzdb giữa environments.

### 21.2. Java phân loại presence mà không đồng nhất mọi whitespace

~~~java
import java.util.Objects;

public final class DqPresenceRules {
    private DqPresenceRules() {}

    public enum ValueKind {
        SQL_NULL,
        EMPTY_STRING,
        ASCII_SPACES_ONLY,
        UNICODE_SPACE_ONLY,
        NONEMPTY_VALUE
    }

    public static ValueKind classify(String value) {
        if (value == null) {
            return ValueKind.SQL_NULL;
        }
        if (value.isEmpty()) {
            return ValueKind.EMPTY_STRING;
        }
        if (value.codePoints().allMatch(cp -> cp == 0x20)) {
            return ValueKind.ASCII_SPACES_ONLY;
        }
        if (value.codePoints().allMatch(cp ->
                Character.isWhitespace(cp)
                || Character.isSpaceChar(cp))) {
            return ValueKind.UNICODE_SPACE_ONLY;
        }
        return ValueKind.NONEMPTY_VALUE;
    }

    public static boolean isMissingByPolicy(ValueKind kind) {
        Objects.requireNonNull(kind);
        return switch (kind) {
            case SQL_NULL, EMPTY_STRING, ASCII_SPACES_ONLY
                -> true;
            case UNICODE_SPACE_ONLY, NONEMPTY_VALUE
                -> false;
        };
    }
}
~~~

Mục đích là **có lớp phân loại riêng**, không tuyên `Character.isWhitespace` bao phủ mọi invisible code point. U+00A0 thuộc `isSpaceChar`, nhưng U+200B thường không thuộc hai nhóm này; nếu business policy yêu cầu reject U+200B, thêm rule cho forbidden code points riêng. Java `String.isBlank()` không tự là Unicode policy hoàn chỉnh.

### 21.3. Nếu Oracle đã đổi empty thành NULL thì Java không tự phục hồi

JDBC `rs.getString()` từ Oracle character column chứa NULL không thể biết input gốc là `''` hay SQL NULL khi engine đã collapse. Muốn giữ provenance:

~~~text
ingestion payload.kind = SQL_NULL / EMPTY / VALUE
trusted importer classifies before database coercion
database stores kind in separate protected metadata column
DQ engine uses kind + value according to policy version
~~~

Nếu metadata không có, đánh dấu `UNKNOWN_SOURCE_REPRESENTATION` hoặc `NOT_RECONSTRUCTABLE` tùy policy; không đoán empty từ NULL bằng một heuristic thiếu bằng chứng.

### 21.4. Chuẩn hóa NFC và lowercase có giới hạn

~~~java
import java.text.Normalizer;
import java.util.Locale;

public final class DqCanonicalizer {
    private DqCanonicalizer() {}

    public static String nfcAndLowerForApprovedDomain(
            String raw) {
        if (raw == null) {
            return null;
        }
        return Normalizer.normalize(
            raw, Normalizer.Form.NFC
        ).toLowerCase(Locale.ROOT);
    }
}
~~~

Ví dụ **không** tự áp cho email/account/customer IDs. `toLowerCase(Locale.ROOT)` không thực hiện mọi quy tắc **full Unicode case folding** (ví dụ đặc thù `ß` và locale-sensitive mappings) và normalization không tự loại dấu. Nếu contract đòi Unicode casefold đầy đủ hoặc locale-specific collation, cần thư viện/quy chuẩn được phê duyệt và golden cases. Lưu raw, canonical value, algorithm/version, provenance và collision decision riêng nếu được phép.

### 21.5. Objects.equals cho NULL không đồng nghĩa data PASS

~~~java
import java.util.Objects;

public final class DqNullableComparison {
    private DqNullableComparison() {}

    public enum FieldResult {
        MISSING_REQUIRED,
        EQUAL,
        DIFFERENT
    }

    public static FieldResult compareRequired(
            String source, String reference) {
        if (source == null || reference == null) {
            return FieldResult.MISSING_REQUIRED;
        }
        return Objects.equals(source, reference)
            ? FieldResult.EQUAL
            : FieldResult.DIFFERENT;
    }
}
~~~

Nếu cả hai NULL, `Objects.equals(null,null)` là TRUE nhưng **business-required field** vẫn `MISSING_REQUIRED`; vì thế code kiểm presence trước equality. Với optional fields, có thể cho cả hai NULL là `NOT_APPLICABLE` và không đưa vào denominator, tùy rule.

### 21.6. Giữ typed values khi ghi DQ metric

~~~text
record:
  rule_id
  rule_version
  dimension
  eligible_key_count
  measured_key_count
  invalid_key_count
  null_key_count
  source_snapshot_id
  reference_snapshot_id
  normalization_policy_version
  measurement_state
  outcome
~~~

Không convert `UNKNOWN` thành số 0 cho một cột count nullable chỉ vì Java primitive `long` không chứa null; cần phân biệt **đã đo 0** với **chưa đo**. Đây là lỗi rất phổ biến khi ánh xạ SQL NULL sang `ResultSet.getLong()`.

## 22. Java JDBC: giữ NULL và time types đúng

### 22.1. ResultSet.getLong trả 0 cho SQL NULL trừ khi kiểm wasNull()

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class DqJdbcNullableNumbers {
    private DqJdbcNullableNumbers() {}

    // Trả Long nullable có chủ đích. Trong DQ measurement
    // NULL nghĩa là chưa biết/không đo được, KHÔNG phải 0.
    public static Long readNullableLong(
            ResultSet rs, String column) throws SQLException {
        long value = rs.getLong(column);
        return rs.wasNull() ? null : value;
    }
}
~~~

JDBC `getLong()` trả primitive 0 cho SQL NULL; thiếu `wasNull()` có thể tạo false zero-invalid, false expected=0, hoặc khiến 0/0 thành một metric bị gán sai. Khi query checker lỗi và không có result, **đừng** tạo một row metric mặc định `invalid_count=0`: ghi `CHECK_ERROR` hoặc `MISSING_RESULT` riêng.

### 22.2. java.time với local-day window

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

public final class DqTimeWindows {
    private DqTimeWindows() {}

    public record InstantWindow(
            Instant startInclusive,
            Instant endExclusive) {
        public InstantWindow {
            Objects.requireNonNull(startInclusive);
            Objects.requireNonNull(endExclusive);
            if (!startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException(
                    "Invalid half-open time window");
            }
        }
    }

    public static InstantWindow calendarDay(
            LocalDate date, ZoneId zone) {
        Objects.requireNonNull(date);
        Objects.requireNonNull(zone);

        // Lấy hai local-midnight boundaries từ ZoneRules,
        // không cộng 86400 giây vào start instant.
        Instant start = date.atStartOfDay(zone).toInstant();
        Instant end = date.plusDays(1)
            .atStartOfDay(zone).toInstant();
        return new InstantWindow(start,end);
    }

    public static long elapsedSeconds(InstantWindow w) {
        return Duration.between(
            w.startInclusive(),w.endExclusive()).getSeconds();
    }
}
~~~

`atStartOfDay(zone)` chọn thời điểm bắt đầu ngày hợp lệ theo `ZoneRules`; khi local midnight nằm trong gap, API có logic điều chỉnh. **Đó là một lựa chọn policy tiềm ẩn**, không phải giải pháp cho mọi trường hợp local timestamp mơ hồ. Nếu hệ thống yêu cầu reject midnight-gap hoặc xác minh original local fields, cần kiểm `getValidOffsets` và rule riêng.

### 22.3. Test ngày DST dùng Java 17

~~~java
import java.time.LocalDate;
import java.time.ZoneId;

public final class DqDstDemo {
    public static void main(String[] args) {
        ZoneId ny = ZoneId.of("America/New_York");
        long spring =
            DqTimeWindows.elapsedSeconds(
                DqTimeWindows.calendarDay(
                    LocalDate.of(2026,3,8),ny));
        long fall =
            DqTimeWindows.elapsedSeconds(
                DqTimeWindows.calendarDay(
                    LocalDate.of(2026,11,1),ny));

        if (spring != 23L*3600L
                || fall != 25L*3600L) {
            throw new AssertionError(
                "Timezone database or conversion changed");
        }
    }
}
~~~

Với timezone rules dự kiến, spring day dài 23h, fall day dài 25h. Nếu test đổi outcome vì tzdb cập nhật, cần đánh giá thay đổi rules, không tự “sửa” bằng hard-coded 24 giờ. Giữ local calendar policy và timezone rules version trong evidence.

### 22.4. Strict validation khi local time nằm trong gap/overlap

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public final class DqLocalInstantResolver {
    private DqLocalInstantResolver() {}

    public static ZoneOffset requireUnambiguousOffset(
            LocalDateTime local, ZoneId zone) {
        List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);

        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                offsets.isEmpty()
                   ? "NONEXISTENT_LOCAL_TIME"
                   : "AMBIGUOUS_LOCAL_TIME");
        }
        return offsets.get(0);
    }
}
~~~

Ví dụ *chủ ý reject* gap/overlap khi source không có explicit offset. Một domain khác có thể cho phép chọn earlier/later occurrence nếu được source contract xác nhận; phải ghi quyết định và version, không âm thầm lấy default.

### 22.5. Bind UTC instant đúng JDBC driver/dialect

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

public final class DqPgInstantQuery {
    private DqPgInstantQuery() {}

    // Example specifically for a PostgreSQL TIMESTAMPTZ column,
    // JDBC 4.2 driver hỗ trợ OffsetDateTime binding.
    public static long countWindow(
            Connection connection,
            DqTimeWindows.InstantWindow w)
            throws SQLException {
        final String sql = """
            SELECT COUNT(*)
            FROM protected_events
            WHERE occurred_at >= ?
              AND occurred_at < ?
            """;

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setObject(1,
                OffsetDateTime.ofInstant(
                    w.startInclusive(),ZoneOffset.UTC));
            ps.setObject(2,
                OffsetDateTime.ofInstant(
                    w.endExclusive(),ZoneOffset.UTC));
            ps.setQueryTimeout(30);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                        "Missing count result");
                }
                return rs.getLong(1);
            }
        }
    }
}
~~~

Ví dụ là **PostgreSQL-specific query pattern** trên bảng giả định `protected_events`. JDBC `setObject(OffsetDateTime)` mapping phụ thuộc driver/engine và target SQL type; không sao chép nguyên cho MySQL DATETIME, SQL Server datetime2 hay Oracle DATE rồi giả UTC semantics được giữ. Dùng dialect adapter đã kiểm, bind DATE/LocalDateTime/OffsetDateTime theo logical type, và pin session timezone khi bắt buộc.

Nếu query timeout/permission fail hoặc replica thiếu source snapshot, **trả CHECK_ERROR/PENDING**, không catch exception rồi return 0.

## 23. Những hàm tên giống nhau nhưng NULL semantics khác

### 23.1. CONCAT và toán tử nối chuỗi

Một rule ghép `tenant_id` và `customer_id` thành khóa có thể lệch:

| Engine/hàm | Khi argument NULL | Rủi ro |
| --- | --- | --- |
| PostgreSQL `a || b` | Trả NULL. | Mất toàn composite key. |
| PostgreSQL `CONCAT(a,b)` | Thường bỏ qua NULL. | Null và empty có thể trộn. |
| MySQL `CONCAT(a,b)` | Trả NULL nếu bất kỳ argument NULL. | Khác PostgreSQL CONCAT. |
| MySQL `CONCAT_WS` | Thường bỏ qua NULL arguments. | Mất vị trí trường. |
| SQL Server `CONCAT` | Chuyển NULL thành empty. | Dễ va chạm. |
| Oracle `a || b` | Chuỗi rỗng/NULL có semantics riêng. | Null-key có thể biến mất. |

Đừng tạo business identity bằng nối string không escape:

~~~text
("A","BC") -> "ABC"
("AB","C") -> "ABC"
~~~

Hai keys khác nhau bị va chạm. Dùng composite columns, hoặc canonical encoder có field tags, length prefixes và explicit null markers với version/approval.

### 23.2. GREATEST/LEAST và NULL

PostgreSQL thường bỏ qua NULL arguments trong `GREATEST/LEAST` khi còn non-NULL; MySQL, Oracle, BigQuery có thể trả NULL nếu có argument NULL; SQL Server ở phiên bản hỗ trợ có quy tắc khác. Không dùng `GREATEST(event_at,ingested_at)` để chọn “latest instant” xuyên engines khi một timestamp required missing.

~~~sql
-- PostgreSQL.
SELECT GREATEST(NULL::INTEGER,5) AS result;
~~~

Nếu field bắt buộc thiếu, ghi `MISSING_TIMESTAMP` thay vì coi giá trị còn lại là đầy đủ.

### 23.3. LIKE và regular expressions

| Chủ đề | Ví dụ | Kiểm soát |
| --- | --- | --- |
| `LIKE` và collation | `'ABC' LIKE 'abc'` | Case/accent rules. |
| PostgreSQL `ILIKE` | `col ILIKE 'a%'` | Không portable. |
| Pattern escaping | Literal `%`, `_`, `[` | Escape syntax, bound pattern. |
| REGEXP | Unicode classes, anchors | Engine/version semantics. |
| Trailing blanks | `'abc ' LIKE 'abc'` | CHAR/VARCHAR/collation. |
| Numeric-to-text cast | Numeric pattern check | Không biến invalid type thành valid. |

Regex chỉ kiểm hình dạng, không xác minh địa chỉ email/tham chiếu nguồn thật.

### 23.4. TRY_CAST, SAFE_CAST và conversion warnings

| Engine | Công cụ thường có | Cảnh báo |
| --- | --- | --- |
| BigQuery | `SAFE_CAST` | Invalid và NULL input đều có thể thành NULL. |
| SQL Server | `TRY_CAST`, `TRY_CONVERT` | Style/locale/precision. |
| PostgreSQL | Validated parsing/function được review | Không mặc định có portable TRY_CAST. |
| Oracle | Conversion functions theo version | Explicit format masks/NLS. |
| MySQL | CAST/STR_TO_DATE tùy SQL mode | Warnings, truncation, strictness. |
| SQLite | CAST với type affinity | Invalid numeric text có thể thành 0. |

Khi `SAFE_CAST(date_text AS DATE) IS NULL`, phân biệt missing input với malformed text và checker failure. Không lọc thành công rồi bỏ invalid rows khỏi denominator.

### 23.5. Collation ảnh hưởng index và JOIN

Đổi collation có thể tạo unique collision, đổi parent/child join cardinality, đổi `DISTINCT` counts, đổi `ORDER BY LIMIT 1` current revision và khiến planner không dùng index trước đó. So exact business keys/findings/snapshots trước khi tối ưu performance; không chỉ kiểm UI sort order.

## 24. Differential testing giữa SQL engines

### 24.1. Một fixture nhiều dialect, một business policy

~~~text
Canonical synthetic fixtures
    -> engine-specific fixture loader
    -> engine-specific SQL adapter
    -> typed observations with provenance
    -> rule policy evaluator
    -> compare case_id + outcome/reason/metric
    -> MATCH / INTENDED_DIFF / REGRESSION / CHECK_ERROR
~~~

Normalized observation **không được xóa thông tin đang cần kiểm**. Ví dụ khi test Oracle empty-string collapse, cần giữ source_kind trước khi load để biết khác biệt; nếu xóa provenance trước so sánh thì checker đã che sai lệch.

### 24.2. Metadata của mỗi test

~~~text
test_case_id / engine_name / engine_version
connection driver version
database/column/session collation
character set / normalization policy version
SQL data types / precision
session timezone / timezone rules version
raw fixture kind / input encoding (synthetic)
source/reference snapshot IDs
rule ID / version / expected result / actual result
execution status / error code
test run ID / checked at / evidence reference
~~~

SQL timeout, permission error, missing required table hoặc test không chạy → `CHECK_ERROR/MISSING_RESULT`, không phải “zero mismatches”.

### 24.3. Tách engine behavior và business semantic tests

**Engine behavior:**

~~~text
Oracle VARCHAR2 empty input -> stored NULL?
MySQL selected collation PAD SPACE / NO PAD?
SQL Server trailing-space comparison for VARCHAR?
PostgreSQL timestamptz display under session timezone?
BigQuery DATE(timestamp,explicit timezone) output?
SQLite epoch / offset conversion?
~~~

**Business semantic:**

~~~text
K01,K02,K03 -> MISSING
K08 -> INVALID_UNICODE_WHITESPACE
K09 -> INVALID_LOCAL_TIME
expected distinct IDs=9
all mandatory cases executed
critical semantic divergence count=0
~~~

Khác biệt engine behavior có thể là expected. Quan trọng là các adapters giữ **outcome theo business policy** khi có đủ source provenance.

### 24.4. Đầu ra phân loại rõ

| Result | Ý nghĩa |
| --- | --- |
| `MATCH` | Outcome/reason đúng contract. |
| `INTENDED_ENGINE_DIFF` | Dialect khác đã biết và được xử lý. |
| `SEMANTIC_REGRESSION` | Output nghiệp vụ khác expected. |
| `INCOMPLETE_FIXTURE` | Không dựng/đọc đủ cases. |
| `CHECK_ERROR` | SQL, driver, permission, parser lỗi. |
| `PENDING_REFERENCE` | Manifest/timezone reference chưa final. |
| `NOT_APPLICABLE` | Không áp dụng theo policy, có lý do. |

`INTENDED_ENGINE_DIFF` chỉ chấp nhận nếu DQ outcomes đúng hoặc owner explicitly approved changed semantics. Không tự bỏ qua một key collision critical.

### 24.5. Golden report hoàn toàn giả lập

~~~text
case_count_expected=9
cases_executed=9
missing_input_classes_verified=3
unicode_whitespace_invalid=1
DST_nonexistent_local_time=1
documented_engine_differences=2
unresolved_semantic_regressions=0
missing_mandatory_results=0
checker_errors=0
result=READY_FOR_REVIEW
~~~

`READY_FOR_REVIEW` chưa đồng nghĩa release. Cần production-like volume, source manifests, privacy/access, scale/performance và owner approval/rollback.

## 25. SQL assertions phải làm quality gate thất bại thật

### 25.1. PostgreSQL: expected vs observed semantic cases

~~~sql
CREATE TEMP TABLE dq_semantic_expected (
  case_id TEXT PRIMARY KEY,
  expected_reason TEXT NOT NULL
);

CREATE TEMP TABLE dq_semantic_observed (
  case_id TEXT PRIMARY KEY,
  actual_reason TEXT,
  execution_state TEXT NOT NULL
);

INSERT INTO dq_semantic_expected VALUES
 ('K01','MISSING_SQL_NULL'),
 ('K02','MISSING_EMPTY_STRING'),
 ('K03','MISSING_ASCII_SPACE'),
 ('K08','INVALID_UNICODE_WHITESPACE'),
 ('K09','INVALID_LOCAL_TIME');

INSERT INTO dq_semantic_observed VALUES
 ('K01','MISSING_SQL_NULL','COMPLETE'),
 ('K02','MISSING_EMPTY_STRING','COMPLETE'),
 ('K03','MISSING_ASCII_SPACE','COMPLETE'),
 ('K08','INVALID_UNICODE_WHITESPACE','COMPLETE'),
 ('K09','VALID_LOCAL_TIME','COMPLETE');

SELECT e.case_id,e.expected_reason,
       o.actual_reason,o.execution_state
FROM dq_semantic_expected AS e
LEFT JOIN dq_semantic_observed AS o
  ON o.case_id=e.case_id
WHERE o.case_id IS NULL
   OR o.execution_state <> 'COMPLETE'
   OR o.actual_reason IS DISTINCT FROM e.expected_reason
ORDER BY e.case_id;
~~~

Kỳ vọng **một mismatch K09**: target cho DST-gap local time là valid. Theo policy minh họa, đây là `SEMANTIC_REGRESSION`, không thể bù bằng 4 matched cases. Ví dụ này mô phỏng adapter đã thu output từ engine khác vào bảng so sánh PostgreSQL, không giả engine khác truy cập chung temp table.

### 25.2. SELECT mismatches không tự làm CI đỏ

~~~sql
-- PostgreSQL: block cố ý FAIL trong lab.
DO $$
DECLARE
  unresolved BIGINT;
BEGIN
  SELECT COUNT(*) INTO unresolved
  FROM dq_semantic_expected AS e
  LEFT JOIN dq_semantic_observed AS o
    ON o.case_id=e.case_id
  WHERE o.case_id IS NULL
     OR o.execution_state <> 'COMPLETE'
     OR o.actual_reason IS DISTINCT FROM e.expected_reason;

  IF unresolved > 0 THEN
    RAISE EXCEPTION
      'Cross-dialect DQ regression: % mismatches',
      unresolved;
  END IF;
END
$$;
~~~

Kỳ vọng `RAISE EXCEPTION`. CI cần propagate SQL errors thành process failure, ví dụ `psql -X -v ON_ERROR_STOP=1`, không `continue-on-error` trên mandatory DQ gates. Đây là test **gây lỗi có chủ đích**, không yêu cầu mọi lệnh trong bài phải exit0.

### 25.3. Bắt lỗi thiếu case và extra case

Một checker trả kết quả 8/9 cases không được báo “0 regressions” rồi PASS:

~~~text
expected_cases=9
executed_cases=8
coverage=8/9=88.89%
missing_result_count=1
measurement_state=MISSING_RESULT/UNKNOWN
release=HOLD
~~~

So **cả expected-minus-observed lẫn observed-minus-expected**, và multiplicity khi duplicate outputs có ý nghĩa. Không chỉ dùng left join một chiều rồi bỏ extra cases.

### 25.4. “No mismatches” khác “not executed”

Runner phải ghi:

~~~text
expected_test_manifest
started_at / completed_at
SQL execution success/error
source and target snapshot IDs
row comparison count and evidence hash
expected vs actual case count
zero tests executed -> FAIL
~~~

Nếu test timeout hoặc không có quyền, không trả `invalid_count=0`; ghi `CHECK_ERROR`/`MISSING_RESULT`. Chỉ công nhận pass sau khi có evidence thực thi **đủ scope và đủ mandatory cases**.

## 26. Sáu mươi trường hợp kiểm thử biên đa hệ quản trị

Mỗi test có **input-kind, engine/version/config, expected policy outcome, actual typed result, source/reference snapshot, executed count, measurement state**. Chạy trên dữ liệu **synthetic**; không dùng email/account/token thật. Các trường hợp được chia theo nhóm để kiểm cả query correctness, engine behaviors, pipeline và regression khi migrate.

### 26.1. Nhóm A — NULL và ba giá trị logic (T01–T15)

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T01** | `NULL = NULL`. | UNKNOWN, không TRUE; dùng `IS NULL` khi check presence. |
| **T02** | `NULL <> 'OK'` trong WHERE. | UNKNOWN bị loại; bổ sung `IS NULL` nếu NULL là violation. |
| **T03** | `NOT (NULL='OK')`. | UNKNOWN, không TRUE. |
| **T04** | `FALSE AND UNKNOWN`. | FALSE theo 3VL. |
| **T05** | `TRUE OR UNKNOWN`. | TRUE theo 3VL. |
| **T06** | `NOT IN` với subquery chứa NULL. | Không giả anti-join đúng; `NOT EXISTS` có behavior cần. |
| **T07** | `NOT EXISTS` expected IDs 1,2,3 vs observed 1,NULL. | Missing keys 2,3. |
| **T08** | `CHECK(price>=0)` với price=NULL. | UNKNOWN có thể được CHECK chấp nhận; cần NOT NULL cho required. |
| **T09** | `COUNT(*)` vs `COUNT(nullable_col)`. | Physical và non-NULL counts khác, denominator rõ. |
| **T10** | `COUNT(DISTINCT col)` có NULL. | NULL thường không tính như non-NULL distinct value. |
| **T11** | `GROUP BY col` chứa hai NULLs. | NULLs cùng group theo grouping semantics. |
| **T12** | `COALESCE(NULL,'UNKNOWN')` và raw `'UNKNOWN'`. | Sentinel collision phát hiện; không dùng làm canonical ID. |
| **T13** | Null-safe equal hai NULL amount required. | Comparator TRUE nhưng completeness FAIL/accuracy không tự PASS. |
| **T14** | Null-safe JOIN hai NULL business keys. | Không tự chấp nhận; invalid NULL key được phân loại riêng. |
| **T15** | Java `ResultSet.getLong()` đọc SQL NULL. | `wasNull()` xác nhận unknown, không biến thành 0. |

### 26.2. Nhóm B — Chuỗi, collation và nullable uniqueness (T16–T30)

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T16** | Oracle VARCHAR2 empty literal `''`. | Thường thành NULL; provenance cần để phân biệt. |
| **T17** | PostgreSQL TEXT empty literal. | Non-NULL, char length 0. |
| **T18** | SQL Server `'abc'='abc '`. | Xác minh padding equality bằng type/collation cụ thể. |
| **T19** | SQL Server `LEN` vs `DATALENGTH`. | Trailing blanks không tự mất khỏi bytes. |
| **T20** | MySQL PAD SPACE vs NO PAD collation. | Metadata/fixtures phát hiện thay đổi equality. |
| **T21** | MySQL null-safe operator `<=>`. | NULL-pairs match; collation vẫn ảnh hưởng text. |
| **T22** | PostgreSQL `IS DISTINCT FROM`. | Boolean đúng cho NULL khác non-NULL. |
| **T23** | SQL Server trước 2022 chạy cú pháp SQL Server 2022. | Version capability fail, cần adapter tương thích. |
| **T24** | SQLite NOCASE so `ABC` và `abc`. | Built-in ASCII ignore case; không áp mặc định Unicode full. |
| **T25** | String NFC `é` vs NFD `e+U+0301`. | Bytes khác; canonical test có version. |
| **T26** | NBSP U+00A0 làm value rỗng trông như blank. | Phân loại theo Unicode policy, không chỉ ASCII TRIM. |
| **T27** | Zero-width U+200B trong chuỗi. | Không mặc định missing; rule invisible-codepoint riêng. |
| **T28** | `'ABC'` vs `'abc'` dưới CI/CS collations. | So sánh thay đổi theo collation; test business identity. |
| **T29** | Unique nullable key ở PostgreSQL/MySQL/SQL Server. | Kiểm mỗi engine/version; không suy portable uniqueness. |
| **T30** | Business key ghép `('A','BC')` vs `('AB','C')`. | Không nối raw strings thiếu tags/length delimiters. |

### 26.3. Nhóm C — Ngày giờ, DST, kiểu và parse (T31–T45)

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T31** | PostgreSQL `timestamptz` hiển thị dưới UTC và Asia/Ho_Chi_Minh. | Instant giữ nguyên; local fields thay đổi. |
| **T32** | PostgreSQL `timestamp without time zone` literal có offset. | Không suy instant đúng khi offset bị bỏ/lost. |
| **T33** | MySQL TIMESTAMP insert +07 và read UTC. | Local display đổi, instant theo session TZ conversion. |
| **T34** | MySQL DATETIME insert +07 và read UTC. | Wall-clock fields không tự chuyển giống TIMESTAMP. |
| **T35** | SQL Server datetimeoffset SWITCHOFFSET +07→UTC. | Instant bất biến, giờ hiển thị đổi. |
| **T36** | SQL Server datetime2 so với datetimeoffset. | Không suy timezone từ datetime2. |
| **T37** | SQL Server DATEDIFF SECOND qua boundary 0,2 giây. | Trả count boundaries; không coi là exact elapsed fraction. |
| **T38** | Oracle DATE có time 09:30. | Time-of-day tồn tại; migrate sang DATE thuần có thể mất. |
| **T39** | Oracle TIMESTAMP WITH LOCAL TIME ZONE ở hai sessions. | Hiển thị theo session, giữ source zone provenance riêng. |
| **T40** | BigQuery TIMESTAMP UTC vs DATETIME local. | Có explicit zone khi chuyển local fields thành instant. |
| **T41** | BigQuery DATE(timestamp) UTC vs DATE(timestamp,zone). | Midnight event có thể sang ngày khác. |
| **T42** | SQLite mixed-offset timestamp TEXT sort. | Lexical order có thể sai chronology; normalize instant. |
| **T43** | Epoch seconds bị hiểu là milliseconds. | Timeliness/date plausibility FAIL, không tự parse valid. |
| **T44** | New York spring 2026 `02:30` local. | INVALID_LOCAL_TIME nếu contract reject nonexistent. |
| **T45** | New York fall 2026 `01:30` local không offset. | AMBIGUOUS_LOCAL_TIME, cần source offset/policy. |

### 26.4. Nhóm D — DQ correctness, pipeline và migration (T46–T60)

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T46** | `BETWEEN 00:00 AND 23:59:59` và row 23:59:59.500. | Lộ omission; dùng half-open next-day bound. |
| **T47** | DST spring calendar day 2026-03-08. | Instant window 23 giờ theo chosen tzdb. |
| **T48** | DST fall calendar day 2026-11-01. | Instant window 25 giờ theo chosen tzdb. |
| **T49** | Required source không gửi bất kỳ rows nào. | Expected source registry báo MISSING/PENDING, không PASS. |
| **T50** | Migration old/new có count bằng nhưng K02 missing, K99 extra. | Exact keyset difference phát hiện cả hai. |
| **T51** | Old engine coi K04/K05 distinct, new collation gộp. | Collision review; không tự merge business IDs. |
| **T52** | Source/referenced amount cùng NULL. | Presence failure, null-safe equal không bù. |
| **T53** | `SAFE_CAST` invalid date trả NULL. | INVALID_DATE, phân biệt SQL NULL source. |
| **T54** | Mandatory checker SQL timeout. | CHECK_ERROR/UNKNOWN; không zero violations. |
| **T55** | Chỉ có 8/9 golden cases được thực thi. | MISSING_RESULT, coverage 88,89%, release HOLD. |
| **T56** | SQL query mismatch trả 1 row nhưng client exit0. | Assertion/runner phải propagate nonzero. |
| **T57** | Collation đổi làm referential JOIN fanout. | COUNT parents/multiplicity test FAIL. |
| **T58** | Read replica snapshot S1, target candidate S2. | Snapshot mismatch, PASS S1 không xác minh S2. |
| **T59** | Test runner chạy zero tests và report success. | Fail-on-zero-tests; unknown coverage. |
| **T60** | DQ score 99,9% nhưng một critical key collision. | Independent hard gate BLOCK. |

### 26.5. Năm mutation drills tổng hợp

**Drill A — NULL/empty collapse**

~~~text
mutation:
  migrate K02 empty string into Oracle VARCHAR2
expected:
  original input-kind provenance is retained
  missing reason still policy-correct
  no false difference with K01
~~~

**Drill B — Collation collision**

~~~text
mutation:
  switch unique business-key comparator from CS to CI
  inject K04=ABC and K05=abc
expected:
  detect canonical collision and impacted joins
  owner resolves before release
~~~

**Drill C — New York DST gap**

~~~text
mutation:
  event local=2026-03-08 02:30,
  zone=America/New_York, source offset missing
expected:
  INVALID_LOCAL_TIME / AMBIGUOUS_INPUT policy,
  not a silently adjusted valid instant
~~~

**Drill D — NOT IN poisoning**

~~~text
expected IDs: 1,2,3
observed IDs: 1,NULL
mutation: use NOT IN instead of NOT EXISTS
expected:
  incorrect missing count detected by golden test
  invalid NULL key also reported
~~~

**Drill E — Checker outage**

~~~text
mutation:
  target DB session cannot access collation metadata
  or SQL verification query times out
expected:
  CHECK_ERROR / UNKNOWN_ENVIRONMENT
  mandatory coverage incomplete
  no PASS based on empty results
~~~

Không chạy chaos/mutation trên production hay dùng PII thật. Kiểm xem **từng test thực sự được thực thi và quan sát đủ sinks**; zero-executed-tests là thất bại kiểm soát chứ không phải PASS.

## 27. Bài tập thực hành

### Bài tập A — NULL, ba giá trị logic và anti-join

Cho:

~~~text
expected IDs = [1,2,3]
observed IDs = [1,NULL]
source required_amount = NULL
reference required_amount = NULL
raw status values = ['OK',NULL,'FAIL']
~~~

**Yêu cầu:**

1. `NULL=NULL` và `NULL<>'OK'` trả gì khi dùng toán tử thường?
2. Vì sao `WHERE status <> 'OK'` không chọn status=NULL?
3. `id NOT IN (1,NULL)` có thể bỏ expected IDs nào?
4. Viết `NOT EXISTS` tìm missing IDs.
5. Có bao nhiêu invalid NULL business keys trong observed?
6. Hai required amounts cùng NULL, null-safe equality TRUE; DQ outcome thế nào?
7. So cú pháp null-safe equality trong PostgreSQL, MySQL, SQL Server 2019.
8. Vì sao `COALESCE(id,'UNKNOWN')` trong JOIN nguy hiểm?
9. UNIQUE nullable khác SQL Server và PostgreSQL ra sao?
10. SQL checker error nhưng report `COUNT(*)=0` có phải PASS?

### Bài tập B — String equality và collation

Giả sử raw strings:

~~~text
K01: NULL
K02: empty string
K03: SPACE U+0020
K04: ABC
K05: abc
K06: ÁBC
K07: literal NULL
K08: U+00A0 NBSP
K09: U+200B zero-width space
~~~

**Yêu cầu:**

1. PostgreSQL/Oracle khác nhau khi lưu K02?
2. `TRIM(value)=''` có bắt mọi K02,K03,K08,K09?
3. SQL Server `'abc'='abc '` thường cho gì?
4. MySQL PAD SPACE/NO PAD ảnh hưởng migration UNIQUE thế nào?
5. So SQL Server CI/CS và MySQL AI/CI; có suy business ID từ collation không?
6. Giải thích NFC vs NFD `é`.
7. Vì sao Java `toLowerCase(Locale.ROOT)` chưa là full Unicode casefold?
8. Vì sao SQL Server `LEN` có thể che trailing spaces?
9. Thiết kế canonicalization policy với version/collision review.
10. Đề xuất ba golden cases cho Unicode/locale.

### Bài tập C — Temporal types và DST

Một event instant `2026-12-09T23:30:00Z`, business timezone `Asia/Ho_Chi_Minh`; nguồn khác gửi local `2026-11-01 01:30` ở `America/New_York` nhưng thiếu offset.

**Yêu cầu:**

1. Ngày local HCM của instant đầu?
2. Vì sao `DATE(ts)` không explicit zone có thể khác target?
3. Độ dài local day 08/03/2026 và 01/11/2026 ở New York?
4. Vì sao 01:30 ngày 01/11 ambiguous?
5. Viết half-open bounds cho ngày 09/12 HCM.
6. PostgreSQL `timestamptz` khác `timestamp` thế nào?
7. MySQL `TIMESTAMP` khác `DATETIME` thế nào?
8. Oracle `DATE` chứa time-of-day không?
9. SQL Server `DATEDIFF(second)` có đo chính xác milliseconds không?
10. SQLite epoch cần thêm metadata gì?

### Bài tập D — Exact migration regression

Old source keys `K01,K02,K03`, new target `K01,K03,K99`; `COUNT(*)` cả hai bằng 3. Target dùng case-insensitive collation làm `ABC` và `abc` equal, nhưng business contract phân biệt.

**Yêu cầu:**

1. Vì sao counts bằng không chứng minh completeness?
2. Viết source-minus-target và target-minus-source.
3. Missing/extra keys nào?
4. Kiểm multiplicity khi EXCEPT chỉ dùng set semantics thế nào?
5. Xử lý collision `ABC/abc` theo business policy?
6. Khi required manifest PENDING, measurement state?
7. 99,9% DQ score nhưng critical ID gộp sai: release?
8. Thiết kế SQL assertion khiến CI thực sự lỗi nếu mismatch.
9. Session settings cần pin?
10. Rollback thế nào nếu collation mới gây UNIQUE conflicts?

### Bài tập E — JDBC, nullable metrics và Unicode

Một service Java 17 có đoạn:

~~~java
long invalid = rs.getLong("invalid_count");
if (invalid == 0) {
    release();
}
~~~

Cột `invalid_count` là SQL NULL do checker chưa hoàn tất.

**Yêu cầu:**

1. `getLong` trả gì và phải dùng thêm phương thức nào?
2. SQL NULL ở metric khác 0 thật thế nào?
3. Viết Java phân loại null/empty/ASCII spaces.
4. U+00A0 có phải ASCII space không?
5. `String.isBlank()` nhận mọi invisible characters không?
6. Vì sao cần giữ source_kind trước Oracle import?
7. Khi bind `OffsetDateTime` vào MySQL DATETIME, nguy cơ nào?
8. `SQLException` làm checker state thành gì?
9. `ZoneRules.getValidOffsets` dùng kiểm trường hợp nào?
10. Cấm raw customer IDs trong logs bằng cách nào?

### Bài tập F — Một test matrix có thể kiểm chứng

CI dự kiến chạy PostgreSQL, MySQL, SQL Server, Oracle, BigQuery và SQLite với 9 golden cases.

**Yêu cầu:**

1. Liệt kê 12 fields test metadata.
2. Phân biệt expected engine behavior vs expected business outcome.
3. Nêu hai intended dialect differences.
4. Nếu 8/9 cases chạy, coverage bằng bao nhiêu?
5. K09 bị coi VALID_LOCAL_TIME: classification?
6. Vì sao query mismatch trả một row nhưng shell exit0 là nguy hiểm?
7. Thiết kế fail-on-zero-tests và missing expected results.
8. Đổi collation, phải so những gì ngoài string equality?
9. Kiểm historical business deadline và current readiness thế nào?
10. Khi raw input provenance không thể phục hồi, báo cáo gì?

### Bài tập G — Tình huống sản phẩm DATA_QUALITY

Một tổ chức đổi engine A sang B:

~~~text
expected business source/day scopes=100
verified source manifests=96
mandatory rule instances=2000
completed instances=1920
checker errors=50
missing rule results=30
synthetic golden semantic cases=60
executed golden cases=57
unresolved critical differences=2

old raw distinct IDs=1000000
new raw distinct IDs=999999
source had one empty string and one SQL NULL
source and target sessions use different timezones
~~~

**Yêu cầu:**

1. Tính source manifest coverage và mandatory rule coverage.
2. Tính golden case coverage.
3. Có thể tuyên migration PASS chưa? Vì sao?
4. Những giả thuyết nào khiến mất một business key?
5. Thiết kế pipeline kiểm exact source/target keysets khi collation và NULL khác.
6. Chọn bốn hard gates trước release.
7. Kiểm sáu chiều DQ theo metrics và scopes nào?
8. Đề xuất rollback an toàn.
9. Runbook khi target không đọc được timezone/collation metadata?
10. Viết executive summary trung thực về coverage và rủi ro.

## 28. Lời giải và cách kiểm tra

### Đáp án A — NULL/anti-join

1. `NULL=NULL` và `NULL<>'OK'` đều trả UNKNOWN (thường hiển thị SQL NULL).
2. `WHERE` chỉ giữ TRUE; UNKNOWN bị loại, nên record status=NULL cần `OR status IS NULL` nếu policy coi đó là lỗi.
3. `NOT IN` có NULL trong tập có thể làm predicate UNKNOWN cho mọi expected value không match non-null set; do đó 2,3 bị bỏ khỏi kết quả missing.
4. Ví dụ:

   ~~~sql
   WITH e(id) AS (VALUES (1),(2),(3)),
        o(id) AS (VALUES (1),(NULL))
   SELECT e.id
   FROM e
   WHERE NOT EXISTS (
     SELECT 1 FROM o WHERE o.id=e.id
   );
   ~~~

   Kết quả 2 và 3.
5. Có **1 observed record với key NULL**, cần báo `INVALID_NULL_KEY` hoặc theo policy; không lặng lẽ drop khi so expected.
6. `NULL-safe equality=TRUE` không thay required completeness: `MISSING_REQUIRED`; accuracy `NOT_EVALUABLE` hoặc FAIL tùy policy, không tự PASS.
7. PostgreSQL `a IS NOT DISTINCT FROM b`; MySQL `a <=> b`; SQL Server 2019 dùng CASE/OR có cả hai NULL, nhưng phải xử lý UNKNOWN khi cần boolean 2 giá trị.
8. Nếu raw key thật là `'UNKNOWN'`, NULL và key thật bị gộp, gây false duplicates/joins.
9. PostgreSQL default UNIQUE cho nhiều NULL, có PostgreSQL 15+ `NULLS NOT DISTINCT`; SQL Server single-column unique thường chỉ một NULL. Business DQ phải test engine/schema/version.
10. Không. Checker error là `CHECK_ERROR/UNKNOWN`, không có bằng chứng zero errors.

### Đáp án B — Chuỗi/collation

1. PostgreSQL `''` khác NULL trên TEXT/VARCHAR; Oracle VARCHAR2 empty thường thành NULL. Muốn giữ khác biệt phải lưu provenance trước khi Oracle import.
2. Không. TRIM default thường nhắm ASCII space nhưng Unicode NBSP/zero-width behavior khác; rỗng Oracle đã thành NULL nên `TRIM(NULL)=''` cho UNKNOWN.
3. Trong SQL Server phổ biến, `'abc'='abc '` là TRUE theo padding comparison; test exact type/collation và `LIKE` riêng.
4. PAD SPACE có thể coi trailing spaces tương đương trong comparison; NO PAD có thể phân biệt. Thay collation làm UNIQUE collisions/duplicates đổi, phải preflight collision scan.
5. `CI` là case-insensitive; `CS` case-sensitive, `AI` accent-insensitive; nhưng business identity chỉ được quyết định theo contract, không lấy default collation làm luật nghiệp vụ.
6. `é` có thể U+00E9 (NFC) hoặc `e` + U+0301 (NFD); grapheme trông tương tự, bytes khác. NFC chuẩn hóa canonical forms; không tự loại dấu.
7. Java `toLowerCase(Locale.ROOT)` là lowercase, không phải full Unicode casefold với mọi đặc thù `ß`, Turkish I, v.v.; cần algorithm/version cụ thể và golden cases.
8. SQL Server `LEN` không tính trailing blanks nhưng `DATALENGTH` có thể tính bytes thật, nên `LEN` không chứng minh cột đã sạch whitespace.
9. Chốt raw domain, canonicalization/Unicode version, allowed transformations, tenant scope, collision policy, audit, migration rollback; không tự gộp customer IDs.
10. Ví dụ NFC/NFD `é`, Turkish dotted/dotless I, NBSP vs ordinary SPACE, zero-width U+200B, `ß` vs `ss`.

### Đáp án C — Thời gian/DST

1. Instant `2026-12-09 23:30Z` ở HCM UTC+07 là **06:30 ngày 10/12**.
2. Không explicit zone, nhiều engines lấy UTC/session zone hoặc date fields khác; local calendar day có thể đổi.
3. New York ngày 08/03/2026 dài **23 giờ** (DST forward), ngày 01/11/2026 dài **25 giờ** (DST backward), theo rules kỳ vọng.
4. 01:30 ngày 01/11 xảy ra hai lần với offset −04/−05, nên thiếu offset không xác định instant duy nhất.
5. Ngày 09/12 HCM: `>=2026-12-08 17:00:00Z` và `<2026-12-09 17:00:00Z`. Dùng local midnight ngày09/10 theo Asia/Ho_Chi_Minh và chuyển zone trước.
6. PostgreSQL timestamptz lưu instant/render theo session TZ; timestamp without TZ giữ local fields, không mang instant.
7. MySQL TIMESTAMP liên quan session timezone conversion; DATETIME giữ local wall-clock fields.
8. Có. Oracle DATE lưu giờ/phút/giây.
9. Không; DATEDIFF(second) đếm boundaries và có thể trả 1 cho elapsed 0,2s. Dùng precision/instant elapsed policy phù hợp.
10. Kiểu storage (TEXT/INTEGER/REAL), epoch unit seconds/millis/micros, timezone/offset, ISO format, precision, canonicalization và source provenance.

### Đáp án D — Migration exactness

1. Một missing và một extra bù nhau giữ COUNT=3.
2. `old EXCEPT new` và `new EXCEPT old` (PostgreSQL); hoặc anti-join NOT EXISTS hai chiều với scoped full business key.
3. `MISSING K02` và `EXTRA K99`.
4. So `COUNT(*) GROUP BY full business key`, dùng `EXCEPT ALL` nơi được hỗ trợ hoặc đối chiếu count-per-key; ordinary set EXCEPT không phát hiện multiplicity.
5. Nếu business ID case-sensitive, `ABC` và `abc` là hai IDs khác; target CI-collation gộp là SEMANTIC_REGRESSION, cần adjusted comparison/column/index contract hoặc reject migration.
6. `PENDING/UNKNOWN`, không PASS vì chưa có authoritative expected finality.
7. BLOCK theo hard gate; weighted 99,9% không bù critical uniqueness/identity.
8. Query mismatch + `DO $$ ... IF mismatch>0 THEN RAISE EXCEPTION END IF` trong PostgreSQL, propagate nonzero exit; hệ khác dùng assertion/testing framework tương thích.
9. Engine/version, collation/type/charset, timezone/NLS/SQL mode, driver, precision, source/reference snapshots, Unicode/tzdb version và policy.
10. Không ép unique index/collation mới trên dữ liệu thật trước collision inventory/owner review; giữ old source snapshot, index migration plan/rollback DDL, tách traffic và dữ liệu đã chuẩn hóa theo version, kiểm dependency references.

### Đáp án E — JDBC và unknown counts

1. `getLong("invalid_count")` trả primitive 0 khi SQL NULL; phải kiểm `rs.wasNull()` ngay sau read hoặc dùng typed nullable mapping đã được driver hỗ trợ/kiểm.
2. Zero thật nghĩa là checker chạy đủ và không tìm invalid; SQL NULL có thể là pending/unavailable metric, không có bằng chứng để PASS.
3. Xem `DqPresenceRules.classify` ở mục 21: kiểm null, isEmpty, U+0020-only, Unicode space/invisible separately, sau đó policy mapping.
4. U+00A0 là NBSP, **không** U+0020 ASCII space; cần Unicode policy riêng.
5. Không. `String.isBlank()` dùng Unicode whitespace criteria có giới hạn; zero-width spaces không tự bị xem blank.
6. Vì Oracle VARCHAR2 có thể collapse empty thành SQL NULL, Java đọc lại không biết input original kind; cần source kind/pre-coercion provenance.
7. OffsetDateTime mang instant+offset, MySQL DATETIME không mang zone. Nếu driver/session chuyển kiểu không được kiểm, có thể lưu wall-clock fields sai instant; cần dialect adapter/typed semantic contract.
8. `SQLException` → `CHECK_ERROR/UNKNOWN` cho mandatory check, không tự return 0.
9. Kiểm local time có 0 valid offsets (gap), 1 (unambiguous), 2 (overlap); phải quyết định reject/choose offset có evidence.
10. Chỉ structured diagnostics với case ID, rule ID, typed reason, snapshot reference, không raw rows/identifiers/tokens; dùng protected evidence vault khi cần.

### Đáp án F — Differential test matrix

1. Metadata: test ID, engine/version, driver, data type, collation, charset, input-kind, source snapshot, reference snapshot, timezone, tzdb version, rule/policy version, expected result, actual result, execution state, evidence ref.
2. Engine behavior = Oracle empty string becomes NULL, MySQL NO PAD, SQLite NOCASE, v.v.; business outcome = K02 phải MISSING, K09 invalid local time theo policy. Adapter có thể tạo outcome đúng dù engine behavior khác.
3. Ví dụ: Oracle empty vs PostgreSQL empty, SQL Server trailing-space equality vs một NO PAD collation, PostgreSQL timestamptz session display, MySQL TIMESTAMP/DATETIME semantics.
4. `8/9≈88,89%`; một missing mandatory case ⇒ `MISSING_RESULT`/HOLD, không 100% PASS.
5. `SEMANTIC_REGRESSION` vì K09 thuộc DST gap và rule yêu cầu INVALID_LOCAL_TIME.
6. SELECT trả một mismatch vẫn là SQL-success nên client exit0; cần assertion/nonzero propagation/CI failure.
7. Expected test registry, executed counters, result hashes, SQL execution statuses, missing/extras/multiplicity. `tests_executed=0` là FAIL và phải được report.
8. Unique collisions, exact keyset, parent/child join cardinality, `GROUP BY`/`DISTINCT`, current revision chosen by ORDER BY, identifier canonicalization and indexes.
9. Lưu historical deadline independent from corrected ready time; kiểm calendar zone và as-of snapshots. Current correctness PASS không sửa historical on-time FAIL.
10. Báo `NOT_RECONSTRUCTABLE/UNKNOWN_SOURCE_REPRESENTATION`, mô tả engine coercion, impacted rule/scope, remediation/request source provenance; không bịa chuỗi rỗng từ NULL.

### Đáp án G — Data Quality migration governance

1. Source manifest coverage `96/100=96%`. Mandatory evaluation coverage `1920/2000=96%`; 80 mandatory instances incomplete: 50 errors, 30 missing results.
2. Golden case coverage `57/60=95%`; 3 cases chưa verified.
3. **Không**: manifest thiếu 4 scopes, mandatory checks thiếu 80, golden cases thiếu 3, và có 2 unresolved critical differences. Migration phải HOLD theo hard gates.
4. Các giả thuyết: Oracle empty→NULL collapse, NULL/empty source key bị drop, collation collision K04/K05, JOIN sai do casefold/padding, timezone/day cutoff loại một event, target UNIQUE/constraint reject một row, SQL NOT IN poisoning, filter chỉ đọc observed/complete source scopes, source snapshot mismatch.
5. Đọc expected input manifest độc lập; giữ raw input kind/tenant/source/business date/full logical ID; tạo canonical keys theo version có collision audit; đối chiếu source-minus-target, target-minus-source, multiplicity, eligibility, outcome/decision theo cùng snapshots, không chỉ counts.
6. Hard gates: tất cả required manifests final/verified; mandatory rule coverage complete; no critical semantic/keyset/identity differences; source/reference snapshot attestation; timezone/collation/config known; privacy/tenant access approved.
7. Completeness: exact expected keys/null required fields. Validity: parse/type/format/Unicode/time gap. Accuracy: per-key fields vs authoritative reference. Consistency: referential/temporal joins. Uniqueness: canonical collisions/operation grain. Timeliness: event→ingest lag và business deadline/calendar. Mỗi metric có denominator, rule version và measurement state.
8. Giữ old serving snapshot và old engine adapter, dual-run/shadow compare, rollback routing/DDL theo change plan khi target chưa pass; không ghi đè historical data hoặc xóa source evidence trước verified cutover.
9. Dừng semantic attestation cho impacted rules, ghi `CHECK_ERROR/UNKNOWN_ENVIRONMENT`; kiểm auth/metadata permissions, thu config từ trusted deployment/source, chạy synthetic probes, rollback/HOLD nếu critical.
10. Executive summary mẫu:

   > Bản thử chuyển hệ có 96/100 expected source manifests được xác minh (96%), 1.920/2.000 mandatory rules hoàn tất (96%) và 57/60 golden semantic cases có kết quả (95%). Hai khác biệt ngữ nghĩa quan trọng vẫn chưa giải quyết, còn một business key thiếu sau migration và các session timezone/collation không đồng nhất. Chúng tôi chưa đủ bằng chứng xác nhận tính tương đương của dữ liệu và sẽ giữ release ở trạng thái HOLD. Các hành động kế tiếp gồm hoàn thiện source/rule/test coverage, truy nguồn missing key, xử lý empty/NULL và canonicalization collisions, pin timezone/config, chạy exact keyset/outcome differential tests, rồi review theo chủ sở hữu trước cutover.

Chỉ coi migration hoàn tất khi **bằng chứng source scope, checks, keysets, findings, decisions, timing và privacy** cùng đạt; một số liệu quality score đẹp không đủ.

## 29. Runbook chuyển SQL engine mà không đánh đổi chất lượng

### 29.1. Xây semantic inventory trước khi thay query

Với từng data product/rule:

~~~text
asset / source / consumer
source and target engine/version
column logical type / SQL type / nullability
character encoding, collation, padding, normalization
DATE/TIMESTAMP/offset/zone semantics
business calendar and source timezone
null/empty/whitespace applicability
comparison and reference join policy
unique business identity grain
expected source registry/manifest
source/reference snapshot IDs and finality
rule/severity/decision policy version
~~~

SQL DDL **không** tự là hợp đồng nghiệp vụ: `VARCHAR(20)` không mô tả bytes/codepoints/graphemes, `datetime` không mô tả timezone, `NULL` không nêu lý do. Chủ sở hữu dữ liệu phải xác nhận semantic contract.

### 29.2. Pin engine capabilities và session settings

Ghi engine/build/version, JDBC driver, column/database/session collation, charset, Unicode/normalization, SQL mode/MySQL strictness, Oracle NLS, session/server timezone, timezone rules, implicit casts, NULL UNIQUE, padding/LIKE/CONCAT behaviors, time precision, epoch units và export null encoding.

Một cú pháp chưa hỗ trợ như `IS NOT DISTINCT FROM` ở SQL Server trước 2022 tạo **CHECK_ERROR**, không phải cớ bỏ required rule. Chọn adapter đã được kiểm cho engine/version đích.

### 29.3. Golden cases trước khi nạp dữ liệu lớn

~~~text
NULL / empty / ASCII blank / Unicode whitespace
case, accent, NFC/NFD, locale-sensitive casefold
trailing blanks, CHAR/VARCHAR and PAD attributes
nullable UNIQUE / JOIN / NOT IN
DATE / TIMESTAMP / offset / local timezone
DST gap and overlap, local-day boundaries
epoch units, malformed date and parse errors
expected source absent and checker errors
~~~

Chạy test **engine behavior** và **business outcome** riêng, không che coercion bằng normalized output mất provenance. Synthetic fixtures phải có source/input-kind metadata và được review.

### 29.4. Shadow evaluation trên cùng snapshots

~~~mermaid
flowchart TD
    A[Expected source registry and manifest] --> B[Pin source/reference snapshots]
    B --> C[Old SQL engine and DQ rules]
    B --> D[New SQL dialect adapter and DQ rules]
    P[Business semantic contract] --> C
    P --> D
    C --> E[Old findings and metrics]
    D --> F[New findings and metrics]
    E --> G[Exact two-way key/outcome comparison]
    F --> G
    G --> H{Critical equivalence gates pass?}
    H -->|No| I[HOLD, root-cause, rollback]
    H -->|Yes| J[Approved canary rollout]
    J --> K[Monitor coverage, latency and privacy]
    K --> L[Promote or rollback by evidence]
~~~

Đối chiếu **expected keyset và mandatory rule coverage trước findings**. Cả hai engines có thể trả cùng 0 errors vì cùng bỏ missing source; đó không phải equivalence.

### 29.5. Phân loại khác biệt

| Tình huống | Status | Action |
| --- | --- | --- |
| Oracle empty trở thành NULL, input_kind còn đủ | `INTENDED_ENGINE_DIFF` | Adapter áp cùng policy, kiểm exact outcome. |
| MySQL PAD collation gộp hai business IDs | `SEMANTIC_REGRESSION` | HOLD và collision review. |
| SQL Server display timezone đổi nhưng instant giữ | `INTENDED_DISPLAY_DIFF` | Normalize observation theo instant. |
| Target loại K02 do implicit NULL conversion | `SEMANTIC_REGRESSION` | Reconcile/repair/replay. |
| Target không có quyền đọc NLS/zone metadata | `CHECK_ERROR` | Fix attestation, không PASS. |
| Query mới nhanh do dùng LIMIT100 | `INCOMPLETE_MEASUREMENT` | Reject full PASS; đo đủ. |

### 29.6. Canaries, quyền và rollback

Chạy golden CI, shadow-read theo representative tenant cohorts, so full business keysets trong từng canary, sau đó mở rộng khi owner approved. **Canary thành công chỉ chứng minh canary scope**, không phải toàn module.

Nếu critical regression:

~~~text
HOLD target data product promotion
keep old verified serving snapshot available
record affected source/reference scope and history
restore approved SQL adapter/collation behavior
preserve restricted evidence with access/retention controls
reconcile target-side writes and downstream consumers
rerun complete keysets/findings/snapshot attestation
keep historical deadline and rollback audit evidence
~~~

Rollback một bảng dữ liệu **không tự đảo ngược external payment side effects**; cần operation ledger, idempotency và đối soát độc lập nếu liên quan.

## 30. Checklist kiểm chứng trước khi chấp thuận chuyển hệ

### 30.1. NULL, empty và aggregate

- [ ] Golden cases bao phủ SQL NULL, empty, ASCII blank, Unicode whitespace, literal `'NULL'`.
- [ ] Oracle empty-to-NULL được kiểm; input kind giữ ở nguồn nếu contract cần.
- [ ] Các phép `=`, `<>`, `NOT`, `IN`, `NOT IN` giữ đúng semantics 3VL.
- [ ] NULL keys được phân loại riêng, không biến mất khỏi anti-join/metrics.
- [ ] Null-safe equality dùng đúng field và rule; required NULL không tự PASS.
- [ ] `COUNT(*)`, `COUNT(col)`, distinct business IDs và invalid-null counts có denominator đúng.
- [ ] `GROUP BY`/`DISTINCT` đối với NULL có golden tests.
- [ ] UNIQUE nullable keys được kiểm theo engine/version/constraint.
- [ ] `COALESCE` không tạo sentinel collision hoặc silent type conversion.
- [ ] Java `ResultSet.getLong` có `wasNull()`, không đổi metric NULL thành 0.

### 30.2. Chuỗi, Unicode và collation

- [ ] Có evidence database/column/session collation, charset và encoding.
- [ ] Case/accent sensitivity có golden strings theo contract.
- [ ] PAD SPACE/NO PAD, CHAR/VARCHAR và trailing spaces được test.
- [ ] Byte, codepoint và grapheme/visual-length requirements được phân biệt.
- [ ] NFC/NFD, combining marks, Turkish I, ß được xem xét khi liên quan.
- [ ] NBSP/zero-width không bị `TRIM` tùy tiện xóa hoặc coi missing.
- [ ] Canonicalization algorithm và Unicode version có owner và version.
- [ ] Canonical collision inventory/decisions được phê duyệt.
- [ ] Unique indexes, foreign-key joins, group-by/distinct counts được so.
- [ ] SQL/Java code không log raw identifiers/secrets ở shared sinks.

### 30.3. Thời gian, timezone và precision

- [ ] Phân biệt instant, offset, local date-time, date và business date.
- [ ] Source event timezone/offset provenance đủ để xác định instant.
- [ ] PostgreSQL timestamptz/session TZ được test.
- [ ] MySQL TIMESTAMP/DATETIME và session time_zone được test.
- [ ] SQL Server datetimeoffset/datetime2/DATEDIFF được test.
- [ ] Oracle DATE time fields và timestamp variants được test.
- [ ] BigQuery TIMESTAMP/DATETIME/DATE(zone) được test.
- [ ] SQLite epoch unit/ISO format/time functions được test.
- [ ] UTC bounds tính từ local midnight theo đúng zone/calendar.
- [ ] Dùng half-open window, không bỏ fractional seconds cuối ngày.
- [ ] DST gap/overlap có explicit reject/resolution policy.
- [ ] Time precision, rounding, epoch seconds/millis được xác minh.
- [ ] Historical SLA không bị current backfill/replay sửa thành on-time.

### 30.4. DQ coverage và rollout

- [ ] Expected source/tenant/day scopes độc lập với observed rows.
- [ ] Source manifests và reference snapshots đã final/pinned.
- [ ] Exact source→target keyset cả hai chiều, multiplicity và collision checks.
- [ ] Rules sáu chiều chạy đủ eligible business IDs theo grain.
- [ ] Outcomes/reasons/severity/decisions và policy version được so.
- [ ] `PENDING/CHECK_ERROR/MISSING_RESULT` không bị đổi thành PASS.
- [ ] Golden cases chạy đủ; zero-test success bị chặn.
- [ ] Critical SQL assertions tạo nonzero CI status khi divergence.
- [ ] Quyền tenant/role/purpose và privacy rules vẫn đúng sau migration.
- [ ] Query plans, indexes và performance được benchmark sau correctness.
- [ ] Canary có scope, owner approval, rollback và last-known-good.
- [ ] Downstream consumers, exports/cache và source-to-usable SLA được giám sát.

## 31. Mini-project: giữ nguyên DQ semantics khi chuyển từ PostgreSQL sang engine khác

### 31.1. Đầu bài

Một nền tảng cần tái triển khai bộ quy tắc `DATA_QUALITY` chạy trên PostgreSQL sang một trong MySQL, SQL Server, Oracle, BigQuery hoặc SQLite. Không dùng dữ liệu thật; phải xây **một môi trường lab độc lập** với golden fixtures và source snapshot giả lập. Mỗi nhóm chỉ cần chọn **một** target engine để triển khai trực tiếp, nhưng phải lập ma trận về cả sáu dialect để biết phần nào cần adaptation.

**Bước thực hành:**

1. Xây semantic contract cho `customer_alias`, `external_ref`, `amount_minor`, `occurred_at`, `ingested_at` và `business_date`; ghi nullable/empty, collation/canonicalization, timezone và business grain.
2. Tạo expected source manifest xác nhận 9 business IDs K01–K09; lưu input kind/provenance cho NULL và empty.
3. Tạo PostgreSQL fixture mục 18, chạy classifier presence và xác minh kết quả `eligible=9,missing=3,invalid_whitespace=1,present=5`.
4. Tạo target fixture/loader theo type/collation phù hợp, không tự sao chép nguyên PostgreSQL DDL sang engine khác.
5. Ghi version, column collation, charset, timezone và date parsing rules của target.
6. Kiểm NULL logic, `NOT IN` poisoning, null-safe equality, nullable UNIQUE, `COUNT`, `GROUP BY` và presence.
7. Kiểm raw identifier `ABC`/`abc`, `ÁBC`, NBSP, NFC/NFD, trailing spaces và literal `NULL`.
8. Kiểm `DATE/TIMESTAMP` semantics: event `2026-12-09T23:30Z` thuộc local date10 ở HCM; test DST gap `2026-03-08 02:30` và overlap `2026-11-01 01:30` ở New York.
9. Thiết kế Java 17+ typed classifier theo `DqPresenceRules`, normalization version và `DqLocalInstantResolver`; so Java outcome và target SQL outcome.
10. Tạo exact source-minus-target/target-minus-source theo full business key. Tiêm missing K02 và extra K99, xác minh counts vẫn có thể bằng nhưng keyset check FAIL.
11. Tiêm `K09→VALID_LOCAL_TIME` ở target semantic outputs và chạy assertion `RAISE EXCEPTION` tại PostgreSQL coordinator hoặc equivalent test framework.
12. Tiêm một checker SQL timeout, một missing expected golden test và một run có zero executed tests. Không trường hợp nào được PASS.
13. Xây DQ dashboard giả lập với completeness/validity/accuracy/consistency/uniqueness/timeliness, expected rule counts, source coverage, measurement states và historical SLA.
14. Benchmark SQL source/target sau khi exact semantic tests PASS; ghi query latency, plan, bytes scanned, index/partition effects và connection costs.
15. Viết release review gồm mismatch cases, intended engine differences, critical blockers, owner decisions và rollback plan.

### 31.2. Expected output tối thiểu

~~~text
source expected IDs:                  9
source input NULL/empty/blank IDs:    K01,K02,K03
semantic missing count:              3
invalid Unicode whitespace:         K08
DST gap invalid local time:          K09
presence valid for further rules:    K04,K05,K06,K07,K09

source-minus-target after mutation:  K02
target-minus-source after mutation:  K99
counts before/after mutation:        may be equal
critical keyset equivalence:         FAIL
semantic K09 VALID mutation:         FAIL
checker SQL timeout:                 CHECK_ERROR / UNKNOWN
missing mandatory test:              MISSING_RESULT / UNKNOWN
zero tests executed:                 FAIL
required source manifest pending:    PENDING / UNKNOWN
release with critical divergence:    BLOCKED
~~~

Một `presence valid` không có nghĩa toàn bộ bản ghi K09 valid; nó chỉ vượt được **presence rule**. `K09` vẫn vi phạm **local-time validity rule**. Điều này giúp học viên học cách kết hợp **nhiều chiều DQ** mà không đồng nhất các verdict.

### 31.3. Kết quả nộp bài

~~~text
semantic-contract.md (mô tả trong báo cáo lab, không phải
  yêu cầu Worker tạo file trong repository)
golden-case matrix and typed input-kind fixture
engine-specific SQL and Java snippets
expected vs observed results table
source/target exact-key diff evidence
mandatory test/run coverage report
collation/Unicode/timezone version attestation
performance comparison and privacy considerations
release decision, owner and rollback notes
~~~

Danh sách trên mô tả deliverables của **người học khi làm mini-project**, không phải lệnh chạy hay yêu cầu thay đổi các tệp của learning-platform hiện tại.

### 31.4. Rubric gợi ý

| Tiêu chí | Điểm |
| --- | ---: |
| Semantic contract rõ nullable/empty/Unicode/timezone | 20 |
| Golden SQL/Java fixtures theo dialect có evidence | 15 |
| 3VL, null-safe compare, string collation và key collision | 15 |
| Date-time/instant/DST và đúng business calendar | 15 |
| Exact keyset/outcome reconciliation và mandatory coverage | 20 |
| CI assertions, fail-closed rollout/rollback | 10 |
| Privacy và performance assessment | 5 |
| **Tổng** | **100** |

Điểm số chỉ phục vụ học tập; không được dùng 95/100 điểm để bù **một critical customer/account key collision**, missing required source, hoặc SQL checker outage chưa được xử lý.

## 32. Kết luận

Khi triển khai `DATA_QUALITY` bằng SQL trên nhiều hệ quản trị, cú pháp tương tự không bảo đảm cùng kết quả. Sự khác biệt quan trọng nằm ở **nghĩa của dữ liệu và phép so sánh**:

- **NULL thuộc logic ba giá trị**: `= NULL` và `<> NULL` không hoạt động như so sánh giá trị thường; `NOT IN` có thể bị NULL trong subquery làm mất missing keys. Dùng `IS NULL`, `NOT EXISTS` và null-safe compare đúng mục đích.
- **Null-safe equality không thay completeness.** Hai required fields cùng thiếu vẫn là vi phạm dù comparator trả “equal”.
- **`COUNT(*)` khác `COUNT(column)`**; `GROUP BY`/`DISTINCT`/`UNIQUE` có quy tắc riêng và có thể khác giữa engines. Denominator phải đến từ eligible business keys/expected registry, không từ giá trị thuận tiện của hàm aggregate.
- **Chuỗi rỗng khác NULL ở nhiều hệ, nhưng Oracle VARCHAR2 thường collapse chúng.** Nếu cần tách hai loại input, giữ provenance từ trước khi DB conversion xảy ra.
- **Collation, padding và Unicode có thể đổi business identity.** `ABC/abc`, `é` dạng NFC/NFD, NBSP, trailing spaces và casefold locale không thể giải quyết bằng một `LOWER(TRIM(...))` không có version/owner.
- **Timestamp không có một nghĩa chung.** PostgreSQL `timestamptz`, MySQL `TIMESTAMP/DATETIME`, SQL Server `datetimeoffset/datetime2`, Oracle DATE/TZ variants, BigQuery `TIMESTAMP/DATETIME` và SQLite TEXT/epoch có contracts khác.
- **Tính ngày giờ phải phân biệt calendar với instant**: khoảng nửa mở theo local midnight, DST ngày 23/25 giờ, giờ không tồn tại/giờ lặp, original business deadline và source-finality đều cần test.
- **SQL/Java phải giữ trạng thái đo thật.** `ResultSet.getLong()` với SQL NULL không được biến “chưa biết” thành 0; parse invalid, SQL timeout và missing mandatory check không phải PASS.
- **Chuyển engine là một bài toán chứng minh tương đương.** Chạy cùng golden fixtures và source/reference snapshots, so hai chiều exact keysets, multiplicity, findings/reasons và decisions; phân biệt intended dialect difference với semantic regression.
- **Release gate phải có hiệu lực**: test case chạy 0 lần, source im lặng, SQL query lỗi, timezone metadata không biết hoặc critical identity collision đều phải làm HOLD/FAIL theo policy, không để CI xanh chỉ vì SQL trả 0 rows.

Trong `DATA_QUALITY`, sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** chỉ đáng tin khi câu SQL, kiểu dữ liệu, collation, NULL logic, timezone, JDBC driver và business rule cùng nói về **một tập đối tượng và một ý nghĩa đo lường**. Cách tốt nhất để đạt điều đó là **hợp đồng ngữ nghĩa có version + golden test matrix + dữ liệu expected độc lập + phép so exact + bằng chứng thực thi**, không phải một tập mẹo cú pháp SQL.
