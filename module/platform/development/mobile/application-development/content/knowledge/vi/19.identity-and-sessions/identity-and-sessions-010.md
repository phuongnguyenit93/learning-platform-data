# Xử lý trạng thái xác thực khi thiết bị mất mạng

> **Chương:** Danh tính và phiên  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, sử dụng SDK gốc, quản lý vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **xác thực danh tính (authentication)**, **phân quyền (authorization)**, **phiên máy chủ**, **khóa mở dữ liệu cục bộ** và **trạng thái mạng**.
2. Giải thích tại sao **mất mạng**, **access token hết hạn**, **refresh token bị thu hồi**, **HTTP 401/403**, **timeout** và **đăng xuất** phải dẫn đến các trạng thái khác nhau.
3. Thiết kế máy trạng thái cho **đã xác minh trực tuyến**, **ngoại tuyến có giới hạn**, **đang kiểm tra lại phiên**, **cần đăng nhập lại**, **bị khóa dữ liệu** và **đăng xuất**.
4. Thiết lập rõ các quyền **chỉ xem**, **chỉnh sửa nháp**, **xếp hàng chờ đồng bộ** và **thao tác bắt buộc xác minh trực tuyến** khi không có mạng.
5. Bảo vệ access/refresh token và dữ liệu theo tài khoản bằng Android Keystore hoặc iOS Keychain cùng kho dữ liệu đã có cơ chế bảo vệ phù hợp.
6. Viết state holder/repository dùng Kotlin Coroutines/StateFlow hoặc Swift Concurrency/SwiftUI để hiển thị thông điệp phiên chính xác và xử lý refresh/reconnect bất đồng bộ.
7. Xây luồng **logout offline**, **đổi tài khoản**, **quyền bị thu hồi trong lúc ngoại tuyến**, **đồng bộ an toàn** và tránh kết quả request cũ ghi lên phiên mới.
8. Kiểm thử có kiểm soát bằng fake clock, fake network, fake auth backend và ma trận tình huống thực tế trên thiết bị Android/iPhone.

## 1. Tình huống mở đầu: mất mạng khi đang kiểm tra phiếu bảo trì

Một nhân viên đang sử dụng ứng dụng bảo trì trên điện thoại. Trước khi tới hiện trường, họ đã đăng nhập qua mạng và ứng dụng đã lưu những phiếu được phép dùng offline theo chính sách của tổ chức.

Tại khu vực mất sóng:

- Người dùng mở ứng dụng và muốn xem phiếu **#42** đã được tải về.
- Access token đã hết thời hạn theo thông tin token.
- Ứng dụng không thể liên hệ máy chủ để refresh token hoặc kiểm tra quyền.
- Người dùng muốn sửa ghi chú và lưu bản nháp trên thiết bị.
- Một quản trị viên có thể đã thay đổi quyền tài khoản trên server nhưng điện thoại chưa biết điều đó.

Những phản hồi sai thường gặp:

> **“Bạn đã bị đăng xuất.”** — Chỉ vì access token hết hạn trong lúc không có mạng, chưa chắc server đã chấm dứt phiên.

> **“Bạn vẫn đăng nhập và có toàn quyền.”** — Khi chưa kiểm tra lại server, ứng dụng không thể xác nhận quyền hiện tại.

> **“Đã đồng bộ thành công.”** — Không có kết nối và chưa có server acknowledgment thì không thể khẳng định đã đồng bộ.

Phản hồi đúng phải dựa trên **chính sách offline đã được cho phép**:

> **“Bạn đang ngoại tuyến. Có thể xem dữ liệu đã lưu và lưu bản nháp trên thiết bị. Chưa thể kiểm tra trạng thái tài khoản và quyền hiện tại.”**

Nhưng nếu hệ thống đòi xác minh online trước khi xem dữ liệu nhạy cảm, ứng dụng phải **khóa truy cập** và hướng dẫn kết nối lại. Không phải mọi ứng dụng đều được phép có chế độ offline.

### Phạm vi giả định

Ví dụ xuyên suốt sử dụng **phiếu bảo trì thiết bị**, không phải hệ thống ngân hàng/y tế. Quy tắc offline, thời hạn và ID tài khoản được đề xuất để học cách thiết kế; một sản phẩm thật phải dựa trên yêu cầu bảo mật, hợp đồng backend, thời hạn lưu trữ và phân quyền của tổ chức.

## 2. Năm khái niệm phải tách biệt

| Khái niệm | Bằng chứng/chức năng | Không được suy ra |
|---|---|---|
| **Authentication** | Máy chủ xác minh danh tính người dùng qua luồng đăng nhập hợp lệ | Không tự đồng nghĩa được phép sửa mọi phiếu |
| **Authorization** | Máy chủ và chính sách xác định quyền với tài nguyên/thao tác | Token có chữ ký hợp lệ không chứng minh quyền chưa bị thu hồi |
| **Session** | Quan hệ phiên/token/grant giữa client và hệ thống danh tính | Còn cache profile không chứng minh phiên vẫn active |
| **Local device unlock** | Người đang cầm máy vượt qua khóa thiết bị/biometrics hoặc khóa ứng dụng | Không xác thực tài khoản mới với máy chủ |
| **Connectivity** | Thiết bị có đường truy cập tới dịch vụ cần thiết hay không | Có Wi-Fi không đồng nghĩa API đăng nhập đang hoạt động |

**“Đã từng đăng nhập” không bằng “hiện được server xác nhận”.** Đây là nguyên tắc quan trọng nhất của bài.

### Xác thực và phân quyền theo thời gian

~~~text
08:00  Server xác minh user A và quyền xem phiếu #42.
08:10  Thiết bị offline.
09:00  Admin thu hồi quyền user A trên server.
09:05  Thiết bị vẫn offline nên chưa nhận được thay đổi.
09:30  Thiết bị online và kiểm tra lại quyền.
~~~

Trong khoảng 09:00–09:30, thiết bị **không có tri thức đáng tin cậy về quyền mới**. Một local cache hoặc chữ ký JWT hợp lệ không thay thế yêu cầu xác minh mới nếu business policy cần trạng thái quyền hiện hành.

## 3. Đăng nhập offline là một yêu cầu khác với sử dụng dữ liệu offline

Hai yêu cầu thường bị trộn:

**A. Người dùng đã đăng nhập online trước đó, nay mất mạng.** App có thể được thiết kế để cho truy cập cục bộ với giới hạn, dựa trên cơ chế bảo vệ dữ liệu và chính sách offline đã xác lập khi online.

**B. Người dùng lần đầu mở app chưa từng đăng nhập, muốn xác thực tài khoản với server trong lúc offline.** App thường **không thể xác thực một tài khoản máy chủ mới** khi không có đường liên lạc đáng tin cậy, trừ khi sản phẩm được thiết kế đặc biệt với cơ chế xác thực ngoại tuyến được cấp trước, có giới hạn và đã được đánh giá bảo mật.

Không xây “offline login” bằng cách lưu mật khẩu hoặc so khớp mật khẩu nhập với bản plaintext/hash tự đặt trong app.

### Bảng quyết định sơ bộ

| Tình huống | Có thể cho phép gì? | Không được khẳng định |
|---|---|---|
| Cài app lần đầu, chưa enrollment | Hiện trang kết nối để đăng nhập online | Đã xác thực tài khoản server |
| Đã xác minh online, local offline grant còn hợp lệ theo policy | Xem dữ liệu/soạn nháp được phép offline | Quyền server chắc chắn chưa đổi |
| Access token đã hết hạn, nhưng thiết bị mất mạng | Tiếp tục offline có điều kiện nếu policy cho phép | Access token tự được gia hạn |
| Refresh token bị server từ chối sau reconnect | Chặn thao tác online, yêu cầu đăng nhập lại | Mất mạng vẫn là nguyên nhân |
| User chủ động logout offline | Khóa dữ liệu phiên cũ trên thiết bị ngay | Server đã thu hồi phiên khi chưa gửi yêu cầu |
| Không có local data/khóa không mở được | Hiển thị lỗi tương ứng, hướng khắc phục | Offline chắc chắn có dữ liệu để xem |

## 4. Threat model cho phiên khi mất mạng

Trước khi thiết kế offline UX, đặt câu hỏi **ai có thể làm gì trên thiết bị**.

### Những nguy cơ chính

- Thiết bị bị mất hoặc người khác dùng chung sau khi nhân viên rời khỏi.
- Người dùng A đăng xuất, B đăng nhập nhưng DB/cache/worker còn dữ liệu A.
- Phiên bị thu hồi trên server trong lúc điện thoại không thể kiểm tra.
- Đồng hồ thiết bị bị đổi để kéo dài thời hạn offline.
- Access token/refresh token bị đưa vào log, backup hoặc HTTP cache.
- Thay đổi phiếu offline được gửi bằng tài khoản B thay vì tài khoản A.
- Request xác thực cũ trả về muộn và ghi đè trạng thái phiên mới.
- Dữ liệu đã hiển thị offline bị screenshot/OS snapshot hoặc debug logging thu thập ngoài ý muốn.

### Biện pháp theo lớp

1. **Policy máy chủ**: quyền offline được cấp trước khi mất kết nối và giới hạn phạm vi/thời hạn.
2. **Storage/crypto**: token và dữ liệu được bảo vệ bằng cơ chế phù hợp với hệ điều hành.
3. **App state**: phân biệt online verified, offline limited, locked, reauth required.
4. **Account scope**: mỗi entity/queue/token có owner; account switch cách ly.
5. **Server enforcement**: mọi thao tác đồng bộ được server xác thực/phân quyền lại.
6. **Observability**: log trạng thái kỹ thuật an toàn, không log bí mật.

Một app client có thể bị can thiệp trên thiết bị bị compromise. **Offline policy trên client không phải ranh giới bảo mật tuyệt đối**; thao tác server vẫn phải được server kiểm soát, và dữ liệu cực kỳ nhạy cảm có thể cần cấm lưu/đọc offline.

## 5. Đề xuất mô hình trạng thái phiên

Không dùng một Boolean **isLoggedIn** để biểu diễn tất cả các tình huống.

~~~mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> Authenticating: Yêu cầu đăng nhập online
    Authenticating --> OnlineVerified: Server xác nhận phiên/quyền
    Authenticating --> SignedOut: Thất bại hoặc user hủy
    OnlineVerified --> OfflineLimited: Mất khả năng xác minh + policy cho phép
    OnlineVerified --> Revalidating: Trở lại foreground / refresh theo policy
    OfflineLimited --> Revalidating: Có đường tới auth service
    OfflineLimited --> LocalLocked: Hết grant offline / khóa thiết bị
    Revalidating --> OnlineVerified: Server xác nhận hợp lệ
    Revalidating --> OfflineLimited: Lỗi kết nối tạm và offline grant còn hợp lệ
    Revalidating --> ReauthRequired: Refresh/revalidation bị từ chối
    ReauthRequired --> Authenticating: Đăng nhập lại
    LocalLocked --> Revalidating: Mở khóa + có mạng
    OnlineVerified --> SignedOut: Logout
    OfflineLimited --> SignedOut: Logout local
    ReauthRequired --> SignedOut: Xóa phiên local
~~~

**Sơ đồ mang tính khái niệm**, không ép implementation phải có đúng các class này. Một app có thể thêm trạng thái Uninitialized/Restoring, AccountSwitching, Revoked hoặc PendingServerLogout.

### Ý nghĩa từng trạng thái

| State | Tri thức của app | Quy tắc UI |
|---|---|---|
| **SignedOut** | Không có phiên local được chấp nhận | Màn hình đăng nhập |
| **Authenticating** | Đang thực hiện đăng nhập online | Loading, không khẳng định thành công |
| **OnlineVerified** | Server vừa xác nhận theo điều kiện/tuổi xác minh của policy | Cho phép tính năng đúng quyền |
| **OfflineLimited** | Có local grant từ lần online trước, hiện chưa xác minh được server | Chỉ chức năng được phép offline |
| **Revalidating** | Đang thử refresh/kiểm tra trạng thái | Có thể giữ UI an toàn, không tự nói “Đã xác minh” |
| **LocalLocked** | Không còn điều kiện giải mã/truy cập hoặc grant offline hết hạn | Khóa dữ liệu, hướng mở khóa/kết nối |
| **ReauthRequired** | Có tín hiệu xác thực không còn hợp lệ | Yêu cầu online sign-in; dừng request của phiên cũ |

