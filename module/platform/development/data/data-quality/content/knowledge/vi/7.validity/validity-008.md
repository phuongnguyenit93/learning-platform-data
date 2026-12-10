# Kiểm tra quan hệ điều kiện giữa các trường trong một bản ghi

## 1. Khi từng trường hợp lệ nhưng cả bản ghi vẫn sai

Một đơn hàng có thể có `payment_method = 'CARD'` đúng danh mục, `card_token = NULL` đúng kiểu cho phép null và `order_status = 'PAID'` đúng danh mục. Tuy nhiên, nếu quy trình thanh toán bằng thẻ **bắt buộc có mã token**, còn trạng thái `PAID` **bắt buộc có thời điểm thanh toán**, bản ghi đó không thể được coi là hợp lệ chỉ vì từng cột đúng schema.

Trong module **DATA_QUALITY**, *kiểm tra quan hệ điều kiện giữa các trường* (*cross-field conditional validation*) xác định **nếu một hoặc nhiều trường mang trạng thái A thì các trường khác phải thỏa điều kiện B**. Đây là một nhóm kiểm tra quan trọng trong chiều **tính hợp lệ (validity)**, đôi khi có phần giao với **tính nhất quán (consistency)**.

Các ví dụ thường gặp:

- **Bắt buộc có điều kiện:** nếu `payment_method = 'CARD'` thì `card_token` phải có nội dung.
- **Loại trừ có điều kiện:** nếu `fulfillment_method = 'PICKUP'` thì `pickup_store_id` phải có, còn `shipping_address_id` phải trống.
- **Quan hệ thời gian:** nếu `order_status = 'PAID'` thì `paid_at` không được sớm hơn `ordered_at`.
- **Quan hệ số học:** `0 ≤ discount_amount ≤ gross_amount` và `net_amount = gross_amount − discount_amount` theo contract.
- **Trạng thái và bằng chứng:** nếu `order_status = 'CANCELLED'` thì phải có `cancelled_at` và `cancellation_reason`.

Một quy tắc về quan hệ trong cùng bản ghi **không chứng minh** thông tin là chính xác so với thực tế. Ví dụ, `net_amount` bằng `gross_amount − discount_amount` chỉ chứng minh tính **nhất quán nội bộ**, không chứng minh số tiền khớp hóa đơn đã xác nhận. Ngoài validity/consistency, một hệ thống DATA_QUALITY còn cần đo **đầy đủ**, **chính xác**, **duy nhất** và **kịp thời** ở những cấp thích hợp.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Dịch yêu cầu “nếu … thì …” thành các quy tắc kiểm tra có điều kiện áp dụng rõ ràng.
2. Phân biệt **trường không áp dụng**, **trường bắt buộc nhưng thiếu** và **không đủ bằng chứng để đánh giá**.
3. Thiết kế ràng buộc **required-if**, **forbidden-if**, **exactly-one-of**, **state-dependent** và **cross-field range**.
4. Viết PostgreSQL và Java 17 để thực thi các quy tắc trên cùng một tập dữ liệu.
5. Đo tỷ lệ vi phạm và độ bao phủ theo mẫu số đúng, phát hiện biến động, ghi bằng chứng và đưa kết quả vào quality gate.

## 2. Xác định đơn vị kiểm tra và hợp đồng nghiệp vụ

Ví dụ xuyên suốt là bảng `staging_orders`. Mỗi dòng là **một đơn hàng trong snapshot của một batch**, với `ingest_row_id` là khóa kỹ thuật riêng cho từng dòng đã nhận. Một bản ghi chứa:

| Cột | Kiểu PostgreSQL minh họa | Ý nghĩa |
|---|---|---|
| `batch_id`, `ingest_row_id` | `text` | Đợt nhận và ID kỹ thuật để truy vết từng bản ghi. |
| `payment_method` | `text` | `CARD`, `BANK_TRANSFER` hoặc `COD`. |
| `card_token` | `text` | Token thanh toán thẻ; không lưu số thẻ thô trong bài học. |
| `transfer_reference` | `text` | Mã tham chiếu chuyển khoản. |
| `fulfillment_method` | `text` | `DELIVERY` hoặc `PICKUP`. |
| `shipping_address_id` | `text` | Tham chiếu đến địa chỉ giao hàng. |
| `pickup_store_id` | `text` | Mã cửa hàng nhận hàng. |
| `order_status` | `text` | `NEW`, `PAID`, `FULFILLED` hoặc `CANCELLED`. |
| `ordered_at` | `timestamptz` | Thời điểm đặt hàng. |
| `paid_at` | `timestamptz` | Thời điểm xác nhận thanh toán. |
| `cancelled_at` | `timestamptz` | Thời điểm hủy đơn. |
| `cancellation_reason` | `text` | Lý do hủy. |
| `gross_amount`, `discount_amount`, `net_amount` | `numeric` | Tổng trước giảm giá, phần giảm và số tiền sau giảm. |

**Giả định chỉ cho bài tập:** thanh toán thẻ cần token; chuyển khoản cần mã tham chiếu; `COD` không cần hai thông tin đó. Giao tận nơi cần *duy nhất* địa chỉ giao; nhận tại cửa hàng cần *duy nhất* mã cửa hàng. Đơn `PAID` cần thời điểm thanh toán không trước ngày đặt; đơn `CANCELLED` cần thời gian hủy và lý do. Giá trị tiền là giao dịch bán thông thường (không tính hoàn tiền, thuế hoặc phí vận chuyển trong công thức ví dụ); `net_amount = gross_amount − discount_amount`. Đây là **hợp đồng giả định**, không phải chính sách áp dụng mặc định cho mọi doanh nghiệp.

Điều quan trọng là **không suy ra điều kiện nghiệp vụ từ tên cột**. `card_token` có thể là thông tin của một lần thử thanh toán chứ không phải bằng chứng đã thu tiền; `order_status` có thể là trạng thái giao hàng ở hệ thống khác. Chỉ data owner mới xác nhận quy tắc áp dụng cho dataset nào, thời điểm nào và ngoại lệ nào.

## 3. Năm mẫu quan hệ điều kiện thường gặp

### 3.1. Required-if: nếu A thì B phải hiện diện

**Quy tắc:** `payment_method = CARD ⇒ card_token có nội dung`.

