# Đánh giá nhúng panel và chia sẻ ra ngoài theo mô hình xác thực

## 1. Tình huống: một biểu đồ cần xuất hiện trên cổng thông tin khách hàng

Một nhóm vận hành dùng Grafana để theo dõi hệ thống thanh toán. Dashboard nội bộ có tỷ lệ lỗi 5xx, p95 latency từ Prometheus, logs qua Loki và traces qua Tempo. Đội sản phẩm đề nghị đưa một panel “Tình trạng thanh toán” lên cổng hỗ trợ đối tác, còn nhóm bảo mật yêu cầu người của đối tác A không được thấy dữ liệu của đối tác B.

Có ít nhất bốn cách dễ bị nhầm:

- Gửi **link tới panel** trong Grafana.
- Nhúng **iframe** của panel vào một trang web khác.
- Tạo **externally shared dashboard** có URL dùng bên ngoài.
- Xuất **snapshot/ảnh/báo cáo** và gửi cho người xem.

Mỗi cách có quan hệ khác nhau với đăng nhập, quyền xem dashboard, quyền truy vấn data source, tính cập nhật của dữ liệu và phạm vi người nhận. Việc một URL hiển thị được trong trình duyệt của quản trị viên **không chứng minh** người nhận bên ngoài xem đúng, cũng không chứng minh dữ liệu được giới hạn an toàn.

Bài thuộc chương **Chia sẻ và phân quyền**, trong module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**: thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Người học sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống và phải bảo vệ dữ liệu khi chia sẻ.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **authentication**, **authorization**, phiên đăng nhập, link chia sẻ và iframe.
2. Chọn giữa link nội bộ, iframe có xác thực, externally shared dashboard, snapshot và ảnh/báo cáo theo nhóm người xem.
3. Kiểm tra điều kiện hỗ trợ panel embedding của **Grafana OSS/Enterprise** và giới hạn **Grafana Cloud**.
4. Giải thích vai trò của `allow_embedding`, `X-Frame-Options`, `Content-Security-Policy` và cookie `SameSite`.
5. Mô tả cách tích hợp SSO/JWT hoặc auth proxy có kiểm soát mà không lộ credentials.
6. Đánh giá lợi ích và rủi ro của anonymous access và anyone-with-link.
7. Biết giới hạn externally shared dashboards với **variables, Tempo, library panels, exemplars, annotations** và data source plugins.
8. Kiểm tra quyền theo dashboard/folder, data source, backend và tenant.
9. Thử các tình huống logged-out, Viewer, khác tenant, hết phiên, rút quyền và sai cấu hình cookie.
10. Xây checklist phê duyệt chia sẻ/nhúng với người chịu trách nhiệm, giám sát lưu lượng và phương án thu hồi.

> **Nguyên tắc nền tảng:** Chọn mô hình **ai được xem dữ liệu nào, trong bao lâu và được thu hồi thế nào** trước khi quyết định dùng iframe, link hay snapshot. URL dài, khó đoán, short link hoặc iframe chỉ là phương tiện hiển thị; không tự biến thành lớp phân quyền.

## 2. Bốn khái niệm thường bị nhầm lẫn

| Khái niệm | Chức năng | Ví dụ | Không giải quyết |
| --- | --- | --- | --- |
| **Authentication** (xác thực) | Biết người xem là ai | Login Grafana, OAuth/OIDC, SAML, proxy/JWT | Chưa quyết định người đó được đọc gì |
| **Authorization** (phân quyền) | Cho phép một hành động trên tài nguyên | Quyền xem folder/dashboard và query data source | Không tự tạo phiên đăng nhập |
| **Embedding** (nhúng) | Đặt giao diện Grafana trong trang khác | HTML `iframe` trỏ panel | Không bỏ qua authentication/authorization |
| **Sharing/publication** (chia sẻ/công bố) | Cấp một cơ chế truy cập khác | Internal link, external link, snapshot | Không mặc nhiên cùng mức bảo mật |

### 2.1. Authentication thành công không có nghĩa có quyền

Một nhân viên có thể đăng nhập SSO Grafana thành công nhưng không có quyền đọc dashboard `Payments / Production`. Khi iframe tải trang đó, kết quả đúng là từ chối quyền, không phải tự động hiển thị vì người dùng đã đăng nhập.

### 2.2. Khác biệt giữa link và dữ liệu

Một link chỉ chứa địa chỉ tới một tài nguyên **đang được kiểm soát bằng quyền**. Ngược lại, một link **externally shared – Anyone with the link** cho phép truy cập nội dung theo cơ chế chia sẻ bên ngoài dù người nhận không có tài khoản trong Grafana organization. Hãy đánh giá link đó như một tài sản có thể bị chuyển tiếp.

### 2.3. Iframe không phải biên giới an ninh

Iframe giúp trang portal nhúng giao diện từ một origin khác, nhưng trang chứa iframe không có nghĩa kiểm soát được Grafana backend. **Backend phải tự xác thực và phân quyền mỗi yêu cầu**, còn việc nhúng phải qua kiểm soát trình duyệt và proxy.

## 3. Ma trận quyết định nhanh theo nhóm người xem

| Đối tượng/mục tiêu | Cơ chế nên đánh giá trước | Yêu cầu chính | Lưu ý |
| --- | --- | --- | --- |
| Đồng nghiệp đã có Grafana account | **Share internally** | Đăng nhập + quyền dashboard/data source | Link không cấp thêm quyền |
| Nhân viên muốn xem panel trong portal nội bộ | **Iframe có xác thực** trên self-managed Grafana | Embed được phép, session/SSO, ACL | Browser cookies/CSP dễ cản |
| Khách hàng xem trạng thái tổng hợp công khai | **Externally shared dashboard** hoặc trang status chuyên dụng | Dữ liệu đã được phép công khai | Không cần Grafana org login khi anyone-with-link |
| Đối tác được định danh cần giới hạn người nhận | **Specific people** nếu feature/plan hỗ trợ, hoặc portal có auth riêng | Identity, revoke, data isolation | Email sharing đang private preview theo tài liệu |
| Gửi hiện trạng tại một thời điểm | **Snapshot/PNG/PDF** | Review nội dung trước xuất bản | Bản đã gửi có thể được sao chép |
| Dashboard có trace waterfall/Tempo và variables động | **Link nội bộ có đăng nhập** hoặc ứng dụng chuyên dụng | Giữ năng lực Explore/Tempo/variables | External share không hỗ trợ đủ các phần này |
| Cần nhúng Grafana Cloud panel bằng iframe | **Không coi là tính năng hỗ trợ** | Chọn link/external dashboard hoặc giải pháp riêng | Grafana Cloud không hỗ trợ panel embedding |
| Dữ liệu theo tenant, PII hoặc bí mật | **Không public**; xem portal authenticated + backend isolation | Chứng minh tenant boundary | Filter trong URL không phải ACL |

Ma trận là phương pháp chọn hướng đi, không thay đánh giá bảo mật và khả năng thực tế của bản Grafana đang triển khai.

## 4. Luồng quyết định từ nhu cầu tới cơ chế

```mermaid
flowchart TD
    A["Ai cần xem?"] --> B{"Có thể đăng nhập Grafana/SSO?"}
    B -->|Có| C{"Chỉ cần mở đường dẫn?"}
    C -->|Có| D["Share internally + ACL"]
    C -->|Không, cần portal| E{"Self-managed Grafana và cho phép iframe?"}
    E -->|Có| F["Iframe có phiên/SSO + RBAC + test browser"]
    E -->|Không| G["Link mở ngoài portal hoặc render/report"]
    B -->|Không| H{"Dữ liệu có được công khai?"}
    H -->|Không| I["Thiết kế auth riêng / specific people nếu khả dụng"]
    H -->|Có| J{"Cần cập nhật live?"}
    J -->|Có| K["Externally shared dashboard / status view"]
    J -->|Không| L["Snapshot / image / PDF"]
```

Điểm then chốt: **“không đăng nhập được” không phải lý do để tự bật anonymous access**. Nếu dữ liệu không được phép công khai, cần giải pháp xác thực và phân quyền thực sự.

## 5. Chia sẻ link nội bộ: mặc định phù hợp khi có tài khoản

Theo giao diện Grafana hiện hành:

1. Mở dashboard và lưu thay đổi.
2. Chọn **Share → Share internally**.
3. Chọn Lock time range nếu muốn link chỉ tới khoảng cố định; có thể chọn theme hoặc shortened link.
4. Copy link cho người đã có quyền truy cập.
5. Với riêng panel, mở panel actions → **Share link** rồi copy link của panel.

**Điều quan trọng:** Người nhận **vẫn cần quyền Viewer/read tương ứng**. Shortened link chỉ giúp URL ngắn hơn, không phải mật khẩu.

