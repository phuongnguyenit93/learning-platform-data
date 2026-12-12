# Không dùng regex blocklist để chống mọi XSS

Bài học thuộc phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, trong chương **Allowlist và blocklist**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát đó giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

**Không thể bảo đảm an toàn XSS bằng cách tìm rồi xóa một danh sách chuỗi đáng ngờ bằng regex.** XSS xảy ra khi dữ liệu không tin cậy được trình duyệt diễn giải thành markup, thuộc tính, URL hoặc mã có thể thực thi. Trình duyệt xử lý HTML theo ngữ pháp và quy tắc phục hồi phức tạp; dữ liệu cũng có thể đi qua nhiều bước giải mã, chuẩn hóa và ghép chuỗi trước khi đến trình duyệt. Một regex blocklist thường không biết dữ liệu đang nằm trong ngữ cảnh nào, parser tiếp theo sẽ diễn giải ra sao, hoặc liệu một tầng khác có biến đổi nội dung sau khi bộ lọc chạy hay không.

Blocklist vẫn có thể hữu ích để phát hiện mẫu đáng ngờ, tạo cảnh báo hoặc áp dụng chính sách sản phẩm hẹp. Nó không phải ranh giới bảo mật đủ tin cậy để thay thế output encoding, API DOM an toàn hoặc HTML sanitization dựa trên parser.

## 1. XSS xuất hiện khi dữ liệu trở thành cú pháp

Cross-site scripting (XSS) là nhóm lỗi trong đó nội dung do attacker kiểm soát được trình duyệt xử lý như nội dung chủ động trong origin của ứng dụng. Hậu quả phụ thuộc vào quyền của trang và phiên người dùng; mã chạy trong trang có thể đọc hoặc thao tác dữ liệu mà trang được phép truy cập, thực hiện hành động thay người dùng hoặc hiển thị giao diện giả mạo.

Ba dạng thường được phân biệt theo nơi dữ liệu đi qua:

- **Reflected XSS:** dữ liệu trong request được phản hồi ngay trong trang, chẳng hạn một giá trị tìm kiếm được chèn vào HTML mà không được xử lý đúng ngữ cảnh.
- **Stored XSS:** dữ liệu được lưu lại rồi hiển thị cho người dùng khác, ví dụ nội dung hồ sơ, bình luận hoặc tên tệp được render về sau.
- **DOM-based XSS:** JavaScript phía client lấy dữ liệu từ nguồn như URL fragment, query string, storage hoặc message rồi đưa vào một sink nguy hiểm trong DOM.

Điểm chung là một nguồn dữ liệu không tin cậy đi tới một sink có thể diễn giải dữ liệu thành cấu trúc hoặc mã. Một blocklist chỉ kiểm tra đầu vào tại một endpoint có thể bỏ sót dữ liệu được lưu rồi hiển thị ở một màn hình khác, dữ liệu đến từ API bên thứ ba, hoặc dữ liệu được client xử lý sau khi response đã tải.

## 2. Vì sao regex blocklist không thể bao phủ mọi cách diễn giải

Regex hoạt động trên chuỗi ký tự theo một mẫu được lập trình trước. HTML, URL và JavaScript lại có ngữ pháp, quy tắc escape, cách phân tích và hành vi phục hồi riêng. Khi một ứng dụng dùng regex để loại bỏ các từ khóa như tên phần tử script, thuộc tính sự kiện hoặc scheme URL đáng ngờ, nó đang cố suy luận hành vi của nhiều parser bằng một phép tìm chuỗi.

Các giới hạn chính gồm:

### Không nhận biết ngữ cảnh

Cùng một ký tự có thể là văn bản bình thường ở HTML text node, dấu phân cách cú pháp trong thuộc tính, hoặc một phần của chuỗi JavaScript. Một chuỗi bị cấm trong mọi vị trí có thể là nội dung hợp lệ khi người dùng đang thảo luận về HTML. Ngược lại, một chuỗi không chứa từ khóa bị cấm vẫn có thể nguy hiểm nếu được đặt vào một ngữ cảnh thực thi không phù hợp.

