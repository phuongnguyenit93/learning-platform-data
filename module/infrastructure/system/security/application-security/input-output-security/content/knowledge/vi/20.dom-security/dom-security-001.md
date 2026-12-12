# Nguồn DOM như URL, storage và message

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **DOM security**. Nội dung tập trung vào các nguồn dữ liệu phía trình duyệt thường được đưa trực tiếp vào logic giao diện: URL, browser storage và message giữa các cửa sổ hoặc thành phần. Những nguồn này có thể chứa dữ liệu do người dùng, trang khác, service bên ngoài hoặc phiên chạy trước để lại. Khi dữ liệu đi tới DOM sink, template hoặc API điều hướng mà không được xử lý đúng ngữ cảnh, ứng dụng có thể gặp DOM-based XSS, open redirect, sai lệch trạng thái hoặc rò rỉ dữ liệu.

Điểm cần nhớ là dữ liệu đọc được từ browser API không tự động đáng tin cậy. URL được browser parse, localStorage nằm cùng origin, và message đến từ một cửa sổ khác đều có thể chứa nội dung do tác nhân không tin cậy kiểm soát. Hãy theo dõi luồng **source → transformation → validation → sink**, kiểm tra nguồn và cấu trúc dữ liệu, sau đó sử dụng API phù hợp với ngữ cảnh đích.

## 1. DOM source là gì?

DOM source là điểm mà JavaScript có thể đọc dữ liệu từ môi trường trình duyệt hoặc từ bên ngoài ứng dụng. Giá trị đó có thể được đưa vào một biến, object hoặc state rồi tiếp tục truyền qua nhiều hàm. Một source không nhất thiết là lỗ hổng; rủi ro xuất hiện khi dữ liệu không tin cậy được diễn giải sai ở bước sau.

Các nhóm source phổ biến:

| Nhóm | Ví dụ | Đặc điểm |
|---|---|---|
| URL và navigation state | `location.search`, `location.hash`, `location.pathname`, `document.referrer`, `history.state` | Có thể chịu ảnh hưởng từ liên kết, điều hướng hoặc trang trước. |
| Browser storage | `localStorage`, `sessionStorage`, `IndexedDB` | Dữ liệu tồn tại qua lần tải trang hoặc phiên; có thể cũ, bị sửa hoặc do mã cùng origin ghi. |
| Cross-window messaging | `window.postMessage` và sự kiện `message` | Dữ liệu đến từ cửa sổ, iframe hoặc ứng dụng khác. |
| Channel messaging | `BroadcastChannel`, `MessagePort`, worker messages | Dữ liệu đi qua một kênh; cần kiểm tra giao thức và bên gửi dự kiến. |
| Network-backed client state | WebSocket, Server-Sent Events, API response | Dữ liệu do server hoặc hệ thống bên ngoài cung cấp; vẫn cần kiểm tra schema và quyền. |

DOM source thường được gọi là dữ liệu có nguồn gốc không tin cậy hoặc *tainted data*. Không nên chỉ gắn nhãn một lần ở điểm nhận rồi giả định mọi hàm sau đều giữ được nhãn đó. Một transformation có thể ghép chuỗi, giải mã, parse, chuẩn hóa hoặc đổi kiểu; cần biết dữ liệu thực tế ở mỗi bước trước khi sử dụng.

## 2. Source, transformation và sink

Một DOM-based XSS thường hình thành khi dữ liệu từ source được chuyển tới sink có khả năng diễn giải nội dung thành markup hoặc mã. Luồng dữ liệu có thể đi qua nhiều file và callback, nên cần rà soát cả đường đi chứ không chỉ một dòng code.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Source | Nơi nhận dữ liệu không tin cậy. | Query parameter, storage item, `event.data`. |
| Transformation | Thay đổi cách biểu diễn hoặc cấu trúc dữ liệu. | Decode, `JSON.parse`, nối chuỗi, normalize, format. |
| Validation | Kiểm tra kiểu, miền giá trị và quy tắc nghiệp vụ. | Kiểm tra độ dài, enum, ID, schema, origin. |
| Sink | Nơi dữ liệu được hiển thị hoặc diễn giải. | `textContent`, `innerHTML`, `href`, template, navigation. |

Ví dụ luồng có rủi ro:

~~~js
const params = new URLSearchParams(location.search);
const message = params.get("message") || "";

document.querySelector("#notice").innerHTML = message;
~~~

Query parameter là source. `innerHTML` là sink vì browser parse chuỗi thành HTML. Nếu mục tiêu chỉ là hiển thị thông báo, dữ liệu nên được đưa vào text node:

~~~js
const params = new URLSearchParams(location.search);
const message = params.get("message") || "";

document.querySelector("#notice").textContent = message;
~~~

Việc kiểm tra rằng `message` là chuỗi hoặc có độ dài giới hạn vẫn hữu ích cho nghiệp vụ và tài nguyên, nhưng không thay thế việc chọn sink an toàn. Một chuỗi hợp lệ về schema vẫn có thể chứa cú pháp HTML.

### Cách lần theo luồng dữ liệu

1. Tìm source: URL, storage, message listener, API callback hoặc state được khởi tạo từ chúng.
2. Theo dõi nơi dữ liệu được copy, ghép, decode, parse hoặc lưu lại.
3. Xác định sink cuối cùng và ngữ cảnh diễn giải.
4. Kiểm tra có bước validation theo schema và nghiệp vụ hay không.
5. Chọn cách render hoặc điều hướng phù hợp với sink.
6. Viết test xác minh kết quả trong browser, bao gồm cả trường hợp input bất thường.

Một source có thể đi qua nhiều sink khác nhau. Ví dụ, một giá trị đọc từ URL có thể vừa hiển thị trong tiêu đề, vừa được dùng làm query parameter cho API và vừa được gán vào liên kết. Mỗi lần sử dụng cần có chính sách riêng.

## 3. Nguồn URL: search, hash, path và referrer

Các thuộc tính của `window.location` cung cấp thông tin về URL hiện tại:

- `location.search` chứa phần query bắt đầu bằng dấu hỏi.
- `location.hash` chứa fragment bắt đầu bằng dấu thăng.
- `location.pathname` chứa path của URL.
- `location.href` là URL đầy đủ hiện tại.
- `document.referrer` cho biết URL của tài liệu dẫn tới trang hiện tại nếu browser gửi referrer.

Dữ liệu URL có thể được tạo từ liên kết chia sẻ, bookmark, email, website khác hoặc người dùng tự nhập. Không giả định rằng URL đã qua kiểm tra vì browser hiển thị nó trong thanh địa chỉ.

### Parse query bằng URLSearchParams

Dùng parser thay vì tự tách chuỗi bằng `split("&")` hoặc `split("=")`:

~~~js
const params = new URLSearchParams(window.location.search);
const tab = params.get("tab");
const tags = params.getAll("tag");
~~~

Cần xác định cách xử lý tham số lặp. `get()` trả về giá trị đầu tiên, còn `getAll()` trả về tất cả giá trị. Nếu một tham số nhạy cảm xuất hiện nhiều lần, hãy từ chối hoặc áp dụng một quy tắc nhất quán với backend. Tránh để gateway dùng giá trị đầu tiên trong khi ứng dụng dùng giá trị cuối cùng.

Ví dụ kiểm tra tab theo allowlist:

~~~js
const allowedTabs = new Set(["overview", "activity", "settings"]);
const params = new URLSearchParams(window.location.search);
const requestedTab = params.get("tab");

const activeTab = allowedTabs.has(requestedTab)
  ? requestedTab
  : "overview";
~~~

Giá trị query được dùng để chọn một trạng thái giao diện trong tập cố định. Nó không được chuyển thành selector, tên thẻ, template source hoặc đoạn JavaScript.

### Fragment và route phía client

Fragment thường được xử lý phía client và không được gửi trong HTTP request thông thường. Ứng dụng SPA có thể dùng nó để chọn tab, trang hoặc trạng thái. Hãy parse fragment theo một schema rõ ràng, giới hạn độ dài và chỉ chấp nhận route/state được hỗ trợ.

Không đưa fragment trực tiếp vào `innerHTML` hoặc dùng nó như một đoạn selector tùy ý. Nếu fragment chứa một ID cần tìm trong DOM, dùng lookup theo ID sau khi xác thực định dạng; không nối raw input vào selector CSS. Nếu cần escape một ID trong selector, `CSS.escape` chỉ xử lý cú pháp selector, không thay thế kiểm tra ID có thuộc tài nguyên mà người dùng được phép truy cập hay không.

### Referrer không phải bằng chứng xác thực

`document.referrer` có thể rỗng, bị giảm thông tin bởi Referrer Policy hoặc đến từ một trang không đáng tin. Không dùng referrer để xác thực người dùng, cấp quyền, chứng minh nguồn thanh toán hoặc quyết định có thể đọc tài nguyên. Có thể dùng nó cho analytics hoặc trải nghiệm điều hướng, nhưng cần coi là dữ liệu tùy chọn và không tin cậy.

## 4. Dùng URL làm đích điều hướng

