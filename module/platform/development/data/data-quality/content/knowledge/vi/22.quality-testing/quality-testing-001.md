# Phân biệt kiểm thử quy tắc và đánh giá dữ liệu thực tế

## Mục tiêu bài học

Trong module **DATA_QUALITY**, hai câu hỏi thường bị nhầm lẫn:

1. **Quy tắc kiểm tra có được thiết kế và thực thi đúng không?** Ví dụ, với đơn hàng `PAID/VND` có số lượng 0, chương trình có trả đúng `FAIL/INVALID_DOMAIN`? Với thiếu giá, chương trình có trả `UNKNOWN` thay vì âm thầm cho qua?
2. **Dữ liệu đang có thực sự đạt chất lượng đến mức nào?** Trong một snapshot vận hành, bao nhiêu đơn hợp lệ, sai số tiền, thiếu bằng chứng hoặc trùng khóa; những cảnh báo đó có đúng theo bằng chứng nghiệp vụ không?

Câu hỏi thứ nhất thuộc **kiểm thử quy tắc (rule testing)**. Câu hỏi thứ hai thuộc **đánh giá dữ liệu thực tế (data quality evaluation)**. Cả hai đều cần để xây một pipeline đáng tin cậy nhưng **không thể thay thế nhau**.

Bài nằm trong chương **Kiểm thử chất lượng**, với chủ đề **“Phân biệt kiểm thử quy tắc và đánh giá dữ liệu thực tế”**. Bài kết hợp phân tích định nghĩa và giới hạn của quy tắc, thiết kế các test cases có expected results độc lập, kiểm thử biên/NULL/phạm vi áp dụng, quan sát chất lượng sản xuất, kiểm tra sai dương–sai âm, giám sát data drift và thực hành **PostgreSQL cùng Java 17**.

Sau khi học, bạn có thể:

- Viết **rule contract** có phạm vi, đầu vào, phiên bản, trạng thái `PASS/FAIL/UNKNOWN/NOT_APPLICABLE` và ngưỡng quyết định.
- Phân biệt **test case**, **golden oracle**, **mutation/property test**, **snapshot production** và **nhãn đánh giá bởi chuyên gia**.
- Giải thích vì sao **20/20 test cases chạy đúng** không có nghĩa **20/20 record thực tế đạt chất lượng**.
- Giải thích vì sao tỷ lệ `PASS` trên dữ liệu sản xuất **không** phải tỷ lệ pass của test suite.
- Tính các tỷ lệ với **mẫu số phù hợp**; không biến `UNKNOWN` hoặc `NOT_APPLICABLE` thành `PASS`.
- Thực hành trên hai tập dữ liệu giả định: **20 golden cases** và **20 dòng vận hành** có **11 PASS, 4 FAIL, 2 UNKNOWN, 3 NOT_APPLICABLE**.
- Nhận diện **một khóa nghiệp vụ xuất hiện hai lần**, dù cả hai dòng riêng lẻ có thể qua rule số tiền.
- Đối chiếu kết luận rule với bằng chứng nghiệp vụ độc lập để nhận ra **false alarms** và nhu cầu thay đổi policy.
- Thiết kế **quality gate, CI/CD kiểm thử quy tắc, production monitoring, quarantine và quy trình sửa lỗi có audit**.

**Lưu ý phạm vi:** Tất cả dữ liệu, đơn hàng, reviewer labels và con số trong bài đều **giả định** để học. Công thức `quantity × unit_price` chỉ phù hợp với hợp đồng đơn giản **không thuế/chiết khấu/phí**. Trong nghiệp vụ thật, phải xác minh cách tính tổng tiền trước khi gọi sự khác biệt là “sai”.

---

## 1. Hai hoạt động, hai câu hỏi chứng minh khác nhau

| Khía cạnh | Kiểm thử quy tắc | Đánh giá dữ liệu thực tế |
| --- | --- | --- |
| **Mục đích** | Chứng minh logic kiểm tra thực thi **đúng điều đã đặc tả**. | Đo xem dữ liệu **hiện có** đáp ứng rule/nhu cầu nghiệp vụ đến đâu. |
| **Đầu vào** | Test cases có chủ đích: đúng, sai, NULL, biên, ngoại lệ. | Dữ liệu quan sát từ source/warehouse/stream theo snapshot. |
| **Nguồn expected** | Golden oracle từ đặc tả và chuyên gia, không sao chép kết quả từ code. | Manifest/nguồn thẩm quyền/reference/nhãn xác minh hoặc quy tắc đã được duyệt. |
| **Tính đại diện** | Chủ yếu **bao phủ hành vi**, không mô phỏng tần suất thực tế. | Cần **đại diện đúng population, kỳ, tenant, source** và có sampling bias rõ. |
| **Thành công** | Actual decision của engine khớp expected decision trên các cases. | Số lỗi/thiếu/không đủ bằng chứng phù hợp; dữ liệu đạt consumer gate. |
| **Ví dụ chỉ số** | 20/20 golden cases matched; mutation score. | 4/15 evaluable records FAIL; 2/17 applicable thiếu evidence. |
| **Giới hạn** | Test suite có thể thiếu tình huống; rule contract có thể sai nghiệp vụ. | Một tập data có thể tình cờ không có lỗi; code vẫn sai ở biên chưa xuất hiện. |
| **Lỗi phổ biến** | Chỉ test happy path, oracle lấy từ implementation, không test N/A. | Lấy `COUNT(PASS)/COUNT(raw)` tùy tiện, gộp UNKNOWN thành PASS, thiếu lineage. |

**Ví dụ đối lập:**

- Bộ test tạo cố ý **7 trường hợp FAIL**. Rule engine trả FAIL đúng cả 7 thì đó là **kiểm thử đạt**, không phải “chất lượng kém”.
- Trong dữ liệu thực tế có **4 FAIL**. Điều này nói rằng có **4 dòng bị rule cảnh báo**, chưa tự chứng minh 4 dòng đều sai về thực tế nghiệp vụ; cần xem **evidence, hợp đồng, ngoại lệ và nguồn có thẩm quyền**.

### 1.1. Hai dạng “đúng” khác nhau

**Đúng theo đặc tả (conformance correctness):** Engine trả đúng quyết định đã được yêu cầu. Ví dụ: khi `quantity=0`, rule v1 phải trả `INVALID_DOMAIN`.

**Đúng theo thế giới nghiệp vụ (business truth):** Hợp đồng rule có phản ánh chính xác trường hợp thực tế không? Ví dụ: tổng tiền đã áp dụng giảm giá thì **không** thể luôn so với `quantity × list_price` và kết luận mọi chênh lệch là dữ liệu sai.

Một bộ kiểm thử 100% có thể chứng minh implementation phù hợp với **một đặc tả sai/thiếu**. Vì vậy kiểm thử quy tắc còn cần **review đặc tả với data owner**, không chỉ unit test code.

### 1.2. Hai trục chất lượng khác nhau

\[
\text{Rule implementation confidence}
\ne
\text{Observed data quality}.
\]

Chúng cần được đo, giám sát và chịu trách nhiệm khác nhau. Một dashboard có thể báo:

- **Rule tests:** 20/20 cases passed, version `R-AMOUNT-001:v1`.
- **Actual data:** 11 PASS, 4 FAIL, 2 UNKNOWN, 3 NOT_APPLICABLE trên 20 dòng.
- **Business review:** 3/4 flagged rows thực sự cần sửa; một cảnh báo là ngoại lệ giảm giá hợp lệ.

Ba dòng trên không mâu thuẫn. Chúng mô tả **code**, **population dữ liệu** và **độ phù hợp với thực tế nghiệp vụ**.

## 2. Đặc tả quy tắc có thể kiểm thử được

Trước khi viết test, hãy biểu diễn quy tắc bằng hợp đồng có phiên bản.

| Trường hợp đồng | Giá trị trong bài |
| --- | --- |
| `rule_id` | `R-AMOUNT-001` |
| `rule_version` | `v1` |
| **Mục đích** | Kiểm tra miền và tính nhất quán phép tính tổng tiền đơn giản. |
| **Grain đầu vào** | Một **row occurrence** nhận từ nguồn; không tự suy unique business order. |
| **Phạm vi status** | Chỉ `PAID`; `PENDING` và `CANCELLED` không áp dụng. |
| **Phạm vi tiền tệ** | Chỉ `VND`; `USD` không áp dụng rule này. |
| **Domain quantity** | Số nguyên từ **1 đến 10**, bao gồm cả hai đầu. |
| **Domain price** | `unit_price > 0`. |
| **Domain amount** | `reported_amount >= 0`; so số tiền theo decimal chính xác. |
| **Công thức** | `reported_amount = quantity * unit_price`, không thuế/phí/giảm giá. |
| **Thiếu status/currency không rõ scope** | `UNKNOWN / UNKNOWN_SCOPE`. |
| **Thiếu quantity/price/amount khi đã vào scope** | `UNKNOWN / MISSING_EVIDENCE` cho rule này. |
| **Ngoài domain đã xác minh** | `FAIL / INVALID_DOMAIN`. |
| **Sai công thức với đủ bằng chứng** | `FAIL / AMOUNT_MISMATCH`. |
| **Đúng hoàn toàn trong scope** | `PASS / PASS_RULE`. |
| **Không thuộc status/currency policy** | `NOT_APPLICABLE`, **không** coi là PASS. |
| **Kết quả áp dụng** | Verdict, reason code, rule version, source row ID, snapshot, as-of. |

**Giới hạn quan trọng:** Đây là **quy tắc kiểm tra tính hợp lệ và nhất quán số học**, không phải bằng chứng tính chính xác tuyệt đối. Một đơn có giá sai trong nguồn nhưng `quantity × unit_price` vẫn khớp sẽ PASS rule này. Muốn đánh giá **accuracy**, cần đối soát với bảng giá/biên lai/hợp đồng/nguồn thẩm quyền độc lập.

### 2.1. Không đánh đồng missing input với rule FAIL

Có hai cách thiết kế đều có thể hợp lệ:

- Rule riêng `R-CUSTOMER-REQUIRED` kiểm tra sự hiện diện của `customer_id`; thiếu thì **FAIL** vì đó là một vi phạm đã biết.
- Rule `R-AMOUNT-001` cần đủ `quantity`, `unit_price` và `reported_amount` để xác nhận công thức. Nếu thiếu một thành phần, kết luận về **công thức** là **UNKNOWN**, trong khi một rule **completeness** riêng sẽ FAIL thành phần thiếu.

Không dùng `COALESCE(unit_price,0)` để biến “chưa biết giá” thành giá 0 rồi chấm PASS/FAIL tùy tiện. **UNKNOWN không được tính vào PASS**, và cần một luồng xử lý bằng chứng thiếu riêng.

### 2.2. Phân biệt UNKNOWN_SCOPE và NOT_APPLICABLE

- `status=NULL`: chưa biết có phải PAID hay không ⇒ **UNKNOWN_SCOPE**.
- `status='PAI D'`: không thuộc danh mục status đã phê duyệt ⇒ **UNKNOWN_SCOPE** và cần rule domain riêng.
- `status='CANCELLED'`: đã xác định không áp dụng amount rule này ⇒ **NOT_APPLICABLE**.
- `status='PAID', currency='USD'`: rule chỉ áp dụng VND ⇒ **NOT_APPLICABLE** cho **R-AMOUNT-001**, nhưng cần **quy tắc riêng cho USD**.
- `status='PAID', currency=NULL`: không biết rule VND có áp dụng không ⇒ **UNKNOWN_SCOPE**.

