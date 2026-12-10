# Kiểm tra số, độ chính xác thập phân và quy tắc làm tròn

Một đơn hàng ghi `amount_vnd = '100.499'` có thể vượt qua kiểm tra “chuỗi trông giống số”. Nếu tải thẳng vào cột `NUMERIC(18,2)`, cơ sở dữ liệu có thể tự làm tròn thành `100.50`, khiến chúng ta **không còn nhận ra dữ liệu gốc có ba chữ số sau dấu thập phân**. Với đối soát tiền, cách làm tròn và **thời điểm** làm tròn còn có thể tạo ra chênh lệch dù mọi bước đều dùng đúng kiểu dữ liệu.

Trong chương **Tính hợp lệ** của mô-đun **DATA_QUALITY**, chúng ta học cách đặt và kiểm tra **quy tắc cho giá trị số, độ chính xác thập phân và phép làm tròn**. Những phép đo này bổ sung cho năm chiều chất lượng khác: **đầy đủ, chính xác, nhất quán, duy nhất và kịp thời**. Bài học sử dụng data profiling, SQL/PostgreSQL, Java `BigDecimal`, kiểm tra trước/sau biến đổi, ngưỡng chất lượng và xử lý bản ghi không đạt.

> **Thông điệp chính:** Một giá trị có thể **đúng định dạng** nhưng **sai miền nghiệp vụ**; có thể **đúng độ chính xác số học** nhưng **sai quy tắc làm tròn**; và có thể **khớp nội bộ** nhưng vẫn **không chính xác so với chứng từ gốc**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kiểu dữ liệu**, **precision**, **scale**, số chữ số thực sự xuất hiện trong chuỗi đầu vào và độ chính xác nghiệp vụ.
2. Xác định quy tắc hợp lệ về dấu, miền giá trị, đơn vị, số chữ số thập phân, giá trị rỗng và cách biểu diễn.
3. Giải thích sự khác biệt giữa số thập phân chính xác và số chấm động nhị phân; biết khi nào dùng `NUMERIC` hoặc `BigDecimal`.
4. Phân biệt các chế độ làm tròn phổ biến, đặc biệt `HALF_UP`, `HALF_EVEN`, `DOWN`, `CEILING` và `FLOOR`, kể cả số âm.
5. Viết SQL đo lỗi trước khi ép kiểu, kiểm tra số sau làm tròn và đối soát tổng tiền qua các bước xử lý.
6. Áp dụng Java 17+ để kiểm tra hợp đồng số và tính tiền nhất quán với chính sách đã phê duyệt.
7. Thiết kế chỉ số, hành động `PASS/WARN/BLOCK`, xử lý quarantine và giám sát lỗi số theo từng nguồn.

## 2. Ba lớp kiểm tra đối với dữ liệu số

Một quy tắc dữ liệu số thường có **ba lớp** không thể thay thế nhau:

| Lớp | Câu hỏi | Ví dụ vi phạm |
|---|---|---|
| **Biểu diễn/kiểu** | Có đọc được thành số theo đúng chuẩn đầu vào không? | `'1,234.50'` trong hợp đồng chỉ cho phép dấu chấm thập phân, không cho dấu phân nhóm. |
| **Miền và độ chính xác** | Giá trị có đúng dấu, khoảng, precision/scale và đơn vị không? | Số lượng hàng hóa = -2; mức chiết khấu = 1,5 khi quy ước từ 0 đến 1. |
| **Làm tròn và đối soát** | Phép tính có đúng chế độ, mức làm tròn và bước làm tròn không? | Làm tròn mỗi dòng thay vì làm tròn tổng đơn hàng; dùng quy tắc làm tròn khác sổ thanh toán. |

Ví dụ:

- `'250.00'` đúng cú pháp thập phân. Nhưng nếu đó là **số lượng mặt hàng nguyên**, hai chữ số 0 có thể chỉ là biểu diễn không mong muốn; nếu là giá tiền, chúng có thể hoàn toàn hợp lệ.
- `'-150.25'` là số hợp lệ về cú pháp, nhưng sai nếu trường là **doanh thu đơn hàng dương**; lại có thể hợp lệ nếu là **bút toán hoàn tiền âm**.
- `'0.00'` không bị thiếu và hợp lệ về cú pháp. Tuy nhiên, một giao dịch `SALE` được yêu cầu lớn hơn 0 thì giá trị này không hợp lệ.
- `'999999999999999999999'` là chuỗi chữ số nhưng có thể vượt quá phạm vi kiểu/giới hạn nghiệp vụ.

Vì vậy, kiểm tra **cú pháp** chỉ là điểm khởi đầu. Một hợp đồng chất lượng phải ghi **đơn vị và ý nghĩa số**: tiền VND, USD, số lượng hàng, tỷ lệ phần trăm, độ lệch thời gian, tọa độ... Những đơn vị khác nhau không được so hoặc cộng tùy tiện.

## 3. Precision, scale và số chữ số của đầu vào

### 3.1. Khái niệm trong dữ liệu thập phân

Trong một kiểu `NUMERIC(p,s)` thông dụng:

- **Precision (`p`)**: tổng số chữ số thập phân mà kiểu được khai báo hỗ trợ.
- **Scale (`s`)**: số chữ số được lưu ở bên phải dấu thập phân.
- Trong PostgreSQL, khai báo `NUMERIC(18,4)` thông thường cho phép tối đa **14 chữ số phần nguyên** và lưu **4 chữ số phần thập phân**; một số đầu vào có nhiều chữ số phần lẻ hơn sẽ **được làm tròn khi ép vào kiểu**.

