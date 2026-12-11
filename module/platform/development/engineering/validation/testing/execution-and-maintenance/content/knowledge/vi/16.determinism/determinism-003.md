# Quản lý timezone, locale, DST và định dạng ngày giờ

Ngày giờ là nguồn gây lỗi khó tái hiện trong test vì kết quả phụ thuộc vào nhiều yếu tố ngoài dữ liệu nghiệp vụ: timezone của máy chạy, quy tắc giờ mùa hè (DST), locale, phiên bản dữ liệu timezone, đồng hồ hệ thống và cách parse/format. Một test Pass trên máy developer ở UTC có thể Fail trên CI ở timezone khác; một lịch chạy đúng trong tháng này có thể lệch một giờ khi đi qua thời điểm chuyển DST.

Muốn kết quả kiểm thử có thể tái lập, cần tách biệt **thời điểm tuyệt đối**, **ngày giờ địa phương**, **timezone**, **locale** và **định dạng hiển thị**. Test nên dùng clock có thể điều khiển, khai báo timezone/locale rõ ràng, kiểm tra các ranh giới lịch và lưu metadata môi trường để biết quy tắc nào đã được áp dụng.

Bài viết tập trung vào cách quản lý timezone, locale, DST và định dạng ngày giờ trong test operations. Ví dụ sử dụng Java Time API, JUnit và một số cấu hình môi trường phổ biến; nguyên tắc tương tự áp dụng cho các runtime khác.

## 1. Phân biệt instant, local date-time, timezone và locale

Trước khi viết test, cần xác định giá trị đang biểu diễn điều gì. Nhiều lỗi xuất hiện vì một giá trị ngày giờ không có timezone bị xem như một thời điểm tuyệt đối.

| Khái niệm | Ý nghĩa | Java type thường dùng |
|---|---|---|
| Instant | Một thời điểm trên timeline toàn cầu. | Instant |
| LocalDate | Ngày lịch, không kèm giờ hoặc timezone. | LocalDate |
| LocalTime | Giờ trong ngày, không kèm ngày hoặc timezone. | LocalTime |
| LocalDateTime | Ngày và giờ trên đồng hồ địa phương, chưa xác định timezone. | LocalDateTime |
| OffsetDateTime | Ngày giờ kèm UTC offset tại thời điểm đó. | OffsetDateTime |
| ZonedDateTime | Ngày giờ kèm timezone region và quy tắc của vùng đó. | ZonedDateTime |
| ZoneId | Định danh timezone, thường theo IANA/TZDB. | ZoneId |
| ZoneOffset | Độ lệch cố định so với UTC tại một thời điểm. | ZoneOffset |
| Locale | Ngôn ngữ, vùng văn hóa và quy ước hiển thị. | Locale |

Ví dụ, 2026-12-11T09:00 là một LocalDateTime. Nếu không biết timezone, không thể xác định duy nhất nó tương ứng với instant nào. Cùng giờ địa phương 09:00 ở Ho Chi Minh City và London là hai thời điểm khác nhau.

### 1.1. Instant và local time giải quyết hai bài toán khác nhau

Dùng Instant khi cần ghi nhận một sự kiện đã xảy ra: thanh toán được chấp nhận, file được tải xuống, request được nhận hoặc transaction commit.

Dùng LocalDate khi nghiệp vụ là ngày lịch, ví dụ ngày sinh, ngày nghỉ hoặc ngày hóa đơn. Ngày sinh không phải một instant lúc nửa đêm UTC; chuyển nó qua timezone có thể làm đổi ngày.

Dùng LocalDateTime kết hợp ZoneId khi nghiệp vụ yêu cầu một giờ địa phương theo lịch, ví dụ cuộc họp lúc 09:00 tại một thành phố hoặc lịch chạy mỗi ngày lúc 02:30 theo timezone của khách hàng.

### 1.2. Offset không thay thế timezone region

+07:00 mô tả độ lệch cố định so với UTC. Asia/Ho_Chi_Minh mô tả một vùng timezone có quy tắc lịch sử và có thể thay đổi theo quyết định pháp lý.

Một offset đủ để xác định instant của một timestamp đã xảy ra. Nhưng khi tính lịch trong tương lai, cần ZoneId vì offset có thể thay đổi theo DST hoặc thay đổi chính sách timezone.

### 1.3. Locale không phải timezone

Locale quyết định cách biểu diễn ngôn ngữ và văn hóa: thứ tự ngày/tháng/năm, tên tháng, dấu phân cách số, lịch hoặc quy ước 12/24 giờ. Timezone quyết định cách chuyển instant thành giờ địa phương.

Một người có thể dùng locale vi-VN nhưng đang ở America/Los_Angeles; cũng có thể dùng locale en-GB ở Asia/Ho_Chi_Minh. Không suy ra timezone từ locale hoặc ngôn ngữ trình duyệt.

## 2. Chọn mô hình ngày giờ cho từng loại dữ liệu

Một schema hoặc API tốt cần thể hiện đúng ý nghĩa của giá trị.

