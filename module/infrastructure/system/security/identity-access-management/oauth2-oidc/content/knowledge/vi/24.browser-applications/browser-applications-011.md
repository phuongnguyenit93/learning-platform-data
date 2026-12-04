# Giới hạn tin cậy giữa trình duyệt, BFF và API

Trong ứng dụng web dùng OAuth 2.0/OpenID Connect (OIDC), trình duyệt, Backend for Frontend (BFF) và resource server/API là các thành phần nằm ở những ranh giới tin cậy khác nhau. Trình duyệt hiển thị giao diện và gửi request theo hành động của người dùng, BFF quản lý phiên và có thể giữ OAuth token ở phía server, còn API bảo vệ dữ liệu và thực thi quyền trên tài nguyên. Mỗi thành phần phải xác minh dữ liệu đến từ thành phần trước theo một hợp đồng rõ ràng.

**Không được xem trình duyệt là một môi trường đáng tin chỉ vì ứng dụng được tải từ domain chính thức.** Người dùng kiểm soát thiết bị và có thể sửa request, chạy JavaScript trong DevTools, cài extension, dùng proxy hoặc tự gọi API. Cookie, header, hidden field, tham số URL và dữ liệu trong JavaScript đều có thể bị quan sát hoặc thay đổi. BFF có thể bảo vệ OAuth token khỏi JavaScript bằng cách giữ token server-side, nhưng BFF vẫn phải kiểm tra mọi request từ browser; API vẫn phải xác minh token và authorization của riêng nó.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này làm rõ trust boundary giữa browser, BFF và API trong kiến trúc SPA/BFF. Module bao quát OAuth 2.0 cho ủy quyền và OIDC cho xác thực, bao gồm token, phiên, scope, consent và phòng vệ cho web, mobile, dịch vụ. Nội dung dưới đây là nguyên tắc security chung, không phụ thuộc Java, Spring hay Spring Security.

## 1. Ba vùng tin cậy trong ứng dụng trình duyệt

Một kiến trúc BFF thường có ba vùng chính:

1. **Browser:** môi trường phía người dùng, chạy HTML/CSS/JavaScript và lưu cookie phiên. Browser có thể thực hiện request hợp lệ nhưng không phải nơi có thể tin cậy để xác nhận vai trò, tenant hoặc quyền truy cập.
2. **BFF:** backend dành riêng cho giao diện. BFF nhận cookie phiên, xác minh session, kiểm tra CSRF, áp dụng authorization cho chức năng và giữ access token/refresh token ở server-side.
3. **API/resource server:** dịch vụ sở hữu dữ liệu hoặc hành động nghiệp vụ. API xác minh access token dành cho chính API, kiểm tra scope và policy trên tài nguyên cụ thể trước khi trả dữ liệu hoặc thay đổi trạng thái.

```mermaid
flowchart LR
    subgraph BrowserZone[Trình duyệt - vùng không tin cậy]
        UI[SPA / HTML / JavaScript]
        SC[Session cookie opaque]
    end
    subgraph AppZone[BFF - vùng ứng dụng được bảo vệ]
        BFF[Session validation\nCSRF / authorization\nToken store]
        TOK[(Access / refresh token\nserver-side only)]
    end
    subgraph DataZone[API - vùng tài nguyên]
        API[Token validation\nAudience / scope\nObject authorization]
        DB[(Dữ liệu nghiệp vụ)]
    end
    UI -->|HTTPS + cookie| BFF
    BFF --> TOK
    BFF -->|HTTPS + access token đúng audience| API
    API --> DB
    API -->|Response đã được phép| BFF
    BFF -->|Response phù hợp session| UI
```

Sơ đồ mô tả ranh giới logic. Trong triển khai thực tế, BFF và API có thể nằm trong cùng cloud/VPC hoặc qua nhiều network segment. Cùng mạng riêng không làm chúng tự động tin cậy nhau; mỗi hop vẫn cần xác thực peer, bảo vệ kênh truyền và kiểm tra quyền.