Một lỗi timeout khi **Revalidating** không tự tạo trạng thái ReauthRequired. Ngược lại, phản hồi đáng tin cậy **invalid_grant/refresh token revoked** không được chuyển thành OfflineLimited chỉ vì thiết bị vẫn có dữ liệu.

## 6. Ma trận quyền của chế độ offline

Thiết kế quyền theo **capability**, không theo câu “đã login thì làm mọi thứ”.

| Tác vụ | OnlineVerified | OfflineLimited khi có grant phù hợp | Khi chưa có grant / cần reauth |
|---|---|---|---|
| Xem phiếu đã tải về | Theo quyền và policy server | Có thể cho xem local có giới hạn | Khóa/ẩn |
| Xem phiếu chưa tải về | Gọi API đúng quyền | Không thể tự lấy data mới | Không có dữ liệu |
| Sửa ghi chú thành bản nháp local | Theo quyền | Có thể cho soạn nháp nếu được cấp trước | Không ghi như bản đã được phê duyệt |
| Xóa/chốt phiếu có hậu quả lớn | Cần điều kiện nghiệp vụ và server | Thường yêu cầu online, trừ hợp đồng offline đặc biệt | Không cho thực hiện |
| Đổi mật khẩu/cập nhật MFA | Xác minh máy chủ theo policy | Không thực hiện offline | Yêu cầu online |
| Xem/sửa phân quyền người khác | Theo quyền server hiện hành | Không suy quyền từ bản cache | Chặn |
| Đọc token/refresh token | Tầng bảo mật của app, không lộ UI | Không đưa token ra UI | Không đưa token ra UI |
| Đồng bộ thao tác pending | Cần server ack và authz | Queue local, chưa đồng bộ | Không upload đến khi xác thực lại |
| Đăng xuất khỏi thiết bị | Có thể xóa session local và yêu cầu revoke | **Phải cho logout local ngay** | Giữ ở signed out |

Cột OfflineLimited là **quyền có điều kiện**: phụ thuộc server-issued offline entitlement, quy định doanh nghiệp, trạng thái thiết bị, thời hạn và dữ liệu đang lưu. Không mặc định mọi phiếu đều được phép sửa offline.

## 7. Điều kiện để mở chế độ ngoại tuyến

Một policy rõ ràng có thể yêu cầu đồng thời:

1. Người dùng đã hoàn tất **đăng nhập online hợp lệ** trên thiết bị này.
2. Có **offline capability/grant** đã được cấp trước, đúng tài khoản và đúng thiết bị theo thiết kế.
3. Grant chưa hết thời hạn theo cơ chế thời gian thích hợp.
4. Người dùng đã **mở khóa dữ liệu cục bộ** theo policy, ví dụ mã thiết bị hoặc biometrics.
5. Dữ liệu trong kho local được phép lưu và xem khi offline.
6. Người dùng chưa thực hiện logout local.
7. App chưa nhận tín hiệu tin cậy rằng phiên/grant đã bị thu hồi.
8. Chỉ tác vụ đã được whitelist cho offline mới hoạt động.

Nếu thiếu một điều kiện bắt buộc, **không** chuyển sang OfflineLimited chỉ vì app tìm thấy một profile cache có tên người dùng.

### Ví dụ một offline grant có giới hạn

Một tổ chức có thể phát hành một **entitlement ngoại tuyến ký số** giới hạn:

~~~json
{
  "grantId": "g-42",
  "accountId": "worker-A",
  "deviceBinding": "device-key-ref",
  "allowedCapabilities": ["read_cached_tickets", "draft_notes"],
  "issuedAt": "2026-12-15T01:00:00Z",
  "expiresAt": "2026-12-15T09:00:00Z"
}
~~~

Đây là **dữ liệu JSON giả định**, không phải một tiêu chuẩn JWT/OAuth bắt buộc. Một entitlement thật cần chữ ký/kiểm tra xác thực, ràng buộc audience/issuer/device phù hợp, cơ chế lưu khóa tin cậy, expiry và chính sách revocation. Không chấp nhận JSON tự sửa ở client làm chứng cứ có quyền.

### Quan trọng với trạng thái revoke

Ngay cả grant đã ký và chưa hết hạn **không biết được việc vừa bị revoke ở server trong lúc mất mạng**, trừ khi có cơ chế kiểm tra/đồng bộ riêng. Đó là lý do online revalidation phải diễn ra trước khi cho phép những thao tác cần quyền hiện hành.

## 8. Access token, refresh token và phiên máy chủ

Một hệ thống dùng OAuth 2.0/OIDC thường có các token với vai trò khác nhau:

| Thành phần | Dùng để | Những điều không nên làm |
|---|---|---|
| **Access token** | Gọi API tài nguyên trong phạm vi quyền token và policy server | Dùng như mật khẩu/khóa giải mã local mặc định |
| **Refresh token** | Xin access token mới theo chính sách auth server | Đưa vào query URL, log, analytics hoặc HTTP cache |
| **ID token** (OIDC) | Truyền thông tin về phiên xác thực tới client hợp lệ | Dùng thay access token để gọi API |
| **Server session/cookie** | Trạng thái phiên theo thiết kế hệ thống | Coi cookie còn trên máy là server chắc chắn chấp nhận |
| **Offline grant riêng** | Quyền truy cập cục bộ hạn chế theo policy | Coi là quyền online hiện hành |

### Khi access token hết hạn trong lúc mất mạng

- Không thể refresh qua network lúc đó.
- Không được tự sửa trường exp, ký lại token bằng khóa tự tạo hoặc tiếp tục dùng token hết hạn để gọi API.
- Nếu policy cho phép, UI chuyển sang **OfflineLimited** cho dữ liệu local, **không** gọi nó là session online verified.
- Nếu policy không cho phép, khóa vùng dữ liệu hoặc yêu cầu kết nối lại.

### Khi refresh token bị thu hồi

Nếu server phản hồi đáng tin cậy rằng refresh token không hợp lệ/đã bị thu hồi (ví dụ lỗi OAuth **invalid_grant** theo contract):

- Không retry vô hạn cùng refresh token.
- Vô hiệu ngữ cảnh xác thực online của account.
- Đóng băng/hủy các network operations cũ.
- Yêu cầu đăng nhập lại qua luồng hợp lệ.
- Xử lý dữ liệu local/pending theo chính sách bảo mật và giữ lại có kiểm soát, **không tự upload dưới tài khoản khác**.

**Không phải mọi 401 đều đồng nghĩa account đã bị thu hồi.** Một 401 có thể do access token hết hạn, token không được gửi hoặc server policy khác. Phải dùng hợp đồng auth service, refresh flow và phân biệt kết quả đáng tin cậy với lỗi kết nối.

## 9. Luồng đăng nhập online của native mobile app

Với một app Android/iOS dùng OAuth 2.0/OIDC theo mô hình người dùng, thông thường ưu tiên **Authorization Code Flow + PKCE** qua trình duyệt/authorization session của hệ điều hành, theo yêu cầu nhà cung cấp danh tính.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Native app
    participant B as System browser/auth session
    participant AS as Authorization server
    participant API as Resource API
    U->>APP: Chọn Đăng nhập
    APP->>B: Mở authorize + PKCE/state/nonce phù hợp
    B->>AS: Xác thực qua kênh hệ thống
    AS-->>B: Authorization code theo redirect đã đăng ký
    B-->>APP: Deep link/callback hợp lệ
    APP->>AS: Đổi code + code_verifier theo OAuth
    AS-->>APP: Tokens và metadata được phép
    APP->>API: Gọi API bằng access token
    API-->>APP: Xác minh quyền/tài nguyên
    APP->>APP: Lưu phiên bảo mật + offline data policy
~~~

- **PKCE** hạn chế nguy cơ interception authorization code ở public client.
- **state** và với OIDC **nonce** được dùng theo contract để phòng các tấn công liên quan redirect/replay.
- Dùng cơ chế browser được nền tảng hỗ trợ thay vì tự thu mật khẩu của provider trong WebView không kiểm soát.
- Kiểm tra redirect URI, issuer, audience, chữ ký/token validation theo library/provider phù hợp.
- Không tự xây một biến **isAuthenticated=true** vì nhận một deep link bất kỳ.

### Offline không phải OAuth login lần thứ hai

Sau khi đã xác thực online, app có thể ghi nhận offline grant/entitlements và local data. Khi offline, chỉ **mở khóa local data** trong phạm vi được cấp, không tạo một authorization code/access token mới từ kết quả biometrics.

## 10. Thời gian token, offline grant và đồng hồ thiết bị

Thời hạn access token và thời hạn cho phép xem offline **không nhất thiết giống nhau**.

Ví dụ:

~~~text
08:00  Online verified.
08:15  Access token expires.
16:00  Offline capability expires theo policy minh họa.
08:20  Offline: app có thể xem bản nháp nếu grant còn hiệu lực.
08:20  Không thể gọi protected API với token đã hết hạn.
16:01  Offline capability đã hết hạn: khóa local access theo policy.
~~~

Các mốc này chỉ minh họa. Không suy rằng một access token hết hạn lúc 08:15 khiến local database bị xóa hoặc khiến tổ chức phải cho xem offline tới 16:00.

### Đồng hồ bị chỉnh lùi

Nếu kiểm tra một grant bằng thời gian hệ thống thuần túy:

~~~text
if (deviceWallClock < offlineGrantExpiresAt) {
    allowOfflineAccess()
}
~~~

kẻ có quyền điều chỉnh đồng hồ hoặc app bị can thiệp có thể cố kéo dài quyền truy cập. **Đồng hồ trên thiết bị không phải chứng cứ bảo mật tuyệt đối.**

Các lựa chọn tùy độ rủi ro:

- Offline grant ngắn hạn và ràng buộc thiết bị, chỉ cấp sau online verification.
- Bảo vệ khóa local bằng phần cứng và xác thực người dùng khi cần.
- Theo dõi thời gian theo server, monotonic elapsed time khi session đang chạy và dấu hiệu rollback, biết rằng monotonic uptime không thay thế clock tin cậy qua reboot.
- Cấm offline access với tài nguyên mà offline authorization không thể được bảo đảm đủ mức yêu cầu.
- Luôn kiểm tra quyền server khi reconnect trước khi thao tác có hậu quả.

**Không tự gọi đây là “chống giả mạo tuyệt đối”**. Client do người dùng kiểm soát không thể thay thế server enforcement.

## 11. Biometric unlock không phải server authentication

Android **BiometricPrompt** hoặc iOS **LocalAuthentication** có thể cho người dùng xác nhận sự hiện diện, mở một khóa được bảo vệ hoặc tiếp tục trong ứng dụng. Nó **không** chứng minh:

- Tài khoản server vẫn đang active.
- Role của user chưa bị admin thay đổi.
- Refresh token chưa bị revoke.
- Một pending operation sẽ được server chấp nhận.
- Dữ liệu cũ chưa bị đổi bởi người dùng khác.

### Dùng biometrics đúng vai trò

1. Người dùng phải từng hoàn tất online authentication/enrollment theo policy.
2. Local encryption key/token được giữ trong Keystore/Keychain với access control thích hợp.
3. Prompt chỉ giải khóa local capability đã có; không phát hành đặc quyền mới.
4. Khi app trở lại online, vẫn thực hiện xác minh phiên và quyền server.
5. Không dùng trạng thái “biometrics success” để bỏ qua kết quả revoke/re-auth cần thiết.

**Bẫy:** hiển thị “Đã xác thực với máy chủ” sau khi cảm biến vân tay thành công trong lúc offline là thông điệp sai.
## 12. Android: lưu token và dữ liệu phiên ở tầng phù hợp

Trên Android, cần tách:

- **Access/refresh token:** bí mật xác thực, bảo vệ bằng Android Keystore hoặc một thư viện/thiết kế lưu bí mật được đánh giá phù hợp.
- **Offline grant/metadata:** chỉ lưu khi được phép, đảm bảo integrity và device/account binding.
- **Dữ liệu phiếu:** database/file có chính sách mã hóa, phân vùng tài khoản, sao lưu/retention thích hợp.
- **UI state:** ViewModel, SavedStateHandle/rememberSaveable cho dữ liệu nhỏ theo vòng đời; không thay kho bền vững.
- **Pending sync queue:** record bền vững có owner và operation ID, không nằm trong Activity.

### 12.1. Android Keystore dùng để làm gì?

**Android Keystore** cho phép tạo/giữ khóa mật mã theo khả năng của thiết bị/hệ điều hành, và có thể ràng buộc thao tác với điều kiện xác thực người dùng khi được cấu hình. Khóa Keystore **không tự lưu access token hoặc mã hóa toàn bộ Room database**; app cần xây lớp mã hóa/giải mã và quản lý key/IV/version/backup theo hợp đồng.

