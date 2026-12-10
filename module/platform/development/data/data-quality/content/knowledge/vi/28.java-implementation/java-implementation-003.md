# Phân biệt lỗi chuyển đổi kiểu với lỗi chất lượng nghiệp vụ

Một hệ thống nhận chuỗi `"-200"` và chuyển đổi thành công sang `long`. Kết quả đó có phải dữ liệu thanh toán đúng không? **Không.** Một số âm hoàn toàn hợp lệ về mặt kiểu nhưng có thể vi phạm quy tắc **số tiền của sự kiện thanh toán PAID phải lớn hơn 0**. Ngược lại, chuỗi `"12x00"` không chuyển được thành số nguyên; không có cơ sở để tuyên bố giá trị này “vượt giới hạn tiền” hoặc “số tiền âm” khi chưa giải mã được giá trị.

Sự phân biệt này là nền tảng của bài **“Phân biệt lỗi chuyển đổi kiểu với lỗi chất lượng nghiệp vụ”** thuộc chương **Triển khai với Java** trong module **DATA_QUALITY**. Bài tập trung vào cách xây một pipeline Java 17 có trách nhiệm rõ ràng từ **raw input → kiểm tra cấu trúc/hiện diện → chuyển đổi kiểu → kiểm tra quy tắc nghiệp vụ → kiểm tra liên bản ghi/tham chiếu → đo lường và xử lý lỗi**. Người học sử dụng Java 17 và SQL PostgreSQL để kiểm tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời mà không đồng nhất **parse thành công** với **dữ liệu tốt**.

> **Nguyên tắc quan trọng nhất:** `NumberFormatException` hoặc `DateTimeParseException` nói rằng **chưa thể diễn giải đầu vào theo hợp đồng chuyển đổi**. Một `long`/`Instant` chuyển đổi thành công chỉ chứng minh **có giá trị thuộc kiểu đã định**, không chứng minh **giá trị phù hợp quy tắc kinh doanh, nguồn tham chiếu hay tình huống nghiệp vụ**.

Bài dùng các sự kiện giả lập, không chứa dữ liệu cá nhân hoặc giao dịch thực. Giá trị ngưỡng tiền, ngày báo cáo và quy tắc PAID chỉ phục vụ thực hành; sản phẩm thật phải dùng data contract đã được chủ sở hữu nghiệp vụ phê duyệt.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **không có giá trị**, **không phân tích được cú pháp**, **tràn phạm vi kiểu**, **có giá trị nhưng trái quy tắc nghiệp vụ**, **thiếu bằng chứng tham chiếu**, và **kiểm tra chưa thực hiện**.
2. Giải thích ranh giới giữa validation lớp **transport/schema**, **representation/lexical**, **conversion/type**, **domain/business**, **cross-record/referential** và **measurement**.
3. Xác định vì sao `"12x00"` là lỗi chuyển đổi số, còn `"-200"` và `"0"` có thể chuyển được nhưng FAIL quy tắc tiền.
4. Hiểu vì sao `"2026-02-30T09:00:00+07:00"` không phải ngày hợp lệ, còn timestamp hợp lệ nhưng ngoài kỳ phải là lỗi **timeliness/business window**.
5. Sử dụng Java 17 `Long.parseLong`, `BigDecimal`, `OffsetDateTime`, `Instant`, `ZoneId` và `DateTimeFormatter` đúng ngữ cảnh.
6. Tránh làm mất thông tin do `double`, `intValue()`/`longValue()` không kiểm phạm vi, ép kiểu, automatic timezone hoặc parsing theo locale ngầm.
7. Xây kiểu dữ liệu `record` và kết quả chuyển đổi có cấu trúc, giữ mã lỗi/mã trường/raw provenance thay vì bắt `Exception` chung.
8. Thiết kế business rule áp dụng **chỉ khi các giá trị đầu vào phụ thuộc đã chuyển đổi đúng**.
9. Tách **completeness của trường** (NULL/blank) khỏi **conversion failure** (chuỗi không hợp lệ hoặc vượt giới hạn), và không biến cả hai thành “nghiệp vụ sai”.
10. Bảo toàn nhiều findings độc lập trên một record mà không **nhân số bản ghi lỗi** khi báo cáo.
11. Tính `converted_count`, `conversion_error_count`, `business_checked_count`, `business_fail_count` và **evaluation coverage** theo đúng mẫu số.
12. Hiểu vì sao `business_pass / converted` không thể quảng cáo là `business_pass / all_raw` khi có bản chưa parse được.
13. Phát hiện lỗi referential integrity, uniqueness và cross-field consistency ở **giai đoạn sau chuyển đổi**, với nguồn tham chiếu có thẩm quyền.
14. Thiết kế quarantine/dead-letter, retry/replay, error taxonomy, versioning và quan sát pipeline.
15. Viết mã Java 17 tự chứa, đối chiếu kết quả với staging PostgreSQL, và nêu các giới hạn của từng lớp kiểm.
16. Thiết kế golden tests, boundary tests và bài tập có đáp án cho ca sai cú pháp, overflow, lệch giờ, currency và business status.

## 2. Hai câu hỏi khác nhau: “đọc được không?” và “dùng được không?”

Hãy xem sáu đầu vào:

| Giá trị raw | Kiểu muốn có | Chuyển đổi? | Đánh giá nghiệp vụ sau chuyển đổi |
|---|---|---|---|
| `"120000"` | `long` VND | Thành công | Có thể PASS nếu các điều kiện khác đạt |
| `"12x00"` | `long` VND | **Thất bại** | Chưa đánh giá quy tắc tiền |
| `"9223372036854775808"` | `long` | **Thất bại do overflow** | Chưa đánh giá giá trị tiền theo domain |
| `"-200"` | `long` | Thành công | **FAIL** nếu amount của PAID phải >0 |
| `"0"` | `long` | Thành công | **FAIL** với chính sách amount >0 |
| `"1000001"` | `long` | Thành công | **FAIL** nếu giới hạn nghiệp vụ ≤1.000.000 VND |

Ở đây **type range** của signed 64-bit `long` là từ \(-2^{63}\) đến \(2^{63}-1\). **Business range** của ví dụ là từ **1 đến 1.000.000 VND**. Hai khoảng không trùng nhau; việc một giá trị nằm trong khoảng `long` **không cho phép** tự công bố nó đúng với nghiệp vụ thanh toán.

Tương tự, timestamp:

| Raw timestamp | Chuyển thành `Instant` | Đánh giá nghiệp vụ |
|---|---|---|
| `2026-12-09T09:05:00+07:00` | Có | Trong kỳ 09/12 tại Việt Nam |
| `2026-12-09T04:30:00+01:00` | Có | Tương đương 10:30 ngày 09/12 ở Việt Nam |
| `2026-02-30T09:00:00+07:00` | **Không** | Không đủ cơ sở chấm kỳ |
| `2026-12-09T09:00:00` | Không theo **hợp đồng bắt buộc có offset** | Không tự đoán timezone |
| `2026-12-08T23:59:59+07:00` | Có | **Ngoài kỳ** báo cáo 09/12 |

**Kết luận:** `parseSuccess` và `businessRulePass` là **hai biến độc lập** khi định nghĩa kết quả; business result có thể là **NOT_EVALUATED** nếu phụ thuộc vào field không chuyển được. Không ép kết quả không xác định thành FALSE để tăng số bản ghi dữ liệu lỗi.

## 3. Pipeline phân tầng và trách nhiệm của từng lớp

~~~mermaid
flowchart TD
 A["Raw source payload + source manifest"] --> B["Transport / schema / presence"]
 B --> C{"Required field available?"}
 C -- "Không" --> D["MISSING_REQUIRED_FIELD"]
 C -- "Có" --> E["Lexical format / type conversion"]
 E --> F{"Parse + type range OK?"}
 F -- "Không" --> G["CONVERSION_ERROR / OVERFLOW"]
 F -- "Có" --> H["Typed immutable record"]
 H --> I["Domain / cross-field business rules"]
 I --> J{"Business predicates pass?"}
 J -- "Không" --> K["BUSINESS_FAIL + evidence"]
 J -- "Có" --> L["Reference / cross-record / temporal checks"]
 L --> M{"Authority & rule evaluation complete?"}
 M -- "Không" --> N["UNKNOWN / NOT_EVALUATED"]
 M -- "Có" --> O["PASS or FAIL scoped to rule"]
 D --> P["Outcome ledger / quarantine / metrics"]
 G --> P
 K --> P
 N --> P
 O --> P
~~~

| Lớp | Đầu vào/đầu ra | Ví dụ lỗi | Chủ sở hữu thường gặp |
|---|---|---|---|
| **Transport/schema** | Bytes/JSON → record fields | JSON hỏng, field vắng, sai JSON type | Producer contract / ingest |
| **Hiện diện/completeness** | Trường required có giá trị? | `customerId="   "`, `amountText=NULL` | Source data owner |
| **Representation** | Ký hiệu/chuẩn hóa đầu vào | `"1,000"` theo locale mơ hồ, Unicode digits | Data contract/adapter |
| **Conversion/type** | `String→long/Instant/enum` | `"12x00"`, overflow, ngày 30/2 | Parser/adapter + producer |
| **Business rule** | Typed values → predicates | Số tiền 0/âm/quá mức, USD trong VND-only feed | Business/rule owner |
| **Referential/accuracy** | So authority | Customer ID không tồn tại hoặc bị nhầm người | MDM/Steward, producer |
| **Cross-record/temporal** | So toàn tập/chuỗi | Trùng key, hai trạng thái trái nhau, đến muộn | Data platform và business |
| **Execution/observability** | Rule job → evidence | Timeout, reference outage, consumer lag | DQ runner/platform |

**Những lớp này là các chiều quan sát, không nhất thiết mỗi record chỉ có một vấn đề.** Một record vừa thiếu customer ID vừa có timestamp sai có thể có hai findings độc lập. Nhưng không được phát hành một `BUSINESS_AMOUNT_FAIL` khi số tiền không parse được: quy tắc đó **chưa có giá trị typed để đánh giá**.

### 3.1. Phân biệt bốn tình trạng của một field

Giả sử `amountText` là chuỗi cần chuyển sang số nguyên VND:

- `NULL` hoặc `""`: **MISSING_REQUIRED_FIELD**. Đây là lỗi đầy đủ/cấu trúc, **không tự gọi NumberFormatException**.
- `"12x00"`: field có mặt nhưng **INVALID_INTEGER_TEXT**.
- `"9223372036854775808"`: đúng pattern chữ số nhưng **OUT_OF_RANGE_LONG**.
- `"-200"`: **CONVERTED**, sau đó **BUSINESS_AMOUNT_NOT_POSITIVE**.
- `"1000001"`: **CONVERTED**, sau đó **BUSINESS_AMOUNT_ABOVE_LIMIT**.
- `"120000"`: **CONVERTED**, nhưng chỉ có thể PASS hoàn toàn nếu currency, timestamp, customer, status và các checks bắt buộc khác đạt.

### 3.2. Một trường có nhiều hợp đồng, không tự suy luật chung

`"-200"` có thể hợp lệ trong **refund adjustment** hoặc chargeback, nhưng **không hợp lệ** ở feed **PAID-only** của bài. Tương tự, `USD` không có lỗi kiểu (`String` hợp lệ) nhưng vi phạm hợp đồng **VND-only**; nếu feed đa tiền tệ, quy tắc khác. Cần luôn lưu **rule ID, policy version, entity type và thời hiệu lực**.

## 4. Thiết kế hợp đồng dữ liệu của ví dụ

Giả lập sự kiện **thanh toán đã ghi nhận trong kỳ ngày 09/12/2026 theo giờ `Asia/Ho_Chi_Minh`**. Đầu vào là chuỗi của nguồn `PAYMENT_API`; mục tiêu là bản ghi typed trong Java 17.

| Trường raw | Kiểu đích | Hợp đồng chuyển đổi | Quy tắc nghiệp vụ sau chuyển đổi |
|---|---|---|---|
| `eventId` | `String` | Có mặt, định danh nguồn | Khóa duy nhất trong kỳ và tenant (kiểm thêm trên toàn tập) |
| `customerId` | `String` | Giữ raw và normalize theo policy | Bắt buộc nonblank; referential sau khi có MDM |
| `amountText` | `long` | Dãy chữ số ASCII có thể có dấu trừ; nằm trong `long` | Số tiền từ **1 đến 1.000.000 VND** |
| `currency` | `String` | Không ép enum khi chưa xét domain | **VND** trong feed này |
| `eventAtText` | `Instant` | ISO 8601 có **UTC offset**, ngày hợp lệ | Trong ngày **2026-12-09** tại Việt Nam |
| `status` | `String` | Raw string còn nguyên | Phải là **PAID** vì feed chỉ xuất bản paid events |

Giới hạn 1.000.000 VND là **ngưỡng học thuật giả lập**, không phải ngưỡng chung cho thanh toán. Một số tiền ngoài ngưỡng không có nghĩa đó là fraud; chỉ là **vi phạm contract của feed** cho tới khi được xác minh.

### 4.1. Ranh giới kỳ theo instant

Kỳ ngày 09/12/2026 theo `Asia/Ho_Chi_Minh` tương ứng khoảng **nửa mở**:

\[
t\in
[\text{2026-12-08T17:00:00Z},\
\text{2026-12-09T17:00:00Z}).
\]

Điều này làm timestamp `2026-12-09T00:00:00+07:00` hợp lệ ở đầu kỳ và `2026-12-09T23:59:59+07:00` hợp lệ ngay trước cuối kỳ. Một timestamp với offset khác vẫn PASS nếu `Instant` của nó nằm trong khoảng trên.

Không dùng `eventAtText.startsWith("2026-12-09")` để kiểm kỳ: đó là thao tác trên **biểu diễn chuỗi**, có thể chấm sai khi offset/timezone khác nhau.

### 4.2. Chuyển đổi kiểu không tự kiểm business truth

Một mã Customer trông hợp lệ `C001` không chứng minh khách hàng có thật hay đã được source gán đúng. `Long.parseLong` không xác minh payment đã settle, còn `OffsetDateTime.parse` không xác minh thời gian sự kiện có do hệ thống đáng tin ký hoặc phát đúng hạn. Những mục tiêu **accuracy, referential integrity, consistency và timeliness** cần thêm evidence/authority ở các lớp sau.

## 5. Dữ liệu mẫu: 18 sự kiện với kết quả phân loại rõ ràng

Nguồn `PAYMENT_API` công bố **18 raw events** trong manifest `PAY-20261209-CLOSED`. Mỗi event có sáu trường như mục 4; các trường không ghi khác biệt có giá trị mặc định:

~~~text
currency      = VND
eventAtText   = 2026-12-09T10:00:00+07:00
status        = PAID
customerId    = C<event number>
~~~

Manifest được xem là đã đóng trong **fixture**, nhưng việc đóng nguồn trên production phải được chứng minh từ publisher/watermark.

| ID | amountText | Field khác biệt so với mặc định | Kết quả kỳ vọng |
|---|---|---|---|
| R01 | `120000` | eventAt `09:05+07` | **PASS** |
| R02 | `480000` | eventAt `23:59:59+07` | **PASS** |
| R03 | `1` | eventAt `00:00:00+07` | **PASS** |
| R04 | `999999` | eventAt `12:15+07` | **PASS** |
| R05 | `250000` | eventAt `04:30+01` (tương đương `10:30+07`) | **PASS** |
| R06 | `15000` | eventAt `17:45+07` | **PASS** |
| R07 | `750000` | eventAt `20:00+07` | **PASS** |
| **R08** | `12x00` | — | **CONVERSION_ERROR / INVALID_INTEGER_TEXT** |
| **R09** | `9223372036854775808` | — | **CONVERSION_ERROR / OUT_OF_RANGE_LONG** |
| **R10** | `600` | eventAt `2026-02-30T09:00:00+07:00` | **CONVERSION_ERROR / INVALID_OFFSET_DATETIME** (ngày 30/2 không tồn tại) |
| **R11** | `700` | eventAt `2026-12-09T09:00:00` thiếu offset | **CONVERSION_ERROR / MISSING_OFFSET** |
| **R12** | `0` | — | **BUSINESS_FAIL / AMOUNT_NOT_POSITIVE** |
| **R13** | `-200` | — | **BUSINESS_FAIL / AMOUNT_NOT_POSITIVE** |
| **R14** | `500` | currency `USD` | **BUSINESS_FAIL / UNSUPPORTED_CURRENCY** |
| **R15** | `600` | customerId ba dấu cách | **BUSINESS_FAIL / CUSTOMER_ID_REQUIRED** |
| **R16** | `800` | eventAt `2026-12-08T23:59:59+07:00` | **BUSINESS_FAIL / OUTSIDE_BUSINESS_DAY** |
| **R17** | `900` | status `CANCELLED` | **BUSINESS_FAIL / STATUS_NOT_PAID** |
| **R18** | `1000001` | — | **BUSINESS_FAIL / AMOUNT_ABOVE_LIMIT** |

Tổng các bản ghi:

| Terminal record category | Số raw records | Ý nghĩa |
|---|---:|---|
| **PASS** | **7** | Convert thành công, mọi local business rules trong fixture PASS |
| **CONVERSION_ERROR** | **4** | Có giá trị raw nhưng không thành kiểu yêu cầu |
| **BUSINESS_FAIL** | **7** | Convert thành công, có vi phạm local business contract |
| **Tổng** | **18** | Mỗi raw event xuất hiện một lần |

Trong bài này **không có** record chứa đồng thời hai conversion errors hoặc hai business errors, nhằm làm rõ phép đếm. Production phải hỗ trợ **nhiều findings trên một record**, giữ terminal category và counts theo grain tách biệt. Một PASS ở đây cũng chỉ là **PASS của các local rules đã nêu**, chưa chứng nhận Customer MDM, ledger settlement, dedup toàn tập hoặc data accuracy ngoài hệ.