| Nhu cầu nghiệp vụ | Mô hình nên cân nhắc | Lưu ý |
|---|---|---|
| Thời điểm tạo/cập nhật record | Instant hoặc timestamp có timezone | Lưu thời điểm tuyệt đối. |
| Ngày sinh, ngày nghỉ, ngày hiệu lực theo lịch | LocalDate / SQL DATE | Không tự chuyển qua UTC. |
| Giờ mở cửa hằng ngày | LocalTime + ZoneId của địa điểm | Có thể cần xử lý ngày lễ và DST. |
| Cuộc hẹn theo giờ địa phương | LocalDateTime + ZoneId | Cần policy cho giờ không tồn tại/trùng lặp. |
| Lịch lặp hằng tuần | Quy tắc lịch + ZoneId | Không cộng cố định 7×24 giờ nếu cần giữ giờ địa phương. |
| Log và event xuyên service | Instant + metadata timezone khi cần hiển thị | Dùng UTC cho timestamp chuẩn. |
| Ngày giờ nhập từ người dùng | Giá trị parse + locale/timezone được chọn rõ | Không dùng default của máy server. |

Không ép tất cả thành timestamp UTC. Làm vậy có thể phá ý nghĩa của ngày lịch hoặc giờ mở cửa. Ngược lại, không lưu LocalDateTime trần cho một sự kiện cần xác định duy nhất trên timeline.

### 2.1. Ví dụ chọn kiểu dữ liệu

- “Đơn hàng được tạo lúc nào?” → Instant.
- “Ngày giao hàng dự kiến là ngày nào?” → LocalDate nếu chỉ quan tâm ngày tại địa điểm giao.
- “Cửa hàng mở lúc mấy giờ?” → LocalTime cùng timezone của cửa hàng.
- “Cuộc hẹn lúc 09:00 ngày 20/03 tại Paris” → LocalDateTime + Europe/Paris.
- “Người dùng chọn 09:00 theo giờ của họ” → giữ ZoneId của người dùng cùng quy tắc chuyển đổi.

Việc chọn kiểu đúng giúp API, database và test không phải đoán ý nghĩa của chuỗi ngày giờ.

## 3. Timezone region, UTC offset và dữ liệu IANA

Timezone region là định danh như Asia/Ho_Chi_Minh, Europe/Paris hoặc America/New_York. Các định danh này được duy trì trong cơ sở dữ liệu timezone thường gọi là IANA Time Zone Database (TZDB).

### 3.1. Vì sao không nên hardcode offset?

Một ứng dụng có thể thấy timezone của một vùng đang là +01:00, nhưng vùng đó có thể chuyển sang +02:00 vào mùa hè. Nếu lịch tương lai được tính bằng offset cố định, giờ địa phương sẽ bị lệch sau khi DST bắt đầu hoặc kết thúc.

Ví dụ, một cuộc họp định kỳ lúc 09:00 theo giờ địa phương ở Paris cần tiếp tục là 09:00 sau khi chuyển DST. Instant tương ứng sẽ thay đổi theo offset của từng ngày.

### 3.2. Dùng ZoneId thay vì chuỗi offset cố định

~~~java
ZoneId hoChiMinh = ZoneId.of("Asia/Ho_Chi_Minh");
ZoneId paris = ZoneId.of("Europe/Paris");

Instant eventTime = Instant.parse("2026-12-11T02:00:00Z");

ZonedDateTime localParis = eventTime.atZone(paris);
ZonedDateTime localHoChiMinh = eventTime.atZone(hoChiMinh);
~~~

Hai ZonedDateTime biểu diễn cùng một instant nhưng có local date-time và offset khác nhau.

### 3.3. Kiểm tra ZoneId hợp lệ

Không nhận một chuỗi timezone bất kỳ rồi âm thầm thay bằng UTC nếu parse thất bại. Với input do người dùng chọn, trả validation error rõ ràng. Với cấu hình hệ thống, fail fast khi ZoneId không hợp lệ để tránh ghi dữ liệu sai.

Nếu sản phẩm chỉ cho phép một tập timezone, kiểm tra membership trong danh sách đã được phê duyệt. Nếu cho phép IANA ZoneId rộng hơn, vẫn cần kiểm tra tên và policy tương ứng.

### 3.4. Alias và định danh chuẩn

Một số timezone có alias hoặc tên cũ. Nên thống nhất định danh chuẩn trong API và database, đồng thời có quy tắc chuyển đổi alias khi đọc dữ liệu cũ. Không so sánh timezone bằng chuỗi tùy ý nếu hai tên có thể đại diện cùng quy tắc.

## 4. DST: giờ không tồn tại và giờ xuất hiện hai lần

DST tạo ra hai tình huống đặc biệt khi đồng hồ địa phương chuyển giờ.

- **Gap:** đồng hồ nhảy về phía trước, một khoảng giờ địa phương không tồn tại.
- **Overlap:** đồng hồ lùi lại, một khoảng giờ địa phương xuất hiện hai lần với hai offset khác nhau.

Đây là lý do một LocalDateTime cộng ZoneId đôi khi chưa xác định duy nhất instant.

### 4.1. Gap khi đồng hồ nhảy về phía trước

Giả sử đồng hồ chuyển từ 01:59:59 sang 03:00:00. Giờ địa phương từ 02:00 đến 02:59 không tồn tại. Lịch chạy lúc 02:30 trong ngày đó cần có policy:

- Bỏ qua lần chạy.
- Chạy ngay khi giờ hợp lệ tiếp theo bắt đầu.
- Dịch giữ phút tương đối, ví dụ 02:30 thành 03:30.
- Đánh dấu lịch không hợp lệ và yêu cầu người dùng chọn lại.