### 5.1. Time range là phần ý nghĩa của dữ liệu

Một link với `from=now-1h` thay đổi theo thời điểm mở; một link với timestamps tuyệt đối tái hiện khoảng điều tra cũ. Tùy tình huống:

- Theo dõi hoạt động: relative range có thể hợp lý.
- Báo cáo hậu kiểm sự cố: absolute range có thể cần thiết.
- Chia sẻ số liệu có giới hạn: cẩn trọng với khả năng tự đổi time range của người xem.

### 5.2. Variables không phải quyền truy cập

URL có thể mang tham số `var-service=checkout` hoặc `var-environment=prod` để chọn dữ liệu, nhưng việc người xem sửa tham số không được làm lộ dữ liệu ngoài phạm vi được phép. Chặn dữ liệu nhạy cảm ở tầng backend/data source/tenant, không dựa vào variable mặc định.

### 5.3. Kiểm thử link trong phiên không có quyền

Đừng chỉ click link khi đang đăng nhập Admin. Thử tài khoản Viewer đúng scope và tài khoản không có quyền. Trường hợp thứ hai phải được chặn dù có URL chính xác.

## 6. Nhúng panel bằng iframe: hỗ trợ ở đâu?

Grafana docs mô tả **Share embed** để đặt một panel vào trang khác bằng `iframe`. Điều kiện cơ bản:

- Người xem đã đăng nhập Grafana **hoặc** instance self-managed có anonymous access được phép.
- Instance cho phép được nhúng; cấu hình bảo vệ frame không chặn.
- Browser thực sự gửi session/cookie hoặc có cơ chế auth được hỗ trợ.
- Người xem có đủ quyền dashboard/panel/data source.

**Phân biệt sản phẩm quan trọng:**

| Sản phẩm | Panel iframe embedding | Anonymous access |
| --- | --- | --- |
| Grafana Open Source (self-managed) | Được hỗ trợ khi cấu hình phù hợp | Có thể cấu hình; phải đánh giá rủi ro |
| Grafana Enterprise (self-managed) | Được hỗ trợ khi cấu hình phù hợp | Có thể cấu hình; có ảnh hưởng licensing |
| Grafana Cloud | **Không được hỗ trợ** theo docs hiện hành | **Không được hỗ trợ** theo docs hiện hành |

Không lấy một câu trả lời cũ trên diễn đàn hoặc giao diện từ bản khác làm bằng chứng rằng Cloud có thể bật `allow_embedding`.

### 6.1. Dùng đúng Share embed thay vì tự đoán URL

1. Mở dashboard lưu sẵn.
2. Di chuột tới panel, chọn actions menu.
3. Chọn **Share embed** nếu instance hỗ trợ.
4. Chọn khóa time range và theme phù hợp.
5. Copy HTML từ Grafana.
6. Đưa vào portal lab được cấp phép.
7. Đăng nhập thử bằng người dùng Viewer thật và người không có quyền.

Tên/đường dẫn UI có thể thay đổi theo release. Nếu không có Share embed, kiểm tra sản phẩm, quyền và cấu hình; không cố gắng bypass bằng cách chế URL.

## 7. Mẫu HTML iframe: chỉ dùng trong môi trường được phép

Một ví dụ **minh họa cấu trúc**, không phải URL thật:

```html
<section aria-label="Tình trạng checkout">
  <h2>Tỷ lệ lỗi checkout</h2>
  <iframe
    title="Grafana: tỷ lệ lỗi checkout trong 60 phút"
    src="https://grafana.internal.example/d-solo/EXAMPLE_UID/checkout-overview?orgId=1&from=now-1h&to=now&panelId=2"
    width="900"
    height="380"
    loading="lazy"
    referrerpolicy="strict-origin-when-cross-origin">
  </iframe>
  <p>
    Chỉ người dùng đã được cấp quyền trong Grafana mới xem được biểu đồ.
  </p>
</section>
```

**Không copy URL giả vào production.** Đường dẫn/định danh panel khác nhau theo schema/version; lấy URL từ **Share embed** trên instance thật.

### 7.1. Vì sao phải đặt title?

`title` của iframe giúp công cụ hỗ trợ và người dùng hiểu nội dung frame; nó không thay title/Description bên trong Grafana.

### 7.2. Không đặt secret vào src

Tuyệt đối tránh nhúng:

- Password hoặc basic auth credentials.
- Grafana service account token.
- JWT dài hạn.
- Tenant secret.
- API key vào query string.
- PII trong URL.

URL có thể bị ghi vào browser history, reverse proxy logs, analytics, screenshots và đường dẫn chuyển tiếp. Dùng session/SSO hoặc backend mediation có kiểm soát.

### 7.3. Không chỉnh tùy tiện sandbox/allow policy

Thuộc tính `sandbox` của iframe và browser permissions có thể làm tính năng tương tác/login của Grafana không chạy. Không đơn giản tắt mọi giới hạn trình duyệt để “fix” frame trắng; kiểm tra requirements và threat model trước.

## 8. `allow_embedding` và lớp chống clickjacking

Trên Grafana self-managed, setting `[security] allow_embedding` mặc định là `false` theo docs. Khi false, Grafana gửi header `X-Frame-Options: deny`, nhắc trình duyệt không render trang trong iframe.

Nếu mục tiêu và đánh giá bảo mật cho phép embed, quản trị viên có thể cấu hình:

```ini
[security]
# Chỉ triển khai sau khi đã duyệt threat model
allow_embedding = true

# Bảo vệ cookie khi truy cập qua HTTPS
cookie_secure = true

# Giá trị thông dụng; kiểm tra tương thích với SSO và site
cookie_samesite = lax
```

Đây là **mẫu minh họa để giải thích các khóa cấu hình**, không phải khuyến nghị bật embed trên toàn tổ chức. Bật `allow_embedding` giảm một lớp bảo vệ chống **clickjacking**: trang khác có thể đặt Grafana vào frame và dụ người dùng thao tác sai ngữ cảnh.

### 8.1. Bảo vệ sau khi cho phép iframe

Nếu cần embed nội bộ, cân nhắc một tập hợp kiểm soát:

- Chỉ cho phép origin portal được duyệt thông qua chính sách frame của ứng dụng/reverse proxy, khi triển khai hỗ trợ.
- Thêm hoặc kiểm soát **Content-Security-Policy: frame-ancestors** ở nơi phù hợp.
- Bảo vệ session, chống CSRF và đánh giá cookie policy.
- Giới hạn Grafana trên domain/network hoặc instance chuyên dụng.
- Quyền Viewer/read tối thiểu, data source isolation.
- Monitoring và kế hoạch tắt nhúng khi không còn dùng.

Ví dụ ý tưởng header chính sách tại reverse proxy (phải kiểm tra tương thích response headers hiện hành):

```text
Content-Security-Policy: frame-ancestors 'self' https://portal.internal.example
```

`frame-ancestors` nêu những origin được phép **nhúng** trang. Nó khác `frame-src`, là phía trang cha kiểm soát nơi có thể tải iframe. Đừng mở `frame-ancestors *` hoặc xóa hết CSP chỉ để frame hoạt động.

### 8.2. Header có thể đến từ nhiều tầng

Grafana, ingress, reverse proxy, CDN và portal có thể bổ sung các header chồng nhau. Nếu iframe bị chặn bởi X-Frame-Options/CSP, xem response header cuối cùng trong browser DevTools thay vì chỉ nhìn `grafana.ini`.

### 8.3. Không coi cho phép embed là vô hại

Việc gỡ `X-Frame-Options: deny` mà không hạn chế nơi nhúng có thể tăng bề mặt clickjacking. Chỉ cho phép iframe trên hệ thống đã xác định origin và quyền truy cập rõ.

## 9. Browser session, `SameSite` và chuyện iframe tải trang trắng

Một iframe có hai ngữ cảnh:

- **Top-level page:** ví dụ `https://portal.example.com`.
- **Embedded resource:** ví dụ `https://grafana.example.com`.

Chúng có thể là **khác origin** nhưng **cùng site** nếu thuộc cùng scheme và registrable domain. Khái niệm origin và site **không đồng nghĩa**. Cookie `SameSite` được đánh giá theo site, không chỉ theo hostname.

### 9.1. Khi cùng site

`portal.example.com` và `grafana.example.com` cùng scheme HTTPS, cùng site `example.com`, nên cookie `SameSite=Lax` có thể hoạt động với việc nhúng nếu policy còn lại cho phép và user đã login.

Tuy vậy, cookie Domain/Path, CSP, login flow và chính sách browser vẫn có thể ảnh hưởng; phải test thực tế.

