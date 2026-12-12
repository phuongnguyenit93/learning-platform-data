# Không render secret trong HTML hoặc client state

Trình duyệt là môi trường do người dùng kiểm soát. Người dùng có thể xem mã nguồn trang, DOM đã render, response trong Network panel, JavaScript bundle, source map, cookie có thể truy cập, bộ nhớ trình duyệt và state của các thư viện giao diện. Extension, script bên thứ ba hoặc lỗ hổng XSS cũng có thể quan sát hay thao tác với dữ liệu trong trang. Vì vậy, bất kỳ dữ liệu nào được gửi xuống trình duyệt đều phải được xem là dữ liệu người dùng có thể đọc, sao chép và lưu lại.

Một lỗi bảo mật phổ biến là server render giao diện đúng cách nhưng vô tình đưa secret vào HTML, dữ liệu hydration hoặc state phía client. Secret có thể không xuất hiện trực tiếp trên màn hình nhưng vẫn nằm trong response body, thuộc tính ẩn, JavaScript object, state store hoặc cache của trình duyệt. Ẩn phần tử bằng CSS, đặt input thành hidden, hoặc không hiển thị trường trong component không làm dữ liệu trở nên bí mật.

Nguyên tắc cốt lõi là **chỉ gửi xuống browser dữ liệu cần thiết để thực hiện chức năng phía client và được phép công khai cho người đang truy cập**. Credential, khóa ký, khóa mã hóa, mật khẩu, token dài hạn và dữ liệu nội bộ nhạy cảm phải ở phía server. Server cần thực hiện thao tác cần đặc quyền thay cho browser thông qua API có xác thực và kiểm tra quyền.

## 1. Secret là gì và vì sao browser không phải nơi giữ bí mật?

Secret là thông tin mà việc tiết lộ có thể cho phép người khác xác thực, ký hoặc giải mã dữ liệu, truy cập tài nguyên, vượt qua giới hạn dịch vụ hoặc khai thác hạ tầng. Ví dụ:

- Mật khẩu, password reset token và mã khôi phục.
- Private key, khóa ký JWT, khóa mã hóa, client secret và credential của tài khoản dịch vụ.
- API key có quyền truy cập dữ liệu hoặc hạn mức trả phí, đặc biệt là key dành cho server.
- Access token có phạm vi rộng, refresh token và session identifier nếu được lưu trong vị trí có thể đọc bằng JavaScript.
- Chuỗi kết nối cơ sở dữ liệu, credential của cloud, secret của webhook và thông tin xác thực của hệ thống nội bộ.
- Dữ liệu cá nhân, hồ sơ, thông tin thanh toán hoặc nội dung tenant khác mà người dùng hiện tại không có quyền xem.

Một số giá trị được thiết kế để công khai, chẳng hạn mã định danh tài nguyên, cấu hình giao diện, public key dùng để xác minh chữ ký hoặc publishable key có giới hạn. Không phải mọi chuỗi trông giống token đều là secret. Tuy nhiên, cần xác định quyền và khả năng khai thác của từng giá trị trước khi đưa xuống browser; không dựa vào tên biến như public, client hoặc frontend để kết luận.

Browser không thể bảo vệ một secret mà nó cần đọc. Nếu JavaScript cần lấy một giá trị từ HTML, bundle, DOM, state store hoặc storage thì người dùng có thể lấy lại giá trị đó bằng DevTools hoặc bằng mã chạy trong cùng origin. Mã hóa hoặc obfuscate chuỗi trong bundle cũng không tạo ra ranh giới bảo mật vì ứng dụng phải có cách giải mã hoặc sử dụng giá trị đó ở client.

## 2. Các vị trí secret thường bị render hoặc serialize

Secret có thể rò rỉ qua nhiều lớp của ứng dụng web:

| Vị trí | Cách rò rỉ | Kiểm soát cần có |
|---|---|---|
| HTML response | Secret nằm trong text, comment, hidden input, meta tag hoặc thuộc tính data. | Chỉ render trường được phép công khai; kiểm tra response body. |
| Server-side rendering | Component server truyền toàn bộ object hoặc props nhạy cảm sang component client. | Tạo DTO công khai và lọc trường trước ranh giới server/client. |
| Hydration payload | Framework serialize props, state ban đầu hoặc dữ liệu loader vào script JSON. | Chỉ serialize dữ liệu cần cho giao diện; không đưa credential vào payload. |
| JavaScript bundle | Build-time environment variable hoặc cấu hình server bị nhúng vào bundle. | Chỉ dùng biến môi trường được công khai có chủ đích; giữ secret trong runtime server. |
| Client state | Redux, Zustand, Context, query cache hoặc state của component chứa token hay dữ liệu nhạy cảm. | Giữ state ở mức tối thiểu; không lưu secret hoặc dữ liệu vượt quyền. |
| Browser storage | localStorage, sessionStorage, IndexedDB hoặc Cache Storage chứa token. | Tránh lưu credential có thể đọc bằng JavaScript; thiết kế session phía server và cookie phù hợp. |
| URL và navigation | Token hoặc dữ liệu nhạy cảm nằm trong query string, fragment hoặc redirect URL. | Dùng luồng xác thực an toàn; không đặt secret trong URL; kiểm soát referrer và redirect. |
| Log và telemetry | Console, analytics, error reporting hoặc replay ghi lại state và response. | Lọc, che và giới hạn dữ liệu thu thập; không log credential. |
| Cache | HTML hoặc JSON chứa dữ liệu cá nhân được CDN/shared cache lưu lại. | Đặt cache policy phù hợp, phân vùng cache theo quyền hoặc không cache nội dung nhạy cảm. |

Không thể chỉ kiểm tra giao diện cuối cùng. Cần kiểm tra cả HTML ban đầu, response của API, hydration data, JavaScript bundle, source map, browser storage và các bản ghi telemetry có liên quan.

## 3. Server-side rendering và hydration

Server-side rendering (SSR) tạo HTML ban đầu trên server rồi gửi xuống browser. Nhiều framework tiếp tục serialize dữ liệu cần thiết để client hydrate trang và tiếp tục tương tác. Nếu server component có quyền truy cập vào secret, việc truyền nguyên object đó qua ranh giới sang client component có thể làm secret xuất hiện trong HTML hoặc payload hydration.

Ví dụ không an toàn:

~~~text
serverData = {
    user: userRecord,
    billing: billingRecord,
    internalApiToken: serviceToken,
    permissions: internalPermissionObject
}

renderClientPage(props = serverData)
~~~

Ngay cả khi component chỉ hiển thị tên người dùng, framework có thể serialize toàn bộ props hoặc một phần object được truyền sang client. Không nên dựa vào việc component hiện tại chưa đọc trường nhạy cảm để tin rằng trường đó sẽ không được gửi.

Thiết kế an toàn là tạo DTO dành riêng cho browser:

~~~text
publicPageData = {
    displayName: userRecord.displayName,
    avatarUrl: approvedAvatarUrl,
    planLabel: publicPlanLabel
}

renderClientPage(props = publicPageData)
~~~

DTO phải được tạo từ allowlist các trường được phép công khai. Tránh sao chép toàn bộ entity rồi xóa một vài trường nhạy cảm vì entity có thể thay đổi theo thời gian và xuất hiện thêm trường mới. Kiểu dữ liệu riêng cho client giúp ranh giới dữ liệu rõ ràng hơn.

Với framework có server component và client component, cần hiểu chính xác ranh giới serialize của framework. Dữ liệu chỉ được dùng trên server nên tiếp tục ở server. Khi client cần thực hiện thao tác có đặc quyền, gửi request tới endpoint server đã xác thực và authorize; endpoint lấy secret từ cấu hình server và thực hiện thao tác thay cho client.

## 4. Không đưa secret vào HTML dưới bất kỳ hình thức ẩn nào

Secret không được đặt trong các vị trí sau với giả định rằng người dùng sẽ không nhìn thấy:

- Hidden input hoặc phần tử bị ẩn bằng CSS.
- HTML comment hoặc nội dung template chưa được hiển thị.
- data-* attribute, meta tag hoặc thuộc tính tùy chỉnh.
- Script block chứa JSON khởi tạo state.
- Inline JavaScript, biến global hoặc cấu hình gắn trên window.
- URL, query string, fragment hoặc form field được gửi xuống browser.
- Nội dung tải trước, prefetch, preload hoặc response dành cho một component khác.

