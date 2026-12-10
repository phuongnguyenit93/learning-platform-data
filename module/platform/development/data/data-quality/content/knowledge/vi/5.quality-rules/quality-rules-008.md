# Xử lý giá trị thiếu và trạng thái không xác định trong quy tắc

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **giá trị thiếu**, **giá trị chưa biết**, **không áp dụng**, **đang chờ bổ sung** và **giá trị không hợp lệ** trong ngữ cảnh nghiệp vụ.
2. Giải thích logic ba giá trị của SQL: **TRUE**, **FALSE**, **UNKNOWN**, đặc biệt khi biểu thức gặp `NULL`.
3. Thiết kế quy tắc chất lượng trả về **PASS / FAIL / UNKNOWN / NOT_APPLICABLE**, có điều kiện áp dụng và cách xử lý theo mức độ trọng yếu.
4. Đo đúng tỷ lệ đạt quy tắc, tỷ lệ chưa thể đánh giá và tỷ lệ đầy đủ mà không âm thầm loại bỏ bản ghi lỗi khỏi mẫu số.
5. Xây truy vấn PostgreSQL và bộ đánh giá Java 17 để phân loại dữ liệu, tránh các lỗi thường gặp với `WHERE`, `CHECK`, `COUNT`, `COALESCE` và `NOT IN`.
6. Đưa bản ghi chưa xác định vào quy trình quan sát, cách ly, làm giàu, đối soát và đánh giá lại theo thời hạn.

## 1. Vì sao một quy tắc cần xử lý trạng thái chưa xác định?

Trong module **DATA_QUALITY**, chất lượng dữ liệu không chỉ là giá trị đúng kiểu hay đúng định dạng. Sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** có thể bị ảnh hưởng khác nhau khi dữ liệu thiếu hoặc chưa được xác minh.

Ví dụ, một đơn hàng đang ở trạng thái `PAID`, nhưng chưa có `paid_at`. Nếu hợp đồng nghiệp vụ quy định thời điểm thanh toán phải có ngay khi đơn chuyển sang `PAID`, đó là vi phạm **nhất quán/đầy đủ có điều kiện**. Ngược lại, nếu đơn vẫn `PENDING`, không có `paid_at` có thể hoàn toàn bình thường.

Phức tạp hơn, nếu trường `status` bằng SQL `NULL`, câu hỏi “đơn đã PAID nhưng thiếu paid_at không?” **chưa đủ thông tin để trả lời**. Nếu `status` chứa chuỗi `'UNKNOWN'` ngoài tập trạng thái cho phép, bản thân trường trạng thái **không hợp lệ**; không nên mặc định đơn đó là PENDING chỉ để có câu trả lời dễ tính toán.

Một hệ thống quy tắc tốt phải biết phân biệt:

- **FAIL:** có bằng chứng vi phạm điều kiện đã định nghĩa.
- **UNKNOWN:** chưa đủ bằng chứng để quyết định PASS hay FAIL.
- **NOT_APPLICABLE:** quy tắc không áp dụng cho đối tượng theo điều kiện đã xác minh.
- **PASS:** có đủ bằng chứng và quy tắc được thỏa mãn.

Không xử lý các trạng thái này dễ tạo hai loại sai lầm: cho dữ liệu chưa kiểm tra **đi qua như đã đạt**, hoặc đánh dấu lỗi cho một trường **đáng lẽ không cần có**.

## 2. Phân loại giá trị thiếu và trạng thái nghiệp vụ

### 2.1. Những trạng thái dễ bị nhầm

| Trạng thái/nguyên nhân | Ý nghĩa | Ví dụ | Hướng xử lý |
|---|---|---|---|
| **Thiếu bắt buộc** | Giá trị phải có theo hợp đồng nhưng vắng mặt | `order_id = NULL` ở đơn đã xác nhận | **FAIL** ở quy tắc đầy đủ |
| **Chưa biết (unknown)** | Thực tế có thể có giá trị, nhưng chưa có bằng chứng đủ tin cậy | Chưa xác định được người thụ hưởng | **UNKNOWN** ở quy tắc phụ thuộc; điều tra/làm giàu |
| **Không áp dụng (not applicable)** | Quy tắc hoặc thuộc tính không liên quan đối tượng | `paid_at` của đơn PENDING | **NOT_APPLICABLE** ở quy tắc paid-at |
| **Chờ cập nhật (pending)** | Dữ liệu dự kiến sẽ đến trong thời hạn nghiệp vụ | Bản ghi PAID đang chờ sự kiện thanh toán đồng bộ | Trạng thái tạm thời; đánh giá lại đúng hạn |
| **Không hợp lệ (invalid)** | Giá trị có mặt nhưng vi phạm miền hoặc quy tắc | `status = 'UNKNOWN'` khi miền chỉ cho phép PAID/PENDING/... | **FAIL** ở validity; quy tắc phụ thuộc có thể **UNKNOWN** |
| **Bị che (redacted)** | Giá trị được ẩn vì quyền truy cập | Số tài khoản hiển thị `'***'` | Không coi giá trị che là giá trị thật; xác minh từ nguồn được phép |
| **Giá trị bằng không hợp lệ** | Giá trị số 0 có nghĩa nghiệp vụ | Số phí miễn phí = 0 VND | Không đổi thành NULL vì nhầm với thiếu |
| **Giá trị rỗng do lỗi làm sạch** | Chuỗi rỗng/khoảng trắng thay cho dữ liệu | `customer_id = '   '` | Chuẩn hóa khi đánh giá completeness, giữ nguồn gốc lỗi |

Các nhãn như `'UNKNOWN'`, `'N/A'`, `'NULL'` và `'-'` là **chuỗi văn bản bình thường**, không đồng nghĩa với SQL `NULL`. Chỉ được coi chúng là placeholder nếu **hợp đồng dữ liệu của trường đó** quy định như vậy. Chẳng hạn, `'N/A'` có thể là một mã nghiệp vụ thực trong hệ thống khác.

**Bản chất của thiếu dữ liệu phụ thuộc ngữ cảnh.** Một trường trống trên đơn chưa thanh toán có thể là không áp dụng; cùng trường trống trên đơn đã thanh toán có thể là lỗi nghiêm trọng.

### 2.2. Hai câu hỏi cần hỏi khi gặp giá trị trống

1. **Có bắt buộc phải có giá trị không?** Dựa trên loại đối tượng, trạng thái, thời điểm, sản phẩm dữ liệu và quy tắc hợp đồng.
2. **Nếu cần có, hiện tại đã đến hạn có chưa?** Nếu hệ thống cho phép đồng bộ trong 5 phút, đừng gắn nhãn lỗi cuối cùng khi mới qua 30 giây; nhưng phải theo dõi và chuyển sang FAIL khi quá hạn.

