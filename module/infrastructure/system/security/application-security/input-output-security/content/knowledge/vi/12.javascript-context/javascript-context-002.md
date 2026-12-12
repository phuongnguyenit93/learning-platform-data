# Serialize dữ liệu thành JSON an toàn cho script

## Mục tiêu và phạm vi

Ứng dụng thường cần đưa một phần dữ liệu từ server sang JavaScript ở trình duyệt, chẳng hạn cấu hình giao diện, thông tin người dùng hiện tại hoặc dữ liệu khởi tạo trang. Cách làm có vẻ đơn giản là gọi `JSON.stringify()` rồi chèn kết quả vào HTML. Tuy nhiên JSON serializer chỉ bảo đảm cú pháp JSON; nó không tự bảo vệ dữ liệu khi JSON được đặt bên trong tài liệu HTML, đặc biệt là nội dung của phần tử `script`.

Một chuỗi dữ liệu có thể chứa `</script>`. HTML parser nhận diện thẻ đóng script ngay cả khi chuỗi đó nằm trong JSON string hoặc phần tử `script` có `type="application/json"`. Nếu dữ liệu kết thúc phần tử script sớm, phần còn lại có thể bị diễn giải như HTML hoặc JavaScript ngoài ý muốn. Đây là một nguồn XSS khi dữ liệu không tin cậy được nhúng vào trang.

Bài học thuộc chương **JavaScript context** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Trọng tâm ở đây là serialize dữ liệu thành JSON an toàn khi JSON được nhúng trong script context, đồng thời giữ rõ ranh giới giữa JSON serialization và HTML/JavaScript output encoding.

Ba nguyên tắc chính:

- Ưu tiên truyền dữ liệu qua API JSON riêng và để client parse bằng JSON parser.
- Nếu cần nhúng dữ liệu vào HTML, dùng serializer chuyên biệt cho script context, bảo đảm các ký tự có thể kết thúc thẻ `script` được biểu diễn bằng escape JSON.
- Chỉ đưa DTO chứa các trường được phép ra trình duyệt; JSON serialization an toàn không thay thế phân quyền hoặc bảo vệ bí mật.

## 1. JSON serialization và JavaScript context là hai việc khác nhau

JSON là định dạng dữ liệu. `JSON.stringify()` chuyển một giá trị JavaScript thành JSON text. Ví dụ:

```js
const data = {
  displayName: "An & Bình",
  active: true,
  count: 3
};

const json = JSON.stringify(data);
// {"displayName":"An & Bình","active":true,"count":3}
```

Kết quả là JSON hợp lệ. Nhưng nếu JSON text được chèn vào tài liệu HTML, HTML parser sẽ xử lý tài liệu theo quy tắc HTML trước khi JavaScript hoặc JSON parser sử dụng nội dung đó. Trong phần tử `script`, HTML parser ở chế độ raw text/script data; nó vẫn tìm thẻ đóng `</script` trong nội dung, không quan tâm đoạn đó có nằm trong dấu nháy JSON hay không.

Ví dụ nguy hiểm:

```js
const userData = {
  name: "Mai</script><img src=x onerror=alert(1)>"
};
const json = JSON.stringify(userData);
// JSON vẫn chứa chuỗi </script> nguyên dạng.
```

Nếu đưa `json` trực tiếp vào phần tử script trong HTML, chuỗi `</script>` có thể kết thúc phần tử. Phần HTML còn lại được parser xử lý như markup. Kẻ tấn công có thể lợi dụng điều này để chèn phần tử, thuộc tính hoặc nội dung script.

**JSON hợp lệ không đồng nghĩa an toàn khi nhúng vào HTML.** Cần xem cả parser tiếp nhận dữ liệu (HTML parser) và parser sử dụng dữ liệu sau đó (JSON parser hoặc JavaScript engine).

## 2. Vì sao thẻ script vẫn có rủi ro với JSON

### 2.1. Phần tử script có type application/json