Một đoạn tạo khóa AES-GCM minh họa:

~~~kotlin
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

fun getOrCreateLocalAesKey(alias: String): SecretKey {
    val keyStore = KeyStore.getInstance("AndroidKeyStore")
    keyStore.load(null)

    val existing = keyStore.getKey(alias, null)
    if (existing is SecretKey) return existing

    val generator = KeyGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_AES,
        "AndroidKeyStore"
    )

    val spec = KeyGenParameterSpec.Builder(
        alias,
        KeyProperties.PURPOSE_ENCRYPT or
            KeyProperties.PURPOSE_DECRYPT
    )
        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
        .setEncryptionPaddings(
            KeyProperties.ENCRYPTION_PADDING_NONE
        )
        .setKeySize(256)
        .build()

    generator.init(spec)
    return generator.generateKey()
}
~~~

**Giới hạn đoạn code:** chỉ tạo/lấy khóa; chưa triển khai AES-GCM encrypt/decrypt, IV ngẫu nhiên cho mỗi lần mã hóa, tag xác thực, format lưu trữ hoặc key rotation. Không coi nó là một bộ lưu token hoàn chỉnh. Đối với bí mật thật, cần thiết kế và kiểm thử toàn chu trình lưu/khôi phục/xóa cùng chuyên gia bảo mật và các Android API phiên bản đang dùng.

### 12.2. Xác thực người dùng khi truy cập khóa

Một khóa Keystore có thể được cấu hình yêu cầu user authentication bằng các tham số hệ thống hỗ trợ. Nhưng nếu app đồng thời yêu cầu **worker nền đọc refresh token khi thiết bị đang khóa**, một khóa chỉ mở khi có biometrics tương tác có thể khiến worker không truy cập được.

Đây là **tradeoff bảo mật và khả dụng** cần thiết kế:

| Loại tài nguyên | Cách cân nhắc |
|---|---|
| Khóa để xem hồ sơ nhạy cảm | Có thể yêu cầu user presence cho mỗi lần mở |
| Token cho đồng bộ nền | Cần policy bảo vệ và availability thích hợp, không ép prompt vô hình |
| Tệp đính kèm khách hàng | Có thể cần mã hóa riêng và giới hạn trong foreground |
| Device credential/biometrics | Dùng BiometricPrompt theo loại auth được phép, không tự xây dialog giả |

**Android DataStore và SharedPreferences thông thường không tự trở thành kho bí mật mã hóa**. Đừng lưu refresh token plaintext vào bất cứ nơi nào chỉ vì nó nằm trong app sandbox.

### 12.3. Android backup và mất thiết bị

Nếu backup phục hồi ciphertext trên máy khác mà Keystore key không được chuyển theo, dữ liệu có thể không giải mã được. Cần cấu hình backup/data extraction rules phù hợp và có kế hoạch **khôi phục bằng đăng nhập lại** thay vì hứa token ngoại tuyến sẽ luôn được mang sang thiết bị mới.

## 13. Kotlin: mô hình state không nhập nhằng

Ví dụ state holder cho phiên:

~~~kotlin
import java.time.Instant

sealed interface SessionState {
    data object SignedOut : SessionState
    data object Checking : SessionState

    data class OnlineVerified(
        val accountId: String,
        val verifiedAt: Instant
    ) : SessionState

    data class OfflineLimited(
        val accountId: String,
        val lastVerifiedAt: Instant,
        val grantExpiresAt: Instant
    ) : SessionState

    data class LocalLocked(
        val reason: String
    ) : SessionState

    data class ReauthRequired(
        val accountId: String
    ) : SessionState
}
~~~

**State OnlineVerified không có nghĩa tất cả permission checks được bỏ qua.** Backend vẫn là nơi thực thi quyền với request. State chỉ mô tả mức độ xác minh của phiên mà UI được phép giả định, theo độ mới của lần kiểm tra.

**State OfflineLimited không có access token hợp lệ ngầm định.** Nó chỉ cho phép những thao tác local được policy cấp trước.

### Không dùng Boolean isAuthenticated cho tất cả

Nếu viết:

~~~kotlin
// PHẢN VÍ DỤ:
val isAuthenticated =
    tokenStore.hasAnyToken() || profileCache.exists()
~~~

thì token hết hạn/đã thu hồi hoặc profile thuộc account khác vẫn có thể làm biểu thức trả true. Một UI dựa vào Boolean này có thể cho vào màn hình không nên mở hoặc báo sai mức tin cậy.

## 14. Kotlin: policy kiểm tra capability ngoại tuyến

Ta thiết kế phép kiểm tra thuần, dễ unit test. **VerifiedOfflineGrant** trong ví dụ là dữ liệu **đã được tầng bảo mật xác minh chữ ký/issuer/audience/device binding trước khi truyền vào**; nó không phải bất kỳ JSON nào app tự nhận từ local storage.

~~~kotlin
import java.time.Instant

enum class OfflineCapability {
    READ_CACHED_TICKET,
    EDIT_LOCAL_DRAFT
}

data class VerifiedOfflineGrant(
    val accountId: String,
    val issuedAt: Instant,
    val expiresAt: Instant,
    val capabilities: Set<OfflineCapability>
)

enum class OfflineDenial {
    NO_GRANT,
    WRONG_ACCOUNT,
    LOCKED,
    SIGNED_OUT,
    NOT_YET_VALID,
    EXPIRED,
    CAPABILITY_DENIED
}

sealed interface OfflineDecision {
    data object Allowed : OfflineDecision

    data class Denied(
        val reason: OfflineDenial
    ) : OfflineDecision
}

fun evaluateOfflineAccess(
    grant: VerifiedOfflineGrant?,
    currentAccountId: String?,
    capability: OfflineCapability,
    deviceDataUnlocked: Boolean,
    locallySignedOut: Boolean,
    now: Instant
): OfflineDecision {
    if (locallySignedOut) {
        return OfflineDecision.Denied(
            OfflineDenial.SIGNED_OUT
        )
    }

    if (grant == null || currentAccountId == null) {
        return OfflineDecision.Denied(
            OfflineDenial.NO_GRANT
        )
    }

    if (grant.accountId != currentAccountId) {
        return OfflineDecision.Denied(
            OfflineDenial.WRONG_ACCOUNT
        )
    }

    if (!deviceDataUnlocked) {
        return OfflineDecision.Denied(
            OfflineDenial.LOCKED
        )
    }

    if (now.isBefore(grant.issuedAt)) {
        return OfflineDecision.Denied(
            OfflineDenial.NOT_YET_VALID
        )
    }

    if (!now.isBefore(grant.expiresAt)) {
        return OfflineDecision.Denied(
            OfflineDenial.EXPIRED
        )
    }

    if (capability !in grant.capabilities) {
        return OfflineDecision.Denied(
            OfflineDenial.CAPABILITY_DENIED
        )
    }

    return OfflineDecision.Allowed
}
~~~

### Điều code KHÔNG chứng minh

- Nó **không** kiểm tra chữ ký grant, không xác minh device binding hay issuer. Điều đó phải do tầng **trusted grant verifier** làm trước.
- Nó **không** biết grant vừa bị server revoke khi offline.
- Thời gian **now** lấy từ đâu cần định nghĩa; đồng hồ thiết bị có thể bị chỉnh.
- Nó **không** mã hóa dữ liệu, kiểm tra dữ liệu local có còn đúng chủ hay thực thi quyền server.
- Nó không cho phép truy cập nếu backend đã báo ReauthRequired; owner phải chặn luồng cấp grant trước khi gọi.

**Chỉ dùng phép kiểm này như một chốt policy trong client, không như nguồn quyền tối cao.** Với thao tác server, backend phải xác minh riêng.

### Vì sao tránh gắn quyền vào access token đơn thuần?

Access token có thể hết hạn trước offline grant, hoặc chứa role cũ mà server đã sửa. Một offline capability riêng có thể mô tả chính xác những thao tác chấp nhận cho thiết bị khi không thể xác minh online. Nó vẫn cần được cấp/chứng thực và được kiểm tra thời hạn phù hợp.

## 15. Kotlin: Coordinator xử lý refresh và reconnect

Một kiến trúc tối thiểu có các interface:

~~~kotlin
interface SessionStore {
    suspend fun currentAccountId(): String?
    suspend fun loadTokens(): StoredTokens?
    suspend fun replaceTokens(tokens: StoredTokens)
    suspend fun clearAccountSession(accountId: String)
}

data class StoredTokens(
    val accountId: String,
    val accessToken: String,
    val refreshToken: String,
    val accessTokenExpiresAt: Instant,
    val sessionGeneration: Long
)

interface AuthEndpoint {
    suspend fun refresh(
        refreshToken: String
    ): RefreshResult
}

sealed interface RefreshResult {
    data class Success(
        val accessToken: String,
        val refreshToken: String,
        val expiresAt: Instant
    ) : RefreshResult

    data object ReauthenticationRequired : RefreshResult
}
~~~

Đây là **hợp đồng ứng dụng giả định**, không phải API OAuth chuẩn theo chữ ký Kotlin này. Tầng HTTP cần ánh xạ response provider thành Success, ReauthenticationRequired hoặc lỗi kết nối/service **một cách đúng và có bằng chứng**.

### 15.1. Refresh single-flight

Nếu ba request đồng thời cùng thấy access token hết hạn, không nên để cả ba **dùng cùng refresh token** khi server có rotation/reuse detection.

Ý tưởng:

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class RefreshCoordinator(
    private val store: SessionStore,
    private val endpoint: AuthEndpoint
) {
    private val mutex = Mutex()

    suspend fun refreshCurrentSession(): RefreshResult =
        mutex.withLock {
            val before = store.loadTokens()
                ?: return@withLock
                    RefreshResult.ReauthenticationRequired

            when (
                val result = endpoint.refresh(
                    before.refreshToken
                )
            ) {
                is RefreshResult.Success -> {
                    // Khi logout/account switch cũng phải dùng
                    // cơ chế đồng bộ/generation tương thích.
                    store.replaceTokens(
                        before.copy(
                            accessToken = result.accessToken,
                            refreshToken = result.refreshToken,
                            accessTokenExpiresAt = result.expiresAt
                        )
                    )
                }
                RefreshResult.ReauthenticationRequired -> {
                    store.clearAccountSession(
                        before.accountId
                    )
                }
            }

            result
        }
}
~~~

**Giới hạn cực kỳ quan trọng:** Mutex ở trên chỉ tuần tự hóa **các lượt refresh qua cùng instance**; nó **không bảo vệ đầy đủ** nếu logout/login xảy ra ngoài mutex hoặc có worker/process khác cùng sửa token store. Một sản phẩm thật phải thiết kế **single-flight + atomic persistence + account/session generation check** trên cùng owner, hoặc transaction/CAS phù hợp:

~~~text
Before refresh:
  capture account=A, generation=7

Network response arrives:
  if current account != A or generation != 7:
      discard result and never write tokens

If still same session:
  atomically persist rotated refresh token
  advance generation / version under same synchronization
~~~

Khi một refresh hoàn tất, các request chờ mutex cần **kiểm tra lại token đã được đổi chưa**; không tự refresh tiếp bằng cùng token vừa bị rotate. Đó là lý do production code thường có một hàm **getValidAccessToken()** tái kiểm tra session sau khi vào lock, không gọi refreshCurrentSession() vô điều kiện từ mọi request.

### 15.2. Phân loại lỗi refresh chính xác

| Kết quả refresh | State nên cân nhắc |
|---|---|
| Access token mới + rotation thành công | OnlineVerified sau khi lưu phiên đúng và policy xác minh |
| **invalid_grant** có ý nghĩa thu hồi/hết hiệu lực theo provider | ReauthRequired |
| Timeout, DNS, API không liên lạc được | OfflineLimited nếu grant hợp lệ, hoặc LocalLocked |
| 5xx dịch vụ auth | Tạm không xác minh được; thử lại theo backoff, không mặc định logout |
| 429/rate limit | Chờ/retry theo policy server; không spam |
| 401 từ resource API | Có thể thử refresh theo contract một lần, rồi retry request an toàn nếu hợp lệ |
| 403 từ resource API | Quyền không cho thao tác; không tự biến thành lỗi mạng hoặc retry vòng lặp |

