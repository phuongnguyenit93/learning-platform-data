# Lưu tiền, thời gian hoặc mã nghiệp vụ bằng biểu diễn gây mất ý nghĩa

## 1. Vấn đề: dữ liệu lưu được chưa chắc còn đúng nghĩa

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java sử dụng MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Mỗi hệ quản trị cung cấp những kiểu dữ liệu và cách mã hóa khác nhau. Nếu chọn kiểu chỉ vì tiện serialize, ứng dụng có thể **lưu thành công, đọc thành công, nhưng làm mất ý nghĩa của dữ liệu**.

Ba nhóm lỗi thường gặp:

1. **Tiền:** lưu bằng kiểu dấu phẩy động, không ghi đơn vị tiền, thay đổi quy tắc làm tròn hoặc tràn miền số nguyên.
2. **Thời gian:** lưu ngày kinh doanh như timestamp UTC, bỏ timezone, nhầm giây với mili giây, mất độ chính xác, hoặc coi thời gian hết hạn của cache là ngày hết hiệu lực nghiệp vụ.
3. **Mã nghiệp vụ:** ép mã đơn hàng thành số làm mất số 0 đầu, đổi chữ hoa/thường, mất định dạng, gộp nhầm mã thuộc hai tenant hoặc dùng định danh nội bộ của database như một khóa công khai bền vững.

Ví dụ một đơn hàng có giá **159.900 VND**, tạo lúc **09:15 giờ Việt Nam** và mã **000042**. Nếu lưu giá thành floating point không ghi currency, ngày giờ thành chuỗi không có offset và mã thành số 42, cả ba giá trị đều có thể đi qua API thành công nhưng **không thể tái dựng chắc chắn ngữ nghĩa ban đầu**.

Mục tiêu bài học thuộc chương **Lỗi thường gặp** là nhận diện và phòng tránh sai lệch thông tin khi thiết kế schema, chọn codec, viết Java repository, chuyển thư viện, sao lưu và tiến hóa dữ liệu. Sau bài này, người học có thể:

- Phân biệt **giá trị** với **đơn vị, thang đo, độ chính xác, timezone và định danh**.
- Chọn biểu diễn phù hợp cho tiền, thời gian và mã nghiệp vụ trên bốn datastore.
- Viết Java code kiểm tra đầu vào, chuyển đổi chính xác và xử lý giá trị ngoài miền.
- Thiết kế index/constraint và migration để không tạo dữ liệu trùng, mất thứ tự hoặc mất thông tin.
- Xây dựng test phát hiện lỗi ở biên, trước và sau khi đổi codec/driver.

## 2. Thiết kế từ ý nghĩa nghiệp vụ, không từ kiểu dữ liệu sẵn có

Trước khi chọn long, double, String, BSON Decimal128, CQL decimal hay Neo4j Integer, hãy lập **hợp đồng dữ liệu**:

| Thuộc tính | Cần quyết định trước | Ví dụ |
| --- | --- | --- |
| Giá trị và đơn vị | Lượng tiền theo đơn vị nào? | 159900 VND, 12.34 USD |
| Miền giá trị | Có âm, rất lớn, số lẻ hay không? | Refund âm; số lượng nguyên không âm |
| Độ chính xác | Bao nhiêu chữ số thập phân, có làm tròn? | Tiền tính thuế theo quy tắc riêng |
| Thời điểm | Sự kiện tuyệt đối hay giờ dân sự? | Thời điểm thanh toán UTC |
| Lịch và múi giờ | Ngày nào theo địa phương, quy tắc DST nào? | Hết hạn lúc nửa đêm theo khu vực |
| Định danh | Giá trị cần giữ nguyên ký tự hay so không phân biệt hoa/thường? | SKU “AB-007” |
| Phạm vi duy nhất | Duy nhất toàn hệ thống hay mỗi tenant? | (tenantId, externalOrderId) |
| Vòng đời | Có cần đổi định dạng và đọc ngược dữ liệu cũ? | Phiên bản serializer, migration |
| Điều kiện kiểm chứng | Có thể test bất biến nào? | Tiền không đổi sau read/write round trip |

Một biểu diễn tốt phải **bảo toàn ý nghĩa được cam kết**, đồng thời phù hợp khả năng truy vấn, index, lọc, phân vùng và giao dịch của datastore.

### 2.1. Các câu hỏi kiểm tra nhanh

- Cùng một số **1000** nghĩa là 1.000 VND, 10.00 USD hay 1.000 điểm thưởng?
- Chuỗi **2026-11-29 09:00** thuộc múi giờ nào? Đây là giờ đặt lịch, ngày nghiệp vụ hay thời điểm sự kiện?
- Mã **00123** có tương đương **123** không? Có phân biệt **ab** và **AB** không?
- Nếu hai trình đọc tạo ra kiểu Java khác nhau, theo quy tắc nào chúng được coi là bằng nhau?
- Có đường chuyển đổi nào một chiều (như Double -> Decimal hoặc Long -> String) khiến thông tin đã mất không thể phục hồi?

Không thể giải quyết những câu hỏi này chỉ bằng annotation của framework hoặc tên kiểu Java.

## 3. Sai lầm với tiền: dùng floating point như số thập phân chính xác

### 3.1. Vì sao double/float không phù hợp cho tiền cần chính xác

IEEE 754 floating point lưu phần lớn phân số thập phân dưới dạng xấp xỉ nhị phân. Ví dụ Java:

~~~java
double a = 0.1;
double b = 0.2;
System.out.println(a + b); // thường in 0.30000000000000004
~~~

Nếu tiền được lưu dưới dạng float/double và thực hiện cộng trừ, so sánh bằng hoặc làm tròn tùy tiện, sai số có thể tích lũy và làm lệch số dư, thanh toán hay đối soát. Việc hiển thị hai chữ số thập phân trên UI chỉ **che cách biểu diễn**, không đảm bảo phép tính phía sau chính xác.

**Cần phân biệt:** double rất phù hợp cho nhiều phép đo khoa học và tính toán xấp xỉ; vấn đề là dùng nó cho dữ liệu yêu cầu **độ chính xác thập phân và kiểm soát rounding**. Không phải mọi use case đều cấm double, nhưng với tiền phải quyết định theo hợp đồng.

### 3.2. Hai phương án thường phù hợp

**Phương án A — số nguyên theo đơn vị tiền nhỏ nhất (minor units):**

~~~text
amountMinor = 159900
currency = "VND"

amountMinor = 1234
currency = "USD"    # 12.34 USD theo scale nghiệp vụ 2
~~~

Ưu điểm: phép cộng/trừ số nguyên chính xác trong miền giá trị, dễ truyền qua những hệ chỉ hỗ trợ số nguyên 64-bit và tránh xấp xỉ nhị phân. Điều kiện bắt buộc: **có currency và quy tắc scale**, dùng các phép toán phát hiện tràn (Math.addExact, Math.multiplyExact hoặc BigInteger nếu cần).

**Phương án B — số thập phân chính xác:** dùng Java **BigDecimal** cùng currency, quy tắc scale và rounding; lưu dưới kiểu decimal hỗ trợ chính xác của datastore (ví dụ BSON Decimal128, CQL decimal), hoặc biểu diễn string canonical có schema rõ ràng nếu datastore không có decimal native phù hợp.

Không chọn theo thói quen “mọi tiền đều hai chữ số thập phân”. VND, JPY và các currency/đơn vị quy ước riêng có số chữ số lẻ khác nhau. Một hệ thống tài chính cũng có thể cần giữ precision nội bộ cao hơn độ chính xác khi thanh toán. Scale và rounding phải do hợp đồng nghiệp vụ xác định, không tự suy từ thẻ giao diện.

### 3.3. Java BigDecimal và kiểm tra chuyển đổi

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;
import java.util.Objects;

public final class MoneyValue {
    // Chính sách scale ví dụ của ứng dụng, không phải bảng chung cho mọi tiền tệ.
    private static final Map<String, Integer> SCALE =
        Map.of("VND", 0, "USD", 2);

    private final String currency;
    private final BigDecimal amount;

