# Nonce hoặc hash cho script inline cần thiết

Content Security Policy (CSP) giúp trình duyệt giới hạn những script được phép chạy trên một trang. Một chính sách nghiêm ngặt thường chặn script inline vì trình duyệt không thể phân biệt đoạn mã hợp lệ với đoạn mã mà kẻ tấn công chèn vào HTML. Tuy vậy, một số ứng dụng vẫn cần một vài đoạn script inline để khởi tạo giao diện, gắn cấu hình ban đầu hoặc hỗ trợ server-side rendering. Khi không thể chuyển ngay các đoạn mã đó thành file JavaScript riêng, có thể cho phép từng script cụ thể bằng **nonce** hoặc **hash**.

Nonce là một giá trị ngẫu nhiên, khó đoán, được sinh riêng cho mỗi response HTML. Server đặt giá trị đó trong chỉ thị `script-src` của CSP và trong thuộc tính `nonce` của từng phần tử `script` được tin cậy. Hash là dấu băm mật mã của nội dung một script inline cụ thể; CSP chỉ cho phép đoạn mã có nội dung khớp với hash đã khai báo. Cả hai cách đều thu hẹp quyền thực thi vào những đoạn mã được chỉ định thay vì mở toàn bộ script inline.

Nonce phù hợp khi HTML được tạo động theo từng response. Hash phù hợp với script inline tĩnh, có nội dung ổn định qua các lần tải trang và có thể được tính trong quy trình build. Chọn cơ chế theo cách ứng dụng tạo HTML, vòng đời triển khai và khả năng kiểm soát cache. Đây là một lớp phòng vệ XSS; nó không thay thế output encoding, kiểm soát DOM sink, xác thực dữ liệu hoặc thiết kế API an toàn.

## 1. CSP mặc định chặn script inline như thế nào?

Nếu chính sách có `script-src` mà không cho phép inline script, trình duyệt sẽ chặn các đoạn mã như:

```html
<script>
  initializeApplication();
</script>

<button onclick="deleteAccount()">Xóa tài khoản</button>

<a href="javascript:runAction()">Thực hiện</a>
```

Các dạng này có cùng rủi ro cơ bản: nếu ứng dụng đưa dữ liệu không tin cậy vào HTML mà không encode đúng cách, dữ liệu đó có thể biến thành mã thực thi. Chính sách CSP có thể giới hạn nguồn script, nhưng một allowlist rộng hoặc `unsafe-inline` làm giảm đáng kể khả năng bảo vệ.

Nonce và hash chủ yếu cho phép **phần tử `script` cụ thể**. Đặt `nonce` lên thẻ `button`, `div` hoặc một thuộc tính `onclick` không làm event handler đó hợp lệ. Cách xử lý tốt hơn là chuyển handler sang JavaScript được tải hợp lệ và đăng ký bằng `addEventListener`:

```html
<button id="delete-account">Xóa tài khoản</button>
<script nonce="NONCE_DO_SERVER_CAP">
  document
    .querySelector("#delete-account")
    .addEventListener("click", deleteAccount);
</script>
```

Với chính sách nghiêm ngặt, có thể đặt `script-src-attr 'none'` để chặn rõ ràng các thuộc tính event handler inline. Không thêm `unsafe-hashes` chỉ để giữ lại hàng loạt `onclick` cũ; nếu thật sự cần cơ chế này, phải đánh giá từng handler và hiểu rằng hash khi đó có thể cho phép cùng đoạn handler ở mọi vị trí phù hợp.

## 2. Dùng nonce cho script inline được tin cậy

Một nonce phải được sinh bằng bộ tạo số ngẫu nhiên mật mã ở server. Giá trị cần đủ dài, khó đoán và khác nhau giữa các response HTML. Ví dụ dùng 16 byte ngẫu nhiên, tương đương 128 bit trước khi mã hóa Base64. Không dùng timestamp, ID tăng dần, UUID không được sinh bằng nguồn ngẫu nhiên mật mã, chuỗi cố định trong cấu hình hoặc giá trị do client gửi.

