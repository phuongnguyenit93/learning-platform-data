# Kiểm thử biên, giá trị thiếu và tổ hợp điều kiện nghiệp vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển một phát biểu nghiệp vụ thành **quy tắc có thể kiểm thử**: population, grain, điều kiện kích hoạt, miền giá trị, mức độ nghiêm trọng, cách tính và bằng chứng.
2. Xây dựng trường hợp **ngay tại biên**, **ngay dưới/trên biên**, biên ghép và off-by-one cho số lượng, giá tiền, thời gian, độ dài, tổng tiền và cửa sổ thời gian.
3. Phân biệt **field vắng mặt**, **explicit JSON null**, **SQL NULL**, giá trị rỗng, số 0, chuỗi có khoảng trắng, kiểu JSON khác và trạng thái **không xác định**.
4. Thiết kế **decision table** cho tổ hợp `status × tier × coupon`, tránh chỉ kiểm tra từng trường độc lập và bỏ sót ràng buộc chéo.
5. Phân biệt `PASS`, `FAIL`, `UNKNOWN / NOT_EVALUABLE`, `ERROR_EVALUATING` và `NOT_APPLICABLE`; không tự coi `UNKNOWN` là đạt.
6. Tạo tập **32 orders giả lập** gồm **6 PASS, 26 FAIL**, kiểm tra có đối chiếu riêng đối với PAID, PENDING và CANCELLED.
7. Kiểm thử với **PostgreSQL JSONB**, kiểm soát kiểu trước khi cast, ghi mọi lỗi gắn JSONPath, và tính kết quả ở đúng grain đơn hàng.
8. Viết validator tương ứng bằng **Java 17 + Jackson/BigDecimal**, bảo vệ kiểu số, range, null và điều kiện đa trường.
9. Kết hợp **boundary-value analysis, equivalence partitioning, decision tables, MC/DC, pairwise, property-based, metamorphic, mutation, regression và fault-injection testing** một cách có chủ đích.
10. Đo chất lượng của chính bộ kiểm thử (coverage, mutation score, false acceptance/false rejection), giám sát pipeline và liên hệ đủ sáu chiều **DATA_QUALITY**: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.

## 1. Vì sao chất lượng dữ liệu phải được kiểm thử bằng các trường hợp khó?

Trong chương **Kiểm thử chất lượng** của module **DATA_QUALITY**, kiểm tra kiểu đơn giản như `qty IS NOT NULL` hay `amount > 0` chưa đủ để bảo vệ một sản phẩm dữ liệu. Một đơn hàng có thể có mọi trường, mọi giá trị parse được nhưng **không hợp lệ về tổ hợp nghiệp vụ**.

Ví dụ:

~~~json
{
  "order_id": "O002",
  "status": "PAID",
  "tier": "STANDARD",
  "qty": 5,
  "unit_price_vnd": 100,
  "coupon_code": "SAVE50",
  "discount_vnd": 50,
  "paid_delay_minutes": 60,
  "declared_total_vnd": 450
}
~~~

Đơn trên đạt hợp đồng minh họa, vì có mã ưu đãi đúng nhóm, giá trị đơn gốc đạt ngưỡng, giảm đúng 50 VND, thanh toán đúng ở biên **60 phút**, và tổng khai báo khớp.

Nhưng chỉ thay một trong các thành phần sau sẽ đổi kết luận:

- `qty = 0`: sai miền số lượng.
- `qty = "5"`: sai **kiểu JSON**, dù chuỗi có thể chuyển thành số.
- `paid_delay_minutes = 61`: vượt thời hạn.
- `tier = "VIP"` nhưng vẫn dùng `SAVE50`: sai tổ hợp.
- `qty = 4`: giá trị gốc 400 VND, không đủ điều kiện dùng `SAVE50`.
- `discount_vnd = 49`: sai giá trị ưu đãi bắt buộc.
- `declared_total_vnd = 451`: sai tổng sau giảm, dù mọi trường riêng lẻ đúng kiểu.
- Không có `paid_delay_minutes`: thiếu thông tin bắt buộc đối với trạng thái PAID.
- `paid_delay_minutes = null`: **có key nhưng JSON null**, khác với thiếu key.

Bài học không cố gắng chọn một công thức tổng quát áp dụng mọi ngành. Nó chỉ rõ **hợp đồng phiên bản v1**, sau đó xây bộ kiểm thử có expected outputs để người học biết chính xác điều gì được kiểm soát và vì sao.

### 1.1. Liên hệ sáu chiều chất lượng

| Chiều DATA_QUALITY | Lỗi dễ lọt nếu chỉ kiểm tra định dạng | Bằng chứng/kiểm thử |
|---|---|---|
| **Completeness** | Thiếu `qty`, trường payment bắt buộc hoặc source record không được giao | Missing-key tests, expected source manifest |
| **Validity** | `qty=0/11`, `price=99/10001`, JSON string thay number | Biên, kiểu, miền, null và enum tests |
| **Accuracy** | `declared_total_vnd` không khớp tính toán hay independent ledger | Reconciliation/oracle, reference snapshot |
| **Consistency** | PAID thiếu delay, PENDING có delay, VIP dùng coupon STANDARD | Decision table, cross-field invariants |
| **Uniqueness** | Retry cùng event được áp hai lần; hai đơn trùng business key | Identity/duplicate/replay tests riêng |
| **Timeliness** | Thanh toán sau 60 phút; quarantine không được giải quyết đúng SLA | Biên thời gian, lag và age SLO |

**Tính hợp lệ** của một đơn không chứng minh đã có **đủ toàn bộ đơn** của nguồn; **internal total reconciliation** cũng không thay thế chứng cứ accuracy độc lập.

## 2. Từ yêu cầu nghiệp vụ đến hợp đồng có thể kiểm thử

Một câu “đơn hàng phải hợp lệ” thiếu nhiều thông tin để viết test. Tối thiểu phải xác định:

| Thành phần | Hỏi điều gì? | Hợp đồng bài học |
|---|---|---|
| **Data product** | Chấm trên tập dữ liệu nào? | Stream/batch nguồn `orders-demo-v1` |
| **Grain** | Một bản ghi là gì? | Một source order event |
| **Identity** | Khóa nào và trùng có nghĩa gì? | `source_event_id` ở metadata, `order_id` trong payload |
| **Rule version** | Quy tắc nào có hiệu lực? | `dq-order-rules-v1` |
| **Evaluation cutoff** | Đánh giá tại thời điểm nào? | 2026-12-09T12:00:00Z, minh họa |
| **Population** | Root nào phải đi qua gate? | Tất cả raw deliveries quan sát được |
| **Required** | Thiếu hay null được phép? | Theo bảng hợp đồng v1 ở mục 4 |
| **Condition** | Khi nào rule áp dụng? | Theo `status/tier/coupon_code` |
| **Numeric semantics** | Nguyên hay thập phân? | JSON number **nguyên về giá trị**, không ép string |
| **Boundary** | Biên gồm hay loại? | `qty∈[1,10]`, `delay∈[0,60]` |
| **Reference** | Kết quả mong đợi đến từ đâu? | Rule oracle + ledger độc lập khi cần |
| **Decision** | Fail xử lý thế nào? | HOLD, quarantine, correction path |
| **Coverage target** | Đã thử trường hợp nào? | Equivalence classes, boundaries, combinations |
| **Publication gate** | Có thể công bố khi nào? | PASS critical rules + các evidence gates |

**Một quy tắc thực thi được cần cả data population, meaning, boundary và disposition**, không chỉ biểu thức SQL.

### 2.1. Expected result phải độc lập với implementation

Không được tạo golden labels bằng cách chạy chính validator đang được kiểm rồi lưu nhãn như “đúng”. Một bộ gold cần:

1. Hợp đồng được chủ nghiệp vụ chấp nhận.
2. Case description nêu rõ điều kiện thay đổi.
3. Expected decision và expected reason/path do người thiết kế test xác định trước.
4. Với số học, tính độc lập bằng công thức hoặc nguồn tham chiếu.
5. Khi code khác gold, điều tra **cả khả năng code lỗi lẫn gold sai**, không tùy tiện chỉnh expected để test xanh.

### 2.2. Khác nhau giữa rule-level và record-level

Một record có thể vi phạm nhiều rule. Vì vậy:

- **Rule result:** `PASS / FAIL / UNKNOWN / ERROR / NOT_APPLICABLE`.
- **Record disposition:** `ACCEPT / HOLD / ERROR_RETRY / QUARANTINE`.
- **Publication state:** `PROVISIONAL / APPROVED / BLOCKED / PUBLISHED`.

Một ví dụ đơn có `qty=null` và `coupon_code` sai không nhất thiết chỉ mang một nhãn. Trong bộ fixture v1, đa số case âm chỉ thay một điều kiện để dễ chỉ ra **primary reason**, nhưng production nên lưu **all applicable failures** và thông tin evaluator.

## 3. Phương pháp kiểm thử biên (Boundary Value Analysis)

### 3.1. Kiểm thử tại, dưới và trên biên

Với miền số nguyên khép kín:

\[
qty \in [1,10]
\]

bộ giá trị tiêu biểu là:

\[
\{0,1,2,9,10,11\}.
\]

- `0`: ngay dưới min → FAIL.
- `1`: đúng min → PASS về miền qty.
- `2`: ngay trên min → PASS về miền qty.
- `9`: ngay dưới max → PASS về miền qty.
- `10`: đúng max → PASS về miền qty.
- `11`: ngay trên max → FAIL.

Đối với `unit_price_vnd∈[100,10000]`, điểm biên là `99,100,101,9999,10000,10001`.

Đối với `paid_delay_minutes∈[0,60]`, kiểm `-1,0,1,59,60,61`, và luôn kiểm trạng thái PAID có/không có delay.

### 3.2. Biên không chỉ là số

| Kiểu biên | Trường hợp |
|---|---|
| **Chuỗi** | Key vắng, `""`, whitespace, case sai, ký tự Unicode tương tự |
| **Enum** | Giá trị hợp lệ đầu/cuối, mã mới, chữ thường, null, number |
| **Mảng** | Missing, null, length0, length1, lengthN, vượt max |
| **Timestamp** | Đúng end, 1 ms trước/sau, DST gap/fold, lệch timezone |
| **Decimal** | 1, 1.0, 1.5, -0.0, số lớn, exponent, string |
| **Join/reference** | Không có key, nhiều key, reference stale, reference timeout |
| **Workflow** | Chưa trả, đã trả, hủy, paid status bị đảo, correction tới sau |

### 3.3. Biên ghép có thể khó hơn biên riêng

Biên của discount không chỉ là discount number. Ví dụ `SAVE50` kích hoạt khi:

\[
gross = qty\times unitPrice \ge 500.
\]

Kiểm:

- `gross=400` → không đủ (trong sample dùng qty4×100).
- `gross=500` → đủ **ngay ngưỡng**.
- `gross=600` → đủ.
- `tier=STANDARD` và `status=PAID` còn phải cùng đúng.

Một test chỉ đặt `gross=500` nhưng `status=PENDING` không chứng minh ngưỡng coupon vì rule ưu tiên có thể chặn theo status trước.

### 3.4. Kiểm thử dấu bằng và off-by-one

Một mutation lỗi phổ biến:

~~~sql
-- Sai: loại thanh toán hợp lệ tại đúng phút 60.
paid_delay_minutes < 60
~~~

Hợp đồng của bài dùng:

~~~sql
paid_delay_minutes >= 0
AND paid_delay_minutes <= 60
~~~

Golden case tại `60` phải PASS; tại `61` phải FAIL. Với time window nửa mở, ngược lại dùng `event_at >= start AND event_at < end` để không đếm ở biên hai lần. **Không áp một loại dấu bằng cho mọi quy tắc**: phải lấy từ nghĩa nghiệp vụ.

## 4. Hợp đồng đơn hàng v1: required, optional, miền và trạng thái

Để độc lập với hệ thống bên ngoài, toàn bộ thông tin dưới đây là **data test fixture do bài học quy định**, không phải cấu trúc thực của một doanh nghiệp.

### 4.1. JSON root

~~~json
{
  "order_id": "O003",
  "status": "PAID",
  "tier": "VIP",
  "qty": 10,
  "unit_price_vnd": 100,
  "coupon_code": "VIP10",
  "discount_vnd": 100,
  "paid_delay_minutes": 15,
  "declared_total_vnd": 900
}
~~~

| Field | Required? | JSON type | Miền / giải thích |
|---|---|---|---|
| `order_id` | Có | string | `^O[0-9]{3}$` |
| `status` | Có | string | Chính xác `PAID`, `PENDING`, `CANCELLED` |
| `tier` | Có | string | Chính xác `STANDARD`, `VIP` |
| `qty` | Có | number nguyên về giá trị | 1 đến **10**, gồm biên |
| `unit_price_vnd` | Có | number nguyên về giá trị | **100** đến **10.000**, gồm biên |
| `discount_vnd` | Có | number nguyên về giá trị | **0** đến **100.000**, gồm biên; còn ≤ gross |
| `declared_total_vnd` | Có | number nguyên về giá trị | **0** đến **100.000**, gồm biên |
| `coupon_code` | Không | string nếu có | `SAVE50` hoặc `VIP10`, không nhận null |
| `paid_delay_minutes` | Theo status | number nguyên về giá trị nếu có | PAID bắt buộc `0..60`; PENDING/CANCELLED phải **không có key** |
| Field khác | Không | — | Strict v1: lỗi `UNEXPECTED_FIELD` |

Phân biệt **optional** với nullable: `coupon_code` vắng mặt hợp lệ; `coupon_code:null` không hợp lệ. `paid_delay_minutes` bắt buộc khi PAID và **cấm xuất hiện** với PENDING/CANCELLED, kể cả giá trị null.

### 4.2. Biểu thức tổng trước và sau ưu đãi

\[
gross=qty\times unit\_price\_vnd.
\]

Giảm giá theo hợp đồng:

- Không có coupon: `discount_vnd=0`.
- Với `SAVE50`, chiết khấu đúng **50 VND** nếu đủ điều kiện.
- Với `VIP10`, chiết khấu đúng **10% gross**, làm tròn **xuống theo VND nguyên** bằng `FLOOR(gross/10)`. Vì `unit_price_vnd` không nhất thiết chia hết cho 10, phải nêu rõ chính sách làm tròn trước khi kiểm toán.
- `discount_vnd` không được vượt gross.
- Với PAID: `expected_total = gross - discount`.
- Với PENDING: `expected_total = gross` và discount phải 0, không có coupon/delay.
- Với CANCELLED: `expected_total = 0` và discount phải 0, không có coupon/delay.

**Đừng nhầm tổng báo giá PENDING với doanh thu đã thu:** một đơn PENDING hợp lệ có `declared_total_vnd=gross` nhưng **không** được tính vào doanh thu PAID. Một đơn CANCELLED hợp lệ có `declared_total_vnd=0`.

### 4.3. Các điều kiện của mã ưu đãi

| Coupon | Status bắt buộc | Tier bắt buộc | Min gross | Expected discount |
|---|---|---|---:|---|
| *Không có key* | PAID/PENDING/CANCELLED | STANDARD/VIP | Không | 0 |
| `SAVE50` | PAID | STANDARD | **500 VND** | 50 VND |
| `VIP10` | PAID | VIP | **1.000 VND** | `floor(gross/10)` |

Mã giảm giá có thể đúng cú pháp nhưng vẫn bị từ chối do **status, tier, gross threshold hoặc discount amount**.

### 4.4. Mục tiêu kiểm thử

- **Domain:** từng field có type/miền đúng.
- **Cross-field consistency:** status/tier/coupon/discount/delay phù hợp.
- **Arithmetic accuracy:** total đúng với amount và status.
- **Source completeness:** mọi source event expected có disposition; không suy từ sample observed.
- **Publication:** chỉ PASS contract khi các kiểm tra cần thiết đều đạt; phải áp independent reference và ownership gates để sử dụng tài chính.

Một thay đổi nhỏ trong field đơn lẻ có thể làm đổi nhiều rules. Các tests âm cố gắng thay **một điều kiện so với base case hợp lệ** để giúp xác định nguyên nhân; không loại trừ production có nhiều lỗi đồng thời.

## 5. Bảng quyết định nghiệp vụ và độ bao phủ tổ hợp

### 5.1. Decision table trọng tâm

| Status | Coupon | Tier | Điều kiện thêm | Quyết định |
|---|---|---|---|---|
| PAID | Absent | STANDARD/VIP | discount0, delay0..60, total=gross | PASS |
| PAID | SAVE50 | STANDARD | gross≥500, discount50, delay0..60 | PASS nếu total đúng |
| PAID | SAVE50 | VIP | Bất kể gross | FAIL: COUPON_TIER_MISMATCH |
| PAID | VIP10 | VIP | gross≥1000, discount=floor(gross/10) | PASS nếu total đúng |
| PAID | VIP10 | STANDARD | Bất kể gross | FAIL: COUPON_TIER_MISMATCH |
| PAID | SAVE50 | STANDARD | gross<500 | FAIL: COUPON_MIN_GROSS_NOT_MET |
| PAID | VIP10 | VIP | gross<1000 | FAIL: COUPON_MIN_GROSS_NOT_MET |
| PENDING | Absent | STANDARD/VIP | discount0, delay absent, total=gross | PASS |
| CANCELLED | Absent | STANDARD/VIP | discount0, delay absent, total0 | PASS |
| PENDING/CANCELLED | Present | Bất kỳ | — | FAIL: COUPON_NOT_ALLOWED_FOR_STATUS |
| PENDING/CANCELLED | Absent | Bất kỳ | paid_delay key present | FAIL: UNEXPECTED_PAID_DELAY |
| PAID | Bất kỳ | Bất kỳ | paid_delay missing/null/>60 | FAIL: payment-delay rule |
| Bất kỳ | Có field sai type/null | Bất kỳ | — | FAIL: structural/domain rule |

