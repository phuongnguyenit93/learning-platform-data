# Bảo toàn số thập phân, ngày giờ và định danh dài

Một bản ghi lưu trong tệp có thể trông hoàn toàn hợp lệ nhưng vẫn làm thay đổi ý nghĩa dữ liệu khi được ghi, đọc hoặc trao đổi giữa các hệ thống. Số tiền có thể lệch do dùng số dấu phẩy động; thời điểm có thể bị dịch giờ khi mất múi giờ; mã định danh dài có thể bị làm tròn khi đi qua bộ phân tích JSON dùng số IEEE 754.

Để lưu trữ bền vững, ứng dụng Java cần xác định cách biểu diễn cho từng loại giá trị, quy định độ chính xác và đơn vị, rồi kiểm tra rằng quá trình tuần tự hóa và phân tích ngược giữ nguyên ý nghĩa. Bài này tập trung vào ba nhóm dễ bị biến đổi: số thập phân, ngày giờ và định danh dài.

## 1. Vì sao biểu diễn dữ liệu quan trọng?

Một đối tượng Java trong bộ nhớ có kiểu dữ liệu và quy tắc tính toán cụ thể. Khi ghi đối tượng thành JSON, CSV hoặc định dạng nhị phân, ứng dụng phải chuyển từng trường thành một biểu diễn có thể lưu trữ. Khi đọc lại, chương trình diễn giải biểu diễn đó thành kiểu Java.

~~~mermaid
flowchart LR
    A["Đối tượng Java"] --> B["Tuần tự hóa"]
    B --> C["Byte trong tệp"]
    C --> D["Phân tích / giải mã"]
    D --> E["Đối tượng Java mới"]
    E --> F["Kiểm tra giá trị và ý nghĩa"]
~~~

Một phép round-trip đúng cần giữ các đặc tính mà nghiệp vụ yêu cầu:

- Giá trị thập phân không bị đổi do làm tròn ngoài ý muốn.
- Số chữ số thập phân có ý nghĩa được giữ nếu hợp đồng dữ liệu yêu cầu.
- Thời điểm đại diện cùng một instant trên dòng thời gian.
- Múi giờ hoặc vùng giờ được giữ nếu nghiệp vụ cần biết bối cảnh địa phương.
- Mã định danh được giữ nguyên từng ký tự, kể cả chữ số 0 ở đầu.
- Giá trị lớn không bị tràn kiểu hoặc mất độ chính xác.

Không có một kiểu Java duy nhất phù hợp cho mọi trường. Hãy chọn kiểu theo ý nghĩa nghiệp vụ, không chỉ theo hình thức dữ liệu đang nhìn thấy.

## 2. Bảo toàn số thập phân với BigDecimal

### Vì sao không dùng double cho số tiền?

Kiểu **float** và **double** dùng biểu diễn dấu phẩy động nhị phân theo chuẩn IEEE 754. Nhiều phân số thập phân hữu hạn không có biểu diễn nhị phân hữu hạn tương ứng. Vì vậy, kết quả tính toán có thể chứa sai số nhỏ:

~~~java
double total = 0.1 + 0.2;
System.out.println(total); // thường in ra 0.30000000000000004
~~~

Sai số này có thể không đáng kể trong phép tính khoa học có dung sai, nhưng rất nguy hiểm nếu giá trị cần khớp chính xác, chẳng hạn tiền, số dư, thuế, tỷ lệ hoặc số đo được quy định theo số chữ số thập phân.

Java cung cấp **BigDecimal** để biểu diễn số thập phân với độ chính xác tùy ý và quy tắc làm tròn được chỉ định rõ. BigDecimal lưu giá trị dựa trên một số nguyên không có dấu phẩy (unscaled value) và một scale. Có thể hình dung giá trị bằng unscaled value nhân với 10 mũ âm scale. Ví dụ, 123.45 có unscaled value là 12345 và scale là 2.

### Tạo BigDecimal đúng cách

Ưu tiên tạo từ chuỗi thập phân hoặc từ một số nguyên đã xác định:

~~~java
import java.math.BigDecimal;

BigDecimal price = new BigDecimal("19.95");
BigDecimal taxRate = new BigDecimal("0.10");

BigDecimal total = price.multiply(BigDecimal.ONE.add(taxRate));

System.out.println(total); // 21.9450
~~~

Không nên dùng trực tiếp constructor nhận **double**:

~~~java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal safe = new BigDecimal("0.1");
BigDecimal alsoSafe = BigDecimal.valueOf(0.1);
~~~

- **new BigDecimal("0.1")** tạo đúng giá trị thập phân mà chuỗi mô tả.
- **BigDecimal.valueOf(0.1)** dùng biểu diễn thập phân chuẩn của giá trị double được chuyển thành chuỗi; thường phù hợp hơn constructor double trực tiếp.
- **new BigDecimal(0.1)** giữ chính xác giá trị nhị phân gần nhất của double, nên kết quả có thể chứa nhiều chữ số bất ngờ.

