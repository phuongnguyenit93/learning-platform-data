# Thay đổi đơn vị, định dạng và ý nghĩa dữ liệu khi schema vẫn giữ nguyên

Một thay đổi API có thể phá vỡ tích hợp dù JSON vẫn hợp lệ, tên field không đổi và kiểu dữ liệu không đổi. Ví dụ, `price.amount` vẫn là JSON number nhưng provider đổi đơn vị từ **đồng** sang **xu**, hoặc `occurredAt` vẫn là integer nhưng chuyển từ **giây Unix** sang **mili giây Unix**. Pact matcher kiểu dữ liệu có thể vẫn PASS; Jackson vẫn deserialize thành `BigDecimal` hoặc `long` bình thường; nhưng consumer tính sai giá hoặc diễn giải sai thời điểm.

Đây là nhóm thay đổi **ngữ nghĩa dữ liệu** (*semantic data changes*). Chúng nguy hiểm vì cấu trúc (schema shape) còn nguyên nhưng ý nghĩa mà consumer gán cho giá trị đã thay đổi. Contract testing không thể chỉ kiểm tra “field có tồn tại và đúng kiểu”; hợp đồng cần biểu đạt những quy ước mà consumer phụ thuộc: đơn vị, scale, timezone, định dạng, miền giá trị, dấu, độ chính xác, quy tắc làm tròn, mã enum và ý nghĩa nghiệp vụ.

Bài thuộc chương **Tiến hóa hợp đồng** của module thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Ta sẽ phân tích những dạng thay đổi ngữ nghĩa thường gặp, cách phát hiện bằng contract examples/matchers và semantic assertions, cách tổ chức Java DTO/value objects, cách quản lý migration và versioning, cũng như những giới hạn của schema validation và provider verification.

## 1. Vì sao schema không đổi mà consumer vẫn hỏng?

Giả sử consumer nhận:

```json
{
  "amount": 12500,
  "currency": "VND"
}
```

Cả hai phiên bản API đều có:

- `amount`: JSON number.
- `currency`: string.
- Cùng tên object và cấu trúc JSON.
- Cùng status HTTP và content type.

Nhưng ý nghĩa có thể khác:

| Phiên bản | `amount` có nghĩa là | Giá trị mẫu | Số tiền thực |
|---|---|---:|---:|
| API V1 | Số đồng (VND) | 12500 | 12.500 VND |
| API V2 | Số xu/đơn vị nhỏ (minor unit) | 12500 | 125 VND nếu 100 đơn vị nhỏ = 1 VND |

Consumer V1 vẫn parse được số 12500. Không có lỗi JSON, không có lỗi type mismatch, nhưng hiển thị hoặc tính toán có thể sai 100 lần.

Một ví dụ khác:

```json
{
  "occurredAt": 1790849730
}
```

Nếu V1 định nghĩa epoch seconds còn V2 đổi sang epoch milliseconds, cùng kiểu integer nhưng giá trị thời gian được diễn giải khác nhau. Consumer có thể hiển thị thời gian ở tương lai rất xa hoặc từ chối vì vượt miền hợp lệ.

**Schema trả lời “dữ liệu có hình dạng gì?”; contract cần trả lời thêm “dữ liệu có nghĩa gì và consumer được phép diễn giải ra sao?”.**

## 2. Những chiều ngữ nghĩa cần được xem là một phần của contract

| Chiều dữ liệu | Ví dụ thay đổi mà schema có thể không đổi | Rủi ro |
|---|---|---|
| Đơn vị đo | VND → minor unit; mét → centimet | Sai scale, sai kết quả tính |
| Đơn vị thời gian | seconds → milliseconds | Sai thời điểm, timeout |
| Timezone | local time → UTC; bỏ offset | Lệch giờ, sai thứ tự |
| Định dạng | ISO date → chuỗi ngày địa phương | Parse sai hoặc hiểu nhầm |
| Ý nghĩa enum | `ACTIVE` đổi từ “đang bán” sang “đã được duyệt” | Sai nhánh nghiệp vụ |
| Dấu và chiều | debit dương → debit âm | Đảo chiều cộng/trừ |
| Phần trăm/tỷ lệ | 0.15 là 15% → 0.15% | Sai giá/thuế/commission |
| Độ chính xác | số tiền làm tròn 2 chữ số → 4 chữ số | Sai tổng và reconciliation |
| Múi giờ lịch | ngày nghiệp vụ theo UTC → timezone cửa hàng | Sai ngày chốt sổ |
| Giá trị sentinel | `0` là miễn phí → `0` là chưa xác định | Sai fallback |
| Thứ tự collection | ưu tiên theo giá → theo thời gian | UI hoặc quyết định sai |
| Mã định danh | chuỗi SKU phân biệt hoa thường → không phân biệt | Trùng hoặc không tìm thấy entity |
| Phạm vi giá trị | số nguyên luôn dương → cho phép số âm | Sai validation và logic |
| Quy ước null | null nghĩa “chưa biết” → “không áp dụng” | Consumer xử lý fallback sai |

Những chiều này có thể xuất hiện trong HTTP response, request, message payload, metadata hoặc header. Nếu consumer phụ thuộc vào chúng, cần mô tả chúng trong contract và kiểm tra ở provider verification.

## 3. Đơn vị đo: số đúng kiểu vẫn có thể sai đơn vị

### 3.1. Tiền tệ và minor units

