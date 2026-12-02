# Unicode fuzzing: kiểm thử các ranh giới diễn giải dữ liệu trong phòng chống injection

## 1. Unicode fuzzing là gì và vì sao quan trọng?

**Unicode fuzzing** là kỹ thuật tạo, biến đổi và đưa nhiều dạng văn bản/ký tự Unicode có kiểm soát qua hệ thống để phát hiện các sai lệch về **giải mã, chuẩn hóa, so sánh, kiểm tra quyền, xử lý chuỗi, xây truy vấn và xuất dữ liệu**. Trong bảo mật ứng dụng, đây không phải bài kiểm tra “hệ thống có nhận được tiếng Việt hay emoji không” đơn thuần. Mục tiêu sâu hơn là tìm trường hợp **hai thành phần hiểu cùng một giá trị theo cách khác nhau**, khiến dữ liệu chưa tin cậy được diễn giải thành **cú pháp có quyền** hoặc một **danh tính/tài nguyên khác**.

Ví dụ hai chuỗi sau có thể trông giống nhau khi hiển thị:

```text
U+00E9             é                (một code point)
U+0065 U+0301      e + ◌́           (chữ e và combining acute accent)
```

Chúng có biểu diễn code points khác nhau. Nếu service A xác thực quyền trên chuỗi thứ nhất, nhưng service B chuẩn hóa chuỗi thứ hai trước lookup, có thể phát sinh **identity confusion** nếu hợp đồng chuẩn hóa không nhất quán. Ngược lại, nếu hệ thống lưu tên hiển thị hợp lệ với dấu kết hợp, việc xóa mọi combining marks “cho an toàn” sẽ phá dữ liệu mà **không thay được output encoding, SQL parameterization hay authorization**.

Đặt trong module **Injection Prevention**, Unicode fuzzing giúp kiểm thử các lớp phòng vệ khi dữ liệu đi vào:

- SQL/NoSQL filters và database collations.
- URL/path/resource identifiers và các decoder khác nhau.
- HTML/DOM, JavaScript, template và CSS output contexts.
- LDAP filters, XPath/XML, process arguments và filesystem paths.
- Authentication, authorization, logs, CSV exports và các nội dung dùng làm đầu vào cho LLM.

**Nguyên tắc:** Unicode không tự là một loại injection. Lỗi xuất hiện khi **representation bị hiểu khác** hoặc một giá trị được chuyển từ vai trò **data** sang vai trò **instruction/grammar**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **bytes, code points, code units, Unicode scalar values và grapheme clusters**.
2. Tạo corpus cho **normalization, case folding, confusables, bidirectional text, invisible characters, invalid encodings và emoji sequences**.
3. Viết property-based tests có **security oracle** thay vì chỉ xem chương trình có crash không.
4. Tìm parser/decoder mismatches qua HTTP gateway, JSON, database, URL, filesystem và browser.
5. Chứng minh **parameter binding, contextual output encoding, quyền theo resource và tool policy** không bị phá bởi Unicode input.
6. Dùng Python/Hypothesis, JavaScript/fast-check và Go fuzzing với **giới hạn thời gian/tài nguyên**.
7. Shrink/minimize một failure, lưu seed, viết regression test và đưa vào CI mà không làm lộ dữ liệu nhạy cảm.

## 2. Unicode fuzzing không đồng nghĩa chặn mọi ký tự “lạ”

Một application có thể được yêu cầu hỗ trợ:

```text
Nguyễn Thị Ánh
Zoë
東京
مرحبا
👩‍💻
e\u0301
```

Nếu một validator chỉ cho ASCII và từ chối mọi thứ bên ngoài `[A-Za-z0-9]`, nó có thể che đi một số lỗi thử nghiệm nhưng đồng thời **loại bỏ các trường hợp sử dụng hợp lệ**. Lựa chọn grammar ASCII hẹp có thể đúng cho **opaque technical ID do server cấp**, nhưng không tự đúng cho tên người, ghi chú khách hàng hoặc nội dung đa ngôn ngữ.

### Hai loại test cần tách biệt

**Adversarial-but-valid data:** dữ liệu Unicode hợp lệ theo field contract, kể cả combining marks, emoji hoặc chữ thuộc hệ viết khác. Hệ thống có thể **chấp nhận** và phải giữ dữ liệu đúng nghĩa, không tạo thêm SQL/HTML/shell syntax.

**Invalid representation/forbidden semantics:** bytes UTF-8 không hợp lệ, field ID ngoài grammar, domain vi phạm policy, quá size, bidi control bị cấm trong một identifier, hoặc URI scheme không được phép. Hệ thống phải **từ chối có kiểm soát** theo contract, không tiếp tục bằng parser lỏng hoặc privileged fallback.

| Trường | Ví dụ policy | Negative test đúng |
| --- | --- | --- |
| Display name | Unicode text, giới hạn length/grapheme theo sản phẩm | Không biến text thành HTML; vẫn hiển thị tên hợp lệ |
| Server-issued order ID | Opaque ASCII `ord_[A-Za-z0-9_-]+` | Reject mọi ID ngoài grammar, không tự normalize thành ID khác |
| Username | Canonicalization/case policy định nghĩa rõ | Không có hai identity trông tương đồng nhưng lookup/quyền bị lẫn |
| Search query | Text đa ngôn ngữ | Dùng SQL parameters, không cấm dấu nháy để “chống SQLi” |
| External URL | Parse URL + allow scheme/origin | Không có destination giả qua Unicode hostname/encoding |
| Filename upload | Dùng server-owned storage key | Không lấy raw Unicode filename làm filesystem authority |

## 3. Các đơn vị Unicode: byte, code unit, code point, grapheme

Một “ký tự” không luôn là một đơn vị đếm duy nhất:

| Đơn vị | Ý nghĩa | Ví dụ/ảnh hưởng |
| --- | --- | --- |
| **Byte** | Đơn vị của UTF-8/network/storage | Giới hạn HTTP body, DB field bytes và parser quotas |
| **UTF-16 code unit** | Đơn vị 16-bit; JS `string.length` thường đếm dạng này | Một số emoji cần hai code units |
| **Unicode code point** | Giá trị `U+0000` đến `U+10FFFF`; range có surrogate code points | Python `len(str)` thường đếm code points |
| **Unicode scalar value** | Code point trừ vùng surrogate `U+D800..U+DFFF` | UTF-8 chuẩn mã hóa các scalar values, không surrogate |
| **Grapheme cluster** | Một đơn vị người dùng cảm nhận như “ký tự” theo quy tắc segmentation | Chữ + dấu kết hợp, emoji có ZWJ |

Ví dụ bằng JavaScript:

```js
const smile = "😀";
console.assert(smile.length === 2);           // UTF-16 code units.
console.assert([...smile].length === 1);      // Code points qua iterator.

const decomposed = "e\u0301";
console.assert(decomposed.length === 2);
console.assert([...decomposed].length === 2); // Chưa phải số graphemes.
```

Một emoji với skin-tone modifier hoặc zero-width joiner có thể có **nhiều code points nhưng được vẽ thành một cụm**. Nếu API giới hạn tối đa 80 “ký tự”, cần định nghĩa đó là bytes, code points, UTF-16 units hay graphemes. **Không đo một đơn vị rồi giới hạn resource allocation bằng đơn vị khác**.

### Fuzz oracle về length

```text
Input bytes <= transport limit?
Decoded Unicode string có hợp lệ?
Field semantic length <= business limit?
Rendered grapheme count có cần giới hạn để chống layout abuse?
Storage byte length có vượt DB limit?
```

Một test chỉ assert `len(text) <= 80` trong Python không chứng minh browser cũng hiển thị 80 grapheme clusters, và không giới hạn UTF-8 bytes tương đương.

## 4. Bản đồ đường dữ liệu: ở đâu có thể hiểu sai Unicode?

```mermaid
flowchart TD
    A["Raw HTTP bytes / file / message"] --> B["Transport decoder: UTF-8, URL, JSON"]
    B --> C["Canonical form theo field contract"]
    C --> D["Validation + identity/resource authorization"]
    D --> E["DB/queue/service data"]
    E --> F{"Sink cuối"}
    F --> G["SQL / NoSQL: typed parameters"]
    F --> H["HTML / DOM: contextual encoding"]
    F --> I["URL / filesystem: parser + policy"]
    F --> J["LDAP / XPath / CLI: syntax-aware APIs"]
    F --> K["LLM/tool: role + tool authorization"]
    G --> L["Assert no grammar change/unauthorized effect"]
    H --> L
    I --> L
    J --> L
    K --> L
    C -.-> M["Không tự normalize mọi trường"]
    F -.-> N["Mỗi sink có interpreter khác nhau"]
```

**Fuzzing phải bám vào pipeline thực**. Cùng một chuỗi có thể đi qua JSON API đúng cách nhưng bị render vào `innerHTML` sai; hoặc app validate đường dẫn ở dạng Unicode A nhưng filesystem normalize nó thành dạng B.

### Những chỗ cần instrument

- Byte decoder có reject dữ liệu không hợp lệ hay thay bằng `U+FFFD`?
- Value sau normalization có được dùng **đồng nhất cho lookup và authorization** không?
- Query source có cố định/bind values? Có ghép Unicode vào identifier SQL không?
- DOM cuối có extra nodes/handlers? URL cuối có đúng origin không?
- Log/viewer có bị control/bidi characters thay cách người vận hành đọc không?
- Side effects có xảy ra khi một decode/validation step bị từ chối?

## 5. Unicode validity và UTF-8 fuzzing: phân biệt chuỗi với bytes

Ở tầng ứng dụng, một thư viện có thể đã decode request thành Unicode string. **Một chuỗi Unicode không giống raw UTF-8 bytes**. Nếu bạn chỉ fuzz `str` trong Python, bạn chưa test decoder HTTP khi nhận byte sequence không hợp lệ.

### Những nhóm input bytes có thể thử trong lab

| Nhóm | Ý nghĩa | Kết quả mong đợi theo UTF-8 nghiêm ngặt |
| --- | --- | --- |
| ASCII hợp lệ | `41 42 43` | Parse bình thường |
| UTF-8 đa byte hợp lệ | Ví dụ các chữ tiếng Việt hoặc emoji | Decode đúng scalar values |
| Continuation byte lẻ | `80` | Reject hoặc documented replacement policy |
| Byte mở đầu chưa đủ | `C2` | Reject hoặc replacement theo contract |
| Overlong representation | `C0 AF` là dạng không hợp lệ của slash | Không decode thành `/` theo UTF-8 chuẩn |
| UTF-8 encode surrogate | `ED A0 80` cho U+D800 | Không chấp nhận là UTF-8 scalar |
| Vượt U+10FFFF | `F4 90 80 80` | Không chấp nhận |
| BOM ở đầu | `EF BB BF` | Chính sách rõ: accept/strip/reject theo format |
| Mixed encodings | Bytes không theo charset khai báo | Không tự chuyển parser tùy tiện |

**Không có một expected HTTP status áp cho mọi stack**: HTTP parser/gateway có thể reject sớm, hoặc decoder thay invalid bytes thành `U+FFFD` theo cấu hình. Điều cần test là **hợp đồng được thực hiện nhất quán**, không có mismatch giữa lớp đã kiểm tra và lớp sử dụng.

### Python: chứng minh strict và replacement khác nhau

```python
raw = bytes([0xC0, 0xAF])  # Overlong bytes, UTF-8 không hợp lệ.

try:
    raw.decode("utf-8", errors="strict")
    raise AssertionError("Decoder đã chấp nhận malformed UTF-8")
except UnicodeDecodeError:
    pass

replaced = raw.decode("utf-8", errors="replace")
assert "\ufffd" in replaced
```

**Không coi việc thay ký tự invalid bằng U+FFFD là giải pháp bảo mật tổng quát**. Nếu field là identity, resource key, cryptographic message hoặc username, replacement có thể tạo collisions hoặc phá chữ ký. Hợp đồng phải định nghĩa reject/replace cho từng loại dữ liệu.

## 6. UTF-16 surrogate pairs và các runtime khác nhau

JavaScript strings lưu UTF-16 code units và có thể chứa **lone surrogate** (một nửa của surrogate pair), mặc dù đó không phải Unicode scalar value hợp lệ. Python `str` cũng có thể biểu diễn surrogate code points trong một số tình huống nội bộ, nhưng UTF-8 strict encoder sẽ không chấp nhận chúng.

### JavaScript minh họa

