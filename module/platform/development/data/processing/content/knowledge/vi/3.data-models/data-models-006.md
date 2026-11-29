# Đơn vị đo, ngôn ngữ và ngữ cảnh diễn giải giá trị

Một giá trị dữ liệu không tự mang đầy đủ ý nghĩa. Chuỗi `1.234` có thể chỉ một nghìn hai trăm ba mươi bốn hoặc một phẩy hai ba bốn tùy quy ước dấu phân cách; số `100` có thể là 100 mét, 100 kilômét, 100 đồng hoặc 100%; timestamp `2026-11-29 09:00` chưa đủ để xác định một thời điểm toàn cầu nếu thiếu múi giờ hoặc độ lệch UTC. Pipeline có thể tính đúng về mặt cú pháp nhưng cho **kết quả nghiệp vụ sai** nếu bỏ qua những thông tin này.

Trong chương **Mô hình dữ liệu** của module **DATA_PROCESSING**, mục tiêu là thiết kế dữ liệu để các bước chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API diễn giải **cùng một giá trị theo cùng một nghĩa**. Điều này đặc biệt quan trọng khi dữ liệu đi từ nhiều ngôn ngữ, khu vực, hệ thống batch, luồng streaming và các nút xử lý phân tán.

## 1. Giá trị cần đi cùng ngữ nghĩa

Có thể mô tả một quan sát bằng bộ thông tin:

```text
Giá trị có nghĩa =
  giá trị thô
  + kiểu dữ liệu
  + đơn vị / thang đo
  + quy tắc ngôn ngữ và định dạng
  + thời điểm / múi giờ (nếu liên quan)
  + bối cảnh nghiệp vụ và nguồn dữ liệu
  + phiên bản quy tắc diễn giải
```

Không phải mọi trường đều cần đủ bảy thành phần. Nhưng **thông tin nào có thể làm thay đổi kết quả diễn giải thì phải có trong hợp đồng dữ liệu**, trực tiếp ở bản ghi hoặc qua schema, cấu hình nguồn và phiên bản tham chiếu đáng tin cậy.

| Giá trị thô | Thông tin còn thiếu | Hai cách hiểu khác nhau | Rủi ro nếu tự đoán |
|---|---|---|---|
| `1,234` | Locale và quy tắc dấu phân cách | 1.234 hoặc 1234 | Sai độ lớn sau chuẩn hóa/tổng hợp |
| `25` | Đơn vị nhiệt độ | 25 °C hoặc 25 °F | Sai phép đổi hoặc ngưỡng cảnh báo |
| `10` | Đơn vị thời gian | 10 giây hoặc 10 mili giây | Sai timeout/độ trễ 1000 lần |
| `12.5` | Miền giá trị tỉ lệ | 12,5% hoặc tỉ số 12,5 | Sai phép tính tỷ lệ |
| `03/04/2026` | Quy tắc ngày tháng | 3 tháng 4 hoặc 4 tháng 3 | Sai phân kỳ báo cáo |
| `2026-11-29 09:00` | Múi giờ/offset | 09:00 tại Việt Nam hoặc tại UTC | Sai thứ tự sự kiện, cửa sổ thời gian |
| `100 USD` | Loại tiền và thời điểm quy đổi | 100 USD theo tỷ giá hôm qua hoặc hôm nay | Sai quy đổi tiền tệ |
| `10 kg` | Ý nghĩa đại lượng | Khối lượng hàng hoặc khối lượng cả bao bì | Sai đối soát vận chuyển |

**Dữ liệu thiếu ngữ cảnh không nên được im lặng gán mặc định.** Có thể có quy tắc mặc định đã được ký kết ở mức nguồn (chẳng hạn toàn bộ file có `locale=vi-VN` và `unit=kg`), nhưng phải ghi nhận quy tắc ấy, phạm vi hiệu lực và cách xử lý ngoại lệ.

## 2. Đơn vị đo: số giống nhau chưa chắc cộng được

### 2.1. Đại lượng, đơn vị và độ chính xác

Cần phân biệt:

- **Đại lượng (quantity):** điều đang được đo, ví dụ khối lượng, độ dài, thời lượng, nhiệt độ, điện năng, giá bán.
- **Đơn vị (unit):** cách biểu diễn đại lượng, ví dụ `kg`, `g`, `m`, `km`, `s`, `ms`, `kWh`.
- **Giá trị số (magnitude):** số gắn với đơn vị, ví dụ `2.5` trong `2.5 kg`.
- **Độ chính xác/quy tắc làm tròn:** số chữ số có nghĩa hoặc bước đo. `1.20 m` và `1.2 m` có cùng độ lớn nhưng có thể phản ánh độ phân giải đo khác nhau.

