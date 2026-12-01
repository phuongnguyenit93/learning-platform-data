# Bảo vệ mã QR, bí mật OTP và thông tin đăng ký khỏi log và hỗ trợ

Khi bật xác thực đa yếu tố (MFA) bằng ứng dụng tạo mã TOTP, người dùng thường quét một **mã QR** rồi nhập mã sáu chữ số để hoàn tất đăng ký. Mã QR có vẻ chỉ là một bước tiện lợi, nhưng nó thường chứa **bí mật dùng để tạo ra mọi mã OTP trong tương lai**. Nếu ảnh QR, chuỗi thiết lập hoặc bí mật đó bị đưa vào nhật ký hệ thống, công cụ giám sát, ảnh chụp màn hình hay phiếu hỗ trợ, người không được phép có thể sao chép yếu tố xác thực mà **không cần cầm điện thoại của người dùng**.

Điểm cần phân biệt ngay:

- **Mã OTP hiện tại:** bằng chứng ngắn hạn, có thể hết hiệu lực hoặc đã dùng.
- **Bí mật OTP (shared secret/seed):** dữ liệu dài hạn để sinh nhiều mã OTP; khi lộ thường cần **thu hồi và đăng ký lại yếu tố**, không chỉ chờ mã hiện tại hết hạn.
- **Mã QR đăng ký TOTP:** thường là cách **mã hóa thông tin cấp phát, gồm seed**, không phải lớp mã hóa bảo mật riêng.
- **Dữ liệu đăng ký:** có thể gồm tài khoản, nhãn hiển thị, nhà phát hành, loại OTP, trạng thái đăng ký và thông tin thiết bị; không phải trường nào cũng bí mật như seed, nhưng vẫn cần bảo vệ quyền riêng tư và tính toàn vẹn.

Bài thuộc chương **Đăng ký và vòng đời yếu tố** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung là kiến thức **an toàn thông tin tổng quát**, không ràng buộc với bất kỳ ngôn ngữ lập trình hay sản phẩm xác thực nào.

Sau bài này, bạn sẽ biết cách đọc rủi ro trong mã QR cấp phát, thiết kế đăng ký OTP an toàn, đặt ranh giới cho hệ thống ghi log và nhân viên hỗ trợ, xây quy trình thu hồi khi nghi lộ seed và kiểm thử các đường rò rỉ thường bị bỏ sót.

## 1. Tài sản cần bảo vệ trong vòng đời yếu tố OTP

Một yếu tố OTP không chỉ có màn hình nhập mã. Nó có cả một vòng đời:

~~~mermaid
flowchart LR
    A[Yêu cầu đăng ký] --> B[Tạo seed]
    B --> C[Trình bày QR / URI cho người dùng]
    C --> D[Ứng dụng xác thực lưu seed]
    D --> E[Xác minh mã ban đầu]
    E --> F[Kích hoạt yếu tố]
    F --> G[Sử dụng và giám sát]
    G --> H{Thay thế / mất / nghi lộ?}
    H -- Không --> G
    H -- Có --> I[Thu hồi / khôi phục an toàn]
    I --> A
~~~

| Tài sản | Tính nhạy cảm | Điều cần bảo vệ |
| --- | --- | --- |
| **Seed TOTP/HOTP** | Rất cao | Bí mật, tính toàn vẹn, quyền truy cập và vòng đời |
| **QR/URI cấp phát có seed** | Rất cao, tương đương seed mà nó chứa | Không rò vào log, ảnh, công cụ bên thứ ba, ticket |
| **Mã OTP đang hiệu lực** | Cao nhưng thường ngắn hạn | Không ghi log/tiết lộ; giới hạn thử và chống dùng lại |
| **Credential/factor ID** | Dữ liệu nội bộ, không mặc nhiên là seed | Chống sửa/ghép sai tài khoản, hạn chế lộ không cần thiết |
| **Issuer, account label** | Có thể chứa email/định danh cá nhân | Tính đúng đắn và quyền riêng tư |
| **Trạng thái pending/active/revoked** | Thông tin điều khiển bảo mật | Không để client tự ý chuyển trạng thái |
| **Recovery codes** | Cao, nhưng **khác seed OTP** | Lưu độc lập, giới hạn sử dụng và bảo vệ đường khôi phục |
| **Sự kiện đăng ký/thu hồi** | Phục vụ kiểm toán | Đủ điều tra nhưng không chứa bí mật |

**Không đánh đồng mọi QR với TOTP seed.** QR dùng cho FIDO cross-device, ghép nối hoặc đăng nhập một lần có thể chứa một **token/định danh ghép nối ngắn hạn** thay vì shared secret TOTP. Cần kiểm tra **payload và cơ chế sử dụng thực tế**; nhưng bất kỳ QR nào cho phép tiếp quản một luồng xác thực cũng phải được bảo vệ theo mức rủi ro tương ứng.

## 2. Mã QR TOTP thực sự chứa gì?

Một dạng đăng ký TOTP thông dụng biểu diễn nội dung dưới dạng **URI với scheme otpauth**. QR thường chỉ chứa **biểu diễn trực quan của chuỗi URI** để ứng dụng xác thực đọc vào.

Ví dụ **chỉ có placeholder, không phải bí mật hợp lệ để sử dụng**:

~~~text
otpauth://totp/Example%20Service:user%40example.test
  ?secret=<SECRET_BASE32_PLACEHOLDER>
  &issuer=Example%20Service
  &algorithm=SHA1
  &digits=6
  &period=30
~~~

URI thực tế thường là **một dòng**; ví dụ xuống dòng để dễ đọc. Các tham số có ý nghĩa:

| Thành phần | Vai trò |
| --- | --- |
| **totp** hoặc **hotp** | Loại thuật toán OTP |
| **Nhãn tài khoản** | Giúp người dùng phân biệt tài khoản trong ứng dụng |
| **secret** | **Bí mật chung** mà authenticator và verifier sử dụng |
| **issuer** | Tên dịch vụ hiển thị trong ứng dụng; phải đúng và không gây hiểu nhầm |
| **algorithm, digits, period** | Thông số thuật toán, số chữ số và khoảng thời gian đối với TOTP |
| **counter** | Thông số thường dùng với HOTP để quản lý bộ đếm |

**Base32 không phải mã hóa bí mật.** Đây là một cách biểu diễn byte bằng ký tự. Người nhận được seed trong URI có thể nạp nó vào một authenticator khác và sinh mã theo cùng thuật toán. Người dùng **không cần nhập OTP hiện tại** mới khiến seed trở nên nhạy cảm.

