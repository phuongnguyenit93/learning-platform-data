# Lựa chọn cơ chế xác thực theo loại client và mức độ tin cậy

Một API kho được gọi từ bốn nơi: giao diện web của nhân viên, ứng dụng di động của người giao hàng, dịch vụ bán hàng chạy trong trung tâm dữ liệu và hệ thống đối tác gửi webhook. Tất cả đều cần **chứng minh ai hoặc hệ thống nào đang gửi yêu cầu**, nhưng **không nên dùng cùng một cơ chế xác thực cho mọi loại client**.

Nếu nhúng một `client_secret` vào ứng dụng di động, người nhận bản cài đặt có thể trích xuất bí mật. Nếu dùng token đăng nhập của nhân viên để một job chạy qua đêm, job có thể ngừng hoạt động khi nhân viên đăng xuất hoặc token hết hạn. Nếu chỉ dựa vào tên miền IP của webhook, API khó phân biệt một thông báo thật với một yêu cầu giả được gửi từ mạng khác hoặc thông qua proxy. **Lựa chọn đúng phải dựa trên môi trường thực thi, khả năng giữ bí mật, danh tính cần chứng minh và hậu quả khi credential bị lộ.**

Bài thuộc chương **Danh tính, xác thực và thông tin bí mật** của module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu của module là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu và HTTP đến lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Trong bài này, ta xây dựng một quy trình lựa chọn cơ chế xác thực có thể giải thích, triển khai và kiểm thử thay vì chọn theo thói quen “API nào cũng dùng Bearer token”.

> **Phạm vi:** Bài tập trung vào cơ chế và mô hình tin cậy ở mức kiến trúc API. Tên miền, endpoint, quyền, thời hạn và cấu hình bên dưới là **ví dụ minh họa**. Không có một cơ chế duy nhất luôn phù hợp cho mọi hệ thống; cần đối chiếu với chính sách bảo mật và đặc tả của nền tảng triển khai thực tế.

## 1. Trước tiên, phải xác định client là ai

Trong giao tiếp API, từ **client** chỉ một thành phần tạo request. Nó có thể là ứng dụng chạy trên thiết bị người dùng, chương trình backend, script tự động, thiết bị hoặc hệ thống đối tác. Bản thân chữ “client” **không cho biết có thể tin tưởng nó tới mức nào**.

| Loại client | Chạy ở đâu? | Giữ bí mật dài hạn đáng tin cậy? | Danh tính thường cần xác thực |
| --- | --- | --- | --- |
| **Single-page application (SPA)** | JavaScript trong trình duyệt người dùng | **Không**, mã và môi trường có thể bị kiểm tra/kiểm soát bởi người dùng | Người dùng cuối qua luồng đăng nhập; ứng dụng là public client |
| **Web app với backend/BFF** | Trình duyệt + server do tổ chức vận hành | **Backend có thể**, nếu được bảo vệ và quản lý secret đúng | Phiên người dùng và, khi cần, danh tính backend |
| **Ứng dụng native/mobile/desktop** | Thiết bị người dùng | **Không mặc định**; bí mật đóng gói có thể bị trích xuất | Người dùng và ứng dụng public client |
| **CLI chạy trên laptop cá nhân** | Máy lập trình viên/vận hành | **Không bảo đảm** giữ được client secret chung | Người dùng vận hành hoặc thiết bị, qua luồng phù hợp |
| **Smart TV/thiết bị input hạn chế** | Thiết bị có bàn phím/màn hình hạn chế | Thường **không** | Người dùng cho phép thiết bị, hoặc workload theo cơ chế thiết bị |
| **Backend service-to-service** | Máy chủ/container được quản lý | **Có thể**, nếu có vault, identity và kiểm soát truy cập | Danh tính workload/service |
| **Batch worker/scheduler** | Nền tảng job, container, VM | **Có thể**, nhưng vòng đời và quyền phải độc lập người dùng | Danh tính service/job |
| **Đối tác bên ngoài** | Hạ tầng do tổ chức khác vận hành | Không do ta trực tiếp kiểm soát; có thể yêu cầu xác thực mạnh | Tổ chức/client đã được cấp danh tính, có phân quyền theo hợp đồng |
| **Webhook sender** | Hệ thống phát sự kiện đến endpoint nhận | Phụ thuộc khả năng lưu secret/khóa tại sender | Danh tính nguồn gửi sự kiện và tính toàn vẹn thông báo |
| **Thiết bị IoT** | Thiết bị vật lý, có thể bị tiếp cận trực tiếp | Tùy secure element, keystore, quy trình provisioning | Danh tính riêng của từng thiết bị |

### 1.1. Public client và confidential client

Trong OAuth, phân loại **public/confidential** phụ thuộc vào khả năng client **giữ an toàn credential để tự xác thực trước authorization server**:

- **Public client**: không thể được tin cậy để giữ `client_secret` bí mật lâu dài. Trình duyệt SPA và ứng dụng native phân phối tới người dùng là các ví dụ điển hình.
- **Confidential client**: thành phần ở môi trường được kiểm soát có thể bảo vệ credential dùng để xác thực client, như backend server hoặc service được quản lý.

Phân loại này **không nói public client là “nguy hiểm” hay confidential client là “chắc chắn an toàn”**. Một backend bị xâm nhập vẫn có thể lộ private key; một mobile app có keystore an toàn vẫn không biến `client_secret` nhúng chung cho mọi bản cài thành bí mật thực sự.

**Cùng một sản phẩm có thể có hai loại thành phần.** Ứng dụng web với browser frontend là public runtime nhưng backend-for-frontend (BFF) là confidential component. Không nên đánh đồng độ tin cậy của browser với độ tin cậy của backend chỉ vì chúng cùng thuộc một ứng dụng.

### 1.2. Xác thực client không đồng nghĩa xác thực người dùng

Ví dụ:

```text
client_id = "sales-service"  => nhận diện ứng dụng
sub = "user-102"             => nhận diện người dùng trong ngữ cảnh được xác minh
tenant_id = "tenant-A"       => phạm vi tổ chức, cần kiểm tra quyền
scope = "reservations:read"  => phạm vi truy cập đã cấp
```

Một service có thể xác thực thành công bằng mTLS mà **không có người dùng cuối** tham gia. Ngược lại, một người dùng có thể đăng nhập qua OIDC nhưng browser không có credential phù hợp để tự nhận là confidential client. API phải phân biệt **danh tính ứng dụng**, **danh tính người dùng** và **quyền trên tài nguyên cụ thể**.

## 2. Mức độ tin cậy được đánh giá theo ranh giới, không theo tên gọi

Một client đáng tin ở khía cạnh này có thể không đáng tin ở khía cạnh khác. Hãy xem các yếu tố:

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| **Ai kiểm soát máy chạy client?** | Nếu là người dùng hoặc đối tác, ta không thể giả định mã/secret nằm ngoài khả năng quan sát của họ. |
| **Client có giữ được private key/secret?** | Quyết định có thể dùng client authentication bằng secret, khóa riêng hoặc workload credential không. |
| **Có người dùng đang tương tác?** | Quyết định dùng đăng nhập tương tác, authorization code hay flow cho machine. |
| **Credential sẽ được gửi tới ai?** | Cần ràng buộc issuer, audience và scope; tránh token được dùng cho API khác. |
| **Có thể bị chiếm quyền thiết bị/process không?** | Xác định mức rủi ro mất token, khả năng lưu token và biện pháp bổ sung. |
| **Có thể xoay vòng/thu hồi credential?** | Ảnh hưởng thiệt hại nếu secret bị lộ và thời gian khôi phục. |
| **Mức quyền và hậu quả của lỗi là gì?** | Chỉ đọc danh mục công khai khác xa xác nhận thanh toán, xuất dữ liệu cá nhân hoặc purge. |
| **Có cần biết user đang thay mặt service không?** | Cần cơ chế delegation đáng tin, không chỉ gắn `userId` tự khai. |
| **Có yêu cầu chống replay hoặc xác thực nguồn thông điệp không?** | Có thể cần chữ ký request/webhook, nonce, timestamp hoặc token sender-constrained. |

### 2.1. Đừng lấy vị trí trong mạng làm bằng chứng danh tính

