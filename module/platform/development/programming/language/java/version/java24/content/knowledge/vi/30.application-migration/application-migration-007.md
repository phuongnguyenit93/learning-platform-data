# Thiết kế kiểm thử hồi quy cho locale, TLS, serialization và xử lý ngoại lệ

## 1. Bài toán nâng cấp ứng dụng: “chạy được” chưa chứng minh tương thích

Khi nâng một ứng dụng từ JDK 17/21/23 lên **Java 24**, hoặc từ Java 24 sang **JDK 25 LTS, 26, 27**, việc `java -version` đúng và ứng dụng khởi động thành công chỉ chứng minh **lớp tương thích khởi động**. Những sai khác nguy hiểm hơn thường ở **đầu ra và hợp đồng tương tác**:

- Một ngày được định dạng khác nhau, giá trị tiền tệ đổi dấu phân cách, hoặc parser không còn đọc được chuỗi do bản Java cũ tạo.
- Kết nối TLS từng hoạt động nay không bắt tay được vì **chuỗi chứng chỉ, truststore, signature algorithm, cipher suite hoặc protocol** không còn phù hợp.
- Dữ liệu được ghi bằng `ObjectOutputStream` từ bản cũ không còn được `ObjectInputStream` đọc đúng, hoặc luồng dữ liệu độc hại vượt qua bộ lọc deserialization.
- Một lỗi nghiệp vụ vẫn xảy ra nhưng bị bắt/sắp xếp lại theo **exception type, cause, suppressed exceptions, timeout hoặc async wrapper** khác, làm API trả sai HTTP status hay tiến trình âm thầm bỏ qua lỗi.

Bài này thuộc chương **Nâng cấp ứng dụng lên Java 24** trong module `JAVA_VERSION_JAVA24`. Đề bài trực tiếp là **“Thiết kế kiểm thử hồi quy cho locale, TLS, serialization và xử lý ngoại lệ”**. Các ví dụ tập trung vào **Java SE APIs đang dùng được trên JDK 24–27**, không xây dựng tương thích bằng cách bật tính năng legacy thiếu an toàn.

> **Nguyên tắc:** So sánh **hợp đồng người dùng và dữ liệu** trên runtime đích, không so sánh mù quáng từng byte log, stack trace, định dạng theo CLDR hoặc thứ tự nội bộ JVM. Mọi khác biệt phải được phân loại là **bug, thay đổi được chấp nhận có chủ đích, hoặc hành vi không được bảo đảm**.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Lập **regression matrix** cho bốn miền: locale, TLS, Java serialization và exception handling.
2. Chọn **baseline JDK**, bản Java đích, OS, timezone, truststore, locale và test fixtures có thể tái tạo.
3. Dùng **CLDR/Javadoc** để giải thích thay đổi định dạng ngày, số, tiền tệ; giữ định dạng **machine-to-machine** độc lập locale.
4. Kiểm tra TLS **positive/negative handshakes**, hostname verification, chứng chỉ, trust anchors, TLS 1.2/1.3 và thuật toán bị vô hiệu hóa.
5. Kiểm thử **serialVersionUID**, fixture được tạo bởi JDK/phiên bản ứng dụng cũ, `ObjectInputFilter` và phản ứng với dữ liệu lỗi.
6. Xác minh **exception class, cause chain, suppressed exceptions, async completion và error mapping** không phụ thuộc toàn văn thông báo.
7. Tạo test harness Java chạy trên JDK 24+ mà **không cần preview**, có cả ca âm được kiểm soát.
8. Phân biệt những điểm **đặc thù của JDK 24** với những hướng dẫn vẫn đúng đến **JDK 27 (29/11/2026)**.

## 2. Phạm vi thay đổi theo JDK và tiêu chí đối chiếu

Không phải mọi kiểm thử trong bài là do **một thay đổi mới của JDK 24** gây ra. Một số rủi ro xuất hiện khi ứng dụng nâng từ bản JDK **cũ hơn**, một số phụ thuộc chính sách bảo mật hoặc dữ liệu CLDR mới, và một số là hợp đồng ứng dụng đã tồn tại lâu năm.

| Miền | JDK 24 / điểm liên quan | Khi chạy JDK 25–27 | Điều phải kiểm |
| --- | --- | --- | --- |
| **Locale/CLDR** | JDK 24 sử dụng **CLDR 46**; provider legacy **JRE/COMPAT đã bị loại bỏ từ JDK 23**. | JDK 25 dùng **CLDR 47**; JDK 26 **CLDR 48**; JDK 27 **CLDR 48.2**. | Format/parse và dữ liệu hiển thị có thể thay đổi giữa release. |
| **Charset/timezone** | UTF-8 là default charset chuẩn kể từ **JDK 18 (JEP 400)**; tzdb được cập nhật theo các bản JDK. | Không giả định locale/timezone/tzdb của OS, image hoặc JDK luôn giống nhau. | Chỉ định `Charset`, `Locale`, `ZoneId` cho hợp đồng máy. |
| **TLS/JSSE** | TLS 1.2/1.3 đang là giao thức phù hợp; JDK 24 có tùy chọn **số TLS 1.3 NewSessionTicket** và cơ chế vô hiệu hóa cipher suites theo pattern. | Thuật toán, chính sách PKIX, nhà cung cấp chứng chỉ, truststore và khả năng TLS có thể tiếp tục đổi. | Handshake dương/âm, chain, SAN, mTLS, algorithm constraints, resumption. |
| **Java serialization** | `Serializable`, `ObjectInputStream`, `ObjectInputFilter` vẫn có; lọc theo **JEP 290/JEP 415**. | Các APIs này tiếp tục tồn tại, nhưng format Java serialization không nên là giao thức mới cho dữ liệu không tin cậy. | Backward/forward fixtures, UID, graph limits, allowlist, lỗi dữ liệu. |
| **Exceptions** | **Security Manager bị vô hiệu hóa** (JEP 486); warning/deny của JNI và `sun.misc.Unsafe` theo JEP 472/498. | Hành vi runtime/config của từng bản cần kiểm; các lỗi nghiệp vụ/IO/async vẫn cần contract tests. | Loại lỗi, cause, suppressed, cleanup, interrupt, HTTP status và retry. |

**Nguồn phiên bản:** [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html), [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html), [LocaleServiceProvider JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/spi/LocaleServiceProvider.html), [Oracle JDK 24 Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html).

**Chỉ cập nhật kiến thức còn áp dụng:** `-Djava.locale.providers=JRE,CLDR` hay `COMPAT` **không phải giải pháp cho JDK 24–27**, vì legacy locale data đã bị xóa từ JDK 23. Hạ TLS xuống TLS 1.0/1.1 hoặc tắt hostname validation để “test xanh” cũng không phải cách nâng cấp an toàn.

## 3. Thiết kế regression suite: nhiều lớp bằng chứng, không chỉ unit tests

Một thiết kế tốt có **ba trục chính**:

1. **Môi trường:** JDK version/vendor/build, OS/architecture, container image, timezone, locale, security properties, truststore/certificates và dependency versions.
2. **Hợp đồng:** định dạng người dùng, dữ liệu máy, bảo mật TLS, schema tuần tự hóa, lỗi nghiệp vụ/API.
3. **Mức kiểm thử:** unit, component, integration và end-to-end, có **positive cases, negative cases và historical fixtures**.

```mermaid
flowchart TD
    A["Baseline: JDK cũ + app/dependencies"] --> B["Capture fixtures và kết quả được duyệt"]
    B --> C["Đóng băng test inputs: locale/zone/cert/serialized bytes"]
    C --> D["Chạy cùng tests trên JDK 24"]
    D --> E["Chạy tiếp trên JDK 25 LTS / 27"]
    E --> F{"Kết quả khác baseline?"}
    F -->|"Không"| G["Pass nếu security negatives vẫn fail đúng"]
    F -->|"Có"| H["Phân loại: regression hay policy/CLDR update?"]
    H --> I["Sửa code/contract/fixtures có review"]
    I --> J["Lặp lại matrix + performance + rollout"]
```

### 3.1. Phân chia suites

