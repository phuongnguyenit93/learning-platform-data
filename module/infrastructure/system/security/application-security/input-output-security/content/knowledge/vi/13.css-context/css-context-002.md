# Property value khác selector và property name

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **CSS context**. Phạm vi này thiết kế kiểm soát cho dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

CSS có ngôn ngữ cú pháp riêng. Một chuỗi được đưa vào CSS có thể được hiểu là **giá trị của property**, **selector** xác định phần tử nào được chọn, hoặc **tên property** xác định thuộc tính CSS nào được thiết lập. Ba vị trí này có ngữ pháp và tác động khác nhau. Nếu dùng một cách escape hoặc một phép kiểm tra chuỗi cho cả ba, dữ liệu có thể làm thay đổi cấu trúc stylesheet, chọn nhầm phần tử hoặc điều khiển một property ngoài ý muốn.

Nguyên tắc là xác định chính xác vị trí dữ liệu sẽ đi vào, sau đó ưu tiên API CSSOM với tên property và cấu trúc selector do ứng dụng kiểm soát. Với giá trị động, validation theo kiểu và allowlist thường an toàn, dễ kiểm tra hơn việc nhận một đoạn CSS tùy ý. Không ghép dữ liệu không tin cậy vào stylesheet, selector hoặc property name.

## 1. Ba vị trí CSS có ý nghĩa khác nhau

Một rule CSS có cấu trúc khái quát:

~~~css
.card {
  color: navy;
  background-color: white;
}
~~~

Trong ví dụ:

- .card là **selector**: nó xác định tập phần tử mà rule áp dụng.
- color và background-color là **property name**: chúng xác định loại thuộc tính CSS được đặt.
- navy và white là **property value**: chúng cung cấp giá trị cho property tương ứng.

