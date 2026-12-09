# Bảo toàn ý nghĩa khi thay đổi đơn vị đo hoặc quy tắc thời gian

## 1. Vì sao thay đổi đơn vị hoặc quy tắc thời gian có thể làm sai dữ liệu?

Một tệp dữ liệu không chỉ lưu byte; nó lưu ý nghĩa mà ứng dụng gán cho những byte đó. Giá trị số 12 có thể là 12 mét, 12 feet, 12 độ C hoặc 12 giờ. Chuỗi thời gian 09:00 có thể là giờ địa phương ở một thành phố, một thời điểm UTC hoặc thời điểm theo lịch làm việc của doanh nghiệp.

Nếu schema chỉ lưu số hoặc chuỗi mà không lưu đơn vị, múi giờ và quy tắc diễn giải, phiên bản ứng dụng mới có thể đọc cùng byte nhưng hiểu thành một giá trị khác.

Ví dụ:

- Phiên bản cũ ghi 5 theo đơn vị mile; phiên bản mới hiểu trường đó là kilometer.
- Hệ thống trước đây lưu giờ địa phương mà không có ZoneId; sau khi chuyển máy chủ, cùng chuỗi giờ được diễn giải theo múi giờ khác.
- Quy tắc tính ngày làm việc đổi từ 00:00 sang 04:00; các giao dịch gần ranh giới ngày có thể chuyển sang ngày nghiệp vụ khác.
- Một thư viện cập nhật timezone database khiến lịch chạy trong tương lai được quy đổi sang Instant khác.

**Data versioning** phải bảo toàn ý nghĩa dữ liệu qua các lần thay đổi schema, đơn vị, múi giờ và quy tắc nghiệp vụ. Mục tiêu là biết dữ liệu được ghi theo cách hiểu nào, chuyển đổi có chủ đích và có thể giải thích lại kết quả cũ.

## 2. Phân biệt phiên bản định dạng và phiên bản ý nghĩa

Một hệ thống nên phân biệt ít nhất hai loại version:

| Loại version | Mô tả | Ví dụ |
| --- | --- | --- |
| Format/schema version | Cách byte và trường được bố trí trong tệp | Thêm trường unitCode hoặc đổi encoding |
| Semantic policy version | Cách diễn giải giá trị và quy tắc tính toán | Đổi đơn vị mặc định, múi giờ hoặc giờ chốt ngày |

Đổi tên trường hoặc thêm trường nullable có thể chỉ là thay đổi schema. Đổi cách hiểu một số từ mile sang kilometer là thay đổi ý nghĩa. Đổi lịch làm việc từ UTC sang giờ địa phương cũng là thay đổi ý nghĩa, ngay cả khi kiểu dữ liệu vẫn là chuỗi.

Không nên tăng schema version rồi mặc định rằng mọi khác biệt ngữ nghĩa đã được xử lý. Metadata cần chỉ rõ cả format version lẫn semantic policy version khi hai thứ có thể thay đổi độc lập.

## 3. Luôn lưu đơn vị cùng giá trị đo

Không lưu một số đo dưới dạng số trần nếu ý nghĩa phụ thuộc đơn vị.

Thiết kế mơ hồ:

~~~json
{
  "distance": 12.5
}
~~~

Thiết kế tự mô tả hơn:

~~~json
{
  "value": "12.5",
  "unitCode": "length.mi",
  "dimension": "length",
  "unitDefinitionVersion": 1
}
~~~

Unit code phải ổn định và không phụ thuộc ngôn ngữ hiển thị. Không dùng nhãn giao diện như "dặm", "mile" hoặc "mi" làm khóa nếu nhãn có thể thay đổi theo locale.

Một measurement nên có:

- Giá trị gốc.
- Unit code ổn định.
- Dimension như length, mass, temperature hoặc duration.
- Phiên bản định nghĩa đơn vị nếu conversion rule có thể thay đổi.
- Nguồn và thời điểm đo nếu cần audit.
- Độ chính xác hoặc scale có ý nghĩa với nguồn dữ liệu.

Dimension giúp ngăn lỗi như cộng 5 mét với 3 giây. Unit code xác định cách chuyển giá trị trong cùng dimension.

## 4. Chọn đơn vị chuẩn nhưng vẫn giữ dữ liệu gốc

Một cách phổ biến là chuyển giá trị sang đơn vị chuẩn khi tính toán. Ví dụ chiều dài có thể được chuẩn hóa về meter, khối lượng về kilogram và thời gian trôi qua về nanosecond hoặc second.

Có hai lựa chọn:

**Chỉ lưu giá trị chuẩn**