“Request đến từ mạng nội bộ”, “được gateway chuyển tiếp”, “có IP trong danh sách cho phép” hoặc “đi qua HTTPS” **không tự chứng minh danh tính ứng dụng**. TLS bảo vệ kênh và xác thực máy chủ; để xác thực client TLS cần **mTLS** hoặc một cơ chế bổ sung. IP allowlist có thể giảm bề mặt tiếp xúc nhưng bị ảnh hưởng bởi NAT, proxy và thay đổi hạ tầng, nên chỉ là **một lớp kiểm soát**, không thay thế client authentication.

Tương tự, header `X-User-Id: admin` hoặc `X-Client-Name: trusted-service` do caller tự gửi không phải bằng chứng đáng tin trừ khi một thành phần đã xác minh chủ thể tạo lại chúng ở ranh giới mạng được bảo vệ.

### 2.2. Xác định đe dọa trước khi chọn cơ chế

Đối với mỗi client, đánh giá ít nhất:

1. **Đánh cắp credential:** token/secret bị lấy từ mã nguồn, log, thiết bị, CI/CD hoặc máy chủ.
2. **Giả danh client:** người khác gửi request mang `client_id` hoặc header tên ứng dụng giống thật.
3. **Chiếm phiên người dùng:** XSS, session hijacking hoặc token lộ trên máy người dùng.
4. **Replay:** một request hoặc webhook hợp lệ bị gửi lại trái ý định.
5. **Dùng token sai đối tượng:** access token phát cho API A được trình cho API B.
6. **Lạm quyền:** danh tính hợp lệ truy cập tài nguyên, tenant hoặc hành động ngoài phạm vi.
7. **Mất khả dụng:** authorization server, JWKS, introspection endpoint hoặc secret store bị lỗi.
8. **Không thể truy vết:** thiếu thông tin actor/client khiến điều tra và thu hồi không chính xác.

Không một phương thức xác thực nào tự loại bỏ toàn bộ những đe dọa ấy. Cơ chế được chọn phải đi cùng kiểm tra quyền, validation, monitoring và quản lý secret.

## 3. Bảng lựa chọn cơ chế theo loại client

| Tình huống | Hướng tiếp cận thường phù hợp | Điều phải tránh |
| --- | --- | --- |
| SPA đăng nhập người dùng | **Authorization Code + PKCE** với redirect an toàn; cân nhắc BFF nếu cần giảm token trong browser | Implicit flow kiểu cũ, nhúng `client_secret` vào JavaScript |
| Web app có server | **OIDC/OAuth Authorization Code** với bảo vệ phiên, PKCE; backend giữ credential nếu là confidential client; dùng cookie session cho browser khi phù hợp | Lộ access/refresh token trong HTML, URL hoặc log |
| Native/mobile app | **Authorization Code + PKCE** qua browser hệ thống và redirect đã đăng ký; public client | Nhúng shared secret, thu thập mật khẩu trong embedded webview không được khuyến nghị |
| CLI có browser khả dụng | **Authorization Code + PKCE** với redirect về localhost/luồng được hỗ trợ | Nhúng client secret chung và yêu cầu người dùng đưa mật khẩu cho CLI |
| Thiết bị khó nhập liệu / CLI không có browser tiện dụng | **OAuth Device Authorization Grant** nếu provider hỗ trợ và sản phẩm cho phép | Coi mã thiết bị là chứng minh quyền hoặc bỏ qua xác nhận trên thiết bị thứ hai |
| Backend service gọi API khác | **Client Credentials** với client authentication thích hợp: workload identity, mTLS, private-key JWT hoặc secret quản lý chặt | Dùng access token của nhân viên vận hành làm credential nền |
| Đối tác B2B | OAuth client credentials, mTLS hoặc request signature theo profile thỏa thuận; quyền riêng cho từng đối tác | Một API key chung cho mọi tổ chức và mọi hành động |
| Webhook inbound | **Chữ ký thông điệp** (ví dụ HMAC hoặc bất đối xứng) cùng chống replay; hoặc mTLS theo khả năng hai bên | Tin payload vì đường dẫn callback khó đoán hoặc chỉ vì IP allowlist |
| Thiết bị IoT | Credential/khóa **riêng từng thiết bị**, provisioning và rotation; mTLS/khóa phần cứng khi khả thi | Nhúng cùng một khóa bí mật vào mọi thiết bị |
| API đơn giản, truy cập giới hạn | API key có scope/quota/rotation có thể đủ ở một số môi trường | Dùng API key như đại diện tự động cho người dùng và quyền object |

Bảng là điểm bắt đầu. Chọn cuối cùng còn phụ thuộc nền tảng identity đã có, yêu cầu pháp lý, mô hình mất credential, quyền của resource, công cụ SDK, khả năng vận hành và hành vi khi lỗi.

## 4. Luồng lựa chọn: có người dùng không, credential có thể giữ bí mật không?

```mermaid
flowchart TD
    A["Client cần gọi API"]
    U{"Có người dùng cuối<br/>đang ủy quyền/đăng nhập?"}
    D{"Runtime có thể giữ<br/>client credential bí mật?"}
    B{"Browser app có backend<br/>được quản lý không?"}
    C["Authorization Code + PKCE<br/>public client, token handling phù hợp"]
    E["OIDC/OAuth Authorization Code<br/>BFF/session, backend bảo vệ credential"]
    F{"Thiết bị không thể<br/>mở browser tiện dụng?"}
    G["Device Authorization Grant<br/>nếu provider hỗ trợ"]
    R["Thiết kế lại trust boundary:<br/>token ngắn hạn, user flow hoặc identity riêng"]
    M{"Là webhook/event push<br/>từ hệ thống ngoài?"}
    W["Signature hoặc mTLS<br/>verify sender + anti-replay"]
    S["Machine identity<br/>client credentials/workload identity"]
    A --> U
    U -->|"Có"| B
    B -->|"Có"| E
    B -->|"Không"| F
    F -->|"Có"| G
    F -->|"Không"| C
    U -->|"Không"| M
    M -->|"Có"| W
    M -->|"Không"| D
    D -->|"Có"| S
    D -->|"Không"| R
```

Đây là **sơ đồ hướng lựa chọn**, không phải thuật toán chuẩn của OAuth. Nhánh không thể giữ bí mật **không có giải pháp xác thực máy mặc định**: cần thiết kế lại ranh giới tin cậy bằng token ngắn hạn được cấp qua server, đăng nhập tương tác, danh tính riêng từng thiết bị, hoặc giảm quyền. **API key cũng là secret khi dùng để xác thực**; chỉ cân nhắc nó cho kịch bản có thể bảo vệ key ở mức đáp ứng mô hình rủi ro, không xem API key là lối thoát khi client không giữ được bí mật.

## 5. SPA và ứng dụng web: ưu tiên luồng đăng nhập phù hợp browser

Một SPA được phân phối tới browser không nên chứa:

```javascript
// KHÔNG làm: secret nhúng vào mã JavaScript phân phối cho người dùng.
const clientSecret = "shared-secret-for-all-users";
```

Bất kỳ ai nhận mã ứng dụng cũng có thể kiểm tra bundle và network traffic. Việc minify/obfuscate không biến secret chung thành bí mật.

### 5.1. Authorization Code + PKCE cho public client

Với OAuth/OIDC có hỗ trợ, **Authorization Code + Proof Key for Code Exchange (PKCE)** là lựa chọn cơ bản cho SPA và native app có đăng nhập người dùng. Mô hình khái niệm:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Browser SPA
    participant AS as Authorization Server
    participant API as Warehouse API
    B->>B: Sinh code_verifier + code_challenge, state
    B->>AS: Điều hướng /authorize với PKCE và redirect_uri
    AS->>U: Xác thực/đồng ý theo chính sách
    U-->>AS: Hoàn tất
    AS-->>B: Redirect có authorization code và state
    B->>B: Kiểm tra state và redirect
    B->>AS: Đổi code + code_verifier tại token endpoint
    AS-->>B: Access token theo quyền đã cấp
    B->>API: GET /reservations với Bearer access token
    API->>API: Validate token + authorization theo resource
    API-->>B: 200 hoặc lỗi được công bố