## 2. Trình duyệt là public environment

Browser là môi trường thực thi do người dùng kiểm soát. Ngay cả khi HTML/JavaScript được phát hành bởi tổ chức, sau khi tải xuống, mã chạy trên thiết bị mà tổ chức không kiểm soát hoàn toàn.

Các dữ liệu browser có thể bị người dùng hoặc mã độc thay đổi gồm:

- Query parameter, path, fragment và form field.
- JSON body, HTTP method và request header.
- Hidden input, thuộc tính DOM và trạng thái UI.
- Giá trị trong `localStorage`, `sessionStorage`, IndexedDB và memory runtime.
- Các giá trị được SPA tính toán như `userId`, `tenantId`, `role`, `isAdmin` hoặc `canEdit`.
- Thông tin do extension, service worker hoặc script bên thứ ba tác động.

Vì vậy, giao diện chỉ giúp người dùng thao tác thuận tiện. Việc ẩn nút “Xóa”, disable nút “Quản trị” hoặc không render một menu không phải authorization control. Kẻ tấn công có thể gọi endpoint trực tiếp mà không cần giao diện.

### Không tin dữ liệu chỉ vì nó đến từ origin của ứng dụng

Same-origin policy hạn chế cách JavaScript của origin này đọc dữ liệu origin khác. Nó không chứng minh request cùng origin là hợp lệ hoặc do người dùng có quyền tạo ra. XSS, extension, malware hoặc chính người dùng có thể tạo request cùng origin với cookie phiên hợp lệ.

API và BFF phải kiểm tra session/token, quyền và dữ liệu đầu vào ở server-side. Không dùng `Origin`, `Referer`, `User-Agent` hoặc IP đơn lẻ làm bằng chứng danh tính.

## 3. BFF là ranh giới kiểm soát phiên, không phải nguồn quyền vô hạn

BFF thường là confidential OAuth client và có thể giữ access token/refresh token ở phía server. Browser chỉ nhận một session cookie opaque. Khi request đến, BFF tra cứu session, lấy token phù hợp và gọi downstream API.

BFF cần xác minh:

- Cookie phiên có hợp lệ, chưa hết hạn và chưa bị thu hồi không.
- Session có gắn với đúng user, issuer, tenant và client context không.
- Request có vượt qua CSRF/origin checks khi dùng cookie không.
- Người dùng có được phép thực hiện chức năng này không.
- Resource, tenant và object ID có thuộc phạm vi người dùng không.
- BFF có được phép gọi API đích với scope/resource cần thiết không.
- Request có tuân thủ schema, giới hạn kích thước và quy tắc nghiệp vụ không.

BFF không được dùng credential rộng của nó để thực hiện bất kỳ hành động nào mà browser yêu cầu. Nếu BFF có quyền `documents.admin`, điều đó chỉ mô tả quyền workload; nó không chứng minh người dùng đang có quyền quản trị tài liệu.

## 4. API là ranh giới bảo vệ tài nguyên cuối cùng

API không nên mặc định rằng BFF đã kiểm tra mọi thứ. API có thể được gọi từ nhiều nguồn: BFF khác, mobile app, service-to-service, API gateway, job nền hoặc một client bị xâm nhập. Vì vậy API phải tự xác minh credential và áp dụng authorization theo policy của dữ liệu mà nó sở hữu.

Với access token JWT, API thường kiểm tra:

- Chữ ký bằng khóa của issuer tin cậy và thuật toán nằm trong allowlist.
- `iss` đúng authorization server đã cấu hình.
- `aud` chứa định danh API hiện tại.
- `exp`, `nbf` và các claim thời gian theo profile.
- Token type/profile phù hợp, không nhận ID token thay access token.
- Scope/permission đủ cho endpoint và hành động.
- Client/actor identity và sender constraint nếu được dùng.
- Subject, tenant, object ownership và trạng thái tài nguyên theo policy.