Một bộ test chỉ có `PASS` và `FAIL` không kiểm tra được những khác biệt quan trọng này.

### 2.3. Thứ tự quyết định có ý nghĩa

Thứ tự trong ví dụ:

1. Kiểm tra `status` có nằm trong danh mục hay không.
2. Nếu status không phải PAID ⇒ `OUT_OF_SCOPE_STATUS`.
3. Với PAID, kiểm tra currency thuộc danh mục.
4. Nếu currency không phải VND ⇒ `OUT_OF_SCOPE_CURRENCY`.
5. Với PAID/VND, kiểm tra ba input cần thiết; thiếu ⇒ `MISSING_EVIDENCE`.
6. Với đủ input, kiểm tra miền quantity/price/amount; sai ⇒ `INVALID_DOMAIN`.
7. Nếu miền hợp lệ, so phép tính tiền; sai ⇒ `AMOUNT_MISMATCH`.
8. Ngược lại ⇒ `PASS_RULE`.

Đây là **một primary verdict**, không có nghĩa node/record chỉ có một lỗi. Trong pipeline thực tế, có thể ghi **multi-rule findings**, ví dụ thiếu customer và sai amount cùng lúc. Thứ tự chỉ tránh đánh giá phép so sánh khi tiền đề chưa hợp lệ.

## 3. Kiểm thử quy tắc phải dùng oracle độc lập

### 3.1. Golden case là gì?

Một **golden case** gồm:

- Tên case và lý do đưa vào bộ test.
- Dữ liệu đầu vào có kiểm soát.
- `expected_verdict` và `expected_reason`.
- Nguồn của kỳ vọng: điều khoản đặc tả, quyết định data owner, contract hoặc ví dụ đã phê duyệt.
- Rule version, ngày hiệu lực và người review.
- Mức độ critical của case nếu sai.

**Không làm:** chạy code hiện tại, lấy output làm expected rồi ghi test “output vẫn giống output”. Cách đó khóa chặt chính lỗi hiện có, không tạo bằng chứng độc lập.

### 3.2. Bộ 20 tình huống kiểm thử R-AMOUNT-001:v1

| Case | Đầu vào khác biệt | Expected verdict / reason |
| --- | --- | --- |
| T01 | PAID/VND, qty=1, 100.000×1=100.000 | PASS / PASS_RULE |
| T02 | PAID/VND, qty=10, 25.000×10=250.000 | PASS / PASS_RULE |
| T03 | qty=11, amount số học khớp | FAIL / INVALID_DOMAIN |
| T04 | qty=0, amount=0 | FAIL / INVALID_DOMAIN |
| T05 | qty=2, 100.000×2, amount=199.999 | FAIL / AMOUNT_MISMATCH |
| T06 | qty=2, 100.000×2, amount=200.001 | FAIL / AMOUNT_MISMATCH |
| T07 | Thiếu unit_price | UNKNOWN / MISSING_EVIDENCE |
| T08 | Thiếu quantity | UNKNOWN / MISSING_EVIDENCE |
| T09 | Thiếu reported_amount | UNKNOWN / MISSING_EVIDENCE |
| T10 | CANCELLED với amount không khớp | NOT_APPLICABLE / OUT_OF_SCOPE_STATUS |
| T11 | PENDING với amount khớp | NOT_APPLICABLE / OUT_OF_SCOPE_STATUS |
| T12 | PAID/USD, amount=100 | NOT_APPLICABLE / OUT_OF_SCOPE_CURRENCY |
| T13 | PAID nhưng currency NULL | UNKNOWN / UNKNOWN_SCOPE |
| T14 | Status NULL | UNKNOWN / UNKNOWN_SCOPE |
| T15 | Giá bằng 0, quantity=1 | FAIL / INVALID_DOMAIN |
| T16 | Amount âm -1 | FAIL / INVALID_DOMAIN |
| T17 | qty=3, giá 70.000, amount=210.000 | PASS / PASS_RULE |
| T18 | qty=3, giá 70.000, amount=210.001 | FAIL / AMOUNT_MISMATCH |
| T19 | Status `PAI D` không thuộc danh mục | UNKNOWN / UNKNOWN_SCOPE |
| T20 | Currency `VN D` không thuộc danh mục | UNKNOWN / UNKNOWN_SCOPE |

Phân bố expected verdict **cố ý không giống thực tế sản xuất**:

| Expected verdict | Số golden cases |
| --- | ---: |
| PASS | **3** |
| FAIL | **7** |
| UNKNOWN | **7** |
| NOT_APPLICABLE | **3** |
| **Tổng** | **20** |

Nếu implementation trả đúng verdict/reason cho **20/20**, bộ test **PASS 100%** dù chỉ **3 case có verdict PASS**. Ngược lại, nếu code trả PASS cho cả 20 case, đó là **lỗi kiểm thử nghiêm trọng**, không phải dữ liệu sạch.

### 3.3. Các lớp test cần phối hợp

**Specification review:** rule contract đúng nhu cầu domain, scope, timezone, currency, grain, authority và cách xử lý UNKNOWN không?

**Unit tests:** kiểm tra toán tử và đường rẽ nhánh với dữ liệu tối giản. Ví dụ hai biên quantity 1/10, phía ngoài 0/11.

**Negative tests:** kiểm tra input sai đã xác định: amount lệch ±1, giá không dương, input thiếu.

**Contract tests:** producer/consumer có truyền đúng schema, status/currency domain và rule version không?

**Integration tests:** thử với SQL engine, JDBC/Java, NULL semantics, precision, join/reference và sink transactions.

**Metamorphic/property tests:** kiểm tra quan hệ đúng trên nhiều dữ liệu sinh ra: tăng qty và total tương ứng vẫn PASS trong miền; đổi một total đúng thêm 1 phải FAIL.

**Mutation tests:** thay một điều kiện quan trọng của code thành điều kiện sai có chủ đích; test suite có bắt được không?

**Regression tests:** sau thay rule/pipeline, những verdict dự kiến của v1 còn đúng không, hoặc expected đã được phê duyệt cập nhật cho v2 chưa?

**Shadow/canary:** chạy phiên bản rule mới song song trên production snapshot, đo thay đổi outcome và false alarm trước rollout.

**Production monitoring:** đo trên dữ liệu thật, không coi bản test fixture là dữ liệu thật.

## 4. PostgreSQL: dùng hai population tách biệt nhưng cùng bộ luật

Ví dụ PostgreSQL 14+ sử dụng bảng tạm. Chạy **theo thứ tự trong cùng một session**. Để tránh hai bản implementation khác nhau, cả golden cases và dữ liệu quan sát cùng chạy qua **một view phân loại duy nhất**, nhưng **expected verdict** được lưu ở bảng khác độc lập.

Có hai population:

- `TEST`: test cases được **thiết kế**, expected có trong `golden_rule_cases`.
- `OBSERVED`: các record đã quan sát trong nguồn giả định, **không có expected record-level mặc định**.

Phải luôn lọc `population` khi tính tỷ lệ; không cộng test cases vào dữ liệu vận hành.

### 4.1. Tạo bảng nhận hai tập kiểm tra

~~~sql
CREATE TEMP TABLE rule_inputs (
    population text NOT NULL
        CHECK (population IN ('TEST','OBSERVED')),
    row_id text NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    order_status text,
    currency text,
    quantity integer,
    unit_price numeric(18,0),
    reported_amount numeric(18,0),
    received_at timestamptz,
    PRIMARY KEY (population,row_id)
);

CREATE TEMP TABLE golden_rule_cases (
    case_id text PRIMARY KEY,
    expected_verdict text NOT NULL CHECK (
        expected_verdict IN (
            'PASS','FAIL','UNKNOWN','NOT_APPLICABLE'
        )
    ),
    expected_reason text NOT NULL,
    specification_version text NOT NULL
);
~~~

Không đặt `CHECK(quantity>0)` hoặc `NOT NULL` lên ba field dữ liệu thử vì bộ test **cố tình chứa quantity=0, 11, NULL, giá NULL và amount âm**. Trong sản xuất, một constraint ở tầng raw không nên làm mất evidence lỗi trước khi DQ pipeline ghi nhận; constraint ở curated target có thể khác.

### 4.2. Chèn 20 inputs kiểm thử

~~~sql
WITH cases(
    case_id, order_status, currency,
    quantity, unit_price, reported_amount
) AS (
    VALUES
    ('T01','PAID','VND', 1,100000,100000),
    ('T02','PAID','VND',10, 25000,250000),
    ('T03','PAID','VND',11, 10000,110000),
    ('T04','PAID','VND', 0,100000,     0),
    ('T05','PAID','VND', 2,100000,199999),
    ('T06','PAID','VND', 2,100000,200001),
    ('T07','PAID','VND', 2,  NULL,200000),
    ('T08','PAID','VND',NULL,100000,200000),
    ('T09','PAID','VND', 2,100000,  NULL),
    ('T10','CANCELLED','VND',2,100000,199999),
    ('T11','PENDING','VND',2,100000,200000),
    ('T12','PAID','USD',2,50,100),
    ('T13','PAID',NULL,2,100000,200000),
    ('T14',NULL,'VND',2,100000,200000),
    ('T15','PAID','VND',1,0,0),
    ('T16','PAID','VND',1,100000,-1),
    ('T17','PAID','VND',3,70000,210000),
    ('T18','PAID','VND',3,70000,210001),
    ('T19','PAI D','VND',2,100000,200000),
    ('T20','PAID','VN D',2,100000,200000)
)
INSERT INTO rule_inputs (
    population,row_id,tenant_id,order_id,
    order_status,currency,quantity,unit_price,reported_amount
)
SELECT
    'TEST',case_id,'A',case_id,
    order_status,currency,quantity,unit_price,reported_amount
FROM cases;
~~~

### 4.3. Chèn expected results theo oracle đã phê duyệt

~~~sql
INSERT INTO golden_rule_cases (
    case_id,expected_verdict,expected_reason,
    specification_version
)
VALUES
    ('T01','PASS','PASS_RULE','R-AMOUNT-001:v1'),
    ('T02','PASS','PASS_RULE','R-AMOUNT-001:v1'),
    ('T03','FAIL','INVALID_DOMAIN','R-AMOUNT-001:v1'),
    ('T04','FAIL','INVALID_DOMAIN','R-AMOUNT-001:v1'),
    ('T05','FAIL','AMOUNT_MISMATCH','R-AMOUNT-001:v1'),
    ('T06','FAIL','AMOUNT_MISMATCH','R-AMOUNT-001:v1'),
    ('T07','UNKNOWN','MISSING_EVIDENCE','R-AMOUNT-001:v1'),
    ('T08','UNKNOWN','MISSING_EVIDENCE','R-AMOUNT-001:v1'),
    ('T09','UNKNOWN','MISSING_EVIDENCE','R-AMOUNT-001:v1'),
    ('T10','NOT_APPLICABLE','OUT_OF_SCOPE_STATUS','R-AMOUNT-001:v1'),
    ('T11','NOT_APPLICABLE','OUT_OF_SCOPE_STATUS','R-AMOUNT-001:v1'),
    ('T12','NOT_APPLICABLE','OUT_OF_SCOPE_CURRENCY','R-AMOUNT-001:v1'),
    ('T13','UNKNOWN','UNKNOWN_SCOPE','R-AMOUNT-001:v1'),
    ('T14','UNKNOWN','UNKNOWN_SCOPE','R-AMOUNT-001:v1'),
    ('T15','FAIL','INVALID_DOMAIN','R-AMOUNT-001:v1'),
    ('T16','FAIL','INVALID_DOMAIN','R-AMOUNT-001:v1'),
    ('T17','PASS','PASS_RULE','R-AMOUNT-001:v1'),
    ('T18','FAIL','AMOUNT_MISMATCH','R-AMOUNT-001:v1'),
    ('T19','UNKNOWN','UNKNOWN_SCOPE','R-AMOUNT-001:v1'),
    ('T20','UNKNOWN','UNKNOWN_SCOPE','R-AMOUNT-001:v1');
