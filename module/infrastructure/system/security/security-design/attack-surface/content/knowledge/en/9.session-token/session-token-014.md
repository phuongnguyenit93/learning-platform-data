# Cross-device session

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích cách quản lý phiên khi một người dùng đăng nhập trên nhiều thiết bị, phân biệt phiên tài khoản với phiên của từng thiết bị, thiết kế cơ chế đăng ký và nhận diện thiết bị có giới hạn, đồng thời quản lý token, thời hạn, rotation và thu hồi độc lập. Bạn cũng sẽ biết cách xây dựng danh sách phiên đang hoạt động, hỗ trợ đăng xuất một thiết bị hoặc tất cả thiết bị, bảo vệ luồng xác thực chéo thiết bị, đồng bộ trạng thái thu hồi và kiểm thử an toàn.

## 1. Cross-device session là gì?

**Cross-device session** là cách ứng dụng quản lý các phiên truy cập của cùng một tài khoản trên nhiều thiết bị hoặc client khác nhau, ví dụ laptop, điện thoại, máy tính bảng, trình duyệt khác hoặc ứng dụng desktop. Người dùng có thể đăng nhập trên nhiều thiết bị cùng lúc, chuyển tiếp công việc giữa các thiết bị và quản lý những phiên còn hoạt động.

Một tài khoản có thể có nhiều phiên đồng thời. Mỗi phiên đại diện cho một lần đăng nhập hoặc một ngữ cảnh client cụ thể, có định danh, thời điểm tạo, thời hạn, trạng thái và thông tin quản lý riêng. Khi điện thoại bị mất, người dùng có thể thu hồi phiên của điện thoại mà vẫn giữ phiên trên laptop. Khi tài khoản bị xâm nhập, người dùng hoặc quản trị viên có thể kết thúc tất cả phiên.

Ví dụ một người dùng đăng nhập trên ba client:

```mermaid
flowchart TD
    U[Account: user-123]
    U --> S1[Session A: laptop browser]
    U --> S2[Session B: mobile app]
    U --> S3[Session C: tablet browser]
    S1 --> V1[Cookie / session record A]
    S2 --> V2[Refresh token family B]
    S3 --> V3[Cookie / session record C]
```

Các phiên cùng thuộc một tài khoản nhưng có thể dùng cơ chế xác thực và lưu trữ khác nhau. Cookie phiên của trình duyệt không nên được sao chép sang ứng dụng di động; refresh token của mobile không nên được dùng làm credential cho browser. Mỗi client cần có credential và chính sách phù hợp với nền tảng của nó.

## 2. Phân biệt tài khoản, thiết bị và phiên

Ba khái niệm này cần được mô hình hóa riêng:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tài khoản (*account*) | Danh tính người dùng trong hệ thống | Một khách hàng hoặc nhân viên |
| Thiết bị/client (*device/client*) | Thiết bị hoặc ứng dụng mà người dùng sử dụng | iPhone, laptop, browser profile, desktop app |
| Phiên (*session*) | Một lần xác thực và trạng thái truy cập được cấp cho client | Phiên đăng nhập Chrome trên laptop |

Một thiết bị có thể có nhiều phiên theo thời gian, chẳng hạn sau khi đăng xuất rồi đăng nhập lại. Một thiết bị cũng có thể có nhiều tài khoản. Một tài khoản có thể có nhiều phiên trên cùng một thiết bị, ví dụ hai browser profile hoặc hai ứng dụng khác nhau.

Vì vậy, không nên dùng một `device_id` duy nhất để thay thế session identifier. Session ID là credential dùng để truy cập phiên; device identifier là metadata hoặc định danh thiết bị được quản lý theo một mục đích riêng. Biết device ID không được phép tạo ra phiên đăng nhập hoặc chứng minh người dùng đang kiểm soát thiết bị.

### 2.1. Session độc lập theo client

Mỗi lần đăng nhập nên tạo một session record riêng, có thể thu hồi độc lập. Việc này giới hạn tác động khi một thiết bị bị mất hoặc một credential bị lộ. Session record nên liên kết với account ID, client/device record nếu có, trạng thái xác thực, thời hạn và metadata cần thiết.

### 2.2. Không đồng nhất device recognition với authentication

