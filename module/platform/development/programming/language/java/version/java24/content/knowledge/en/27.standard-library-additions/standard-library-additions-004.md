# Đánh giá ảnh hưởng Unicode mới tới phân loại ký tự và xử lý chuỗi

## 1. Mục tiêu và bối cảnh Java 24

Ứng dụng Java xử lý Unicode hằng ngày: nhập tên người dùng, tìm kiếm tiếng Việt, phân tách văn bản, nhận diện chữ/số, hiển thị emoji, kiểm tra định danh và sắp xếp chuỗi. Các thao tác như `Character.isLetter`, `Character.isDigit`, biểu thức chính quy `\p{L}`, `java.text.Normalizer` hay `java.text.Bidi` phụ thuộc vào **cơ sở dữ liệu Unicode được tích hợp trong JDK**.

Từ **Java 24**, cập nhật **JDK-8319993 — Support for Unicode 16.0** nâng nhiều thành phần thư viện chuẩn lên **Unicode 16.0**. Đây là thay đổi ở **dữ liệu và quy tắc xử lý ký tự**, không phải một cú pháp mới của ngôn ngữ hay API preview. Mã Java cũ có thể không đổi một dòng nào nhưng kết quả phân loại một số code point, regex hoặc cách phân đoạn văn bản **thay đổi khi chạy trên JDK mới**.

Bài thuộc chương **Bổ sung thư viện chuẩn** trong module `JAVA_VERSION_JAVA24`, tập trung vào các quyết định:

1. Phân biệt **Unicode version** với **phiên bản Java**, hiểu những nhóm API bị tác động.
2. Kiểm chứng khi một code point từ **chưa được gán** thành **chữ cái, chữ số hoặc emoji**.
3. Xử lý chuỗi theo **UTF-16 code unit, Unicode code point và extended grapheme cluster** cho đúng tình huống.
4. Dùng Unicode regex, chuẩn hóa Unicode, xử lý chữ hoa/thường và văn bản hai chiều đúng cách.
5. Thiết kế **kiểm thử hồi quy và migration** khi nâng Java 23 → 24 hoặc Java 25 → 26, tránh nới lỏng chính sách bảo mật chỉ vì JDK nhận diện thêm ký tự.

### Bảng phiên bản Unicode chính xác (đến tháng 11/2026)

| JDK | Dữ liệu Unicode chính của `Character` | Ý nghĩa |
| --- | --- | --- |
| **Java 22–23** | **Unicode 15.1** | Baseline trước bản nâng Unicode của Java 24. |
| **Java 24** | **Unicode 16.0** | **JDK-8319993**: thêm 5.185 ký tự, cập nhật UCD và UAX #9/#15/#29. |
| **Java 25** | **Unicode 16.0** | Không mặc định tăng lên Unicode 17 chỉ vì Java tăng major version. |
| **Java 26** | **Unicode 17.0** | **JDK-8346944**: thêm 4.803 ký tự, cập nhật UCD và UAX #9/#15/#29. |
| **Java 27** | **Unicode 17.0** | Vẫn dựa trên Unicode 17.0 theo tài liệu `Character` của Java 27. |

**Quan trọng:** Unicode 18.0 và lịch phát hành riêng của Unicode Consortium **không có nghĩa mọi JDK cùng năm đã hỗ trợ Unicode 18**. Chọn phiên bản theo **Javadoc và release notes của JDK đích**, không đoán theo ngày hệ điều hành cập nhật font.

> JDK 24 là bản **non-LTS** đã qua chu kỳ cập nhật thông thường. Với dự án mới, chọn một JDK còn được hỗ trợ (ví dụ Java 25 LTS), nhưng phải biết **Java 25 vẫn dùng Unicode 16.0**, còn Java 26/27 đã cập nhật lên 17.0. Các API chuẩn được dùng trong bài **vẫn áp dụng**; chỉ dữ liệu mà chúng tham chiếu có thể đổi.

## 2. Điều gì được cập nhật trong Unicode 16.0?

Oracle JDK 24 release notes xác nhận:

- `java.lang.Character` sử dụng **Unicode Character Database (UCD) 16.0**, tăng thêm **5.185 ký tự**, đưa tổng số ký tự được gán lên **154.998**.
- Có **bảy hệ chữ viết (scripts) mới**: **Garay**, **Gurung Khema**, **Kirat Rai**, **Ol Onal**, **Sunuwar**, **Todhri**, **Tulu-Tigalari**.
- `java.text.Bidi` cập nhật các quy tắc hỗ trợ **Unicode Standard Annex #9** (Unicode Bidirectional Algorithm).
- `java.text.Normalizer` cập nhật dữ liệu hỗ trợ **Unicode Standard Annex #15** (Unicode Normalization).
- `java.util.regex` cập nhật việc nhận diện **extended grapheme clusters** theo **Unicode Standard Annex #29**.

Trong **Java 26**, Unicode 17.0 bổ sung thêm **4.803 ký tự** (tổng **159.801**) và bốn scripts **Sidetic**, **Tolong Siki**, **Beria Erfe**, **Tai Yo**. Khi viết bộ kiểm thử, hãy ghi cả **phiên bản Java** và **phiên bản Unicode nền tảng tương ứng**, tránh đặt kỳ vọng cố định cho mọi Java 24+.

### Unicode version tác động đến đâu?