- Schema và phép tính đơn giản hơn.
- Dễ so sánh các nguồn có đơn vị khác nhau.
- Có thể mất cách biểu diễn ban đầu hoặc độ chính xác gốc nếu làm tròn.

**Lưu cả giá trị nguồn và giá trị chuẩn**

- Giữ được dữ liệu gốc để audit.
- Có thể tái tính giá trị chuẩn khi quy tắc conversion thay đổi.
- Tốn thêm dung lượng và cần kiểm tra hai trường nhất quán.

Ví dụ:

~~~json
{
  "sourceValue": "1.5",
  "sourceUnit": "length.mi",
  "normalizedValue": "2414.016",
  "normalizedUnit": "length.m",
  "conversionPolicyVersion": 1
}
~~~

Nếu lưu cả hai, normalizedValue là dữ liệu dẫn xuất. Cần ghi rõ phiên bản conversion đã tạo ra nó và có thể tái tạo từ sourceValue cùng sourceUnit.

## 5. Độ chính xác và làm tròn khi đổi đơn vị

Không phải phép chuyển đổi nào cũng cho kết quả thập phân hữu hạn. Ví dụ chuyển Fahrenheit sang Celsius có phép chia cho 9; một số giá trị tạo ra phần thập phân lặp vô hạn.

Các nguyên tắc quan trọng:

- Không dùng double cho dữ liệu cần thập phân chính xác về nghiệp vụ nếu có thể dùng BigDecimal.
- Tạo BigDecimal từ chuỗi thập phân, không dùng new BigDecimal(double).
- Giữ độ chính xác trung gian đủ lớn.
- Chỉ làm tròn tại ranh giới đã được quy định.
- Lưu rounding mode và scale nếu chúng ảnh hưởng kết quả đã lưu.
- Không ghi đè giá trị nguồn sau khi làm tròn.

Ví dụ:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

final class DecimalConversion {
    static final MathContext WORKING_CONTEXT =
            new MathContext(34, RoundingMode.HALF_EVEN);

    static BigDecimal milesToMeters(BigDecimal miles) {
        return miles.multiply(
                new BigDecimal("1609.344"),
                WORKING_CONTEXT);
    }

    static BigDecimal fahrenheitToCelsius(BigDecimal fahrenheit) {
        return fahrenheit
                .subtract(new BigDecimal("32"), WORKING_CONTEXT)
                .multiply(new BigDecimal("5"), WORKING_CONTEXT)
                .divide(new BigDecimal("9"), WORKING_CONTEXT);
    }

    static BigDecimal roundForDisplay(BigDecimal value) {
        return value.setScale(2, RoundingMode.HALF_EVEN);
    }
}
~~~

Ví dụ trên dùng MathContext 34 chữ số cho tính toán trung gian và chỉ làm tròn hai chữ số ở bước hiển thị. Nếu nghiệp vụ yêu cầu lưu đến một scale cụ thể, hãy áp dụng scale đó tại đúng bước commit và ghi rõ quy tắc.

## 6. Định nghĩa conversion phải có version

Không nên rải các hệ số chuyển đổi dưới dạng số literal ở nhiều nơi trong ứng dụng. Tập trung chúng trong một registry có version.

Ví dụ registry đơn giản cho chiều dài:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;

enum LengthUnit {
    METER("length.m", "1"),
    KILOMETER("length.km", "1000"),
    MILE("length.mi", "1609.344");

    private final String code;
    private final BigDecimal metersPerUnit;

    LengthUnit(String code, String metersPerUnit) {
        this.code = code;
        this.metersPerUnit = new BigDecimal(metersPerUnit);
    }

    String code() {
        return code;
    }

    BigDecimal metersPerUnit() {
        return metersPerUnit;
    }
}

final class LengthConversions {
    static BigDecimal toMeters(BigDecimal value, LengthUnit source) {
        return value.multiply(source.metersPerUnit());
    }

    static BigDecimal fromMeters(
            BigDecimal meters,
            LengthUnit target,
            MathContext context) {
        return meters.divide(target.metersPerUnit(), context);
    }
}
~~~

Các mã unit như length.mi phải có ý nghĩa bất biến. Nếu định nghĩa một đơn vị thay đổi, hãy tạo code/version mới thay vì sửa hệ số cũ rồi khiến dữ liệu lịch sử bị diễn giải lại.

Ví dụ trên chỉ mô tả chuyển đổi tuyến tính. Không áp dụng cùng một công thức cho mọi đại lượng.

## 7. Đơn vị có offset và quy tắc phụ thuộc ngữ cảnh