Phép cộng/tổng hợp phải tuân thủ **tính tương thích về thứ nguyên**: có thể cộng `500 m` với `1.2 km` sau khi quy về cùng đơn vị; không được cộng `500 m` với `2 kg`. Với dữ liệu bán hàng, `pricePerKg` và `totalPrice` cũng không cùng đại lượng dù đều dùng đơn vị tiền.

Một vài cặp dễ nhầm:

| Trường | Giá trị mẫu | Diễn giải đúng |
|---|---|---|
| `durationMs` | `1500` | 1500 ms = 1,5 s |
| `diskSizeMB` | `100` | Nếu dùng quy ước SI, 100 MB = 100.000.000 byte |
| `diskSizeMiB` | `100` | 100 MiB = 104.857.600 byte |
| `energyKWh` | `2.4` | Năng lượng, không phải công suất `kW` |
| `discountRate` | `0.15` | Tỉ lệ 15% nếu schema quy định miền [0,1] |
| `discountPercent` | `15` | 15% nếu schema quy định miền [0,100] |

Các đơn vị SI thường đổi bằng **hệ số nhân**: `1 km = 1000 m`, `1 s = 1000 ms`. Nhưng không thể mặc định mọi đơn vị chỉ cần nhân hệ số: nhiệt độ là một ví dụ **thang đo có độ lệch**: `°F = °C × 9/5 + 32`; `K = °C + 273,15`. Đặc biệt, chênh lệch 1 °C có độ lớn bằng chênh lệch 1 K, còn nhiệt độ tuyệt đối 1 °C **không bằng** 1 K.

### 2.2. Chọn đơn vị chuẩn và lưu dấu vết

Ở ranh giới nhập liệu, hãy thống nhất dạng chuẩn nội bộ, chẳng hạn:

| Dữ liệu đến | Chuẩn nội bộ minh họa | Metadata cần giữ |
|---|---|---|
| `2.5 km` | `2500 m` | `sourceValue=2.5`, `sourceUnit=km` |
| `750 g` | `0.750 kg` | `sourceUnit=g`, độ chính xác nguồn |
| `1.5 s` | `1500 ms` hoặc `Duration` | Đơn vị đầu vào |
| `36 °C` | `309.15 K` (nếu thật sự cần nhiệt độ tuyệt đối) | Thang đo, mục đích đo |
| `12.5%` | `0.125` (tỉ lệ) | Quy ước 0..1, dạng biểu diễn ban đầu |

Chuẩn nội bộ phải **ổn định trong cùng một đại lượng** và được định nghĩa ở schema, không chỉ từ tên hàm. Có thể chọn `m` thay vì `km`, hoặc `Duration` thay vì số mili giây: lựa chọn tùy bài toán, miễn ranh giới và quy tắc chuyển đổi được công bố. Với đại lượng có độ chính xác cao, chọn kiểu số có đủ miền giá trị; không dùng `double` cho tính tiền chỉ vì phép toán nhanh.

Nên giữ `rawValue`, `rawUnit`, `sourceId` và phiên bản quy tắc chuyển đổi phục vụ truy vết, đồng thời cung cấp trường chuẩn cho phân tích. Việc lưu cả giá trị chuẩn và bản gốc là **chủ ý của hợp đồng dữ liệu**, cần quản lý để tránh hai trường lệch nhau khi cập nhật.

### 2.3. Tiền tệ không chỉ là đơn vị đo thông thường

`100 USD` và `100 VND` không phải cùng một khoản tiền. Cộng hai giá trị ấy trực tiếp là vô nghĩa. Nếu cần tổng trên một đồng tiền báo cáo, phải định nghĩa:

1. **Currency code** (thường theo ISO 4217), chẳng hạn `VND`, `USD`.
2. **Tỷ giá và chiều quy đổi**, ví dụ `VND/USD` hay `USD/VND`.
3. **Nguồn tỷ giá, thời điểm áp dụng và chính sách phiên bản**, chẳng hạn tỷ giá cuối ngày giao dịch hoặc tỷ giá tại thời điểm phát sinh.
4. **Quy tắc làm tròn và xử lý phần lẻ** ở từng bước, cùng chính sách đối soát.

