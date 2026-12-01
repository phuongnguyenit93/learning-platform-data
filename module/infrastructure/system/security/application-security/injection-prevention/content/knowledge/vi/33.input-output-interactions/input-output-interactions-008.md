# Preserve legitimate Unicode: bảo toàn Unicode hợp lệ xuyên suốt input, xử lý và output

> **Chương:** Input và output relationship  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề trực tiếp:** Preserve legitimate Unicode — chấp nhận và bảo toàn dữ liệu văn bản Unicode hợp lệ khi đi qua HTTP, parser, validation, normalization, lưu trữ, truy vấn và output encoding; đồng thời ngăn dữ liệu không tin cậy đổi thành cú pháp thực thi. **Không đánh đồng “phòng injection” với “xóa dấu tiếng Việt/emoji/ký tự ngoài ASCII”.**

## Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt byte, UTF-8, Unicode scalar value/code point, code unit và grapheme cluster; hiểu vì sao “độ dài string” khác số ký tự mà người đọc nhìn thấy.
2. Giải thích Unicode normalization (`NFC`, `NFD`, `NFKC`, `NFKD`) và khi nào nên chuẩn hóa **theo chính sách từng trường dữ liệu** thay vì biến đổi mọi chuỗi một cách mù quáng.
3. Phân biệt **giữ nguyên nội dung hợp lệ**, **validation theo miền nghiệp vụ**, **canonicalization** và **output encoding theo ngữ cảnh**.
4. Xử lý UTF-8 không hợp lệ, lone surrogate, combining marks, emoji/ZWJ, tiếng Việt, dấu cách đặc biệt và control characters mà không làm mất dữ liệu hợp lệ ngoài ý muốn.
5. Nhận biết Unicode confusables, mixed scripts, bidirectional controls và nguy cơ giả mạo định danh/log mà không “cấm toàn bộ Unicode” một cách thiếu cơ sở.
6. Thiết kế một pipeline: bytes → strict decoder → schema/field policy → canonical key nếu cần → storage UTF-8 → SQL binding → output encoding cho HTML/JSON/URL/log.
7. Minh họa kỹ thuật bằng Python, JavaScript/TypeScript, Java và các ví dụ database/UI phù hợp.
8. Xây ma trận test Unicode round-trip, authorization, normalization collision, query/search và injection tại downstream sinks.

## 1. Preserve legitimate Unicode nghĩa là gì?

**Preserve legitimate Unicode** là nguyên tắc giữ nguyên hoặc biến đổi **có chủ đích, được công bố và kiểm thử** những ký tự Unicode hợp lệ mà ứng dụng cần hỗ trợ. Mục tiêu kép:

- **Tính đúng đắn:** tên “Nguyễn Thị Ánh”, địa chỉ “Đà Nẵng”, nhãn “café”, tiếng Nhật/Ả Rập, emoji và văn bản dùng combining marks vẫn mang đúng nội dung sau lưu và hiển thị.
- **An ninh:** những ký tự này không được phép phá ranh giới cú pháp SQL, HTML, URL, shell, LDAP, template hoặc chính sách định danh.

Một cách xử lý sai:

```js
// KHÔNG NÊN: biến tên hợp lệ thành dữ liệu khác.
function sanitizeName(input) {
  return input.replace(/[^A-Za-z0-9 ]/g, "");
}

sanitizeName("Nguyễn Thị Ánh");
// Nguyn Th nh — mất dấu, mất một số ký tự.
```

Regex trên vừa không ngăn SQL injection nếu đầu ra vẫn bị ghép vào SQL, vừa gây **data corruption**, phân biệt đối xử ngôn ngữ và tăng khả năng va chạm tên.

### 1.1. Nguyên tắc quan trọng nhất

> **Không biến dữ liệu thành “an toàn” bằng cách loại bỏ ký tự Unicode hợp lệ.** Hãy xác định **ngữ nghĩa field** trước; giữ data là data và dùng **API/encoder đúng sink** khi output.

Ví dụ một tên hiển thị có chứa ký tự `'`, `&`, `<` hay ký tự có dấu có thể vẫn hợp lệ. Khi đưa tới SQL, dùng **prepared statement**. Khi xuất ra HTML text, dùng text-node/HTML escaping. Khi đưa vào URL query, dùng URL query serializer. Không cần làm mất tên gốc để chống injection.

### 1.2. “Hợp lệ” phụ thuộc trường dữ liệu

Không có một allowlist Unicode áp dụng cho mọi field.

| Field | Unicode hợp lệ thường gặp | Chính sách khác cần xem xét |
|---|---|---|
| Tên hiển thị | Tiếng Việt có dấu, nhiều ngôn ngữ, khoảng trắng, dấu câu | Length theo grapheme/code point, control/Bidi policy, HTML escaping |
| Bài đánh giá/bình luận | Đa ngôn ngữ, emoji, xuống dòng | Size quotas, formatting policy, HTML sanitization nếu cho HTML |
| Tên đăng nhập | Có thể Unicode hoặc ASCII theo sản phẩm | Normalization, casefold, confusable/mixed-script, unique index |
| Email address | Domain có IDNA; local-part theo mail ecosystem thực tế | Hợp đồng hỗ trợ SMTPUTF8, IDNA và case policy |
| Mật khẩu/passphrase | Có thể chứa Unicode | Exact-match/canonicalization protocol **bất biến**, hashing, không tự thay input |
| Slug/resource ID | Có thể chủ đích chỉ ASCII | Pattern/opaque ID, không suy “ASCII-only” cho mọi text field |
| File name | Có thể Unicode | Path separators, reserved names, storage mapping, authorization |
| Log/audit display | Dữ liệu Unicode nhưng không được làm giả cấu trúc log | Structured logging, escaping control chars/Bidi visualization |
| Search query | Ngôn ngữ tự do, combining marks | Search normalization/index policy, query parameterization |

**“Preserve” không đồng nghĩa cho mọi code point vào mọi field.** Nó đòi chính sách rõ ràng cho từng loại dữ liệu và bảo toàn **những gì contract công bố là được phép**.

### 1.3. Phòng injection không phải vấn đề “chữ lạ”

Một chuỗi ASCII như `' OR 1=1 --` có thể nguy hiểm nếu được ghép thành SQL. Một chuỗi Unicode nhiều dấu không tự gây SQL injection chỉ vì có ký tự ngoài ASCII.

Cốt lõi của injection: **dữ liệu không tin cậy bị diễn giải như cú pháp/lệnh/biểu thức ở sink**. Giải pháp chính là tách cấu trúc với dữ liệu và áp context-safe encoding, không đặt mọi trách nhiệm lên character allowlist.

## 2. Byte, code point, code unit và grapheme cluster

### 2.1. UTF-8 là một encoding, không phải một ký tự

Trong Unicode, ký tự có thể được biểu diễn bằng **code point**. UTF-8 chuyển các Unicode scalar values thành chuỗi bytes, một code point thường cần từ **1 đến 4 bytes**.

Ví dụ:

| Văn bản | Ghi chú |
|---|---|
| `A` | 1 UTF-8 byte |
| `é` (U+00E9) | 2 UTF-8 bytes |
| `ệ` (U+1EC7) | 3 UTF-8 bytes |
| `😀` (U+1F600) | 4 UTF-8 bytes |

Con số này giả định **dạng code point được nêu**; cùng một văn bản nhìn giống nhau có thể dùng nhiều code points khác nhau qua combining marks.

### 2.2. Code point chưa chắc là “một ký tự nhìn thấy”

“é” có thể được biểu diễn bằng:

```text
Precomposed: U+00E9  LATIN SMALL LETTER E WITH ACUTE
Decomposed:  U+0065  LATIN SMALL LETTER E
             U+0301  COMBINING ACUTE ACCENT
```

Hai chuỗi có thể được render gần như giống nhau nhưng có **số code points, bytes và phép so sánh nhị phân khác nhau**.

Ví dụ Python:

```python
a = "\u00E9"
b = "e\u0301"

assert a != b
assert len(a) == 1
assert len(b) == 2
```

Đây không phải một chuỗi “độc hại”; nó cho thấy cần định nghĩa rõ **so sánh, chuẩn hóa và lưu trữ**.

### 2.3. Grapheme cluster là đơn vị người dùng thường cảm nhận

Một **extended grapheme cluster** có thể gồm nhiều code points được hiển thị như một ký tự/symbol, ví dụ:

- `e` + dấu sắc combining.
- Emoji với skin-tone modifier.
- Emoji sequence ghép bằng **zero-width joiner** (ZWJ).
- Cờ quốc gia gồm regional indicator symbols.

Điều đó ảnh hưởng length limits, cursor movement, substring/truncation, input UI và SMS/push notifications. Không nên cắt chuỗi theo byte ở giữa UTF-8 sequence, hoặc theo code unit ở giữa surrogate pair/emoji sequence.

### 2.4. JavaScript `length` đếm UTF-16 code units

```js
console.log("A".length);       // 1
console.log("😀".length);      // 2
console.log([... "😀"].length); // 1 code point
```

`[...string]` dùng iteration theo Unicode code points (không nhất thiết grapheme clusters). Một emoji family ghép bằng ZWJ có thể vẫn là **nhiều code points nhưng một grapheme**.

### 2.5. Giới hạn nên theo đơn vị nào?

| Mục đích | Đơn vị thích hợp để cân nhắc |
|---|---|
| HTTP payload/memory | Bytes sau đúng encoding |
| JSON parser / DB max bytes | Bytes, depth, node count |
| UI “tối đa 40 ký tự hiển thị” | Grapheme clusters (với định nghĩa segmentation) |
| Search token length | Code points/tokens theo search engine |
| Fixed protocol identifier | Grammar + code points/bytes theo spec |
| Field database VARCHAR | Phụ thuộc DB engine/collation và đơn vị length cụ thể |
| Security processing quotas | Kết hợp bytes, code points, graphemes và runtime cost |

Không giả định `length` của một runtime tương đương **số ký tự mà người dùng nhìn thấy** hoặc byte count ở network/database.

## 3. Ví dụ tiếng Việt và Unicode hợp lệ cần được bảo toàn

Các chuỗi hợp lệ thường gặp:

```text
Nguyễn Thị Ánh
Đặng Quốc Bảo
Đà Nẵng
cà phê & trà
Xin chào 👩‍💻
“Dữ liệu” — phiên bản 2
東京
مرحبًا
café
é  (e + combining acute accent)
```

Một hệ thống cố tình xóa mọi ký tự không thuộc `[A-Za-z0-9]` sẽ:

1. Làm sai tên, mất dấu và nhiều ngôn ngữ.
2. Phá cách viết của văn bản hoặc emoji.
3. Có thể tạo **va chạm** giữa hai chuỗi vốn khác nhau.
4. Gây mất tính toàn vẹn giữa input và output.
5. **Không** thay prepared statements hay HTML-safe rendering.

### 3.1. Những biến đổi mất dữ liệu phổ biến

