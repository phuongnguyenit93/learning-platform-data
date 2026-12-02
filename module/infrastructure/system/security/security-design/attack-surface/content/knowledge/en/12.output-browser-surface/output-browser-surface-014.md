# Browser storage

Browser storage là tập hợp cơ chế mà trình duyệt cung cấp để website lưu dữ liệu ở phía client và sử dụng lại giữa các lần điều hướng, tải trang hoặc phiên làm việc. Các cơ chế phổ biến gồm cookie, localStorage, sessionStorage, IndexedDB, Cache API và các vùng lưu trữ do service worker quản lý. Một số ứng dụng còn dùng File System Access API hoặc Origin Private File System (OPFS) để làm việc với dữ liệu lớn và tệp cục bộ.

Browser storage giúp cải thiện hiệu năng, hỗ trợ làm việc ngoại tuyến và duy trì trạng thái giao diện. Tuy nhiên, dữ liệu được lưu ở phía trình duyệt nằm trong một môi trường mà người dùng, extension, mã JavaScript cùng origin và phần mềm trên thiết bị có thể tác động. Nếu ứng dụng lưu token, thông tin cá nhân hoặc dữ liệu nghiệp vụ mà không xác định rõ mục đích, thời hạn và cách thu hồi, browser storage có thể trở thành đường dẫn làm lộ dữ liệu hoặc chiếm phiên.

Trong quản lý attack surface, browser storage cần được xem như một phần của luồng dữ liệu và ranh giới tin cậy. Câu hỏi không chỉ là dữ liệu nằm trong API lưu trữ nào, mà còn là script nào có thể đọc, dữ liệu được gửi tự động khi nào, người dùng có thể sửa giá trị ra sao, dữ liệu tồn tại bao lâu và điều gì xảy ra khi logout, đổi tài khoản, thu hồi quyền hoặc dùng chung thiết bị.

Bài học này hướng dẫn cách kiểm kê browser storage, hiểu phạm vi origin và cookie, lựa chọn nơi lưu dữ liệu phù hợp, bảo vệ token và thông tin nhạy cảm, kiểm soát cache cùng service worker, xử lý vòng đời dữ liệu và kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cookie, localStorage, sessionStorage, IndexedDB, Cache API và các vùng lưu trữ khác.
- Giải thích phạm vi truy cập dữ liệu theo origin, site, domain, path và browsing context.
- Xác định dữ liệu nào có thể được lưu ở browser và dữ liệu nào nên giữ ở server.
- Đánh giá nguy cơ XSS, CSRF, extension, thiết bị dùng chung và token theft.
- Chọn cơ chế lưu session, access token, refresh token và dữ liệu giao diện phù hợp.
- Thiết kế thời hạn, xóa dữ liệu, logout và chuyển đổi tài khoản nhất quán.
- Bảo vệ dữ liệu trong IndexedDB, Cache API và service worker.
- Hiểu giới hạn của mã hóa phía client và các biện pháp phòng thủ nhiều lớp.
- Lập kế hoạch kiểm thử browser storage và theo dõi thay đổi trong attack surface inventory.

## 1. Browser storage trong kiến trúc web

Website thường dùng browser storage để tránh tải lại dữ liệu, hỗ trợ offline, ghi nhớ tùy chọn hoặc giữ trạng thái giữa các trang. Mỗi API có mô hình truy cập và vòng đời riêng.

| Cơ chế | Mục đích phổ biến | Đặc điểm bảo mật cần lưu ý |
|---|---|---|
| Cookie | Session ID, tùy chọn nhỏ, tín hiệu server-side | Trình duyệt có thể tự gửi theo request; hỗ trợ Secure, HttpOnly, SameSite |
| localStorage | Tùy chọn giao diện, dữ liệu nhỏ tồn tại lâu | JavaScript cùng origin có thể đọc/ghi; đồng bộ và không có HttpOnly |
| sessionStorage | Trạng thái tạm theo tab/browsing context | JavaScript cùng origin truy cập; thường kết thúc khi tab/session đóng |
| IndexedDB | Dữ liệu có cấu trúc, nhiều bản ghi, offline cache | JavaScript cùng origin truy cập; hỗ trợ transaction và lưu object |
| Cache API | Lưu Request/Response cho ứng dụng web và service worker | Ứng dụng tự quản lý cache; response riêng tư có thể tồn tại sau logout |
| Service worker storage | Dữ liệu và tài nguyên phục vụ offline/interception | Script service worker có thể tiếp tục chạy theo vòng đời trình duyệt và scope |
| OPFS/File System Access | Tệp hoặc dữ liệu cục bộ lớn | Quyền truy cập, vòng đời và dữ liệu còn sót cần được quản lý |
| HTTP cache | Cache response theo quy tắc HTTP | Cần Cache-Control, Vary và chính sách CDN/browser phù hợp |

Không phải dữ liệu nào cũng cần lưu bền vững. Trạng thái có thể tính lại nên được ưu tiên lấy từ server hoặc tái tạo khi cần. Dữ liệu nhạy cảm cần có lý do rõ ràng nếu lưu trên thiết bị, cùng thời hạn và cơ chế xóa có thể kiểm chứng.

### 1.1. Luồng dữ liệu tham chiếu

~~~mermaid
flowchart LR
    U[Người dùng] --> B[Browser]
    B --> JS[JavaScript cùng origin]
    JS --> C[Cookie API]
    JS --> L[localStorage / sessionStorage]
    JS --> I[IndexedDB]
    SW[Service worker] --> CA[Cache API]
    JS --> SW
    B --> H[HTTP request]
    C -->|Cookie tự động theo policy| H
    H --> S[Web application / API]
    S --> D[(Server-side data)]
    JS -->|Fetch/XHR| H
~~~

Sơ đồ cho thấy browser storage có nhiều đường truy cập. JavaScript cùng origin thường có thể đọc localStorage, sessionStorage, IndexedDB và Cache API. Cookie có thể được cấu hình HttpOnly để JavaScript không đọc trực tiếp, nhưng trình duyệt vẫn gửi cookie theo quy tắc cookie. Vì vậy, cookie HttpOnly giảm khả năng đánh cắp giá trị qua JavaScript nhưng không ngăn XSS thực hiện request bằng phiên hiện tại.

## 2. Ranh giới origin, site và browsing context

Phạm vi bảo vệ của browser storage phụ thuộc mô hình same-origin policy và các quy tắc riêng của từng API. Cần phân biệt origin với site và domain.

