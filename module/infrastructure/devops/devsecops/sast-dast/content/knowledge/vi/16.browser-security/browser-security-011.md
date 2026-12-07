# Đánh giá khả năng khai thác thực tế của cảnh báo phía trình duyệt

## 1. Một cảnh báo không đồng nghĩa với một lỗ hổng đã khai thác được

Trong **DAST (Dynamic Application Security Testing)**, các công cụ như **OWASP ZAP** thường ghi nhận những tín hiệu từ ứng dụng đang chạy: thiếu header bảo vệ, chính sách CORS rộng, cookie thiếu thuộc tính bảo vệ, phản hồi chứa dữ liệu đầu vào, hoặc một điểm có thể dẫn đến XSS. Trong **SAST (Static Application Security Testing)**, **Semgrep** và **CodeQL** có thể báo đường dữ liệu tới DOM sink nguy hiểm, lời gọi `innerHTML`, xử lý `postMessage` không kiểm tra origin hay cấu hình HTTP chưa chặt chẽ.

Tuy nhiên, ba nhận định sau **khác nhau về mức độ bằng chứng**:

1. **Cấu hình hoặc pattern có nguy cơ:** ví dụ thiếu `Content-Security-Policy` hoặc có lời gọi `innerHTML`.
2. **Đường khai thác có thể thực hiện:** có nguồn dữ liệu không đáng tin, sink có thể tới được, điều kiện trình duyệt và chính sách cho phép hành vi không mong muốn.
3. **Tác động đã chứng minh trong môi trường kiểm thử:** một tài khoản thử và trình duyệt được hỗ trợ quan sát hành vi trái chính sách với dữ liệu tổng hợp, không tác động hệ thống ngoài phạm vi.

Một trang thiếu CSP không tự chứng minh có XSS; một cookie thiếu `HttpOnly` không tự chứng minh có thể đọc cookie; `Access-Control-Allow-Origin: *` không tự động cho phép một website khác đọc dữ liệu yêu cầu cookie; một trường hiển thị ký tự đặc biệt không chứng minh mã script được thực thi. **Đánh giá khả năng khai thác** là bước nối giữa finding của công cụ và quyết định sửa lỗi dựa trên rủi ro.

Trong mô-đun **DEVSECOPS_SAST_DAST**, người học cần chọn đúng kỹ thuật: SAST cho đường mã và chính sách, DAST cho hành vi HTTP và trình duyệt thực; xác minh false positive, nêu rõ giới hạn coverage và đưa ca hồi quy vào CI/CD với **Semgrep, CodeQL, ZAP**.

**Mục tiêu học tập:** xác định các tiền điều kiện của finding phía trình duyệt; thiết kế thử nghiệm an toàn; phân biệt CSP, CORS, cookie, clickjacking, DOM XSS, `postMessage`, HSTS và mixed content; đánh giá tác động theo quyền, origin và dữ liệu; viết bằng chứng có thể tái hiện và security gate.

## 2. Khung đánh giá: nguồn điều khiển, đường tới sink, browser và tác động

Thay vì nhìn riêng severity do scanner gợi ý, nên mô tả một kịch bản bằng các câu hỏi:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Tài sản** | Dữ liệu/chức năng nào phải bảo vệ? | Hồ sơ tài khoản, token thử, thao tác chuyển vai trò |
| **Actor/attacker** | Ai có khả năng gửi hoặc sửa dữ liệu gì? | Anonymous, user thường, người sở hữu một liên kết ngoài site |
| **Entry/source** | Dữ liệu đi vào browser từ đâu? | URL query/hash, HTML phản hồi, API JSON, `postMessage`, third-party script |
| **Path/reachability** | Dữ liệu có tới đoạn mã liên quan trong phiên bản deploy không? | Handler có chạy sau login, branch/feature flag có mở? |
| **Sink/behavior** | Trình duyệt dùng dữ liệu như thế nào? | `innerHTML`, `eval`, DOM navigation, frame rendering, cookie sending |
| **Chính sách/guard** | Có encoding, sanitization, CSP, SOP, SameSite, authorization hay browser guard? | `textContent` thay `innerHTML`, `frame-ancestors`, kiểm tra `event.origin` |
| **Điều kiện khai thác** | Cần victim click, session, site khác origin, quyền tạo nội dung hay tương tác UI không? | Victim đang đăng nhập và mở URL chứa input |
| **Tác động** | Điều gì thực sự thay đổi hoặc lộ? | DOM bị đổi, nội dung riêng bị đọc, hành động ngoài ý muốn |
| **Bằng chứng** | Đã quan sát gì, trong môi trường nào? | Browser/version, request/response, DevTools, tài khoản thử |

```mermaid
flowchart TD
    A["Finding SAST/DAST"] --> B["Xác định asset, actor, source"]
    B --> C{"Dữ liệu/điều kiện tới được sink?"}
    C -- "Không/chưa rõ" --> D["Review path, auth, feature flag, scan coverage"]
    C -- "Có" --> E["Kiểm tra browser policy và runtime"]
    E --> F{"Có thể gây hành vi trái chính sách?"}
    F -- "Chưa chứng minh" --> G["NEEDS_REVIEW + điều kiện thiếu"]
    F -- "Có" --> H["PoC vô hại trên staging cô lập"]
    H --> I["Xác nhận tác động, quyền, scope"]
    I --> J["Triage severity + fix + regression"]
    D --> G
```

**Kết luận thực hành:** severity là **một quyết định từ ngữ cảnh**, không chỉ phép nhân tùy tiện giữa vài cờ header. Một finding có khả năng khai thác trong user context có dữ liệu nhạy cảm thường cần ưu tiên hơn một cảnh báo cấu hình chỉ áp dụng trên trang công khai không chứa dữ liệu; nhưng các biện pháp phòng thủ thiếu trên nhiều route có thể tạo **rủi ro mang tính hệ thống** cần xử lý.

## 3. Hiểu bối cảnh bảo mật trình duyệt trước khi kiểm tra

Để phân tích đúng, cần phân biệt các khái niệm:

### 3.1. Origin và site không giống nhau

**Origin** gồm bộ ba **scheme + hostname + port**. Hai URL chỉ cùng origin khi các thành phần tương ứng khớp; path không nằm trong định nghĩa origin.

```text
https://app.example.test            -> origin A
https://app.example.test:443        -> thường cùng origin A (cổng mặc định)
http://app.example.test             -> khác origin vì scheme
https://api.example.test            -> khác origin vì hostname
https://app.example.test:8443       -> khác origin vì port
```

**Site** theo mô hình cookie hiện đại thường xét *schemeful site* dựa trên scheme và registrable domain. `app.example.test` và `api.example.test` có thể **cùng site** nhưng **khác origin**. Điều này quan trọng vì **SameSite** của cookie và **CORS/SOP** giải quyết các ranh giới khác nhau.

### 3.2. SOP, CORS và Cookie gửi đi

**Same-Origin Policy (SOP)** giới hạn khả năng script của một origin đọc nội dung của origin khác. **CORS** là cơ chế để server chủ động cho phép một origin khác đọc một số response thông qua browser. CORS **không phải** hệ thống phân quyền backend và cũng **không phải** biện pháp chống CSRF đầy đủ.

Trình duyệt có thể **gửi** một số loại cross-origin request nhưng **không cho script đọc response** nếu thiếu CORS thích hợp. Cookie có được gửi hay không còn phụ thuộc `SameSite`, `Secure`, cấu hình fetch `credentials`, chính sách trình duyệt và các hạn chế liên quan. Vì thế cần tách câu hỏi **request có được gửi** và **script có đọc được response**.

### 3.3. Browser đang dùng có ý nghĩa

Hành vi thực tế phụ thuộc loại trình duyệt, phiên bản, CSP, extension, sandbox, bối cảnh `iframe`, chính sách chặn third-party cookies, HTTPS và cài đặt kiểm thử. Đừng suy từ một câu trả lời của `curl` rằng browser sẽ thực thi hay cho JavaScript đọc response. Phải xác minh trên **trình duyệt/phiên bản thuộc phạm vi sản phẩm hỗ trợ**.

