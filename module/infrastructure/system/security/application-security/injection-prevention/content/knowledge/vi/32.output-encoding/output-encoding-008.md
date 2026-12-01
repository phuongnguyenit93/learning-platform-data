# Double encoding: mã hóa lặp, giải mã nhiều lớp và ranh giới output encoding

Trong ứng dụng web, một chuỗi do người dùng gửi có thể đi qua URL parser, reverse proxy, backend, database, template engine và trình duyệt. Mỗi lớp lại có cú pháp riêng: **percent encoding** cho URL, **HTML character references** cho văn bản/thuộc tính HTML, **JavaScript string escaping** cho mã JS, và **CSS escaping** cho cú pháp CSS. Nếu mã hóa, giải mã hoặc chuẩn hóa sai thứ tự, cùng một chuỗi có thể có nhiều biểu diễn khác nhau và bị hiểu theo cách không mong muốn.

**Double encoding** thường chỉ việc áp cùng một phép encoding **hai lần lên một giá trị vốn đã được encode theo cùng ngữ cảnh**. Ngược lại, **double decoding** là việc decode lặp khiến những ký tự đặc biệt vốn đã bị che trong biểu diễn trung gian trở thành cú pháp có ý nghĩa ở một lớp khác. Cả hai đều cần hiểu chính xác: double encoding có thể chỉ gây lỗi hiển thị, nhưng kết hợp với parser khác nhau, trusted-data assumptions hoặc decode lại ở downstream có thể góp phần tạo XSS, traversal, filter bypass hoặc second-order injection.

Bài thuộc chương **Output encoding** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, liên hệ trực tiếp đến phòng ngừa injection khi dữ liệu chưa tin cậy bị diễn giải thành cú pháp thực thi, truy vấn hoặc markup. Nguyên tắc then chốt là **encode theo đúng ngữ cảnh cuối cùng khi xuất dữ liệu**, phân biệt encoding ở **các lớp cú pháp độc lập**, và không để một thành phần downstream bất ngờ decode thành cú pháp sau khi security validation đã quyết định.

> **Hai điều cần nhớ:** (1) Mã hóa hai lần cho **cùng một lớp cú pháp** thường là lỗi; (2) mã hóa cho **hai lớp cú pháp khác nhau** đôi khi lại chính là cách làm đúng, chẳng hạn URL-encode một query value rồi HTML-attribute-encode toàn URL khi đặt vào thuộc tính href. Không đánh đồng hai trường hợp.

Bài sử dụng ví dụ nhỏ và fixture kiểm thử trên các chuỗi do người học kiểm soát. Ví dụ mô tả payload chỉ để hiểu luồng dữ liệu và thiết kế phòng thủ, không phải hướng dẫn tấn công hệ thống ngoài phạm vi được phép.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa **encoding**, **escaping**, **decoding**, **normalization/canonicalization**, **sanitization** và **validation**.
- Chỉ ra tại sao **&amp;lt;** khác **&lt;**, và **%252F** khác **%2F**.
- Phân biệt lỗi **double encoding cùng ngữ cảnh** với **đúng hai bước encoding của hai ngữ cảnh lồng nhau**.
- Mô tả các ranh giới giữa client, gateway, URL router, backend, database, template renderer, browser và downstream jobs.
- Hiểu vì sao HTML parser **không tự giải mã entity nhiều vòng trong cùng một lần parse text thông thường**.
- Phân tích trường hợp một component giải mã lại dữ liệu đã được xác nhận là an toàn, làm thay đổi semantic value sau security check.
- Chọn encoder phù hợp với HTML text, quoted attribute, URL query parameter, JavaScript data, DOM text, CSS và structured outputs.
- Biết dùng **textContent**, **setAttribute** với thuộc tính an toàn, URL APIs, framework autoescaping và serialization đúng ngữ cảnh.
- Tránh lỗi tự escape đầu vào rồi để template escape thêm một lần.
- Phòng trust-boundary confusion giữa **encoded strings** và **trusted HTML** hoặc **SafeString/Markup**.
- Thiết kế contract encode/decode cho reverse proxy, gateway, service, queue và persistent storage.
- Đánh giá URL routing/canonicalization, path traversal hoặc WAF bypass do double decoding theo threat model.
- Kiểm thử đầu ra cả dạng **source bytes** lẫn **DOM/semantic value**, không chỉ so sánh một chuỗi HTML.
- Xây dựng checklist review và ma trận kiểm thử ứng dụng thực tế.

## 2. Thuật ngữ và ranh giới quan trọng

### 2.1. Encoding và decoding

**Encoding** biểu diễn một giá trị trong hệ ký hiệu cần thiết của một ngữ cảnh. Ví dụ:

- Trong URL query, một dấu **&** thuộc dữ liệu phải được percent-encode để không trở thành dấu phân cách parameter.
- Trong HTML text, dấu **<** cần HTML-escape để không mở một element.
- Trong một JavaScript string literal, quote và backslash cần xử lý theo JavaScript lexical grammar.

**Decoding** biến biểu diễn về giá trị theo quy tắc của lớp đó. Hai lớp decoding có thể tạo một giá trị khác so với lần decoding đầu tiên nếu chúng xử lý cùng hệ escaping.

### 2.2. Escaping, sanitization và validation

| Thuật ngữ | Mục đích | Ví dụ |
| --- | --- | --- |
| **Escaping/output encoding** | Giữ ký tự dữ liệu không trở thành cú pháp trong một context | HTML text encode dấu < |
| **URL percent encoding** | Biểu diễn dữ liệu/byte trong URL component | Dấu & của query value thành %26 |
| **Decoding** | Diễn giải biểu diễn của một lớp | %26 thành & trong query value |
| **Canonicalization** | Đưa nhiều biểu diễn hợp lệ về dạng nhất quán | Unicode NFC; chuẩn hóa path theo policy |
| **Validation** | Quyết định giá trị/cấu trúc có thuộc contract không | itemCode chỉ A-Z, 0-9, dấu - |
| **Sanitization** | Loại bỏ/biến đổi cú pháp nguy hiểm theo policy | HTML sanitizer cho limited rich text |
| **Parameterization** | Tách dữ liệu khỏi cú pháp query | Prepared SQL statement |

**Encoding không thay authorization hay validation.** Một chuỗi HTML-encoded vẫn có thể là sai đối tượng tenant, URL nguy hiểm hoặc SQL command khi nó được decode rồi đưa tới engine khác.

### 2.3. Dữ liệu và biểu diễn không giống nhau

Hãy phân biệt:

~~~text
Giá trị dữ liệu:       <b>Lan</b>
HTML text source:     &lt;b&gt;Lan&lt;/b&gt;
Hiển thị trong UI:    <b>Lan</b> (ký tự, không phải markup)
~~~

Nếu template engine encode một chuỗi **đã chứa entity text**:

~~~text
Giá trị đưa vào template:  &lt;b&gt;Lan&lt;/b&gt;
HTML source xuất ra:       &amp;lt;b&amp;gt;Lan&amp;lt;/b&amp;gt;
UI hiển thị:               &lt;b&gt;Lan&lt;/b&gt;
~~~

Đây là một dạng **double HTML encoding** thường gây hiện tượng “lộ entity” trên giao diện, nhưng **không tự tương đương XSS**.

### 2.4. Các lớp cú pháp cần tách biệt

~~~mermaid
flowchart LR
    A["Giá trị text gốc"] --> B["URL query-component encoding"]
    B --> C["URL đã dựng đúng"]
    C --> D["HTML attribute encoding"]
    D --> E["HTML source"]
    E --> F["HTML parser một lượt"]
    F --> G["DOM href: URL semantic"]
    G --> H["URL parser/query decoder"]
    H --> I["Giá trị query gốc"]
~~~

Trong mô hình này, **URL percent encoding** và **HTML attribute encoding** không phải double encoding theo cùng một ngữ pháp. Chúng bảo vệ hai lớp độc lập, theo thứ tự từ **nội dung bên trong** ra **container bên ngoài**.

## 3. Double HTML encoding: điều gì thực sự xảy ra?

### 3.1. Bảng diễn tiến cho dấu <

| Trạng thái | Chuỗi biểu diễn | Diễn giải |
| --- | --- | --- |
| Text gốc | **<** | Ký tự dữ liệu |
| HTML-encode một lần | **&lt;** | HTML source biểu diễn dấu < dưới dạng text |
| Encode lại cùng lớp | **&amp;lt;** | HTML source biểu diễn ký tự &, sau đó các ký tự l, t, ; |
| Browser parse nguồn encode một lần | Dấu **<** trong text node | Không tự trở thành thẻ HTML |
| Browser parse nguồn encode hai lần | Chuỗi literal **&lt;** trong text node | Hiển thị entity text |

HTML parser nhận biết character references trong HTML source khi parse. Sau khi thay **&amp;** thành ký tự **&** trong text node, nó **không tự parse lặp cùng text node lần nữa** để biến ký tự vừa sinh ra thành một character reference mới.

Điều này có ý nghĩa: một response HTML chứa **&amp;lt;script&amp;gt;** thông thường sẽ hiển thị **&lt;script&gt;** như văn bản, không tự tạo phần tử script chỉ vì có hai lớp encoding.

### 3.2. Khi nào double decoding tạo rủi ro?

Giả sử một UI lấy text node đã hiển thị **&lt;b&gt;Hello&lt;/b&gt;** rồi đưa chuỗi đó qua một **HTML decoder** khác và tiếp tục gán vào **innerHTML**.

~~~text
Stored string:              &lt;b&gt;Hello&lt;/b&gt;
Một bước decode thêm:       <b>Hello</b>
Gán vào innerHTML:          browser parse thành <b> element
~~~

Vấn đề không phải HTML parser tự giải mã hai vòng khi render bình thường. Vấn đề là **ứng dụng gọi thêm decoder và dùng API parse HTML ở một trust boundary tiếp theo**. Nếu nội dung là markup nguy hiểm, mức độ tác động có thể lớn hơn một thẻ b vô hại.

### 3.3. Không dùng entity decoding như bước “dọn sạch”

Một anti-pattern:

~~~javascript
// KHÔNG NÊN: nhận text chưa tin cậy, decode rồi xem là HTML.
const decoded = htmlEntityDecode(savedText);
container.innerHTML = decoded;
~~~

Nếu cần hiển thị dữ liệu như text:

~~~javascript
container.textContent = savedText;
~~~

Khi dùng **textContent**, không cần HTML-encode dữ liệu trước; trình duyệt tạo text node theo đúng semantics. Nếu dữ liệu đã bị encode ở storage, textContent sẽ hiển thị entity literal — đó là dấu hiệu contract lưu trữ chưa nhất quán, không phải lý do đổi sang innerHTML.

### 3.4. Double encoding gây lỗi dữ liệu và UX

Double-encoding cũng dẫn đến:

- Tên người dùng xuất hiện **Tom &amp; Jerry** thay vì **Tom & Jerry**;
- Nội dung được tìm kiếm không khớp giá trị hiển thị;
- Snapshot HTML hoặc email chứa entities lồng nhau;
- CSV export lấy một chuỗi đã HTML-encoded và xuất sai nội dung;
- So sánh, deduplication, search index và logs sử dụng các representations khác nhau;
- Phát sinh code “decode thêm một lần cho đẹp” tại một nơi không kiểm soát.

**Giữ dữ liệu thô/semantic dưới dạng text và encode ở output sink** giúp tránh chuỗi sửa lỗi lặp này.

### 3.5. HTML attributes có yêu cầu riêng

Trong một thuộc tính HTML được quote:

