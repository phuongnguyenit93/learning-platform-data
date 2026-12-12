# Safe helper cho URL, attribute và JSON

Template engine thường cung cấp auto-escaping để dữ liệu được hiển thị như văn bản thay vì bị diễn giải thành cú pháp HTML. Tuy nhiên, một ứng dụng không chỉ render HTML text. Dữ liệu còn được đưa vào thuộc tính HTML, URL, JavaScript, JSON, CSS và các thành phần khác. Mỗi ngữ cảnh có quy tắc cú pháp riêng, vì vậy một hàm escape tổng quát không thể bảo vệ mọi nơi.

Safe helper là hàm có hợp đồng rõ ràng, thực hiện đúng một nhiệm vụ tại một ranh giới cụ thể: kiểm tra URL có được phép sử dụng không, tạo query string đúng cách, serialize JSON hoặc chuẩn bị một giá trị cho thuộc tính đã biết. Helper tốt giữ dữ liệu ở dạng dữ liệu và để template engine thực hiện output encoding tại sink. Helper không nên đánh dấu chuỗi tùy ý là HTML an toàn hoặc ghép nguyên markup từ input.

Bài học này thuộc phạm vi bảo vệ dữ liệu không tin cậy trong template engine. Trọng tâm là thiết kế và sử dụng helper cho URL, HTML attribute và JSON sao cho đúng ngữ cảnh, dễ review và không tạo ra điểm bypass auto-escaping.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Phân biệt URL validation, URL construction, HTML attribute encoding và JSON serialization.
- Thiết kế helper có tên, kiểu dữ liệu và hợp đồng rõ ràng theo từng ngữ cảnh.
- Kiểm tra scheme, hostname, port và đường dẫn trước khi đưa URL vào href hoặc src.
- Dùng binding thuộc tính cố định để framework tự encode HTML attribute.
- Serialize JSON bằng thư viện chuẩn và tránh nối chuỗi dữ liệu vào script.
- Nhận diện rủi ro khi dùng helper trả về HTML thô, safe string hoặc giá trị đã escape sai ngữ cảnh.
- Tổ chức helper để không double-encode, không bỏ qua validation và không biến dữ liệu thành markup.
- Kiểm thử helper ở template, browser DOM và API response.

## 1. Vì sao cần safe helper theo ngữ cảnh

Một dữ liệu có thể đi qua nhiều bước trước khi xuất hiện trên trang:

1. Người dùng nhập URL hoặc tên hiển thị.
2. API nhận dữ liệu và kiểm tra schema.
3. Service lưu dữ liệu vào database.
4. Template lấy dữ liệu để render một thuộc tính hoặc một khối JSON.
5. Browser parse HTML, URL hoặc JSON theo ngữ cảnh cuối cùng.

Việc dữ liệu đã được validate ở API không có nghĩa nó an toàn ở mọi sink. Một URL có thể hợp lệ về định dạng nhưng dùng scheme không được phép. Một chuỗi đã được HTML-escape vẫn không phải JSON hợp lệ. Một object JSON được serialize chuẩn vẫn có thể gây vấn đề nếu nhúng vào script theo cách làm HTML parser kết thúc thẻ script sớm.

Safe helper tạo ra một ranh giới có thể kiểm tra và tái sử dụng. Nhưng helper chỉ an toàn khi hợp đồng của nó hẹp, người gọi dùng đúng context và không có thao tác tiếp theo biến kết quả thành cú pháp ở nơi khác.

### 1.1 Ba việc khác nhau thường bị gộp nhầm

| Việc cần làm | Câu hỏi | Cơ chế phù hợp |
|---|---|---|
| URL validation | Đích đến có được phép không? | URL parser, allowlist scheme/host/port/path |
| HTML attribute encoding | Giá trị được biểu diễn an toàn trong thuộc tính HTML thế nào? | Auto-escaping hoặc attribute binding của framework |
| JSON serialization | Giá trị được biểu diễn thành JSON hợp lệ thế nào? | JSON serializer chuẩn |
| URL construction | Path và query được tạo đúng cấu trúc thế nào? | URL API, URLSearchParams hoặc router helper |
| HTML sanitization | Nội dung HTML nào được phép giữ lại? | HTML sanitizer dùng allowlist, chỉ khi cần rich text |