| Suite | Test điển hình | Tiêu chuẩn pass |
| --- | --- | --- |
| `locale-unit` | Date/number/currency/case mapping/parse/tz | Invariants được bảo đảm, fixed clock, explicit locale/zone. |
| `locale-snapshot` | Text hiển thị tại `vi-VN`, `en-US`, `tr-TR` và các locale sản phẩm dùng | Golden theo **CLDR/JDK** đã review; không lấy snapshot cũ làm chân lý vĩnh viễn. |
| `tls-handshake` | TLS 1.3 và 1.2, SAN, CA chain, truststore, mTLS nếu có | Chấp nhận peer hợp lệ, từ chối peer sai hoặc không tin cậy. |
| `tls-negative` | Wrong hostname, expired/revoked cert theo policy, disabled cipher, wrong client cert | Handshake **thất bại đúng lý do an ninh**, không có bypass. |
| `serialization-compat` | Đọc fixture do bản cũ ghi, ghi bản mới rồi bản cũ đọc (nếu có yêu cầu) | Graph/fields giữ semantics; UID và schema evolution đúng hợp đồng. |
| `serialization-security` | Unknown class, quá depth/refs/bytes, corrupted streams | Rejected/exception; không khởi tạo object nguy hiểm. |
| `exception-contract` | Validation, parse, IO, TLS, serialization, timeout, async | Exception/cause/status/retry/cleanup đúng, không swallow hoặc rò tài nguyên. |
| `end-to-end` | Request hoàn chỉnh với locale, TLS, payload lưu trữ và thất bại downstream | HTTP response, audit, idempotency và độ trễ phù hợp SLO. |

### 3.2. Tái lập baseline đáng tin cậy

Ghi vào test report, **không hardcode trong logic ứng dụng**:

```text
JDK: vendor + full version/build
OS/CPU: distro/architecture; container image digest
Default Locale / FORMAT Locale / DISPLAY Locale
java.locale.providers; file.encoding; user.timezone
java.time/tzdb version (ghi từ runtime khi cần)
JSSE provider; enabled protocols; disabled algorithms
KeyStore/TrustStore sources, certificate fingerprints + expiry
App SHA/commit, dependencies, build tool; test fixture version
GC/startup flags; security configuration additions
```

`java.version` đơn độc không đủ: hai JDK có thể cùng major version nhưng khác **patch update, cacerts, crypto provider hoặc CLDR/tzdata patch set**. Không log password của keystore/truststore, private keys hoặc full TLS secrets.

### 3.3. Hai phương pháp đối chứng

- **Binary compatibility test:** lấy **cùng application JAR** đã biên dịch cho baseline, chạy lần lượt trên JDK baseline và JDK mới. Đặt riêng environment; phát hiện behavior changes mà không trộn với đổi compiler/source.
- **Rebuild test:** biên dịch lại source bằng toolchain đích và `javac --release <minimum-supported-version>`, cập nhật dependencies được duyệt, sau đó chạy toàn bộ tests. Phát hiện API removed/deprecated/linkage khác.
  
Một JAR biên dịch bằng `--release 24` **không chạy trên JDK 21**; nếu cần test chéo baseline JDK 21, biên dịch bằng **`--release 21`** và không sử dụng API chỉ có từ JDK 24 trong artifact chung.

## 4. Locale: kiểm tra định dạng hiển thị mà không làm hỏng định dạng máy

### 4.1. Tại sao CLDR thay đổi lại gây regression?

Kể từ **JDK 9**, **CLDR** được dùng mặc định cho dữ liệu locale. CLDR được cập nhật giữa các bản JDK nên có thể thay đổi:

- Ký hiệu phân cách hàng nghìn/thập phân, khoảng trắng chuẩn hoặc non-breaking space.
- Cách hiển thị tháng, thứ, ngày, múi giờ và tên ngôn ngữ/quốc gia.
- Ký hiệu tiền tệ, số chữ số thập phân thông thường, cách đặt mã tiền tệ.
- Cách viết hoa/chữ thường theo ngôn ngữ, collation, các extension của locale.
- Pattern parse mà `DateFormat`/`DateTimeFormatter` hoặc `NumberFormat` chọn ở dạng localized.

**JDK 24 = CLDR 46, JDK 25 = 47, JDK 26 = 48, JDK 27 = 48.2**, theo Javadoc `LocaleServiceProvider` hiện hành. Thay đổi formatting vì CLDR **không luôn là lỗi JDK**; nó có thể là dữ liệu ngôn ngữ mới được chuẩn hóa. Regression test cần tách **contract máy** khỏi **snapshot giao diện**.

### 4.2. Nhóm test locale cần có

| Dữ liệu | Ca dương | Ca âm/ranh giới | Assertion |
| --- | --- | --- | --- |
| Date trong giao diện | `LocalDate` cố định với `vi-VN`, `en-US` | Locale lạ, ngày cuối tháng/năm nhuận | Format thành chuỗi hợp lệ; parse theo cùng contract; snapshot được review. |
| Timestamp trên API | `Instant`/`OffsetDateTime` định dạng ISO 8601 | DST gap/overlap, timezone không khai báo | UTC/offset explicit, round-trip bằng dữ liệu, không dựa OS default. |
| Number | `BigDecimal` với `NumberFormat` | Số âm, số 0, large values, phân cách đặc biệt | Round-trip trong tolerance/precision đã quy định. |
| Money | Currency code `VND`, `USD`; amount theo `BigDecimal` | Âm, rounding mode, giá trị nhiều decimals | Storage = số/currency code cố định; presentation có thể thay theo CLDR. |
| Text casing | `Locale.ROOT` cho keys; `tr-TR` cho Turkish letters | `i/İ/ı/I`, Unicode combining marks | Keys nội bộ ổn định; UI casing theo locale. |
| Sort/search | `Collator` với locale cụ thể | Dấu tiếng Việt, đồng âm, supplementary chars | Đánh giá tập expected theo version, không assume raw UTF-16 order là locale sort. |
| Default locale | `Locale.getDefault()`/`FORMAT`/`DISPLAY` | OS/container khác `LANG`, `LC_ALL` | Không phụ thuộc default trong payload persistent/API. |
| Charset | UTF-8 cho file/network | Byte không hợp lệ, charset khác | Dùng `StandardCharsets.UTF_8`; có error policy. |

### 4.3. Cái gì nên dùng giá trị cố định, cái gì không?

**Golden ổn định cho giao tiếp máy:**

```text
2026-08-15T10:15:30Z
12345.67
USD
```

Lưu timestamp dạng ISO 8601/epoch, tiền dưới dạng `BigDecimal` hoặc integer minor units + mã ISO 4217, và dùng encoding UTF-8 được tuyên bố tường minh. Không serialise một giá trị tiền nghiệp vụ bằng `NumberFormat.getCurrencyInstance(Locale.getDefault())`.

**Text hiển thị cho người dùng** được phép khác theo CLDR release. Khi snapshot khác, thực hiện review với product/i18n thay vì cập nhật golden vô điều kiện hoặc quay lại provider `COMPAT` vốn không còn.

### 4.4. Không nhầm Locale với timezone

`Locale` quyết định cách diễn đạt; `ZoneId` quyết định quy chiếu thời gian địa phương. Ví dụ:

```java
Instant instant = Instant.parse("2026-08-15T10:15:30Z");
ZonedDateTime local =
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
DateTimeFormatter formatter =
        DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
                .withLocale(Locale.forLanguageTag("vi-VN"));
String display = formatter.format(local);
```

Đây là **đoạn tích hợp**, cần các import `java.time.*` và `java.time.format.*`. Có thể thay đổi **pattern localized** theo CLDR, nhưng instant UTC ban đầu vẫn là cùng mốc thời gian. Kiểm tra DST ở zone có thay đổi giờ (ví dụ `America/New_York`) và cập nhật tzdb; **không suy timezone từ locale**.

## 5. Ví dụ độc lập: `LocaleRegressionDemo.java`

Ví dụ này có **assertion bền vững** cho dữ liệu máy và format/parse, đồng thời **in ra** những chuỗi localized để người học tạo snapshot có review. Nó **không khóa cứng dấu phân cách số hoặc tên tháng** theo một CLDR cũ.

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.List;
import java.util.Locale;

public final class LocaleRegressionDemo {
    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        Instant fixed = Instant.parse("2026-08-15T10:15:30Z");
        require("2026-08-15T10:15:30Z".equals(fixed.toString()),
                "Instant representation changed");

        BigDecimal amount = new BigDecimal("12345.67");
        require("12345.67".equals(amount.toPlainString()),
                "Machine decimal format changed");

        LocalDate date = LocalDate.of(2026, 8, 15);
        var locales = List.of(
                Locale.forLanguageTag("vi-VN"),
                Locale.US,
                Locale.forLanguageTag("tr-TR"));

        for (Locale locale : locales) {
            var dateFmt = DateTimeFormatter
                    .ofLocalizedDate(FormatStyle.MEDIUM)
                    .withLocale(locale);

            String dateText = dateFmt.format(date);
            LocalDate restored = LocalDate.parse(dateText, dateFmt);
            require(date.equals(restored), "Date round-trip: " + locale);

            NumberFormat numberFmt =
                    NumberFormat.getNumberInstance(locale);
            numberFmt.setMinimumFractionDigits(2);
            numberFmt.setMaximumFractionDigits(2);

            String numberText = numberFmt.format(amount);
            double parsed = numberFmt.parse(numberText).doubleValue();
            require(Math.abs(parsed - 12345.67) < 0.000001,
                    "Number round-trip: " + locale);

            String zoneText = DateTimeFormatter
                    .ofLocalizedDateTime(FormatStyle.MEDIUM)
                    .withLocale(locale)
                    .format(fixed.atZone(
                            ZoneId.of("Asia/Ho_Chi_Minh")));

            System.out.printf(
                    "%s | date=%s | number=%s | localTime=%s%n",
                    locale.toLanguageTag(),
                    dateText, numberText, zoneText);
        }

