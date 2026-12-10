# Chuẩn hóa số, dấu phân cách và định dạng theo địa phương

Một nguồn gửi `1.234,56` và một nguồn khác gửi `1,234.56`. Cả hai có thể đang nói về **một nghìn hai trăm ba mươi bốn phẩy năm sáu**. Nhưng chuỗi `1,234` lại có thể có giá trị **1,234** (một phẩy hai ba bốn) theo một hợp đồng nguồn, hoặc **1.234** (một nghìn hai trăm ba mươi bốn) theo một hợp đồng khác. Nếu pipeline chỉ xóa mọi dấu chấm, dấu phẩy hoặc tự đoán định dạng, giá trị có thể sai **gấp 1.000 lần** mà vẫn vượt qua bước ép kiểu.

Bài thuộc chương **Chuẩn hóa dữ liệu** của mô-đun **DATA_QUALITY**. Mô-đun đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; người học thực hành data profiling, quy tắc và chỉ số chất lượng, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline bằng SQL/Java. Chủ đề này đi sâu vào **chuẩn hóa số và dấu phân cách theo địa phương (locale)**: làm rõ cách đọc chuỗi số, kiểm soát độ chính xác thập phân, lưu giá trị chuẩn và bảo toàn dấu vết để kiểm toán.

> **Nguyên tắc:** Trước khi đọc một chuỗi thành số, phải biết **chuỗi thuộc hợp đồng định dạng nào**. Chuẩn hóa đúng là một phép biến đổi **có điều kiện, có thể giải thích và kiểm thử được**; không phải thay thế ký tự tùy ý cho tới khi ép kiểu thành công.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dấu thập phân**, **dấu phân nhóm hàng nghìn**, **dấu âm**, khoảng trắng và ký tự Unicode trong chuỗi số.
2. Giải thích vì sao một chuỗi giống nhau có thể biểu thị **nhiều giá trị khác nhau** khi locale chưa được xác nhận.
3. Thiết kế hợp đồng chuẩn hóa gồm `locale_tag`, đơn vị/đồng tiền, precision, scale, quy tắc khoảng trắng, định dạng số và hành động khi mơ hồ.
4. Kiểm tra **định dạng nguồn trước khi chuyển kiểu**; phân loại `MISSING`, `UNKNOWN_LOCALE`, `INVALID_FORMAT` và `OVER_PRECISION`.
5. Dùng `NUMERIC` của PostgreSQL và `BigDecimal` của Java 17+ để lưu số thập phân chính xác mà không làm tròn ngoài hợp đồng.
6. Viết truy vấn profiling theo nguồn/locale, đối soát `raw → parsed → published` và phát hiện thay đổi định dạng sau deploy.
7. Phân biệt **chuẩn hóa số** với **quy đổi đơn vị, tỷ giá, tính phần trăm và làm tròn nghiệp vụ**.
8. Thiết lập metric, quality gate, quarantine, kiểm thử hồi quy và bài tập xử lý các chuỗi dễ gây nhầm lẫn.

## 2. Ba thứ thường bị trộn lẫn: giá trị, biểu diễn và ý nghĩa

Một giá trị số có ít nhất ba lớp:

| Lớp | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| **Biểu diễn văn bản** | `1.234,56`, `1,234.56` | Những ký tự nào thể hiện dấu nhóm và dấu thập phân? |
| **Giá trị số chuẩn** | `1234.56` | Giá trị thập phân chính xác sau khi giải mã theo hợp đồng là gì? |
| **Ngữ nghĩa nghiệp vụ** | `1234.56 USD`, `1234.56 kg`, `12.3456%` | Đó là tiền, khối lượng, tỷ lệ hay số lượng? Có quy tắc miền/làm tròn nào? |

Hai chuỗi văn bản khác nhau có thể cho **cùng giá trị số** sau chuẩn hóa; nhưng không được suy ra hai giá trị cùng ý nghĩa nếu khác **đơn vị đo, đồng tiền hoặc thời điểm**.

- **Validity:** định dạng nguồn có khớp với chuẩn đã công bố không?
- **Consistency:** cùng đại lượng có được biểu diễn/chuyển đổi nhất quán giữa các tầng không?
- **Accuracy:** giá trị cuối cùng có đúng với chứng từ hoặc thực tế có thẩm quyền không?
- **Completeness:** có đủ giá trị và metadata locale/đơn vị cần để giải nghĩa không?
- **Uniqueness:** một sự kiện có bị nạp hai lần khiến tổng tiền bị nhân đôi không?
- **Timeliness:** bản dữ liệu chuẩn hóa có đến kịp thời điểm người dùng cần không?

Vì vậy, việc `CAST` chạy thành công **không chứng minh dữ liệu đúng**. Chuỗi có thể được đọc theo **sai locale** mà vẫn trở thành một số hợp lệ.

## 3. Dấu phân cách theo địa phương

### 3.1. Một số quy ước điển hình

| Locale/hợp đồng minh họa | Dấu thập phân | Dấu nhóm thường gặp | Cách viết 1234,56 theo ký pháp Việt |
|---|---|---|---|
| `vi-VN` (hợp đồng bài học) | Dấu phẩy `,` | Dấu chấm `.` | `1.234,56` |
| `en-US` (hợp đồng bài học) | Dấu chấm `.` | Dấu phẩy `,` | `1,234.56` |
| Một số quy ước dùng khoảng trắng | Dấu phẩy `,` | Dấu cách hoặc NBSP/narrow NBSP | `1 234,56` hoặc `1 234,56` |
| `hi-IN` theo kiểu nhóm Ấn Độ | Dấu chấm `.` | Dấu phẩy với nhóm 3 rồi nhóm 2 | `1,23,456.78` là 123456,78 |

Các ví dụ này để **nhận diện sự khác biệt**, không khẳng định mọi phần mềm/người dùng trong một quốc gia đều xuất dữ liệu y hệt. Hợp đồng của từng hệ thống nguồn mới là thẩm quyền quyết định. Đặc biệt, `fr-FR` hoặc các nguồn dùng dấu cách có thể sử dụng ký tự **U+00A0 (NO-BREAK SPACE)** hoặc **U+202F (NARROW NO-BREAK SPACE)** thay vì dấu cách ASCII; mắt người dễ thấy giống nhau nhưng byte khác nhau.

Trong bài, bộ parser thực hành **chỉ hỗ trợ hai định dạng đã phê duyệt**: `vi-VN` và `en-US`, dấu âm `-` ASCII, dấu phân nhóm tùy chọn, phần thập phân tối đa bốn chữ số. Muốn hỗ trợ nguồn có dấu nhóm khác phải thêm **rule/version riêng và bộ kiểm thử tương ứng**; không lặng lẽ xóa mọi ký tự trắng.

### 3.2. Cùng chuỗi nhưng hai giá trị

| Chuỗi nguồn | Nếu định dạng `vi-VN` | Nếu định dạng `en-US` |
|---|---:|---:|
| `1,234` | 1.234 | 1234 |
| `1.234` | 1234 | 1.234 |
| `1.234,56` | 1234.56 | Không đạt quy tắc của bài |
| `1,234.56` | Không đạt quy tắc của bài | 1234.56 |
| `1234,5` | 1234.5 | Không đạt quy tắc của bài |
| `1234.5` | Không đạt quy tắc của bài | 1234.5 |