### 2.1. Origin

Origin được xác định bởi bộ ba scheme, host và port. Ví dụ, https://app.example.com:443 và https://api.example.com:443 là hai origin khác nhau vì host khác nhau. http://app.example.com và https://app.example.com cũng khác origin vì scheme khác.

localStorage, sessionStorage và IndexedDB được phân vùng theo origin theo mô hình của trình duyệt. Một script từ origin khác thông thường không thể trực tiếp đọc dữ liệu của origin hiện tại qua các API này.

Same-origin policy không bảo vệ khỏi script độc hại đã chạy bên trong chính origin của ứng dụng. Nếu XSS hoặc dependency bên thứ ba bị xâm nhập chạy được trong trang, script đó thường có quyền truy cập storage mà ứng dụng có.

### 2.2. Site và cookie

Cookie có quy tắc domain, path, Secure và SameSite. SameSite dựa trên khái niệm site, không hoàn toàn giống origin. Hai subdomain có thể khác origin nhưng vẫn thuộc cùng site theo cách trình duyệt xác định.

Nếu đặt cookie với Domain rộng, cookie có thể được gửi tới nhiều subdomain. Một subdomain bị chiếm quyền hoặc có mức tin cậy thấp có thể làm tăng rủi ro cookie injection, lộ dữ liệu hoặc sử dụng nhầm cookie. Với session, ưu tiên host-only cookie bằng cách không đặt Domain.

Path điều khiển những request nào gửi cookie nhưng không phải ranh giới bảo mật mạnh giữa các ứng dụng cùng host. Không dựa vào Path để cô lập ứng dụng không tin cậy.

### 2.3. Browsing context và sessionStorage

sessionStorage được phân vùng theo origin và top-level browsing context. Dữ liệu thường tồn tại qua reload trong cùng tab nhưng không được chia sẻ như localStorage giữa các tab độc lập. Khi tab hoặc browsing context kết thúc, dữ liệu thường bị loại bỏ; hành vi khôi phục phiên của trình duyệt có thể ảnh hưởng trải nghiệm thực tế.

Không dùng sessionStorage làm cơ chế bảo vệ bí mật. JavaScript cùng origin vẫn có thể đọc nó, và dữ liệu có thể tồn tại lâu hơn dự kiến trong một số tình huống khôi phục tab hoặc phiên.

## 3. Mô hình đe dọa cho browser storage

Browser storage là môi trường lưu trữ phía client, do đó cần giả định rằng người dùng có thể xem và sửa dữ liệu của chính họ, còn script chạy trong origin có thể truy cập phần lớn storage không được bảo vệ bằng HttpOnly.

### 3.1. Tác nhân và nguồn rủi ro

- Script XSS được chèn qua input, template, dependency hoặc nội dung do người dùng tạo.
- Thư viện bên thứ ba có quyền chạy trong trang và bị xâm nhập.
- Browser extension có quyền đọc hoặc sửa dữ liệu trang theo quyền đã cấp.
- Thiết bị dùng chung, bị mất hoặc bị phần mềm độc hại kiểm soát.
- Người dùng sửa localStorage, IndexedDB hoặc request bằng developer tools.
- Cache hoặc service worker lưu dữ liệu cũ sau khi logout hoặc đổi tài khoản.
- Subdomain không được quản lý có thể tương tác với cookie phạm vi rộng.
- Đồng bộ browser profile hoặc backup thiết bị làm dữ liệu tồn tại ở nơi khác.
- Một lỗi logic khiến ứng dụng tin dữ liệu role, tenant hoặc quyền do client lưu.

### 3.2. Tài sản cần bảo vệ

- Session ID, access token, refresh token và thông tin xác thực.
- Thông tin cá nhân, hồ sơ, dữ liệu tài chính và nội dung nghiệp vụ.
- Dữ liệu tenant và trạng thái phân quyền.
- Nội dung offline, bản nháp và tệp tải xuống.
- CSRF token và dữ liệu challenge.
- Cấu hình ứng dụng, feature flags và trạng thái phiên.
- Cache response có chứa dữ liệu cá nhân hoặc thông tin nội bộ.

### 3.3. Các rủi ro chính

| Rủi ro | Nguyên nhân | Tác động |
|---|---|---|
| XSS token theft | Token nằm trong storage JavaScript có thể đọc | Chiếm phiên hoặc gọi API |
| Client-side tampering | Ứng dụng tin role, tenant hoặc giá trị quyền trong storage | Bỏ qua kiểm soát giao diện hoặc gọi API sai quyền |
| Persistent sensitive data | Dữ liệu riêng tư còn tồn tại sau logout | Người dùng tiếp theo hoặc malware đọc dữ liệu |
| Cache leakage | Response riêng tư được lưu trong cache không phân tách | Hiển thị dữ liệu sai tài khoản |
| Cookie scope exposure | Cookie Domain quá rộng | Cookie được gửi tới subdomain không cần thiết |
| CSRF | Browser tự gửi cookie trong request cross-site | Hành động ngoài ý muốn bằng phiên hợp lệ |
| Service worker persistence | Worker hoặc cache cũ tiếp tục phục vụ nội dung | Tải script hoặc dữ liệu không còn phù hợp |
| Extension/device access | Phần mềm có quyền trên browser/profile đọc dữ liệu | Rò rỉ thông tin lưu cục bộ |
| Storage exhaustion | Lưu quá nhiều dữ liệu hoặc payload lớn | Lỗi ứng dụng, mất khả năng offline hoặc từ chối dịch vụ cục bộ |

Không phải mọi rủi ro đều được giải quyết bằng cách đổi API lưu trữ. Cần xác định ai có thể đọc dữ liệu, ứng dụng có tin dữ liệu đó hay không, dữ liệu được gửi tự động khi nào và server có kiểm tra quyền độc lập không.

## 4. Phân loại dữ liệu trước khi lưu

Trước khi chọn storage, hãy phân loại dữ liệu theo độ nhạy cảm, thời gian cần sử dụng và khả năng tái tạo.