Ví dụ, dữ liệu được đưa vào nội dung văn bản HTML cần HTML text encoding. Dữ liệu được đưa vào URL cần parse và kiểm tra scheme, host theo chính sách. Dữ liệu ghép vào JavaScript cần một cách xử lý hoàn toàn khác. Regex không tự biết ứng dụng sẽ đưa giá trị vào vị trí nào.

### Parser chấp nhận nhiều biểu diễn và cách viết

Trình duyệt có thể nhận diện cú pháp sau khi giải mã entity, xử lý chữ hoa/chữ thường, phân tích thuộc tính, chuẩn hóa URL hoặc phục hồi markup lỗi. Dữ liệu cũng có thể được biểu diễn bằng Unicode hoặc các dạng encoding khác nhau. Một bộ lọc chạy trước bước giải mã có thể nhìn thấy chuỗi khác với parser chạy sau đó.

Thứ tự xử lý cũng quan trọng. Nếu gateway, middleware và ứng dụng giải mã hoặc chuẩn hóa nhiều lần, mỗi tầng có thể nhìn thấy một biểu diễn khác. Một regex đặt trước bước canonicalization có thể kiểm tra giá trị không phải giá trị cuối cùng mà trình duyệt nhận được. Cần xác định rõ tầng parse và decode có thẩm quyền, sau đó áp dụng kiểm tra trên biểu diễn chuẩn hóa.

### HTML có cấu trúc lồng nhau và parser có cơ chế phục hồi

HTML không phải một định dạng có thể kiểm tra đầy đủ bằng cách tìm vài chuỗi. Trình duyệt xây dựng DOM từ token và trạng thái parser, xử lý phần tử lồng nhau, thuộc tính, comment, namespace và markup sai cú pháp. Khi một sanitizer hoặc bộ lọc tự viết phân tích theo cách khác với trình duyệt, kết quả sau cùng có thể không giống cấu trúc mà bộ lọc dự đoán.

Một số lỗi mutation XSS xuất hiện khi HTML đã được làm sạch bị sửa đổi, tái phân tích hoặc được đưa vào một vị trí DOM khác khiến cấu trúc thay đổi. Điều này cho thấy kiểm soát phải dựa trên parser và ngữ cảnh sử dụng, không chỉ trên văn bản trước khi render.

### Dữ liệu có thể đến từ nhiều nguồn và nhiều thời điểm

Blocklist tại form nhập liệu không kiểm soát dữ liệu đã có trong database, dữ liệu import, webhook, API bên thứ ba, tên tệp hoặc dữ liệu được lưu từ phiên bản ứng dụng cũ. Một chuỗi an toàn ở thời điểm lưu có thể trở nên nguy hiểm khi một màn hình mới render nó vào thuộc tính hoặc script. Vì thế, output encoding phải được áp dụng tại điểm xuất dữ liệu, kể cả khi dữ liệu đã được validation lúc nhập.

### Blocklist vừa có false positive vừa có false negative

Nếu danh sách cấm quá rộng, người dùng có thể không nhập được nội dung hợp lệ như ví dụ mã HTML, tên sản phẩm hoặc văn bản kỹ thuật. Nếu danh sách cấm hẹp, nó bỏ sót cách diễn giải khác, parser khác hoặc ngữ cảnh chưa được dự tính. Bổ sung thêm từ khóa chỉ làm danh sách dài hơn; nó không biến regex thành HTML, URL hay JavaScript parser.

### Một ví dụ về thiết kế sai

Đoạn mã sau chỉ minh họa một blocklist đơn giản thường gặp:

```js
function rejectSuspiciousText(value) {
  const blocked = /<script|on\w+\s*=|javascript\s*:/i;
  if (blocked.test(value)) {
    throw new Error("Nội dung không được chấp nhận");
  }
  return value;
}

// Vẫn là thiết kế nguy hiểm nếu giá trị được ghép vào HTML:
resultElement.innerHTML = `<p>${rejectSuspiciousText(userInput)}</p>`;
```