Không thay thế các bước này bằng một helper tên chung như escape(), safe() hoặc sanitize() mà không nêu rõ context.

## 2. Thiết kế helper với hợp đồng hẹp

Một helper tốt nên trả lời được bốn câu hỏi:

- Nó nhận loại dữ liệu nào?
- Nó xác thực hoặc chuyển đổi điều gì?
- Kết quả được phép dùng ở sink nào?
- Nó không bảo đảm điều gì?

Ví dụ về tên helper có ý nghĩa:

| Helper | Hợp đồng phù hợp | Không được hiểu là |
|---|---|---|
| parseAllowedImageUrl | Parse và xác nhận URL ảnh theo allowlist | Chuỗi an toàn cho mọi HTML/CSS/JavaScript |
| buildInternalPath | Tạo đường dẫn nội bộ từ route và tham số đã biết | URL ngoài được phép |
| buildQueryString | Encode query parameters theo URL rules | Encode toàn bộ URL hoặc HTML |
| jsonSerialize | Tạo JSON hợp lệ từ dữ liệu | HTML-safe script content trong mọi cách nhúng |
| renderAttributeBinding | Gán giá trị cho thuộc tính đã biết qua framework | Cho phép tên attribute hoặc event handler động |
| sanitizeRichText | Giữ một tập HTML được phép theo policy | Escape URL, SQL hoặc JavaScript |

Tránh helper có tên mơ hồ như makeSafe, cleanInput hoặc universalEscape. Tên chung khuyến khích người gọi tái sử dụng kết quả ở context không phù hợp.

### 2.1 Helper không nên tự tạo HTML nếu không cần

Với URL, helper nên trả về một URL đã được kiểm tra, không trả về chuỗi HTML như thẻ a chứa href. Với attribute, component/template nên dùng binding thuộc tính có tên cố định. Với JSON, helper nên trả JSON serialization hoặc một kiểu dữ liệu mà response layer serialize.

Càng ít helper trả raw markup, càng dễ nhìn thấy nơi auto-escaping được áp dụng.

## 3. Safe helper cho URL

URL cần hai nhóm kiểm soát độc lập:

1. **Kiểm tra đích:** scheme, host, port, credentials và path có nằm trong chính sách không?
2. **Tạo cấu trúc:** path segment và query parameter có được encode đúng cách không?

URL parser giúp tách thành phần. Nó không tự quyết định URL có đáng tin cậy hay không.

### 3.1 Chỉ cho phép scheme cần thiết

Đối với link ngoài, ứng dụng thường chỉ cần https. Với URL nội bộ, có thể chỉ chấp nhận path tương đối thuộc router của ứng dụng.

Không cho phép scheme tùy ý chỉ vì parser chấp nhận nó. Từ chối các scheme không cần thiết như javascript:, data:, file: hoặc custom scheme nếu sản phẩm không có use case được kiểm soát.

Không dùng kiểm tra tiền tố chuỗi như startsWith("https://") làm validation hoàn chỉnh. Hãy parse URL rồi kiểm tra protocol, hostname, port, username và password.

### 3.2 Ví dụ helper kiểm tra URL ngoài

~~~ts
const allowedImageHosts = new Set([
  "images.example.test",
  "cdn.example.test"
]);

function parseApprovedImageUrl(raw: unknown): URL {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("Invalid image URL");
  }

  const url = new URL(raw);

  if (
    url.protocol !== "https:" ||
    !allowedImageHosts.has(url.hostname) ||
    url.port !== "" ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new Error("Image URL is not allowed");
  }

  if (!url.pathname.startsWith("/public/")) {
    throw new Error("Image path is not allowed");
  }

  return url;
}
~~~

Đây là ví dụ allowlist theo hostname và path prefix. Trong production, cần xác định rõ port, query, fragment, redirect, IDN và cách CDN xử lý path. Nếu server tải URL thay người dùng, cần thêm SSRF protection, kiểm tra DNS và từng redirect. Một URL được phép trong browser không mặc nhiên an toàn cho server fetcher.