Một số phép đổi đơn vị không chỉ nhân với hệ số. Nhiệt độ là ví dụ: đổi Fahrenheit sang Celsius cần trừ 32 rồi nhân 5/9. Không thể dùng một hệ số duy nhất.

Ngoài ra còn có các đơn vị phụ thuộc ngữ cảnh:

- Dung tích có thể phụ thuộc nhiệt độ tham chiếu.
- Tỷ lệ tiêu thụ nhiên liệu có thể dùng L/100 km hoặc km/L; hai đại lượng có quan hệ nghịch đảo.
- Đơn vị tiền tệ cần tỷ giá, nguồn tỷ giá và thời điểm áp dụng.
- Đơn vị nông nghiệp hoặc thương mại có thể khác nhau theo vùng và quy định.

Với các trường hợp này, conversion policy cần ghi cả tham số ngữ cảnh. Không thay đổi quy tắc lịch sử chỉ vì registry hiện tại có giá trị mặc định mới.

Nếu phép đổi là affine, có thể biểu diễn theo dạng base = value × factor + offset. Nếu có điều kiện hoặc tỷ lệ nghịch đảo, dùng converter chuyên biệt và version hóa quy tắc đó.

## 8. Lưu thời điểm tuyệt đối bằng Instant

Một thời điểm tuyệt đối nên được biểu diễn bằng Instant. Instant là điểm trên timeline UTC, không phụ thuộc múi giờ hiển thị.

Trong file format, có thể lưu:

- Epoch second.
- Nano-of-second.

Ví dụ:

~~~java
import java.time.Instant;

final class PersistedInstant {
    final long epochSecond;
    final int nano;

    PersistedInstant(long epochSecond, int nano) {
        if (nano < 0 || nano >= 1_000_000_000) {
            throw new IllegalArgumentException("Nano không hợp lệ");
        }
        this.epochSecond = epochSecond;
        this.nano = nano;
    }

    static PersistedInstant from(Instant instant) {
        return new PersistedInstant(
                instant.getEpochSecond(),
                instant.getNano());
    }

    Instant toInstant() {
        return Instant.ofEpochSecond(epochSecond, nano);
    }
}
~~~

Lưu seconds và nanos tránh mất độ chính xác do ép mọi timestamp thành milliseconds. Nếu định dạng chỉ hỗ trợ milliseconds hoặc microseconds, phải ghi rõ việc cắt hoặc làm tròn phần nhỏ hơn.

Không dùng local date-time để thay thế Instant cho một sự kiện đã xảy ra. LocalDateTime không chứa offset hoặc múi giờ nên không xác định được một thời điểm duy nhất.

## 9. Phân biệt Instant, LocalDate, LocalDateTime, OffsetDateTime và ZonedDateTime

Java Time API có các kiểu khác nhau cho các khái niệm khác nhau:

| Kiểu | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| Instant | Một điểm tuyệt đối trên timeline | Thời điểm sự kiện đã xảy ra |
| LocalDate | Ngày lịch, không có giờ/múi giờ | Ngày sinh, ngày hóa đơn |
| LocalTime | Giờ trong ngày, không có ngày/múi giờ | Giờ mở cửa |
| LocalDateTime | Ngày và giờ trên đồng hồ địa phương | Lịch hẹn trước khi gắn địa điểm |
| OffsetDateTime | Ngày giờ cùng UTC offset cụ thể | Giao tiếp cần giữ offset |
| ZonedDateTime | Ngày giờ, ZoneId và quy tắc múi giờ | Lịch theo vùng địa lý |

Offset như +07:00 không giống ZoneId như Asia/Ho_Chi_Minh. Offset là độ lệch cụ thể tại một thời điểm. ZoneId đại diện vùng có bộ quy tắc thay đổi theo lịch sử và chính sách.

Một chuỗi "2026-12-09T09:00:00+07:00" xác định được Instant. Nhưng nếu cần biết người dùng chọn lịch theo vùng nào và quy tắc tương lai ra sao, cần lưu ZoneId riêng.

## 10. Phân biệt thời lượng và khoảng lịch

Duration và Period không thể thay thế cho nhau:

- Duration biểu diễn lượng thời gian trôi qua, thường tính bằng giây và nano.
- Period biểu diễn khoảng lịch như 1 ngày, 1 tháng hoặc 1 năm.

Một ngày lịch không phải lúc nào cũng bằng 24 giờ. Khi chuyển qua thời điểm đổi giờ mùa hè ở một số vùng, một ngày trên đồng hồ có thể dài 23 hoặc 25 giờ.

Ví dụ:

~~~java
import java.time.Duration;
import java.time.Period;
import java.time.ZonedDateTime;

ZonedDateTime start = ZonedDateTime.parse(
        "2026-03-28T12:00:00+01:00[Europe/Paris]");

ZonedDateTime after24Hours = start.plus(Duration.ofHours(24));
ZonedDateTime sameLocalTimeTomorrow = start.plus(Period.ofDays(1));
~~~

Hai kết quả có thể khác nhau vì Duration cộng 24 giờ trên timeline, còn Period cộng một ngày lịch theo quy tắc múi giờ.

Khi schema có trường "retentionDays", cần xác định đó là 30 × 24 giờ hay 30 ngày lịch theo múi giờ nghiệp vụ. Tên trường đơn lẻ không đủ để quyết định.

## 11. Lưu lịch địa phương cùng ZoneId

Một lịch hẹn như "09:00 ngày 15 tháng 4 tại Paris" là ý định theo đồng hồ địa phương. Nếu chỉ chuyển nó thành UTC rồi bỏ LocalDateTime và ZoneId, ứng dụng có thể mất khả năng giải thích lịch đã được người dùng đặt theo quy tắc nào.

Với lịch tương lai, nên lưu:

- LocalDateTime người dùng đã chọn.
- ZoneId của địa điểm hoặc nghiệp vụ.
- Chính sách xử lý giờ không tồn tại khi đồng hồ nhảy tới.
- Chính sách xử lý giờ bị lặp khi đồng hồ lùi lại.
- Instant và offset đã được resolve nếu lịch đã được xác nhận.
- Phiên bản chính sách thời gian hoặc timezone database nếu cần tái lập quyết định.

Với sự kiện đã xảy ra, Instant là dữ liệu chính để xác định thời điểm. Có thể lưu thêm LocalDateTime, ZoneId và offset gốc làm provenance.

## 12. Giờ không tồn tại và giờ bị lặp khi đổi DST

Ở vùng có daylight saving time, đồng hồ có thể nhảy tiến hoặc lùi:

- **Gap:** một khoảng giờ địa phương không tồn tại vì đồng hồ nhảy tiến.
- **Overlap:** một khoảng giờ địa phương xuất hiện hai lần vì đồng hồ lùi.

Ví dụ một lịch địa phương 02:30 có thể không tồn tại vào ngày chuyển sang giờ mùa hè. Một lịch 02:30 khác có thể ánh xạ tới hai Instant khác nhau vào ngày chuyển về giờ chuẩn.

Ứng dụng phải có policy rõ ràng:

| Tình huống | Các lựa chọn |
| --- | --- |
| Gap | Từ chối, chuyển tới giờ hợp lệ kế tiếp hoặc dịch cả khoảng gap |
| Overlap | Chọn Instant sớm hơn, Instant muộn hơn hoặc yêu cầu người dùng chọn |
| ZoneId không hợp lệ | Từ chối và yêu cầu dữ liệu hợp lệ |
| Quy tắc vùng thay đổi | Giữ Instant đã xác nhận hoặc tính lại lịch tương lai theo policy |

Không dựa vào mặc định ngầm của thư viện nếu nghiệp vụ cần quyết định có thể kiểm toán.

## 13. Resolve LocalDateTime một cách tường minh trong Java

ZoneRules cho biết một LocalDateTime có bao nhiêu offset hợp lệ. Ví dụ sau minh họa policy cho gap và overlap:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;
import java.util.List;

enum GapPolicy {
    REJECT,
    SHIFT_FORWARD_BY_GAP
}

enum OverlapPolicy {
    REJECT,
    EARLIER_INSTANT,
    LATER_INSTANT
}

final class LocalTimeResolver {
    static Instant resolve(
            LocalDateTime local,
            ZoneId zone,
            GapPolicy gapPolicy,
            OverlapPolicy overlapPolicy) {

        ZoneRules rules = zone.getRules();
        List<ZoneOffset> offsets = rules.getValidOffsets(local);

        if (offsets.size() == 1) {
            return local.toInstant(offsets.get(0));
        }

        if (offsets.isEmpty()) {
            ZoneOffsetTransition transition = rules.getTransition(local);

            if (gapPolicy == GapPolicy.REJECT || transition == null) {
                throw new IllegalArgumentException(
                        "Local time nằm trong khoảng không tồn tại");
            }

            LocalDateTime shifted = local.plus(transition.getDuration());
            return shifted.toInstant(transition.getOffsetAfter());
        }

        if (overlapPolicy == OverlapPolicy.REJECT) {
            throw new IllegalArgumentException(
                    "Local time bị lặp; cần chọn một Instant");
        }

        Instant first = local.toInstant(offsets.get(0));
        Instant second = local.toInstant(offsets.get(1));

        Instant earlier = first.isBefore(second) ? first : second;
        Instant later = first.isAfter(second) ? first : second;

        return overlapPolicy == OverlapPolicy.EARLIER_INSTANT
                ? earlier
                : later;
    }
}
~~~

