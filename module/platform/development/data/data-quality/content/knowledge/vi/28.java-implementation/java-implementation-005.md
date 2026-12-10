# Chuẩn hóa Unicode và văn bản với Normalizer và Locale

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **byte, UTF-8, UTF-16 code unit, Unicode code point, grapheme cluster** và ký tự hiển thị; hiểu vì sao độ dài chuỗi Java không luôn bằng số ký tự người dùng nhìn thấy.
2. Giải thích **canonical equivalence** và **compatibility equivalence**, sử dụng đúng bốn dạng `NFC`, `NFD`, `NFKC`, `NFKD` qua `java.text.Normalizer`.
3. Chuẩn hóa đúng các chuỗi tiếng Việt **có dấu dựng sẵn và dấu kết hợp**, không vô tình xóa dấu hoặc nhập hai tên người khác nhau.
4. Sử dụng `Locale.ROOT` khi cần xử lý không phụ thuộc ngôn ngữ, và hiểu khác biệt với `Locale.forLanguageTag("tr-TR")`, `toLowerCase()` không đối số và `equalsIgnoreCase()`.
5. Nhận diện khác biệt giữa **chữ hoa/thường**, **dấu tiếng Việt**, **khoảng trắng đặc biệt**, **ký tự không nhìn thấy**, **emoji có ZWJ/variation selector** và các trường hợp có thể giả mạo ký tự (confusables).
6. Thiết kế **normalization profile theo trường** (mã định danh, tên người, nhãn tìm kiếm, văn bản tự do, email/điện thoại), có **version, phạm vi áp dụng, dữ liệu gốc và chứng cứ biến đổi**.
7. Xử lý **chuỗi UTF-16 sai cấu trúc và UTF-8 decode errors** theo chế độ báo lỗi, thay vì âm thầm thay byte/ký tự rồi tuyên dữ liệu hợp lệ.
8. Xây dựng chương trình **Java 17** có fixture, kiểm UTF-16, xử lý Unicode theo code point, audit collisions, phân loại invalid/suspicious và kiểm đầu ra bằng assertions.
9. Kết hợp kiểm **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** để tránh dùng normalization như công cụ “xóa vấn đề” của pipeline dữ liệu.
10. Lập **kiểm thử biên, theo dõi drift, quy trình migration và rollout** cho rule normalization mới khi dữ liệu lớn, nhiều locale hoặc có yêu cầu quyền riêng tư.

**Bối cảnh:** Đây là bài độc lập trong chương **Triển khai với Java**, module **DATA_QUALITY**. Module đánh giá dữ liệu theo sáu chiều chất lượng trên, thực hành data profiling, thiết kế quy tắc/chỉ số, nhận diện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng **SQL/Java**. Một chuỗi tên khách hàng, địa chỉ, mã sản phẩm hay mô tả có thể hợp lệ về định dạng nhưng vẫn gây lỗi join, search, uniqueness và matching nếu pipeline dùng cách xử lý Unicode khác nhau.

> **Nguyên tắc cốt lõi:** **Chuẩn hóa biểu diễn** không đồng nghĩa **sửa ngữ nghĩa**. `Normalizer.normalize(text, NFC)` thường là bước nền tốt khi hợp đồng cho phép canonical equivalence; `NFKC`, bỏ dấu, đổi chữ hoa/thường, gộp khoảng trắng và xóa ký tự vô hình là **những phép biến đổi khác**, có thể làm hai giá trị nghiệp vụ khác nhau thành cùng một khóa. Chỉ áp dụng theo **chính sách trường dữ liệu có phiên bản**.

**Giới hạn:** Ví dụ sử dụng JDK 17 và dữ liệu tổng hợp, không truy cập PII thật. Những dạng chuẩn hóa/đánh dấu trong bài là **minh họa**, không phải quy tắc pháp lý hay chính sách định danh áp dụng tự động cho mọi hệ. Khi cần chuẩn hóa email, số điện thoại, địa chỉ quốc tế hoặc Unicode security confusables ở production, phải có **phân tích domain, nguồn tham chiếu và thư viện/quy trình chuyên dụng**.

## 1. Bài toán DQ: cùng chữ nhìn thấy, khác chuỗi máy tính

Hai giá trị nhìn giống nhau có thể mang các code points khác nhau:

```text
Giá trị A: "Café"
  U+0043 U+0061 U+0066 U+00E9

Giá trị B: "Cafe\u0301"
  U+0043 U+0061 U+0066 U+0065 U+0301
```

Ở A, ký tự cuối là `é` dựng sẵn (U+00E9). Ở B, có `e` (U+0065) và dấu sắc kết hợp `U+0301`. Hiển thị thường tương đương; `String.equals` thấy **khác nhau**, vì dãy UTF-16 code units khác nhau. Sau **NFC**:

```java
import java.text.Normalizer;

String a = "Café";
String b = "Cafe\u0301";

System.out.println(a.equals(b)); // false

String n1 = Normalizer.normalize(
    a, Normalizer.Form.NFC
);
String n2 = Normalizer.normalize(
    b, Normalizer.Form.NFC
);

System.out.println(n1.equals(n2)); // true
```

Trong thực tế, tình trạng này xảy ra khi dữ liệu đến từ **phần mềm nhập liệu khác nhau, export/import, di chuyển hệ thống, copy-paste, bàn phím/IME, PDF, web form hoặc chuỗi transform không đồng nhất**.

### 1.1. Tác động đến sáu chiều chất lượng

| Chiều DQ | Ví dụ rủi ro khi xử lý Unicode sai |
| --- | --- |
| **Đầy đủ** | Join theo tên/mã không khớp khiến mất liên kết nguồn–đích và tưởng bản ghi thiếu |
| **Hợp lệ** | Trường mã đơn hàng chứa fullwidth digits hoặc control characters dù regex/format không kiểm đúng |
| **Chính xác** | Bỏ dấu `Đỗ` thành khóa trùng `Do` có thể nối nhầm hai cá nhân |
| **Nhất quán** | Hai pipeline dùng NFC/NFKC hoặc locale khác nhau tạo canonical keys khác |
| **Duy nhất** | `Café` và `Cafe + combining acute` bị đếm thành hai key thay vì một khi hợp đồng cho phép NFC |
| **Kịp thời** | Khi rule normalization thay đổi, reprocess/backfill chậm gây lệch trạng thái current và sai thời gian SLA |

Không nên coi mọi collision sau normalization là “bản ghi trùng thực thể”. Một khóa **tương đương về cách viết** không chứng minh **cùng người/cùng sản phẩm** nếu dữ liệu còn thiếu field thẩm quyền.

### 1.2. Một pipeline không có rule version sẽ khó tái lập

```text
Producer A: NFC v1 + preserve case
Producer B: NFKC v2 + lowercase default locale
Consumer C: trims ASCII spaces only
Master data: compares bytes after UTF-8 encoding
```

Cùng một chuỗi có thể cho nhiều khóa qua các thành phần. Trước khi tối ưu hoặc ghép dữ liệu, cần **nguồn gốc raw → input encoding → normalization policy/version → output code points → decision**.

## 2. Những tầng biểu diễn phải phân biệt

### 2.1. Byte không phải code point

UTF-8 mã hóa Unicode thành bytes. Ví dụ `é` (U+00E9) thường được UTF-8 mã hóa thành hai bytes `C3 A9`; `e` + combining acute có UTF-8 bytes khác. Hai giá trị nhìn giống nhau vẫn có **bytes và hashes khác nhau** nếu chưa chuẩn hóa đúng scope.

**Hash SHA-256 trên bytes** có thể dùng kiểm integrity, nhưng không chứng minh hai văn bản có cùng ý nghĩa hoặc cùng identity. Nếu chuyển dạng Unicode trước khi hash, hash còn phụ thuộc **normalization profile và encoding** được chọn.

### 2.2. Java String là UTF-16 code units

Trong Java, `String.length()` trả **số UTF-16 code units**, không phải số Unicode code points hay grapheme clusters. Một code point ngoài Basic Multilingual Plane (BMP) thường cần **surrogate pair**, khiến `length()==2` dù chỉ có một code point.

```java
String icon = "😀";

System.out.println(icon.length()); // 2 UTF-16 units
System.out.println(
    icon.codePointCount(0, icon.length())
); // 1 Unicode code point
```

Không dùng `charAt(i)` như một bộ duyệt “ký tự Unicode hoàn chỉnh”: có thể chỉ lấy **một nửa surrogate pair**. Dùng `codePoints()`, `codePointAt` và `Character.charCount` khi cần thao tác theo code point, **sau khi kiểm chuỗi UTF-16 có hợp lệ**.

### 2.3. Grapheme cluster là đơn vị người dùng thường nhìn thấy

Một cụm như `e` + dấu sắc, hoặc emoji `👩🏽‍💻` có thể gồm **nhiều code points nhưng hiển thị gần như một biểu tượng**. Do đó:

```text
number of UTF-16 code units
  ≠ number of code points
  ≠ number of user-perceived grapheme clusters
  ≠ screen width in pixels or terminal columns
```

Không xác thực “tên tối đa 20 ký tự hiển thị” bằng `String.length()<=20` rồi cho rằng đáp ứng UI requirement. Nếu nghiệp vụ đòi giới hạn grapheme clusters, cần **thuật toán grapheme segmentation tương thích Unicode version** và kiểm UI/locale, không chỉ đếm code points. `BreakIterator` của JDK có thể phục vụ một số loại segment, nhưng cần **kiểm khả năng hỗ trợ các emoji/ZWJ theo JDK/Unicode version thực tế**.

### 2.4. Java có thể giữ UTF-16 không hợp lệ

`String` có thể chứa **high surrogate đứng một mình** như `"\uD800"`, dù đó không phải Unicode scalar value hợp lệ. Khi encode bằng API mặc định, thư viện có thể **thay thế hoặc báo lỗi** tùy cách cấu hình. Một pipeline chất lượng dữ liệu phải kiểm **UTF-16 well-formed** trước khi canonicalize, encode và đánh giá identity.

## 3. Canonical equivalence và compatibility equivalence

### 3.1. Canonical equivalence

Một số code points có thể được biểu diễn bằng dạng dựng sẵn (*precomposed*) hoặc dạng tách dấu (*decomposed*) nhưng được Unicode coi **tương đương về chuẩn tắc**. Ví dụ `Café` với `Cafe\u0301`. `NFC`/`NFD` xử lý nhóm tương đương này.

### 3.2. Compatibility equivalence

Một số ký tự có khác biệt **về cách trình bày hoặc ngữ nghĩa lịch sử**, ví dụ:

```text
Fullwidth "Ａ" (U+FF21)
ASCII     "A" (U+0041)

Circled "①" (U+2460)
Digit   "1" (U+0031)
```

`NFKC`/`NFKD` có thể gộp những giá trị này vào dạng tương thích. Điều đó hữu ích khi **tìm kiếm rộng hoặc chuẩn hóa một miền mà các biến thể được phép tương đương**, nhưng có thể gây sai khi mã sản phẩm, câu trả lời trắc nghiệm, tên đăng ký hoặc ký hiệu kỹ thuật cần phân biệt chúng.

### 3.3. Bốn dạng Normalizer

| Dạng | Tên đầy đủ | Hiệu ứng đặc trưng | Khuyến nghị |
| --- | --- | --- | --- |
| `NFC` | Canonical Decomposition rồi Composition | `e + \u0301` → `é` nếu có ký tự dựng sẵn | Thường thích hợp làm canonical representation **khi contract cho phép** |
| `NFD` | Canonical Decomposition | `é` → `e + \u0301` | Hữu ích phân tích dấu; **không** tự có nghĩa xóa dấu |
| `NFKC` | Compatibility Decomposition rồi Composition | `Ａ` → `A`, `①` → `1` | Chỉ dùng khi **compatibility folding** hợp lệ |
| `NFKD` | Compatibility Decomposition | Tách cả dạng compatibility và dấu | Hữu ích các bước feature có kiểm; rủi ro mất phân biệt |

Không nên gọi `NFKC` là “NFC tốt hơn”. Đây là **quan hệ tương đương rộng hơn**, có thể làm tăng collisions.

#### 3.3.1. Gọi trực tiếp cả bốn Normalizer.Form

```java
import java.text.Normalizer;

String decomposedAccent = "Cafe\u0301";
String precomposedAccent = "Café";
String circledNumber = "①";

String nfc = Normalizer.normalize(
    decomposedAccent, Normalizer.Form.NFC
);
String nfd = Normalizer.normalize(
    precomposedAccent, Normalizer.Form.NFD
);
String nfkc = Normalizer.normalize(
    circledNumber, Normalizer.Form.NFKC
);
String nfkd = Normalizer.normalize(
    circledNumber, Normalizer.Form.NFKD
);

System.out.println(
    nfc.equals(precomposedAccent)
); // true
System.out.println(
    nfd.equals(decomposedAccent)
); // true
System.out.println(
    nfkc.equals("1") && nfkd.equals("1")
); // true: compatibility decomposition
```

**Các assertions chỉ minh họa quan hệ Unicode trên những ví dụ đã biết.** Kết quả NFKC/NFKD `①→1` **không cho phép tự đồng nhất hai mã định danh** nếu business contract cần giữ khác biệt ký hiệu.

### 3.4. NFC thường ổn định cho key đồng nhất dạng biểu diễn

```java
String raw = "Cafe\u0301";
String nfc = Normalizer.normalize(
    raw, Normalizer.Form.NFC
);

System.out.println(nfc); // thường hiển thị "Café"
System.out.println(
    Normalizer.isNormalized(
        nfc, Normalizer.Form.NFC
    )
); // true
```

Điều kiện **idempotent** nên kiểm:

\[
NFC(NFC(x)) = NFC(x)
\]

trong cùng triển khai/Unicode data version và với input hợp lệ. Một pipeline không ổn định khi chạy hai lần là dấu hiệu transform rule không thuần hoặc môi trường/thứ tự thao tác thay đổi.

### 3.5. NFKC có thể tạo collisions bổ sung

```java
String fullwidth = "ＫＨ－００１";
String ascii = "KH-001";

System.out.println(
    Normalizer.normalize(
        fullwidth, Normalizer.Form.NFC
    ).equals(ascii)
); // false

System.out.println(
    Normalizer.normalize(
        fullwidth, Normalizer.Form.NFKC
    ).equals(ascii)
); // true
```

Với **mã định danh** có quy tắc chỉ chấp nhận ASCII `[A-Z0-9-]+`, cách an toàn có thể là **flag fullwidth input INVALID_FORMAT** và yêu cầu sửa có căn cứ, thay vì tự tạo khóa trùng `KH-001`. Với **search autocomplete**, NFKC có thể được dùng như **một feature riêng**, nhưng **không là business primary key**.

## 4. Java Normalizer API và những điều nó không làm

### 4.1. Import và form

```java
import java.text.Normalizer;

String canonical = Normalizer.normalize(
    input, Normalizer.Form.NFC
);
boolean alreadyNfc = Normalizer.isNormalized(
    input, Normalizer.Form.NFC
);
```

`Normalizer.normalize` trả chuỗi được chuẩn hóa theo form, **không sửa tại chỗ input** vì `String` bất biến. Xử lý `null` là trách nhiệm của caller; đừng truyền null rồi coi exception là một quyết định DQ có cấu trúc.

### 4.2. Normalizer không thực hiện case conversion

```java
String a = Normalizer.normalize(
    "ABC", Normalizer.Form.NFC
);
String b = Normalizer.normalize(
    "abc", Normalizer.Form.NFC
);

System.out.println(a.equals(b)); // false
```

Chuyển chữ hoa/thường là **bước riêng**, phụ thuộc chính sách và locale. Java `Normalizer` không biến email, tên người, định danh hoặc token thành cùng chữ thường.

### 4.3. Normalizer không xóa dấu tiếng Việt

`NFD` tạo chuỗi decomposition, **dấu vẫn còn trong chuỗi**. Chỉ khi caller **cố tình loại các combining marks** thì mới thành accent stripping, một transform **không đảo ngược và có thể làm sai identity**. Không nói “NFD = không dấu”.

### 4.4. Normalizer không giải quyết Unicode confusables

Chữ Latin `a` và một chữ cái thuộc hệ chữ khác có vẻ giống `a` có thể vẫn là code points khác sau NFC/NFKC. Không dùng `equals(nfkc(a),nfkc(b))` như công cụ chống giả mạo tên đăng nhập hoặc kiểm phát hiện homoglyph. Cần **identifier security profile, script restrictions/confusable detection và review** có thẩm quyền trong domain nhạy cảm.

## 5. Unicode tiếng Việt: thứ tự dấu, chữ Đ và rủi ro bỏ dấu

### 5.1. Một ví dụ có nhiều dấu kết hợp

`Nguyễn` chứa một ký tự `ễ`, có thể biểu diễn:

```text
composed:
  "Nguyễn" [N g u y ễ n]

decomposed:
  "Nguye\u0302\u0303n" [N g u y e COMBINING CIRCUMFLEX COMBINING TILDE n]
```

`NFC` có thể làm hai dạng này trở về cùng chuỗi chuẩn; `String.equals` trước chuẩn hóa có thể trả false. Cần lưu raw và canonical version để giải thích vì sao xuất hiện collision trong thống kê uniqueness.

### 5.2. Thứ tự combining marks cũng quan trọng

Unicode normalization có quy tắc canonical ordering cho các combining marks, nhưng **không phải mọi thứ tự hoặc mọi tổ hợp dấu** đều hiển thị/ngữ nghĩa giống nhau. Không tự đảo dấu bằng một regex tùy tiện; dùng `Normalizer` chuẩn thay vì viết mapping tay mọi tổ hợp tiếng Việt.

### 5.3. `Đ/đ` không được coi là chỉ “D/d + một dấu” thông thường

Chữ `Đ` và `đ` trong tiếng Việt là các chữ cái riêng. Phép NFD rồi bỏ toàn bộ combining marks **không mặc định** biến `Đ` thành `D`. Vì thế:

```text
"Đỗ" -> after some naive mark-stripping:
   "Đo" or "đo" after lowercasing,
   NOT necessarily "Do"/"do".
```

Một hệ thống muốn **accent-insensitive search** có thể có mapping bổ sung `đ→d`, nhưng đây là **business search feature** chứ không phải canonical identity truth. `Đỗ` và `Do` có thể thuộc hai người khác nhau.

### 5.4. Không dùng accent-folded name để xác nhận cùng thực thể

```text
identity_source_id: independent verified ID
display_name_raw: "Đỗ"
name_nfc: "Đỗ"
name_search_folded: "do" (only if approved)
person_id: NOT DERIVED from search-folded name
```

Trong data matching, tên không dấu có thể làm tăng candidate recall, đồng thời tăng **false-positive rate**. Cần kết hợp các nguồn có thẩm quyền, DOB/address/verified IDs theo quyền và mục đích được duyệt; không tự merge vì name-search-key bằng nhau.