Có thể quản lý thêm `missing_reason` hoặc `evidence_status` với giá trị có nghĩa đã thống nhất như `NOT_PROVIDED`, `NOT_YET_AVAILABLE`, `NOT_APPLICABLE`, `REDACTED`. Những cờ này cần được tạo theo **bằng chứng thật**, không suy đoán chỉ từ một trường NULL.

## 3. Logic ba giá trị trong SQL

SQL dùng logic **TRUE / FALSE / UNKNOWN** khi biểu thức có `NULL`. Trong PostgreSQL, biểu thức boolean chưa xác định được biểu diễn bằng giá trị `NULL`.

~~~sql
SELECT
    NULL = NULL         AS equals_null,     -- NULL (UNKNOWN)
    NULL <> 100         AS not_equal_100,   -- NULL (UNKNOWN)
    NOT (NULL = 100)    AS negated_unknown, -- NULL (UNKNOWN)
    NULL IS NULL        AS is_missing,      -- TRUE
    NULL IS NOT NULL    AS is_present,      -- FALSE
    100 IS DISTINCT FROM NULL AS differs;  -- TRUE
~~~

Không nên viết `column = NULL` hoặc `column <> NULL` để tìm dữ liệu thiếu. Dùng `IS NULL` và `IS NOT NULL`. Khi so sánh hai giá trị mà NULL cũng cần được coi là một trạng thái để so sánh, PostgreSQL hỗ trợ `IS DISTINCT FROM` và `IS NOT DISTINCT FROM`.

### 3.1. Bảng chân trị cơ bản

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | TRUE | UNKNOWN | TRUE |
| UNKNOWN | FALSE | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Phép phủ định: `NOT TRUE = FALSE`, `NOT FALSE = TRUE`, còn `NOT UNKNOWN = UNKNOWN`.

Vì vậy, biểu thức:

~~~sql
status <> 'PAID' OR paid_at IS NOT NULL
~~~

có thể là **UNKNOWN** khi `status IS NULL` và `paid_at IS NULL`. Nó cũng có thể là **TRUE** nếu `status = 'UNKNOWN'` (chuỗi không hợp lệ) vì `'UNKNOWN' <> 'PAID'` là TRUE. Kết quả TRUE trong trường hợp đó **chưa phải đủ bằng chứng để kết luận quy tắc nhất quán đã đạt**, vì điều kiện tiên quyết là trạng thái phải hợp lệ.

### 3.2. `WHERE` chỉ giữ điều kiện TRUE

~~~sql
-- Bảng orders có thể chứa status NULL.
SELECT * FROM orders WHERE status = 'PAID';
SELECT * FROM orders WHERE status <> 'PAID';
~~~

Nếu `status` là NULL, cả hai truy vấn đều **không trả hàng đó**, vì `UNKNOWN` không phải TRUE. Do vậy, không thể cộng số hàng từ hai truy vấn rồi kết luận đã kiểm tra mọi hàng.

Để phân nhóm minh bạch:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_rows,
    COUNT(*) FILTER (WHERE status <> 'PAID') AS known_non_paid_rows,
    COUNT(*) FILTER (WHERE status IS NULL) AS missing_status_rows
FROM orders;
~~~

Kết quả phải được diễn giải dựa trên quy tắc miền giá trị: `known_non_paid_rows` vẫn có thể chứa các trạng thái lạ như chuỗi `'UNKNOWN'` hoặc `'PAIX'`. Cần đo validity của trạng thái riêng.

### 3.3. `CASE WHEN` và `CHECK` cũng cần chú ý

Trong `CASE WHEN condition THEN ...`, nhánh `THEN` chỉ chạy khi `condition` là **TRUE**. Khi điều kiện là FALSE hoặc UNKNOWN, câu lệnh chuyển sang nhánh kế tiếp hoặc `ELSE`.

~~~sql
SELECT CASE
         WHEN NULL > 0 THEN 'PASS'
         ELSE 'FAIL'
       END AS result;
-- Trả về FAIL, dù giá trị NULL chưa chứng minh phép so sánh > 0 là sai.
~~~

Nếu cần bốn trạng thái, phải phân loại NULL trước:

~~~sql
SELECT CASE
         WHEN amount_vnd IS NULL THEN 'UNKNOWN'
         WHEN amount_vnd >= 0 THEN 'PASS'
         ELSE 'FAIL'
       END AS amount_validity
FROM orders;
~~~

Một điểm quan trọng trong PostgreSQL: ràng buộc `CHECK (amount_vnd >= 0)` **cho phép** bản ghi có `amount_vnd IS NULL`, vì CHECK chỉ từ chối kết quả **FALSE**, còn UNKNOWN được chấp nhận. Nếu tiền là trường bắt buộc, cần thêm **NOT NULL** hoặc một điều kiện CHECK bao gồm yêu cầu có giá trị:

~~~sql
CREATE TABLE invoice_lines (
    line_id BIGINT PRIMARY KEY,
    amount_vnd NUMERIC(18, 2) NOT NULL,
    CONSTRAINT amount_nonnegative CHECK (amount_vnd >= 0)
);
~~~

Không nên áp đặt NOT NULL cho các trường **tùy chọn hợp lệ**; hãy xác định quy tắc theo từng loại dữ liệu.

### 3.4. Bẫy `NOT IN` khi tập so sánh có NULL

~~~sql
-- Có thể trả về 0 hàng ngoài dự kiến nếu reference_ids.id chứa NULL.
SELECT id
FROM candidate_ids
WHERE id NOT IN (SELECT id FROM reference_ids);
~~~

Khi tập con chứa NULL, biểu thức `NOT IN` có thể cho kết quả UNKNOWN đối với những giá trị không khớp và hàng bị lọc mất. Với bài toán tìm khóa không tồn tại trong bảng tham chiếu, thường nên dùng `NOT EXISTS`:

~~~sql
SELECT c.id
FROM candidate_ids AS c
WHERE c.id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM reference_ids AS r
      WHERE r.id = c.id
  );
~~~

Trường `c.id IS NULL` phải được báo riêng trong phép đo **đầy đủ khóa**. Phép `NOT EXISTS` kiểm tra việc tồn tại tham chiếu theo các ID có mặt, không tự giải quyết NULL của khóa nguồn.

## 4. Thiết kế quy tắc gồm điều kiện áp dụng và điều kiện đạt

Một quy tắc chất lượng phải định nghĩa **hai tầng**:

1. **Có áp dụng không?** Ví dụ, `paid_at` chỉ bắt buộc với đơn đã xác nhận `PAID`.
2. **Nếu áp dụng, có đủ bằng chứng để kiểm tra và đạt không?** Nếu `status` NULL hoặc ngoài miền, chưa thể chắc chắn đơn có thuộc phạm vi kiểm tra hay không.

Quy tắc có thể đặc tả như sau:

~~~text
rule_id: DQ-ORDER-PAIDAT-01
dimension: CONSISTENCY
dataset: orders_current
grain: order_id (one row per current order)
prerequisite: status belongs to approved enum
applicability: status = PAID
assertion: paid_at IS NOT NULL
when_status_missing_or_invalid: UNKNOWN for this rule
when_non_paid_status: NOT_APPLICABLE
when_paid_without_paid_at: FAIL
when_paid_with_paid_at: PASS
owner: Order Data Owner
allowed_convergence: only if documented and bounded
evidence: status, paid_at, rule_version, observed_at
~~~

**Điểm cần phân biệt:** nếu `status = 'UNKNOWN'` là giá trị vi phạm miền, nó bị **FAIL ở quy tắc validity của status**, đồng thời được **UNKNOWN ở quy tắc paid_at phụ thuộc vào status**. Đây không phải mâu thuẫn: một bản ghi có thể thất bại ở quy tắc A và chưa thể đánh giá ở quy tắc B.

### 4.1. Ma trận quyết định cho quy tắc paid_at

| status | paid_at | Validity của status | Quy tắc paid_at của đơn PAID | Lý do |
|---|---|---|---|---|
| PAID | Có | PASS | **PASS** | Đúng phạm vi và có bằng chứng |
| PAID | NULL | PASS | **FAIL** | Đã áp dụng nhưng thiếu trường bắt buộc |
| PENDING | NULL | PASS | **NOT_APPLICABLE** | Đơn chưa thanh toán |
| CANCELLED | NULL | PASS | **NOT_APPLICABLE** | Không thuộc quy tắc này |
| NULL | NULL | UNKNOWN | **UNKNOWN** | Chưa xác định được phạm vi áp dụng |
| Chuỗi `'UNKNOWN'` ngoài miền | NULL | FAIL | **UNKNOWN** | Trạng thái đầu vào không đáng tin |
| SHIPPED | Có | PASS | **NOT_APPLICABLE** | Quy tắc hiện tại chỉ áp dụng cho PAID |

Nếu nghiệp vụ yêu cầu `paid_at` cho đơn SHIPPED, đó là **quy tắc riêng** hoặc phải mở rộng điều kiện áp dụng. Không được ngầm thay đổi quy tắc khi đo theo thời gian vì làm mất khả năng so sánh.

### 4.2. Khi nào nên dùng UNKNOWN thay cho FAIL?

- **UNKNOWN** khi không đủ bằng chứng để kết luận đúng/sai của quy tắc cụ thể, ví dụ thiếu dữ liệu tham chiếu chưa thể kiểm chứng.
- **FAIL** khi một giá trị bắt buộc đã **quá hạn** mà vẫn thiếu, hoặc khi giá trị có mặt đã vi phạm quy tắc.
- **NOT_APPLICABLE** khi đã xác minh đối tượng **không thuộc phạm vi**.
- **PASS** khi điều kiện áp dụng đúng và mọi điều kiện bắt buộc được xác minh đạt.

Tùy yêu cầu sản phẩm dữ liệu, quy tắc cao hơn có thể biến tình huống UNKNOWN thành **không cho công bố / không cho thực thi**. Cách xử lý vận hành nghiêm ngặt không có nghĩa bằng chứng của quy tắc bỗng trở thành FALSE: nên lưu **trạng thái đánh giá** và **quyết định xử lý** ở hai trường khác nhau.

## 5. Ví dụ dữ liệu xuyên suốt

Giả sử `orders_current` chứa **một hàng hiện hành cho mỗi `order_id`**. Các trạng thái cho phép là `PENDING`, `PAID`, `SHIPPED`, `CANCELLED`. `customer_id` bắt buộc, số tiền đơn hàng không âm. `paid_at` bắt buộc với đơn PAID và giả định tại ảnh chụp này **đã hết thời gian cho phép đồng bộ**.

| order_id | customer_id | amount_vnd | status | paid_at |
|---|---|---:|---|---|
| O01 | C01 | 100 | PAID | 09:02 |
| O02 | C02 | 200 | PAID | NULL |
| O03 | C03 | 50 | PENDING | NULL |
| O04 | Chuỗi rỗng | 70 | NULL | NULL |
| O05 | C05 | -5 | `'UNKNOWN'` | NULL |
| O06 | C06 | NULL | SHIPPED | 09:15 |
| O07 | C07 | 80 | CANCELLED | NULL |
| O08 | NULL | 150 | PAID | 09:45 |

Từ 8 hàng này:

| Quy tắc | PASS | FAIL | UNKNOWN | NOT_APPLICABLE |
|---|---:|---:|---:|---:|
| Đầy đủ `customer_id` bắt buộc | 6 | 2 | 0 | 0 |
| Hợp lệ `amount_vnd >= 0` (đánh giá riêng NULL) | 6 | 1 | 1 | 0 |
| Hợp lệ miền `status` | 6 | 1 | 1 | 0 |
| `paid_at` bắt buộc **nếu** status = PAID | 2 | 1 | 2 | 3 |

Một vài kết luận:

- `O04` có trạng thái NULL → **UNKNOWN** ở validity và **UNKNOWN** ở quy tắc paid_at vì chưa biết điều kiện áp dụng.
- `O05` có trạng thái chuỗi `'UNKNOWN'` → **FAIL** ở validity, **UNKNOWN** ở quy tắc paid_at; số tiền -5 đồng thời **FAIL** ở validity của số tiền.
- `O06` có số tiền NULL → **UNKNOWN** ở phép so sánh không âm nhưng **FAIL** ở phép kiểm tra đầy đủ số tiền nếu số tiền là trường bắt buộc.
- `O03`, `O06` và `O07` không thuộc quy tắc paid_at dành riêng cho PAID → **NOT_APPLICABLE**.

**Không gộp lỗi của nhiều chiều bằng cách cộng số FAIL của từng quy tắc.** Một hàng có thể vi phạm nhiều quy tắc hoặc vừa FAIL ở quy tắc tiên quyết vừa UNKNOWN ở quy tắc phụ thuộc.

## 6. Thực hành PostgreSQL: phân loại từng bản ghi

Ví dụ dưới đây dùng **PostgreSQL** và tạo bảng tạm để có thể thử lại độc lập. Các timestamp chỉ mang tính minh họa; mọi giá trị thời gian được ghi cùng múi giờ `+07`.

### 6.1. Tạo dữ liệu bài tập

~~~sql
CREATE TEMP TABLE dq_orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT,
    amount_vnd NUMERIC(18,2),
    status TEXT,
    paid_at TIMESTAMPTZ
);

INSERT INTO dq_orders
    (order_id, customer_id, amount_vnd, status, paid_at)
VALUES
    ('O01','C01', 100,'PAID','2026-12-09 09:02:00+07'),
    ('O02','C02', 200,'PAID',NULL),
    ('O03','C03',  50,'PENDING',NULL),
    ('O04','',     70,NULL,NULL),
    ('O05','C05',  -5,'UNKNOWN',NULL),
    ('O06','C06',NULL,'SHIPPED','2026-12-09 09:15:00+07'),
    ('O07','C07',  80,'CANCELLED',NULL),
    ('O08',NULL, 150,'PAID','2026-12-09 09:45:00+07');
