# Kiểm tra tìm kiếm, sắp xếp và nhập liệu Unicode

> **Chương:** Quốc tế hóa  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK native, vòng đời, quyền, lưu trữ offline, background work và lựa chọn giải pháp đa nền tảng.  
> **Mục tiêu:** Thiết kế và kiểm chứng chức năng nhập liệu, tìm kiếm, so khớp và sắp xếp văn bản Unicode nhất quán trên Android, iOS, backend và dữ liệu ngoại tuyến; hiểu sự khác nhau giữa byte, code unit, Unicode scalar value và grapheme cluster; áp dụng normalization, locale-aware case/diacritic handling và collation có chủ đích; bảo vệ nội dung người dùng, cursor/IME state và dữ liệu đã lưu.  
> **Phạm vi:** Kotlin/Android Views/Jetpack Compose, Swift/UIKit/SwiftUI, database/search API, local index và server-side sorting. Code/SQL/dataset trong bài là ví dụ minh họa, chưa được biên dịch hoặc chạy trên project thật. Không có dữ liệu cá nhân hay hệ thống production nào được truy cập trong bước soạn bài.

**Tình huống mở đầu.** Ứng dụng FieldNotes cho phép nhân viên tìm báo cáo theo tên địa điểm, người phụ trách và từ khóa. Một người nhập `Café` nhưng kết quả lưu dưới dạng `Café` không xuất hiện; danh sách sắp xếp tên tiếng Việt đặt “Đặng” trước “Đào” không đúng mong đợi; một emoji gia đình bị cắt đôi khi người dùng xóa một ký tự; tìm kiếm tiếng Thổ Nhĩ Kỳ xử lý chữ `I` không như người dùng địa phương mong muốn. Những lỗi này không nhất thiết do “font Unicode”; chúng thường đến từ việc ứng dụng đánh đồng **byte, code unit, ký tự người dùng nhìn thấy, cách biểu diễn tương đương và quy tắc ngôn ngữ**.

Unicode giúp các hệ thống trao đổi văn bản từ nhiều ngôn ngữ, nhưng **Unicode không tự quyết định một ứng dụng phải tìm kiếm hay sắp xếp thế nào**. Cùng một chuỗi có thể có nhiều cách mã hóa tương đương; cùng một chữ có thể có cách viết hoa/thường theo locale; tìm kiếm có thể nhạy hoặc không nhạy dấu; thứ tự từ điển khác nhau theo ngôn ngữ; bàn phím còn giữ trạng thái composition chưa hoàn tất. Muốn kết quả đúng, phải định nghĩa rõ semantics ở UI, storage, index, API và server.

## 1. Unicode giải quyết điều gì trong ứng dụng di động?

### 1.1. Văn bản không phải là ASCII cộng thêm vài ký tự

ASCII chỉ biểu diễn một tập ký tự nhỏ. Ứng dụng quốc tế có thể gặp tiếng Việt có dấu, tiếng Thổ Nhĩ Kỳ, tiếng Đức, tiếng Hy Lạp, tiếng Ả Rập, chữ Hán, chữ Nhật, chữ Hàn, emoji và văn bản trộn nhiều hệ chữ. Một API hay database giả định “mỗi ký tự là một byte” sẽ hỏng khi gặp UTF-8 nhiều byte; giả định “mỗi ký tự là một UTF-16 unit” sẽ hỏng khi gặp scalar ngoài Basic Multilingual Plane; giả định “mỗi ký tự người dùng nhìn thấy là một scalar” sẽ hỏng với dấu kết hợp và emoji sequence.

### 1.2. Bốn khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ / hệ quả |
| --- | --- | --- |
| **Byte** | Đơn vị lưu trữ/truyền tải | UTF-8 của một chữ có thể gồm nhiều byte |
| **Code unit** | Đơn vị của encoding cụ thể | UTF-16 dùng 1 hoặc 2 code units cho một scalar |
| **Unicode scalar value** | Giá trị mã Unicode hợp lệ, ngoài surrogate range | Một emoji có thể là một scalar hoặc nhiều scalar |
| **Grapheme cluster** | Đơn vị văn bản mà người dùng thường cảm nhận là một ký tự | `é`, emoji có skin tone, cờ, family ZWJ sequence |

Grapheme cluster là khái niệm gần với “ký tự hiển thị” hơn, nhưng không nên gọi nó là glyph: font/rendering có thể vẽ một cluster bằng nhiều glyph hoặc ngược lại. Text shaping và layout là một lớp khác.

### 1.3. Ví dụ tiếng Việt: chữ có thể gồm base + combining mark

Chuỗi nhìn thấy là `é` có thể được biểu diễn:

- NFC: U+00E9 (LATIN SMALL LETTER E WITH ACUTE).
- NFD: U+0065 (LATIN SMALL LETTER E) + U+0301 (COMBINING ACUTE ACCENT).

Hai biểu diễn nhìn như nhau và có quan hệ **canonical equivalence**, nhưng byte/code unit sequence khác nhau. Tiếng Việt cũng có thể chứa chữ dựng sẵn và dấu kết hợp; không nên chỉ kiểm thử một dạng copy/paste.

### 1.4. Emoji có thể là một grapheme cluster gồm nhiều scalar

Ví dụ:

- `👍🏽`: emoji + skin-tone modifier.
- `🇻🇳`: hai regional indicator scalars tạo cờ.
- `👨‍👩‍👧‍👦`: nhiều emoji nối bởi ZERO WIDTH JOINER (ZWJ).
- `🏳️‍🌈`: variation selector và ZWJ sequence.

Xóa “một ký tự” theo byte, UTF-16 offset hoặc scalar có thể xóa một phần sequence, để lại dấu/emoji rời. Với thao tác người dùng như Backspace, chọn đoạn, đếm giới hạn hiển thị, ưu tiên **grapheme-aware APIs**.

### 1.5. Không phải mọi Unicode code point đều là văn bản nhìn thấy

Unicode có combining marks, variation selectors, joiners, format controls, bidirectional controls, zero-width characters và nhiều category khác. Một chuỗi có thể chứa ký tự không hiển thị nhưng ảnh hưởng so sánh, thứ tự hiển thị hoặc matching. Vì vậy:

- Không loại bỏ toàn bộ ký tự “không nhìn thấy” một cách mù quáng.
- Không tin chuỗi hiển thị giống nhau là cùng một identifier.
- Phải phân biệt text content, identifier, search key và display label.
- Cần kiểm tra ký tự điều khiển theo ngữ cảnh nhập liệu và bảo mật.

### 1.6. Unicode không định nghĩa quy tắc tìm kiếm sản phẩm

Unicode cung cấp mã và thuộc tính ký tự; **search semantics** là quyết định sản phẩm. Ví dụ, tìm `hoa` có nên khớp `hòa`, `hoá`, `hỏa`, `họa` không? Tìm `I` có khớp `ı` và `i` không? Tìm `resume` có khớp `résumé` không? Không có một câu trả lời đúng cho mọi field, ngôn ngữ và sản phẩm. Hãy ghi yêu cầu rõ trước khi chọn API.

## 2. UTF-8, UTF-16, scalar và grapheme cluster trong code

### 2.1. UTF-8 là encoding theo byte biến độ dài

UTF-8 biểu diễn scalar bằng 1–4 bytes. Một string có 10 Unicode scalars không nhất thiết có 10 bytes. Khi gửi JSON/HTTP, encoding phải thống nhất UTF-8 theo protocol; không tự cắt payload ở byte index giữa một sequence. Database column length có thể đo bytes hoặc characters tùy engine/type/collation; cần đọc semantics của hệ thống thực.

### 2.2. UTF-16 có surrogate pairs

Android/JVM `String` và nhiều API Apple/Foundation biểu diễn nội bộ theo UTF-16 semantics. Scalar ngoài BMP như nhiều emoji được biểu diễn bằng **surrogate pair** gồm hai code units. `String.length` trong Java/Kotlin trả số UTF-16 code units; không phải số grapheme clusters. Swift `String.count` đếm extended grapheme clusters theo semantics của Swift, trong khi `utf16.count` đếm UTF-16 code units.

### 2.3. Một chuỗi minh họa có số đếm khác nhau

Chuỗi `Aé👨‍👩‍👧‍👦`:

- UTF-8 bytes: phụ thuộc từng scalar/sequence, lớn hơn số scalar.
- Unicode scalar values: có nhiều scalar (chữ A, é, các emoji và ZWJ).
- UTF-16 code units: emoji scalars ngoài BMP dùng surrogate pairs.
- Grapheme clusters: người dùng thường nhìn thấy ba cụm: `A`, `é`, family emoji.

Đừng đưa ra “string length” mà không ghi **đơn vị**.

### 2.4. Kotlin/Java: length không phải số ký tự người dùng thấy

~~~kotlin
val text = "Aé👨‍👩‍👧‍👦"

val utf16Units = text.length
val codePoints = text.codePointCount(0, text.length)
val utf8Bytes = text.toByteArray(Charsets.UTF_8).size

println("UTF-16 units=$utf16Units")
println("Unicode scalars=$codePoints")
println("UTF-8 bytes=$utf8Bytes")
~~~

Các phép đếm trên đo ba đại lượng khác nhau; không có số nào tự động là “số ký tự cho phép nhập”. Với giới hạn 30 ký tự hiển thị, phải đếm grapheme clusters (ví dụ dùng ICU character BreakIterator hoặc API phù hợp), không dùng `text.length`.

### 2.5. Swift: String là collection của Character

~~~swift
let text = "Aé👨‍👩‍👧‍👦"

let graphemes = text.count
let scalars = text.unicodeScalars.count
let utf16Units = text.utf16.count
let utf8Bytes = text.utf8.count

print(graphemes, scalars, utf16Units, utf8Bytes)
~~~

`Character` của Swift biểu diễn extended grapheme cluster; `unicodeScalars`, `utf16`, `utf8` cho các view khác. Index của Swift `String` không phải integer offset; không lấy một `NSRange.location` UTF-16 rồi dùng như index grapheme mà không convert.

### 2.6. Regex và substring cũng phải chọn đơn vị

Regex engine có semantics riêng về Unicode properties, grapheme clusters và case-insensitive matching. Một regex `.` có thể match code unit/scalar/grapheme tùy engine/mode. Cắt substring bằng byte range có thể tạo UTF-8 không hợp lệ; dùng native range APIs hoặc ICU/Unicode-aware boundaries. Với backend đa ngôn ngữ, test cùng corpus trên client/server.

### 2.7. Độ dài field cần nêu rõ

| Ràng buộc | Dùng khi nào | Lưu ý |
| --- | --- | --- |
| Max UTF-8 bytes | Giới hạn payload/network/storage | Một ký tự có thể tốn nhiều bytes |
| Max UTF-16 code units | Tương thích API/protocol legacy | Emoji ngoài BMP chiếm hai units |
| Max Unicode scalars | Một số rule kỹ thuật | Combining marks vẫn là scalars riêng |
| Max grapheme clusters | Giới hạn theo trải nghiệm người dùng | Một cluster có thể gồm nhiều scalars |
| Max display width | Layout/UI | Phụ thuộc font, locale, shaping, không suy từ count |

Đặt riêng giới hạn backend (bytes) và UI (graphemes) nếu cần; UI có thể hiển thị “20/30 ký tự” nhưng request vẫn phải kiểm byte size trước gửi.

### 2.8. Cursor và selection offset không thể hoán đổi

Android EditText/InputConnection thường làm việc với UTF-16 offsets; UIKit UITextInput dùng positions/ranges, còn `NSRange` từ Foundation bridging thường đo UTF-16. Swift `String.Index` dùng grapheme-aware indexing. Khi format text hoặc highlight search match, phải convert ranges đúng hệ tọa độ; nếu không cursor có thể nhảy vào giữa surrogate pair/combining sequence.

## 3. Normalization và canonical equivalence

### 3.1. Vì sao cùng chữ có nhiều dạng lưu?

Unicode cho phép một số ký tự có thể được biểu diễn bằng scalar dựng sẵn (precomposed) hoặc base + combining marks. Input có thể đến từ keyboard, paste, browser, OCR, API, import CSV hoặc một app cũ; các nguồn này không nhất thiết tạo cùng sequence dù hiển thị tương đương.

### 3.2. NFC và NFD

- **NFC**: canonical decomposition rồi canonical composition khi có thể; thường cho dạng composed chuẩn hóa.
- **NFD**: canonical decomposition; tách các ký tự có thể phân rã thành base + combining marks.

Hai dạng hỗ trợ canonical equivalence theo Unicode normalization. NFC thường là lựa chọn thực dụng cho canonical storage/API text nếu hệ thống thống nhất, nhưng không phải “chuẩn hóa mọi thứ cho search” hay “loại dấu”.

### 3.3. NFKC và NFKD là compatibility normalization

Compatibility forms còn có thể biến đổi các ký tự tương thích như ligatures, full-width forms, superscripts hoặc presentation variants về dạng tương thích hơn. Đây có thể hữu ích trong một số search keys, nhưng có thể **xóa khác biệt có ý nghĩa** trong tên, ký hiệu, password, mã sản phẩm hoặc văn bản pháp lý. Không áp NFKC lên mọi nội dung gốc mà không có yêu cầu và review.

### 3.4. Ví dụ NFC/NFD trong Kotlin

~~~kotlin
import java.text.Normalizer

val composed = "\u00E9"          // é
val decomposed = "e\u0301"        // e + combining acute

val sameNfc =
    Normalizer.normalize(composed, Normalizer.Form.NFC) ==
    Normalizer.normalize(decomposed, Normalizer.Form.NFC)

println(sameNfc) // true
~~~

Đây là canonical comparison minh họa. Không thay giá trị gốc trước khi giữ bằng chứng user nhập hoặc ký dữ liệu; tạo normalized representation riêng khi cần.

### 3.5. Ví dụ NFC/NFD trong Swift

~~~swift
import Foundation

let composed = "\u{00E9}"
let decomposed = "e\u{0301}"

let sameCanonicalText =
    composed.precomposedStringWithCanonicalMapping ==
    decomposed.precomposedStringWithCanonicalMapping
~~~

Swift `String` equality có semantics Unicode-aware/canonical equivalence; nhưng equality của một API, database index hay protocol khác có thể có semantics riêng. Đừng giả mọi nơi tự normalize giống Swift.

### 3.6. Normalization không đồng nghĩa accent-insensitive

NFC biến `e + acute` thành `é` khi có thể; **không biến `é` thành `e`**. NFD tách dấu thành combining mark; chỉ khi search transform tiếp theo loại marks theo policy thì mới có accent-insensitive key. Việc bỏ dấu có thể làm nhập nhằng từ tiếng Việt; phải quyết định theo trường tìm kiếm và locale.

### 3.7. Normalize ở đâu?

Định nghĩa boundary rõ:

1. Khi nhận input, có thể canonical-normalize theo storage contract.
2. Khi tạo search key, dùng transform riêng, versioned, không phá display value.
3. Khi so identifier, dùng canonical policy/validation đã định nghĩa.
4. Khi ký payload/hash, phải ký bytes theo canonical protocol; không tùy tiện normalize sau khi ký.
5. Khi import/export, giữ provenance/original text nếu nghiệp vụ cần exact source.

### 3.8. Idempotence là invariant quan trọng