## 6. Locale là chính sách ngôn ngữ, không phải tùy chọn trang trí

### 6.1. Tránh `toLowerCase()` không đối số trong khóa ổn định

`String.toLowerCase()` không truyền `Locale` phụ thuộc **default locale** của JVM/process. Cùng một tập dữ liệu có thể tạo keys khác nếu dịch vụ chạy trên môi trường locale khác. Trong pipelines không phụ thuộc ngôn ngữ, cân nhắc:

```java
import java.util.Locale;

String key = text.toLowerCase(Locale.ROOT);
```

`Locale.ROOT` là locale ngôn ngữ-trung tính, phù hợp cho một số kiểu technical case normalization **khi hợp đồng thật sự là case-insensitive**. Nhưng `toLowerCase(Locale.ROOT)` không phải **Unicode full case folding** và **không là lựa chọn đúng cho mọi tên/ngôn ngữ**.

### 6.2. Turkish I là một kiểm thử bắt buộc

Tiếng Thổ Nhĩ Kỳ phân biệt chữ I có chấm và không chấm. Ví dụ:

| Input | `toLowerCase(Locale.ROOT)` | `toLowerCase(Locale.forLanguageTag("tr-TR"))` |
| --- | --- | --- |
| `I` | `i` | `ı` (dotless i) |
| `İ` | `i + U+0307` | `i` |
| `ı` | `ı` | `ı` |
| `i` | `i` | `i` |

```java
Locale turkish = Locale.forLanguageTag("tr-TR");

System.out.println(
    "I".toLowerCase(Locale.ROOT)
); // i
System.out.println(
    "I".toLowerCase(turkish)
); // ı
System.out.println(
    "İ".toLowerCase(Locale.ROOT)
); // i + COMBINING DOT ABOVE (U+0307)
System.out.println(
    "İ".toLowerCase(turkish)
); // i
```

Nếu một ingestion worker dùng `Locale.ROOT` còn worker khác dùng default Turkish locale, hai keys có thể **đổi collisions/uniqueness groups**. Pin locale tag và version trong metadata của transform; không đổi default locale toàn JVM để sửa riêng một trường dữ liệu.

### 6.3. `equalsIgnoreCase` không tương đương với lowercasing có locale

`String.equalsIgnoreCase` là phép so không phân biệt chữ hoa/thường theo quy tắc của Java, **không phải phép so collation ngôn ngữ cụ thể**, không cam kết đầy đủ Unicode case folding, không tự NFC/NFKC và không tính toàn bộ linguistic equivalences. Tránh:

```java
if (name1.equalsIgnoreCase(name2)) {
    // WRONG: conclude same person.
}
```

Ngay cả khi hai strings case-insensitive equal, chúng vẫn có thể là **hai người/sản phẩm khác**. Cần phân biệt **search comparator** và **authoritative identity**.

### 6.4. German ß minh họa giới hạn của lowercase

`"Straße".toLowerCase(Locale.ROOT)` không tự trở thành `"strasse"`. Một số hệ thống search/collation có thể coi chúng tương đương trong một phạm vi, nhưng **lowercase đơn giản của Java không thực hiện mọi phép Unicode case folding hay collation đặc thù ngôn ngữ**. Nếu cần full Unicode case folding, dùng implementation có đặc tả/version kiểm thử riêng, không giả định `toLowerCase` đã đủ.

## 7. Khoảng trắng Unicode: không phải mọi “dấu cách” đều là U+0020

### 7.1. Bảng các kiểu khoảng trắng quan trọng

| Biểu diễn | Code point | Ví dụ/ý nghĩa | Rủi ro |
| --- | --- | --- | --- |
| ASCII SPACE | `U+0020` | Dấu cách thông thường | Nhiều regex/trim nhận diện |
| TAB | `U+0009` | Phân cách dạng tab | Có thể là delimiter quan trọng |
| NO-BREAK SPACE | `U+00A0` | Giữ các từ không xuống dòng | `trim()`/`strip()` có thể không loại |
| NARROW NO-BREAK SPACE | `U+202F` | Khoảng trắng không ngắt hẹp | Có thể tồn tại trong số đo/định dạng locale |
| IDEOGRAPHIC SPACE | `U+3000` | Khoảng trắng độ rộng lớn | Cần chính sách dữ liệu quốc tế |
| ZERO WIDTH SPACE | `U+200B` | Điểm ngắt có độ rộng bằng 0 | Không phải space separator thông thường |
| ZERO WIDTH JOINER | `U+200D` | Ghép dạng chữ/emoji | **Không được xóa hàng loạt** |
| ZERO WIDTH NON-JOINER | `U+200C` | Điều khiển nối chữ trong một số hệ chữ | Xóa có thể đổi ngữ nghĩa |
| BYTE ORDER MARK/FEFF | `U+FEFF` | BOM ở đầu luồng hoặc ký tự content | Phải phân biệt stream signature và text content |

Không nên định nghĩa “ký tự vô hình = lỗi”. Nhiều code points làm thay đổi cách ngắt từ, nối chữ, rendering hoặc thứ tự đọc. Có thể **phát hiện và phân loại để review** mà chưa tự loại.

### 7.2. `trim()` và `strip()` khác nhau

```java
String withNbsp = "\u00A0A\u00A0";
String withSpace = " A ";

System.out.println(withSpace.trim());  // A
System.out.println(withSpace.strip()); // A

System.out.println(
    withNbsp.trim().equals("A")
); // false

System.out.println(
    withNbsp.strip().equals("A")
); // false
```

Trong Java, `trim()` xử lý các code units có giá trị đến `U+0020` theo đặc tả, còn `strip()` dùng `Character.isWhitespace`. `U+00A0` là `SPACE_SEPARATOR` nhưng `Character.isWhitespace(U+00A0)` là false; `Character.isSpaceChar(U+00A0)` là true.

**Không mặc định thay `trim()` bằng `strip()` sẽ xử lý mọi khoảng trắng Unicode**. Khi business contract cần gộp một tập spaces, hãy liệt kê và kiểm thử tập code points ấy.

### 7.3. Regex `\s` cũng có chính sách khác

Trong Java regex, tập code points được `\s` nhận diện phụ thuộc chế độ Unicode character class/flags và có thể không trùng với `Character.isWhitespace` hay `Character.isSpaceChar`. Khi cần chính sách rõ cho field:

```java
// Example: only ASCII space and horizontal TAB
String simple = text.replaceAll("[ \\t]+", " ");

// Example Unicode space separator category
// requires explicit business approval.
String categoryZs = text.replaceAll(
    "\\p{Zs}+", " "
);
```

```text
ASCII space collapse ≠ all Unicode whitespace collapse
Unicode category Zs ≠ default ignorable characters
Zero-width controls ≠ spaces to delete blindly
```

### 7.4. Phép gộp khoảng trắng chỉ phù hợp một số trường

Với **tên hiển thị**, một chính sách có thể cho phép:

```text
"  Nguyễn  Văn\u00A0An  "
-> "Nguyễn Văn An"
```

nhưng với **source code, token, chữ ký điện tử, thơ/văn bản định dạng, địa chỉ, đường dẫn hoặc mật khẩu**, việc gộp whitespace có thể **phá dữ liệu**. Phải có field classification và approval trước khi biến đổi.

## 8. Ký tự vô hình, combining mark và emoji: phát hiện khác loại với xóa

### 8.1. Zero Width Space U+200B

```java
String a = "a\u200Bb";
String b = "ab";

System.out.println(a.equals(b)); // false
System.out.println(
    Normalizer.normalize(
        a, Normalizer.Form.NFC
    ).equals(b)
); // false
```

Một nguồn copy-paste có thể vô tình đưa U+200B vào **mã định danh**; khi mã có whitelist ASCII, đây có thể là `INVALID_FORMAT`. Trong **văn bản tự do của một ngôn ngữ** mà U+200B mang chức năng ngắt từ, không được xóa máy móc.

### 8.2. ZWJ U+200D và emoji ghép

`👩🏽‍💻` là một cụm có các thành phần Unicode, trong đó có **ZWJ**. Nếu pipeline loại mọi format character (`Character.FORMAT`) để “làm sạch”, emoji có thể bị tách hoặc đổi cách hiển thị; với một số ngôn ngữ, ZWJ/ZWNJ còn ảnh hưởng định hình chữ.

```java
String joined = "👩🏽‍💻";

System.out.println(
    joined.length() > joined.codePointCount(
        0, joined.length()
    )
); // true: có supplementary code points
```

Việc normalize NFC **không được dùng để suy rằng tất cả grapheme clusters đều có một code point**. Không xóa `U+200D`, `U+200C` hoặc variation selectors một cách tổng quát.

### 8.3. Variation selector có thể thay rendering

Một code point biểu tượng kết hợp với `U+FE0F` có thể được render theo kiểu emoji trong một số môi trường, khác với rendering text. Dù một ứng dụng cho phép so sánh bất chấp variation selectors, đó là **feature search/presentation riêng**; không tự bỏ `U+FE0F` trong văn bản gốc hoặc fingerprint integrity.

### 8.4. Các ký tự giống hình nhưng khác script

Một tên có thể kết hợp chữ Latin và các chữ thuộc script khác **trông rất giống**. NFC/NFKC chưa chắc phát hiện confusable. Đặc biệt với username, identifier để giao dịch và security-sensitive fields, cần kiểm:

- Allowed scripts theo field/domain.
- Mixed-script confusables và spoofing risk.
- Unicode normalization policy và character repertoire được duyệt.
- Human review/corrective workflow cho trường hợp nghi ngờ.

**Không biến kiểm confusable thành lệnh tự gộp mọi tên “trông giống”**. Một tên quốc tế hợp pháp có thể dùng nhiều script; quyết định phải theo domain và quyền.

### 8.5. Không tự xóa combining marks

Regex loại `\p{M}` sau `NFD` có thể xóa cả **dấu tiếng Việt hợp lệ** và marks quan trọng của nhiều hệ chữ. Một string bị bỏ dấu còn có thể tạo **collision** với nhiều tên khác. Nếu chỉ muốn tìm kiếm không dấu, ghi **secondary search feature**, giữ primary/display NFC và người/định danh có thẩm quyền riêng.

## 9. UTF-8 decoding: kiểm bytes trước khi thành Java String

### 9.1. Chuyển bytes sang String có thể làm mất lỗi nguồn

Một producer có thể gửi UTF-8 sai cấu trúc. Nếu decoder dùng replacement mode, byte không hợp lệ có thể thành `U+FFFD REPLACEMENT CHARACTER`. Khi đó pipeline thấy một String có vẻ “hợp lệ” nhưng **đã mất các bytes gốc**; một lần canonicalize sau đó không thể khôi phục.

### 9.2. Dùng CharsetDecoder với REPORT khi cần strict ingest

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
    throws CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
}
```

Khi `CharacterCodingException` xuất hiện, record cần trạng thái `INVALID_ENCODING` với **byte offset/line/source-object evidence nếu parser cung cấp**, không tự chọn replacement character rồi tuyên source đã đúng. Có thể giữ raw bytes trong restricted storage theo retention policy và ghi digest/ref, nhưng không đưa toàn bộ PII bytes vào logs.

### 9.3. Ví dụ dữ liệu byte sai cấu trúc

```java
byte[] invalid = new byte[] {
    (byte) 0xC3, (byte) 0x28
};
try {
    decodeUtf8Strict(invalid);
    throw new AssertionError("Expected invalid UTF-8");
} catch (CharacterCodingException expected) {
    // Mark INVALID_ENCODING; no canonical key.
}
```

Sequence `C3 28` không mã hóa một chuỗi UTF-8 hợp lệ vì byte theo sau `C3` không là continuation byte. **Đừng coi decoding failure là một lỗi để retry vô hạn** nếu bytes không thay đổi; route error có mã và owner.

### 9.4. BOM ở boundary khác BOM bên trong payload

UTF-8 BOM có bytes `EF BB BF` ở đầu stream; file parser có thể có hợp đồng xử lý nó như **encoding signature**. Nhưng ký tự `U+FEFF` xuất hiện **giữa tên/ID/văn bản** cần được đánh giá riêng. Không dùng phép `text.replace("\uFEFF","")` toàn cục mà không biết vị trí và input contract.

## 10. Well-formed UTF-16 trong Java

### 10.1. Kiểm surrogate pairs chính xác

```java
static boolean isWellFormedUtf16(String s) {
    if (s == null) return false;
    for (int i = 0; i < s.length(); i++) {
        char c = s.charAt(i);
        if (Character.isHighSurrogate(c)) {
            if (i + 1 >= s.length()
                || !Character.isLowSurrogate(
                    s.charAt(i + 1)
                )) {
                return false;
            }
            i++; // Consume the matching low surrogate.
        } else if (Character.isLowSurrogate(c)) {
            return false;
        }
    }
    return true;
}
```

**Một high surrogate không theo sau bởi low surrogate**, hoặc một low surrogate đơn lẻ, là lỗi. Duyệt bằng `codePoints()` không thay hoàn toàn validation này, vì Java có thể biểu diễn unpaired surrogate như một giá trị cần xử lý; hãy kiểm trước khi dùng transform có tác động.

### 10.2. Chuyển về bytes có thể làm sai identity khi encode kiểu replacement

```java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static byte[] encodeUtf8Strict(String s)
    throws CharacterCodingException {

    ByteBuffer out = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .encode(CharBuffer.wrap(s));

    byte[] bytes = new byte[out.remaining()];
    out.get(bytes);
    return bytes;
}
```

Nên kiểm **decoder/encoder mode, encoding metadata và full pipeline**. Các phép `getBytes(StandardCharsets.UTF_8)` có thể thay thế dữ liệu lỗi theo cách mặc định của encoder. Không tạo hash identity/signature từ bytes đã bị thay thế mà không phát hiện transform loss.

### 10.3. Không lẫn INVALID_ENCODING với INVALID_BUSINESS_VALUE

```text
malformed UTF-8 byte sequence -> INVALID_ENCODING
unpaired UTF-16 surrogate     -> INVALID_TEXT_REPRESENTATION
valid Unicode but wrong ID    -> INVALID_FIELD_FORMAT
valid text but suspicious ZWSP -> REVIEW_SUSPICIOUS_CHARACTER
NFC-canonical duplicates       -> DUPLICATE_CANONICAL_KEY
NFKC-only collision             -> COMPATIBILITY_COLLISION_REVIEW
```

Các nhóm lỗi cần mã riêng để **khắc phục đúng nguồn**. Một record có valid UTF-8 nhưng chứa ký tự sai chính sách mã đơn hàng không phải “UTF-8 corrupt”.

## 11. Chính sách theo trường: một pipeline không thể dùng một hàm chung cho tất cả

| Field | Phương án cơ sở minh họa | Những gì **không** tự làm | Kết quả dùng vào |
| --- | --- | --- | --- |
| Mã đơn hàng | Kiểm UTF-8/UTF-16, NFC, whitelist `[A-Z0-9-]+` | Không NFKC fullwidth, không bỏ dấu/case tự động | Exact business key |
| Tên người hiển thị | NFC, giữ dấu, chữ Đ, script chính đáng | Không bỏ dấu, không merge theo tên | Display/identity evidence |
| Tên tìm kiếm | NFC + optional lowercase theo locale/case policy | Không tự coi là person ID | Candidate/search feature |
| Tên sản phẩm | NFC, optional NFKC theo catalog policy có kiểm | Không làm trùng SKU tùy tiện | Catalog search/fuzzy matching |
| Văn bản tự do | NFC khi hợp đồng cho phép, giữ cấu trúc | Không xóa ZWJ/ZWNJ/newline | Text storage/display |
| Mô tả có định dạng | Preserve raw; canonicalize ở layer phù hợp | Không collapse whitespace toàn bộ | Rich text/doc content |
| Email | Nên dùng parser/semantic policy riêng | Không xóa dots/+tag/lowercase local-part đại trà | Contact/review evidence |
| Số điện thoại | Parser theo quốc gia/extension/provider | Không lấy regex loại mọi dấu làm ID | Normalized contact candidate |
| Username bảo mật | Allowed scripts/confusable/security profile | Không coi NFC là chống spoof | Access/security identity |
| Chữ ký/hash canonical | Documented encoding + normalized byte contract | Không tự thay bytes trước verification | Integrity/authentication |

**Thứ tự các phép biến đổi có thể ảnh hưởng kết quả:** lowercase có thể tạo combining marks; canonicalization sau case conversion giúp đầu ra theo form đã chọn. Nếu policy là `NFC → lowercase(Locale.ROOT) → NFC`, phải pin **cả thứ tự và version**, không tự đổi thành `NFKC → lowercase` rồi giả kết quả tương đương.

### 11.1. Không sửa sai đơn vị business bằng normalization

Một code `"0012"` và `"12"` có thể là **hai định danh khác nhau**. Một số điện thoại có leading zero **không tự đủ thông tin country**. Một chữ `ß` không đương nhiên bằng `ss` ở mọi hệ. Chỉ business semantics và authority xác định equivalence phù hợp.

### 11.2. Khi cần nhiều dạng khóa, hãy đặt tên rõ

```text
raw_value                (immutable evidence)
nfc_value                (canonical representation)
search_key_root_v1       (case-normalized search feature)
search_key_locale_tr_v1  (language-specific feature)
compatibility_key_v1     (optional NFKC, collision reviewed)
business_identity_key    (authoritative ID, not name-derived)
```

Một cột `normalized_value` không có profile/version thường không đủ giải thích tại sao hôm nay hai rows join còn tuần trước không join.

## 12. Ma trận lựa chọn Normalizer/Locale cho các tình huống

| Tình huống | Có thể làm | Không nên suy |
| --- | --- | --- |
| `Café` vs `Cafe\u0301` | NFC để thống nhất canonical equivalent | Hai bản ghi là cùng người |
| `Nguyễn` dựng sẵn vs tách dấu | NFC để so cùng cách biểu diễn | Bỏ hết dấu là đúng identity |
| `KH-001` vs `ＫＨ－００１` | NFKC tạo compatibility key dùng để **review** | Fullwidth ID phải tự chuyển thành source key chuẩn |
| `①` vs `1` | NFKC có thể gộp trong search | Hai mã sản phẩm/ký hiệu luôn tương đương |
| `I` vs `ı` | Đánh giá locale tr-TR riêng | Locale default JVM là chuẩn nghiệp vụ |
| `"A\u00A0B"` vs `"A B"` | Collapse selected spaces nếu field policy cho phép | `strip()` sẽ xóa NBSP |
| `"a\u200Bb"` vs `"ab"` | Flag U+200B ở identifier profile | Xóa mọi Unicode FORMAT char an toàn |
| Emoji `👩🏽‍💻` | Giữ grapheme sequence và display tests | Một emoji hiển thị = một code point |
| Invalid UTF-8 input | Decoder REPORT; quarantine | Replacement character là cùng nội dung nguồn |
| Unpaired UTF-16 surrogate | Reject/record invalid representation | `Normalizer` làm chuỗi sai tự hợp lệ |
| Mixed-script confusable ID | Security policy, review | NFKC phát hiện mọi spoofing |
| `Straße` vs `STRASSE` | Search collation/casefold đặc thù được kiểm | `toLowerCase(Locale.ROOT)` đủ mọi casefold |

## 13. Fixture xuyên suốt: 20 giá trị tổng hợp

Mỗi bản ghi có `row_id`, `field_kind` và `raw_value`. Fixture được thiết kế để có **hai nhóm canonical equivalence NFC**, **ba nhóm compatibility-only collisions** (bao gồm NBSP), **một trường mã ID không theo whitelist** và **một UTF-16 string sai cấu trúc**. Đây là dữ liệu giả, không phải tên/số điện thoại thật.

| ID | Field | Nội dung đầu vào (có escape nếu cần) | Mục đích |
| ---: | --- | --- | --- |
| 1 | `PERSON_NAME` | `Nguyễn Văn An` | Tên dựng sẵn |
| 2 | `PERSON_NAME` | `Nguye\u0302\u0303n Văn An` | Tên tách dấu, NFC tương đương row 1 |
| 3 | `PERSON_NAME` | `Nguyen Van An` | Bỏ dấu, **không** cùng NFC |
| 4 | `PERSON_NAME` | `Đỗ` | Có chữ Đ và dấu ngã |
| 5 | `PERSON_NAME` | `Do` | Không tự nhập với row 4 |
| 6 | `ORDER_ID` | `KH-001` | Mã ID ASCII hợp lệ |
| 7 | `ORDER_ID` | `ＫＨ－００１` | Fullwidth; NFC khác, NFKC giống row 6; invalid theo whitelist |
| 8 | `LABEL` | `Café` | Nhãn dựng sẵn |
| 9 | `LABEL` | `Cafe\u0301` | NFC tương đương row 8 |
| 10 | `FREE_TEXT` | `A\u00A0B` | NO-BREAK SPACE |
| 11 | `FREE_TEXT` | `A B` | SPACE thường |
| 12 | `FREE_TEXT` | `a\u200Bb` | ZERO WIDTH SPACE |
| 13 | `FREE_TEXT` | `ab` | Không cùng NFC với row 12 |
| 14 | `SEARCH_TOKEN` | `I` | Turkish I kiểm locale |
| 15 | `SEARCH_TOKEN` | `ı` | Dotless i; locale tr-TR có thể trùng row14 |
| 16 | `FREE_TEXT` | `👩🏽‍💻` | Grapheme nhiều code points, có ZWJ |
| 17 | `LABEL` | `①` | Compatibility char |
| 18 | `LABEL` | `1` | NFKC trùng row17, NFC khác |
| 19 | `FREE_TEXT` | `"\uD800"` | Unpaired high surrogate ⇒ INVALID_TEXT_REPRESENTATION |
| 20 | `FREE_TEXT` | `\uFEFFabc` | U+FEFF trong content, cần review context |

### 13.1. Điều ta sẽ kiểm từ fixture

```text
Captured Java String values:                    20
Well-formed UTF-16:                             19
Malformed UTF-16:                                1 (row 19)
Strict ASCII order-ID format failures:           1 (row 7)
NFC equivalent collision groups:                 2 (rows 1/2, 8/9)
NFKC-only new collision pairs:                   3 (rows 6/7, 10/11, 17/18)
Selected-space collapse:
  "A\u00A0B" == "A B" after explicit transform      true
  "a\u200Bb" == "ab" after selected-space collapse false