~~~

Đây là **golden data** phục vụ kiểm thử code. Khi triển khai thật, expected nên được review **trước** khi so với implementation; có người phê duyệt, lý do, policy version, các case từ incident đã xảy ra và lịch sử sửa. Không tái sinh toàn bộ expected bằng chính biểu thức `CASE` mà ta sắp test.

### 4.4. Viết một implementation cho cả TEST và OBSERVED

~~~sql
CREATE TEMP VIEW rule_evaluation AS
WITH classified AS (
    SELECT
        i.*,
        'R-AMOUNT-001:v1'::text AS rule_version,
        CASE
            WHEN order_status IS NULL
              OR order_status NOT IN (
                  'PAID','PENDING','CANCELLED'
              )
                THEN 'UNKNOWN_SCOPE'
            WHEN order_status <> 'PAID'
                THEN 'OUT_OF_SCOPE_STATUS'
            WHEN currency IS NULL
              OR currency NOT IN ('VND','USD')
                THEN 'UNKNOWN_SCOPE'
            WHEN currency <> 'VND'
                THEN 'OUT_OF_SCOPE_CURRENCY'
            WHEN quantity IS NULL
              OR unit_price IS NULL
              OR reported_amount IS NULL
                THEN 'MISSING_EVIDENCE'
            WHEN quantity < 1 OR quantity > 10
              OR unit_price <= 0
              OR reported_amount < 0
                THEN 'INVALID_DOMAIN'
            WHEN reported_amount
                 <> quantity * unit_price
                THEN 'AMOUNT_MISMATCH'
            ELSE 'PASS_RULE'
        END AS reason_code
    FROM rule_inputs i
)
SELECT
    *,
    CASE
        WHEN reason_code = 'PASS_RULE'
            THEN 'PASS'
        WHEN reason_code IN (
            'INVALID_DOMAIN','AMOUNT_MISMATCH'
        )
            THEN 'FAIL'
        WHEN reason_code IN (
            'UNKNOWN_SCOPE','MISSING_EVIDENCE'
        )
            THEN 'UNKNOWN'
        ELSE 'NOT_APPLICABLE'
    END AS verdict
FROM classified;
~~~

**Lưu ý SQL ba trị:** NULL của `quantity` không được tự động đánh đồng với 0 và kết luận phép nhân khớp; điều kiện `MISSING_EVIDENCE` xử lý trước khi tính mismatch. **Không** dùng `COALESCE(reported_amount,quantity*unit_price)` vì nó làm một record thiếu bằng chứng biến thành PASS.

**Lưu ý scope:** trạng thái và currency trong fixture là enum chuẩn hóa. Những giá trị như `"paid"` hoặc `"VN D"` không tự được nhận; một bước normalization có version có thể chạy trước, nhưng phải có test riêng cho nó.

## 5. Chạy kiểm thử quy tắc: đúng decision và đúng reason

### 5.1. Đối chiếu expected vs actual

~~~sql
WITH compared AS (
    SELECT
        g.case_id,
        g.expected_verdict,
        g.expected_reason,
        r.verdict AS actual_verdict,
        r.reason_code AS actual_reason,
        (
            g.expected_verdict IS NOT DISTINCT FROM r.verdict
            AND g.expected_reason
                IS NOT DISTINCT FROM r.reason_code
        ) AS matched
    FROM golden_rule_cases g
    LEFT JOIN rule_evaluation r
      ON r.population = 'TEST'
     AND r.row_id = g.case_id
)
SELECT
    COUNT(*) AS total_golden_cases,
    COUNT(*) FILTER (WHERE matched) AS matched_cases,
    COUNT(*) FILTER (WHERE NOT matched) AS failed_cases,
    ROUND(
        100.0 * (COUNT(*) FILTER (WHERE matched))
            / NULLIF(COUNT(*),0),2
    ) AS test_match_percent
FROM compared;
~~~

**Kết quả kỳ vọng:** **20 total, 20 matched, 0 failed, 100,00%**. Đây là **tỷ lệ test cases khớp oracle**, **không** phải chất lượng dữ liệu sản xuất.

Kiểm tra phần chênh lệch để debug:

~~~sql
SELECT
    g.case_id,
    g.expected_verdict,
    r.verdict AS actual_verdict,
    g.expected_reason,
    r.reason_code AS actual_reason
FROM golden_rule_cases g
LEFT JOIN rule_evaluation r
  ON r.population = 'TEST'
 AND r.row_id = g.case_id
WHERE g.expected_verdict IS DISTINCT FROM r.verdict
   OR g.expected_reason IS DISTINCT FROM r.reason_code
ORDER BY g.case_id;

-- Không cho phép test input bị thêm mà thiếu golden expected.
SELECT r.row_id AS unexpected_test_input
FROM rule_evaluation r
LEFT JOIN golden_rule_cases g
  ON g.case_id = r.row_id
WHERE r.population = 'TEST'
  AND g.case_id IS NULL
ORDER BY r.row_id;
~~~

Cả hai truy vấn kỳ vọng **0 dòng**. Ngoài ra production CI nên kiểm tra **số lượng và danh sách IDs bắt buộc** của casebook, tránh một người xóa test lỗi khỏi cả input và golden expectation rồi vẫn đạt “100%”.

### 5.2. Không nhầm verdict của case với pass/fail của test

~~~sql
SELECT
    verdict,
    COUNT(*) AS cases_returning_this_verdict
FROM rule_evaluation
WHERE population = 'TEST'
GROUP BY verdict
ORDER BY verdict;
~~~

Kết quả là **3 PASS, 7 FAIL, 7 UNKNOWN, 3 NOT_APPLICABLE**.

- **Case T03** trả FAIL như expected ⇒ **test T03 PASS**.
- **Case T07** trả UNKNOWN như expected ⇒ **test T07 PASS**.
- **Case T10** trả NOT_APPLICABLE như expected ⇒ **test T10 PASS**.
- Nếu tất cả 20 case trả PASS ⇒ **test suite FAIL** ở 17 case.

Không viết biểu đồ “rule test pass rate = `COUNT(verdict='PASS')/20`”. Đó là đo **phân bố đầu ra của test fixture** chứ không đo sự đúng đắn của rule engine.

### 5.3. Một số đột biến code mà golden suite phải bắt

| Mutation giả định | Code sai | Test cần phát hiện |
| --- | --- | --- |
| Lower bound | Đổi `quantity >= 1` thành `quantity >= 0` | **T04**. |
| Upper bound | Đổi `quantity <= 10` thành `quantity < 10` | **T02**. |
| Monetary equality | Cho phép chênh lệch ±1 tùy tiện | **T05, T06, T18**. |
| Missing evidence | Dùng `COALESCE(price,0)` | **T07**. |
| Applicability | Áp rule cả cho CANCELLED | **T10**. |
| Currency scope | Bỏ điều kiện VND | **T12**. |
| Unknown scope | Mặc định status/currency sai thành PASS/N/A | **T13, T14, T19, T20**. |
| Negative price/amount | Bỏ check domain | **T15, T16**. |

**Mutation score** có thể tính:

\[
\text{mutation score}=
\frac{\text{non-equivalent mutants killed by tests}}
     {\text{non-equivalent mutants evaluated}}.
\]

Nó đo **độ nhạy của bộ test trước các lỗi cài vào**, không đo tỷ lệ bản ghi thật hợp lệ. Bài chỉ mô tả các đột biến; chưa chạy một công cụ mutation testing thực tế.

## 6. Đánh giá một snapshot dữ liệu vận hành độc lập

Giả sử một nguồn tạo **20 rows quan sát** trên hai tenant **A/B**, tại snapshot `observed-source-v1`, lấy tại **2026-12-10 09:00+07**. Mỗi row có `row_id` riêng, nhưng **business key** là `(tenant_id,order_id)`.

Fixture có chủ đích:

- **11 PASS** theo R-AMOUNT-001:v1.
- **4 FAIL** (2 `AMOUNT_MISMATCH`, 2 `INVALID_DOMAIN`).
- **2 UNKNOWN** (thiếu quantity hoặc unit price).
- **3 NOT_APPLICABLE** (CANCELLED, PENDING, USD).
- **Một key `(A,O001)` xuất hiện ở hai rows**. Hai rows đều PASS amount rule nhưng vẫn cần kiểm tra uniqueness.
- Một amount mismatch ở **R08** là **đơn có giảm giá được phê duyệt** theo evidence giả định; quy tắc v1 không mô hình hóa chiết khấu ⇒ cảnh báo có thể là **false positive so với business truth**.

### 6.1. Chèn 20 rows quan sát

~~~sql
WITH observed(
    row_id,tenant_id,order_id,order_status,
    currency,quantity,unit_price,reported_amount
) AS (
    VALUES
    ('R01','A','O001','PAID','VND', 1,100000,100000),
    ('R02','A','O002','PAID','VND', 2,150000,300000),
    ('R03','A','O003','PAID','VND', 3, 80000,240000),
    ('R04','A','O004','PAID','VND',10, 10000,100000),
    ('R05','A','O005','PAID','VND', 1,200000,200000),
    ('R06','A','O006','PAID','VND', 2, 50000,100000),
    ('R07','A','O001','PAID','VND', 1,100000,100000),
    ('R08','A','O008','PAID','VND', 2, 60000,119000),
    ('R09','A','O009','PAID','VND', 0,150000,     0),
    ('R10','A','O010','PAID','VND',NULL,200000,200000),
    ('R11','A','O011','CANCELLED','VND',1,30000,99999),
    ('R12','A','O012','PENDING','VND', 1,30000,30000),
    ('R13','B','O013','PAID','VND', 1,180000,180000),
    ('R14','B','O014','PAID','VND', 4,45000,180000),
    ('R15','B','O015','PAID','VND', 2,100000,200000),
    ('R16','B','O016','PAID','VND', 3,70000,210000),
    ('R17','B','O017','PAID','VND', 1,300000,299999),
    ('R18','B','O018','PAID','VND', 2,NULL,240000),
    ('R19','B','O019','PAID','USD', 2,50,100),
    ('R20','B','O020','PAID','VND',11,10000,110000)
)
INSERT INTO rule_inputs (
    population,row_id,tenant_id,order_id,
    order_status,currency,quantity,unit_price,
    reported_amount,received_at
)
SELECT
    'OBSERVED',row_id,tenant_id,order_id,
    order_status,currency,quantity,unit_price,
    reported_amount,
    TIMESTAMPTZ '2026-12-10 08:30+07'
FROM observed;
~~~