```

**PKCE** giúp giảm nguy cơ authorization code bị chiếm dùng: bên đổi code phải chứng minh biết `code_verifier` tương ứng với challenge của luồng ban đầu. Nó **không thay thế** kiểm tra redirect URI, `state` để chống trộn response/CSRF theo thiết kế, xử lý `nonce` khi OIDC yêu cầu, bảo vệ browser khỏi XSS, hoặc kiểm tra quyền của API.

Không dùng **Implicit Grant** chỉ vì “client nằm trên browser”. Tránh cho SPA lấy username/password của người dùng rồi tự trao đổi trực tiếp bằng password grant kiểu cũ. Ưu tiên luồng đăng nhập được authorization server hỗ trợ và tuân chính sách hiện hành.

### 5.2. PKCE không biến SPA thành confidential client

Một số nhầm lẫn thường gặp:

- `client_id` được công khai **không phải credential bí mật**.
- `code_verifier` của một phiên là thông tin cần bảo vệ trong **luồng đang diễn ra**, không phải `client_secret` chung của ứng dụng.
- Có PKCE không có nghĩa script độc hại trong cùng origin không thể lấy token đang được SPA giữ.
- Dùng HTTPS không có nghĩa token đã an toàn trước XSS hoặc extension trình duyệt độc hại.

Nếu browser cần cầm access token, hãy giảm thời gian tồn tại/phạm vi, bảo vệ khỏi XSS, tránh ghi token vào URL/log, đánh giá nơi lưu và vòng đời khi reload/đăng xuất. Không có một lựa chọn lưu token trên browser “an toàn tuyệt đối”; `localStorage` dễ bị mã JavaScript cùng origin đọc khi XSS, còn lưu trong bộ nhớ có các đánh đổi về phiên và refresh.

### 5.3. BFF: giữ token ở server, browser dùng session

Với **Backend-for-Frontend (BFF)**, browser tương tác với backend qua session cookie; backend thực hiện OAuth/OIDC và gọi resource API bằng access token được bảo vệ bên server.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Browser
    participant F as BFF ứng dụng bán hàng
    participant AS as Authorization Server
    participant API as Warehouse API
    U->>B: Mở ứng dụng
    B->>F: Yêu cầu đăng nhập
    F->>AS: Authorization Code flow / PKCE theo cấu hình
    AS-->>F: Code được hoàn tất qua redirect
    F->>AS: Đổi code và nhận token
    F-->>B: Thiết lập session cookie được bảo vệ
    B->>F: GET /app/reservations (kèm session cookie)
    F->>F: Xác minh session và quyền ứng dụng
    F->>API: GET /v1/reservations + access token
    API-->>F: Response theo hợp đồng
    F-->>B: Dữ liệu được phép xem
```

Ưu điểm: access/refresh token có thể không cần đến JavaScript browser, backend quản lý secret và luồng thay token. Đổi lại, BFF phải bảo vệ **session cookie, CSRF, CORS, SameSite/Secure/HttpOnly theo bối cảnh**, chống session fixation và triển khai logout/timeout. Cần đánh giá scale, availability và trust boundary của backend.

**HttpOnly** giảm khả năng JS đọc cookie, nhưng **không tự ngăn CSRF** và không tự chữa mọi XSS. `SameSite` là lớp hỗ trợ, không phải cơ chế phân quyền.

### 5.4. Phân biệt đăng nhập OIDC và gọi resource API

- OIDC **ID token** giúp client xác minh thông tin đăng nhập của người dùng theo quy tắc OIDC.
- OAuth **access token** được cấp cho **resource API** và phải được resource server xác minh theo issuer/audience/scope/profile.
- Không đưa ID token dành cho `sales-web` vào `Authorization: Bearer` của `warehouse-api` chỉ vì cả hai là JWT.

Khi một web app có user login nhưng backend còn gọi service khác, phải xác định token nào là **danh tính người dùng**, token nào là **quyền gọi resource**, và cái nào dành cho ứng dụng backend.

## 6. Native app, desktop và CLI: public client dù có thể cài đặt

Ứng dụng mobile hoặc desktop được phân phối dưới dạng binary. Mã hóa hay obfuscate `client_secret` trong binary có thể làm việc trích xuất khó hơn nhưng **không tạo bảo đảm confidential-client**.

### 6.1. Native Authorization Code + PKCE

Một thiết kế phù hợp:

1. App sinh `code_verifier` và `code_challenge` mới theo phiên.
2. Mở **browser hệ thống/luồng xác thực của hệ điều hành** để người dùng đăng nhập với identity provider; không nhúng trang đăng nhập vào webview tùy ý nếu làm lộ mật khẩu hoặc không theo hướng dẫn nền tảng.
3. Authorization server chỉ redirect đến URI đã đăng ký và được kiểm soát.
4. App kiểm tra `state` và các điều kiện cần thiết, đổi authorization code bằng `code_verifier`.
5. API chỉ nhận access token đúng audience/scope, rồi kiểm tra object-level authorization.

Redirect URI có thể là custom scheme, claimed HTTPS/app link hoặc loopback theo kiểu ứng dụng và hướng dẫn nền tảng. Mỗi kiểu có rủi ro riêng: ứng dụng độc hại có thể cố chiếm custom scheme; loopback port phải được xử lý đúng; claimed HTTPS cần quyền sở hữu domain và cấu hình liên kết.

PKCE giảm rủi ro code bị chặn khi redirect, nhưng không thay thế kiểm tra redirect, cấu hình client, bảo vệ token trên thiết bị, hoặc xác thực bổ sung cho hành động nhạy cảm.

### 6.2. Lưu token trên thiết bị

Tùy nền tảng, sử dụng **credential storage do hệ điều hành cung cấp** thay vì file text trong thư mục ứng dụng. Token có thể bị đánh cắp nếu thiết bị hoặc process bị xâm nhập, nên:

- Dùng thời hạn/scope tối thiểu; cân nhắc thu hồi và rotation của refresh token.
- Không lưu mật khẩu người dùng trong app chỉ để gọi API.
- Không ghi token vào crash report, log, clipboard hoặc link chia sẻ.
- Xử lý logout/đổi tài khoản và trường hợp thiết bị bị mất.
- Nếu dùng device attestation hoặc integrity signal, hiểu rằng đó chỉ là **tín hiệu bổ sung**, không thay thế authentication/authorization.

### 6.3. CLI với browser và CLI không có browser

Nếu CLI trên máy phát triển có thể mở browser hệ thống, có thể dùng authorization code với PKCE và loopback redirect theo cấu hình. Với CLI chạy trong môi trường không có browser hoặc thiết bị input hạn chế, cân nhắc **Device Authorization Grant** nếu provider hỗ trợ.

Ví dụ trải nghiệm device flow:

```text
CLI hiển thị:
  Mở https://login.example.test/activate
  Nhập mã người dùng: WXYZ-ABCD

Người dùng mở URL trên một thiết bị tin cậy, đăng nhập,
xem yêu cầu cấp quyền và xác nhận cho đúng ứng dụng.

CLI chỉ nhận token khi authorization server xác nhận luồng.
```

**Mã thiết bị không phải access token**. Client phải tuân thời hạn, khoảng polling, xử lý `authorization_pending`, `slow_down` hoặc lỗi kết thúc theo đặc tả được dùng. Không thúc ép người dùng nhập mã thiết bị từ lời nhắn không rõ nguồn vì đây cũng là điểm có thể bị lợi dụng để lừa cấp quyền.

Nếu CLI chạy không có người dùng tương tác như một job CI, **device flow không phải giải pháp tự động hóa thích hợp**. Khi ấy cần identity của workload và cơ chế machine-to-machine.

## 7. Backend và scheduler: dùng danh tính workload, không mượn user token

Một service `sales-service` cần gọi `warehouse-api` để đồng bộ reservation hàng giờ. Đây là **machine-to-machine (M2M)**: không có người dùng trực tiếp đăng nhập cho từng request.

### 7.1. Client Credentials Grant

OAuth **Client Credentials** có thể dùng khi confidential client được cấp quyền truy cập dưới danh tính ứng dụng. Ví dụ token request với credential được xử lý an toàn:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64-client-credential>

grant_type=client_credentials&scope=reservations%3Aread
```

Header chỉ là **minh họa một phương thức client authentication**; giá trị placeholder không phải credential thật. HTTP Basic chứa credential mã hóa Base64 **không phải mã hóa bảo mật**, nên đường truyền cần TLS; secret không được ghi log. Authorization server có thể hỗ trợ `private_key_jwt`, mTLS hoặc cơ chế khác thay cho shared client secret.

Token response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reservations:read"
}
```