**Lưu ý:** Dấu phẩy trong bảng tiếng Việt và dấu chấm trong giá trị chuẩn là hai **cách biểu diễn**. Khi lưu dưới kiểu `NUMERIC`, số không mang dấu nhóm hoặc locale; ký pháp chuẩn như `1234.56` chỉ là dạng văn bản bất biến để truyền/so sánh.

Nếu nguồn gửi `1,234` **mà không biết locale**, trạng thái đúng không phải `1234` cũng không phải `1.234`, mà là **`UNKNOWN_LOCALE` hoặc `AMBIGUOUS_FORMAT`** theo hợp đồng. Đừng đoán dựa trên “giá trị trông hợp lý” rồi ghi đè dữ liệu gốc.

### 3.3. Dấu âm, khoảng trắng và ký hiệu

Các chuỗi cần xử lý có ý thức:

- `-123,45`: có thể hợp lệ theo `vi-VN`; có hợp lệ **về nghiệp vụ** không còn tùy trường là hoàn tiền, doanh thu, số lượng...
- `(123.45)`: một số hệ thống kế toán dùng ngoặc cho giá trị âm, nhưng bộ parser bài này **không hỗ trợ** nếu chưa có rule riêng.
- `+123.45`: dấu cộng tường minh; không được tự cho qua nếu hợp đồng chỉ cho dấu trừ tùy chọn.
- `1 234,56`: có thể chứa NBSP; không nên dùng `REPLACE(text, ' ', '')` với kỳ vọng đã xử lý mọi loại khoảng trắng.
- `−123.45` dùng dấu trừ Unicode U+2212, **khác byte** với `-123.45` ASCII.
- `1e3`, `1E+3`: ký pháp khoa học; không có trong định dạng nhập liệu minh họa, dù một số ngôn ngữ lập trình hiểu được.
- `NaN`, `Infinity`: không phải giá trị tiền hoặc số lượng được phép theo hợp đồng thông thường.

**Quy tắc:** xác thực toàn bộ chuỗi sau những bước tiền xử lý được duyệt. Chỉ hỗ trợ thêm các dạng khác khi có **nguồn, ý nghĩa và phép chuyển đổi được xác minh**.

## 4. Thiết kế hợp đồng chuẩn hóa: trước khi viết một dòng SQL

Ví dụ pipeline thu thập giao dịch từ hai nguồn:

```text
raw_amount_events(
    batch_id TEXT,
    row_id TEXT,
    source_system TEXT,
    locale_tag TEXT,
    amount_raw TEXT,
    currency_code TEXT,
    amount_kind TEXT,
    ingested_at TIMESTAMPTZ
)
```

Một bộ quy tắc minh họa:

| Thuộc tính | Quy định |
|---|---|
| `rule_id` | `LOCALE_DECIMAL_PARSE` |
| `rule_version` | `1.0.0` |
| Mức hạt | Một dòng raw duy nhất theo `(batch_id, row_id)` |
| Locale hợp lệ | Chỉ `vi-VN`, `en-US`; lấy từ metadata nguồn đã có hợp đồng |
| Dấu thập phân | `,` với `vi-VN`; `.` với `en-US` |
| Dấu nhóm | `.` với `vi-VN`; `,` với `en-US`; **nhóm ba chữ số** |
| Dấu | `-` tùy chọn ở đầu; `+` và ngoặc âm không được hỗ trợ |
| Phần nguyên | Tối đa **14 chữ số**, không tính dấu phân nhóm hoặc dấu âm |
| Phần lẻ | Tối đa **4 chữ số**, nếu có dấu thập phân thì phải có ít nhất 1 chữ số |
| Khoảng trắng | Chỉ cho phép dấu cách ASCII U+0020 ở **đầu/cuối**, rồi cắt; không cho dấu cách giữa số |
| Biểu diễn chuẩn | Chuỗi `-1234.56` hoặc `1234.56`, **không có dấu nhóm** |
| Kiểu số chuẩn | `NUMERIC(18,4)` (PostgreSQL) / `BigDecimal` (Java) |
| Khi thiếu `amount_raw` | `MISSING_AMOUNT`; không tự đổi thành 0 |
| Khi thiếu hoặc lạ `locale_tag` | `UNKNOWN_LOCALE`; không đoán định dạng |
| Khi sai pattern | `INVALID_FORMAT`; giữ raw để điều tra |
| Khi vượt precision | `OVER_PRECISION`; không ép xuống kiểu nhỏ hơn |
| Mốc và chứng cứ | `batch_id`, `row_id`, `source_system`, `rule_version`, `checked_at` |

**Đây là hợp đồng dạy học, không phải chuẩn quốc tế bắt buộc.** Nguồn có thể quy định tối đa hai chữ số lẻ, không cho dấu nhóm, có phần trăm, có số âm theo ngoặc hoặc có ký pháp khoa học. Khi đó tạo rule/phiên bản phù hợp thay vì ép mọi nguồn theo cấu hình trên.

### 4.1. Một chuỗi số không mang theo đơn vị

`12,50` theo `vi-VN` là số thập phân **12.50**, nhưng chưa có nghĩa là **12,50 VND**. Phải giữ mã tiền `VND/USD` hoặc đơn vị `kg/g` trong một trường riêng. Không tự suy đồng tiền từ locale: một người dùng Việt Nam vẫn có thể nhập giao dịch USD; một nguồn `en-US` vẫn có thể gửi VND.

**Chuẩn hóa biểu diễn** diễn ra trước **quy đổi đơn vị/tỷ giá**. Ví dụ:

```text
amount_raw = '12,50'
locale_tag = 'vi-VN'
currency_code = 'USD'
             │ parse theo vi-VN
             ▼
amount_decimal = 12.50
currency_code  = USD
             │ dùng quote USD→VND đã được phê duyệt
             ▼
amount_vnd = 312500 (nếu tỷ giá minh họa 25000 VND/USD)
```

Không được gọi phép `parse` là đã đổi USD sang VND: chúng là hai bước độc lập với hai hợp đồng và nguồn chứng cứ khác nhau.

## 5. Quy trình chuẩn hóa an toàn theo từng bước

Đối với mỗi dòng:

1. **Giữ raw bất biến:** lưu `amount_raw` gốc, locale tag, nguồn, khóa vết, đơn vị/đồng tiền, thời gian và phiên bản schema.
2. **Xác thực metadata:** `locale_tag` có nằm trong danh mục hỗ trợ và có đáng tin theo hợp đồng nguồn không? Nếu không, trả `UNKNOWN_LOCALE`.
3. **Xử lý khoảng trắng đã phê duyệt:** trong bài chỉ cắt dấu cách ASCII đầu/cuối; không tự xóa các ký tự lạ ở giữa.
4. **Xác thực chuỗi đầy đủ:** dấu âm, số chữ số phần nguyên, dấu nhóm đúng từng cụm, dấu thập phân đúng và phần lẻ theo giới hạn.
5. **Chuyển sang biểu diễn bất biến:** xóa **chỉ dấu nhóm của locale đã xác định**, đổi **chỉ dấu thập phân tương ứng** thành `.`.
6. **Kiểm tra precision trước khi cast:** số chữ số phần nguyên phải phù hợp `NUMERIC(18,4)`; chặn thay vì làm tròn âm thầm.
7. **Parse vào số thập phân chính xác:** `NUMERIC`/`BigDecimal`; không dùng `float/double` cho tiền hay giá trị đòi hỏi chính xác thập phân.
8. **Kiểm tra miền nghiệp vụ riêng:** ví dụ số lượng ≥ 0, phí không âm hoặc hoàn tiền phải âm, đồng tiền thuộc miền.
9. **Làm tròn/chuyển đơn vị theo hợp đồng khác khi cần:** giữ cả giá trị trước/sau, mode và phiên bản.
10. **Ghi kết quả và bằng chứng:** status, reason code, số chuẩn, raw, version, snapshot, metric, hành động accepted/quarantine.