~~~html
<div title="Tom &amp; Jerry">...</div>
~~~

HTML attribute encoder bảo vệ các ký tự có thể làm thay đổi cấu trúc thuộc tính và markup. Dùng double HTML escaping sẽ hiển thị **Tom &amp; Jerry** trong tooltip thay vì giá trị mong đợi.

Không vì đã escape HTML mà cho phép một string tùy ý làm **event-handler attribute**, JavaScript URL hoặc CSS declaration. Những ngữ cảnh đó không có bảo vệ tương đương HTML text escaping.

## 4. Double percent encoding trong URL

### 4.1. Một lần và hai lần

Với ký tự dấu slash **/**:

~~~text
Semantic value:       /
Percent encoded:      %2F
Percent encoded lại:  %252F
~~~

Tại bước thứ hai, dấu **%** của chuỗi **%2F** được percent-encode thành **%25**. Vì vậy:

~~~text
%252F --decode 1 lần--> %2F
%2F   --decode thêm-->  /
~~~

Tương tự:

| Semantic value | Percent-encoded một lần | Percent-encoded hai lần |
| --- | --- | --- |
| **/** | **%2F** | **%252F** |
| **&** | **%26** | **%2526** |
| **=** | **%3D** | **%253D** |
| **<** | **%3C** | **%253C** |
| **space** | **%20** | **%2520** |
| **.** | **%2E** | **%252E** |

Bảng mô tả một kỹ thuật encode theo percent syntax, không khẳng định mọi URL parser hay browser sẽ canonicalize đúng như nhau trong mọi thành phần URL.

### 4.2. URL encoding là theo component, không theo cả URL tùy ý

Một chuỗi URL:

~~~text
/search?q=Tom%20%26%20Jerry&lang=vi
~~~

có:

- Path: **/search**;
- Parameter q: giá trị chứa khoảng trắng và dấu &;
- Separator **&** giữa các parameters;
- Parameter lang: **vi**.