Turkish lowercasing:
  "I" and "ı" equal after tr-TR lowercase          true
ROOT lowercasing:
  "I" and "ı" equal after ROOT lowercase            false
```

**NFC collision group** là nhóm giá trị có canonical representation bằng nhau **trong cùng field**; không phải bản ghi cùng thực thể. **Compatibility-only collision** nghĩa là **chỉ trở thành giống sau NFKC**; việc đó phải được kiểm trước khi dùng làm business key.

## 14. Thiết kế pipeline kiểm và chuẩn hóa theo từng bước

### 14.1. Không bắt đầu bằng `String.toLowerCase().replaceAll(...)`

Một pipeline ổn định nên có các tầng:

```mermaid
flowchart TD
    A["Trusted bytes + declared encoding/source version"] --> B{"Strict UTF-8 decode"}
    B -->|"Malformed"| Q["INVALID_ENCODING: quarantine bytes ref"]
    B -->|"Decoded"| C{"Valid UTF-16/scalar sequence?"}
    C -->|"No"| R["INVALID_TEXT_REPRESENTATION"]
    C -->|"Yes"| D["Field & locale policy selection"]
    D --> E["NFC canonical representation"]
    E --> F["Domain validation and suspicious-char audit"]
    F --> G{"Field profile"}
    G -->|"Identifier"| H["Exact whitelist/business key"]
    G -->|"Person name"| I["Preserved display, reviewable match features"]
    G -->|"Search"| J["Optional lower/locale/NFKC features"]
    G -->|"Free text"| K["Preserve layout and grapheme semantics"]
    H --> L["Collision audit + DQ evidence"]
    I --> L
    J --> L
    K --> L
    L --> M["Versioned outcome/review/release gate"]
```

**Không để NFKC/casefold/search features sửa ngược raw bytes.** Chúng là các representations phục vụ các mục đích khác nhau.

### 14.2. Hợp đồng cho mỗi profile

```text
profile_id and version
field_kind and tenant/dataset scope
source_encoding and parser version
well-formedness/invalid-code-point policy
base Unicode normalization form
case normalization and locale tag (if any)
allowed/disallowed character classes
whitespace and invisible character handling
canonical validation regex/domain rules
collision type and decision policy
raw+canonical evidence refs and retention
source manifest and evaluation cutoff
```

Nếu profile chỉ ghi `"normalize=true"` thì chưa đủ để biết hệ có dùng NFC, NFKC hay bỏ dấu. **Profile version là một phần của identity của kết quả**, nhất là khi materialize keys, xây unique indexes hoặc tính DQ metrics lịch sử.

### 14.3. Phải tách kết quả phát hiện khỏi hành động sửa

| Hiện tượng | Trạng thái gợi ý | Hành động an toàn |
| --- | --- | --- |
| NFC equivalent strings | `CANONICAL_EQUIVALENCE` | Đối soát duplicate theo **key contract**, giữ raw |
| NFKC-only collision | `COMPATIBILITY_COLLISION` | Không tự hợp nhất; domain review |
| Fullwidth ID trái whitelist | `INVALID_ID_FORMAT` | Đưa vào validation finding/quarantine |
| Unpaired surrogate | `INVALID_TEXT_REPRESENTATION` | Không sinh canonical key |
| U+200B trong free text | `REVIEW_INVISIBLE` nếu policy yêu cầu | Giữ nội dung, review theo domain |
| U+200D trong emoji | `VALID_PRESERVED_FORMATTING` | Không xóa |
| Truncated UTF-8 | `INVALID_ENCODING` | Quarantine raw bytes ref, không thay tùy ý |
| Accent-insensitive name match | `CANDIDATE_ONLY` | Kiểm thêm identity evidence |

**Collision != duplicate customer** và **invalid format != invalid encoding**. Các mã finding nên tách để team xử lý đúng lớp nguyên nhân.

### 14.4. Bất biến kiểm thử quan trọng

\[
NFC(NFC(x))=NFC(x)
\]

\[
\operatorname{isWellFormedUtf16}(x)=false
\Rightarrow \text{no canonical business key}
\]

Với **ID chỉ ASCII**, cần:

```text
Valid identifier:
  "KH-001" => VALID and key "KH-001"

Compatibility-only spelling:
  "ＫＨ－００１" => INVALID_FIELD_FORMAT, not auto-merge
```

Với **free text**, không có bất biến “xóa ký tự vô hình là an toàn”. Hãy kiểm mẫu thực tế của từng script/locale trước khi đưa vào transform.

## 15. Java 17: chương trình chuẩn hóa và audit 20 bản ghi

Chương trình dưới đây dùng **JDK 17** và chỉ thư viện chuẩn. Để dễ tự học, class có thể lưu thành `UnicodeQualityAuditDemo.java` trong **môi trường bài tập riêng**; file đó **không được tạo trong phạm vi nhiệm vụ Worker này**. Chương trình không truy cập database, không ghi tệp, không gọi network và không dùng PII thật.

Nó thực hiện:

1. Dựng 20 chuỗi fixture, gồm biến thể Unicode và một unpaired surrogate.
2. Phân loại **well-formedness** trước khi gọi `Normalizer`.
3. Chuẩn hóa `NFC` trên các chuỗi hợp lệ, giữ raw và profile/state.
4. Đánh dấu `ORDER_ID` fullwidth trái whitelist, và ký tự vô hình cần review trong free text.
5. Nhóm các chuỗi **cùng loại field** có NFC value trùng.
6. Tính các **compatibility-only pairs** có NFKC giống nhưng NFC khác.
7. So `Locale.ROOT` và Turkish locale, selected-space collapse và emoji UTF-16/code-point counts.
8. Kiểm invalid UTF-8 bằng decoder `REPORT`.
9. Assert mọi phép đếm và các cặp điển hình, không làm auto-merge.

### 15.1. Mã Java hoàn chỉnh

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class UnicodeQualityAuditDemo {
    enum Kind {
        PERSON_NAME,
        ORDER_ID,
        LABEL,
        FREE_TEXT,
        SEARCH_TOKEN
    }

    enum State {
        VALID,
        INVALID_TEXT_REPRESENTATION,
        INVALID_ID_FORMAT,
        REVIEW_INVISIBLE
    }

    record Row(
        int id,
        Kind kind,
        String raw
    ) {}

    record Audit(
        Row row,
        State state,
        String nfc,
        String profileVersion
    ) {}

    record CanonKey(
        Kind kind,
        String value
    ) {}

    record Summary(
        int captured,
        int wellFormed,
        int invalidUtf16,
        int invalidIdFormat,
        int reviewInvisible,
        int nfcCollisionGroups,
        int nfkcOnlyPairs
    ) {}

    static final Locale TURKISH =
        Locale.forLanguageTag("tr-TR");
    static final String PROFILE_VERSION =
        "unicode-nfc-field-demo-v1";

    static List<Row> fixture() {
        return List.of(
            new Row(
                1,Kind.PERSON_NAME,"Nguyễn Văn An"
            ),
            new Row(
                2,Kind.PERSON_NAME,
                "Nguye\u0302\u0303n Văn An"
            ),
            new Row(
                3,Kind.PERSON_NAME,"Nguyen Van An"
            ),
            new Row(4,Kind.PERSON_NAME,"Đỗ"),
            new Row(5,Kind.PERSON_NAME,"Do"),
            new Row(6,Kind.ORDER_ID,"KH-001"),
            new Row(7,Kind.ORDER_ID,"ＫＨ－００１"),
            new Row(8,Kind.LABEL,"Café"),
            new Row(9,Kind.LABEL,"Cafe\u0301"),
            new Row(10,Kind.FREE_TEXT,"A\u00A0B"),
            new Row(11,Kind.FREE_TEXT,"A B"),
            new Row(12,Kind.FREE_TEXT,"a\u200Bb"),
            new Row(13,Kind.FREE_TEXT,"ab"),
            new Row(14,Kind.SEARCH_TOKEN,"I"),
            new Row(15,Kind.SEARCH_TOKEN,"ı"),
            new Row(16,Kind.FREE_TEXT,"👩🏽‍💻"),
            new Row(17,Kind.LABEL,"①"),
            new Row(18,Kind.LABEL,"1"),
            // Construct malformed UTF-16 without
            // embedding a lone surrogate in the source.
            new Row(
                19,Kind.FREE_TEXT,
                String.valueOf((char) 0xD800)
            ),
            new Row(20,Kind.FREE_TEXT,"\uFEFFabc")
        );
    }

    static boolean wellFormedUtf16(String s) {
        if (s == null) return false;
        for (int i=0;i<s.length();i++) {
            char ch=s.charAt(i);
            if (Character.isHighSurrogate(ch)) {
                if (i+1>=s.length()
                    || !Character.isLowSurrogate(
                        s.charAt(i+1)
                    )) {
                    return false;
                }
                i++;
            } else if (Character.isLowSurrogate(ch)) {
                return false;
            }
        }
        return true;
    }

    static String nfc(String text) {
        if (!wellFormedUtf16(text)) {
            throw new IllegalArgumentException(
                "Malformed UTF-16 text"
            );
        }
        return Normalizer.normalize(
            text,Normalizer.Form.NFC
        );
    }

    static String nfkc(String text) {
        if (!wellFormedUtf16(text)) {
            throw new IllegalArgumentException(
                "Malformed UTF-16 text"
            );
        }
        return Normalizer.normalize(
            text,Normalizer.Form.NFKC
        );
    }

    static String searchKey(
        String text,Locale locale
    ) {
        // Explicit order and locale; not a
        // substitute for full Unicode case folding.
        String canonical=nfc(text);
        return nfc(canonical.toLowerCase(locale));
    }

    static boolean hasReviewInvisible(String s) {
        return s.codePoints().anyMatch(
            cp -> cp==0x200B || cp==0xFEFF
        );
    }

    static State classify(Row row) {
        if (!wellFormedUtf16(row.raw())) {
            return State.INVALID_TEXT_REPRESENTATION;
        }
        String base=nfc(row.raw());
        if (row.kind()==Kind.ORDER_ID
            && !base.matches("[A-Z0-9-]+")) {
            return State.INVALID_ID_FORMAT;
        }
        if (row.kind()==Kind.FREE_TEXT
            && hasReviewInvisible(base)) {
            return State.REVIEW_INVISIBLE;
        }
        return State.VALID;
    }

    static List<Audit> audit(List<Row> rows) {
        List<Audit> result=new ArrayList<>();
        for (Row row:rows) {
            State state=classify(row);
            String canonical =
                state==State.INVALID_TEXT_REPRESENTATION
                    ? null : nfc(row.raw());
            result.add(new Audit(
                row,state,canonical,PROFILE_VERSION
            ));
        }
        return result;
    }

    static Map<CanonKey,List<Integer>> groupsNfc(
        List<Audit> rows
    ) {
        Map<CanonKey,List<Integer>> groups=
            new HashMap<>();
        for (Audit a:rows) {
            if (a.nfc()==null) continue;
            CanonKey key=new CanonKey(
                a.row().kind(),a.nfc()
            );
            groups.computeIfAbsent(
                key,k->new ArrayList<>()
            ).add(a.row().id());
        }
        return groups;
    }

    static int countNfcCollisionGroups(
        List<Audit> rows
    ) {
        int count=0;
        for (var ids:groupsNfc(rows).values()) {
            if (ids.size()>1) count++;
        }
        return count;
    }

    static int countNfkcOnlyPairs(
        List<Audit> rows
    ) {
        // O(n^2) ONLY for the 20-row test fixture.
        // Never use all-pairs for large production data.
        int count=0;
        for (int i=0;i<rows.size();i++) {
            Audit a=rows.get(i);
            if (a.nfc()==null) continue;
            for (int j=i+1;j<rows.size();j++) {
                Audit b=rows.get(j);
                if (b.nfc()==null
                    || a.row().kind()!=b.row().kind()) {
                    continue;
                }
                if (a.nfc().equals(b.nfc())) {
                    continue; // Already NFC-equivalent.
                }
                if (nfkc(a.nfc()).equals(nfkc(b.nfc()))) {
                    count++;
                }
            }
        }
        return count;
    }

    static String collapseSelectedSpaceSeparators(
        String source
    ) {
        // EXPLICIT OPTIONAL PROFILE:
        // ASCII SPACE/TAB and Unicode category Zs.
        // Do not remove ZWSP/ZWJ/ZWNJ or newlines.
        String text=nfc(source);
        StringBuilder out=new StringBuilder();
        boolean previousSpace=false;
        for (int offset=0;offset<text.length();) {
            int cp=text.codePointAt(offset);
            offset+=Character.charCount(cp);
            boolean chosenSpace =
                cp==' ' || cp=='\t'
                || Character.getType(cp)
                    ==Character.SPACE_SEPARATOR;

            if (chosenSpace) {
                if (out.length()>0 && !previousSpace) {
                    out.append(' ');
                }
                previousSpace=true;
            } else {
                out.appendCodePoint(cp);
                previousSpace=false;
            }
        }
        if (out.length()>0
            && out.charAt(out.length()-1)==' ') {
            out.setLength(out.length()-1);
        }
        return out.toString();
    }

    static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {

        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    }

    static Audit item(
        List<Audit> audits,int wantedId
    ) {
        for (Audit a:audits) {
            if (a.row().id()==wantedId) return a;
        }
        throw new IllegalArgumentException(
            "Unknown fixture ID: "+wantedId
        );
    }

    static void expect(
        String what,Object actual,Object expected
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                what+": expected="+expected
                    +" actual="+actual
            );
        }
    }

    static void require(
        String what,boolean condition
    ) {
        if (!condition) {
            throw new AssertionError(what);
        }
    }

    static Summary summarize(List<Audit> audits) {
        Map<State,Integer> counts =
            new EnumMap<>(State.class);
        for (Audit a:audits) {
            counts.merge(a.state(),1,Integer::sum);
        }
        int invalidUtf16=counts.getOrDefault(
            State.INVALID_TEXT_REPRESENTATION,0
        );
        return new Summary(
            audits.size(),
            audits.size()-invalidUtf16,
            invalidUtf16,
            counts.getOrDefault(
                State.INVALID_ID_FORMAT,0
            ),
            counts.getOrDefault(
                State.REVIEW_INVISIBLE,0
            ),
            countNfcCollisionGroups(audits),
            countNfkcOnlyPairs(audits)
        );
    }

    public static void main(String[] args) {
        List<Audit> audits=audit(fixture());
        Summary s=summarize(audits);

        expect("captured",s.captured(),20);
        expect("well-formed UTF-16",s.wellFormed(),19);
        expect("malformed UTF-16",s.invalidUtf16(),1);
        expect("invalid order ID",s.invalidIdFormat(),1);
        expect("review invisibles",s.reviewInvisible(),2);
        expect("NFC collision groups",s.nfcCollisionGroups(),2);
        expect("NFKC-only pairs",s.nfkcOnlyPairs(),3);

        expect(
            "row 7 strict format",
            item(audits,7).state(),
            State.INVALID_ID_FORMAT
        );
        expect(
            "row 19 no NFC value",
            item(audits,19).nfc(),null
        );

        // Two canonical equivalences.
        expect(
            "Vietnamese composed vs decomposed",
            item(audits,1).nfc(),item(audits,2).nfc()
        );
        expect(
            "Café composed vs decomposed",
            item(audits,8).nfc(),item(audits,9).nfc()
        );
        require(
            "Accentless name is not same NFC",
            !item(audits,1).nfc().equals(
                item(audits,3).nfc()
            )
        );
        require(
            "Đỗ is not Do",
            !item(audits,4).nfc().equals(
                item(audits,5).nfc()
            )
        );

        // Three additional compatibility-only pairs.
        require(
            "fullwidth order ID NFC remains distinct",
            !item(audits,6).nfc().equals(
                item(audits,7).nfc()
            )
        );
        expect(
            "fullwidth order ID NFKC",
            nfkc(item(audits,6).nfc()),
            nfkc(item(audits,7).nfc())
        );
        require(
            "NBSP text NFC remains distinct",
            !item(audits,10).nfc().equals(
                item(audits,11).nfc()
            )
        );
        expect(
            "NBSP text NFKC compatibility",
            nfkc(item(audits,10).nfc()),
            nfkc(item(audits,11).nfc())
        );
        require(
            "circled number NFC distinct",
            !item(audits,17).nfc().equals(
                item(audits,18).nfc()
            )
        );
        expect(
            "circled number NFKC compatibility",
            nfkc(item(audits,17).nfc()),
            nfkc(item(audits,18).nfc())
        );

        // Optional whitespace normalization,
        // NOT applied to raw/free-text baseline.
        expect(
            "NBSP collapses only when explicitly requested",
            collapseSelectedSpaceSeparators(
                item(audits,10).nfc()
            ),
            collapseSelectedSpaceSeparators(
                item(audits,11).nfc()
            )
        );
        require(
            "ZWSP does not collapse",
            !collapseSelectedSpaceSeparators(
                item(audits,12).nfc()
            ).equals(
                collapseSelectedSpaceSeparators(
                    item(audits,13).nfc()
                )
            )
        );

        // Compare locale-dependent search keys.
        require(
            "Turkish I/dotless-i search equivalent",
            searchKey("I",TURKISH).equals(
                searchKey("ı",TURKISH)
            )
        );
        require(
            "ROOT I/dotless-i search distinct",
            !searchKey("I",Locale.ROOT).equals(
                searchKey("ı",Locale.ROOT)
            )
        );
        expect(
            "Turkish capital dotted I lowercases to i",
            searchKey("İ",TURKISH),"i"
        );

        String emoji=item(audits,16).nfc();
        expect("emoji UTF-16 units",emoji.length(),7);
        expect(
            "emoji code points",
            emoji.codePointCount(0,emoji.length()),4
        );

        for (Audit a:audits) {
            if (a.nfc()!=null) {
                require(
                    "NFC idempotent for row "+a.row().id(),
                    nfc(a.nfc()).equals(a.nfc())
                );
            }
        }

        // Strict malformed UTF-8 detection.
        boolean invalidBytesRejected=false;
        try {
            decodeUtf8Strict(new byte[] {
                (byte) 0xC3,(byte) 0x28
            });
        } catch (CharacterCodingException expected) {
            invalidBytesRejected=true;
        }
        require("invalid UTF-8 rejected",invalidBytesRejected);

        Map<CanonKey,List<Integer>> groups =
            groupsNfc(audits);
        List<List<Integer>> collisionIds =
            new ArrayList<>();
        for (var entry:groups.entrySet()) {
            if (entry.getValue().size()>1) {
                collisionIds.add(
                    List.copyOf(entry.getValue())
                );
            }
        }
        collisionIds.sort(
            Comparator.comparingInt(ids->ids.get(0))
        );
        expect(
            "NFC duplicate group IDs",
            collisionIds,
            List.of(List.of(1,2),List.of(8,9))
        );

        System.out.printf(
            Locale.ROOT,
            "captured=%d well_formed=%d "
                + "invalid_utf16=%d invalid_order_id=%d "
                + "review_invisible=%d "
                + "nfc_collision_groups=%d "
                + "nfkc_only_pairs=%d%n",
            s.captured(),s.wellFormed(),s.invalidUtf16(),
            s.invalidIdFormat(),s.reviewInvisible(),
            s.nfcCollisionGroups(),s.nfkcOnlyPairs()
        );
        System.out.println(
            "NFC collision IDs: "+collisionIds
        );
        System.out.println(
            "No identity merge performed. "
                + "Collisions require field-specific policy."
        );
    }
}
```