## 6. Taxonomy lỗi và điều kiện đủ để kết luận

Một taxonomy có version giúp các team không dùng một chuỗi mơ hồ `"invalid data"`:

| Mã nguyên nhân | Lớp | Điều kiện | Có được kết luận business FAIL? |
|---|---|---|---|
| `MISSING_REQUIRED_FIELD` | Presence/completeness | Required field NULL/blank | Chỉ chấm những rules không phụ thuộc field |
| `INVALID_INTEGER_TEXT` | Conversion | Amount chứa ký tự không hợp pattern | **Không** chấm amount business |
| `OUT_OF_RANGE_LONG` | Conversion | Text integer ngoài signed 64-bit | **Không** chấm amount business |
| `INVALID_OFFSET_DATETIME` | Conversion | Không parse được ISO datetime có offset | **Không** chấm business window |
| `AMOUNT_NOT_POSITIVE` | Business | Typed amount ≤0 | **Có**, nếu contract >0 |
| `AMOUNT_ABOVE_LIMIT` | Business | Typed amount >1.000.000 | **Có**, nếu contract có cap |
| `UNSUPPORTED_CURRENCY` | Business | Currency khác VND | **Có**, theo VND-only policy |
| `CUSTOMER_ID_REQUIRED` | Completeness/business | Customer ID rỗng | **Có** theo contract, không phải conversion error |
| `OUTSIDE_BUSINESS_DAY` | Timeliness/business | Typed instant ngoài ngày kỳ | **Có** nếu rule day applies |
| `STATUS_NOT_PAID` | Business state | Status khác PAID | **Có** trong PAID-only feed |
| `UNKNOWN_CUSTOMER_REFERENCE` | Reference | MDM chưa đóng/thiếu | **Chưa**, cần authority |
| `DUPLICATE_EVENT_KEY` | Cross-record | Trùng ID theo grain | **Có thể**, theo idempotency contract |
| `CHECK_TIMEOUT` | Execution | Validator chưa hoàn tất | **Không** suy data FAIL |
| `NOT_EVALUATED_DEPENDENCY` | Execution | Tiền đề conversion/authority không đạt | **Không** suy data FAIL |

**Mã lỗi thuộc lớp nào cần đi cùng `rule_id`, `policy_version` và `reason_code`.** Nếu một interface xem `CUSTOMER_ID_REQUIRED` là business-contract failure còn dashboard khác xem là completeness, vẫn cần giữ **cùng evidence** và tránh đếm thành hai affected records khác nhau.

### 6.1. Không bắt tất cả Exception rồi ghi “dữ liệu lỗi”

Trong Java, `NumberFormatException` và `DateTimeParseException` thường có thể được diễn giải là **conversion failure của trường** khi parser và input contract đã rõ. Nhưng `SQLException`, `OutOfMemoryError`, `InterruptedException` hoặc bug `NullPointerException` trong code có thể là **execution/implementation failure**, không phải source data defect. Không dùng:

~~~java
try {
    // parse, query reference, call remote service, evaluate
} catch (Exception ex) {
    return "BUSINESS_INVALID"; // Sai: che lỗi chương trình/hạ tầng.
}
~~~

Hãy bắt lỗi **cụ thể ở đúng ranh giới**, giữ correlation ID và gửi đúng kênh điều tra. Đặc biệt, không bắt `Throwable` để hợp thức hóa OOM/interrupt thành dữ liệu xấu.


## 7. Thiết kế Java 17: giữ raw, tạo typed object và trả lỗi có cấu trúc

Một đoạn code như sau làm mất ranh giới quan trọng:

~~~java
// KHÔNG KHUYẾN NGHỊ.
long amount = Long.parseLong(rawAmount);
if (amount <= 0) throw new NumberFormatException(
    "Business amount must be positive");
~~~

`NumberFormatException` nên đại diện cho việc **chuỗi không diễn giải được thành số**, không phải cách báo **đã có số hợp lệ về kiểu nhưng trái rule nghiệp vụ**. Nếu cố tình ném exception của parser cho business rule, dashboard sẽ báo sai nguyên nhân và retry có thể bị xử lý nhầm.

Thiết kế rõ ràng hơn:

~~~text
RawEvent (source string fields, immutable)
    |
    | parse/type check; precise failure codes
    v
ConversionResult
    +-- Rejected(findings: INVALID_INTEGER / OVERFLOW / BAD_TIME)
    |
    +-- Parsed(TypedEvent)
             |
             | evaluate domain predicates
             v
         BusinessResult(findings)
             +-- PASS
             +-- BUSINESS_FAIL
~~~

Một `TypedEvent` không tự động mang `qualityApproved=true`. Nó chỉ chứng minh các trường **đã chuyển đổi được**. Chỉ sau khi kiểm quy tắc và nguồn tham chiếu mới được công bố quality outcome cho đúng phạm vi.

### 7.1. Chọn kiểu dữ liệu đúng vấn đề

| Trường | Kiểu Java 17 | Lý do |
|---|---|---|
| Tiền VND integer | `long` hoặc `BigDecimal` | `long` nếu đơn vị luôn là VND nguyên; `BigDecimal` nếu có scale/tiền tệ khác |
| ID nghiệp vụ | `String` | Giữ leading zeros/namespace, không parse ID thành số |
| Event-time | `Instant` | So các mốc tuyệt đối |
| Input có offset | `OffsetDateTime` | Parse datetime bắt buộc UTC offset |
| Ngày kỳ nghiệp vụ | `LocalDate` và `ZoneId` | Đánh giá ngày theo timezone hợp đồng |
| Currency/status | `String` trước domain validation | Token có kiểu String không bảo đảm enum nghiệp vụ |
| Finding | `record Finding(layer,field,code)` | Kết quả có cấu trúc và phân nhóm |
| Conversion | `sealed interface` và `record` | Tránh dùng `null` duy nhất để báo lỗi |

Giữ raw snapshot hoặc raw-event reference riêng cho audit. Các phép normalize như trim/case folding cần có chính sách và giữ raw provenance để truy cứu dữ liệu gửi sai biểu diễn.

### 7.2. Không để exception điều khiển toàn bộ pipeline

Mỗi converter chỉ bắt **exception dự kiến ở ranh giới**, ví dụ `NumberFormatException` cho số và `DateTimeParseException` cho thời gian. Khi một trường lỗi, vẫn có thể thu các lỗi chuyển đổi **độc lập** ở trường khác, nhưng không chạy rule cần giá trị typed còn thiếu.

Với nhiều records, lỗi parse của một record nên đi vào `quarantine/parse_error_ledger` và không làm cả batch mất kết quả của các record khác, trừ khi hợp đồng bắt buộc fail-fast ở cấp giao dịch. Nếu một record có **cả lỗi business độc lập và lỗi type ở field khác**, phải ghi đầy đủ evidence theo dependency, không nhân affected-record count.

## 8. Ví dụ Java 17: 18 events, converter và business validator

Ví dụ `TypeVsBusinessQualityDemo.java` sử dụng **JDK 17 chuẩn**, không cần thư viện bên ngoài. `record`, `sealed interface` và `Stream.toList()` có trong Java 17. Code của bài là **mã để học, chưa được thực thi ở STEP 4**; đầu ra bên dưới là kỳ vọng để người học kiểm tra.

Mô hình tách `RawEvent`, `TypedEvent`, `Conversion` và `BusinessResult`. Converter **không tự kiểm amount>0 hay status PAID**; business validator **không parse lại các chuỗi**. Với đầu vào không có amount/date, mã trả `MISSING_REQUIRED_FIELD` riêng; bộ dữ liệu 18 dòng hiện tại không có trường hợp vắng amount/date, nhưng có ca Customer ID blank ở tầng business completeness.


### 8.1. Mã nguồn Java 17 tự chứa

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class TypeVsBusinessQualityDemo {

    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static final LocalDate BUSINESS_DAY =
        LocalDate.of(2026,12,9);

    static final long AMOUNT_LIMIT_VND = 1_000_000L;

    static final Instant WINDOW_START =
        BUSINESS_DAY.atStartOfDay(BUSINESS_ZONE).toInstant();

    static final Instant WINDOW_END =
        BUSINESS_DAY.plusDays(1)
            .atStartOfDay(BUSINESS_ZONE).toInstant();

    record RawEvent(
        String eventId,
        String customerId,
        String amountText,
        String currency,
        String eventAtText,
        String status
    ) {}

    record TypedEvent(
        RawEvent source,
        long amountVnd,
        Instant occurredAt
    ) {}

    record Finding(
        String layer,
        String field,
        String reasonCode
    ) {}

    sealed interface Conversion
        permits Parsed, Rejected {}

    record Parsed(TypedEvent value) implements Conversion {}

    record Rejected(
        String eventId,
        List<Finding> findings
    ) implements Conversion {}

    record BusinessResult(
        String eventId,
        List<Finding> findings
    ) {
        boolean passed() {
            return findings.isEmpty();
        }
    }

    static RawEvent row(
        String id,String customer,String amount,
        String currency,String time,String status
    ) {
        return new RawEvent(
            id,customer,amount,currency,time,status
        );
    }

    static List<RawEvent> fixture() {
        String regular="2026-12-09T10:00:00+07:00";

        return List.of(
            row("R01","C001","120000","VND",
                "2026-12-09T09:05:00+07:00","PAID"),
            row("R02","C002","480000","VND",
                "2026-12-09T23:59:59+07:00","PAID"),
            row("R03","C003","1","VND",
                "2026-12-09T00:00:00+07:00","PAID"),
            row("R04","C004","999999","VND",
                "2026-12-09T12:15:00+07:00","PAID"),
            row("R05","C005","250000","VND",
                "2026-12-09T04:30:00+01:00","PAID"),
            row("R06","C006","15000","VND",
                "2026-12-09T17:45:00+07:00","PAID"),
            row("R07","C007","750000","VND",
                "2026-12-09T20:00:00+07:00","PAID"),
            row("R08","C008","12x00","VND",
                regular,"PAID"),
            row("R09","C009","9223372036854775808",
                "VND",regular,"PAID"),
            row("R10","C010","600","VND",
                "2026-02-30T09:00:00+07:00","PAID"),
            row("R11","C011","700","VND",
                "2026-12-09T09:00:00","PAID"),
            row("R12","C012","0","VND",
                regular,"PAID"),
            row("R13","C013","-200","VND",
                regular,"PAID"),
            row("R14","C014","500","USD",
                regular,"PAID"),
            row("R15","   ","600","VND",
                regular,"PAID"),
            row("R16","C016","800","VND",
                "2026-12-08T23:59:59+07:00","PAID"),
            row("R17","C017","900","VND",
                regular,"CANCELLED"),
            row("R18","C018","1000001","VND",
                regular,"PAID")
        );
    }

    static Conversion convert(RawEvent raw) {
        List<Finding> errors=new ArrayList<>();

        Long parsedAmount=null;
        Instant parsedTime=null;

        String amount=raw.amountText()==null
            ? "" : raw.amountText().trim();

        // Lexical contract: ASCII decimal,
        // optional minus; no commas, plus, decimals.
        if (amount.isEmpty()) {
            errors.add(new Finding(
                "PRESENCE","amountText",
                "MISSING_REQUIRED_FIELD"));
        } else if (!amount.matches("-?[0-9]+")) {
            errors.add(new Finding(
                "CONVERSION","amountText",
                "INVALID_INTEGER_TEXT"));
        } else {
            try {
                parsedAmount=Long.parseLong(amount);
            } catch (NumberFormatException overflow) {
                errors.add(new Finding(
                    "CONVERSION","amountText",
                    "OUT_OF_RANGE_LONG"));
            }
        }

        String time=raw.eventAtText()==null
            ? "" : raw.eventAtText().trim();

        if (time.isEmpty()) {
            errors.add(new Finding(
                "PRESENCE","eventAtText",
                "MISSING_REQUIRED_FIELD"));
        } else {
            boolean hasExplicitOffset =
                time.endsWith("Z")
                || time.matches(
                    ".*[+-][0-9]{2}:[0-9]{2}$");

            if (!hasExplicitOffset) {
                errors.add(new Finding(
                    "CONVERSION","eventAtText",
                    "MISSING_OFFSET"));
            } else {
                try {
                    parsedTime=OffsetDateTime.parse(
                        time,
                        DateTimeFormatter.ISO_OFFSET_DATE_TIME
                    ).toInstant();
                } catch (DateTimeParseException badTime) {
                    errors.add(new Finding(
                        "CONVERSION","eventAtText",
                        "INVALID_OFFSET_DATETIME"));
                }
            }
        }

        if (!errors.isEmpty()) {
            return new Rejected(
                raw.eventId(),List.copyOf(errors));
        }

        return new Parsed(new TypedEvent(
            raw,
            Objects.requireNonNull(parsedAmount).longValue(),
            Objects.requireNonNull(parsedTime)
        ));
    }

    static BusinessResult checkBusiness(TypedEvent data) {
        RawEvent raw=data.source();
        List<Finding> findings=new ArrayList<>();

        if (data.amountVnd()<=0) {
            findings.add(new Finding(
                "BUSINESS","amountVnd",
                "AMOUNT_NOT_POSITIVE"));
        }

        if (data.amountVnd()>AMOUNT_LIMIT_VND) {
            findings.add(new Finding(
                "BUSINESS","amountVnd",
                "AMOUNT_ABOVE_LIMIT"));
        }

        if (!"VND".equals(raw.currency())) {
            findings.add(new Finding(
                "BUSINESS","currency",
                "UNSUPPORTED_CURRENCY"));
        }

        if (raw.customerId()==null
            || raw.customerId().isBlank()) {
            findings.add(new Finding(
                "COMPLETENESS","customerId",
                "CUSTOMER_ID_REQUIRED"));
        }

        if (!"PAID".equals(raw.status())) {
            findings.add(new Finding(
                "BUSINESS","status",
                "STATUS_NOT_PAID"));
        }

        if (data.occurredAt().isBefore(WINDOW_START)
            || !data.occurredAt().isBefore(WINDOW_END)) {
            findings.add(new Finding(
                "TIMELINESS","occurredAt",
                "OUTSIDE_BUSINESS_DAY"));
        }

        return new BusinessResult(
            raw.eventId(),List.copyOf(findings)
        );
    }

    static String pct(int numerator,int denominator) {
        if (denominator==0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    static void require(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+": expected="+expected
                +", actual="+actual);
        }
    }

    static void expectState(
        Map<String,String> states,
        String id,String expected
    ) {
        if (!expected.equals(states.get(id))) {
            throw new AssertionError(
                "Wrong state for "+id+
                ": expected="+expected+
                ", actual="+states.get(id));
        }
    }

    static void expectFinding(
        Map<String,List<Finding>> evidence,
        String id,String expectedCode
    ) {
        boolean found=evidence.getOrDefault(
            id,List.of()).stream().anyMatch(
                f -> expectedCode.equals(f.reasonCode()));

        if (!found) {
            throw new AssertionError(
                "Missing evidence "+id+":"+expectedCode);
        }
    }

    public static void main(String[] args) {
        List<RawEvent> input=fixture();

        Map<String,String> terminalStates =
            new LinkedHashMap<>();
        Map<String,List<Finding>> evidence =
            new LinkedHashMap<>();

        int parsed=0;
        int conversionError=0;
        int presenceReject=0;
        int businessPass=0;
        int businessFail=0;
        long acceptedAmountVnd=0;

        for (RawEvent raw : input) {
            Conversion conversion=convert(raw);
            String state;
            List<Finding> findings;

            if (conversion instanceof Rejected rejected) {
                findings=rejected.findings();

                boolean conversionProblem=findings.stream()
                    .anyMatch(f ->
                        "CONVERSION".equals(f.layer()));

                if (conversionProblem) {
                    conversionError++;
                    state="CONVERSION_ERROR";
                } else {
                    presenceReject++;
                    state="MISSING_REQUIRED_FIELD";
                }

                // Dependent business rules are NOT_EVALUATED
                // when their typed values do not exist.
            } else if (conversion instanceof Parsed accepted) {
                parsed++;

                BusinessResult business=
                    checkBusiness(accepted.value());
                findings=business.findings();

                if (business.passed()) {
                    businessPass++;
                    state="PASS";
                    acceptedAmountVnd=Math.addExact(
                        acceptedAmountVnd,
                        accepted.value().amountVnd());
                } else {
                    businessFail++;
                    state="BUSINESS_FAIL";
                }
            } else {
                throw new IllegalStateException(
                    "Unrecognized conversion result");
            }

            if (terminalStates.putIfAbsent(
                raw.eventId(),state)!=null) {
                throw new IllegalArgumentException(
                    "Duplicate fixture event ID");
            }

            evidence.put(
                raw.eventId(),List.copyOf(findings));
        }

        require(input.size(),18,"raw records");
        require(parsed,14,"converted records");
        require(conversionError,4,"conversion errors");
        require(presenceReject,0,"missing parse fields");
        require(businessPass,7,"business PASS");
        require(businessFail,7,"business FAIL");
        require(
            parsed+conversionError+presenceReject,
            input.size(),"conversion partition");
        require(
            businessPass+businessFail,
            parsed,"business evaluation conservation");
        require(
            acceptedAmountVnd,2_615_000L,
            "accepted amount sum");

        for (int n=1;n<=7;n++) {
            expectState(
                terminalStates,
                String.format(Locale.ROOT,"R%02d",n),
                "PASS");
        }
        for (int n=8;n<=11;n++) {
            expectState(
                terminalStates,
                String.format(Locale.ROOT,"R%02d",n),
                "CONVERSION_ERROR");
        }
        for (int n=12;n<=18;n++) {
            expectState(
                terminalStates,
                String.format(Locale.ROOT,"R%02d",n),
                "BUSINESS_FAIL");
        }

        expectFinding(
            evidence,"R08","INVALID_INTEGER_TEXT");
        expectFinding(
            evidence,"R09","OUT_OF_RANGE_LONG");
        expectFinding(
            evidence,"R10","INVALID_OFFSET_DATETIME");
        expectFinding(
            evidence,"R11","MISSING_OFFSET");
        expectFinding(
            evidence,"R12","AMOUNT_NOT_POSITIVE");
        expectFinding(
            evidence,"R13","AMOUNT_NOT_POSITIVE");
        expectFinding(
            evidence,"R14","UNSUPPORTED_CURRENCY");
        expectFinding(
            evidence,"R15","CUSTOMER_ID_REQUIRED");
        expectFinding(
            evidence,"R16","OUTSIDE_BUSINESS_DAY");
        expectFinding(
            evidence,"R17","STATUS_NOT_PAID");
        expectFinding(
            evidence,"R18","AMOUNT_ABOVE_LIMIT");

        System.out.printf(Locale.ROOT,
            "raw=%d parsed=%d conversion_error=%d "+
            "presence_reject=%d%n",
            input.size(),parsed,conversionError,presenceReject);

        System.out.printf(Locale.ROOT,
            "business_checked=%d pass=%d "+
            "business_fail=%d%n",
            parsed,businessPass,businessFail);

        System.out.printf(Locale.ROOT,
            "business_pass_given_checked=%d/%d=%s%n",
            businessPass,parsed,
            pct(businessPass,parsed));

        System.out.printf(Locale.ROOT,
            "known_pass_all_raw=%d/%d=%s "+
            "not_business_evaluated=%d/%d=%s%n",
            businessPass,input.size(),
            pct(businessPass,input.size()),
            conversionError+presenceReject,input.size(),
            pct(conversionError+presenceReject,input.size()));

        System.out.printf(Locale.ROOT,
            "accepted_amount_sum_vnd=%d%n",
            acceptedAmountVnd);
    }
}
~~~