Một sơ đồ xử lý:

```text
RAW: original string + source locale + unit
       │
       ├── missing/unknown locale ─────────────────► QUARANTINE / UNKNOWN
       ▼
Strict lexical validation
       ├── malformed grouping / extra punctuation ─► INVALID_FORMAT
       ▼
Locale-aware normalization
       ├── too many integer/fraction digits ───────► OVER_PRECISION
       ▼
Exact decimal parse (NUMERIC / BigDecimal)
       ├── domain / sign / currency rule fails ────► BUSINESS_INVALID
       ▼
Canonical typed value + raw lineage
       │
       ├── approved unit/FX/rounding transformations
       ▼
ACCEPTED → FACT → reconciliation + monitoring
```

### 5.1. Vì sao không “thử parse cả hai locale”?

Một giải thuật nguy hiểm là thử đọc `vi-VN`; nếu lỗi thì thử `en-US`; nếu cả hai thành công thì chọn cách đầu. Với `1,234`, **cả hai cách đều có thể thành công nhưng cho hai giá trị khác**. Kết quả lúc này phụ thuộc **thứ tự fallback**, không phụ thuộc dữ liệu nguồn thực sự muốn nói gì.

Các nguồn không gửi metadata locale có thể cần cách giải quyết qua **schema nguồn, hợp đồng API, loại file, cấu hình theo version hoặc xác minh bên cung cấp**. Nếu không thể biết chắc và kết quả khác nhau có ý nghĩa, **quarantine/UNKNOWN** an toàn hơn là tự đoán.

### 5.2. Vì sao không xóa tất cả dấu chấm và phẩy?

Ví dụ:

```text
Input vi-VN:      1.234,56
Replace all . , : 123456        (sai; mất dấu thập phân)
Correct parse:    1234.56

Input en-US:      1,234.56
Xóa hết dấu phẩy: 1234.56        (đúng *chỉ khi* đã xác thực en-US)
Nhưng input:      12,34.56
Xóa dấu phẩy:     1234.56        (trông đúng, nhưng grouping gốc bị lỗi)
```

Nghĩa là **thứ tự bắt buộc**: kiểm tra dạng gốc **rồi** chuẩn hóa. Nếu bỏ qua bước kiểm tra, những chuỗi sai như `12,34.56` vẫn có thể trở thành số hợp lệ, làm mất bằng chứng lỗi nguồn.

## 6. Decimal precision, scale và làm tròn

### 6.1. Precision/scale là vấn đề khác dấu phân cách

Kiểu `NUMERIC(18,4)` lưu tối đa **18 chữ số thập phân**, trong đó có **4 chữ số bên phải dấu thập phân**, tức phần nguyên tối đa 14 chữ số theo khai báo thông thường.

| Chuỗi nguồn | Locale | Giá trị số | Kết luận về biểu diễn |
|---|---|---|---|
| `1.234,56` | `vi-VN` | 1234.56 | Hợp lệ, 2 chữ số phần lẻ |
| `1.234,5600` | `vi-VN` | 1234.5600 | Hợp lệ trong hợp đồng cho tối đa 4 chữ số |
| `1.234,56789` | `vi-VN` | — | Không hợp lệ: **5** chữ số lẻ |
| `1,2300` | `vi-VN` | 1.2300 | 4 chữ số trong biểu diễn nhưng giá trị bằng 1.23 |
| `123456789012345` | `en-US` | — | Vượt 14 chữ số nguyên, không tự làm tròn |
| `123.456.789.012.345,67` | `vi-VN` | — | Cách nhóm đúng nhưng phần nguyên 15 chữ số, vượt precision |

Việc `1,2300` có 4 chữ số lẻ **không đồng nghĩa** giá trị thiếu chính xác. Nếu rule chỉ cho tối đa 2 chữ số **trong chuỗi nguồn**, nó sai biểu diễn. Nếu rule yêu cầu giá trị có thể lưu chính xác đến `0.01`, nó có thể được coi là đúng về **giá trị** vì `1.2300 = 1.23`. Phải phân biệt hai rule.

### 6.2. Cast trước khi kiểm tra có thể làm mất lỗi gốc

Trong PostgreSQL, ép `1.23456` sang `NUMERIC(18,4)` sẽ **làm tròn** theo semantics của kiểu. Nếu hợp đồng cấm hơn 4 chữ số thập phân, thao tác đó làm mất dấu vết rằng nguồn gửi 5 chữ số.

```sql
SELECT
    '1.23456'::NUMERIC(18,4) AS cast_value,
    -- Kết quả PostgreSQL: 1.2346
    ROUND(2.5::NUMERIC, 0) AS positive_half,
    ROUND(-2.5::NUMERIC, 0) AS negative_half;
    -- Kết quả: 3 và -3
```

Trong PostgreSQL, `ROUND(numeric, scale)` làm tròn giá trị `NUMERIC` tại trường hợp đúng giữa hai mức theo hướng **xa số 0**. Java `BigDecimal.setScale(..., RoundingMode.HALF_UP)` có hành vi tương ứng cho các ví dụ số trên. Tuy nhiên, **không có chế độ làm tròn đúng cho mọi nghiệp vụ**: `HALF_EVEN`, `HALF_UP`, `DOWN` và thời điểm làm tròn phải do hợp đồng xác nhận.

**Chuẩn hóa số không tự cho phép làm tròn.** Bộ parser ở bài này chấp nhận tối đa bốn chữ số lẻ, giữ nguyên giá trị thập phân; việc làm tròn về 2 chữ số tiền hoặc 0 chữ số VND diễn ra **ở bước nghiệp vụ riêng** và phải lưu version.

### 6.3. Số thập phân chính xác khác `double`

`double/float` biểu diễn nhị phân, không chính xác cho nhiều giá trị thập phân như 0.1. Không dùng so sánh `double == 0.3` hoặc cộng tiền bằng `double` rồi kết luận đây là giá trị gốc chính xác.

Trong Java:

```java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
System.out.println(a.add(b)); // 0.3

double x = 0.1 + 0.2;
System.out.println(x == 0.3); // false
```

Tạo `BigDecimal` từ **chuỗi chuẩn**, không dùng `new BigDecimal(0.1)`. Với SQL, ưu tiên `NUMERIC/DECIMAL` khi cần giữ số thập phân chính xác.

## 7. PostgreSQL: tạo bảng dữ liệu thô và kiểm tra định dạng

Ví dụ dùng **PostgreSQL 15+**. `$1` là tham số `batch_id`. Để mã SQL có thể thực hiện và không dựa vào thư viện locale tùy môi trường, chúng ta viết **pattern riêng** cho hai hợp đồng đầu vào.

### 7.1. Lưu raw dưới dạng chuỗi

```sql
CREATE TABLE raw_amount_events (
    batch_id TEXT NOT NULL,
    row_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    locale_tag TEXT,
    amount_raw TEXT,
    currency_code TEXT,
    amount_kind TEXT,
    ingested_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id, row_id)
);
```

