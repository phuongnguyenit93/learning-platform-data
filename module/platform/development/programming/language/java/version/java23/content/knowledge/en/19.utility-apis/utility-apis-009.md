# Kiểm thử khác biệt hệ điều hành, locale và múi giờ

Các Java utility API thường tương tác với môi trường chạy: locale của người dùng, múi giờ hệ thống, charset, filesystem và cơ chế thông báo thay đổi file. Cùng một đoạn mã có thể cho kết quả khác khi chạy trên Windows, Linux, macOS, container hoặc một filesystem provider khác. Những khác biệt này không nhất thiết là lỗi của JDK; nhiều hành vi được thiết kế phụ thuộc vào cấu hình hoặc khả năng của nền tảng.

Muốn kiểm thử đáng tin cậy, cần phân biệt hai nhóm:

- **Kiểm thử logic ứng dụng:** pin `Locale`, `ZoneId`, `Clock`, `Charset` và dữ liệu đầu vào để kết quả không phụ thuộc máy đang chạy test.
- **Kiểm thử tích hợp môi trường:** chủ động chạy trên nhiều OS, filesystem/provider, locale và timezone để xác nhận ứng dụng xử lý đúng các khác biệt thực tế.

Không dùng default của máy phát triển làm dữ liệu chuẩn cho mọi môi trường. Hãy pin những đầu vào cần xác định, ghi lại thông tin môi trường và kiểm tra khả năng filesystem trước khi khẳng định một tính năng được hỗ trợ.

## 1. Những nguồn khác biệt cần kiểm soát

| Nguồn | Có thể thay đổi điều gì? | Cách làm test ổn định |
| --- | --- | --- |
| OS và cấu hình người dùng | Default locale, timezone, charset môi trường, đường dẫn và thuộc tính file | Ghi nhận môi trường; truyền locale/timezone/charset tường minh |
| Locale và locale data | Dấu thập phân, nhóm hàng nghìn, tên tháng/ngày, cách hiển thị tiền tệ | Dùng `Locale` tường minh; pin JDK/vendor khi so sánh chuỗi localized |
| Timezone và TZDB | Offset, DST, gap/overlap, lịch chuyển đổi trong tương lai | Dùng `ZoneId` vùng cụ thể, `Clock.fixed`, ghi nhận phiên bản TZDB |
| Charset | Cách chuyển byte thành ký tự | Chỉ định `StandardCharsets.UTF_8` hoặc charset hợp đồng dữ liệu |
| Filesystem provider/store | Case sensitivity, quyền, symlink, attribute view, path syntax | Dùng temp directory, kiểm tra capabilities và provider thực tế |
| `WatchService` | Loại sự kiện, số lần lặp, thời điểm, thứ tự, overflow | Chờ có timeout, chấp nhận coalescing, xử lý `OVERFLOW` bằng rescan |

## 2. Ghi nhận môi trường trước khi chạy test

Khi test thất bại trên một máy cụ thể, trước tiên cần biết JVM và môi trường thực tế. Không nên chỉ ghi “Windows” hoặc “Linux”; cần ghi JDK build, OS version, locale, timezone, charset, filesystem provider và file store.

```java
import java.nio.charset.Charset;
import java.nio.file.FileSystems;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.ZoneId;
import java.time.zone.ZoneRulesProvider;
import java.util.Locale;

static void printEnvironment(Path probePath) throws Exception {
    var fileSystem = FileSystems.getDefault();
    FileStore store = Files.getFileStore(probePath);
    ZoneId zone = ZoneId.systemDefault();

    System.out.println("java.runtime.version=" + System.getProperty("java.runtime.version"));
    System.out.println("java.vendor=" + System.getProperty("java.vendor"));
    System.out.println("os.name=" + System.getProperty("os.name"));
    System.out.println("os.version=" + System.getProperty("os.version"));
    System.out.println("os.arch=" + System.getProperty("os.arch"));
    System.out.println("locale.default=" + Locale.getDefault().toLanguageTag());
    System.out.println("locale.format=" + Locale.getDefault(Locale.Category.FORMAT).toLanguageTag());
    System.out.println("locale.display=" + Locale.getDefault(Locale.Category.DISPLAY).toLanguageTag());
    System.out.println("timezone.default=" + zone.getId());
    if (zone.getRules().isFixedOffset()) {
        System.out.println("timezone.rules=fixed offset");
    } else {
        System.out.println("timezone.versions="
            + ZoneRulesProvider.getVersions(zone.getId()).keySet());
    }
    System.out.println("charset.default=" + Charset.defaultCharset().name());
    System.out.println("filesystem.provider="
        + fileSystem.provider().getClass().getName());
    System.out.println("filesystem.scheme=" + fileSystem.provider().getScheme());
    System.out.println("filesystem.separator=" + fileSystem.getSeparator());
    System.out.println("filesystem.store=" + store.name() + " / " + store.type());
    System.out.println("filesystem.posix=" + store.supportsFileAttributeView("posix"));
    System.out.println("filesystem.dos=" + store.supportsFileAttributeView("dos"));
}
```

