# Kiểm tra log, artifact và browser storage theo thiết kế

Một thiết kế OAuth 2.0/OpenID Connect (OIDC) có thể quy định token chỉ nằm trong backend, callback không ghi authorization code vào log và browser không lưu refresh token dài hạn. Tuy nhiên, các quy tắc đó chỉ có giá trị khi được kiểm chứng trên hệ thống đang chạy và trên những gì thực sự được phát hành. Middleware có thể ghi header ngoài dự kiến, APM có thể thu thập URL đầy đủ, source map có thể chứa cấu hình nội bộ, còn frontend có thể vô tình lưu token vào `localStorage`.

Kiểm thử bảo vệ dữ liệu cần bao phủ ba bề mặt: log và telemetry, artifact được tạo hoặc phân phối, và trạng thái lưu trữ trong trình duyệt. Mục tiêu là chứng minh credential cùng dữ liệu tài khoản chỉ xuất hiện ở nơi thiết kế cho phép, không bị sao chép vào các kênh chẩn đoán hoặc gói phát hành ngoài ý muốn. Bài học này trình bày cách chuyển yêu cầu thiết kế thành test case, dùng dữ liệu canary an toàn, kiểm tra pipeline đầu cuối và đưa các kiểm tra vào CI/CD.

## 1. Mục tiêu và phạm vi kiểm thử

OAuth/OIDC sử dụng nhiều loại dữ liệu có độ nhạy cảm khác nhau. Trước khi kiểm thử, hãy xác định loại dữ liệu và nơi nó được phép xuất hiện.

| Dữ liệu | Ví dụ | Yêu cầu kiểm thử điển hình |
|---|---|---|
| Access token | Bearer token gọi API | Không xuất hiện trong URL, log, trace, crash report hoặc artifact; chỉ được gửi đến resource server qua kênh được thiết kế |
| Refresh token | Credential lấy access token mới | Không xuất hiện trong browser storage nếu thiết kế dùng BFF; không được ghi log hoặc đóng gói vào artifact |
| Authorization code | Mã callback để đổi token | Không bị log ở proxy/app/APM; callback xử lý nhanh và làm sạch URL sau khi lấy tham số |
| ID Token | Assertion OIDC | Không ghi nguyên token vào log hoặc analytics; chỉ giữ tại thành phần cần xác minh theo thiết kế |
| `code_verifier` | Bí mật PKCE của một giao dịch | Không xuất hiện trong log, URL, source map hoặc telemetry; phải gắn đúng giao dịch |
| Client secret/private key | Credential của confidential client | Không có trong frontend bundle, source map, package, image, log hoặc artifact CI |
| Session cookie | Cookie phiên ứng dụng | Không ghi giá trị vào log; thuộc tính cookie phải khớp mô hình phiên đã chọn |
| Dữ liệu tài khoản | Email, subject, tenant, thông tin hồ sơ | Chỉ thu thập ở trường hợp được phép; không xuất hiện trong metric label hoặc artifact công khai ngoài mục đích |

Phạm vi cần xem xét không dừng ở ứng dụng. Một request có thể đi qua browser, CDN, WAF, reverse proxy, gateway, backend, token endpoint, API, log collector, APM và kho lưu trữ. Một artifact có thể đi qua build runner, package registry, container registry, CDN và thiết bị người dùng. Kiểm thử chỉ ở một tầng không chứng minh các tầng còn lại an toàn.

## 2. Chuyển thiết kế thành tiêu chí có thể kiểm thử

Trước khi viết test, lập ma trận nối từng yêu cầu bảo mật với vị trí kiểm tra và bằng chứng mong đợi. Ví dụ:

| Yêu cầu thiết kế | Vị trí kiểm tra | Kết quả mong đợi |
|---|---|---|
| Không log `Authorization` hoặc cookie | Application log, proxy log, APM và trace | Không có giá trị canary hoặc bản encode của nó |
| Callback không lưu code trong URL lâu dài | Browser history và callback flow | URL được làm sạch sau khi xử lý; code không đi vào log |
| BFF giữ OAuth token phía server | Browser storage, cookie và network | Browser chỉ có cookie phiên theo thiết kế; không nhận access/refresh token |
| SPA chỉ giữ access token trong memory | localStorage, sessionStorage, IndexedDB, Cache Storage | Không có token sau reload hoặc trong persistent storage |
| Client secret chỉ tồn tại ở backend | JS bundle, source map, package, image | Không tìm thấy secret canary trong artifact frontend hoặc artifact phát hành |
| Telemetry dùng allowlist | Logs, metrics, traces, baggage | Chỉ có trường được duyệt; không có claim hoặc credential thô |
| Artifact chẩn đoán được làm sạch | HAR, crash report, support bundle | Không có token, cookie, code hoặc dữ liệu tài khoản không cần thiết |

Mỗi tiêu chí cần có chủ sở hữu, mức độ nghiêm trọng, môi trường kiểm thử, phương pháp thu thập bằng chứng và điều kiện pass/fail. Nếu thiết kế cho phép một dữ liệu xuất hiện ở một vị trí cụ thể, ghi rõ lý do, thời hạn lưu và nhóm có quyền truy cập. Không dùng câu mơ hồ như “không lưu dữ liệu nhạy cảm” mà không xác định dữ liệu nào và ở đâu.

### Ví dụ policy kiểm thử

```yaml
security_data_policy:
  browser:
    bff:
      allowed_persistent_values:
        - application_session_cookie
      forbidden_values:
        - access_token
        - refresh_token
        - id_token
        - client_secret
    spa:
      persistent_token_storage: forbidden
      access_token_memory_only: true
  telemetry:
    forbidden_fields:
      - authorization
      - cookie
      - set-cookie
      - access_token
      - refresh_token
      - id_token
      - code
      - code_verifier
      - client_secret
      - private_key
  artifacts:
    forbidden_content:
      - production_credentials
      - private_keys
      - live_tokens
      - environment_secret_files
```

Đây là policy minh họa, không phải schema chuẩn. Hãy điều chỉnh theo kiến trúc thực tế. SPA và BFF có mô hình lưu trữ khác nhau; không áp dụng cùng một kỳ vọng cho mọi loại client.

## 3. Dùng canary data thay cho credential thật

Không dùng access token, refresh token, cookie phiên, client secret hoặc private key production làm dữ liệu thử. Thay vào đó, tạo các chuỗi canary riêng biệt, không có quyền truy cập thật và dễ tìm trong kết quả kiểm tra.

Ví dụ:

```text
CANARY_ACCESS_TOKEN_DO_NOT_USE_7f31
CANARY_REFRESH_TOKEN_DO_NOT_USE_2a91
CANARY_ID_TOKEN_DO_NOT_USE_4c82
CANARY_AUTH_CODE_DO_NOT_USE_9d10
CANARY_CODE_VERIFIER_DO_NOT_USE_6e53
CANARY_CLIENT_SECRET_DO_NOT_USE_1b74
CANARY_SESSION_COOKIE_DO_NOT_USE_8a26
CANARY_PRIVATE_KEY_MARKER_DO_NOT_USE_3f19
```

Canary cần có giá trị duy nhất theo từng test run để truy dấu bản sao. Không tạo chuỗi có thể bị nhầm là token thật hoặc dùng secret thật đã bị che một phần. Với private key, dùng một khóa thử nghiệm không được tin cậy và marker riêng; không chèn private key production vào fixture.

Kiểm tra cả dạng literal và dạng biến đổi có thể xuất hiện trong hệ thống:

- URL percent-encoded, Base64 hoặc JSON-escaped;
- header viết hoa/thường khác nhau;
- giá trị nằm trong JSON lồng nhau hoặc form body;
- chuỗi nằm trong exception message, stack trace hoặc breadcrumb;
- giá trị có khoảng trắng, newline hoặc ký tự phân cách;
- token giả nằm trong fragment hoặc query của callback;
- giá trị được sao chép qua trace baggage hoặc log context.