**Lỗi xác thực chính thức khác lỗi mạng.** Connectivity observer chỉ là tín hiệu nên **thử** request; một network capability AVAILABLE không chứng minh token/role đã hợp lệ.

## 16. Android: luồng cập nhật trạng thái bằng StateFlow

Session repository có thể công bố:

~~~kotlin
interface SessionStateRepository {
    val sessionState: StateFlow<SessionState>

    suspend fun restoreLocalSession()
    suspend fun revalidateWhenPossible()
    suspend fun signOutLocal()
}
~~~

Một ViewModel dùng cùng source of truth:

~~~kotlin
class SessionViewModel(
    private val repository: SessionStateRepository
) : ViewModel() {
    val session: StateFlow<SessionState> =
        repository.sessionState

    fun onReconnectRequested() {
        viewModelScope.launch {
            repository.revalidateWhenPossible()
        }
    }

    fun signOut() {
        viewModelScope.launch {
            repository.signOutLocal()
        }
    }
}
~~~

**Điều kiện:** ViewModel/StateFlow/viewModelScope được import và instance repository được inject bằng factory/DI. Đoạn này chỉ cho biết ownership; implementation repository phải serialize auth transitions và chống kết quả refresh cũ.

### 16.1. Network callback là tín hiệu, không phải xác nhận

Khi Android ConnectivityManager báo mạng trở lại:

1. **Không** set OnlineVerified ngay.
2. Schedule một revalidation có kiểm soát.
3. Nếu không có kết nối thật tới auth server, giữ OfflineLimited/LocalLocked theo policy.
4. Nếu server chấp nhận phiên, cập nhật online state.
5. Nếu server từ chối một cách đáng tin cậy, chuyển ReauthRequired.
6. Hủy các refresh cũ khi account/session generation đổi.

**Network capability Internet** không bảo đảm DNS hoạt động, captive portal vượt qua, VPN đúng hoặc backend trả kết quả hợp lệ.

### 16.2. Android lifecycle

- App foreground → có thể revalidate nếu lần xác minh đã quá cũ theo policy.
- App background → không liên tục phát login prompt; có thể khóa local data khi thời gian nhạy cảm hết.
- Process death → restore session từ storage an toàn, **không giả định token còn hiệu lực**.
- Activity recreation → UI quan sát StateFlow, tránh thực hiện refresh vô hạn do mỗi recomposition.
- Worker nền → chỉ đồng bộ nếu có owner, token/grant và network conditions đúng; không cần một Activity sống.

## 17. Compose: trạng thái phiên có lời giải thích và hành động

~~~kotlin
@Composable
fun SessionStatusPanel(
    state: SessionState,
    onRetry: () -> Unit,
    onSignOut: () -> Unit
) {
    when (state) {
        SessionState.SignedOut -> {
            Text("Bạn chưa đăng nhập trên thiết bị này.")
        }

        SessionState.Checking -> {
            Text("Đang kiểm tra phiên với máy chủ…")
        }

        is SessionState.OnlineVerified -> {
            Text("Đã xác minh phiên trực tuyến.")
        }

        is SessionState.OfflineLimited -> {
            Column {
                Text(
                    "Đang ngoại tuyến. Chỉ có thể xem dữ liệu " +
                        "đã lưu và thực hiện các thao tác " +
                        "được phép trên thiết bị."
                )
                Text(
                    "Chưa thể xác minh quyền hiện tại " +
                        "với máy chủ."
                )
                Button(onClick = onRetry) {
                    Text("Kiểm tra lại khi có mạng")
                }
                Button(onClick = onSignOut) {
                    Text("Đăng xuất khỏi thiết bị")
                }
            }
        }

        is SessionState.LocalLocked -> {
            Text("Dữ liệu trên thiết bị đang bị khóa.")
            Button(onClick = onRetry) {
                Text("Kiểm tra điều kiện truy cập")
            }
        }

        is SessionState.ReauthRequired -> {
            Text(
                "Phiên trực tuyến cần được xác minh lại. " +
                    "Hãy đăng nhập khi có kết nối."
            )
            Button(onClick = onSignOut) {
                Text("Đăng xuất khỏi thiết bị")
            }
        }
    }
}
~~~

**Điều kiện:** Compose Material 3/Foundation runtime imports phù hợp. Nút onRetry chỉ gửi event tới repository; nếu không có mạng, repository không được hiển thị OnlineVerified giả. Trong app thật cần điều hướng tới login, lưu trạng thái focus/scroll và thông báo accessibility.

**Không hiển thị chính xác “được phép sửa mọi phiếu” chỉ vì state OfflineLimited.** Những control cụ thể phải hỏi tiếp capability policy của entity và user.

## 18. Android: đừng yêu cầu quyền truy cập mạng như quyền runtime

Android cần quyền Internet trong manifest khi app gọi network:

~~~xml
<uses-permission android:name="android.permission.INTERNET" />
~~~

Nhưng đây không phải runtime permission kiểu camera/location mà người dùng phải chấp thuận qua dialog. **Mất mạng không giải quyết được bằng một nút “Xin quyền Internet”**.

Phải phân biệt:

- App có quyền Internet khai báo đúng.
- Có mạng vật lý/Wi-Fi/di động.
- DNS/TLS/API có thể truy cập.
- Auth service chấp nhận phiên.
- Server cấp quyền cho tài nguyên cần dùng.

Mỗi tầng lỗi cần thông điệp và retry policy riêng.

## 19. Android: quản lý token ở interceptor và authenticator

Ở tầng OkHttp/Retrofit, có thể có:

- **Interceptor** gắn access token được phép dùng cho request.
- **Authenticator** xử lý phản hồi 401 theo contract (ví dụ lấy token mới và retry tối đa giới hạn).
- **TokenStore** lưu token bảo vệ và phiên bản phiên.
- **RefreshCoordinator** chống nhiều request refresh cùng lúc.
- **Repository** chuyển kết quả thành domain session state.

### Những bẫy

1. Không refresh token trong interceptor bằng blocking call trên main thread.
2. Không để request refresh đi qua chính authenticator rồi tạo vòng lặp refresh vô tận.
3. Không gửi access token của account A cho request của account B sau switch.
4. Không retry POST/PATCH có side effect nếu không có idempotency và hợp đồng phù hợp.
5. Không tự gắn Authorization vào hostname bên thứ ba khi redirect.
6. Không log Authorization hoặc refresh token ở HTTP logging interceptor.
7. Không convert mọi 401 của resource thành ReauthRequired nếu chính sách cho phép refresh một lần.
8. Không coi access token từ secure storage là đã được server chấp nhận nếu mạng chưa kiểm tra.

**OkHttp Authenticator theo phiên bản API có thể chạy trong luồng network/blocking phù hợp với contract riêng.** Đừng tùy tiện gọi một suspend function từ authenticator bằng runBlocking khi chưa hiểu deadlock, timeout, dispatcher và dependency của chính refresh request. Thiết kế single-flight ở network layer phải phù hợp thư viện, không chỉ sao chép ví dụ.

## 20. iOS: Keychain và khả năng truy cập bí mật

iOS **Keychain** là nơi phổ biến để lưu bí mật phiên dưới dạng generic-password item hoặc các item bảo mật khác, với accessibility/access control phù hợp.

### 20.1. Ví dụ thêm một bí mật mới

~~~swift
import Foundation
import Security

func addSessionSecret(
    _ secret: Data,
    accountId: String
) -> OSStatus {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String:
            "com.example.maintenance.session",
        kSecAttrAccount as String: accountId,
        kSecAttrAccessible as String:
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
        kSecValueData as String: secret
    ]

    return SecItemAdd(query as CFDictionary, nil)
}
~~~

**Đây là thao tác Add, không phải upsert.** Nếu item đã tồn tại, Keychain có thể trả errSecDuplicateItem. Khi rotate refresh token, cần xác định đúng item/service/account, sử dụng SecItemUpdate với query chặt và xử lý lỗi, không ghi thêm bản duplicate mới hoặc log secret.

### 20.2. Những điều cần hiểu

- **WhenUnlockedThisDeviceOnly** hạn chế truy cập khi thiết bị đang khóa và không cho item chuyển sang thiết bị khác qua backup/migration theo ý nghĩa lớp này.
- Nếu app cần tác vụ background có thể truy cập bí mật khi thiết bị khóa, phải chọn accessibility phù hợp sau khi phân tích rủi ro; không thể vừa yêu cầu prompt biometric mỗi lượt vừa mặc định worker không có UI vẫn đọc khóa.
- Keychain item có thể có vòng đời khác với một file trong app container; **khi logout phải xóa đúng item của account** theo policy.
- **Keychain không biến role/authorization trở thành hiện hành**; nó chỉ bảo vệ bí mật trên máy.
- Dữ liệu trong UserDefaults và SwiftUI @AppStorage không tự được bảo vệ như token trong Keychain.
- Không dùng access token làm key mã hóa dữ liệu offline nếu token có thể hết hạn/rotate và gây mất khả năng giải mã.

### 20.3. LAContext và biometric unlock

iOS LocalAuthentication với **LAContext** có thể xác thực người dùng thiết bị theo chính sách được chọn. Nhưng:

- LAContext success không cấp token máy chủ.
- Nếu Keychain item có access control yêu cầu biometrics, thao tác lấy item phải thực hiện theo đúng cơ chế SecAccessControl/Keychain, không chỉ tự ẩn/hiện một View sau khi gọi LAContext.
- Khi Face ID/Touch ID không khả dụng hoặc thiết bị bị khóa, cần đường phục hồi theo policy.
- Không tự bỏ qua yêu cầu xác thực online với tác vụ bị policy chặn khi offline.
## 21. iOS: Swift Concurrency và owner của phiên

SwiftUI View không nên đọc refresh token trực tiếp rồi đặt một Boolean isLoggedIn. Một tầng phối hợp phiên cần quản lý **account identity**, **session generation** và **kết quả xác minh từ server**.

### 21.1. Model trình bày không chứa token

~~~swift
import Foundation

enum SessionPresentation: Sendable, Equatable {
    case signedOut
    case checking
    case onlineVerified(accountId: String)
    case offlineLimited(
        accountId: String,
        grantExpiresAt: Date
    )
    case localLocked
    case reauthRequired(accountId: String)
}

enum VerificationAnswer: Sendable {
    case accepted
    case reauthenticationRequired
}

enum VerificationFailure: Error {
    case temporarilyUnavailable
    case securityFailure
}

protocol SessionVerifier: Sendable {
    func verify(
        accountId: String
    ) async throws -> VerificationAnswer
}
~~~

SessionVerifier là adapter giả định phải gọi đúng auth service hoặc token endpoint, phân biệt server từ chối với mạng tạm lỗi và áp dụng refresh-token rotation đúng hợp đồng. **Accepted** ở đây là xác minh trạng thái phiên theo policy, không có nghĩa có quyền truy cập mọi entity trong API.

### 21.2. Actor chống kết quả cũ khi đổi account hoặc request mới

~~~swift
import Foundation

actor SessionCoordinator {
    private let verifier: any SessionVerifier
    private var accountId: String?
    private var generation = 0
    private var checkRevision = 0
    private var offlineUntil: Date?
    private var presentation: SessionPresentation = .signedOut

    init(verifier: any SessionVerifier) {
        self.verifier = verifier
    }

    func snapshot() -> SessionPresentation {
        presentation
    }

    func adoptVerifiedSession(
        accountId: String,
        offlineUntil: Date
    ) {
        generation += 1
        checkRevision += 1
        self.accountId = accountId
        self.offlineUntil = offlineUntil
        presentation = .onlineVerified(accountId: accountId)
    }

    func signOutLocalState() {
        generation += 1
        checkRevision += 1
        accountId = nil
        offlineUntil = nil
        presentation = .signedOut
        // Keychain, DB và worker cần logout transaction
        // thực tế ở tầng orchestration riêng.
    }

    func revalidate() async {
        guard let account = accountId else {
            presentation = .signedOut
            return
        }

        let expectedGeneration = generation
        checkRevision += 1
        let expectedCheck = checkRevision
        let previous = presentation
        presentation = .checking

        do {
            let answer = try await verifier.verify(
                accountId: account
            )

            // Actor có reentrancy khi await.
            guard generation == expectedGeneration,
                  checkRevision == expectedCheck,
                  accountId == account else { return }

            switch answer {
            case .accepted:
                presentation = .onlineVerified(
                    accountId: account
                )
            case .reauthenticationRequired:
                presentation = .reauthRequired(
                    accountId: account
                )
            }
        } catch is CancellationError {
            guard generation == expectedGeneration,
                  checkRevision == expectedCheck,
                  accountId == account else { return }
            presentation = previous
        } catch let error as VerificationFailure {
            guard generation == expectedGeneration,
                  checkRevision == expectedCheck,
                  accountId == account else { return }

            switch error {
            case .temporarilyUnavailable:
                if let expiry = offlineUntil,
                   Date() < expiry {
                    presentation = .offlineLimited(
                        accountId: account,
                        grantExpiresAt: expiry
                    )
                } else {
                    presentation = .localLocked
                }
            case .securityFailure:
                presentation = .localLocked
            }
        } catch {
            guard generation == expectedGeneration,
                  checkRevision == expectedCheck,
                  accountId == account else { return }
            presentation = .localLocked
        }
    }
}
~~~