Gọi hàm với một file hoặc thư mục tạm đã tồn tại. Không in thông tin nhạy cảm như đường dẫn home, username hoặc biến môi trường chứa secret vào log CI công khai. Với timezone, `ZoneRulesProvider.getVersions(zoneId)` cho biết các phiên bản rules mà provider cung cấp; định dạng version phụ thuộc provider, còn TZDB thường dùng dạng năm kèm chữ cái.

## 3. Kiểm thử Locale: không phụ thuộc default của máy

`Locale` biểu diễn ngôn ngữ và quy ước văn hóa, không phải timezone hay charset. Các API như `NumberFormat`, `DateTimeFormatter` và tên hiển thị của `Locale` có thể sử dụng locale mặc định nếu không truyền locale tường minh.

Default locale được thiết lập khi JVM khởi động dựa trên môi trường host và các system properties như:

- `user.language`, `user.script`, `user.country`, `user.variant`, `user.extensions`.
- Các biến thể theo category, ví dụ `user.language.format`, `user.country.format`, `user.language.display` và `user.country.display`.

Java có hai category thường cần phân biệt:

| Category | Mục đích |
| --- | --- |
| `Locale.Category.FORMAT` | Định dạng số, ngày, giờ, tiền tệ và dữ liệu localized |
| `Locale.Category.DISPLAY` | Tên hiển thị của ngôn ngữ, quốc gia và các giá trị locale |

Locale data được cung cấp bởi runtime hoặc `LocaleServiceProvider` đã cài đặt và có thể thay đổi theo JDK release. Vì vậy, test so sánh nguyên văn chuỗi localized nên pin cả JDK/vendor/build và locale provider. Nếu chỉ kiểm tra logic nghiệp vụ, hãy kiểm tra giá trị đã parse hoặc cấu trúc kết quả thay vì khóa cứng một câu hiển thị.

### Truyền Locale tường minh

```java
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale german = Locale.GERMANY;

NumberFormat vietnameseNumber = NumberFormat.getNumberInstance(vietnamese);
NumberFormat germanNumber = NumberFormat.getNumberInstance(german);

System.out.println(vietnameseNumber.format(12345.67));
System.out.println(germanNumber.format(12345.67));

LocalDate date = LocalDate.of(2026, 11, 29);
DateTimeFormatter localized = DateTimeFormatter
    .ofLocalizedDate(FormatStyle.LONG)
    .withLocale(vietnamese);

System.out.println(localized.format(date));
```

Các kết quả hiển thị phụ thuộc locale data. Không nên gọi `NumberFormat.getInstance()` hoặc `DateTimeFormatter.ofLocalizedDate(...)` không truyền locale trong test mà kỳ vọng mọi máy trả cùng chuỗi.

### Dùng Locale.ROOT cho định dạng máy đọc

Nếu chuỗi là protocol, file format hoặc giá trị cần ổn định giữa các máy, dùng định dạng cố định và locale trung tính:

```java
LocalDate date = LocalDate.of(2026, 11, 29);
DateTimeFormatter machineFormat =
    DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT);

String serialized = machineFormat.format(date);
if (!"2026-11-29".equals(serialized)) {
    throw new AssertionError("Unexpected machine date: " + serialized);
}
```

`Locale.ROOT` phù hợp cho dữ liệu không gắn với ngôn ngữ người dùng. Đối với nội dung hiển thị, hãy chọn locale theo user profile hoặc request thay vì đọc default global.

### Không thay đổi default locale trong test chạy song song

`Locale.setDefault(...)` và `Locale.setDefault(category, ...)` thay đổi trạng thái toàn JVM. Test khác đang chạy có thể vô tình nhận locale mới, dẫn đến lỗi phụ thuộc thứ tự hoặc lỗi ngẫu nhiên. Ưu tiên truyền locale trực tiếp vào API.

Nếu cần kiểm thử hành vi default, chạy một JVM riêng với system properties ngay từ đầu:

```bash
java \
  -Duser.language=vi \
  -Duser.country=VN \
  -Duser.language.format=vi \
  -Duser.country.format=VN \
  -Duser.language.display=en \
  -Duser.country.display=US \
  -jar utility-tests.jar
```

Không dựa vào `System.setProperty("user.language", ...)` giữa test để thay đổi default locale; Locale Javadoc quy định default đã thiết lập không tự đổi theo việc thay system property. Nếu có test bắt buộc gọi `Locale.setDefault`, chạy riêng hoặc tuần tự và khôi phục trong `finally`.

## 4. Kiểm thử timezone và DST bằng java.time

Timezone là tập quy tắc chuyển đổi giữa `Instant` và local date-time. Dùng region ID như `Asia/Ho_Chi_Minh`, `Europe/Paris` hoặc `America/New_York` khi cần quy tắc lịch sử và DST. Offset cố định như `+07:00` không chứa lịch chuyển đổi theo chính sách của một khu vực.

Không dùng các abbreviation ba chữ cái như `CST`, `PST` hoặc `AST` để chọn vùng. Chúng mơ hồ và bị deprecated trong `TimeZone` vì cùng một abbreviation có thể chỉ nhiều timezone khác nhau. Dùng region ID IANA rõ nghĩa.

### Pin Clock thay vì gọi now() trực tiếp

Các phương thức `LocalDate.now()`, `LocalDateTime.now()` và `ZonedDateTime.now()` không truyền tham số sẽ dùng system clock và default timezone. Điều đó khiến test phụ thuộc thời điểm chạy, timezone máy và có thể thất bại khi chạy gần nửa đêm.

Hãy inject `Clock`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-11-29T16:30:00Z"),
    zone
);

LocalDate today = LocalDate.now(fixedClock);
```

Test luôn nhận cùng một instant và timezone. Khi cần kiểm tra thời gian tiến lên, có thể dùng `Clock.offset(...)` trên clock cố định thay vì đợi đồng hồ thật.

### Hiểu gap và overlap khi chuyển DST

Khi đồng hồ đổi giờ, ánh xạ từ `LocalDateTime` sang offset có ba trường hợp:

| Trường hợp | Số offset hợp lệ | Ý nghĩa |
| --- | ---: | --- |
| Normal | 1 | Local date-time có đúng một offset |
| Gap | 0 | Đồng hồ nhảy tới; một khoảng local time không tồn tại |
| Overlap | 2 | Đồng hồ lùi lại; một khoảng local time xuất hiện hai lần |

`ZoneRules.getValidOffsets(localDateTime)` trả danh sách offset hợp lệ. `getTransition(localDateTime)` trả transition nếu thời điểm nằm trong gap hoặc overlap. Không nên chỉ gọi `getOffset(localDateTime)` rồi giả định giá trị trả về luôn là offset chính xác cho một local time nằm trong transition.

Ví dụ kiểm tra các transition của vùng `America/New_York`:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;
import java.time.zone.ZoneOffsetTransition;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");
ZoneRules rules = zone.getRules();

LocalDateTime gapTime = LocalDateTime.of(2024, 3, 10, 2, 30);
List<ZoneOffset> gapOffsets = rules.getValidOffsets(gapTime);
ZoneOffsetTransition gap = rules.getTransition(gapTime);

if (!gapOffsets.isEmpty() || gap == null || !gap.isGap()) {
    throw new AssertionError("Expected a DST gap");
}

LocalDateTime overlapTime = LocalDateTime.of(2024, 11, 3, 1, 30);
List<ZoneOffset> overlapOffsets = rules.getValidOffsets(overlapTime);
ZoneOffsetTransition overlap = rules.getTransition(overlapTime);

if (overlapOffsets.size() != 2 || overlap == null || !overlap.isOverlap()) {
    throw new AssertionError("Expected a DST overlap");
}

ZonedDateTime earlier = ZonedDateTime.ofLocal(
    overlapTime, zone, overlapOffsets.get(0)
);
ZonedDateTime later = ZonedDateTime.ofLocal(
    overlapTime, zone, overlapOffsets.get(1)
);

if (earlier.toInstant().equals(later.toInstant())) {
    throw new AssertionError("Overlap must identify two different instants");
}
```

Các ngày trên là transition lịch sử của vùng được chọn. Với test tích hợp dựa trên TZDB, hãy ghi nhận JDK build và phiên bản rules để biết dữ liệu timezone nào đã được dùng.