Trong Node.js với Express, middleware có thể tạo nonce và gắn cùng giá trị vào response header:

```javascript
import { randomBytes } from "node:crypto";

app.use((req, res, next) => {
  const nonce = randomBytes(16).toString("base64");
  res.locals.cspNonce = nonce;

  const policy = [
    "default-src 'self'",
    `script-src 'nonce-${nonce}' 'strict-dynamic'`,
    "script-src-attr 'none'",
    "object-src 'none'",
    "base-uri 'none'",
    "frame-ancestors 'none'"
  ].join("; ");

  res.setHeader("Content-Security-Policy", policy);
  res.setHeader("Cache-Control", "private, no-store");
  next();
});
```

Template sử dụng đúng nonce đã được tạo cho response đó:

```html
<script nonce="<%= cspNonce %>">
  initializeApplication();
</script>

<script nonce="<%= cspNonce %>" src="/assets/application.js"></script>
```

Ví dụ template dùng cú pháp escaped output của EJS (`<%=`). Với template engine khác, phải dùng cách xuất thuộc tính HTML có escape tự động. Không chèn nonce bằng phép nối chuỗi vào HTML thô. Nonce trong header và thuộc tính phải giống hệt nhau; nếu lệch dù chỉ một ký tự, trình duyệt sẽ chặn script.

Trong ví dụ CSP trên, `strict-dynamic` cho phép script gốc có nonce tin cậy nạp tiếp script khác trong các trình duyệt hỗ trợ CSP Level 3. Điều này tiện cho loader hoặc bundle loader, nhưng cũng chuyển trách nhiệm tin cậy sang mã loader. Loader không được tạo thẻ script từ URL do người dùng kiểm soát hoặc từ dữ liệu không được xác thực. Nếu ứng dụng không cần cơ chế tin cậy lan truyền, có thể bỏ `strict-dynamic` và cấp nonce rõ ràng cho từng phần tử script cần chạy.

`default-src 'self'` là chính sách mặc định cho các loại tài nguyên chưa có directive riêng; `script-src` cụ thể kiểm soát script. `object-src 'none'` chặn plugin object, `base-uri 'none'` ngăn trang bị thay đổi base URL bằng thẻ `base`, và `frame-ancestors 'none'` cấm trang bị nhúng trong frame. Đây là ví dụ khởi đầu, không phải chính sách đầy đủ cho mọi ứng dụng: cần bổ sung các directive như `img-src`, `style-src`, `connect-src`, `font-src` và `form-action` theo tài nguyên thực tế.

Nonce chỉ cấp quyền cho script element có nonce khớp. Không gắn nonce tự động vào mọi thẻ `script` được tạo bởi nội dung CMS, plugin hoặc dữ liệu do người dùng kiểm soát. Nếu một script được phép thực thi có lỗi XSS hoặc đưa dữ liệu không tin cậy vào `innerHTML`, nonce không làm cho hành vi đó an toàn.

## 3. Quản lý nonce cùng cache và CDN

Nonce chỉ có ý nghĩa khi giá trị khó đoán và không bị tái sử dụng giữa các response. Vì vậy, cache là một phần của thiết kế bảo mật:

- Không cache nguyên response HTML có nonce rồi phát lại cho nhiều người dùng hoặc nhiều lần tải trang. Nếu body và CSP header được cache cùng nhau, nonce bị tái sử dụng; nếu chỉ một trong hai được cache, giá trị header và body có thể không khớp.
- Với trang động hoặc có thông tin người dùng, có thể dùng `Cache-Control: private, no-store` như ví dụ. Chính sách cache thực tế phải phù hợp với dữ liệu và kiến trúc phân phối nội dung.
- Nếu cần cache HTML ở CDN, một thành phần tin cậy tại edge phải tạo nonce mới cho từng response và cập nhật nhất quán cả CSP header lẫn các thuộc tính nonce trong HTML. Đây là thao tác biến đổi có kiểm soát, cần kiểm thử end-to-end.
- Không sinh nonce trong trình duyệt sau khi HTML đã tải, vì trình duyệt cần nhận CSP header trước khi quyết định thực thi script.
- Không đưa nonce vào query string, URL, log, metric label hoặc dữ liệu phân tích. Không dùng lại nonce giữa các trang chỉ vì chúng thuộc cùng một phiên đăng nhập.