### 15.2. Kết quả tóm tắt dự kiến

```text
captured=20 well_formed=19
invalid_utf16=1 invalid_order_id=1
review_invisible=2
nfc_collision_groups=2
nfkc_only_pairs=3

NFC collision IDs: [[1, 2], [8, 9]]
No identity merge performed.
Collisions require field-specific policy.
```

**Ý nghĩa các mẫu số:** `well_formed=19` nghĩa là 19 chuỗi có UTF-16 hợp lệ, **không** có nghĩa 19 chuỗi hợp lệ theo tất cả business rules. Row7 vẫn có valid UTF-16 nhưng **invalid ORDER_ID format**. Rows12/20 được gắn `REVIEW_INVISIBLE` theo fixture; không tự xem là bytes sai hoặc phải xóa.

### 15.3. Vì sao phân tích NFKC còn bao gồm row10/11?

`NFKC` không chỉ chuyển fullwidth và số khoanh tròn, mà còn có thể chuẩn hóa `U+00A0 NO-BREAK SPACE` thành `U+0020 SPACE`. Ba pair **mới** so với NFC trong fixture là:

| Pair | Field | Dạng khác nhau trước | Kết quả NFKC |
| --- | --- | --- | --- |
| 6–7 | `ORDER_ID` | ASCII vs fullwidth | `KH-001` |
| 10–11 | `FREE_TEXT` | NBSP vs SPACE | `A B` |
| 17–18 | `LABEL` | ① vs 1 | `1` |

Trong bài học, việc ghi đúng cả ba case là **một test không được bỏ qua**: nếu đo compatibility collisions chỉ bằng cặp fullwidth/số khoanh tròn, ta có thể đánh giá sai ảnh hưởng thay `NFC` thành `NFKC` lên dữ liệu văn bản.

### 15.4. Điều chương trình chưa thực hiện

- Không định danh khách hàng bằng tên hoặc nhãn; **collision chỉ là finding**.
- Không thực thi `Normalizer` trên UTF-16 sai cấu trúc; row19 không có canonical key.
- Không thay raw strings bằng normalized strings trong source capture.
- Không dùng `NFKC` làm business identity key.
- Không tạo dữ liệu cá nhân thật hoặc gửi ra network.
- Không thực hiện grapheme segmentation chuẩn cho mọi ngôn ngữ/emoji.
- Không cung cấp full Unicode case folding hay confusable detection.
- Không dùng all-pairs `O(N^2)` của fixture để xử lý tập lớn.
- Không chứng nhận output của hệ production hay chạy Content QA/refactor.

Trong triển khai thực, các giới hạn này phải được thay bằng **source authority, profile riêng, artifact evidence, security/retention controls, scale architecture và kiểm thử có nhãn độc lập**.

## 16. Đếm code points và phân tích chuỗi mà không phá surrogate pairs

### 16.1. In biểu diễn code points trong một công cụ debug an toàn

```java
import java.util.Locale;

static String codePointsOf(String text) {
    if (!isWellFormedUtf16(text)) {
        return "MALFORMED_UTF16";
    }
    StringBuilder out=new StringBuilder();
    text.codePoints().forEach(cp -> {
        if (out.length()>0) out.append(' ');
        out.append(
            String.format(
                Locale.ROOT,"U+%04X",cp
            )
        );
    });
    return out.toString();
}
```

**Đoạn trên là snippet độc lập về ý tưởng**; `isWellFormedUtf16` đã trình bày ở mục 10 (hoặc thay bằng hàm `wellFormedUtf16` trong chương trình đầy đủ). Nếu viết thành một class độc lập cần định nghĩa/import đúng hàm. Đừng in raw PII cùng dãy code points lên log công khai; chỉ dùng debug trong phạm vi quyền cho phép.

### 16.2. Kiểm từng code point thay vì từng `char`

```java
String emoji="👩🏽‍💻";

for (int offset=0; offset<emoji.length();) {
    int cp=emoji.codePointAt(offset);
    // inspect cp; preserve grapheme semantics
    offset+=Character.charCount(cp);
}
```

`codePointAt` không tự xử lý cấu trúc UTF-16 sai; phải **validate well-formedness** trước. Lặp theo code points còn chưa đảm bảo **không chia giữa grapheme clusters** khi làm truncate/split UI text.

### 16.3. Dùng `Character.getType` có mục tiêu cụ thể

`Character.getType(cp)==Character.NON_SPACING_MARK` nhận diện một nhóm combining marks; `Character.SPACE_SEPARATOR` nhận diện một loại Unicode spaces; `Character.FORMAT` có thể gồm các format/control characters. **Không coi toàn bộ category là phải xóa**. Một chính sách whitelist cho `ORDER_ID` sẽ khác hoàn toàn chính sách cho tên người hoặc văn bản tự do.

## 17. Kiểm toán collisions theo từng trường, không cộng lẫn các loại lỗi

### 17.1. Một cặp có thể xuất hiện ở nhiều phép biến đổi

Rows 1/2 **đã trùng sau NFC**; nếu NFKC cũng trùng thì đó **không phải một compatibility-only pair mới**. Định nghĩa:

```text
NFC_COLLISION:
  same(field_kind, NFC(a)) == same(field_kind, NFC(b))

NFKC_ONLY_COLLISION:
  NFC(a) != NFC(b)
  AND NFKC(a) == NFKC(b)
  AND same field_kind/scope
```

Nhờ tách hai điều kiện, fixture có **2 nhóm NFC** và **3 pair chỉ xuất hiện sau NFKC**, không cộng bừa các số vào “5 duplicated entities”.

### 17.2. Canonical collision khác business duplicate

Rows 1/2 có cùng tên NFC, nhưng trong một bảng khách hàng thực **hai người có thể cùng tên**. Chỉ dùng `canonical_name` làm uniqueness business key có thể tạo FAIL giả và false merge. Với `ORDER_ID`, uniqueness thường nằm ở `(tenant_id,canonical_order_id,source_version_id)` và còn phải có source manifest, retry semantics, content fidelity.

### 17.3. Tỷ lệ cần đúng mẫu số

Trong fixture:

```text
raw strings captured                       = 20
strings well-formed for Unicode NFC         = 19
NFC collision groups                        = 2
NFC collision rows (two pairs)              = 4
extra rows within NFC groups               = 2
NFKC-only pair comparisons                  = 3
invalid UTF-16 rows                         = 1
invalid strict order-ID format rows         = 1
review-invisible rows                       = 2
```

Nếu muốn tính **NFC extra-row share** trong những chuỗi well-formed của fixture:

\[
\frac{2}{19}\times100\%\approx10{,}53\%.
\]

**Nhưng không gọi 10,53% là “tỷ lệ bản ghi khách hàng trùng”**: mẫu số gồm nhiều field kinds và chỉ là demo quan sát canonical-value multiplicity.

## 18. Tích hợp Java normalizer với PostgreSQL mà không lẫn collation

### 18.1. Java String equality không được suy là mọi database collation đều giống

Trong Java, `String.equals` so nội dung chuỗi theo UTF-16 code units. Trong SQL, phép so sánh text, sắp xếp, unique indexes và điều kiện bằng nhau có thể bị ảnh hưởng bởi **database collation, ICU/OS provider, deterministic/nondeterministic settings và database version**. Đừng giả định:

```text
Java.equals(nfc(a), nfc(b))
  == every SQL text equality/collation comparator
```

Nếu business identity yêu cầu **so canonical bytes chính xác**, cần một hợp đồng cụ thể về **UTF-8, form NFC, case policy, collation/comparator và key version**, với kiểm thử liên hệ hai tầng. Một collation accent-insensitive có thể coi nhiều chuỗi khác nhau là bằng nhau ngoài NFC; điều đó có thể phù hợp với **search**, nhưng nguy hiểm cho **exact source key**.

### 18.2. Lược đồ audit lưu raw-reference và canonical output có phiên bản

```sql
CREATE TABLE dq_unicode_normalization_audit (
    normalization_run_id TEXT NOT NULL,
    source_row_ref       TEXT NOT NULL,
    tenant_id            TEXT NOT NULL,
    field_kind           TEXT NOT NULL,
    raw_secure_ref       TEXT NOT NULL,
    canonical_nfc        TEXT,
    optional_search_key  TEXT,
    profile_version      TEXT NOT NULL,
    java_runtime_version TEXT NOT NULL,
    source_encoding      TEXT NOT NULL,
    validation_state     TEXT NOT NULL
        CHECK (validation_state IN (
            'VALID',
            'INVALID_ENCODING',
            'INVALID_TEXT_REPRESENTATION',
            'INVALID_ID_FORMAT',
            'REVIEW_INVISIBLE',
            'EVALUATION_ERROR'
        )),
    evaluated_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        normalization_run_id,source_row_ref,field_kind
    ),
    CHECK (
        validation_state NOT IN (
            'INVALID_ENCODING',
            'INVALID_TEXT_REPRESENTATION'
        )
        OR canonical_nfc IS NULL
    )
);
```

**Tại sao không lưu byte sai vào cột `TEXT`?** PostgreSQL text theo encoding database không phải kho raw arbitrary bytes; malformed UTF-8 hoặc unpaired UTF-16 không nên bị chuyển thành một chuỗi giả để lưu. Giữ **raw byte/object refs có quyền** tại vùng quarantine, và metadata lỗi trong audit table. `raw_secure_ref` chỉ là **locator có kiểm soát**, không phải URL tải công khai.

### 18.3. Khi Java đã phát canonical text, SQL thống kê collisions theo scope

```sql
SELECT
    normalization_run_id,
    tenant_id,field_kind,profile_version,
    canonical_nfc,
    COUNT(*) AS source_value_n,
    COUNT(*)-1 AS extra_value_rows
FROM dq_unicode_normalization_audit
WHERE validation_state IN (
        'VALID','INVALID_ID_FORMAT','REVIEW_INVISIBLE'
    )
  AND canonical_nfc IS NOT NULL
GROUP BY
    normalization_run_id,
    tenant_id,field_kind,profile_version,
    canonical_nfc
HAVING COUNT(*)>1
ORDER BY tenant_id,field_kind;
```

**Truy vấn đếm canonical-value collisions, không xác định duplicate customer.** Nó còn có thể tính trên **invalid ID-format rows để profiling**; nếu kiểm **release-grade identifier uniqueness**, phải giới hạn `field_kind='ORDER_ID' AND validation_state='VALID'` và đối chiếu expected manifest/source version. Kết quả SQL có thể khác theo **collation**: pin comparator hoặc sử dụng comparison key bytes/đặc tả tương ứng trước khi coi là exact.

### 18.4. Tránh trộn profiles trong cùng group

```sql
-- WRONG: không phân biệt field kind/normalization version.
SELECT canonical_nfc,COUNT(*)
FROM dq_unicode_normalization_audit
GROUP BY canonical_nfc
HAVING COUNT(*)>1;
```

Query trên có thể gộp mã đơn hàng của một tenant với nhãn sản phẩm của tenant khác, hoặc gộp output từ **hai normalization versions khác semantics**. Khi phân tích data quality, nhóm phải dựa trên **tenant/dataset/field/profile/source snapshot**, không chỉ text value.

### 18.5. Canonical bytes để đối soát với hệ không cùng collation

Nếu cần kiểm **đúng bytes UTF-8 đã chuẩn hóa** trong SQL, có thể dùng chức năng chuyển mã khi encoding nguồn/DB đã được xác nhận:

```sql
-- PostgreSQL example: inspect UTF-8 byte representation
-- of already-validated canonical text.
SELECT
    source_row_ref,
    encode(
        convert_to(canonical_nfc,'UTF8'),'hex'
    ) AS canonical_utf8_hex
FROM dq_unicode_normalization_audit
WHERE canonical_nfc IS NOT NULL
  AND profile_version='unicode-nfc-field-demo-v1';
```

Đây là **phép biểu diễn bytes**, không phải một phương pháp tự kiểm source authority. Nếu hệ lưu normalized bytes/hashes để đối chiếu, cần **digest algorithm, locale/profile version và source refs**. SHA-256 hay encoding hex **không có nghĩa** “giá trị đó không nhạy cảm” hoặc “hai người đó là một”.

## 19. Thiết kế bản ghi evidence và kết quả kiểm

### 19.1. Evidence envelope

Một phép kiểm normalization cần đủ metadata để tái lập:

```text
evaluation_run_id,tenant_id,dataset_id,source_record_id
source_file/object/version and byte-range reference
source_encoding and strict-decode decision
field_kind,raw_secure_ref
normalizer_form and profile_version
java_runtime_build, Unicode data version if available
locale language tag and case operation
whitespace/visible-control policy
canonical output secure reference or bounded digest
input validation state and reason code
collision candidate group and membership
rule_id,rule_version,evaluator_build
as_of/source snapshot/manifest version
approval/review status and downstream decision
```

**Không tự tạo một metadata value “Unicode vX.Y” nếu JDK không cung cấp nó có thẩm quyền.** Khi không có trường thông báo chính xác Unicode data version, pin **JDK vendor/build, normalizer library build, test corpus và hash của rule spec**, rồi ghi unknown nếu cần.

### 19.2. Versioned transformation lineage

```mermaid
flowchart TD
    A["Source bytes + encoding contract"] --> B["Strict decoder v1"]
    B --> C["Raw text + source record version"]
    C --> D["NFC profile v1"]
    D --> E["Display/store canonical text"]
    D --> F["Search feature policy v1"]
    F --> G["Candidate retrieval only"]
    D --> H["Exact identifier validation"]
    H --> I["Authoritative key and uniqueness audit"]
    A --> J["Immutable raw evidence ref"]
    B --> K["Failure/unknown evidence"]
    I --> L["DQ gate + versioned publication"]
    G --> L
    J --> L
    K --> L
```

Không dùng một search feature làm **identity source** chỉ vì nó có tên giống `normalized_text`. `raw_text` và `nfc_value` là hai representations khác nhau của cùng source observation; **validation_state** lại là một phán quyết riêng.

### 19.3. Mỗi transform có thể có nhiều output attributes

| Thuộc tính | Vai trò |
| --- | --- |
| `raw_secure_ref` | Truy vết lại bytes gốc theo quyền/retention |
| `text_nfc` | Representation chuẩn tắc, giữ dấu và nhiều format chars |
| `search_key` | Feature case/compatibility/punctuation policy riêng |
| `business_key` | Khóa nghiệp vụ đã xác minh từ source-authority |
| `validation_state` | VALID/INVALID/REVIEW/UNKNOWN theo rule |
| `collision_group_id` | Nhóm technical candidate sau transform |
| `resolution_state` | Giải quyết business identity hoặc pending |
| `profile_version` | Reproducibility/rollback/migration |

Đừng diễn giải một `collision_group_id` thành **ID thực thể đã merge**.

## 20. Chất lượng dữ liệu: kết nối normalization với sáu chiều DQ

### 20.1. Độ đầy đủ (completeness)

