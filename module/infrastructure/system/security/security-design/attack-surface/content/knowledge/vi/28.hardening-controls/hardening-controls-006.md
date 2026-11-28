# Output encoding: mã hóa đầu ra theo ngữ cảnh

> Chương: Hardening controls  
> Đề bài: Output encoding

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao dữ liệu không đáng tin cậy khi được đưa vào HTML, thuộc tính, JavaScript, CSS, URL, JSON, XML và các định dạng đầu ra khác có thể làm thay đổi cách trình duyệt hoặc hệ thống đích diễn giải nội dung.
- Phân biệt xác thực đầu vào, chuẩn hóa dữ liệu, mã hóa đầu ra và làm sạch HTML.
- Chọn đúng cơ chế mã hóa theo ngữ cảnh tại vị trí dữ liệu được xuất ra.
- Sử dụng cơ chế auto-escaping của framework, API DOM an toàn và serializer chuẩn.
- Kiểm thử các đường xuất dữ liệu để phát hiện XSS, lỗi chèn nội dung và sai lệch khi trình duyệt phân tích cú pháp.
- Đưa output encoding vào quy trình hardening, code review và kiểm thử bảo mật.

## 1. Output encoding là gì?

Output encoding là quá trình chuyển dữ liệu thành biểu diễn phù hợp với một ngữ cảnh đầu ra cụ thể, để dữ liệu được hiểu là nội dung thay vì trở thành cú pháp hoặc lệnh ngoài ý muốn.

Một chuỗi như:

`<img src=x onerror=alert(1)>`

có thể chỉ là văn bản người dùng nhập. Nếu ứng dụng nối trực tiếp chuỗi đó vào HTML, trình duyệt có thể phân tích nó thành một phần tử HTML và xử lý thuộc tính sự kiện. Khi ứng dụng mã hóa đúng cho ngữ cảnh HTML, các ký tự đặc biệt được biểu diễn thành entity và trình duyệt hiển thị chúng như văn bản.

Mục tiêu của output encoding là bảo toàn ý nghĩa dữ liệu trong ngữ cảnh mà ứng dụng định xuất. Cùng một chuỗi có thể cần cách xử lý khác nhau khi đặt trong nội dung HTML, thuộc tính HTML, chuỗi JavaScript, thành phần URL hoặc tài liệu XML.

Output encoding là một hardening control ở điểm xuất dữ liệu. Nó làm giảm khả năng dữ liệu không đáng tin cậy thay đổi cấu trúc hoặc hành vi của nội dung đầu ra. Trong ứng dụng web, kiểm soát này đặc biệt quan trọng để ngăn cross-site scripting (XSS).

### Ví dụ về ranh giới dữ liệu và cú pháp

Giả sử ứng dụng hiển thị tên hồ sơ:

```text
Giá trị dữ liệu:  Lan <script>alert(1)</script>
```

Nếu ghép trực tiếp vào HTML:

```html
<div>Lan <script>alert(1)</script></div>
```

thì trình duyệt diễn giải thẻ script. Khi xuất dưới dạng văn bản đã mã hóa:

```html
<div>Lan &lt;script&gt;alert(1)&lt;/script&gt;</div>
```

trình duyệt hiển thị chuỗi ký tự thay vì tạo phần tử script.

Mã hóa phải được thực hiện ở đúng vị trí xuất. Nếu dữ liệu được lưu trong cơ sở dữ liệu, cache, message queue hoặc log rồi được hiển thị ở một giao diện khác, giao diện đó vẫn phải áp dụng kiểm soát theo ngữ cảnh của chính nó.

## 2. Phân biệt các biện pháp xử lý dữ liệu

Các biện pháp sau giải quyết những vấn đề khác nhau và không thể thay thế lẫn nhau.

| Biện pháp | Mục đích | Thời điểm sử dụng |
|---|---|---|
| Xác thực đầu vào | Kiểm tra dữ liệu có đáp ứng quy tắc nghiệp vụ và định dạng được phép không | Khi tiếp nhận dữ liệu |
| Chuẩn hóa (canonicalization) | Chuyển biểu diễn tương đương về dạng chuẩn để kiểm tra nhất quán | Trước hoặc trong quá trình xác thực theo thiết kế |
| Output encoding | Giữ dữ liệu ở vai trò dữ liệu trong ngữ cảnh đầu ra | Ngay trước khi xuất |
| HTML sanitization | Loại bỏ hoặc giới hạn cấu trúc HTML khi nghiệp vụ cần cho phép nội dung HTML | Trước khi lưu hoặc hiển thị nội dung rich text theo chính sách |
| Parameterized query | Tách dữ liệu khỏi cú pháp câu lệnh SQL | Khi truy vấn cơ sở dữ liệu |
| Escaping cho shell hoặc API đặc thù | Ngăn dữ liệu bị diễn giải thành cú pháp của hệ thống đích | Khi gọi hệ thống đó, theo API an toàn tương ứng |

Ví dụ, xác thực tên hiển thị có thể giới hạn độ dài và từ chối ký tự điều khiển theo yêu cầu nghiệp vụ. Tuy nhiên, tên hợp lệ vẫn phải được mã hóa khi hiển thị trong HTML. Ngược lại, HTML encoding không làm cho tên đó trở thành một giá trị hợp lệ về nghiệp vụ.