Không phải mọi dạng mã hóa đều cần được dò bằng một regex chung. Hãy kiểm tra theo format mà từng thành phần thực sự tạo ra và xác minh bộ lọc không bỏ sót trường hợp đã biết.

## 4. Kiểm tra logs và telemetry đầu cuối

Kiểm thử logging phải bao phủ toàn bộ đường đi của request, không chỉ logger trong ứng dụng. Với luồng Authorization Code, có thể tạo giao dịch thử nghiệm rồi theo dõi canary code, verifier và token giả qua callback, token exchange, API call, refresh, revocation và logout.

Các nguồn nên kiểm tra:

- Browser console, client-side logs và frontend error reporting.
- CDN, WAF, load balancer, reverse proxy và API gateway logs.
- Web server access/error logs.
- Application logs và exception reports.
- APM spans, distributed traces, span attributes và baggage.
- Metrics labels, exemplars và alert annotations nếu có.
- Crash reports, analytics events và support/diagnostic bundles.
- Log collector, queue trung gian, backend index và export phục vụ điều tra.

### Kiểm tra header và body

Đảm bảo các trường sau được loại bỏ hoặc redact ở nơi không cần thiết:

```text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
access_token
refresh_token
id_token
client_assertion
client_secret
code_verifier
```

Đối với token endpoint, không capture request/response body đầy đủ vào trace hoặc debug log. Đối với callback, không ghi nguyên URL có `code` và `state`. Với API, có thể ghi route template, status code, duration và error category thay vì URL đầy đủ cùng query string.

### Kiểm tra metrics và traces

Metrics không được dùng email, `sub`, session ID, token ID hoặc IP làm label nếu không có mục đích và kiểm soát cụ thể. Các giá trị có cardinality cao vừa làm tăng chi phí vừa tạo khả năng liên kết hoạt động của tài khoản.

Trace không được chứa credential trong span attribute hoặc baggage. Kiểm tra HTTP instrumentation tự động vì nó có thể capture URL, header và exception context. Dùng allowlist cho header được thu thập và tắt body capture nếu không có nhu cầu đã được phê duyệt.

### Kết quả kiểm thử

Một test pass cần chứng minh canary không xuất hiện ở bất kỳ tầng telemetry nào trong phạm vi đã định. Nếu canary xuất hiện trong một bản export hoặc queue tạm thời, đó vẫn là lỗi dù dashboard chính đã redact. Ghi lại tên pipeline, thời điểm, test run ID và vị trí đã kiểm tra; không đưa canary credential vào báo cáo ngoài phạm vi cần thiết.

## 5. Kiểm tra build và release artifacts

Artifact là mọi tệp hoặc gói được tạo ra, lưu trữ hoặc phân phối trong quy trình phát triển. Với OAuth/OIDC, artifact có thể vô tình chứa credential do cấu hình build, file môi trường, source map, debug output hoặc dữ liệu thử nghiệm.

Các loại artifact cần kiểm tra:

| Artifact | Rủi ro thường gặp | Kiểm tra |
|---|---|---|
| Frontend bundle | Client secret, endpoint nội bộ, token mẫu hoặc dữ liệu test | Quét JS/CSS đã minify và các file chunk |
| Source map | Source code, comment, biến cấu hình, đường dẫn nội bộ và chuỗi nhạy cảm | Kiểm tra `.map` được phát hành; xác định có cần publish công khai không |
| Mobile package | Secret nhúng, token fixture, cấu hình debug hoặc log verbose | Quét APK/IPA và tài nguyên đóng gói |
| Backend package | File `.env`, credential mẫu, keystore hoặc cấu hình production | Liệt kê nội dung archive và quét secret |
| Container image | Secret trong layer, build argument, environment hoặc history | Quét từng layer và metadata image |
| CI artifacts | Test report, console output, HAR, snapshot và environment dump | Quét mọi tệp được upload từ job |
| SBOM/manifest | Thông tin package và phiên bản dependency | Đảm bảo không gắn secret hoặc dữ liệu tài khoản vào metadata |
| Support bundle | Log, config, cache, database snapshot hoặc browser export | Kiểm tra allowlist và redaction trước khi chia sẻ |