### Hành vi mặc định của ZonedDateTime

Khi tạo `ZonedDateTime` từ `LocalDateTime` và `ZoneId`:

- Trong gap, `ZonedDateTime.of(...)` điều chỉnh local time tiến lên theo độ dài gap.
- Trong overlap, nó chọn offset sớm hơn nếu không có offset trước đó để giữ lại.
- Có thể chọn rõ bằng `withEarlierOffsetAtOverlap()` hoặc `withLaterOffsetAtOverlap()`.

Test nên xác nhận chính sách nghiệp vụ mong muốn, ví dụ lịch hẹn lúc 02:30 trong gap sẽ bị từ chối, được dời tới giờ hợp lệ tiếp theo hay chuyển thành một instant theo quy tắc riêng. Không để hành vi mặc định của API vô tình quyết định chính sách đặt lịch hoặc thanh toán.

### Pin dữ liệu timezone và phân biệt test logic với test TZDB

Timezone rules do chính phủ quyết định và có thể thay đổi. JDK mặc định dùng TZDB; một bản cập nhật JDK có thể mang theo dữ liệu rules mới. Với test integration phụ thuộc một transition thực tế, ghi lại:

```java
var versions = ZoneRulesProvider.getVersions("America/New_York");
System.out.println("TZDB versions: " + versions.keySet());
```

Với test thuật toán cần hoàn toàn độc lập dữ liệu host, có thể tạo `ZoneRules` tổng hợp bằng `ZoneRules.of(...)` và `ZoneOffsetTransition.of(...)`. Cách này phù hợp để kiểm tra xử lý gap/overlap một cách xác định; test integration vẫn nên chạy với region ID thực tế để phát hiện thay đổi TZDB.

## 5. Kiểm thử default timezone riêng biệt

`ZoneId.systemDefault()` lấy default timezone của JVM thông qua `TimeZone.getDefault()`. Default này có thể được xác định từ `user.timezone` hoặc thông tin timezone của nền tảng và được cache. `ZoneId.systemDefault()` thay đổi khi system default timezone được đổi.

Để test ứng dụng có sử dụng default timezone đúng hay không, chạy process riêng:

```bash
java -Duser.timezone=UTC -jar utility-tests.jar
```

Trong process đó, kiểm tra `ZoneId.systemDefault().getId()` hoặc `TimeZone.getDefault().getID()`. Không sửa `user.timezone` bằng `System.setProperty` trong cùng JVM rồi giả định cache timezone sẽ được cập nhật như mong muốn. Nếu test cần đổi default, dùng `TimeZone.setDefault(...)` một cách cô lập, tuần tự và khôi phục trạng thái trong `finally`.

Đối với logic ứng dụng, tốt hơn là truyền `ZoneId` hoặc `Clock` rõ ràng. Chỉ kiểm thử default timezone ở lớp tích hợp môi trường, nơi hành vi phụ thuộc host thực sự là điều cần xác nhận.

## 6. Charset: UTF-8 mặc định không có nghĩa là nên dựa vào default

Từ JDK 18, UTF-8 là default charset trên các hệ điều hành theo JEP 400. Trong JDK 27, `Charset.defaultCharset()` trả UTF-8 trừ khi implementation cho phép thay đổi theo cách riêng. Oracle JDK hỗ trợ `-Dfile.encoding=COMPAT` để tái tạo charset theo môi trường host như trước JDK 18; đây là chế độ tương thích khi kiểm tra migration, không phải lựa chọn nên dùng cho file format mới.

Với dữ liệu trao đổi, file cấu hình, log machine-readable hoặc fixture test, hãy chỉ định charset rõ ràng:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String expected = "Tiếng Việt — café — 日本語 — 😀";
Path file = Files.createTempFile("charset-test-", ".txt");

Files.writeString(file, expected, StandardCharsets.UTF_8);
String actual = Files.readString(file, StandardCharsets.UTF_8);