Không dùng HTML encoding để xử lý SQL injection. Câu truy vấn SQL phải dùng parameterized query hoặc prepared statement. Không dùng URL encoding để xử lý lệnh shell. Với tiến trình hệ điều hành, ưu tiên API truyền danh sách đối số và tránh shell interpolation.

## 3. Quy tắc cốt lõi: mã hóa theo ngữ cảnh

Trước khi xuất dữ liệu, xác định chính xác vị trí của dữ liệu trong cấu trúc đầu ra:

- Văn bản bên trong phần tử HTML.
- Giá trị của thuộc tính HTML.
- Nội dung JavaScript hoặc dữ liệu được truyền cho JavaScript.
- Giá trị CSS hoặc tên selector.
- Thành phần path hoặc query của URL.
- Nội dung JSON, XML hoặc định dạng có cấu trúc khác.
- Nội dung tải xuống như CSV hoặc tên file trong HTTP header.

Không có một hàm escape duy nhất an toàn cho mọi ngữ cảnh. Một chuỗi đã HTML-encoded không tự động an toàn khi được đặt trong JavaScript, URL hoặc CSS.

Quy trình nên là:

1. Xác định dữ liệu có nguồn gốc không đáng tin cậy và các phép biến đổi đã áp dụng.
2. Xác định ngữ cảnh đích chính xác tại sink.
3. Dùng serializer, template engine hoặc encoder dành cho ngữ cảnh đó.
4. Giữ dữ liệu tách biệt khỏi cú pháp; tránh nối chuỗi để tạo mã hoặc cấu trúc.
5. Kiểm thử cả dữ liệu bình thường, ký tự đặc biệt và payload thử nghiệm vô hại.
6. Xác minh đầu ra sau khi trình duyệt hoặc hệ thống đích phân tích.

**Mã hóa đúng một lần tại ranh giới xuất.** Mã hóa lặp có thể làm người dùng nhìn thấy chuỗi như `&amp;lt;` thay vì ký tự mong muốn. Mã hóa quá sớm cũng khiến dữ liệu được lưu ở dạng phụ thuộc vào một ngữ cảnh cụ thể, khó tái sử dụng và dễ phát sinh lỗi double-encoding hoặc thiếu encoding ở một đường xuất khác.

## 4. Mã hóa văn bản HTML

Trong HTML text context, các ký tự có ý nghĩa cú pháp cần được biểu diễn an toàn. Những ký tự thường cần xử lý gồm:

- `&` thành `&amp;`
- `<` thành `&lt;`
- `>` thành `&gt;`
- Dấu nháy kép và dấu nháy đơn được mã hóa phù hợp với encoder được dùng, đặc biệt khi dữ liệu có thể chuyển sang thuộc tính.

Ví dụ:

```python
from html import escape

display_name = '<b>Admin</b> & "guest"'
safe_text = escape(display_name, quote=True)

html = f"<p>{safe_text}</p>"
```

Khi dùng template engine có auto-escaping, truyền dữ liệu dưới dạng giá trị thông thường để template engine tự mã hóa. Tránh đánh dấu dữ liệu người dùng là HTML an toàn hoặc dùng các API như `safe`, `raw`, `Markup` khi chưa có kiểm soát sanitization đáng tin cậy.

Ví dụ template:

```html
<p>{{ profile.display_name }}</p>
```

Trong framework có auto-escaping, biểu thức trên được xử lý như văn bản. Cú pháp và hành vi cụ thể phụ thuộc framework, cấu hình template và loại template. Cần xác minh auto-escaping đang bật ở đúng template và đúng context.

Không tự viết hàm thay thế ký tự nếu thư viện chuẩn hoặc template engine đã cung cấp encoder được duy trì. Hàm tự viết có thể bỏ sót ký tự, xử lý sai Unicode hoặc chỉ an toàn trong một trường hợp hẹp.

## 5. Mã hóa thuộc tính HTML

Thuộc tính HTML có quy tắc phân tích khác với nội dung văn bản. Khi dữ liệu được đặt vào thuộc tính, cần:

- Dùng dấu nháy để bao quanh toàn bộ giá trị thuộc tính.
- Dùng encoder hỗ trợ mã hóa thuộc tính HTML.
- Không cho phép dữ liệu quyết định tên thuộc tính.
- Không đưa dữ liệu không tin cậy vào thuộc tính sự kiện như `onclick`, `onerror` hoặc các thuộc tính nhận mã thực thi.
- Kiểm tra riêng những thuộc tính có ngữ nghĩa đặc biệt như `href`, `src`, `style`, `srcdoc` và `formaction`.

Ví dụ template an toàn khi framework hỗ trợ auto-escaping:

```html
<input type="text" name="displayName" value="{{ profile.display_name }}">
```

Dấu nháy kép bao quanh giá trị và template engine mã hóa ký tự phù hợp. Không tạo thuộc tính bằng cách nối một chuỗi không tin cậy vào tên hoặc cấu trúc thuộc tính.

Mã hóa thuộc tính không xác nhận URL là an toàn. Ví dụ, giá trị `javascript:...` có thể vẫn nguy hiểm nếu được đặt vào `href` dù các ký tự đã được mã hóa theo quy tắc thuộc tính. Với URL, cần thêm kiểm tra scheme và chính sách đích như phần tiếp theo.