Các API tài chính thường biểu diễn tiền theo một trong hai cách:

**Decimal theo đơn vị tiền tệ:**

```json
{
  "amount": 12500.50,
  "currency": "VND"
}
```

**Integer theo minor units:**

```json
{
  "amountMinor": 1250050,
  "currency": "VND"
}
```

Hai mô hình có thể được chuyển đổi đúng nếu quy ước scale rõ ràng. Nhưng nếu vẫn giữ tên `amount` và kiểu number rồi âm thầm thay scale, schema không phát hiện được.

Cũng không nên giả định mọi currency đều có cùng số chữ số thập phân. Một số currency không có minor unit theo cách dùng phổ biến, một số có hai hoặc ba chữ số. Quy tắc scale phải gắn với currency và nghiệp vụ, không hardcode một phép chia cho mọi trường hợp.

**Khuyến nghị:** dùng tên field thể hiện đơn vị nếu có thể, chẳng hạn `amountMinor`; nếu giữ tên tổng quát `amount`, phải ghi rõ currency và unit convention trong API contract/documentation, đồng thời có test vector với giá trị đại diện.

### 3.2. Độ dài và khoảng cách

`distance: 1500` có thể là 1.500 mét hoặc 1.500 kilomet. JSON number matcher không thể phân biệt. Đổi tên thành `distanceMeters` hoặc thêm `unit` là cách giảm mơ hồ:

```json
{
  "distance": {
    "value": 1500,
    "unit": "m"
  }
}
```

Nếu API đã phát hành và không thể đổi field, hãy quy định unit rõ ràng trong contract, thêm test cho chuyển đổi sang đơn vị consumer sử dụng và không để mỗi client tự suy đoán.

### 3.3. Nhiệt độ, tốc độ và tỷ lệ

Cùng một số `25` có thể là Celsius hoặc Fahrenheit. Cùng `90` có thể là km/h hoặc mph. Một số tỷ lệ có thể là phần trăm nguyên (15) hoặc decimal ratio (0.15). Những giá trị này đều có thể đúng kiểu number nhưng khác ý nghĩa.

Test nên dùng các giá trị phân biệt rõ, ví dụ nhiệt độ mà hai thang đo cho kết quả khác nhau đáng kể; tránh chỉ dùng điểm đặc biệt như 0 hoặc 100 mà có thể làm lộ ít lỗi hơn.

## 4. Thời gian: seconds, milliseconds, timezone và calendar date

### 4.1. Epoch seconds và epoch milliseconds

Hai JSON payload:

```json
{"occurredAt": 1790849730}
```

```json
{"occurredAt": 1790849730000}
```

Cả hai field đều là JSON integer. Nếu consumer chuyển trực tiếp thành Java time bằng API tương ứng, một trong hai sẽ tạo thời điểm sai nếu unit không khớp.

Trong Java, thể hiện đơn vị ngay tại boundary:

```java
Instant fromEpochSeconds(long value) {
    return Instant.ofEpochSecond(value);
}

Instant fromEpochMillis(long value) {
    return Instant.ofEpochMilli(value);
}
```

Không đặt một helper tên mơ hồ `toInstant(long timestamp)` nếu không có hợp đồng rõ ràng về unit. Nếu có thể, dùng type/value object riêng để không truyền nhầm milliseconds vào hàm seconds.

### 4.2. UTC instant và local date-time

`2026-12-12T09:00:00Z` là một instant UTC. `2026-12-12T09:00:00` không có offset hoặc timezone. Chúng là hai biểu diễn khác nhau, dù đều là chuỗi.

Một số Java type có semantics riêng:

| Java type | Ý nghĩa phù hợp |
|---|---|
| `Instant` | Một thời điểm trên timeline UTC |
| `OffsetDateTime` | Ngày giờ cùng offset cụ thể |
| `ZonedDateTime` | Ngày giờ gắn với zone rules |
| `LocalDateTime` | Ngày giờ địa phương, không tự xác định instant |
| `LocalDate` | Ngày lịch, không có giờ hoặc timezone |

Không parse một local datetime thành UTC bằng cách gắn `ZoneOffset.UTC` nếu API không cam kết điều đó. Với lịch cửa hàng, cutoff date hoặc ngày nghiệp vụ, timezone có thể là một phần quyết định kết quả.

### 4.3. Daylight saving time và ngày nghiệp vụ

Một timestamp có timezone offset vẫn chưa nhất thiết diễn đạt đầy đủ **timezone rules**. Ví dụ `2026-10-25T02:30:00+02:00` và `2026-10-25T02:30:00+01:00` có thể xảy ra trong một vùng có daylight saving transition. Nếu nghiệp vụ yêu cầu giờ địa phương của cửa hàng, chỉ giữ local time mà không có zone ID có thể không đủ.

Contract cần nói rõ API truyền:

- Instant UTC.
- Offset date-time.
- Local date-time và timezone/zone ID riêng.
- Hay ngày lịch theo timezone nghiệp vụ.

Consumer test cần xác minh parser và chuyển đổi, không chỉ kiểm tra regex chuỗi.

## 5. Định dạng và cách chuẩn hóa chuỗi

### 5.1. Cùng string, khác format

Ví dụ `date`:

```json
{"date": "12/11/2026"}
```