Một trường hợp khác là lấy URL từ query parameter hoặc storage rồi gán vào `location.href`, `window.open`, `a.href` hay một thuộc tính URL khác. Đây là URL sink; kiểm tra chuỗi bằng prefix đơn giản không đủ.

Ví dụ không an toàn:

~~~js
const params = new URLSearchParams(location.search);
const next = params.get("next");

if (next) {
  window.location.href = next;
}
~~~

Nếu ứng dụng chỉ cần điều hướng tới một số trang nội bộ, tốt nhất dùng route key ánh xạ sang đường dẫn cố định:

~~~js
const routes = {
  home: "/home",
  profile: "/account/profile",
  help: "/help"
};

function navigateToRoute(routeKey) {
  const path = routes[routeKey] || routes.home;
  window.location.assign(path);
}
~~~

Nếu phải chấp nhận URL, parse nó bằng `URL` rồi kiểm tra scheme, origin, host và path theo chính sách:

~~~js
function approvedInternalDestination(rawValue) {
  let parsed;

  try {
    parsed = new URL(rawValue, window.location.origin);
  } catch {
    return null;
  }

  if (parsed.origin !== window.location.origin) return null;
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null;

  const allowedPaths = new Set([
    "/home",
    "/account/profile",
    "/help"
  ]);

  if (!allowedPaths.has(parsed.pathname)) return null;

  return parsed;
}

const params = new URLSearchParams(location.search);
const destination = approvedInternalDestination(params.get("next") || "");

if (destination) {
  window.location.assign(destination.href);
}
~~~

Kiểm tra URL sau khi parse giúp xử lý các dạng relative URL và protocol-relative URL theo một quy tắc thống nhất. Một URL có thể parse thành công nhưng vẫn không được phép. Nếu server thực hiện redirect, server phải áp dụng chính sách tương tự; kiểm tra ở client không đủ để ngăn open redirect.

Đối với liên kết ngoài, dùng danh sách host được phê duyệt và chỉ cho phép scheme cần thiết, thường là HTTPS. So sánh hostname theo ranh giới chính xác; không dùng kiểm tra chuỗi kiểu `includes` hoặc `endsWith` mà không xét ranh giới domain.

## 5. Nguồn từ localStorage và sessionStorage

`localStorage` và `sessionStorage` lưu giá trị dạng chuỗi theo origin. Dữ liệu có thể được ghi bởi chính ứng dụng, bởi một script cùng origin hoặc bị người dùng sửa trong developer tools. Một stored value có thể tồn tại lâu hơn phiên đăng nhập hoặc phiên bản ứng dụng đã tạo ra nó.

Các nguyên tắc:

- Coi mọi giá trị đọc từ storage là input không tin cậy.
- Parse và validate theo schema mỗi lần đọc.
- Kiểm tra phiên bản schema và xử lý dữ liệu cũ.
- Giới hạn độ dài trước khi parse để tránh cấp phát không cần thiết.
- Không dùng dữ liệu storage làm bằng chứng authorization.
- Không lưu password, session secret hoặc token nhạy cảm trong storage nếu có lựa chọn an toàn hơn.
- Không render giá trị storage qua HTML sink.

Ví dụ lưu và đọc bản nháp hồ sơ:

~~~js
const DRAFT_KEY = "profile-draft-v1";

function saveDraft(displayName) {
  const value = {
    version: 1,
    displayName
  };

  localStorage.setItem(DRAFT_KEY, JSON.stringify(value));
}

function readDraft() {
  const raw = localStorage.getItem(DRAFT_KEY);

  if (raw === null || raw.length > 16384) return null;

  let value;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }

  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return null;
  }

  if (value.version !== 1) return null;
  if (typeof value.displayName !== "string") return null;
  if (value.displayName.length > 120) return null;

  return { displayName: value.displayName };
}
~~~

Khi render bản nháp:

~~~js
const draft = readDraft();
const nameNode = document.querySelector("#display-name");

nameNode.textContent = draft ? draft.displayName : "";
~~~

`JSON.parse` chỉ parse cú pháp JSON; nó không xác minh schema, tính hợp lệ nghiệp vụ hoặc độ tin cậy của giá trị. Không dùng dữ liệu đã parse để merge tùy tiện vào object cấu hình hoặc quyền truy cập. Chỉ lấy các field được phép, kiểm tra kiểu và tạo object mới có cấu trúc cố định.

### Storage có cùng origin nhưng vẫn không đáng tin

