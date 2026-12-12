# Kiểm tra postMessage origin trước khi dùng dữ liệu

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **DOM security**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

API postMessage cho phép các cửa sổ, iframe và một số ngữ cảnh browsing context trao đổi dữ liệu khác origin. Đây là cơ chế hữu ích cho widget nhúng, popup đăng nhập, ứng dụng tích hợp và giao tiếp giữa các phần của hệ thống. Tuy nhiên, message đến từ một cửa sổ khác phải được xem là dữ liệu không tin cậy cho tới khi ứng dụng xác minh được nguồn gửi và kiểm tra nội dung.

**Luôn kiểm tra event.origin trước khi sử dụng event.data.** So sánh origin theo giá trị chính xác gồm scheme, hostname và port; không dùng kiểm tra chuỗi con, prefix hoặc suffix. Khi biết trước cửa sổ gửi, kiểm tra thêm event.source để ràng buộc message với đúng iframe hoặc popup dự kiến. Sau đó mới xác thực cấu trúc, kiểu, kích thước và ý nghĩa nghiệp vụ của payload. Origin hợp lệ không làm cho mọi dữ liệu trong message tự động an toàn.

## 1. postMessage và ranh giới tin cậy giữa các cửa sổ

Một trang có thể nhúng iframe từ một origin khác hoặc mở popup tới một dịch vụ đối tác. Do Same-Origin Policy, hai bên không thể tùy ý đọc DOM và trạng thái của nhau. postMessage cung cấp một kênh gửi message có kiểm soát giữa các browsing context.

Khi nhận message, trình duyệt phát một MessageEvent. Các thuộc tính quan trọng:

- **event.origin:** origin của cửa sổ gửi tại thời điểm nó gọi postMessage. Origin bao gồm scheme, hostname và port; không bao gồm path, query hoặc fragment.
- **event.source:** tham chiếu tới browsing context gửi message, thường là WindowProxy của cửa sổ hoặc iframe.
- **event.data:** payload được gửi. Trình duyệt truyền dữ liệu qua structured clone algorithm; điều đó không xác nhận tính đúng đắn, nguồn gốc nghiệp vụ hoặc quyền của dữ liệu.
- **event.ports:** các MessagePort được chuyển kèm nếu sender dùng MessageChannel hoặc transfer mechanism.

Origin là một phần của kiểm tra nguồn gửi, không phải bằng chứng rằng payload hợp lệ. Một trang ở origin được tin cậy vẫn có thể bị XSS, bị chiếm quyền hoặc gửi message sai định dạng. Một origin cũng có thể phục vụ nhiều ứng dụng hoặc nhiều người dùng khác nhau. Vì vậy, kiểm tra origin phải đi cùng kiểm tra source khi có thể, kiểm tra schema và authorization phù hợp.

## 2. Kiểm tra origin chính xác

Origin được xác định bởi ba thành phần:

1. Scheme, ví dụ HTTPS.
2. Hostname.
3. Port hiệu lực.

Ví dụ, https://partner.example và http://partner.example là hai origin khác nhau. https://partner.example và https://partner.example:8443 cũng khác nhau. Path như /widget không thuộc origin; khi cần xác định endpoint hoặc route, phải kiểm tra riêng sau khi parse URL, không thêm path vào chuỗi origin.

So sánh origin chính xác với allowlist:

~~~js
const allowedOrigins = new Set([
  "https://widget.partner.example",
  "https://login.partner.example"
]);

window.addEventListener("message", (event) => {
  if (!allowedOrigins.has(event.origin)) {
    return;
  }

  // Chỉ sau kiểm tra origin mới tiếp tục xem xét payload.
  handleMessageFromAllowedOrigin(event.data);
});
~~~

Trong ví dụ, các origin được cấu hình tường minh và so sánh bằng phép bằng chính xác. Không dùng các cách kiểm tra như:

~~~js
// Không an toàn: chấp nhận cả hostname có hậu tố giả.
if (event.origin.endsWith("partner.example")) {
  handleMessageFromAllowedOrigin(event.data);
}

// Không an toàn: chuỗi không phân biệt đúng ranh giới origin.
if (event.origin.includes("partner.example")) {
  handleMessageFromAllowedOrigin(event.data);
}
~~~

Kiểm tra suffix hoặc substring có thể chấp nhận origin giả mạo có thêm hostname, ký tự hoặc cấu trúc khác. Regex tổng quát cũng dễ sai khi xử lý dấu chấm, port, scheme và IDN. Dùng allowlist origin đầy đủ, so sánh exact string. Với cấu hình được sinh từ URL, parse bằng URL API và lưu giá trị origin đã chuẩn hóa; chỉ chấp nhận cấu hình do ứng dụng kiểm soát.

Ví dụ chuẩn hóa cấu hình:

~~~js
function configuredOrigin(value) {
  const url = new URL(value);

  if (url.protocol !== "https:" || url.username || url.password) {
    throw new Error("Origin cấu hình không hợp lệ");
  }

  if (url.pathname !== "/" || url.search || url.hash) {
    throw new Error("Cấu hình phải là origin, không phải URL có path");
  }

  return url.origin;
}

const trustedOrigin = configuredOrigin("https://widget.partner.example");
~~~

URL API chuẩn hóa scheme, hostname và port theo quy tắc URL. Cấu hình phải đến từ nguồn tin cậy; không cho client tự khai báo origin đáng tin. Nếu hệ thống cần port không mặc định, ghi rõ port trong cấu hình. Nếu cần hỗ trợ hostname quốc tế, chuẩn hóa và review dạng origin mà trình duyệt thực sự serialize trước khi đưa vào allowlist.

## 3. Kiểm tra event.source khi biết trước cửa sổ gửi

Chỉ kiểm tra origin có thể chưa đủ nếu nhiều cửa sổ hoặc iframe cùng dùng một origin. Khi trang chỉ mong nhận message từ một iframe cụ thể, so sánh event.source với contentWindow của iframe đó:

~~~html
<iframe
  id="partner-widget"
  src="https://widget.partner.example/embed"
  title="Partner widget">
</iframe>
~~~

~~~js
const widgetFrame = document.querySelector("#partner-widget");
const widgetOrigin = "https://widget.partner.example";

window.addEventListener("message", (event) => {
  if (event.origin !== widgetOrigin) {
    return;
  }

  if (event.source !== widgetFrame.contentWindow) {
    return;
  }

  handleWidgetMessage(event.data);
});
~~~

Kiểm tra source ràng buộc message với browsing context dự kiến. Với popup, lưu tham chiếu WindowProxy trả về từ window.open và so sánh event.source với tham chiếu đó. Không dựa vào tên cửa sổ, dữ liệu message tự khai báo hoặc một trường senderId do payload cung cấp để thay thế event.source.

event.source là định danh browsing context, không chứng minh người dùng hoặc tài khoản ở bên trong cửa sổ đó. Nếu nhiều người dùng có thể đăng nhập trên cùng origin hoặc ứng dụng đối tác có nhiều tenant, vẫn cần kiểm tra danh tính và quyền ở tầng nghiệp vụ/server.

## 4. Kiểm tra origin và source trước khi đọc hoặc xử lý payload

Thứ tự xử lý rất quan trọng. Không truyền event.data vào parser HTML, DOM sink, router hoặc hàm nghiệp vụ trước khi xác minh nguồn. Hãy từ chối sớm message không đến từ origin và source được phép:

~~~js
const trustedOrigin = "https://widget.partner.example";
const widgetFrame = document.querySelector("#partner-widget");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) {
    return;
  }

  if (event.source !== widgetFrame.contentWindow) {
    return;
  }

  const message = event.data;
  processValidatedWidgetMessage(message);
});
~~~