Một normalization function hợp lệ theo cùng form nên ổn định khi áp dụng lại: `NFC(NFC(x)) = NFC(x)`. Test điều này cùng round-trip encode/decode, copy/paste, sync offline và migration. Nếu app A normalize NFC nhưng backend B lưu nguyên NFD, hai phía có thể tạo duplicate search keys hoặc unique constraint khác nhau.

### 3.9. Không normalize password hoặc signed opaque token tùy tiện

Password, API token, signature input và opaque identifiers phải tuân theo contract authentication/cryptographic protocol. Việc tự trim, lowercase, strip marks hoặc NFKC có thể đổi secret người dùng nhập, tạo collision hoặc làm chữ ký không hợp lệ. Nếu authentication standard có normalization rule, thực hiện đúng phiên bản/chuẩn đã chọn ở cả client và server.

### 3.10. Unicode version có thể ảnh hưởng behavior

Unicode/ICU/CLDR versions được cập nhật theo OS, runtime, database và SDK. Một version mới có thể thêm characters/properties hoặc thay collation data. Ghi runtime/OS/ICU/DB collation version khi điều tra thay đổi search/sort sau OS update; test corpus đa phiên bản thay vì assume output không đổi vĩnh viễn.

## 4. Case mapping, case folding và locale

### 4.1. Lowercase không phải một phép biến đổi phổ quát

Chuyển chữ hoa/thường phụ thuộc quy tắc ngôn ngữ và đôi khi phụ thuộc vị trí trong từ. `String.lowercase()` không luôn tương đương Unicode case folding; lowercasing theo locale thiết bị cũng có thể tạo kết quả khác khi user đổi language settings. Nếu dùng lowercase để tạo key so khớp, cần **locale/policy ổn định** và cùng implementation ở server.

### 4.2. Trường hợp chữ I trong tiếng Thổ Nhĩ Kỳ

| Ký tự | Mô tả | Lowercase theo Turkish |
| --- | --- | --- |
| `I` U+0049 | Latin capital I không chấm | `ı` U+0131 (dotless i) |
| `İ` U+0130 | Latin capital I có chấm | `i` U+0069 |
| `i` U+0069 | Latin small i | `i` |
| `ı` U+0131 | Latin small dotless i | `ı` |

Nếu server tạo key theo locale root còn iOS tạo key theo Turkish, search có thể không khớp. Hãy chọn semantics: tìm kiếm theo locale của người dùng, hay matching identifier bất biến. Hai bài toán cần hai keys/rules khác nhau.

### 4.3. Case folding dành cho caseless matching

Unicode case folding được thiết kế để so khớp không phân biệt hoa/thường, có thể mở rộng một ký tự thành nhiều ký tự. Ví dụ `ß` (German sharp s) có full case fold thành `ss`; Greek sigma có dạng thường `σ` và final sigma `ς` với semantics folding phù hợp. Không tự viết `lowercase().replace(...)` để thay thế toàn bộ Unicode folding.

### 4.4. Lowercase display khác case-insensitive equality

Tên hiển thị cần giữ casing do người dùng nhập (hoặc formatting theo locale); search key có thể casefold riêng. Không ghi đè tên `McDONALD`, `iPhone`, `İstanbul` thành dạng lowercase chỉ vì index search. Tách:

- `display_value`: nguyên văn/canonical storage theo contract.
- `search_key`: transformed representation có version/policy.
- `identifier_key`: rule so identifier riêng, không tự dùng search key.

### 4.5. Kotlin: locale-sensitive lowercasing có chủ đích

~~~kotlin
import java.util.Locale

val city = "İSTANBUL"
val turkish = city.lowercase(Locale.forLanguageTag("tr"))
val root = city.lowercase(Locale.ROOT)

println(turkish) // locale-specific result
println(root)    // locale-independent root mapping
~~~

Ví dụ chỉ minh họa lowercasing; không phải thay thế đầy đủ cho Unicode full case folding. Dùng ICU/Unicode case-fold implementation phù hợp khi cần caseless matching xuyên nền tảng.

### 4.6. Swift: locale rõ ràng trong phép chuyển casing

~~~swift
import Foundation

let city = "İSTANBUL"
let tr = Locale(identifier: "tr")
let loweredForDisplay = city.lowercased(with: tr)
~~~

Foundation cung cấp API locale-aware; behavior phụ thuộc ICU/Foundation/OS version. Không dùng `Locale.current` để tạo primary key lâu dài vì user có thể đổi locale sau khi đã lưu dữ liệu.

### 4.7. Identifier nên có policy riêng

Username, email, SKU, workspace slug và external ID không nhất thiết có cùng case semantics. Email local-part và domain có quy tắc riêng; không tùy tiện lowercase toàn bộ địa chỉ theo ý app nếu provider/backend có contract khác. SKU có thể case-insensitive nhưng vẫn phân biệt dấu; tên người dùng thường cần giữ display spelling. Viết rule ở API/schema và test mọi client.

### 4.8. Case mapping có thể đổi độ dài

Một ký tự có thể chuyển thành nhiều characters trong một số casing/folding rules. Không dùng offset trước transform để highlight kết quả sau transform; giữ mapping từ normalized search key về original range hoặc tính lại ranges bằng API phù hợp. Nếu không, kết quả tìm kiếm có thể highlight lệch hoặc cắt giữa grapheme cluster.

### 4.9. Locale không nên lấy tùy tiện từ timezone

Timezone không đồng nghĩa ngôn ngữ. Một người ở Việt Nam có thể dùng app English; một người dùng Turkish ở Đức vẫn cần Turkish collation. Chọn locale theo app/user preference, có fallback rõ; timezone dùng cho ngày/giờ, không quyết định casing hay sort order.

## 5. Diacritic sensitivity và semantics tìm kiếm

### 5.1. Case-insensitive và diacritic-insensitive là hai lựa chọn khác nhau

Search có thể:

- Nhạy hoa/thường, nhạy dấu.
- Không nhạy hoa/thường, nhưng nhạy dấu.
- Không nhạy hoa/thường và không nhạy một số dấu.
- Có rule riêng theo ngôn ngữ/field.

Không gọi tất cả là “normalize search”. Tạo contract cho từng loại field và UX.

### 5.2. Tiếng Việt cần phân biệt tone marks và vowel shape

Tiếng Việt có dấu thanh (sắc, huyền, hỏi, ngã, nặng) và dấu cấu tạo nguyên âm/chữ (ă, â, ê, ô, ơ, ư, đ). Nếu NFD rồi bỏ **mọi** combining marks, có thể làm `ă/â` gần thành `a`, `ơ/ô` gần thành `o`, và bỏ dấu thanh; nhiều từ khác nghĩa sẽ cùng search key. Ví dụ `ma, má, mà, mả, mã, mạ` đều có thể bị gộp nếu loại hết dấu. Đây là quyết định UX cần nêu rõ, không phải thao tác vô hại.

Riêng chữ `đ/Đ` là chữ cái riêng, không tự canonical-decompose thành `d/D` chỉ bằng NFD. Nếu sản phẩm muốn truy vấn không dấu map `đ` sang `d`, phải thêm explicit language-specific mapping vào search policy và test collisions; không cho rằng xóa combining marks là đủ.

### 5.3. Chọn mức tìm kiếm theo mục đích

| Field | Gợi ý semantics | Lý do |
| --- | --- | --- |
| Tên người/địa điểm | Có thể cho accent-insensitive fallback nhưng giữ exact ranking | Người dùng có thể gõ không dấu |
| Nội dung văn bản | Tokenization/search policy theo ngôn ngữ, giữ bản gốc | Dấu có thể thay nghĩa |
| Password/secret | Exact theo authentication contract | Không fold/strip marks |
| Mã sản phẩm | ASCII/Unicode allowlist theo spec, case rule rõ | Tránh collision/identifier spoof |
| Search log/debug IDs | Exact opaque key | Không dùng locale compare |
| Tên hiển thị | Giữ original spelling | Không biến đổi dữ liệu người dùng |

### 5.4. Accent-insensitive key phải là trường dẫn xuất

Không overwrite tên gốc. Tạo search key:

~~~text
display_name = "Café Đặng"
canonical_name = NFC(display_name)
search_key_v1 = transform(canonical_name, approved locale/policy)
~~~

Nếu policy thay đổi, version key để rebuild index. Giữ nguyên `display_name` cho UI, accessibility, export và audit. Search key không được dùng làm giá trị trả về.

### 5.5. Accent folding không chỉ là xóa U+0300–U+036F

Combining marks thuộc nhiều Unicode blocks, không chỉ Combining Diacritical Marks block cơ bản. Dấu có thể nằm trong Supplementary planes; một số characters không decomposed theo cách mong đợi; ligatures và language-specific mappings khác nhau. Regex xóa range hẹp dễ bỏ sót; regex xóa tất cả marks có thể phá chữ cần giữ. Dùng ICU/locale-aware collation hoặc transformation đã được xác định, có test corpus.

### 5.6. Search fallback có thể dùng nhiều mức

Ví dụ ranking:

1. Exact normalized match.
2. Case-insensitive exact.
3. Diacritic-insensitive match theo policy.
4. Prefix/token match.
5. Fuzzy/typo match nếu sản phẩm cần.

Không nhất thiết biến tất cả thành cùng một key; exact match nên thường xếp trên fuzzy match. Nếu hai record có cùng folded key, tie-break bằng ranking/recency/ID đã định nghĩa.

### 5.7. iOS Foundation search options

~~~swift
import Foundation

let query = "cafe"
let candidate = "Café"

let matches = candidate.range(
    of: query,
    options: [.caseInsensitive, .diacriticInsensitive],
    locale: Locale(identifier: "fr")
) != nil
~~~

Đây là ví dụ search substring locale-aware; nó không tạo persistent search index, không bảo đảm server dùng cùng rule, và không nên áp dụng lên password/identifier. Kiểm behavior trên OS versions được hỗ trợ.

### 5.8. Android ICU Collator cho search comparison

~~~kotlin
import android.icu.text.Collator
import java.util.Locale

val collator = Collator.getInstance(Locale.forLanguageTag("fr"))
collator.strength = Collator.PRIMARY
collator.decomposition = Collator.CANONICAL_DECOMPOSITION

val equivalentForThisCollation = collator.compare("cafe", "Café") == 0
~~~

`PRIMARY` thường bỏ qua một số khác biệt secondary/tertiary như dấu/case tùy locale tailoring; behavior chính xác phụ thuộc ICU/locale data. Không suy rằng tất cả locale sẽ so như tiếng Pháp. Nếu dùng API ICU Android, kiểm min API/ICU version và fallback trên các OS cũ.

### 5.9. Không dùng collator equality làm unique constraint

Hai tên có thể so bằng 0 theo primary strength nhưng vẫn là hai người/địa điểm khác nhau. Collation search/sort không phải unique identifier rule. Database unique index cần key/constraint có semantics rõ và review collision. Nếu business muốn tránh duplicate tên gần giống, đó là fuzzy duplicate detection, cần UX confirm và không tự merge records.

### 5.10. Vietnamese search: dấu không dấu có thứ tự ưu tiên

Ví dụ người dùng tìm `hoa`, kết quả có thể gồm `hoa`, `hòa`, `hoà`, `hóa`, `hỏa`, `họa`. Nếu app hỗ trợ gõ không dấu, có thể đưa exact `hoa` trước, sau đó accent-folded candidates theo rank. Cần quyết định có phân biệt `ă/â` với `a` không; nếu không, `ban/bân/băn` có thể bị gộp. Đừng khẳng định một rule chung phù hợp mọi người dùng Việt.

### 5.11. Fuzzy search không thay normalization

Edit distance/token similarity có thể giúp typo, nhưng nếu tính trên UTF-16 code units hoặc bytes sẽ đếm sai emoji/diacritics. Fuzzy matching cần operate trên grapheme/token/linguistic units đã chọn, có threshold theo locale và chống kết quả quá rộng. Chỉ bật ở trường hợp cần; tìm kiếm tên chính xác, mã, ID nên có exact path riêng.

### 5.12. Search contract nên công bố cho người dùng

Nêu rõ search có bỏ qua hoa/thường, dấu, khoảng trắng, punctuation hay không; hỗ trợ prefix/substring; có hỗ trợ tiếng Việt không dấu; cách xử lý IME chưa commit; ranking exact vs fuzzy. Điều này giúp QA viết expected results và support giải thích vì sao hai từ nhìn gần giống không nhất thiết match.

## 6. Collation: sắp xếp theo ngôn ngữ, không theo mã ký tự

### 6.1. Lexicographic code point order không phải thứ tự từ điển

Sort theo Unicode scalar/UTF-8 bytes có thể ổn cho opaque IDs, nhưng không đáp ứng thứ tự ngôn ngữ. Collation xác định mức so sánh: base letter, accent/diacritic, case và các khác biệt khác theo locale tailoring. Hai chuỗi có thể được xem là tương đương ở một strength nhưng khác ở strength khác.

### 6.2. Các strength phổ biến của ICU

| Strength | Khác biệt thường được xét | Cách hiểu khái quát |
| --- | --- | --- |
| Primary | Base letters | Các khác biệt accent/case thường bị bỏ qua |
| Secondary | Accent/diacritics | Thêm một mức phân biệt dấu |
| Tertiary | Case/variants | Phân biệt thêm hoa/thường hoặc variant theo locale |
| Quaternary | Một số biến thể như punctuation ở cấu hình phù hợp | Dùng khi cần phân biệt sâu hơn |
| Identical | Code point sequence sau các mức trên | Tie-break gần với exact representation |

Chi tiết phụ thuộc tailoring và collator configuration; không map máy móc primary = “không dấu” cho mọi ngôn ngữ.

### 6.3. Locale ảnh hưởng thứ tự

Thứ tự của `ä`, `å`, `æ`, `ö`, `ß`, `ı`, `đ` có thể khác theo locale và collation version. Không sort theo locale developer máy đang dùng rồi cho rằng kết quả giống user ở locale khác. Với danh sách tên, chọn locale hiển thị; với IDs/keys, dùng deterministic binary/ordinal comparator riêng.

### 6.4. Android Collator

~~~kotlin
import android.icu.text.Collator
import java.util.Locale

val locale = Locale.forLanguageTag("vi")
val collator = Collator.getInstance(locale).apply {
    strength = Collator.TERTIARY
    decomposition = Collator.CANONICAL_DECOMPOSITION
}

val names = listOf("Đào", "Đặng", "An", "Ánh")
val sorted = names.sortedWith { a, b -> collator.compare(a, b) }
~~~

Đây là minh họa. Android API level/runtime ICU version có thể khác; nếu app hỗ trợ OS cũ cần xác định ICU4J/platform alternatives và test locale data. Không hardcode output order trong một test dùng runtime version bất kỳ nếu expected phụ thuộc CLDR/ICU version.

### 6.5. iOS localized sorting

~~~swift
let names = ["Đào", "Đặng", "An", "Ánh"]
let sorted = names.sorted {
    $0.localizedCompare($1) == .orderedAscending
}
~~~

`localizedCompare` dùng localized comparison phù hợp current locale/context; khi cần locale cụ thể và control options, dùng Foundation compare APIs có `Locale`. Nếu cần kết quả deterministic giữa client/server, server nên là nơi có thẩm quyền cho ordering hoặc cả hai dùng collation data/version tương thích.

### 6.6. Stable sort và deterministic tie-break