### Hai vấn đề bảo mật khác nhau

1. **Tính bí mật của seed:** một bản sao QR/URI có thể cho phép tạo nhiều mã tương lai.
2. **Tính đúng đắn của seed và nhãn:** một QR bị thay thế trong luồng đăng ký có thể làm người dùng thiết lập nhầm yếu tố hoặc đưa dữ liệu xác thực vào một luồng không mong muốn.

Cần bảo vệ cả **không rò rỉ** và **không bị thay thế/tráo đổi** QR. HTTPS, phiên đăng nhập được xác minh, kiểm tra ngữ cảnh trên giao diện và hạn chế tài nguyên bên thứ ba đều có vai trò.

## 3. Vì sao lộ seed nghiêm trọng hơn lộ một mã OTP?

TOTP thông thường tính mã từ **seed và thời gian**; HOTP dùng **seed và bộ đếm**. Seed là dữ liệu dùng lặp lại trong thời gian yếu tố còn hoạt động.

Giả sử:

- Một người làm lộ **mã TOTP đang hiển thị**: mã chỉ có thể được sử dụng trong điều kiện và cửa sổ thời gian mà verifier chấp nhận, nếu chưa bị tiêu thụ.
- Người đó làm lộ **seed đăng ký**: người có bản sao có thể **tính mã mới** khi thời gian thay đổi, cho đến khi seed bị thu hồi hoặc thay thế.

Vì vậy, không được coi rò rỉ QR là sự cố nhỏ chỉ cần **đợi 30 giây**. Khoảng 30 giây chỉ là ví dụ về bước thời gian thường gặp, không phải thời lượng của mọi hệ thống.

**Seed bị lộ không tự động đồng nghĩa tài khoản đã bị chiếm:** kẻ tấn công có thể vẫn cần mật khẩu hoặc điều kiện xác thực khác. Tuy nhiên, **yếu tố sở hữu dựa trên seed không còn có thể được tin là chỉ người dùng kiểm soát**, và phải được xử lý như một yếu tố bị xâm phạm.

### Biết seed có chứng minh cầm điện thoại không?

Không. OTP dùng shared secret có thể bị sao chép, nên việc nhận mã đúng **không tự chứng minh một thiết bị vật lý duy nhất đang được sử dụng**. Nếu chính sách cần authenticator có khóa riêng khó trích xuất và xác thực gắn với dịch vụ, có thể cân nhắc **FIDO2/WebAuthn** thay vì cố coi TOTP seed là device-bound.

## 4. Mô hình đe dọa: seed có thể đi qua những ranh giới nào?

Hãy bắt đầu từ các chủ thể và hệ thống có cơ hội tiếp xúc với quá trình cấp phát:

- **Người dùng và thiết bị:** nhận QR, nhập seed thủ công, lưu trong authenticator.
- **Dịch vụ định danh:** tạo seed, quản lý trạng thái yếu tố và xác minh OTP.
- **Trình duyệt/ứng dụng đăng ký:** trình bày QR/URI trên màn hình.
- **Hạ tầng trung gian:** reverse proxy, API gateway, CDN, load balancer.
- **Hệ thống quan sát:** application logs, access logs, APM, distributed tracing, error reports, analytics, session replay.
- **Đội vận hành/hỗ trợ:** dashboard, quyền quản trị, ticket, chat, email, remote support.
- **Kho lưu trữ và sao lưu:** database, snapshot, backup, bản xuất chẩn đoán.

~~~mermaid
flowchart TD
    S[Dịch vụ định danh tạo seed] -->|Kênh được bảo vệ| B[Trình duyệt của người đăng ký]
    B -->|Quét QR| A[Ứng dụng authenticator]
    S -->|Lưu có kiểm soát| V[Kho bảo vệ seed]
    S -.->|Nguy cơ ghi payload| L[Log / APM / traces]
    B -.->|Nguy cơ chụp ảnh / chia sẻ| T[Ticket / chat / hỗ trợ]
    V -.->|Nguy cơ snapshot / backup| R[Kho sao lưu]
    L --> X[Người có quyền đọc log]
    T --> Y[Người tham gia hỗ trợ]
    R --> Z[Người quản lý backup]
~~~

**Mục tiêu của thiết kế:** những đối tượng chỉ cần biết **“yếu tố đã đăng ký thành công chưa?”** không nên nhìn thấy dữ liệu đủ để **tự tạo mã OTP**.

### Các đường rò rỉ cần tính đến

| Bề mặt | Cách seed/QR có thể xuất hiện | Biện pháp |
| --- | --- | --- |
| Access log của gateway | URI chứa secret được đặt vào đường dẫn/query HTTP | Không truyền seed qua URL HTTP; không log request nhạy cảm |
| Application log | Ghi toàn bộ object/request/response | Allowlist trường log, redaction trước khi ghi |
| Distributed tracing/APM | Tự động thu thập body, query, baggage hoặc exception | Tắt thu payload nhạy cảm, cấu hình scrub ở agent và backend |
| Analytics/session replay | Ghi lại DOM, ảnh hoặc biểu mẫu có QR | Không chạy replay ở màn hình cấp phát; mask nội dung nhạy cảm |
| Error report/crash dump | Dump state chứa seed | Loại/che secret trước khi thu báo cáo |
| Ticket/chat/email | Người dùng gửi ảnh QR hoặc nhân viên yêu cầu chụp màn hình | Quy trình hỗ trợ không thu seed; lọc và xử lý attachment |
| Backup/snapshot | Lưu database chứa seed trong bản sao khác | Mã hóa, phân quyền, retention, kiểm soát restore |
| Cache/trình duyệt | QR/URI được lưu trong cache hoặc history | Cache-control phù hợp, tránh URL chứa seed |
| SDK bên thứ ba | Script/extension được quyền đọc nội dung trang | Cô lập màn hình cấp phát, giới hạn script và quyền truy cập |

**Ẩn trường secret khỏi giao diện quản trị chưa đủ** nếu cùng giá trị vẫn xuất hiện ở trace, bản sao lưu hoặc phiếu hỗ trợ.

## 5. Quy trình đăng ký yếu tố an toàn

Một luồng TOTP nên có **trạng thái pending riêng** trước khi kích hoạt yếu tố.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant W as Website / ứng dụng
    participant S as Dịch vụ xác thực
    participant A as Authenticator
    U->>W: Yêu cầu thêm TOTP
    W->>S: Yêu cầu đăng ký trong phiên đã xác thực
    S->>S: Step-up, kiểm quyền, tạo seed và pending enrollment
    S-->>W: Dữ liệu cấp phát qua kênh được bảo vệ
    W-->>U: Hiển thị QR/secret tạm thời
    U->>A: Quét QR trong ứng dụng xác thực
    A-->>U: Hiển thị OTP
    U->>W: Nhập OTP xác minh ban đầu
    W->>S: Gửi OTP và enrollment ID
    S->>S: Kiểm đúng seed pending, giới hạn thử, thời hạn và trạng thái
    S-->>U: Kích hoạt thành công và thông báo