Same-origin policy hạn chế trang khác đọc trực tiếp storage, nhưng không biến storage thành kho tin cậy. Mã JavaScript cùng origin có thể đọc/ghi; XSS có thể truy cập storage; extension hoặc thiết bị bị kiểm soát có thể làm thay đổi môi trường; và người dùng có thể chỉnh dữ liệu cục bộ.

Không lưu role, quyền quản trị, giá trị thanh toán hoặc trạng thái xác thực trong storage rồi tin chúng khi quyết định quyền. Server phải xác thực và authorization trên mỗi request. Client state chỉ phục vụ trải nghiệm giao diện.

### Dữ liệu cũ và migration

Ứng dụng cần xử lý trường hợp người dùng mở tab lâu ngày hoặc nâng cấp phiên bản trong khi storage vẫn giữ schema cũ. Dùng version field, migration có giới hạn hoặc bỏ qua dữ liệu không tương thích. Không cố parse hoặc đoán cấu trúc cũ bằng nhiều nhánh không kiểm soát. Nếu dữ liệu không hợp lệ, xóa key liên quan hoặc yêu cầu tạo lại bản nháp theo chính sách sản phẩm.
## 6. IndexedDB và dữ liệu lưu trữ khác

`IndexedDB` lưu object và record bất đồng bộ, thường dùng cho offline data, cache và dữ liệu lớn hơn localStorage. Dữ liệu ở đây cũng không tự động đáng tin. Một record có thể được tạo từ API, import file, phiên bản ứng dụng cũ hoặc mã cùng origin.

Khi đọc record:

- Validate schema và version trước khi dùng.
- Giới hạn số record và kích thước field cần tải.
- Không tin HTML đã lưu là an toàn chỉ vì nó nằm trong IndexedDB.
- Dùng text node hoặc sanitizer chuyên dụng nếu sản phẩm thực sự hỗ trợ rich HTML.
- Kiểm tra quyền server khi đồng bộ dữ liệu; record local không chứng minh người dùng có quyền với tài nguyên.
- Xử lý transaction lỗi, migration và record hỏng một cách có kiểm soát.

Cache API, service worker cache và các cơ chế offline khác cũng cần cùng tư duy. Cache có thể giữ response cũ hoặc nội dung đã bị thay đổi bởi phiên bản trước. Trước khi đưa dữ liệu cache vào DOM, áp dụng quy tắc validation và rendering giống dữ liệu vừa nhận từ mạng.

## 7. Nguồn message từ postMessage

`window.postMessage` cho phép các cửa sổ hoặc iframe trao đổi dữ liệu. Một trang có thể nhận message từ cửa sổ khác qua sự kiện `message`. Trường `event.data` là nội dung message; `event.origin` cho biết origin của bên gửi; `event.source` tham chiếu cửa sổ gửi.

Không xử lý message chỉ dựa vào nội dung của `event.data`. Hãy kiểm tra ít nhất:

1. Origin có chính xác là origin được phép không?
2. Source có đúng cửa sổ/iframe dự kiến không?
3. Message có đúng schema, type, field và giới hạn kích thước không?
4. Hành động yêu cầu có được phép trong trạng thái hiện tại không?
5. Dữ liệu có được đưa vào sink an toàn không?

Ví dụ listener có kiểm tra origin, source và schema:

~~~js
const trustedOrigin = "https://partner.example.test";
const partnerFrame = document.querySelector("#partner-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== partnerFrame.contentWindow) return;

  const data = event.data;

  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (data.type !== "PROFILE_LABEL") return;
  if (typeof data.label !== "string" || data.label.length > 120) return;

  document.querySelector("#partner-label").textContent = data.label;
});
~~~

Kiểm tra origin bằng phép so sánh chính xác, bao gồm scheme, hostname và port. Không dùng `event.origin.includes("example.test")` vì chuỗi chứa domain đó chưa chắc là origin thuộc domain được phép. Kiểm tra `event.source` giúp xác định message đến từ đúng iframe hoặc cửa sổ đã thiết lập quan hệ.

Ngay cả khi origin hợp lệ, dữ liệu vẫn cần validate. Một trang cùng origin có thể bị XSS hoặc có lỗi logic; message từ origin được tin cậy không đồng nghĩa mọi field và yêu cầu hành động đều hợp lệ.

### Gửi message với targetOrigin cụ thể

Khi gửi, chỉ định target origin chính xác nếu biết origin đích:

~~~js
const partnerOrigin = "https://partner.example.test";

partnerFrame.contentWindow.postMessage(
  {
    type: "REQUEST_PROFILE",
    requestId: "req-123"
  },
  partnerOrigin
);
~~~