Một mẫu phổ biến để nhúng dữ liệu khởi tạo là:

```html
<script id="page-data" type="application/json">
{"name":"Mai"}
</script>
```

Với `type="application/json"`, nội dung không được thực thi như JavaScript. Client có thể đọc `textContent` rồi gọi `JSON.parse()`. Tuy nhiên, phần tử vẫn là phần tử `script` trong HTML parser. Chuỗi `</script>` xuất hiện trong nội dung vẫn có thể kết thúc phần tử trước khi JSON parser chạy.

Do đó, chuyển từ executable script sang JSON data block giảm việc thực thi trực tiếp nhưng không tự loại bỏ rủi ro HTML parsing. Nội dung vẫn cần được serialize an toàn cho script element.

### 2.2. Dấu nháy JSON không bảo vệ thẻ đóng script

JSON string có dấu nháy bao quanh, nhưng HTML parser không phân tích cú pháp JSON để biết nó đang ở trong string. Khi thấy chuỗi ký tự phù hợp với end tag `script`, parser có thể chuyển sang trạng thái kết thúc phần tử. Việc escape dấu nháy `"` theo JSON không giải quyết được `</script>`.

Ví dụ, JSON:

```json
{"message":"</script><script>alert(1)</script>"}
```

có thể hoàn toàn hợp lệ theo JSON nhưng không an toàn khi đặt nguyên văn trong script element. Serializer dành cho script context cần escape dấu `<` thành dạng JSON escape `\u003C`, khiến HTML parser không còn thấy ký tự bắt đầu của thẻ đóng.

### 2.3. HTML entities không phải giải pháp cho script data

Không dùng HTML entity encoder như `&quot;` hoặc `&lt;` để mã hóa JSON nằm trong nội dung `script`. Nội dung script được xử lý theo raw-text/script-data rules; HTML character references không được giải mã như trong một text node thông thường. JSON parser có thể nhận nguyên văn `&quot;` và báo JSON không hợp lệ, hoặc ứng dụng có thể nhận dữ liệu khác với mong đợi.

Cần dùng JSON serializer cộng với quy tắc escape an toàn cho script context, không dùng HTML text encoder để thay thế.

## 3. Cách an toàn nhất: không nhúng dữ liệu vào script

Nếu kiến trúc cho phép, hãy cung cấp dữ liệu qua endpoint JSON riêng:

```http
GET /api/page-bootstrap
Accept: application/json
```

Server trả DTO bằng JSON serializer của framework:

```ts
app.get("/api/page-bootstrap", async (req, res) => {
  const actor = requireAuthenticatedPrincipal(req);
  const dto = await buildPageBootstrapDto(actor);
  res
    .type("application/json")
    .json(dto);
});
```

Client lấy dữ liệu và parse bằng API chuẩn:

```js
const response = await fetch("/api/page-bootstrap", {
  credentials: "same-origin",
  headers: { Accept: "application/json" }
});

if (!response.ok) throw new Error("Không tải được dữ liệu trang");
const pageData = await response.json();
renderPage(pageData);
```

Ở đây JSON được truyền như một response độc lập với `Content-Type: application/json`; trình duyệt không parse response body như HTML. Khi đưa field nhận được vào giao diện, vẫn phải dùng API render an toàn như `textContent`, template auto-escaping hoặc URL API phù hợp.

Endpoint JSON vẫn cần xác thực, authorization, CORS/CSRF phù hợp với cơ chế xác thực, cache policy và DTO allowlist. Không đưa token, secret hoặc trường nội bộ vào response chỉ vì JSON serializer đã xử lý cú pháp.

## 4. Khi phải nhúng JSON trong HTML

Server-rendered page đôi khi cần dữ liệu ban đầu ngay trong HTML để giảm một round trip. Khi đó cần một serializer biết JSON sẽ được đặt trong nội dung script element.

### 4.1. Escape các ký tự nhạy cảm với script element