Client dùng access token để gọi `warehouse-api` trong phạm vi đã cấp. `expires_in: 900` chỉ là ví dụ, không phải TTL mặc định. API **không** tự coi caller là một user cụ thể chỉ vì client credentials token có `client_id`.

### 7.2. Workload identity giúp tránh secret tĩnh dùng dài hạn

Nếu hạ tầng hỗ trợ, workload có thể nhận danh tính/credential ngắn hạn từ nền tảng thay vì lưu một shared secret cố định trong config. Những mô hình có thể có:

- Identity do môi trường thực thi cấp và được trust bởi authorization server.
- Trao đổi một assertion ngắn hạn có issuer/audience ràng buộc để lấy access token cho API.
- mTLS với chứng thư/khóa được cấp cho từng workload.
- Client authentication bằng `private_key_jwt` với private key được bảo vệ trong keystore/HSM hoặc secret manager.

**Không có phép màu từ “managed identity”.** API phải kiểm tra token/identity đúng audience, hạn, quyền và tenant. Hệ thống vận hành cần ràng buộc workload với deployment thật, khóa riêng, quy tắc rotation, revocation và audit.

### 7.3. mTLS: xác thực đầu kết nối

Với **mutual TLS**, cả hai đầu kết nối TLS đều tham gia xác thực bằng chứng thư. Nó có thể thích hợp khi hai bên quản lý chứng thư, trust anchors, vòng đời khóa và xác thực mạng.

Chú ý:

- mTLS nhận diện **đầu TLS đã xác thực**, không tự nhận diện người dùng cuối đứng sau service.
- Nếu mTLS kết thúc ở gateway, backend cần một **đường truyền và ngữ cảnh danh tính đã bảo vệ**; header do client tự gửi không được coi là kết quả mTLS.
- Chứng thư đã hết hạn, bị thu hồi hoặc sai CA/identity phải bị từ chối theo policy.
- **mTLS client authentication** và **mTLS sender-constrained access token** là hai mục đích liên quan nhưng không đồng nhất: một bên chứng minh client ở token endpoint/transport, bên kia có thể ràng buộc việc dùng token vào cùng chứng thư/khóa theo profile.

### 7.4. Private-key JWT và client secret

Với client secret, authorization server xác thực dựa trên bí mật chia sẻ. Với `private_key_jwt`, client ký một assertion để chứng minh quyền sở hữu khóa riêng theo profile, authorization server kiểm tra chữ ký, issuer/audience/time và chống replay phù hợp.

Khác biệt chính:

| Tiêu chí | Shared client secret | `private_key_jwt` / khóa bất đối xứng |
| --- | --- | --- |
| Vật liệu nhạy cảm | Hai bên cùng cần bảo vệ secret | Client giữ private key; phía xác minh dùng public key/trust material |
| Phân phối | Dễ cho tích hợp nhỏ nhưng rủi ro lộ trong config/pipeline | Cần quản lý khóa và public key, hỗ trợ rotation |
| Thu hồi/rotation | Phải phối hợp thay secret | Quản lý vòng đời key ID, key pair và trust config |
| Dùng cho public client phát hành rộng | Không phù hợp secret dùng chung | Không tự giải quyết public-client trust nếu private key nhúng trong binary |
| Bảo đảm danh tính | Tùy việc bảo vệ secret và client authentication | Tùy bảo vệ private key và xác minh assertion đúng |

Không nên kết luận “dùng JWT thay secret là an toàn hơn” nếu private key vẫn bị nhúng vào ứng dụng được phân phối công khai hoặc nằm trong file log.

## 8. API key: khi nào đủ và khi nào không đủ?

**API key** thường là chuỗi bí mật được cấp cho một client/tổ chức để xác thực hoặc nhận diện/quota theo hợp đồng. Nó có thể phù hợp với tích hợp đơn giản, mức quyền hạn chế và khả năng vận hành không hỗ trợ OAuth đầy đủ.

Ví dụ:

```http
GET /v1/catalog/items HTTP/1.1
Host: api.partner.example
X-API-Key: <partner-api-key>
Accept: application/json
```

`X-API-Key` trong ví dụ là **header ứng dụng**, không phải một HTTP authentication scheme chuẩn phổ quát. API phải công bố tên header, cách cấp phát và hành vi lỗi. Cần dùng TLS, không đặt key vào query string nếu tránh được, và giới hạn key theo đối tác, môi trường, quyền/quota và thời hạn phù hợp.

### 8.1. Ưu điểm và giới hạn

**Ưu điểm:** dễ triển khai cho client server được quản lý, có thể cấp key riêng cho từng đối tác, khóa/ngừng key nhanh và dùng để đo quota.

**Giới hạn:**

- Nếu key bị lấy, người khác có thể dùng lại cho tới khi bị chặn/hết hạn.
- Static key không tự xác thực **người dùng cuối** hoặc từng request theo ý định của người dùng.
- Một key dùng chung cho nhiều thiết bị làm khó thu hồi và truy vết cá thể.
- Key không tự mang semantics delegation/scope chuẩn như các token được phát theo OAuth profile, dù API có thể xây hệ thống quyền riêng.

### 8.2. Tránh đánh đồng API key với OAuth access token

Một hệ thống có thể dùng API key để nhận diện đối tác khi cấp token, hoặc dùng API key trực tiếp tại resource server. Hai thiết kế có **mô hình trust và quyền khác nhau**; không chỉ đổi tên header rồi coi như tương đương.

Trong API xử lý thanh toán, thay đổi tồn kho hoặc dữ liệu cá nhân, nên cân nhắc identity mạnh, token giới hạn thời hạn/audience, kiểm tra quyền và chống replay phù hợp thay vì một API key dài hạn toàn quyền.

## 9. Webhook: xác thực nguồn và chống gửi lại trái ý định

Webhook đảo chiều luồng giao tiếp: đối tác gửi `POST` đến endpoint của hệ thống ta để báo sự kiện. **Biết URL webhook không phải là bằng chứng đã xác thực**. Nếu hệ thống dựa vào một bí mật duy nhất trong URL, URL có thể lộ qua log hoặc cấu hình.

Một profile phổ biến là **ký trên raw request body** bằng shared secret (HMAC) hoặc dùng chữ ký bất đối xứng; phía nhận kiểm tra chữ ký **trước khi tin** vào event.

### 9.1. Ví dụ hợp đồng webhook có chữ ký

```http
POST /v1/webhooks/order-updates HTTP/1.1
Host: api.sales.example
Content-Type: application/json
X-Webhook-Id: evt_9021
X-Webhook-Timestamp: 1795770000
X-Webhook-Signature: v1=<hex-hmac-placeholder>

{
  "eventId": "evt_9021",
  "eventType": "order.paid",
  "orderId": "order-1042"
}
```

Quy ước ví dụ: sender và receiver chia sẻ secret theo từng đối tác/endpoint. HMAC được tính bằng thuật toán đã thỏa thuận trên **dữ liệu canonical rõ**, chẳng hạn `timestamp + "." + rawBodyBytes`. Không ký JSON sau khi parse rồi serialize lại nếu quy tắc ký dùng raw body, bởi khoảng trắng, thứ tự key và cách mã hóa có thể đổi.

Các bước receiver:

1. Xác định cấu hình nguồn gửi và **key hợp lệ** mà receiver đã provision, không tin key ID bất kỳ nếu không có kiểm tra.
2. Kiểm tra độ dài body, content type, timestamp và định dạng chữ ký.
3. Tính lại MAC/chữ ký trên **đúng byte và định dạng quy ước**; so sánh một cách an toàn, tránh rò timing khi phù hợp.
4. Giới hạn **cửa sổ thời gian** chống replay và lưu/dedup `eventId` theo phạm vi đối tác.
5. Chỉ sau khi xác minh chữ ký, mới tin vào dữ liệu event ở mức hợp đồng cho phép; vẫn phải kiểm tra schema, trạng thái và quyền.
6. Thiết kế retry/dedup vì webhook có thể được gửi lại hợp lệ khi response bị mất.

**Timestamp không đủ chống replay:** một message hợp lệ có thể bị gửi lại nhiều lần trong cùng cửa sổ. Cần dedup event ID hoặc cơ chế nonce tương đương theo mô hình rủi ro. Cũng không thể chỉ tin `eventId` chưa xác minh từ một request giả mạo; phải xác minh nguồn trước khi dùng nó cập nhật nghiệp vụ.