Nếu access token là opaque, API có thể dùng introspection hoặc cơ chế xác minh được AS công bố. API không được chấp nhận token chỉ vì request đến từ địa chỉ IP nội bộ hoặc header nói rằng BFF đã xác thực.

### Xác thực token không đồng nghĩa với authorization object-level

Token có `documents.read` có thể cho phép gọi nhóm API đọc tài liệu, nhưng không nhất thiết cho phép đọc mọi tài liệu. API cần kiểm tra Alice có quyền đọc `doc-77`, tài liệu có thuộc tenant phù hợp không và có bị khóa/chia sẻ giới hạn không.

Authorization thường cần ít nhất hai lớp:

- **API-level:** token có audience và scope phù hợp với endpoint.
- **Object-level:** subject/actor có quyền trên object, tenant và hành động cụ thể không.

## 5. Browser chỉ nên giữ session cookie trong mô hình BFF

Session cookie của BFF nên chứa một định danh phiên ngẫu nhiên, khó đoán và không mang claim quyền có thể được browser tự diễn giải. BFF tra cứu dữ liệu session ở server-side store.

Ví dụ:

```http
Set-Cookie: __Host-app_session=OPAQUE_RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Các thuộc tính quan trọng:

| Thuộc tính | Vai trò |
|---|---|
| `Secure` | Chỉ gửi cookie qua HTTPS |
| `HttpOnly` | JavaScript không đọc trực tiếp cookie |
| `SameSite` | Hạn chế một số request cross-site tự động mang cookie |
| `Path=/` | Cookie có phạm vi đường dẫn ứng dụng phù hợp với prefix `__Host-` |
| Không có `Domain` | Giữ cookie host-only; prefix `__Host-` yêu cầu không khai báo Domain |
| `Max-Age`/`Expires` | Giới hạn thời gian lưu cookie tại browser |

Cookie không nên chứa access token hoặc refresh token chỉ vì có `HttpOnly`. `HttpOnly` ngăn JavaScript đọc cookie nhưng browser vẫn tự gửi cookie; nếu endpoint thiếu CSRF protection, attacker có thể lợi dụng browser để thực hiện hành động.

### Session lifecycle

- Sinh session ID mới sau khi xác thực thành công; không giữ session ID do browser tự chọn trước đăng nhập.
- Xoay session ID sau login, step-up hoặc thay đổi quyền quan trọng theo policy.
- Áp dụng idle timeout và absolute timeout.
- Thu hồi session phía server khi logout, account disable hoặc phát hiện compromise.
- Xóa cookie phía browser với cùng thuộc tính name/path/domain phù hợp khi logout.
- Không coi việc xóa cookie ở browser là bằng chứng session server-side đã bị thu hồi.

## 6. Cookie tự động được gửi: cần bảo vệ CSRF

Trong mô hình BFF, browser tự đính kèm session cookie vào request phù hợp. Một trang độc hại có thể khiến browser gửi request đến BFF trong khi người dùng đang có phiên đăng nhập. Đây là cơ sở của Cross-Site Request Forgery (CSRF).

Các lớp phòng vệ nên kết hợp:

- Synchronizer CSRF token gắn với session và gửi trong custom header hoặc field được kiểm tra.
- Kiểm tra `Origin` theo allowlist origin chính xác cho request thay đổi trạng thái.
- Có thể kiểm tra `Referer` như lớp bổ sung khi phù hợp.
- Đặt `SameSite=Lax` hoặc `Strict` theo nhu cầu; `SameSite=None` cần đánh giá kỹ và đi cùng `Secure`.
- Không dùng GET cho hành động thay đổi dữ liệu.
- Kiểm tra content type và custom header theo hợp đồng endpoint.
- Không cho CORS credentialed request từ origin tùy ý.

`SameSite` không thay thế hoàn toàn CSRF token. Một số luồng cross-site hợp lệ, browser behavior và cấu hình subdomain có thể làm giả định khác nhau. Endpoint thay đổi trạng thái cần có kiểm tra CSRF phù hợp với kiến trúc.

## 7. XSS vẫn có thể điều khiển phiên BFF

`HttpOnly` giúp ngăn script đọc trực tiếp session cookie, nhưng XSS cùng origin vẫn có thể gửi request đến BFF bằng cookie mà browser tự gắn. Nếu response được phép đọc bởi script đó, attacker có thể lấy dữ liệu trả về hoặc thực hiện hành động theo quyền phiên.

Do đó BFF giảm rủi ro đánh cắp OAuth token thô khỏi browser nhưng không loại bỏ XSS. Cần:

- Encode output theo ngữ cảnh và tránh DOM sink nguy hiểm.
- Hạn chế `innerHTML` với dữ liệu không tin cậy.
- Dùng Content Security Policy chặt, ưu tiên nonce/hash.
- Cân nhắc Trusted Types khi browser hỗ trợ.
- Giảm script bên thứ ba, tag manager và dependency không cần thiết.
- Cập nhật dependency và kiểm soát nguồn script.
- Giới hạn scope, audience và token lifetime để giảm tác động.
- Có thể yêu cầu step-up/re-authentication cho thao tác đặc biệt nhạy cảm.

Không tuyên bố ứng dụng đã an toàn trước XSS chỉ vì cookie có `HttpOnly`.

## 8. CORS không phải trust boundary hoặc authorization

Cross-Origin Resource Sharing (CORS) là cơ chế browser quyết định JavaScript từ origin nào được phép đọc response cross-origin. CORS không ngăn mọi client ngoài browser gọi API, không xác thực người dùng và không kiểm tra quyền truy cập tài nguyên.

Với SPA trực tiếp gọi API, API có thể cấu hình:

- Allowlist origin chính xác, không phản chiếu tùy ý `Origin`.
- Allowlist HTTP methods và request headers tối thiểu.
- Chỉ bật credentials khi thật sự cần cookie.
- Không kết hợp `Access-Control-Allow-Credentials: true` với wildcard origin `*`.
- Xử lý preflight `OPTIONS` đúng.
- Không dùng CORS thay cho access token validation hoặc authorization.

Với BFF cùng origin, browser-to-BFF thường không cần CORS. Tuy nhiên BFF-to-API là kết nối server-to-server; CORS không áp dụng như một biện pháp xác thực cho hop này. BFF và API vẫn cần TLS, xác thực service và token đúng audience.

## 9. Không tin header identity do browser gửi

Browser có thể tự đặt hoặc sửa các header như:

```http
X-User-Id: alice-123
X-Role: administrator
X-Tenant-Id: tenant-42
X-Authenticated: true
```

Các header này chỉ là dữ liệu request. Nếu BFF hoặc API tin chúng mà không xác minh nguồn, người dùng có thể giả mạo subject, role hoặc tenant.

Quy tắc tại trust boundary:

1. Loại bỏ header identity/authorization nhạy cảm do browser gửi đến BFF.
2. Tạo subject và tenant context từ session server-side đã xác minh hoặc access token hợp lệ.
3. Khi BFF gọi API, gửi access token có audience đúng API; API xác minh token độc lập.
4. Nếu dùng header nội bộ đã được BFF tạo, API chỉ tin khi request đến từ peer được xác thực và header được bảo vệ tính toàn vẹn; vẫn ưu tiên token/claim có chữ ký theo hợp đồng.
5. Không tin IP nội bộ đơn lẻ hoặc một header `X-Forwarded-*` không được proxy tin cậy chuẩn hóa.

Nếu cần truyền actor context, hãy dùng token exchange/delegation hoặc một assertion nội bộ có issuer, audience, thời hạn, chữ ký và chống replay được định nghĩa rõ. Không tự phát minh một header quyền rồi để downstream coi là danh tính.

## 10. BFF không được trở thành proxy mở

Một endpoint BFF kiểu `/proxy?url=https://...` có thể biến BFF thành **confused deputy** hoặc SSRF proxy. Browser có thể khiến backend dùng credential của nó gọi host hoặc API ngoài dự kiến.