Không ghi log toàn bộ payload trước khi kiểm tra nguồn. Nếu cần thống kê message bị từ chối, chỉ ghi metadata tối thiểu như origin, loại lỗi và correlation ID; tránh ghi token, dữ liệu cá nhân hoặc nội dung message nhạy cảm.

## 5. Origin hợp lệ chưa đủ: validate schema của event.data

Sau khi xác minh origin và source, kiểm tra payload theo một message contract rõ ràng. Không giả định event.data là object đúng kiểu chỉ vì sender nằm trong allowlist. Có thể xảy ra lỗi phiên bản, bug, XSS ở origin đối tác, message replay hoặc dữ liệu bị gửi sai.

Một contract nên quy định:

- Trường type hoặc action thuộc allowlist.
- Phiên bản protocol nếu hai bên triển khai độc lập.
- Trường bắt buộc, kiểu dữ liệu và trường bổ sung có được phép hay không.
- Giới hạn độ dài chuỗi, số phần tử, độ sâu và kích thước tổng.
- Miền giá trị số và enum.
- Những hành động được phép trong context hiện tại.
- Cách xử lý trường thiếu, null, kiểu sai và message không nhận diện.

Ví dụ kiểm tra message yêu cầu thay đổi chiều cao iframe:

~~~js
function isResizeMessage(value) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    return false;
  }

  if (value.type !== "resize") {
    return false;
  }

  if (!Object.hasOwn(value, "height")) {
    return false;
  }

  return Number.isInteger(value.height) &&
    value.height >= 100 &&
    value.height <= 1200;
}

window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.example") return;
  if (event.source !== widgetFrame.contentWindow) return;
  if (!isResizeMessage(event.data)) return;

  widgetFrame.style.height = event.data.height + "px";
});
~~~

Trong ví dụ, dữ liệu chỉ có thể chọn một hành động đã biết và cung cấp số nguyên trong miền giới hạn. Ứng dụng tự thêm đơn vị CSS; payload không được gửi một chuỗi CSS tùy ý. Nếu dùng môi trường JavaScript cũ không hỗ trợ Object.hasOwn, dùng Object.prototype.hasOwnProperty.call với cùng mục đích.

Với message phức tạp, dùng schema validator có giới hạn độ sâu, số node và thời gian. Từ chối trường không nhận diện nếu protocol yêu cầu schema đóng. Không tự động ép kiểu dữ liệu tùy tiện, vì chuỗi "100" và số 100 có thể có ý nghĩa khác nhau trong hợp đồng.

## 6. Không đưa message vào dangerous sink

Kiểm tra origin là bước xác thực nguồn, không phải output encoding. Sau khi message được chấp nhận, vẫn phải sử dụng payload bằng API phù hợp:

- Hiển thị chuỗi: dùng textContent hoặc framework text binding.
- Tạo phần tử: dùng createElement và gán thuộc tính cố định.
- Điều hướng: parse URL, kiểm tra scheme/host/origin theo allowlist.
- Thay đổi CSS: dùng class allowlist hoặc property cố định với giá trị đã validation.
- Rich HTML: chỉ dùng sanitizer HTML được duy trì với allowlist rõ ràng.
- API request hoặc thao tác nhạy cảm: kiểm tra authorization và dữ liệu ở server.

Không làm như sau:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.example") return;

  // Không an toàn: message data được parse thành HTML.
  resultPanel.innerHTML = event.data.content;
});
~~~

Cách an toàn cho trường hợp chỉ hiển thị văn bản:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.example") return;
  if (event.source !== widgetFrame.contentWindow) return;
  if (typeof event.data !== "string" || event.data.length > 2000) return;

  resultPanel.textContent = event.data;
});
~~~

Nếu nghiệp vụ cần rich HTML từ đối tác, xác định rõ protocol và chính sách nội dung. Sanitizer phải chạy trước sink HTML; origin allowlist không thay thế sanitizer. Không dùng eval, Function hoặc event-handler attribute để thực thi message.

## 7. Sender cũng phải chỉ định targetOrigin chính xác