Khi dữ liệu đến từ tệp, hãy phân tích chuỗi gốc thành BigDecimal thay vì chuyển qua double trước.

### Cộng, trừ, nhân và chia

Các phép cộng, trừ và nhân của BigDecimal không tự làm tròn kết quả. Phép chia có thể tạo ra số thập phân vô hạn, ví dụ 1 chia 3, nên phải quy định scale và **RoundingMode**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("10.00");
BigDecimal divisor = new BigDecimal("3");

BigDecimal share = amount.divide(
    divisor,
    2,
    RoundingMode.HALF_UP
);

System.out.println(share); // 3.33
~~~

Một số chế độ làm tròn thường dùng:

| RoundingMode | Ý nghĩa khái quát |
|---|---|
| **UP** | Làm tròn ra xa số 0 nếu cần bỏ chữ số |
| **DOWN** | Cắt phần dư về phía số 0 |
| **CEILING** | Làm tròn về dương vô cùng |
| **FLOOR** | Làm tròn về âm vô cùng |
| **HALF_UP** | Trường hợp đúng nửa thì làm tròn ra xa số 0 |
| **HALF_DOWN** | Trường hợp đúng nửa thì chọn giá trị gần 0 hơn |
| **HALF_EVEN** | Trường hợp đúng nửa thì chọn chữ số cuối chẵn |
| **UNNECESSARY** | Ném lỗi nếu phép tính cần làm tròn |

Không chọn chế độ làm tròn chỉ vì nó quen thuộc. Quy tắc phải xuất phát từ hợp đồng nghiệp vụ hoặc quy định kế toán, thuế và đo lường liên quan.

### Scale và precision là hai khái niệm khác nhau

- **Scale** là số chữ số ở bên phải dấu thập phân.
- **Precision** là tổng số chữ số có nghĩa trong unscaled value.

Ví dụ:

~~~java
BigDecimal a = new BigDecimal("123.4500");

System.out.println(a.scale());     // 4
System.out.println(a.precision()); // 7
~~~

Scale có thể mang ý nghĩa nghiệp vụ. Giá trị 123.4500 có cùng giá trị số với 123.45, nhưng có thể biểu thị rằng hệ thống nguồn cung cấp độ chính xác đến bốn chữ số thập phân.

Phương thức **equals** xét cả giá trị và scale, trong khi **compareTo** so sánh giá trị số:

~~~java
BigDecimal first = new BigDecimal("1.0");
BigDecimal second = new BigDecimal("1.00");

System.out.println(first.equals(second));         // false
System.out.println(first.compareTo(second) == 0); // true
~~~

Nếu nghiệp vụ chỉ quan tâm giá trị số, dùng **compareTo** để so sánh. Nếu scale là một phần của hợp đồng dữ liệu, hãy kiểm tra và giữ scale có chủ đích.

### Không làm mất scale khi định dạng

**toString()** có thể chọn biểu diễn khoa học cho một số giá trị. Nếu định dạng tệp cần biểu diễn thập phân thông thường, dùng **toPlainString()**:

~~~java
BigDecimal amount = new BigDecimal("12345678901234567890.2300");

String stored = amount.toPlainString();
BigDecimal restored = new BigDecimal(stored);

System.out.println(stored); // 12345678901234567890.2300
System.out.println(restored.scale()); // 4
~~~

Tránh gọi **stripTrailingZeros()** nếu các chữ số 0 cuối có ý nghĩa trong hợp đồng dữ liệu. Phương thức này có thể thay đổi scale và dạng biểu diễn.

## 3. Chọn cách lưu số thập phân trong tệp

Có hai cách phổ biến khi ghi số thập phân vào định dạng văn bản.

### Lưu dưới dạng JSON number

~~~json
{
  "amount": 1250.30,
  "taxRate": 0.08
}
~~~

Đây là cách tự nhiên cho JSON. Tuy nhiên, độ chính xác khi đọc phụ thuộc thư viện và kiểu số mà consumer sử dụng. Nếu parser chuyển mọi số thành double, phần thập phân hoặc số rất lớn có thể không được giữ chính xác. Cần cấu hình parser để dùng BigDecimal hoặc một kiểu số thập phân chính xác.

### Lưu dưới dạng JSON string

~~~json
{
  "amount": "1250.30",
  "taxRate": "0.0800"
}
~~~

Cách này làm rõ rằng ứng dụng cần giữ nguyên chuỗi số thập phân và cho phép bảo toàn scale. Consumer phải biết đây là trường thập phân và phân tích thành BigDecimal. Không được âm thầm thay đổi schema giữa lúc một phiên bản ghi number và phiên bản khác ghi string.