Nếu bạn percent-encode **toàn bộ URL** như một query component khi không có nhu cầu nested URL, dấu **/**, **?**, **=**, **&** có thể bị encode và URL semantics thay đổi. Nếu percent-encode q **hai lần**, backend nhận string còn chứa **%20** và **%26** thay vì semantic text **Tom & Jerry** — trừ khi một lớp khác decode thêm.

### 4.3. Ví dụ JavaScript URLSearchParams

~~~javascript
const url = new URL("/search", "https://example.invalid");
url.searchParams.set("q", "Tom & Jerry");
url.searchParams.set("lang", "vi");

// URLSearchParams chọn encoding chuẩn cho query value.
// Một số ký tự, ví dụ space, có thể dùng dạng "+".
const href = url.pathname + url.search;
~~~

**Không tự encodeURIComponent trước khi gọi URLSearchParams.set** nếu API đó đã chịu trách nhiệm encode query value.

~~~javascript
const value = "Tom & Jerry";

// SAI về dữ liệu nếu URLSearchParams lại encode lần nữa.
const preEncoded = encodeURIComponent(value);
url.searchParams.set("q", preEncoded);

// Server nhận semantic query value có dấu "%" và mã percent,
// thay vì text gốc, nếu chỉ decode query theo contract một lần.
~~~

### 4.4. Một trường hợp đúng: nested URL là giá trị

Nếu ứng dụng cần đặt một URL như **redirect target** bên trong parameter **next**, việc URL-encode URL đó thành query value là một lớp phù hợp:

~~~javascript
const nextUrl = "https://example.invalid/welcome?lang=vi";

const outer = new URL(
  "/continue",
  "https://service.example.invalid"
);
outer.searchParams.set("next", nextUrl);
~~~

Tại đây percent encoding của nội dung nested URL là **đúng một bước ở ranh giới query value**. Nếu có inner query components, chúng đã được tạo theo ngữ pháp URL của inner URL. Không được dùng điều đó làm cớ chấp nhận **open redirect**: destination URL vẫn cần allowlist và policy riêng.

### 4.5. Không decode vô hạn cho đến khi “hết %”

Một anti-pattern:

~~~text
while (value contains "%xx"):
    value = percentDecode(value)
~~~

đổi semantic data một cách không giới hạn, có thể tạo path separators hoặc operators sau khi validation đã hoàn tất. Nó cũng làm hỏng dữ liệu hợp lệ chứa literal percent sequences.

Mỗi hệ thống phải quy định **bao nhiêu lớp percent decoding thực sự thuộc protocol**, lớp nào chịu trách nhiệm decode, và validate trên giá trị cuối mà business code sẽ dùng.

## 5. Double decoding và canonicalization bypass

### 5.1. Một ví dụ path routing

Giả sử một API phục vụ file từ path identifier được kiểm soát. Một request path có thể đi qua:

~~~text
Client request target
  -> CDN
  -> reverse proxy
  -> framework/router
  -> application path validator
  -> filesystem API
~~~

Một component có thể decode percent encoding trước khi forward; component khác có thể decode lại. Nếu validation quyết định “không có dấu slash hoặc dấu ..” ở một representation, rồi filesystem nhận representation khác, security check không còn bảo vệ đúng dữ liệu được dùng.

Ví dụ biểu diễn minh họa:

~~~text
Raw text:           %252E%252E%252F
After decode 1:    %2E%2E%2F
After decode 2:    ../
~~~

**Không phải mọi gateway/framework đều tự decode hai lần.** Rủi ro chỉ xuất hiện khi pipeline thực sự chứa các bước decode như vậy hoặc khi ứng dụng chủ động decode thêm. Cần xác minh phiên bản/configuration và logging của từng hop, không mặc định một payload sẽ có hiệu quả trên mọi hệ thống.

### 5.2. Tại sao validation phải gắn với representation cuối?

Một cấu hình sai:

~~~text
Proxy nhìn:      %2E%2E%2F
WAF/validator:   không thấy literal ../
Backend decode:  ../
Filesystem:      parent directory traversal
~~~

Ngay cả khi WAF dùng decoder, backend vẫn có thể diễn giải khác nếu normalization không đồng nhất. Phòng vệ phải có **application-level path policy** và **filesystem-safe operations**, không chỉ phụ thuộc string filter ở proxy.

### 5.3. Canonicalize đúng thứ tự

Hướng thiết kế:

1. Chọn một **canonical representation** cho dữ liệu của endpoint.
2. Xác định những decode steps thực sự cần ở transport/parser boundary.
3. Không decode thêm cùng lớp sau khi authorization/validation.
4. Validate dạng semantic value mà business code sẽ sử dụng.
5. Không dùng raw client path làm filesystem destination; dùng logical IDs và path containment.
6. Reject ambiguous/invalid encodings khi contract không cho phép.
7. Kiểm tra consistency giữa gateway/router/backend và các intermediate caches.
8. Nếu string chứa percent là dữ liệu hợp lệ, giữ nguyên semantics theo contract thay vì decode tùy tiện.

**Không có quy tắc “cứ decode càng nhiều càng an toàn”.** Một hợp đồng cho phép literal **%2F** trong tên sản phẩm có thể khác một hợp đồng nhận URL path. Mục tiêu là tránh **interpretation drift**, không loại bỏ mọi dấu percent.

### 5.4. Tách path traversal khỏi output encoding

Output HTML escaping không bảo vệ filesystem path. Một giá trị chứa **../** có thể hoàn toàn vô hại khi render qua textContent, nhưng nguy hiểm nếu dùng làm path trong API ghi file.

Ngược lại, một path đã được chuẩn hóa đúng không tự an toàn khi hiển thị như HTML template source. Mỗi trust boundary cần kiểm soát riêng.

### 5.5. WAF, cache và backend có thể không đồng ý

Một request có thể được:

- Cache CDN theo raw path;
- Authorize gateway theo decoded path;
- Route backend theo normalized path;
- Query DB theo một string khác;
- Ghi audit theo original input.

Nếu các layers dùng biểu diễn khác nhau, một chính sách “deny /admin” hoặc cache-key selection có thể không ràng buộc cùng một resource. Cần integration tests dùng đúng deployment topology, không chỉ unit test một hàm decode.

Không dựa vào WAF như lớp kiểm tra duy nhất. **Application phải xác định và kiểm tra giá trị semantic mà nó sẽ dùng.**

## 6. Double encoding cùng lớp khác encoding hai lớp đúng chuẩn

Đây là sự phân biệt quan trọng nhất khi review code.

### 6.1. Một ví dụ đúng với URL query value bên trong HTML attribute

Giá trị người dùng:

~~~text
Tom & Jerry
~~~

Bước 1: Dựng URL query parameter. Dấu **&** của semantic value phải là **%26**.

~~~text
/search?q=Tom%20%26%20Jerry&lang=vi
~~~

Bước 2: Đặt URL đó vào **HTML source** của một thuộc tính href. Dấu **&** giữa hai query parameters phải được biểu diễn là **&amp;** trong HTML attribute source:

~~~html
<a href="/search?q=Tom%20%26%20Jerry&amp;lang=vi">
  Tìm kiếm
</a>
~~~

Browser HTML parser diễn giải **&amp;** về **&** trong DOM attribute; sau đó URL parser diễn giải **%26** thành ký tự **&** trong giá trị q. Hai cơ chế hoạt động ở hai lớp độc lập.

**Đây không phải bug double encoding.**

### 6.2. Sai: URL-encode query value hai lần

~~~text
q semantic:         Tom & Jerry
q encoded once:     Tom%20%26%20Jerry
q encoded twice:    Tom%2520%2526%2520Jerry
~~~

Nếu server chỉ nhận một bước query decoding, semantic q trở thành text chứa **%20** và **%26**, gây mismatch tìm kiếm và dữ liệu. Việc thêm backend decode lần nữa để “sửa” có thể gây ambiguity/sai trust boundary với các values khác.

### 6.3. Sai: HTML-encode data trước rồi template autoescape

~~~javascript
const userDisplayName = "Tom & Jerry";

// Chỉ minh họa một hàm HTML-escape giả định.
const preEscaped = htmlEscape(userDisplayName);

// Nếu template autoescape tiếp: &amp;amp; xuất hiện trong HTML source,
// UI có thể hiển thị "Tom &amp; Jerry".
renderTemplate({ displayName: preEscaped });
~~~

Đúng hướng: truyền **raw semantic text** cho autoescaping template và không tự pre-escape cùng lớp.

### 6.4. Sai: htmlEscape sau khi URL-encode rồi lại htmlEscape lần nữa

Nếu một helper dựng URL đã trả về HTML-safe attribute source, lớp template escape thêm một lần có thể đổi **&amp;** thành **&amp;amp;**.

Giải pháp không phải “tắt autoescaping toàn cục”. Cần xác định helper trả về **URL semantic string** hay **HTML source fragment**, và API tương ứng. Tốt nhất helper dựng URL trả **URL string**, template engine chịu trách nhiệm HTML context encoding.

### 6.5. Đúng: dữ liệu an toàn trong hai ngữ pháp lồng nhau

| Cấu trúc cuối | Encoding thường cần |
| --- | --- |
| Text đặt trong HTML text node | HTML text encoding một lần ở HTML serialization |
| URL query value | Percent-encode theo query-component |
| URL string được đặt trong HTML href source | URL construction, sau đó HTML attribute encoding |
| JSON data nằm trong HTML script element | JSON serialization cộng HTML-script-safe embedding |
| Data từ DB vào DOM textContent | Không pre-HTML-encode; DOM text API giữ nguyên text |
| Data vào JavaScript source | Tránh inline script; nếu bắt buộc dùng JS serialization và HTML parser safety |
| Text dùng làm CSS property value | Ưu tiên CSSOM/type-specific validation, không chỉ HTML encoding |

**Ngữ cảnh xác định encoder.** Không chọn encoder chỉ theo dữ liệu đầu vào hoặc theo tên field.

## 7. HTML text, quoted attributes và DOM: encode ở sink thực tế

### 7.1. Giữ dữ liệu semantic cho DOM text

Nếu tên người dùng là **Alice <Developer> & Team**, HTML source do server tạo có thể là:

~~~html
<p>Alice &lt;Developer&gt; &amp; Team</p>
~~~

Trình duyệt render nguyên tên như text, không tạo element Developer. Nếu dùng DOM API, không cần tự HTML-encode:

~~~javascript
const name = "Alice <Developer> & Team";
document.getElementById("profile-name").textContent = name;
~~~

Nhưng nếu gán **name** đã pre-encoded, ví dụ **Alice &lt;Developer&gt;**, vào **textContent**, UI sẽ hiển thị chính chuỗi entity. Đây là lỗi representation, không phải lý do chuyển sang innerHTML.

### 7.2. innerHTML là HTML parser, không phải text sink

~~~javascript
const userValue = "<b>Xin chào</b>";

// Dùng textContent khi cần hiện nguyên ký tự người dùng gửi.
container.textContent = userValue;

// Không tự dùng cách này với untrusted raw text.
container.innerHTML = userValue;
~~~

**innerHTML** và **outerHTML** diễn giải markup. Việc một chuỗi từng được HTML-encoded không cho nó quyền trở thành **trusted HTML**. Nếu tính năng thực sự cho người dùng tạo rich text, dùng HTML sanitizer với allowlist element/attribute/URL schemes và một trusted-HTML contract riêng.

### 7.3. Quoted attribute và setAttribute

HTML source dùng attribute encoding:

~~~html
<span title="Alice &quot;Developer&quot; &amp; Team">
  Profile
</span>
~~~

Trong DOM API, truyền semantic value:

~~~javascript
const title = 'Alice "Developer" & Team';
const element = document.createElement("span");
element.setAttribute("title", title);
~~~

**setAttribute** không nhận HTML source, vì vậy không pre-encode title thành **&quot;** hay **&amp;**. Dù vậy, API này **không làm mọi thuộc tính trở nên an toàn**. Các thuộc tính event-handler, **srcdoc**, URL **href/src/action** và CSS/style đều có ngữ pháp/quy tắc riêng. Dữ liệu dùng làm event-handler code không phải attribute text thông thường.

### 7.4. Không chọn encoder theo tên biến

Một chuỗi an toàn để render như HTML text có thể không an toàn khi đưa vào SQL, shell, URL, CSS hoặc JavaScript source. Tên **safeName** không thay thế type/sink policy. Output encoding đúng phụ thuộc **cách interpreter cuối cùng đọc dữ liệu**.

## 8. JavaScript/JSON nhúng trong HTML script: hai parser độc lập

### 8.1. JSON.stringify chưa giải quyết toàn bộ script context

Một server có thể đưa JSON vào HTML:

~~~html
<script>
  const state = {"message":"hello"};
</script>
~~~

**HTML parser quyết định chỗ kết thúc script element trước khi JavaScript engine phân tích string literal bên trong.** Một chuỗi JSON hợp lệ vẫn có thể chứa sequence làm thay đổi HTML script boundary nếu server nhúng thẳng nguồn không qua bảo vệ.

Đây không chỉ là vấn đề quote escaping trong JavaScript; nó còn là vấn đề **HTML parser context**. Ưu tiên trả JSON qua API riêng hoặc dùng framework hydration serializer đã được kiểm chứng.

### 8.2. Cách bảo vệ lớp HTML-script khi cần server-side hydration

Một chiến lược thường dùng: JSON serialize rồi escape các ký tự có nguy cơ tác động HTML parser thành **JSON Unicode escapes**:

~~~javascript
function serializeForHtmlScript(value) {
  return JSON.stringify(value)
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

Khi HTML source không chứa raw **<** trong serialized JSON data, parser sẽ không coi dấu mở tag từ dữ liệu là một closing script tag. Runtime JSON/JS interpreter vẫn khôi phục semantic text đúng. **Không dùng helper này như HTML attribute encoder hoặc URL encoder**, và cần xác minh cùng framework/serializer/CSP thực tế.

### 8.3. application/json script block vẫn là HTML source

~~~html
<script id="initial-state" type="application/json">
  {"message":"hello"}
</script>
~~~

Loại script này không thực thi JavaScript từ block, nhưng HTML parser vẫn nhận diện script closing tag. JSON được nhúng phải an toàn cho **HTML script data context**, rồi client có thể dùng:

~~~javascript
const raw = document.getElementById("initial-state").textContent;
const state = JSON.parse(raw);
~~~

Không gán state.message vào innerHTML nếu nó chỉ là text.

### 8.4. JavaScript string escaping khác HTML escaping

Một chuỗi **&lt;** trong JavaScript source không tự biến thành dấu **<** do JS parser; HTML entity references có semantics thuộc HTML parser. Ngược lại, dấu quote được escape đúng cho JavaScript không đủ ngăn HTML parser thấy raw closing tag trong inline script.

Đừng tự nối user data thành JavaScript code/template literal source. Dùng JSON/runtime data APIs và giữ quyền thực thi của script tách khỏi data.

## 9. URL trong HTML attribute: đúng hai lớp, không phải double encoding bug

### 9.1. Ví dụ đúng

~~~text
Value:                Tom & Jerry
URL query value:      Tom%20%26%20Jerry
URL string:           /search?q=Tom%20%26%20Jerry&lang=vi
HTML attribute source:/search?q=Tom%20%26%20Jerry&amp;lang=vi
~~~

~~~html
<a href="/search?q=Tom%20%26%20Jerry&amp;lang=vi">
  Tìm kiếm
</a>
~~~

**%26** bảo vệ dấu ampersand nằm **trong giá trị q**; **&amp;** bảo vệ dấu ampersand đóng vai trò **separator của URL** trong HTML source. Chúng là hai ngữ cảnh khác nhau.

### 9.2. Không tự percent-encode trước URLSearchParams

~~~javascript
const url = new URL("/search", "https://app.example.invalid");

// ĐÚNG: truyền semantic query value.
url.searchParams.set("q", "Tom & Jerry");

// SAI nếu preEncoded đã dùng encodeURIComponent trên cùng value:
// url.searchParams.set("q", preEncoded);
~~~

Nếu preencode một lần rồi để URLSearchParams encode thêm, dấu percent sẽ được biểu diễn thành **%25**, tạo giá trị percent-encoded hai lần.

### 9.3. URL policy không nằm trong HTML escaping

Một href được HTML-escaped đúng vẫn có thể chứa một URL scheme hoặc destination bị cấm theo chính sách. Chọn URL từ allowlist/relative paths, parse với URL API, kiểm tra scheme/host/path theo use case rồi mới render.

Với redirect parameters như **next**, kiểm tra open-redirect policy. Với **srcdoc**, đó là HTML document source chứ không phải một URL, cần sanitizer/sandbox khác. Với CSS url(...), cần policy riêng cho remote resources.

### 9.4. Dấu percent có thể là dữ liệu hợp lệ

Một value như **Discount 20% today** hoặc literal **%2F** không nhất thiết cần decode. Chỉ decode ở bước parser được protocol định nghĩa. Một ứng dụng decode tùy tiện đến khi không còn dấu percent có thể làm mất semantic text và phá validation.

## 10. CSS encoding và các ngữ cảnh không nên tạo bằng string concatenation

CSS có grammar cho identifiers, strings, function calls, URLs và declarations. Một value đã HTML-encoded không tự an toàn trong CSS stylesheet source. Ngược lại, một CSS-escaped identifier không nhất thiết là URL-safe hay HTML-safe.

### 10.1. Ưu tiên typed values và CSSOM

Nếu tính năng chỉ cần chọn màu theme:

~~~javascript
const ALLOWED_COLORS = new Set(["navy", "teal", "maroon"]);

function applyThemeColor(element, selected) {
  if (!ALLOWED_COLORS.has(selected)) {
    throw new Error("Color not permitted");
  }
  element.style.color = selected;
}
~~~

Ở đây business allowlist thu hẹp cấu trúc CSS người dùng được điều khiển. Không cần tự gọi một hàm HTML escape rồi CSS escape lặp hai lần.

### 10.2. CSS URLs có quyền tải tài nguyên

Nếu cho user chọn background image, không nhận một CSS declaration tùy ý rồi nối vào stylesheet. Chỉ nhận asset ID, kiểm tra tenant/authorization và đưa về URL do server quyết định.

Khi thực sự dùng remote URLs:

- Kiểm tra scheme/host/CDN policy;
- Giới hạn nội dung được phép tải;
- Dùng CSP phù hợp;
- Không đưa raw CSS declaration từ client vào style element;
- Không xem HTML escaping là CSS sanitizer.

### 10.3. Double CSS escaping

Áp CSS escaping hai lần có thể làm selectors hoặc content property biểu diễn sai ký tự: một backslash escape có thể bị biến thành literal backslash thay vì semantic identifier. Nhưng bỏ một lớp escape không tự giải quyết an toàn nếu value sau đó được đặt vào HTML attribute, JavaScript hay CSS URL. Cần một **contract của từng context**.

## 11. Template engines và trusted-HTML markers

### 11.1. Autoescaping là điểm xuất phát

Trong Jinja2:

~~~jinja2
<p>{{ display_name }}</p>
~~~

Khi autoescaping được bật và **display_name** là semantic text, template sẽ escape HTML source. Nếu backend đã gọi html.escape trước, renderer tiếp tục escape dấu **&** dẫn tới double-encoding.

Ví dụ Python:

~~~python
import html

name = "Tom & Jerry"
once = html.escape(name, quote=True)
twice = html.escape(once, quote=True)

assert once == "Tom &amp; Jerry"
assert twice == "Tom &amp;amp; Jerry"
~~~

Cách đúng trong luồng Jinja2 autoescape là truyền **name**, không phải **once**.

### 11.2. Không sửa double escaping bằng raw output

~~~jinja2
{# RỦI RO nếu display_name chưa được HTML-sanitize: #}
<p>{{ display_name | safe }}</p>
~~~

Filter **safe** hoặc wrapper **Markup** đánh dấu nội dung đã tin cậy, thường làm autoescaping bỏ qua. Điều này có thể che triệu chứng double-encoding nhưng làm mất bảo vệ XSS.

Nếu cần rich HTML, phân biệt:

~~~text
plain_text:      dữ liệu gốc, render qua autoescape/text APIs
sanitized_html:  HTML đã qua sanitizer với policy xác định
trusted_markup:  HTML do server sở hữu hoặc wrapper được cấp có kiểm soát
~~~

Không tự đánh dấu dữ liệu user là trusted chỉ vì nó chứa **&lt;** hoặc đã encode một lần.

### 11.3. EJS, Razor và React

Một số ví dụ phổ biến:

~~~ejs
<p><%= displayName %></p>
~~~

Trong EJS, interpolation này thực hiện escaped output. Raw-output variant cần review nếu data chưa tin.

~~~razor
<p>@Model.DisplayName</p>
~~~

Trong ASP.NET Core Razor, string expressions thường được HTML-encoded; **Html.Raw** bỏ lớp encoding và không phù hợp với untrusted text.

~~~jsx
function DisplayName({ name }) {
  return <span>{name}</span>;
}
~~~

React text interpolation không tự parse string thành HTML. Cơ chế raw HTML như **dangerouslySetInnerHTML** cần sanitizer/trusted source. Vue **v-html**, các bypass trust APIs ở những UI frameworks khác và server-side hydration cũng cần cùng tư duy.

**Không lạm dụng “safe”, “raw” hay “unescaped” chỉ để làm mất chuỗi entity hiển thị sai.** Sửa nơi encode và nơi lưu dữ liệu.

### 11.4. SafeString là capability theo context

Một string wrapper đánh dấu **trusted HTML** có thể khiến renderer bỏ qua encoding. Nó không có nghĩa string cũng an toàn khi được đưa vào JavaScript, URL, CSS, SQL hoặc shell.

Nên:

- Không cho code tùy ý tạo trusted wrapper;
- Chỉ tạo từ template source được kiểm soát hoặc sanitizer;
- Giới hạn thời gian sống/phạm vi của wrapper;
- Không gửi wrapper qua JSON/queue rồi tin consumer khác có cùng ngữ nghĩa;
- Review mọi API **markSafe**, **Html.Raw** và raw HTML props;
- Test các trường hợp input thật sự là literal entity text.

## 12. Dữ liệu đã lưu và second-order double encoding

### 12.1. Anti-pattern: HTML encode ở đầu vào

~~~text
User text:
  Tom & Jerry

Backend writes into database:
  Tom &amp; Jerry

Template autoescaping:
  Tom &amp;amp; Jerry

Browser UI:
  Tom &amp; Jerry
~~~

Nếu application lưu **semantic text**, mỗi consumer tự áp output encoding theo sink:

~~~text
DB text -> HTML template autoescape
        -> JSON serializer
        -> CSV export policy
        -> search index text
        -> log structured string
~~~

Một HTML entity không phải format dữ liệu trung lập cho tất cả các consumer.

### 12.2. Đừng decode mọi record cũ một cách mù quáng

Giả sử hai người dùng đã nhập:

~~~text
User A nhập đúng literal: &lt;b&gt;
User B nhập:              <b>
~~~

Nếu một backend cũ HTML-encode text của B khi lưu, hai records có thể trông giống nhau. Nếu không còn provenance, không thể suy ra an toàn từ raw DB string đâu là literal entity và đâu là dữ liệu đã bị encode trước.

Migration phải xác định nguồn/version, có backup và test các trường hợp literal entity. Không tự động decode “đến khi thấy hết ampersand”, cũng không mặc định nội dung đã decode là trusted HTML.

### 12.3. Dữ liệu lưu trong DB vẫn là untrusted data

Một field user-controlled được lưu từ năm trước vẫn có thể đi qua:

- Trang admin dùng innerHTML;
- Email HTML;
- Report PDF;
- CSV/spreadsheet;
- Search-index snippets;
- Template engine;
- URL redirect;
- SQL/NoSQL query builder;
- LLM/RAG prompt;
- Object storage key.

Cần authorization/cô lập tenant và bảo vệ theo từng interpreter ở **lần dùng hiện tại**, không dựa vào việc đã lưu/encode ở quá khứ.

### 12.4. Encoded data và checksums/signatures

Một số hệ thống ký hoặc băm raw bytes. Thay đổi percent encoding, HTML entities, newline hoặc Unicode normalization có thể khiến digest/signature không còn hợp lệ.

Đừng decode/encode lại một payload đã ký rồi xác minh bằng một representation khác nếu giao thức chữ ký quy định raw/canonical bytes cụ thể. Phải định nghĩa rõ:

- Signature covers raw bytes hay canonical representation?
- Canonicalization được thực hiện ở bên nào?
- Có dữ liệu nào bị encode thêm sau khi ký?
- Consumer có decode khác producer không?
- Có test representations có cùng semantic value nhưng bytes khác nhau không?

**An ninh của chữ ký phụ thuộc định nghĩa byte sequence được ký**, không phải “normalize thật nhiều lần”.

## 13. Chuẩn hóa và giải mã ở gateway, proxy và router

### 13.1. Các lớp xử lý có thể khác nhau

~~~mermaid
flowchart TD
    A["HTTP request target raw bytes"] --> B["CDN / WAF"]
    B --> C["Reverse proxy"]
    C --> D["Framework URL router"]
    D --> E["Application validation"]
    E --> F["Authorized resource lookup"]
    F --> G["Filesystem / DB / cache"]
    H["Mỗi lớp có rules decode/canonicalize khác nhau"] -.-> B
    H -.-> C
    H -.-> D
    I["Sau validation không decode lại<br/>thành resource identifier mới"] -.-> E
~~~

Một WAF có thể kiểm tra raw string, proxy normalize path, router decode path components, ứng dụng lại gọi decodeURIComponent. Nếu mỗi lớp sử dụng một representation để quyết định quyền, hệ thống có thể không thống nhất về resource thật.

### 13.2. Validation nên gắn với dữ liệu sau các bước transport decoding được phép

Không nên xây security validation dựa vào việc “request target chưa có literal slash” nếu backend sau đó sẽ decode encoded slash thành dấu slash có semantics path.

Nhưng cũng không có quy tắc chung là **luôn decode mọi percent sequence n lần**. Với một route nhận semantic identifier, có thể:

- Chỉ cho ID có grammar ASCII chặt, ví dụ UUID canonical;
- Reject encoded separators nếu protocol không cần;
- Không cho downstream decode hoặc normalize identifier theo cách khác;
- Không truyền raw path string làm filesystem target;
- Khi cần URL path thật, dùng router/URL APIs được kiểm thử và path containment.

### 13.3. Một giá trị có thể không đổi qua toàn hệ thống

Nếu một service nhận literal **%2F** như product name, thì percent sequence có thể là text đúng nghĩa. Một helper “decode URL giúp” ở business service có thể làm giá trị đổi thành **/** mà không có hợp đồng nào cho phép. Đây là **data corruption** dù không gây injection.