Ứng dụng có thể nhận diện thiết bị dựa trên thông tin đã đăng ký, cookie thiết bị, khóa công khai hoặc tín hiệu môi trường. Những tín hiệu này hỗ trợ đánh giá rủi ro và hiển thị danh sách phiên, nhưng không tự chứng minh người đang dùng thiết bị là chủ tài khoản.

Fingerprint trình duyệt, địa chỉ IP, User-Agent, model thiết bị và vị trí ước lượng có thể thay đổi hoặc bị giả mạo. Không nên dựa duy nhất vào chúng để bỏ qua MFA hoặc cấp quyền. Nếu dùng device binding bằng khóa mật mã, cần xác định cách tạo, bảo vệ, xoay vòng và thu hồi khóa đó.

## 3. Kiến trúc quản lý phiên nhiều thiết bị

Một kiến trúc thường có identity service cấp phiên, session store quản lý trạng thái, API gateway hoặc backend xác minh request, và client lưu credential theo nền tảng.

```mermaid
flowchart TD
    A[Account / Identity service] --> B[Session manager]
    B --> C[(Session store)]
    B --> D[Device registry]
    W[Web browser] -->|Cookie A| G[API gateway / backend]
    M[Mobile app] -->|Access token + refresh token B| G
    T[Tablet browser] -->|Cookie C| G
    G -->|Validate session/token| C
    U[Session management UI] -->|Revoke one / revoke all| B
    B --> E[Revocation event]
    E --> G
```

Các nguyên tắc thiết kế:

- Mỗi lần đăng nhập tạo credential riêng cho client hoặc phiên.
- Session store có thể liên kết phiên với account và device metadata nhưng không coi device metadata là bằng chứng xác thực.
- Credential được lưu bằng cơ chế phù hợp với nền tảng.
- Refresh token được giới hạn, rotation và phát hiện reuse nếu kiến trúc sử dụng.
- Người dùng có thể xem và thu hồi phiên theo quyền được phép.
- Thu hồi phải có hiệu lực trên mọi backend, cache và region liên quan.
- Thay đổi mật khẩu, MFA, role hoặc trạng thái tài khoản có thể kích hoạt thu hồi theo policy.

Không cần thiết phải có một dịch vụ device registry riêng cho mọi ứng dụng. Với hệ thống nhỏ, metadata thiết bị có thể nằm trong session record. Điều quan trọng là dữ liệu và trách nhiệm được xác định rõ, và việc thu hồi phiên không phụ thuộc vào một thông tin thiết bị dễ giả mạo.

## 4. Đăng nhập trên thiết bị mới

Khi người dùng đăng nhập trên thiết bị mới, hệ thống cần xác thực người dùng theo chính sách, đánh giá rủi ro và tạo một phiên mới. Không nên sao chép session ID đang hoạt động từ thiết bị cũ sang thiết bị mới chỉ để tạo trải nghiệm tiếp tục đăng nhập.

Một luồng tham khảo:

1. Client mới gửi yêu cầu đăng nhập qua kênh được bảo vệ.
2. Identity service xác minh thông tin đăng nhập và yêu cầu MFA hoặc step-up authentication theo rủi ro.
3. Server tạo session identifier hoặc token mới dành riêng cho client đó.
4. Session record được lưu với account, thời điểm, loại client, trạng thái xác thực và thời hạn.
5. Người dùng nhận thông báo đăng nhập mới nếu policy yêu cầu.
6. Client lưu credential trong vùng lưu trữ phù hợp với nền tảng.
7. Backend kiểm tra session/token ở mọi request tiếp theo.

Nếu người dùng chọn “tin cậy thiết bị này”, cần làm rõ tác động: lựa chọn đó có thể giảm số lần MFA trong một khoảng thời gian, nhưng không nên bỏ qua xác thực cho mọi hành động nhạy cảm. Trạng thái trusted device cần thời hạn, khả năng thu hồi và bằng chứng đăng ký; nó không nên được suy ra chỉ từ việc một cookie còn tồn tại.

## 5. Lưu trữ credential theo nền tảng

Credential của phiên phải được lưu ở nơi phù hợp với loại client. Mục tiêu là giảm khả năng bị đọc bởi ứng dụng khác, mã độc hoặc script không đáng tin cậy.