**Quan trọng:** nếu nguồn là CSV, cần parser CSV đúng chuẩn dấu trích dẫn, dấu phẩy delimiter và encoding **trước** khi đọc cột `amount_raw`. Không thể tự `SPLIT(',')` trên một dòng CSV chứa giá trị `"1,234.56"` rồi kết luận lỗi locale. Lớp tách **trường dữ liệu** và lớp diễn giải **dấu phân cách bên trong số** là hai nhiệm vụ riêng.

Nếu hệ thống nguồn khai `source_system` nhưng không gửi `locale_tag` ở từng dòng, có thể gán locale từ một **hợp đồng/version được quản lý** theo nguồn và ghi rõ nguồn của giá trị gán. Không được tự lấy locale hiện tại của máy chủ xử lý.

### 7.2. Phân loại và tạo giá trị chuẩn theo locale

Bài minh họa dùng dấu nhóm ba chữ số, có thể **không dùng dấu nhóm**, dấu âm `-` tùy chọn, phần lẻ 1–4 chữ số nếu có. Đầu/cuối có thể có dấu cách ASCII, nhưng khoảng trắng nội bộ không hợp lệ.

```sql
WITH input_rows AS (
    SELECT
        batch_id, row_id, source_system,
        locale_tag, amount_raw, currency_code,
        NULLIF(BTRIM(amount_raw), '') AS amount_token
    FROM raw_amount_events
    WHERE batch_id = $1
),
lexical AS (
    SELECT
        *,
        CASE
            WHEN locale_tag = 'vi-VN'
             AND LENGTH(amount_token) <= 40
             AND amount_token ~
                '^-?([0-9]{1,14}|[0-9]{1,3}(\.[0-9]{3})+)(,[0-9]{1,4})?$'
                THEN REPLACE(REPLACE(amount_token, '.', ''), ',', '.')
            WHEN locale_tag = 'en-US'
             AND LENGTH(amount_token) <= 40
             AND amount_token ~
                '^-?([0-9]{1,14}|[0-9]{1,3}(,[0-9]{3})+)(\.[0-9]{1,4})?$'
                THEN REPLACE(amount_token, ',', '')
            ELSE NULL
        END AS canonical_token
    FROM input_rows
),
sized AS (
    SELECT
        *,
        CASE
            WHEN canonical_token IS NOT NULL
            THEN LENGTH(
                LTRIM(SPLIT_PART(canonical_token, '.', 1), '-')
            )
            ELSE NULL
        END AS integer_digits
    FROM lexical
),
classified AS (
    SELECT
        *,
        CASE
            WHEN amount_token IS NULL
                THEN 'MISSING_AMOUNT'
            WHEN locale_tag IS NULL
              OR locale_tag NOT IN ('vi-VN', 'en-US')
                THEN 'UNKNOWN_LOCALE'
            WHEN canonical_token IS NULL
                THEN 'INVALID_FORMAT'
            WHEN integer_digits > 14
                THEN 'OVER_PRECISION'
            ELSE 'OK'
        END AS parse_status
    FROM sized
)
SELECT
    batch_id, row_id, source_system,
    locale_tag, amount_raw, currency_code,
    parse_status, canonical_token,
    CASE
        WHEN parse_status = 'OK'
        THEN canonical_token::NUMERIC(18,4)
        ELSE NULL
    END AS amount_decimal
FROM classified
ORDER BY row_id;
```

**Tại sao truy vấn này an toàn hơn `CAST` trực tiếp?**

- `BTRIM` trong ví dụ chỉ loại dấu cách ASCII đầu/cuối theo cấu hình mặc định, không tự xóa NBSP hay dấu cách giữa số. Java ở mục 9 thực hiện cùng chính sách.
- Regex kiểm tra **toàn chuỗi**, đúng dấu phân nhóm theo locale và tối đa 4 chữ số phần lẻ, đồng thời giới hạn độ dài đầu vào.
- Chỉ khi pattern đúng mới xóa dấu phân nhóm tương ứng và thay dấu thập phân tương ứng. Ví dụ `1.234,56` → `1234.56`, còn `12.34,56` → `INVALID_FORMAT`.
- Sau khi chuẩn hóa, `integer_digits` kiểm tra phần nguyên tối đa 14 chữ số. Chuỗi được nhóm đúng nhưng vượt giới hạn số chữ số nguyên được phân loại `OVER_PRECISION`, không ép kiểu.
- Chỉ `parse_status='OK'` mới cast thành `NUMERIC(18,4)`; không biến `NULL` hoặc chuỗi sai thành số 0.
- `canonical_token` là **biểu diễn trung gian**, không phải dữ liệu gốc. Khi lưu vào metric store cần giữ `amount_raw` và `locale_tag` để truy vết.
- Ký pháp regex ở ví dụ dùng `[0-9]`, nghĩa là **chữ số ASCII**; các ký tự số khác như Arabic-Indic digits không được nhận nếu chưa có hợp đồng hỗ trợ.

**Giới hạn cần hiểu:** truy vấn chỉ kiểm tra cú pháp và khả năng biểu diễn số. Nó chưa chứng minh `locale_tag` **do nguồn gửi là đúng**, chưa kiểm tra tiền/đơn vị, chưa xác minh số tiền đúng chứng từ và chưa kiểm soát việc bản ghi bị nạp trùng hoặc mất.

### 7.3. Những chuỗi khó cần kiểm thử bằng bảng trường hợp

| `locale_tag` | `amount_raw` | Kết quả |
|---|---|---|
| `vi-VN` | `1.234,56` | `OK → 1234.5600` |
| `en-US` | `1,234.56` | `OK → 1234.5600` |
| `vi-VN` | `1,234` | `OK → 1.2340` |
| `en-US` | `1,234` | `OK → 1234.0000` |
| `vi-VN` | ` 25,50 ` | `OK → 25.5000` |
| `en-US` | `12,34.56` | `INVALID_FORMAT`, nhóm sai |
| `vi-VN` | `12.34,56` | `INVALID_FORMAT`, nhóm sai |
| `vi-VN` | `1234,56789` | `INVALID_FORMAT`, quá 4 chữ số lẻ |
| `en-US` | `1,234.5678` | `OK → 1234.5678` |
| `vi-VN` | `123.456.789.012.345,67` | `OVER_PRECISION` |
| Không có locale | `1,234` | `UNKNOWN_LOCALE` |
| `fr-FR` (chưa hỗ trợ) | `1 234,56` | `UNKNOWN_LOCALE` |
| `vi-VN` | `1 234,56` | `INVALID_FORMAT` (chứa NBSP) |
| `en-US` | `(1,234.56)` | `INVALID_FORMAT` (ngoặc âm chưa hỗ trợ) |
| `en-US` | `NULL` | `MISSING_AMOUNT` |

Nếu yêu cầu đầu vào **bắt buộc phải có hai chữ số thập phân**, cần phiên bản pattern riêng: hợp đồng hiện tại cố ý cho phép từ 0 đến 4 chữ số. Đừng dùng bộ kiểm thử chấp nhận hai chữ số rồi tự giả định quy tắc không đổi.

## 8. PostgreSQL: metric profiling, trạng thái và đối soát

Nên lưu **kết quả của mỗi lần parse** vào bảng có version, không chỉ sửa dữ liệu trong memory rồi bỏ chứng cứ:

```sql
CREATE TABLE dq_amount_parse_result (
    batch_id TEXT NOT NULL,
    row_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    locale_tag TEXT,
    parse_status TEXT NOT NULL,
    canonical_token TEXT,
    amount_decimal NUMERIC(18,4),
    rule_version TEXT NOT NULL,
    checked_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id, row_id),
    CHECK (parse_status IN (
        'OK', 'MISSING_AMOUNT', 'UNKNOWN_LOCALE',
        'INVALID_FORMAT', 'OVER_PRECISION'
    )),
    CHECK (
        (parse_status = 'OK' AND amount_decimal IS NOT NULL)
        OR (parse_status <> 'OK' AND amount_decimal IS NULL)
    )
);
```