| Dòng | payment_method | card_token | Đánh giá rule token |
|---|---|---|---|
| 1 | `CARD` | `tok_abc` | `PASS` |
| 2 | `CARD` | `NULL` | `FAIL` |
| 3 | `COD` | `NULL` | `NOT_APPLICABLE` |
| 4 | `UNKNOWN` | `tok_abc` | `NOT_EVALUATED`; đồng thời rule danh mục phương thức thanh toán `FAIL` |

Không nên viết “`card_token IS NOT NULL`” cho tất cả đơn, vì `COD` không yêu cầu token. Cũng không nên coi `COD` là **đạt quy tắc thẻ**: đúng nghĩa là quy tắc đó **không áp dụng**.

### 3.2. Forbidden-if và exactly-one-of

**Quy tắc:** nếu `fulfillment_method = DELIVERY` thì phải có `shipping_address_id` và **không được có** `pickup_store_id`; nếu `PICKUP` thì ngược lại.

Điều này gồm hai ý:

- **Bắt buộc:** ít nhất một thông tin định tuyến theo loại giao/nhận phải có.
- **Loại trừ:** không giữ đồng thời cả hai thông tin khi contract khẳng định chỉ có **một** hình thức thực hiện đơn.

Hai cột cùng không có giá trị hoặc cả hai cùng có giá trị đều làm bản ghi **FAIL** theo contract mẫu. Tuy nhiên, nếu nghiệp vụ cho phép “đổi từ giao hàng sang lấy tại cửa hàng” và lưu địa chỉ cũ vì mục đích lịch sử, cần tách **địa chỉ hiện hành** khỏi **lịch sử thay đổi** trước khi áp rule này.

### 3.3. State-dependent: trạng thái quyết định trường bắt buộc

**Quy tắc:** khi `order_status = PAID`, `paid_at` phải có giá trị và `paid_at ≥ ordered_at`. Với `NEW`, `FULFILLED` hoặc `CANCELLED`, quy tắc **chỉ dành cho trạng thái PAID** là `NOT_APPLICABLE`; không có nghĩa các trạng thái đó tự động hợp lệ về thanh toán.

Nếu `order_status` chứa giá trị ngoài danh mục, một rule **domain của order_status** phải trả `FAIL`. Rule phụ thuộc trạng thái nên là `NOT_EVALUATED` vì không thể khẳng định nhánh điều kiện nào đúng. Nếu `ordered_at` là một dữ liệu bắt buộc nhưng bị thiếu, cần một rule completeness riêng; quan hệ `paid_at ≥ ordered_at` không thể đánh giá đáng tin và được đánh dấu `NOT_EVALUATED`.

### 3.4. Multi-field implication: nhiều hậu điều kiện

**Quy tắc:** khi `order_status = CANCELLED`, phải có `cancelled_at`, `cancellation_reason`, và `cancelled_at ≥ ordered_at`. Đây là **phép hội** các điều kiện, không phải chỉ kiểm tra có lý do hủy.

Nên tách các mã lỗi con: `MISSING_CANCELLED_AT`, `MISSING_CANCEL_REASON`, `CANCELLATION_BEFORE_ORDER`. Có thể giữ một `rule_id` với nhiều `reason_code`, hoặc chia thành nhiều rule nếu cần kiểm soát ngưỡng và owner riêng. Khi đếm tỷ lệ lượt kiểm tra thất bại, phải thống nhất mỗi **rule** cho một dòng có **một kết quả cuối**; ba reason code không tự trở thành ba lượt nếu đó là một rule.

### 3.5. Quan hệ số học giữa các trường

**Quy tắc:** `gross_amount ≥ 0`, `0 ≤ discount_amount ≤ gross_amount`, và `net_amount = gross_amount − discount_amount`.

Nên chia thành:

1. `DQ-AMOUNT-RANGE`: mức giảm giá nằm trong tổng tiền trước giảm, tổng không âm.
2. `DQ-AMOUNT-CONS`: số tiền sau giảm khớp công thức.

Đây là quan hệ **miền nghiệp vụ và nhất quán nội bộ**, không phải xác minh accuracy. Nếu `gross_amount` bị thiếu, bản thân sự thiếu đó phải có rule completeness; các phép so sánh cần đánh dấu **chưa đánh giá** nếu thiếu tiền đề bắt buộc, thay vì để SQL `NULL` lặng lẽ thành kết quả đạt.

## 4. Logic điều kiện không giống điều kiện lọc dữ liệu

Trong logic mệnh đề, `A ⇒ B` thường được viết tương đương `NOT A OR B`. Tuy nhiên, hệ thống kiểm tra chất lượng cần phân biệt **vì sao** một dòng không bị đánh trượt.

| Tiền đề A | Hậu điều kiện B | Kết quả nghiệp vụ nên ghi |
|---|---|---|
| Xác định là đúng | Đúng | `PASS` |
| Xác định là đúng | Sai hoặc thiếu trường bắt buộc | `FAIL` |
| Xác định là sai vì thuộc nhánh hợp lệ khác | Không cần kiểm tra B | `NOT_APPLICABLE` |
| Không xác định được vì A thiếu/sai danh mục | Không đủ cơ sở chọn nhánh | `NOT_EVALUATED`; quy tắc tiền đề báo lỗi riêng |
| A đúng, nhưng một tiền đề đo lường khác bị thiếu (ví dụ `ordered_at`) | Không thể đánh giá quan hệ | `NOT_EVALUATED`; completeness của trường tiền đề báo lỗi riêng |

**Phân biệt then chốt:**

- `NOT_APPLICABLE`: rule **không bắt buộc** trên đối tượng này theo contract.
- `NOT_EVALUATED`: rule **chưa có kết quả đáng tin** vì không xác định được nhánh hoặc thiếu hạ tầng/đầu vào cần thiết.
- `FAIL`: rule **thực sự áp dụng và có bằng chứng vi phạm**, kể cả trường được yêu cầu có nội dung nhưng bị `NULL` hoặc trắng.

Trong PostgreSQL, biểu thức `NULL = 'CARD'` cho kết quả **UNKNOWN**, không phải false. Điều kiện `WHERE payment_method = 'CARD'` sẽ bỏ các dòng có `NULL`; nếu chỉ đếm các dòng còn lại, báo cáo sẽ bỏ sót lỗi của **trường quyết định nhánh**. Một ràng buộc SQL `CHECK` cũng có thể cho phép giá trị **UNKNOWN** đi qua; vì vậy cần thêm `NOT NULL`/các `CHECK` nguyên tử, hoặc viết điều kiện phủ đủ các trường hợp `NULL`. Không giả định `CHECK(payment_method <> 'CARD' OR card_token IS NOT NULL)` đủ để kiểm tra toàn bộ bản ghi nếu chính `payment_method` có thể null.

