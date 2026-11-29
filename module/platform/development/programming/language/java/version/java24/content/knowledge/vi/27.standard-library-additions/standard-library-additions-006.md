# Nhận diện thay đổi hành vi locale, múi giờ và định dạng dữ liệu từ release notes

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Bổ sung thư viện chuẩn.
>
> **Mục tiêu:** đọc release notes để phát hiện thay đổi **hành vi** của các API chuẩn liên quan `Locale`, `java.time`, `TimeZone`, `DateTimeFormatter`, `NumberFormat`, `Currency` và biểu diễn số; xác định dữ liệu **CLDR** và **IANA tzdb** được đóng trong đúng JDK build; thiết kế các phép kiểm thử nâng cấp Java 24 lên các JDK hiện hành mà không phụ thuộc vào giải pháp legacy.

**Kết luận áp dụng đến 29/11/2026:** JDK 24 phát hành với **CLDR 46** và **IANA tzdata 2024b**, nhưng các bản vá trong cùng dòng JDK 24 đã cập nhật dữ liệu múi giờ (**24.0.1: 2025a; 24.0.2: 2025b**). Khi chuyển tiếp, JDK 25 dùng **CLDR 47**, JDK 26 dùng **CLDR 48**, JDK 27 dùng **CLDR 48.2**; các bản cập nhật của JDK 27 đã có **tzdata 2026e**. Những thay đổi này có thể làm **chuỗi hiển thị, ngày bắt đầu tuần, cách parse số và offset của một thời điểm tại khu vực** khác đi mà không làm code ngừng biên dịch.

**Không nên** khẳng định `DateTimeFormatter.ofLocalizedDate(...)`, `NumberFormat.getCurrencyInstance(...)` hoặc `ZoneId` luôn tạo **cùng bytes trên mọi bản JDK**. Với dữ liệu truyền giữa hệ thống, dùng định dạng máy có hợp đồng rõ ràng; với dữ liệu hiển thị cho người dùng, dùng locale đúng nhưng phải chấp nhận và kiểm thử những thay đổi CLDR hợp lệ.

## 1. Vì sao release notes của thư viện chuẩn quan trọng?

Một lần nâng Java có ít nhất ba kiểu tương thích:

| Kiểu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Source compatibility** | Source Java còn biên dịch? | Vẫn gọi được `DateTimeFormatter.ofLocalizedDate` |
| **Binary compatibility** | Class đã build trước còn load/link? | Ứng dụng Java 24 vẫn khởi chạy trên JVM mới |
| **Behavioral compatibility** | Cùng thao tác có kết quả tương đương? | Tên múi giờ, dấu phân tách số, chuỗi ngày hoặc lịch DST đổi |

Bài này tập trung vào **behavioral compatibility**. Những dữ liệu được cập nhật thường xuyên (ngôn ngữ, cách viết số, currency symbols, chính sách DST) **không phải một phần immutable của source code Java**. Chúng thường do JDK/runtime cung cấp và có thể đổi theo phiên bản:

```text
                        Java application
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
     Locale/CLDR          IANA tzdb            JDK implementation
     ngôn ngữ, mẫu        region rules         parsing/rounding,
     định dạng, ngày      và lịch sử DST       timezone detection
          │                    │                    │
          └────────────────────┼────────────────────┘
                               │
                    Chuỗi hiển thị / kết quả parse
                               │
                       Test + business impact
```

Một release note với nhãn `core-libs/java.util:i18n`, `core-libs/java.time` hoặc `core-libs/java.text` có thể thay đổi **tính đúng đắn nghiệp vụ** của hóa đơn, booking, deadline, báo cáo hoặc tích hợp API dù không có class/phương thức mới nào.

## 2. Phân biệt CLDR, tzdb, Unicode và hệ điều hành

| Nguồn | Quy định nội dung gì? | API bị tác động điển hình |
| --- | --- | --- |
| **Unicode CLDR** (*Common Locale Data Repository*) | Mẫu ngày/giờ, dấu phân tách số, tên thứ/ngôn ngữ/vùng, ký hiệu tiền tệ, tên múi giờ, quy ước tuần theo locale | `Locale`, `NumberFormat`, `DateFormat`, `DateTimeFormatter`, `WeekFields` |
| **IANA Time Zone Database (tzdb)** | Danh sách zone ID/alias và lịch sử, tương lai của độ lệch UTC, DST, thay đổi theo chính sách chính phủ | `ZoneId`, `ZoneRules`, `ZonedDateTime`, `TimeZone`, `Calendar` |
| **Unicode Character Database** | Thuộc tính ký tự, chữ viết, chuẩn hóa… | `Character`, `Normalizer`, `Bidi` |
| **OS / container settings** | Locale/timezone mặc định và file cấu hình máy | `Locale.getDefault()`, `ZoneId.systemDefault()`, `TimeZone.getDefault()` |
| **JDK implementation** | Thuật toán chuyển số sang chuỗi, quy tắc parser, mapping zone ID theo OS | `DecimalFormat`, `NumberFormat`, cách tìm default timezone |

**Tại sao không gộp CLDR và tzdb?** CLDR có thể đổi **tên hiển thị** của một zone hoặc mẫu ngày dù offset không đổi. Ngược lại tzdb có thể thay đổi **offset thực tế** của một `Instant` tại một vùng mà không thay tên hiển thị. Phép thử cần kiểm tra **cả hai**.

**Không** suy phiên bản tzdb chỉ bằng số major Java. Cùng JDK 24, bản `24+36` và `24.0.2+12` có dữ liệu múi giờ khác nhau. Các vendor có thể backport hoặc cập nhật dữ liệu không cùng lịch phát hành.

## 3. Đọc release notes theo thứ tự để không bỏ sót thay đổi

Khi đọc trang Oracle/OpenJDK release notes, tiến hành:

1. **Xác định đúng runtime:** `java --version`, `java.runtime.version`, vendor, OS, architecture, container base và application flags.
2. **Đọc phần GA release notes** của phiên bản mới — nhất là `core-libs/java.time`, `core-libs/java.util:i18n`, `core-libs/java.text`.
3. **Đọc consolidated/update release notes**, không chỉ GA: tzdata đặc biệt thường thay đổi trong Critical Patch Update (CPU) hoặc bản vá khẩn cấp.
4. Tìm từ khóa `CLDR`, `tzdata`, `IANA`, `timezone`, `TimeZone`, `locale`, `DateFormat`, `DecimalFormat`, `currency`, `parsing`.
5. Ghi **JDK bug ID** và loại thay đổi: dữ liệu mới, sửa hành vi, thay thuật toán, xóa compatibility flag, thay auto-detection của OS.
6. Chọn các test tác động tới sản phẩm: **format**, **parse**, **zone offsets**, **DST gap/overlap**, **first day of week**, **default locale/timezone**.
7. Phân biệt kết quả của **runtime thật đang deploy** và kỳ vọng tại ngày phát hành: một tzdb update có thể xuất hiện ở nhiều bản Java theo lịch vá khác nhau.

**Không coi release notes là danh sách toàn bộ thay đổi CLDR.** Oracle thường chỉ liệt kê những thay đổi đáng chú ý; còn rất nhiều locale deltas trong nguồn của Unicode Consortium. Khi sản phẩm hỗ trợ nhiều thị trường, cần thử cả các ngôn ngữ/region trong ma trận của mình.

## 4. Ma trận thay đổi liên quan tới Java 24–27

| Runtime / bản phát hành | Dữ liệu hoặc hành vi đã ghi trong release notes | Tác động có thể quan sát |
| --- | --- | --- |
| **JDK 24 GA (3/2025)** | **CLDR 46**, **IANA tzdb 2024b** | UAE chuyển ngày đầu tuần sang thứ Hai; Arabic numbering, patterns ngày và tên time zone đổi; mapping `EST/MST/HST` đổi |
| **JDK 24.0.1 (4/2025)** | **IANA tzdb 2025a** | Paraguay chuyển sang UTC−03 lâu dài; lịch sử Philippines và alias thay đổi |
| **JDK 24.0.2 (7/2025)** | **IANA tzdb 2025b** | Thêm vùng Aysén tại Chile, ảnh hưởng lịch DST/offset |
| **JDK 25 GA (9/2025)** | **CLDR 47** và đổi cách xác định default zone trên Debian/Ubuntu | Thay tên ngày/khung giờ/zone; ưu tiên `/etc/localtime`, không còn lấy `/etc/timezone` |
| **JDK 26 GA (3/2026)** | **CLDR 48**, **IANA 2025b**, cập nhật `DecimalFormat` và parse minus sign | Tuần Iceland, grouping Thụy Sĩ; parse dấu `−` U+2212; một số `double` format khác |
| **JDK 27 GA (9/2026)** | **CLDR 48.2**, **IANA 2026b**, sửa zone ID mặc định trên Windows | Tên/mẫu ngày, currency Swiss; `Asia/Calcutta` có thể chuyển về `Asia/Kolkata` |
| **JDK 27.0.1.1 (11/2026)** | **IANA 2026e** theo Oracle release notes | Những chính sách múi giờ 2026 ở Canada thay đổi so với GA |

Bảng này **không phải khẳng định mọi JDK 27 đều đi kèm tzdb 2026e**: bản **27 GA** và **27.0.1.1** có dữ liệu khác nhau. Khi vận hành, kiểm tra **runtime thực tế**; một `27.0.1` với build/vendor khác có thể không tương đương bản cập nhật này.

### 4.1. Vấn đề còn áp dụng dù JDK 24 không còn là runtime nên giữ lâu dài

JDK 24 là **feature release không LTS**; dùng nó để tìm hiểu cột mốc CLDR/tzdb và viết regression tests. Khi triển khai lâu dài, chọn dòng JDK/vendor được bảo trì (ví dụ JDK 25 LTS theo chính sách hỗ trợ tương ứng) và **tập trung vào behavioral contract** chứ không cố giữ output JDK 24 làm “chuẩn bất biến”.

Không sửa tài liệu nghiệp vụ bằng cách đóng băng định dạng hiển thị của một CLDR cũ vĩnh viễn. Nếu một chuỗi là **wire protocol** thì định nghĩa format máy độc lập; nếu là **UI**, cập nhật golden snapshots có kiểm soát sau khi hiểu thay đổi upstream.

## 5. JDK 24: CLDR 46 làm gì thay đổi?

Oracle ghi nhận những delta nổi bật khi nâng từ CLDR 45 lên **46**:

- Ngày đầu tuần tại **UAE** được sửa thành **Monday**.
- Hệ thống chữ số mặc định cho **Arabic ở vùng không dùng tiếng Arabic** được điều chỉnh.
- Một số mẫu ngày có thêm **dấu phẩy**.
- Một số **tên múi giờ** đổi vì CLDR chuyển zone sang alias của zone khác.

Tác động có thể nằm trong:

```java
WeekFields.of(Locale.forLanguageTag("ar-AE")).getFirstDayOfWeek();
DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
        .withLocale(Locale.forLanguageTag("en-US"));
NumberFormat.getNumberInstance(Locale.forLanguageTag("ar-GB"));
TimeZone.getTimeZone("Asia/Tokyo").getDisplayName(
        false, TimeZone.LONG, Locale.forLanguageTag("en-US"));
```

Đó là **đoạn minh họa trong một method** với imports thích hợp, không phải một file tự chạy. Chọn cặp locale phù hợp thực tế khi viết test: không phải mọi thay đổi CLDR đều được áp cho mọi locale.

### 5.1. Sai lầm: test snapshot `FULL` format như một chuẩn máy

Nếu một API dùng:

```java
String value = DateTimeFormatter
        .ofLocalizedDate(FormatStyle.FULL)
        .withLocale(Locale.US)
        .format(LocalDate.of(2026, 11, 29));
```

thì kết quả là **chuỗi dành cho người đọc**, dựa vào CLDR. Một dấu phẩy mới, tên thứ khác hoặc khoảng trắng Unicode khác có thể phá test snapshot hoặc khiến parser tự viết thất bại dù Java vẫn hoạt động đúng.

Nếu giao tiếp giữa các dịch vụ, dùng:

```java
String wireDate = LocalDate.of(2026, 11, 29).toString();
// Dạng ISO-8601: 2026-11-29.
```

Truyền `wireDate` qua API nếu contract là **ngày lịch**. Nếu dữ liệu là **thời điểm tuyệt đối**, chọn `Instant` theo UTC. **Không** thay `LocalDate` bằng `Instant` một cách máy móc vì chúng biểu diễn các khái niệm khác nhau.