```python
import re
import unicodedata

name = "Nguyễn Thị Ánh"

# Không nên coi đây là xử lý bảo mật chung.
ascii_only = name.encode("ascii", errors="ignore").decode("ascii")

# Không nên áp dụng cho tên người nếu không có policy.
without_marks = "".join(
    c for c in unicodedata.normalize("NFD", name)
    if unicodedata.category(c) != "Mn"
)

# Đây là các biến đổi một chiều/mất thông tin,
# không phải injection prevention.
```

Có business use case cần **accent-insensitive search key** hoặc transliteration để tạo slug; hãy lưu **bản gốc** và tạo **derived key** riêng, không ghi đè tên hiển thị.

### 3.2. Không kết luận mọi dấu combining là đáng ngờ

Combining marks là thành phần đúng của nhiều hệ chữ viết. Cấm mọi ký tự thuộc Unicode general category `Mn` có thể làm hỏng tiếng Việt dạng decomposed, tiếng Ả Rập và nhiều ngôn ngữ khác.

Với một **identifier có security semantics**, bạn có thể định nghĩa grammar và normalization chặt. Nhưng với **free text/display name**, chính sách như vậy có thể phá legitimate content.

## 4. Unicode là dữ liệu; cú pháp thuộc về sink

Một hệ thống thường xử lý cùng một string qua nhiều đích:

```mermaid
flowchart TD
    A["Tên gốc: Nguyễn Thị Ánh & Co."] --> B["JSON serializer"]
    A --> C["SQL bound parameter"]
    A --> D["HTML text/attribute encoding"]
    A --> E["URL query serializer"]
    A --> F["Structured log field"]
    B --> G["UTF-8 JSON response"]
    C --> H["Database lưu đúng giá trị"]
    D --> I["UI hiển thị text, không tạo HTML code"]
    E --> J["Query parameter, không sinh key mới"]
    F --> K["Audit với control chars được xử lý"]
```

### 4.1. Không lưu “chuỗi đã escape cho mọi nơi”

`&lt;`, `%26`, `\u0026`, `&#38;` có thể xuất hiện ở các dạng biểu diễn khác nhau của cùng một ý niệm về ký tự `&`/`<` trong các ngữ cảnh khác nhau. Nhưng **không tồn tại một dạng encoded duy nhất phù hợp với mọi sink**.

Ví dụ dùng HTML-escaped display name làm dữ liệu gốc trong DB sẽ dẫn tới double escaping hoặc hiển thị `&amp;` thành text, trong khi raw text được gắn vào HTML source trực tiếp lại gây XSS.

### 4.2. Unicode hợp lệ có thể chứa dấu cú pháp

Một tên doanh nghiệp có `&` hoặc apostrophe `'`; một bình luận có dấu `<` và `>`. Trong HTML text, các ký tự này cần **HTML escaping hoặc text-node insertion**; trong SQL phải **bind parameters**, không xóa chúng khỏi dữ liệu gốc.

```ts
// Không dùng output transformation để chống SQL.
const unsafe = "SELECT * FROM people WHERE name='" + name + "'";

// Dùng placeholder đúng với database driver.
const rows = await db.query(
  "SELECT * FROM people WHERE name = $1 AND tenant_id = $2",
  [name, identity.tenantId]
);
```

Placeholder `$1`, `$2` ở đây là cú pháp của một loại SQL driver (ví dụ PostgreSQL); hãy dùng đúng dialect/API thực tế. **Prepared statement tách cấu trúc SQL khỏi Unicode text**, kể cả dấu nháy, emoji hoặc combining mark.

### 4.3. Output encoding diễn ra khi chạm sink

```js
// DOM-safe text:
nameElement.textContent = userDisplayName;

// Không nên ghép raw text thành HTML source.
nameElement.innerHTML = "<span>" + userDisplayName + "</span>";
```

`textContent` giữ dấu tiếng Việt/emoji như **text**, không compile nội dung thành HTML. Nếu ứng dụng chủ đích cho rich HTML, cần sanitizer với policy phù hợp, không phải xóa Unicode.


## 5. Unicode normalization: NFC, NFD, NFKC và NFKD

**Unicode normalization** biến đổi chuỗi code points về một dạng chuẩn theo quy tắc Unicode. Nó hữu ích để so sánh các cách biểu diễn tương đương, nhưng không phải một “bộ lọc ký tự độc hại”.

### 5.1. Canonical equivalence: NFC và NFD

Hai cách viết `é`:

```text
NFC-like input: U+00E9          → é
NFD-like input: U+0065 U+0301  → e + combining acute
```

Về mặt **canonical equivalence**, hai chuỗi tương đương. Các dạng:

- **NFC:** canonical decomposition, rồi canonical composition.
- **NFD:** canonical decomposition, không composition.

Ví dụ Python:

```python
import unicodedata

precomposed = "\u00e9"
decomposed = "e\u0301"

assert precomposed != decomposed
assert unicodedata.normalize("NFC", precomposed) == \
       unicodedata.normalize("NFC", decomposed)
assert unicodedata.normalize("NFD", precomposed) == \
       unicodedata.normalize("NFD", decomposed)
```

**NFC không phải luôn giữ nguyên chuỗi bytes**, dù nó bảo toàn canonical equivalence. Nếu yêu cầu audit byte-for-byte hoặc chữ ký trên raw input, phải nêu rõ nơi nào được phép normalize và chữ ký áp trên representation nào.

### 5.2. Compatibility equivalence: NFKC/NFKD có thể mất phân biệt

**NFKC** và **NFKD** có thêm **compatibility decomposition**. Chúng có thể làm những ký tự có khác biệt trình bày/ngữ nghĩa được đưa về cùng chuỗi.

Ví dụ:

```python
import unicodedata

assert unicodedata.normalize("NFKC", "①") == "1"
assert unicodedata.normalize("NFKC", "ﬁ") == "fi"
```

Đây không phải hành vi phá mã hóa — nó là semantics của compatibility normalization — nhưng có thể **làm mất khác biệt mà một sản phẩm cần giữ**.

Với một mã sản phẩm, tài liệu pháp lý, tên nghệ sĩ, ký hiệu toán hoặc văn bản tự do, không tự động chọn NFKC nếu không có đặc tả rõ.

### 5.3. Bảng quyết định sơ bộ

| Dạng | Mục đích khái quát | Cân nhắc |
|---|---|---|
| `NFC` | Canonical equivalence + composition | Thường phù hợp cho text processing/search theo policy, nhưng **thay bytes** |
| `NFD` | Canonical decomposition | Hữu ích cho pipeline phân tích/chuyển đổi, không mặc định là storage format |
| `NFKC` | Compatibility folding + composition | Có thể biến đổi ký hiệu, typography; cần kiểm tra collisions |
| `NFKD` | Compatibility decomposition | Có thể dùng cho derived search/transliteration key, không ghi đè dữ liệu gốc khi cần giữ |

**Không có quy tắc “mọi input phải NFKC trước lưu”.** Quy tắc đúng phụ thuộc domain, yêu cầu so sánh và sự chấp thuận của sản phẩm.

### 5.4. Normalize một lần ở ranh giới được định nghĩa

Một pipeline cần quyết định **từ đâu tới đâu** sử dụng NFC:

```text
User text (Unicode)
  → UTF-8 strict decoding
  → Unicode scalar validation
  → normalize NFC nếu field policy quy định
  → validate field schema/quota
  → storage + comparison theo contract
```

Nếu backend kiểm tra username sau NFC nhưng database unique index dùng collation hoặc normalization khác, hai chuỗi có thể không được coi là cùng định danh. Ngược lại, nếu backend phân biệt và database gộp, user có thể gặp lỗi uniqueness hoặc lựa chọn nhầm account.

**Bất biến:** kiểm tra, lưu, lookup và so sánh định danh phải thống nhất trên **cùng một canonical key và policy**.

### 5.5. Normalization không làm input thành an toàn cho HTML/SQL

Một chuỗi sau `NFC` hoặc `NFKC` vẫn có thể chứa dấu `<`, apostrophe, `&` hoặc từ khóa SQL. Normalization không thay:

- HTML contextual escaping.
- SQL parameterization.
- Shell argv separation.
- URL query/path component encoding.
- Template named variable binding.
- LDAP/XPath safe APIs.
- Phân quyền và giới hạn tài nguyên.

## 6. Bảo toàn bản gốc và tạo derived key khi cần so sánh

Nhiều hệ thống có hai nhu cầu đồng thời:

1. **Display value:** giữ chính tả, dấu, emoji và lựa chọn biểu diễn được phép của người dùng.
2. **Comparison/index value:** chuẩn hóa để tìm kiếm, chống duplicates hoặc match một định danh theo quy ước.

Thay vì ép chúng vào cùng một cột/string, hãy **lưu riêng theo mục đích**.

### 6.1. Ví dụ thiết kế dữ liệu

```text
display_name_original   = "Café & Trà"
display_name_nfc        = NFC(display_name_original)  // nếu cần
search_key              = domain_search_transform(display_name_original)
account_username_key    = identifier_profile(username) // nếu sản phẩm có
```

Không nhất thiết phải lưu cả bốn field; đây là mô hình minh họa. Cần định nghĩa rõ field nào là **nguồn sự thật** và field nào là chỉ mục dẫn xuất có thể tái tạo.

### 6.2. Accent-insensitive search khác dữ liệu gốc

Một sản phẩm có thể cho người dùng tìm `Da Nang` và nhận kết quả `Đà Nẵng`, nhưng đó là **search feature**. Nó không có nghĩa hệ thống nên đổi display name `Đà Nẵng` thành `Da Nang` khi lưu.

Các dạng search transformation có thể gồm:

- NFC/case folding theo locale.
- Accent-insensitive indexing/collation.
- Tokenization theo ngôn ngữ.
- Transliteration có kiểm soát.
- Synonyms/phonetic matching khi có nhu cầu.

Các phép chuyển này có thể mất thông tin hoặc tạo collisions; không dùng search key làm authorization identity nếu policy không thiết kế vậy.

### 6.3. Derived key phải có version

Unicode tables, normalization/case folding implementations và search libraries có thể thay đổi qua phiên bản. Đối với **identifier key/unique index** nhạy cảm, nên ghi nhận quy tắc và library/runtime version, có migration plan khi thay thuật toán.

Cần test rằng cùng một username không thể được tạo dưới hai dạng tương đương và dẫn tới hai account trái chính sách. Đồng thời không “merge accounts” chỉ bằng normalized key nếu chưa kiểm tra ownership/authorization.

### 6.4. Một tên người có thể không cần canonical uniqueness

Hai người hoàn toàn có thể cùng tên hoặc có tên hiển thị gần giống. Không áp chính sách username uniqueness, mixed-script hoặc anti-confusable quá mức lên display name chỉ để “an toàn”.

**Bảo vệ identity fields khác bảo vệ display fields.**

## 7. Case folding và thay đổi chữ hoa/thường

### 7.1. `lower()` không phải Unicode casefold hoàn chỉnh

