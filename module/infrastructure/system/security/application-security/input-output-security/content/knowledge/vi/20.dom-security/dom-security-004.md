# Giữ tên attribute và handler cố định

DOM API cho phép ứng dụng tạo phần tử, đặt attribute và đăng ký event handler sau khi trang đã tải. Dữ liệu không tin cậy có thể được dùng làm giá trị hiển thị hoặc lựa chọn nghiệp vụ, nhưng không nên quyết định tên attribute, loại event hay đoạn mã handler. Tên attribute xác định cách trình duyệt diễn giải giá trị: một giá trị có thể là văn bản, URL, CSS, nội dung tài liệu lồng hoặc mã sự kiện. Nếu tên do client kiểm soát, dữ liệu có thể bị chuyển sang một sink có quyền năng khác với ý định của ứng dụng.

Giữ tên attribute và handler cố định nghĩa là mã ứng dụng quyết định cấu trúc DOM và hành vi; input chỉ cung cấp dữ liệu đã được kiểm tra cho những vị trí cụ thể. Dùng textContent, thuộc tính DOM có kiểu, classList, URL parser và addEventListener với callback tĩnh. Khi người dùng được chọn một hành động, ánh xạ lựa chọn đó qua allowlist tới hàm đã định nghĩa sẵn; không diễn giải chuỗi người dùng gửi thành tên attribute hoặc mã JavaScript.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích vì sao tên attribute và event handler là một phần của cấu trúc và hành vi DOM.
- Nhận diện rủi ro khi tạo tên attribute từ input hoặc gán handler bằng chuỗi.
- Phân biệt attribute chứa văn bản, URL, CSS, HTML lồng và event handler.
- Dùng DOM API với tên thuộc tính cố định và kiểm tra giá trị theo đúng sink.
- Đăng ký event bằng addEventListener và ánh xạ action qua allowlist.
- Tránh DOM clobbering do id/name và tránh mass assignment từ metadata không tin cậy.
- Kiểm thử để xác nhận input không thể tạo attribute mới, thay handler hoặc mở rộng hành vi phần tử.

## 1. Tên attribute quyết định cách trình duyệt hiểu giá trị

Một phần tử HTML có thể có nhiều attribute:

~~~html
<a href="/help" title="Trợ giúp" class="link">Mở trợ giúp</a>
~~~

Các tên attribute không chỉ là nhãn. Chúng xác định ngữ nghĩa của giá trị:

| Nhóm attribute | Ví dụ | Cách trình duyệt sử dụng |
|---|---|---|
| Văn bản/thông tin | title, alt, aria-label | Cung cấp nội dung hoặc thông tin trợ năng |
| URL/tài nguyên | href, src, action, formaction | Điều hướng, tải tài nguyên hoặc gửi form |
| CSS | style, class | Áp dụng khai báo hoặc lựa chọn rule CSS |
| Event handler | onclick, onerror, onload | Đăng ký mã xử lý sự kiện theo cơ chế inline |
| Nội dung HTML lồng | srcdoc | Tạo tài liệu HTML bên trong iframe |
| Định danh/liên kết | id, name, for | Liên kết phần tử, form control và API DOM |

Cùng một chuỗi giá trị có thể có tác động rất khác nhau tùy tên attribute. Ví dụ, một chuỗi được dùng làm title chủ yếu được trình bày như thông tin; nếu được đặt vào href, nó trở thành đích điều hướng; nếu đặt vào style, nó được CSS parser diễn giải; nếu đặt vào attribute on..., nó có thể trở thành mã handler.

Vì vậy, không để input quyết định tên attribute:

~~~javascript
// Không an toàn: cả tên attribute và giá trị đều do dữ liệu quyết định
element.setAttribute(request.attributeName, request.attributeValue);
~~~

Một allowlist giá trị đơn thuần không đủ nếu tên attribute vẫn do client chọn. Kẻ gửi có thể chọn một attribute có ngữ nghĩa khác với tính năng ban đầu.

## 2. Giữ tên attribute cố định trong mã

Nếu tính năng cần hiển thị nhãn người dùng, hãy tạo phần tử và gán nội dung bằng API có semantics văn bản:

~~~javascript
const label = document.createElement("span");
label.setAttribute("class", "profile-label");
label.textContent = profile.displayName;
container.appendChild(label);
~~~

Trong ví dụ này:

- Phần tử span do ứng dụng chọn.
- Tên attribute class là hằng số trong mã.
- Giá trị class là token do ứng dụng kiểm soát.
- displayName được gán như văn bản, không được parse thành HTML.

Không tạo template bằng cách ghép tên attribute:

~~~javascript
// Không an toàn: input có thể chọn một attribute có ngữ nghĩa khác
const markup =
  '<div ' + request.attributeName + '="' + request.value + '"></div>';
container.innerHTML = markup;
~~~

Ngay cả khi template engine tự escape giá trị attribute, việc escape tên attribute không phải lúc nào cũng được hỗ trợ hoặc có cùng quy tắc. Tên attribute nên được viết cố định trong template hoặc mã nguồn; chỉ giá trị được truyền qua API phù hợp.

### Nếu cần nhiều loại hiển thị

Đừng để client gửi tên attribute. Hãy nhận một lựa chọn nghiệp vụ như description, statusLabel hoặc externalLink, sau đó ánh xạ sang cấu trúc do ứng dụng định nghĩa:

~~~javascript
const renderers = new Map([
  ["description", renderDescription],
  ["statusLabel", renderStatusLabel],
  ["externalLink", renderExternalLink]
]);

const renderer = renderers.get(request.displayMode);

if (!renderer) {
  throw new Error("Unsupported display mode");
}

renderer(container, validatedData);
~~~

Mỗi renderer quyết định phần tử, attribute và sink cụ thể. displayMode chỉ chọn một trong các renderer đã được công bố; nó không thể tạo tên attribute hoặc mã mới.

## 3. Event handler phải là callback cố định

HTML có các event handler attribute như onclick, onchange, onerror và onload. Giá trị của những attribute này được xử lý như mã JavaScript inline. Không đưa dữ liệu do người dùng kiểm soát vào tên hoặc nội dung handler.

Tránh các mẫu sau:

~~~javascript
// Không an toàn: tên event và handler được tạo từ input
element.setAttribute(request.eventName, request.handlerSource);

// Không an toàn: ghép tên property on* từ input
element["on" + request.eventName] = new Function(request.handlerSource);
~~~

Các mẫu trên biến dữ liệu thành một phần của cơ chế thực thi. Không dùng eval, Function, setTimeout hoặc setInterval với chuỗi input để thay thế callback.

### Dùng addEventListener với hàm đã định nghĩa

Đăng ký event type và callback trong mã ứng dụng:

~~~javascript
const saveButton = document.querySelector("#save-profile");

saveButton.addEventListener("click", handleSaveClick);

function handleSaveClick(event) {
  const button = event.currentTarget;
  submitProfileUpdate(button.dataset.profileId);
}
~~~

click và handleSaveClick do ứng dụng định nghĩa. Dữ liệu profileId chỉ là tham số; hàm xử lý phải kiểm tra định dạng và server phải kiểm tra quyền trên hồ sơ trước khi cập nhật.

Không đặt chuỗi handler trong attribute và không tải mã handler từ response do client có thể sửa. addEventListener tách callback khỏi dữ liệu, giúp code review xác định rõ hành vi nào được đăng ký.

### Event delegation vẫn cần handler cố định

Với danh sách có nhiều nút được tạo động, có thể đăng ký một listener ở phần tử cha. Dữ liệu data-action chỉ chọn một hành động trong map cố định:

~~~javascript
const actionHandlers = new Map([
  ["open-details", handleOpenDetails],
  ["dismiss", handleDismiss]
]);

list.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) {
    return;
  }

  const button = event.target.closest("button[data-action]");

  if (!button || !list.contains(button)) {
    return;
  }

  const handler = actionHandlers.get(button.dataset.action);

  if (!handler) {
    return;
  }

  handler(button);
});
~~~

Ở đây event type là click; callback listener được viết cố định; data-action chỉ được tra trong Map. Một giá trị không có trong map sẽ không được thực thi. Không thay map bằng lookup tùy tiện trên object prototype hoặc bằng cách gọi hàm theo tên chuỗi.