## 6. Xử lý URL trong HTML

URL là cấu trúc gồm scheme, authority, path, query và fragment. Mỗi thành phần có quy tắc riêng. Không mã hóa toàn bộ URL như một chuỗi duy nhất nếu mục đích là giữ URL hoạt động.

Khi tạo URL:

1. Xây dựng URL từ các thành phần đã biết.
2. Encode từng giá trị path segment hoặc query parameter bằng API tương ứng.
3. Chỉ cho phép scheme cần thiết, thường là `https` và trong một số trường hợp là `http`.
4. Xác minh host hoặc đích theo allow-list khi URL trỏ đến nơi mà ứng dụng kiểm soát.
5. Sau đó mã hóa URL hoàn chỉnh theo ngữ cảnh thuộc tính HTML khi đặt vào `href` hoặc `src`.

Ví dụ JavaScript:

```javascript
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userQuery);

link.href = url.href;
link.textContent = "Xem kết quả";
```

Ở đây `URL` và `searchParams` xử lý cấu trúc URL và query parameter. Gán thuộc tính qua DOM API giúp tránh ghép chuỗi HTML. Nếu host hoặc scheme đến từ dữ liệu không tin cậy, vẫn phải xác minh chúng theo allow-list trước khi gán.

Ví dụ kiểm tra scheme cho liên kết ngoài:

```javascript
function approvedExternalUrl(value) {
  const parsed = new URL(value);
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("URL scheme is not allowed");
  }
  return parsed.href;
}
```

Trong ứng dụng thực tế, cần xác minh thêm hostname nếu chỉ cho phép một tập đích cụ thể. Việc chỉ giới hạn scheme không ngăn người dùng tạo liên kết lừa đảo hoặc redirect tới host không mong muốn. Kiểm soát URL phía trình duyệt cũng không thay thế biện pháp chống SSRF ở server khi server chủ động tải URL.

Không dùng `encodeURIComponent` cho toàn bộ URL. Hàm này phù hợp với một thành phần dữ liệu, chẳng hạn query value, còn cấu trúc URL cần được xây dựng bằng API URL hoặc thư viện tương ứng.

## 7. Đưa dữ liệu vào JavaScript

Đưa dữ liệu không tin cậy trực tiếp vào mã JavaScript là một ranh giới rủi ro cao. Các dấu nháy, dấu gạch chéo, dấu ngoặc và chuỗi kết thúc thẻ script có thể làm thay đổi cấu trúc mã nếu ứng dụng nối chuỗi không đúng.

Ưu tiên các cách sau:

- Tách JavaScript khỏi HTML inline.
- Lấy dữ liệu qua API trả JSON và dùng JSON parser chuẩn.
- Gán nội dung hiển thị bằng `textContent`.
- Dùng serializer JSON đáng tin cậy khi cần truyền dữ liệu có cấu trúc.
- Không tạo mã JavaScript bằng nối chuỗi có chứa dữ liệu người dùng.
- Tránh `eval`, `Function`, `setTimeout(string)` và các API tương tự nhận mã dạng chuỗi.

Ví dụ tải dữ liệu JSON:

```javascript
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Could not load profile");
}

const profile = await response.json();
document.querySelector("#profile-name").textContent =
  profile.displayName;
```

JSON parser xử lý cấu trúc JSON; `textContent` đưa tên hiển thị vào text node. Nếu dùng `innerHTML` thay cho `textContent`, dữ liệu lại được diễn giải như HTML và có thể tạo XSS.

Nếu ứng dụng phải nhúng JSON trong tài liệu HTML, dùng serializer có chế độ an toàn cho HTML embedding. Một số bộ serializer cấu hình để escape ký tự `<`, `>`, `&` và các ký tự có thể tạo chuỗi kết thúc thẻ script thành dạng Unicode escape. Không tự ghép JSON bằng cách nối chuỗi. Phần tử `script` có `type="application/json"` vẫn chịu quy tắc phân tích HTML của phần tử script; cần serializer xử lý an toàn cho cách nhúng này hoặc dùng endpoint JSON riêng.

Không coi việc đặt dữ liệu trong dấu nháy đơn hoặc dấu nháy kép là đủ. Quy tắc escape chuỗi JavaScript khác với HTML và phải xử lý cả ranh giới giữa HTML parser và JavaScript parser.

## 8. CSS và dữ liệu động

CSS có thể chứa giá trị, selector, URL và các cấu trúc có cú pháp riêng. Không nội suy dữ liệu không tin cậy vào chuỗi CSS hoặc thuộc tính `style` bằng nối chuỗi.

Ưu tiên:

- Dùng class CSS cố định và chọn class từ allow-list.
- Gán các thuộc tính style qua API DOM với giá trị đã xác thực theo kiểu và miền cho phép.
- Không cho dữ liệu người dùng quyết định tên thuộc tính CSS hoặc tạo rule CSS tùy ý.
- Nếu phải tạo selector từ một định danh, dùng API escape dành riêng cho selector như `CSS.escape()`; API này không phải encoder cho mọi giá trị CSS.
- Không dùng CSS escaping để xử lý URL, HTML hoặc JavaScript.

Ví dụ:

```javascript
const allowedColors = new Set(["blue", "green", "gray"]);
const requestedColor = userPreference;

const color = allowedColors.has(requestedColor)
  ? requestedColor
  : "gray";

element.classList.add(`theme-${color}`);
```

Trong ví dụ này, giá trị được chọn từ allow-list và chỉ quyết định một class đã thiết kế trước. Nếu cần kích thước hoặc tọa độ động, chuyển đổi sang kiểu số, giới hạn min/max và gán bằng API phù hợp thay vì đưa một đoạn CSS tự do vào trang.

## 9. JSON, XML và dữ liệu có cấu trúc

### JSON

Khi tạo JSON, dùng serializer của ngôn ngữ thay vì tự ghép dấu ngoặc và dấu nháy.

```python
import json

payload = {
    "displayName": user_display_name,
    "message": user_message
}

response_body = json.dumps(payload, ensure_ascii=False)
```

Khi trả JSON qua HTTP, đặt content type phù hợp, ví dụ `application/json; charset=utf-8`. Client nên dùng JSON parser chuẩn. Không nối một giá trị không tin cậy vào một chuỗi JSON tự tạo.

JSON serialization bảo vệ cấu trúc JSON. Nó không tự động làm dữ liệu an toàn khi sau đó được đưa vào HTML bằng `innerHTML` hoặc chèn vào một đoạn JavaScript. Mỗi lần chuyển sang ngữ cảnh mới cần áp dụng kiểm soát phù hợp.

### XML

Khi tạo XML, dùng XML serializer hoặc DOM API. Không nối chuỗi người dùng trực tiếp vào text node, attribute hoặc cấu trúc XML.

```python
from xml.etree.ElementTree import Element, SubElement, tostring

root = Element("profile")
name = SubElement(root, "displayName")
name.text = user_display_name

xml_bytes = tostring(root, encoding="utf-8", xml_declaration=True)
```

Serializer chịu trách nhiệm escape ký tự XML trong text và attribute. Khi phân tích XML đến từ nguồn không tin cậy, cần cấu hình parser để vô hiệu hóa external entity và các tính năng không cần thiết nhằm giảm rủi ro XXE. Đây là kiểm soát phía parser, khác với output encoding khi tạo XML.

## 10. Rich text: khi nghiệp vụ cần cho phép HTML

Một số sản phẩm cần cho phép người dùng định dạng nội dung bằng HTML, chẳng hạn trình soạn thảo bài viết hoặc bình luận có định dạng. Trong trường hợp này, mã hóa toàn bộ HTML sẽ làm mất định dạng. Cần một HTML sanitizer đáng tin cậy với allow-list rõ ràng.

Chính sách sanitizer nên xác định:

- Phần tử nào được phép, ví dụ một tập nhỏ gồm đoạn văn, danh sách và nhấn mạnh.
- Thuộc tính nào được phép trên từng phần tử.
- Scheme nào được phép trong `href` và `src`.
- Có cho phép ảnh, nhúng nội dung, style hoặc liên kết ngoài không.
- Cách xử lý thuộc tính sự kiện, namespace, SVG, MathML và nội dung lồng nhau.
- Cách cập nhật thư viện sanitizer và kiểm thử khi có phiên bản mới.

Loại bỏ mọi thuộc tính sự kiện như `onclick`, `onerror`, mọi phần tử nguy hiểm và mọi URL có scheme không được phép. Không dùng regex đơn giản để làm sạch HTML; HTML là một ngôn ngữ có cấu trúc và cần parser/sanitizer được thiết kế cho mục đích đó.

Sanitization không đồng nghĩa với output encoding. Sau khi sanitization, nếu nội dung được đưa vào một ngữ cảnh khác, vẫn phải đánh giá lại. Không nối nội dung đã được đánh dấu safe vào thuộc tính, JavaScript hoặc CSS.

## 11. DOM API an toàn và các sink cần rà soát

Trong trình duyệt, một số API xử lý dữ liệu như văn bản; một số API phân tích dữ liệu thành HTML hoặc mã. Khi review frontend, nhận diện các sink quan trọng:

| API hoặc vị trí | Cách xử lý | Hướng sử dụng |
|---|---|---|
| `textContent` | Tạo/cập nhật văn bản | Ưu tiên cho nội dung văn bản |
| `innerText` | Đặt văn bản có xét hiển thị | Có thể dùng cho nội dung văn bản |
| `createTextNode()` | Tạo text node | Phù hợp để thêm văn bản |
| `setAttribute()` | Đặt thuộc tính | Chỉ dùng với tên thuộc tính cố định và kiểm tra giá trị theo ngữ nghĩa thuộc tính |
| `innerHTML` | Phân tích chuỗi thành HTML | Tránh với dữ liệu không tin cậy; chỉ dùng nội dung đã sanitize theo chính sách |
| `outerHTML` | Thay thế phần tử bằng HTML được phân tích | Tránh với dữ liệu không tin cậy |
| `insertAdjacentHTML()` | Phân tích chuỗi thành HTML | Tránh với dữ liệu không tin cậy |
| `document.write()` | Ghi nội dung vào parser | Tránh trong ứng dụng hiện đại |
| `eval()` / `Function()` | Diễn giải chuỗi thành mã | Không đưa dữ liệu không tin cậy vào |