~~~

### 6.2. Tách các quy tắc và kết quả đánh giá

~~~sql
WITH assessed AS (
    SELECT
        order_id,
        CASE
            WHEN customer_id IS NULL
              OR BTRIM(customer_id) = '' THEN 'FAIL'
            ELSE 'PASS'
        END AS customer_completeness,
        CASE
            WHEN amount_vnd IS NULL THEN 'UNKNOWN'
            WHEN amount_vnd >= 0 THEN 'PASS'
            ELSE 'FAIL'
        END AS amount_validity,
        CASE
            WHEN status IS NULL THEN 'UNKNOWN'
            WHEN status IN ('PENDING','PAID','SHIPPED','CANCELLED')
                THEN 'PASS'
            ELSE 'FAIL'
        END AS status_validity,
        CASE
            WHEN status IS NULL
              OR status NOT IN ('PENDING','PAID','SHIPPED','CANCELLED')
                THEN 'UNKNOWN'
            WHEN status <> 'PAID' THEN 'NOT_APPLICABLE'
            WHEN paid_at IS NULL THEN 'FAIL'
            ELSE 'PASS'
        END AS paid_at_for_paid
    FROM dq_orders
)
SELECT *
FROM assessed
ORDER BY order_id;
~~~

Ở đây:

- `customer_completeness` dùng **FAIL** với NULL/rỗng vì trường này đã được xác định là bắt buộc cho **mọi đơn trong ví dụ**.
- `amount_validity` trả **UNKNOWN** nếu thiếu số tiền, vì chưa biết số tiền có không âm hay không. Nếu tiền bắt buộc, thêm **quy tắc completeness riêng** và cân nhắc chặn bản ghi.
- `status_validity` trả **FAIL** với chuỗi `'UNKNOWN'` vì chuỗi đó nằm **ngoài miền cho phép**; NULL được báo UNKNOWN ở phép kiểm tra miền và cần thêm kiểm tra trường bắt buộc.
- `paid_at_for_paid` kiểm tra điều kiện tiên quyết **status hợp lệ** rồi mới xác định phạm vi. Nó không tự cho PASS với một trạng thái lạ.

### 6.3. Tổng hợp kết quả nhưng giữ nguyên bốn trạng thái

Để không định nghĩa lại quy tắc hai lần, đặt kết quả truy vấn ở mục 6.2 vào CTE `assessed`, rồi dùng phần SELECT sau:

~~~sql
SELECT
    COUNT(*) AS rows_total,
    COUNT(*) FILTER (WHERE paid_at_for_paid = 'PASS')
        AS passed,
    COUNT(*) FILTER (WHERE paid_at_for_paid = 'FAIL')
        AS failed,
    COUNT(*) FILTER (WHERE paid_at_for_paid = 'UNKNOWN')
        AS unknown,
    COUNT(*) FILTER (WHERE paid_at_for_paid = 'NOT_APPLICABLE')
        AS not_applicable,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE paid_at_for_paid = 'PASS'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE paid_at_for_paid IN ('PASS','FAIL')
        ), 0), 2
    ) AS pass_among_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE paid_at_for_paid IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*) FILTER (
            WHERE paid_at_for_paid <> 'NOT_APPLICABLE'
        ), 0), 2
    ) AS evaluability_among_candidates_pct
FROM assessed;
~~~

Kết quả mong đợi trên tám hàng:

~~~text
rows_total                     = 8
passed                         = 2
failed                         = 1
unknown                        = 2
not_applicable                 = 3
pass_among_evaluated_pct       = 66.67
evaluability_among_candidates_pct = 60.00
~~~

**Tại sao là 66,67%?** Vì chỉ có **3 hàng** chắc chắn thuộc phạm vi và đã đánh giá được quy tắc (2 PASS, 1 FAIL): `2/(2+1)`. Hai hàng UNKNOWN chưa chứng minh thuộc hay không thuộc phạm vi; ba hàng NOT_APPLICABLE được loại vì đã xác minh không thuộc quy tắc.

Chỉ số **đánh giá được trong tập ứng viên** dùng `(PASS+FAIL)/(PASS+FAIL+UNKNOWN) = 3/5 = 60%`. Tập ứng viên ở đây **bao gồm những bản ghi chưa xác định điều kiện áp dụng**, nên 60% không phải “tỷ lệ tuân thủ của tất cả đơn PAID”; đó là **mức độ đủ bằng chứng để phân xử trên phần chưa loại trừ được**.

Nếu chỉ công bố 66,67% mà giấu hai UNKNOWN, một pipeline có thể làm đẹp tỷ lệ đạt bằng cách **làm mất thông tin**. Nên công bố **bốn số đếm**, số dòng tổng thể và từng chỉ số có tên rõ ràng.

### 6.4. `COUNT`, `AVG`, `COALESCE` có thể che lỗi như thế nào?

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(amount_vnd) AS rows_with_amount,
    AVG(amount_vnd) AS average_of_present_amounts,
    AVG(COALESCE(amount_vnd, 0)) AS average_after_imputation
FROM dq_orders;
~~~

- `COUNT(*)` đếm mọi hàng; `COUNT(amount_vnd)` **bỏ qua NULL**.
- `AVG(amount_vnd)` chỉ lấy **giá trị không NULL**; nó không cho biết số giá trị thiếu hoặc độ lệch do thiếu.
- `COALESCE(amount_vnd, 0)` thay NULL bằng 0 khi tính toán; điều này **không chứng minh tiền thật bằng 0** và có thể làm sai tổng/trung bình.
- Tương tự, `COALESCE(status, 'PENDING')` sẽ biến “chưa biết trạng thái” thành một trạng thái nghiệp vụ cụ thể mà không có chứng cứ.

Chỉ dùng phép **imputation** khi có phương pháp được phê duyệt, ghi cờ giá trị đã ước lượng, có thể truy vết dữ liệu gốc và không nhầm nó với giá trị quan sát thật.

### 6.5. `IS DISTINCT FROM` trong đối soát

Khi so sánh giá trị giữa hai nguồn, `a.amount_vnd <> b.amount_vnd` trở thành UNKNOWN nếu một phía NULL. Muốn phân loại chênh lệch có cả thiếu giá trị:

~~~sql
SELECT
    a.order_id,
    CASE
        WHEN b.order_id IS NULL THEN 'UNKNOWN'
        WHEN a.amount_vnd IS NULL OR b.amount_vnd IS NULL
            THEN 'UNKNOWN'
        WHEN a.amount_vnd IS NOT DISTINCT FROM b.amount_vnd
            THEN 'PASS'
        ELSE 'FAIL'
    END AS amount_accuracy_check
FROM dq_orders AS a
LEFT JOIN verified_ledger AS b
       ON b.order_id = a.order_id;
