# Unicode 16.0 trong Character, chuẩn hóa văn bản và biểu thức chính quy

> **Phạm vi cập nhật — 29/11/2026.** **JDK 24** nâng dữ liệu Unicode của `java.lang.Character` lên **Unicode 16.0**. **JDK 25 LTS** vẫn dùng **16.0**, nhưng **JDK 26 và JDK 27** đã nâng lên **Unicode 17.0**. Vì vậy không được nói “Unicode 16.0 là phiên bản Unicode mới nhất của Java hiện nay”. Các API `Character`, `String.codePoints()`, `java.text.Normalizer` và `java.util.regex.Pattern` tiếp tục được hỗ trợ trên JDK hiện hành; **chỉ dữ liệu ký tự, thuộc tính và quy tắc Unicode có thể đổi theo bản JDK**. Đây là tính năng **chính thức**, không phải preview, không cần `--enable-preview`. Nội dung tập trung vào các kiến thức còn áp dụng khi viết Java 24–27 và nâng cấp ứng dụng đa ngôn ngữ.

## 1. Unicode 16.0 đã thay đổi gì ở Java 24?

Unicode là tiêu chuẩn mô tả **code point**, tên và thuộc tính ký tự, cách biểu diễn văn bản và những quy tắc như **normalization**, **bidirectional text** và **grapheme segmentation**. Cùng một chuỗi ký tự Unicode, những phiên bản Java khác nhau có thể biết **khác nhau** về một code point được gán mới, thuộc loại chữ cái/số/ký hiệu nào, thuộc hệ chữ nào và được biểu thức chính quy nhận diện ra sao.