Ví dụ HTML không an toàn:

~~~html
<input type="hidden" id="service-token" value="SERVER_SECRET">
<div data-api-key="SERVER_SECRET"></div>
<!-- internal credential: SERVER_SECRET -->
<script>
  window.initialState = { serviceToken: "SERVER_SECRET" };
</script>
~~~

Các giá trị trên đều nằm trong response mà người dùng có thể xem. Đổi kiểu input, thêm CSS display:none hoặc chuyển secret sang comment không thay đổi điều đó.

HTML chỉ nên chứa dữ liệu hiển thị hoặc dữ liệu phía client được phép biết. Nếu cần một giá trị điều khiển như CSRF token, chỉ sử dụng cơ chế được framework hoặc kiến trúc bảo mật quy định, gắn với phiên phù hợp và giới hạn mục đích. CSRF token được thiết kế để browser gửi lại trong một request cụ thể không phải là API credential dùng để gọi dịch vụ tùy ý; vẫn phải bảo vệ nó khỏi XSS và không tái sử dụng cho mục đích khác.

## 5. Client state không phải kho bí mật

State phía client giúp giao diện phản hồi nhanh và chia sẻ dữ liệu giữa component. Tuy nhiên, state thường có thể được quan sát bằng DevTools, extension, công cụ debug hoặc mã JavaScript cùng origin. Một số thư viện còn persist state vào localStorage, IndexedDB hoặc tự động gửi state đến hệ thống theo dõi lỗi.

Không lưu những dữ liệu sau trong state client:

- Private key, client secret, server API key hoặc credential của dịch vụ.
- Refresh token hoặc access token dài hạn có quyền rộng.
- Mật khẩu, mã khôi phục hoặc nội dung xác thực.
- Session identifier được thiết kế để chỉ server quản lý.
- Object nội bộ chứa trường nhạy cảm mà component không cần dùng.

State cũng không phải nguồn đáng tin để quyết định quyền. Người dùng có thể sửa state bằng DevTools hoặc gửi request API trực tiếp mà không đi qua giao diện. Ẩn nút quản trị hoặc đặt isAdmin=false ở client không thay thế authorization ở server. Server phải xác thực principal và kiểm tra quyền trên từng thao tác.

### 5.1 State management và debug tools

Các thư viện quản lý state, query cache và công cụ debug có thể lưu snapshot để hỗ trợ phát triển. Nếu snapshot chứa token hoặc dữ liệu nhạy cảm, nó có thể bị giữ lại trong bộ nhớ, file export, log hoặc báo cáo lỗi.

- Chỉ đưa vào state những trường component thực sự cần.
- Không đưa toàn bộ response của backend vào store nếu response có dữ liệu nội bộ.
- Tắt hoặc giới hạn state persistence cho dữ liệu nhạy cảm.
- Cấu hình DevTools và error reporting để bỏ qua trường credential và payload nhạy cảm.
- Không bật debug logging chứa request header, cookie hoặc response body trong môi trường production.
- Xóa state theo vòng đời phiên khi đăng xuất, đổi tài khoản hoặc chuyển tenant; đồng thời vô hiệu hóa phiên phía server theo chính sách.

Xóa state khi logout giúp giảm dữ liệu còn sót trên thiết bị dùng chung, nhưng không thu hồi một secret đã bị sao chép. Nếu credential đã lộ, phải thu hồi hoặc xoay vòng credential ở phía server.

## 6. Token, cookie và session trong ứng dụng browser

Không phải mọi kiến trúc xác thực đều giống nhau. Cần chọn cách quản lý session phù hợp với mô hình ứng dụng, nhưng không biến browser thành nơi giữ credential dài hạn.

### 6.1 Ưu tiên session do server quản lý khi phù hợp

Với ứng dụng web truyền thống hoặc mô hình Backend for Frontend (BFF), server có thể giữ access token và refresh token ở phía server, còn browser chỉ giữ cookie session có đặc tính phù hợp:

- **HttpOnly:** JavaScript phía trang không đọc được cookie qua document.cookie.
- **Secure:** cookie chỉ được gửi qua kết nối HTTPS.
- **SameSite:** giảm việc cookie được gửi trong một số request cross-site; chọn Strict, Lax hoặc None theo luồng nghiệp vụ.
- **Path và Domain:** giới hạn phạm vi cookie theo ứng dụng cần thiết.
- **Thời hạn:** dùng tuổi thọ hợp lý, xoay vòng session và vô hiệu hóa khi logout hoặc khi có sự kiện bảo mật.

Cookie HttpOnly làm giảm khả năng đánh cắp giá trị cookie bằng JavaScript, nhưng không ngăn XSS thực hiện hành động thay người dùng trong phiên hiện tại. Cookie được browser tự động gửi kèm request, nên vẫn cần biện pháp chống CSRF phù hợp như kiểm tra Origin, token CSRF theo thiết kế, SameSite và xác thực request thay đổi trạng thái.

### 6.2 Khi browser cần access token

Một số SPA hoặc ứng dụng liên kết với identity provider có thể cần access token ở client. Khi đó:

- Chọn token có audience và scope tối thiểu, thời hạn ngắn và khả năng thu hồi phù hợp.
- Không đưa refresh token hoặc client secret vào HTML, bundle hay localStorage.
- Đánh giá kỹ cách lưu token; bộ nhớ chỉ tồn tại trong phiên giảm thời gian lưu lâu dài nhưng vẫn có thể bị đọc bởi XSS.
- Dùng Authorization Code Flow với PKCE cho ứng dụng công khai theo hướng dẫn của nhà cung cấp danh tính.
- Không coi CORS là cơ chế bảo vệ token; CORS không ngăn người dùng đọc dữ liệu mà browser đã nhận hợp lệ.
- Có kế hoạch xử lý token bị lộ, xoay vòng và thu hồi.

Nếu kiến trúc không yêu cầu JavaScript trực tiếp nắm giữ access token, BFF thường giúp thu hẹp số nơi token xuất hiện. Không thể khẳng định một cách lưu trữ phía client là an toàn trước XSS; mọi token mà JavaScript có thể sử dụng đều có thể bị mã độc cùng origin lạm dụng.

## 7. Đưa secret vào JavaScript bundle và cấu hình build

Các biến môi trường dùng trong frontend thường được thay thế vào thời điểm build. Một số công cụ chỉ công khai các biến có tiền tố nhất định, nhưng tiền tố đó chỉ là quy ước để đưa dữ liệu vào bundle, không phải cơ chế bảo vệ.

Ví dụ nguy hiểm:

~~~text
PUBLIC_PAYMENT_SECRET = environment.PAYMENT_PRIVATE_KEY
bundleConfig.paymentSecret = PUBLIC_PAYMENT_SECRET
~~~

Khi build hoàn tất, giá trị có thể xuất hiện dưới dạng chuỗi trong JavaScript bundle, source map hoặc file cấu hình được tải xuống. Minify, obfuscate hoặc tách chunk không giữ bí mật cho giá trị đó.

Các kiểm soát cần có:

1. Phân tách cấu hình server và cấu hình browser thành hai schema hoặc hai nguồn rõ ràng.
2. Chỉ đưa vào bundle những giá trị được xác định là public, ví dụ endpoint công khai hoặc public client identifier.
3. Không dùng tiền tố PUBLIC, VITE_, NEXT_PUBLIC_ hoặc tên tương tự cho secret.
4. Quét bundle, source map và artifact build để phát hiện chuỗi credential trước khi phát hành.
5. Hạn chế quyền truy cập source map nếu chúng chứa thông tin nội bộ; tuy nhiên, không dựa vào việc ẩn source map để bảo vệ secret.
6. Quản lý secret ở secret manager hoặc cấu hình runtime phía server; cấp quyền tối thiểu cho tiến trình cần sử dụng.

Nếu một key phải được đặt trong browser để gọi API công khai, hãy giới hạn domain, API, quota và quyền ở phía nhà cung cấp. Giá trị đó phải được xem là public và có cơ chế giám sát, giới hạn lạm dụng và xoay vòng.

## 8. API server thay mặt browser sử dụng secret