Không có một policy đúng cho mọi nghiệp vụ. Ví dụ lịch nhắc uống thuốc, lịch giao dịch và lịch batch có thể cần quy tắc khác nhau.

### 4.2. Overlap khi đồng hồ lùi lại

Khi đồng hồ quay lùi, một giờ địa phương có thể xảy ra hai lần. Ví dụ 01:30 có thể tương ứng với hai instant khác nhau, một instant trước khi chuyển offset và một instant sau đó.

Policy có thể là:

- Chọn lần xuất hiện đầu tiên.
- Chọn lần xuất hiện thứ hai.
- Chạy cả hai lần nếu nghiệp vụ yêu cầu.
- Chỉ chạy một lần theo idempotency key của ngày lịch.

Nếu không định nghĩa, job scheduler có thể chạy trùng hoặc bỏ lỡ một lần.

### 4.3. Kiểm tra gap/overlap bằng Java ZoneRules

~~~java
ZoneId zone = ZoneId.of("Europe/Paris");
LocalDateTime local = LocalDateTime.of(2026, 3, 29, 2, 30);

List<ZoneOffset> offsets =
    zone.getRules().getValidOffsets(local);

if (offsets.isEmpty()) {
    // Gap: local time không tồn tại trong timezone này.
    ZoneOffsetTransition transition =
        zone.getRules().getTransition(local);
    // Áp dụng policy của nghiệp vụ.
} else if (offsets.size() == 2) {
    // Overlap: có hai offset hợp lệ.
    ZoneOffset earlier = offsets.get(0);
    ZoneOffset later = offsets.get(1);
    // Chọn offset theo policy đã định nghĩa.
} else {
    // Một offset hợp lệ: thời gian địa phương bình thường.
}
~~~

Ngày trong ví dụ minh họa một transition của Europe/Paris; test thực tế nên lấy ngày transition từ dữ liệu TZDB của runtime đang pin thay vì giả định mọi năm đều có cùng ngày.

ZoneRules.getValidOffsets giúp phân biệt ba trường hợp: không có offset hợp lệ, một offset hoặc hai offset. Test cần assert policy được áp dụng chứ không chỉ assert code không ném exception.

## 5. Thiết kế policy cho lịch chạy qua DST

Lịch lặp thường có ý nghĩa theo giờ địa phương, không phải theo khoảng thời gian tuyệt đối.

### 5.1. Lặp theo giờ địa phương khác với lặp mỗi 24 giờ

Hai yêu cầu sau khác nhau:

- “Chạy mỗi 24 giờ”: khoảng cách giữa các lần chạy là 24 giờ tuyệt đối.
- “Chạy mỗi ngày lúc 09:00 tại địa phương”: giờ trên đồng hồ địa phương luôn là 09:00, nên khoảng cách giữa hai lần chạy có thể là 23 hoặc 25 giờ quanh DST.

Test phải phản ánh đúng contract. Không dùng previousInstant.plus(Duration.ofDays(1)) nếu yêu cầu thực sự là giữ giờ địa phương mỗi ngày.

### 5.2. Lưu lịch định kỳ

Một lịch địa phương có thể cần lưu:

- Local time, ví dụ 09:00.
- Recurrence rule, ví dụ mỗi ngày làm việc.
- ZoneId, ví dụ Europe/Paris.
- Policy khi gặp gap.
- Policy khi gặp overlap.
- Ngày bắt đầu và ngày kết thúc.
- Phiên bản hoặc trạng thái lịch.

Khi tính lần chạy kế tiếp, áp dụng timezone rules của ngày đích. Nếu chỉ lưu offset hiện tại, hệ thống không thể tái tạo đúng quy tắc tương lai.

### 5.3. Idempotency cho scheduler

Nếu overlap policy cho phép hai instant cùng ứng với một giờ địa phương, hoặc scheduler retry sau khi timeout, cần khóa idempotency. Key có thể dựa trên schedule ID và occurrence identity theo policy.

Không dùng timestamp đến millisecond làm khóa duy nhất nếu scheduler có thể tạo lại cùng occurrence với thời gian khác do retry.

## 6. Dùng Clock có thể điều khiển trong test

Một test gọi trực tiếp now() thường phụ thuộc thời điểm thực thi. Điều này khiến test khó tái lập và dễ thất bại gần nửa đêm, cuối tháng hoặc thời điểm DST.

### 6.1. Inject Clock thay vì gọi system clock trực tiếp

~~~java
public final class ExpirationService {
    private final Clock clock;