| Cách lưu | Ưu điểm | Điều cần quy định |
|---|---|---|
| JSON number | Tự nhiên với công cụ JSON và dễ đọc như số | Parser phải giữ độ chính xác; cần thống nhất scale và làm tròn |
| JSON string | Giữ chính xác chữ số và scale của biểu diễn | Schema phải khai báo chuỗi là số thập phân; consumer phải phân tích đúng |

Nếu dùng JSON number, hãy kiểm tra thư viện JSON có thể đọc số thập phân trực tiếp thành BigDecimal hay không. Nếu cần trao đổi với nhiều ngôn ngữ hoặc cần giữ scale nguyên văn, chuỗi thập phân thường là lựa chọn dễ kiểm soát hơn.

### Mã Java phân tích và định dạng số

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal parseAmount(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Thiếu giá trị amount");
    }

    return new BigDecimal(text);
}

static String formatAmount(BigDecimal amount) {
    return amount.toPlainString();
}

static BigDecimal amountForCurrency(
        BigDecimal amount,
        int fractionDigits) {
    return amount.setScale(fractionDigits, RoundingMode.UNNECESSARY);
}
~~~

**RoundingMode.UNNECESSARY** khiến chương trình báo lỗi nếu phải loại bỏ chữ số khác 0 để đạt scale yêu cầu; các số 0 ở cuối có thể được bỏ mà không đổi giá trị. Nếu nghiệp vụ cho phép làm tròn, hãy thay bằng chế độ được quy định và thực hiện ở đúng bước nghiệp vụ.

Với tiền tệ, cần lưu cả mã tiền tệ như **USD**, **EUR** hoặc **VND**. Con số 100.00 không tự cho biết đơn vị. Số chữ số lẻ phụ thuộc tiền tệ và quy tắc nghiệp vụ; không giả định mọi loại tiền đều có hai chữ số thập phân.

### Khi nào lưu số nguyên ở đơn vị nhỏ nhất?

Một lựa chọn khác cho tiền là lưu số nguyên theo đơn vị nhỏ nhất, ví dụ cents cho USD:

~~~json
{
  "amountMinor": 125030,
  "currency": "USD"
}
~~~

Với quy tắc hai chữ số lẻ, 125030 cents tương ứng 1250.30 USD. Cách này thuận tiện cho phép cộng trừ số nguyên và tránh sai số dấu phẩy động. Tuy nhiên, ứng dụng phải biết scale theo currency, xử lý các đơn vị tiền có số chữ số lẻ khác nhau và kiểm tra tràn số nguyên. Dùng **Math.addExact** hoặc **Math.multiplyExact** khi cần phát hiện overflow:

~~~java
long nextBalance = Math.addExact(currentBalance, delta);
~~~

Nếu phạm vi giá trị vượt quá long, dùng BigInteger hoặc BigDecimal tùy ý nghĩa dữ liệu.

## 4. Bảo toàn ngày giờ bằng java.time

Ngày giờ không chỉ là một chuỗi số. Cần xác định trường đang mô tả ngày lịch, giờ địa phương, thời điểm tuyệt đối hay thời điểm gắn với một vùng giờ.

Java cung cấp API hiện đại trong gói **java.time**:

| Kiểu | Ý nghĩa | Trường hợp dùng |
|---|---|---|
| **LocalDate** | Ngày lịch, không có giờ hoặc múi giờ | Ngày sinh, ngày hóa đơn, ngày nghỉ |
| **LocalTime** | Giờ trong ngày, không có ngày hoặc múi giờ | Giờ mở cửa, giờ hẹn địa phương |
| **LocalDateTime** | Ngày và giờ địa phương, không có offset hoặc zone | Thời gian trên đồng hồ địa phương khi bối cảnh zone được quản lý riêng |
| **Instant** | Một thời điểm trên dòng thời gian UTC | Thời điểm tạo bản ghi, giao dịch, sự kiện |
| **OffsetDateTime** | Ngày giờ cùng offset UTC cụ thể | Dữ liệu cần giữ offset được gửi từ nguồn |
| **ZonedDateTime** | Ngày giờ cùng vùng giờ và quy tắc của vùng đó | Lịch hẹn hoặc lịch chạy theo vùng như Asia/Ho_Chi_Minh |

Không dùng **LocalDateTime** để đại diện một thời điểm toàn cầu nếu không lưu thêm thông tin múi giờ. Cùng một LocalDateTime có thể tương ứng với các instant khác nhau ở các vùng giờ khác nhau.

### Lưu thời điểm tuyệt đối bằng Instant

Với thời điểm sự kiện, **Instant** thường là lựa chọn phù hợp. Nó biểu diễn số giây và phần nano giây tính từ epoch UTC. Có thể ghi thành chuỗi ISO-8601:

~~~java
import java.time.Instant;

Instant occurredAt = Instant.parse("2026-12-09T03:05:00Z");
String stored = occurredAt.toString();

Instant restored = Instant.parse(stored);