## 5. Chuẩn hóa giá trị và cách xử lý NULL

Mỗi trường liên quan quy tắc phải có định nghĩa “có nội dung” rõ ràng. Với các ID text của ví dụ, `NULL`, chuỗi rỗng `''` hoặc chỉ dấu cách ASCII được coi là thiếu; có thể dùng:

```sql
NULLIF(BTRIM(card_token), '') IS NOT NULL
```

`BTRIM` mặc định của PostgreSQL chủ yếu loại dấu cách `U+0020` ở biên; không nên mặc nhiên coi nó xử lý đủ tab, NBSP và mọi khoảng trắng Unicode. Java `String.isBlank()` dùng quy ước Unicode khác. Để SQL và Java đồng nhất, hãy chọn **chính sách chuẩn hóa** (ASCII-only hay Unicode cụ thể) rồi kiểm thử trên cùng tập dữ liệu đối chứng.

**Không tự động coi `'0'`, `false` hoặc `'N/A'` là thiếu** nếu hợp đồng trường đó chưa quy định. Các trường `cancellation_reason` có thể dùng `'N/A'` như placeholder; `card_token` cần chính sách bảo mật và không lưu dữ liệu thanh toán nhạy cảm thô. Việc kiểm tra hiện diện không thay thế việc xác minh token thật sự hợp lệ tại đơn vị thanh toán.

## 6. Thiết kế rule catalog có điều kiện áp dụng

Một đặc tả triển khai được cần có đầy đủ **scope, điều kiện áp dụng, tiền đề, hậu điều kiện, kết quả khi không áp dụng, mức nghiêm trọng và hành động**:

| Rule ID | Áp dụng khi | Hậu điều kiện | Mức độ và phản ứng minh họa |
|---|---|---|---|
| `DQ-PAY-DOMAIN` | Mọi đơn | `payment_method IN (CARD, BANK_TRANSFER, COD)` | `critical`; cách ly dòng không nhận diện. |
| `DQ-PAY-CARD` | `payment_method = CARD` | `card_token` có nội dung. | `critical`; không công bố đơn thiếu bằng chứng thanh toán theo contract. |
| `DQ-PAY-TRANSFER` | `payment_method = BANK_TRANSFER` | `transfer_reference` có nội dung. | `critical`; đưa vào queue đối soát. |
| `DQ-FULFILL-DOMAIN` | Mọi đơn | `fulfillment_method IN (DELIVERY, PICKUP)` | `high`; báo lỗi loại hình. |
| `DQ-FULFILL-LOCATOR` | Loại hình hợp lệ | Có đúng thông tin địa chỉ/cửa hàng của nhánh hiện hành. | `high`; chặn xử lý giao/nhận cho dòng lỗi. |
| `DQ-STATUS-DOMAIN` | Mọi đơn | Trạng thái thuộc danh mục. | `critical`; không suy đoán nhánh thời gian. |
| `DQ-PAID-TIME` | `order_status = PAID` | `paid_at` có và không trước `ordered_at`. | `high`; yêu cầu kiểm tra nguồn sự kiện. |
| `DQ-CANCEL-INFO` | `order_status = CANCELLED` | Có lý do, thời điểm hủy và trình tự đúng. | `high`; điều tra nghiệp vụ. |
| `DQ-AMOUNT-RANGE` | Bản ghi có đủ số tiền đầu vào | `gross ≥ 0`, `0 ≤ discount ≤ gross`. | `high`; không tính doanh thu từ dòng sai. |
| `DQ-AMOUNT-CONS` | Bản ghi có đủ các khoản tiền | `net = gross − discount`. | `high`; đối soát nguồn tính toán. |

**Ví dụ một quy tắc dạng đặc tả, không phải cấu hình tự động thực thi:**

```yaml
rule_id: DQ-PAY-CARD
rule_version: "1.0.0"
dataset: staging_orders
scope: record
grain: "một đơn trong snapshot batch"
prerequisite: "payment_method thuộc CARD / BANK_TRANSFER / COD"
applicable_when: "payment_method = 'CARD'"
assertion: "card_token có nội dung theo chính sách chuẩn hóa"
on_not_applicable: NOT_APPLICABLE
on_unknown_prerequisite: NOT_EVALUATED
on_failure: quarantine_record
dimension: validity
severity: critical
owner: "Đội nghiệp vụ thanh toán"
metrics:
  numerator: "số lượt FAIL của rule trên các đơn CARD"
  denominator: "số lượt PASS + FAIL của rule trên các đơn CARD"
evidence:
  - batch_id
  - ingest_row_id
  - rule_id
  - rule_version
  - reason_code
```

Nếu hai nguồn `WEB` và `PARTNER` sử dụng từ điển payment method khác nhau, cần ánh xạ sang **mã canonical được phê duyệt** trước khi chạy rule; không làm điều đó bằng cách đoán dựa trên giá trị có vẻ giống nhau. Mỗi lần sửa điều kiện phải tăng `rule_version` và lưu mốc áp dụng để so sánh lịch sử.

## 7. PostgreSQL: thực thi các quy tắc quan hệ theo từng dòng

Trong bảng `staging_orders` của mục 2, giả định các trường ID text đã lưu đúng kiểu và các thời điểm đều là `timestamptz`. Truy vấn bên dưới lấy một batch, gắn một kết quả cuối cho mỗi cặp `(ingest_row_id, rule_id)`. Tham số `:batch_id` do scheduler/bộ kết nối SQL cung cấp, không phải biến SQL được định nghĩa sẵn.