### 13.4. Cache key và authorization phải cùng resource identity

Một request có thể được cache theo raw path nhưng authorization theo decoded path, hoặc ngược lại. Nếu hai representations trỏ cùng resource nhưng khác cache key, có thể gây cache collisions/poisoning hoặc leakage tùy topology.

Kiểm thử:

- Raw path;
- Single-encoded path;
- Double-encoded path;
- Case normalization;
- Trailing slash/dot;
- Unicode normalization;
- Query parameter order;
- Duplicate query parameters.

**Bất biến:** cache identity, resource authorization và backend lookup phải gắn với cùng semantic resource, không chỉ những chuỗi “trông tương tự”.

### 13.5. Query parameters và repeated decoding

URL query parsing thường trả decoded parameter values. Nếu service lại gọi decodeURIComponent lên giá trị đã được framework decode, có thể thay đổi semantic string thêm lần nữa. Nếu contract cần nested encoded URL, hãy parse rõ nested URL value bằng URL constructor và kiểm tra open-redirect/SSRF policy, không dùng decode loop chung.

### 13.6. Error handling với percent sequences lỗi

Một sequence percent encoding không hợp lệ hoặc một byte sequence không giải mã được theo charset cần có chính sách xử lý nhất quán: reject, giữ literal hoặc báo error phù hợp với protocol và framework. Không “thử decode qua nhiều decoder cho đến khi một cái thành công” khi quyết định authorization.

## 14. Những lỗi phổ biến trong microservice và queue

### 14.1. JSON không yêu cầu pre-HTML-escape

Khi service A gửi:

~~~json
{
  "displayName": "Tom & Jerry"
}
~~~

tới service B bằng JSON, JSON serializer chịu trách nhiệm escape JSON syntax. Không cần HTML-encode ampersand trước khi gửi. Nếu service B render HTML, **B** áp HTML escaping ở output.

### 14.2. Schema cần định nghĩa representation

Một field có tên **encodedText** nhưng không nói encoded theo ngữ cảnh nào là contract mơ hồ. Hướng tốt hơn:

~~~text
displayName:
  semantic UTF-8 text
  never pre-HTML-encoded
  renderer encodes per output sink

downloadUrl:
  absolute or relative URL string after URL policy
  not HTML attribute source

sanitizedRichHtml:
  a sanitized HTML fragment under versioned sanitizer policy
  not accepted as arbitrary client data
~~~

Tách field names/types cho **semantic data**, **trusted markup** và **serialized HTML source** nếu sản phẩm thực sự phải lưu loại thứ hai.

### 14.3. Queue retry có thể làm encode hai lần

Một worker nhận một message đã chứa HTML-escaped string, chạy lại helper escape và gửi message tiếp. Với mỗi retry/consumer hop, entity nesting có thể tăng.

Cần:

- Định nghĩa message payload là semantic value;
- Không mutate text field bằng presentation encoders;
- Idempotency để retry không biến đổi dữ liệu;
- Không phân biệt “đã escape chưa” bằng regex dự đoán;
- Có tests A→B→C và retry;
- Nếu cần mã hóa định dạng, có schema/version và ở một stage được sở hữu rõ.

### 14.4. Pipeline log/SIEM

Một log formatter có thể JSON-escape text, một collector escape thêm cho HTML viewer, đó là các lớp khác nhau và có thể đúng. Nhưng nếu ứng dụng pre-HTML-escape log text, analyst đọc logs dưới dạng JSON/plain text sẽ thấy entities.

Không decode HTML entities trong log viewer rồi đưa string vào HTML raw. Dùng structured logs và text-safe rendering; không log PII, secrets hoặc payload đầy đủ không cần thiết.

### 14.5. CSV/spreadsheet không dùng HTML escaping

Một text value **Tom & Jerry** khi xuất CSV không cần biến **&** thành **&amp;**. CSV có quoting rules riêng, spreadsheet có formula interpretation policy riêng. Nếu text bắt đầu ký tự có thể được consumer xem như công thức, phải áp policy cho **cell** theo consumer thực tế; HTML escaping không giải quyết.

### 14.6. URL nested trong HTML email

Email HTML có thể chứa link tracking với nested target URL:

~~~text
Original target URL
  -> encode as tracking URL query value
  -> construct final tracking URL
  -> HTML-attribute encode href in email source
~~~

Đây là nhiều encoding layers hợp lệ. Tuy nhiên tracking/redirect service vẫn phải kiểm tra redirect destination, tenant ownership và URL schemes; encode đúng không cấp quyền open redirect.

## 15. Kiểm soát độ dài, thời gian và hiệu năng

Double encoding có thể làm dữ liệu tăng kích thước:

- Ký tự **&** trong HTML source có thể thành **&amp;** dài hơn;
- Dấu percent của URL encoding có thể thành **%25** khi encode lặp;
- Một chuỗi bị encode nhiều vòng có thể có kích thước tăng theo số vòng.

Các hệ thống phải có:

- Input size limit;
- Max number of decode steps theo hợp đồng (không decode loop vô hạn);
- Max output bytes;
- Max URL/path length;
- Validation CPU/time budget;
- Max nested structures;
- Logging/error response truncation;
- Queue/concurrency budgets;
- Retention của raw và encoded representations có kiểm soát.

**Không cố suy mức độ encode bằng một vòng lặp cho đến khi chuỗi không đổi**. Một URL có literal percent hoặc entity text hợp lệ có thể làm heuristic sai và gây biến đổi không mong muốn.

## 16. Thiết kế test oracle: kiểm tra source và semantic value

Double encoding là chủ đề dễ test sai vì có nhiều dạng biểu diễn. Một test chỉ so string HTML source có thể báo lỗi khi browser thực tế hiển thị đúng, hoặc báo pass khi dữ liệu sau một bước decode khác đã trở thành cú pháp nguy hiểm.