    public ExpirationService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
~~~

Production có thể inject Clock.systemUTC(). Test có thể inject clock cố định.

~~~java
Instant fixedInstant = Instant.parse("2026-12-11T02:00:00Z");
Clock fixedClock = Clock.fixed(fixedInstant, ZoneOffset.UTC);

ExpirationService service = new ExpirationService(fixedClock);

assertTrue(service.isExpired(
    Instant.parse("2026-12-11T01:59:59Z")
));
~~~

Test không phụ thuộc đồng hồ máy. Cùng một input và clock sẽ tạo cùng kết quả.

### 6.2. Clock cố định cho ngày địa phương

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant fixedInstant = Instant.parse("2026-12-10T17:30:00Z");

Clock localClock = Clock.fixed(fixedInstant, zone);
LocalDate today = LocalDate.now(localClock);

assertEquals(LocalDate.of(2026, 12, 11), today);
~~~

LocalDate.now(clock) dùng timezone của Clock. Điều này giúp test rõ ràng về ngày địa phương cần kiểm tra.

### 6.3. Test clock có thể tiến lên

Với logic cần kiểm tra hết hạn hoặc retry, có thể dùng Clock wrapper có thể điều khiển hoặc thư viện test clock. Tránh dùng Thread.sleep để chờ đồng hồ thật tiến lên.

Nếu test dùng scheduler hoặc asynchronous timer, inject cả clock và scheduler/executor để kiểm soát thời gian và thứ tự callback. Fake clock chỉ thay đổi thời gian logic; nó không tự làm thread thực thức dậy nếu scheduler vẫn dựa vào thời gian hệ thống.

### 6.4. Không để static global clock gây nhiễm test

Tránh thay đổi một biến static dùng chung cho cả suite. Test chạy song song có thể ghi đè clock của nhau. Ưu tiên inject dependency theo object/test context. Nếu buộc phải thay global default, cần serialize test và khôi phục trong teardown, nhưng đây thường là dấu hiệu thiết kế nên cải thiện.

## 7. Tách wall clock và monotonic clock

Wall clock biểu diễn ngày giờ theo lịch và có thể được đồng bộ hoặc điều chỉnh. Monotonic clock đo thời gian trôi qua và không lùi do chỉnh giờ hệ thống.

### 7.1. Dùng wall clock cho timestamp nghiệp vụ

Dùng Instant hoặc clock thời gian thực để ghi nhận thời điểm event xảy ra. Timestamp này cần đối chiếu giữa service, database và log.

### 7.2. Dùng monotonic clock cho duration và timeout

Trong Java, System.nanoTime() phù hợp để đo duration và tính deadline trong process. Không dùng Instant.now() trừ nhau để đo timeout nếu hệ thống có thể điều chỉnh đồng hồ.

~~~java
long started = System.nanoTime();

// Thực hiện thao tác cần đo.

long elapsedNanos = System.nanoTime() - started;
Duration elapsed = Duration.ofNanos(elapsedNanos);
~~~

### 7.3. Clock skew giữa nhiều service

Hai máy có thể có wall clock lệch nhau. Khi so sánh timestamp từ nhiều service, cần biết độ lệch đồng hồ và nguồn đồng bộ thời gian. Dùng trace/span và correlation ID để nối sự kiện, không suy ra causal ordering chỉ từ timestamp nếu clock skew có thể đảo thứ tự.

## 8. Quản lý timezone trong môi trường chạy

Mặc định timezone có thể được lấy từ OS, container, JVM hoặc runtime. Nếu test không khai báo rõ, kết quả có thể thay đổi theo runner.

### 8.1. Khai báo timezone của process

Với Java, có thể đặt default timezone bằng JVM option:

~~~bash
-Duser.timezone=UTC
~~~

Với container Linux, có thể khai báo:

~~~yaml
environment:
  TZ: UTC
~~~

Đây là lớp bảo vệ mặc định cho code còn sử dụng system default. Các API nghiệp vụ quan trọng vẫn nên truyền ZoneId rõ ràng thay vì dựa vào default.

### 8.2. Kiểm tra default timezone khi khởi động test

Có thể ghi nhận:

- ZoneId.systemDefault().
- JVM version.
- OS/container image.
- TZ environment variable.
- TZDB version nếu runtime cung cấp.
- Locale mặc định.

Nếu default khác giá trị mong đợi, test environment có thể fail fast hoặc ghi warning theo policy. Không âm thầm thay timezone trong lúc test đang chạy.

### 8.3. Tránh thay default timezone giữa test

TimeZone.setDefault và Locale.setDefault ảnh hưởng global process. Một test thay default có thể làm test khác đang chạy song song nhận kết quả khác.

Nếu cần kiểm tra behavior dựa trên default, chạy test riêng hoặc đảm bảo không có parallel execution trong phạm vi thay đổi global. Luôn lưu giá trị cũ và khôi phục trong finally/teardown.

## 9. Locale và định dạng hiển thị

Locale ảnh hưởng cách hiển thị ngày, tháng, số và tên thứ. Một instant có thể được trình bày khác nhau tùy locale, nhưng giá trị thời điểm không thay đổi.

### 9.1. Chọn locale rõ ràng

~~~java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale britishEnglish = Locale.forLanguageTag("en-GB");
Locale usEnglish = Locale.forLanguageTag("en-US");
~~~

Dùng locale được truyền từ user preference hoặc application configuration. Không giả định locale của browser, JVM hoặc runner chính là locale nghiệp vụ.

### 9.2. Format ngày giờ theo locale

~~~java
Instant instant = Instant.parse("2026-12-11T02:00:00Z");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Locale locale = Locale.forLanguageTag("vi-VN");

DateTimeFormatter formatter =
    DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(locale)
        .withZone(zone);

String display = formatter.format(instant);
~~~

Cùng một instant có thể hiển thị khác theo locale và timezone. Test cần kiểm tra đúng giá trị theo cả hai tham số.

### 9.3. Dùng Locale.ROOT cho dữ liệu máy

Khi format identifier, protocol token hoặc dữ liệu machine-readable, không dùng locale của người dùng. Dùng Locale.ROOT hoặc format không phụ thuộc locale theo contract.

Ví dụ, chuyển chữ hoa/thường bằng locale mặc định có thể tạo kết quả khác nhau trong một số ngôn ngữ. Identifier kỹ thuật nên dùng quy tắc ổn định thay vì locale UI.

### 9.4. Locale hiển thị khác collation database

Locale formatting không tự quyết định cách database sort hoặc compare text. Database collation là một cấu hình riêng. Nếu test tìm kiếm/sắp xếp, kiểm tra cả locale ứng dụng lẫn collation của database khi chúng ảnh hưởng kết quả.

## 10. Parse ngày giờ và kiểm soát định dạng

Parsing cần biết input có timezone hay không, format có rõ ràng không và quy tắc xử lý ngày không hợp lệ là gì.

### 10.1. Ưu tiên format chuẩn cho API

Với timestamp biểu diễn instant, ưu tiên ISO 8601/RFC 3339 có Z hoặc offset rõ ràng, ví dụ:

~~~text
2026-12-11T02:00:00Z
2026-12-11T09:00:00+07:00
~~~

Hai chuỗi trên biểu diễn cùng một instant. Chuỗi 2026-12-11T09:00:00 không có offset nên không xác định được instant nếu không có context timezone.

Với ngày lịch, dùng format date-only như 2026-12-11, không thêm giờ hoặc Z nếu nghiệp vụ chỉ là ngày.

### 10.2. Tránh format mơ hồ

Chuỗi 03/04/2026 có thể là ngày 3 tháng 4 hoặc tháng 3 ngày 4 tùy locale. API machine-to-machine không nên dùng format mơ hồ này.

Nếu phải nhận input địa phương, yêu cầu locale hoặc format rõ ràng. Không đoán thứ tự ngày/tháng từ chuỗi.

### 10.3. Pattern token phân biệt chữ hoa/thường

Trong Java DateTimeFormatter:

| Token | Ý nghĩa |
|---|---|
| MM | Tháng. |
| mm | Phút. |
| HH | Giờ theo hệ 24 giờ. |
| hh | Giờ theo hệ 12 giờ. |
| dd | Ngày trong tháng. |
| uuuu | Proleptic year, phù hợp cho parsing strict. |
| YYYY | Week-based year, không giống calendar year. |
| XXX | Offset dạng ISO có thể gồm Z. |
| VV | Zone ID. |

Dùng nhầm mm thay cho MM hoặc YYYY thay cho uuuu có thể tạo lỗi chỉ xuất hiện gần đầu/cuối năm hoặc khi parse/format.

### 10.4. Parse strict cho dữ liệu cần chính xác

~~~java
DateTimeFormatter inputFormat =
    DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.forLanguageTag("vi-VN"))
        .withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.parse("31/12/2026", inputFormat);