Kiểm tra ở receiver cần đi cùng việc gửi message an toàn. Khi gọi postMessage, sender nên chỉ định targetOrigin chính xác để browser chỉ giao message nếu cửa sổ đích vẫn có origin mong đợi:

~~~js
const message = {
  type: "ready",
  version: 1
};

widgetFrame.contentWindow.postMessage(
  message,
  "https://widget.partner.example"
);
~~~

Không dùng wildcard "*" cho message có dữ liệu nhạy cảm hoặc chỉ thị có tác động. Nếu cửa sổ đích điều hướng sang một origin khác trước khi message được giao, targetOrigin chính xác giúp ngăn dữ liệu được gửi tới origin mới đó.

Sender không thể thay thế việc receiver kiểm tra event.origin và event.source. Cả hai phía đều cần kiểm tra vì một bên có thể bị lỗi cấu hình hoặc có code cũ. Với giao tiếp tới browsing context có opaque origin, ví dụ một số tài liệu sandbox hoặc data URL, origin có thể được serialize thành "null". Không đưa "null" vào allowlist chung và không dùng wildcard để gửi bí mật. Nếu phải hỗ trợ opaque-origin context, thiết kế một kênh capability riêng với phạm vi dữ liệu tối thiểu, handshake được kiểm soát và không xem origin null là danh tính đáng tin.

## 8. Giới hạn của origin: thời điểm gửi, navigation và trust boundary

event.origin phản ánh origin của sender tại thời điểm sender gọi postMessage, không nhất thiết là origin hiện tại của cửa sổ tại thời điểm receiver xử lý event. Một cửa sổ có thể điều hướng sau khi gửi message. Vì thế:

- Dùng event.origin để xác minh nguồn của message đã gửi.
- Dùng event.source để ràng buộc message với browsing context dự kiến.
- Không giả định event.source có nghĩa cửa sổ vẫn đang ở cùng document hoặc cùng trạng thái khi handler chạy.
- Với các hành động nhạy cảm, không dựa vào message đơn lẻ để cấp quyền; xác thực và authorization ở server vẫn là nguồn quyết định.

Một origin được allowlist vẫn có thể bị XSS hoặc compromise. Nếu ứng dụng đối tác lưu nội dung người dùng và có lỗ hổng XSS, attacker có thể gửi message từ origin hợp lệ. Do đó, message contract nên chỉ cho phép các hành động tối thiểu cần thiết, không chấp nhận lệnh tùy ý và không trao quyền vượt quá chức năng của widget.

Khi nhiều ứng dụng cùng host trên một origin, cân nhắc tách origin cho thành phần có mức tin cậy khác nhau. Kiểm tra source cụ thể và giới hạn protocol giúp giảm nguy cơ một trang cùng origin nhưng không phải cửa sổ dự kiến gửi message.

## 9. MessageChannel và MessagePort

MessageChannel tạo hai MessagePort để hai bên giao tiếp sau khi chuyển một port qua postMessage. Điều này hữu ích khi cần một kênh riêng sau handshake. Tuy nhiên, việc nhận được MessagePort không tự chứng minh bên kia đáng tin; handshake ban đầu vẫn cần kiểm tra origin và source.

Quy trình khái quát:

1. Parent tạo MessageChannel.
2. Parent gửi một port cho iframe qua postMessage với targetOrigin chính xác.
3. Iframe xác minh message khởi tạo và nhận port.
4. Hai bên trao đổi message qua port theo protocol đã định.
5. Mỗi message trên port vẫn được kiểm tra schema, kích thước, loại hành động và trạng thái phiên.

Port là capability: bên có port có thể gửi message trên kênh đó. Chỉ chuyển port cho browsing context đã được xác minh, không phát tán port cho nội dung không tin cậy và đóng port khi phiên kết thúc. Nếu port bị chuyển nhầm hoặc logic handshake sai, mọi message trên kênh vẫn có thể không đáng tin.