Một nhóm `NOT_APPLICABLE` quan trọng: rule `paid_delay∈[0,60]` **không được tính là FAIL** khi status=PENDING và field đúng là absent; nó đơn giản **không áp dụng** cho trạng thái ấy.

### 5.2. Thứ tự kiểm tra để lý do lỗi có nghĩa

1. Root JSON object, required keys và field lạ.
2. Kiểu JSON, null semantics, enum/regex và miền numeric.
3. Presence/validity của `paid_delay_minutes` dựa trên `status`.
4. Chỉ khi đủ dữ kiện mới tính `gross`.
5. Với coupon: **status → tier → min gross → discount amount**.
6. Nếu không có coupon: discount phải đúng 0.
7. Kiểm tra discount không vượt gross.
8. Chỉ khi các điều kiện cần thiết PASS mới so tổng tính toán và declared.
9. Đưa các FAIL/UNKNOWN/ERROR vào disposition có audit và owner.

Nếu một hồ sơ có `qty=null`, không được cố tính `gross=0` rồi thêm `COUPON_MIN_GROSS_NOT_MET` giả. Một rule phụ thuộc số liệu thiếu nên nhận **NOT_EVALUABLE** ở tầng rule, không suy ra một fail nghiệp vụ từ default bịa đặt.

### 5.3. Ưu tiên lỗi chính không được che mọi lỗi

Trên 32 fixtures, mỗi record FAIL được thiết kế có **một primary expected reason**; validator có thể thu nhiều failures với dữ liệu production. Ví dụ một đơn có:

~~~json
{"qty":null,"status":"PAID","paid_delay_minutes":null}
~~~

thì các lỗi có thể bao gồm `QTY_NULL` và `PAID_DELAY_NULL`. Nếu cần tính tổng hoặc coupon, những rules ấy phải là **NOT_EVALUABLE**, không mặc định PASS.

Thiết kế output:

~~~text
source_event_id, order_id, rule_id, json_path
rule_status: PASS | FAIL | UNKNOWN | ERROR | NOT_APPLICABLE
reason_code, severity, evidence_version
record_disposition: ACCEPT | HOLD | ERROR_RETRY
evaluation_cutoff, rule_version, source_snapshot
~~~

## 6. Giá trị thiếu, JSON null, SQL NULL và ba-valued logic

### 6.1. Không có key khác JSON null

~~~json
{"order_id":"O013","status":"PAID","tier":"STANDARD",
 "unit_price_vnd":100,"discount_vnd":0,
 "paid_delay_minutes":0,"declared_total_vnd":100}
~~~

Ví dụ này **thiếu key qty**.

~~~json
{"order_id":"O012","status":"PAID","tier":"STANDARD",
 "qty":null,"unit_price_vnd":100,
 "discount_vnd":0,"paid_delay_minutes":0,
 "declared_total_vnd":100}
~~~

Ví dụ thứ hai có `qty` nhưng là **JSON null**. Hai bản không đủ điều kiện tính gross; reason cần khác nhau `MISSING_QTY` và `QTY_NULL` để source owner biết phải sửa gì.

### 6.2. SQL 3-valued logic có thể làm test “xanh giả”

Trong SQL:

~~~sql
SELECT
    (NULL::NUMERIC >= 1) AS comparison_unknown,
    (NULL::NUMERIC BETWEEN 1 AND 10)
      AS between_unknown;
~~~

Hai biểu thức trả **SQL NULL/UNKNOWN**, **không phải FALSE**. Nếu chỉ lọc:

~~~sql
WHERE NOT (qty BETWEEN 1 AND 10)
~~~

những row qty NULL sẽ **không xuất hiện**, vì `NOT UNKNOWN=UNKNOWN` và `WHERE` chỉ nhận TRUE. Một check `NOT ...` có thể bỏ lọt NULL nếu không tách điều kiện thiếu.

Tương tự `COUNT(*) FILTER (WHERE rule_pass)` không tự đếm các UNKNOWN là FAIL. Metric rule nên có mẫu số theo `eligible/observed/evaluated` và đếm riêng các trạng thái.

### 6.3. Không biến NULL thành 0 không có chứng cứ

Sai:

~~~sql
COALESCE(qty,0)*unit_price_vnd
~~~

nếu `qty` là required. Zero là một giá trị nghiệp vụ (và ở đây còn ngoài miền), không phải ý nghĩa của thiếu. Với trường optional có default được **contract version** cho phép, có thể tạo **candidate_defaulted** riêng, kèm rule ID và provenance; không sửa raw.

### 6.4. Giá trị rỗng, whitespace và kiểu sai

| Raw | Trạng thái theo v1 |
|---|---|
| `qty` missing | MISSING_QTY |
| `"qty":null` | QTY_NULL |
| `"qty":0` | QTY_OUT_OF_RANGE |
| `"qty":1` | Pass biên thấp |
| `"qty":10` | Pass biên cao |
| `"qty":11` | QTY_OUT_OF_RANGE |
| `"qty":"2"` | QTY_TYPE_INVALID |
| `"qty":2.5` | QTY_TYPE_INVALID (không nguyên) |
| `"qty":true` | QTY_TYPE_INVALID |
| `"coupon_code":null` | COUPON_NULL |
| `"coupon_code":""` | COUPON_INVALID |
| `"coupon_code"` absent | Hợp lệ theo optional contract |
| `"tier":null` | TIER_NULL |
| `"tier":"VIP "` | TIER_INVALID theo strict enum |

Tùy ứng dụng có thể trim/normalize input, nhưng phải có **quy tắc được phê duyệt** và kiểm tra tác động; không tự sửa mọi chuỗi trước khi biết có làm mất nghĩa hay không.

## 7. Phân biệt FAIL, UNKNOWN, ERROR và NOT_APPLICABLE

### 7.1. Bốn trạng thái hay bị gộp

| Result | Khi nào | Ví dụ |
|---|---|---|
| **PASS** | Rule áp dụng và đã kiểm tra có đủ evidence, đạt | PAID delay60 |
| **FAIL** | Rule áp dụng, đủ evidence để kết luận vi phạm | PAID delay61 |
| **UNKNOWN/NOT_EVALUABLE** | Thiếu evidence/giá trị để kết luận rule phụ thuộc | Cần gross nhưng qty null |
| **ERROR_EVALUATING** | Hệ thống kiểm tra không hoạt động đáng tin | Reference DB timeout, evaluator exception |
| **NOT_APPLICABLE** | Tiền đề của rule không thỏa theo contract | Delay range rule đối với PENDING có delay absent |

Một bản payload thiếu trường required có thể có **FAIL** ở rule completeness, trong khi rule tính tổng phụ thuộc trường đó là **UNKNOWN**, không phải cùng một trạng thái cho mọi rule.

### 7.2. Publication gate cho Critical Data Elements

Một chính sách bảo thủ:

- Có **critical FAIL** ⇒ `HOLD_DATA_QUALITY`.
- Có **critical UNKNOWN** hoặc `ERROR_EVALUATING` ⇒ `HOLD_INSUFFICIENT_EVIDENCE` hoặc `RETRY_TECHNICAL`; không tự PASS.
- Tất cả applicable critical rules PASS, cùng các reference/manifest gates ⇒ đủ điều kiện đi tiếp.
- `NOT_APPLICABLE` có lý do và mẫu số riêng, không coi là “pass quality”.
- Chỉ khi business owner phê duyệt mới công bố financial/regulated data.

Không dùng điểm tổng chất lượng cao để “bù” cho một lỗi critical như tổng tiền sai hoặc thiếu chứng cứ.

### 7.3. Availability của reference khác missing reference

Ví dụ cần kiểm tra accuracy với ledger độc lập:

- Ledger truy vấn thành công và có key → so values PASS/FAIL.
- Ledger truy vấn thành công, snapshot final nhưng không có key → `REFERENCE_NOT_FOUND`.
- Ledger timeout/permission error → `ERROR_EVALUATING`.
- Ledger chưa chốt cutoff → `UNKNOWN_PENDING_REFERENCE`.

Các trạng thái ấy có owner/runbook khác nhau. Không chép declared total làm reference thay vì truy xuất nguồn độc lập.

## 8. Kỹ thuật thiết kế test nhiều điều kiện

### 8.1. Equivalence partitioning trước, boundary sau

Chia mỗi field thành nhóm cùng expected behavior, ví dụ `qty`:

- Missing.
- Explicit null.
- Type khác number.
- Number fractional.
- Integer dưới min.
- Integer đúng min.
- Integer trong miền.
- Integer đúng max.
- Integer trên max.
- Rất lớn/overflow hoặc parser limit.

Chọn một vài đại diện **mỗi nhóm**, rồi bổ sung các điểm biên. Nếu chỉ lấy ngẫu nhiên số dương thông thường, rất dễ không thử 0, 10, 11 hay null.

### 8.2. Decision table và MC/DC

Quyết định chấp nhận coupon SAVE50 có các điều kiện độc lập:

\[
A=(status=\mathrm{PAID}),\
B=(tier=\mathrm{STANDARD}),\
C=(gross\ge500),\
D=(discount=50).
\]

Tổng hợp PASS khi \(A\land B\land C\land D\) cùng các điều kiện nền đã đạt. Với **Modified Condition/Decision Coverage (MC/DC)**, cần tìm cho mỗi điều kiện một cặp test mà chỉ điều kiện đó đổi và làm quyết định tổng đổi.

Ví dụ từ một test hợp lệ SAVE50:

| Cặp | A | B | C | D | Quyết định |
|---|---|---|---|---|---|
| Base | T | T | T | T | PASS |
| Thay A | F | T | T | T | FAIL |
| Thay B | T | F | T | T | FAIL |
| Thay C | T | T | F | T | FAIL |
| Thay D | T | T | T | F | FAIL |

**Chú ý:** để đạt MC/DC thật, các trường còn lại và các rule nền phải được giữ nhất quán. Ví dụ đổi status PAID→PENDING đồng thời có thể làm paid_delay trở thành field không được phép; khi đó test **chưa cô lập A** ở toàn bộ validator. Cần test MC/DC trên *hàm quyết định coupon riêng* hoặc xây dữ liệu/logic đủ kiểm soát các ràng buộc khác. Đừng chỉ đếm 5 dòng bảng mà tuyên bố toàn bộ pipeline đạt MC/DC.

### 8.3. Pairwise không thay thế tests cho điều kiện có tương tác bậc cao

Pairwise bao phủ mọi **cặp** giá trị của các yếu tố, hữu ích với nhiều enum và cờ. Nhưng rule `PAID ∧ VIP ∧ VIP10 ∧ gross≥1000 ∧ exact discount` có tương tác **năm điều kiện**; một bộ pairwise có thể không chứa đúng case kích hoạt toàn bộ.

Áp dụng:
1. Bắt buộc case theo decision table và các boundary đặc biệt.
2. Dùng pairwise thêm để bao phủ các tương tác còn lại.
3. Dùng random/property-based tìm tổ hợp chưa nghĩ tới.
4. Dùng mutation testing để biết bộ test có phát hiện thay đổi sai trong rule hay không.

### 8.4. Negative tests phải có diagnostic value

Một test làm sai tất cả trường một lúc có thể xác nhận hệ thống từ chối, nhưng **không chứng minh mỗi rule hoạt động**. Với những boundary quan trọng, nên thay **một đặc tính** trong một base case hợp lệ, hoặc kiểm tra riêng all-rule-results.

Trên cùng rule, cần cả:
- **False acceptance test:** case sai phải bị HOLD.
- **False rejection test:** case ở đúng biên hợp lệ vẫn phải PASS.
- **Evaluator failure test:** lỗi hạ tầng phải tạo ERROR, không âm thầm PASS/FAIL.

## 9. Bộ 32 golden fixtures: 6 PASS, 26 FAIL

### 9.1. Phạm vi và expected result

Mỗi delivery T01–T32 đại diện cho một **order ID khác nhau** (O001–O032). Dữ liệu đều có cú pháp JSON hợp lệ, chứa ít nhất một trường hợp kiểm thử biên/thiếu/tổ hợp nghiệp vụ. Bộ fixture **không** bao phủ đầy đủ source manifest, duplicate events, JSON parser outage hoặc source reference. Chúng sẽ được kiểm thử riêng.

Base case của phần lớn negative tests:

~~~json
{"order_id":"O001","status":"PAID","tier":"STANDARD",
 "qty":1,"unit_price_vnd":100,"discount_vnd":0,
 "paid_delay_minutes":0,"declared_total_vnd":100}
~~~

Nhãn expected được xác định theo hợp đồng v1 **trước khi chạy** SQL hoặc Java validator, không tự tính expected bằng chính code cần kiểm thử.

### 9.2. Golden decision matrix

| Case | Khác biệt/biên | Expected | Primary reason |
|---|---|---|---|
| T01 | PAID qty min, delay min | **PASS** | — |
| T02 | SAVE50 gross=500, delay=60 | **PASS** | — |
| T03 | VIP10 gross=1000 | **PASS** | — |
| T04 | PENDING, không delay | **PASS** | — |
| T05 | CANCELLED, total=0 | **PASS** | — |
| T06 | PAID giá tối đa=10000 | **PASS** | — |
| T07 | qty=0 | **FAIL** | `QTY_OUT_OF_RANGE` |
| T08 | qty=11 | **FAIL** | `QTY_OUT_OF_RANGE` |
| T09 | price=99 | **FAIL** | `PRICE_OUT_OF_RANGE` |
| T10 | price=10001 | **FAIL** | `PRICE_OUT_OF_RANGE` |
| T11 | qty là string '2' | **FAIL** | `QTY_TYPE_INVALID` |
| T12 | qty explicit null | **FAIL** | `QTY_NULL` |
| T13 | qty missing | **FAIL** | `MISSING_QTY` |
| T14 | discount explicit null | **FAIL** | `DISCOUNT_NULL` |
| T15 | discount missing | **FAIL** | `MISSING_DISCOUNT` |
| T16 | coupon optional explicit null | **FAIL** | `COUPON_NULL` |
| T17 | tier explicit null | **FAIL** | `TIER_NULL` |
| T18 | tier GOLD | **FAIL** | `TIER_INVALID` |
| T19 | status REFUNDED | **FAIL** | `STATUS_INVALID` |
| T20 | PAID missing delay | **FAIL** | `MISSING_PAID_DELAY` |
| T21 | PAID delay null | **FAIL** | `PAID_DELAY_NULL` |
| T22 | PAID delay 61 | **FAIL** | `PAID_DELAY_OUT_OF_RANGE` |
| T23 | PENDING có delay | **FAIL** | `UNEXPECTED_PAID_DELAY` |
| T24 | CANCELLED có SAVE50 | **FAIL** | `COUPON_NOT_ALLOWED_FOR_STATUS` |
| T25 | VIP dùng SAVE50 | **FAIL** | `COUPON_TIER_MISMATCH` |
| T26 | STANDARD dùng VIP10 | **FAIL** | `COUPON_TIER_MISMATCH` |
| T27 | SAVE50 gross dưới 500 | **FAIL** | `COUPON_MIN_GROSS_NOT_MET` |
| T28 | VIP10 gross dưới 1000 | **FAIL** | `COUPON_MIN_GROSS_NOT_MET` |
| T29 | SAVE50 discount 49 | **FAIL** | `DISCOUNT_MISMATCH` |
| T30 | không coupon discount 5 | **FAIL** | `DISCOUNT_MISMATCH` |
| T31 | PAID total 99 | **FAIL** | `TOTAL_MISMATCH` |
| T32 | CANCELLED total 100 | **FAIL** | `TOTAL_MISMATCH` |

Kỳ vọng:

\[
32=6\ \mathrm{PASS}+26\ \mathrm{FAIL}.
\]

Sáu đơn PASS gồm:

| Case | Status | Total (VND) | Phân loại tài chính |
|---|---|---:|---|
| T01 | PAID | 100 | Thanh toán |
| T02 | PAID | 450 | Thanh toán |
| T03 | PAID | 900 | Thanh toán |
| T04 | PENDING | 100 | Báo giá, chưa thanh toán |
| T05 | CANCELLED | 0 | Hủy, không ghi thu |
| T06 | PAID | 10.000 | Thanh toán |
| **Tổng PASS declared/quote** | | **11.550** | Gồm cả PENDING |
| **Tổng PAID PASS** | | **11.450** | Chỉ thanh toán |

Nếu một dashboard cộng 11.550 VND rồi gọi là **doanh thu đã nhận**, nó đã tính cả 100 VND của đơn PENDING. Hai đại lượng có **khác population**, dù cả hai đều tính từ record PASS.

### 9.3. Phạm vi độ bao phủ

Fixture kiểm thử: hai biên qty, giá tiền và delay; missing vs JSON null; string thay number; tổ hợp status/tier/coupon; min gross; amount giảm sai; declared total sai. Các test bổ sung ở các phần sau xử lý **số thập phân không nguyên, khoảng trắng, payload sai schema, lỗi reference, lỗi nguồn, nhiều rule FAIL đồng thời, duplicate source events và property-based tests**.

## 10. PostgreSQL: tạo fixtures, profile và kiểm tra biên

Chạy các block dưới trong cùng một session PostgreSQL; bảng dữ liệu là `TEMP`, không sửa nguồn bên ngoài. Phần này giả định raw JSON đã được parser chấp nhận; lỗi cú pháp JSON cần tầng raw-text riêng.

### 10.1. Lưu dữ liệu và golden labels