        // Locale.ROOT dành cho identifier machine, không phải UI.
        require("id".equals("ID".toLowerCase(Locale.ROOT)),
                "Case normalization");
        // Turkish casing là ca kiểm thử có ngữ nghĩa ngôn ngữ rõ.
        require("\u0130".equals("i".toUpperCase(
                Locale.forLanguageTag("tr-TR"))),
                "Turkish upper case");

        System.out.println("Locale regression invariants: PASS");
    }
}
```

Trên **JDK 24–27**:

```bash
javac --release 24 LocaleRegressionDemo.java
java -Duser.language=vi -Duser.country=VN \
     -Duser.timezone=Asia/Ho_Chi_Minh \
     -Dfile.encoding=UTF-8 \
     LocaleRegressionDemo
```

Bạn có thể thử một lần khác với `-Duser.language=en -Duser.country=US`. Vì demo chỉ định `Locale`/`ZoneId` cho những phần quan trọng, các **assertions** nên vẫn pass; đầu ra localized có thể khác giữa CLDR/JDK. Lưu output như **bằng chứng để review**, không coi toàn bộ output là immutable API contract.

**Không dùng `-Djava.locale.providers=COMPAT,CLDR` để sửa chênh lệch trên JDK 24–27:** legacy `COMPAT/JRE` provider bị loại bỏ từ **JDK 23**. Nếu cần một định dạng cũ bắt buộc, hãy mô tả bằng **`DateTimeFormatter.ofPattern(..., locale)`**, tài liệu hóa rõ ràng và test parse cả dữ liệu cũ.

## 6. TLS: định nghĩa security contract trước khi đo handshake

Một ca TLS không đơn thuần là `https://...` trả 200. Nó còn phải chứng minh **đã xác thực server đúng tên**, chọn giao thức/thuật toán phù hợp và không âm thầm dùng kết nối thiếu kiểm tra certificate.

**JSSE** là implementation API chủ đạo trên Oracle/OpenJDK. Những nơi cần xét:

- **`SSLContext`**, `SSLSocket`/`SSLEngine` và `HttpsURLConnection`/`java.net.http.HttpClient`.
- Truststore/`TrustManagerFactory`: những CA/certificates nào được ứng dụng chấp nhận.
- Keystore/`KeyManagerFactory`: server identity và client certificate khi dùng mTLS.
- **`SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`**: xác minh hostname/IP trong ứng dụng dùng raw `SSLSocket`/`SSLEngine`.
- **`jdk.tls.disabledAlgorithms`**: giao thức, cipher suites, signatures/key exchange bị policy vô hiệu hóa.
- **`jdk.certpath.disabledAlgorithms`**: thuật toán bị hạn chế khi xác minh certificate path.
- TLS 1.3 session tickets/resumption, SNI, ALPN, timeout và client auth nếu sản phẩm có sử dụng.

**Đừng kết luận TLS 1.0/1.1 là lựa chọn khả dụng để tương thích:** nhiều JDK hiện hành vô hiệu hóa chúng theo policy. Mục tiêu là **TLS 1.3**, và TLS 1.2 được hỗ trợ khi cần tương thích với peer phù hợp chính sách. Không xóa algorithm constraints hay tắt trust/hostname verification để làm test xanh.

### 6.1. Test matrix cho TLS

| Test | Input / điều kiện | Kỳ vọng |
| --- | --- | --- |
| TLS 1.3 handshake | Server/client hỗ trợ TLS 1.3, chain hợp lệ | Thành công, negotiated protocol/cipher thuộc allowlist. |
| TLS 1.2 compatibility | Peer chỉ TLS 1.2, cipher được phép | Thành công nếu sản phẩm hỗ trợ TLS 1.2. |
| Version không tương thích | Một phía chỉ protocol bị chặn/không hỗ trợ | **Thất bại**, không downgrade vô kiểm soát. |
| SAN/hostname | Kết nối `127.0.0.1` với cert SAN IP tương ứng | Thành công sau xác thực hostname. |
| Wrong hostname | Cert chỉ cho `localhost`/IP khác | **Handshake phải thất bại** khi endpoint identification bật. |
| Unknown CA | Client truststore không chứa CA/server cert | **Handshake phải thất bại**; không có trust-all fallback. |
| Expired/not-yet-valid cert | Cert không hợp lệ theo thời gian test cố định | Không được chấp nhận theo certificate validation policy. |
| Missing intermediate | Chain không xây dựng được | Không được chấp nhận trừ khi trust path hợp lệ theo policy. |
| Disabled signature/key | Cert/cipher dùng thuật toán bị policy cấm | Thất bại đúng nguyên nhân an toàn. |
| mTLS | Client có chứng chỉ hợp lệ và server yêu cầu client auth | Thành công với danh tính đúng; thiếu/sai cert phải bị từ chối. |
| SNI/ALPN | Virtual-host server hoặc HTTP/2 khi thực sự dùng | Negotiated SNI/ALPN, cert/server name hợp lệ. |
| Resumption/tickets | Hai kết nối có chính sách session tickets cụ thể | Không giả định mỗi kết nối luôn được resume; đối chiếu metrics thực. |
| Network timeout | Server không trả handshake/đứt kết nối | Timeout hợp lý, đóng socket, retry chỉ theo policy. |

### 6.2. Điểm riêng của JDK 24 đáng đưa vào regression

[Oracle JDK 24 Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html) nêu:

1. **Configurable New Session Tickets Count for TLSv1.3**: kiểm tra giá trị **`jdk.tls.server.newSessionTicket`** khi ứng dụng phụ thuộc session resumption/handshake overhead.
2. **Mechanism to Disable TLS Cipher Suites by Pattern Matching**: xem chính sách cipher suites thực của runtime và các mẫu vô hiệu hóa. Không hardcode một danh sách cipher mặc định bất biến.
3. **Support for Including Security Properties Files**: các security policy files/layers có thể khác giữa image cũ và mới; phải audit cấu hình được nạp khi chạy.
  
Từ **JDK 25** có thêm thay đổi TLS/security; vì vậy suite phải tiếp tục chạy trên JDK 25/27 thay vì coi JDK 24 là chuẩn cuối cùng.

### 6.3. Xác minh security properties đúng cách

`System.getProperty("jdk.tls.disabledAlgorithms")` **không phải** nơi chuẩn để đọc một **security property**. Khi cần chẩn đoán trong code:

```java
import java.security.Security;

System.out.println("TLS disabled policy: "
        + Security.getProperty("jdk.tls.disabledAlgorithms"));
System.out.println("PKIX disabled policy: "
        + Security.getProperty("jdk.certpath.disabledAlgorithms"));
```

Đây là **đoạn tích hợp**; trong sản phẩm, không đưa cấu hình nhạy cảm hoặc thông tin nội bộ không cần thiết vào log công khai. `SSLContext.getDefault().getSupportedSSLParameters()` trả về các khả năng có thể hỗ trợ; **không đồng nghĩa giao thức sẽ được phép/được thương lượng trong connection cụ thể**.

## 7. Ví dụ tích hợp TLS trên loopback, không bỏ qua xác thực

Demo này tạo **certificate tự ký chỉ cho môi trường thực hành**, sử dụng truststore **riêng của test** để client chỉ tin certificate đó. Không dùng `TrustManager` nhận mọi chứng chỉ, không tắt hostname verification.

### 7.1. Tạo certificate và truststore **chỉ để test**

Trong thư mục thực hành tạm thời, chạy `keytool` của JDK; ví dụ Linux/macOS Bash (các lệnh có thể đặt thành một dòng trong PowerShell):

```bash
keytool -genkeypair \
  -alias localhost \
  -keyalg RSA -keysize 3072 -sigalg SHA256withRSA \
  -validity 7 -dname "CN=localhost" \
  -ext "SAN=DNS:localhost,IP:127.0.0.1" \
  -storetype PKCS12 -keystore server.p12 \
  -storepass changeit -keypass changeit -noprompt

keytool -exportcert -rfc \
  -alias localhost -keystore server.p12 \
  -storepass changeit -file localhost-test.crt

keytool -importcert -noprompt \
  -alias trusted-localhost -file localhost-test.crt \
  -storetype PKCS12 -keystore trust.p12 \
  -storepass changeit
```