| Client | Cách lưu trữ thường dùng | Lưu ý bảo mật |
|---|---|---|
| Web browser | Cookie `Secure`, `HttpOnly`, `SameSite` cho session | Tránh lưu session credential dài hạn trong `localStorage`; đánh giá CSRF và XSS |
| iOS app | Keychain hoặc cơ chế bảo vệ credential của hệ điều hành | Chọn accessibility class phù hợp; xử lý backup, migration và thiết bị bị jailbreak theo policy |
| Android app | Android Keystore kết hợp lưu trữ được bảo vệ | Bảo vệ khóa và token; xem xét backup, thiết bị root và app integrity như tín hiệu rủi ro |
| Desktop app | Credential store của hệ điều hành | Tránh file cấu hình hoặc plaintext; giới hạn quyền tiến trình và backup |
| CLI/service client | Secret manager, credential helper hoặc workload identity | Ưu tiên credential ngắn hạn; tránh token trong command history và log |

Không có kho lưu trữ client nào loại bỏ hoàn toàn rủi ro khi thiết bị đã bị chiếm quyền. Cần kết hợp thời hạn, scope, rotation, thu hồi và bảo vệ thiết bị. Với ứng dụng di động, không hardcode client secret hoặc private key dùng chung trong binary; mã ứng dụng có thể bị phân tích.

## 6. Refresh token rotation và phát hiện reuse

Ứng dụng native thường dùng access token ngắn hạn và refresh token để xin access token mới. Refresh token có giá trị cao vì có thể duy trì quyền truy cập lâu hơn access token.

Với refresh token rotation, mỗi lần sử dụng token hợp lệ để đổi token mới, server phát hành refresh token tiếp theo và vô hiệu hóa token trước. Nếu token cũ bị dùng lại sau khi đã được xoay vòng, đây có thể là dấu hiệu token đã bị sao chép.

Một mô hình tham khảo:

```mermaid
flowchart TD
    A[Refresh token R1] --> B[Token endpoint]
    B --> C{R1 hợp lệ và chưa dùng?}
    C -->|Có| D[Thu hồi R1]
    D --> E[Phát hành access token + R2]
    C -->|Không / reuse| F[Đánh dấu token family có rủi ro]
    F --> G[Thu hồi family hoặc yêu cầu xác thực lại]
```

Refresh token rotation cần xử lý request đồng thời từ cùng một client. Nếu hai request hợp lệ dùng cùng refresh token gần như cùng lúc, một request có thể bị hiểu nhầm là reuse. Client và server cần cơ chế đồng bộ, idempotency hoặc grace policy được thiết kế cẩn thận, đồng thời vẫn bảo đảm token cũ không thể bị dùng lại tùy ý.

Refresh token nên được ràng buộc với client/session hoặc token family, có scope và thời hạn phù hợp, được lưu an toàn và có khả năng thu hồi. Không ghi token vào log, analytics hoặc URL. Với ứng dụng hỗ trợ nhiều thiết bị, token family của một thiết bị nên độc lập để thu hồi thiết bị đó mà không vô hiệu hóa mọi client khác, trừ khi có sự kiện bảo mật yêu cầu revoke-all.

## 7. Danh sách thiết bị và phiên đang hoạt động

Một trang quản lý phiên giúp người dùng nhận biết nơi tài khoản đang được sử dụng và chủ động kết thúc phiên không còn cần thiết.

Thông tin hiển thị có thể gồm:

- Tên client hoặc loại thiết bị, ví dụ trình duyệt desktop hoặc ứng dụng mobile.
- Thời điểm đăng nhập và hoạt động gần nhất.
- Vị trí ước lượng hoặc IP đã rút gọn nếu có nhu cầu rõ ràng.
- Trạng thái phiên: hiện tại, đang hoạt động, hết hạn hoặc đã thu hồi.
- Tín hiệu thiết bị đã đăng ký hoặc phương thức xác thực gần nhất.
- Hành động kết thúc phiên này hoặc tất cả phiên khác.

Chỉ hiển thị metadata cần thiết để người dùng nhận diện phiên. Không hiển thị session ID, access token, refresh token, khóa thiết bị hoặc thông tin nhạy cảm. Vị trí IP chỉ là ước lượng và có thể sai; giao diện nên diễn đạt rõ điều đó để tránh kết luận nhầm có xâm nhập.

### 7.1. Phiên hiện tại

Giao diện có thể đánh dấu phiên đang dùng để người dùng tránh vô tình đăng xuất khỏi thiết bị hiện tại. Nếu người dùng chọn thu hồi phiên hiện tại, cần xác định hành vi rõ ràng: vô hiệu hóa phía server, xóa credential và chuyển về trạng thái chưa đăng nhập.

