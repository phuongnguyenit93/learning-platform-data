# Không cho input quyết định CSS syntax

CSS quyết định cách trình duyệt trình bày nội dung: màu sắc, kích thước, vị trí, lớp hiển thị và cách tải một số tài nguyên. Khi ứng dụng ghép dữ liệu không tin cậy vào chuỗi CSS, dữ liệu có thể trở thành cú pháp CSS và thay đổi các khai báo hoặc quy tắc mà ứng dụng định tạo. Tác động có thể gồm che giấu cảnh báo, tạo lớp phủ giả, làm sai giao diện, kích hoạt tải tài nguyên ngoài ý muốn hoặc hỗ trợ một chuỗi tấn công lớn hơn.

Nguyên tắc thiết kế là không để input tự định nghĩa CSS syntax. Hãy nhận lựa chọn nghiệp vụ có miền rõ ràng như theme, màu trong danh sách, cỡ chữ trong khoảng cho phép hoặc trạng thái hiển thị; sau đó ánh xạ chúng sang class, design token hoặc thuộc tính CSS do ứng dụng kiểm soát. Nếu thực sự cần hỗ trợ nội dung CSS do người dùng tạo, phải parse bằng thư viện CSS chuyên dụng và chỉ cho phép một tập con nhỏ đã được đánh giá.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích CSS injection và phân biệt CSS syntax với dữ liệu được đặt trong một thuộc tính HTML.
- Nhận diện rủi ro khi nối input vào style attribute, thẻ style, stylesheet hoặc selector.
- Thiết kế allowlist cho property, value, unit và URL theo nhu cầu sản phẩm.
- Sử dụng class, design token và CSSOM API để truyền lựa chọn dữ liệu an toàn hơn.
- Hiểu giới hạn của HTML attribute encoding, CSS.escape, CSS.supports và Content Security Policy.
- Kiểm thử các trường hợp CSS escape, comment, url(), at-rule và input phá vỡ ranh giới khai báo.

## 1. CSS injection là gì?

CSS injection xảy ra khi dữ liệu do người dùng hoặc nguồn bên ngoài kiểm soát được đưa vào một vị trí mà CSS parser hiểu là cú pháp. Điều này thường xuất hiện khi ứng dụng:

- Ghép input vào thuộc tính style của phần tử.
- Chèn input vào phần tử style hoặc file stylesheet được tạo động.
- Dùng input để tạo selector hoặc tên property.
- Cho phép client gửi nguyên một đoạn CSS để tùy chỉnh giao diện.
- Đưa một giá trị vào CSS url() mà không kiểm tra nguồn tài nguyên.

CSS không giống JavaScript: một khai báo CSS thông thường không trực tiếp chạy mã JavaScript trong trình duyệt hiện đại. Tuy nhiên, CSS vẫn có thể thay đổi nội dung người dùng nhìn thấy, che giấu thành phần, tạo giao diện giả, ảnh hưởng luồng thao tác và tải tài nguyên từ URL. Trong một số cấu trúc DOM, stylesheet còn có thể được dùng để suy luận sự hiện diện của trạng thái hoặc thuộc tính qua các request tài nguyên; khả năng này phụ thuộc trình duyệt, DOM và chính sách tải tài nguyên.

Ví dụ, một ứng dụng muốn cho người dùng chọn màu chữ và ghép giá trị vào style:

~~~javascript
element.setAttribute("style", "color: " + userColor);
~~~

Nếu userColor chỉ là một mã màu hợp lệ đã được kiểm tra theo hợp đồng chặt chẽ, rủi ro thấp hơn. Nhưng nếu ứng dụng chấp nhận nguyên chuỗi tùy ý, dữ liệu có thể kết thúc khai báo color và thêm thuộc tính CSS khác. Một input có thể làm thay đổi vị trí, độ hiển thị hoặc tải tài nguyên của phần tử.

### CSS syntax khác HTML attribute syntax

Một thuộc tính style trong HTML đi qua ít nhất hai lớp phân tích:

1. HTML parser nhận diện ranh giới và giá trị của attribute.
2. CSS parser diễn giải nội dung attribute như một danh sách khai báo CSS.

HTML attribute encoding giúp dữ liệu không phá vỡ cú pháp HTML. Nó không giới hạn dữ liệu vào một property/value CSS an toàn. Ngược lại, một chuỗi hợp lệ theo CSS vẫn có thể chứa ký tự cần encode nếu đặt trong HTML attribute.