~~~

`verified_ledger` ở đây là **bảng nguồn chuẩn giả định** (không nằm trong dữ liệu tạm được tạo ở mục 6.1). Để chạy ví dụ này, cần có bảng chuẩn phù hợp và bảo đảm **mỗi order_id có đúng một bản ghi tham chiếu**, cùng tiền tệ, cùng phạm vi tiền và cùng kỳ. Nếu sổ cái có nhiều thanh toán cho một đơn, phải đối soát theo khóa **payment_id** hoặc tổng hợp đúng grain trước khi so sánh.

Đặc biệt: bản ghi **không có nguồn đối chiếu** không nên được gọi là “chính xác”; đó là **UNKNOWN / UNVERIFIED** cho đến khi hoàn tất xác minh. Nếu hợp đồng dữ liệu bắt buộc mọi đơn phải có bản ghi tham chiếu tại cutoff, bổ sung quy tắc completeness/consistency riêng để chuyển thiếu nguồn đối chiếu thành lỗi.

## 7. Đo tỷ lệ chất lượng khi có UNKNOWN

Một tỷ lệ đạt chỉ có nghĩa khi nói rõ **đơn vị được đếm, loại trừ, mẫu số và trạng thái chưa đánh giá**.

Đặt:

- `P`: số đơn vị PASS.
- `F`: số đơn vị FAIL.
- `U`: số đơn vị UNKNOWN.
- `A`: số đơn vị NOT_APPLICABLE.
- `N = P + F + U + A`: tổng đơn vị trong phạm vi quan sát (mỗi đơn vị thuộc đúng một trạng thái của quy tắc).

Các chỉ số thường dùng:

\[
\text{Pass rate among evaluated} = \frac{P}{P+F}
\]

\[
\text{Evaluation coverage} = \frac{P+F}{P+F+U}
\]

\[
\text{Unknown rate among candidates} = \frac{U}{P+F+U}
\]

\[
\text{Conservative pass rate among candidates} = \frac{P}{P+F+U}
\]

**Giải thích mẫu số:** với quy tắc có điều kiện, tập `P+F+U` ở đây chỉ gồm các đơn vị **chưa được xác định là NOT_APPLICABLE**. Một phần U có thể thật ra không thuộc diện áp dụng; do đó “conservative pass rate” là phép đo **bảo thủ theo chính sách**, không phải ước lượng không thiên lệch của tỷ lệ tuân thủ thật. Cần ghi rõ điều này trên dashboard.

Với `P=2,F=1,U=2,A=3`:

| Chỉ số | Giá trị | Ý nghĩa |
|---|---:|---|
| PASS trong các hàng đánh giá được | **66,67%** | 2/3 hàng đã phân xử đạt |
| Bao phủ đánh giá trong tập ứng viên | **60%** | 3/5 hàng chưa loại trừ đã có kết luận |
| Chưa xác định trong tập ứng viên | **40%** | 2/5 hàng cần xác minh điều kiện áp dụng |
| PASS bảo thủ trong tập ứng viên | **40%** | 2/5, tính UNKNOWN như chưa đạt để kiểm soát |

Không nên thay `P+F+U = 0` bằng 100%. Nếu chỉ có NOT_APPLICABLE hoặc không có hàng, báo **NO_APPLICABLE_DATA** hoặc **NO_DATA** theo hợp đồng phép đo.

### 7.1. SLO cần theo dõi cả “đạt” và “đã đánh giá được”

Ví dụ sản phẩm dữ liệu đặt hai mục tiêu:

1. **SLO kiểm soát:** ít nhất 99,5% bản ghi PAID đã được xác minh phải có `paid_at`, sau khi hết thời hạn hội tụ.
2. **SLO bằng chứng:** tỷ lệ UNKNOWN của quy tắc trạng thái/paid_at trong tập ứng viên không quá 0,1% ở snapshot cuối kỳ.

Hai mục tiêu hỗ trợ nhau: SLO 1 ngăn dữ liệu vi phạm rõ ràng, SLO 2 ngăn tình huống “tỷ lệ PASS đẹp” vì quá nhiều hàng bị giữ ở UNKNOWN. Nếu có quy tắc **không được công bố khi còn UNKNOWN** với dữ liệu tài chính trọng yếu, đó là **hard gate** riêng.

### 7.2. Một cách xử lý UNKNOWN không đúng cho mọi chiều

- **Đầy đủ:** khi trường đã được xác định bắt buộc, NULL thường là FAIL; nếu chỉ bắt buộc trong một điều kiện mà điều kiện chưa biết, quy tắc có điều kiện có thể là UNKNOWN.
- **Hợp lệ:** dữ liệu có mặt sai miền là FAIL; NULL có thể là UNKNOWN của phép kiểm tra miền và FAIL của phép kiểm tra bắt buộc.
- **Chính xác:** thiếu nguồn chuẩn khiến chưa thể kết luận accuracy; phải đo thêm tỷ lệ đối soát.
- **Nhất quán:** khi quy tắc phụ thuộc vào trạng thái chưa xác minh, kết quả có thể UNKNOWN; khi đã có đủ hai phía và vi phạm ràng buộc, là FAIL.
- **Duy nhất:** không thể biết khóa trùng bằng cách chỉ kiểm tra một bản ghi; cần toàn tập/khóa đã biết. Khóa NULL là lỗi completeness và không phải bằng chứng uniqueness đã đạt.
- **Kịp thời:** sự kiện chưa đến đích cần được tính theo **nguồn kỳ vọng và thời hạn**; trước hạn là đang chờ, sau hạn có thể là FAIL SLO, không được bị bỏ khỏi mẫu số.

## 8. Chờ đồng bộ, cutoff và cập nhật kết quả

Một giá trị UNKNOWN có thể là trạng thái **tạm thời theo vòng đời dữ liệu**. Cần thống nhất thời điểm nó được phép tồn tại.

Giả sử hệ thống tạo đơn lúc 09:00, phát trạng thái PAID lúc 09:02, và sự kiện chứa `paid_at` có thể đến sau tối đa 5 phút theo hợp đồng.

| Mốc quan sát | Dữ liệu | Kết quả bằng chứng | Hành động vận hành |
|---|---|---|---|
| 09:03 | PAID, paid_at NULL | Điều kiện chưa thỏa, nhưng trong cửa sổ hội tụ | **DEFER / PENDING**; theo dõi chờ đủ |
| 09:07 | PAID, paid_at NULL | Đã hết hạn cho phép cập nhật | **FAIL**; cảnh báo, cách ly tùy mức độ |
| 09:09 | PAID, paid_at hợp lệ | Hiện tại đạt quy tắc | **PASS** tại snapshot 09:09; ghi nhận lỗi quá hạn đã xảy ra |
| 09:12 | PAID, paid_at bị xóa do sửa lỗi sai | Lại không đạt tại snapshot 09:12 | **FAIL** và điều tra lịch sử sửa đổi |