| Lớp / API | Dữ liệu/quy tắc sử dụng | Tác động tiềm năng khi nâng Unicode |
| --- | --- | --- |
| `Character.isDefined(int)`, `getName(int)`, `getType(int)` | Unicode code point assignment, name, general category | Một code point từ `UNASSIGNED` thành một loại ký tự được gán. |
| `Character.isLetter(int)`, `isDigit(int)`, `isAlphabetic(int)` | Thuộc tính ký tự của Unicode | Bộ lọc đầu vào, tokenization hoặc parse số có thể chấp nhận thêm ký tự. |
| `Character.UnicodeScript.of(int)` | Script property | Nhận diện thêm Garay, Todhri... khi script mới được đưa vào JDK. |
| `Character.isEmoji(int)` và các method emoji | Unicode Emoji properties | Emoji mới có thể được nhận diện là emoji, dù font/UI chưa hiển thị được. |
| `java.util.regex.Pattern` | Unicode categories, scripts, binary properties, grapheme segmentation | `\p{L}`, `\p{Nd}`, `\p{IsGaray}`, `\X` có thể đổi kết quả. |
| `Normalizer.normalize(..., NFC/NFD/NFKC/NFKD)` | UAX #15 | Cách xử lý ký tự/tổ hợp mới tuân theo dữ liệu Unicode mới. |
| `java.text.Bidi` | UAX #9, bidirectional properties | Cách bố trí run/bidi cho một số scripts mới có thể khác. |
| `String.toLowerCase`/`toUpperCase` | Case mappings, có tham chiếu locale | Có thể xử lý chữ hoa/thường của scripts mới; cần nhất quán locale. |

**Không phải tất cả hành vi của `String` đều phụ thuộc Unicode version.** Ví dụ `String.length()` vẫn trả số **UTF-16 code units**, còn `String.equals()` vẫn so sánh chính xác các code units; việc JDK biết thêm một code point **không biến** hai chuỗi có cách mã hóa khác nhau thành bằng nhau.

## 3. Ví dụ xác thực: chữ Garay, chữ số Garay và emoji mới

Hãy dùng ba code point được Unicode 16.0 bổ sung:

| Code point | Tên Unicode chính thức | Thuộc tính trong Unicode 16.0 |
| --- | --- | --- |
| **U+10D50** | **GARAY CAPITAL LETTER A** | Chữ hoa `Lu` của script `GARAY`. |
| **U+10D40** | **GARAY DIGIT ZERO** | Chữ số thập phân `Nd`, giá trị số **0**, script `GARAY`. |
| **U+1FAE9** | **FACE WITH BAGS UNDER EYES** | Emoji 16.0, general category **`So`** (Other Symbol). |

**Trên JDK 23/Unicode 15.1**, những code point trên chưa được gán; **trên JDK 24/Unicode 16**, chúng có tên và thuộc tính chính thức. Điều này là ví dụ dễ kiểm chứng của việc **thay đổi kết quả thư viện chuẩn mà mã Java không thay đổi**.

### Sử dụng `int codePoint` chứ không chỉ `char`

Cả ba nằm **ngoài Basic Multilingual Plane (BMP)**. Trong Java, `char` là **một UTF-16 code unit** 16 bit; một code point bổ sung cần **hai `char` (surrogate pair)**. Vì vậy:

```java
int capitalA = 0x10D50;
String garay = new String(Character.toChars(capitalA));

System.out.println(garay.length()); // 2 UTF-16 code units
System.out.println(garay.codePointCount(0, garay.length())); // 1
System.out.println(Character.isLetter(capitalA)); // true trên JDK 24
```

**Tránh** dùng `Character.isLetter(garay.charAt(0))`, vì đó chỉ là *high surrogate*, không phải ký tự Garay trọn vẹn. Các overload nhận **`int codePoint`** của `Character` có thể xử lý cả BMP lẫn supplementary characters.

### Các nhận định phải đúng trong bài thử JDK 24

- `Character.isDefined(0x10D50)` → `true`; `Character.isLetter(0x10D50)` → `true`.
- `Character.isUpperCase(0x10D50)` → `true`; script là `GARAY`.
- `Character.isDigit(0x10D40)` → `true` và `Character.digit(0x10D40, 10)` → `0`.
- `Character.isEmoji(0x1FAE9)` → `true`; `Character.getType(0x1FAE9)` bằng `Character.OTHER_SYMBOL`.
- `String.valueOf(...)` hoặc `new String(Character.toChars(cp))` biểu diễn code point được **không đồng nghĩa font terminal hỗ trợ glyph đó**.

**Emoji property khác grapheme:** `isEmoji` nhận diện **thuộc tính của một code point**, không nhận diện mọi **chuỗi emoji nhiều code point** như flag hoặc emoji kết hợp bằng zero-width joiner. Để tách cụm người dùng nhìn thấy, cần các quy tắc **extended grapheme cluster**.

## 4. UTF-16, code point và grapheme cluster không giống nhau

Một ứng dụng có thể đếm độ dài một chuỗi theo ba cách:

| Đơn vị | Cách đếm trong Java | Ý nghĩa |
| --- | --- | --- |
| **UTF-16 code units** | `text.length()` | Số phần tử `char`; supplementary code point chiếm **2** đơn vị. |
| **Unicode code points** | `text.codePointCount(0, text.length())` hoặc `text.codePoints()` | Số đơn vị code point theo cách duyệt UTF-16 của Java; dấu kết hợp có thể là code point riêng. |
| **Extended grapheme clusters** | Regex `Pattern.compile("\\X")` và `Matcher.find()` | Một đơn vị tách văn bản theo UAX #29; có thể gồm nhiều code points. |