## 4. Bốn mức bằng chứng khi triage một cảnh báo

| Mức | Bằng chứng đang có | Có thể kết luận | Chưa được kết luận |
|---|---|---|---|
| **A — static/config** | Semgrep/CodeQL báo `innerHTML`, ZAP báo thiếu header | Có điểm cần review | Đã có exploit hoặc dữ liệu bị lộ |
| **B — runtime reachability** | Route chạy, input xuất hiện ở DOM hoặc header thực | Đường đi có thể tới được | Sink gây tác động trái phép |
| **C — browser behavior** | Trong browser thử, marker vô hại kích hoạt hành vi không mong muốn | Điều kiện trình duyệt đã được chứng minh trên fixture | Mọi user/route/browser đều bị ảnh hưởng |
| **D — impact proof** | Có bằng chứng quyền/dữ liệu/side effect trái policy trên staging | Tác động cụ thể trong phạm vi đã thử | Tự động suy toàn bộ hệ thống có cùng mức rủi ro |

**Nên ghi rõ mức hiện tại** và điều kiện cần để nâng mức bằng chứng. Một finding có độ chắc chắn thấp vẫn có thể đáng ưu tiên nếu rủi ro tiềm năng lớn, nhưng không được gắn nhãn “đã khai thác thành công” khi chưa có quan sát tương ứng.

### 4.1. Mẫu ghi nhận finding

```yaml
finding_id: BROWSER-EXAMPLE-001
component: profile-preview
environment: isolated-staging
build: test-build-123
actor: synthetic-customer
source: query-parameter-preview
sink_or_behavior: DOM innerHTML
browser: supported-browser-and-version
observation_level: runtime-reachability
prerequisites:
  - viewer-opens-approved-test-url
  - profile-preview-route-enabled
evidence:
  - sanitized-request-response
  - dom-snapshot-with-synthetic-marker
limitations:
  - script-execution-not-confirmed
triage: NEEDS_REVIEW
```

Đây là **mẫu báo cáo nội bộ minh họa**, không phải file cấu hình chạy cho ZAP. Không đưa cookie/token thật, URL ký còn hiệu lực hoặc dữ liệu cá nhân vào artifact.

## 5. Ví dụ trọng tâm: từ DOM XSS sink tới khả năng khai thác

**DOM-based XSS** xảy ra khi JavaScript phía browser lấy dữ liệu có thể bị đối tượng không đáng tin kiểm soát và dùng theo cách tạo nội dung hoặc mã thực thi trái ý định ứng dụng. Không phải mọi `innerHTML` là lỗ hổng: nó có thể nhận một chuỗi tĩnh, nội dung đã được xử lý đúng ngữ cảnh, hoặc bị ràng buộc bởi cơ chế khác.

Ví dụ cố ý không an toàn trong một ứng dụng thử nghiệm:

```html
<div id="preview"></div>
<script>
  const params = new URLSearchParams(location.search);
  const text = params.get("preview") ?? "";
  document.getElementById("preview").innerHTML = text;
</script>
```

Ở đây:

- **Source:** `location.search`, do người tạo URL có thể kiểm soát.
- **Propagation:** `URLSearchParams.get("preview")`.
- **Sink:** `element.innerHTML` diễn giải text thành markup.
- **Điều kiện:** route được tải, script chạy, dữ liệu chưa được biến đổi thành text an toàn, browser không ngăn một hành vi cụ thể.

Để minh họa mà **không thực thi mã tấn công**, trước tiên dùng marker HTML không hoạt động:

```text
?preview=<strong data-test="synthetic-marker">TEST-ONLY</strong>
```

Nếu một phần tử `strong` thực sự xuất hiện trong DOM, có bằng chứng **HTML injection** qua sink, nhưng **chưa tự chứng minh JavaScript có thể thực thi** hoặc token có thể bị đọc. Muốn xác nhận phạm vi XSS trong phòng lab được phép, có thể sử dụng một phép kiểm **vô hại chỉ đổi marker trong tài liệu thử**, tuyệt đối không lấy cookie/dữ liệu của tài khoản thật. Bằng chứng cần ghi lại console, DOM và các CSP violations; browser protection có thể làm hai phép thử cho kết quả khác nhau.

### 5.1. Cách sửa cho dữ liệu cần hiển thị như text

```javascript
const params = new URLSearchParams(window.location.search);
const untrusted = params.get("preview") ?? "";
const preview = document.getElementById("preview");

// Dùng textContent nếu yêu cầu chỉ hiển thị văn bản.
preview.textContent = untrusted;
```

Nếu nghiệp vụ cần định dạng rich text, dùng **sanitizer đáng tin theo context** và chính sách cho phép thành phần/thuộc tính cụ thể; kiểm tra các thay đổi khi dependency được nâng cấp. **HTML escaping và URL encoding không thay thế nhau**: biện pháp phải phù hợp sink (HTML text, attribute, URL, JavaScript, CSS hoặc DOM).

### 5.2. Không chỉ nhìn response HTML

DOM XSS có thể lấy dữ liệu từ `location.hash`, `localStorage`, `postMessage` hoặc API JSON rồi gán vào DOM sau khi trình duyệt tải trang. Traditional Spider và passive scan chỉ nhìn response ban đầu có thể **không phát hiện** luồng này. Cần browser workflow/DevTools và SAST dataflow.

## 6. Phân biệt reflected XSS, stored XSS và DOM XSS

| Dạng | Điểm đi vào | Khi nào xuất hiện | Cần chứng minh |
|---|---|---|---|
| **Reflected XSS** | Query/form đưa vào HTTP response | Khi người dùng mở URL hoặc gửi form tương ứng | Input phản ánh vào context nguy hiểm và browser xử lý trái policy |
| **Stored XSS** | Nội dung được lưu trong hồ sơ, bình luận, mô tả | Khi người khác xem dữ liệu đã lưu | Attacker có quyền ghi dữ liệu, victim đọc, nội dung đi tới sink |
| **DOM XSS** | Browser source: URL, storage, message, API | Sau khi JavaScript xử lý dữ liệu | Source tới DOM sink, đường chạy và browser behavior |

Một finding **stored HTML injection** trên mục bình luận **không thể** được xác định chỉ bằng việc thấy text có dấu `<` trong database. Cần đánh giá **luồng xuất bản và rendering**: nếu trang dùng `textContent`, text hiển thị nguyên bản; nếu có sanitizer, cần xem policy và parser thực. Ngược lại, dữ liệu HTML do một tài khoản role thấp nhập có thể được xem bởi support/admin, nên **bối cảnh người nhận** quyết định tác động.

### 6.1. Browser protections làm gì?

`Content-Security-Policy`, Trusted Types (khi trình duyệt hỗ trợ), cookie `HttpOnly` và cách ly origin có thể **giảm phạm vi hoặc đường thực thi**, nhưng thường **không thay thế sửa source–sink lỗi**. XSS vẫn có thể gây thay đổi UI hoặc gửi request cùng origin bằng session người dùng, kể cả khi cookie `HttpOnly` ngăn đọc cookie qua `document.cookie`.

## 7. CSP: thiếu chính sách khác với khả năng vượt chính sách

**Content Security Policy (CSP)** giới hạn một số nguồn nội dung, script, frame và hành vi theo directive. ZAP có thể báo **CSP Header Not Set**, CSP quá rộng hoặc có `unsafe-inline`, nhưng phải đánh giá trên **response nào** và **kịch bản nào**.