Mốc 09:07 chỉ là minh họa. Khi áp dụng, phải xác định rõ **hạn đo từ thời điểm nào**, quan hệ với watermark, timestamp nguồn, batch và múi giờ. Không dùng thời điểm hệ thống chạy kiểm tra làm mốc thay thế nếu điều đó khiến hạn thay đổi tùy lịch job.

Nên phân biệt:

- **Evaluation state:** PASS / FAIL / UNKNOWN / NOT_APPLICABLE — kết luận từ dữ liệu tại một snapshot và thời điểm chính sách.
- **Operational disposition:** ACCEPT / DEFER / QUARANTINE / ALERT / HOLD_PUBLISH — hành động xử lý.
- **Lifecycle:** PROVISIONAL / FINAL / CORRECTED — trạng thái công bố và phiên bản kết quả.

Một bản ghi có thể có bằng chứng chưa đầy đủ, được **DEFER** để chờ tới hạn, rồi **FAIL** nếu vẫn thiếu. Sau khi sửa, phép đo snapshot mới có thể PASS, nhưng lỗi timeliness hay vi phạm trước đó vẫn phải được ghi nhận trong lịch sử SLA/SLO.

### 8.1. Không để dữ liệu đến muộn bị “biến mất”

Nếu pipeline chỉ tính chất lượng trên **bản ghi đã nhận**, những sự kiện chưa đến sẽ không xuất hiện trong bất kỳ phép đo validity hay completeness ở đích nào. Với dữ liệu trọng yếu, phải đối soát với **manifest nguồn** theo event ID, partition, cửa sổ thời gian hoặc dữ liệu chuẩn.

Ví dụ, nguồn kỳ vọng 1.000 giao dịch nhưng đích mới nhận 980:

- Tỷ lệ **coverage nguồn–đích** = 980/1.000 = **98%** khi manifest hoàn chỉnh và các ID đều phân biệt.
- Tỷ lệ **đầy đủ customer_id ở đích** có thể là 980/980 = **100%**, nhưng không chứng minh đủ 1.000 sự kiện.
- Các 20 sự kiện chưa đến phải có trạng thái rõ ràng tại cutoff, không loại khỏi mẫu số bằng `INNER JOIN`.

## 9. Java 17: mô hình hóa kết quả quy tắc có ngữ nghĩa

Trong tầng ứng dụng, tránh phương thức chỉ trả về `boolean` khi có thể **chưa biết** hoặc **không áp dụng**. Với dữ liệu không xác định, ép `null` thành `false` hoặc `true` sẽ làm mất thông tin.

Ví dụ Java 17:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class QualityRuleEvaluator {
    enum Result {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    private static final Set<String> VALID_STATUSES =
            Set.of("PENDING", "PAID", "SHIPPED", "CANCELLED");

    record Order(
            String orderId,
            String customerId,
            BigDecimal amountVnd,
            String status,
            Instant paidAt
    ) {}

    static Result customerCompleteness(Order order) {
        return order.customerId() == null
                || order.customerId().isBlank()
                ? Result.FAIL : Result.PASS;
    }

    static Result amountValidity(Order order) {
        if (order.amountVnd() == null) return Result.UNKNOWN;
        return order.amountVnd().signum() >= 0
                ? Result.PASS : Result.FAIL;
    }

    static Result statusValidity(Order order) {
        if (order.status() == null) return Result.UNKNOWN;
        return VALID_STATUSES.contains(order.status())
                ? Result.PASS : Result.FAIL;
    }

    static Result paidAtForPaid(Order order) {
        if (statusValidity(order) != Result.PASS) {
            return Result.UNKNOWN; // prerequisite not verified
        }
        if (!"PAID".equals(order.status())) {
            return Result.NOT_APPLICABLE;
        }
        return order.paidAt() != null
                ? Result.PASS : Result.FAIL;
    }

    static Map<Result, Long> countPaidAtOutcomes(List<Order> orders) {
        Map<Result, Long> counts = new EnumMap<>(Result.class);
        for (Result result : Result.values()) {
            counts.put(result, 0L);
        }
        for (Order order : orders) {
            Result result = paidAtForPaid(order);
            counts.put(result, counts.get(result) + 1);
        }
        return counts;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O01", "C01", new BigDecimal("100"),
                    "PAID", Instant.parse("2026-12-09T02:02:00Z")),
            new Order("O02", "C02", new BigDecimal("200"),
                    "PAID", null),
            new Order("O03", "C03", new BigDecimal("50"),
                    "PENDING", null),
            new Order("O04", "", new BigDecimal("70"),
                    null, null),
            new Order("O05", "C05", new BigDecimal("-5"),
                    "UNKNOWN", null)
        );
        System.out.println(countPaidAtOutcomes(orders));
    }
}
~~~

Kết quả đếm năm hàng mẫu:

~~~text
{PASS=1, FAIL=1, UNKNOWN=2, NOT_APPLICABLE=1}
~~~

**Giới hạn của ví dụ Java:**

- Nó kiểm tra **một bản ghi** và điều kiện phụ thuộc, chưa kiểm tra duy nhất toàn tập hoặc chính xác so với sổ cái.
- Đoạn mã không tự quản lý khoảng hội tụ. Muốn hỗ trợ DEFER, cần truyền **mốc sự kiện, deadline, as_of** và chính sách cho phép; tránh dùng `Instant.now()` ở mỗi lần xử lý khiến kết quả không tái lập.
- Trong hệ thống thật, một kết quả nên chứa `rule_id`, `dimension`, `result`, `reason_code`, `field`, `entity_id`, `observed_at`, `rule_version`, `severity`, `evidence_reference`.
- Không ghi thẳng thông tin nhạy cảm vào log lỗi; sử dụng khóa truy vết và quyền truy cập phù hợp.

Mỗi kết quả nên có **mã lý do có cấu trúc**, chẳng hạn `MISSING_CUSTOMER_ID`, `UNKNOWN_STATUS_DOMAIN`, `PAID_AT_REQUIRED`, `REFERENCE_UNAVAILABLE`. Các mã này giúp tổng hợp theo lỗi và xử lý đúng bộ phận, thay vì chỉ có chữ “invalid”.

## 10. Đưa quy tắc vào pipeline và giám sát

Một vòng xử lý chất lượng có thể gồm:

~~~mermaid
flowchart LR
    A["Nguồn / sự kiện"] --> B["Chuẩn hóa giá trị có truy vết"]
    B --> C["Xác định điều kiện áp dụng"]
    C --> D["Đánh giá PASS / FAIL / UNKNOWN / N/A"]
    D --> E["Lưu kết quả, bằng chứng, rule version"]
    E --> F{"Quyết định xử lý"}
    F -->|"PASS"| G["Chấp nhận"]
    F -->|"UNKNOWN, còn hạn"| H["Chờ làm giàu / kiểm tra lại"]
    F -->|"FAIL hoặc quá hạn"| I["Cách ly / cảnh báo / chặn theo severity"]
    H --> D
    I --> J["Sửa nguồn / nạp bù / đối soát"]
    J --> D