| Dữ liệu gốc | Kiểu/vấn đề | Nhận xét |
|---|---|---|
| `12345.6789` | `NUMERIC(18,4)` | Có thể biểu diễn chính xác giá trị thập phân này. |
| `12345.6789` | `NUMERIC(18,2)` | Khi ép kiểu PostgreSQL làm tròn thành `12345.68`; thông tin gốc bị mất nếu không lưu riêng. |
| `1.2300` | Giới hạn biểu diễn tối đa hai chữ số sau dấu chấm | **Vi phạm nếu đếm chữ số trong chuỗi**, dù giá trị số bằng `1.23`. |
| `1.2300` | Yêu cầu độ chính xác giá trị đến 0,01 | **Có thể hợp lệ** vì `1.2300 = 1.23` chính xác. |
| `999.995` | Ép `NUMERIC(5,2)` | Làm tròn thành 1000,00, vượt ba chữ số nguyên cho phép và có thể phát sinh lỗi. |

Điểm dễ nhầm là **số chữ số trong biểu diễn** không luôn bằng **độ chính xác giá trị**. Với `1.2300`, hai số 0 cuối không thay đổi giá trị. Quy tắc “chuỗi đầu vào chỉ được có tối đa hai chữ số sau dấu chấm” khác với quy tắc “giá trị không có phần nhỏ hơn 0,01”. Cần chọn **một ý nghĩa cụ thể** cho từng rule.

### 3.2. Kiểu chính xác và chấm động nhị phân

Trong PostgreSQL, `NUMERIC/DECIMAL` phù hợp khi phép tính thập phân cần chính xác. Trong Java, `BigDecimal` phù hợp với tiền hoặc chỉ số đòi hỏi làm tròn xác định. Ngược lại, `REAL/DOUBLE PRECISION` và Java `float/double` dùng biểu diễn **chấm động nhị phân**, không thể biểu diễn chính xác nhiều số thập phân như `0.1`.

Một ví dụ minh họa trong Java:

```java
double total = 0.1 + 0.2;
System.out.println(total == 0.3); // false

BigDecimal exact = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));
System.out.println(exact.compareTo(new BigDecimal("0.3")) == 0);
// true
```

Không tạo `BigDecimal` cho dữ liệu tiền bằng `new BigDecimal(0.1)`: constructor này nhận **giá trị nhị phân đã xấp xỉ**. Hãy dùng chuỗi thập phân (`new BigDecimal("0.1")`), giá trị nguyên cùng scale xác định, hoặc `BigDecimal.valueOf(...)` khi phải chuyển từ `double` đã có, đồng thời xem xét nguồn sai số trước đó.

Trong `BigDecimal`, `compareTo` so **giá trị số**; `equals` còn phân biệt **scale**. Chẳng hạn `new BigDecimal("1.0").compareTo(new BigDecimal("1.00")) == 0` nhưng hai đối tượng không `equals`. Hãy xác định mục tiêu kiểm tra là **giá trị** hay **biểu diễn**.

## 4. Quy tắc làm tròn phải được ghi thành hợp đồng

**Làm tròn (rounding)** là phép biến đổi có thể làm mất thông tin; **truncation** (cắt bỏ chữ số) không đồng nghĩa với làm tròn gần nhất. Quy tắc làm tròn phải có tối thiểu:

- **Đơn vị**: ví dụ VND, đơn vị đồng sau khi làm tròn, hay USD đến cent.
- **Scale kết quả**: `0` chữ số thập phân cho tiền VND tính theo đồng nguyên trong ví dụ.
- **Rounding mode**: `HALF_UP`, `HALF_EVEN`, `DOWN`...
- **Thời điểm làm tròn**: theo dòng hàng, từng khoản thuế, sau khi cộng cả đơn, hay khi đối soát.
- **Bản ghi nào thuộc phép tính**: chỉ dòng hợp lệ; cách xử lý hoàn tiền, phí, số âm và giao dịch sửa lại.
- **Sai lệch chấp nhận**: giới hạn bằng 0 hay có dung sai được phê duyệt; mẫu số và cách giám sát.

### 4.1. So sánh các rounding mode thường gặp

| Chế độ | Quy tắc | Ví dụ làm tròn về số nguyên |
|---|---|---|
| `HALF_UP` | Gần nhất; nếu đúng giữa hai số thì đi **xa số 0** | `2.5 → 3`; `-2.5 → -3` |
| `HALF_EVEN` | Gần nhất; nếu đúng giữa hai số, chọn số có chữ số cuối chẵn | `2.5 → 2`; `3.5 → 4`; `-2.5 → -2` |
| `DOWN` | Cắt về **0** | `2.9 → 2`; `-2.9 → -2` |
| `UP` | Hướng **ra xa 0** nếu có phần bị bỏ | `2.1 → 3`; `-2.1 → -3` |
| `CEILING` | Hướng về **+∞** | `2.1 → 3`; `-2.1 → -2` |
| `FLOOR` | Hướng về **-∞** | `2.1 → 2`; `-2.1 → -3` |

Trong PostgreSQL, `ROUND(numeric, scale)` làm tròn giá trị `NUMERIC` theo quy tắc gần nhất với trường hợp hòa đi **xa số 0**, tương ứng với `HALF_UP` cho các ví dụ trên. **Đừng suy rộng quy tắc này sang `DOUBLE PRECISION`**; cách xử lý trường hợp hòa với chấm động phụ thuộc triển khai và môi trường. Trong Java dùng `BigDecimal.setScale(scale, RoundingMode.HALF_UP)` khi hợp đồng yêu cầu cùng hành vi.

Ví dụ tiền VND đến đồng nguyên:

```sql
SELECT
    ROUND( 2.5::NUMERIC, 0) AS positive_half,  --  3
    ROUND(-2.5::NUMERIC, 0) AS negative_half,  -- -3
    ROUND( 2.49::NUMERIC, 0) AS lower_half,    --  2
    ROUND( 2.51::NUMERIC, 0) AS upper_half;    --  3
```