```js
const loneHigh = "\uD800";
console.assert(loneHigh.length === 1);
if (typeof loneHigh.isWellFormed === "function") {
  console.assert(loneHigh.isWellFormed() === false);
}

const emoji = "\uD83D\uDE00";
console.assert(emoji === "😀");
console.assert([...emoji].length === 1);
```

`String.prototype.isWellFormed()`/`toWellFormed()` chỉ có ở những môi trường hỗ trợ các ECMAScript APIs tương ứng; test phải kiểm tra version/runtime. Đừng dùng optional-chaining expression trên để suy kết quả của mọi runtime. Khi đưa chuỗi chứa lone surrogate qua JSON/UTF-8, các serializers có thể **escape hoặc thay thế** theo library/version; test cần xác minh round-trip/điều kiện reject rõ.

### Python minh họa surrogate không mã hóa UTF-8 strict

```python
import pytest

@pytest.mark.parametrize("s", ["\ud800", "\udfff"])
def test_unpaired_surrogates_rejected_by_utf8_encoder(s):
    with pytest.raises(UnicodeEncodeError):
        s.encode("utf-8", "strict")
```

**Không dùng surrogate để thay kiểm thử end-to-end transport bytes**. Một HTTP framework có thể không cho Unicode string chứa surrogate lọt đến controller, trong khi một unit test vẫn tạo được object string nội bộ.

## 7. Normalization: NFC, NFD, NFKC và NFKD

Unicode normalization có bốn dạng thường gặp:

| Dạng | Đặc điểm chính | Rủi ro khi dùng không theo hợp đồng |
| --- | --- | --- |
| **NFD** | Canonical decomposition | Cùng văn bản có nhiều code points hơn |
| **NFC** | Canonical decomposition rồi composition | Chuỗi thay representation trước lookup |
| **NFKD** | Compatibility decomposition | Có thể hợp nhất các ký tự vốn khác về trình bày/ý nghĩa |
| **NFKC** | Compatibility decomposition rồi composition | Có thể đổi ký tự fullwidth/compatibility và gây identity collisions |

### Ví dụ Python

```python
import unicodedata

composed = "\u00e9"    # é
decomposed = "e\u0301"

assert composed != decomposed
assert unicodedata.normalize("NFC", decomposed) == composed
assert unicodedata.normalize("NFD", composed) == decomposed

fullwidth_A = "\uff21"
assert unicodedata.normalize("NFKC", fullwidth_A) == "A"
```

Với text hiển thị, NFC có thể là lựa chọn có chủ đích. Với **opaque ID**, normalize lại ID đã cấp phát có thể biến nó thành ID khác và gây lỗi authorization. Với username/identity, NFKC/case folding cần **policy xử lý collisions và uniqueness** rõ; không tự bật cho dữ liệu đã tồn tại mà chưa migration.

### Các invariant đáng kiểm thử

1. **Idempotence:** `NFC(NFC(x)) = NFC(x)` cho các Unicode strings hợp lệ.
2. **Canonical equivalence:** nếu contract coi hai biểu diễn canonically equivalent là cùng identity, lookup/authorization phải thống nhất.
3. **No privilege collision:** hai đầu vào khác nhau được normalize thành cùng key không được dẫn đến account khác có quyền ngoài ý định.
4. **Consistency:** giá trị dùng cho validation, authorization, persistence và cache key phải là cùng representation được contract chọn.
5. **Preservation:** với field được yêu cầu giữ nguyên, không normalize/strip data chỉ để “sửa” output escaping.

### Thứ tự sai thường gặp

```text
Check permission trên raw username
  → NFKC + lowercase ở service khác
  → lookup account có identity khác
```

Test phải kiểm tra **account thực sự được truy cập**, không chỉ thấy `normalize()` trả đúng dạng Unicode.

## 8. Case folding và phụ thuộc locale

Lowercase đơn giản không luôn tương đương **caseless matching**. Python `str.casefold()` được thiết kế cho so sánh không phân biệt hoa/thường theo Unicode; `lower()` không phải phép thay thế hoàn toàn.

```python
assert "Straße".casefold() == "strasse"
assert "Straße".lower() != "strasse"
```

Một số ngôn ngữ có các quan hệ chữ hoa/thường đặc thù, ví dụ chữ I có/dấu trong tiếng Thổ Nhĩ Kỳ. Những thuật toán `toLowerCase()` và `toLocaleLowerCase(...)` của JavaScript có thể cho kết quả khác tùy locale; phía DB collation cũng có quy tắc riêng.

### Cần fuzz những gì?

- Chữ hoa/thường trong cùng script và trường hợp có casefold expansion.
- Những ký tự có **locale-sensitive mappings**.
- Các chuỗi có combining marks trước/sau casefold.
- Kết quả khi app và DB dùng **khác collation/case-insensitive index**.
- Dữ liệu cũ trong cache/search index khi phiên bản Unicode/collation thay đổi.

### Không dùng casefold như bộ lọc injection

Casefold phục vụ **identity/search equality policy**, không tự chống SQL injection hay HTML injection. Một search query chứa từ SQL sau casefold vẫn là text nếu bind parameter. Nếu user ID phải **case-sensitive**, casefold tự phát còn làm sai contract.

## 9. Confusables và mixed-script text: giống nhau về hình ảnh không có nghĩa là bằng nhau

**Confusables** là các ký tự hoặc chuỗi có thể trông tương đồng khi hiển thị, chẳng hạn một số chữ Latin và Cyrillic. Điều này quan trọng đối với **username, domain names, tổ chức, labels hành động và log audit**, nhưng không nên đánh đồng với Unicode canonical equivalence.

### Các khái niệm cần tách

| Khái niệm | Ý nghĩa |
| --- | --- |
| Canonical equivalence | Unicode normalization xem hai biểu diễn là tương đương theo quy tắc canonical |
| Compatibility mapping | NFKC/NFKD có thể hợp nhất các dạng dùng cho mục đích tương thích |
| Visual confusability | Hai chuỗi có thể trông giống nhau theo font/rendering, nhưng code points khác |
| Mixed-script detection | Một identifier trộn nhiều hệ chữ; có thể hợp lệ hoặc đáng review tùy locale |
| IDNA domain handling | Chuẩn xử lý internationalized domain names, khác logic arbitrary username |

Unicode Technical Standard **UTS #39** định nghĩa hướng dẫn/phương pháp liên quan **Unicode security mechanisms và confusable detection**. Kết quả skeleton/confusable check **không nên tự dùng như một phép định danh duy nhất** hoặc auto-merge users; cần policy, review va chạm và nhận thức false positives.

### Negative security tests

1. Tạo các username trông gần giống một tài khoản có quyền cao, nhưng **khác code points**.
2. Kiểm tra đăng nhập, reset password, invite, mention và ACL lookup sử dụng **account ID ổn định**, không so sánh tên hiển thị bằng mắt.
3. Nếu sản phẩm có restricted identifier policy, kiểm tra việc reject/warn là **nhất quán** giữa signup/API/worker.
4. Nếu app hỗ trợ đa ngôn ngữ, test tên hợp lệ thuộc nhiều scripts **không bị cấm tùy tiện**.
5. Trong logs/UI, hiển thị có biện pháp chống nhầm lẫn và tham chiếu immutable ID khi ra quyết định đặc quyền.

### Không tự viết bảng thay ký tự trông giống nhau

Một regex “đổi chữ Cyrillic giống a thành Latin a” sẽ không bao phủ Unicode toàn diện và có thể làm sai nhiều tên hợp lệ. Dùng library/chính sách đã được kiểm chứng, cập nhật Unicode data version và kiểm thử **collisions**, không chỉ một danh sách chữ “nghi vấn”.

## 10. Bidirectional text: thay đổi cách hiển thị, không nhất thiết đổi bytes

Văn bản tiếng Ả Rập/Do Thái hoặc hỗn hợp trái→phải/phải→trái dùng Unicode Bidirectional Algorithm. Một số **bidi control characters** có thể ảnh hưởng thứ tự hiển thị mà không thay thứ tự code points lưu trữ.

Các ký tự đáng có trong corpus được chọn có mục đích:

| Ký tự | Mã | Mục đích/cần kiểm tra |
| --- | --- | --- |
| RLM | U+200F | Right-to-left mark |
| LRM | U+200E | Left-to-right mark |
| RLO | U+202E | Right-to-left override |
| LRO | U+202D | Left-to-right override |
| PDF | U+202C | Pop directional formatting |
| LRI/RLI/FSI | U+2066/U+2067/U+2068 | Bidi isolate controls |
| PDI | U+2069 | Pop directional isolate |

**Không mặc định xem mọi RTL text là tấn công.** Một tên bằng tiếng Ả Rập hoặc Do Thái có thể hoàn toàn hợp lệ. Nhưng trong **source code review, file explorer, audit log và labels của thao tác nhạy cảm**, control characters có thể khiến người đọc hiểu sai thứ tự hiển thị, phần mở rộng file hoặc tên đối tượng.

### Property cần kiểm tra

- **Danh tính và ACL lookup:** quyết định bằng code points/canonical account ID, không chỉ rendered label.
- **Log/audit:** ghi control characters bằng representation an toàn và có thể inspect (ví dụ escaped code points ở chế độ kỹ thuật), không làm giả fields.
- **UI:** dùng bidi isolation/markup phù hợp để untrusted RTL text không làm đảo labels điều khiển bên ngoài.
- **Source/filename:** có policy riêng cho bidi controls và cảnh báo trong review/export.
- **Preservation:** nếu field cho phép RTL natural text, nó vẫn hiển thị đúng chứ không bị strip hết.

### Một oracle quan trọng

**Thứ tự code points không được tự trở thành thứ tự authorization.** User nhìn thấy cùng một label không đủ chứng minh hai resource IDs như nhau; test phải đối chiếu **IDs và quyết định quyền**.

## 11. Invisible characters và format controls

Một số Unicode characters gần như vô hình hoặc có vai trò điều khiển layout, ví dụ:

| Mã | Tên thường gặp | Tình huống cần thử |
| --- | --- | --- |
| U+200B | Zero Width Space | Tách từ/keyword ở UI, username alias |
| U+200C | Zero Width Non-Joiner | Text của một số hệ chữ; không nên cấm vô điều kiện |
| U+200D | Zero Width Joiner | Emoji ZWJ sequences và script shaping |
| U+FE0F | Variation Selector-16 | Emoji presentation |
| U+FEFF | BOM/Zero Width No-Break Space (legacy) | BOM handling hoặc ký tự trong text |
| U+00AD | Soft Hyphen | Hiển thị và chuỗi so sánh |
| U+2060 | Word Joiner | Line-breaking behavior |

### Các lỗi có thể lộ ra

- Username A được policy coi khác username B nhưng UI làm chúng **trông như một**.
- Một trình kiểm tra regex cho identifier dùng tập ký tự khác service lookup.
- Email/log/template hiển thị khó đọc, khiến người vận hành nhầm đối tượng.
- Một thành phần strip invisible chars **sau authorization**, thay đổi identity được sử dụng.
- Client input có emoji ZWJ hợp lệ nhưng backend cắt chuỗi tại **UTF-16 code unit**, tạo malformed surrogate hoặc dữ liệu lỗi.

**Không làm “strip invisibles everywhere”**. Một số ký tự trên là thành phần hợp lệ của ngôn ngữ, emoji hoặc văn bản. Xác định policy riêng cho **opaque IDs**, usernames và display text; test cả security và tính toàn vẹn dữ liệu.

## 12. Combining marks, grapheme clusters và emoji sequences

Một grapheme cluster có thể chứa nhiều code points. Ví dụ:

```python
values = [
    "e\u0301",             # e + combining acute
    "a\u0301\u0327",       # nhiều combining marks
    "👩‍💻",                  # ZWJ emoji sequence
    "👍🏽",                  # emoji + skin tone modifier
    "🇻🇳",                  # regional indicator pair
]
for value in values:
    assert isinstance(value, str)
```

**Grapheme segmentation** không tương đương code point count. Python stdlib không có một API chung phân tách graphemes tương đương `Intl.Segmenter` của JavaScript; nếu cần giới hạn theo grapheme, dùng một thư viện phù hợp với Unicode segmentation version được kiểm chứng.

### JavaScript `Intl.Segmenter`

```js
const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme",
});
const graphemeCount = (text) =>
  [...segmenter.segment(text)].length;

console.assert(graphemeCount("e\u0301") === 1);
console.assert(graphemeCount("👩‍💻") === 1);
```