### 7.2. Kết thúc một phiên

Khi người dùng thu hồi một thiết bị, backend cần kiểm tra quyền sở hữu tài khoản, xác định session record hoặc token family tương ứng, cập nhật trạng thái revoked và phát sự kiện để các node khác cập nhật cache. Không dựa vào device label do client gửi để xác định phiên cần thu hồi.

### 7.3. Kết thúc tất cả phiên

Revoke-all thường được dùng khi nghi ngờ tài khoản bị xâm nhập, đổi mật khẩu hoặc người dùng muốn kết thúc mọi phiên. Thao tác cần được xác nhận rõ, audit và thực hiện nhất quán trên toàn bộ thiết bị. Có thể giữ lại phiên hiện tại nếu policy cho phép, nhưng giao diện phải mô tả chính xác kết quả.

## 8. Đồng bộ thu hồi trên nhiều máy chủ và vùng

Trong hệ thống phân tán, thu hồi phiên ở một node không đủ nếu node khác vẫn dùng cache cũ. Cần có cơ chế để mọi thành phần xác minh đều nhận biết phiên đã bị thu hồi trong thời gian phù hợp với rủi ro.

Các mô hình có thể dùng:

- **Shared session store:** mọi node đọc trạng thái từ kho phiên chung.
- **Revocation event:** dịch vụ phiên phát sự kiện để gateway và service xóa cache hoặc cập nhật trạng thái.
- **Session/account version:** mỗi tài khoản có phiên bản hoặc mốc thu hồi; session chỉ hợp lệ nếu khớp trạng thái hiện tại.
- **Token introspection:** resource server hỏi authorization server về trạng thái token khi cần.
- **Short-lived access token:** giảm thời gian còn hiệu lực của token đã phát hành trước khi refresh token bị thu hồi.

Mỗi mô hình có đánh đổi về độ trễ, tính sẵn sàng và tải hệ thống. Với thao tác nhạy cảm, cần cân nhắc kiểm tra trạng thái mới nhất thay vì chỉ tin cache dài hạn. Nếu event bị mất hoặc một region bị tách mạng, cần có cơ chế đồng bộ lại và giới hạn hành vi fail-open.

Không nên tuyên bố revoke-all đã hoàn tất chỉ vì API nhận yêu cầu. Hệ thống cần có cách xác nhận các validator quan trọng đã áp dụng trạng thái thu hồi hoặc ghi nhận thời gian tối đa để trạng thái có hiệu lực toàn hệ thống.

## 9. Cross-device authentication bằng QR hoặc mã ghép nối

Một số ứng dụng cho phép người dùng đăng nhập thiết bị mới bằng cách quét QR hoặc nhập mã từ một thiết bị đã đăng nhập. Cơ chế này thuận tiện nhưng tạo một luồng cấp quyền giữa hai thiết bị và cần được thiết kế như một giao thức xác thực riêng.

Luồng ghép nối tham khảo:

```mermaid
sequenceDiagram
    participant N as Thiết bị mới
    participant S as Auth service
    participant O as Thiết bị đã đăng nhập
    N->>S: Tạo pairing request
    S-->>N: Pairing code/QR ngắn hạn
    O->>S: Quét QR và xác thực phiên hiện tại
    S-->>O: Hiển thị thiết bị, ứng dụng và yêu cầu
    O->>S: Người dùng xác nhận rõ ràng
    S-->>N: Hoàn tất pairing và cấp credential mới
```

Các kiểm soát cần có:

- Pairing code đủ ngẫu nhiên, có thời hạn ngắn, dùng một lần và có thể hủy.
- Yêu cầu ghép nối được ràng buộc với đúng client, transaction và mục đích.
- Thiết bị đã đăng nhập phải hiển thị rõ thiết bị mới, ứng dụng, thời điểm và quyền sắp được cấp.
- Người dùng phải xác nhận rõ ràng; không tự động phê duyệt chỉ vì QR được quét.
- Server kiểm tra trạng thái phiên của thiết bị phê duyệt và quyền của tài khoản.
- Credential mới được cấp riêng cho thiết bị mới; không gửi lại session cookie hoặc refresh token của thiết bị cũ.
- Giới hạn số pairing request, số lần thử mã và khả năng polling.
- Có thể hủy pairing từ một trong hai thiết bị và ghi audit event.