Chuỗi này có thể được hiểu là 12 tháng 11 hoặc 11 tháng 12 tùy locale. Một API đổi từ `yyyy-MM-dd` sang `dd/MM/yyyy` vẫn trả string; Pact `stringType` sẽ không phát hiện sự đổi định dạng.

Nếu contract cần ISO date, ví dụ `2026-11-12`, cần test format rõ và parser phía consumer. Không dùng chuỗi có thể mơ hồ theo locale.

### 5.2. Chuẩn hóa mã định danh

`sku` có thể thay đổi quy ước:

- V1: phân biệt hoa/thường (`abc-1` khác `ABC-1`).
- V2: normalize uppercase trước khi tra cứu.
- V3: loại bỏ khoảng trắng đầu/cuối.

Tất cả vẫn là JSON string. Nhưng consumer có thể cache key, so sánh hoặc gửi lại SKU theo semantics cũ. Contract cần quy định canonical form và test các case khác biệt chữ hoa, khoảng trắng, Unicode normalization nếu nghiệp vụ có liên quan.

### 5.3. Unicode và encoding

Một chuỗi có thể trông giống nhau nhưng có các code point khác nhau. Ví dụ ký tự có dấu có thể được biểu diễn dạng precomposed hoặc base character + combining mark. Nếu identifier hoặc matching key phụ thuộc byte/string equality, thay đổi normalization có thể phá tích hợp dù JSON hiển thị tương tự.

Không cần đưa mọi trường text vào Pact với regex Unicode phức tạp. Chỉ với field được dùng làm key/lookup/signature, hãy quy định normalization/encoding và có test vector thực tế.

## 6. Ý nghĩa enum và trạng thái nghiệp vụ

Một field `status` vẫn là string, nhưng ý nghĩa của giá trị có thể thay đổi. Ví dụ:

| Giá trị | Semantics cũ | Semantics mới |
|---|---|---|
| `ACTIVE` | Sản phẩm được phép bán | Sản phẩm đã qua kiểm duyệt, chưa chắc còn bán |
| `PENDING` | Chờ thanh toán | Chờ xác minh danh tính |
| `CANCELLED` | Đơn bị hủy bởi khách | Bao gồm cả hết hạn tự động |
| `COMPLETED` | Đã giao hàng | Đã đóng hồ sơ, chưa chắc đã giao |

Consumer có thể xử lý `ACTIVE` như điều kiện hiển thị nút mua. Nếu provider tái sử dụng enum nhưng đổi semantics, Pact equality với `ACTIVE` vẫn PASS. Đây là lý do contract cần mô tả **ngữ nghĩa giá trị**, không chỉ liệt kê chuỗi hợp lệ.

Nếu trạng thái mới thực sự khác nghĩa, hãy thêm enum value mới hoặc field mới có tên rõ; đừng tái sử dụng một value cũ cho ý nghĩa mới. Consumer phải xử lý unknown enum theo chính sách rõ ràng: fail fast, fallback an toàn hoặc bỏ qua tùy domain.

## 7. Dấu, chiều và quy ước tính toán

Trong ledger, `amount` có thể biểu diễn:

- Số dương cho cả debit và credit, còn `direction` cho biết chiều.
- Debit âm, credit dương.
- Giá trị tuyệt đối cùng loại transaction.

Đổi từ quy ước thứ nhất sang thứ hai mà không đổi schema có thể khiến consumer cộng/trừ ngược. Một matcher number không thể phát hiện.

Ví dụ contract nên phân biệt các trường:

```json
{
  "amount": 12500,
  "direction": "DEBIT",
  "currency": "VND"
}
```

Nếu quy ước mới dùng số âm cho debit, cần ghi rõ và test các cặp vector:

| Transaction | Quy ước A | Quy ước B |
|---|---:|---:|
| Debit 12.500 VND | amount=12500, direction=DEBIT | amount=-12500 |
| Credit 12.500 VND | amount=12500, direction=CREDIT | amount=12500 |

Đừng kiểm tra chỉ một giao dịch dương; test cả debit và credit để phát hiện đổi chiều. Với số dư, cần test các phép tính tổng hợp và invariant như `openingBalance + credits - debits = closingBalance` theo quy ước đã chọn.

## 8. Độ chính xác, rounding và overflow

Schema có thể giữ number/decimal, nhưng provider thay:

- Scale từ 2 chữ số sang 4 chữ số.
- Rounding half-up sang half-even.
- Tính thuế trước chiết khấu thành sau chiết khấu.
- Chuyển Java `BigDecimal` sang `double`.
- Cho phép giá trị lớn hơn miền số nguyên mà consumer đang dùng.

Consumer vẫn deserialize thành số, nhưng kết quả nghiệp vụ có thể thay đổi.

### 8.1. BigDecimal và floating point

Đối với tiền tệ, Java thường nên dùng `BigDecimal` thay vì `double` để tránh sai số biểu diễn nhị phân. Cần thống nhất:

- Precision tối đa.
- Scale.
- Rounding mode.
- Thời điểm rounding (mỗi dòng hàng, tổng hóa đơn hay cuối cùng).
- Currency-specific fraction digits.
- Cách serialize decimal ra JSON.

### 8.2. Test vector ở biên

Một test chỉ dùng `10.00` không kiểm tra rounding. Hãy chọn giá trị khiến hai cách rounding cho kết quả khác nhau, chẳng hạn tie cases, số âm nếu được phép, số rất lớn và số có nhiều chữ số thập phân.