**Ví dụ quan trọng:**

| Chuỗi | Code units (`length`) | Code points | Grapheme clusters |
| --- | ---: | ---: | ---: |
| `"A"` | 1 | 1 | 1 |
| `"e\u0301"` (e + combining acute) | 2 | 2 | 1 |
| `"🇻🇳"` (hai regional indicators) | 4 | 2 | 1 |
| `"👩‍💻"` (woman + ZWJ + laptop) | 5 | 3 | 1 |
| `"🫩"` (U+1FAE9) | 2 | 1 | 1 |

Số grapheme clusters trong ví dụ theo **cách phân tách của `\X` thuộc Java 24**, không phải một cam kết font/UI sẽ vẽ đúng một glyph. Nếu muốn giới hạn số “ký tự người dùng nhìn thấy”, đếm `String.length()` thường **không phù hợp**, còn đếm code points cũng chưa chắc đủ.

**Trường hợp dữ liệu UTF-16 không hợp lệ:** Theo Javadoc, `String.codePointCount` và `String.codePoints()` **vẫn đếm/xuất mỗi surrogate lẻ như một đơn vị**. Surrogate lẻ không phải Unicode scalar value hợp lệ, nên với dữ liệu nhập không đáng tin cần kiểm tra tính hợp lệ của chuỗi, không suy rằng “đếm được code point” nghĩa là chuỗi Unicode đã hợp lệ.

### Tránh cắt đôi surrogate pair hoặc chuỗi kết hợp

```java
String value = new String(Character.toChars(0x1FAE9));

// Không làm: substring(0, 1) chỉ lấy high surrogate.
String broken = value.substring(0, 1);

// Nếu cần cắt theo code point:
int end = value.offsetByCodePoints(0, 1);
String intactCodePoint = value.substring(0, end);

// Nếu cần cắt theo grapheme cluster, dùng Matcher với \\X
// và lấy mốc start()/end() của cụm.
```

**`offsetByCodePoints` vẫn có thể tách một grapheme nhiều code point**, chẳng hạn cắt giữa `e` và dấu sắc hoặc giữa các thành phần emoji. Với xử lý UI, cursor, truncate, search highlight, hãy dùng một chiến lược **grapheme-aware** phù hợp giao diện và phiên bản Unicode.

## 5. Regex: phân loại Unicode và cái bẫy `\d`, `\w`, `\s`

Trong `java.util.regex.Pattern`, cần phân biệt **các lớp dựa vào thuộc tính Unicode** với **predefined character classes mặc định ASCII**:

| Regex Java | Nghĩa trên Java 24 | Hành vi khi Unicode được cập nhật |
| --- | --- | --- |
| `\\p{L}` | Các ký tự có Unicode general category thuộc nhóm **Letter** | Có thể nhận thêm chữ mới. |
| `\\p{Nd}` | Unicode decimal digits | Có thể nhận thêm chữ số mới. |
| `\\p{IsGaray}` | Ký tự script Garay | Nhận diện Garay từ JDK 24. |
| `\\p{IsEmoji}` | Code point có Emoji property | Có thể nhận thêm emoji Unicode mới. |
| `\\d` (mặc định) | **ASCII `[0-9]`** | Không tự nhận các chữ số Unicode mới. |
| `\\d` với `Pattern.UNICODE_CHARACTER_CLASS` | Unicode decimal digits | Nhận các chữ số Unicode tương ứng. |
| `\\w`, `\\s` (mặc định) | Các nhóm có định nghĩa giới hạn ASCII theo `Pattern` | Không nên xem là mọi chữ/space Unicode. |
| `\\X` | **Một extended grapheme cluster** theo UAX #29 | Kết quả phân đoạn có thể đổi với quy tắc mới. |
| `\\b{g}` | Ranh giới extended grapheme cluster | Hữu ích để tìm vị trí cắt không phá grapheme. |

**Lưu ý Java string escaping:** regex `\p{L}` phải viết thành **`"\\p{L}"`** trong source Java; regex `\X` thành **`"\\X"`**. Viết `"\p{L}"` trong Java source là **lỗi cú pháp escape**.

### Demo kiểm chứng khác biệt giữa `\d` và Unicode digit

```java
String garayZero = new String(Character.toChars(0x10D40));

boolean asciiDigit = Pattern.compile("\\d")
        .matcher(garayZero).matches();

boolean unicodeDigit = Pattern.compile(
        "\\d", Pattern.UNICODE_CHARACTER_CLASS)
        .matcher(garayZero).matches();

boolean unicodeCategory = Pattern.compile("\\p{Nd}")
        .matcher(garayZero).matches();

System.out.println(asciiDigit);       // false
System.out.println(unicodeDigit);     // true trên JDK 24
System.out.println(unicodeCategory);  // true trên JDK 24
```

Đây là đoạn mã **trong một method** với `import java.util.regex.Pattern;`. Nếu một giao thức quy định **chỉ cho phép chữ số ASCII**, cần cố ý dùng `[0-9]`, `\\d` mặc định hoặc một allowlist tường minh. Nếu hệ thống cho phép **số Unicode**, phải quyết định cách chuyển từng code point về giá trị số và **chính sách cho phép trộn nhiều hệ số**; không chỉ bật `UNICODE_CHARACTER_CLASS` rồi kết luận mọi dữ liệu nhập đều an toàn.