**`changeit` là password công khai của demo**, tuyệt đối **không dùng làm secret production**. Test keystore/truststore nên được tạo trong thư mục cách ly, không commit private key vào repository; CI nên tạo mới rồi dọn dẹp. `-validity 7` khiến fixture hết hạn sau 7 ngày: phù hợp demo ngắn, nhưng cho regression dài hạn hãy **tạo động mỗi lần chạy** hoặc có chính sách fixture rotation thay vì một certificate vĩnh viễn.

### 7.2. Tệp `LocalTlsRegressionDemo.java`

```java
import java.io.InputStream;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public final class LocalTlsRegressionDemo {
    static KeyStore load(Path path, char[] password) throws Exception {
        KeyStore ks = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(path)) {
            ks.load(in, password);
        }
        return ks;
    }

    static SSLContext serverContext(Path path) throws Exception {
        char[] password = "changeit".toCharArray(); // TEST ONLY
        KeyManagerFactory factory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        factory.init(load(path, password), password);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(factory.getKeyManagers(), null,
                new SecureRandom());
        java.util.Arrays.fill(password, '\0');
        return context;
    }

    static SSLContext clientContext(Path path) throws Exception {
        char[] password = "changeit".toCharArray(); // TEST ONLY
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init(load(path, password));
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, factory.getTrustManagers(),
                new SecureRandom());
        java.util.Arrays.fill(password, '\0');
        return context;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java LocalTlsRegressionDemo "
                  + "server.p12 trust.p12");
        }

        SSLContext serverCtx = serverContext(Path.of(args[0]));
        SSLContext clientCtx = clientContext(Path.of(args[1]));
        var loopback = InetAddress.getByName("127.0.0.1");

        try (SSLServerSocket server = (SSLServerSocket)
                    serverCtx.getServerSocketFactory()
                             .createServerSocket(0, 10, loopback);
             ExecutorService executor =
                    Executors.newVirtualThreadPerTaskExecutor()) {
            server.setEnabledProtocols(new String[] {"TLSv1.3"});
            server.setSoTimeout(10000);

            Future<String> accepted = executor.submit(() -> {
                try (SSLSocket peer = (SSLSocket) server.accept()) {
                    peer.setSoTimeout(10000);
                    peer.setEnabledProtocols(new String[] {"TLSv1.3"});
                    peer.startHandshake();
                    return peer.getSession().getProtocol();
                }
            });

            try (SSLSocket client = (SSLSocket)
                    clientCtx.getSocketFactory().createSocket(
                            "127.0.0.1", server.getLocalPort())) {
                client.setSoTimeout(10000);
                client.setEnabledProtocols(new String[] {"TLSv1.3"});

                // Raw SSLSocket phải tự bật endpoint identity check.
                SSLParameters params = client.getSSLParameters();
                params.setEndpointIdentificationAlgorithm("HTTPS");
                client.setSSLParameters(params);
                client.startHandshake();

                String version = client.getSession().getProtocol();
                String cipher = client.getSession().getCipherSuite();
                if (!"TLSv1.3".equals(version)) {
                    throw new AssertionError("Expected TLSv1.3");
                }
                System.out.println("Client negotiated: "
                        + version + " / " + cipher);
            }

            if (!"TLSv1.3".equals(accepted.get(
                    15, TimeUnit.SECONDS))) {
                throw new AssertionError("Server TLS version mismatch");
            }
            System.out.println("Authenticated loopback TLS: PASS");
        }
    }
}
```

Biên dịch/chạy trên **JDK 24–27**:

```bash
javac --release 24 LocalTlsRegressionDemo.java
java LocalTlsRegressionDemo server.p12 trust.p12
```

**Đầu ra kỳ vọng về mặt hợp đồng**: chương trình in negotiated TLS version/cipher và **`Authenticated loopback TLS: PASS`**. Cipher cụ thể phụ thuộc JDK/provider/policy; không hardcode một cipher duy nhất trừ khi **protocol policy của sản phẩm** thực sự yêu cầu. Vì TLS v1.3 và certificate/key fixture có thể thay đổi theo môi trường, không coi toàn bộ log handshake là golden test.

### 7.3. Negative tests quan trọng

- Đổi **client truststore** sang store không chứa certificate server: handshake phải thất bại; đừng tạo trust manager “accept all” để lách.
- Dùng certificate có SAN khác `127.0.0.1`, nhưng vẫn kết nối tới IP này: với endpoint identification bật, **phải từ chối danh tính sai**.
- Đổi certificate đã hết hạn (tạo fixture hợp lệ về mặt cú pháp nhưng không hợp lệ thời gian): verifier phải từ chối theo chính sách.
- Nếu sản phẩm hỗ trợ **mTLS**, bật `setNeedClientAuth(true)` ở server và chạy hai ca **có/không có client certificate**.
- Chạy TLS 1.2 **chỉ khi sản phẩm thực sự hỗ trợ**; không tắt disabled-algorithm policy để buộc một cipher lỗi thời pass.
- Thử **wrong trust anchor và wrong hostname** tách biệt để tránh một lỗi che lỗi kia. Trong CI phải reset test context giữa các ca.

Đây là ví dụ **tập trung vào ca dương**; các ca âm là những kịch bản cấu hình certificate/SSLContext riêng, không phải lời khẳng định file này đã tự thực hiện tất cả negative tests.

## 8. Chẩn đoán TLS thất bại mà không suy diễn từ thông báo lỗi

### 8.1. Phân biệt các nhóm exception

| Triệu chứng | Nguyên nhân khả dĩ | Cần xác minh |
| --- | --- | --- |
| `SSLHandshakeException` | Certificate untrusted, wrong SAN, protocol/cipher mismatch, signature constraints. | Cause chain, `TrustManager`, certificate chain, enabled/negotiated protocols. |
| `SSLProtocolException` | Vi phạm thông điệp/phiên bản/logic protocol. | Phía client/server và TLS handshake transcript. |
| `SSLException` | TLS-level failure khác, đóng/record/engine state. | Transport, handshake phase, JSSE details. |
| `CertPathValidatorException`/`CertificateException` | Cert path/time/algorithm/revocation policy. | Trust anchors, PKIX policy, dates, chain, revocation. |
| `UnknownHostException`/`ConnectException` | DNS/TCP/connectivity trước handshake. | DNS, network path, firewall, port. |
| `SocketTimeoutException` | Connect/read/handshake không hoàn tất trong timeout. | Time budget và remote behavior, không tự coi là certificate error. |

Lưu ý: **exception class cụ thể có thể được bọc** bởi `HttpClient`, framework hoặc `ExecutionException`/`CompletionException`. Test nên xác minh **ngữ nghĩa** và nguyên nhân có thể quan sát, không khóa chặt một chuỗi thông báo SunJSSE.

### 8.2. Công cụ JSSE debugging

Trên staging/test, dùng:

```bash
java -Djavax.net.debug=ssl:handshake \
     LocalTlsRegressionDemo server.p12 trust.p12
```

Nếu cần kiểm tra chính sách certificate chain:

```bash
java -Djavax.net.debug=ssl,handshake,trustmanager \
     -Djava.security.debug=certpath \
     LocalTlsRegressionDemo server.p12 trust.p12
```

**Cẩn trọng:** JSSE debug logs có thể chứa thông tin chi tiết về certificate, server identities, handshake, key management và hạ tầng; không bật `all`/`plaintext` trên production rồi lưu vô hạn. Định dạng debug **không được JSSE bảo đảm ổn định giữa các phiên bản**.

Kiểm tra `java.security` thực tế của **runtime image**, `cacerts`/custom truststore, OS CA policy và TLS termination proxy. Một kết nối thành công trên laptop nhưng thất bại trong container có thể do **khác truststore, timezone/cert validity hoặc DNS**, không nhất thiết do “Java 24 lỗi TLS”.

## 9. Java serialization: test dữ liệu cũ, schema evolution và độ an toàn

**Java Object Serialization** (`Serializable`, `ObjectOutputStream`, `ObjectInputStream`) vẫn có trong Java 24–27. Tuy vậy, nó không phải định dạng mới được khuyến nghị để truyền payload **không đáng tin cậy** qua API/public network. Tác động chính khi nâng cấp là **tương thích dữ liệu từng được ghi ra** hoặc luồng RMI/cache/session còn dùng serialization.

### 9.1. Những điều cần kiểm tra