| Loại dữ liệu | Ví dụ | Hướng xử lý tham chiếu |
|---|---|---|
| Tùy chọn không nhạy cảm | Ngôn ngữ, theme, trạng thái sidebar | Có thể lưu localStorage hoặc cookie phù hợp |
| Trạng thái tạm | Tab đang mở, bộ lọc UI, bước wizard | sessionStorage hoặc memory |
| Dữ liệu offline | Bản nháp, danh mục đã tải, dữ liệu làm việc ngoại tuyến | IndexedDB với phân loại, giới hạn và xóa rõ ràng |
| Dữ liệu công khai | Asset tĩnh, ảnh, font | HTTP cache hoặc Cache API |
| Dữ liệu cá nhân | Hồ sơ, lịch sử, tài liệu | Hạn chế lưu; nếu cần thì phân tách theo tài khoản và xóa khi logout |
| Session credential | Session ID | Cookie Secure, HttpOnly, SameSite phù hợp hoặc mô hình BFF |
| Access/refresh token | Token gọi API | Tránh lưu dài hạn trong storage JavaScript; cân nhắc BFF hoặc cơ chế token phù hợp |
| Secret dài hạn | API key, private key, password | Không lưu trong web storage thông thường |

Một nguyên tắc hữu ích là chỉ lưu dữ liệu thực sự cần cho chức năng phía client. Không lưu bản sao toàn bộ hồ sơ hoặc response API chỉ vì có thể dùng lại sau đó. Nếu dữ liệu có thể lấy lại an toàn từ server, hãy cân nhắc không lưu hoặc chỉ lưu một phần đã giảm nhạy cảm.

## 5. Cookie cho session và xác thực

Cookie có ưu điểm là trình duyệt có thể tự gửi trong request và server có thể đặt các thuộc tính bảo vệ. Với session web, cookie HttpOnly thường phù hợp hơn việc để JavaScript đọc session ID.

### 5.1. Thuộc tính quan trọng

- Secure: chỉ gửi cookie qua HTTPS.
- HttpOnly: ngăn JavaScript thông thường đọc cookie.
- SameSite: kiểm soát việc gửi cookie trong một số ngữ cảnh cross-site.
- Domain: nếu bỏ trống, cookie thường chỉ áp dụng cho host đã đặt cookie.
- Path: giới hạn đường dẫn request gửi cookie; không phải ranh giới bảo mật mạnh.
- Expires/Max-Age: đặt thời hạn cookie ở browser; server vẫn phải tự kiểm tra session expiry.

Ví dụ session cookie host-only:

~~~http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Prefix __Host- yêu cầu Secure, Path=/ và không có Domain ở các trình duyệt hỗ trợ. Nó giúp giảm một số rủi ro cookie bị subdomain ghi đè. Cookie vẫn phải được xác minh và thu hồi ở server.

### 5.2. Cookie và CSRF

Vì browser tự động gửi cookie, endpoint thay đổi trạng thái cần bảo vệ CSRF. Các biện pháp có thể gồm:

- CSRF token gắn với session.
- Kiểm tra Origin hoặc Referer theo chính sách.
- SameSite phù hợp với luồng ứng dụng.
- Không dùng GET để thay đổi trạng thái.
- Hạn chế CORS credentialed request tới origin cần thiết.

SameSite là lớp giảm rủi ro, không thay thế hoàn toàn CSRF protection. Luồng SSO hoặc tích hợp cross-site có thể cần SameSite=None; Secure và phải có kiểm soát state/nonce, Origin và CSRF phù hợp.

### 5.3. Cookie không thay thế authorization

Cookie hợp lệ chứng minh browser đang gửi một session credential. Server vẫn cần kiểm tra session còn hiệu lực, tài khoản chưa bị khóa, tenant membership hiện tại và quyền trên từng đối tượng. Không tin role hoặc tenant chỉ vì client gửi kèm trong cookie không được bảo vệ hoặc một storage khác.

## 6. localStorage

localStorage lưu cặp key/value dạng chuỗi theo origin và thường tồn tại qua nhiều lần mở trang hoặc khởi động lại browser cho tới khi bị xóa hoặc browser loại bỏ dữ liệu.

Các trường hợp dùng phù hợp:

- Ngôn ngữ và theme.
- Tùy chọn giao diện không nhạy cảm.
- Trạng thái UI có thể tái tạo.
- Phiên bản cache hoặc cờ migration không chứa bí mật.

Không nên lưu:

- Password hoặc credential gốc.
- Refresh token dài hạn.
- Session ID có quyền cao.
- API key hoặc secret.
- Dữ liệu cá nhân không cần tồn tại lâu.
- Vai trò, quyền hoặc tenant membership mà server dùng làm nguồn thẩm quyền.

JavaScript cùng origin có thể đọc localStorage. HttpOnly không áp dụng cho localStorage. Nếu XSS xảy ra, attacker có thể đọc dữ liệu và gửi ra ngoài. Vì vậy, không dùng localStorage cho credential chỉ vì nó tiện hoặc vì ứng dụng mã hóa giá trị trước khi ghi.

### 6.1. Kiểm tra và xử lý giá trị

Dữ liệu lấy từ localStorage phải được xem là input không tin cậy. Người dùng có thể sửa giá trị qua developer tools hoặc một script khác. Cần parse theo schema, kiểm tra type, version, độ dài và miền giá trị trước khi sử dụng.

Ví dụ:

~~~javascript
const raw = localStorage.getItem("ui-preferences");

let preferences = { theme: "system", language: "vi" };

if (raw !== null) {
  try {
    const parsed = JSON.parse(raw);

    if (
      parsed !== null &&
      typeof parsed === "object" &&
      ["light", "dark", "system"].includes(parsed.theme) &&
      ["vi", "en"].includes(parsed.language)
    ) {
      preferences = parsed;
    }
  } catch {
    localStorage.removeItem("ui-preferences");
  }
}
~~~

Đây là kiểm tra dữ liệu giao diện. Không dùng logic tương tự để xác minh quyền truy cập. Server phải tự xác thực và phân quyền mọi thao tác nhạy cảm.

## 7. sessionStorage

sessionStorage phù hợp với trạng thái tạm theo tab như:

- Bộ lọc tìm kiếm đang dùng.
- Bước hiện tại của quy trình nhiều bước.
- ID giao dịch tạm không mang quyền truy cập độc lập.
- Trạng thái UI cần tồn tại qua reload trong cùng tab.

Dữ liệu vẫn có thể được đọc và sửa bởi JavaScript cùng origin. Không lưu token, password hoặc dữ liệu nhạy cảm với giả định rằng tab đóng sẽ xóa chắc chắn mọi dấu vết.