### 9.2. IP allowlist và mTLS là lớp bổ sung

Đối tác có thể hỗ trợ IP allowlist, mTLS hoặc private network. Những biện pháp này giảm rủi ro nhưng phải xét proxy/NAT, vòng đời chứng thư, cân bằng tải, failover và việc xác thực diễn ra tại đâu. **Không dùng IP allowlist làm bằng chứng duy nhất** khi rủi ro giao dịch quan trọng.

Chữ ký webhook xác minh nguồn/integrity trong phạm vi secret/khóa nhưng **không tự chứng minh sự kiện nghiệp vụ là đúng**. Consumer vẫn cần xử lý event trùng/lệch thứ tự, kiểm tra quan hệ tenant và dữ liệu tham chiếu.

## 10. Access token: JWT hay opaque là quyết định khác với loại client

Sau khi client nhận credential/token, resource API vẫn phải xác minh token hợp lệ. Hai dạng phổ biến:

| Token | Cách xác minh thường dùng | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **JWT access token đã ký** | Xác minh chữ ký, issuer, audience, thời hạn, profile và claims | Resource server có thể xác minh cục bộ, giảm phụ thuộc online khi cấu hình đúng | Thu hồi ngay khó hơn nếu token còn hiệu lực; JWKS rotation và claim semantics cần kiểm soát |
| **Opaque/reference token** | Introspection hoặc lookup trong hạ tầng phát token | Dễ kiểm soát trạng thái token tập trung theo thiết kế | Độ trễ, cache và availability của introspection trở thành yếu tố vận hành |

**JWT là định dạng, không phải một cơ chế đăng nhập dành riêng cho mobile hay backend.** Cả ứng dụng web, native và service đều có thể dùng access token do authorization server cấp; hình thức token phụ thuộc kiến trúc provider và yêu cầu kiểm tra, không tự quyết định client có đáng tin hay không.

### 10.1. Không chỉ decode JWT rồi cho qua

Đây là payload token **minh họa, không phải token đã được ký hoặc có thể sử dụng**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-102",
  "aud": "warehouse-api",
  "exp": 1795773600,
  "scope": "reservations:read reservations:confirm",
  "client_id": "sales-web",
  "tenant_id": "tenant-A"
}
```

Resource server cần:

- Chỉ chấp nhận **issuer và thuật toán ký đã được trust configuration cho phép**; xác minh signature bằng khóa tương ứng.
- Kiểm tra `aud` dành cho **warehouse-api**, không chấp nhận token cho service khác.
- Kiểm tra `exp`, `nbf` nếu có, và giới hạn clock skew hợp lý; đánh giá `iat`/token age khi policy yêu cầu.
- Xác minh scopes/claims theo **semantics của issuer**. Claim `tenant_id` chỉ đáng tin trong phạm vi issuer, cấu hình và quyền được công bố.
- Áp **object-level authorization** trên tài nguyên thực, không chỉ thấy token có `reservations:confirm`.
- Không tin URL JWKS hoặc thuật toán tùy ý do token tự chỉ định mà không ràng buộc cấu hình.

Với opaque token, API cần xác nhận token còn **active**, thuộc client/subject và audience/scope phù hợp. Cache introspection có thể tăng hiệu năng nhưng kéo dài độ trễ thu hồi quyền; phải có chính sách khi authorization server không phản hồi.

### 10.2. Bearer và sender-constrained token

**Bearer token** có đặc tính “ai sở hữu token có thể trình token” trong phạm vi cho phép. Dùng token ngắn hạn và TLS giảm rủi ro nhưng không loại bỏ hoàn toàn tác động của token bị đánh cắp.

Một số hệ thống dùng **sender-constrained token**, ví dụ ràng buộc access token với chứng thư mTLS hoặc khóa thông qua **DPoP** theo profile được hỗ trợ. Khi ấy API phải kiểm tra **bằng chứng sở hữu khóa tại request**, binding với token và chống replay theo quy tắc cụ thể. **Thêm header DPoP nhưng không xác minh proof** không tạo bảo vệ.

Sender-constrained token hữu ích trong threat model phù hợp, nhưng làm tăng độ phức tạp SDK, certificate/key storage, proxy và key rotation. Nếu kẻ tấn công chiếm toàn quyền runtime đang giữ khóa, mức bảo vệ còn phụ thuộc nơi khóa được lưu và giới hạn sử dụng.

## 11. Secret và khóa xác thực phải có vòng đời

Một client được gọi là confidential không có nghĩa có thể lưu secret không thời hạn. Cần chính sách bao gồm:

| Giai đoạn | Câu hỏi bắt buộc |
| --- | --- |
| **Provisioning** | Ai cấp client identity/key, xác minh chủ sở hữu và phạm vi quyền ra sao? |
| **Storage** | Secret ở vault/KMS/keystore nào, ai có quyền đọc, có tách dev/staging/prod không? |
| **Distribution** | Credential có đi qua pipeline, artifact, email hay log không; kênh phân phối có được bảo vệ? |
| **Use** | Được dùng cho đúng issuer/audience/endpoint nào? Có rate limit và phát hiện bất thường? |
| **Rotation** | Có hỗ trợ giai đoạn song song và chuyển đổi không downtime? |
| **Expiration** | Token/key sống bao lâu, giờ hết hạn được kiểm tra ở đâu? |
| **Revocation** | Khi thiết bị/đối tác bị xâm phạm, có thể vô hiệu hóa theo client/khóa/thiết bị riêng không? |
| **Audit** | Có ghi client ID, hành động và outcome mà không ghi **giá trị secret** không? |

### 11.1. Không lưu credential trong nguồn không phù hợp

Tránh:

```text
https://api.warehouse.example/v1/orders?api_key=<secret>
git repository chứa client_secret production
log: Authorization: Bearer eyJ...<full-token>
webhook URL công khai kèm private signing key
shared root credential dùng chung mọi tenant
```

URL dễ xuất hiện trong browser history, proxy/access log, referrer hoặc analytics. `Authorization` header cũng có thể bị log nếu cấu hình sai; cần redact trước khi ghi. **Biến môi trường không tự là secret manager an toàn** vì vẫn có thể lộ qua cấu hình triển khai, dump và quyền process.

### 11.2. Rotation cần kiểm thử như một nghiệp vụ vận hành

Ví dụ đổi public key của confidential client:

1. Đăng ký khóa mới, public key và key ID theo trust policy.
2. Cho phép giai đoạn chồng lấn ngắn phù hợp để service triển khai khóa mới.
3. Chuyển service sang ký assertion bằng khóa mới.
4. Kiểm tra token endpoint và API hoạt động đúng.
5. Thu hồi khóa cũ khi đã xác định không còn client cần nó.
6. Ghi nhận thay đổi trong audit và theo dõi lỗi authentication bất thường.

Không đặt secret mới **vào log để kiểm tra** và không vô hiệu hóa xác minh chữ ký khi rotation thất bại.

## 12. Khi service gọi thay mặt người dùng

Đây là tình huống dễ chọn sai flow. Ứng dụng bán hàng đăng nhập nhân viên `user-102`; backend cần gọi API kho để xác nhận reservation. Có ba loại danh tính cần phân biệt:

```text
User:        user-102
Frontend:    sales-web
Backend:     sales-service
Target API:  warehouse-api
```

### 12.1. Không dùng client credentials để tự “giả” user

Client credentials xác thực **ứng dụng/workload**. Nếu backend gửi:

```json
{
  "actingUserId": "user-102",
  "reservationId": "res_8472"
}
```

thì body chỉ **khai báo** user; nó không chứng minh delegation hợp lệ. Nếu quyết định quyền thực sự dựa vào user, cần cơ chế như **token exchange/on-behalf-of** được authorization server hỗ trợ, hoặc một grant có kiểm chứng và scope/audience phù hợp.

### 12.2. Hai thiết kế chính đáng nhưng khác nhau

| Thiết kế | Principal API nhìn thấy | Khi phù hợp |
| --- | --- | --- |
| **User-delegated access** | User và client/service theo claims được xác minh | Hành động phải phản ánh quyền cá nhân của nhân viên |
| **Service-authorized command** | Service/workload có quyền riêng theo hợp đồng | Hành động được giao cho service thực thi theo business policy, không nhất thiết dựa vào user token ở downstream |

Nếu chọn service-authorized command, backend phải **tự kiểm tra** yêu cầu của user trước khi phát lệnh, còn downstream vẫn kiểm tra quyền service trên tài nguyên/tenant. Audit phải phản ánh actor thực và, nếu có, `onBehalfOf` **được chứng minh**. Không phải mọi chuỗi user ID trong event đều đáng tin.

### 12.3. Mức độ xác thực có thể thay đổi theo hành động

Đọc danh mục sản phẩm và xác nhận một giao dịch giá trị cao có thể cần **mức bảo đảm khác nhau**. Có thể yêu cầu MFA/step-up authentication cho một số hành động; chính sách phải định nghĩa tín hiệu nào chứng minh mức xác thực và còn hiệu lực bao lâu. Không chỉ dựa vào một header `X-MFA: true` do caller gửi.

## 13. Thiết kế HTTP error contract cho xác thực

Một cơ chế xác thực đúng cũng cần response lỗi để client biết nên **đăng nhập lại, xin token mới, sửa quyền, hay dừng**.

| Tình huống | HTTP status thường phù hợp | Hành vi consumer |
| --- | --- | --- |
| Không gửi credential đến resource được bảo vệ | `401 Unauthorized` | Bắt đầu luồng authentication theo hợp đồng |
| Bearer token hết hạn/không hợp lệ | `401 Unauthorized` | Xin token hợp lệ theo cơ chế; không retry vô hạn token cũ |
| Đã xác thực nhưng không có quyền action | `403 Forbidden` | Dừng hoặc điều chỉnh yêu cầu quyền; không coi refresh token là giải pháp tự động |
| Object thuộc tenant khác và policy muốn che tồn tại | `404 Not Found` có thể phù hợp | Không suy ra tài nguyên có/không có từ error detail |
| Token endpoint nhận `invalid_client` | Status và body theo OAuth token endpoint | Sửa client authentication/secret/registration; không dùng quy tắc API resource một cách máy móc |
| Token endpoint nhận `invalid_grant` | Status và body theo OAuth | Xử lý grant hết hạn/đã dùng/sai redirect; không lặp vô hạn |
| API bị quota giới hạn | `429 Too Many Requests` nếu áp dụng | Backoff/quota; không phải lỗi danh tính |
| Dependency xác thực tạm lỗi | `5xx` theo bản chất | Fail theo policy, retry có kiểm soát; không tự cho qua |

### 13.1. `401` và WWW-Authenticate

Ví dụ token không hợp lệ tại resource server:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="warehouse", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/authentication-failed",
  "title": "Không thể xác thực yêu cầu",
  "status": 401,
  "code": "AUTHENTICATION_FAILED"
}
```