Nếu trang được tạo từ nhiều template hoặc fragment, tầng render phải truyền cùng nonce của response tới những phần tử script được phép. Với streaming response, cần tạo nonce và đặt header trước khi bắt đầu gửi body. Nếu framework hoặc CDN thay đổi HTML, kiểm tra cả header cuối cùng lẫn nội dung cuối cùng mà trình duyệt nhận.

## 4. Dùng hash cho script inline tĩnh

Hash phù hợp khi nội dung script không thay đổi theo request. Server hoặc quy trình build tính digest của nội dung script rồi khai báo nguồn hash trong `script-src`. CSP hỗ trợ các thuật toán SHA-256, SHA-384 và SHA-512; SHA-256 thường đủ cho ví dụ cơ bản.

Giả sử trang có đoạn script tĩnh:

```html
<script>
  window.application.start();
</script>
```

Tính hash bằng Node.js:

```javascript
import { createHash } from "node:crypto";

const inlineScript = "\n  window.application.start();\n";
const digest = createHash("sha256")
  .update(inlineScript, "utf8")
  .digest("base64");

console.log(`'sha256-${digest}'`);
```

Giá trị được in ra phải được đưa nguyên vẹn vào header CSP, ví dụ:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'sha256-DIGEST_BASE64_TINH_TU_SCRIPT'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

`DIGEST_BASE64_TINH_TU_SCRIPT` chỉ là chỗ giữ chỗ trong ví dụ; khi triển khai phải thay bằng digest Base64 thực tế. Nội dung dùng để tính hash phải trùng với nội dung nằm giữa thẻ mở và thẻ đóng `script`. Khoảng trắng, xuống dòng, dấu chấm phẩy, comment hoặc thay đổi do formatter/minifier đều có thể làm digest khác. Không hash toàn bộ HTML hay thẻ `script`; hash áp dụng cho nội dung script inline.

Hash không thay đổi giữa các response nếu nội dung script giữ nguyên, nên thuận tiện với trang tĩnh và CDN. Đổi lại, mỗi lần thay đổi nội dung script phải cập nhật hash trong CSP và kiểm thử bản build mới. Có thể khai báo nhiều hash trong `script-src` nếu trang có nhiều đoạn inline độc lập, nhưng chỉ giữ những hash thật sự cần thiết.

Hash của script element không tự cho phép các thuộc tính `onclick`, `onerror` hoặc URL `javascript:`. CSP có cơ chế `unsafe-hashes` cho một số event handler inline, nhưng cơ chế đó mở rộng nơi đoạn mã được phép chạy và cần cân nhắc kỹ. Ưu tiên loại bỏ handler inline và dùng listener trong script được cho phép. Hash cũng không giống Subresource Integrity (SRI): CSP hash cho phép nội dung inline cụ thể, còn SRI xác minh nội dung của tài nguyên bên ngoài khi tải qua `integrity` attribute.

## 5. Chọn nonce hay hash?

| Tiêu chí | Nonce | Hash |
|---|---|---|
| Phù hợp với | HTML được render động, script có thể khác theo response | Script inline tĩnh, nội dung ổn định |
| Cách tạo | Sinh ngẫu nhiên mật mã ở server cho mỗi response | Tính digest của nội dung script trong build hoặc khi triển khai |
| Gắn vào trang | Cùng nonce trong CSP header và thuộc tính `nonce` của script element | Khai báo digest trong `script-src`; không cần thuộc tính nonce |
| Cache HTML | Phải tránh tái sử dụng nonce hoặc tái tạo đồng bộ header và body ở edge | Thuận lợi với cache nếu nội dung và policy không đổi |
| Khi code thay đổi | Không cần cập nhật policy nếu nonce vẫn được sinh và gắn đúng cho script tin cậy | Phải tính và phát hành hash mới |
| Rủi ro cần quản lý | Nonce cố định, đoán được, bị tái sử dụng hoặc gắn vào script không tin cậy | Hash lỗi thời, tính trên nội dung khác hoặc cho phép script cũ không còn cần thiết |