**Không có chế độ làm tròn “đúng cho mọi nghiệp vụ”.** Chế độ và thời điểm làm tròn phải được chủ nghiệp vụ/đơn vị tài chính xác nhận, nhất là khi liên quan thanh toán, hóa đơn, thuế hoặc đối soát.

### 4.2. Làm tròn theo dòng khác làm tròn sau khi cộng

Giả sử đơn hàng có hai dòng với số tiền trước làm tròn đều là **10,50 VND**:

```text
Cách A — làm tròn HALF_UP từng dòng:
  ROUND(10,50; 0) + ROUND(10,50; 0)
  = 11 + 11 = 22 VND

Cách B — cộng trước, làm tròn sau:
  ROUND(10,50 + 10,50; 0)
  = ROUND(21,00; 0) = 21 VND
```

**Chênh lệch 1 VND** không nhất thiết có nghĩa một hệ thống “sai toán học”; có thể hai hệ thống dùng **khác thời điểm làm tròn**. Tuy vậy, đối với cùng một hợp đồng nghiệp vụ, chỉ một công thức được phê duyệt là chuẩn. Cần đối soát theo công thức đó, không tăng dung sai tùy ý để che chênh lệch.

Ví dụ SQL:

```sql
WITH order_lines(line_id, amount_pre_round) AS (
    VALUES
      ('L1', 10.50::NUMERIC),
      ('L2', 10.50::NUMERIC)
)
SELECT
    SUM(ROUND(amount_pre_round, 0)) AS round_each_line,
    ROUND(SUM(amount_pre_round), 0) AS round_after_sum,
    SUM(ROUND(amount_pre_round, 0))
       - ROUND(SUM(amount_pre_round), 0) AS difference_vnd
FROM order_lines;
```

Nếu hệ thống có thuế, chiết khấu và phí vận chuyển, phải ghi thứ tự tính toán và mức làm tròn **cho từng thành phần**, không chỉ một số `scale=0` cuối pipeline.

## 5. Hợp đồng dữ liệu mẫu: giao dịch tiền VND

Trong ví dụ, pipeline nạp các giao dịch bán hàng và hoàn tiền theo batch. Dữ liệu thô được lưu dưới dạng văn bản **trước khi ép kiểu**:

```text
raw_money_events(
    batch_id TEXT,
    event_id TEXT,
    txn_type TEXT,       -- SALE hoặc REFUND
    currency_code TEXT,  -- VND
    amount_raw TEXT,     -- số thập phân từ nguồn
    ingested_at TIMESTAMPTZ
)
```

Giả định được chọn **chỉ cho bài học này**:

1. `(batch_id, event_id)` là khóa duy nhất của sự kiện; một `event_id` không được rỗng. Sự kiện nạp lại phải có khóa idempotent và không nhân đôi.
2. `amount_raw` chỉ chấp nhận dấu trừ `-` tùy chọn, **1–13 chữ số phần nguyên**, dấu chấm thập phân tùy chọn và **1–4 chữ số phần lẻ**. Không cho dấu phẩy phân nhóm, ký hiệu tiền, số mũ hoặc khoảng trắng **bên trong** số; khoảng trắng đầu/cuối có thể được bỏ theo hợp đồng.
3. Để kiểm tra trước khi làm tròn, lưu tạm bằng `NUMERIC(18,4)`; giới hạn nghiệp vụ `ABS(amount) ≤ 1.000.000.000.000 VND`.
4. `SALE` yêu cầu số tiền **dương**; `REFUND` dùng số tiền **âm**. `0` không hợp lệ cho cả hai loại.
5. Kết quả công bố là **số đồng nguyên** theo `ROUND(amount, 0)` với hành vi `HALF_UP`. Một số trước làm tròn khác 0 nhưng làm tròn thành 0 cũng **không được phát hành**.
6. Mọi sự kiện phải có `currency_code='VND'`. Không tự đổi USD sang VND mà thiếu tỷ giá, thời điểm và phiên bản bảng tham chiếu.

Đây là **hợp đồng minh họa**. Giao dịch miễn phí, hoàn tiền từng phần, tiền tệ khác, phí/thuế và quy định cụ thể về chứng từ có thể cần quy tắc khác; không sao chép chính sách này vào sản xuất trước khi chủ nghiệp vụ duyệt.

### 5.1. Các trường hợp cần phân loại

| `txn_type` | `amount_raw` | Phân loại | Lý do |
|---|---|---|---|
| SALE | `'100.49'` | PASS, công bố **100 VND** | Đúng format, dương và sau làm tròn vẫn dương. |
| SALE | `'100.50'` | PASS, công bố **101 VND** | HALF_UP tại nửa đồng. |
| SALE | `'0.49'` | FAIL | Dương trước làm tròn nhưng thành **0 VND** sau làm tròn. |
| SALE | `'-1.25'` | FAIL | Sai dấu theo `SALE`. |
| REFUND | `'-10.50'` | PASS, công bố **-11 VND** | Số âm được phép cho hoàn tiền; HALF_UP xa 0. |
| REFUND | `'-0.49'` | FAIL | Hoàn tiền về **0 VND** sau làm tròn. |
| SALE | `'1,000.00'` | FAIL | Dấu phẩy không thuộc hợp đồng cú pháp. |
| SALE | `'12.34567'` | FAIL | Có **5** chữ số thập phân, vượt giới hạn **4**. |
| SALE | `' 25.50 '` | PASS, công bố **26 VND** | Chỉ bỏ khoảng trắng ngoài số. |
| SALE | `NULL` | FAIL | Thiếu giá trị bắt buộc, không phải số 0. |