Nếu handler thực hiện hành động có tác động tới dữ liệu, API phía server vẫn phải xác thực actor, kiểm tra authorization, xác nhận trạng thái tài nguyên và giới hạn field được phép thay đổi. Một data-action hợp lệ trên giao diện không phải bằng chứng người dùng có quyền thực hiện hành động đó.

## 4. Giá trị vẫn phải được kiểm soát theo từng attribute

Tên attribute cố định ngăn input chọn một sink khác, nhưng không tự làm mọi giá trị an toàn. Giá trị cần được validate, canonicalize hoặc encode theo ngữ nghĩa của attribute.

| Attribute/sink | Cách xử lý |
|---|---|
| Nội dung văn bản | Ưu tiên textContent hoặc createTextNode |
| title, alt, aria-label | Gán qua DOM API; kiểm tra độ dài và loại bỏ control character nếu hợp đồng yêu cầu |
| href, src, action, formaction | Parse URL, kiểm tra scheme/host/origin và policy tài nguyên trước khi gán |
| class | Dùng classList.add/remove/toggle với token allowlist |
| style | Ưu tiên class/design token; nếu cần giá trị động, kiểm tra property và grammar value riêng |
| id, name | Dùng tên do ứng dụng tạo hoặc validate theo schema; tránh xung đột và DOM clobbering |
| srcdoc | Không gán HTML không tin cậy; nếu cần nội dung tài liệu, phải có sandbox và quy trình sanitize riêng |
| on... | Không tạo từ input; dùng addEventListener với callback cố định |

### URL attribute

Một giá trị URL có thể hợp lệ về cú pháp nhưng không được phép về policy. Trước khi gán href hoặc src, parse bằng URL API và kiểm tra scheme cùng đích:

~~~javascript
function setHelpLink(anchor, inputUrl) {
  const target = new URL(inputUrl, window.location.origin);

  if (
    target.protocol !== "https:" ||
    target.origin !== window.location.origin ||
    target.username !== "" ||
    target.password !== ""
  ) {
    throw new Error("URL is not allowed");
  }

  anchor.setAttribute("href", target.href);
}
~~~

Ví dụ này chỉ cho phép HTTPS cùng origin. Nếu tính năng cần host ngoài, dùng allowlist origin rõ ràng. Đối với src, cân nhắc loại tài nguyên, CSP và chính sách tải. Không cho client chọn href hay src chỉ bằng cách gửi tên attribute.

### Class và CSS

Dùng class token cố định:

~~~javascript
const statusClasses = new Map([
  ["pending", "status-pending"],
  ["approved", "status-approved"],
  ["rejected", "status-rejected"]
]);

const className = statusClasses.get(validatedStatus);

if (!className) {
  throw new Error("Unsupported status");
}

statusElement.classList.add(className);
~~~

Không nối chuỗi class tùy ý hoặc dùng input làm CSS declaration. Nếu phải đặt CSS custom property, property name nên cố định và value phải qua parser/allowlist dành cho đúng loại giá trị.

### Boolean attribute

Các boolean attribute như disabled, checked, selected, required và multiple thường được quyết định bởi sự hiện diện của attribute, không phải chuỗi "true" hoặc "false".

Ví dụ:

~~~javascript
input.setAttribute("disabled", "false");
~~~

Phần tử vẫn bị disabled vì attribute đang tồn tại. Hãy dùng thuộc tính boolean hoặc toggleAttribute với boolean đã validate:

~~~javascript
input.disabled = isDisabled === true;
submitButton.toggleAttribute("disabled", !canSubmit);
~~~

Không chuyển chuỗi "false" thành true chỉ vì nó không rỗng. Schema phải yêu cầu boolean thực tế hoặc chuyển đổi theo hợp đồng rõ ràng.

## 5. Không để dữ liệu điều khiển id và name tùy tiện

Attribute id và name có thể ảnh hưởng tới việc tìm phần tử, liên kết form control và một số cơ chế truy cập phần tử theo tên. DOM clobbering xảy ra khi phần tử do attacker kiểm soát tên hoặc ID trùng với thuộc tính/biến mà code ứng dụng kỳ vọng, làm thay đổi kết quả tra cứu hoặc tham chiếu.