Vấn đề không chỉ nằm ở việc biểu thức trên có thể bỏ sót một cách viết nào đó. Lỗi thiết kế nằm ở chỗ ứng dụng vẫn đưa dữ liệu không tin cậy vào `innerHTML` sau khi chỉ kiểm tra một số chuỗi. Regex không chứng minh rằng chuỗi kết quả là HTML an toàn và không bảo đảm cách parser của trình duyệt sẽ diễn giải nó.

Nếu mục tiêu là hiển thị văn bản, hãy dùng `textContent`. Nếu mục tiêu là hỗ trợ HTML định dạng, hãy dùng sanitizer HTML chuyên dụng với allowlist. Hai lựa chọn đó giải quyết hai nhu cầu khác nhau.

## 3. Chọn kiểm soát đúng: validation, canonicalization, sanitization và encoding

| Kiểm soát | Mục đích | Vai trò trong phòng chống XSS |
|---|---|---|
| Input validation | Kiểm tra kiểu, miền giá trị, độ dài và quy tắc nghiệp vụ | Từ chối dữ liệu không đúng hợp đồng; không chứng minh chuỗi an toàn để render |
| Canonicalization | Đưa dữ liệu về biểu diễn chuẩn trước khi so sánh hoặc kiểm tra | Giảm mơ hồ do encoding và nhiều cách biểu diễn; không tự loại bỏ cú pháp nguy hiểm |
| Sanitization | Parse nội dung có cấu trúc và chỉ giữ phần được chính sách cho phép | Phù hợp khi sản phẩm cần cho phép một tập con HTML |
| Output encoding | Biến ký tự thành dữ liệu theo đúng ngữ cảnh parser đích | Ngăn dữ liệu được hiểu thành cú pháp khi render vào HTML hoặc ngữ cảnh tương ứng |

Các biện pháp này bổ trợ nhau. Validation không thay thế encoding; canonicalization không thay thế sanitization; sanitizer HTML không làm dữ liệu an toàn để đưa vào JavaScript hoặc shell. Cần xác định sink cuối cùng rồi chọn kiểm soát tương ứng.

## 4. Xử lý theo từng ngữ cảnh trình duyệt

### HTML text: dùng textContent hoặc template auto-escape

Nếu chỉ cần hiển thị văn bản do người dùng nhập, hãy để trình duyệt tạo text node thay vì parse chuỗi như markup:

```js
const message = document.querySelector("#message");
message.textContent = userSuppliedMessage;
```

Với template server-side, giữ chế độ auto-escape mặc định và không dùng cú pháp “raw HTML” cho dữ liệu không tin cậy. HTML text encoding phải được thực hiện tại lúc render. Không cần xóa dấu nháy, dấu ngoặc nhọn hoặc ký tự đặc biệt khỏi một văn bản hợp lệ chỉ để nó có thể được hiển thị.

### HTML attribute: dùng thuộc tính cố định và encoding đúng vị trí

Nếu cần đặt dữ liệu vào một thuộc tính HTML, hãy dùng template engine có contextual auto-escaping hoặc API DOM phù hợp. Tên thuộc tính phải do ứng dụng kiểm soát; không tạo tên thuộc tính từ đầu vào. Tránh đưa dữ liệu vào các thuộc tính xử lý sự kiện như `onclick`, `onerror` hoặc các vị trí có khả năng thực thi.

Ví dụ, khi gán nhãn cho một phần tử, hãy dùng thuộc tính DOM cố định:

```js
const item = document.createElement("span");
item.setAttribute("title", userSuppliedTitle);
item.textContent = userSuppliedTitle;
container.append(item);
```

Không nối dữ liệu vào chuỗi markup rồi gán vào `innerHTML`. Khi dùng thuộc tính nhận URL như `href` hoặc `src`, encoding thuộc tính HTML chưa đủ: cần parse URL và kiểm tra scheme/đích theo chính sách trước khi gán.