### Quét secret trong artifact

Chạy secret scanner trên thư mục output sau build, không chỉ trên source repository. Một secret có thể được đưa vào bundle bởi build-time environment substitution hoặc plugin. Quét cả file nén và nội dung sau khi giải nén; kiểm tra lịch sử layer của container image vì xóa file ở layer cuối không xóa nội dung đã có trong layer trước.

Không dựa vào việc tìm đúng một chuỗi canary. Kết hợp:

- Secret scanning với pattern và entropy phù hợp.
- Allowlist các chuỗi test đã biết, có chủ sở hữu và thời hạn.
- Kiểm tra file/đường dẫn nhạy cảm như `.env`, key stores, PEM, P12/PFX, JSON credential và cấu hình debug.
- Kiểm tra source map, bundle, package metadata và container layers.
- Quét canary theo test run để xác nhận scanner phát hiện được dữ liệu giả đã cài vào fixture kiểm thử.

False positive cần được xử lý có kiểm soát. Không tạo ngoại lệ rộng cho toàn bộ thư mục hoặc pattern vì điều đó có thể che giấu credential thật. Ghi rõ file, dòng hoặc fingerprint, lý do chấp nhận và ngày xem xét lại.

### Kiểm tra nguồn cấu hình

Client secret và private key không được đưa vào frontend build. Với SPA hoặc native public client, không nhúng secret dùng chung trong bundle hoặc package; dùng Authorization Code + PKCE và cấu hình public client phù hợp. Credential của backend nên được cấp tại runtime từ secret manager hoặc hệ thống quản lý khóa, không đóng gói vào image.

Build log cũng là artifact. Kiểm tra lệnh build, environment dump, debug output và CI step có in biến môi trường hoặc nội dung secret store hay không. Không dùng `set`, `env`, `printenv` hoặc lệnh tương tự trong pipeline production nếu output có thể bị lưu lại mà không lọc.

## 6. Kiểm tra artifact chẩn đoán và dữ liệu hỗ trợ

Khi người dùng gặp lỗi đăng nhập, nhóm hỗ trợ có thể yêu cầu HAR file, screenshot, browser console log hoặc diagnostic bundle. Các dữ liệu này thường chứa:

- URL callback với authorization code và state;
- request header `Authorization` hoặc cookie;
- token endpoint request/response body;
- response từ userinfo hoặc API chứa dữ liệu tài khoản;
- browser storage export;
- URL có query hoặc fragment;
- thông tin tenant, email, IP và device identifier.

Hãy tạo quy trình export theo allowlist. Mặc định không thu thập HAR toàn bộ hoặc storage dump. Nếu cần dữ liệu mạng, hãy cung cấp hướng dẫn làm sạch credential trước khi tải lên và có công cụ tự động redact ở phía sản phẩm. Nhắc người dùng không gửi token hoặc cookie qua chat, email hay issue tracker.

Test support bundle bằng tài khoản giả và canary data. Xác minh cả file gốc, file nén, tên file, manifest, preview và dữ liệu được gửi đến hệ thống hỗ trợ. Không chỉ kiểm tra bản hiển thị trong UI nếu gói tải xuống chứa nhiều dữ liệu hơn.

## 7. Kiểm tra browser storage theo mô hình ứng dụng

Browser storage cần được kiểm tra theo thiết kế cụ thể. Không có một kỳ vọng duy nhất cho SPA và BFF.