Trong hệ thống cần lưu nhiều lần đánh giá trên cùng snapshot, dùng **`run_id` trong khóa audit append-only** thay vì cập nhật đè kết quả cũ. DDL trên là ví dụ **bảng trạng thái parse hiện hành cho một batch**, không thay thế lịch sử audit.

### 8.1. Theo dõi chất lượng theo nguồn và locale

```sql
SELECT
    source_system,
    locale_tag,
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'OK'
    ) AS parsed_ok_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'MISSING_AMOUNT'
    ) AS missing_amount_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'UNKNOWN_LOCALE'
    ) AS unknown_locale_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'INVALID_FORMAT'
    ) AS invalid_format_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'OVER_PRECISION'
    ) AS over_precision_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE parse_status <> 'OK'
        ) / NULLIF(COUNT(*), 0), 4
    ) AS rejected_pct
FROM dq_amount_parse_result
WHERE batch_id = $1
GROUP BY source_system, locale_tag
ORDER BY rejected_pct DESC NULLS LAST, source_system;
```

Mẫu số phải là **tập dòng nguồn được đánh giá**, cùng rule version và batch đã chốt. Nếu bảng kết quả chỉ ghi dòng lỗi mà không ghi dòng đạt, tỷ lệ sẽ sai. Không để `parse_status='OK'` che tình trạng chưa có dữ liệu nguồn: `checked_rows=0` cần được đối chiếu với lịch nạp và manifest.

### 8.2. Đối soát raw với kết quả parse

```sql
-- Phát hiện dòng raw chưa có kết quả phân loại trong batch.
SELECT
    r.source_system,
    COUNT(*) AS raw_without_parse_result
FROM raw_amount_events AS r
LEFT JOIN dq_amount_parse_result AS p
  ON p.batch_id = r.batch_id
 AND p.row_id = r.row_id
WHERE r.batch_id = $1
  AND p.row_id IS NULL
GROUP BY r.source_system;
```

Đừng chỉ kiểm tra chiều raw → parsed; còn phải tìm kết quả parse **không có raw tương ứng**, và kiểm tra `(batch_id,row_id)` unique. Khi so accepted → fact, cần một bản ghi fact cho mỗi dòng **được chấp nhận theo hợp đồng**; không yêu cầu mọi dòng raw sai format phải được phát hành.

### 8.3. Đối soát numeric canonical sau biến đổi

Giả sử bảng `fact_amount_events(batch_id,row_id,amount_decimal,currency_code)` chứa **một dòng fact cho mỗi dòng `OK` được phát hành**, có thể phát hiện số khác nhau:

```sql
SELECT
    p.batch_id,
    p.row_id,
    p.amount_decimal AS expected_decimal,
    f.amount_decimal AS published_decimal
FROM dq_amount_parse_result AS p
LEFT JOIN fact_amount_events AS f
  ON f.batch_id = p.batch_id
 AND f.row_id = p.row_id
WHERE p.batch_id = $1
  AND p.parse_status = 'OK'
  AND (
      f.row_id IS NULL
      OR f.amount_decimal IS DISTINCT FROM p.amount_decimal
  );
```

Truy vấn kiểm tra cùng giá trị `amount_decimal` **trước các chuyển đổi nghiệp vụ tiếp theo**. Nếu fact lưu **VND sau quy đổi** hoặc số tiền **đã làm tròn 0 chữ số**, phải so với công thức giá trị kỳ vọng **sau quy đổi/làm tròn**, không so trực tiếp với `amount_decimal` nguồn.

Trong môi trường thật, phải xét cả **dòng fact thừa, dòng fact bị lặp, currency mismatch và trạng thái quarantine**. Một phép `LEFT JOIN` một chiều không chứng minh toàn bộ bảo toàn dữ liệu.

## 9. Java 17+: parser nghiêm ngặt và BigDecimal

Java có `NumberFormat`, `DecimalFormat` và `Locale` để hiển thị/đọc số theo locale. Tuy nhiên, tùy cấu hình và API, một số parser định dạng **có thể chấp nhận tiền tố hợp lệ của chuỗi hoặc bỏ qua lỗi grouping**. Với data quality gate, nên dùng **kiểm tra toàn chuỗi + quy tắc nghiệp vụ rõ ràng** trước khi tạo `BigDecimal`.

Code sau cố ý đồng bộ quy tắc với PostgreSQL ở mục 7: chỉ cắt dấu cách ASCII đầu/cuối, áp pattern riêng cho `vi-VN`/`en-US`, tối đa 14 chữ số nguyên và 4 chữ số lẻ, không tự làm tròn dữ liệu sai:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Pattern;

public final class LocaleNumberNormalizer {
    public enum Status {
        OK, MISSING_AMOUNT, UNKNOWN_LOCALE,
        INVALID_FORMAT, OVER_PRECISION
    }

    public record Result(
        Status status,
        String canonicalToken,
        BigDecimal decimalValue
    ) {}

    // Matcher.matches() kiểm tra TOÀN BỘ chuỗi, không chỉ prefix.
    private static final Pattern VI = Pattern.compile(
        "-?([0-9]{1,14}|[0-9]{1,3}(\\.[0-9]{3})+)(,[0-9]{1,4})?"
    );
    private static final Pattern US = Pattern.compile(
        "-?([0-9]{1,14}|[0-9]{1,3}(,[0-9]{3})+)(\\.[0-9]{1,4})?"
    );

    public static Result parse(String localeTag, String raw) {
        // Chỉ cắt U+0020 ở đầu/cuối: giống BTRIM mặc định
        // trong hợp đồng SQL minh họa.
        String token = raw == null ? null
            : raw.replaceAll("^ +| +$", "");

        if (token == null || token.isEmpty()) {
            return new Result(Status.MISSING_AMOUNT, null, null);
        }

        Pattern rule;
        if ("vi-VN".equals(localeTag)) {
            rule = VI;
        } else if ("en-US".equals(localeTag)) {
            rule = US;
        } else {
            return new Result(Status.UNKNOWN_LOCALE, null, null);
        }

        if (token.length() > 40 || !rule.matcher(token).matches()) {
            return new Result(Status.INVALID_FORMAT, null, null);
        }

        String canonical;
        if ("vi-VN".equals(localeTag)) {
            canonical = token.replace(".", "").replace(',', '.');
        } else {
            canonical = token.replace(",", "");
        }

        String integerPart = canonical.contains(".")
            ? canonical.substring(0, canonical.indexOf('.'))
            : canonical;
        if (integerPart.startsWith("-"))
            integerPart = integerPart.substring(1);

        if (integerPart.length() > 14) {
            return new Result(Status.OVER_PRECISION, null, null);
        }

        BigDecimal exact = new BigDecimal(canonical)
            .setScale(4, RoundingMode.UNNECESSARY);
        return new Result(Status.OK, canonical, exact);
    }