Các dòng `R01` và `R07` có cùng `(tenant_id,order_id)=(A,O001)`, nhưng có **row_id khác nhau**. Chưa có source event/version evidence để quyết định đây là một lần retry chính xác hay hai record nghiệp vụ bị phát trùng. **Không tự xóa R07** chỉ để làm đẹp tỷ lệ.

### 6.2. Phân bố verdict trên dữ liệu quan sát

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS observed_rows,
    COUNT(DISTINCT (tenant_id,order_id))
        AS distinct_business_keys,
    COUNT(*) FILTER (WHERE verdict = 'PASS')
        AS pass_rows,
    COUNT(*) FILTER (WHERE verdict = 'FAIL')
        AS fail_rows,
    COUNT(*) FILTER (WHERE verdict = 'UNKNOWN')
        AS unknown_rows,
    COUNT(*) FILTER (WHERE verdict = 'NOT_APPLICABLE')
        AS not_applicable_rows
FROM rule_evaluation
WHERE population = 'OBSERVED'
  AND received_at <= TIMESTAMPTZ '2026-12-10 09:00+07'
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Kết quả:

| Tenant | Physical rows | Distinct business keys | PASS | FAIL | UNKNOWN | NOT_APPLICABLE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | **12** | **11** | **7** | **2** | **1** | **2** |
| **B** | **8** | **8** | **4** | **2** | **1** | **1** |
| **Tổng** | **20** | **19** | **11** | **4** | **2** | **3** |

Đây là **kết quả rule được áp vào dữ liệu thật giả định**, không phải test success rate. Hai hàng PASS của cùng business key A/O001 khiến đếm theo **physical rows** và **distinct business orders** khác nhau; luôn nêu grain.

### 6.3. Xem các loại sai phạm

~~~sql
SELECT
    row_id,tenant_id,order_id,order_status,currency,
    quantity,unit_price,reported_amount,
    verdict,reason_code,rule_version
FROM rule_evaluation
WHERE population = 'OBSERVED'
  AND verdict <> 'PASS'
ORDER BY row_id;

SELECT
    reason_code,
    COUNT(*) AS rows_with_this_reason
FROM rule_evaluation
WHERE population = 'OBSERVED'
GROUP BY reason_code
ORDER BY reason_code;
~~~

Kết quả chính:

| Reason | Dòng | Count |
| --- | --- | ---: |
| `PASS_RULE` | R01–R07, R13–R16 | **11** |
| `AMOUNT_MISMATCH` | R08, R17 | **2** |
| `INVALID_DOMAIN` | R09, R20 | **2** |
| `MISSING_EVIDENCE` | R10, R18 | **2** |
| `OUT_OF_SCOPE_STATUS` | R11, R12 | **2** |
| `OUT_OF_SCOPE_CURRENCY` | R19 | **1** |

R08 có `2×60.000=120.000` nhưng reported `119.000`. Quy tắc **v1 không xét discount**, nên nó báo AMOUNT_MISMATCH đúng theo v1. Việc doanh nghiệp xem đó là dữ liệu hợp lệ hay không **không được kết luận chỉ từ SQL**; cần evidence về discount, tax, surcharge hoặc giá có hiệu lực.

### 6.4. Tính mẫu số chính xác

Trong 20 dòng vận hành:

- **In scope** theo điều kiện PAID/VND: **17**.
- **Có thể đánh giá** PASS hoặc FAIL: **15**.
- **Thiếu evidence trong scope:** **2**.
- **Ngoài scope policy:** **3**.
- **PASS trong tập có thể đánh giá:** `11/15 ≈ 73,33%`.
- **FAIL trong tập có thể đánh giá:** `4/15 ≈ 26,67%`.
- **Coverage đánh giá trong scope:** `15/17 ≈ 88,24%`.
- **UNKNOWN trong scope:** `2/17 ≈ 11,76%`.
- **Coverage của policy trên rows vật lý:** `17/20 = 85%`.
- **Rule FAIL trong tất cả in-scope:** `4/17 ≈ 23,53%`, một mẫu số khác.

\[
\text{pass\_rate\_evaluable}
=\frac{11}{11+4}=\frac{11}{15},
\]

\[
\text{evaluation\_coverage\_in\_scope}
=\frac{11+4}{11+4+2}=\frac{15}{17}.
\]

Hai tỷ lệ cần **đi cùng nhau**. Nếu chỉ hiển thị 73,33% mà giấu hai record UNKNOWN, người dùng có thể nghĩ đã đo được 100% population áp dụng.

~~~sql
WITH m AS (
    SELECT
        COUNT(*) AS observed_rows,
        COUNT(*) FILTER (
            WHERE order_status='PAID' AND currency='VND'
        ) AS in_scope_rows,
        COUNT(*) FILTER (WHERE verdict='PASS')
            AS pass_rows,
        COUNT(*) FILTER (WHERE verdict='FAIL')
            AS fail_rows,
        COUNT(*) FILTER (WHERE verdict='UNKNOWN')
            AS unknown_rows,
        COUNT(*) FILTER (
            WHERE verdict='NOT_APPLICABLE'
        ) AS out_of_scope_rows
    FROM rule_evaluation
    WHERE population='OBSERVED'
)
SELECT
    *,
    ROUND(
        100.0 * pass_rows
        / NULLIF(pass_rows+fail_rows,0),2
    ) AS pass_rate_on_evaluable_pct,
    ROUND(
        100.0 * fail_rows
        / NULLIF(pass_rows+fail_rows,0),2
    ) AS fail_rate_on_evaluable_pct,
    ROUND(
        100.0 * (pass_rows+fail_rows)
        / NULLIF(in_scope_rows,0),2
    ) AS evaluation_coverage_pct,
    ROUND(
        100.0 * unknown_rows
        / NULLIF(in_scope_rows,0),2
    ) AS unknown_rate_in_scope_pct,
    ROUND(
        100.0 * in_scope_rows
        / NULLIF(observed_rows,0),2
    ) AS rule_scope_coverage_pct
FROM m;
~~~

**Quan trọng:** nếu một record có `UNKNOWN_SCOPE` do status/currency không rõ, không xếp nó vào tập **known out-of-scope** để tăng artificially coverage. Báo riêng `scope_unknown_count` và giữ gate HOLD cho việc chưa xác định population.

## 7. Một rule PASS không chứng minh toàn bản ghi đạt chất lượng

Quy tắc R-AMOUNT-001 kiểm tra domain và công thức tiền tại **row grain**. Nó **không kiểm tra uniqueness của `(tenant_id,order_id)`**.

### 7.1. Tìm khóa nghiệp vụ bị lặp

~~~sql
SELECT
    tenant_id,order_id,
    COUNT(*) AS physical_rows,
    STRING_AGG(row_id,', ' ORDER BY row_id)
        AS source_row_ids
FROM rule_evaluation
WHERE population='OBSERVED'
GROUP BY tenant_id,order_id
HAVING COUNT(*)>1
ORDER BY tenant_id,order_id;
~~~

Kết quả: **A/O001 có 2 physical rows R01 và R07**, là **1 duplicate business-key group, 2 affected occurrences và 1 excess occurrence**.

Cả hai dòng đều **PASS R-AMOUNT-001**. Vì thế có thể đồng thời có:

- **Amount-rule PASS** trên từng row.
- **Business-key uniqueness FAIL** trên tập rows.
- **Độ đầy đủ nguồn chưa chắc biết** nếu thiếu manifest/source IDs.
- **Tổng tiền raw bị đếm thừa** nếu cộng cả R01 và R07 như hai đơn độc lập.
- **Accuracy chưa xác minh** vì chưa đối chiếu với nguồn có thẩm quyền.

**Không tự loại R07 bằng `ROW_NUMBER()=1` trước khi có xác nhận đó là technical retry**; nếu hai dòng là nghiệp vụ khác nhau nhưng bị gán cùng ID, xóa một dòng sẽ che mất lỗi identity.

### 7.2. Cần rule ở nhiều grain

| Grain | Rule ví dụ | Điều đo được |
| --- | --- | --- |
| **Field** | Customer ID không blank | Completeness của một trường. |
| **Row** | Quantity nằm trong miền 1..10 | Validity. |
| **Row** | Amount = qty×price theo contract | Arithmetic consistency. |
| **Business key** | (tenant,order_id) unique tại snapshot | Uniqueness. |
| **Relation** | order.customer_id trỏ đúng customer có hiệu lực | Referential consistency. |
| **Dataset** | Số orders đúng source manifest | Completeness/source coverage. |
| **Temporal** | Dữ liệu sẵn sàng trước deadline | Timeliness. |
| **External truth** | Số tiền trên biên lai/hợp đồng khớp | Accuracy với authority. |

Không lấy `PASS` của một rule làm nhãn “row verified good in all six quality dimensions”. Cần **quality profile theo chiều, phạm vi, confidence và hard gate**; không chỉ một số điểm trung bình làm che lỗi quan trọng.

### 7.3. Dữ liệu trùng có thể làm sai tỷ lệ

Fixture đếm PASS theo **physical rows**: **11/15** evaluable. Nếu bỏ R07 sau khi có authority xác nhận là retry, số physical rows còn 19 và số PASS evaluable sẽ giảm từ 11 xuống **10**; tỷ lệ thành **10/14 ≈ 71,43%**. Không có nghĩa implementation rule xấu đi: **population/grain đã thay đổi**.

Vì vậy khi so sánh trước/sau remediation, phải ghi:

- Raw vs canonical grain.
- Dedup key/source version.
- Số rows bị loại và lý do có authority.
- Mẫu số trước/sau.
- As-of/source snapshot và rule version.

## 8. Đánh giá thực tế cần nguồn kiểm chứng độc lập

### 8.1. Một cảnh báo có thể đúng code nhưng sai mục tiêu nghiệp vụ

Giả sử reviewer có bằng chứng rằng R08 được áp **giảm giá hợp lệ 1.000 VND**, nên total `119.000` là chính xác theo đơn đã duyệt:

\[
2\times 60.000-1.000=119.000.
\]

Rule v1 chỉ dùng `qty×unit_price`, thiếu approved discount field; vì vậy R08 bị cảnh báo dù **business record hợp lệ**. Đây là **false alarm tương đối với mục tiêu “phát hiện đơn nghiệp vụ không hợp lệ”**, không phải bằng chứng SQL implementation của v1 sai.

Ba dòng FAIL còn lại R09, R17 và R20 trong fixture được reviewer giả định **xác nhận lỗi thật**.

### 8.2. Nhãn reviewer giả định và giới hạn sử dụng

~~~sql
CREATE TEMP TABLE adjudicated_fail_labels (
    row_id text PRIMARY KEY,
    business_truth text NOT NULL CHECK (
        business_truth IN (
            'BUSINESS_VALID','BUSINESS_INVALID'
        )
    ),
    evidence_ref text NOT NULL,
    review_version text NOT NULL
);

INSERT INTO adjudicated_fail_labels VALUES
    ('R08','BUSINESS_VALID',
     'approved-discount-1000-v1','review-001'),
    ('R09','BUSINESS_INVALID',
     'quantity-zero-confirmed','review-001'),
    ('R17','BUSINESS_INVALID',
     'source-amount-verified-mismatch','review-001'),
    ('R20','BUSINESS_INVALID',
     'quantity-domain-confirmed','review-001');
~~~