QR hoặc pairing code là thông tin mang quyền trong một giao dịch ngắn hạn. Nếu bị chụp hoặc chuyển tiếp, người khác có thể cố gắng hoàn tất ghép nối. Thiết bị phê duyệt cần xác minh nội dung yêu cầu và người dùng không nên quét QR đăng nhập từ trang hoặc thông điệp không đáng tin cậy.

### 9.1. Chống login phishing và approval fatigue

Kẻ tấn công có thể hiển thị QR của một phiên đăng nhập do họ khởi tạo và dụ nạn nhân quét bằng thiết bị đang đăng nhập. Nếu nạn nhân xác nhận mà không hiểu yêu cầu, tài khoản có thể được ghép với thiết bị của kẻ tấn công.

Giảm rủi ro bằng cách hiển thị ngữ cảnh dễ hiểu, yêu cầu xác nhận rõ, cho biết loại thiết bị và vị trí ước lượng, không dùng thông báo mơ hồ chỉ có nút “Approve”, giới hạn số yêu cầu pending và cảnh báo khi có nhiều yêu cầu liên tiếp. Người dùng cần có cách từ chối và báo cáo yêu cầu không phải do họ khởi tạo.

### 9.2. Liên kết giữa passkey và thiết bị khác

Một số luồng passkey cho phép dùng điện thoại để xác thực trên laptop thông qua QR và kênh gần như Bluetooth. Đây là quy trình xác thực chéo thiết bị; nó không có nghĩa session của điện thoại được sao chép sang laptop. Sau khi xác thực, ứng dụng hoặc relying party tạo phiên riêng cho client mới theo giao thức và policy.

## 10. Device binding và tín hiệu tin cậy

Device binding có thể liên kết phiên hoặc credential với một khóa được tạo và giữ trong vùng bảo vệ của thiết bị. Khi có request, client chứng minh quyền kiểm soát khóa thay vì chỉ gửi một bearer token có thể sao chép.

Các cơ chế có thể gặp:

- Khóa phần cứng hoặc khóa trong secure enclave/keystore.
- Proof-of-possession token hoặc cơ chế ràng buộc token với khóa.
- Mutual TLS cho client hoặc workload phù hợp.
- Device certificate do tổ chức cấp và quản lý.
- Attestation hoặc tín hiệu integrity của nền tảng.

Device binding có thể giảm giá trị của token bị sao chép sang thiết bị khác, nhưng không loại bỏ mọi rủi ro. Malware có thể thao tác trên chính thiết bị đã đăng ký; khóa có thể bị mất, reset hoặc không còn truy cập được; attestation có thể không có trên mọi nền tảng. Cần có quy trình khôi phục và thu hồi thiết bị.

Không dùng fingerprint trình duyệt như một bí mật. Fingerprint có thể thay đổi do cập nhật, cài extension, quyền riêng tư hoặc cấu hình mạng; nó cũng có thể bị giả mạo. Dùng fingerprint làm một tín hiệu rủi ro nhẹ, không làm credential duy nhất.

## 11. Quản lý quyền và thay đổi trạng thái tài khoản

Các phiên trên nhiều thiết bị có thể tồn tại trong khi quyền của tài khoản thay đổi. Ví dụ, người dùng bị gỡ khỏi tenant, mất role quản trị hoặc tài khoản bị đình chỉ. Hệ thống cần quyết định thay đổi nào áp dụng ngay, thay đổi nào yêu cầu reauthentication và thay đổi nào thu hồi toàn bộ phiên.

Các sự kiện nên được xem xét:

- Đổi hoặc reset mật khẩu.
- Thay đổi MFA hoặc phương thức xác thực.
- Thêm hoặc gỡ role, group hoặc tenant membership.
- Tài khoản bị suspend, disable hoặc delete.
- Quản trị viên thu hồi quyền hoặc phát hiện compromise.
- Thiết bị bị báo mất hoặc bị xóa khỏi danh sách tin cậy.
- Refresh token reuse hoặc dấu hiệu session theft.

Với ứng dụng đa tenant, mỗi request cần xác minh quyền theo trạng thái membership hiện tại hoặc cơ chế cache có invalidation đáng tin cậy. Không giữ role cũ vô thời hạn trong session record. Nếu quyền được snapshot để tối ưu, phải có cơ chế phiên bản hoặc sự kiện thu hồi khi quyền thay đổi.