### 3.3 URL nội bộ và đường dẫn tương đối

Với liên kết nội bộ, tốt nhất dùng router helper hoặc route name thay vì nhận một URL tùy ý. Nếu cần nhận path, hãy giới hạn vào đường dẫn tương đối và xác nhận sau khi resolve vẫn cùng origin.

Ví dụ:

~~~ts
function parseInternalPath(raw: unknown, base: URL): URL {
  if (
    typeof raw !== "string" ||
    raw.length > 1024 ||
    raw.startsWith("//")
  ) {
    throw new Error("Invalid internal path");
  }

  const url = new URL(raw, base);

  if (url.origin !== base.origin) {
    throw new Error("External destination is not allowed");
  }

  if (url.username !== "" || url.password !== "") {
    throw new Error("Credentials are not allowed");
  }

  return url;
}
~~~

Hợp đồng này phù hợp cho ứng dụng chỉ cho phép điều hướng cùng origin. Cần cân nhắc fragment, query và các route nhạy cảm. Không cho phép path tùy ý truy cập các endpoint thực hiện side effect chỉ vì URL cùng origin.

### 3.4 Xây query string bằng API

Không nối query string thủ công:

~~~ts
// Không nên: phải tự xử lý &, =, dấu cách và Unicode.
const url = "/search?q=" + query + "&page=" + page;
~~~

Dùng URLSearchParams:

~~~ts
function buildSearchUrl(query: string, page: number): string {
  if (!Number.isSafeInteger(page) || page < 1 || page > 100) {
    throw new Error("Invalid page");
  }

  const params = new URLSearchParams({
    q: query,
    page: String(page)
  });

  return "/search?" + params.toString();
}
~~~

URLSearchParams encode từng query parameter theo quy tắc URL. Nó không kiểm tra scheme hoặc host của một URL hoàn chỉnh. Nếu query value chứa dữ liệu nhạy cảm, cân nhắc không đặt dữ liệu đó trong URL vì URL có thể xuất hiện trong browser history, referrer, analytics và access log.

### 3.5 Không dùng encodeURIComponent cho toàn bộ URL

encodeURIComponent phù hợp cho một component như path segment hoặc query value. Nếu áp dụng cho toàn bộ URL, các dấu phân cách như colon, slash, question mark và ampersand cũng bị encode, làm thay đổi cấu trúc.

Tương tự, không tự percent-decode nhiều lần. Kiểm tra và sử dụng cùng một biểu diễn URL đã parse/canonicalize để tránh validator và browser hiểu khác nhau.

## 4. Safe helper cho HTML attribute

HTML attribute là một context riêng. Template engine thường auto-escape giá trị khi render vào attribute, nhưng điều đó chỉ bảo vệ cú pháp HTML. Nó không xác minh ý nghĩa của attribute.

### 4.1 Dùng tên attribute cố định và binding của framework

Ví dụ an toàn trong JSX:

~~~tsx
function ProfileLink({ href, label }: {
  href: string;
  label: string;
}) {
  return <a href={href}>{label}</a>;
}
~~~

Framework xử lý encoding cho text và attribute theo cơ chế của nó. Tuy nhiên, href vẫn cần URL validation trước khi truyền vào component. Encoding attribute không ngăn một scheme không được phép.

Tương tự, trong template engine server-side, dùng cú pháp binding thông thường và giữ tên attribute tĩnh. Không tạo một chuỗi HTML hoàn chỉnh bằng cách nối tên thuộc tính và giá trị.

### 4.2 Không cho dữ liệu điều khiển tên attribute

Mẫu nguy hiểm là lấy tên attribute từ request rồi đưa vào template hoặc DOM:

~~~ts
element.setAttribute(userProvidedName, userProvidedValue);
~~~

Nếu tên thuộc tính trở thành onclick hoặc một event handler khác, giá trị có thể bị diễn giải như mã. Các thuộc tính động cũng có thể thay đổi hành vi tải tài nguyên, điều hướng hoặc quyền truy cập.

Hãy dùng allowlist tên thuộc tính theo component. Ví dụ, component avatar chỉ nhận src, alt, width và height theo schema riêng. Không cung cấp API tổng quát cho client truyền mọi attribute.