Một chiến lược phổ biến là serialize bằng JSON serializer chuẩn, sau đó thay các ký tự có thể ảnh hưởng đến việc parse HTML/JavaScript bằng dạng Unicode escape hợp lệ trong JSON. Tối thiểu cần ngăn ký tự `<` xuất hiện nguyên dạng để chuỗi `</script>` không thể hình thành. Có thể escape thêm `>`, `&`, U+2028 và U+2029 để tăng tính tương thích và giảm nhập nhằng.

Ví dụ TypeScript minh họa:

```ts
function serializeJsonForScript(value: unknown): string {
  const json = JSON.stringify(value);
  if (json === undefined) {
    throw new TypeError("Value cannot be serialized as JSON");
  }

  const escapes: Record<string, string> = {
    "<": "\\u003c",
    ">": "\\u003e",
    "&": "\\u0026",
    "\u2028": "\\u2028",
    "\u2029": "\\u2029"
  };

  return json.replace(/[<>&\u2028\u2029]/g, (char) => escapes[char]);
}
```

Trong source code trên, các giá trị như `\u003c` là sáu ký tự JSON escape (dấu gạch chéo ngược, `u`, bốn chữ số hex), không phải ký tự `<` thực tế. Khi `JSON.parse()` đọc JSON, nó khôi phục lại giá trị chuỗi ban đầu.

Trong production, ưu tiên helper được framework hoặc thư viện serialization chuyên dụng cung cấp và được duy trì. Nếu tự triển khai helper, hãy kiểm thử nó bằng byte/string test cho `</script>`, chữ hoa/thường, dấu nháy, dấu gạch chéo, `&`, U+2028 và U+2029; không xem đoạn minh họa là lý do để bỏ qua review.

### 4.2. Nhúng vào application/json data block

Server tạo DTO rõ ràng, serialize bằng helper an toàn cho script element rồi đưa kết quả vào một raw slot được kiểm soát của template:

```ts
const bootstrapDto = {
  displayName: actor.displayName,
  featureFlags: allowedFeatureFlags(actor)
};

const bootstrapJson = serializeJsonForScript(bootstrapDto);
res.render("page", { bootstrapJson });
```

Ví dụ template (cú pháp raw interpolation phụ thuộc template engine):

```html
<script id="page-data" type="application/json">
  {{{ bootstrapJson }}}
</script>
```

Raw interpolation chỉ được dùng cho kết quả do `serializeJsonForScript()` tạo ra sau khi DTO đã được giới hạn. Không đưa trực tiếp chuỗi do người dùng gửi vào raw slot. Nếu template engine không có raw slot được kiểm soát, hãy dùng helper chính thức của engine hoặc chọn endpoint JSON riêng.

Client đọc data block:

```js
const node = document.getElementById("page-data");
if (!node) throw new Error("Thiếu page data");

const pageData = JSON.parse(node.textContent ?? "");
renderPage(pageData);
```

Trong data block, `JSON.parse()` khôi phục các ký tự đã được biểu diễn dưới dạng `\u003c`, `\u0026` và các escape tương tự. Dữ liệu trả về là giá trị gốc; nó vẫn phải được render như dữ liệu, không được đưa thẳng vào `innerHTML` hoặc thực thi.

### 4.3. Nếu đặt JSON trong executable script

Tránh tạo JavaScript source bằng cách nối chuỗi từ input:

```ts
// Không an toàn: dữ liệu được nối trực tiếp vào source code.
const script = `window.pageData = ${JSON.stringify(userData)};`;
```

`JSON.stringify()` ở đây chưa ngăn HTML parser nhận `</script>` khi chuỗi script được nhúng vào HTML. Cũng không nên tạo JavaScript string literal bằng cách tự thay dấu nháy hoặc backslash; JavaScript string escaping và HTML script parsing là hai lớp cú pháp khác nhau.