    public MoneyValue(String currency, BigDecimal value) {
        this.currency = Objects.requireNonNull(currency);
        int digits = scaleFor(currency);
        // Không âm thầm làm tròn tại ranh giới lưu trữ.
        this.amount = Objects.requireNonNull(value)
            .setScale(digits, RoundingMode.UNNECESSARY);
    }

    private static int scaleFor(String currency) {
        Integer digits = SCALE.get(currency);
        if (digits == null) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        return digits;
    }

    public long toMinorUnitsExact() {
        int digits = scaleFor(currency);
        return amount.movePointRight(digits).longValueExact();
    }

    public String currency() {
        return currency;
    }

    public BigDecimal amount() {
        return amount;
    }

    public static MoneyValue fromMinorUnits(
        String currency, long minorUnits
    ) {
        return new MoneyValue(currency,
            BigDecimal.valueOf(minorUnits, scaleFor(currency)));
    }
}
~~~

Ví dụ:

~~~java
MoneyValue vnd = new MoneyValue("VND", new BigDecimal("159900"));
long stored = vnd.toMinorUnitsExact(); // 159900

MoneyValue usd = new MoneyValue("USD", new BigDecimal("12.34"));
long cents = usd.toMinorUnitsExact();   // 1234

// Sai: tạo BigDecimal từ giá trị double đã xấp xỉ.
BigDecimal risky = new BigDecimal(0.1);

// Đúng cho giá trị decimal được cung cấp bằng ký tự:
BigDecimal exact = new BigDecimal("0.1");
~~~

Với currency trong bảng SCALE trên, một giá trị USD 12.345 sẽ bị từ chối thay vì bị làm tròn im lặng. Tại bước **tính thuế, phân bổ giảm giá hoặc chuyển đổi ngoại tệ**, ứng dụng phải áp dụng **quy tắc làm tròn có chủ đích và được kiểm thử**, rồi mới tạo MoneyValue ở đơn vị tiền cần lưu.

Khi cộng tiền, kiểm tra currency giống nhau trước; không cộng 100 USD với 100 VND. Khi đổi tiền qua tỷ giá, lưu rõ currency nguồn/đích, tỷ giá, thời điểm áp dụng, nguồn tỷ giá, chính sách rounding và lượng tiền trước/sau. BigDecimal không tự giải quyết sai logic tỷ giá.

### 3.4. Lỗi tràn và vượt giới hạn client

Long có phạm vi hữu hạn. Một phép nhân giá với số lượng lớn có thể tràn dù mỗi toán hạng vẫn vừa long:

~~~java
long totalMinor = Math.multiplyExact(unitPriceMinor, quantity);
long newBalance = Math.addExact(balanceMinor, deltaMinor);
~~~

Các phép toán này ném ArithmeticException khi tràn thay vì tạo số âm hoặc sai không được phát hiện. Nếu nghiệp vụ cần miền lớn hơn, dùng BigInteger/BigDecimal và thiết kế biểu diễn phía database phù hợp.

Khi API JSON tới JavaScript, số nguyên vượt giới hạn **Number.MAX_SAFE_INTEGER (2^53 - 1)** không thể được biểu diễn chính xác bằng Number. Nếu ID hoặc amountMinor có thể vượt phạm vi đó, cân nhắc truyền dưới dạng **chuỗi thập phân theo schema rõ ràng** hoặc kiểu/codec hỗ trợ số nguyên lớn; không tự chuyển về JSON number rồi kỳ vọng mất mát sẽ không xảy ra.

### 3.5. Không bỏ currency và metadata tính toán

Lưu **price: 1200** mà không ghi đơn vị gây nhập nhằng. Bản ghi hợp lý hơn:

~~~json
{
  "amountMinor": 1200,
  "currency": "USD",
  "roundingPolicyVersion": "billing-v2"
}
~~~

Trường roundingPolicyVersion có thể cần nếu ứng dụng phải tái hiện cách tính ở các giai đoạn khác nhau; đây là ví dụ thiết kế, không phải trường bắt buộc mọi record. Nếu dùng price + tax, hãy phân biệt **đơn giá, số lượng, tổng dòng, thuế, giảm giá và tổng thanh toán**, tránh tính lại từ một giá hiển thị đã làm tròn mà thiếu thông tin.

## 4. Thời gian: ba loại giá trị khác nhau

### 4.1. Instant, local date và local time không thay thế nhau

Xét ba dữ liệu:

| Dữ liệu nghiệp vụ | Ý nghĩa | Kiểu Java thường phù hợp |
| --- | --- | --- |
| Giao dịch đã commit lúc nào? | Một thời điểm tuyệt đối trên trục thời gian | Instant |
| Ngày sinh, ngày kết sổ kinh doanh | Một ngày theo lịch, không nhất thiết là một instant | LocalDate |
| Cửa hàng mở lúc 09:00 theo khu vực | Giờ dân sự và vùng áp dụng | LocalTime + ZoneId + quy tắc lịch |
| Cuộc họp tại địa phương vào ngày cụ thể | Giờ dân sự có timezone và quy tắc DST | LocalDateTime + ZoneId/offset đã xác định |
| Thời hạn sau 15 phút từ khi tạo | Một khoảng thời gian | Duration, cùng instant bắt đầu |

Nếu chuyển ngày sinh **2000-01-01** thành timestamp UTC rồi hiển thị ở múi giờ âm UTC, người dùng có thể thấy **ngày 1999-12-31**. Ngày sinh không phải là một timestamp có giờ mặc định; dùng LocalDate hoặc kiểu date của datastore.

Ngược lại, một sự kiện thanh toán cần biết xảy ra vào thời điểm tuyệt đối nào. Lưu “2026-11-29 09:15” không có offset hoặc timezone khiến hai người ở hai khu vực không thể xác định chắc sự kiện xảy ra khi nào.

### 4.2. UTC, offset và zone là ba khái niệm khác nhau

- **Instant**: mốc tuyệt đối, không tự mang timezone địa phương.
- **ZoneOffset**: độ lệch cụ thể so với UTC, ví dụ +07:00.
- **ZoneId**: tên vùng theo cơ sở dữ liệu quy tắc múi giờ, ví dụ Asia/Ho_Chi_Minh hoặc America/New_York.
- **ZonedDateTime**: thời điểm gắn với ZoneId, hữu ích khi hiển thị hoặc tính lịch theo vùng.

Một offset **-05:00** không đồng nghĩa vùng **America/New_York** trong mọi thời điểm, vì quy tắc daylight saving time có thể thay đổi độ lệch theo mùa. Với lịch tái diễn như “mỗi ngày lúc 09:00 giờ địa phương”, nên lưu **local time + ZoneId + quy tắc lịch**, không chỉ lưu một instant và cộng cố định 24 giờ.

### 4.3. DST: giờ không tồn tại hoặc xuất hiện hai lần

Ở vùng có chuyển đổi daylight saving time, một mốc dân sự có thể **không tồn tại** khi đồng hồ nhảy tới, hoặc **bị lặp lại** khi đồng hồ quay lùi. Ví dụ “01:30 vào ngày chuyển từ giờ mùa hè về giờ chuẩn” có thể ứng với hai instant khác nhau; “02:30 vào ngày đồng hồ nhảy vượt qua 02:00” có thể không tương ứng instant nào.

Vì vậy, nếu đầu vào là LocalDateTime + ZoneId cho một lịch hẹn có ý nghĩa pháp lý hoặc tài chính, cần quy định **chọn offset nào khi trùng** và **xử lý giờ không tồn tại** như thế nào. Không gọi atZone rồi mặc định mọi tình huống đều đơn nghĩa mà không kiểm thử.

### 4.4. Sai đơn vị epoch

Unix epoch thường đo số giây, trong khi nhiều API Java và database dùng mili giây:

~~~java
long epochSeconds = 1_800_000_000L;
Instant correct = Instant.ofEpochSecond(epochSeconds);

// Sai nếu epochSeconds lại bị hiểu là mili giây:
Instant wrong = Instant.ofEpochMilli(epochSeconds);
~~~

Một timestamp bị nhầm giây/mili giây có thể rơi sang một năm hoàn toàn khác mà vẫn parse được, khiến TTL, audit hoặc việc lọc theo thời gian sai nghiêm trọng. Tên field và schema cần chứa **đơn vị** khi lưu số epoch, ví dụ createdAtEpochMillis, và phải có validation hợp lý theo domain.