## 6. JDK 24: tzdb 2024b và các short time-zone IDs

Oracle ghi chú rằng mapping trong **`ZoneId.SHORT_IDS`** với `EST`, `MST`, `HST` đã đổi từ các **fixed UTC offsets** sang các ID khu vực:

| Short ID | Mapping của `ZoneId.SHORT_IDS` từ JDK 24 (tzdb 2024b) | Rủi ro |
| --- | --- | --- |
| `EST` | `America/Panama` | Khác bản chất **fixed offset** và region rules theo lịch sử |
| `MST` | `America/Phoenix` | Dễ nhầm với `America/Denver` có DST ở nhiều giai đoạn |
| `HST` | `Pacific/Honolulu` | Tên viết tắt không thay thế zone ID khu vực chuẩn |

Tài liệu nêu riêng: **việc parse các tên ngắn “EST”, “MST”, “HST” không bị ảnh hưởng bởi thay đổi này**. Đừng suy từ thay đổi bảng `SHORT_IDS` rằng mọi `DateTimeFormatter` parse các chữ đó đều phải đổi.

Ví dụ tự kiểm tra giá trị mapping trên JDK cụ thể:

```java
System.out.println(ZoneId.SHORT_IDS.get("EST"));
System.out.println(ZoneId.of("EST", ZoneId.SHORT_IDS));
```

**Không dùng short zone ID trong schema lưu trữ mới.** Đối với lịch làm việc tại vùng địa lý, dùng **IANA region ID** như `America/Phoenix` hoặc `Asia/Ho_Chi_Minh`. Đối với một offset cố định, dùng `ZoneOffset.of("-05:00")` nếu nghiệp vụ thật sự yêu cầu fixed offset, không dùng `EST` làm alias.

### 6.1. Cờ tương thích múi giờ đã lỗi thời

JDK 24 bỏ cơ chế mapping tương thích **JDK 1.1** cho `EST/MST/HST`. System property **`sun.timezone.ids.oldmapping`** không còn tác dụng. Không hướng dẫn người học bật:

```bash
# LỖI THỜI: không dựa vào cờ này trên JDK 24+.
java -Dsun.timezone.ids.oldmapping=true -jar app.jar
```

Thay bằng **region IDs** và kiểm thử chuyển đổi cụ thể. Dùng một compatibility switch đã bị bỏ không đảm bảo sửa được những lịch hẹn lưu bởi hệ thống cũ.

## 7. Tzdb có thể đổi ngay trong cùng dòng JDK

Thông tin phát hành cụ thể:

- **JDK 24 GA:** 2024b.
- **JDK 24.0.1:** 2025a, có cập nhật liên quan Paraguay.
- **JDK 24.0.2:** 2025b, thêm vùng **Aysén (Chile)**.
- **JDK 27 GA:** 2026b.
- **JDK 27.0.1.1:** 2026e theo bản vá Oracle ngày 17/11/2026.

Vậy hai microservices đều khai báo `"java.version": "24"` **chưa chắc áp cùng quy tắc lịch/múi giờ**. Cần ghi **build/update/vendor**, đặc biệt khi chúng phân chia tính phí giờ, hợp đồng, lịch bay và lịch vận chuyển.

### 7.1. Kiểm tra tzdb thật đang được nạp

```java
import java.time.zone.ZoneRulesProvider;

String version = ZoneRulesProvider
        .getVersions("Europe/Paris")
        .lastKey();
System.out.println("TZDB version: " + version);
```

`ZoneRulesProvider.getVersions(zoneId)` là API chuẩn; với provider **TZDB** mặc định của OpenJDK, key dạng **2024b**, **2025b**, **2026e**… được dùng theo nguồn dữ liệu đã đóng gói. **Không coi việc in version là đủ để xác minh tất cả zone IDs** nếu một custom provider được cấu hình.

Một lưu ý quan trọng: bản runtime có thể từng được vá tzdata riêng (theo công cụ của vendor), khiến version thực tế khác bản GA release notes. Trong production hãy kiểm tra trên **image/container/JVM mà process đang chạy**, không phải chỉ JDK trên máy build.

### 7.2. Offset hiện tại và lịch sử không phải cùng khái niệm

```java
ZoneId zone = ZoneId.of("America/Santiago");
Instant moment = Instant.parse("2026-04-05T04:00:00Z");
System.out.println(zone.getRules().getOffset(moment));
```

`ZoneId` là **danh tính vùng**; `ZoneRules` trả offset phụ thuộc **thời điểm và tzdb version**. Đừng gán một offset như `-04:00` cho mọi thời điểm tại Santiago chỉ vì đó là offset khi code được viết.

## 8. Default time zone không chỉ phụ thuộc IANA tzdb

### 8.1. JDK 25: Debian/Ubuntu dùng `/etc/localtime`

JDK 25 release notes (JDK-8345213) mô tả thay đổi trên các bản Linux dựa trên Debian:

- Trước đây, cơ chế tìm default timezone của JDK có thể dựa vào **`/etc/timezone`**.
- Từ JDK 25, JDK dựa vào **`/etc/localtime`**, phù hợp hướng quản lý timezone hiện tại của Debian.
- Khi hai file **mâu thuẫn**, kết quả `TimeZone.getDefault()` có thể khác sau nâng JDK.

Ví dụ Docker image có `/etc/timezone` ghi `Asia/Ho_Chi_Minh` nhưng `/etc/localtime` lại liên kết tới `Etc/UTC`. Ứng dụng gọi `ZonedDateTime.now()` không truyền zone có thể nhận kết quả khác dù **cùng JVM startup flags**.