if (!expected.equals(actual)) {
    throw new AssertionError("UTF-8 round-trip failed");
}
```

Test này kiểm tra round-trip theo UTF-8, không phụ thuộc charset mặc định của host. Có thể bổ sung test đọc file fixture được tạo sẵn từ một hệ thống khác để kiểm tra byte-level compatibility.

### Phân biệt default charset với encoding của console

`Charset.defaultCharset()` không nhất thiết là charset của `System.in`, `System.out` hoặc `System.err`. JDK có các properties riêng `stdin.encoding`, `stdout.encoding` và `stderr.encoding`; các giá trị này được đặt theo platform/user environment và có thể khác `file.encoding`. `Console.charset()` cung cấp charset của Console khi Console tồn tại.

Do đó:

- Dùng charset tường minh khi đọc/ghi file và protocol.
- Khi kiểm thử input/output tương tác, kiểm tra encoding của stream tương ứng.
- Không so sánh byte output của console với `Charset.defaultCharset()` nếu chưa xác định `stdout.encoding`.
- Trong CI không có terminal, `System.console()` có thể là `null`; test Console cần chạy trong môi trường terminal thực hoặc tách riêng.

Nếu cần kiểm thử default charset, chạy process riêng với cấu hình JVM tương ứng và ghi lại `Charset.defaultCharset()`, `file.encoding` và `native.encoding`. Không thay `file.encoding` bằng `System.setProperty` sau khi JVM đã khởi tạo rồi mong các API đang dùng default charset đổi theo.

## 7. Filesystem: provider, path và capability

`Files` là facade; phần lớn thao tác được ủy quyền cho `FileSystemProvider` gắn với `Path`. Default provider có URI scheme `file` và cung cấp filesystem mà JVM truy cập được trên hệ thống. Có thể cài provider bổ sung cho filesystem khác, ví dụ filesystem trong archive hoặc filesystem ảo.

Không nên giả định mọi `Path` đều là đường dẫn của filesystem mặc định. Một `Path` gắn với provider tạo ra nó; `Path` từ provider khác nhau có thể không so sánh hoặc kết hợp được. `Path.toFile()` cũng không được hỗ trợ với nhiều provider không tương thích `java.io.File`.

### Tạo Path theo thành phần thay vì hard-code separator

```java
import java.nio.file.FileSystems;
import java.nio.file.Path;

var fileSystem = FileSystems.getDefault();
Path config = fileSystem.getPath("config", "application.properties");

System.out.println("separator=" + fileSystem.getSeparator());
System.out.println("path=" + config);
```

Tránh ghép chuỗi kiểu `"config\\application.properties"` hoặc giả định mọi OS dùng dấu `/`. `Path.of("config", "application.properties")` cũng tạo path từ các thành phần bằng default filesystem.

### Ghi nhận provider và danh sách provider

```java
import java.nio.file.FileSystems;

var defaultFileSystem = FileSystems.getDefault();
System.out.println(defaultFileSystem.provider().getClass().getName());
System.out.println(defaultFileSystem.provider().getScheme());

FileSystems.installedProviders().forEach(provider ->
    System.out.println(provider.getScheme() + " -> "
        + provider.getClass().getName())
);
```

Không assert thứ tự `installedProviders()`: thứ tự load provider là implementation-specific. Default provider cũng có thể được bọc bởi provider khác nếu cấu hình `java.nio.file.spi.DefaultFileSystemProvider` được dùng.

### Kiểm tra capability thay vì đoán OS

Filesystem và file store có thể hỗ trợ các attribute view khác nhau. Ví dụ `posix` cung cấp owner/group và permission bits; `dos` cung cấp các thuộc tính read-only, hidden, system và archive. Không nên giả định chỉ vì chương trình chạy trên Linux thì mọi mount đều hỗ trợ POSIX đầy đủ, hoặc chạy trên Windows thì mọi volume đều hỗ trợ cùng một tập thuộc tính.

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path directory = Files.createTempDirectory("fs-capability-");
var store = Files.getFileStore(directory);

System.out.println("store=" + store.name() + " / " + store.type());
System.out.println("posix=" + store.supportsFileAttributeView("posix"));
System.out.println("dos=" + store.supportsFileAttributeView("dos"));
System.out.println("acl=" + store.supportsFileAttributeView("acl"));
```

Chỉ chạy assertion cho POSIX permissions nếu `supportsFileAttributeView("posix")` trả `true`. Khi tạo file với permission ban đầu, giá trị thực có thể khác yêu cầu do chính sách như umask. Nếu feature không được hỗ trợ, test nên đánh dấu không áp dụng hoặc skip có lý do, thay vì báo lỗi ứng dụng.

### Case sensitivity và tên file

Không có một quy tắc case sensitivity chung cho mọi filesystem. Cùng một OS có thể gắn nhiều volume với semantics khác nhau. Hãy dùng thư mục tạm để probe thay vì hard-code giả định:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path directory = Files.createTempDirectory("case-probe-");
Path original = directory.resolve("CaseProbe.txt");
Path alternateCase = directory.resolve("caseprobe.txt");