### 9.2. Khi khác site

`portal.customer.example` nhúng `grafana.internal.example` là quan hệ cross-site. Trong ngữ cảnh này, cookie mặc định `SameSite=Lax` thường không được gửi như first-party cookie trong iframe. Kết quả có thể là login loop, 401 hoặc frame rỗng.

Đổi sang `SameSite=None` và `Secure` có thể cho phép một số trường hợp về kỹ thuật, nhưng làm suy yếu một số bảo vệ và vẫn phụ thuộc chính sách chặn third-party cookies của trình duyệt. **Không coi đây là cách sửa mặc định**.

### 9.3. OAuth/SAML trong iframe

Luồng đăng nhập qua identity provider có thể chặn nội dung login trong iframe vì chính sách của chính nhà cung cấp danh tính. Một phương án tốt hơn là cho người dùng **đăng nhập ở top-level** qua portal/SSO trước rồi quay lại trang nhúng, miễn Grafana có session hợp lệ và chính sách cookie/frame cho phép.

### 9.4. Cách chẩn đoán có hệ thống

1. Kiểm tra iframe URL khi mở **ngoài iframe** trong một tab mới.
2. Xác định user có login session Grafana không.
3. Mở Network → kiểm tra status 200/302/401/403.
4. Mở Console → xem lỗi X-Frame-Options/CSP.
5. Kiểm tra cookies: SameSite, Secure, Domain, Path và browser privacy policy.
6. Kiểm tra reverse proxy root URL/subpath, TLS và redirect.
7. Thử một browser khác với chính sách tương đương.
8. Đánh giá kiến trúc auth trước khi thay đổi các setting an ninh.

## 10. Xác thực bằng SSO/OAuth: portal không tự đăng nhập Grafana

Có hai kịch bản cần phân biệt.

**Kịch bản A — Người dùng có tài khoản Grafana và SSO:** Portal và Grafana dùng cùng identity provider, nhưng cần thiết lập phiên đăng nhập Grafana đúng cách. Việc portal đã xác thực người dùng không mặc nhiên tạo cookie/session cho origin Grafana.

**Kịch bản B — Portal có hệ thống identity riêng:** Cần cơ chế liên kết danh tính được Grafana hỗ trợ, ví dụ OIDC/OAuth, SAML hoặc auth proxy/JWT theo edition và kiến trúc. Không thể chỉ truyền `user_id` hoặc `tenant` trong iframe URL rồi coi Grafana đã xác thực người dùng.

### 10.1. Vì sao quyền role mapping quan trọng?

Người xem phải được map tới đúng Grafana organization/role/team/folder. Chỉ đồng bộ “đăng nhập được” mà không đồng bộ quyền dễ dẫn đến Editor/Admin không cần thiết hoặc Viewer nhìn thấy nhiều dashboards hơn dự kiến.

### 10.2. Session lifetime và revocation

SSO session, Grafana session và quyền tại identity provider có vòng đời khác nhau. Người bị thu hồi tại IdP có thể còn phiên Grafana chưa hết hạn tùy cấu hình. Khi dữ liệu nhạy cảm, thiết kế logout/revoke và kiểm tra lại quyền định kỳ; không chỉ dựa vào tắt tài khoản portal.

## 11. JWT hoặc auth proxy: sử dụng đúng ranh giới tin cậy

Grafana self-managed có thể hỗ trợ **JWT authentication** và **auth proxy**. Trong mô hình portal authenticated, một reverse proxy đáng tin có thể xác nhận danh tính rồi chuyển thông tin được ký/xác thực tới Grafana.

```mermaid
sequenceDiagram
    actor U as Người xem
    participant P as Portal
    participant X as Trusted reverse proxy
    participant G as Grafana
    participant D as Prometheus/Loki
    U->>P: Đăng nhập bằng IdP/SSO
    P-->>U: Phiên portal hợp lệ
    U->>X: Mở frame qua endpoint đã bảo vệ
    X->>X: Kiểm tra session và tenant
    X->>G: Chuyển danh tính đã xác minh
    G->>G: Áp Grafana RBAC/authorization
    G->>D: Query theo chính sách backend
    D-->>G: Chỉ dữ liệu được phép
    G-->>U: Kết quả panel
```

**Sơ đồ là kiến trúc tham khảo, không phải bản triển khai tự động.** Cần phân quyền ở cả proxy, Grafana và data source.

### 11.1. JWT header tốt hơn URL token khi có thể

Theo Grafana JWT docs, một reverse proxy có thể cấp JWT cho Grafana trong HTTP header. Yêu cầu an toàn:

- Proxy chỉ tin session đã xác thực.
- Strip mọi header identity do client tự gắn trước khi tạo header tin cậy.
- Bảo vệ kênh proxy ↔ Grafana; tránh client truy cập thẳng backend bypass proxy.
- Kiểm tra chữ ký, issuer/audience, expiration và user mapping theo cấu hình Grafana.
- Không tái sử dụng tài khoản Admin để hiển thị cho mọi người.
- Dùng TTL ngắn, theo dõi quyền và thu hồi khi cần.

### 11.2. Không khuyến khích JWT trong URL

Grafana có tùy chọn JWT URL login ở một số kiến trúc, nhưng tài liệu cảnh báo token có thể bị lộ trong logs và chiếm dụng session. Mẫu bài học **không** đưa JWT thật hoặc secret vào URL. Với ứng dụng mới, ưu tiên cơ chế không đặt bearer token trong query string.

### 11.3. Cấm nhận identity header trực tiếp từ Internet

Nếu `X-WEBAUTH-USER` hoặc một header danh tính khác được cấu hình cho auth proxy, chỉ reverse proxy đã được bảo vệ mới được phép cấp. Không mở backend endpoint để trình duyệt tùy ý gửi header giả và truy cập dữ liệu dưới danh tính người khác.

## 12. Anonymous access: có thể chạy nhưng thay mô hình rủi ro

Grafana OSS/Enterprise self-managed cho phép cấu hình **anonymous authentication**; nếu bật, người không đăng nhập có thể truy cập tài nguyên theo quyền anonymous organization role, thường được cấu hình như Viewer.

Ví dụ *chỉ để nhận diện setting*:

```ini
[auth.anonymous]
enabled = false
# Không đổi thành true chỉ để sửa iframe đăng nhập lỗi
```

Việc bật anonymous để cho một iframe hoạt động có thể mở rộng phạm vi người có thể đọc Grafana instance. Vai trò `Viewer` không đủ chứng minh an toàn: phải xét folder/dashboard permissions, data source query access và cách instance được phơi ra Internet.

### 12.1. Khi nào cân nhắc?

Chỉ với dữ liệu thực sự được phép công khai và đã được review, tại instance/organization được cô lập đủ tốt. Với dữ liệu production nội bộ hoặc multi-tenant nhạy cảm, tránh bật anonymous trên Grafana vận hành chính.

### 12.2. Vì sao anonymous không phải externally shared?

Anonymous cho phép truy cập vào Grafana theo cơ chế unauthenticated ở **cấp instance/org**, còn externally shared dashboards là **cơ chế công bố một dashboard** với tập hạn chế riêng. Phạm vi và bề mặt truy vấn có thể khác nhau đáng kể.

### 12.3. Grafana Cloud

Theo tài liệu hiện hành, Grafana Cloud không cung cấp anonymous access và panel embedding theo cách này. Không hướng dẫn người học tìm mẹo vượt rào cấu hình của dịch vụ managed.

## 13. Externally shared dashboards: công bố dashboard theo URL

**Externally shared dashboards** là tên hiện hành của tính năng từng gọi **Public dashboards**. Mục tiêu là cho phép người ngoài Grafana organization xem một dashboard được công bố.

Ở chế độ **Anyone with the link**:

- Bất kỳ ai có URL đều có thể truy cập dashboard.
- Dashboard được chia sẻ ở chế độ **read-only**.
- Người xem không được tự chạy arbitrary queries qua kênh này; chỉ các queries đã lưu trên dashboard nguồn được thực thi.
- Dữ liệu vẫn có thể cập nhật theo các truy vấn đã được cho phép.
- Lưu lượng từ người xem bên ngoài có thể tạo thêm tải cho backend.

**Read-only không có nghĩa vô hại.** Một query đã lưu có thể làm lộ tổng doanh thu, tên tenant, hostnames, nhãn nội bộ hoặc logs/annotations, ngay cả khi người xem không thể chỉnh query.

### 13.1. Quy trình tạo link bất kỳ ai có URL

Theo UI docs:

1. Xác nhận dashboard chỉ chứa dữ liệu đã được cho phép chia sẻ.
2. Save dashboard và review từng panel/query/annotation.
3. Chọn **Share → Share externally**.
4. Chọn **Link access: Anyone with the link** nếu chính sách cho phép.
5. Xác nhận rằng dashboard sẽ công khai theo liên kết.
6. Quy định có cho người xem đổi time range hay không.
7. Kiểm tra tùy chọn hiển thị annotations và rủi ro tag-based annotations.
8. Lấy external URL; kiểm thử qua phiên ẩn danh.
9. Ghi owner, mục đích, thời hạn và phương án **Pause/Revoke**.

Người tạo public share theo tài liệu cần quyền Admin hoặc `dashboards.public:write` / fixed role tương ứng; không phải mọi Editor đều tự có quyền này.

### 13.2. Chỉ “khó đoán URL” không phải authentication

Không gửi external URL như thể đó là bí mật lâu dài. Người nhận có thể forward, lưu vào công cụ chat, báo cáo hoặc tài liệu công khai. Nếu dữ liệu không phù hợp để một người bất kỳ có link xem, đừng dùng chế độ này.

## 14. Chia sẻ với người cụ thể qua email: kiểm tra availability

Grafana docs mô tả lựa chọn **Only specific people**, chỉ định người nhận qua email, khả dụng ở **Grafana Enterprise/Grafana Cloud** nhưng đang ở **private preview** tại thời điểm tài liệu được tham chiếu. Cần kiểm tra tenant/plan và liên hệ support nếu tính năng chưa được kích hoạt.

Theo cơ chế được mô tả:

- Người nhận nhận **one-time link** có hiệu lực khoảng **1 giờ**.
- Sau khi sử dụng, người xem có quyền truy cập shared dashboard khoảng **30 ngày**.
- Quyền xem gắn với browser cookie/phiên nhận link.
- Có thể revoke riêng từng viewer theo cơ chế quản trị.
- Một link một lần không thay thế việc xác minh danh tính ngoài email/kiến trúc quyền thực tế.

**Không mặc định mọi instance có tùy chọn này.** Các giới hạn và giá/cấp phép có thể đổi theo phiên bản. Với dữ liệu nhạy cảm cần xác thực mạnh và kiểm soát tenant, phải review kỹ có đáp ứng yêu cầu hay không.

## 15. Giới hạn lớn của externally shared dashboards

Grafana docs hiện hành liệt kê một số giới hạn đáng kể:

| Thành phần/tính năng | Trạng thái trong externally shared dashboards | Hệ quả với observability |
| --- | --- | --- |
| **Prometheus** | Datasource đã được xác nhận hỗ trợ | Có thể hiển thị panel metrics khi query hợp lệ |
| **Loki** | Datasource đã được xác nhận hỗ trợ | Có thể hiển thị logs nếu nội dung được phép công bố |
| **Tempo** | **Unsupported** theo danh sách docs hiện hành | Không kỳ vọng trace panels/waterfall hoạt động |
| **Variables và queries có variables** | **Unsupported** | Dashboard dùng `$service`/`$environment` có thể không hoạt động |
| **Library panels** | **Unsupported** | Cần thay bằng panel thường trước khi công bố |
| **Exemplars** | Bị lược bỏ | Không dựa vào exemplar click-through để mở trace |
| **Frontend data sources** | Không lấy được dữ liệu | Kiểm tra plugin backend support |
| **Grafana Live/real-time event streams** | **Unsupported** | Không phụ thuộc streaming updates |
| **Reverse Proxy data source functionality** | **Unsupported** | Các panel dùng cơ chế này không phù hợp |
| **Annotations** | Chỉ một tập con được hỗ trợ; có caveats | Rà soát tags có thể lộ annotation từ dashboard khác |

**Lưu ý:** Các data source ngoài danh sách confirmed/unsupported có thể thuộc nhóm chưa được xác minh. Kiểm tra docs và thử thực tế, không suy luận từ việc panel chạy trong dashboard nội bộ.

### 15.1. Vì sao variables là rủi ro kiến trúc?

Dashboard vận hành có thể có query:

```promql
sum(rate(http_requests_total{service="${service}",environment="${environment}"}[5m]))
```

Trong kênh externally shared, variables và queries có variables không được hỗ trợ theo docs. Việc UI cho phép bật link không biến query trên thành query tương thích.

Cách xử lý là tạo **bản dashboard dành riêng cho công bố** với truy vấn cố định/đã kiểm duyệt, không chia sẻ dashboard nội bộ động trực tiếp. Đồng thời xác minh query cố định không thể vượt ranh giới tenant.

### 15.2. Vì sao Tempo là điểm chặn quan trọng?

Module học liên kết metrics → logs → traces. Tuy nhiên kênh external sharing không hỗ trợ Tempo theo danh sách docs hiện hành. Vì vậy một dashboard chứa Prometheus 5xx, Loki logs và Tempo trace details có thể hiển thị thiếu phần trace khi public.

Không hứa với người dùng rằng workflow cross-signal đầy đủ sẽ chạy trên externally shared dashboard. Dùng internal authenticated Grafana hoặc ứng dụng riêng có API/proxy/permissions phù hợp cho nhu cầu trace.

### 15.3. Annotations có thể lộ chéo dashboard

Tài liệu cảnh báo: **tag-based annotation queries** có thể trả annotations từ tất cả dashboards trong organization khớp tags, kể cả các dashboards không được share externally. Đừng bật Show annotations trên external view nếu chưa review phạm vi dữ liệu thực tế.

## 16. Snapshot: chia sẻ ảnh chụp dữ liệu, không phải phiên truy vấn trực tiếp

Grafana hỗ trợ **dashboard/panel snapshots**. Theo docs, snapshot bỏ các thành phần nhạy cảm như query text và panel links, giữ lại **visible metrics và series names** để có thể xem bản chụp dữ liệu; bất kỳ ai có link có thể truy cập snapshot đã công bố.

Các điểm cần nhớ:

- Snapshot là một **bản tại thời điểm xuất**, không tự truy vấn telemetry mới.
- Không còn nguyên mọi chức năng Explore/data links.
- Giá trị/nhãn/series vẫn có thể chứa thông tin nội bộ.
- Có thể chọn expiration time và xóa snapshot qua khu vực quản trị.
- Nếu phát ra dịch vụ snapshot bên ngoài, cân nhắc nơi lưu và chính sách dữ liệu.

### 16.1. Snapshot không mặc nhiên “an toàn vì đã bỏ query”

Ví dụ series name `tenant_acme_payment_failures` hoặc log value có user ID vẫn có thể lộ. Dữ liệu hiển thị phải được review trước, ngay cả khi query source được lược bỏ.

### 16.2. Expires/Delete và bản đã sao chép

Việc xóa snapshot không thể thu hồi screenshot hoặc bản copy dữ liệu đã bị tải xuống. Với dữ liệu nhạy cảm, prefer report đã ẩn danh và có quy trình DLP/approval.

### 16.3. Local snapshot và dịch vụ bên ngoài

Grafana docs mô tả lưu snapshot trên instance hoặc dịch vụ `snapshots.raintank.io` theo cấu hình/availability. Không đưa dữ liệu nhạy cảm ra máy chủ snapshot công cộng. Grafana Cloud có các hạn chế cấu hình riêng.

## 17. PNG, PDF và báo cáo: static export cũng là phát tán dữ liệu

Ngoài iframe/snapshot, Grafana có thể tạo ảnh panel, PDF export hoặc scheduled reports tùy version/edition.

| Định dạng | Có cập nhật live? | Có cần đăng nhập sau khi file đã gửi? | Rủi ro |
| --- | --- | --- | --- |
| Panel image PNG | Không | Không, người nhận có file rồi | Có thể chụp dữ liệu nhạy cảm |
| PDF export | Không | Không sau khi nhận PDF | Có thể forward, index, lưu lâu |
| Email report | Theo lần gửi/schedule | Phụ thuộc kênh email, không phải Grafana ACL | Phân phối nhầm người hoặc retention |
| Snapshot URL | Không | Người có link thường xem được | Link public và dữ liệu snapshot tồn tại |
| Iframe authenticated | Có thể query live | Có, theo phiên/quyền | Login/cookie/CSP/tenant |
| Externally shared dashboard | Query stored dashboard theo phạm vi | Anyone-with-link không cần Grafana org login | Dữ liệu công khai theo link, tải backend |

Một số chức năng reports phụ thuộc Grafana Enterprise/Cloud và image renderer. Không giả định đều có ở OSS.

### 17.1. Tránh ảo giác “có URL thì file vẫn protected”

Một URL render image có thể cần người xem đã đăng nhập, nhưng **file PNG sau khi tải xuống** không còn được Grafana kiểm tra quyền từng lần mở. Cần phân biệt URL bảo vệ bằng auth với artifact có thể sao chép.