Nếu một kiến trúc cũ bắt buộc phải nhúng dữ liệu vào executable script, phải dùng serializer được thiết kế rõ cho JavaScript/HTML script context, có kiểm thử chuyên biệt, và chỉ chèn kết quả vào đúng vị trí dữ liệu được dự kiến. Không tái sử dụng HTML text encoder, URL encoder hoặc JSON serializer thông thường như thể chúng tương đương.

Thông thường, JSON data block với safe JSON serialization hoặc endpoint JSON riêng dễ kiểm soát và review hơn việc tạo JavaScript source động.

## 5. JSON serializer không phải input validator

Serializer biến đổi kiểu dữ liệu thành JSON; nó không quyết định dữ liệu đó có được phép gửi cho trình duyệt hay không. Trước khi serialize, hãy tạo DTO allowlist:

```ts
const pageDto = {
  displayName: actor.displayName,
  locale: profile.locale,
  canEdit: policy.canEditProfile(actor, profile)
};

const json = serializeJsonForScript(pageDto);
```

Không serialize trực tiếp toàn bộ ORM entity, session object hoặc request object. Chúng có thể chứa password hash, access token, refresh token, email riêng tư, quyền nội bộ, thông tin thanh toán hoặc trường chỉ dành cho server. Một thay đổi schema cũng có thể vô tình làm lộ thêm thuộc tính.

Kiểm tra từng trường:

- Có cần thiết để render trang không?
- Người dùng hiện tại có được xem trường đó không?
- Giá trị có chứa secret hoặc dữ liệu cá nhân không?
- Kiểu dữ liệu và kích thước đã được giới hạn chưa?
- Có trường nào do client kiểm soát nhưng bị dùng như quyền hoặc danh tính không?

JSON serialization cũng có hành vi kiểu dữ liệu cần biết: `undefined` trong object thường bị bỏ qua; `undefined` trong array được serialize thành `null`; `NaN` và `Infinity` thành `null`; `BigInt` có thể khiến `JSON.stringify()` ném lỗi; `Date` thường được chuyển qua `toJSON()`. Vì vậy hãy định nghĩa DTO có kiểu rõ ràng và xử lý lỗi serialize, không dựa vào coercion để tạo hợp đồng API.

## 6. Không nhầm các lớp encoding

| Kỹ thuật | Mục đích | Dùng ở đâu | Không thay thế cho |
| --- | --- | --- | --- |
| JSON serialization | Tạo JSON text hợp lệ từ dữ liệu có kiểu | API JSON, JSON data block | Script-safe escaping khi nhúng vào HTML. |
| Script-safe JSON serialization | Giữ JSON hợp lệ và tránh ký tự có thể kết thúc script element hoặc gây nhập nhằng trong script context | JSON nằm trong HTML script/data block | Validation, authorization hoặc output encoding cho sink khác. |
| HTML encoding | Bảo vệ HTML text/attribute context | Text node, quoted attribute | JSON serialization hoặc JavaScript string encoding. |
| URL component encoding | Bảo vệ một path/query component theo quy tắc URL | Query parameter, path segment | Kiểm tra scheme/host hoặc script-safe JSON. |
| Sanitization | Chỉ giữ cấu trúc nội dung được cho phép | Rich text HTML theo allowlist | Encoding JSON hoặc script context. |
| Input validation | Kiểm tra kiểu, schema, miền giá trị và quy tắc nghiệp vụ | Ranh giới nhận request | Output encoding hoặc authorization. |

Ví dụ, nếu một URL được đặt trong HTML `href`, URL API xử lý query component; sau đó template engine xử lý HTML attribute. Nếu JSON được đặt trong `script` data block, JSON serializer tạo JSON text và script-safe serializer xử lý ký tự ảnh hưởng đến HTML script parsing. Không dùng một hàm `escape()` cho tất cả các trường hợp.

## 7. Content Security Policy và các lớp phòng vệ bổ sung