~~~

### 10.1. Bộ chỉ số cần theo dõi

| Metric | Ý nghĩa | Điểm cần lưu ý |
|---|---|---|
| `pass_count`, `fail_count` | Có bao nhiêu đơn vị chắc chắn đạt/vi phạm | Phải công bố grain và tập áp dụng |
| `unknown_count` | Chưa đủ dữ liệu để xác minh | Phân loại theo lý do và thời hạn chờ |
| `not_applicable_count` | Đã xác minh ngoài phạm vi quy tắc | Không tự gọi đó là PASS |
| `evaluation_coverage_pct` | Phần đơn vị ứng viên đã phân xử được | Đo cùng `pass_rate` để tránh tỷ lệ đẹp giả |
| `missing_source_events` | Số ID kỳ vọng chưa nhận | Cần manifest nguồn, không thể chỉ query đích |
| `unknown_age_p95` | Thời gian chờ xác minh ở những bản ghi UNKNOWN | Giúp nhận diện lỗi tồn đọng và trễ nguồn |
| `reclassified_count` | Số bản ghi chuyển UNKNOWN → PASS/FAIL | Lưu lịch sử và nguyên nhân cập nhật |
| `unknown_after_deadline` | Bản ghi chưa đủ bằng chứng sau hạn | Cần alert và quyết định xử lý |
| `no_data_windows` | Cửa sổ không có dữ liệu đủ điều kiện đo | Không mặc định 100% PASS; so với heartbeat nguồn |

### 10.2. Quy trình phản ứng theo mức ảnh hưởng

1. **Phát hiện:** ghi nhận mọi kết quả PASS/FAIL/UNKNOWN/NOT_APPLICABLE, kể cả khi dữ liệu bị cách ly.
2. **Phân loại nguyên nhân:** missing bắt buộc, placeholder, nguồn tham chiếu chưa sẵn, giá trị trạng thái không hợp lệ, đồng bộ chưa hoàn tất.
3. **Gắn deadline:** đối với trường hợp có thể bổ sung, định nghĩa mốc chờ và owner phụ trách.
4. **Quyết định xử lý:** dữ liệu trọng yếu có thể phải HOLD/QUARANTINE; dữ liệu phụ có thể được đánh dấu tạm thời. Không âm thầm xóa UNKNOWN khỏi mẫu số.
5. **Đối soát hoặc sửa:** chỉ sửa theo bằng chứng nguồn đáng tin; không thay NULL bằng giá trị mặc định để làm đẹp chỉ số.
6. **Đánh giá lại:** dùng cùng phiên bản quy tắc hoặc ghi version mới, giữ kết quả trước/sau và ảnh hưởng tới SLO.
7. **Kiểm tra các chiều khác:** khi chặn bản ghi không hợp lệ, độ đầy đủ hoặc kịp thời ở đích có thể giảm; giám sát cả hai chiều.

### 10.3. Bảng quy tắc có phiên bản

Một schema lưu kết quả tối thiểu:

~~~text
rule_id, rule_version, dimension, dataset, grain,
entity_id, snapshot_id, observed_at,
applicability, result, reason_code, severity,
expected_deadline, evidence_ref, owner,
action, resolution_status, resolved_at
~~~

Lưu `applicability` cùng `result` giúp phân biệt “đã xác minh không áp dụng” và “chưa biết có áp dụng không”. Khi schema nguồn hoặc điều kiện nghiệp vụ thay đổi, cần kiểm tra ảnh hưởng tới kết quả lịch sử, không so sánh tỷ lệ trước/sau mà bỏ qua thay đổi định nghĩa.

## 11. Các lỗi thiết kế phổ biến

| Sai lầm | Kết quả nguy hiểm | Cách khắc phục |
|---|---|---|
| `COALESCE(amount_vnd, 0)` cho mọi đơn | Che thiếu giá trị; số tiền tổng hợp có thể sai | Giữ NULL và cờ dữ liệu thiếu, chỉ ước lượng khi được phê duyệt |
| `COALESCE(status, 'PENDING')` | Một trạng thái chưa biết thành nghiệp vụ PENDING giả | Trả UNKNOWN, bổ sung nguồn xác nhận |
| Dùng `WHERE status <> 'PAID'` để đếm mọi đơn không PAID | Bỏ sót status NULL | Đếm NULL riêng và kiểm tra domain |
| Chỉ báo `pass / (pass + fail)` | Tỷ lệ đẹp giả khi nhiều UNKNOWN | Công bố UNKNOWN và evaluation coverage |
| Coi `NOT_APPLICABLE` là PASS | Làm loãng tỷ lệ lỗi ở tập áp dụng thật | Loại khỏi mẫu số kiểm tra, báo số lượng riêng |
| Coi mọi NULL là FAIL | Đánh lỗi trường tùy chọn/không áp dụng | Kiểm tra applicability trước |
| Coi UNKNOWN là không có vấn đề | Có thể công bố sai khi chưa có nguồn chuẩn | Chính sách chặn/đợi rõ theo mức độ rủi ro |
| Chạy `CHECK (x >= 0)` rồi cho rằng x không NULL | SQL CHECK chấp nhận UNKNOWN | Kết hợp NOT NULL khi x bắt buộc |
| Dùng `NOT IN (subquery)` với subquery có NULL | Có thể bỏ sót khóa không khớp | `NOT EXISTS` với chính sách NULL rõ |
| Xóa hàng lỗi rồi đo lại trên phần còn lại | Tỷ lệ PASS tăng, completeness giảm | Giữ bản ghi lỗi, chỉ số trước/sau lọc và nguồn kỳ vọng |
| Đối soát với bảng tham chiếu thiếu dữ liệu nhưng gán PASS | “Accuracy” không có bằng chứng | Trả UNKNOWN/UNVERIFIED, đo tỷ lệ đối soát |
| Không lưu thời hạn và phiên bản quy tắc | Không giải thích được kết quả thay đổi | Lưu cutoff, snapshot, deadline và rule_version |

## 12. Bài tập thực hành

### Tình huống A: phân loại quy tắc

Cho bảng tám dòng ở mục 5. Áp dụng bốn quy tắc:

- `R1`: customer_id không NULL và không rỗng cho mọi đơn.
- `R2`: số tiền không âm, nhưng nếu NULL thì phép đo validity là UNKNOWN; completeness tiền đo riêng.
- `R3`: status thuộc `PENDING, PAID, SHIPPED, CANCELLED`.
- `R4`: nếu status hợp lệ và bằng PAID thì phải có paid_at; status không hợp lệ/thiếu thì UNKNOWN, status hợp lệ khác PAID thì NOT_APPLICABLE.