Không dùng `"*"` làm target origin cho dữ liệu nhạy cảm. Wildcard có thể gửi message tới bất kỳ origin nào đang ở trong cửa sổ đích tại thời điểm gửi. Chỉ cân nhắc trường hợp origin mờ (opaque origin) khi giao thức bắt buộc, dữ liệu không nhạy cảm và có biện pháp xác thực bổ sung.

Không gửi token, session secret hoặc dữ liệu cá nhân vượt quá mục đích. Message nên có schema, type và request ID rõ ràng để liên kết response với request tương ứng.

## 8. BroadcastChannel, MessagePort và worker messages

`BroadcastChannel` cho phép các browsing context cùng origin trao đổi message theo tên channel. Vì nhiều tab hoặc frame cùng origin có thể tham gia, không giả định message chỉ đến từ tab cụ thể mà người dùng vừa mở. Kiểm tra type, schema, kích thước và quyền hành động như với message khác.

`MessagePort` và `MessageChannel` tạo kênh giao tiếp có endpoint cụ thể. Việc có handle của port có thể là capability để gửi/nhận dữ liệu, nhưng payload vẫn cần validate. Không chuyển port cho bên không đáng tin hoặc dùng port như bằng chứng user đã được xác thực.

Web Worker và Service Worker cũng gửi message qua các API tương tự. Chỉ nhận loại message đã định nghĩa; giới hạn số lượng, kích thước và tần suất. Không cho message quyết định trực tiếp một lệnh nhạy cảm nếu chưa kiểm tra trạng thái và quyền ở tầng phù hợp.

Một schema message có thể định nghĩa:

~~~json
{
  "type": "PROFILE_LABEL",
  "version": 1,
  "requestId": "req-123",
  "payload": {
    "label": "Tên hiển thị"
  }
}
~~~

Ứng dụng cần kiểm tra `type`, `version`, `requestId` và `payload` theo schema. Không chỉ kiểm tra `typeof data === "object"` rồi tin mọi thuộc tính. Nếu dùng JSON Schema hoặc validator tương đương, đặt giới hạn kích thước đầu vào, độ sâu object, số phần tử mảng và độ dài chuỗi để validator không trở thành điểm tiêu thụ tài nguyên.

## 9. Message từ WebSocket và API response

Message qua WebSocket thường đến dưới dạng chuỗi hoặc binary payload. Nếu payload là JSON, dùng `JSON.parse` trong khối xử lý lỗi, sau đó validate schema và kiểm tra quyền. Không nối message vào HTML.

~~~js
socket.addEventListener("message", (event) => {
  if (typeof event.data !== "string") return;
  if (event.data.length > 32768) return;

  let message;
  try {
    message = JSON.parse(event.data);
  } catch {
    return;
  }

  if (!message || typeof message !== "object") return;
  if (message.type !== "NOTICE") return;
  if (typeof message.text !== "string" || message.text.length > 500) return;

  noticeNode.textContent = message.text;
});
~~~

API response cũng cần được coi là dữ liệu không tin cậy ở client. Server có thể có bug, dữ liệu database có thể đã bị nhập sai, một service bên ngoài có thể bị xâm nhập hoặc response có thể không khớp phiên bản schema mà client mong đợi.

Dùng schema versioning, kiểm tra kiểu và miền giá trị. Với dữ liệu nhạy cảm, server vẫn là nơi thực thi authorization. Việc client nhận được một field trong JSON không có nghĩa người dùng được phép thực hiện mọi hành động liên quan đến field đó.

## 10. Chọn sink theo ngữ cảnh dữ liệu

Sau khi đọc và kiểm tra source, chọn API dựa trên nơi dữ liệu sẽ được sử dụng.

| Sink/đích | Cách xử lý ưu tiên | Kiểm soát bổ sung |
|---|---|---|
| Văn bản hiển thị | `textContent`, `createTextNode` | Giới hạn độ dài và validate theo schema. |
| Cấu trúc DOM | `createElement`, `append`, `replaceChildren` | Tên thẻ và cấu trúc do ứng dụng quyết định. |
| URL navigation | `URL` và kiểm tra scheme/origin/path | Allowlist route/host, chống open redirect. |
| URL attribute | Gán `href`/`src` sau khi parse và kiểm tra URL | Scheme và đích phải được phép. |
| HTML rich text | Sanitizer chuyên dụng với allowlist | Chỉ dùng khi chức năng cần markup; không tự viết sanitizer bằng regex. |
| CSS/style | Class allowlist hoặc property cố định với giá trị đã kiểm tra | Không nhận CSS tùy ý. |
| JavaScript execution | Không đưa source không tin cậy vào `eval`, `Function` hoặc inline script | Truyền dữ liệu bằng JSON serialization và API an toàn. |
| Template source | Template tĩnh; dữ liệu truyền qua model | Không compile source từ URL, storage hoặc message. |