Ngay cả các API gán thuộc tính cũng cần xét ngữ nghĩa. Gán `href` bằng `setAttribute` tránh tạo cú pháp HTML qua nối chuỗi nhưng không ngăn URL nguy hiểm. Gán `style` bằng chuỗi cũng không tự bảo đảm giá trị CSS đúng chính sách.

Ví dụ tạo nội dung an toàn:

```javascript
const item = document.createElement("li");
item.textContent = commentFromApi;
document.querySelector("#comments").append(item);
```

Cách này giữ comment ở vai trò văn bản. Nếu yêu cầu hiển thị rich text, gọi sanitizer đã được phê duyệt và áp dụng đúng cách tích hợp mà thư viện hướng dẫn.

## 12. Các định dạng đầu ra khác

### CSV và bảng tính

CSV không có cùng mô hình với HTML. Một giá trị bắt đầu bằng các ký tự như `=`, `+`, `-` hoặc `@` có thể bị một số ứng dụng bảng tính diễn giải như công thức khi người dùng mở file. Đây là rủi ro CSV/formula injection.

Khi xuất CSV cho người dùng mở bằng bảng tính:

- Xác định ứng dụng đích và chính sách xuất file.
- Xử lý ô có khả năng bị diễn giải thành công thức theo hướng dẫn bảo mật của nền tảng.
- Đảm bảo dấu phân cách, dấu nháy và xuống dòng được serialize đúng theo CSV.
- Không cho rằng việc đặt mọi giá trị trong dấu nháy kép sẽ vô hiệu hóa công thức trong mọi ứng dụng.
- Kiểm thử bằng các ứng dụng bảng tính mà người dùng thực sự sử dụng.

CSV quoting bảo vệ cấu trúc trường CSV; nó không nhất thiết ngăn công thức được bảng tính thực thi. Cần kiểm soát riêng cho spreadsheet formula injection.

### HTTP header và tên file

Không đưa trực tiếp dữ liệu người dùng vào HTTP header. Ký tự xuống dòng có thể gây lỗi phân tách header nếu thư viện hoặc framework không chặn. Dùng API response/header của framework, kiểm tra giá trị và loại bỏ CR/LF theo yêu cầu giao thức. Với tên file tải xuống, dùng cơ chế Content-Disposition của framework hoặc thư viện hiểu chuẩn để mã hóa filename và filename*; không tự nối chuỗi header.

### Markdown và nội dung rich text

Markdown renderer có thể tạo HTML từ văn bản. Nếu nội dung Markdown đến từ người dùng, cần xem xét cả parser, extension, link scheme và HTML thô được phép nhúng. Sau khi render, nếu đầu ra là HTML, áp dụng sanitizer hoặc chính sách renderer phù hợp. Không coi Markdown là văn bản thuần nếu ứng dụng chuyển nó thành HTML.

## 13. Charset, Unicode và thứ tự xử lý

Mã hóa đầu ra phải nhất quán với charset mà server khai báo và client sử dụng. Với ứng dụng web hiện đại, UTF-8 thường là lựa chọn phù hợp. Khai báo rõ charset cho response và tài liệu HTML để giảm khác biệt trong cách diễn giải byte.

Một số nguyên tắc:

- Dùng UTF-8 xuyên suốt ở ứng dụng, database, API và template khi kiến trúc cho phép.
- Đặt `Content-Type` chính xác, ví dụ `text/html; charset=utf-8`.
- Khai báo charset trong tài liệu HTML khi cần.
- Không tự cắt hoặc thay đổi byte UTF-8 theo vị trí byte; xử lý theo ký tự hoặc code point phù hợp.
- Kiểm tra Unicode normalization khi so sánh định danh hoặc áp dụng allow-list; không giả định các chuỗi có biểu diễn byte khác nhau luôn là nội dung khác nhau.
- Không dùng normalization như một biện pháp thay thế output encoding.

Thứ tự xử lý phụ thuộc loại dữ liệu. Thông thường, xác thực dựa trên biểu diễn chuẩn theo yêu cầu nghiệp vụ; lưu dữ liệu ở dạng chuẩn của ứng dụng; mã hóa đúng context tại sink. Không HTML-encode dữ liệu trước khi lưu chỉ để hy vọng mọi nơi sử dụng đều an toàn.

## 14. Content-Type và trình duyệt

Trình duyệt dùng MIME type và các quy tắc phân tích để quyết định cách xử lý response. Trả đúng Content-Type giúp trình duyệt không diễn giải nội dung theo kiểu không mong muốn.

Ví dụ:

- Trang HTML: `text/html; charset=utf-8`.
- JSON API: `application/json; charset=utf-8`.
- Văn bản thuần: `text/plain; charset=utf-8`.
- File tải xuống: dùng MIME type chính xác và Content-Disposition phù hợp.

Với nội dung tải xuống do người dùng cung cấp hoặc nội dung không cần hiển thị inline, cân nhắc dùng `Content-Disposition: attachment`, tên file an toàn và `X-Content-Type-Options: nosniff` khi phù hợp. Cấu hình header cần nhất quán với cách phục vụ nội dung và yêu cầu tương thích.

Không trả nội dung do người dùng kiểm soát dưới MIME type HTML nếu mục đích chỉ là tải xuống văn bản. Cũng không dùng `text/plain` như lý do để bỏ qua kiểm soát khi nội dung sau đó được client đưa vào HTML.