### 4.3 Attribute encoding không thay thế validation

Một số ví dụ:

- href cần URL validation.
- src cần kiểm tra nguồn tài nguyên và loại nội dung.
- target có thể chỉ cho phép một số giá trị cố định.
- rel nên được thiết lập bởi ứng dụng, đặc biệt khi mở liên kết ở tab mới.
- class nên được tạo từ token hoặc allowlist.
- style cần kiểm tra từng property/value, không nhận CSS tùy ý.
- event handler không được lấy từ dữ liệu.

Với liên kết mở tab mới, cân nhắc rel="noopener noreferrer" theo chính sách sản phẩm để giảm rủi ro tabnabbing và giới hạn referrer.

### 4.4 Không tự escape rồi đánh dấu safe

Nếu framework đã auto-escape attribute, không gọi HTML escape trước rồi lại render qua template. Điều đó có thể gây double-encoding.

Ngược lại, không đánh dấu chuỗi là safe chỉ để tránh double-encoding. SafeString, raw, mark_safe hoặc API tương đương thường bỏ qua cơ chế escape mặc định. Chỉ dùng cho markup do ứng dụng tạo hoặc kết quả sanitizer đã được kiểm soát, không dùng cho URL hoặc attribute value tùy ý.

## 5. Safe helper cho JSON

JSON có cú pháp riêng. Dùng JSON serializer chuẩn để tạo response hoặc dữ liệu truyền giữa client và server.

Không tạo JSON bằng cách nối chuỗi:

~~~ts
// Không an toàn: quote, backslash và ký tự điều khiển có thể phá cấu trúc.
const body = '{"displayName":"' + displayName + '"}';
~~~

Dùng JSON.stringify hoặc serializer của framework:

~~~ts
const body = JSON.stringify({
  displayName,
  locale
});
~~~

JSON serialization xử lý escaping cần thiết cho cú pháp JSON. Nhưng JSON hợp lệ không tự trở thành HTML-safe hoặc JavaScript-safe.

### 5.1 JSON response qua HTTP

Với API response:

- Dùng JSON serializer chuẩn.
- Trả Content-Type: application/json.
- Không nối dữ liệu thô vào response.
- Kiểm tra quyền và lọc field trước khi serialize.
- Không trả secret, stack trace hoặc dữ liệu nội bộ.
- Dùng cache policy phù hợp với dữ liệu cá nhân hoặc theo người dùng.

Client cần parse JSON bằng JSON.parse hoặc API response.json(), sau đó render dữ liệu bằng text binding. Không đưa string từ JSON thẳng vào innerHTML.

### 5.2 Nhúng JSON vào HTML script block

Một tình huống đặc biệt là serialize state vào trang HTML để client đọc khi khởi tạo. Chỉ gọi JSON.stringify rồi chèn kết quả thô vào script block có thể chưa đủ an toàn, vì HTML parser nhận diện thẻ đóng script ngay cả khi chuỗi đó nằm bên trong nội dung JSON.

Ví dụ dữ liệu có thể chứa chuỗi giống thẻ đóng script. Khi nhúng JSON vào HTML, dùng helper/framework được thiết kế cho script-safe JSON embedding. Cơ chế thường cần escape ký tự nhỏ hơn để chuỗi không thể tạo thành thẻ đóng script, và xử lý các ký tự có ý nghĩa đặc biệt theo serializer/framework.

Một mẫu minh họa:

~~~ts
function serializeForHtmlDataBlock(value: unknown): string {
  const json = JSON.stringify(value);

  return json
    .replace(/</g, "\\u003C")
    .replace(/>/g, "\\u003E")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

Ví dụ này minh họa nguyên tắc script-safe serialization; trong production, ưu tiên helper chính thức của framework và kiểm thử với browser mục tiêu. Không coi hàm tự viết là serializer dùng cho mọi context.

Nếu dùng data block:

~~~html
<script id="page-data" type="application/json">
  ...script-safe JSON...
</script>
~~~

Client đọc textContent rồi parse JSON:

~~~ts
const node = document.getElementById("page-data");
if (!node) throw new Error("Missing page data");

const pageData: unknown = JSON.parse(node.textContent ?? "");
~~~

Không dùng innerHTML để lấy dữ liệu. Không đưa chuỗi JSON này vào executable JavaScript bằng phép nối.

### 5.3 JSON không phải JavaScript object literal

JSON chỉ hỗ trợ một tập cú pháp dữ liệu. Không dùng eval để parse JSON hoặc cấu hình. JSON.parse từ chối nhiều cú pháp JavaScript như function, comment và biểu thức. Sau parse vẫn cần runtime schema validation vì JSON có thể chứa kiểu hoặc field ngoài hợp đồng.

## 6. Helper composition: thứ tự xử lý quan trọng

Một luồng an toàn thường là:

1. Parse dữ liệu theo định dạng đầu vào.
2. Validate schema và quy tắc nghiệp vụ.
3. Canonicalize URL hoặc identifier nếu chính sách yêu cầu.
4. Kiểm tra quyền và allowlist đích đến.
5. Tạo URL hoặc JSON bằng API chuyên dụng.
6. Truyền giá trị vào template qua binding có auto-escaping.
7. Để framework encode tại sink cuối cùng.

Không nên:

- HTML-escape trước khi validate URL.
- Percent-encode toàn bộ URL rồi mới kiểm tra scheme.
- Serialize JSON bằng tay rồi đánh dấu safe.
- Sanitize HTML rồi tái sử dụng kết quả như URL hoặc JavaScript.
- Escape một giá trị cho attribute rồi đưa vào script.
- Validate một chuỗi rồi dùng một chuỗi đã decode hoặc biến đổi theo cách khác.

Giá trị được kiểm tra phải là giá trị được dùng. Nếu URL bị thay đổi sau validation, cần parse và validate lại trước khi sử dụng.

## 7. Một thiết kế helper có kiểu dữ liệu rõ

TypeScript có thể dùng branded type để phân biệt URL đã được kiểm tra với chuỗi thường. Branded type giúp code review và ngăn truyền nhầm ở compile time, nhưng không tự validate dữ liệu runtime.

~~~ts
type ApprovedImageUrl = string & {
  readonly __brand: "ApprovedImageUrl";
};

function toApprovedImageUrl(raw: unknown): ApprovedImageUrl {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("Invalid image URL");
  }

  const url = new URL(raw);

  if (
    url.protocol !== "https:" ||
    url.hostname !== "images.example.test" ||
    url.username !== "" ||
    url.password !== "" ||
    url.port !== ""
  ) {
    throw new Error("Image URL is not allowed");
  }

  if (!url.pathname.startsWith("/public/")) {
    throw new Error("Image path is not allowed");
  }

  return url.toString() as ApprovedImageUrl;
}

function renderAvatar(url: ApprovedImageUrl, alt: string) {
  // Template/framework sẽ encode giá trị trong HTML attribute.
  return <img src={url} alt={alt} />;
}
~~~

Thiết kế này tách hai nhiệm vụ:

- toApprovedImageUrl xác minh URL theo policy và trả về một loại dữ liệu đã được kiểm tra.
- Component renderAvatar dùng binding thuộc tính thông thường để framework encode HTML.

Không tạo hàm htmlSafeUrl trả về raw HTML. URL đã được kiểm tra vẫn cần được đặt vào đúng context bằng framework.

## 8. Ví dụ helper theo template engine

Cú pháp và mặc định khác nhau theo engine và cấu hình. Hãy kiểm tra tài liệu phiên bản đang dùng; các ví dụ sau minh họa nguyên tắc.

### 8.1 Jinja và Django

Trong template HTML, interpolation thông thường nên được auto-escape theo cấu hình phù hợp. Với URL, ứng dụng cần validate trước khi truyền vào href hoặc src. Với JSON nhúng vào HTML, dùng helper chuyên dụng của framework thay vì filter safe chung.

Không dùng filter safe hoặc mark_safe cho URL, attribute value hay JSON tùy ý. Các cơ chế này có thể tắt escaping của template.

### 8.2 Twig