Collator có thể xem hai chuỗi tương đương ở strength được chọn. Stable sort giữ thứ tự đầu vào của các item bằng nhau, nhưng đầu vào từ pagination/replication có thể đến khác thứ tự trên hai thiết bị. Để deterministic, thêm tie-break key (ví dụ canonical opaque record ID) sau localized compare:

~~~text
compareLocalized(a.name, b.name, locale)
if equal:
    compareOpaqueId(a.id, b.id)
~~~

Opaque ID dùng ordinal/binary comparison, không dùng locale comparator. Nếu UX muốn tie-break theo created time, nêu rõ và xử lý timestamp null/precision.

### 6.7. Numeric sorting khác string sorting

`Item 2` thường nên đứng trước `Item 10` trong natural/numeric sort, nhưng lexical sort có thể đặt `10` trước `2`. Chọn numeric collation khi phù hợp; test số ASCII, full-width digits, locale grouping, dấu âm/thập phân và số nằm trong text. Không parse mọi chuỗi thành số nếu dữ liệu có mã như `0012` mà leading zero có nghĩa.

### 6.8. Punctuation, whitespace và symbols

Collation có thể bỏ qua/đặt mức khác nhau cho dấu gạch, apostrophe, khoảng trắng, symbol. Tìm `O'Neil`, `O’Neil`, `oneil` có nên match? Sort `Jean-Luc` và `Jean Luc` thế nào? Đây là product policy, không nên tự strip punctuation toàn cục vì có thể làm các mã/định danh collision.

### 6.9. Null/empty và missing values

Danh sách có tên `null`, empty string, whitespace-only và invalid legacy value cần vị trí rõ: lên đầu/cuối hay group riêng. Database `NULLS FIRST/LAST` có thể khác mặc định giữa engines. Hãy định nghĩa cho UI và server API; không chuyển null thành chuỗi literal `"null"` để sort.

### 6.10. Collation keys chỉ dùng trong đúng version/config

Một collation key là representation tối ưu để so/sort, không phải display text hay permanent ID. Nó phụ thuộc locale, strength, tailoring và collation data version. Nếu lưu key trong DB index, phải lưu metadata/version hoặc rebuild index khi thay locale/ICU policy. Không gửi collation key như text cho người dùng hoặc dùng làm identifier.

### 6.11. Search ranking và sort order không nhất thiết cùng thuật toán

Search có thể ưu tiên exact/prefix/recency/relevance; browse list có thể sort alphabetically. Một `Collator.compare(a,b)==0` không có nghĩa hai records phải gộp thành một search result. Giữ unique records, ranking signal và deterministic tie-break tách biệt.

### 6.12. Đổi locale có thể yêu cầu re-sort/re-index

Khi user đổi app language, danh sách localized có thể cần sort lại; search key theo locale cũng có thể cần rebuild. Không xóa dữ liệu hoặc đổi identifier. Cache sort keys gắn locale + collation version; invalidate khi một thành phần thay đổi. Offline mode cần giữ policy nhất quán cho đến khi server response có authoritative order.

## 7. Nhập liệu qua IME: không can thiệp khi composition chưa hoàn tất

### 7.1. Bàn phím có thể gửi một chuỗi nhiều bước

Với nhiều ngôn ngữ, người dùng không nhập một ký tự hoàn chỉnh trong một lần. IME có thể tạo **composing/marked text** trước, cập nhật candidate, rồi commit kết quả cuối. Ví dụ bộ gõ tiếng Việt kiểu Telex có thể thay đổi chuỗi khi gõ `a`, `s`, `w`; Japanese/Chinese IME tạo composition và candidate selection; Korean Hangul có thể ghép jamo thành syllable; speech/handwriting input cũng có trạng thái trung gian.

### 7.2. Vì sao normalize trong mỗi keystroke làm hỏng input?

Nếu app tự NFC/NFD/strip marks, lowercase hoặc rewrite text trong lúc IME đang composing, nó có thể:

- Xóa composing span/marked range.
- Làm IME mất candidate hoặc commit sai.
- Đẩy cursor về cuối/đổi selection.
- Tạo vòng lặp text change giữa app và keyboard.
- Làm người dùng không thể gõ dấu, kana hoặc Hangul.

**Đừng sửa text đang composing** trừ khi API/IME contract cho phép và đã test kỹ. Thường áp validation/normalization sau khi composition commit hoặc khi submit.

### 7.3. Android InputConnection và composing text

Android IME giao tiếp qua `InputConnection`; các lệnh như `setComposingText`, `setComposingRegion`, `commitText` biểu diễn quá trình composition. TextView/EditText/Compose text field có cơ chế quản lý composition. Một watcher viết lại `Editable` sau mỗi callback có thể xóa composing spans hoặc thay đổi selection.

### 7.4. Android: không rewrite chuỗi mỗi lần text thay đổi

~~~kotlin
// Illustrative validation boundary, not an IME implementation.
fun validateCommittedSearchQuery(
    rawText: String,
    hasComposingRegion: Boolean
): String? {
    if (hasComposingRegion) return null
    val canonical = java.text.Normalizer.normalize(
        rawText, java.text.Normalizer.Form.NFC
    )
    return canonical.takeIf { it.isNotBlank() }
}
~~~

Ví dụ biểu diễn **thời điểm gọi** validation; app thật cần lấy composing state từ text input API đang dùng. Không dùng `takeIf` như cơ chế cắt giới hạn ký tự. Trong Jetpack Compose, giữ state/selection/composition theo API `TextFieldValue` hoặc `TextFieldState` của version đang dùng; đừng tạo lại state mỗi recomposition.

### 7.5. iOS UITextInput marked text

UIKit cung cấp `markedTextRange` để biểu thị text đang được IME đánh dấu/composing. Trong khi range này tồn tại, tránh rewrite toàn bộ `text`, gọi `unmarkText()` hoặc áp validation destructive. SwiftUI TextField cũng phụ thuộc hệ thống input; binding update không nên trim/normalize liên tục khi user đang nhập.

### 7.6. iOS: kiểm tra composition trước validation

~~~swift
func committedQuery(from textField: UITextField) -> String? {
    guard textField.markedTextRange == nil else {
        return nil // IME composition is still active.
    }
    let raw = textField.text ?? ""
    let canonical = raw.precomposedStringWithCanonicalMapping
    return canonical.trimmingCharacters(in: .whitespacesAndNewlines)
}
~~~

Đây là helper được gọi ở **validation boundary** như Search/Submit; không gắn để sửa text mỗi lần `editingChanged`. Trim có thể không phù hợp mọi query (leading/trailing spaces có thể có ý nghĩa); phải quyết định theo field. Không tự gọi `unmarkText()` để ép commit khi user chưa chọn candidate.

### 7.7. Text change callback không luôn là một lần gõ

Paste, dictation, autofill, accessibility input, hardware keyboard, drag/drop và IME có thể thay đổi nhiều characters một lần. Đừng suy `onValueChange` tương đương “một keypress”. Test các đường input khác nhau và chỉ phát analytics/action khi đúng event semantics, tránh duplicate validation.

### 7.8. Cursor/selection cần được bảo toàn

Nếu transform text sau commit (ví dụ NFC), selection offsets trước/sau có thể không còn tương ứng vì số code units thay đổi. Tính range mapping hoặc đặt cursor theo grapheme boundary có chủ đích; không dùng `selection.location + 1` cho mọi input. Khi chỉ validate, tốt nhất không rewrite text hiển thị nếu không cần.

### 7.9. Android selection offset và UTF-16

`Selection.getSelectionStart(Editable)` và `getSelectionEnd` thường trả UTF-16 offsets. Khi tìm range grapheme để xóa/replace, convert đúng. Backspace với emoji family có thể gồm nhiều code units/scalars; một thao tác delete cần theo grapheme boundary hoặc để text input framework xử lý.

### 7.10. iOS NSRange và Swift String.Index

`NSRange` từ UIKit/Foundation thường đo UTF-16; Swift `String.Index` không phải offset integer. Dùng `Range(nsRange, in: string)` để chuyển khi phù hợp, và ngược lại `NSRange(range, in: string)` cho API Foundation. Không dùng `string.index(string.startIndex, offsetBy: nsRange.location)` vì đang trộn hệ tọa độ.

### 7.11. Không validate theo ASCII whitelist trừ khi field yêu cầu

Regex `^[A-Za-z0-9 ]+$` làm tên người/địa điểm có dấu, chữ Cyrillic, CJK và nhiều ký tự hợp lệ bị từ chối. Nếu field là machine identifier, allowlist ASCII có thể đúng theo spec; nếu là natural-language text, dùng Unicode properties/length policy và server validation phù hợp. Validation phải an toàn với bidi/control characters nhưng không xóa ngôn ngữ hợp lệ.

### 7.12. Max length phải đo đúng đơn vị

UI nói “tối đa 30 ký tự” nên xác định là 30 grapheme clusters hay bytes. Nếu user nhập 30 emoji family, code units có thể lớn hơn nhiều; nếu chỉ đo graphemes thì request vẫn có thể vượt byte limit. Cho feedback rõ và tránh cắt giữa cluster. Server phải enforce giới hạn bytes/payload như một invariant độc lập.

### 7.13. Composition và validation async

Nếu app gọi API gợi ý tìm kiếm mỗi lần text thay đổi, composition có thể gửi query chưa hoàn tất và tạo nhiều requests. Chỉ gửi sau commit/debounce theo policy, cancel stale requests, giữ generation ID để response cũ không ghi đè query mới. Khi locale/input changes, invalidate result theo đúng query + locale + filter.

### 7.14. Test bàn phím thực tế

Simulator có thể không có cùng third-party keyboards, language packs hoặc candidate behavior như thiết bị thật. Kiểm ít nhất keyboard mặc định và các IME/locale được sản phẩm hỗ trợ trên physical devices; ghi OS/build/keyboard version. Không yêu cầu người dùng chuyển keyboard hoặc tắt accessibility để né lỗi input.

## 8. Thiết kế search pipeline và index Unicode

### 8.1. Giữ raw/display text và search representation riêng

Một search record nên có:

~~~text
record_id             stable opaque identifier
display_text          original/canonical user-visible text
normalized_text       canonical normalization (e.g. NFC)
search_key_exact      case policy for exact matching
search_key_folded     optional locale/policy-specific fallback
search_key_version    transformation/index version
language_tag          language metadata if known
~~~

Không cần lưu tất cả fields nếu không phục vụ query; nguyên tắc là **không dùng search key làm nội dung hiển thị hoặc source of truth**. Nếu text nhạy cảm, cân nhắc search service/index access control và encryption/retention.

### 8.2. Tokenization phụ thuộc ngôn ngữ

Tách từ bằng dấu cách không đủ cho mọi hệ chữ. Chinese/Japanese không luôn phân tách từ bằng whitespace; Thai/Lao có segmentation riêng; compound words tiếng Đức/Scandinavian có quy tắc riêng; emoji/punctuation có thể là token tùy sản phẩm. Dùng tokenizer/search engine phù hợp locale và domain. Không tự cắt từng UTF-16 char rồi gọi là token.

### 8.3. Prefix, substring và full-text là ba truy vấn khác nhau

- **Prefix:** `đặng` match từ bắt đầu bằng `đặng`; index trie/B-tree/search prefix phù hợp.
- **Substring:** match đoạn ở giữa; cần n-gram/trigram hoặc index hỗ trợ.
- **Full-text:** tokenization, stemming, ranking và language analyzers.

Không chạy `LIKE '%query%'` trên mọi row lớn rồi cho rằng search scalable; cũng không dùng stemming cho mã định danh.

### 8.4. Stemming/lemmatization không thay normalization

Stemming đưa biến thể từ về stem theo language analyzer; lemmatization hướng tới lemma. Chúng khác canonical normalization, case folding và accent folding. Ví dụ tìm từ có thể cần stemming, nhưng tên riêng hoặc mã report không nên tự stemming. Ghi analyzer/language version để biết vì sao kết quả thay sau server upgrade.

### 8.5. Search key phải version hóa

Nếu `search_key_v1` loại toàn bộ marks nhưng `v2` giữ vowel-shape marks và chỉ bỏ tone marks theo policy, phải rebuild index có kiểm soát. Trong quá trình rollout có thể dual-read/dual-write tạm thời; không so keys của hai version như cùng semantics. Lưu `normalization_version`, `casefold_version`, `locale/analyzer_version` khi cần điều tra.

### 8.6. Highlight kết quả phải map về display text

Search engine có thể trả offsets trên normalized/tokenized text, còn UI hiển thị original text. NFC/NFD, casefold expansion và accent folding làm offset khác nhau. Cần API trả original spans hoặc mapping từ transformed ranges về original grapheme boundaries; không tô sáng bằng cách cắt display string theo offset của search key.

### 8.7. Kotlin: tạo canonical text và grapheme count

~~~kotlin
import java.text.BreakIterator
import java.text.Normalizer
import java.util.Locale

fun canonicalText(raw: String): String =
    Normalizer.normalize(raw, Normalizer.Form.NFC)

fun graphemeCount(text: String, locale: Locale = Locale.ROOT): Int {
    val iterator = BreakIterator.getCharacterInstance(locale)
    iterator.setText(text)
    var count = 0
    var boundary = iterator.first()
    while (true) {
        val next = iterator.next()
        if (next == BreakIterator.DONE) break
        if (next > boundary) count++
        boundary = next
    }
    return count
}
~~~

Android ICU `BreakIterator` là lựa chọn tốt khi có API phù hợp; `java.text.BreakIterator` trên runtime có thể khác ICU behavior/version, nhất là emoji grapheme support trên OS cũ. Nếu cần đúng Unicode grapheme conformance, kiểm Unicode version/runtime hoặc dùng ICU4J đã được chọn. Không dùng `graphemeCount` làm security limit duy nhất; enforce payload bytes riêng.

### 8.8. Swift: canonical search input

~~~swift
import Foundation

func canonicalText(_ raw: String) -> String {
    raw.precomposedStringWithCanonicalMapping
}

func graphemeCount(_ text: String) -> Int {
    text.count
}
~~~

Swift `String.count` đo Character/grapheme semantics của Swift runtime. Nếu server dùng ICU Unicode version khác, kết quả segmentation/collation có thể chênh ở characters mới; không dùng số này thay byte limit API.

### 8.9. Search key demo không phải production universal transform

~~~kotlin
fun makeExactCaseInsensitiveKey(raw: String): String {
    val nfc = Normalizer.normalize(raw, Normalizer.Form.NFC)
    return nfc.lowercase(Locale.ROOT)
}
~~~

Hàm trên chỉ tạo một **demo key** với NFC + root lowercase; nó **không** full Unicode casefold, không xử lý diacritics, không tokenize và không phù hợp cho Turkish locale-specific search/identifier. Production phải thay bằng policy/analyzer được duyệt và test cùng server.

### 8.10. Query escaping và parameterization

Không nối chuỗi user query trực tiếp vào SQL/FTS expression hoặc regex. Dùng parameterized SQL, escape query language operators theo API search engine, giới hạn length/complexity và timeout. Search text Unicode không tự miễn khỏi injection; các ký tự quote, wildcard, combining marks hay bidi controls vẫn có thể ảnh hưởng parser/rendering.

### 8.11. Search empty/whitespace-only queries