Nhiều runtime hỗ trợ case conversion và Unicode case folding. Chúng khác nhau về mục đích và có thể có kết quả không giống nhau trên những ký tự đặc biệt.

Python:

```python
assert "Straße".lower() == "straße"
assert "Straße".casefold() == "strasse"
```

Nếu username comparison cần case-insensitive, phải định nghĩa **thuật toán/protocol**. Không tự thêm `lower()` vào những đường khác nhau và kỳ vọng mọi ngôn ngữ đều có semantics giống ASCII.

### 7.2. Case conversion phụ thuộc ngôn ngữ trong một số trường hợp

Các quy tắc viết hoa/chữ thường ở một số ngôn ngữ như tiếng Thổ Nhĩ Kỳ có đặc thù về chữ `I` và `i`. JavaScript `toLowerCase()` và `toLocaleLowerCase()` có thể khác nhau theo locale.

Ví dụ:

```js
const text = "I";
console.log(text.toLowerCase());          // "i"
console.log(text.toLocaleLowerCase("tr")); // có thể trả "ı"
```

Đối với **display text**, giữ bản gốc. Đối với **security identifier**, dùng một profile nhất quán đã định nghĩa thay vì phụ thuộc locale mặc định thay đổi theo máy chủ.

### 7.3. Không casefold dữ liệu bí mật tùy tiện

Với mật khẩu, recovery code, API key hoặc token, việc tự `trim`, `lower`, `casefold` hay NFKC trước hashing/verification có thể làm hai secret khác nhau thành cùng một credential, gây lỗi login và phá tính chính xác.

Một giao thức password có thể **quy định rõ** một normalization profile nào đó; nếu đã thiết kế vậy, client và server phải thống nhất và migration phải được đánh giá. **Không ngầm áp normalization mới lên hệ thống mật khẩu đang hoạt động**.

### 7.4. Cùng một chuỗi, nhiều cách so sánh

Ví dụ:

```text
Display:          giữ nguyên input hợp lệ
Search match:     locale-aware / accent-insensitive tùy product
Username key:     documented casefold + normalization profile
Password:         exact canonicalization protocol, nếu có
Digital signature: canonical bytes theo signing spec
```

Không dùng một `normalizeForSecurity()` chung cho mọi nơi.

## 8. Strict UTF-8 decoding và dữ liệu Unicode không hợp lệ

### 8.1. Bytes vào mạng cần quy tắc decoding rõ

Một request HTTP có thể gửi malformed UTF-8 bytes. Nếu parser tự thay bằng U+FFFD mà security check dùng raw bytes hoặc decoder khác, các lớp có thể **hiểu khác nội dung**.

Chính sách hợp lý cho JSON/UTF-8 API cần:

1. Giới hạn request body bytes trước khi giữ toàn bộ dữ liệu.
2. Kiểm tra Content-Type/charset theo hợp đồng.
3. Decode UTF-8 với hành vi được định nghĩa rõ khi gặp malformed bytes.
4. Parse JSON theo tiêu chuẩn và validate schema.
5. Không fallback Latin-1/UTF-16/YAML chỉ vì parser UTF-8 lỗi.

### 8.2. Python: `errors="strict"`

```python
def decode_utf8_payload(raw: bytes) -> str:
    if len(raw) > 64 * 1024:
        raise ValueError("Body too large")

    return raw.decode("utf-8", errors="strict")

assert decode_utf8_payload("Đà Nẵng".encode("utf-8")) == "Đà Nẵng"

try:
    decode_utf8_payload(b"\xff")
except UnicodeDecodeError:
    pass  # Chuyển thành lỗi input 400 theo API contract.
```

`errors="replace"` đôi khi hợp lý cho **hiển thị một nguồn dữ liệu hỏng** nếu ứng dụng cần không crash, nhưng nó có thể **mất thông tin** và không phù hợp với username, signature, object IDs hoặc dữ liệu đòi exact-match.

### 8.3. JavaScript: `TextDecoder` có chế độ fatal

```js
const decoder = new TextDecoder("utf-8", { fatal: true });

const raw = new Uint8Array([0xC4, 0x90]); // Đ
console.log(decoder.decode(raw)); // "Đ"

// Malformed UTF-8 -> TypeError với fatal: true.
const bad = new Uint8Array([0xFF]);
try {
  decoder.decode(bad);
} catch (error) {
  // Trả lỗi input an toàn; không log raw secrets.
}
```

`TextDecoder` có thể dùng chế độ thay thế mặc định; `fatal: true` thích hợp khi contract cần reject invalid UTF-8. Trong Node.js, `Buffer.toString("utf8")` có thể thay invalid bytes bằng U+FFFD; không coi đó là strict decoder nếu data integrity quan trọng.

### 8.4. JSON escape sequences và lone surrogates

JSON có escape như `"\\u00E9"` (văn bản hiển thị raw JSON escape), nhưng một số JSON parsers có thể cho ra code units hoặc strings chứa **unpaired surrogate** khi gặp escape không ghép đúng.

```json
{"name":"\uD800"}
```

JSON parser có thể có hành vi khác nhau đối với mẫu này: từ chối, chấp nhận một string có lone surrogate, hoặc thay bằng replacement character khi re-encode. Không giả định vì `JSON.parse` thành công thì toàn bộ Unicode scalar values đều hợp lệ.

Nếu API yêu cầu **valid Unicode scalar text**, validate chuỗi sau parse theo runtime, đặc biệt trước storage/signature/serializer và hệ thống dùng UTF-8 strict.

### 8.5. UTF-8 BOM và charset

Một JSON generator không nên thêm UTF-8 BOM. Một số JSON parsers có thể bỏ qua BOM, số khác không. Quy định và kiểm thử policy **đúng thư viện/phiên bản**; không diễn giải BOM như rủi ro injection tự thân.

Không ép dữ liệu hợp lệ sang ASCII chỉ để tránh charset bugs. Dùng UTF-8 end-to-end (hoặc encoding protocol được tài liệu quy định), kiểm soát conversion một cách có chủ đích.

### 8.6. Noncharacters khác invalid UTF-8

Unicode có code points được gán mục đích đặc biệt hoặc bị dành riêng (như một số noncharacters). **Không tự đồng nhất mọi ký tự không nên xuất hiện trong một field với malformed UTF-8**. Một chuỗi có thể là Unicode scalar sequence hợp lệ về encoding nhưng bị **business schema** từ chối vì field đó có grammar chặt.

Chia lỗi thành:

- **Encoding error:** bytes không giải mã được theo charset đã định.
- **Syntax error:** JSON/XML/... malformed.
- **Unicode/text policy error:** dữ liệu chứa một scalar/code point không thuộc profile của field.
- **Business validation error:** sai độ dài, format, ID ownership, permission.

Việc chia lớp giúp tránh fallback decoder, tránh biến dữ liệu sai thành dữ liệu mới và trả error code phù hợp.


## 9. Unicode confusables: giống nhau về hình dạng chưa chắc là cùng ký tự

**Confusables** là những chuỗi Unicode có thể trông giống nhau trong một số font/rendering contexts dù dùng các code points khác nhau. Đây là vấn đề đặc biệt với **username, domain, package name, repository name, mention và các định danh được tin cậy**.

### 9.1. Ví dụ hai chữ trông gần giống

```text
Latin a:    a  U+0061
Cyrillic а: а  U+0430
```

Hai ký tự này **không phải** canonical equivalents. `NFC` hoặc `NFKC` không được xem là một giải pháp chung để nhận diện mọi confusables.

Một người có thể tạo username được render giống username của nhân viên khác trong giao diện. Nếu UX chỉ hiển thị text mà không có trust indicator, người dùng có thể bị đánh lừa. Nhưng với nhiều người dùng quốc tế, chữ Cyrillic là **hợp lệ**, không thể cấm bừa chỉ vì gần giống chữ Latin.

### 9.2. Giải pháp phân tầng theo field

| Field | Cách tiếp cận hợp lý |
|---|---|
| Tên hiển thị | Cho phép đa ngôn ngữ, encode đúng UI, có thể gắn verified identity rõ |
| Username đăng nhập | Profile định danh, normalization/casefold, script/confusable policy theo sản phẩm |
| Tên tổ chức được xác minh | Có quy trình verification, display name có badge/ID riêng |
| Domain/URL | Parse và IDNA/canonical domain policy, hostname allowlist |
| API key/token | Exact bytes/string theo protocol, không confusable folding |
| Package/repository name | Quy tắc đặt tên theo ecosystem và cảnh báo confusable nếu cần |