    public static void main(String[] args) {
        System.out.println(parse("vi-VN", "1.234,56"));
        // OK: canonicalToken=1234.56, decimalValue=1234.5600

        System.out.println(parse("en-US", "1,234.56"));
        // OK: canonicalToken=1234.56, decimalValue=1234.5600

        System.out.println(parse("vi-VN", "1,234"));
        // OK: decimalValue=1.2340

        System.out.println(parse("en-US", "1,234"));
        // OK: decimalValue=1234.0000

        System.out.println(parse("en-US", "12,34.56"));
        // INVALID_FORMAT
    }
}
```

**Các điểm cần nhớ:**

- `Matcher.matches()` kiểm tra toàn chuỗi; không chấp nhận `123abc` chỉ vì tiền tố `123` hợp lệ.
- Java `String.replace(CharSequence, CharSequence)` sử dụng ký tự literal khi bỏ dấu nhóm, không phải regex.
- `setScale(4, RoundingMode.UNNECESSARY)` **không tự làm tròn**: với các chuỗi đã qua pattern, số chữ số lẻ ≤4 nên phép đặt scale là chính xác.
- `BigDecimal` lưu giá trị thập phân chính xác; `compareTo` so giá trị, còn `equals` phân biệt scale. Việc lưu thành `1234.5600` không có nghĩa raw đầu vào đã chứa bốn chữ số lẻ.
- Hợp đồng hai phía đều cho phép bỏ dấu cách ASCII đầu/cuối. Nguồn có tab, NBSP, dấu trừ Unicode hoặc số chữ số khác phải được xử lý bằng **rule mới**, không âm thầm nới validator.
- Trong production, cần trả thêm `row_id`, `rule_version`, `reason_code`, raw reference, thời điểm và mức độ nghiêm trọng; ví dụ chỉ minh họa logic parse.

### 9.1. Không dùng locale của máy chạy

Các dòng như:

```java
// Không phù hợp để xác định ý nghĩa dữ liệu từ nguồn:
java.util.Locale locale = java.util.Locale.getDefault();

// Chỉ định locale của hợp đồng, không lấy từ máy chủ:
java.util.Locale configured =
    java.util.Locale.forLanguageTag("vi-VN");
```

Ngay cả khi chọn locale bằng code, vẫn cần kiểm tra **nguồn thực tế có tuân thủ hợp đồng đó**. Locale cấu hình sai có thể cho ra số hợp lệ về cú pháp nhưng sai về giá trị; đây là **rủi ro accuracy** không thể phát hiện chỉ bằng `BigDecimal`.

### 9.2. Kiểm thử chéo PostgreSQL và Java

Một pipeline có thể dùng SQL ở staging và Java ở API. Cần bộ **golden test vectors** chạy trên **cả hai**:

| Trường hợp | SQL | Java | Kỳ vọng |
|---|---|---|---|
| `vi-VN / 1.234,56` | `1234.5600` | `1234.5600` | Cùng giá trị |
| `en-US / 1,234.56` | `1234.5600` | `1234.5600` | Cùng giá trị |
| `vi-VN / 1,234` | `1.2340` | `1.2340` | Cùng giá trị |
| `en-US / 1,234` | `1234.0000` | `1234.0000` | Cùng giá trị |
| `vi-VN / 12.34,56` | `INVALID_FORMAT` | `INVALID_FORMAT` | Cùng reason |
| `en-US / 12,34.56` | `INVALID_FORMAT` | `INVALID_FORMAT` | Cùng reason |
| `vi-VN / 123.456.789.012.345,67` | `OVER_PRECISION` | `OVER_PRECISION` | Cùng reason |
| `vi-VN / NULL` | `MISSING_AMOUNT` | `MISSING_AMOUNT` | Cùng reason |

Bổ sung các trường hợp **âm, 0, phần lẻ 4 chữ số, phần lẻ 5 chữ số, leading zero, trường locale không có, NBSP, dấu trừ Unicode và ký tự kiểm soát**. Một phép thay đổi thư viện/regex phải chạy lại toàn bộ test trước khi triển khai.

## 10. Định dạng hiển thị khác với dạng chuẩn lưu trữ

Có thể dùng **một số thập phân chuẩn** và hiển thị cho người dùng theo locale:

```text
Canonical numeric value: 1234.56