**Cách bền vững:** chọn `ZoneId` rõ ràng khi nghiệp vụ yêu cầu:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime now = ZonedDateTime.now(businessZone);
```

Trong test, dùng **`Clock.fixed(...)`** để tránh kết quả phụ thuộc thời điểm hiện tại, thay vì chờ các thời điểm đặc biệt trên đồng hồ thật.

### 8.2. JDK 27: Windows có thể đổi zone ID mặc định

JDK 27 sửa JDK-8377013: `TimeZone.getDefault().getID()` trên Windows ở một số khu vực có thể trả **tên IANA hiện hành** thay vì alias lỗi thời. Release notes nêu ví dụ:

```text
Trước: Asia/Calcutta
Sau:   Asia/Kolkata
```

Hai ID có thể cùng chỉ các quy tắc lịch/offset, nhưng **so sánh bằng chuỗi** hoặc ghi ID vào business key sẽ dễ hỏng. Phân biệt:

- **Zone identity/canonical display**: tên ID có thể đổi theo dữ liệu mappings.
- **Offset tại một `Instant`**: có thể vẫn giống nhau.
- **Instant**: thời điểm tuyệt đối không đổi chỉ vì zone alias.

Không dùng `TimeZone.getDefault().getID()` làm ID quốc gia, tenant hoặc thành phần khóa nghiệp vụ. Nếu dữ liệu cần lưu IANA ID, chuẩn hóa theo chính sách thống nhất và giữ lịch sử nhập liệu khi migration.

## 9. JDK 25–27: CLDR tiếp tục làm đổi định dạng hiển thị

### 9.1. JDK 25: CLDR 47

Oracle ghi các thay đổi về:

- Tên múi giờ Australia.
- Day-period names của tiếng Anh.
- Một số biến thể **European English**.
- Dữ liệu time formatting tại một số vùng.

Chúng có thể tác động `DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT)`, `ofLocalizedDateTime`, `DateFormat` hay tên múi giờ trong UI. Để kiểm tra, so sánh chuỗi tại **cùng thời điểm cố định** và **cùng `Locale`**, không so kết quả của `now()`.

### 9.2. JDK 26: CLDR 48

Release notes nêu các thay đổi:

- Ngày đầu tuần tại **Iceland** được sửa sang **Sunday**.
- Ký hiệu/tập nhóm chữ số tại **Swiss locales** được sửa.
- Các tên metazone của **Thổ Nhĩ Kỳ/Nga**.
- Format liên quan **Islamic calendar** và một số vùng mới.
- Các mẫu giờ không kèm phút/giây có thể thêm literal phù hợp.

Thử:

```java
System.out.println(WeekFields.of(
        Locale.forLanguageTag("is-IS")).getFirstDayOfWeek());
System.out.println(NumberFormat.getNumberInstance(
        Locale.forLanguageTag("fr-CH")).format(1234567.89));
```

**Không hardcode dấu cách trong snapshot** mà không kiểm tra code point: giữa nhóm số có thể dùng regular space, no-break space, narrow no-break space hoặc dấu phân tách khác. Khác một Unicode code point vẫn là khác chuỗi và có thể làm parse thất bại.

### 9.3. JDK 27: CLDR 48.2

Release notes ghi những điểm về date/time hiển thị trong `zh_Hant` và `yue`, grouping `fr_CH` cho CHF và tên/định dạng liên quan **British Columbia** khi chính sách DST thay đổi. **Không** suy “toàn bộ date formats của mọi ngôn ngữ” đều đổi.

**Quan trọng:** `CLDR` có thể cập nhật cả tên vùng hiển thị, trong khi **tzdb** cập nhật offset; phát hiện cả hai khi kiểm tra hệ thống lập lịch hoặc xuất hóa đơn.

## 10. JDK 26: thay đổi logic parse dấu âm và biểu diễn `double`

### 10.1. Lenient parsing U+2212

JDK 26 giới thiệu cách nhận diện linh hoạt hơn **dấu âm U+2212 (MINUS SIGN)** khi parse số bằng `DecimalFormat`/`CompactNumberFormat`. Với `NumberFormat` hỗ trợ `setStrict`, chế độ **lenient** cho phép nhận thêm các ký hiệu theo CLDR `parseLenient` data; **strict** giới hạn đầu vào hơn.

```java
import java.text.NumberFormat;
import java.util.Locale;

// Trong method, với JDK 26+:
NumberFormat nf = NumberFormat.getNumberInstance(Locale.US);
System.out.println(nf.parse("\u22123")); // Với lenient CLDR: -3.
nf.setStrict(true);
```

`NumberFormat.setStrict` có trong API từ **JDK 23**, nhưng implementation/provider cụ thể phải hỗ trợ (base implementation có thể ném `UnsupportedOperationException`). **Thay đổi được JDK 26 release notes nhấn mạnh là cách parser xử lý alternate minus sign**, không phải lần đầu `setStrict` xuất hiện.

**Cảnh báo:** ngay cả `NumberFormat.parse(String)` có thể parse **prefix** của một string, không nhất thiết yêu cầu đã tiêu thụ toàn bộ đầu vào. Đối với dữ liệu tiền tệ hoặc API:

```java
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.Locale;

String input = "1234.50BAD";
NumberFormat parser = NumberFormat.getNumberInstance(Locale.US);
ParsePosition pos = new ParsePosition(0);
Number value = parser.parse(input, pos);

if (value == null || pos.getIndex() != input.length()) {
    throw new IllegalArgumentException("Invalid number");
}
```

Đây là một đoạn code trong method, không phải file Java độc lập. Với tiền, chọn `BigDecimal` và schema định dạng riêng, không suy rằng một parser lenient có thể làm validation đầu vào tùy ý.

### 10.2. `DecimalFormat` đổi cách chuyển `double` thành chuỗi

Từ **JDK 26**, `DecimalFormat` dùng thuật toán được sử dụng bởi `Double.toString(double)` và `Formatter`. Trong các trường hợp hiếm, kết quả có thể **khác vài chữ số** so với thuật toán cũ.

Oracle đưa ví dụ số `double` **`7.3879E20`** có thể được định dạng thành `738790000000000000000` thay vì `738790000000000100000` **với cấu hình định dạng thích hợp**. Không khẳng định mọi `NumberFormat` hoặc mọi locale đều in ra một trong hai chuỗi đó theo mặc định.

Để hỗ trợ migration, JDK 26 có **tùy chọn tương thích tạm thời**:

```bash
# Chỉ dùng để cô lập nguyên nhân trong bài test, KHÔNG là giải pháp lâu dài.
java -Djdk.compat.DecimalFormat=true FloatingFormatAudit
```

Hãy **sửa hợp đồng định dạng** và test thay vì pin ứng dụng vĩnh viễn vào thuật toán cũ: Oracle nói rõ tùy chọn tương thích sẽ chỉ tồn tại **một số release**.

Nếu biểu diễn số thập phân chính xác cho tiền, **không chuyển qua `double`**:

```java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("1234567.89");
String machineValue = amount.toPlainString(); // 1234567.89
```

`BigDecimal` tự nó không quyết định ký hiệu tiền tệ, số chữ số hoặc chính sách làm tròn. Những quy tắc đó phải là một phần của hợp đồng nghiệp vụ, không suy từ CLDR.

## 11. Ví dụ Java 24: công cụ ghi nhận kết quả locale/tzdb theo runtime

Chương trình dưới đây **biên dịch với JDK 24**, không dùng preview, chỉ sử dụng API chuẩn. Nó cố tình in **kết quả runtime thực tế** chứ không đặt kết luận sẵn cho mọi JDK/vendor.

**Tệp:** `LocaleTimezoneAudit.java`

```java
import java.time.*;
import java.time.format.*;
import java.time.temporal.WeekFields;
import java.time.zone.ZoneRulesProvider;
import java.text.NumberFormat;
import java.util.Locale;
import java.util.TimeZone;