| Thành phần | Trường hợp regression | Assertion cần có |
| --- | --- | --- |
| **`serialVersionUID`** | Class thay đổi hoặc UID không được khai báo rõ | Đọc fixtures cũ khi tương thích; UID mismatch gây `InvalidClassException`. |
| **Field evolution** | Thêm/bớt field, đổi tên/type, primitive default | Dữ liệu cũ có semantics đúng, không bất ngờ mất thông tin bắt buộc. |
| **Custom `readObject`/`writeObject`** | Code thay giữa phiên bản | Vẫn đọc và validate invariant, không gọi side effects nguy hiểm. |
| **`Externalizable`** | Giao thức tùy biến `readExternal`/`writeExternal` | Có version và backward readers phù hợp. |
| **Collection/object graph** | List/Map/nested objects, shared references/cycles | Cấu trúc, reference identity và bounds đúng theo contract. |
| **Serializable records** | Class chuyển từ POJO sang record hoặc ngược lại | Kiểm tra riêng semantics record serialization, constructor/UID; không suy tự động tương thích. |
| **Missing class** | Fixture tham chiếu class đã đổi package hoặc bị bỏ | Lỗi `ClassNotFoundException` hoặc migration path đã thiết kế. |
| **Corrupted/truncated bytes** | File/network cắt giữa chừng | `EOFException`, `StreamCorruptedException` hoặc lỗi đọc phù hợp, không trả object hợp lệ giả. |
| **Deserialization filter** | Class không thuộc allowlist, quá depth/refs/size | Rejected với exception; không cho thực thi gadget/object graph ngoài phạm vi. |
| **Cross-version fixtures** | Baseline app ghi, target app đọc; target ghi, baseline đọc khi yêu cầu | Giá trị/behavior đúng; test **semantic equality**, không chỉ byte equality. |

**Không chỉ kiểm tra `serialVersionUID`.** UID giống nhau không đảm bảo những thay đổi trong `readObject`, kiểu field, superclass hoặc dữ liệu nullable đều tương thích đúng.

### 9.2. Bộ fixtures cần lưu

Nếu ứng dụng từng tồn tại trên Java 17/21:

1. `order-v1.ser` được tạo bởi **phiên bản app cũ trên JDK baseline**, có đầy đủ metadata của schema.
2. `order-v1-nullable.ser` cho phép kiểm tra newly optional fields.
3. `order-v1-nested.ser` cho collections và reference sharing.
4. `order-v1-malformed.ser` hoặc truncated bytes cố ý.
5. `order-unsupported-class.ser` để chắc deny policy hoạt động.
6. Dữ liệu có cyclic graph/depth lớn (giới hạn nhỏ trong test để tránh DOS).

Đây là **tên fixture gợi ý trong dự án thử nghiệm**, worker **không tạo các file này trong workspace**. Golden fixtures phải được version-control theo chính sách dữ liệu thử, **không chứa PII, secret hoặc payload deserialization độc hại không được cô lập**. Một `.ser` fixture là binary cần test trên runtime đích, không phải văn bản nên so sánh raw bytes vô điều kiện.

## 10. Bộ lọc deserialization: không để dữ liệu không tin cậy lọt qua

Từ **JEP 290** và **JEP 415**, `ObjectInputFilter` hỗ trợ:

- **JVM-wide filter** với `jdk.serialFilter` từ startup hoặc Java security property.
- **Stream-specific filter** qua `ObjectInputStream.setObjectInputFilter`.
- **Filter factory** `jdk.serialFilterFactory` để điều phối filter theo từng stream/context.

Một filter có thể giới hạn **class types, maximum array size, graph depth, references, stream bytes**. Nhưng **Java không tự bật một filter an toàn cho mọi ứng dụng**: theo tài liệu Oracle, serialization filtering phải được cấu hình; nếu không, nguy cơ deserialization dữ liệu không đáng tin vẫn tồn tại.

### 10.1. Tại sao “UNDECIDED” có thể nguy hiểm?

`ObjectInputFilter.Status` gồm:

- `ALLOWED`: ứng dụng chủ ý chấp nhận class/giới hạn tương ứng.
- `REJECTED`: từ chối.
- `UNDECIDED`: filter chưa quyết định; nếu không được xử lý bằng chính sách chặt chẽ, **không tự đồng nghĩa từ chối**.

Với **allowlist**, sử dụng một filter trả `REJECTED` cho class ngoài danh sách hoặc kết hợp `ObjectInputFilter.rejectUndecidedClass(...)` khi phù hợp. Đặt giới hạn bytes **trước cả khi tạo ObjectInputStream** nếu input có thể rất lớn, tránh cấp phát/buffer không cần thiết.