Giả sử manifest có 10.000 source customer IDs nhưng chỉ 9.900 records được strict-decode và normalized. `COUNT(DISTINCT nfc_name)` trên 9.900 records có thể đẹp nhưng không chứng minh đã xử lý 100% nguồn. Cần:

```text
expected source partitions/files/rows
observed/captured rows
strict-decode success/failure rows
canonicalization success/failure rows
distinct source identity coverage
replay/backfill window and cutoff
```

**Một pipeline bỏ qua invalid strings không được báo “mọi hàng đều NFC hợp lệ”** khi thực chất đã loại 100 dòng trước kiểm.

### 20.2. Độ hợp lệ (validity)

`Normalizer.normalize` trả một chuỗi NFC chưa đủ kết luận `ORDER_ID` hợp lệ. Sau NFC vẫn có thể chứa fullwidth, U+200B hoặc ký tự trái whitelist. Validity cần kiểm:

```text
well-formedness -> normalization -> field format/domain
-> allowed chars/script -> source-authority constraints
```

Đặc biệt với mã định danh có format strict, không dùng `NFKC` để “chữa” fullwidth input mà không có validation finding.

### 20.3. Độ chính xác (accuracy)

Một tên được NFC vẫn có thể **bị gõ sai**, một email được lowercase vẫn có thể không thuộc khách hàng. Accuracy cần authoritative reference/verification và provenance. Name accent folding chỉ hỗ trợ candidate matching, không xác nhận identity.

### 20.4. Độ nhất quán (consistency)

Java service A dùng `NFC + Locale.ROOT`, Java service B dùng `NFKC + Turkish default`. Hai services có thể khác canonical keys dù cùng raw input. Theo dõi:

- JDK/vendor/version/locale rule.
- Profile version và normalization order.
- Collision counts theo mỗi version.
- Data product/tenant/field-specific exceptions.
- Golden test corpus across Java/SQL/search indexes.

Khi hai hệ không còn dùng cùng semantics, kết luận DQ cần ghi **CONSISTENCY_POLICY_DRIFT**, không tự chọn bên nào đúng từ số lượng output.

### 20.5. Tính duy nhất (uniqueness)

NFC có thể thống nhất raw variants để kiểm unique đúng. Nhưng **tên người không là unique business key**; email có thể dùng chung và tái cấp phát; số điện thoại có thể chuyển chủ. `NFKC` mở rộng tập equivalences, nên cần đo **new collisions** trước rollout.

### 20.6. Tính kịp thời (timeliness)

Nếu normalizer v2 mất nhiều giờ backfill 500 triệu records và search index vẫn ở v1, các sự kiện mới có thể tìm không khớp records cũ. Cần staged migration, dual-write/dual-read nếu policy cho phép, **cutover watermark và đồng bộ source/consumer versions**. Thời gian hoàn thành normalization chưa tự là dữ liệu **fresh enough** nếu producer events đến trễ.

## 21. Security và quyền riêng tư: chuẩn hóa không thay authorization

### 21.1. Unicode confusable attacks

NFC/NFKC không phải tường chắn đầy đủ trước homoglyph, mixed-script spoofing hoặc bidirectional text attacks. Với identifiers bảo mật, policy có thể gồm **allowed scripts, reserved names, confusable checks, bidi restrictions, challenge/review flow**, và cần thông báo đúng context. Không chặn toàn bộ tên quốc tế hợp pháp vì một regex ASCII áp sai domain.

### 21.2. Không giải quyết injection bằng normalization

Một string được NFC/NFKC vẫn có thể chứa nội dung gây **SQL injection, XSS, command injection hoặc path traversal** khi dùng trong sink không an toàn. Cần **parameterized SQL, output encoding đúng context, path validation và access controls**; normalizer không thay các biện pháp đó.

### 21.3. Bảo vệ raw và canonical cùng nhau

Canonical representation vẫn có thể là **PII**. Một `search_key` bỏ dấu/case càng dễ bị liên kết ngược với tên thật. Cần:

- Data classification và purpose limitation.
- Giới hạn quyền đọc raw/normalized/search features.
- Encryption và secret management khi tokenization.
- Retention/expiry phù hợp cho **cả raw, canonical, index, cached copies và export**.
- Không dùng raw names/emails/phone làm metrics labels.
- Audit việc đọc/export/merge theo tenant và legitimate purpose.

Hash một email không khóa không tự làm dữ liệu **anonymous**; từ điển email/phone có thể bị đoán, và keyed tokens cũng có thể giữ khả năng liên kết.

### 21.4. Không ghi PII vào exception logs

Khi gặp invalid UTF-8/UTF-16, log nên có:

```text
error_code=INVALID_TEXT_REPRESENTATION
source_record_ref=restricted:id
field_kind=PERSON_NAME
source_object_version=...
profile_version=...
byte_offset_or_code_unit_offset=... if available
review_owner=...
```

Không in `raw_value` hoặc raw bytes ra hệ monitoring rộng rãi, kể cả khi mục đích là debug. Có thể dùng synthetic reproduction, restricted viewer hoặc limited evidence refs để xử lý.

### 21.5. Tránh Unicode “text bombs” và unbounded transforms

Nếu nhận input tự do, cần giới hạn **bytes/source record, code points, normalization output size, regex complexity, memory/CPU budgets, repeated combining sequences** theo hợp đồng. Một số transforms có thể tạo nhiều code points hơn và tiêu thụ memory lớn. Khi vượt budget, báo **TOO_LARGE/UNASSESSED/ERROR** có evidence, không chỉ cắt chuỗi ở giữa surrogate/grapheme rồi dùng làm key chính thức.

## 22. Hiệu năng và quy mô: normalize theo dòng mà vẫn giữ đúng phạm vi

### 22.1. Chi phí nào thường phát sinh?

Với \(N\) records và chiều dài mỗi giá trị \(L_i\), việc canonicalize từng chuỗi thường có chi phí phụ thuộc tổng số **code units/code points và transformations** phải xử lý. Nhưng thực tế cần đo thêm:

- Byte decoding, validation và normalization allocations.
- String copy, hash/index, object overhead và garbage collection.
- Nhiều phiên bản features (NFC/NFKC/case variants) trên cùng raw value.
- Bản ghi nhiều combining marks, emoji và text dài.
- I/O đọc object files, serialization, network shuffle và sink writes.
- Skew khi một normalized key xuất hiện triệu lần trong nhóm uniqueness.

Không khẳng định `Normalizer` chạy \(O(1)\) chỉ vì Java API là một lệnh. Tối ưu CPU có thể không giúp nếu pipeline bị chi phối bởi I/O, network hoặc index write amplification.

### 22.2. Tránh lưu toàn bộ source strings trong RAM

Chương trình 20 rows dùng `List<Row>`, `Map<Key,List<Integer>>` và all-pairs để dễ học. Với hàng trăm triệu records, cần:

```text
source streaming / bounded batch
  -> strict byte decode
  -> well-formedness + field policy
  -> normalized output/event with version
  -> partition by (tenant,field,profile,key)
  -> scalable exact group audit or index lookup
  -> bounded evidence samples + full restricted refs
  -> quality verdict and checkpoint
```

Đếm compatibility-only collisions trên toàn bộ dân số bằng **all-pairs \(O(N^2)\)** là không thực tế. Có thể **group theo NFKC value**, so distinct NFC values trong mỗi group, rồi đo collision candidates; vẫn phải phân biệt exact NFC vs NFKC-only và giới hạn hot groups.

### 22.3. Chỉ mục phụ thuộc profile version

Một index on `(tenant_id,canonical_value)` có thể đang chứa dữ liệu theo NFC v1. Khi nguồn đổi sang NFKC, nhiều keys đã tách rời có thể **trở thành một**, làm unique index fail hoặc hiện duplicate groups mới. Không update index in-place một cách vô kiểm soát; cần:

1. Tính số khóa thay đổi, newly-colliding groups và affected records.
2. Đo tác động lên join/survivorship/reporting và ownership.
3. Xây index/cột mới theo **profile_version mới**.
4. Dual-run old/new trên snapshot cố định.
5. Chỉ switch consumers khi tests và approvals đạt.
6. Giữ rollback/old version trong thời hạn chính sách.

### 22.4. Bộ đệm normalization cần được giới hạn

Nếu một consumer giữ cả raw string, NFD, NFC, NFKC, lowercase variants và accent-folded version cho mọi row, memory có thể tăng đáng kể. Chỉ materialize **features thực sự dùng**, có lifecycle/retention; với debug, ưu tiên short-lived secured evidence refs.

### 22.5. Tránh regex mơ hồ và catastrophic backtracking

Normalization không thay validation pattern design. Các regex phức tạp áp trên text dài có thể gây độ trễ bất thường. Nên kiểm **input size, regex semantics, time/memory limits**; đối với mã định danh strict, whitelist đơn giản `[A-Z0-9-]+` có thể đủ nếu đã được business contract phê duyệt.

## 23. Điều chỉnh Locale và Unicode version ở quy mô nhiều JVM

### 23.1. Không dựa vào default Locale

Nhiều worker JVM ở nhiều region/container có thể có default locale khác nhau. Cùng source text `I` có thể lowercase khác khi dùng `toLowerCase()` không truyền Locale. Một quy tắc search stable nên pin:

```text
Locale.ROOT (nếu domain language-neutral) hoặc BCP47 tag
case transform semantics
normalization before/after case conversion
JDK vendor and build
Unicode/CLDR data source version when authoritative
profile/rule version
```

Ngay cả hai môi trường cùng Java major version cũng có thể cập nhật data tables qua JDK release/patch. Không cho rằng mọi trường hợp Unicode edge đều bất biến nếu runtime đổi.

### 23.2. Golden corpus phải phủ những locale khó

Một tập test tối thiểu nên gồm:

| Nhóm | Ví dụ | Điều cần giữ đúng |
| --- | --- | --- |
| Vietnamese | `Nguyễn` composed/decomposed | NFC canonical equivalent |
| Vietnamese Đ | `Đỗ` vs `Do` | Không false merge |
| Turkish | `I,İ,i,ı` | Locale-case behavior |
| German | `Straße` vs `STRASSE` | Không giả lowercase=full casefold |
| Greek | Sigma variants khi có contextual casing | Verify spec/runtime, tránh rule viết tay |
| East Asian | Fullwidth vs ASCII | NFKC-only collision được đo |
| Emoji | ZWJ, skin tone, variation selector | Không loại format chars đại trà |
| Unicode spaces | NBSP, NNBSP, U+3000, ZWSP | Phân loại đúng space vs format |
| Bad encoding | Truncated UTF-8, lone surrogate | Reject/report chứ không silent replace |

**Không chỉ test tiếng Anh ASCII**: pipeline có thể có tỷ lệ PASS gần 100% trên ASCII mà gây sai hẳn khi người dùng nhập tiếng Việt hoặc tên quốc tế.

### 23.3. Profile đúng cho tìm kiếm không đồng nghĩa đúng cho auth

Một UI search theo tiếng Thổ Nhĩ Kỳ có thể muốn locale-specific casing. Một username global có thể cần **identifier security policy khác**. Nếu hai tầng cùng dùng `search_key` để authorize user access, sự thay đổi Locale có thể ảnh hưởng quyền. **Identity/authentication keys phải có chính sách chặt hơn search features**, được kiểm bởi security review.

### 23.4. Tránh default-locale mutation toàn process

```java
// Risky in server applications: affects other code.
Locale.setDefault(
    Locale.forLanguageTag("tr-TR")
);
```

Không dùng thay đổi global này chỉ để xử lý một trường tiếng Thổ Nhĩ Kỳ. Prefer truyền locale tường minh vào hàm transform, không để request của một tenant thay state toàn JVM.

## 24. Thay đổi normalization policy: đo collision trước khi triển khai

### 24.1. Từ NFC v1 sang NFKC v2 có thể là schema migration

Đổi:

```text
old: NFC + strict ID validation
new: NFKC + selected whitespace collapse
```

có thể làm `KH-001` trùng `ＫＨ－００１` hoặc `A NBSP B` trùng `A SPACE B`. Nếu key đó dùng làm unique business identifier, hậu quả có thể gồm:

- Unique constraint violation khi backfill.
- Hai entities gộp nhầm.
- Các rows trước đây invalid bị “chữa” mà chưa có source approval.
- Cache/index cũ và mới cho kết quả search/join khác.
- Reports lịch sử bị đổi số distinct keys.

Không được gọi thay profile là “chỉ thay code formatting”; nó là **thay đổi nghĩa của quan hệ tương đương**.

### 24.2. Checklist trước migration

1. Business owner xác nhận **field scope** nào được phép compatibility folding.
2. Pin source snapshot, encoding, old/new profile và Java runtime build.
3. Dry-run cả hai policies, lưu `old_nfc` và `new_nfkc` có quyền.
4. Đo **same-key, changed-key, newly-colliding, now-invalid, now-valid, inconclusive** theo tenant/field.
5. Kiểm các cặp mới va chạm bằng authoritative identifier/source context.
6. Phân loại impacts: search-only, uniqueness constraint, entity matching, authorization key, reporting.
7. Chuẩn bị schema/index migration, dual read/write và mốc chuyển đổi.
8. Thiết kế replay/reconciliation có idempotency, downstream invalidation và rollback.
9. Có approval/version/effective-time và alert khi drift tăng sau rollout.

### 24.3. Không tự “sửa” raw source trong backfill

Chương trình migration có thể tạo `canonical_v2` trong một dataset mới, nhưng không overwrite raw source strings để mất evidence. Nếu producer phải sửa dữ liệu gốc, correction nên có **new source event/version và căn cứ**, không đơn thuần vì normalizer kết luận khác nhau.

### 24.4. Khi thay locale

Thay `Locale.ROOT` thành `Locale.forLanguageTag("tr-TR")` với search keys có thể gộp `I` và `ı`. Điều đó có thể hợp lý cho search tiếng Thổ Nhĩ Kỳ, nhưng trong **mã đơn hàng toàn cầu** hoặc username auth có thể là thay đổi nguy hiểm. Cần test liệu **authorized profiles** có được phép thay vào chỗ đó không; không áp locale mới cho toàn tenant không liên quan.

## 25. Giám sát normalization drift

### 25.1. Các chỉ số phải có grain và scope

| Metric | Grain/đơn vị | Ý nghĩa |
| --- | --- | --- |
| `unicode_raw_rows_n` | Source records/fields | Mẫu số raw có manifest |
| `unicode_decode_failures_n` | Raw byte records | Lỗi UTF-8/encoding |
| `unicode_utf16_malformed_n` | Java String fields | Lone surrogate và cấu trúc sai |
| `unicode_field_invalid_n` | Field/validation rule | Mã sai whitelist/format |
| `unicode_nfc_changed_n` | Fields | Input khác output sau NFC |
| `unicode_nfc_equivalent_group_n` | Canonical values per field | Nhiều raw forms cùng NFC |
| `unicode_nfkc_only_collision_pair_n` | Candidate pairs in frame | Va chạm phát sinh thêm ở compatibility |
| `unicode_invisible_review_n` | Fields | Ký tự được policy gắn review |
| `unicode_norm_output_growth_ratio` | Input/output bytes or code points | Expansion/memory budget |
| `unicode_profile_mismatch_n` | Evaluated comparisons | Hệ dùng profile không cùng version |
| `unicode_unknown_locale_n` | Records | Locale missing/unsupported |
| `unicode_rule_coverage_pct` | Expected fields/rules | Độ phủ kiểm tra thực tế |
| `unicode_evaluation_latency_p95` | Runs/partitions | Tail latency |
| `unicode_hot_collision_group_max` | Values/group | Skew khi tạo index/duplicate audit |
| `unicode_monitor_freshness_seconds` | Collector heartbeat | Monitor còn hoạt động không |

**Không** dùng raw strings, customer names, phone hoặc emails làm metrics labels. Các giá trị **row-level** cần restricted evidence refs; các aggregates theo tenant/locale có thể cần small-cell privacy suppression.

### 25.2. Mẫu số trong fixture

```text
20 captured
19 well-formed UTF-16
 1 malformed UTF-16
 1 invalid strict ORDER_ID format (well-formed text)
 2 review-invisible (well-formed text)
 2 NFC collision groups, 4 rows affected
 3 NFKC-only candidate pairs
```

`invalid order ID` và `review invisible` nằm trong 19 well-formed strings; không cộng 19+1+2+2 thành tổng raw rows. `2 NFC groups` và `3 NFKC-only pairs` là **hai grains khác nhau**, không được dùng chung mẫu số như một “tỷ lệ trùng khách hàng”.

### 25.3. Tín hiệu đặc biệt cần alert

- Đột ngột tăng tỷ lệ `INVALID_ENCODING` sau cập nhật exporter.
- Tăng `NFKC-only collisions` ở trường `ORDER_ID` sau rollout normalization v2.
- `Locale.ROOT`/`tr-TR` output drift giữa hai workers có cùng profile_version.
- Số lượng `U+200B` hoặc `U+FEFF` trong identifiers tăng sau integration mới.
- Unicode normalization output growth đột biến gây queue backlog/memory pressure.
- Số record bị chuyển từ INVALID sang VALID nhờ compatibility folding mà **chưa có business approval**.
- Chỉ số 0 errors khi collector **stale** hoặc ingestion source files chưa hoàn tất.

### 25.4. Không biến kết quả approximate thành release-grade

Trên dữ liệu lớn, có thể dùng sample hoặc sketch để **ước lượng** số distinct canonical keys và tìm hotspots. Nhưng critical uniqueness gate trên mã đơn hàng phải có **exact check hoặc UNASSESSED** nếu không có đủ nguồn; một estimated count gần raw count không chứng minh không có collision. Candidate grouping theo `NFKC` chỉ là **tập cần kiểm**.

## 26. Runbook điều tra lỗi Unicode trong pipeline

### 26.1. Khi hai bản ghi nhìn giống nhưng join không khớp

1. Chốt tenant/field/source record versions và query snapshot.
2. So sánh code points/UTF-8 bytes qua tool debug có quyền, không log raw PII.
3. Kiểm mỗi bên có cùng encoding, NFC/NFKC, case/locale và whitespace profile.
4. Phân loại **canonical equivalent**, **compatibility-only**, **confusable** hay **truly different values**.
5. Nếu là canonical equivalent được phép, tạo finding/proposed canonical key với version.
6. Nếu là business identity, kiểm **authoritative ID** trước merge hoặc publish.
7. Reconcile expected/actual keys và báo downstream impact.

### 26.2. Khi xuất hiện nhiều duplicate keys sau migration

```text
Incident: NORMALIZATION_NEW_COLLISIONS
Old policy: NFC v1
New policy: NFKC v2
Affected: by tenant/field/profile
Input: pinned source snapshot + runtime build
Evidence: old/new keys, raw variants refs
Unknown: whether pairs are same business entity
Decision: withhold sensitive identifier merges
Owner: data product steward + DQ rule owner
```