Đơn giá, tiền thuế, tiền chiết khấu và tổng thanh toán còn mang ngữ cảnh nghiệp vụ riêng. Kể cả cùng mã tiền, chỉ cộng các trường khi chúng biểu diễn cùng loại số tiền theo chính sách đã xác định.

## 3. Ngôn ngữ và locale: hiểu, nhập và hiển thị

**Ngôn ngữ (language)** xác định nội dung tiếng Việt, tiếng Anh, tiếng Nhật... **Locale** là tập quy ước khu vực/ngôn ngữ dùng để diễn giải và trình bày số, ngày, tiền, dấu phân cách, thứ tự sắp xếp và nhiều quy tắc khác. Ví dụ `vi-VN`, `en-US`, `de-DE` là các thẻ theo BCP 47. **Múi giờ không đồng nhất với locale**: `vi-VN` không tự xác định được timezone của mọi giao dịch.

Ví dụ:

| Locale/định dạng nguồn | Chuỗi | Giá trị theo hợp đồng |
|---|---|---|
| en-US, phân cách nghìn bằng dấu phẩy | `1,234.50` | 1234,50 |
| de-DE, phân cách nghìn bằng dấu chấm | `1.234,50` | 1234,50 |
| en-US | `12/31/2026` | 31/12/2026 |
| vi-VN với mẫu ngày `dd/MM/yyyy` | `31/12/2026` | 31/12/2026 |

Không nên dùng quy tắc “thử parse theo mọi locale, cái nào được thì nhận”: chuỗi `1,234` có thể hợp lệ dưới nhiều cách hiểu và tự động đoán gây hỏng dữ liệu khó phát hiện. Nguồn phải khai báo quy ước nhập liệu hoặc bản ghi cần có metadata đủ để giải mã.

### 3.1. Chuẩn hóa dữ liệu không đồng nghĩa địa phương hóa hiển thị

Một pipeline nên tách hai trách nhiệm:

```text
Chuỗi đầu vào + metadata nguồn
  -> parse có kiểm chứng
  -> giá trị kiểu hóa và đơn vị chuẩn
  -> xử lý / join / aggregate
  -> định dạng cho người dùng theo locale đích
```

Ví dụ, lưu số tiền dưới dạng `BigDecimal` cùng mã tiền, rồi hiển thị thành `1.234,50` hoặc `1,234.50` tùy ngữ cảnh người xem. **Chuỗi đã định dạng để hiển thị không nên được đem đi tính toán như số**; giá trị kiểu hóa và metadata là nguồn dữ liệu cho thuật toán.

Tương tự, ngày giờ nên lưu dưới kiểu thời gian xác định được ý nghĩa rồi mới định dạng cho người đọc. Nếu chỉ lưu `29/11/2026` như văn bản, rất khó so sánh, sort hoặc xác định múi giờ. Nếu thông tin thật sự là **ngày nghiệp vụ** (ví dụ ngày sinh hoặc ngày kế toán), `LocalDate` có thể là đúng mô hình; không được gán tùy tiện một timestamp lúc 00:00 UTC vì làm thay đổi ý nghĩa.

### 3.2. Chữ viết và mã hóa Unicode

Dữ liệu văn bản đa ngôn ngữ có thể chứa dấu tiếng Việt, ký tự tổ hợp Unicode hoặc các cách biểu diễn khác nhau cho chuỗi nhìn giống nhau. Ở đầu vào cần thống nhất **mã hóa ký tự** (thường UTF-8) và quy tắc chuẩn hóa khi so sánh:

- **NFC** thường thích hợp để chuẩn hóa hình thức biểu diễn Unicode mà vẫn giữ dấu có ý nghĩa.
- **NFKC** có thể gộp các ký tự tương đương về khả năng tương thích; chỉ áp dụng khi nghiệp vụ chấp nhận việc mất phân biệt kiểu biểu diễn.
- **Case folding/chuyển chữ hoa** phải có mục đích rõ ràng. Java `toUpperCase(Locale.ROOT)` phù hợp cho nhiều khóa kỹ thuật nếu hợp đồng đã xác nhận biến đổi ấy; tên người, nội dung văn bản và mã định danh có thể có quy tắc riêng.
- Không tự bỏ dấu tiếng Việt để join tên: `Hoa` và `Hòa` có thể là hai giá trị khác nghĩa. Đối với tên hiển thị, ưu tiên join bằng ID ổn định thay vì biến đổi văn bản để “giống nhau”.