### 8.2. Kết quả kỳ vọng

~~~text
raw=18 parsed=14 conversion_error=4 presence_reject=0
business_checked=14 pass=7 business_fail=7
business_pass_given_checked=7/14=50.00%
known_pass_all_raw=7/18=38.89% not_business_evaluated=4/18=22.22%
accepted_amount_sum_vnd=2615000
~~~

Các assertions giúp phát hiện fixture vô tình đổi hoặc kết quả bị đếm trùng. `accepted_amount_sum_vnd=2.615.000` là tổng tiền của **bảy event PASS các local rules**, không phải tiền settled thực tế và không bao gồm các events bị từ chối/chưa xác minh.

### 8.3. Vì sao hai lần bắt exception được đặt riêng?

- `Long.parseLong` xảy ra **sau** lexical pattern check. R08 là `INVALID_INTEGER_TEXT`; R09 có lexical pattern hợp lệ nhưng vượt signed-`long`, thành `OUT_OF_RANGE_LONG`.
- `OffsetDateTime.parse` chỉ chạy khi có chuỗi không rỗng và có dấu hiệu explicit UTC offset. R11 thiếu offset nên không đoán giờ địa phương. R10 có offset nhưng ngày 30/2 không hợp lệ nên parser trả `INVALID_OFFSET_DATETIME`.
- R12/R13 vẫn thành `long` hợp lệ, và **business checker** mới phát hiện số tiền không dương.
- R05 có offset `+01:00` nhưng về `Instant` tương đương 10:30 ở `Asia/Ho_Chi_Minh`; không bị đánh lỗi chỉ vì raw không chứa `+07:00`.
- Mọi finding giữ field và layer. Nếu có hai fields parse sai, converter trả **danh sách lỗi**, không phải dừng sau lỗi đầu.

**Giới hạn demo:** kiểm offset bằng regex chỉ là **lớp nhận diện có offset**, còn parser ISO mới kiểm cú pháp/thời gian. Các hình thức offset ISO khác như `+07` hoặc `+0700` có thể cần policy riêng; không tuyên bố demo chấp nhận mọi biến thể ISO 8601. Việc `trim()` và `String.isBlank()` xử lý Unicode không đồng nhất với `btrim()` mặc định của PostgreSQL; trong ví dụ chỉ có dấu cách ASCII.

### 8.4. Điểm cần cải tiến trước khi đưa lên production

Mã này kiểm local field/domain rules trên dữ liệu giả lập, chưa có input schema registry, MDM, settlement ledger, event dedup, streaming backpressure hoặc persistent error ledger. Mã cũng phân loại rejected record theo **một terminal category** dù có thể chứa **nhiều findings**; trường hợp vừa PRESENCE vừa CONVERSION cần dashboard hiển thị cả hai nguyên nhân chứ không mất thông tin vì chọn một nhãn tổng. Trong production, cấu trúc **terminal evaluation, per-field findings và dependent-rule NOT_EVALUATED** phải tách rõ.

Khi convert thất bại, mọi rule **phụ thuộc amount/Instant** chưa đánh giá; tuy nhiên các rule **độc lập** như Customer ID completeness hoặc status vocabulary có thể vẫn chạy trên raw field với policy rõ. “Không đánh giá các rule phụ thuộc” **không đồng nghĩa phải bỏ mọi thông tin kiểm tra còn có thể chứng minh**.


## 9. Chỉ số đúng mẫu số: không bỏ conversion errors khỏi population

Fixture có **18 raw records**, **14 chuyển đổi thành công** và **4 bị từ chối tại bước chuyển đổi**. Trong 14 records đã typed, có **7 PASS** và **7 BUSINESS_FAIL**.

| Metric | Công thức | Giá trị | Diễn giải |
|---|---|---:|---|
| Conversion success | 14/18 | **77,78%** | Có đủ typed amount và time |
| Conversion error | 4/18 | **22,22%** | Text có mặt nhưng không chuyển được |
| Business evaluation coverage | 14/18 | **77,78%** | Có đủ typed inputs cho local rules |
| Business PASS among evaluated | 7/14 | **50,00%** | Trong những records được chấm |
| Business FAIL among evaluated | 7/14 | **50,00%** | Trong những records được chấm |
| Known business PASS across raw | 7/18 | **38,89%** | Đã chứng minh local PASS |
| Known business FAIL across raw | 7/18 | **38,89%** | Đã chứng minh local FAIL |
| Business not evaluated across raw | 4/18 | **22,22%** | Không có đủ typed inputs |

Điều kiện bảo toàn record-grain:

\[
18 = 7\ \mathrm{PASS}
   + 7\ \mathrm{BUSINESS\_FAIL}
   + 4\ \mathrm{CONVERSION\_ERROR}.
\]

**Không lấy 7/14=50% rồi tuyên bố “50% toàn bộ dữ liệu nguồn đã qua business rules”.** Bốn raw events chưa được đánh giá nghiệp vụ vì type error. Có thể công bố thêm **accepted-as-local-valid rate = 7/18 = 38,89%**, nhưng 11 events còn lại **không đồng nhất**: 7 đã có business failure, 4 còn chưa kiểm được.

### 9.1. Biên logic cho các kết quả chưa biết

Giả sử cả bốn conversion errors được producer/correction xử lý đủ để sau đó có thể kiểm business, giữ nguyên 18 logical events và rule applicability. Tỷ lệ PASS cuối cùng sẽ nằm trong:

\[
\frac7{18}
\leq \mathrm{ResolvedBusinessPassShare}
\leq \frac{7+4}{18}.
\]

Tức **38,89% đến 61,11%**. Đây là **giới hạn logic**, không phải khoảng tin cậy thống kê hay dự báo bốn lỗi chắc chắn được sửa thành PASS. Một record vẫn không thể diễn giải có thể tiếp tục bị reject, và status nghiệp vụ của nó còn UNKNOWN.

### 9.2. Affected records khác số lượng findings

Một record có thể chứa **nhiều lỗi nghiệp vụ độc lập**:

~~~text
event=R20
conversion=SUCCESS
business_findings=[
  AMOUNT_NOT_POSITIVE,
  UNSUPPORTED_CURRENCY,
  CUSTOMER_ID_REQUIRED
]
~~~

Đó là **một affected event** nhưng **ba rule findings**. Cần phân biệt:

- `affected_event_count`: distinct logical event keys.
- `business_finding_count`: distinct event/rule/version combinations.
- `conversion_error_event_count`: events có ít nhất một lỗi chuyển đổi.
- `conversion_field_error_count`: các trường không parse được.
- `business_rule_coverage`: completed applicable rule evaluations chia planned applicable rule evaluations.
- `not_evaluated_dependency_count`: rules không chạy vì thiếu typed input hoặc reference.

Không nhân affected-record count bằng số findings. Khi một event được retry, không dùng số attempts thay cho unique events. Khi correction tạo version mới, giữ lineage và phương pháp dedup theo policy.

### 9.3. Mỗi kết quả thuộc đúng snapshot và generation

Sổ evaluation tối thiểu:

~~~text
source_event_id, source_version, raw_snapshot_id
parse_policy_version, business_rule_version
evaluation_generation, attempt_number
conversion_outcome, business_outcome
reason_codes, evaluated_at, source_owner
superseded_evaluation_id, correction_event_id
~~~

Nếu một event R09 overflow ở lần đầu và một correction được phê duyệt sửa giá trị cho lần sau, phải giữ **hai evaluation generations**, không ghi đè lịch sử và không đếm chúng như hai orders khác nhau.

## 10. Thiếu trường khác sai định dạng: bảo toàn sự khác biệt từ JSON

Các raw payload sau có ý nghĩa khác:

~~~json
{"eventId":"R21","amountText":null}
~~~

~~~json
{"eventId":"R22"}
~~~

~~~json
{"eventId":"R23","amountText":""}
~~~

~~~json
{"eventId":"R24","amountText":"null"}
~~~

| Input | Tình trạng | Nguyên nhân |
|---|---|---|
| Không có property | `MISSING_PROPERTY` | Schema/transport |
| JSON null | `MISSING_REQUIRED_VALUE` | Presence/completeness |
| Chuỗi rỗng | `BLANK_REQUIRED_VALUE` | Representation/completeness |
| Chuỗi literal "null" | `INVALID_INTEGER_TEXT` | Conversion, không phải JSON null |

Một JSON mapper có thể vô tình đổi JSON null thành chuỗi `"null"` qua `String.valueOf`, làm mất provenance. Nên giữ metadata **property absent vs present-null vs present-string** từ trước converter. Nếu JSON chứa object thay vì string:

~~~json
{"eventId":"R25","amountText":{"value":120000}}
~~~

lỗi đầu tiên là **SCHEMA_TYPE_MISMATCH**, không phải NumberFormatException. Không tùy tiện ép `Map.toString()` thành text để giả lập raw field hợp đồng.

### 10.1. Đừng dùng exception để thay required-field validation

~~~java
// Không khuyến nghị nếu null chưa được phân loại.
long amount = Long.parseLong(raw.amountText());

// Phân biệt completeness trước rồi mới parse.
String text = raw.amountText();
if (text == null || text.isBlank()) {
    // MISSING_REQUIRED_FIELD
} else {
    // Explicit lexical and numeric conversion contract.
}
~~~

`String.isBlank()` và `String.trim()` không hoàn toàn giống nhau trên mọi ký tự Unicode. `btrim()` mặc định của PostgreSQL cũng không tự có cùng quy tắc. Cần thống nhất normalization policy giữa Java, SQL và producer; fixture dùng dấu cách ASCII để kết quả minh bạch.

### 10.2. Có thể xác nhận lỗi độc lập dù một field bị conversion error

Nếu `amountText="abc"` nhưng `currency="USD"`:

- `INVALID_INTEGER_TEXT` đã xác nhận ở bước conversion.
- `UNSUPPORTED_CURRENCY` vẫn có thể được xác nhận độc lập nếu không phụ thuộc amount.
- `AMOUNT_NOT_POSITIVE` và `AMOUNT_ABOVE_LIMIT` **chưa đánh giá**, vì không có typed amount.
- `OUTSIDE_BUSINESS_DAY` vẫn có thể đánh giá nếu timestamp parse thành công.
- Một terminal record có thể `REJECTED`, nhưng findings phải giữ trạng thái **PASS/FAIL/NOT_EVALUATED riêng từng rule**.

Ngược lại, nếu amount là 0 nhưng timestamp hỏng, có thể chứng minh `AMOUNT_NOT_POSITIVE` và chưa biết business-day outcome. Cần **dependency-aware evaluation**, không gộp mọi chi tiết vào một boolean `isValid`.


## 11. Tiền, phạm vi kiểu và độ chính xác: long không thay BigDecimal

Việc chọn kiểu số có thể **tạo ra lỗi chuyển đổi giả** hoặc **che vi phạm nghiệp vụ**. Trước khi chọn `int`, `long`, `BigDecimal` hay `double`, phải biết đơn vị, scale, range, currency và quy tắc làm tròn.

### 11.1. VND integer với long

Nếu hợp đồng quy định **VND nguyên, không có phần thập phân**, signed `long` có thể phù hợp:

~~~java
long amount = Long.parseLong("120000");
boolean typeValid = true;
boolean businessValid =
    amount > 0 && amount <= 1_000_000L;
~~~

`Long.parseLong("-200")` thành công, nhưng `businessValid=false`. `Long.parseLong("9223372036854775808")` ném `NumberFormatException` do vượt signed 64-bit. `Integer.parseInt("5000000000")` cũng thất bại dù con số ấy có thể nằm trong phạm vi `long`; nếu converter chọn kiểu quá hẹp, đó là lỗi thiết kế hợp đồng, không tự chứng minh producer gửi amount bất hợp lệ.

### 11.2. Dùng BigDecimal khi có scale và phần thập phân

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal exact = a.add(b); // 0.3

BigDecimal rawAmount = new BigDecimal("1000.00");
long vnd = rawAmount
    .setScale(0, RoundingMode.UNNECESSARY)
    .longValueExact(); // 1000
~~~

`BigDecimal` từ chuỗi tránh sai số nhị phân phổ biến của `double`. Tuy vậy, có hai hợp đồng khác nhau:

- Contract `amountText` chỉ cho phép ký hiệu integer `-?[0-9]+`: literal `"1000.00"` phải bị từ chối ở **representation layer**, dù `BigDecimal` có thể biểu diễn.
- Contract cho phép decimal scale 2 rồi đổi sang VND nguyên **nếu phần thập phân là 0**: `"1000.00"` có thể hợp lệ.

Không lấy khả năng parse rộng hơn của thư viện để **mở rộng input contract** một cách âm thầm.

### 11.3. Những cách chuyển đổi có thể làm mất dữ liệu

~~~java
// Không dùng làm kiểu lưu trữ tiền tài chính cần exact.
double sum = 0.1 + 0.2;

// Có thể cắt âm thầm phần lẻ:
long truncated = new BigDecimal("1000.90").longValue();
// truncated = 1000

// Từ chối cắt phần lẻ hoặc overflow:
long exactInteger =
    new BigDecimal("1000.00").longValueExact();
~~~

`longValueExact()` có thể ném `ArithmeticException` nếu giá trị không phải số nguyên hoặc vượt range: đó là lỗi **chuyển đổi/representation contract**, không phải bằng chứng của business upper bound. Nếu có policy làm tròn, phải nêu `RoundingMode`, currency scale, rounding stage, chủ sở hữu và version; không tự `HALF_UP` để “sửa” đầu vào.

### 11.4. Locale phải được chỉ rõ

`"1,234"` có thể có nghĩa một nghìn hai trăm ba mươi bốn hoặc một phẩy 234 tùy locale. `"1.234"` cũng có thể mơ hồ. Với machine-to-machine APIs, nên sử dụng một **canonical representation** thay vì suy đoán locale máy JVM. Nếu giao diện người dùng cần phân tích ngôn ngữ tự nhiên/định dạng vùng, phải dùng parser có `Locale`, grouping policy và test các dấu phân cách; giữ raw để audit.

### 11.5. Overflow của phép tổng hợp không phải lỗi của từng input

Ngay cả khi mỗi amount nhỏ hơn 1 triệu VND, tổng của số lượng bản ghi khổng lồ có thể vượt `long`:

~~~java
long total = 0L;
for (long amount : acceptedAmounts) {
    total = Math.addExact(total,amount);
}
~~~

Nếu `Math.addExact` báo tràn, đó là **vấn đề khả năng biểu diễn của phép tổng hợp**, không chứng minh một record nào vượt business cap. Cần tính bằng `BigDecimal`/kiểu đủ rộng hoặc chia kỳ/tổng scope có kiểm soát.

### 11.6. NaN/Infinity là double nhưng không phải giá trị tiền hợp lệ

`Double.parseDouble("NaN")` và `Double.parseDouble("Infinity")` có thể tạo giá trị floating-point đặc biệt. API chuyển đổi không nhất thiết báo lỗi, nhưng chúng thường **không chấp nhận được trong domain money**; nếu bắt buộc dùng floating-point cho một loại chỉ số, cần `Double.isFinite` và chính sách range. Tiền thanh toán không nên lưu bằng double nếu cần chính xác tuyệt đối.

## 12. Thời gian và offset: type hợp lệ, business window vẫn có thể FAIL

### 12.1. Chuyển OffsetDateTime thành Instant

~~~java
OffsetDateTime input = OffsetDateTime.parse(
    "2026-12-09T04:30:00+01:00",
    DateTimeFormatter.ISO_OFFSET_DATE_TIME);

Instant instant = input.toInstant();
LocalDate businessDay = instant
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
// businessDay = 2026-12-09
~~~

R05 có offset `+01:00` nhưng tương đương `10:30+07:00`, thuộc ngày kinh doanh 09/12. Việc raw không có hậu tố `+07:00` **không phải business error**.