Khi dùng resolver, hãy lưu cả local time ban đầu, ZoneId, policy đã chọn và Instant kết quả. Nếu gap policy dịch giờ, nên lưu thêm local time sau khi dịch để có thể giải thích quyết định.

Ví dụ là một policy mẫu. Ứng dụng thực tế cần kiểm tra input, lưu offset đã chọn và version policy cùng record.

## 14. Timezone database có thể thay đổi

ZoneId dựa trên timezone database (tzdb). Cơ quan quản lý có thể thay đổi giờ pháp định, ngày bắt đầu/kết thúc DST hoặc offset lịch sử. Khi JDK được cập nhật, cùng một ZoneId và LocalDateTime trong tương lai có thể được resolve thành Instant khác.

Cần phân biệt:

- Sự kiện đã xảy ra: Instant đã ghi là sự thật lịch sử; cập nhật tzdb không được âm thầm thay đổi nó.
- Lịch tương lai đã xác nhận theo Instant: giữ Instant nếu hợp đồng nói thời điểm đã cố định.
- Lịch tương lai theo giờ địa phương: có thể cần resolve lại theo quy tắc mới nếu nghiệp vụ muốn giữ giờ địa phương.
- Lịch định kỳ: phải xác định mỗi lần chạy dùng tzdb hiện hành hay giữ bộ quy tắc đã được chốt.

Nếu cần tái lập quyết định, lưu tzdb version hoặc metadata phiên bản runtime/rule set. Java có thể truy xuất phiên bản provider qua ZoneRulesProvider.getVersions(zoneId). Không phải mọi provider đều dùng cùng cách đặt version; lưu cả ZoneId và kết quả resolve vẫn quan trọng.

## 15. Quy tắc thời gian nghiệp vụ cần version riêng

Không phải mọi thay đổi thời gian đều đến từ DST. Ứng dụng có thể thay đổi:

- Múi giờ mặc định của cửa hàng hoặc chi nhánh.
- Giờ chốt ngày nghiệp vụ từ 00:00 sang 04:00.
- Ngày đầu tuần từ Chủ nhật sang Thứ Hai.
- Lịch ngày nghỉ và ngày làm việc.
- Quy tắc tính kỳ thanh toán hoặc hạn nộp.
- Cách làm tròn thời gian tính phí.
- Quy tắc xử lý lịch rơi vào ngày nghỉ.

Những quy tắc này nên có policy ID/version. Một giao dịch cần được diễn giải bằng policy áp dụng tại thời điểm xử lý, không phải mặc định mới nhất của ứng dụng.

Ví dụ metadata:

~~~json
{
  "eventInstant": "2026-12-09T02:15:00Z",
  "businessZone": "Asia/Ho_Chi_Minh",
  "businessDate": "2026-12-09",
  "cutoffPolicyVersion": 3,
  "calendarVersion": "vn-holiday-2026-r2"
}
~~~

Nếu giờ chốt ngày thay đổi, giữ businessDate đã xác định cùng policy version cũ. Không tính lại toàn bộ lịch sử bằng policy mới trừ khi có một migration nghiệp vụ được phê duyệt.

## 16. Không nhầm đổi đơn vị thời gian với đổi quy tắc thời gian

Một thay đổi từ milliseconds sang microseconds là thay đổi biểu diễn. Một thay đổi từ UTC sang giờ địa phương là thay đổi cách diễn giải. Một thay đổi từ 24 giờ sang một ngày lịch là thay đổi semantics.

Ví dụ:

| Trường hợp | Loại thay đổi | Điều cần làm |
| --- | --- | --- |
| Epoch milliseconds sang seconds+nanos | Representation | Chuyển đổi chính xác, kiểm tra overflow/precision |
| LocalDateTime thiếu ZoneId được bổ sung ZoneId | Semantic assumption | Xác định vùng đúng từ nguồn đáng tin cậy |
| UTC timestamp đổi sang local display | Presentation | Giữ Instant, chỉ đổi cách hiển thị |
| Retention 30 × 24h đổi thành 30 ngày lịch | Semantic policy | Version policy và xác định hiệu lực |
| Business day cutoff đổi | Business semantics | Giữ policy version cho lịch sử hoặc migrate có kiểm soát |