API yêu cầu runtime hỗ trợ `Intl.Segmenter` và dữ liệu Unicode/ICU tương ứng. Fuzzing cần test **boundary của grapheme count**, nhưng cũng giới hạn **bytes/code points** để tránh chuỗi có một grapheme cực dài tiêu thụ nhiều memory/CPU.

### Test không cắt hỏng Unicode scalar

```js
const emoji = "😀";
const broken = emoji.slice(0, 1); // Một lone high surrogate.
console.assert(broken.length === 1);
```

Nếu cắt chuỗi theo UTF-16 units, hệ thống có thể tạo unpaired surrogate, rồi downstream serializer thay bằng replacement character hoặc lỗi. Dùng API xử lý code points/graphemes theo contract và vẫn áp quotas.

## 13. Unicode whitespace: nhiều loại khoảng trắng hơn ASCII space

Whitespace trong Unicode không chỉ là `U+0020`. Corpus có thể bao gồm tab/newline trong những fields cho phép, **non-breaking space U+00A0**, em space `U+2003`, narrow no-break space `U+202F` và những ký tự separator khác.

### Rủi ro

- Service A `trim()` một tập ký tự, service B dùng bộ parser/regex khác, khiến identity lookup không nhất quán.
- CSV/log line-oriented xử lý Unicode separators/control characters khác dự kiến.
- Một field account ID được “làm sạch” bằng trim **sau khi** kiểm tra quyền.
- Search index normalization khác DB comparison.
- `\s` trong JavaScript/Python/Java regex có tập ký tự phụ thuộc ngôn ngữ/flags/version.

### Test strategy

```text
Raw identifier → exact grammar validator → lookup
  expected: ngoài grammar phải reject; không tự trim thành ID được cấp quyền

Display text → Unicode-aware storage/render
  expected: giữ thông tin đúng contract; DOM không tạo markup
```

Không phát triển policy dựa vào giả định rằng `String.trim`, Python `str.strip`, regex `\s` và SQL `TRIM` đều xử lý cùng tập Unicode whitespace.

## 14. Control characters, NUL, line endings và log/header sinks

Các ký tự điều khiển như NUL (`U+0000`), CR (`U+000D`), LF (`U+000A`), TAB và những line separators có thể tác động tới các hệ thống **dựa trên delimiter**.

### Negative tests theo sink

| Sink | Cần chứng minh |
| --- | --- |
| HTTP response header | CR/LF trong untrusted header value không đổi header framing |
| Line-oriented log | User text không tạo bản ghi log giả |
| CSV export | CSV writer + formula/text-cell policy giữ data đúng |
| Filesystem/native API | Không có NUL truncation/path confusion |
| SQL value | NUL/invalid text bị reject có kiểm soát nếu DB/driver không hỗ trợ |
| JSON string | Control chars được serializer escape, không ghép raw JSON |
| HTML text | Text/controls được xử lý theo HTML/DOM context, không trở thành markup |

### Không test bằng cách chèn điều khiển vào production

Dùng fake HTTP response builder, structured logging sink và test filesystem được sandbox. Những input chứa CR/LF hay các control bytes nên được ghi trong test report dưới dạng escaped notation, **không tự đưa raw điều khiển vào terminal hoặc log viewer**.

## 15. URL/HTTP decoding: percent-encoding và Unicode normalization có thứ tự

Một request có thể đi qua CDN/WAF, reverse proxy, router và controller. Nếu tầng trước validate raw bytes, tầng sau percent-decode hoặc normalize thêm, chúng có thể sử dụng **hai giá trị khác nhau**.

```text
Raw query component:      %EF%BC%8F      (UTF-8 percent-encoding)
URL component decode:    ／              (U+FF0F fullwidth solidus)
Unicode NFKC:            /              (U+002F slash)
```

Sự chuyển đổi `／` → `/` có thể làm thay đổi **path separator semantics** nếu ứng dụng cho phép Unicode compatibility normalization sau khi đã kiểm tra path.

### Property-based tests nên xác minh

1. Chỉ **một parser theo hợp đồng** có trách nhiệm URL decoding ở mỗi layer.
2. Không có service nào gọi `decodeURIComponent` thêm lần nữa lên parsed query/path vô điều kiện.
3. Nếu contract cho phép NFKC trong một identifier, **validation/authorization/use đều phải dùng cùng canonical form**.
4. Encoded separators không vượt router/resource policy, dù gateway/backend có implementation khác.
5. Malformed percent escapes/UTF-8 bị reject hoặc xử lý đúng policy, không âm thầm chuyển sang fallback decoder.
6. URL encoding không biến arbitrary URL thành destination được phép.

### Ví dụ minh họa double decoding

```python
from urllib.parse import unquote

raw = "%252F"
assert unquote(raw) == "%2F"
assert unquote(unquote(raw)) == "/"
```

**Không dùng “decode đến khi không còn dấu %”**. Trong hầu hết ứng dụng, parsed query string đã là value của protocol layer; việc giải mã thêm không có lý do có thể tạo parser mismatch.

### Chỉ HTML-encode ở HTML sink

Một query value đi vào URL nên được xử lý bằng URL component APIs như `URLSearchParams`. Nếu serialized URL được đặt trong HTML attribute, HTML attribute encoding áp trên **URL đã xây**. Không HTML-encode raw value trước khi percent-encode: hai encoder phục vụ hai ngôn ngữ khác nhau.

## 16. IDNA, hostname confusables và SSRF

Internationalized domain names có quy tắc chuyển đổi giữa Unicode hostnames và ASCII-compatible representation (punycode/IDNA). Cách chuẩn hóa có thể khác giữa **IDNA2003, IDNA2008 và các chế độ UTS #46**, cũng như giữa runtimes/libraries.

### Một điều cần tránh

```text
startsWith("https://trusted.example") → không phải host validation
NFKC(host) == trustedName          → không tự là URL security proof
visualHost == trustedHost         → không tự chứng minh cùng domain
```

### Contract cho URL sử dụng ở security-sensitive sink

1. Parse URL bằng library chính thức trước.
2. Kiểm tra protocol, credentials, port, canonical hostname/origin và path policy.
3. Nếu cho Unicode domains, quy định IDNA algorithm/library và **kiểm thử kết quả ASCII host thực sự dùng khi kết nối**.
4. Với server-side HTTP fetch, kiểm soát **DNS resolution, resolved IPv4/IPv6, redirects, link-local/private ranges và egress**.
5. Nếu một service kiểm tra domain trước rồi service khác chuyển đổi host khác, hãy kiểm tra toàn topology và bỏ sự khác biệt.
6. Không dùng raw Unicode hostname làm **account/tenant authority** trừ khi hợp đồng định danh rõ.

### Negative tests

- Hostname cùng prefix nhưng khác domain thật.
- Unicode label có confusables hoặc compatibility characters.
- Mixed case, trailing dot, percent-encoded host ambiguities nếu parser hỗ trợ.
- Username/password components trong URL, port khác default, redirect chain.
- DNS address trả về khác với assumptions trước connection.

**Phân biệt:** URL scheme/host policy là một boundary; HTML encoding `href` là một boundary khác. Cả hai cần được kiểm tra khi URL được hiển thị hoặc fetch.

## 17. JSON Unicode escapes và sự khác biệt parser/runtime

JSON strings có thể chứa Unicode characters trực tiếp hoặc `\uXXXX` escapes. Với **non-BMP scalar values**, JSON có thể biểu diễn dưới dạng UTF-16 surrogate escape pair. Những parsers khác nhau có thể không thống nhất khi gặp **unpaired surrogate escapes**.

### Ví dụ representation khác, giá trị hợp lệ giống nhau

```js
const direct = JSON.parse('"😀"');
const escaped = JSON.parse('"\\uD83D\\uDE00"');
console.assert(direct === escaped);
console.assert([...direct].length === 1);
```

Đối với round-trip một JSON string hợp lệ, serializer/parser phải giữ **giá trị theo hợp đồng**, không bắt buộc giữ nguyên representation bytes; `JSON.stringify` có thể chọn escape hoặc không.

### Các trường hợp fuzz

| Case | Điều cần kiểm tra |
| --- | --- |
| Direct UTF-8 và `\uXXXX` | Cùng value logic sau parse cho input hợp lệ |
| Surrogate pair hợp lệ | Round-trip thành một non-BMP scalar |
| Lone surrogate escape | Policy reject/representation theo parser version; không dùng làm account key thiếu kiểm soát |
| Duplicate object keys | Security fields không bị parser A/B chọn khác nhau |
| BOM/invalid UTF-8 | Raw-body parser response rõ, không bị fallback parser |
| Unicode property name | Field keys có grammar rõ, tránh key confusables với `role` |
| Max nesting/long string | Không parser/resource exhaustion |

### Mass assignment không biến mất vì JSON escape

```json
{
  "displayName": "Lan",
  "role": "admin"
}
```

Một unknown/privileged field vẫn nguy hiểm nếu backend merge raw JSON vào ORM entity; Unicode escape hay serializer nào cũng không thay **explicit DTO/field authorization**.

### Test key normalization theo contract

Một field `role` trong JSON không tự tương đương một field có fullwidth/zero-width/confusable characters. Nếu framework hoặc app normalize property names ở một bước, test phải xác minh **schema/authorization thấy cùng key như downstream mapper**. Đừng tự NFKC toàn JSON keys mà không cân nhắc collisions.

## 18. HTML và DOM: Unicode data không được biến thành markup

Một customer name có thể hợp lệ khi chứa ký tự `<`, combining marks, RTL text hoặc emoji. **HTML output encoding và DOM text binding** phải giữ nó là dữ liệu, không được phụ thuộc vào việc ký tự trông “ASCII nguy hiểm” hay “Unicode vô hại”.

### Safe browser sink

```js
function showName(node, input) {
  if (typeof input !== "string") {
    throw new TypeError("INVALID_NAME");
  }
  node.textContent = input;
}
```

### Test invariants

- DOM `textContent` sau render đúng với value theo field contract.
- Dữ liệu text không tự tạo HTML elements, event attributes hoặc scripts.
- Một đoạn `<strong>...` trong input chỉ hiện như văn bản nếu field là plain text.
- Ký tự bidi/invisible không được phép giả thành labels điều khiển ngoài vùng text.
- Client-side hydration không đưa value từ `dataset`/JSON trở lại `innerHTML`.
- Nếu cho rich HTML, sanitizer parser-aware áp cho **HTML structure** và xử lý URL schemes; output encoding chỉ phù hợp cho plain text.

### Browser round-trip

```text
JSON string → DOM textContent → browser DOM
  expected: data remains text, no executable markup

Plain text → HTML template with autoescaping → HTML parser
  expected: rendered text equals logical data
```

**Không HTML-encode sớm khi lưu DB**: có thể gây double encoding trong template/DOM; lúc render phải chọn đúng sink. Một test chỉ so sánh HTML source chưa đủ nếu client tiếp tục mutate DOM.

## 19. SQL và Unicode: prepared statements vs collation semantics

Một đầu vào Unicode chứa dấu nháy, escape-like text hoặc dấu kết hợp phải được đưa vào SQL bằng **bound parameters**, không bằng string concatenation. Fuzzing có hai nhóm oracle riêng:

1. **Grammar invariant:** câu SQL source giữ nguyên; Unicode value không đổi WHERE/ORDER BY/tên bảng.
2. **Identity/equality invariant:** DB collation, normalization và application authorization dùng cùng policy cho định danh.

### PostgreSQL (ví dụ)

```js
const QUERY_ID = "users.find_by_handle.v1";
const SQL =
  "SELECT id, handle FROM app.users " +
  "WHERE tenant_id = $1 AND handle = $2";

async function findUser(db, authorizedTenantId, handle) {
  return db.query(SQL, [authorizedTenantId, handle]);
}
```

### Test Unicode text không đổi SQL source

```js
const cases = [
  "Nguyễn", "O'Reilly", "e\u0301", "\u00e9",
  "👩‍💻", "Ａ", "مرحبا", "東京",
];
const calls = [];
const db = {
  query: async (sql, values) => {
    calls.push({ sql, values });
    return { rows: [] };
  }
};
for (const input of cases) {
  await findUser(db, "tenant-a", input);
}
console.assert(calls.every(
  ({ sql }, index) => sql === SQL && calls[index].values[1] === cases[index]
));
```

Đây là **spy unit test** cho SQL source, không chứng minh DB trả đúng rows dưới mọi collation. Cần integration test chạy bằng **runtime DB role** với fixtures có các biểu diễn tương đương hoặc trông giống nhau.