### 4.5. Mất precision của thời gian

Các lớp Java có thể biểu diễn **nano giây**, nhưng datastore và protocol không nhất thiết lưu được độ chính xác đó. Chẳng hạn **BSON Date** của MongoDB biểu diễn mili giây kể từ epoch; **Cassandra timestamp** cũng có độ chính xác mili giây. Nếu Java Instant có phần nano không chia hết cho 1.000.000, round trip có thể làm mất phần nhỏ hơn mili giây.

Không dùng cùng một chuẩn **nanosecond exact equality** cho tất cả datastore. Hãy chọn precision theo hợp đồng và kiểm tra:

- Khi dữ liệu không cần micro/nanosecond, chuẩn hóa có chủ đích trước khi ghi, không để driver tự cắt ngầm.
- Khi nghiệp vụ cần độ phân giải cao hơn, lưu riêng phần subsecond hoặc chọn kiểu/mô hình hỗ trợ và kiểm thử đầy đủ.
- Khi cần thứ tự các sự kiện xảy ra gần nhau, timestamp đơn độc chưa chắc đủ: thêm sequence/version/event ID phù hợp.

### 4.6. Mã Java: giữ thời điểm, ngày và vùng đúng ý nghĩa

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

// Một sự kiện đã xảy ra: lưu Instant theo hợp đồng UTC.
Instant paidAt = Instant.parse("2026-11-29T02:15:00Z");

// Ngày kinh doanh: giữ riêng ngày theo lịch.
LocalDate businessDate = LocalDate.parse("2026-11-29");

// Giờ mở cửa: cần vùng và quy tắc lịch, không chỉ Instant.
LocalTime opensAt = LocalTime.of(9, 0);
ZoneId storeZone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime localPaidAt = paidAt.atZone(storeZone);
System.out.println(localPaidAt.toLocalTime()); // 09:15
~~~

Với thời điểm tuyệt đối, định dạng ISO 8601 có offset rõ ràng hoặc kiểu thời gian native phù hợp. Với lịch, lưu timezone/ZoneId cùng quy tắc phát sinh instant. Nếu lịch sử cần tái hiện **quy tắc timezone cũ** sau một thay đổi tzdb, có thể cần lưu instant/offset đã chọn cho từng lần thực hiện ngoài ZoneId và lịch gốc.

### 4.7. TTL không phải ngày hết hiệu lực nghiệp vụ

TTL của Redis hoặc Cassandra phục vụ vòng đời lưu trữ/cache, không tự thay thế những quy tắc nghiệp vụ như “hóa đơn còn hiệu lực tới cuối ngày địa phương”. Key có thể bị eviction, thời gian chạy phân tán có skew, hoặc dữ liệu có thể bị xóa/ẩn theo cơ chế riêng. Nếu hết hạn ảnh hưởng quyết định quan trọng, nên lưu **expiresAt kiểu instant hoặc thời hạn nghiệp vụ được chuẩn hóa**, thực thi kiểm tra tại nguồn có độ bền thích hợp, và chỉ dùng TTL như cơ chế dọn dẹp bổ trợ.

Trong log/audit, ghi rõ sự kiện với timestamp đủ độ chính xác và dùng đồng hồ phù hợp. Đo **duration** trong Java bằng System.nanoTime; không đo elapsed time bằng việc trừ hai giá trị wall-clock nếu hệ thống có thể chỉnh giờ.

## 5. Mã nghiệp vụ: định danh không phải số lượng

### 5.1. Mất số 0 đầu và định dạng

Mã đơn **000042**, số bưu chính **00705** hoặc SKU **AB-007** là **nhãn định danh**, không phải số dùng để tính cộng trừ. Đổi "000042" thành số 42 rồi đổi lại chuỗi "42" đã làm mất thông tin. Ngay cả khi mọi ký tự đều là chữ số, không nên mặc nhiên lưu bằng int/long.

~~~java
String externalOrderCode = "000042"; // Bảo toàn nhãn nghiệp vụ
long incorrect = Long.parseLong(externalOrderCode);
String lost = Long.toString(incorrect); // "42", không còn "000042"
~~~

Mã nghiệp vụ cũng không nhất thiết vừa miền số nguyên, có thể dài hơn 64-bit, chứa chữ, dấu gạch nối, ký tự Unicode hoặc có checksum. Việc xuất ra JSON number rồi đọc bằng JavaScript còn có nguy cơ mất chữ số nếu vượt giới hạn số nguyên an toàn.

### 5.2. Không tự ép chữ hoa/thường, khoảng trắng và Unicode

Hai mã **abc** và **ABC** có thể giống hoặc khác tùy nghiệp vụ. Chính sách cần trả lời:

- Có phân biệt chữ hoa/thường không?
- Có cho khoảng trắng ở đầu/cuối không? Khoảng trắng có ý nghĩa không?
- Có cho các dạng Unicode tương đương nhìn giống nhau nhưng khác chuỗi code point không?
- Có cho ký tự không thuộc ASCII không? Nếu có, cần chuẩn hóa Unicode NFC/NFKC hay chính sách nào?
- Mã là do hệ thống sinh hay do khách hàng nhập? Có cần lưu **raw value** bên cạnh **canonical key**?

Không tự dùng **trim().toLowerCase()** cho mọi mã. Những thay đổi đó có thể gây collision và mất khả năng truy xuất mã ban đầu. Khi policy cần không phân biệt chữ hoa/thường, dùng chuẩn hóa nhất quán ở mọi đường ghi, đọc, search và index, với locale xác định (ví dụ Locale.ROOT cho một số quy tắc không phụ thuộc ngôn ngữ). Nếu cần khớp tự nhiên ngôn ngữ, xác định Unicode collation và kiểm thử với dữ liệu thật của miền.

### 5.3. Khóa duy nhất phải có đúng phạm vi

Giả sử cùng mã đặt hàng externalReference có thể tồn tại ở tenant A và tenant B; khóa nghiệp vụ là:

~~~text
BusinessKey = (tenantId, externalReference)
~~~

Chỉ tạo unique constraint trên externalReference toàn hệ thống sẽ **từ chối dữ liệu hợp lệ**; chỉ bảo đảm uniqueness trên ID ngẫu nhiên có thể **cho phép hai đơn mang cùng externalReference** trong một tenant. Phạm vi unique phải được biểu diễn trong datastore:

- MongoDB: compound unique index theo tenantId và externalReference, với collation/normalization đúng policy.
- Neo4j: uniqueness constraint theo tổ hợp property phù hợp; kiểm thêm field tồn tại nếu nghiệp vụ bắt buộc.
- Cassandra: thiết kế partition/primary key hoặc claim với LWT trên khóa tranh chấp; secondary index không tự bảo đảm uniqueness.
- Redis: SET NX chỉ bảo đảm nguyên tử cho chính key trong phạm vi và vòng đời tồn tại; TTL/eviction không tạo uniqueness vĩnh viễn.

Khi dùng key Redis dạng tenant:reference hoặc composite ID ở bất kỳ hệ nào, không nối chuỗi tùy tiện:

~~~text
tenant="a:b", reference="c"    -> "a:b:c"
tenant="a",   reference="b:c"  -> "a:b:c"
~~~

Hãy lưu hai thành phần thành field riêng khi datastore hỗ trợ, hoặc dùng mã hóa có phân định rõ (length prefix, escaping/encoding canonical hoặc cấu trúc nhị phân đã định) để không tạo collision. Với Redis Cluster, thiết kế hash slot theo key và chính sách phân vùng, không tùy tiện đưa nội dung nhạy cảm vào key.

### 5.4. Không lạm dụng ID nội bộ của datastore

MongoDB ObjectId, Cassandra timeuuid hay Neo4j internal element ID có cơ chế và phạm vi khác nhau. Không chọn một loại chỉ vì có vẻ tiện hoặc có thứ tự thời gian rồi suy ra đó là **mã nghiệp vụ bất biến trên mọi môi trường**:

- **MongoDB ObjectId** là định danh BSON và có phần thông tin thời gian, nhưng không được dùng như nguồn sự thật duy nhất cho thời điểm cam kết nghiệp vụ.
- **Cassandra timeuuid** có ngữ nghĩa riêng, không phải thay thế mọi business ID hoặc timestamp chính xác.
- **Neo4j internal IDs/element IDs** không phải khóa nghiệp vụ bảo đảm tồn tại qua mọi vòng đời import/restore hoặc migration.
- ID tự tăng, nếu dùng, chỉ là một cách cấp phát định danh; không chứng minh thứ tự nghiệp vụ hay khả năng bảo vệ tenant.

Thông thường nên có một **business ID độc lập** với datastore, định dạng và phạm vi rõ ràng, cùng một unique constraint hoặc primitive ghi có điều kiện phù hợp.

## 6. Bốn datastore: biểu diễn và bẫy riêng

### 6.1. Bảng lựa chọn theo ý nghĩa dữ liệu

| Giá trị | MongoDB (BSON) | Redis (key-value) | Cassandra (CQL) | Neo4j (property) |
| --- | --- | --- | --- | --- |
| Tiền integer minor unit | Int64/Long | Chuỗi biểu diễn integer hoặc command integer phù hợp | bigint | Integer trong miền 64-bit |
| Tiền decimal | Decimal128 nếu miền/precision phù hợp | Chuỗi decimal canonical hoặc biểu diễn có schema | decimal, với kiểm tra precision ở Java | Integer minor unit hoặc chuỗi decimal có quy ước; không mặc định có BigDecimal property |
| Thời điểm sự kiện | BSON Date (mili giây) | ISO 8601 có offset hoặc epoch với đơn vị rõ | timestamp (mili giây) | datetime |
| Ngày theo lịch | String ISO YYYY-MM-DD hoặc mapping ngày theo schema | String YYYY-MM-DD | date | date |
| Giờ theo lịch/vùng | Field riêng local time + ZoneId | Field hoặc payload có schema | time và zone field riêng khi cần | localtime/time kết hợp chính sách lịch |
| Mã nghiệp vụ | String với unique index phù hợp | String key/value; mã hóa key có quy tắc | text/varchar hoặc uuid đúng ngữ nghĩa | String property và uniqueness constraint |

Đây là **các lựa chọn thiết kế phổ biến**, không phải khẳng định một kiểu được hỗ trợ trên mọi phiên bản/edition hoặc mọi loại trường. Kiểu thực tế phụ thuộc driver, serializer, topology, schema, giới hạn miền và khả năng truy vấn.

### 6.2. MongoDB: số, BSON Date và khóa văn bản

MongoDB có các kiểu BSON như Int32, Int64, Double và Decimal128. Nếu khoản tiền chính xác đã được ghi dưới dạng Double, việc đọc ra Java BigDecimal **không khôi phục được phần thông tin từng mất trước khi lưu**. Khi dùng integer minor unit, ghi rõ Int64 và kiểm thử client có đọc đúng cả giá trị lớn.

Ví dụ Java MongoDB synchronous driver:

~~~java
import org.bson.Document;
import java.time.Instant;
import java.util.Date;

Document order = new Document("_id", "000042")
    .append("tenantId", "tenant-A")
    .append("amountMinor", 159900L)
    .append("currency", "VND")
    .append("paidAt", Date.from(
        Instant.parse("2026-11-29T02:15:00Z")))
    .append("businessDate", "2026-11-29");
~~~

**Lưu ý:** businessDate trong ví dụ là chuỗi ISO theo schema, không phải kiểu BSON date-only native. Nếu dùng BSON Date để lưu ngày theo lịch, phải định nghĩa cách gán giờ/zone và chấp nhận rủi ro lệch ngày; nếu dùng chuỗi, phải validate định dạng và các truy vấn liên quan.

BSON Date có độ chính xác mili giây. Instant có thể chứa nanosecond; phải kiểm tra precision khi round trip. Không dùng ObjectId timestamp làm bằng chứng duy nhất cho paidAt hoặc committedAt.

Nếu mã nghiệp vụ duy nhất theo tenant:

~~~javascript
db.orders.createIndex(
  {tenantId: 1, externalCode: 1},
  {unique: true, name: "ux_tenant_external_code"}
);
~~~

Kiểm thử mã **"000042"** khác **"42"** theo chính sách trong ví dụ. Khi dùng collation không phân biệt hoa/thường hoặc chuẩn hóa Unicode, cần xem xét collision; kiểm thử null/missing, partial indexes và dữ liệu đã trùng trước khi tạo index.

### 6.3. Redis: bytes và TTL không tự mang ngữ nghĩa

Redis lưu các key/value chủ yếu dưới dạng bytes; các command số học như INCRBY xử lý chuỗi số nguyên với giới hạn tương ứng. Redis không biết **"159900"** là 159.900 VND, **"12.34"** là USD hay mã **"000042"** phải giữ ba số không đầu.

Ví dụ một hash trong môi trường thử:

~~~text
HSET order:000042 code "000042" amount_minor "159900" currency "VND" paid_at "2026-11-29T02:15:00Z" business_date "2026-11-29"
~~~

Ứng dụng Java phải parse amount_minor bằng integer chính xác, validate currency và không chuyển qua double. HSET là một command; nếu cần cập nhật nhiều key đồng thời thì phải sử dụng primitive phù hợp và hiểu các giới hạn transaction/cluster của Redis, không suy từ ví dụ trên thành giao dịch xuyên nhiều hệ quản trị.

Thay key/value serializer, Redis client hoặc codec có thể khiến key mới không tìm thấy dữ liệu cũ hoặc đổi chuỗi thành số. Bộ test phải có dữ liệu ghi bằng phiên bản cũ, thay vì chỉ thử client mới tự ghi rồi tự đọc.

TTL bằng EXPIRE/SET EX là vòng đời lưu trữ, không tự tương đương business expiresAt. Key có thể bị eviction hoặc hết hạn; các key idempotency, trạng thái thanh toán hoặc khóa duy nhất không được dựa vào TTL như bảo đảm vĩnh viễn. Khi ghép Redis key, phải mã hóa phân tách rõ ràng và kiểm tra hash slot nếu thao tác nhiều key trên Redis Cluster. Không nhúng token hoặc dữ liệu cá nhân thô vào tên key/log.

### 6.4. Cassandra: CQL decimal, timestamp và primary key

Cassandra có các kiểu như decimal, bigint, timestamp, date, time, text, uuid và timeuuid. Việc chọn kiểu đúng phải đi kèm partition key, clustering, consistency và điều kiện ghi.

Ví dụ schema đơn hàng có khóa theo tenant và orderCode:

~~~sql
CREATE TABLE orders_by_key (
    tenant_id text,
    order_code text,
    amount_minor bigint,
    currency text,
    paid_at timestamp,
    business_date date,
    version bigint,
    PRIMARY KEY ((tenant_id, order_code))
);
~~~

Primary key xác định **một row theo cặp khóa**, nhưng **INSERT lặp không tự trở thành lỗi duplicate**: cùng khóa có thể ghi đè các cell theo cơ chế Cassandra. Nếu nghiệp vụ yêu cầu chỉ tạo khi chưa có, dùng **INSERT ... IF NOT EXISTS** (LWT) với consistency/serial consistency phù hợp và kiểm tra kết quả applied.

Schema ví dụ phục vụ truy vấn theo chính cặp khóa; muốn liệt kê đơn theo tenant/tháng cần thiết kế đường truy vấn hoặc bảng projection khác. Các bảng projection cần cơ chế đồng bộ đáng tin, không mặc định Cassandra cung cấp transaction tổng quát xuyên nhiều partition.

CQL timestamp biểu diễn thời điểm ở độ chính xác mili giây; date là ngày theo lịch. Java driver phải ánh xạ timestamp/date sang kiểu phù hợp, không dùng timezone JVM mặc định làm định nghĩa nghiệp vụ. CQL decimal giữ số thập phân chính xác, nhưng BigDecimal tại Java vẫn cần quy tắc scale/rounding; không đổi qua double trong DTO. Timeuuid không phải thay thế cho tất cả mã nghiệp vụ hay thời điểm commit.