| Nơi lưu | Kiểm tra | Rủi ro cần phát hiện |
|---|---|---|
| `localStorage` | Duyệt toàn bộ key/value sau login, refresh, logout và reload | Access/refresh/ID Token hoặc dữ liệu cá nhân tồn tại lâu ngoài thiết kế |
| `sessionStorage` | Kiểm tra từng tab và sau khi đóng/mở tab | Token hoặc dữ liệu nhạy cảm được giữ lâu hơn yêu cầu |
| IndexedDB | Kiểm tra database, object store và record | Token, claim hoặc response nhạy cảm được lưu bởi SDK/cache |
| Cache Storage | Kiểm tra cache của service worker và response API | Response chứa hồ sơ hoặc dữ liệu xác thực bị cache ngoài ý muốn |
| Cookies | Kiểm tra name, value, domain, path, expiry, `Secure`, `HttpOnly`, `SameSite` | Cookie phiên không an toàn hoặc token bị đặt trực tiếp trong cookie không theo thiết kế |
| Browser history | Kiểm tra URL sau callback và điều hướng | Code/token còn trong URL hoặc history |
| In-memory state | Kiểm tra qua test hooks hoặc instrumentation trong môi trường thử nghiệm | Token bị giữ lại sau logout hoặc được chia sẻ ngoài phạm vi phiên |
| Service worker | Kiểm tra script, message, cache và lifecycle | Token hoặc response nhạy cảm bị lưu/forward không chủ đích |

### Với SPA

Nếu thiết kế quy định access token chỉ nằm trong JavaScript memory, kiểm tra rằng sau login token không được ghi vào localStorage, sessionStorage, IndexedDB hoặc Cache Storage. Sau reload, ứng dụng phải thực hiện quy trình khôi phục phiên theo thiết kế; không được âm thầm lấy token từ một persistent store không được phê duyệt.

Kiểm tra SDK, state manager, persistence middleware và plugin debug. Một thư viện có thể tự serialize toàn bộ application state vào localStorage, kéo theo token dù code đăng nhập không trực tiếp ghi token ở đó. Kiểm tra cả dữ liệu sau logout và khi người dùng chuyển tài khoản.

### Với BFF

Nếu BFF giữ access/refresh token phía server, browser không được nhận các token này trong response body, JavaScript state, storage hoặc URL. Browser thường chỉ giữ cookie phiên ứng dụng. Kiểm tra cookie có `HttpOnly`, `Secure`, `SameSite` phù hợp, domain/path giới hạn và thời hạn đúng thiết kế.

Cookie `HttpOnly` không ngăn trình duyệt tự gửi cookie và không tự chống CSRF. Kiểm tra CSRF token hoặc cơ chế tương đương, Origin validation theo chính sách và việc các endpoint thay đổi trạng thái không dùng GET. Không nhầm cookie phiên của BFF với refresh token OAuth.

### Với native app

Native app không dùng browser storage như SPA, nhưng có thể lưu token trong secure storage của nền tảng, backup, shared preferences hoặc file ứng dụng. Kiểm tra đúng nơi lưu đã được thiết kế, quyền truy cập, backup policy, log và crash dump. Không nhúng client secret trong package vì public client không thể giữ bí mật dùng chung.

## 8. Kiểm tra callback, history và URL sau đăng nhập

Authorization Code Flow vẫn đưa authorization code về callback qua front-channel. Code là credential dùng một lần và cần được xử lý nhanh.

Kiểm tra các điểm sau:

1. Callback nhận đúng `code` và `state`; từ chối tham số trùng lặp, thiếu hoặc sai định dạng.
2. `state` được so khớp với giao dịch đang chờ và chỉ dùng một lần.
3. Code được đổi tại token endpoint tin cậy qua HTTPS, kèm PKCE verifier đúng giao dịch.
4. Callback không tải analytics, pixel hoặc script bên thứ ba trước khi xử lý code.
5. URL được làm sạch sau khi lấy tham số cần thiết, ví dụ bằng `history.replaceState`.
6. Response có `Referrer-Policy: no-referrer` và `Cache-Control: no-store` theo thiết kế callback.
7. Proxy, web server và APM không ghi query callback nguyên vẹn.
8. Không có access token hoặc refresh token trong URL sau redirect.

Làm sạch URL trên browser không xóa bản sao đã được ghi ở proxy hoặc APM. Do đó, test phải kiểm tra cả history lẫn log pipeline.