System.out.println(stored); // 2026-12-09T03:05:00Z
System.out.println(occurredAt.equals(restored)); // true
~~~

Dạng JSON tương ứng:

~~~json
{
  "occurredAt": "2026-12-09T03:05:00Z"
}
~~~

Ký tự **Z** biểu thị UTC. Chuỗi ISO-8601 có offset rõ ràng giúp consumer hiểu thời điểm mà không phải đoán múi giờ máy chủ.

### Offset và time zone không giống nhau

Offset như **+07:00** chỉ cho biết chênh lệch so với UTC tại thời điểm đó. Vùng giờ như **Asia/Ho_Chi_Minh** còn đại diện cho bộ quy tắc địa phương do cơ sở dữ liệu múi giờ quản lý.

~~~java
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

OffsetDateTime supplied =
    OffsetDateTime.parse("2026-12-09T10:05:00+07:00");

ZonedDateTime local =
    supplied.atZoneSameInstant(ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(supplied.toInstant().equals(local.toInstant())); // true
~~~

Offset đủ để xác định instant tại thời điểm đó, nhưng không cho biết tên vùng giờ hoặc quy tắc lịch sử. Nếu nghiệp vụ cần tái tạo giờ địa phương theo vùng, hãy lưu cả instant và ZoneId.

Ví dụ bản ghi sự kiện:

~~~json
{
  "occurredAt": "2026-12-09T03:05:00Z",
  "eventZone": "Asia/Ho_Chi_Minh"
}
~~~

Trường **occurredAt** là thời điểm tuyệt đối; **eventZone** giữ bối cảnh địa phương. Đừng lưu riêng chuỗi như **2026-12-09 10:05:00** nếu không có quy ước zone đi kèm.

### Khi nào dùng LocalDate và LocalDateTime?

Ngày hóa đơn có thể là ngày lịch, không phải thời điểm bắt đầu ngày theo UTC:

~~~java
import java.time.LocalDate;
import java.time.LocalDateTime;

LocalDate invoiceDate = LocalDate.parse("2026-12-09");
LocalDateTime appointment =
    LocalDateTime.parse("2026-12-09T10:30:00");
~~~

Dạng lưu:

~~~json
{
  "invoiceDate": "2026-12-09",
  "appointmentLocal": "2026-12-09T10:30:00",
  "appointmentZone": "Asia/Ho_Chi_Minh"
}
~~~

Nếu cần chuyển cuộc hẹn thành instant, kết hợp LocalDateTime với ZoneId theo chính sách rõ ràng. Không gọi **ZoneId.systemDefault()** ở mọi nơi rồi xem đó là dữ liệu gốc; máy chủ có thể chạy ở vùng giờ khác với nơi tổ chức sự kiện.

## 5. Thời gian mùa hè và giờ địa phương không tồn tại hoặc bị lặp

Một số vùng giờ có điều chỉnh giờ mùa hè (DST). Khi đồng hồ chuyển sang giờ mùa hè, một khoảng giờ địa phương có thể không tồn tại. Khi đồng hồ quay lại, một khoảng giờ có thể xuất hiện hai lần.

Vì vậy, một LocalDateTime kết hợp với ZoneId đôi khi cần thêm chính sách để chọn offset đúng. Java có API kiểm tra các offset hợp lệ:

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

LocalDateTime localTime = LocalDateTime.parse("2026-10-25T02:30:00");
ZoneId zone = ZoneId.of("Europe/Paris");

List<ZoneOffset> validOffsets = zone.getRules().getValidOffsets(localTime);

if (validOffsets.isEmpty()) {
    throw new IllegalArgumentException("Giờ địa phương không tồn tại");
}

if (validOffsets.size() > 1) {
    // Có hai offset hợp lệ: nghiệp vụ phải chọn rõ một offset.
}
~~~

Ví dụ dùng một vùng giờ có DST để minh họa quy tắc chung; không phải mọi vùng đều áp dụng DST. Với lịch hẹn, lịch chạy định kỳ hoặc thời hạn pháp lý, cần quyết định rõ cách xử lý giờ bị thiếu hoặc lặp. Không tự chọn offset mà không ghi nhận chính sách.

## 6. Chọn độ chính xác thời gian và đơn vị epoch

Một thời điểm Java **Instant** có độ phân giải đến nano giây. Nhưng định dạng lưu trữ hoặc hệ thống nhận dữ liệu có thể chỉ hỗ trợ mili giây hoặc giây. Nếu giảm độ chính xác, hãy thực hiện có chủ đích:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant precise = Instant.parse("2026-12-09T03:05:00.123456789Z");
Instant milliseconds = precise.truncatedTo(ChronoUnit.MILLIS);

System.out.println(precise);       // .123456789
System.out.println(milliseconds); // .123Z
~~~

**truncatedTo** cắt phần độ chính xác nhỏ hơn đơn vị đã chọn. Nếu yêu cầu làm tròn thay vì cắt, phải xây dựng quy tắc làm tròn riêng và kiểm thử ranh giới.

Nếu lưu thời gian dạng epoch, luôn ghi rõ đơn vị:

| Dạng | Ý nghĩa |
|---|---|
| Epoch seconds | Số giây kể từ 1970-01-01T00:00:00Z |
| Epoch milliseconds | Số mili giây kể từ epoch |
| Epoch microseconds | Số micro giây kể từ epoch |
| Epoch nanoseconds | Số nano giây kể từ epoch |

Không đặt tên trường chung chung như **timestamp** rồi để consumer đoán đơn vị. Dùng tên rõ như **createdAtEpochMillis** hoặc lưu chuỗi ISO-8601.

~~~java
import java.time.Instant;

Instant now = Instant.now();

long epochMillis = now.toEpochMilli();
Instant restored = Instant.ofEpochMilli(epochMillis);
~~~

Epoch milliseconds chỉ giữ độ chính xác đến mili giây. Không thể khôi phục phần nano giây đã bị loại bỏ.

Cần cẩn thận khi lưu epoch nanoseconds vào **long**: số nano giây tính từ epoch sẽ tràn long sau một khoảng thời gian hữu hạn, xấp xỉ vài trăm năm. Nếu cần độ rộng thời gian lớn hoặc độ chính xác cao, lưu epoch seconds và nano adjustment riêng, hoặc dùng chuỗi ISO-8601.

## 7. Bảo toàn định danh dài

Định danh (identifier) dùng để nhận diện một đối tượng, ví dụ mã khách hàng, mã giao dịch, số tài khoản nội bộ, mã sự kiện hoặc ID do hệ thống khác cấp. Một định danh có thể trông giống số nhưng không nhất thiết là đại lượng để cộng, trừ hay so sánh theo giá trị số.

### Giới hạn của long

Java **long** là số nguyên có dấu 64 bit, có miền giá trị từ **-9,223,372,036,854,775,808** đến **9,223,372,036,854,775,807**. Nếu ID là số nguyên thực sự và nằm trong miền đó, có thể lưu bằng long. Nhưng khi trao đổi qua JSON với JavaScript, một vấn đề khác xuất hiện: kiểu **Number** thông thường của JavaScript dùng IEEE 754 double và chỉ biểu diễn chính xác mọi số nguyên trong khoảng từ **-9,007,199,254,740,991** đến **9,007,199,254,740,991**.

Giá trị lớn hơn có thể bị làm tròn. Ví dụ, ID 64 bit có thể bị biến thành một số khác khi consumer parse thành JavaScript Number.

### Lưu ID dài dưới dạng chuỗi

Với JSON liên thông nhiều ngôn ngữ, cách an toàn phổ biến là lưu ID dài dưới dạng chuỗi:

~~~json
{
  "recordId": "9223372036854775807",
  "customerCode": "00004217"
}
~~~

Cách này giữ nguyên mọi chữ số và cả số 0 ở đầu. Consumer không tự động diễn giải định danh thành số dấu phẩy động.

Trong Java:

~~~java
long numericId = Long.parseLong("9223372036854775807");
String storedId = Long.toString(numericId);

String externalCode = "00004217";
~~~

Nếu giá trị vượt miền long, dùng **BigInteger** hoặc giữ nguyên dưới dạng String tùy nghiệp vụ:

~~~java
import java.math.BigInteger;

BigInteger largerId =
    new BigInteger("123456789012345678901234567890");
~~~

Nếu mã là chuỗi do hệ thống ngoài cấp, có thể chứa chữ cái, dấu gạch ngang hoặc số 0 ở đầu, hãy giữ kiểu String từ đầu đến cuối. Không parse rồi format lại thành số vì sẽ làm mất thông tin định danh.

### Định danh không phải số đo

Không nên thực hiện phép cộng hoặc làm tròn trên ID chỉ vì nó gồm chữ số. Ví dụ, **000123** và **123** có thể là hai mã khác nhau trong hệ thống nghiệp vụ. Định danh nên được xem như giá trị opaque: so sánh theo quy tắc của hệ thống cấp mã, không theo ý nghĩa số học trừ khi hợp đồng nói rõ.

Với UUID, lưu dưới dạng chuỗi chuẩn hoặc dạng nhị phân 16 byte theo schema được công bố. Không tự cắt dấu gạch ngang hoặc đổi chữ hoa/thường nếu consumer phụ thuộc vào định dạng chuẩn.



## 8. Ví dụ một bản ghi giữ chính xác cả ba nhóm giá trị

Một bản ghi giao dịch có thể được biểu diễn như sau:

~~~json
{
  "schemaVersion": 1,
  "recordId": "9223372036854775807",
  "amount": "1250.30",
  "currency": "USD",
  "occurredAt": "2026-12-09T03:05:00Z",
  "eventZone": "Asia/Ho_Chi_Minh"
}
~~~

Thiết kế này quy định:

- **schemaVersion** cho biết phiên bản cấu trúc bản ghi.
- **recordId** là chuỗi để tránh mất độ chính xác khi qua JavaScript hoặc hệ thống khác.
- **amount** là chuỗi thập phân để giữ chữ số và scale; Java đọc thành BigDecimal.
- **currency** cho biết đơn vị của số tiền.
- **occurredAt** là instant UTC theo ISO-8601.
- **eventZone** lưu vùng giờ địa phương nếu nghiệp vụ cần tái tạo bối cảnh.

Mã Java mô phỏng việc tạo và đọc lại các trường:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

record TransactionRecord(
    String recordId,
    BigDecimal amount,
    String currency,
    Instant occurredAt,
    String eventZone
) {}

String idText = "9223372036854775807";
String amountText = "1250.30";
String timestampText = "2026-12-09T03:05:00Z";

TransactionRecord record = new TransactionRecord(
    idText,
    new BigDecimal(amountText),
    "USD",
    Instant.parse(timestampText),
    "Asia/Ho_Chi_Minh"
);

String amountForStorage = record.amount().toPlainString();
String timeForStorage = record.occurredAt().toString();
~~~

Ví dụ chỉ minh họa chuyển đổi kiểu dữ liệu. Trong ứng dụng, thư viện JSON sẽ ánh xạ các trường vào record và ghi nội dung tệp. Hãy cấu hình thư viện để không parse amount qua double và không chuyển recordId thành số.

## 9. Khác biệt giữa JSON, CSV và định dạng nhị phân

| Định dạng | Số thập phân | Ngày giờ | Định danh dài |
|---|---|---|---|
| JSON | Number với parser chính xác, hoặc string theo schema | Chuỗi ISO-8601 hoặc epoch có đơn vị rõ | String để tránh giới hạn số của consumer |
| CSV | Trường văn bản; cần schema hoặc quy ước cột | Chuỗi ISO-8601 hoặc epoch có tên cột rõ | String; cần ngăn công cụ bảng tính tự đổi kiểu |
| Binary | Quy định decimal encoding hoặc unscaled integer + scale | Quy định epoch unit, precision và timezone | Quy định long 64-bit, BigInteger hoặc chuỗi có length |

### CSV và công cụ bảng tính

CSV chỉ là văn bản phân tách trường; bản thân định dạng không mang kiểu dữ liệu. Một trường như **00001234567890123456** có thể bị công cụ bảng tính chuyển thành số, bỏ số 0 đầu hoặc hiển thị dạng khoa học. Chuỗi ngày như **03/04/2026** có thể được hiểu khác nhau tùy locale.

Khi trao đổi CSV:

- Công bố schema cột, charset, dấu phân cách, quy tắc quote và đơn vị thời gian.
- Dùng dạng ngày ISO như **2026-12-09** hoặc timestamp có offset.
- Đọc cột ID như văn bản; không suy luận kiểu từ vài dòng đầu.
- Kiểm tra số thập phân bằng BigDecimal từ chuỗi gốc.
- Nếu người dùng mở CSV bằng bảng tính, hướng dẫn nhập cột ID dưới dạng Text. Dấu nháy kép theo cú pháp CSV không tự buộc mọi bảng tính giữ kiểu văn bản.

Không thêm dấu nháy đơn vào dữ liệu gốc chỉ để ép bảng tính hiển thị dạng text, trừ khi schema xuất đã quy định rõ cách đó. Dấu nháy đơn có thể trở thành một phần dữ liệu khi consumer khác đọc CSV.

### Định dạng nhị phân

Định dạng nhị phân cần quy định rõ kích thước trường, byte order, scale và phiên bản. **DataOutputStream** có thể ghi các kiểu nguyên thủy, ví dụ writeLong ghi 8 byte theo thứ tự big-endian:

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "record.bin");