public class LocaleTimezoneAudit {
    public static void main(String[] args) {
        System.out.println("java.runtime.version="
                + System.getProperty("java.runtime.version"));
        System.out.println("java.vendor="
                + System.getProperty("java.vendor"));
        System.out.println("locale.providers="
                + System.getProperty("java.locale.providers", "<default>"));
        System.out.println("default.format.locale="
                + Locale.getDefault(Locale.Category.FORMAT));
        System.out.println("default.timezone="
                + TimeZone.getDefault().getID());
        System.out.println("tzdb.Europe/Paris="
                + ZoneRulesProvider.getVersions("Europe/Paris").lastKey());

        System.out.println("shortEST="
                + ZoneId.SHORT_IDS.get("EST"));
        System.out.println("shortMST="
                + ZoneId.SHORT_IDS.get("MST"));
        System.out.println("shortHST="
                + ZoneId.SHORT_IDS.get("HST"));

        LocalDate date = LocalDate.of(2026, 11, 29);
        Instant instant = Instant.parse("2026-11-29T01:00:00Z");
        ZoneId viewZone = ZoneId.of("Europe/Paris");

        String[] tags = {
                "vi-VN", "en-US", "ar-AE",
                "fr-CH", "is-IS", "zh-Hant-TW"
        };

        for (String tag : tags) {
            Locale locale = Locale.forLanguageTag(tag);
            DateTimeFormatter localizedDate =
                    DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)
                            .withLocale(locale);
            DateTimeFormatter localizedDateTime =
                    DateTimeFormatter.ofLocalizedDateTime(FormatStyle.FULL)
                            .withLocale(locale)
                            .withZone(viewZone);

            NumberFormat number = NumberFormat.getNumberInstance(locale);
            NumberFormat currency = NumberFormat.getCurrencyInstance(locale);

            System.out.println("--- " + tag + " ---");
            System.out.println("firstDay="
                    + WeekFields.of(locale).getFirstDayOfWeek());
            System.out.println("date=" + localizedDate.format(date));
            System.out.println("datetime="
                    + localizedDateTime.format(instant));
            System.out.println("number="
                    + number.format(1234567.89));
            System.out.println("currency="
                    + currency.format(1234567.89));
        }

        System.out.println("machineInstant="
                + DateTimeFormatter.ISO_INSTANT.format(instant));
        System.out.println("machineLocalDate=" + date);
    }
}
```

Chạy:

```bash
javac --release 24 LocaleTimezoneAudit.java

# Chạy trực tiếp theo cấu hình runtime:
java LocaleTimezoneAudit

# Chạy với locale/zone cố định để so sánh:
java -Duser.language=vi -Duser.country=VN \
     -Duser.timezone=Asia/Ho_Chi_Minh \
     -Djava.locale.providers=CLDR \
     LocaleTimezoneAudit
```

Khi đổi `JAVA_HOME`/PATH, hãy kiểm tra **`java --version` của JVM thực sự được gọi**, không chỉ `javac --version`. Có thể dùng cùng bytecode Java 24 để chạy trên JDK 25/26/27 nếu API được hỗ trợ, giúp so sánh **behavioral differences** thay vì nguồn code.

### 11.1. Những kết quả nên quan sát

| Dòng | Nhóm thay đổi cần tìm |
| --- | --- |
| `java.runtime.version`, `java.vendor` | Khác nhau do JDK/update/vendor |
| `default.format.locale` | Khác do OS env, `user.language/country`, container |
| `default.timezone` | Khác do cách dò OS và `user.timezone` |
| `tzdb.Europe/Paris` | Khác do tzdb update hoặc tùy provider |
| `shortEST`, `shortMST`, `shortHST` | Thay đổi mapping từ JDK 24 |
| `firstDay` | CLDR 46 UAE, CLDR 48 Iceland |
| `date`, `datetime` | CLDR templates, dấu câu, tên zone, day periods |
| `number`, `currency` | Numeral system, grouping, currency symbols |
| `machineInstant`, `machineLocalDate` | ISO biểu diễn dữ liệu không phụ thuộc locale hiển thị |

**Không kết luận chỉ từ `System.getProperty("java.locale.providers", "<default>")` rằng CLDR chưa bật**. Việc không có property nghĩa là **JDK dùng mặc định**, tương đương `CLDR` ở các bản đang xét.

### 11.2. Đọc khác biệt Unicode khi nhìn rất giống nhau

Hai chuỗi có thể trông tương tự nhưng khác dấu cách Unicode hoặc ký tự minus. In code points để điều tra:

```java
static String codePoints(String s) {
    StringBuilder result = new StringBuilder();
    s.codePoints().forEach(cp ->
            result.append(String.format("U+%04X ", cp)));
    return result.toString().trim();
}
```

Đó là method có thể thêm vào class audit, hữu ích khi một snapshot currency/grouping thất bại dù nhìn bằng mắt “giống nhau”. Không tự thay mọi no-break space bằng regular space nếu sản phẩm cần layout quốc tế đúng chuẩn.

## 12. Test DST gap và overlap thay vì chỉ format ngày hiện tại

Cần phân biệt:

- **`Instant`**: một mốc trên dòng thời gian UTC, không có ambiguity về DST.
- **`LocalDateTime`**: ngày/giờ theo lịch, **chưa có múi giờ và offset**.
- **`ZonedDateTime`**: ngày/giờ cùng **IANA ZoneId** và offset được giải theo `ZoneRules`.
- **`OffsetDateTime`**: ngày/giờ với offset rõ ràng, không giữ đầy đủ quy tắc vùng cho tương lai.

Ví dụ với `Europe/Paris` (theo các quy tắc có trong JDK 24–27 đang xét):

```java
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId paris = ZoneId.of("Europe/Paris");
ZoneRules rules = paris.getRules();

