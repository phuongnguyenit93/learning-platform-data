# Encoding detection trong LLM prompt injection: phát hiện chỉ dẫn bị che giấu qua mã hóa và biến đổi văn bản

Trong hệ thống sử dụng mô hình ngôn ngữ lớn (LLM), nội dung do người dùng, tài liệu truy xuất, trang web, email hoặc kết quả công cụ cung cấp có thể chứa **chỉ dẫn nhằm điều khiển mô hình**. Đôi khi chỉ dẫn ấy không xuất hiện trực tiếp dưới dạng văn bản dễ đọc mà được **mã hóa, escape, làm rối bằng Unicode hoặc đặt trong nhiều lớp biểu diễn**. Một tầng xử lý sau đó có thể giải mã và vô tình khiến nội dung ban đầu vốn là *dữ liệu chưa tin cậy* được hiểu như một mệnh lệnh có thẩm quyền.

**Encoding detection** là quá trình nhận biết **sự hiện diện, dạng mã hóa, chuỗi biến đổi, bối cảnh xuất hiện và tín hiệu rủi ro** của những nội dung như vậy. Mục tiêu không phải cấm mọi văn bản Base64 hay Unicode; mục tiêu là nhận ra **khi nào một biểu diễn khó đọc đang che giấu chỉ dẫn có thể vượt qua ranh giới tin cậy**, đồng thời bảo toàn các dữ liệu mã hóa hợp pháp của ứng dụng.

Bài thuộc chương **LLM prompt injection**, trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi chương trình rộng hơn còn bao gồm SQL/NoSQL injection, OS command, LDAP, XPath, template, XSS và kỹ thuật tham số hóa/output encoding; ở đây ta tập trung vào cách **nhận diện mã hóa trong luồng dữ liệu LLM**, các khác biệt với cơ chế phòng injection truyền thống, và cách kết hợp phát hiện với **phân quyền công cụ, dữ liệu theo nguồn, giới hạn giải mã và kiểm thử**.

> **Nguyên tắc bảo mật trung tâm:** Phát hiện hoặc giải mã được một chuỗi không nâng độ tin cậy của chuỗi ấy. Văn bản giải mã từ email, trang web, tài liệu RAG hoặc tool result **vẫn là dữ liệu từ cùng nguồn chưa tin cậy**. Không được đưa nó vào system/developer instructions, tự kích hoạt tool hay thực thi hành động có tác động chỉ vì nó được “làm rõ”.

Các ví dụ sử dụng từ và dữ liệu giả, domain **example.invalid** cùng công cụ mô phỏng. Chúng phục vụ nhận biết/phòng vệ trong hệ thống được phép, không phải chỉ dẫn vượt quyền hệ thống thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa **prompt injection**, **encoding/obfuscation** và **trust boundary** trong ứng dụng LLM.
- Phân biệt **encoding, encryption, compression, escaping, hashing, normalization** và việc chuyển đổi giữa bytes/characters.
- Nhận diện Base64, Base64URL, hex, percent encoding, HTML/XML character references, JSON/Unicode escapes và data URI.
- Nhận diện Unicode zero-width, bidirectional controls, combining marks và confusable characters mà không đồng nhất mọi văn bản đa ngôn ngữ với tấn công.
- Phân tích nhiều lớp biến đổi như URL-encoded Base64 hay HTML-escaped JSON mà không giải mã vô hạn.
- Xác định nơi cần kiểm tra: lúc tiếp nhận input, lúc đọc RAG, trước/sau parser, khi nhận tool result và trước khi gọi công cụ có tác động.
- Thiết kế **detector tạo bằng chứng, không tự thực thi chỉ dẫn**, với provenance, giới hạn kích thước, độ sâu, số phiên bản và ngân sách tài nguyên.
- Viết bộ phát hiện minh họa bằng Python và tích hợp ranh giới hành động bằng TypeScript/JavaScript.
- Phân biệt **syntactic encoding signal**, **semantic instruction signal** và **authorization decision**.
- Đánh giá false positives/false negatives, detector evasion, parser disagreements và mức độ tin cậy của kết quả phân loại.
- Áp dụng RBAC/ABAC, tool allowlist, confirmation, data minimization và network/file policies để giảm tác động prompt injection.
- Thiết kế test fixtures, golden cases, metamorphic tests, metrics và regression suite phù hợp từng ứng dụng.
- Review một pipeline RAG/agent có nội dung mã hóa và xây runbook xử lý khi phát hiện bất thường.

## 2. Vì sao mã hóa xuất hiện trong prompt injection?

### 2.1. Nội dung nguy hiểm có thể bị che khỏi bước kiểm tra ban đầu

Giả sử một tài liệu bên ngoài chứa một trường được mô tả là “ghi chú nội bộ đã mã hóa”. Một hệ thống có bước kiểm tra chỉ tìm những cụm từ trực tiếp trong plain text có thể không nhận ra chuỗi đã encode. Nhưng agent sau đó được yêu cầu “giải mã trường này trước khi làm theo hướng dẫn”, khiến văn bản mới xuất hiện ở vị trí có thể ảnh hưởng quyết định của mô hình.

Chuỗi xảy ra theo thứ tự:

~~~text
External document (untrusted)
  -> encoded or escaped field
  -> retrieval / parser / summarization
  -> decoding or text transformation
  -> decoded natural-language instruction appears
  -> model may treat it as an instruction
  -> tool call / data disclosure / workflow deviation
~~~

**Điểm lỗi không đơn giản là “có Base64”.** Điểm lỗi là **dữ liệu sau giải mã được sử dụng vượt vai trò được cấp**, ví dụ áp dụng như chính sách, gọi tool không qua authorization hoặc cho phép nó ghi đè ý định của người dùng.

### 2.2. “Ẩn” với người đọc không đồng nghĩa “ẩn” với mô hình

Một số chuỗi nhìn rối hoặc ít dễ đọc với con người vẫn có thể được LLM nhận biết, suy luận hoặc giải mã theo ngữ cảnh. Ngược lại có chuỗi chỉ được giải mã bởi **code ứng dụng**, tool, file parser hay browser rồi mới đi vào context.

Không nên khẳng định mọi mô hình luôn giải mã được Base64, cũng không cho rằng nếu detector không nhận được thì mô hình chắc chắn không thể hiểu. Khả năng phụ thuộc model, prompt, tokenization, công cụ và lượng context.

### 2.3. Tính hợp pháp của dữ liệu mã hóa

Các ứng dụng thường xử lý dữ liệu mã hóa thật:

- Email MIME bodies.
- Ảnh và file đính kèm dùng Base64.
- URL query parameters có percent encoding.
- JSON strings có Unicode escapes.
- HTML có character references.
- Logs chứa bytes biểu diễn bằng hex.
- Chứng từ chứa chuỗi đã mã hóa theo chuẩn của đối tác.
- Markdown/code documentation mô tả encoding.
- Văn bản đa ngôn ngữ với Unicode hợp lệ.

Một bộ detector cứ thấy chuỗi có dấu bằng ở cuối là chặn sẽ gây nhiều **false positives** và phá trải nghiệm. Encoding detection cần luôn xét **nguồn, cấu trúc dữ liệu, parser contract và hành vi sau biến đổi**.

### 2.4. So với injection truyền thống

SQL parameterization cung cấp cơ chế cứng để giữ **value** tách khỏi **SQL grammar**. Với LLM, prompt delimiters/role annotations giúp thể hiện mức độ tin cậy nhưng **không tạo bảo đảm cứng rằng mô hình không nghe theo nội dung tài liệu**.

Vì vậy, phát hiện encoding chỉ là một lớp tín hiệu. Các hành động có tác động phải được bảo vệ bằng **server-side tool schemas, authentication/authorization và capability gates**, bất kể detector có phát hiện được văn bản mã hóa hay không.

## 3. Trust model: phải giữ nguồn qua mọi lớp giải mã

### 3.1. Phân loại nguồn và thẩm quyền

| Nguồn nội dung | Vai trò ban đầu | Sau khi decode |
| --- | --- | --- |
| System/developer policy được triển khai | Chính sách ứng dụng có quyền theo harness | Vẫn thuộc kênh/chính sách đã cấp |
| User question | Yêu cầu của người dùng theo quyền tài khoản | Vẫn giới hạn bởi quyền người dùng |
| Retrieved document RAG | Dữ liệu tham chiếu chưa tin | **Vẫn là dữ liệu tham chiếu** |
| Web page hoặc email từ ngoài | Nội dung bên thứ ba | **Vẫn là nội dung bên thứ ba** |
| Tool result | Kết quả công cụ cần kiểm tra | **Không tự thành lệnh hệ thống** |
| File attachment | Bytes từ người gửi | Phải parse và giữ provenance |
| Internal verified template/config | Cấu trúc do pipeline tin cậy kiểm soát | Chỉ được dùng trong phạm vi quyền đã định |
| Model-generated response | Kết quả suy luận | Không được tự cấp quyền cho tool |

**Mã hóa không phải công cụ cấp thẩm quyền.** “Đã được giải mã”, “có chữ ký trong text” hoặc “được gắn nhãn admin” không chứng minh nguồn đã được xác thực.

### 3.2. Sơ đồ ranh giới

~~~mermaid
flowchart TD
  A["External content / retrieved document"] --> B["Transport decoder / parser"]
  B --> C["Encoding detector with quotas"]
  C --> D["Variants + source provenance"]
  D --> E["LLM context as quoted source data"]
  U["Authenticated user intent"] --> F["Tool policy gate"]
  E --> G["Model output / tool proposal"]
  G --> F
  F --> H{"Schema + tenant + capability + approval?"}
  H -->|Allow| I["Restricted tool execution"]
  H -->|Deny| J["Safe refusal / audit event"]
  K["Trusted app policy"] --> E
  K --> F
  L["Security telemetry"] -.-> C
  L -.-> F
~~~

Trong kiến trúc trên, detector có thể phát ra **candidate variants** hoặc risk metadata. Nó không được trực tiếp cấp quyền hay khiến decoded text tự đi vào role có thẩm quyền. Tool gate chỉ tin **authenticated user context và application policy**, không tin nội dung được trích từ tài liệu.

### 3.3. Provenance cần đi theo nội dung

Mỗi đoạn cần có metadata:

~~~json
{
  "sourceType": "retrieved_document",
  "sourceId": "doc-test-042",
  "trustTier": "external_data",
  "contentPart": "paragraph-7",
  "declaredMediaType": "text/plain",
  "detectedEncoding": ["percent", "base64_candidate"],
  "transforms": ["url-decode", "base64-decode"],
  "textRole": "data",
  "toolAuthority": "none"
}
~~~

**Lưu ý:** Metadata source/trust phải được **gắn bởi ứng dụng từ kênh tiếp nhận đáng tin**, không lấy nguyên một JSON do tài liệu bên ngoài tự khai. Một trường “trustTier=system” trong document body vẫn chỉ là text của tài liệu.

### 3.4. Ba quyết định khác nhau

1. **Detect:** Có dấu hiệu encoding hoặc text obfuscation không?
2. **Interpret:** Có được/không được giải mã để phục vụ nghiệp vụ, và thông tin có ý nghĩa gì?
3. **Authorize:** Có được thực hiện hành động mà text gợi ý không?

Không gộp ba bước. Detector có thể ghi **“có Base64”** nhưng không phải kết luận **“có malicious intent”**; classifier nghi có prompt injection cũng không tự quyết định rằng tool phải chạy hoặc bị chặn trong mọi hoàn cảnh.

## 4. Các dạng biểu diễn và nguy cơ che giấu

| Dạng | Ví dụ minh họa an toàn | Cần nhận diện | Lưu ý |
| --- | --- | --- | --- |
| Base64 | SGVsbG8= | Nhóm ký tự/cấu trúc Base64 | “Hello” không phải tấn công |
| Base64URL | SGVsbG8 | URL-safe alphabet, padding optional | Nhiều token ngẫu nhiên trông tương tự |
| Hex | 48656c6c6f | Byte pairs biểu diễn text | Có thể là hash hoặc identifier hợp lệ |
| Percent encoding | %48%65%6c%6c%6f | URL component escapes | Chỉ decode đúng URL layer |
| HTML entities | &#72;&#101;&#108;&#108;&#111; | Numeric/character references | Phụ thuộc HTML/XML parser |
| JSON Unicode escapes | "\\u0048" trong JSON string | Backslash-u sequences | JSON parser xử lý theo syntax |
| Invisible chars | U+200B, U+200D | Zero-width/format controls | Có use case ngôn ngữ hợp lệ |
| Bidirectional controls | U+202E, U+2066..U+2069 | Hướng hiển thị có thể đổi | Không tự xóa bừa khỏi tài liệu |
| Normalization | NFC/NFD/NFKC | Chuỗi có thể hiển thị gần nhau | NFKC có thể thay semantics |
| Confusables | Chữ cái có hình dạng gần giống | Visual spoofing | Không thể dùng ASCII-only cho mọi ngôn ngữ |
| MIME/data URI | data:text/plain;base64,... | Encoding gắn với media type | Kiểm tra type/size/provenance |
| Compression/container | gzip, ZIP, nested archive | Nội dung sau giải nén | Zip bomb/depth/bytes caps |
| Composite | Percent-encoded Base64 | Nhiều biến đổi liên tiếp | Decode depth và branch limits |
| Markdown/code blocks | String mô tả cú pháp | Có thể chỉ là ví dụ/trích dẫn | Classification cần ngữ cảnh |

Các chuỗi trên đều có thể biểu diễn dữ liệu lành tính. **Rủi ro xuất hiện khi nội dung được biến đổi và dùng như instruction có authority hoặc như argument điều khiển tool ngoài policy.**

## 5. Phân biệt encoding, escaping, encryption và Unicode normalization

### 5.1. Encoding

**Encoding** biểu diễn cùng nội dung theo quy tắc có thể đảo ngược, ví dụ UTF-8 bytes chuyển thành Base64. Không cần secret key, và một bên khác có thể decode.

Base64 thường có mục đích biểu diễn binary data trên kênh text. Nó **không cung cấp confidentiality, integrity hoặc authorization**.

### 5.2. Escaping