### 6.5. Neo4j: kiểu number, temporal và business ID

Neo4j có Integer (64-bit), Float (dấu phẩy động), String cùng các kiểu temporal như datetime, localdatetime, date và time theo tính năng/version. Với tiền, một lựa chọn dễ kiểm chứng là **amountMinor + currency** trên miền Integer. Nếu cần giá trị decimal vượt giới hạn, thiết kế codec/schema riêng, không mặc định property có thể chứa Java BigDecimal với mọi độ chính xác.

Ví dụ Cypher có tham số:

~~~cypher
CREATE (o:Order {
  tenantId: $tenantId,
  orderCode: $orderCode,
  amountMinor: $amountMinor,
  currency: $currency,
  paidAt: datetime($paidAtIso),
  businessDate: date($businessDateIso)
});
~~~

Các tham số phải được bind và validate đúng kiểu; ví dụ CREATE đơn giản này chưa có bảo vệ duplicate, transaction workflow và quyền truy cập cần thiết cho production.

Ràng buộc duy nhất theo khóa nghiệp vụ có thể được biểu diễn:

~~~cypher
CREATE CONSTRAINT order_business_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderCode) IS UNIQUE;
~~~

Uniqueness constraint khác yêu cầu bắt buộc tồn tại property: phải dùng chính sách validation hoặc existence/key constraints phù hợp edition/version. Khi khôi phục hoặc đổi mô hình graph, đối chiếu business ID, label, type/direction và endpoint, không lấy internal node ID làm khóa công khai bền vững.

## 7. Lỗi ở API, serialization và truy vấn

### 7.1. Kiểu trong database đúng nhưng dữ liệu vẫn sai ở biên API

Một giá trị đi qua nhiều lớp:

~~~text
Java domain (Money / Instant / OrderCode)
                     |
              Driver / codec
                     |
                 Datastore
                     |
            Driver / ORM mapping
                     |
                 JSON / API
                     |
          JavaScript / other consumer
~~~

Ví dụ MongoDB lưu Int64 chính xác và Java nhận long chính xác, nhưng API xuất ra JSON number và client JavaScript đọc bằng Number. Khi lượng tiền hoặc business sequence vượt **2^53 - 1**, client có thể mất độ chính xác. Hoặc Cassandra giữ decimal đúng, nhưng DTO mapper lại chuyển sang double trước khi serialize.

Vì thế phải thử **round trip trên toàn tuyến**: dữ liệu gốc -> datastore -> Java -> JSON/message -> consumer -> đối chiếu với dữ liệu gốc. Dùng JSON string cho số rất lớn hoặc decimal chỉ khi schema quy định rõ đó là giá trị số được mã hóa bằng chuỗi; consumer phải parse bằng kiểu chính xác.

### 7.2. Dùng String cho mọi giá trị cũng gây lỗi

String có thể là biểu diễn tốt cho business ID hoặc decimal canonical, nhưng nếu không có schema:

- **"100"** và **"20"** có thứ tự từ điển khác thứ tự số.
- **"12/11/2026"** nhập nhằng ngày/tháng khi không quy định locale.
- **"2026-11-29 09:15"** thiếu timezone hoặc offset cho một sự kiện đã xảy ra.
- **"1,234.50"** có thể bị parse sai theo dấu phân cách locale.
- **"000042"** có thể bị serializer tự ép thành JSON number 42.

Nếu dùng String, phải định nghĩa **grammar, canonical form, validation, sorting, index và migration**. Không biến tất cả field thành text chỉ để tránh việc thiết kế kiểu.

### 7.3. Thứ tự và điều kiện lọc phụ thuộc biểu diễn

Một database có thể sort đúng tiền theo integer minor units nhưng sort sai nếu tiền được lưu dạng string thập phân không được chuẩn hóa. Tương tự, ISO 8601 có **các offset khác nhau** không nhất thiết sắp theo thứ tự từ điển giống thứ tự instant. Nếu cần sort theo thời gian tuyệt đối, dùng kiểu temporal native hoặc normalize sang UTC với định dạng/precision đồng nhất và test đầy đủ.

Mã nghiệp vụ có số 0 đầu đôi khi cần sort theo chuỗi để giữ cách hiển thị, đôi khi có một số thứ tự nghiệp vụ riêng. Nếu cần cả hai, lưu **externalCode** dạng String và **sequenceNumber** dạng số riêng, không dùng cùng một field vừa làm ID vừa làm đại lượng.

### 7.4. Missing khác null, rỗng và zero

Nếu price thiếu field, không thể tự giả định bằng 0. Nếu paidAt null, không có nghĩa mốc epoch 1970-01-01. Nếu orderCode rỗng, đây có thể là dữ liệu không hợp lệ thay vì một mã đơn hàng hợp lệ.

Nên phân biệt các trạng thái:

~~~text
MISSING       field không có
EXPLICIT_NULL field hiện diện nhưng null
EMPTY         chuỗi rỗng hoặc collection rỗng
ZERO          giá trị số 0 có ý nghĩa
VALUE         giá trị hợp lệ khác
~~~

Ở MongoDB, Cassandra và Neo4j, null/missing có ngữ nghĩa lưu trữ và query khác nhau tùy trường hợp. DTO mapper không được tự biến mọi trạng thái thành default value để "giúp" người dùng rồi che lỗi migration. Kiểm tra quy tắc index và uniqueness với null/missing.

## 8. Phát hiện và sửa dữ liệu đã lưu sai

Một số thông tin **không thể suy lại từ dữ liệu hiện tại**:

- Double đã làm mất chính xác của một decimal ở thời điểm nhập.
- Mã **"000042"** đã bị chuyển thành số 42, không lưu độ rộng hoặc quy tắc tạo mã.
- Chuỗi **"2026-11-29 09:15"** không lưu timezone nguồn.
- Một khoản tiền chỉ còn **1200** nhưng currency đã mất.

Không tự bịa timezone, số chữ số 0, currency hay phần thập phân ban đầu. Nếu không có chứng cứ, phải đánh dấu dữ liệu chưa xác định và xử lý theo quy trình nghiệp vụ.

### 8.1. Inventory và xác định nguồn sự thật

Trước migration, thu thập:

1. Collection/table/key prefix/label bị ảnh hưởng, các version serializer từng ghi dữ liệu.
2. Phân bố kiểu thực tế: Int32/Int64/Double/Decimal128/String, null/missing, timestamp độ chính xác khác nhau.
3. Nguồn xác thực có thể tái dựng giá trị: hóa đơn gốc, payment records, event log, file import, audit trail, backup còn đúng.
4. Những bản ghi có collision sau normalization, những giá trị vượt miền số, timestamp không thể xác định offset.
5. Tiêu chí đối soát sau migration: tổng tiền theo currency, khóa duy nhất, ngày kinh doanh và trạng thái giao dịch.

Không chỉ chạy phép convert theo kiểu rồi đánh dấu đã chữa xong. Kết quả cần được đối chiếu với **nguồn độc lập** khi có thể.

### 8.2. Thay đổi theo pha expand - backfill - contract

Giả sử bản ghi lịch sử:

~~~json
{
  "price": 159900.0,
  "paidLocal": "2026-11-29 09:15",
  "code": 42
}
~~~

Bản ghi mới dự kiến:

~~~json
{
  "amountMinor": 159900,
  "currency": "VND",
  "paidAt": "2026-11-29T02:15:00Z",
  "businessDate": "2026-11-29",
  "externalCode": "000042",
  "representationVersion": 2
}
~~~

**Chỉ được chuyển thành bản mới khi đã xác minh** price có nghĩa VND, paidLocal thuộc Asia/Ho_Chi_Minh và code bắt buộc rộng 6 ký tự; nếu không, phải giữ trạng thái chưa xác thực và xử lý riêng. Ở đây phiên bản 2 là ví dụ schema, không phải chuẩn chung.

Các pha:

1. **Expand:** thêm field mới cùng schema/validation, chưa xóa dữ liệu cũ.
2. **Dual-read có kiểm soát:** reader hiểu cả hai phiên bản, phân biệt trường chưa thể diễn giải và báo metric riêng.
3. **Backfill theo batch:** có checkpoint, idempotency, giới hạn tải và nhật ký lỗi đã lọc dữ liệu nhạy cảm.
4. **Đối soát:** count theo tenant/partition, mẫu dữ liệu phân tầng, tổng tiền theo currency, tập business ID và thời điểm.
5. **Canary ghi dạng mới:** chỉ khi consumer/adapter khác có thể đọc; kiểm tra cả old-write/new-read và new-write/old-read trong thời gian còn cần rollback.
6. **Cutover:** chuyển đường đọc chính, chặn ghi format cũ và giám sát invariant.
7. **Contract:** bỏ field cũ sau khi hết thời gian quay lui và không còn consumer phụ thuộc.

**Rollback ứng dụng không tự đảo ngược dữ liệu.** Nếu serializer mới ghi kiểu dữ liệu mà ứng dụng cũ không đọc được, cần schema versioning, mở rộng tương thích hoặc kế hoạch phục hồi rõ ràng trước khi rollout.

### 8.3. Collisions khi canonicalize ID

Nếu thay đổi chính sách để coi **ab-01** và **AB-01** là cùng một mã, dữ liệu trước đây có thể chứa cả hai. Quá trình backfill phải phát hiện và giải quyết collision bằng quyết định nghiệp vụ **trước khi áp dụng unique index**; không tự ghi đè hay xóa một bản ghi vì convenience.

Với Cassandra, thay partition key thường cần tạo bảng mới và nạp/đối soát dữ liệu; không xem đó là một UPDATE in-place bình thường. Với Redis, đổi key encoding cần chiến lược xử lý key cũ, TTL và traffic còn dùng serializer trước. Với MongoDB/Neo4j, xây unique index/constraint trên dữ liệu có trùng có thể thất bại; đây là tín hiệu cần sửa dữ liệu, không phải lý do bỏ ràng buộc.

## 9. Bộ kiểm thử phát hiện mất ngữ nghĩa

### 9.1. Những ca bắt buộc cho tiền

| Ca thử | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Decimal chính xác | 0.1 + 0.2 | 0.3 với BigDecimal từ chuỗi |
| Scale USD | 12.34 USD | 1234 minor units |
| Scale VND | 159900 VND | 159900 minor units |
| Số lẻ ngoài chính sách | 12.345 USD | Từ chối hoặc làm tròn tại bước nghiệp vụ được phép, không âm thầm lúc lưu |
| Currency không được hỗ trợ | XYZ trong policy hiện tại | Báo lỗi rõ, không gán USD mặc định |
| Tổng nhiều dòng hàng | Nhiều quantity/discount/tax | Bằng tổng được xác định theo quy tắc rounding |
| Miền số lớn | Gần Long.MAX_VALUE | Kiểm tra tràn và JSON client |
| Refund | Giá trị âm hợp lệ theo hợp đồng | Không tự ép thành số dương |
| Round trip | Java -> MongoDB/Redis/Cassandra/Neo4j -> Java | Giữ nguyên currency và amount theo policy |

### 9.2. Những ca bắt buộc cho thời gian

| Ca thử | Đầu vào/hoàn cảnh | Bất biến |
| --- | --- | --- |
| UTC và giờ Việt Nam | 02:15Z và 09:15 +07:00 | Cùng một instant |
| Business day | Ngày sinh hoặc ngày kết sổ | Không bị chuyển thành ngày trước/sau vì timezone |
| Epoch units | Seconds so với milliseconds | Parse rõ đơn vị, từ chối giá trị không hợp lý |
| DST gap | 02:30 vào thời điểm nhảy giờ | Xử lý giờ không tồn tại theo policy |
| DST overlap | 01:30 vào thời điểm lặp giờ | Quyết định offset nào hoặc yêu cầu thêm dữ liệu |
| Precision | Instant có phần dưới mili giây | Không âm thầm khẳng định round trip nano giây |
| TTL | Key hết hạn và business expiresAt | Hai quy tắc được xử lý độc lập |
| Ordering | Hai sự kiện cùng mili giây | Có sequence/version nếu nghiệp vụ cần thứ tự xác định |

### 9.3. Những ca bắt buộc cho mã nghiệp vụ

| Ca thử | Đầu vào | Bất biến |
| --- | --- | --- |
| Leading zeros | "000042" | Không thành "42" |
| Big numeric-looking ID | Chuỗi dài hơn miền Number an toàn | Không mất chữ số qua JSON |
| Tenant scope | (A, X1), (B, X1) | Được phép nếu khóa duy nhất theo tenant |
| Duplicate within tenant | (A, X1) được ghi hai lần | Cơ chế chặn/trả kết quả idempotent đúng |
| Case policy | "ab-01" và "AB-01" | Xử lý theo hợp đồng, không tự coi giống/khác |
| Unicode | Chuỗi có dấu, dạng normalize khác | Khớp theo policy có chứng cứ |
| Composite collision | ("a:b","c") và ("a","b:c") | Không tạo cùng key khi hai tuple khác nhau |
| Graph/restore | Neo4j internal ID đổi | Business ID và quan hệ vẫn đúng |

### 9.4. Ví dụ JUnit 5 cho miền Java

Ví dụ test này sử dụng class MoneyValue đã định nghĩa ở mục 3:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class ValueMeaningTest {
    @Test
    void preservesCurrencyScaleAndMinorUnits() {
        MoneyValue amount = new MoneyValue(
            "USD", new BigDecimal("12.34"));
        assertEquals(1234L, amount.toMinorUnitsExact());
        assertEquals(0, MoneyValue
            .fromMinorUnits("USD", 1234L)
            .amount().compareTo(new BigDecimal("12.34")));

        assertThrows(ArithmeticException.class,
            () -> new MoneyValue(
                "USD", new BigDecimal("12.345")));
    }

    @Test
    void keepsBusinessIdentifierAsText() {
        String code = "000042";
        assertEquals("000042", code);
        assertNotEquals(code, Long.toString(Long.parseLong(code)));
    }

    @Test
    void distinguishesInstantFromBusinessDate() {
        Instant paidAt =
            Instant.parse("2026-11-29T02:15:00Z");
        LocalDate businessDate =
            LocalDate.parse("2026-11-29");
        assertEquals(9, paidAt.atZone(
            java.time.ZoneId.of("Asia/Ho_Chi_Minh"))
            .getHour());
        assertEquals(LocalDate.of(2026, 11, 29),
            businessDate);
    }
}
~~~

Test ở tầng Java chứng minh một phần contract, chưa chứng minh mapping của driver. Cần chạy integration tests với phiên bản thật của MongoDB, Redis, Cassandra và Neo4j, nhất là precision, codec, CQL types, Neo4j temporal properties, transaction và hành vi đọc lại sau failover.

### 9.5. Kiểm thử xuyên phiên bản serializer

Khi thay thư viện, test cả:

~~~text
Old writer -> Old reader  (baseline)
Old writer -> New reader  (backward-read compatibility)
New writer -> New reader  (candidate)
New writer -> Old reader  (rollback compatibility, nếu cần)
~~~

Trong các phép thử, so **domain value**, không chỉ bytes. Nhưng nếu bytes là contract công khai (chẳng hạn key encoding hoặc định dạng message được hệ khác phụ thuộc), cũng phải có kiểm thử ở mức biểu diễn. Đưa vào dữ liệu lịch sử từng được ghi sai để phát hiện thay đổi tương thích có thể ảnh hưởng người dùng thật.

## 10. Xây dựng guardrail trong code và vận hành

### 10.1. Value object thay cho primitive không có ngữ nghĩa

Không nhất thiết phải thiết kế một lớp lớn cho từng field, nhưng các loại giá trị nguy hiểm nên có **value object hoặc DTO được validate**:

- Money chứa currency, amount/scale và phương thức tính/so sánh đúng.
- BusinessCode chứa chuỗi đã kiểm tra theo policy, không phải một long.
- BusinessDate là LocalDate, khác với event Instant.
- ExpirationPolicy tách thời hạn nghiệp vụ khỏi TTL kỹ thuật.
- Version/sequence là số nguyên có bất biến riêng, không dùng thay business ID.