**Quan trọng:** Filter riêng cho stream có thể thay thế/được kết hợp với JVM-wide filter tùy **filter factory**. Khi ứng dụng có chính sách chung, không vô tình thay bộ lọc toàn cục bằng filter yếu hơn mà không review. Đọc [Oracle Serialization Filters](https://docs.oracle.com/en/java/javase/24/core/java-serialization-filters.html) và [ObjectInputFilter.Config JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.Config.html).

### 10.2. Ví dụ CLI filter minh họa

```bash
java '-Djdk.serialFilter=maxdepth=10;maxrefs=100;maxbytes=65536;maxarray=1024;com.example.model.*;!*' \
     -jar app.jar
```

Trên Bash, **dấu chấm phẩy phải được quote** để shell không tách lệnh. Đây là **pattern minh họa**, phải chọn packages/classes đúng thực tế, kiểm tra framework dependencies và policy filter factory. Đừng đặt `*` cuối cùng nếu mục tiêu deny-by-default mà không có validation khác.

### 10.3. Ví dụ Java độc lập: `SerializationRegressionDemo.java`

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InvalidClassException;
import java.io.InvalidObjectException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serial;
import java.io.Serializable;
import java.util.Arrays;

public final class SerializationRegressionDemo {
    private static final class Order implements Serializable {
        @Serial
        private static final long serialVersionUID = 7L;

        private final String id;
        private final int cents;

        Order(String id, int cents) {
            this.id = id;
            this.cents = cents;
        }

        // Invariant phải được kiểm tra lại sau deserialization.
        @Serial
        private void readObject(ObjectInputStream in)
                throws java.io.IOException, ClassNotFoundException {
            in.defaultReadObject();
            if (id == null || id.isBlank() || cents < 0) {
                throw new InvalidObjectException("Invalid order state");
            }
        }

        String summary() {
            return id + ":" + cents;
        }
    }

    private static byte[] write(Serializable value) throws Exception {
        var data = new ByteArrayOutputStream();
        try (var out = new ObjectOutputStream(data)) {
            out.writeObject(value);
        }
        return data.toByteArray();
    }

    private static Object read(byte[] data, boolean allowOrder)
            throws Exception {
        if (data.length > 65536) {
            throw new IllegalArgumentException("Too many bytes");
        }

        ObjectInputFilter filter = info -> {
            if (info.depth() > 10 || info.references() > 100
                    || info.streamBytes() > 65536
                    || info.arrayLength() > 1024) {
                return ObjectInputFilter.Status.REJECTED;
            }
            Class<?> type = info.serialClass();
            if (type == null) return ObjectInputFilter.Status.UNDECIDED;

            if (allowOrder && (type == Order.class
                    || type == String.class)) {
                return ObjectInputFilter.Status.ALLOWED;
            }
            return ObjectInputFilter.Status.REJECTED;
        };

        try (var in = new ObjectInputStream(
                new ByteArrayInputStream(data))) {
            in.setObjectInputFilter(filter);
            return in.readObject();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] fixture = write(new Order("INV-2026-01", 12345));
        try {
            Object restored = read(fixture, true);
            if (!(restored instanceof Order order)
                    || !"INV-2026-01:12345".equals(
                            order.summary())) {
                throw new AssertionError("Serialized semantics changed");
            }
            System.out.println("Allowed graph: PASS");

            try {
                read(fixture, false);
                throw new AssertionError("Missing class rejection");
            } catch (InvalidClassException expected) {
                System.out.println("Blocked class: PASS");
            }

            byte[] truncated = Arrays.copyOf(
                    fixture, fixture.length / 2);
            try {
                read(truncated, true);
                throw new AssertionError("Truncated input accepted");
            } catch (java.io.IOException expected) {
                System.out.println("Truncated stream: REJECTED");
            }
        } finally {
            Arrays.fill(fixture, (byte) 0);
        }
    }
}
```

Chạy:

```bash
javac --release 24 SerializationRegressionDemo.java
java SerializationRegressionDemo
```

Kỳ vọng dạng hợp đồng:

```text
Allowed graph: PASS
Blocked class: PASS
Truncated stream: REJECTED
```

**Lưu ý chuyên môn:**

- Ví dụ chỉ dùng **một class `Order` nội bộ** và dữ liệu sinh ngay trong process; **không nhận payload không tin cậy từ mạng**.
- `serialVersionUID=7L` là số **minh họa**, không phải giá trị nên dùng chung cho các class khác. Trong dự án thật, giữ đúng UID đã công bố của schema legacy.
- `ObjectInputFilter` được set **trước `readObject()`**; class ngoài allowlist bị reject.
- Test truncated bắt `IOException` vì các lỗi byte stream có thể thuộc những subclass khác nhau; không kiểm tra toàn văn message.
- Filter mẫu không thay thế threat modeling hoặc allowlist đầy đủ của giao thức thật, không áp dụng máy móc cho các graph phức tạp.
- `readObject`/custom callbacks có thể thực thi mã ứng dụng. **Đừng deserialize untrusted input chỉ vì có tên class quen thuộc**; ưu tiên định dạng data-only/versioned schema và kiểm soát input sources khi thiết kế giao thức mới.
- Zeroize `fixture` mang tính hygiene trong demo, **không có ý nghĩa mật mã** và không bảo đảm mọi bản sao của graph đã được xóa.

## 11. Exception regression: phải giữ hợp đồng lỗi, không chỉ đường thành công

Một migration có thể âm thầm đổi hành vi lỗi: timeout được bọc trong `CompletionException`, validation chuyển từ checked sang unchecked exception, tài nguyên không được đóng khi body và cleanup cùng lỗi, hoặc API trả HTTP 500 thay vì 400/422/503.

### 11.1. Ma trận exception semantics

| Nhóm | Input âm | Điều cần assert |
| --- | --- | --- |
| Locale/date | Ngày không hợp lệ `2026-02-30` với strict parser | `DateTimeParseException` hoặc domain validation phù hợp. |
| Number | Ký tự grouping/decimal không đúng theo contract | Parse bị từ chối, không silently truncate/partial parse. |
| TLS trust/hostname | Wrong SAN/untrusted certificate | `SSLHandshakeException` hoặc wrapper có cause PKIX; **không bypass**. |
| Network timeout | Không nhận dữ liệu trong deadline | `SocketTimeoutException`/`HttpTimeoutException` theo API; retry đúng policy. |
| Serialization UID | Serialized graph có UID mismatch | `InvalidClassException`, không phát sinh object thành công. |
| Serialization class filter | Class không được phép | `InvalidClassException`/lỗi deserialization tương ứng, được log an toàn. |
| Stream bytes lỗi | Truncated/malformed bytes | `EOFException`, `StreamCorruptedException` hoặc loại `IOException` phù hợp. |
| I/O cleanup | Body thất bại và resource `close` cũng thất bại | **Primary** exception không mất; cleanup error nằm trong `getSuppressed()`. |
| Async futures | Task lỗi trong `CompletableFuture`/`Future` | `CompletionException`/`ExecutionException` có cause đúng, không swallow. |
| Interruption | Task bị interrupt khi chờ | Trả/carry interrupt đúng, cleanup resource và không vô tình retry. |
| Security Manager | Gọi `System.setSecurityManager` trong JDK 24 | Theo JEP 486: **`UnsupportedOperationException`**, API không còn vận hành như sandbox. |
| JNI/FFM denied | `--illegal-native-access=deny` trên restricted operation chưa có quyền | **`IllegalCallerException`**; đây là kiểm thử chuyên biệt khi app thực sự dùng native. |
| Unsafe memory denied | `--sun-misc-unsafe-memory-access=deny` | **`UnsupportedOperationException`** với memory-access methods bị hạn chế, khác JNI. |

**Không đồng nhất các exception chỉ vì message giống nhau.** Với API nghiệp vụ, xây **error taxonomy** như `VALIDATION_ERROR`, `TLS_TRUST_FAILURE`, `SERIALIZATION_INCOMPATIBLE`, `DEPENDENCY_TIMEOUT`; chuyển thành HTTP/gRPC response rõ ràng, tránh xuất raw stack trace cho khách hàng.

### 11.2. Những assertion không bền vững

**Không nên assert:**

- Toàn bộ `Throwable.getMessage()` của lỗi từ JDK/provider.
- Dòng cụ thể trong `stackTrace[0]` hoặc số stack frames.
- Tên implementation internal package như `sun.security.provider...`.
- Số lần retry do thư viện mới thay đổi nếu contract không quy định.
- Exact wording của TLS alerts/PKIX chain thay vì kết quả tin cậy đúng.
- Thời gian wall clock chính xác tuyệt đối dưới tải CPU/GC.

**Nên assert:** error class ở tầng contract, *root cause* nếu cần, error code/mapping, timeout budget trong khoảng phù hợp, resource cleanup, và trạng thái dữ liệu **không bị commit một nửa**.

## 12. Ví dụ độc lập: `ExceptionContractDemo.java`

Demo này dùng API Java chuẩn; không kích hoạt Security Manager hoặc JNI/Unsafe. Nó kiểm tra strict date parser, cause của async exception và suppressed exception khi cleanup thất bại.

```java
import java.io.IOException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class ExceptionContractDemo {
    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        DateTimeFormatter parser =
                DateTimeFormatter.ofPattern("uuuu-MM-dd")
                        .withResolverStyle(ResolverStyle.STRICT);
        try {
            LocalDate.parse("2026-02-30", parser);
            throw new AssertionError("Invalid calendar date accepted");
        } catch (DateTimeParseException expected) {
            System.out.println("Strict date error: PASS");
        }

        var async = CompletableFuture.<Integer>failedFuture(
                new IllegalArgumentException("validation"));
        try {
            async.join();
            throw new AssertionError("Expected async failure");
        } catch (CompletionException expected) {
            require(expected.getCause()
                    instanceof IllegalArgumentException,
                    "Wrong async root cause");
            System.out.println("Async cause: PASS");
        }

        AutoCloseable resource = () -> {
            throw new IOException("cleanup");
        };
        try (resource) {
            throw new IllegalStateException("primary");
        } catch (IllegalStateException expected) {
            require(expected.getSuppressed().length == 1,
                    "Missing suppressed cleanup exception");
            require(expected.getSuppressed()[0]
                    instanceof IOException, "Wrong suppressed cause");
            System.out.println("Suppressed cleanup: PASS");
        } catch (Exception unexpected) {
            throw new AssertionError(
                    "Wrong exception contract", unexpected);
        }
    }
}
```

Chạy trên **JDK 24–27**, không cần preview:

```bash
javac --release 24 ExceptionContractDemo.java
java ExceptionContractDemo
```

Kỳ vọng:

```text
Strict date error: PASS
Async cause: PASS
Suppressed cleanup: PASS
```

**Vì sao phải test suppressed exception?** `try-with-resources` giữ exception gốc từ body và lưu lỗi `close()` trong `Throwable.getSuppressed()`. Nếu migrate sang manual cleanup mà throw cleanup error thay thế body error, telemetry và logic retry có thể xử lý **sai nguyên nhân chính**.

**Vì sao phải test cause?** `CompletableFuture.join()` dùng `CompletionException` khi hoàn tất với exception, trong khi `Future.get()` dùng `ExecutionException`; các wrappers phải được giải thích đúng trước khi map thành lỗi API. Không bắt mọi `Throwable` rồi return success, không tự retry tác vụ non-idempotent.

## 13. Bộ kiểm thử kết hợp bốn miền trong một luồng nghiệp vụ

Xét một ứng dụng xử lý hóa đơn:

1. Nhận request **HTTPS**.
2. Parse ngày và số tiền có dữ liệu người dùng nhập tại `vi-VN`, nhưng **ghi DB bằng dạng chuẩn machine**.
3. Đọc một số trạng thái cũ từ Java serialized cache/file.
4. Gửi lệnh tới downstream qua TLS.
5. Trả response hoặc error code sau khi xử lý exception.

Một workflow regression cần kiểm tra **tất cả ranh giới**, không tách chúng thành unit tests rời rạc rồi kết luận end-to-end đã an toàn.

```mermaid
flowchart LR
    A["Client input + Locale"] --> B["Validate / parse"]
    B --> C["Canonical domain model"]
    C --> D["Read historical cache fixture"]
    D --> E["TLS call / authenticated peer"]
    E --> F["Business commit"]
    B --> G["Validation exception mapping"]
    D --> H["Serialization exception mapping"]
    E --> I["TLS/network exception mapping"]
    G --> J["Stable API error contract"]
    H --> J
    I --> J
    F --> K["Canonical response + localized presentation"]