### URL: parse cấu trúc và allowlist scheme

URL là dữ liệu có cấu trúc gồm scheme, authority, path, query và fragment. Không chỉ tìm một chuỗi như `javascript:` bằng regex rồi coi phần còn lại an toàn. Hãy parse URL bằng API chuẩn, xác định URL tương đối hay tuyệt đối, rồi kiểm tra scheme và origin/host theo yêu cầu của sản phẩm.

```js
function setSafeLink(anchor, candidate) {
  if (typeof candidate !== "string" || candidate.length > 2048) {
    throw new Error("URL không hợp lệ");
  }

  const base = new URL(window.location.origin);
  const target = new URL(candidate, base);
  const allowedProtocols = new Set(["https:", "http:"]);

  if (!allowedProtocols.has(target.protocol)) {
    throw new Error("Scheme URL không được phép");
  }

  // Nếu sản phẩm chỉ cho phép điều hướng nội bộ, cần kiểm tra origin.
  if (target.origin !== base.origin) {
    throw new Error("Chỉ cho phép URL cùng origin");
  }

  anchor.href = target.toString();
}
```

Allowlist scheme trong ví dụ cần được điều chỉnh theo nghiệp vụ; một số tính năng chỉ nên cho phép `https:`. Nếu sản phẩm cho phép liên kết ngoài, vẫn cần kiểm tra scheme, có thể kiểm tra hostname, và áp dụng chính sách điều hướng rõ ràng. Không dùng regex để tự parse URL. Với URL được đưa vào chuỗi HTML, vẫn cần encoding theo ngữ cảnh thuộc tính sau khi kiểm tra chính sách URL.

### JavaScript: tránh ghép dữ liệu vào mã nguồn

Không nối dữ liệu người dùng vào đoạn script, biểu thức, tên biến hoặc thuộc tính sự kiện nội tuyến. Cách đơn giản và an toàn hơn là tải dữ liệu qua API JSON rồi xử lý như giá trị:

```js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Không tải được hồ sơ");
}

const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
```

`JSON.stringify()` tạo JSON hợp lệ, nhưng không phải một giải pháp tổng quát cho việc nhúng dữ liệu vào thẻ `<script>`. HTML parser xử lý nội dung script theo quy tắc riêng; một chuỗi có thể ảnh hưởng đến ranh giới phần tử HTML trước khi JavaScript parser xử lý JSON. Tránh nhúng dữ liệu không tin cậy vào script nội tuyến. Nếu kiến trúc bắt buộc phải nhúng, dùng serializer được thiết kế và kiểm thử cho đúng ngữ cảnh HTML-script.

### CSS và các ngữ cảnh đặc biệt

Không ghép dữ liệu không tin cậy vào CSS, tên thuộc tính CSS, biểu thức hoặc style nội tuyến. Dùng class cố định do ứng dụng định nghĩa và gán giá trị qua API có kiểu phù hợp. Nếu phải nhận giá trị như màu sắc, hãy validation theo allowlist định dạng hoặc tập giá trị được sản phẩm hỗ trợ trước khi dùng.

SVG, MathML, template, script, style và các thuộc tính URL có quy tắc riêng. Không mặc định một chuỗi an toàn trong HTML text cũng an toàn khi đặt vào các ngữ cảnh này. Hãy tránh hỗ trợ các loại markup chủ động nếu tính năng không cần đến chúng.

### JSON: serialize đúng định dạng, rồi xử lý an toàn ở client

API nên dùng serializer JSON của framework và đặt `Content-Type: application/json; charset=utf-8`. Không tự tạo JSON bằng nối chuỗi. JSON serialization giữ cấu trúc dữ liệu, nhưng không làm cho mọi trường chuỗi an toàn trong DOM. Client vẫn cần dùng `textContent`, API DOM hoặc template auto-escape khi hiển thị trường đó.

Không trả toàn bộ bản ghi nội bộ một cách tự động. Tạo response schema/DTO với danh sách trường được phép, kiểm tra quyền xem trường và loại bỏ token, mật khẩu, khóa nội bộ hoặc dữ liệu cá nhân không cần thiết.