## 12. Bảo vệ quyền riêng tư khi quản lý thiết bị

Danh sách thiết bị và phiên có thể chứa IP, vị trí ước lượng, loại thiết bị, tên trình duyệt, thời điểm hoạt động và tín hiệu bảo mật. Đây là dữ liệu có thể liên kết với người dùng và thói quen sử dụng.

Nguyên tắc xử lý:

- Chỉ thu thập metadata cần thiết cho bảo mật và quản lý phiên.
- Giải thích mục đích thu thập và thời hạn lưu giữ.
- Không thu thập fingerprint quá chi tiết nếu không có nhu cầu rõ ràng.
- Giới hạn quyền truy cập lịch sử phiên cho người dùng và vai trò vận hành phù hợp.
- Rút gọn hoặc làm mờ IP/vị trí khi không cần giá trị đầy đủ.
- Xóa hoặc ẩn danh metadata cũ theo chính sách retention.
- Không hiển thị credential hoặc khóa thiết bị trong giao diện quản lý phiên.

Nếu hiển thị vị trí, cần nói rõ đó là ước lượng từ mạng và có thể không chính xác. Không dùng vị trí ước lượng làm bằng chứng duy nhất để kết luận tài khoản bị xâm nhập.

## 13. Kiểm kê cross-device session

Inventory nên thể hiện cơ chế phiên theo client và mối liên hệ giữa account, device và session.

Các trường có thể gồm:

| Trường | Mục đích |
|---|---|
| Session ID/reference | Định danh nội bộ; không lưu hoặc hiển thị bearer credential nguyên dạng |
| Account ID | Tài khoản sở hữu phiên |
| Client type | Browser, iOS, Android, desktop, CLI hoặc service |
| Device reference | Tham chiếu thiết bị đã đăng ký nếu có |
| Authentication method | Password, MFA, passkey, SSO hoặc device credential |
| Created / last active | Thời điểm tạo và hoạt động gần nhất |
| Idle / absolute expiry | Chính sách hết hạn |
| Token family reference | Liên kết refresh token rotation nếu có, không lưu token thực |
| Device trust state | Trusted, untrusted, unknown hoặc revoked theo policy |
| Scope / tenant context | Phạm vi quyền và tenant áp dụng |
| Revocation state | Active, revoked, expired hoặc compromised |
| Validator / region | Thành phần và vùng có trách nhiệm xác minh |
| Owner / last verified | Nhóm chịu trách nhiệm và thời điểm xác minh |

Ví dụ bản ghi minh họa:

```yaml
session_reference: SESS-REF-9021
account_id: USER-123
client_type: mobile_app
device_reference: DEVICE-77
authentication_method:
  - password
  - mfa
created_at: "2026-11-20T09:15:00Z"
last_active_at: "2026-11-28T08:30:00Z"
idle_expiry: policy_defined
absolute_expiry: policy_defined
token_family_reference: TF-77
device_trust_state: registered
tenant_context: TENANT-42
revocation_state: active
validator: identity-session-service
owner: identity-platform-team
last_verified: "2026-11-28"
```

Đây là ví dụ cấu trúc. Không lưu session ID thực, access token, refresh token, private key hoặc cookie vào inventory. Dùng ID tham chiếu nội bộ không thể sử dụng như credential.

## 14. Kiểm thử cross-device session có kiểm soát

Kiểm thử cần có scope rõ ràng: ứng dụng, môi trường, loại thiết bị, tài khoản thử nghiệm, số phiên, thao tác pairing và quyền thu hồi. Không sử dụng session hoặc thiết bị của người dùng thật nếu không có ủy quyền riêng.

Quy trình tham khảo:

1. **Đăng nhập nhiều client:** tạo phiên thử nghiệm riêng trên browser, mobile hoặc desktop và xác minh mỗi phiên có record/credential riêng.
2. **Kiểm tra danh sách phiên:** xác minh metadata hiển thị đúng, không lộ token hoặc thông tin nhạy cảm.
3. **Thu hồi một phiên:** kết thúc phiên của thiết bị thử nghiệm A và xác minh các phiên B/C vẫn hoạt động theo policy.
4. **Thu hồi tất cả:** thực hiện revoke-all và xác minh mọi validator, region và refresh token family liên quan đều từ chối credential cũ.
5. **Kiểm tra rotation:** xác minh refresh token cũ bị vô hiệu hóa sau khi đổi và reuse được phát hiện theo thiết kế.
6. **Kiểm tra thay đổi quyền:** gỡ role hoặc tenant membership rồi xác minh phiên hiện có không giữ quyền cũ ngoài thời gian cho phép.
7. **Kiểm tra thiết bị tin cậy:** xác minh việc đăng ký, đổi tên, mất thiết bị và thu hồi device binding.
8. **Kiểm tra QR pairing:** xác minh code hết hạn, dùng một lần, gắn đúng client và cần xác nhận rõ từ thiết bị đã đăng nhập.
9. **Kiểm tra đồng bộ:** xác minh cache, replica và region nhận trạng thái thu hồi trong giới hạn đã quy định.
10. **Kiểm tra log và cảnh báo:** bảo đảm không ghi credential, đồng thời phát hiện sự kiện đăng nhập mới, revoke và refresh reuse.

Ưu tiên dùng test account, môi trường staging, thiết bị kiểm thử và provider sandbox. Không cố tình đánh cắp token, quét QR của người khác, tạo tải refresh đồng thời lớn hoặc gửi hàng loạt push approval. Với race condition, dùng test harness giới hạn và theo dõi tài nguyên theo kế hoạch được duyệt.

## 15. Giám sát và ứng phó sự cố

Các tín hiệu cần theo dõi:

- Đăng nhập mới trên thiết bị hoặc client chưa từng thấy.
- Nhiều phiên được tạo trong thời gian ngắn cho cùng tài khoản.
- Refresh token cũ bị sử dụng lại sau rotation.
- Một session xuất hiện từ nhiều ngữ cảnh không hợp lý trong thời gian ngắn.
- Thử pairing hoặc xác nhận QR thất bại lặp lại.
- Revoke-one hoặc revoke-all được thực hiện, đặc biệt từ tài khoản quản trị.
- Phiên tiếp tục hoạt động sau khi tài khoản bị suspend hoặc quyền bị thu hồi.
- Trạng thái trusted device thay đổi ngoài quy trình.
- Một region hoặc node không nhận được sự kiện thu hồi.

Khi có dấu hiệu compromise:

1. Xác định tài khoản, client, session reference, token family và khoảng thời gian liên quan.
2. Thu hồi phiên hoặc token family nghi bị lộ; dùng revoke-all nếu phạm vi chưa rõ hoặc rủi ro cao.
3. Yêu cầu xác thực lại và MFA theo policy.
4. Thu hồi device binding hoặc thiết bị đã đăng ký nếu cần.
5. Xác minh trạng thái thu hồi đã lan đến mọi validator và region.
6. Bảo toàn audit log đã loại bỏ credential và bằng chứng liên quan.
7. Điều tra nguyên nhân như malware, phishing, QR pairing abuse, token storage hoặc lỗi đồng bộ.
8. Thông báo cho người dùng và chủ sở hữu dịch vụ theo quy trình.
9. Cập nhật inventory, sửa kiểm soát và kiểm thử lại.

Không nên lưu session ID hoặc refresh token nguyên dạng trong log để điều tra. Dùng session reference, token family ID hoặc hash/HMAC được thiết kế cho correlation mà không tạo thêm kho bearer credential.

## 16. Ví dụ: quản lý phiên cho nền tảng SaaS

Một người dùng của nền tảng SaaS đăng nhập bằng trình duyệt laptop và ứng dụng di động. Sau đó họ dùng điện thoại để xác thực passkey cho laptop mới thông qua QR pairing.

Hệ thống tạo ba phiên độc lập: browser laptop, mobile app và browser laptop mới. Phiên web dùng cookie host-only có `Secure`, `HttpOnly` và `SameSite`; mobile app lưu refresh token trong vùng lưu trữ bảo vệ của hệ điều hành; browser mới nhận cookie riêng sau khi pairing được xác nhận.

Trang “Thiết bị và phiên” hiển thị loại client, thời điểm đăng nhập, hoạt động gần nhất và vị trí ước lượng. Người dùng có thể kết thúc riêng phiên điện thoại bị mất. Backend thu hồi session record và token family của mobile, phát sự kiện đến gateway và xác minh credential cũ không còn hoạt động. Phiên laptop vẫn dùng được.