| Tín hiệu | Giải thích đúng | Không được tự kết luận |
|---|---|---|
| Không có CSP | Thiếu một lớp phòng thủ chiều sâu | Đã có XSS khai thác được |
| `script-src 'unsafe-inline'` | Cho phép một số inline script, làm giảm một phần bảo vệ | Mọi nguồn input đều trở thành XSS |
| `script-src 'self'` | Giới hạn nguồn script theo origin | Mọi script dưới same origin đều đáng tin hoặc không có XSS |
| `default-src 'none'` | Mặc định chặn tài nguyên chưa được nới quyền | Các directive riêng không thể mở rộng |
| `Content-Security-Policy-Report-Only` | Ghi báo cáo vi phạm, không enforce chính sách đó | Hành vi đã bị chặn bởi report-only |
| Nonce/hash hợp lệ | Cho phép script cụ thể theo cơ chế CSP | Script đã cho phép chắc chắn an toàn |
| `require-trusted-types-for 'script'` | Bổ sung kiểm soát một số injection sinks ở browser hỗ trợ | Có tác dụng trên mọi browser và mọi sink |

Ví dụ cấu hình tham khảo cần tinh chỉnh theo ứng dụng:

```http
Content-Security-Policy: default-src 'none'; script-src 'self' 'nonce-TESTNONCE'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'
```

`TESTNONCE` chỉ là placeholder: nonce thực phải được sinh **không đoán được, theo từng response**, đặt đồng bộ lên script được phép và không cho attacker can thiệp. Không dùng chuỗi nonce tĩnh trong production. CSP với `nonce` có thể cần xem các chỉ thị hỗ trợ trình duyệt, tương thích SPA, script động và third-party resources; đừng sao chép nguyên mẫu trên rồi coi là cấu hình triển khai hoàn chỉnh.

### 7.1. Những câu hỏi để đánh giá exploitability

1. Response nào thiếu CSP: login, nội dung riêng tư, API JSON, static image hay trang HTML có input?
2. Có **source do attacker kiểm soát** đi đến HTML/JS sink không?
3. CSP hiệu lực có chặn hành vi đang kiểm thử không? Có nhiều header CSP hay report-only không?
4. Có ngoại lệ như `unsafe-inline`, host cho phép quá rộng, chèn script từ cùng origin do user upload không?
5. Browser nào áp dụng directive liên quan? Nội dung trong `iframe`/sandbox có policy bổ sung không?

**Sửa sink và kiểm soát HTML** là ưu tiên nếu có XSS thực; CSP tốt là lớp bảo vệ phụ trợ, không được xem là lời giải duy nhất cho mọi trường hợp.

## 8. CORS: phải tách gửi request khỏi đọc response

**CORS misconfiguration** thường bị đánh giá sai. Ví dụ response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Điều này **có thể hoàn toàn hợp lệ** nếu `portal.example.test` là origin được tin cậy thực sự, response được phép chia sẻ theo chính sách và server không phản chiếu origin tùy ý. Rủi ro xuất hiện khi ứng dụng cho một origin không đáng tin **đọc dữ liệu nhạy cảm** mà browser bình thường không nên chia sẻ.

### 8.1. Các tiền điều kiện để chứng minh đọc dữ liệu qua CORS

Một kịch bản khai thác có ý nghĩa phải kiểm tra:

1. **Origin đối thủ:** có một origin ngoài allowlist được kiểm soát trong phòng thử.
2. **Server policy:** response trả `Access-Control-Allow-Origin` phù hợp origin đó (không chỉ một header tĩnh ngẫu nhiên).
3. **Credential state:** dữ liệu cần đọc có xuất hiện khi request mang phiên hay không, và browser có gửi credential trong bối cảnh đó không.
4. **Browser enforcement:** trình duyệt cho script ở origin thử đọc response mà không bị CORS block.
5. **Sensitivity:** response thực sự chứa dữ liệu cần bảo vệ, không chỉ thông tin công khai.
6. **Phạm vi:** xác minh đúng endpoint, method, headers, preflight và browser hỗ trợ.

```mermaid
sequenceDiagram
    participant O as Origin thử nghiệm ngoài allowlist
    participant B as Browser với synthetic session
    participant A as API staging
    O->>B: Script test yêu cầu đọc API
    B->>A: Cross-origin fetch, Origin và credentials theo policy
    A-->>B: Response + CORS headers
    alt Browser cho phép đọc
        B-->>O: Chỉ marker dữ liệu tổng hợp
    else Browser chặn đọc
        B-->>O: CORS error, không có response body cho script
    end
```

**Không cần và không được dùng dữ liệu thật**: API staging có thể trả marker `SYNTHETIC_PRIVATE_DATA` cho account thử, và test chỉ xác minh marker có được JavaScript origin khác đọc hay không.

### 8.2. Những hiểu lầm thường gặp

- `Access-Control-Allow-Origin: *` **không** cho phép script đọc **credentialed response** khi `credentials: 'include'` cùng với wildcard; browser chặn tổ hợp này. Tuy nhiên wildcard có thể là vấn đề nếu **thông tin nhạy cảm không cần cookie** hoặc cơ chế auth/thiết kế khác khiến dữ liệu bị chia sẻ không đúng chủ ý.
- Header `Access-Control-Allow-Credentials: true` **không tự** tạo khai thác; cần origin được chấp nhận và phiên/response phù hợp.
- Nếu chỉ dùng `curl` thay `Origin` và nhìn header, chưa chứng minh browser sẽ gửi cookie hoặc cho script đọc nội dung.
- CORS **không chặn việc gửi** nhiều loại request; không được dùng nó thay cho CSRF defense hoặc kiểm tra quyền server-side.
- `Origin: null` có thể đến từ sandboxed hoặc opaque origins; không nên tùy tiện allow `null` cho dữ liệu riêng tư.

### 8.3. Chính sách CORS an toàn

Dùng **allowlist origin chính xác theo scheme/host/port**, giới hạn methods/headers cần thiết; không phản chiếu origin tùy ý và không chấp nhận suffix/substring không an toàn. Với response phụ thuộc origin, xem xét `Vary: Origin` để tránh cache dùng sai chính sách. Đừng lấy quy tắc “cùng domain” làm thay thế kiểm tra origin cụ thể.

## 9. Cookie flags và khả năng khai thác thực tế

Các thuộc tính cookie thường được scanner kiểm tra gồm `Secure`, `HttpOnly` và `SameSite`. Thiếu một thuộc tính là **phát hiện cấu hình hoặc defense-in-depth**, nhưng cần hỏi cookie đó mang **ý nghĩa gì**.

| Thuộc tính | Vai trò | Đánh giá đúng ngữ cảnh |
|---|---|---|
| `Secure` | Giới hạn gửi cookie qua kết nối bảo mật, theo quy tắc trình duyệt | Quan trọng với session cookie; không tự chứng minh có MITM nếu thiếu |
| `HttpOnly` | Ngăn JavaScript đọc/ghi cookie qua một số API như `document.cookie` | Cookie tracking không nhạy cảm có thể có yêu cầu khác; XSS vẫn nguy hiểm khi HttpOnly bật |
| `SameSite=Lax` | Giảm gửi cookie trong một số luồng cross-site, vẫn cho một số điều hướng top-level an toàn | Không thay CSRF token và không bảo vệ mọi cross-origin/same-site subdomain |
| `SameSite=Strict` | Hạn chế cross-site mạnh hơn, có thể ảnh hưởng workflow | Cần kiểm tra login redirect, liên kết từ ngoài và UX |
| `SameSite=None; Secure` | Cho phép các trường hợp cross-site cần thiết ở browser hỗ trợ | Đòi hỏi đánh giá third-party context, CSRF và chính sách cookie |
| `Domain` / `Path` | Quy định phạm vi gửi cookie | Domain rộng có thể tăng bề mặt subdomain; Path không phải bảo vệ quyền |
| `__Host-` prefix | Đòi hỏi các điều kiện cookie chặt trong browser hỗ trợ | Có ích với session cookie, không thay auth/CSRF/authorization |

Ví dụ minh họa cho **session cookie**:

```http
Set-Cookie: __Host-session=TEST-PLACEHOLDER; Path=/; Secure; HttpOnly; SameSite=Lax
```

Với prefix `__Host-`, cookie cần `Secure`, `Path=/`, không có `Domain` và phải được thiết lập từ nguồn bảo mật theo quy tắc browser hỗ trợ. Giá trị thật của session **không được đưa vào log hoặc tài liệu**.

### 9.1. Phải kiểm tra loại cookie

Thiếu `HttpOnly` trên cookie UI theme không cùng ý nghĩa với session cookie xác thực. Thiếu `Secure` trên cookie session có thể đáng ưu tiên, nhưng để khẳng định **lộ cookie qua mạng** cần mô hình threat và đường truyền thực tế. **HttpOnly không ngăn XSS thực hiện request cùng origin**; nó chủ yếu giảm khả năng script lấy trực tiếp giá trị cookie.

### 9.2. SameSite và CSRF: phân tích theo workflow

SameSite phụ thuộc site và loại navigation/request. Browser hiện đại có chính sách mặc định khi thiếu SameSite nhưng **không nên dựa vào mặc định** cho security-critical flows; khác biệt phiên bản/bối cảnh có thể quan trọng. Với hành động thay đổi trạng thái, sử dụng **CSRF token, kiểm tra Origin/Referer khi phù hợp, method đúng và kiểm tra quyền** thay vì chỉ đặt SameSite.

## 10. Clickjacking: thiếu frame protection có phải khai thác được?

Clickjacking là kịch bản một trang khác **nhúng** giao diện ứng dụng nhạy cảm vào frame rồi dụ người dùng thực hiện tương tác ngoài ý muốn. Scanner có thể báo thiếu `X-Frame-Options` hoặc CSP `frame-ancestors`.

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

Hai cơ chế cung cấp kiểm soát nhúng trang theo cách khác nhau. Với browser hiện đại, **CSP `frame-ancestors`** là lựa chọn linh hoạt; `X-Frame-Options` giúp cho một số khả năng tương thích nhưng không hỗ trợ policy đa origin linh hoạt tương đương. Cấu hình cần nhất quán nếu ứng dụng cố ý cho một portal tin cậy nhúng trang.

**Thiếu frame header không tự chứng minh clickjacking thành công.** Cần xem:

1. Trang có thực sự được browser nhúng bởi một origin ngoài allowlist không?
2. Có **hành động nhạy cảm thực sự qua giao diện** hay chỉ là trang thông tin tĩnh?
3. Người dùng cần đang login, cần click, drag, xác nhận hay MFA?
4. Có `frame-ancestors` ở response thực, CSP report-only, hoặc sandbox không?
5. Kiểm thử có thể minh họa tương tác **vô hại** trên trang test không, tránh thao tác thanh toán/xóa thật?

```html
<!-- Chỉ dùng trong phòng lab có quyền với trang thử vô hại. -->
<iframe
  src="https://staging.example.test/synthetic-settings"
  title="Browser framing test"
  width="600"
  height="400">
</iframe>
```

Nếu iframe hiển thị, mới có bằng chứng **khả năng nhúng** trong bối cảnh thử. Chưa có bằng chứng **đánh lừa thao tác** hoặc tác động nghiệp vụ. Phép kiểm nên dừng ở chứng cứ tương tác không gây thay đổi nhạy cảm, và cần ghi các ràng buộc.

## 11. postMessage: origin và schema dữ liệu quyết định rủi ro

`window.postMessage` dùng để giao tiếp giữa các window/frame, kể cả khác origin. Rủi ro xuất hiện khi một handler **tin mọi message** và dùng dữ liệu để điều hướng, tạo DOM hoặc thay đổi trạng thái; hoặc khi trang **gửi dữ liệu nhạy cảm tới origin quá rộng**.

Ví dụ handler cố ý thiếu guard:

```javascript
// CỐ Ý KHÔNG AN TOÀN: không kiểm tra origin và cấu trúc dữ liệu.
window.addEventListener("message", (event) => {
  const payload = event.data;
  document.getElementById("notice").innerHTML = payload.text;
});
```

Ở đây:

- **Source:** `event.data` từ cửa sổ có khả năng gửi message tới target.
- **Missing validation:** không kiểm tra `event.origin`, nguồn gửi khi cần, schema/type của data.
- **Sink:** `innerHTML` dùng text không tin cậy.
- **Exploitability:** cần xác minh cửa sổ bên ngoài có thể giữ reference tới target, gửi đúng message, handler chạy và browser thực sự diễn giải dữ liệu theo cách có tác động.

### 11.1. Handler an toàn hơn cho dữ liệu văn bản

```javascript
const allowedOrigin = "https://portal.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;

  const data = event.data;
  if (
    !data ||
    typeof data !== "object" ||
    data.type !== "showNotice" ||
    typeof data.text !== "string" ||
    data.text.length > 200
  ) {
    return;
  }

  document.getElementById("notice").textContent = data.text;
});
```

Nếu hệ thống có nhiều cửa sổ được phép cùng origin, có thể cần kiểm tra thêm `event.source` hoặc cơ chế correlation/nonce tùy threat model. **Kiểm tra origin không tự đảm bảo data đúng schema**; ngược lại, data hợp lệ về schema không khiến origin đáng tin. Không so origin bằng `endsWith("example.test")` vì có thể chấp nhận host giả.

Khi **gửi** dữ liệu, dùng `targetOrigin` cụ thể cho thông tin riêng tư, tránh `"*"` nếu không có lý do rõ ràng. Kiểm tra origin của đối tác và bối cảnh sandbox; `event.origin === "null"` không phải một allowlist an toàn chung.

## 12. Open redirect và điều hướng: tác động phụ thuộc chuỗi lạm dụng

Một API có thể nhận tham số `next` để đưa người dùng về trang mong đợi sau login:

```text
/login?next=/dashboard
```

Nếu server/client chuyển hướng tới mọi URL ngoài site mà không kiểm tra, scanner có thể báo **open redirect**. Đây là điểm cần xử lý, nhưng **mức rủi ro phụ thuộc nơi nó được dùng**: liệu link có được gửi từ domain tin cậy, có phục vụ phishing, có tham gia luồng OAuth redirect hoặc có làm lộ token/secret qua URL không?

Biện pháp thường có:

- Chỉ cho **relative paths** theo allowlist hoặc map các đích hợp lệ bằng server-side route IDs.
- Nếu cần absolute URL, kiểm tra **origin chính xác** và scheme theo policy; không kiểm tra substring/suffix đơn giản.
- Không đưa token, authorization code, session ID hoặc dữ liệu nhạy cảm vào query rồi chuyển sang origin khác.
- Với OAuth/OIDC, áp **redirect URI validation** theo quy tắc của nhà cung cấp; không suy “redirect bất kỳ” là có thể đánh cắp code khi chưa biết cấu hình thực.

**Thử nghiệm:** dùng một URL đích **thuộc phòng lab và không chứa dữ liệu thật** để xem browser có điều hướng ngoài allowlist không. Đừng gắn điểm severity cao tự động chỉ vì endpoint trả `302`; redirect nội bộ hợp lệ là chức năng bình thường.

## 13. Mixed content, HTTPS, HSTS và bề mặt tải tài nguyên

Một trang được tải qua HTTPS nhưng gọi tài nguyên HTTP có thể xuất hiện cảnh báo **mixed content**. Tác động phụ thuộc **loại tài nguyên**, browser behavior và đường truyền:

| Cảnh báo | Cần kiểm tra | Lưu ý |
|---|---|---|
| HTTPS page tải script qua HTTP | Browser có chặn active mixed content? | Hành vi phụ thuộc loại request và browser; thiết kế cần tải script qua HTTPS |
| HTTPS page tải ảnh HTTP | Browser có tự upgrade/chặn không? | Không coi mọi mixed content có cùng mức tác động |
| Thiếu HSTS | Origin có yêu cầu browser luôn dùng HTTPS không? | Thiếu header không tự chứng minh traffic đã bị chặn/đọc |
| HTTP → HTTPS redirect | Có đường đi qua HTTP ban đầu không? | Redirect không tương đương HSTS từ lần truy cập đầu |
| TLS/cert errors | Trình duyệt có chấp nhận kết nối không? | Scan với kiểm tra cert tắt có thể khác runtime |
| Script từ CDN | Dependency được tin cậy, kiểm soát nguồn như thế nào? | SRI và quản trị nguồn bổ sung phòng thủ |

**HSTS** được browser áp dụng sau khi nhận header hợp lệ qua HTTPS; việc bảo vệ **truy cập đầu tiên** có thể cần cơ chế preload theo điều kiện riêng. `includeSubDomains` và `preload` có tác động vận hành lớn, nên không bật mù quáng cho domain có subdomain chưa hỗ trợ HTTPS. HSTS **không sửa XSS** và không tự xác thực mọi nội dung third-party.

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Đây là ví dụ cho domain **đã được kiểm kê subdomain** và chấp thuận policy, không phải cấu hình khuyến nghị áp dụng tùy tiện. Trên staging có hostname khác và mục tiêu kiểm thử riêng, chọn giá trị theo hệ thống.

## 14. Referrer-Policy, SRI, Permissions-Policy: đánh giá dựa trên dữ liệu

Nhiều cảnh báo phía trình duyệt là **thiếu cơ chế phòng thủ chiều sâu**, nhưng phải xác định chúng có bảo vệ dữ liệu hoặc chức năng nào.

### 14.1. Referrer-Policy và dữ liệu trong URL

`Referrer-Policy` kiểm soát lượng thông tin `Referer` được gửi khi điều hướng/tải tài nguyên. Với URL có chứa mã định danh nhạy cảm, token tạm hoặc thông tin người dùng, chính sách không phù hợp có thể góp phần làm rò URL. Ví dụ:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Mức bảo vệ cần căn theo sản phẩm. **Không đặt secret vào URL** vẫn là nguyên tắc ưu tiên vì URL có thể đi vào history, log, analytics, copy/paste ngay cả khi Referrer-Policy đã chặt. Khi đánh giá, xem **URL thực**, outbound navigation, browser và policy hiệu lực.

### 14.2. Subresource Integrity (SRI)

Với một số external static resources, `integrity` cho phép browser kiểm tra nội dung được tải khớp hash mong đợi. Nó hữu ích với script/style phiên bản cố định, nhưng không phải lúc nào cũng áp dụng cho script thay đổi động hay toàn bộ chuỗi third-party. Thiếu SRI có thể là finding cần review **dependency trust/supply chain**, chưa tự chứng minh thư viện đã bị thay đổi.

### 14.3. Permissions-Policy

`Permissions-Policy` giới hạn hoặc quản lý việc dùng một số browser capabilities trong tài liệu/iframe. Cần xem ứng dụng có dùng camera, microphone, geolocation, fullscreen hoặc tính năng liên quan không. Thiếu header trên một trang tĩnh không chứng minh dữ liệu camera bị đọc; browser vẫn có permission prompts và origin restrictions.

## 15. Các cảnh báo HTTP header phải gắn với response cụ thể

Không phải mọi response đều cần giống nhau. Trang HTML, API JSON, ảnh tĩnh, file người dùng upload, redirect và trang lỗi có threat model khác nhau.

| Response | Finding thường thấy | Cần đánh giá |
|---|---|---|
| Trang HTML có input | CSP, XSS, clickjacking, mixed content | Source–sink, session, user interaction, script execution |
| API JSON cần login | CORS, cache, content type, data exposure | Origin được đọc, auth/session, dữ liệu nhạy cảm |
| Cookie response | Secure, HttpOnly, SameSite, Domain/Path | Cookie này có phải session và dùng để làm gì? |
| Trang login | HSTS, CSP, framing, redirect | Thủ tục đăng nhập, callback, content scripts |
| Tệp user upload | MIME, `nosniff`, Content-Disposition, origin isolation | Nội dung có được render như HTML/SVG không? |
| Redirect `3xx` | Location, cache, HSTS | Đích được phép, token trong URL, external flow |
| Trang lỗi | CSP, debug info, cache | Có lộ thông tin/HTML chưa escape? |

Một scanner có thể báo thiếu header trên **một vài response duy nhất**; phải kiểm tra đường deploy, reverse proxy/CDN và scope để biết đó là cấu hình **toàn site** hay ngoại lệ hợp lệ. Không tự chỉnh header globally nếu sẽ phá chức năng embedding/OAuth/browser mà chưa review.

## 16. Threat model và kịch bản khai thác có thể tái hiện

### 16.1. Vai trò và quyền của attacker

| Kịch bản | Attacker kiểm soát gì? | Victim phải làm gì? | Bằng chứng cần có |
|---|---|---|---|
| Reflected/DOM injection | Query/hash/link | Mở URL thử | DOM behavior trong browser |
| Stored injection | Nội dung của account có quyền ghi | Xem trang có dữ liệu đã lưu | Source role thấp → viewer role khác |
| CORS data read | Origin riêng trong lab và script | Browser có phiên/điều kiện phù hợp | Đọc marker private qua JS từ origin thử |
| Clickjacking | Trang nhúng iframe trong lab | Tương tác UI trong frame | Frame allowed và action có thể bị ảnh hưởng |
| postMessage | Message từ window khác origin | Target window mở/nhận message | Handler nhận và xử lý message trái policy |
| Open redirect | URL đích trong parameter | Người dùng follow link | Điều hướng ngoài allowlist |
| Cookie risk | Bối cảnh giao tiếp của cookie | Tùy threat model | Thuộc tính cookie và cơ hội rò/CSRF thực |
| Mixed content | Đường mạng/tài nguyên HTTP | Tải trang trong browser | Resource tải/chặn và tính nhạy cảm |

**Không cần dựng kịch bản gây hại thật** để xác minh browser behavior. Dùng tài khoản và marker tổng hợp, route vô hại, chức năng test-only, test origin thuộc quyền của nhóm và giới hạn request. Không thử chiếm cookie, lấy dữ liệu người khác, gửi thao tác nhạy cảm hoặc tương tác với môi trường ngoài scope.

### 16.2. Khả năng khai thác khác xác suất bị khai thác

Một kịch bản có thể **technically feasible** nhưng đòi hỏi nhiều tiền điều kiện (victim login, mở URL, bật feature, điều khiển một origin đã được allowlist). Một kịch bản khác xảy ra tự động trên dashboard cho mọi user nên phơi bày hơn. Báo cáo nên tách **feasibility**, **exposure** và **impact**, tránh dùng từ “không thể khai thác” chỉ vì lab chưa thỏa một điều kiện.

## 17. Thực hành đọc bằng chứng với DevTools và ZAP

### 17.1. Preflight

1. Kiểm tra host là **staging/test được phép**, có dữ liệu tổng hợp và account đúng role/tenant.
2. Ghi **commit/build**, phiên bản ZAP, trình duyệt được hỗ trợ và cấu hình CSP/CORS/cookie trước test.
3. Kiểm tra xác thực bằng endpoint như `/api/me` nếu luồng cần session.
4. Phân biệt trang server-rendered với **SPA/DOM route**; thiết kế workflow để thật sự kích hoạt handler.
5. Lập danh sách scope host/path/method, giới hạn thời gian và request, tách browser profile nếu cần.

### 17.2. Quan sát bằng Browser DevTools