### 12.2. Ngày không tồn tại là lỗi conversion

`2026-02-30` không tồn tại trong lịch Gregorian. Một parser strict phải từ chối, không tự đẩy sang tháng 3. Cần golden tests cho 29/2 năm nhuận, 30/2, tháng 13, giờ 25, timezone offset không hợp lệ và chuỗi thiếu offset.

Không dùng `substring(0,10)` để kiểm reporting day: nó không xác nhận timestamp có hợp lệ và không xét offset.

### 12.3. Thiếu offset không được tự đoán timezone

`LocalDateTime.parse("2026-12-09T09:00:00")` có thể thành công, nhưng `LocalDateTime` chưa chỉ một instant duy nhất. R11 thiếu offset và contract **bắt buộc explicit offset**, nên phải trả lỗi chuyển đổi/representation.

Chỉ khi domain **phê duyệt source timezone mặc định** mới có thể áp:

~~~java
// Chỉ minh họa khi contract PHÊ DUYỆT zone mặc định.
var local = java.time.LocalDateTime.parse(
    "2026-12-09T09:00:00");
Instant withAssumedZone = local
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toInstant();
~~~

Không dùng logic này để “cứu” R11 theo fixture. Ở vùng có DST, local datetime còn có thể mơ hồ hoặc không tồn tại; xử lý cần policy cho overlap/gap.

### 12.4. Dùng khoảng nửa mở của ngày

~~~java
LocalDate day = LocalDate.of(2026,12,9);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1)
    .atStartOfDay(zone).toInstant();

boolean inDay =
    !eventInstant.isBefore(start)
    && eventInstant.isBefore(end);
~~~

Dùng khoảng `[start,end)` để tránh đếm hai lần sự kiện ở ranh giới và xử lý nano giây gần cuối ngày. Không giả định **mọi timezone đều có ngày dài đúng 24 giờ**; cần cộng `LocalDate.plusDays(1)` rồi chuyển sang start-of-day theo zone, thay vì cộng cứng 24 giờ.

### 12.5. Ngoài kỳ có thể hợp lệ trong luồng khác

R16 timestamp parse thành công nhưng rơi vào **ngày trước kỳ**. Trong PAID-only daily feed mà contract yêu cầu event-time thuộc ngày 09/12, đó là `OUTSIDE_BUSINESS_DAY`. Tuy nhiên, trong **historical backfill** hoặc late-correction feed, event date ngày 08/12 có thể hợp lệ: phải version hóa eligibility policy, phân biệt event time/ingestion time/processing time/publication time, không cố sửa raw date để cho qua gate.

## 13. Enum, boolean và định dạng đúng kiểu nhưng sai tập giá trị

### 13.1. Một status enum có thể hợp lệ nhưng sai context

~~~java
enum PaymentStatus {
    PAID, CANCELLED, REFUNDED
}

PaymentStatus status =
    PaymentStatus.valueOf("CANCELLED");

boolean validPaidFeed =
    status == PaymentStatus.PAID;
// false
~~~

`CANCELLED` là một **giá trị enum hợp lệ**, nhưng **không thuộc PAID-only feed**. Nếu hệ parse status bằng `Enum.valueOf` rồi dừng lại, nó mới xác nhận vocabulary, chưa xác nhận rule của event stream. R17 cần `STATUS_NOT_PAID`, không phải `INVALID_ENUM_TEXT`.

### 13.2. Unknown enum token khác known-but-disallowed token

| Raw token | Enum parse theo vocabulary | Business PAID-only rule |
|---|---|---|
| `PAID` | PASS | PASS |
| `CANCELLED` | PASS | **FAIL** |
| `REFUNDED` | PASS | **FAIL** theo feed |
| `SETTLEDD` | Không có enum token | **NOT_EVALUATED** nếu phụ thuộc typed status |
| `null` | Missing field | NOT_EVALUATED cho dependent status rule |

Production có thể chọn giữ unknown token dưới dạng `UNKNOWN_STATUS` để không mất row, nhưng không được biến một token không được công nhận thành `CANCELLED` hay `PAID` chỉ vì default switch branch.

### 13.3. Boolean.parseBoolean có thể im lặng trả false

~~~java
boolean a = Boolean.parseBoolean("true");   // true
boolean b = Boolean.parseBoolean("false");  // false
boolean c = Boolean.parseBoolean("yes");    // false!
boolean d = Boolean.parseBoolean("tru");    // false!
~~~

Nếu contract chỉ cho literal `"true"`/`"false"`, không dùng `Boolean.parseBoolean` trực tiếp để nhận input chưa validated: `"yes"` và `"tru"` sẽ bị đánh như false dù đáng lẽ là **INVALID_BOOLEAN_LITERAL**.

~~~java
String rawFlag = "tru";
Boolean strictFlag = switch (rawFlag) {
    case "true" -> Boolean.TRUE;
    case "false" -> Boolean.FALSE;
    default -> null;
};

if (strictFlag == null) {
    // INVALID_BOOLEAN_LITERAL
}
~~~

Trong code thực nên dùng kiểu kết quả explicit success/failure thay vì dùng `null` là trạng thái lỗi, nhất là khi field nullable có ý nghĩa nghiệp vụ riêng.

### 13.4. Domain enum có thể thay đổi theo thời gian

Khi thêm `SETTLED` vào tập trạng thái, parser hiện tại có thể không nhận, còn business rule có thể vẫn chỉ cho `PAID`. Cần quản lý **schema version, mapping/catalog version, effective time** và compatibility tests, tránh nâng cấp parsing library rồi im lặng sửa ý nghĩa báo cáo lịch sử.


## 14. Kiểm tra phụ thuộc: FAIL, NOT_EVALUATED và UNKNOWN là ba tình huống khác

Một pipeline thật có nhiều quy tắc, mỗi rule có tiền đề. Nếu ghi một boolean `valid=false` cho mọi sự cố, sẽ không biết đó là dữ liệu vi phạm, không parse được hay không có authority để kiểm.

### 14.1. Mô hình kết quả theo từng rule

~~~java
enum RuleState {
    PASS,
    FAIL,
    NOT_EVALUATED_DEPENDENCY,
    UNKNOWN_REFERENCE,
    ERROR_EXECUTION
}

record RuleResult(
    String eventId,
    String ruleId,
    String ruleVersion,
    RuleState state,
    String reasonCode
) {}
~~~

Ví dụ với R08 (`amountText="12x00"`):

~~~text
event=R08
AMOUNT_PARSE                 = FAIL (INVALID_INTEGER_TEXT)
AMOUNT_POSITIVE              = NOT_EVALUATED_DEPENDENCY
AMOUNT_MAXIMUM               = NOT_EVALUATED_DEPENDENCY
CURRENCY_VND                 = PASS
CUSTOMER_ID_NONBLANK         = PASS
EVENT_TIME_IN_BUSINESS_DAY   = PASS
STATUS_PAID                  = PASS
~~~

Ở đây `AMOUNT_PARSE=FAIL` là **FAIL của conversion rule**, không phải data-domain FAIL của `AMOUNT_POSITIVE`. Trạng thái `NOT_EVALUATED_DEPENDENCY` cần được lưu và tính vào **required-rule coverage**, không bị loại khỏi planned evaluation universe.

### 14.2. Một dependency DAG đơn giản

~~~mermaid
flowchart TD
 A["Raw amountText"] --> B["Parse amount as long"]
 B --> C["Amount positive"]
 B --> D["Amount within policy max"]
 E["Raw eventAtText"] --> F["Parse OffsetDateTime"]
 F --> G["Business-day membership"]
 H["Raw currency"] --> I["Currency vocabulary / allowed set"]
 J["Raw customerId"] --> K["Customer ID required"]
 K --> L["Customer MDM reference"]
 M["Source manifest / policy versions"] --> N["Evaluation provenance"]
~~~

Nếu `B` fail vì `INVALID_INTEGER_TEXT`, chỉ hai children `C/D` bị `NOT_EVALUATED`; `I/K` độc lập vẫn có thể chạy. Nếu `K` fail do customerId trống, `L` có thể bị skip theo policy, nhưng `C/D/G` vẫn có evidence.

### 14.3. Không nhân một lỗi thành nhiều lỗi nghiệp vụ

Một field raw sai kiểu có thể làm nhiều rules phụ thuộc không chạy. Ví dụ một timestamp invalid ảnh hưởng các checks về business-day window, lateness, interval consistency và sequence ordering. **Không được tính cả bốn là bốn dữ liệu FAIL đã chứng minh**. Chúng là bốn **chưa được kiểm**, có thể cùng một root cause ở representation layer.

Khi hiển thị KPI, nên có:

\[
\mathrm{RequiredRuleCoverage}=
\frac{\#\mathrm{CompletedApplicableRuleChecks}}
{\#\mathrm{PlannedApplicableRuleChecks}}.
\]

Đếm `PASS/FAIL` của completed checks, còn `NOT_EVALUATED/UNKNOWN/ERROR` được báo riêng. Nếu một rule không áp dụng thật sự, dùng `NOT_APPLICABLE` cùng **applicability evidence**; không gọi nó PASS.

### 14.4. Những tình huống mà fail-fast có lý

Có những trường hợp phải dừng toàn record/batch: payload phá schema contract quan trọng, chữ ký không hợp lệ, tenant không xác minh được, nguy cơ bảo mật hoặc giao dịch yêu cầu atomicity. Nhưng khi dừng, cần ghi **record execution state và các rules chưa kiểm**, không công bố tất cả rules cùng FAIL. Cân bằng **thu thập lỗi độc lập** với **giới hạn tài nguyên và dữ liệu nhạy cảm**.

## 15. Chuyển đổi thành công vẫn chưa bảo đảm referential integrity hoặc accuracy

Một event có:

~~~text
eventId=R01
customerId=C001
amountVnd=120000
occurredAt=2026-12-09T02:05:00Z
currency=VND
status=PAID
~~~

có thể PASS tất cả các **local rules** trong code demo. Tuy nhiên:

- `customerId=C001` có thật trong **authoritative Customer MDM** đúng tenant/as-of không?
- `C001` có bị trùng logical identity giữa nhiều nguồn hay tenant không?
- `R01` có thuộc đúng account/khách hàng đã đặt hàng không?
- `120000 VND` có khớp **invoice/settlement ledger có thẩm quyền** không?
- Có **hai events cùng idempotency key** gây tính tiền hai lần không?
- Payment đã settle hay chỉ là event ở trạng thái PAID do producer tự khai?
- Source snapshot đã chốt, liệu có sự kiện bị thiếu trong kỳ không?

Những câu hỏi này thuộc **referential integrity, accuracy, consistency, uniqueness, completeness và timeliness**. Parse thành công là **tiền đề**, không phải câu trả lời.

### 15.1. Thêm tenant và phiên bản authority vào real-world model

Trong production, logical event key thường cần `(tenant_id,source_event_id,source_version)`. Reference lookup có thể cần `(tenant_id,identity_namespace,customer_id,valid_time,reference_snapshot)`. Không nối bằng `customer_id` đơn lẻ nếu nhiều tenants dùng trùng mã.

Ví dụ schematic Java:

~~~java
record ReferenceKey(
    String tenantId,
    String namespace,
    String customerId
) {}

record ReferenceLookup(
    ReferenceKey key,
    String snapshotId,
    boolean authorityClosed,
    int eligibleActiveMatches
) {}

// Khi authority chưa CLOSED:
// result = UNKNOWN_REFERENCE, không phải CUSTOMER_NOT_FOUND.

// Khi authority CLOSED và eligibleActiveMatches==0:
// có thể là missing reference theo business contract.

// Khi eligibleActiveMatches==1:
// referential match PASS, chưa chứng minh đúng người thực.

// Khi eligibleActiveMatches>1:
// AMBIGUOUS_REFERENCE, không chọn LIMIT 1 tùy tiện.
~~~

### 15.2. Reference unavailable không phải lỗi của nguồn

Nếu service MDM trả HTTP 503, query timeout hoặc chỉ gửi một phần shard, **lookup chưa đủ** để xác nhận khách hàng tồn tại/không tồn tại. Đánh `UNKNOWN_REFERENCE` hoặc `ERROR_EXECUTION` có reason và retry policy. Không tự chọn `CUSTOMER_NOT_FOUND` khi API lookup không trả kết quả đáng tin.

### 15.3. Kiểm âm (not found) cần chứng cứ về tính đầy đủ

Để tuyên bố “Customer không tồn tại tại kỳ X”, phải xác nhận nguồn tham chiếu có **authority, time coverage, shard completeness, source-close và snapshot ID**. Không có row trong **cache chưa cập nhật** chỉ là “chưa quan sát thấy row”, chưa phải negative evidence đủ mạnh.

### 15.4. Sự thật tài chính không nằm trong Amount.parseLong

R01 có amount raw đúng biểu diễn và trong business cap, nhưng nếu invoice thực là 125.000 thay vì 120.000, amount **vẫn có thể sai accuracy**. Ngược lại, không được tự gọi amount R09 “gian lận” chỉ vì Java `long` không chứa được giá trị raw; phải xác minh nguồn và phạm vi giá trị trước khi kết luận nghiệp vụ.

## 16. Kiểm đa bản ghi: trùng event, xung đột payload và thứ tự

Một record có đủ typed fields chưa đảm bảo tính duy nhất hoặc consistency theo chuỗi. Sau khi xử lý conversion:

1. Xác định event key đúng tenant/source/version và business grain.
2. Gom **raw attempts** và **logical events** riêng; at-least-once retry có thể tạo nhiều deliveries cùng payload.
3. So full canonical payload hash hoặc các trường được contract quy định.
4. Nếu cùng key nhưng payload giống hệt: có thể là **idempotent retry**, không tự nhân revenue.
5. Nếu cùng key nhưng payload khác: **CONFLICTING_DUPLICATE**; cần provenance/version/authority.
6. Kiểm event ordering, valid state transitions và dependencies dựa trên `Instant` hoặc sequence ID.
7. Giữ nguồn event-time và ingest-time riêng, tránh dùng processing time làm thời gian nghiệp vụ.
8. Lưu kết quả theo evaluation generation, không overwrite corrections.

### 16.1. Demo Set chỉ phát hiện khóa lặp, không đủ chứng minh lỗi

~~~java
import java.util.HashSet;
import java.util.Set;

Set<String> seen = new HashSet<>();

for (var e : parsedEvents) {
    String scopedKey =
        e.tenantId() + "|" + e.eventId();

    if (!seen.add(scopedKey)) {
        // Duplicate logical key candidate:
        // compare source version and payload hash.
    }
}
~~~

Đoạn này là **mô tả ý tưởng**: record `parsedEvents` phải thực sự có `tenantId()` trong ứng dụng, còn `TypedEvent` của demo mục 8 chưa chứa tenant. Không copy đoạn này vào class demo rồi kỳ vọng compile; cần mở rộng domain model và tránh việc ghép chuỗi có delimiter gây collision. Trong production, ưu tiên `record EventKey(String tenantId,String eventId,String version)` với `equals/hashCode` đúng kiểu.

### 16.2. Không đưa trùng raw attempts vào denominator DQ record

Nếu raw source delivery có 19 rows vì event R02 được gửi lại một lần với cùng payload, số raw attempts là 19 nhưng logical events vẫn có thể là **18**. KPI conversion pass rate nên dùng đúng **record population theo hợp đồng** (logical event vs arrival attempts), không âm thầm đổi mẫu số. Phép `DISTINCT` cũng không đủ khi duplicate attempts có payload xung đột; cần phát hiện conflict trước canonicalization.

### 16.3. Rule state chuyển đổi không thay thế business state machine

Một payment state transition `CREATED→AUTHORIZED→PAID` có thể hợp lệ; `PAID→CREATED` có thể vi phạm trình tự. `Enum.valueOf("CREATED")` vẫn thành công. Điều kiện business phải xem **state trước, event sequence, effective time và idempotency**, không chỉ kiểu enum hoặc sự hiện diện trong allowed vocabulary.


## 17. PostgreSQL: raw, conversion errors và typed staging tách riêng

Java là **ranh giới chuyển đổi** trong ví dụ chính. PostgreSQL hỗ trợ lưu **raw evidence, typed output đã kiểm, rejected fields và business findings** để đối chiếu số liệu. Các câu SQL sau dùng **TEMP TABLE/VIEW trong cùng một session**, không chỉnh sửa dữ liệu production. Chạy tuần tự từ mục này, không gọi một `CAST` hàng loạt trên nguồn chưa được kiểm.

### 17.1. Bảng raw giữ đúng 18 sự kiện

~~~sql
CREATE TEMP TABLE dq_java_raw (
    event_id TEXT PRIMARY KEY,
    customer_id TEXT,
    amount_text TEXT,
    currency TEXT,
    event_at_text TEXT,
    status TEXT,
    source_snapshot_id TEXT NOT NULL
        DEFAULT 'PAY-20261209-CLOSED'
);

INSERT INTO dq_java_raw
    (event_id,customer_id,amount_text,
     currency,event_at_text,status)
VALUES
('R01','C001','120000','VND',
 '2026-12-09T09:05:00+07:00','PAID'),
('R02','C002','480000','VND',
 '2026-12-09T23:59:59+07:00','PAID'),
('R03','C003','1','VND',
 '2026-12-09T00:00:00+07:00','PAID'),
('R04','C004','999999','VND',
 '2026-12-09T12:15:00+07:00','PAID'),
('R05','C005','250000','VND',
 '2026-12-09T04:30:00+01:00','PAID'),
('R06','C006','15000','VND',
 '2026-12-09T17:45:00+07:00','PAID'),
('R07','C007','750000','VND',
 '2026-12-09T20:00:00+07:00','PAID'),
('R08','C008','12x00','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R09','C009','9223372036854775808','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R10','C010','600','VND',
 '2026-02-30T09:00:00+07:00','PAID'),
('R11','C011','700','VND',
 '2026-12-09T09:00:00','PAID'),
('R12','C012','0','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R13','C013','-200','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R14','C014','500','USD',
 '2026-12-09T10:00:00+07:00','PAID'),
('R15','   ','600','VND',
 '2026-12-09T10:00:00+07:00','PAID'),
('R16','C016','800','VND',
 '2026-12-08T23:59:59+07:00','PAID'),
('R17','C017','900','VND',
 '2026-12-09T10:00:00+07:00','CANCELLED'),
('R18','C018','1000001','VND',
 '2026-12-09T10:00:00+07:00','PAID');
~~~

`source_snapshot_id` ở đây là **synthetic fixture label**, không chứng minh nguồn sản xuất đã chốt. Sự hiện diện của raw row trong DB chỉ chứng minh ingest, không chứng minh schema business, signature hoặc dữ liệu đủ.

### 17.2. Typed staging chứa đúng 14 records Java đã chuyển thành công

~~~sql
CREATE TEMP TABLE dq_java_typed (
    event_id TEXT PRIMARY KEY
        REFERENCES dq_java_raw(event_id),
    amount_vnd BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    parse_policy_version TEXT NOT NULL
);

-- SIMULATION ONLY:
-- Selected rows are those already known to pass
-- Java 17 conversion. This whitelist is not
-- a production parser or dynamic filter.
INSERT INTO dq_java_typed
    (event_id,amount_vnd,occurred_at,
     parse_policy_version)
SELECT
    r.event_id,
    r.amount_text::BIGINT,
    r.event_at_text::TIMESTAMPTZ,
    'JAVA_PARSE_V1'
FROM dq_java_raw AS r
WHERE r.event_id IN (
 'R01','R02','R03','R04','R05','R06','R07',
 'R12','R13','R14','R15','R16','R17','R18'
);
~~~

**Giới hạn quan trọng:** `::BIGINT`/`::TIMESTAMPTZ` trong ví dụ trên chỉ áp dụng cho 14 giá trị **biết trước là parseable** và dùng để dựng typed staging. Không được dùng câu `SELECT amount_text::BIGINT FROM dq_java_raw` trên cả 18 rows vì R08/R09 sẽ gây lỗi statement, có thể làm mất kết quả của toàn batch.

Trong production, typed values nên được ghi **từ kết quả parser đã xác minh**, kèm `parse_policy_version`, field evidence và snapshot ID. PostgreSQL cast không mặc nhiên có cùng lexical/offset policy với Java; ví dụ `'2026-12-09T09:00:00'::timestamptz` có thể được diễn giải theo timezone của session thay vì báo thiếu offset như contract Java. Do đó việc cast ở SQL không phải kiểm chứng độc lập sự tương đương parser cho R11.

### 17.3. Error ledger giữ từng trường không chuyển được

~~~sql
CREATE TEMP TABLE dq_java_parse_error (
    event_id TEXT NOT NULL
        REFERENCES dq_java_raw(event_id),
    field_name TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    parse_policy_version TEXT NOT NULL,
    PRIMARY KEY (event_id,field_name,reason_code)
);

INSERT INTO dq_java_parse_error
    (event_id,field_name,reason_code,
     parse_policy_version)
VALUES
('R08','amountText','INVALID_INTEGER_TEXT',
 'JAVA_PARSE_V1'),
('R09','amountText','OUT_OF_RANGE_LONG',
 'JAVA_PARSE_V1'),
('R10','eventAtText','INVALID_OFFSET_DATETIME',
 'JAVA_PARSE_V1'),
('R11','eventAtText','MISSING_OFFSET',
 'JAVA_PARSE_V1');
~~~

Một event production có thể có **hai field errors** và do đó nhiều rows trong `dq_java_parse_error`. Muốn đếm events lỗi, dùng `COUNT(DISTINCT event_id)` hoặc tập khóa; `COUNT(*)` của ledger này là **finding count**. Ngoài mã lỗi, hệ thật nên lưu safe raw reference/hash, validation build ID, timestamp, owner, schema/policy version và nguồn gửi; tránh log PII hoặc raw payload không cần thiết.

### 17.4. Đối soát raw với typed và rejected key sets

~~~sql
SELECT
    (SELECT COUNT(*) FROM dq_java_raw)
        AS raw_events,
    (SELECT COUNT(*) FROM dq_java_typed)
        AS typed_events,
    (SELECT COUNT(DISTINCT event_id)
     FROM dq_java_parse_error)
        AS conversion_error_events;
~~~

Kết quả **18, 14, 4**.

~~~sql
SELECT
    r.event_id,
    CASE
      WHEN t.event_id IS NOT NULL
       AND EXISTS (
          SELECT 1
          FROM dq_java_parse_error AS e
          WHERE e.event_id=r.event_id
       )
      THEN 'INVALID_BOTH_TYPED_AND_REJECTED'
      WHEN t.event_id IS NOT NULL
      THEN 'CONVERTED'
      WHEN EXISTS (
          SELECT 1
          FROM dq_java_parse_error AS e
          WHERE e.event_id=r.event_id
      )
      THEN 'CONVERSION_ERROR'
      ELSE 'UNACCOUNTED_RAW_EVENT'
    END AS parse_status
FROM dq_java_raw AS r
LEFT JOIN dq_java_typed AS t
  ON t.event_id=r.event_id
ORDER BY r.event_id;
~~~

Fixture có **14 CONVERTED, 4 CONVERSION_ERROR**, không có `INVALID_BOTH` hoặc `UNACCOUNTED`. Trong production cần giữ cả **source manifest expected events**: một record đã published nhưng chưa xuất hiện trong raw DB sẽ không được câu query bắt đầu từ `dq_java_raw` phát hiện.

## 18. PostgreSQL: business validation chỉ trên typed staging

Business rules không thực hiện `CAST` từ raw text. Chúng lấy `amount_vnd` và `occurred_at` đã thuộc đúng kiểu:

~~~sql
CREATE TEMP VIEW dq_java_business_eval AS
SELECT
    r.event_id,
    s.amount_vnd,
    s.occurred_at,
    issues.reason_codes,
    CASE
      WHEN cardinality(issues.reason_codes)=0
        THEN 'PASS'
      ELSE 'BUSINESS_FAIL'
    END AS business_outcome
FROM dq_java_typed AS s
JOIN dq_java_raw AS r
  ON r.event_id=s.event_id
CROSS JOIN LATERAL (
    SELECT array_remove(
      ARRAY[
        CASE WHEN s.amount_vnd<=0
          THEN 'AMOUNT_NOT_POSITIVE' END,
        CASE WHEN s.amount_vnd>1000000
          THEN 'AMOUNT_ABOVE_LIMIT' END,
        CASE WHEN r.currency IS DISTINCT FROM 'VND'
          THEN 'UNSUPPORTED_CURRENCY' END,
        CASE WHEN r.customer_id IS NULL
              OR btrim(r.customer_id)=''
          THEN 'CUSTOMER_ID_REQUIRED' END,
        CASE WHEN r.status IS DISTINCT FROM 'PAID'
          THEN 'STATUS_NOT_PAID' END,
        CASE WHEN s.occurred_at
                    < TIMESTAMPTZ '2026-12-09 00:00:00+07'
               OR s.occurred_at
                    >= TIMESTAMPTZ '2026-12-10 00:00:00+07'
          THEN 'OUTSIDE_BUSINESS_DAY' END
      ]::TEXT[],
      NULL
    ) AS reason_codes
) AS issues;
~~~

### 18.1. Kết quả lỗi nghiệp vụ dự kiến

~~~sql
SELECT
    event_id,amount_vnd,
    business_outcome,reason_codes
FROM dq_java_business_eval
WHERE business_outcome='BUSINESS_FAIL'
ORDER BY event_id;
~~~

| Event | Typed amount | Finding |
|---|---:|---|
| R12 | 0 | `AMOUNT_NOT_POSITIVE` |
| R13 | −200 | `AMOUNT_NOT_POSITIVE` |
| R14 | 500 | `UNSUPPORTED_CURRENCY` |
| R15 | 600 | `CUSTOMER_ID_REQUIRED` |
| R16 | 800 | `OUTSIDE_BUSINESS_DAY` |
| R17 | 900 | `STATUS_NOT_PAID` |
| R18 | 1.000.001 | `AMOUNT_ABOVE_LIMIT` |

**Không có R08–R11** trong view business vì chúng không có typed row. Điều này **không có nghĩa business PASS**; chúng là **NOT_EVALUATED_DEPENDENCY** đối với những rules cần amount/date typed.

### 18.2. Một event có thể có nhiều finding

`reason_codes` là một array, không phải một chuỗi outcome duy nhất. Nếu thêm event có amount âm và currency USD, array có thể chứa hai codes. Tổng số `cardinality(reason_codes)` là **số findings**, không nhất thiết bằng số `BUSINESS_FAIL` events.

~~~sql
SELECT
    event_id,
    cardinality(reason_codes) AS finding_count
FROM dq_java_business_eval
WHERE business_outcome='BUSINESS_FAIL'
ORDER BY event_id;
~~~

Trong fixture, mỗi R12–R18 có một finding nên tổng **7 findings trên 7 events**; production có thể khác.

### 18.3. Đối soát từng event thay vì chỉ so tỷ lệ

~~~sql
SELECT
    r.event_id,
    CASE
      WHEN t.event_id IS NULL
       AND EXISTS (
         SELECT 1 FROM dq_java_parse_error AS e
         WHERE e.event_id=r.event_id
       )
        THEN 'CONVERSION_ERROR'
      WHEN t.event_id IS NULL
        THEN 'UNACCOUNTED'
      WHEN b.business_outcome='PASS'
        THEN 'PASS'
      WHEN b.business_outcome='BUSINESS_FAIL'
        THEN 'BUSINESS_FAIL'
      ELSE 'ERROR_BUSINESS_NOT_EVALUATED'
    END AS final_local_outcome
FROM dq_java_raw AS r
LEFT JOIN dq_java_typed AS t
  ON t.event_id=r.event_id
LEFT JOIN dq_java_business_eval AS b
  ON b.event_id=r.event_id
ORDER BY r.event_id;
~~~

Phải thấy `R01–R07=PASS`, `R08–R11=CONVERSION_ERROR`, `R12–R18=BUSINESS_FAIL`. Ở production, cần thêm guard **typed và rejected không cùng tồn tại**, cùng parser policy/version của Java và đúng source snapshot. Đừng cho một lỗi write-sink làm mất dòng và mặc định `UNACCOUNTED=PASS`.

## 19. PostgreSQL: tổng hợp metric và kiểm bất biến key set

### 19.1. Business denominator phải là typed events đã được đánh giá

~~~sql
SELECT
    COUNT(*) AS business_evaluated_n,
    COUNT(*) FILTER (
      WHERE business_outcome='PASS'
    ) AS business_pass_n,
    COUNT(*) FILTER (
      WHERE business_outcome='BUSINESS_FAIL'
    ) AS business_fail_n,
    SUM(amount_vnd) FILTER (
      WHERE business_outcome='PASS'
    ) AS accepted_amount_sum_vnd
FROM dq_java_business_eval;
~~~

Kết quả **business_evaluated=14**, **PASS=7**, **FAIL=7**, tổng tiền qua local checks **2.615.000 VND**.

### 19.2. Report toàn bộ raw population

~~~sql
WITH counts AS (
    SELECT
      (SELECT COUNT(*) FROM dq_java_raw)
        AS raw_n,
      (SELECT COUNT(*) FROM dq_java_typed)
        AS converted_n,
      (SELECT COUNT(DISTINCT event_id)
       FROM dq_java_parse_error)
        AS conversion_error_n,
      (SELECT COUNT(*) FROM dq_java_business_eval
       WHERE business_outcome='PASS')
        AS pass_n,
      (SELECT COUNT(*) FROM dq_java_business_eval
       WHERE business_outcome='BUSINESS_FAIL')
        AS business_fail_n
)
SELECT
    raw_n,converted_n,conversion_error_n,
    pass_n,business_fail_n,
    raw_n-converted_n AS business_not_evaluated_n,
    ROUND(
      100.0*converted_n/NULLIF(raw_n,0),2
    ) AS conversion_coverage_pct,
    ROUND(
      100.0*pass_n/NULLIF(converted_n,0),2
    ) AS business_pass_given_evaluated_pct,
    ROUND(
      100.0*pass_n/NULLIF(raw_n,0),2
    ) AS known_pass_across_raw_pct
FROM counts;
~~~

Kỳ vọng:

~~~text
raw_n=18
converted_n=14
conversion_error_n=4
pass_n=7
business_fail_n=7
business_not_evaluated_n=4
conversion_coverage_pct=77.78
business_pass_given_evaluated_pct=50.00
known_pass_across_raw_pct=38.89
~~~

Nếu denominator=0, dùng `NULLIF` cho NULL/N/A thay vì chia lỗi hay mặc định 100%. Business pass among converted chỉ đáng tin nếu **mỗi converted row có một terminal business result** đúng rule version và evaluator đã hoàn tất.

### 19.3. Golden assertions trên fixture

~~~sql
DO $audit$
DECLARE
    n_raw INTEGER;
    n_typed INTEGER;
    n_errors INTEGER;
    n_pass INTEGER;
    n_fail INTEGER;
    n_unaccounted INTEGER;
BEGIN
    SELECT COUNT(*) INTO n_raw FROM dq_java_raw;
    SELECT COUNT(*) INTO n_typed FROM dq_java_typed;

    SELECT COUNT(DISTINCT event_id) INTO n_errors
    FROM dq_java_parse_error;

    SELECT
      COUNT(*) FILTER (WHERE business_outcome='PASS'),
      COUNT(*) FILTER (WHERE business_outcome='BUSINESS_FAIL')
    INTO n_pass,n_fail
    FROM dq_java_business_eval;

    SELECT COUNT(*) INTO n_unaccounted
    FROM dq_java_raw AS r
    WHERE NOT EXISTS (
        SELECT 1 FROM dq_java_typed AS t
        WHERE t.event_id=r.event_id
    )
    AND NOT EXISTS (
        SELECT 1 FROM dq_java_parse_error AS e
        WHERE e.event_id=r.event_id
    );

    IF n_raw<>18 OR n_typed<>14 OR n_errors<>4
       OR n_pass<>7 OR n_fail<>7 OR n_unaccounted<>0
       OR n_typed+n_errors<>n_raw
       OR n_pass+n_fail<>n_typed THEN
        RAISE EXCEPTION
          'Java DQ fixture mismatch: %/%/%/%/%/%',
          n_raw,n_typed,n_errors,n_pass,n_fail,
          n_unaccounted;
    END IF;
END
$audit$;
~~~

Đây là **assertions của synthetic fixture**, không phải tập hardcode được dùng trên production. Các giá trị 18/14/4/7/7 phải đến từ **nguồn manifest và evaluation ledger thật** khi vận hành; không suy KPI hoàn thành chỉ từ các rows mà sink may mắn ghi được.

### 19.4. Chứng cứ không trùng typed và parse rejection

~~~sql
SELECT t.event_id
FROM dq_java_typed AS t
JOIN dq_java_parse_error AS e
  ON e.event_id=t.event_id;
~~~

Fixture trả **0 rows**. Nếu có cùng `(event_id,source_version,parse_policy)` xuất hiện ở typed và rejected trong một evaluation generation, đó là mâu thuẫn quản trị trạng thái. Cần resolve bằng transactional upsert/versioned ledger, không dùng `DISTINCT` để che conflict.


## 20. Parity Java–SQL: cùng kiểu dữ liệu nhưng khác quy tắc parse

Một lỗi dễ bỏ qua là Java loại bản ghi ở cửa parse, còn PostgreSQL chấp nhận nó do cú pháp cast hoặc timezone session khác. Khi dùng song song Java và SQL, cần thống nhất **input lexical contract, timezone, decimal scale và normalization**.

| Raw input | Java theo policy bài học | Một công cụ khác có thể làm | Nguy cơ |
|---|---|---|---|
| `"100"` | Signed long, thành công | BIGINT thành công | Thường tương thích |
| `"+100"` | Regex bài học từ chối, dù `Long.parseLong` tự nó có thể nhận | SQL BIGINT cast có thể nhận dấu + | Divergence |
| `"00100"` | Parse thành 100 | BIGINT thành 100 | Mất leading zeros nếu là identity |
| `"12x00"` | INVALID_INTEGER_TEXT | CAST error | Không có typed amount |
| `"9223372036854775808"` | OUT_OF_RANGE_LONG | BIGINT overflow | Không phải business max |
| `"1000.00"` | Không đúng integer lexical contract | NUMERIC parse được | Parser nới representation policy |
| `"2026-12-09T09:00:00"` | MISSING_OFFSET | TIMESTAMPTZ có thể dùng session zone | Che source thiếu offset |
| `"2026-02-30T09:00:00+07:00"` | INVALID_OFFSET_DATETIME | Parser lenient có thể normalize | Sai ngày nghiệp vụ |
| Customer ID toàn Unicode whitespace | `String.isBlank` có ngữ nghĩa riêng | `btrim` mặc định chỉ xử lý tập khác | Lệch completeness |
| `"CANCELLED"` status | Enum có thể parse đúng | TEXT type success | Vẫn sai PAID-only feed |

Không nhất thiết bắt buộc hai parser có cùng code, nhưng **trên cùng raw fixture + policy, per-event field states và business outcomes phải giống nhau**. Khác biệt được phép cần được định nghĩa trong migration contract, không ẩn trong implementation.

### 20.1. Expected parity theo từng event

| Events | Java conversion | Java business | PostgreSQL expected |
|---|---|---|---|
| R01–R07 | PARSED | PASS | Typed + PASS |
| R08 | INVALID_INTEGER_TEXT | Amount checks NOT_EVALUATED | Parse-error ledger |
| R09 | OUT_OF_RANGE_LONG | Amount checks NOT_EVALUATED | Parse-error ledger |
| R10 | INVALID_OFFSET_DATETIME | Time checks NOT_EVALUATED | Parse-error ledger |
| R11 | MISSING_OFFSET | Time checks NOT_EVALUATED | Parse-error ledger |
| R12,R13 | PARSED | AMOUNT_NOT_POSITIVE | Typed + BUSINESS_FAIL |
| R14 | PARSED | UNSUPPORTED_CURRENCY | Typed + BUSINESS_FAIL |
| R15 | PARSED | CUSTOMER_ID_REQUIRED | Typed + BUSINESS_FAIL |
| R16 | PARSED | OUTSIDE_BUSINESS_DAY | Typed + BUSINESS_FAIL |
| R17 | PARSED | STATUS_NOT_PAID | Typed + BUSINESS_FAIL |
| R18 | PARSED | AMOUNT_ABOVE_LIMIT | Typed + BUSINESS_FAIL |

Chỉ so `7 PASS` giữa hai nguồn là chưa đủ: một lỗi bị bỏ sót có thể bù bằng lỗi khác bị đánh thừa. Hãy so **tập event IDs, typed values, reason codes, rule versions, source snapshots và trạng thái các rule chưa được đánh giá**.

### 20.2. Full outer join để phát hiện bản ghi chỉ có ở một evaluator

Hai bảng bên dưới là schema **giả định trong môi trường kiểm thử parity**, không phải bảng TEMP fixture mục 17.

~~~sql
SELECT
  COALESCE(j.event_id,s.event_id) AS event_id,
  j.terminal_outcome AS java_outcome,
  s.terminal_outcome AS sql_outcome
FROM java_evaluation_outcome AS j
FULL OUTER JOIN sql_evaluation_outcome AS s
  ON s.run_id=j.run_id
 AND s.event_id=j.event_id
 AND s.source_version=j.source_version
 AND s.policy_version=j.policy_version
WHERE j.terminal_outcome IS DISTINCT
    FROM s.terminal_outcome;
~~~

`FULL OUTER JOIN` giữ kết quả thiếu ở một phía, trong khi `INNER JOIN` có thể **che missing evaluations**. Với production nên thêm điều kiện lọc một run/policy generation cụ thể, so per-rule evidence và kiểm unique key của cả hai outputs trước join.

## 21. Error ledger có cấu trúc: không chỉ lưu chuỗi "invalid"

Mỗi lớp cần owner và điều kiện phục hồi khác nhau: dữ liệu nguồn thiếu field, converter chọn kiểu quá nhỏ, business policy không phù hợp, master reference chưa chốt hoặc runner timeout.

### 21.1. Thông tin cần giữ cho một evaluation

~~~text
evaluation_id
run_id, source_system, tenant_id, source_event_id
source_version, source_snapshot_id, raw_payload_ref/hash
schema_version, parse_policy_version, business_rule_version
attempt_number, evaluation_generation
field_name, rule_id, rule_dimension
phase = SCHEMA | PRESENCE | CONVERSION | BUSINESS
        | REFERENCE | CROSS_RECORD | EXECUTION
result = PASS | FAIL | NOT_EVALUATED | UNKNOWN
terminal_record_state
reason_code, safe_evidence_ref
typed_value_provenance, normalized_value_policy
authority_snapshot_id, reference_health_state
evaluated_at, elapsed_ms, query_build_id
event_owner, rule_owner, remediation_owner
incident_id, correction_event_id, superseded_evaluation_id
publication_version, business_approval, residual_risk
~~~

Một record có thể có **nhiều findings**, nhưng chỉ một terminal record state theo đúng `(run,event,source_version,policy,generation)`. Không đếm nhiều findings thành nhiều bản ghi bị ảnh hưởng.

### 21.2. Raw, typed, findings và publication là các lớp khác nhau

~~~mermaid
flowchart TD
 A["Raw immutable input"] --> B["Schema & type conversion"]
 B --> C["Typed representation"]
 C --> D["Business validations"]
 D --> E["Reference / cross-record validations"]
 B --> F["Evaluation + execution ledger"]
 D --> F
 E --> F
 F --> G["Metrics, coverage & publish gate"]
 G --> H["Quarantine / publish / versioned correction"]
~~~

Mỗi lớp phải liên kết cùng source identity và policy provenance. Không để một business validator sửa `raw.amountText` rồi ghi đè raw event, vì như vậy mất before-state khi audit.

### 21.3. Retry và correction không phải cùng một việc

- **Delivery attempt:** source gửi lại cùng logical event; có thể nhiều raw messages.
- **Evaluation attempt:** checker thử lại sau timeout.
- **Terminal evaluation:** một kết luận theo key/version/generation.
- **Issue lifecycle:** OPEN, RESOLVED hoặc REOPENED theo evidence.
- **Correction event:** input version mới có thay đổi, không phải attempt trùng.

Nếu source sửa `12x00→12000`, phải có approval/evidence và source version mới. Không tự thay ký tự `x` thành `0` hoặc đặt default amount=0 để cho parser “thành công”. Business rules vẫn phải được chạy trên bản sửa đã typed.

### 21.4. Bảo vệ dữ liệu khi ghi lỗi

Không cần log full customer PII hoặc payload nhạy cảm vào console để minh chứng `NumberFormatException`. Một finding an toàn có thể là:

~~~text
event_hash
field_name=amountText
reason_code=INVALID_INTEGER_TEXT
raw_length=5
parse_policy_version=JAVA_PARSE_V1
source_snapshot_ref
safe_validation_id
~~~

Nếu phải giữ raw để hỗ trợ sửa, sử dụng kho evidence có access controls, retention và audit. Không đưa raw payload hoặc secret vào public error message/stack trace.


## 22. API, batch và stream: cùng nguyên nhân, hành vi xử lý có thể khác

| Bối cảnh | Khi conversion error | Khi business FAIL | Chứng cứ quan trọng |
|---|---|---|---|
| API đơn | Có thể trả 4xx với machine-readable error | Có thể trả 4xx khác theo contract | Field, code, request ID |
| File batch | Quarantine record, giữ row number | Hold/loại theo severity | File hash, batch ID |
| Streaming | Dead-letter có partition/offset | Controlled hold hoặc reject | Offset, idempotency key |
| Financial critical action | Không thực thi nếu required fields chưa xác minh | Hold theo risk rule | Approval + side effects |
| Profiling | Đếm conversion errors theo field/source | Chỉ số business trên eligible typed | Coverage/denominator |
| Historical replay | Pin schema/parse versions | Có thể restate báo cáo | Source/ref snapshot và generation |

### 22.1. HTTP status không có một đáp án duy nhất

Một API có thể chọn **400** cho cấu trúc/field representation, **422** cho request có thể đọc nhưng không đáp ứng domain contract, **409** cho conflict trạng thái/idempotency. Cách áp dụng là **quyết định API contract**, không phải quy tắc mọi conversion error bắt buộc 400 và mọi business error bắt buộc 422.

Một response giả lập:

~~~json
{
  "requestId":"req-demo-001",
  "eventId":"R08",
  "outcome":"REJECTED",
  "phase":"CONVERSION",
  "errors":[
    {
      "field":"amountText",
      "reasonCode":"INVALID_INTEGER_TEXT",
      "retryable":false
    }
  ],
  "parsePolicyVersion":"JAVA_PARSE_V1"
}
~~~

Không đưa Java stack trace hoặc raw dữ liệu nhạy cảm vào public API. `retryable=false` nghĩa là **gửi lại cùng payload không sửa được text**; producer cần correction.

### 22.2. Batch phải tính cả records bị từ chối

Giả sử 1.000 raw events, 980 converted và 20 parse rejected; trong 980 converted, có 970 local business PASS. Khi đó:

\[
\mathrm{ConversionCoverage}=980/1000=98\%,
\]

\[
\mathrm{BusinessPassGivenChecked}
=970/980\approx98{,}98\%,
\]

\[
\mathrm{KnownBusinessPassAcrossRaw}
=970/1000=97\%.
\]

Ba chỉ số có ý nghĩa khác nhau. Không gọi 98,98% là tỷ lệ business PASS của toàn bộ 1.000 raw events. Hai mươi events chưa được chấm có thể chứa lỗi nghiệp vụ, cần được quản lý.

### 22.3. Streaming commit và DLQ

Khi một consumer không parse được event, không được commit offset rồi làm mất payload trước khi **durable quarantine/dead-letter evidence** được ghi thành công, trừ khi hệ có một recovery design khác được phê duyệt. Nếu một business gate FAIL, phải tách trạng thái **transport accepted**, **DQ rejected/quarantined** và **business action blocked**. Network ACK không chứng minh nghiệp vụ đã sử dụng dữ liệu đúng.

DLQ events vẫn thuộc **source manifest population**, không được bỏ khỏi denominator của conversion/quality coverage chỉ vì chúng chưa vào canonical sink.

## 23. Giám sát chất lượng của dữ liệu và của chính bộ kiểm

**Nhóm dữ liệu/ingest**: schema missing, field NULL/blank, lexical failures, overflow, timestamp parse, số source events, versions bị ảnh hưởng, tần suất sau release.

**Nhóm nghiệp vụ**: amount không dương/quá cap, currency sai, status sai, ngoài window, Customer MDM không tồn tại, duplicates/cross-field inconsistencies và ảnh hưởng downstream.

**Nhóm khả năng đánh giá**: rule coverage, reference health, timeout, resource exhaustion, aborted transactions, stale outcomes, quarantine backlog, failed replay và khả năng gửi cảnh báo.

### 23.1. Metric definitions

| Metric | Numerator | Denominator |
|---|---|---|
| `conversion_error_rate` | Unique conversion-error events | Raw events attempted |
| `presence_failure_rate` | Events thiếu required fields | Raw applicable events |
| `field_conversion_error_count` | Field parse errors | Planned field conversion checks |
| `business_evaluation_coverage` | Events đủ typed input cho required rules | Eligible raw events |
| `business_fail_given_checked` | Business-failed events | Business-evaluated events |
| `known_pass_across_raw` | Local business PASS events | Eligible raw events |
| `not_evaluated_dependency_count` | Checks không chạy do thiếu typed dependency | Planned applicable checks |
| `reference_unknown_count` | Lookup chưa thể xác minh do master health | Applicable reference checks |
| `quarantine_repair_latency` | Thời gian từ reject đến correction được xác nhận | Repaired events |
| `duplicate_terminal_evaluations` | Keys có nhiều hơn một terminal state trong cùng generation | Evaluated keys |
| `stale_policy_result_count` | Outcomes dùng policy/snapshot cũ không phù hợp | Published evaluations |

### 23.2. Alert khi tỷ lệ "tốt" nhưng coverage giảm

Nếu `business_fail_given_checked` giảm từ 10% xuống 1% sau khi một schema change làm 50% events không parse được, dashboard trông đẹp hơn nhưng **không có evidence chất lượng thực cải thiện**. Alert phải theo dõi:

- `business_evaluation_coverage` giảm.
- `INVALID_INTEGER_TEXT` hoặc `OUT_OF_RANGE_LONG` tăng.
- Các business rules bất thường có quá nhiều `NOT_EVALUATED`.
- Reference outage khiến checks chuyển sang UNKNOWN.
- Timeliness rule phát hiện lệch offset sau thay đổi serializer.
- Quarantine/DLQ backlog quá thời hạn remediation.
- Critical rule bị timeout; không được chuyển TIMEOUT thành business FAIL.
- Source manifest chưa chốt hoặc arrival gap làm mẫu số thiếu.

### 23.3. Không đồng nhất lỗi số lượng ít với rủi ro thấp

Một lỗi overflow trong trường lượng tiền tài chính có thể đòi HOLD dù chỉ 1/18 records. Ngược lại, nhiều lần retry cùng payload không có side effect có thể là thông tin transport. Severity nên phụ thuộc **điều gì đã xảy ra hoặc có thể bị ảnh hưởng trong nghiệp vụ**, không chỉ tỷ lệ lỗi.

## 24. Runbook: tìm đúng nguyên nhân, sửa và đánh giá lại

| Bước | Việc thực hiện | Bằng chứng / owner |
|---|---|---|
| 1. Khóa scope | Pin run/source/tenant/event IDs/schema/policy | DQ/on-call |
| 2. Bảo toàn raw | Giữ immutable source payload ref và delivery history | Ingest/source owner |
| 3. Phân loại | Presence, lexical, type range, business, reference, execution | Parser + rule owners |
| 4. Đếm impact | Unique events, field findings, required checks chưa chấm | Data steward |
| 5. Giới hạn | Hold/quarantine critical events, không tự default tiền | Business risk owner |
| 6. Đối chiếu | So producer raw, Java conversion, SQL typed staging | Engineer |
| 7. RCA | Producer malformed, converter quá hẹp, contract đổi, master outage? | Root-cause owner |
| 8. Sửa | Approved source correction, converter fix hoặc rule policy revision | Source/engineering owner |
| 9. Replay | Versioned event và idempotency guard | Platform + consumers |
| 10. Revalidate | Chạy parse/business/reference trên đúng snapshot và version | DQ owner |
| 11. Reconcile | Kiểm downstream side effects/ACK và báo cáo restatement | Consumer/business |
| 12. Ngăn tái phát | Golden fixtures, canary, alert/metric và compatibility tests | Data platform |
| 13. Đóng | Có outcome/approval/residual risk và audit evidence | Business owner |

### 24.1. R09 vượt phạm vi long

Không thay `long` thành `double` để nhét số khổng lồ nhưng mất độ chính xác. Kiểm raw source, đơn vị (VND/nghìn đồng/cents), schema type, expected range và chứng cứ nghiệp vụ. Nếu domain thực sự cần số lớn, có thể chuyển sang `BigDecimal`/NUMERIC qua versioned contract migration; nếu source sai đơn vị, producer phải phát correction.

### 24.2. R10 ngày 30/2 không tồn tại

Không tự gán `Instant.now()` hoặc đẩy sang tháng 3 để có typed timestamp. Điều tra serialization/timezone bug, yêu cầu producer sửa với version và bằng chứng. Khi chưa parse được time, các rules cần thời điểm phải `NOT_EVALUATED`; không ghi `OUTSIDE_BUSINESS_DAY` không có chứng cứ.

### 24.3. R14 currency USD trong feed VND

Parser không sai; field có dạng chuỗi hợp lệ. Kiểm routing, consumer data contract và mapping source. Không đổi `USD→VND` nếu chưa có authority, exchange rate, valid-time và quy tắc làm tròn; đây có thể là một phép chuyển tiền tệ phải phê duyệt, không phải text normalization.

### 24.4. Conversion coverage tăng bất ngờ sau thay code

Không tự kết luận quality đã cải thiện. Parser mới có thể chấp nhận thêm chuỗi không được phép, tự gán timezone, làm tròn phần lẻ, đổi null→0. Phải chạy side-by-side trên **cùng raw snapshot**, so per-event typed outputs và downstream business rules, rồi mới đánh giá tác động.

### 24.5. Đóng incident không chỉ khi đã parse

Khi R08 được sửa từ `12x00` thành `12000`, phải tiếp tục kiểm amount business range, currency, event time, Customer reference, uniqueness và downstream effects; cần ACK/correction evidence theo hợp đồng. **Sửa được biểu diễn không có nghĩa nghiệp vụ tự đúng.**


## 25. Bài tập độc lập: 16 sự kiện của luồng `PAID_EVENTS`

Một nguồn khác gửi 16 raw events `S01–S16`. Contract giống ví dụ chính: `amountText` là signed integer ASCII có thể có dấu trừ, không có phân cách hàng nghìn; chuyển sang `long`; amount phải **1–1.000.000 VND**; currency **VND**; `customerId` nonblank; `status` phải **PAID**; event time là ISO 8601 có UTC offset và phải nằm trong ngày **2026-12-09 tại Asia/Ho_Chi_Minh**, khoảng nửa mở.

Input mặc định của dòng không ghi khác biệt:

~~~text
customerId  = P<event number>
currency    = VND
eventAtText = 2026-12-09T10:00:00+07:00
status      = PAID
~~~

Hai bản ghi có cùng sự thật theo `Instant` dù biểu diễn offset khác nhau sẽ được đánh giá cùng business-day policy. Không có duplicate logical event IDs trong bộ dữ liệu này. Các giá trị là **synthetic**, không phải giao dịch thật.

### 25.1. Dữ liệu cho bài tập

| Event | amountText | Điểm đặc biệt | Hướng kiểm |
|---|---|---|---|
| **S01** | `100000` | Giá trị mặc định khác | Raw đơn giản |
| **S02** | `1` | Giá trị dương nhỏ nhất | Boundary |
| **S03** | `500000` | event time `2026-12-09T03:00:00Z` | UTC offset khác |
| **S04** | `1000000` | Đúng giới hạn trên của rule | Boundary |
| **S05** | `7000` | event time `2026-12-09T23:59:59+07:00` | Cuối kỳ |
| **S06** | `40000` | event time `2026-12-09T00:00:00+07:00` | Đầu kỳ |
| **S07** | `3.5` | Các trường khác mặc định | Decimal text trong integer-only contract |
| **S08** | `200` | event time `2026-12-09T08:00:00` | Thiếu offset |
| **S09** | `9223372036854775808` | Các trường khác mặc định | Vượt signed long |
| **S10** | **SQL/JSON NULL** | amountText không có giá trị | Required presence |
| **S11** | `0` | Các trường khác mặc định | Domain amount |
| **S12** | `-1` | Các trường khác mặc định | Domain amount |
| **S13** | `500` | currency `USD` | Domain currency |
| **S14** | `700` | customerId ba dấu cách | Domain completeness |
| **S15** | `800` | event time `2026-12-10T00:00:00+07:00` | Ngay ranh giới kết thúc |
| **S16** | `900` | status `REFUNDED` | Domain status |

Bài tập yêu cầu **tách lỗi hiện diện khỏi conversion error**: S10 có required amount NULL nên không được tính như số `0` hoặc mặc định là `NumberFormatException`. Các records có typed amount nhưng sai domain vẫn phải được đưa vào tập **business-evaluated**.

### 25.2. Câu hỏi cơ bản và phân loại

1. Có bao nhiêu raw logical events và bao nhiêu required fields có trong hợp đồng?
2. Grain của raw event, conversion attempt và terminal local evaluation là gì?
3. Có bao nhiêu events chuyển đổi đủ `amount` và `event-time` thành công?
4. Có bao nhiêu events bị lỗi chuyển đổi kiểu **thực sự**?
5. Có bao nhiêu events bị thiếu required amount field, tách khỏi lỗi chuyển đổi?
6. S07 có phải `NumberFormatException` theo hợp đồng không, hay là một giá trị decimal hợp lệ nghiệp vụ?
7. S08 thiếu offset thuộc lớp nào? Có được tự gán `Asia/Ho_Chi_Minh` không?
8. S09 vượt phạm vi kiểu hay vượt business cap? Có thể kết luận luôn hai lỗi cùng lúc không?
9. S10 khác S11 như thế nào khi nhìn vào raw amount?
10. S11 chuyển đổi được không? Vì sao business FAIL?
11. S12 chuyển đổi được không? Vì sao business FAIL?
12. S13 sai ở layer conversion hay business?
13. S14 có lỗi kiểu ở `amount` không? Lỗi dữ liệu nào xảy ra?
14. S15 có parse timestamp thành công không? Tại sao không thuộc ngày 09/12?
15. S16 có thể là một status enum hợp lệ không? Vì sao vẫn FAIL trong luồng PAID-only?
16. S03 thuộc ngày nào ở `Asia/Ho_Chi_Minh`? Có PASS không?
17. S04 ở đúng giới hạn 1.000.000 VND có PASS không?
18. S05 và S06 ở hai ranh giới business-day khác nhau được phân loại thế nào?
19. Đếm số terminal PASS, BUSINESS_FAIL, CONVERSION_ERROR và MISSING_REQUIRED_FIELD.
20. Kiểm phương trình bảo toàn số raw events từ bốn terminal categories.

### 25.3. Câu hỏi về metric và số học

21. Tính conversion success coverage trên toàn raw events.
22. Tính conversion error rate **không bao gồm** missing required amount.
23. Tính required amount missing rate trên toàn raw.
24. Tính business evaluation coverage.
25. Tính business PASS among evaluated.
26. Tính business FAIL among evaluated.
27. Tính known PASS share across all raw events.
28. Tính known FAIL share across all raw events.
29. Tính số event chưa đánh giá business và tỷ lệ tương ứng.
30. Nếu cả bốn events chưa được chấm sau correction có thể PASS hoặc FAIL, khoảng logic của final PASS share là bao nhiêu?
31. Tính tổng `amount_vnd` của **những event đã PASS tất cả local rules**, không tính event FAIL.
32. Nếu `S07` có thêm currency `USD`, nên ghi mấy findings, và amount rules có được đánh giá không?
33. Nếu `S11` nhận thêm customerId blank, số business FAIL records có tăng không? Số findings có thể tăng không?
34. Nếu source gửi S02 giống hệt hai lần, thay đổi nào có thể xảy ra ở raw delivery count và logical event count?
35. Giả sử đổi contract amount tối đa xuống 500.000 VND, những PASS nào phải chấm lại và kết luận nào có thể đổi?

### 25.4. Câu hỏi kỹ thuật Java/SQL

36. Viết Java 17 phác thảo phân biệt missing amount, lexical invalid và overflow.
37. Giải thích vì sao `new BigDecimal("1000.90").longValue()` nguy hiểm và API nào an toàn hơn.
38. `Boolean.parseBoolean("tru")` trả gì? Điều đó có chứng minh token đúng schema boolean không?
39. Tại sao không dùng `Double.parseDouble` cho tiền thanh toán nếu cần chính xác tuyệt đối?
40. Viết Java phác thảo kiểm event nằm trong ngày theo `ZoneId` và khoảng `[start,end)`.
41. Viết PostgreSQL query đếm raw, typed, parse errors theo đúng grain.
42. Viết query đối soát events có raw nhưng **không có** typed row hoặc rejected evidence.
43. Nếu Java từ chối timestamp không offset, nhưng SQL cast TIMESTAMPTZ chấp nhận nhờ session timezone, loại sai lệch nào cần sửa?
44. Thiết kế rule outcome khi amount parse thất bại nhưng customer ID có thể kiểm completeness.
45. Nêu tối thiểu 14 metadata fields cần trong error ledger để re-evaluate.

### 25.5. Câu hỏi vận hành và kiểm thử

46. Nếu producer sửa S07 từ `3.5` sang `3`, còn những checks nào bắt buộc chạy trước khi chấp nhận?
47. Nếu sau release conversion error count giảm một nửa nhưng reference UNKNOWN tăng, có thể tuyên bố quality tăng không?
48. Phân biệt retry cùng raw event với producer correction có version mới.
49. Đề xuất tối thiểu tám golden tests cho lỗi conversion và business.
50. Viết thông điệp dashboard trung thực cho bộ 16 events, có cả coverage, terminal outcomes và giới hạn kết luận.


## 26. Đáp án bài tập: phân loại và chỉ số

### 26.1. Population, conversion và business rules

**Câu 1.** Có **16 raw logical events**. Hợp đồng mô hình có sáu trường `eventId,customerId,amountText,currency,eventAtText,status`. Các trường có thể có quy tắc completeness và type khác nhau; số sáu không nghĩa là cả sáu đều được convert sang số/ngày.

**Câu 2.** Raw logical event grain là `(source,tenant,event_id,source_version)` trong input snapshot, dù bảng fixture lược bỏ tenant/version. Conversion attempt grain là `(event_key,parse_policy_version,attempt_id)`. Terminal local evaluation grain là `(run,event_key,parse_policy,business_rule_policy,evaluation_generation)`.

**Câu 3.** Chuyển đổi đủ amount và timestamp thành công ở **12 records**: S01–S06 và S11–S16.

**Câu 4.** **Ba conversion errors**: S07 decimal text vi phạm integer lexical policy, S08 thiếu offset, S09 vượt signed long.

**Câu 5.** **Một missing required amount**: S10 amountText là null; đây là presence/completeness error, không tăng số `NumberFormatException` hay mặc định amount=0.

**Câu 6.** S07 `3.5` có thể parse bằng BigDecimal nhưng **không đúng integer-only input contract**. Nếu dùng lexical regex của bài, nó là `INVALID_INTEGER_TEXT`. Đây là conversion/representation contract failure, chưa có typed long để chấm amount rule.

**Câu 7.** S08 thiếu offset, mã `MISSING_OFFSET`. Không tự gán `Asia/Ho_Chi_Minh` vì contract yêu cầu timestamp có UTC offset; không dùng `LocalDateTime` để thay thế `OffsetDateTime`.

**Câu 8.** S09 là **OUT_OF_RANGE_LONG**. Với hợp đồng dùng long, business amount chưa được chấm. Muốn thêm một independent rule kiểm trị số bằng BigDecimal, phải version hóa phương pháp và nguồn dữ liệu; không tự nhân cùng input thành hai business failures đã xác nhận.

**Câu 9.** S10 amount NULL nên **chưa có giá trị**; S11 có chuỗi `"0"` chuyển được thành long 0 rồi **AMOUNT_NOT_POSITIVE**. Không coi cả hai là cùng lỗi nghiệp vụ.

**Câu 10.** S11 parse long 0 thành công, nhưng amount của PAID event phải lớn hơn 0, nên **BUSINESS_FAIL**.

**Câu 11.** S12 parse long −1 thành công, nhưng amount không dương, nên **BUSINESS_FAIL**. Giá trị âm có thể hợp lệ trong một refund feed khác nhưng không ở đây.

**Câu 12.** S13 currency `USD` là `String` hợp lệ, sai ở **business allowlist VND-only**, không phải conversion của amount/time.

**Câu 13.** S14 amount 700 parse thành công; customerId toàn khoảng trắng vi phạm **CUSTOMER_ID_REQUIRED**, một completeness/business-contract finding.

**Câu 14.** S15 time parse thành công; `2026-12-10T00:00:00+07:00` là **đúng điểm cuối exclusive** của ngày 09/12, nên **OUTSIDE_BUSINESS_DAY**.

**Câu 15.** `REFUNDED` có thể là known enum trong vocabulary PaymentStatus, nhưng **PAID-only** contract yêu cầu trạng thái PAID, nên **STATUS_NOT_PAID**.

**Câu 16.** `2026-12-09T03:00:00Z` tương đương **10:00 ngày 09/12 tại Asia/Ho_Chi_Minh**, nên S03 PASS theo window và các local rules còn lại.

**Câu 17.** S04 amount đúng **1.000.000 VND**, upper bound **bao gồm**, nên PASS.

**Câu 18.** S06 ở `2026-12-09T00:00:00+07:00` là **đầu kỳ bao gồm**; S05 `23:59:59+07:00` vẫn trước end-exclusive, cả hai PASS.

**Câu 19.** **PASS=6, BUSINESS_FAIL=6, CONVERSION_ERROR=3, MISSING_REQUIRED_FIELD=1**.

**Câu 20.** Bảo toàn theo record grain:

\[
16=6+6+3+1.
\]

Không đếm S10 vừa missing amount vừa `AMOUNT_NOT_POSITIVE` vì chưa có typed amount.

### 26.2. Tử số, mẫu số và mức chắc chắn

**Câu 21.** Conversion success coverage:

\[
\frac{12}{16}=\boxed{75\%}.
\]

**Câu 22.** Conversion error rate (chỉ conversion errors, không tính missing required):

\[
\frac3{16}=\boxed{18{,}75\%}.
\]

**Câu 23.** Required amount missing rate:

\[
\frac1{16}=\boxed{6{,}25\%}.
\]

**Câu 24.** Business evaluation coverage:

\[
\frac{12}{16}=\boxed{75\%}.
\]

**Câu 25.** Business PASS given evaluated:

\[
\frac6{12}=\boxed{50\%}.
\]

**Câu 26.** Business FAIL given evaluated:

\[
\frac6{12}=\boxed{50\%}.
\]

**Câu 27.** Known business PASS across raw:

\[
\frac6{16}=\boxed{37{,}5\%}.
\]

**Câu 28.** Known business FAIL across raw:

\[
\frac6{16}=\boxed{37{,}5\%}.
\]

**Câu 29.** **4 records chưa chấm business** do 3 conversion errors + 1 required-field missing:

\[
\frac4{16}=\boxed{25\%}.
\]

**Câu 30.** Biên logic khi bốn records chưa chấm về sau được bổ sung đủ để đánh giá, với 16 logical events không đổi:

\[
\boxed{\frac6{16}=37{,}5\%}
\ \leq \mathrm{FinalPassShare}\leq\
\boxed{\frac{10}{16}=62{,}5\%}.
\]

Không phải thống kê xác suất; không suy S10 chắc chắn có thể được sửa và PASS.

**Câu 31.** Tổng amount của sáu local PASS:

\[
100000+1+500000+1000000+7000+40000
=\boxed{1.647.001\ \mathrm{VND}}.
\]

Đây là tổng của những records đã qua local rules, **không phải số tiền đã quyết toán được ledger xác nhận**.

**Câu 32.** Nếu S07 vừa có amount `3.5` vừa currency USD, có thể ghi **một conversion finding** cho amount và **một independent business finding** cho currency. Các rules `AMOUNT_NOT_POSITIVE`/`AMOUNT_ABOVE_LIMIT` chưa chạy. Terminal record có thể REJECTED vì conversion, không làm mất independent currency evidence.

**Câu 33.** S11 vẫn chỉ là **một BUSINESS_FAIL record** dù bổ sung customerId blank; **số findings tăng** từ một lên hai (amount not positive và customer required).

**Câu 34.** Nếu S02 đến hai lần cùng payload, raw delivery attempts từ 16 lên 17; **logical event count có thể vẫn là 16** nếu at-least-once retry được xử lý idempotent. Nếu hai payload khác nhau cùng key, đó là conflicting duplicate cần điều tra, không âm thầm dedupe.

**Câu 35.** Đổi upper bound sang 500.000 thì phải **re-evaluate tất cả applicable typed events** theo rule version mới; trong sáu PASS cũ, **S04=1.000.000** chuyển thành FAIL, còn S03=500.000 vẫn PASS. Các records R/P khác không được suy outcome mới chỉ bằng một con số tổng. Khi đó fixture theo rule amount mới sẽ có **5 PASS, 7 BUSINESS_FAIL, 3 CONVERSION_ERROR và 1 MISSING_REQUIRED_FIELD** nếu các quy tắc còn lại giữ nguyên.


## 27. Đáp án bài tập: Java, SQL và vận hành

### 27.1. Tách lỗi chuyển đổi chính xác

**Câu 36.** Phác thảo Java 17:

~~~java
String raw = amountText;
if (raw == null || raw.isBlank()) {
    // MISSING_REQUIRED_FIELD
} else {
    String token = raw.trim();

    if (!token.matches("-?[0-9]+")) {
        // INVALID_INTEGER_TEXT
    } else {
        try {
            long amountVnd = Long.parseLong(token);
            // Converted, now evaluate 1..1_000_000.
        } catch (NumberFormatException ex) {
            // OUT_OF_RANGE_LONG; keep field-level evidence.
        }
    }
}
~~~

Đó chỉ là đoạn giải thích. Đoạn mã đầy đủ mục 8 dùng `sealed Conversion` thay vì comment và giữ raw provenance. Với S10, check `null/blank` xảy ra trước parse; S07 sai lexical; S09 đúng lexical nhưng overflow.

**Câu 37.** `new BigDecimal("1000.90").longValue()` trả 1000 và làm mất 0.90. Dùng `longValueExact()`, hoặc `setScale(0,RoundingMode.UNNECESSARY).longValueExact()` nếu hợp đồng cho phép nhận decimal nhưng **không cho làm tròn**. Nếu contract chỉ chấp nhận integer text, phải reject `1000.90` ở lexical layer trước.

**Câu 38.** `Boolean.parseBoolean("tru")` trả `false`, **không có nghĩa chuỗi đó là một literal boolean hợp lệ**. Dùng strict vocabulary check `"true"/"false"` rồi mới convert.

**Câu 39.** `double` sử dụng biểu diễn nhị phân gần đúng, có thể không biểu diễn chính xác số thập phân tiền, làm sai so sánh/tổng và cho phép NaN/Infinity. Chọn `BigDecimal` từ chuỗi hoặc integer minor units theo currency contract, với rounding/scale rõ.

**Câu 40.** Phác thảo Java thời gian:

~~~java
Instant instant = OffsetDateTime.parse(
    rawTime,
    DateTimeFormatter.ISO_OFFSET_DATE_TIME
).toInstant();

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate date = LocalDate.of(2026,12,9);

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1)
    .atStartOfDay(zone).toInstant();

boolean inDay =
    !instant.isBefore(start) && instant.isBefore(end);
~~~

Cần chạy sau khi kiểm raw có offset và thời gian parse hợp lệ. S15 bằng `end` nên `inDay=false`, S03 UTC 03:00 là 10:00+07 nên true.

### 27.2. Đối soát SQL không bỏ bản ghi chưa đánh giá

**Câu 41.** Giả sử bảng `exercise_raw` có một row mỗi expected raw logical event, `exercise_typed` có typed successes và `exercise_reject` có thể có nhiều findings một event:

~~~sql
SELECT
  (SELECT COUNT(*) FROM exercise_raw)
    AS raw_n,
  (SELECT COUNT(*) FROM exercise_typed)
    AS converted_n,
  (SELECT COUNT(DISTINCT event_id)
   FROM exercise_reject
   WHERE phase='CONVERSION')
    AS conversion_error_events,
  (SELECT COUNT(DISTINCT event_id)
   FROM exercise_reject
   WHERE phase='PRESENCE')
    AS missing_required_events;
~~~

Fixture dự kiến **16, 12, 3, 1**. Cần bảo đảm source manifest có đủ 16 events; raw table riêng không tự chứng minh nguồn không thiếu rows.

**Câu 42.** Tìm events có raw nhưng không có typed hoặc rejected evidence:

~~~sql
SELECT r.event_id
FROM exercise_raw AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM exercise_typed AS t
    WHERE t.event_id=r.event_id
)
AND NOT EXISTS (
    SELECT 1
    FROM exercise_reject AS e
    WHERE e.event_id=r.event_id
);
~~~