try (DataOutputStream output =
         new DataOutputStream(Files.newOutputStream(file))) {
    output.writeInt(1); // schema version
    output.writeLong(9223372036854775807L);
}

try (DataInputStream input =
         new DataInputStream(Files.newInputStream(file))) {
    int version = input.readInt();
    long id = input.readLong();
}
~~~

Nếu trường ID vượt miền long, không thể dùng writeLong. Có thể ghi chuỗi UTF-8 kèm độ dài hoặc một biểu diễn BigInteger được định nghĩa rõ. Với chuỗi tùy ý, hãy quy định byte length và charset; không mặc định rằng mọi API ghi chuỗi đều dùng UTF-8. Đặc biệt, **DataOutputStream.writeUTF** sử dụng Modified UTF-8 và tiền tố độ dài 16 bit giới hạn nội dung mã hóa tối đa 65.535 byte, không phải cách ghi UTF-8 tổng quát cho mọi chuỗi.

Với BigDecimal trong binary, một cách biểu diễn là lưu **scale** và **unscaledValue**. Cần quy định độ dài và encoding của BigInteger, dấu, byte order và phiên bản schema. Nếu không, hai implementation có thể đọc cùng byte theo cách khác nhau.

## 10. Xác thực dữ liệu khi đọc

Dữ liệu trên đĩa có thể đến từ phiên bản ứng dụng cũ, một tiến trình khác hoặc nguồn bên ngoài. Không nên chỉ parse thành công rồi coi dữ liệu hợp lệ.