`textContent` là lựa chọn mặc định khi chỉ cần hiển thị text. `innerHTML`, `outerHTML` và `insertAdjacentHTML` là HTML parsing sink. Một chuỗi đã được kiểm tra kiểu hoặc đã lưu trong storage vẫn không an toàn để đưa vào những sink này nếu chưa qua sanitizer phù hợp.

Với URL, dùng URL parser rồi kiểm tra scheme và destination. Với HTML attribute, cần đảm bảo tên attribute cố định và không dùng event handler attribute. Với JavaScript, không ghép input vào mã; truyền dữ liệu bằng cơ chế serialization đúng. Không có một hàm escape tổng quát dùng được cho tất cả ngữ cảnh.

## 11. Canonicalization, decoding và validation

Một source có thể chứa percent-encoding, Unicode, JSON escape hoặc các biểu diễn khác nhau của cùng một giá trị. Cần parse theo định dạng trước, rồi validate trên biểu diễn mà ứng dụng thực sự sẽ sử dụng.

- URL query: dùng URLSearchParams thay vì tự decode hoặc split.
- URL đầy đủ: dùng URL và kiểm tra origin/host/path sau khi parse.
- JSON: dùng JSON.parse rồi validate schema; không parse lại bằng một interpreter khác.
- Unicode identifier: áp dụng normalization policy theo loại trường trước khi so sánh.
- Message: kiểm tra schema và phiên bản giao thức; không decode tùy tiện payload nhiều lần.

Không decode cùng một dữ liệu ở nhiều tầng. Nếu gateway decode một lần và ứng dụng decode lần nữa, ký tự đã được mã hóa có thể biến thành delimiter sau bước validation. Quy định rõ tầng chịu trách nhiệm parse/decode và dùng cùng cách hiểu ở gateway, router và application.

Validation cần tập trung vào quy tắc nghiệp vụ: enum được phép, ID đúng định dạng, số trong miền, chuỗi có độ dài hợp lý và cấu trúc đúng schema. Blacklist một vài ký tự không phải cách đáng tin để ngăn injection. Ngay cả dữ liệu đã qua validation vẫn phải được đưa vào sink an toàn.

## 12. Không nhầm source với authentication hoặc authorization

URL, storage và message thường mang các giá trị như userId, role, isAdmin, tenantId, returnTo hoặc accountId. Đây chỉ là dữ liệu đầu vào. Người dùng có thể sửa URL hoặc storage; message có thể được gửi bởi một context khác; API response có thể bị cũ hoặc không phù hợp với trạng thái hiện tại.

Không dùng các giá trị client-side này để tự quyết định quyền:

- Không tin isAdmin hoặc role đọc từ localStorage.
- Không cho userId trong query quyết định người dùng đang đăng nhập.
- Không chấp nhận tenantId trong message mà không đối chiếu với phiên và quyền server.
- Không xem referrer hoặc origin của message là bằng chứng user đã đăng nhập.
- Không cho URL chứa resource ID bỏ qua kiểm tra quyền sở hữu.

Server phải xác thực danh tính và kiểm tra quyền cho thao tác dữ liệu. Client có thể ẩn/hiện nút để cải thiện trải nghiệm, nhưng không thay thế authorization ở server.

## 13. Giới hạn kích thước và tần suất của DOM source

Dữ liệu từ browser source có thể gây tiêu thụ tài nguyên hoặc làm giao diện chậm ngay cả khi không có injection. Cần giới hạn:

- Độ dài query string, fragment và các giá trị URL được đọc.
- Số lượng query key và số lần xuất hiện của một key.
- Kích thước string từ storage trước khi parse.
- Số record lấy từ IndexedDB và kích thước mỗi record.
- Kích thước message và độ sâu object được kiểm tra.
- Tần suất message hoặc event được xử lý.
- Số node DOM được tạo và số lần render trong một khoảng thời gian.

Nếu nhận message liên tục, dùng throttle/debounce hoặc hàng đợi có giới hạn theo yêu cầu. Không tích lũy vô hạn message hoặc record vào DOM. Khi vượt giới hạn, bỏ qua hoặc từ chối message theo hợp đồng, ghi metric cần thiết và tránh log toàn bộ payload.

## 14. Logging và quyền riêng tư