Những label này là **giả định riêng của bài**, không phải sự thật kiểm chứng về một đơn hàng thật. Trong sản xuất, phải có reviewer/nguồn độc lập, quy tắc xử lý bất đồng và audit. Không nên tự tạo nhãn bằng cùng code đang được đánh giá.

~~~sql
SELECT
    COUNT(*) AS reviewed_alerts,
    COUNT(*) FILTER (
        WHERE a.business_truth='BUSINESS_INVALID'
    ) AS confirmed_invalid_alerts,
    COUNT(*) FILTER (
        WHERE a.business_truth='BUSINESS_VALID'
    ) AS false_alarms_vs_business_truth,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE a.business_truth='BUSINESS_INVALID'
        ) / NULLIF(COUNT(*),0),2
    ) AS precision_among_reviewed_fail_alerts_pct
FROM adjudicated_fail_labels a
JOIN rule_evaluation r
  ON r.population='OBSERVED'
 AND r.row_id=a.row_id
WHERE r.verdict='FAIL';
~~~

Kết quả của **bốn cảnh báo đã được gán nhãn giả định**:

- **3 confirmed invalid**.
- **1 false alarm** so với business truth.
- **Precision trong bốn cảnh báo được review = 3/4 = 75%**.

**Không suy ra recall từ bốn nhãn FAIL**, vì chưa kiểm tra toàn bộ rows PASS, UNKNOWN và NOT_APPLICABLE để xem có business-invalid records bị bỏ lọt. Cũng không suy precision cho mọi tháng/tenant từ bốn dòng nếu sample không đại diện.

### 8.3. Ma trận phân loại cần định nghĩa positive class

Với **positive = “record thực sự không hợp lệ theo business truth”**:

| | Reviewer: business invalid | Reviewer: business valid |
| --- | --- | --- |
| **Rule báo FAIL** | True positive (TP) | False positive (FP) |
| **Rule không báo FAIL** | False negative (FN) | True negative (TN) |

Chỉ tính các chỉ số khi có nhãn đáng tin cậy và xác định cách xử lý UNKNOWN/N/A:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

**Không gán mọi UNKNOWN là TN**, cũng không tự coi mọi NOT_APPLICABLE là business-valid. Nếu người học muốn đo end-to-end recall, phải xây **mẫu kiểm toán độc lập có cả alerts lẫn non-alerts**, bao gồm nhóm ngoài phạm vi khi mục tiêu nghiệp vụ yêu cầu.

### 8.4. Kết luận đúng sau reviewer review

Bộ test của v1 **vẫn có thể 20/20 PASS** vì rule engine thực hiện đúng đặc tả v1. Tuy nhiên, review dữ liệu thực tế cung cấp bằng chứng rằng **đặc tả v1 thiếu mô hình discount hợp lệ**. Hành động đúng là:

1. Kiểm tra rule contract với finance/data owner.
2. Xác định nguồn/phiên bản của `approved_discount` và các adjustment khác.
3. Đề xuất `R-AMOUNT-001:v2` với công thức có hiệu lực phù hợp.
4. Thêm **golden cases cho discount hợp lệ, discount thiếu authority, giá/thuế/rounding biên**.
5. Chạy v1/v2 song song trên snapshot có kiểm soát.
6. Đối chiếu **verdict changes**, false alarms, unknown rate và customer impact.
7. Duyệt rollout, giữ v1 results và publish corrected evaluation nếu cần.

**Không tự sửa dữ liệu R08 thành 120.000 để cho PASS**: khi discount hợp lệ, sửa amount lên gross có thể phá độ chính xác.

## 9. Kiểm thử độ bao phủ và các phản ví dụ chưa có

### 9.1. Một test suite 20/20 vẫn có điểm mù

Bộ golden cases đủ để minh họa logic v1 nhưng không kiểm thử mọi tình huống:

- `unit_price` có decimal/minor units, overflow/precision/rounding.
- Discount, tax, phí, refund hoặc return.
- Status được bổ sung sau deploy (ví dụ `PARTIALLY_PAID`).
- Source currency không nhất quán với đơn vị lưu tiền.
- Late/upsert CDC khiến một order xuất hiện nhiều version.
- Dữ liệu thiếu customer/foreign key nhưng amount vẫn khớp.
- Duplicate event ID hoặc tenant-scoped business key.
- Bảng giá có hiệu lực theo as-of.
- Partition nguồn chưa finalized.
- Schema drift và parser trả chuỗi nơi dự kiến numeric.
- Zero price được phép ở chương trình tặng quà.
- Policy quantity 1..10 có đúng với wholesale channels không?
- Một record có nhiều rule violations và thứ tự ưu tiên che lỗi thứ hai.
- Kết quả khác nhau giữa Java `BigDecimal` và SQL `numeric` do rounding.
- Triển khai dùng timezone khác, reference snapshot khác.

**Test coverage cao không tự chứng minh các use cases nghiệp vụ đều được mô hình hóa**. Dùng production incidents, sampling và data profiling để tiếp tục hoàn thiện casebook.

### 9.2. Boundary-value và equivalence-class testing

Với quantity 1..10:

- **Inside lower bound:** 1.
- **Outside lower bound:** 0.
- **Inside upper bound:** 10.
- **Outside upper bound:** 11.
- **Missing:** NULL.
- **Malformed:** string `"two"` nếu raw schema hỗ trợ string trước parse.
- **Extreme:** integer lớn nhất hoặc âm rất lớn, theo parser/domain contract.

Với amount:

- Chính xác khớp.
- Nhỏ hơn expected **1 VND**.
- Lớn hơn expected **1 VND**.
- NULL.
- Âm.
- Zero trong miền được/không được tùy quantity/price.
- Rounding/tax/discount theo phiên bản rule.
- Unit mismatch (VND, USD, minor units).
- Overflow hoặc scale khác nhau giữa hệ thống.

### 9.3. Metamorphic tests

Khi thiếu oracle cho mọi input, có thể kiểm **quan hệ** giữa các phiên bản input:

**Quan hệ A – Nhân quantity trong miền:** Nếu một record PASS với `qty=2, unit=50.000, amount=100.000`, nhân qty lên 3 và cập nhật amount thành 150.000 ⇒ vẫn phải PASS theo v1.

**Quan hệ B – Một bước sai nhỏ:** Từ record PASS, tăng reported amount lên 1 ⇒ phải FAIL/AMOUNT_MISMATCH.

**Quan hệ C – Thay status:** Chuyển từ PAID sang CANCELLED ⇒ rule amount không áp dụng (nếu contract giữ nguyên); không gọi đó là “amount corrected”.

**Quan hệ D – Thay currency:** Chuyển sang USD ⇒ rule v1 VND không áp dụng; đây **không** là xác minh sự chuyển đổi currency đúng.

**Quan hệ E – Thêm exact retry:** Với grain physical rows, số rows tăng; verdict per row giống nhau nhưng **business-key uniqueness/aggregate** phải xem xét riêng. Không dùng quan hệ này để kết luận mọi duplicate là hợp lệ.

**Quan hệ F – Thay tenant trong namespace tương đương:** Khi policy giống nhau và không dùng reference theo tenant, amount verdict giữ nguyên. Nếu policy theo tenant/channel, test phải dùng đúng phiên bản.

Metamorphic test giúp phát hiện nhiều implementation bugs, nhưng **không thay thế golden specification hoặc ground-truth evaluation**.

## 10. Java 17: một evaluator và hai cách gọi

Ví dụ Java dưới đây dùng **Java 17, `BigDecimal`, `record`, `EnumMap`** và không phụ thuộc framework. Cùng hàm `evaluate` được gọi cho:

- **Golden cases:** kiểm tra verdict/reason so với kỳ vọng có sẵn.
- **Observed rows:** đếm verdict theo population và kiểm tra duplicate business key.