Display vi-VN: 1.234,56
Display en-US: 1,234.56
```

Đây là **formatting từ số sang chuỗi**, không phải parse chuỗi nguồn. Khi lưu trong API hoặc trao đổi giữa các hệ thống, ưu tiên:

- Trường số đã được định nghĩa chính xác theo schema, hoặc
- Chuỗi thập phân bất biến **không có dấu nhóm**, dùng dấu `.` làm dấu thập phân, kèm đơn vị/đồng tiền và precision/scale đã công bố.

Nếu gửi JSON với field chuỗi `"amount": "1.234,56"` nhưng không gửi locale, consumer có thể hiểu sai. Nếu gửi số JSON dạng `1234.56`, consumer dùng `double` có thể gặp vấn đề chính xác tiền ở bước sau; với các nghiệp vụ tiền, có thể dùng **chuỗi decimal bất biến**, **số nguyên theo đơn vị nhỏ nhất đã thống nhất**, hoặc schema decimal chuyên dụng, tùy hợp đồng giữa các hệ thống.

**Không gửi một chuỗi đã được thêm dấu phân nhóm như thể nó là một giá trị số chuẩn**. Dấu nhóm dành cho trình bày; canonical layer phải ổn định và có version.

## 11. Các trường hợp đặc biệt cần quy tắc riêng

### 11.1. Dấu khoảng trắng đặc biệt

Một số nguồn viết `1 234,56` bằng U+202F. Không nên làm:

```text
Xóa tất cả whitespace → parse ngay
```

Vì dấu cách có thể là dấu nhóm hợp lệ **ở nguồn này**, nhưng lại là ký tự lỗi ở nguồn khác. Cách làm an toàn là: định danh ký tự Unicode thực sự, biết locale/format source, kiểm tra vị trí nhóm, rồi mới chuyển đổi có version. Nếu chưa hỗ trợ, trả `UNSUPPORTED_FORMAT` hoặc `INVALID_FORMAT` thay vì tự chấp nhận.

### 11.2. Ký pháp Ấn Độ và quốc tế

`12,34,567.89` có thể hợp lệ theo một quy tắc nhóm kiểu Ấn Độ, nhưng **không đạt parser `en-US`** của bài vì nhóm `34` không có 3 chữ số. Không viết logic “mọi dấu phẩy đều phân nhóm nghìn” cho cả thế giới. Thêm source contract và golden tests cho từng quy tắc nhóm khi thực sự cần.

### 11.3. Phần trăm, tiền, số lượng và số điện thoại

- `12,5%` không chỉ là một số có dấu phẩy: parser phải biết dấu `%` và định nghĩa giá trị chuẩn là **12.5 điểm phần trăm** hay **0.125 tỷ lệ**, theo hợp đồng.
- `1.234,56 €` gồm số và ký hiệu tiền: tách đúng giá trị số và tiền tệ; không tự loại ký tự `€` mà quên lưu đơn vị.
- `00123` có thể là mã sản phẩm/ZIP/ID; **không nên chuyển thành số** nếu số 0 đầu là thành phần định danh.
- `+84 901 ...` là số điện thoại, **không phải** đại lượng để cộng/trừ. Dấu `+` và khoảng trắng mang ý nghĩa riêng.

Quy tắc đầu tiên là xác định trường thực sự chứa **đại lượng số học**. Không chuẩn hóa ID, mã hóa đơn, số điện thoại hoặc mã vùng như tiền hoặc số lượng.

### 11.4. Những đầu vào vừa hợp format vừa sai ngữ nghĩa

Một nguồn được cấu hình `en-US` nhưng thực tế đã đổi sang `vi-VN` có thể gửi `1,234`. Cả hai parser có thể nhận số này nhưng cho **giá trị khác nhau**. Regex không thể tự chứng minh locale đúng. Cần:

1. So với schema và phiên bản ứng dụng nguồn.
2. Xem thông báo thay đổi format, log triển khai và metadata file.
3. Profile phân bố giá trị và tỷ lệ từng dấu phân cách.
4. Đối chiếu một mẫu với chứng từ/nguồn có thẩm quyền.
5. Tạo phiên bản contract mới khi xác nhận thay đổi; không sửa dữ liệu cũ âm thầm.

Các cảnh báo phân bố chỉ là **tín hiệu điều tra**, không phải bằng chứng đủ để tự thay locale và sửa số tiền.

## 12. Thiết kế chỉ số chất lượng và cảnh báo bất thường

Một metric store nên lưu `dataset`, `batch_id`, `source_system`, `locale_tag`, `rule_id`, `rule_version`, `checked_at`, tử số, mẫu số, kết quả gate và liên kết tới bằng chứng.

| Metric | Định nghĩa | Dùng để làm gì? |
|---|---|---|
| `raw_rows` | Tổng dòng nhận của batch | Mẫu số đầu vào |
| `missing_amount_rows` | Raw `NULL` hoặc trắng theo hợp đồng | Completeness |
| `unknown_locale_rows` | Locale thiếu hoặc không hỗ trợ | Metadata quality và khả năng parse |
| `invalid_format_rows` | Không đạt pattern nguồn | Validity của biểu diễn |
| `over_precision_rows` | Số chữ số nguyên vượt khai báo | Chặn overflow/mất độ chính xác |
| `parsed_ok_rows` | Parse thành decimal chính xác | Mức bao phủ chuẩn hóa |
| `parse_reject_rows` | Tất cả trạng thái khác `OK` | Tập cần xử lý/quarantine |
| `parse_reject_pct` | `100 × parse_reject_rows / raw_rows` | Theo dõi tỷ lệ lỗi |
| `parse_result_coverage` | Số raw có đúng một kết quả parse / số raw | Không để mất dòng trước khi đo |
| `value_reconciliation_mismatch` | Giá trị published khác canonical sau rule tương ứng | Phát hiện biến đổi sai |
| `unexpected_separator_shift` | Tỷ lệ dấu phân cách thay đổi mạnh theo nguồn | Cảnh báo thay đổi format |
| `amount_exposure_of_rejected_rows` | Giá trị ảnh hưởng nếu tính được an toàn từ chứng cứ | Đánh giá rủi ro; không giả định giá trị khi chưa parse |

**Không cộng mọi lỗi rule rồi gọi đó là số bản ghi lỗi khác nhau** nếu một dòng có thể vi phạm nhiều rule. Với hệ thống lưu nhiều `reason_code` trên mỗi dòng, tính `distinct_rejected_rows` theo khóa nguồn.

### 12.1. Baseline và ngưỡng theo rủi ro

Ví dụ một nguồn `WEB_VN` từng gửi hơn **99,9%** số đạt parser `vi-VN` ở các batch đã chốt. Sau deploy, tỷ lệ sai format tăng từ **0,1%** lên **12%**, phần lớn là chuỗi `1,234.56`. Đây là tín hiệu nguồn có thể đổi format sang kiểu `en-US`, **không tự cho phép** pipeline đổi locale và tiếp tục phát hành.

Ngưỡng minh họa:

- Tập dữ liệu quyết toán tiền: **không chấp nhận** số tiền chưa parse được hoặc locale chưa xác minh; cần **BLOCK** tập/consumer bị ảnh hưởng.
- Bộ dữ liệu nghiên cứu không ảnh hưởng giao dịch: có thể **WARN + quarantine** các dòng lỗi, nếu consumer chấp thuận và công bố số dòng bị loại.
- Một thay đổi đột ngột của dấu nhóm theo nguồn có thể kích hoạt **điều tra sớm**, dù chưa vượt tỷ lệ lỗi toàn batch.
- Khi `raw_rows = 0`, tỷ lệ reject **không xác định**. Kiểm tra manifest/heartbeat, không đánh dấu `PASS` chỉ vì không có lỗi.

Ngưỡng cần có **người phê duyệt, phạm vi, version và mục đích sử dụng**. Không dùng “quality score” trung bình để bù một trường hợp số tiền bị hiểu sai gấp 1.000 lần.

## 13. Chống lỗi ở từng ranh giới pipeline

Một pipeline an toàn có thể có các cổng độc lập:

**Tại ingestion:**

- Xác nhận encoding UTF-8, schema file/API, delimiter của CSV, dấu quote/escape.
- Bảo toàn raw string, nguồn, locale metadata, hash/row ID và snapshot.
- Kiểm tra số dòng kỳ vọng và khóa duy nhất, tránh retry tạo bản sao.

**Tại validation/standardization:**

- Kiểm tra locale có hợp đồng; chạy strict parser có version.
- Tách `MISSING/UNKNOWN_LOCALE/INVALID_FORMAT/OVER_PRECISION`, giữ reason.
- Bảo đảm `amount_decimal` được tạo không có silent rounding và không dùng binary float cho tiền.

**Tại business transformation:**

- Kiểm tra sign/range, currency, unit, scale của kết quả công bố.
- Đổi đơn vị/tỷ giá theo nguồn và thời điểm có thẩm quyền, với rounding policy riêng.
- Giữ idempotency; không JOIN gây nhân dòng.

**Tại publication:**

- Đối soát raw → parsed → accepted/quarantine → fact.
- So giá trị theo **cùng đơn vị và đúng stage**, không so amount USD với VND.
- Giám sát reject rate theo nguồn/phiên bản và sự thay đổi separator.

Một chuỗi lỗi điển hình:

```text
Đối tác đổi "1.234,56" → "1,234.56" mà không đổi schema
    │
    ├─ strict vi-VN validator → INVALID_FORMAT, quarantine + alert
    │
    └─ nếu dùng "xóa dấu chấm và phẩy" → 123456, có thể qua numeric cast
                                      → sai tiền/khối lượng
                                      → báo cáo sai dù metric validity giả đẹp