Không dựa vào `lower()` hoặc `NFKC` như một “anti-spoofing algorithm” đầy đủ. Các tiêu chuẩn/hệ thống **Unicode Security Mechanisms (UTS #39)** cung cấp hướng phân tích identifier profile/confusables; việc áp dụng cần được đánh giá theo user population, phiên bản Unicode, script policy và UX.

### 9.3. Identifier collision: chặn lúc tạo, không sửa sau

Nếu hai usernames ánh xạ cùng canonical key, phải kiểm tra **uniqueness** một cách transactionally:

```text
input username
  -> apply documented identifier profile
  -> canonical key
  -> atomic unique constraint / reservation
  -> account association
```

Đừng tự merge hai account chỉ vì một phiên bản normalization mới xem chúng gần giống. Việc gộp/đổi identity cần quy trình migration, quyền sở hữu và xử lý xung đột.

### 9.4. Visually confusing không tự đồng nghĩa phishing

Một message chứa text đa ngôn ngữ hoặc fullwidth characters **không nhất thiết độc hại**. Kiểm tra chỉ nên nghiêm khi field tham gia **security-sensitive identity/route/host**. Với nội dung học tập, bình luận hoặc tên người, nên ưu tiên giữ nguyên, hiển thị rõ và tránh gán nhãn sai.

## 10. Bidirectional text và control characters: bảo toàn có kiểm soát

Unicode hỗ trợ văn bản **trái sang phải (LTR)** và **phải sang trái (RTL)**, cùng các ký tự định hướng/isolates. Đây là nền tảng cho nhiều ngôn ngữ, không phải dấu hiệu tấn công tự thân.

### 10.1. Rủi ro hiển thị và log

Một chuỗi có **bidirectional control characters** có thể làm thứ tự hiển thị khác thứ tự code points trong editor, terminal, audit log hoặc code review. Điều này có thể khiến:

- Tên file hiển thị gây nhầm lẫn về đuôi file.
- Nguồn code/log trông khác thực tế.
- Một link hoặc username khó đọc đúng.
- Analyst nhầm một field data với một phần cấu trúc log.

Trong khi đó, những ký tự điều khiển như newline/tab có thể hợp lệ trong **bình luận** nhưng không phù hợp với **username, header value hoặc single-line audit label**.

### 10.2. Không xóa toàn bộ mọi ký tự format

Unicode `Cf` (*format characters*) gồm nhiều ký tự có vai trò ngôn ngữ và hiển thị, như **ZWJ**, **ZWNJ**, bidirectional marks/isolates. Một regex xóa toàn bộ `Cf` có thể:

- Phá emoji sequence `👩‍💻`.
- Thay đổi cách trình bày văn bản ở một số ngôn ngữ.
- Làm mất thông tin về hướng văn bản.
- Tạo va chạm giữa những strings trước đó khác nhau.

Không nên xem `\p{Cf}` hoặc mọi code point invisible đều có cùng rủi ro. Hãy xét **field context**, UI và security use case.

### 10.3. Có thể cần policy nghiêm hơn cho field nhạy cảm

Ví dụ một **opaque account ID** dùng grammar `[A-Za-z0-9_-]` có thể chủ đích từ chối toàn bộ Unicode. Điều đó không mâu thuẫn với Preserve legitimate Unicode: **ID token không phải free text**.

Một username Unicode có thể dùng một **well-defined identifier profile**, giới hạn một số controls, bidi behavior và confusables; cần nêu chính sách, test và không áp nó sang display name.

### 10.4. Hiển thị RTL an toàn trong HTML

Trong một HTML page có cả LTR và RTL content, dùng direction-aware elements/properties khi phù hợp để giảm **visual ordering confusion**:

```html
<p>Người gửi: <bdi dir="auto">اسم المستخدم</bdi></p>
```

`bdi` và `dir="auto"` giúp isolate hướng hiển thị trong nhiều tình huống, **không phải HTML sanitizer**. Nếu user input được gắn vào text node, vẫn dùng DOM/text-node/HTML escaping; nếu vào `href` còn kiểm tra scheme/URL.

### 10.5. Log nên phân biệt data và cấu trúc

```python
import json

event = {
    "event": "profile_updated",
    "displayName": "محمد",
    "requestId": "req-demo-001",
}
print(json.dumps(event, ensure_ascii=False))
```

Structured JSON giúp không tự nối input vào một log line có delimiters tự do. Nhưng khi hiển thị log trong terminal/UI, cần xem control chars/Bidi indicators có nên được **escape/render visibly** để analyst đọc chính xác không. Không cần thay đổi bản gốc trong database; có thể áp một **log-display policy**.

### 10.6. Control characters và protocol headers

Đối với HTTP header, CSV, filenames, CLI arguments hoặc một field single-line, CR/LF/NUL có thể gây vấn đề cấu trúc hoặc interoperability. Định nghĩa rõ **field-specific validation** và dùng APIs không cho raw bytes làm syntax.

Việc chặn CR/LF trong **HTTP header value** là hợp lý; việc chặn mọi newline trong **bình luận văn bản nhiều dòng** lại không hợp lý nếu tính năng cần xuống dòng.

## 11. Emoji, ZWJ, variation selectors và text segmentation

Một emoji người nhìn như một biểu tượng có thể gồm:

- Base emoji code point.
- Skin-tone modifier.
- Variation selector `U+FE0F`.
- Zero-width joiner `U+200D` nối nhiều emoji.
- Regional indicator sequence cho cờ.

Do đó:

```js
const singleEmoji = "😀";
const joinedEmoji = "👩‍💻";

console.log(singleEmoji.length); // 2 UTF-16 code units
console.log([...joinedEmoji].length); // Nhiều code points
```

Nếu code dùng `slice(0, N)` trên UTF-16 string, nó có thể chia giữa surrogate pair hoặc giữa emoji sequence. Nếu code dùng `Array.from` theo code points, nó không phân tách một grapheme cluster hoàn chỉnh.

### 11.1. JavaScript `Intl.Segmenter`

```js
function countGraphemes(value) {
  const segmenter = new Intl.Segmenter("vi", {
    granularity: "grapheme",
  });
  return [...segmenter.segment(value)].length;
}

const text = "Xin chào 👩‍💻";
console.log(countGraphemes(text));
```

`Intl.Segmenter` phân đoạn grapheme theo thuật toán/Unicode data của runtime và locale; đó là công cụ phù hợp cho một số UI length limits. **Không giả định grapheme count đồng nghĩa bytes, display width, số ký tự SMS billing hay mức độ phức tạp render**.

### 11.2. Định nghĩa length policy minh bạch

Ví dụ input field tên hiển thị:

```text
Minimum: 1 grapheme cluster
Maximum: 60 grapheme clusters
Maximum UTF-8 bytes: 512
Allow: đa ngôn ngữ, dấu câu có chủ đích, emoji nếu product hỗ trợ
Reject: NUL và controls không phù hợp với field
```

Đây là **policy minh họa**, không phải chuẩn bắt buộc. Tùy sản phẩm, tên người có thể không cho emoji, hoặc độ dài tối đa khác. Đừng chỉ check `value.length <= 60` trong JS rồi gọi đó là 60 ký tự người dùng nhìn thấy.

### 11.3. Không cắt giữa UTF-8 sequence

Nếu lưu text dưới dạng UTF-8 bytes, không cắt theo byte index bất kỳ rồi decode lại với replacement chars. Khi truncate cho UI, nên dùng **grapheme-aware segmentation** và giới hạn tài nguyên riêng.

Trong database, field size có thể bị hạn chế bởi bytes/characters tùy engine; cần test dữ liệu nhiều bytes UTF-8 để tránh lỗi lúc insert hoặc silent truncation.

### 11.4. Khi nào cần giữ variation selectors?

Một ký tự với/không có variation selector có thể render text-style hoặc emoji-style khác nhau. Xóa các format code points để “sanitize” có thể làm mất ý định hiển thị. Nếu một sản phẩm không hỗ trợ emoji ở một **identifier**, hãy định nghĩa grammar; đừng biến display text thành một chuỗi “đã xóa invisibles” mà không thông báo.

## 12. Input validation nên đi cùng legitimate Unicode, không chống lại nó

### 12.1. Validator theo field, không theo “allowed Unicode toàn hệ thống”

Một validator cho **display name** có thể:

1. Xác nhận input là string.
2. Kiểm tra UTF-8/Unicode scalar policy của giao diện nhận dữ liệu.
3. Áp NFC nếu sản phẩm muốn canonical display storage.
4. Giới hạn bytes và grapheme clusters.
5. Từ chối controls không phù hợp như NUL hoặc line breaks nếu field chỉ một dòng.
6. Không cấm tiếng Việt, dấu câu, emoji/marks hợp lệ một cách tùy ý.
7. Lưu bản gốc hoặc normalized value **theo contract**; không tự trim/transliterate nếu không mong muốn.

### 12.2. Các chuỗi “đáng ngờ” phải được hiểu theo sink

Ví dụ:

```text
Alice & Bob
"Nguyễn"
<script>alert(1)</script>
; rm -rf /
' OR '1'='1
```

Trong một **bình luận dạng text** hoặc search field, các chuỗi trên có thể được người dùng viết để **thảo luận về code/security**. Bảo vệ đúng là không diễn giải chúng thành HTML source, shell command hoặc SQL structure. Không cần xóa từng chuỗi chỉ vì trông giống cú pháp trong một ngôn ngữ khác.

### 12.3. Khi nào allowlist ký tự là đúng?

Một số field **vốn có grammar chặt**:

- UUID/resource ID.
- ISO country code.
- Enum/action name.
- DNS hostname hoặc package identifier theo spec riêng.
- Payment/reference token.
- File extension allowlist hoặc route slug theo product contract.

Với các field đó, từ chối ký tự ngoài grammar là **validation có lý do nghiệp vụ**; không phải chính sách chung áp cho tên người, mô tả sản phẩm hoặc bình luận.

### 12.4. Khi nào cần normalization trước validation?

Nếu một **identifier** được định nghĩa theo normalized form, hãy tạo canonical representation rồi kiểm tra grammar trên **giá trị được dùng thực sự**. Ví dụ NFKC có thể biến fullwidth ký tự thành ASCII syntax:

```python
import unicodedata

assert unicodedata.normalize("NFKC", "＜") == "<"
```

Nếu security filter kiểm tra ký tự `<` **trước** NFKC nhưng downstream template engine nhận text **sau** NFKC, có thể xảy ra validation/interpretation mismatch. Giải pháp đúng là:

- Tránh dùng input làm template source.
- Ấn định transformation order.
- Validate semantic grammar tại representation cuối.
- Áp output encoding đúng sink.
- Không dựa vào blacklist `<` để chống XSS.

**Normalization order quan trọng, nhưng normalization không tự ngăn injection.**

### 12.5. Raw text storage và rich text storage

Nếu sản phẩm chỉ cho bình luận plaintext, lưu string và render bằng text-safe API. Nếu cho **HTML/Markdown rich text**, hãy có parser/sanitizer với allowlist tags/attributes/URLs, hạn chế resource loading và output encoding phù hợp; việc cho phép Unicode không có nghĩa cho phép raw HTML/scripts.


## 13. Python: validate Unicode mà không làm mất dấu

Một API hồ sơ có thể cho tên hiển thị đa ngôn ngữ, tiếng Việt và emoji, nhưng từ chối control characters vì tên phải nằm trên một dòng. Giả sử **contract của field quyết định lưu NFC**:

```python
import unicodedata

MAX_NAME_BYTES = 256

def validate_display_name(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Name must be a string")

    normalized = unicodedata.normalize("NFC", value)

    try:
        payload = normalized.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("Invalid Unicode scalar text") from exc

    if not normalized or len(payload) > MAX_NAME_BYTES:
        raise ValueError("Invalid name length")

    for char in normalized:
        if unicodedata.category(char) == "Cc":
            # Chỉ đúng vì display name là một dòng.
            raise ValueError("Controls are not allowed")

    return normalized

assert validate_display_name("Nguyễn Thị Ánh") == "Nguyễn Thị Ánh"
assert validate_display_name("👩‍💻") == "👩‍💻"
assert validate_display_name("e\u0301") == "\u00E9"
```

Đây **không** phải bộ validator cho mọi field:

- Chặn Unicode category `Cc` có lý do với single-line name, nhưng multiline comment có thể cần newline/tab.
- Không xóa combining marks, ZWJ và emoji.
- Giới hạn byte count, không tự áp số grapheme; nếu UX yêu cầu 60 graphemes, cần segmentation riêng.
- NFC có thể thay byte representation nhưng giữ canonical equivalence. Một trường cần raw source exact bytes phải có contract khác.
- Password, token và username có policy độc lập.

### 13.1. JSON escape và lone surrogate

```python
import json

body = b'{"name":"Nguy\\u1ec5n Th\\u1ecb \\u00c1nh"}'
data = json.loads(body.decode("utf-8", errors="strict"))

assert validate_display_name(data["name"]) == "Nguyễn Thị Ánh"
```

JSON body có thể chứa **ASCII bytes** nhưng string sau parse có Unicode code points từ `\u` escapes. Vì vậy strict UTF-8 body decoder chưa bảo đảm mọi decoded string là Unicode scalar text hợp lệ; validator cần phát hiện lone surrogate nếu parser có thể giữ dạng đó.

### 13.2. Tránh silent data corruption

```python
raw = b"Na\xffme"

# Không dùng cho credential/identifier cần tính toàn vẹn.
ignored = raw.decode("utf-8", errors="ignore")
replaced = raw.decode("utf-8", errors="replace")
```

`ignore` có thể mất ký tự, `replace` tạo U+FFFD. Những cách này có thể phù hợp để **hiển thị best-effort dữ liệu hỏng**, nhưng không phù hợp cho authentication, signed data hoặc identity equality. Với API JSON yêu cầu UTF-8 hợp lệ, trả lỗi input thay vì tự sửa bytes.

## 14. JavaScript/TypeScript: code points, graphemes và scalar validity

### 14.1. Kiểm tra surrogate pairs trước UTF-8 encoding

```ts
function isWellFormedUtf16(input: string): boolean {
  for (let i = 0; i < input.length; i++) {
    const unit = input.charCodeAt(i);

    if (unit >= 0xD800 && unit <= 0xDBFF) {
      if (i + 1 >= input.length) return false;
      const next = input.charCodeAt(i + 1);
      if (next < 0xDC00 || next > 0xDFFF) return false;
      i++;
    } else if (unit >= 0xDC00 && unit <= 0xDFFF) {
      return false;
    }
  }
  return true;
}

function normalizeName(input: unknown): string {
  if (typeof input !== "string" ||
      !isWellFormedUtf16(input)) {
    throw new Error("INVALID_UNICODE");
  }

  const normalized = input.normalize("NFC");
  const bytes = new TextEncoder().encode(normalized).length;
  if (bytes === 0 || bytes > 256) {
    throw new Error("INVALID_NAME_BYTES");
  }

  const segmenter = new Intl.Segmenter("vi", {
    granularity: "grapheme",
  });
  const graphemes = [...segmenter.segment(normalized)].length;
  if (graphemes < 1 || graphemes > 60) {
    throw new Error("INVALID_NAME_GRAPHEMES");
  }

  if (/[\u0000-\u001F\u007F-\u009F]/u.test(normalized)) {
    throw new Error("INVALID_NAME_CONTROL");
  }

  return normalized;
}
```

Ví dụ này giả định runtime hỗ trợ `Intl.Segmenter` và dùng Unicode data phù hợp. `TextEncoder` có thể thay lone surrogate bằng replacement character, nên hàm kiểm tra well-formed UTF-16 **trước**. Các JS runtimes mới có thể có `String.prototype.isWellFormed()`; chỉ dùng khi phiên bản thực hỗ trợ.

### 14.2. JSON.parse thành công chưa chắc scalar string hợp lệ

```js
const value = JSON.parse('{"name":"\\ud800"}').name;

if (!isWellFormedUtf16(value)) {
  throw new Error("INVALID_UNICODE");
}
```

JSON parser có thể nhận `\uD800` rồi trả về JS string chứa lone surrogate. Đối với field yêu cầu Unicode scalar text, cần thêm kiểm tra sau parse. Với một trường raw binary hoặc protocol-specific escape sequence, policy lại khác.

### 14.3. Output sang HTML và URL mà không xóa Unicode

```js
const name = normalizeName(requestName);

const label = document.createElement("span");
label.textContent = name;

const link = document.createElement("a");
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", name);

link.href = url.toString();
link.textContent = "Tìm kiếm";

container.append(label, link);
```

`textContent` giữ tên thành HTML text; `URLSearchParams` giữ nó thành query value. Không phải “normalizeName làm input an toàn trong mọi sink”: hai **output APIs đúng ngữ cảnh** mới xử lý các syntax boundaries.

## 15. Java: UTF-8 strict decoder, Normalizer và JDBC binding

### 15.1. Decode malformed input bằng error, không thay bytes âm thầm

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

final class TextInput {

    static String utf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    }

    static String nfc(String text) {
        return Normalizer.normalize(text, Normalizer.Form.NFC);
    }
}
```

Tùy API, `new String(bytes, StandardCharsets.UTF_8)` có thể thay malformed sequences bằng U+FFFD thay vì throw. Với exact-identity fields, phải chọn strict decoding và định nghĩa error handling.

### 15.2. Java String length khác số code points

```java
String emoji = "😀";
int units = emoji.length();                 // 2 UTF-16 units
int points = emoji.codePointCount(
    0, emoji.length()
);                                           // 1 code point
```

Code point count chưa phải extended grapheme count. Nếu UI giới hạn “số ký tự người dùng thấy”, dùng Unicode grapheme segmentation phù hợp thay vì `String.length()`.

### 15.3. Không ghép tên Unicode vào SQL string

```java
import java.sql.Connection;
import java.sql.PreparedStatement;