Nếu quản trị viên phát hiện tài khoản bị chiếm, họ có thể revoke-all. Identity service đánh dấu tất cả session và refresh token family đã thu hồi, tăng account session version và phát sự kiện. Các node kiểm tra phiên bản mới; access token ngắn hạn đã phát hành trước đó bị giới hạn theo thời gian sống hoặc được introspect đối với thao tác nhạy cảm.

## 17. Những hiểu lầm thường gặp

- **“Một tài khoản chỉ nên có một session ID.”** Nhiều thiết bị cần các phiên độc lập để quản lý và thu hồi riêng.
- **“Device ID là credential đăng nhập.”** Device reference chỉ là định danh hoặc metadata; không thay thế xác thực.
- **“Copy cookie sang thiết bị mới là cách tiếp tục phiên.”** Mỗi client nên có credential riêng được cấp sau xác thực.
- **“Fingerprint trình duyệt chứng minh thiết bị tin cậy.”** Fingerprint thay đổi và có thể giả mạo; chỉ nên dùng như tín hiệu rủi ro.
- **“Revoke trên một node là đủ.”** Cache, replica và region khác có thể vẫn chấp nhận phiên nếu không đồng bộ.
- **“Refresh token rotation không cần xử lý request đồng thời.”** Retry và concurrency có thể tạo false positive hoặc lỗ hổng reuse nếu không thiết kế đúng.
- **“QR được quét là có thể tự động đăng nhập.”** Cần ràng buộc transaction và xác nhận rõ trên thiết bị đã xác thực.
- **“Trusted device không cần MFA nữa.”** Trạng thái tin cậy có thời hạn và không loại bỏ step-up cho thao tác nhạy cảm.
- **“IP khác là bằng chứng tài khoản bị xâm nhập.”** IP và vị trí có thể thay đổi; cần nhiều tín hiệu và ngữ cảnh.
- **“Revoke-all hoàn tất ngay khi API trả thành công.”** Cần xác minh trạng thái đã có hiệu lực trên các validator liên quan.

## 18. Checklist cross-device session review

- [ ] Mỗi lần đăng nhập trên client/thiết bị có session hoặc token family riêng chưa?
- [ ] Account, device và session được mô hình hóa riêng chưa?
- [ ] Device metadata có được xem là tín hiệu thay vì bằng chứng xác thực duy nhất không?
- [ ] Credential được lưu theo cơ chế an toàn phù hợp với browser, mobile, desktop và CLI chưa?
- [ ] Refresh token có rotation, expiry, reuse detection và revoke theo thiết bị không?
- [ ] Người dùng có thể xem và nhận diện phiên mà không lộ credential không?
- [ ] Revoke-one và revoke-all có cập nhật server-side state và mọi validator không?
- [ ] Cache, replica và multi-region có đồng bộ thu hồi trong giới hạn quy định không?
- [ ] Đổi mật khẩu, MFA, role, tenant hoặc trạng thái tài khoản có kích hoạt xử lý phiên phù hợp không?
- [ ] QR pairing có code ngẫu nhiên, ngắn hạn, dùng một lần và xác nhận rõ ràng không?
- [ ] Device binding có quy trình đăng ký, mất thiết bị, khôi phục và thu hồi không?
- [ ] Metadata thiết bị và vị trí có được giảm thiểu, bảo vệ và lưu giữ theo policy không?
- [ ] Log có correlation mà không chứa session ID hoặc token nguyên dạng không?
- [ ] Kiểm thử đã xác minh revoke-one, revoke-all, token reuse và quyền trên nhiều thiết bị trong scope chưa?
- [ ] Có cảnh báo cho đăng nhập mới, pairing bất thường và lỗi đồng bộ thu hồi không?

## Kết luận

Cross-device session cho phép một tài khoản truy cập từ nhiều thiết bị nhưng cần quản lý từng phiên độc lập, credential riêng và khả năng thu hồi có hiệu lực toàn hệ thống. Khi tách account, device và session; bảo vệ token theo nền tảng; hỗ trợ quản lý phiên, rotation và revoke; thiết kế QR pairing có xác nhận; đồng bộ trạng thái trên các node và giám sát hành vi bất thường, đội ngũ có thể duy trì trải nghiệm đa thiết bị mà vẫn giới hạn tác động khi một thiết bị hoặc credential bị xâm phạm.