~~~

Strict parsing giúp từ chối ngày không hợp lệ thay vì tự điều chỉnh theo resolver policy. Chọn ResolverStyle theo contract và test rõ những giá trị biên.

### 10.5. Không dùng format hiển thị làm dữ liệu lưu trữ

Chuỗi “11 thg 12, 2026” là định dạng cho người đọc. Nó phụ thuộc locale và dữ liệu CLDR. Lưu giá trị chuẩn như ISO date hoặc epoch/instant, sau đó format ở tầng hiển thị.

## 11. Database và persistence của ngày giờ

Database type có semantics riêng. Cần ánh xạ đúng giữa kiểu ứng dụng và kiểu database.

### 11.1. Phân biệt timestamp có timezone và không timezone

Trong PostgreSQL:

- timestamp with time zone (thường viết timestamptz) biểu diễn một instant; database chuẩn hóa nội bộ và hiển thị theo timezone của session.
- timestamp without time zone lưu các thành phần ngày giờ địa phương, không mang timezone.

Nếu lưu LocalDateTime vào cột không timezone rồi đọc ở một session timezone khác, giá trị vẫn là local fields nhưng cách diễn giải có thể sai nếu code giả định đó là instant.

Các database khác có type semantics riêng. Không suy ra mapping từ tên cột hoặc tên kiểu tương tự.

### 11.2. Ánh xạ theo ý nghĩa

| Java | SQL concept thường phù hợp |
|---|---|
| Instant | Timestamp biểu diễn instant, có semantics timezone phù hợp của engine. |
| LocalDate | DATE. |
| LocalTime | TIME. |
| LocalDateTime | Timestamp không timezone, nếu nghiệp vụ thực sự là local date-time. |
| OffsetDateTime | Timestamp có offset/instant theo hỗ trợ của driver và engine. |
| ZonedDateTime | Thường lưu instant và ZoneId riêng nếu cần giữ vùng timezone. |

Không phải mọi SQL engine đều lưu ZoneId region khi dùng timestamp with timezone. Nếu cần tái tạo lịch địa phương, lưu ZoneId riêng.

### 11.3. Đặt timezone session có chủ đích

Nếu ứng dụng chuẩn hóa instant theo UTC, có thể đặt session timezone UTC để output và SQL expression nhất quán. Tuy nhiên, điều này không thay thế việc xác định timezone nghiệp vụ cho lịch địa phương.

Test nên xác minh timezone của connection/session, đặc biệt khi connection pool tái sử dụng session có thể bị thay đổi bởi một request trước.