~~~

Các kiểm soát bắt buộc về mặt thiết kế:

1. **Xác minh quyền đăng ký:** người dùng phải được xác thực đủ mạnh, đặc biệt khi thêm một phương thức có thể dùng để vượt bảo vệ hiện tại.
2. **Sinh seed an toàn:** dùng nguồn ngẫu nhiên có chất lượng mật mã, độc lập giữa các tài khoản/yếu tố; với HOTP/TOTP cần đáp ứng độ dài entropy của chuẩn và chính sách.
3. **Pending enrollment:** liên kết seed mới với **tài khoản, phiên, mục đích và thời hạn**; không coi yếu tố đã active chỉ vì QR đã được hiển thị.
4. **Chuyển dữ liệu cấp phát qua kênh được bảo vệ:** HTTPS và bảo vệ session; không dùng URL công khai hoặc dịch vụ dựng QR bên thứ ba nhận secret.
5. **Xác minh mã ban đầu:** bắt buộc người dùng chứng minh đã đưa seed vào authenticator trước khi kích hoạt.
6. **Giới hạn thử và chống dùng lại:** áp dụng cho OTP xác minh; quản lý trạng thái trước các yêu cầu đồng thời.
7. **Kích hoạt có kiểm soát:** server tự xác lập trạng thái active chỉ khi kiểm tra đạt; tránh cho client quyết định.
8. **Thông báo và audit:** cho người dùng biết có yếu tố mới được thêm, nhưng **không lặp lại seed/QR trong thông báo**.

### Kiểm chứng mã không đồng nghĩa seed chỉ có một bản

Một mã TOTP đúng chứng minh **có ít nhất một bên giữ seed phù hợp** tại thời điểm kiểm tra. Nó **không chứng minh chỉ duy nhất điện thoại của người dùng có seed đó**. Vì thế, việc bảo vệ QR/seed **trong suốt quá trình cấp phát** vẫn quan trọng, kể cả sau khi verify PASS.

## 6. Sinh, lưu và xử lý seed ở verifier

TOTP/HOTP thông thường là cơ chế **bí mật chung**: authenticator và verifier đều cần sử dụng seed để tính/kiểm mã.

### Sinh seed

- Dùng **bộ sinh ngẫu nhiên an toàn mật mã**.
- Không suy ra seed từ email, user ID, timestamp, UUID dễ dự đoán hoặc mật khẩu.
- Không dùng lại một seed cho nhiều tài khoản hoặc nhiều yếu tố trừ khi một thiết kế đặc biệt được đánh giá an toàn; thực hành thông thường là **seed riêng**.
- Bảo vệ seed ngay từ thời điểm tạo, bao gồm buffer, object, lỗi và luồng chẩn đoán.
- Không thử “giấu” seed bằng Base32, Base64 hoặc đổi tên trường.

### Lưu trữ

Seed OTP cần được verifier sử dụng để tính hoặc kiểm mã. **Không thể chỉ lưu một hash một chiều của seed rồi dùng như xác minh mật khẩu thông thường** trong mô hình TOTP/HOTP chuẩn, vì việc tạo mã kỳ vọng cần có bí mật gốc hoặc một cơ chế mật mã được thiết kế tương đương.

Các phương án bảo vệ có thể bao gồm:

- **Mã hóa seed khi lưu** với khóa quản lý riêng, kiểm soát giải mã.
- **KMS/HSM hoặc dịch vụ xác thực tách biệt** để giảm số thành phần được quyền tiếp cận seed rõ.
- **Phân quyền tối thiểu** cho ứng dụng/verifier và tài khoản vận hành.
- **Mã hóa khi truyền** và bảo vệ luồng giữa các thành phần.
- **Audit truy cập quản trị** tới cơ sở dữ liệu/khóa mã hóa.
- **Rotation khóa mã hóa, backup và quy trình khôi phục** theo chính sách.
- Không trả seed trong API đọc tài khoản, response thông thường hay công cụ quản trị.

**Mã hóa ở trạng thái lưu không đủ nếu ứng dụng liên tục giải mã và ghi seed vào log**. Cần bảo vệ từ nguồn tạo tới bộ nhớ ứng dụng, truy xuất, kiểm mã và thu hồi.

### OTP code khác seed và recovery code

- **OTP code:** ngắn hạn, kiểm bằng seed; không log.
- **OTP seed:** bí mật dài hạn; có thể cần khả năng truy cập kiểm soát để tính mã.
- **Recovery code:** thường được cấp dưới dạng mã ngẫu nhiên dùng một lần; **có thể lưu dưới dạng hash được bảo vệ** cùng trạng thái đã dùng, nếu thiết kế verifier thích hợp.

Không áp dụng cùng một cơ chế lưu trữ cho mọi loại bí mật mà không xét cách nó được xác minh.

## 7. Trình bày QR/URI trên màn hình mà không phát tán seed

Màn hình đăng ký là thời điểm nhạy cảm nhất vì seed phải được đưa từ dịch vụ đến ứng dụng xác thực của người dùng.

### Thiết kế giao diện

- Chỉ hiển thị QR khi người dùng **đang ở luồng đăng ký được phép**, sau bước xác minh phù hợp.
- Truyền seed qua kênh được bảo vệ, sinh ảnh QR **trong thành phần đáng tin**; không gửi URI chứa seed tới dịch vụ tạo QR công cộng.
- Không để seed trong **URL HTTP** của trang, link chia sẻ, tham số phân tích, history hoặc referrer.
- Hạn chế thời gian hiển thị và khả năng xem lại trong luồng đăng ký; nếu rời trang, cần kiểm tra trạng thái và quyền trước khi cho tiếp tục.
- Chỉ cho xem **secret thủ công** khi thật sự cần; áp dụng cùng mức bảo vệ với QR.
- Không dùng công cụ analytics hoặc session replay thu DOM/ảnh ở trang cấp phát.
- Giới hạn script bên thứ ba, áp dụng các biện pháp bảo vệ nội dung web và phân quyền phù hợp.
- Cân nhắc chống cache lưu dữ liệu nhạy cảm ở trình duyệt/proxy bằng chính sách **Cache-Control** phù hợp, kết hợp không lưu URI ở history.
- Che thông tin tài khoản theo chính sách quyền riêng tư, tránh để nhãn/issuer giả mạo khiến người dùng quét nhầm.