```sql
WITH scoped AS (
    SELECT *
    FROM staging_orders
    WHERE batch_id = :batch_id
),
checks AS (
    SELECT
        s.batch_id, s.ingest_row_id,
        s.payment_method, s.fulfillment_method, s.order_status,
        CASE
            WHEN payment_method IN ('CARD', 'BANK_TRANSFER', 'COD')
                THEN 'PASS' ELSE 'FAIL'
        END AS payment_domain,
        CASE
            WHEN payment_method = 'CARD' THEN
                CASE WHEN NULLIF(BTRIM(card_token), '') IS NOT NULL
                     THEN 'PASS' ELSE 'FAIL' END
            WHEN payment_method IN ('BANK_TRANSFER', 'COD')
                THEN 'NOT_APPLICABLE'
            ELSE 'NOT_EVALUATED'
        END AS card_required,
        CASE
            WHEN payment_method = 'BANK_TRANSFER' THEN
                CASE
                    WHEN NULLIF(BTRIM(transfer_reference), '') IS NOT NULL
                    THEN 'PASS' ELSE 'FAIL'
                END
            WHEN payment_method IN ('CARD', 'COD')
                THEN 'NOT_APPLICABLE'
            ELSE 'NOT_EVALUATED'
        END AS transfer_required,
        CASE
            WHEN fulfillment_method IN ('DELIVERY', 'PICKUP')
                THEN 'PASS' ELSE 'FAIL'
        END AS fulfillment_domain,
        CASE
            WHEN fulfillment_method = 'DELIVERY' THEN
                CASE
                    WHEN NULLIF(BTRIM(shipping_address_id), '') IS NOT NULL
                     AND NULLIF(BTRIM(pickup_store_id), '') IS NULL
                    THEN 'PASS' ELSE 'FAIL'
                END
            WHEN fulfillment_method = 'PICKUP' THEN
                CASE
                    WHEN NULLIF(BTRIM(pickup_store_id), '') IS NOT NULL
                     AND NULLIF(BTRIM(shipping_address_id), '') IS NULL
                    THEN 'PASS' ELSE 'FAIL'
                END
            ELSE 'NOT_EVALUATED'
        END AS fulfillment_locator,
        CASE
            WHEN order_status IN ('NEW', 'PAID', 'FULFILLED', 'CANCELLED')
                THEN 'PASS' ELSE 'FAIL'
        END AS status_domain,
        CASE
            WHEN order_status = 'PAID' THEN
                CASE
                    WHEN ordered_at IS NULL THEN 'NOT_EVALUATED'
                    WHEN paid_at IS NOT NULL AND paid_at >= ordered_at
                        THEN 'PASS'
                    ELSE 'FAIL'
                END
            WHEN order_status IN ('NEW', 'FULFILLED', 'CANCELLED')
                THEN 'NOT_APPLICABLE'
            ELSE 'NOT_EVALUATED'
        END AS paid_time,
        CASE
            WHEN order_status = 'CANCELLED' THEN
                CASE
                    WHEN ordered_at IS NULL THEN 'NOT_EVALUATED'
                    WHEN cancelled_at IS NOT NULL
                     AND cancelled_at >= ordered_at
                     AND NULLIF(BTRIM(cancellation_reason), '') IS NOT NULL
                        THEN 'PASS'
                    ELSE 'FAIL'
                END
            WHEN order_status IN ('NEW', 'PAID', 'FULFILLED')
                THEN 'NOT_APPLICABLE'
            ELSE 'NOT_EVALUATED'
        END AS cancellation_info,
        CASE
            WHEN gross_amount IS NULL OR discount_amount IS NULL
                THEN 'NOT_EVALUATED'
            WHEN gross_amount >= 0
             AND discount_amount >= 0
             AND discount_amount <= gross_amount THEN 'PASS'
            ELSE 'FAIL'
        END AS discount_range,
        CASE
            WHEN gross_amount IS NULL OR discount_amount IS NULL
                 OR net_amount IS NULL THEN 'NOT_EVALUATED'
            WHEN net_amount = gross_amount - discount_amount
                THEN 'PASS'
            ELSE 'FAIL'
        END AS amount_consistency
    FROM scoped AS s
)
SELECT
    c.batch_id, c.ingest_row_id, x.rule_id,
    '1.0.0' AS rule_version, x.outcome
FROM checks AS c
CROSS JOIN LATERAL (
    VALUES
        ('DQ-PAY-DOMAIN', c.payment_domain),
        ('DQ-PAY-CARD', c.card_required),
        ('DQ-PAY-TRANSFER', c.transfer_required),
        ('DQ-FULFILL-DOMAIN', c.fulfillment_domain),
        ('DQ-FULFILL-LOCATOR', c.fulfillment_locator),
        ('DQ-STATUS-DOMAIN', c.status_domain),
        ('DQ-PAID-TIME', c.paid_time),
        ('DQ-CANCEL-INFO', c.cancellation_info),
        ('DQ-AMOUNT-RANGE', c.discount_range),
        ('DQ-AMOUNT-CONS', c.amount_consistency)
) AS x(rule_id, outcome)
ORDER BY c.ingest_row_id, x.rule_id;
```

### Giải thích các quyết định trong SQL

1. Các quy tắc **domain của trường quyết định nhánh** chạy trên mọi dòng. Nếu `payment_method = NULL`, `payment_domain = FAIL`, trong khi hai quy tắc phụ thuộc là `NOT_EVALUATED`, không phải `PASS`.
2. Với `CARD`, `card_token` null hoặc toàn dấu cách là `FAIL`; với `COD`, quy tắc token thẻ là `NOT_APPLICABLE`. Không dùng mẫu số toàn bộ đơn cho tỷ lệ đạt riêng quy tắc token thẻ.
3. Với `DELIVERY`, cần địa chỉ giao và không có mã cửa hàng nhận. Nếu cả hai trường cùng có giá trị, quy tắc `DQ-FULFILL-LOCATOR` trả `FAIL` theo contract bài học.
4. Nếu `ordered_at` bị thiếu, rule quan hệ với `paid_at/cancelled_at` là `NOT_EVALUATED`, và phải có **rule completeness của `ordered_at`** phát hiện lỗi đầu vào; không chứng nhận quan hệ thời gian là đạt.
5. Hai rule về số tiền chỉ đánh giá khi đủ trường cần thiết. **Thiếu tiền** phải có rule completeness riêng; không tự tính số null bằng 0. Với `numeric` đã chuẩn hóa và contract công thức chính xác theo đơn vị tiền, so sánh bằng `=` là phù hợp; nếu contract có thuế, phí, tiền tệ hay quy tắc làm tròn khác, phải điều chỉnh công thức và tolerance có kiểm soát.