Khi browser cần thao tác với dịch vụ bên ngoài yêu cầu credential riêng, server nên làm lớp trung gian. Browser gửi một yêu cầu nghiệp vụ đã xác thực; server kiểm tra input, quyền, giới hạn và thực hiện request tới upstream bằng credential lưu phía server.

~~~mermaid
flowchart TD
    A[Browser gửi yêu cầu nghiệp vụ] --> B[Server xác thực session]
    B --> C[Validate input và kiểm tra quyền]
    C --> D[Server lấy credential từ secret store]
    D --> E[Server gọi upstream với quyền tối thiểu]
    E --> F[Kiểm tra response và lọc trường]
    F --> G[Trả DTO công khai cho browser]
~~~

Ví dụ, frontend cần hiển thị trạng thái giao hàng từ một nhà cung cấp. Không nhúng API key của nhà cung cấp vào JavaScript. Browser gọi endpoint của ứng dụng với mã đơn hàng; server kiểm tra người dùng có quyền xem đơn đó, gọi nhà cung cấp bằng API key server-side, rồi trả về trạng thái và thời gian giao dự kiến đã được chọn lọc.

Endpoint trung gian không được trở thành proxy tùy ý. Nó phải:

- Xác thực người gọi và authorize tài nguyên cụ thể.
- Validate mã định danh, URL hoặc tham số do client gửi.
- Chỉ gọi host và API được cấu hình; tránh server-side request forgery.
- Giới hạn số request, kích thước response, timeout và retry.
- Không chuyển tiếp tùy tiện header xác thực từ client sang upstream.
- Lọc response theo allowlist, loại bỏ credential và metadata nội bộ.
- Log trạng thái và mã tương quan mà không ghi secret.

## 9. Bảo vệ response, cache và dữ liệu đã render

Ngay cả khi HTML không chứa credential, response vẫn có thể chứa dữ liệu cá nhân hoặc dữ liệu nghiệp vụ mà người khác không được xem. Server cần xác định chính sách cache cho từng loại response:

- Với trang hoặc API chứa dữ liệu cá nhân, session hoặc thông tin nhạy cảm, cân nhắc Cache-Control: private, no-store theo yêu cầu bảo mật và trải nghiệm.
- Không để CDN hoặc shared cache lưu response theo URL chung nếu nội dung phụ thuộc người dùng hoặc tenant mà cache key không phân vùng đúng.
- Không đưa token hay dữ liệu nhạy cảm vào URL vì URL có thể xuất hiện trong browser history, access log, analytics và Referer.
- Khi sử dụng prefetch, service worker hoặc Cache Storage, kiểm tra response nào được lưu và ai có thể đọc lại.
- Khi đăng xuất hoặc đổi tài khoản, xóa dữ liệu client liên quan và bảo đảm server không trả lại dữ liệu phiên cũ.
- Thiết lập Referrer-Policy phù hợp để giảm rò rỉ đường dẫn hoặc query string sang origin khác; tốt nhất không đặt secret trong URL ngay từ đầu.

Cache-Control không thay thế authorization. Mỗi request lấy dữ liệu vẫn cần xác thực và kiểm tra quyền. Một response no-store cũng không ngăn người dùng đã nhận nội dung chụp màn hình hoặc lưu bản sao; mục tiêu là giảm lưu trữ ngoài ý muốn và tránh chia sẻ qua cache trung gian.

## 10. Output encoding và XSS vẫn cần thiết

Không render secret là một kiểm soát giảm thiểu rò rỉ dữ liệu, nhưng ứng dụng vẫn phải xử lý mọi dữ liệu được phép hiển thị theo đúng ngữ cảnh. Tên người dùng, thông báo lỗi, tên tệp và nội dung từ upstream có thể chứa ký tự do người dùng kiểm soát.

- HTML text cần được escape bằng template engine hoặc API đặt text.
- HTML attribute cần encoding phù hợp và tên attribute phải do ứng dụng kiểm soát.
- URL cần parse, kiểm tra scheme/host theo chính sách, rồi encode trong attribute nếu được nhúng vào HTML.
- JavaScript nên nhận dữ liệu qua cấu trúc được serialize an toàn hoặc DOM API; tránh nối chuỗi vào script.
- JSON response cần serializer chuẩn và Content-Type chính xác.
- Nội dung HTML do người dùng tạo cần sanitizer allowlist chuyên dụng nếu sản phẩm thực sự cho phép HTML.