### 11.4. Kiểm tra round-trip

Ghi và đọc lại các giá trị ở những trường hợp:

- Instant có offset khác UTC.
- LocalDateTime không có timezone.
- Ngày gần nửa đêm.
- Timestamp có fractional seconds.
- Giá trị quanh DST gap/overlap.
- Date-only không bị đổi ngày.
- Precision bị giới hạn bởi database hoặc driver.

So sánh theo semantics: Instant với Instant, LocalDate với LocalDate. Không so sánh chuỗi format hiển thị nếu đó không phải contract lưu trữ.

## 12. Phiên bản timezone database và cập nhật quy tắc

TZDB được cập nhật khi quốc gia thay đổi luật timezone hoặc DST. Cùng một ZoneId có thể được diễn giải khác giữa hai phiên bản dữ liệu timezone.

### 12.1. Vì sao phiên bản TZDB quan trọng?

Một lịch tương lai được tính hôm nay có thể thay đổi instant tương ứng nếu chính phủ đổi giờ hợp pháp trước ngày diễn ra. Runtime mới có thể dùng TZDB mới trong khi container cũ vẫn giữ dữ liệu trước đó.

Điều này ảnh hưởng:

- Lịch họp hoặc lịch làm việc tương lai.
- Job scheduler.
- Báo cáo theo ngày địa phương.
- Thời điểm hết hạn theo timezone.
- Test snapshot của ZonedDateTime trong tương lai.

### 12.2. Ghi lại runtime và timezone data version

Ghi JDK/runtime version, OS/container image và timezone data version nếu có thể lấy được. Java cung cấp ZoneRulesProvider.getVersions(zoneId) để xem các version rules có sẵn trong provider.

Không phải mọi runtime đều cung cấp cách lấy version giống nhau. Với môi trường khác, dùng metadata từ OS package hoặc image manifest.

### 12.3. Kiểm tra sau khi cập nhật tzdata

Khi nâng JDK hoặc base image, chạy lại các test cho timezone trọng yếu. So sánh instant được tính cho lịch tương lai và những ngày chuyển DST. Nếu kết quả đổi, xác định đó là cập nhật luật hợp lệ hay regression do code.

Không khóa TZDB vĩnh viễn nếu sản phẩm cần tuân thủ luật mới. Pin phiên bản cho khả năng tái lập một run, đồng thời có quy trình cập nhật có kiểm soát.

## 13. Test các ranh giới lịch và trường hợp đặc biệt

Test date-time nên bao phủ các điểm mà quy tắc lịch thay đổi hoặc giá trị thường bị xử lý sai.

### 13.1. Ranh giới ngày và tháng

Kiểm tra:

- 23:59:59 sang 00:00:00.
- Ngày cuối tháng sang ngày đầu tháng.
- Cuối năm sang đầu năm.
- Năm nhuận và ngày 29/02.
- Tháng có 28, 29, 30 và 31 ngày.
- Ngày đầu/cuối kỳ báo cáo.
- Ngày nghỉ và ngày làm việc nếu lịch nghiệp vụ dùng chúng.

### 13.2. DST gap và overlap

Với mỗi timezone có DST trong phạm vi hỗ trợ, kiểm tra:

- Một local time trước transition.
- Một local time nằm trong gap.
- Một local time sau gap.
- Một local time nằm trong overlap.
- Cả hai offset hợp lệ của overlap.
- Lịch định kỳ đi qua transition.

Không giả định mọi timezone đều có DST hoặc chuyển vào cùng ngày. Chọn test vector từ ZoneRules của timezone cụ thể.

### 13.3. Timezone không có DST

Bao gồm ít nhất một timezone không dùng DST trong test matrix. Điều này giúp phát hiện code vô tình áp dụng quy tắc DST cho mọi vùng hoặc hardcode offset thay vì dùng ZoneId.

### 13.4. Leap day và week-based year

Ngày 29/02 chỉ hợp lệ trong năm nhuận. YYYY là week-based year nên có thể khác yyyy gần đầu/cuối năm. Test format và parse ở các ngày cuối tháng 12 và đầu tháng 1.

### 13.5. Leap second và độ chính xác

Phần lớn ứng dụng business sử dụng clock model kiểu POSIX/Unix và không biểu diễn leap second như một giây 23:59:60 thông thường. Nếu nghiệp vụ có yêu cầu độ chính xác thời gian chuyên biệt, cần xác định clock source, timestamp scale và policy riêng; không mặc định mọi runtime xử lý leap second giống nhau.

## 14. Kiểm thử locale và bản địa hóa

Locale test không chỉ là kiểm tra một chuỗi ngày. Nó cần xác minh ngôn ngữ, thứ tự thành phần, tên tháng/thứ, dấu phân cách và format 12/24 giờ.

### 14.1. Chọn bộ locale đại diện

Một matrix có thể gồm:

| Locale | Điểm cần chú ý |
|---|---|
| vi-VN | Tên tháng/thứ tiếng Việt và quy ước ngày/tháng. |
| en-US | Thứ tự tháng/ngày/năm và 12-hour clock trong một số format. |
| en-GB | Thứ tự ngày/tháng/năm và format 24-hour thường gặp. |
| de-DE | Dấu phân cách và tên tháng theo tiếng Đức. |
| Locale RTL | Hướng chữ và cách trình bày ngày giờ nếu sản phẩm hỗ trợ. |