| Tab/nguồn | Nhìn gì | Không đủ để kết luận |
|---|---|---|
| **Network** | URL, redirects, `Origin`, CORS headers, cookies, response, status | CORS headers tồn tại không bảo đảm JS đọc được |
| **Console** | CSP violations, CORS errors, script errors | Không có console error không chứng minh code an toàn |
| **Elements / DOM** | Input biến thành text, HTML hay node/attribute | Có node HTML chưa chắc đã có script execution |
| **Application / Cookies** | Secure, HttpOnly, SameSite, Domain, Path, storage | Cookie tồn tại không có nghĩa session còn hiệu lực |
| **Sources / breakpoints** | Source–sink runtime và branch thực sự chạy | Một trace không đại diện mọi route/role |
| **Security** | TLS, origin và tài nguyên bị chặn | TLS hợp lệ không chứng minh không XSS/CSRF |

Ghi ảnh/trace có kiểm soát và **redact cookie, Authorization, signed URLs, personal data**. Browser logs có thể chứa dữ liệu riêng của fixture; không đưa bản thô lên artifact công khai.

### 17.3. ZAP dùng ở đâu?

ZAP có thể thu và phân tích request/response, passive scan HTTP headers/cookies/CORS, và thực hiện các phép kiểm chủ động trong phạm vi được phép. **Traditional Spider** khám phá URL theo nội dung nhận được; với DOM-based behaviors cần browser/AJAX crawling hoặc test harness để chạy JavaScript. Một alert passive không tự chứng minh bối cảnh exploit.

Ví dụ baseline trên staging được phép, **không kèm login/context ở lệnh minh họa**:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

ZAP Baseline thường dùng spider và **passive scanning**; nó không tự xác thực DOM XSS, clickjacking interaction, browser credentialed CORS hoặc mọi policy nghiệp vụ. Request spider vẫn có thể gây side effect nếu ứng dụng dùng GET sai thiết kế. Cần context/exclude/giới hạn trước khi chạy trên hệ thống thật; không coi report `0 alerts` là `0 vulnerabilities`.

## 18. Semgrep và CodeQL trong điều tra cảnh báo trình duyệt

### 18.1. Các cặp source–sink đáng kiểm tra

| Tình huống | Source | Sink / behavior | Câu hỏi review |
|---|---|---|---|
| DOM XSS | `location.search/hash`, API JSON, `event.data` | `innerHTML`, `insertAdjacentHTML`, `document.write` | Có sanitization đúng context? |
| Dynamic code execution | User-controlled string | `eval`, `Function`, string timers | Dữ liệu có thật sự do caller điều khiển? |
| Unsafe navigation | `next` query, message | `location.href`, `window.open` | Có allowlist URL/origin? |
| postMessage | `event.origin`/`event.data` | DOM update, API call, storage | Có kiểm tra origin, schema, source? |
| Client-side auth state | localStorage, query, API data | Role flag/UI controls | Server có xác thực và phân quyền độc lập? |
| CSP/header config | Server/middleware/proxy | HTTP response header | Policy có hiệu lực ở production path không? |
| Cookie config | Session middleware | `Set-Cookie` | Thuộc tính đúng cho cookie nhạy cảm? |

Một pattern tĩnh không giải thích đủ mọi **khả năng khai thác trong browser**. CodeQL có thể phân tích data flow trong JS/TS và một số framework tùy query, nhưng DOM injection có thể thông qua thư viện, template engine hoặc HTML sanitization chưa được model. Semgrep có thể dùng rule cấu trúc/taint, nhưng một lời gọi `innerHTML` chứa chuỗi constant không nên bị xem như XSS đã chứng minh.

### 18.2. Rule Semgrep minh họa để tìm điểm cần review

```yaml
rules:
  - id: javascript-review-innerhtml-assignment
    languages: [javascript, typescript]
    severity: WARNING
    message: Review nguồn dữ liệu, ngữ cảnh và sanitizer trước innerHTML.
    pattern: $ELEMENT.innerHTML = $VALUE
```

Lệnh ví dụ:

```bash
semgrep scan --config rules/browser-dom-review.yml \
  --json --output browser-dom-review.json .
```

Đây là **rule review-entrypoint**, không khẳng định XSS. Nó có thể báo false positive với chuỗi tĩnh hoặc HTML đã được sanitize đúng; có thể bỏ sót `insertAdjacentHTML`, DOM APIs khác, framework template hoặc wrappers. Người triage cần xem **dữ liệu attacker kiểm soát**, tính khả thi và **browser policy**, sau đó kiểm chứng trên staging.

### 18.3. Dataflow với CodeQL

Ví dụ đường cần xác minh:

```text
URL query ?preview=...
  → URLSearchParams.get("preview")
  → viewModel.setPreview(...)
  → component.render()
  → HTMLElement.innerHTML
  → browser DOM interpretation
```

CodeQL có thể giúp tìm các quan hệ theo **model tĩnh**; không tự chứng minh browser đã thực thi hành vi nào. Cần kiểm tra route được deploy, feature flag, sanitizer/Trusted Types, CSP hiệu lực, các branch guard và browser runtime. Nếu thư viện được bọc trong helper nội bộ, có thể cần bổ sung model hoặc code review.

## 19. Phân biệt false positive, false negative và blocked verification

| Finding | Diễn giải có thể | Cách xác minh |
|---|---|---|
| Semgrep báo `innerHTML` | Dữ liệu có thể là literal an toàn hoặc đã sanitize | Trace source/transform/sink, browser marker |
| ZAP báo thiếu CSP | Thiếu defense-in-depth, chưa biết có injection không | Response scope và đường input–sink |
| ZAP báo CORS rộng | Endpoint có thể công khai hoặc browser chặn credentialed wildcard | Browser test origin riêng, auth/credentials, sensitivity |
| Cookie thiếu HttpOnly | Cookie có thể là preference, không phải session | Tên/nguồn/ý nghĩa cookie; tránh lộ value |
| Cookie SameSite=None | Có thể cần tích hợp cross-site hợp lệ | CSRF policy, workflow và browser behavior |
| Thiếu X-Frame-Options | `frame-ancestors` có thể đang enforce | Kiểm tra header hiệu lực và iframe thử |
| `postMessage` thiếu origin check | Handler có thể không chạm sink nhạy cảm | Schema, nguồn message, action thực |
| Browser báo CORS error | Browser chặn đọc response, không phải lỗ hổng được khai thác | Network, JS exception và CORS headers |
| CSP violation | Hành vi cụ thể bị browser chặn | Phân biệt enforced CSP với report-only |
| Không có ZAP finding ở SPA | Scanner chưa chạy workflow JS | Browser crawl/E2E, API inventory |
| Không tái hiện XSS | Có thể do sanitizer, CSP, route không tới được | Ghi rõ điều kiện đã thử, không kết luận tuyệt đối |
| Login/session lỗi | Test không tới bề mặt mong muốn | `BLOCKED` cho ca cần user đã xác thực |

### 19.1. Trạng thái triage minh bạch

- **CONFIRMED:** đủ bằng chứng browser behavior và tác động trái chính sách trong scope.
- **FALSE_POSITIVE:** phát hiện của công cụ không áp dụng ở đường/điều kiện đã chứng minh, có lý do kỹ thuật.
- **NEEDS_REVIEW:** chưa rõ nguồn input, policy, browser, vai trò hoặc tác động.
- **BLOCKED:** không chạy được ca cần thiết vì thiếu session, fixture, môi trường hoặc công cụ.
- **MITIGATED/DEFENSE_IN_DEPTH:** cấu hình giảm rủi ro hoặc guard có hiệu lực, nhưng có thể còn công việc hardening.

Các trạng thái này là **quy ước triage minh họa**, không phải mã trạng thái mặc định của mọi scanner. Đừng ghi `FALSE_POSITIVE` chỉ vì không tái hiện sau một lần thử thiếu dữ liệu, hoặc vì browser khác chặn hành vi chưa kiểm tra trong browser mục tiêu.

## 20. Ưu tiên sửa lỗi dựa trên tác động và vùng phơi bày

Khi đội có nhiều finding, nên ưu tiên bằng các tiêu chí nhất quán:

| Tiêu chí | Câu hỏi thực tế |
|---|---|
| **Attack prerequisites** | Cần anonymous access, user thường, victim click hay điều kiện hiếm? |
| **Reachability** | Route/sink tồn tại trên bản triển khai và có nguồn attacker kiểm soát? |
| **Browser enforcement** | SOP/CORS/CSP/SameSite/sandbox có chặn hành vi thử không? |
| **Asset sensitivity** | Có dữ liệu tài khoản, thao tác tài chính, quyền quản trị hay chỉ thông tin công khai? |
| **Blast radius** | Một widget, một tenant, nhiều role hay toàn application origin? |
| **Detection confidence** | Static pattern, runtime marker hay impact proof có oracle? |
| **Compensating controls** | Sanitizer, authz server, CSP, isolation, user confirmation có tác dụng không? |
| **Remediation scope** | Sửa một sink, một middleware, toàn bộ policy hoặc pipeline third-party? |

Ví dụ:

- **Finding A:** DOM XSS đã chứng minh bằng marker vô hại trên trang mà user thường có thể tạo nội dung, được nhân viên hỗ trợ xem; scope và tác động rõ → cần ưu tiên cao theo policy.
- **Finding B:** thiếu `X-Frame-Options` trên một trang HTML tĩnh nhưng `frame-ancestors 'none'` đang enforce → không được xếp ngang A chỉ vì cùng nhãn “browser security”.
- **Finding C:** CORS phản chiếu origin ngoài allowlist trên endpoint riêng tư, browser thử có thể đọc marker riêng của user thử → bằng chứng tác động mạnh hơn phát hiện header đơn thuần.
- **Finding D:** session cookie thiếu `Secure` → cần sửa cấu hình defense-in-depth, nhưng không bịa bằng chứng MITM thực tế từ một header.

Không cần áp một bảng “điểm = 9.5” nếu chưa xác định tiêu chuẩn của tổ chức. Nếu dùng CVSS hay hệ thống severity khác, phải dựa vào **điều kiện thực tế và phạm vi chứng minh**, không chỉ tên rule.

## 21. Mẫu báo cáo triage có thể kiểm toán

Một finding tốt trả lời đủ **cái gì, ở đâu, ai điều khiển, điều gì cần xảy ra và đã quan sát gì**.

```yaml
id: BRWS-011-CASE
title: DOM markup injection in synthetic preview
module: DEVSECOPS_SAST_DAST
environment: staging-isolated
commit: example-commit-sha
browser: supported-browser-version
actor: synthetic-customer-a
route: /profile/preview
source: query.preview
sink: innerHTML
scope: approved-test-origin-only
prerequisites:
  - preview-route-enabled
  - browser-loads-test-url
positive_control: plain-text-rendering-confirmed
observed:
  - synthetic-markup-becomes-dom-node
not_yet_proven:
  - script-execution
  - private-data-access
tool_evidence:
  - semgrep-review-rule
  - browser-dom-snapshot
  - zap-sanitized-http-record
decision: NEEDS_REVIEW
next_action: confirm-browser-impact-with-approved-inert-marker
owner: appsec-reviewer
```

**Không ghi dữ liệu sai sự thật:** nếu mới thấy HTML injection, chưa được ghi “XSS khai thác thành công”. Nếu finding đã chứng minh tác động, mô tả dữ liệu test cụ thể và cơ chế, nhưng không lưu payload trích xuất token hay dữ liệu nhạy cảm.

### 21.1. Các dấu hiệu nhận biết một bằng chứng thiếu

- Ảnh chụp header `CORS` nhưng không có test trong browser.
- Mã JavaScript có `innerHTML` nhưng không biết source và route nào gọi nó.
- Một popup bất ngờ nhưng không rõ có phải dữ liệu attacker điều khiển không.
- Cookie flag trên cookie không phải session nhưng severity gán như cookie xác thực.
- `iframe` hiển thị trang vô hại nhưng báo cáo khẳng định đã clickjacking thao tác chuyển tiền.
- `0 alerts` từ ZAP Baseline nhưng dashboard SPA yêu cầu login và chưa được crawl.
- CSP report-only được diễn giải thành cơ chế ngăn script đã hoạt động.

## 22. CI/CD: thêm browser verification chứ không chỉ chạy scanner

Pipeline DevSecOps có thể triển khai:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL"]
    B --> C["Build + unit/integration tests"]
    C --> D["Deploy staging, synthetic accounts"]
    D --> E["ZAP passive scan + header/cookie checks"]
    E --> F["Browser workflow/DevTools/E2E tests"]
    F --> G["Triaging source→sink, CSP, CORS, role"]
    G --> H{"Đủ preflight và coverage?"}
    H -- "Không" --> X["BLOCKED / NEEDS_REVIEW"]
    H -- "Có" --> I["Xác minh tác động và regression tests"]
    I --> J{"Có lỗi mức chặn đã chứng minh?"}
    J -- "Có" --> K["FAIL: fix và rerun"]
    J -- "Không" --> L["Lưu evidence + đánh giá release"]
```

| Bước | Kiểm tra | Điều kiện báo lỗi/block |
|---|---|---|
| **SAST** | Rule/query chạy trên đúng source, sink, thư viện | Không chạy được/thiếu model quan trọng → review |
| **Header checks** | CSP, CORS, cookie flags, HSTS, frame policy trên route quan trọng | Sai policy hoặc không có response hợp lệ |
| **Auth preflight** | Test account/role/tenant và session | `BLOCKED` nếu login lỗi hoặc nhầm actor |
| **DOM E2E** | Data test đến đúng DOM sink qua workflow JS | Không reach route/sink → incomplete, không giả PASS |
| **CORS browser tests** | Origin thử và credentials policy, đọc marker nhạy cảm tổng hợp | Đọc marker trái policy → FAIL |
| **Clickjacking tests** | Frame policy trên trang có hành động nhạy cảm | Frame nhúng trái policy → needs assessment/FAIL theo oracle |
| **Cookie/CSRF tests** | Cookies cho session, hành động thay đổi trạng thái | Token/CSRF guard sai → FAIL theo test cụ thể |
| **Regression gate** | Fix được xác minh trên browser có hỗ trợ | Không lặp lại finding, không phá workflow hợp lệ |

### 22.1. Đừng để pipeline xanh giả

Một file báo cáo ZAP được tạo không chứng minh JavaScript đã chạy trong browser. Nếu route yêu cầu user đã đăng nhập, hoặc `fetch` cross-origin bị thử bằng `curl` thay vì browser, **điều kiện test chưa đủ**. Gắn `BLOCKED/INCOMPLETE` và yêu cầu workflow/harness bổ sung; không hạ finding thành false positive do thiếu điều kiện.

### 22.2. Quản trị dữ liệu và công cụ

- Chỉ dùng **staging được phép**, marker tổng hợp và account test quyền tối thiểu.
- Có allowlist origin/path/method; không gửi traffic ra hệ thống của bên thứ ba nếu chưa được phép.
- Giới hạn request, concurrency, thời gian; tách browser profile và token giữa các run.
- Pin phiên bản trình duyệt, ZAP, Semgrep/CodeQL, rule pack; ghi commit/build để tái hiện.
- Redact session cookies, bearer tokens, signed URLs, dữ liệu cá nhân trước khi lưu artifact.
- Khi browser automation lỗi, không chuyển `test skipped` thành `PASS`.
- Dùng regression test cho **source–sink, header policy và end-to-end behavior** sau khi sửa.

## 23. Bài thực hành: phân loại bốn cảnh báo phía trình duyệt

Một nhóm kiểm thử ứng dụng staging có những bằng chứng sau:

```text
A. /profile/preview:
   Semgrep: element.innerHTML = value lấy từ URL query
   DevTools: marker <strong>TEST</strong> xuất hiện như một node HTML
   CSP: script-src 'self' (enforced)

B. /api/profile:
   ZAP: Access-Control-Allow-Origin: *
   API: dữ liệu profile chỉ xuất hiện với session cookie
   Chưa chạy một bài test fetch credentials trong browser khác origin