// Spring-forward: giờ 02:30 thường không tồn tại.
LocalDateTime gap = LocalDateTime.of(2026, 3, 29, 2, 30);

// Fall-back: 02:30 có thể ứng với hai UTC offsets.
LocalDateTime overlap = LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
List<ZoneOffset> overlapOffsets = rules.getValidOffsets(overlap);

System.out.println("gap valid offsets=" + gapOffsets);
System.out.println("overlap valid offsets=" + overlapOffsets);
```

Bài thực hành: với tzdb đang xét, **gap** có thể có **0 offsets** và **overlap** có **2 offsets**. Những con số này **không phải invariant cho mọi quốc gia/tương lai**: chính quyền có thể đổi chính sách và bản tzdb mới sẽ phản ánh nó.

**Không dùng `LocalDateTime.atZone(zone)` một cách vô thức cho các lịch hẹn nhạy cảm:** API có quy tắc tự giải gap/overlap; trong nghiệp vụ có thể phải yêu cầu người dùng lựa chọn offset hoặc báo lỗi. Cần lưu rõ IANA `ZoneId`, local time, offset đã chọn (khi thích hợp) và/hoặc một `Instant` nếu cuộc hẹn đã chốt.

## 13. Locale defaults, system properties và SPI

JDK 24 và mới hơn dùng CLDR làm **locale data provider mặc định**. Các provider được hỗ trợ gồm:

- **`CLDR`**: dữ liệu locale tích hợp trong JDK.
- **`HOST`**: có thể lấy cài đặt OS của người dùng; tùy OS/JDK.
- **`SPI`**: triển khai dịch vụ locale do ứng dụng/các modules cung cấp.

Có thể đặt **lúc khởi động**:

```bash
# Mặc định/tường minh CLDR:
java -Djava.locale.providers=CLDR -jar app.jar

# Chọn SPI trước khi cần format riêng có kiểm soát:
java -Djava.locale.providers=SPI,CLDR -jar app.jar
```

Property `java.locale.providers` được cache khi Java khởi tạo các locale service providers. **Không** trông chờ `System.setProperty("java.locale.providers", "...")` giữa lúc chạy để thay đổi toàn bộ provider order.

**Đặc biệt không dùng workaround legacy:** provider **`COMPAT`** (alias `JRE` theo chính sách cũ) đã bị loại bỏ khỏi JDK từ **JDK 23**. Cấu hình `java.locale.providers=COMPAT,CLDR` không phải cách khôi phục số liệu/mẫu JDK 8 trên Java 24–27. Hãy chuyển sang CLDR, patterns tường minh hoặc custom `LocaleServiceProvider` được quản lý đúng.

### 13.1. Format locale và display locale có thể khác

```java
Locale display = Locale.getDefault(Locale.Category.DISPLAY);
Locale format  = Locale.getDefault(Locale.Category.FORMAT);
```

- `DISPLAY` dùng cho các chuỗi hiển thị tên quốc gia/ngôn ngữ.
- `FORMAT` dùng cho thao tác định dạng/ngày/giờ/số.

Một OS user có thể chọn hai cấu hình khác nhau. `Locale.getDefault()` không phải cách biểu diễn đủ ngữ cảnh cho mọi ứng dụng đa ngôn ngữ. Khi render hóa đơn, email hoặc API theo tenant, **truyền `Locale` cụ thể của người nhận** vào formatter.

### 13.2. Chỉ định `Locale` không đồng nghĩa chọn `ZoneId`

```java
Locale locale = Locale.forLanguageTag("vi-VN");
ZoneId zone = ZoneId.of("America/Vancouver");

String human = DateTimeFormatter.ofLocalizedDateTime(FormatStyle.LONG)
        .withLocale(locale)
        .withZone(zone)
        .format(Instant.parse("2026-11-29T01:00:00Z"));
```

Đây là trường hợp hoàn toàn hợp lệ: hiển thị **giờ Vancouver bằng tiếng Việt**. Locale quyết định cách viết/nói; zone quyết định local time/offset. **Không** suy `vi-VN` buộc dùng `Asia/Ho_Chi_Minh`.

## 14. Lưu trữ và giao tiếp: format máy phải độc lập CLDR

### 14.1. Lưu một thời điểm tuyệt đối

```java
Instant eventAt = Instant.parse("2026-11-29T01:00:00Z");
String wire = eventAt.toString(); // ISO-8601 UTC.
```

Dùng trường chuẩn (ISO-8601 UTC, epoch millis theo hợp đồng) cho events, logs, distributed tracing hoặc dữ liệu cần so sánh xuyên vùng.

### 14.2. Lưu một lịch lặp theo giờ địa phương

Một cuộc họp “mỗi thứ Hai lúc 09:00 tại Paris” không được mô hình hóa đơn giản như `09:00+01:00` vĩnh viễn; Paris có DST.

```text
local time: 09:00
zoneId:    Europe/Paris
recurrence: weekly Monday
policy:    quy tắc khi gặp gap/overlap
```

Tính `Instant` cho từng lần bằng **zone rules** tại thời điểm lập lịch. Khi tzdb thay đổi do pháp luật, cần quyết định có **tái tính lịch tương lai** hay không. Đó là chính sách nghiệp vụ, không chỉ một lựa chọn formatter.

### 14.3. Lưu giá trị thập phân

```java
BigDecimal paymentAmount = new BigDecimal("1234567.89");
String stored = paymentAmount.toPlainString();
```

Hiển thị theo locale ở rìa hệ thống, chẳng hạn qua `NumberFormat.getCurrencyInstance(locale)`. Đừng đưa chuỗi có dấu phân tách nhóm, ký hiệu tiền hoặc tên tháng do CLDR cung cấp vào database như numeric/wire canonical value.

**Lưu ý:** `BigDecimal` vẫn cần quy định về currency code, scale, rounding mode và taxes. Chỉ dùng `toPlainString()` là chưa đủ một hợp đồng giao dịch tài chính.

## 15. Khi đóng gói runtime bằng `jlink`, locale data cũng là dependency

Nếu tạo runtime image tối giản, ngoài việc chọn modules theo dependency graph, cần xem có giữ lại dữ liệu localization hay không.

```bash
# Ví dụ học tập trên JDK có đủ modules, tạo image có locale data:
jlink \
  --add-modules java.base,jdk.localedata \
  --include-locales=vi,en,fr,ar,is,zh \
  --output image-locales