Chọn locale theo phạm vi sản phẩm. Không cần chạy mọi locale trên mọi pull request; dùng smoke matrix và nightly/release matrix phù hợp.

### 14.2. Không hardcode output của thư viện mà không pin môi trường

Tên tháng, dấu câu và khoảng trắng có thể thay đổi theo phiên bản ICU/CLDR hoặc runtime. Nếu test yêu cầu exact string, pin runtime và locale data version, hoặc kiểm tra các phần ổn định theo contract.

Với UI, có thể kiểm tra format tổng quát, ngôn ngữ và giá trị ngày giờ thay vì exact punctuation nếu sản phẩm không cam kết chuỗi cố định.

### 14.3. Tách dữ liệu kỹ thuật và dữ liệu hiển thị

API machine-readable nên trả ISO format ổn định. UI mới chuyển thành locale của người dùng. Không parse lại chuỗi hiển thị để thực hiện phép tính nghiệp vụ.

### 14.4. Kiểm tra calendar system khi có yêu cầu

Locale có thể gắn với calendar khác Gregorian tùy API và cấu hình. Nếu sản phẩm hỗ trợ lịch khác, kiểm tra rõ calendar system và mapping. Không mặc định locale chỉ thay tên tháng hoặc dấu phân cách.

## 15. Test API, log và scheduler

Ngày giờ thường đi qua nhiều service. Cần thống nhất format, timezone và ý nghĩa ở ranh giới API.

### 15.1. API contract

Với timestamp biểu diễn instant, dùng chuỗi ISO 8601/RFC 3339 có Z hoặc offset. Với lịch địa phương, gửi LocalDateTime cùng ZoneId và policy nếu cần.

Ví dụ payload:

~~~json
{
  "scheduledLocalTime": "09:00:00",
  "scheduledDate": "2027-03-29",
  "timeZone": "Europe/Paris",
  "gapPolicy": "SHIFT_TO_NEXT_VALID_TIME",
  "overlapPolicy": "EARLIER_OFFSET"
}
~~~

Đây là ví dụ contract minh họa. Enum policy phải được định nghĩa trong API và có semantics nhất quán giữa client/server.

### 15.2. Log và trace

Log event timestamp theo UTC/Instant để so sánh giữa service. Khi hữu ích cho vận hành, thêm timezone hoặc local representation dưới dạng field riêng. Không chỉ ghi “09:00” mà không biết timezone.

Gắn correlation ID để nối event. Nếu log từ nhiều máy, ghi nguồn đồng hồ và lưu ý clock skew khi điều tra thứ tự.

### 15.3. Scheduler và cron

Cron expression thường có timezone mặc định riêng hoặc dùng timezone hệ thống. Cần cấu hình timezone rõ ràng trong scheduler. Test các lần chạy trước/sau DST và xác minh policy gap/overlap.

Phân biệt scheduler chạy theo UTC với scheduler chạy theo giờ địa phương. Nếu yêu cầu là “09:00 giờ Paris”, cấu hình theo Europe/Paris, không cố định offset hiện tại.

### 15.4. Event timestamp và business date

Event timestamp cho biết khi nào event xảy ra. Business date có thể là ngày nghiệp vụ tại một timezone cụ thể. Hai giá trị này có thể khác nhau quanh nửa đêm. Đặt tên field rõ như occurredAt và businessDate thay vì dùng date chung chung.

## 16. Phân tích lỗi và tránh flaky test

### 16.1. Nguyên nhân thường gặp

- Test gọi system clock thay vì Clock cố định.
- Runner dùng timezone mặc định khác local.
- Test chạy đúng thời điểm qua nửa đêm.
- DST gap/overlap chưa có policy.
- Locale mặc định thay đổi giữa máy.
- Pattern dùng nhầm MM/mm, HH/hh hoặc YYYY/yyyy.
- Database session timezone khác nhau.
- JDK hoặc tzdata được cập nhật.
- Clock skew giữa service làm sai thứ tự log.
- Test dùng fixed sleep cho scheduler.
- Global Locale/TimeZone bị test khác thay đổi song song.

### 16.2. Thông tin cần lưu khi failure

Khi test date-time thất bại, lưu:

- Input date/time.
- Instant kỳ vọng và instant thực tế.
- ZoneId và offset được áp dụng.
- Locale và calendar.
- JVM/runtime và OS/container version.
- TZDB/ICU/CLDR version nếu có.
- Database session timezone.
- Clock source hoặc fixed-clock value.
- Pattern/formatter và resolver style.
- Test run ID, correlation ID và timestamp log.

Không chỉ ghi expected string và actual string. Cần biết quy tắc nào đã tạo ra hai giá trị.

### 16.3. Phân biệt bug logic và thay đổi dữ liệu timezone

Nếu một lịch tương lai đổi instant sau khi cập nhật tzdata, xác minh luật vùng có thực sự thay đổi hay không. Nếu luật đã đổi, có thể cần cập nhật expected result và thông báo người dùng. Nếu luật không đổi, kiểm tra code conversion, runtime và session timezone.

### 16.4. Không tăng timeout để sửa lỗi ngày giờ

Lỗi timezone/locale thường không phải lỗi tốc độ. Tăng timeout không sửa được ngày bị lệch, parse sai hoặc scheduler chạy hai lần. Xác minh clock, ZoneId, policy DST và locale trước.