Hành động phải tách **technical equivalence** với **source-authority correction**. Nếu NFKC làm hai IDs khác nhau thành một, không xóa bản ghi phía sau vì unique constraint; cần giữ conflict evidence và approval.

### 26.3. Khi mã có U+200B hoặc BOM

1. Xác định vị trí code point: đầu field, giữa field hay đầu file stream.
2. Xem encoding/producer/parser: U+FEFF có phải BOM được xử lý sai thành nội dung không?
3. Áp allowed repertoire theo field: `ORDER_ID` strict có thể FAIL; free text có thể chỉ REVIEW.
4. Không xóa mọi invisible chars toàn dataset mà không đánh giá ZWJ/ZWNJ/variation selectors.
5. Sửa nguyên nhân ở producer/parser và bổ sung regression corpus.

### 26.4. Khi default Locale gây khác key ở hai môi trường

1. Pin JVM vendor/build, default locale, explicit locale options, input string code points.
2. Reproduce `I/İ/i/ı` và các corpus ảnh hưởng.
3. Tách **search semantics** và **business key semantics**.
4. Đổi API sang explicit locale theo approved profile, không `Locale.setDefault` toàn JVM.
5. Recompute affected keys, indexes, join outcomes và alerts với rollout version.
6. Không rewrite lịch sử không có publication/restatement policy.

### 26.5. Khi invalid UTF-8 bị thay bằng U+FFFD

Nếu một thư viện decode trước đó đã dùng replacement:

- Không giả định `U+FFFD` chính là ký tự người dùng nhập.
- Truy lại raw bytes/source object version nếu còn trong retention.
- Kiểm decoder mode/producer encoding declaration.
- Reprocess với strict `REPORT`, ghi errors có evidence byte offsets.
- Đo số reports/keys bị ảnh hưởng; yêu cầu producer correction khi cần.

Nếu raw bytes **không còn**, phải báo **CANNOT_RECONSTRUCT_SOURCE**, không phát biểu có thể tái lập đầy đủ.

### 26.6. Khi canonicalizer chạy chậm hoặc hết RAM

Kiểm raw byte/field size distributions, source batch completeness, regex complexity, Unicode expansion ratio, allocations, heap/GC, hot normalized keys, caches và sink I/O. Giới hạn input hợp lý theo field contract, stream/partition, dùng bounded evidence và idempotent retry. **Đừng tự cắt mất nửa surrogate pair hoặc tạo truncated identity key** chỉ để đáp ứng latency.

## 27. Locale, Collator và ba loại phép so sánh khác nhau

### 27.1. So đúng bytes, canonical Unicode hay ngôn ngữ tự nhiên?

| Phép so | Dùng cho | Ngữ nghĩa |
| --- | --- | --- |
| `String.equals` trên raw | Byte/text evidence sau decode, so chính xác code units | Không gộp composed/decomposed |
| `String.equals` trên NFC | Canonical-equivalent representation trong cùng profile | Không tự ignore case/compatibility |
| `String.equals` trên NFKC | Compatibility-equivalent feature | Có thể gộp ký hiệu khác semantics |
| `toLowerCase(Locale.ROOT)` rồi so | Một số case-insensitive technical search keys | Không là full Unicode case folding |
| `Collator.compare` theo Locale | Sắp thứ tự/so sánh văn bản theo ngôn ngữ | Có thể không trùng exact identifier equality |
| Authoritative business ID | Định danh khách hàng/đơn hàng thật | Cần nguồn, scope, version và chứng cứ nghiệp vụ |

Không thay **exact primary key comparator** bằng collation “gần đúng” chỉ vì nó trả kết quả người dùng thấy tự nhiên. Ngược lại, hiển thị danh sách tên cho người dùng có thể cần **Collator** thay vì sort theo UTF-16 code units.

### 27.2. Java `Collator` giúp so văn bản theo ngôn ngữ

```java
import java.text.Collator;
import java.util.Locale;

Locale vietnamese=Locale.forLanguageTag("vi-VN");
Collator col=Collator.getInstance(vietnamese);

col.setStrength(Collator.SECONDARY);
col.setDecomposition(
    Collator.CANONICAL_DECOMPOSITION
);

int order=col.compare("Nguyễn","Nguyen");
// The ordering depends on the collator's rules/data.
// Do not treat compare()==0 as verified same person.
```

Các mức `PRIMARY/SECONDARY/TERTIARY` biểu thị độ nhạy so sánh theo collation rules; điều gì được coi là khác nhau phụ thuộc Locale và implementation. **Đừng tuyên kết quả cụ thể của `compare` với một ngôn ngữ nếu chưa kiểm golden corpus trong JDK thực tế**. Java `Collator` không thay source-of-truth cho identity.

### 27.3. Chọn comparator đúng mục đích

Ví dụ:

```text
Security username:
  exact allowed-character profile + identity authority

Order ID:
  strict format + approved normalization + exact key

Customer display list:
  locale-aware collation for sorting

Customer search:
  one or more versioned case/compatibility features

Entity matching:
  candidates + independent verification, not name-only merge
```

Một app có thể dùng **nhiều comparators cho cùng raw value** nhưng không có nghĩa chúng có cùng quyền xác định uniqueness.

### 27.4. `Collation equality` và `canonical equality` là hai ranh giới

Nếu database dùng collation accent-insensitive để tạo unique index, hai text khác NFC có thể bị coi là trùng, tùy cấu hình. Nếu Java dùng `equals(nfc(a),nfc(b))` thì kết quả có thể khác. Cần thiết kế một **cross-language conformance suite** và dùng canonical comparison contract nhất quán; không thay comparator SQL hoặc Java mà thiếu migration test.

## 28. Chiến lược kiểm thử đủ tin cậy cho Normalizer/Locale

### 28.1. Golden corpus phải có expected results độc lập

Một bộ test tốt gồm:

1. Giá trị **bình thường/clean**, không chỉ data lỗi.
2. Các cặp canonical equivalent như Café, Nguyễn composed/decomposed.
3. Compatibility collisions như fullwidth, NBSP, circled number.
4. Hard negatives: Đỗ/Do, distinct IDs, shared names.
5. Locale-sensitive Turkish I, German ß và một số script khác.
6. Zero-width, BOM, ZWJ, variation selectors, combining marks.
7. Malformed UTF-8 và UTF-16, NULL, empty/blank strings.
8. Chuỗi rất dài, repeated combining marks, normalization expansion.
9. Cross-tenant/field/version/snapshot group boundaries.
10. Ingestion replay, index rebuild, JDK upgrade và profile migration.

**Expected output không nên được tạo bằng cách gọi chính thuật toán cần test rồi ghi lại như oracle**, vì một bug ở normalizer sẽ được nhân vào expected values. Dùng **Unicode specifications, independently reviewed examples, source contracts và business labels** được phê duyệt.

### 28.2. Property-based invariants

```text
For well-formed x:
  NFC(NFC(x)) == NFC(x)
  NFKC(NFKC(x)) == NFKC(x)

For malformed UTF-16 x:
  no release-grade canonical key

For strict ORDER_ID:
  canonical conforms to whitelist
  invalid fullwidth remains finding, not silent fix

For arbitrary field partitions:
  no cross-field or cross-tenant collision grouping

For versioned policy:
  same input + same runtime/profile/snapshot
  -> same canonical result and reason code

For security:
  no automatic entity merge from name/search key
```

**Idempotence không đồng nghĩa losslessness.** `NFKC(NFKC(x))=NFKC(x)` có thể đúng dù `①` đã trở thành `1` và không thể khôi phục biểu diễn ban đầu từ normalized output.

### 28.3. Metamorphic tests không phải mô phỏng giả equivalence

Ví dụ **trước/sau thêm một combining mark hợp lệ** có thể thay output theo cách đã biết; test phải kiểm **code points và form**. Đảo thứ tự source rows không được đổi collision group membership nếu cùng snapshot/profile. Nhưng **đổi field_kind** từ `SEARCH_TOKEN` sang `ORDER_ID` **được phép đổi validation outcome**; test không nên ép hai fields dùng cùng quy tắc.

### 28.4. Test strict decoder và normalizer tách riêng

Một pipeline chỉ kiểm `String` đã decode không thể chứng minh producer **không gửi malformed bytes**, vì bước decode có thể đã replacement. Cần test decoder với input bytes lỗi, kiểm exception/failed state và retention refs; sau đó test normalizer trên **well-formed strings**.

### 28.5. Kiểm thử performance phải giữ correctness coverage

So v1/v2 trên **cùng source snapshot/expected frame**:

```text
equal captured input rows and byte lengths
equal strict-decoder coverage
same or explained validation findings
changed canonical keys counted and versioned
new collisions reviewed
field-specific positive/negative golden cases
throughput/CPU/memory/GC/latency measurements
JDK/runtime/locale/index version metadata
```

Một implementation nhanh hơn 30% nhưng **bỏ 5% invalid records** không phải tối ưu được chấp nhận. Một normalizer báo ít collisions hơn vì dùng sai Locale/default encoding cũng không được coi tốt hơn nếu business equivalence bị thay đổi.

## 29. Ma trận 90 ca kiểm thử Unicode, Normalizer và Locale

Mỗi ca cần ghi **field_kind, input encoding, source record/version, normalizer form, locale/profile version, expected status, expected code points và kết quả đã quan sát**. Những tình huống có ý nghĩa nghiệp vụ còn cần owner/reviewer approval, không chỉ assert chuỗi.

| ID | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| T01 | `Café` precomposed vs `Cafe\u0301` | Raw `equals=false`, NFC equality=true |
| T02 | `Nguyễn` precomposed vs `Nguye\u0302\u0303n` | NFC canonical equivalent |
| T03 | `Nguyễn Văn An` vs `Nguyen Van An` | Không cùng NFC, không auto identity merge |
| T04 | `Đỗ` vs `Do` | NFD/remove marks không mặc định biến Đ→D |
| T05 | `NFC(NFC(x))` với chuỗi well-formed | Idempotent |
| T06 | `NFKC(NFKC(x))` với chuỗi well-formed | Idempotent nhưng có thể mất phân biệt |
| T07 | `NFD` của chữ `é` | Decomposed base e + combining acute |
| T08 | `NFD` rồi xóa `\p{M}` đại trà | Test phát hiện mất dấu/semantic risk |
| T09 | `ＮＦＫＣ` fullwidth `ＫＨ－００１` | NFKC→`KH-001`, NFC vẫn khác |
| T10 | Strict ORDER_ID với fullwidth | INVALID_ID_FORMAT, không tự chữa |
| T11 | `①` vs `1` | NFC khác, NFKC bằng nhau |
| T12 | NBSP `A\u00A0B` vs SPACE `A B` | NFC khác, NFKC giống |
| T13 | Chỉ kiểm fullwidth khi tính NFKC-only collisions | Test bỏ sót NBSP collision ⇒ FAIL |
| T14 | Unicode composition nhiều combining marks của `ễ` | Canonical ordering/compose đúng |
| T15 | Unicode code point ngoài BMP `😀` | `String.length=2`, code points=1 |
| T16 | Emoji `👩🏽‍💻` | UTF-16 length7, code points4, không tách bừa |
| T17 | ZWJ trong emoji | Không loại FORMAT chars đại trà |
| T18 | ZWNJ trong ngôn ngữ sử dụng nối chữ | Preserve/review theo domain |
| T19 | Variation selector U+FE0F | Không tự xóa, có thể đổi rendering |
| T20 | U+200B trong `a\u200Bb` | NFC không tự bằng `ab` |
| T21 | `Character.isWhitespace(U+00A0)` | false |
| T22 | `Character.isSpaceChar(U+00A0)` | true |
| T23 | `strip()` trên `"\u00A0A\u00A0"` | Không loại NBSP theo test |
| T24 | `trim()` trên `" A "` | Loại ASCII outer spaces |
| T25 | Gộp explicit SPACE/TAB/Zs trên `A\u00A0B` | Trở thành `A B` nếu profile cho phép |
| T26 | Gộp selected spaces trên `a\u200Bb` | Không biến thành `ab` |
| T27 | Newline trong free text | Không collapse nếu profile chỉ horizontal space |
| T28 | Tab trong mã ID strict | INVALID_FIELD_FORMAT |
| T29 | Leading/trailing Unicode space in person name | Chỉ transform khi field contract cho phép |
| T30 | `U+FEFF` ở đầu UTF-8 stream | Parser xử lý theo encoding contract |
| T31 | `U+FEFF` giữa content | Không tự xóa toàn dataset |
| T32 | UTF-8 bytes `C3 28` | Decoder REPORT ném CharacterCodingException |
| T33 | UTF-8 truncated multibyte sequence | INVALID_ENCODING |
| T34 | Decoder replacement mode che bytes lỗi | Test phân loại loss/unknown, không exact PASS |
| T35 | Unpaired high surrogate U+D800 | INVALID_TEXT_REPRESENTATION |
| T36 | Unpaired low surrogate | INVALID_TEXT_REPRESENTATION |
| T37 | High surrogate có low surrogate theo sau | Well-formed pair |
| T38 | High surrogate tiếp high surrogate | Invalid first code unit |
| T39 | UTF-8 encode unpaired surrogate với REPORT | CharacterCodingException |
| T40 | `String.codePoints()` không validate trước | Test yêu cầu well-formedness guard |
| T41 | `String.length()` làm grapheme count | Wrong interpretation detected |
| T42 | Grapheme segmentation của emoji ZWJ | Verify with Unicode/JDK corpus, không dùng `charAt` |
| T43 | `Normalizer.normalize(null,...)` | Input validation/null state, không PASS |
| T44 | Empty string in mandatory ID | INVALID/INCOMPLETE theo contract |
| T45 | `I` lower with Locale.ROOT | `i` |
| T46 | `I` lower with tr-TR | `ı` |
| T47 | `İ` lower with Locale.ROOT | `i + combining dot U+0307` |
| T48 | `İ` lower with tr-TR | `i` |
| T49 | `I` và `ı` lower with tr-TR | Trùng search key theo policy |
| T50 | `I` và `ı` lower with ROOT | Khác search key |
| T51 | Hai JVM dùng default Locale khác | Detect output/profile drift, không coi cùng policy |
| T52 | `toLowerCase()` không Locale trên persisted IDs | Regression FAIL; cần explicit policy |
| T53 | `equalsIgnoreCase` được dùng làm verified identity | Không chấp nhận; khác collation/authority |
| T54 | `Straße` vs `STRASSE` | ROOT lowercase không phải full casefold |
| T55 | Locale Vietnamese Collator dùng sort tên | Thứ tự theo linguistic policy, không làm person ID |
| T56 | Collator PRIMARY làm một số text coi bằng | Không tự gộp business identities |
| T57 | Latin/confusable lookalike khác script | NFC/NFKC chưa đủ chống spoof |
| T58 | Bidi controls trong username nhạy cảm | Security profile/review, không tự coi safe |
| T59 | Regex format strict `[A-Z0-9-]+` | `KH-001` VALID, fullwidth INVALID |
| T60 | Chuyển mọi email local-part lowercase | Test chặn rule thiếu provider/domain authority |
| T61 | Bỏ dấu chấm/+tag mọi email provider | Test chặn false identity equivalence |
| T62 | Chuyển phone leading 0→+84 khi không biết region | Test chặn conversion thiếu context |
| T63 | Chạy NFC rồi case lower, không normalize lại | Regression cho combining marks tạo sau casing |
| T64 | Thay NFC bằng NFKC không đổi version | Policy drift/error |
| T65 | Trộn output Locale tr-TR với ROOT trong một key state | Detect inconsistency/version mismatch |
| T66 | Fixture raw strings=20 | Captured count=20 |
| T67 | Fixture well-formed UTF-16 | 19 rows |
| T68 | Fixture malformed UTF-16 | 1 row (19) |
| T69 | Fixture invalid strict ORDER_ID | 1 row (7), dù valid UTF-16 |
| T70 | Fixture REVIEW_INVISIBLE | 2 rows (12,20) |
| T71 | Fixture NFC collision groups | 2 groups: (1,2),(8,9) |
| T72 | Fixture NFKC-only pairs | 3: (6,7),(10,11),(17,18) |
| T73 | NFC extra row share 2/19 | ≈10,53%, không gọi duplicate-customer rate |
| T74 | `PERSON_NAME` và `ORDER_ID` có cùng text | Không group across field kinds |
| T75 | TENANT-A và TENANT-B có cùng canonical key | Không cross-tenant uniqueness merge |
| T76 | Hai profile versions khác nhau nhưng cùng normalized text | Không group blindly across versions |
| T77 | Invalid ID giữ canonical text cho profiling | Không dùng như approved business key |
| T78 | Unpaired surrogate row có canonical value | Test FAIL; phải NULL/no key |
| T79 | Rule NFC tạo new collision nhưng actual count giảm | Record finding, không xóa nguồn |
| T80 | Source manifest 100 rows, processed 99 | Full-scope DQ PASS prohibited |
| T81 | Source decode failed trước normalization | Error retained in raw population/denominator |
| T82 | SQL collation accent-insensitive vs Java equals | Cross-language conformance test needed |
| T83 | Normalized key được hash nhưng không ghi profile version | Reproducibility/integrity test FAIL |
| T84 | SHA-256 raw bytes equals canonical bytes assumption | Not valid without byte contract |
| T85 | Metric label chứa raw email/name/phone | Privacy control FAIL |
| T86 | NFKC compatibility key dùng auto merge hai người | Business identity/false merge test FAIL |
| T87 | Index rebuilt v2 trong khi consumers còn v1 | Dual-run/cutover/consistency checks needed |
| T88 | Runtime JDK update làm test corpus đổi output | Review Unicode data/runtime impact |
| T89 | Collector stale nhưng dashboard báo zero invalid rows | UNKNOWN/MONITOR_STALE, not green |
| T90 | Query nhanh hơn nhưng mất invalid source partitions | Reject optimization; correctness/coverage first |

### 29.1. Mutation tests quan trọng

**Mutation A — source không hợp lệ:** Thay raw row19 bằng unpaired low surrogate thay cho high surrogate. Kết quả **vẫn INVALID_TEXT_REPRESENTATION**, không có canonical value, và error code phải đúng.

**Mutation B — compatibility collision mới:** Thêm fullwidth ID tương đương một valid ASCII ID. Under `NFC + strict ID`, fullwidth vẫn **invalid**; under `NFKC` có thể tạo **newly-colliding candidate**, không được âm thầm overwrite current record.

**Mutation C — Locale tr-TR bị rơi vào identity keys:** Cho cùng source token `I` chạy ở hai JVM với `Locale.ROOT` và `tr-TR`, nhưng vẫn ghi cùng policy version. Test phải phát hiện **semantic mismatch** và fail gate/rollback thay vì đếm khác key như lỗi khách hàng.