Ví dụ, code dùng truy cập theo tên toàn cục hoặc dựa vào named property có thể vô tình nhận một phần tử DOM thay cho đối tượng mà tác giả mong đợi. Cách phòng tránh:

- Tạo id theo quy tắc do ứng dụng quản lý, tránh dùng tên nhạy cảm hoặc trùng với API/biến nội bộ.
- Không dùng window.someName hoặc named property của document làm cách lấy phần tử.
- Dùng getElementById, querySelector với selector cố định hoặc giữ tham chiếu DOM trực tiếp.
- Nếu ID được tạo từ dữ liệu, kiểm tra uniqueness và dùng CSS.escape khi đặt vào vị trí CSS identifier.
- Không cho dữ liệu client quyết định name của control nếu tên đó ảnh hưởng tới binding hoặc mass assignment ở server.

Ngay cả khi id và name được kiểm tra cú pháp, server vẫn phải xác thực các field form và không tự động map toàn bộ request vào model.

## 6. Attribute name trong template và cấu hình

Một số hệ thống xây giao diện từ metadata, JSON form schema hoặc cấu hình CMS. Nếu metadata có trường attribute, event, handler hoặc property, không được render trực tiếp thành tên attribute hoặc mã xử lý.

### Mẫu cấu hình không an toàn

~~~json
{
  "attributeName": "USER_CONTROLLED_NAME",
  "attributeValue": "USER_CONTROLLED_VALUE",
  "handler": "USER_CONTROLLED_CODE"
}
~~~

Không dùng object này để tạo HTML attribute hoặc biên dịch handler. Việc dữ liệu đến từ database, CMS hoặc config service không làm nó đáng tin; dữ liệu có thể đã được nhập bởi người dùng hoặc tài khoản có quyền thấp.

### Dùng schema giao diện có giới hạn

Một schema an toàn hơn chỉ mô tả ý định nghiệp vụ:

~~~json
{
  "component": "statusLabel",
  "status": "approved",
  "label": "Đã duyệt"
}
~~~

Ứng dụng có component statusLabel cố định, map approved sang class được định nghĩa sẵn và hiển thị label bằng text node. Schema không chứa tên attribute, mã handler, selector tùy ý hoặc raw HTML.

Nếu cần hỗ trợ nhiều component, dùng registry tĩnh:

~~~javascript
const componentRegistry = new Map([
  ["statusLabel", renderStatusLabel],
  ["helpLink", renderHelpLink],
  ["actionButton", renderActionButton]
]);
~~~

Registry phải được xây dựng từ mã được review. Không nạp module hoặc function theo tên do request gửi. Khi cấu hình được lưu ở server, validate schema lúc ghi và kiểm tra lại khi đọc để xử lý dữ liệu cũ hoặc bị thay đổi.

## 7. Dùng DOM API thay vì nối chuỗi HTML

Tạo phần tử bằng createElement, đặt giá trị qua property hoặc method phù hợp và thêm vào DOM bằng append/appendChild:

~~~javascript
const button = document.createElement("button");
button.type = "button";
button.classList.add("action-button");
button.textContent = "Xem chi tiết";
button.addEventListener("click", handleOpenDetails);

container.append(button);
~~~

Mẫu này giữ tên attribute và event handler trong mã ứng dụng. Nội dung hiển thị là text. Không cần ghép HTML string hoặc dùng innerHTML.

Khi cần nhiều phần tử, có thể dùng template tĩnh trong tài liệu rồi clone nội dung và điền từng field bằng API DOM. Template vẫn phải được viết với cấu trúc cố định; không chèn tên attribute hoặc handler từ input vào template string.

### Không dùng innerHTML cho dữ liệu văn bản

innerHTML yêu cầu trình duyệt parse chuỗi thành markup. Nếu dữ liệu người dùng được nối vào chuỗi đó, nó có thể tạo phần tử và attribute mới, bao gồm các sink có hành vi đặc biệt. Dùng textContent cho nội dung văn bản. Nếu sản phẩm cần rich HTML, dùng sanitizer allowlist được duy trì và kiểm soát mọi attribute, URL scheme, namespace và điểm sử dụng.