Một quy trình đọc có thể gồm:

1. Kiểm tra phiên bản schema.
2. Kiểm tra trường bắt buộc có mặt và đúng kiểu.
3. Phân tích decimal bằng BigDecimal từ chuỗi hoặc parser chính xác.
4. Kiểm tra scale, precision và giới hạn nghiệp vụ.
5. Parse thời gian bằng formatter đã quy định; kiểm tra offset hoặc ZoneId.
6. Kiểm tra ID theo định dạng, độ dài và miền hợp lệ.
7. Từ chối hoặc cách ly bản ghi lỗi; ghi log đủ thông tin để điều tra mà không làm lộ dữ liệu nhạy cảm.

Ví dụ xác thực một số tiền:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal validateAmount(String text, int allowedScale) {
    BigDecimal amount = new BigDecimal(text);

    if (amount.signum() < 0) {
        throw new IllegalArgumentException("Số tiền không được âm");
    }

    return amount.setScale(allowedScale, RoundingMode.UNNECESSARY);
}
~~~

Nếu cần cho phép số âm hoặc scale thay đổi, sửa quy tắc theo domain. Không dùng cùng một giới hạn cho mọi đại lượng thập phân.

Ví dụ xác thực ID số nguyên 64 bit:

~~~java
static long parseLongIdentifier(String text) {
    if (text == null || !text.matches("[0-9]+")) {
        throw new IllegalArgumentException("ID phải là chuỗi chữ số");
    }

    return Long.parseLong(text);
}
~~~