```

Tùy phiên bản/toolchain, `jlink` có thể cần cấu hình module path hoặc module `jdk.localedata` phải có sẵn. **Chỉ `--include-locales` không thể tự tạo locale data từ một module không hiện diện.**

Một ứng dụng chạy đúng khi dùng JDK đầy đủ nhưng không tạo được currency names hoặc localized date patterns khi chạy custom runtime **không nhất thiết do đổi CLDR** — có thể vì locale modules đã bị bỏ khỏi image. Phải thử đúng **`image-locales/bin/java`** trên target.

Với thời gian/múi giờ, `java.time` và tzdb là phần khác của runtime; không coi `jdk.localedata` là công tắc làm tzdb đứng yên hoặc cho phép sửa zone rules tùy ý.

## 16. CI regression: ma trận phải test theo locale × zone × build

Một chiến lược kiểm thử:

```text
            Cùng source + test data ổn định
                          │
            Chọn JDK version/vendor/update
                          │
               Chạy LocaleTimezoneAudit
                          │
       ┌──────────────────┼────────────────────┐
       │                  │                    │
   locale tests       timezone tests      formatting tests
       │                  │                    │
 ar-AE/is-IS         tzdb version       numbers/currency
 vi-VN/fr-CH         region offsets     lenient/strict parse
 zh-Hant-TW          DST gaps/overlap   human vs machine
       │                  │                    │
       └──────────────────┼────────────────────┘
                          │
              Diff + phân loại thay đổi
                          │
        ├─ CLDR upstream hợp lệ → duyệt UI snapshot
        ├─ tzdb pháp luật → cập nhật rule/test nghiệp vụ
        ├─ JDK implementation → nâng test/format contract
        └─ bug hoặc khác OS/vendor → báo owner + tái hiện