### 16.1. Test ba cấp

**Cấp 1 — data model:** semantic value trong DTO/DB/message có đúng như người dùng nhập không?

~~~text
Input semantic:      Tom & Jerry
Stored semantic:     Tom & Jerry
API JSON value:      Tom & Jerry
~~~

**Cấp 2 — serialized source:** string được đưa vào HTML/URL/JS source đã được escape theo đúng ngữ pháp chưa?

~~~text
HTML source:        Tom &amp; Jerry
URL query value:    Tom%20%26%20Jerry
~~~

**Cấp 3 — decoded/rendered behavior:** browser/URL parser có khôi phục đúng semantic value không và có tạo code/markup ngoài ý muốn không?

~~~text
DOM textContent:       Tom & Jerry
URLSearchParams.get:   Tom & Jerry
DOM child element:     chỉ những elements trusted template tạo
~~~

Test nên xác định rõ **cấp nào đang được so sánh**, không trộn raw source với rendered value.

### 16.2. Python test HTML escape một lần

~~~python
import html

def render_html_text_source(value: str) -> str:
    return html.escape(value, quote=True)

def test_escape_once():
    raw = 'Tom & <Friends> "Team"'
    encoded = render_html_text_source(raw)

    assert encoded == (
        "Tom &amp; &lt;Friends&gt; &quot;Team&quot;"
    )

    # Đây chỉ là một bước HTML entity decode.
    assert html.unescape(encoded) == raw

def test_double_escape_changes_ui_semantics():
    raw = "Tom & Jerry"
    once = render_html_text_source(raw)
    twice = render_html_text_source(once)

    assert once == "Tom &amp; Jerry"
    assert twice == "Tom &amp;amp; Jerry"

    # Sau khi parse HTML source một lần,
    # text hiển thị không còn là raw semantic text.
    assert html.unescape(twice) == once
~~~

**html.unescape trong test** là mô hình gần đúng ở đây để minh họa HTML character references, không thay browser integration tests cho các HTML parser states phức tạp. Không dùng một lần **html.unescape** kết quả để tự tin rằng mọi markup/sink an toàn.

### 16.3. Browser test với DOM text node

Trong integration test có browser DOM:

~~~javascript
const sourceText = "<b>hello</b> & friends";
const el = document.createElement("div");

el.textContent = sourceText;

console.assert(el.textContent === sourceText);
console.assert(el.querySelector("b") === null);
~~~

Đây là oracle **data vẫn là text, không tạo element từ input**.

Nếu code dùng **innerHTML**, test phải có các assertions DOM cụ thể, nhưng không dùng untrusted HTML như một phương án chỉ để so sánh string. Với rich text sanitizer, test allowed/disallowed tags/attributes và URL policy riêng.

### 16.4. Node.js test query component encoding

~~~javascript
const semanticValue = "Tom & Jerry";
const url = new URL("/search", "https://example.invalid");

url.searchParams.set("q", semanticValue);

console.assert(url.searchParams.get("q") === semanticValue);

// Kiểm tra bug pre-encoding rồi URLSearchParams encode thêm.
const bad = new URL("/search", "https://example.invalid");
bad.searchParams.set(
  "q",
  encodeURIComponent(semanticValue)
);

console.assert(
  bad.searchParams.get("q") !== semanticValue
);
~~~

Test này chứng minh **semantic value** thay đổi trong trường hợp encode trùng lớp. Dạng serialized URL string chi tiết có thể khác giữa các APIs về dấu space, nên tránh hardcode một representation khi giao thức cho phép nhiều dạng tương đương.

### 16.5. HTML attribute source và DOM value

Source:

~~~html
<a id="search"
   href="/search?q=Tom%20%26%20Jerry&amp;lang=vi">
  Search
</a>
~~~

Ở browser:

~~~javascript
const anchor = document.getElementById("search");
const url = new URL(anchor.href);

console.assert(
  url.searchParams.get("q") === "Tom & Jerry"
);
console.assert(
  url.searchParams.get("lang") === "vi"
);
~~~

HTML attribute source có **&amp;** là đúng; URL API khôi phục semantic query values. Không assert sai rằng DOM href phải chứa literal text **&amp;**.

### 16.6. Test rằng HTML parser không tự unescape hai vòng

Một fixture:

~~~html
<div id="sample">&amp;lt;b&amp;gt;Hi&amp;lt;/b&amp;gt;</div>
~~~

Sau browser parse:

~~~javascript
const el = document.getElementById("sample");

console.assert(
  el.textContent === "&lt;b&gt;Hi&lt;/b&gt;"
);
console.assert(el.querySelector("b") === null);
~~~

Nếu ứng dụng gọi thêm HTML decoder rồi gán vào innerHTML, **đó là một bước parse mới**, cần test và chính sách riêng, không được gộp vào assertion rằng browser tự parse entities nhiều lần.

### 16.7. Script-safe JSON serialization test

Một test cho helper nhúng JSON vào script source nên dùng strings chứa:

- Raw dấu **<**, **>**, **&**;
- Quote và backslash;
- Newlines;
- Unicode và U+2028/U+2029;
- Một chuỗi có hình dạng script closing tag;
- JSON nesting và arrays.

Oracle:

~~~text
HTML source không bị dữ liệu đóng script element.
DOM script block vẫn có một boundary đúng dự kiến.
JSON.parse trả đúng semantic value.
Không sinh thêm markup/executable script ngoài trusted template.
CSP không phải nới lỏng do dữ liệu.
~~~

Không chỉ kiểm tra **JSON.stringify có chạy không** vì đó mới là cú pháp JSON, chưa phải bảo vệ HTML script context.

### 16.8. Test URL decode contract với percent literals

Fixture nhỏ:

~~~text
Input semantic 1: /
Encoded once:     %2F
Encoded twice:    %252F

Input semantic 2: %2F (literal text)
Encoded once:     %252F
~~~

Hai semantic inputs khác nhau có thể tạo những representations liên quan nhau qua nhiều lần decode. Test phải xác nhận router/decoder **biết khi nào dừng** theo protocol, không suy từ việc chuỗi còn dấu percent.

### 16.9. Proxy/router integration test

Trong môi trường cô lập, gửi request qua đúng:

~~~text
CDN/test gateway
  -> reverse proxy
  -> application router
  -> authorization
  -> resource lookup
~~~

và thu các giá trị **theo từng lớp** bằng instrumentation có kiểm soát (không log secrets):

- Raw request target có thể khác parsed pathname;
- Router path parameter cuối;
- Tenant/resource ID đã được authorize;
- Cache key được sử dụng;
- Backend lookup identifier;
- HTTP status và side effects.

Oracle là **cùng một resource identity/scope** hoặc reject đúng policy. Một test chỉ gọi thẳng controller không kiểm tra được double decoding ở gateway.

### 16.10. Test khi input thật sự chứa entity literal

Người dùng có thể muốn ghi nguyên văn:

~~~text
How to type &lt; in HTML?
~~~

Nếu UI hiển thị ký tự **<** thay cho literal text **&lt;**, ứng dụng đã decode ngoài contract. Test này giúp tránh giải pháp sai là tự **html.unescape** mọi text để chữa một lỗi double escaping trước đó.

### 16.11. Test retry/queue/DB qua nhiều hops

~~~text
User text
  -> API
  -> DB
  -> event queue
  -> worker
  -> template
  -> HTML source
  -> browser
~~~

Seed một string chứa **&**, **<**, literal entity **&lt;** và literal percent **%2F**; kiểm tra semantic value được bảo toàn qua API/DB/queue, chỉ được encode theo từng output context, không tăng số lớp entity sau retry.

### 16.12. No side effect khi validation fail

Đối với path/URL/security validation, một request có encoded traversal representation bị từ chối không được tiếp tục:

- Truy cập file ngoài root;
- Chọn resource khác tenant;
- Gửi redirect ngoài allowlist;
- Ghi cache key của resource khác;
- Tạo export file ngoài quyền;
- Ghi dữ liệu đã decode vào DB như lệnh/cú pháp.

Không chỉ assert 4xx; phải kiểm tra output, DB/FS state và audit nếu test threat model yêu cầu.

## 17. Ma trận kiểm thử Double encoding

Bảng này là tập test cases tham chiếu. **Kỳ vọng cụ thể** phải được điều chỉnh theo contract mỗi endpoint; không khẳng định mọi literal percent sequence đều phải bị reject. Các test đều có thể dùng fixture nhỏ trong môi trường sở hữu.