Nếu ứng dụng mở nhiều tab, cần xác định hành vi đồng bộ trạng thái. sessionStorage không phải cơ chế đồng bộ phiên giữa các tab. Có thể dùng BroadcastChannel hoặc storage event cho thông báo trạng thái không nhạy cảm, nhưng server vẫn là nguồn quyết định phiên và quyền.

## 8. IndexedDB và dữ liệu offline

IndexedDB là cơ sở dữ liệu phía browser, hỗ trợ object store, index, transaction và dữ liệu có cấu trúc. Nó phù hợp với ứng dụng offline-first, bản nháp, hàng đợi đồng bộ hoặc dữ liệu lớn hơn localStorage.

### 8.1. Rủi ro bảo mật

- JavaScript cùng origin có thể truy cập dữ liệu.
- Dữ liệu có thể tồn tại sau logout nếu ứng dụng không xóa.
- Schema cũ có thể giữ field nhạy cảm sau khi ứng dụng nâng version.
- Dữ liệu do client sửa có thể được đồng bộ lên server.
- Nhiều tab hoặc worker có thể cập nhật dữ liệu đồng thời.
- Storage có thể bị quota hoặc eviction.
- Một XSS có thể đọc hoặc thay đổi record nếu chạy cùng origin.

### 8.2. Thiết kế dữ liệu offline

- Chỉ lưu trường cần cho chức năng offline.
- Phân tách dữ liệu theo account/tenant và gắn owner rõ ràng.
- Không coi record offline là nguồn xác thực hoặc quyền.
- Kiểm tra schema version và validate record khi đọc.
- Dùng transaction cho cập nhật liên quan để tránh trạng thái một phần.
- Xử lý conflict khi đồng bộ với server.
- Xóa dữ liệu nhạy cảm khi logout hoặc chuyển tài khoản.
- Đặt giới hạn dung lượng và thời hạn.
- Không lưu secret dài hạn hoặc token refresh trong object store thông thường.

### 8.3. Xử lý chuyển đổi tài khoản

Nếu một browser profile hỗ trợ nhiều tài khoản, mỗi record cần có account/tenant namespace. Khi người dùng đổi tài khoản, ứng dụng phải đảm bảo UI không hiển thị dữ liệu của tài khoản trước và không đồng bộ dữ liệu cũ dưới danh tính mới.

Có thể xóa dữ liệu nhạy cảm theo account khi logout hoặc giữ dữ liệu offline được mã hóa với chính sách rõ ràng. Dù chọn cách nào, server vẫn phải kiểm tra owner và quyền khi nhận dữ liệu đồng bộ. Không tin trường owner_id trong record chỉ vì ứng dụng đã tự ghi nó.

## 9. Cache API và HTTP cache

Cache giúp giảm thời gian tải và hỗ trợ offline. Tuy nhiên, cache response có thể chứa thông tin theo tài khoản hoặc tenant. Nếu cache key, tên cache hoặc quy trình xóa không được thiết kế đúng, dữ liệu của người dùng trước có thể hiển thị cho người dùng sau.

### 9.1. Cache API

Cache API cho phép website và service worker lưu Request/Response. Ứng dụng tự quản lý việc thêm, đọc, cập nhật và xóa entry. Không giả định Cache API tự động áp dụng mọi chính sách HTTP cache như browser HTTP cache.

Các nguyên tắc:

- Ưu tiên cache asset công khai, có version.
- Không đưa response riêng tư vào cache dùng chung.
- Nếu cần cache dữ liệu theo tài khoản, phân vùng rõ ràng và xác minh ownership.
- Xóa cache phù hợp khi logout, đổi tài khoản hoặc thu hồi quyền.
- Không lưu token hoặc response chứa secret.
- Giới hạn kích thước và số lượng cache.
- Kiểm tra cache key, query string, header và Vary theo thiết kế.
- Có chiến lược version và dọn cache cũ.

### 9.2. HTTP cache và Cache-Control

Với response nhạy cảm, server cần chọn Cache-Control phù hợp. no-store thường dùng khi không muốn browser hoặc intermediary lưu response; private cho phép cache riêng của client nhưng ngăn shared cache theo semantics HTTP; public chỉ dùng khi nội dung thực sự công khai và không phụ thuộc danh tính.

Không dùng một policy chung cho mọi endpoint. CDN, reverse proxy và browser có thể có nhiều lớp cache. Kiểm thử end-to-end để xác minh response của người dùng A không được trả cho người dùng B.

### 9.3. Cache invalidation

Khi dữ liệu bị thay đổi hoặc thu hồi, cache có thể tiếp tục phục vụ bản cũ. Cần xác định:

- Sự kiện nào kích hoạt purge hoặc xóa cache.
- Cache nào do browser, service worker, CDN hay ứng dụng quản lý.
- Thời gian tối đa dữ liệu cũ có thể còn tồn tại.
- Hành vi khi purge thất bại.
- Cách cập nhật version để client ngừng dùng cache cũ.

## 10. Service worker và offline application

Service worker là script chạy trong ngữ cảnh worker, có thể intercept network request, quản lý cache và hỗ trợ offline. Nó có thể tiếp tục hoạt động theo lifecycle của browser dù trang không mở.

### 10.1. Rủi ro cần xem xét

- Service worker cũ tiếp tục phục vụ asset hoặc API response đã lỗi thời.
- Cache chứa dữ liệu riêng tư không được xóa khi logout.
- Script bị xâm nhập hoặc cập nhật từ pipeline không an toàn.
- Scope quá rộng so với ứng dụng cần phục vụ.
- Logic fetch trả response từ cache cho request của user hoặc tenant khác.
- Nhiều phiên bản worker hoạt động trong giai đoạn cập nhật.
- Worker xử lý message hoặc dữ liệu từ page mà không xác minh.

### 10.2. Kiểm soát

- Chỉ đăng ký service worker từ HTTPS origin đáng tin cậy (ngoại trừ localhost trong môi trường phát triển).
- Giới hạn scope ở mức cần thiết.
- Bảo vệ file service worker và quy trình phát hành như mã ứng dụng quan trọng.
- Version cache và xóa cache cũ trong quy trình activate.
- Không cache response nhạy cảm theo chiến lược cache-first.
- Kiểm tra request và response trước khi phục vụ cache.
- Xóa dữ liệu theo account khi logout hoặc chuyển tài khoản.
- Theo dõi cập nhật worker và xử lý worker lỗi thời.
- Không xem service worker scope là ranh giới bảo mật giữa các ứng dụng cùng origin.