```

### 13.1. Các ca kết hợp bắt buộc

| ID | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| **E2E-01** | Valid `vi-VN` input, valid historical fixture, TLS trusted | Thành công, amount/date canonical, không có dữ liệu sai. |
| **E2E-02** | Cùng input nhưng `en-US` default runtime | Kết quả domain model vẫn như E2E-01 vì locale được chỉ định đúng. |
| **E2E-03** | Input ngày không tồn tại | 4xx domain validation; không gọi TLS downstream hoặc ghi DB. |
| **E2E-04** | Input amount chứa dấu grouping bất hợp lệ | Lỗi validation rõ; không tự sửa/parse một phần thành giá trị khác. |
| **E2E-05** | Historical serialized fixture hợp lệ | Đọc được và chuẩn hóa theo schema hiện tại. |
| **E2E-06** | Fixture sai UID/class không cho phép | Fail closed, không tiếp tục sử dụng object lỗi. |
| **E2E-07** | TLS trusted cert/hostname chính xác | Thành công; negotiated protocol/cipher thuộc policy. |
| **E2E-08** | TLS wrong CA hoặc SAN | Thất bại xác thực; không fallback HTTP/trust-all. |
| **E2E-09** | Downstream timeout | Trả 503/504 hoặc domain code theo chính sách; timeout/retry phù hợp và không nhân đôi giao dịch. |
| **E2E-10** | Lỗi cleanup sau lỗi chính | Preserves primary cause; resource release và audit đúng. |
| **E2E-11** | Chạy cùng fixture trên JDK 24, 25, 27 | Canonical outputs giống nhau; localized snapshots có review theo CLDR. |
| **E2E-12** | Rebuild với JDK mới và thư viện mới | Không dùng removed API; tests xanh; security negatives vẫn fail đúng. |

**Không biến “TLS handshake thành công” thành tiêu chuẩn duy nhất của một giao dịch:** còn cần authorization, idempotency, dữ liệu chuẩn và domain exception handling.

## 14. Triển khai trên CI/CD: matrix có thể tái tạo và fail-fast

### 14.1. Các trục cần kiểm tra

| Trục | Mẫu |
| --- | --- |
| Java runtime | Baseline **JDK 21 LTS**, mục tiêu **JDK 24**, bản hỗ trợ dài hạn **JDK 25 LTS**, nhánh hiện hành **JDK 27**. |
| OS | Linux production OS/architecture, Windows/macOS nếu sản phẩm hỗ trợ. |
| Locale | `vi-VN`, `en-US`, `tr-TR` và một locale sản phẩm đang sử dụng. |
| Timezone | `UTC` và `Asia/Ho_Chi_Minh`; thêm vùng DST như `America/New_York`. |
| TLS | 1.3, 1.2 nếu hỗ trợ, trusted/untrusted, SAN pass/fail, client cert khi cần. |
| Serialization | Fixture v1 → reader v2, reader v1 ← writer v2 nếu contract yêu cầu, malformed/blocked inputs. |
| Exception | Validation, TLS, IO, deserialization, async, cleanup, timeout. |
| Dependencies | App JAR cũ, recompiled JAR mới, thư viện/crypto provider và Docker images thực tế. |

**Không cần nổ tổ hợp tất cả mọi trục**: dùng *pairwise coverage* cho môi trường thông thường và full coverage cho các kết hợp rủi ro cao (ví dụ **JDK 27 + production OS + production truststore + mTLS**).

### 14.2. Ví dụ cách chạy tối thiểu

Khi đã tạo các file Java từ bài trong một **thư mục thực hành**:

```bash
# Biên dịch với JDK 24+.
javac --release 24 \
  LocaleRegressionDemo.java \
  LocalTlsRegressionDemo.java \
  SerializationRegressionDemo.java \
  ExceptionContractDemo.java

# Nhóm unit/component, không cần server.
java LocaleRegressionDemo
java SerializationRegressionDemo
java ExceptionContractDemo

# Nhóm TLS chạy sau bước keytool tạo fixtures.
java LocalTlsRegressionDemo server.p12 trust.p12
```

Để so sánh **binary unchanged** từ JDK 21 lên JDK 24/25/27, hãy build lại demo với **`--release 21`** nếu source không dùng API 24-only, rồi chạy **cùng `.class`** trên từng JDK (trong thực tế nên dùng pipeline bảo quản artifact SHA256/digest):

```bash
# Ví dụ trên máy có javac JDK 24+, target Java 21 API.
javac --release 21 LocaleRegressionDemo.java \
  LocalTlsRegressionDemo.java \
  SerializationRegressionDemo.java \
  ExceptionContractDemo.java