Files.writeString(original, "probe", StandardCharsets.UTF_8);

boolean alternateExists = Files.exists(alternateCase);
boolean sameFile = alternateExists && Files.isSameFile(original, alternateCase);

System.out.println("alternateExists=" + alternateExists);
System.out.println("sameFile=" + sameFile);
```

Nếu `alternateCase` trỏ đến cùng file, filesystem xử lý tên không phân biệt hoa/thường cho probe đó. Nếu không tồn tại, có thể filesystem phân biệt hoa/thường. Dùng `Files.isSameFile(...)` để kiểm tra identity của file; `Path.equals(...)` chỉ so sánh biểu diễn path theo semantics của provider, không thay thế kiểm tra file identity.

Ngoài case sensitivity, cần kiểm tra tên có dấu, Unicode normalization, ký tự bị cấm, reserved names, độ dài path, symlink và quyền truy cập. Những quy tắc này có thể phụ thuộc filesystem, mount option, quyền người dùng và phiên bản OS.

### Symlink và permission không phải capability đồng nhất

`Files.createSymbolicLink(...)` có thể không được hỗ trợ hoặc bị từ chối bởi quyền hệ điều hành. Trên một số môi trường Windows, tạo symlink còn phụ thuộc quyền hoặc Developer Mode; trên Unix, quyền và mount option cũng ảnh hưởng. Hãy phân loại `UnsupportedOperationException`, `AccessDeniedException` và lỗi I/O theo điều kiện môi trường, đồng thời giữ một test riêng trên hệ thống triển khai thực tế nếu ứng dụng bắt buộc dùng symlink.

## 8. Kiểm thử WatchService theo semantics, không theo event sequence cứng

`WatchService` theo dõi thay đổi của directory hoặc object được đăng ký. Provider có thể dùng native notification facility hoặc cơ chế polling. Vì vậy thời điểm nhận event, thứ tự, số event và khả năng phát hiện file tồn tại rất ngắn đều có thể khác giữa OS và provider.

Những điều không nên giả định:

- Một lần ghi file luôn tạo đúng một `ENTRY_MODIFY`.
- `ENTRY_CREATE`, `ENTRY_MODIFY` và `ENTRY_DELETE` luôn đến theo một thứ tự cụ thể.
- Event được nhận ngay lập tức.
- Mọi thay đổi trên remote filesystem đều được phát hiện.
- File tạo rồi xóa rất nhanh luôn được phát hiện bởi provider dùng polling.
- Event modify có nghĩa chương trình ghi file đã hoàn tất.

Khi provider bỏ event vì quá tải, `WatchService` có thể phát `OVERFLOW`. Khi nhận `OVERFLOW`, consumer phải quét lại trạng thái directory để đồng bộ, không cố suy ra các thay đổi đã mất từ danh sách event còn lại.

### Mẫu kiểm thử WatchService

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

Path directory = Files.createTempDirectory("watch-test-");
Path createdFile = directory.resolve("new-entry.txt");

try (WatchService watcher = directory.getFileSystem().newWatchService()) {
    directory.register(
        watcher,
        StandardWatchEventKinds.ENTRY_CREATE,
        StandardWatchEventKinds.ENTRY_MODIFY,
        StandardWatchEventKinds.ENTRY_DELETE
    );

    Files.writeString(createdFile, "first version", StandardCharsets.UTF_8);

    boolean overflow = false;
    boolean createObserved = false;
    long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);

    while (!createObserved && !overflow) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            break;
        }

        WatchKey key = watcher.poll(remaining, TimeUnit.NANOSECONDS);
        if (key == null) {
            break;
        }

        for (WatchEvent<?> event : key.pollEvents()) {
            if (event.kind() == StandardWatchEventKinds.OVERFLOW) {
                overflow = true;
                continue;
            }

            if (event.kind() == StandardWatchEventKinds.ENTRY_CREATE
                    && event.context() instanceof Path relative
                    && relative.getFileName().toString().equals("new-entry.txt")) {
                createObserved = true;
            }

            // event.count() có thể lớn hơn 1 nếu event được gộp.
        }

        if (!key.reset()) {
            throw new AssertionError("Watch registration is no longer valid");
        }
    }

    if (!createObserved && !overflow) {
        throw new AssertionError("No create event received before timeout");
    }

    if (overflow) {
        // Rescan directory and rebuild the application's view of its contents.
        try (var entries = Files.list(directory)) {
            entries.forEach(System.out::println);
        }
    }

    // Dùng trạng thái file thực tế để xác nhận hậu điều kiện.
    if (!Files.exists(createdFile)) {
        throw new AssertionError("Created file is missing");
    }
}
```