void updateDisplayName(
    Connection db, String profileId, String tenantId,
    String displayName
) throws Exception {
    String sql = """
        UPDATE profile
        SET display_name = ?
        WHERE profile_id = ? AND tenant_id = ?
        """;

    try (PreparedStatement ps = db.prepareStatement(sql)) {
        ps.setString(1, displayName);
        ps.setString(2, profileId);
        ps.setString(3, tenantId);
        ps.executeUpdate();
    }
}
```

Dùng bound parameters giúp giữ Unicode text là SQL data; ví dụ có profile ID và tenant constraint, nhưng production vẫn cần **authentication, authorization, transaction và kiểm tra số row bị cập nhật**. `Normalizer` không thay SQL binding.

## 16. Database: lưu Unicode và dùng collation đúng mục đích

### 16.1. End-to-end charset

Kiểm tra UTF-8 ở HTTP, JSON parser, application string, driver, database, export/import và response. Với PostgreSQL, xác minh database/client encoding và collation phù hợp. Với MySQL/MariaDB, `utf8mb4` hỗ trợ đủ UTF-8 4-byte như nhiều emoji; không tự giả định mọi legacy charset tên `utf8` có cùng capability.

### 16.2. Collation có thể làm thay đổi equality

Một database collation có thể case-insensitive, accent-insensitive hoặc locale-sensitive. Vì vậy:

- `"cafe"` và `"café"` có thể bằng nhau trong **một số** collation/indexes nhưng khác nhau ở binary comparison.
- Ứng dụng chuẩn hóa username theo NFC rồi unique index so bằng collation khác có thể có lỗi collision/difference.
- Search function có thể muốn accent-insensitive; **authorization** phải dùng stable opaque IDs và tenant scope, không lấy tên hiển thị/search result làm bằng chứng quyền.
- Migration collation/Unicode version có thể đổi tập giá trị được xem là trùng; cần kiểm thử trước khi nâng cấp.

### 16.3. JSON không cần xóa Unicode để “ASCII-safe”

```python
import json

value = {
    "name": "Nguyễn Thị Ánh",
    "greeting": "Xin chào 👩‍💻",
}

wire = json.dumps(value, ensure_ascii=False).encode("utf-8")
assert json.loads(wire.decode("utf-8")) == value
```

`ensure_ascii=True` cũng có thể preserve semantic value qua JSON `\u` escapes, dù bytes khác. **Đo round-trip data fidelity** thay vì chỉ kiểm xem output có literal Unicode hay không.

### 16.4. Mojibake là lỗi charset mismatch

Dữ liệu hiển thị thành `Nguyá»…n` là dấu hiệu có thể đã giải mã UTF-8 bằng charset khác. Giải pháp là thống nhất encoding/decoding, không xóa dấu để “tránh lỗi”. Với JSON web API, dùng UTF-8 và serializer đúng contract.

## 17. Output encoding theo ngữ cảnh: giữ Unicode, chặn injection

### 17.1. HTML text và attribute

```python
from html import escape

text = "O'Connor & Nguyễn"
html_value = escape(text, quote=True)
# O&#x27;Connor &amp; Nguyễn
```

`html.escape` phù hợp HTML text/attribute scenarios tương ứng, nhưng **không** thay JavaScript/CSS escaping hay URL destination validation. Trong browser DOM, `textContent` là lựa chọn tự nhiên cho plaintext.

### 17.2. URL query value

```python
from urllib.parse import urlencode

query = urlencode({"q": "cà phê & trà"})
# q=c%C3%A0+ph%C3%AA+%26+tr%C3%A0
```

Unicode text vẫn được bảo toàn theo UTF-8 URL encoding; dấu `&` không tự trở thành query separator. URL encoder không chống SSRF/open redirect nếu input là **full destination URL** do user chọn.

### 17.3. JSON, log và CSV

- **JSON:** dùng serializer; tránh xây string JSON bằng concatenate, không bỏ Unicode code points để trốn escaping.
- **Structured log:** ghi fields rõ ràng; cân nhắc render control/Bidi characters theo policy trong log UI, đồng thời redaction PII/secrets.
- **CSV/spreadsheet:** dùng CSV quoting/UTF-8 encoding và formula-injection policy; đừng coi Unicode normalization là chống spreadsheet formula execution.
- **Markdown/HTML rich text:** chỉ compile/parse theo policy của sản phẩm; nếu cho HTML phải sanitize tags/attributes/URLs đúng ngữ cảnh.
- **SQL/LDAP/XPath/OS command:** binding/executable argv theo sink; không dùng ASCII filtering làm substitute.

### 17.4. Một data value có thể đi qua nhiều sinks

```mermaid
flowchart TD
    A["Unicode name"] --> B["NFC theo field policy"]
    B --> C["DB bound parameter"]
    B --> D["JSON serializer"]
    B --> E["URLSearchParams"]
    B --> F["DOM textContent"]
    C --> G["Storage + exact/authz lookup"]
    D --> H["HTTP UTF-8"]
    E --> I["Query value"]
    F --> J["HTML text"]
```

**Không lấy URL-encoded string để làm HTML escaping** và không lấy HTML-escaped string để làm SQL value transformation. Tính đúng đắn và bảo mật cùng dựa vào việc biết **ngôn ngữ/cú pháp tại sink**.


## 18. Pipeline input → processing → output: những điểm có thể làm mất Unicode

Một API có thể nhận dữ liệu đúng ở frontend nhưng làm hỏng tại một tầng khác: reverse proxy, body decoder, schema coercion, ORM, database collation, event queue, CSV export, logging hoặc frontend renderer.

### 18.1. Một luồng an toàn về mặt dữ liệu và bảo mật

```mermaid
flowchart TD
    A["HTTP bytes"] --> B["Body-byte limit + Content-Type"]
    B --> C["UTF-8 strict decoding"]
    C --> D["JSON parser / typed DTO"]
    D --> E["Field policy + scalar validity"]
    E --> F["NFC nếu hợp đồng yêu cầu"]
    F --> G["Canonical key riêng nếu cần"]
    F --> H["Bound DB write + authorization"]
    G --> I["Unique/index check theo đúng collation"]
    H --> J["Read Unicode data"]
    J --> K["JSON / DOM / URL output encoding"]
    K --> L["UI hoặc client API"]