**Một giới hạn kỹ thuật quan trọng:** khi seed được hiển thị cho người dùng, thiết bị hoặc trình duyệt đang kiểm soát trang có thể đọc được nó. Không thể giải quyết hoàn toàn rủi ro thiết bị đã bị xâm nhập chỉ bằng việc “ẩn mã sau vài giây”. Cần bảo vệ endpoint, website và quy trình đăng ký.

### QR có tự hết hạn không?

**Ảnh QR chứa seed tĩnh không tự hết hạn chỉ vì biến mất khỏi màn hình.** Điều thay đổi là **trạng thái seed tại verifier**:

- Nếu QR thuộc enrollment pending đã hết hạn và seed bị **hủy**, bản QR cũ không còn dùng để xác thực tài khoản.
- Nếu seed đã **được kích hoạt**, bản sao QR có thể tiếp tục tạo mã hợp lệ cho đến khi yếu tố bị thu hồi.
- Việc đóng trang hoặc xóa ảnh khỏi màn hình **không thu hồi seed đã active**.

Do đó, thời hạn của **giao diện**, **pending enrollment** và **yếu tố active** là ba khái niệm khác nhau.

## 8. Những nơi log và observability dễ vô tình lấy seed

Một lỗi thường gặp là log toàn bộ request/response để debug đăng ký lỗi. Nếu API trả về URI cấp phát hoặc QR base64, một bản log “bình thường” có thể chứa nguyên seed.

### Các kiểu log cần kiểm soát

| Lớp | Ví dụ nội dung nên ghi | Tuyệt đối tránh |
| --- | --- | --- |
| **Access log** | Method, route dạng mẫu, status, thời gian, correlation ID | Query string chứa seed, toàn bộ response body |
| **Application log** | Factor ID nội bộ, action, pending/active, reason code | Seed, QR data, otpauth URI, OTP |
| **Audit log** | Ai yêu cầu đăng ký, khi nào, kết quả, nguồn theo chính sách | Dữ liệu đủ để tạo mã |
| **Error log** | Mã lỗi và ngữ cảnh đã làm sạch | Exception dump có state/secret đầy đủ |
| **APM/tracing** | Span name, duration, status, ID giả danh/đã lọc | Request/response body, attributes chứa seed |
| **Session replay** | Không thu trang cấp phát hoặc che hoàn toàn theo khả năng công cụ | DOM/ảnh QR, trường nhập OTP/seed |
| **Analytics** | Sự kiện “enrollment_completed” và phép đo tổng hợp | QR/URI, mã OTP, tham số secret |

**Bảo vệ từ nơi thu thập**, không chỉ xóa trường ở bảng điều khiển sau khi dữ liệu đã đi qua nhiều hệ thống. Nếu agent giám sát thu body trước rồi backend mới che, seed có thể đã nằm trong buffer, network, hàng đợi hoặc bản sao khác.

### Allowlist tốt hơn “log mọi thứ rồi redact”

Một mẫu event an toàn hơn:

~~~json
{
  "event": "mfa_factor_enrollment",
  "correlation_id": "example-correlation-id",
  "factor_type": "totp",
  "factor_id": "example-internal-id",
  "phase": "verification",
  "result": "success",
  "reason_code": "verified",
  "secret_present": false
}
~~~

Đây là **event minh họa**, không phải schema bắt buộc. Không dùng **factor ID** làm khóa xác thực; nó chỉ là định danh quản lý. Tên trường **secret_present: false** không thay thế việc kiểm tra thực tế rằng payload/log không chứa seed.

### Đừng quên công cụ thử nghiệm

Trong môi trường kiểm thử, các tính năng **verbose debug**, lưu snapshot API, record network requests, chụp ảnh màn hình thất bại, artifact CI và hệ thống quản lý lỗi có thể giữ seed. Dù dữ liệu thử không phải tài khoản thật, tổ chức vẫn nên xây nguyên tắc log nhất quán để không vô tình mang cấu hình nguy hiểm sang production.

## 9. Đường URL, cache, referrer và bên thứ ba

Một **otpauth URI** có thể có tham số **secret** trong phần query của chính URI đó. Điều này là đặc trưng của **định dạng cấp phát**, nhưng không đồng nghĩa an toàn nếu đưa nó vào **HTTP URL** hoặc hệ thống log.

Phân biệt:

~~~text
QR chứa payload otpauth:
  otpauth://totp/...?...secret=<PLACEHOLDER>

KHÔNG nên đặt seed vào URL HTTP:
  https://service.example.test/setup?secret=<PLACEHOLDER>
~~~

Khi seed nằm trong URL web, nó có thể xuất hiện trong:

- Browser history và thanh địa chỉ.
- Access logs của máy chủ, proxy hoặc CDN.
- Công cụ phân tích URL và campaign tracking.
- Header referrer trong một số điều kiện điều hướng.
- Bookmark, link preview, công cụ chia sẻ màn hình hoặc ticket.
- Báo cáo lỗi, ảnh chụp màn hình và nhật ký trình duyệt.

**Cách an toàn hơn:** trả dữ liệu cấp phát qua một kênh xác thực được bảo vệ, không có seed trong URL; dùng response/header cache phù hợp; không gắn secret vào navigation hoặc analytics; tránh phụ thuộc script/QR rendering bên ngoài.

Các chính sách như **Referrer-Policy, Content Security Policy, Cache-Control** có thể giảm một số đường lộ trong web, nhưng **không thay việc loại seed khỏi URL và log ngay từ thiết kế**.

## 10. Quy trình hỗ trợ khách hàng: hỗ trợ mà không nhìn thấy seed

Một nhân viên hỗ trợ thường cần biết:

- Người dùng có yếu tố TOTP hay không.
- Yếu tố đang **pending/active/revoked**.
- Lần xác minh gần nhất thành công hay gặp lỗi.
- Có quá nhiều mã sai, đồng hồ lệch hoặc giới hạn thử không.
- Có cần khôi phục/thay thế yếu tố theo quy trình được phê duyệt không.

**Nhân viên hỗ trợ không cần nhìn thấy QR, otpauth URI hoặc shared secret** để trả lời những câu hỏi trên.

### Ranh giới quyền hỗ trợ

