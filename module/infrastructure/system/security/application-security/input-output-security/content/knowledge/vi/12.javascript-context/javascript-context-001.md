# Không chèn input vào inline script

Inline script là đoạn JavaScript được đặt trực tiếp trong tài liệu HTML, thường nằm giữa thẻ script hoặc trong thuộc tính sự kiện như onclick. Khi dữ liệu do người dùng kiểm soát được ghép vào những vị trí này, trình duyệt phải phân tích cùng một nội dung qua nhiều lớp cú pháp: HTML trước, rồi JavaScript. Một chuỗi hợp lệ theo schema của ứng dụng vẫn có thể phá vỡ chuỗi JavaScript hoặc kết thúc phần tử script trong HTML và tạo ra mã ngoài ý muốn.

Cách thiết kế an toàn là giữ dữ liệu tách khỏi mã. Ưu tiên tải dữ liệu qua API JSON hoặc dùng cơ chế truyền dữ liệu chuyên dụng của framework. Nếu bắt buộc nhúng dữ liệu vào HTML, phải serialize và encode cho đúng ngữ cảnh HTML script, không tự ghép chuỗi hoặc dựa vào một hàm escape tổng quát.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích vì sao dữ liệu không tin cậy không được nối trực tiếp vào inline script hoặc thuộc tính sự kiện.
- Nhận diện sự khác biệt giữa cú pháp HTML, JavaScript và JSON khi trình duyệt phân tích một trang.
- Chọn cách truyền dữ liệu an toàn qua API JSON, data attribute hoặc khối dữ liệu JSON trong HTML.
- Hiểu vì sao JSON.stringify đơn thuần chưa đủ an toàn khi kết quả được nhúng vào thẻ script.
- Sử dụng template engine, DOM API và Content Security Policy đúng vai trò.
- Thiết kế kiểm thử cho dấu nháy, dấu gạch chéo, newline, chuỗi kết thúc thẻ script và ký tự Unicode đặc biệt.

## 1. Vì sao inline script là ngữ cảnh nhạy cảm

Trình duyệt không nhìn toàn bộ tài liệu HTML như một chuỗi JavaScript. HTML parser trước tiên nhận diện phần tử, thuộc tính và ranh giới của thẻ script. Sau đó, nội dung bên trong phần tử script mới được chuyển cho JavaScript parser.

Ví dụ trang có một đoạn script:

~~~html
<script>
  const pageTitle = "Welcome";
</script>
~~~

Trong đoạn này, HTML parser xem nội dung giữa thẻ mở và thẻ đóng script là raw text của phần tử script. JavaScript parser tiếp tục diễn giải phần nội dung đó thành mã. Nếu server thay Welcome bằng dữ liệu người dùng mà không xử lý đúng cả hai lớp, dữ liệu có thể làm thay đổi cấu trúc JavaScript hoặc ranh giới HTML.

Có hai nhóm lỗi cần tránh:

- **JavaScript string injection:** Dữ liệu phá vỡ chuỗi, object literal hoặc biểu thức JavaScript rồi thay đổi mã được thực thi.
- **HTML script termination:** Dữ liệu chứa chuỗi kết thúc phần tử script, khiến HTML parser đóng thẻ trước khi JavaScript parser xử lý phần còn lại.

Điểm quan trọng là JavaScript parser không phải parser đầu tiên nhìn thấy nội dung. Vì vậy, chỉ escape dấu nháy theo cú pháp JavaScript không đủ để bảo vệ ranh giới HTML.

### Validation không giải quyết vấn đề này

Một trường tên có thể được validation là chuỗi tối đa 80 ký tự. Dữ liệu vẫn có thể chứa dấu nháy, dấu gạch chéo, ký tự xuống dòng hoặc chuỗi có dạng thẻ HTML. Các ký tự đó có thể hợp lệ với tên hiển thị hoặc nội dung tự do, nhưng trở nên nguy hiểm nếu được ghép vào mã.

Validation xác nhận dữ liệu có đúng hợp đồng nghiệp vụ không. Nó không biến dữ liệu thành mã JavaScript an toàn. Cần giữ validation và output encoding thành hai lớp riêng.

## 2. Cách chèn input trực tiếp gây lỗi