## 5. Khi cần rich text: dùng HTML sanitizer dựa trên parser

Một số sản phẩm cần cho phép người dùng định dạng nội dung bằng tiêu đề, đoạn văn, danh sách, liên kết hoặc chữ đậm. Khi đó, hiển thị tất cả nội dung bằng `textContent` có thể không đáp ứng yêu cầu. Cách phù hợp là dùng một thư viện HTML sanitizer được duy trì, phân tích nội dung thành cấu trúc rồi áp dụng allowlist thẻ, thuộc tính và giao thức URL.

Chính sách sanitizer nên quy định:

- Tập thẻ được phép, ví dụ chỉ các thẻ định dạng văn bản cần thiết như `p`, `strong`, `em`, `ul`, `ol` và `li`.
- Tập thuộc tính được phép theo từng thẻ; loại bỏ thuộc tính sự kiện và các thuộc tính không cần thiết.
- Scheme URL được phép trong `href` và `src`; từ chối scheme thực thi hoặc ngoài chính sách.
- Cách xử lý SVG, MathML, style, namespace, nội dung lỗi cú pháp và phần tử lồng nhau.
- Phiên bản thư viện, lịch cập nhật và bộ regression test cho các trường hợp đã phát hiện.

Ví dụ với DOMPurify:

```js
const cleanHtml = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

contentElement.innerHTML = cleanHtml;
```

Đây là ví dụ chính sách tối thiểu cho một nhu cầu rich text cụ thể. Cấu hình thật phải được rà soát theo phiên bản thư viện và yêu cầu sản phẩm; cần bảo đảm chính sách URL được áp dụng cho liên kết. Chỉ sử dụng kết quả trong ngữ cảnh HTML mà sanitizer hỗ trợ.

Không chỉnh sửa hoặc nối chuỗi tùy tiện vào kết quả sau sanitization. Việc thay đổi markup sau khi làm sạch có thể tạo ra cấu trúc mà sanitizer chưa kiểm tra. Nếu phải chuyển đổi nội dung, thực hiện bằng API DOM an toàn hoặc sanitize lại toàn bộ kết quả cuối cùng bằng thư viện phù hợp.

Sanitization không phải output encoding phổ quát. Không dùng chuỗi HTML đã sanitize làm JavaScript, CSS, URL, SQL hoặc lệnh shell. Với nội dung chỉ cần hiển thị, ưu tiên văn bản thuần và `textContent` vì nó có ít bề mặt xử lý hơn.

## 6. Phòng thủ nhiều lớp cho XSS

### Kiểm soát nguồn dữ liệu

Xác định dữ liệu đến từ form, query string, fragment, cookie, storage, webhook, database, API bên thứ ba hay tệp tải lên. Không đánh dấu dữ liệu là tin cậy chỉ vì nó đã được lưu trong database hoặc đã qua frontend. Kiểm tra kiểu, độ dài, miền giá trị và quy tắc nghiệp vụ ở server. Canonicalize theo một quy tắc có thẩm quyền, tránh decode lặp lại.

Validation giúp dữ liệu phù hợp với hợp đồng và giảm bề mặt xử lý. Ví dụ, một trường trạng thái chỉ nhận một giá trị trong allowlist; trường màu sắc chỉ nhận định dạng được sản phẩm hỗ trợ; trường URL được parse và kiểm tra scheme. Tuy nhiên, giá trị hợp lệ về nghiệp vụ vẫn cần output encoding tại sink.

### Kiểm soát sink và luồng DOM

Lập danh sách sink có khả năng diễn giải dữ liệu: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, `setTimeout` với chuỗi, thuộc tính sự kiện nội tuyến và các API tương tự. Rà soát mọi luồng dữ liệu đi vào các sink này. Ưu tiên thay bằng `textContent`, `createElement`, `setAttribute` cho thuộc tính cố định, hoặc API có kiểu phù hợp.