```

Tại mỗi bước cần trả lời:

1. Data đang được giữ dưới dạng **bytes**, Unicode text, canonicalized key hay encoded output?
2. Có thay đổi biểu diễn theo cách **mất thông tin** không?
3. Parser/validation/authorization và thực thi có dùng **cùng giá trị đã định nghĩa** không?
4. Nếu data đi vào một ngôn ngữ khác, có tách nó khỏi **cú pháp thực thi** không?
5. Khi xảy ra lỗi, hệ thống **reject** hay âm thầm thay text thành chuỗi khác?

### 18.2. Không normalize raw JSON trước parser nếu không có lý do protocol

```text
JSON bytes
  -> decode UTF-8
  -> JSON parse
  -> validate field values
  -> optional field-specific Unicode normalization
```

Đây là một thứ tự dễ kiểm toán. Không tự chạy NFKC toàn bộ HTTP body trước parse; nó có thể thay đổi **JSON syntax characters, quoted literals hoặc chữ ký raw-body**. Từng field cần đúng policy riêng; một binary/string signature không nên bị viết lại cùng tên người.

### 18.3. Chữ ký HMAC và byte preservation

Một webhook có thể được ký trên **raw request bytes**. Bất kỳ normalization, decoding/re-encoding hoặc JSON serialization lại **trước verify** đều có thể đổi bytes được ký.

Luồng phải theo **provider signing contract**:

```text
bounded raw request bytes
  → verify signature on protocol-defined bytes
  → parse body
  → validate Unicode/text fields
  → schema + authz + idempotency
  → side effect
```

Nếu provider ký canonical JSON thay raw bytes, phải tuân thuật toán canonicalization tương ứng. **Không áp NFC/NFKC tùy tiện lên dữ liệu đã được ký** rồi kỳ vọng chữ ký vẫn hợp lệ.

### 18.4. Event queue và “second-order” data corruption

Một API có thể lưu bình luận Unicode đúng nhưng worker gửi email lại chuyển sang ASCII bằng `errors="ignore"`; hoặc một queue consumer deserialize khác charset, làm dữ liệu bị biến dạng.

Kiểm tra:

- Producer và consumer thống nhất schema/encoding.
- Dữ liệu qua queue/cache không tự được coi trusted.
- Bản gốc/canonical key phân biệt theo contract.
- Worker có resource limits, retries/dead-letter phù hợp.
- Không ghi đè dữ liệu gốc chỉ vì một downstream system không hỗ trợ emoji.
- Các service dùng shared identity canonicalization policy nếu liên quan quyền và uniqueness.

### 18.5. Tạo bản trình bày cho hệ thống legacy

Nếu một hệ thống legacy chỉ nhận ASCII hoặc một charset hạn chế, hãy cân nhắc:

- **Giữ bản Unicode gốc** ở hệ thống nguồn.
- Tạo **derived export representation** riêng, có cảnh báo/tracking về khả năng mất dữ liệu.
- Thử transliteration đúng nhu cầu, không coi là security sanitization.
- Nếu mất dữ liệu không được phép, **từ chối export rõ ràng** thay vì âm thầm xóa ký tự.
- Không lấy derived ASCII value thay làm canonical identity.

## 19. Các anti-pattern phổ biến và cách sửa

### 19.1. ASCII allowlist để “chống SQL injection”

```js
// KHÔNG NÊN:
const safe = userName.replace(/[^A-Za-z0-9 ]/g, "");
const sql = "SELECT * FROM users WHERE name = '" + safe + "'";
```

Vừa mất dấu tên, vừa không thay prepared statement. **Sửa:** dùng field-specific validation và bound SQL parameter, giữ tên hợp lệ.

### 19.2. Xóa combining marks để chống XSS

```python
# KHÔNG NÊN là cơ chế chống XSS tổng quát.
value = unicodedata.normalize("NFD", value)
value = "".join(
    c for c in value
    if unicodedata.category(c) != "Mn"
)
```

Đây là accent stripping/transformation mất dữ liệu, không phải HTML escaping. **Sửa:** giữ text được phép; khi render HTML, dùng HTML text/attribute encoding hoặc DOM text APIs.

### 19.3. Áp NFKC cho mọi input trước validation

Compatibility normalization có thể biến một số Unicode ký tự thành các ký tự cú pháp ASCII, ví dụ fullwidth `＜` thành `<`. Một check blacklist chạy **trước** biến đổi có thể không còn đúng.

**Sửa:** đừng dựa blacklist ký tự để bảo vệ interpreter. Nếu identifier profile chọn NFKC, normalize theo contract rồi validate đúng representation; mọi sink vẫn dùng parameterization/encoding.

### 19.4. Dùng `trim()` cho mọi trường

`trim` có thể là business choice hợp lý cho một số form fields, nhưng không phải Unicode preservation mặc định. Nó có thể thay dữ liệu hợp lệ ở start/end, ảnh hưởng secrets, signatures và exact-match IDs.

**Sửa:** field nào cần trim phải được công bố; với search query có thể muốn bỏ whitespace ngoài, nhưng với mật khẩu/code/token thường cần exact semantics theo protocol.

### 19.5. Dùng `String.length` để khống chế emoji

JavaScript UTF-16 length, code point count và grapheme cluster count khác nhau. Một UI policy “tối đa 20 ký tự” có thể từ chối emoji/combining marks vô lý nếu đo code units.

**Sửa:** xác định length units, dùng grapheme segmentation khi UI cần, giới hạn bytes và resource quotas riêng.

### 19.6. Normalize sau khi đã kiểm tra username uniqueness

```text
check duplicate on raw username
  -> normalize/casefold later
  -> store canonical key
```

Nếu hai strings chuyển về cùng canonical key, thứ tự này có thể tạo collision. **Sửa:** canonicalize theo profile **trước khi kiểm tra uniqueness**, dùng atomic DB unique constraint và authorization trên stable account IDs.

### 19.7. Validate normalized value nhưng execute raw value

```text
security validator: NFC/NFKC(value)
downstream sink:   original raw value interpreted again
```

Hai lớp xử lý khác representation. **Sửa:** sau khi chọn canonical contract, chuyền chính object/field đã validate tới nơi sử dụng hoặc tái xác minh ở sink, không quay lại raw bytes một cách vô ý.

### 19.8. Bỏ mọi zero-width characters

Xóa toàn bộ `\p{Cf}` có thể phá emoji ZWJ, một số hệ chữ và tính đúng đắn văn bản. **Sửa:** nếu cần giới hạn Bidi controls để tránh giả mạo filename/identifier, dùng profile theo field và hiển thị rõ trong audit/editor; không biến điều đó thành “lọc Unicode toàn cục”.

### 19.9. Lưu output-encoded text làm dữ liệu gốc

```text
Input text:  Nguyễn & Co.
Stored:      Nguyá»…n &amp; Co.
```

Chuỗi đã bị sai charset và HTML entity encoding tại storage. **Sửa:** lưu Unicode text hoặc canonical value đã định nghĩa, dùng output encoding **khi tới sink**.

### 19.10. Dùng accent-insensitive match làm chứng minh quyền

Một search result phù hợp `cafe`/`café` không chứng minh đó là cùng người hoặc account. **Sửa:** mọi hành động nhạy cảm dùng stable resource IDs và object/tenant authorization.

## 20. Case study: hồ sơ khách hàng tiếng Việt và emoji

Một ứng dụng cho khách hàng nhập:

```text
Display name:  Nguyễn Thị Ánh 👩‍💻
Organization:  Cà phê & Trà
Comment:       Tôi đang học <script> trong khóa bảo mật.
```

Dòng bình luận có chuỗi `<script>` được viết như **văn bản học tập**, không có ý định thực thi HTML. Ứng dụng cần giữ nguyên các dấu tiếng Việt, emoji và nội dung bình luận, đồng thời không làm cho chuỗi trở thành HTML source.

### 20.1. Thiết kế sai

```js
// KHÔNG NÊN:
const name = req.body.name.replace(/[^\x20-\x7E]/g, "");
db.query("INSERT INTO profile(name) VALUES ('" + name + "')");
profileElement.innerHTML = req.body.comment;
```

Ba vấn đề độc lập:

1. Regex ASCII làm mất tiếng Việt và emoji.
2. SQL concatenation mở đường SQL injection dù có regex làm biến dạng input.
3. `innerHTML` làm bình luận bị diễn giải như HTML source, có nguy cơ XSS.

### 20.2. Thiết kế đề xuất

```mermaid
flowchart TD
    A["JSON UTF-8 request"] --> B["Strict decode/parse"]
    B --> C["Display-name policy + NFC"]
    B --> D["Plaintext comment policy"]
    C --> E["Authorize profile ID"]
    D --> E
    E --> F["Prepared SQL statement"]
    F --> G["Store Unicode text"]
    G --> H["JSON serializer"]
    H --> I["DOM textContent"]
```

**Ví dụ browser:**

```js
const profile = await fetch("/api/profile/me")
  .then((res) => {
    if (!res.ok) throw new Error("PROFILE_FETCH_FAILED");
    return res.json();
  });