Sanitizer HTML không phải lý do để cho client tự quyết định handler hoặc attribute name trong code ứng dụng. Cần tách cấu trúc được phép khỏi dữ liệu và giới hạn output theo đúng tính năng.

## 8. Phân biệt tên event với dữ liệu sự kiện

Event type như click, change hoặc submit là một phần của cấu trúc ứng dụng. Không lấy event type từ request rồi đăng ký tùy ý. Nếu giao diện cần nhiều loại event, đăng ký từng event cần thiết bằng mã cố định hoặc dùng event delegation với một listener cố định.

Dữ liệu đi kèm event có thể đến từ dataset, form value hoặc API. Dữ liệu đó cần validation:

~~~javascript
function handleActionClick(event) {
  const button = event.target.closest("button[data-action]");

  if (!button) {
    return;
  }

  const action = button.dataset.action;

  if (action === "open-details") {
    openDetailsForValidatedId(button.dataset.recordId);
    return;
  }

  if (action === "dismiss") {
    dismissNotice(button.dataset.noticeId);
    return;
  }
}
~~~

Trong code thực tế, nên dùng Map hoặc switch trên enum đã kiểm tra để giữ tập action rõ ràng. recordId và noticeId vẫn phải được parse; server kiểm tra authorization. Không gọi window[action], object[action] hoặc eval(action) để thực thi hàm theo tên do dữ liệu cung cấp.

### Handler không phải cơ chế phân quyền

Một nút chỉ hiển thị cho admin hoặc có data-action="delete" không chứng minh actor là admin hoặc được phép xóa. Client có thể sửa DOM và tự gửi request. Endpoint phải xác thực phiên, kiểm tra role/policy và quyền trên đúng tài nguyên. Với thao tác phá hủy hoặc tài chính, có thể yêu cầu xác nhận lại danh tính hoặc step-up authentication.

## 9. Các attribute cần review đặc biệt

| Attribute | Lý do nhạy cảm | Hướng xử lý |
|---|---|---|
| on* | Có thể là inline event handler | Không tạo động; dùng callback cố định |
| href, src, action, formaction | Điều hướng, tải tài nguyên hoặc gửi dữ liệu | Parse URL, kiểm tra scheme/origin/host và policy |
| srcdoc | Diễn giải giá trị thành tài liệu HTML lồng | Tránh dữ liệu không tin cậy; sandbox và sanitize riêng nếu bắt buộc |
| style | Giá trị được CSS parser diễn giải | Dùng class/token hoặc property/value allowlist |
| srcset | Chứa nhiều URL và descriptor theo grammar riêng | Dùng API/serializer phù hợp; không nối chuỗi tùy ý |
| id, name | Có thể ảnh hưởng tới DOM lookup, form binding và clobbering | Tên do ứng dụng quản lý, uniqueness và truy cập DOM tường minh |
| form, formaction, target | Có thể thay đổi form đích hoặc nơi điều hướng | Giá trị cố định hoặc enum allowlist |
| data-* | Thường là dữ liệu, nhưng có thể được code khác dùng làm action/config | Tên cố định; value validate trước khi dùng |

Danh sách này không đầy đủ. Khi thêm attribute mới, tra cứu semantics của HTML/SVG và xác định sink mà trình duyệt hoặc framework sẽ sử dụng. Không giả định mọi attribute đều là văn bản vô hại.

## 10. CSP, Trusted Types và sanitizer

Content Security Policy có thể chặn hoặc hạn chế inline script và nguồn script. Điều này làm giảm một số đường thực thi khi code vô tình tạo handler inline, nhưng không nên dùng CSP để cho phép tên attribute do input quyết định. Mục tiêu vẫn là không tạo attribute on* và không đưa mã vào DOM.

Trusted Types trên browser hỗ trợ có thể kiểm soát một số sink nhận HTML/script bằng cách yêu cầu giá trị đi qua policy. Trusted Types không xác nhận tên attribute hoặc hành động nghiệp vụ; nó bổ sung kiểm soát tại các sink như HTML injection.