Xác định trim policy: `"  café  "` có thể trim cho search, nhưng text body người dùng nhập không nên trim tùy tiện. Query chỉ gồm zero-width/format chars hoặc whitespace cần kết quả/validation rõ. Không gửi full-table search khi query rỗng; tránh trả toàn bộ dữ liệu restricted chỉ vì normalized key rỗng.

### 8.12. Ranking exact trước fallback

Một kết quả exact `Đặng` nên có thể đứng trên `Dang` nếu product yêu cầu; một accent-insensitive fallback không nên lấn exact match. Tạo rank buckets (exact, casefolded, diacritic-folded, prefix, fuzzy), rồi deterministic sort trong bucket. Đừng cộng các weights mơ hồ mà không kiểm test corpus và relevance.

### 8.13. Search result pagination cần stable ordering

Nếu sort key không unique, records bằng nhau có thể đổi trang khi data mới đồng bộ. Dùng composite order `localized_sort_key + stable_id`, cursor pagination theo tuple, và snapshot/version nếu cần consistency. Offset pagination với mutable locale sort có thể duplicate/skip items khi user chuyển locale hoặc index rebuild.

### 8.14. Search offline và đồng bộ

Local SQLite/Room/Core Data/Realm index có thể chưa được rebuild sau update app; server index có analyzer/ICU khác. Ghi `index_version`, hỗ trợ rebuild incremental/background, giữ raw text và không block main thread. Khi offline, hiển thị kết quả theo local policy rõ; khi online server trả kết quả khác, không tự xóa record local. Test search cùng query trên local/server với fixture và công bố expected divergence nếu versions khác.

## 9. Sort và search consistency giữa Android, iOS và backend

### 9.1. Xác định ai có thẩm quyền cho thứ tự cuối

Nếu API trả một trang đã sort, client không nên sort lại từng page bằng collator locale khác rồi làm pagination sai. Nếu app cho người dùng sort local, server cần nhận `sort=localized_name`, locale và deterministic tie-break hoặc trả đủ dataset có giới hạn. Một sản phẩm có thể hỗ trợ nhiều sort modes, nhưng API contract phải ghi mode.

### 9.2. Locale của UI khác locale của dữ liệu

Một account dùng English UI nhưng tìm địa danh tiếng Việt; collation có thể theo locale UI, locale nội dung hoặc preference riêng. Định nghĩa rõ. `language_tag` của text là metadata hữu ích nhưng không chắc chính xác (tên riêng/chuỗi ngắn khó detect); không auto language-detect từng record rồi sort mỗi nhóm bằng rule khác nếu UX không yêu cầu.

### 9.3. Backend/database collation phải được xác minh

Database có collation mặc định theo cluster/database/column, khác nhau giữa môi trường. Một query `ORDER BY name` có thể thay kết quả sau migration/engine upgrade. Kiểm collation của **column/index/query**, Unicode/ICU version và null ordering; không giả database sort là universal Unicode order.

### 9.4. Server sort key và client locale sort

Nếu server là source of truth, server có thể trả `sort_position` hoặc ordered page; client giữ order đó. Nếu client sort local, dùng collator locale đã chọn và tie-break stable ID. Tránh gửi raw collation keys giữa ICU versions khác nhau; key bytes thường không portable/version-neutral.

### 9.5. Deterministic API sort contract

~~~json
{
  "sort": {
    "field": "display_name",
    "locale": "vi",
    "strength": "tertiary",
    "nulls": "last",
    "tie_break": "record_id_ordinal",
    "collation_version": "server-defined"
  }
}
~~~

Đây là JSON **hợp đồng minh họa**, không phải schema chuẩn cho mọi backend. Không nhất thiết expose strength/version cho end user; API có thể chỉ expose `sort=name` và server quản lý config. Quan trọng là client/server biết behavior nào authoritative và pagination ổn định.

### 9.6. Natural sort và numeric fields

Nếu tên là `Room 2`, `Room 10`, có thể dùng numeric collation. Nếu `Room 02` và `Room 2` là mã khác nhau, numeric compare có thể tie; thêm exact tie-break. Với số đo, lưu numeric value tách localized display formatting (ví dụ decimal comma); không sort theo chuỗi đã format.

### 9.7. Sort ngày/giờ không phải sort chuỗi hiển thị

Ngày hiển thị `03/04/2026` mơ hồ theo locale; sort dựa timestamp/structured date, render theo locale. Với timezone, local date có thể khác UTC date; không parse localized display string để lấy thứ tự. Null/invalid date cần policy riêng.

### 9.8. Search key và unique index migration

Khi đổi normalization/casefold/diacritic policy, collisions có thể tăng. Trước migration, tính distribution of collisions trong **synthetic/staging dataset** và có plan xử lý duplicates. Không tự merge hai customer records chỉ vì search keys trùng. Unique identifier index cần canonical identifier rules độc lập với fuzzy search.

### 9.9. Offline database migration

Room/Core Data/SQLite schema migration cần giữ `display_text`, tạo/rebuild search index theo version mới và tránh chặn UI. Chạy migration trong transaction/batch phù hợp, hỗ trợ interrupted migration/process death và old app compatibility. Nếu migration fail, app nên báo trạng thái tìm kiếm tạm thời/rebuild, không xóa raw records.

### 9.10. Pagination và locale change

Khi locale thay đổi giữa các trang, cursor sort key có thể không còn đúng. Reset pagination cursor, fetch lại theo locale mới hoặc giữ snapshot order cũ đến hết session theo UX. Không tiếp tục page 3 theo key Turkish sau khi đổi sang Vietnamese collation.

### 9.11. Search server fallback offline

Nếu server không hỗ trợ accent-insensitive query, local fallback có thể cho kết quả rộng hơn. UI cần phân biệt local cached vs server complete results, tránh tuyên bố “không có kết quả” khi local index chưa sẵn. Sync index progress/status; không silently bỏ records vì analyzer không nhận dạng script.

### 9.12. So parity bằng golden corpus

Một bộ corpus versioned gồm input raw/NFC/NFD, locale, expected match, expected ordering, platform/runtime, server index version. Chạy trên Android API range, iOS versions và backend; mọi divergence được ghi **expected/known limitation** hoặc defect. Không hardcode thứ tự một locale data version rồi bắt OS mới phải giống khi CLDR đã thay đổi mà không review.

## 10. Bảo mật Unicode: confusables, bidi và input độc hại

### 10.1. Canonically equivalent không đồng nghĩa visually identical

NFC/NFD xử lý canonical equivalence; nó **không** phát hiện mọi ký tự nhìn giống nhau từ script khác. Latin `a` U+0061 và Cyrillic `а` U+0430 có thể trông gần như nhau nhưng là scalar khác nhau. Một workspace slug `paypaI` (chữ I hoa) và `paypal` (chữ l thường) cũng có thể gây nhầm tùy font. Không dùng normalization đơn thuần để chống giả mạo.

### 10.2. Unicode confusables và mixed-script identifiers