Content Security Policy (CSP) có thể hạn chế script nào được phép chạy. Chính sách chặt, nonce được tạo ngẫu nhiên cho từng response hoặc hash script cố định giúp giảm khả năng script lạ thực thi. Tuy nhiên:

- CSP không làm JSON nhúng trong script trở nên đúng cú pháp hoặc an toàn để parse.
- Nonce không ngăn HTML parser kết thúc script element sớm; nó chỉ tham gia quyết định script nào được thực thi theo policy.
- Không dùng CSP như lý do để bỏ qua script-safe serialization hoặc đưa input vào inline script.
- Tránh `unsafe-inline` nếu có thể; dùng nonce/hash theo kiến trúc và kiểm tra policy thực tế ở browser.
- Tạo nonce đủ ngẫu nhiên cho từng response, không tái sử dụng giữa các response và không để input client quyết định nonce.

Ưu tiên loại bỏ inline data/script không cần thiết, dùng endpoint JSON và script tĩnh có CSP phù hợp. Khi vẫn cần bootstrap data trong HTML, giữ đúng serializer và ranh giới template như các phần trên.

## 8. Các lỗi thường gặp

| Lỗi | Vì sao nguy hiểm hoặc sai | Cách khắc phục |
| --- | --- | --- |
| Dùng `JSON.stringify()` rồi chèn nguyên văn vào `script` | JSON string có thể chứa `</script>` khiến HTML parser kết thúc phần tử sớm. | Dùng script-safe JSON serializer hoặc endpoint JSON riêng. |
| Nghĩ `type="application/json"` loại bỏ rủi ro | HTML parser vẫn xử lý phần tử script và nhận diện end tag. | Escape ký tự script-sensitive ngay cả trong JSON data block. |
| HTML-escape toàn bộ JSON | HTML entities không được giải mã như text node trong script raw text; JSON có thể hỏng. | Dùng JSON serializer và script-safe escaping. |
| Chỉ escape dấu nháy/backslash | Không ngăn `</script>` xuất hiện nguyên dạng. | Escape `<` thành JSON Unicode escape; dùng helper chuyên dụng. |
| Tự nối input vào JavaScript source | Input có thể phá cú pháp và tạo code thực thi. | Tách dữ liệu khỏi code; dùng JSON/API hoặc data block an toàn. |
| Dùng `innerHTML` để đọc/hiển thị dữ liệu JSON | Nội dung có thể bị diễn giải thành markup. | Đọc `textContent`, parse JSON và render bằng DOM API an toàn. |
| Serialize nguyên entity/session | Có thể lộ token, quyền nội bộ hoặc dữ liệu cá nhân. | Tạo DTO allowlist tối thiểu. |
| Dựa vào CSP nonce thay cho serialization an toàn | CSP không sửa cách HTML parser đọc `</script>`. | Kết hợp CSP với serialization theo đúng context. |
| Không kiểm tra kiểu dữ liệu trước serialize | `undefined`, `BigInt`, `NaN` hoặc `Date` có thể cho kết quả ngoài mong đợi. | Định nghĩa DTO và xử lý lỗi serialize tường minh. |

## 9. Kiểm thử script-safe JSON

Kiểm thử cần xác minh cả hai giai đoạn: HTML parser có giữ nguyên data block hay không, và JSON parser có khôi phục đúng giá trị hay không.

### 9.1. Bộ dữ liệu kiểm thử

| Giá trị trong DTO | Kỳ vọng trong HTML source sau script-safe serialization | Kết quả sau `JSON.parse()` |
| --- | --- | --- |
| `Mai` | `Mai` | `Mai` |
| `</script>` | Không còn ký tự `<` nguyên dạng; có dạng `\u003c/script>` | `</script>` |
| `</ScRiPt>` | Không còn ký tự `<` nguyên dạng | Khôi phục đúng chuỗi ban đầu. |
| `<img src=x onerror=alert(1)>` | Dấu `<`/`>` được biểu diễn bằng Unicode escape | Khôi phục đúng chuỗi; không tạo element. |
| `A & B` | `&` có thể được biểu diễn bằng `\u0026` theo policy | `A & B` |
| U+2028 và U+2029 | Được biểu diễn bằng `\u2028` và `\u2029` | Khôi phục đúng code point. |
| Dấu nháy, backslash, newline | Được JSON serializer escape đúng | Khôi phục đúng string. |