Đây là ví dụ **thuần xử lý dữ liệu**, không đọc DB hoặc tự xác thực reviewer labels.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class RuleTestingVsObservedQuality {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    enum Reason {
        PASS_RULE,
        INVALID_DOMAIN,
        AMOUNT_MISMATCH,
        MISSING_EVIDENCE,
        UNKNOWN_SCOPE,
        OUT_OF_SCOPE_STATUS,
        OUT_OF_SCOPE_CURRENCY
    }

    record Input(
        String status,
        String currency,
        Integer quantity,
        BigDecimal unitPrice,
        BigDecimal reportedAmount
    ) {}

    record Decision(Verdict verdict, Reason reason) {}

    record Golden(
        String caseId,
        Input input,
        Verdict expectedVerdict,
        Reason expectedReason
    ) {}

    record Observed(
        String rowId,
        String tenant,
        String businessOrderId,
        Input input
    ) {}

    static Input input(
        String status, String currency, Integer quantity,
        Long unitPrice, Long reportedAmount
    ) {
        return new Input(
            status, currency, quantity,
            unitPrice == null
                ? null : BigDecimal.valueOf(unitPrice),
            reportedAmount == null
                ? null : BigDecimal.valueOf(reportedAmount)
        );
    }

    static Decision evaluate(Input i) {
        if (i == null
                || i.status() == null
                || !Set.of("PAID","PENDING","CANCELLED")
                    .contains(i.status())) {
            return new Decision(
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE
            );
        }
        if (!"PAID".equals(i.status())) {
            return new Decision(
                Verdict.NOT_APPLICABLE,
                Reason.OUT_OF_SCOPE_STATUS
            );
        }
        if (i.currency() == null
                || !Set.of("VND","USD").contains(i.currency())) {
            return new Decision(
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE
            );
        }
        if (!"VND".equals(i.currency())) {
            return new Decision(
                Verdict.NOT_APPLICABLE,
                Reason.OUT_OF_SCOPE_CURRENCY
            );
        }
        if (i.quantity() == null
                || i.unitPrice() == null
                || i.reportedAmount() == null) {
            return new Decision(
                Verdict.UNKNOWN,Reason.MISSING_EVIDENCE
            );
        }
        if (i.quantity() < 1 || i.quantity() > 10
                || i.unitPrice().signum() <= 0
                || i.reportedAmount().signum() < 0) {
            return new Decision(
                Verdict.FAIL,Reason.INVALID_DOMAIN
            );
        }
        BigDecimal calculated = i.unitPrice().multiply(
            BigDecimal.valueOf(i.quantity())
        );
        if (calculated.compareTo(i.reportedAmount()) != 0) {
            return new Decision(
                Verdict.FAIL,Reason.AMOUNT_MISMATCH
            );
        }
        return new Decision(Verdict.PASS,Reason.PASS_RULE);
    }

    static List<Golden> goldenCases() {
        return List.of(
            new Golden("T01",input("PAID","VND",1,100000L,100000L),
                Verdict.PASS,Reason.PASS_RULE),
            new Golden("T02",input("PAID","VND",10,25000L,250000L),
                Verdict.PASS,Reason.PASS_RULE),
            new Golden("T03",input("PAID","VND",11,10000L,110000L),
                Verdict.FAIL,Reason.INVALID_DOMAIN),
            new Golden("T04",input("PAID","VND",0,100000L,0L),
                Verdict.FAIL,Reason.INVALID_DOMAIN),
            new Golden("T05",input("PAID","VND",2,100000L,199999L),
                Verdict.FAIL,Reason.AMOUNT_MISMATCH),
            new Golden("T06",input("PAID","VND",2,100000L,200001L),
                Verdict.FAIL,Reason.AMOUNT_MISMATCH),
            new Golden("T07",input("PAID","VND",2,null,200000L),
                Verdict.UNKNOWN,Reason.MISSING_EVIDENCE),
            new Golden("T08",input("PAID","VND",null,100000L,200000L),
                Verdict.UNKNOWN,Reason.MISSING_EVIDENCE),
            new Golden("T09",input("PAID","VND",2,100000L,null),
                Verdict.UNKNOWN,Reason.MISSING_EVIDENCE),
            new Golden("T10",input("CANCELLED","VND",2,100000L,199999L),
                Verdict.NOT_APPLICABLE,Reason.OUT_OF_SCOPE_STATUS),
            new Golden("T11",input("PENDING","VND",2,100000L,200000L),
                Verdict.NOT_APPLICABLE,Reason.OUT_OF_SCOPE_STATUS),
            new Golden("T12",input("PAID","USD",2,50L,100L),
                Verdict.NOT_APPLICABLE,Reason.OUT_OF_SCOPE_CURRENCY),
            new Golden("T13",input("PAID",null,2,100000L,200000L),
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE),
            new Golden("T14",input(null,"VND",2,100000L,200000L),
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE),
            new Golden("T15",input("PAID","VND",1,0L,0L),
                Verdict.FAIL,Reason.INVALID_DOMAIN),
            new Golden("T16",input("PAID","VND",1,100000L,-1L),
                Verdict.FAIL,Reason.INVALID_DOMAIN),
            new Golden("T17",input("PAID","VND",3,70000L,210000L),
                Verdict.PASS,Reason.PASS_RULE),
            new Golden("T18",input("PAID","VND",3,70000L,210001L),
                Verdict.FAIL,Reason.AMOUNT_MISMATCH),
            new Golden("T19",input("PAI D","VND",2,100000L,200000L),
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE),
            new Golden("T20",input("PAID","VN D",2,100000L,200000L),
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE)
        );
    }

    static List<Observed> observedRows() {
        return List.of(
            new Observed("R01","A","O001",
                input("PAID","VND",1,100000L,100000L)),
            new Observed("R02","A","O002",
                input("PAID","VND",2,150000L,300000L)),
            new Observed("R03","A","O003",
                input("PAID","VND",3,80000L,240000L)),
            new Observed("R04","A","O004",
                input("PAID","VND",10,10000L,100000L)),
            new Observed("R05","A","O005",
                input("PAID","VND",1,200000L,200000L)),
            new Observed("R06","A","O006",
                input("PAID","VND",2,50000L,100000L)),
            new Observed("R07","A","O001",
                input("PAID","VND",1,100000L,100000L)),
            new Observed("R08","A","O008",
                input("PAID","VND",2,60000L,119000L)),
            new Observed("R09","A","O009",
                input("PAID","VND",0,150000L,0L)),
            new Observed("R10","A","O010",
                input("PAID","VND",null,200000L,200000L)),
            new Observed("R11","A","O011",
                input("CANCELLED","VND",1,30000L,99999L)),
            new Observed("R12","A","O012",
                input("PENDING","VND",1,30000L,30000L)),
            new Observed("R13","B","O013",
                input("PAID","VND",1,180000L,180000L)),
            new Observed("R14","B","O014",
                input("PAID","VND",4,45000L,180000L)),
            new Observed("R15","B","O015",
                input("PAID","VND",2,100000L,200000L)),
            new Observed("R16","B","O016",
                input("PAID","VND",3,70000L,210000L)),
            new Observed("R17","B","O017",
                input("PAID","VND",1,300000L,299999L)),
            new Observed("R18","B","O018",
                input("PAID","VND",2,null,240000L)),
            new Observed("R19","B","O019",
                input("PAID","USD",2,50L,100L)),
            new Observed("R20","B","O020",
                input("PAID","VND",11,10000L,110000L))
        );
    }

    public static void main(String[] args) {
        List<Golden> cases = goldenCases();
        int matched = 0;
        List<String> brokenCases = new ArrayList<>();

        for (Golden g : cases) {
            Decision actual = evaluate(g.input());
            if (actual.verdict() == g.expectedVerdict()
                    && actual.reason() == g.expectedReason()) {
                matched++;
            } else {
                brokenCases.add(g.caseId());
            }
        }
        System.out.println("GOLDEN_CASES=" + cases.size());
        System.out.println("GOLDEN_MATCHED=" + matched);
        System.out.println("GOLDEN_MISMATCH_IDS=" + brokenCases);
        // GOLDEN_CASES=20; GOLDEN_MATCHED=20; [].

        List<Observed> sample = observedRows();
        Map<Verdict,Integer> verdictCounts =
            new EnumMap<>(Verdict.class);
        Map<String,Integer> businessKeyCounts =
            new HashMap<>();

        for (Observed row : sample) {
            Verdict verdict = evaluate(row.input()).verdict();
            verdictCounts.merge(verdict,1,Integer::sum);
            String key = row.tenant() + "|" + row.businessOrderId();
            businessKeyCounts.merge(key,1,Integer::sum);
        }

        long duplicateGroups = businessKeyCounts.values()
            .stream().filter(count -> count > 1).count();

        System.out.println("OBSERVED_ROWS=" + sample.size());
        System.out.println("OBSERVED_VERDICTS=" + verdictCounts);
        System.out.println("DISTINCT_BUSINESS_KEYS="
            + businessKeyCounts.size());
        System.out.println("DUPLICATE_BUSINESS_KEY_GROUPS="
            + duplicateGroups);
        // OBSERVED_ROWS=20
        // {PASS=11, FAIL=4, UNKNOWN=2, NOT_APPLICABLE=3}
        // DISTINCT_BUSINESS_KEYS=19
        // DUPLICATE_BUSINESS_KEY_GROUPS=1

        if (matched != cases.size()
                || verdictCounts.getOrDefault(Verdict.PASS,0) != 11
                || verdictCounts.getOrDefault(Verdict.FAIL,0) != 4
                || verdictCounts.getOrDefault(Verdict.UNKNOWN,0) != 2
                || verdictCounts.getOrDefault(
                    Verdict.NOT_APPLICABLE,0) != 3
                || businessKeyCounts.size() != 19
                || duplicateGroups != 1) {
            throw new AssertionError(
                "RULE_TEST_OR_OBSERVED_PROFILE_MISMATCH"
            );
        }
    }
}
~~~

### 10.1. Cách đọc kết quả Java

- `GOLDEN_MATCHED=20` chỉ nói **hàm evaluate khớp 20 expected decisions** được cung cấp.
- `OBSERVED_VERDICTS` là **phân bố kết luận trên 20 rows giả định**, không phải kết quả test cases.
- `DUPLICATE_BUSINESS_KEY_GROUPS=1` cho thấy một chiều chất lượng khác **không nằm trong evaluate**.
- Hàm dùng `BigDecimal.compareTo` thay cho toán tử dấu phẩy động để tránh false mismatch do độ chính xác nhị phân.
- Java không đọc manifest, DB transactions, source event versions, reviewer evidence hoặc external truth. Production phải thêm các lớp này.

### 10.2. Không dùng cùng code làm cả rule lẫn oracle

Một lỗi hay gặp trong Java tests:

~~~java
// Sai: expected được tạo từ chính hàm cần kiểm tra.
Decision expected = evaluate(input);
Decision actual = evaluate(input);
if (!expected.equals(actual)) {
    throw new AssertionError("Never reached");
}
~~~

Ví dụ trên **không kiểm thử logic**: một hàm sai tự đối chiếu với chính nó. Trong phần Java chính, `Golden` mang expected được **định nghĩa độc lập** trước khi gọi `evaluate`. Đó mới là khác biệt giữa assertion có giá trị và assertion tautology.

## 11. Kiểm thử thêm các chiều chất lượng không có trong amount rule

SERVICE_NAME **DATA_QUALITY** đánh giá sáu chiều, không chỉ đúng định dạng. Hãy xem cách phân biệt **rule testing** và **actual evaluation** ở từng chiều:

| Chiều | Golden rule test | Production data evaluation |
| --- | --- | --- |
| **Completeness** | Field required: có giá trị, NULL, blank, field có điều kiện. | Tỷ lệ thiếu theo tenant/status/partition, manifest expected vs received. |
| **Validity** | Các giá trị trong/ngoài enum, giới hạn, loại dữ liệu, timezone. | Tỷ lệ record ngoài domain, schema drift, input sai theo thời gian. |
| **Accuracy** | Dữ liệu mô phỏng với **truth/reference được biết** để test phép đối chiếu. | Lấy mẫu thực, reconcile biên lai/master data, xác định false positives/negatives. |
| **Consistency** | Case hai nguồn mâu thuẫn, thứ tự phiên bản khác, công thức chênh. | Đối soát cross-system/field, source-of-truth, version/as-of. |
| **Uniqueness** | Các cặp duplicate đúng namespace và non-duplicate cross-tenant. | Tỷ lệ duplicate business key và nhóm có conflicting payload. |
| **Timeliness** | Các case nằm trước/trên/sau deadline, event vs ingestion time. | SLA breach, p95 lag, count recovered late và cửa sổ chưa finalized. |

**Một suite 100% về amount rule không thể được gọi là suite 100% coverage sáu chiều DQ.** Và một dataset không có amount mismatch không thể gọi là dataset “chính xác 100%” nếu chưa có nguồn truth.

### 11.1. Quy tắc kiểm tra sự đúng đắn của phép biến đổi

Ví dụ một phép `JOIN` thêm tên sản phẩm vào order:

- **Rule test:** tạo product có 0,1,2 match; kiểm tra engine xử lý missing và duplicate reference đúng.
- **Actual evaluation:** đo trong dữ liệu thật có bao nhiêu order thiếu reference, bao nhiêu match nhiều và bao nhiêu rows bị nhân sau join.
- **Business evidence:** nếu một product có hai nhãn ngôn ngữ hợp lệ, join 2 rows có thể là đúng với grain `product×locale`, nhưng sai nếu downstream coi mỗi row là một order độc lập.

Tương tự, **batch test** dùng fixture raw→canonical để kiểm tra invariant; **batch evaluation** dùng manifest source và kết quả thật để đối soát số lượng/giá trị.

## 12. Không để test suite bị đánh lừa bởi dữ liệu “quá đẹp”

### 12.1. Thiết kế ma trận bao phủ có chủ đích

Một checklist tốt cho rule có các trục:

- **Phạm vi:** tenant A/B, status PAID/PENDING/CANCELLED, VND/USD, NULL/unknown.
- **Giá trị:** normal, boundary, just-outside, extreme, missing, invalid representation.
- **Nguồn:** source mới/cũ, CDC versions, retry, duplicate key.
- **Thời gian:** đúng hạn, late, clock skew, reference effective time.
- **Quan hệ:** foreign key có/không/multiple match.
- **Kết quả:** PASS, FAIL từng reason, UNKNOWN, NOT_APPLICABLE.
- **Triển khai:** SQL vs Java, local vs production DB, schema versions.
- **Vận hành:** retry idempotency, quarantine, publish gate, audit.

Không cần tạo toàn bộ tích Descartes của các trục nếu số tổ hợp quá lớn; có thể dùng **pairwise, risk-based prioritization, property-based generation**. Những tổ hợp critical vẫn cần case tường minh có golden expected.

### 12.2. Kiểm thử sai âm khó hơn kiểm thử báo lỗi