## 18. RBAC: ba tầng quyền phải vượt qua

Khi nhúng panel authenticated, hãy xét ít nhất ba tầng:

1. **User identity/organization:** người dùng được xác thực dưới danh tính đúng, không phải một shared Admin user.
2. **Dashboard/folder permissions:** user có quyền xem dashboard/parent folder không?
3. **Data source/backend access:** user có được query data source và dữ liệu tenant tương ứng không?

Với Enterprise/Cloud có thể có **Data source permissions** hoặc cơ chế LBAC/chi tiết khác. OSS và cấu hình backend có phạm vi RBAC khác nhau. Không tuyên bố một vai trò Viewer tự động giới hạn đến từng label/tenant nếu backend không enforce.

### 18.1. Folder permissions có tính kế thừa

Một dashboard trong folder rộng quyền có thể vẫn đọc được dù bạn chỉ cấp permission hẹp ở cấp dashboard. Theo docs, quyền từ folder và basic org role có thể kết hợp; cần kiểm tra **effective permission** thay vì nhìn một dòng ACL.

### 18.2. Người đăng nhập không được đồng nhất với người có thể truy vấn mọi data source

Nếu Grafana backend sử dụng credentials dịch vụ có phạm vi truy cập rộng, một viewer có thể xem nhiều dữ liệu hơn mong đợi qua các queries được dashboard/proxy cho phép nếu thiếu kiểm soát ở các tầng thích hợp. Cần thiết kế source-side tenant boundary, không chỉ ẩn panel.

### 18.3. Thử negative cases

- Viewer A mở dashboard A: **PASS**.
- Viewer A mở dashboard B ngoài scope: **DENY**.
- Viewer B không có quyền datasource: query phải **DENY/ERROR rõ**, không silently fallback qua Admin.
- Người không login mở internal iframe: **LOGIN/DENY**, không hiển thị dữ liệu nội bộ.

## 19. Isolation theo tenant: vì sao filter ở frontend không đủ?

Giả sử một dashboard có variable `tenant`. Nếu người xem sửa URL từ:

```text
var-tenant=partner-a
```

thành:

```text
var-tenant=partner-b
```

mà query chạy bằng datasource credentials rộng và không có policy server-side, dữ liệu partner B có thể bị lộ. Đây là lỗi ủy quyền, không phải lỗi iframe.

### 19.1. Thiết kế đúng lớp

- Tách tenant trong Loki/Tempo qua thiết kế multi-tenancy và trusted identity/headers được xác minh.
- Dùng data source permissions, LBAC hoặc backend query controls khi sản phẩm/edition hỗ trợ.
- Cân nhắc dedicated datasource/instance/organization cho dữ liệu công khai khác nhau.
- Ở portal có xác thực, backend/proxy kiểm tra tenant claim theo identity, không tin tenant do client tự truyền.
- Thử negative test: user A không thể sửa variable/URL/API request để đọc dữ liệu B.

### 19.2. Một external view có thể phù hợp cho aggregate nhưng không phù hợp per-tenant details

Ví dụ có thể công bố “tỷ lệ lỗi tổng hợp toàn hệ thống” sau khi privacy review. Nhưng một dashboard Loki hiển thị logs thô theo `tenant_id` không phù hợp phát public nếu có customer identifiers hoặc PII.

## 20. Threat model khi nhúng và chia sẻ

| Rủi ro | Bề mặt | Biện pháp đánh giá |
| --- | --- | --- |
| **Clickjacking** | Cho phép nhúng iframe từ trang không tin cậy | Review `allow_embedding`, CSP frame-ancestors, trusted portal |
| **Rò rỉ session/token** | Token trong URL, logs/referrer | Không đưa credentials vào iframe `src`; dùng session/proxy |
| **Cross-site cookie/CSRF** | Thay SameSite policy thiếu đánh giá | Giữ policy an toàn, test same-site/SSO |
| **Viewer vượt quyền** | Dashboard/folder ACL sai | Test effective permissions |
| **Cross-tenant query** | URL variables/labels do client điều khiển | Backend-enforced tenant isolation |
| **Public link bị chuyển tiếp** | Anyone-with-link | Chỉ công bố nội dung public; có revoke/owner |
| **Snapshot chứa thông tin nhạy cảm** | Visible series/log values | Redact/review trước khi export |
| **Annotation leak** | Tag-based annotation queries | Tắt hoặc review query scope |
| **Query amplification** | Public traffic/refresh | Caching/rate limiting/budget |
| **Phụ thuộc không tương thích** | Tempo, library panels, variables | Dùng dashboard external-specific, test |
| **Dữ liệu lỗi thời** | Snapshot/ảnh | Ghi thời điểm và thời hạn hiệu lực |
| **Thiếu giám sát truy cập** | Public/iframe portal | Access logs, usage review, incident procedure |
| **Sai context** | Time range, environment, source UID | Test data contract, titles và panel inspect |

Threat model phải dẫn đến **quyết định cho phép/từ chối** cụ thể, không chỉ là danh sách rủi ro lý thuyết.

## 21. Đánh giá dữ liệu được phép xuất hiện bên ngoài

Không bắt đầu từ câu hỏi “đã bật Share chưa?”, mà bắt đầu bằng phân loại dữ liệu:

| Loại dữ liệu | Khuyến nghị mặc định |
| --- | --- |
| Tình trạng service đã được truyền thông công khai | Có thể xem xét externally shared/snapshot |
| SLI tổng hợp không lộ tenant/internal topology | Đánh giá công bố theo chính sách |
| Tên hosts/pods/clusters nội bộ | Hạn chế; có thể lộ kiến trúc |
| Logs thô từ Loki | Không public mặc định |
| Trace IDs/spans từ Tempo | Không public mặc định; có thể lộ luồng nghiệp vụ |
| User IDs, emails, IPs, request payload | Cần xử lý PII/redaction/chính sách rõ |
| Token, API key, cookie, connection strings | Không công bố |
| Thông tin tài chính theo đối tác | Phải có authorization và tenant isolation |
| Incident annotations/triage notes | Không bật external nếu chưa review |

### 21.1. Dashboard nội bộ không phải nguồn chia sẻ công khai mặc định

Tạo một dashboard dành riêng cho external audience với ít panels, queries cố định, dữ liệu đã duyệt và không có dependency không hỗ trợ. Đừng bật public trên dashboard incident nội bộ có raw logs, trace IDs và annotations.

### 21.2. Redaction phải trước hoặc tại data boundary

Ẩn tooltip hoặc CSS không phải redaction đáng tin. Cần xử lý query/backend/export để dữ liệu nhạy cảm **không được gửi tới client**.

## 22. Cân nhắc tải hệ thống khi mở ra ngoài

Externally shared dashboard vẫn có thể gửi truy vấn tới backend theo các queries đã lưu. Số người ngoài truy cập có thể vượt xa traffic dashboard nội bộ.

Ví dụ mô hình tải sơ bộ:

```text
8 panels × 3 queries/panel = 24 logical queries/lần refresh
500 người xem cùng refresh mỗi phút:
24 × 500 = 12.000 logical query executions/phút
```

Số trên chỉ là mô hình minh họa, **không** phải số request mạng thực tế; caching, deduplication, batching và backend behavior phụ thuộc cấu hình.

Các biện pháp:

- Cân nhắc caching/rate limits theo Grafana edition và reverse proxy.
- Dùng dashboard công khai ít panel, ít series.
- Giới hạn time range/window được phép.
- Không công bố LogQL truy vấn quá rộng với raw logs.
- Giám sát CPU/query rate của Prometheus/Loki, quota và chi phí.
- Thử tải ở staging với dữ liệu giả thay vì cho public traffic vào production.

## 23. Thu hồi quyền và vòng đời chia sẻ

**Internal link:** Thu hồi user, role, folder hoặc datasource permissions có thể làm người nhận mất quyền khi cơ chế kiểm tra có hiệu lực; kiểm tra session cache và thời gian token còn sống.

**Iframe authenticated:** Thu hồi identity/session của người xem hoặc quyền Grafana; đồng thời kiểm tra proxy/IdP session.

**Externally shared dashboard:** Grafana có các thao tác quản lý **Pause**, **Resume** và **Revoke** cho external link. Chế độ specific-people (nếu có) còn có revoke từng viewer.

**Snapshot:** Có thể xóa snapshot đã xuất bản; không thể thu hồi ảnh/bản copy người khác đã lưu.

**PNG/PDF:** File đã gửi không thể bị “tắt quyền” bằng cách xóa dashboard gốc.

### 23.1. Chu trình quản trị được khuyến nghị