**Câu hỏi:**

1. Vì sao O05 là FAIL ở R3 nhưng UNKNOWN ở R4?
2. Tại sao O06 trả UNKNOWN ở R2, nhưng có thể FAIL ở một quy tắc completeness tiền?
3. Đối với R4, tính PASS, FAIL, UNKNOWN, NOT_APPLICABLE và pass rate trên những trường hợp đã đánh giá được.
4. Nếu dashboard chỉ công bố PASS/(PASS+FAIL), đã bỏ sót yếu tố rủi ro gì?
5. Có thể tính số **đơn hàng lỗi phân biệt** bằng tổng số FAIL của R1, R2, R3 và R4 không?

**Đáp án:**

1. O05 có status `'UNKNOWN'` là chuỗi ngoài miền → R3 **FAIL**. Vì R4 cần status hợp lệ để xác định áp dụng, R4 **UNKNOWN**.
2. NULL không cho biết tiền có không âm → R2 **UNKNOWN**; nếu tiền bắt buộc với đơn SHIPPED theo hợp đồng, kiểm tra completeness riêng **FAIL**.
3. R4: **PASS 2 (O01,O08), FAIL 1 (O02), UNKNOWN 2 (O04,O05), NOT_APPLICABLE 3 (O03,O06,O07)**. Pass among evaluated = **2/3 ≈ 66,67%**.
4. Dashboard giấu 2 bản ghi chưa thể đánh giá; mức bao phủ phân xử trong tập ứng viên chỉ là **3/5 = 60%**.
5. **Không.** Cùng bản ghi có thể lỗi nhiều quy tắc và có loại lỗi UNKNOWN; muốn số đơn hàng lỗi phân biệt cần đếm `DISTINCT order_id` trên tập các quy tắc vi phạm theo chính sách xác định.

### Tình huống B: tính tỷ lệ và xác định hạn chờ

Pipeline nhận 10.000 đơn thuộc một snapshot. Quy tắc kiểm tra thông tin đối soát có:

~~~text
PASS = 9.500
FAIL = 100
UNKNOWN = 300
NOT_APPLICABLE = 100
~~~

1. Tính PASS trong các bản ghi đánh giá được, tỷ lệ UNKNOWN trong tập ứng viên và PASS bảo thủ trong tập ứng viên.
2. Một số UNKNOWN đang chờ tham chiếu trong 10 phút, còn lại đã quá hạn. Nên báo tất cả là PASS, FAIL hay quản lý theo trạng thái và deadline?
3. Nếu SLO đòi **ít nhất 99,5% đánh giá được** trong tập ứng viên, snapshot này có đạt không?

**Đáp án:**

- Tập đã đánh giá = 9.500 + 100 = **9.600**. Pass among evaluated = **9.500/9.600 ≈ 98,96%**.
- Tập ứng viên = 9.500 + 100 + 300 = **9.900**. UNKNOWN = **300/9.900 ≈ 3,03%**; PASS bảo thủ = **9.500/9.900 ≈ 95,96%**.
- Evaluation coverage = **9.600/9.900 ≈ 96,97%** nên **không đạt** mục tiêu 99,5%.
- Với UNKNOWN còn hạn, gắn **DEFER** và đánh giá lại. Với UNKNOWN quá hạn, áp dụng hành động cảnh báo/chặn hoặc FAIL của quy tắc thời hạn theo hợp đồng, nhưng giữ nguyên bằng chứng thiếu/không xác minh trong lịch sử.

### Tình huống C: nhận diện bẫy SQL

Xét hai câu:

~~~sql
SELECT COUNT(*) FROM orders WHERE amount_vnd >= 0;
SELECT COUNT(*) FROM orders WHERE amount_vnd < 0;
~~~

Nếu có 100 hàng, kết quả lần lượt 90 và 5, có thể kết luận 5 hàng còn lại không có lỗi không?

**Không.** Năm hàng còn lại có thể có `amount_vnd IS NULL`, khiến cả hai điều kiện so sánh là UNKNOWN và không được chọn. Cần đo `COUNT(*) FILTER (WHERE amount_vnd IS NULL)`, xác định yêu cầu đầy đủ rồi mới kết luận.

## 13. Checklist áp dụng vào dự án

- [ ] Mỗi quy tắc có **mục đích nghiệp vụ, dimension, grain và owner**.
- [ ] Có định nghĩa riêng **NULL, rỗng, placeholder, không áp dụng và chưa biết** cho từng trường.
- [ ] Điều kiện áp dụng được xác minh **trước** điều kiện đạt; có trạng thái UNKNOWN khi điều kiện tiên quyết thiếu.
- [ ] Không dùng SQL `= NULL`/`<> NULL`; hiểu logic TRUE/FALSE/UNKNOWN, `WHERE` và `CHECK`.
- [ ] Không thay giá trị thiếu bằng 0/PENDING/UNKNOWN giả để làm đẹp metric.
- [ ] Kết quả phân biệt **PASS, FAIL, UNKNOWN, NOT_APPLICABLE** và hành động xử lý riêng.
- [ ] Quy định **thời điểm quan sát, thời hạn chờ, watermark, trạng thái final/corrected**.
- [ ] Công bố **PASS rate, UNKNOWN rate, evaluation coverage, NO_DATA** theo mẫu số rõ ràng.
- [ ] Khi đo accuracy, có **nguồn chuẩn độc lập** và trạng thái unverified.
- [ ] Khi đo completeness, có thể đối chiếu **manifest nguồn** để phát hiện sự kiện chưa đến.
- [ ] Khi chặn/cách ly dữ liệu, vẫn theo dõi ảnh hưởng tới **đầy đủ và kịp thời**.
- [ ] Quy tắc, kết quả, bằng chứng và lịch sử sửa lỗi có **version và khả năng truy vết**.

## Ghi nhớ

- **NULL trong SQL không đồng nghĩa FALSE**: nhiều phép so sánh cho kết quả UNKNOWN, và điều đó ảnh hưởng trực tiếp đến lọc, thống kê và ràng buộc.
- **Giá trị thiếu không tự động là lỗi**. Cần biết nó có bắt buộc, đã đến hạn và có thuộc phạm vi quy tắc hay không.
- **PASS / FAIL / UNKNOWN / NOT_APPLICABLE** giúp phân biệt bằng chứng, tránh cả báo xanh giả và báo lỗi cho trường không áp dụng.
- Đo chất lượng phải công bố **tử số, mẫu số, số UNKNOWN, số NOT_APPLICABLE và thời điểm quan sát**; tỷ lệ chỉ trên phần đánh giá được có thể che giấu độ thiếu bằng chứng.
- Với SQL/Java, hãy giữ nguyên dữ liệu gốc, đặt chính sách xử lý theo rủi ro, giám sát thời hạn và đối soát nguồn chuẩn; mọi lần bổ sung hoặc sửa dữ liệu phải được đánh giá lại có truy vết.