BFF nên cung cấp endpoint nghiệp vụ cụ thể, chẳng hạn `/api/orders` hoặc `/api/profile`, thay vì cho browser tự chỉ định URL đích. Cần:

- Allowlist downstream host/resource và route.
- Allowlist method; không chuyển tiếp mọi method tùy ý.
- Kiểm tra path parameter, query, body và schema.
- Không chuyển tiếp header `Authorization`, `Cookie` hoặc header nội bộ do browser tự gửi.
- Không tự động theo redirect đến host không tin cậy.
- Chặn truy cập loopback, link-local, cloud metadata endpoint và mạng quản trị nếu không phải đích hợp lệ.
- Giới hạn timeout, kích thước request/response, concurrency và rate.
- Chọn access token có audience/scope đúng API; không dùng token của API A gọi API B.
- Kiểm tra quyền subject trên object trước khi gọi downstream.

Nếu cần gọi API khác thay mặt người dùng, dùng token exchange/delegation theo policy hoặc một cơ chế service identity được giới hạn. Không sửa `aud` trong JWT hoặc chuyển tiếp bearer token không dành cho downstream.

## 11. Token flow giữa BFF và API

Trong mô hình BFF, browser không cần nhận OAuth access token. BFF giữ token ở server-side, gọi API qua TLS và gửi access token trong Authorization header.