`WWW-Authenticate` là phần quan trọng của HTTP authentication; body `code` trong ví dụ là **extension của Problem Details**, không thay thế challenge. Khi **không có credential**, bearer challenge không nên tự suy ra và công bố `invalid_token` như thể token đã được trình.

### 13.2. `403` không có nghĩa cần đăng nhập lại

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/insufficient-permission",
  "title": "Không được phép xác nhận bản giữ hàng",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION"
}
```

Nếu caller đã xác thực nhưng không có quyền đối với `res_8472`, việc refresh token thường **không cấp thêm quyền**. Client không được gửi lại liên tục, cũng không nên hiển thị cấu trúc nội bộ của tenant hoặc toàn bộ quyền bị thiếu nếu policy không cho phép.

### 13.3. Problem Details, retry và an toàn thông điệp

Với `application/problem+json` (RFC 9457), `type`/`title`/`status`/`detail` mô tả lỗi, còn `code` là field do ứng dụng tự định nghĩa. Client nên phân loại bằng HTTP status và code/type ổn định, **không parse câu chữ đã bản địa hóa**.

Error body không được chứa raw token, private key, client secret, stack trace nhạy cảm hoặc thông tin tenant khác. `requestId` có thể hỗ trợ tra log, nhưng không phải bằng chứng xác thực.

## 14. Cơ chế xác thực phải đi cùng phân quyền và kiểm toán

**Authentication** trả lời “bên gửi có bằng chứng hợp lệ cho danh tính nào?”. Nó không tự trả lời “được làm gì trên đối tượng nào?”.

Trong API kho:

```text
Authenticated client:
  sales-service, tenant-A

Requested action:
  confirm reservation res_8472

Authorization phải kiểm tra:
  - Scope/permission dành cho reservation.confirm
  - Tenant và warehouse của res_8472
  - Quyền của service hoặc user được ủy quyền
  - Trạng thái reservation và precondition/concurrency

Audit phải ghi:
  - Actor thực đã xác thực
  - Client/service và on-behalf-of nếu đã xác minh
  - Action, resource, tenant, outcome, requestId
```

Ngay cả **mTLS, DPoP hoặc JWT hợp lệ** cũng không tự ngăn **BOLA/IDOR** nếu API cho phép đổi ID đường dẫn để truy cập đơn của tenant khác.

### 14.1. Bảo vệ quyền từng tài nguyên

`GET /v1/reservations/res_8472` không được thành công chỉ vì token có scope `reservations:read`; server còn phải kiểm tra **res_8472 thuộc phạm vi quyền của principal**. ID không dễ đoán và mạng nội bộ cũng không thay thế kiểm tra này.

### 14.2. Audit theo actor thực và kết quả thực

Với M2M client credentials, audit thường ghi **service actor**. Với delegated user token, audit có thể ghi **user subject** và client/service đã hành động. Với webhook có chữ ký, audit ghi **source partner** sau khi verify signature, event ID và kết quả xử lý.

Một job async được nhận bằng `202 Accepted` phải được phân biệt với job đã **succeeded** hoặc **failed**. Retry và dedup không được ghi nhận thành hai giao dịch thành công độc lập khi nghiệp vụ chỉ commit một lần.

## 15. Khả năng vận hành: timeout, cache và sự cố identity provider

### 15.1. Không fail open khi validation không thực hiện được

Nếu introspection endpoint hoặc JWKS refresh gặp sự cố, resource API không nên tự động chấp nhận token chưa thể xác minh chỉ để giữ tỷ lệ `200` cao. Cần policy **fail closed** khi không thể xác thực, có cache/keys **đã được tin cậy và còn hiệu lực** theo giới hạn công bố, và lựa chọn dự phòng được thiết kế trước.

### 15.2. Cache token và authorization có giới hạn

Cache introspection/token validation có thể giảm latency nhưng cần xét:

- TTL, token expiry và cơ chế thu hồi; **không cache permit vượt chính sách thu hồi**.
- Issuer, audience, token fingerprint, client, subject và phạm vi quyền trong cache key theo thiết kế.
- Thay đổi role, tenant, quyền từng resource và dữ liệu nguồn.
- Tách môi trường/tenant và không tái sử dụng quyết định `permit` cho object khác.

**Cache authn không đồng nghĩa cache authz.** Token vẫn hợp lệ không có nghĩa vai trò hoặc quyền với reservation chưa đổi.

### 15.3. Tránh bão retry ở token endpoint

Khi nhiều worker cùng nhận `401` do token hết hạn, chúng có thể cùng xin token mới tạo tải đột biến. Với backend, cân nhắc cache token theo client/audience/scope, đồng bộ refresh hợp lý, jitter/backoff và giới hạn số lần thử. Với public client, tuân quy tắc refresh token rotation và không chia sẻ token qua nhiều user/session.

Một `POST` nghiệp vụ đã gửi và bị timeout **không được retry mù** chỉ vì xin được token mới. Authentication retry và transaction retry là hai vấn đề khác nhau; lệnh có side effect cần idempotency/đối soát.

### 15.4. Thay cơ chế xác thực có thể là breaking change

Chuyển API từ API key sang OAuth, từ static secret sang mTLS hoặc bắt buộc PKCE có thể đòi:

- SDK/client nâng cấp và môi trường deploy mới.
- Đăng ký client/issuer/audience, scope hoặc chứng thư.
- Cơ chế cấp và thu hồi credential.
- Thay đổi error handling, refresh và retry.
- Chuyển tiếp song song, kiểm thử hợp đồng và lộ trình hết hạn cơ chế cũ.

Không bật bắt buộc một header mới cho toàn bộ consumer mà không có kế hoạch, dù mục tiêu bảo mật là hợp lý.

## 16. Đặc tả OpenAPI và ví dụ ứng dụng

Giả sử Warehouse API phục vụ hai nhóm: **user-delegated clients** và **M2M service**. OpenAPI 3.1 có thể biểu diễn security scheme ở mức giao thức:

```yaml
openapi: 3.1.0
info:
  title: Warehouse API
  version: "1.0"