**Một khác biệt hữu ích khi nâng JDK:** `"\\p{IsGaray}"` có thể không biên dịch regex trên JDK 23 vì script chưa được nhận diện; Java 24 biết script Garay. Do đó khi dùng script name mới, nên xây/test ứng dụng trên **phiên bản JDK tối thiểu yêu cầu**.

## 6. Ví dụ Java hoàn chỉnh: audit Unicode 16.0

Chương trình dưới đây chỉ dùng **API Java chuẩn**, chạy trực tiếp trên **JDK 24+**, không cần `--enable-preview`, `--add-modules` hay phụ thuộc ngoài.

Tạo file **`UnicodeUpgradeAudit.java`**:

```java
import java.text.Bidi;
import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class UnicodeUpgradeAudit {
    private static String textOf(int codePoint) {
        return new String(Character.toChars(codePoint));
    }

    private static int graphemeCount(String text) {
        Matcher matcher = Pattern.compile("\\X").matcher(text);
        int count = 0;
        while (matcher.find()) {
            count++;
        }
        return count;
    }

    private static void describe(int codePoint) {
        String text = textOf(codePoint);
        System.out.printf(Locale.ROOT,
                "U+%04X name=%s, defined=%s, letter=%s,"
              + " digit=%s, emoji=%s, type=%d, script=%s, len=%d%n",
                codePoint,
                Character.getName(codePoint),
                Character.isDefined(codePoint),
                Character.isLetter(codePoint),
                Character.isDigit(codePoint),
                Character.isEmoji(codePoint),
                Character.getType(codePoint),
                Character.UnicodeScript.of(codePoint),
                text.length());
    }

    private static void showLengths(String label, String text) {
        System.out.printf(Locale.ROOT,
                "%s: UTF16=%d, codePoints=%d, graphemes=%d%n",
                label, text.length(),
                text.codePointCount(0, text.length()),
                graphemeCount(text));
    }

    public static void main(String[] args) {
        System.out.println("JDK: " + Runtime.version());

        int garayLetter = 0x10D50; // GARAY CAPITAL LETTER A
        int garayDigit = 0x10D40;  // GARAY DIGIT ZERO
        int newEmoji = 0x1FAE9;    // FACE WITH BAGS UNDER EYES
        describe(garayLetter);
        describe(garayDigit);
        describe(newEmoji);

        String digit = textOf(garayDigit);
        System.out.println("Garay zero numeric value = "
                + Character.digit(garayDigit, 10));
        System.out.println("Garay script regex = "
                + Pattern.compile("\\p{IsGaray}")
                        .matcher(textOf(garayLetter)).matches());
        System.out.println("ASCII-only \\d = "
                + Pattern.compile("\\d").matcher(digit).matches());
        System.out.println("Unicode \\d = "
                + Pattern.compile("\\d", Pattern.UNICODE_CHARACTER_CLASS)
                        .matcher(digit).matches());
        System.out.println("New emoji property = "
                + Pattern.compile("\\p{IsEmoji}")
                        .matcher(textOf(newEmoji)).matches());

        showLengths("e + combining accent", "e\u0301");
        showLengths("Vietnam flag", "🇻🇳");
        showLengths("woman technologist", "👩‍💻");
        showLengths("new Unicode 16 emoji", textOf(newEmoji));

        String composed = "café";
        String decomposed = "cafe\u0301";
        System.out.println("Raw equals = "
                + composed.equals(decomposed));
        System.out.println("NFC equals = "
                + Normalizer.normalize(composed, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(
                        decomposed, Normalizer.Form.NFC)));

        String mixed = "item=" + textOf(garayLetter) + "-42";
        Bidi bidi = new Bidi(mixed, Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT);
        System.out.println("Bidi mixed = " + bidi.isMixed());
        System.out.println("Bidi runs = " + bidi.getRunCount());
    }
}
```

**Biên dịch và chạy bằng JDK 24:**

```bash
java -version
javac -version
javac --release 24 UnicodeUpgradeAudit.java
java UnicodeUpgradeAudit
```

Trên Windows PowerShell cũng chạy từng lệnh trên, không cần cú pháp nối dòng. Khi dùng **JDK 25**:

```bash
javac --release 25 UnicodeUpgradeAudit.java
java UnicodeUpgradeAudit
```

Khi dùng JDK 26 hoặc 27, hãy biên dịch với `--release 26`/`--release 27` tương ứng **nếu JDK đang cài có compiler bản đó**; không bắt buộc biên dịch lại source để thử một file `.class` đã tạo từ Java 24 trên runtime mới, miễn các API có mặt.

### Một số dòng kết quả dự kiến trên **JDK 24**

```text
Garay zero numeric value = 0
Garay script regex = true
ASCII-only \d = false
Unicode \d = true
New emoji property = true
e + combining accent: UTF16=2, codePoints=2, graphemes=1
Vietnam flag: UTF16=4, codePoints=2, graphemes=1
woman technologist: UTF16=5, codePoints=3, graphemes=1
new Unicode 16 emoji: UTF16=2, codePoints=1, graphemes=1
Raw equals = false
NFC equals = true
```

**Đây là kết quả kỳ vọng từ API và dữ liệu Unicode 16.0**, không phải log chạy thực tế. Các dòng `Bidi mixed`/`Bidi runs`, tên Unicode và runtime version vẫn được in ra, nhưng ví dụ không ấn định chúng thành một chuỗi output duy nhất để tránh phụ thuộc cách biểu diễn của môi trường.