Sắp xếp theo thứ tự người đọc (`Collator` theo locale) khác so sánh khóa định danh ổn định. Đặc biệt trong hệ thống phân tán, nếu các máy dùng quy tắc collation khác nhau thì phép phân nhóm/join bằng văn bản có thể không nhất quán. Khóa kỹ thuật cần một quy tắc chuẩn hóa và so sánh duy nhất, có phiên bản nếu cần.

## 4. Ngữ cảnh: cùng con số, khác ý nghĩa nghiệp vụ

Ngoài đơn vị và locale, nhiều trường chỉ có thể diễn giải khi biết **đối tượng, nguồn, thời điểm và quy tắc tính**:

| Trường dữ liệu | Ngữ cảnh phải biết | Hậu quả khi thiếu |
|---|---|---|
| `price=100` | Theo sản phẩm hay theo kg; trước/sau thuế; tiền tệ | Sai doanh thu và phép join bảng giá |
| `quantity=10` | Kiện, thùng, đơn vị bán lẻ hay chiếc | Sai tồn kho khi cộng kho khác |
| `status=1` | Bảng mã/phiên bản workflow | Nhầm `ACTIVE`, `PENDING` hoặc `DELETED` |
| `score=8` | Thang 0..10 hay 0..100; điểm cao là tốt hay xấu | Sai xếp hạng, ngưỡng quyết định |
| `temperature=30` | Ngoài trời, trong phòng, bề mặt thiết bị; °C/°F | Sai cảnh báo |
| `eventDate=2026-11-29` | Ngày theo UTC, theo vùng kinh doanh hay ngày đóng sổ | Sai phân cửa sổ/ngày |

Mỗi mã trạng thái và phép đo phải gắn với **từ điển dữ liệu** hoặc hợp đồng schema. Nếu trạng thái `1` đổi nghĩa sau một lần nâng cấp phần mềm, bản ghi cũ phải được giải mã theo **phiên bản có hiệu lực lúc phát sinh**, không được diễn giải lại bằng bảng mã mới một cách âm thầm.

### 4.1. Thời điểm, ngày địa phương và múi giờ

Cần phân biệt:

- **Instant:** một thời điểm tuyệt đối trên trục thời gian (ví dụ `2026-11-29T02:00:00Z`).
- **OffsetDateTime:** thời điểm kèm độ lệch so với UTC (ví dụ `2026-11-29T09:00:00+07:00`).
- **ZonedDateTime:** thời điểm với vùng múi giờ có các quy tắc lịch sử/đổi giờ, ví dụ `Asia/Ho_Chi_Minh`.
- **LocalDateTime:** ngày giờ hiển thị tại một nơi nhưng **chưa đủ** để suy ra một thời điểm tuyệt đối.
- **LocalDate:** ngày trên lịch, có thể đại diện ngày kinh doanh và không nhất thiết mang thời điểm trong ngày.
- **Duration / Period:** hai ý nghĩa khác nhau của khoảng thời gian; `Duration` là lượng thời gian trên trục thời gian, `Period` là khoảng lịch như một tháng.

Ví dụ `2026-11-29 09:00` tại `Asia/Ho_Chi_Minh` tương ứng `2026-11-29T02:00:00Z`. Nếu nguồn gửi sẵn offset/UTC, hãy parse theo offset đó; nếu nguồn chỉ gửi thời gian địa phương, schema phải chỉ rõ vùng. Với những vùng có chuyển giờ mùa hè, một `LocalDateTime` có thể **không tồn tại hoặc xuất hiện hai lần**; phải có chính sách từ chối/giải quyết thay vì giả định mọi giờ địa phương đều duy nhất.

Trong phép **tổng doanh thu theo ngày**, ngày thường phải tính theo múi giờ kinh doanh đã thỏa thuận. Hai giao dịch chỉ cách nhau vài phút theo UTC có thể thuộc hai ngày khác nhau ở một quốc gia. Với streaming, timestamp dùng để chia **event-time window** và timestamp lúc nhận sự kiện là hai trường khác nhau; cần biết chọn trường nào để tính đúng.

### 4.2. Ngữ cảnh tham chiếu có hiệu lực theo thời điểm

Một đơn hàng có `productId`, `quantity` và `eventTime`, còn giá nằm ở bảng tham chiếu thay đổi theo ngày. Join chỉ theo `productId` rồi lấy giá hiện tại sẽ tính sai doanh thu lịch sử. Hợp đồng có thể yêu cầu **as-of join**: chọn bản ghi giá có hiệu lực tại `eventTime` (dựa trên khoảng `validFrom`/`validTo` và chính sách đối với khoảng trống/chồng lấn).