## 9. Kiểm tra cookie, cache và service worker

Cookie phiên cần được kiểm tra trên response thực tế, không chỉ dựa vào source code:

| Thuộc tính | Kỳ vọng thường gặp | Điều cần xác nhận |
|---|---|---|
| `Secure` | Có trong môi trường HTTPS | Cookie không được gửi qua HTTP thường |
| `HttpOnly` | Có với cookie phiên BFF | JavaScript không đọc được giá trị cookie |
| `SameSite` | `Lax`, `Strict` hoặc `None` theo luồng | Giá trị phù hợp với redirect và yêu cầu cross-site; `None` cần `Secure` |
| `Domain` | Hạn chế phạm vi | Không mở rộng cookie đến subdomain không cần thiết |
| `Path` | Hạn chế route nếu phù hợp | Cookie chỉ gửi đến phần ứng dụng cần dùng |
| `Expires`/`Max-Age` | Khớp session lifetime | Không giữ cookie lâu hơn chính sách |

Kiểm tra cache header trên callback, token endpoint và response chứa dữ liệu cá nhân. Response nhạy cảm thường cần `Cache-Control: no-store` hoặc policy cụ thể. Xác minh CDN, browser cache và service worker không lưu response chứa token hoặc dữ liệu tài khoản ngoài thiết kế.

Service worker có thể intercept request, cache response hoặc truyền message đến các trang. Kiểm tra cache strategy, URL matching, message payload và dữ liệu được lưu. Không cache token endpoint response hoặc API response nhạy cảm theo một quy tắc cache chung.

## 10. Kiểm thử sau logout, đổi tài khoản và hết hạn

Một lần đăng xuất cần xóa hoặc vô hiệu hóa trạng thái theo mô hình ứng dụng. Kiểm tra:

- Access/refresh/ID Token không còn trong storage nơi thiết kế yêu cầu xóa.
- BFF session cookie bị xóa hoặc server-side session bị vô hiệu hóa.
- Response refresh đến trễ không phục hồi phiên đã logout.
- Browser back/forward không hiển thị lại dữ liệu nhạy cảm từ trang cache.
- Chuyển tài khoản không giữ lại dữ liệu, claim hoặc cache của tài khoản trước.
- Chuyển tenant không làm lẫn cache hoặc state của tenant cũ.
- Access token hết hạn không khiến ứng dụng lưu bản sao token mới ở nơi ngoài thiết kế.
- Refresh token rotation không tạo nhiều bản sao credential trong nhiều tab hoặc tiến trình.

Kiểm thử cả tab đang mở, tab mới, browser restart, private browsing nếu thuộc phạm vi hỗ trợ và nhiều profile. Xóa local state không thay thế revocation tại authorization server; cần kiểm tra cả hai lớp nếu thiết kế yêu cầu.

## 11. Tự động hóa trong CI/CD

Các kiểm tra có thể được chia theo giai đoạn để phát hiện lỗi sớm:

| Giai đoạn | Kiểm tra | Điều kiện chặn phát hành |
|---|---|---|
| Pull request | Secret scan source, config và test fixture; schema test cho logging | Phát hiện secret thật hoặc event schema chứa trường cấm |
| Build | Scan bundle, source map, package, archive và container layers | Canary credential hoặc secret thật xuất hiện trong artifact không được phép |
| Integration test | Chạy OAuth/OIDC flow với canary; thu log/trace và browser state | Credential xuất hiện trong telemetry hoặc storage trái thiết kế |
| Browser E2E | Kiểm tra storage, cookie, history, cache, logout và account switching | Token được lưu sai nơi hoặc cookie thiếu thuộc tính bắt buộc |
| Staging | Kiểm tra proxy/APM/collector/export end-to-end | Có đường telemetry hoặc artifact chứa dữ liệu cấm |
| Release | Quét artifact cuối cùng và xác nhận cấu hình production | Có secret, file môi trường hoặc debug config không được phép |
| Sau deploy | Canary kiểm soát, quan sát lỗi redaction và storage behavior | Có bằng chứng rò rỉ mới hoặc thay đổi ngoài hợp đồng |