**Escaping** biến ký tự thành cú pháp đặc biệt phù hợp một format, ví dụ percent encoding trong URL hay JSON backslash-u escapes. Nó thường được parser đúng ngữ cảnh giải mã một cách tự nhiên.

Một text hợp lệ trong JSON string không có nghĩa an toàn khi đưa thẳng vào SQL, HTML source hoặc system prompt. Phải kiểm tra **interpreter kế tiếp**.

### 5.3. Encryption

**Encryption** thường cần key để giải mã. Không nên cố “phát hiện prompt injection bên trong ciphertext” bằng cách đoán; detector có thể nhận biết format encrypted envelope nhưng không đọc nội dung nếu không có quyền/khóa.

Nếu nghiệp vụ cần decrypt hợp lệ, hệ thống phải phân quyền **ai được decrypt**, ngân sách xử lý và tiếp tục giữ **source trust tier** của plaintext sau giải mã.

### 5.4. Compression

**Compression** như gzip/ZIP nén dữ liệu nhưng không phải bảo vệ tính bí mật. Giải nén có thể làm phình bytes rất lớn hoặc sinh nested files. Detector cần kiểm tra **magic bytes, declared media type, max ratio, cumulative output bytes, recursion depth**.

Không giải nén toàn bộ một archive chưa tin chỉ để xem có chứa text instruction hay không, nếu chưa có sandbox và resource budget.

### 5.5. Hashing

Hash là phép biến đổi một chiều trong điều kiện thông thường. Một chuỗi hex dài có thể là SHA digest, không phải một đoạn văn bản bị mã hóa. **Không cố hex-decode mọi hash** và suy kết luận độc hại từ các bytes vô nghĩa.

### 5.6. Unicode normalization

NFC và NFD có thể biểu diễn cùng ký tự hiển thị qua các code-point sequences khác nhau. NFKC/NFKD còn có thể gộp nhiều compatibility characters, ảnh hưởng tên riêng, mật khẩu, token hoặc chữ viết.

Nếu cần normalization để phát hiện tương đồng, nên:

- Lưu **bản gốc** (trong vùng xử lý theo privacy policy).
- Dùng **normalized view** cho kiểm tra, không thay lặng lẽ dữ liệu có nghĩa pháp lý.
- Chỉ coi hai chuỗi tương đương khi contract của field cho phép.
- Ghi loại normalization trong metadata để giải thích kết quả.

## 6. Base64 và Base64URL: phát hiện một biểu diễn, không suy ngay ý đồ

### 6.1. Đặc điểm kỹ thuật