## 17. Quy trình test deterministic cho date-time

Một quy trình có thể áp dụng trong unit, integration và UI test:

1. Xác định semantics: instant, date-only, local time hay scheduled local datetime.
2. Chọn ZoneId và Locale rõ ràng.
3. Inject Clock hoặc cố định timestamp đầu vào.
4. Khai báo DST gap/overlap policy nếu có lịch địa phương.
5. Pin runtime và ghi timezone data version.
6. Đặt timezone database session và environment có chủ đích.
7. Parse/format bằng formatter có locale và resolver style rõ.
8. Chạy test vector ở ranh giới ngày, tháng, năm và DST.
9. Kiểm tra round-trip qua API, database và UI.
10. Lưu metadata và kết quả để replay.

### 17.1. Ví dụ JUnit kiểm tra giờ địa phương qua DST

~~~java
class ScheduleTimeTest {

    @Test
    void identifiesDstGap() {
        ZoneId zone = ZoneId.of("Europe/Paris");
        LocalDateTime local =
            LocalDateTime.of(2026, 3, 29, 2, 30);

        List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);

        assertTrue(offsets.isEmpty());
        assertNotNull(zone.getRules().getTransition(local));
    }

    @Test
    void identifiesDstOverlap() {
        ZoneId zone = ZoneId.of("Europe/Paris");
        LocalDateTime local =
            LocalDateTime.of(2026, 10, 25, 2, 30);

        List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);

        assertEquals(2, offsets.size());
        assertNotEquals(offsets.get(0), offsets.get(1));
    }
}
~~~

Ngày trong ví dụ là test vector minh họa cho transition của timezone. Trong suite dài hạn, nên tạo test vector dựa trên ZoneRules đang được dùng hoặc ghi rõ TZDB version để expected result có nguồn.

### 17.2. Ví dụ test format theo locale và timezone

~~~java
@Test
void formatsInstantUsingExplicitLocaleAndZone() {
    Instant instant = Instant.parse("2026-12-11T02:00:00Z");
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
    Locale locale = Locale.forLanguageTag("vi-VN");

    DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
            .withLocale(locale)
            .withZone(zone);

    String result = formatter.format(instant);

    assertNotNull(result);
    assertFalse(result.isBlank());
    // Assert exact text only when runtime/locale data is pinned
    // and the display string is part of the product contract.
}
~~~

Nếu exact output là yêu cầu sản phẩm, bổ sung expected string cho runtime và locale data đã pin. Nếu không, kiểm tra thành phần có ý nghĩa như ngày địa phương, giờ hoặc locale label.

## 18. Checklist vận hành

### Trước khi chạy

- [ ] Mỗi field ngày giờ được phân loại là Instant, LocalDate, LocalTime hay LocalDateTime.
- [ ] Timezone region được khai báo rõ; không suy ra từ locale.
- [ ] Locale được khai báo rõ cho input/output.
- [ ] DST gap và overlap policy được định nghĩa cho lịch địa phương.
- [ ] Test dùng injected/fixed Clock khi cần deterministic.
- [ ] JVM, container timezone và database session timezone được ghi.
- [ ] Runtime và timezone data version được pin hoặc theo dõi.
- [ ] API dùng format chuẩn và phân biệt timestamp với date-only.

### Trong khi chạy

- [ ] Duration/timeout dùng monotonic clock.
- [ ] Timestamp nghiệp vụ dùng instant/wall clock phù hợp.
- [ ] Parsing có format và resolver style rõ.
- [ ] Test bao phủ ngày cuối tháng, năm nhuận và ranh giới năm.
- [ ] Test DST gap/overlap theo timezone được hỗ trợ.
- [ ] Test locale không phụ thuộc default của runner.
- [ ] Không thay global timezone/locale khi test song song.
- [ ] Database round-trip giữ đúng semantics và precision.

### Sau khi chạy

- [ ] Failure report lưu input, expected/actual, ZoneId và offset.
- [ ] Runtime, TZDB/ICU và database session timezone có thể truy vết.
- [ ] Test scheduler xác minh occurrence và idempotency.
- [ ] Log/trace dùng timestamp có timezone rõ.
- [ ] Khác biệt do cập nhật luật timezone được phân biệt với code regression.
- [ ] Artifact và manifest không chứa dữ liệu nhạy cảm.

## Kết luận

Test ngày giờ chỉ có thể tái lập khi ý nghĩa của từng giá trị được xác định rõ. Instant biểu diễn thời điểm tuyệt đối; LocalDate và LocalTime biểu diễn giá trị lịch; LocalDateTime cần timezone để chuyển thành instant; ZoneId chứa quy tắc của vùng; Locale điều khiển cách hiển thị. DST gap và overlap cần policy nghiệp vụ cụ thể, còn lịch tương lai phải dùng timezone region thay vì offset cố định.

Inject Clock, khai báo timezone/locale rõ ràng, pin hoặc ghi nhận runtime và timezone data, kiểm tra database round-trip và test các ranh giới lịch giúp giảm lỗi phụ thuộc môi trường. Khi failure report lưu được input, instant, zone, offset, locale và phiên bản dữ liệu timezone, nhóm có thể tái hiện chính xác lỗi, phân biệt thay đổi luật địa phương với regression và duy trì test suite ổn định trong CI/CD.