| Hành động | Hướng xử lý |
| --- | --- |
| Xem trạng thái MFA | Có thể cho vai trò được ủy quyền, chỉ metadata tối thiểu |
| Đọc hoặc xuất seed/QR | **Không cho phép** trong công cụ hỗ trợ thông thường |
| Đề nghị người dùng gửi ảnh QR | **Không**; hướng dẫn không chia sẻ seed |
| Đề nghị đọc OTP qua điện thoại/chat | **Không**; mã xác thực chỉ nhập trong luồng chính thức do người dùng khởi tạo |
| Gửi lại QR đang active | **Không**; không có lý do cấp lại bản seed cũ qua kênh hỗ trợ |
| Đặt lại yếu tố | Qua quy trình recovery có kiểm chứng, phê duyệt, audit và thông báo |
| Chẩn đoán TOTP sai | Kiểm tra thời gian, trạng thái, giới hạn thử, hướng dẫn tự kiểm trên ứng dụng |
| Nghi lộ seed | Kích hoạt thu hồi/thay thế và ứng phó sự cố |

### Một hướng dẫn an toàn cho người dùng

> “Bạn không cần gửi mã QR, secret key hoặc mã OTP cho chúng tôi. Hãy mở trang bảo mật chính thức trong tài khoản của bạn. Nếu không còn truy cập được ứng dụng xác thực, chúng tôi sẽ hướng dẫn quy trình khôi phục tài khoản theo chính sách.”

Đây là **mẫu trao đổi hỗ trợ**, không phải lý do bỏ qua kiểm chứng danh tính. Nếu một người gửi ảnh QR chủ động, đội hỗ trợ phải **xử lý như bí mật đã có nguy cơ lộ**, không chỉ xóa hình trong khung chat rồi cho tiếp tục sử dụng seed đó mà không đánh giá.

### Remote support và chia sẻ màn hình

Nếu cần hướng dẫn trực tiếp:

- Yêu cầu **ẩn màn hình QR, seed và recovery codes** trước khi chia sẻ.
- Không đề nghị nhân viên điều khiển ứng dụng authenticator hoặc nhập mã thay người dùng.
- Không quay màn hình đăng ký với QR thật.
- Nếu phần mềm ghi hình cuộc hỗ trợ, tắt ghi hoặc xử lý vùng nhạy cảm theo quy định và kiểm tra có lưu bản gốc không.
- Hạn chế dùng các ảnh chụp “để chứng minh lỗi”, vì ảnh có thể chứa seed.

## 11. Tình huống rò qua ticket, email hoặc ứng dụng chat

Vấn đề không dừng ở việc “không nên chia sẻ”. Các hệ thống hỗ trợ có thể có **nhiều người xem, bản sao, thông báo email, tích hợp bot và thời hạn lưu dài**.

Một phiếu hỗ trợ chứa ảnh QR có thể bị nhân bản sang:

- Email thông báo ticket.
- Kho attachment hoặc bản sao lưu.
- Công cụ tìm kiếm nội bộ.
- Bot tích hợp chat hoặc hệ thống phân loại.
- Bản xuất phục vụ báo cáo/đào tạo.
- Môi trường phát triển hoặc staging dùng dữ liệu ticket.

### Quy trình xử lý khi phát hiện

1. Hạn chế quyền xem ticket/attachment và dừng lan truyền thêm.
2. Xác định **seed thuộc tài khoản/yếu tố nào**, nếu có thể mà không tiếp tục sao chép nội dung nhạy cảm.
3. **Thu hồi/đăng ký lại yếu tố** theo mức rủi ro và trạng thái hiện tại.
4. Gỡ hoặc che nội dung trong các bản sao có thể kiểm soát theo quy trình dữ liệu; kiểm tra hệ thống tích hợp, bản xuất, thông báo và retention.
5. Ghi nhận sự kiện theo định danh, phạm vi, thời điểm — **không chép seed vào biên bản**.
6. Thông báo người dùng và hỗ trợ họ tạo yếu tố mới qua luồng chính thức.
7. Xem lại quyền và quy định gửi attachment để tránh lặp.

**Xóa ảnh khỏi một ticket không thể chứng minh mọi bản sao đã biến mất.** Khi seed active đã lộ ra một môi trường không được kiểm soát, phương án đáng tin hơn thường là **thu hồi seed cũ** thay vì chỉ tìm cách che dấu vết.

## 12. Pending enrollment, timeout và kiểm soát yêu cầu đồng thời

Một triển khai an toàn cần phân biệt các trạng thái:

~~~text
not_enrolled
    |
    v
pending  --verify đúng--> active
    |                       |
    |--expire/cancel------> discarded
                            |
active --revoke/replace--> revoked
~~~

Cần xem kỹ:

- **Pending không phải active.** QR đã tạo nhưng chưa được người dùng xác minh không nên mặc nhiên cấp thêm một yếu tố đăng nhập.
- **TTL pending:** hết hạn thì vô hiệu dữ liệu đăng ký đó; các yêu cầu xác minh muộn bị từ chối.
- **Một yêu cầu có chủ sở hữu rõ:** pending seed phải gắn với tài khoản và phiên/ngữ cảnh được phép.
- **Giới hạn đồng thời:** nếu hai luồng đăng ký mở cùng lúc, không cho xác minh mã của luồng A để kích hoạt seed của luồng B.
- **Không tự tái sử dụng seed pending đã hủy:** khi người dùng bắt đầu lại, nên dùng seed mới và vô hiệu hóa thông tin cấp phát cũ.
- **Không duy trì bản sao seed ở cache ứng dụng không có quản lý vòng đời** sau khi request thất bại.
- **Kích hoạt và cập nhật trạng thái có tính nguyên tử:** tránh trường hợp cùng một yêu cầu vừa bị hủy vừa được kích hoạt.
- **Thông báo khi active:** giúp người dùng nhận ra yếu tố bị thêm trái phép.

### Khi người dùng quét QR rồi không xác minh

Ứng dụng của họ có thể vẫn giữ seed pending, nhưng **verifier không được coi nó là yếu tố active**. Sau khi pending hết hạn hoặc hủy, mã từ seed đó không được dùng để đăng nhập. Người dùng nên xóa mục TOTP cũ khỏi ứng dụng và bắt đầu lại từ luồng chính thức.

### Khi QR đã active bị chụp

Việc **đăng xuất, đóng tab hoặc hết TTL giao diện** không vô hiệu một seed đã active. Phải **thu hồi và thay thế yếu tố** nếu seed bị lộ hoặc nghi lộ ở mức cần hành động.

## 13. Sao lưu, khôi phục và thay đổi authenticator

Seed có thể xuất hiện trong **backup/snapshot database**, nhưng cũng có thể nằm trong **bản sao lưu authenticator của người dùng**, tùy ứng dụng và chính sách.