## 11. Lưu token ở browser: lựa chọn kiến trúc

Lựa chọn lưu token cần dựa trên mô hình ứng dụng, loại client, mức độ nhạy cảm và khả năng bảo vệ khỏi XSS/CSRF.

### 11.1. localStorage và sessionStorage

Ưu điểm là API đơn giản, dễ dùng cho SPA và token không tự động được gửi tới mọi request. Nhược điểm là JavaScript cùng origin có thể đọc, nên XSS có thể lấy token và gửi ra ngoài. Token lưu persistent cũng có thể còn sau khi browser đóng.

Không nên dùng localStorage để lưu refresh token dài hạn hoặc bearer credential có quyền rộng chỉ vì tiện cho frontend.

### 11.2. HttpOnly cookie và Backend-for-Frontend

Một mô hình phổ biến là browser chỉ giữ session cookie HttpOnly; backend-for-frontend (BFF) lưu access/refresh token ở phía server và gọi API thay cho browser. Cách này giảm việc token OAuth xuất hiện trong JavaScript.

Cookie vẫn được browser gửi tự động, nên cần Secure, HttpOnly, SameSite và CSRF protection. BFF cần kiểm tra session và authorization ở server, bảo vệ token server-side, đồng thời giới hạn API mà browser có thể gọi.

### 11.3. Token trong memory

SPA có thể giữ access token trong memory thay vì persistent storage. Điều này giảm thời gian tồn tại qua reload và tránh một số rủi ro dữ liệu còn sót trên thiết bị. Tuy nhiên, XSS đang chạy có thể đọc state trong memory hoặc sử dụng token qua ứng dụng. Không coi memory là ranh giới chống XSS.

### 11.4. OAuth/OIDC cho browser application

Với public client, dùng Authorization Code Flow với PKCE theo hướng dẫn của nền tảng. Kiểm tra state, nonce, issuer, audience và redirect URI. Không nhúng client secret vào JavaScript vì mọi người dùng đều có thể lấy được.

Nếu kiến trúc hỗ trợ, BFF thường giúp quản lý refresh token và credential nhạy cảm tập trung hơn. Nếu SPA trực tiếp giữ token, cần giới hạn scope, audience, lifetime và bảo vệ toàn bộ origin khỏi XSS.

## 12. Mã hóa dữ liệu phía browser và giới hạn của nó

Ứng dụng có thể dùng Web Crypto API để mã hóa dữ liệu trước khi lưu. Việc này có thể hữu ích khi thiết kế mã hóa đầu-cuối hoặc bảo vệ dữ liệu offline theo mô hình khóa riêng. Tuy nhiên, mã hóa phía client không tự bảo vệ khỏi script độc hại chạy trong cùng origin.

Nếu key được lưu cùng storage hoặc có thể được JavaScript lấy khi ứng dụng chạy, XSS có thể đọc dữ liệu sau giải mã hoặc yêu cầu ứng dụng giải mã thay cho attacker. Non-exportable CryptoKey có thể hạn chế việc trích xuất raw key trong một số mô hình, nhưng script cùng origin vẫn có thể gọi thao tác mã hóa/giải mã mà ứng dụng cho phép.

Cần trả lời:

- Ai tạo và sở hữu khóa?
- Khóa được bảo vệ ở đâu và khi nào được mở?
- Khóa có thể được export hay chỉ sử dụng qua API?
- XSS hoặc extension có thể gọi thao tác giải mã không?
- Điều gì xảy ra khi người dùng quên mật khẩu hoặc mất thiết bị?
- Khóa có được backup hoặc đồng bộ không?
- Có cơ chế xoay vòng, thu hồi và phục hồi không?

Không tự chế thuật toán hoặc giao thức mã hóa. Dùng Web Crypto API và thiết kế mật mã được đánh giá chuyên môn. Mã hóa at rest ở browser có thể giảm rủi ro khi dữ liệu file bị đọc trực tiếp, nhưng không thay thế kiểm soát XSS, quyền truy cập thiết bị hoặc server-side authorization.

## 13. XSS, third-party script và supply chain

XSS là một trong những mối đe dọa quan trọng nhất đối với browser storage vì script chạy trong origin có thể đọc hoặc thay đổi phần lớn dữ liệu web storage.

Các nguồn XSS gồm:

- Dữ liệu người dùng được đưa vào HTML mà không encode.
- Template hoặc DOM API không an toàn.
- Dependency frontend bị xâm nhập.
- Script bên thứ ba chạy trong trang.
- Tag manager hoặc analytics có quyền quá rộng.
- CSP lỏng lẻo hoặc cho phép inline script không cần thiết.
- DOM-based XSS từ URL, message hoặc storage.

Biện pháp:

- Encode output theo ngữ cảnh HTML, attribute, URL, JavaScript và CSS.
- Ưu tiên textContent hoặc API DOM an toàn thay cho innerHTML với dữ liệu không tin cậy.
- Dùng Content Security Policy với nguồn script được giới hạn.
- Cân nhắc Trusted Types để giảm DOM XSS trong ứng dụng hỗ trợ.
- Giảm số lượng script bên thứ ba và quyền của chúng.
- Pin/version dependency, kiểm tra nguồn gốc và cập nhật có kiểm soát.
- Dùng Subresource Integrity cho tài nguyên bên ngoài tĩnh khi phù hợp.
- Không đặt credential vào storage JavaScript nếu có kiến trúc thay thế phù hợp.
- Rà soát quyền tag manager và script được phép chạy trong production.

CSP và Trusted Types là lớp giảm rủi ro. Chúng không chứng minh ứng dụng không có XSS và không thay thế xử lý dữ liệu đúng cách.

## 14. Extension, browser profile và thiết bị dùng chung

Browser extension có thể yêu cầu quyền đọc nội dung trang, truy cập website hoặc thay đổi request. Một extension độc hại hoặc bị xâm nhập có thể tác động tới dữ liệu đang hiển thị và một phần dữ liệu browser.

Với ứng dụng doanh nghiệp:

- Quản lý extension bằng policy trên thiết bị được quản trị.
- Giới hạn cài extension không được phê duyệt.
- Dùng profile hoặc browser context riêng cho công việc nhạy cảm khi cần.
- Không lưu credential trong bookmark, clipboard hoặc ghi chú không bảo vệ.
- Có chính sách khóa màn hình và mã hóa thiết bị.
- Cung cấp logout và quản lý session từ server.
- Xóa dữ liệu offline và cache nhạy cảm khi người dùng đăng xuất hoặc thiết bị được thu hồi.
- Hướng dẫn người dùng không sử dụng browser profile công cộng cho dữ liệu nhạy cảm.

Trình duyệt có thể đồng bộ bookmark, password, tab hoặc một số dữ liệu khác theo tài khoản người dùng. Không giả định dữ liệu lưu cục bộ chỉ nằm trên một thiết bị. Xác định chính sách sync và backup phù hợp với dữ liệu doanh nghiệp.

## 15. Logout, đổi tài khoản và vòng đời dữ liệu

Logout cần kết thúc phiên server-side và dọn dữ liệu client theo chính sách. Chỉ xóa cookie không đảm bảo localStorage, IndexedDB hoặc Cache API đã được xóa.

Một quy trình logout có thể gồm:

1. Gửi request logout tới server với CSRF protection nếu dùng cookie.
2. Server thu hồi session và token liên quan theo chính sách.
3. Xóa session cookie bằng Set-Cookie có cùng phạm vi.
4. Xóa access token khỏi memory.
5. Xóa localStorage/sessionStorage có chứa dữ liệu của phiên nếu có.
6. Xóa record IndexedDB liên quan tới account nếu dữ liệu không được giữ offline.
7. Xóa Cache API entry riêng tư và cache theo user.
8. Gửi thông báo tới các tab khác để cập nhật UI và xóa trạng thái cục bộ.
9. Xác minh các API được bảo vệ từ chối request sau logout.

Khi đổi tài khoản, cần thực hiện quy trình tương tự trước khi nạp dữ liệu tài khoản mới. Không tái sử dụng cache của user A trong ngữ cảnh user B. Nếu sản phẩm hỗ trợ nhiều tài khoản đồng thời, dữ liệu phải được namespace rõ ràng và server xác minh ownership.

### 15.1. Giới hạn của việc xóa dữ liệu

Ứng dụng có thể xóa dữ liệu qua API browser, nhưng không kiểm soát hoàn toàn screenshot, clipboard, download, extension, backup hệ điều hành hoặc browser sync. Vì vậy, giảm dữ liệu lưu trữ ngay từ đầu và đặt thời hạn ngắn thường hiệu quả hơn việc dựa hoàn toàn vào thao tác xóa cuối phiên.

## 16. Storage quota, persistence và dữ liệu lỗi thời

Browser có quota lưu trữ thay đổi theo trình duyệt, thiết bị và dung lượng còn trống. Browser có thể loại bỏ dữ liệu theo cơ chế eviction, đặc biệt khi storage không được đánh dấu persistent hoặc thiết bị thiếu dung lượng.

Các điểm cần xử lý:

- Không giả định dữ liệu offline luôn tồn tại.
- Xử lý QuotaExceededError và lỗi transaction.
- Dùng navigator.storage.estimate() để quan sát dung lượng khi phù hợp.
- Chỉ yêu cầu persistent storage nếu chức năng có lý do rõ ràng.
- Có thể kiểm tra navigator.storage.persisted() để biết trạng thái persistent.
- Không dùng persistent storage để lưu secret dài hạn.
- Có chiến lược phục hồi khi cache hoặc IndexedDB bị xóa.
- Xóa record hết hạn và schema cũ theo migration.

Persistence giúp giảm nguy cơ browser tự eviction trong một số điều kiện; nó không bảo vệ confidentiality, integrity hoặc quyền truy cập dữ liệu.

## 17. BroadcastChannel, storage event và đồng bộ tab

Ứng dụng nhiều tab có thể dùng storage event hoặc BroadcastChannel để thông báo logout, thay đổi theme hoặc trạng thái dữ liệu. Đây là kênh phối hợp phía client, không phải nguồn thẩm quyền.

Không truyền access token, refresh token, password hoặc secret qua broadcast. Một tab bị XSS có thể nhận hoặc phát message trong phạm vi cùng origin. Chỉ gửi sự kiện tối thiểu như “session state changed” hoặc “clear local account data”, rồi để mỗi tab xác minh trạng thái qua server nếu cần.

Storage event có hành vi khác nhau tùy API và tab phát sinh thay đổi. Không dùng event như một cơ chế bảo đảm mọi tab đã xóa dữ liệu. Server-side session revocation vẫn là kiểm soát quyết định.

## 18. CSP, CORS và Same-Origin Policy

Ba cơ chế này giải quyết những vấn đề khác nhau:

| Cơ chế | Vai trò | Không giải quyết |
|---|---|---|
| Same-Origin Policy | Giới hạn script đọc tài nguyên từ origin khác | XSS trong cùng origin, dữ liệu người dùng tự sửa |
| CORS | Cho phép hoặc từ chối một số cross-origin response được JavaScript đọc | Không phải authentication, không thay CSRF |
| CSP | Giới hạn nguồn nội dung và script được phép tải/chạy | Không bảo đảm không có XSS hoặc script được phép là an toàn |
| SameSite cookie | Giảm việc gửi cookie trong một số request cross-site | Không thay thế toàn bộ CSRF protection |
| HttpOnly | Ngăn JavaScript thông thường đọc cookie | Không ngăn XSS gửi request bằng phiên |

Cấu hình CORS quá rộng cùng credential có thể làm lộ response cho origin không mong muốn. Cần allowlist origin cụ thể, không phản chiếu Origin tùy ý và kiểm tra Access-Control-Allow-Credentials phù hợp.

## 19. Kiểm thử browser storage trong phạm vi được duyệt

Kiểm thử dùng tài khoản thử nghiệm, browser profile và dữ liệu tổng hợp. Không lấy token hoặc dữ liệu của người dùng thật. Mục tiêu là xác minh loại dữ liệu, phạm vi truy cập, vòng đời và hành vi khi có sự kiện bảo mật.

### 19.1. Inventory và phân loại

- Liệt kê cookie theo host, Domain, Path, SameSite, Secure, HttpOnly và thời hạn.
- Kiểm tra localStorage, sessionStorage và IndexedDB có lưu dữ liệu gì.
- Liệt kê Cache API và service worker registration.
- Xác định dữ liệu nhạy cảm, token, thông tin cá nhân và dữ liệu có thể tái tạo.
- Đối chiếu storage với mục đích nghiệp vụ và thời hạn lưu.