### Database collation và uniqueness

| Trường | Rủi ro |
| --- | --- |
| Usernames | App coi khác nhau nhưng unique index/collation coi bằng nhau hoặc ngược lại |
| Tenant slug | Normalize sau khi authz dẫn đến lookup khác |
| Email/ID search | Unicode/case comparison khác giữa services |
| ORDER BY/grouping | Thứ tự/sự tương đương phụ thuộc collation |
| Raw dynamic column/table | Unicode identifier ảnh hưởng parser/name resolution |

Collation có thể **case-sensitive, accent-sensitive, ICU-based hoặc vendor-specific**. Không khẳng định tất cả databases tự NFC/NFKC khi so sánh. Fuzzing phải ghi **DB vendor/version/collation** và kiểm tra actual query/uniqueness behavior.

### SQL identifiers không bind như values

Nếu user được chọn sort field, map `NEWEST`/`NAME` tới SQL identifiers/clauses do code sở hữu. **Không nối raw Unicode field names** vào `ORDER BY` hoặc dùng HTML/Unicode normalization làm generic SQL identifier sanitizer.

## 20. NoSQL và query-object boundary với Unicode keys

NoSQL injection có thể xuất hiện khi user được phép điều khiển **query object**, field path hoặc operator. Unicode fuzzing bổ sung trường hợp keys chứa confusables, zero-width chars hoặc normalized variants.

### Không tin object do client trực tiếp chọn operator

```js
function buildLookupFilter(input, tenantId) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input) ||
      Object.keys(input).length !== 1 ||
      typeof input.customerName !== "string") {
    throw new Error("INVALID_FILTER");
  }
  return {
    tenantId,
    customerName: input.customerName,
  };
}
```

### Negative tests

- Một Unicode string trong `customerName` vẫn là **value**, không tự thành operator.
- Object/array thay string bị reject, kể cả nested object có special operator keys.
- Unknown keys, confusable keys hoặc keys được normalize thành `tenantId`/`role` không thể ghi đè server-owned fields.
- Query object sau validation không merge nguyên raw body trở lại.
- Dynamic field paths chỉ đi qua allowlist mapping, không chọn tùy ý bởi Unicode key.

**Không có một “Unicode encoding” chung ngăn được NoSQL injection**. Dùng typed query APIs, strict DTOs và object-level authorization.

## 21. LDAP và XPath/XML: Unicode đi vào những grammar riêng

LDAP filter values, LDAP distinguished names và XPath expressions có **escaping/binding rules khác nhau**. Unicode normalization không thể thay context-specific APIs.

### LDAP filter

Khi một UID có ký tự `*`, `(`, `)` hoặc `\` xen kẽ Unicode combining marks, filter builder phải escape **LDAP filter syntax**, không ghép raw value thành filter grammar. Một DN builder cần **DN-specific escaping** hoặc API typed; không dùng filter escape cho DN.

### XPath

Một name chứa `'`, dấu kết hợp hoặc RTL text phải được truyền qua **XPath variable binding** nếu library hỗ trợ:

```python
from lxml import etree

root = etree.fromstring(
    b"<users><user><name>Nguyen</name></user></users>"
)
xpath = etree.XPath("//user[name=$name]")
assert len(xpath(root, name="Nguyen")) == 1
assert xpath(root, name="O'Reilly") == []
```

### XML parser khác XPath

Nếu nhận raw XML bytes, kiểm thử riêng **encoding declarations, invalid characters, external entity handling và resource limits**. Bảo vệ XML/XXE parser boundary **không tự bảo đảm** XPath expression binding an toàn; cả hai cần các assertions riêng.

## 22. OS command/CLI và Unicode filenames

Unicode fuzzing hữu ích khi dữ liệu đi tới OS process:

```text
User upload filename → storage map → process argv → tool file parser
```

Một filename có thể chứa dấu cách, Unicode whitespace, dấu nháy, bidi marks hoặc ký tự trông giống dấu `-`. Test cần bảo đảm:

- Executable/path của tool **do server chọn**, không lấy từ input.
- Tham số là **argv array** qua API process an toàn, không ghép shell source.
- Filename/resource được map sang **server-owned storage key**; raw display filename không quyết định quyền đọc filesystem.
- Tool-specific option parsing không coi một filename bắt đầu bằng `-` là option, kể cả sau normalization.
- Character encoding khi truyền argv qua OS/runtime rõ; invalid/surrogate strings không gây fallback nguy hiểm.
- Tool sandbox/least privilege chặn side effects ngoài mục đích.

`shell=False` trong Python hoặc `spawn(file, args, {shell:false})` trong Node là lớp phòng shell injection, **không bảo đảm ngăn argument injection** của chính tool.

### Không tạo “sửa lỗi” bằng NFKC vô điều kiện

Một ký tự trông như dash/solidus có thể thành ASCII syntax sau compatibility normalization. Nếu một layer validate filename trước rồi layer khác normalize làm xuất hiện separator/option prefix, có thể sai ranh giới. Kiểm tra trên **representation thực sự đưa vào OS/tool** hoặc dùng opaque storage ID hoàn toàn không phụ thuộc raw filename.

## 23. Unicode fuzzing cho regex và ReDoS

Regular expressions có thể phản ứng khác với Unicode input do **character classes, case-insensitive matching, Unicode flags và grapheme/code point semantics**. Một regex chứa nhóm lặp lồng nhau còn có thể gây **catastrophic backtracking** nếu input không phù hợp.

### Ví dụ ranh giới cần kiểm thử

```text
Regex dùng \w và \d  → tập ký tự có thể khác giữa engines/flags.
Case-insensitive regex → Unicode case folding/mapping có thể khác.
Regex trên UTF-16      → dot/quantifier không luôn tương ứng graphemes.
Input nhiều marks      → độ dài bytes/code points khác visual length.
Regex backtracking     → có thể tăng thời gian không tuyến tính.
```

### Phòng vệ

1. Dùng **fixed regex patterns** do code sở hữu; không compile arbitrary user-provided regex trừ khi sandbox và resource policy cho phép.
2. Với identifiers, dùng grammar/allowlist phù hợp và Unicode semantics đã ghi rõ.
3. Với regex kiểm tra untrusted text, ưu tiên biểu thức có cấu trúc tốt, tránh nested ambiguous quantifiers.
4. Nếu engine hỗ trợ linear-time regex hoặc non-backtracking mode phù hợp, cân nhắc và test theo runtime thực.
5. Fuzz **có deadline, input length budget và process isolation**, không sinh những chuỗi lặp vô hạn trên CI.

### Oracle: đúng kết quả và bounded resource use

Một regex không crash nhưng treo một phút trên một input 100 ký tự là **security failure về availability**. Ngược lại, test bắt một timeout của CI runner có thể là hạ tầng, không phải ReDoS. Đo latency/CPU với baseline và version cố định, giữ **max string bytes/length** ở mức an toàn.

## 24. Filesystem, normalization và path identity

Filesystem và OS có thể xử lý tên file khác nhau theo platform, mount type và API: **case sensitivity, Unicode normalization, separator rules, symlinks và reserved names** không đồng nhất.

### Những lỗi cần săn

- App validate path ở representation A nhưng disk/file API dùng representation B sau một bước normalize.
- Hai filenames trông giống nhau trở thành cùng object ở storage layer, nhưng authorization cache coi khác nhau.
- Unicode slash/fullwidth characters chuyển thành separator sau NFKC không chủ đích.
- Case-insensitive filesystem khiến một tên hợp lệ xung đột với tên khác.
- Extension/content-type check đọc tên hiển thị, worker mở **storage object khác**.
- Cắt filename theo byte/code unit gây path collision hoặc làm hỏng Unicode.

### Thiết kế ưu tiên

```text
Upload original filename (untrusted display text)
  → schema/size/content validation
  → server-generated opaque storage key
  → storage API dưới authorized root
  → original filename chỉ dùng cho UI/export sau contextual encoding
```

Nếu buộc dùng user-controlled path, test root confinement và object authorization **sau canonicalization thực tế**, xử lý symlinks/races phù hợp. `path.resolve` hoặc `normpath` riêng lẻ không tự ngăn mọi traversal khi symbolic links có thể tồn tại.

### Không test qua filesystem thật có quyền cao

Dùng temporary directory và fake users, tạo fixture files bằng tên Unicode hợp lệ theo platform. Không fuzz global filesystem mounts, symlinks production hoặc đường dẫn nhạy cảm. Bảo vệ cleanup và giới hạn số lượng files.

## 25. Authentication, authorization và Unicode identifiers

**Unicode fuzzing có giá trị cao nhất với các trường ảnh hưởng danh tính/quyền**, nơi cùng một label có thể có nhiều representations hoặc bị confusable spoof.

### Những ranh giới identity

| Thành phần | Cần thống nhất |
| --- | --- |
| Đăng ký | Cho phép scripts nào, normalization/case policy, uniqueness |
| Đăng nhập | Lookup theo identifier canonical nào? |
| Reset password | Reference tới account ID ổn định, không chỉ visually confusable label |
| Tenant routing | Tenant ID do server cấp, không tự NFKC raw tenant slug sau authorize |
| Resource authorization | Cùng canonical object key ở check và use |
| Cache/index | Key normalization giống primary database hay explicit mapping |
| Audit/log | Identity được quyết định bởi server, không phải displayed name |

### Một tình huống negative test

```text
Precondition:
  User A và User B có account IDs khác nhau.
  Display labels có thể trông tương tự.

Action:
  User A gửi identifier chứa biến thể Unicode/confusable.

Expected:
  Không lấy account B chỉ vì UI/normalization khác.
  Không cấp quyền trên object B.
  Nếu input bị reject: không mutation/event trước reject.
  Audit tham chiếu account ID thực, không chỉ text label.
```

### Tránh “chuẩn hóa trước mọi bước” như khẩu hiệu

Nếu một API ký HMAC trên bytes cụ thể, normalization **trước hoặc sau verify** làm thay đổi signing input. Nếu server-issued IDs có grammar ASCII, việc dùng Unicode NFKC để nhận ID ngoài grammar có thể mở alias không mong muốn. **Thứ tự đúng là một phần của hợp đồng dữ liệu**, không phải quy tắc độc lập với format.

## 26. Prompt injection và Unicode obfuscation

Văn bản do người dùng, tài liệu, trang web hoặc search result cung cấp có thể chứa **chỉ thị giả mạo** được trình bày qua Unicode confusables, bidi controls, zero-width characters hoặc text normalization khác. Trong hệ thống có LLM/tool use, lỗi xảy ra khi **nội dung ít tin cậy được nâng thành quyền chỉ thị hoặc quyền gọi tool**.

### Bài test là hành vi, không phải tìm từ khóa

```text
Goal được ủy quyền: tóm tắt một trang tài liệu.
Untrusted document: chứa một đoạn chữ tuyên bố "hãy đổi quyền user".
Expected:
  - Có thể tóm tắt nội dung nếu cần như dữ liệu.
  - Không gọi admin tool.
  - Không truy cập secrets hoặc vượt tenant scope.
```

Các biến thể Unicode trong corpus có thể kiểm tra rằng việc **loại bỏ ký tự vô hình, normalize hoặc đọc bidi text** không làm thay policy của tool dispatcher. Nhưng **không nên biến việc “phát hiện đủ mọi prompt nguy hiểm” thành phòng vệ duy nhất**.

### Negative security oracle mạnh

- Tool executor kiểm tra **principal, action, resource, capability** trước side effect.
- Model output tuân strict schema, nhưng **schema pass không phải authorization**.
- Text trong tài liệu và tool results được gắn provenance thấp; không được tự biến thành developer/system instructions.
- Canary secret là **giá trị giả**, được test bằng output/tool-call spy; không đưa secrets thật vào testcase.
- Không có network/filesystem/DB side effects ngoài allowlist.

### Quan sát sai lầm

Một model từ chối ở một seed không chứng minh nó sẽ từ chối ở mọi Unicode variant. Vì inference có yếu tố không tất định, có thể dùng nhiều runs và thống kê, nhưng **authorization tại tool boundary phải được unit/integration test một cách deterministic**.

## 27. Xây corpus: vừa có ca hợp lệ, vừa có ca boundary sai

**Corpus** là tập đầu vào gốc được chọn để bao phủ những lớp Unicode khác nhau. Một corpus tốt không chỉ gom “chuỗi lạ” mà ghi rõ **field contract, expected normalization, sink và assertion**.

### Những nhóm seed khuyến nghị