Không tự thêm múi giờ hiện tại của máy chủ vào dữ liệu cũ thiếu ZoneId. Đó là suy đoán, có thể làm dịch chuyển hàng loạt sự kiện.

## 17. Thiết kế schema để lưu ý nghĩa lâu dài

Một record có thể lưu measurement và time provenance như sau:

~~~json
{
  "schemaVersion": 4,
  "semanticPolicyVersion": 2,
  "measurement": {
    "sourceValue": "1.5",
    "sourceUnit": "length.mi",
    "unitDefinitionVersion": 1,
    "normalizedValue": "2414.016",
    "normalizedUnit": "length.m"
  },
  "occurredAt": {
    "epochSecond": 1796782500,
    "nano": 0,
    "sourceLocalDateTime": "2026-12-09T09:15:00",
    "zoneId": "Asia/Ho_Chi_Minh",
    "resolvedOffset": "+07:00",
    "timePolicyVersion": 2
  }
}
~~~

Các trường trong ví dụ chỉ minh họa cấu trúc. Trong định dạng thực tế, cần quy định:

- Trường nào bắt buộc.
- Trường nào có thể thiếu ở version cũ.
- Giá trị null khác gì với unknown.
- Unit code và ZoneId được validate thế nào.
- Số thập phân được mã hóa dạng text hay decimal binary.
- Timestamp dùng seconds+nanos hay một precision khác.
- Version nào chịu trách nhiệm cho mỗi conversion rule.

Nếu không biết đơn vị gốc, hãy biểu diễn rõ trạng thái unknown hoặc reject record theo nghiệp vụ. Không gán một unit mặc định chỉ để code có thể tiếp tục.

## 18. Lập kế hoạch migration khi thay đổi unit hoặc time policy

Migration cần được chuẩn bị trước khi ghi dữ liệu mới theo semantics mới.

Quy trình:

1. Inventory các schema version và semantic policy version đang tồn tại.
2. Xác định nguồn dữ liệu gốc, unit code, timezone và policy cũ.
3. Phân loại thay đổi là representation-only hay semantic.
4. Định nghĩa phép chuyển đổi, precision, rounding và cách xử lý giá trị không xác định.
5. Tạo backup/snapshot có thể restore.
6. Đọc dữ liệu bằng reader tương thích với version cũ.
7. Chuyển đổi sang generation mới, giữ source value và provenance cần thiết.
8. Xác minh số lượng record, sequence, checksum, tổng hợp và invariant nghiệp vụ.
9. Ghi migration manifest gồm source/target version, mapping version, counts và digest.
10. Force output, publish generation mới bằng manifest/pointer nguyên tử.
11. Giữ generation cũ trong thời gian rollback/fallback.
12. Chỉ xóa dữ liệu cũ khi retention policy cho phép.

Không chỉnh sửa trực tiếp file đang là nguồn duy nhất. Dùng generation mới để nếu migration dừng giữa chừng, dữ liệu cũ vẫn có thể phục hồi.

## 19. Migration representation và migration semantics khác nhau

**Representation migration** đổi cách mã hóa nhưng giữ cùng giá trị:

- Epoch milliseconds thành epoch seconds + nanos.
- Đổi tên field nhưng giữ nguyên unit.
- Chuyển số thập phân text sang decimal binary với cùng precision.
- Thêm schema envelope hoặc checksum.

**Semantic migration** thay đổi cách hiểu hoặc tính toán:

- Mặc định unit thay đổi.
- Dữ liệu thiếu ZoneId được gán một vùng.
- Retention đổi từ elapsed duration sang calendar period.
- Business date được tính lại theo giờ cutoff mới.

Representation migration thường có thể kiểm tra bằng round-trip và equality ở độ chính xác quy định. Semantic migration cần quy tắc nghiệp vụ, quyết định cho dữ liệu lịch sử và khả năng giải thích kết quả trước/sau.

Không gộp hai loại vào một script không có báo cáo. Migration manifest nên ghi rõ loại migration và policy version đã áp dụng.

## 20. Tính idempotent và có thể rollback migration

Migration có thể bị dừng bởi process crash hoặc hết dung lượng. Vì vậy nó phải có khả năng chạy lại mà không chuyển đổi dữ liệu hai lần.

Các nguyên tắc:

- Mỗi migration có ID duy nhất.
- Output dùng generation ID duy nhất.
- Manifest ghi source generation, target generation và migration ID.
- Chỉ công bố output sau khi toàn bộ dữ liệu được xác minh.
- Khi retry, kiểm tra output đã hoàn tất hay còn là orphan.
- Không nhân lại conversion trên normalized value nếu source value đã được chuyển đổi.
- Giữ source generation cho đến khi rollback window kết thúc.