### 19.2. Kiểm tra quyền truy cập và tampering

- Sửa giá trị role, tenant hoặc account trong storage thử nghiệm và xác minh server không cấp thêm quyền.
- Thử record IndexedDB sai schema hoặc sai owner.
- Kiểm tra ứng dụng từ chối dữ liệu local không hợp lệ.
- Xác minh một origin khác không thể đọc web storage của origin ứng dụng.
- Kiểm tra cookie host-only không được gửi tới subdomain ngoài nhu cầu.
- Kiểm tra script cùng origin có thể đọc dữ liệu nào và liệu dữ liệu nhạy cảm có cần tồn tại ở đó không.

### 19.3. XSS và script supply chain

- Xác minh dữ liệu người dùng không được đưa vào DOM bằng sink không an toàn.
- Kiểm tra CSP và nguồn script được phép.
- Rà soát dependency, tag manager và script bên thứ ba.
- Xác minh session cookie có HttpOnly.
- Kiểm tra token không nằm trong localStorage hoặc log nếu kiến trúc không yêu cầu.
- Xác minh dữ liệu offline không thể bị script tùy ý lấy qua API cùng origin.

### 19.4. Cache và service worker

- Đăng nhập bằng tài khoản A, tạo dữ liệu cache thử nghiệm, logout rồi đăng nhập tài khoản B.
- Xác minh dữ liệu riêng tư của A không hiển thị trong B.
- Kiểm tra Cache API và IndexedDB được xóa theo chính sách.
- Kiểm tra service worker cập nhật, cache version và purge cũ.
- Xác minh response riêng tư không được CDN/shared cache trả nhầm.
- Kiểm tra ứng dụng xử lý được trường hợp cache bị eviction hoặc storage quota exceeded.

### 19.5. Logout và thu hồi

- Xác minh cookie phiên bị thu hồi phía server.
- Kiểm tra token trong memory bị xóa.
- Kiểm tra localStorage/sessionStorage, IndexedDB và Cache API theo chính sách logout.
- Mở nhiều tab và xác minh trạng thái được cập nhật.
- Gọi lại API sau logout và xác minh server từ chối.
- Kiểm tra session bị thu hồi từ một thiết bị khác có hiệu lực theo chính sách.

### 19.6. Điều kiện dừng

Dừng kiểm thử nếu phát hiện dữ liệu thật của người dùng khác, token production, endpoint ngoài scope hoặc hành vi làm mất dữ liệu chưa được phê duyệt. Ghi browser/version, account thử nghiệm, storage API, thời điểm và kết quả; không đưa giá trị token hoặc dữ liệu nhạy cảm vào báo cáo. Báo đầu mối theo Rules of Engagement.

## 20. Ví dụ: ứng dụng quản lý công việc có chế độ offline

Một ứng dụng quản lý công việc cho phép nhân viên xem danh sách công việc và chỉnh sửa bản nháp khi mất kết nối. Ứng dụng dùng session cookie để xác thực, IndexedDB để lưu bản nháp và Cache API để lưu asset giao diện.

Thiết kế tham chiếu:

| Thành phần | Dữ liệu | Kiểm soát |
|---|---|---|
| Session cookie | Session ID | Secure, HttpOnly, SameSite; server-side revocation |
| localStorage | Theme và ngôn ngữ | Không lưu token hoặc role |
| sessionStorage | Trạng thái tab và bộ lọc tạm | Không lưu secret |
| IndexedDB | Bản nháp chưa đồng bộ | Namespace theo account, validate schema, xóa khi logout theo policy |
| Cache API | JS/CSS/font và asset công khai | Versioned cache, không cache response cá nhân |
| Service worker | Điều phối offline và cache | Script được review, scope giới hạn, update/purge có kiểm soát |
| Server API | Công việc và quyền truy cập | Xác minh session, tenant và quyền trên từng task |

Khi nhân viên A logout và nhân viên B đăng nhập trên cùng browser profile, ứng dụng phải thu hồi session A, xóa dữ liệu cục bộ của A theo chính sách, tải lại trạng thái từ server và không sử dụng bản nháp của A trong phiên B. Nếu nghiệp vụ yêu cầu giữ bản nháp offline, dữ liệu phải được bảo vệ và chỉ có thể khôi phục khi xác minh đúng account; không chuyển dữ liệu giữa hai danh tính.

## 21. Mẫu hồ sơ kiểm soát browser storage

YAML sau minh họa cách ghi nhận một ứng dụng web. Giá trị cần được điều chỉnh theo kiến trúc và phân loại dữ liệu thực tế.

~~~yaml
browser_storage:
  application:
    id: work-portal
    environment: production
    owner: web-platform-team
  origin:
    scheme: https
    host: app.example.com
    allowed_origins:
      - https://app.example.com
  cookies:
    session:
      name: __Host-session
      secure: true
      http_only: true
      same_site: Lax
      host_only: true
      server_side_session: true
    domain_wide_session_cookie: forbidden
  web_storage:
    local_storage:
      allowed_data:
        - ui_preferences
      credentials: forbidden
    session_storage:
      allowed_data:
        - temporary_ui_state
      credentials: forbidden
    indexed_db:
      allowed_data:
        - offline_drafts
      account_partitioning: required
      validate_on_read: true
      clear_on_logout: policy_defined
    cache_api:
      public_assets_only: true
      private_response_cache: forbidden
      versioned_cache: true
  service_worker:
    enabled: true
    scope: /
    script_change_review: required
    purge_old_cache: required
  security:
    csp: enforced
    csrf_protection: required
    server_side_authorization: required
    token_in_web_storage: forbidden
  lifecycle:
    clear_on_account_switch: required
    server_session_revocation: required
    retention: policy_defined
  audit:
    log_secret_values: false
    log_storage_content: false
    record_policy_changes: true
  review:
    last_verified: "2026-11-28"
    test_suite: browser-storage-security
~~~

Các giá trị như retention, clear_on_logout và scope phải dựa trên yêu cầu offline, mức độ nhạy cảm và thiết kế nhiều tenant. Ví dụ không thay thế cho việc kiểm tra hành vi trên browser được hỗ trợ.

## 22. Chỉ số giám sát và quản lý thay đổi

Browser storage phần lớn nằm ở client nên server không thể quan sát trực tiếp mọi thao tác đọc/ghi. Có thể giám sát qua telemetry ứng dụng, policy phát hành, kiểm thử browser và sự kiện server-side.