```mermaid
sequenceDiagram
    participant Br as Browser
    participant B as BFF
    participant AS as Authorization Server
    participant API as Resource Server
    Br->>B: Request + session cookie
    B->>B: Validate session, CSRF, user policy
    B->>AS: Refresh/exchange nếu cần token phù hợp
    AS-->>B: Access token audience API
    B->>API: HTTPS request + Bearer access token
    API->>API: Verify signature/issuer/audience/expiry/scope
    API->>API: Check subject, tenant and object policy
    API-->>B: Response được phép
    B-->>Br: Response đã lọc theo chức năng
```

BFF phải chọn token dựa trên API đích. Token có `aud` là BFF hoặc API khác không được chuyển đến API hiện tại. API phải từ chối audience mismatch ngay cả khi token được ký bởi cùng authorization server.

### Access token và ID token có vai trò khác nhau

- ID token dành cho OIDC client để xác minh sự kiện xác thực và subject.
- Access token dành cho resource server để truy cập API.
- Session cookie dành cho browser để nhận diện phiên tại BFF.

Không dùng ID token làm bearer token cho API. Không dùng session cookie làm access token. Không trả refresh token xuống browser trong mô hình BFF.

## 12. Subject, actor và quyền của workload

Khi BFF gọi API thay mặt người dùng, cần phân biệt:

- **Subject:** người dùng mà hành động đang được thực hiện thay mặt, ví dụ Alice.
- **Actor:** BFF hoặc service thực sự gửi request đến API.
- **Client:** OAuth client đã xin token.
- **Audience/resource:** API được phép nhận token.

Service credential của BFF chứng minh BFF là ai; nó không tự chứng minh Alice có quyền trên tài liệu cụ thể. Nếu downstream cần subject và actor, dùng delegated token/token exchange hoặc profile token đã thống nhất. API phải xác minh issuer, audience, actor/subject claims và policy trước khi tin.

Quyền hiệu lực cần bị giới hạn bởi quyền của subject, quyền delegation của actor, scope được cấp, audience và policy tài nguyên. Không để BFF dùng quyền quản trị rộng của nó để mở rộng quyền của browser user.