Vì vậy, phải xử lý đúng cả hai ngữ cảnh. Tốt nhất là không truyền đoạn CSS tùy ý từ input; hãy chuyển input thành một giá trị nghiệp vụ đã kiểm tra và dùng API phù hợp.

## 2. Những vị trí thường đưa input vào CSS

| Vị trí | Ví dụ | Rủi ro |
|---|---|---|
| style attribute | style="color: USER_VALUE" | Input có thể thoát khỏi khai báo dự kiến và thêm declaration |
| Phần tử style | <style> .card { color: USER_VALUE } </style> | Input có thể làm thay đổi declaration hoặc cấu trúc stylesheet |
| File CSS sinh động | Server tạo stylesheet từ profile/theme | Nội dung không tin cậy có thể trở thành CSS rule |
| Selector | querySelector(".item-" + USER_VALUE) | Input có thể thay đổi selector grammar hoặc chọn phần tử ngoài dự kiến |
| Property name | style.setProperty(USER_PROPERTY, value) | Input có thể chọn property mà ứng dụng không định cho phép |
| CSS URL | background-image: url(USER_VALUE) | Có thể tải tài nguyên ngoài dự kiến hoặc gửi thông tin tới host không mong muốn |

Đặc biệt chú ý các tính năng CSS có khả năng ảnh hưởng tới tài nguyên hoặc giao diện:

- url() có thể khiến trình duyệt yêu cầu hình ảnh, font hoặc tài nguyên khác.
- @import có thể tải thêm stylesheet.
- @font-face có thể tải font từ nguồn được chỉ định.
- Các property như position, inset, z-index, display và visibility có thể che phủ, di chuyển hoặc ẩn thành phần giao diện.
- Custom property như --theme-value có thể được dùng gián tiếp qua var() trong nhiều rule.

Một giao diện bị CSS điều khiển có thể làm người dùng nhấn vào nút giả, không nhìn thấy cảnh báo hoặc hiểu sai trạng thái. Không nên xem CSS injection là lỗi thẩm mỹ đơn thuần.

## 3. Không ghép input thành CSS declaration

### Ví dụ không an toàn

Giả sử endpoint cho phép người dùng nhập màu và server tạo style:

~~~javascript
const css = "color: " + request.body.color + ";";
element.setAttribute("style", css);
~~~

Nếu ứng dụng nhận chuỗi tùy ý, một giá trị có thể chứa nhiều declaration. HTML parser vẫn có thể xử lý attribute đúng, nhưng CSS parser sẽ đọc nội dung sau đó như cú pháp CSS.

Cách sửa không phải là thêm một regex từ chối vài dấu chấm phẩy hoặc dấu ngoặc. CSS có comment, escape, khoảng trắng và nhiều dạng token; một blacklist đơn giản dễ bỏ sót biểu diễn tương đương và có thể chặn nhầm giá trị hợp lệ.

### Không nhận nguyên đoạn CSS khi sản phẩm chỉ cần một lựa chọn

Nếu yêu cầu chỉ là chọn màu chữ, API nên nhận một giá trị như primary, secondary hoặc warning. Nếu yêu cầu là chọn kích thước, API nên nhận một số trong miền cụ thể. Không cần cho client gửi:

~~~css
color: ...;
position: ...;
background: ...;
@import ...;
~~~

Một hợp đồng API nhỏ hơn giúp server kiểm tra rõ ràng và giới hạn quyền điều khiển của client.

## 4. Ưu tiên class và design token

Với các lựa chọn giao diện phổ biến, hãy ánh xạ giá trị input sang class hoặc token đã định nghĩa trong ứng dụng.

### Theme qua allowlist

~~~javascript
const themeClasses = {
  light: "theme-light",
  dark: "theme-dark",
  highContrast: "theme-high-contrast"
};

const selectedTheme = request.body.theme;

if (!Object.hasOwn(themeClasses, selectedTheme)) {
  throw new Error("Unsupported theme");
}

element.classList.add(themeClasses[selectedTheme]);
~~~

CSS do ứng dụng kiểm soát:

~~~css
.theme-light {
  color: #202124;
  background-color: #ffffff;
}