| ID | Nhóm | Fixture/tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| DE-01 | HTML text | Raw **Tom & Jerry** | HTML source escape đúng một lần |
| DE-02 | HTML text | Raw **<b>hi</b>** | Browser hiển thị text, không tạo b element |
| DE-03 | HTML text | Raw entity literal **&lt;** | UI hiển thị đúng literal người dùng nhập |
| DE-04 | HTML text | Backend preescape, template autoescape | Phát hiện double escaping |
| DE-05 | HTML text | **&lt;** trong HTML source | DOM text là dấu <, không tạo tag |
| DE-06 | HTML text | **&amp;lt;** trong HTML source | DOM text là literal &lt; |
| DE-07 | HTML text | Nhiều ampersands và entity-like text | Không decode tùy ý |
| DE-08 | HTML attr | Quote trong title | Attribute encoding đúng |
| DE-09 | HTML attr | Ampersand trong title | DOM value giống semantic input |
| DE-10 | HTML attr | setAttribute với raw text | Không pre-HTML-encode |
| DE-11 | DOM | textContent với markup-like string | Không tạo HTML element |
| DE-12 | DOM | innerHTML nhận plain text | Bị review/chặn hoặc sanitize |
| DE-13 | DOM | innerHTML nhận double-decoded value | Không parse untrusted markup |
| DE-14 | DOM | Event-handler attribute từ input | Không dùng text encoding thay code policy |
| DE-15 | DOM | srcdoc từ input | HTML/sandbox policy riêng |
| DE-16 | DOM | Dữ liệu đi qua outerHTML | Không ngầm nâng trust |
| DE-17 | URL | Query value có dấu & | URL API giữ semantic value |
| DE-18 | URL | Query value có dấu = | Không biến thành parameter separator |
| DE-19 | URL | Query value có dấu % | Không decode lặp |
| DE-20 | URL | Dấu / encoded một lần | Decode theo protocol xác định |
| DE-21 | URL | Dấu / encoded hai lần | Không tạo resource ambiguity |
| DE-22 | URL | Literal text **%2F** | Bảo toàn theo endpoint contract |
| DE-23 | URL | URLSearchParams nhận raw text | Không double-encode |
| DE-24 | URL | URLSearchParams nhận preEncoded text | Test phát hiện semantic mismatch |
| DE-25 | URL | Query value chứa space | Browser/URL API round trip đúng |
| DE-26 | URL | Invalid percent sequence | Hành vi nhất quán theo protocol |
| DE-27 | URL | Unicode/non-ASCII query value | Round trip semantic đúng |
| DE-28 | URL | Nested URL query parameter | Parse nested URL đúng một lần theo lớp |
| DE-29 | URL | next redirect target ngoài allowlist | Reject, dù encoded nhiều vòng |
| DE-30 | URL | Protocol-relative redirect URL | Theo redirect policy |
| DE-31 | URL | Scheme không cho phép | Reject ngoài URL allowlist |
| DE-32 | URL | HTML href chứa &amp; separator | DOM URL có separator & đúng |
| DE-33 | URL | URL semantic string bị HTML-encode hai lần | Test phát hiện href sai |
| DE-34 | URL | Raw URL string dùng làm HTML attribute source | Attribute encoding đúng |
| DE-35 | Path | Raw .. parent segment | Reject theo path policy |
| DE-36 | Path | Percent-encoded parent segment | Không bypass validator |
| DE-37 | Path | Double percent-encoded parent segment | Không bypass qua double decoding |
| DE-38 | Path | Encoded path separator | Không đổi path semantics ngoài contract |
| DE-39 | Path | Backslash và platform differences | Path policy đúng platform |
| DE-40 | Path | Encoded slash tại CDN/backend | Cùng resource identity hoặc reject |
| DE-41 | Proxy | Gateway và backend normalize khác | Test phát hiện differential |
| DE-42 | Proxy | Router decode thêm một lần | Không bypass authorization |
| DE-43 | Proxy | WAF kiểm tra raw, backend semantic | App-level validation bảo vệ |
| DE-44 | Cache | Raw/decoded path tạo hai cache keys | Không cross-scope leak |
| DE-45 | Cache | Query parameter order khác | Resource/cache auth nhất quán |
| DE-46 | JS | JSON.stringify data nhúng inline | Có HTML-script boundary protection |
| DE-47 | JS | Raw dấu < trong serialized state | HTML parser không thoát script |
| DE-48 | JS | Script closing-shaped text trong data | Không tạo thêm script/markup |
| DE-49 | JS | Quote/backslash trong serialized JSON | JSON.parse round trip đúng |
| DE-50 | JS | U+2028/U+2029 | Serialization theo runtime policy |
| DE-51 | JS | application/json script data block | HTML-parser-safe source |
| DE-52 | JS | Dữ liệu JSON parse rồi đưa innerHTML | Không bỏ text/sanitizer policy |
| DE-53 | JS | User text thành JS source/template literal | Không cho compile untrusted code |
| DE-54 | CSS | Theme color chỉ enum | Không nhận arbitrary declaration |
| DE-55 | CSS | CSS URL ngoài allowlist | Reject theo asset/URL policy |
| DE-56 | CSS | CSS escaped identifier được escape lại | Không đổi selector semantics |
| DE-57 | Template | Jinja autoescape với raw text | Chỉ một lớp HTML encoding |
| DE-58 | Template | Jinja preescape + autoescape | Regression test phát hiện double encoding |
| DE-59 | Template | Jinja safe với untrusted raw data | Không cho bypass |
| DE-60 | Template | Markup wrapper từ dữ liệu chưa sanitize | Không nâng trust |
| DE-61 | Template | EJS escaped interpolation | Hiển thị semantic text |
| DE-62 | Template | EJS raw interpolation từ client | Không chấp nhận ngoài policy |
| DE-63 | Template | Razor string interpolation | Autoescape như contract |
| DE-64 | Template | Html.Raw trên user input | Không dùng |
| DE-65 | React | JSX string interpolation | Không parse markup |
| DE-66 | React | dangerouslySetInnerHTML từ input | Sanitization/trusted policy |
| DE-67 | Vue | v-html với user data | Sanitization/trusted policy |
| DE-68 | Storage | Raw semantic text lưu vào DB | Không pre-HTML-encode |
| DE-69 | Storage | DB chứa literal entity text | Không unescape đoán mò |
| DE-70 | Storage | Legacy preescaped record | Migration có provenance/rollback |
| DE-71 | Queue | Retry cùng payload semantic | Không tăng encoding layers |
| DE-72 | Queue | Service A encode HTML trước gửi JSON | Test phát hiện contract drift |
| DE-73 | Logging | JSON log sau đó HTML log viewer | Hai layers đúng, không raw-HTML injection |
| DE-74 | Logging | Raw user value chứa CRLF | Structured logging, không split event |
| DE-75 | CSV | HTML entity trong CSV output | Không dùng HTML encoding thay CSV policy |
| DE-76 | CSV | Formula-like cell text | Spreadsheet-specific policy |
| DE-77 | Email | Tracking URL chứa nested URL | Percent+HTML encoding đúng thứ tự |
| DE-78 | Signed data | Raw bytes vs normalized bytes | Chữ ký kiểm tra đúng representation |
| DE-79 | Auth | Encoded resource ID khác decoded ID | Không vượt principal/tenant scope |
| DE-80 | Auth | URL redirect sau decode nhiều lớp | Không bypass allowlist |
| DE-81 | Output | Một response có HTML và JSON content | Mỗi sink dùng đúng serializer |
| DE-82 | Output | HTML text value là literal &amp; | Không tự decode thành & sai nghĩa |
| DE-83 | Output | Non-HTML PDF plain text | Không chèn entities khi không cần |
| DE-84 | Resource | Chuỗi percent-encoded rất dài | Byte/time bounds |
| DE-85 | Resource | Decode loop vô hạn | Không có loop không giới hạn |
| DE-86 | Resource | Nhiều validation errors/encoded variants | Error logs bị giới hạn |
| DE-87 | CSP | Inline script hydration | Không nới CSP chỉ vì data embedding |
| DE-88 | Sanitizer | Rich HTML cần tag allowlist | Sanitizer có test URI/attr policy |
| DE-89 | Sanitizer | Sanitize rồi transform/decode thêm | Không phá bất biến sanitized output |
| DE-90 | Unicode | NFC/NFD khác trong identifier | Canonicalization contract nhất quán |
| DE-91 | Search | Search index nhận HTML entity text | Không đổi semantic search value |
| DE-92 | Search | Search preview/snippet | Text-safe rendering/escape đúng |
| DE-93 | Support | Admin viewer render stored text | Không dùng raw HTML vì “internal” |
| DE-94 | DB | Stored filter được sử dụng thành SQL | Parameterization/grammar, không decode bypass |
| DE-95 | API | REST query values qua framework parser | Không gọi decodeURIComponent thêm ngoài contract |
| DE-96 | API | Resource identifier plain UUID | Reject encoded aliases nếu không cho phép |
| DE-97 | Upgrade | Proxy/framework đổi decode semantics | Regression PASS |
| DE-98 | Upgrade | Template engine đổi autoescape settings | Regression PASS |
| DE-99 | Privacy | Audit raw/decoded representations | Không leak secrets/PII |
| DE-100 | E2E | Browser + proxy + API + DB + render | Semantic value và quyền được giữ |

### 17.1. Cách chọn cases theo use case

Không phải mọi sản phẩm dùng React, Jinja, CSS, PHP, CDN hoặc PostgreSQL cùng lúc. Chọn test tương ứng với các boundaries thực, nhưng **không bỏ qua những nơi khác có thể consume một giá trị đã encode**. Tối thiểu một web API thường cần:

- HTML text/attribute tests;
- URL query encoding tests;
- Parser/validation/authorization consistency;
- Autoescaping regression;
- DB semantic storage;
- API JSON round trip;
- Browser DOM assertions.

### 17.2. Thứ tự test nên theo luồng dữ liệu thật

Không chỉ gọi từng helper riêng. Tập hợp:

~~~text
Input bytes
  -> middleware/router parsing
  -> DTO/service
  -> storage/queue
  -> renderer/source serializer
  -> browser/parser
  -> observable semantic value
~~~

Tại mỗi boundary, ghi một biểu diễn test-only có giới hạn (không có dữ liệu thật). Nếu có hai nơi decode cùng encoding mà không được thiết kế, test phải phát hiện và mô tả bước gây lỗi.

### 17.3. Không xem source có nhiều entity là bằng chứng đủ

Một HTML document có **&amp;** là hoàn toàn bình thường. Các câu hỏi đúng là:

- Dữ liệu được truyền vào renderer là semantic hay pre-escaped?
- Browser textContent có khôi phục đúng text không?
- Raw input có thể tạo HTML node/JS code không?
- Một bước decode mới có xảy ra sau validation không?
- Mỗi lớp escaping bảo vệ grammar nào?

**Không sửa một cảnh báo double encoding bằng cách loại bỏ encoding lớp ngoài vốn cần thiết.**


### 17.4. Không lạm dụng canonicalization trong security logging

Audit nên ghi reason code, request ID và route; nếu cần raw/canonical representation cho điều tra, lưu riêng trong evidence store có quyền/retention phù hợp. Tránh logging cả raw, decoded nhiều lớp và HTML-rendered string không giới hạn vì tăng nguy cơ leakage và log injection.

### 17.5. Monitoring những dấu hiệu cụ thể

Một metric hữu ích có thể đếm:

~~~text
output_double_encoding_regression_total
url_decoding_policy_rejection_total
template_raw_output_usage_total
unsafe_dom_sink_finding_total
ambiguous_encoded_path_rejected_total
~~~

Đây là tên metric minh họa, không phải chuẩn chung. Labels nên dùng route/context/reason code, không dùng raw user value, encoded URL hoặc PII làm nhãn có cardinality cao.

## 18. Những sai lầm thường gặp

### “Encode dữ liệu ở input và encode lại ở output sẽ an toàn gấp đôi”

Không đúng. Mã hóa HTML trước khi lưu và tiếp tục HTML-encode khi render thường làm UI hiện entity literal. Nó còn tạo nguy cơ một developer khác bật raw HTML để chữa lỗi hiển thị, dẫn đến mất bảo vệ XSS.

### “Thấy &amp;lt; trong HTML source là có XSS”

Không. Trong một HTML text node thông thường, parser decode character references một lượt; **&amp;lt;** sẽ hiển thị literal **&lt;**. XSS chỉ có thể xuất hiện trong các điều kiện có thêm một bước decode/HTML parse hoặc sink khác không an toàn.

### “HTML parser sẽ tự giải mã entity liên tục”

Không. Không giả định recursion tự động trong một lần HTML text parsing. Cần xác định chính xác decoder nào được gọi ở mỗi bước.

### “Cứ decode cho đến khi không còn % hoặc &amp; là xong”

Sai. Một dấu percent hoặc entity literal có thể là dữ liệu người dùng thực sự muốn lưu. Decode loop gây đổi semantics, bypass validation hoặc cạn tài nguyên.

### “Dữ liệu trong DB là đã sạch, không cần kiểm tra khi xuất”

Không. Data có thể được decode hoặc diễn giải ở HTML, JavaScript, URL, SQL, CSV, template hay prompt. Stored data vẫn cần output encoding/sanitization theo sink.

### “Một helper HTML escape dùng được cho mọi vị trí trên trang”

Không. HTML text, HTML attribute, HTML script, JavaScript string, CSS, URL component và srcdoc có grammar khác nhau. Không dùng một encoder chung cho mọi context.

### “Tất cả chuỗi đã percent-encoded đều có thể decode thêm một lần”

Không. Một giá trị có thể chứa literal **%2F**. Chỉ decode theo protocol contract tại lớp được chỉ định.

### “WAF/proxy đã decode và lọc, backend khỏi kiểm tra”

Không. Proxy và backend có thể normalize khác nhau. Application cần validation/authorization trên semantic resource nó sử dụng và safe filesystem/query operations.

### “Nếu URL có %252F thì chắc chắn bị diễn giải thành slash”

Không chắc. Điều đó chỉ xảy ra khi pipeline thực sự decode percent encoding hai lần. Cần kiểm thử topology, không suy đoán.

### “URL encode một lần rồi HTML attribute encode là double encoding sai”

Không. Đây có thể là hai encoding layers chính xác vì URL component và HTML source là hai ngữ pháp khác nhau.

### “URLSearchParams.set cần encodeURIComponent trước”

Không. URLSearchParams đã encode query value khi serialize. Pre-encoding thường tạo double percent encoding và làm semantic value sai.

### “HTML source có &amp; trong href nghĩa là URL query bị hỏng”