**Vì sao code không gọi `Character.isLetter(char)`?** Đối với code point ngoài BMP, `charAt(0)` chỉ chứa một nửa surrogate pair. Dùng `int codePoint` trong `Character`, còn `String.codePoints()`/`offsetByCodePoints` để duyệt/cắt chuỗi mà không chia đôi code point.

## 7. Chuẩn hóa Unicode: `Normalizer` và các dạng `NFC/NFD/NFKC/NFKD`

Unicode có thể biểu diễn cùng văn bản theo nhiều chuỗi code point tương đương về mặt chuẩn:

```text
"café"  : c a f é      (U+00E9)
"café" : c a f e ◌́  (U+0065 U+0301)

String.equals()      → false
Normalizer NFC       → cùng dạng chuẩn → true
```

`java.text.Normalizer` cung cấp:

| Form | Ý nghĩa | Dùng khi nào? |
| --- | --- | --- |
| **NFC** | Canonical decomposition, rồi **canonical composition** | Dạng lưu/trao đổi Unicode phổ biến; hợp lý cho tìm kiếm và so sánh nhất quán theo quy định hệ thống. |
| **NFD** | Canonical decomposition | Phân tích thành phần dấu/combining marks khi thuật toán yêu cầu. |
| **NFKC** | Compatibility decomposition rồi composition | Chỉ dùng khi chính sách **cho phép gộp** các ký tự compatibility; có thể thay đổi ý nghĩa trình bày. |
| **NFKD** | Compatibility decomposition | Dùng cho một số pipeline xử lý đặc biệt có đặc tả rõ, không dùng mù quáng cho lưu văn bản. |

**Đối với tên người dùng và văn bản tiếng Việt**, hãy thống nhất một **normalization policy** ở điểm nhập và tìm kiếm, kiểm thử chuỗi có dấu ở cả NFC và NFD. Đừng chuẩn hóa một nửa dữ liệu sau khi đã lưu bằng kiểu so sánh byte khiến hai bản ghi tưởng như khác nhau.

```java
import java.text.Normalizer;

String raw = "cafe\u0301";
String nfc = Normalizer.normalize(raw, Normalizer.Form.NFC);

boolean alreadyNfc = Normalizer.isNormalized(
        nfc, Normalizer.Form.NFC); // true

System.out.println("café".equals(nfc)); // true
```

**Không nhầm normalization với các khái niệm khác:** NFC **không** tự xóa dấu, **không** chuyển mọi ký tự giống hình sang cùng chữ, **không** thay thế case folding hay kiểm tra chống giả mạo (*confusables*). NFKC mạnh hơn về compatibility, nên chỉ dùng khi **giao thức hoặc chính sách** quy định. Không lặng lẽ đổi normalization policy của **mật khẩu, chữ ký số, HMAC inputs hoặc khóa định danh đã tồn tại**, vì có thể gây lệch giá trị băm/khóa.

### Tại sao Unicode update có thể ảnh hưởng normalization?

JDK 24 cập nhật dữ liệu UAX #15 để bao quát các ký tự được thêm vào Unicode 16.0. Tuy nhiên, Unicode có chính sách **Normalization Stability**, nên không mặc định suy rằng **mọi chuỗi cũ** sẽ tự đổi NFC khi nâng JDK. Tác động cần khảo sát có thể tập trung vào **ký tự mới**, tổ hợp mới hoặc những thành phần khác của pipeline (case mapping, tokenization, sorting). Kiểm thử bằng **các chuỗi thực tế do hệ thống lưu**, đừng lập luận từ số phiên bản một cách chung chung.

## 8. Phân loại chữ hoa/chữ thường và locale

`Character.toLowerCase(int)` trả về **một code point**, nên không bao quát mọi cách chuyển chữ hoa/thường cần **nhiều code points** hoặc phụ thuộc locale. `String.toLowerCase(Locale)`/`toUpperCase(Locale)` hỗ trợ **context-sensitive và locale-sensitive mappings**, phù hợp hơn khi biến đổi chuỗi ngôn ngữ tự nhiên.

```java
import java.util.Locale;

String input = "I";
System.out.println(input.toLowerCase(Locale.ROOT));    // i
System.out.println(input.toLowerCase(
        Locale.forLanguageTag("tr")));                  // ı
```

**Trên Java**, không nên gọi `toLowerCase()` **không đối số** để tạo khóa lưu trữ hoặc identifier ổn định, vì overload ấy dùng **default locale của process**, có thể khác ở CI, production hoặc thiết bị người dùng. Nếu mục tiêu là một khóa kỹ thuật không phụ thuộc ngôn ngữ, `Locale.ROOT` là một lựa chọn cơ bản, nhưng hệ thống còn cần **normalization, trường hợp Unicode casefold nhiều-ký-tự, quy định cho scripts và hồ sơ bảo mật**.

**Đặc biệt khi nâng Unicode:** script mới có các chữ hoa/thường được `Character` và `String` nhận diện. Do đó một bộ kiểm tra định danh `Character.isLetter` hoặc một phép chuyển chữ hoa/thường có thể chấp nhận/biến đổi những code points trước đó được xem là `UNASSIGNED`.

## 9. Xử lý văn bản hai chiều với `Bidi` và scripts mới

**Garay** là một script mới sử dụng hướng viết **phải sang trái (RTL)**. Khi ứng dụng chèn tên, ID hoặc văn bản RTL vào đoạn chứa tiếng Việt/tiếng Anh (LTR), **thứ tự hiển thị** không luôn trùng thứ tự code points được lưu.