Đây là **kiểm tra trong một bản ghi**; nó không kiểm tra khóa đơn trùng giữa các bản ghi, khớp số tiền với hóa đơn bên ngoài, hay SLA công bố dữ liệu. Các phép kiểm tra đó cần rule cấp tập hoặc nguồn tham chiếu riêng.

## 8. Ví dụ: SQL kiểm tra điều kiện theo danh sách ngoại lệ

Một yêu cầu dễ gây hiểu sai là: “Nếu đơn thanh toán bằng thẻ **đã thanh toán thành công** thì phải có token và thời gian thanh toán.” Nó khác với rule ở mục 7, vốn yêu cầu token với **mọi đơn chọn phương thức CARD**, bất kể trạng thái.

Trước khi đổi rule phải chốt phạm vi thật:

- `payment_method = CARD` và `order_status = PAID` mới yêu cầu đồng thời `card_token` và `paid_at`?
- `order_status = FULFILLED` có thể là COD chưa thu tiền hay không?
- Nếu `payment_method` sai danh mục, rule cần trả `NOT_EVALUATED` hay đánh `FAIL` ngay?
- Nếu nguồn thực hiện thanh toán nhiều lần, token phải thuộc **lần thanh toán hiện hành** hay chỉ cần một token lịch sử?

Đối với rule có hai tiền đề hợp lệ, SQL nên viết rõ **mỗi nhánh**:

```sql
SELECT
    ingest_row_id,
    CASE
        WHEN payment_method NOT IN ('CARD', 'BANK_TRANSFER', 'COD')
             OR payment_method IS NULL
             OR order_status NOT IN ('NEW', 'PAID', 'FULFILLED', 'CANCELLED')
             OR order_status IS NULL
            THEN 'NOT_EVALUATED'
        WHEN payment_method = 'CARD' AND order_status = 'PAID'
            THEN CASE
                WHEN NULLIF(BTRIM(card_token), '') IS NOT NULL
                 AND paid_at IS NOT NULL
                THEN 'PASS' ELSE 'FAIL'
            END
        ELSE 'NOT_APPLICABLE'
    END AS card_paid_fields_status
FROM staging_orders
WHERE batch_id = :batch_id;
```

Ví dụ trên minh họa cách đánh giá nhiều tiền đề có thể thay đổi tập áp dụng. **Không triển khai đồng thời hai phiên bản logic khác nhau dưới cùng một `rule_id/rule_version`**. Quy tắc phải được data owner xác nhận, có phiên bản, và kiểm thử ngược trên các bản ghi lịch sử để tránh biến lỗi có thật thành `NOT_APPLICABLE`.

## 9. Java 17: biểu diễn các quy tắc tương đương