.theme-dark {
  color: #f1f3f4;
  background-color: #202124;
}

.theme-high-contrast {
  color: #000000;
  background-color: #ffffff;
  outline: 2px solid currentColor;
}
~~~

Client chỉ chọn một mã theme đã công bố. Ứng dụng quyết định các declaration thực tế. Khi bổ sung theme, developer thay đổi stylesheet và allowlist cùng nhau.

Trong hệ thống đa tenant, có thể lưu lựa chọn theme theo tenant hoặc user. Khi render, server xác thực quyền thay đổi cấu hình rồi trả một enum đã được kiểm tra. Không cho phép tenant tự đưa stylesheet tùy ý vào origin ứng dụng chính.

### Design token thay cho CSS tùy ý

Nếu sản phẩm có bảng màu, khoảng cách hoặc typography, định nghĩa token:

~~~css
:root {
  --color-primary: #2457a7;
  --color-danger: #b42318;
  --space-small: 4px;
  --space-medium: 8px;
  --space-large: 16px;
}
~~~

API có thể nhận primary, danger, small, medium hoặc large. Server ánh xạ lựa chọn sang token. Giá trị CSS cuối cùng vẫn do stylesheet ứng dụng định nghĩa.

Cách này cũng giúp cập nhật giao diện nhất quán, hỗ trợ theme và kiểm tra accessibility mà không mở rộng grammar CSS cho client.

## 5. Nếu cần nhận một giá trị CSS đơn lẻ

Một số tính năng thực sự cần dữ liệu tùy chỉnh, chẳng hạn người dùng chọn màu thương hiệu hoặc cỡ chữ. Khi đó, hãy xác định một grammar rất hẹp cho từng trường.

### Màu sắc

Nếu sản phẩm chỉ hỗ trợ mã màu hex sáu chữ số, hợp đồng có thể yêu cầu đúng dạng #RRGGBB. Sau khi kiểm tra, có thể dùng giá trị đó làm CSS value:

~~~javascript
function parseBrandColor(value) {
  if (
    typeof value !== "string" ||
    value.length !== 7 ||
    !/^#[0-9a-fA-F]{6}$/.test(value)
  ) {
    throw new Error("Invalid color");
  }

  return value.toLowerCase();
}

const color = parseBrandColor(request.body.brandColor);
element.style.setProperty("--brand-color", color);
~~~

Ví dụ này cho phép đúng một grammar màu. Nếu sản phẩm cần alpha, RGB hoặc HSL, hãy mở rộng schema một cách tường minh và parse bằng thư viện màu phù hợp. Không nhận var(), url(), currentColor hoặc bất kỳ CSS function nào chỉ vì browser chấp nhận chúng.

CSS.supports("color", value) có thể kiểm tra browser có hỗ trợ cú pháp màu đó không. Nó không phải policy bảo mật: browser có thể hỗ trợ nhiều giá trị hơn sản phẩm muốn cho phép. Vẫn cần allowlist hoặc parser và giới hạn theo yêu cầu nghiệp vụ.

### Kích thước và đơn vị

Nếu cho người dùng chọn cỡ chữ, nhận số và giới hạn miền, sau đó tự gắn đơn vị cố định:

~~~javascript
function parseFontSize(value) {
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < 12 ||
    value > 32
  ) {
    throw new Error("Font size out of range");
  }

  return String(value) + "px";
}

element.style.setProperty("font-size", parseFontSize(request.body.fontSize));
~~~

Trong triển khai thực tế, nên parse số theo hợp đồng chặt chẽ, tránh chấp nhận chuỗi có hậu tố hoặc biểu diễn mơ hồ ngoài schema. Ứng dụng quyết định đơn vị px; client không được gửi tùy ý url(), calc(), var() hoặc đơn vị không nằm trong thiết kế.

### Property name phải do ứng dụng quyết định

Không nhận tên property từ request rồi gọi thẳng setProperty:

~~~javascript
// Không an toàn nếu cả hai giá trị do client kiểm soát
element.style.setProperty(request.body.property, request.body.value);
~~~

Nếu tính năng cần nhiều loại tùy chỉnh, ánh xạ field nghiệp vụ sang property cố định:

~~~javascript
const styleBindings = {
  textColor: {
    property: "--user-text-color",
    parse: parseBrandColor
  },
  fontSize: {
    property: "font-size",
    parse: parseFontSize
  }
};