Trong test thực tế, có thể cần lặp `poll(...)` đến deadline để nhận các event liên quan, vì một key có thể được signal nhiều lần và một event có thể đại diện nhiều lần xảy ra qua `count()`. Không chờ vô hạn; dùng timeout và log provider/OS khi thất bại. Với `OVERFLOW`, rescan là bước đồng bộ bắt buộc.

`FileSystem.newWatchService()` là optional operation với filesystem provider nói chung; provider không hỗ trợ có thể ném `UnsupportedOperationException`. Default provider của JDK phải hỗ trợ WatchService, nhưng các chi tiết quan sát vẫn phụ thuộc OS, filesystem và local/remote storage.

## 9. Ma trận kiểm thử đa môi trường

Không cần chạy mọi tổ hợp đầy đủ nếu chi phí quá lớn. Chọn ma trận bao phủ các khác biệt có ảnh hưởng đến ứng dụng:

| Trục | Bộ test đề xuất | Điều cần xác nhận |
| --- | --- | --- |
| OS | Windows, Linux, macOS | Path, permissions, symlink, file store và WatchService |
| JDK | JDK 27 build/vendor production; thêm JDK được hỗ trợ khác nếu cần | Locale data, TZDB, charset behavior và runtime compatibility |
| Locale | `vi-VN`, `en-US`, `de-DE`, `Locale.ROOT` | Decimal/grouping, date format, display names, parsing |
| Timezone | `UTC`, `Asia/Ho_Chi_Minh`, `America/New_York` hoặc vùng DST của nghiệp vụ | Default timezone, offset, gap/overlap và conversion instant/local |
| Charset | UTF-8 tường minh; default charset; `COMPAT` chỉ khi cần kiểm tra migration trên JDK hỗ trợ | File round-trip, import/export, console riêng |
| Filesystem | Default local FS; provider phụ trợ được ứng dụng dùng; network mount nếu có | Case, Unicode names, attribute views, symlink, file locking |
| WatchService | Local directory; network/provider khác nếu triển khai hỗ trợ | Event latency, coalescing, overflow, reset và rescan |

Một pipeline CI hợp lý có thể chạy unit tests với locale/timezone/charset được pin trên mọi OS, sau đó chạy integration tests riêng cho filesystem và WatchService trên từng runner. Nếu production dùng NFS, SMB, container bind mount hoặc volume của cloud provider, cần có một stage chạy trên loại storage tương ứng; local filesystem test không đại diện cho remote storage.

## 10. Tách unit test, integration test và process-default test

| Loại test | Mục tiêu | Cách cấu hình |
| --- | --- | --- |
| Unit test | Kiểm tra thuật toán định dạng, chuyển đổi thời gian, parsing | Truyền `Locale`, `ZoneId`, `Clock`, `Charset` tường minh |
| TZDB integration test | Kiểm tra quy tắc vùng thật và DST | Chọn region ID, ghi JDK/TZDB version, xác định expected transitions |
| Process-default test | Kiểm tra default locale/timezone/charset được JVM phát hiện | Fork JVM mới với `-Duser.*`, `-Dfile.encoding` khi phù hợp |
| Filesystem integration test | Kiểm tra provider, attributes, permissions, symlink, path | Temp directory trên đúng file store và OS mục tiêu |
| WatchService integration test | Kiểm tra event notification và rescan | Directory tồn tại trên provider mục tiêu, bounded timeout và overflow handling |

Đừng đổi default locale/timezone/charset toàn JVM trong các unit test chạy song song. Những giá trị global này nên được thiết lập khi process khởi động hoặc được truyền như dependency tường minh.

## 11. Các lỗi thường gặp