Fixture trả **0 rows** nếu ledger đầy đủ. Production phải ghép cả source/version/policy/evaluation generation, không chỉ event ID.

**Câu 43.** Đó là **parser contract divergence**: SQL áp timezone ngầm cho input thiếu offset, Java yêu cầu explicit offset. Chọn một **authoritative parsing policy**, kiểm shared golden cases và tránh cast raw độc lập ở downstream cho tới khi semantics được thống nhất. Không lấy việc SQL parse được làm bằng chứng R11/S08 đúng định dạng.

**Câu 44.** Với amount lexical/overflow failure, các rules `AMOUNT_POSITIVE` và `AMOUNT_MAXIMUM` phải `NOT_EVALUATED_DEPENDENCY`. Customer ID completeness có thể độc lập PASS/FAIL, và currency/status vocabulary vẫn có thể đánh giá nếu input hợp lệ. Lưu từng `rule_state + reason_code`, không chỉ overall reject.

**Câu 45.** Ít nhất: `run_id, tenant_id, source_event_id, source_version, raw_snapshot_id, raw_payload_hash/ref, schema_version, parse_policy_version, business_rule_version, evaluation_generation, attempt_id, field_name, phase, rule_id, outcome, reason_code, received_at, evaluated_at, typed_value_provenance, source_owner, remediation_owner, reference_snapshot_id, correction_event_id, superseded_evaluation_id`. Chỉ log safe evidence, không mặc định lưu PII toàn bộ.