Tương tự, tỷ giá, hệ số quy đổi quy cách đóng gói, mapping mã vùng và tên sản phẩm đều có thể thay đổi. Trong xử lý batch, dữ liệu tham chiếu nên được chốt ở phiên bản/snapshot xác định; trong streaming, cần quy định cách dùng dữ liệu cập nhật muộn và kết quả nào được tính lại.

## 5. Thiết kế schema biểu đạt ý nghĩa

Một bản ghi đo quãng đường có thể được mô tả với dữ liệu gốc và dạng chuẩn:

```json
{
  "schemaVersion": 2,
  "measurementId": "evt-1024",
  "source": {
    "rawValue": "1.234,50",
    "unit": "km",
    "locale": "de-DE"
  },
  "normalized": {
    "distanceMeters": "1234500.00",
    "unit": "m"
  },
  "recordedAt": "2026-11-29T02:00:00Z"
}
```

Chuỗi số trong JSON dùng ở đây để giữ nguyên biểu diễn thập phân trên đường truyền theo hợp đồng của hệ thống; ứng dụng sẽ chuyển thành kiểu thập phân chính xác. Có thể dùng kiểu JSON number nếu toàn bộ chuỗi hệ thống cam kết không mất độ chính xác. `recordedAt` là thời điểm đo/ghi nhận theo hợp đồng, không mặc nhiên bằng thời điểm ingestion.

Một số nguyên tắc thiết kế:

1. Đặt tên rõ đại lượng: `distanceMeters`, `durationMs`, `currencyCode`, `eventTimeUtc`; nếu tên đơn vị đã mang tính hợp đồng thì không tái sử dụng cùng tên cho đơn vị khác.
2. Khai báo kiểu, phạm vi hợp lệ, ràng buộc giá trị thiếu và quy tắc sai số. `null` (chưa có số đo) khác `0` (số đo bằng không).
3. Cung cấp `locale` khi đầu vào là chuỗi phụ thuộc định dạng; không gán locale cho các số/instant đã được mã hóa theo chuẩn độc lập locale nếu không cần.
4. Định nghĩa khóa nghiệp vụ, danh mục mã, đơn vị chuẩn, quy tắc làm tròn, phiên bản schema và phạm vi hiệu lực.
5. Giữ dấu vết nguồn đủ để giải thích hoặc tính lại kết quả; xử lý bản ghi không hợp lệ bằng kênh lỗi có lý do.
6. Đối với dữ liệu liên tục, xác định timestamp sự kiện, chính sách sự kiện đến muộn, khả năng cập nhật lại đầu ra và vòng đời dữ liệu tham chiếu.

Schema tốt giúp phép tổng hợp **không phải tự đoán** mỗi bản ghi đến từ nguồn nào hay bản ghi nào đang dùng đơn vị khác.

## 6. Java: parse theo locale rồi chuẩn hóa đơn vị

Ví dụ Java 17 sau xử lý một danh sách hữu hạn. Giả định **đã có hợp đồng** rằng `rawValue` là số thập phân theo `localeTag`, `unit` chỉ nhận `m` hoặc `km`, số đo không âm, và đích chuẩn là mét.

```java
import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.List;
import java.util.Locale;

record RawDistance(
    String id, String rawValue, String unit, String localeTag
) {}

record Distance(
    String id, BigDecimal meters, String sourceUnit, String sourceText
) {}

class DistanceNormalizer {
    static BigDecimal parseDecimal(String text, String localeTag) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing numeric value");
        }
        if (localeTag == null || localeTag.isBlank()) {
            throw new IllegalArgumentException("Missing source locale");
        }

        Locale locale = Locale.forLanguageTag(localeTag);
        if (locale.getLanguage().isEmpty()) {
            throw new IllegalArgumentException("Invalid locale");
        }
        NumberFormat format = NumberFormat.getNumberInstance(locale);
        if (!(format instanceof DecimalFormat decimalFormat)) {
            throw new IllegalStateException("DecimalFormat unavailable");
        }
        decimalFormat.setParseBigDecimal(true);

        ParsePosition pos = new ParsePosition(0);
        Number parsed = decimalFormat.parse(text, pos);
        if (!(parsed instanceof BigDecimal value)
                || pos.getErrorIndex() >= 0
                || pos.getIndex() != text.length()) {
            throw new IllegalArgumentException("Invalid number: " + text);
        }
        return value;
    }

    static Distance normalize(RawDistance raw) {
        BigDecimal value = parseDecimal(raw.rawValue(), raw.localeTag());
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Distance must be nonnegative");
        }

        BigDecimal factor = switch (raw.unit()) {
            case "m" -> BigDecimal.ONE;
            case "km" -> new BigDecimal("1000");
            default -> throw new IllegalArgumentException(
                "Unsupported distance unit: " + raw.unit());
        };
        return new Distance(
            raw.id(),
            value.multiply(factor),
            raw.unit(),
            raw.rawValue()
        );
    }

    static List<Distance> normalizeAll(List<RawDistance> input) {
        return input.stream().map(DistanceNormalizer::normalize).toList();
    }
}
```