## 10. Chống replay, message giả và hành động nhạy cảm

Origin và source giúp xác định nguồn browsing context, nhưng không bảo đảm message mới, duy nhất hoặc phù hợp với trạng thái hiện tại. Với thao tác có tác động, protocol nên cân nhắc:

- Request ID hoặc nonce duy nhất để tương quan request/response và ngăn xử lý lặp ngoài ý muốn.
- Version của protocol để từ chối message cũ hoặc sai cấu trúc.
- State machine rõ ràng: chỉ chấp nhận message khi phiên đã ở trạng thái mong đợi.
- Thời hạn hiệu lực cho challenge hoặc token do server phát hành.
- Idempotency key cho thao tác có thể được gửi lại.
- Authorization phía server cho mọi hành động truy cập dữ liệu hoặc thay đổi trạng thái.

Không coi một trường userId, role, isAdmin hoặc permission trong event.data là bằng chứng quyền. Các trường này có thể bị sửa bởi bất kỳ code nào chạy trong sender origin. Server phải xác định người dùng từ session/token đã xác thực và kiểm tra quyền trên tài nguyên cụ thể.

Đối với message chứa bí mật, chỉ gửi cho targetOrigin cụ thể, tối thiểu hóa payload và không phát tán qua wildcard. Tránh đưa access token dài hạn hoặc dữ liệu nhạy cảm không cần thiết vào message.

## 11. Giới hạn tài nguyên và xử lý lỗi

Một sender hợp lệ vẫn có thể gửi message quá thường xuyên hoặc payload lớn. Áp dụng:

- Giới hạn độ dài chuỗi, số phần tử, độ sâu và kích thước payload theo protocol.
- Giới hạn tần suất message và số tác vụ đang xử lý.
- Tránh parse hoặc render đồng bộ công việc nặng trong message handler.
- Dùng deadline, cancellation và queue có giới hạn cho xử lý bất đồng bộ.
- Từ chối type không nhận diện, trường thừa không được phép và phiên bản protocol không hỗ trợ.
- Không phản hồi vô hạn hoặc tạo vòng lặp ping-pong khi nhận message lỗi.

Handler nên từ chối sớm, không tiết lộ chi tiết nội bộ và không log toàn bộ payload. Có thể ghi origin, loại message, mã lỗi và correlation ID nếu những trường này không chứa bí mật. Theo dõi tỷ lệ message bị từ chối, message quá lớn và lỗi schema để phát hiện tích hợp sai hoặc hành vi bất thường.

## 12. Sai lầm thường gặp

| Sai lầm | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Không kiểm tra event.origin | Bất kỳ cửa sổ nào có thể gửi message | Exact match với allowlist origin |
| Dùng includes/startsWith/endsWith cho origin | Có thể chấp nhận hostname giả hoặc origin khác | So sánh toàn bộ origin |
| Chỉ kiểm tra origin khi biết rõ iframe/popup | Nhiều cửa sổ cùng origin có thể gửi message | Kiểm tra thêm event.source |
| Chỉ kiểm tra origin rồi tin event.data | Origin hợp lệ vẫn có thể gửi sai schema hoặc bị compromise | Validate type, schema, miền và quyền |
| Dùng "*" làm targetOrigin cho dữ liệu nhạy cảm | Message có thể tới cửa sổ đã điều hướng sang origin khác | Chỉ định targetOrigin chính xác |
| Chấp nhận origin "null" chung | Nhiều opaque origin có thể serialize thành null | Không coi null là danh tính tin cậy |
| Đưa event.data vào innerHTML | Message trở thành markup được browser parse | textContent, DOM API hoặc sanitizer đúng context |
| Tin userId/role trong payload | Sender tự khai báo danh tính và quyền | Authorization dựa trên session/server |
| Nghĩ MessagePort tự xác thực peer | Port chỉ là capability được chuyển qua handshake | Xác minh origin/source lúc bootstrap và validate protocol |
| Bỏ qua giới hạn tần suất/kích thước | Sender hợp lệ vẫn có thể gây resource exhaustion | Quota, rate limit và giới hạn payload |