Có thể kết hợp nonce và hash trong cùng `script-src` nếu ứng dụng có cả script động lẫn script tĩnh. Tuy nhiên, mỗi nguồn được thêm vào policy là một quyền thực thi bổ sung. Hãy giữ danh sách nhỏ, có chủ sở hữu và được rà soát khi gỡ tính năng. Không thêm `unsafe-inline` để xử lý lỗi do nonce hoặc hash cấu hình sai. Trong trình duyệt hiện đại, sự hiện diện của nonce/hash có thể khiến `unsafe-inline` bị bỏ qua theo quy tắc CSP, nhưng giữ nó trong policy vẫn làm giảm chất lượng fallback và dễ tạo hiểu nhầm về mức bảo vệ.

`unsafe-eval` là một quyền khác, liên quan đến các cơ chế như `eval()` và `new Function()`. Nonce hoặc hash không tự cho phép các cơ chế này. Nếu ứng dụng gặp lỗi vì thư viện cần `unsafe-eval`, hãy thay thế hoặc cấu hình lại thư viện nếu có thể thay vì thêm quyền rộng mà không đánh giá.

## 6. Không đưa dữ liệu không tin cậy vào script đã được cấp nonce

Nonce và hash chứng minh rằng script được cho phép theo policy; chúng không chứng minh nội dung động mà script sử dụng là an toàn. Ví dụ sau vẫn nguy hiểm dù script có nonce hợp lệ:

```html
<script nonce="NONCE_DO_SERVER_CAP">
  const displayName = "<%= userInput %>";
  document.querySelector("#welcome").innerHTML = displayName;
</script>
```

Nếu template chèn `userInput` mà không có cách serialize/encode phù hợp, dữ liệu có thể phá vỡ ngữ cảnh JavaScript hoặc HTML và tạo XSS ngay bên trong script được phép chạy. Không coi nonce là bộ lọc cho dữ liệu.

Ưu tiên đặt logic trong file JavaScript riêng và lấy dữ liệu qua API. Nếu cần truyền dữ liệu khởi tạo trong HTML, dùng cơ chế serialize JSON an toàn cho ngữ cảnh nhúng, xử lý ký tự có thể kết thúc phần tử `script` như `<`, và parse dữ liệu như JSON thay vì ghép chuỗi thành mã JavaScript. Không đưa chuỗi không tin cậy vào `innerHTML`, `document.write`, `eval` hoặc `new Function`; dùng `textContent`, API DOM an toàn và thư viện sanitizer phù hợp nếu thật sự cần hiển thị HTML do người dùng tạo.

Nonce không phải CSRF token và không chứng minh người dùng có quyền thực hiện hành động. Hash cũng không xác thực người gửi dữ liệu. Kiểm tra quyền, chống CSRF khi cần, xác thực schema và output encoding vẫn phải được thực hiện riêng. CSP là lớp giảm thiểu tác động khi một đường dẫn XSS khác lọt qua.

## 7. Triển khai và theo dõi CSP an toàn

Trước khi enforce, hãy kiểm kê các nguồn script thực tế: script bundle, thư viện bên thứ ba, inline bootstrap, script được loader tạo động và các handler inline còn sót. Chuyển các handler sang listener, chuyển mã ổn định ra file ngoài hoặc cấp nonce/hash cho đúng phần tử cần thiết. Tránh cho phép `data:`, `blob:` hoặc wildcard chỉ để làm trang hoạt động nếu chưa có lý do và đánh giá rõ ràng.

Có thể bắt đầu bằng header `Content-Security-Policy-Report-Only` để quan sát vi phạm mà chưa chặn tài nguyên. Ví dụ, dùng cùng nội dung policy dự kiến trong header report-only và cấu hình endpoint báo cáo theo cơ chế mà trình duyệt/hạ tầng hỗ trợ. Giai đoạn này giúp phát hiện script hợp lệ bị bỏ sót, nhưng report-only **không thực thi chặn** và không thể thay cho kiểm thử với header enforce.