Java phù hợp khi cần kiểm tra ngay trong ingestion API/message. Ví dụ dưới đây dùng các `record` đã được parse sang `Instant` và `BigDecimal`; không ép một chuỗi timestamp sai thành “bây giờ” hoặc số tiền sai thành 0. Để thống nhất với SQL của bài, `present` chỉ loại **space ASCII ở biên**; dữ liệu thực tế có thể cần chính sách whitespace Unicode rộng hơn và bộ kiểm thử SQL/Java chung.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class CrossFieldOrderValidator {
    public enum Status { PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED }

    public record Order(
        String rowKey,
        String paymentMethod, String cardToken, String transferReference,
        String fulfillmentMethod, String shippingAddressId,
        String pickupStoreId,
        String orderStatus, Instant orderedAt, Instant paidAt,
        Instant cancelledAt, String cancellationReason,
        BigDecimal grossAmount, BigDecimal discountAmount,
        BigDecimal netAmount
    ) {}

    public record Result(
        String rowKey, String ruleId, Status status, String reasonCode
    ) {}

    private static boolean present(String text) {
        if (text == null) return false;
        int left = 0;
        int right = text.length();
        while (left < right && text.charAt(left) == ' ') left++;
        while (right > left && text.charAt(right - 1) == ' ') right--;
        return left < right;
    }

    private static void add(
        List<Result> out, Order row, String id,
        Status status, String reason
    ) {
        out.add(new Result(row.rowKey(), id, status, reason));
    }

    public static List<Result> evaluate(Order row) {
        List<Result> out = new ArrayList<>();

        boolean methodKnown = "CARD".equals(row.paymentMethod())
            || "BANK_TRANSFER".equals(row.paymentMethod())
            || "COD".equals(row.paymentMethod());
        add(out, row, "DQ-PAY-DOMAIN",
            methodKnown ? Status.PASS : Status.FAIL,
            methodKnown ? "OK" : "INVALID_PAYMENT_METHOD");

        if ("CARD".equals(row.paymentMethod())) {
            boolean ok = present(row.cardToken());
            add(out, row, "DQ-PAY-CARD",
                ok ? Status.PASS : Status.FAIL,
                ok ? "OK" : "MISSING_CARD_TOKEN");
        } else {
            add(out, row, "DQ-PAY-CARD",
                methodKnown ? Status.NOT_APPLICABLE : Status.NOT_EVALUATED,
                methodKnown ? "OTHER_PAYMENT_METHOD"
                            : "UNKNOWN_PAYMENT_METHOD");
        }

        if ("BANK_TRANSFER".equals(row.paymentMethod())) {
            boolean ok = present(row.transferReference());
            add(out, row, "DQ-PAY-TRANSFER",
                ok ? Status.PASS : Status.FAIL,
                ok ? "OK" : "MISSING_TRANSFER_REFERENCE");
        } else {
            add(out, row, "DQ-PAY-TRANSFER",
                methodKnown ? Status.NOT_APPLICABLE : Status.NOT_EVALUATED,
                methodKnown ? "OTHER_PAYMENT_METHOD"
                            : "UNKNOWN_PAYMENT_METHOD");
        }

        boolean fulfillmentKnown = "DELIVERY".equals(row.fulfillmentMethod())
            || "PICKUP".equals(row.fulfillmentMethod());
        add(out, row, "DQ-FULFILL-DOMAIN",
            fulfillmentKnown ? Status.PASS : Status.FAIL,
            fulfillmentKnown ? "OK" : "INVALID_FULFILLMENT_METHOD");

        if (fulfillmentKnown) {
            boolean delivery = "DELIVERY".equals(row.fulfillmentMethod());
            boolean locatorValid = delivery
                ? present(row.shippingAddressId())
                    && !present(row.pickupStoreId())
                : present(row.pickupStoreId())
                    && !present(row.shippingAddressId());
            add(out, row, "DQ-FULFILL-LOCATOR",
                locatorValid ? Status.PASS : Status.FAIL,
                locatorValid ? "OK" : "INVALID_FULFILLMENT_LOCATOR");
        } else {
            add(out, row, "DQ-FULFILL-LOCATOR",
                Status.NOT_EVALUATED, "UNKNOWN_FULFILLMENT_METHOD");
        }

        boolean statusKnown = "NEW".equals(row.orderStatus())
            || "PAID".equals(row.orderStatus())
            || "FULFILLED".equals(row.orderStatus())
            || "CANCELLED".equals(row.orderStatus());
        add(out, row, "DQ-STATUS-DOMAIN",
            statusKnown ? Status.PASS : Status.FAIL,
            statusKnown ? "OK" : "INVALID_ORDER_STATUS");

        if ("PAID".equals(row.orderStatus())) {
            if (row.orderedAt() == null) {
                add(out, row, "DQ-PAID-TIME", Status.NOT_EVALUATED,
                    "MISSING_ORDERED_AT");
            } else {
                boolean ok = row.paidAt() != null
                    && !row.paidAt().isBefore(row.orderedAt());
                add(out, row, "DQ-PAID-TIME",
                    ok ? Status.PASS : Status.FAIL,
                    ok ? "OK" : "MISSING_OR_EARLY_PAID_AT");
            }
        } else {
            add(out, row, "DQ-PAID-TIME",
                statusKnown ? Status.NOT_APPLICABLE : Status.NOT_EVALUATED,
                statusKnown ? "OTHER_ORDER_STATUS" : "UNKNOWN_ORDER_STATUS");
        }

        if ("CANCELLED".equals(row.orderStatus())) {
            if (row.orderedAt() == null) {
                add(out, row, "DQ-CANCEL-INFO", Status.NOT_EVALUATED,
                    "MISSING_ORDERED_AT");
            } else {
                boolean ok = row.cancelledAt() != null
                    && !row.cancelledAt().isBefore(row.orderedAt())
                    && present(row.cancellationReason());
                add(out, row, "DQ-CANCEL-INFO",
                    ok ? Status.PASS : Status.FAIL,
                    ok ? "OK" : "INVALID_CANCELLATION_INFO");
            }
        } else {
            add(out, row, "DQ-CANCEL-INFO",
                statusKnown ? Status.NOT_APPLICABLE : Status.NOT_EVALUATED,
                statusKnown ? "OTHER_ORDER_STATUS" : "UNKNOWN_ORDER_STATUS");
        }

        if (row.grossAmount() == null || row.discountAmount() == null) {
            add(out, row, "DQ-AMOUNT-RANGE", Status.NOT_EVALUATED,
                "MISSING_AMOUNT_PRECONDITION");
        } else {
            boolean ok = row.grossAmount().signum() >= 0
                && row.discountAmount().signum() >= 0
                && row.discountAmount().compareTo(row.grossAmount()) <= 0;
            add(out, row, "DQ-AMOUNT-RANGE",
                ok ? Status.PASS : Status.FAIL,
                ok ? "OK" : "DISCOUNT_OUTSIDE_GROSS");
        }

        if (row.grossAmount() == null || row.discountAmount() == null
                || row.netAmount() == null) {
            add(out, row, "DQ-AMOUNT-CONS", Status.NOT_EVALUATED,
                "MISSING_AMOUNT_PRECONDITION");
        } else {
            BigDecimal expected = row.grossAmount().subtract(
                row.discountAmount());
            boolean ok = row.netAmount().compareTo(expected) == 0;
            add(out, row, "DQ-AMOUNT-CONS",
                ok ? Status.PASS : Status.FAIL,
                ok ? "OK" : "NET_AMOUNT_MISMATCH");
        }
        return List.copyOf(out);
    }
}
```

**Đọc kết quả đúng:**

- Java dùng `"CARD".equals(...)` thay vì gọi `row.paymentMethod().equals(...)` để không phát sinh `NullPointerException` khi dữ liệu nguồn thiếu.
- `BigDecimal.compareTo(...)` so sánh **giá trị số**, vì `BigDecimal.equals(...)` còn phụ thuộc scale; `10.0` và `10.00` nên tương đương trong rule tiền nếu hợp đồng cho phép. Việc làm tròn và tiền tệ phải được quyết định **trước** bước đánh giá.
- `Instant` biểu diễn thời điểm tuyệt đối. Nếu nguồn chỉ cung cấp giờ địa phương, bước parse phải có chính sách múi giờ và không tự đoán offset.
- Các rule theo một dòng không xử lý hết validation của dataset: cần kiểm tra uniqueness theo khóa nghiệp vụ, completeness của batch, nguồn tham chiếu cho accuracy và freshness bảng công bố riêng.

Nếu pipeline nhận dữ liệu dưới dạng text chưa parse, phải chạy kiểm tra **kiểu và chuyển đổi an toàn** trước. Khi việc parse timestamp hoặc tiền thất bại, giữ `raw_value` và `reason_code`; không mặc định `0` hoặc thời gian hiện tại, vì việc đó có thể làm một quan hệ sai được đánh dấu `PASS`.

## 10. Đo lường: mẫu số của rule có điều kiện

Đối với rule “đơn CARD phải có token”, **tập đủ điều kiện** là các dòng có `payment_method = CARD` và đã xác minh được nhánh. Chỉ số:

\[
\text{Card Token Pass Rate}(\%) =
100 \times \frac{\text{số đơn CARD đạt điều kiện token}}
{\text{số đơn CARD đã được đánh giá}}
\]

Các dòng `COD` và `BANK_TRANSFER` không nằm trong mẫu số token CARD; những dòng có `payment_method` sai hoặc thiếu cần được tính vào **rule domain** và theo dõi **applicability coverage**.

| Chỉ số | Tử số | Mẫu số | Mục đích |
|---|---|---|---|
| **Rule failure rate** | Lượt `FAIL` của rule trong tập áp dụng | `PASS + FAIL` của rule | Quy tắc nào thường bị vi phạm? |
| **Record error rate** | Dòng có ít nhất một `FAIL` | Toàn bộ dòng đầu vào thuộc phạm vi | Có bao nhiêu bản ghi thực sự bị ảnh hưởng? |
| **Evaluated-check failure rate** | Mọi lượt `FAIL` của các rule được chọn | Mọi lượt `PASS + FAIL` của các rule đó | Mức thất bại trên các phép đo đã thực thi. |
| **Evaluation coverage** | Lượt bắt buộc đã có `PASS/FAIL` | Lượt kỳ vọng phải thực thi | Phát hiện bỏ sót rule hoặc lỗi thực thi. |
| **Applicability resolution rate** | Dòng có trường quyết định nhánh hợp lệ | Dòng cần xác định nhánh | Không che giấu giá trị discriminator sai. |
| **Batch presence** | Số batch/partition nhận đủ | Số batch/partition theo manifest | Phát hiện mất toàn bộ nguồn, không thể thấy qua rule cấp dòng. |

Ví dụ truy vấn thống kê theo `rule_id` trên bảng kết quả đã ghi `dq_rule_results`, được kiểm soát để chỉ có **một kết quả cuối** cho mỗi `(run_id, ingest_row_id, rule_id, rule_version)`:

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
    ) AS not_evaluated,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS','FAIL')), 0
        ), 2
    ) AS failure_rate_pct
FROM dq_rule_results
WHERE run_id = :run_id AND rule_version = :rule_version
GROUP BY rule_id
ORDER BY failed DESC, rule_id;
```