### 27.3. Sửa, re-evaluate và giám sát

**Câu 46.** Sau correction `S07.amountText="3"`, phải xác minh source authority/version, parse lại integer và timestamp, kiểm amount dương/upper bound, currency VND, Customer ID, status PAID, business-day window, sau đó kiểm MDM/uniqueness/settlement nếu contract yêu cầu. Ghi new evaluation generation, giữ lịch sử S07 đã parse error và xác nhận downstream ACK.

**Câu 47.** **Không thể kết luận.** Conversion errors giảm nhưng reference UNKNOWN tăng nghĩa là một phần quan trọng của chất lượng **không còn được xác minh**. Cần so population, coverage và per-event outcomes trên cùng snapshots, kiểm parser có nới chuẩn, MDM availability, downstream consequences rồi mới nói chất lượng tốt hơn.

**Câu 48.** Retry cùng raw event là **thử giao hoặc kiểm lại cùng source version/payload**; phải idempotent, không nhân terminal evaluations. Producer correction là **đầu vào phiên bản mới có chứng cứ thay đổi**, được đánh giá lại với link trước/sau; không xóa old finding và không coi version mới là duplicate cùng payload.

**Câu 49.** Golden tests tối thiểu:

1. Amount `"100"` parse thành công và PASS nếu rule range phù hợp.
2. Amount `"0"` parse thành công nhưng business FAIL.
3. Amount `"-1"` parse thành công nhưng business FAIL.
4. Amount `"3.5"` lexical reject ở integer-only contract.
5. Amount vượt Long.MAX_VALUE báo OUT_OF_RANGE_LONG, không cắt/round.
6. Amount NULL báo MISSING_REQUIRED_FIELD, không NumberFormatException.
7. Timestamp 30/2 có offset bị reject.
8. Timestamp thiếu offset bị reject, không tự gán zone.
9. Timestamp hai offset khác nhau nhưng cùng Instant có cùng business-day outcome.
10. Start-of-day inclusive, end-of-day exclusive.
11. Currency USD có kiểu String hợp lệ nhưng domain FAIL.
12. Status REFUNDED thuộc enum có thể parse nhưng PAID-only FAIL.
13. Customer ID blank là completeness failure; Unicode whitespace policy nhất quán.
14. Event vừa amount invalid vừa currency USD giữ independent currency finding và amount rules NOT_EVALUATED.
15. Duplicate raw delivery không làm tăng logical event/pass count.
16. SQL–Java parity kiểm từng event/reason code và không bỏ rejected rows khỏi denominator.