Ví dụ này dành cho ID được định nghĩa là số không âm nằm trong miền long. Nếu ID có số 0 đầu hoặc là mã opaque, không parse thành long; giữ String và xác thực theo schema riêng.

## 11. Kiểm thử round-trip và các giá trị biên

Một bài kiểm thử chỉ xác minh rằng tệp tồn tại là chưa đủ. Cần xác minh giá trị sau khi đọc lại có đúng theo hợp đồng dữ liệu hay không.

Các trường hợp nên có:

| Nhóm | Dữ liệu thử | Điều cần xác minh |
|---|---|---|
| Decimal | **0.10**, **1.00**, **-0.01**, số có nhiều chữ số | Giá trị, scale và quy tắc làm tròn |
| Decimal biên | Giá trị lớn, phép chia không hết, scale vượt giới hạn | Không mất chữ số hoặc làm tròn ngầm |
| Date/time | Instant có phần nano, timestamp có offset | Cùng instant sau round-trip |
| Date/time biên | Giờ DST bị thiếu hoặc lặp | Chính sách zone được áp dụng rõ |
| Identifier | **0**, số 0 đầu, **2^53-1**, **2^53**, long max | Giữ nguyên mọi chữ số |
| Identifier lớn | BigInteger vượt long | Không tràn hoặc bị chuyển thành double |
| Schema | Thiếu field, sai kiểu, version không hỗ trợ | Từ chối có kiểm soát |

Ví dụ JUnit cho decimal, thời gian và ID:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RecordValueRoundTripTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void preservesDecimalTimestampAndLongIdentifier() throws IOException {
        String idText = "9223372036854775807";
        String amountText = "1250.30";
        String timestampText = "2026-12-09T03:05:00Z";
        Path file = temporaryDirectory.resolve("record.txt");

        String serialized = String.join("\n",
            idText,
            new BigDecimal(amountText).toPlainString(),
            Instant.parse(timestampText).toString()
        );
        Files.writeString(file, serialized, StandardCharsets.UTF_8);

        List<String> fields = Files.readAllLines(file, StandardCharsets.UTF_8);
        String restoredId = fields.get(0);
        BigDecimal restoredAmount = new BigDecimal(fields.get(1));
        Instant restoredTime = Instant.parse(fields.get(2));

        assertEquals(idText, restoredId);
        assertEquals(0, new BigDecimal(amountText).compareTo(restoredAmount));
        assertEquals(2, restoredAmount.scale());
        assertEquals(Instant.parse(timestampText), restoredTime);
    }
}
~~~

Bài test dùng một bản ghi văn bản ba dòng để kiểm tra ghi và đọc lại qua tệp. Trong định dạng thực tế, thay quy ước dòng này bằng schema JSON, CSV hoặc binary đã công bố. Decimal được so sánh bằng compareTo và kiểm tra scale riêng: nếu chỉ dùng equals, test sẽ phụ thuộc scale; nếu chỉ dùng compareTo, test sẽ bỏ qua yêu cầu giữ số chữ số thập phân.