URL và message có thể chứa token, email, mã giao dịch, thông tin tìm kiếm hoặc dữ liệu cá nhân. document.referrer cũng có thể mang query string của trang trước tùy Referrer Policy. Storage có thể chứa dữ liệu người dùng đã nhập.

Khi log hoặc telemetry:

- Không ghi toàn bộ URL nếu query có thể chứa secret; redaction các key nhạy cảm.
- Không log nguyên message payload hoặc storage value theo mặc định.
- Ghi source type, request/correlation ID, event type và kết quả validation ở mức cần thiết.
- Giới hạn retention và quyền truy cập log.
- Encode dữ liệu khi đưa vào log format để ngăn log injection.
- Không dùng URL hoặc message raw làm metric label có cardinality không giới hạn.

Referrer Policy có thể giảm lượng URL được chia sẻ sang origin khác. Dùng policy phù hợp với sản phẩm và tránh đặt secret trong query hoặc fragment. Query có thể bị ghi vào history, log proxy, analytics và hệ thống quan sát; fragment thường không gửi lên server nhưng vẫn có thể xuất hiện ở client và trong history.

## 15. Ví dụ tổng hợp: hiển thị thông báo từ URL, draft và message

Giả sử trang có ba chức năng: hiển thị tab từ URL, khôi phục tên hiển thị từ bản nháp và nhận thông báo từ iframe đối tác. Cả ba nguồn đều được parse/validate riêng rồi đưa vào text node.

~~~js
const allowedTabs = new Set(["overview", "activity"]);
const tabParams = new URLSearchParams(location.search);
const requestedTab = tabParams.get("tab");
const activeTab = allowedTabs.has(requestedTab)
  ? requestedTab
  : "overview";

const draftRaw = localStorage.getItem("profile-draft-v1");
let displayName = "";

if (draftRaw && draftRaw.length <= 16384) {
  try {
    const draft = JSON.parse(draftRaw);

    if (
      draft &&
      typeof draft === "object" &&
      !Array.isArray(draft) &&
      draft.version === 1 &&
      typeof draft.displayName === "string" &&
      draft.displayName.length <= 120
    ) {
      displayName = draft.displayName;
    }
  } catch {
    // Dữ liệu hỏng: dùng giá trị mặc định.
  }
}

document.querySelector("#active-tab").textContent = activeTab;
document.querySelector("#display-name").textContent = displayName;

const partnerFrame = document.querySelector("#partner-frame");
const partnerOrigin = "https://partner.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== partnerOrigin) return;
  if (event.source !== partnerFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (data.type !== "NOTICE") return;
  if (typeof data.text !== "string" || data.text.length > 300) return;

  document.querySelector("#partner-notice").textContent = data.text;
});
~~~

Ví dụ này cho thấy mỗi source có quy trình kiểm tra khác nhau:

- URL parameter được parse bằng URLSearchParams và chọn từ allowlist.
- Storage được giới hạn kích thước, parse JSON có xử lý lỗi và kiểm tra schema/version.
- Message được kiểm tra origin, source, type và độ dài.
- Tất cả nội dung hiển thị đều đi vào textContent.

Trong ứng dụng thực tế, cần bổ sung kiểm tra quyền server cho mọi hành động dữ liệu. Nếu message yêu cầu cập nhật tài khoản hoặc thực hiện giao dịch, việc kiểm tra origin và schema chỉ xác nhận định dạng/giao thức; server vẫn phải xác thực người dùng, kiểm tra CSRF nếu áp dụng và authorize hành động.

## 16. Kiểm thử và rà soát source-to-sink

Một bộ test tốt phải kiểm tra các nguồn độc lập, các transformation và sink cuối cùng.

### URL tests

- Query parameter vắng mặt, rỗng, lặp và vượt độ dài.
- Giá trị Unicode, dấu phân cách và percent-encoding sai.
- Fragment có route/state không được hỗ trợ.
- Redirect URL relative, absolute, protocol-relative và origin ngoài allowlist.
- Referrer rỗng hoặc đến từ origin không tin cậy.
- Xác minh query/fragment không được đưa vào HTML parser sink.

### Storage tests

- Key không tồn tại, dữ liệu hỏng JSON và schema version cũ.
- Object sai kiểu, field thiếu, field dư và giá trị vượt độ dài.
- Giá trị role/permission bị sửa ở client không làm thay đổi quyền server.
- Dữ liệu storage chứa markup được hiển thị như text.
- IndexedDB record cũ hoặc không tương thích được xử lý theo migration policy.

### Message tests