**Mutation D — emoji bị tách:** Thay transform preserve text bằng phép loại mọi `Character.FORMAT`. Test phải phát hiện **U+200D bị mất** ở emoji `👩🏽‍💻` và từ chối rule mới nếu field free text cần preserve.

### 29.2. Positive controls

Một validator chỉ trả `INVALID` cho tất cả vẫn có thể “bắt” phần lớn negative cases. Cần positive cases như **KH-001 strict ID hợp lệ**, **Café composed/decomposed cùng NFC**, **tên có dấu được preserve**, **emoji ZWJ được giữ** và **văn bản có NBSP được giữ trong base NFC profile**. Chỉ khi cả positive và negative controls đạt mới có bằng chứng chính sách hoạt động đúng.

## 30. Bài tập thực hành

### 30.1. Nhóm A — Unicode và các dạng chuẩn hóa

1. Phân biệt **UTF-8 bytes**, **UTF-16 code units**, **code points** và **grapheme clusters** qua ví dụ `Café` và `👩🏽‍💻`.
2. Vì sao `"Café".equals("Cafe\u0301")` có thể false trong khi hai chuỗi hiển thị giống nhau? Hãy nêu cách so đúng canonical equivalence.
3. Hãy giải thích bốn dạng `NFC/NFD/NFKC/NFKD`, chỉ ra khác biệt giữa canonical và compatibility equivalence.
4. Với `KH-001` và `ＫＨ－００１`, so NFC và NFKC; nếu field `ORDER_ID` chỉ cho ASCII thì nên xử lý thế nào?
5. Vì sao `①` và `1` không nên mặc định là cùng mã sản phẩm dù NFKC có thể giống?
6. Giải thích vì sao `NFD` không đồng nghĩa “xóa dấu” và vì sao `Đỗ` khác `Do` sau nhiều cách bỏ dấu đơn giản.
7. Với tên `Nguyễn Văn An` dạng dựng sẵn và dạng `Nguye\u0302\u0303n Văn An`, kết quả NFC như thế nào? Có đủ để gộp hai hồ sơ khách hàng không?
8. Tính những **nhóm collision NFC** và các **cặp chỉ collision sau NFKC** trong fixture 20 rows, giải thích không cộng cả hai thành cùng một loại duplicate.

### 30.2. Nhóm B — Locale, khoảng trắng và ký tự đặc biệt

9. Kết quả lower của `I` theo `Locale.ROOT` và `tr-TR` khác nhau như thế nào? Vì sao rủi ro khi dùng `toLowerCase()` không đối số?
10. Giải thích lower của `İ` theo ROOT và tr-TR; vì sao cần normalize lại sau bước case conversion trong một số profile?
11. `equalsIgnoreCase` có thay thế Unicode full case folding, locale-aware collation hoặc identity verification được không?
12. `"Straße"` và `"STRASSE"` có tự thành một chuỗi sau `toLowerCase(Locale.ROOT)` không? Nên dùng công cụ nào khi yêu cầu so văn bản theo ngôn ngữ?
13. Vì sao `String.strip()` và `String.trim()` đều không loại outer NBSP trong ví dụ `"\u00A0A\u00A0"`?
14. Với `A\u00A0B` và `A B`, NFC/NFKC/explicit selected-space collapse cho ra những quan hệ bằng nhau nào? Có nên áp toàn bộ lên free text?
15. Vì sao `a\u200Bb` và `ab` không trở thành cùng text chỉ nhờ NFC? Có nên loại mọi ký tự Unicode category FORMAT không?
16. Giải thích ý nghĩa của ZWJ, variation selector và emoji `👩🏽‍💻`. Vì sao đếm `String.length()` không đủ cho UI length?

### 30.3. Nhóm C — Java code và strict decode

17. Viết phương thức Java kiểm một `String` có UTF-16 well-formed không, bao gồm cả unpaired low surrogate.
18. Viết phương thức `normalizeNfcStrict(String)` từ chối `null` và malformed UTF-16 thay vì tạo một key giả.
19. Viết phương thức `searchKey(String,Locale)` thực hiện `NFC→lowercase theo locale→NFC`; nêu trường hợp không dùng nó làm business ID.
20. Viết hàm kiểm `ORDER_ID` chỉ cho `[A-Z0-9-]+` sau NFC, giữ riêng trạng thái invalid khi input fullwidth.
21. Viết hàm đếm số code points trong chuỗi well-formed và cho biết `"😀"` có `length()`/code-point count lần lượt là bao nhiêu.
22. Dùng `Character.getType` để chọn chỉ các Unicode `SPACE_SEPARATOR` cho optional whitespace collapse, nhưng không xóa U+200B/ZWJ. Nêu điều kiện áp dụng.
23. Viết decoder Java strict UTF-8 sử dụng `CodingErrorAction.REPORT`; khi bytes `C3 28` đến thì kết quả DQ nên là gì?
24. Một người dùng `new String(bytes, UTF_8)` rồi normalize NFC, kết quả có U+FFFD. Vì sao không khẳng định đã sửa encoding lỗi? Cần lưu bằng chứng gì?

### 30.4. Nhóm D — SQL, collisions và quản trị policy

25. Tại sao hai rows cùng `PERSON_NAME.nfc_value` chưa chắc là cùng người? Hãy phân biệt collision group với authoritative entity ID.
26. Thiết kế SQL `GROUP BY` đếm các collisions theo `tenant,field_kind,profile_version,canonical_nfc` và loại NULL canonical.
27. Một bảng chứa rows có trạng thái `INVALID_ENCODING` với `canonical_nfc=NULL`. Vì sao không được coi chúng là một “duplicate NULL key group”?
28. Nếu database collation accent-insensitive nhưng Java dùng `String.equals(nfc(...))`, rủi ro gì xuất hiện trong unique indexes và đối soát?
29. Tính captured, well-formed, malformed, strict-ID-invalid, review-invisible và NFC extra-row share trong fixture.
30. Một đội muốn thay NFC v1 thành NFKC v2. Hãy liệt kê ba loại collision mới trong fixture và các bước cần có trước rollout.
31. Nếu search index dùng `Locale.ROOT` nhưng batch job dùng default `tr-TR`, làm sao phát hiện và sửa policy drift?
32. Khi chuyển đổi Unicode/JDK version khiến một số normalized outputs đổi, cần lưu gì để so lịch sử và rebuild index có kiểm soát?

### 30.5. Nhóm E — monitoring, security và tình huống tổng hợp

33. Vì sao dùng SHA-256 của raw UTF-8 bytes không thể kết luận hai chuỗi canonical-equivalent có cùng hash hoặc cùng business identity?
34. Nêu khác biệt giữa **Normalizer**, **Collator**, **confusable detection** và **authoritative identity matching**.
35. Một user nhập tên có nhiều script/homoglyph trông giống admin. NFC/NFKC có phải đủ bảo vệ đăng nhập? Cần kiểm nào nữa?
36. Một text field chứa U+200D như một phần của emoji; một rule làm sạch mới xóa FORMAT chars. Chỉ ra regression test và hậu quả.
37. Nếu source expected 10.000 records nhưng Java chỉ normalized thành công 9.900 và không thấy collision, có được báo exact uniqueness PASS toàn bộ không?
38. Một metric `unicode_decode_failures_n=0` trong ngày collector ngừng gửi. Trạng thái dashboard đúng là gì và cần tín hiệu gì để phân biệt?
39. Khi migration làm số distinct canonical keys giảm, vì sao không được coi đó là cải thiện chất lượng mặc định? Đề xuất evidence/report cần có.
40. Hãy soạn **báo cáo kiểm Unicode/Locale của fixture** gồm source scope, profile/runtime/encoding, invalid/review counts, NFC/NFKC collisions, quyết định business, perf chưa đo, owners và việc cần làm.

## 31. Đáp án hướng dẫn

### 31.1. Nhóm A — câu 1–8

1. **UTF-8 bytes** là dữ liệu mã hóa trên luồng; **UTF-16 code units** là đơn vị `char` Java; **code point** là giá trị Unicode; **grapheme cluster** là một cụm người dùng thường nhìn như một ký tự. `Café` dựng sẵn có 4 code points, còn `Cafe\u0301` có 5; emoji `👩🏽‍💻` có **7 UTF-16 units, 4 code points** và có thể hiển thị thành một cụm tùy renderer. Không dùng `String.length()` để đo mọi loại “ký tự”.
2. Hai chuỗi có code units khác vì một bên dùng `é=U+00E9`, bên kia `e=U+0065 + U+0301`. Dùng `Normalizer.normalize(a,NFC).equals(Normalizer.normalize(b,NFC))` khi contract cho phép **canonical equivalence**; không kết luận cùng business entity.
3. `NFC` = canonical decomposition/composition; `NFD` = canonical decomposition; `NFKC` = compatibility decomposition/composition; `NFKD` = compatibility decomposition. **NFKC/NFKD** gộp thêm fullwidth, circled number và các biến thể compatibility, nên có thể mất khác biệt mà NFC/NFD giữ.
4. NFC của fullwidth `ＫＨ－００１` vẫn khác ASCII `KH-001`; NFKC có thể đưa về `KH-001`. Nếu whitelist chỉ `[A-Z0-9-]+`, fullwidth phải được đánh **INVALID_ID_FORMAT** và xử lý qua producer/source correction được phê duyệt; không auto merge chỉ vì NFKC giống.
5. `①` có thể biểu thị một mục đánh số/ký hiệu còn `1` là chữ số. NFKC gộp representation **không chứng minh domain cho phép xem chúng là cùng SKU/ID**; phải đo compatibility collisions trước migration.
6. `NFD` chỉ **tách ký tự và combining marks**, không tự xóa chúng. Một regex loại marks là **phép biến đổi mất thông tin**, và `Đ` không mặc định thành `D` qua canonical decomposition. `Đỗ` và `Do` có thể thuộc hai cá nhân khác, nên không auto merge theo folded name.
7. Hai dạng `Nguyễn Văn An` canonical-equivalent sau NFC; **không đủ** để khẳng định hai hồ sơ thuộc cùng người. Cần verified source ID, other attributes, matching policy và review theo rủi ro. Tên là một **feature**, không tự là authoritative person key.
8. NFC có **hai nhóm**: (1,2) ở PERSON_NAME và (8,9) ở LABEL. NFKC-only có **ba cặp mới**: (6,7) fullwidth ID, (10,11) NBSP/SPACE và (17,18) circled digit. Nhóm NFC đã tương đương thì không được đếm lại như **new NFKC collision**; hơn nữa nhóm/pair không đồng nghĩa duplicate entities.

### 31.2. Nhóm B — câu 9–16

9. `I.toLowerCase(Locale.ROOT)` → `i`; ở `tr-TR` → `ı` (dotless i). Nếu dùng `toLowerCase()` không tham số, **default locale JVM** quyết định kết quả, có thể khác giữa workers, gây drift cho persisted keys.
10. `İ.toLowerCase(ROOT)` → `i + U+0307`; `İ.toLowerCase(tr-TR)` → `i`. Case conversion có thể tạo combining marks, nên policy `NFC → lowercase(locale) → NFC` giúp đầu ra giữ form thống nhất; không coi lowercasing là đầy đủ Unicode casefold.
11. **Không.** `equalsIgnoreCase` không là full Unicode casefold/collator theo locale và không chứng minh authoritative identity. Nó cũng không tự normalize composed/decomposed. Dùng comparator phù hợp mục đích và business evidence riêng.
12. `"Straße".toLowerCase(ROOT)` vẫn chứa `ß`, trong khi `"STRASSE"` thành `strasse`; không tự bằng nhau. Nếu yêu cầu sort/search ngôn ngữ, có thể dùng **`Collator` theo Locale** hoặc giải pháp casefold/collation chuyên dụng có version/test, **không dùng kết quả để xác nhận cùng người**.
13. `trim()` xử lý tập code units đến `U+0020`; `strip()` dựa `Character.isWhitespace`, trong khi `U+00A0` là `SPACE_SEPARATOR` nhưng `isWhitespace=false`. Cần explicit policy cho Unicode spaces, không tự bảo đảm bằng hai APIs này.
14. NFC giữ `A\u00A0B` khác `A B`. NFKC có thể chuyển NBSP thành SPACE; optional selected-space collapse cũng có thể cho `A B`. **Không áp mặc định cho free text** vì NBSP có vai trò layout/line-breaking; phải theo field contract.
15. `U+200B` là format/zero-width character, không bị NFC loại, nên `a\u200Bb` khác `ab`. Không xóa toàn bộ FORMAT chars vì **ZWJ/ZWNJ, bidi marks và các controls** có thể cần thiết/ảnh hưởng rendering; dùng review hoặc field whitelist có căn cứ.
16. ZWJ có thể nối các thành phần emoji thành một glyph; variation selectors có thể đổi dạng text/emoji. `👩🏽‍💻` gồm bốn code points nhưng bảy UTF-16 units, renderer thường có thể hiển thị thành một emoji. UI length cần grapheme policy/segmentation và tests, không chỉ `length()`.

### 31.3. Nhóm C — câu 17–24

17. Java kiểm surrogate pairs:

```java
static boolean wellFormedUtf16(String s) {
    if (s==null) return false;
    for (int i=0;i<s.length();i++) {
        char c=s.charAt(i);
        if (Character.isHighSurrogate(c)) {
            if (i+1>=s.length()
                || !Character.isLowSurrogate(
                    s.charAt(i+1)
                )) return false;
            i++;
        } else if (Character.isLowSurrogate(c)) {
            return false;
        }
    }
    return true;
}
```

Không bỏ qua lone low surrogate hoặc cho high surrogate nối với ký tự khác; phải đánh `INVALID_TEXT_REPRESENTATION`.

18. Java strict NFC:

```java
static String normalizeNfcStrict(String s) {
    if (!wellFormedUtf16(s)) {
        throw new IllegalArgumentException(
            "INVALID_TEXT_REPRESENTATION"
        );
    }
    return java.text.Normalizer.normalize(
        s,java.text.Normalizer.Form.NFC
    );
}
```

Snippet này dựa vào `wellFormedUtf16` ở đáp án 17. Trong hệ thực, nên dùng **structured result** với reason code/source ref thay vì chỉ exception message, và không log raw PII.

19. Java:

```java
static String searchKey(
    String s,java.util.Locale locale
) {
    String nfc=normalizeNfcStrict(s);
    if (locale==null) {
        throw new IllegalArgumentException(
            "LOCALE_REQUIRED"
        );
    }
    return normalizeNfcStrict(
        nfc.toLowerCase(locale)
    );
}
```

Chỉ dùng theo search profile có policy; **không** dùng name-search-key hoặc locale-lowered username làm authoritative customer identity.

20. Java strict order ID:

```java
static boolean validOrderId(String raw) {
    if (!wellFormedUtf16(raw)) return false;
    String canonical=normalizeNfcStrict(raw);
    return canonical.matches("[A-Z0-9-]+");
}
```

`validOrderId("KH-001")` true; `validOrderId("ＫＨ－００１")` false. Nếu muốn phân biệt lỗi encoding/format, dùng enum status thay boolean; không tự NFKC đầu vào để làm invalid fullwidth thành valid.

21. Java:

```java
static int countCodePoints(String s) {
    if (!wellFormedUtf16(s)) {
        throw new IllegalArgumentException(
            "INVALID_TEXT_REPRESENTATION"
        );
    }
    return s.codePointCount(0,s.length());
}
```

`"😀".length() == 2`, `countCodePoints("😀")==1`. Đây vẫn **không phải grapheme cluster count** cho mọi Unicode text.

22. Có thể dùng `Character.getType(cp)==Character.SPACE_SEPARATOR`, kết hợp explicit ASCII SPACE/TAB theo profile, duyệt `codePoints()` và collapse có kiểm; **không** coi `U+200B` hoặc `U+200D` là Zs. Chỉ dùng khi field contract cho phép làm phẳng layout; với free text/format-sensitive source giữ raw.

```java
static boolean selectedSpace(int cp) {
    return cp==' ' || cp=='\t'
        || Character.getType(cp)
            ==Character.SPACE_SEPARATOR;
}
```

23. Decoder strict:

```java
static String strictUtf8(byte[] bytes)
    throws java.nio.charset.CharacterCodingException {

    return java.nio.charset.StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(
            java.nio.charset.CodingErrorAction.REPORT
        )
        .onUnmappableCharacter(
            java.nio.charset.CodingErrorAction.REPORT
        )
        .decode(
            java.nio.ByteBuffer.wrap(bytes)
        ).toString();
}
```

Bytes `C3 28` phải tạo **INVALID_ENCODING** (qua `CharacterCodingException`), không có canonical ID, raw byte ref và source-offset evidence cần được giữ an toàn.

24. Một decoder replacement có thể đã đổi byte lỗi thành `U+FFFD` trước normalization; NFC không thể khôi phục input bytes. Cần **source object/version, raw bytes hoặc restricted locator, encoding metadata, decoder mode, byte offsets và error code**, cùng chính sách producer correction. Nếu raw không còn, trạng thái **CANNOT_RECONSTRUCT_SOURCE**, không giả xác minh bytes gốc.

### 31.4. Nhóm D — câu 25–32

25. Hai rows cùng `PERSON_NAME.nfc_value` chỉ cho thấy **biểu diễn tên tương đương về Unicode**, trong khi hai người có thể cùng tên. Một authoritative entity ID đến từ nguồn có thẩm quyền và identity validation, không thể suy ra chỉ từ name/search key. Canonical collision là **candidate evidence**, không là approval merge.

26. SQL theo scope:

```sql
SELECT
    normalization_run_id,
    tenant_id,field_kind,profile_version,
    canonical_nfc,
    COUNT(*) AS row_n,
    COUNT(*)-1 AS extra_rows
FROM dq_unicode_normalization_audit
WHERE canonical_nfc IS NOT NULL
GROUP BY
    normalization_run_id,
    tenant_id,field_kind,profile_version,
    canonical_nfc
HAVING COUNT(*)>1
ORDER BY tenant_id,field_kind;
```

**Lưu ý:** Phải xác minh collation/comparator nếu cần exact Java-byte semantics. SQL này đo **canonical-value frequency**, không xác minh duplicate-person identity.

27. `NULL` ở đây nghĩa **không tạo được canonical value** vì invalid bytes/UTF-16, không phải một business key có tên NULL. Cần đếm **INVALID_ENCODING/INVALID_TEXT_REPRESENTATION** riêng, đối chiếu expected source records, không group NULL thành một “định danh trùng” hoặc thầm loại khỏi denominator.

28. Collation accent-insensitive có thể coi `Nguyễn` và `Nguyen` hoặc các dạng khác là equal tùy rules, trong khi Java `equals(NFC)` có thể không. Unique constraint trong DB có thể reject một key Java cho là distinct; hoặc SQL GROUP BY kết luận khác analytics Java. Cần pin **collation/DB/JDK versions**, conformance corpus, chọn exact-canonical comparison policy và migration tests.

