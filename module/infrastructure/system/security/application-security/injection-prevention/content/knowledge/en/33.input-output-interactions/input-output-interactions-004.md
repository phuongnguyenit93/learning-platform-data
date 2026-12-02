# Canonicalize trước validate: chuẩn hóa đúng ngữ cảnh để không kiểm tra một giá trị nhưng sử dụng giá trị khác

> **Chương:** Input và output relationship  
> **Bài học:** Canonicalize trước validate  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Bài học liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; phòng vệ bằng validation theo grammar, parameterization, output encoding, kiểm thử và phân tách quyền.

## Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Phân biệt **encoding**, **decoding**, **canonicalization**, **normalization**, **validation**, **authorization** và **output encoding** theo parser/interpreter.
2. Giải thích nguyên tắc **chuẩn hóa về biểu diễn mà sink sẽ thực sự hiểu, rồi validate và sử dụng đúng biểu diễn đó**.
3. Tránh hiểu nhầm “canonicalize trước validate” thành “giải mã vô hạn lần”, “NFKC mọi string” hoặc “mọi input đều phải decode HTML entities”.
4. Xác định các điểm **parser differential** giữa CDN/WAF/proxy/router/framework/service/DB/browser dẫn đến validate trên một giá trị nhưng execute trên giá trị khác.
5. Thiết kế xử lý URL percent encoding, Unicode NFC/NFKC, case folding, IDNA, filesystem paths, symlinks, JSON escape sequences và content encoding.
6. Phân biệt bước **raw-byte/format/resource validation trước decode** với bước **semantic validation sau canonicalization**.
7. Biết khi nào phải **reject** input mơ hồ thay vì cố normalize: encoded separators, invalid percent triplets, invalid UTF-8, multiple encodings, dot segments, NUL/control characters.
8. Hiểu vì sao canonicalization không thay **SQL parameterization**, URL allowlist, path confinement, context-specific output encoding hoặc authentication/authorization.
9. Viết các ví dụ Python, JavaScript/Node.js, Java và kiểm thử hồi quy cho double decoding, Unicode, proxy mismatch, file paths và validation/use consistency.
10. Thiết kế logging, metrics, review checklist và chính sách error handling sao cho không tạo thêm đường injection.

## 1. Canonicalize là gì?

**Canonicalization** là quá trình chọn một biểu diễn chuẩn, nhất quán cho các giá trị **tương đương theo một bộ quy tắc đã định nghĩa**. Ví dụ một hệ thống có thể chọn Unicode NFC cho username hoặc biến URL host về IDNA ASCII để so sánh với một allowlist.

Điểm mấu chốt là cụm **“tương đương theo bộ quy tắc nào”**. Hai chuỗi chỉ là tương đương nếu **domain/protocol/consumer** xác định như vậy.

Ví dụ:

- `é` có thể được biểu diễn bằng code point dựng sẵn hoặc bằng `e` và dấu kết hợp; Unicode NFC có thể đưa hai dạng về cùng biểu diễn.
- URL path có thể chứa percent-encoded octets, nhưng ý nghĩa của `%2F` phụ thuộc quy tắc path segment, reverse proxy và router.
- Filesystem case-insensitive và case-sensitive có thể đối xử khác nhau với `Report.txt` và `report.txt`.
- DNS hostnames không giống HTTP paths, và Unicode domain names cần chính sách IDNA.
- Một database identifier có thể được fold case bởi SQL dialect, nhưng **data values** không có semantics giống SQL identifiers.

**Canonicalization không phải “làm sạch” chung**. Nó là một phép biến đổi **có phạm vi**, để cùng một ý nghĩa có một biểu diễn dùng được cho validation, comparison hoặc caching.

## 2. Câu hỏi bảo mật cốt lõi

Giả sử ứng dụng kiểm tra một chuỗi trước khi thực hiện thao tác:

```text
Input ---------------> Validator
   \                       |
    \                      v
     \---------------> Consumer/Sink
```

Nếu validator nhìn thấy **biểu diễn A**, trong khi consumer sau đó **decode/normalize thành B**, thì quyết định validation có thể không còn đúng đối với nội dung thực sự được sử dụng.

Ví dụ khái niệm:

```text
Request path representation:  reports%2Fprivate
Validation nhìn:            một path segment
Router/consumer giải mã:    reports/private
Consumer hiểu:              hai path segments
```

Đây là **validation/use mismatch**. Hệ thống có thể cấp quyền theo một namespace nhưng sử dụng theo namespace khác.

Chiến lược đúng:

```text
Raw bytes/transport
        |
        v
Bounded, strict protocol parsing
        |
        v
Canonical representation theo contract của consumer
        |
        v
Validation of that representation
        |
        v
Authorization on resolved resource
        |
        v
Use the same approved representation/object
        |
        v
Context-specific output encoding at any next sink
```

**Không được thay A bằng B sau khi đã quyết định allow dựa trên A** nếu transformation có thể thay đổi cấu trúc hay ý nghĩa security-relevant.

## 3. Điều “trước validate” cần hiểu chính xác

Câu khẩu quyết **“canonicalize trước validate”** nói tới **semantic validation của giá trị đã được diễn giải**. Nó **không có nghĩa** mọi check đều phải chờ đến sau decoding.

Thứ tự hữu ích là:

1. **Raw/transport checks:** giới hạn bytes, header/Content-Type, rate/concurrency, framing, compressed size và malformed wire encoding.
2. **Protocol parsing đúng một contract:** xác định UTF-8, percent decoding, JSON/XML/form parsing theo layer được chỉ định; reject lỗi.
3. **Canonicalization có chủ đích:** ví dụ Unicode NFC cho một identifier, IDNA cho hostname, filesystem resolution cho một đường dẫn đã được cho phép.
4. **Semantic validation:** type, schema, allowlist, segment rules, length/range ở representation đã chọn.
5. **Authorization:** principal có quyền tác động đúng resource đã resolve không?
6. **Use:** chuyển **chính giá trị hoặc handle đã được duyệt** đến sink, không parse lại bằng grammar khác.
7. **Output encoding:** khi đưa data vào HTML/JS/URL/CSV/header hoặc một parser khác, dùng protection của context mới.

Một payload có thể cần cả **byte cap trước decoding** và **character count sau Unicode normalization**. Các giới hạn bảo vệ hai nguồn tài nguyên khác nhau.

**Validation sau canonicalization là điều kiện cần cho semantic equality; validation sớm là điều kiện cần cho an toàn tài nguyên và độ tin cậy của parser.**

## 4. So sánh các thuật ngữ thường bị trộn lẫn

| Khái niệm | Input → output | Mục tiêu chính |
|---|---|---|
| **Encode** | String/data → representation trong grammar | Truyền/lưu đúng cú pháp |
| **Decode** | Representation → giá trị | Khôi phục nghĩa theo protocol |
| **Normalize** | Biểu diễn → biến thể chuẩn theo rule | Nhất quán comparison |
| **Canonicalize** | Nhiều biểu diễn → biểu diễn được chọn | Validation/identity/key semantics |
| **Validate** | Value → allow/reject | Xác nhận type, format, policy |
| **Authorize** | Principal + resource/action → permit/deny | Kiểm soát quyền |
| **Sanitize** | Input → representation đã bị loại/sửa theo policy | Tùy sink; có thể làm mất dữ liệu |
| **Output encode** | Data → cú pháp an toàn ở output context | Giữ data không thành syntax |
| **Parameterize** | Query syntax tách khỏi values | Không cho value đổi cấu trúc truy vấn |

Một phép `URL-decode` không đồng nghĩa `HTML-escape`. Một phép Unicode `NFC` không đồng nghĩa `SQL-quote`. Một path `resolve` không thay quyền truy cập đối tượng.

**Đặt tên hàm theo grammar và mục tiêu** như `decodeRouteSegmentOnce`, `normalizeUsernameNfc` hoặc `encodeHtmlAttribute` thay vì `sanitizeInput` quá chung.

## 5. Threat model của bài học

Các nguồn ít tin cậy:

- HTTP request target/path/query/header/body.
- Form-urlencoded hoặc multipart fields.
- JSON/XML/YAML và file import.
- URL/path/filename nằm trong database hoặc message queue.
- Browser DOM, external APIs, partner webhooks.
- Unicode text như username, display name, email domain.
- Metadata dùng trong signed request, caches, routing hoặc authz.
- Content do AI tool/model hoặc người dùng tạo.

Các consumers nhạy cảm:

- Router/gateway/path matcher.
- Filesystem và object storage.
- SQL/NoSQL query builder.
- LDAP/XPath/template engines.
- URL fetcher/redirect handler.
- HTML parser/browser DOM.
- Cookie/HTTP header parsers.
- Authorization/resource lookup.
- Cache key/signature verifier.

Các sai lệch cần tìm:

1. Parser **giải mã thêm một lần** sau validation.
2. Một layer **giữ slash literal** trong khi layer khác xem nó như separator.
3. Unicode/case/normalization khác nhau giữa validator và datastore.
4. Proxy và application xử lý dot segments khác nhau.
5. WAF kiểm raw bytes nhưng app đã decode.
6. Cache key dùng raw URL, backend dùng canonical URL.
7. Authorization theo raw ID, lookup theo normalized ID.
8. Path được kiểm tra rồi symlink bị thay trước khi mở (TOCTOU).

## 6. Dataflow với canonicalization boundary rõ ràng

```mermaid
flowchart TD
  A[Request bytes] --> B{Giới hạn và cú pháp wire hợp lệ?}
  B -- Không --> R[Reject sớm]
  B -- Có --> C[Protocol parser đúng layer]
  C --> D[Canonicalize theo loại dữ liệu]
  D --> E{Semantic allowlist/schema hợp lệ?}
  E -- Không --> R
  E -- Có --> F[Authorize resolved resource]
  F --> G{Có quyền?}
  G -- Không --> R
  G -- Có --> H[Consumer dùng chính approved value hoặc handle]
  H --> I[Output encode theo sink tiếp theo]
```

Đây là **sơ đồ khái niệm**, không bắt buộc mọi application phải có các hàm riêng y hệt. Ví dụ framework router có thể đã decode path trước khi handler chạy; khi đó không nên gọi `decodeURIComponent` thêm lần nữa trong handler.

Mục tiêu là xác định **ai sở hữu từng transformation**, có kiểm thử và không có một decoding/normalization “bí mật” ở phía sau quyết định cấp quyền.

## 7. Raw bytes và Unicode code points không cùng kích thước

Chuỗi trên wire có thể dùng:

- UTF-8 bytes.
- Percent-encoded octets trong URL.
- JSON escape sequences `\uXXXX`.
- Form-urlencoded `+` cho khoảng trắng theo rule tương ứng.
- Multipart headers/filename parameters với charset-specific rules.
- Compression trước hoặc sau transport framing.

Do đó cần biết:

```text
Bytes on wire
   -> decoded UTF-8 text
   -> parsed JSON string
   -> canonical Unicode identifier
   -> business resource ID
```

Một max length 64 **bytes** khác 64 **Unicode scalar values** và khác 64 **grapheme clusters**. Tên người dùng hiển thị có thể dùng ký tự kết hợp; một document ID nội bộ nên có grammar rõ và hạn chế hơn.

Không dùng một hàm `len`/`length` chung rồi suy rằng nó có cùng nghĩa ở Go/Python/JavaScript/SQL. **Đặt giới hạn tại đúng stage và đúng đơn vị**.

## 8. Không tự động decode dữ liệu hai lần

Một chuỗi percent-encoding:

```text
%252F
```

Được decode theo URL percent rules một lượt sẽ trở thành:

```text
%2F
```

Một lượt nữa có thể trở thành ký tự `/`. Điều này **đổi ý nghĩa delimiter** nếu chương trình tưởng mình chỉ nhận một segment.

Nguy cơ:

```text
Gateway kiểm tra raw /files/%252Fsecret
       |
       v
Router decode -> /files/%2Fsecret
       |
       v
Handler decode thêm -> /files//secret
       |
       v
Filesystem / router hiểu theo path segments khác
```

Hành vi thực tế phụ thuộc framework và server; ví dụ chỉ minh họa **bẫy double decoding**.

**Không cố “decode tới khi không thay đổi”**. Với input có nhiều lớp encoding hợp lệ theo business protocol, định nghĩa rõ từng lớp; còn với identifier/path nhạy cảm, thường nên **reject encoded delimiters/percent ambiguity** thay vì mở rộng chúng thành syntax.

## 9. Percent-encoding là byte encoding của URL

Dạng:

```text
%2F -> byte 0x2F -> slash '/'
%25 -> byte 0x25 -> percent '%'
%20 -> byte 0x20 -> space
```

Nó khác với Unicode normalization hoặc HTML entities. Chuỗi `%C3%A9` mô tả hai UTF-8 bytes của ký tự `é` nếu được decode theo UTF-8.

Những điểm cần xác định:

- Input là **raw request target** hay **path parameter đã được framework decode**?
- Percent escapes có phải hợp lệ hai chữ số hex không?
- Charset khi diễn giải decoded bytes?
- Slash/backslash được phép tồn tại trong một parameter không?
- Dữ liệu nào bị split thành segments trước/sau decode?
- Proxy có normalize dot segments hay rewrite URL không?
- Có double-encode/double-decode giữa các layers?
- Query form encoding có biến `+` thành space không?

**Không decode percent-encoding một cách tùy tiện trên mọi string**, ví dụ JSON field `discountCode` chỉ vì nó có ký tự `%`.

## 10. Decode một lượt chưa đủ nếu parser grammar thay đổi

Một developer có thể nghĩ:

```text
validate: /files/<single-segment>
decode_once: %2F becomes /
use: /files/<two-segments>
```

Vấn đề không chỉ “decode bao nhiêu lần” mà còn **có cho phép decoded delimiter thay đổi cấu trúc không**.

Đối với path segment định danh resource, chính sách an toàn thường là:

1. Nêu grammar không cho `/`, `\`, NUL và control characters.
2. Để framework decode theo contract đã biết.
3. Validate **decoded segment** bằng allowlist hẹp, không cho slash.
4. Nếu router/gateway đã gộp segments hoặc parse sai, reject trước resource lookup.
5. Không lại decode hoặc split segment sau validation.
6. Resource được chọn bằng ID, không arbitrary path.

Một số hệ thống có legitimate IDs chứa percent/slash; nếu hỗ trợ, cần thiết kế **opaque ID encoding** có prefix/format và routing contract rõ thay vì dùng path resolution mặc định.

## 11. Một ví dụ URL path thực tế

API:

```text
GET /api/documents/{document_id}
```

Business contract:

```text
document_id: "DOC-" + 1..32 chữ số/ASCII letters/hyphen
No slash, backslash, percent, NUL, dot-segments
```

Nếu nhận:

```text
DOC-42          -> hợp lệ
DOC-0042        -> hợp lệ nếu grammar cho
DOC-42/extra    -> sai: không còn một segment
DOC-%2Fsecret   -> sai sau decode do có slash
DOC-%252Fsecret -> cần reject ambiguity, không decode hai lượt
../DOC-42       -> sai grammar, không phải document ID
```

Không dùng `path.join(uploadRoot, document_id)` để quyết định tài liệu; database lookup cần **authenticated principal + ID + tenant scope**, rồi storage key do server quản lý.

**Một ID hẹp giảm nhu cầu “canonicalize” phức tạp**. Khi dữ liệu chỉ là ASCII identifier, việc chấp nhận Unicode escapes/path syntax thường không mang lợi ích nghiệp vụ.

## 12. Python: xử lý raw URL component với percent decoding nghiêm ngặt

Ví dụ này chỉ dành cho trường hợp ứng dụng **thực sự nhận raw percent-encoded component** — không chạy trên Flask/FastAPI path param đã được decode:

```python
import re
from urllib.parse import unquote_to_bytes

RAW_COMPONENT = re.compile(r"^(?:[A-Za-z0-9._~-]|%[0-9A-Fa-f]{2})+$")
DOC_ID = re.compile(r"^DOC-[A-Za-z0-9-]{1,32}$")

class InvalidDocumentId(ValueError):
    pass

def decode_raw_doc_id_component(raw: str) -> str:
    if len(raw) > 192 or not RAW_COMPONENT.fullmatch(raw):
        raise InvalidDocumentId("Invalid raw URL component")

    decoded_bytes = unquote_to_bytes(raw)

    try:
        value = decoded_bytes.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise InvalidDocumentId("Invalid UTF-8") from exc

    # Validate the representation that lookup will use.
    if not DOC_ID.fullmatch(value):
        raise InvalidDocumentId("Invalid document ID")

    # No second URL decode after this boundary.
    return value
```

Ý nghĩa:

- `RAW_COMPONENT` rejects stray `%`/malformed percent escapes.
- `unquote_to_bytes` trả **bytes**, sau đó UTF-8 decode strict tránh replacement ambiguities.
- `DOC_ID` xác nhận decoded value đúng grammar.
- Encoded slash/backslash/percent không được nhận làm ID vì không khớp `DOC_ID`.
- Caller phải dùng **kết quả trả về** cho lookup, không quay lại raw string.
- Nếu proxy/router đã decode component, hàm này không còn phù hợp; cần đặt logic ở boundary khác.

**Kiểm tra string chưa phải authorization.** Sau đó truy vấn tài liệu theo user/tenant đã xác thực.

## 13. Không dùng unquote mặc định ở sai tầng

Trong Python, một số tiện ích percent decoding có thể thay malformed UTF-8 bằng replacement characters theo default error policy. Ví dụ:

```python
from urllib.parse import unquote

# Ví dụ minh họa API có error behavior cần hiểu:
value = unquote(raw_component)
```

Khi một consumer quyết định identity/path dựa trên output, việc **thay dữ liệu invalid bằng U+FFFD** có thể tạo collisions hoặc mismatch với phía khác reject invalid bytes.

Khuyến nghị:

- Với identifiers, dùng strict decoding hoặc thư viện router có strict contract.
- Reject malformed percent escapes trước decode nếu framework không làm.
- Không áp `unquote` lên giá trị đã là decoded path/query.
- Không gọi `unquote` lặp cho đến khi không còn `%`.
- Ghi rõ query parameter theo `application/x-www-form-urlencoded` có ngữ nghĩa `+` khác raw path segment.
- Không mix raw request target, normalized path và framework route parameter mà không biết representation.

Với mục tiêu an toàn, **reject input mơ hồ** thường dễ chứng minh hơn cố suy ý định người gửi.

## 14. Query string và form-urlencoded: dấu + không luôn giống nhau

Trong `application/x-www-form-urlencoded`, dấu `+` thường biểu diễn khoảng trắng. Trong URL path hoặc một URI component khác, dấu `+` có thể là ký tự literal.

Ví dụ:

```text
?search=C%2B%2B  -> "C++" theo form/query decoding
?search=C++      -> có thể thành "C  " theo form decoding
```

Một số code sai:

```javascript
// Không dùng decodeURIComponent để thay toàn bộ
// form-urlencoded parser trong mọi trường hợp.
const value = decodeURIComponent(rawQueryValue);
```

Với query đã được framework parse, **không decode thêm**. Nếu cần phân biệt literal `+` và khoảng trắng theo protocol, dùng parser chuẩn tương ứng (`URLSearchParams` cho URL query semantics trong JS).

Phòng vệ không phải “cấm dấu cộng” trong mọi ô tìm kiếm; đó là **nhất quán encoder/decoder ở nguồn và đích**.

## 15. JavaScript/Node: URLSearchParams và path segment

Với input text cần **tạo URL**:

```javascript
const query = new URLSearchParams({
  search: "C++",
  locale: "vi"
});

const url = "/api/search?" + query.toString();
```

Đây là **output encoding cho URL query**, không phải validation URL destination.

Với path segment đã có document ID hợp lệ:

```javascript
const documentId = "DOC-42";
const path = "/api/documents/" + encodeURIComponent(documentId);
```

Nhưng nếu `documentId` có `/` và ứng dụng **không cho phép slash theo ID grammar**, encode `/` thành `%2F` **không làm ID hợp lệ**. Phải validate business ID trước.

Trong Express handler, `req.params.documentId` thường đã được router xử lý theo phiên bản/framework; không gọi `decodeURIComponent(req.params.documentId)` mặc định. Một số query APIs tự giải mã `%` và `+` theo rules của chúng. Hãy test framework/gateway thực thay vì đoán.

## 16. Proxy/router/application: mỗi bên có thể nhìn URL khác nhau

Một đường request đi qua:

```text
Browser -> CDN/WAF -> Reverse proxy -> Router -> Controller
```

Các layer có thể:

- Decode hoặc giữ encoded slash.
- Chuẩn hóa dot segments.
- Gộp repeated slashes.
- Rewrite path prefix.
- Xử lý backslash như slash hoặc giữ literal.
- Chấp nhận/reject invalid percent encoding khác nhau.
- Case-fold URL host nhưng không path.
- Áp routing/authorization trên path ở các stage khác nhau.

Ví dụ có thể xảy ra:

```text
WAF kiểm raw path = /public/%252e%252e/admin
Proxy decode một lần
Framework decode thêm lần
Router hoặc app chuyển thành dot-segments
```

Không cần một payload chạy thật để hiểu nguy cơ: **nếu hai tầng có khác biệt grammar, validation tại một tầng có thể không bảo vệ sink ở tầng khác**.

Bảo vệ:

1. Định nghĩa một **canonical routing contract** ở edge.
2. Reject ambiguous encodings/separators.
3. Dùng cùng semantics cho cache/auth/router.
4. Không để ứng dụng tự decode route parameter lần hai.
5. Kiểm thử end-to-end với CDN/proxy/router versions cụ thể.
6. Correlate raw-target và canonical-target trong logs an toàn, tránh log injection.
7. Áp authorization sau khi resource được resolve, không dựa duy nhất vào prefix raw path.

## 17. Canonicalization không phải “decode càng nhiều càng tốt”

Một lời khuyên cũ đôi khi được hiểu sai:

> “Decode tất cả encodings trước khi kiểm tra.”

Vấn đề: **“tất cả” không có định nghĩa chung**. Một string có thể chứa `%25`, `&amp;`, `\u003c`, Base64 text hoặc các từ trông như escape trong ngữ cảnh khác. Nếu cứ decode tuần tự, hệ thống có thể biến data hợp lệ thành syntax ở sink không liên quan.

Phương pháp:

- Chọn **grammar của input field** trước.
- Xác định **layer được phép decode**.
- Reject invalid/ambiguous representations ở layer đó.
- Canonicalize theo domain equivalence được định nghĩa.
- Validate canonical value.
- Không đưa value qua decoder khác sau quyết định authz; nếu sink mới có parser khác, dùng **output encoder đúng context**.
- Nếu một định dạng nhiều lớp là nghiệp vụ hợp lệ, mô tả từng bước trong protocol và giới hạn depth/bytes cho mỗi bước.

**More decoding ≠ more security.** An toàn đến từ **nhất quán giữa validator và consumer**.

## 18. Unicode: cùng vẻ ngoài, khác code points

Ví dụ chữ `é` có thể là:

```text
U+00E9                LATIN SMALL LETTER E WITH ACUTE
U+0065 + U+0301       e + COMBINING ACUTE ACCENT
```

Hai chuỗi có thể trông tương tự nhưng byte representation khác nhau. Nếu signup tạo account theo một dạng còn login/uniqueness lookup theo dạng khác, có thể xuất hiện trùng username, policy confusion hoặc account collision.

Tuy nhiên không phải mọi cặp ký tự trông giống nhau đều **tương đương Unicode**. Ví dụ các chữ trong nhiều bảng chữ cái có hình dạng tương tự có thể là các ký tự khác nhau hợp lệ.

**Unicode normalization không phải bộ phát hiện tất cả homoglyphs/confusables.** Với security identifiers, phải kết hợp naming policy, confusable handling, risk review và business identity rules khi cần.

## 19. NFC, NFD, NFKC, NFKD: khác mục đích

Unicode cung cấp các normalization forms:

| Form | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| **NFC** | Canonical composition | Phù hợp nhiều văn bản/identifier khi muốn representation chuẩn |
| **NFD** | Canonical decomposition | Dùng khi hệ thống cần dạng phân rã có chủ đích |
| **NFKC** | Compatibility decomposition rồi composition | Có thể **gộp các ký tự có ý nghĩa khác nhau** |
| **NFKD** | Compatibility decomposition | Có thể thay đổi hình thái/ký tự biểu diễn đáng kể |

NFKC có thể biến một số compatibility characters thành ASCII-like forms. Điều này hữu ích cho **một số domain-specific identifiers** nhưng có thể gây **collisions** hoặc mất thông tin khi áp vào tên hiển thị, tài liệu, mật khẩu hay nội dung đa ngôn ngữ.

**Không dùng `NFKC` như một sanitizer mặc định cho mọi input.** Chọn form dựa trên nhu cầu nghiệp vụ, ký tự được phép và cách storage/auth systems so sánh.

## 20. Python: Unicode NFC trước validation identifier

Ví dụ một username nội bộ được phép dùng chữ, số, dấu gạch dưới và được lưu/collate nhất quán; **đây là minh họa**, không phải chính sách tên người dùng áp dụng mọi quốc gia:

```python
import unicodedata