| Dạng kiểm tra | Mục đích |
|---|---|
| Giá trị thông thường | Xác minh flow cơ bản |
| Giá trị biên scale | Phát hiện rounding/truncation |
| Giá trị tie | Phân biệt rounding modes |
| Giá trị âm | Xác minh quy ước dấu |
| Giá trị lớn | Phát hiện overflow hoặc precision loss |
| Currency khác | Phát hiện giả định fraction digits cố định |

Không nên đưa toàn bộ thuật toán tài chính vào matcher Pact. Contract bảo vệ biểu diễn/ý nghĩa ở boundary; unit/property-based tests bảo vệ tính toán nội bộ.

## 9. Giá trị sentinel, null và missing

Một field number có thể dùng `0` với nhiều ý nghĩa:

- Giá trị thực bằng 0.
- Không có dữ liệu.
- Chưa tính.
- Không áp dụng.
- Vô hạn hoặc không giới hạn (nếu domain định nghĩa).

Tương tự, `null` có thể mang nghĩa chưa biết, không được phép, hoặc không tồn tại. Missing field có thể mang nghĩa provider cũ hoặc không hỗ trợ thuộc tính.

Ví dụ:

```json
{"discount": 0}
```

và

```json
{"discount": null}
```

không nên bị coi là tương đương nếu consumer phải quyết định có hiển thị “miễn phí” hay “chưa có thông tin”. Hợp đồng cần quy định nullability và sentinel semantics, còn consumer test phải assert hành vi đúng cho từng trạng thái.

Một cách thiết kế rõ hơn có thể dùng status riêng:

```json
{
  "discount": {
    "value": 0,
    "availability": "KNOWN"
  }
}
```

hoặc không trả field khi không áp dụng, nếu đó là semantics được công bố. Đừng tự ý đổi null thành 0 để đơn giản hóa serializer.

## 10. Vì sao Pact type matchers có thể bỏ lọt semantic breaking changes?

Pact consumer-driven contract thường chứa **example values** cùng **matching rules**. Matcher giúp cho phép dữ liệu động nhưng không nhất thiết bảo vệ tất cả semantics.

| Matcher/expectation | Có thể bắt được | Không tự chứng minh |
|---|---|---|
| `integerType` | Giá trị là integer | Seconds hay milliseconds |
| `decimalType` | Giá trị là decimal/number phù hợp | Currency scale hoặc rounding policy |
| `stringType` | Giá trị là string | ISO date hay locale date; enum semantics |
| Regex | Chuỗi khớp pattern | Chuỗi đó biểu đạt ngày/đơn vị có ý nghĩa đúng |
| Exact value | Giá trị mẫu phải đúng | Mọi giá trị khác cùng semantics |
| Array/object shape | Cấu trúc dữ liệu | Ý nghĩa domain của từng phần tử |

Ví dụ matcher:

```java
new PactDslJsonBody()
    .integerType("occurredAt", 1790849730L);
```

Nếu provider đổi sang milliseconds, matcher integer vẫn có thể chấp nhận. Để phát hiện, cần một hoặc nhiều biện pháp:

1. **Đổi tên field/đơn vị rõ**: `occurredAtEpochSeconds` hoặc object có `unit`.
2. **Ràng buộc miền giá trị**: matcher/assertion cho khoảng timestamp hợp lý trong test scenario.
3. **Test semantic adapter**: consumer chuyển đổi giá trị thành Instant đúng theo unit đã cam kết.
4. **Contract documentation/schema annotation**: mô tả unit, timezone, currency và meaning.
5. **Provider verification với test vectors**: xác minh provider tạo giá trị theo cùng convention.
6. **Consumer/provider compatibility tests**: kiểm tra cặp phiên bản và migration thực tế.

Không nên cố dùng regex hoặc matcher quá chặt thay thế một định nghĩa semantics rõ ràng. Matcher chỉ có ích khi ràng buộc nó biểu đạt đúng điều consumer cần.

## 11. Thiết kế contract để làm lộ ngữ nghĩa

Một contract mạnh có thể kết hợp ba lớp:

### 11.1. Lớp cấu trúc

Ví dụ JSON:

```json
{
  "amountMinor": 1250050,
  "currency": "VND",
  "occurredAt": "2026-12-12T09:00:00Z",
  "status": "CONFIRMED"
}
```

Tên field đã giảm mơ hồ: `amountMinor`, timestamp ISO UTC, enum rõ. Đây là lớp dễ kiểm tra bằng Pact/schema.

### 11.2. Lớp quy ước semantics

Tài liệu contract/API nên định nghĩa:

| Field | Quy ước |
|---|---|
| `amountMinor` | Integer minor units theo currency; VND trong domain này dùng quy tắc scale đã công bố |
| `currency` | ISO 4217 currency code |
| `occurredAt` | ISO 8601/RFC 3339 timestamp có offset; API chuẩn hóa UTC với `Z` |
| `status` | Enum nghiệp vụ; `CONFIRMED` nghĩa đơn đã được xác nhận thanh toán và đủ điều kiện xử lý tiếp |

Các mô tả này phải được đặt tại nơi consumer/provider cùng tra cứu (API contract documentation, schema description, contract repository hoặc artifact versioned). Không chỉ để trong comment của một team.

### 11.3. Lớp hành vi

Consumer/provider tests dùng test vectors để chứng minh mapping và logic:

- Parse `amountMinor` thành đúng BigDecimal/currency.
- Parse timestamp thành Instant đúng.
- Chỉ kích hoạt workflow với trạng thái đúng semantics.
- Xử lý unknown enum theo policy.
- Không coi missing/null/sentinel là cùng một trường hợp.

Ba lớp này bổ trợ nhau: **schema định hình dữ liệu, semantics định nghĩa cách hiểu, tests xác minh code thực hiện đúng quy ước**.

## 12. Java/Spring: dùng value objects thay cho primitive obsession

Một DTO kiểu:

```java
record PaymentDto(
    long amount,
    String currency,
    long occurredAt,
    String status
) {}
```

không cho biết `amount` là đồng hay minor unit, `occurredAt` là giây hay mili giây, và `status` có những semantics nào. Tất cả đều là primitive, dễ truyền nhầm.

Có thể tạo type rõ hơn:

```java
record MoneyMinor(long amountMinor, Currency currency) {}

record PaymentTime(Instant occurredAt) {}

enum PaymentStatus {
    PENDING,
    CONFIRMED,
    REJECTED
}

record PaymentEvent(
    MoneyMinor amount,
    PaymentTime occurredAt,
    PaymentStatus status
) {}
```

Adapter JSON chịu trách nhiệm chuyển representation sang domain types. Ví dụ:

```java
final class PaymentMapper {
    PaymentEvent toDomain(PaymentJson json) {
        Currency currency = Currency.getInstance(json.currency());

        return new PaymentEvent(
            new MoneyMinor(json.amountMinor(), currency),
            new PaymentTime(Instant.parse(json.occurredAt())),
            PaymentStatus.valueOf(json.status())
        );
    }
}
```

Ví dụ giả định `PaymentJson` là DTO phù hợp payload và input đã được validate. Trong production, cần xử lý currency/enum không hỗ trợ, malformed timestamp và lỗi dữ liệu theo chính sách rõ ràng; không để `valueOf` hoặc parser exception trở thành một lỗi 500 khó hiểu nếu API cần phản hồi validation có cấu trúc.

### 12.1. Unit-aware types không thay thế contract

Value object ngăn nhầm lẫn trong code nội bộ, nhưng nếu provider đổi semantics mà JSON vẫn là number, consumer không thể biết chỉ từ wire payload. Vì vậy vẫn cần contract/versioned documentation và provider/consumer tests. Type system là **hàng rào bên trong ứng dụng**, còn contract là thỏa thuận qua ranh giới service.

### 12.2. Tránh tên type mơ hồ

`Timestamp`, `Amount` hoặc `Quantity` vẫn có thể không đủ rõ. Tên tốt hơn gắn với semantics:

- `EpochSeconds`, `EpochMillis` hoặc `UtcInstant`.
- `MoneyMinor`, `MoneyDecimal`.
- `DistanceMeters`, `TemperatureCelsius`.
- `PercentagePoints` hoặc `Ratio`.
- `LocalBusinessDate` khi date gắn với timezone nghiệp vụ.

Nếu dùng thư viện unit-of-measurement, cần xác định serialization contract ra wire format nào. Không gửi object nội bộ phức tạp rồi để consumer suy ra unit từ implementation.

## 13. Consumer contract và provider verification cho semantic rules

Pact có thể bảo vệ interaction structure và examples/matchers. Với semantic rules, nhóm cần bổ sung **consumer assertions** và **provider state/test vectors**.

### 13.1. Consumer Pact test