Sanitizer HTML phù hợp khi sản phẩm cần rich text, nhưng phải được cấu hình theo allowlist tag/attribute và URL scheme. Không giữ event handler attribute trong nội dung được phép. Khi sanitizer thay đổi hoặc nâng cấp, chạy lại bộ test và review các sink.

Các biện pháp này là defense in depth. Tên attribute và callback vẫn phải được cố định trong code, còn giá trị vẫn cần validation/encoding theo ngữ cảnh.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| setAttribute(input.name, input.value) | Input có thể chọn URL, CSS, event handler hoặc attribute khác | Tên attribute cố định; ánh xạ qua allowlist |
| Ghép on với event name từ input | Có thể tạo handler ngoài ý muốn | Event type cố định và addEventListener |
| Gán chuỗi vào onclick | Trình duyệt có thể diễn giải giá trị như mã inline | Callback tĩnh, không dùng chuỗi mã |
| Dùng new Function hoặc eval cho handler | Biến dữ liệu thành mã thực thi | Map lựa chọn sang hàm đã định nghĩa |
| Tin data-action là quyền thực hiện | Người dùng có thể sửa DOM và gọi API trực tiếp | Server authorization theo actor/action/resource |
| HTML-escape rồi cho phép tên attribute tùy ý | Tên attribute là cấu trúc, không phải giá trị văn bản | Viết tên trong template/code cố định |
| Dùng innerHTML cho label | Chuỗi văn bản trở thành markup | textContent hoặc sanitizer rich text |
| Gán chuỗi "false" cho boolean attribute | Attribute vẫn tồn tại và có thể bật tính năng | Dùng boolean DOM property hoặc toggleAttribute |
| Cho input điều khiển id/name | Có thể gây DOM clobbering hoặc nhầm form binding | Tạo tên có kiểm soát và truy cập DOM tường minh |
| Cho metadata CMS quyết định handler | Dữ liệu lưu trữ vẫn có thể không tin cậy | Component registry tĩnh và schema giới hạn |

## 12. Checklist thiết kế và code review

- [ ] Tên attribute được viết cố định trong template hoặc mã nguồn.
- [ ] Không dùng input để gọi setAttribute với tên tùy ý.
- [ ] Không tạo tên on* từ dữ liệu hoặc gán handler bằng chuỗi.
- [ ] Event type và callback được đăng ký tường minh bằng addEventListener.
- [ ] Lựa chọn action chỉ ánh xạ qua Map/enum allowlist tới hàm đã định nghĩa.
- [ ] Dữ liệu data-* chỉ mang giá trị; tên field cố định và giá trị được validate trước khi sử dụng.
- [ ] Nội dung văn bản dùng textContent/text node.
- [ ] URL attribute được parse và kiểm tra scheme, host/origin theo policy.
- [ ] CSS dùng class/design token hoặc property/value allowlist.
- [ ] Boolean attribute được điều khiển bằng boolean thật, không bằng chuỗi "true"/"false".
- [ ] srcdoc, innerHTML, style, srcset và các sink nhạy cảm được review riêng.
- [ ] id/name được quản lý để tránh trùng và DOM clobbering.
- [ ] Không dùng eval, Function hoặc lookup hàm theo tên input.
- [ ] Server vẫn kiểm tra authentication, authorization, tenant và field được phép.
- [ ] Có test đảm bảo input không thể tạo attribute mới, inline handler hoặc hành vi điều hướng ngoài policy.

## Kết luận

Giữ tên attribute và handler cố định giúp ứng dụng kiểm soát cấu trúc DOM và những hành vi mà trình duyệt được phép thực hiện. Tên attribute, event type và callback phải đến từ template hoặc mã nguồn đã review; input chỉ được cung cấp giá trị cho sink đã chọn và phải qua kiểm tra theo ngữ nghĩa của sink đó. Dùng DOM API, textContent, classList, URL parser và addEventListener; ánh xạ lựa chọn người dùng qua allowlist; kiểm tra authorization ở server. Không để dữ liệu biến thành tên attribute, handler hoặc mã thực thi.