Một bản ghi có thể vi phạm nhiều quy tắc cùng lúc. Để tính **số bản ghi lỗi khác nhau**, phải gộp các cờ lỗi bằng phép **OR ở cấp dòng**; không cộng tổng lỗi theo quy tắc rồi gọi đó là số bản ghi lỗi.

## 6. Kiểm tra cú pháp và miền trước khi ép kiểu bằng PostgreSQL

**Vấn đề phổ biến:** nếu ép thẳng chuỗi vào `NUMERIC(18,0)` hoặc `NUMERIC(18,2)` rồi mới kiểm tra, bước ép kiểu có thể **làm tròn trước khi phát hiện vi phạm**. Chuỗi không hợp lệ còn có thể gây lỗi cast và làm cả batch thất bại.

Dưới đây là truy vấn profiling dùng **PostgreSQL 15+**; `$1` là `batch_id` do ứng dụng truyền vào. Regex giới hạn độ dài **trước khi cast** để bảo đảm giá trị hợp lệ về cú pháp có thể nằm trong `NUMERIC(18,4)`.

### 6.1. Tạo cờ lỗi theo dòng

```sql
WITH normalized AS (
    SELECT
        batch_id,
        event_id,
        txn_type,
        currency_code,
        NULLIF(BTRIM(amount_raw), '') AS amount_token
    FROM raw_money_events
    WHERE batch_id = $1
),
shape AS (
    SELECT
        *,
        (amount_token IS NOT NULL
          AND amount_token ~ '^-?[0-9]{1,13}(\.[0-9]{1,4})?$')
            AS format_ok,
        CASE
            WHEN amount_token IS NULL THEN NULL
            WHEN POSITION('.' IN amount_token) > 0
                THEN LENGTH(SPLIT_PART(amount_token, '.', 2))
            ELSE 0
        END AS textual_scale
    FROM normalized
),
parsed AS (
    SELECT
        *,
        CASE
            WHEN format_ok THEN amount_token::NUMERIC(18,4)
            ELSE NULL
        END AS amount_decimal
    FROM shape
),
row_flags AS (
    SELECT
        *,
        (amount_token IS NULL) AS missing_amount,
        (amount_token IS NOT NULL AND NOT format_ok)
            AS invalid_format,
        (txn_type IS NULL
           OR txn_type NOT IN ('SALE', 'REFUND'))
            AS invalid_type,
        (currency_code IS DISTINCT FROM 'VND')
            AS invalid_currency,
        CASE
            WHEN amount_decimal IS NULL THEN FALSE
            WHEN txn_type = 'SALE' THEN amount_decimal <= 0
            WHEN txn_type = 'REFUND' THEN amount_decimal >= 0
            ELSE FALSE
        END AS invalid_sign,
        CASE
            WHEN amount_decimal IS NOT NULL
                THEN ROUND(amount_decimal, 0) = 0
            ELSE FALSE
        END AS rounded_to_zero,
        CASE
            WHEN amount_decimal IS NOT NULL
                THEN ABS(amount_decimal) > 1000000000000::NUMERIC
            ELSE FALSE
        END AS over_business_limit
    FROM parsed
)
SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE missing_amount) AS missing_amount,
    COUNT(*) FILTER (WHERE invalid_format) AS invalid_format,
    COUNT(*) FILTER (WHERE invalid_type) AS invalid_type,
    COUNT(*) FILTER (WHERE invalid_currency) AS invalid_currency,
    COUNT(*) FILTER (WHERE invalid_sign) AS invalid_sign,
    COUNT(*) FILTER (WHERE rounded_to_zero) AS rounded_to_zero,
    COUNT(*) FILTER (WHERE over_business_limit) AS over_business_limit,
    COUNT(*) FILTER (
        WHERE missing_amount
           OR invalid_format
           OR invalid_type
           OR invalid_currency
           OR invalid_sign
           OR rounded_to_zero
           OR over_business_limit
    ) AS distinct_invalid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE missing_amount
               OR invalid_format
               OR invalid_type
               OR invalid_currency
               OR invalid_sign
               OR rounded_to_zero
               OR over_business_limit
        ) / NULLIF(COUNT(*), 0),
        4
    ) AS invalid_row_pct
FROM row_flags;
```

**Giải thích:**

- Regex ở `format_ok` cho phép `-123.4567` và `12`; không cho dấu cộng, ký tự phân nhóm, số mũ, khoảng trắng nội bộ, quá 13 chữ số phần nguyên hoặc quá 4 chữ số lẻ.
- `amount_decimal` chỉ được tạo khi format đạt; như vậy các phép tính sau không vô tình nhận chuỗi sai cú pháp. Giới hạn 13 chữ số nguyên + 4 chữ số lẻ nhỏ hơn hoặc bằng khả năng của `NUMERIC(18,4)`.
- `missing_amount` và `invalid_format` là hai loại lỗi khác nhau. Giá trị rỗng không được ép thành `0`.
- `invalid_sign` chỉ được áp dụng khi kiểu giao dịch là `SALE/REFUND` hợp lệ; `invalid_type` vẫn đo riêng.
- `rounded_to_zero` là kiểm tra **sau làm tròn**, quan trọng khi tiền nhỏ hơn 0,5 đồng.
- `over_business_limit` kiểm tra miền nghiệp vụ **trước khi công bố**; đây là ngưỡng minh họa.
- `textual_scale` cho biết số chữ số phần lẻ trong **biểu diễn nguồn** và có thể dùng làm metric riêng; trong ví dụ chưa phải lỗi nếu trong 0–4.
- Nếu batch rỗng, `invalid_row_pct = NULL`. Hãy kiểm tra lịch nạp, manifest và `checked_rows = 0`; **không coi đó là PASS**.