components:
  securitySchemes:
    userOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://auth.example.test/oauth2/authorize
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            reservations:read: Đọc reservation được phân quyền
            reservations:confirm: Xác nhận reservation được phân quyền
    serviceOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            inventory:read: Đọc tồn kho phục vụ tích hợp
    partnerApiKey:
      type: apiKey
      in: header
      name: X-API-Key
paths:
  /v1/reservations/{reservationId}:
    get:
      security:
        - userOAuth: [reservations:read]
      parameters:
        - name: reservationId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200": {description: Reservation được phép xem}
        "401": {description: Authentication không hợp lệ}
        "403": {description: Không đủ quyền trên reservation}
        "404": {description: Không tìm thấy hoặc không công bố đối tượng}
  /v1/inventory:
    get:
      security:
        - serviceOAuth: [inventory:read]
      responses:
        "200": {description: Kết quả tồn kho}
        "401": {description: Authentication không hợp lệ}
        "403": {description: Không đủ quyền}
```

Đây là **ví dụ rút gọn**: thiếu response schema, request payload, Problem Details, token endpoint error profile, pagination, timeout, idempotency và audit. Nó **không có nghĩa mọi API phải hỗ trợ cùng lúc ba scheme**, và `partnerApiKey` chưa được gắn với operation nào trong ví dụ.

Lưu ý quan trọng: OpenAPI khai báo OAuth flow và scopes, nhưng **không tự mô tả mọi ràng buộc PKCE, BFF session, client authentication method, mTLS hoặc object-level authorization**. Các phần đó cần tài liệu kiến trúc/đăng ký client và contract tests bổ sung.

### 16.1. Hồ sơ bảo mật theo từng consumer

| Consumer | Cách lấy credential | API chấp nhận | Quyền và audit |
| --- | --- | --- | --- |
| `sales-web` SPA | User Authorization Code + PKCE; hoặc qua BFF | User access token hoặc BFF session theo trust boundary | Tenant, reservation scope, actor user |
| `delivery-mobile` | Native Authorization Code + PKCE | Access token cho warehouse-api | Chỉ những đơn được phân công |
| `inventory-sync` worker | Client credentials + workload identity | Service access token có `inventory:read` | Actor workload, không giả danh user |
| `partner-erp` server | OAuth M2M/mTLS theo thỏa thuận | Access token/connection identity đủ quyền | Tenant riêng và audit theo đối tác |
| `billing-webhook` sender | Chữ ký per-partner + timestamp + event ID | Webhook signature được verify | Partner source, replay check, event outcome |

Mỗi hàng phải được xem như **profile hợp đồng**: thông tin đăng ký, môi trường, trust anchor, scopes, failure behavior, TTL, secret lifecycle, kiểm tra tenant và quyền đối tượng.

## 17. Kiểm thử lựa chọn cơ chế và ranh giới tin cậy

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| AUTH-01 | SPA bundle có `client_secret` | Phát hiện vi phạm; không phân phối bí mật dùng chung trong JS |
| AUTH-02 | Public client đăng nhập bằng Authorization Code + PKCE đúng | Code chỉ đổi được bằng verifier đúng và redirect đã đăng ký |
| AUTH-03 | PKCE verifier sai hoặc authorization code bị dùng lại | Token endpoint từ chối theo profile |
| AUTH-04 | OAuth callback có `state` không khớp | Client không chấp nhận callback |
| AUTH-05 | OIDC ID token được gửi thay access token cho warehouse-api | API từ chối nếu không phù hợp audience/profile |
| AUTH-06 | Native app cố dùng shared secret nhúng binary | Không coi secret là bằng chứng confidential client |
| AUTH-07 | Native app dùng browser hệ thống + redirect hợp lệ | Hoàn tất đăng nhập đúng app/session, bảo vệ PKCE/state |
| AUTH-08 | Device flow chưa được user chấp thuận | CLI không được cấp token; polling đúng khoảng quy định |
| AUTH-09 | Device flow được phê duyệt cho sai client/ngữ cảnh | Không cấp quyền ngoài ngữ cảnh đã xác minh |
| AUTH-10 | Scheduler dùng token nhân viên đã hết hạn | Không phụ thuộc user token; dùng workload identity M2M |
| AUTH-11 | Client credentials token mang audience API khác | Warehouse API từ chối |
| AUTH-12 | JWT chữ ký không hợp lệ hoặc thuật toán không cho phép | Resource API từ chối, không chỉ decode payload |
| AUTH-13 | Opaque token đã bị thu hồi | Introspection/cache theo policy từ chối trong giới hạn cam kết |
| AUTH-14 | Token hợp lệ nhưng thiếu scope action | `403` theo contract; không tự cấp thêm quyền |
| AUTH-15 | Scope đúng nhưng reservation thuộc tenant khác | Không cho truy cập; ngăn BOLA/IDOR |
| AUTH-16 | API key bị gửi trong URL query | Phát hiện sai profile; key phải được bảo vệ/luân chuyển nếu lộ |
| AUTH-17 | Cùng API key được dùng ở hai đối tác | Vi phạm nguyên tắc identity riêng; phát hiện và tách khóa |
| AUTH-18 | mTLS client có chứng thư sai issuer/identity hoặc hết hạn | Connection/client authentication bị từ chối |
| AUTH-19 | Client tự gửi header `X-Authenticated-User` | Gateway/service không coi đó là principal tin cậy |
| AUTH-20 | DPoP proof không khớp request/token hoặc bị replay | API từ chối nếu profile sender-constrained được bật |
| AUTH-21 | Webhook đúng body nhưng chữ ký sai | Từ chối, không cập nhật nghiệp vụ |
| AUTH-22 | Webhook đã ký bị gửi lại cùng event ID | Không tạo side effect trùng; audit đúng số giao dịch |
| AUTH-23 | Webhook có timestamp ngoài cửa sổ cho phép | Bị từ chối theo anti-replay policy |
| AUTH-24 | Webhook gửi JSON khác byte so với dữ liệu được ký | Chữ ký trên raw bytes không hợp lệ |
| AUTH-25 | Backend có token service nhưng body tự khai user admin | Không công nhận delegation chưa được xác minh |
| AUTH-26 | BFF có HttpOnly cookie nhưng thiếu bảo vệ CSRF | Kiểm tra cookie/CSRF và ngăn hành động cross-site không hợp lệ |
| AUTH-27 | Token/JWT/secret xuất hiện trong log | Redaction và xử lý rò rỉ theo policy; không lưu bí mật thô |
| AUTH-28 | JWKS/introspection endpoint tạm lỗi | Không tự fail open; cache/trust và response theo policy |
| AUTH-29 | Rotation client key đang triển khai dở | Giai đoạn chuyển tiếp và thu hồi hoạt động theo kế hoạch |
| AUTH-30 | Token hợp lệ nhưng audit actor lấy từ request body | Phát hiện nguồn actor sai, không gán danh tính giả |
| AUTH-31 | Nhiều worker cùng refresh token trước expiry | Không tạo bão token endpoint; đúng deadline/backoff |
| AUTH-32 | Một request POST đã commit nhưng client timeout | Retry theo idempotency/đối soát, không chỉ dựa vào token mới |

### 17.1. Given–When–Then

```text
AC-AUTH-01: Public client không có bí mật chung
Given SPA sales-web được phân phối tới trình duyệt
When  cấu hình đăng nhập được kiểm tra
Then  không có client_secret chung nhúng vào mã browser
And   authorization code flow dùng PKCE và redirect được đăng ký

AC-AUTH-02: Service identity đúng audience
Given inventory-sync là workload đã được cấp quyền inventory:read
When  worker gọi warehouse-api bằng access token của API khác
Then  warehouse-api từ chối xác thực token đó
And   không tiết lộ dữ liệu tồn kho hoặc thông tin tenant