const binding = styleBindings[request.body.setting];

if (!binding) {
  throw new Error("Unsupported style setting");
}

element.style.setProperty(
  binding.property,
  binding.parse(request.body.value)
);
~~~

Ở đây client chọn một setting đã định nghĩa; property và hàm parse do ứng dụng quản lý. Không cho phép client quyết định tên property hoặc gửi một declaration list.

## 6. Dùng CSSOM API đúng cách

CSS Object Model (CSSOM) cung cấp API thao tác style mà không cần ghép nguyên chuỗi stylesheet. Ví dụ:

~~~javascript
element.style.setProperty("color", validatedColor);
element.style.setProperty("font-size", validatedFontSize);
~~~

setProperty tách property và value thành tham số, giúp tránh một số lỗi nối chuỗi declaration. Tuy nhiên, API này vẫn parse CSS value. Nếu property hoặc value đến từ input tùy ý, CSS injection hoặc thay đổi giao diện ngoài ý muốn vẫn có thể xảy ra.

Các nguyên tắc:

- Property name nên là hằng số hoặc được ánh xạ từ allowlist.
- Value phải được parse và kiểm tra theo grammar riêng của property.
- Đơn vị và hàm CSS nên do ứng dụng quyết định.
- Không dùng style.cssText để gán nguyên một đoạn CSS từ client.
- Không dùng insertRule() với selector hoặc rule được ghép từ input.
- Nếu phải tạo selector động, dùng identifier đã kiểm tra và CSS.escape đúng vị trí.

### CSS.escape chỉ dành cho identifier

CSS.escape() giúp escape một chuỗi để dùng trong vị trí CSS identifier, ví dụ một ID khi xây selector:

~~~javascript
const selector = "#" + CSS.escape(userSuppliedElementId);
const target = document.querySelector(selector);
~~~

Nó không phải CSS value encoder tổng quát. Không dùng CSS.escape() để làm sạch màu, URL, declaration, property value hoặc cả stylesheet. Nó chỉ có ý nghĩa ở vị trí identifier trong CSS grammar.

Escape identifier chỉ bảo vệ cú pháp selector. Ứng dụng vẫn phải xác định phần tử đó thuộc phạm vi mà tính năng được phép thao tác; một ID hợp lệ về cú pháp không tự chứng minh quyền truy cập hay tính phù hợp của target.

Nếu có thể, tránh tạo selector từ input bằng cách tìm phần tử qua getElementById() hoặc giữ tham chiếu DOM đã biết.

## 7. CSS URL và tài nguyên bên ngoài

CSS có thể tải tài nguyên qua url(), ví dụ background image, font hoặc cursor. Nếu URL do người dùng quyết định, trình duyệt có thể gửi request tới host không mong muốn. Điều này có thể làm lộ địa chỉ IP, thời điểm truy cập, referrer hoặc thông tin gắn với request tùy chính sách trình duyệt và cấu hình mạng.

Không ghép URL thô vào CSS:

~~~javascript
element.style.setProperty(
  "background-image",
  "url(" + request.body.imageUrl + ")"
);
~~~

Cách tốt hơn là nhận một asset ID đã được server cấp, kiểm tra quyền và ánh xạ nó sang URL tài nguyên do ứng dụng kiểm soát:

~~~javascript
const asset = await loadAuthorizedAsset(request.body.assetId);

if (!asset || asset.status !== "available") {
  throw new Error("Asset is not available");
}

element.style.setProperty(
  "background-image",
  "url(" + asset.publicUrl + ")"
);
~~~

asset.publicUrl phải do server tạo từ storage key và origin được cấu hình, không lấy nguyên URL client gửi. Nếu sản phẩm cần URL ngoài, parse bằng URL parser và áp dụng allowlist scheme, host, port cùng chính sách redirect. Tránh cho phép scheme hoặc protocol ngoài nhu cầu.

CSS url() không phải là SSRF phía server trong mọi trường hợp; request thường do trình duyệt người dùng thực hiện. Tuy nhiên, nó vẫn có thể gây request ngoài ý muốn từ mạng của người dùng, tiết lộ metadata hoặc truy cập tài nguyên nội bộ mà browser có thể nhìn thấy. Nếu server tải asset hộ client, đó là một luồng khác và cần kiểm soát SSRF phía server riêng.