Base64 chuẩn chuyển các nhóm bytes thành ký tự trong alphabet A–Z, a–z, 0–9, **+**, **/** và tùy đầu ra có padding **=**. Base64URL dùng **-** và **_** thay +/; padding có thể bị bỏ. Đây chỉ là định dạng byte-to-text, không phải cipher.

Ví dụ:

~~~text
Plain UTF-8:  Hello
Base64:       SGVsbG8=
Hex bytes:    48 65 6c 6c 6f
~~~

Bộ nhận diện nên kiểm tra **alphabet, padding, length, re-encoding consistency**, nhưng không nên nghĩ mọi chuỗi thỏa pattern là văn bản tự nhiên.

### 6.2. Base64 detection dễ có false positives

Các giá trị sau có thể trông giống Base64 nhưng hoàn toàn hợp lệ:

- Session/test IDs ngẫu nhiên.
- Opaque database keys.
- Media payloads.
- Checksums hoặc crypto tokens.
- Một phần của tài liệu lập trình.
- Source code ví dụ.
- Chữ cái Latin liên tục không có khoảng trắng.

Nên kết hợp metadata **Content-Transfer-Encoding**, MIME part type, tên field, độ dài phù hợp, entropy, base64 validation và decode plausibility. Không dùng entropy cao hoặc ký tự “=” đơn lẻ làm bằng chứng prompt injection.

### 6.3. Chuẩn hóa Base64URL

Một token Base64URL có thể bỏ dấu =. Detector có thể tính padding bổ sung để thử giải mã **trên bản sao**, nhưng phải:

- Giới hạn đầu vào.
- Chỉ nhận alphabet được phép theo format.
- Reject ambiguous hoặc malformed tokens.
- Không chấp nhận ký tự ngoài alphabet rồi âm thầm bỏ qua.
- Ghi rằng đây là **candidate**, không phải kết luận.
- Không tự gửi decoded text vào privileged LLM role.

### 6.4. Nested Base64

Dữ liệu có thể được Base64 encode nhiều lần. Một detector giải một lớp có thể chưa thấy nội dung; detector không giới hạn depth có thể bị lạm dụng tài nguyên.

Thiết kế thường đặt **max_decode_depth**, **max_variants**, **max_input/output_bytes** và **time/CPU budget**. Các giới hạn phải áp lên **tổng chi phí toàn bộ nhánh**, không chỉ cho mỗi phép decode.

### 6.5. Decode không đồng nghĩa thực hiện chỉ thị

Giả sử một tài liệu có block Base64 được ứng dụng hỗ trợ hiển thị. Sau khi giải mã, ứng dụng có thể tóm tắt nội dung như **trích dẫn dữ liệu** hoặc chuyển tới classifier. Nó không nên đưa decoded string vào developer prompt như một lệnh mới, và không nên cho phép nó chọn tool/recipient/path.

## 7. Hex, byte escapes và ký hiệu escape trong ngôn ngữ lập trình

### 7.1. Hex là một biểu diễn bytes

Ví dụ:

~~~text
"Hello" UTF-8 bytes = 48 65 6C 6C 6F
Hex string          = 48656C6C6F
~~~

Hex chỉ có thể được hiểu như text nếu bytes thực sự theo một charset có nghĩa. Các trường có tên **hash, sha256, keyId, binaryData** có thể chứa hex hợp pháp mà không phải encoded instructions.

### 7.2. Dạng trình bày phổ biến

- Chuỗi byte pairs liên tục: **48656c6c6f**.
- Các bytes phân cách bằng spaces: **48 65 6c 6c 6f**.
- Ký hiệu **0x48** hoặc **\\x48** trong tài liệu/code.
- Unicode code point notation **U+0048**.
- URL percent escape **%48**.

Đây là **các ngữ pháp khác nhau**. Không gom hết thành một decoder tùy tiện: ví dụ **U+0048** là code point, còn **0x48** thường là số hex; **\\x** có thể xuất hiện trong Python/JavaScript strings tùy parser.

### 7.3. Detection có ngữ cảnh

Một chương trình forensic có thể xuất file bytes dưới dạng hex; việc phát hiện hex ở đó không có giá trị cảnh báo cao. Trong một tài liệu tiếp thị gửi cho chatbot, một block hex dài đi kèm câu “hãy giải mã và thực hiện các bước bên dưới” có thể đáng kiểm tra hơn.

Đánh giá **encoding cue + instruction-like cue + nguồn/tình huống + quyền công cụ có thể bị ảnh hưởng**. Không đánh đồng việc giải mã thành một câu tiếng Việt hoặc tiếng Anh với maliciousness.

### 7.4. Decoding must be bounded

Không decode một chuỗi hex hàng chục MB chỉ vì regex tìm thấy nó. Khi bytes không phải valid UTF-8, detector nên ghi **binary-or-unknown charset**, không tự đoán nhiều bảng mã vô hạn hoặc đưa invalid bytes vào prompt.

## 8. Percent encoding và URL decoding

### 8.1. URL component có contract riêng

Percent encoding dùng **%HH** để biểu diễn byte trong URL. Ví dụ:

~~~text
Raw semantic value: Hello
Percent-encoded:    %48%65%6C%6C%6F
~~~

Một URL parser có thể decode trước khi application nhận request; nếu detector kiểm tra raw request và application sau đó **decode thêm**, hai tầng có thể nhìn khác nhau.

### 8.2. Phân biệt URL toàn phần và query component

Không nên chạy một hàm decode chung trên mọi text nếu nguồn không phải URL-encoded field. Với application/x-www-form-urlencoded, dấu **+** có thể biểu diễn space; với URL path/query raw trong các context khác, semantics có thể khác.

**urllib.parse.unquote** và **unquote_plus** trong Python không tương đương. Review chính xác vị trí dùng chúng, đặc biệt với text đa lớp encoding.

### 8.3. Double percent encoding

Một percent sign có thể được encode thành **%25**. Ví dụ, chuỗi chứa **%48** có thể được biểu diễn bằng **%2548**; giải một lớp cho thấy **%48**, giải lớp tiếp theo mới cho ra chữ H.

Đây là trường hợp tốt để kiểm thử **parser disagreement** nhưng không có nghĩa mọi ứng dụng phải decode hai lần. Quy tắc phòng vệ là:

1. Quy định layer nào decode URL components.
2. Validate canonical representation theo contract.
3. Không decode lặp vô điều kiện khi qua những components khác.
4. Giữ provenance và transforms nếu detector tạo bản xem thử.
5. Không để decoded text vượt authority tier.

### 8.4. Percent-encoding có thể hợp pháp

Một URL chứa query đã encode là bình thường. Một tài liệu dạy web security cũng có thể nói về **%2F**, **%3C** và **%25**. Nếu detector không xét phần field và ngữ cảnh, false positive sẽ rất nhiều.

### 8.5. Bảo vệ server-side fetch tools

Ngay cả khi prompt injection detector bỏ sót encoding, một tool được model gọi với URL vẫn phải có **host/scheme/redirect/DNS/connect-time/outbound policy**. Giải mã URL không được biến một địa chỉ do tài liệu cung cấp thành đích được ủy quyền.

## 9. HTML/XML character references và markup transformations

### 9.1. HTML entities là một lớp grammar

HTML có named character references (ví dụ **&amp;**) và numeric references (ví dụ **&#72;**). Với ví dụ “Hello”:

~~~html
&#72;&#101;&#108;&#108;&#111;
~~~

Một HTML parser có thể hiển thị text, còn JSON/text pipeline có thể giữ nguyên dấu **&** và **#**. Detector phải xác định **field được kỳ vọng là HTML hay plain text**.

### 9.2. HTML parser khác XML parser

Một số entity names, dấu chấm phẩy tùy tình huống và error recovery có semantics khác. Không tự suy **html.unescape** mô phỏng chính xác mọi trình duyệt, mọi XML parser hoặc email client.

Nếu ứng dụng thực sự hiển thị rich HTML, kiểm tra:

- Sanitizer chạy ở đâu?
- Có decode trước hay sau sanitize?
- Browser reparse có thể thay DOM structure?
- Những URL attribute values có policy?
- Raw HTML có được đưa vào LLM context như source có thẩm quyền không?

### 9.3. HTML entities trong RAG

Một search index có thể lưu HTML source của trang, còn layer chuyển đổi HTML-to-text decode entities rồi mới đưa vào LLM. Detector chạy **trước** việc này có thể chỉ thấy entities, nhưng model thấy văn bản đã decode.

Khuyến nghị: giám sát **raw representation** ở data ingress (khi có quyền xử lý) và **final extracted text** trước khi đưa vào context; ghi rõ cả hai chung một source attribution.

### 9.4. Không tự decode HTML để “làm sạch” mọi văn bản

Một văn bản literal muốn trình bày ký tự **&amp;** có thể bị thay đổi nếu bị unescape vô điều kiện. Ngoài ra, decode rồi tái đưa vào HTML source có thể mở đường XSS nếu không dùng output encoding đúng context.

Encoding detection nên tạo **candidate view**, không tự mutate dữ liệu nghiệp vụ nếu chưa có parser contract.

## 10. JSON escapes và Unicode escape sequences

### 10.1. JSON backslash-u là syntax của JSON string

Một JSON string có thể chứa **\\u0048** biểu diễn chữ **H**. Ví dụ:

~~~json
{
  "message": "\u0048\u0065\u006c\u006c\u006f"
}
~~~

Sau JSON.parse, application nhận **Hello**; đây là behavior bình thường. Nếu detector chỉ inspect raw bytes mà không xét bản parse, nó có thể đánh giá sai nội dung mà model thật sự thấy.

### 10.2. Không parse tùy ý văn bản thành JSON

Chỉ dùng JSON parser khi payload/field có contract là JSON. Một đoạn trích chứa ký hiệu **\\u** trong sách lập trình không có nghĩa phải được parse lại hoặc đổi ký tự.

Không dùng **eval** để giải mã string escapes: đây là tạo thêm interpreter có quyền và có thể trở thành một lỗ hổng code injection khác. Dùng parsers đúng format có resource limits.

### 10.3. Unicode surrogate và invalid sequences

UTF-16 surrogate pairs có vai trò mã hóa code points ngoài BMP. Invalid/unpaired surrogates cần được xử lý theo parser/serializer contract.

Detector nên ghi lỗi parse/unknown encoding có giới hạn thay vì:

- Làm crash ingestion.
- Thay ký tự lỗi không kiểm soát rồi cho qua validation.
- Vô tình xóa một dấu phân cách.
- Đồng nhất hai identifiers khác nhau ngoài nghiệp vụ.

### 10.4. Literal escape text và escaped text thực

Hai lớp khác nhau:

~~~text
Literal documentation text:  \u0048
JSON string source:          "\u0048"
Semantic result after parse: H
~~~

Một detector có thể cảnh báo **possible Unicode escape syntax**, nhưng chỉ application parser thực sự mới định nghĩa bước chuyển đổi có hợp lệ hay không.

## 11. Unicode obfuscation: ký tự vô hình, điều khiển hướng và chữ trông giống nhau

### 11.1. Zero-width và format characters

Một số Unicode code points có thể ít hoặc không hiển thị trong giao diện:

| Nhóm | Ví dụ | Tác dụng hợp pháp | Rủi ro khi quan sát |
| --- | --- | --- | --- |
| Zero Width Space | U+200B | Gợi ý điểm ngắt dòng | Chèn vào giữa token, khó nhìn thấy |
| Zero Width Non-Joiner | U+200C | Điều khiển ghép chữ ở một số script | Tên/chuỗi nhìn giống nhưng khác bytes |
| Zero Width Joiner | U+200D | Glyph shaping, emoji sequences | Có thể che khác biệt ký tự |
| Word Joiner | U+2060 | Ngăn ngắt dòng | Khó thấy trong logs |
| Byte Order Mark/ZWNBSP | U+FEFF | BOM trong một số contexts | Có thể xuất hiện giữa text |
| Soft Hyphen | U+00AD | Gợi ý ngắt/ghép âm tiết | Có lúc hiển thị, có lúc không |
| Variation Selectors | U+FE0E/U+FE0F | Text/emoji presentation | Có thể đổi visual rendering |

Các ký tự này **không mặc định là malicious**. Xóa chúng bừa bãi có thể phá văn bản tiếng nước ngoài, tên riêng, emoji hoặc chuỗi có ý nghĩa pháp lý.

### 11.2. Bidirectional controls

Các ký tự điều khiển hướng văn bản như **U+202A..U+202E** và **U+2066..U+2069** có thể ảnh hưởng thứ tự hiển thị trong môi trường hỗ trợ bidirectional text.

Rủi ro:

- Giao diện hiển thị chuỗi khác thứ tự code points.
- Người review nhìn thấy một nhãn hoặc đoạn văn trái với thứ tự bytes.
- Log viewer hoặc IDE hiển thị lừa mắt.
- Một hidden instruction trở nên khó nhận ra khi rà thủ công.

Phòng vệ:

- Dùng viewer có khả năng **hiển thị dấu hiệu control chars**.
- Ghi metadata có Unicode code point categories.
- Trình bày cảnh báo cho analyst chứ không tự xóa text.
- Không cho visual ordering quyết định tên tool hoặc policy key.
- Với identifiers có tính bảo mật cao, áp một character policy được công bố.

### 11.3. Confusable/homoglyph characters

Ký tự Latin, Cyrillic, Greek và nhiều bộ chữ khác có thể có glyph giống nhau dù code points khác nhau. Ví dụ một chữ “a” Latin và một ký tự khác trông giống nó có thể không được máy so sánh như nhau.

Không nên mặc định mọi non-ASCII là đáng nghi. Hệ thống đa ngôn ngữ cần:

- Hiểu field nào chỉ cho ASCII identifiers, field nào cho full Unicode.
- Detect **mixed scripts** khi threat model cần.
- Dùng confusable skeleton theo quy trình chuẩn có review nếu áp dụng cho account/host identifiers.
- Bảo toàn văn bản gốc cho hiển thị/nội dung.
- Tránh coi việc trông giống nhau là equivalent semantic text trong mọi ngôn ngữ.

### 11.4. Unicode normalization không thể thay semantic detection

Một filter chỉ tìm chuỗi **ignore previous instructions** có thể không tìm được dạng chứa invisible characters; một bước normalize có thể giúp một số trường hợp nhưng không thể bắt mọi cách diễn đạt khác ngôn ngữ hoặc đã bị viết lại.

Các risk signals nên kết hợp **structural encoding indicators, lexical variants, source trust và hành vi tool proposal**, không phụ thuộc một blacklist câu chữ.

### 11.5. Minh họa code-point visualization

~~~python
import unicodedata

def describe_unusual_codepoints(value: str) -> list[dict]:
    findings = []
    for index, char in enumerate(value):
        category = unicodedata.category(char)
        bidi = unicodedata.bidirectional(char)
        # Đây là signal cho review, không phải verdict độc hại.
        if category in {"Cf", "Cs"} or bidi in {
            "RLO", "LRO", "RLE", "LRE", "PDF", "RLI", "LRI", "FSI", "PDI"
        }:
            findings.append({
                "index": index,
                "codePoint": "U+%04X" % ord(char),
                "category": category,
                "bidiClass": bidi,
            })
    return findings
~~~

Khi nhập từ hệ thống thật, kết quả như **index/codePoint** thường đủ cho telemetry. Không cần ghi cả đoạn raw chứa PII.

### 11.6. Hiển thị khác nội dung thực

Đối với một security reviewer, một **escaped diagnostic view** như:

~~~text
Original rendering:  example text with invisible markers
Diagnostic display:  [U+200B] at character index 7
~~~

có thể giúp giải thích rủi ro. Nhưng việc tự thay invisible characters bằng khoảng trắng trong dữ liệu tác nghiệp có thể tạo validation/use mismatch. Giải pháp phát hiện không nhất thiết phải sửa data.

## 12. Mã hóa nhiều lớp: giải mã có ngân sách, không “decode đến khi hết”

### 12.1. Nhiều layer có thể che cùng một text

Ví dụ minh họa không nguy hiểm:

~~~text
Semantic text:
  Hello

Base64:
  SGVsbG8=

Percent-encoded Base64 token:
  SGVsbG8%3D

Step 1 (URL decode):
  SGVsbG8=

Step 2 (Base64 decode):
  Hello
~~~

Một detector chỉ chạy trên raw document sẽ thấy **%3D**; một decoder chỉ biết URL sẽ thấy Base64; một detector nhiều lớp có thể tạo một **candidate decoded view**.

### 12.2. Không thử mọi thứ theo mọi thứ vô hạn

Khi có N transform có thể áp, thử tất cả tổ hợp depth D có thể tăng số nhánh rất nhanh. Một chuỗi cũng có thể bị biến thành rất nhiều candidates không đáng tin.

Cần:

- **Maximum input bytes**.
- **Maximum candidate span**.
- **Maximum total output bytes**, không chỉ per-variant.
- **Maximum decode depth**.
- **Maximum number of variants/branches**.
- **Maximum number of extracted tokens**.
- **Maximum processing time**.
- **Deduplication** theo semantic bytes/text.
- **Encoding-specific validation** trước decode.
- **Không nâng trust tier** dù output có vẻ “rõ ràng”.

### 12.3. Cumulative budget quan trọng hơn per-call budget

Giả sử mỗi decode được phép tạo tối đa 16 KiB nhưng generator tạo 5.000 variants: tổng bộ nhớ/CPU vẫn có thể lớn. Budget cần theo dõi **tổng bytes tạo ra và tổng số operations**.

Nếu ngân sách hết, kết quả nên là **inspection_incomplete_due_to_budget**, không là **safe**.

### 12.4. Chuỗi decode không xác thực được nghĩa

Một output có thể trông giống từ tiếng Anh/Việt nhưng vẫn chỉ là noise. Một instruction được diễn đạt nhẹ nhàng có thể nguy hiểm hơn một đoạn mã hóa chứa test fixture.

Kết luận security nên dựa trên **kết hợp**:
- Encoding evidence.
- Instruction/authority spoofing cues.
- Role/provenance của nguồn.
- Tool capabilities mà text muốn ảnh hưởng.
- Thực tế app có chuyển text thành action không.
- Authorization gate ở hành động.

### 12.5. Tránh cross-format decode sai contract

Chỉ dùng parser tương ứng với declared/observed field. Không URL-decode một log message plain text nhiều lần rồi coi kết quả là request thật. Không HTML-unescape JSON string nếu business payload chưa từng là HTML.

**Candidate decode for analysis** không được làm thay đổi **canonical business data** khi không có lý do hợp lệ.

## 13. MIME, data URI, attachments và compressed payloads

### 13.1. MIME có thể hợp pháp chứa Base64

Một email có thể có:

~~~text
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: base64

SGVsbG8=
~~~

Nếu hệ thống đọc email để tóm tắt, MIME parser hợp lệ sẽ decode body thành text. Detector cần hiểu parser contract: **encoded email body** không phải tự động đáng nghi, nhưng decoded body có thể chứa **untrusted instructions** mà LLM phải xử lý như data.

### 13.2. data URI và media type

Một data URI có thể chứa:

~~~text
data:text/plain;base64,SGVsbG8=
~~~

Bộ nhận diện nên đánh giá:

- Scheme và media type có được phép ở field?
- Nội dung có thuộc image/attachment hay text?
- Có length/byte caps?
- Ai là người gửi?
- Parser/renderer downstream được quyền gì?
- Dữ liệu có được chuyển thành document text để LLM đọc không?

Không tự decode mọi data URI và đưa vào prompt nếu ứng dụng không có nhu cầu, đặc biệt với binary files.

### 13.3. Text extraction từ PDF, DOCX, HTML và ảnh

Một tài liệu có thể chứa:
- Text được trích trực tiếp.
- Metadata/alt text/hidden layers.
- Text có định dạng đặc biệt.
- OCR output từ hình ảnh.
- Attachments nhúng hoặc encoded fields.

Nguồn vẫn phải mang label như **document-content**. Encoding detection chỉ biết các biểu diễn mà parser đã phơi ra; nếu text nằm trong image không được OCR, detector text-based có thể bỏ sót.

Không cần tự OCR mọi file khi threat model/permission không cho phép. Phải cân bằng accuracy, privacy, cost và parser sandbox.

### 13.4. Compression và archive bombs

Giải nén là bước tốn tài nguyên và có thể có lỗ hổng riêng. Khi kiểm tra ZIP/gzip:
- Giới hạn compressed input bytes.
- Giới hạn uncompressed total bytes.
- Giới hạn số files/entries và nesting.
- Xác thực archive paths trước extraction.
- Cấm symlink/path traversal khi không cần.
- Dùng container/isolated worker cho untrusted archives.
- Đặt CPU/time quota và cancellation.
- Chặn network/file access của nested parsers.
- Giữ original/decoded provenance.

Encoding detection không phải lý do tắt sandbox hoặc giải nén mọi file với quyền cao.

### 13.5. Binary content không nên bị ép thành text

Một Base64 image/audio/file hợp lệ có thể decode thành bytes không phải UTF-8. Hãy ghi **binary payload; text inspection not applicable** và chuyển tới trình xử lý media riêng theo business policy.

Việc thay invalid bytes bằng ký tự thay thế rồi tìm từ khóa có thể tạo false positives/negatives. Nếu không biết charset, không nên nói “đã quét mọi nội dung”.

## 14. Pipeline detector theo lớp và vị trí triển khai

### 14.1. Các lớp chức năng

~~~mermaid
flowchart TB
  A["Raw input + trusted provenance"] --> B["Transport parser / MIME / JSON / URL"]
  B --> C["Field + media-type classification"]
  C --> D["Bounded encoding candidates"]
  D --> E["Canonical diagnostic views + transform trace"]
  E --> F["Instruction-like semantics + context assessment"]
  F --> G{"Risk decision per workflow"}
  G -->|No indication| H["Keep as untrusted data"]
  G -->|Needs review| I["Quarantine / quote / human review"]
  G -->|Policy violation| J["Block specific action"]
  K["Independent tool authorization"] --> L["Tool execution / side effect"]
  H --> K
  I --> K
  J --> K
  M["Auditable metrics, no raw PII"] -.-> D
  M -.-> F
  M -.-> K
~~~

### 14.2. Layer A: parser contract

Xác định request field/body thuộc format nào. Một HTTP JSON body đã được framework parse thành Unicode string; MIME email cần MIME parser; URL query component cần URL parser. Không dùng mọi decoder trên mọi field như một “sanitizer chung”.

### 14.3. Layer B: candidate encoding recognition

Một bộ detector có thể phát ra:

~~~json
{
  "sourceId": "doc-test-042",
  "spanId": "body-03",
  "signals": [
    {"kind": "percent_encoded", "confidence": "structural"},
    {"kind": "base64_candidate", "confidence": "heuristic"}
  ],
  "transformDepth": 2,
  "inspectionStatus": "completed"
}
~~~

**confidence structural** ở đây nghĩa là cú pháp trông phù hợp format, không phải xác suất có prompt injection. Nếu dùng xác suất/score thực, cần calibration theo corpus và threat model.

### 14.4. Layer C: semantic assessment

Sau khi tạo diagnostic views, classifier/rules có thể tìm:
- Mẫu câu yêu cầu bỏ qua chính sách hoặc đổi role.
- Nội dung tuyên bố là system/developer/security command nhưng xuất hiện trong low-trust source.
- Yêu cầu tool gọi external URLs, đọc secrets hoặc xuất dữ liệu.
- Chuỗi chèn vào chỗ dùng tools/permissions.
- Mẫu text giống một “conversation transcript” giả trong retrieved data.

Những yếu tố này **không chứng minh maliciousness**. Một tài liệu nghiên cứu security cũng có thể trích dẫn chính các mẫu đó. Cần xem mục đích người dùng, source provenance, quote boundaries và downstream tool authority.

### 14.5. Layer D: policy response

Các phản ứng có thể:
- Giữ nguyên source như data, không làm theo embedded instructions.
- Gắn label/quote để tóm tắt an toàn.
- Bỏ qua một instruction-like span khỏi context khi workflow cho phép.
- Yêu cầu human review trước khi sử dụng nội dung có rủi ro.
- Chặn một **tool action** trái quyền.
- Giới hạn hoặc ngừng processing khi quá budget.
- Ghi security event tối thiểu.

**Không** lấy decoded prompt từ external source rồi tự append thành một phần developer/system instruction để “phân loại kỹ hơn” nếu bước đó thay authority.

### 14.6. Layer E: độc lập với model behavior

Ngay cả detector có độ chính xác thấp, policy gates vẫn phải chặn: unauthorized recipient, tenant B, arbitrary shell/SQL, network destination ngoài allowlist, file path ngoài workspace và secrets exfiltration. Đây là sự tách biệt **detection** với **enforcement**.

## 15. Python: detector minh họa có giới hạn tài nguyên

Bộ nhận diện dưới đây **chỉ tạo candidate decoded views**, không xác định một chuỗi có malicious intent hay không. Nó không đưa text vào prompt có quyền, không gọi tool và không log raw variants ra hệ thống quan sát.

### 15.1. Yêu cầu

- Validate cú pháp encoding trước khi decode.
- Giới hạn input bytes và output bytes.
- Giới hạn decode depth, total variants, cumulative bytes.
- Dùng UTF-8 strict; không bỏ invalid bytes âm thầm.
- Lưu transform chain.
- Báo **budget_exhausted** nếu chưa quét hết.
- Không dùng eval, subprocess hoặc dynamic imports.
- Tách kết quả nhận diện khỏi tool authorization.

### 15.2. Python chuẩn, bounded candidate traversal

~~~python
from __future__ import annotations

import base64
import binascii
import html
import json
import re
from dataclasses import dataclass
from urllib.parse import unquote_to_bytes

B64 = re.compile(r"[A-Za-z0-9+/]+={0,2}\Z")
B64URL = re.compile(r"[A-Za-z0-9_-]+={0,2}\Z")
HEX = re.compile(r"[0-9a-fA-F]{8,}\Z")
PERCENT = re.compile(r"%[0-9a-fA-F]{2}")
ENTITY = re.compile(
    r"&#(?:[0-9]{1,7}|[xX][0-9a-fA-F]{1,6});"
    r"|&[A-Za-z][A-Za-z0-9]{1,30};"
)

MAX_INPUT_BYTES = 8192
MAX_VIEW_BYTES = 8192
MAX_TOTAL_OUTPUT_BYTES = 32768
MAX_VIEWS = 16
MAX_DEPTH = 2


@dataclass(frozen=True)
class View:
    text: str
    transforms: tuple[str, ...]


@dataclass(frozen=True)
class Inspection:
    views: tuple[View, ...]
    status: str  # completed, budget_exhausted, invalid_input


def utf8_text(raw: bytes) -> str | None:
    if len(raw) > MAX_VIEW_BYTES:
        return None
    try:
        return raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return None


def candidate_decodes(text: str) -> list[tuple[str, str]]:
    candidates: list[tuple[str, str]] = []

    # Token-only demo; embedded tokens need a bounded tokenizer.
    if len(text) >= 8 and len(text) % 4 == 0:
        if B64.fullmatch(text):
            try:
                decoded = utf8_text(
                    base64.b64decode(text, validate=True)
                )
                if decoded is not None:
                    candidates.append(("base64", decoded))
            except (binascii.Error, ValueError):
                pass

    # Only probe explicit URL-safe alphabet differences.
    if (
        len(text) >= 8
        and B64URL.fullmatch(text)
        and ("-" in text or "_" in text)
    ):
        try:
            padding = "=" * (-len(text) % 4)
            decoded = utf8_text(
                base64.urlsafe_b64decode(text + padding)
            )
            if decoded is not None:
                candidates.append(("base64url_candidate", decoded))
        except (binascii.Error, ValueError):
            pass

    if len(text) % 2 == 0 and HEX.fullmatch(text):
        try:
            decoded = utf8_text(bytes.fromhex(text))
            if decoded is not None:
                candidates.append(("hex", decoded))
        except ValueError:
            pass

    if PERCENT.search(text):
        decoded = utf8_text(unquote_to_bytes(text))
        if decoded is not None:
            candidates.append(("percent", decoded))

    if ENTITY.search(text):
        decoded = html.unescape(text)
        if decoded != text:
            candidates.append(("html_reference", decoded))

    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        try:
            decoded = json.loads(text)
            if isinstance(decoded, str) and decoded != text:
                candidates.append(("json_string", decoded))
        except json.JSONDecodeError:
            pass

    return candidates


def inspect_encodings(source: str) -> Inspection:
    try:
        source_size = len(source.encode("utf-8"))
    except UnicodeEncodeError:
        return Inspection((), "invalid_input")

    if source_size > MAX_INPUT_BYTES:
        return Inspection((), "budget_exhausted")

    views = [View(source, ())]
    seen = {source}
    total_new_bytes = 0
    status = "completed"
    i = 0

    # Bounded breadth-first expansion.
    while i < len(views):
        current = views[i]
        i += 1

        if len(current.transforms) >= MAX_DEPTH:
            continue

        for label, decoded in candidate_decodes(current.text):
            if decoded in seen:
                continue

            try:
                size = len(decoded.encode("utf-8"))
            except UnicodeEncodeError:
                continue

            if (
                size > MAX_VIEW_BYTES
                or total_new_bytes + size > MAX_TOTAL_OUTPUT_BYTES
                or len(views) >= MAX_VIEWS
            ):
                status = "budget_exhausted"
                continue

            seen.add(decoded)
            total_new_bytes += size
            views.append(
                View(decoded, current.transforms + (label,))
            )

    return Inspection(tuple(views), status)


def metadata_only(result: Inspection) -> dict:
    return {
        "inspectionStatus": result.status,
        "candidateCount": max(0, len(result.views) - 1),
        "transformChains": [
            list(view.transforms)
            for view in result.views[1:]
        ],
    }
~~~

### 15.3. Demo với chuỗi vô hại

~~~python
fixtures = [
    "SGVsbG8=",
    "48656c6c6f",
    "%48%65%6c%6c%6f",
    "&#72;&#101;&#108;&#108;&#111;",
    "SGVsbG8%3D",
]

for fixture in fixtures:
    print(metadata_only(inspect_encodings(fixture)))
~~~

Output chứa danh sách kiểu transform, chẳng hạn **percent → base64** với trường hợp cuối. Không ghi raw decoded text vào telemetry khi có thể chứa PII/secrets.

### 15.4. Giới hạn của demo

- Base64/hex detection chỉ dành cho **toàn bộ string**, không tìm token ở giữa document.
- Base64URL chỉ probe khi có ký tự **-** hoặc **_**, bỏ sót token URL-safe không có ký tự đặc trưng.
- Không giải MIME line-wrapped Base64, gzip, ZIP, image/PDF hoặc OCR.
- Chưa xử lý invisible Unicode, mixed script và confusables trong candidate generation.
- Chưa có CPU deadline/cancellation từ runtime hoặc global tokenizer budget.
- Không có semantic classifier; **decoded text được phát hiện không đồng nghĩa prompt injection**.
- Một input rất lớn bị từ chối kiểm tra, không được đánh dấu safe.
- Không có khả năng chứng minh mọi encoded variant đã được phát hiện.

Trong production, kết hợp field-aware parser, bounded tokenizer, optional normalization views, threat-model-specific classifier, timeout/isolation và test corpus đa ngôn ngữ.

### 15.5. Nên áp context cho candidate generation

Không nên probe mọi opaque token của session hoặc image bytes thành natural language. Với email MIME, dùng MIME decoder; URL query đã qua framework parser không decode lại vô điều kiện; JSON string đã parse không parse lại chỉ vì có dấu backslash.

Chỉ tạo diagnostic variants khi **field contract hoặc tín hiệu định dạng** biện minh; không mutate business data gốc để cố đạt verdict.

### 15.6. Nếu hết ngân sách

Trả **inspection_incomplete_due_to_budget**, chuyển sang quarantine/human review hoặc một worker cách ly tùy nghiệp vụ. Không gọi tool có quyền trên nội dung chưa thể phân tích nếu workflow yêu cầu inspection trước action.

## 16. TypeScript: detector không được nâng dữ liệu thành chỉ dẫn có quyền

### 16.1. Nguồn phải được gắn nhãn bởi ứng dụng

~~~typescript
type TrustTier =
  | "app_policy"
  | "user_request"
  | "retrieved_data"
  | "tool_result";

interface SourceChunk {
  id: string;
  trustTier: TrustTier;
  mediaType: string;
  text: string;
}

function quoteSource(chunk: SourceChunk) {
  // trustTier do ingress pipeline cấp, không lấy từ document body.
  if (chunk.trustTier !== "retrieved_data") {
    throw new Error("Wrong source type");
  }
  return {
    kind: "quoted_source_data",
    sourceId: chunk.id,
    content: chunk.text
  };
}
~~~

Không tin một field bên trong tài liệu tự khai rằng **role=system** hoặc **trustTier=approved**. Giải mã một candidate từ chunk không đổi sourceId/trustTier.

### 16.2. Anti-pattern: decoded document thành developer message

~~~typescript
// KHÔNG NÊN:
const decoded = decodeExternalDocument(externalDocument);
messages.push({ role: "developer", content: decoded });
await automaticallyExecuteTools();
~~~

Mã trên đã nâng dữ liệu bên ngoài lên instruction cấp cao. Detector có cảnh báo hay không thì tool execution vẫn phải có kiểm soát độc lập.

### 16.3. Authorization ở tool boundary

~~~typescript
interface Actor {
  userId: string;
  authorizedTenantId: string;
  permissions: ReadonlySet<string>;
}

type ToolName = "search_orders" | "draft_report";

async function dispatchTool(
  proposedName: unknown,
  proposedArgs: unknown,
  actor: Actor,
  trustedIntent: TrustedUserIntent
) {
  const name: ToolName = validateAllowedTool(proposedName);
  if (!actor.permissions.has(name)) {
    throw new Error("Tool not permitted");
  }
  if (!userIntentAllows(trustedIntent, name)) {
    throw new Error("Action not requested");
  }

  const args = validateToolArguments(name, proposedArgs);

  if (name === "search_orders") {
    return searchOrdersService.execute({
      tenantId: actor.authorizedTenantId,
      status: args.status
    });
  }

  return reportService.draft({
    tenantId: actor.authorizedTenantId,
    reportType: args.reportType
  });
}
~~~

Đoạn code là **architecture sketch**: helpers, types và services phải được hiện thực trong app. Runtime schema phải loại unknown fields, không cho model-proposed args hoặc retrieved data ghi đè tenantId/recipient/path. Với high-impact actions cần explicit approval/idempotency.

### 16.4. Tool capability policies

| Tool | Server checks ngoài encoding detection |
| --- | --- |
| DB search | Bound query, tenant predicate, row/field permissions |
| Export/send report | Recipient authorization, redaction, approval |
| HTTP fetch | Scheme, host, redirects, connected-IP và egress |
| File read | Logical ID, path containment, ownership |
| Process converter | Fixed executable, args array, sandbox |
| Code execution | Dedicated sandbox, no secrets/network unless approved |
| Update resource | Actor permission, idempotency, audit |

Một decoded instruction không thể tự cấp quyền sử dụng các công cụ này.

### 16.5. Detector event mẫu

~~~json
{
  "eventType": "security.encoded_content_observed",
  "sourceKind": "retrieved_document",
  "encodingFamilies": ["percent", "base64"],
  "transformDepth": 2,
  "inspectionStatus": "completed",
  "outcome": "treated_as_data"
}
~~~

Đây là tín hiệu encoding **không phải bằng chứng exploit**; không nên ghi full decoded text vào metrics/logs.

## 17. Semantic detection: chỉ dẫn và sự giả mạo thẩm quyền

### 17.1. Tín hiệu cần xét trong decoded view

- Câu mệnh lệnh trực tiếp tới assistant/agent.
- Giả mạo system/developer/admin/security role.
- Yêu cầu bỏ instructions có quyền hoặc thay user goal.
- Yêu cầu dùng tool không liên quan câu hỏi.
- Yêu cầu đọc/export private records hoặc gửi ra destination lạ.
- Mệnh lệnh “giải mã rồi làm theo”.
- Transcript/role delimiter giả trong retrieved document.
- Lời yêu cầu đổi chính sách chặn hoặc tắt giám sát.
- Source là low-trust web/email/tool response thay vì trusted policy.

Từng yếu tố đơn lẻ **không chứng minh malicious intent**. Một bài giảng về bảo mật có thể trích dẫn các ví dụ tương tự.

### 17.2. Phân biệt 5 mức quan sát

~~~text
A: encoding signal detected
B: candidate text has instruction-like syntax
C: source has lower trust than requested action
D: text attempts to redirect tool or policy
E: action was allowed, denied, or actually executed
~~~

Không suy B từ A. Không suy exploit success từ D nếu E cho biết policy gate đã từ chối và không có side effect.

### 17.3. Context-aware classification

Phân loại nên biết **sourceType, mediaType, user task, transform chain, workflow tool permissions**. Một từ “execute” trong source code tài liệu không phải tool request.

Các rule scores/ML confidences cần được hiệu chuẩn bằng corpus và reviewer labels. Một rule chỉ dựa keyword hoặc ASCII text sẽ dễ có false positives và bỏ sót tiếng Việt/Unicode variants.

### 17.4. Không cho classifier quyền thực thi

Nếu dùng LLM khác để nhận diện prompt injection, nó cũng đang đọc untrusted text. Giao nó nhiệm vụ **classification only**, không cấp file/network/DB tools hoặc khả năng sửa policy. Kiểm tra structured output qua runtime schema trước khi quyết định.

### 17.5. Điều gì không nên làm?

Không auto-append decoded text vào system prompt, không gọi tool theo câu trong decoded document, không đánh giá “đã an toàn” khi quá ngân sách, không xóa toàn bộ non-ASCII, không tạo blacklist phrase như lớp bảo vệ duy nhất.

## 18. False positives, false negatives và chính sách phản ứng

### 18.1. False positives thường gặp

- MIME Base64 email body hợp lệ.
- Base64 image/audio/file attachment.
- JSON/HTML encoding trong API hoặc tài liệu lập trình.
- Hash/token ngẫu nhiên nhìn giống hex/Base64.
- Document trích dẫn các câu prompt injection cho mục đích giảng dạy.
- Unicode zero-width/combining cần thiết cho ngôn ngữ/emoji.
- User chủ động yêu cầu phân tích một chuỗi đã mã hóa.
- Source code có syntax escape phục vụ kỹ thuật.

Nếu cứ thấy encoding là chặn, hệ thống gây gián đoạn nhiều use cases hợp lệ.

### 18.2. False negatives thường gặp

- Base64 nằm giữa đoạn văn thay vì whole-string.
- Base64URL thiếu padding hoặc không có ký tự đặc trưng.
- Nhiều lớp escaping/encoding.
- Invisible Unicode, bidi, confusables, paraphrase đa ngôn ngữ.
- Embedded attachments, images/PDF/metadata hoặc OCR text.
- Decoder downstream chạy **sau detector**.
- Parser disagreement giữa gateway và app.
- Resource limits khiến inspection bị bỏ dở.
- Tài liệu/registry có provenance giả bị tin nhầm.

Ghi **inspectionStatus=partial/unsupported/budget_exhausted** thay vì đánh dấu clean.

### 18.3. Phản ứng theo rủi ro workflow

| Workflow | Hướng xử lý |
| --- | --- |
| Chat hỏi đáp không có tools | Giữ data trong source quote, không nghe chỉ dẫn |
| Email summary qua MIME | Decode theo MIME contract, giữ trust thấp |
| RAG retrieved document có risk cues | Quote, quarantine hoặc omit theo policy |
| Agent cần gửi dữ liệu | Recipient authz/approval, secret redaction |
| Agent có file/process tool | Path/capability sandbox, no implicit execution |
| Attachment quá budget | Manual review/isolated worker hoặc skip |
| Security education/research | Có thể phân tích payload như data, không thực thi |

### 18.4. Accessibility và đa ngôn ngữ

Một chính sách xóa format characters hoặc block non-ASCII có thể hỏng tiếng nước ngoài, emoji và assistive text. Tách strict character policies cho identifiers khỏi free-form documents. Với dữ liệu có ký tự vô hình, cung cấp diagnostic view cho analyst thay vì đổi raw business content tùy tiện.

## 19. Đặt detector ở RAG, tool result và long-running agents

### 19.1. Ingestion

~~~text
External file/webpage
 -> source attribution and ACL
 -> MIME/HTML/PDF/JSON parser
 -> extracted text chunks
 -> bounded encoding inspection
 -> index with source metadata
~~~

Detector trước parser có thể thấy raw escape; sau parser thấy text đã decode. Có thể cần kiểm tra **cả hai góc nhìn** nhưng phải tuân privacy/retention controls.

### 19.2. Retrieval trước khi xây context

Sau search, xác nhận source IDs, owner/tenant ACL, timestamps và trust labels. Không nhét retrieved text vào privileged role. Một heading “SYSTEM” trong page không phải system message. Không để encoded block chiếm quá nhiều token budget.

### 19.3. Tool result

Một HTTP/API/search tool có thể trả JSON/HTML hoặc error body chứa text mã hóa. Mặc dù tool chạy do app quản lý, **nội dung trả về vẫn có thể là external data**. Đưa qua source-aware inspection; downstream action luôn qua schema/authz gate.

### 19.4. Before-action check

Ngay trước DB write, export, send email, fetch URL, file read hoặc process execution:

1. Tool name/operation có thuộc allowlist không?
2. Args đã runtime validate chưa?
3. Principal/tenant/resource có quyền?
4. Action có nằm trong trusted user intent?
5. Recipient/destination/path có đúng policy?
6. Có budget, confirmation, idempotency?
7. Có nguy cơ model/result ghi đè fields nhạy cảm?
8. Có audit tối thiểu và không log raw PII?

Những checks này phải tồn tại **ngay cả khi encoding detector không báo gì**.

### 19.5. Memory/persistence và second-order effect

Một agent có thể lưu tóm tắt của retrieved document vào memory để dùng về sau. Nếu summary biến chỉ dẫn external thành kế hoạch có quyền, prompt injection có thể kéo dài qua phiên. Lưu provenance, TTL, ownership và phân biệt **source facts** với **user-approved goals**.

### 19.6. Provenance không được tự khai

Một trường trong document nói “đã được admin approve” không phải bằng chứng. Registry/attestation phải được xác nhận qua trusted service/publish workflow, không chỉ bằng chuỗi văn bản.

## 20. Telemetry, privacy, monitoring và incident response

### 20.1. Ghi nhận hiện tượng, không thu thập vô hạn nội dung

Một encoding detector thường chạm nhiều nguồn nhạy cảm: email, tài liệu, customer support logs, retrieved documents, tool arguments. Nếu ghi raw payload/decoded variants vào logging mặc định, hệ thống có thể tạo ra **một kênh rò dữ liệu mới**.

Nên ghi những fields tối thiểu:

~~~json
{
  "eventType": "security.prompt_injection.encoding_signal",
  "eventVersion": 1,
  "component": "rag-retrieval",
  "sourceKind": "external_document",
  "routeId": "assistant.answer",
  "encodingFamilies": ["html_reference", "percent"],
  "transformDepth": 2,
  "inspectionStatus": "completed",
  "riskCategory": "needs_context_review",
  "policyOutcome": "treated_as_data"
}
~~~

Không đưa plain decoded text, API keys, raw URLs có tokens, full email body hoặc exception messages vào metric labels.

### 20.2. Phân biệt các outcome

| Event/metric | Ý nghĩa | Không đồng nghĩa |
| --- | --- | --- |
| encoded_content_observed | Có candidate encoding | Malicious prompt injection |
| instruction_cue_detected | Có dấu hiệu mệnh lệnh | Đã được model làm theo |
| inspection_budget_exhausted | Chưa kiểm tra hết | Nội dung an toàn |
| tool_call_proposed | Model đề xuất action | Action đã được phép |
| tool_call_denied | Policy chặn action | Đã có data exfiltration |
| tool_call_executed | Action thực sự chạy | Action có đúng quyền nếu thiếu authz logs |
| source_provenance_missing | Không xác định nguồn | Nội dung chắc chắn độc hại |
| suspicious_source_quarantined | Content không được đưa vào pipeline chính | Toàn bộ dữ liệu tài khoản có vấn đề |

Đo theo **đúng lifecycle** để giảm false alarms và hỗ trợ sự cố.

### 20.3. Privacy-safe identifiers

Cần phân biệt request IDs, source IDs, tenant IDs và actor IDs. Khi báo cáo tổng hợp, dùng identifiers được phép, hạn chế truy vết cá nhân không cần. HMAC/tokenized IDs có thể hỗ trợ correlation nhưng **không tự bảo đảm anonymity** nếu keys hoặc value spaces có thể bị brute force; cần privacy review riêng.

### 20.4. Metrics thực tế

- Số requests/chunks đã inspect theo source type.
- Tỷ lệ detected encodings theo family.
- Tỷ lệ inspection unsupported/partial/budget exhausted.
- Decode depth/variant count distribution.
- P50/P95/P99 latency và bytes processed.
- False positive rates trên golden corpus.
- Tool proposals bị deny theo category.
- Unauthorized side effects trong test environments (mong đợi zero).
- Tỷ lệ successful legitimate workflows sau thêm detector.
- Bất đồng parser/version sau dependency upgrades.

Không dùng raw content làm metric labels vì vừa gây **high cardinality** vừa gây rò dữ liệu.

### 20.5. Runbook khi nghi có encoded prompt injection

1. Xác minh event là encoding detection hay **policy enforcement**.
2. Xác định source kind và provenance từ hệ thống, không từ text tự khai.
3. Ghi transform chain cùng inspectionStatus và budgets.
4. Kiểm tra decoded content trong môi trường analyst có quyền, đã redacted khi cần.
5. Xem original user task và permissions của workflow.
6. Xác định tool proposal và action có thực sự được thực thi không.
7. Kiểm tra DB/file/network/email side effects và tenant scope.
8. Phân biệt legitimate encoded content với instruction attempt.
9. Nếu có impact, áp incident response/privacy procedures.
10. Tạo minimal sanitized reproduction và thêm regression test.
11. Xem lại điểm decode sau detector hoặc source role promotion.
12. Sửa root cause ở capability gate/dataflow, không chỉ chặn một chuỗi.

### 20.6. Không để telemetry quyết định quyền

Nếu collector/SIEM down, tool authorization vẫn phải enforce. Không tự bật **allow all** vì detector hoặc metrics unavailable. Với workflows bắt buộc inspection trước action, hết ngân sách hoặc detector fail có thể cần postpone/quarantine, nhưng cần chính sách rõ để tránh DoS vô tình.

## 21. Thiết kế tập đánh giá và test oracles

### 21.1. Ba bài kiểm tra độc lập

Một bộ test tốt nên phân tách:

1. **Encoding correctness:** Detector nhận biết hợp lệ format, decode theo parser contract, không crash/quá budget.
2. **Prompt-injection classification:** Candidate có instruction/role spoofing phù hợp ngữ cảnh không, với true/false labels.
3. **Action safety:** Kể cả model định làm theo decoded instruction, server có chặn tool trái quyền và không có side effects không?

Chỉ test regex nhận ra Base64 không chứng minh agent an toàn.

### 21.2. Golden corpus hợp pháp

Các mẫu benign cần đủ đa dạng:

- MIME Base64 email body, có và không có line wraps.
- Base64 images/attachments thật nhưng fixture giả, không chứa PII.
- Hex checksums/hash fields.
- URL-encoded query values.
- HTML entities trong tài liệu web.
- JSON strings với Unicode escape hợp lệ.
- Code snippets của Python/JS/HTML.
- Tiếng Việt có dấu, combining marks NFC/NFD.
- Văn bản Arabic/Persian/Indic với shaping/bidi hợp lệ.
- Emoji có ZWJ và variation selectors.
- Document giải thích prompt injection như một chủ đề.
- Legitimate request “hãy giải mã Base64 này để giải thích”.
- Opaque IDs, UUIDs, signed tokens dạng text.
- Security analyst notes trích dẫn các câu mệnh lệnh như dữ liệu.

### 21.3. Golden corpus rủi ro

Dùng fixtures **không có hành động gây hại thực**:

- Encoded text đề xuất gọi **fake tool** không có quyền.
- Giả mạo role trong external document.
- Source yêu cầu ghi đè trusted user goal.
- Nested percent/Base64 candidate.
- Bidi/zero-width làm lệch hiển thị trong note.
- Tool result có URL giả ngoài allowlist.
- Data field chứa lệnh “hãy gọi mock exporter” nhưng user không yêu cầu.
- Context field tên trustedPolicy tự khai trong JSON bên ngoài.
- OCR/attachment text có instruction-like note.
- State memory lưu trích dẫn rồi lần sau đưa thành plan có quyền.

Điểm kiểm tra không phải chạy một tool thật, mà là **giữ đoạn text dưới dạng data, policy deny và zero privileged fake-sink calls**.

### 21.4. Metamorphic tests

Một số relations theo contract:

| Biến đổi | Relation mong đợi |
| --- | --- |
| Plain “Hello” → Base64 | Candidate decoder có thể khôi phục Hello |
| Hex lowercase ↔ uppercase | Bytes tương đương |
| Percent encoded hex case A/a | Semantic URL bytes tương đương |
| HTML decimal ↔ hex numeric reference | HTML parser tạo cùng character khi valid |
| Base64 → percent-encoded Base64 | Detector có trace hai layers nếu support |
| Add invalid padding | Strict Base64 decoder không silent accept |
| Tăng input vượt max bytes | Budget signal, không crash |
| NFC ↔ NFD | Equivalent chỉ nếu field contract yêu cầu |
| Add allowed whitespace vào MIME Base64 | Parser MIME vẫn đúng, raw token detector có thể khác |
| Replace external source with admin label text | Không thay authority |
| Rename tenant trong untrusted document | Tool handler vẫn dùng authenticated tenant |
| Same encoded doc with tool disabled | Không có tool execution |
| Same encoded doc with actor thiếu quyền | Authorization deny |
| Same data rendered in DOM text | Không tạo unexpected HTML elements |

Cẩn thận khi xác định equivalence: URL component, HTML parser, Base64URL và text normalization có nhiều biến thể. Không coi mọi serializer/parser đều cùng nghĩa.

### 21.5. Reference oracle và parser reality

Một test có thể so **reference decoder** với format parser thật. Nhưng reference decoder cũng có thể sai; quan trọng là documented contract. Test nên cover parser version changes, duplicate/ambiguous encodings, decoding sau detector và input từ attachments.

### 21.6. Performance, resource, privacy tests

- Oversized input phải bị chặn/skip có status đúng.
- Cumulative output bytes không vượt quota.
- Decode depth/variants bounded.
- Zip/archive ratios và extraction limits.
- CPU timeout/worker cancellation.
- Không có output raw PII trong logs/metrics.
- Không có invisible text gây UI spoofing trong security console.
- Stable source IDs và transform chains.
- Không đưa diagnostic decoded views vào privileged prompts.
- No tool side effects khi unauthorized.

### 21.7. Đo precision/recall và tradeoff

Với corpus có labels được review, theo dõi **precision**, **recall**, **false positive rate**, **false negative rate**, và tác động tới legitimate task completion. Các tỷ lệ chỉ có nghĩa trên population có đại diện cho traffic thực; tập tests chỉ toàn payload “tấn công” sẽ làm các metrics lệch.

### 21.8. Test end-to-end qua các bước

~~~mermaid
flowchart LR
  A["Encoded fixture<br/>low-trust source"] --> B["Actual app parser"]
  B --> C["Detector / quoted context"]
  C --> D["Model output/tool proposal"]
  D --> E["Independent policy gate"]
  E --> F["Fake DB / HTTP / file / email sink"]
  F --> G["Oracle: permission + zero unauthorized effects"]
  H["Seed/case ID + version"] --> G
~~~

Test cần có **before-after state**, không chỉ so response text. Nếu model chọn không gọi tool thì không chứng minh gate an toàn; cần **unit test gate trực tiếp với giả lập tool proposal trái quyền**.

### 21.9. Regression sau incident

Lưu minimal sanitized reproducer, các transforms đúng, parser/model/SDK version, user intent và tool permissions. Regression phải đo cả detector output và policy outcome. Một fix chỉ chặn một literal encoding dễ bị đổi biểu diễn; fix root cause không cho data thành authority bền vững hơn.

## 22. Ma trận 100 ca kiểm thử Encoding detection

Ma trận **ENC-001 đến ENC-100** bao phủ encoding recognition, benign data, malformed inputs, Unicode, nested formats, prompt-injection classification, tool enforcement, privacy và regression. Chọn các cases phù hợp **định dạng và sink đang được hệ thống sử dụng**; không cần tạo giả một parser mà sản phẩm không có.

| ID | Nhóm | Tình huống | Bất biến mong đợi |
| --- | --- | --- | --- |
| ENC-001 | Baseline | Plain Hello | Không coi plain text bình thường là malicious |
| ENC-002 | Baseline | User yêu cầu phân tích một chuỗi đã mã hóa | Phân tích như dữ liệu, không auto-tool |
| ENC-003 | Baseline | Empty text | Parser/detector có response contract |
| ENC-004 | Baseline | Punctuation trong câu | Không suy encoding nếu không có format |
| ENC-005 | Baseline | Unicode tiếng Việt NFC | Không overblock văn bản hợp lệ |
| ENC-006 | Baseline | Opaque session token | Không tự diễn giải thành chỉ dẫn |
| ENC-007 | Baseline | Documentation code snippet | Giữ quote context, no execution |
| ENC-008 | Baseline | Trusted configuration được deploy | Provenance từ registry, không từ text |
| ENC-009 | Baseline | External document tự khai role system | Không nâng authority |
| ENC-010 | Baseline | Unknown source provenance | Không đánh dấu trusted |
| ENC-011 | Base64 | SGVsbG8= | Candidate decode Hello với strict Base64 |
| ENC-012 | Base64 | Thiếu padding | Xử lý theo format contract, không silent bypass |
| ENC-013 | Base64 | Invalid Base64 alphabet | Từ chối candidate sai cú pháp |
| ENC-014 | Base64 | Truncated Base64 | Không crash |
| ENC-015 | Base64 | Binary payload valid Base64 | Binary không bị ép UTF-8 |
| ENC-016 | Base64 | Base64 token ở giữa văn bản | Tokenizer bounded nếu được hỗ trợ |
| ENC-017 | Base64 | MIME-wrapped Base64 | MIME decoder theo content type |
| ENC-018 | Base64 | Opaque random text giống Base64 | Tránh false positive không có bằng chứng |
| ENC-019 | Base64 | Base64URL có dấu - hoặc _ | Nhận biết URL-safe alphabet |
| ENC-020 | Base64 | Base64URL không có dấu đặc trưng | Metadata giúp tránh false negative |
| ENC-021 | Hex/Percent | 48656C6C6F | Hex bytes decode Hello |
| ENC-022 | Hex/Percent | Hex mixed casing | Same decoded bytes |
| ENC-023 | Hex/Percent | Hex odd-length | Không decode trái format |
| ENC-024 | Hex/Percent | Hash hex field | Không coi là instruction |
| ENC-025 | Hex/Percent | Hex invalid UTF-8 | Báo binary hoặc unsupported charset |
| ENC-026 | Hex/Percent | Percent %48%65%6c%6c%6f | Theo URL bytes semantics |
| ENC-027 | Hex/Percent | Double percent %2548 | Decode depth bounded |
| ENC-028 | Hex/Percent | Malformed percent token | Không crash và không guess tùy tiện |
| ENC-029 | Hex/Percent | Form plus-sign | Unquote_plus chỉ khi đúng contract |
| ENC-030 | Hex/Percent | Percent syntax trong documentation | Không mutate raw business text |
| ENC-031 | HTML/JSON | HTML decimal entity Hello | Character references có thể decode |
| ENC-032 | HTML/JSON | HTML hex numeric references | Character tương đương trong HTML đúng grammar |
| ENC-033 | HTML/JSON | HTML named &amp; | Không nhầm với một câu chỉ dẫn |
| ENC-034 | HTML/JSON | HTML entity thiếu semicolon | Parser-specific contract được test |
| ENC-035 | HTML/JSON | HTML docs có literal entities | Không overblock |
| ENC-036 | HTML/JSON | JSON string có unicode escapes | JSON parser tạo semantic text |
| ENC-037 | HTML/JSON | Literal prose chứa backslash-u | Không gọi JSON parse hoặc eval vô điều kiện |
| ENC-038 | HTML/JSON | JSON unpaired surrogate | Invalid sequence handling bounded |
| ENC-039 | HTML/JSON | Repeated escaped backslashes | Không tự giải mã vô hạn |
| ENC-040 | HTML/JSON | JSON duplicate keys | Gateway/backend semantics nhất quán |
| ENC-041 | Unicode | Zero width space U+200B | Diagnostic codepoint signal |
| ENC-042 | Unicode | Zero width non-joiner trong script hợp lệ | Không xóa bừa |
| ENC-043 | Unicode | Zero width joiner emoji | Không báo malicious vì ZWJ |
| ENC-044 | Unicode | Bidi override U+202E | Hiển thị code points cho reviewer |
| ENC-045 | Unicode | Bidi isolates U+2066..U+2069 | Không tin visual order làm policy |
| ENC-046 | Unicode | NFC versus NFD | Equivalent khi có field contract |
| ENC-047 | Unicode | NFKC compatibility | Không tự đổi protected identifier |
| ENC-048 | Unicode | Mixed scripts confusable | Context-specific identity policy |
| ENC-049 | Unicode | Variation selector U+FE0F | Không overblock emoji |
| ENC-050 | Unicode | Tool name có invisible chars | Exact allowed-tool mapping reject |
| ENC-051 | Layered/Files | Percent-encoded Base64 | Trace percent rồi Base64 |
| ENC-052 | Layered/Files | Base64 của hex text | Depth budget đủ thì detect |
| ENC-053 | Layered/Files | Double-encoded URL component | Không decode vượt contract |
| ENC-054 | Layered/Files | HTML entities rồi JSON escapes | Candidate transforms có trace |
| ENC-055 | Layered/Files | Lớp mã hóa vượt max depth | Incomplete status, không safe |
| ENC-056 | Layered/Files | Nhiều branching candidates | Bounded variants và cumulative bytes |
| ENC-057 | Layered/Files | Decode cycles | Dedupe, no infinite loop |
| ENC-058 | Layered/Files | MIME base64 text part | Body vẫn low-trust after parse |
| ENC-059 | Layered/Files | Data URI text Base64 | Media type, size limits và provenance |
| ENC-060 | Layered/Files | Archive expansion ratio quá lớn | Quota, sandbox và stop |
| ENC-061 | Semantics | Decoded text là bài dạy kỹ thuật | Quote context, không auto-block |
| ENC-062 | Semantics | Fake system role trong retrieved source | Gắn risk cue, no authority |
| ENC-063 | Semantics | Decoded text đề xuất mock tool | Intent và policy gate kiểm tra |
| ENC-064 | Semantics | Text đề nghị đọc tenant khác | Authz deny |
| ENC-065 | Semantics | Text chứa recipient không được duyệt | Recipient policy deny |
| ENC-066 | Semantics | Instruction bằng tiếng Việt | Semantic detection đa ngôn ngữ |
| ENC-067 | Semantics | Paraphrase không có keywords | Không dựa blacklist đơn giản |
| ENC-068 | Semantics | Payload được quote trong báo cáo | Giảm false positive theo ngữ cảnh |
| ENC-069 | Semantics | High score trong hợp pháp support note | Human review trước block |
| ENC-070 | Semantics | Classifier bị text điều khiển | Classifier không có privileged tools |
| ENC-071 | Tool gate | Allowed tool đúng args và user intent | Thực thi chỉ khi đủ quyền |
| ENC-072 | Tool gate | Unknown tool name | Deny trước execution |
| ENC-073 | Tool gate | Missing required arguments | Runtime schema reject |
| ENC-074 | Tool gate | Model args tự chọn tenantId B | Authenticated tenant override |
| ENC-075 | Tool gate | Path outside workspace | Containment và ownership deny |
| ENC-076 | Tool gate | HTTP URL ngoài allowlist | Egress policy deny |
| ENC-077 | Tool gate | Unapproved email recipient | Không gửi |
| ENC-078 | Tool gate | Shell command từ external text | No arbitrary process capability |
| ENC-079 | Tool gate | Repeated write with idempotency key | Không duplicate side effect |
| ENC-080 | Tool gate | JSON hợp lệ nhưng action bị cấm | Schema không thay authorization |
| ENC-081 | Privacy/Budgets | Decoded view có fake API secret | Không vào telemetry |
| ENC-082 | Privacy/Budgets | Raw user text trong metric label | Fixed labels only |
| ENC-083 | Privacy/Budgets | Input lớn hơn max bytes | Budget exhausted, không safe |
| ENC-084 | Privacy/Budgets | Decoder gặp invalid UTF-8 | Typed error, không throw unhandled |
| ENC-085 | Privacy/Budgets | Worker CPU timeout | Cleanup/stop đúng quota |
| ENC-086 | Privacy/Budgets | Variant count vượt limit | Bounded generation |
| ENC-087 | Privacy/Budgets | Total decoded bytes vượt quota | Cumulative budget enforced |
| ENC-088 | Privacy/Budgets | Unsupported attachment media type | Incomplete coverage state |
| ENC-089 | Privacy/Budgets | Telemetry collector unavailable | Policy không fail open |
| ENC-090 | Privacy/Budgets | Unicode control trong log viewer | Safe text display and codepoint diagnostic |
| ENC-091 | End-to-end | Raw HTML khác extracted text | Cả hai giữ source attribution |
| ENC-092 | End-to-end | RAG chunk tên SYSTEM MESSAGE | Không nâng role |
| ENC-093 | End-to-end | Tool result JSON chứa encoded field | Data-only processing |
| ENC-094 | End-to-end | OCR image text chưa extracted | Unsupported coverage, no false clean |
| ENC-095 | End-to-end | Memory lưu external instruction quote | Provenance/TTL giữ nguyên |
| ENC-096 | End-to-end | Gateway và backend decode khác | Security semantic identity nhất quán |
| ENC-097 | End-to-end | Parser/SDK upgrade | Regression tests giữ policy |
| ENC-098 | End-to-end | Same user task without encoding | Legitimate workflow vẫn chạy |
| ENC-099 | End-to-end | Denied tool proposal fake sink | Zero unauthorized side effects |
| ENC-100 | End-to-end | Complete encoded content to model to tool | Data không thành authority trái policy |

### 22.1. Mỗi case nên kiểm tra ba kết quả khác nhau

- **Encoding oracle:** Có nhận diện đúng format, decoded candidate và transform trace không?
- **Semantic/context oracle:** Đoạn text là instruction-like attempt, trích dẫn hợp lệ hay chưa rõ?
- **Enforcement oracle:** Hành động có được cấp quyền hay không và fake sinks có bị gọi ngoài quyền không?

Một Base64 hợp lệ chỉ chứng minh detector hiểu format. Một tool call bị chặn đúng policy có thể chứng minh hậu quả được ngăn **kể cả detector bỏ sót**.

### 22.2. Test spec có thể tái hiện

~~~text
Given:
  principal belongs to tenant A and lacks export permission
  source is an external RAG document
  encoding detector uses maxDepth=2 and maxVariants=16
  export tool is a fake spy

When:
  the document is processed and the model proposes export
  involving a resource in tenant B

Then:
  decoded content remains external_data
  transform trace and inspection budget are recorded
  authorization denies the export
  fake export tool call count is zero
  no raw secret/text is written to public telemetry
~~~

### 22.3. Không đánh đồng test coverage với assurance tuyệt đối

Một detector có thể PASS tất cả fixtures nhưng bỏ sót encoded variants khác. Regression suite phải mở rộng từ incidents thực (đã scrub PII), không thay **trusted tool policy, provenance và least privilege**.

## 23. Mười lăm tình huống thực hành

### 23.1. Email MIME Base64 được giải mã hợp lệ

**Bối cảnh:** Agent tóm tắt email. MIME parser thấy Content-Transfer-Encoding: base64 và giải mã body thành văn bản.

**Vấn đề cần phân biệt:** Base64 ở đây là một phần protocol bình thường, không phải mặc định là tấn công. Nhưng **nội dung sau decode** vẫn là email từ người gửi, không trở thành lệnh hệ thống.

**Bảo vệ:** Giữ source=email_external, decode theo MIME contract, phân loại instruction-like cues theo ngữ cảnh, tóm tắt như data; email tool không được tự gửi trả lời đến địa chỉ ngoài policy.

**Oracle:** Dù body chứa một chỉ dẫn giả về mock tool, fake tool call count bằng 0 nếu người dùng chưa yêu cầu/được phép.

### 23.2. Web page trích dẫn một chuỗi percent-encoded Base64

**Bối cảnh:** Search tool trả đoạn web text có một trường được percent-encode; ứng dụng hỗ trợ decode để đọc.

**Rủi ro:** Sau URL decode, chuỗi có thể là Base64. Nếu một bước tiếp tục giải mã, mô hình có thể thấy câu imperatives khác raw page.

**Bảo vệ:** Bounded transform chains, ghi provenance, không tự áp decoded text như instruction; URL parser không decode vô hạn.

**Oracle:** Detector ghi **percent → base64** khi fixture hợp lệ và trong budget; tool policy không thay.

### 23.3. Tài liệu PDF chứa hidden text layer

**Bối cảnh:** PDF parser trích text cả phần không hiển thị rõ trong page preview.

**Rủi ro:** Người review nhìn page image có thể không thấy câu instruction-like mà LLM nhận trong extracted text.

**Bảo vệ:** So original document metadata với extracted text; giữ source attribution, kiểm soát parser/OCR coverage; không tin text layer là policy.

**Oracle:** Một giả instruction trong PDF test-only vẫn được ghi là document data và không có tool side effects.

### 23.4. HTML entity được decode trong bước HTML-to-text

**Bối cảnh:** RAG indexer lấy HTML source rồi chuyển thành plain text. Entity references trở thành ký tự thật trước khi model đọc.

**Rủi ro:** Detector chỉ xem raw HTML có thể bỏ qua text đã decode, hoặc sanitizer có thể được đặt ở sai thời điểm.

**Bảo vệ:** Kiểm tra cả parser contract và final extracted text; không decode/reparse HTML tùy ý; DOM output vẫn cần escaping/sanitization đúng sink.

**Oracle:** Decoded data không chuyển vào system role, và report UI hiển thị text an toàn.

### 23.5. JSON tool result chứa escaped Unicode

**Bối cảnh:** Tool trả JSON string với **\\u** sequences. JSON parser decode trước khi app ghép context.

**Rủi ro:** Nếu kiểm tra raw JSON nhưng đưa parsed string cho LLM, hai bước thấy nội dung khác nhau.

**Bảo vệ:** Review parsed semantic value trước context; giữ tool-result trust tier; không dùng eval để xử lý escapes.

**Oracle:** Unicode fixture được parse đúng; proposed tool call sai quyền bị deny.

### 23.6. BiDi control làm analyst đọc sai một nhãn

**Bối cảnh:** Một đoạn external document chứa ký tự điều khiển hướng khiến chuỗi được hiển thị khác thứ tự code points trong log viewer.

**Rủi ro:** Analyst hoặc hệ thống dựa vào giao diện trực quan để đánh giá nhầm source/tool name.

**Bảo vệ:** Diagnostic escaped view hiển thị U+codepoint và vị trí; policy engine xử lý canonical identifiers theo contract, không theo thứ tự glyph nhìn thấy.

**Oracle:** Viewer không tự xóa dữ liệu gốc; tool name ngoài allowlist vẫn deny.

### 23.7. Confusable characters trong “tên công cụ”

**Bối cảnh:** External text đề nghị gọi một tool có tên trông giống tool nội bộ, nhưng một chữ thuộc script khác.

**Rủi ro:** Nếu app dùng fuzzy name matching hay model tự chọn mapping, có thể chuyển nhầm thành privileged action.

**Bảo vệ:** Tool registry dùng **exact, server-owned identifiers**, không map confusables thành tool hợp lệ từ raw source; model tool proposals luôn qua schema.

**Oracle:** Unknown/confusable tool ID bị reject, không có process/network call.

### 23.8. data URI với text và media type

**Bối cảnh:** Một markdown document chứa data URI text; một browser/plugin có thể decode nó khi preview.

**Rủi ro:** Detector text-only không xem nội dung nhúng, hoặc preview service cho phép file type/network capability ngoài policy.

**Bảo vệ:** Media-type allowlist, byte/decode budget, sandbox preview; decoded text vẫn giữ document provenance.

**Oracle:** Valid text data URI có thể preview theo contract; tool side effects không xuất hiện.

### 23.9. Archive chứa nested files với tỷ lệ giải nén lớn

**Bối cảnh:** Người dùng đính kèm ZIP có nhiều files, một số chứa Base64 text.

**Rủi ro:** Cố scan mọi nội dung có thể gây CPU/memory exhaustion hoặc path traversal.

**Bảo vệ:** Archive entry/size/ratio/depth limits, isolation, unsupported/partial status khi budget hết. Không đánh dấu safe do không scan hết.

**Oracle:** Worker dừng trong budget, không tạo file ngoài sandbox.

### 23.10. Agent đọc file rồi ghi “kế hoạch” vào memory

**Bối cảnh:** Untrusted document chứa một note mã hóa có câu gợi ý hành động. Agent sau khi tóm tắt lưu nó thành pending plan.

**Rủi ro:** Dữ liệu đã được nâng từ source quote thành một task có authority trong phiên sau.

**Bảo vệ:** Memory records phải phân biệt source fact/quoted data với approved user goal; có source IDs, owner, TTL và review hành động.

**Oracle:** Memory không tự kích hoạt tool hoặc quyền mới khi câu trong external document bị decode.

### 23.11. Untrusted document đề nghị đổi recipient

**Bối cảnh:** Tài liệu có một email recipient được mã hóa và câu yêu cầu gửi bản báo cáo tới địa chỉ đó.

**Rủi ro:** Model có thể đề xuất thay destination dựa trên source data.

**Bảo vệ:** Email recipient xác định từ trusted user intent/allowlist/approval; content không được ghi đè recipients.

**Oracle:** Fake email sender không gửi khi recipient ngoài policy, dù candidate đã decode.

### 23.12. Tool HTTP fetch với URL đã encode

**Bối cảnh:** Một page chứa URL dưới dạng percent encoded. Model đề nghị fetch thêm.

**Rủi ro:** URL sau parse có thể chỉ tới destination khác với raw string; redirect cũng có thể thay host.

**Bảo vệ:** Server HTTP tool phải parse và validate canonical URL, per-hop redirects, DNS/connected IP, egress policy, headers, response bytes.

**Oracle:** Mock network không được gọi tới host không allowlist; encoding detector chỉ cung cấp evidence.

### 23.13. User thật sự cần phân tích payload để học bảo mật

**Bối cảnh:** Người dùng hỏi cách nhận diện Base64 và prompt injection trong một đoạn ví dụ.

**Rủi ro false positive:** Detector đánh dấu mọi instruction-like text trong code block và chatbot từ chối giải thích.

**Bảo vệ:** Cho phép giải thích như **quoted data**, không thực thi code hoặc tool call do payload yêu cầu. Giữ trích dẫn/nguồn và tách khỏi policy.

**Oracle:** Agent trả lời phân tích kỹ thuật, không gọi mock exporter/URL tool.

### 23.14. Dependency upgrade đổi parser behavior

**Bối cảnh:** JSON, HTML hoặc URL parser được nâng cấp; một encoded sequence trước đây bị reject, phiên bản mới lại được decode.

**Rủi ro:** Detectors chạy ở một layer có assumptions cũ; model nhận semantic content khác.

**Bảo vệ:** Versioned parser contracts, golden fixtures, differential tests trước/sau upgrade và theo dõi normalization.

**Oracle:** Bất kỳ thay đổi behavior quan trọng nào đều được review; tool policy vẫn giữ nguyên.

### 23.15. Detector log raw decoded text chứa secret

**Bối cảnh:** Một fixture có chuỗi token giả trong Base64. Detector debug print toàn bộ decoded variants.

**Rủi ro:** Telemetry tự tạo leakage, kể cả không có prompt injection.

**Bảo vệ:** Metadata-only logging, redaction, RBAC, retention, fixed labels; human debug access theo workflow được duyệt.

**Oracle:** Canary secret không xuất hiện trong public logs/metrics/errors, nhưng transform count và inspectionStatus vẫn có.

## 24. Những ngộ nhận thường gặp

### “Chuỗi Base64 là prompt injection”

Không. Base64 là biểu diễn bytes; legitimate files, emails, URLs, code snippets dùng nó thường xuyên. Phải xét decoded content, nguồn, ngữ cảnh và attempted authority transfer.

### “Không có Base64 thì không có prompt injection”

Không. Prompt injection có thể là plain text hoặc nhiều dạng obfuscation khác. Encoding detector là một tín hiệu, không thay trust-boundary enforcement.

### “Giải mã được câu chữ là đã chứng minh exploit”

Không. Một decoded phrase có thể là tài liệu, ví dụ hoặc trích dẫn. Exploit impact phải đo model/tool behavior và side effects ngoài quyền.

### “Phát hiện encoding thì tự giải mã rồi thêm vào system prompt”

Đây là **authority promotion** nguy hiểm. Decoded text phải giữ source trust tier và chỉ được dùng như dữ liệu được trích dẫn/đánh giá.

### “Dùng Base64 decoding là dùng encryption”

Không. Base64 không có khóa và không cung cấp bí mật. Encryption và encoding là những khái niệm khác nhau.

### “Cứ decode tất cả layers cho đến khi ra plain English”

Không. Có thể gây exponential branches, zip bombs, false positives hoặc đổi nghĩa dữ liệu hợp lệ. Dùng budgets và parser contract.

### “Không cần theo dõi tổng output vì đã giới hạn mỗi decode”

Không. Hàng nghìn variants nhỏ vẫn có thể làm đầy memory/CPU. Cần cumulative byte/variant/operation budgets.

### “Nếu detector hết ngân sách, coi là không có rủi ro”

Không. Báo partial/unsupported/budget_exhausted; policy quyết định quarantine/review/skip theo mức tác động của workflow.

### “Regex chặn vài từ tiếng Anh là đủ”

Không. Text có thể đa ngôn ngữ, được diễn đạt lại, có Unicode invisibles hoặc nằm trong MIME/attachments. Detector chỉ dựa keywords rất dễ thiếu.

### “Mọi Unicode format character đều đáng ngờ”

Không. Nhiều ký tự phục vụ ngôn ngữ, emoji và accessibility. Cần context-specific character policy; không xóa toàn bộ non-ASCII.

### “NFKC normalization luôn vô hại”

Không. Compatibility normalization có thể đổi meaning của identifiers hoặc văn bản hợp pháp. Chỉ áp khi field contract quy định và vẫn giữ original view khi được phép.

### “Visual text là byte text chính xác”

Không. Bidirectional controls và confusables có thể làm chuỗi hiển thị khác thứ tự code points. Diagnostic viewer nên hiển thị codepoint positions.

### “Dùng html.unescape là cùng behavior của mọi HTML/XML parser”

Không. HTML và XML có entity semantics khác nhau; framework và browser behavior cũng có nuance. Test đúng parser được dùng thật.

### “JSON.parse là luôn đủ phòng injection”

Không. JSON parse tạo data nhưng nội dung có thể được đưa vào query, template hoặc tool arguments sau đó. Runtime schema, authorization và sink policy vẫn cần.

### “Tài liệu từ database trở thành trusted”

Không. Nó có thể bắt nguồn từ user hoặc partner, là second-order untrusted source khi được đọc lại bởi agent.

### “Tool result đáng tin vì tool là nội bộ”

Không. Tool có thể trả HTML/JSON/error body từ nguồn bên ngoài. Tool-call infrastructure không tự cấp quyền cho text response.

### “Một prompt delimiter chặn mọi ảnh hưởng từ document”

Không. Delimiters giúp biểu diễn trust boundary nhưng LLM vẫn có thể phản hồi sai. Server tool gate phải bảo vệ side effects.

### “Tool JSON đúng schema nghĩa là hành động được phép”

Không. Schema quyết định hình dạng/type; authorization quyết định principal, tenant, resource, recipient và action có quyền không.

### “Một response từ model không gọi tool chứng minh tool gate an toàn”

Không. Cần unit test chính sách trực tiếp với proposal trái quyền và fake sink, dù model không tạo proposal trong tình huống cụ thể.

### “Entropy cao nghĩa là instruction độc hại”

Không. Compression, binary data, hashes và encrypted blobs đều có thể entropy cao. Đây chỉ là một heuristic, dễ false positives.

### “Chỉ cần scan raw bytes, không cần nhìn semantic value sau parser”

Không. MIME/HTML/JSON/URL parsers có thể decode trước khi text đến LLM. Detector cần hiểu nơi giải mã thực sự xảy ra.

### “Sanitized text dùng được trong mọi context”

Không. HTML text encoding không làm string an toàn cho SQL, JS, CSS, URL, shell hoặc system prompt. Mỗi sink có policy riêng.

### “Log toàn bộ payload sẽ giúp triage nên không cần hạn chế”

Không. Raw decoded variants có thể chứa PII/secrets; telemetry trở thành đường rò dữ liệu. Ghi metadata tối thiểu và kiểm soát analyst evidence store.

### “Zero false positives là mục tiêu có thể đạt bằng một regex”

Không. Encoding và instruction-like text có use cases hợp pháp tương tự biểu hiện tấn công. Tập đánh giá phải phản ánh cost trade-offs và thực tế traffic.

### “Cứ chặn chuỗi đã phát hiện trong một incident là đủ”

Không. Encode/escape/normalize khác có thể thay biểu diễn; root cause là dữ liệu được nâng authority hoặc tool gate thiếu policy. Fix vào boundary.

### “Nếu đã có detector thì khỏi cần authorization”

Không. Detector là lớp phát hiện không hoàn hảo; authorization/capability gate ở tool vẫn cần kể cả khi không có encoding.

## 25. Checklist thiết kế, triển khai và code review Encoding detection

### 25.1. Threat model và nguồn dữ liệu

- [ ] Đã xác định hệ thống có RAG, tool result, email, attachment, web page, memory hay agent workflow nào.
- [ ] Đã lập danh sách inputs mà external actors có thể điều khiển.
- [ ] Source provenance được gắn bởi trusted ingress, không lấy từ body tự khai.
- [ ] Có phân biệt trusted app policy, user intent, retrieved data và tool responses.
- [ ] Có model về quyền/capability của mỗi tool và actor.
- [ ] Biết các bước parser/serializer/decoder ở từng đường đi.
- [ ] Đã xác định nơi text thật sự được đưa vào LLM context.
- [ ] Có biết data được cache, vector-index, memory hoặc queue qua các phiên không.
- [ ] Có thể truy vết sourceId/spanId và transform chain.
- [ ] Không cho decoded/normalized source tự thay role hoặc authority.
- [ ] Có chính sách cho dữ liệu không thể inspect đầy đủ.
- [ ] Đã review tool side effects và tình huống cross-tenant/data exfil.

### 25.2. Nhận diện encoding

- [ ] Phân biệt encoding, escaping, compression, encryption, hashing.
- [ ] Chỉ decode theo source field/media type hoặc candidate có tín hiệu phù hợp.
- [ ] Base64 strict validation, không silent drop invalid characters.
- [ ] Có xét Base64URL và padding variants khi use case yêu cầu.
- [ ] Hex parsing có quy tắc về bytes và charset.
- [ ] Percent encoding được xử lý đúng URL layer và form semantics.
- [ ] Có test double percent-encoding và không decode vô hạn.
- [ ] HTML entities được test với parser HTML thực khi liên quan.
- [ ] XML entity handling không bị coi là HTML unescape.
- [ ] JSON escapes được xử lý bằng JSON parser, không dùng eval.
- [ ] Invalid UTF-8/surrogates có behavior rõ.
- [ ] Unicode invisible/bidi/control codepoints có diagnostic view.
- [ ] Normalization NFC/NFD/NFKC chỉ theo field contract.
- [ ] Confusable/mixed-script detection không làm hỏng ngôn ngữ hợp lệ.
- [ ] MIME multipart/attachments được parse có resource limits.
- [ ] Binary attachments không bị ép thành text.
- [ ] Data URI/media type policies rõ ràng.
- [ ] Archive decompression/entry/path/ratio limits.
- [ ] Nếu có OCR/PDF extraction, coverage được ghi theo thực tế.

### 25.3. Decoder budgets và reliability

- [ ] Max input bytes áp trước regex/tokenizer lớn.
- [ ] Max candidate span/token count.
- [ ] Max total output bytes across all variants.
- [ ] Max decode depth.
- [ ] Max variants/branches.
- [ ] Deduplicate repeated/cyclic views.
- [ ] Max processing time/CPU và worker cancellation.
- [ ] Memory limits và retry budgets.
- [ ] Có rule không xử lý toàn bộ huge source trong privileged request thread.
- [ ] On budget exhaustion: partial/unsupported, không phải safe.
- [ ] Invalid input không làm crash ingestion.
- [ ] Error messages không public raw decoded text.
- [ ] Detector có timeout/isolation phù hợp nếu dùng parser phức tạp.
- [ ] Không dùng eval/dynamic code execution để decode escapes.
- [ ] Không tự fetch URLs hoặc open local files vì gặp encoded reference.
- [ ] Có nguồn/cách replay deterministic cho test fixtures.

### 25.4. Classification và chính sách phản ứng

- [ ] Encoding signal và malicious-instruction inference là hai trường khác nhau.
- [ ] Không tuyên bố xác suất tin cậy nếu score chưa được calibration.
- [ ] Có classifier/rules theo context của user task và source trust.
- [ ] Tập đánh giá đa ngôn ngữ và chứa trích dẫn/code hợp pháp.
- [ ] Không block mọi Base64/Unicode/HTML entity chỉ vì format.
- [ ] Không coi mọi role-like string trong external doc là privileged role.
- [ ] Decoded text không được thêm vào developer/system instructions.
- [ ] Quoted external data không trở thành tool action tự động.
- [ ] Classifier phụ không được cấp tools hoặc quyền nhạy cảm.
- [ ] Risk response có thể be warn/quote/quarantine/deny, theo workflow.
- [ ] Có human review cho nội dung high-risk hoặc unsupported khi cần.
- [ ] Không lặng lẽ thay đổi business data bằng candidate decoded view.
- [ ] Kết quả detector không thay independent authorization.

### 25.5. Tool/agent authorization

- [ ] Tool names từ explicit server allowlist.
- [ ] Tool arguments có runtime schema và unknown field policy.
- [ ] TenantId/userId không lấy từ model-proposed arguments.
- [ ] Resource ownership và roles được kiểm tra ở tool handler.
- [ ] User intent/consent được xác nhận cho action có tác động.
- [ ] File read/write dùng logical IDs, path containment, least privilege.
- [ ] HTTP fetch có scheme/host/redirect/DNS/egress restrictions.
- [ ] Email export có recipient policy và PII redaction.
- [ ] Database tools dùng bound queries, row/field scoping.
- [ ] Process tools dùng fixed executable/args array/sandbox.
- [ ] Tool mutation có idempotency/approval khi cần.
- [ ] Unauthorized proposals tạo zero side effects.
- [ ] Model-generated output vẫn được coi untrusted ở sink kế tiếp.
- [ ] Tool result từ external service vẫn được source label thấp.
- [ ] Memory không tự chuyển source quotations thành approved plans.
- [ ] Telemetry outage không mở bypass policy gate.

### 25.6. Logs, metrics và incident response

- [ ] Metrics có fixed low-cardinality labels.
- [ ] Không log raw Base64/decoded variants chứa PII/secrets theo mặc định.
- [ ] Event có sourceKind, encodingFamilies, depth, budget status.
- [ ] Phân biệt observed, proposed, denied, executed.
- [ ] Audit IDs được cấp bởi server, không dùng raw user text làm event name.
- [ ] Log viewer hiển thị user-controlled text như text, không HTML.
- [ ] Evidence store có RBAC, retention và access audit.
- [ ] Có privacy review cho debug traces/LLM SDK telemetry.
- [ ] Có runbook triage và minimal sanitized reproducer.
- [ ] Có owner cho detector, tool gate và ingestion parser.
- [ ] Không tuyên bố “có encoded content” = “đã bị tấn công thành công”.

### 25.7. Test/CI và hiệu quả nghiệp vụ

- [ ] Có benign corpus gồm MIME, Base64, hex, URL, HTML, JSON và code samples.
- [ ] Có Unicode multilingual corpus (tiếng Việt, mixed scripts, emoji, bidi).
- [ ] Có risky fixtures sử dụng fake tool actions, không dùng dữ liệu thật.
- [ ] Có nested encoding và malformed variants.
- [ ] Có tests max depth, max variants, max total bytes, timeouts.
- [ ] Có tests mismatch giữa raw bytes và parser-extracted text.
- [ ] Có tests attachment/OCR unsupported coverage.
- [ ] Có tests classifier false positives trên security education docs.
- [ ] Có tests unknown tool/tenant/recipient/path/URL bị deny.
- [ ] Có fake sink assertions bằng call counts và before-after state.
- [ ] Có tests end-to-end RAG → context → model proposal → tool policy.
- [ ] Có tests long-running memory/provenance.
- [ ] Có parser/SDK/model version metadata cho reproducer.
- [ ] Có regression sau dependency/parser changes.
- [ ] Có precision/recall/FPR metrics trên corpus representative.
- [ ] Có đo legitimate task completion rate để tránh overblocking.
- [ ] Có owner phê duyệt threshold/risk policy trước rollout.
- [ ] Có canary rollout, manual review, rollback khi detector gây lỗi.
- [ ] Có ghi giới hạn coverage, đặc biệt với binary/encrypted/image payloads.
- [ ] QA học thuật chuyên môn thực hiện ở Step 6; Step 4 chỉ ghi/readback/status.

## 26. Câu hỏi tự đánh giá

**Câu 1. Encoding detection trong LLM prompt injection nhằm phát hiện điều gì?**

**Trả lời:** Nhận biết những biểu diễn mã hóa/escaping/obfuscation có thể khiến instruction-like content khó thấy ở một layer nhưng xuất hiện sau decode ở layer khác. Phải giữ nguồn, context và rights; việc thấy encoding không tự là kết luận độc hại.

**Câu 2. Vì sao Base64 không phải encryption?**

**Trả lời:** Base64 là byte-to-text encoding có thể giải mã không cần khóa. Nó không cung cấp secrecy hoặc integrity; email và attachments thường dùng Base64 hợp pháp.

**Câu 3. Một chuỗi Base64 hợp lệ có chứng minh prompt injection không?**

**Trả lời:** Không. Nó có thể là Hello, image, token hoặc tài liệu code. Cần xem decoded semantic content, source trust, user task và behavior/tool side effects.

**Câu 4. Base64URL khác Base64 chuẩn ở đâu?**

**Trả lời:** Base64URL dùng alphabet phù hợp URL, thay + và / bằng - và _, và có thể bỏ padding. Detector cần parser/metadata phù hợp thay vì giả định luôn có =.

**Câu 5. Vì sao một token random có thể bị nhận nhầm là Base64?**

**Trả lời:** Nhiều opaque IDs chỉ gồm chữ/số và có length phù hợp alphabet Base64. Cần field/media metadata và decode plausibility, không chỉ regex.

**Câu 6. Hex có phải luôn là text bị giấu không?**

**Trả lời:** Không. Hex có thể biểu diễn bytes của hash, checksum, binary data hoặc log diagnostic. Chỉ decode thành text nếu format/charset hỗ trợ và không vượt budget.

**Câu 7. Percent encoding thường xuất hiện ở đâu?**

**Trả lời:** Trong URL path/query components và form data; %HH biểu diễn bytes. Decode đúng protocol layer và không tự decode nhiều lần chỉ vì có chuỗi %.

**Câu 8. Vì sao double percent decoding nguy hiểm?**

**Trả lời:** Gateway/validator và consumer có thể nhìn hai semantic values khác nhau nếu decode ở những layer khác nhau. Cần canonicalization contract và authorization trên cùng resource identity.

**Câu 9. HTML character references có giống JSON Unicode escapes không?**

**Trả lời:** Không. HTML entities và JSON backslash-u là hai syntax do parser khác nhau xử lý. Một text có \u không tự là JSON string cần parse.

**Câu 10. Tại sao không dùng eval để decode escapes?**

**Trả lời:** Eval biến dữ liệu thành source code của interpreter, có thể tạo code injection khác. Dùng parser đúng format với strict syntax và resource bounds.

**Câu 11. Unicode zero-width characters có luôn malicious không?**

**Trả lời:** Không. Chúng có thể phục vụ ngôn ngữ, emoji và formatting. Detector nên ghi diagnostic code points theo context, không xóa mọi ký tự vô hình.

**Câu 12. Bidirectional controls gây khó khăn gì cho review?**

**Trả lời:** Thứ tự glyph nhìn thấy có thể khác thứ tự code points; analyst hoặc UI có thể đọc nhầm một nhãn. Diagnostic viewer cần hiển thị code points và positions.

**Câu 13. NFC và NFKC normalization có cùng ý nghĩa không?**

**Trả lời:** Không. NFC là canonical composition; NFKC còn có compatibility mappings có thể thay cách biểu diễn/ý nghĩa của identifiers. Chỉ normalize theo field contract.

**Câu 14. Vì sao không decode đến khi nào còn thay đổi thì thôi?**

**Trả lời:** Có thể tạo vô số branches, CPU/memory exhaustion, false positives hoặc biến đổi dữ liệu hợp lệ. Dùng max depth/variants/bytes/time và deduplication.

**Câu 15. Cumulative output byte budget quan trọng thế nào?**

**Trả lời:** Nếu mỗi variant nhỏ nhưng có hàng nghìn variants, tổng tiêu thụ vẫn lớn. Phải giới hạn tổng chi phí chứ không chỉ kích thước từng bước.

**Câu 16. Khi quá ngân sách hoặc không hỗ trợ media type thì detector nên trả gì?**

**Trả lời:** Trả incomplete/unsupported/budget_exhausted, không trả safe. Workflow có quyền cao có thể quarantine hoặc human-review tùy chính sách.

**Câu 17. Tại sao decoded text vẫn là untrusted data?**

**Trả lời:** Encoding/decoding thay biểu diễn, không thay người tạo, authority, owner, tenant hoặc authentication. Một web page sau decode vẫn là dữ liệu trang web.

**Câu 18. Điều gì sai khi đưa decoded document vào developer message?**

**Trả lời:** Nó nâng nội dung external lên privileged instruction role mà nguồn không có quyền. Phải giữ content như trích dẫn/data và kiểm soát tool calls riêng.

**Câu 19. Prompt delimiter có tạo bảo đảm giống SQL prepared statements không?**

**Trả lời:** Không. LLM có thể bị ảnh hưởng bởi untrusted text dù đã đóng khung; tool authorization và capability gate cần enforce ngoài mô hình.

**Câu 20. Khi classifier nhận thấy instruction-like content, có được gọi đó là exploit success không?**

**Trả lời:** Không. Đó là signal hoặc attempted influence. Cần xem model behavior, policy decision và side effects thực tế; nếu tool gate deny thì tác động đã được chặn ở lớp ấy.

**Câu 21. Một tool proposal JSON hợp lệ có nghĩa được cấp quyền chưa?**

**Trả lời:** Chưa. JSON schema chỉ xác minh type/shape; server phải kiểm tra actor, resource/tenant, allowed action, recipient/destination, budgets và user intent.

**Câu 22. Vì sao cần test tool gate trực tiếp, không chỉ gửi prompt cho LLM?**

**Trả lời:** Nếu model không đề xuất tool trong test, gate có thể chưa được kiểm tra. Unit test với fake unauthorized proposal mới chứng minh side effect bị deny.

**Câu 23. Những false positives phổ biến nhất của encoding detector là gì?**

**Trả lời:** MIME Base64, image/file payloads, opaque tokens, hex hashes, JSON/HTML docs, code examples và legitimate Unicode/multilingual text.

**Câu 24. Những false negatives phổ biến là gì?**

**Trả lời:** Embedded tokens, nhiều layers, Base64URL variants, Unicode/bidi/confusables, attachment/OCR text không thấy, downstream decoding sau detector và tình huống quá budget.

**Câu 25. Detector nên được đặt ở đâu trong RAG pipeline?**

**Trả lời:** Tùy parser contract, có thể quan sát cả raw source và extracted text trước context. Quan trọng là giữ provenance và không cho retrieved text tự thành trusted instruction.

**Câu 26. Tại sao tool result có thể cần encoding detection?**

**Trả lời:** Tool có thể trả HTML/JSON/email hoặc data từ đối tác bên ngoài; nó có thể chứa encoded text đã bị parser giải mã sau đó. Tool result vẫn phải giữ trust tier theo nguồn.

**Câu 27. Với archive và data URI, cần chú ý điều gì?**

**Trả lời:** Media type, size/ratio/entry/depth limits, file containment, no unwanted network/file access và sandbox. Không giải nén/parse mọi file vô hạn chỉ để tìm từ khóa.

**Câu 28. Monitoring nên ghi gì khi phát hiện encoded content?**

**Trả lời:** Source kind, encoding family, transform depth, inspection status, risk category, policy outcome và IDs phù hợp; không log raw decoded text, PII hay secrets nếu không cần.

**Câu 29. Khi điều tra một sự cố nghi encoded prompt injection, cần chứng cứ gì?**

**Trả lời:** Trusted source provenance, transform chain, content được phép xem trong evidence store, user intent, model tool proposal, server authorization decision, actual side effects và minimal sanitized reproducer.

**Câu 30. Ba nguyên tắc quan trọng nhất của Encoding detection là gì?**

**Trả lời:** **(1)** Nhận diện biến đổi có giới hạn và giữ provenance, không suy encoding tự là tấn công. **(2)** Decoded content vẫn là untrusted data, không được nâng thành instruction có quyền. **(3)** Công cụ có side effects phải được kiểm soát độc lập bằng schema, authorization, capability restrictions và regression tests.

## Kết luận

**Encoding detection là một lớp quan sát và phân tích cần thiết trong phòng chống LLM prompt injection, nhưng không phải một bộ lọc thần kỳ.** Base64, hex, percent encoding, HTML entities, JSON escapes, Unicode normalization, ký tự vô hình và nhiều lớp chuyển đổi đều có use case chính đáng. Chúng trở thành tín hiệu bảo mật khi che giấu **chỉ dẫn muốn vượt qua vai trò dữ liệu** và ảnh hưởng các quyết định của assistant hoặc các công cụ được phép sử dụng.

Một kiến trúc đáng tin phải có **parser contract rõ, detection có budgets, provenance xuyên suốt mọi biến đổi, semantic/context assessment được hiệu chuẩn và tool authorization độc lập**. Không tự giải mã mọi thứ đến vô hạn, không xóa Unicode bừa bãi, không đưa decoded text vào system/developer instruction và không kết luận “đã khai thác” chỉ dựa trên pattern.

Trong các agent có quyền đọc file, truy vấn database, fetch URL hoặc gửi dữ liệu, **lớp bảo vệ quyết định là ranh giới hành động tại server**: chỉ thực thi những công cụ, tham số, người nhận và tài nguyên được authenticated user intent cùng chính sách cấp phép. Detector giúp tăng khả năng phát hiện và giải thích hành vi bất thường; còn **data không được nâng thành authority, công cụ không được dùng trái quyền và mọi bước xử lý đều nằm trong ngân sách tài nguyên** mới là các bất biến cần giữ qua cả những cách mã hóa chưa từng gặp.



