Ví dụ consumer đọc tiền theo minor units:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "payments-api")
class PaymentConsumerPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact payment(PactDslWithProvider pact) {
        return pact
            .given("payment pay-42 is confirmed")
            .uponReceiving("checkout reads payment amount")
                .method("GET")
                .path("/payments/pay-42")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .integerType("amountMinor", 1250050)
                    .stringValue("currency", "VND")
                    .stringType("occurredAt", "2026-12-12T09:00:00Z")
                    .stringValue("status", "CONFIRMED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "payment")
    void mapsWireValuesToDomain(MockServer mockServer) {
        PaymentClient client = new PaymentClient(mockServer.getUrl());

        PaymentEvent event = client.getPayment("pay-42");

        assertEquals(new BigDecimal("12500.50"),
            event.amount().toMajorUnits());
        assertEquals(Instant.parse("2026-12-12T09:00:00Z"),
            event.occurredAt().value());
        assertEquals(PaymentStatus.CONFIRMED, event.status());
    }
}
```

Đây là khung minh họa; các DTO, client, domain types và method conversion cần định nghĩa trong project. Pact test chứng minh client có thể dùng interaction được mô tả và ánh xạ dữ liệu theo quy ước. Tuy nhiên, nếu matcher chỉ là integer/string, nó không tự bắt provider đổi scale; **test assertion trên ví dụ cụ thể** giúp phát hiện một số sai lệch, còn contract semantics vẫn cần được công bố và kiểm tra phía provider.

### 13.2. Provider state và test vectors

Provider verification nên chuẩn bị các state có ý nghĩa:

- Một payment có giá trị 12.500,50 VND.
- Một payment có số tiền bằng 0 nếu domain cho phép.
- Một payment có currency khác với fraction digits khác, nếu API hỗ trợ.
- Một timestamp gần ranh giới ngày UTC/local.
- Một status unknown/unsupported nếu API cần xác định fallback.

Nếu chỉ seed số tròn như 100 và timestamp ngẫu nhiên không có timezone, test có thể không phân biệt được nhiều quy ước sai. **Chọn dữ liệu làm lộ sự khác biệt** là một kỹ thuật quan trọng của semantic contract testing.

## 14. Spring Cloud Contract: mô tả và kiểm tra semantic behavior

Spring Cloud Contract cho phép mô tả request/response, matchers và sinh provider tests/stubs. Một contract DSL có thể khóa kiểu/format/giá trị, nhưng business semantics phức tạp vẫn cần test logic trong base test class hoặc provider test.

Ví dụ Groovy contract minh họa:

```groovy
Contract.make {
    description "returns payment amount in documented minor units"

    request {
        method GET()
        urlPath("/payments/pay-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            amountMinor: 1250050,
            currency: "VND",
            occurredAt: "2026-12-12T09:00:00Z",
            status: "CONFIRMED"
        )
    }
}
```

Contract này thể hiện example values nhưng chưa tự chứng minh provider luôn dùng minor units cho mọi currency. Cần bổ sung:

- Test vectors ở provider service/domain layer.
- Validation/mapper tests cho unit conversion.
- Base class fixture có giá trị biên.
- Documentation/schema descriptions nêu rõ unit/timezone.
- Consumer tests chứng minh mapping wire-to-domain.

Nếu DSL/tool version hỗ trợ regex/type matchers, dùng chúng cho dữ liệu biến thiên; không nhầm matcher format với business semantics. Stub được sinh từ contract có thể giúp consumer chạy test, nhưng một stub phản hồi đúng example không tự chứng minh provider implementation đã tính đúng.

## 15. Versioning khi ngữ nghĩa thay đổi

Thay đổi semantic thường **breaking** ngay cả khi schema không đổi. Nếu consumer V1 hiểu `amount` là đồng, provider V2 gửi minor units, consumer V1 vẫn parse được nhưng kết quả sai. Có ba chiến lược phổ biến:

### 15.1. Thêm field mới và giữ field cũ

```json
{
  "amount": 12500.50,
  "amountMinor": 1250050,
  "currency": "VND"
}
```

Provider giữ `amount` với semantics cũ và thêm `amountMinor` mới. Consumer mới chuyển sang field mới; consumer cũ tiếp tục hoạt động. Khi mọi consumer cần thiết đã migrate, provider có thể lên kế hoạch bỏ field cũ trong một version/API transition riêng.

### 15.2. Version endpoint hoặc message type

Ví dụ:

```text
GET /v1/payments/pay-42  -> amount in major units
GET /v2/payments/pay-42  -> amountMinor in minor units
```

Hoặc dùng event type/schema version mới:

```json
{
  "eventType": "payment.confirmed.v2",
  "schemaVersion": "2",
  "amountMinor": 1250050,
  "currency": "VND"
}
```

Versioning rõ giúp consumer chọn parser và rollout độc lập. Đổi semantics âm thầm trong cùng field/version sẽ khiến consumer cũ không thể phân biệt payload V1/V2.

### 15.3. Chuyển đổi có thời hạn và quan sát adoption

Một lộ trình:

1. Công bố semantics mới và field/version mới.
2. Provider phát cả representation cũ và mới hoặc hỗ trợ hai API versions.
3. Consumer publish Pact cho version mới.
4. Provider verification chứng minh tương thích với cả consumer cũ và mới.
5. Consumer migrate, deploy và ghi nhận version thực tế.
6. Theo dõi usage/telemetry để biết consumer cũ đã ngừng sử dụng.
7. Chỉ sau khi không còn consumer cần representation cũ mới loại bỏ nó theo release policy.

Không xóa field cũ chỉ vì một consumer đã merge. Broker deployment records có thể hỗ trợ theo dõi các versions đã được ghi nhận, nhưng cần bảo đảm mọi consumer thực tế được quản lý trong hệ thống.

## 16. Semantic change và Pact Broker

Pact Broker lưu Pact content/version và provider verification results. Nhưng Broker không tự hiểu rằng `12500` là đồng hay minor units, hoặc `1790849730` là seconds. Nếu nội dung Pact vẫn giống nhau về type/example và matching rules, Broker không thể tự phát hiện semantics đã đổi trong code provider.

Vì vậy:

- Dùng **consumer version bất biến** khi consumer test/expectation thay đổi.
- Dùng **provider version bất biến** khi implementation thay đổi.
- Publish verification result cho đúng cặp contract/provider version.
- Không tái sử dụng cùng application version cho code có semantics khác.
- Dùng Pact Broker để quản lý **tính tương thích của interaction**, kết hợp semantic test vectors để kiểm tra ý nghĩa.
- Dùng `can-i-deploy` trước release khi đã có đủ Pact/verification/deployment records.

Một candidate provider có thể PASS Pact structural matcher nhưng vẫn có bug semantic nếu contract không thể hiện quy ước. Đây là khoảng trống trong **nội dung hợp đồng và test design**, không phải lỗi mà Broker có thể tự suy luận.

## 17. Phân biệt schema evolution với semantic evolution

| Khía cạnh | Schema evolution | Semantic evolution |
|---|---|---|
| Field name | Thêm/xóa/đổi tên | Giữ nguyên |
| JSON type | String → number | Giữ nguyên |
| Object/array shape | Object → array | Giữ nguyên |
| Example value | Có thể thay đổi | Có thể vẫn hợp lệ về type |
| Unit | Có thể không thể hiện trong schema | Thay đổi nhưng field vẫn number |
| Timezone | Có thể không thể hiện trong string type | UTC ↔ local time |
| Enum | Có thể giữ cùng string | Giá trị giữ nguyên nhưng ý nghĩa đổi |
| Matcher type | Có thể fail rõ | Có thể PASS |
| Tác động consumer | Parse/deserialize fail hoặc logic sai | Logic sai mà không có lỗi parse |
| Phòng vệ | Schema/Pact matchers | Semantic documentation, test vectors, value objects, versioning |

Hai loại thay đổi có thể xảy ra cùng lúc. Schema compatibility không bảo đảm semantic compatibility; semantic compatibility cũng không thể suy ra chỉ từ việc schema validation pass.

## 18. Test strategy: kiểm tra cả representation lẫn meaning

Một bộ test hiệu quả chia trách nhiệm:

| Tầng test | Điều cần xác minh | Ví dụ |
|---|---|---|
| Serialization test | Provider phát representation đúng | BigDecimal thành decimal/minor integer theo quy ước |
| Contract test | Consumer/provider cùng khớp request/response shape và matcher | Pact/SCC interaction |
| Semantic unit test | Quy đổi/diễn giải đúng | seconds → Instant, minor → major amount |
| Boundary test | Giá trị biên và rounding | tie rounding, midnight, negative amount |
| Integration test | Mapper, Spring controller, serializer cùng hoạt động | HTTP response từ Spring Boot |
| Compatibility test | Consumer versions cũ/mới cùng chạy được với provider candidate | Pact verification matrix |
| Migration test | Chuyển V1 sang V2 không làm mất dữ liệu/ý nghĩa | dual-read/dual-write hoặc event replay |

### 18.1. Dùng property-based tests cho phép biến đổi

Với unit conversion, có thể kiểm tra invariant thay vì chỉ một ví dụ:

- Chuyển major → minor → major giữ giá trị trong precision policy.
- Parse/format timestamp không đổi instant.
- Normalize identifier là idempotent: normalize(normalize(x)) = normalize(x).
- Tổng debit/credit giữ invariant ledger.
- Rounding policy cho kết quả xác định ở các boundary.

Property-based tests bổ sung cho Pact; chúng không thay thế contract giữa service. Nếu provider và consumer dùng chung thư viện conversion, vẫn cần contract độc lập để tránh cả hai bên cùng thay đổi semantics theo một cách không tương thích mà test nội bộ vẫn xanh.

### 18.2. Contract examples nên chọn để phân biệt semantics

Ví dụ xấu:

```json
{"amount": 0}
```

Nếu unit đổi từ đồng sang minor unit, 0 vẫn là 0. Ví dụ này không giúp phát hiện scale mismatch.

Ví dụ tốt hơn:

```json
{"amountMinor": 1250050, "currency": "VND"}
```

hoặc nếu giữ field cũ, chọn giá trị có ý nghĩa khác biệt và assertion chuyển đổi rõ. Test vectors nên bao gồm số không, số thường, giá trị biên, giá trị âm nếu hợp lệ, currency/zone khác nhau và rounding cases.

## 19. Runbook điều tra khi contract PASS nhưng dữ liệu nghiệp vụ sai

Tình huống: consumer không lỗi deserialize; Pact provider verification PASS; nhưng hóa đơn hiển thị số tiền sai 100 lần.

Điều tra theo thứ tự:

1. **Chọn đúng cặp version:** consumer build nào, provider build nào, environment nào?
2. **Xem payload thực:** giá trị JSON provider phát ra là gì?
3. **Xem semantics được công bố:** amount là major unit hay minor unit? Currency nào?
4. **Xem matcher:** chỉ type matcher hay có equality/format/range?
5. **Xem mapping:** DTO có đổi field/unit conversion không?
6. **Xem consumer domain:** code đang chia/nhân scale nào?
7. **So test vector:** ví dụ 12.500,50 VND có tạo kết quả đúng không?
8. **Xem lịch sử version:** có provider/consumer release đổi semantics mà không đổi field/API version?
9. **Chọn hướng sửa:** khôi phục semantics cũ, thêm field/version mới hoặc migrate consumer có điều phối.
10. **Verify lại các consumer versions đang hoạt động** trước deploy provider.

| Dấu hiệu | Có thể là nguyên nhân | Bằng chứng cần thu thập |
|---|---|---|
| JSON number vẫn parse | Unit đổi | Contract semantics, sample values |
| Timestamp hợp lệ nhưng lệch nhiều năm | Seconds/milliseconds | Raw value và parser method |
| Status string vẫn thuộc enum | Meaning đổi | Domain definition/state transition |
| Giá âm thành dương | Sign convention đổi | Debit/credit test vectors |
| Ngày lệch một ngày | Timezone/calendar semantics | Offset, zone ID, business date policy |
| Pact PASS nhưng UI sai | Matcher chỉ bảo vệ shape | Consumer mapping/semantic assertions |
| Stub test PASS nhưng provider thực sai | Stub là dữ liệu theo contract, không phải implementation | Provider verification + real test vector |

Không giải quyết bug bằng cách xóa Pact hoặc nới matcher. Hãy sửa nơi semantics đã thay đổi ngoài thỏa thuận hoặc cập nhật hợp đồng/versioning có migration rõ ràng.

## 20. Bài tập: phân loại thay đổi có breaking hay không

### Tình huống A — số tiền đổi đơn vị

V1: `amount` là VND. V2: `amount` là minor unit, cùng JSON number.

**Kết luận:** semantic breaking change. Consumer cũ vẫn parse nhưng tính/hiển thị sai. Nên thêm field mới hoặc version API/message, giữ semantics cũ trong giai đoạn migration.

### Tình huống B — timestamp đổi từ seconds sang milliseconds

V1 và V2 đều là integer. Consumer gọi `Instant.ofEpochSecond` nhưng provider gửi milliseconds.

**Kết luận:** semantic breaking change. Đổi tên field/đơn vị hoặc chuyển sang timestamp ISO có offset; thêm test boundary để phát hiện.

### Tình huống C — thêm enum value mới, giữ ý nghĩa cũ

Provider bổ sung `REFUNDED`, các giá trị cũ không đổi.

**Kết luận:** có thể là additive schema/semantic change, nhưng consumer strict enum deserialization có thể fail. Cần kiểm tra unknown-value policy và Pact interactions cho nhánh consumer quan trọng.

### Tình huống D — đổi ý nghĩa `ACTIVE` nhưng không đổi value

Trước đây `ACTIVE` nghĩa “được bán”; nay nghĩa “đã duyệt”.

**Kết luận:** semantic breaking change dù string vẫn giống hệt. Không tái sử dụng value cho khái niệm khác; thêm trạng thái/field mới và migrate consumer.

### Tình huống E — ISO timestamp vẫn là UTC, chỉ đổi fractional precision

Từ `2026-12-12T09:00:00Z` sang `2026-12-12T09:00:00.123Z`.

**Kết luận:** có thể tương thích nếu consumer parser và contract cho phép fractional seconds. Nếu consumer regex hoặc parser khóa chính xác không cho phép, sẽ gây lỗi format. Kiểm tra cả semantics lẫn parser behavior.

### Tình huống F — đơn vị đo thay đổi nhưng field name đã có suffix

`distanceMeters` vẫn là number nhưng provider bắt đầu gửi kilomet.

**Kết luận:** breaking change rõ ràng vì vi phạm tên và semantics đã công bố. Pact type matcher đơn lẻ vẫn có thể PASS; cần test vector/range và khôi phục unit đúng.

## 21. Checklist kiểm soát semantic data changes

- [ ] Đã xác định consumer dùng field để làm gì, không chỉ deserialize kiểu gì.
- [ ] Mọi field đo lường có đơn vị rõ trong tên hoặc contract documentation.
- [ ] Tiền tệ có currency code, scale/minor-unit convention và rounding policy rõ.
- [ ] Timestamp có unit hoặc ISO format/offset/timezone rõ.
- [ ] Local date/time có business timezone nếu nghiệp vụ phụ thuộc vùng.
- [ ] Percentage phân biệt ratio với percentage points.
- [ ] Các enum có định nghĩa nghiệp vụ; không tái sử dụng value cũ cho meaning mới.
- [ ] Quy ước dấu, debit/credit và số âm được test cả hai chiều.
- [ ] Precision, scale, rounding mode và overflow policy được xác định.
- [ ] Missing, null, zero và sentinel có semantics khác nhau được mô tả.
- [ ] Identifier có quy ước case, whitespace và normalization khi cần.
- [ ] Pact matchers không chỉ dựa vào type cho những field có semantics quan trọng.
- [ ] Contract examples có test vectors làm lộ khác biệt unit/format.
- [ ] Consumer test xác minh wire-to-domain mapping.
- [ ] Provider verification kiểm tra fixture có giá trị đại diện và boundary.
- [ ] Spring Cloud Contract DSL và base tests phản ánh cùng quy ước.
- [ ] Stub artifacts không được coi là bằng chứng provider implementation đã tính đúng.
- [ ] Semantic breaking changes có field/API/event version hoặc migration strategy.
- [ ] Provider candidate được kiểm tra với consumer versions còn hoạt động.
- [ ] Pact Broker application versions/deployment records đúng trước release gate.
- [ ] `can-i-deploy` được chạy theo target environment sau khi đủ evidence.
- [ ] Có unit/property-based tests cho conversion, rounding và timezone.
- [ ] Không dùng schema validation PASS làm bằng chứng duy nhất của semantic compatibility.

## Kết luận

Thay đổi đơn vị, định dạng và ý nghĩa dữ liệu có thể phá vỡ consumer dù schema, tên field và JSON type không thay đổi. Một number vẫn có thể đổi từ đồng sang minor unit; integer vẫn có thể đổi từ giây sang mili giây; string enum vẫn có thể mang nghĩa nghiệp vụ khác; timestamp vẫn là chuỗi nhưng mất timezone; và số dương/âm có thể đảo chiều kế toán.

Pact và Spring Cloud Contract cung cấp nền tảng để bảo vệ interactions, examples, matching rules và provider behavior. Nhưng để bắt semantic drift, nhóm cần **quy ước dữ liệu được công bố rõ, tên field/value objects có nghĩa, test vectors phân biệt được các cách diễn giải, consumer/provider semantic assertions và versioned migration**. Khi schema validation, contract verification và test nghiệp vụ cùng bảo vệ một quy ước thống nhất, các service Java/Spring mới có thể tiến hóa dữ liệu mà không âm thầm làm sai kết quả của consumer đang hoạt động.