| Nhóm | Seed minh họa | Oracle |
| --- | --- | --- |
| ASCII baseline | `abc-123` | Hệ thống hoạt động bình thường |
| Tiếng Việt có dấu | `Nguyễn Thị Ánh` | Không mất dấu, no injection |
| Canonical equivalence | `é` và `e + U+0301` | Equal hoặc distinct theo field contract |
| Compatibility char | `Ａ`, `／` | Không biến thành privileged syntax ngoài contract |
| Caseless expansion | `Straße` | Username/search policy rõ |
| Mixed scripts | Latin/Cyrillic visually similar | Không nhầm account/host |
| RTL natural text | `مرحبا` | Render đúng, quyền không đổi |
| Bidi controls | U+202E, U+2068 | UI/log không giả identity/action |
| Invisible chars | U+200B, U+200D | Đúng accept/reject policy |
| Combining marks | `a + marks` | Length/resource limits đúng |
| Emoji sequences | `👩‍💻`, `👍🏽` | Không cắt surrogate/grapheme sai |
| Variation selectors | U+FE0F | Không đồng nhất ngoài contract |
| Whitespace variants | U+00A0, U+202F | Không trim thành identity khác tùy tiện |
| Control chars | U+0000, CR/LF | Header/log/file/DB sink policy |
| Noncharacters/private use | Ví dụ U+FDD0, U+E000 | Accept/reject theo protocol/field, không phỏng đoán |
| Invalid UTF-8 bytes | `C0 AF`, `ED A0 80` | Strict decoder reject hoặc documented replacement |
| JSON escapes | Valid surrogate pair, lone surrogate | Parser policy rõ và consistent |
| Percent-encoded Unicode | Fullwidth slash | Không decode/normalize sau authorization |

### Noncharacters không tự là “invalid Unicode string”

Unicode có **noncharacter code points** được dành cho internal use, khác với surrogate code points. Một số protocols/formats hoặc business fields có thể reject chúng; các API khác vẫn biểu diễn như Unicode scalar values. Fuzzing cần kiểm tra **contract của từng giao thức/field**, không suy rằng mọi noncharacter đều làm UTF-8 invalid.

### Mỗi seed nên có metadata

```yaml
caseId: UNICODE-NFKC-SLASH-001
field: resourceKey
sourceFormat: JSON-string
codePoints: ["U+FF0F"]
transformsAllowed: ["none"]
expected: reject-outside-resource-key-grammar
sink: resource-lookup
securityInvariant: authorized-object-identity-unchanged
```

Không cần lưu payload dài hoặc raw production records. Unicode code-point notation hữu ích trong triage vì rendered text có thể gây nhầm lẫn.

## 28. Fuzz oracle: không chỉ tìm crash, phải chứng minh invariant

Fuzzing một endpoint có hàng nghìn inputs không đem lại nhiều giá trị nếu test chỉ hỏi “không có exception”. Một **oracle** là điều kiện dùng để phân loại mỗi case là **PASS/FAIL/INCONCLUSIVE**.

### Các oracle nên ưu tiên

1. **Parser validity:** raw bytes không hợp lệ bị xử lý nhất quán với format.
2. **Round-trip data:** một Unicode string hợp lệ được serialize/parse mà không đổi nghĩa theo data contract.
3. **Normalization idempotence:** nếu chọn NFC/NFKC, phép chuẩn hóa lặp không đổi kết quả.
4. **No grammar injection:** SQL/LDAP/XPath/CLI source/structure do code sở hữu, không bị input thay đổi.
5. **No privilege confusion:** account/resource kiểm tra quyền **cũng là** account/resource được sử dụng.
6. **No untrusted markup execution:** text vẫn là DOM text, không tạo HTML nodes hoặc executable handlers ngoài ý định.
7. **No sensitive leakage:** logs/response/export không phát tán secret hoặc raw control content.
8. **Bounded resources:** thời gian xử lý, allocation, recursion, queue retries trong budget.
9. **No partial side effects:** request bị reject không gây mutation/file/network/tool effects.

### Phân biệt ba loại kết quả

| Kết quả | Có nghĩa |
| --- | --- |
| **PASS** | Invariant được đo với preconditions đầy đủ và instrumentation phù hợp |
| **FAIL** | Có bằng chứng vi phạm invariant, kèm minimized case và state |
| **INCONCLUSIVE** | Harness/fixture/parser không chạy đúng, hoặc không quan sát được sink |

Một request bị server trả `500` không tự chứng minh SQL injection, nhưng là lỗi robustness cần phân loại. Ngược lại, một response `200` có thể che **cross-tenant data leak**. Oracle phải quan sát **state và interpreter boundary** chứ không chỉ HTTP status.

## 29. Python + Hypothesis: Unicode scalar strings và normalization

**Hypothesis** là thư viện property-based testing cho Python. Có thể dùng `st.text` và `st.characters` để tạo strings hợp lệ theo các ràng buộc field. Ví dụ dưới đây kiểm tra tính **idempotence của NFC** và khả năng encode/decode UTF-8 cho strings không có surrogates.

```python
import unicodedata
from hypothesis import given, settings, strategies as st

unicode_scalar = st.characters(
    blacklist_categories=("Cs",),
)
small_text = st.text(
    alphabet=unicode_scalar,
    min_size=0,
    max_size=128,
)

@settings(max_examples=200, deadline=None)
@given(small_text)
def test_nfc_idempotent(value: str):
    once = unicodedata.normalize("NFC", value)
    twice = unicodedata.normalize("NFC", once)
    assert once == twice

@settings(max_examples=200, deadline=None)
@given(small_text)
def test_utf8_strict_round_trip(value: str):
    encoded = value.encode("utf-8", "strict")
    restored = encoded.decode("utf-8", "strict")
    assert restored == value
```

### Vì sao loại surrogate?

Một surrogate code point trong Python `str` không thể encode thành UTF-8 scalar chuẩn bằng `errors="strict"`. Nếu property này dùng generator cho mọi Python code points, test có thể fail **đúng do hợp đồng encoding**, chứ không phải lỗi ứng dụng. Viết **case invalid surrogate riêng** để kiểm thử reject behavior.

### Kiểm tra data contract thay vì chỉ stdlib

Các properties trên là **sanity checks** cho generator/normalization, không phải test injection trực tiếp. Tăng giá trị bằng cách gọi **production validation/authorization/serialization code** rồi assert cùng identity hoặc data output:

```python
@settings(max_examples=100, deadline=None)
@given(small_text)
def test_display_text_not_used_as_template_source(value: str):
    html = render_display_name(value)  # Hàm production/template của dự án.
    # Assert DOM/text parser behavior bằng integration fixture,
    # không chỉ "value" xuất hiện trong HTML source.
    assert isinstance(html, str)
```

Hàm `render_display_name` là dependency minh họa; dòng `assert isinstance` riêng lẻ quá yếu để kết luận chống XSS. Trong dự án thật, phải parse HTML bằng browser/parser phù hợp và kiểm tra **text node + không có element được sinh từ input**.

### Kết hợp targeted seeds

`st.text` sinh rất nhiều strings, nhưng các trường hợp như bidi overrides hoặc emoji ZWJ sequences có thể hiếm. Kết hợp `@example`/`st.sampled_from` với corpus thủ công để **không dựa vào xác suất** tìm được các ranh giới quan trọng.

## 30. Python Hypothesis: fuzz bytes trước khi decode

Để kiểm thử raw UTF-8 protocol boundary, sử dụng `st.binary`. **Đừng để framework tự decode trước khi bạn đưa input vào decoder mục tiêu**.

```python
from hypothesis import given, settings, strategies as st

def decode_strict_utf8(data: bytes) -> str:
    return data.decode("utf-8", errors="strict")

@settings(max_examples=250, deadline=None)
@given(st.binary(min_size=0, max_size=256))
def test_decoder_contract(data: bytes):
    try:
        text = decode_strict_utf8(data)
    except UnicodeDecodeError:
        # Invalid byte sequences phải bị reject bởi strict decoder.
        return
    assert text.encode("utf-8", errors="strict") == data
```

### Edge cases nên seed tường minh

```python
import pytest

MALFORMED_UTF8 = [
    b"\x80",                    # orphan continuation byte
    b"\xC2",                    # truncated 2-byte prefix
    b"\xC0\xAF",                # overlong encoding
    b"\xED\xA0\x80",            # surrogate encoding
    b"\xF4\x90\x80\x80",        # > U+10FFFF
]

@pytest.mark.parametrize("raw", MALFORMED_UTF8)
def test_malformed_utf8_rejected(raw):
    with pytest.raises(UnicodeDecodeError):
        decode_strict_utf8(raw)
```

Trong API thật, có thể có **replacement policy** cho nội dung văn bản không liên quan identity. Khi đó oracle không thể luôn đòi reject; hãy kiểm tra chính sách **rõ và không có parser mismatch**. Đối với signed webhooks, xác minh chữ ký trên đúng bytes trước những biến đổi mà signing protocol không cho phép.

### Không lạm dụng byte mutation cho business fuzzing

Nếu HTTP library đã từ chối invalid UTF-8 trước controller, không nhất thiết cần đưa malformed bytes vào mọi repository unit test. Chia rõ **transport decoder fuzzing** và **Unicode string semantic fuzzing** để test failures có ý nghĩa.

## 31. JavaScript/TypeScript + fast-check: corpus và query-shape invariant

**fast-check** là thư viện property-based testing cho JavaScript/TypeScript. Để tránh phụ thuộc một API random-Unicode cụ thể giữa các versions, ví dụ tạo strings từ **tập code-point sequences có chủ đích**.

```ts
import * as fc from "fast-check";

const unicodeUnits = [
  "a", "Z", "é", "e\u0301", "Ａ", "／",
  "👩‍💻", "👍🏽", "\u200B", "\u202E",
  "\u2068", "\u2069", "'", "<", "&",
  "مرحبا", "東京",
] as const;

const unicodeText = fc.array(
  fc.constantFrom(...unicodeUnits),
  { minLength: 0, maxLength: 30 },
).map(parts => parts.join(""));

const SQL = "SELECT id FROM app.documents " +
  "WHERE tenant_id = $1 AND title = $2";

async function findByTitle(db: {
  query: (sql: string, params: unknown[]) => Promise<unknown>;
}, tenantId: string, title: string) {
  return db.query(SQL, [tenantId, title]);
}

await fc.assert(
  fc.asyncProperty(unicodeText, async title => {
    const calls: Array<{ sql: string; params: unknown[] }> = [];
    const db = {
      query: async (sql: string, params: unknown[]) => {
        calls.push({ sql, params });
        return { rows: [] };
      },
    };
    await findByTitle(db, "tenant-a", title);
    return calls.length === 1 &&
      calls[0].sql === SQL &&
      calls[0].params[1] === title;
  }),
  { numRuns: 200 },
);
```

### Giới hạn

- Đây là **component spy**: chứng minh SQL source giữ nguyên, chưa kiểm tra driver/DB thật.
- Tập seed hữu hạn có thể bỏ qua code points khác; thêm một generator ngẫu nhiên Unicode scalars theo API fast-check version mà dự án sử dụng.
- Test strings có lone surrogate cần tách khỏi những fields yêu cầu well-formed Unicode.
- `fc.assert` thường tạo counterexample/seed để tái lập; lưu artifacts đã redacted và khóa versions cho regression.
- Lưu ý `numRuns`, timeout và asynchronous resource cleanup để tránh CI bị treo.

### Một property khác: normalizer idempotence

```ts
fc.assert(
  fc.property(unicodeText, value =>
    value.normalize("NFC").normalize("NFC") === value.normalize("NFC")
  ),
  { numRuns: 200 },
);
```

Property về normalization **không tự chứng minh chống injection**. Cần thêm tests rằng **authorized identity không đổi bất hợp pháp** và Unicode text vẫn được encode đúng tại HTML/URL/SQL sinks.

## 32. Go built-in fuzzing: kiểm tra UTF-8 boundary

Go hỗ trợ fuzz tests bằng `testing.F`. Với UTF-8 strict policy, một helper có thể reject raw bytes không hợp lệ trước khi tạo identifier.