Truy vấn trên đo **tính hợp lệ của giá trị và loại giao dịch**, nhưng chưa đo tính duy nhất của `event_id`, thiếu bản ghi nguồn, tính kịp thời hoặc tính chính xác so với sổ cái. Cần có các cổng chất lượng độc lập cho những chiều đó.

### 6.2. Kiểm tra “số chữ số được viết ra” và “độ chia nhỏ thực sự”

Hai quy tắc sau **không tương đương**:

```sql
WITH input_values(amount_raw) AS (
    VALUES ('1.2300'), ('1.2340'), ('1.23'), ('2')
),
normalized AS (
    SELECT amount_raw, amount_raw::NUMERIC AS amount_value
    FROM input_values
)
SELECT
    amount_raw,
    CASE
        WHEN POSITION('.' IN amount_raw) > 0
            THEN LENGTH(SPLIT_PART(amount_raw, '.', 2))
        ELSE 0
    END AS digits_after_dot_in_text,
    (amount_value = ROUND(amount_value, 2))
        AS value_is_exact_at_two_decimals
FROM normalized;
```

| Đầu vào | Số chữ số lẻ trong chuỗi | Giá trị có thể biểu diễn chính xác đến 2 chữ số? |
|---|---:|---|
| `1.2300` | 4 | Có |
| `1.2340` | 4 | Không |
| `1.23` | 2 | Có |
| `2` | 0 | Có |

Nếu hợp đồng quy định **định dạng tối đa hai chữ số sau dấu chấm**, `1.2300` bị lỗi biểu diễn. Nếu hợp đồng quy định **giá trị chỉ có độ chia nhỏ đến 0,01**, `1.2300` hợp lệ về giá trị. Luôn làm rõ rule muốn kiểm tra **textual scale** hay **numeric exactness**.

### 6.3. Tạo tiền VND công bố sau khi dữ liệu hợp lệ

Ví dụ sau tách dữ liệu được phép đưa vào bước biến đổi; vẫn phải chạy các cổng khóa, đối soát và source manifest trước khi phát hành cuối cùng:

```sql
WITH normalized AS (
    SELECT
        event_id, txn_type, currency_code,
        NULLIF(BTRIM(amount_raw), '') AS amount_token
    FROM raw_money_events
    WHERE batch_id = $1
),
parsed AS (
    SELECT
        event_id, txn_type, currency_code,
        CASE
            WHEN amount_token ~ '^-?[0-9]{1,13}(\.[0-9]{1,4})?$'
                THEN amount_token::NUMERIC(18,4)
            ELSE NULL
        END AS amount_decimal
    FROM normalized
)
SELECT
    event_id,
    txn_type,
    amount_decimal AS before_rounding,
    ROUND(amount_decimal, 0)::NUMERIC(18,0)
        AS published_amount_vnd
FROM parsed
WHERE currency_code = 'VND'
  AND ABS(amount_decimal) <= 1000000000000::NUMERIC
  AND (
       (txn_type = 'SALE'   AND amount_decimal > 0)
    OR (txn_type = 'REFUND' AND amount_decimal < 0)
  )
  AND ROUND(amount_decimal, 0) <> 0;
```

Đây là ví dụ lọc các dòng đạt **các rule giá trị số**. Không được âm thầm bỏ dòng lỗi rồi công bố toàn bộ batch “đạt 100%”: số lượng bị loại, mã lỗi và ảnh hưởng nghiệp vụ phải được lưu trong **quarantine**; đối soát nguồn → accepted → rejected và các khóa đã chấp nhận → bảng đích phải tiếp tục được thực hiện.

## 7. Đối soát phép làm tròn ở cấp dòng và cấp đơn

Giả sử phép tính ở hệ thống đích được quy định là **làm tròn từng dòng**, rồi cộng thành đơn; mọi bảng phải dùng cùng hợp đồng:

```sql
-- stg_order_lines(batch_id, order_id, line_id, amount_pre_round)
WITH per_line AS (
    SELECT
        batch_id,
        order_id,
        line_id,
        amount_pre_round,
        ROUND(amount_pre_round, 0) AS rounded_line_vnd
    FROM stg_order_lines
    WHERE batch_id = $1
)
SELECT
    order_id,
    SUM(rounded_line_vnd) AS total_by_policy_vnd,
    ROUND(SUM(amount_pre_round), 0) AS alternative_round_at_end_vnd,
    SUM(rounded_line_vnd)
      - ROUND(SUM(amount_pre_round), 0)
        AS rounding_stage_difference_vnd
FROM per_line
GROUP BY order_id;
```

**Đối soát phải dùng đúng mức hạt.** Cần kiểm tra `(batch_id, order_id, line_id)` duy nhất và tất cả dòng hợp lệ được đưa vào trước khi tính tổng. Nếu JOIN sang bảng tỷ giá hoặc thuế làm nhân bản dòng, tổng tiền có thể sai dù từng dòng `amount_pre_round` hợp lệ.

Khi sổ thanh toán ghi tổng cuối cùng, so `total_by_policy_vnd` với tổng có thẩm quyền sau khi thống nhất thời điểm chốt, trạng thái giao dịch, đơn vị tiền, hoàn trả và công thức. Một dòng có cú pháp và precision đúng **không chứng minh số tiền chính xác theo thực tế**.

### 7.1. Dung sai không phải đường tắt để bỏ qua lỗi

Nên phân biệt:

- **Dung sai tính toán**: giới hạn chênh lệch được xác nhận do phương pháp làm tròn hoặc đại lượng ước lượng; có đơn vị, phạm vi và nguồn tham chiếu.
- **Vi phạm hợp đồng**: dùng sai `rounding mode` hoặc sai bước làm tròn; dù chênh chỉ 1 đồng, vẫn cần phân loại đúng là vi phạm nếu hợp đồng yêu cầu khớp tuyệt đối.
- **Dữ liệu không đo được**: thiếu sổ đối chiếu, thiếu phiên bản quy tắc hoặc snapshot chưa chốt; không được coi như chênh lệch bằng 0.

Đối với nhiều nghiệp vụ thanh toán, chênh lệch phải bằng **0 theo hợp đồng tính tiền đã chốt**, còn mọi ngoại lệ phải được phê duyệt và lưu dấu vết. Không tự nới từ 0 lên 1 VND chỉ vì thường xuất hiện sai lệch.

## 8. Java 17+: kiểm tra số và làm tròn bằng BigDecimal

Ví dụ Java dưới đây thực hiện đúng hợp đồng minh họa ở mục 5. Mọi giá trị được đọc dưới dạng **chuỗi**, chỉ tạo `BigDecimal` sau khi chuỗi đã đạt quy tắc cú pháp. Trạng thái trả về chứa **lý do lỗi**, thay vì chỉ trả số đã bị làm tròn:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public final class MoneyRuleValidator {
    private static final Pattern DECIMAL_TEXT =
        Pattern.compile("-?[0-9]{1,13}(\\.[0-9]{1,4})?");
    private static final BigDecimal MAX_ABS =
        new BigDecimal("1000000000000");

    public enum Kind { SALE, REFUND }

    public record Result(
        boolean valid,
        BigDecimal amountBeforeRounding,
        BigDecimal publishedVnd,
        List<String> errors
    ) {}

    public static Result validate(Kind kind, String currency,
                                  String rawAmount) {
        List<String> errors = new ArrayList<>();
        if (kind == null) errors.add("UNKNOWN_TRANSACTION_KIND");
        if (!"VND".equals(currency)) errors.add("INVALID_CURRENCY");

        if (rawAmount == null || rawAmount.isBlank()) {
            errors.add("MISSING_AMOUNT");
            return new Result(false, null, null, List.copyOf(errors));
        }

        String text = rawAmount.trim();
        if (!DECIMAL_TEXT.matcher(text).matches()) {
            errors.add("INVALID_DECIMAL_FORMAT_OR_SCALE");
            return new Result(false, null, null, List.copyOf(errors));
        }

        BigDecimal amount = new BigDecimal(text);

        if (amount.abs().compareTo(MAX_ABS) > 0)
            errors.add("OUT_OF_BUSINESS_RANGE");

        if (kind == Kind.SALE && amount.signum() <= 0)
            errors.add("SALE_AMOUNT_NOT_POSITIVE");
        if (kind == Kind.REFUND && amount.signum() >= 0)
            errors.add("REFUND_AMOUNT_NOT_NEGATIVE");

        BigDecimal published =
            amount.setScale(0, RoundingMode.HALF_UP);

        if (published.signum() == 0)
            errors.add("ZERO_AFTER_ROUNDING");

        if (!errors.isEmpty()) {
            return new Result(false, amount, null,
                              List.copyOf(errors));
        }
        return new Result(true, amount, published, List.of());
    }

    public static void main(String[] args) {
        System.out.println(validate(Kind.SALE, "VND", "100.50"));
        // PASS: publishedVnd = 101
        System.out.println(validate(Kind.REFUND, "VND", "-10.50"));
        // PASS: publishedVnd = -11
        System.out.println(validate(Kind.SALE, "VND", "0.49"));
        // FAIL: ZERO_AFTER_ROUNDING
        System.out.println(validate(Kind.SALE, "VND", "12.34567"));
        // FAIL: INVALID_DECIMAL_FORMAT_OR_SCALE
    }
}
```

Trong thực tế, cần bổ sung mã sự kiện, rule version, pipeline build, thời điểm, các trường nghiệp vụ, bảo vệ log khỏi dữ liệu nhạy cảm và phép đối soát nguồn đích. Không dùng `new BigDecimal(double)` cho số tiền. Với phép **chia** có kết quả thập phân vô hạn, ví dụ `1 ÷ 3`, hãy khai báo **scale và rounding mode** hoặc `MathContext` theo hợp đồng; nếu không, một số phép chia của `BigDecimal` có thể ném `ArithmeticException`.

### 8.1. Kiểm tra nhất quán giữa SQL và Java

Bộ kiểm thử chung nên chạy qua cả hai triển khai:

| Đầu vào | PostgreSQL `ROUND(NUMERIC,0)` | Java `HALF_UP` |
|---|---:|---:|
| `100.49` | 100 | 100 |
| `100.50` | 101 | 101 |
| `-10.50` | -11 | -11 |
| `-10.49` | -10 | -10 |
| `0.49` | 0 | 0 (sau đó bị rule nghiệp vụ từ chối) |
| `1.2300` | 1 | 1 |

Phải kiểm tra cả **bản ghi âm, dương, số 0, số nửa đơn vị, giới hạn precision, đầu vào thiếu và quá dài**. Đừng chỉ so các ví dụ số dương không có phần lẻ.

## 9. Chọn metric chất lượng và quyết định xử lý

Bộ metric tối thiểu cho kiểm tra giá trị số nên có:

| Chỉ số | Công thức | Ý nghĩa |
|---|---|---|
| `missing_amount_rows` | Đếm `NULL`/chuỗi rỗng | Completeness của trường số |
| `invalid_format_rows` | Đếm chuỗi không đạt regex sau chuẩn hóa | Validity của biểu diễn |
| `invalid_sign_rows` | Đếm sai dấu theo `SALE/REFUND` | Validity nghiệp vụ |
| `out_of_range_rows` | Đếm số vượt giới hạn miền | Kiểm soát giới hạn giá trị |
| `rounded_to_zero_rows` | Đếm số khác 0 nhưng ra 0 (hoặc toàn bộ số ra 0, theo định nghĩa) | Kiểm tra hệ quả của làm tròn |
| `distinct_invalid_rows` | Đếm dòng vi phạm **ít nhất một** rule | Tỷ lệ dòng phải cách ly/chặn |
| `rounding_mismatch_rows` | Đếm dòng đích khác kết quả chuẩn | Kiểm tra biến đổi |
| `reconciliation_difference_vnd` | Tổng chênh VND với nguồn có thẩm quyền | Nhất quán/chính xác theo phạm vi đối soát |
| `pipeline_p95_latency` | p95 trễ từ mốc nguồn đến đầu ra | Kịp thời; cần định nghĩa mốc đo |

Công thức tỷ lệ lỗi:

```text
invalid_row_pct
   = 100 × distinct_invalid_rows / checked_rows