Nếu hai đầu vào là:

```text
RawDistance("A", "1,234.50", "m",  "en-US")
RawDistance("B", "1.234,50", "km", "de-DE")
```

thì đầu ra tương ứng là `1234.50 m` và `1234500.00 m`. Chuỗi hiển thị khác nhau nhưng parser dùng đúng locale của từng nguồn; đơn vị khác nhau được đổi về cùng đại lượng trước khi cộng.

**Giới hạn của ví dụ:** `DecimalFormat` và cấu hình locale của JDK có thể chấp nhận một số dạng phân nhóm chữ số không chặt như định dạng nguồn mong muốn. Kiểm tra `ParsePosition` giúp phát hiện phần thừa chưa parse, **không thay thế** việc kiểm chứng đầy đủ grammar đầu vào (dấu phân nhóm đúng vị trí, ký tự cho phép, số chữ số thập phân) theo hợp đồng. Với CSV/API thực tế, nên dùng schema nguồn có mẫu số đã xác nhận và bộ kiểm tra riêng trước bước parse; không chọn locale bằng suy đoán từ chuỗi. Ví dụ cũng chủ động ném lỗi để thấy bản ghi sai; pipeline thực tế có thể thu thập bản ghi lỗi vào dead-letter/quarantine và gắn lý do.

Với dữ liệu **đã chuẩn hóa** cùng đại lượng và đơn vị, dùng `BigDecimal` để tổng hợp:

```java
import java.math.BigDecimal;
import java.util.List;

class DistanceAggregation {
    static BigDecimal totalMeters(List<Distance> distances) {
        return distances.stream()
            .map(Distance::meters)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

Tổng của hai ví dụ là `1235734.50 m`. Nếu nguồn có khoảng cách không xác định, trường bị thiếu cần xử lý theo chính sách riêng; **không** tự biến thành `BigDecimal.ZERO` vì có thể làm sai ý nghĩa của thống kê.

### 6.1. Parse và format là hai chiều khác nhau

Khi xuất kết quả, sử dụng locale của người xem:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

class DistancePresenter {
    static String display(BigDecimal meters, Locale viewerLocale) {
        NumberFormat format = NumberFormat.getNumberInstance(viewerLocale);
        format.setMinimumFractionDigits(2);
        format.setMaximumFractionDigits(2);
        return format.format(meters) + " m";
    }
}
```

Làm tròn hai chữ số trong code trên là **quy tắc trình bày minh họa**; số lưu nội bộ vẫn giữ độ chính xác của phép tính. Nếu cần làm tròn để ghi sổ hoặc quy đổi đơn vị có phép chia vô hạn chữ số, phải xác định `scale` và `RoundingMode` theo nghiệp vụ ngay trong hợp đồng.

## 7. Java: xác định ngữ nghĩa thời gian trước khi gom nhóm

Nếu nguồn gửi timestamp ISO-8601 có offset, Java có thể chuyển về `Instant`:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.LocalDate;

class BusinessTime {
    static Instant parseEventTime(String timestampWithOffset) {
        return OffsetDateTime.parse(timestampWithOffset).toInstant();
    }