### Những điều code minh họa và chưa triển khai

- **Actor isolation** giúp bảo vệ mutable state; **actor reentrancy** vẫn tồn tại tại mỗi await. Vì vậy phải kiểm tra generation và checkRevision sau response.
- Khi account switch, signOut hoặc một lượt kiểm tra mới bắt đầu, response cũ bị bỏ qua.
- **Chỉ** VerificationFailure.temporarilyUnavailable mới được phép thử fallback offline, còn securityFailure/unexpected lỗi chuyển sang locked. Không biến TLS trust failure hoặc JSON hỏng thành “mất mạng”.
- Code chưa có verify chữ ký offline grant, chưa đọc token từ Keychain, chưa xoay refresh token atomically và chưa kiểm tra quyền từng phiếu.
- **Date() là clock thiết bị**, được dùng minh họa; production cần inject clock/test time source và chính sách chống giả mạo thời gian theo mức rủi ro. Grant phải được kiểm tra đầy đủ trước khi giao coordinator sử dụng.
- signOutLocalState chỉ xóa **biến trạng thái**, không xóa token/DB/queue. Một logout thật phải điều phối các tài nguyên đó và có policy lỗi/khôi phục.
- Không dùng enum VerificationFailure mô phỏng như thể đây là mã lỗi chuẩn do Apple hoặc OAuth phát trực tiếp; adapter cần phân loại từ kết quả thật.

**Chốt lại:** actor giúp race safety trong memory, còn **server verification, secure storage, session generation persistence, permissions và data isolation** cần các tầng riêng.

## 22. SwiftUI: giao diện phiên phản ánh đúng mức tin cậy

~~~swift
import SwiftUI

struct SessionStatusView: View {
    let state: SessionPresentation
    let onRetry: () -> Void
    let onLogout: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            switch state {
            case .signedOut:
                Text("Chưa đăng nhập trên thiết bị này.")

            case .checking:
                ProgressView("Đang kiểm tra phiên…")

            case .onlineVerified:
                Label(
                    "Đã xác minh phiên trực tuyến",
                    systemImage: "checkmark.shield"
                )

            case .offlineLimited:
                Label(
                    "Đang ngoại tuyến",
                    systemImage: "wifi.slash"
                )
                Text(
                    "Bạn chỉ có thể xem nội dung đã lưu " +
                        "và thực hiện thao tác được cấp."
                )
                Text(
                    "Chưa thể xác minh quyền hiện tại."
                )
                Button("Kiểm tra lại phiên") {
                    onRetry()
                }
                Button("Đăng xuất trên thiết bị") {
                    onLogout()
                }

            case .localLocked:
                Text(
                    "Dữ liệu trên thiết bị đang bị khóa. " +
                        "Mở khóa hoặc kết nối theo chính sách."
                )

            case .reauthRequired:
                Text(
                    "Cần đăng nhập lại khi có mạng."
                )
                Button("Đăng xuất trên thiết bị") {
                    onLogout()
                }
            }
        }
        .padding()
    }
}
~~~

Đây là **presentational View**, cần model @Observable/ObservableObject hoặc owner thích hợp cung cấp SessionPresentation thực. Không tạo SessionCoordinator lại trong mỗi lần SwiftUI body chạy và không biến callback onRetry thành lời hứa xác minh thành công trước khi backend trả lời.

### Accessibility

- VoiceOver đọc được **Đang ngoại tuyến** và **Chưa thể xác minh quyền**, không chỉ biểu tượng wifi.slash.
- Dynamic Type lớn phải được phép xuống dòng.
- Không giấu thao tác **Đăng xuất trên thiết bị** chỉ vì không có mạng.
- Không hiển thị **Đồng bộ ngay** khi session đang ReauthRequired.
- Không bật dialog đăng nhập lại chỉ vì NWPathMonitor báo mất kết nối.

## 23. Kết nối trở lại: thứ tự xử lý an toàn

~~~mermaid
flowchart TD
    A["Network observer báo có đường truyền"] --> B["Auth coordinator thử revalidate"]
    B --> C{"Account và session generation còn hiện hành?"}
    C -->|"Không"| D["Bỏ response cũ"]
    C -->|"Có"| E["Refresh/verify với auth service"]
    E --> F{"Kết quả tin cậy?"}
    F -->|"Accepted"| G["Lưu token đúng session và state verified"]
    F -->|"Auth rejection"| H["ReauthRequired, dừng sync"]
    F -->|"Mạng tạm lỗi"| I{"Grant offline còn hợp lệ?"}
    F -->|"Security failure"| J["LocalLocked hoặc luồng xử lý bảo mật"]
    I -->|"Có"| K["OfflineLimited"]
    I -->|"Không"| J
    G --> L["Kiểm tra account, quyền, revision của queue"]
    L --> M["Đồng bộ operation theo owner"]
    M --> N{"Server xác nhận?"}
    N -->|"Có"| O["SYNCED"]
    N -->|"Không"| P["PENDING/CONFLICT/UNKNOWN theo kết quả"]
~~~

### Kết nối mạng không phải là thông điệp “đăng nhập thành công”

Android ConnectivityManager và iOS NWPathMonitor báo trạng thái đường truyền; Wi-Fi có thể có captive portal, DNS không hoạt động, TLS bị chặn hoặc auth endpoint không sẵn sàng.

Các bước:

1. Khi có dấu hiệu mạng trở lại, lên lịch kiểm tra có **debounce/backoff**.
2. Xác định account/session generation vẫn hiện hành.
3. Thực hiện refresh/verification qua auth service.
4. Phân loại server rejection khác lỗi mạng.
5. Nếu verified, chỉ cho phép network operations theo quyền và owner đúng.
6. Mới sau đó chạy pending queue có idempotency/version/conflict policy.
7. Không tự chuyển pending thành synced trước xác nhận backend.

**Không gửi queue ngay khi nhận network available** nếu token đã hết hạn hoặc phiên chưa kiểm tra lại.

## 24. Logout trong lúc offline: local và remote là hai việc

**Local logout** có thể thực hiện ngay trên thiết bị. **Remote revoke/session logout** yêu cầu liên hệ auth server hoặc một cơ chế server-side phù hợp.

### Quy trình đề xuất

1. Người dùng bấm **Đăng xuất trên thiết bị**.
2. Tăng session generation và chuyển SignedOut ngay.
3. Hủy hoặc vô hiệu request/refresh/worker thuộc account cũ.
4. Xóa/khóa token, grant và key theo chính sách.
5. Gỡ nội dung riêng người dùng khỏi UI/memory.
6. Xử lý dữ liệu local/ảnh/queue theo retention và bảo mật.
7. Nếu cần revoke phiên server, thực hiện qua cơ chế có thể được xác nhận khi online; không giả vờ đã gửi.
8. Thông điệp trung thực:

> **“Đã đăng xuất khỏi thiết bị này. Chưa xác nhận được việc thu hồi phiên trên máy chủ do không có kết nối.”**

### Câu hỏi khó: cần revoke sau logout nhưng đã xóa token?

Xóa ngay refresh token bảo vệ bí mật, nhưng có thể khiến app không còn credential để gọi revocation endpoint sau đó. Giữ credential sau logout để đợi network lại là một rủi ro khác.

Giải pháp tùy provider và security policy:

- Khi online, yêu cầu revoke trước khi xóa nếu có thể.
- Dựa vào refresh-token rotation, expiry và khả năng admin revoke server-side.
- Nếu phải giữ một revocation record offline, thiết kế secret custody/expiry/cleanup cẩn thận và có đánh giá bảo mật.
- Với yêu cầu **đăng xuất khỏi mọi thiết bị**, thông báo rằng cần kết nối/xác nhận phía server; local logout không có quyền khẳng định đã revoke mọi phiên.

## 25. Pending drafts và thao tác chưa sync khi mất quyền

Phiếu đã lưu local có thể chứa công việc của nhân viên. Khi token bị revoke, **không tự upload nháp với account khác**, nhưng việc tự xóa sạch dữ liệu không xét retention cũng có thể trái yêu cầu nghiệp vụ.

### Record queue đề xuất

~~~text
OperationId: op-42-v1
OwnerAccountId: worker-A
TenantId: maintenance-team-01
TicketId: 42
LocalRevision: 3
LastKnownRemoteRevision: 8
Status: PENDING
CreatedAt: 2026-12-15T01:25:00Z
Payload: encrypted local draft reference
~~~

Các ID và mốc chỉ minh họa. **Không lưu refresh/access token trực tiếp trong payload queue.**

### Khi xác minh thất bại đáng tin cậy

- Chuyển queue của A sang **WAITING_AUTH** hoặc **QUARANTINED** theo policy.
- Khóa việc upload, không dùng session B thay cho A.
- Nếu A đăng nhập lại, xác minh quyền mới và phiên bản phiếu trước khi sync.
- Nếu server không còn cho phép A sửa phiếu, không force upload; giữ/quarantine/xóa theo hợp đồng dữ liệu.
- Nếu policy buộc xóa bản nháp khi revoke, ưu tiên policy đó, đồng thời phải thiết kế UX tránh hứa giữ nháp vô hạn.

### Queue có state riêng

| State | Ý nghĩa |
|---|---|
| **PENDING_LOCAL** | Local commit thành công, chưa gửi |
| **WAITING_AUTH** | Cần xác minh tài khoản/quyền trước gửi |
| **UPLOADING** | Request đang chạy, chưa có kết quả xác nhận |
| **UNKNOWN_OUTCOME** | Timeout, chưa biết server commit hay chưa |
| **CONFLICT** | Version/ràng buộc server khác |
| **REJECTED** | Server từ chối đáng tin cậy |
| **QUARANTINED** | Bị khóa theo account/security policy |
| **SYNCED** | Server đã xác nhận operation thành công |

**Auth state OnlineVerified không tự đồng nghĩa queue state SYNCED.**

## 26. Đổi tài khoản trên cùng thiết bị

Khi nhân viên A đăng xuất và B đăng nhập:

| Lớp | Yêu cầu cách ly |
|---|---|
| **Token store** | Không đưa token A vào request B |
| **Offline grant** | Subject, device binding, expiry và capabilities đúng |
| **Database** | Partition theo account/tenant hoặc khóa tách biệt |
| **UI state** | Không render danh sách/ảnh của A ở màn hình B |
| **HTTP cache** | Không reuse response A cho B; no-store khi phù hợp |
| **File/image cache** | Ảnh riêng A không xuất hiện trong session B |
| **Background queue** | B worker không gửi operation A |
| **Notifications/deep links** | Kiểm tra subject/resource permissions trước khi mở |

### Request xác thực về muộn sau account switch

~~~text
T0 — Refresh của A bắt đầu.
T1 — A logout, session generation tăng.
T2 — B login.
T3 — Response refresh A đến muộn.
T4 — Nếu không kiểm tra owner, token A có thể ghi đè B.
~~~

Phải gắn kết quả với **account ID + session generation**, hủy request cũ và **kiểm tra lại ngay trước khi lưu atomically**. Hủy Job/Task không phải bằng chứng callback SDK không còn đến.

## 27. Mạng yếu: tránh lặp prompt đăng nhập

Phản ví dụ:

~~~text
Network available → refresh
Network lost      → mở Login dialog
Network available → refresh
Network lost      → mở Login dialog
...
~~~

Hậu quả là người dùng mất khả năng chỉnh bản nháp và không rõ phiên thực sự lỗi hay chỉ mạng yếu.

### Thiết kế tốt hơn