nameNode.textContent = profile.displayName;
organizationNode.textContent = profile.organization;
commentNode.textContent = profile.comment;
```

**Ví dụ database:** backend sử dụng prepared statements với `displayName`, `organization` và `comment` là bound parameters; không tự chuyển văn bản thành SQL source.

### 20.3. Search không được ghi đè tên gốc

Giả sử người dùng tìm `Nguyen Thi Anh` và muốn tìm `Nguyễn Thị Ánh`. Hệ thống có thể thêm **search key** accent-insensitive bên cạnh display name (nếu sản phẩm yêu cầu). Nhưng:

- Không tự sửa display name thành không dấu.
- Không dùng search key làm ID đăng nhập hoặc quyền.
- Không đổi canonicalization policy khi update runtime mà không test collisions.
- Không dùng raw search string tạo dynamic SQL fragments.

### 20.4. Chữ ký và normalization

Nếu app nhận thông tin khách hàng qua webhook có HMAC, phải xác minh signature trên bytes theo protocol **trước** khi normalize field. Nếu app phát hành signed profile export, chữ ký phải được tính/kiểm tra trên representation được định nghĩa.

### 20.5. Cách xác minh tính đúng đắn

Kiểm tra trước/sau các bước:

| Điểm đo | Điều phải được giữ |
|---|---|
| API body decode | UTF-8 hợp lệ, không replacement/truncation |
| Display-name normalization | Canonical-equivalent text theo NFC policy |
| Database storage | Dấu, emoji, combining marks được giữ theo contract |
| Search index | Derived key đúng; không sửa bản gốc |
| HTTP JSON response | Round-trip same semantic text |
| Browser display | Văn bản được render, HTML code không execute |
| Logs/audit | Không leak PII, không bị control chars giả mạo |
| Authorization | Stable account/resource IDs, không dựa name search |

**Kết luận case study:** Preserve Unicode đúng cách và phòng injection có thể thực hiện **cùng lúc**. Không cần chọn giữa giữ tên khách hàng và bảo vệ SQL/HTML — cần dùng đúng API ở các ranh giới.


## 21. Ma trận kiểm thử Preserve legitimate Unicode

Một bài test tốt không chỉ xác nhận “server trả 200”. Cần kiểm tra **nội dung sau decode, canonicalization policy, dữ liệu trong database, JSON response và UI output**. Với các request bị từ chối, xác nhận **không có side effect**.

| Nhóm | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Tiếng Việt dựng sẵn | `Nguyễn Thị Ánh` | Giữ dấu, round-trip qua DB/API |
| Tiếng Việt decomposed | `e + U+0301` hoặc chuỗi tiếng Việt có combining marks | Theo field NFC policy; vẫn cùng nội dung canonical |
| Tên có apostrophe | `O'Connor` | Không cắt dấu; prepared SQL |
| Tên có ampersand | `Cà phê & Trà` | Không sinh query parameter/HTML entity ngoài ý định |
| Bình luận có HTML syntax | `<script>alert(1)</script>` | Hiển thị như text, không execute |
| Emoji đơn | `😀` | Lưu UTF-8 4-byte, không bị `?`/U+FFFD thay thế |
| Emoji ghép ZWJ | `👩‍💻` | Giữ sequence, không xóa format char |
| Emoji skin tone | Emoji + modifier | Không tách/mất modifier |
| Cờ quốc gia | Regional indicator sequence | UI segmentation đúng |
| RTL text | `مرحبًا` | Round-trip và hiển thị đúng hướng |
| CJK text | `東京` | Round-trip, không ASCII transliteration |
| Precomposed/decomposed | `é` vs `e\u0301` | NFC equality nếu field contract chọn NFC |
| NFKC compatibility | `①` vs `1` | Không tự merge display data; derived key theo policy |
| Fullwidth syntax | `＜` | Nếu NFKC được dùng, validate **sau** transform và encode theo sink |
| Casefold | `Straße` | Derived key behavior theo profile, không đổi display |
| Locale-specific casing | `I` trong Turkish locale | Case policy không phụ thuộc host locale tùy tiện |
| Confusable username | Latin `a` vs Cyrillic `а` | Identifier policy/UX rõ; không coi NFC tự giải quyết |
| Same display name | Hai người cùng tên | Không merge account; quyền theo stable ID |
| Invalid UTF-8 bytes | `0xFF` độc lập | Strict decoder reject, không ignore/replace |
| Truncated UTF-8 | Byte sequence thiếu continuation | Reject, không tự đoán encoding |
| Overlong UTF-8 encoding | Invalid representation | Strict UTF-8 decoder từ chối |
| JSON escaped surrogate | `\uD800` không ghép cặp | Từ chối nếu field yêu cầu Unicode scalar text |
| Valid surrogate pair | Escape pair của emoji | Sau parse là scalar text hợp lệ và round-trip |
| ASCII JSON escapes | `\\u1ec5` source | Decode ra code point đúng |
| NUL in display name | `U+0000` | Reject nếu single-line field policy |
| Tab/newline in comment | `\n`/`\t` | Giữ nếu comment schema cho phép; render an toàn |
| Bidi controls | Text có directional controls | Theo field policy, log UI cần hiển thị không mơ hồ |
| ZWJ in display | Emoji/Indic sequence | Không xóa bừa `Cf` |
| Grapheme max | 60/61 graphemes | Chấp nhận/từ chối đúng ngưỡng UI |
| UTF-8 byte max | Đủ/vượt 256 bytes | Kiểm tra bytes, không chỉ số code points |
| Very long combining sequence | Nhiều combining marks | Parser/render resource limits, không DoS |
| Extremely long input | Text vượt body/field quota | Từ chối sớm, không cấp phát không giới hạn |
| SQL injection-like text | `' OR '1'='1` | Vẫn là data, bound SQL, không đổi query structure |
| URL delimiters | `?`, `&`, `=`, `#` trong tên | Query serializer giữ chúng trong value |
| HTML attribute | Tên chứa quote/markup | HTML attribute encoding hoặc DOM property |
| JSON API | UTF-8 literal và `\u` escapes | Round-trip cùng semantic values |
| DB collation | Accent/case variants | Uniqueness/search policy rõ; không dùng cho authz ngầm |
| Webhook HMAC | JSON Unicode có escape/whitespace khác | Signature đúng byte representation contract |
| CSV export | Tên Unicode + formula-like prefix | Encoding/CSV formula policy riêng |
| Log controls | Newline/Bidi text | Structured logs, không làm giả event/field |
| Queue worker | Gửi tên qua event | Producer/consumer thống nhất encoding |
| Frontend render | Unicode text từ API | `textContent`/autoescape, không `innerHTML` |
| Browser typing | IME composition tiếng Việt | Không normalize/truncate làm hỏng text giữa composition |
| Client/server library upgrade | Unicode tables thay đổi | Regression tests, migration/version policy |
| Cross-tenant ID | Tên hợp lệ nhưng record ngoài quyền | Object authorization từ chối |
| Invalid input rejection | Bytes/schema invalid | Không ghi DB/queue, không gửi notification |

### 21.1. Golden test vectors

Chuẩn bị bộ test vectors gồm:

```json
[
  {"id":"vi-precomposed","value":"Nguyễn Thị Ánh"},
  {"id":"latin-combining","value":"e\u0301"},
  {"id":"emoji","value":"👩‍💻"},
  {"id":"rtl","value":"مرحبًا"},
  {"id":"cjk","value":"東京"},
  {"id":"punctuation","value":"O'Connor & Co."},
  {"id":"html-like-text","value":"<script>alert(1)</script>"}
]
```

Các values là **minh họa**. Trong suite thực:

- Định nghĩa expected **bytes** hoặc **NFC-equivalent output** theo từng field.
- Kiểm tra cùng fixture qua API→database→worker→JSON→frontend nếu có.
- Không tự biến text thành HTML trong snapshot tests.
- Dùng fixture bổ sung cho malformed UTF-8 bytes/JSON escape lone surrogate vì chúng không nên nằm như Unicode literal hợp lệ trong cùng file JSON golden vectors.
- Với usernames, thêm profile/collision/uniqueness tests riêng.

## 22. Ví dụ kiểm thử tự động Python và JavaScript

### 22.1. Python: canonical equivalence và display-name preservation

Các hàm sau giả định `validate_display_name` đã định nghĩa ở mục 13.

```python
import unicodedata
import pytest

def test_vi_and_emoji_preserved():
    assert validate_display_name("Nguyễn Thị Ánh") == "Nguyễn Thị Ánh"
    assert validate_display_name("Xin chào 👩‍💻") == "Xin chào 👩‍💻"

def test_nfc_contract():
    source = "e\u0301"
    result = validate_display_name(source)
    assert result == "\u00E9"
    assert unicodedata.is_normalized("NFC", result)

def test_invalid_single_line_control():
    with pytest.raises(ValueError):
        validate_display_name("Alice\nAdmin")

def test_lone_surrogate_rejected():
    with pytest.raises(ValueError):
        validate_display_name("\ud800")

def test_distinct_display_names_are_not_merged():
    assert validate_display_name("①") != validate_display_name("1")
```

Test cuối khẳng định **NFC không tự gộp compatibility characters**. Nếu sản phẩm định nghĩa NFKC cho **username**, phải test profile đó riêng; không lấy display-name behavior làm username specification.

### 22.2. Python: strict decoder và JSON round-trip

```python
import json
import pytest

def test_invalid_utf8_rejected():
    with pytest.raises(UnicodeDecodeError):
        b"\xff".decode("utf-8", errors="strict")

def test_json_unicode_round_trip():
    data = {
        "name": "Nguyễn Thị Ánh",
        "comment": "Xin chào 👩‍💻",
    }

    wire = json.dumps(data, ensure_ascii=False).encode("utf-8")
    parsed = json.loads(wire.decode("utf-8", errors="strict"))
    assert parsed == data

def test_json_escape_surrogate_not_accepted_as_name():
    text = json.loads('{"name":"\\ud800"}')["name"]
    with pytest.raises(ValueError):
        validate_display_name(text)
```

**Lưu ý:** `pytest` là test runner cần được cài trong môi trường; đây là code minh họa để đưa vào test suite sau, **không phải một test đã được chạy trong bước viết bài**.

### 22.3. JavaScript: code points, graphemes, valid scalar text

```js
import assert from "node:assert/strict";

assert.equal("😀".length, 2);
assert.equal([..."😀"].length, 1);

const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme",
});
assert.equal([...segmenter.segment("👩‍💻")].length, 1);

assert.equal(isWellFormedUtf16("Nguyễn"), true);
assert.equal(isWellFormedUtf16("\uD800"), false);
assert.equal(isWellFormedUtf16("😀"), true);

assert.equal(
  normalizeName("e\u0301"),
  "\u00E9"
);
assert.equal(
  normalizeName("Nguyễn Thị Ánh 👩‍💻"),
  "Nguyễn Thị Ánh 👩‍💻"
);
```

Các hàm `isWellFormedUtf16` và `normalizeName` là các hàm minh họa ở mục 14. Cần chạy test trên Node/browser version thực tế để xác minh Unicode data và `Intl.Segmenter`.

### 22.4. JavaScript: Unicode query value không tạo URL structure mới

```js
import assert from "node:assert/strict";

const input = "cà phê & trà? #1";
const url = new URL("https://shop.example/search");

url.searchParams.set("q", input);

assert.equal(url.searchParams.get("q"), input);
assert.equal(url.searchParams.has("trà? #1"), false);
assert.equal(url.searchParams.size, 1);
```

Đây là **URL query serialization test**, không phải XSS/SSRF/SQL test. Một backend vẫn cần parse/validate query, dùng parameterized database access và kiểm tra quyền.

### 22.5. Integration test kiểm tra không làm mất data

Test backend thực:

```text
POST /profile
  name = "Nguyễn Thị Ánh 👩‍💻"

GET /profile
  expected = "Nguyễn Thị Ánh 👩‍💻"

Database row
  expected = same value or documented NFC canonical equivalent

Frontend text rendering
  expected = human-visible name with no HTML execution
```

Đối với comment chứa `<script>` trong một khóa học bảo mật, test phải chắc chắn nó được **hiển thị như text**, không bị xóa mất hoặc bị thực thi. Với HTML-rich-comment feature, hợp đồng sanitizer có thể khác: test canonical rendered/sanitized representation theo yêu cầu.

### 22.6. Test Unicode identity collisions

Nếu username dùng canonical key:

```text
Create username A
  -> compute canonical key K
Create username B whose key is also K
  -> atomic uniqueness check must reject duplicate
```

Nên test **concurrency** (hai requests đồng thời) để không có TOCTOU bug giữa “kiểm tra username còn trống” và “insert account”. Audit/migration không tự merge accounts khi Unicode library version thay đổi.

### 22.7. Test invalid Unicode và side effects

Khi nhận malformed bytes hoặc field chứa lone surrogate ngoài contract, test phải xác minh **không có DB writes, queue publishes hoặc notifications**. Server trả 400/422 là cần thiết nhưng chưa đủ nếu controller đã thực hiện side effect trước bước validate.

### 22.8. Browser IME và normalization timing

Người dùng gõ tiếng Việt có thể dùng Input Method Editor/composition events. Nếu frontend normalize/truncate tại mỗi keystroke, ứng dụng có thể phá quá trình composition hoặc làm con trỏ nhảy.