~~~sql
CREATE TEMP TABLE dq_test_cases (
    case_id TEXT PRIMARY KEY,
    payload JSONB NOT NULL,
    expected_decision TEXT NOT NULL
      CHECK (expected_decision IN ('PASS','FAIL')),
    expected_reason TEXT,
    CHECK (
      (expected_decision='PASS' AND expected_reason IS NULL)
      OR
      (expected_decision='FAIL' AND expected_reason IS NOT NULL)
    )
);

INSERT INTO dq_test_cases
  (case_id,payload,expected_decision,expected_reason)
VALUES
 ('T01', '{"order_id":"O001","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'PASS', NULL),
 ('T02', '{"order_id":"O002","status":"PAID","tier":"STANDARD","qty":5,"unit_price_vnd":100,"discount_vnd":50,"paid_delay_minutes":60,"declared_total_vnd":450,"coupon_code":"SAVE50"}'::jsonb, 'PASS', NULL),
 ('T03', '{"order_id":"O003","status":"PAID","tier":"VIP","qty":10,"unit_price_vnd":100,"discount_vnd":100,"paid_delay_minutes":15,"declared_total_vnd":900,"coupon_code":"VIP10"}'::jsonb, 'PASS', NULL),
 ('T04', '{"order_id":"O004","status":"PENDING","tier":"VIP","qty":1,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":100}'::jsonb, 'PASS', NULL),
 ('T05', '{"order_id":"O005","status":"CANCELLED","tier":"STANDARD","qty":2,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":0}'::jsonb, 'PASS', NULL),
 ('T06', '{"order_id":"O006","status":"PAID","tier":"VIP","qty":1,"unit_price_vnd":10000,"discount_vnd":0,"paid_delay_minutes":60,"declared_total_vnd":10000}'::jsonb, 'PASS', NULL),
 ('T07', '{"order_id":"O007","status":"PAID","tier":"STANDARD","qty":0,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'QTY_OUT_OF_RANGE'),
 ('T08', '{"order_id":"O008","status":"PAID","tier":"STANDARD","qty":11,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'QTY_OUT_OF_RANGE'),
 ('T09', '{"order_id":"O009","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":99,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'PRICE_OUT_OF_RANGE'),
 ('T10', '{"order_id":"O010","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":10001,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'PRICE_OUT_OF_RANGE'),
 ('T11', '{"order_id":"O011","status":"PAID","tier":"STANDARD","qty":"2","unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'QTY_TYPE_INVALID'),
 ('T12', '{"order_id":"O012","status":"PAID","tier":"STANDARD","qty":null,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'QTY_NULL'),
 ('T13', '{"order_id":"O013","status":"PAID","tier":"STANDARD","unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'MISSING_QTY'),
 ('T14', '{"order_id":"O014","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":null,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'DISCOUNT_NULL'),
 ('T15', '{"order_id":"O015","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'MISSING_DISCOUNT'),
 ('T16', '{"order_id":"O016","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100,"coupon_code":null}'::jsonb, 'FAIL', 'COUPON_NULL'),
 ('T17', '{"order_id":"O017","status":"PAID","tier":null,"qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'TIER_NULL'),
 ('T18', '{"order_id":"O018","status":"PAID","tier":"GOLD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'TIER_INVALID'),
 ('T19', '{"order_id":"O019","status":"REFUNDED","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'STATUS_INVALID'),
 ('T20', '{"order_id":"O020","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'MISSING_PAID_DELAY'),
 ('T21', '{"order_id":"O021","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":null,"declared_total_vnd":100}'::jsonb, 'FAIL', 'PAID_DELAY_NULL'),
 ('T22', '{"order_id":"O022","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":61,"declared_total_vnd":100}'::jsonb, 'FAIL', 'PAID_DELAY_OUT_OF_RANGE'),
 ('T23', '{"order_id":"O023","status":"PENDING","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'UNEXPECTED_PAID_DELAY'),
 ('T24', '{"order_id":"O024","status":"CANCELLED","tier":"STANDARD","qty":5,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":0,"coupon_code":"SAVE50"}'::jsonb, 'FAIL', 'COUPON_NOT_ALLOWED_FOR_STATUS'),
 ('T25', '{"order_id":"O025","status":"PAID","tier":"VIP","qty":5,"unit_price_vnd":100,"discount_vnd":50,"paid_delay_minutes":0,"declared_total_vnd":450,"coupon_code":"SAVE50"}'::jsonb, 'FAIL', 'COUPON_TIER_MISMATCH'),
 ('T26', '{"order_id":"O026","status":"PAID","tier":"STANDARD","qty":10,"unit_price_vnd":100,"discount_vnd":100,"paid_delay_minutes":0,"declared_total_vnd":900,"coupon_code":"VIP10"}'::jsonb, 'FAIL', 'COUPON_TIER_MISMATCH'),
 ('T27', '{"order_id":"O027","status":"PAID","tier":"STANDARD","qty":4,"unit_price_vnd":100,"discount_vnd":50,"paid_delay_minutes":0,"declared_total_vnd":350,"coupon_code":"SAVE50"}'::jsonb, 'FAIL', 'COUPON_MIN_GROSS_NOT_MET'),
 ('T28', '{"order_id":"O028","status":"PAID","tier":"VIP","qty":9,"unit_price_vnd":100,"discount_vnd":90,"paid_delay_minutes":0,"declared_total_vnd":810,"coupon_code":"VIP10"}'::jsonb, 'FAIL', 'COUPON_MIN_GROSS_NOT_MET'),
 ('T29', '{"order_id":"O029","status":"PAID","tier":"STANDARD","qty":5,"unit_price_vnd":100,"discount_vnd":49,"paid_delay_minutes":0,"declared_total_vnd":451,"coupon_code":"SAVE50"}'::jsonb, 'FAIL', 'DISCOUNT_MISMATCH'),
 ('T30', '{"order_id":"O030","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":5,"paid_delay_minutes":0,"declared_total_vnd":95}'::jsonb, 'FAIL', 'DISCOUNT_MISMATCH'),
 ('T31', '{"order_id":"O031","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":99}'::jsonb, 'FAIL', 'TOTAL_MISMATCH'),
 ('T32', '{"order_id":"O032","status":"CANCELLED","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'TOTAL_MISMATCH');
~~~

Trong ứng dụng thực, golden labels cần được lưu có review/approval và version, không suy lại từ output hiện tại. Mẫu fixture nằm chung bảng để có thể so trực tiếp khi chạy ví dụ.

### 10.2. Profiling đầu vào

~~~sql
SELECT
  COUNT(*) AS fixtures,
  COUNT(*) FILTER (
    WHERE expected_decision='PASS'
  ) AS expected_pass,
  COUNT(*) FILTER (
    WHERE expected_decision='FAIL'
  ) AS expected_fail,
  COUNT(DISTINCT payload->>'order_id') AS unique_order_ids
FROM dq_test_cases;
~~~

Kỳ vọng **32, 6, 26, 32**. Mẫu có đủ 32 order IDs nhưng đó không phải chứng cứ completeness/uniqueness trên nguồn thật.

### 10.3. Missing vs explicit JSON null

~~~sql
SELECT
  case_id,
  payload ? 'qty' AS qty_key_exists,
  jsonb_typeof(payload->'qty') AS qty_json_type,
  payload ? 'coupon_code' AS coupon_key_exists,
  jsonb_typeof(payload->'coupon_code') AS coupon_json_type,
  payload ? 'paid_delay_minutes' AS delay_key_exists,
  jsonb_typeof(payload->'paid_delay_minutes') AS delay_type
FROM dq_test_cases
WHERE case_id IN (
  'T11','T12','T13','T16','T20','T21','T23'
)
ORDER BY case_id;
~~~

T11: qty là JSON string; T12: key qty tồn tại và là JSON null; T13: key không có nên `payload->'qty'` trả SQL NULL. T16: optional coupon có key với JSON null, **không** tương đương với absent. T20 thiếu paid delay cho PAID; T21 delay là JSON null; T23 PENDING có delay number0 dù hợp đồng yêu cầu absent.

### 10.4. Kiểm thử biên domain theo JSON

~~~sql
SELECT
    case_id, payload->'qty' AS qty,
    payload->'unit_price_vnd' AS unit_price_vnd,
    payload->'paid_delay_minutes' AS paid_delay_minutes,
    expected_reason
FROM dq_test_cases
WHERE case_id IN (
  'T01','T02','T03','T06',
  'T07','T08','T09','T10','T22'
)
ORDER BY case_id;
~~~

Biên **qty=1,10**, **price=100,10000**, **paid_delay=0,60** được chấp nhận. Ngay ngoài biên `qty=0/11, price=99/10001, delay=61` bị từ chối. Test record-level cũng cần xác minh **reason code** để biết validator bắt lỗi theo rule dự định, không phải lỗi không liên quan.

## 11. PostgreSQL: helper kiểm tra JSON number nguyên và miền

Không cast JSON string ngay thành số. Một JSON number `2.0` có thể được chấp nhận theo **chính sách số nguyên về giá trị** của bài (vì toán học bằng 2); `"2"` là JSON string nên bị từ chối. Nếu business yêu cầu token integer nguyên văn (loại 2.0, 2e0), cần kiểm tra **raw lexical token** trước khi chuyển sang JSONB.

### 11.1. Helper trả trạng thái thay vì chỉ boolean

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.dq_integer_state(
    value_json JSONB,
    minimum_value NUMERIC,
    maximum_value NUMERIC
)
RETURNS TEXT
LANGUAGE SQL IMMUTABLE
AS $state$
    SELECT CASE
      WHEN value_json IS NULL THEN 'MISSING'
      WHEN jsonb_typeof(value_json)='null' THEN 'NULL'
      WHEN jsonb_typeof(value_json)<>'number'
        THEN 'TYPE_INVALID'
      WHEN (value_json #>> '{}')::NUMERIC <>
           trunc((value_json #>> '{}')::NUMERIC)
        THEN 'TYPE_INVALID'
      WHEN (value_json #>> '{}')::NUMERIC
           NOT BETWEEN minimum_value AND maximum_value
        THEN 'OUT_OF_RANGE'
      ELSE 'PASS'
    END;
$state$;
~~~

Trạng thái MISSING ở đây nghĩa là **SQL NULL đã truyền vào helper**. Khi dùng với `payload->'qty'`, nó tương ứng key không tồn tại. Nếu source lưu SQL NULL cho toàn bộ payload, phải có root rule độc lập; không tự gọi đó là field missing.

### 11.2. Boundary tests của helper

~~~sql
SELECT
    pg_temp.dq_integer_state(
      '1'::jsonb,1,10
    ) AS exactly_min,
    pg_temp.dq_integer_state(
      '10'::jsonb,1,10
    ) AS exactly_max,
    pg_temp.dq_integer_state(
      '0'::jsonb,1,10
    ) AS below_min,
    pg_temp.dq_integer_state(
      '11'::jsonb,1,10
    ) AS above_max,
    pg_temp.dq_integer_state(
      '2.0'::jsonb,1,10
    ) AS integral_decimal,
    pg_temp.dq_integer_state(
      '2.5'::jsonb,1,10
    ) AS fractional,
    pg_temp.dq_integer_state(
      '"2"'::jsonb,1,10
    ) AS numeric_string,
    pg_temp.dq_integer_state(
      'null'::jsonb,1,10
    ) AS explicit_json_null,
    pg_temp.dq_integer_state(
      NULL::jsonb,1,10
    ) AS missing_value;
~~~

Kỳ vọng lần lượt `PASS, PASS, OUT_OF_RANGE, OUT_OF_RANGE, PASS, TYPE_INVALID, TYPE_INVALID, NULL, MISSING`. Một test dùng boolean `number >= minimum` sẽ không thể phân biệt mọi lớp kết quả này.

### 11.3. Phân loại chính xác và lỗi evaluator

`NUMERIC` của PostgreSQL giúp tránh sai số floating point khi tính tiền. Tuy vậy:

- Ràng buộc domain vẫn cần thiết để tránh overflow ở application/downstream integer.
- Với chuỗi JSON không hợp cú pháp, parsing có thể fail **trước khi helper chạy**; đó là lỗi tầng raw parser.
- Nếu database timeout khi truy cập reference, **không gọi là invalid payload**; phân loại `ERROR_EVALUATING`.
- Nếu PostgreSQL/Jackson không thống nhất quy tắc number, cần điều chỉnh contract/parser hoặc sửa code để cùng kiểm tra một ý nghĩa.
- Một test helper PASS không chứng minh record PASS; business combinations và tổng vẫn cần chạy.

## 12. PostgreSQL: validator kết hợp domain, thiếu và điều kiện nghiệp vụ

### 12.1. Hàm trả nhiều issue có JSONPath

Hàm sau nhận một JSONB payload, trả **0 dòng** khi mọi kiểm tra hợp đồng v1 đạt hoặc nhiều dòng `(reason_code, json_path)` khi vi phạm. Sử dụng `pg_temp` để chỉ có hiệu lực trong session ví dụ.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.dq_validate_order(
    p JSONB
)
RETURNS TABLE (
    reason_code TEXT,
    json_path TEXT
)
LANGUAGE plpgsql
AS $dq_order$
DECLARE
    r RECORD;
    field_name TEXT;
    numeric_state TEXT;
    issue_count INTEGER := 0;
    v_status TEXT;
    v_tier TEXT;
    v_coupon TEXT;
    v_qty NUMERIC;
    v_price NUMERIC;
    v_discount NUMERIC;
    v_declared NUMERIC;
    gross NUMERIC;
    expected_discount NUMERIC := 0;
    expected_total NUMERIC;
BEGIN
    IF jsonb_typeof(p) IS DISTINCT FROM 'object' THEN
        reason_code := 'ROOT_NOT_OBJECT';
        json_path := '$';
        RETURN NEXT;
        RETURN;
    END IF;

    -- Strict root schema, record every unknown key.
    FOR field_name IN SELECT jsonb_object_keys(p)
    LOOP
        IF field_name NOT IN (
            'order_id','status','tier','qty',
            'unit_price_vnd','discount_vnd',
            'declared_total_vnd','coupon_code',
            'paid_delay_minutes'
        ) THEN
            reason_code := 'UNEXPECTED_FIELD';
            json_path := '$.' || field_name;
            RETURN NEXT;
            issue_count := issue_count + 1;
        END IF;
    END LOOP;

    -- Order identity must be a business-key-shaped string.
    IF NOT (p ? 'order_id') THEN
        reason_code := 'MISSING_ORDER_ID';
        json_path := '$.order_id';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'order_id') <> 'string'
       OR (p->>'order_id') !~ '^O[0-9]{3}$' THEN
        reason_code := 'ORDER_ID_INVALID';
        json_path := '$.order_id';
        RETURN NEXT;
        issue_count := issue_count + 1;
    END IF;

    -- Required enum status, with explicit null separate.
    IF NOT (p ? 'status') THEN
        reason_code := 'MISSING_STATUS';
        json_path := '$.status';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'status')='null' THEN
        reason_code := 'STATUS_NULL';
        json_path := '$.status';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'status') <> 'string'
       OR (p->>'status') NOT IN (
           'PAID','PENDING','CANCELLED'
       ) THEN
        reason_code := 'STATUS_INVALID';
        json_path := '$.status';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSE
        v_status := p->>'status';
    END IF;

    IF NOT (p ? 'tier') THEN
        reason_code := 'MISSING_TIER';
        json_path := '$.tier';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'tier')='null' THEN
        reason_code := 'TIER_NULL';
        json_path := '$.tier';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'tier') <> 'string'
       OR (p->>'tier') NOT IN ('STANDARD','VIP') THEN
        reason_code := 'TIER_INVALID';
        json_path := '$.tier';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSE
        v_tier := p->>'tier';
    END IF;

    -- Validate numeric fields WITHOUT string coercion.
    FOR r IN
        SELECT *
        FROM (VALUES
          ('qty'::text,1::numeric,10::numeric,'QTY'::text),
          ('unit_price_vnd',100::numeric,10000::numeric,'PRICE'),
          ('discount_vnd',0::numeric,100000::numeric,'DISCOUNT'),
          ('declared_total_vnd',0::numeric,100000::numeric,
             'DECLARED_TOTAL')
        ) AS x(field_name,min_allowed,max_allowed,prefix)
    LOOP
        numeric_state := pg_temp.dq_integer_state(
            p->r.field_name,
            r.min_allowed,
            r.max_allowed
        );
        IF numeric_state <> 'PASS' THEN
            IF numeric_state='MISSING' THEN
                reason_code := 'MISSING_' || r.prefix;
            ELSE
                reason_code :=
                    r.prefix || '_' || numeric_state;
            END IF;
            json_path := '$.' || r.field_name;
            RETURN NEXT;
            issue_count := issue_count + 1;
        ELSE
            CASE r.field_name
              WHEN 'qty'
                THEN v_qty := (p->>'qty')::numeric;
              WHEN 'unit_price_vnd'
                THEN v_price :=
                    (p->>'unit_price_vnd')::numeric;
              WHEN 'discount_vnd'
                THEN v_discount :=
                    (p->>'discount_vnd')::numeric;
              WHEN 'declared_total_vnd'
                THEN v_declared :=
                    (p->>'declared_total_vnd')::numeric;
            END CASE;
        END IF;
    END LOOP;

    -- Optional coupon: missing is allowed; explicit null is not.
    IF p ? 'coupon_code' THEN
        IF jsonb_typeof(p->'coupon_code')='null' THEN
            reason_code := 'COUPON_NULL';
            json_path := '$.coupon_code';
            RETURN NEXT;
            issue_count := issue_count + 1;
        ELSIF jsonb_typeof(p->'coupon_code') <> 'string'
           OR (p->>'coupon_code') NOT IN (
              'SAVE50','VIP10'
           ) THEN
            reason_code := 'COUPON_INVALID';
            json_path := '$.coupon_code';
            RETURN NEXT;
            issue_count := issue_count + 1;
        ELSE
            v_coupon := p->>'coupon_code';
        END IF;
    END IF;

    -- Payment delay is required for PAID, forbidden otherwise.
    IF v_status='PAID' THEN
        numeric_state := pg_temp.dq_integer_state(
            p->'paid_delay_minutes',0,60
        );
        IF numeric_state <> 'PASS' THEN
            IF numeric_state='MISSING' THEN
                reason_code := 'MISSING_PAID_DELAY';
            ELSIF numeric_state='NULL' THEN
                reason_code := 'PAID_DELAY_NULL';
            ELSE
                reason_code :=
                    'PAID_DELAY_' || numeric_state;
            END IF;
            json_path := '$.paid_delay_minutes';
            RETURN NEXT;
            issue_count := issue_count + 1;
        END IF;
    ELSIF v_status IN ('PENDING','CANCELLED') THEN
        IF p ? 'paid_delay_minutes' THEN
            reason_code := 'UNEXPECTED_PAID_DELAY';
            json_path := '$.paid_delay_minutes';
            RETURN NEXT;
            issue_count := issue_count + 1;
        END IF;
    END IF;

    -- Incomplete/invalid structural inputs cannot feed arithmetic.
    IF issue_count > 0 THEN
        RETURN;
    END IF;

    gross := v_qty * v_price;

    IF v_discount > gross THEN
        reason_code := 'DISCOUNT_EXCEEDS_GROSS';
        json_path := '$.discount_vnd';
        RETURN NEXT;
        RETURN;
    END IF;

    -- Cross-field gates ordered by status, tier, threshold, amount.
    IF v_status IN ('PENDING','CANCELLED')
       AND v_coupon IS NOT NULL THEN
        reason_code := 'COUPON_NOT_ALLOWED_FOR_STATUS';
        json_path := '$.coupon_code';
        RETURN NEXT;
        RETURN;
    END IF;

    IF v_coupon='SAVE50' THEN
        IF v_tier<>'STANDARD' THEN
            reason_code := 'COUPON_TIER_MISMATCH';
            json_path := '$.tier';
            RETURN NEXT;
            RETURN;
        ELSIF gross<500 THEN
            reason_code := 'COUPON_MIN_GROSS_NOT_MET';
            json_path := '$.coupon_code';
            RETURN NEXT;
            RETURN;
        END IF;
        expected_discount := 50;

    ELSIF v_coupon='VIP10' THEN
        IF v_tier<>'VIP' THEN
            reason_code := 'COUPON_TIER_MISMATCH';
            json_path := '$.tier';
            RETURN NEXT;
            RETURN;
        ELSIF gross<1000 THEN
            reason_code := 'COUPON_MIN_GROSS_NOT_MET';
            json_path := '$.coupon_code';
            RETURN NEXT;
            RETURN;
        END IF;
        expected_discount := floor(gross / 10);
    END IF;

    IF v_status IN ('PENDING','CANCELLED')
       AND v_discount <> 0 THEN
        reason_code := 'DISCOUNT_MUST_BE_ZERO_FOR_NONPAID';
        json_path := '$.discount_vnd';
        RETURN NEXT;
        RETURN;
    END IF;

    IF v_discount <> expected_discount THEN
        reason_code := 'DISCOUNT_MISMATCH';
        json_path := '$.discount_vnd';
        RETURN NEXT;
        RETURN;
    END IF;

    expected_total := CASE
        WHEN v_status='CANCELLED' THEN 0
        WHEN v_status='PENDING' THEN gross
        ELSE gross - v_discount
    END;

    IF v_declared <> expected_total THEN
        reason_code := 'TOTAL_MISMATCH';
        json_path := '$.declared_total_vnd';
        RETURN NEXT;
    END IF;
END;
$dq_order$;
~~~

### 12.2. Tại sao thứ tự quan trọng?

- Với T12 qty JSON null, helper trả `NULL`, xuất `QTY_NULL` và **không** làm phép nhân trên giá trị thiếu.
- Với T13 thiếu key qty, helper trả `MISSING`, xuất `MISSING_QTY`.
- Với T21 delay JSON null, xuất `PAID_DELAY_NULL`; với T20 thiếu delay là `MISSING_PAID_DELAY`.
- Với T23 PENDING có delay number0, `UNEXPECTED_PAID_DELAY`; không coi 0 là “giống absent”.
- Với T25/T26, lỗi tier được phát **trước** xét threshold/discount.
- Với T27/T28, điều kiện ngưỡng được phát trước discount mismatch.
- Với T29/T30, kiểm tra discount khác expected trước kiểm tra declared total.
- Với T31/T32, structure/discount đạt nên cuối cùng phát `TOTAL_MISMATCH`.
- Nếu một field sai schema, hàm vẫn có thể thu lỗi khác ở các field độc lập; chỉ **ngừng tính toán liên trường** khi dữ kiện chưa đạt.

Hàm này **không** tự giải quyết độ đầy đủ nguồn, duplicate source events hay lỗi reference network. Đó là trách nhiệm của những rule/gate khác, phải được test riêng.

## 13. PostgreSQL: chạy golden assertions và tính đúng mẫu số

### 13.1. Lưu bảng lỗi và quyết định thực tế

~~~sql
CREATE TEMP VIEW dq_actual_issues AS
SELECT
    c.case_id,
    i.reason_code,
    i.json_path
FROM dq_test_cases AS c
CROSS JOIN LATERAL pg_temp.dq_validate_order(
    c.payload
) AS i;

CREATE TEMP VIEW dq_actual_decisions AS
SELECT
    c.case_id,
    COUNT(i.reason_code) AS issue_count,
    CASE
      WHEN COUNT(i.reason_code)=0 THEN 'PASS'
      ELSE 'FAIL'
    END AS actual_decision,
    MIN(i.reason_code) AS actual_reason
FROM dq_test_cases AS c
LEFT JOIN dq_actual_issues AS i
  ON i.case_id=c.case_id
GROUP BY c.case_id;
~~~

Quan trọng: view quyết định bắt đầu từ **tất cả test cases**. Hàm `dq_validate_order` trả zero rows với PASS; nếu dùng riêng view lỗi làm denominator, sáu case PASS sẽ biến mất.

### 13.2. So actual với expected, không chỉ so tổng

~~~sql
SELECT
    c.case_id,
    c.expected_decision,
    d.actual_decision,
    c.expected_reason,
    d.actual_reason,
    d.issue_count,
    (
      c.expected_decision=d.actual_decision
      AND c.expected_reason
          IS NOT DISTINCT FROM d.actual_reason
      AND d.issue_count=CASE
          WHEN c.expected_decision='PASS' THEN 0
          ELSE 1
      END
    ) AS golden_match
FROM dq_test_cases AS c
JOIN dq_actual_decisions AS d
  ON d.case_id=c.case_id
ORDER BY c.case_id;
~~~

Với **fixture T01–T32**, mọi `golden_match` phải TRUE. Nếu một negative test bị từ chối vì **reason khác**, đó vẫn là **regression failure**, không được coi đã qua chỉ vì record-level FAIL giống expected.

### 13.3. Kiểm chứng row conservation và số issue

~~~sql
SELECT
    COUNT(*) AS case_count,
    COUNT(*) FILTER (
      WHERE actual_decision='PASS'
    ) AS actual_pass,
    COUNT(*) FILTER (
      WHERE actual_decision='FAIL'
    ) AS actual_fail,
    SUM(issue_count) AS issue_rows
FROM dq_actual_decisions;
~~~

Kỳ vọng:

~~~text
case_count=32
actual_pass=6
actual_fail=26
issue_rows=26
~~~

Mỗi negative fixture được thiết kế cho **một lỗi chính**, nên issue_rows=26 trong bộ này; **với production một record có thể có nhiều issues**, không dùng `SUM(issue_count)=COUNT(FAIL)` như định luật.

### 13.4. Lệnh xem mismatch trước khi release

~~~sql
WITH checks AS (
    SELECT c.case_id,
           c.expected_decision, d.actual_decision,
           c.expected_reason, d.actual_reason,
           d.issue_count
    FROM dq_test_cases AS c
    LEFT JOIN dq_actual_decisions AS d
      ON d.case_id=c.case_id
)
SELECT *
FROM checks
WHERE actual_decision IS NULL
   OR expected_decision
      IS DISTINCT FROM actual_decision
   OR expected_reason
      IS DISTINCT FROM actual_reason
   OR issue_count IS DISTINCT FROM
      CASE WHEN expected_decision='PASS' THEN 0 ELSE 1 END
ORDER BY case_id;
~~~

Kết quả mong đợi: **0 hàng**. Nếu có mismatch, xem exact case, rule version, null semantics và oracle; không “chữa” bằng cách đổi expected theo actual.

### 13.5. Kết quả tài chính của accepted subset

~~~sql
WITH accepted AS MATERIALIZED (
    SELECT
        c.case_id,
        c.payload
    FROM dq_test_cases AS c
    JOIN dq_actual_decisions AS a
      ON a.case_id=c.case_id
    WHERE a.actual_decision='PASS'
)
SELECT
    COUNT(*) AS accepted_orders,
    COUNT(*) FILTER (
        WHERE payload->>'status'='PAID'
    ) AS accepted_paid_orders,
    SUM(
      (payload->>'declared_total_vnd')::NUMERIC
    ) AS sum_accepted_declared_vnd,
    SUM(
      (payload->>'declared_total_vnd')::NUMERIC
    ) FILTER (
      WHERE payload->>'status'='PAID'
    ) AS paid_payable_vnd
FROM accepted;
~~~

Kỳ vọng **6 accepted orders**, **4 PAID orders**, **11.550 VND trên accepted của mọi status**, **11.450 VND riêng các PAID**. Tách `PENDING quote` khỏi tiền đã thanh toán.

### 13.6. Không coi expected fixture là reference nghiệp vụ độc lập

Nếu muốn kiểm tra financial accuracy so với ledger, cần bảng tham chiếu có chứng cứ nguồn:

~~~sql
CREATE TEMP TABLE dq_paid_ledger_reference (
    order_id TEXT PRIMARY KEY,
    paid_amount_vnd NUMERIC(20,0) NOT NULL,
    reference_snapshot_id TEXT NOT NULL
);

INSERT INTO dq_paid_ledger_reference VALUES
 ('O001',100,'ledger-demo-v1'),
 ('O002',450,'ledger-demo-v1'),
 ('O003',900,'ledger-demo-v1'),
 ('O006',10000,'ledger-demo-v1');

WITH paid AS MATERIALIZED (
  SELECT
    c.payload->>'order_id' AS order_id,
    (c.payload->>'declared_total_vnd')::NUMERIC AS payable
  FROM dq_test_cases AS c
  JOIN dq_actual_decisions AS a
    ON a.case_id=c.case_id
  WHERE a.actual_decision='PASS'
    AND c.payload->>'status'='PAID'
)
SELECT p.order_id,p.payable,
       l.paid_amount_vnd,
       CASE
         WHEN l.order_id IS NULL
           THEN 'HOLD_REFERENCE_NOT_FOUND'
         WHEN p.payable=l.paid_amount_vnd
           THEN 'REFERENCE_MATCH'
         ELSE 'HOLD_ACCURACY_MISMATCH'
       END AS reconciliation
FROM paid AS p
LEFT JOIN dq_paid_ledger_reference AS l
  ON l.order_id=p.order_id
ORDER BY p.order_id;
~~~

Kỳ vọng **4 REFERENCE_MATCH** với snapshot giả lập. Trong hệ thống thực phải kiểm tra completeness/as-of/availability của ledger và quyền sử dụng; bảng mock không có nghĩa dữ liệu thực đã được chứng nhận.

## 14. SQL tests mở rộng ngoài 32 fixture

Các trường hợp sau **không** làm thay đổi mẫu số 32, bởi chúng được truyền trực tiếp vào hàm validator hoặc test môi trường.

### 14.1. Decimal fraction, unknown coupon, extra field, discount vượt gross

~~~sql
-- Qty 1.5: TYPE_INVALID, không làm tròn.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099","status":"PAID",
    "tier":"STANDARD","qty":1.5,
    "unit_price_vnd":100,"discount_vnd":0,
    "paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb
);

-- Coupon không có trong v1: COUPON_INVALID.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099","status":"PAID",
    "tier":"STANDARD","qty":1,
    "unit_price_vnd":100,"coupon_code":"SAVE20",
    "discount_vnd":0,"paid_delay_minutes":0,
    "declared_total_vnd":100}'::jsonb
);

-- Unknown root field: UNEXPECTED_FIELD.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099","status":"PAID",
    "tier":"STANDARD","qty":1,
    "unit_price_vnd":100,"discount_vnd":0,
    "paid_delay_minutes":0,"declared_total_vnd":100,
    "debug":true}'::jsonb
);

-- Discount > gross but within global allowed range.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099","status":"PAID",
    "tier":"STANDARD","qty":1,
    "unit_price_vnd":100,"discount_vnd":101,
    "paid_delay_minutes":0,"declared_total_vnd":0}'::jsonb
);
~~~

Kỳ vọng lần lượt `QTY_TYPE_INVALID`, `COUPON_INVALID`, `UNEXPECTED_FIELD`, `DISCOUNT_EXCEEDS_GROSS`. Đối với case cuối, `discount=101` vẫn trong miền toàn cục [0,100000] nhưng vượt **gross=100**; đó là **cross-field condition**, không phải lỗi kiểu number.

### 14.2. Một bản có nhiều lỗi

~~~sql
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099",
    "status":"PAID",
    "tier":"STANDARD",
    "qty":null,
    "unit_price_vnd":"100",
    "discount_vnd":0,
    "paid_delay_minutes":null,
    "declared_total_vnd":100}'::jsonb
);
~~~

Kỳ vọng nhiều lỗi độc lập: `QTY_NULL`, `PRICE_TYPE_INVALID`, `PAID_DELAY_NULL`. Quy tắc tổng và coupon cần được coi là **không đánh giá được** do thiếu input hợp lệ; không tạo `TOTAL_MISMATCH` giả.

### 14.3. Root không phải object và parser error

~~~sql
SELECT *
FROM pg_temp.dq_validate_order(
  'null'::jsonb
);
~~~

Kỳ vọng `ROOT_NOT_OBJECT`. Với JSON text không hợp cú pháp, lỗi xảy ra khi parser làm `::jsonb`; production phải bắt `INVALID_JSON_SYNTAX` ở ingress/quarantine và giữ raw bytes, không yêu cầu validator JSONB sửa cú pháp.

### 14.4. Source duplicates và delivery replay

Bộ 32 fixtures có 32 order IDs riêng. Trong production, một source event ID gửi lại **giống hệt** nên được idempotent-skip; một source event ID có payload khác là **conflict** hoặc source correction hợp lệ có version. Không xử lý bằng cách chỉ `SELECT DISTINCT order_id` vì một order có thể có nhiều lifecycle events.

Test riêng source ledger:

~~~text
(source=A,event_id=EV-100,revision=1,payload_hash=h1)
(source=A,event_id=EV-100,revision=1,payload_hash=h1)
  -> IDENTICAL_REPLAY, no second effect

(source=A,event_id=EV-100,revision=1,payload_hash=h2)
  -> EVENT_ID_PAYLOAD_CONFLICT, HOLD

(source=A,event_id=EV-100,revision=2,payload_hash=h3)
  -> NEW_REVISION if source contract authorizes revisions
~~~

Những tình huống này thuộc **uniqueness/consistency**, không được bỏ qua chỉ vì 32 root-level tests đều đạt.

## 15. Java 17 + Jackson: validator cho đúng 32 golden fixtures

### 15.1. Chọn cấu trúc kiểm thử

Java SE 17 không kèm JSON parser tiêu chuẩn. Ví dụ này dùng **Jackson Databind 2.x**, `JsonNode` và `BigDecimal`. Trong Maven project, có thể khai báo dependency đã được tổ chức phê duyệt, ví dụ:

~~~xml
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.3</version>
</dependency>
~~~

Đây là **ví dụ version thư viện**, không khẳng định nó là bản mới nhất; trước triển khai cần kiểm tra bảo mật/compatibility. Lưu lớp sau tên `QualityBoundaryRules.java`. Nó dùng cùng 32 JSON fixture như phần SQL, không phải dữ liệu sản xuất.

### 15.2. Mã Java 17 hoàn chỉnh

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class QualityBoundaryRules {
    static final Set<String> ALLOWED_FIELDS = Set.of(
        "order_id","status","tier","qty","unit_price_vnd",
        "discount_vnd","declared_total_vnd",
        "coupon_code","paid_delay_minutes"
    );
    static final Set<String> STATUSES =
        Set.of("PAID","PENDING","CANCELLED");
    static final Set<String> TIERS =
        Set.of("STANDARD","VIP");
    static final Set<String> COUPONS =
        Set.of("SAVE50","VIP10");

    static final BigDecimal ZERO = BigDecimal.ZERO;
    static final BigDecimal ONE = BigDecimal.ONE;
    static final BigDecimal TEN = new BigDecimal("10");
    static final BigDecimal HUNDRED = new BigDecimal("100");
    static final BigDecimal FIFTY = new BigDecimal("50");
    static final BigDecimal FIVE_HUNDRED =
        new BigDecimal("500");
    static final BigDecimal THOUSAND =
        new BigDecimal("1000");

    record Fixture(
        String id,
        String json,
        String expectedDecision,
        String expectedReason
    ) {}

    record Issue(String code, String path) {}

    record Result(List<Issue> issues) {
        String decision() {
            return issues.isEmpty() ? "PASS" : "FAIL";
        }
        String primaryReason() {
            return issues.isEmpty() ? null :
                issues.get(0).code();
        }
    }

    static void fail(
        List<Issue> issues, String code, String path
    ) {
        issues.add(new Issue(code,path));
    }

    static BigDecimal checkNumber(
        JsonNode root,
        String field,
        BigDecimal min,
        BigDecimal max,
        String prefix,
        List<Issue> issues
    ) {
        JsonNode node=root.get(field);
        if (node==null) {
            fail(issues,"MISSING_"+prefix,"$."+field);
            return null;
        }
        if (node.isNull()) {
            fail(issues,prefix+"_NULL","$."+field);
            return null;
        }
        if (!node.isNumber()) {
            fail(issues,prefix+"_TYPE_INVALID","$."+field);
            return null;
        }
        BigDecimal n=node.decimalValue();
        if (n.stripTrailingZeros().scale()>0) {
            fail(issues,prefix+"_TYPE_INVALID","$."+field);
            return null;
        }
        if (n.compareTo(min)<0 || n.compareTo(max)>0) {
            fail(issues,prefix+"_OUT_OF_RANGE","$."+field);
            return null;
        }
        return n;
    }

    static String checkEnum(
        JsonNode root,
        String field,
        Set<String> allowed,
        String prefix,
        List<Issue> issues
    ) {
        JsonNode n=root.get(field);
        if (n==null) {
            fail(issues,"MISSING_"+prefix,"$."+field);
            return null;
        }
        if (n.isNull()) {
            fail(issues,prefix+"_NULL","$."+field);
            return null;
        }
        if (!n.isTextual() || !allowed.contains(n.asText())) {
            fail(issues,prefix+"_INVALID","$."+field);
            return null;
        }
        return n.asText();
    }

    static Result validate(JsonNode root) {
        List<Issue> issues=new ArrayList<>();

        if (root==null || !root.isObject()) {
            fail(issues,"ROOT_NOT_OBJECT","$");
            return new Result(List.copyOf(issues));
        }

        Iterator<String> fields=root.fieldNames();
        while (fields.hasNext()) {
            String field=fields.next();
            if (!ALLOWED_FIELDS.contains(field)) {
                fail(issues,"UNEXPECTED_FIELD","$."+field);
            }
        }

        JsonNode id=root.get("order_id");
        if (id==null) {
            fail(issues,"MISSING_ORDER_ID","$.order_id");
        } else if (!id.isTextual()
            || !id.asText().matches("O[0-9]{3}")) {
            fail(issues,"ORDER_ID_INVALID","$.order_id");
        }

        String status=checkEnum(
            root,"status",STATUSES,"STATUS",issues);
        String tier=checkEnum(
            root,"tier",TIERS,"TIER",issues);

        BigDecimal qty=checkNumber(
            root,"qty",ONE,TEN,"QTY",issues);
        BigDecimal price=checkNumber(
            root,"unit_price_vnd",HUNDRED,
            new BigDecimal("10000"),"PRICE",issues);
        BigDecimal discount=checkNumber(
            root,"discount_vnd",ZERO,
            new BigDecimal("100000"),"DISCOUNT",issues);
        BigDecimal declared=checkNumber(
            root,"declared_total_vnd",ZERO,
            new BigDecimal("100000"),"DECLARED_TOTAL",issues);

        String coupon=null;
        JsonNode couponNode=root.get("coupon_code");
        if (couponNode!=null) {
            if (couponNode.isNull()) {
                fail(issues,"COUPON_NULL","$.coupon_code");
            } else if (!couponNode.isTextual()
                || !COUPONS.contains(couponNode.asText())) {
                fail(issues,"COUPON_INVALID","$.coupon_code");
            } else {
                coupon=couponNode.asText();
            }
        }

        if ("PAID".equals(status)) {
            checkNumber(
                root,"paid_delay_minutes",ZERO,
                new BigDecimal("60"),
                "PAID_DELAY",issues);
        } else if ("PENDING".equals(status)
            || "CANCELLED".equals(status)) {
            if (root.has("paid_delay_minutes")) {
                fail(issues,"UNEXPECTED_PAID_DELAY",
                    "$.paid_delay_minutes");
            }
        }

        // Prevent fake arithmetic errors from invalid input.
        if (!issues.isEmpty()) {
            return new Result(List.copyOf(issues));
        }

        BigDecimal gross=qty.multiply(price);
        if (discount.compareTo(gross)>0) {
            fail(issues,"DISCOUNT_EXCEEDS_GROSS",
                "$.discount_vnd");
            return new Result(List.copyOf(issues));
        }

        if (!"PAID".equals(status) && coupon!=null) {
            fail(issues,"COUPON_NOT_ALLOWED_FOR_STATUS",
                "$.coupon_code");
            return new Result(List.copyOf(issues));
        }

        BigDecimal expectedDiscount=ZERO;
        if ("SAVE50".equals(coupon)) {
            if (!"STANDARD".equals(tier)) {
                fail(issues,"COUPON_TIER_MISMATCH",
                    "$.tier");
                return new Result(List.copyOf(issues));
            }
            if (gross.compareTo(FIVE_HUNDRED)<0) {
                fail(issues,"COUPON_MIN_GROSS_NOT_MET",
                    "$.coupon_code");
                return new Result(List.copyOf(issues));
            }
            expectedDiscount=FIFTY;

        } else if ("VIP10".equals(coupon)) {
            if (!"VIP".equals(tier)) {
                fail(issues,"COUPON_TIER_MISMATCH",
                    "$.tier");
                return new Result(List.copyOf(issues));
            }
            if (gross.compareTo(THOUSAND)<0) {
                fail(issues,"COUPON_MIN_GROSS_NOT_MET",
                    "$.coupon_code");
                return new Result(List.copyOf(issues));
            }
            expectedDiscount=gross.divide(
                TEN,0,RoundingMode.FLOOR);
        }

        if (!"PAID".equals(status)
            && discount.compareTo(ZERO)!=0) {
            fail(issues,
                "DISCOUNT_MUST_BE_ZERO_FOR_NONPAID",
                "$.discount_vnd");
            return new Result(List.copyOf(issues));
        }

        if (discount.compareTo(expectedDiscount)!=0) {
            fail(issues,"DISCOUNT_MISMATCH",
                "$.discount_vnd");
            return new Result(List.copyOf(issues));
        }

        BigDecimal expectedTotal =
            "CANCELLED".equals(status) ? ZERO :
            "PENDING".equals(status) ? gross :
            gross.subtract(discount);

        if (declared.compareTo(expectedTotal)!=0) {
            fail(issues,"TOTAL_MISMATCH",
                "$.declared_total_vnd");
        }
        return new Result(List.copyOf(issues));
    }

    static List<Fixture> fixtures() {
        return List.of(
        new Fixture("T01", "{\"order_id\":\"O001\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "PASS", null),
        new Fixture("T02", "{\"order_id\":\"O002\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":5,\"unit_price_vnd\":100,\"discount_vnd\":50,\"paid_delay_minutes\":60,\"declared_total_vnd\":450,\"coupon_code\":\"SAVE50\"}", "PASS", null),
        new Fixture("T03", "{\"order_id\":\"O003\",\"status\":\"PAID\",\"tier\":\"VIP\",\"qty\":10,\"unit_price_vnd\":100,\"discount_vnd\":100,\"paid_delay_minutes\":15,\"declared_total_vnd\":900,\"coupon_code\":\"VIP10\"}", "PASS", null),
        new Fixture("T04", "{\"order_id\":\"O004\",\"status\":\"PENDING\",\"tier\":\"VIP\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":100}", "PASS", null),
        new Fixture("T05", "{\"order_id\":\"O005\",\"status\":\"CANCELLED\",\"tier\":\"STANDARD\",\"qty\":2,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":0}", "PASS", null),
        new Fixture("T06", "{\"order_id\":\"O006\",\"status\":\"PAID\",\"tier\":\"VIP\",\"qty\":1,\"unit_price_vnd\":10000,\"discount_vnd\":0,\"paid_delay_minutes\":60,\"declared_total_vnd\":10000}", "PASS", null),
        new Fixture("T07", "{\"order_id\":\"O007\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":0,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "QTY_OUT_OF_RANGE"),
        new Fixture("T08", "{\"order_id\":\"O008\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":11,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "QTY_OUT_OF_RANGE"),
        new Fixture("T09", "{\"order_id\":\"O009\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":99,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "PRICE_OUT_OF_RANGE"),
        new Fixture("T10", "{\"order_id\":\"O010\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":10001,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "PRICE_OUT_OF_RANGE"),
        new Fixture("T11", "{\"order_id\":\"O011\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":\"2\",\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "QTY_TYPE_INVALID"),
        new Fixture("T12", "{\"order_id\":\"O012\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":null,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "QTY_NULL"),
        new Fixture("T13", "{\"order_id\":\"O013\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "MISSING_QTY"),
        new Fixture("T14", "{\"order_id\":\"O014\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":null,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "DISCOUNT_NULL"),
        new Fixture("T15", "{\"order_id\":\"O015\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "MISSING_DISCOUNT"),
        new Fixture("T16", "{\"order_id\":\"O016\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100,\"coupon_code\":null}", "FAIL", "COUPON_NULL"),
        new Fixture("T17", "{\"order_id\":\"O017\",\"status\":\"PAID\",\"tier\":null,\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "TIER_NULL"),
        new Fixture("T18", "{\"order_id\":\"O018\",\"status\":\"PAID\",\"tier\":\"GOLD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "TIER_INVALID"),
        new Fixture("T19", "{\"order_id\":\"O019\",\"status\":\"REFUNDED\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "STATUS_INVALID"),
        new Fixture("T20", "{\"order_id\":\"O020\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":100}", "FAIL", "MISSING_PAID_DELAY"),
        new Fixture("T21", "{\"order_id\":\"O021\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":null,\"declared_total_vnd\":100}", "FAIL", "PAID_DELAY_NULL"),
        new Fixture("T22", "{\"order_id\":\"O022\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":61,\"declared_total_vnd\":100}", "FAIL", "PAID_DELAY_OUT_OF_RANGE"),
        new Fixture("T23", "{\"order_id\":\"O023\",\"status\":\"PENDING\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "UNEXPECTED_PAID_DELAY"),
        new Fixture("T24", "{\"order_id\":\"O024\",\"status\":\"CANCELLED\",\"tier\":\"STANDARD\",\"qty\":5,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":0,\"coupon_code\":\"SAVE50\"}", "FAIL", "COUPON_NOT_ALLOWED_FOR_STATUS"),
        new Fixture("T25", "{\"order_id\":\"O025\",\"status\":\"PAID\",\"tier\":\"VIP\",\"qty\":5,\"unit_price_vnd\":100,\"discount_vnd\":50,\"paid_delay_minutes\":0,\"declared_total_vnd\":450,\"coupon_code\":\"SAVE50\"}", "FAIL", "COUPON_TIER_MISMATCH"),
        new Fixture("T26", "{\"order_id\":\"O026\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":10,\"unit_price_vnd\":100,\"discount_vnd\":100,\"paid_delay_minutes\":0,\"declared_total_vnd\":900,\"coupon_code\":\"VIP10\"}", "FAIL", "COUPON_TIER_MISMATCH"),
        new Fixture("T27", "{\"order_id\":\"O027\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":4,\"unit_price_vnd\":100,\"discount_vnd\":50,\"paid_delay_minutes\":0,\"declared_total_vnd\":350,\"coupon_code\":\"SAVE50\"}", "FAIL", "COUPON_MIN_GROSS_NOT_MET"),
        new Fixture("T28", "{\"order_id\":\"O028\",\"status\":\"PAID\",\"tier\":\"VIP\",\"qty\":9,\"unit_price_vnd\":100,\"discount_vnd\":90,\"paid_delay_minutes\":0,\"declared_total_vnd\":810,\"coupon_code\":\"VIP10\"}", "FAIL", "COUPON_MIN_GROSS_NOT_MET"),
        new Fixture("T29", "{\"order_id\":\"O029\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":5,\"unit_price_vnd\":100,\"discount_vnd\":49,\"paid_delay_minutes\":0,\"declared_total_vnd\":451,\"coupon_code\":\"SAVE50\"}", "FAIL", "DISCOUNT_MISMATCH"),
        new Fixture("T30", "{\"order_id\":\"O030\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":5,\"paid_delay_minutes\":0,\"declared_total_vnd\":95}", "FAIL", "DISCOUNT_MISMATCH"),
        new Fixture("T31", "{\"order_id\":\"O031\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":99}", "FAIL", "TOTAL_MISMATCH"),
        new Fixture("T32", "{\"order_id\":\"O032\",\"status\":\"CANCELLED\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":100}", "FAIL", "TOTAL_MISMATCH")
        );
    }

    static ObjectNode copyFixture(
        ObjectMapper mapper, Fixture fixture
    ) throws Exception {
        return (ObjectNode) mapper.readTree(fixture.json())
            .deepCopy();
    }

    static void expectReason(
        JsonNode doc, String expected
    ) {
        Result r=validate(doc);
        if (r.issues().size()!=1
            || !expected.equals(r.primaryReason())) {
            throw new IllegalStateException(
                "Expected "+expected+" but got "+r.issues());
        }
    }

    static void additionalBoundaryTests(
        ObjectMapper mapper, List<Fixture> cases
    ) throws Exception {
        Fixture seed=cases.get(0); // T01, valid base.

        ObjectNode q0=copyFixture(mapper,seed);
        q0.put("qty",0);
        expectReason(q0,"QTY_OUT_OF_RANGE");

        ObjectNode q11=copyFixture(mapper,seed);
        q11.put("qty",11);
        expectReason(q11,"QTY_OUT_OF_RANGE");

        ObjectNode qNull=copyFixture(mapper,seed);
        qNull.putNull("qty");
        expectReason(qNull,"QTY_NULL");

        ObjectNode qMissing=copyFixture(mapper,seed);
        qMissing.remove("qty");
        expectReason(qMissing,"MISSING_QTY");

        ObjectNode qString=copyFixture(mapper,seed);
        qString.put("qty","2");
        expectReason(qString,"QTY_TYPE_INVALID");

        ObjectNode qFraction=copyFixture(mapper,seed);
        qFraction.put("qty",1.5);
        expectReason(qFraction,"QTY_TYPE_INVALID");

        ObjectNode delayed=copyFixture(mapper,seed);
        delayed.put("paid_delay_minutes",60);
        if (!validate(delayed).issues().isEmpty()) {
            throw new IllegalStateException(
                "Delay exactly 60 must PASS");
        }

        ObjectNode delayed61=copyFixture(mapper,seed);
        delayed61.put("paid_delay_minutes",61);
        expectReason(delayed61,
            "PAID_DELAY_OUT_OF_RANGE");

        ObjectNode missingDelay=copyFixture(mapper,seed);
        missingDelay.remove("paid_delay_minutes");
        expectReason(missingDelay,"MISSING_PAID_DELAY");

        ObjectNode nullCoupon=copyFixture(mapper,seed);
        nullCoupon.putNull("coupon_code");
        expectReason(nullCoupon,"COUPON_NULL");

        ObjectNode extra=copyFixture(mapper,seed);
        extra.put("debug",true);
        expectReason(extra,"UNEXPECTED_FIELD");

        ObjectNode overGross=copyFixture(mapper,seed);
        overGross.put("discount_vnd",101);
        overGross.put("declared_total_vnd",0);
        expectReason(overGross,"DISCOUNT_EXCEEDS_GROSS");

        ObjectNode pending=copyFixture(mapper,seed);
        pending.put("status","PENDING");
        pending.remove("paid_delay_minutes");
        if (!validate(pending).issues().isEmpty()) {
            throw new IllegalStateException(
                "PENDING with absent delay must PASS");
        }

        ObjectNode multiple=copyFixture(mapper,seed);
        multiple.putNull("qty");
        multiple.put("unit_price_vnd","100");
        multiple.putNull("paid_delay_minutes");
        if (validate(multiple).issues().size()!=3) {
            throw new IllegalStateException(
                "Independent errors must all be collected");
        }
    }

    public static void main(String[] args)
        throws Exception {
        ObjectMapper mapper=new ObjectMapper();
        mapper.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
        mapper.enable(
            DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);

        List<Fixture> cases=fixtures();
        if (cases.size()!=32) {
            throw new IllegalStateException("Fixture loss");
        }

        Set<String> seenCaseIds=new HashSet<>();
        int accepted=0;
        int rejected=0;
        int paidAccepted=0;
        BigDecimal acceptedTotal=ZERO;
        BigDecimal paidTotal=ZERO;
        Map<String,Integer> reasonCounts=new HashMap<>();

        for (Fixture f : cases) {
            if (!seenCaseIds.add(f.id())) {
                throw new IllegalStateException(
                    "Duplicate case ID "+f.id());
            }

            JsonNode root=mapper.readTree(f.json());
            Result actual=validate(root);
            String decision=actual.decision();
            String reason=actual.primaryReason();

            if (!f.expectedDecision().equals(decision)
                || (f.expectedReason()==null
                   ? reason!=null
                   : !f.expectedReason().equals(reason))
                || actual.issues().size()
                    != ("PASS".equals(f.expectedDecision())
                       ? 0:1)) {
                throw new IllegalStateException(
                    "Golden mismatch "+f.id()+": "
                    +actual.issues());
            }

            if ("PASS".equals(decision)) {
                accepted++;
                BigDecimal total=
                    root.get("declared_total_vnd")
                        .decimalValue();
                acceptedTotal=acceptedTotal.add(total);
                if ("PAID".equals(
                    root.get("status").asText())) {
                    paidAccepted++;
                    paidTotal=paidTotal.add(total);
                }
            } else {
                rejected++;
                reasonCounts.merge(
                    reason,1,Integer::sum);
            }
            System.out.printf(
                "%s expected=%s actual=%s reason=%s%n",
                f.id(),f.expectedDecision(),
                decision,reason);
        }

        if (accepted!=6 || rejected!=26
            || paidAccepted!=4
            || acceptedTotal.compareTo(
                new BigDecimal("11550"))!=0
            || paidTotal.compareTo(
                new BigDecimal("11450"))!=0
            || reasonCounts.values().stream()
                .mapToInt(Integer::intValue).sum()!=26) {
            throw new IllegalStateException(
                "Totals/counts golden failure");
        }

        additionalBoundaryTests(mapper,cases);

        System.out.printf(
            "FINAL raw=%d PASS=%d FAIL=%d PAID_PASS=%d "
              +"accepted_all=%s paid_only=%s%n",
            cases.size(),accepted,rejected,paidAccepted,
            acceptedTotal,paidTotal);
        System.out.println("Golden tests PASS");
    }
}
~~~

### 15.3. Kết quả cần thấy

~~~text
T01 expected=PASS actual=PASS reason=null
T02 expected=PASS actual=PASS reason=null
T03 expected=PASS actual=PASS reason=null
T04 expected=PASS actual=PASS reason=null
T05 expected=PASS actual=PASS reason=null
T06 expected=PASS actual=PASS reason=null
T07 expected=FAIL actual=FAIL reason=QTY_OUT_OF_RANGE
...
T31 expected=FAIL actual=FAIL reason=TOTAL_MISMATCH
T32 expected=FAIL actual=FAIL reason=TOTAL_MISMATCH
FINAL raw=32 PASS=6 FAIL=26 PAID_PASS=4 accepted_all=11550 paid_only=11450
Golden tests PASS
~~~

### 15.4. Những giới hạn của chương trình mẫu

- `checkNumber` kiểm tra JSON number **nguyên về giá trị**, không nhận JSON string và không dùng `double` để tính tiền. Một lexical-number policy chặt hơn phải kiểm tra raw token trước parser.
- Validator trả **danh sách lỗi**, nhưng ví dụ ưu tiên ngừng business arithmetic khi có domain issue; không phát `TOTAL_MISMATCH` giả vì trường thiếu.
- `additionalBoundaryTests` kiểm tra tình huống không nằm trong 32 fixture mà không sửa dữ liệu vàng.
- Java chạy trên bộ nhớ; chưa có durable source-event ledger, transaction, reference service, replay/concurrency, stream watermark hay external outbox. Không suy “exactly once” từ ví dụ.
- Một `ObjectMapper.readTree` ném exception khi raw JSON sai cú pháp cần được bắt tại ingestion, lưu `INVALID_JSON_SYNTAX` và raw pointer. Không tự coi parser exception là business FAIL trừ khi policy định nghĩa như vậy.
- Kết quả PASS của contract **không thay** independent financial reference, source completeness và quyền công bố.

## 16. Thiết kế kiểm thử nhiều lỗi, ưu tiên rule và không mất chứng cứ

### 16.1. Rule DAG và điều kiện áp dụng

Có thể mô hình hóa các ràng buộc thành một **dependency graph**:

~~~mermaid
flowchart TD
    A["Raw JSON + event ID"] --> B["Root/field presence + JSON type"]
    B --> C{"Có đủ field và domain hợp lệ?"}
    C -->|Không| H["FAIL + path; dependent rules NOT_EVALUABLE"]
    C -->|Có| D["gross = qty × unit_price"]
    D --> E["status/tier/coupon business gate"]
    E --> F{"Business rules PASS?"}
    F -->|Không| H
    F -->|Có| G["expected_total vs declared_total"]
    G --> I{"Internal total PASS?"}
    I -->|Không| H
    I -->|Có| J["Independent reference + source completeness"]
    J --> K{"Critical evidence gates PASS?"}
    K -->|Có| L["READY_FOR_APPROVAL"]
    K -->|Không| M["UNKNOWN/ERROR/HOLD"]
    H --> N["Quarantine/owner/correction"]
    M --> N
~~~

Một rule `total_reconciles` phụ thuộc vào `qty,price,discount,status`. Nếu qty không hợp lệ, trạng thái rule tổng nên là `NOT_EVALUABLE`; nhưng điều kiện required qty phải là `FAIL`. Đây là lý do cần bảng **rule results** tách khỏi một trường `is_valid`.

### 16.2. Ví dụ kết quả nhiều rule

Dùng payload:

~~~json
{
  "order_id":"O099",
  "status":"PAID",
  "tier":"STANDARD",
  "qty":null,
  "unit_price_vnd":"100",
  "discount_vnd":0,
  "paid_delay_minutes":null,
  "declared_total_vnd":100
}
~~~

Output hợp lý:

| Rule | Status | Reason/path |
|---|---|---|
| `qty_presence/type` | FAIL | QTY_NULL, `$.qty` |
| `price_type` | FAIL | PRICE_TYPE_INVALID, `$.unit_price_vnd` |
| `paid_delay_presence/type` | FAIL | PAID_DELAY_NULL, `$.paid_delay_minutes` |
| `gross_computation` | NOT_EVALUABLE | Thiếu qty/price hợp lệ |
| `coupon_discount_rule` | NOT_EVALUABLE | Không có gross |
| `declared_total_check` | NOT_EVALUABLE | Không tính được expected_total |
| **Record disposition** | **HOLD** | Giữ raw + tất cả lỗi |

**Sai lầm thường gặp:** dùng `COALESCE(qty,0)` và `COALESCE(price,0)` rồi tính gross0, phát thêm hàng loạt lý do nghiệp vụ không có ý nghĩa. Cần kết thúc an toàn hoặc đánh dấu dependencies là NOT_EVALUABLE, không thừa nhận default như dữ liệu thật.

### 16.3. Thứ tự lý do và tính tái lập

Trong các case âm một lỗi, reason chính rõ. Với nhiều lỗi, một query `MIN(reason_code)` để hiển thị primary chỉ là chọn theo thứ tự chữ cái, **không phải priority nghiệp vụ**. Production nên dùng:

~~~text
rule_id, priority, dimension, severity,
applicability_status, evaluation_status,
reason_code, json_path, evidence_version
~~~

Giữ **mọi failures**; primary reason có thể chọn theo severity/priority đã version hóa. Không để thứ tự iteration của hashmap hoặc JSON object field quyết định reason ngẫu nhiên giữa các lần chạy.

## 17. Property-based testing: kiểm chứng bất biến thay vì chỉ từng ví dụ

### 17.1. Test một case chứng minh rất ít

Golden cases đảm bảo các lỗi đã biết được phát hiện. Nhưng với một nguồn có hàng trăm kiểu tổ hợp, việc liệt kê mọi giá trị là không khả thi. **Property-based testing (PBT)** sinh nhiều input thỏa ràng buộc và kiểm tra một *bất biến*.

Ví dụ với PAID, không coupon, tier STANDARD:

\[
1\le qty\le 10,\quad
100\le price\le 10000,\quad
0\le delay\le 60.
\]

Khi discount0 và declared_total=qty×price, validator **phải PASS** (với required metadata hợp lệ và không có field lạ). Đây là tính chất có thể áp dụng cho nhiều tổ hợp giá trị.

### 17.2. Các property nên thử

| Property | Sinh đầu vào | Expected |
|---|---|---|
| **P1 — in-range** | qty∈[1,10], price∈[100,10000], delay∈[0,60] | PAID không coupon, discount0, declared=gross → PASS |
| **P2 — below/above qty** | qty≤0 hoặc qty≥11 | FAIL QTY_OUT_OF_RANGE nếu các trường khác hợp lệ |
| **P3 — integral token type** | qty là JSON string chứa chữ số | FAIL QTY_TYPE_INVALID, không auto-parse |
| **P4 — coupon SAVE50** | STANDARD PAID, gross≥500, discount50, total=gross−50 | PASS |
| **P5 — SAVE50 threshold** | STANDARD PAID, gross<500 | FAIL COUPON_MIN_GROSS_NOT_MET |
| **P6 — coupon VIP10** | VIP PAID, gross≥1000, discount=floor(gross/10) | PASS |
| **P7 — VIP10 mismatch** | Thay discount đúng bằng ±1 nhưng giữ mọi thứ khác | FAIL DISCOUNT_MISMATCH |
| **P8 — CANCELLED** | Coupon absent, delay absent, discount0, total0 | PASS dù gross>0 |
| **P9 — PENDING** | Coupon absent, delay absent, discount0, total=gross | PASS, không tính revenue PAID |
| **P10 — unknown coupon** | Coupon khác SAVE50/VIP10 | FAIL COUPON_INVALID |
| **P11 — deterministic** | Cùng payload, cùng rule version, cùng evidence | Cùng rule results và decision |
| **P12 — no silent repair** | JSON string/null cho qty | Không thành PASS chỉ nhờ default/trim |

PBT cần **shrinking**: khi phát hiện lỗi ngẫu nhiên, framework thu nhỏ input về phản ví dụ dễ hiểu, chẳng hạn `qty=11` thay cho một giá trị rất lớn.

### 17.3. Tạo test data mà không phá những điều kiện khác

Nếu muốn kiểm tra riêng `paid_delay=61`, base payload phải:

- Có status=PAID và đủ field.
- Không có coupon hoặc coupon hợp lệ.
- Qty/price/discount/total đều khớp.
- Không có root field lạ.

Nếu generator tạo một payload đang có `discount_vnd=null` cùng lúc, test PASS/FAIL ở mức record có thể fail vì discount thay vì delay. Cần **constrained generator** và khẳng định **reason code**, không chỉ mong record bị từ chối.

### 17.4. Đề xuất cấu trúc PBT Java

Mô hình ý tưởng (pseudocode, không phụ thuộc thư viện PBT cụ thể):

~~~java
for (int iteration=0; iteration<10000; iteration++) {
    int qty = randomIntegerInclusive(1,10);
    int price = randomIntegerInclusive(100,10000);
    int delay = randomIntegerInclusive(0,60);

    JsonNode record = buildPaidNoCoupon(
        qty, price, delay,
        qty * price
    );
    assertPass(validate(record));

    JsonNode changed = withQty(record, 11);
    assertReason(validate(changed), "QTY_OUT_OF_RANGE");
}
~~~

**Điểm quan trọng:** đoạn này là **mô tả test generator**, không phải một phần của lớp Java chạy độc lập ở mục 15. Muốn chạy thực tế cần framework như jqwik/JUnit QuickCheck hoặc tự cài generator + assertions, seed/replay/shrinking và version pinning.

### 17.5. Seed, reproducibility và coverage

Mỗi lần chạy property-based tests nên ghi:
- Seed, generator version, rule version.
- Test count, distribution của mỗi equivalence class.
- Counterexample được shrink.
- Source fixture ID / expected reason.
- Build artifact version và evaluator environment.

Nếu CI thất bại do một seed, có thể **replay đúng seed** để điều tra. Không chỉ “chạy random lại” rồi coi lỗi đã biến mất.

## 18. Metamorphic testing: thay đổi dữ liệu có kiểm soát

Khi không có oracle độc lập cho mọi bản, một số **quan hệ biến đổi** vẫn phải đúng.

### 18.1. Invariance và expected change

| Biến đổi từ payload hợp lệ | Quan hệ mong đợi |
|---|---|
| Đổi `order_id` từ O001 sang O099 đúng regex | Decision giữ PASS (nếu không xét uniqueness ngoài root) |
| Đổi qty1→2, giữ price100 và sửa total100→200 | PASS không coupon |
| Đổi price100→101, giữ qty1 và sửa total100→101 | PASS; amount tăng đúng 1 VND |
| Đổi PAID→PENDING, **bỏ paid_delay**, giữ discount0 và total=gross | PASS, nhưng không tính revenue PAID |
| Đổi PAID→CANCELLED, **bỏ paid_delay**, giữ discount0, đổi total→0 | PASS, nhưng không tính revenue |
| Đổi PAID delay0→60 | Vẫn PASS |
| Đổi PAID delay60→61 | FAIL PAID_DELAY_OUT_OF_RANGE |
| Đổi qty number1→string"1" | FAIL QTY_TYPE_INVALID |
| Đổi optional coupon absent→JSON null | FAIL COUPON_NULL |
| Đổi coupon SAVE50 gross500→499, giữ các điều kiện hợp lệ khác | FAIL COUPON_MIN_GROSS_NOT_MET |
| Đổi VIP10 gross1000→1001, tính lại floor discount và total | PASS |
| Đổi `declared_total_vnd` của một PAID PASS lệch +1 | FAIL TOTAL_MISMATCH |
| Thêm field `debug` vào root | FAIL UNEXPECTED_FIELD trong strict v1 |

Một **metamorphic relation** phải nêu rõ những field kèm theo cần thay đổi để giữ các điều kiện khác. Nếu chỉ đổi qty nhưng không sửa declared_total, kết quả FAIL là đúng — nó kiểm tra tổng, không kiểm tra riêng miền qty.

### 18.2. Thử đúng một đơn vị sát min gross coupon

Để kiểm ngưỡng SAVE50 trên cả hai phía và dấu bằng, có thể dùng PAID STANDARD, qty1, giá:

| Gross | Unit price | Discount | Declared total | Expected |
|---:|---:|---:|---:|---|
| 499 | 499 | 50 | 449 | **FAIL threshold** |
| **500** | **500** | 50 | 450 | **PASS** |
| 501 | 501 | 50 | 451 | **PASS** |

Tương tự VIP10, dùng qty1:

| Gross | Discount được khai báo | Declared total | Expected |
|---:|---:|---:|---|
| 999 | 99 | 900 | FAIL threshold |
| **1.000** | **100** | 900 | PASS |
| 1.001 | 100 (floor) | 901 | PASS |

Các giá trị này đều trong miền price [100,10000]. Test **999 và 1001** bổ sung độ chính xác cao hơn so với chỉ dùng T28 gross900 và T03 gross1000.

### 18.3. Biến đổi phải giữ nguyên meaning

Metamorphic test không được tự giả rằng đổi tier STANDARD→VIP mà vẫn dùng `SAVE50` sẽ giữ PASS. Nó **đúng ra phải đổi thành FAIL** vì điều kiện business. Tương tự, thêm event duplicate không nên làm tăng số doanh thu nếu nó là **identical replay**, nhưng một *new legitimate source event* dù cùng order ID có thể cần xử lý như một revision hợp pháp.

## 19. Mutation testing: biết test có thật sự phát hiện bug không

### 19.1. Những mutation đáng thử

| Mutation code | Bug tạo ra | Golden case phải bắt |
|---|---|---|
| `qty >= 1` thành `qty > 1` | Từ chối qty đúng min | T01 |
| `qty <= 10` thành `qty < 10` | Từ chối qty đúng max | T03 |
| `price >= 100` thành `price > 100` | Từ chối price đúng min | T01 |
| `price <= 10000` thành `price < 10000` | Từ chối price đúng max | T06 |
| `delay <= 60` thành `delay < 60` | Từ chối phút 60 | T02/T06 |
| `delay <= 60` thành `delay <= 61` | Nhận phút 61 | T22 |
| `gross >= 500` thành `gross > 500` | Từ chối SAVE50 đúng ngưỡng | T02 |
| `gross >= 1000` thành `gross > 1000` | Từ chối VIP10 đúng ngưỡng | T03 |
| Cho string `"2"` tự chuyển số | False acceptance kiểu qty | T11 |
| Xóa nhánh JSON null, coi như missing | Sai reason | T12/T16/T21 |
| Bỏ ràng buộc coupon theo tier | Coupon dùng sai hạng vẫn PASS | T25/T26 |
| Bỏ ràng buộc coupon theo status | CANCELLED có coupon vẫn PASS | T24 |
| Bỏ phép so exact discount | Chấp nhận giảm sai | T29/T30 |
| Bỏ phép so total | Chấp nhận tổng sai | T31/T32 |
| Dùng total PAID cho CANCELLED | Từ chối hủy hợp lệ hoặc nhận sai | T05/T32 |
| Dùng PENDING như PAID trong revenue query | Phóng đại doanh thu | Kiểm 11.450 vs 11.550 |

Test **giết mutation** nếu biến đổi sai khiến ít nhất một assertion thất bại. Trong ví dụ, bảng này là **kế hoạch kiểm thử**, không phải kết quả đã chạy một mutation framework.

### 19.2. Mutation score phải có denominator rõ

\[
mutation\_score=
\frac{\#\mathrm{killed\ non\text{-}equivalent\ mutants}}
     {\#\mathrm{executed\ non\text{-}equivalent\ mutants}}.
\]

Không tính mutants tương đương không thể phân biệt bởi input hợp lệ như những sai lầm thực tế; phải xem xét bỏ/giải thích. Một test suite có line coverage 100% vẫn có thể để nhiều mutation sống, vì code được chạy nhưng **không có assertion đủ mạnh**.

### 19.3. Không biến mutation testing thành lỗi thật trên production

Mutation chỉ chạy trong môi trường test, không thay rule production hoặc bảng dữ liệu thật. Đặc biệt các mutation làm nới hẳn coupon/discount có thể gây financial impact nếu lỡ deploy; CI phải có isolation và artifact promotion gate.

## 20. Tổ chức kiểm thử nhiều tầng trong pipeline

### 20.1. Kim tự tháp kiểm thử chất lượng dữ liệu

| Tầng | Phạm vi | Trường hợp tiêu biểu |
|---|---|---|
| **Parser unit** | Raw bytes → JSON typed object | JSON syntax, duplicate keys, Unicode, number token |
| **Field validator unit** | Một field tại một thời điểm | qty min/max/null/string/fractional |
| **Business rule unit** | Input chuẩn hóa hợp lệ | status × tier × coupon × threshold |
| **Record integration** | Một root với all-rule-results | 32 golden fixtures, path/reason/priority |
| **Reference integration** | Truy vấn hệ thống độc lập | Reference match, key absent, timeout, stale |
| **Pipeline/ETL integration** | Batch hoặc stream end-to-end | quarantine, checkpoint, replay, version |
| **Consumer contract** | Bảng/stream đầu ra | PENDING không vào PAID revenue, idempotency |
| **Operational SLO** | Theo dõi theo thời gian | scan coverage, error budgets, HOLD age |

Không chỉ viết một câu SQL `COUNT(*) WHERE amount IS NULL` rồi coi toàn bộ business logic đã được kiểm thử. Mỗi tầng bảo vệ một loại rủi ro.

### 20.2. Contract test với nguồn và consumer

Producer phải biết:
- Kiểu JSON chuẩn, null policy, trường bắt buộc, enum và domain.
- Rule version có hiệu lực, thời điểm rollout.
- Cách gửi correction/revision/source event ID.
- Diễn giải các reason codes và đường xử lý HOLD.

Consumer phải biết:
- `PASS` có bao gồm independent accuracy/reference chưa?
- Bảng chứa PENDING quote hay PAID revenue?
- Có các bản tạm, bản correction và restatement không?
- Khi thiếu evidence, output được HOLD hay vẫn PROVISIONAL?
- SLO freshness và chất lượng có mẫu số nào?

### 20.3. CI/CD gate minh họa

Một pipeline build kiểm thử có thể thực hiện:

~~~text
1. Parse/compile contract and validator.
2. Verify schema version and rule ID uniqueness.
3. Load immutable golden fixtures and expected decisions.
4. Run PostgreSQL golden test: mismatch count must be 0.
5. Run Java golden test: exact decision/reason matches.
6. Run boundary and combination tests.
7. Run property tests with pinned seed and generated corpus.
8. Run selected mutation tests, review surviving critical mutants.
9. Fault-inject reference timeout and evaluator failures.
10. Validate quarantine, checkpoint, idempotent replay.
11. Compare affected consumer materialization with expected outputs.
12. Publish artifact only after approved critical gates.
~~~

**Hệ thống thật** phải có quyền kiểm soát release, môi trường test isolation, migrations và rollback; bài chỉ mô tả quy trình, không thực hiện CI trên máy ở bước viết tài liệu này.

### 20.4. Regression khi thay rule

Giả sử tăng max qty từ 10 lên 20 trong hợp đồng v2:

- T08 qty11 trước đây FAIL; sau đó có thể PASS về **qty**, nhưng tổng vẫn phải được tính lại. Không đơn giản đổi nhãn T08 thành PASS khi declared_total vẫn 100 và gross thực =1100.
- Dùng test fixture **có tổng phù hợp** cho v2, hoặc cập nhật cả payable/discount theo contract.
- So số lượng decision flips, affected sources/consumers, amount change và false acceptance risk.
- Giữ rule v1 cho lịch sử hoặc có restatement rõ ràng.
- Không xóa golden v1 nếu audit yêu cầu tái lập kết quả trước thay đổi.

Một thay đổi business rule không đồng nghĩa dữ liệu nguồn “tốt lên” hay “xấu đi”; nó có thể chỉ thay **definition of valid**.

## 21. SLI/SLO và dashboard cho chính hoạt động kiểm thử

### 21.1. Chỉ số đúng grain

| SLI | Định nghĩa | Điều dễ nhầm |
|---|---|---|
| `raw_event_accounting_rate` | (delivered with disposition) / expected source events | Expected phải độc lập, không lấy processed làm expected |
| `fixture_exact_match_rate` | Exact decision + reason + issue count matches / golden fixtures | Không chỉ compare PASS/FAIL |
| `boundary_case_coverage` | Biên min/min±1/max±1 đã thử / biên áp dụng | Cần bảng coverage do owner duyệt |
| `decision_table_coverage` | Các business combinations ưu tiên đã thử / combinations bắt buộc | Pairwise không đủ cho mọi AND |
| `mcdc_condition_coverage` | Conditions có chứng cứ independent effect / conditions applicable | Cần thực sự cô lập condition |
| `mutation_kill_rate` | Non-equivalent killed mutants / executed applicable mutants | Không cộng equivalent vào denominator |
| `critical_false_accept_count` | Cases critical invalid bị ACCEPT | Nên có hard gate 0 trong test |
| `critical_false_reject_count` | Cases critical valid bị HOLD | Tránh false rejection ở biên |
| `unknown_rule_result_rate` | UNKNOWN/NOT_EVALUABLE / applicable rule attempts | Không tự biến UNKNOWN thành FAIL/PASS |
| `evaluator_error_rate` | ERROR / attempts | Lỗi hạ tầng khác dữ liệu |
| `quarantine_rate` | HELD records / raw records | Báo theo source/version/cohort |
| `quarantine_resolution_age_p95` | P95 tuổi HOLD tới xử lý | Timeliness correction |
| `publication_delay_p95` | P95 publish_at−event_at hoặc source_commit_at | Nêu rõ clock basis |
| `independent_reference_coverage` | Eligible records có source evidence / eligible records | Không suy accuracy từ internal reconciliation |
| `duplication_conflict_count` | Same source event ID conflicting payload | Theo đúng identity scope |

### 21.2. Số đo của bộ giả lập

| Metric | Giá trị |
|---|---:|
| Physical fixture roots | **32** |
| PASS exact expected | **6** |
| FAIL exact expected | **26** |
| Gold disposition ratio của fixture | **6/32 = 18,75% PASS** |
| FAIL rate của fixture | **26/32 = 81,25%** |
| Total PASS declared/quote | **11.550 VND** |
| PASS PAID orders | **4** |
| PAID-only expected payable | **11.450 VND** |
| Exact golden mismatch | **0** (mục tiêu khi chạy đúng code) |
| Source expected event population | **Chưa cung cấp** |
| Accuracy độc lập ngoài 4 mock ledger rows | **Chưa xác minh** |

**81,25% FAIL không phải tỷ lệ lỗi production** — bộ fixture cố ý tập trung vào negative cases. SLI vận hành phải được đo trên population/cutoff thực sự, không lấy tỷ lệ của test suite để đánh giá sức khỏe dữ liệu nguồn.

### 21.3. SLO minh họa

Có thể đặt:

- **100% golden critical boundary/combination cases** phải có exact match trước merge.
- **0 critical false acceptance** trong bộ golden/contract test đã phê duyệt.
- **0 UNKNOWN/ERROR** được âm thầm biến thành PASS để publish.
- **100% mismatch** có case ID, rule/version, source, expected/actual và root cause owner.
- **100% quarantine events** có raw pointer, reason, severity, owner và replay/correction path.
- **100% correction/re-evaluation** giữ audit as-was-known và rule versions.
- **99% evaluator attempts** hoàn tất trong thời hạn kỹ thuật đã được thống nhất.

Các ngưỡng ở đây chỉ là **mục tiêu thiết kế ví dụ**, phải hiệu chỉnh theo business risk, CDE, source volume và consumer agreement. Một SLO cho lỗi dữ liệu không nên dùng để che outage của evaluator.

### 21.4. Mẫu số của rule-level khác mẫu số của records

Nếu một record có ba FAIL, số `rule_failures` là ba nhưng số `held_records` là một. Đối với records có status=PENDING, payment-delay range rule có thể **NOT_APPLICABLE**. Vì vậy:

- `COUNT(rule failure)` không bằng `COUNT(held order)`.
- `PASS / (PASS+FAIL)` khác `PASS / all attempts` khi có UNKNOWN, ERROR, N/A.
- `accepted/observed` không đủ để suy `completeness expected source universe`.
- Các metric cần snapshot cutoff, source/rule/reference versions, grain và sample count.

## 22. Runbook: điều tra khi kiểm thử chất lượng phát hiện sai lệch

### 22.1. Chẩn đoán một golden case FAIL

1. **Xác định case/đầu vào:** `case_id`, original JSON/raw pointer, source event ID, business order ID và snapshot.
2. **Khóa phiên bản:** business contract, rule set, reference snapshot, evaluator build, parser/numeric semantics.
3. **Ghi expected vs actual:** record decision, primary reason, all rule statuses/JSONPaths, số failures.
4. **Xác nhận dữ liệu test:** case âm có còn cô lập điều kiện mục tiêu không? Có bị thay payload khi tái chạy?
5. **Xem thứ tự rule:** lỗi type/null có bị che bởi lỗi tổng phụ thuộc không?
6. **Kiểm tra SQL 3VL:** một `NOT condition` có bỏ qua UNKNOWN khi lọc NULL không?
7. **Kiểm tra chính xác ngưỡng:** dấu bằng, integer vs decimal, timezone nếu có thời gian thực.
8. **Kiểm tra điều kiện kết hợp:** status/tier/coupon/min gross/exact discount có cùng trạng thái không?
9. **Kiểm tra oracle:** expected do business approval hay do implementation cũ tự tính?
10. **So SQL và Java:** có cùng null policy, numeric semantics, field parsing và rule version?
11. **Kiểm tra source/reference:** lỗi 503 là ERROR, không phải missing key; snapshot có final/as-of không?
12. **Phân biệt lỗi nguồn và lỗi evaluator:** cố gắng tái hiện bằng sample cố định và build khác.
13. **Đánh giá tác động:** case lệch là false acceptance hay false rejection; ảnh hưởng CDE/consumer nào?
14. **Cô lập trước khi sửa:** HOLD publication nếu critical; không tự sửa raw hoặc thay golden labels.
15. **Sửa implementation hoặc contract:** mọi thay đổi cần version, review và changelog.
16. **Chạy regression:** đúng 32 fixture, boundary, mutation, property, negative/technical tests.
17. **Đối soát consumer:** tổng PAID, PENDING, CANCELLED, paid ledger và historical restatement.
18. **Ghi incident:** root cause, owner, payload/evidence, policy versions, cutoff, affected event IDs.
19. **Thêm golden vector:** tạo case ở đúng lớp lỗi vừa tìm thấy, đảm bảo trước đó thiếu coverage.
20. **Chỉ release khi đủ gates:** critical exact-match, source/reference evidence và approval.

### 22.2. Incident A — NULL bị bỏ lọt bởi WHERE NOT

Một kỹ sư chỉ tìm bản sai bằng:

~~~sql
WHERE NOT (qty BETWEEN 1 AND 10)
~~~

Nếu qty SQL NULL, biểu thức trong ngoặc là UNKNOWN, `NOT UNKNOWN` vẫn UNKNOWN, nên `WHERE` **bỏ record**. Cách khắc phục:

- Kiểm tra missing và JSON null tại raw trước khi cast.
- Ghi `MISSING_QTY` hoặc `QTY_NULL`.
- Kiểm thử `qty=0/1/10/11` và missing/null/string/fractional.
- Không dùng `COALESCE(qty,0)` nếu business chưa cho default.
- Đối soát raw source count với disposition count để không mất event.

### 22.3. Incident B — PENDING có paid_delay=0 vẫn được chấp nhận

Một validator chỉ kiểm tra `paid_delay_minutes BETWEEN 0 AND 60` nếu field tồn tại; vì 0 hợp miền, nó cho PENDING có delay qua gate. Nhưng hợp đồng quy định với PENDING field này **không được có key**.

Chẩn đoán: phân biệt rule **miền số khi áp dụng** với **điều kiện xuất hiện field**. T23 là golden case bắt đúng bug này; không thể sửa chỉ bằng tăng/giảm min/max.

### 22.4. Incident C — VIP dùng SAVE50 và được giảm đúng 50

T25 tier VIP, coupon SAVE50, gross500, discount50, declared450 — mọi số học nội bộ đều khớp. Nhưng tier của coupon không khớp hợp đồng STANDARD-only, nên phải FAIL `COUPON_TIER_MISMATCH`.

**Internal amount accuracy không thay thế consistency của điều kiện nghiệp vụ.** Cần decision table, không chỉ dùng một phép tính kiểm tra tổng.

### 22.5. Incident D — chênh lệch doanh thu đúng 100 VND

Accepted subset có tổng declared 11.550 nhưng hệ thống tài chính expected 11.450. Chênh đúng 100 VND là đơn T04 PENDING:

- Nếu tính mọi PASS orders: 11.550.
- Nếu tính đúng PAID PASS orders: 11.450.
- CANCELLED T05 đóng góp0.

Root cause là **sai population/filter theo status**, không phải sai BigDecimal hoặc coupon formula. Thêm consumer contract test theo PAID population, không sửa số tiền của T04.

### 22.6. Incident E — đổi rule mà không đổi version

Đội phát triển nâng max qty10→20, rồi thay expected T08 thành PASS, nhưng T08 vẫn declared_total100 trong khi qty11×price100=1100. Nếu domain rule được nới, **TOTAL_MISMATCH vẫn tồn tại**.

Cần thiết kế test v2 đầy đủ có total được cập nhật, chạy song song shadow evaluation và version output. Không dùng “đếm số PASS tăng” như thước đo chất lượng nếu chính hợp đồng đã thay.

### 22.7. Incident F — reference service không trả lời

Một rule so dữ liệu thanh toán với ledger phát hiện timeout. Nó không thể biết dữ liệu sai hoặc reference không có key. Phải ghi `ERROR_EVALUATING`, retry kỹ thuật và HOLD những công bố yêu cầu bằng chứng. Nếu evaluator thất bại mà job đẩy records vào PASS mặc định, đây là **bypass kiểm soát nghiêm trọng**, không phải một sự cố throughput thông thường.

## 23. Những anti-pattern thường gặp và cách phòng tránh

| Anti-pattern | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ kiểm dữ liệu “thường gặp” | Không bao phủ exact boundary | Min−1, min, min+1, max−1, max, max+1 |
| Dùng `BETWEEN` không rõ inclusive | Off-by-one giữa thời gian/window | Contract biên và golden equality |
| Kiểm `qty>0` nhưng bỏ max | Qty quá lớn được nhận | Range [1,10] |
| Dùng `NOT(condition)` để tìm lỗi null | SQL UNKNOWN không vào WHERE | Missing/null rule riêng |
| Ép `"2"` sang JSON number | Che producer type drift | Strict type hoặc migration có version |
| Cho `coupon:null` là absent | Sai optional semantics | Key presence + JSON null |
| Coi `paid_delay=0` là absent | PENDING lọt payment metadata | Presence condition theo status |
| Chỉ check schema của từng field | Coupon sai tier/status vẫn PASS | Decision table |
| Chỉ kiểm computed total | Sai tier vẫn có tổng khớp | Cross-field gates trước total |
| Tính gross từ default 0 khi qty thiếu | Tạo FAIL giả/false acceptance | NOT_EVALUABLE cho phụ thuộc |
| Không phân biệt FAIL/UNKNOWN/ERROR | Outage bị tính lỗi producer | Evaluation state rõ |
| Đếm NOT_APPLICABLE là PASS | SLI đẹp giả | Denominator applicability |
| Chỉ assert record FAIL | Một bug có thể fail vì lý do khác | Assert exact reason/path/count |
| Sinh golden từ output đang test | Oracle vòng tròn | Hand-authored/approved expected |
| Randomize test không lưu seed | Không tái hiện lỗi | Seed, generator version, shrink |
| Dùng pairwise cho mọi AND phức tạp | Có thể thiếu tổ hợp high-order | Decision table/MC/DC bổ sung |
| Chỉ báo line coverage | Không biết assertions yếu | Mutation score và semantic coverage |
| Nới rules để giảm FAIL | False acceptance tăng | Policy approval + risk analysis |
| Bỏ PENDING khỏi mọi bảng mà không ghi | Mất evidence quote | Lưu theo status, tách revenue |
| Cộng tất cả PASS vào PAID revenue | Overstate revenue | Status-specific consumer contract |
| Dùng double cho money | Precision/range bugs | NUMERIC/BigDecimal |
| Tự làm tròn 1.5 thành1 hoặc2 | Sai contract số lượng | Reject fractional |
| Reference lấy từ chính raw | Kiểm tra vòng tròn | Independent ledger |
| Reference timeout thành NOT_FOUND | Sai chủ thể lỗi | ERROR_EVALUATING |
| Chỉ xử lý một FAIL, xóa các lỗi khác | Owner thiếu hướng sửa | All-rule-results + primary priority |
| Không giữ nguồn/phiên bản | Không tái lập kết quả | Immutable raw, rule/reference versions |
| Chỉ test order_id trùng trong một batch | Bỏ cross-batch replay | Durable source-event ledger |
| Đổi schema/rule không chạy lại old gold | Regression âm thầm | Versioned golden suites |
| Checkpoint qua lỗi khi chưa có durable quarantine | Mất bản lỗi | Atomic disposition/checkpoint |
| Xem tỷ lệ FAIL của bộ test như tỷ lệ sản xuất | KPI bị hiểu sai | Population/grain rõ |
| Không kiểm timeouts/low-memory | Error evaluator bị coi business FAIL | Fault injection, technical retry |
| Tự công bố sau contract PASS | Thiếu source coverage/approval | Independent hard gates |
| Không bảo vệ CDE bằng critical gate | Điểm cao bù lỗi nguy hiểm | Fail closed for critical rules |

## 24. Bài tập thực hành có lời giải

### Bài tập A — Dấu bằng của qty

Domain qty là [1,10]. Hãy phân loại 0,1,10,11 khi mọi điều kiện khác đã chuẩn và total được tính tương ứng.

**Lời giải:** 0 và 11 **QTY_OUT_OF_RANGE**; 1 và 10 đạt **qty domain**. Để record PASS hoàn toàn cần các business fields và declared total cùng đúng.

### Bài tập B — Dấu bằng của giá tiền

Giá một đơn vị ∈[100,10000]. Giá 99,100,10000,10001 thuộc nhóm nào?

**Lời giải:** 99/10001 OUT_OF_RANGE; 100/10000 đạt domain. Test đúng biên giúp phát hiện nhầm `>` thay `>=` hoặc `<` thay `<=`.

### Bài tập C — Biên delay và trạng thái PAID

Các giá trị `-1,0,60,61` cho PAID.

**Lời giải:** -1 và 61 FAIL `PAID_DELAY_OUT_OF_RANGE`; 0 và 60 đạt range. Status phải PAID; không dùng test này để suy PENDING cho phép delay0.

### Bài tập D — Missing và explicit JSON null

T20 thiếu key paid_delay, T21 có `paid_delay_minutes:null`. Hai reason gì?

**Lời giải:** `MISSING_PAID_DELAY` và `PAID_DELAY_NULL`, khác nhau. SQL cần key existence hoặc helper trạng thái; Java cần phân biệt `get()==null` với `isNull()`.

### Bài tập E — Optional coupon

So sánh không có coupon_code với `coupon_code:null`.

**Lời giải:** Absent hợp lệ; JSON null bị `COUPON_NULL`. Optional nghĩa là key **có thể vắng**, không cho giá trị bất kỳ khi hiện diện.

### Bài tập F — Vì sao `"2"` không phải qty2?

T11 có `qty:"2"` và required numeric v1.

**Lời giải:** JSON string khác JSON number; `QTY_TYPE_INVALID`. Nếu cần chuyển đổi ở version mới, nguồn và consumer phải thống nhất semantics; không tự parse trong validator hiện tại.

### Bài tập G — PAID với SAVE50 ở đúng ngưỡng

T02 qty5, unit_price100, gross500, discount50, delay60. Total bao nhiêu?

**Lời giải:** \(gross=500\), discount50, payable=**450 VND**. Đúng gross threshold và delay max nên **PASS** nếu status/tier chuẩn.

### Bài tập H — SAVE50 ngay dưới ngưỡng

STANDARD PAID, qty1, price499, coupon SAVE50, discount50, total449.

**Lời giải:** `COUPON_MIN_GROSS_NOT_MET`, vì gross499 nhỏ hơn500. Tổng449 khớp arithmetic sau discount **không chứng minh** coupon hợp lệ.

### Bài tập I — SAVE50 ngay trên ngưỡng

STANDARD PAID, qty1, price501, SAVE50, discount50, total451, delay0.

**Lời giải:** PASS với hợp đồng v1; gross501 đủ ngưỡng, discount chính xác50, total451.

### Bài tập J — VIP10 và floor

VIP PAID, gross1001, coupon VIP10. Tính discount và payable.

**Lời giải:** `floor(1001/10)=100` VND, payable=**901 VND**. Nếu discount khai báo101 sẽ `DISCOUNT_MISMATCH`. Không dùng double để quyết định làm tròn.

### Bài tập K — VIP10 ở 999 và 1000

VIP PAID, gross lần lượt999 và1000; mọi trường khác điều chỉnh phù hợp.

**Lời giải:** Gross999 FAIL threshold; gross1000 PASS khi discount100, total900. Nếu dùng qty1, unit price999/1000 đều trong miền price.

### Bài tập L — Sai tier dù amount đúng

VIP PAID dùng SAVE50 với gross500, discount50, total450.

**Lời giải:** `COUPON_TIER_MISMATCH`. Internal amount reconciliation có thể đúng nhưng coupon không hợp lệ cho tier.

### Bài tập M — Sai status dù coupon đúng tier

CANCELLED STANDARD gross500 có coupon SAVE50, discount0, declared0 và không delay.

**Lời giải:** `COUPON_NOT_ALLOWED_FOR_STATUS` vì CANCELLED không cho coupon. Việc declared0 đúng cancellation amount không làm coupon hợp lệ.

### Bài tập N — PENDING có delay0

Một PENDING có `paid_delay_minutes:0`, còn các trường khác hợp lệ.

**Lời giải:** `UNEXPECTED_PAID_DELAY`. Điều kiện là **field phải absent**, không phải “bằng0 hoặc thiếu”.

### Bài tập O — PENDING không ghi doanh thu

T04 status PENDING, gross100, coupon absent, discount0, declared100, paid_delay absent.

**Lời giải:** Contract PASS nhưng **không** thuộc PAID revenue. Đó là quote/amount chờ thanh toán.

### Bài tập P — CANCELLED với gross dương

T05 qty2×price100=200, status CANCELLED, discount0, declared0, không coupon/delay.

**Lời giải:** PASS vì status CANCELLED yêu cầu payable0. Không được buộc declared=gross theo mọi trạng thái.

### Bài tập Q — Sai số tiền giảm

T29 gross500, SAVE50, khai discount49, declared451. Reason gì?

**Lời giải:** `DISCOUNT_MISMATCH`: hợp đồng yêu cầu discount50, dù 500−49=451 khớp declared. Coupon amount rule được kiểm tra trước total.

### Bài tập R — Sai declared total

T31 PAID no coupon gross100, discount0 nhưng declared99.

**Lời giải:** `TOTAL_MISMATCH`. Domain/combination đều đạt, arithmetic reconciliation cuối cùng sai.

### Bài tập S — Discount vượt gross

PAID không coupon, gross100, discount101 (dù domain discount cho đến100000).

**Lời giải:** `DISCOUNT_EXCEEDS_GROSS`, một **cross-field constraint** độc lập với numeric domain. Không tính negative payable để chấp nhận.

### Bài tập T — SQL UNKNOWN

Với qty SQL NULL, `NOT(qty BETWEEN 1 AND 10)` trả gì và `WHERE` xử lý sao?

**Lời giải:** Trả UNKNOWN/SQL NULL, `WHERE` không nhận row. Phải có explicit missing/null checks trước và không xem `NOT UNKNOWN` là TRUE.

### Bài tập U — Một record ba lỗi

PAID có qty JSON null, unit_price_vnd là string"100" và delay JSON null.

**Lời giải:** `QTY_NULL`, `PRICE_TYPE_INVALID`, `PAID_DELAY_NULL`. Gross/discount/tổng phụ thuộc là **NOT_EVALUABLE**, không tạo thêm lý do giả.

### Bài tập V — Đếm đúng fixture

32 cases, 6 PASS, 26 FAIL. Có thể nói pass rate production là 18,75% không?

**Lời giải:** **Không**. Đây là bộ golden chứa negative tests cố ý; 6/32=18,75% mô tả phân bố fixture, không đại diện production.

### Bài tập W — Tổng payable vs PAID revenue

Các PASS: 100,450,900,100(PENDING),0(CANCELLED),10000.

**Lời giải:** Tổng declared/quote accepted **11.550 VND**, tổng PAID only **11.450 VND**. Không tính PENDING100 thành tiền đã nhận.

### Bài tập X — FALSE PASS ở kiểm tra reason

T25 expected `COUPON_TIER_MISMATCH` nhưng implementation trả `TOTAL_MISMATCH` (record vẫn FAIL). Có coi gold đạt không?

**Lời giải:** **Không**. Exact golden assertion phải so decision, **reason code/path và số issues**. Validator có thể từ chối “đúng kết quả chung” nhưng do logic sai.

### Bài tập Y — Pairwise có đủ không?

Một rule cần PAID∧VIP∧VIP10∧gross≥1000∧discount đúng. Bộ pairwise đảm bảo điều gì?

**Lời giải:** Bao phủ **mọi cặp giá trị** theo thiết kế pairwise, không chắc chứa toàn tổ hợp năm điều kiện. Cần decision-table high-order cases/MC/DC hoặc property tests bổ sung.

### Bài tập Z — MC/DC ở hàm coupon riêng

Base SAVE50 PASS với A=statusPAID, B=tierSTANDARD, C=gross≥500, D=discount50. Làm sao kiểm tác dụng riêng của C?

**Lời giải:** Giữ A,B,D đúng; đổi gross từ500 xuống499 qua unit price hoặc qty phù hợp và cập nhật declared total để tránh total-rule độc lập. Kết luận coupon gate phải đổi PASS→FAIL vì C. Ở mức toàn record phải xử lý các phụ thuộc để tránh sai tuyên bố MC/DC.

### Bài tập AA — Mutation ngưỡng sai

Một lập trình viên đổi `delay<=60` thành `delay<60`. Test nào bắt?

**Lời giải:** T02 hoặc T06 có delay đúng60 và expected PASS. Mutation làm chúng FAIL. Test61 không phát hiện lỗi loại bỏ biên trên hợp lệ.

### Bài tập AB — Nới max qty làm T08 thành PASS?

Trong v2 max qty tăng từ10 lên20. T08 có qty11, price100, declared100.

**Lời giải:** T08 giờ đạt **domain qty**, nhưng gross=1100, declared100 ⇒ **TOTAL_MISMATCH**. Không được chỉ đổi expected thành PASS; muốn test PASS theo v2 phải đổi declared thành1100 và giữ business conditions khác hợp lệ.

### Bài tập AC — Reference timeout

Reference ledger HTTP503, order payload đủ và internal total đúng. Có được kết luận accuracy PASS không?

**Lời giải:** **Không**. Trạng thái `ERROR_EVALUATING` hoặc HOLD_EVIDENCE, retry kỹ thuật; không biến timeout thành REFERENCE_NOT_FOUND hoặc PASS.

### Bài tập AD — Duplicate source event

Source A gửi cùng event ID revision1 payload hash h1 hai lần; một lần khác hash h2.

**Lời giải:** Hai h1 là **identical replay** và không có second side effect; h2 cùng id/revision là **payload conflict** cần HOLD. Nếu revision2 được hợp đồng cho phép thì là sự kiện revision mới, không xử lý bằng `DISTINCT order_id`.

## 25. Golden tests, tiêu chí nghiệm thu và checklist

### 25.1. Test matrix cuối

| Nhóm | Vectors | Kỳ vọng |
|---|---|---|
| Required/root | T13,T15,T20, thêm root JSON null | Missing/ROOT_NOT_OBJECT |
| Explicit JSON null | T12,T14,T16,T17,T21 | Null-specific reason |
| Numeric type | T11, fractional qty1.5, price string | TYPE_INVALID, không cast |
| Qty boundaries | T01,T03,T07,T08 | [1,10] inclusive |
| Price boundaries | T01,T06,T09,T10 | [100,10000] inclusive |
| Delay boundaries | T01,T02,T06,T22, thêm -1 | [0,60] inclusive |
| Enum | T18,T19, thêm status null | INVALID/NULL đúng field |
| Coupon optional | T01,T16, thêm empty string | Absent PASS, null/empty FAIL |
| SAVE50 min gross | T02,T27, thêm gross499/501 | 499 FAIL; 500,501 PASS |
| VIP10 min gross | T03,T28, thêm gross999/1001 | 999 FAIL; 1000,1001 PASS |
| Tier combinations | T25,T26 | COUPON_TIER_MISMATCH |
| Status/coupon | T24, thêm PENDING coupon | COUPON_NOT_ALLOWED_FOR_STATUS |
| Status/delay | T20,T21,T22,T23,T04,T05 | Presence/absence/delay đúng |
| Exact discount | T29,T30, thêm ±1 VIP10 | DISCOUNT_MISMATCH |
| Discount vs gross | Bổ sung gross100 discount101 | DISCOUNT_EXCEEDS_GROSS |
| Declared reconciliation | T31,T32 | TOTAL_MISMATCH |
| No false rejection | T01–T06 | PASS chính xác |
| No false acceptance | T07–T32 | FAIL chính xác và đúng reason |
| Multiple failures | qty null, price string, delay null | Ba failures; total N/A |
| Reference unavailable | Service timeout/503 | ERROR_EVALUATING, không PASS |
| Reference missing final | Lookup thành công nhưng key vắng | HOLD_REFERENCE_NOT_FOUND |
| Exact golden regression | 32 fixtures | 32/32 exact matches |
| PAID-only revenue | T01–T06 subset | 4 PAID, 11.450 VND |
| All accepted quote/payable | T01–T06 | 6 PASS, 11.550 VND |
| Idempotent replay | Same source event/revision | No extra effect |
| Payload conflict | Same ID/revision, different hash | HOLD source conflict |
| Contract v2 regression | qty max10→20 | Recompute totals, version outputs |
| Raw parser failures | Malformed JSON, duplicate keys | Quarantine + raw, no silent loss |
| Historical correction | Approved source revision | Revalidate/restate with audit |
| Full rerun | Same data/rule/reference/cutoff | Same decisions and amounts |

### 25.2. Acceptance criteria của bài tập

Đánh giá kỹ thuật được coi là **readiness trong phạm vi demo** khi:

- Cả 32 fixtures parse được, không mất case ID.
- SQL và Java đều trả **6 PASS, 26 FAIL** và **exact reason trên 26 case âm**.
- T01–T06 không bị false rejection tại các biên.
- Missing khác JSON null, string không được ép thành number.
- T23 bị từ chối do paid-delay presence, không phải do delay=0 ngoài miền.
- T24–T28 fail đúng status/tier/threshold.
- T29–T30 fail discount, T31–T32 fail total.
- Accepted sum là **11.550 VND**; PAID-only sum **11.450 VND**.
- Multiple-failure case ghi cả ba lỗi, không tạo arithmetic failure giả.
- Gold assertions không chỉ là PASS/FAIL mà gồm reason và issue count.
- Người vận hành hiểu contract PASS **chưa** chứng minh source completeness hay independent accuracy.

Các điều kiện này là **kỳ vọng** để người học chạy trong môi trường phù hợp; viết lesson không đồng nghĩa đã chạy code/test thực tế.

### 25.3. Checklist trước production

- [ ] Source/data product, record grain, event IDs, cutoff và owner đã được xác định.
- [ ] Hợp đồng business/rule version và schema đã được phê duyệt.
- [ ] Có golden oracle độc lập với implementation và test fixture version.
- [ ] Có đủ missing, JSON null, SQL NULL, empty, invalid type và boundary cases.
- [ ] Numeric domain và dấu bằng inclusive/exclusive được ghi rõ.
- [ ] Dùng NUMERIC/BigDecimal và quy tắc làm tròn đã thống nhất.
- [ ] Ưu tiên parser/type checks trước khi cast/tính nghiệp vụ.
- [ ] Không tự coerce JSON string sang number hoặc null sang0.
- [ ] Applicability rule cho từng status rõ; NOT_APPLICABLE không bị coi là PASS.
- [ ] UNKNOWN, ERROR và FAIL được ghi riêng, không fail-open với CDE.
- [ ] Decision table bao phủ coupon/status/tier/min gross/discount.
- [ ] Có tests exact boundary ngưỡng discount và payment delay.
- [ ] Có cả tests chống false acceptance lẫn false rejection.
- [ ] Validator lưu all-rule-results, primary priority và JSONPath.
- [ ] Các rule phụ thuộc dữ kiện invalid được NOT_EVALUABLE, không tạo lỗi giả.
- [ ] Test suite có record/rule/combination coverage và golden exact match.
- [ ] Có property-based seeds/shrinking và metamorphic relations cho critical rules.
- [ ] Mutation tests đánh giá khả năng phát hiện off-by-one và bỏ ràng buộc.
- [ ] SQL và Java cùng dữ liệu test, semantics number/null và policy version.
- [ ] CI kiểm reference outage, parser error, timeout và quarantine failure.
- [ ] Source event replay/duplicate/conflict được test theo đúng key/revision.
- [ ] Checkpoint/quarantine/outbox giữ event lỗi bền vững, có idempotency.
- [ ] Accuracy quan trọng được đối soát với ledger độc lập có snapshot/as-of.
- [ ] Completeness theo source manifest/expected population, không chỉ observed.
- [ ] PAID revenue được tách khỏi PENDING quote/CANCELLED zero.
- [ ] SLI ghi đúng denominator, grain, applicable rules, severity và sample.
- [ ] Quarantine có source lineage, owner, reason, SLA và correction/replay path.
- [ ] Khi đổi rule cần contract v2, shadow regression, impact và restatement.
- [ ] Publication critical gates có approval, không bị score tổng bù trừ.
- [ ] Giám sát đủ **completeness, validity, accuracy, consistency, uniqueness và timeliness**.

## Ghi nhớ

- **Kiểm thử biên phải thử cả giá trị hợp lệ ngay ngưỡng**, không chỉ số sai: `qty=1/10`, `price=100/10000`, `delay=0/60`, gross coupon đúng 500/1000.
- **Thiếu field, explicit JSON null và giá trị 0 không đồng nghĩa.** SQL ba-valued logic khiến `NOT(condition)` không tự bắt NULL; cần rule riêng và trạng thái UNKNOWN/NOT_EVALUABLE cho các phép tính phụ thuộc.
- **Kiểm tra từng field không đủ để kiểm tra nghiệp vụ.** SAVE50 cần PAID∧STANDARD∧gross≥500∧discount50; VIP10 cần PAID∧VIP∧gross≥1000∧floor discount; PENDING/CANCELLED không cho coupon/paid delay.
- **Một golden test phải so đúng reason**, không chỉ record bị từ chối. Kết hợp boundary, decision tables, MC/DC, PBT, metamorphic và mutation để phát hiện false acceptance/false rejection.
- Với **32 test fixtures**, expected **6 PASS + 26 FAIL**; sáu đơn hợp lệ có **11.550 VND** total declared/quote nhưng chỉ **11.450 VND** PAID — hai mẫu số không được trộn.
- Để bảo vệ **DATA_QUALITY**, giữ raw, lineage, rule versions, reference evidence, checkpoint/quarantine, rollback/replay và publication gates; kiểm soát đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**.