Ví dụ chỉ cho phép mã dạng **chữ in hoa ASCII, số và dấu gạch nối**, dài 3–32 ký tự (một chính sách minh họa, không áp dụng cho mọi miền):

~~~java
import java.util.Objects;
import java.util.regex.Pattern;

public record BusinessCode(String value) {
    private static final Pattern ALLOWED =
        Pattern.compile("[A-Z0-9][A-Z0-9-]{2,31}");

    public BusinessCode {
        Objects.requireNonNull(value);
        if (!ALLOWED.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "Invalid business code");
        }
    }
}
~~~

Mã **"000042"** hợp lệ và được giữ nguyên; mã **"ab-01"** bị từ chối trong policy minh họa này. Nếu nghiệp vụ cho phép mã chữ thường hoặc Unicode, **đổi hợp đồng và test**, không áp dụng regex trên một cách máy móc. Không biến validation thành quy tắc chuẩn hóa làm mất ký tự mà người dùng đã nhập hợp lệ.

### 10.2. Kiểm soát giờ dân sự không đơn nghĩa

Khi người dùng chọn giờ địa phương và vùng có DST, một local datetime có thể tương ứng **0, 1 hoặc 2 offset**. Ví dụ hàm kiểm tra không chấp nhận trường hợp chưa rõ:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public final class StrictLocalTimeResolver {
    public static Instant resolve(
        LocalDateTime local, ZoneId zone
    ) {
        List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);
        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                "Ambiguous or nonexistent local time");
        }
        return local.atOffset(offsets.get(0)).toInstant();
    }
}
~~~

Đây chỉ là **một chính sách**: từ chối giờ mơ hồ/không tồn tại để yêu cầu người dùng hoặc nghiệp vụ quyết định. Một hệ thống đặt lịch có thể có chính sách khác (chọn offset sớm/muộn hoặc đẩy tới thời điểm hợp lệ), nhưng phải nêu ra và test. Không đổi timezone server mà bỏ qua cách diễn giải dữ liệu lịch sử.

### 10.3. Giới hạn dữ liệu ở ranh giới API

Tại REST/message endpoint, validate:

1. Currency thuộc tập được hỗ trợ; số tiền có scale/precision hợp lệ, không vượt miền.
2. Time string tuân định dạng ISO 8601 phù hợp; event timestamp phải mang offset/UTC, business date là date thuần.
3. Business ID là chuỗi và có độ dài, alphabet, phạm vi, normalization policy rõ.
4. Không tự ép số, ngày hoặc mã từ các kiểu JSON khác schema; trả lỗi validation thay vì làm tròn/sửa ngầm.
5. Nếu phía nhận dùng JavaScript, định nghĩa cách gửi số nguyên lớn và số thập phân chính xác.

**Không log payload tài chính hoặc định danh thô** để chẩn đoán. Log dạng có cấu trúc chỉ cần operation ID, loại validation error, phiên bản schema và trace ID ngẫu nhiên không chứa dữ liệu người dùng.

### 10.4. Đo các bất biến khi vận hành

| Metric hoặc kiểm tra | Cảnh báo cần phát hiện |
| --- | --- |
| money_validation_reject_total | Số tiền ngoài scale/currency policy tăng đột biến |
| amount_overflow_total | Một phép toán integer vượt miền |
| timestamp_parse_error_total | Timestamp sai format, thiếu offset hoặc nhầm đơn vị |
| unknown_timezone_total | ZoneId không hợp lệ hoặc local datetime mơ hồ |
| business_code_validation_total | Business ID bị ép sai hoặc không đúng grammar |
| canonical_key_collision_total | Hai ID hợp lệ khác nhau thành cùng canonical key |
| old_format_read_total | Còn dữ liệu phiên bản cũ sau migration |
| roundtrip_mismatch_total | Dữ liệu khác sau ghi/đọc ở một phiên bản driver |

Những tên metric chỉ là ví dụ. Nhãn nên là operation, schema_version, error_category từ tập giá trị hữu hạn; không dùng số tiền cụ thể, business ID hoặc email làm label.

## 11. Ba tình huống phân tích từ sản phẩm thực tế

### Tình huống A: giá tổng bị lệch sau khi đổi serializer Redis

Một dịch vụ lưu giá cache dưới dạng chuỗi **"159900"**, ý nghĩa là minor units của VND. Sau khi chuyển serializer, client mới đọc giá thành số rồi dùng công thức hiển thị như thể đơn vị là phần trăm của currency có hai chữ số thập phân. API bắt đầu trả **1599.00** thay vì **159900 VND**.

**Nguyên nhân gốc:** không giữ currency/scale trong schema cache, khiến consumer tự suy đơn vị. Đây là lỗi hợp đồng biểu diễn, không phải Redis làm mất giá trị 159900.

**Cách sửa:** quy định cache payload có amountMinor và currency, codec version rõ ràng; golden fixture được ghi bởi serializer cũ và đọc bởi serializer mới; test so số tiền theo domain, không chỉ so JSON. Khi chốt thanh toán, dùng nguồn giá có bảo đảm nghiệp vụ phù hợp thay vì tin cache có thể stale.

### Tình huống B: ngày kết sổ bị lệch sau triển khai đa vùng

Ứng dụng lưu ngày kết sổ **2026-11-29** thành timestamp ở **00:00 UTC**. Người dùng tại vùng có offset âm hiển thị thành tối ngày **2026-11-28**, rồi ứng dụng nhóm doanh thu vào sai ngày.

**Nguyên nhân gốc:** nhầm business LocalDate với Instant. Lưu 00:00Z đã áp đặt một thời điểm mà nghiệp vụ không hề yêu cầu.

**Cách sửa:** dùng kiểu date hoặc ISO YYYY-MM-DD cho ngày nghiệp vụ; nếu cần quy đổi sang khoảng thời gian của ngày theo khu vực, xác định ZoneId, start/end boundary và quy tắc DST. Test qua nhiều timezone và ngày chuyển DST. Không đơn thuần tăng hoặc giảm một ngày cho tất cả bản ghi lịch sử.

### Tình huống C: mã đơn bị trùng sau chuẩn hóa

Dữ liệu cũ có hai mã **"AB-01"** và **"ab-01"** được coi là khác nhau. Một lớp mapping mới tự lowercase cả hai trước khi ghi, làm hai mã cùng trở thành **"ab-01"**.

**Nguyên nhân gốc:** thay đổi chính sách identity mà không di trú dữ liệu và không đánh giá uniqueness theo tenant.

**Cách sửa:** giữ representation gốc, xác định canonicalization thật sự được yêu cầu, kiểm tra collision trên toàn bộ dữ liệu liên quan, quyết định xử lý theo nghiệp vụ rồi mới áp dụng constraint/index và rollout. Nếu chính sách yêu cầu phân biệt hoa/thường, loại bỏ bước lowercase sai khỏi adapter.

### Ma trận chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| Tổng tiền lệch vài đơn vị nhỏ | Double, rounding hoặc scale khác | Đường parse/serialize, BigDecimal policy và dữ liệu gốc |
| API hiển thị giá sai 100 lần | Không lưu currency/scale hoặc chia sai minor units | Schema và serializer trước/sau |
| Thời điểm cách nhau nhiều năm | Nhầm epoch seconds/millis | Tên field, đơn vị và conversion |
| Ngày sinh lùi một ngày | Lưu LocalDate dưới Instant rồi đổi zone | Domain type và timezone hiển thị |
| Lịch hẹn trùng hoặc không có giờ | DST overlap/gap | LocalDateTime, ZoneId và offset policy |
| ID mất số 0 đầu | Parse numeric hoặc JSON number | Contract ID, codec, dữ liệu nguồn |
| ID trùng sau migration | Normalization hoặc compound key collision | Unique scope, canonicalization và kiểm tra toàn bộ dữ liệu |
| Query giá sort sai | Lưu số theo text không chuẩn | Kiểu field, query plan và thứ tự so sánh |
| Redis GET trả nil dù key vẫn có | Key serializer đổi format | Bytes key cũ/mới và codec |
| Cassandra INSERT cùng ID không báo duplicate | Nhầm primary key với conditional insert | CQL IF NOT EXISTS và kết quả LWT |
| Neo4j số tiền có phần lẻ bị sai | Lưu Float thay vì giá trị chính xác | Schema property và Java mapping |