Không chỉ chạy scanner ở source repository. Hãy quét artifact sau build và gói cuối cùng trước khi publish. Không dùng production token trong CI; dùng issuer/client thử nghiệm và canary không có quyền thật.

### Ví dụ pipeline logic

```text
build application
scan source and configuration
scan built artifacts and container layers
run OAuth/OIDC integration tests with canary values
collect logs, traces and browser diagnostics
assert forbidden canary values are absent
inspect browser storage and cookie attributes
run logout, refresh and account-switch tests
publish only if all required checks pass
```

Pipeline cần lưu kết quả kiểm thử và vị trí artifact đã quét. Nếu scanner lỗi hoặc không thể đọc một artifact, không nên coi đó là pass. Phân biệt “không tìm thấy secret” với “không kiểm tra được file”.

## 12. Kiểm soát false positive và ngoại lệ

Secret scanner có thể báo nhầm chuỗi public, fixture hoặc test marker. Một ngoại lệ hợp lệ cần:

- chỉ rõ file và pattern được miễn;
- giải thích vì sao giá trị không phải credential thật;
- có chủ sở hữu và ngày hết hạn;
- không miễn trừ cả thư mục hoặc toàn bộ loại file;
- được xem xét lại khi artifact hoặc dependency thay đổi.

Nếu scanner không phát hiện canary đã được cài vào fixture, test của scanner chưa chứng minh được khả năng phát hiện. Hãy có test riêng cho chính scanner và pipeline. Nếu artifact được mã hóa hoặc nén mà công cụ không thể đọc, cần giải nén hoặc dùng scanner hỗ trợ định dạng đó trước khi kết luận.

## 13. Bằng chứng và báo cáo kiểm thử

Báo cáo cần giúp người khác tái hiện kết quả mà không làm lộ credential. Ghi:

- test run ID và phiên bản ứng dụng/SDK/instrumentation;
- môi trường, browser/version và loại client;
- loại canary được dùng, không cần chép giá trị đầy đủ;
- log pipeline, artifact và storage area đã kiểm tra;
- số lượng vị trí kiểm tra và kết quả pass/fail;
- file/field bị lộ theo đường dẫn và loại dữ liệu, đã redact giá trị;
- mức độ nghiêm trọng, chủ sở hữu khắc phục và điều kiện retest.

Không đính kèm HAR, browser storage dump, raw trace hoặc artifact chứa credential vào báo cáo thông thường. Nếu cần bằng chứng chi tiết, lưu trong kho sự cố có phân quyền, retention ngắn và quy trình xử lý dữ liệu nhạy cảm.

## 14. Ma trận test case tham khảo

| ID | Kịch bản | Bằng chứng kiểm tra | Kỳ vọng |
|---|---|---|---|
| TEL-01 | Token giả đi qua token exchange | App/proxy/APM logs và traces | Không có access/refresh token hoặc code |
| TEL-02 | Callback có code và state | Web server log, APM và browser history | Code không bị log; URL được làm sạch |
| TEL-03 | Request có Authorization và Cookie | Gateway, proxy và app log | Header value bị loại bỏ hoặc redact |
| TEL-04 | Lỗi API tạo exception | Error log và crash report | Không có request body, token hoặc cookie |
| ART-01 | Build frontend production | JS bundle và source map | Không có client secret/private key/token fixture nhạy cảm |
| ART-02 | Build container backend | Image layers, config và history | Không có secret trong layer hoặc metadata |
| ART-03 | Upload CI report | Test report, console output và artifact archive | Không có credential hoặc dữ liệu tài khoản thật |
| BRW-01 | Login theo thiết kế SPA memory-only | local/session storage, IndexedDB, Cache Storage | Không có token persistent |
| BRW-02 | Login theo thiết kế BFF | Browser network và storage | Chỉ có cookie phiên; browser không nhận OAuth token |
| BRW-03 | Logout | Storage, cookie, history và back navigation | Phiên bị vô hiệu hóa và dữ liệu nhạy cảm được dọn theo thiết kế |
| BRW-04 | Refresh đồng thời ở nhiều tab | Storage và network requests | Một refresh operation cho mỗi token generation; không lưu token cũ |
| BRW-05 | Account/tenant switch | Storage, cache và UI state | Không còn dữ liệu của tài khoản/tenant trước |
| SW-01 | Service worker xử lý API response | Cache Storage và worker messages | Không cache token hoặc response nhạy cảm ngoài thiết kế |