**Câu 50.** Một thông điệp dashboard trung thực:

> Kỳ `2026-12-09`, nguồn `PAID_EVENTS`, policy phiên bản học thuật: **16 sự kiện raw**. Có **12 chuyển đổi thành công (75% coverage)**, **3 lỗi chuyển đổi (18,75%)** và **1 sự kiện thiếu amount bắt buộc (6,25%)**. Trong **12 sự kiện được chấm nghiệp vụ**, **6 PASS (50%)** và **6 BUSINESS_FAIL (50%)**. Tỷ lệ **PASS đã chứng minh trên toàn bộ 16 sự kiện** là **6/16=37,5%**. Bốn sự kiện chưa được đánh giá nghiệp vụ, vì vậy **không thể kết luận toàn kỳ đạt 50% chất lượng nghiệp vụ**, và không được phát hành `CERTIFIED_ALL_PASS`. Cần correction/re-evaluation, giữ raw và lịch sử kết quả.

Thông điệp cần thêm owner, reference-health state và mức độ ảnh hưởng tới business action khi dùng trong thực tế. Một tỷ lệ đẹp không thay thế đầy đủ evidence.

### 27.4. Thay đổi hợp đồng sẽ thay đổi kết quả, không được sửa lịch sử im lặng

- **Cho phép amount decimal:** S07 có thể parse bằng BigDecimal, nhưng phải xác định fractional-unit policy; `3.5` chưa chắc là giá trị VND integer có thể chấp nhận.
- **Cho phép timezone mặc định:** S08 có thể được chuyển thành timestamp nếu được phê duyệt, nhưng không thể gắn nhãn conversion pass hồi tố mà không có policy version.
- **Tăng amount upper bound:** có thể thay đổi outcome của S04/S18, nhưng không sửa được currency/time/status failures.
- **Feed chấp nhận REFUNDED:** S16 có thể hợp lệ nếu có rules riêng cho refund amount và lifecycle, không nên chỉ xóa `STATUS_NOT_PAID` rồi công bố toàn bộ refund đúng.
- **Sửa S10 từ NULL thành 0:** presence issue hết nhưng **AMOUNT_NOT_POSITIVE** mới phát hiện; đây là ví dụ điển hình cho việc “parse thành công” không đồng nghĩa “business PASS”.
- **Thêm reference requirement:** cả sáu local PASS còn cần kiểm MDM; nếu master chưa chốt, kết quả tổng thể có thể trở thành **UNKNOWN_REFERENCE**, không được tự giữ nhãn GLOBAL_PASS.

Khi đổi quy tắc phải ghi **change ID, policy version, effective time, affected cohort, old/new findings và approval**, đồng thời bảo toàn mẫu số và nguyên nhân khi so chỉ số giữa hai giai đoạn.


## 28. Checklist triển khai: phân biệt type conversion và business data quality

### 28.1. Hợp đồng nguồn và mô hình đầu vào

- [ ] Xác định nguồn/tenant, entity grain, source event key/version và source snapshot.
- [ ] Có schema contract cho JSON field **absent/null/string/object/number**, không ép mọi thứ bằng `String.valueOf`.
- [ ] Định nghĩa required fields và policy blank/whitespace/Unicode một cách rõ ràng.
- [ ] Giữ raw immutable payload hoặc controlled reference/hash để truy vết.
- [ ] Không làm mất leading zeros của identity keys do parse nhầm sang số.
- [ ] Có format contract cho số tiền: integer hay decimal, scale, currency, separator, dấu âm, exponent và locale.
- [ ] Có format contract cho thời gian: có UTC offset không, calendar strictness, allowed zone/precision, business date.
- [ ] Chọn signed `long` hay `BigDecimal` dựa trên range/scale thực tế, không đoán.
- [ ] Có phân biệt validation tại source, adapter, consumer và authority.
- [ ] Có rule/catalog version và effective-time cho các ngưỡng/mapping.
- [ ] Source manifest, partition completeness và rule applicability được xác nhận.
- [ ] Nếu nguồn cho phép correction, có policy before/after và supersession ID.

### 28.2. Conversion layer của Java 17

- [ ] Required presence được kiểm **trước** `Long.parseLong`/`OffsetDateTime.parse`.
- [ ] Không gọi chuỗi NULL/blank là NumberFormatException chỉ vì converter chưa có guard.
- [ ] Có strict lexical pattern tương ứng domain; không chấp nhận dấu phân cách tùy tiện.
- [ ] Phân biệt lexical invalid với `long` overflow.
- [ ] Không dùng `longValue()` để cắt fractional amount khi không được phép.
- [ ] Dùng `BigDecimal` từ chuỗi, có scale/rounding policy, khi xử lý decimal money.
- [ ] Không dùng `double`/float cho giá trị tiền cần exactness.
- [ ] Dùng `OffsetDateTime/Instant` cho input có offset; không gán timezone thiếu evidence.
- [ ] Dùng `ZoneId/LocalDate` để xác định business window.
- [ ] Đã kiểm leap day, timezone offset, ranh giới `[start,end)` và input thiếu offset.
- [ ] Bắt `NumberFormatException`/`DateTimeParseException` ở ranh giới field converter, không catch-all.
- [ ] Không biến `OutOfMemoryError`, timeout, cancel hoặc bug code thành data FAIL.
- [ ] `TypedEvent` chỉ được tạo khi required typed fields thành công, có immutable raw reference.
- [ ] Lưu mã lỗi/field/layer và typed values, không chỉ một boolean `valid`.
- [ ] Multiple field errors có thể được ghi riêng, không chặn việc phát hiện lỗi độc lập.
- [ ] Không dùng default `0`, `Instant.now()` hoặc `CUNKNOWN` để che input sai thiếu approval.

### 28.3. Business rules sau conversion

- [ ] Business rules chạy theo dependency DAG; field không parse → dependent rules NOT_EVALUATED.
- [ ] Amount positivity, upper bound, currency and status policies được khai báo có version.
- [ ] Customer ID nonblank được chấm completeness riêng, không gộp với amount type.
- [ ] Unknown enum/boolean text không bị tự map thành một valid value.
- [ ] Timestamp parse được nhưng ngoài kỳ tạo business finding, không DateTimeParseException.
- [ ] Business failure giữ mã loại/field/evidence, không dùng parser exception để biểu diễn.
- [ ] Có thể có nhiều rule findings trên một event; affected-event count không bị nhân.
- [ ] Cross-record uniqueness, state transitions và referential checks chạy đúng logical grain.
- [ ] MDM/reference lookup cần authority, tenant, as-of, snapshot readiness và uniqueness.
- [ ] Nếu master thiếu hoặc validator timeout, dùng UNKNOWN/NOT_EVALUATED, không suy customer missing.
- [ ] Local PASS không tự thay thế accuracy verification từ invoice/settlement ledger.
- [ ] Business gate HOLD/QUARANTINE/PROVISIONAL có policy/owner tương ứng severity.

### 28.4. PostgreSQL, metric và parity

- [ ] Raw, typed, parse rejection và business results được lưu **tách nhưng có liên kết khóa**.
- [ ] Không chạy cast hàng loạt trên raw text chưa được kiểm và đánh mất cả batch khi gặp một lỗi.
- [ ] Java và SQL có cùng input format, null/whitespace/timezone contract; mọi divergence được test.
- [ ] Có golden fixtures cho `R01–R18` và từng outcome/reason code.
- [ ] SQL/JDBC typed amounts không bị mất scale hoặc overflow khi write.
- [ ] SQL TIMESTAMPTZ không âm thầm nhận missing-offset input trái Java contract.
- [ ] Tính denominator từ source manifest/eligible records, không chỉ successful sink.
- [ ] Đếm conversion-error events bằng distinct logical keys, không bằng số field findings.
- [ ] Business evaluation coverage được hiển thị cạnh business pass/fail ratios.
- [ ] Bỏ `NOT_EVALUATED` khỏi conditional denominator **nhưng vẫn công bố coverage gap**.
- [ ] Có kiểm raw → typed hoặc rejected, không có unaccounted events.
- [ ] Không có typed và rejected terminal state mâu thuẫn cùng generation.
- [ ] Có reprocessing ledger giữ prior generations, retry attempts không nhân logical events.
- [ ] Parser/rule version và source snapshot được pin khi so các KPI qua thời gian.
- [ ] Không tuyên bố `7/14` là tỷ lệ business PASS của toàn bộ 18 raw events.
- [ ] Đã so **per-event/parity**, không chỉ cùng tỷ lệ tổng.
- [ ] N/A được dùng khi denominator=0; không mặc định 100% để dashboard đẹp.

### 28.5. Vận hành, bảo mật và thử nghiệm

- [ ] Quarantine/DLQ có durable evidence và replay/correction workflow.
- [ ] Retry có backoff/idempotency, không lặp lại cùng malformed payload vô hạn.
- [ ] Producer sửa raw bằng approved correction/version, không mutate lịch sử.
- [ ] Có owner cho source field, parser, business rule, MDM/reference và consumer business action.
- [ ] Có alert khi conversion errors tăng, business evaluation coverage giảm hoặc master UNKNOWN.
- [ ] Dashboard phân biệt conversion failure, business violation và checker execution failure.
- [ ] Có golden tests cho null/blank, invalid text, overflow, fraction, amount 0/âm/max, USD, status, date/time, DST/offset và duplicated events.
- [ ] Có boundary checks đúng start-inclusive/end-exclusive và currency decimal rounding.
- [ ] Có canary/side-by-side khi thay parser, schema hoặc business policy.
- [ ] Không log PII, raw secrets hoặc stack traces vào nơi công khai.
- [ ] Tất cả corrections/re-evaluations có audit, approval và impact tracking.
- [ ] Đã kiểm downstream side effects để tránh double charge sau replay.
- [ ] Có incident closure evidence, không đóng chỉ vì parse thành công.
- [ ] Không trộn Content QA chuyên môn với bước viết knowledge; việc chạy Java/SQL và kiểm tích hợp cần theo quy trình thử nghiệm sau bước này.

### 28.6. Năm câu hỏi tối thiểu trước khi chấp nhận một event

1. **Có thật sự nhận được một trường raw theo schema contract không?** Hay field absent/null/blank/type mismatch?
2. **Đã chuyển sang kiểu đích chính xác, không cắt, không tràn và không đoán timezone chưa?**
3. **Sau khi chuyển được, giá trị có thỏa business predicates đúng policy/version không?**
4. **Các checks cần authority hoặc toàn tập có đầy đủ evidence để kết luận không?**
5. **Nếu chưa đủ bằng chứng, outcome có giữ NOT_EVALUATED/UNKNOWN và coverage thay vì tự PASS/FAIL không?**

Một hệ thống trả lời đủ năm câu hỏi sẽ hạn chế được cả lỗi ingest, false data quality findings và các kết quả báo cáo thiếu độ phủ.

## 29. Tổng kết: chuyển được kiểu chỉ là bước đầu của kiểm tra dữ liệu

1. **Lỗi chuyển đổi kiểu** xảy ra khi không thể diễn giải raw field thành kiểu đích theo contract: `"12x00"`, overflow `long`, ngày 30/2 hoặc timestamp thiếu offset.
2. **Lỗi chất lượng nghiệp vụ** xảy ra khi một giá trị đã diễn giải được nhưng trái chính sách: số tiền 0/âm/vượt cap, USD trong VND-only feed, customer ID rỗng, status không PAID hoặc event time ngoài kỳ.
3. **Missing field** là lớp riêng: JSON property absent, JSON null và chuỗi rỗng không đồng nghĩa cùng một conversion exception.
4. **Không dùng NumberFormatException để báo amount business FAIL** và không dùng một exception catch-all để biến lỗi hạ tầng/bug thành dữ liệu xấu.
5. **Java 17** cần typed immutable records và kết quả conversion có cấu trúc: `Parsed`/`Rejected`, reason codes, field/layer và provenance.
6. **BigDecimal/long** phải được chọn theo unit/scale/range; `double` và chuyển đổi không exact có thể làm mất sự thật số tiền.
7. **OffsetDateTime→Instant** xác định thời điểm tuyệt đối; dùng `LocalDate/ZoneId` để kiểm ngày theo hợp đồng, không so raw prefix/offset literal.
8. Một enum token có thể parse được nhưng sai state business; `Boolean.parseBoolean("tru")` là ví dụ điển hình về converter dễ che invalid literal.
9. **Dependency-aware validation** giữ FAIL của quy tắc đã được đánh giá và NOT_EVALUATED cho những quy tắc thiếu typed inputs; không nhân conversion error thành nhiều business failures.
10. Fixture chính có **18 raw events**, **14 converted**, **4 conversion errors**, **7 business PASS** và **7 business FAIL**.
11. **Business evaluation coverage = 14/18 = 77,78%**, trong khi **PASS among evaluated = 7/14 = 50%** và **known PASS across raw = 7/18 = 38,89%**. Các mẫu số không thể hoán đổi.
12. **Bốn records conversion error chưa được xác minh business**, nên nếu được bổ sung đủ thông tin, tỷ lệ PASS thực cuối kỳ chỉ có **biên logic 38,89%–61,11%** trên fixture cố định, không phải một dự báo.
13. PostgreSQL nên lưu **raw, typed, rejection và business evaluation** riêng, đối chiếu key sets và so per-event evidence với Java; không tự cast raw bừa hoặc để session timezone sửa semantics.
14. **Local field/business PASS** chưa chứng minh referential integrity với Customer MDM, accuracy với settlement ledger, uniqueness hay consistency theo chuỗi.
15. **Raw delivery attempts, logical events, findings và evaluation generations** là các grain khác nhau. Phải tránh đếm trùng khi retry hoặc correction.
16. Quarantine, replay và sửa lỗi phải có source ownership, idempotency, before/after và version; không thay raw payload âm thầm để ép parser chạy.
17. Quality dashboard cần hiện **conversion coverage, business evaluation coverage, PASS/FAIL có điều kiện, UNKNOWN/NOT_EVALUATED và lý do**. Một tỷ lệ đẹp mà thiếu denominator là không đáng tin.
18. Trong **DATA_QUALITY**, parser là một **công cụ biến biểu diễn thành giá trị typed**; người chịu trách nhiệm nghiệp vụ mới xác định **giá trị ấy có đúng nghĩa, đúng đối tượng, đúng nguồn, đúng trạng thái và đúng thời điểm hay không**.

**Câu hỏi kiểm soát cuối bài:** *“Khi một chuỗi nguồn không dùng được, hệ thống có biết đó là field bị thiếu, text không chuyển được, typed value sai quy tắc kinh doanh, nguồn tham chiếu chưa đủ, hay validator chưa hoàn tất — và có giữ đúng bằng chứng cho mỗi tình huống không?”* Phân biệt được những trường hợp ấy là điều kiện để triển khai **Java kiểm tra chất lượng dữ liệu** một cách chính xác, có thể kiểm toán và vận hành an toàn.