Không. HTML parser khôi phục **&amp;** thành dấu **&** ở DOM attribute. Đây là encoding đúng để đặt URL có query separator vào HTML source.

### “setAttribute yêu cầu truyền HTML-escaped text”

Không. setAttribute nhận giá trị thuộc tính semantic; pre-HTML-encoding có thể làm attribute value sai. Tuy vậy, URL/event/CSS attributes vẫn cần policy riêng.

### “textContent sẽ decode &lt; thành dấu <”

Không. textContent nhận và lưu literal string; nó không parse HTML entities từ input.

### “JSON.stringify đủ để nhúng mọi user value vào HTML script”

Không. HTML parser quyết định script boundary trước JavaScript parser. Cần HTML-script-safe JSON serialization hoặc tránh inline embedding.

### “Script type=application/json không phải là HTML parser context”

Không đúng. Nội dung không thực thi như JS, nhưng closing script element vẫn được nhận diện bởi HTML parser.

### “Html.Raw, Jinja safe hoặc dangerouslySetInnerHTML sẽ chữa double-encoding”

Chúng có thể tắt/bypass escaping và mở rủi ro XSS. Chỉ dùng trusted HTML/sanitized content với policy rõ, không dùng làm bản vá UX cho semantic text đã encode sai.

### “React, Razor hoặc EJS tự an toàn trong mọi props/sinks”

Không. Text interpolation thường có xử lý an toàn, nhưng raw HTML, URL, CSS, script hydration và các APIs đặc biệt cần kiểm tra riêng.

### “Sanitize rich HTML xong có thể decode/transform bất kỳ”

Không. Một bước decode hoặc reparse sau sanitizer có thể làm thay đổi markup/attribute semantics. Chỉ render sanitized output qua một pipeline có hợp đồng và test rõ.

### “HTML escaping có thể bảo vệ khỏi SQL injection và path traversal”

Không. SQL cần parameterization; path cần allowlist/normalization/containment; HTTP URL cần parser/URL policy. HTML escaping không phù hợp các ngữ pháp đó.

### “Có thể kiểm tra độ an toàn bằng cách so raw HTML source”

Chưa đủ. Cần so **semantic text**, **serialized source** và **DOM behavior**, vì cùng dữ liệu có thể có nhiều biểu diễn hợp lệ.

### “Chuyển tên field thành encodedText là đủ mô tả representation”

Không. Cần ghi rõ encoding type, context, encoding level, điểm decode/encode, ownership và consumer policy. Một tên biến không ngăn các service encode thêm lần nữa.

### “Một lỗi UI entity chỉ là lỗi thẩm mỹ”

Nó thường là lỗi representation/contract. Các workaround decode thêm hoặc tắt autoescape có thể tạo security regression. Hãy truy nguồn hai lần encode thay vì vá ở browser.

### “Chữ ký hoặc cache không bị ảnh hưởng vì semantic value giống nhau”

Không chắc. Chữ ký có thể dựa raw bytes; cache identity, WAF và authorization có thể dựa canonical value. Nếu các lớp không đồng nhất, nguy cơ integrity hoặc data leak xuất hiện.

## 19. Tình huống thực hành và quyết định kiến trúc

### 19.1. Form hiển thị tên chứa dấu ampersand

**Tình huống:** Người dùng nhập **Tom & Jerry**. Backend đã HTML-encode thành **Tom &amp; Jerry** trước khi ghi DB. Template engine autoescape thêm khi render.

**Quan sát:** UI hiển thị **Tom &amp; Jerry** thay vì tên gốc.

**Sửa đúng ranh giới:** Dùng semantic text ở data model; renderer autoescape một lần. Với legacy records, cần migration/provenance, không bật raw HTML tùy tiện.

### 19.2. Tìm kiếm có dấu percent

**Tình huống:** Frontend gọi encodeURIComponent trên searchTerm rồi đưa kết quả vào URLSearchParams.set.

**Quan sát:** Server nhận percent sequences còn nguyên, search không khớp.

**Sửa:** Truyền searchTerm semantic cho URLSearchParams; backend chỉ dùng query value đã được framework parse theo contract. Test round trip với dấu %, &, slash, space và Unicode.

### 19.3. API route qua gateway có hai decoder

**Tình huống:** Gateway kiểm tra request target, framework decode path parameter, service lại decode thêm.

**Rủi ro:** Resource ID có thể đổi sau validation. Nếu path được dùng vào filesystem hoặc authorization, rủi ro lớn hơn lỗi hiển thị.

**Sửa:** Contract canonical path, một tầng decode có trách nhiệm, reject ambiguous forms khi cần; authorization trên final semantic identifier và safe filesystem APIs. Test gateway/router thực.

### 19.4. Dashboard nội bộ render stored customer note

**Tình huống:** Note được lưu như text. Dashboard dùng innerHTML để preserve line breaks.

**Rủi ro:** Text user-supplied được parse như markup; nếu note đã chứa entities, việc decode thêm hoặc raw HTML có thể mở second-order XSS.

**Sửa:** Dùng textContent và CSS **white-space: pre-wrap** để giữ line breaks nếu phù hợp. Rich HTML phải qua sanitizer/allowlist riêng.

### 19.5. Email tracking link có nested URL

**Tình huống:** Một URL đích có query params được nhúng trong parameter của tracking URL rồi đặt vào HTML email href.

**Phân biệt:** Đó có thể cần nhiều lớp encoding chính xác. Dựng từng URL bằng URL parser/query APIs, rồi attribute-encode HTML source. Đồng thời chống open redirect và bảo vệ signed/tracking destinations.

### 19.6. Microservice A và B có khác contract

**Tình huống:** A gửi chuỗi HTML-escaped trong JSON; B tưởng raw semantic text, encode lại trước khi xuất.

**Sửa:** Contract JSON field ghi rõ semantic text, không presentation-encoded. Tạo consumer contract tests và migration dữ liệu cũ.

### 19.7. Trình xem log hiển thị entities

**Tình huống:** Application logs chứa HTML entities do encoder của frontend được reuse, log viewer tiếp tục HTML escape.

**Sửa:** Log structured semantic fields đã kiểm soát privacy, viewer dùng text rendering; không decode rồi đưa raw vào HTML. Không dùng raw user field làm metric label hoặc event field name.

### 19.8. Hydration state trong script element

**Tình huống:** Server render JSON vào inline script từ một object chứa user text. JSON hợp lệ nhưng HTML parser có thể nhận diện script boundary trong raw source.

**Sửa:** Chuyển sang API JSON hoặc framework hydration serializer đúng context. Nếu phải nhúng, dùng script-safe JSON encoding và test cả HTML parser DOM structure lẫn JSON.parse semantic round trip; không nới CSP ngoài policy.

### 19.9. Search index và gợi ý autocomplete

**Tình huống:** Một index nhận pre-HTML-encoded data; search ranking, highlights và suggestions lấy dữ liệu sai semantic value.

**Sửa:** Index semantic text, encode theo mỗi output sink. Khi highlight có markup, đảm bảo markup do search component/server tạo có source đáng tin và query snippets được escape/sanitize phù hợp.

### 19.10. Chuyển trang với returnTo từ user

**Tình huống:** Login flow có returnTo URL. Một helper decode nhiều lần để hỗ trợ legacy query strings.

**Rủi ro:** URL validation có thể kiểm tra một representation còn redirect dùng representation khác.

**Sửa:** Parse exact semantic destination, enforce relative/host/scheme policy sau đúng protocol decoding, không decode loop. Test URL aliases, double encoding và error handling.

## 20. Checklist review pull request

### 20.1. Data representation và ownership

- [ ] Đã xác định semantic value của mỗi field trước encoding.
- [ ] Đã xác định mỗi field trong DB/queue là raw semantic text, HTML source hay URL semantic value.
- [ ] Không lưu pre-HTML-escaped text vào DB nếu chỉ cần text.
- [ ] Không tự decode literal entities/percent sequences theo heuristic.
- [ ] Không đánh dấu user text là trusted HTML chỉ vì đã encoded.
- [ ] Có type/schema/version khi cần lưu sanitized HTML.
- [ ] Không dùng **safe**, **raw**, **unescaped** để che double-encoding bug.
- [ ] Retry/queue worker không tăng encoding layers sau mỗi lần xử lý.
- [ ] Legacy migration có provenance, literal entity test và rollback plan.

### 20.2. HTML, JS, CSS và templates

- [ ] Plain text được hiển thị qua textContent/framework text binding hoặc HTML autoescape.
- [ ] HTML text escaping chỉ được thực hiện khi tạo HTML source, không trước đó một cách tùy tiện.
- [ ] Quoted HTML attributes được encode đúng ngữ cảnh.
- [ ] DOM setAttribute nhận semantic value, không pre-HTML-encoded string.
- [ ] Không dùng innerHTML/outerHTML với untrusted plain text.
- [ ] Rich HTML đi qua sanitizer với allowlist tags/attributes/URL schemes.
- [ ] Event-handler attributes không nhận untrusted code.
- [ ] srcdoc, CSS declarations và URL attributes được review riêng.
- [ ] Script/hydration JSON có HTML-script parser boundary protection.
- [ ] Không dùng JSON.stringify đơn độc làm bằng chứng inline script safe.
- [ ] Không tự nối user text vào JavaScript source/template literal.
- [ ] Template autoescaping không bị vô hiệu hóa để chữa double escaping.
- [ ] React/Vue/Razor/EJS/Jinja raw HTML APIs có đường cấp quyền rõ.
- [ ] CSS values dùng CSSOM/allowlist khi có thể.
- [ ] CSP và Trusted Types được xem xét như defense in depth khi phù hợp.

### 20.3. URL, proxy và decoding boundaries

- [ ] Query params được encode theo component, không encode cả URL tùy tiện.
- [ ] Không encodeURIComponent trước URLSearchParams.set cho cùng một value.
- [ ] URL được render trong HTML attribute có HTML attribute encoding riêng.
- [ ] Hai lớp URL percent + HTML attribute được phân biệt với double encoding cùng context.
- [ ] URL scheme/host/path/destination có policy riêng.
- [ ] Redirect URLs không vượt allowlist hoặc tạo open redirect.
- [ ] Parser chỉ decode số lớp đã được protocol định nghĩa.
- [ ] Không có decode loop “đến khi hết percent/entity”.
- [ ] Invalid percent sequences có handling nhất quán.
- [ ] Path authorization dùng canonical semantic identity.
- [ ] Filesystem access dùng safe path APIs, không phụ thuộc proxy string filter.
- [ ] CDN/WAF/reverse proxy/router/backend được test end-to-end.
- [ ] Cache keys và authorization dùng cùng identity/scope.
- [ ] Literal percent text và encoded delimiters có regression tests.
- [ ] Unicode/case/path normalization differences được review.

### 20.4. Downstream, reliability và quan sát

- [ ] DB và search index giữ semantic data phù hợp use case.
- [ ] JSON API dùng JSON serializer, không HTML escape trước khi gửi.
- [ ] CSV/spreadsheet có formula policy riêng, không dùng HTML encoding.
- [ ] Logs dùng structured fields và viewer text-safe; không ghi raw secrets.
- [ ] Signed payload validation dùng đúng raw/canonical bytes theo giao thức.
- [ ] Input/output size, time và decode step limits có policy.
- [ ] Error messages không phản chiếu raw payload hoặc decoded secrets.
- [ ] Metric labels không chứa raw encoded paths/PII gây high cardinality.
- [ ] Authorization và tenant isolation vẫn áp khi content đã encoded.
- [ ] Dữ liệu lưu trong DB vẫn được coi là untrusted ở mọi interpreter mới.
- [ ] Test source bytes, semantic values và DOM behavior riêng biệt.
- [ ] Có browser integration tests cho HTML entity non-recursion.
- [ ] Có gateway integration tests cho encoded/double encoded routing.
- [ ] Có tests cho retry, queue và legacy stored entities.
- [ ] Có regression sau nâng template/URL/framework/proxy versions.
- [ ] Step 4 chỉ ghi/readback/status; vòng Content QA chuyên môn thuộc Step 6.