Truy vấn chỉ tính **trên các hàng kết quả đã có**. Nó **không phát hiện** một rule bắt buộc nhưng hoàn toàn không được ghi kết quả. Để tính coverage đúng, tạo danh sách expected checks theo `run_id`, `rule_set_version`, `applicable_when`, join với kết quả và phát hiện cặp thiếu. Dòng có trạng thái không xác định phải được xử lý trong **applicability coverage**, không tự rơi khỏi báo cáo.

Một batch rỗng không có lượt `FAIL` **không phải** là batch đạt 100%; cần trả `N/A` cho chỉ số có mẫu số 0 và có rule kiểm tra sự hiện diện/khối lượng của batch.

## 11. Điều tra bất thường và xử lý bản ghi không đạt

Quy tắc cross-field thường phát hiện lỗi **quy trình**: cập nhật trạng thái trước khi điền bằng chứng, mất dữ liệu khi đồng bộ giữa hai dịch vụ, ghi đồng thời nhiều tuyến giao hàng, hoặc tính toán không đồng nhất giữa các phiên bản API.

Một dashboard vận hành nên lưu `dataset_id`, `batch_id`, `ingest_row_id`, `source_system`, `rule_id`, `rule_version`, `outcome`, `reason_code`, `checked_at` và tham chiếu tới raw payload được kiểm soát. Các trường token thanh toán, địa chỉ, lý do hủy có thể nhạy cảm; không đưa giá trị nguyên văn vào kênh cảnh báo công khai.

```mermaid
flowchart LR
    A["Raw + metadata"] --> B["Parse kiểu và kiểm tra domain"]
    B --> C["Resolve điều kiện áp dụng"]
    C --> D["Đánh giá quan hệ trường"]
    D -->|PASS| E["Dữ liệu typed/curated"]
    D -->|FAIL| F["Quarantine hoặc chặn phần ảnh hưởng"]
    D -->|NOT_EVALUATED| G["Điều tra rule/tiền đề/coverage"]
    F --> H["Sửa nguồn hoặc mapping được phê duyệt"]
    H --> I["Replay idempotent"]
    I --> B
    E --> J["Metrics + freshness + giám sát"]
    G --> J
    F --> J
```

Các tín hiệu đáng giám sát:

1. **Token thẻ thiếu tăng chỉ trên WEB:** có thể do một phiên bản SDK/payment API thay đổi schema.
2. **Địa chỉ giao và cửa hàng nhận cùng có giá trị:** pipeline có thể không xóa locator cũ khi đổi hình thức thực hiện; cần kiểm tra có phải dữ liệu lịch sử hợp lệ không.
3. **`paid_at < ordered_at` tăng sau khi nguồn đổi timezone:** phải kiểm tra cách parse/mốc thời gian trước khi sửa timestamp.
4. **`NOT_EVALUATED` tăng:** có thể do mất trường quyết định nhánh hoặc lỗi bước parse; check failure rate giảm không đồng nghĩa chất lượng nguồn tốt lên.
5. **Mismatch `net_amount` tăng sau khi thêm phí dịch vụ:** cần xác nhận công thức hợp đồng mới, không tự sửa dữ liệu cho khớp rule cũ.

Quality gate nên phân biệt mức nghiêm trọng: thiếu token trên giao dịch thẻ có thể cần cách ly ngay; lỗi trạng thái–thời gian cần điều tra; lỗi tiền ở dữ liệu tài chính có thể chặn publish partition liên quan. Với một dòng nhiều lỗi, **record error rate** vẫn đếm dòng đó một lần; **check failure rate** đếm theo số rule thất bại, không theo số reason code.

**Không tự sửa ngược lịch sử** để ép rule đạt (ví dụ tự tạo `paid_at = ordered_at` hoặc chuyển `PICKUP` thành `DELIVERY` vì có địa chỉ). Việc khắc phục phải dựa trên nguồn đáng tin và có log thay đổi. Replay cần khóa idempotency và phiên bản rule để tránh nhân dòng hoặc làm thay đổi kết quả cũ không có dấu vết.

## 12. Bài thực hành: tính đúng các lượt kiểm tra theo nhánh

Giả sử có 6 đơn hàng. Hai rule có điều kiện áp dụng theo `payment_method` và một rule domain chạy trên **mọi** dòng:

- `DQ-PAY-DOMAIN`: phương thức thuộc `CARD`, `BANK_TRANSFER`, `COD`.
- `DQ-PAY-CARD`: với `CARD`, token phải có nội dung; với hai phương thức hợp lệ còn lại trả `NOT_APPLICABLE`; phương thức không hợp lệ trả `NOT_EVALUATED`.
- `DQ-PAY-TRANSFER`: với `BANK_TRANSFER`, mã chuyển khoản phải có nội dung; với hai phương thức hợp lệ còn lại trả `NOT_APPLICABLE`; phương thức không hợp lệ trả `NOT_EVALUATED`.