```

**Đánh dấu FAIL sớm tốt hơn công bố số hợp lệ về kiểu nhưng sai ý nghĩa.** Quarantine cần có trách nhiệm xử lý, thời hạn và cơ chế replay; không âm thầm bỏ hết lỗi rồi báo rằng dữ liệu đầu ra đạt 100%.

## 14. Quy trình điều tra và sửa lỗi khi đổi định dạng nguồn

1. **Xác nhận sự cố:** khóa batch/source, thời gian, ví dụ raw, pattern vi phạm và rule version; không sửa dữ liệu gốc.
2. **Khoanh nhóm:** theo `source_system`, API version, locale, ngày, người gửi file, định dạng file, currency và loại sự kiện.
3. **Xác minh hợp đồng:** nguồn có quyền thay định dạng không? Metadata locale có được phát hành cùng giá trị không? Có thông báo schema change?
4. **Đối chiếu mẫu:** dùng chứng từ/nguồn dữ liệu có thẩm quyền để phân biệt parse sai với dữ liệu kinh tế thực sự thay đổi.
5. **Chốt quy tắc mới:** bổ sung locale hoặc pattern hợp lệ, định nghĩa conversion và kiểm thử các trường hợp mơ hồ.
6. **Chạy song song:** trên cùng snapshot, so phiên bản parser cũ/mới; đếm nhóm thay đổi `OK → FAIL`, `FAIL → OK` và thay đổi **giá trị số**.
7. **Duyệt và triển khai:** chỉ phát hành sau khi chủ nguồn và consumer xác nhận, có version, audit, chính sách restatement và rollback.
8. **Replay idempotent:** nạp lại những dòng đã quarantine, đối soát tập khóa, số dòng, tổng tiền sau đúng FX/rounding và thời điểm công bố.
9. **Theo dõi sau sửa:** reject rate, mismatch, tỷ lệ theo locale và tác động đến báo cáo lịch sử.

Khi hai bộ parser cho **hai giá trị số khác nhau trên cùng chuỗi**, tuyệt đối không tự chọn theo tỷ lệ xuất hiện của những giá trị khác. Cần chứng cứ từ nguồn; nếu không có, giữ trạng thái **AMBIGUOUS/UNKNOWN**.

## 15. Bài thực hành có đáp án

Giả sử một batch chứa **12 dòng số tiền**. Hợp đồng y hệt mục 4: `vi-VN/en-US`, tối đa 14 chữ số nguyên và 4 chữ số lẻ, nhóm ba chữ số, cho dấu trừ ở đầu, chỉ cắt ASCII space ở hai đầu. Tất cả số tiền có currency riêng trong metadata; bài tập này **chỉ đánh giá biểu diễn và giá trị số**, chưa quy đổi đồng tiền.

| Dòng | `locale_tag` | `amount_raw` |
|---|---|---|
| R01 | vi-VN | `1.234,56` |
| R02 | en-US | `1,234.56` |
| R03 | vi-VN | `1,234` |
| R04 | en-US | `1,234` |
| R05 | vi-VN | ` 25,50 ` |
| R06 | en-US | `12,34.56` |
| R07 | vi-VN | `12.34,56` |
| R08 | vi-VN | `1234,56789` |
| R09 | en-US | `-10.50` |
| R10 | không có | `1,234` |
| R11 | vi-VN | `123.456.789.012.345,67` |
| R12 | vi-VN | `NULL` |

**Yêu cầu:**

1. Phân loại trạng thái `OK/MISSING_AMOUNT/UNKNOWN_LOCALE/INVALID_FORMAT/OVER_PRECISION` của từng dòng và viết giá trị canonical với những dòng `OK`.
2. Tính số dòng `OK`, số dòng lỗi từng loại và tỷ lệ reject của batch.
3. Giải thích vì sao R03 và R04 có cùng chuỗi nhưng khác giá trị. R10 có thể tự chuyển thành một trong hai giá trị này không?
4. Với R05, tại sao dấu cách ngoài số được bỏ nhưng dấu cách giữa các nhóm sẽ bị lỗi theo hợp đồng này?
5. Vì sao không được ép `1234,56789` sang `NUMERIC(18,4)` rồi gọi là đạt?
6. Nếu một hệ thống công bố dữ liệu R01, R02, R03, R04, R05, R09 mà không chuyển đổi tiền tệ, tổng số học của các **giá trị canonical** là bao nhiêu? Tại sao kết quả số học đó **không tự là tổng tiền hợp lệ của báo cáo**?
7. Nêu ít nhất sáu trường audit/metric cần lưu và ba bước kiểm thử khi triển khai parser version mới.

### 15.1. Đáp án và giải thích

| Dòng | Trạng thái | Giá trị canonical hoặc lý do |
|---|---|---|
| R01 | `OK` | `1234.56` |
| R02 | `OK` | `1234.56` |
| R03 | `OK` | `1.234` |
| R04 | `OK` | `1234` |
| R05 | `OK` | `25.50` |
| R06 | `INVALID_FORMAT` | Dấu nhóm `12,34` sai chuẩn en-US |
| R07 | `INVALID_FORMAT` | Dấu nhóm `12.34` sai chuẩn vi-VN |
| R08 | `INVALID_FORMAT` | Phần thập phân có 5 chữ số |
| R09 | `OK` | `-10.50` |
| R10 | `UNKNOWN_LOCALE` | Chuỗi mơ hồ, không được đoán |
| R11 | `OVER_PRECISION` | Có 15 chữ số phần nguyên sau bỏ dấu nhóm |
| R12 | `MISSING_AMOUNT` | Giá trị `NULL` |

Có **6 dòng `OK`** và **6 dòng reject**, tỷ lệ reject **50%**. Các trạng thái reject gồm **3 `INVALID_FORMAT`, 1 `UNKNOWN_LOCALE`, 1 `OVER_PRECISION` và 1 `MISSING_AMOUNT`**.

**R03 so với R04:** Với `vi-VN`, dấu phẩy là dấu thập phân: `1,234 → 1.234`. Với `en-US`, dấu phẩy là dấu nhóm ba chữ số: `1,234 → 1234`. **R10** không có locale đáng tin, nên không thể giải nghĩa chắc chắn.

**R05:** Chỉ dấu cách ASCII ở đầu/cuối được phép bỏ; dấu cách giữa hai nhóm không nằm trong pattern. Muốn hỗ trợ nhóm bằng NBSP hoặc space phải có rule riêng để tránh nhận bừa dữ liệu sai.

**R08:** Nếu bỏ qua kiểm tra nguồn và ép kiểu, ta đã **làm tròn trước khi biết đầu vào vi phạm scale**. Bước parse phải phân loại `INVALID_FORMAT` và giữ raw để truy vết.

**Tổng số học của sáu dòng `OK`:**

```text
R01  1234.560
R02  1234.560
R03     1.234
R04  1234.000
R05    25.500
R09   -10.500
----------------
      3719.354
```

**3719.354 chỉ là tổng số học của các số canonical.** Nếu những dòng này thuộc **nhiều đồng tiền**, không được gọi đây là tổng doanh thu/tổng tiền hợp lệ cho đến khi đã kiểm tra currency, hướng dấu, tỷ giá, thời điểm và policy làm tròn. Trong nghiệp vụ chỉ chấp nhận `SALE > 0`, R09 còn có thể bị chặn ở bước **business validity** dù parser số đã `OK`.

Các trường nên lưu: `batch_id`, `row_id`, `source_system`, `locale_tag`, `amount_raw` (hoặc raw reference có phân quyền), `parse_status`, `canonical_token`, `amount_decimal`, `rule_id/version`, `checked_at`, `currency_code`, `reason_code`, `run_id` và `evidence_ref`. Khi đổi parser version: chạy **golden tests** trên cả SQL/Java, **dual-run** trên cùng snapshot để đếm đổi trạng thái và đổi giá trị, rồi **đối soát accepted/quarantine/fact** sau replay trước khi cho consumer sử dụng.

## 16. Ghi nhớ

Chuẩn hóa số theo địa phương là quá trình **biết hợp đồng locale → kiểm tra toàn bộ chuỗi nguồn → xác thực dấu thập phân, dấu nhóm, dấu âm và độ dài → chuyển sang dạng thập phân bất biến → parse bằng kiểu số chính xác → kiểm tra miền nghiệp vụ và đối soát đầu-cuối**. Đừng đoán locale bằng hình thức của chuỗi, đừng xóa dấu phân cách một cách mù quáng và đừng làm tròn âm thầm để qua validator. Giữ **raw, locale, rule version, giá trị chuẩn, trạng thái và bằng chứng nguồn** để phân biệt lỗi format với lỗi giá trị, kiểm toán được thay đổi và xử lý lại đúng những dòng bị ảnh hưởng.