- **Dùng `Locale.getDefault()` trong logic cần kết quả cố định:** truyền locale rõ ràng; dùng `Locale.ROOT` cho dữ liệu máy đọc.
- **Chỉ test default FORMAT locale:** tên hiển thị có thể dùng DISPLAY locale riêng.
- **So sánh nguyên văn localized output trên các JDK khác nhau:** locale data có thể thay đổi; pin JDK hoặc kiểm tra cấu trúc/giá trị đã parse.
- **Dùng timezone abbreviation như `CST` hoặc `PST`:** chọn region ID IANA rõ ràng.
- **Dùng `LocalDateTime.now()` trong test:** inject `Clock.fixed(...)` để kiểm soát thời điểm.
- **Giả định local time luôn có đúng một offset:** kiểm tra gap và overlap bằng `ZoneRules.getValidOffsets(...)`.
- **Bỏ qua thay đổi TZDB:** ghi phiên bản rules và kiểm thử lại khi nâng JDK hoặc cập nhật timezone data.
- **Giả định default charset vẫn theo codepage của Windows:** JDK 18+ mặc định UTF-8; chỉ định charset trong mọi file/protocol contract.
- **Đồng nhất charset file với charset console:** kiểm tra `stdout.encoding`, `stdin.encoding` hoặc `Console.charset()` khi test console.
- **Hard-code dấu path hoặc giả định case sensitivity:** dùng `Path` theo thành phần và probe filesystem.
- **Giả định POSIX/DOS attributes luôn có:** kiểm tra `FileStore.supportsFileAttributeView(...)` trước.
- **Assert đúng một WatchService event:** chấp nhận event count/coalescing và không khóa cứng thứ tự.
- **Bỏ qua `OVERFLOW`:** quét lại directory để đồng bộ trạng thái.
- **Coi ENTRY_MODIFY là file đã ghi xong:** phối hợp với producer, dùng atomic rename hoặc giao thức file hoàn tất rõ ràng.
- **Chỉ test local disk trong khi production dùng remote mount:** bổ sung integration test trên đúng loại storage.

## 12. Quy trình thiết kế test có thể tái lập

1. Xác định hành vi nào phụ thuộc locale, timezone, charset, OS hoặc filesystem.
2. Với logic thuần, truyền `Locale`, `ZoneId`, `Clock` và `Charset` tường minh.
3. Với test default, fork process mới và pin system properties từ startup.
4. Dùng ngày/giờ cố định; test normal, DST gap và overlap riêng biệt.
5. Ghi nhận JDK build và TZDB version khi test phụ thuộc timezone rules thật.
6. Dùng file/directory tạm trên filesystem mục tiêu; ghi nhận provider, FileStore và attribute views.
7. Probe case sensitivity, symlink và permissions thay vì giả định theo tên OS.
8. Với WatchService, chờ bằng timeout, xử lý event count và `OVERFLOW`, rồi đối chiếu trạng thái filesystem.
9. Chạy CI trên OS, locale, timezone và storage đại diện cho production.
10. Lưu environment snapshot cùng log test để có thể tái hiện lỗi.

Kiểm thử đa môi trường tốt không cố làm mọi máy trả cùng một default. Nó tách biệt logic cần xác định với hành vi được phép phụ thuộc nền tảng, pin đầu vào khi cần tính tái lập và kiểm tra capabilities trước khi dùng tính năng tùy chọn. Cách làm này giúp phát hiện lỗi thực tế do locale, DST, encoding, filesystem và WatchService mà không biến các khác biệt hợp lệ của OS thành test failure giả.

## Tài liệu tham khảo

- [Locale — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html) — default locale, DISPLAY/FORMAT categories, BCP 47 và locale data.
- [DateTimeFormatter — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/format/DateTimeFormatter.html) — formatter với locale, zone và pattern tường minh.
- [Clock — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html) — `fixed`, `offset` và dependency injection cho kiểm thử thời gian.
- [ZoneId — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZoneId.html) — region IDs và system default timezone.
- [ZoneRules — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/zone/ZoneRules.html) — valid offsets, transitions, gap và overlap.
- [ZoneRulesProvider — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/zone/ZoneRulesProvider.html) — provider TZDB và phiên bản rules.
- [Charset — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html) — default charset UTF-8 và `file.encoding`.
- [Supported Encodings — Java SE 27](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html) — default charset, `COMPAT`, native encoding và console stream encodings.
- [FileSystems — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystems.html) — default filesystem và provider loading.
- [FileSystem — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystem.html) — path factory, file stores, attribute views và WatchService.
- [FileSystemProvider — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html) — provider SPI và scheme.
- [Path — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html) — path components, provider association và interoperability.
- [FileStore — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileStore.html) — kiểm tra supported attribute views.
- [PosixFileAttributeView — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html) — POSIX permissions và umask.
- [DosFileAttributeView — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/attribute/DosFileAttributeView.html) — DOS attributes.
- [WatchService — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html) — platform dependencies, event timing, remote filesystem và overflow.
- [WatchKey — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html) — pollEvents, reset và lifecycle.
- [WatchEvent — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html) — event kind, count và context.
- [JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400) — thay đổi default charset từ JDK 18.