```

Mẫu số là số dòng của **tập đủ điều kiện** tại một thời điểm chốt. Nếu một dòng sai dấu và cũng về 0 sau làm tròn, dòng đó vẫn chỉ được đếm **một lần** trong `distinct_invalid_rows`, dù là hai lượt vi phạm quy tắc. Nếu `checked_rows = 0`, metric tỷ lệ **UNKNOWN/NOT_MEASURED**; cần so với lịch nạp và manifest.

### 9.1. Ngưỡng theo rủi ro và mục đích sử dụng

| Tình huống | Quy tắc minh họa | Hành động |
|---|---|---|
| Dữ liệu quyết toán/thanh toán | Không chấp nhận số sai cú pháp, sai dấu, không khớp công thức tiền | **BLOCK** tập dữ liệu bị ảnh hưởng, sửa và đối soát lại. |
| Dashboard quan sát hoạt động | Trường tiền dùng cho KPI doanh thu phải đạt hợp đồng; trường mô tả khác có thể có cảnh báo | **BLOCK** KPI doanh thu khi sai số; không lấy KPI sai vào báo cáo. |
| Phân tích thử nghiệm | Có thể dùng tập con hợp lệ có cờ loại dòng nếu được chấp thuận | **WARN** và công khai mẫu số, số dòng loại cùng ảnh hưởng phân bố. |
| Sự cố về dữ liệu tham chiếu/tỷ giá | Không biết đơn vị, tỷ giá hoặc phiên bản đối chiếu | **UNKNOWN/BLOCK** theo chính sách, không tự suy đoán. |

Không gộp mọi rule thành một điểm bình quân để “bù” lỗi tiền. Ngưỡng phải có chủ sở hữu, phiên bản hiệu lực và phạm vi áp dụng; các giả định trong bài chỉ là **ví dụ**, không phải quy định tài chính phổ quát.

## 10. Xử lý lỗi và giám sát sau biến đổi

Khi giá trị số không đạt kiểm tra, tránh **làm sạch âm thầm** bằng cách ép kiểu rồi bỏ qua những dấu hiệu gốc. Quy trình đề xuất:

1. **Giữ giá trị nguồn** trong vùng raw an toàn, cùng `batch_id`, `event_id`, `source_system`, `rule_id`, `rule_version`, thời điểm và đơn vị.
2. **Phân loại lỗi**: thiếu, format sai, sai dấu/miền, quá precision/scale, về 0 sau làm tròn, sai chính sách làm tròn hay lệch đối soát.
3. **Đánh dấu dòng hợp lệ/quarantine** theo hợp đồng; một dòng có nhiều lý do lỗi vẫn là **một bản ghi cách ly**, còn các `reason_code` có thể lưu thành danh sách.
4. **Truy nguồn lỗi**: payload nguồn sai, mapping dấu tiền, thay đổi định dạng địa phương, cast sớm thành `NUMERIC(p,s)`, phép JOIN nhân bản dòng, hoặc làm tròn ở sai bước.
5. **Sửa đúng nơi phát sinh**, chạy lại idempotent, đối soát số dòng và tập khóa, kiểm tra cả `amount_pre_round` và `amount_published`.
6. **Giám sát theo nguồn, phiên bản và thời gian**: tỷ lệ sai format, số trường hợp tie rounding, số tiền chênh lệch, số dòng cách ly, phần dữ liệu không đo được, SLA công bố.

Ví dụ một API mới chuyển chuỗi `'1234.56'` sang `'1.234,56'` theo định dạng địa phương. Regex hiện tại sẽ tăng `invalid_format_rows`; đây có thể là **thay đổi contract** chứ không hẳn giá trị tiền sai. Nếu chủ nguồn phê duyệt định dạng mới, hãy tạo **quy tắc/phiên bản parse mới và kiểm thử song song**, không tự thay dấu phẩy/dấu chấm theo suy đoán vì `'1,234'` có thể mang hai nghĩa.

Theo dõi cả **số tiền bị ảnh hưởng**, không chỉ tỷ lệ dòng lỗi: 1 lỗi trên 100.000 dòng có thể là giao dịch rất lớn. Với báo cáo tiền, tuyệt đối không ghi nhãn metric chứa dữ liệu cá nhân hoặc nội dung nhạy cảm; lưu liên kết đến bằng chứng trong kho audit được phân quyền.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Cast chuỗi ngay sang `NUMERIC(18,2)` rồi mới kiểm tra | Scale gốc có thể đã bị làm tròn và không truy ra lỗi biểu diễn | Kiểm tra `amount_raw` trước, giữ raw và rule version |
| Dùng `double` cho tiền | Có sai số biểu diễn nhị phân, ảnh hưởng kiểm tra bằng nhau/làm tròn | Dùng `NUMERIC`/`BigDecimal` và hợp đồng rõ |
| Cho rằng `0` là `NULL` | Trộn lỗi thiếu với giá trị 0 có thật | Đo completeness và validity riêng |
| Chỉ kiểm tra tiền dương trước làm tròn | `0.49` thành 0 VND vẫn được phát hành | Kiểm tra cả kết quả sau làm tròn |
| Chỉ định `scale`, không nêu rounding mode | Hai hệ thống cho kết quả khác tại điểm giữa | Quy định rõ `HALF_UP/HALF_EVEN` và kiểm thử số âm |
| Làm tròn theo dòng ở một tầng, theo đơn ở tầng khác | Tổng tiền lệch dù dữ liệu nguồn giống nhau | Chốt thứ tự phép tính và đối soát cùng mức hạt |
| Tăng dung sai để qua gate | Che nguyên nhân sai làm tròn hoặc sai tiền | Điều tra, phiên bản hóa công thức; ngoại lệ có phê duyệt |
| Không đo dữ liệu bị loại | Báo cáo đầu ra có vẻ hoàn hảo nhưng mất giao dịch | Lưu quarantine, đối soát số dòng, khóa và giá trị |
| So trực tiếp tiền khác đơn vị | Báo sai hoặc bỏ sót sai lệch | Chuẩn hóa currency, tỷ giá, ngày hiệu lực và phương pháp rounding |

## 12. Bài thực hành

Một batch chứa 10 sự kiện tiền VND:

| `event_id` | Loại | `amount_raw` |
|---|---|---|
| E01 | SALE | `100.49` |
| E02 | SALE | `100.50` |
| E03 | SALE | `0.49` |
| E04 | SALE | `-1.25` |
| E05 | REFUND | `-10.50` |
| E06 | REFUND | `-0.49` |
| E07 | SALE | `1,000.00` |
| E08 | SALE | `12.34567` |
| E09 | SALE | ` 25.50 ` |
| E10 | SALE | `NULL` |

Giả định tất cả `currency_code='VND'`, `event_id` duy nhất, và hợp đồng giống mục 5: số nguyên tối đa 13 chữ số, phần lẻ tối đa 4, `SALE > 0`, `REFUND < 0`, làm tròn `HALF_UP` về đồng nguyên, kết quả không được bằng 0.

**Yêu cầu:**

1. Phân loại `PASS/FAIL` cho từng sự kiện và nêu mã lỗi nếu `FAIL`.
2. Tính số dòng hợp lệ, số dòng lỗi khác nhau, tỷ lệ lỗi toàn batch.
3. Tính **tổng tiền đã làm tròn của các sự kiện PASS**; không được cộng các dòng FAIL.
4. Với hai dòng có giá trị `10.50` mỗi dòng, chứng minh số tiền đơn hàng khác nhau nếu làm tròn trước/sau tổng.
5. Vì sao `1.2300` có thể hợp lệ về độ chính xác giá trị đến hai chữ số nhưng lại lỗi nếu hợp đồng giới hạn **biểu diễn chuỗi** tối đa hai chữ số?
6. Nêu ít nhất ba thông tin cần lưu để điều tra trường hợp PostgreSQL và Java cho kết quả khác nhau.

### Đáp án tham khảo

1. `E01 PASS → 100`; `E02 PASS → 101`; `E03 FAIL (ZERO_AFTER_ROUNDING)`; `E04 FAIL (SALE_AMOUNT_NOT_POSITIVE)`; `E05 PASS → -11`; `E06 FAIL (ZERO_AFTER_ROUNDING)`; `E07 FAIL (INVALID_DECIMAL_FORMAT_OR_SCALE: dấu phẩy)`; `E08 FAIL (INVALID_DECIMAL_FORMAT_OR_SCALE: năm chữ số lẻ)`; `E09 PASS → 26`; `E10 FAIL (MISSING_AMOUNT)`.
2. **4 dòng PASS**, **6 dòng FAIL** trên 10 dòng; tỷ lệ lỗi `6 / 10 × 100 = 60%`. Trong bộ mẫu này, mỗi dòng FAIL có một nguyên nhân chính; dữ liệu thực có thể có nhiều lý do trên cùng một dòng.
3. Tổng tiền của dòng PASS là `100 + 101 - 11 + 26 = 216 VND`. Đây là tổng tiền ròng theo dấu đã quy định, không phải doanh thu chỉ tính `SALE`.
4. `ROUND(10.50,0)+ROUND(10.50,0)=22`; `ROUND(10.50+10.50,0)=21`. Khác **1 VND** do thứ tự làm tròn.
5. `1.2300` có giá trị số **1.23** nên chính xác ở mức 0,01; nhưng chuỗi có **4 chữ số lẻ**, vi phạm định dạng “tối đa 2 chữ số”.
6. Nên lưu **giá trị raw**, `rule_id` và phiên bản, `rounding_mode`, `scale`, **bước làm tròn**, `run_id`/`batch_id`, phiên bản SQL/Java, đơn vị tiền, kết quả trước/sau làm tròn và snapshot/nguồn đối soát.

## 13. Tổng kết

Kiểm tra số đúng nghĩa là **kiểm tra trước khi ép kiểu → xác thực miền, dấu và đơn vị → kiểm tra precision/scale ở mức được yêu cầu → áp đúng rounding mode và thời điểm làm tròn → kiểm tra kết quả sau biến đổi → đối soát với nguồn có thẩm quyền**. Hãy giữ dữ liệu raw, tử số/mẫu số chỉ số, phiên bản quy tắc, lý do cách ly và dấu vết pipeline. Một giá trị số được lưu thành công không mặc nhiên là **hợp lệ**, và một kết quả làm tròn nhất quán trong nội bộ chưa chắc là **chính xác về mặt nghiệp vụ**.