## 13. Kiểm thử postMessage origin và payload

Kiểm thử cần chứng minh handler chỉ xử lý message từ đúng origin và browsing context, sau đó chỉ chấp nhận payload đúng protocol. Dùng các cửa sổ test có origin khác nhau trong môi trường riêng; không cần gửi dữ liệu tới dịch vụ nội bộ hoặc tài nguyên thật.

Ma trận kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Message từ origin chính xác trong allowlist | Tiếp tục kiểm tra source và schema |
| Cùng hostname nhưng scheme khác | Bị từ chối |
| Cùng hostname nhưng port khác | Bị từ chối |
| Hostname có suffix/prefix giả | Bị từ chối |
| Origin hợp lệ nhưng event.source là cửa sổ khác | Bị từ chối khi protocol ràng buộc source |
| event.origin là null | Bị từ chối theo chính sách mặc định |
| Message thiếu type hoặc sai version | Bị từ chối |
| Payload sai kiểu, thiếu trường hoặc có trường không cho phép | Bị từ chối |
| Chuỗi quá dài, số ngoài miền hoặc array quá lớn | Bị từ chối trước khi xử lý nặng |
| Message hợp lệ nhưng yêu cầu hành động không được phép | Authorization từ chối |
| Message gửi tới targetOrigin khác sau navigation | Browser không giao message tới origin mới |
| MessageChannel được khởi tạo từ peer không hợp lệ | Không chuyển port hoặc không chấp nhận handshake |

Kiểm thử cả đường thành công và thất bại. Xác nhận payload không được dùng trước origin/source checks; xác nhận DOM không nhận message string qua dangerous sink; kiểm tra server vẫn thực hiện authorization cho hành động nhạy cảm. Lưu regression test khi thay iframe origin, popup flow, protocol version hoặc cơ chế MessageChannel.

## 14. Checklist review

- [ ] Mọi message listener đều xác định origin được phép.
- [ ] event.origin được so sánh exact match với origin đầy đủ gồm scheme, host và port.
- [ ] Không dùng substring, prefix, suffix hoặc regex mơ hồ để kiểm tra origin.
- [ ] Khi biết trước iframe/popup, event.source được so sánh với WindowProxy dự kiến.
- [ ] Origin null/opaque bị từ chối theo mặc định; không dùng wildcard để gửi bí mật.
- [ ] Sender dùng targetOrigin chính xác thay vì wildcard khi gửi dữ liệu nhạy cảm.
- [ ] event.data được kiểm tra schema, type, version, kích thước và miền giá trị.
- [ ] Không dùng message payload làm bằng chứng user identity hoặc permission.
- [ ] Message không đi vào innerHTML, eval, Function hoặc sink thực thi chuỗi.
- [ ] URL, CSS và HTML được xử lý theo đúng output context sau khi message được chấp nhận.
- [ ] Hành động nhạy cảm vẫn được authorization ở server.
- [ ] MessageChannel/MessagePort chỉ được chuyển sau handshake tin cậy và có vòng đời rõ.
- [ ] Có rate limit, giới hạn payload, logging an toàn và regression test.

## Kết luận

postMessage mở một ranh giới giao tiếp giữa các browsing context, vì vậy message phải được xem là không tin cậy cho tới khi xác minh nguồn. Receiver cần so sánh event.origin chính xác với allowlist và kiểm tra event.source khi biết trước iframe hoặc popup. Chỉ sau đó mới validate schema, kiểu, kích thước, protocol version và quyền của hành động. Sender cũng phải dùng targetOrigin cụ thể, đặc biệt khi gửi dữ liệu nhạy cảm. Origin hợp lệ không làm payload tự động an toàn và không thay thế authorization; hãy sử dụng dữ liệu qua DOM/API đúng context, giới hạn tài nguyên và kiểm thử cả các đường từ chối.