Ví dụ không an toàn: lần chạy đầu chuyển mile sang meter và ghi đè trường value; lần chạy thứ hai đọc meter nhưng lại coi là mile rồi nhân 1609.344 lần nữa.

Cách an toàn là giữ sourceValue/sourceUnit hoặc ghi migration marker và chỉ chuyển từ đúng source version.

## 21. Đọc tương thích trong giai đoạn chuyển đổi

Khi triển khai rolling upgrade, có thể tồn tại reader và writer ở nhiều version cùng lúc. Cần xác định ma trận tương thích:

| Reader | Data version cũ | Data version mới |
| --- | --- | --- |
| Reader cũ | Đọc được | Chỉ đọc nếu format tương thích ngược |
| Reader mới | Đọc qua legacy adapter | Đọc trực tiếp |
| Writer cũ | Có thể tiếp tục ghi theo policy cũ | Không nên ghi nếu không hiểu version mới |
| Writer mới | Chỉ ghi cũ nếu có chế độ tương thích rõ | Ghi version mới |

Không cho writer cũ ghi vào tệp đã chuyển version nếu nó có thể bỏ qua unit/time policy mới và làm mất metadata. Có thể dùng giai đoạn expand-contract:

1. Triển khai reader mới hiểu cả format cũ và mới.
2. Nâng writer để ghi format mới.
3. Chuyển đổi dữ liệu cũ.
4. Xác minh không còn reader/writer cũ.
5. Sau cùng mới bỏ hỗ trợ format cũ.

## 22. Bảo toàn dữ liệu lịch sử và khả năng audit

Không phải mọi dữ liệu lịch sử đều nên được chuẩn hóa lại. Với dữ liệu có ý nghĩa pháp lý, tài chính hoặc vận hành, nên giữ:

- Giá trị gốc đúng như nguồn gửi.
- Unit code hoặc timezone gốc.
- Instant đã resolve nếu có.
- Policy version và conversion version.
- Thời điểm migration và migration ID.
- Giá trị dẫn xuất sau chuyển đổi.
- Nguồn dữ liệu và bằng chứng kiểm tra.

Khi cần sửa semantics lịch sử, tạo một bản ghi điều chỉnh hoặc generation mới có liên kết tới dữ liệu gốc. Không âm thầm thay byte cũ rồi làm mất khả năng giải thích tại sao báo cáo trước đây khác báo cáo hiện tại.

## 23. Kiểm thử thay đổi đơn vị và quy tắc thời gian

| Tình huống | Điều cần xác minh |
| --- | --- |
| Chuyển meter ↔ kilometer | Giá trị round-trip trong tolerance đã định |
| Chuyển mile sang meter | Dùng đúng unit definition version |
| Chuyển Fahrenheit sang Celsius | Áp dụng offset và factor đúng |
| Giá trị thập phân lặp | Rounding mode và scale nhất quán |
| Giá trị rất lớn/nhỏ | Không overflow hoặc mất precision âm thầm |
| Unit code không biết | Reject hoặc quarantine, không dùng default |
| LocalDateTime trong DST gap | Áp dụng gap policy đã lưu |
| LocalDateTime trong DST overlap | Chọn đúng occurrence hoặc reject |
| ZoneRules/tzdb thay đổi | Sự kiện đã xảy ra giữ Instant |
| Lịch tương lai theo local time | Re-resolve theo policy đã chọn |
| Duration so với Period | Kết quả đúng với elapsed time/calendar semantics |
| Business cutoff thay đổi | Lịch sử giữ policy version cũ |
| Crash giữa migration | Generation cũ vẫn đọc được |
| Retry migration | Không chuyển đổi hai lần |
| Reader cũ gặp version mới | Từ chối an toàn hoặc dùng compatibility path |
| Restore generation trước | Có thể replay và giải thích policy cũ |

Nên có golden test fixtures cho từng schema và semantic policy version. Lưu input, output kỳ vọng, unit code, ZoneId và policy version để kiểm tra hành vi sau nâng cấp JDK hoặc thư viện.