- Coalesce các refresh tương đương, có backoff.
- Khi mạng mất: giữ trạng thái OfflineLimited nếu grant hợp lệ, không tự sign out.
- Khi mạng trở lại: revalidate thật, không tự set online verified.
- Lỗi network/service tạm thời: giữ local mode theo policy.
- Server từ chối xác thực rõ: chuyển ReauthRequired, dừng retry token cũ vô hạn.
- Local grant hết hạn: khóa dữ liệu theo policy.
- Dialog chỉ xuất hiện khi người dùng cần quyết định thật sự; trạng thái ngoại tuyến có thể hiển thị bằng banner lâu dài.

## 28. Tác vụ nền với session đang offline hoặc bị thu hồi

Một background worker cần kiểm tra:

1. Pending operation có owner và session generation cụ thể.
2. Secure store có thể cung cấp credential hợp lệ tại thời điểm chạy.
3. Refresh có điều kiện, không tạo vòng lặp auth từ chính network interceptor.
4. Nếu token bị từ chối, chuyển WAITING_AUTH, không retry vô hạn.
5. Nếu network lỗi, dùng backoff theo chính sách hệ điều hành.
6. Nếu server 403, xử lý quyền/REJECTED thay vì retry mạng.
7. Nếu timeout sau khi gửi, dùng operation ID/idempotency/đối soát.
8. Nếu account thay đổi, worker không lấy credential mới cho operation cũ.

### Android

**WorkManager** phù hợp nhiều công việc cần lưu lịch và network constraints. Nó không vượt chính sách Android, cũng không thể tự hiện biometric prompt ở background để mở một Keystore key cần user authentication.

### iOS

**BGTaskScheduler** và **background URLSession** có các vai trò phù hợp khác nhau, không hứa thực thi ngay lập tức. Nếu Keychain item chỉ đọc được khi thiết bị mở khóa, background operation phải chờ điều kiện phù hợp; một Swift Task chạy từ View không sống vĩnh viễn qua suspended/terminated.

**Khả năng đọc cached data offline không cấp quyền tự động gửi network writes** khi worker chạy.

## 29. Thông điệp UX diễn tả đúng phạm vi

| Trạng thái | Thông điệp nên dùng | Hành động |
|---|---|---|
| Cài app lần đầu, chưa login | Chưa có phiên được thiết lập trên thiết bị. | Kết nối mạng để đăng nhập |
| Mất mạng, grant còn hiệu lực | Đang ngoại tuyến. Có thể xem nội dung đã lưu và soạn nháp được phép. | Tiếp tục offline |
| Access token hết hạn khi offline | Chưa thể xác minh phiên trực tuyến; một số tính năng tạm bị giới hạn. | Chờ/kết nối lại |
| Auth service tạm không phản hồi | Chưa kiểm tra được phiên với máy chủ. | Thử lại theo policy |
| Refresh token bị từ chối | Phiên cần đăng nhập lại; đồng bộ đang tạm dừng. | Đăng nhập online |
| Local key/data bị khóa | Chưa mở được dữ liệu trên thiết bị. | Mở khóa hoặc kết nối lại |
| Offline grant hết hạn | Quyền truy cập ngoại tuyến đã hết hạn. | Kết nối để xác minh |
| Bản nháp local đã commit | Đã lưu trên thiết bị — chờ đồng bộ. | Xem trạng thái queue |
| Sync timeout | Chưa xác nhận được kết quả đồng bộ. | Đối soát/retry an toàn |
| Server xác nhận upload | Đã đồng bộ. | Tiếp tục công việc |
| Logout khi mất mạng | Đã đăng xuất khỏi thiết bị, chưa xác nhận remote revoke. | Kết nối nếu muốn logout server |

Thông điệp offline phải đọc được bằng TalkBack/VoiceOver, không dựa màu/icon duy nhất; khi Dynamic Type/font scale lớn, text được xuống dòng và action vẫn bấm được. Nếu sản phẩm cấm offline mode, UI cần **khóa dữ liệu đúng** thay vì chỉ vẽ lớp mờ che cache nhạy cảm.
## 30. Phân loại lỗi để tránh đăng xuất nhầm

Không phải mọi lỗi từ network/auth layer đều dẫn đến cùng một hành động. Xem response code cùng **contract của auth provider và context request**, không chỉ dùng một biểu thức:

~~~text
if (requestFailed) {
    logout()
}
~~~

Đây là **phản ví dụ** gây mất phiên không cần thiết khi mạng yếu.

### Bảng xử lý

| Tình huống | App biết được điều gì? | Xử lý hợp lý |
|---|---|---|
| Không có network route | Chưa liên hệ được auth service | OfflineLimited nếu grant hợp lệ; ngược lại khóa |
| DNS timeout, connection timeout | Không nhận được kết quả đáng tin cậy | Không gọi đây là server revoke |
| Captive portal | Có kết nối mạng nhưng chưa có auth response hợp lệ | Thử lại sau khi người dùng truy cập Internet |
| TLS certificate validation failure | Lỗi bảo mật/kết nối đáng ngờ | Không fallback tùy tiện; khóa/hiện lỗi an toàn |
| HTTP 5xx từ auth service | Dịch vụ gặp sự cố | Retry có backoff; không mặc định logout |
| HTTP 429 | Bị giới hạn tần suất | Tôn trọng Retry-After nếu có |
| Access token 401 ở resource API | Credential request chưa được chấp nhận | Thử refresh một lần theo contract, tránh vòng lặp |
| Refresh OAuth invalid_grant | Refresh grant không được chấp nhận | ReauthRequired; vô hiệu token cũ |
| HTTP 403 từ resource API | Tác vụ/resource không được cấp quyền | Không retry như lỗi mạng; map lỗi quyền |
| Lỗi JSON/schema của auth response | Chưa thể tin kết quả nhận được | Không chuyển OfflineLimited như mạng tạm lỗi một cách mù quáng |
| Local Keychain/Keystore không đọc được | Không thể mở bí mật hoặc khóa | LocalLocked, tìm đường phục hồi phù hợp |
| Offline grant sai chữ ký/subject | Không có quyền local tin cậy | Từ chối offline; kiểm tra bảo mật |
| User chủ động đăng xuất | Phiên local không còn được sử dụng | SignedOut ngay |
| Server thông báo phiên/grant bị thu hồi | Có kết quả chính thức | ReauthRequired và xử lý local data theo policy |

### Tránh retry sinh tác dụng phụ

Nếu user bấm Lưu khi offline, repository có thể tạo một pending operation bền vững. Khi kết nối lại:

- Refresh token theo single-flight trước.
- Không dùng refresh token của phiên đã logout.
- Khi gửi mutation, dùng **operation ID/idempotency** nếu backend hỗ trợ.
- Khi timeout, không chắc server chưa nhận thao tác; đưa queue sang UNKNOWN_OUTCOME và đối soát.
- Khi server 403, xử lý theo quyền mới; không cố thay header hoặc retry vô hạn.

**Lỗi mạng không đồng nghĩa lỗi xác thực; lỗi xác thực không đồng nghĩa dữ liệu local bị xóa; dữ liệu local tồn tại không đồng nghĩa được phép dùng.**

## 31. Kiểm thử chính sách offline bằng unit test

Hàm **evaluateOfflineAccess** ở phần 14 có thể test mà không cần mạng thật hoặc thiết bị thật. Dùng thời gian truyền vào thay vì phụ thuộc trực tiếp vào đồng hồ máy phát triển.

~~~kotlin
import java.time.Instant
import org.junit.Assert.assertEquals
import org.junit.Test

class OfflineAccessPolicyTest {
    private val grant = VerifiedOfflineGrant(
        accountId = "worker-A",
        issuedAt = Instant.parse("2026-12-15T01:00:00Z"),
        expiresAt = Instant.parse("2026-12-15T09:00:00Z"),
        capabilities = setOf(
            OfflineCapability.READ_CACHED_TICKET,
            OfflineCapability.EDIT_LOCAL_DRAFT
        )
    )

    @Test
    fun offlineReadAllowedForMatchingUnlockedAccount() {
        val result = evaluateOfflineAccess(
            grant = grant,
            currentAccountId = "worker-A",
            capability = OfflineCapability.READ_CACHED_TICKET,
            deviceDataUnlocked = true,
            locallySignedOut = false,
            now = Instant.parse("2026-12-15T02:00:00Z")
        )
        assertEquals(OfflineDecision.Allowed, result)
    }

    @Test
    fun differentAccountCannotUseOldGrant() {
        val result = evaluateOfflineAccess(
            grant = grant,
            currentAccountId = "worker-B",
            capability = OfflineCapability.READ_CACHED_TICKET,
            deviceDataUnlocked = true,
            locallySignedOut = false,
            now = Instant.parse("2026-12-15T02:00:00Z")
        )
        assertEquals(
            OfflineDecision.Denied(OfflineDenial.WRONG_ACCOUNT),
            result
        )
    }

    @Test
    fun grantExpiresAtBoundary() {
        val result = evaluateOfflineAccess(
            grant = grant,
            currentAccountId = "worker-A",
            capability = OfflineCapability.READ_CACHED_TICKET,
            deviceDataUnlocked = true,
            locallySignedOut = false,
            now = Instant.parse("2026-12-15T09:00:00Z")
        )
        assertEquals(
            OfflineDecision.Denied(OfflineDenial.EXPIRED),
            result
        )
    }

    @Test
    fun logoutBlocksLocalAccess() {
        val result = evaluateOfflineAccess(
            grant = grant,
            currentAccountId = "worker-A",
            capability = OfflineCapability.EDIT_LOCAL_DRAFT,
            deviceDataUnlocked = true,
            locallySignedOut = true,
            now = Instant.parse("2026-12-15T02:00:00Z")
        )
        assertEquals(
            OfflineDecision.Denied(OfflineDenial.SIGNED_OUT),
            result
        )
    }
}
~~~

**Điều kiện:** cần Kotlin test framework/JUnit phù hợp, các kiểu từ phần 14 và API java.time có sẵn theo cấu hình Android/desugaring/SDK dự án. Chưa chạy các test này trong bài; đây là mẫu để người học tích hợp.

**Điều test này không kiểm chứng:** tính hợp lệ của chữ ký grant, Keystore storage, truy cập DB, backend revoke, chống giả mạo thời gian và UX screen reader. Các khía cạnh đó cần test riêng.

### Cần thêm test gì?

- Grant có capability READ nhưng không có EDIT → từ chối EDIT.
- Dữ liệu local chưa mở khóa → từ chối.
- now trước issuedAt → từ chối theo policy.
- Thiết bị đổi account/tenant → không reuse grant.
- App đã nhận tín hiệu revoke đáng tin cậy → không còn cấp VerifiedOfflineGrant cho UI.
- Đồng hồ bị rollback → không nâng quyền; thiết kế security time source đúng.
- Dữ liệu nhạy cảm không có offline entitlement → luôn khóa.

## 32. Test tích hợp auth và race bất đồng bộ

Có thể dùng fake auth service, fake token store và fake network monitor có kiểm soát để dựng thứ tự chính xác; đừng dựa vào sleep ngẫu nhiên.

### 32.1. Fake endpoint cần điều khiển được

- **Accepted**: auth service xác minh phiên online.
- **TemporarilyUnavailable**: timeout/DNS/network failure.
- **ReauthenticationRequired**: refresh token bị từ chối.
- **SecurityFailure**: TLS trust hoặc token signature không hợp lệ.
- **DelayedAcceptedA**: response account A chỉ về sau khi user B đã login.
- **RateLimited**: retry after theo contract.
- **ServerError**: 5xx.
- **UnauthorizedResource**: 401 ở resource endpoint khác 401/invalid_grant của auth service.

### 32.2. Kiểm tra refresh token rotation

~~~text
T0: Hai request API đồng thời thấy access token sắp hết hạn.
T1: Hai coroutine cùng yêu cầu getValidAccessToken().
T2: Một request refresh bắt đầu với refresh-token-v1.
T3: Server trả access-token-v2 + refresh-token-v2.
T4: Store lưu v2 atomically cho đúng account/generation.
T5: Request còn lại đọc lại store và dùng access-token-v2,
    không refresh lần nữa với refresh-token-v1.
~~~

Nếu một provider bật **refresh token rotation và reuse detection**, gửi lại refresh-token-v1 có thể khiến token family bị coi là compromised. Vì vậy test single-flight không chỉ để giảm network.

### 32.3. Kiểm tra account generation

~~~text
T0: A login, generation=5; refresh A đang chờ.
T1: A logout; generation=6.
T2: B login; generation=7.
T3: Refresh A trả success.
T4: App phải bỏ kết quả A, không ghi Keychain/Keystore B.
~~~

Test cần assert **token store cuối cùng thuộc B**, UI B không hiện tên/phiếu A, và queue của A không được sync bằng credential B.