| Context | Vị trí trong CSS | Câu hỏi bảo mật | Cách xử lý ưu tiên |
|---|---|---|---|
| Property value | Phía bên phải dấu : | Giá trị này có hợp lệ và được phép cho property cố định không? | Parse/validate theo kiểu, miền giá trị và allowlist; dùng CSSOM |
| Selector | Phần đứng trước { | Dữ liệu có thể thay đổi tập phần tử được chọn hoặc cấu trúc selector không? | Selector cố định; dùng DOM API hoặc escape đúng identifier component |
| Property name | Phía bên trái dấu : | Dữ liệu có thể chọn property hoặc tạo thêm declaration không? | Property name cố định hoặc ánh xạ qua allowlist |

Một chuỗi như 12px có thể là giá trị hợp lệ cho một số property, nhưng không phải selector hay tên property hợp lệ theo ý nghĩa nghiệp vụ. Một chuỗi định danh có thể được dùng trong selector sau khi escape đúng loại token, nhưng không vì thế mà nó trở thành một property value an toàn. Context quyết định cách diễn giải.

## 2. Property value: kiểm soát giá trị của property cố định

Property value là phần thường được ứng dụng làm động, chẳng hạn màu sắc, chiều rộng, khoảng cách hoặc một lựa chọn hiển thị. Tuy nhiên, CSS value grammar phong phú: tùy property, giá trị có thể chứa số, đơn vị, hàm, URL, chuỗi, danh sách hoặc từ khóa đặc biệt.

Ví dụ ghép chuỗi vào CSS là thiết kế rủi ro:

~~~js
// Không nên tạo stylesheet bằng cách nối dữ liệu không tin cậy.
const rule = ".card { color: " + untrustedValue + "; }";
styleElement.textContent = rule;
~~~

Ứng dụng dự định nhận một màu, nhưng nếu cho phép cả một đoạn CSS tùy ý thì đầu vào có thể làm thay đổi declaration hoặc thêm cấu trúc khác. Tùy vị trí và property, CSS còn có thể tham chiếu tài nguyên qua các hàm URL, làm thay đổi bố cục, che nội dung hoặc gây request tới nguồn bên ngoài. CSS không đồng nghĩa với JavaScript và CSS injection không mặc nhiên là thực thi script; tác động phụ thuộc property, trình duyệt, DOM và chính sách tải tài nguyên. Dù vậy, việc cho dữ liệu không tin cậy kiểm soát cú pháp CSS vẫn tạo ra bề mặt tấn công đáng kể.

### Dùng kiểu dữ liệu và allowlist

Nếu giao diện chỉ cần một số màu định sẵn, nhận mã lựa chọn thay vì nhận CSS tùy ý:

~~~js
const colorByTheme = new Map([
  ["ocean", "#145da0"],
  ["forest", "#28734a"],
  ["sand", "#b58b45"]
]);

const selectedTheme = request.theme;
const color = colorByTheme.get(selectedTheme);

if (!color) {
  throw new Error("Theme không được hỗ trợ");
}

cardElement.style.setProperty("color", color);
~~~

Tên property color do ứng dụng cố định; dữ liệu chỉ chọn một giá trị trong map. Người gửi không thể chuyển sang background, background-image hoặc property khác. Giá trị CSS được tạo bởi ứng dụng, không phải một đoạn CSS tùy ý từ client.

Với kích thước, parse thành số, kiểm tra miền và tự thêm đơn vị:

~~~js
function setCardWidth(input) {
  const width = Number(input);

  if (!Number.isFinite(width) || width < 120 || width > 720) {
    throw new Error("Chiều rộng không hợp lệ");
  }

  const cssWidth = width + "px";
  cardElement.style.setProperty("width", cssWidth);
}
~~~

Đoạn mã dùng property cố định, chuyển đầu vào thành số hữu hạn và áp dụng giới hạn nghiệp vụ trước khi thêm đơn vị px. Không nối một chuỗi đơn vị do client gửi vào CSS. Nếu property cho phép nhiều kiểu giá trị, hãy mô hình hóa chúng thành các lựa chọn hoặc kiểu dữ liệu riêng, thay vì chấp nhận bất kỳ chuỗi nào mà parser CSS có thể hiểu.

### CSS.supports không phải allowlist bảo mật

CSS.supports(property, value) có thể cho biết trình duyệt có nhận cú pháp của một cặp property/value hay không. Nó hữu ích để kiểm tra khả năng hỗ trợ, nhưng không xác định giá trị đó có được nghiệp vụ cho phép hay không. Một giá trị hợp lệ về cú pháp vẫn có thể chứa chức năng hoặc tác động mà ứng dụng không muốn, chẳng hạn tham chiếu tài nguyên trong property hỗ trợ URL.

Do đó, không dùng CSS.supports() làm kiểm soát duy nhất cho dữ liệu không tin cậy. Hãy kiểm tra property cố định, kiểu dữ liệu, miền giá trị và allowlist phù hợp. Chỉ chấp nhận cú pháp CSS tổng quát khi sản phẩm thật sự cần tính năng đó và có parser/sanitizer chuyên dụng cùng chính sách rõ ràng.

## 3. Selector: dữ liệu có thể thay đổi phần tử được chọn

Selector là một biểu thức dùng để tìm phần tử trong DOM hoặc xác định phần tử chịu tác động của một rule. Selector có cú pháp riêng gồm type selector, class, ID, attribute selector, combinator, pseudo-class và pseudo-element.

Không ghép dữ liệu người dùng thành toàn bộ selector:

~~~js
// Không an toàn: dữ liệu thay đổi cú pháp selector.
const element = document.querySelector(userSuppliedSelector);
~~~

Khi selector do người dùng kiểm soát, họ có thể làm ứng dụng chọn một phần tử khác với dự định hoặc làm selector không hợp lệ. Trong một số thiết kế, việc chọn phần tử kết hợp với style/resource loading có thể gây tác động ngoài ý muốn hoặc làm lộ một số trạng thái DOM. Selector vì vậy phải được xem là cú pháp, không phải chuỗi tìm kiếm thông thường.

### Ưu tiên DOM API thay cho xây dựng selector

Nếu cần tìm một phần tử theo ID, dùng getElementById():

~~~js
const target = document.getElementById(recordId);
~~~

API này nhận ID như dữ liệu và không yêu cầu ghép ID vào selector string. Nếu cần tìm theo một thuộc tính dữ liệu, dùng selector cố định rồi so sánh giá trị:

~~~js
const cards = document.querySelectorAll("[data-record-id]");
const targetCard = Array.from(cards).find(
  (card) => card.dataset.recordId === recordId
);
~~~

Ở đây selector [data-record-id] là hằng số do ứng dụng kiểm soát; recordId được so sánh như dữ liệu. Với tập phần tử lớn, có thể dùng cấu trúc map hoặc index trong ứng dụng để tránh quét toàn bộ DOM.

### CSS.escape chỉ dành cho component identifier trong selector

Nếu thực sự cần tạo selector từ một ID hoặc class identifier, CSS.escape() có thể escape một thành phần identifier:

~~~js
if (recordId !== "") {
  const element = document.querySelector("#" + CSS.escape(recordId));
}
~~~

CSS.escape() không phải encoder CSS tổng quát. Nó được thiết kế để escape chuỗi dùng như một CSS identifier component. Không dùng nó để escape property value, property name, một declaration đầy đủ, URL hoặc toàn bộ selector tùy ý. Escape một chuỗi identifier không làm an toàn khi ghép nó vào vị trí CSS string, function argument hay cú pháp selector phức tạp khác.

Ngay cả khi dùng CSS.escape(), selector template phải do ứng dụng cố định và chỉ chèn dữ liệu vào đúng vị trí identifier. Kiểm tra trường hợp rỗng và xác định rõ loại identifier. Nếu có thể dùng getElementById() hoặc một DOM API khác, cách đó thường đơn giản hơn.

## 4. Property name: không để dữ liệu chọn tên thuộc tính CSS

Property name là tên ở bên trái dấu : trong declaration, ví dụ color, width, display hoặc background-image. Nếu ứng dụng cho phép client gửi tên property tùy ý rồi đưa trực tiếp vào CSS, người gửi có thể điều khiển loại thuộc tính được thiết lập. Điều này có thể vượt qua ý định của giao diện, thay đổi bố cục, tham chiếu tài nguyên hoặc tạo thêm declaration nếu dữ liệu được ghép vào stylesheet dạng chuỗi.

Ví dụ cần tránh:

~~~js
// Không an toàn: cả tên và giá trị property đều đến từ dữ liệu.
element.style.setProperty(userPropertyName, userPropertyValue);
~~~

style.setProperty() là API CSSOM, nhưng API này không tự xác thực chính sách nghiệp vụ. Nếu property name do người dùng kiểm soát, họ vẫn có thể chọn bất kỳ property nào được trình duyệt hỗ trợ. Dùng CSSOM tốt hơn việc nối stylesheet tùy tiện, nhưng không biến tên property động thành an toàn.

Hãy ánh xạ lựa chọn của người dùng sang tên property cố định:

~~~js
const propertyByOption = new Map([
  ["text-color", "color"],
  ["panel-width", "width"],
  ["text-size", "font-size"]
]);

const propertyName = propertyByOption.get(requestedOption);
if (!propertyName) {
  throw new Error("Tùy chọn style không được hỗ trợ");
}

element.style.setProperty(propertyName, validatedValue);
~~~

Trong ứng dụng thực tế, mỗi property có kiểu giá trị và miền riêng. Không dùng một validatedValue chung cho mọi property như ví dụ rút gọn; hãy dispatch tới hàm validation theo từng lựa chọn. Ví dụ, width nhận một số trong khoảng cho phép rồi thêm px, font-size có miền khác, còn color nhận token trong allowlist màu.

Custom property bắt đầu bằng -- cũng là property name. Không coi custom property là vùng an toàn để lưu CSS tùy ý: giá trị của nó có thể được tiêu thụ qua var() ở một property khác và mang theo ngữ nghĩa của context sử dụng. Nếu cần custom property, giữ tên cố định do ứng dụng định nghĩa và validate giá trị theo property cuối cùng nơi nó được dùng.

## 5. Không nối dữ liệu vào stylesheet hoặc style attribute

Tránh tạo thẻ style bằng cách ghép chuỗi với dữ liệu không tin cậy. Cũng tránh tạo chuỗi style attribute từ đầu vào. Những cách này buộc dữ liệu đi qua CSS parser với cấu trúc do người gửi có thể tác động.

Nếu chỉ cần thay đổi một số thuộc tính hiển thị, dùng CSSOM với property cố định:

~~~js
const statusClass = new Map([
  ["active", "status-active"],
  ["paused", "status-paused"],
  ["closed", "status-closed"]
]);

const className = statusClass.get(accountStatus);
if (className) {
  statusElement.classList.add(className);
}
~~~

Ở ví dụ này, dữ liệu chỉ chọn một class trong allowlist; CSS rules nằm trong stylesheet tĩnh của ứng dụng. Không cho client gửi nguyên văn tên class tùy ý nếu class có thể bật trạng thái hoặc chức năng không được phép.

Với giá trị CSS động, style.setProperty() có thể được dùng khi tên property cố định và giá trị đã được kiểm tra theo đúng grammar/allowlist của property đó. Không nhận nguyên một declaration block từ client. Nếu yêu cầu sản phẩm thực sự cần chỉnh sửa CSS do người dùng cung cấp, cần một parser CSS được duy trì, chính sách allowlist cho at-rule, selector, property và value, giới hạn tài nguyên, cùng kiểm thử trên browser; regex không đủ để parse CSS tổng quát.

## 6. CSS functions, URL và tác động ngoài ý muốn

Một số property value cho phép hàm hoặc tham chiếu tài nguyên. Ví dụ, các property liên quan tới hình nền có thể dùng URL; stylesheet có thể khai báo import hoặc tài nguyên bên ngoài. Khi dữ liệu không tin cậy được đưa vào các vị trí này, ứng dụng có thể vô tình cho phép browser tạo network request hoặc tải nội dung từ nguồn không mong muốn.

Các nguy cơ phụ thuộc context:

- Giá trị URL có thể làm browser tải tài nguyên từ host không được phép.
- Giá trị layout/position có thể che nội dung, giả giao diện hoặc làm sai lệch thao tác người dùng.
- Selector động có thể nhắm tới phần tử ngoài phạm vi dự kiến.
- CSS được chèn vào trang có thể tương tác với DOM và các chính sách tải tài nguyên hiện có.
- Custom property có thể được mở rộng qua var() tại một property có ngữ nghĩa nhạy cảm.

Không phải mọi CSS injection đều thực thi JavaScript. Trình duyệt hiện đại giới hạn nhiều hành vi chủ động trong CSS; tuy nhiên, resource loading, UI manipulation, thông tin trạng thái và sự khác biệt giữa môi trường vẫn có thể tạo tác động bảo mật. Đánh giá theo browser, property, CSP, DOM và dữ liệu thực tế của ứng dụng, không đánh đồng CSS injection với XSS JavaScript.

Nếu tính năng cần URL trong CSS, hãy xây dựng URL bằng API URL, kiểm tra scheme/host/origin theo allowlist và gán qua API cho property cụ thể. Nếu không cần tải tài nguyên bên ngoài, chỉ chấp nhận token hoặc asset identifier đã biết rồi ánh xạ sang URL do ứng dụng tạo.

## 7. CSS output encoding và giới hạn của escape

Output encoding phải phù hợp với vị trí CSS cụ thể. CSS có thể chứa identifier, string, number, URL, function và declaration. Cách escape cho một CSS identifier không áp dụng cho string token hay property value tổng quát.

| Dữ liệu cần chèn | Context | Hướng xử lý |
|---|---|---|
| ID/class identifier trong selector template cố định | Selector identifier | Dùng CSS.escape() cho đúng identifier component; ưu tiên DOM API nếu có |
| Chuỗi cần làm CSS string token | CSS string | Dùng serializer/encoder CSS string đã được kiểm chứng; tốt hơn là không ghép chuỗi CSS |
| Màu, kích thước hoặc lựa chọn giao diện | Property value | Parse theo kiểu, giới hạn miền và allowlist; property name cố định |
| Tên property | Property name | Không lấy trực tiếp từ input; map lựa chọn sang property cố định |
| Selector hoàn chỉnh | Selector grammar | Không nhận từ client; tạo từ cấu trúc cố định trong code |
| Declaration hoặc stylesheet đầy đủ | CSS grammar | Tránh cho phép; nếu bắt buộc, parse và sanitize bằng thư viện chuyên dụng với allowlist toàn diện |

Không có một hàm escapeCss() giả định nào có thể dùng an toàn cho tất cả các vị trí trên. Nếu một thư viện cung cấp hàm escape, hãy đọc rõ hàm đó dành cho CSS identifier, CSS string hay một context khác; không suy ra phạm vi từ tên hàm.

## 8. Input validation và canonicalization cho dữ liệu dùng trong CSS

Validation nên bắt đầu từ hợp đồng tính năng. Nếu giao diện cho phép chọn một màu, nhận mã màu nghiệp vụ như ocean thay vì CSS tùy ý. Nếu cho phép thay đổi chiều rộng, nhận số và giới hạn khoảng. Nếu cho phép chọn trạng thái, nhận một enum. Cách này giữ dữ liệu nhỏ, dễ kiểm tra và không phụ thuộc parser CSS.

Canonicalization có thể cần khi dữ liệu có nhiều biểu diễn. Ví dụ, mã màu hex có thể được chuẩn hóa về một dạng chữ hoa/thường thống nhất sau khi parse theo định dạng được phép. Tuy nhiên, canonicalization không biến một CSS declaration tùy ý thành an toàn và không thay thế allowlist.

Ví dụ validation mã màu hex theo một hợp đồng đơn giản:

~~~js
function normalizeHexColor(input) {
  if (typeof input !== "string" || !/^#[0-9a-fA-F]{6}$/.test(input)) {
    throw new Error("Màu không hợp lệ");
  }

  return input.toUpperCase();
}

const color = normalizeHexColor(request.color);
element.style.setProperty("color", color);
~~~

Regex trong ví dụ chỉ xác thực một định dạng màu hex cố định gồm sáu chữ số; nó không phải CSS parser và không nên mở rộng thành regex để làm sạch CSS tùy ý. Nếu nghiệp vụ cần alpha channel hoặc cú pháp màu khác, hãy mở rộng schema một cách tường minh và kiểm thử từng dạng được phép.

## 9. Content Security Policy và các lớp phòng thủ bổ sung

Content Security Policy có thể giới hạn nguồn stylesheet và cách style nội tuyến được chấp nhận. Ví dụ, style-src giới hạn nguồn stylesheet; style-src-attr có thể được dùng để kiểm soát style attribute trên các trình duyệt hỗ trợ. Chính sách cần tương thích với framework và cách ứng dụng áp dụng style.

CSP là lớp phòng thủ bổ sung. Nó không thay thế validation property value, kiểm soát selector hoặc allowlist property name. Một stylesheet hợp lệ từ origin được phép vẫn có thể chứa rule ngoài ý muốn nếu ứng dụng tạo nó từ dữ liệu không tin cậy. Hãy tránh bật các ngoại lệ rộng chỉ để duy trì style động không được kiểm soát.

Các biện pháp bổ sung:

- Giữ stylesheet và selector cấu trúc trong code được review.
- Giới hạn nguồn CSS bên ngoài và kiểm soát thay đổi stylesheet qua quy trình phát hành.
- Không phục vụ CSS do người dùng tải lên trực tiếp cùng origin có quyền truy cập ứng dụng.
- Nếu phải phục vụ nội dung CSS do người dùng tạo, dùng origin riêng, MIME type phù hợp, giới hạn khả năng tải tài nguyên và áp dụng parser/sanitizer chuyên dụng.
- Ghi log mã lựa chọn và mã lỗi, không ghi nguyên stylesheet hoặc dữ liệu nhạy cảm nếu không cần.

## 10. Các lỗi thường gặp

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Dùng CSS.escape() cho property value | Hàm này dành cho CSS identifier component, không phải value tổng quát | Validate value theo kiểu/property; dùng CSSOM |
| Dùng CSS.escape() cho toàn bộ selector | Escape identifier không serialize toàn bộ selector grammar | Selector template cố định hoặc DOM API |
| Cho người dùng gửi property name tùy ý | Người gửi chọn được loại CSS property | Ánh xạ option qua allowlist sang property cố định |
| Cho người dùng gửi CSS value bất kỳ | Value grammar có thể chứa function/URL hoặc tác động ngoài dự kiến | Enum, numeric range hoặc parser/sanitizer CSS chuyên dụng |
| Ghép chuỗi thành style hoặc style attribute | Input có thể thay đổi declaration và cấu trúc CSS | CSSOM với property cố định; class allowlist |
| Chỉ dùng CSS.supports() | Cú pháp hợp lệ không đồng nghĩa được nghiệp vụ cho phép | Validation và allowlist theo property |
| Nghĩ CSS injection luôn là JavaScript XSS | Phân loại sai tác động và bỏ sót resource/UI risks | Đánh giá property, browser, CSP, DOM và sink cụ thể |
| Cho rằng CSS custom property là nơi chứa an toàn | Giá trị có thể được dùng lại trong property khác qua var() | Tên cố định, validate theo context tiêu thụ |

## 11. Kiểm thử và review CSS context

Kiểm thử phải bao phủ từng vị trí mà dữ liệu có thể đi vào CSS. Với property value, kiểm tra giá trị hợp lệ, sai kiểu, vượt miền, chuỗi dài và cú pháp có function không được phép. Với selector, kiểm tra identifier có dấu cách, dấu chấm, dấu hai chấm, ký tự Unicode và chuỗi rỗng; xác nhận dữ liệu chỉ ảnh hưởng component dự kiến. Với property name, kiểm tra giá trị không nằm trong allowlist và xác nhận ứng dụng từ chối trước khi gọi CSSOM.

Các bước review hữu ích:

1. Tìm các nơi tạo stylesheet bằng template literal, nối chuỗi, textContent của thẻ style hoặc setAttribute("style", ...).
2. Tìm querySelector()/querySelectorAll() nhận selector có thành phần từ request, database hoặc API.
3. Tìm style.setProperty() hoặc thao tác CSSOM có property name/value động; xác định nguồn và validation tương ứng.
4. Tìm các thuộc tính có thể nhận URL hoặc hàm CSS, custom property và rule có @import.
5. Xác nhận tên property và selector structure do ứng dụng kiểm soát; dữ liệu chỉ đi vào đúng component đã định nghĩa.
6. Kiểm tra CSP, nguồn stylesheet, origin phục vụ CSS và hành vi browser thực tế.

Ma trận kiểm thử:

| Context | Dữ liệu biên | Kết quả mong đợi |
|---|---|---|
| Property value màu | Màu trong allowlist, sai định dạng, chuỗi quá dài | Chỉ giá trị được phép được gán vào property cố định |
| Property value số | Số âm, số rất lớn, NaN, vô cực, chuỗi có đơn vị | Chỉ số hữu hạn trong miền được chấp nhận; đơn vị do ứng dụng thêm |
| Selector identifier | Ký tự đặc biệt, Unicode, khoảng trắng, chuỗi rỗng | DOM API hoặc CSS.escape dùng đúng component; không thay đổi selector template |
| Property name | Tên hợp lệ nhưng không được nghiệp vụ cho phép, tên không hợp lệ | Bị từ chối hoặc map về property được cho phép |
| URL/function trong value | Scheme/host không được phép hoặc function ngoài hợp đồng | Không tạo request tài nguyên ngoài chính sách |
| CSS custom property | Giá trị sau đó được dùng trong nhiều property | Validation theo nơi tiêu thụ; không có CSS tùy ý từ client |

Không chỉ kiểm tra chuỗi CSS được tạo ra. Hãy xác nhận computed style, phần tử thực sự được chọn, network request phát sinh và hành vi giao diện trong browser mục tiêu. Chạy kiểm thử với CSP enforcement và giữ regression test khi thay framework, trình duyệt hỗ trợ hoặc thư viện xử lý CSS.

## 12. Checklist review

- [ ] Đã xác định dữ liệu đi vào property value, selector hay property name.
- [ ] Property name do ứng dụng cố định hoặc ánh xạ qua allowlist.
- [ ] Property value được parse/validate theo kiểu và miền của property cụ thể.
- [ ] Không ghép dữ liệu không tin cậy vào stylesheet, selector hoàn chỉnh hoặc style attribute string.
- [ ] Selector template là cố định; nếu cần identifier động, dùng DOM API hoặc CSS.escape() đúng component.
- [ ] Không dùng CSS.escape() như encoder CSS tổng quát.
- [ ] Không dùng CSS.supports() làm kiểm soát bảo mật duy nhất.
- [ ] CSS function, URL và custom property được đánh giá theo tác động ở context tiêu thụ.
- [ ] CSSOM chỉ nhận property đã được cho phép và value đã validation.
- [ ] CSP và nguồn stylesheet được cấu hình phù hợp; CSS do người dùng tạo được cô lập.
- [ ] Có kiểm thử browser cho computed style, selector match và network side effects.
- [ ] Log không chứa raw CSS hoặc dữ liệu nhạy cảm không cần thiết.

## Kết luận

Property value, selector và property name là ba CSS context khác nhau. Property value quyết định giá trị của một thuộc tính; selector quyết định phần tử nào được chọn; property name quyết định thuộc tính nào được đặt. Mỗi vị trí có ngữ pháp và tác động riêng nên không thể dùng một hàm escape hoặc regex chung cho cả ba. Hãy giữ selector và property name trong code hoặc allowlist, validate property value theo kiểu và miền nghiệp vụ, dùng CSSOM với cấu trúc cố định và chỉ dùng CSS.escape() cho identifier component trong selector. Khi cần CSS do người dùng tạo, phải có parser và chính sách chuyên dụng cùng giới hạn tài nguyên. Cách tiếp cận này giữ dữ liệu ở dạng dữ liệu và giảm nguy cơ CSS injection, resource loading ngoài ý muốn và thay đổi giao diện ngoài quyền hạn.