### 9.2. Kiểm thử round-trip

Unit test cho helper nên kiểm tra round-trip:

```ts
const samples = [
  "</script>",
  "</ScRiPt><img src=x>",
  "A & B",
  'quotes: \\" and slash: /',
  "line 1\nline 2",
  "\u2028separator\u2029"
];

for (const sample of samples) {
  const encoded = serializeJsonForScript({ value: sample });
  if (encoded.includes("<")) throw new Error("Raw < must be escaped");
  const decoded = JSON.parse(encoded);
  if (decoded.value !== sample) throw new Error("Round-trip mismatch");
}
```

Kiểm thử integration cần render HTML thật rồi kiểm tra:

- HTML parser vẫn tạo đúng một phần tử `script` data block.
- Nội dung không kết thúc sớm khi chứa `</script>` với bất kỳ kiểu chữ hoa/thường.
- JSON.parse thành công và khôi phục đúng dữ liệu.
- Dữ liệu không tạo element, event handler hoặc script thực thi ngoài ý muốn.
- Template engine không HTML-escape thêm JSON hoặc raw-render một giá trị chưa qua helper.
- DTO không chứa trường nhạy cảm hoặc thuộc tính ngoài allowlist.

Browser test nên xác nhận `textContent`/DOM API hiển thị dữ liệu như văn bản. Kiểm thử CSP riêng để xác minh policy hoạt động; không gộp kết quả CSP với kiểm thử serialization.

## 10. Checklist review

- [ ] Có thể dùng endpoint JSON riêng thay cho nhúng dữ liệu vào HTML không?
- [ ] Nếu nhúng, JSON được serialize bằng helper dành cho HTML script context, không chỉ `JSON.stringify()`?
- [ ] Serializer ngăn chuỗi `</script>` và xử lý các ký tự script-sensitive theo policy đã chọn?
- [ ] Quy tắc áp dụng cả với `script type="application/json"` data block?
- [ ] Template raw slot chỉ nhận kết quả từ serializer an toàn; không nhận trực tiếp input client?
- [ ] Không HTML-escape JSON data block theo cách làm hỏng JSON raw text?
- [ ] Client đọc `textContent`, gọi `JSON.parse()` và render bằng API an toàn?
- [ ] Không nối input vào JavaScript source, inline event handler hoặc `innerHTML`?
- [ ] DTO chỉ chứa trường cần thiết, đã kiểm tra quyền và không lộ secret?
- [ ] Kiểu dữ liệu đặc biệt và lỗi serialize (`BigInt`, `undefined`, `NaN`, `Date`) có chính sách rõ?
- [ ] CSP được cấu hình như lớp phòng vệ bổ sung, không thay thế serializer?
- [ ] Có unit, integration và browser test cho `</script>`, biến thể chữ hoa/thường, HTML-like input, Unicode separator và round-trip?

## Kết luận

JSON serializer tạo dữ liệu JSON hợp lệ nhưng không tự làm JSON an toàn khi nhúng vào HTML `script` context. HTML parser vẫn nhận diện thẻ đóng `</script>` ngay cả trong JSON string hoặc phần tử `script type="application/json"`. Hãy ưu tiên endpoint JSON riêng; nếu phải nhúng, dùng script-safe JSON serializer để escape ký tự như `<` thành Unicode escape, đặt kết quả vào đúng data slot và đọc bằng `textContent` cùng `JSON.parse()`. Kết hợp DTO allowlist, validation, authorization, DOM API an toàn và CSP giúp dữ liệu khởi tạo trang không trở thành đường dẫn XSS hoặc rò rỉ thông tin.