| Dòng | payment_method | card_token | transfer_reference |
|---|---|---|---|
| `r1` | `CARD` | `tok_A` | `NULL` |
| `r2` | `CARD` | `NULL` | `NULL` |
| `r3` | `BANK_TRANSFER` | `NULL` | `tr_B` |
| `r4` | `BANK_TRANSFER` | `NULL` | `''` |
| `r5` | `COD` | `NULL` | `NULL` |
| `r6` | `OTHER` | `tok_C` | `NULL` |

**Yêu cầu:**

1. Ghi `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED` cho từng cặp dòng–rule (18 cặp).
2. Tính tỷ lệ thất bại của `DQ-PAY-CARD` và `DQ-PAY-TRANSFER` trên **các lượt đã đánh giá**, và tính **record error rate quan sát được** trên toàn bộ 6 đơn.
3. Tính **check failure rate** gộp cả ba rule theo đúng tử số/mẫu số; giải thích tại sao không thể chia lượt `FAIL` cho 18 cặp tiềm năng.
4. Chỉ ra tại sao `r6` vừa phải `FAIL` ở rule domain vừa cần `NOT_EVALUATED` ở hai rule phụ thuộc. Nếu tự gắn `NOT_APPLICABLE` cho `r6`, báo cáo sẽ che lỗ hổng gì?
5. Viết SQL kiểm tra `fulfillment_method`: nhận tại cửa hàng cần mã cửa hàng và không có địa chỉ giao; giao tận nơi cần địa chỉ và không có mã cửa hàng. Thêm ba ca biên: cả hai trống, cả hai có, phương thức ngoài danh mục.
6. Đề xuất thêm một ca `PAID` không có `paid_at`, một ca `CANCELLED` có `cancelled_at` trước `ordered_at` và một ca giảm giá lớn hơn tổng tiền. Xác định `rule_id` và lý do lỗi.

### Đáp án đối chiếu

| Dòng | PAY-DOMAIN | PAY-CARD | PAY-TRANSFER | Số lượt FAIL |
|---|---|---|---|---:|
| `r1` | PASS | PASS | NOT_APPLICABLE | 0 |
| `r2` | PASS | **FAIL** | NOT_APPLICABLE | 1 |
| `r3` | PASS | NOT_APPLICABLE | PASS | 0 |
| `r4` | PASS | NOT_APPLICABLE | **FAIL** | 1 |
| `r5` | PASS | NOT_APPLICABLE | NOT_APPLICABLE | 0 |
| `r6` | **FAIL** | NOT_EVALUATED | NOT_EVALUATED | 1 |

Có **3 bản ghi lỗi** (`r2`, `r4`, `r6`), nên **record error rate quan sát được = 3/6 = 50%**. `DQ-PAY-CARD` có **1/2 = 50%** lượt thất bại; `DQ-PAY-TRANSFER` cũng **1/2 = 50%**. Rule domain có **1/6 ≈ 16,67%** lượt thất bại.

Trong tổng **18 cặp tiềm năng** có 6 lượt `NOT_APPLICABLE` (ba ở CARD rule, ba ở TRANSFER rule) và 2 lượt `NOT_EVALUATED` ở `r6`. Tổng lượt `PASS + FAIL` là **18 − 6 − 2 = 10**; số `FAIL` là **3**, nên **check failure rate = 3/10 = 30%**. Tập điều kiện áp dụng của `r6` **không xác định**; theo dõi riêng **applicability resolution = 5/6 ≈ 83,33%** thay vì coi hai lượt đó là PASS hoặc loại bỏ không giải thích.

Với các điều kiện giao/nhận, nếu `DELIVERY` có cả hai locator thì `DQ-FULFILL-LOCATOR = FAIL`; nếu `PICKUP` thiếu cửa hàng thì cũng `FAIL`; nếu loại phương thức không hợp lệ thì rule domain `FAIL` và rule locator `NOT_EVALUATED`. Với trạng thái `PAID` mà `paid_at = NULL` trong khi `ordered_at` có mặt, `DQ-PAID-TIME = FAIL`; nếu `CANCELLED` nhưng thời điểm hủy trước thời điểm đặt, `DQ-CANCEL-INFO = FAIL`; nếu giảm giá vượt `gross_amount`, `DQ-AMOUNT-RANGE = FAIL`.

## 13. Checklist khi thiết kế kiểm tra quan hệ trong bản ghi

1. **Hiểu mục đích sử dụng:** chốt nghiệp vụ của từng trạng thái và phương thức, không suy đoán từ tên cột.
2. **Xác định grain:** một đơn/snapshot hay một sự kiện/version; không dùng rule cấp bản ghi để thay kiểm tra uniqueness cấp tập.
3. **Viết điều kiện rõ:** tách tiền đề, điều kiện áp dụng, các hậu điều kiện và ngoại lệ theo contract.
4. **Kiểm tra trường quyết định nhánh:** domain validity và completeness của `payment_method`, `fulfillment_method`, `order_status`.
5. **Quản lý thiếu dữ liệu:** `FAIL` khi trường bắt buộc trong nhánh bị thiếu; `NOT_EVALUATED` khi thiếu tiền đề hoặc có lỗi kỹ thuật; `NOT_APPLICABLE` khi nhánh không được áp dụng.
6. **Giữ nhất quán SQL/Java:** thống nhất chuẩn hóa whitespace, phép so sánh tiền và múi giờ; kiểm thử trên bộ golden cases.
7. **Gắn bằng chứng và trách nhiệm:** `rule_id`, `rule_version`, `reason_code`, owner, ID dòng, batch và tham chiếu raw có phân quyền.
8. **Đo và vận hành:** hiển thị tử số/mẫu số, rule-specific rate, record error rate, applicability/evaluation coverage, volume, freshness và quality gate.
9. **Sửa có kiểm soát:** quarantine, phản hồi nguồn, không tự tạo bằng chứng giả, replay idempotent và theo dõi thay đổi rule.

**Ghi nhớ:** Một bản ghi chỉ hợp lệ khi **các trường có quan hệ nghiệp vụ với nhau cũng nhất quán theo điều kiện áp dụng**, không chỉ khi mỗi cột qua được kiểm tra kiểu. Việc mô hình hóa rõ `nếu–thì`, phân biệt đầy đủ bốn trạng thái kết quả và giữ bằng chứng ở cấp dòng sẽ giúp DATA_QUALITY phát hiện lỗi quy trình, định lượng tác động và kiểm soát pipeline bằng SQL/Java một cách đáng tin cậy.