Với framework frontend, giữ cơ chế auto-escaping mặc định. Kiểm tra các API tắt escape hoặc render raw HTML; chỉ cho phép chúng nhận nội dung đã được sanitizer đúng ngữ cảnh và có chính sách rõ ràng.

### Content Security Policy (CSP)

CSP giúp giảm tác động khi một lỗi injection vẫn tồn tại bằng cách giới hạn nguồn và cách tải/thực thi script. Một chính sách hiện đại thường ưu tiên nonce hoặc hash cho script được cho phép, hạn chế `object-src`, kiểm soát `base-uri` và tránh cho phép inline script không cần thiết. CSP là lớp phòng thủ bổ sung; không thay thế encoding, sanitization hoặc sửa sink nguy hiểm.

Ví dụ khung chính sách cần được điều chỉnh và kiểm thử theo ứng dụng:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{per-response-value}'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Nonce phải được tạo ngẫu nhiên cho từng response, gắn đúng vào script hợp lệ và không tái sử dụng như một giá trị tĩnh. Không sao chép nguyên ví dụ này vào production mà chưa rà soát tài nguyên, script, style, frame và yêu cầu tích hợp thực tế.

### Trusted Types

Trên các trình duyệt hỗ trợ, Trusted Types có thể buộc những sink DOM nhạy cảm nhận kiểu dữ liệu được tạo qua policy được kiểm soát, thay vì nhận chuỗi tùy ý. Điều này giúp phát hiện hoặc chặn nhiều luồng gán chuỗi không an toàn vào sink HTML/Script. Policy phải dùng sanitizer đáng tin cậy; không tạo policy chỉ để bọc mọi chuỗi vào kiểu trusted mà không kiểm tra.

### Log, API và tệp tải lên

Không ghi toàn bộ dữ liệu người dùng, token hoặc nội dung nhạy cảm vào log. Dùng log có cấu trúc, giới hạn độ dài và xử lý ký tự điều khiển để tránh log injection. Với API, chỉ trả các trường được phép và serialize bằng JSON serializer. Với tệp tải lên, kiểm tra phần mở rộng theo allowlist, MIME và chữ ký nội dung như tín hiệu bổ trợ; phân tích bằng parser phù hợp, giới hạn tài nguyên, đổi tên lưu trữ phía server và không render trực tiếp HTML/SVG tải lên từ origin ứng dụng như nội dung tin cậy.

## 7. Kiểm thử XSS mà không dựa vào danh sách từ khóa

Kiểm thử nên xác định nguồn, sink và ngữ cảnh đích thay vì chỉ gửi một bộ chuỗi chứa từ khóa bị cấm. Với mỗi luồng, xác nhận dữ liệu được render như văn bản hoặc cấu trúc được phép, và không làm thay đổi DOM theo cách ngoài chính sách.

Các nhóm kiểm thử cần có:

- **HTML text:** nội dung có ký tự đặc biệt được hiển thị nguyên nghĩa; DOM không sinh thêm phần tử ngoài dự kiến.
- **HTML attribute:** dữ liệu không thoát khỏi thuộc tính được quote, không tạo thuộc tính mới và không được gán vào thuộc tính sự kiện.
- **URL:** URL sai định dạng, scheme không được phép, host ngoài allowlist và URL tương đối được xử lý theo chính sách.
- **JavaScript/JSON:** dữ liệu được tải như giá trị JSON; không được ghép vào mã nguồn hoặc làm thay đổi cấu trúc script.
- **Rich text:** chỉ thẻ, thuộc tính và scheme trong allowlist còn tồn tại sau sanitization; kết quả được kiểm tra trong browser thực tế.
- **DOM-based:** theo dõi dữ liệu từ query, fragment, storage và message đến các sink DOM; xác nhận các sink chuỗi nguy hiểm đã được loại bỏ hoặc bảo vệ.
- **Stored/reflected:** kiểm tra cả đường ghi và tất cả màn hình, API hoặc email/template có thể hiển thị lại dữ liệu.
- **Regression:** giữ lại các trường hợp đã gây lỗi, kiểm thử sau khi cập nhật browser, framework, template engine hoặc sanitizer.