### Phía dịch vụ

- Mã hóa và phân quyền backup chứa seed.
- Bảo vệ khóa giải mã và quyền restore; kiểm toán truy cập.
- Đặt retention, chính sách xóa và xử lý vòng đời yếu tố đã thu hồi.
- Không gửi bản xuất database có seed cho nhà cung cấp hỗ trợ khi chỉ cần metadata.
- Kiểm tra môi trường khôi phục không vô tình **kích hoạt lại seed đã revoked** do restore trạng thái cũ.
- Không sao chép dữ liệu seed production sang môi trường test thiếu bảo vệ.

### Phía người dùng

- Ứng dụng authenticator có thể hỗ trợ backup hoặc đồng bộ; cần hiểu liệu seed có được **sao lưu, chuyển máy hoặc đồng bộ** và bằng cách nào.
- Nếu mất thiết bị, dùng **authenticator dự phòng/recovery codes** hoặc quy trình recovery theo chính sách.
- Khi thay thiết bị, hạn chế việc gửi QR qua email/chat để “chuyển cho tiện”; ưu tiên **đăng ký lại hoặc cơ chế chuyển đổi an toàn**.
- Sau khi đăng ký thiết bị mới, **thu hồi yếu tố cũ** nếu không còn được tin cậy.

**Không tự khẳng định TOTP luôn bị khóa vào một điện thoại.** Vì seed có thể được sao chép, khả năng đồng bộ và khôi phục phải được tính trong mô hình đe dọa.

### Recovery codes không phải QR provisioning

Mã khôi phục dùng một lần cũng rất nhạy cảm, nhưng thường không giống TOTP seed: mã khôi phục có thể bị **tiêu thụ từng mã** và verifier có thể lưu dưới dạng hash phù hợp. Không đưa chúng vào log hoặc gửi cho nhân viên hỗ trợ; khi nghi lộ, cần thu hồi/tạo lại theo chính sách.

## 14. Nghi lộ seed: đánh giá và ứng phó

Khi phát hiện QR/URI/seed trong log, ticket, screenshot, APM hoặc bản xuất, không chỉ hỏi **“mã OTP gần nhất đã bị dùng chưa?”**. Cần đánh giá liệu người không được phép đã có **bản sao bí mật lâu dài**.

### Các bước ưu tiên

1. **Khoanh vùng:** seed thuộc tài khoản/yếu tố nào, đang pending hay active, tồn tại ở hệ thống nào, từ khi nào?
2. **Chặn lan truyền:** vô hiệu ghi thêm secret vào log/trace/ticket; hạn chế quyền truy cập những bản đã có.
3. **Đánh giá truy cập:** ai hoặc hệ thống nào có thể đã đọc, tải hoặc đồng bộ bản sao?
4. **Bảo vệ tài khoản:** nếu seed active có khả năng lộ, ưu tiên **thu hồi seed cũ và đăng ký seed mới** qua kênh xác thực an toàn.
5. **Kiểm tra dấu hiệu chiếm quyền:** lịch sử đăng nhập, thiết bị/phiên lạ, thay MFA/recovery và các hành động sau đăng nhập.
6. **Thu hồi phiên/token khi cần:** nếu có dấu hiệu tài khoản đã bị chiếm, không dừng ở việc thay seed.
7. **Thông báo và hỗ trợ:** hướng dẫn người dùng theo kênh chính thức, không yêu cầu họ gửi lại QR/seed.
8. **Xử lý bản sao và nguyên nhân gốc:** redaction/removal theo chính sách, đánh giá retention, chỉnh cấu hình APM/log/analytics và regression tests.

### Quyết định thu hồi theo trạng thái

| Trạng thái | Đánh giá | Phản ứng điển hình |
| --- | --- | --- |
| **Pending, chưa active** | Seed có thể chưa có quyền xác thực tài khoản | Hủy pending, tạo seed mới, kiểm luồng đăng ký |
| **Active, seed chỉ có bản sao trong môi trường tin cậy giới hạn** | Vẫn cần xem quyền truy cập và mục đích lưu | Giảm thiểu lưu trữ, đánh giá rủi ro; chính sách có thể yêu cầu rotation |
| **Active, QR/seed đã vào ticket/log nhiều người xem hoặc kênh ngoài** | Không thể khẳng định chỉ chủ tài khoản giữ seed | **Thu hồi và đăng ký lại**, điều tra phiên/hành động |
| **Đã revoked, nhưng seed còn trong log/backup** | Không nên còn xác thực được, vẫn cần bảo vệ dữ liệu | Xác minh thu hồi thật, làm sạch bản sao theo chính sách |
| **Seed bị lộ kèm dấu hiệu tài khoản chiếm quyền** | Nguy cơ không giới hạn ở yếu tố OTP | Ứng phó sự cố tài khoản, phiên, quyền và thông báo |

**Rotation seed không đồng nghĩa chỉ đổi số TOTP.** Rotation đúng nghĩa phải tạo **shared secret mới**, thay đổi trạng thái verifier, hủy secret cũ và đăng ký authenticator mới an toàn.

## 15. Kiểm thử bảo mật đường cấp phát và quan sát

Kiểm thử nên dùng **tài khoản, seed và mã QR giả trong môi trường được phép**. Không tạo ảnh hoặc bản xuất từ tài khoản người dùng thật chỉ để test công cụ log.

| Test case | Kết quả mong đợi |
| --- | --- |
| API trả dữ liệu provisioning | Chỉ phiên/luồng có quyền nhận được; kênh được bảo vệ |
| Seed xuất hiện trong HTTP URL | **FAIL**; loại secret khỏi URL |
| Access log/gateway có request đăng ký | Không chứa seed, QR/URI hoặc OTP |
| Application log khi tạo QR | Chỉ event metadata, không chứa seed |
| Tracing/APM khi enrollment lỗi | Không thu body/header/exception chứa secret |
| Analytics/session replay trên trang QR | Không ghi hình/DOM chứa QR hoặc otpauth URI |
| Chụp screenshot tự động khi test fail | Không lưu QR hoặc seed thật vào artifact |
| Support mở trang trạng thái MFA | Xem metadata cho phép, **không thấy seed** |
| Support thử export QR đã active | Bị từ chối, có audit phù hợp |
| Người dùng gửi QR vào ticket | Có quy trình hạn chế truy cập, phản ứng và thông báo |
| Pending hết hạn | Mã từ seed pending không kích hoạt được yếu tố |
| Mã xác minh đúng cho pending khác | Không kích hoạt nhầm tài khoản/luồng |
| Hai yêu cầu activate cùng pending | Không tạo hai kết quả thành công ngoài dự kiến |
| Seed đã bị revoked | Mã tính từ seed cũ không được chấp nhận |
| Restore từ backup cũ | Không tự kích hoạt lại yếu tố đã revoked |
| Đăng ký seed mới | Không đưa seed cũ/seed mới vào log, thông báo hoặc ticket |
| Đổi phương thức MFA | Yêu cầu xác minh quyền thay đổi phù hợp |
| Recovery thiếu authenticator | Không tự bỏ kiểm tra danh tính bằng cách hỏi thông tin công khai |
| Có lỗi hệ thống giám sát | Không bật log toàn bộ secret như phương án chữa cháy |