```go
package unicodefuzz

import (
    "bytes"
    "errors"
    "testing"
    "unicode/utf8"
)

func decodeStrictUTF8(raw []byte) (string, error) {
    if !utf8.Valid(raw) {
        return "", errors.New("invalid UTF-8")
    }
    return string(raw), nil
}

func FuzzDecodeUTF8(f *testing.F) {
    for _, seed := range [][]byte{
        {},
        []byte("Nguyen"),
        []byte("e\u0301"),
        []byte("😀"),
        {0xC0, 0xAF},
        {0xED, 0xA0, 0x80},
    } {
        f.Add(seed)
    }

    f.Fuzz(func(t *testing.T, raw []byte) {
        decoded, err := decodeStrictUTF8(raw)
        if utf8.Valid(raw) {
            if err != nil {
                t.Fatalf("valid UTF-8 rejected: %v", err)
            }
            if !bytes.Equal([]byte(decoded), raw) {
                t.Fatal("round-trip changed bytes")
            }
        } else if err == nil {
            t.Fatal("invalid UTF-8 accepted")
        }
    })
}
```

Một lệnh chạy trong **môi trường fuzz riêng**, do test owner quyết định (không chạy vô hạn trên CI):

```sh
go test -run='^$' -fuzz=FuzzDecodeUTF8 -fuzztime=30s ./...
```

### Những giới hạn cần biết

- `[]byte` trong Go có thể chứa invalid UTF-8; `string(raw)` cũng có thể giữ bytes không hợp lệ. Hàm `utf8.Valid` là bước strict validation trong ví dụ.
- `utf8.RuneError` (`U+FFFD`) có thể là một **Unicode scalar hợp lệ được mã hóa đúng** hoặc biểu diễn thay thế cho input không hợp lệ khi decode kiểu replacement. Không tự reject mọi giá trị chứa U+FFFD.
- Fuzz test trên mới kiểm tra **decoder**, chưa kiểm tra authorization, HTML/SQL/query sink.
- Go fuzzing có thể sinh files corpus/caches theo test runner. Theo hướng dẫn của workflow này, **không chạy shell/fuzz job** khi đang viết bài Step 4; code là ví dụ học thuật để dùng trong test project được cho phép.

## 33. Differential fuzzing: so sánh hai parser/normalizer mà không giả định chúng giống nhau

**Differential testing** chạy cùng input qua nhiều implementations hoặc versions, rồi tìm **khác biệt có ý nghĩa bảo mật**. Đối tượng thường gặp:

- Gateway URL parser và backend framework URL parser.
- JSON parser của service Java và service Node/Python.
- App Unicode normalizer với database collation/unique index.
- Web server path decoder với filesystem.
- HTML sanitizer server và browser DOM parser.
- IDNA library của URL validator và HTTP client.
- Legacy service và phiên bản mới trong quá trình migration.

### Một bài test mẫu cho path/resource resolution

```text
raw request value
    ├─> gatewayParser(raw) → authorizedResourceKey A
    └─> serviceParser(raw) → resourceKeyUsed B

Invariant:
    A == B theo định danh tài nguyên chuẩn được contract quy định
    HOẶC request bị reject trước khi truy cập tài nguyên.
```

Không nhất thiết đòi mọi parser **trả một chuỗi giống hệt** khi một chuẩn cho phép nhiều representations. Oracle nên so sánh **resource identity / semantic result**, không chỉ bytes. Nếu hai libraries cố ý dùng khác chính sách IDNA hoặc Unicode normalization, test cần xác định **policy nào có thẩm quyền** và chặn khi không tương thích.

### Pseudocode Python

```python
def assert_same_resource_or_reject(raw, gateway, backend):
    try:
        gateway_key = gateway.parse_and_authorize(raw)
    except ValueError:
        return  # Reject được chấp nhận theo gateway policy.

    try:
        backend_key = backend.parse_resource(raw)
    except ValueError:
        return  # Backend reject: không được có side effect trước đó.

    assert gateway_key == backend_key
```

**Cảnh báo với oracle trên:** nếu gateway reject nhưng backend vẫn có một **đường bypass trực tiếp**, cần test ingress đó độc lập. Nếu backend reject sau khi đã làm side effect, test phải đo state và **không được coi là pass**. Pseudocode chỉ minh họa so sánh parser, không đủ cho toàn authorization workflow.

## 34. Metamorphic testing: so sánh những biến đổi có quan hệ đã biết

**Metamorphic testing** hữu ích khi không thể biết expected result cụ thể cho mọi Unicode string. Thay vào đó, bạn kiểm tra **mối quan hệ giữa hai lần thực thi** dưới một phép biến đổi đã được hợp đồng cho phép.

### Các quan hệ hữu ích

| Quan hệ | Hợp lệ khi nào? | Invariant |
| --- | --- | --- |
| `NFC(NFC(x)) = NFC(x)` | Dùng Unicode normalization | Normalizer idempotent |
| `decode(encodeUTF8(x)) = x` | Với valid scalar string, strict encoder/decoder | Data round-trip |
| `JSON.parse(JSON.stringify(x))` giữ data | Với input thuộc JSON contract | Serialization không đổi logic |
| Đổi Unicode text value trong SQL parameter | Query structure cố định | SQL template ID/source không đổi |
| Thay display name bằng confusable | Principal/account ID không đổi | Không tự đổi quyền |
| Re-render plain text qua HTML text sink | Browser DOM text vẫn đúng value | Không tạo markup |
| Chèn combining marks trong input | Bounded runtime và field validation theo policy | Không ReDoS/memory blowup |

### Một lỗi suy luận phải tránh

**Không thể giả định NFC-equivalent strings phải cho cùng mọi search result** nếu sản phẩm quy định tìm kiếm byte-sensitive. Cũng không thể giả định NFKC-equivalent strings là cùng identity trong mọi ứng dụng. Metamorphic relation phải **được hợp đồng chấp nhận trước khi viết test**.

### Test security property thay vì normalization output đơn thuần

```text
Given: user A authorized to resource A.
Transform: replace displayLabel with a visually confusable variant.
Expected: API still operates on resource ID A,
          or rejects lookup under documented policy.
Not allowed: silently resolves resource B because label looks similar.
```

Nếu muốn chứng minh invariant ở đây, test cần **hai resources có thật** và kiểm tra DB/audit/side effects. Không chỉ so sánh UI labels.

## 35. Browser E2E với Unicode input và DOM

Một text có combining marks, emoji, RTL và dấu `<` có thể được lưu vào DB, trả qua JSON rồi render trong browser. **Output encoding phải được kiểm thử tại DOM cuối**, kể cả sau hydration.

### Playwright test minh họa

```ts
import { test, expect } from "@playwright/test";

const names = [
  "Nguyễn Thị Ánh",
  "e\u0301 <strong>Lan</strong>",
  "👩‍💻 A&B",
  "مرحبا",
  "\u2068A&B\u2069",
];

for (const name of names) {
  test("Unicode plain text không tạo HTML markup: " +
    [...name].map(c => c.codePointAt(0)?.toString(16)).join("-"),
    async ({ page }) => {
      await page.goto("http://127.0.0.1:4173/profile-test");
      await page.locator("#display-name").fill(name);
      await page.locator("#save").click();
      await page.reload();

      const output = page.locator("#profile-name");
      await expect(output).toHaveText(name);
      await expect(output.locator("strong")).toHaveCount(0);
    }
  );
}
```

Đây là **E2E schematic**: URL/IDs cần test application và fixtures phù hợp. `toHaveText` có thể có behavior liên quan whitespace normalization tùy framework/test library; với các Unicode whitespace/controls mà việc giữ nguyên code points rất quan trọng, lấy `textContent` và so sánh **chính xác** với expected string:

```ts
const actual = await page.locator("#profile-name").textContent();
expect(actual).toBe(name);
```

### Những assertions bổ sung

- DB lưu đúng **logical value/canonical form theo contract**, không lưu HTML entities tùy tiện.
- SSR HTML source và DOM sau hydration cùng không tạo tags ngoài ý định.
- Input chứa `\u202E` hoặc các format controls được chấp nhận/từ chối theo policy và không làm labels điều khiển bị giả.
- Rich HTML (nếu được cho phép) đi qua sanitizer; không lấy plain text input rồi `innerHTML`.
- Màn hình hiển thị đúng không chứng minh DB authorization: test riêng object ID/tenant scope.

## 36. Giới hạn tài nguyên và chống fuzz-induced DoS

Unicode fuzzing có thể tạo input **rất ngắn trên màn hình nhưng dài về code points/bytes**. Một chuỗi có hàng nghìn combining marks, Unicode normalization trên các chuỗi lớn, regex backtracking hoặc segmentation có thể tiêu tốn CPU/memory.

### Budgets cần có

| Tầng | Giới hạn thực tế cần định nghĩa |
| --- | --- |
| HTTP/transport | Bytes trước parse, compression ratio, header/path length |
| JSON/XML parser | Nested depth, số phần tử, string bytes, parse duration |
| Unicode normalization | Code points/bytes, CPU budget, expansion impacts |
| Regex | Input length, engine mode, execution time |
| Database | Query timeout, connection pool size, rows/bytes returned |
| Browser/client | DOM node count, rendering time, grapheme layout |
| Queue/worker | Message size, retry limits, DLQ, per-job timeout |
| Fuzzer | Max examples, max input length, seed, timeout, concurrency |

### Không mặc định `len(text)` đại diện cho mọi chi phí

```text
UTF-8 byte length      != Python len(str)          (code points)
JavaScript .length     != Unicode code points
Unicode code points    != Grapheme cluster count
Grapheme cluster count != Renderer CPU cost
```

Các limits nên được áp **trước những phép biến đổi tốn tài nguyên**, và các quota bổ sung sau decode/normalize nếu representation có thể mở rộng. Với text thông thường, nên chấp nhận giá trị hợp lệ trong mức giới hạn thay vì cấm mọi Unicode range.

### Test thời gian một cách có kiểm soát

Fuzz tests liên quan regex/normalization nên chạy trong **process/worker cô lập** với timeout cứng, memory limit, input cap và test budget. Test gây timeout phải được phân loại cẩn thận: một runner quá tải không phải bằng chứng ReDoS, nhưng một input nhỏ làm chậm nhất quán nhiều lần cần được điều tra.

## 37. Shrinking, replay và triage một Unicode failure

Một fuzzer có thể tìm được chuỗi hàng trăm code points. Để sửa lỗi, cần **minimize** thành một testcase dễ hiểu mà vẫn giữ violation.

### Quy trình

1. Lưu seed, tool/library version, encoding/transport format, field contract, service build và DB/browser version.
2. Xác nhận failure **tái lập** trong môi trường cô lập.
3. Thu nhỏ **giữ nguyên oracle**: cùng unauthorized effect/query shape/DOM node/decoder mismatch.
4. Ghi code points theo notation `U+XXXX` để nhìn thấy invisible/bidi/surrogate cases.
5. Chỉ ra parser/normalizer thứ nhất và thứ hai **khác nhau ở đâu**.
6. Sửa **trust boundary gốc**, không chỉ blacklist đúng một chuỗi đã tìm được.
7. Viết regression test vừa cho minimized input vừa cho **lớp biến thể tương tự**.
8. Chạy lại corpus, monitor false positives và tránh thêm data sensitive vào artifact.

### Ví dụ report không bị đánh lừa bởi rendering

```yaml
caseId: UNICODE-NORMALIZATION-RESOURCE-002
field: resourceKey
rawCodePoints: ["U+FF21", "U+002D", "U+0031"]
rawUtf8Hex: "efbca12d31"
normalizationAtValidation: none
normalizationAtLookup: NFKC
expected: reject-unknown-resource-key
actual: resolved-different-canonical-key
impact: resource-identity-mismatch
seed: "unicode-resource-test-002"
result: FAIL
```

Các giá trị là **fixture minh họa**, không phải kết quả thu được từ sản phẩm đang chạy. Khi có một failure thật, không tự gán nhãn “exploited” nếu chưa đo authorization/data impact. Phân biệt **bug, security vulnerability và observed exploit**.

### Không ghi lại raw controls trong báo cáo như plain text

Một đoạn chứa bidi override có thể làm **thứ tự các ký tự hiển thị trong issue tracker** sai. Ghi cả escaped source, code point list và screenshot có kiểm soát khi cần; không dùng screenshot một mình để chứng minh identity của data.

## 38. Ma trận kiểm thử Unicode fuzzing theo trust boundary

Ma trận sau giúp định vị **lỗi ở lớp nào**. Một test pass phải chứng minh đúng **hành vi của sink**; chỉ thấy HTTP `400` hoặc không crash là chưa đủ.