Một checklist review hữu ích:

1. Nguồn dữ liệu không tin cậy là gì? Có dữ liệu cũ hoặc dữ liệu từ hệ thống bên thứ ba không?
2. Dữ liệu được parse và canonicalize ở đâu? Có giải mã lặp lại hoặc nhiều parser bất đồng không?
3. Sink cuối cùng là HTML text, thuộc tính, URL, JavaScript, CSS hay JSON?
4. Có thể thay sink bằng `textContent`, API DOM hoặc template auto-escape không?
5. Nếu cần rich HTML, sanitizer có allowlist rõ ràng và được cập nhật không?
6. Có thao tác nào sửa đổi HTML sau sanitization không?
7. URL có được parse và kiểm tra scheme/origin theo chính sách không?
8. CSP và Trusted Types có được dùng như lớp bổ sung phù hợp không?
9. API, log và upload có tránh lộ dữ liệu hoặc tạo thêm sink XSS không?
10. Kiểm thử có chạy trên đường đi tích hợp và browser được hỗ trợ không?

## 8. Lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao không an toàn | Cách xử lý phù hợp |
|---|---|---|
| Chặn từ khóa bằng regex rồi gán `innerHTML` | Regex không mô hình hóa parser HTML hoặc context đích | Dùng `textContent`; rich text thì dùng HTML sanitizer |
| Xóa mọi dấu `<`, `>`, dấu nháy | Làm hỏng dữ liệu hợp lệ và không giải quyết mọi sink | Giữ dữ liệu hợp lệ, encode theo ngữ cảnh khi xuất |
| Chỉ validation ở form nhập | Dữ liệu có thể đến từ API, database, import hoặc client khác | Validation ở server và output encoding tại mọi sink |
| Dùng HTML escape cho URL hoặc JavaScript | Quy tắc escape khác nhau giữa các parser | Parse URL, tránh inline JS, dùng serializer/encoder đúng context |
| Tin `JSON.stringify()` khi nhúng trực tiếp vào script | HTML parser vẫn có quy tắc riêng cho phần tử script | Tải JSON qua API hoặc dùng serializer an toàn cho HTML-script |
| Sanitize rồi nối thêm HTML | Thay đổi sau sanitize có thể tạo lại cấu trúc nguy hiểm | Không sửa chuỗi đã sanitize; dùng DOM API hoặc sanitize kết quả cuối |
| Cho phép mọi URL trong `href` | URL có thể dùng scheme hoặc đích ngoài chính sách | Parse URL và allowlist scheme/origin/host |
| Coi CSP là biện pháp sửa XSS | CSP có thể giảm tác động nhưng không sửa luồng dữ liệu nguy hiểm | Sửa source-to-sink, encoding và sanitization trước; CSP bổ sung |

## Kết luận

Regex blocklist không thể thay thế hiểu biết về parser và ngữ cảnh mà dữ liệu sẽ đi qua. Nó không chứng minh một chuỗi là HTML an toàn, không bảo vệ mọi đường đi dữ liệu và có thể vừa chặn nội dung hợp lệ vừa bỏ sót cách diễn giải nguy hiểm. Hãy validation theo hợp đồng, canonicalize nhất quán, dùng `textContent` hoặc template auto-escape cho văn bản, parse và kiểm tra URL theo allowlist, tránh ghép dữ liệu vào JavaScript, và dùng HTML sanitizer dựa trên parser khi thật sự cần rich text. CSP và Trusted Types bổ sung thêm lớp bảo vệ; kiểm thử phải theo dõi toàn bộ luồng từ nguồn đến sink. Mục tiêu là để dữ liệu luôn được xử lý như dữ liệu trong đúng ngữ cảnh, thay vì trông chờ một danh sách chuỗi cấm có thể dự đoán mọi cách trình duyệt diễn giải đầu vào.