    static LocalDate businessDate(Instant eventTime, String zoneName) {
        ZoneId zone = ZoneId.of(zoneName);
        return eventTime.atZone(zone).toLocalDate();
    }
}
```

Ví dụ cùng một `Instant` là `2026-11-29T02:00:00Z`: khi định dạng theo `Asia/Ho_Chi_Minh` sẽ là 09:00 cùng ngày. Với nguồn thời gian chỉ có giờ địa phương và không có offset, **không** gọi `Instant.parse` hay tự gắn `Z`. Phải biết vùng nguồn, giải quyết trường hợp giờ trùng/mất do DST, sau đó mới tạo `Instant`.

Trong xử lý Stream API, khóa nhóm theo ngày nghiệp vụ có thể là:

```java
// Với eventTime là Instant và zoneName do hợp đồng nguồn quy định:
// Map<LocalDate, Long> countByBusinessDate = events.stream()
//     .collect(Collectors.groupingBy(
//         event -> BusinessTime.businessDate(event.eventTime(), zoneName),
//         Collectors.counting()
//     ));
```

Đây là mô hình hóa phép nhóm trên **tập hữu hạn**. Khi nguồn liên tục phát sinh sự kiện, việc chốt tổng theo ngày còn cần watermark/chính sách đến muộn và trạng thái cửa sổ; `java.util.stream.Stream` không cung cấp sẵn những bảo đảm ấy.

## 8. Hậu quả trên các bước xử lý dữ liệu

| Bước pipeline | Câu hỏi ngữ cảnh cần trả lời | Nếu bỏ qua |
|---|---|---|
| **Chuẩn hóa** | Chuỗi số/ngày dùng locale nào? Đổi về đơn vị nào? | Biến `1,234` thành sai độ lớn |
| **Lọc** | Ngưỡng lọc dùng đơn vị gì và cùng thang đo với đầu vào chưa? | Loại nhầm bản ghi, ví dụ `30 °F` so với ngưỡng `20 °C` |
| **Biến đổi** | Công thức có hệ số/độ lệch? Làm tròn ở đâu? | Sai phép đổi nhiệt độ, tỷ lệ hoặc tiền |
| **Gom nhóm** | Mã/khóa có chuẩn hóa nhất quán? Ngày thuộc múi giờ nào? | Tách sai nhóm hoặc gộp hai đối tượng khác nhau |
| **Join** | Hai phía có chung ID, đơn vị và phiên bản tham chiếu không? | Ghép sai giá/mã/trạng thái lịch sử |
| **Tổng hợp** | Các giá trị có cùng đại lượng, đồng tiền và phạm vi hiệu lực? | Tổng hoặc trung bình không có nghĩa |
| **Batch/streaming** | Cấu hình nguồn có thay đổi theo thời gian? Replay dùng phiên bản nào? | Kết quả khác khi chạy lại cùng dữ liệu |
| **Phân tán** | Các nút có cùng locale, dữ liệu tham chiếu, quy tắc chuẩn hóa? | Cùng bản ghi cho kết quả khác ở các phân vùng |

Đặc biệt với **join và group**, nên chuyển các khóa về dạng chuẩn **trước khi phân vùng dữ liệu**. Nếu một phía dùng `customerId="abc"`, phía kia dùng `"ABC"` thì chỉ uppercase khi so sánh ở một số node có thể khiến dữ liệu bị chia sang các partition khác nhau. Tuy nhiên việc coi `abc` và `ABC` là cùng ID phải do **hợp đồng định danh** quy định.

Khi xử lý phân tán, các nút cần cùng phiên bản schema, quy tắc thời gian, bảng mapping và tỷ giá tương ứng. Thay đổi bảng tham chiếu giữa chừng mà không có version có thể khiến một lô hoặc cửa sổ chứa hai cách diễn giải khác nhau. Kết quả aggregate nên ghi dấu phiên bản dữ liệu tham chiếu hoặc mốc hiệu lực nếu điều đó ảnh hưởng khả năng đối soát.

## 9. Mẫu hợp đồng dữ liệu có thể áp dụng

Ví dụ một pipeline thống kê quãng đường giao hàng nhận số đo từ các nhà vận chuyển:

| Thuộc tính | Hợp đồng minh họa |
|---|---|
| `sourceId` | Định danh hệ thống phát sinh, không rỗng |
| `measurementId` | ID duy nhất theo nguồn, dùng phát hiện dữ liệu gửi lại |
| `rawDistance` | Chuỗi thập phân, parse theo `sourceLocale` đã khai báo |
| `sourceLocale` | Thẻ BCP 47 trong danh sách hỗ trợ; không suy từ nội dung chuỗi |
| `sourceUnit` | Chỉ cho phép `m`/`km`; đơn vị chưa hỗ trợ phải báo lỗi |
| `distanceMeters` | `BigDecimal`, không âm, tính từ số và đơn vị nguồn |
| `eventTime` | Thời điểm có offset hoặc UTC, chuẩn hóa về `Instant` |
| `businessZone` | Múi giờ IANA do hợp đồng nghiệp vụ xác định cho ngày giao hàng |
| `schemaVersion` | Bắt buộc để áp dụng quy tắc parse và mapping đúng phiên bản |
| Kết quả tổng hợp | Cộng `distanceMeters` theo khóa đối tượng, ngày nghiệp vụ đã xác định |
| Lỗi dữ liệu | Quarantine kèm `sourceId`, ID, trường lỗi, lý do; không thay số lỗi bằng 0 |
| Replay | Dùng lại quy tắc/schema tham chiếu tương thích; không đếm trùng theo ID |

Một sự kiện bị từ chối vì đơn vị không xác định nên có cách **xử lý nghiệp vụ được phê duyệt**: nguồn sửa lại bản ghi, chờ bảng mapping, hoặc loại khỏi thống kê và báo số lượng bị loại. Không được âm thầm bỏ đơn vị rồi tiếp tục cộng.

## 10. Cách kiểm chứng mô hình và phép xử lý

Một bộ kiểm thử tốt cần tạo dữ liệu có cùng độ lớn nhưng **khác biểu diễn**, và dữ liệu có cùng biểu diễn nhưng **khác ý nghĩa**.

| Phép thử | Dữ liệu minh họa | Kết quả kỳ vọng |
|---|---|---|
| Locale | `1,234.50` en-US và `1.234,50` de-DE | Parse ra cùng số 1234,50 |
| Nhập mơ hồ | `1,234` không có locale | Từ chối/yêu cầu metadata; không tự đoán |
| Đơn vị tương thích | `1500 m` và `1.5 km` | Chuẩn hóa bằng nhau |
| Thứ nguyên | `2 kg` + `3 m` | Báo lỗi phép cộng không hợp lệ |
| Thang nhiệt độ | `0 °C` và `32 °F` | Quy đổi ra cùng nhiệt độ tuyệt đối |
| Tỷ lệ | `12.5%` với kiểu `percent` | Chuẩn nội bộ 0,125 nếu hợp đồng dùng miền 0..1 |
| Thời gian | `09:00+07:00` và `02:00Z` cùng ngày | Cùng `Instant` |
| Ngày kinh doanh | Event gần ranh giới UTC ở hai vùng | Ngày được tính theo `businessZone` đã công bố |
| Unicode | Chuỗi dựng sẵn và dạng tổ hợp tương đương | So sánh đúng theo normalization đã chọn |
| Join giá lịch sử | Cùng SKU, giá thay đổi theo ngày | Lấy bản ghi giá đúng thời điểm có hiệu lực |
| Replay | Chạy lại cùng nguồn với cùng phiên bản schema/tham chiếu | Kết quả ổn định, không cộng trùng |
| Sai dữ liệu | Chuỗi số thừa ký tự, unit lạ, locale thiếu | Phát hiện lỗi, lưu lý do và đo tỷ lệ lỗi |

Các phép kiểm chứng phải thực hiện cả ở **ranh giới** (giờ cuối ngày, sát đầu cửa sổ, số rất lớn, số có nhiều chữ số thập phân, chuỗi Unicode tổ hợp). Khi đổi thư viện parse hoặc phiên bản JDK, nên chạy lại các test locale vì dữ liệu locale/CLDR và hành vi định dạng có thể thay đổi theo môi trường.

### Câu hỏi tự kiểm tra

1. Vì sao `1500` và `1.5` có thể chỉ cùng một khoảng cách, nhưng cộng trực tiếp hai số đó là sai?
2. Hợp đồng cần những trường nào để hiểu đúng chuỗi `1.234,50` và chuyển sang `BigDecimal`?
3. Lý do gì khiến tổng `100 USD + 100 VND` không có ý nghĩa nếu chưa xác định đồng tiền đích và tỷ giá?
4. Khi nào nên dùng `Instant`, khi nào nên dùng `LocalDate` cho trường ngày trong dữ liệu nghiệp vụ?
5. Tại sao join bảng giá theo `productId` không đủ nếu bảng giá thay đổi theo thời gian?
6. Có nên bỏ dấu tiếng Việt hoặc viết hoa mọi tên khách hàng để “chữa” lỗi join không? Điều kiện nào cho phép chuẩn hóa khóa?
7. Nếu hai worker trên các máy khác nhau diễn giải locale hoặc tỷ giá khác nhau, kết quả tổng hợp có thể sai theo cách nào?

**Nguyên tắc cốt lõi:** chỉ xử lý số sau khi đã biết số đó **đo cái gì**, **bằng đơn vị nào**, **được viết theo quy ước nào** và **có hiệu lực trong bối cảnh nào**. Khi mô hình ghi rõ những điều này, pipeline mới có thể lọc, chuyển đổi, join và tổng hợp nhất quán, đồng thời tái chạy và giải thích kết quả.