Không dùng output encoding để cố giữ một secret trong HTML. Encoding chỉ bảo vệ cú pháp tại sink; người dùng vẫn có thể đọc giá trị đã encode và giải mã nó. Nếu một giá trị phải giữ bí mật, đừng gửi nó xuống browser.

## 11. Phát hiện và ứng phó khi secret đã bị render

Kiểm soát phòng ngừa cần đi kèm khả năng phát hiện. Có thể xây dựng kiểm tra trong CI/CD và kiểm tra runtime có chọn lọc:

- Quét JavaScript bundle, source map, file cấu hình public và artifact phát hành bằng công cụ phát hiện secret.
- Kiểm thử response SSR và hydration để bảo đảm các trường nhạy cảm không xuất hiện.
- Kiểm tra DOM, browser storage và state snapshot trong các kịch bản đăng nhập, logout, đổi tenant và lỗi upstream.
- Kiểm tra API response với tài khoản có quyền khác nhau để phát hiện rò rỉ dữ liệu chéo người dùng.
- Rà soát log, analytics, session replay và hệ thống báo lỗi để phát hiện credential bị thu thập.
- Cảnh báo khi một endpoint công khai trả trường nội bộ hoặc kích thước response tăng bất thường.

Nếu phát hiện secret đã xuất hiện trong HTML, bundle, state hoặc log:

1. Xác định loại credential, phạm vi quyền, thời gian bị phơi lộ và các bản phát hành có chứa nó.
2. Thu hồi hoặc xoay vòng credential ở hệ thống phát hành; xóa secret cũ khỏi cấu hình đang hoạt động.
3. Kiểm tra log truy cập và hoạt động bất thường trong khoảng thời gian liên quan.
4. Xóa hoặc thay thế artifact, cache, source map và bản ghi telemetry có chứa secret khi có thể.
5. Sửa luồng dữ liệu để secret không còn đi qua ranh giới browser.
6. Thêm kiểm thử hồi quy cho SSR, hydration, bundle, API và state để ngăn tái diễn.

Xóa chuỗi khỏi DOM hoặc deploy bundle mới không thu hồi được credential đã bị người dùng hoặc bên thứ ba sao chép. Phải xử lý credential như đã lộ và xoay vòng theo quy trình sự cố.

## 12. Checklist review

- [ ] Không có mật khẩu, private key, client secret, server API key hoặc refresh token trong HTML response.
- [ ] SSR chỉ truyền DTO allowlist sang client component.
- [ ] Hydration payload không chứa object server hoặc trường nhạy cảm không cần thiết.
- [ ] JavaScript bundle, source map và cấu hình public không chứa secret.
- [ ] Client state và query cache chỉ giữ dữ liệu cần thiết; không persist credential.
- [ ] localStorage, sessionStorage, IndexedDB và Cache Storage không chứa secret dài hạn.
- [ ] Session cookie dùng thuộc tính phù hợp; CSRF được xử lý theo kiến trúc.
- [ ] Server kiểm tra authorization cho từng request; không tin state hoặc cờ quyền ở client.
- [ ] API trung gian dùng credential server-side, giới hạn upstream và lọc response.
- [ ] Cache và CDN không chia sẻ response nhạy cảm giữa người dùng hoặc tenant.
- [ ] URL, log, analytics và error reporting không thu thập credential.
- [ ] Có kiểm thử tự động cho HTML, hydration, bundle, API response và state.
- [ ] Có quy trình thu hồi/xoay vòng credential khi phát hiện rò rỉ.

Browser phải được xem là môi trường công khai đối với dữ liệu mà nó nhận. Khi server giữ credential, lọc dữ liệu tại ranh giới server/client, kiểm tra quyền trên mỗi request và chỉ gửi DTO tối thiểu, ứng dụng giảm nguy cơ lộ secret qua HTML, JavaScript, hydration và client state. Mọi dữ liệu được phép gửi xuống vẫn cần được encode theo đúng ngữ cảnh khi render.