### 32.4. Fake clock và reboot

Một test giả thời gian có thể đổi now qua ranh giới expiry. Nhưng kiểm thử an toàn không dừng ở đó:

- Khi reboot, monotonic elapsed time có thể reset.
- Khi người dùng đổi đồng hồ, wall-clock có thể lùi.
- Grant có chữ ký nhưng chưa được revalidate có thể đã bị server revoke.
- Nếu offline access chứa dữ liệu nguy cơ cao, **phải từ chối offline** nếu không thể có đảm bảo đủ yêu cầu.

Không tuyên bố fake clock test chứng minh khả năng chống gian lận thời gian thật.

## 33. Ma trận kiểm thử cho Android và iOS

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| AS-01 | Chưa từng online login, bật Airplane Mode | Không “đăng nhập offline” từ profile trống |
| AS-02 | Có offline grant, user A, data unlocked | Chỉ mở capability được cấp |
| AS-03 | Access token hết hạn khi offline | Không tự báo session đã bị revoke |
| AS-04 | Không có offline grant | Dữ liệu được khóa dù profile cache còn |
| AS-05 | Grant hết hạn đúng boundary | Offline access bị từ chối |
| AS-06 | Grant sai chữ ký/device binding | Không cấp quyền local |
| AS-07 | Grant A được dùng ở account B | Từ chối |
| AS-08 | Grant chỉ READ, user thử EDIT | Không cho EDIT |
| AS-09 | User khóa thiết bị rồi app foreground | Áp local unlock policy |
| AS-10 | Biometrics thành công khi offline | Không tự tuyên bố server verified |
| AS-11 | Android Keystore key không khả dụng | LocalLocked và recovery rõ |
| AS-12 | iOS Keychain WhenUnlocked item khi locked | Không giả định background truy cập được |
| AS-13 | Refresh thành công và token rotation | Token mới lưu đúng session |
| AS-14 | Hai request refresh đồng thời | Single-flight, không reuse token cũ |
| AS-15 | Auth refresh trả invalid_grant | ReauthRequired, dừng queue |
| AS-16 | DNS timeout | Không tự logout do lỗi mạng |
| AS-17 | Auth server HTTP 5xx | Có retry/backoff, không coi revoke |
| AS-18 | Auth server 429 | Tôn trọng retry policy |
| AS-19 | TLS trust failure | Không fallback offline như timeout tùy tiện |
| AS-20 | Resource API trả 401 | Refresh một lần khi đúng contract, tránh vòng lặp |
| AS-21 | Resource API trả 403 | Báo thiếu quyền, không retry như mạng |
| AS-22 | Mạng báo available nhưng captive portal | Chưa set OnlineVerified |
| AS-23 | Mất/kết nối liên tục | Không spam login dialog |
| AS-24 | Account A refresh trả muộn sau khi B login | B giữ token và data của B |
| AS-25 | User logout trong lúc offline | SignedOut local ngay |
| AS-26 | Offline logout yêu cầu remote revoke | Không báo revoked trên server khi chưa có ack |
| AS-27 | Offline draft A còn khi B login | Không render/upload A dưới B |
| AS-28 | Local save hoàn tất, mạng không có | Đã lưu local, chờ sync |
| AS-29 | Worker chưa có auth hợp lệ | WAITING_AUTH, không gửi request |
| AS-30 | Sync timeout sau server commit | UNKNOWN_OUTCOME + idempotent retry |
| AS-31 | Server xác nhận operation | Chỉ lúc này mới SYNCED |
| AS-32 | Server revoke trong khi device offline | Thiết bị không biết trước reconnect; UI ghi rõ chưa xác minh |
| AS-33 | Reconnect phát hiện revoke | Khóa quyền/reauth theo policy, dừng sync |
| AS-34 | Offline grant bị rollback clock | Không nâng quyền vì dựa wall-clock thiếu tin cậy |
| AS-35 | Process death rồi mở lại | Restore state có kiểm tra, không mặc định online |
| AS-36 | App switching sang foreground | Revalidate theo policy, không request vô hạn |
| AS-37 | Camera permission sheet trả sau cancel | Không mở tính năng ngoài lifecycle |
| AS-38 | VoiceOver/TalkBack ở banner ngoại tuyến | Đọc rõ trạng thái, giới hạn và hành động |
| AS-39 | Font scale/Dynamic Type lớn | Không cắt thông báo đăng nhập lại |
| AS-40 | Tài khoản B xem local image cache | Không lộ ảnh nhạy cảm của A |
| AS-41 | Pending draft A với server 403 | REJECTED/QUARANTINED theo policy, không retry liên tục |
| AS-42 | Delete account hoặc retention deadline | Xóa/khóa dữ liệu theo hợp đồng, không giữ vô hạn |

**Không đánh dấu PASS cho test chưa chạy.** Cần phân biệt PASS/FAIL/BLOCKED/NOT RUN, ghi OS/build, auth provider fixture, thời gian, network state, account/session generation và bằng chứng không chứa token hay thông tin phiếu thật.

## 34. Bài thực hành: mất mạng, token hết hạn rồi phiên bị thu hồi

**Bối cảnh giả định:** một app bảo trì đã đăng nhập tài khoản **worker-A** trên thiết bị A. Server có thể cấp offline grant với hai capability **READ_CACHED_TICKET** và **EDIT_LOCAL_DRAFT**. Grant chỉ áp dụng đúng tài khoản/thiết bị đó. Mọi thao tác đồng bộ cần access token được server chấp nhận và quyền với phiếu hiện tại.

### 34.1. Dữ kiện duy nhất

Mọi mốc dưới đây tính theo **giờ Việt Nam UTC+7 ngày 15/12/2026**; access token và offline grant có thời hạn riêng.

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | worker-A đăng nhập và được xác minh online; access token hết hạn lúc 08:15; offline grant hết hạn lúc 16:00 |
| T1 | 08:10 | Thiết bị mất mạng; app có dữ liệu phiếu #42 đã lưu local, dữ liệu đang được mở khóa |
| T2 | 08:15 | Access token hết hạn trong lúc offline |
| T3 | 08:20 | A mở phiếu #42 từ local database |
| T4 | 08:25 | A sửa ghi chú và bấm Lưu; repository commit bản nháp local thành công với operation ID **op-42-v1** |
| T5 | 09:00 | Auth server thu hồi refresh token của A do yêu cầu quản trị; thiết bị vẫn offline |
| T6 | 09:30 | Thiết bị reconnect; refresh trả kết quả **invalid_grant** đáng tin cậy |
| T7 | 09:40 | A đăng nhập lại online thành công; server xác nhận A **vẫn được phép sửa #42** theo chính sách hiện hành |
| T8 | 09:45 | Queue đối soát/gửi **op-42-v1**; backend xác nhận operation hoàn thành |

**Các giả định bổ sung:** grant đã được app xác thực đúng chữ ký/issuer/device binding và chưa phát hiện dấu hiệu đồng hồ bị can thiệp; app cho phép lưu ghi chú offline, có local store được bảo vệ, account A vẫn là chủ bản nháp; server hỗ trợ idempotency/đối soát operation ID. Đây chỉ là fixture để suy luận, không phải xác nhận có hệ thống đó ngoài thực tế.

### 34.2. Nhiệm vụ

1. Tại T1, chọn SessionState đúng và giải thích **vì sao không thể gọi OnlineVerified** dù vừa xác thực 10 phút trước.
2. Tại T2, access token hết hạn có bắt buộc xóa bản nháp đã lưu local không? Phân biệt access token và offline grant.
3. Tại T3, app được phép đọc những gì? Có được tải phiếu mới từ API không?
4. Tại T4, UI nên hiện **Đã lưu trên thiết bị**, **Chờ đồng bộ** hay **Đã đồng bộ**? Vì sao?
5. Tại T5, app có biết refresh token vừa bị revoke không? Có thể khẳng định quyền server vẫn còn không?
6. Tại T6, invalid_grant khác timeout như thế nào? App chuyển sang trạng thái nào và xử lý queue ra sao?
7. Tại T7, điều kiện nào cần kiểm tra trước khi cho phép thao tác pending của A tiếp tục?
8. Tại T8, vì sao phải dùng lại **op-42-v1** thay vì tạo ID mới cho cùng một hành động?
9. Nếu tại T6 user B đăng nhập thay A, payload của A phải được quản lý thế nào?
10. Nếu A bấm logout lúc 08:30 trong khi chưa có mạng, app có thể xác nhận điều gì và chưa thể xác nhận điều gì?
11. Nêu vai trò của Android Keystore/iOS Keychain và vì sao biometrics không thay server verification.
12. Viết mapping cho ba lỗi: DNS timeout, refresh invalid_grant và resource API 403.
13. Vẽ state machine tối thiểu có OnlineVerified, OfflineLimited, LocalLocked, ReauthRequired và SignedOut.
14. Thiết kế tối thiểu **tám ca test**, bắt buộc có access expiry, grant expiry, network timeout, server revoke, account switch, offline draft, sync timeout và VoiceOver/TalkBack.
15. Nếu offline grant hết hạn 16:00 nhưng người dùng chỉnh đồng hồ về 07:00, app được phép gia hạn quyền local chỉ theo đồng hồ đó không?

### 34.3. Tự đối chiếu

<details>
<summary>Mở gợi ý sau khi tự hoàn thành bài tập</summary>

**1.** T1 phù hợp với OfflineLimited nếu grant đúng policy và local data đã được mở khóa. Chưa có kết nối để tiếp tục khẳng định phiên server ở thời điểm hiện tại.

**2.** Access token hết hạn không đồng nghĩa bản nháp local bị xóa. Offline grant có thời hạn 16:00 là điều kiện truy cập riêng, cùng storage/security policy. Token hết hạn không được tự sửa rồi gọi server.

**3.** T3 có thể đọc phiếu #42 đã lưu nếu capability READ_CACHED_TICKET và quyền local thỏa. Không thể tự tải dữ liệu mới từ một API online khi mạng mất.

**4.** T4: **Đã lưu trên thiết bị — chờ đồng bộ**; chỉ local commit được xác nhận, chưa có backend ack.

**5.** T5 app không có kênh tin cậy để biết revocation. Không khẳng định server role/token chưa đổi; chỉ áp grant offline có giới hạn theo policy cho đến khi có kết quả mới.

**6.** T6 là kết quả auth bị từ chối đáng tin cậy, không phải timeout. Chuyển ReauthRequired, khóa network operations của phiên cũ, đặt pending queue WAITING_AUTH/QUARANTINED và xử lý dữ liệu local theo policy.

**7.** T7 cần xác minh tài khoản đúng owner, phiên mới hợp lệ, quyền sửa #42, version/conflict và operation ID; không tự dùng token của B.

**8.** Idempotency/đối soát op-42-v1 giảm nguy cơ tạo thao tác trùng nếu request trước thực ra đã tới server.

**9.** Queue/payload A phải tách hoặc khóa; B không được xem/upload bằng credentials B trừ một quy trình chuyển giao quyền được backend cho phép rõ ràng.

**10.** Logout local thành công ngay (SignedOut và khóa/xóa dữ liệu theo policy). Remote revoke chưa được xác nhận vì chưa liên hệ server.

**11.** Keystore/Keychain bảo vệ bí mật local; biometrics chỉ xác nhận người sử dụng thiết bị/khóa, không biết role hiện hành hoặc refresh token đã bị revoke.

**12.** DNS timeout: tạm không xác minh, có thể OfflineLimited khi grant hợp lệ; invalid_grant: reauth; resource 403: không đủ quyền với tác vụ/tài nguyên, không lặp refresh vô hạn.

**13.** Dựa sơ đồ phần 5; transition OfflineLimited → Revalidating → OnlineVerified hoặc ReauthRequired sau kết quả tin cậy.

**14.** Có thể dùng AS-03, AS-05, AS-14, AS-16, AS-24, AS-28, AS-30, AS-33, AS-38. Test chỉ PASS sau khi thực sự chạy.

**15.** Không. Đồng hồ thiết bị có thể bị can thiệp; phải áp policy chống rollback, cơ chế tin cậy bổ sung hoặc từ chối offline access nếu không đáp ứng mức rủi ro.