Thực hành:

- Tôn trọng composition lifecycle.
- Validate/truncate tại thời điểm phù hợp (sau composition hoặc khi submit theo UX).
- Backend luôn enforce schema/byte limits độc lập với frontend.
- Không coi client-side validation là một security boundary đáng tin.


## 23. Bài tập tự đánh giá có đáp án

### Bài A — Xóa dấu để chống SQL injection?

Một developer muốn áp regex `[^A-Za-z0-9 ]` để “sanitize” tên `Nguyễn Thị Ánh`.

**Đáp án:** Không. Cách này làm sai tên và không thay SQL prepared statements. Dùng field-specific validation, UTF-8 handling, query parameterization và authorization.

### Bài B — NFC và raw bytes

`"é"` (U+00E9) và `"e\u0301"` có thể hiển thị giống nhau nhưng không byte-identical.

**Đáp án:** Chúng canonical-equivalent; NFC có thể đưa về cùng text representation. Nhưng một HMAC/raw signature hoặc exact-byte legal document có thể đòi giữ đúng raw bytes. Phải chọn contract riêng.

### Bài C — Tại sao NFKC cần thận trọng?

```python
import unicodedata
assert unicodedata.normalize("NFKC", "①") == "1"
```

**Đáp án:** Compatibility normalization có thể làm mất những khác biệt mà nội dung gốc cần giữ và gây collision. Không áp NFKC cho mọi display text/secret. Nếu identifier profile chọn NFKC, document normalization, validate sau đó và test uniqueness.

### Bài D — Unicode grapheme không phải UTF-16 length

```js
"😀".length // 2
```

**Đáp án:** `length` đếm UTF-16 code units, không phải graphemes. Sử dụng Unicode grapheme segmentation cho UI policy và giới hạn UTF-8 bytes độc lập.

### Bài E — Xóa mọi invisible/format characters

**Đáp án:** Xóa toàn bộ `Cf` có thể phá emoji ZWJ và một số ngôn ngữ. Áp policy riêng cho username/path ID hoặc UI/log Bidi controls, không dùng blanket filter trên free text.

### Bài F — JSON decode thành lone surrogate

Một parser chấp nhận escaped `\uD800`.

**Đáp án:** Nếu field yêu cầu Unicode scalar text, kiểm tra string sau parse. `TextEncoder`/UTF-8 serializer có thể thay hoặc reject lone surrogate theo runtime; không biến đổi âm thầm một identifier/secret.

### Bài G — Invalid UTF-8 bị thay bằng U+FFFD

**Đáp án:** Với field exact-match/signature, thay bytes thành U+FFFD có thể thay identity. Dùng strict decoder, trả lỗi input; best-effort display của tài liệu hỏng cần workflow riêng.

### Bài H — Confusable username

Hai username chứa Latin `a` và Cyrillic `а` trông gần giống.

**Đáp án:** NFC không tự giải quyết giả mạo. Identifier profile/UTS #39-inspired policy và UX xác minh có thể cần thiết; không áp cấm toàn bộ Cyrillic lên tên hiển thị.

### Bài I — Bình luận có HTML source

Người học viết `<script>alert(1)</script>` trong một bình luận plaintext.

**Đáp án:** Lưu như data với SQL binding và render bằng `textContent`/HTML escaping. Không cần xóa nội dung để tránh XSS, cũng không được đưa vào `innerHTML` chưa sanitize.

### Bài J — Dấu `&` trong tên công ty

`Cà phê & Trà` được dùng làm search query.

**Đáp án:** Dùng `URLSearchParams.set("q", text)`/`urlencode`; không nối raw value tạo parameter mới. Backend vẫn phải validate, parameterize và áp quyền.

### Bài K — Accent-insensitive search

Search `Nguyen` trả về nhiều người tên `Nguyễn`.

**Đáp án:** Đây là search matching, không phải xác minh danh tính. Các thao tác nhạy cảm dựa stable resource/account ID và tenant/role permission.

### Bài L — Webhook HMAC và Unicode normalization

Provider ký raw JSON rồi server chạy NFC/NFKC toàn body trước verify.

**Đáp án:** Bytes đã được ký có thể đổi. Verify đúng provider byte/canonical contract trước, rồi mới parse/validate field text.

### Bài M — Password bị `trim()`

Một team muốn `password.trim().normalize("NFKC")` trước hash.

**Đáp án:** Không tự áp nếu password protocol hiện tại không quy định. Nó có thể đổi credential, tạo collision và làm login cũ sai. Thiết kế/migrate credentials theo quy tắc bảo mật riêng.

### Bài N — Collation nâng phiên bản

Unique index username trước đây phân biệt hai keys, nay collation mới coi bằng nhau.

**Đáp án:** Test collisions trước deploy, có migration và ownership review; không tự gộp hai accounts chỉ vì search/collation thay đổi.

### Bài O — Combining marks rất dài

Một bình luận chứa hàng trăm nghìn combining marks đều là Unicode code points hợp lệ.

**Đáp án:** Hợp lệ về encoding không có nghĩa resource-safe. Cần byte/field/grapheme/node/render limits phù hợp, không cần cấm mọi combining mark để chống DoS.

## 24. Checklist code review: Preserve legitimate Unicode

### Hợp đồng và dữ liệu

- [ ] Phân biệt free text, display name, username, token, password, path ID, search key và signed payload.
- [ ] Không áp “ASCII sanitizer” cho mọi field chứa tên, tiếng Việt, bình luận hoặc ngôn ngữ quốc tế.
- [ ] Định nghĩa đơn vị length: bytes, code points, UTF-16 units hay grapheme clusters.
- [ ] UTF-8 decoder/parser có chính sách rõ với malformed bytes, không âm thầm `ignore`/`replace` ở identity fields.
- [ ] JSON escapes và lone surrogates được kiểm tra khi yêu cầu Unicode scalar text.
- [ ] NFC/NFD/NFKC/NFKD và casefold được dùng **theo field**, không như global security filter.
- [ ] Nếu lưu NFC, hợp đồng cho phép chuyển canonical-equivalent bytes và test round-trip.
- [ ] Derived search keys không ghi đè original display text trái contract.
- [ ] Control/Bidi/zero-width policy phân biệt data hiển thị và identifiers nhạy cảm.
- [ ] Emoji/ZWJ, combining marks, RTL, CJK và tiếng Việt được hỗ trợ ở những field cần thiết.
- [ ] Có byte-size/field/resource quotas cho Unicode text dài hoặc combining sequences bất thường.

### Canonicalization, storage và định danh

- [ ] Validation dựa representation **sẽ được dùng**, tránh check trước transform rồi execute dạng khác.
- [ ] Create/compare/lookup/unique check dùng cùng identifier canonicalization profile.
- [ ] Database collation/charset/ORM và API encoding hỗ trợ full Unicode; emoji 4-byte round-trip hoạt động.
- [ ] Username uniqueness được enforce atomic trong DB, không chỉ check–then–insert dễ race.
- [ ] Stable account/resource IDs và object-level authorization không dựa display name/search match.
- [ ] Confusables/mixed scripts/IDNA được đánh giá khi field liên quan security identity.
- [ ] Password/tokens/signed bytes không bị trim/casefold/NFKC tùy tiện.
- [ ] Nâng Unicode tables, collation hoặc library có regression/migration plan.
- [ ] Webhook/signature verification dùng đúng raw/canonical representation trước field-specific normalization.

### Output encoding và injection prevention

- [ ] SQL/NoSQL dùng parameter binding và allowlisted query structure, không nối Unicode data vào source.
- [ ] HTML text dùng DOM `textContent` hoặc autoescape; attributes/URLs/JS/CSS có encoding đúng context.
- [ ] `URLSearchParams`/`urlencode` dùng cho query value; full URL có destination/SSRF policy riêng.
- [ ] Template source do ứng dụng kiểm soát; Unicode values được bind như data.
- [ ] OS command dùng executable cố định/argv tách biệt, không dùng Unicode filtering thay shell safety.
- [ ] JSON output dùng serializer, không xóa code points để làm ASCII.
- [ ] CSV export có Unicode encoding/CSV quoting và formula-injection policy.
- [ ] Structured logs có escaping/visualization cho controls/Bidi, redaction PII/secrets.
- [ ] Rich text có sanitizer/format policy riêng, không xem Unicode-preserving = cho phép arbitrary HTML.
- [ ] Không lưu HTML-escaped/URL-encoded string như original text nếu dữ liệu cần hiển thị đúng.

### Kiểm thử và vận hành

- [ ] Unit tests có tên tiếng Việt dựng sẵn và decomposed, emoji/ZWJ, RTL, CJK, punctuation.
- [ ] Test NFC equivalence, NFKC compatibility collisions, casefold/locale-specific behavior.
- [ ] Test malformed UTF-8, lone surrogate, control chars và byte/grapheme limits.
- [ ] Test round-trip HTTP → parser → database → queue → JSON → UI.
- [ ] Test signed payloads, URL encoding, HTML escaping, SQL binding với Unicode.
- [ ] Test confusable identity/IDNA và Bidi rendering khi phù hợp sản phẩm.
- [ ] Test browser IME composition, cursor/truncation và UTF-8 byte limits.
- [ ] Khi input bị từ chối, xác minh không có DB/queue/network side effects.
- [ ] Nâng runtime/Unicode data/collation phải chạy lại data fidelity và security regression tests.
- [ ] Không tuyên bố “đã normalize/đã xóa dấu = chống injection” trong tài liệu hoặc code review.

## Ghi nhớ

**Preserve legitimate Unicode là bảo toàn ý nghĩa và hình thức dữ liệu theo hợp đồng của từng field, xuyên suốt input → xử lý → lưu trữ → output.** Tiếng Việt có dấu, chữ không Latin, combining marks, emoji/ZWJ và văn bản RTL không phải dữ liệu xấu chỉ vì chúng nằm ngoài ASCII. Cấm hoặc xóa chúng một cách tổng quát thường làm hỏng dữ liệu mà không giải quyết nguồn gốc injection.

Dùng UTF-8 nhất quán, strict decoding khi cần toàn vẹn, và **NFC/NFKC/casefold chỉ theo chính sách đã định**. Display text, derived search key, username identifier, password và signed payload có những mục tiêu khác nhau. Khi so sánh identity, thống nhất canonicalization, collation, unique constraint và stable account IDs.

**Giữ dữ liệu là dữ liệu:** dùng SQL bound parameters, DOM text/HTML context escaping, URL component serializers, JSON serialization và structured logs. Normalization giúp nhất quán theo chính sách nhưng **không thay authorization hoặc output encoding**.

**Bất biến cuối cùng:** Unicode hợp lệ phải được bảo toàn theo contract; đồng thời dữ liệu không tin cậy **không được đổi thành cú pháp thực thi, tài nguyên trái quyền hoặc identity khác** chỉ vì decoder, normalizer, parser, database hay renderer xử lý không nhất quán.