Twig cung cấp escaping theo context và các filter riêng. Chọn context HTML attribute, JavaScript hoặc URL đúng với vị trí sử dụng; không giả định một filter escape tổng quát dùng được ở mọi nơi.

Một giá trị href vẫn cần URL validation trước khi render. Escape filter chỉ xử lý cách biểu diễn trong template context, không quyết định scheme/host được phép.

### 8.3 Razor

Razor encode biểu thức thông thường khi render HTML. Html.Raw bỏ qua cơ chế đó và cần được xem là điểm bypass. Không dùng Html.Raw cho URL, attribute hoặc JSON chỉ vì dữ liệu đã được validate ở một bước trước.

### 8.4 Framework client-side

Trong React, JSX binding thông thường xử lý text và attribute; dangerouslySetInnerHTML là raw HTML sink. Trong Vue, interpolation thông thường khác v-html. Trong Angular, binding theo context khác với các API bypass trust.

Với mọi framework, hãy dùng binding mặc định cho text và attribute có tên cố định, kiểm tra URL riêng, và chỉ dùng raw HTML sau sanitizer có allowlist.

## 9. Không có helper nào thay thế quyền truy cập

URL helper có thể xác nhận URL thuộc CDN cho phép, nhưng không xác nhận người dùng có quyền xem tài nguyên cụ thể. Attribute helper có thể encode một giá trị, nhưng không xác nhận dữ liệu có được phép hiển thị cho người dùng hiện tại hay không. JSON serializer có thể tạo JSON hợp lệ, nhưng không lọc field nhạy cảm.

Trước khi render hoặc serialize:

- Kiểm tra quyền đọc tài nguyên theo user và tenant.
- Chọn field response theo DTO allowlist.
- Không đưa token, session secret hoặc dữ liệu nội bộ vào JSON state.
- Không dùng URL do client gửi để vượt qua kiểm soát truy cập.
- Không coi ID hợp lệ hoặc URL cùng origin là bằng chứng quyền.

Output encoding bảo vệ cú pháp ở sink. Authorization quyết định ai được phép xem hoặc thực hiện hành động. Cả hai đều cần thiết.

## 10. Lỗi thường gặp khi viết safe helper

- **Một hàm escape dùng cho mọi context:** HTML, URL, attribute và JSON có quy tắc khác nhau.
- **Helper trả SafeString cho mọi đầu vào:** bỏ qua auto-escaping và tạo XSS.
- **Chỉ encode URL mà không kiểm tra scheme:** URL vẫn có thể trỏ tới đích không được phép.
- **HTML-escape trước khi tạo URL:** trộn hai context và có thể làm URL sai.
- **Tự nối query string:** xử lý sai dấu phân cách, Unicode và ký tự đặc biệt.
- **Dùng JSON.stringify rồi chèn thẳng vào script:** HTML parser có thể kết thúc script block sớm.
- **Dùng JSON serializer làm HTML encoder:** JSON hợp lệ không đồng nghĩa HTML-safe.
- **Dùng tên attribute động:** có thể tạo event handler hoặc thay đổi hành vi DOM.
- **Đánh dấu safe để sửa double-encoding:** che giấu việc encode sai tầng.
- **Sanitize HTML rồi dùng lại làm URL:** kết quả chỉ có ý nghĩa ở sink sanitizer được thiết kế.
- **Validate một chuỗi rồi dùng chuỗi khác:** decode, redirect hoặc biến đổi sau kiểm tra có thể thay đổi đích.
- **Tin rằng helper đã kiểm tra URL là đủ:** vẫn cần kiểm tra quyền và CSP theo use case.

## 11. Kiểm thử safe helper

Helper bảo mật cần test cả đầu vào hợp lệ, đầu vào bị từ chối và cách framework render kết quả.

### 11.1 URL helper

Kiểm thử:

- HTTPS host nằm trong allowlist.
- HTTPS host ngoài allowlist.
- javascript:, data:, file:, blob: và scheme lạ.
- URL có username/password, port lạ hoặc hostname giả mạo.
- URL tương đối, scheme-relative URL và path traversal.
- IDN, percent-encoding, dấu chấm cuối hostname và ký tự điều khiển.
- Redirect sang host ngoài nếu server có fetch.
- Query parameter chứa Unicode, dấu nháy, ampersand và dấu bằng.