## 12. Bài thực hành: rà soát biểu diễn dữ liệu của dịch vụ đơn hàng

Giả sử hệ thống Java dùng MongoDB làm nguồn đơn hàng, Redis làm cache, Cassandra lưu lịch sử sự kiện và Neo4j lưu quan hệ Customer–Order. Một bản dữ liệu cũ như sau:

~~~json
{
  "orderCode": 42,
  "tenantId": "T1",
  "total": 12.345,
  "currency": null,
  "paidLocal": "2026-11-29 09:15",
  "businessDay": "2026-11-29"
}
~~~

Đây là **dữ liệu có vấn đề**, không đủ căn cứ để chuyển đổi lossless. Tình huống kiểm thử giả định nhóm nghiệp vụ cung cấp thêm tài liệu: orderCode phải rộng 6 ký tự với số 0 đầu, currency là USD và tổng tiền cần chốt ở 2 chữ số thập phân theo chính sách HALF_UP; paidLocal thuộc Asia/Ho_Chi_Minh. Chỉ khi có nguồn xác thực như vậy mới được backfill theo quy tắc.

### Nhiệm vụ 1 — Chỉ ra thông tin chưa đủ

Ghi rõ vì sao không thể tự suy:

- Currency từ con số total.
- Rounding từ total 12.345 (có thể là số nhập sai hoặc phần tính toán trung gian).
- ZoneId từ paidLocal.
- Độ rộng của orderCode từ số nguyên 42.

Phân biệt những gì có trong record với thông tin bổ sung được tài liệu nghiệp vụ chứng minh; không tự giả định chuẩn hóa.

### Nhiệm vụ 2 — Thiết kế schema đích

Đề xuất:

~~~json
{
  "externalCode": "000042",
  "tenantId": "T1",
  "amountMinor": 1235,
  "currency": "USD",
  "paidAt": "2026-11-29T02:15:00Z",
  "businessDate": "2026-11-29",
  "representationVersion": 2
}
~~~

**AmountMinor 1235** chỉ đúng nếu quy tắc HALF_UP ở 2 chữ số được xác nhận cho trường total 12.345. Không tự áp dụng HALF_UP cho mọi loại khoản tiền hoặc dữ liệu ghi ở thời kỳ khác. Trong pipeline thật, cần dữ liệu gốc đủ chính xác để tính lại thay vì làm tròn từ double đã chứa sai số.

### Nhiệm vụ 3 — Chọn kiểu trên từng datastore

Thiết kế cách lưu:

1. MongoDB: Int64 amountMinor, String currency/externalCode, BSON Date paidAt và businessDate theo schema, compound unique index (tenantId, externalCode).
2. Redis: payload cache versioned, amountMinor được parse chính xác, giữ key codec và TTL rõ ràng; không dùng cache làm nguồn chân lý cho giá thanh toán.
3. Cassandra: bigint amount_minor, text external code/currency, timestamp paid_at, date business_date; partition key phù hợp truy vấn và LWT nếu cần create-once.
4. Neo4j: Integer amountMinor, String externalCode/currency, datetime paidAt, date businessDate, constraint đúng phạm vi tenant và graph relations dựa trên business ID.

### Nhiệm vụ 4 — Viết unit và integration tests

Tối thiểu thử:

- Giá USD 12.34, 12.345, 0, số âm, số gần biên long.
- Timestamp UTC và hiển thị +07:00, ngày theo lịch, epoch units và độ chính xác mili giây.
- Code "000042", "42", ID rất dài, case policy và duplicate trong tenant.
- Old-write/new-read, new-write/old-read khi nâng serializer.
- Dữ liệu cũ không có currency hoặc timezone: đánh dấu không đủ bằng chứng, không âm thầm gán mặc định.
- Race condition khi hai yêu cầu tạo cùng business code, bảo đảm uniqueness ở datastore.

### Nhiệm vụ 5 — Migration rehearsal

Trên dữ liệu giả lập:

1. Thêm field mới, đọc cả hai format có kiểm soát.
2. Backfill theo batch với checkpoint, chỉ chuyển record có metadata đáng tin.
3. Phân loại record không thể tái dựng (UNKNOWN_CURRENCY, UNKNOWN_ZONE, AMBIGUOUS_CODE, ROUNDING_CONFLICT).
4. Kiểm tra tổng tiền theo currency, count theo tenant, uniqueness, ngày giao dịch và log đối chiếu không chứa PII.
5. Canary ghi format mới và thử rollback với consumer cũ.

### Tiêu chí hoàn thành

| Nhóm | Tiêu chí |
| --- | --- |
| Tính đúng tiền | Không dùng floating point cho số tiền cần chính xác; currency/scale/rounding minh bạch |
| Thời gian | Tách Instant, LocalDate và lịch theo ZoneId; test DST/precision/epoch units |
| Mã nghiệp vụ | Bảo toàn ký tự, leading zeros và uniqueness scope |
| Codec | Round trip trên Java/driver/JSON không thay đổi ý nghĩa |
| Legacy data | Không đoán giá trị gốc khi đã mất thông tin |
| Migration | Có backfill idempotent, collision checks, rollback policy |
| Quan sát | Có metric lỗi kiểu/precision, không log dữ liệu nhạy cảm |

## 13. Câu hỏi tự kiểm tra

1. Tại sao làm tròn double về hai chữ số lúc hiển thị không chứng minh số tiền đã được lưu chính xác?
2. Khi nào integer minor units tốt hơn BigDecimal? Khi nào cần BigDecimal hoặc số nguyên vượt long?
3. Vì sao một phép chuyển double đã lưu sang Decimal128 không tự phục hồi được decimal ban đầu?
4. Đối với một lịch hẹn lúc 01:30 ở vùng chuyển DST, cần thêm thông tin hoặc chính sách gì?
5. Vì sao LocalDate cho ngày sinh khác Instant cho thời điểm đăng nhập?
6. Cassandra timestamp hoặc BSON Date có lưu được mọi nanosecond của Java Instant không?
7. Vì sao Redis TTL không nên thay business expiration khi xử lý giao dịch quan trọng?
8. Nếu orderCode = "000042", tại sao lưu dưới dạng long có thể không đúng dù mã chỉ chứa chữ số?
9. Vì sao dùng lowercase cho tất cả mã có thể tạo collision?
10. Tại sao PRIMARY KEY Cassandra và unique constraint của MongoDB/Neo4j không có cùng hành vi khi INSERT lặp?
11. Vì sao Neo4j internal element ID không phải khóa nghiệp vụ ổn định?
12. Khi dữ liệu legacy thiếu currency và timezone, điều kiện nào cho phép backfill mà không đoán?
13. Tại sao phải kiểm tra cả new-write/old-read trước khi cho phép rollback ứng dụng?
14. Phép thử nào phát hiện JSON number mất chính xác dù database lưu Int64 đúng?

## 14. Kết luận thực hành

Một biểu diễn lưu trữ chỉ đúng khi giữ nguyên **ngữ nghĩa đã cam kết**, chứ không chỉ bảo toàn một giá trị có thể parse. Với tiền, phải giữ đơn vị, độ chính xác, scale và quy tắc rounding. Với thời gian, phải phân biệt instant, ngày theo lịch, giờ địa phương, timezone và precision. Với mã nghiệp vụ, phải bảo toàn ký tự, canonicalization và phạm vi duy nhất.

Trên MongoDB, Redis, Cassandra và Neo4j, lựa chọn kiểu dữ liệu luôn gắn với driver, serializer, schema, index, consistency và cách truy vấn. Hãy dùng value object/validation ở Java, round-trip tests xuyên nhiều client, invariant checks và migration có bằng chứng. Khi thông tin đã mất, **đừng tạo lại bằng phỏng đoán**: xác minh từ nguồn nghiệp vụ hoặc công khai trạng thái chưa thể khôi phục chính xác. Đây là cách ngăn một lỗi biểu diễn nhỏ trở thành sai lệch tiền, lịch hoặc định danh ở quy mô toàn hệ thống.