Theo [Oracle JDK 24 Release Notes — Support for Unicode 16.0](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) và [Unicode Consortium — Unicode 16.0](https://www.unicode.org/versions/Unicode16.0.0/):

- **Unicode 16.0 bổ sung 5.185 ký tự**, nâng tổng số ký tự được gán tại thời điểm phát hành lên **154.998**.
- Bổ sung **7 hệ chữ mới**: **Garay, Gurung Khema, Kirat Rai, Ol Onal, Sunuwar, Todhri** và **Tulu-Tigalari**.
- Cập nhật **Unicode Character Database** (UCD): ảnh hưởng `Character.isDefined`, `isLetter`, `getType`, `getName`, `UnicodeScript` và nhiều hàm truy vấn thuộc tính.
- Cập nhật dữ liệu cho **`java.text.Normalizer`** (Unicode Standard Annex #15), **`java.text.Bidi`** (#9) và **`java.util.regex`** (đặc biệt extended grapheme clusters theo #29).
- Việc đổi dữ liệu Unicode có thể khiến **cùng một phiên bản application code** cho kết quả khác giữa JVM cũ và mới, ngay cả khi không chỉnh sửa source hay regex.

### Mốc phiên bản nên nhớ

| Java/JDK | Unicode version được `Character` hỗ trợ | Trạng thái/ý nghĩa |
|---|---|---|
| **JDK 21 LTS** | **15.0** | Mốc đối chiếu khi nâng một ứng dụng LTS cũ; thiếu một số ký tự được gán sau đó. |
| **JDK 22–23** | **15.1** | Mốc trung gian, không phải baseline khuyến nghị cho ứng dụng mới. |
| **JDK 24** | **16.0** | Bản Java đầu tiên hỗ trợ Unicode 16.0. |
| **JDK 25 LTS** | **16.0** | Baseline LTS thích hợp để kiểm thử các ví dụ Unicode 16.0. |
| **JDK 26** | **17.0** | Nâng dữ liệu Unicode lần nữa, bổ sung các hệ chữ/ký tự mới. |
| **JDK 27** | **17.0** | Unicode 17.0 vẫn là dữ liệu `Character` của Java 27. |

**Đừng nhầm:** `javac --release 25` giới hạn **API và class-file target** lúc biên dịch, **không khóa phiên bản dữ liệu Unicode tại runtime**. Một class biên dịch với `--release 25`, chạy trên JDK 27, vẫn dùng **Unicode 17.0** của JVM JDK 27 cho `Character`, `Pattern` và `Normalizer`. Muốn kết quả nhất quán giữa các node, cần thử trên **runtime thực tế** và chuẩn hóa quy ước dữ liệu.

### Tác động tới sản phẩm

- **Tìm kiếm/tên người dùng:** nhận dạng thêm chữ cái và script có thể thay đổi kết quả validation, search tokenization, sort/index.
- **Biểu thức chính quy:** `\p{L}`, `\p{IsGaray}`, `\w` trong Unicode mode hoặc `\X` có thể nhận diện tập ký tự/ranh giới khác theo phiên bản.
- **Văn bản tiếng Việt:** cùng chữ có dấu có thể ở dạng **ký tự ghép sẵn** hoặc **chuỗi ký tự cơ sở + combining marks**; cần normalization nhất quán.
- **Giao diện đa ngôn ngữ:** không được đếm/slice văn bản dựa trên giả định “một `char` là một ký tự người dùng nhìn thấy”.
- **Bảo mật đầu vào:** việc xuất hiện thêm ký tự/hệ chữ không có nghĩa tất cả đều được phép trong username, đường dẫn, domain hay mã định danh; cần policy rõ và kiểm thử spoofing.

## 2. Ba đơn vị khác nhau: `char`, Unicode code point, grapheme cluster

Java lưu `String` theo **UTF-16 code units**. Chỉ cần một ký tự nằm ngoài **Basic Multilingual Plane (BMP)**, việc đếm qua `String.length()` đã khác với số Unicode code points. Với chữ có dấu, emoji và sequence phức tạp, **code point count cũng chưa chắc bằng số ký tự người dùng nhìn thấy**.

| Đơn vị | Cách nhìn | API Java còn áp dụng | Ví dụ |
|---|---|---|---|
| **UTF-16 code unit** | Đơn vị 16 bit của `char`. | `String.length()`, `charAt(i)`. | Một ký tự ngoài BMP = **hai** `char` (surrogate pair). |
| **Unicode code point** | Giá trị `U+0000...U+10FFFF` (với **Unicode scalar value** loại trừ surrogate). | `codePointAt`, `codePoints()`, `codePointCount`, `Character.isLetter(int)`. | Garay `U+10D50` = **một** code point nhưng hai `char`. |
| **Extended grapheme cluster** | Đơn vị văn bản thường được người dùng nhìn như một ký tự. | `Pattern.compile("\\X")` trong **Java source**; regex thực là `\X`. | `a` + dấu sắc kết hợp = **hai** code points nhưng **một** grapheme cluster. |

### Hai ví dụ cụ thể

```text
Chuỗi A: ký tự Garay U+10D50
    UTF-16 char units : 2
    Unicode codepoints: 1
    Grapheme clusters : 1

Chuỗi B: "a" + U+0301 COMBINING ACUTE ACCENT
    UTF-16 char units : 2
    Unicode codepoints: 2
    Grapheme clusters : 1
```

**Quy tắc:** dùng `char` cho xử lý UTF-16 ở mức thấp, dùng **`int codePoint`** cho thuộc tính Unicode, và dùng **grapheme segmentation** cho thao tác xóa/chọn/cắt ký tự người dùng nhìn thấy. Grapheme **không đồng nghĩa độ rộng hiển thị**: có grapheme chiếm một hoặc nhiều cột trong terminal, phụ thuộc font và renderer.

### Cẩn trọng với surrogate không hợp lệ

Java `String` có thể chứa **unpaired surrogate** (một `char` U+D800...U+DFFF đứng lẻ). `String.codePoints()` sẽ trả giá trị surrogate lẻ thay vì tự sửa dữ liệu. `Character.isValidCodePoint(cp)` chỉ kiểm tra khoảng **0..0x10FFFF**, **không** loại trừ surrogate code points; kiểm tra một Unicode scalar value hợp lệ phải loại chúng riêng:

```java
static boolean isUnicodeScalar(int cp) {
    return Character.isValidCodePoint(cp)
            && !(cp >= Character.MIN_SURROGATE
                    && cp <= Character.MAX_SURROGATE);
}
```

Điều này hữu ích ở ranh giới dữ liệu nhận qua API hoặc parser, nhất là khi đầu vào chưa được giải mã/validate đúng. **UTF-8 decoding và Unicode normalization là hai bước khác nhau**: normalization không tự sửa byte sequence UTF-8 lỗi.

## 3. Dùng `Character` nhận diện ký tự mới từ Unicode 16.0

Một code point cụ thể được bổ sung trong Unicode 16.0 là **U+10D50 — GARAY CAPITAL LETTER A**, thuộc script `GARAY`. Vì nó lớn hơn `U+FFFF` nên không thể lưu trọn trong một `char`.

### 3.1. Ví dụ Java hoàn chỉnh

Tạo tệp **`UnicodeCharacterDemo.java`**:

```java
import java.util.Locale;

public final class UnicodeCharacterDemo {
    public static void main(String[] args) {
        int codePoint = 0x10D50; // GARAY CAPITAL LETTER A (Unicode 16.0)
        String garay = new String(Character.toChars(codePoint));

        System.out.printf(Locale.ROOT,
                "U+%05X, name=%s%n",
                codePoint, Character.getName(codePoint));
        System.out.println("Script: "
                + Character.UnicodeScript.of(codePoint));
        System.out.println("Assigned: " + Character.isDefined(codePoint));
        System.out.println("Letter: " + Character.isLetter(codePoint));
        System.out.println("Uppercase: " + Character.isUpperCase(codePoint));

        System.out.println("UTF-16 units: " + garay.length());
        System.out.println("Code points: "
                + garay.codePointCount(0, garay.length()));

        // Mỗi phần tử trong stream là int code point, không phải char.
        garay.codePoints().forEach(cp ->
                System.out.printf(Locale.ROOT,
                        "Codepoint=U+%05X%n", cp));

        if (Character.UnicodeScript.of(codePoint)
                != Character.UnicodeScript.GARAY) {
            throw new AssertionError("Garay script not recognized");
        }
    }
}
```

**Bash (Linux/macOS) hoặc PowerShell (Windows):**

```bash
java -version
javac --release 25 UnicodeCharacterDemo.java
java UnicodeCharacterDemo
```

Đầu ra mong đợi trên **JDK 25–27**:

```text
U+10D50, name=GARAY CAPITAL LETTER A
Script: GARAY
Assigned: true
Letter: true
Uppercase: true
UTF-16 units: 2
Code points: 1
Codepoint=U+10D50
```

**Không lấy việc console có hiển thị đúng glyph làm kết quả thử:** font/terminal có thể không hỗ trợ Garay dù `Character` nhận dạng đúng. Trên JDK 21 (Unicode 15.0), Unicode 16.0 chưa được tích hợp nên cùng code point có thể được xem là unassigned/unknown; hơn nữa **hằng `UnicodeScript.GARAY` chưa có ở baseline đó**, vì thế ví dụ được biên dịch với `--release 25`.

### 3.2. Chọn đúng overload `char` và `int`

| Thao tác | Nên dùng | Vì sao |
|---|---|---|
| Kiểm tra một code point bất kỳ | `Character.isLetter(int cp)` | Hỗ trợ ký tự ngoài BMP. |
| Lấy Unicode script | `Character.UnicodeScript.of(int cp)` | Dựa trên dữ liệu UCD của runtime. |
| Lấy Unicode category | `Character.getType(int cp)` | Trả `UPPERCASE_LETTER`, `NON_SPACING_MARK`, `DECIMAL_DIGIT_NUMBER`, v.v. |
| Lấy tên Unicode | `Character.getName(int cp)` | Hữu ích cho diagnostic, không phải cơ chế xác thực danh tính. |
| Tạo chuỗi từ code point | `new String(Character.toChars(cp))` | Đúng cả BMP và supplementary characters. |
| Đếm code points trong `String` | `s.codePointCount(0, s.length())` | Khác `length()` khi có surrogate pair. |
| Duyệt thuộc tính chuỗi | `s.codePoints().allMatch(Character::isLetter)` | Không bị cắt đôi supplementary characters; nhớ rằng combining marks **không phải letters**. |

**Không dùng `Character.isLetter(s.charAt(i))` để validate mọi ngôn ngữ**: bạn có thể đọc từng surrogate riêng lẻ và kết luận sai. Cũng không được xem `Character.isDefined` như quy tắc “được phép dùng trong username”: nó chỉ phản ánh dữ liệu Unicode, không đánh giá sự an toàn/đúng nghiệp vụ của mã định danh.

## 4. Chuẩn hóa văn bản là gì, và vì sao quan trọng với tiếng Việt?

Một ký tự trông giống nhau có thể được Unicode biểu diễn bằng nhiều chuỗi code points **tương đương về chuẩn**. Với tiếng Việt, điều này rất thường gặp ở chữ có dấu:

```text
Chuỗi 1: "má"
  U+006D LATIN SMALL LETTER M
  U+00E1 LATIN SMALL LETTER A WITH ACUTE

Chuỗi 2: "má" (m + a + dấu sắc kết hợp)
  U+006D LATIN SMALL LETTER M
  U+0061 LATIN SMALL LETTER A
  U+0301 COMBINING ACUTE ACCENT

Hiển thị: thường giống nhau
String.equals(): khác nhau khi chưa chuẩn hóa
Normalize về NFC: giống nhau
```

**`String.equals` so sánh nội dung UTF-16**, không tự áp dụng Unicode canonical equivalence. Điều này tạo bug ở đăng nhập, tra cứu, cache key, deduplication, text search hoặc API đối chiếu tên khi một hệ thống nhập dạng NFC, hệ thống khác tạo dạng NFD.

Java cung cấp **`java.text.Normalizer`** cùng bốn dạng quy định bởi [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/). API này đã tồn tại từ lâu và **vẫn là API chuẩn hiện hành** trên JDK 25/27. Java 24 chỉ **cập nhật dữ liệu/quy tắc Unicode** mà nó dùng — không phải mới thêm lớp `Normalizer`.

### 4.1. Bốn dạng normalization

| Dạng | Tên đầy đủ | Mục đích | Lưu ý |
|---|---|---|---|
| **NFC** | Canonical Decomposition rồi Composition | Chuỗi tương đương canonical được đưa về dạng ghép thích hợp. | Thường phù hợp làm **dạng trao đổi/lưu văn bản** khi hệ thống chưa có chính sách riêng. |
| **NFD** | Canonical Decomposition | Tách các ký tự đã ghép thành chuỗi cơ sở + combining marks khi có mapping. | Hữu ích khi phân tích dấu, nhưng phải bảo toàn marks nếu cần giữ nội dung gốc. |
| **NFKC** | Compatibility Decomposition rồi Composition | Ngoài canonical, còn gộp nhiều compatibility characters. | **Có thể làm đổi phân biệt về kiểu chữ/hình thức**; chỉ dùng nếu nghiệp vụ yêu cầu. |
| **NFKD** | Compatibility Decomposition | Phân tách cả canonical lẫn compatibility mappings. | Phù hợp một số quy trình xử lý chuyên biệt, **không phải chế độ mặc định cho mọi dữ liệu**. |

Ví dụ, ký tự **LATIN SMALL LIGATURE FI** `U+FB01` có compatibility decomposition thành hai ký tự `"fi"`: **NFKC/NFKD** có thể chuyển đổi, còn **NFC/NFD** không đồng nhất chúng. Đừng xem chuyển từ NFC sang NFKC là thao tác “không ảnh hưởng dữ liệu”.

### 4.2. API Java nên dùng

```java
import java.text.Normalizer;

String original = "ma\u0301"; // m + a + COMBINING ACUTE ACCENT
String normalized = Normalizer.normalize(
        original, Normalizer.Form.NFC);
boolean alreadyNfc = Normalizer.isNormalized(
        original, Normalizer.Form.NFC);
```

`Normalizer.normalize(CharSequence, Form)` trả về `String`; `isNormalized` kiểm tra dạng đã chọn mà không cần so sánh thủ công với bản normalize. **Cả hai phương thức đều không sửa nguồn dữ liệu tại chỗ**.

### 4.3. Quy tắc thực tiễn cho sản phẩm

1. **Chọn một normalization form theo loại dữ liệu**: ví dụ dùng NFC cho tên hiển thị/nội dung văn bản thông thường khi hệ thống cần so sánh canonical.
2. **Áp dụng tại boundary phù hợp**: nơi nhận input, trước khi so sánh hoặc sinh searchable index; bảo đảm các service dùng cùng quy tắc.
3. **Duy trì bản hiển thị riêng nếu nghiệp vụ cần**: search key/canonical key không nhất thiết là chính bản gốc mà người dùng muốn thấy.
4. **Không thay đổi mật khẩu/khóa ký tự tùy ý khi di trú**: password authentication, cryptographic signatures và protocol-specific strings phải tuân thủ định dạng chuẩn của chính hệ thống; đổi normalization đột ngột có thể làm thay đổi dữ liệu được băm/ký.
5. **Đừng xóa combining marks để “chuẩn hóa”**: NFD và việc xóa `\p{M}` là hai thao tác khác nhau; xóa dấu có thể làm mất ý nghĩa của nhiều ngôn ngữ.

## 5. Ví dụ hoàn chỉnh: NFC, NFD, NFKC và dữ liệu tiếng Việt

Tạo file **`UnicodeNormalizationDemo.java`**:

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;

public final class UnicodeNormalizationDemo {
    public static void main(String[] args) {
        String composed = "má";    // U+006D U+00E1
        String decomposed = "ma\u0301"; // U+006D U+0061 U+0301

        System.out.println("Raw equals: "
                + composed.equals(decomposed));

        String cNfc = Normalizer.normalize(composed, Form.NFC);
        String dNfc = Normalizer.normalize(decomposed, Form.NFC);
        System.out.println("NFC equals: " + cNfc.equals(dNfc));
        System.out.println("NFC codepoints: "
                + dNfc.codePointCount(0, dNfc.length()));

        String cNfd = Normalizer.normalize(composed, Form.NFD);
        System.out.println("NFD codepoints: "
                + cNfd.codePointCount(0, cNfd.length()));
        System.out.println("Input already NFC: "
                + Normalizer.isNormalized(decomposed, Form.NFC));

        // Compatibility mapping không đồng nghĩa canonical mapping.
        String ligature = "\uFB01";  // LATIN SMALL LIGATURE FI
        String nfcLigature = Normalizer.normalize(ligature, Form.NFC);
        String nfkcLigature = Normalizer.normalize(ligature, Form.NFKC);
        System.out.println("NFC ligature equals fi: "
                + nfcLigature.equals("fi"));
        System.out.println("NFKC ligature equals fi: "
                + nfkcLigature.equals("fi"));

        if (composed.equals(decomposed)
                || !cNfc.equals(dNfc)
                || !"fi".equals(nfkcLigature)) {
            throw new AssertionError("Normalization result mismatch");
        }
    }
}
```

Chạy **cùng source** trên JDK 25/27:

```bash
javac --release 25 UnicodeNormalizationDemo.java
java UnicodeNormalizationDemo
```

Đầu ra mong đợi:

```text
Raw equals: false
NFC equals: true
NFC codepoints: 2
NFD codepoints: 3
Input already NFC: false
NFC ligature equals fi: false
NFKC ligature equals fi: true
```

**Vì sao `NFC codepoints = 2` nhưng `NFD codepoints = 3`?** Chữ `"má"` gồm `m` và `á` ở dạng composed; khi phân rã canonical, `á` thành `a + ◌́`. Hai dạng biểu diễn cùng nội dung canonical nhưng có số code points khác nhau.

### 5.1. Những điều Normalizer không giải quyết

`Normalizer` **không**:

- Xác định hai tên người dùng **bằng nhau theo ngôn ngữ** trong mọi trường hợp: `Locale`, case folding, collation và quy tắc nghiệp vụ là vấn đề khác.
- Loại bỏ mọi ký tự dễ gây nhầm lẫn (*confusable*), zero-width characters hay bidi controls.
- Chuyển mọi accent/case thành dạng “không dấu/không phân biệt hoa thường”.
- Bảo đảm text sau normalization có độ dài ký tự hiển thị cố định.
- Sửa lỗi UTF-8, unpaired surrogates hoặc giá trị code point ngoài hợp đồng của ứng dụng.
- Thay thế kiểm tra username/filename/URL/host theo đúng chuẩn riêng của các định danh đó.

Đối với **password authentication**, hãy làm theo chính sách chuẩn hóa/encoding của giao thức và password hashing scheme đã chọn; thay `String` bằng NFC trong bước đăng nhập mà chưa di trú password verifier có thể làm người dùng **mất khả năng đăng nhập**.

## 6. Chuẩn hóa trước khi so sánh, lưu index và tìm kiếm

Giả sử một hệ thống lưu tên tài liệu tiếng Việt từ nhiều thiết bị. Hai bản có cách dùng combining marks khác nhau nên search raw string có thể bỏ sót.

### Gợi ý pipeline để so sánh canonical

```text
Input UTF-8 / database text
        |
        v
Giải mã hợp lệ (UTF-8 decoder / API boundary)
        |
        v
Validate loại dữ liệu (length, codepoints, control chars, policy)
        |
        v
Normalizer.normalize(text, NFC)
        |
        +------> Lưu original/display text nếu sản phẩm cần
        |
        +------> Canonical/search representation
                        |
                        v
             So sánh/index/query cùng quy tắc
```

Ví dụ ứng dụng:

```java
import java.text.Normalizer;
import java.util.Locale;

static String canonicalSearchKey(String input) {
    if (input == null) {
        throw new IllegalArgumentException("Missing text");
    }
    String nfc = Normalizer.normalize(input, Normalizer.Form.NFC);
    return nfc.toLowerCase(Locale.ROOT);
}
```

Đây là **đoạn trích** cho **search key** khi sản phẩm chủ động chọn cách so sánh đơn giản, không phải giải pháp Unicode **full case folding** hay quy tắc identity toàn cầu. `Locale.ROOT` tránh phụ thuộc **default locale của máy chủ**, nhưng vẫn có thể không giống cách so sánh của database hoặc người dùng theo ngôn ngữ cụ thể.

**Thứ tự transform cũng là một phần của hợp đồng dữ liệu**: nếu nhiều service dùng `NFC → lowercase`, hãy thống nhất quy trình (và cân nhắc NFC lại sau các bước transform khi thiết kế yêu cầu), xây test vectors lưu kèm schema/version. Không tự cho rằng `equalsIgnoreCase` hoặc `toLowerCase(Locale.ROOT)` là phép biến đổi case folding cho mọi ngôn ngữ. Khi cần sắp xếp có ý nghĩa theo locale, xem `java.text.Collator` và cấu hình locale/strength cụ thể, không chỉ so sánh Unicode code point.

### Khi nào cần NFKC?

**NFKC** có thể giúp các bài toán tìm kiếm muốn gộp compatibility characters, nhưng **không nên áp dụng âm thầm cho dữ liệu gốc**. Ví dụ, ligature `ﬁ` và `fi` có thể được gộp sau NFKC, làm thay đổi text ban đầu; có trường hợp ký hiệu toán học hoặc kiểu chữ khác nhau cũng bị gộp. Đối với **identifier an toàn** cần một *profile* được thiết kế riêng, tham chiếu Unicode UAX #31/#39 hoặc tiêu chuẩn ứng dụng, không xem NFKC là “chống giả mạo” đủ dùng.

Để cập nhật database đã tồn tại, kiểm tra **unique collisions** khi hai chuỗi khác nhau trước đây có cùng canonical form sau migration. Không nên đặt unique constraint mới lên normalized key nếu chưa xử lý dữ liệu trùng và chiến lược rollback.

## 7. Biểu thức chính quy Unicode trong `java.util.regex.Pattern`

`Pattern` là API regex tiêu chuẩn của Java, **không phải API mới của JDK 24**. Tuy nhiên, nó dùng **thuộc tính Unicode** theo dữ liệu `Character` ở runtime; khi Java 24 hỗ trợ Unicode 16.0, những ký tự và scripts mới cũng có thể được phân loại/match bởi các pattern Unicode.

### 7.1. Các loại lớp ký tự

| Java regex | Ý nghĩa | Lưu ý |
|---|---|---|
| `\p{L}` | Chữ cái (Unicode General Category = Letter). | Không bao gồm mọi **combining mark**; NFD có thể làm `\p{L}+` không match chuỗi vốn đọc thành một từ. |
| `\p{M}` | Combining marks: Mn, Mc, Me. | Không nên cho phép mọi chuỗi marks tùy ý nếu đây là username/security identifier. |
| `\p{Nd}` | Decimal digit characters, không chỉ `0-9`. | Parsing số và business rule phải xem có hỗ trợ tất cả chữ số Unicode không. |
| `\p{IsAlphabetic}` | Thuộc tính nhị phân Alphabetic của Unicode. | Không nhất thiết giống hoàn toàn với `\p{L}` hoặc `Character.isLetter`. |
| `\p{IsGaray}` / `\p{sc=Garay}` | **Unicode script Garay**, được JDK 24+ nhận diện. | Script property có thể khác một Unicode block về tập ký tự. |
| `\p{InGaray}` | Unicode **block** Garay. | Block là **khoảng mã**, không bảo đảm mọi code point trong khoảng đã được gán/thuộc script. |
| `\p{Lu}` / `\p{Ll}` | Uppercase / lowercase letters theo General Category. | Chưa phải Unicode case folding đầy đủ. |
| `\p{IsEmoji}` / `\p{IsExtended_Pictographic}` | Một số thuộc tính Unicode liên quan emoji. | Thuộc tính trên **code points**, không chứng minh cả **emoji sequence** hợp lệ. |
| `\N{GARAY CAPITAL LETTER A}` | Character name escape được tra từ Unicode data. | Tên chỉ có trên JDK hỗ trợ code point đó. |
| `\X` | Một **extended grapheme cluster** theo Unicode Annex #29. | Dùng khi muốn tiến theo đơn vị văn bản người dùng nhìn thấy, không phải một `char`. |
| `\b{g}` | Một **extended grapheme cluster boundary**. | Khác `\b` — word boundary. |

**Phân biệt Script và Block:** `\p{IsGaray}` hỏi **Unicode Script property**; `\p{InGaray}` hỏi mã có nằm trong **Unicode block** hay không. Một block có thể chứa code point chưa gán, còn script có thể bao gồm code points ở nhiều blocks; đừng xem hai biểu thức luôn tương đương.

### 7.2. Mặc định `\w`, `\d`, `\s` có xu hướng ASCII

Trong Java `Pattern`, khi **không** bật Unicode character class mode:

```regex
\w   = [A-Za-z_0-9]
\d   = [0-9]
\s   = [ \t\n\x0B\f\r]
```

Đó là mặc định phù hợp nhiều protocol **chỉ cho ASCII**, nhưng không phải mô tả toàn bộ văn bản tiếng Việt hoặc các script Unicode 16.0. Muốn các predefined character classes dùng Unicode semantics:

```java
Pattern unicodeWord = Pattern.compile(
        "^\\w+$", Pattern.UNICODE_CHARACTER_CLASS);

// Biểu thức inline tương đương với flag UNICODE_CHARACTER_CLASS:
Pattern inlineUnicodeWord = Pattern.compile("(?U)^\\w+$");
```

Trong Java source, **`"\\w"` là một Java String chứa regex `\w`**: phải escape ký tự backslash. Trong Markdown bảng, chúng tôi hiển thị trực tiếp regex; khi nhập vào source Java phải viết **hai backslashes**.

`UNICODE_CHARACTER_CLASS` không đơn giản là “cho phép mọi code point”: `\w` trong Unicode mode có định nghĩa cụ thể gồm các thuộc tính chữ/số, combining marks, connector punctuation và join control. Nó vẫn **không** tự tạo một **identifier policy bảo mật**. Nếu protocol đòi ASCII-only identifier, hãy giữ grammar ASCII tường minh, không bật Unicode mode theo cảm tính.

### 7.3. `CASE_INSENSITIVE` khác `UNICODE_CASE`

Với Java regex:

- `Pattern.CASE_INSENSITIVE` / `(?i)`: bật so khớp không phân biệt hoa–thường; **mặc định chỉ tính case folding ASCII**.
- `Pattern.UNICODE_CASE` / `(?u)`: làm case folding **aware Unicode**, nhưng **cần có CASE_INSENSITIVE** để thực sự bật phép so khớp không phân biệt hoa–thường.
- `Pattern.UNICODE_CHARACTER_CLASS` / `(?U)`: cho các predefined classes và POSIX classes dùng Unicode properties; **đồng thời ngầm bật UNICODE_CASE**. Để không phân biệt hoa–thường, vẫn cần `CASE_INSENSITIVE`/`(?i)`.

Ví dụ:

```java
Pattern insensitive = Pattern.compile(
        "^việt$", Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);

boolean match = insensitive.matcher("VIỆT").matches(); // true
```

**Không** dùng `toLowerCase()` không có `Locale` khi tạo key so sánh: nó dùng **default locale** của server và có thể cho kết quả khác (ví dụ trong hệ chữ Latin liên quan chữ I). Với user-facing search theo một ngôn ngữ cụ thể, còn phải cân nhắc **locale-aware collation**; regex Unicode-case không thay thế toàn bộ quy tắc biến đổi chữ của từng ngôn ngữ.

## 8. Regex và chuẩn hóa: tại sao không mặc định bật `CANON_EQ`?

`Pattern.CANON_EQ` cho phép match những chuỗi **canonically equivalent** nhau dù khác biểu diễn combining marks.

```java
String decomposed = "ma\u0301"; // m + a + combining acute
String patternText = "má";      // m + composed á

boolean raw = Pattern.compile(patternText)
        .matcher(decomposed).matches(); // false

boolean canonical = Pattern.compile(
        patternText, Pattern.CANON_EQ)
        .matcher(decomposed).matches(); // true
```

**Nhưng không nên dùng `CANON_EQ` làm mặc định cho search/validation từ input không đáng tin**: Javadoc `Pattern` cảnh báo nó có thể làm giảm hiệu năng và gây **rủi ro dùng nhiều bộ nhớ**, thậm chí `OutOfMemoryError` với số lượng combining marks đủ lớn. Regex phức tạp còn có nguy cơ catastrophic backtracking độc lập với normalization.

**Mẫu sử dụng bền vững hơn trong đa số dịch vụ:**

```java
import java.text.Normalizer;
import java.util.regex.Pattern;

String expected = Normalizer.normalize("má",
        Normalizer.Form.NFC);
String input = Normalizer.normalize("ma\u0301",
        Normalizer.Form.NFC);

boolean equivalent = Pattern.compile(
        Pattern.quote(expected)).matcher(input).matches(); // true
```

`Pattern.quote` hữu ích khi **giá trị literal đến từ dữ liệu**: nó ngăn các ký tự `.`, `*`, `(`, `[` trong user input bị hiểu thành cú pháp regex. Đây là một bước riêng, không phải normalization hay kiểm tra danh tính. Nếu bạn đã chỉ cần so sánh **hai chuỗi literal**, `expected.equals(input)` sau normalization còn **đơn giản hơn** và thường không cần regex.

### Dữ liệu đã normalize có cần `CANON_EQ` không?

Thông thường **không**: nếu cả hai phía đều normalize về **cùng một dạng** trước khi so sánh, `Pattern.CANON_EQ` thường không thêm giá trị. Tuy nhiên, phải bảo đảm các bước **đầu vào, index và truy vấn** dùng cùng chuẩn/phiên bản, và việc kiểm soát resource consumption vẫn được thực hiện.

## 9. `\X`: xử lý grapheme thay vì cắt text theo `char`

Khi người dùng ấn Backspace, “xóa ký tự cuối” thường phải xóa **cả base letter và combining marks**, hoặc toàn bộ một emoji sequence, thay vì cắt một `char` và để lại glyph bị lỗi.

```java
String combining = "a\u0301";
System.out.println(combining.length()); // 2 UTF-16 units

var matcher = Pattern.compile("\\X").matcher(combining);
long clusters = matcher.results().count(); // 1 extended grapheme cluster
```

`\X` đã được Java `Pattern` hỗ trợ trước JDK 24; dữ liệu **Unicode Annex #29** được cập nhật theo release. JDK 24/25 dùng phiên bản Unicode 16.0; JDK 26/27 dùng 17.0, vì thế các chuỗi emoji hoặc marks mới có thể được phân đoạn khác ở một số trường hợp.

### `\X` có giải quyết mọi khái niệm “ký tự” không?

Không. Một extended grapheme cluster là **đơn vị segmentation mặc định của Unicode**, nhưng việc đặt caret, highlight, line-breaking, display width hoặc tách token theo ngôn ngữ vẫn có thêm những quy tắc riêng. Ví dụ:

- Emoji dùng **ZWJ**, skin-tone modifiers hoặc regional indicators thường gồm **nhiều code points** nhưng biểu diễn thành một grapheme.
- Một grapheme **không bắt buộc chiếm một ô** trong terminal hoặc luôn tương ứng một glyph duy nhất của font.
- `\X` không phải một “word matcher”: cần tokenizer, `BreakIterator` hoặc quy tắc ngôn ngữ riêng nếu mục tiêu là **tách từ**.
- `String.length()` là số UTF-16 units; `s.codePointCount(...)` là số code points; `\X` đếm **grapheme clusters**.

**Không cắt string bằng `substring(0, s.length() - 1)`** nếu yêu cầu của giao diện là xóa một ký tự người dùng nhìn thấy: cách đó có thể tạo **unpaired surrogate** hoặc để lại combining mark. Hãy dùng segmentation và điểm bắt đầu/kết thúc từng `Matcher.find()` để tính ranh giới.

## 10. Ví dụ Java hoàn chỉnh: regex, script Garay, chữ tiếng Việt và grapheme

Tạo **`UnicodeRegexDemo.java`**:

```java
import java.text.Normalizer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class UnicodeRegexDemo {
    private static final Pattern GRAPHEME = Pattern.compile("\\X");

    private static long graphemeCount(String value) {
        return GRAPHEME.matcher(value).results().count();
    }

    public static void main(String[] args) {
        String vietnamese = "Nguyễn_2026";
        String garay = new String(Character.toChars(0x10D50));
        String decomposed = "a\u0301";

        boolean asciiWord = Pattern.compile("^\\w+$")
                .matcher(vietnamese).matches();
        boolean unicodeWord = Pattern.compile(
                "^\\w+$", Pattern.UNICODE_CHARACTER_CLASS)
                .matcher(vietnamese).matches();

        boolean garayScript = Pattern.compile("\\p{IsGaray}")
                .matcher(garay).matches();
        boolean garayByName = Pattern.compile(
                "\\N{GARAY CAPITAL LETTER A}")
                .matcher(garay).matches();

        boolean nfdLettersOnly = Pattern.compile("\\p{L}+")
                .matcher(decomposed).matches();
        String nfc = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);
        boolean nfcLettersOnly = Pattern.compile("\\p{L}+")
                .matcher(nfc).matches();

        boolean unicodeIgnoreCase = Pattern.compile(
                "việt", Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE)
                .matcher("VIỆT").matches();

        String combined = garay + decomposed;
        Matcher matcher = GRAPHEME.matcher(combined);
        int count = 0;
        while (matcher.find()) {
            count++;
            System.out.printf(
                    "Grapheme %d: UTF-16 start=%d end=%d%n",
                    count, matcher.start(), matcher.end());
        }

        System.out.println("ASCII \\w: " + asciiWord);
        System.out.println("Unicode \\w: " + unicodeWord);
        System.out.println("Garay script: " + garayScript);
        System.out.println("Garay name: " + garayByName);
        System.out.println("NFD \\p{L}+: " + nfdLettersOnly);
        System.out.println("NFC \\p{L}+: " + nfcLettersOnly);
        System.out.println("Unicode ignore-case: " + unicodeIgnoreCase);
        System.out.println("Combined code points: "
                + combined.codePointCount(0, combined.length()));
        System.out.println("Combined graphemes: "
                + graphemeCount(combined));
        System.out.println("Combined UTF-16 units: "
                + combined.length());

        if (asciiWord || !unicodeWord || !garayScript || !garayByName
                || nfdLettersOnly || !nfcLettersOnly || !unicodeIgnoreCase
                || graphemeCount(combined) != 2) {
            throw new AssertionError("Unexpected Unicode behavior");
        }
    }
}
```

Biên dịch/chạy:

```bash
javac --release 25 UnicodeRegexDemo.java
java UnicodeRegexDemo
```

Kết quả kỳ vọng (các dòng grapheme phụ thuộc thứ tự vòng lặp, ở ví dụ này có hai match):

```text
Grapheme 1: UTF-16 start=0 end=2
Grapheme 2: UTF-16 start=2 end=4
ASCII \w: false
Unicode \w: true
Garay script: true
Garay name: true
NFD \p{L}+: false
NFC \p{L}+: true
Unicode ignore-case: true
Combined code points: 3
Combined graphemes: 2
Combined UTF-16 units: 4
```

**Tại sao Garay dùng hai UTF-16 units?** Vì `U+10D50` là supplementary code point. **Tại sao `a + combining acute` chỉ là một grapheme?** Vì quy tắc UAX #29 gộp dấu kết hợp vào cùng cluster. **Tại sao `\p{L}+` không match dạng phân rã?** Vì dấu kết hợp U+0301 thuộc category Mark (`Mn`), không phải Letter (`L`).

### Điều không nên suy từ ví dụ

- `\p{IsGaray}` match một **Unicode script**, không phải xác thực một tên thật hay một ký tự có thể hiển thị trên mọi hệ thống.
- `\w` trong Unicode mode match nhiều ký tự ngoài ASCII, **không** có nghĩa nó là regular expression tốt nhất cho mọi username.
- `Pattern` tự có thể dùng ở nhiều thread vì immutable, nhưng **`Matcher` có trạng thái và không thread-safe**. Tạo matcher riêng cho từng input/request.
- `\X` có thể dùng để đếm/split grapheme của ví dụ, nhưng **không dùng luôn làm giới hạn độ dài lưu trữ theo bytes** hoặc làm thuật toán chuẩn hóa.

## 11. Thiết kế một input policy Unicode rõ ràng

Ứng dụng thường cần ít nhất **ba biểu diễn** có mục đích khác nhau:

| Biểu diễn | Mục đích | Quy tắc ví dụ |
|---|---|---|
| **Display text** | Giữ nội dung nhập để hiển thị đúng ngữ cảnh. | Chuẩn hóa NFC theo hợp đồng dữ liệu, có thể giữ thêm input gốc nếu cần audit. |
| **Canonical/search key** | So sánh/tìm kiếm theo chính sách sản phẩm. | NFC → case mapping cố định nếu phù hợp → NFC lại; lưu rõ version và locale rule. |
| **Protocol identifier** | URL path, account ID, domain, file name hoặc ID bảo mật. | Dùng **grammar/profile riêng**; không tự lấy search key làm ID đã kiểm soát. |

### Ví dụ policy đơn giản cho nhãn hiển thị

**`DisplayLabelPolicy.java`** minh họa một policy cho **label nghiệp vụ**. Đây không phải chuẩn cho email address, Unicode username quốc tế, filesystem path hay domain name.

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Pattern;

public final class DisplayLabelPolicy {
    // Bắt đầu bằng chữ cái; tiếp theo có thể có chữ, marks,
    // chữ số Unicode, underscore, space hoặc hyphen.
    private static final Pattern LABEL = Pattern.compile(
            "\\p{L}[\\p{L}\\p{M}\\p{Nd}_ -]*");

    record Result(String display, String canonicalKey) { }

    static Result accept(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing label");
        }
        // Giới hạn sớm chi phí trước khi normalize và chạy regex.
        if (raw.length() > 1024) {
            throw new IllegalArgumentException("Input too long");
        }
        String display = Normalizer.normalize(
                raw, Normalizer.Form.NFC);

        // codePoints() có thể giữ unpaired surrogate như một int.
        boolean invalidScalar = display.codePoints()
                .anyMatch(cp -> cp >= 0xD800 && cp <= 0xDFFF);
        if (invalidScalar) {
            throw new IllegalArgumentException("Invalid UTF-16");
        }

        int codepoints = display.codePointCount(0, display.length());
        int bytes = display.getBytes(StandardCharsets.UTF_8).length;
        if (codepoints < 1 || codepoints > 64 || bytes > 256
                || !LABEL.matcher(display).matches()) {
            throw new IllegalArgumentException(
                    "Label does not meet policy");
        }

        String key = Normalizer.normalize(
                display.toLowerCase(Locale.ROOT),
                Normalizer.Form.NFC);
        return new Result(display, key);
    }

    public static void main(String[] args) {
        Result first = accept("ma\u0301");
        Result second = accept("má");
        System.out.println("Equivalent display: "
                + first.display().equals(second.display()));
        System.out.println("Equivalent key: "
                + first.canonicalKey().equals(second.canonicalKey()));

        try {
            accept("a/../../b");
            throw new AssertionError("Unsafe label was accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("Invalid label rejected: true");
        }
    }
}
```

Chạy trên **JDK 25+**:

```bash
javac --release 25 DisplayLabelPolicy.java
java DisplayLabelPolicy
```

Đầu ra:

```text
Equivalent display: true
Equivalent key: true
Invalid label rejected: true
```

### Các giới hạn của policy mẫu

1. Nó **không kiểm tra confusables/mixed-script spoofing**. Hai code points khác nhau nhưng nhìn gần giống nhau có thể vẫn qua validation và tạo hai ID khác nhau.
2. Nó chỉ cấm các ký tự ngoài một **grammar cụ thể**, không hoàn thành mọi yêu cầu bảo mật cho tên file, SQL, HTML, URL hoặc domain.
3. `Locale.ROOT` xử lý case theo Unicode mappings **không phải full case folding** cho mọi ngôn ngữ hay sự thay thế cho `Collator`.
4. Ràng buộc **code points** và **UTF-8 bytes** không đồng nghĩa giới hạn **graphemes**. Với UI cần “tối đa 30 ký tự người dùng nhìn thấy”, phải quy định thêm và kiểm thử segmentation.
5. `LABEL` là một *positive allowlist policy* minh họa; có thể loại bỏ một số chuỗi hợp lệ của ngôn ngữ khác. Đó là **lựa chọn nghiệp vụ**, không phải lỗi Unicode.
6. **Định dạng ở các endpoint khác** cần policy riêng. Không lấy một regex chung làm validation cho cả username, email, domain, file path và HTML text.

Khi nâng runtime từ Unicode 16.0 lên 17.0, một code point từng **chưa được gán** có thể trở thành **Letter** và lọt qua `\p{L}`. Vì vậy, bài test migration phải chứa cả **case được cho phép** và **case phải từ chối**, không chỉ test Unicode normalization với vài chữ Latin đã phổ biến từ lâu.

## 12. Di trú từ Unicode 16.0 (JDK 24/25) sang 17.0 (JDK 26/27)

Unicode 17.0 bổ sung **4.803 ký tự** và bốn script mới, gồm **Sidetic, Tolong Siki, Beria Erfe, Tai Yo**, theo [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html). Điều này có thể làm tăng số code points được coi là `Letter` hoặc `Assigned`; Java regex sử dụng UCD sẽ phản ánh những thay đổi đó.

**Ví dụ rất cụ thể:** **U+11DB0 — TOLONG SIKI LETTER I** mới xuất hiện trong **Unicode 17.0**.

- Trên **JDK 25/Unicode 16.0**, `Character.isDefined(0x11DB0)` là `false` và `\p{L}` không match code point này.
- Trên **JDK 26/27/Unicode 17.0**, `Character.isDefined(0x11DB0)` là `true` và `\p{L}` match code point này.
- `U+10D50` (GARAY CAPITAL LETTER A) đã có từ **Unicode 16.0**, nên được nhận diện bởi **cả JDK 25 và 27**.

### Test theo runtime mà không dùng hằng được bổ sung sau JDK 25

Tạo **`UnicodeVersionDifference.java`**:

```java
import java.util.regex.Pattern;

public final class UnicodeVersionDifference {
    public static void main(String[] args) {
        int garay16 = 0x10D50;      // Unicode 16.0
        int tolongSiki17 = 0x11DB0; // Unicode 17.0
        String candidate = new String(
                Character.toChars(tolongSiki17));

        System.out.println("Garay assigned: "
                + Character.isDefined(garay16));
        System.out.println("Tolong Siki assigned: "
                + Character.isDefined(tolongSiki17));
        System.out.println("Tolong Siki isLetter: "
                + Character.isLetter(tolongSiki17));
        System.out.println("Tolong Siki regex Letter: "
                + Pattern.compile("\\p{L}")
                        .matcher(candidate).matches());
    }
}
```

Biên dịch một lần bằng JDK 25+:

```bash
javac --release 25 UnicodeVersionDifference.java
```

**Lượt A:** chạy bằng `java` từ JDK 25, sau đó **lượt B** chạy bằng `java` của JDK 27 trên **cùng tệp class**. Với lệnh cụ thể, thay `/path/to/jdk25`, `/path/to/jdk27` bằng đường dẫn JDK thực tế:

```bash
/path/to/jdk25/bin/java UnicodeVersionDifference
/path/to/jdk27/bin/java UnicodeVersionDifference
```

PowerShell trên Windows:

```powershell
& "C:\path\to\jdk25\bin\java.exe" UnicodeVersionDifference
& "C:\path\to\jdk27\bin\java.exe" UnicodeVersionDifference
```

Các đường dẫn là **placeholder hướng dẫn**, không phải đường dẫn thực có sẵn trên máy. Kết quả quan trọng:

| Metric | JDK 25 | JDK 27 |
|---|---|---|
| Garay assigned | `true` | `true` |
| Tolong Siki assigned | `false` | `true` |
| Tolong Siki isLetter | `false` | `true` |
| Tolong Siki regex Letter | `false` | `true` |

**Đây là phép thử về Unicode data của JVM**, không phải thay đổi source logic. Lưu ý một bản cập nhật Unicode sẽ **không làm đảo lộn normalization của tất cả chuỗi cũ**: Unicode có [Normalization Stability Policy](https://www.unicode.org/policies/stability_policy.html) bảo đảm chuỗi đã normalize gồm những ký tự được gán trong phiên bản trước tiếp tục có kết quả chuẩn hóa ổn định ở phiên bản tương lai. Thay đổi rõ nhất là **những ký tự mới được gán**, một số property/segmentation cập nhật và code ứng dụng phụ thuộc vào các property đó.

### Khác biệt nào có thể làm hỏng dữ liệu?

1. **Validation trở nên rộng hơn:** `\p{L}` chấp nhận các ký tự mới; điều này đúng nếu sản phẩm hỗ trợ mọi chữ cái Unicode, nhưng có thể ngoài policy cũ nếu định danh cần tập ký tự giới hạn.
2. **Search/tokenization đổi:** `\w` trong Unicode mode, `\p{Is...}`, grapheme boundary hoặc tokenizer có thể phân loại dữ liệu mới khác.
3. **Tên/case mapping/sort order khác:** các hệ chữ vừa được hỗ trợ có thể thay đổi kết quả của các hàm `Character` và sort/collation có dữ liệu locale; cần kiểm thử trên dataset thực tế.
4. **Dữ liệu cũ không nhất thiết đổi:** không nên tự động normalize lại toàn bộ database **chỉ vì** Unicode 16 lên 17, trừ khi có mục tiêu, test, kiểm tra collision và migration plan rõ.
5. **Nhiều process dùng JDK khác nhau:** Java service, search index worker và database ICU collation có thể dùng Unicode version khác; phải định nghĩa rõ ai sở hữu canonicalization/index format.

## 13. An toàn khi validate chuỗi Unicode không đáng tin

### 13.1. Canonical equivalence không giải quyết confusables

NFC có thể gộp **`"á"`** và **`"a + ◌́"`**, nhưng **không tự gộp** chữ **Latin a U+0061** với chữ **Cyrillic а U+0430**: chúng là hai code points khác nhau nhưng có thể trông gần giống. Điều này tạo nguy cơ *homograph/mixed-script spoofing* ở username, package name, domain hoặc nhãn hiển thị.

`Character.UnicodeScript.of(cp)` có thể giúp **phân tích script**, nhưng không thể cứ phát hiện **hai scripts** là chặn tất cả: nhiều văn bản hợp lệ trộn Latin, CJK, số, dấu kết hợp và ký hiệu thuộc script `COMMON`/`INHERITED`. Một bộ lọc đáng tin cần tham chiếu [Unicode UTS #39 — Security Mechanisms](https://www.unicode.org/reports/tr39/) và profile phù hợp sản phẩm; Java SE `Normalizer` **không phải** thư viện confusable-skeleton đầy đủ.

### 13.2. Các rủi ro cần kiểm tra

| Rủi ro | Cơ chế | Chiến lược hiện hành |
|---|---|---|
| **Canonical duplicates** | Chuỗi có dấu ở dạng NFC/NFD khác bytes nhưng trông giống. | Normalize theo hợp đồng trước khi tạo canonical key, test unique collision. |
| **Confusable identifiers** | Latin/Cyrillic/Greek lookalikes, zero-width characters, các dấu dễ gây nhầm. | Dùng policy identifier/mixed-script được đánh giá, audit các trường nhạy cảm. |
| **Bidi controls** | Ký tự điều khiển hướng văn bản có thể đổi thứ tự hiển thị. | Xác định có cho phép trong từng trường hay không; escape/hiển thị kiểm soát, không chỉ regex `\p{L}`. |
| **Unpaired surrogate** | `String` chứa UTF-16 không hợp lệ; codepoint API có thể nhận surrogate riêng. | Validate Unicode scalar, xử lý decoding với chiến lược malformed-input rõ. |
| **Overlong combining sequences** | Dài/đắt khi normalize hoặc regex, có thể ảnh hưởng CPU/RAM. | Giới hạn kích thước **trước normalization**, cap bytes/codepoints/graphemes khi phù hợp, theo dõi thời gian xử lý. |
| **Regex ReDoS** | Backtracking trên pattern xấu với input dài. | Tránh nested ambiguous quantifiers, precompile/benchmark, giới hạn input/time budget theo kiến trúc. |
| **`Pattern.CANON_EQ` resource use** | Canonical equivalence mở rộng nhiều khả năng với marks. | Ưu tiên normalize input/pattern về cùng dạng; không bật CANON_EQ trên untrusted patterns. |
| **Mất dấu do xóa `\p{M}`** | Chuỗi NFD có dấu bị loại bỏ, có thể đổi nghĩa/tên. | Không strip marks mặc định; nếu accent-insensitive search là tính năng, giữ display value và policy riêng. |
| **Encoding mismatch** | Bytes UTF-8 bị đọc bằng encoding khác, ký tự thay thế không thể “normalize” lại. | Thống nhất `UTF-8` từ bytes đến text và định nghĩa error handling cho malformed input. |

### 13.3. Giới hạn sớm trước khi normalize và regex

Đối với dữ liệu đến từ network hoặc upload, phải có **max bytes ở tầng transport/parser** và giới hạn hợp lý trước khi chạy regex phức tạp. `Normalizer.normalize` và matcher cần thời gian/bộ nhớ phụ thuộc input; chỉ kiểm tra max length **sau** khi normalize chưa đủ chống việc gửi một chuỗi đầu vào cực lớn.

Ví dụ cập nhật cho `DisplayLabelPolicy.accept`:

```java
if (raw.length() > 1024) { // chặn sớm theo UTF-16 units
    throw new IllegalArgumentException("Input too long");
}
// Sau kiểm tra thô: normalize NFC, validate scalar, codepoints, bytes,
// regex và business policy như trong DisplayLabelPolicy.
```

Đây là **giới hạn minh họa** cho nhãn ngắn, không phải giới hạn chuẩn Unicode. Với nội dung văn bản dài, giải pháp có thể dùng **streaming parser và giới hạn theo loại tài nguyên**, không áp cứng 1024 UTF-16 units cho mọi file. Đặc biệt, **regex pattern do người dùng cung cấp** cần được xử lý như dữ liệu có rủi ro riêng, không ghép trực tiếp vào biểu thức của hệ thống.

## 14. Chẩn đoán những lỗi Unicode thường gặp

| Triệu chứng | Nguyên nhân điển hình | Cách xử lý |
|---|---|---|
| Hai chuỗi tiếng Việt trông giống nhau nhưng `equals` là `false` | Một chuỗi NFC, một chuỗi NFD; khác chuỗi code points. | Kiểm tra code points và dùng `Normalizer.normalize(..., NFC)` ở đúng boundary. |
| `String.length()` lớn hơn số “ký tự” trên UI | UTF-16 surrogate pairs hoặc combining sequences. | Chọn `codePointCount` hoặc `\X` đúng mục đích; không coi `length` là grapheme count. |
| `charAt(i)` chỉ thấy một nửa ký tự ngoài BMP | `char` là một UTF-16 code unit. | Dùng `codePointAt`, `codePoints` hoặc `Character.toChars`. |
| Regex `\w+` không match tên `Nguyễn` | `\w` mặc định thiên về ASCII trong Java `Pattern`. | Dùng `UNICODE_CHARACTER_CLASS` / `(?U)` hoặc grammar Unicode rõ ràng. |
| Regex `\p{L}+` không match dạng NFD | Combining acute accent có category `Mn`, không phải `L`. | Normalize NFC trước, hoặc thiết kế grammar chấp nhận marks theo vị trí hợp lệ. |
| `\p{IsGaray}` bị từ chối / không match trên JVM cũ | Unicode 16 chưa được hỗ trợ; script/character còn mới. | Kiểm tra version/runtime, dùng JDK 24+ với Unicode 16, JDK 25 LTS hoặc mới hơn. |
| Regex validator đổi kết quả khi chuyển JDK 25 → 27 | Unicode 16 → 17 cập nhật dữ liệu UCD. | So sánh fixed test corpus và kiểm tra những code points mới được gán. |
| Regex `CANON_EQ` tăng CPU/RAM mạnh | Canonical-equivalence matching rất tốn tài nguyên với input/marks bất thường. | Ưu tiên normalize input và pattern từ trước; giới hạn input/regex complexity. |
| `equalsIgnoreCase` hoặc `toLowerCase` không nhất quán với DB collation | Case mappings, locale và database collation không đồng nhất. | Định nghĩa canonical-key pipeline, locale, collation, test liên thông. |
| Chuỗi sau NFC vẫn giống một identifier khác | Confusable characters từ các scripts khác nhau. | Dùng identifier security profile/mixed-script policy, không chỉ normalize. |
| Dấu/emoji bị lỗi sau khi cắt chuỗi | Cắt surrogate pair hoặc combining/ZWJ sequence ở sai boundary. | Dùng code point/grapheme boundaries theo yêu cầu UI. |
| Console không hiển thị được Garay/Tolong Siki | Font hoặc terminal không có glyph dù JVM đã nhận code point. | Kiểm tra `Character.getName`, code point/category, rồi xem font rendering riêng. |
| Dữ liệu đến từ byte[] bị ký tự thay thế `�` | UTF-8 malformed input hoặc sai charset lúc decode. | Kiểm tra encoding/decoder và lỗi dữ liệu đầu vào, không kỳ vọng NFC sửa encoding. |
| Search index trùng sau khi bật NFKC | Compatibility mappings đã gộp một số chuỗi trước đây khác nhau. | Kiểm tra collision, giữ display string và migrate dữ liệu có kế hoạch. |

### Cách xem code points thay vì nhìn glyph

Khi debugging hai chuỗi trông giống nhau, có thể in code points của **dữ liệu test công khai**:

```java
String text = "ma\u0301";
text.codePoints().forEach(cp ->
        System.out.printf("U+%04X %s%n", cp, Character.getName(cp)));
```

Output:

```text
U+006D LATIN SMALL LETTER M
U+0061 LATIN SMALL LETTER A
U+0301 COMBINING ACUTE ACCENT
```

**Không log toàn bộ tên, nội dung chat, identifier nhạy cảm hoặc token từ production** chỉ để điều tra Unicode. Nếu cần telemetry, chỉ thu metric tổng hợp và mẫu đã được phê duyệt theo chính sách bảo mật.

## 15. Quy trình kiểm thử và nâng JDK

### 15.1. Bộ test Unicode tối thiểu

| Test | Đầu vào | Điều kiện/tiêu chí |
|---|---|---|
| **Unicode 16.0 newly assigned** | `U+10D50` Garay | `isDefined`, `getName`, `UnicodeScript` và `\p{IsGaray}` đúng trên JDK 24+. |
| **Unicode 17.0 difference** | `U+11DB0` Tolong Siki | JDK 25 chưa được gán; JDK 26/27 được nhận diện là Letter. |
| **Supplementary code point** | Garay `U+10D50` | `String.length() == 2`, `codePointCount == 1`. |
| **NFC vs NFD** | `"má"` và `"ma + U+0301"` | Raw khác nhau; `Normalizer.normalize(NFC)` cho giá trị bằng nhau. |
| **NFKC compatibility** | `U+FB01` ligature | `NFKC` thành `"fi"`, `NFC` không. |
| **Regex ASCII vs Unicode** | `"Nguyễn_2026"` | `\w+` mặc định không match; `UNICODE_CHARACTER_CLASS` match. |
| **Regex script/name** | Garay `U+10D50` | `\p{IsGaray}` và `\N{...}` match trên JDK 25+. |
| **Regex + marks** | `"a + U+0301"` | `\p{L}+` không match NFD; sau NFC match. |
| **Extended grapheme** | `"a + U+0301"` | `codePointCount == 2` nhưng `\X` match **1 cluster**. |
| **Input malformed UTF-16** | Unpaired surrogate | Bị policy của ứng dụng từ chối ở boundary, không silent accept. |
| **Input quá dài** | Hàng nghìn combining marks | Bị giới hạn kích thước trước normalize và regex, không gây resource exhaustion. |
| **Security confusable** | Latin `a` vs Cyrillic `а` | Không được coi là một chỉ vì NFC; quy tắc định danh riêng hoạt động. |
| **Index uniqueness** | Hai input khác bytes nhưng cùng canonical key | Có quy tắc xử lý collision rõ; không lặng lẽ ghi đè bản ghi. |

### 15.2. A/B JDK 25 LTS và JDK 27

Quy trình kiểm tra khi nâng runtime:

1. **Ghi chính xác JDK vendor/build và Unicode version tương ứng** từ tài liệu `Character` của release; không suy Unicode version chỉ từ `--release` của compiler.
2. **Biên dịch một artifact tương thích JDK 25** và chạy **chính artifact đó** trên cả JDK 25 và 27.
3. **Lưu bộ test corpus** có tiếng Việt NFC/NFD, emoji sequence, các scripts Unicode 16.0, các code points mới Unicode 17.0, case mappings và input phải từ chối.
4. **Ghi kết quả phân loại**: `Character.getType`, `isDefined`, `UnicodeScript.of`, `Pattern.matcher.matches`, grapheme count, canonical key và index collision.
5. **Tách thay đổi kỳ vọng khỏi regression**: việc `U+11DB0` được JDK 27 nhận là Letter là **thay đổi đúng theo Unicode 17**, không phải lỗi JVM.
6. **Kiểm tra tầng lưu trữ/DB**: unique indexes, collation, search engine và normalizer khác có thể dùng bản Unicode khác với JVM.
7. **Thử hiệu năng với input khó**: regex nhiều lựa chọn/backtracking, combining marks dài, text có emoji/ZWJ và dữ liệu lớn; không so hiệu năng chỉ từ một chuỗi ngắn.
8. **Rollout có rollback**: giữ policy canonicalization có version, tránh thay đổi cùng lúc runtime + search analyzer + database collation nếu không có kế hoạch migrate.

**Phân biệt ngữ nghĩa và an toàn:** không nên đóng băng Unicode 16 vĩnh viễn chỉ để giữ cho regex pass. Cập nhật dữ liệu Unicode giúp ứng dụng hỗ trợ ngôn ngữ mới; nhưng **validation và định danh nhạy cảm phải dùng policy rõ** thay vì phụ thuộc ngầm vào việc một code point tình cờ chưa được gán ở JVM cũ.

### 15.3. Câu hỏi ôn tập

1. JDK 24 và JDK 25 dùng Unicode nào? JDK 26 và 27 dùng Unicode nào? Khi dùng `javac --release 25` chạy trên JDK 27, dữ liệu `Character` thuộc phiên bản Unicode nào?
2. Vì sao ký tự Garay `U+10D50` có `String.length() == 2` nhưng `codePointCount == 1`?
3. Phân biệt UTF-16 code unit, Unicode code point và extended grapheme cluster. Với `"a + U+0301"`, mỗi số đếm bằng bao nhiêu?
4. NFC khác NFD thế nào? NFKC có thể làm thay đổi điều gì mà NFC không thay đổi?
5. Vì sao `Normalizer.normalize` không thay cho kiểm tra mixed-script confusables?
6. Regex `\w` mặc định nhận tập ký tự nào? Cách bật Unicode character class mode bằng flag/inline syntax?
7. `CASE_INSENSITIVE` có tự làm Unicode-aware case folding không? `UNICODE_CASE` có tự bật ignore case không?
8. `\p{L}` có match combining mark U+0301 không? Vì sao `\p{L}+` không match chuỗi ở dạng NFD nhưng match sau NFC?
9. `\p{IsGaray}`, `\p{InGaray}` và `\p{sc=Garay}` khác nhau ở đâu?
10. `Pattern.CANON_EQ` có rủi ro gì với input không tin cậy? Cách so sánh canonical equivalence thường hiệu quả và dễ kiểm soát hơn là gì?
11. Một ứng dụng dùng `\p{L}+` làm allowlist username. Sau nâng JDK 25 → 27, U+11DB0 trở thành Letter. Cần kiểm tra chính sách bảo mật nào?
12. Khi xóa một ký tự trong UI, vì sao không nên dùng `substring(0, s.length()-1)` và nên tham khảo `\X`?
13. Vì sao việc normalize password trước hash **không thể** tự ý thay đổi trong một hệ thống đang chạy?
14. Vì sao Unicode normalization không sửa lỗi UTF-8 decoder và không bảo đảm console có font cho script mới?
15. Nếu hai chuỗi trở thành cùng canonical key sau NFKC, cần làm gì với unique index và dữ liệu cũ trước khi triển khai?

## 16. Tài liệu chính thức và quy tắc ghi nhớ

### Tài liệu Oracle Java SE

- [Oracle — JDK 24 Release Notes: Support for Unicode 16.0](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **5.185 ký tự mới**, bảy scripts và nâng dữ liệu `Character`, `Normalizer`, `Bidi`, regex grapheme segmentation.
- [Oracle — `java.lang.Character`, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Character.html): xác nhận **Unicode 16.0** là UCD của Java 24.
- [Oracle — `java.lang.Character`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): cách dùng `char`, Unicode code points, `isDefined`, `getType`, `UnicodeScript`; **JDK 25 vẫn Unicode 16.0**.
- [Oracle — `java.lang.Character`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html): bảng đối chiếu **JDK 24/25 = Unicode 16.0** và **JDK 26/27 = Unicode 17.0**.
- [Oracle — JDK 26 Release Notes: Support for Unicode 17.0](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): mốc **Unicode 17.0** tiếp theo trong Java SE, cập nhật Character/Normalizer/Bidi/Pattern.
- [Oracle — `String`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `codePoints`, `codePointAt`, `codePointCount`, `length` và biểu diễn UTF-16.
- [Oracle — `java.text.Normalizer`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html): bốn dạng `NFC`/`NFD`/`NFKC`/`NFKD` và hành vi `normalize`/`isNormalized`.
- [Oracle — `java.util.regex.Pattern`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html): Unicode classes, `\p`, `\X`, `\b{g}`, `(?U)`, `UNICODE_CASE` và rủi ro `CANON_EQ`.
- [Oracle — `java.util.regex.Pattern`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Pattern.html): kiểm tra cú pháp Unicode regex vẫn được hỗ trợ ở JDK hiện hành.
- [Oracle — `java.text.Collator`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Collator.html): so sánh/sắp xếp **theo locale**, khác canonical normalization và Unicode case mapping.
- [Oracle — `java.text.Bidi`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Bidi.html): Unicode bidirectional text processing; liên quan UAX #9 nhưng không phải input authorization hoặc confusable detection.

### Tiêu chuẩn Unicode

- [Unicode Consortium — Unicode 16.0.0 Release](https://www.unicode.org/versions/Unicode16.0.0/): danh sách scripts/blocks/ký tự được bổ sung và các thay đổi UCD.
- [Unicode Consortium — Unicode 17.0.0 Release](https://www.unicode.org/versions/Unicode17.0.0/): các ký tự/hệ chữ mới ở JDK 26–27, gồm **Tolong Siki**.
- [Unicode — Garay Unicode names list](https://www.unicode.org/charts/nameslist/n_10D40.html): xác nhận **U+10D50 GARAY CAPITAL LETTER A**.
- [Unicode — Tolong Siki Unicode names list](https://www.unicode.org/charts/nameslist/n_11DB0.html): xác nhận **U+11DB0 TOLONG SIKI LETTER I**.
- [Unicode UAX #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): canonical/compatibility normalization, stability, quy tắc NFC/NFD/NFKC/NFKD.
- [Unicode UAX #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): extended grapheme cluster boundaries phục vụ `\X`/`\b{g}`.
- [Unicode UTS #18 — Unicode Regular Expressions](https://www.unicode.org/reports/tr18/): Unicode classes/properties, grapheme matching và mức độ tuân thủ regex.
- [Unicode UAX #31 — Unicode Identifiers and Syntax](https://www.unicode.org/reports/tr31/): thiết kế tập ký tự identifier theo profile.
- [Unicode UTS #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): confusables, mixed-script và những cân nhắc bảo mật cho mã định danh.
- [Unicode — Character Encoding Stability Policy](https://www.unicode.org/policies/stability_policy.html): **normalization stability**, phân biệt thay đổi UCD khi bổ sung code point với việc giữ chuẩn hóa chuỗi cũ ổn định.

### Những điều cần nhớ nhất

1. **Java 24 đã nâng Unicode lên 16.0**, nhưng **Java 26/27 hiện dùng Unicode 17.0**; ghi rõ phiên bản runtime khi kiểm thử tính năng văn bản.
2. **`char` không phải Unicode code point và càng không phải grapheme cluster**. Với dữ liệu đa ngôn ngữ, dùng `Character` overload nhận `int`, `String.codePoints()` và `Pattern "\\X"` đúng trường hợp.
3. **NFC/NFD giải quyết canonical equivalence**, còn NFKC/NFKD có thể gộp compatibility characters. Normalization **không** giải quyết case folding, collation, mixed-script spoofing hay encoding errors.
4. **Regex Java cần bật Unicode mode có chủ đích:** `\w`, `\d`, `\s` mặc định thiên về ASCII; `UNICODE_CHARACTER_CLASS` / `(?U)` dùng Unicode properties. `CASE_INSENSITIVE` và `UNICODE_CASE` có tác dụng riêng.
5. **Không mặc định dùng `CANON_EQ` trên input không đáng tin**. Thường nên normalize về cùng dạng, validate theo grammar rõ ràng và giới hạn kích thước trước khi regex.
6. **Khi nâng JDK**, test cả text tiếng Việt NFC/NFD, Unicode 16 Garay, Unicode 17 Tolong Siki, grapheme/emoji, case mapping, canonical-key collisions và input mà policy **phải từ chối**.