## 15. Defense in depth: CSP và các kiểm soát bổ sung

Output encoding là biện pháp chính để giữ dữ liệu ở đúng vai trò trong context. Content Security Policy (CSP) là lớp phòng vệ bổ sung giúp giới hạn nguồn và cách trình duyệt thực thi script. CSP không thay thế encoding, sanitizer hoặc DOM API an toàn.

Một CSP phù hợp có thể:

- Hạn chế nguồn script bằng nonce hoặc hash.
- Tránh `unsafe-inline` và `unsafe-eval` khi ứng dụng có thể vận hành mà không cần chúng.
- Giới hạn `object-src`, `base-uri`, `frame-ancestors` và các directive khác theo kiến trúc.
- Dùng chế độ report-only để quan sát vi phạm trước khi áp dụng chính sách thực thi, sau đó xử lý báo cáo và triển khai.

Các lớp bổ sung khác gồm:

- Framework và thư viện được cập nhật.
- Cookie session có `HttpOnly`, `Secure` và `SameSite` phù hợp.
- Kiểm soát quyền truy cập, giảm dữ liệu nhạy cảm được render.
- Kiểm thử bảo mật tự động và review các sink nguy hiểm.
- Phân tách origin cho nội dung người dùng tải lên nếu cần phục vụ nội dung đó.

CSP có thể giảm tác động của một số lỗi XSS, nhưng không đảm bảo rằng dữ liệu đầu ra đã được xử lý đúng. Không dùng CSP như lý do để chấp nhận nối chuỗi HTML hoặc JavaScript không an toàn.

## 16. Những lỗi triển khai thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Dùng một hàm escape cho mọi context | Mỗi parser có quy tắc khác nhau | Chọn encoder theo HTML, attribute, URL, JS, CSS hoặc serializer |
| Tắt auto-escaping | Dữ liệu template có thể trở thành HTML thực thi | Giữ auto-escaping; chỉ dùng safe markup sau sanitization có kiểm soát |
| Dùng `innerHTML` với dữ liệu API | Trình duyệt phân tích dữ liệu thành HTML | Dùng `textContent` hoặc sanitizer phù hợp |
| Mã hóa khi lưu thay vì tại sink | Dữ liệu phụ thuộc context đầu tiên và dễ lỗi ở context khác | Lưu dữ liệu chuẩn; mã hóa tại điểm xuất |
| Double-encoding | Nội dung hiển thị sai hoặc phát sinh biến đổi không mong muốn | Xác định một ranh giới encoding rõ ràng |
| URL encoding toàn bộ URL | Phá cấu trúc URL và không xác minh scheme/host | Dùng URL API, encode từng component và kiểm tra allow-list |
| Nối dữ liệu vào JavaScript | Có thể phá chuỗi hoặc cấu trúc script | Tách script, dùng JSON parser/serializer và DOM API |
| Dùng regex để sanitize HTML | Không xử lý đầy đủ ngữ pháp HTML | Dùng sanitizer dựa trên parser, có allow-list |
| Cho phép thuộc tính sự kiện | Có thể tạo điểm thực thi script | Loại bỏ event handler và dùng listener trong code tin cậy |
| Cho rằng JSON serialization đủ cho HTML | JSON có thể được đưa sang HTML/JS context khác | Áp dụng kiểm soát tại từng lần chuyển context |
| Bỏ qua CSV formula injection | Bảng tính có thể diễn giải nội dung thành công thức | Áp dụng chính sách an toàn cho ô và kiểm thử ứng dụng đích |
| Dựa hoàn toàn vào CSP | Lỗi encoding vẫn tồn tại và có thể bị khai thác theo đường khác | Giữ encoding là kiểm soát chính, CSP là lớp bổ sung |

## 17. Quy trình hardening cho output encoding

### Bước 1: Lập inventory các điểm xuất

Tìm những nơi dữ liệu đi từ nguồn không tin cậy tới response hoặc giao diện:

- Template render dữ liệu hồ sơ, bình luận, thông báo và kết quả tìm kiếm.
- API trả dữ liệu JSON hoặc XML.
- Frontend cập nhật DOM từ dữ liệu API, WebSocket hoặc local storage.
- Liên kết, ảnh, iframe và thuộc tính HTML có dữ liệu động.
- File CSV, PDF, báo cáo và file tải xuống.
- Email, log hoặc thông điệp được chuyển tới hệ thống có parser riêng.

Ghi nhận nguồn, biến dữ liệu, sink, context, framework, encoder và owner. Đánh dấu sink có khả năng phân tích HTML hoặc mã.

### Bước 2: Phân loại context và mức độ rủi ro

Ưu tiên các điểm xuất dữ liệu do người dùng hoặc bên thứ ba kiểm soát, đặc biệt ở trang có quyền cao, trang quản trị, nội dung đa người dùng và chức năng chia sẻ. Xem xét cả dữ liệu được lưu trữ lâu dài và dữ liệu phản chiếu ngay trong response.

### Bước 3: Chọn cơ chế chuẩn

Ưu tiên auto-escaping mặc định của framework, serializer JSON/XML, API URL và DOM API. Ghi lại những trường hợp cần HTML sanitizer hoặc xử lý CSV riêng. Không tạo encoder tùy biến nếu thư viện chuẩn đáp ứng yêu cầu.