29. Fixture có **20 captured, 19 well-formed UTF-16, 1 malformed (row19), 1 strict ORDER_ID invalid (row7), 2 review-invisible (rows12,20)**. Có **2 NFC collision groups** chứa 4 rows, 2 extra rows theo `group_size−1`; share `2/19≈10,53%` trong well-formed fields, **không** là duplicated-customers rate.

30. NFKC-only collisions có ba loại: **fullwidth ID ↔ ASCII** (6/7), **NBSP ↔ SPACE** (10/11), **circled digit ↔ plain digit** (17/18). Trước rollout cần source snapshot, dual-run old/new, field/tenant profile approval, newly-colliding IDs review, exact join/index impact, data lineage, versioned indexes, staged consumer cutover và rollback/incident plan.

31. Thu thập input code points, outputs hai jobs, locale tags/default locale, JDK build và profile versions; chạy **gold corpus Turkish I** để reproduce. Chuyển về **explicit locale** theo field policy (ROOT cho language-neutral, tr-TR cho profile cụ thể), **không `Locale.setDefault` toàn JVM**. Diff materialized keys/indexes và chỉ cutover khi approval/regression pass.

32. Lưu raw bytes/source version/encoding, profile spec/version, Normalizer form, Locale tag, case conversion order, JDK vendor/build, Unicode data version **nếu có nguồn có thẩm quyền**, evaluator build, expected output golden corpus, and index/consumer versions. Dual-run trên snapshot cố định, đếm changed keys/collisions và rebuild versioned projections, không silently overwrite historical results.

### 31.5. Nhóm E — câu 33–40

33. Bytes UTF-8 của `Café` dựng sẵn và `Cafe\u0301` khác trước NFC, nên SHA-256 trên raw bytes thường **khác**; hash integrity không thực hiện Unicode equivalence. Nếu hash trên canonical UTF-8 thì cùng canonical text có thể cho cùng digest, nhưng điều đó **không chứng minh hai khách hàng cùng identity**; cần source authority và collision/security semantics. Không dùng hash không khóa để “ẩn danh” tên/email dễ đoán.

34. **Normalizer** thay đổi *representation* theo canonical/compatibility forms. **Collator** so/sort text theo rules của một Locale; **confusable detection** đánh giá các kiểu chữ/script dễ bị giả mạo; **authoritative entity matching** xác nhận hai records có cùng business entity theo nguồn/approval. Chúng phục vụ **bốn câu hỏi khác nhau**, không thay thế nhau.

35. Không. NFC/NFKC chưa bảo vệ đầy đủ mixed-script homoglyph, bidi controls hoặc spoofing. Cần **identifier character repertoire, script restrictions, confusable/security policy, validation/authorization, anomaly review**; tránh dùng fuzzy search key cho login identity. Phải thiết kế theo nhu cầu tên quốc tế hợp pháp.

36. Mutation: chạy `NFC`/profile preserve với `👩🏽‍💻` và kiểm dãy code points giữ U+200D, UTF-16/code-point counts phù hợp. Rule mới xóa `Character.FORMAT` sẽ làm mất ZWJ, gây **thay rendering/grapheme semantics**, nên regression fail nếu trường cần preserve. Không “fix” bằng xóa mọi invisible code point.

37. Không. Đã bỏ 100/10.000 expected source rows; exact uniqueness trên 9.900 input còn lại **không chứng minh full-scope uniqueness**. Cần report **99% source capture/normalization coverage**, invalid/unassessed count và manifest reconciliation; critical gate phải **BLOCK/UNASSESSED** theo contract, không PASS.

38. `0 decode failures` trong khi collector không nhận dữ liệu nên có trạng thái **MONITOR_STALE/UNKNOWN**, không “zero violations”. Cần collector heartbeat, expected events/partitions, source ingestion freshness, evaluation run status, last successful sample và alert mất telemetry.

39. Giảm distinct canonical keys có thể là do NFKC/locale mới **gộp hai IDs khác nhau**, không phải dữ liệu tốt lên. Báo cáo cần old/new normalized keys, changed rows, **newly-colliding group count**, producer identity refs, invalid→valid transitions, affected indexes/joins, golden labels, review/approval và consumer diff.

40. Báo cáo tham khảo:

```text
DATA_QUALITY / Unicode normalization (synthetic only)
Evaluation run: UNICODE-DEMO-20
Source: 20 predefined Java String observations
Encoding assumption for source strings:
  decoded Java UTF-16; separate strict UTF-8 unit test
Base form: NFC
Profile: unicode-nfc-field-demo-v1
Case/locale features: explicit Locale.ROOT and tr-TR
JDK runtime: PIN ACTUAL VENDOR/BUILD FOR PRODUCTION

Population:
  20 captured
  19 well-formed UTF-16
   1 malformed UTF-16 (row19)
   1 invalid strict ORDER_ID format (row7)
   2 REVIEW_INVISIBLE (rows12,20)

Canonical-value profiling:
   2 NFC collision groups: (1,2) and (8,9)
   4 collision rows, 2 extra rows
   3 NFKC-only new candidate pairs:
     (6,7) fullwidth; (10,11) NBSP; (17,18) circled

Interpretation:
  person-name collisions: NOT verified same person
  fullwidth ID: INVALID under strict field contract
  free-text NBSP/ZWSP/ZWJ: preserve/review per profile
  NFC outputs: technical representation, not identity
  no auto merge, deletion or source overwrite performed

Performance and coverage:
  full fixture inspected by in-memory demo
  production source manifest: NOT VERIFIED
  actual latency/CPU/GC/P95: NOT MEASURED
  runtime Unicode/locale parity: NEEDS CONFORMANCE TEST

Owners:
  source producer and data steward
  Java/SQL data platform owner
  DQ rule and field-policy owner
  security/privacy identity reviewer where relevant

Next:
  pin golden corpus, policy/runtime/encoding metadata
  establish source manifest and strict-decoder evidence
  dry-run compatibility search-key policy separately
  review collisions, reject malformed/invalid IDs
  benchmark scalable pipeline before production cutover
```

**Đây là báo cáo fixture, không phải kết luận production**. Không biến `NOT MEASURED` thành P95/speedup tự bịa và không đổi kết quả **candidate collision** thành **duplicate business entity** nếu thiếu nguồn thẩm quyền.

## 32. Checklist triển khai Unicode/Normalizer/Locale với Java

### 32.1. Đầu vào, encoding và phạm vi

- [ ] Có source manifest/snapshot/partition/record IDs độc lập, không dựng expected từ observed data.
- [ ] Producer công bố encoding thật, không đoán tùy tiện từ default charset của máy.
- [ ] Strict decoder cấu hình `REPORT` cho malformed/unmappable bytes ở trường yêu cầu lossless ingest.
- [ ] Raw bytes/objects/versions được lưu theo quyền và retention policy.
- [ ] Malformed byte sequences ghi `INVALID_ENCODING` với source ref, không silent replace U+FFFD.
- [ ] Java `String` được kiểm well-formed UTF-16 trước khi tạo canonical business key.
- [ ] Lone high/low surrogate được phân loại riêng; không giả source input hợp lệ.
- [ ] NULL, empty, whitespace-only và missing required fields được kiểm theo từng field contract.
- [ ] Mỗi run ghi as-of, source cutoff, expected input/processed/error counts và finalization state.
- [ ] Không công bố quality PASS toàn scope khi expected sources/partitions bị bỏ qua.

### 32.2. Normalization và ngữ nghĩa Unicode

- [ ] Chọn form `NFC/NFD/NFKC/NFKD` có căn cứ và ghi trong profile version.
- [ ] Phân biệt canonical equivalence với compatibility equivalence.
- [ ] Mỗi transform có **input/output evidence và version**, không ghi đè raw source.
- [ ] Các biến thể tiếng Việt composed/decomposed được test, đặc biệt dấu kết hợp.
- [ ] Chữ `Đ/đ` được giữ đúng semantics; không suy accent stripping tự biến Đ thành D.
- [ ] Không dùng accent-stripped name làm authoritative person key.
- [ ] Không dùng NFKC mặc định trên mã định danh có domain whitelist strict.
- [ ] Ghi **newly-colliding groups** khi đổi từ NFC sang NFKC, gồm NBSP/fullwidth/circled số.
- [ ] `normalization order` được pin, kể cả case conversion và normalize lại.
- [ ] Unicode scalar/well-formedness, code point và grapheme units được phân biệt.
- [ ] Không dùng `String.length()` như mặc định “số ký tự hiển thị”.
- [ ] Không xóa `ZWJ/ZWNJ/variation selectors` trên mọi field chỉ vì chúng vô hình.
- [ ] Whitespace policy nêu rõ SPACE/TAB/NBSP/NNBSP/Zs/ZWSP và cách xử lý newlines.
- [ ] Không dùng `trim()/strip()/\\s` như các định nghĩa toàn năng về whitespace Unicode.
- [ ] Identifier/security fields có allowed-script/confusable/bidi policy khi rủi ro yêu cầu.

### 32.3. Locale, comparators và đồng nhất liên hệ thống

- [ ] Không dùng `toLowerCase()`/`toUpperCase()` không truyền Locale cho persisted keys khi yêu cầu ổn định.
- [ ] Dùng `Locale.ROOT` cho technical case rules không phụ thuộc ngôn ngữ **khi được approved**.
- [ ] Dùng explicit BCP47 locale tag như `tr-TR` khi field có language-specific case semantics.
- [ ] Turkish `I/İ/i/ı` có golden cases và expected outputs.
- [ ] German `ß`/Greek sigma/Vietnamese tests bảo vệ khỏi giả định lowercase = full casefold.
- [ ] `equalsIgnoreCase` không được coi là complete case folding hay identity authority.
- [ ] `Collator` dùng cho linguistic compare/sort, không tự làm business uniqueness comparator.
- [ ] Java/SQL/search index có comparator/collation conformance test trên cùng input.
- [ ] Pin JVM vendor/build, normalizer/profile version và locale; ghi Unicode/CLDR data version nếu có nguồn chính xác.
- [ ] Không `Locale.setDefault` toàn JVM để thay đổi quy tắc cho một field.
- [ ] Đổi runtime/policy phải có dual-run golden corpus và collision impact diff.

### 32.4. Data-quality gates và quản trị identity

- [ ] DQ metrics tách **raw, decoded, well-formed, canonicalized, valid, reviewed, rejected**.
- [ ] Không cộng status counts nhiều chiều thành một tổng raw rows giả.
- [ ] `INVALID_ENCODING` khác `INVALID_ID_FORMAT` và `REVIEW_INVISIBLE`.
- [ ] Technical canonical collision không được tự coi là duplicate customer.
- [ ] Cross-field/tenant/source/version grouping bị chặn khi hợp đồng không cho phép.
- [ ] Exact key uniqueness dùng full namespace/grain và expected source set.
- [ ] Invalid key output không được âm thầm đưa vào approved uniqueness index.
- [ ] Compatibility/search keys được đánh dấu **feature/candidate only**.
- [ ] Mọi merge/correction identity cần source authority, reviewer/policy và lineage.
- [ ] Critical DQ gate có trạng thái **FAIL, UNASSESSED, EVALUATION_ERROR, REVIEW_PENDING**, không chỉ bool PASS/FAIL.
- [ ] Source coverage và processing coverage được đối soát độc lập với số normalized rows.
- [ ] Raw/canonical/search outputs có retention và access controls tương ứng.
- [ ] Logs, metrics, alerts không phát tán raw PII hoặc hashed identifiers dễ đoán.

### 32.5. Hiệu năng, vận hành và thay đổi chính sách

- [ ] Đo bytes/input, code points/field, normalization output size, allocation/GC và P95/P99.
- [ ] Giới hạn trường quá lớn và normalization expansion ratio có căn cứ theo field policy.
- [ ] Không giữ all-pairs hoặc tất cả raw text variants trong memory ở tập lớn.
- [ ] Group/index theo `tenant,field,profile,canonical value` đúng scope.
- [ ] Có hot-key/skew monitoring và bounded evidence samples cùng full restricted refs.
- [ ] Dùng incremental processing có idempotency/checkpoint/immutable input versions.
- [ ] Hệ thống có source manifest, full-scope completeness gate và collector freshness.
- [ ] Index/cache rebuild có dual-read/write/cutover phù hợp, không để v1/v2 lẫn vào cùng key space.
- [ ] NFKC/locale migration có dry run, change impact, approval và rollback.
- [ ] Không báo giảm số distinct keys như một cải thiện mặc định.
- [ ] Có positive cases cho ID ASCII, Vietnamese NFC và emoji preserved.
- [ ] Có negative cases cho surrogate, invalid encoding, fullwidth ID, confusables và locale mismatch.
- [ ] Có golden corpus độc lập thay vì tự sinh expected từ output của chính code cần kiểm.
- [ ] Version drift, stale collector và unassessed partitions được alert, không hiển thị zero violations xanh.
- [ ] Benchmark so **cùng snapshot và rules**, đo correctness/coverage trước tốc độ.
- [ ] Khi chưa chạy đo production, ghi **NOT_MEASURED/NOT_VERIFIED** thay vì đoán latency/speedup.
- [ ] Khi phát hiện source correction/false merge, có incident runbook, affected downstream artifacts và accountable owner.

## 33. Tình huống tổng hợp: một batch đã xử lý Unicode nhưng vẫn không được PASS

### 33.1. Tình huống

Một data product đơn hàng nhận records có mã khách hàng và nhãn hiển thị; Java service chuẩn hóa NFC trước khi chuyển tới PostgreSQL:

```text
Run: UNICODE-DEMO-20
Base profile: unicode-nfc-field-demo-v1
Inputs: fixture rows 1-20

Rows 1/2:
  Two Vietnamese name spellings -> same NFC representation.
  Do not conclude same person.

Rows 6/7:
  ASCII KH-001 vs fullwidth version.
  Row7 is invalid for strict ORDER_ID.
  NFKC candidate collision exists; no silent correction.

Rows 8/9:
  Café composed/decomposed -> same NFC label.
  Can normalize representation, preserve source provenance.

Rows 10/11:
  NBSP vs normal SPACE -> different NFC.
  NFKC compatibility would collapse, but free text is preserved.

Rows 12/20:
  Invisible-character review; no automatic deletion.

Row 16:
  Emoji with ZWJ preserved; valid representation.

Row 19:
  Malformed UTF-16; cannot generate release-grade text key.
```

### 33.2. Các quyết định phải tách

| Câu hỏi | Quyết định theo fixture |
| --- | --- |
| “NFC đã biến đổi được mọi chuỗi chưa?” | **Không:** row19 malformed UTF-16 |
| “Có bản ghi trái business format không?” | **Có:** row7 strict ORDER_ID |
| “Hai tên NFC giống nhau là cùng khách hàng?” | **Chưa biết:** candidate only |
| “Có thể chuyển toàn bộ dữ liệu sang NFKC không?” | **Không mặc định:** 3 pairs newly colliding |
| “Emoji và free text vô hình có cần xóa?” | **Không mặc định:** preserve/review |
| “Tập 20 rows đã được đánh giá ở code fixture?” | Có, trong phạm vi **20 synthetic observations** |
| “Đã chứng minh production source đầy đủ?” | **Chưa:** không có production manifest/evidence |
| “Đã publish business keys?” | **Không:** demo chỉ audit; không write sink |

**Nếu tổ chức quy định “mọi mã đơn hàng phải strict VALID và mọi source string phải well-formed” là critical gate cho toàn batch**, batch này phải **BLOCK** vì row7 và row19, dù normalization thành công trên 18 chuỗi khác và có hai cặp canonical equivalent. Nếu chỉ gate một phần, phải nêu **scope và exception** rõ. Đây là **minh họa policy**, không phải quy định mặc định của mọi hệ thống.

### 33.3. Cách báo cho data steward

> Tại profile NFC v1, batch tổng hợp 20 observations có 19 strings well-formed; một string có surrogate lỗi và một mã ORDER_ID bị sai whitelist. Có hai nhóm equivalent sau NFC và ba cặp chỉ trở thành tương đương nếu dùng NFKC. Chưa xác minh rằng các cặp này là cùng thực thể nghiệp vụ. Đề nghị giữ raw evidence, xử lý source validation trước khi release, và chỉ dùng compatibility folds như search candidates sau khi field owner duyệt.

### 33.4. Tại sao “chỉ cần gọi Normalizer” là thiếu?

Vì `Normalizer` không kiểm được **nguồn bytes sai, business identity, locale-specific casing, quyền truy cập, completeness, timeliness, approval và downstream effects**. Chúng thuộc các bước khác của pipeline chất lượng dữ liệu. Một chương trình Java tốt phải có **validation states, provenance, versioned profiles và khả năng không đưa ra kết luận khi chứng cứ thiếu**.

## 34. Ghi nhớ

Java cung cấp `java.text.Normalizer` để chuẩn hóa Unicode theo `NFC/NFD/NFKC/NFKD` và `Locale` để diễn đạt các quy tắc phụ thuộc ngôn ngữ trong thao tác như chuyển chữ hoa/thường. **NFC thống nhất các biểu diễn Unicode tương đương chuẩn tắc**, trong khi **NFKC còn gộp thêm compatibility characters** như fullwidth, NBSP và số khoanh tròn; phép gộp rộng hơn có thể làm mất các khác biệt quan trọng đối với mã định danh. `Locale.ROOT` tránh phụ thuộc default locale cho một số technical keys, nhưng không là full Unicode case folding hay bộ xác nhận identity.

Với văn bản tiếng Việt, việc thống nhất `Nguyễn` dạng dựng sẵn và tách dấu là hữu ích, nhưng **bỏ dấu/đổi `Đ` thành `D` không phải bước normalization canonical** và không tự chứng minh hai khách hàng cùng người. Các khoảng trắng đặc biệt, U+200B, ZWJ/ZWNJ, variation selectors, emoji, confusables và UTF-16/UTF-8 sai cấu trúc cần **những chính sách kiểm tra riêng**; không “làm sạch” bằng xóa mọi ký tự không nhìn thấy.

Trong fixture **DATA_QUALITY** gồm **20 chuỗi**, có **19 chuỗi well-formed UTF-16, 1 malformed**, **1 ORDER_ID sai format**, **2 trường cần review ký tự vô hình**, **2 nhóm NFC collisions** và **3 compatibility-only pairs**. Không có kết luận auto-merge hay phát hành production nào được đưa ra. Các con số chỉ kiểm quy tắc của ví dụ, không tự thay thế expected source manifest hoặc benchmark thực tế.

Quy trình đáng tin là **strict decode và well-formedness → chọn profile theo field/locale → NFC representation → optional search/compatibility features tách biệt → validity/collision/source coverage audit → business authority/approval → versioned publication và monitoring**. **Chuẩn hóa Unicode chỉ thực sự nâng chất lượng dữ liệu khi giữ được nguồn gốc, ngữ nghĩa, quyền truy cập và sự khác biệt giữa “giống nhau về cách viết” với “đúng là cùng một thực thể”.**