### Ghép chuỗi vào literal JavaScript

Một template server có thể tạo trang như sau:

~~~html
<script>
  const displayName = 'USER_VALUE';
  renderGreeting(displayName);
</script>
~~~

Nếu USER_VALUE được thay bằng chuỗi có dấu nháy đơn, newline hoặc cú pháp JavaScript, nó có thể đóng literal và thêm biểu thức mới. Việc giới hạn độ dài hoặc từ chối một vài ký tự không phải cách sửa đáng tin cậy; chuỗi JavaScript có nhiều quy tắc escape và cách kết hợp cú pháp.

Không tự tạo literal bằng nối chuỗi. Không dùng hàm escape HTML để xử lý chuỗi JavaScript. Hai ngữ cảnh có bộ quy tắc khác nhau.

### JSON.stringify rồi ghép thẳng vào script

Một cách làm có vẻ tốt hơn là serialize dữ liệu:

~~~html
<script>
  const bootstrapData = SERVER_SERIALIZED_JSON;
</script>
~~~

Trong ví dụ này, SERVER_SERIALIZED_JSON là placeholder được server thay bằng kết quả serialize JSON. Dấu nháy và dấu gạch chéo trong chuỗi JSON được serializer xử lý. Tuy nhiên, JSON.stringify không tự bảo vệ mọi ranh giới của HTML khi kết quả được đặt bên trong phần tử script.

Ví dụ dữ liệu có thể chứa:

~~~text
</script><script>runUnexpectedCode()</script>
~~~

HTML parser nhận diện chuỗi kết thúc script trong raw-text content trước khi JavaScript parser diễn giải chuỗi JSON. Phần tử script có thể kết thúc sớm, làm phần còn lại của dữ liệu trở thành markup mới. Việc chuỗi nằm trong dấu nháy JavaScript hoặc trong một script có type application/json không loại bỏ quy tắc phân tích HTML này.

### Thuộc tính sự kiện inline

Các thuộc tính như onclick, onerror hoặc onload chứa mã JavaScript được trình duyệt biên dịch và thực thi trong ngữ cảnh sự kiện. Ví dụ:

~~~html
<button onclick="showMessage('USER_VALUE')">Mở</button>
~~~

Dữ liệu ở đây đi qua cú pháp HTML attribute rồi cú pháp JavaScript của event handler. HTML attribute encoding đơn thuần không làm cho chuỗi trở thành một JavaScript string an toàn. Tránh đưa dữ liệu vào thuộc tính sự kiện; đăng ký handler từ file JavaScript và truyền dữ liệu bằng DOM API.

## 3. Ưu tiên tách dữ liệu khỏi mã

### Tải dữ liệu qua API JSON

Đây thường là lựa chọn rõ ràng nhất. HTML chứa mã giao diện tĩnh; JavaScript gọi API để lấy dữ liệu, parse JSON bằng thư viện của trình duyệt rồi sử dụng giá trị qua DOM API:

~~~javascript
const response = await fetch("/api/profile", {
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Unable to load profile");
}

const profile = await response.json();

document.querySelector("#display-name").textContent =
  profile.displayName;
~~~

API trả JSON bằng serializer chuẩn và khai báo Content-Type phù hợp, thường là application/json; charset=utf-8. Client nhận giá trị như dữ liệu. textContent hiển thị nội dung dạng văn bản thay vì yêu cầu trình duyệt phân tích chuỗi thành HTML.

Cách này cũng làm rõ ranh giới giữa endpoint dữ liệu và mã giao diện. Tuy vậy, mọi điểm sử dụng tiếp theo vẫn cần xử lý theo ngữ cảnh. Nếu sau đó đưa profile.displayName vào innerHTML, rủi ro XSS vẫn xuất hiện.

### Dùng data attribute cho giá trị đơn giản

Với một vài giá trị nhỏ cần có sẵn trong DOM, có thể dùng thuộc tính data-*:

~~~html
<div
  id="profile"
  data-user-id="{{ userId }}"
  data-display-name="{{ displayName }}">
</div>
~~~

Đây chỉ an toàn nếu template engine encode đúng ngữ cảnh HTML attribute và giá trị được đặt trong thuộc tính có dấu nháy. Không tắt auto-escaping hoặc dùng cú pháp raw. Khi đọc dữ liệu, dùng dataset:

~~~javascript
const profileElement = document.querySelector("#profile");
const userId = profileElement.dataset.userId;
const displayName = profileElement.dataset.displayName;

document.querySelector("#display-name").textContent = displayName;
~~~

Không dùng data attribute để chứa đoạn mã, HTML tùy ý hoặc object lớn. Giá trị vẫn cần validation theo schema và authorization ở server. Khi đưa vào URL, phải kiểm tra scheme/host theo policy; khi hiển thị, tiếp tục dùng DOM API phù hợp.

### Dùng khối dữ liệu JSON riêng khi thật sự cần bootstrap

Một số ứng dụng cần gửi dữ liệu khởi tạo cùng HTML để tránh thêm request. Có thể dùng phần tử script với type application/json làm vùng chứa dữ liệu:

~~~html
<script id="bootstrap-data" type="application/json">
  SAFE_JSON_DATA
</script>
~~~

JavaScript đọc nội dung dưới dạng text rồi parse:

~~~javascript
const dataElement = document.getElementById("bootstrap-data");
const bootstrapData = JSON.parse(dataElement.textContent);
~~~

Phần tử này không thực thi nội dung như JavaScript, nhưng HTML parser vẫn áp dụng quy tắc raw-text cho phần tử script. Chuỗi kết thúc thẻ script vẫn có thể kết thúc phần tử trước khi JSON.parse được gọi. Vì vậy SAFE_JSON_DATA phải được tạo bởi serializer chuyên dụng cho JSON nhúng trong HTML, có xử lý các ký tự có ý nghĩa với HTML parser.

Không thay SAFE_JSON_DATA bằng JSON.stringify thuần rồi giả định type application/json là đủ an toàn.

## 4. Nếu bắt buộc nhúng JSON vào HTML script

Hãy ưu tiên helper đã được framework hoặc thư viện bảo mật duy trì, được thiết kế cụ thể cho việc nhúng JSON trong tài liệu HTML. Helper cần thực hiện hai việc:

1. Serialize object thành JSON hợp lệ bằng serializer chuẩn.
2. Encode các ký tự có thể ảnh hưởng đến HTML parser trong raw-text script context, đặc biệt ký tự mở đầu của chuỗi kết thúc script.

Một cách triển khai thường gặp là chuyển ký tự nhỏ hơn thành escape Unicode trong JSON, ví dụ ký tự < được biểu diễn thành chuỗi sáu ký tự \u003C. Khi HTML parser đọc nội dung script, nó không còn gặp dấu mở đầu của thẻ đóng; khi JSON.parse đọc dữ liệu, escape Unicode được khôi phục thành ký tự gốc.

Ví dụ minh họa nguyên tắc xử lý:

~~~javascript
function serializeJsonForHtmlScript(value) {
  return JSON.stringify(value)
    .replace(/</g, "\\u003C")
    .replace(/>/g, "\\u003E")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

Đây là ví dụ minh họa, không phải thư viện thay thế cho helper bảo mật của framework. Trong ứng dụng thực tế, hãy dùng serializer được thiết kế và kiểm thử cho đúng ngữ cảnh, cập nhật nó cùng framework và xác minh hành vi ở browser. Không tự mở rộng một hàm escape dùng chung cho HTML, JavaScript, URL và JSON.

Nếu dữ liệu được đặt trong script thực thi, hãy tránh tự tạo mã từ chuỗi. Truyền JSON dưới dạng dữ liệu riêng và parse bằng JSON.parse. Nếu có thể, tải dữ liệu từ API riêng sẽ giảm sự phức tạp của ranh giới HTML/script.

### Những ký tự cần chú ý

- Dấu nháy đơn và kép có thể đóng literal JavaScript.
- Backslash có thể thay đổi cách escape ký tự kế tiếp.
- CR, LF và các ký tự điều khiển có thể làm hỏng chuỗi hoặc định dạng.
- Chuỗi kết thúc script không phân biệt chữ hoa/thường theo quy tắc HTML và có thể xuất hiện bên trong giá trị JSON.
- U+2028 và U+2029 từng gây khác biệt giữa cách xử lý JSON và JavaScript ở một số runtime cũ; serializer nhúng nên xử lý theo yêu cầu tương thích.
- Dấu ampersand và các ký tự khác có thể có ý nghĩa trong những ngữ cảnh HTML khác, nên không dùng một bộ escape chung.

## 5. Template engine và framework

Template engine có thể tự động escape dữ liệu, nhưng chế độ auto-escape thường phụ thuộc ngữ cảnh template. Một giá trị đặt trong HTML text, HTML attribute, JavaScript literal hoặc URL cần quy tắc khác nhau.

Hãy kiểm tra tài liệu framework về các helper cụ thể cho:

- HTML text và attribute.
- JSON serialization cho bootstrap data hoặc script element.
- URL và query parameter.
- DOM insertion và nội dung rich text.

Tránh các tính năng tắt bảo vệ như raw, safe, unescaped hoặc dangerouslySetInnerHTML khi giá trị còn do người dùng kiểm soát. Tên helper không đủ để chứng minh an toàn; cần hiểu helper encode cho ngữ cảnh nào và kiểm thử output HTML thực tế.

Không viết một helper tên escape() rồi sử dụng cho mọi nơi. Tên hàm nên thể hiện đích, ví dụ serializeJsonForHtmlScript hoặc encodeHtmlAttribute, và chỉ được dùng trong ngữ cảnh tương ứng.

### Không đưa dữ liệu vào event handler

Đăng ký event listener từ mã JavaScript:

~~~javascript
const button = document.querySelector("#open-profile");

button.addEventListener("click", () => {
  openProfile(profileId);
});
~~~

Mã handler là phần code tĩnh được kiểm soát bởi ứng dụng. Giá trị profileId được truyền như tham số dữ liệu. Server vẫn phải xác thực người gọi và kiểm tra quyền trên profile đích; việc truyền tham số an toàn không phải authorization.

## 6. DOM sink sau khi đã nhận dữ liệu

Tách dữ liệu khỏi inline script mới chỉ bảo vệ một giai đoạn. Sau khi dữ liệu tới client, hãy dùng API DOM phù hợp:

| Nhu cầu | API ưu tiên | Tránh |
|---|---|---|
| Hiển thị văn bản | textContent, createTextNode | innerHTML với chuỗi không tin cậy |
| Đặt giá trị input | value | Nối chuỗi HTML để tạo input |
| Tạo phần tử | createElement, appendChild | Ghép chuỗi markup |
| Gán URL | Parse URL, kiểm tra scheme/host rồi gán href/src | Tin URL do người dùng gửi mà không kiểm tra |
| Rich text HTML | Sanitizer allowlist chuyên dụng rồi mới dùng sink HTML | Coi JSON hoặc HTML escape là sanitizer |

Nếu sản phẩm cần cho người dùng nhập nội dung rich text, dùng sanitizer được duy trì với allowlist tag, attribute và URL scheme. Sau sanitization, vẫn xem nội dung là HTML có giới hạn và kiểm tra mọi nơi xuất khác. Không chuyển nội dung đã sanitize cho một ngữ cảnh JavaScript hoặc URL.

## 7. Content Security Policy là lớp phòng thủ bổ sung

Content Security Policy (CSP) giúp giới hạn nguồn script và cách script được thực thi. Một policy có nonce hoặc hash có thể cho phép script đã được server tin cậy, đồng thời chặn nhiều script không được phép. Tuy nhiên, CSP không làm cho việc nội suy input vào inline script trở nên an toàn.

Nếu một script có nonce hợp lệ đã chứa dữ liệu không tin cậy bị ghép thành mã, trình duyệt vẫn có thể thực thi phần mã đó dưới quyền của script được tin cậy. Nonce không phải output encoder.

Các nguyên tắc triển khai:

- Ưu tiên script ngoài với source policy rõ ràng.
- Dùng nonce ngẫu nhiên theo từng response hoặc hash cho script tĩnh khi kiến trúc yêu cầu.
- Tránh unsafe-inline và unsafe-eval nếu không có lý do được đánh giá rõ.
- Không dựa vào CSP để thay thế serialize an toàn, output encoding hoặc DOM API.
- Có thể dùng Trusted Types để kiểm soát một số DOM XSS sink trong trình duyệt hỗ trợ; đây cũng là lớp bổ sung, không bảo vệ việc ghép dữ liệu vào HTML script từ server.

CSP có ích khi một lỗi khác vẫn xảy ra, nhưng thiết kế dữ liệu tách khỏi mã vẫn là biện pháp chính.

## 8. Ví dụ hoàn chỉnh: bootstrap dữ liệu hồ sơ

### Thiết kế rủi ro

Server tạo trang bằng cách thay trực tiếp dữ liệu vào inline script:

~~~html
<script>
  const profile = {
    name: 'SERVER_NAME',
    description: 'SERVER_DESCRIPTION'
  };

  renderProfile(profile);
</script>
~~~

Thiết kế này trộn dữ liệu với mã. Dấu nháy, backslash, newline hoặc chuỗi kết thúc script có thể làm thay đổi cách parser hiểu trang. Nếu dùng template raw để tránh escape tự động, rủi ro tăng thêm.

### Thiết kế ưu tiên: API JSON

HTML:

~~~html
<h1 id="profile-name"></h1>
<p id="profile-description"></p>
<script src="/assets/profile-page.js" defer></script>
~~~

JavaScript ngoài:

~~~javascript
async function loadProfile() {
  const response = await fetch("/api/profile");

  if (!response.ok) {
    throw new Error("Unable to load profile");
  }

  const profile = await response.json();

  document.getElementById("profile-name").textContent =
    profile.name;
  document.getElementById("profile-description").textContent =
    profile.description;
}

loadProfile();
~~~

Server serialize response bằng JSON serializer và chỉ trả các field được phép công khai. Client nhận object, sau đó hiển thị các field dạng văn bản bằng textContent. Nếu cần hiển thị rich text, xử lý bằng sanitizer chuyên dụng và một sink được kiểm soát.

### Thiết kế bootstrap: JSON data block an toàn

Nếu cần dữ liệu ngay khi HTML được tải, server có thể render một JSON data block bằng helper chuyên dụng:

~~~html
<script id="profile-data" type="application/json">
  SAFE_JSON_FOR_HTML_SCRIPT
</script>
<script src="/assets/profile-page.js" defer></script>
~~~

JavaScript ngoài:

~~~javascript
const node = document.getElementById("profile-data");
const profile = JSON.parse(node.textContent);

document.getElementById("profile-name").textContent = profile.name;
document.getElementById("profile-description").textContent =
  profile.description;
~~~

SAFE_JSON_FOR_HTML_SCRIPT phải là output của serializer chuyên dụng cho HTML script context, xử lý ranh giới thẻ script. Không dùng JSON.stringify thuần hoặc HTML escape thông thường để tạo nó. Khối JSON data không thực thi JavaScript, nhưng vẫn nằm trong HTML script raw-text parsing.

## 9. Kiểm thử chống inline script injection

Kiểm thử cần xác nhận cả hai lớp parser: HTML parser không tạo ra phần tử ngoài ý muốn, và JavaScript nhận đúng dữ liệu gốc sau khi deserialize.

### Bộ payload kiểm thử

Dùng dữ liệu thử trong môi trường kiểm thử, chẳng hạn:

- Dấu nháy đơn và kép.
- Backslash và chuỗi escape.
- CR, LF, TAB và các control character.
- Chuỗi có dạng kết thúc thẻ script với nhiều cách viết hoa/thường.
- Chuỗi chứa thẻ script mới hoặc thuộc tính sự kiện.
- Dấu ampersand, dấu nhỏ hơn và dấu lớn hơn.
- U+2028 và U+2029.
- Unicode kết hợp, emoji và ký tự RTL.
- Chuỗi rỗng, null, giá trị dài và kiểu dữ liệu sai.

Không chỉ kiểm tra response text bằng cách tìm một chuỗi nguy hiểm. Hãy chạy trang trong browser test hoặc môi trường kiểm thử DOM để xác minh:

- Không có phần tử script hoặc event handler mới được tạo từ dữ liệu.
- Mã JavaScript tĩnh chạy đúng và không bị dữ liệu thay đổi.
- JSON bootstrap parse thành giá trị tương đương với dữ liệu ban đầu.
- Văn bản hiển thị qua textContent, không được diễn giải thành markup.
- API từ chối kiểu dữ liệu sai theo schema.
- CSP được gửi đúng và không phải là lớp bảo vệ duy nhất.

### Kiểm thử hồi quy

Khi đổi template engine, serializer, framework hoặc phiên bản runtime, chạy lại các ca test trên. Đặc biệt kiểm tra serializer JSON nhúng trong HTML, vì một thay đổi nhỏ về escape có thể làm lộ lại ranh giới script. Review các template có raw HTML, inline script và event handler như những điểm nhạy cảm.

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách sửa |
|---|---|---|
| Ghép input vào JavaScript string | Dữ liệu có thể đóng literal và thay đổi mã | Truyền dữ liệu qua API hoặc serializer chuyên dụng |
| Chỉ escape dấu nháy | Bỏ sót backslash, newline và HTML script termination | Không tự ghép mã; dùng JSON data transport an toàn |
| Dùng JSON.stringify rồi chèn thẳng vào script | JSON serializer không tự bảo vệ HTML raw-text boundary | Dùng helper JSON-for-HTML-script đã được kiểm thử |
| Cho rằng type application/json loại bỏ rủi ro | HTML parser vẫn nhận diện thẻ đóng script | Encode nội dung JSON cho HTML script context |
| Dùng HTML escape cho JavaScript | Escape sai ngữ cảnh | Chọn API/serializer đúng đích |
| Đưa input vào onclick hoặc onerror | Nội dung thuộc tính được diễn giải như mã | Đăng ký addEventListener từ mã tĩnh |
| Dùng innerHTML sau khi fetch JSON | Dữ liệu lại trở thành HTML | Dùng textContent hoặc sanitizer allowlist khi cần rich text |
| Dựa vào CSP nonce để hợp thức hóa script nội suy | Script tin cậy vẫn có thể chứa mã được tạo từ input | Giữ dữ liệu tách khỏi mã và encode đúng ngữ cảnh |
| Ghi payload thô vào log khi test | Có thể gây log injection hoặc rò rỉ dữ liệu | Ghi request ID và kết quả test; escape/che payload |

## 11. Checklist thiết kế và code review

- [ ] Không nối dữ liệu request, database hoặc đối tác trực tiếp vào inline script.
- [ ] Không đưa input vào thuộc tính sự kiện như onclick, onerror hoặc onload.
- [ ] Ưu tiên API JSON hoặc data attribute được encode đúng HTML attribute.
- [ ] Nếu dùng JSON data block, serializer chuyên dụng xử lý ký tự ảnh hưởng HTML script raw-text parsing.
- [ ] Không coi JSON.stringify đơn thuần là bảo vệ đủ cho dữ liệu nhúng trong script.
- [ ] Không dùng HTML escape, URL encoding hoặc JavaScript escaping thay thế cho nhau.
- [ ] Template engine giữ auto-escaping; các điểm raw/unsafe được review riêng.
- [ ] Dữ liệu sau khi nhận ở client được đưa vào DOM bằng textContent hoặc API an toàn.
- [ ] URL được parse và kiểm tra policy trước khi gán href/src.
- [ ] Rich text chỉ được đưa vào HTML sink sau sanitizer allowlist phù hợp.
- [ ] CSP dùng nonce/hash và policy hạn chế như lớp phòng thủ bổ sung.
- [ ] Có test cho dấu nháy, backslash, newline, chuỗi đóng script, U+2028/U+2029 và Unicode.
- [ ] Test browser xác nhận không tạo script, event handler hoặc markup ngoài ý muốn.
- [ ] Log test không lưu payload nhạy cảm hoặc chuỗi điều khiển thô.

## Kết luận

Không chèn input vào inline script là cách giảm trực tiếp rủi ro XSS và script injection do trộn dữ liệu với mã. Ưu tiên tải dữ liệu qua API JSON, dùng data attribute đã encode đúng ngữ cảnh hoặc cơ chế bootstrap an toàn của framework. Nếu buộc phải nhúng JSON vào HTML script, phải dùng serializer chuyên dụng xử lý ranh giới raw-text của HTML; JSON.stringify đơn thuần chưa đủ. Tiếp tục dùng DOM API an toàn, validation theo schema, authorization ở server và CSP như lớp phòng thủ bổ sung.