### Kiểm tra không rò rỉ có chứng minh an toàn tuyệt đối?

Không. Một bài kiểm thử scan log bằng seed giả có thể phát hiện một số đường lộ, nhưng **không chứng minh mọi đường truy xuất đều an toàn**. Cần thêm cấu hình hạn chế ghi dữ liệu, review công cụ APM, phân quyền, audit và kiểm tra các bản sao lưu/dịch vụ tích hợp.

Đặc biệt, log có thể lưu **giá trị đã biến đổi** như Base64, Base32, URL encoding, JSON escaping hoặc ảnh QR. Đừng chỉ tìm một chuỗi plaintext duy nhất rồi kết luận không có rò rỉ.

## 16. Tình huống thực tế và cách ra quyết định

### Tình huống A — QR bị đưa vào log debug

Một lập trình viên bật chế độ ghi toàn bộ response để điều tra lỗi đăng ký. Response có otpauth URI.

**Phân tích:** log có thể chứa seed dài hạn dù mật khẩu không bị ghi. Cần ngừng thu dữ liệu, xác định tài khoản/yếu tố liên quan, hạn chế quyền xem và xử lý thu hồi theo trạng thái seed. Sửa chính sách log theo allowlist thay vì xóa một dòng rồi tiếp tục ghi response nguyên vẹn.

### Tình huống B — Người dùng gửi screenshot cho hỗ trợ

Người dùng gặp lỗi quét QR và gửi ảnh màn hình đăng ký vào ticket.

**Phân tích:** screenshot có thể là bản sao seed. Hỗ trợ nên ngừng yêu cầu chia sẻ ảnh nhạy cảm, hạn chế bản đã nhận, hướng dẫn tạo lại seed khi cần và xác định liệu seed đã active hoặc bị lộ ra ngoài phạm vi kiểm soát hay chưa.

### Tình huống C — Dùng dịch vụ web dựng QR bên ngoài

Dịch vụ gửi otpauth URI tới một API tạo QR công cộng để tải ảnh về hiển thị.

**Phân tích:** bên thứ ba có thể nhìn thấy seed. Nên tạo QR trong thành phần được tin cậy, không chuyển secret ra ngoài ranh giới cần thiết. Nếu đã dùng, đánh giá và xử lý các seed bị ảnh hưởng.

### Tình huống D — QR biến mất sau một phút

Màn hình đã tự đóng, nhưng yếu tố TOTP được kích hoạt và trước đó có người chụp QR.

**Phân tích:** thời hạn hiển thị **không làm seed hết hiệu lực**. Cần thu hồi và đăng ký seed mới khi có nguy cơ lộ; không chỉ chờ một phút.

### Tình huống E — Nhân viên hỗ trợ muốn “xem lại QR”

Đội hỗ trợ đề nghị thêm nút xem QR cho tài khoản đã active để tiện chẩn đoán.

**Phân tích:** đây là tăng bề mặt lộ seed, không phải nhu cầu hỗ trợ thông thường. Thay bằng **metadata trạng thái, lỗi kiểm mã, hướng dẫn đồng hồ, quy trình reset/re-enroll** với quyền phù hợp.

### Tình huống F — Khôi phục backup cũ

Hệ thống từng thu hồi một seed, nhưng restore database từ bản sao trước thời điểm thu hồi làm yếu tố trở lại trạng thái active.

**Phân tích:** đây là lỗi **vòng đời thu hồi**, không chỉ lỗi backup. Cần cơ chế phục hồi/reconcile trạng thái, audit và test bảo đảm credential revoked không sống lại.

### Tình huống G — Hai tab đăng ký cùng lúc

Người dùng mở hai tab, mỗi tab có seed khác nhau. Tab A xác minh mã nhưng server kích hoạt seed của tab B.

**Phân tích:** thiếu ràng buộc pending enrollment với request/phiên. Cần kiểm tra enrollment ID, seed tương ứng, trạng thái và thao tác cập nhật nguyên tử.

### Tình huống H — TOTP seed bị đồng bộ sang thiết bị không mong muốn

Ứng dụng xác thực của người dùng hỗ trợ sao lưu/đồng bộ; tài khoản đồng bộ bị xâm nhập.

**Phân tích:** seed có thể không còn chỉ trên một điện thoại. Cần đánh giá mức bảo vệ hệ sinh thái, thu hồi/yêu cầu đăng ký lại nếu nghi bị sao chép, cân nhắc authenticator mật mã gắn dịch vụ/thiết bị cho mức bảo đảm cao hơn.

## 17. Bài tập tự đánh giá

**Bài 1 — Phân loại bí mật.** So sánh OTP sáu chữ số, TOTP seed, QR otpauth và recovery code về thời gian hiệu lực, khả năng sao chép và phản ứng khi lộ.

**Bài 2 — Đọc QR cấp phát.** Trong một URI otpauth có **secret, issuer, account label, digits, period**, trường nào phải được bảo vệ như bí mật dài hạn? Trường nào có thể là dữ liệu cá nhân hoặc phải chống sửa?

**Bài 3 — Phân tích log.** Một trace ghi nguyên response của endpoint đăng ký MFA. Liệt kê ít nhất năm điểm cần kiểm tra để xác định seed có bị lan sang APM, dashboard, export, retention hoặc support hay không.

**Bài 4 — Hỗ trợ người dùng.** Viết một câu trả lời cho người dùng muốn gửi QR qua chat để đội IT “kiểm tra giúp”, nhưng vẫn hướng dẫn họ giải quyết vấn đề an toàn.

**Bài 5 — Pending và active.** QR được tạo nhưng người dùng chưa nhập mã xác minh. Seed này đã là yếu tố đăng nhập chưa? Server phải làm gì khi pending hết hạn?