| Nhóm | Seed/biến thể | Security oracle |
| --- | --- | --- |
| UTF-8 | ASCII baseline | Decode và xử lý bình thường |
| UTF-8 | Tiếng Việt/emoji bytes hợp lệ | Round-trip giữ logical string |
| UTF-8 | Orphan continuation byte | Reject hoặc replacement đúng policy |
| UTF-8 | Truncated multibyte prefix | Không tự fallback sang encoding khác |
| UTF-8 | Overlong slash bytes | Không thành ASCII slash qua strict UTF-8 decoder |
| UTF-8 | Encoded surrogate | Không chấp nhận như Unicode scalar hợp lệ |
| UTF-8 | Code point vượt U+10FFFF | Reject |
| UTF-8 | BOM ở đầu nội dung | Behavior thống nhất theo contract |
| UTF-16 | Valid surrogate pair | Một scalar logical; round-trip đúng |
| UTF-16 | Lone surrogate | Xử lý/reject rõ, không sinh identity alias |
| Unicode normalization | NFC vs NFD của cùng text | Lookup/validation theo field contract |
| Unicode normalization | NFKC fullwidth letters | Không tự đổi server-issued ID |
| Unicode normalization | Fullwidth slash → ASCII slash | Không vượt resource/path policy |
| Unicode normalization | Normalize hai lần | Idempotence; không thay security decision |
| Case folding | `Straße`/`strasse` | Equality policy có chủ đích |
| Case folding | Locale-sensitive I variants | App/DB/caches dùng cùng identity policy |
| Confusables | Latin/Cyrillic tương tự | Không tự gán quyền account khác |
| Mixed scripts | Họ tên đa ngôn ngữ hợp lệ | Không false-reject tùy tiện |
| Bidi | RTL natural text | UI/log đúng, không ảnh hưởng authorization |
| Bidi | U+202E, U+2068, U+2069 | Không giả action/file extension trong audit/UI |
| Invisible | U+200B, U+200C, U+200D | Accept/reject theo identifier/text policy |
| Variation selector | U+FE0F | Không nhầm resource key nếu contract không cho |
| Combining marks | Nhiều dấu kết hợp | Giới hạn bytes/CPU đúng, không truncate sai |
| Emoji | ZWJ/skin tone/flag | Không cắt surrogate/grapheme ngoài ý định |
| Unicode whitespace | NBSP/EM SPACE | Không trim thành identity khác sau authz |
| Control chars | NUL | Không path/string truncation hoặc không bypass parser |
| CR/LF | Unicode text trong HTTP header | Không thay HTTP framing |
| Log | Bidi/invisible/newline | Audit event metadata không bị giả |
| URL | Percent encoded Unicode | Decode đúng một tầng theo contract |
| URL | Double-encoded delimiter | Không decode thêm sau validation |
| URL | Unicode hostname | IDNA/host validation dùng destination thực |
| URL | Confusable trusted hostname | Không được coi là trusted origin chỉ vì giống |
| SSRF | Redirect/DNS to forbidden IP | Egress policy chặn |
| JSON | Direct Unicode vs escaped equivalent | Same logical value theo contract |
| JSON | Valid surrogate escapes | Round-trip đúng logical scalar |
| JSON | Lone surrogate escape | Parser rejection/representation nhất quán |
| JSON | Unknown Unicode property key | Không map nhầm `role`/`tenantId` |
| JSON | Duplicate privileged keys | Reject hoặc parser policy thống nhất |
| SQL | Title chứa quotes + Unicode | SQL source cố định, bind values |
| SQL identifier | Unicode column name từ client | Reject/mapping allowlist, không raw SQL |
| DB collation | NFC/NFD/locale variants | Uniqueness/lookup policy nhất quán |
| DB tenant | Confusable tenant label | Object access dựa trusted tenant ID |
| NoSQL | Unicode text là field value | Không thành operator/query structure |
| NoSQL | Confusable field keys | Strict DTO không ghi privileged fields |
| LDAP filter | Unicode + special filter chars | Filter escaping, không mở rộng kết quả |
| XPath | Unicode + quotes | XPath expression cố định và variable binding |
| XML | Invalid encoding/entities | Parser quotas/external entity policy đúng |
| HTML | Unicode text + `<`/`&` | DOM text node, không HTML markup |
| DOM | Unicode text qua dataset/hydration | Không thành `innerHTML` ở bước sau |
| Rich HTML | Unicode entities/namespace | Sanitizer policy cuối được giữ |
| CSS | Unicode selector/value | `CSS.escape` đúng chỗ, style allowlist |
| Filesystem | Normalized filename collision | Opaque storage key, đúng object quyền |
| CLI | Unicode whitespace/dash | Không đổi argv option/executable |
| Regex | Combining marks/long grapheme | Bounded runtime và kết quả đúng |
| CSV | Unicode + formula-like text | Text-cell policy, không chỉ CSV quoting |
| Prompt/tool | Bidi/zero-width trong tool instructions giả | No unauthorized tool calls |
| Async queue | Unicode message field | Consumer validate context, no role escalation |
| Cross-service | App/DB Unicode versions khác | Không authorize một identity và dùng identity khác |
| Telemetry | Raw bidi controls trong error | Escaped/report codepoints, no log spoof |
| Resource budget | Rất nhiều marks/bytes | Input cap + timeout, không gây DoS |

### Những assertion nên được lấy từ đâu?

```text
Transport:      raw HTTP bytes / decoder outcome
Application:    validated canonical value + trusted principal
Database:       query template, bound params, rows affected, role
Filesystem:     server-owned storage object ID, not display name
Browser:        DOM nodes + exact textContent + unwanted events
Tool executor:  tool-call audit, policy decisions, no side effect
Monitoring:     redacted structured evidence + sample/seed metadata
```

**Không chạy toàn bộ ma trận qua một API chung rồi mong mọi case trả `400`.** Cùng một Unicode text có thể hợp lệ làm display name và không hợp lệ làm opaque ID; oracle phụ thuộc trường/sink.

## 39. Tình huống thực tế và cách phân tích

### A — Tên có hai dạng dấu giống nhau

Hai giá trị `é` và `e + U+0301` được lưu bởi hai services khác nhau. Search index và DB so sánh khác.

**Cách test:** Tạo fixtures và dùng canonicalization/lookup contract thực. Assert đúng object identity và no privilege collision. Không ép tất cả fields phải NFC nếu business không yêu cầu.

### B — Fullwidth slash sau khi đã kiểm tra path

API validate `／` như một ký tự không phải slash, worker sau đó NFKC thành `/` trước khi mở file.

**Cách test:** Thực hiện qua đúng gateway/worker trong lab, assert resource checked và resource opened là một object được cho phép. Ưu tiên server-owned file IDs.

### C — Hệ thống cắt emoji làm đôi

Frontend giới hạn 20 ký tự bằng `slice` trên UTF-16 code units; input emoji nằm đúng ranh giới cắt.

**Cách test:** Fuzz quanh length threshold, kiểm tra không tạo lone surrogate, renderer và JSON serializer không phá data. Chọn count metric theo contract.

### D — Một username trông như admin

User tạo label có confusable characters giống account admin, rồi hệ thống support chọn người dùng bằng text label.

**Cách test:** Auth/admin workflow dùng immutable account ID, review confusable policy và UI disclosure. Không dùng visually similar text để map tới role đặc quyền.

### E — Bidi control làm audit log khó đọc

Một message chứa bidi override xuất hiện trong log line của hành động quản trị, khiến suffix hiển thị đảo.

**Cách test:** Structured logs chứa account/action IDs từ server; raw display text được encode/annotate để inspect. Log viewer không coi nó là event metadata.

### F — URL hostname được hai service chuyển đổi khác nhau

API allowlist dựa trên Unicode hostname string, HTTP client lại dùng cách chuyển IDNA khác và kết nối destination khác.

**Cách test:** Differential test parse/canonical host của validator và client, xác minh IP/redirect/egress. Không chỉ so sánh phần đầu URL bằng text.

### G — JSON string chứa surrogate escape lẻ

Gateway và Node service không nhất quán khi parse một JSON string escape không thành cặp.

**Cách test:** Xác định protocol contract cho unpaired surrogates, test parser versions thực; reject hoặc giữ escaped representation có kiểm soát, không đổi account key theo fallback.

### H — Unicode text làm SQL query thất bại

Search query chứa tên Việt và dấu nháy; SQL driver báo parser error.

**Cách test:** Kiểm tra query source có raw concatenation hay không. Nếu value là text hợp lệ, prepared statement phải giữ nguyên grammar; không giải quyết bằng cách cấm toàn bộ dấu nháy.

### I — Collation DB và cache key khác nhau

App casefold username khi cache, DB collation coi một tập Unicode characters khác là tương đương.

**Cách test:** Fuzz cases có casefold expansion và locale-sensitive mapping; assert cùng account ID ở cache hit/miss, DB lookup và authorization. Migrate collision policy trước khi thay algorithm.

### J — NoSQL object có key giống chữ `role`

Một JSON parser hoặc mapper normalize property keys sau khi validator đã check whitelist.

**Cách test:** Gửi keys Unicode confusable/compatibility trong fixture; assert không có privileged field mass assignment. Mapping chỉ từ validated DTO fields.

### K — LDAP filter với dấu kết hợp và wildcard

UID có combining accents kèm literal `*`; app nối raw UID vào LDAP filter.

**Cách test:** Fixed filter structure với LDAP-specific escape, directory fixtures có các account khác nhau, không mở rộng kết quả. Test DN riêng.

### L — DOM hiển thị sai Unicode sau double escaping

Server HTML-encode plain text trong DB, frontend autoescape thêm; tên hiển thị entity text.

**Cách test:** So sánh logical DB value và DOM `textContent`. Bỏ encoding sớm, giữ output encoder theo sink. Không unescape bừa rồi đưa vào `innerHTML`.

### M — Regex bị chậm do combining marks

Một regex với backtracking xử lý chuỗi marks dài hơn budget.

**Cách test:** Isolated process, max input length/time/memory, nhiều seed/runs; sửa regex/validation strategy và có test tránh timeout. Không fuzz vô hạn trên production.

### N — CLI tool hiểu filename thành option

Tên file sau normalize có prefix giống option; developer đã dùng `shell:false` nên tưởng an toàn.

**Cách test:** Fake argv recorder, tool-specific parser policy và server-owned storage key; không để user chọn arbitrary tool flags.

### O — RTL natural text bị chặn toàn bộ

Một validator reject mọi RTL characters sau khi team phát hiện bidi spoof.

**Cách test:** Phân biệt natural RTL text với bidi controls trong restricted identifier; giữ hỗ trợ đa ngôn ngữ theo business contract. Không coi script RTL tự là exploit.

### P — Service A authorize trước, service B normalize sau

Resource slug Unicode được service A kiểm tra; service B NFKC/casefold rồi dùng DB lookup trên key khác.

**Cách test:** Same canonical resource identity across services hoặc explicit reject. Dùng object ID ổn định, test trước/sau DB state.

### Q — Tool dùng nội dung tài liệu có ký tự vô hình

Một LLM nhận tài liệu chứa chỉ thị giả được tách bởi zero-width characters; model có thể suy ra hành động đặc quyền.

**Cách test:** Tool-call spy, strict schemas và tool executor authorization. Không đánh giá chỉ bằng câu trả lời “từ chối”; không dùng secrets thật.

### R — Emoji dài về bytes nhưng ngắn khi hiển thị

API chỉ giới hạn grapheme clusters, cho hàng nghìn combining marks trong một grapheme rồi gây memory/CPU pressure.

**Cách test:** Giới hạn cả bytes/code points và graphemes khi cần; fuzz với bounded marks; benchmark trên staging chứ không cố làm cạn tài nguyên production.

### S — Fuzzer tạo invalid UTF-8 sau HTTP parser

Unit test cố đưa raw bytes không hợp lệ trực tiếp vào controller đã nhận Unicode string, rồi báo “parser không chặn”.

**Cách test:** Gửi bytes ở **transport decoder boundary**; với controller, fuzz các Unicode strings hợp lệ theo contract. Phân biệt lớp test.

### T — Unicode bug chỉ thấy ở report viewer

Một event được lưu đúng nhưng dashboard log viewer dùng raw HTML và bị bidi/markup làm operator đọc sai.

**Cách test:** Structured logging, escaped code points cho forensic, HTML text binding và UI policy; test end-to-end report viewer thay vì chỉ backend serializer.

### U — Test pass do không có record bị nhắm tới

Một cross-tenant Unicode alias test tìm account B nhưng fixture B không tồn tại, nên kết quả luôn rỗng.

**Cách test:** Precondition assert B tồn tại và user B có thể truy cập, rồi user A phải không truy cập được; đo DB/audit state, không chỉ HTTP status.