Xác nhận URL helper từ chối đúng trường hợp, không thay đổi giá trị sau validation và không phát sinh request ngoài dự kiến.

### 11.2 HTML attribute

Kiểm thử:

- Dấu nháy đơn, dấu nháy kép, ampersand và dấu nhỏ hơn.
- Giá trị chứa chuỗi giống event handler.
- Tên attribute động và tên bắt đầu bằng on.
- URL nguy hiểm trong href/src.
- Giá trị class/style không nằm trong allowlist.
- Double-encoding do escape hai lần.

Kiểm tra DOM cuối cùng trong browser: dữ liệu phải nằm trong đúng attribute, không tạo event handler hoặc node ngoài dự kiến.

### 11.3 JSON

Kiểm thử:

- Dấu nháy, backslash, newline và control character.
- Chuỗi chứa dấu nhỏ hơn, dấu gạch chéo và tên thẻ script kết thúc.
- U+2028 và U+2029 khi dùng script embedding.
- Object có nested field, null, array và số lớn.
- Unknown field và field nhạy cảm.
- JSON parse round-trip.
- Content-Type và cache policy của API response.

Xác nhận JSON hợp lệ, script block không bị kết thúc ngoài ý muốn, dữ liệu không bị đưa vào innerHTML và field nhạy cảm không xuất hiện.

### 11.4 Kiểm thử tích hợp template

Render template bằng các payload thử nghiệm rồi kiểm tra HTML/DOM sau parse. Không chỉ so sánh chuỗi HTML vì browser parser có thể chuẩn hóa hoặc sửa markup.

Rà soát các điểm bypass như raw, safe, mark_safe, Html.Raw, dangerouslySetInnerHTML, v-html và các API trust. Mọi ngoại lệ cần có lý do, sanitizer/policy cụ thể và test.

## 12. Checklist trước khi phát hành

- [ ] Helper có tên và hợp đồng theo từng context, không có universal escape.
- [ ] URL được parse và kiểm tra scheme, host, port, credentials và path.
- [ ] URL nội bộ được giới hạn cùng origin hoặc qua router helper.
- [ ] Query string được tạo bằng URLSearchParams hoặc API tương đương.
- [ ] Path segment và query value được encode riêng; không encode toàn bộ URL.
- [ ] URL helper trả URL đã kiểm tra, không tạo raw HTML.
- [ ] HTML attribute dùng tên cố định và framework binding/auto-escaping.
- [ ] Không cho dữ liệu điều khiển tên attribute hoặc event handler.
- [ ] href/src được URL validation riêng; attribute encoding không thay thế validation.
- [ ] JSON dùng serializer chuẩn và Content-Type phù hợp.
- [ ] JSON nhúng trong script dùng helper script-safe chính thức hoặc cơ chế tương đương đã kiểm thử.
- [ ] Không nối JSON vào executable JavaScript hoặc dùng eval để parse.
- [ ] Không dùng raw/safe/mark_safe/Html.Raw cho dữ liệu tùy ý.
- [ ] Không double-encode hoặc đánh dấu trusted để né encoding.
- [ ] Authorization và DTO allowlist được áp dụng trước khi render/serialize.
- [ ] Có test URL scheme, attribute breakout, script termination và DOM cuối cùng.
- [ ] Helper được review cùng template engine, phiên bản và cấu hình thực tế.

## Kết luận

Safe helper chỉ hữu ích khi hợp đồng của nó giới hạn rõ ngữ cảnh. URL helper phải parse và kiểm tra đích đến; HTML attribute nên dùng binding có tên cố định để framework tự encode; JSON phải được serialize bằng thư viện chuẩn và xử lý riêng khi nhúng vào HTML script block. Không dùng một hàm escape chung, không đánh dấu dữ liệu tùy ý là safe và không nối chuỗi để tạo markup hoặc JSON. Kết hợp validation, serialization, auto-escaping và authorization tại đúng ranh giới giúp dữ liệu giữ nguyên vai trò dữ liệu trong toàn bộ quá trình render.