1. Ghi owner, mục đích, data classification, audience, thời hạn.
2. Tạo link hoặc artifact theo kênh được duyệt.
3. Kiểm tra ngoài session Admin.
4. Ghi audit log và liên hệ xử lý sự cố.
5. Đặt lịch review định kỳ (nếu có quy trình).
6. Pause/Revoke khi hết nhu cầu.
7. Xác minh truy cập mới đã bị chặn.
8. Đánh giá dữ liệu đã từng xuất hiện có cần incident response hay không.

## 24. So sánh khả năng truy vấn và tương tác

| Khả năng | Internal link | Authenticated iframe | Externally shared | Snapshot/PNG |
| --- | --- | --- | --- | --- |
| Login Grafana/SSO | Cần | Cần, trừ anonymous self-managed | Anyone-with-link: không | Không sau khi tải/xem public snapshot |
| Query live | Có theo quyền | Có theo quyền | Chỉ stored dashboard queries | Không |
| Variables | Có theo dashboard | Có nếu user/quyền/render hỗ trợ | Không hỗ trợ theo docs | Không phải biến live |
| Prometheus/Loki | Theo data source | Theo data source | Confirmed support | Dữ liệu đã chụp |
| Tempo/exemplars | Theo data source | Theo data source và UI | Tempo unsupported; exemplars omitted | Không cung cấp query trace live |
| Có thể revoke runtime | Qua quyền/session | Qua quyền/session/proxy | Pause/Revoke | Xóa snapshot; file đã tải không thu hồi |
| Lộ public khi URL bị forward | Không nếu ACL đúng | Không nếu ACL đúng | **Có**, anyone-with-link | **Có** với snapshot public/file |
| Cloud panel embedding | Không liên quan | **Unsupported** | Là cơ chế riêng | Export/snapshot theo availability |
| Tính tương tác | Đầy đủ theo role | Phụ thuộc frame/browser | Giới hạn theo docs | Giới hạn/bất động |

**Cẩn trọng:** Cột internal/iframe không ngụ ý tất cả data source features đều hoạt động trong mọi plugin, đặc biệt khi browser hoặc portal hạn chế cookies/WebSocket.

## 25. Mô hình kiến trúc gợi ý cho cổng hỗ trợ đối tác

Giả sử dữ liệu `checkout` có aggregate public và logs/traces nội bộ.

```mermaid
flowchart TD
    A["Partner portal"] --> B{"Đã xác thực đối tác?"}
    B -->|Không| C["Trang status public / dữ liệu aggregate"]
    B -->|Có| D["Backend portal xác định tenant và quyền"]
    D --> E["Thành phần báo cáo riêng, chỉ trả dữ liệu tenant hợp lệ"]
    D --> F["Grafana authenticated view (nếu được phép)"]
    F --> G["Grafana RBAC và data source access"]
    G --> H["Prometheus / Loki / Tempo: tenant isolation"]
    I["Internal on-call"] --> J["Grafana full Explore/logs/traces"]
    J --> H
```

### 25.1. Không bắt buộc dùng iframe

Nếu không thể chứng minh iframe giữ được identity/tenant boundary, portal có thể cung cấp **biểu đồ riêng từ API backend đã kiểm soát truy cập**, hoặc mở Grafana ở tab riêng sau SSO. Nhúng không phải giải pháp duy nhất.

### 25.2. Khi nào tách dashboard public?

Khi tập chỉ số public là subset đã kiểm duyệt, tạo một dashboard chỉ có Prometheus aggregate/selected Loki queries tương thích, không có Tempo trace view/variables/library panels. Đánh giá quyền để external audience không đi tới dashboard nội bộ khác.

## 26. Quy trình đánh giá trước khi bật chia sẻ

Một đề xuất cần trả lời ít nhất:

1. **Audience:** ai xem và có cần định danh từng người?
2. **Sensitivity:** metric/log/trace có lộ PII, tenant hoặc topology?
3. **Freshness:** cần live hay snapshot tại thời điểm?
4. **Interaction:** cần time range/variables/Explore/trace links?
5. **Product:** Grafana OSS, Enterprise hay Cloud? Version nào?
6. **Browser:** portal same-site hay cross-site, cookie policy?
7. **Security:** có thể đảm bảo auth, ACL, CSP/frame origins, rate limits?
8. **Dependencies:** Prometheus/Loki/Tempo/plugins có được hỗ trợ ở kênh đó?
9. **Revocation:** có thể dừng truy cập thế nào?
10. **Cost:** query load/caching/budget?
11. **Owner:** ai phê duyệt, audit và thu hồi?
12. **Negative tests:** ai đáng lẽ không xem được và đã thử chưa?

Nếu bất cứ điều nào thiếu mà có thể gây lộ dữ liệu, chưa bật external sharing/embedding cho production.

## 27. Bài thực hành A — Share internal link và xác minh quyền

**Mục tiêu:** hiểu link không tự cấp quyền.

Chuẩn bị: Grafana lab, hai tài khoản `viewer-allowed` và `viewer-denied`, dashboard giả lập checkout.

1. Tạo dashboard `Lab Checkout Internal` dùng metric công khai trong môi trường học tập.
2. Đặt folder permission để `viewer-allowed` xem, `viewer-denied` không xem.
3. Save dashboard.
4. Share → Share internally → Copy link.
5. Mở link khi đăng nhập bằng `viewer-allowed`: ghi kết quả.
6. Mở bằng `viewer-denied` hoặc session ẩn danh: xác minh không được xem dữ liệu.
7. Thử Shorten link rồi kiểm tra quyền không đổi.
8. Thử khóa khoảng thời gian và ghi khác biệt relative/absolute range.

**Tiêu chí đạt:** người học chứng minh URL không cấp quyền và hiểu time range trong link.

## 28. Bài thực hành B — Iframe authenticated trên Grafana self-managed

**Mục tiêu:** phân biệt render frame và quyền xem.

Chỉ làm trong Grafana OSS/Enterprise **lab được quản trị viên cho phép**, không thay production server settings.

1. Xác nhận lab hỗ trợ Share embed.
2. Lấy HTML iframe từ panel `Checkout · Error rate`.
3. Đặt vào trang portal lab trên domain được duyệt.
4. Với embedding chưa được phép, quan sát lỗi frame/X-Frame-Options nếu có.
5. Nhờ quản trị viên cấu hình an toàn cho môi trường thử và đánh giá CSP/frame-ancestors; không mở wildcard.
6. Đăng nhập Grafana bằng Viewer có quyền dashboard; thử iframe.
7. Đăng xuất và thử lại: phải login/deny khi không có anonymous access.
8. Đổi tài khoản Viewer bị chặn folder; xác minh không lộ số liệu.
9. Mở DevTools kiểm tra cookie, HTTP status và CSP.

**Tiêu chí đạt:** trình bày đầy đủ các lớp auth, iframe policy và quyền. Không dùng trick bỏ bảo vệ browser để đạt bài lab.

## 29. Bài thực hành C — Chẩn đoán vấn đề SameSite và SSO

**Mục tiêu:** giải thích tại sao iframe load được ngoài tab nhưng không load trong portal.

1. Chuẩn bị hai portal lab: một cùng site với Grafana (khác subdomain) và một khác site, nếu lab hỗ trợ.
2. Dùng cùng một panel và tài khoản Viewer.
3. Đăng nhập Grafana ở top-level rồi mở iframe.
4. Quan sát cookies/redirect status trong DevTools.
5. So sự khác biệt khi browser chặn third-party cookies.
6. Ghi nguyên nhân: cross-site cookie, IdP frame restriction, XFO/CSP hoặc quyền.
7. Đề xuất giải pháp ưu tiên: same-site architecture, top-level login, SSO/proxy phù hợp hoặc open link thay iframe.
8. **Không** sửa `cookie_samesite` global sang None để hoàn tất bài.

**Tiêu chí đạt:** nêu được origin ≠ site và không coi 401/login loop là lỗi Prometheus.

## 30. Bài thực hành D — Kiểm tra externally shared dashboard

**Mục tiêu:** xác định tính năng nào được hỗ trợ khi chia sẻ ngoài.

Chỉ dùng dashboard **lab với dữ liệu giả**, đã được phép công bố ở mạng thử nghiệm.

1. Tạo dashboard gồm Prometheus Stat, Loki Table, một panel Tempo, một panel dùng variable `service` và một library panel lab.
2. Thử chọn Share externally → Anyone with the link nếu admin lab cho phép.
3. Xác minh cảnh báo về công khai và quyền `dashboards.public:write`.
4. Mở external URL ở cửa sổ ẩn danh.
5. Ghi panel nào hoạt động; đối chiếu docs về Tempo, variables, library panels, exemplars.
6. Thử time range toggle nếu có.
7. Kiểm tra annotation config; không dùng annotations nhạy cảm.
8. Quay lại Dashboards → Shared dashboards, Pause rồi Revoke link.
9. Xác minh link không còn truy cập sau thu hồi.