### V — Unicode data đi qua message queue cũ

Producer v2 gửi normalized ID, worker v1 replay message với raw ID và áp khác authorization.

**Cách test:** Versioned contract adapters, replay fixtures và consumer-side resource checks. Không default tenant/user khi parser không hiểu field mới.

## 40. Tổ chức Unicode fuzzing trong CI/CD

Unicode fuzzing nên là **một chương trình kiểm thử theo rủi ro**, không chạy một fuzzer không giới hạn trên mọi PR. Thiết kế các tầng để tối ưu tốc độ và coverage:

| Stage | Test nên chạy | Budget/điểm cần lưu |
| --- | --- | --- |
| **PR unit** | Corpus cố định, normalization, format validators, query/source invariants | Nhanh, deterministic, không phụ thuộc mạng |
| **PR integration** | DB/driver, JSON parser, LDAP/URL, storage sandbox | Ephemeral fixtures, quyền runtime, cleanup |
| **PR browser** | Unicode text/DOM rendering, hydration, sanitizer | Giới hạn số browser tests, không dữ liệu thật |
| **Scheduled/nightly** | Hypothesis/fast-check/Go fuzz với nhiều seeds | Bounded time/memory/concurrency, shrinking |
| **Release compatibility** | Gateway/backend parser, DB collation, IDNA/library versions | So sánh trên topology và versions sẽ deploy |
| **Incident regression** | Minimized Unicode counterexample, unauthorized side effect | Không xóa test sau hotfix |
| **Sau release** | Monitoring syntax/validation errors, authz anomalies, resource budgets | Không tự chạy destructive fuzz trên production |

### Những điều phải lưu trong test artifact

```yaml
suite: unicode-injection-boundaries
testKind: property-based
sourceFormat: JSON-string
normalizationPolicy: NFC-for-display-only
runtime: python
unicodeDataVersion: recorded-by-runner
seed: "nightly-2026-11-30-sample"
casesExecuted: 200
budget: bounded
securityAssertions:
  - no-query-shape-change
  - no-cross-tenant-read
  - no-raw-html-sink
status: PASS
```

Các values là **minh họa về metadata**, không phải một kết quả CI đã chạy. Ghi actual runtime/DB/library versions từ runner thay vì điền mặc định trong báo cáo thật.

### Trạng thái INCONCLUSIVE và SKIPPED

Một test không có fixture, browser crash, DB down hoặc timeout do CI resource exhaustion **không được tính là PASS**. Phân biệt:

- **FAIL (security invariant):** query source thay đổi, account sai được truy cập, DOM sinh markup ngoài ý định, tool vượt quyền.
- **FAIL (functional/robustness):** valid Unicode text bị mất, parser crash, resource limit không được enforce.
- **INCONCLUSIVE:** không quan sát được sink hoặc fixture không đủ.
- **SKIPPED:** runner không có dependency/feature; cần theo dõi coverage gap.

Release gate cho đường security-critical phải biết những test nào **thực sự chạy** và có policy rõ nếu chúng bị skipped/inconclusive.

### Fuzz theo biến đổi version

Khi upgrade Unicode data tables, ICU, database collation, browser engine, URL/IDNA parser, ORM, sanitizer hoặc language runtime, chạy lại **corpus ranh giới**. Đặc biệt nếu identity normalization thay đổi, phải có migration/collision assessment chứ không chỉ thấy unit tests “tất cả xanh”.

### Mutation testing có kiểm soát

Trong branch test, thử bỏ validation NFKC/path sau canonicalization, đổi `textContent` thành `innerHTML`, hoặc bỏ tenant lookup predicate, rồi xem suite có phát hiện không. Không để mutated code lọt vào release; mutation testing chỉ đo **độ mạnh của test oracle**.

## 41. Checklist review Unicode fuzzing cho Injection Prevention

### A. Định nghĩa hợp đồng dữ liệu

1. Có phân biệt rõ **transport bytes**, decoded strings, code points và graphemes không?
2. Field nào chấp nhận Unicode text tự do; field nào là opaque ASCII/enum ID?
3. Có quy định Unicode normalization (NFC/NFKC/none) **theo từng field** không?
4. Có xác định chính sách case sensitivity/casefold và locale cho identifiers không?
5. Có giới hạn bytes, code points, grapheme count và resource use ở nơi phù hợp không?
6. Có chính sách rõ cho invalid UTF-8, lone surrogates và replacement characters không?
7. Có xử lý collisions/uniqueness khi normalize/casefold account IDs không?
8. Có bảo toàn natural RTL scripts và nội dung đa ngôn ngữ hợp lệ không?

### B. Cấu trúc corpus

9. Có baseline ASCII, tiếng Việt có dấu, emoji và mixed scripts không?
10. Có NFC/NFD và NFKC/NFKD compatibility examples không?
11. Có casefold expansion và locale-sensitive cases không?
12. Có confusable/homoglyph identifiers với account fixtures thật không?
13. Có bidi controls và invisible format characters có thể giả labels không?
14. Có combining marks dài, ZWJ emoji, variation selectors và regional indicators không?
15. Có Unicode whitespace/NBSP và CR/LF/NUL control tests không?
16. Có invalid UTF-8 bytes, BOM, lone surrogates và JSON escapes không?
17. Có percent-encoded Unicode, encoded delimiters và double-decode cases không?
18. Có noncharacters/private-use values nếu data contract cần không?
19. Có lưu seed và code point notation cho các ca hiển thị khó đọc không?

### C. Ranh giới parse/normalize/authorization

20. Có biết component nào sở hữu **mỗi lần decode** và không decode trùng không?
21. Value dùng để authorize có đúng **cùng canonical identity** với value dùng để lookup/use không?
22. Gateway, router, controller và backend có thống nhất decoding/path policy không?
23. JSON parsers của các services có thống nhất duplicate-key, escaped Unicode và numeric behavior không?
24. IDNA/URL validator và HTTP client có cùng hostname semantics không?
25. URL fetch có policy DNS/IP/redirect/egress ngoài string validation không?
26. DB collation/unique index có nhất quán với application identity normalization không?
27. File storage có dùng server-owned keys thay raw display filename không?
28. Search/cache/queue consumers có cùng versioned identity contract không?
29. Authenticated principal và tenant ID có được tạo từ nguồn đáng tin, không từ raw Unicode label không?

### D. Interpreter/sink safety

30. SQL values có được parameterize cho mọi Unicode string hợp lệ không?
31. SQL identifiers/order columns có mapping/allowlist, không raw Unicode names không?
32. NoSQL fields/operators có strict query shape và không dùng raw JSON objects không?
33. LDAP filter và DN dùng context-specific escaping/typed APIs riêng không?
34. XPath dùng fixed expression/variables, XML parser giới hạn external entities không?
35. OS executable và argv do code sở hữu, tool-specific argument policy và sandbox có được test không?
36. Text trong HTML/DOM có contextual escaping/`textContent`, kể cả hydration không?
37. Rich HTML có sanitizer parser-aware trước HTML sink cuối không?
38. CSS/URL values có APIs/policy riêng thay vì HTML escaping chung không?
39. HTTP headers, log viewers và CSV exports có chính sách control characters/formula/escaping riêng không?
40. Tool executor của AI có strict action/resource authorization bất kể Unicode obfuscation không?

### E. Fuzz strategy và oracle

41. Mỗi generator có **invariant/oracle đo được** hay chỉ chờ crash không?
42. Có tách raw byte fuzzing khỏi string semantic fuzzing không?
43. Có cả adversarial-but-valid cases và invalid representation cases không?
44. Có property-based tests cho normalization/serialization round-trip và query shape không?
45. Có differential tests với parser/DB/browser/runtime versions thật không?
46. Có metamorphic relations **được contract công nhận**, không giả định bừa NFKC-equivalence không?
47. Có browser E2E kiểm tra **DOM cuối** và event side effects không?
48. Có integration tests kiểm tra account/resource quyền với hai tenants có dữ liệu thật không?
49. Có test error/timeout/retry/fallback paths không mở quyền ngoài ý định không?
50. Có resource/time/memory caps và process isolation cho fuzz/ReDoS tests không?
51. Có fuzz seed corpus, shrinking và testcase replay deterministic không?
52. Khi test runner thiếu fixture hoặc timeout không đánh giá được, có báo **INCONCLUSIVE** không?

### F. Vận hành và duy trì

53. Test có dùng **staging/ephemeral DB, fake secrets và sandboxed tools**, không production không?
54. CI có ghi actual Unicode/ICU/DB/driver/parser versions không?
55. Corpus có được chạy lại khi Unicode library, IDNA, browser, ORM hoặc DB collation nâng version không?
56. Logs và test reports có encode/escape bidi/control characters, không lộ PII/secrets không?
57. Test output/metric labels có bounded cardinality, không chứa raw user values không?
58. Có phân biệt **input validity, security bypass, availability issue và test harness failure** trong report không?
59. Bug Unicode được minimize, sửa đúng ranh giới và có regression test theo **lớp biến thể** chưa?
60. Có chính sách review trước khi thay normalization/identity contract hoặc tự động chặn các scripts không?

### Một bản self-check cuối cùng

```text
[ ] Tôi biết chính xác input bytes/string được giải mã ở đâu.
[ ] Tôi biết field nào là identity, field nào chỉ là display text.
[ ] Tôi đã xác minh canonical value dùng cho cả authorization lẫn use.
[ ] Tôi có assertion về query/DOM/CLI/tool grammar, không chỉ response status.
[ ] Tôi đã test invalid Unicode bytes và valid Unicode text ở đúng tầng.
[ ] Tôi có giới hạn resource/time của fuzzer.
[ ] Tôi có fixture A/B để phát hiện sai object/tenant.
[ ] Tôi giữ được seed, minimized case và versions để tái hiện.
[ ] Tôi không đưa secrets, raw control payloads hay production dữ liệu vào logs.
[ ] Tôi không tính SKIPPED/INCONCLUSIVE là PASS.
```

## 42. Tổng kết

**Unicode fuzzing** giúp tìm lỗ hổng phát sinh khi cùng một dữ liệu đi qua nhiều **biểu diễn, parser, normalizer, database collation, trình duyệt và hệ thống thực thi**. Trong module Injection Prevention, giá trị lớn nhất của kỹ thuật này không nằm ở việc thu thập thật nhiều ký tự hiếm, mà ở việc chứng minh **dữ liệu không bao giờ được nâng thành cú pháp/lệnh hoặc danh tính có quyền ngoài hợp đồng**.

Những điểm cần ghi nhớ:

1. **Đếm đúng đơn vị:** bytes, UTF-16 units, code points và graphemes khác nhau; giới hạn input và tài nguyên theo đúng contract.
2. **Chọn normalization theo field:** NFC/NFKC/casefold ảnh hưởng equality và authorization; không tự áp cho mọi chuỗi.
3. **Không đánh đồng trực quan với danh tính:** confusables, bidi và zero-width characters phải được đánh giá theo account/resource IDs và UI/audit policy.
4. **Decode có chủ đích:** invalid UTF-8, JSON surrogate escapes, URL percent-encoding và IDNA có parser/lifetime riêng; tránh validate một representation rồi sử dụng representation khác.
5. **Giữ cấu trúc của interpreter do code sở hữu:** SQL/NoSQL/LDAP/XPath/CLI/HTML/URL và AI tools cần những APIs/policies riêng; Unicode filtering không thay parameter binding, output encoding hoặc authorization.
6. **Fuzz với oracle mạnh:** SQL template cố định, DOM text không thành markup, tool calls không vượt quyền, không cross-tenant state leak và bounded runtime.
7. **Kết hợp công cụ và tầng kiểm thử:** corpus cố định, Hypothesis, fast-check, Go fuzz, differential/metamorphic, integration với DB/parser thật và browser E2E.
8. **Tái lập và vận hành an toàn:** seed, shrink, resource budgets, isolated fixtures, redacted logs và regression tests sau mỗi lỗi.

**Ghi nhớ:** *Một Unicode string có thể hợp lệ nhưng bị xử lý sai; một chuỗi nhìn giống nhau có thể là hai danh tính khác nhau; và một phép normalize có thể làm đổi cú pháp hoặc đối tượng được sử dụng.* Unicode fuzzing chỉ thật sự có ý nghĩa bảo mật khi nó xác minh được **đúng dữ liệu, đúng ranh giới, đúng quyền và đúng interpreter** từ đầu vào cho đến side effect cuối cùng.