AC-AUTH-03: Webhook được xác minh trước xử lý
Given webhook yêu cầu chữ ký và event ID theo hợp đồng
When  receiver nhận thông báo có chữ ký sai
Then  không xử lý nghiệp vụ
And   ghi nhận lỗi an toàn, không log secret hoặc full token

AC-AUTH-04: Scope không thay quyền theo đối tượng
Given principal có reservations:confirm nhưng thuộc tenant-A
When  principal yêu cầu xác nhận reservation của tenant-B
Then  request bị từ chối theo chính sách 403/404
And   reservation không thay đổi và audit phù hợp được ghi
```

Các test cần quan sát kết quả ở **resource server, token endpoint, database, queue, audit và gateway** trong môi trường được phép. Không chỉ kiểm tra response `401`/`403`; phải xác minh không có side effect trái quyền và không có credential bị rò.

## 18. Tình huống ra quyết định

### Tình huống 1 — “Cài secret trong mobile đã được obfuscate”

Team đề xuất nhúng cùng `client_secret` cho mọi bản Android/iOS và xem ứng dụng là confidential client.

**Hướng giải:** Không phù hợp. Bản cài được phân phối cho người dùng không thể bảo đảm giữ bí mật dùng chung. Dùng **public client với Authorization Code + PKCE** và cơ chế lưu token của OS; bảo vệ riêng quyền mỗi user/device và giảm phạm vi token.

### Tình huống 2 — “SPA cần gọi trực tiếp API”

Ứng dụng web thuần JavaScript phải đăng nhập người dùng và gọi API kho.

**Hướng giải:** Có thể dùng Authorization Code + PKCE cho SPA theo hỗ trợ của authorization server, nhưng phải quản lý token và bảo vệ XSS/redirect. Nếu rủi ro token trong browser quá cao hoặc có backend được quản lý, cân nhắc **BFF**; đổi lại phải bảo vệ session/CSRF và vận hành server.

### Tình huống 3 — “Cron job dùng token của quản trị viên”

Job chạy mỗi đêm dùng refresh token của nhân viên admin để đọc tồn kho.

**Hướng giải:** Đây là machine task. Dùng **workload identity/client credentials** với scope `inventory:read` và quyền riêng của job; audit theo workload. Tránh phụ thuộc vào vòng đời đăng nhập của một người.

### Tình huống 4 — “API key chung cho mọi đối tác”

Ba đối tác được phát cùng một key để gọi API tạo reservation.

**Hướng giải:** Không thể thu hồi/đo riêng một đối tác, và rủi ro lộ key lan rộng. Cấp identity/credential **riêng theo đối tác và môi trường**, giới hạn tenant, scope, quota, rotation; cân nhắc OAuth M2M/mTLS khi phù hợp.

### Tình huống 5 — “Webhook chỉ cần URL bí mật”

Endpoint webhook dùng một đường dẫn rất dài không đoán được, nhưng không xác minh chữ ký.

**Hướng giải:** URL có thể lộ qua config/log. Dùng **message signature** hoặc mTLS theo hợp đồng, timestamp và chống replay/dedup; xác thực sender trước khi xử lý event. URL khó đoán chỉ là lớp phụ.

### Tình huống 6 — “Token hợp lệ nên được đọc mọi đơn”

`warehouse-api` kiểm tra JWT đúng chữ ký và có scope `reservations:read`, rồi trả đơn theo ID bất kỳ.

**Hướng giải:** Authentication đúng nhưng **authorization thiếu kiểm tra tài nguyên/tenant**. Phải kiểm tra object-level access và field-level permissions. Đó là lỗi BOLA/IDOR dù token hoàn toàn hợp lệ.

### Tình huống 7 — “Không có mạng tới authorization server thì chấp nhận”

Khi introspection lỗi, API dự định bỏ qua kiểm tra token trong vài phút.

**Hướng giải:** Không fail open. Có thể dùng cache kết quả/khóa **đã tin cậy và còn hạn theo policy**, nhưng token không xác minh được phải bị từ chối hoặc có cơ chế xử lý sự cố được phê duyệt rõ. Độ tin cậy vận hành không được đổi lấy bỏ qua authentication.

### Tình huống 8 — “Mobile dùng ID token để gọi API”

Ứng dụng đăng nhập OIDC và gửi ID token cho `warehouse-api` vì nó chứa `sub` của user.

**Hướng giải:** ID token dành cho client xác minh đăng nhập, không mặc nhiên là access token của API. Xin và dùng **access token có audience/scope phù hợp**; resource server xác minh đầy đủ rồi kiểm tra quyền theo tài nguyên.

### Tình huống 9 — “CLI không có browser”

Một thiết bị kho không thể mở trang đăng nhập nhưng nhân viên có smartphone.

**Hướng giải:** Nếu provider hỗ trợ và user thực sự tham gia, cân nhắc **Device Authorization Grant** với trang activation đáng tin, user code có hạn và polling đúng chính sách. Nếu thiết bị là daemon hoàn toàn tự động, cần danh tính thiết bị/workload riêng thay vì device flow buộc người dùng xác nhận mỗi lần.

### Tình huống 10 — “mTLS xác thực service, nhưng request mang userId lạ”

`sales-service` đã xác thực mTLS và gửi `onBehalfOf: admin-01`.

**Hướng giải:** mTLS xác thực service, không xác thực user được tự khai. Phân biệt **service-authorized command** với **user delegation được xác minh**; không nâng quyền bằng field request. Audit ghi đúng actor/service và context đã xác minh.

## 19. Checklist chọn và vận hành cơ chế xác thực

1. **Loại client:** browser, BFF, native, CLI, IoT, service, batch hay webhook? Ai kiểm soát runtime?
2. **Đối tượng xác thực:** user, confidential client, workload, thiết bị hay nguồn event? Có cần delegation?
3. **Khả năng giữ bí mật:** có nhúng shared secret vào môi trường không thể bảo vệ không?
4. **Luồng phù hợp:** Authorization Code + PKCE, BFF session, device flow, client credentials, mTLS, signature hoặc API key có được chọn đúng mục đích?
5. **OIDC/OAuth:** có phân biệt ID token, access token, client ID, client authentication và scope?
6. **Token validation:** issuer, audience, signature/introspection, hạn, binding và claims có được xác minh?
7. **Bảo vệ phiên:** redirect URI, PKCE, state/nonce theo profile, CSRF, XSS và cookie/session có được xử lý?
8. **Chống replay:** webhook/event signing, timestamp, nonce, event ID, DPoP/mTLS binding có được triển khai thật?
9. **Secret lifecycle:** provisioning, storage, TLS, rotation, revoke, log redaction và incident response đã có?
10. **Authorization:** có kiểm tra action, resource, tenant, field và trạng thái, thay vì tin scope đơn lẻ?
11. **Audit:** có ghi actor thực, client, on-behalf-of đã xác minh, resource, outcome và correlation ID?
12. **Độ tin cậy:** auth service lỗi, JWKS rotation, introspection cache, token refresh và retry được xử lý không fail open?
13. **Tương thích:** migration cơ chế cũ, thay scheme/scope/challenge hoặc yêu cầu MFA có lộ trình?
14. **Kiểm thử:** có test đánh cắp/giả mạo credential, sai audience, replay, cross-tenant, webhooks và token leakage?

## Ghi nhớ

**Chọn cơ chế xác thực bắt đầu bằng việc xác định client chạy ở đâu và có thể chứng minh điều gì một cách đáng tin cậy.** SPA/native thường là **public client**, nên dùng luồng người dùng như **Authorization Code + PKCE** khi phù hợp; web backend/BFF có thể bảo vệ credential và session; service tự động thường cần **workload identity hoặc client credentials**; webhook cần **xác minh nguồn và chống replay**; API key có thể phù hợp với những tích hợp được giới hạn nhưng không tự thay thế danh tính người dùng hay quyền trên tài nguyên.

Dù cơ chế nào được chọn, **authentication chỉ xác lập danh tính đáng tin của caller**. Quyền thực hiện hành động vẫn phải được kiểm tra trên từng tài nguyên và tenant; credential cần có vòng đời cấp phát–bảo vệ–thu hồi; sự kiện cần được kiểm toán và lỗi HTTP phải có hợp đồng rõ. Kết hợp đúng **loại client, mức tin cậy và rủi ro nghiệp vụ** mới giúp các hệ thống tích hợp mở rộng mà không đánh đổi bảo mật, độ tin cậy và khả năng tương thích.