**Tiêu chí đạt:** nhận diện chính xác rằng externally shared dashboard **không tương đương** dashboard nội bộ và không hỗ trợ mọi signal.

## 31. Bài thực hành E — So snapshot với live sharing

**Mục tiêu:** hiểu vòng đời và dữ liệu còn hiển thị.

1. Dùng dashboard lab với metrics tổng hợp không nhạy cảm.
2. Tạo snapshot có thời hạn ngắn theo giao diện Grafana.
3. Mở snapshot ở một browser không đăng nhập Grafana.
4. Xác nhận snapshot không chạy query live khi nguồn metric đổi.
5. Kiểm tra những nhãn/series names nào vẫn hiện.
6. Thử xóa snapshot hoặc chờ hết hạn theo quy trình lab.
7. Xuất PNG (nếu renderer có sẵn) rồi phân tích tại sao file đã tải vẫn xem được sau khi thu hồi link gốc.
8. So với internal link ở bài A.

**Tiêu chí đạt:** phân biệt live query, public snapshot và file offline; không nói “snapshot an toàn vì không có query”.

## 32. Bài thực hành F — Kiểm thử tenant isolation

**Mục tiêu:** kiểm tra việc đổi filters/URL không vượt quyền.

Môi trường lab có dữ liệu giả `partner-a` và `partner-b`; tài khoản thử bị giới hạn nghiêm ngặt bởi backend policy.

1. Đăng nhập tài khoản partner-a.
2. Mở panel/report chỉ được xem dữ liệu partner-a.
3. Thử thay `var-tenant` hoặc request parameter sang partner-b.
4. Xác minh backend vẫn từ chối/không trả partner-b.
5. Thử đổi time range để tránh lọt dữ liệu cũ.
6. Thử trực tiếp data source query bằng quyền hợp lệ nếu bài lab cho phép và theo chính sách; không tìm cách vượt rào môi trường thật.
7. Kiểm tra logs/audit để biết access bị từ chối.
8. Ghi bằng chứng quyền được enforce ở nguồn, không chỉ UI.

**Tiêu chí đạt:** chứng minh tenant isolation bằng negative tests, không chỉ screenshot có filter đúng.

## 33. Bài thực hành G — Thiết kế và review kiến trúc đối tác

**Mục tiêu:** chọn mô hình auth/công bố thay vì bắt đầu từ iframe.

Tình huống: `partner-portal` phải hiển thị tỷ lệ lỗi thanh toán từng đối tác và có nút mở điều tra sự cố, trong khi Grafana Cloud không hỗ trợ panel embedding.

1. Xác định phần được phép public và phần bắt buộc authenticated.
2. Lập ma trận audience × data source × sensitivity.
3. Loại trừ iframe Grafana Cloud theo docs.
4. Đánh giá external dashboard aggregate nếu phù hợp và hỗ trợ queries.
5. Thiết kế API/report riêng cho dữ liệu per-tenant.
6. Giữ Tempo trace và raw Loki logs trong Grafana authenticated, không phát public.
7. Đề xuất cách dùng SSO hoặc link nội bộ theo quyền.
8. Ghi các yêu cầu audit, revoke, retention và query cost.
9. Present sơ đồ và checklist phê duyệt cho reviewer.

**Tiêu chí đạt:** quyết định kỹ thuật phù hợp edition, không làm lộ dữ liệu để đạt trải nghiệm nhúng.

## 34. Bài thực hành H — Runbook thu hồi và kiểm tra sau sự cố

**Mục tiêu:** mô phỏng tình huống external link bị gửi nhầm mà không gây rủi ro thực.

1. Tạo một external link lab cho dashboard chứa dữ liệu giả.
2. Ghi owner, thời điểm tạo, người phê duyệt và đường quản trị link.
3. Mô phỏng phát hiện link bị chuyển tiếp ngoài nhóm.
4. Pause link và kiểm tra truy cập.
5. Revoke link; xác minh URL cũ không được xem.
6. Xác định snapshot/PNG bản đã tải có thể vẫn tồn tại.
7. Ghi phương án chuyển sang dashboard sạch và cấp link mới nếu cần.
8. Đề xuất biện pháp ngăn tái diễn: review trước khi công bố, data classification và alerting theo access logs.

**Tiêu chí đạt:** phân biệt thu hồi link live với dữ liệu đã phát tán qua file/snapshot.

## 35. Troubleshooting: link hoạt động với Admin nhưng lỗi ở người nhận

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra an toàn |
| --- | --- | --- |
| Internal URL mở được với Admin, Viewer 403 | Dashboard/folder permission | Test effective ACL bằng Viewer |
| Panel chỉ hiện login screen | Chưa có Grafana session | Top-level login/SSO trước khi iframe |
| Iframe bị “refused to connect” | X-Frame-Options hoặc CSP | Browser Console/response headers |
| Grafana Cloud không có Share embed | Cloud không hỗ trợ panel embedding | Dùng link/external share khác phù hợp |
| Iframe load ngoài tab nhưng blank trong portal | SameSite/third-party cookie/IdP restriction | DevTools cookie/redirect/frame policy |
| SSO xong vẫn login loop | Session Grafana chưa tạo hoặc cookie không gửi | Check auth flow, site và browser policy |
| Auth proxy có user identity sai | Header trust/proxy mapping | Kiểm tra trusted proxy, không accept client headers |
| Viewer thấy dữ liệu không đúng tenant | Frontend variables không enforce tenant | Backend authorization/LBAC/data source scope |
| Đổi URL var-tenant thấy tenant khác | Thiếu backend boundary | Chặn công bố, sửa policy ngay |
| Externally shared link bị forward | Anyone-with-link không yêu cầu login | Pause/Revoke; không dùng cho dữ liệu riêng |
| External share Tempo panel trống | Tempo unsupported | Thiết kế view khác, giữ Tempo authenticated |
| External share mất variables | Variables unsupported | Query cố định/dashboard public riêng |
| Library panel biến mất khi external | Library panels unsupported | Thay bằng panel thường trước publish |
| Exemplar links mất | Exemplars omitted | Không dựa vào metrics→trace public |
| Real-time panel không chạy | Grafana Live unsupported | Chọn query polling tương thích |
| Annotation lộ thông tin ngoài dashboard | Tag-based annotation query scope rộng | Tắt/review tag-based annotations |
| Public dashboard làm tăng CPU Loki | Nhiều người refresh/queries nặng | Giới hạn queries, cache/rate limits |
| Snapshot đã xóa nhưng screenshot còn | Dữ liệu đã bị sao chép | Incident response/data minimization |
| PDF/PNG mở được sau offboarding | File offline không còn ACL Grafana | Kiểm soát kênh phân phối/retention |
| JWT token xuất hiện trong access logs | Đặt token trong URL | Thu hồi token, chuyển sang header/session |
| CSP của portal cho iframe nhưng vẫn bị chặn | Grafana/proxy cũng có frame policy | Kiểm tra cả `frame-src` và `frame-ancestors` |
| Phân quyền folder đúng nhưng vẫn xem được | Basic role/higher effective permission | Review org/folder/dashboard inheritance |
| URL thay time range dẫn đến data leak | Queries quá rộng, không có data isolation | Enforce source-side constraints |
| “No data” bị hiểu là chặn quyền | Query lỗi/retention/filter/time | Phân biệt 401/403 với query No data |
| Share specific people không xuất hiện | Private preview/edition/feature flag | Kiểm tra support/plan, không giả định đã có |
| Embed làm lộ thông tin qua referrer | URL chứa bí mật/context nhạy cảm | Không gửi credentials/PII qua URL |

## 36. Checklist phê duyệt trước khi chia sẻ hoặc nhúng