- Origin sai, scheme/port khác và origin có chuỗi tên miền gần giống.
- Source là iframe/cửa sổ khác với đối tượng dự kiến.
- Message sai type, thiếu field, field sai kiểu hoặc quá lớn.
- Message lặp, đến sai thứ tự hoặc đến sau khi component đã unmount.
- Payload có markup được render như text; message không thể gọi hành động ngoài allowlist.

### Sink tests

- Xác minh text node có nội dung mong đợi.
- Xác minh không phát sinh element hoặc event handler ngoài dự kiến.
- Kiểm tra URL attribute chỉ nhận scheme/host/route được phép.
- Rà soát innerHTML, outerHTML, insertAdjacentHTML, document.write, eval, Function và framework raw HTML APIs.
- Xác minh CSP/Trusted Types nếu ứng dụng triển khai các lớp này.

Test không nên chỉ khẳng định response chứa một chuỗi. Hãy kiểm tra DOM tree, thuộc tính thực tế, URL sau khi parse và hành vi điều hướng trong browser. Dùng test data vô hại để xác minh ranh giới dữ liệu/mã.

## 17. Các lớp phòng vệ bổ sung

Safe DOM API và validation source-to-sink là trọng tâm. Các lớp bổ sung giúp giảm tác động và phát hiện lỗi còn sót:

- **Content Security Policy (CSP):** giới hạn script source và ưu tiên nonce/hash; giảm khả năng chạy script ngoài dự kiến.
- **Trusted Types:** có thể yêu cầu dữ liệu vào một số DOM injection sink phải qua policy được kiểm soát.
- **Referrer Policy:** hạn chế thông tin URL được gửi sang trang khác.
- **Iframe sandbox:** giới hạn capability của nội dung nhúng; cấu hình origin và quyền theo nhu cầu tối thiểu.
- **Origin isolation:** tách nội dung không tin cậy hoặc nội dung người dùng tải lên khỏi origin ứng dụng nhạy cảm khi phù hợp.
- **Server-side authorization:** mọi hành động nhạy cảm được kiểm tra ở server, bất kể client state.
- **Dependency updates:** cập nhật framework, sanitizer và thư viện xử lý message/URL.

CSP và Trusted Types là lớp phòng vệ bổ sung. Chúng không thay thế việc giữ template source tĩnh, xác thực URL, kiểm tra message origin/schema và sử dụng DOM API an toàn.

## 18. Checklist triển khai

- [ ] Đã lập danh sách DOM source: URL, storage, message, API và dữ liệu offline.
- [ ] Mỗi source được coi là không tin cậy và có schema/validation rõ ràng.
- [ ] URL được parse bằng URL/URLSearchParams; key lặp, độ dài và route được xử lý theo chính sách.
- [ ] Không dùng URL/referrer làm bằng chứng authentication hoặc authorization.
- [ ] URL điều hướng được kiểm tra scheme, origin, host và path; redirect chỉ tới đích được phép.
- [ ] localStorage, sessionStorage, IndexedDB và cache được validate mỗi lần đọc.
- [ ] Storage không chứa secret nhạy cảm nếu có lựa chọn an toàn hơn; dữ liệu storage không quyết định quyền.
- [ ] Message kiểm tra origin chính xác, source dự kiến, type, schema, version và kích thước.
- [ ] postMessage dùng targetOrigin cụ thể; tránh wildcard cho dữ liệu nhạy cảm.
- [ ] BroadcastChannel, MessagePort, worker và WebSocket payload cũng được validate.
- [ ] Dữ liệu text đi vào textContent/createTextNode; HTML rich text chỉ qua sanitizer chuyên dụng.
- [ ] URL, CSS, HTML attribute và JavaScript có kiểm soát riêng theo ngữ cảnh.
- [ ] Có giới hạn kích thước, tần suất và số node để bảo vệ tài nguyên.
- [ ] Log redaction query secret, storage value và message payload; log format chống injection.
- [ ] Có test source-to-sink cho URL, storage, message và DOM sink trên browser thực tế.
- [ ] CSP, Trusted Types, Referrer Policy và iframe sandbox được cấu hình khi phù hợp.

## 19. Kết luận

URL, browser storage và message là các DOM source phổ biến, nhưng không nguồn nào tự động đáng tin. Hãy parse URL bằng API chuyên dụng, validate route và đích điều hướng; kiểm tra schema/version và giới hạn dữ liệu storage; xác thực origin, source và payload của message. Theo dõi luồng từ source qua transformation tới sink, rồi dùng textContent hoặc API DOM có cấu trúc cho nội dung văn bản. URL, HTML, CSS, JavaScript và rich HTML cần cách xử lý riêng. Authorization vẫn phải được thực hiện ở server.