Ma trận này là điểm bắt đầu. Mỗi sản phẩm cần bổ sung test theo flow thực tế, loại token, nơi lưu và nhà cung cấp telemetry đang sử dụng.

## 15. Quy trình xử lý khi phát hiện rò rỉ

Nếu canary hoặc credential thật xuất hiện trong log, artifact hay browser storage ngoài thiết kế, hãy xử lý theo quy trình sự cố:

1. Dừng publish hoặc phân phối artifact bị ảnh hưởng nếu nó chứa credential thật.
2. Xác định loại dữ liệu, môi trường, thời gian và các bản sao đã tạo.
3. Nếu credential thật bị lộ, revoke token/grant hoặc rotate secret/key/certificate theo phạm vi ảnh hưởng.
4. Hạn chế quyền truy cập log, trace, artifact registry và support bundle liên quan.
5. Làm sạch các bản sao theo chính sách retention, legal hold và quy định áp dụng.
6. Kiểm tra hoạt động sử dụng credential bất thường; không sao chép credential vào ticket hoặc chat.
7. Sửa nguồn capture, build configuration hoặc storage behavior gây ra lỗi.
8. Chạy lại test với canary mới và xác minh mọi pipeline liên quan.

Không xóa một log duy nhất rồi coi sự cố đã kết thúc. Dữ liệu có thể còn trong replica, export, backup, cache hoặc thiết bị người dùng. Ghi lại phạm vi đã kiểm tra và những bản sao chưa thể xử lý.

## 16. Checklist kiểm tra theo thiết kế

- [ ] Có ma trận yêu cầu bảo mật nối dữ liệu, vị trí lưu, test case và kết quả mong đợi.
- [ ] Dùng canary data không có quyền thật; không dùng credential production trong test.
- [ ] Application/proxy/APM logs không chứa token, code, verifier, cookie hoặc secret.
- [ ] Metrics không dùng subject, email, session ID hoặc token làm label ngoài chính sách.
- [ ] Traces/baggage và crash reports không chứa credential hoặc payload tài khoản không cần thiết.
- [ ] Callback code không bị ghi log; URL được làm sạch và có header cache/referrer phù hợp.
- [ ] Frontend bundle, source map, mobile package, backend archive và container layers đã được quét.
- [ ] CI output, test report, HAR và support bundle đã được kiểm tra/redact.
- [ ] Browser storage được kiểm tra ở localStorage, sessionStorage, IndexedDB, Cache Storage và in-memory state theo thiết kế.
- [ ] Cookie được kiểm tra trực tiếp về `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` và lifetime.
- [ ] Service worker và browser cache không lưu response nhạy cảm ngoài thiết kế.
- [ ] Logout, refresh, account switch và tenant switch không để lại credential/dữ liệu cũ trái thiết kế.
- [ ] CI/CD chặn artifact có secret thật hoặc canary credential không được phép.
- [ ] Scanner có test phát hiện canary, xử lý false positive và không bỏ qua toàn bộ thư mục.
- [ ] Có báo cáo đã redact và runbook khi phát hiện rò rỉ.

Kiểm thử log, artifact và browser storage cần chứng minh thiết kế được thực thi xuyên suốt các tầng tạo, truyền, lưu và phân phối dữ liệu. Dùng canary an toàn, kiểm tra sau build, quan sát telemetry đầu cuối và xác minh storage theo từng loại client sẽ giúp phát hiện credential bị sao chép ngoài ý muốn trước khi chúng trở thành sự cố production.