C. /billing/settings:
   ZAP: thiếu X-Frame-Options
   Response: Content-Security-Policy: frame-ancestors 'none'
   Browser thử: iframe từ origin ngoài bị chặn

D. /account:
   ZAP: cookie preference_theme thiếu HttpOnly
   Cookie session: __Host-session có Secure; HttpOnly; SameSite=Lax
   Không có bằng chứng preference_theme mang quyền hoặc secret
```

### 23.1. Nhiệm vụ

1. Xác định **mức bằng chứng A/B/C/D** của mỗi trường hợp theo phần 4, không chỉ nhìn severity scanner.
2. Với A, giải thích vì sao HTML marker tới DOM chưa tự chứng minh script execution. Đề xuất cách sửa source–sink.
3. Với B, viết tiền điều kiện để đánh giá có thể đọc dữ liệu riêng qua browser hay không; nêu giới hạn của wildcard khi dùng credentials.
4. Với C, giải thích `frame-ancestors` có thể làm khác kết luận từ việc thiếu `X-Frame-Options` như thế nào.
5. Với D, phân biệt cookie preference với cookie xác thực và đánh giá lý do cần/không cần `HttpOnly`.
6. Đề xuất một regression test cho từng tình huống và xác định khi nào sẽ ghi `FAIL`, `NEEDS_REVIEW` hay `FALSE_POSITIVE`.
7. Nêu cách lưu bằng chứng mà không đưa cookie/token thật hoặc dữ liệu cá nhân vào artifact CI.

### 23.2. Gợi ý lời giải

- **A:** bằng chứng dữ liệu query đi tới DOM dưới dạng markup. Cần xác minh script execution nếu muốn kết luận XSS, nhưng **HTML injection** đã có chứng cứ trên route thử. Nếu UI chỉ cần text, dùng `textContent` và bổ sung test hồi quy.
- **B:** wildcard không cho phép JavaScript đọc credentialed response theo cơ chế CORS của browser. Muốn đánh giá rủi ro phải thử **origin được kiểm soát trong lab**, chính sách cookie/credentials và marker dữ liệu riêng. Cần xem có endpoint công khai hay biến thể origin khác không.
- **C:** `frame-ancestors 'none'` enforced và browser chặn iframe cho thấy biện pháp clickjacking đang hoạt động ở response đó; finding “thiếu XFO” không tự chứng minh frameable. Cân nhắc tương thích browser và policy tổ chức khi triage.
- **D:** `preference_theme` không chứa secret thường có threat khác session cookie. Trước khi gắn severity, xác minh giá trị có được dùng cho auth/authorization hoặc nội dung nhạy cảm không; session cookie đã có nhiều thuộc tính bảo vệ phù hợp nhưng vẫn cần kiểm tra CSRF theo workflow.

## 24. Acceptance criteria Gherkin cho hồi quy

```gherkin
Feature: Đánh giá browser findings theo điều kiện thực tế

  Scenario: Render dữ liệu query như văn bản thay vì HTML
    Given trang preview nhận marker HTML tổng hợp qua query
    When browser mở trang preview
    Then marker được hiển thị dưới dạng văn bản
    And không có node HTML mới được tạo từ marker đó

  Scenario: Chỉ origin tin cậy đọc API dữ liệu riêng
    Given synthetic user đã đăng nhập với tài khoản thử
    And API profile trả marker dữ liệu riêng tổng hợp
    When script ở origin thử ngoài allowlist gọi API trong browser
    Then script không đọc được marker theo chính sách
    And tài nguyên vẫn chỉ được backend trả cho user được phép

  Scenario: Trang nhạy cảm không bị nhúng ngoài allowlist
    Given response trang settings có CSP frame-ancestors none đang enforce
    When origin thử ngoài allowlist cố nhúng trang vào iframe
    Then browser chặn việc nhúng

  Scenario: Session cookie có thuộc tính bảo vệ theo hợp đồng
    Given synthetic user đăng nhập qua HTTPS
    When trình duyệt nhận session cookie
    Then cookie có Secure và HttpOnly
    And SameSite khớp chính sách đã phê duyệt
```

Những acceptance criteria này cần implementation bằng browser automation/test harness và assertion chính xác cho browser hỗ trợ. Riêng bài test CORS cần **hai origin trong phạm vi được phép**, không chỉ giả lập `Origin` trong một HTTP client; bài test phải xác minh script **không đọc được marker**, không suy từ một header duy nhất.

## 25. Checklist thực hành trước khi chốt severity

- [ ] Xác định **asset, attacker, victim, origin/site và quyền actor** của finding.
- [ ] Phân biệt cấu hình/pattern, runtime reachability, browser behavior và impact đã chứng minh.
- [ ] Source có do attacker thực sự điều khiển không? Sink có được gọi ở bản deploy không?
- [ ] Có sanitizer, escaping, Trusted Types, CSP hoặc guard phù hợp với sink không?
- [ ] Phân biệt **HTML injection** với JavaScript execution, data read và side effects.
- [ ] Với CORS, kiểm tra browser origin/credentials/cookies và sensitivity của response.
- [ ] Không xem wildcard `*` + credentialed fetch là kịch bản JS đọc cookie response mặc nhiên thành công.
- [ ] Với cookie findings, xác định cookie có phải session/auth hay chỉ preference/tracking.
- [ ] Với clickjacking, xét `frame-ancestors`, `X-Frame-Options`, browser và hành động thực tế.
- [ ] Với `postMessage`, kiểm tra origin, source nếu cần, schema, targetOrigin và hành vi sink.
- [ ] Với HSTS/mixed content, xét HTTPS thực, loại resource, browser và scope domain.
- [ ] Với open redirect, xác định đích được phép, quyền attacker và chuỗi ảnh hưởng thực.
- [ ] Dùng browser/DevTools trên staging, **không thay bằng suy diễn từ `curl`**.
- [ ] ZAP passive/active scan được phân biệt; DOM/SPA workflow được chạy đủ.
- [ ] Semgrep/CodeQL được triage theo source–flow–sink và model coverage.
- [ ] Không đánh dấu `FALSE_POSITIVE` chỉ vì thiếu fixture, session hoặc browser tương thích.
- [ ] Bằng chứng có commit, URL, tool/browser version, actor, tiền điều kiện, kết quả và giới hạn.
- [ ] PoC dùng marker vô hại, không lấy cookie/PII hoặc gây tác động thực.
- [ ] CI có regression test source–sink, header, cookie và browser behavior theo policy.
- [ ] Các khoảng trống kiểm thử được ghi `BLOCKED/NEEDS_REVIEW` với owner.

## 26. Tổng kết

**Đánh giá khả năng khai thác thực tế của cảnh báo phía trình duyệt** là quá trình chuyển từ **tín hiệu của công cụ** thành **bằng chứng về điều kiện thực thi và tác động**. Một CSP thiếu không tự tạo XSS; CORS header rộng không tự chứng minh script khác origin đọc được dữ liệu xác thực; cookie thiếu cờ bảo vệ cần được đánh giá theo mục đích của cookie; clickjacking phải xét frame policy đang enforce và hành động cụ thể; DOM source–sink phải được kiểm tra trên browser thật.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep/CodeQL** để theo các nguồn dữ liệu, luồng gọi và DOM sinks; dùng **OWASP ZAP**, DevTools và browser/API tests trên **staging với dữ liệu tổng hợp** để xác minh chính sách bảo mật và điều kiện khai thác. Tách **khả năng tới được, khả năng khai thác, tác động và giới hạn bằng chứng**, ghi false positive/blocked minh bạch, ưu tiên sửa nguyên nhân gốc và duy trì regression tests trong CI/CD. **Kết luận bảo mật đáng tin không chỉ trả lời scanner thấy gì, mà còn cho biết ai điều khiển đầu vào nào, browser đã thực thi điều gì, guard nào có hiệu lực và tác động nào đã được xác minh.**