## 24. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Lưu số đo không có unit | Không thể biết giá trị đại diện điều gì | Lưu unit code và dimension |
| Dùng nhãn hiển thị làm unit ID | Đổi locale làm hỏng mapping | Dùng code ổn định |
| Sửa hệ số unit cũ tại chỗ | Dữ liệu lịch sử bị hiểu khác | Version hóa định nghĩa |
| Dùng double cho phép tính cần decimal chính xác | Sai số nhị phân tích lũy | BigDecimal và rounding policy |
| Chỉ lưu giá trị đã làm tròn | Mất dữ liệu gốc | Giữ source value khi cần audit |
| Lưu LocalDateTime như một instant | Không xác định được thời điểm | Lưu Instant hoặc kèm ZoneId/offset |
| Lưu offset nhưng bỏ ZoneId | Mất quy tắc vùng cho lịch tương lai | Giữ ZoneId nếu ý định gắn với vùng |
| Coi một ngày luôn bằng 24 giờ | Sai qua DST hoặc lịch địa phương | Phân biệt Duration và Period |
| Dùng tzdb mới để sửa lịch sử | Thay đổi thời điểm đã xảy ra | Giữ Instant đã commit |
| Gán timezone máy chủ cho dữ liệu cũ | Dịch chuyển dữ liệu theo suy đoán | Xác minh nguồn hoặc đánh dấu unknown |
| Migration ghi đè file nguồn | Crash có thể mất dữ liệu duy nhất | Generation mới, force và publish |
| Chạy lại migration không idempotent | Nhân conversion nhiều lần | Migration ID và source version |
| Writer cũ bỏ unit/time metadata | Mất ý nghĩa khi rolling upgrade | Compatibility gate |

## 25. Quy trình ghi và đọc dữ liệu có version

Một luồng ghi có thể thực hiện:

~~~text
Nhận giá trị nguồn
       |
       v
Validate dimension + unit/ZoneId
       |
       v
Gắn schemaVersion + semanticPolicyVersion
       |
       v
Giữ source value và provenance
       |
       v
Tính normalized value theo conversion version
       |
       v
Serialize record + checksum
       |
       v
Append và force theo commit policy
       |
       v
ACK caller
~~~

Khi đọc:

1. Đọc format version và xác minh checksum/framing.
2. Chọn decoder tương ứng với schema version.
3. Đọc unit code, ZoneId và semantic policy version.
4. Chọn converter/rule set đúng version.
5. Chỉ chuẩn hóa sau khi metadata đã được xác minh.
6. Không thay đổi giá trị lịch sử trong quá trình đọc.
7. Nếu version không được hỗ trợ, từ chối hoặc quarantine thay vì đoán.

Khi migration:

1. Đọc generation nguồn bất biến.
2. Chuyển đổi bằng mapping version đã xác định.
3. Ghi generation đích vào tệp/thư mục tạm.
4. Force và xác minh checksum, sequence và invariant.
5. Publish manifest/pointer.
6. Giữ generation nguồn theo rollback policy.

## 26. Checklist trước khi triển khai

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Mỗi giá trị đo có unit code không? | Có code ổn định và dimension |
| Định nghĩa unit có version không? | Không sửa semantics lịch sử |
| Có giữ giá trị nguồn không? | Có khi cần audit/recompute |
| Conversion có quy tắc precision không? | MathContext, scale và rounding mode rõ |
| Có xử lý unit affine/contextual không? | Không dùng factor tuyến tính sai chỗ |
| Thời điểm sự kiện dùng kiểu gì? | Instant cho điểm tuyệt đối |
| Lịch địa phương có ZoneId không? | Có zone và gap/overlap policy |
| Duration và Period có phân biệt không? | Đúng elapsed/calendar semantics |
| Có version cho business time policy không? | Lịch sử tái lập được |
| Tzdb thay đổi được xử lý thế nào? | Quy tắc riêng cho sự kiện và lịch tương lai |
| Schema version tách semantic version chưa? | Hai loại thay đổi độc lập |
| Migration có giữ source generation không? | Có rollback/fallback |
| Migration có idempotent không? | Retry không chuyển đổi hai lần |
| Reader/writer cũ tương thích ra sao? | Có expand-contract rõ |
| Đã có golden fixtures chưa? | Test qua nhiều version và timezone |

Bảo toàn ý nghĩa dữ liệu đòi hỏi lưu cả giá trị lẫn ngữ cảnh tạo ra giá trị đó. Với số đo, ngữ cảnh gồm unit code, dimension, precision và conversion version. Với thời gian, ngữ cảnh gồm Instant hoặc LocalDateTime cùng ZoneId, offset và policy áp dụng. Khi tách format version khỏi semantic policy version, giữ dữ liệu nguồn và migration theo generation bất biến, ứng dụng có thể thay đổi schema, đơn vị và quy tắc thời gian mà vẫn giải thích được dữ liệu lịch sử và phục hồi an toàn.