## 13. API phải kiểm tra quyền trên từng tài nguyên

Giả sử BFF nhận request:

```http
GET /api/documents/doc-77 HTTP/1.1
Cookie: __Host-app_session=OPAQUE_SESSION_ID
```

BFF tra cứu session và biết subject là Alice. Tuy nhiên, BFF vẫn phải kiểm tra Alice có quyền đọc `doc-77` hay không. Sau đó BFF gọi API với token dành cho API tài liệu.

API tài liệu không nên chỉ kiểm tra `documents.read`. Nó còn cần kiểm tra:

- Subject/actor có được phép truy cập document ID này không.
- Document thuộc tenant nào và subject có quan hệ với tenant đó không.
- Document có trạng thái cho phép đọc không.
- Có điều kiện chia sẻ, phân loại dữ liệu hoặc chính sách thời gian không.
- Request có truy cập object ID ngoài phạm vi của người dùng không.

Đây là lớp phòng vệ trước IDOR/BOLA (Insecure Direct Object Reference/Broken Object Level Authorization). Không dựa vào việc browser chỉ hiển thị ID hợp lệ hoặc BFF đã ẩn link đến object.

## 14. Reverse proxy và API gateway

Trong triển khai thực tế, browser có thể đi qua CDN/WAF/load balancer/reverse proxy trước khi đến BFF; BFF có thể đi qua API gateway trước khi đến resource server. Các proxy này tạo thêm trust boundary.

Quy tắc:

- Chỉ tin `X-Forwarded-For`, `X-Forwarded-Host`, `Forwarded` hoặc scheme header từ proxy đã được cấu hình và xác thực.
- Proxy ngoài cùng phải xóa các header forward do client tự gửi rồi tạo lại giá trị đáng tin.
- BFF phải xác định external origin từ cấu hình/proxy tin cậy, không dùng Host header tùy ý để tạo redirect URI hoặc absolute URL.
- Bảo vệ kết nối proxy-to-BFF và BFF-to-API bằng TLS; cân nhắc mTLS cho service-to-service.
- Gateway không được tự sửa JWT hoặc `aud`; nếu cần token downstream, dùng token exchange.
- Nếu gateway chèn identity header, downstream phải xác minh gateway là peer được phép và header không thể bị client giả mạo.
- Không để endpoint nội bộ hoặc health/debug route lộ ra Internet ngoài chủ đích.

Network segmentation giảm bề mặt truy cập nhưng không thay thế xác thực và authorization ở từng service.

## 15. Browser cache, response và dữ liệu nhạy cảm

Ngay cả khi token không xuống browser, dữ liệu API trả về có thể được lưu trong browser cache, service worker cache, memory state, IndexedDB, browser history hoặc công cụ debug. Cần phân loại dữ liệu và đặt cache policy phù hợp.

- Với response chứa dữ liệu nhạy cảm theo phiên, cân nhắc `Cache-Control: no-store` hoặc policy cache phù hợp với nghiệp vụ.
- Không cache response cá nhân dùng chung giữa user hoặc tenant.
- Service worker chỉ cache route/data công khai hoặc dữ liệu có policy offline rõ ràng.
- Khi logout, xóa state/cache nhạy cảm theo thiết kế; không chỉ đổi giao diện sang màn hình login.
- Không đưa access token, refresh token, session ID hoặc claim nhạy cảm vào URL.
- Tránh ghi response cá nhân vào analytics, client error report hoặc log browser.
- BFF nên lọc response chỉ trả trường dữ liệu mà giao diện cần.

`no-store` không xóa dữ liệu mà ứng dụng đã cố ý lưu trong IndexedDB hoặc state; client cần quy trình xóa phù hợp. Nếu hỗ trợ offline, phải xác định dữ liệu nào được lưu, mã hóa/khóa thiết bị ra sao và cách thu hồi quyền khi thiết bị mất.