## 8. CSS parser, escape và giới hạn của regex

CSS có grammar phong phú. Token có thể được viết với chữ hoa/thường, escape, comment và khoảng trắng. Một bộ lọc tìm chuỗi url( hoặc dấu chấm phẩy có thể bỏ sót cách viết tương đương mà CSS parser vẫn hiểu.

Ví dụ, CSS identifier hỗ trợ escape ký tự. Một tên hàm có thể được biểu diễn bằng escape thay vì các chữ cái nguyên dạng. Comment và khoảng trắng cũng có thể xuất hiện ở những vị trí hợp lệ trong grammar. Vì vậy, kiểm tra bằng regex blacklist không phải là CSS sanitizer.

Nếu cần cho phép người dùng nhập một phần CSS:

1. Dùng parser CSS được duy trì và hỗ trợ grammar phù hợp với browser mục tiêu.
2. Parse thành syntax tree; không chỉ quét chuỗi thô.
3. Chỉ cho phép property đã định nghĩa trong allowlist.
4. Với mỗi property, xác định loại value và grammar riêng.
5. Từ chối at-rule như @import, @font-face hoặc rule không cần thiết cho tính năng.
6. Từ chối hoặc giới hạn url() và mọi hàm có thể tham chiếu tài nguyên.
7. Loại bỏ selector hoặc pseudo-class ngoài phạm vi, đặc biệt khi người dùng không cần điều khiển DOM selector.
8. Serialize lại từ syntax tree đã kiểm tra; không giữ nguyên raw input.
9. Chạy test trên browser và rà soát khi nâng cấp parser.

Sanitization CSS cần gắn với mục đích cụ thể. Một cấu hình cho phép người dùng chọn màu và căn lề không nên vô tình hỗ trợ toàn bộ stylesheet, animation, selector hoặc tải tài nguyên.

## 9. CSP và các lớp bảo vệ bổ sung

Content Security Policy có directive liên quan đến stylesheet như style-src, style-src-elem và style-src-attr trên các trình duyệt hỗ trợ. Policy có thể giới hạn nguồn stylesheet hoặc kiểm soát việc dùng inline style. Điều này giúp giảm bề mặt tấn công, nhưng không thay thế validation CSS value.

Một số điểm cần nhớ:

- style-src kiểm soát nguồn stylesheet và hành vi inline theo chính sách được cấu hình.
- Nonce/hash thường áp dụng cho phần tử style/script theo cơ chế hỗ trợ; không nên giả định nonce làm cho mọi style attribute động trở nên an toàn.
- style-src-attr có thể kiểm soát style attribute riêng ở browser hỗ trợ.
- CSP không xác nhận một giá trị color, background hoặc url() có phù hợp với nghiệp vụ không.
- CSS injection có thể vẫn làm hỏng giao diện trong phạm vi stylesheet được phép tải.

Kết hợp CSP với class/token, allowlist property/value, URL policy và DOM API. Đừng bật quyền inline rộng chỉ để tiện ghép style từ dữ liệu người dùng.

## 10. Ví dụ thiết kế một tính năng tùy chỉnh giao diện

Giả sử người dùng được phép chọn theme, màu nhấn và cỡ chữ. API nên nhận cấu trúc dữ liệu hẹp:

~~~json
{
  "theme": "dark",
  "accentColor": "#2457A7",
  "fontSize": 16
}
~~~

Server kiểm tra:

- theme thuộc enum light, dark hoặc highContrast.
- accentColor khớp grammar màu đã công bố.
- fontSize là số hữu hạn trong khoảng cho phép.
- Actor có quyền thay đổi cấu hình tương ứng.

Sau đó server lưu dữ liệu nghiệp vụ và trả về giá trị đã kiểm tra. Client ánh xạ theme sang class cố định, đặt màu vào custom property qua CSSOM và đặt cỡ chữ với đơn vị do ứng dụng quyết định:

~~~javascript
const themeClass = themeClasses[settings.theme];

if (!themeClass) {
  throw new Error("Unsupported theme");
}

root.classList.remove(
  "theme-light",
  "theme-dark",
  "theme-high-contrast"
);
root.classList.add(themeClass);

root.style.setProperty(
  "--accent-color",
  parseBrandColor(settings.accentColor)
);

root.style.setProperty(
  "font-size",
  parseFontSize(settings.fontSize)
);
~~~

Trong code thực tế, parseBrandColor và parseFontSize phải được thực thi trên giá trị đã nhận từ API và có cùng hợp đồng validation phía server. Không dựa vào client để bảo vệ dữ liệu lưu trữ; server phải validate lại mọi request.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Ghép input vào style attribute | Dữ liệu có thể thêm declaration hoặc làm thay đổi CSS grammar | Dùng class/token hoặc property/value đã kiểm tra |
| HTML-escape rồi coi CSS đã an toàn | HTML encoding chỉ bảo vệ lớp HTML, không giới hạn CSS syntax | Kiểm tra CSS grammar riêng và encode HTML đúng vị trí |
| Dùng regex chặn url( hoặc ; | CSS escape, comment và tokenization có thể né blacklist | Dùng allowlist hoặc parser CSS |
| Cho client gửi property name | Client có thể điều khiển nhiều CSS capability ngoài dự kiến | Property do server định nghĩa và ánh xạ |
| Cho client gửi nguyên stylesheet | Mở rộng quyền điều khiển selector, at-rule và resource loading | Nhận schema giao diện có miền nhỏ |
| Dùng CSS.escape cho mọi CSS value | API chỉ escape identifier, không escape URL hay declaration | Dùng đúng API theo grammar |
| Tin CSS.supports() là policy | Browser hỗ trợ nhiều cú pháp hơn sản phẩm muốn cho phép | Kiểm tra allowlist và miền nghiệp vụ |
| Nhúng URL tùy ý vào url() | Có thể tạo request ngoài dự kiến và rò rỉ metadata | Dùng asset ID hoặc URL allowlist |
| Dùng CSP thay validation | CSP không quyết định value CSS nào được phép | Kết hợp CSP với schema và allowlist |
| Cho input điều khiển position, z-index, display | Có thể che giấu hoặc giả mạo thành phần giao diện | Chỉ cho phép token/giá trị cần thiết |

## 12. Checklist thiết kế và code review

- [ ] API nhận lựa chọn giao diện có schema nhỏ, không nhận nguyên CSS nếu tính năng không cần.
- [ ] Theme, class và design token được ánh xạ từ enum/allowlist do ứng dụng định nghĩa.
- [ ] Property name là hằng số hoặc được chọn từ mapping cố định.
- [ ] Value được parse theo grammar riêng của property và có giới hạn miền/đơn vị.
- [ ] Không ghép input vào style attribute, style element, stylesheet hoặc cssText.
- [ ] CSSOM setProperty() chỉ nhận property và value đã được kiểm tra.
- [ ] CSS.escape() chỉ dùng cho CSS identifier; không dùng như CSS value sanitizer.
- [ ] CSS.supports() không được dùng thay allowlist hoặc policy.
- [ ] URL trong CSS được tạo từ asset ID hoặc được kiểm tra scheme/host/port theo policy.
- [ ] CSS parser/sanitizer chuyên dụng được dùng nếu thật sự hỗ trợ CSS do người dùng tạo.
- [ ] At-rule, selector, url() và resource loading bị giới hạn theo tính năng.
- [ ] CSP giới hạn stylesheet và inline style như lớp phòng thủ bổ sung.
- [ ] Có test cho comment, escape, chữ hoa/thường, khoảng trắng, url(), at-rule và declaration injection.
- [ ] Giao diện kiểm thử xác nhận input không thể ẩn cảnh báo, phủ nút hoặc tải tài nguyên ngoài dự kiến.
- [ ] Server validate lại dữ liệu, kiểm tra quyền thay đổi cấu hình và không tin client.

## Kết luận

Không cho input quyết định CSS syntax giúp giới hạn quyền điều khiển giao diện và ngăn dữ liệu trở thành declaration, selector hoặc URL tùy ý. Ưu tiên class, design token và enum; với giá trị tùy chỉnh, parse theo grammar hẹp, giới hạn property/value/unit và dùng CSSOM API. Nếu sản phẩm cần CSS do người dùng tạo, dùng parser chuyên dụng cùng allowlist theo syntax tree. HTML encoding, CSS.escape, CSS.supports và CSP đều có vai trò riêng, nhưng không thay thế schema validation, authorization và kiểm soát tại CSS sink.