`java.text.Bidi` áp dụng **Unicode Bidirectional Algorithm (UAX #9)** để phân tích *bidi runs*:

```java
import java.text.Bidi;

String rtlPart = new String(Character.toChars(0x10D50));
String line = "Mã: " + rtlPart + " 123";
Bidi bidi = new Bidi(line, Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT);
System.out.println("mixed = " + bidi.isMixed());
System.out.println("runCount = " + bidi.getRunCount());
```

**Không dùng `new StringBuilder(text).reverse()` để “sửa” hiển thị RTL.** Bidi giải quyết **thứ tự trình bày**, trong khi dữ liệu vẫn có thứ tự lưu logic. Trong giao diện thực tế còn cần engine shaping, fonts, layout và các quy tắc văn bản hai chiều của UI framework. Java `Bidi` **không phải giải pháp hoàn chỉnh để vẽ glyph hoặc xử lý tấn công Unicode bidi trong log/terminal**.

**Khi xử lý input/log có nhiều scripts:** nên kiểm tra control characters điều khiển bidi, escaping và giới hạn định dạng phù hợp cho vùng nhập; không cho phép Unicode bidi controls điều khiển giao diện quan trọng mà không có chính sách. Đây là vấn đề **bảo mật hiển thị**, không thể giải quyết bằng cách bỏ mọi ký tự RTL.

## 10. Đổi Unicode version có thể làm thay đổi validation và security

Một ví dụ điển hình:

```java
boolean valid = userInput.codePoints()
        .allMatch(Character::isLetter);
```

Trên JDK 23, Garay U+10D50 là code point chưa được gán và **không** được `Character.isLetter` nhận. Trên JDK 24, code point đó trở thành chữ hoa hợp lệ theo Unicode 16.0. Vì vậy **cùng dữ liệu** có thể từ `false` thành `true` khi hệ thống nâng JDK, dù code không thay đổi.

### Không dùng “chữ Unicode được định nghĩa” làm chính sách bảo mật duy nhất

| Vấn đề | Rủi ro nếu chỉ dùng `Character.isLetter`/`\p{L}` | Thiết kế an toàn hơn |
| --- | --- | --- |
| **Username / account IDs** | Tập ký tự được phép âm thầm tăng theo Unicode update | Xác định **identifier profile** phiên bản hóa; kiểm thử scripts, normalization và confusables. |
| **Tên file / đường dẫn** | Hai chuỗi NFC/NFD có thể biểu diễn tương tự nhưng khác byte | Chọn form nhất quán, dùng filesystem API và kiểm tra path traversal độc lập. |
| **Token / protocol identifier** | Parser vô tình chấp nhận chữ số/chữ từ scripts mới | Nếu giao thức ASCII, dùng allowlist **ASCII rõ ràng**. |
| **Search / indexing** | Từ mới được nhận dạng khác, segmentation đổi | Reindex khi cần; kiểm thử truy vấn mẫu trước/sau nâng JDK. |
| **Authorization / policy string** | So sánh khác giữa service/JDK version gây bất nhất | Dùng canonical representation và versioned validation ở mọi thành phần. |
| **Hiển thị RTL / emoji** | UI/log hiểu sai hướng hoặc cắt đôi grapheme | Test bidi, grapheme clusters, escaping và font fallback. |

**`Character.isJavaIdentifierStart(int)` không phải API xác thực username.** Một code point hợp lệ khi đặt tên **biến Java** chưa chắc phù hợp với tên tài khoản, tên file, URL hoặc mã nghiệp vụ. Các profile như **Unicode UAX #31** (identifiers) và **UTS #39** (security/confusables) có thể hỗ trợ thiết kế, nhưng phải chọn ràng buộc theo trường hợp sử dụng.

### Không tự động “đổi mọi `\d` sang Unicode” hoặc “đổi mọi regex sang `(?U)`”

Các định dạng như **JSON number**, IPv4, nhiều giao thức mạng và mã đơn hàng quy định **ASCII digits**. Nếu bật `UNICODE_CHARACTER_CLASS` không có chủ đích, parser có thể bắt đầu nhận chữ số Garay hoặc scripts khác, dù định dạng không cho phép. Quy tắc thực hành:

- **Giao thức ASCII**: dùng `[0-9]`, `[A-Za-z]` hoặc `Pattern` phù hợp đặc tả.
- **Ngôn ngữ tự nhiên**: cân nhắc `\p{L}`, `\p{Nd}` và phân đoạn grapheme/locale.
- **Định danh bảo mật**: có **chính sách riêng, giới hạn version, normalization, script mixing** và bộ thử confusable, thay vì phụ thuộc `isLetter` chung.
- **Biểu thức chính quy phải parse được trên JDK tối thiểu**: `\p{IsGaray}` của Unicode 16 không phải lựa chọn portable xuống JDK 23.

## 11. Test plan cho ứng dụng nâng Java 23 → 24 hoặc 25 → 26

### 11.1. Lập ma trận dữ liệu và kỳ vọng

| Tập kiểm thử | JDK 23 / Unicode 15.1 | JDK 24–25 / Unicode 16 | JDK 26–27 / Unicode 17 |
| --- | --- | --- | --- |
| `Character.isDefined(0x10D50)` | **false** | **true** | **true** |
| `Character.isLetter(0x10D50)` | **false** | **true** | **true** |
| `Character.isDigit(0x10D40)` | **false** | **true** | **true** |
| `Character.isEmoji(0x1FAE9)` | **false** | **true** | **true** |
| Regex `\p{IsGaray}` | Script chưa có, regex có thể **không hợp lệ** | **Hợp lệ** | **Hợp lệ** |
| Các code point của **Tolong Siki** mới ở Unicode 17 | **Chưa được gán** | **Chưa được gán** | **Được gán** |
| NFC của chuỗi tiếng Việt thường gặp | Cần regression tests theo dữ liệu thực | Không mặc định có đổi; **test** | Không mặc định có đổi; **test** |
| `\X` với emoji ZWJ / combining marks | Test phân đoạn | Test phân đoạn | Test phân đoạn |

**Không biến bảng trên thành một danh sách thay đổi đầy đủ.** Các Unicode changes cần xét theo từng property/code point và trường dữ liệu sản phẩm. Những code points mới trong Java 26, kể cả scripts mới, có thể thay đổi đầu ra validation/indexing thêm một lần nữa.

### 11.2. Tách thử nghiệm thư viện chuẩn và dữ liệu sản phẩm

1. **Audit phiên bản**: chạy `java -version` trong môi trường staging/prod. Xác nhận bảng Unicode qua Javadoc `Character` của chính release.
2. **Golden data**: giữ một tập chuỗi chuẩn NFC/NFD, chữ có dấu tiếng Việt, chữ số từ nhiều scripts, emoji, ZWJ sequences, RTL và các ký tự chưa được gán.
3. **API classification**: log các thuộc tính `isDefined`, `getType`, `UnicodeScript`, `isLetter`, `isDigit`, `isEmoji` trên **code points**.
4. **Regex tests**: kiểm tra rõ `[0-9]`, `\\d`, `\\p{Nd}`, `\\p{L}`, `\\X` và flag `UNICODE_CHARACTER_CLASS`.
5. **Normalization**: đảm bảo quy tắc NFC/NFKC của ứng dụng nhất quán ở **điểm nhập, lưu và so sánh**.
6. **UI / locale tests**: thử hiển thị grapheme/RTL, đếm độ dài, cắt dòng, tìm kiếm/đánh dấu, sorting và case conversion.
7. **Security / data migration**: kiểm tra usernames, identifier allowlists, tên file, token, confusables, casefold/normalization và hợp đồng giữa các microservices.
8. **Regression/rollout**: kiểm tra cùng dữ liệu trên cả runtime cũ/mới, phân loại những thay đổi **dự kiến** và **ngoài dự kiến** trước canary/reindex.

### 11.3. Tránh hai kiểu giả định sai khi kiểm thử

- **Cùng source Java, khác Unicode data** có thể cho kết quả khác. `javac --release 23` **không** ép JVM Java 26 dùng Unicode 15.1. `--release` chỉ điều khiển API/bytecode target khi **biên dịch**, không đóng băng Unicode database khi **chạy**.
- Một bộ font hoặc OS mới có thể hiển thị glyph mới dù **JDK vẫn dùng dữ liệu Unicode cũ**. **Hiển thị được** không chứng minh `Character.isDefined` đã đổi, cũng như ngược lại.

## 12. Lỗi thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `Character.isLetter` bắt đầu chấp nhận input trước đây bị từ chối | Unicode 16/17 đã gán code point mới | Version hóa input policy; không dùng một phép `isLetter` làm tất cả. |
| `Character.isDigit` nhận thêm chữ số lạ | Có Unicode decimal digits mới | Nếu protocol chỉ dùng ASCII, giới hạn `[0-9]`; với Unicode numeric text, thiết kế parse rõ. |
| `String.length()` báo 2 cho một emoji | Emoji nằm ngoài BMP, UTF-16 dùng hai code units | Dùng `codePointCount` hoặc grapheme segmentation tùy mục tiêu. |
| Cắt `substring(0, 1)` tạo ký tự lỗi | Cắt giữa surrogate pair | `offsetByCodePoints` hoặc cắt theo `\\X`. |
| Một ký tự có dấu bị đếm thành hai | Base letter + combining mark là 2 code points | Dùng grapheme clusters cho input length/UI. |
| Regex `\\p{IsGaray}` báo lỗi trên JDK cũ | JDK chưa biết script Garay | Yêu cầu runtime tối thiểu JDK 24 hoặc điều chỉnh allowlist theo version. |
| Regex `\\d` không nhận U+10D40 | `\\d` mặc định chỉ ASCII | Dùng `\\p{Nd}` hoặc `UNICODE_CHARACTER_CLASS` nếu chính sách cho Unicode digits. |
| `Normalizer.NFC` không làm chuỗi “không dấu” | NFC **không phải** loại bỏ dấu / transliteration | Chọn thuật toán tìm kiếm accent-insensitive riêng khi có yêu cầu. |
| Hai chuỗi nhìn giống nhau nhưng `equals` trả `false` | Có thể khác Unicode normalization, variation selector hoặc confusable | Kiểm tra code points và chính sách normalization; không mặc định NFKC chữa mọi thứ. |
| Emoji mới thành hình ô vuông | Font/UI chưa hỗ trợ glyph | Cập nhật font/rendering, không đổ lỗi cho `Character`. |
| Dùng `StringBuilder.reverse` cho văn bản RTL gây đảo lộn | Nhầm logical order với visual order | Dùng `Bidi`/UI text renderer theo UAX #9. |
| Nâng Java 25 → 26 và kết quả tìm kiếm thay đổi | Unicode 16 → 17 ảnh hưởng classification/segmentation | Test golden datasets, cân nhắc reindex và kiểm tra locale. |
| Tưởng `--release 24` đóng băng dữ liệu Unicode 16 khi chạy trên JDK 27 | `--release` chỉ áp dụng compile target | Quản lý runtime và Unicode-dependent behavior bằng test/policy. |

## 13. Bài tập tự kiểm tra

1. **Phiên bản:** Java 24 và 25 dùng Unicode nào? **16.0**. Java 26 và 27? **17.0**, theo tài liệu `Character` của từng bản.
2. **Garay:** Tại sao `Character.isLetter(0x10D50)` từ false ở Java 23 thành true ở Java 24? Vì **Unicode 16 gán code point này thành chữ hoa Garay**.
3. **Digit:** `Character.isDigit(0x10D40)` là true ở Java 24 nhưng `Pattern.compile("\\d")` không match, có mâu thuẫn không? **Không**; `\\d` mặc định là ASCII, còn `Character` xem Unicode decimal digit.
4. **Chuỗi:** Tại sao `"👩‍💻"` gồm ba code points nhưng chỉ một `\\X` match? Vì đây là **một extended grapheme cluster** được nối bởi ZWJ.
5. **Normalization:** `Normalizer.normalize(x, NFC)` có luôn xóa các dấu tiếng Việt không? **Không**; NFC thực hiện canonical composition/decomposition, không phải xóa dấu.
6. **Locale:** Vì sao `"I".toLowerCase()` không phù hợp để chuẩn hóa identifier ở mọi máy? Nó phụ thuộc **default locale**; cần dùng locale/policy tường minh.
7. **Security:** Nếu một username validation cho phép mọi `Character.isLetter`, việc nâng JDK có thể mở rộng tập ký tự được chấp nhận không? **Có**; hãy dùng **policy đã version hóa và profile phù hợp**.
8. **UI:** Một font vẽ được emoji mới có đồng nghĩa runtime đã nâng Unicode database không? **Không**; font rendering và `Character` là hai lớp khác nhau.
9. **Bidi:** Có nên dùng `reverse()` cho chuỗi Garay RTL? **Không**; cần thuật toán bidi và UI renderer đúng.

### Checklist trước khi nâng JDK

- [ ] Xác nhận Unicode version **theo JDK thực chạy**, không theo version Unicode Consortium hay OS.
- [ ] Test code point mới (Garay U+10D50, Garay digit U+10D40, emoji U+1FAE9) bằng overload **`int`**.
- [ ] Phân biệt **UTF-16 length**, **code point count** và **grapheme count**.
- [ ] Chọn regex ASCII/Unicode một cách chủ động: `[0-9]`, `\\p{Nd}`, `\\p{L}`, `\\X`.
- [ ] Đảm bảo normalization/case conversion dùng chính sách và `Locale` rõ ràng.
- [ ] Kiểm tra xử lý bidi, fonts và hiển thị emoji.
- [ ] Rà validation, search index, identifiers và các microservices chạy JDK khác phiên bản.
- [ ] Không cho phép Unicode update âm thầm thay đổi chính sách xác thực/authorization.
- [ ] Chạy bộ golden tests trên JDK trước/sau nâng cấp và phân loại các sai khác.

## Tài liệu chính thức và còn áp dụng

1. [Oracle — Consolidated JDK 24 Release Notes, **Support for Unicode 16.0** (JDK-8319993)](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): 5.185 ký tự mới, bảy scripts và cập nhật UAX #9/#15/#29.
2. [Oracle — Java SE 24 `Character`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Character.html): Unicode 16.0, Unicode code point/UTF-16, thuộc tính chữ/số/emoji, `UnicodeScript`.
3. [Oracle — Java SE 24 `Pattern`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/regex/Pattern.html): `\\p{...}`, `\\d`/`UNICODE_CHARACTER_CLASS`, `\\X` và `\\b{g}`.
4. [Oracle — Java SE 24 `Normalizer`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/text/Normalizer.html): NFC/NFD/NFKC/NFKD và UAX #15.
5. [Oracle — Java SE 24 `Bidi`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/text/Bidi.html): thuật toán hiển thị văn bản hai chiều UAX #9.
6. [Oracle — JDK 26 Release Notes, **Support for Unicode 17.0** (JDK-8346944)](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): 4.803 ký tự mới, bốn scripts mới.
7. [Oracle — Java SE 27 `Character`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html): xác minh Java 27 dựa trên Unicode 17.0.
8. [Unicode Consortium — Unicode 16.0.0](https://www.unicode.org/versions/Unicode16.0.0/): thông tin phiên bản, Garay và các scripts mới.
9. [Unicode Consortium — Garay NamesList](https://unicode.org/charts/nameslist/n_10D40.html): xác minh U+10D40 Garay digit zero và U+10D50 Garay capital letter A.
10. [Unicode Consortium — UAX #29: Unicode Text Segmentation](https://www.unicode.org/reports/tr29/), [UAX #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/), [UAX #9: Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/): quy tắc kỹ thuật tiếp tục áp dụng trên các phiên bản Unicode mới.
11. [Unicode Consortium — UTS #39: Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/) và [UAX #31: Unicode Identifiers and Syntax](https://www.unicode.org/reports/tr31/): tham khảo khi thiết kế validation/identifier policy, không thay thế yêu cầu ứng dụng.
12. [Oracle — Java SE 24 `String`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/String.html): `length`, `codePointCount`, `codePoints` và cách xử lý unpaired surrogates.