### Bước 4: Sửa đường xuất

Thay nối chuỗi bằng template có auto-escaping, API DOM hoặc serializer. Loại bỏ đường đi qua `innerHTML`, `eval` hoặc raw template nếu không có lý do được phê duyệt. Xác minh các thuộc tính URL và style có kiểm tra ngữ nghĩa riêng.

### Bước 5: Kiểm thử

Dùng bộ dữ liệu kiểm thử gồm:

- Ký tự HTML đặc biệt như `<`, `>`, `&`, dấu nháy đơn và kép.
- Chuỗi có dấu tiếng Việt, emoji và ký tự Unicode kết hợp.
- Chuỗi giống markup hoặc script nhưng phải hiển thị như văn bản.
- URL có scheme không được phép và host ngoài allow-list.
- Giá trị có dấu phân cách, dấu nháy, xuống dòng trong CSV.
- Dữ liệu rỗng, rất dài, sai định dạng và biên độ dài cho phép.

Dùng payload thử nghiệm vô hại trong môi trường được phép. Mục tiêu là xác minh dữ liệu không làm thay đổi DOM hoặc cấu trúc thực thi. Không chạy payload phá hoại trên hệ thống production.

### Bước 6: Theo dõi và duy trì

Theo dõi lỗi render, CSP report, phản hồi từ kiểm thử bảo mật, thay đổi framework và các sink mới được thêm vào. Khi cập nhật template engine, sanitizer hoặc thư viện frontend, chạy lại bộ kiểm thử context tương ứng.

## 18. Ví dụ đánh giá một luồng dữ liệu

Một ứng dụng hỗ trợ người dùng gửi bình luận. Bình luận được lưu trong database, hiển thị trên trang chi tiết và xuất trong báo cáo CSV.

**Luồng dữ liệu**

```mermaid
flowchart TD
    A["Người dùng nhập bình luận"] --> B["Xác thực độ dài và quy tắc nghiệp vụ"]
    B --> C["Lưu văn bản chuẩn vào database"]
    C --> D["Trang HTML render bình luận"]
    C --> E["API JSON trả bình luận"]
    C --> F["Tạo file CSV"]
    D --> G["HTML text encoding tại template"]
    E --> H["JSON serializer và Content-Type"]
    F --> I["CSV serializer và kiểm soát formula injection"]
    G --> J["Trình duyệt hiển thị văn bản"]
    H --> K["Client parse JSON, gán textContent"]
    I --> L["Người dùng mở file bằng bảng tính"]
```

**Kiểm soát theo từng đường xuất**

| Đường xuất | Kiểm soát | Bằng chứng cần có |
|---|---|---|
| HTML page | Template auto-escaping trong text context | Bình luận hiển thị dạng văn bản; không tạo phần tử mới |
| JSON API | JSON serializer và Content-Type chính xác | JSON parse thành công; client không dùng innerHTML |
| CSV | CSV quoting và kiểm soát formula injection | Trường CSV đúng cấu trúc; ô nguy hiểm không bị diễn giải như công thức theo chính sách |
| Trang quản trị | Cùng kiểm soát output encoding, kiểm thử với quyền cao | Dữ liệu không thể thực thi script trong origin quản trị |

Dữ liệu được lưu một lần nhưng có nhiều sink. Mỗi sink áp dụng kiểm soát theo định dạng đích. Đây là lý do không nên lưu dữ liệu đã HTML-encoded trong database rồi tái sử dụng ở JSON hoặc CSV.

## 19. Kiểm thử và tiêu chí chấp nhận

Một hạng mục output encoding chỉ nên được đánh dấu hoàn tất khi có thể chứng minh cả cơ chế và hành vi.

| Kiểm tra | Cách thực hiện | Tiêu chí đạt |
|---|---|---|
| Template auto-escaping | Render giá trị có ký tự đặc biệt | Ký tự hiển thị đúng, không tạo markup ngoài dự kiến |
| Attribute context | Đưa dấu nháy và ký tự phân cách vào dữ liệu | Giá trị không thoát khỏi thuộc tính |
| URL | Thử scheme và host ngoài chính sách | URL không hợp lệ bị từ chối hoặc xử lý theo allow-list |
| DOM sink | Kiểm tra mọi đường dữ liệu tới innerHTML/outerHTML | Không đưa dữ liệu không tin cậy trực tiếp vào sink HTML |
| JavaScript | Kiểm tra cách truyền dữ liệu vào client | Không nối dữ liệu vào mã; dùng JSON parser hoặc DOM API |
| Rich text | Kiểm thử sanitizer với tập HTML được phép và không được phép | Chỉ cấu trúc và thuộc tính trong allow-list còn lại |
| JSON/XML | Parse lại response được tạo | Cấu trúc hợp lệ, dữ liệu không làm hỏng cú pháp |
| CSV | Mở file bằng ứng dụng bảng tính đích | Trường giữ đúng dữ liệu và công thức ngoài ý muốn bị ngăn theo chính sách |
| Unicode | Kiểm thử tiếng Việt, emoji và ký tự kết hợp | Không lỗi mã hóa hoặc biến đổi nội dung ngoài ý muốn |
| Regression | Chạy lại test sau thay đổi template/framework | Không xuất hiện sink mới thiếu kiểm soát |