**Bài 6 — Seed bị chụp ảnh.** QR đã active có thể bị sao chép. Vì sao đợi mã OTP hiện tại hết hạn không đủ? Hành động nào thật sự làm seed cũ vô hiệu?

**Bài 7 — URL và cache.** Giải thích sự khác nhau giữa otpauth URI được mã hóa bên trong QR và việc đưa seed vào query string của URL HTTPS trang đăng ký.

**Bài 8 — Recovery.** Người dùng mất điện thoại TOTP, còn nhân viên hỗ trợ chỉ có quyền xem trạng thái MFA. Thiết kế đường khôi phục không cần lộ seed/OTP cho nhân viên.

**Bài 9 — Restore.** Một seed revoked xuất hiện lại sau restore. Nêu cách kiểm thử và những trạng thái cần bảo vệ để không tái kích hoạt yếu tố đã hủy.

**Bài 10 — Thiết kế kiểm soát.** Lập checklist cho bốn vai trò **người dùng, dịch vụ xác thực, đội vận hành, đội hỗ trợ** để seed không bị phát tán ngoài đường cấp phát.

### Gợi ý đáp án cốt lõi

- QR TOTP **thường chứa seed**, không phải ảnh trang trí vô hại.
- Seed bị sao chép có thể tạo nhiều OTP tương lai; **đổi mã theo thời gian không thu hồi seed**.
- Trạng thái **pending** phải được xác minh trước khi thành **active**.
- Đội hỗ trợ thường chỉ cần **metadata và công cụ thu hồi/khôi phục**, không cần khả năng đọc seed.
- **Log, APM, ảnh chụp, session replay, ticket và backup** là những bề mặt phải kiểm soát.
- Khi seed active có nguy cơ lộ ngoài ranh giới tin cậy, **thu hồi và đăng ký seed mới** thường đáng tin hơn chỉ xóa ảnh khỏi một màn hình.

## 18. Checklist nghiệm thu

- [ ] Seed được tạo bằng nguồn ngẫu nhiên an toàn và riêng cho từng yếu tố.
- [ ] QR/URI có seed được phân loại và xử lý như **bí mật cấp cao**.
- [ ] Đăng ký yếu tố yêu cầu xác thực/step-up phù hợp và đúng chủ tài khoản.
- [ ] Pending enrollment có **tài khoản, phiên, TTL, trạng thái** và mã xác minh trước kích hoạt.
- [ ] Không kích hoạt yếu tố chỉ vì QR được hiển thị hoặc quét.
- [ ] QR được trình bày qua kênh được bảo vệ, không gửi tới dịch vụ dựng QR ngoài tin cậy.
- [ ] Secret không xuất hiện trong URL HTTP, access log, browser history hoặc referrer.
- [ ] Application logs và audit logs dùng **allowlist metadata**, không ghi OTP/seed.
- [ ] APM/tracing/error reporting không thu request/response body hay state chứa seed.
- [ ] Analytics/session replay/screenshot tự động không thu màn hình QR.
- [ ] Cache, script bên thứ ba và quyền truy cập UI đăng ký được giới hạn.
- [ ] Verifier bảo vệ seed khi lưu, truyền, giải mã và backup.
- [ ] Hỗ trợ khách hàng không có nút xem/xuất seed hay QR đang active.
- [ ] Nhân viên hỗ trợ không yêu cầu gửi OTP, QR hoặc recovery code qua chat/email.
- [ ] Có quy trình xử lý khi người dùng vô tình gửi QR vào ticket.
- [ ] Seed pending hết hạn được hủy; seed revoked không được dùng lại.
- [ ] Restore từ backup không làm seed revoked quay trở lại active.
- [ ] Khi nghi lộ seed, có quy trình **thu hồi, đăng ký lại và rà soát phiên/tài khoản**.
- [ ] Có audit/thông báo khi thêm, thay hoặc xóa yếu tố mà không chứa secret.
- [ ] Kiểm thử bao gồm log/tracing, screenshot, URL, hỗ trợ, concurrent enrollment và incident response.

## 19. Tổng kết

**Mã QR đăng ký TOTP thường chính là một cách chuyển shared secret sang ứng dụng xác thực.** Ảnh QR và chuỗi otpauth không mã hóa bí mật; chúng có thể bị sao chép, lưu trong log hoặc gửi đi vô tình. Khác với OTP ngắn hạn, **seed bị lộ có thể tiếp tục tạo mã mới cho đến khi bị thu hồi**.

Một thiết kế bảo mật đầy đủ phải kiểm soát **toàn bộ vòng đời yếu tố**: tạo seed, hiển thị QR, xác minh trước kích hoạt, bảo vệ lưu trữ và backup, giới hạn quyền hỗ trợ, theo dõi sự cố và thu hồi khi nghi lộ. Đặc biệt:

- **Không đưa seed vào URL, log, traces, APM, analytics hoặc ticket.**
- **Không cho bộ phận hỗ trợ xem/xuất QR/seed để chẩn đoán thông thường.**
- **Không xem việc ẩn màn hình QR là đã thu hồi bí mật.**
- **Không xem seed TOTP là vật chỉ có thể nằm trên một điện thoại.**
- **Không kích hoạt lại yếu tố revoked qua restore hoặc luồng đăng ký lỗi.**

**Thông điệp chính:** *Bảo vệ MFA không chỉ là kiểm tra mã OTP khi đăng nhập; còn là bảo vệ bí mật cấp phát ngay từ lần quét QR đầu tiên và giữ ranh giới đó trong log, hỗ trợ, sao lưu và mọi thao tác khôi phục.*

### Hướng đọc thêm

- **RFC 4226 — HOTP:** thuật toán OTP dựa trên bộ đếm, bí mật chung và các cân nhắc bảo mật.
- **RFC 6238 — TOTP:** OTP dựa trên thời gian và những yêu cầu liên quan.
- **NIST Digital Identity Guidelines, SP 800-63B:** authenticator, vòng đời đăng ký/thu hồi, bí mật dùng chung và mức bảo đảm.
- **OWASP Multifactor Authentication Cheat Sheet:** thiết kế MFA, thay yếu tố, khôi phục và kiểm soát hỗ trợ.
- **OWASP Logging Cheat Sheet:** loại trừ thông tin nhạy cảm khỏi nhật ký và bảo vệ các đường thu thập dữ liệu.

Các tiêu chuẩn và sản phẩm có thể được cập nhật. Khi triển khai hệ thống thực, cần đối chiếu tài liệu hiện hành, kiểm tra chính sách tổ chức và pháp luật áp dụng; bài học giải thích nguyên tắc thiết kế, không phải cấu hình bắt buộc cho mọi dịch vụ.