Nếu chỉ tạo những case đã biết sai và xác minh rule phát hiện, bạn đo được khả năng **không bỏ lọt một số lỗi đã biết**, nhưng chưa biết có **false alarms** trên các ngoại lệ hợp lệ không.

Do đó nên tạo:

- **Valid-but-unusual cases:** đơn có discount được phê duyệt, giá 0 hợp lệ theo chương trình tặng quà nếu contract cho phép, cross-tenant ID reuse hợp lệ.
- **Invalid-but-plausible cases:** amount tính đúng nhưng giá nguồn sai, hai source IDs cùng order, mapping currency không đúng.
- **Insufficient-evidence cases:** nguồn master tạm ngắt, chưa có manifest, parent reference chưa finalized.
- **Non-applicable cases:** status chưa chốt, product ngoài scope, rule không áp vào đúng population.

Một bộ kiểm thử chỉ có invalid cases có thể tạo implementation **báo FAIL tất cả** và vẫn trông tốt ở phần test âm tính.

### 12.3. Versioning là một phần của test contract

Khi nâng lên `R-AMOUNT-001:v2` để hỗ trợ approved discounts:

- Thêm trường nguồn và authority của discount.
- Định nghĩa hiệu lực theo ngày/tenant/channel.
- Chốt rounding và đơn vị tiền.
- Cập nhật golden cases tương ứng **được phê duyệt**.
- Giữ regression suite v1 cho các snapshot cần tái lập lịch sử.
- So verdict v1/v2 theo cùng population/as-of.
- Không diễn giải thay đổi FAIL rate do rule version như dữ liệu tự nhiên tốt lên.
- Ghi owner, approval, rule hash, deployment và rollback plan.

**Báo cáo so sánh trước/sau phải cố định cả dữ liệu lẫn rule version**, hoặc phân tách rõ ảnh hưởng do data drift và do rule drift.

## 13. CI/CD gate cho logic và production gate cho dữ liệu

Một hệ thống trưởng thành có **hai cổng khác nhau**.

### 13.1. Rule release gate (CI)

**Đầu vào:** source code, rule spec, versioned test cases, expected verdicts, schema/reference fixtures.

**Điều kiện PASS ví dụ:**

1. Rule spec có owner, grain, scope, status semantics.
2. Tất cả critical golden cases matched.
3. Không mất expected case IDs và không có expected sinh tự động từ output.
4. Test NULL, boundaries, N/A và invalid enums đạt.
5. SQL/Java parity tests nhất quán.
6. Property/metamorphic checks và mutation threshold đạt theo policy.
7. Integration tests trên engine/sink schema version đạt.
8. Đánh giá impact old→new rule đã được review.
9. Canary/shadow metrics không vượt giới hạn đã thỏa thuận.
10. Release version và rollback artifact được lưu.

### 13.2. Data publication gate (runtime)

**Đầu vào:** source snapshot/manifest, event IDs/keys, results, rule version, customer/reference evidence, actual quality metrics.

**Điều kiện PASS ví dụ:**

1. Source đã finalized/đạt completeness theo manifest.
2. Không có duplicate key critical hoặc data-loss chưa giải thích.
3. Các rule bắt buộc đã chạy trên scope cần thiết.
4. UNKNOWN critical nằm trong tolerance/đã xử lý.
5. FAIL critical không tồn tại trong tập published.
6. Accepted/quarantine/hold bảo toàn key và value theo grain.
7. Timeliness/SLA được đo, không bị xóa do recover muộn.
8. Source/reference/rule versions đồng bộ as-of.
9. Partial publish nếu có phải có **approval + metadata thiếu**.
10. Downstream nhận đúng snapshot/revision có audit.

Một batch có thể **CI rule gate PASS** và **data publication gate BLOCK** vì dữ liệu thật có nhiều lỗi. Ngược lại, publication có thể có vẻ PASS trên một snapshot sạch nhưng **CI gate FAIL** vì rule mới làm sai case quantity=0; **không được phát hành rule lỗi** chỉ vì sample vận hành chưa chứa value 0.

### 13.3. Bảng quyết định

| Rule test gate | Data gate | Ý nghĩa | Hành động |
| --- | --- | --- | --- |
| PASS | PASS | Rule đã kiểm thử và dataset đạt theo policy. | Publish có version/audit. |
| PASS | HOLD/BLOCK | Logic có bằng chứng phù hợp nhưng dữ liệu thật có lỗi hoặc thiếu nguồn. | Quarantine/fix source, kiểm tra business rule. |
| FAIL | PASS hiện tại | Dữ liệu hiện có chưa kích hoạt code path sai. | **Không** bỏ qua CI fail; chặn rule rollout. |
| FAIL | FAIL | Có cả nguy cơ logic và data. | Phân tích độc lập, không dùng số liệu rule mới để kết luận quality. |
| UNKNOWN (thiếu test) | PASS quan sát | Chưa chứng minh rule correctness. | Bổ sung test/QA, không tự tuyên bố an toàn. |

Nếu rule đã deployment mà mới phát hiện test FAIL, cần **re-evaluation** kết quả data hiện hành; không tin các label cũ là đủ để khẳng định mọi record PASS/FAIL.

## 14. Giám sát production: phát hiện drift và sai đặc tả

Các metric nên gắn **dataset, source, tenant, business_date, as_of, rule_id/version, source_snapshot, grain và denominator**.

| Metric | Ý nghĩa |
| --- | --- |
| `golden_test_case_count/matched` | Độ bao phủ và mức khớp oracle của rule build. |
| `golden_failure_by_reason` | Những hành vi implementation không còn đáp ứng contract. |
| `mutation_score` | Độ nhạy test suite trước đột biến không tương đương. |
| `observed_row_count` | Số rows vật lý nguồn trong phạm vi. |
| `observed_distinct_business_keys` | Số business keys unique. |
| `rule_in_scope_count` | Số rows thuộc scope đã xác định. |
| `rule_pass/fail/unknown/not_applicable` | Verdict counts, không gộp thành một boolean. |
| `evaluation_coverage` | PASS+FAIL / in-scope khi scope được biết. |
| `reason_code_share` | Phân bố nguyên nhân FAIL/UNKNOWN. |
| `duplicate_business_key_groups` | Số nhóm key trùng; độc lập amount rule. |
| `source_manifest_expected_vs_received` | Completeness nguồn theo partition. |
| `reviewed_alert_precision` | TP / (TP+FP) với sample đã gán nhãn. |
| `nonalert_audit_failure_rate` | Lỗi trong mẫu kiểm toán các record không cảnh báo. |
| `review_disagreement_rate` | Chất lượng của quá trình gán nhãn. |
| `rule_version_disagreement_rate` | Tỷ lệ khác verdict giữa v1 và v2 trên cùng snapshot. |
| `unknown_evidence_age` | Tuổi record chưa đủ bằng chứng. |
| `quarantine_backlog_age` | Thời gian chờ xử lý record lỗi. |
| `late_recovered_count` | Số record được bổ sung sau SLA. |
| `source_schema_drift` | Những status/currency/mapping bất ngờ. |
| `rule_execution_failure` | Rule không chạy/timeout, không thể coi là PASS. |
| `publish_gate` | PASS, PARTIAL, HOLD hoặc BLOCK. |

### 14.1. Chú ý sample bias và quality drift

Nếu ngày hôm nay có nhiều đơn wholesale, còn rule thiết kế cho retail quantity 1..10, `INVALID_DOMAIN` tăng chưa chắc do chất lượng hệ thống suy giảm. Có thể **composition shift** hoặc **policy scope sai**. Để chẩn đoán:

- Phân nhóm theo tenant, source, channel, currency, product type.
- So tỷ lệ trên **cùng eligible population**.
- Giữ rule version và as-of cố định khi đánh giá thay đổi dữ liệu.
- Theo dõi sample size, kỳ tương đương và seasonality.
- Đọc các **sample findings** có evidence, không chỉ biểu đồ.
- Kiểm tra schema mới và tỷ lệ UNKNOWN_SCOPE.
- Kiểm tra reviewer false alarm rate, không chỉ FAIL rate.

Một threshold `FAIL>5%` có thể không phù hợp mọi nguồn; dữ liệu thanh toán critical có thể cần chặn với **một lỗi xác minh**, còn cảnh báo drift thống kê cần minimum sample và baseline.

### 14.2. Thông điệp giám sát mẫu

~~~text
DATA_QUALITY / RULE_TESTING_VS_DATA_EVALUATION
dataset=orders_demo
rule_id=R-AMOUNT-001
rule_version=v1
golden_spec_version=R-AMOUNT-001:v1
rule_test_cases=20
rule_test_cases_matched=20
rule_test_gate=PASS
observed_snapshot=observed-source-v1
observed_as_of=2026-12-10T09:00:00+07:00
observed_grain=physical_source_row
observed_rows=20
distinct_business_keys=19
duplicate_business_key_groups=1
known_in_scope_rows=17
evaluated_rows=15
pass_rows=11
fail_rows=4
unknown_rows=2
not_applicable_rows=3
pass_rate_evaluable=73.33%
evaluation_coverage_in_scope=88.24%
reviewed_fail_alerts=4
confirmed_invalid_alerts=3
false_alarms_vs_business_truth=1
alert_precision_reviewed=75.00%
rule_release_gate=PASS
data_publish_gate=HOLD
data_publish_reason=DUPLICATE_KEY_AND_INVALID_OR_UNKNOWN_ROWS
~~~

Các con số là **fixture giả định**. `rule_release_gate=PASS` không chuyển `data_publish_gate` thành PASS; cũng không thể từ bốn reviewer labels suy recall của quy tắc.

## 15. Sự cố thực tế: tìm lỗi ở code, contract hay dữ liệu?

### 15.1. Tình huống A: golden T04 bắt đầu trả PASS

**Triệu chứng:** sau deploy, quantity=0 được PASS trong test. Đây là vấn đề **rule implementation/regression**.

**Hướng xử lý:**

1. Dừng rollout của rule version lỗi.
2. Xác định commit/rule hash và môi trường SQL/Java.
3. Kiểm tra điều kiện biên quantity ≥ 1 đã bị sửa thành ≥ 0 hay chưa.
4. Chạy lại golden suite và các mutation/property tests.
5. Xác định production snapshots đã được rule lỗi chấm.
6. Re-evaluate những snapshots bị ảnh hưởng theo version chính xác.
7. Gửi corrected results có audit cho downstream.
8. Đưa incident vào permanent regression cases.

Không xử lý bằng cách sửa mọi record quantity=0 thành 1 trong nguồn để che lỗi implementation.

### 15.2. Tình huống B: test 20/20 PASS nhưng FAIL rate production tăng

**Triệu chứng:** nhiều wholesale orders quantity>10 bị FAIL.

Có thể là:

- Producer tạo quantity sai.
- Rule v1 chỉ hợp lệ cho retail nhưng chưa filter channel.
- Source mới ghi quantity theo pack size thay vì unit.
- Mapping đổi đơn vị.
- Dữ liệu bất thường thật do lỗi pipeline.

**Hướng xử lý:**

1. So sánh population theo channel/source/tenant, cùng rule version.
2. Xem raw samples và nguồn có thẩm quyền.
3. Kiểm tra ngày policy hiệu lực, unit-of-measure.
4. Review việc tăng scope và cần rule riêng cho wholesale.
5. Không tăng hard limit âm thầm chỉ để giảm FAIL rate.
6. Bổ sung golden cases theo domain mới trước rollout.
7. Re-evaluate dữ liệu sau thay đổi với snapshot/correction version.