```

### 16.1. Test case nên được mô tả theo ý nghĩa, không chỉ output cũ

| Test | Bất biến nên giữ | Điều có thể đổi hợp lệ |
| --- | --- | --- |
| `DateTimeFormatter.ISO_INSTANT` | Round-trip cùng `Instant` | Không phụ thuộc tên tháng hay day period |
| `LocalDate` ISO | Cùng ngày trong schema `yyyy-MM-dd` | Không phụ thuộc locale UI |
| `WeekFields.of(ar-AE)` | Phù hợp dữ liệu CLDR có hiệu lực | Thứ bắt đầu tuần khi CLDR sửa |
| `ZoneRules.getOffset(instant)` | Theo tzdb version của runtime | Offset khi chính phủ đổi chính sách |
| `TimeZone.getDefault().getID()` | Phù hợp cấu hình OS/JDK | Alias/canonical zone ID |
| Localized currency | Có giá trị và ký hiệu tiền hợp lệ, hỗ trợ locale | Spacing, punctuation, CHF grouping, symbol |
| Strict number parser | Từ chối dữ liệu không đúng định dạng đã quy định | Bổ sung ký hiệu chấp nhận ở lenient parser |
| `DecimalFormat` với `double` | Theo thuật toán đã công bố ở JDK mục tiêu | Một số digit output ở JDK 26+ |
| App với `jlink` | Có locale modules cần thiết | Format bị thiếu nếu image đóng gói sai |

Nếu test **phải** so exact bytes, định nghĩa rõ liệu đó là **machine protocol** hay **UI snapshot**. Machine protocol phải chọn format độc lập CLDR; UI snapshot có thể cần duyệt thay đổi từ bản CLDR mới.

### 16.2. Ghi nhận môi trường khi CI phát hiện diff

Nên lưu:

- `java --version`, `java.vendor`, `java.runtime.version`, OS/architecture.
- `Locale.getDefault(Locale.Category.FORMAT)` và `DISPLAY`.
- `TimeZone.getDefault().getID()`, property `user.timezone`, `java.locale.providers`.
- `ZoneRulesProvider.getVersions(zone).lastKey()` của một số region quan trọng.
- Có custom runtime image, `jdk.localedata`, `--include-locales`, SPI/HOST provider không.
- Inputs cố định: `Instant`, `LocalDate`, `BigDecimal`, `Locale`, `ZoneId`.
- Thay đổi release notes/JDK bug ID liên quan và phiên bản CLDR/tzdb đã xác nhận.

**Không log toàn bộ env hoặc production payload có thông tin nhạy cảm** chỉ để debug locale/tzdb. Những thông tin cấu hình liên quan đã đủ để tái hiện với dữ liệu giả lập.

## 17. Các lỗi chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| String ngày/tiền khác sau nâng JDK | CLDR upgrade hoặc locale default đổi | So cùng locale, cùng input, xem CLDR release notes |
| Một bài kiểm tra currency thất bại vì một khoảng trắng | Unicode spacing/grouping thay đổi | In code points và xem locale pattern |
| Lịch hẹn lệch 1 giờ tại một region | tzdb/DST law update hoặc dùng fixed offset | Kiểm tra zone ID, `getValidOffsets`, tzdb version |
| Cùng JDK 24 nhưng tính offset khác | 24 GA và 24.0.2 có tzdb khác | Xem `java.runtime.version` và `getVersions()` |
| `TimeZone.getDefault()` đổi khi lên JDK 25 Debian | Phát hiện từ `/etc/localtime` thay `/etc/timezone` | Kiểm tra hai file OS và explicit zone |
| Windows đổi `Asia/Calcutta` sang `Asia/Kolkata` | Mapping default timezone JDK 27 | Tránh so raw ID như business identity |
| `EST` không còn giống fixed `-05:00` lịch sử | `ZoneId.SHORT_IDS` đổi mapping | Dùng region ID hoặc `ZoneOffset` tường minh |
| `NumberFormat.parse("−3")` cho kết quả khác | JDK 26 lenient minus sign update | Kiểm tra `isStrict()`, provider và input codepoint |
| Một số `double` format lệch vài digit | JDK 26 `DecimalFormat` algorithm mới | So số gốc, rounding spec, tránh `double` cho tiền |
| Cố bật `java.locale.providers=COMPAT` mà không trở về JDK 8 | Provider legacy bị xóa từ JDK 23 | Dùng CLDR hoặc explicit patterns/custom SPI |
| Trong container thiếu locale names | `jlink` bỏ `jdk.localedata`/locales | Kiểm tra runtime image và module list |
| Parser dùng `parse` nhận cả hậu tố rác | Lenient / prefix parsing | Kết hợp `ParsePosition` với full consumption |

## 18. Bài tập áp dụng

**Bài 1 — đọc release notes đúng mốc.** Dùng Oracle JDK 24 GA và 24.0.2 consolidated notes, ghi version tzdb và nêu lý do không thể suy rằng “tất cả Java 24 cùng múi giờ”.

**Bài 2 — CLDR 46.** Tạo test `WeekFields.of(Locale.forLanguageTag("ar-AE"))`; so trên JDK 23 và JDK 24+ phù hợp, giải thích vì sao ngày đầu tuần thay đổi là **behavioral change**, không phải API mới.

**Bài 3 — các short IDs.** In `ZoneId.SHORT_IDS.get("EST")` và thử `ZoneId.of("EST", ZoneId.SHORT_IDS)`. So với `ZoneOffset.of("-05:00")`. Vì sao khác biệt về lịch sử vẫn có ý nghĩa dù offset hiện tại giống nhau?

**Bài 4 — default timezone Linux.** Trong một container Debian/Ubuntu thử đặt `/etc/localtime` và `/etc/timezone` không khớp (chỉ trong môi trường thực hành có quyền), quan sát sự khác nhau ở JDK 24 và 25. Đề xuất cách explicit `ZoneId` để không phụ thuộc OS.

**Bài 5 — Windows default zone.** Nêu vì sao một vùng ở Ấn Độ có thể trả `Asia/Kolkata` thay vì `Asia/Calcutta` trên JDK 27, và vì sao một migration script không nên đổi `Instant` theo tên alias.

**Bài 6 — định dạng số và tiền.** Chạy `LocaleTimezoneAudit` trên JDK 24/25/26/27, so `fr-CH`, `vi-VN`, `ar-AE`. Dùng code-point dump để nhận diện differences ở decimal/grouping/currency symbols.

**Bài 7 — parser strict.** Trên JDK 26, thử parse `U+2212` thay `-` và bật `setStrict(true)`. Kiểm tra `ParsePosition` khi đầu vào chứa `1234garbage` và thiết kế validation cho API.

**Bài 8 — data formats.** Một API chuyển số tiền dạng `1.234,56 €` và mốc `29 tháng 11 năm 2026` như các giá trị wire. Thiết kế lại schema dùng ISO-8601 và decimal string có scale/currency code tường minh, chỉ format localized ở UI.

**Bài 9 — DST gap/overlap.** Đối với `Europe/Paris`, phân tích local time `2026-03-29T02:30` và `2026-10-25T02:30` bằng `getValidOffsets`; thiết kế policy xử lý khi booking rơi vào thời gian không tồn tại hoặc lặp lại.

**Bài 10 — CI reproducibility.** Thiết kế ma trận test JDK 25 LTS và JDK 27 update, ghi tzdb/CLDR, locale/zone, provider và ảnh hưởng khi đổi một patch release mà không đổi major version.

## 19. Nguồn chính thức và tài liệu đối chiếu

1. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): **CLDR 46, tzdb 2024b**, cập nhật `EST/MST/HST`, JDK-8333582, JDK-8340138, JDK-8340477.
2. [Oracle — Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **24.0.1 tzdb 2025a**, **24.0.2 tzdb 2025b**.
3. [Oracle — JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): **CLDR 47** và JDK-8345213 về **`/etc/localtime`**.
4. [Oracle — JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): **CLDR 48**, JDK-8363972 lenient minus parser, JDK-8362448 `DecimalFormat` algorithm.
5. [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): **CLDR 48.2**, IANA 2026b ở GA, Windows default timezone mapping JDK-8377013.
6. [Oracle — JDK 27.0.1.1 Release Notes](https://www.oracle.com/java/technologies/javase/27-0-1-1-relnotes.html): IANA **2026e** trong update phát hành ngày 17/11/2026.
7. [Oracle — Internationalization Overview JDK 24](https://docs.oracle.com/en/java/javase/24/intl/internationalization-overview.html): CLDR, SPI, HOST, `java.locale.providers` và locale data selection.
8. [Oracle — `LocaleServiceProvider` JDK 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): cache provider order, CLDR version và service-provider policy.
9. [Oracle — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html): **legacy COMPAT/JRE removed từ JDK 23**, migration for locale data.
10. [Oracle — `ZoneRulesProvider` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/zone/ZoneRulesProvider.html) và [`ZoneId` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/ZoneId.html): `getVersions()`, `SHORT_IDS`.
11. [Oracle — `DateTimeFormatter` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/format/DateTimeFormatter.html) và [`NumberFormat` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): localized patterns, parse strict/lenient, locale vs zone.
12. [Oracle — Time Zone Settings in the JRE](https://docs.oracle.com/en/java/javase/24/troubleshoot/time-zone-settings-jre.html) và [Timezone Updater Tool](https://www.oracle.com/java/technologies/javase/tzupdater-readme.html): xác minh tzdb thực tế khác thông tin của bản GA khi JDK đã được patch.
13. [Unicode Consortium — CLDR Releases](https://cldr.unicode.org/index/downloads) và [IANA — Time Zone Database](https://www.iana.org/time-zones): nguồn upstream cho locale và zone rules.

**Ghi nhớ:** để nhận diện thay đổi khi nâng từ **JDK 24** sang những JDK mới, hãy phân loại **CLDR (dữ liệu hiển thị)**, **tzdb (offset/DST)**, **OS timezone detection** và **thuật toán parse/format của JDK**. **Đọc cả GA lẫn update release notes**, đối chiếu JDK vendor/build và dữ liệu đang được nạp. Dùng **`Locale`, `ZoneId`, `Instant` và `BigDecimal` có chủ đích**; không lấy local-display strings làm machine contract, không dựa vào short zone IDs hay `COMPAT` đã legacy. Regression tests phải xác định được một khác biệt là **upstream data hợp lệ, thay đổi policy, cấu hình image/OS hay lỗi ứng dụng**, trước khi quyết định sửa hay cập nhật snapshot.