Các bằng chứng nên lưu gồm đường dẫn code hoặc template, loại context, encoder hoặc API sử dụng, test case, kết quả, người review và ngày kiểm tra. Với phát hiện bảo mật, ghi rõ trang, role người dùng, nguồn dữ liệu và sink để có thể tái hiện.

## 20. Checklist triển khai

### Inventory và thiết kế

- [ ] Đã lập danh sách nguồn dữ liệu không tin cậy và các sink xuất.
- [ ] Đã phân loại chính xác HTML text, attribute, URL, JavaScript, CSS, JSON, XML, CSV và các định dạng khác.
- [ ] Đã xác định framework, auto-escaping và cấu hình template thực tế.
- [ ] Đã ghi nhận các sink nguy hiểm như innerHTML, document.write, eval và raw template.
- [ ] Đã phân biệt output encoding với input validation, sanitization và parameterized query.

### Triển khai

- [ ] Dùng encoder hoặc serializer chuẩn theo context.
- [ ] Giữ auto-escaping được bật.
- [ ] Dùng textContent hoặc createTextNode cho nội dung văn bản.
- [ ] Kiểm tra scheme và host của URL theo chính sách.
- [ ] Dùng HTML sanitizer có allow-list khi thực sự cần rich text.
- [ ] Không ghép dữ liệu không tin cậy thành JavaScript hoặc CSS.
- [ ] Đặt Content-Type và charset phù hợp.
- [ ] Xử lý CSV formula injection và HTTP header theo ngữ nghĩa riêng.

### Kiểm chứng và duy trì

- [ ] Có test với ký tự đặc biệt, Unicode và payload thử nghiệm vô hại.
- [ ] Đã kiểm tra positive behavior và các trường hợp bị từ chối.
- [ ] Đã kiểm tra mọi đường xuất của cùng một trường dữ liệu.
- [ ] Đã rà soát thay đổi framework, template và thư viện sanitizer.
- [ ] Có bằng chứng, owner và lịch kiểm tra lại.

## 21. Bài tập thực hành

**Bài tập 1: Phân loại context**

Cho một trang hiển thị tên người dùng trong đoạn văn, thuộc tính `value`, liên kết `href` và một thông báo JSON. Xác định context của từng vị trí và chọn API hoặc encoder phù hợp. Giải thích vì sao không thể dùng một hàm escape cho cả bốn vị trí.

**Bài tập 2: Rà soát DOM sink**

Trong một ứng dụng thử nghiệm, tìm các vị trí dùng `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và `eval`. Truy vết nguồn dữ liệu và đề xuất cách thay bằng DOM API hoặc sanitizer.

**Bài tập 3: Bảo vệ rich text**

Xây dựng allow-list cho trình soạn thảo bình luận có định dạng. Xác định phần tử, thuộc tính và URL scheme được phép. Tạo bộ test gồm HTML hợp lệ và các cấu trúc cần bị loại bỏ.

**Bài tập 4: Kiểm tra đường xuất nhiều định dạng**

Dùng một bản ghi bình luận thử nghiệm để tạo HTML, JSON và CSV. Xác minh mỗi định dạng có serializer hoặc encoder phù hợp và dữ liệu không bị diễn giải thành cú pháp ngoài ý muốn.

**Tiêu chí hoàn thành**

Người học hoàn thành khi phân biệt được các context, chọn đúng cơ chế xử lý, chỉ ra các sink nguy hiểm, kiểm thử được hành vi đầu ra và giải thích được giới hạn của output encoding so với các biện pháp bảo mật khác.

## Thuật ngữ

- **Output encoding:** Mã hóa dữ liệu theo ngữ cảnh trước khi xuất để dữ liệu không bị hiểu thành cú pháp.
- **Context:** Vị trí và quy tắc phân tích của dữ liệu trong đầu ra, ví dụ HTML text, attribute hoặc JavaScript.
- **Sink:** Điểm nhận dữ liệu để render, phân tích hoặc thực thi.
- **XSS:** Lỗ hổng cho phép nội dung script không mong muốn chạy trong trình duyệt của người dùng.
- **Auto-escaping:** Cơ chế template engine tự mã hóa giá trị theo ngữ cảnh khi render.
- **Sanitization:** Làm sạch nội dung theo chính sách cho phép, thường dùng với HTML rich text.
- **Serializer:** Thành phần chuyển dữ liệu có cấu trúc thành biểu diễn hợp lệ của định dạng đích.
- **CSP:** Content Security Policy, chính sách trình duyệt giới hạn nguồn và cách tải/thực thi nội dung.
- **Double-encoding:** Mã hóa một giá trị đã được mã hóa, có thể làm sai nội dung hiển thị.
- **CSV formula injection:** Tình huống dữ liệu trong ô CSV bị ứng dụng bảng tính diễn giải thành công thức.

Output encoding phải được thiết kế tại từng ranh giới xuất dữ liệu. Khi ứng dụng giữ dữ liệu tách biệt khỏi cú pháp, dùng serializer và encoder đúng context, đồng thời kiểm thử các sink thực tế, dữ liệu do người dùng kiểm soát sẽ khó làm thay đổi cấu trúc hoặc hành vi của đầu ra hơn. Đây là một kiểm soát nền tảng để giảm XSS và củng cố bề mặt tấn công của ứng dụng.