1. Đã xác định **audience** và mức độ định danh từng người?
2. Đã phân loại dữ liệu metrics/logs/traces?
3. Có PII, secrets, tenant names hay topology trong labels/log values?
4. Đã phân biệt live query, snapshot và file offline?
5. Đã kiểm tra edition: Grafana OSS/Enterprise/Cloud?
6. Có dùng tính năng panel embedding thật sự được hỗ trợ?
7. Đã phân biệt internal link và externally shared dashboard?
8. Không dựa vào URL ngắn/khó đoán làm bảo vệ?
9. Nếu iframe, `allow_embedding` có approval bảo mật?
10. Nếu iframe, X-Frame-Options/CSP được kiểm tra trên response cuối?
11. `frame-ancestors` chỉ cho origin được phép, không mở bừa?
12. Browser same-site/cross-site cookie behavior đã thử?
13. Không hạ cookie SameSite/CSRF protection để sửa nhanh?
14. OAuth/SAML login flow hoạt động bên ngoài iframe?
15. User identity được map đúng role/team/org?
16. Không dùng Admin/shared service account cho toàn bộ viewers?
17. Auth proxy/JWT headers chỉ do trusted proxy cấp?
18. Không có token/secret trong iframe src/URL/query string?
19. TLS/HTTPS và cookie Secure được bật khi có session?
20. Dashboard/folder permissions được kiểm tra bằng Viewer?
21. Data source/backend permissions được enforce?
22. Tenant isolation có negative tests?
23. URL variables/time range không làm vượt scope?
24. Nếu external sharing, mọi panel/query được phép công khai?
25. Đã kiểm tra variables/library panels/Tempo/exemplars/Live restrictions?
26. Đã review tag-based annotations và rủi ro leak?
27. Đã tính query load và giới hạn refresh/rate?
28. Nếu snapshot/PNG/PDF, đã review visible data và retention?
29. Có owner, approver, mục đích, expiry/review date?
30. Có cách Pause/Revoke/disable và xác minh sau thu hồi?
31. Đã kiểm tra incognito, expired session và account denied?
32. Đã thử dark/light/theme và viewport portal?
33. Đã kiểm tra stale/No data/401/403 hiển thị phân biệt?
34. Đã ghi nhận edition/version và links tới docs tương ứng?
35. Đã chạy smoke test sau provisioning/restart?
36. Có phương án fallback nếu iframe không hoạt động an toàn?

## 37. Câu hỏi tự kiểm tra

**Câu 1.** Share internally có cấp quyền mới cho người nhận không?

*Đáp án:* Không. Người nhận cần authentication và quyền dashboard/data source tương ứng.

**Câu 2.** Iframe có bỏ qua đăng nhập Grafana không?

*Đáp án:* Không. Người xem cần session/SSO hợp lệ hoặc một cơ chế anonymous được cấu hình có chủ đích trên self-managed instance.

**Câu 3.** Grafana Cloud có hỗ trợ panel Share embed và anonymous theo docs hiện hành không?

*Đáp án:* Không. Hai khả năng đó không được hỗ trợ trong Grafana Cloud.

**Câu 4.** `allow_embedding=false` bảo vệ gì?

*Đáp án:* Grafana mặc định gửi X-Frame-Options: deny để trình duyệt chặn render Grafana trong frame, nhằm giảm rủi ro clickjacking.

**Câu 5.** Khác biệt giữa cross-origin và cross-site?

*Đáp án:* Khác hostname có thể là cross-origin nhưng vẫn same-site nếu cùng scheme/registrable domain; cookie SameSite được xét theo site.

**Câu 6.** Có nên đặt service account token/JWT trong `iframe src` để người xem không phải đăng nhập?

*Đáp án:* Không. URL có thể rò rỉ; sử dụng session hoặc trusted reverse proxy/JWT header theo mô hình được hỗ trợ.

**Câu 7.** Anyone-with-link externally shared có yêu cầu Grafana org login không?

*Đáp án:* Không. Bất kỳ ai có URL có thể xem dữ liệu dashboard được công bố.

**Câu 8.** External share read-only có bảo đảm không lộ PII không?

*Đáp án:* Không. Stored queries và visible data vẫn có thể chứa PII/labels/log values.

**Câu 9.** Tempo, variables và library panels có hỗ trợ trong externally shared dashboard không?

*Đáp án:* Không theo danh sách hạn chế Grafana được tham chiếu; Prometheus và Loki là các data sources đã được xác nhận hỗ trợ.

**Câu 10.** Specific people bằng email có sẵn ở mọi instance không?

*Đáp án:* Không. Tài liệu mô tả Enterprise/Cloud và trạng thái private preview; cần xác minh kích hoạt/availability.

**Câu 11.** Snapshot có live query không?

*Đáp án:* Không. Nó giữ dữ liệu tại thời điểm tạo; query text và panel links được loại bỏ nhưng visible metrics/series có thể vẫn nhạy cảm.

**Câu 12.** Biến `var-tenant` có được coi là ACL không?

*Đáp án:* Không. Tenant isolation phải được backend/data source enforce theo identity, không tin URL.

**Câu 13.** Vì sao cần thử trong session ẩn danh?

*Đáp án:* Để biết link nào thực sự công khai và tránh phiên Admin làm sai lệch kết quả kiểm thử.

**Câu 14.** Sau khi Revoke external link có thể thu hồi PNG/PDF người khác đã tải chưa?

*Đáp án:* Không. File/bản sao offline không chịu Grafana runtime ACL.

**Câu 15.** Nếu iframe bị X-Frame-Options chặn thì có nên xóa mọi security header?

*Đáp án:* Không. Cần đánh giá nhu cầu và frame origin được phép, kiểm soát bằng cấu hình/proxy/CSP thích hợp thay vì vô hiệu hóa bảo vệ đại trà.

**Câu 16.** Khi nào chọn một trang status riêng thay vì iframe Grafana?

*Đáp án:* Khi người xem không có Grafana identity, yêu cầu public/cross-tenant cao, Grafana Cloud không hỗ trợ iframe, hoặc telemetry features không hỗ trợ external share.

## 38. Tài liệu tham khảo chính thức và lưu ý phiên bản

Các hướng dẫn dưới đây dựa trên tài liệu Grafana `latest` tại thời điểm biên soạn. Khi triển khai, cần đối chiếu với **phiên bản, edition/plan và tính năng được bật thực tế**:

- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): internal link, panel Share embed, snapshots, image/PDF/report.
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/): anyone-with-link, specific people, Pause/Revoke, datasource support và limitations.
- [Grafana — Configure Grafana](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/): `[security] allow_embedding`, `cookie_secure`, `cookie_samesite`.
- [Grafana — Configure authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/): OAuth, SAML, LDAP, basic, anonymous, auth proxy/JWT và session.
- [Grafana — JWT authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/jwt/): iframe embedding qua JWT/reverse proxy, cảnh báo JWT URL.
- [Grafana — Auth proxy authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/auth-proxy/): proxy headers, trust boundary và mapping.
- [Grafana — Anonymous authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/anonymous-auth/): cơ chế truy cập không cần login cho self-managed.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): data source permissions, LBAC và controls tùy edition.
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): quyền folder/dashboard và effective permissions.
- [Grafana — Security hardening](https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/configure-security-hardening/): cookie Secure/SameSite và hardening.
- [Grafana Labs — How to embed Grafana dashboards into web applications](https://grafana.com/blog/how-to-embed-grafana-dashboards-into-web-applications/): các phương án chia sẻ và cân nhắc cross-site embedding.

**Cảnh báo về thay đổi theo phiên bản:** Tính năng `Only specific people` đang private preview theo tài liệu hiện hành; giới hạn plugin/datasource và các menu có thể thay đổi. Không dùng ví dụ domain/UID/token lab trong production; không tự bật public/anonymous/cross-site embedding khi chưa phê duyệt.

## 39. Tổng kết

**Nhúng panel và chia sẻ ra ngoài là quyết định về xác thực, phân quyền và phát tán dữ liệu trước khi là quyết định giao diện.** Với cộng tác nội bộ, ưu tiên link có đăng nhập và quyền phù hợp. Iframe authenticated trên Grafana OSS/Enterprise self-managed có thể hữu ích cho portal nội bộ, nhưng phải xử lý `allow_embedding`, frame policies, SameSite/cookies, SSO/JWT và ranh giới tin cậy của proxy. Grafana Cloud hiện không hỗ trợ panel embedding/anonymous access theo tài liệu.

Đối với người ngoài tổ chức, externally shared dashboard có thể công bố dữ liệu qua URL read-only và chỉ chạy stored queries, nhưng **anyone-with-link vẫn là khả năng truy cập công khai**, không được nhầm với identity-based authorization. Nó còn có giới hạn quan trọng: **Tempo, variables, library panels, exemplars** và một số thành phần không hoạt động theo cơ chế này. Snapshot/PNG/PDF phù hợp chia sẻ kết quả đã kiểm duyệt tại một thời điểm, song dữ liệu đã xuất ra không thể được thu hồi như một phiên đăng nhập.

Một phương án được phê duyệt phải chứng minh **ai xem**, **dữ liệu nào**, **qua backend/tenant nào**, **có thể đổi phạm vi hay không**, **tải truy vấn phát sinh thế nào** và **thu hồi truy cập bằng cách nào**. Khi không thể giữ được những điều kiện đó, hãy chọn dashboard/portal chuyên dụng được phân quyền hoặc không chia sẻ, thay vì nới lỏng bảo vệ chỉ để iframe hiện lên.