## 16. Logout và thu hồi ở từng ranh giới

Logout cần xử lý đúng phiên và token ở từng vùng:

| Thành phần | Hành động khi logout |
|---|---|
| Browser | Xóa UI state, dữ liệu nhạy cảm cục bộ và session cookie |
| BFF | Thu hồi session server-side, xóa token khỏi session store và revoke refresh token theo policy |
| Authorization Server/OP | Có thể kết thúc phiên OP hoặc xử lý token revocation theo endpoint/profile hỗ trợ |
| Resource Server | Có thể nhận biết access token bị thu hồi qua introspection, denylist hoặc trạng thái; JWT tự chứa có thể còn hiệu lực đến `exp` |

Xóa cookie browser mà không thu hồi session ở BFF có thể để phiên bị đánh cắp tiếp tục hoạt động. Thu hồi refresh token không luôn vô hiệu hóa ngay access token JWT đã phát hành. Cần đặt access token lifetime, introspection/cache và quy trình logout phù hợp với mức rủi ro.

## 17. Trust boundary trong kiến trúc SPA trực tiếp

Nếu SPA gọi API trực tiếp, browser giữ access token trong runtime và gửi `Authorization: Bearer` đến API. Mô hình này không có BFF làm nơi giữ token, nên token xuất hiện trong môi trường JavaScript và có thể bị XSS lấy hoặc sử dụng.

Các yêu cầu chính:

- SPA là public client; dùng Authorization Code + PKCE, không có client secret.
- Giữ access token trong memory khi phù hợp; hạn chế token tồn tại lâu trong storage.
- Không lưu refresh token dài hạn trong `localStorage` nếu có lựa chọn kiến trúc an toàn hơn.
- API xác minh token, audience, scope và object-level authorization.
- CORS allowlist chính xác chỉ điều khiển browser đọc response, không thay thế API authorization.
- Bảo vệ XSS bằng output encoding, CSP, dependency hygiene và giảm script bên thứ ba.
- Token phải dành cho đúng API; không dùng ID token hoặc token của API khác.

SPA trực tiếp giảm backend infrastructure nhưng làm browser trở thành nơi xử lý bearer token. Cần chọn mô hình dựa trên threat model, loại dữ liệu và năng lực bảo vệ browser.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tin `role` hoặc `tenantId` do JavaScript gửi | Người dùng sửa request để giả mạo quyền | Lấy context từ session/token đã xác minh và kiểm tra policy server-side |
| Chỉ ẩn nút trên UI | Endpoint vẫn có thể bị gọi trực tiếp | Authorization tại BFF và API |
| Tin cookie `HttpOnly` loại bỏ CSRF | Browser vẫn tự gửi cookie trong request | CSRF token, Origin validation và SameSite |
| Tin `HttpOnly` loại bỏ XSS | XSS vẫn thao tác phiên và đọc response | CSP, output encoding, dependency controls |
| Dùng CORS như authentication | Client ngoài browser vẫn gọi API | Xác minh token và authorization ở API |
| API tin BFF đã kiểm tra hết | Lỗi BFF hoặc đường gọi khác làm lộ dữ liệu | API tự xác minh token và object policy |
| Chuyển tiếp token có audience sai | API nhận token không dành cho mình | Token exchange hoặc token riêng theo resource |
| Chuyển tiếp `X-User`/`X-Role` từ browser | Giả mạo subject/role | Strip header tại trust boundary, dùng context đã xác minh |
| BFF proxy URL tùy ý | SSRF, confused deputy và token leakage | Downstream allowlist và endpoint nghiệp vụ cố định |
| Tin IP nội bộ là đủ | Workload khác hoặc attacker trong mạng có thể giả mạo | TLS/mTLS, token validation và service authorization |
| Dùng service token rộng thay quyền user | Người dùng hưởng quyền vượt phạm vi | Delegation/token exchange và downscoping |
| Không kiểm tra object-level permission | BOLA/IDOR | Kiểm tra ownership, tenant, ACL và trạng thái object |
| Xóa cookie nhưng giữ server session | Session bị đánh cắp vẫn dùng được | Thu hồi session server-side khi logout |
| Cache dữ liệu cá nhân dùng chung | Rò rỉ dữ liệu giữa user/tenant | Cache key theo principal hoặc không cache dữ liệu nhạy cảm |