# Sau đó chọn JVM từng phiên bản bằng full path do CI cung cấp:
# /path/to/jdk21/bin/java LocaleRegressionDemo
# /path/to/jdk24/bin/java LocaleRegressionDemo
# /path/to/jdk25/bin/java LocaleRegressionDemo
# /path/to/jdk27/bin/java LocaleRegressionDemo
```

Đừng chỉ đổi `JAVA_HOME` nhưng để `java`/`javac` từ PATH vẫn trỏ sang runtime khác. Lưu `java -version` và `javac -version` trong CI logs. Trên Windows, sử dụng đường dẫn executable phù hợp và viết lại câu lệnh shell theo PowerShell/CMD.

### 14.3. Fail-fast và báo cáo

Nên có **bốn loại kết quả riêng**:

- **FAIL_SECURITY**: cert sai được chấp nhận, filter cho class bị cấm qua, TLS downgraded hoặc hostname verification bị tắt.
- **FAIL_COMPATIBILITY**: persisted fixture không đọc được, expected exception mapping sai hoặc machine-format output đổi.
- **REVIEW_I18N**: CLDR localized text/snapshot khác nhưng domain invariant vẫn đúng; cần product/i18n review, không tự động đổi hết golden.
- **ENVIRONMENT_ERROR**: truststore test thiếu, DNS/port CI lỗi, JDK mismatch, keystore hết hạn; không đánh đồng với bug sản phẩm.

Mục tiêu pipeline là **bảo vệ hợp đồng**, không cố làm mọi JDK có output nội bộ giống nhau.

## 15. Chẩn đoán và xử lý khi test đỏ

### 15.1. Bảng phân loại lỗi nhanh

| Dấu hiệu | Nghi ngờ đầu tiên | Bước kiểm tra |
| --- | --- | --- |
| Ngày hiển thị khác trong JDK 24 | **CLDR version / Locale / timezone** | In explicit `Locale`/`ZoneId`, kiểm tra JDK24 CLDR46, đối chiếu product-approved snapshot. |
| Parser không đọc được ngày từ DB | Dùng localized string làm format persistent | Migrate format ISO/explicit pattern; test đọc lại dữ liệu cũ. |
| Tiền lệch dấu thập phân | `NumberFormat` và default locale khác | Dùng `BigDecimal`, parse với locale explicit và kiểm tra consumption toàn chuỗi. |
| TLS `PKIX path building failed` | Truststore thiếu CA/intermediate, cert hết hạn, policy thay | So chain/fingerprint/expiry/`cacerts` và hostname. |
| TLS `no appropriate protocol` | Chỉ support TLS cũ hoặc algorithm constraints | Kiểm tra enabled/disabled protocols; nâng server, không hạ policy. |
| TLS handshake pass nhưng endpoint giả | Hostname verification bị tắt | Bật endpoint identification và negative SAN test. |
| Java serialization `InvalidClassException` | UID/schema mismatch hoặc filter rejection | Đọc cause/message, kiểm tra fixture schema/filter, không disable filter đại trà. |
| Java serialization `ClassNotFoundException` | Class package/module đổi, thiếu dependency | Kiểm tra classpath/module path và migration reader. |
| `StreamCorruptedException` | Sai format hoặc input bị sửa/truncated | Xác thực nguồn/dung lượng, không bỏ qua lỗi và không dùng đối tượng nửa hợp lệ. |
| `CompletionException` thay cho lỗi nghiệp vụ | Async wrapper | Kiểm tra `getCause` và error mapping; tránh double wrap. |
| `UnsupportedOperationException` khi bật Security Manager | JDK24 JEP486 | Bỏ phụ thuộc Security Manager; dùng OS/container policies. |
| `IllegalCallerException` khi JNI/FFM | Native access chưa được cấp khi `deny` | Audit module, `--enable-native-access` có chọn lọc. |
| `UnsupportedOperationException` khi dùng Unsafe với `deny` | JEP498 | Thay memory access bằng `VarHandle`/FFM. |
| Test pass local, fail container | JDK/OS/tzdb/locale/cacerts/CPU khác | Capture environment manifest và reproduce trong target image. |

### 15.2. Không lạm dụng cách làm “test xanh”

- **Không** bật `TrustManager` chấp nhận tất cả hoặc tắt endpoint identification khi gặp lỗi TLS.
- **Không** bật TLS 1.0/1.1 hoặc loại bỏ các thuật toán khỏi disabled list chỉ để tương thích với server yếu.
- **Không** sửa dữ liệu máy bằng `NumberFormat(Locale.getDefault())` hay parse ngày theo pattern phụ thuộc CLDR mà không version.
- **Không** xóa `serialVersionUID` hoặc vô hiệu hóa `ObjectInputFilter` để đọc bằng mọi giá.
- **Không** `catch (Exception ignored)` hoặc chỉ log message rồi trả success.
- **Không** chạy các negative tests với PII, private keys hoặc payload độc hại thật từ internet.
- **Không** dùng `-Djava.locale.providers=COMPAT` trên JDK 24–27 như workaround hiện hành: legacy provider không còn.
- **Không** đặt các JDK flags `--enable-preview`/`--illegal-native-access=allow`/`--sun-misc-unsafe-memory-access=allow` làm “fix chung” cho lỗi locale/TLS/serialization.

## 16. Bài tập thực hành và checklist release

### 16.1. Bài tập

1. Chạy `LocaleRegressionDemo` trên JDK 24 và JDK 27. Chỉ ra **hai loại assertion**: những thứ phải giống về nghĩa và những text snapshot cần review theo CLDR.
2. Đổi default locale từ `vi-VN` sang `en-US` bằng JVM properties; chứng minh input/output chuẩn machine vẫn ổn định.
3. So sánh cách format tiền `vi-VN` và `en-US`, rồi giải thích vì sao không lưu kết quả `NumberFormat` trực tiếp xuống DB.
4. Thử `DateTimeFormatter` ở `America/New_York` cho DST transition; dùng `Instant` để lưu mốc thời gian và giải thích vùng chồng giờ.
5. Tạo `server.p12` và `trust.p12` theo hướng dẫn, chạy `LocalTlsRegressionDemo`. Ghi protocol/cipher mà **không ghi private key**.
6. Tạo truststore thiếu server certificate; chứng minh kết nối **bị từ chối** thay vì “tự tin cậy” certificate.
7. Tạo cert có SAN không khớp `127.0.0.1`; chỉ ra vì sao `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` là yêu cầu bảo mật.
8. Dùng `-Djavax.net.debug=ssl:handshake` để phân tích handshake failure; giải thích vì sao không assert toàn bộ log.
9. Thử `SerializationRegressionDemo` với filter cho phép/từ chối `Order`; xác nhận `InvalidClassException` tương ứng.
10. Tạo một fixture từ bản class `Order` v1, đổi một field và UID trong bản v2; giải thích sự khác nhau giữa **compatible schema** và `InvalidClassException`.
11. Đưa quá depth/refs/bytes vào filter test với input nhỏ, an toàn; vì sao `UNDECIDED` không luôn là “đã từ chối”?
12. Chạy `ExceptionContractDemo`; sửa đoạn cleanup để ném exception khác và quan sát vai trò của `getSuppressed()`.
13. So sánh `CompletableFuture.join()` và `Future.get()` khi task thất bại; ghi class wrapper và root cause.
14. Thiết kế mapping `TLS_TRUST_FAILURE`/`DEPENDENCY_TIMEOUT`/`SERIALIZATION_INCOMPATIBLE` thành API status; tránh leak stack/cert details cho client.
15. Lập ma trận baseline JDK21 → JDK24 → JDK25 LTS → JDK27; thêm OS/container truststore, CLDR, fixtures và cơ chế chấp nhận deliberate behavior change.
16. Trình bày lý do không nên làm một snapshot `Locale.getDefault()` hoặc exact TLS error string thành **golden** áp dụng cho mọi JDK/vendor.

### 16.2. Checklist trước khi release

- [ ] Có baseline **JDK/vendor/build**, OS, container image và dependency graph.
- [ ] Có **một binary unchanged test** và **một rebuild test** với target `--release`.
- [ ] Có test locale `vi-VN`/`en-US`/locale đặc thù, fixed time/zone/charset.
- [ ] Phân biệt **localized display snapshots** với định dạng machine persistence/API.
- [ ] Biết **CLDR46 ở JDK24**, CLDR47 JDK25, CLDR48.2 JDK27; không giữ provider `COMPAT` đã removed.
- [ ] Dữ liệu ngày/tiền/network được xử lý bằng format schema/version và `UTF-8` explicit.
- [ ] Có TLS **positive và negative tests** về cert chain, SAN, hostname, truststore, protocols/ciphers.
- [ ] Không có trust-all TLS hoặc tắt hostname validation trong code production.
- [ ] Có TLS debug/PKIX diagnostics được quản lý truy cập và xóa đúng hạn.
- [ ] Có Java serialized fixtures **do bản cũ tạo** và test đọc bằng bản mới; kiểm tra cả UID/schema evolution.
- [ ] Có `ObjectInputFilter`/factory phù hợp với dữ liệu thực, reject unknown classes và resource limit.
- [ ] Có negative tests cho truncated bytes, mismatch UID, untrusted TLS và invalid locale input.
- [ ] Có kiểm tra **exception class/cause/suppressed/async wrapper/interrupt**, không so exact JDK message.
- [ ] Không biến exception lỗi nghiệp vụ thành success hoặc retry không idempotent.
- [ ] Có CI gates rõ **FAIL_SECURITY**, **FAIL_COMPATIBILITY**, **REVIEW_I18N**, **ENVIRONMENT_ERROR**.
- [ ] Có canary, rollback, log/metrics và test lại trên **JDK 25 LTS/JDK 27** nếu đang nâng tiếp.
- [ ] Không dùng flags/workarounds legacy làm giải pháp chính; mọi khác biệt intentional phải được review.

## 17. Nguồn chính thức và kết luận

### 17.1. Migration và locale

- [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html), [Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html): trước khi biên dịch lại cần chạy app, so dependencies và kiểm tra thay đổi định dạng date/currency.
- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html), [Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): trạng thái hiện hành của CLDR và legacy provider.
- [Oracle JDK 24 `LocaleServiceProvider`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/spi/LocaleServiceProvider.html), [JDK 27 `LocaleServiceProvider`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): mapping JDK/CLDR (24 = 46, 25 = 47, 26 = 48, 27 = 48.2).
- [Oracle JDK 27 Internationalization Overview](https://docs.oracle.com/en/java/javase/27/intl/internationalization-overview.html): provider `CLDR`, `HOST`, `SPI` và thứ tự tìm kiếm.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset từ JDK 18; vẫn phải dùng explicit encoding ở data interfaces.

### 17.2. TLS và an toàn

- [Oracle JDK 24 Security Updates](https://docs.oracle.com/en/java/javase/24/migrate/security-updates.html): session tickets TLS 1.3, disabled cipher suites pattern và security property files.
- [Oracle JDK 24 JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html), [JDK 27 JSSE Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): `SSLContext`, identity verification, truststores và debug flags.
- [Oracle JDK 24 TLS Protocol Overview](https://docs.oracle.com/en/java/javase/24/security/transport-layer-security-tls-protocol-overview.html): khác biệt TLS 1.2/1.3, half-close, cipher suites, session resumption.
- [Oracle JDK 27 Security Properties](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html): `jdk.tls.disabledAlgorithms` và `jdk.certpath.disabledAlgorithms`.

### 17.3. Serialization và exception handling

- [Oracle JDK 24 Java Serialization Filters](https://docs.oracle.com/en/java/javase/24/core/java-serialization-filters.html): giới hạn graph, `jdk.serialFilter`, stream filter, filter factory.
- [Oracle JDK 24 `ObjectInputFilter`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/ObjectInputFilter.html), [JDK 27 `ObjectInputFilter.Config`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.Config.html): `UNDECIDED`, `REJECTED`, composition và initialization.
- [OpenJDK JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290), [JEP 415 — Context-Specific Deserialization Filters](https://openjdk.org/jeps/415): policy trên input stream.
- [Oracle JDK 27 `ObjectInputStream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputStream.html), [`Serializable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Serializable.html): serial form, class evolution và exception behavior.
- [Oracle JDK 27 `Throwable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Throwable.html): `getCause()` và `getSuppressed()`.
- [Oracle JDK 27 `CompletableFuture`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `join()`/`CompletionException`.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486), [JEP 472 — Prepare to Restrict JNI](https://openjdk.org/jeps/472), [JEP 498 — Warn upon Use of sun.misc.Unsafe Memory Access](https://openjdk.org/jeps/498): thay đổi runtime và exception/warning cần kiểm tra đúng phạm vi JDK24+.

### 17.4. Kết luận

**Ghi nhớ:** Regression suite cho migration Java 24 phải chứng minh **bốn loại hợp đồng độc lập**: **locale** vẫn tạo/đọc đúng dữ liệu với `Locale`/`ZoneId`/`UTF-8` tường minh (dù **CLDR localized text có thể đổi**); **TLS** chỉ chấp nhận peer được xác thực theo **protocol/certificate/hostname/algorithm policy hiện hành**; **Java serialization** vẫn đọc dữ liệu lịch sử đúng semantics nhưng **từ chối graph/class không đáng tin** qua bộ lọc và giới hạn tài nguyên; **exception handling** giữ đúng loại lỗi, cause, suppressed exceptions và error mapping. **Không hạ bảo mật hoặc che lỗi để làm test xanh.** Dùng **cùng input/fixtures** trên baseline, **JDK 24**, **JDK 25 LTS** và **JDK 27**, tách bản “same binary” khỏi bản “rebuild”, phân loại khác biệt có review và chỉ triển khai khi security-negative tests cùng domain-invariant tests đều đạt.