MAX_RAW_CHARS = 128
MAX_CANON_CHARS = 40

def canonical_username(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("Username must be text")
    if not (1 <= len(raw) <= MAX_RAW_CHARS):
        raise ValueError("Raw length invalid")

    canonical = unicodedata.normalize("NFC", raw)

    if not (1 <= len(canonical) <= MAX_CANON_CHARS):
        raise ValueError("Length invalid")
    if any(ord(ch) < 0x20 for ch in canonical):
        raise ValueError("Control characters not allowed")
    if not all(ch.isalnum() or ch == "_" for ch in canonical):
        raise ValueError("Characters not allowed")

    return canonical
```

Chú ý:

- `str.isalnum()` bao gồm nhiều Unicode letters/numbers, không phải ASCII-only allowlist.
- Nó có thể cho phép những ký tự cần phân tích confusables theo identity threat model; mã này chỉ minh họa **NFC + validation + use same output**.
- Dùng `canonical` từ hàm này cho **uniqueness lookup và lưu trữ**, không dùng raw cho bước sau.
- Đảm bảo DB collation và uniqueness constraints có cùng identity semantics; có thể cần canonical identity key riêng.
- Không tự `casefold()` nếu username có policy case-sensitive.
- Passwords, signed bytes và text hiển thị có quy tắc khác; không tái dùng hàm tùy tiện.

## 21. JavaScript: String.normalize và validation

```javascript
function normalizeLabelNfc(input) {
  if (typeof input !== "string") {
    throw new TypeError("Expected string");
  }

  const normalized = input.normalize("NFC");

  if ([...normalized].length > 100) {
    throw new RangeError("Label too long");
  }

  if (/[\u0000-\u001F\u007F]/u.test(normalized)) {
    throw new Error("Control characters not allowed");
  }

  return normalized;
}
```

Regex dùng các Unicode escapes trực tiếp trong JavaScript regex literal để chặn U+0000–U+001F và U+007F. Đây là policy cho **nhãn hiển thị**; security identifiers có thể cần grammar hẹp hơn và phải kiểm thử riêng trên runtime được triển khai.

Ngoài ra:

- JavaScript `string.length` là UTF-16 code units.
- `[...string].length` gần hơn số code points, không phải grapheme clusters.
- Không tự `normalize("NFKC")` để “chống XSS”; DOM output encoding vẫn bắt buộc.
- Nếu dùng label làm path/URL/SQL identifier, phải dùng **policy riêng của sink**.

## 22. Java: Normalizer và Pattern cho identifier

Trong Java:

```java
import java.text.Normalizer;
import java.util.regex.Pattern;

public final class UserKey {
    private static final Pattern ASCII_ID =
        Pattern.compile("[A-Za-z0-9_]{1,40}");

    public static String canonicalize(String input) {
        if (input == null || input.length() > 128) {
            throw new IllegalArgumentException(
                "Invalid raw ID"
            );
        }

        String normalized = Normalizer.normalize(
            input, Normalizer.Form.NFC
        );

        if (!ASCII_ID.matcher(normalized).matches()) {
            throw new IllegalArgumentException(
                "Invalid canonical ID"
            );
        }

        return normalized;
    }
}
```

Ví dụ này **cố ý chỉ nhận ASCII ID**, nên NFC không có tác dụng với ID hợp lệ cuối. Điều đó hoàn toàn hợp lý: canonicalization phải tuân business grammar, không phải được thêm vào để cho phép mọi Unicode input.

Nếu sản phẩm dùng Unicode usernames, cần thiết kế policy tương ứng thay vì chỉ đổi regex sang `.*`. Nếu áp `toLowerCase()`/`casefold`, cần định nghĩa locale và cơ chế DB key uniqueness rõ ràng.

## 23. Case folding và uniqueness: tránh collision

Các phép chuyển chữ thường không đồng nhất:

- ASCII lowercasing đơn giản.
- Unicode lowercasing.
- Unicode casefolding cho caseless matching.
- Locale-sensitive rules (ví dụ một số trường hợp chữ I).
- Database collation/unique index behavior.

Một flow không nhất quán:

```text
Signup uses raw username
    |
    v
DB allows "User" and "user" as separate accounts
    |
    v
Login lowercases input
    |
    v
Collision hoặc sai account
```

Nếu identifier được thiết kế case-insensitive:

1. Chọn một **canonical identity key algorithm** và version rõ ràng.
2. Áp nó trước uniqueness lookup/create.
3. Dùng cùng key cho login/authz/caching.
4. Đặt unique constraint/index theo key đó.
5. Bảo toàn original display form riêng nếu nghiệp vụ cần.
6. Có migration strategy cho records cũ có collisions.
7. Không áp quy tắc đó lên passwords hoặc cryptographic tokens.

**Canonicalization có thể tạo collisions, nên cần kiểm soát uniqueness và chính sách giải quyết xung đột**, không chỉ gọi `lower()`.

## 24. Không normalize mật khẩu tùy tiện

Password là một trường hợp nhạy cảm. Nếu signup hash raw UTF-8 bytes, nhưng login lại áp NFC/NFKC trước hash, người dùng có thể không đăng nhập được hoặc tạo khác biệt bảo mật.

Các hệ thống xác thực có thể chọn chính sách chuẩn hóa rõ theo protocol/standard mà họ hỗ trợ, nhưng không được:

- Tự thêm `trim()` cho passwords.
- Tự lower-case passwords.
- Tự NFKC hóa passwords vì “phòng injection”.
- Normalize sau khi hashing rồi mong hai phía giống nhau.
- Áp nhiều quy tắc giữa mobile/web/backend không thống nhất.
- Ghi password raw vào logs để debug mismatch.

**Password processing cần contract chính xác và nhất quán**; SQL injection được ngăn bằng binding khi truy vấn account, không bằng việc thay đổi chuỗi password.

## 25. Email address: domain và local part có quy tắc khác nhau

Một địa chỉ email trông như:

```text
User.Name@ExAmPlE.COM
```

Domain part thường có semantics không phân biệt chữ hoa/thường theo DNS, nhưng **local part** có quy tắc khác và provider-specific behavior. Không nên tùy tiện lower-case toàn bộ địa chỉ rồi coi là canonical identity toàn cầu.

Phòng vệ:

- Parse email theo thư viện/contract phù hợp.
- Domain dùng IDNA/case policy đã xác định.
- Local part giữ semantics theo quy trình xác minh email của sản phẩm.
- Có verified ownership flow; format hợp lệ không chứng minh người dùng sở hữu inbox.
- Đặt length/Unicode/control character checks theo phần tương ứng.
- Nếu hệ thống dùng email làm login identifier, định nghĩa normalization/uniqueness cụ thể và migration.
- Không dùng email đã normalize làm SQL query syntax; parameter binding vẫn cần.

**Canonicalize trước validate** không có nghĩa “đổi mọi email thành lower-case, trim và bỏ dots” — các shortcut provider-specific có thể gây account collision.

## 26. IDNA: hostname Unicode và DNS comparison

Hostnames có thể dùng Unicode labels trong một số URL/domain contexts. So sánh với một hostname allowlist cần chuẩn hóa theo **quy tắc DNS/IDNA phù hợp**.

Ví dụ khái niệm:

```text
Unicode host label
       |
       v
IDNA processing (specified profile)
       |
       v
ASCII/punycode hostname
       |
       v
Lowercase/canonical hostname comparison
       |
       v
Allowed host policy
```

Các điểm khó:

- IDNA2008 và UTS #46 mapping profiles khác nhau ở một số ký tự.
- Trailing dot có thể có ý nghĩa FQDN; cần chính sách cụ thể.
- Unicode dot-like separators có thể được xử lý theo IDNA mapping profiles.
- Homograph/confusable hosts không biến mất chỉ nhờ punycode.
- Port, scheme, credentials, IPv6 literals, IPv4 weird forms và redirect targets là policy **ngoài hostname**.
- Một chuỗi hiển thị giống allowed domain không chứng minh cùng origin.

**Không so sánh raw Unicode host với ASCII allowlist bằng substring**, đặc biệt không dùng `host.endsWith("trusted.com")` đơn thuần (có thể match `eviltrusted.com`). Dùng exact hostname hoặc subdomain-boundary check nếu policy cho phép subdomains.

## 27. URL parsing: origin không phải một chuỗi tùy ý

Một ứng dụng thực hiện redirect hoặc remote fetch có thể nhận:

```text
https://service.example.test/path
```

Cần parse bằng URL parser chuẩn, rồi đưa các thành phần đã canonicalize/typed vào policy:

- Scheme.
- Hostname (IDNA/ASCII, case).
- Effective port.
- Path, query, fragment.
- Credentials/userinfo.
- Trailing dots.
- Percent escapes.
- IPv4/IPv6 literal forms.
- Redirect targets và DNS resolution khi fetch thật.

Một sai lầm:

```javascript
// Không an toàn nếu host chỉ cần chứa chuỗi:
if (urlText.includes("example.test")) {
  fetch(urlText);
}
```

Điều này không quyết định URL có thực sự tới allowed origin.

Dùng **URL object + exact origin/host/port policy**, nhưng với SSRF còn cần kiểm tra DNS/IP và redirects trước khi kết nối.

## 28. JavaScript URL object: parse trước khi so sánh origin

Một policy chỉ cho URL thuộc đúng HTTPS origin:

```javascript
const ALLOWED_ORIGIN = "https://media.example.test";

function parseAllowedUrl(candidate) {
  if (typeof candidate !== "string" ||
      candidate.length > 2048) {
    throw new Error("Invalid URL");
  }

  const url = new URL(candidate);

  if (url.protocol !== "https:" ||
      url.origin !== ALLOWED_ORIGIN ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("Unapproved URL");
  }

  return url;
}
```

Điểm tốt:

- So sánh `url.origin` là so sánh **scheme + host + effective port** theo semantics của parser.
- Không dùng substring hoặc raw string prefix.
- Chặn embedded userinfo.
- URL trả về là **đối tượng đã được kiểm tra**, dùng cho nơi cần URL thay vì raw input.

Giới hạn:

- `URL` dùng WHATWG URL parser; request routing/reverse proxy có thể có semantics khác.
- Với network fetch, **origin allowlist chưa ngăn được DNS rebinding, IP/private network access hoặc redirect chains**.
- Nếu policy chỉ cho một path prefix, phải kiểm tra **canonical path segments** và encoded separators/dot segments; không chỉ `pathname.startsWith`.
- Tránh biến `url.toString()` thành nguồn tin cậy cho mọi context; trong HTML attribute vẫn dùng attribute serializer.
- Nếu domain cho phép subdomains, dùng boundary check với dấu `.` hoặc exact match, không suffix tùy tiện.

## 29. Python urlsplit/urlparse: điều gì vẫn phải kiểm tra?

Một ví dụ kiểm tra **URL redirect tới host có policy cố định** (không phải fetcher chống mọi SSRF):

```python
from urllib.parse import urlsplit

ALLOWED_HOST = "media.example.test"

def parse_redirect_url(candidate: str):
    if not isinstance(candidate, str) or len(candidate) > 2048:
        raise ValueError("Invalid URL")

    parts = urlsplit(candidate)

    if parts.scheme != "https":
        raise ValueError("Only HTTPS allowed")
    if parts.username is not None or parts.password is not None:
        raise ValueError("Credentials not allowed")
    if parts.hostname != ALLOWED_HOST:
        raise ValueError("Host not allowed")
    if parts.port not in (None, 443):
        raise ValueError("Port not allowed")

    return parts
```

**Đây là ví dụ tối thiểu**, và cần bổ sung:

- Strict raw-input/control-character rejection; `urlsplit` ở một số Python versions có normalization/stripping một số controls.
- URL must be absolute và host/authority đầy đủ.
- Hostname IDNA profile/canonicalization phù hợp nếu hỗ trợ Unicode domains.
- IPv4/IPv6 special forms nếu scope cho IP literals.
- Chính sách path/redirect tương ứng với nghiệp vụ.
- Nếu fetch thật: DNS/IP allowlist, private-address restrictions, resolver-to-connection consistency và check mọi redirect hop.
- Không nhận candidate đã được URL-decoded/HTML-decoded nhiều lần tùy ý.

**URL parser là nơi lấy cấu trúc, không tự là policy engine**. Chuỗi đã parse phải được kiểm tra theo capability mà URL sẽ được dùng.

## 30. SSRF: DNS và redirect là các tầng canonicalization mới

Một host string đã được accept vẫn có thể trỏ tới IP không được phép hoặc đổi IP theo thời gian.

```text
URL parse
   |
   v
Host/scheme/port allowlist
   |
   v
DNS resolution to addresses
   |
   v
Network IP policy
   |
   v
Connect to approved destination
   |
   v
Follow redirect? -> repeat checks for new URL/IP
```

Cần xử lý:

- IPv4 private/loopback/link-local, IPv6 loopback/ULA/link-local và các address ranges nhạy cảm theo môi trường.
- IPv4-mapped IPv6, IPv6 zone identifiers và textual aliases khi parser hỗ trợ.
- DNS responses nhiều IPs và DNS rebinding.
- URL redirects giữa origins hoặc chuyển từ HTTPS sang HTTP.
- Request headers/credentials tự chuyển tiếp qua redirects.
- Proxy environment variables và outbound network egress policy.
- DNS/IP check dùng **chính địa chỉ sẽ kết nối**, tránh check-host-then-resolve-again.
- Container/cloud metadata endpoints và network namespaces.

**Không giải quyết SSRF chỉ bằng `toLowerCase(host)` hay `url.origin`.** Canonicalization URL là một phần; **network destination authorization** là lớp tiếp theo.

## 31. Dot segments trong URL path

URL paths có các dạng:

```text
/public/./readme
/public/a/../readme
/public/%2e%2e/admin
```

Tùy URL parser/router/proxy, dot segments có thể bị normalize trước hoặc sau percent decoding, hoặc bị reject.

Với router có route protected:

```text
/admin/*
```

không nên ủy quyền dựa vào raw prefix:

```javascript
// Anti-pattern:
if (!req.originalUrl.startsWith("/admin")) {
  allowGuest();
}
```

vì `originalUrl` và route resolution có thể khác parser semantics; ngoài ra query suffix hay method/path rewriting có thể ảnh hưởng.

Cách tốt hơn:

1. Để router sở hữu path parsing.
2. Tạo middleware authorization dựa trên **route handler/resource/action thực sự đã match**, không raw URI prefix.
3. Reject ambiguous encoded dots/slashes nếu product không cần.
4. Giữ raw-target để audit theo policy, nhưng không coi raw-target là authority cho quyền.
5. Test end-to-end qua proxy/router hiện dùng.

## 32. Filesystem path canonicalization: vấn đề khác URL

Một filesystem path:

```text
/var/app/templates/report.html
```

không phải URL path:

```text
https://example.test/files/report.html
```

Khác biệt:

- Filesystem separators khác giữa POSIX và Windows.
- Relative/absolute paths gắn với working directory và root.
- Symlinks, mount points và junctions có thể thay object thực được mở.
- Case sensitivity có thể khác theo filesystem/volume.
- Windows drive letters/UNC paths có grammar riêng.
- File names có thể chứa Unicode normalization variants.
- Một URL path component được percent-decode thành `/` có thể thay số segments trước khi map ra filesystem.

**Không đem URL decoder áp lên filesystem path** chỉ vì input có `%2F`. Ngược lại, `path.normalize` không phải URL canonicalization.

## 33. Path traversal: normalize rồi kiểm tra containment

Một thiết kế **không tốt**:

```python
from pathlib import Path

ROOT = Path("/srv/public")

def get_file_unsafe(user_path):
    if ".." in user_path:
        raise ValueError("Traversal")
    return (ROOT / user_path).read_bytes()
```

Chỉ tìm chuỗi `..` có thể bỏ sót platform-specific behavior, symlinks và nhiều cấu trúc path khác; có thể đồng thời reject filename hợp lệ chứa hai dấu chấm.

Giải pháp tốt hơn cho trường hợp ứng dụng **bắt buộc** nhận relative path:

1. Validate input path grammar/schema theo contract.
2. Reject absolute paths và unsupported separators/prefixes.
3. Resolve/canonicalize theo filesystem semantics.
4. Check containment bằng API so sánh **path components**, không string prefix.
5. Xác định policy về symlink, file types và race/TOCTOU.
6. Authorize chính resource/object được chọn.
7. Ưu tiên mở file bằng handle-relative APIs khi có attacker có thể sửa filesystem.

**Tốt nhất vẫn là nhận resource ID**, map ID sang storage key/path server-owned, thay vì nhận arbitrary path từ user.

## 34. Python Path.resolve và containment: ví dụ có giới hạn

Trong một hệ thống chỉ mở những file **đã tồn tại**, với template/storage root do server quản lý:

```python
from pathlib import Path

ROOT = Path("/srv/app/public-docs").resolve(strict=True)

class ForbiddenPath(ValueError):
    pass

def locate_public_file(user_relative: str) -> Path:
    if not isinstance(user_relative, str):
        raise ForbiddenPath("Invalid path type")

    if not (1 <= len(user_relative) <= 240):
        raise ForbiddenPath("Invalid path length")

    relative = Path(user_relative)

    if relative.is_absolute():
        raise ForbiddenPath("Absolute paths not allowed")

    target = (ROOT / relative).resolve(strict=True)

    try:
        target.relative_to(ROOT)
    except ValueError as exc:
        raise ForbiddenPath("Outside allowed root") from exc

    if not target.is_file():
        raise ForbiddenPath("Not a regular file")

    return target
```

**Giới hạn an ninh quan trọng:**

- Code này giả định môi trường POSIX hoặc đã có platform path policy tương ứng.
- `resolve(strict=True)` xử lý tồn tại/symlinks tại **thời điểm check**, nhưng **không chống TOCTOU** khi đối tượng bị sửa trước `open()`.
- `relative_to` kiểm tra quan hệ **các path components**, không phải string prefix.
- Nếu user có quyền ghi vào root/subdirs/symlinks, phải dùng atomic/handle-relative opening hoặc tách trusted directory để tránh race.
- `target.is_file()` lại là một bước check riêng và có thể race.
- Không có authorization theo user/tenant ở ví dụ; nó chỉ minh họa path containment.
- Trên Windows cần xét drive, UNC, device paths, reserved names và separators.
- Việc cho user truyền các segments phức tạp có thể không cần nếu product dùng resource ID.

**Không nói `Path.resolve()` làm việc mở file hoàn toàn an toàn trong thư mục có thể bị kẻ tấn công thay đổi.**

## 35. Symlink và TOCTOU: dùng cùng resource đã kiểm tra

Tình huống:

```text
t0:  /srv/docs/report -> /srv/docs/allowed.txt
     validator resolve + containment PASS

t1:  attacker thay symlink (nếu có quyền)

t2:  application open("/srv/docs/report")
     file thực có thể khác với cái đã check
```

Đây là **time-of-check/time-of-use race**.

Phòng vệ mạnh hơn phụ thuộc OS/filesystem:

- Không cho user có quyền thay symlink/files trong template roots.
- Dùng file descriptors/dirfd và handle-relative operations.
- Trên Linux, cân nhắc `openat2` với resolution flags như `RESOLVE_BENEATH` hoặc `RESOLVE_IN_ROOT` kết hợp chính sách symlink khi phù hợp; phải kiểm tra kernel/API semantics.
- Dùng `O_NOFOLLOW`/`openat` theo yêu cầu cụ thể; `O_NOFOLLOW` đơn lẻ không bảo đảm mọi intermediate symlinks đều bị xử lý đúng.
- Làm việc với **open file handle đã được chấp thuận** thay vì validate một path rồi mở lại bằng string.
- Tách upload namespace khỏi trusted templates/config.
- Dùng least-privilege OS user/permissions và sandboxing.

**Canonicalization là điều kiện cần cho containment checks, nhưng file identity và race prevention là bước riêng.**

## 36. Windows paths: đừng áp quy tắc POSIX máy móc

Những cấu trúc đặc thù Windows:

```text
C:\data\reports\file.txt
\\server\share\file.txt
C:relative-to-drive
name.txt:alternate_stream
\\?\C:\data\...
```

Cần review:

- Drive-relative vs absolute.
- UNC shares.
- Backslash separators.
- Reserved device names trong một số API/path contexts.
- Trailing dots/spaces và normalization của Windows APIs/filesystems.
- Alternate Data Streams khi sink hỗ trợ.
- Case sensitivity theo directory/volume.
- Junctions/reparse points và symlink behavior.
- Filename normalization/Unicode.

`pathlib.Path` dùng semantics của **OS đang chạy**. Nếu bạn validate path cho một Windows server nhưng test trên Linux, một raw string có `\` có thể được xử lý khác.

**Mã validate cross-platform cần tests trên platform thực** hoặc giới hạn format thành một portable resource ID không chứa separators.

## 37. Archive extraction: path normalization phải ở trong chính extractor

ZIP/TAR entries có names như:

```text
docs/report.txt
../outside.txt
/absolute/path
nested/../../outside.txt
```

Một extractor có thể xử lý Windows/POSIX separators khác nhau. Không nên:

```text
Validate tên ZIP entry dưới dạng raw text
     |
     v
Extraction library tự normalize/resolve khác
     |
     v
Write file ngoài root
```

Phòng vệ:

- Reject absolute paths, dot segments và unsupported separators sau khi parse entry grammar.
- Canonicalize destination và kiểm tra containment bằng filesystem semantics.
- Không cho symlinks/hardlinks tự tùy ý trỏ ra ngoài.
- Giới hạn số files, bytes giải nén và tổng size; chặn archive bombs.
- Không overwrite cấu hình hoặc files có quyền.
- Dùng extractor API hỗ trợ safe paths và kiểm thử hành vi của chính library.
- Có OS-level sandbox/permissions, file-handle defenses khi cần.

**Path traversal và decompression resource exhaustion là hai risks độc lập; cần cùng kiểm soát.**

## 38. File uploads: original filename chỉ nên là metadata

Một file upload có thể mang:

```text
originalFilename = "../../templates/admin.html"
```

Ngay cả khi hệ thống normalize filename, **không dùng nó làm đường dẫn lưu trữ hoặc template lookup**.

Thiết kế:

```text
Upload bytes
     |
     v
Server generates object ID/key
     |
     v
Store under approved storage namespace
     |
     v
Original filename saved as display metadata
     |
     v
Filename output encoded by context:
  HTML text / Content-Disposition / logs
```

Cần bảo vệ:

- Storage path không đến từ raw filename.
- Display name có type/length/control-character policy.
- Extension/MIME không quyết định quyền thực thi hoặc nội dung tin cậy.
- Download dùng document ID và authorization.
- `Content-Disposition` dùng header serializer chuyên dụng.
- HTML filename display dùng HTML text encoding, không `innerHTML`.

**Canonicalize filename không làm nó thành template source, OS command hoặc file path đáng tin.**

## 39. Canonicalization và tên tài nguyên trong database

Một request có identifier `username`, `email`, `tenantKey` hoặc `orderNumber`. Nếu application normalize trước lookup nhưng DB unique index so sánh khác, có thể sinh:

- Account/tenant collisions.
- Duplicate resources có vẻ cùng tên.
- Login/authorization trỏ nhầm object.
- Cache key không nhất quán.
- Quy tắc định danh khác nhau giữa services.
- Security policy hoạt động khác giữa write và read paths.

Giải pháp:

1. Định nghĩa **canonical identity key** ở domain level.
2. Dùng nó đồng nhất cho create, lookup, update, auth, cache và audit.
3. Đặt uniqueness constraint tương thích với key.
4. Giữ display name gốc nếu sản phẩm cần, tách khỏi identity key.
5. Version/migrate algorithm thay vì silently đổi trong production.
6. Test collision và legacy records.
7. Không dùng canonicalization để né **SQL parameter binding** hoặc **row-level authorization**.

**Validate identity format, canonicalize theo policy, rồi authorize actual database resource** — không authorize raw text và dùng canonical text khác.

## 40. SQL injection không chữa bằng normalize input

Một developer cố ngăn SQL injection bằng:

```text
trim(input)
lowercase(input)
replace("'","")
normalize_unicode(input)
```

Đây không phải cơ chế tách data khỏi SQL syntax. Nó có thể làm mất nội dung hợp lệ, không chặn tất cả SQL grammar và gặp bypass ở các encodings/collations khác nhau.

Phòng vệ đúng:

```python
cursor.execute(
    "SELECT id FROM users WHERE canonical_username = %s",
    (canonical_username,)
)
```

Giả định DB-API driver dùng placeholder `%s`; phải theo placeholder syntax của driver thực tế. Query data luôn đi qua **bind parameter**, không string concatenation.

Nếu người dùng chọn **sort column**, phải dùng server-owned allowlist of identifier fragments; parameterizing values không có nghĩa SQL identifier cũng bind được.

**Canonicalization phục vụ identity matching; parameterization phục vụ grammar isolation.** Hai việc độc lập.

## 41. NoSQL query objects: canonicalization không cho phép operator keys

Ví dụ client gửi:

```json
{
  "filter": {
    "status": "open"
  }
}
```

Rủi ro xảy ra nếu application cho phép raw nested structure trở thành NoSQL query:

```javascript
// Anti-pattern:
collection.find(req.body.filter);
```

Một value được normalize Unicode không làm query object an toàn nếu keys hoặc operators vẫn do caller tự quyết.

Giải pháp:

- Strict JSON schema cho typed DSL như `status` enum, `minPrice` number.
- Reject unexpected nested keys/`$` operators.
- Build database query structure **phía server**, không raw pass-through.
- Authorize tenant/resource scope.
- Limit query complexity/result size.
- Ghi audit khi cần.

**Canonicalize before validate** không thay schema validation của **cấu trúc JSON**, nhất là khi object keys có semantics như lệnh truy vấn.

## 42. HTML entity decoding: chỉ có nghĩa trong HTML parser

Ví dụ:

```text
&lt;div&gt;
```

Trong HTML text context, browser có thể hiển thị `<div>`. Trong JSON string hoặc HTTP header, `&lt;` chỉ là các ký tự thông thường trừ khi một layer thực sự thực hiện HTML entity decoding.

Không nên có một hàm:

```python
# Anti-pattern nếu áp cho mọi API string:
cleaned = html.unescape(user_input)
```

rồi validate và đưa vào SQL/file path/URL, vì ứng dụng vừa thêm một transformation **không thuộc protocol**.

Với HTML:

- Nếu có source HTML/rich content hợp lệ, dùng HTML sanitizer theo allowlist và DOM parser phù hợp.
- Với plain text, giữ nguyên data và **output encode** khi render.
- Với JSON response, JSON serialize; không cần HTML entity decode toàn bộ strings.
- Nếu client sẽ đặt text vào `innerHTML`, đó là sink sai cho plain text; dùng `textContent`.

**Chỉ decode HTML entities khi đang xử lý một HTML representation theo contract**, không coi entity decoding là input validation.

## 43. XSS: input canonicalization và output encoding là hai lớp

Một chuỗi có thể được đưa qua:

```text
HTTP body JSON
  -> JSON parser converts \u003c to <
  -> schema validation sees string
  -> DB saves text
  -> HTML template renders text
  -> browser HTML parser
```

Nếu user text chứa ký tự `<`, việc JSON parser giải mã là hành vi bình thường của JSON grammar. Điều đó **không làm string nguy hiểm tại thời điểm lưu trữ**.

Rủi ro phát sinh nếu HTML renderer chèn text vào HTML source mà không encode đúng context.

Ví dụ:

```javascript
labelElement.textContent = userText; // Text, không HTML

// Tránh với plain untrusted text:
labelElement.innerHTML = userText;
```

**Không dùng một danh sách từ khóa XSS ở input để thay output encoding.** Những ký tự có thể an toàn trong một context nhưng thành syntax ở context khác.

## 44. JSON \uXXXX là escape của JSON, không phải Unicode normalization

Ví dụ JSON source:

```json
{"title":"\u003csection\u003e"}
```

Sau `JSON.parse`, giá trị `title` có ký tự `<`, `>` tương ứng. JSON parser thực hiện decoding theo grammar; đó không phải hành vi “XSS bypass” tự thân.

Nếu code:

```javascript
const parsed = JSON.parse(jsonText);
const title = parsed.title;
```

thì `title` cần semantic validation theo field rules. Nếu output vào HTML, cần HTML encoding hoặc `textContent`.

**Đừng chạy thêm một lớp parser giả cho các chuỗi `\uXXXX` khi chúng chỉ là data đã decode**, và đừng parse strings tùy ý thành JavaScript source.

Mọi việc “normalize trước validate” phải diễn ra **theo parser format thực**, không tìm chuỗi escape syntax trong mọi field rồi chuyển đổi như thể chúng là code.

## 45. Base64, compression và nested encodings

Một API có thể có trường:

```json
{
  "attachmentBase64": "..."
}
```

Nếu contract yêu cầu Base64, có thêm một boundary:

```text
JSON text bytes
  -> JSON parse
  -> Base64 lexical validation
  -> Base64 decode
  -> decoded bytes size/magic/policy
  -> file parser / isolated storage
```

Cần:

- Max body bytes và max Base64 text length **trước decode**.
- Base64 syntax/variant/padding policy.
- Max decoded bytes **sau decode**.
- File content parser limits/sandbox nếu content không tin cậy.
- Không cho raw bytes trở thành template/source/command.
- Nếu còn compression, max decompressed bytes.
- Output encoding riêng nếu dữ liệu được hiển thị.

**Hợp lệ về Base64 không chứng minh an toàn của decoded content**. Canonicalization và validation lặp theo từng **explicit format layer**, không theo heuristics đoán encoding.

## 46. Canonicalization và hệ thống có chữ ký số/MAC

Một lỗi nguy hiểm là thay đổi bytes **sau khi xác minh signature** nhưng **trước khi thực hiện action**, hoặc verify trên representation khác với representation business sử dụng.

Ví dụ:

```text
Client sends signed request bytes
         |
         v
Verifier checks MAC over RAW bytes
         |
         v
Application unexpectedly normalizes body/URL
         |
         v
Business action uses changed meaning
```

Không có quy tắc chung “luôn normalize trước signature”. Phải làm đúng **chữ ký của protocol thực**:

- Nếu protocol ký raw payload bytes, verify raw bytes nguyên vẹn.
- Nếu protocol ký **canonical request** (ví dụ method/path/query/headers được chuẩn hóa theo thuật toán đặc thù), canonicalize **đúng thuật toán ký** trước verification.
- Sau verification, không diễn giải lại request theo semantics khác với nội dung đã được ký/cấp quyền.
- Giữ method, path, headers, body và encoding metadata đúng scope của signature.
- Reject ambiguous representations mà verifier/consumer bất đồng.
- Kiểm soát clocks/nonces/idempotency/replay theo protocol.
- Không tự canonicalize tùy ý bằng `lowercase`, sort JSON keys hoặc strip whitespace khi protocol không quy định.

**Signature verification phải bảo vệ đúng message semantics được sử dụng**, không chỉ một chuỗi bytes được bỏ qua sau khi verify.

## 47. Cache keys và canonical request routing

Một CDN/cache và backend có thể tạo key từ các dạng khác nhau:

```text
Cache key = raw request URL
Backend route = decoded / normalized URL
```

Nếu cache phân biệt hai raw URLs nhưng backend coi chúng là cùng resource, có thể có duplicate cache entries hoặc cache bypass. Nếu cache gộp hai URLs nhưng backend phân quyền/diễn giải khác nhau, có thể xảy ra **cache poisoning / cross-user data exposure**, tùy cấu hình.

Phòng vệ:

1. Xác định canonical request key chính sách.
2. Đồng nhất normalized path/query giữa cache và origin.
3. Tách cache keys theo authorization/tenant khi response private.
4. Không cache response nhạy cảm dưới một key công khai.
5. Reject ambiguous encodings và duplicate query parameter semantics khi cần.
6. Test varied encodings/cases/port/path changes end-to-end.
7. Có header Vary/key policy theo nguồn dữ liệu.
8. Không tin normalized URL string là authorization cho user.

**Cache canonicalization là security boundary khi cache chứa nội dung có quyền khác nhau.**

## 48. Duplicate query parameters và parser mismatch

Một URL có thể chứa:

```text
?role=user&role=admin
```

Framework A có thể lấy giá trị đầu, B giá trị cuối, C tạo array. Nếu gateway authorize theo A nhưng backend hành động theo B, đó là **HTTP parameter pollution / interpretation mismatch**.

Không giải quyết bằng Unicode normalization hoặc percent decoding nhiều lượt.

Thay vào đó:

- Định nghĩa field nào được phép lặp.
- Reject duplicates cho **security-critical scalar parameters** (user/role/tenant/action).
- Dùng parser/query API có semantics rõ.
- Đảm bảo gateway/backend cùng contract.
- Nếu có arrays, validate từng phần tử và tổng size.
- Không xây cache key khác với backend parameter interpretation.
- Test cả percent-encoded key names (ví dụ raw names khác nhau nhưng decode trùng).

**Canonicalize tên tham số theo grammar query trước khi kiểm tra duplicate/allowlist**, nhưng reject malformed/ambiguous syntax sớm và không decode lại sau khi quyết định.

## 49. HTTP headers: canonicalization và duplicate names

HTTP header names phần lớn không phân biệt ASCII case, nhưng raw header parsing, duplicate field combination và proxy transformations có semantics riêng.

Ví dụ:

```text
X-Client-Role: viewer
x-client-role: admin
```

Nếu một hệ thống tin header client để xác định quyền, đây là sai về **trust boundary** ngay cả trước vấn đề canonicalization.

Phòng vệ:

- Quyền đến từ authentication/session/verified identity, không arbitrary forwarded headers.
- Nếu tin `X-Forwarded-For` hoặc auth headers từ proxy, chỉ tin khi nhận từ **trusted proxy** và strip/overwrite header từ Internet.
- Header names phải được parse theo HTTP library, không ad hoc case-sensitive map.
- Duplicate/combined header semantics theo RFC và field-specific policy.
- Reject control characters/CRLF trong values.
- Khi xuất response headers, dùng structured header APIs, không raw concatenation.
- Khi ký HTTP messages, canonicalization theo **signature profile** chính thức.

**Header case normalization không biến một header do user tự đặt thành nguồn tin cậy.**

## 50. Case-sensitive content và identifiers

Không phải mọi field đều nên thay đổi case:

| Loại | Gợi ý policy |
|---|---|
| Internal ASCII document ID | Exact grammar; có thể case-sensitive |
| URL scheme/host | Case-insensitive theo URL/DNS rules |
| URL path | Có thể case-sensitive; tùy backend/server |
| Email domain | Domain case semantics theo DNS/IDNA |
| Email local part | Không lower-case toàn cầu tùy ý |
| Username | Tùy identity policy và DB uniqueness |
| Password | Không tự lower-case hoặc trim |
| Cryptographic token | Thông thường exact bytes/string |
| Object storage key | Semantics theo provider và namespace |
| SQL quoted identifier | Theo SQL dialect/case rules |
| Display name/title | Bảo toàn nguyên bản khi cần |

**Một bước `toLowerCase()` chung có thể gây lỗi cấp quyền hoặc mất dữ liệu**. Chọn canonicalization theo field type và documented business contract.

## 51. Không tự loại mọi khoảng trắng, dấu câu và dấu chấm

Các thao tác:

```text
trim all strings
remove all dots
collapse slashes
lowercase everything
strip non-ASCII
replace backslashes
```

không phải một chính sách bảo mật chung.

Ví dụ:

- Khoảng trắng có thể là một phần hợp lệ của password hoặc display name.
- Dấu chấm có ý nghĩa trong filename, email và domain.
- Dấu slash là separator ở URL path nhưng có thể là data trong một text field.
- Backslash là Windows path separator và JSON escape introducer ở những ngữ cảnh khác.
- Non-ASCII letters là dữ liệu hợp lệ của tiếng Việt và nhiều ngôn ngữ.
- Nhiều URL normalization rules có thể làm thay đổi route/resource semantics.

Nếu nghiệp vụ muốn trim/normalize một field, mô tả rõ **nó được phép biến đổi điều gì** và test cả dữ liệu thông thường/Unicode/edge cases.

## 52. Canonicalize rồi dùng lại raw input: lỗi rất phổ biến

Một anti-pattern:

```python
canonical = canonical_username(raw)
validate_user_key(canonical)

# Sai: lookup bằng giá trị raw khác biểu diễn đã validate.
account = repository.find_by_username(raw)
```

Giải pháp:

```python
canonical = canonical_username(raw)
validate_user_key(canonical)

account = repository.find_by_username(canonical)
```

Vẫn còn yêu cầu:

- Database lookup phải sử dụng cùng identity-key semantics.
- Authorization áp trên **account resolved**, không chỉ user string.
- Nếu canonicalization tạo collision, phải có uniqueness policy.
- Nếu application store/display raw form riêng, không dùng nó cho identity lookup.
- Không parse/normalize lại sau check ở downstream layer.

**Validation chỉ có nghĩa khi consumer dùng cùng canonical representation hoặc cùng resolved object mà validation đã dựa vào**.

## 53. Normalize ở một service, dùng raw ở service khác

Trong hệ thống nhiều service:

```text
Gateway validates canonical query
          |
          v
Message queue stores raw request
          |
          v
Worker decodes differently
          |
          v
Database query uses new semantics
```

Một sự kiện đã qua gateway không tự đáng tin với worker nếu:

- Worker nhận được bản raw không phải canonical.
- Gateway validate string nhưng worker dùng object nested khác.
- Schema/normalization version khác.
- External producers có thể gửi thẳng queue.
- Data đã lưu từ thời điểm cũ được đọc bởi code mới.
- Một service dùng NFKC còn service khác dùng NFC.
- Worker re-decodes percent escapes, HTML entities hoặc Base64 ngoài protocol.

Phòng vệ:

1. Event có typed schema/version và provenance.
2. Producer gửi **canonical business fields** tách khỏi raw metadata cần audit.
3. Consumer validate lại tại trust boundary và dùng đúng representation.
4. Không lấy quyết định quyền từ untrusted event claims.
5. Sync/migrate normalization policies.
6. Regression tests cho gateway→queue→worker→sink.
7. Không mutate hay parse lại raw fields sau authorization.

**Second-order injection có thể xảy ra khi dữ liệu lưu trữ được đưa vào interpreter mới với quy tắc khác thời điểm ingest.**

## 54. Output encoding phải theo sink, kể cả khi input đã canonicalize

Một username đã qua Unicode NFC, type validation và authorization có thể vẫn chứa ký tự có ý nghĩa với HTML hoặc JavaScript.

```text
Input username
     |
     v
NFC + username policy
     |
     v
DB parameterized lookup
     |
     v
Username value
     |
     +--> HTML text       -> HTML text encoding
     +--> HTML attribute  -> HTML attribute encoding
     +--> JSON response   -> JSON serialization
     +--> URL component   -> URL component encoding
     +--> Audit log       -> structured logging
```

**Không được nói:** “Input đã được normalize nên khi output không cần encode.” Hai cơ chế xử lý hai ranh giới khác nhau.

Ví dụ template:

```jinja2
<p>Tên đăng nhập: {{ username }}</p>
```

với autoescape đúng ngữ cảnh HTML text giúp giữ username là text. Nếu output vào `href`, còn cần kiểm tra URL destination/route policy và attribute encoding. Nếu output vào `<script>`, phải tính tới HTML parser trước JavaScript/JSON parser.

**Canonicalization thuộc về ý nghĩa và danh tính của input; output encoding thuộc về parser ở phía nhận.**

## 55. Canonicalization và template injection/SSTI

Một template engine biên dịch **template source** và render **context data**. Một chuỗi đã normalize Unicode vẫn không được phép trở thành template source tùy ý.

Sai hướng:

```python
# Anti-pattern nếu template_source do user/DB user-editable cung cấp.
template_source = "Hello " + user_text
template = jinja_env.from_string(template_source)
output = template.render()
```

Cách tốt hơn:

```python
# source là hằng do application kiểm soát:
template = jinja_env.from_string("Hello {{ name }}")
output = template.render(name=user_text)
```

Ở đây `user_text` vẫn là data trong context. Với template HTML, environment autoescape cần được cấu hình theo output format.

**NFC không ngăn SSTI**; **data/source separation** mới là phòng vệ gốc. Tương tự, URL decode trước validate không bảo vệ nếu dữ liệu được nối thành SQL/LDAP/XPath expression source.

## 56. Command-line arguments: normalizing string không chặn option injection

Một application gọi CLI để xử lý file:

```text
command /usr/bin/tool [flags] [operand]
```

Nếu user có thể ảnh hưởng `operand` và operand bắt đầu bằng `-`, một CLI có thể hiểu nó là option. Unicode normalization hoặc `path.resolve` không tự khắc phục **argument injection**.

Phòng vệ:

- Không dùng shell string concatenation cho untrusted values.
- Dùng fixed executable + argument array.
- Có operand-specific allowlist/resource ID.
- Nếu CLI hỗ trợ, dùng `--` để kết thúc options; cần xác minh semantics của tool cụ thể.
- Không cho arbitrary flags do user tạo.
- Áp OS permissions, bounded outputs/timeouts.
- Nếu chuyển path, xử lý filesystem confinement riêng.

Ví dụ Python:

```python
import subprocess

subprocess.run(
    ["/usr/bin/tool", "--", approved_file_path],
    check=True,
    timeout=10
)
```

`approved_file_path` phải được tạo/authorize bằng policy trước đó, không chỉ là raw path đã `normalize`. `/usr/bin/tool` là tên minh họa; không giả định mọi CLI hỗ trợ `--` hoặc option behavior giống nhau.

## 57. LDAP/XPath query values: dùng builder/binding thích hợp

Một input tên nhóm có thể chứa dấu ngoặc, dấu sao, slash hoặc quote. Unicode canonicalization không làm chuỗi đó tự an toàn trong các query grammars.

- Với LDAP filters, dùng escaping theo RFC/LDAP filter value grammar hoặc API builder phù hợp.
- Với XPath/XQuery, dùng variable binding hoặc query APIs hỗ trợ parameters/typed expressions.
- Nếu identifier/name dùng để chọn query structure, dùng **allowlist** thay vì truyền raw field làm expression.
- Check authorization sau khi query resolve resource.
- Không tái dùng JSON/HTML escaping cho LDAP/XPath.
- Không tự thiết kế “lọc các dấu đặc biệt” làm giải pháp toàn bộ.

**Canonicalization quyết định chuỗi có cùng ý nghĩa theo field policy; query binding quyết định chuỗi có được diễn giải như cú pháp hay chỉ là dữ liệu.**

## 58. CRLF và header injection: không unescape tùy ý

Một field tên file dùng cho download header:

```text
Content-Disposition: attachment; filename*=...
```

Nếu code decode percent escapes hoặc `\r\n` tại tầng không phù hợp rồi nối raw string vào HTTP header, có thể gây header/response splitting hoặc log injection tùy server.

Cách tốt hơn:

- Original filename là metadata không có quyền định nghĩa headers.
- Chặn control characters và đặt giới hạn length theo filename policy.
- Dùng framework header serializer, hỗ trợ Unicode `filename*` đúng RFC/contract.
- Không gọi URL/HTML decoder nhiều lượt trên filename.
- Dùng resource ID để chọn file cần tải.
- Áp MIME, `Content-Disposition` và CORS/cache policy phù hợp.
- Log fields bằng structured serializer, không raw newline-bearing string.

**Header encoding, URL percent encoding và Unicode normalization không thay cho nhau.**

## 59. Canonical input key trong audit và observability

Khi điều tra parser mismatch, đôi khi cần biết cả:

- Representation mà edge thực nhận.
- Representation sau router parsing.
- Canonical identity key dùng cho DB lookup.
- Quyết định validation/authorization.
- Resource ID thực được resolve.
- Code/config version cho normalization policy.

Nhưng đừng log toàn bộ raw input mà không giới hạn. Một audit event có thể có:

```json
{
  "requestId": "opaque-server-id",
  "routeId": "document.detail",
  "decodePolicyVersion": "v2",
  "canonicalId": "DOC-42",
  "decision": "allow",
  "resourceType": "document",
  "source": "server-validated"
}
```

Với giá trị nhạy cảm, dùng token/hash/scoped ID theo policy. Đừng biến raw URL/filename thành metric label không giới hạn.

**Mục tiêu của logging là chứng minh các parser stages đã diễn giải nhất quán**, không tạo kho chứa input không tin cậy có thể gây log injection/PII exposure.

## 60. Một số invariants có thể kiểm thử

Một thiết kế canonicalization tốt có thể đặt những tính chất:

1. **Idempotence (nếu thuật toán định nghĩa):** `C(C(x)) = C(x)` cho canonical values hợp lệ.
2. **Equivalence:** Nếu domain nói hai biểu diễn tương đương, canonical keys của chúng bằng nhau.
3. **No unsafe widening:** Input không hợp lệ về grammar không được silently biến thành một resource khác có quyền cao.
4. **Round-trip contract:** Encoder/decoder theo cùng protocol bảo toàn giá trị.
5. **Validation/use consistency:** Consumer dùng canonical value/handle đã được validate.
6. **Authorization consistency:** Hai dạng cùng canonical resource có cùng kết quả quyền.
7. **Resource bound:** Canonicalization không tạo unbounded CPU/RAM/bytes.
8. **Stable versioning:** Thuật toán thay đổi có migration cho identity/cache/signatures.
9. **Error semantics:** Invalid wire encoding được reject, không thành replacement/collision ngoài policy.
10. **No later reinterpretation:** Không có parser phụ tạo ý nghĩa mới sau authorization.

**Không phải mọi phép decode đều idempotent**. Ví dụ percent decoding không đáp ứng `D(D(x))=D(x)` với nhiều chuỗi; đó chính là lý do không “decode đến khi ổn định”.

## 61. Test case bảng tổng hợp theo ngữ cảnh

| Input hoặc tình huống | Boundary | Kỳ vọng |
|---|---|---|
| `DOC-42` | Route ID | Accept theo grammar |
| `DOC-42/extra` | Route/segment | Reject vì không còn một ID |
| `DOC-%2Fsecret` | Percent + ID | Reject sau decode |
| `DOC-%252Fsecret` | Double-decode trap | Không decode thêm rồi tạo slash |
| `%ZZ` | Raw percent grammar | Reject malformed escape |
| Invalid UTF-8 bytes | Charset decode | Reject strict |
| `C%2B%2B` trong query | Form decoding | Thành `C++` |
| `C++` trong form query | Form decoding | Theo contract thành `C  ` |
| Composed/decomposed `é` | Unicode NFC | Cùng canonical key nếu domain cho |
| Compatibility character | Unicode NFKC | Không tự gộp ngoài policy |
| Mixed-case hostname | URL/DNS | So sánh canonical hostname/origin |
| Domain suffix lookalike | Host allowlist | Reject nếu không đúng boundary |
| URL chứa userinfo | Redirect/fetch | Reject nếu policy không cho |
| Redirect sang IP private | SSRF | Reject ở network destination |
| `../` trong file path | FS containment | Reject ngoài root |
| Symlink đổi sau check | TOCTOU | Handle-based protection/deny |
| Windows UNC/ADS | Platform path policy | Không lọt vào POSIX-only validator |
| Original filename có slash | Upload metadata | Không quyết định storage key |
| JSON string chứa `\u003c` | JSON parser | Decode thành data, không thành HTML source |
| HTML text chứa `&lt;` | HTML parser | Không dùng HTML unescape ngoài protocol |
| Duplicate query keys | Gateway/backend | Reject hoặc thống nhất semantics |
| Raw header có CRLF | HTTP header policy | Reject; không nối raw |
| Signature over raw bytes | Crypto verifier | Verify đúng raw bytes/protocol, không normalize tùy ý |
| Input chứa SQL metacharacters | DB query | Bind như value, không nối syntax |
| Input là template syntax text | Template render | Bind như data, không compile |
| Queue record đã normalize v1 | Worker v2 | Version/migration/validation nhất quán |

**Bảng test cần gắn với đúng parser/library/platform đang chạy**, không thể thay integration tests bằng việc chỉ đánh giá một chuỗi text.

## 62. Python pytest: kiểm tra raw URL component

Với `decode_raw_doc_id_component` từ phần 12:

```python
import pytest

@pytest.mark.parametrize("raw,expected", [
    ("DOC-42", "DOC-42"),
    ("DOC-%34%32", "DOC-42")
])
def test_raw_component_accepts_valid_ids(raw, expected):
    assert decode_raw_doc_id_component(raw) == expected

@pytest.mark.parametrize("raw", [
    "",
    "DOC-42/extra",
    "DOC-%2Fsecret",
    "DOC-%5Csecret",
    "DOC-%252Fsecret",
    "DOC-%00",
    "DOC-%ZZ",
    "%2e%2e/DOC-42",
    "DOC-%C3%28",
    "DOC-42?",
    "DOC-42#fragment"
])
def test_raw_component_rejects_ambiguous_ids(raw):
    with pytest.raises(InvalidDocumentId):
        decode_raw_doc_id_component(raw)
```

Tất cả fixtures là **text nhỏ, vô hại** và không cần truy cập file/network.

Chú ý:

- Trường hợp `DOC-%34%32` được chấp nhận vì sau một lượt percent decoding thành `DOC-42`, đúng grammar.
- Nếu business muốn **canonical wire representation** nghiêm hơn, có thể reject ngay cả encoded ASCII characters để giảm aliases; đó là một policy khác và phải test riêng.
- Không được pass kết quả sau đó vào `urllib.parse.unquote` lần nữa.
- Nếu handler nhận param đã decode, test logic tương ứng với handler, không gọi hàm raw decoder hai lần.

## 63. Property-based tests cho idempotence và collisions

Cho hàm `canonical_username`:

```python
def test_nfc_normalization_equivalence():
    composed = "\u00e9"
    decomposed = "e\u0301"

    assert canonical_username(composed) == \
           canonical_username(decomposed)
```

Tuy nhiên với hàm ở phần 20, `is_alnum` được áp **sau NFC**; hai biểu diễn trở thành `é` rồi hợp lệ. Test này đúng với phạm vi ví dụ.

Nếu dùng property-based tools, chỉ sinh:

- Unicode code points trong bảng ký tự được hỗ trợ.
- Những chuỗi có combining marks hợp lệ.
- Strings sát giới hạn length.
- Variants NFC/NFD cho cùng giá trị.
- Invalid control characters và separators.
- Empty/very long strings có bound.
- Trường hợp collision với DB collation.

Properties:

```text
for every accepted input x:
  let c = Canonicalize(x)
  Validate(c) == allow
  Lookup uses c
  Canonicalize(c) == c  (if defined for canonical values)

for every denied input:
  no protected resource access occurs
  no second decoding occurs
  no unexpected filesystem or network target is used
```

**Không áp property idempotence cho percent decoder**; `%252F` là counterexample. Test semantic canonicalization đã định nghĩa, không áp “tính chất đẹp” cho mọi phép transform.

## 64. JavaScript tests: URL origin policy

Ví dụ Node.js:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("exact approved HTTPS origin", () => {
  const url = parseAllowedUrl(
    "https://media.example.test/file/42"
  );

  assert.equal(
    url.origin,
    "https://media.example.test"
  );
});

test("reject different hosts and protocols", () => {
  const rejected = [
    "http://media.example.test/file",
    "https://media.example.test.attacker.test/",
    "https://evil-media.example.test/",
    "https://media.example.test:8443/",
    "https://user:pass@media.example.test/"
  ];

  for (const candidate of rejected) {
    assert.throws(() => parseAllowedUrl(candidate));
  }
});
```

Các tests này chỉ chứng minh **origin validation**, chưa chứng minh SSRF prevention nếu server sẽ fetch URL. Cần integration tests network policy/DNS/redirect trong sandbox, không truy cập IP nội bộ thật hay cloud metadata endpoint khi test trên shared host.

Nếu product cho subdomains/ports, hãy thiết kế và test allowlist chính thức thay vì nới `includes`.

## 65. Integration tests: proxy và router thực

Một unit test trên `decodeURIComponent` không cho biết reverse proxy/WAF/router triển khai ra sao.

Test end-to-end trong môi trường staging được phép:

1. Request URL với lowercase/uppercase percent hex.
2. Encoded slash `%2F` và backslash `%5C` trong segment.
3. Double-encoded percent `%252F`.
4. Dot segments raw/encoded.
5. Repeated slashes và percent-encoded unreserved characters.
6. Malformed percent triplets.
7. Invalid UTF-8 octets.
8. Query parameter duplicates và `+`/`%2B`.
9. Mixed-case/Unicode hostnames nếu policy hỗ trợ.
10. Redirect location normalization.
11. Cache key variants cho private resources.
12. Authorization của resource sau router resolution.

**Assertions cần nhìn đúng resource ID, route handler, auth decision và sink path** — không chỉ status 200/403. Một test trả 404 không giải thích layer nào reject; nếu muốn chứng minh không có double decode, instrument router/handler một cách có kiểm soát.

## 66. Filesystem tests: dùng sandbox và dummy files

Nếu bắt buộc hỗ trợ relative file paths, tạo một **temporary test root** với fixtures vô hại:

```text
temp/
  public/
    report.txt
    nested/hello.txt
  private/
    marker.txt
```

Kiểm tra:

- `public/report.txt` hợp lệ (theo root policy).
- `../private/marker.txt` bị reject.
- Absolute path ngoài root bị reject.
- Prefix giống tên root nhưng không cùng path component không lọt.
- Symlink bên trong public trỏ tới private bị reject theo policy.
- Broken symlink hoặc missing file trả error có kiểm soát.
- Input control characters/too long bị reject.
- Trên Windows, UNC/drive-relative/ADS/reparse points theo platform policy.
- Trên POSIX, symlink race được bảo vệ bằng design/handle-based API nếu attacker có quyền chỉnh links.

**Không dùng file secrets thật để test traversal**. Kiểm thử containment trên dummy marker đã đủ chứng minh không mở file ngoài namespace được cho phép.

## 67. Kiểm thử chữ ký, cache và second-order use

Một số security regressions không thể thấy trong một request handler đơn lẻ:

| Workflow | Rủi ro | Test chính |
|---|---|---|
| Signed webhook | Verify raw nhưng xử lý normalized khác nghĩa | Verify/action use same semantics |
| API gateway→backend | Decode/normalize khác nhau | Cùng route/action/resource ID |
| CDN cache→origin | Raw vs canonical cache key mismatch | Không cross-user/tenant content |
| HTTP→queue→worker | Worker decode thêm | Field schema/version và lookup consistency |
| Upload→DB→download | Filename biến thành path/header syntax | Storage key server-owned, header encoding |
| Signup→login | NFC/case collision | Unique canonical identity key |
| Redirect→HTTP client | Redirect sang private destination | Revalidate every hop/address |
| SSR/HTML render | JSON/Unicode data thành HTML syntax | Output encoding đúng context |
| External URL import | DNS rebinding after validation | Address-to-connection consistency |
| Batch archive import | Entry path/size policy thay sau extract | Confinement + aggregate quotas |

**Regression suite nên chạy khi đổi framework/router/proxy/parser/database collation**, vì canonicalization semantics có thể thay đổi dù application validation code không đổi.

## 68. Error handling: reject rõ, không “tự chữa” mơ hồ

Khi gặp malformed encoding:

- Invalid UTF-8.
- Percent triplet sai.
- Absolute path trái policy.
- Unsupported URL scheme.
- Duplicate security-critical query keys.
- Invalid Unicode/identifier grammar.
- Path ngoài authorized root.
- Multiple encoded representations ngoài contract.

Một error response hợp lý:

```json
{
  "error": {
    "code": "INVALID_INPUT_REPRESENTATION",
    "message": "Giá trị không đúng định dạng được hỗ trợ.",
    "requestId": "opaque-server-id"
  }
}
```

Không cần cho client biết absolute filesystem path, internal normalization algorithm version, stack trace hay secret URL. Internal logs có thể ghi event code/route stage để debugging theo quyền.

**Đừng tự sửa input invalid thành giá trị “gần đúng”** khi nó dùng cho identity, authentication hoặc authorization. Những transformations như Unicode replacement, path cleaning hoặc stripping separators có thể làm hai resource IDs nhập làm một ngoài ý định.

## 69. Logging an toàn raw và canonical representations

Đôi khi phục vụ debug, team muốn log:

```text
raw_identifier
canonical_identifier
path_after_router
resolved_resource
authorization_decision
```

Điều này hữu ích, nhưng cần:

- Bounded lengths và control-character-safe serializers.
- Redaction/pseudonymization theo PII/secret policy.
- Không log raw passwords, tokens hoặc signed secret content.
- Không đưa raw URL hoặc username thành high-cardinality metric label.
- Không thực hiện expensive decode/normalize thêm lần nữa chỉ để logging.
- Một identifier trusted có source/provenance rõ, không lấy từ arbitrary header.
- Event timestamp, service/version và source stage nếu cần điều tra parser discrepancy.
- Retention và quyền truy cập độc lập.

**Log không phải sink miễn nhiễm injection**. Raw newline/control characters có thể làm log forging hoặc khiến dashboard HTML render unsafe nếu không cấu trúc.

## 70. Case study: endpoint tải tài liệu và encoded slash

### 70.1. Bối cảnh

Một dịch vụ có route:

```text
GET /download/{documentId}
```

Document IDs được thiết kế dạng `DOC-42`. Nhưng gateway kiểm tra raw request path; framework decode percent escapes rồi handler lại gọi `decodeURIComponent` thêm lần nữa.

Ứng dụng sau đó ghép documentId vào storage path:

```text
"/srv/documents/" + documentId
```

Như vậy có **ba lỗi độc lập**:

1. Double decoding đổi cấu trúc ID.
2. Raw path validation và consumer path interpretation lệch nhau.
3. Storage path selection do client-controlled string thay vì server-owned object key.

### 70.2. Diễn biến khái niệm

```text
Raw request:       /download/DOC-%252Fsecret
       |
       v
Gateway:          raw path trông như một segment
       |
       v
Framework decode: DOC-%2Fsecret
       |
       v
Handler re-decode: DOC-/secret
       |
       v
Storage join:      path bị thay cấu trúc
```

Đây là **minh họa logic**, không khẳng định framework hay proxy cụ thể luôn xử lý đúng chuỗi ví dụ theo cách đó.

### 70.3. Thiết kế thay thế

```text
Trusted router parsing contract
       |
       v
Validate decoded documentId against ^DOC-[A-Za-z0-9-]{1,32}$
       |
       v
Authenticate & authorize documentId + tenant
       |
       v
DB lookup returns server-owned storageKey
       |
       v
Storage SDK accesses key under fixed namespace
       |
       v
Filename from DB remains display metadata
       |
       v
Download header serializer
```

Không thực hiện percent decode lần hai và không dùng user ID thành raw filesystem path.

### 70.4. Regression tests

| Test | Kỳ vọng |
|---|---|
| `DOC-42` | Tải đúng authorized document |
| `DOC-%34%32` | Nhận hoặc reject theo canonical wire policy, không đổi resource ngoài ý |
| `DOC-%2Fsecret` | Reject |
| `DOC-%252Fsecret` | Reject, không re-decode |
| `DOC-..` | Reject theo ID grammar |
| `DOC-%00` | Reject |
| ID thuộc tenant khác | Reject theo authz |
| Raw filename có slash/backslash | Không ảnh hưởng storage key |
| Response filename có CRLF | Header serializer reject/encode đúng policy |
| Symlink bên storage root | Không được dùng để vượt namespace |
| Cache key variants | Không trộn tài liệu giữa tenants |
| Proxy/router upgrade | Tất cả boundary tests vẫn PASS |

### 70.5. Bài học

**Một value được kiểm tra phải là value được dùng**. Tốt hơn nữa, khi resource có quyền, hãy dùng **server-resolved resource handle/object key** để giảm việc phải tin một chuỗi path đã qua nhiều lớp decoding.

## 71. Case study: username Unicode và trùng identity

### 71.1. Bối cảnh

Ứng dụng cho phép Unicode usernames. Signup lưu raw string, login normalize NFC, cache dùng lowercase, database uniqueness dùng collation khác.

Kết quả có thể là:

- Hai accounts có username nhìn như một.
- Login truy cập sai account.
- Password reset lookup khác signup.
- Rate limit bypass do nhiều representations.
- Audit logs không nhóm đúng identity.
- User lookup và permission cache khác semantics.

### 71.2. Sửa thiết kế

Chọn một **canonical account key** với thuật toán/version, áp thống nhất ở signup/login/reset/rate limit/cache. Tách:

```text
displayName (original/presentation)
identityKey (canonical, unique, versioned)
accountId   (server-owned immutable ID)
```

Authorization và quan hệ dữ liệu dùng `accountId`, không dùng displayName. DB unique constraint bảo đảm identityKey không bị duplicate. Nếu đổi normalization algorithm, chạy collision scan/migration theo quy trình được duyệt.

### 71.3. Test

- NFC/NFD equivalents.
- Case variants theo case policy.
- Confusable-looking nhưng không tương đương Unicode.
- Invalid/control characters.
- Length trước/sau normalization.
- Signup/login/reset consistency.
- DB unique index behavior.
- Cache/rate-limit keys.
- Migration conflicts.

**Unicode normalization là một quyết định về identity**, không phải một bộ lọc input “lành tính” có thể bật cho mọi cột.

## 72. Những hiểu nhầm phổ biến

### “Canonicalize trước validate nghĩa là decode đến khi không còn ký tự encoded”

Không. Double decoding có thể tạo syntax mới ngoài protocol. Phải định nghĩa chính xác từng decoding layer.

### “Input đã được normalize thì không cần output encoding”

Không. Input canonicalization và output encoding thuộc các parser/sink khác nhau.

### “NFC hoặc NFKC sẽ chặn XSS”

Không. Một chuỗi vẫn có thể chứa markup hoặc JavaScript syntax trong output context; dùng HTML escaping và safe DOM APIs.

### “Chỉ cần tìm `../` trên raw path để chặn traversal”

Không. Path semantics, encoded separators, symlinks, platform differences và TOCTOU phải được xét theo filesystem consumer.

### “`Path.resolve` chống mọi symlink race”

Không. Resolve/check có thể xảy ra trước thời điểm open; dùng file-handle/OS capabilities khi cần.

### “URL.parse/URL object tự chặn SSRF”

Không. URL parsing chưa xác minh DNS/IP, redirects, credentials, egress route hoặc network-level authorization.

### “Hostname chứa tên miền cho phép là đủ”

Không. Phải so sánh exact host/origin hoặc subdomain boundary có chủ đích; substring có thể match domain khác.

### “Nếu API dùng HTTPS thì redirect tới đâu cũng an toàn”

Không. Redirects có thể chuyển origin/address; cần policy check cho mọi hop và network connection.

### “Một pass URL decode luôn an toàn”

Không. Encoded delimiter có thể thay cấu trúc path trong cùng một pass; cần field grammar và router contract.

### “Có `Content-Type: application/json` thì không thể có output injection”

Không. JSON content sau decode có thể được đưa vào HTML/SQL/template/command sink không an toàn.

### “Input từ DB/queue luôn tin cậy”

Không. Nguồn đó có thể chứa dữ liệu từ người dùng cũ, tạo second-order injection.

### “Password hoặc token cần trim/lowercase/NFKC để phòng injection”

Không. Hãy bảo toàn contract của authentication/token; query binding mới chặn SQL injection.

### “Tất cả email nên lower-case và bỏ dấu chấm”

Không. Domain và local part có semantics khác nhau; provider-specific rules không dùng chung toàn cầu.

### “Signature hợp lệ nghĩa là mọi biến đổi sau đó an toàn”

Không. Phải bảo đảm verifier và consumer xử lý cùng message semantics.

### “Gateway đã validate rồi backend khỏi cần kiểm tra”

Không. Các entrypoints khác, parser versions và service contracts có thể khác; backend vẫn cần kiểm tra tại trust boundary.

## 73. Quy trình review codebase

1. **Liệt kê sources:** HTTP raw path/query/body, forms, JSON, URLs, filenames, user IDs, DB/queue/AI content.
2. **Liệt kê consumers/sinks:** router, filesystem, URL client, DB, template, browser, CLI, logs, cache.
3. **Xác định representation từng stage:** raw bytes, encoded text, decoded Unicode, canonical key, resolved resource.
4. **Gán owner cho mỗi decoder:** CDN, proxy, router, controller, parser/serializer.
5. **Tìm decoder lặp:** `decodeURIComponent`, `unquote`, HTML unescape, Base64 decode sau validation.
6. **Kiểm tra malformed encoding:** percent triplets, invalid UTF-8, NUL, controls, separators.
7. **Kiểm tra Unicode policy:** NFC/NFKC/casefold/IDNA theo field; collision/version/DB collation.
8. **Kiểm tra URL policy:** scheme, exact host/origin, port, userinfo, path segments, DNS/IP, redirects.
9. **Kiểm tra filesystem policy:** absolute, relative, POSIX/Windows, symlink, TOCTOU, containment và permissions.
10. **Kiểm tra cache routing:** canonical cache key/tenant partition nhất quán với backend.
11. **Kiểm tra signature semantics:** raw/canonical bytes theo protocol, không normalize thêm sau verification.
12. **Kiểm tra authz:** trên canonical ID hay resource handle? Có dùng lại raw input không?
13. **Kiểm tra query construction:** SQL bind, NoSQL DSL, LDAP/XPath variable binding, template data/source separation.
14. **Kiểm tra output encoding:** HTML, JS, URL, CSS, headers, CSV, logs và JSON context.
15. **Kiểm tra giới hạn tài nguyên:** raw/decompressed/decoded bytes, Unicode length, path length, regex, parser time.
16. **Kiểm tra error semantics:** reject invalid input, không silent replace/collision.
17. **Kiểm tra multi-service:** schema/protocol versions, queue records và second-order transformations.
18. **Kiểm tra integration tests:** proxy/router/DB/filesystem thật trong staging có kiểm soát.
19. **Kiểm tra observability:** log nguồn transformation/decision mà không lộ secrets.
20. **Gắn security ownership:** ai chịu trách nhiệm thay đổi canonicalization policy và chạy migration khi thay đổi?

**Đừng chỉ grep một hàm `normalize`**. Hãy vẽ **chuỗi parser và điểm quyết định quyền** để xác định chỗ giá trị đổi ngữ nghĩa.

## 74. Checklist triển khai Canonicalize trước validate

- [ ] Đã xác định field nào cần canonicalization và vì sao.
- [ ] Không áp normalization chung cho password/token/display text.
- [ ] Có raw-byte caps và strict wire syntax checks trước decoding.
- [ ] Mỗi percent/Base64/JSON/HTML decoding chỉ diễn ra ở stage protocol yêu cầu.
- [ ] Không double-decode raw URL/path/query parameters.
- [ ] Reject malformed percent encoding và invalid UTF-8 theo policy.
- [ ] Encoded slash/backslash/dot segments không làm đổi resource scope ngoài ý.
- [ ] URL path/query/form-urlencoded có parser/grammar riêng.
- [ ] Gateway/proxy/router/backend thống nhất URL normalization contract.
- [ ] Duplicate query keys và encoded key aliases có policy rõ.
- [ ] Unicode NFC/NFKC được chọn theo domain identity semantics.
- [ ] Case folding/locale handling và DB uniqueness đã được thống nhất.
- [ ] Không coi Unicode normalization là confusable/homograph prevention đầy đủ.
- [ ] Email domain và local part được xử lý khác nhau theo contract.
- [ ] Hostnames được parse/IDNA-normalize theo profile và so sánh exact/boundary.
- [ ] URL allowlists kiểm scheme, host, port, credentials và path khi cần.
- [ ] SSRF controls kiểm IP/DNS/redirect destinations và kết nối thật.
- [ ] Filesystem path containment dùng API path components, không string prefix.
- [ ] Symlink/TOCTOU policy phù hợp quyền ghi của attacker và OS.
- [ ] Upload filename chỉ là metadata; storage key do server quản lý.
- [ ] Archive entry paths, sizes, symlinks và cumulative limits được kiểm tra.
- [ ] Canonical identity key dùng nhất quán create/lookup/auth/cache.
- [ ] Authorization được thực hiện trên resolved resource, không raw path text.
- [ ] Validation và consumer dùng **cùng canonical value hoặc handle**.
- [ ] Không re-parse/re-decode sau khi quyết định allow.
- [ ] SQL/NoSQL/LDAP/XPath queries vẫn dùng binding/typed structures.
- [ ] Template source do server quyết định; text được bind như data.
- [ ] HTML/JavaScript/URL/CSV/header outputs có encoding riêng theo sink.
- [ ] Raw/normalized logging có kiểm soát và không làm lộ sensitive data.
- [ ] Signed requests được verify theo **exact protocol-defined representation**.
- [ ] Cache key và origin routing không mismatch với policy/tenant.
- [ ] Background workers và DB/queue consumers validate lại đúng boundary.
- [ ] Có property tests cho equivalence/idempotence nơi applicable.
- [ ] Có negative tests cho `%252F`, `%2F`, invalid percent, Unicode và duplicate keys.
- [ ] Có integration tests qua proxy/router và OS filesystem thực.
- [ ] Có migration/collision testing khi thay normalization version.
- [ ] Các lỗi invalid/ambiguous encoding bị reject trước side effects.
- [ ] Giới hạn tài nguyên của decoder/normalizer/validator được đo theo workload.
- [ ] Các rules được tài liệu hóa cùng parser/library/runtime versions.

## 75. Liên hệ với các nhóm injection khác

| Nhóm | Biểu diễn có thể đổi sau validation | Phòng vệ cuối cùng |
|---|---|---|
| **Path traversal** | URL percent decode → filesystem path separators | Resource IDs, canonical containment, symlink/TOCTOU controls |
| **SSRF/URL injection** | Unicode host/IDNA, redirects, DNS/IP | URL origin/IP policy, network egress restrictions |
| **SQL injection** | Input string → query syntax | Parameterized queries, identifier allowlist |
| **NoSQL injection** | Nested JSON object → query operators | Strict DTO/schema, server-built operators |
| **OS command/argument injection** | Filename/options → shell/argv grammar | No shell concatenation, fixed argv/operand policy |
| **LDAP/XPath injection** | Text → filter/expression language | Binding/escaping theo query grammar |
| **SSTI/template injection** | Data → template source | Trusted template source, data binding |
| **XSS/HTML injection** | JSON/HTML entities → DOM/HTML grammar | Contextual output encoding, safe DOM APIs |
| **CRLF/header injection** | Encoded controls → header lines | Structured headers, reject controls |
| **CSV formula injection** | Text → spreadsheet formula | Formula-safe export policy |
| **Deserialization/XML entity** | Encoded/nested payload → expanded objects/text | Strict decoder limits, disable external resolution |
| **Regex ReDoS** | Canonical text → regex engine | Length/time/engine limits, simple patterns |
| **Prompt injection** | Untrusted document/AI content → instructions | Trust separation, tool action authorization |
| **BOLA/IDOR** | Raw ID → canonical resource identity | Authorize resolved resource/tenant |

**Canonicalization không phải tường lửa chống mọi injection**. Nó là bước làm rõ **giá trị thực mà từng consumer sẽ diễn giải**, giúp semantic validation và authorization không bị đánh lừa bởi biểu diễn khác nhau. Khi một consumer tiếp tục diễn giải data theo grammar mới, vẫn cần tách syntax/data và encode đúng context.

## 76. Tổng kết

**Canonicalize trước validate** nghĩa là: **đừng kiểm tra một biểu diễn rồi để một parser khác diễn giải ra ý nghĩa khác ở bước sử dụng**. Hãy xác định parser nào sở hữu decoding, định nghĩa một canonical representation theo business domain, kiểm tra và sử dụng **cùng giá trị đã được phê duyệt**.

Sáu nguyên tắc ghi nhớ:

1. **Giới hạn/syntax check sớm, semantic validation đúng lúc.** Raw bytes, format và resource budget có thể phải kiểm trước decode; semantic equality/allowlist được kiểm trên canonical value.
2. **Chuẩn hóa theo field và consumer.** URL, path, Unicode username, DNS hostname, email, password và signed payload không cùng một chính sách.
3. **Không double decode hoặc normalize tùy tiện.** Một lượt decode có thể đổi separator; nhiều lượt có thể làm dữ liệu thành syntax không được dự đoán.
4. **Dùng đúng representation tới tận sink.** Reuse canonical ID/typed URL/resolved resource handle; tránh validate copy A rồi dùng raw copy B.
5. **Giữ authorization và query construction độc lập.** Canonicalization không thay quyền tài nguyên, SQL parameter binding, filesystem containment hoặc network access policy.
6. **Output encoding vẫn bắt buộc.** Khi data đi tới HTML/JS/CSS/URL/header/CSV/log hoặc interpreter khác, áp cách giữ nó là data theo grammar mới.

Một quy trình thực dụng là **bounded raw input → strict protocol parsing → field-specific canonicalization → schema/semantic validation → resource authorization → sử dụng cùng approved representation → output encoding theo sink → regression tests nhiều lớp**.

Mục tiêu cuối cùng không phải biến mọi chuỗi thành một “chuỗi sạch” duy nhất, mà là tạo **sự nhất quán có thể chứng minh giữa dữ liệu được kiểm tra, quyền được cấp và hành động thực sự xảy ra**. Khi đó encoded syntax, Unicode alias hay khác biệt parser không còn dễ trở thành lỗ hổng injection do kiểm tra một thứ nhưng sử dụng thứ khác.