Khi chuyển sang `Content-Security-Policy`, theo dõi báo cáo vi phạm và lỗi ứng dụng. Endpoint báo cáo có thể nhận URL, thông tin trang và chi tiết liên quan tới request; cần giới hạn dữ liệu thu thập, quyền truy cập, thời gian lưu và tốc độ nhận báo cáo. Không để báo cáo CSP trở thành nơi lưu token, query nhạy cảm hoặc dữ liệu cá nhân không cần thiết. Bộ lọc và cảnh báo nên phân biệt lỗi cấu hình thực tế với vi phạm do nội dung bên ngoài không đáng tin cậy.

Các kiểm thử quan trọng gồm:

- Mỗi response HTML có nonce mới, đủ độ ngẫu nhiên; các script được phép trong response có cùng nonce với header.
- Script inline không có nonce hoặc hash hợp lệ bị trình duyệt chặn.
- Thay đổi một ký tự hoặc khoảng trắng trong script đã hash làm kiểm thử phát hiện hash không còn khớp.
- Handler inline và URL `javascript:` bị chặn theo policy dự kiến.
- Script loader chỉ nạp URL đã được kiểm soát; dữ liệu không tin cậy không thể quyết định URL của script tiếp theo.
- Cache, CDN, reverse proxy và streaming SSR không làm lệch CSP header với HTML hoặc tái sử dụng nonce giữa các response.
- Không có `unsafe-inline` hoặc `unsafe-eval` ngoài ngoại lệ đã được phê duyệt và ghi nhận.
- Các đường dẫn hiển thị dữ liệu không tin cậy vẫn dùng output encoding và DOM API an toàn.

Nên kiểm thử trên các trình duyệt mục tiêu vì mức hỗ trợ và cách xử lý directive có thể khác nhau theo phiên bản CSP. Nếu cần hỗ trợ trình duyệt cũ, thiết kế fallback rõ ràng và đánh giá mức bảo vệ thực tế; không giả định mọi trình duyệt đều hiểu `strict-dynamic` hoặc các directive CSP mới. Giữ policy trong cấu hình triển khai có review, không để từng controller tự tạo policy khác nhau mà không có quy chuẩn chung.

## Checklist trước khi phát hành

- [ ] Xác định chính xác script inline nào thực sự cần thiết; chuyển phần còn lại sang file ngoài.
- [ ] Chọn nonce cho HTML động hoặc hash cho script tĩnh; chỉ kết hợp khi có nhu cầu rõ ràng.
- [ ] Nonce được sinh bằng nguồn ngẫu nhiên mật mã, đủ độ dài và mới cho mỗi response.
- [ ] Nonce trong CSP header khớp với thuộc tính của đúng các script được tin cậy.
- [ ] Hash được tính trên nội dung script chính xác và cập nhật cùng artifact phát hành.
- [ ] Không dùng `unsafe-inline` để mở rộng quyền script; không thêm `unsafe-eval` tùy tiện.
- [ ] Inline event handler được chuyển sang listener; `script-src-attr` được cấu hình phù hợp.
- [ ] Cache/CDN không tái sử dụng nonce hoặc làm lệch header và body.
- [ ] Script được cấp quyền không ghép dữ liệu không tin cậy vào mã hoặc DOM sink nguy hiểm.
- [ ] Có giai đoạn report-only, kiểm thử enforce và giám sát báo cáo vi phạm an toàn.

Nonce và hash cho phép giữ lại một số script inline có lý do rõ ràng mà vẫn duy trì CSP nghiêm ngặt. Hiệu quả phụ thuộc vào việc cấp quyền tối thiểu, quản lý chính xác vòng đời nonce/hash và giữ dữ liệu không tin cậy tách khỏi mã thực thi. Khi một script được cho phép chạy, mọi dữ liệu nó đọc và mọi DOM sink nó sử dụng vẫn phải được xử lý an toàn.