</details>
## 35. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm hoặc gây hiểu sai | Cách sửa |
|---|---|---|
| Gán isAuthenticated=true khi có profile cache | Cache không chứng minh phiên còn hợp lệ | State phân biệt OnlineVerified/OfflineLimited |
| Coi mất mạng là đã logout | Lỗi kết nối không đồng nghĩa revoke | Giữ local mode theo policy |
| Coi hết access token là xóa hết local data | Access token và offline grant có vai trò khác | Tách policy data access và online credential |
| Cho login server lần đầu offline bằng mật khẩu lưu local | Có thể lộ credential, tạo auth giả | Require online enrollment hoặc cơ chế offline được kiểm toán |
| Dùng biometrics thay xác minh server | Biometrics không biết quyền/role hiện hành | Chỉ mở khóa local key/capability |
| Dùng role JWT cũ làm quyền chắc chắn khi offline | Revocation server không truyền tới device | Offline grant giới hạn, online revalidate |
| Nhận network available rồi set OnlineVerified | Captive portal/API có thể unreachable | Thực hiện verification thật |
| Chuyển mọi exception refresh thành OfflineLimited | Security failure bị che như mất mạng | Phân loại transient/security/reauth rõ |
| Chuyển mọi HTTP 401 thành SignedOut | 401 ở resource có thể cần refresh | Áp provider contract, refresh một lần đúng |
| Retry refresh token vô hạn khi invalid_grant | Vừa vô dụng vừa có thể kích hoạt kiểm soát reuse | ReauthRequired |
| Refresh song song cùng một rotated token | Reuse detection/phiên sai | Single-flight và kiểm tra lại token |
| Callback refresh A ghi token khi B đã login | Cross-account session overwrite | Account ID + generation guard + atomic store |
| Chỉ dùng Boolean isNetworkConnected | Không biết auth server có phản hồi | Kiểm tra kết quả giao thức |
| Bật Network logging chứa bearer token | Lộ bí mật qua log/analytics | Redact headers và không log response nhạy cảm |
| Lưu refresh token trong SharedPreferences thường | Không tự có bảo vệ mật mã thích hợp | Keystore-backed storage/Keychain theo policy |
| Lưu token trong UserDefaults | Không phải vị trí được thiết kế riêng cho secret | Keychain |
| Dùng access token làm khóa mã hóa DB | Token hết hạn/rotate làm mất khả năng giải mã | Khóa dữ liệu riêng có lifecycle đúng |
| Tin giờ thiết bị tuyệt đối để kéo dài offline | User có thể chỉnh clock | Chính sách thời gian chống rollback/giới hạn, server check |
| Tự cấp offline grant từ JSON local | Dữ liệu client có thể bị sửa | Grant do nguồn tin cậy cấp, xác minh integrity |
| Cho ngoại tuyến mọi chức năng | Thao tác nhạy cảm không có authz server | Capability allowlist |
| Không kiểm tra quyền lúc reconnect | Admin có thể revoke khi offline | Revalidate trước online write |
| Gửi queue A bằng token B | Rò rỉ, ghi sai chủ | Namespace owner và queue guard |
| Xóa nháp A ngay khi timeout | Mất dữ liệu dù chưa có auth rejection | Phân loại lỗi và retention policy |
| Không xóa/khóa local data khi logout | Người dùng sau vẫn xem được | Logout toàn hệ thống local storage |
| Báo logout toàn server khi đang offline | Chưa có revoke acknowledgment | Phân biệt local/remote logout |
| Coi WorkManager/BGTaskScheduler chạy chắc chắn ngay | Hệ điều hành có quyền trì hoãn | Durable queue và trạng thái chờ |
| Coi local save là đã sync | Chưa được server xác nhận | Tách LocalSaved/Pending/Synced |
| Retry tạo phiếu bằng operation ID mới sau timeout | Có thể tạo trùng trên server | Idempotency/reconciliation |
| UI báo “Phiên hợp lệ” sau mở Keychain | Chỉ mới đọc được local secret | Revalidate server theo policy |
| Không test account switch | Khó phát hiện dữ liệu A lẫn B | Test nhiều tài khoản và race |
| Chỉ dựa unit test clock để chứng minh chống giả mạo | Không bao quát reboot/root/time tampering | Threat model và security test riêng |
| Giữ cached màn hình nhạy cảm sau lock | Dữ liệu vẫn có thể hiển thị trong snapshot | Che/khóa view, data protection theo policy |

## 36. Checklist triển khai trước phát hành

### Hợp đồng danh tính và phân quyền

- [ ] Phân biệt authentication, authorization, server session, local unlock và connectivity.
- [ ] Đăng nhập lần đầu cần online enrollment, trừ khi có thiết kế offline authentication đặc biệt đã được phê duyệt.
- [ ] Offline access là **capability cụ thể**, không phải phiên online vĩnh viễn.
- [ ] Biết dữ liệu nào bị cấm truy cập offline.
- [ ] Offline grant được cấp bởi nguồn tin cậy, xác minh chữ ký/issuer/audience/device/subject và thời hạn.
- [ ] Có xử lý trường hợp grant đã bị revoke mà client chưa nhận được thông tin.
- [ ] Quy tắc offline expiry và clock-tampering phù hợp mức độ rủi ro.
- [ ] Mọi API write được server kiểm tra quyền và version hiện hành.

### Token và storage

- [ ] Access/refresh/ID token được dùng đúng vai trò.
- [ ] Dùng Authorization Code + PKCE khi phù hợp với OAuth native app.
- [ ] Không chứa token trong URL, log, analytics hoặc response cache ngoài ý muốn.
- [ ] Android dùng Keystore-backed secret protection; iOS dùng Keychain với accessibility phù hợp.
- [ ] Có kế hoạch token rotation, key loss, backup/restore và đăng nhập lại.
- [ ] Biometric/LocalAuthentication chỉ dùng cho local user presence/khóa theo policy.
- [ ] Dữ liệu và queue được phân tách theo account/tenant.
- [ ] Logout xóa/khóa đúng memory, token, local files, HTTP/image cache và grant theo policy.

### State và lifecycle

- [ ] UI có state SignedOut, Checking, OnlineVerified, OfflineLimited, LocalLocked, ReauthRequired hoặc mô hình tương đương.
- [ ] Không tự gán OnlineVerified chỉ vì network monitor báo connected.
- [ ] Không chuyển timeout/5xx thành server revoke.
- [ ] Không che security failure bằng fallback offline tùy tiện.
- [ ] Refresh/token rotation có single-flight và atomic session generation guard.
- [ ] 401 của resource API và invalid_grant ở refresh endpoint được phân loại đúng.
- [ ] 403 được diễn đạt là quyền, không là lỗi mạng.
- [ ] Request cũ không ghi đè token/state của account mới.
- [ ] Restore từ process death không tự suy phiên còn online.
- [ ] Login UI không xuất hiện lặp khi mạng chập chờn.
- [ ] Banner offline/trợ năng nói rõ giới hạn hành động.

### Offline writes và background

- [ ] Bản nháp local chỉ báo đã lưu sau commit bền vững.
- [ ] Pending queue có owner, operation ID và revision metadata.
- [ ] Worker không gửi operation khi chưa có auth hợp lệ.
- [ ] Token A không được dùng cho task B và ngược lại.
- [ ] Timeout có UNKNOWN_OUTCOME hoặc reconciliation, không tự coi rollback.
- [ ] Retry mutation được bảo vệ bằng idempotency khi có thể.
- [ ] Đồng bộ chỉ báo thành công sau acknowledgment của backend.
- [ ] BGTaskScheduler/WorkManager được dùng đúng giới hạn nền tảng.
- [ ] Keychain/Keystore accessibility có tính đến foreground/background.
- [ ] Logout offline mô tả rõ remote revoke còn chờ hoặc chưa xác nhận.

### Kiểm thử và vận hành

- [ ] Có test access expiry, offline grant expiry và account isolation.
- [ ] Có test revoke trong lúc offline, reconnect và auth rejection.
- [ ] Có test network timeout, TLS trust failure và invalid_grant riêng.
- [ ] Có test hai lượt refresh concurrent và token rotation.
- [ ] Có test delayed response A sau login B.
- [ ] Có test process death, device lock, local storage không khả dụng.
- [ ] Có test queue WAITING_AUTH, CONFLICT, UNKNOWN_OUTCOME và SYNCED.
- [ ] Có test font scale lớn, VoiceOver/TalkBack và nút logout offline.
- [ ] Log không chứa token, ghi chú thật hoặc ảnh nhạy cảm.
- [ ] Báo cáo QA phân biệt PASS/FAIL/BLOCKED/NOT RUN, không tự suy PASS khi chưa chạy.

## 37. Tài liệu chính thức và chuẩn liên quan

Các API phiên, OAuth provider và chính sách thiết bị thay đổi theo phiên bản thư viện/OS. Khi triển khai, đối chiếu tài liệu của nhà cung cấp danh tính và SDK mục tiêu.

### Chuẩn về phiên và OAuth

- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): authorization qua external user-agent, redirect và PKCE trong native app.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): hạn chế rủi ro interception authorization code.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật OAuth hiện đại.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint và ngữ nghĩa thu hồi token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách sử dụng và bảo vệ bearer token.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token và cơ chế xác thực trên OAuth 2.0.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): kiểm soát bảo mật và kiểm thử ứng dụng di động.

### Android

- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore): khóa mật mã và bảo vệ dữ liệu ứng dụng.
- [Android Developers — Biometric authentication](https://developer.android.com/identity/sign-in/biometric-auth): BiometricPrompt và cryptographic objects.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, đồng bộ và trạng thái offline.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): kiến trúc ViewModel/StateFlow và lifecycle state.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): xử lý tác vụ nền có điều kiện.
- [Android Developers — ConnectivityManager](https://developer.android.com/reference/android/net/ConnectivityManager): quan sát mạng, không thay auth verification.

### iOS

- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services): lưu và truy xuất các item bảo mật.
- [Apple Developer — SecItemAdd](https://developer.apple.com/documentation/security/secitemadd(_:_:)): thêm Keychain item.
- [Apple Developer — LocalAuthentication](https://developer.apple.com/documentation/localauthentication): xác thực người dùng tại thiết bị.
- [Apple Developer — ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession): authorization flows qua browser session hệ thống.
- [Apple Developer — NWPathMonitor](https://developer.apple.com/documentation/network/nwpathmonitor): theo dõi network path, không xác minh phiên.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): tác vụ nền theo điều kiện iOS.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): network tasks và các lựa chọn transfer.

## 38. Kết luận

**Thiết bị mất mạng không làm phiên tự trở thành “đã đăng xuất”, nhưng cũng không thể chứng minh người dùng vẫn có quyền hiện hành trên server.** Một thiết kế đúng cần nói rõ mức tri thức mà client đang có và giới hạn hành động tương ứng.

Các nguyên tắc trọng tâm:

1. **Đừng gộp mọi thứ vào isLoggedIn.** Có state riêng cho online verified, offline limited, revalidating, locked và reauthentication required.
2. **Offline access là quyền được cấp trước, có giới hạn**, được bảo vệ bằng storage/key policy và không tự thay server authorization.
3. **Token expiration không đồng nghĩa data deletion.** Hết access token, bị revoke refresh token và lỗi kết nối có xử lý khác nhau.
4. **Kết nối lại phải revalidate trước khi sync.** Không tự đổi network available thành authenticated hoặc pending thành synced.
5. **Account switch/logout phải cách ly tài khoản và request cũ.** Dùng generation/ID guard, bảo vệ Keychain/Keystore, database và operation queue.
6. **Đăng xuất offline chỉ xác nhận local logout.** Remote revocation phải có acknowledgment hoặc thông báo rõ chưa hoàn tất.
7. **Lưu offline và đồng bộ là hai giao dịch khác nhau.** Bản nháp đã commit local có thể tiếp tục chờ; việc gửi lại cần quyền hiện hành, version check và idempotency.
8. **Kiểm thử cả security lẫn UX.** Fake clock/endpoint và thiết bị thật phải bao phủ expiry, revoke, network failure, process death, màn hình khóa và trình đọc màn hình.

Trên Android, ViewModel/StateFlow kết hợp Keystore, repository và WorkManager tạo nền tảng cho phiên nhiều trạng thái. Trên iOS, Swift Concurrency/SwiftUI, Keychain và background APIs phục vụ mục tiêu tương tự nhưng có các quy tắc actor/Keychain accessibility riêng. Thành công không nằm ở việc màn hình hiển thị “đang đăng nhập” lâu nhất, mà ở chỗ ứng dụng **nói đúng điều đã xác minh, bảo vệ dữ liệu theo người dùng và vẫn cho phép làm việc ngoại tuyến trong giới hạn thực sự được cấp**.