### 15.3. Tình huống C: quality 100% vì không có dữ liệu

Nếu bảng production rỗng, phép tính `COUNT(PASS)/NULLIF(COUNT(*),0)` trả NULL, **không phải 100%**. Nếu job không chạy rule vì timeout, không được mặc định mọi record PASS.

Cần tách:

- `NO_DATA` khi source expected=0 và có bằng chứng.
- `SOURCE_MISSING` nếu expected>0 nhưng received=0.
- `RULE_NOT_EXECUTED` nếu dữ liệu có nhưng evaluator không chạy.
- `UNKNOWN_EVIDENCE` nếu reference/manifest chưa có.
- `PASS` chỉ khi một rule đã thực thi đủ evidence trên population thích hợp.

### 15.4. Tình huống D: reviewer kết luận rule báo nhầm

Với R08 giảm giá hợp lệ:

- Không tự đổi verdict của v1 thành PASS mà không ghi policy mismatch.
- Giữ `R-AMOUNT-001:v1` outcome và reviewer evidence.
- Đề xuất v2 tính adjustment có thẩm quyền.
- Đưa R08 vào **regression case v2** với expected PASS khi discount được cung cấp/verified.
- Kiểm tra các trường hợp missing discount/negative discount/discount out of range.
- Canary v2 trên cùng snapshot; đo chuyển verdict và ảnh hưởng khác.
- Có approval và rollback path.
- Không công bố “dữ liệu ngày trước từng PASS v1” khi thực tế v1 đã FAIL.

## 16. Một quy trình thực hành khép kín

~~~mermaid
flowchart TD
    A["Business intent + owner + data contract"] --> B["Versioned rule specification"]
    B --> C["Independent golden oracle + boundary/negative cases"]
    C --> D["Run SQL/Java rule implementation"]
    D --> E{"Golden cases match?"}
    E -->|No| F["BLOCK rule release + debug"]
    E -->|Yes| G["Rule CI gate PASS"]
    G --> H["Evaluate actual source snapshot"]
    H --> I["Classify PASS/FAIL/UNKNOWN/N/A"]
    I --> J["Other DQ dimensions + source manifest"]
    J --> K["Sample adjudication vs authority"]
    K --> L{"Data publication gate"}
    L -->|PASS| M["Versioned publish + monitoring"]
    L -->|HOLD/BLOCK| N["Quarantine, investigate, repair or revise policy"]
    N --> O["Add regression cases + controlled rerun"]
    O --> B
~~~

Quy trình có **hai gate** và một vòng phản hồi. Các lỗi thật giúp phát triển bộ test; các lỗi rule được phát hiện trước rollout giúp tránh đánh giá sai cả dữ liệu production. Nhưng **báo cáo rule tests và dữ liệu thực tế vẫn phải lưu riêng**.

### 16.1. Bằng chứng tối thiểu cho mỗi gate

**Rule test gate:**

- Source code/version và đặc tả được phê duyệt.
- Danh sách golden case IDs, expected verdicts/reasons.
- Build ID, engine version, execution timestamp.
- Số test matched/failed, critical case failures.
- Regression/mutation/integration evidence.
- Approval và release artifact/rollback.

**Production data gate:**

- Source dataset/snapshot/as-of/tenant/channel/currency.
- Grain và source manifest/coverage.
- Applied rule ID/version và reference snapshot.
- PASS/FAIL/UNKNOWN/N/A counts và denominators.
- Unique business key/checksum, stage conservation.
- Critical findings, reviewer evidence (nếu đã có).
- Publish/quarantine/hold decision và SLA.
- Correction history cùng owner.

## 17. Bài tập thực hành

Dùng các bảng `rule_inputs`, `golden_rule_cases`, `adjudicated_fail_labels` và view `rule_evaluation`. Không dùng dữ liệu TEST để ước lượng tỷ lệ lỗi production:

1. **Khái niệm:** mô tả khác biệt giữa kiểm thử quy tắc và đánh giá dữ liệu thực tế bằng một câu hỏi cho mỗi hoạt động.
2. **Test verdict:** vì sao T03 trả FAIL lại có thể là một test case PASS?
3. **Test coverage:** tính số golden cases theo expected PASS/FAIL/UNKNOWN/N/A.
4. **Golden oracle:** nêu hai nguy cơ khi expected được sinh bằng chính `CASE` của implementation.
5. **Boundary:** vì sao cần đồng thời T02 quantity=10 và T03 quantity=11?
6. **Negative amounts:** T05/T06 kiểm tra điều kiện chênh lệch ±1 nào?
7. **NULL semantics:** vì sao T07 không được PASS nhờ `COALESCE(unit_price,0)`?
8. **Scope:** khác nhau giữa T10 CANCELLED và T14 status NULL như thế nào?
9. **Unknown enum:** vì sao T19 status `PAI D` không nên tự coi là out-of-scope?
10. **Mutation:** giả sử code đổi `quantity>0` thành `quantity>=0`; case nào bắt lỗi?
11. **SQL test gate:** chạy truy vấn đối chiếu expected–actual; phải có bao nhiêu mismatches?
12. **Java test gate:** chạy `RuleTestingVsObservedQuality`, kiểm tra 20/20 golden matched.
13. **Production profile:** tính verdict counts của 20 rows OBSERVED.
14. **Tenant split:** xác nhận A có 7 PASS/2 FAIL/1 UNKNOWN/2 N/A, B có 4/2/1/1.
15. **Population grain:** vì sao A có 12 physical rows nhưng chỉ 11 business keys?
16. **Duplicate:** R01/R07 có amount PASS nhưng vi phạm uniqueness nào?
17. **Dedupe authority:** có nên tự xóa R07 khi chưa biết source event IDs/version không?
18. **Denominator:** tính PASS/(PASS+FAIL) và (PASS+FAIL)/in-scope.
19. **UNKNOWN:** vì sao 2 UNKNOWN không được đưa vào PASS?
20. **N/A:** vì sao 3 NOT_APPLICABLE không đại diện cho 3 records chất lượng cao?
21. **Status/currency:** nếu source xuất hiện status `PARTIALLY_PAID`, cần xử lý scope/rule contract thế nào?
22. **Domain:** R09 quantity=0 dù amount=0, tại sao rule vẫn FAIL?
23. **Amount:** R17 lệch 1 VND, so với quy tắc nào?
24. **Business truth:** R08 có approved discount 1.000; tại sao v1 báo FAIL và cần v2?
25. **Reviewer labels:** tính precision trong bốn cảnh báo đã review.
26. **Recall:** vì sao chưa thể tính recall từ bảng nhãn chỉ có bốn FAIL?
27. **False negatives:** thiết kế kế hoạch lấy mẫu ngẫu nhiên các row PASS để tìm lỗi bị bỏ lọt.
28. **Metric design:** phân biệt FAIL rate trên 15 evaluable với FAIL rate trên 17 in-scope.
29. **Six dimensions:** tại sao amount rule không chứng minh accuracy, uniqueness hoặc completeness?
30. **Contract test:** nếu Java và PostgreSQL khác rounding, bạn sẽ tạo test nào?
31. **Property test:** mô tả một phép biến đổi từ record PASS sang record PASS khác mà vẫn trong domain.
32. **Metamorphic failure:** nếu đổi currency từ VND sang USD, rule v1 có phải PASS không?
33. **CI gate:** khi golden test T04 FAIL nhưng production sample không có quantity=0, có được rollout không?
34. **Runtime gate:** khi CI PASS mà production có 4 FAIL và 2 UNKNOWN critical, phải công bố toàn phần không?
35. **Time/version:** thay rule v1 sang v2 giữa ngày, làm sao so chất lượng hai khoảng mà không nhầm rule drift với data drift?
36. **Monitoring:** đề xuất dashboard gồm rule test metrics, production verdicts, manifest coverage, business reviews và quarantine SLA.
37. **Incident:** nếu nguồn giảm giá hợp lệ bị đánh FAIL hàng loạt, xác định fix ở rule hay ở dữ liệu bằng evidence nào?
38. **No data:** khi source expected>0 nhưng received=0, kết quả pass rate nên được biểu diễn ra sao?
39. **Multi-currency:** có được SUM giá trị VND và USD trực tiếp để làm amount reconciliation không?
40. **Thiết kế cuối:** lập một báo cáo hai cột trình bày **rule implementation confidence** và **actual data quality** mà không kết luận sai rằng 100% golden test match đồng nghĩa 100% data clean.

### Đáp án kiểm tra nhanh

- **Rule tests:** 20 cases, **20 matched / 0 mismatched**, đúng oracle. Expected verdict distribution là **3 PASS, 7 FAIL, 7 UNKNOWN, 3 NOT_APPLICABLE**.
- **Observed rows:** 20 records vật lý, **19 business keys**, một duplicate group A/O001 với hai occurrences R01/R07.
- **Observed verdicts:** **11 PASS, 4 FAIL, 2 UNKNOWN, 3 NOT_APPLICABLE**.
- **Tenant A:** 12 physical, 11 keys, **7/2/1/2** theo PASS/FAIL/UNKNOWN/N/A.
- **Tenant B:** 8 physical, 8 keys, **4/2/1/1**.
- **In-scope PAID/VND:** 17; **evaluable=15**; `PASS/evaluable=11/15≈73,33%`; `FAIL/evaluable=4/15≈26,67%`; `coverage=15/17≈88,24%`.
- **Actual FAIL reasons:** R08/R17 **AMOUNT_MISMATCH**, R09/R20 **INVALID_DOMAIN**; R10/R18 **MISSING_EVIDENCE** và không tự PASS.
- **Synthetic business review:** ba cảnh báo confirmed invalid, một legitimate discount (R08) ⇒ **3/4 = 75% precision among four reviewed alerts**; **chưa biết recall**.
- **Golden vs production:** T03 trả FAIL là **test PASS**. R09 trả FAIL là **data-rule FAIL**. Hai khái niệm khác nhau.
- **Đúng code ≠ đúng đặc tả nghiệp vụ:** v1 không hỗ trợ approved discounts; phải review và version v2, không tự sửa nguồn để làm đẹp metric.
- **Gate:** CI PASS có thể đi cùng data publication HOLD; CI FAIL phải chặn rule release dù snapshot hiện tại trông sạch.
- **Evidence:** cố định source snapshot, rule version, as-of, grain, reviewer authority, denominator và correction version trước khi kết luận.

## Ghi nhớ

**Kiểm thử quy tắc hỏi “công cụ có quyết định đúng theo đặc tả không?”, còn đánh giá dữ liệu thực tế hỏi “dữ liệu của chúng ta đang tốt đến đâu, với bằng chứng và giới hạn gì?”.** Hãy lưu **golden expected verdict** độc lập với implementation, kiểm cả PASS/FAIL/UNKNOWN/NOT_APPLICABLE và các biên; đánh giá dữ liệu thật theo **snapshot, grain, population, denominators và sáu chiều chất lượng**. Một rule đạt 100% test cases vẫn có thể báo nhầm khi đặc tả thiếu discount, và một dataset không có FAIL vẫn có thể thiếu nguồn hoặc trùng ID. Kết hợp **review nghiệp vụ, CI gate, production quality gate, giám sát và correction có version** mới giúp DATA_QUALITY đáng tin cậy trong pipeline SQL/Java.