## 19. Checklist cho Browser, BFF và API

### Browser

- Browser chỉ giữ session cookie opaque trong mô hình BFF, không giữ OAuth token không cần thiết?
- Không có client secret, private key hoặc credential server-side trong bundle?
- Mọi dữ liệu UI, hidden field, query và header đều được xem là input không tin cậy?
- XSS được giảm thiểu bằng encoding, CSP, dependency hygiene và kiểm soát script?
- CSRF được xử lý khi browser dùng cookie tự động gửi?
- Dữ liệu nhạy cảm không bị lưu/cache ngoài policy?

### BFF

- Session được xác minh server-side, có idle/absolute timeout và rotation?
- Cookie có `Secure`, `HttpOnly`, `SameSite` và phạm vi host/path phù hợp?
- Header identity do browser gửi bị loại bỏ hoặc ghi đè?
- BFF kiểm tra CSRF, Origin và authorization trước khi gọi downstream?
- OAuth token được giữ server-side, không gửi đến JavaScript?
- Route/downstream host/method được allowlist, không có proxy URL tùy ý?
- Token được chọn đúng audience/scope cho API đích?
- Session và token được thu hồi theo policy khi logout hoặc compromise?

### API/resource server

- API xác minh issuer, chữ ký/trạng thái, audience, token type và thời hạn?
- API không nhận ID token hoặc access token dành cho resource khác?
- Scope đủ cho endpoint và action?
- Object-level authorization, tenant và ownership được kiểm tra?
- Subject/actor được diễn giải theo token profile đáng tin cậy?
- API không tin header identity hoặc network location đơn lẻ?
- Có audit subject, actor, client, resource và kết quả mà không ghi token thô?

### Hệ thống và proxy

- TLS được dùng trên browser-to-BFF và BFF-to-API?
- Forwarded headers chỉ được tin từ proxy đã cấu hình và được chuẩn hóa?
- API gateway không sửa token/audience và có cơ chế token exchange nếu cần?
- CORS allowlist chính xác và không dùng wildcard với credentials?
- Cache/session store được phân tách theo user/tenant và bảo vệ quyền truy cập?
- Có kiểm thử XSS, CSRF, header spoofing, audience mismatch, BOLA, SSRF và logout/revocation?

## 20. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** authorization framework, client, access token và scope.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** ràng buộc authorization code với client khởi tạo giao dịch.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** bảo vệ client, redirect, token và refresh token.
- **Bearer Token Usage – RFC 6750:** cách gửi bearer token và xử lý lỗi resource access.
- **Resource Indicators for OAuth 2.0 – RFC 8707:** ràng buộc access token với resource server.
- **OAuth 2.0 Token Exchange – RFC 8693:** delegation, subject token, actor token và token dành cho downstream.
- **OWASP Cross-Site Scripting Prevention Cheat Sheet:** phòng chống XSS.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** phòng chống CSRF.
- **OWASP API Security Top 10:** rủi ro authorization ở cấp object, function và resource.

Trust boundary giữa browser, BFF và API cần được thể hiện bằng kiểm tra độc lập tại từng hop. Browser là môi trường không tin cậy; BFF xác minh session, CSRF và quyền của người dùng trước khi gọi downstream; API xác minh access token dành cho chính nó và kiểm tra scope cùng quyền trên tài nguyên. Cookie, CORS, network nội bộ hay việc BFF đã xác thực request đều không thay thế được authorization ở resource server.