| Chỉ số | Điều cần quan sát |
|---|---|
| Storage inventory coverage | Tỷ lệ ứng dụng đã khai báo storage API và loại dữ liệu |
| Sensitive data in web storage | Số phát hiện token hoặc dữ liệu nhạy cảm trong local/session storage |
| Cookie policy compliance | Tỷ lệ session cookie có thuộc tính yêu cầu |
| Logout cleanup success | Tỷ lệ kiểm thử xác nhận dữ liệu client được dọn theo policy |
| Private cache findings | Số response riêng tư bị lưu trong cache không phù hợp |
| Service worker update failures | Worker lỗi thời hoặc không cập nhật được |
| Offline data age | Tuổi dữ liệu cục bộ và dữ liệu chưa đồng bộ |
| Storage quota errors | Tần suất lỗi quota và transaction |
| CSP violations | Vi phạm policy script hoặc resource |
| Third-party script changes | Thay đổi dependency, tag manager và nguồn script |
| Cross-account data incidents | Sự cố dữ liệu tài khoản trước xuất hiện trong phiên tài khoản khác |

Theo dõi thay đổi ở domain, subdomain, CSP, cookie policy, service worker, frontend dependency và loại dữ liệu lưu trữ. Khi một ứng dụng thêm offline mode hoặc thay đổi token architecture, cần cập nhật inventory và đánh giá lại logout, cache, tenant partitioning cùng khả năng thu hồi.

## 23. Sai lầm thường gặp

**Lưu refresh token trong localStorage vì dễ triển khai.** XSS cùng origin có thể đọc token và gửi ra ngoài. Ưu tiên BFF hoặc thiết kế token có thời hạn, scope và bảo vệ phù hợp.

**Cho rằng sessionStorage an toàn hơn localStorage.** Nó chỉ có vòng đời và phạm vi browsing context khác; JavaScript cùng origin vẫn đọc được.

**Tin role hoặc tenant trong browser storage.** Người dùng có thể sửa giá trị. Server phải tự xác minh quyền trên từng đối tượng và tenant.

**Cho rằng HttpOnly ngăn mọi tác động của XSS.** Script độc hại vẫn có thể thực hiện request bằng cookie tự động được gửi. Cần chống XSS và CSRF.

**Dùng SameSite thay toàn bộ CSRF protection.** Một số luồng cross-site cần cookie được gửi và SameSite có giới hạn. Kết hợp token và kiểm tra Origin phù hợp.

**Cache response riêng tư trong Cache API.** Dữ liệu có thể còn sau logout hoặc bị hiển thị ở tài khoản khác. Chỉ cache asset công khai hoặc thiết kế phân vùng và xóa nghiêm ngặt.

**Không xóa IndexedDB khi đổi tài khoản.** Bản nháp hoặc hồ sơ của user trước có thể hiển thị cho user sau. Thiết kế namespace theo account và lifecycle cleanup.

**Xem mã hóa client-side là bảo vệ khỏi XSS.** Script cùng origin có thể truy cập plaintext hoặc gọi thao tác giải mã. Phân tích vị trí và quyền của khóa.

**Dùng Path cookie để cô lập ứng dụng.** Path không phải ranh giới bảo mật mạnh. Ưu tiên host-only cookie và tách origin khi cần.

**Không quản lý service worker.** Worker cũ có thể tiếp tục phục vụ asset hoặc response lỗi thời. Version cache, review script và purge có kiểm soát.

**Cho rằng dữ liệu đã xóa khỏi web storage biến mất mọi nơi.** Browser sync, backup, extension, download và hệ điều hành có thể giữ bản sao. Giảm dữ liệu lưu ngay từ đầu.

**Không kiểm tra storage tampering.** Dữ liệu local có thể bị sửa. Parse, validate và xem nó là input không tin cậy; không dùng làm nguồn authorization.

## 24. Quy trình rà soát browser storage

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê origin, subdomain, browser client, service worker và các storage API được dùng.
2. Xác định loại dữ liệu, mức phân loại, mục đích và thời hạn lưu cho từng key, store hoặc cache.
3. Vẽ luồng dữ liệu từ server tới browser storage và từ storage trở lại API.
4. Xác minh ranh giới origin, cookie Domain/Path/SameSite và quyền truy cập script.
5. Kiểm tra token, session credential, secret và dữ liệu cá nhân có được lưu không cần thiết hay không.
6. Rà soát XSS, CSP, third-party script, dependency và extension policy.
7. Kiểm tra IndexedDB schema, account partitioning, validation, transaction và đồng bộ offline.
8. Rà soát Cache API, HTTP cache, service worker scope, version và invalidation.
9. Xác minh logout, account switch, reset mật khẩu và session revocation dọn dữ liệu đúng policy.
10. Kiểm tra quota, persistence, browser sync, thiết bị dùng chung và khả năng phục hồi.
11. Thực hiện kiểm thử bằng browser profile và tài khoản thử nghiệm trong scope được duyệt.
12. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục; cập nhật attack surface inventory.

Mỗi ứng dụng nên duy trì bản ghi gồm origin, storage API, loại dữ liệu, mục đích, thời hạn, script có quyền truy cập, cache policy, service worker, logout cleanup và bằng chứng kiểm thử. Khi thay đổi kiến trúc frontend, thêm offline support hoặc tích hợp script mới, cần rà soát lại các giả định bảo mật này.

## Kết luận

Browser storage là một phần của attack surface vì dữ liệu phía client có thể tồn tại lâu, được JavaScript cùng origin truy cập, bị người dùng sửa và được browser gửi hoặc phục vụ lại theo các quy tắc khác nhau. Thiết kế an toàn bắt đầu bằng phân loại dữ liệu và chỉ lưu những gì cần thiết; dùng cookie HttpOnly cho session phù hợp với CSRF protection; tránh lưu credential dài hạn trong web storage; validate dữ liệu local; phân vùng IndexedDB theo account; không cache response riêng tư tùy tiện; quản lý service worker, script bên thứ ba và vòng đời logout. Khi inventory bao phủ origin, storage API, dữ liệu, quyền script và quy trình xóa, tổ chức có thể giảm nguy cơ lộ token, rò rỉ dữ liệu giữa tài khoản và sử dụng lại trạng thái cũ sau khi quyền đã thay đổi.