Unicode Security Mechanisms (UTS #39) mô tả confusable detection/skeletons, script restrictions và identifier security. Có thể dùng để **cảnh báo hoặc phát hiện khả nghi** trong username/domain/workspace slug, nhưng không tự đổi display name hoặc tự merge records. Tên người tự nhiên có thể hợp lệ khi trộn script; policy chặt phù hợp identifier có quyền cao hơn, không áp mù cho mọi nội dung.

### 10.3. Zero-width characters

ZERO WIDTH SPACE, ZERO WIDTH JOINER, ZERO WIDTH NON-JOINER và các format characters có thể có vai trò hợp lệ trong một số ngôn ngữ/script/emoji shaping. Nhưng chúng cũng có thể làm query không match hoặc che giấu identifier. Xác định allowed controls theo field: natural text có thể cần joiner; username/slug có thể cấm hoặc hiển thị cảnh báo. Không strip mọi zero-width chars trong toàn hệ thống.

### 10.4. Bidirectional controls và log spoofing

Văn bản RTL/LTR có thể chứa bidi controls/isolation. Một chuỗi được render có thể khiến extension/filename/log text hiển thị thứ tự gây hiểu nhầm, trong khi underlying sequence khác. Với identifiers, file names, code/logs và admin UI, hiển thị control characters an toàn (escaped/annotated) và kiểm bidi policy. Đừng xóa mọi bidi controls khỏi natural-language content nếu script cần direction handling.

### 10.5. Hiển thị văn bản không tin cậy trong UI

Không ghép raw user name/filename vào câu có lẫn direction mà không isolate. Android/iOS text layout có APIs về paragraph direction; HTML/webview có bidi isolation mechanisms. Kiểm nội dung trộn Arabic/Hebrew + Latin + digits + punctuation, xem labels, buttons, accessibility labels và confirmation dialogs có nhất quán không.

### 10.6. Unicode normalization không ngăn SQL/regex injection

NFC không sanitize input. Luôn parameterize SQL, escape đúng search query DSL/regex, giới hạn complexity và kiểm quyền record. Nếu người dùng nhập wildcard hoặc special query operators, app nên escape/interpret theo contract thay vì nối chuỗi query trực tiếp.

### 10.7. Path traversal và filename normalization

Filename có thể có slash lookalikes, combining sequences, dot-like characters, bidirectional controls hoặc Unicode normalization khác nhau. Không dùng display filename làm filesystem path/authorization key. Dùng opaque storage ID, canonical path validation, path separator policy và platform-safe API; kiểm cả percent encoding/URL decoding nhiều lần. Không chỉ kiểm chuỗi trước normalization rồi tin chuỗi sau decode.

### 10.8. Visual collision không được quyết định bằng search key

Hai user names có cùng accent-folded key hoặc confusable skeleton không phải cùng account. Đăng nhập, ACL, unique identity và payment owner phải dựa identifier/authentication contract; search ranking chỉ hỗ trợ tìm kiếm. Nếu detect collision, cho user/operator giải quyết có review, không tự sửa tên hoặc chuyển ownership.

### 10.9. Unicode trong logs và diagnostics

Log cần preserve evidence đủ để điều tra nhưng tránh raw PII. Với control chars, escape khi render log; với input có suspicious bidi/zero-width, ghi **category/count/escaped diagnostic** theo policy, không gửi toàn bộ text riêng tư. Không để terminal/issue tracker render malicious text làm giả log lines.

### 10.10. Kiểm thử Unicode security

- Mixed-script lookalikes trong identifiers và workspace names.
- Bidi controls trong filename, log line, confirmation UI.
- Zero-width joiners hợp lệ trong emoji/natural text và không hợp lệ theo field policy.
- Combining marks/repeated marks làm input dài bất thường.
- Invalid UTF-8/UTF-16 sequences tại API/parser boundaries.
- Extremely long combining sequences gây CPU/layout cost.
- Query wildcard/regex metacharacters và parameterization.
- Percent-encoded separators, normalization/decode order trong filenames.

Giới hạn resource/length và hiển thị cảnh báo an toàn; không tự loại bỏ nội dung ngôn ngữ hợp lệ để thay thế security review.

## 11. Android implementation: nhập, normalize, search và sort

### 11.1. TextField state phải giữ composition và selection

Với Android Views, `EditText` quản lý composing spans/selection qua `Editable` và `InputConnection`. Với Jetpack Compose, chọn API text field/state phù hợp phiên bản Compose, giữ selection/composition trong state model khi cần. Tránh tạo state mới mỗi lần recomposition hoặc set text lại mỗi callback vì có thể làm mất IME composition.

### 11.2. Kotlin: canonical normalization ở boundary

~~~kotlin
import java.text.Normalizer

fun normalizeForStorage(raw: String): String {
    return Normalizer.normalize(raw, Normalizer.Form.NFC)
}

fun prepareSearchQuery(raw: String): String? {
    val committed = raw.trim()
    if (committed.isEmpty()) return null
    return Normalizer.normalize(committed, Normalizer.Form.NFC)
}
~~~

Hai functions là ví dụ policy đơn giản. `trim()` ở search query khác trim display text; không trim tự động nội dung report/password. Nếu field có leading/trailing whitespace có ý nghĩa, giữ nguyên. Không gọi khi IME còn composing.

### 11.3. Android ICU Collator cho localized sort

~~~kotlin
import android.icu.text.Collator
import java.util.Locale

data class Place(val id: String, val name: String)

fun sortPlaces(places: List<Place>, locale: Locale): List<Place> {
    val collator = Collator.getInstance(locale).apply {
        strength = Collator.TERTIARY
        decomposition = Collator.CANONICAL_DECOMPOSITION
    }
    return places.sortedWith { left, right ->
        val byName = collator.compare(left.name, right.name)
        if (byName != 0) byName else left.id.compareTo(right.id)
    }
}
~~~

Đây là sample cho Android API có `android.icu`; với min API thấp hơn, cần abstraction/fallback được chọn rõ. `id.compareTo` chỉ phù hợp nếu IDs có ordinal semantics; UUID/text ID phải dùng exact deterministic comparison theo contract. Không dùng Collator để kiểm uniqueness.

### 11.4. Android: không xử lý composing text trong TextWatcher một cách phá hủy

~~~kotlin
import androidx.core.widget.addTextChangedListener

editText.addTextChangedListener {
    val editable = editText.text
    val composingStart = android.view.inputmethod.BaseInputConnection
        .getComposingSpanStart(editable)
    val composingEnd = android.view.inputmethod.BaseInputConnection
        .getComposingSpanEnd(editable)
    val isComposing = composingStart >= 0 && composingEnd > composingStart

    if (!isComposing) {
        // Validate/read committed text; avoid rewriting Editable here.
        viewModel.onCommittedQueryChanged(editable.toString())
    }
}
~~~

Đoạn này minh họa ý tưởng, cần kiểm API accessibility/version và listener overload thực tế; AndroidX/Compose có state APIs khác. Không gọi `setText()` trong callback để NFC mọi lần. Nếu normalize sau commit, bảo toàn selection/composing semantics và test Telex/Japanese/Korean IMEs.

### 11.5. Search query debounce và cancellation

~~~kotlin
searchJob?.cancel()
searchJob = viewModelScope.launch {
    delay(250)
    val result = repository.search(
        query = query,
        localeTag = currentLocale.toLanguageTag()
    )
    if (queryGeneration == currentGeneration) {
        _uiState.value = result
    }
}
~~~

Pseudocode: các biến/repository chưa khai báo. Generation phải gắn query **và locale/filter**; cancellation không bảo đảm server đã dừng request. Debounce sau composition commit, giới hạn query length/timeout, parameterize backend. Response cũ không được thay kết quả query mới.

### 11.6. Android database search key

Có thể lưu `normalized_name` và `search_key_version` cùng bản ghi, hoặc dùng FTS/index phù hợp. Nếu dùng SQLite collations/custom tokenizer, kiểm extension/API support trên Android versions và query planner; không giả custom collation được giữ giống nhau sau app update. Migration tạo index cần chạy background/batched, tránh main-thread disk I/O.

### 11.7. Android UI: hiển thị highlight an toàn

Nếu server trả match span trên normalized key, cần map về original string boundaries trước khi tạo `SpannableString`. Không lấy raw UTF-16 offset của key đã casefold/strip marks rồi apply lên `Editable` display text. Với emoji/combining marks, highlight toàn grapheme cluster hoặc token theo contract.

### 11.8. Android permission và keyboard không phải một nguồn text duy nhất

Hardware keyboard, IME, voice typing, autofill, accessibility services, paste clipboard và drag/drop đều có thể nhập Unicode. Test app với input method settings/user locale khác nhau; không giả keyboard luôn gửi một char ASCII mỗi callback.

### 11.9. Android performance và large input

Normalize/tokenize/search một chuỗi dài có thể tốn CPU. Không làm việc nặng trên main thread; giới hạn payload theo byte/grapheme policy, cancellation và rate limit. Test repeated queries, long combining sequences, FTS index rebuild và low-memory device; không crash app khi query malformed.

### 11.10. Android release parity

Nếu bug chỉ sau OS upgrade, ghi Android API, ICU version khi có thể, locale tag, app build và search index version. Nếu bug chỉ release, so minification/SDK dependencies/locale resources và exact installed package. Search result order thay đổi có thể do ICU data update chứ không phải database row bị đổi; kiểm sort policy trước khi migrate data.

## 12. iOS implementation: String, UITextInput, locale compare và index

### 12.1. Swift String indices không phải integer offsets

Swift `String` là collection của `Character` (extended grapheme cluster). `String.Index` dùng cho substring; `utf16` view dùng khi interoperating Foundation/UIKit. Không assume `text[index]` có thể truy cập bằng Int hoặc `NSRange.location`.

### 12.2. Swift: convert NSRange đúng cách

~~~swift
import Foundation

func substring(_ nsRange: NSRange, in text: String) -> String? {
    guard let range = Range(nsRange, in: text) else { return nil }
    return String(text[range])
}

func nsRange(of range: Range<String.Index>, in text: String) -> NSRange {
    NSRange(range, in: text)
}
~~~

Đây là cách chuyển đổi an toàn giữa Foundation range và Swift string indices khi range hợp lệ. Nếu range nằm giữa surrogate pair hoặc không tương ứng boundary, conversion có thể fail; không force unwrap input không tin cậy.

### 12.3. SwiftUI TextField và marked text

SwiftUI quản lý text input/IME integration; tránh binding setter tự normalize/truncate ngay khi mỗi giá trị đổi nếu không có cách kiểm marked composition phù hợp. Với yêu cầu phức tạp, bọc UIKit `UITextField`/custom `UITextInput` để quan sát `markedTextRange`, nhưng không can thiệp commit/candidate của IME. Validate khi submit/commit, preserve selection.

### 12.4. UIKit: localized comparison với locale cụ thể

~~~swift
import Foundation

func compareNames(_ lhs: String, _ rhs: String, locale: Locale) -> ComparisonResult {
    lhs.compare(
        rhs,
        options: [],
        range: nil,
        locale: locale
    )
}
~~~

API Foundation cung cấp locale-aware compare. Nếu cần điều khiển case/diacritic options, đặt options rõ và test locale. `localizedCompare` dùng localized context mặc định, tiện cho UI nhưng không phù hợp làm stable database identifier comparator.

### 12.5. Swift sort có deterministic tie-break

~~~swift
struct Place {
    let id: String
    let name: String
}

func sortedPlaces(_ places: [Place], locale: Locale) -> [Place] {
    places.sorted { lhs, rhs in
        let result = lhs.name.compare(
            rhs.name, options: [], range: nil, locale: locale
        )
        if result != .orderedSame {
            return result == .orderedAscending
        }
        return lhs.id < rhs.id
    }
}
~~~

Sample assumes `id` has a deterministic ordinal string representation; for binary IDs compare bytes/UUID fields by explicit contract. Stable sorting alone is insufficient when page inputs differ. The collator/locale data can change across OS releases; backend ordering may be authoritative.

### 12.6. Swift normalization và accent-insensitive search

~~~swift
let canonical = input.precomposedStringWithCanonicalMapping
let matches = candidate.range(
    of: canonical,
    options: [.caseInsensitive, .diacriticInsensitive],
    locale: Locale(identifier: "vi")
) != nil
~~~

Ví dụ này minh họa query-level comparison, **không** chứng minh policy tiếng Việt phù hợp mọi field. Test dấu thanh vs dấu cấu tạo nguyên âm và các từ có thể nhập nhằng. Không persist `candidate` sau khi đã bỏ dấu.

### 12.7. Core Data/SQLite/SwiftData index

Index/search semantics phụ thuộc store/collation/API; đừng assume `localizedCompare` trong UI giống `NSSortDescriptor`, SQLite collation hoặc server. Nếu dùng predicate/FTS, kiểm case/diacritic options và supported operators của store/version. Có thể fetch candidates theo indexed exact key rồi sort localized ở app khi dataset nhỏ; với pagination lớn, server cần cung cấp order authoritative.

### 12.8. Background rebuild không block UI

Khi app update search-key version, tạo/rebuild index trong background task/batched transactions, có progress/cancel/resume. Giữ original text và old index cho tới khi new index hoàn tất/atomic switch nếu cần. Process termination giữa migration không được để mọi search mất dữ liệu; app có thể fallback exact query trên source store.

### 12.9. Accessibility và voice input

VoiceOver, dictation, Switch Control và hardware keyboard có thể tạo text/selection theo cách khác. Không gắn logic chỉ dựa physical keypress; test accessibility labels, selected range, marked text và đọc lại chuỗi mixed-direction. Search results nên có spoken labels đúng display text, không đọc search key.

### 12.10. iOS OS/Unicode updates

Ghi iOS/iPadOS version, Foundation/ICU behavior qua golden corpus, locale, keyboard và index version khi có regression. Không giả một `String.count`/sort result bất biến giữa mọi OS; review expected behavior khi Unicode/CLDR update, không âm thầm đổi server contract.

## 13. Test strategy: từ unit đến thiết bị thật và backend

### 13.1. Golden corpus là nền tảng kiểm thử Unicode

Một corpus versioned nên có:

- Raw input đúng byte/code point sequence (hoặc escaped scalar representation).
- Expected canonical normalized form.
- Locale và search policy/version.
- Expected match/non-match và ranking.
- Expected localized sort order hoặc comparator equality.
- Grapheme/byte/unit counts nếu liên quan length.
- Platform/runtime/OS/ICU/CLDR/database versions.

Không chỉ lưu screenshot; hai chuỗi nhìn giống nhau có thể khác scalar sequence.

### 13.2. Corpus tối thiểu cho nhiều ngôn ngữ

| Nhóm | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Vietnamese | `Đặng`, `Dang`, `hoà/hòa`, `ă/â/ơ/ư` | Tone vs vowel shape, no-diacritic search |
| French | `café/cafe\u0301` | NFC/NFD, accent fallback |
| Turkish | `I/İ/i/ı` | Locale-aware case |
| German | `Straße/Strasse` | Full case folding |
| Greek | `σ/ς` | Casefold/sigma |
| Japanese | Hiragana/Katakana, half/full width | Width/kana search policy |
| Chinese | Han characters, simplified/traditional variants | Tokenization/locale analyzer |
| Korean | Hangul syllables/jamo | Composition/canonical equivalence |
| Arabic/Hebrew | RTL mixed with Latin/numbers | Bidi display/logging |
| Emoji | skin tone, family ZWJ, flags | Grapheme deletion/counting |

Corpus là fixture học tập; expected behavior cần được sản phẩm/locale experts duyệt, không lấy một ví dụ làm universal rule.

### 13.3. Unit tests cho normalization

- NFC(NFC(x)) bằng NFC(x) (idempotence).
- NFC(NFD(x)) bằng NFC(x) cho canonical-equivalent fixture.
- UTF-8 encode/decode round trip giữ nguyên scalar sequence hợp lệ.
- Search key version thay đổi có test migration/rebuild.
- NFKC/NFKD chỉ dùng ở fields được policy cho phép.
- Original/display text không bị ghi đè bởi search transformation.

### 13.4. Unit tests cho casing và collation

Kiểm Turkish I theo locale tr; root case mapping; German ß; Greek sigma; accent-sensitive/insensitive; punctuation/numeric/null sorting. Test comparator **antisymmetry**, transitivity và tie-break determinism. Không assume collator equality là identifier equality.

### 13.5. Property-based tests

Sinh chuỗi hợp lệ ngẫu nhiên với combining marks, supplementary scalars, ZWJ, variation selectors và mixed scripts; assert không crash, không cắt invalid UTF-8/UTF-16, normalize idempotent và selection luôn ở boundary hợp lệ. Giới hạn size/iterations để tránh test harness tự OOM; seed lưu lại để reproduce.

### 13.6. Fuzzing parser và search boundary

Fuzz malformed UTF-8, isolated surrogates ở các boundary có thể nhận raw code units, control characters, huge query, repeated combining marks, regex metacharacters và percent encoding. Parser phải reject/quarantine input invalid theo protocol; UI không crash và không lộ stack/PII. Không tự sửa binary payload thành một chuỗi khác rồi cấp quyền dựa trên nội dung đó.

### 13.7. Android test matrix

Kiểm các Android API levels còn hỗ trợ, ICU version, EditText/Compose, keyboard/IME, TalkBack, font/rendering, locale switch, device low-memory và offline index rebuild. Test physical device cho third-party keyboards và OS differences; emulator chỉ là một phần coverage.

### 13.8. iOS test matrix

Kiểm iOS/iPadOS versions còn hỗ trợ, UITextField/SwiftUI, markedTextRange, iPad multi-scene, VoiceOver/dictation, hardware keyboard, app language vs system locale, offline Core Data/SQLite index rebuild và update từ schema cũ.

### 13.9. Backend/database parity tests

Chạy golden corpus qua API và database collation/search analyzer; so match/rank/order với client theo contract. Kiểm DB upgrade/index rebuild, null ordering, pagination cursor, duplicate key collisions và Unicode/ICU version. Không cho client/server khác nhau ngầm; nếu intentionally khác, UI cần thể hiện scope/source.

### 13.10. UI automation cần test thao tác người dùng

Các flow: nhập Telex/IME composition, chọn candidate, xóa emoji bằng Backspace, paste NFD text, di chuyển cursor quanh dấu, chọn một grapheme, đổi locale khi đang tìm kiếm, mở kết quả và highlight. Test accessibility input và paste; không chỉ gọi setter trực tiếp vì bỏ qua IME behavior.

### 13.11. Regression trên OS update

Sau khi Android/iOS update có thể thay ICU/CLDR/text input behavior. Chạy corpus baseline trên OS cũ và mới, ghi expected differences; nếu sort order đổi, xác định do locale data update hay app logic. Search index keys version cũ cần migration/rebuild nếu contract yêu cầu.

### 13.12. Kiểm hiệu năng và resource

Benchmark long input normalization, large result sets, tokenization, fuzzy search, index rebuild và localized sorting; đo p50/p95, memory, cancellation và UI responsiveness. Không benchmark chỉ bằng ASCII sample ngắn. Chặn regex catastrophic backtracking và query fan-out với timeout/limit.

### 13.13. Đo độ bao phủ đúng

Báo số test cases theo locale/platform/OS/IME, pass/fail/blocked/not run, không chỉ “Unicode tests 100%”. Một test có 10,000 ASCII strings không thay một test IME tiếng Nhật hay emoji ZWJ. Các locales chưa hỗ trợ phải được ghi N/A/unsupported, không giả pass.

### 13.14. Expected vs actual và triage

Nếu Android và iOS sort khác nhau, capture input scalar sequence, locale tag, collator strength/version, source list order và tie-break. Nếu IME input sai, capture sanitized composition/selection states trên device. Nếu search missing, so raw text, normalized/search keys, analyzer version và index freshness. Không chỉ gửi screenshot vì không thể thấy normalization/offset differences.

## 14. Ma trận 80 ca kiểm thử Unicode U01–U80

**U01–U80 là kế hoạch kiểm thử độc lập, chưa được chạy.** Mỗi mã dùng fixture được reset, không cộng counts giữa các ca. Khi thực thi thật, ghi `run_id`, app/build/platform/OS, locale/IME, raw scalar sequence, expected, actual, normalized/search key version, index/backend version và evidence đã scrub. `PASS` chỉ sau actual evidence; chưa chạy là `NOT RUN`; feature không hỗ trợ là `N/A` kèm lý do.

### 14.1. U01–U10 — Encoding, scalar và grapheme

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **U01** | Gửi text tiếng Việt có dấu qua JSON UTF-8. | Round trip giữ nguyên scalar sequence/display text. |
| **U02** | Nhập ký tự ngoài BMP bằng emoji. | Không cắt surrogate pair/invalid encoding. |
| **U03** | Đếm `Aé👨‍👩‍👧‍👦` theo bytes/code units/scalars/graphemes. | Mỗi phép đo nêu đúng đơn vị; không gọi chung length. |
| **U04** | Backspace một family ZWJ emoji. | Xóa một grapheme theo thao tác người dùng. |
| **U05** | Xóa emoji skin-tone modifier sequence. | Không để lại modifier/emoji rời ngoài expected platform behavior. |
| **U06** | Paste flag regional indicators. | Không cắt một nửa flag khi xóa/chọn. |
| **U07** | Nhập base letter + multiple combining marks. | UI/render/search không crash, boundary hợp lệ. |
| **U08** | Payload UTF-8 bị cắt giữa multibyte sequence. | Parser reject/handle invalid theo protocol, không mojibake âm thầm. |
| **U09** | API nhận isolated UTF-16 surrogate ở raw boundary. | Validate/reject theo serialization contract, không crash. |
| **U10** | Highlight substring gần grapheme boundary. | Không tách cluster hoặc dùng nhầm UTF-16 offset. |

### 14.2. U11–U20 — Normalization và canonical equivalence

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **U11** | `é` NFC vs `e + U+0301` NFD. | Canonical compare/search match theo contract. |
| **U12** | Vietnamese precomposed vs decomposed marks. | Search/store consistency, display spelling đúng. |
| **U13** | Áp NFC hai lần. | Idempotence, không tiếp tục đổi dữ liệu. |
| **U14** | NFC(NFD(x)) trên corpus canonical-equivalent. | Kết quả canonical form ổn định. |
| **U15** | Dùng NFKC với full-width identifier. | Chỉ transform nếu field policy cho phép; collision được test. |
| **U16** | Password có compatibility character. | Không tự NFKC/lowercase nếu auth contract không yêu cầu. |
| **U17** | Import CSV chứa NFC/NFD lẫn nhau. | Canonical index không tạo duplicate ngoài policy. |
| **U18** | Sync offline NFD từ Android sang backend NFC. | Display/source preserved theo contract, search match parity. |
| **U19** | Search key v1→v2 migration. | Index rebuild có version, không mất original text. |
| **U20** | Ký payload trước/sau normalization. | Signature verify chỉ khi canonicalization đúng protocol. |

### 14.3. U21–U30 — Case mapping và locale

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **U21** | Turkish `I/İ/i/ı` lowercasing theo tr. | Kết quả locale-specific đúng expected corpus. |
| **U22** | Cùng Turkish input theo Locale.ROOT. | Không nhầm root mapping với Turkish display/search policy. |
| **U23** | German `Straße/Strasse` caseless search. | Match theo full casefold policy nếu field hỗ trợ. |
| **U24** | Greek `σ/ς` casefold. | Caseless matching theo Unicode folding. |
| **U25** | User đổi locale sau khi lưu search key. | Identifier không đổi; locale search index refresh theo policy. |
| **U26** | App language English, content Vietnamese. | Search/sort locale theo preference đã định nghĩa. |
| **U27** | Timezone thay đổi nhưng locale không đổi. | Search/casing/sort không tự thay chỉ do timezone. |
| **U28** | Username case-sensitive theo backend contract. | Client không lowercase trước auth. |
| **U29** | Email/username có case rule riêng. | Client và server dùng cùng documented identity semantics. |
| **U30** | Casefold expansion làm text length thay đổi. | Highlight/cursor ranges được map lại đúng. |

### 14.4. U31–U40 — Diacritic và search behavior

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **U31** | Tìm `cafe` với candidate `Café`. | Exact/fallback result theo diacritic policy. |
| **U32** | Tìm `hoa` với `hoa/hòa/hoà/hóa/hỏa/họa`. | Match/rank đúng rule tiếng Việt được duyệt. |
| **U33** | Tìm `a` với `ă/â`. | Phân biệt hay gộp đúng policy, không mặc định. |
| **U34** | Search dấu thanh khác nhau. | Không bỏ dấu toàn cục nếu field yêu cầu phân biệt nghĩa. |
| **U35** | Query chỉ gồm whitespace. | Không trigger full-table search, feedback đúng. |
| **U36** | Query chỉ có zero-width characters. | Policy rõ, không mở rộng search toàn bộ records. |
| **U37** | Tìm `O'Neil/O’Neil/oneil`. | Punctuation folding theo field contract. |
| **U38** | Exact match và fuzzy match cùng tồn tại. | Exact/prefix rank đúng trên fuzzy fallback. |
| **U39** | Search substring trên chuỗi emoji/combining marks. | Matching theo supported semantics, không crash/cắt sai. |
| **U40** | Search highlight từ folded key trên original text. | Original range map đúng grapheme/token. |

### 14.5. U41–U50 — Collation và sort order

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **U41** | Sort tên tiếng Việt theo locale vi. | Dùng collation đã chọn, không byte order. |
| **U42** | Sort cùng names theo locale khác. | Khác biệt tailoring có chủ đích, ghi locale. |
| **U43** | Hai names collator compare bằng 0. | Deterministic tie-break bằng stable ID. |
| **U44** | Sort `Item 2/Item 10`. | Numeric/natural sort theo contract. |
| **U45** | Sort mã `0012/12`. | Giữ leading-zero semantics khi mã cần phân biệt. |
| **U46** | Sort null/empty/whitespace names. | Null placement được định nghĩa, nhất quán client/server. |
| **U47** | Sort punctuation/apostrophes. | Locale/field policy đúng, không strip mù. |
| **U48** | Sort sau ICU/OS update. | Golden corpus ghi version/difference, không silently regress. |
| **U49** | Pagination với localized sort key tie. | Không skip/duplicate nhờ stable composite cursor. |
| **U50** | User đổi locale giữa page 2 và page 3. | Reset/restart cursor hoặc giữ snapshot order theo UX. |

### 14.6. U51–U60 — IME, cursor và validation

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **U51** | Gõ tiếng Việt Telex trong Android EditText. | Composing state không bị rewrite trước commit. |
| **U52** | Gõ Japanese IME rồi chọn candidate. | Candidate/marked composition được giữ đúng. |
| **U53** | Gõ Korean Hangul jamo composition. | Không validate destructive khi syllable chưa commit. |
| **U54** | iOS UITextField có markedTextRange. | Không normalize/trim trong lúc marked text còn. |
| **U55** | SwiftUI binding setter nhận composition updates. | State update không phá IME/cursor. |
| **U56** | Paste nhiều dòng Unicode. | Length/validation theo field, không giả keypress. |
| **U57** | Dictation/autofill nhập text. | Validation hoạt động ngoài physical keyboard. |
| **U58** | Cursor đặt cạnh emoji/combining mark. | Range/selection không rơi giữa surrogate/grapheme. |
| **U59** | Max 30 graphemes với emoji family. | UI count theo grapheme, server byte limit riêng. |
| **U60** | Search request đến khi IME còn composing. | Không gửi query chưa commit nếu contract không cho phép. |

### 14.7. U61–U70 — Search/index/server/offline

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **U61** | Android local index v1, backend index v2. | Version mismatch được phát hiện/diễn giải. |
| **U62** | SQLite index rebuild khi process death. | Source records giữ nguyên, migration resume/rollback an toàn. |
| **U63** | Server pagination localized sort với ties. | Composite cursor stable, không duplicate/skip. |
| **U64** | Android và iOS search cùng golden corpus. | Match/rank parity theo documented contract. |
| **U65** | Backend analyzer update tokenization. | Versioned migration và regression test. |
| **U66** | Chinese/Japanese text không có spaces. | Language-aware tokenizer, không split theo whitespace-only. |
| **U67** | Offline search khi index đang rebuild. | Fallback/status rõ, không mất raw records. |
| **U68** | Search query chứa SQL/FTS operators. | Parameterized/escaped parser, không injection. |
| **U69** | Search result có same folded key nhưng IDs khác. | Hai records vẫn riêng, ranking/tie-break đúng. |
| **U70** | Display locale đổi khi query đang pending. | Stale result bị discard theo query+locale generation. |

### 14.8. U71–U80 — Security, accessibility và performance

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **U71** | Latin/Cyrillic confusable trong workspace slug. | Cảnh báo/review theo identifier policy, không auto merge. |
| **U72** | Bidi controls trong filename/log. | Render/escape an toàn, evidence không bị spoof. |
| **U73** | ZWJ trong emoji hợp lệ. | Không strip khiến emoji rendering hỏng. |
| **U74** | Zero-width chars trong username theo policy cấm. | Validate/reject rõ, giữ original evidence có kiểm soát. |
| **U75** | Very long combining sequence. | Bounded CPU/memory, không ANR/OOM. |
| **U76** | RTL + Latin + digits trong confirmation. | Visual order/accessibility đọc đúng, no misleading UI. |
| **U77** | VoiceOver/TalkBack đọc search results. | Đọc display text, không đọc search key. |
| **U78** | Regex query crafted để gây catastrophic backtracking. | Timeout/complexity limits, UI không treo. |
| **U79** | Filename có separator lookalike/percent encoding. | Opaque storage IDs và canonical path validation. |
| **U80** | Unicode suite có Expected nhưng chưa có Actual. | Status NOT RUN, không tự tuyên bố PASS. |

### 14.9. Mẫu evidence cho U04

~~~text
Case: U04
Fixture: one field containing a single family emoji grapheme.
Platform/build/OS/IME:
Action: place cursor after the cluster, press Backspace once.
Expected: entire cluster removed as one user-perceived character.
Actual: [fill after device execution]
Capture: before/after escaped scalars and selection state.
Status: PASS / FAIL / NOT RUN
~~~

### 14.10. Không chấm PASS bằng cách nhìn screenshot

Với U11/U12/U19 cần raw scalar/normalization form; với U21/U22 cần locale and case mapping; với U41/U48 cần collator version/strength/order; với U51–U60 cần IME composition/selection; với U71–U79 cần escaped diagnostics/security behavior. Screenshot là bằng chứng UI bổ sung, không thay được string-level assertions.

## 15. Bài thực hành FieldNotes A–M: tìm kiếm, sắp xếp và nhập liệu

### 15.1. Fixture chung và nguyên tắc độc lập

FieldNotes là ứng dụng giả lưu tên địa điểm, tiêu đề biên bản và tên người phụ trách. Có Android Kotlin/Compose, iOS SwiftUI/UIKit, local SQLite/Core Data index và backend search API. Tất cả dữ liệu trong bài là **synthetic**. Mỗi phần A–M là một bài toán độc lập; reset query, locale, records, index version và counts theo đúng phần. Không cộng dữ liệu của hai phần hoặc suy một policy áp dụng cho mọi ngôn ngữ.

### 15.2. Phần A — Đếm đúng các đơn vị

Một text field có chuỗi:

~~~text
Aé👨‍👩‍👧‍👦
~~~

Theo quy ước bài này: `é` ở dạng U+00E9; family emoji gồm man, ZWJ, woman, ZWJ, girl, ZWJ, boy; UTF-8, UTF-16 và grapheme semantics theo các định nghĩa trong bài.

Yêu cầu:

1. Đếm Unicode scalar values.
2. Đếm UTF-16 code units.
3. Đếm UTF-8 bytes.
4. Đếm grapheme clusters người dùng thường nhìn thấy.
5. Nếu field giới hạn 3 grapheme clusters, chuỗi có đạt không? Nếu backend giới hạn 20 UTF-8 bytes thì sao?

### 15.3. Phần B — Canonical equivalent

Hai records độc lập:

~~~text
B1 display: "Café" with U+00E9.
B2 display: "Café" with U+0065 followed by U+0301.
~~~

Yêu cầu: raw UTF-8 có giống nhau không? NFC output có giống nhau không? Nếu database unique constraint là binary raw bytes, có thể lưu cả hai không? Nếu product muốn coi chúng là cùng canonical spelling thì nên giải quyết duplicate ở đâu và giữ display text nào?

### 15.4. Phần C — Search tiếng Việt không dấu

Corpus **riêng**:

| Record | Display name |
| --- | --- |
| C1 | `hoa` |
| C2 | `hòa` |
| C3 | `hoà` |
| C4 | `hóa` |
| C5 | `hỏa` |
| C6 | `họa` |
| C7 | `bản` |
| C8 | `bán` |

Query `hoa`, policy giả định: exact match trước, sau đó fallback bỏ dấu thanh **nhưng vẫn giữ dấu cấu tạo nguyên âm**, rồi record ID tăng dần. Xác định records nào có thể match và thứ tự C1–C6. Query `ban` có được match C7/C8 không nếu policy chỉ bỏ tone marks? Giải thích vì sao không dùng NFD + remove all marks.

### 15.5. Phần D — Turkish case mapping

Các strings:

~~~text
D1 = "I"
D2 = "İ"
D3 = "i"
D4 = "ı"
~~~

Yêu cầu: viết mapping lowercase theo Turkish cho bốn strings; giải thích vì sao `Locale.ROOT` và Turkish locale có thể khác; search username nên dùng locale thiết bị hay identifier policy cố định? Không cần đoán output của mọi API: nêu test assertions/contract.

### 15.6. Phần E — Collation và natural sorting

Danh sách:

~~~text
E1: "Item 10", id=10
E2: "Item 2",  id=2
E3: "item 2",  id=3
E4: "İtem 2",  id=4
~~~

Yêu cầu:

1. Giải thích lexical sort có thể khác numeric collation thế nào.
2. Nếu collator coi E2 và E3 tương đương theo strength được chọn, tie-break ra sao?
3. Vì sao id tie-break không nên dùng locale collation?
4. Nếu API đã trả localized page order, client sort lại mỗi page có thể gây lỗi gì?

### 15.7. Phần F — IME composition tiếng Việt

Timeline giả:

~~~text
F0 user types "a" in a Telex keyboard.
F1 IME marks composing text.
F2 user types "s"; IME updates composition to "á".
F3 IME commits the composed text.
F4 app NFC-normalizes and schedules search.
~~~

Yêu cầu: app nên validation/search ở mốc nào? Nếu app rewrite `Editable` tại F1/F2, những lỗi nào có thể xảy ra? Nêu Android API state cần quan sát và một test tương đương trên iOS `markedTextRange`.

### 15.8. Phần G — Cursor offset và emoji

Trong một text field chỉ có `A👨‍👩‍👧‍👦B`, cursor ở cuối family emoji, user nhấn Backspace một lần. Yêu cầu: mô tả đúng hành vi mong đợi; giải thích tại sao xóa một UTF-16 code unit là sai; Android selection và iOS `NSRange` cần cẩn thận điều gì; Swift `String.Index` có thể dùng trực tiếp như Int không?

### 15.9. Phần H — Offline search index version

Hai versions độc lập:

~~~text
Local device index: search_key_v1 strips all combining marks.
Server index:       search_key_v2 preserves vowel-shape marks
                    and applies an approved Vietnamese tone fallback.
Device is offline and still on v1.
~~~

User query `ban` có thể cho local results rộng hơn server. Yêu cầu: giải thích divergence, đề xuất migration/index rebuild, fields nào phải giữ nguyên và UI nên nói gì khi local index chưa cập nhật? Có được sửa display names để khớp server không?

### 15.10. Phần I — Sort parity và pagination

Server trả:

~~~text
Page 1: Ánh(id=21), An(id=22), Đào(id=23)
Page 2: Đặng(id=24), Hoa(id=25), Hòa(id=26)
~~~

Client iOS dùng locale khác và sort từng page; client Android giữ server order. Yêu cầu: vì sao hai người dùng có thể thấy thứ tự khác nhau? Nếu sort local toàn bộ dataset, cần fetch gì? Nếu server authoritative, client cần làm gì? Nêu vai trò stable ID/tie-break/cursor.

### 15.11. Phần J — Confusable và bidi

Ba identifiers:

~~~text
J1 = "paypal" (Latin letters)
J2 = "pаypal" where the second "a" is Cyrillic U+0430
J3 = "report-123" followed by a bidi control in the raw sequence
~~~

Yêu cầu: NFC có làm J1/J2 thành cùng identifier không? UTS #39/confusable detection có thể hỗ trợ gì? Với J3, cách hiển thị trong admin log/confirmation nên thế nào? Có nên tự động merge J1/J2 không?

### 15.12. Phần K — Tokenization tiếng Trung/Nhật

Query tiếng Trung `北京天气` và record text `今天北京天气很好`; không có whitespace. Yêu cầu: tại sao split theo spaces không đủ? Nêu lựa chọn tokenizer/language analyzer, cách test index version và tại sao không tự cắt từng UTF-16 code unit để tạo token.

### 15.13. Phần L — Length policy

Một field title giới hạn **30 grapheme clusters** trong UI và request body giới hạn **120 UTF-8 bytes** ở backend. Người dùng nhập 30 family emoji như trong ví dụ ở phần A. Yêu cầu: UI length có đạt không? Backend bytes có đạt không? Nếu vượt byte limit, cách feedback/cắt dữ liệu nào an toàn? Không được cắt giữa grapheme cluster.

### 15.14. Phần M — Triage một bug Unicode production

Một báo cáo giả:

~~~text
Android API 29, app build 280001, locale vi.
Search "cafe" returns no result for a stored decomposed "Café".
iOS current OS returns a result.
Backend index version 4; Android local index version 3.
Raw display text has not been inspected yet.
~~~

Yêu cầu: viết tối thiểu ba hypotheses; dữ liệu cần thu để phân biệt normalization bug, stale index và locale/collation mismatch; phép test synthetic; quyết định status ban đầu (OBSERVED/HYPOTHESIZED/VERIFIED/UNKNOWN). Không kết luận chỉ dựa trên screenshot.

## 16. Đáp án tự đối chiếu A–M

### 16.1. Đáp án A — Mỗi số đếm có đơn vị riêng

Chuỗi `Aé👨‍👩‍👧‍👦` gồm:

- **9 Unicode scalar values:** A, é, man, ZWJ, woman, ZWJ, girl, ZWJ, boy.
- **13 UTF-16 code units:** A=1, é=1, bốn emoji ngoài BMP=8 units, ba ZWJ=3 units.
- **28 UTF-8 bytes:** A=1, é=2, bốn emoji=16, ba ZWJ=9.
- **3 grapheme clusters:** `A`, `é`, family emoji.

Vì vậy field giới hạn 3 graphemes **đạt**. Backend giới hạn 20 bytes **không đạt** (28 > 20). UI nên báo giới hạn kỹ thuật phù hợp, không cắt byte tùy tiện.

### 16.2. Đáp án B — Canonical equivalence khác raw equality

Raw UTF-8 của B1 và B2 khác vì sequence scalar khác. Khi normalize NFC, cả hai thành `Café` với U+00E9; canonical normalized strings bằng nhau. Binary unique constraint có thể lưu cả hai nếu raw bytes khác, nên nếu business muốn coi là cùng spelling, cần canonicalization/dedup policy ở write boundary/server và unique index trên canonical key (nếu thật sự là uniqueness rule). Giữ original display value/provenance theo product policy; không tự overwrite bản cũ mà không có resolution.

### 16.3. Đáp án C — Exact trước, tone fallback sau

Với policy giả định:

1. C1 `hoa` là exact match, đứng đầu.
2. C2–C6 có thể match khi bỏ dấu thanh nhưng giữ dấu cấu tạo nguyên âm; theo ID tăng dần: C2, C3, C4, C5, C6.

Query `ban` có thể match `bản` (C7) và `bán` (C8) theo tone-insensitive policy. Nếu vẫn giữ vowel-shape, `băn`/`bân` không tự match `ban`. NFD + remove all marks có thể xóa cả dấu thanh lẫn dấu tạo nguyên âm, khiến các từ khác nghĩa bị gộp quá rộng.

### 16.4. Đáp án D — Turkish casing

~~~text
I -> ı
İ -> i
i -> i
ı -> ı
~~~

Turkish casing phân biệt dotted/dotless I; `Locale.ROOT` dùng root mapping khác. Username/identifier phải theo contract server cố định, không phụ thuộc locale thiết bị có thể đổi. Search natural-language có thể theo locale user. Test nên assert mapping bằng API/ICU version được chọn và kiểm server/client parity, không lấy screenshot làm expected.

### 16.5. Đáp án E — Natural sort và tie-break

Lexical sort có thể đặt `Item 10` trước `Item 2` vì so ký tự '1' trước '2'; numeric collation thường đặt `Item 2` trước `Item 10`. Nếu E2/E3 compare equal theo collator strength, tie-break theo ID: E2 id 2 trước E3 id 3. ID dùng ordinal/binary contract, không locale compare vì IDs không phải ngôn ngữ. Nếu client sort riêng từng page, có thể đảo thứ tự page boundaries, duplicate/skip khi cursor dựa trên server order; hãy giữ server order hoặc fetch toàn bộ dataset phù hợp rồi sort local.

### 16.6. Đáp án F — Chỉ xử lý sau commit

Ở F1/F2, IME đang composing; app nên đọc/giữ text state nhưng không destructive normalize/validate/rewrite. Sau F3, có thể NFC-normalize theo storage/search policy, rồi F4 debounce/search. Rewrite `Editable` khi composing có thể xóa spans, mất candidate, nhảy cursor hoặc tạo loop. Android quan sát composing region/spans qua input API; iOS kiểm `markedTextRange == nil` trước khi validation. UI test Telex/Japanese/Korean trên device thật.

### 16.7. Đáp án G — Backspace xóa grapheme, không xóa code unit

Một Backspace nên xóa cả family emoji cluster, giữ `A` và `B`. Nếu xóa một UTF-16 unit, có thể tách surrogate pair hoặc xóa ZWJ/emoji constituent, để lại chuỗi không như người dùng mong muốn. Android selection offsets thường UTF-16; dùng grapheme-aware boundary/framework. UIKit `NSRange` thường UTF-16; convert đúng sang Swift `Range`. Swift `String.Index` **không** phải Int.

### 16.8. Đáp án H — Local và server index chưa cùng policy

v1 bỏ tất cả combining marks nên local có thể match rộng hơn (ví dụ gộp `a/ă/â` và tone variants). v2 giữ vowel-shape, chỉ bỏ tone theo policy; đây là intentional semantics difference cho tới khi index được cập nhật. Giữ display/raw canonical text, stable record IDs và search-key version; rebuild index trong background, atomic switch/rollback an toàn, không xóa raw data. UI có thể nói kết quả offline dựa trên index cũ/chưa cập nhật và sẽ làm mới khi online. Không sửa display names để ép khớp.

### 16.9. Đáp án I — Server order và local order

iOS sort từng page theo locale khác trong khi Android giữ server order nên cùng dữ liệu hiển thị thứ tự khác. Nếu muốn client sort toàn bộ, cần đủ dataset hoặc server endpoint trả tất cả candidates trong giới hạn; không sort riêng từng page rồi giả toàn cục. Nếu server authoritative, client giữ order và không resort; server dùng locale/sort contract, null placement và stable tie-break ID; cursor pagination dựa composite order.

### 16.10. Đáp án J — Confusable và bidi

NFC không đổi Latin `a` thành Cyrillic `а`, nên J1/J2 vẫn là identifiers khác. UTS #39 có thể phát hiện confusable skeleton/mixed scripts và đưa warning/review, không chứng minh hai account cùng owner. J3 nên được escaped/annotated trong admin logs và confirmation, đồng thời giữ raw evidence restricted. **Không tự merge** J1/J2 hoặc đổi ACL chỉ vì giống mắt.

### 16.11. Đáp án K — Tokenizer theo ngôn ngữ

Chinese `北京天气` không có spaces; whitespace splitting có thể tạo một token nguyên chuỗi và không tìm được subphrase `北京`. Dùng language-aware word segmentation/ICU/search engine analyzer theo locale, version và domain; test query `北京` với record `今天北京天气很好`. Không cắt UTF-16 code units vì code unit không phải word/scalar/grapheme; một tokenization policy cần linguistic boundaries.

### 16.12. Đáp án L — UI count đạt nhưng byte limit vượt

Mỗi family emoji trong fixture có 4 emoji scalars (mỗi scalar 4 UTF-8 bytes) và 3 ZWJ (mỗi ZWJ 3 bytes): \(4\times4+3\times3=25\) bytes/cluster. Ba mươi clusters = \(30\times25=750\) UTF-8 bytes. UI **đạt 30 graphemes**, nhưng backend **không đạt 120 bytes** (750 > 120). Cần feedback về byte limit, có thể giảm số graphemes hoặc báo rõ giới hạn; nếu truncate, cắt ở grapheme boundary và bảo toàn nguyên chuỗi còn lại trong draft. Không cắt raw bytes ở byte 120.

### 16.13. Đáp án M — Triage có giả thuyết

Các giả thuyết tối thiểu:

1. Android local index v3 stale, server v4 đã có canonical matching; local query không rebuild.
2. Android storage giữ NFD nhưng query key dùng NFC/khác transformation; canonicalization mismatch.
3. Android API 29 ICU/locale implementation khác iOS hiện tại hoặc search code có locale fallback khác.
4. Dữ liệu Android local chưa sync/record chưa có trong index.

Thu thập raw scalar/escaped string (được phép), NFC/NFD output, locale tag, Android API/ICU version, search key + version, index last rebuild, record sync state và backend match. Tạo synthetic B1/B2 NFC/NFD fixture và chạy cùng query trên Android API 29, iOS và backend. Ban đầu: **OBSERVED** là symptom báo cáo; các nguyên nhân ở trên **HYPOTHESIZED**; chưa có evidence raw/index thì root cause **UNKNOWN**. Không ghi VERIFIED cho tới khi đối chiếu độc lập.

### 16.14. Rubric tự chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Representation | Phân biệt bytes, UTF-16, scalars và graphemes |
| Normalization | Canonical equivalence khác accent folding |
| Locale | Casefold/collation theo locale và field contract |
| Input | IME composition, selection/cursor được giữ đúng |
| Search | Raw/display/search keys tách riêng, index version rõ |
| Sort | Localized compare + stable tie-break/pagination |
| Security | Confusable/bidi/zero-width được xử lý theo field |
| QA | Golden corpus, platform/backend parity và actual evidence |

Không đạt nếu chỉ nói “dùng UTF-8”, “lowercase hết”, “bỏ dấu hết” hoặc “dùng Collator” mà không định nghĩa semantics.

## 17. Runbooks điều tra lỗi tìm kiếm, sắp xếp và nhập Unicode

### 17.1. Runbook A — Search không thấy text nhìn giống nhau

~~~text
1. Capture raw input sequence safely (escaped code points, not PII).
2. Compare UTF-8 bytes/scalars for stored text and query.
3. Compute NFC/NFD outputs using the production policy/version.
4. Inspect search_key_version, index freshness and locale.
5. Check case/diacritic/tokenizer options and backend contract.
6. Reproduce with synthetic canonical-equivalent fixtures.
7. Classify source: input, storage, index, analyzer or query layer.
8. Fix/rebuild index without rewriting display text.
~~~

Không sửa bằng cách strip toàn bộ dấu trước khi biết product semantics. Nếu query chỉ match sau server index v4 nhưng local còn v3, báo index stale và migration plan.

### 17.2. Runbook B — Ký tự bị mất dấu sau khi nhập

Kiểm IME composing/marked state, TextWatcher/binding setter, normalization timing, cursor selection và formatter. Reproduce trên keyboard/OS thật với Telex, Japanese/Korean composition, paste và dictation. Nếu app rewrite text khi composing, bỏ mutation destructive; validate sau commit. Không yêu cầu user đổi keyboard như workaround.

### 17.3. Runbook C — Backspace xóa nửa emoji

Kiểm thao tác đang tính theo byte, UTF-16 code unit, scalar hay grapheme. Android kiểm selection/composing spans và input framework; iOS kiểm `NSRange` conversion/`String.Index`. Dùng fixture emoji modifier, flag, family ZWJ, variation selectors; sửa boundary logic, không hardcode “emoji luôn dài 2”.

### 17.4. Runbook D — Cursor nhảy khi app normalize

Capture text before/after, selection start/end, composing range và offset unit. Xác định normalization có thay số code units hay casefold expansion. Chỉ transform sau commit; nếu cần rewrite, tính mapping ranges hoặc đặt selection theo grapheme boundary. Regression test paste, selection, replace và IME candidate.

### 17.5. Runbook E — Android và iOS sort khác nhau

~~~text
1. Capture same record set and source order.
2. Record explicit locale tag, sort mode and null placement.
3. Record Android/iOS OS/runtime/ICU or collation versions.
4. Compare collator strength/options and deterministic tie-break.
5. Check if backend already returned sorted/paginated data.
6. Run golden corpus on both platforms and server.
7. Decide authoritative ordering; annotate expected version differences.
~~~

Không gọi bug chỉ vì screenshot thứ tự khác nếu locale hoặc collation version khác. Nếu API authoritative, client phải giữ page order; nếu client local sort, đảm bảo cùng full dataset/cursor semantics.

### 17.6. Runbook F — Vietnamese search quá rộng sau bỏ dấu

Kiểm transform có xóa cả tone marks và vowel-shape marks hay không; so `a/ă/â`, `o/ô/ơ`, `u/ư` và tone variants. Tách exact match, tone-insensitive fallback và full accent-insensitive behavior; review expected with product/locale owners. Rebuild only derived index version; không đổi raw/display names.

### 17.7. Runbook G — Turkish I / German ß mismatch

Kiểm locale tag thật, root vs locale casing, full casefold vs lowercase, ICU version và server/client mapping. Dùng corpus `I/İ/i/ı`, `Straße/Strasse`, Greek sigma. Nếu field là identifier, theo fixed server contract; nếu natural-language search, chọn locale behavior. Không gọi `lowercase(Locale.current)` làm permanent unique key.

### 17.8. Runbook H — Result highlight lệch text

Kiểm search key đã NFC/casefold/diacritic-fold/tokenize chưa; offsets trả về đo byte, UTF-16, scalar hay grapheme? Cần mapping transformed range về original display span; test expansion, combining marks và emoji. Nếu engine không hỗ trợ mapping, highlight cả token/grapheme hoặc bỏ highlight thay vì cắt sai.

### 17.9. Runbook I — Search local và server khác khi offline

Ghi `index_version`, last rebuild time, analyzer/collation version và query locale. Reproduce cùng raw fixture trên local/server; xác định stale index hay intentionally different fallback. Rebuild background/resumable, giữ raw records và status rõ trong UI; không xóa cache/database để “làm mới” khi có offline user data.

### 17.10. Runbook J — Duplicate identifiers sau normalization migration

Tạo collision report bằng canonical identifier key trong restricted/staging environment; phân loại exact duplicate, confusable và accent-folded collision. Không auto merge accounts/records. Unique identity policy cần owner review, user resolution, audit trail và rollback plan. Search key collision chỉ ảnh hưởng search ranking, không phải bằng chứng cùng owner.

### 17.11. Runbook K — Sort order thay sau OS/DB update

Capture old/new runtime, ICU/CLDR/database collation version, locale, strength, data set và tie-break. Chạy corpus trước/sau; xác định behavior change do locale data hay app code. Nếu sort key được persist, rebuild versioned index và pagination cursors; không sửa display values để giữ thứ tự cũ.

### 17.12. Runbook L — IME composition làm search request sai

Kiểm marked/composing state, debounce, query generation, cancellation và stale responses. Chỉ query sau commit theo contract; request phải gắn locale/filter/index version. Test Telex candidate update, Japanese candidate selection, dictation và rapid input; response cũ không được ghi đè query mới.

### 17.13. Runbook M — Confusable/bidi/zero-width security report

Giữ raw sequence trong restricted evidence, render escaped/annotated; xác định field type (natural text vs identifier), script policy và UTS #39 risk. Không tự strip joiners cần thiết, không auto merge confusables và không đưa raw malicious text vào terminal/chat public. Nếu identifier có thể giả mạo account/domain, chuyển security review.

### 17.14. Runbook N — Unicode query gây ANR/CPU spike

Kiểm query length theo bytes/graphemes, repeated combining marks, regex complexity, tokenizer loops, fuzzy search fan-out và main-thread work. Reproduce bằng synthetic stress có giới hạn, profile CPU/memory, thêm cancellation/timeouts/rate limits và indexed query. Không chỉ tăng timeout hoặc truncate bytes giữa cluster.

### 17.15. Runbook O — Đóng issue bằng evidence

~~~text
Issue ID and platform/build/OS:
Raw fixture ID and escaped scalar representation:
Locale, IME, normalization/search policy version:
Search/index/collation/ICU version:
Expected behavior and source of expectation:
Actual before/after and device/backend evidence:
Root cause layer and confidence:
Regression cases added (Uxx IDs):
Migration/index rebuild and offline safety:
Owner, release target and follow-up:
~~~

Issue chỉ được đóng khi expected/actual khớp, data/display values không bị phá, Android/iOS/backend parity được xét và chưa chạy tests được ghi `NOT RUN`.

## 18. Checklist nghiệm thu Unicode cho mobile product

### 18.1. Contract và data model

- [ ] Mỗi field xác định natural text, identifier, secret, filename hay search query.
- [ ] Display/raw value tách khỏi normalized/search key.
- [ ] Storage normalization (nếu có) được version hóa và thống nhất client/server.
- [ ] NFC/NFD/NFKC/NFKD chỉ dùng theo policy; compatibility normalization có review.
- [ ] Đơn vị max length ghi rõ bytes/code units/scalars/graphemes/display width.
- [ ] Password/token/opaque IDs không bị lowercase/strip/normalize tùy tiện.
- [ ] Search semantics ghi case, diacritic, punctuation, whitespace, prefix/fuzzy.
- [ ] Sort semantics ghi locale, strength/options, nulls và tie-break.
- [ ] Unknown/unsupported language fallback có hành vi rõ.
- [ ] Unicode/ICU/CLDR/analyzer versions được ghi khi ảnh hưởng kết quả.

### 18.2. Android input/search

- [ ] EditText/Compose giữ composing text, selection và IME state.
- [ ] Telex/Japanese/Korean IMEs được test trên thiết bị phù hợp.
- [ ] Paste/dictation/autofill/accessibility input được hỗ trợ.
- [ ] Không rewrite Editable mỗi callback composition.
- [ ] UTF-16 selection offsets không bị dùng như grapheme indexes.
- [ ] Collator/BreakIterator API level/fallback được kiểm.
- [ ] Main-thread normalization/index rebuild được tránh.
- [ ] Query debounce/cancellation/generation có test.
- [ ] R8/locale resources/release artifact được xem nếu bug chỉ production.
- [ ] Offline index migration không xóa raw data.

### 18.3. iOS input/search

- [ ] UITextField `markedTextRange` được kiểm trước validation destructive.
- [ ] SwiftUI binding không làm mất composition/cursor.
- [ ] Swift String.Index và NSRange UTF-16 được convert đúng.
- [ ] Backspace/selection với emoji/combining marks được test.
- [ ] VoiceOver/dictation/hardware keyboard được test.
- [ ] Locale cụ thể dùng compare APIs rõ ràng khi cần.
- [ ] Core Data/SQLite/SwiftData search semantics được kiểm theo store.
- [ ] iPhone/iPad scenes và OS/Unicode versions có coverage.
- [ ] Background index rebuild có progress/resume/cancel.
- [ ] TestFlight/simulator không thay thế physical IME testing.

### 18.4. Search/sort/backend

- [ ] Golden corpus chứa NFC/NFD, locale-specific casing và emoji.
- [ ] Tokenization phù hợp script/language, không chỉ split spaces.
- [ ] Exact/folded/fuzzy ranking được phân biệt.
- [ ] Search offsets map đúng về original display text.
- [ ] SQL/search DSL parameterized/escaped.
- [ ] Unique identifier constraints tách khỏi collation/fuzzy match.
- [ ] Local/server analyzer/index versions được đối chiếu.
- [ ] Sort tie-break deterministic và cursor pagination ổn định.
- [ ] Server/client ordering authority được quy định.
- [ ] Rebuild/reindex có migration plan và rollback.

### 18.5. Security và privacy

- [ ] Confusables/mixed scripts được đánh giá với identifier risk.
- [ ] Bidi controls/zero-width chars được xử lý theo field.
- [ ] Natural-language joiners hợp lệ không bị strip mù.
- [ ] Filename không dùng làm authorization/storage key.
- [ ] Logs escape controls và không chứa raw PII/secrets.
- [ ] Long combining sequences/regex/query complexity được giới hạn.
- [ ] Normalization không bị nhầm là sanitization.
- [ ] Collision report không tự merge accounts/records.
- [ ] Search access control áp dụng trước/sau ranking đúng.
- [ ] Diagnostics có access/retention policy.

### 18.6. QA và release

- [ ] U01–U80 có expected riêng và fixture độc lập.
- [ ] Actual chưa có được đánh `NOT RUN`, không tự PASS.
- [ ] Golden corpus chạy trên Android, iOS và backend versions hỗ trợ.
- [ ] OS/ICU/CLDR upgrade có regression review.
- [ ] Test migration từ old index/schema và process death.
- [ ] UI tests thực hiện IME composition/paste/selection thật.
- [ ] Metrics search latency/memory/cancellation có sample/window.
- [ ] Known locale limitations được ghi cho product/support.
- [ ] Release candidate test đúng min OS/SDK/IME requirements.
- [ ] Rollback/rebuild không làm mất original text hoặc offline records.

### 18.7. Mẫu xác nhận một ca kiểm thử

~~~text
Case ID / run ID:
Platform, app build, OS/runtime/ICU:
Locale, keyboard/IME and input method:
Raw input (escaped scalar sequence, privacy-safe):
Expected normalization/search/sort behavior:
Actual display text, query match and result order:
Grapheme/UTF-16/UTF-8 measurements:
Index/analyzer/collation version:
Backend parity and offline state:
Evidence, status PASS/FAIL/NOT RUN/N/A:
Owner, defect ID and retest:
~~~

### 18.8. Câu hỏi trước khi gọi “Unicode support đã hoàn chỉnh”

1. App đếm “ký tự” theo đơn vị nào và API/server có cùng giới hạn không?
2. NFC/NFD có được so đúng ở cả storage, index và backend?
3. Search có case/diacritic behavior rõ theo từng field/locale không?
4. Vietnamese tone marks có bị gộp quá mức không?
5. Turkish I, German ß, Greek sigma và CJK tokenization có corpus không?
6. Sort có localized collation, stable tie-break và pagination đúng không?
7. IME composition có được giữ, cursor có đứng đúng boundary không?
8. Search index offline có version/migration và không mất original text?
9. Confusable/bidi/zero-width input có được xử lý an toàn mà không phá ngôn ngữ hợp lệ?
10. Tests đã chạy trên thiết bị/OS/IME được hỗ trợ, hay chỉ có expected scenarios?

Nếu chưa trả lời được, mô tả phạm vi hỗ trợ và rủi ro còn lại; đừng quảng cáo “Unicode compliant” chỉ vì string lưu bằng UTF-8.

## 19. Tài liệu tham khảo, mô hình quyết định và kết luận

### 19.1. Unicode Standards

- [Unicode Standard](https://www.unicode.org/versions/latest/): định nghĩa character encoding, scalar values, properties và behavior tổng thể.
- [UAX #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): NFC/NFD/NFKC/NFKD, canonical/compatibility equivalence.
- [UAX #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme cluster, word và sentence boundaries.
- [UTS #10 — Unicode Collation Algorithm](https://www.unicode.org/reports/tr10/): collation model, levels và sort keys.
- [UTS #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): confusables, mixed-script identifiers và security profiles.
- [Unicode Character Database](https://www.unicode.org/ucd/): properties, decomposition mappings và data files.

Các báo cáo chuẩn có version. Khi viết test expected, ghi version áp dụng và xem release notes nếu Unicode/ICU/CLDR thay đổi.

### 19.2. CLDR và ICU

- [Unicode CLDR](https://cldr.unicode.org/): locale data cho collation, formatting và language-specific tailoring.
- [CLDR Collation](https://cldr.unicode.org/index/cldr-spec/collation): quy tắc sort/search theo locale.
- [ICU User Guide — Collation](https://unicode-org.github.io/icu/userguide/collation/): collators, strength, sort keys và locale behavior.
- [ICU User Guide — Break Iteration](https://unicode-org.github.io/icu/userguide/boundaryanalysis/): character/word/sentence boundary iteration.
- [ICU User Guide — Normalization](https://unicode-org.github.io/icu/userguide/transforms/normalization/): normalization APIs/concepts.

ICU/CLDR version được ship cùng OS/runtime/database có thể khác nhau. Không persist ICU sort key như một opaque permanent identifier; ghi config/version và rebuild khi cần.

### 19.3. Android

- [Android Developers — InputConnection](https://developer.android.com/reference/android/view/inputmethod/InputConnection): composing text, commit và giao tiếp IME.
- [Android Developers — BaseInputConnection](https://developer.android.com/reference/android/view/inputmethod/BaseInputConnection): composing spans và helper APIs.
- [Android Developers — EditText](https://developer.android.com/reference/android/widget/EditText): text input/selection trên Android Views.
- [Android Developers — Jetpack Compose text input](https://developer.android.com/develop/ui/compose/text/user-input): TextField state, selection và text input APIs.
- [Android API — ICU Collator](https://developer.android.com/reference/android/icu/text/Collator): locale-aware collation.
- [Android API — ICU BreakIterator](https://developer.android.com/reference/android/icu/text/BreakIterator): character/word boundary iteration.

Kiểm min API và API behavior của Android versions thực tế; nếu dùng thư viện ICU ngoài platform, kiểm version/size/updates và license.

### 19.4. Apple platforms

- [Apple Developer — Swift String](https://developer.apple.com/documentation/swift/string): Character, Unicode views và indexing.
- [Apple Developer — UITextInput](https://developer.apple.com/documentation/uikit/uitextinput): marked text, selection, positions/ranges.
- [Apple Developer — UITextRange](https://developer.apple.com/documentation/uikit/uitextrange): text range APIs.
- [Apple Developer — Foundation String Compare](https://developer.apple.com/documentation/foundation/nsstring): compare/search/normalization bridging APIs.
- [Apple Developer — Locale](https://developer.apple.com/documentation/foundation/locale): locale identifiers/preferences.
- [Apple Developer — TextKit](https://developer.apple.com/documentation/uikit/textkit): layout, text storage và rendering.

Kiểm behavior theo deployment target/iOS versions và API cụ thể. Swift `Character`/Foundation `NSRange` là hai hệ indexing khác nhau; conversion phải được kiểm.

### 19.5. Search/database và security

- [SQLite FTS5](https://www.sqlite.org/fts5.html): full-text search virtual tables, tokenizer configuration và query syntax.
- [PostgreSQL Collation Support](https://www.postgresql.org/docs/current/collation.html): database locale/collation và version concerns.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): validation theo semantics và allowlist khi phù hợp.
- [OWASP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html): parameterized queries và injection prevention.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security requirements cho storage, auth, network và privacy.

Các tài liệu này là điểm bắt đầu, không thay schema review hoặc security assessment của ứng dụng cụ thể. FTS tokenizer/collation của SQLite/PostgreSQL không tự giống ICU/Apple Foundation.

### 19.6. Cây quyết định cho một chuỗi văn bản

~~~text
User text arrives
  |
  +-- What kind of field is it?
  |      Natural text / identifier / secret / filename / query
  |
  +-- Is input composition complete?
  |      NO -> preserve IME/marked state and selection
  |      YES -> validate at field boundary
  |
  +-- What representation is required?
  |      UTF-8 bytes / UTF-16 interoperability / scalar / grapheme
  |
  +-- Is canonical equivalence required?
  |      YES -> apply agreed NFC/NFD storage/search policy
  |      NO -> preserve exact input according to contract
  |
  +-- Is search case/diacritic insensitive?
  |      -> use a separate, versioned search transform
  |
  +-- Is ordering localized?
  |      -> locale collator + stable deterministic tie-break
  |
  +-- Does server own index/order?
         -> keep client/API pagination and versions consistent

Always: preserve display data, protect identifiers, test IME,
        security controls, offline index migration and backend parity.
~~~

### 19.7. Mười hai ngộ nhận phổ biến

~~~text
"UTF-8 means one byte per character."                     -> FALSE
"String.length is always the number of visible characters."-> FALSE
"One Unicode scalar always equals one grapheme."           -> FALSE
"NFC removes accents."                                     -> FALSE
"NFKC is safe for every user field."                       -> FALSE
"lowercase(Locale.ROOT) is full Unicode case folding."     -> FALSE
"Accent-insensitive Vietnamese search can remove all marks."-> FALSE
"Collator equality means two identifiers are identical."   -> FALSE
"A TextField change callback is always a committed key."   -> FALSE
"NFC prevents homoglyph/confusable spoofing."              -> FALSE
"Server ORDER BY is identical across every database locale."-> FALSE
"A screenshot proves Unicode normalization and offsets."   -> FALSE
~~~

Những ngộ nhận này gây lỗi khác nhau: mất dấu, cursor sai, sort không ổn định, duplicate identifiers, lộ/nhầm account và pagination thiếu item. Hãy xác định **field semantics + locale + representation + version** trước khi chọn API.

### 19.8. Lộ trình triển khai thực tế

1. Kiểm kê fields: natural text, identifier, password, filenames, search query.
2. Chốt contract cho storage normalization, case/diacritic search và localized sort.
3. Tạo golden corpus có escaped scalar sequences và expected behavior.
4. Xây text input theo IME/marked composition, giữ selection và grapheme boundaries.
5. Tạo versioned search keys/index và parameterized server query.
6. Chọn authoritative sort owner, stable tie-break và cursor pagination.
7. Chạy Android/iOS/backend tests, device IMEs và Unicode security cases.
8. Version/migrate index an toàn, monitor latency/mismatch và hỗ trợ offline clients.

Làm theo thứ tự này giúp tránh sửa một bug bằng transform toàn cục làm sai tên, password hoặc identifiers khác.

### 19.9. Giới hạn của bài học

- Code Kotlin/Swift và API samples là ví dụ hướng dẫn, **chưa được compile/test** trên project, Android/iOS SDK hoặc database thật.
- Các chuỗi, records, locale policy và U01–U80/FieldNotes A–M là fixtures học tập; không đại diện user data hoặc một chuẩn product duy nhất.
- Vietnamese tone-insensitive search, mapping `đ → d`, punctuation folding và fuzzy ranking là quyết định sản phẩm; phải được locale/product owners duyệt.
- ICU/CLDR/Unicode versions, Android API levels và iOS releases thay đổi; expected behavior cần pin version hoặc review khi nâng cấp.
- Ma trận **U01–U80** là test plan; chưa chạy thì status phải là `NOT RUN`.
- **STEP 4** hoàn tất khi đúng Markdown được ghi/readback và YAML status được cập nhật; **STEP 6** academic/content QA là bước độc lập chưa thực hiện.

### 19.10. Kết luận

**Kiểm tra tìm kiếm, sắp xếp và nhập liệu Unicode** đòi hỏi nhìn văn bản ở đúng đơn vị và đúng ngữ cảnh. Byte, UTF-16 code unit, Unicode scalar và grapheme cluster trả lời những câu hỏi khác nhau; NFC/NFD giải quyết canonical equivalence nhưng không tự loại dấu; case folding không giống lowercase; collation theo locale không giống sort theo code point. Trên mobile, IME composition, marked text, cursor/selection và lifecycle của TextField có thể khiến một phép normalize đúng về mặt dữ liệu vẫn phá trải nghiệm nhập liệu nếu chạy sai thời điểm.

Một thiết kế bền vững giữ **display text** tách khỏi **normalized/search key**, định nghĩa policy theo từng field/locale, dùng collation có version và deterministic tie-break, đồng thời bảo đảm Android, iOS, offline index và backend hiểu cùng contract. Search không được thay thế authorization/identity; confusable, bidi và zero-width characters cần được xử lý theo security context mà không loại bỏ mù quáng các ký tự hợp lệ của ngôn ngữ. Length/cursor/highlight phải tôn trọng grapheme boundaries và offset system.

Ma trận **U01–U80**, thực hành **FieldNotes A–M**, các mẫu Kotlin/Swift, golden corpus, runbooks và checklist giúp biến những lỗi “chỉ xảy ra với một keyboard/ngôn ngữ/OS” thành các phép kiểm có thể lặp lại. Mục tiêu không phải ép mọi chuỗi về ASCII hay làm mọi locale cho ra một thứ tự giả tạo, mà là **giữ nguyên ý nghĩa văn bản của người dùng, tìm đúng theo policy đã công bố và hiển thị/sắp xếp nhất quán trong phạm vi ứng dụng hỗ trợ**.