## 12. Quy tắc thiết kế schema để dữ liệu sống lâu

Một định dạng tệp có thể được đọc bởi nhiều phiên bản ứng dụng trong nhiều năm. Vì vậy, cần ghi rõ quy tắc dữ liệu thay vì dựa vào giả định trong mã hiện tại.

Schema nên xác định:

- Tên trường, kiểu dữ liệu và trường bắt buộc.
- Decimal là JSON number hay string; precision, scale và rounding mode.
- Currency hoặc đơn vị đo gắn với giá trị.
- Thời gian là ngày lịch, local date-time hay instant; charset và format.
- Timestamp dùng UTC ISO-8601 hay epoch; nếu epoch thì đơn vị là gì.
- Có cần lưu ZoneId gốc hay chỉ cần instant.
- ID là chuỗi, long hay BigInteger; có giữ số 0 đầu hay không.
- Phiên bản schema và chính sách tương thích khi thêm, bỏ hoặc đổi kiểu trường.

Khi thay đổi schema, tránh đổi kiểu một trường đang được sử dụng mà không có bước migration. Ví dụ chuyển **recordId** từ JSON number sang JSON string có thể cần đọc được cả hai dạng trong giai đoạn chuyển tiếp, rồi ghi theo một dạng chuẩn mới. Mọi chuyển đổi cần có kiểm thử với dữ liệu cũ.

Nếu tính checksum hoặc chữ ký trên nội dung bản ghi, cần quy định cách chuẩn hóa trước khi tính. Hai biểu diễn JSON có thể mang cùng ý nghĩa nhưng khác khoảng trắng, thứ tự field hoặc cách viết số. Không giả định serialize lại sẽ tạo ra cùng byte nếu serializer hoặc phiên bản thay đổi.

## 13. Nguyên tắc cần nhớ

- Dùng **BigDecimal** cho số thập phân cần chính xác; tạo từ chuỗi và quy định scale cùng RoundingMode.
- Không chuyển decimal qua double trước khi lưu.
- Giữ scale nếu nó có ý nghĩa; phân biệt **equals** với **compareTo**.
- Gắn đơn vị hoặc currency với mọi giá trị đo lường và tiền tệ.
- Dùng **Instant** cho thời điểm tuyệt đối; dùng LocalDate/LocalDateTime khi nghiệp vụ thực sự là ngày hoặc giờ địa phương.
- Lưu offset hoặc ZoneId khi cần tái tạo bối cảnh giờ địa phương; không dùng LocalDateTime đơn lẻ làm instant.
- Ghi rõ độ chính xác và đơn vị epoch; không để consumer đoán seconds, milliseconds hay nanoseconds.
- Dùng String cho ID dài khi trao đổi JSON đa ngôn ngữ, đặc biệt khi giá trị vượt giới hạn số nguyên chính xác của JavaScript.
- Giữ ID opaque nếu nó là mã định danh; không loại bỏ số 0 đầu hoặc thực hiện phép toán số học.
- Với CSV và binary, công bố schema, charset, byte order, scale, độ dài và phiên bản.
- Kiểm thử round-trip, giá trị biên, dữ liệu cũ và consumer khác ngôn ngữ.

## Bài tập tự kiểm tra

1. Vì sao **new BigDecimal(0.1)** có thể tạo giá trị khác với **new BigDecimal("0.1")**?
2. **BigDecimal.equals** và **compareTo** khác nhau thế nào với 1.0 và 1.00?
3. Khi nào nên lưu decimal thành JSON string thay vì JSON number?
4. Vì sao số tiền cần có currency và quy tắc scale?
5. **Instant**, **OffsetDateTime** và **ZonedDateTime** mô tả những thông tin nào khác nhau?
6. Vì sao LocalDateTime đơn lẻ không đủ để xác định một thời điểm toàn cầu?
7. Khi lưu epoch milliseconds, phần độ chính xác nào bị mất so với Instant?
8. Vì sao một ID long có thể bị biến đổi khi đi qua JavaScript Number?
9. Khi nào nên giữ ID dưới dạng String thay vì parse thành long?
10. CSV có tự bảo đảm một cột ID được giữ như văn bản khi mở bằng bảng tính không?
11. Khi ghi BigDecimal vào định dạng nhị phân, vì sao phải lưu cả scale?
12. Cần kiểm thử những giá trị biên nào để chứng minh dữ liệu được giữ nguyên qua round-trip?

Khi thiết kế một bản ghi bền vững, hãy mô tả ý nghĩa và độ chính xác của từng trường trước khi chọn kiểu lưu. Một chuỗi số, timestamp hoặc dãy chữ số chỉ có thể được khôi phục đúng khi schema nói rõ cách diễn giải nó.