## 21. Câu hỏi tự đánh giá

**Câu 1. Double encoding là gì?**

**Trả lời:** Thường là việc áp cùng một phép encoding hai lần lên một giá trị vốn đã encode theo cùng context. Nó có thể làm hiển thị sai hoặc tạo nhiều biểu diễn không nhất quán. Không phải cứ có hai bước encoding là lỗi: nếu chúng bảo vệ hai lớp ngữ pháp khác nhau thì có thể hoàn toàn đúng.

**Câu 2. &lt; và &amp;lt; khác nhau thế nào trong HTML source?**

**Trả lời:** HTML parser của một text node thông thường diễn giải **&lt;** thành ký tự **<** trong text. Với **&amp;lt;**, nó diễn giải **&amp;** thành **&**, và text node chứa literal **&lt;**, không tự parse tiếp thành dấu **<** hay thành HTML element.

**Câu 3. Dùng html.escape hai lần cho “Tom & Jerry” dẫn tới gì?**

**Trả lời:** Lần đầu tạo **Tom &amp; Jerry**, lần thứ hai tạo **Tom &amp;amp; Jerry**. Khi HTML parser xử lý source lần hai, UI có thể hiển thị **Tom &amp; Jerry** thay vì tên gốc.

**Câu 4. Lỗi double HTML encoding có tự gây XSS không?**

**Trả lời:** Không tự động. Nó thường làm text hiển thị sai; rủi ro XSS phát sinh khi dữ liệu được decode/parse thêm ở một sink có quyền diễn giải HTML hoặc khi developer tắt escaping để chữa triệu chứng.

**Câu 5. %2F và %252F khác nhau như thế nào?**

**Trả lời:** **%2F** là percent encoding của dấu **/**. **%252F** là encoding của chuỗi literal **%2F**, vì dấu percent được encode thành **%25**. Decode một lần lần lượt cho **/** hoặc **%2F**.

**Câu 6. Tại sao không decodeURIComponent lặp cho đến khi không còn percent?**

**Trả lời:** Vì literal percent sequences có thể là dữ liệu hợp lệ. Decode thêm thay đổi semantic value và có thể sinh path separator/operator sau khi validation, gây bypass hoặc data corruption.

**Câu 7. HTML attribute source chứa &amp; trong href có phải double encoding không?**

**Trả lời:** Không nhất thiết. Dấu ampersand phân cách query parameters trong URL phải được HTML-attribute-encoded thành **&amp;** khi viết HTML source; URL query values cũng có thể percent-encoded riêng.

**Câu 8. Khi dùng URLSearchParams.set, có cần encodeURIComponent value trước không?**

**Trả lời:** Thông thường không. URLSearchParams tự serialize query value theo percent encoding. Pre-encoding sẽ khiến dấu percent bị encode thêm, dẫn đến semantic value khác.

**Câu 9. Vì sao setAttribute("title", value) không cần HTML-escape trước?**

**Trả lời:** DOM API nhận semantic attribute value, không nhận HTML source string. Browser xử lý serialization khi cần. Tuy nhiên thuộc tính URL, event handlers hoặc CSS cần kiểm soát riêng.

**Câu 10. Khi chỉ cần hiển thị text từ user, nên chọn innerHTML hay textContent?**

**Trả lời:** Chọn **textContent**, vì nó tạo text node mà không parse user string thành markup.

**Câu 11. Browser có tự HTML-decode chuỗi từ textContent không?**

**Trả lời:** Không. Nếu input là literal **&lt;**, textContent hiển thị chính **&lt;**. Không dùng innerHTML để giải mã một field vì làm thay đổi trust boundary.

**Câu 12. Tại sao JSON.stringify không tự đủ an toàn để nhúng user data vào inline script?**

**Trả lời:** Vì HTML parser xử lý script element boundaries trước khi JavaScript engine phân tích JSON/JS source. Dữ liệu phải an toàn cho cả HTML-script context hoặc nên chuyển qua JSON API riêng.

**Câu 13. application/json script block có bỏ qua HTML parser không?**

**Trả lời:** Không. Block không được thực thi như JS nhưng HTML parser vẫn nhận diện closing script element. Cần HTML-script-safe serialization khi nhúng dữ liệu chưa tin vào source.

**Câu 14. HTML escaping có làm một URL href an toàn không?**

**Trả lời:** Nó giúp bảo vệ cấu trúc HTML attribute, nhưng không kiểm tra URL scheme, host, redirect target hoặc authorization. Các chính sách đó phải có trước khi render.

**Câu 15. Tại sao stored data không tự đáng tin?**

**Trả lời:** Dữ liệu đã lưu có thể được đọc rồi đưa vào SQL, template, HTML, JS, CSV, URL hoặc prompt. Ở mỗi interpreter, dữ liệu phải được kiểm soát theo ngữ cảnh và quyền hiện tại.

**Câu 16. Vì sao không nên pre-HTML-encode text trước khi lưu DB?**

**Trả lời:** Nó trộn presentation format với data model, khiến JSON/search/CSV consumers nhận string sai và template autoescape có thể tạo double encoding. Ưu tiên semantic text và encode tại sink.

**Câu 17. Có thể tự decode toàn bộ dữ liệu legacy vì thấy nhiều &amp; không?**

**Trả lời:** Không. Một user có thể thật sự nhập literal entity text. Nếu thiếu provenance, heuristic decode có thể làm dữ liệu sai hoặc tạo markup ở một lần render không an toàn. Cần migration có kiểm chứng.

**Câu 18. Double decoding ở gateway có thể dẫn đến lỗi gì?**

**Trả lời:** Nếu gateway, router, backend validate hoặc authorize khác representation mà filesystem/query/cache sử dụng, có thể tạo path/identifier ambiguity, traversal hoặc cross-scope access tùy pipeline. Không phải mọi deployment tự decode hai lần.

**Câu 19. WAF đã lọc URL thì có bỏ application path validation không?**

**Trả lời:** Không. WAF và backend có thể decode/normalize khác nhau. Application phải validate semantic identifier cuối cùng và dùng safe filesystem/parameterized query APIs.

**Câu 20. Khi nào hai lớp encoding là đúng?**

**Trả lời:** Khi dữ liệu nằm trong hai ngôn ngữ lồng nhau. Ví dụ URL-encode query value, sau đó HTML attribute encode URL khi đặt vào href trong HTML source.

**Câu 21. Tại sao escape HTML không đủ chống stored SQL injection?**

**Trả lời:** SQL có grammar khác HTML. Stored string khi dùng trong SQL phải là bound parameter hoặc qua typed query/identifier allowlist, không dùng HTML-escaped text làm cú pháp SQL.

**Câu 22. Rich HTML và plain text cần được đối xử khác nhau ra sao?**

**Trả lời:** Plain text render qua autoescape/textContent. Rich HTML chỉ render sau sanitizer policy được review; không dùng raw HTML sink cho plain text hoặc giải mã tùy tiện sau khi sanitize.

**Câu 23. Kiểm thử double encoding cần đo những gì?**

**Trả lời:** Phải kiểm tra semantic input/DB value, serialized output source, browser DOM value/structure, URL parser result và các ranh giới proxy/backend khi liên quan. Chỉ nhìn raw source là chưa đủ.

**Câu 24. Vì sao signed bytes và canonicalized bytes quan trọng?**

**Trả lời:** Chữ ký thường gắn với một biểu diễn byte cụ thể. Nếu producer và consumer encode/normalize khác nhau, xác minh có thể sai hoặc resource identity không khớp. Tuân theo canonicalization/signature protocol rõ.

**Câu 25. Một code review tốt nên hỏi gì đầu tiên khi thấy HTML entities lồng nhau?**

**Trả lời:** Giá trị semantic ban đầu là gì? Nó được HTML-encode ở đâu và bởi ai? Có được encode lại bởi template không? Browser hiển thị text gì? Có ai bật raw HTML hoặc decode sau validation để chữa lỗi không?

**Câu 26. Vì sao encode hai lần không phải “phòng thủ nhiều lớp”?**

**Trả lời:** Phòng thủ nhiều lớp dùng các kiểm soát **khác nhau** phù hợp ranh giới: validation, authorization, parameterization, output encoding và resource limits. Encode lặp cùng một ngữ pháp không thay các kiểm soát đó.

**Câu 27. Có nên HTML-encode text trước khi gửi JSON API để frontend an toàn hơn?**

**Trả lời:** Không theo mặc định. JSON API nên trả semantic values qua JSON serializer; frontend chọn safe sink như textContent hoặc framework text binding. Nếu server cần nhúng JSON trực tiếp trong HTML source, đó là context khác có yêu cầu riêng.

**Câu 28. Tại sao cache identity quan trọng khi có nhiều representations của URL?**

**Trả lời:** Nếu cache key dựa raw path còn authorization/backend lookup dựa decoded path, các requests khác nhau có thể được xem là cùng resource hoặc khác resource không nhất quán. Cần canonical identity và tenant scope thống nhất.

**Câu 29. Khi nào cần sanitize thay vì encode?**

**Trả lời:** Khi nghiệp vụ thực sự cho phép một tập HTML markup có chủ đích như in đậm, liên kết hoặc danh sách. Sanitizer quyết định tags/attributes/URL được giữ; encode biến markup thành text. Hai thao tác không thay nhau.

**Câu 30. Nguyên tắc tổng quát ngăn double encoding và decoding bypass là gì?**

**Trả lời:** Giữ semantic data và trust provenance rõ; xác định mỗi parser/serializer chịu trách nhiệm lớp nào; decode đúng contract, không decode loop; validate và authorize trên giá trị cuối sẽ dùng; encode theo sink hiện tại; kiểm thử end-to-end cả source lẫn semantic output.

## Kết luận

**Double encoding không chỉ là câu chuyện ký tự HTML hiển thị thành entities.** Nó phản ánh việc các thành phần trong hệ thống chưa thống nhất xem một string là **semantic data**, **serialized URL**, **HTML source**, **script data** hay **trusted markup**. Khi encode hai lần cùng ngữ pháp, dữ liệu có thể bị méo; khi decode quá nhiều ở những ranh giới khác nhau, giá trị đã qua validation có thể trở thành cú pháp điều hướng hoặc markup ngoài ý định.

Cần phân biệt hai trường hợp: **double encoding cùng lớp thường là lỗi**, còn **encoding cho các lớp ngữ pháp lồng nhau** như URL query component rồi HTML attribute là hoạt động đúng. Hãy lưu dữ liệu semantic khi có thể, dùng framework autoescaping/text APIs đúng sink, không tự bật raw HTML để chữa lỗi, không decode percent/entity lặp tùy ý, và giữ authorization/identifier semantics nhất quán giữa proxy, service, cache, database và browser.

Một hệ thống có thể được coi là vững chắc hơn khi các tests chứng minh **giá trị gốc được bảo toàn, data không trở thành code ở interpreter cuối, không có decode thêm sau security check, và quyền truy cập resource không bị thay đổi bởi cách viết encoded tương đương**. Đó chính là vai trò của output encoding theo ngữ cảnh trong chiến lược phòng injection nhiều lớp.





