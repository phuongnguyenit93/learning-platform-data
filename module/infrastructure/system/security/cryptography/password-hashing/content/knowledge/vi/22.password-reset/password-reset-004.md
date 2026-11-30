# Thời hạn reset: thiết kế thời gian sống an toàn cho token đặt lại mật khẩu

**Thời hạn reset** là khoảng thời gian mà một **token hoặc mã xác nhận đặt lại mật khẩu** còn được phép dùng để hoàn tất quy trình khôi phục tài khoản. Khi thời hạn đã hết, máy chủ phải từ chối việc dùng token đó để thay đổi mật khẩu, kể cả khi người dùng vẫn giữ email chứa liên kết và trang web còn hiển thị nút xác nhận.

Ví dụ: hệ thống tạo một liên kết đặt lại mật khẩu lúc 10:00 UTC với thời gian sống (*time to live*, TTL) 20 phút. Nếu chính sách xác định thời điểm hết hạn là 10:20 UTC, việc gửi yêu cầu hoàn tất lúc 10:19:59 có thể hợp lệ, nhưng lúc **10:20:00 trở đi phải bị từ chối**. Những con số này chỉ minh họa cách tính; **không có một TTL phù hợp cho mọi sản phẩm**.

Thời hạn reset ngắn giúp thu hẹp khoảng thời gian kẻ tấn công có thể sử dụng một liên kết bị lấy cắp. Nhưng **TTL không thay thế** token ngẫu nhiên đủ mạnh, dùng một lần, giới hạn số lần thử, xác minh quyền sở hữu kênh và quản lý phiên sau khôi phục.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hash với mã hóa thông thường, dùng salt và work factor với Argon2id, bcrypt, scrypt, PBKDF2, cũng như bảo vệ đăng nhập và nâng cấp hash. Bài thuộc chương **Đặt lại mật khẩu**, tập trung vào việc **quy định, kiểm tra và thực thi thời hạn reset** trong toàn bộ vòng đời của một yêu cầu khôi phục.

## 1. Phân biệt thời hạn reset với thời hạn của các đối tượng khác

Một tài khoản có thể đồng thời tồn tại nhiều loại dữ liệu có hạn dùng. Không được dùng một TTL chung mà không xét mục đích.

| Đối tượng | Được dùng để làm gì? | Quan hệ với thời hạn reset |
|---|---|---|
| **Reset token/link** | Chứng minh người dùng đang nắm một thử thách khôi phục hợp lệ để đặt mật khẩu mới | Có hạn dùng ngắn và phải vô hiệu sau khi được sử dụng |
| **Mã OTP khôi phục** | Người dùng nhập mã được chuyển qua kênh được phép | Có hạn dùng, số lần thử tối đa và chống đoán trực tuyến nghiêm ngặt |
| **Phiên đăng nhập** | Thực hiện các hành động khi đã xác thực | Có hạn dùng riêng; không tự kéo dài theo reset token |
| **Phiên khôi phục tạm** | Cho phép tiếp tục đúng bước đã chứng minh trong quy trình reset | Phải có phạm vi hẹp và hạn dùng riêng; không được trở thành phiên đăng nhập đầy đủ |
| **Password hash** | Dùng để verify mật khẩu | Không phải mã dùng một lần; không có TTL kiểu link reset |
| **Email thông báo** | Báo sự kiện bảo mật hoặc hướng dẫn người dùng | Có thể còn nằm trong hộp thư rất lâu sau khi token đã hết hạn |

**Token reset không phải mật khẩu cũ, cũng không phải access token đăng nhập.** Nó chỉ nên trao quyền đặt một mật khẩu mới trong một luồng đã định. Hệ thống không được dùng token reset để bỏ qua MFA, truy cập dữ liệu tài khoản, đổi email hay cấp một phiên có quyền đầy đủ nếu không có quyết định bảo mật riêng.

## 2. Đối thủ có thể lợi dụng cửa sổ thời gian như thế nào?

Giả sử hệ thống gửi một liên kết reset qua email. Đối thủ có thể lấy được liên kết từ hộp thư bị xâm nhập, lịch sử trình duyệt, log URL, proxy, công cụ phân tích, ảnh chụp màn hình hoặc việc người dùng chuyển tiếp email. Nếu liên kết **không bao giờ hết hạn**, đối thủ có cơ hội sử dụng nó rất lâu sau khi yêu cầu reset được tạo.

TTL thu hẹp cơ hội đó:

~~~text
10:00  Tạo token reset và lưu expires_at = 10:20
10:03  Email được gửi tới người dùng
10:07  Liên kết vô tình bị lộ
10:15  Đối thủ có thể thử sử dụng nếu chưa bị thu hồi
10:20  Server từ chối mọi lần dùng mới: token hết hạn
10:30  Liên kết vẫn nằm trong email, nhưng không còn quyền reset
~~~

Nhưng có những giới hạn:

- Nếu đối thủ dùng token bị lộ **trước** khi hết hạn, TTL không tự ngăn được sự cố.
- Nếu email đích bị chiếm quyền, đối thủ có thể yêu cầu **token mới**, vì vậy cần đánh giá kênh khôi phục và những dấu hiệu xâm nhập.
- Nếu hệ thống cho phép nhập **mã ngắn** không giới hạn số lần thử, ngay cả TTL ngắn cũng có thể không đủ.
- Nếu một token có thể dùng nhiều lần trước khi hết hạn, đối thủ vẫn có thể reset lại tài khoản sau lần dùng đầu tiên của chủ sở hữu.
- Nếu client được quyền tự chọn hoặc kéo dài `expires_at`, chính sách hết hạn có thể bị vô hiệu.

Do đó, thời hạn reset chỉ là **một lớp kiểm soát** trong mô hình khôi phục tài khoản.

## 3. Chọn TTL bao nhiêu là hợp lý?

Không có giá trị “chuẩn tuyệt đối” áp dụng được cho mọi hệ thống. TTL phải được quyết định từ **mô hình đe dọa**, độ tin cậy của kênh gửi, trải nghiệm người dùng và yêu cầu phục hồi khi hết hạn.

Một số yếu tố cần cân nhắc:

1. **Độ nhạy của tài khoản:** hệ thống tài chính, quản trị viên hoặc tài khoản quyền cao có thể cần cửa sổ ngắn hơn và bước xác minh bổ sung.
2. **Độ trễ email/SMS:** hệ thống gửi mail có thể bị xếp hàng, chặn thư hoặc gặp vùng mạng chậm; TTL quá ngắn làm nhiều người dùng hợp lệ phải xin link mới.
3. **Mức entropy của thử thách:** token dài ngẫu nhiên khác hoàn toàn mã 6 chữ số dễ liệt kê; với mã ngắn phải tăng kiểm soát thử và hạn mức.
4. **Khả năng dùng lại:** token có bị vô hiệu ngay sau khi hoàn tất thành công, khi đổi mật khẩu bằng đường khác hoặc khi bị thu hồi không?
5. **Rủi ro lộ token:** link trong URL, email được chuyển tiếp hoặc máy tính dùng chung làm tăng nhu cầu hạn chế khoảng thời gian còn hiệu lực.
6. **Khả năng phát lại yêu cầu:** người dùng có thể xin link mới nhanh chóng hay sẽ bị khóa do giới hạn chống spam?
7. **Chính sách sản phẩm/pháp lý:** các ràng buộc về nhận dạng, hỗ trợ khách hàng và audit cần được xem xét cùng bảo mật.

### Bảng ví dụ để thảo luận thiết kế

| TTL minh họa | Lợi ích có thể có | Rủi ro/đánh đổi |
|---|---|---|
| 5 phút | Cửa sổ sử dụng token bị lộ tương đối ngắn | Có thể gây khó chịu khi email chậm, người dùng đang chuyển thiết bị hoặc dùng công cụ trợ năng |
| 15–30 phút | Cân bằng thường dễ thử nghiệm cho link qua email | Vẫn cần chống sử dụng lại, bảo vệ link và quy trình gửi lại |
| 1 giờ | Tăng thời gian hoàn tất cho người dùng ở mạng/kênh chậm | Token bị lộ tồn tại lâu hơn |
| Vài ngày hoặc không hết hạn | Giảm nhu cầu xin lại link | **Thường không phù hợp** với liên kết đặt lại mật khẩu vì mở cửa sổ lạm dụng quá dài |

Các giá trị trên **không phải khuyến nghị chuẩn hóa hay chứng nhận an toàn**. Nhóm phải chọn một TTL cụ thể, ghi rõ lý do, đo tỷ lệ email đến chậm và tỷ lệ người dùng hoàn tất, rồi đánh giá lại theo nguy cơ thực tế. Có thể chọn chính sách TTL khác nhau cho từng loại luồng nhưng phải phiên bản hóa và kiểm thử chặt, tránh nhầm quyền của token.

**Không nên kéo dài token cũ vô thời hạn khi người dùng nói email đến muộn**. Giải pháp an toàn hơn là cho phép yêu cầu một token **mới** theo giới hạn phù hợp và vô hiệu token cũ nếu chính sách dùng một thử thách đang hoạt động.

## 4. Thời điểm bắt đầu, hết hạn và nguyên tắc kiểm tra

Một bản ghi reset cơ bản nên có:

~~~text
issued_at    = thời điểm server phát hành thử thách
expires_at   = issued_at + configured_TTL
consumed_at  = thời điểm dùng thành công (ban đầu NULL)
revoked_at   = thời điểm chủ động hủy (ban đầu NULL)
purpose      = "password-reset"
account_id   = tài khoản được phép đặt lại mật khẩu
~~~

**Tất cả thời điểm có quyền quyết định phải do máy chủ tin cậy tính**, không nhận `issued_at`, TTL hoặc `expires_at` do client tự điền. Lưu timestamp có mốc thời gian rõ ràng, thường là UTC hoặc dạng instant độc lập múi giờ, để tránh lỗi đổi múi giờ và daylight saving.

### Quy tắc hết hạn ở biên thời gian

Một quy tắc dễ kiểm chứng là:

\[
\text{usable}=(now < expires\_at)\land(consumed\_at=\mathrm{NULL})\land(revoked\_at=\mathrm{NULL}).
\]

Ngoài ra phải kiểm tra đúng tài khoản, đúng mục đích, trạng thái tài khoản và các điều kiện bảo mật. **Tại thời điểm `now == expires_at`, token đã hết hạn**; không dùng so sánh `now <= expires_at` nếu chính sách quy định hết hạn ngay tại mốc đó.

Ví dụ với thời hạn 20 phút:

~~~text
issued_at  = 2026-11-29T10:00:00.000Z
expires_at = 2026-11-29T10:20:00.000Z

10:19:59.999Z -> có thể còn thời hạn
10:20:00.000Z -> đã hết hạn
10:20:00.001Z -> đã hết hạn
~~~

Đây là các mốc UTC mẫu để làm rõ phép so sánh, không phụ thuộc múi giờ hiển thị của người dùng.

### Đồng hồ nào có quyền quyết định?

- **Không tin đồng hồ trình duyệt.** Đồng hồ client có thể sai hoặc cố tình thay đổi. Đồng hồ đếm ngược trên UI chỉ giúp người dùng, không quyết định quyền reset.
- **Có một nguồn thời gian máy chủ đáng tin cậy** cho việc tạo và tiêu thụ token. Ứng dụng phân tán cần đồng bộ đồng hồ và quy định cách xử lý chênh lệch.
- **Không thay thế kiểm tra bằng việc chờ TTL ở cache tự xóa.** TTL ở Redis hoặc job cleanup có thể giúp dọn dữ liệu, nhưng điều kiện `now < expires_at` vẫn phải được thực thi khi hoàn tất reset.
- **Không tự động thêm “grace period” không giới hạn**. Nếu có khoảng dung sai, đó là thay đổi quyền thực tế, phải được mô tả và kiểm thử, không âm thầm cộng vào ở mỗi lần gọi.
- **Cần thận trọng với timestamp trong transaction.** Một số database giữ hàm thời gian ở mốc bắt đầu transaction; nếu giao dịch chạy lâu qua mốc hết hạn, việc kiểm tra bằng timestamp cũ có thể chấp nhận sai. Hãy dùng nguồn thời gian phản ánh thời điểm kiểm tra tại bước chuyển trạng thái cuối và giữ transaction thật ngắn.

**Quan trọng:** Người dùng mở trang reset lúc 10:19 **không mặc nhiên được phép lưu mật khẩu mới lúc 10:21**. Hệ thống phải kiểm tra lại thời hạn ở **yêu cầu hoàn tất có tác dụng thay credential**.

## 5. Hết hạn, đã sử dụng và bị thu hồi là các trạng thái khác nhau

Một token có thể không còn dùng được vì **đã quá thời gian**, **đã dùng thành công** hoặc **bị hủy**. Không nên gộp cả ba thành một boolean mơ hồ khi cần audit, xử lý retry và phân tích lỗi.

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED: Tạo token và TTL
    ISSUED --> CONSUMED: Reset thành công trước hạn
    ISSUED --> EXPIRED: now >= expires_at
    ISSUED --> REVOKED: Xin token mới/hủy/chính sách
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

Trạng thái `EXPIRED` có thể là **trạng thái được suy ra** từ timestamp thay vì cần một job lập tức ghi cột `status`. Điều quyết định bảo mật là mọi yêu cầu sử dụng token phải **kiểm tra hết hạn tại thời điểm xử lý**, không chờ cron job đánh dấu.

| Trạng thái | Có thể dùng token để đổi mật khẩu? | Cách xử lý |
|---|---|---|
| ISSUED, chưa hết hạn, chưa dùng | Có, khi đáp ứng các điều kiện còn lại | Cho phép bước đặt mật khẩu mới |
| EXPIRED | **Không** | Hướng dẫn yêu cầu liên kết mới theo chính sách |
| CONSUMED | **Không** | Không chấp nhận replay; phản hồi không lộ thông tin nhạy cảm |
| REVOKED/SUPERSEDED | **Không** | Token cũ không còn quyền, dù timestamp chưa hết hạn |
| Sai purpose/account hoặc token không tồn tại | **Không** | Từ chối, giới hạn thử và audit an toàn |

Một token đã dùng thành công **không được sống đến hết TTL để đổi mật khẩu lần thứ hai**. Single-use là quy tắc độc lập với thời hạn.

## 6. Token đủ mạnh quan trọng không kém TTL

Đối với link reset ngẫu nhiên, nên sử dụng CSPRNG sinh một chuỗi byte có entropy cao. Ví dụ tạo **32 byte ngẫu nhiên (256 bit)** rồi mã hóa URL-safe; đây là một ví dụ khả thi, không có nghĩa mọi trường hợp bắt buộc đúng 32 byte.

~~~text
rawToken    = secureRandomBytes(32)
tokenInLink = base64urlEncode(rawToken)
~~~

Đối thủ có thể thử đoán qua endpoint reset. Với token ngẫu nhiên đủ entropy, xác suất đoán trúng bằng cách chọn ngẫu nhiên là cực nhỏ. Nhưng với **mã 6 chữ số** có \(10^6\) giá trị, không thể chỉ dựa vào TTL để chống thử đoán: phải giới hạn số lần nhập, số request và có cơ chế khóa/thay mới thử thách phù hợp, không để đối thủ thử mã gần như vô hạn.

Sự khác nhau có thể hình dung:

| Loại thử thách | Không gian ứng viên | Yêu cầu bổ sung |
|---|---|---|
| Token CSPRNG 128 bit | \(2^{128}\) giá trị nếu phân bố đều | TTL, one-time use, bảo vệ kênh, giới hạn request/DoS |
| Token CSPRNG 256 bit | \(2^{256}\) giá trị nếu phân bố đều | Các kiểm soát vòng đời vẫn bắt buộc |
| OTP 6 chữ số | \(10^6\) giá trị | Rate limit nghiêm ngặt, số lần thử tối đa, hạn dùng, xử lý thay mã và giám sát |

Không thể lấy độ dài chuỗi mã hóa Base64 làm trực tiếp số bit entropy: entropy nằm ở **nguồn byte ngẫu nhiên** trước khi mã hóa. Không dùng timestamp, ID tài khoản, email, số tăng dần hoặc `Math.random()` làm token reset.

## 7. Lưu token thế nào để giảm hậu quả khi lộ database?

Một thiết kế thường lưu **digest** hoặc **HMAC** của token thay vì lưu nguyên token trong cơ sở dữ liệu:

~~~text
client receives:   rawToken
database stores:   tokenDigest = SHA256(rawToken)
verification:      SHA256(submittedRawToken) -> lookup matching digest
~~~

**SHA-256 có thể phù hợp với token ngẫu nhiên đủ entropy** theo thiết kế này, khác với việc dùng `SHA256(password)` cho mật khẩu do con người chọn: token ngẫu nhiên không có từ điển phổ biến để dò rẻ như mật khẩu yếu. Trong hệ thống cần thêm bí mật phía máy chủ, có thể dùng `HMAC(serverKey, rawToken)` và quản lý khóa, phiên bản khóa/rotation phù hợp. Không tái sử dụng một khóa HMAC sai mục đích hoặc hardcode trong source.

Những giới hạn quan trọng:

- Digest/HMAC trong database **không làm cho email chứa token trở nên an toàn** nếu link bị lộ từ phía người dùng.
- Không ghi raw token vào log, analytics, crash report hoặc event bus; chỉ gửi token qua kênh dự kiến.
- Kiểm tra độ dài và định dạng token trước khi tính digest/lookup; tránh xử lý dữ liệu đầu vào cực lớn.
- Nếu dùng so sánh hai digest/tag ở mức thấp, ưu tiên primitive **timing-safe**; khi tra qua chỉ mục database, vẫn cần phản hồi trung tính và chống enumeration trên toàn API.
- Token phải được **ràng buộc với purpose và account/luồng reset**. Không được chấp nhận một token xác minh email thay cho token đặt lại mật khẩu.
- Bảo vệ bảng token và backup bằng phân quyền; digest token không thay thế kiểm soát truy cập dữ liệu.

### Salt của password hash và digest token là hai việc khác nhau

| Dữ liệu | Cách lưu phù hợp | Vì sao |
|---|---|---|
| Mật khẩu do người dùng chọn | Argon2id/bcrypt/scrypt/PBKDF2-HMAC với **salt CSPRNG riêng**, work factor phù hợp | Mật khẩu có thể yếu; cần chống dò đoán ngoại tuyến |
| Token reset CSPRNG đủ entropy | Digest/HMAC của token, TTL và single-use | Bí mật ngẫu nhiên rất khó đoán; kiểm soát quyền sử dụng và thời hạn |

Không nên dùng password hash của người dùng làm token reset, cũng không dùng reset token để tính một “mật khẩu tạm” lưu lâu dài mà không có quy trình xác thực rõ ràng.

## 8. Tránh làm lộ token trong URL, log và lần mở trang

Liên kết email thường mang token trong URL. Một số hệ thống bảo mật, trình duyệt hoặc dịch vụ email có thể **tự động mở link để quét an toàn**. Vì vậy:

1. **GET mở link chỉ nên hiển thị trang xác nhận**, không tự đặt mật khẩu, không tiêu thụ token và không cấp phiên có quyền đầy đủ.
2. Thao tác thật sự đổi credential nên là **POST có chủ ý** sau khi người dùng gửi mật khẩu mới và server xác minh token còn hiệu lực. Bảo vệ CSRF/cookie/cross-origin theo mô hình ứng dụng.
3. Dùng HTTPS. Hạn chế lưu token trong access logs, reverse proxy, browser analytics và telemetry; chuẩn bị cơ chế **redaction** cho URL có token.
4. Đặt chính sách **`Referrer-Policy: no-referrer`** cho trang reset và tránh nhúng script/tracking/resource bên thứ ba có thể tiếp cận URL hoặc token.
5. Dùng **`Cache-Control: no-store`** và thiết kế giao diện không giữ token nhạy cảm lâu hơn cần. Tránh đưa token vào `localStorage` hoặc message queue không cần thiết.
6. Cân nhắc thiết kế loại token khỏi URL hiển thị sau khi ứng dụng tiếp nhận đúng cách, nhưng không để thao tác điều hướng hoặc client-side handling làm mất kiểm tra cuối tại server.

Một link đã hết hạn vẫn có thể được mở bằng GET để hiển thị thông báo xin lại link; điều đó **không có nghĩa** token vẫn được phép dùng trong POST đặt mật khẩu mới.

## 9. Thiết kế luồng phát hành và hoàn tất reset

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as Reset API
    participant DB as Kho token và credential
    participant Email as Dịch vụ email
    participant KDF as Password KDF

    U->>API: Yêu cầu reset cho email
    API->>API: Rate limit, phản hồi trung tính
    API->>DB: Tạo token digest, issued_at, expires_at
    API->>Email: Xếp hàng link theo quota
    API-->>U: Nếu đủ điều kiện sẽ nhận hướng dẫn
    Email-->>U: Gửi link
    U->>API: GET trang reset (không tiêu thụ token)
    API-->>U: Trang nhập mật khẩu mới
    U->>API: POST token + mật khẩu mới qua TLS
    API->>DB: Tìm token, kiểm tra purpose/account
    API->>API: Kiểm tra hạn dùng, chưa dùng, chưa thu hồi
    API->>KDF: Tạo hash mật khẩu mới với salt mới
    KDF-->>API: Hash và metadata
    API->>DB: Transaction: kiểm tra lại hạn dùng, consume token, thay credential
    DB-->>API: Commit thành công hoặc từ chối
    alt Commit thành công
        API->>API: Thu hồi phiên/token theo chính sách
        API-->>U: Đặt lại mật khẩu thành công
    else Token hết hạn/đã dùng/xung đột
        API-->>U: Không thể hoàn tất; yêu cầu link mới
    end
~~~

**Điểm nhấn:** phải kiểm tra điều kiện thời hạn **lần nữa trong bước commit có tác dụng thay credential**. Kiểm tra ở GET hoặc trước khi chạy KDF không đủ: token có thể hết hạn trong lúc người dùng nhập mật khẩu hoặc server đang tính password hash.

### Một đường xử lý an toàn khi token hết hạn giữa chừng

~~~text
10:19:55  Server bắt đầu xác thực token reset còn hạn
10:19:58  Server nhận mật khẩu mới và bắt đầu hash
10:20:01  Hash xong; expires_at đã qua
10:20:01  Bước commit kiểm tra hạn dùng -> từ chối

Kết quả:
  Không đổi mật khẩu.
  Không consume token như một reset thành công.
  Hướng dẫn xin lại link theo chính sách.
~~~

KDF đã tiêu tốn tài nguyên cho request không thành công, nhưng đó là đánh đổi cần kiểm soát bằng **rate limit và hạn mức concurrent KDF**, không phải lý do để chấp nhận token hết hạn.

## 10. Ví dụ mô hình dữ liệu và giao dịch nguyên tử

Sơ đồ dữ liệu khái niệm:

~~~text
password_reset_challenge
  id
  account_id
  token_digest
  purpose = "password-reset"
  issued_at
  expires_at
  consumed_at      # NULL khi chưa dùng
  revoked_at       # NULL khi chưa bị thu hồi
  challenge_version

account_credential
  account_id
  password_hash
  credential_version
  password_changed_at

security_outbox
  id
  account_id
  event_type
  created_at
  delivery_state
~~~

Hệ thống phải xác định chính xác **một token có thể dùng tối đa một lần** và cách hủy token khi tài khoản đổi mật khẩu qua đường khác. Mã giả dưới đây dùng atomic transaction tại thời điểm cuối:

~~~text
function completeReset(rawToken, newPassword, context):
    requireSecureTransportAndValidRequest(context)
    enforceResetSubmissionRateLimits(context)
    validateTokenSyntaxAndSize(rawToken)
    validatePasswordPolicy(newPassword)

    tokenDigest = sha256(rawToken)
    challenge = lookupChallengeByDigest(tokenDigest)

    if challenge is absent or challenge.purpose != "password-reset":
        return genericInvalidOrExpiredLink()

    # Check sớm để tránh chạy KDF vô ích; chưa đủ để quyết định cuối.
    if challenge.revoked or challenge.consumed or serverNow() >= challenge.expiresAt:
        return genericInvalidOrExpiredLink()

    # KDF bên ngoài transaction khóa DB dài, dùng salt CSPRNG mới.
    withBoundedKdfPermit():
        newEncodedHash = passwordHasher.hash(
            encodeByCurrentPasswordPolicy(newPassword),
            approvedCurrentKdfPolicy
        )

    begin short transaction
        # Kiểm tra lại thời hạn theo nguồn thời gian server tin cậy
        # tại bước update, không dùng thời gian chụp lúc GET.
        claimed = claimChallengeOnlyIf(
            id = challenge.id,
            purpose = "password-reset",
            consumedAtIsNull = true,
            revokedAtIsNull = true,
            expiresAtAfter = trustedDbTimeAtFinalCheck(),
            expectedVersion = challenge.version
        )
        if not claimed:
            rollback
            return genericInvalidOrExpiredLink()

        updateAccountCredentialWithNewHashAndIncrementVersion(
            challenge.accountId, newEncodedHash
        )
        revokeOtherResetChallengesForAccount(challenge.accountId)
        advanceSessionRevocationEpochIfPolicyRequires(challenge.accountId)
        insertPasswordResetSecurityEventIntoOutbox(challenge.accountId)
    commit

    return resetSuccessfulResponse()
~~~

**Mã giả**, không phải transaction có thể copy chạy nguyên xi. Trong triển khai thật, các câu lệnh claim token và đổi credential phải được ràng buộc **trong cùng transaction**; nếu update credential thất bại thì không được commit một token đã consumed mà mật khẩu chưa đổi. Cần kiểm tra trạng thái tài khoản, ràng buộc dữ liệu và xử lý lỗi cơ sở dữ liệu có kiểm soát.

### Lưu ý đặc biệt về nguồn thời gian trong transaction

Một số DBMS cung cấp hàm thời gian “hiện tại” nhưng giá trị đó **cố định từ lúc bắt đầu transaction**. Nếu transaction bắt đầu trước thời điểm hết hạn và commit rất lâu sau đó, điều kiện có thể kiểm tra bằng một mốc quá cũ. Vì vậy cần:

- Giữ transaction cập nhật credential **ngắn**, không chạy KDF hoặc gọi email network bên trong lock dài.
- Chọn hàm thời gian thể hiện **thời điểm kiểm tra thực tế** trên database hoặc nguồn server nhất quán đã được đánh giá.
- Kiểm tra `expires_at > now` trong câu lệnh cập nhật/claim nguyên tử, không chỉ ở application code từ nhiều giây trước.
- Thử race condition **đúng lúc hết hạn** bằng đồng hồ test có điều khiển và transaction cạnh tranh.

Nếu token bị một request khác consume trước, câu lệnh claim phải ảnh hưởng **0 bản ghi** và yêu cầu sau không được thay mật khẩu lần nữa. Không kiểm tra bằng `SELECT` rồi `UPDATE` không có điều kiện cạnh tranh.

## 11. Gửi lại link: có gia hạn token cũ không?

Trong nhiều thiết kế, khi người dùng yêu cầu lại:

1. Kiểm tra rate limit theo người nhận, nguồn và tổng dịch vụ; không tự gửi hàng nghìn email.
2. Tạo **token ngẫu nhiên mới** với `issued_at` và `expires_at` mới.
3. Vô hiệu token cũ nếu chính sách chỉ cho phép **một token đang hoạt động** cho mỗi tài khoản/mục đích.
4. Gửi email mới qua hàng đợi có quota và khả năng chống gửi lặp.
5. Trả phản hồi không tiết lộ email/tài khoản có tồn tại hay không.

**Không chỉ sửa `expires_at` của token cũ để kéo dài quyền vô hạn.** Khi phát lại, thường nên tạo một thử thách mới với entropy mới. Đây cũng là dịp để điều chỉnh phiên bản giao thức, hủy link đã gửi tới người khác và giới hạn lạm dụng.

### Hai chiến lược quản lý link cũ

| Chiến lược | Hành vi | Đánh đổi |
|---|---|---|
| **Chỉ một token active** | Link mới phát hành thì token cũ bị thu hồi ngay | Đơn giản về bảo mật; email đến sai thứ tự có thể khiến người dùng bấm link cũ |
| **Cho vài token chưa dùng cùng tồn tại** | Mỗi token có TTL riêng, tất cả đều one-time; reset thành công thu hồi toàn bộ token khác | Ít khó chịu khi email đến muộn; nhiều link hợp lệ cùng lúc tạo bề mặt lạm dụng lớn hơn |

Tổ chức nên chọn một chiến lược rõ ràng, kiểm thử cùng các trường hợp **resend nhiều lần, email đến ngược thứ tự, mở nhiều tab, reset thành công trên tab thứ nhất**. Trong mọi trường hợp, một lần reset thành công phải vô hiệu các thử thách không còn phù hợp và phải có chính sách chống cấp token vô hạn.

### Ví dụ thời gian khi resend

~~~text
Token A: issued 10:00, expires 10:20
Resend:  issued 10:18 -> Token B, expires 10:38

Nếu chọn "một token active":
  A bị revoke lúc 10:18, dù chưa tới 10:20.
  B chỉ có thể dùng tới trước 10:38 và tối đa một lần.
~~~

Đây **không phải** gia hạn A tới 10:38. Nếu app vô tình cho cả A và B hoạt động nhưng UI chỉ hiển thị B, cần xem lại chính sách server, không dựa vào trạng thái phía trình duyệt.

## 12. Tương tác giữa TTL và độ trễ email

Thời hạn thường bắt đầu từ lúc server **phát hành** token, không từ lúc người dùng **mở email**. Nếu hệ thống xếp hàng email quá lâu, một phần TTL sẽ bị tiêu hao trước khi người dùng có cơ hội bấm link.

~~~text
10:00  Issued; expires 10:20
10:17  Email mới được giao
10:19  Người dùng mở mail và vào trang reset
10:21  Người dùng gửi mật khẩu mới -> hết hạn, phải xin link mới
~~~

Đây là một lý do phải theo dõi độ trễ giao email và chọn TTL có tính thực tế. Nhưng **không nên dời `expires_at` theo thời điểm mở email**, vì server thường không có tín hiệu đáng tin cậy về lúc email được đọc, và thao tác mở có thể do email scanner thực hiện.

Biện pháp vận hành:

- Đo p50/p95/p99 từ phát hành thử thách tới khi email được gửi/giao theo số liệu có thể quan sát.
- Cảnh báo backlog email hoặc tỷ lệ link tới người dùng khi đã gần/hết hạn.
- Có cơ chế xin lại link trong UI, có quota và giải thích phù hợp.
- Không tái sử dụng link cũ hoặc bỏ kiểm tra TTL khi email chậm.
- Tránh trả về **“đã gửi email”** như cam kết chắc chắn khi hệ thống chỉ mới ghi sự kiện vào outbox; ưu tiên thông báo trung tính.

## 13. Hết hạn token và thay password hash là hai quyết định độc lập

Khi reset token còn hạn và được sử dụng hợp lệ, **mật khẩu mới phải được hash bằng chính sách hiện hành**, với salt ngẫu nhiên mới. Không dùng lại salt và digest của mật khẩu cũ.

~~~text
Trước reset:
  password_hash = KDF(oldPassword, oldSalt, oldParams)

Sau reset hợp lệ:
  newSalt = CSPRNG(...)
  password_hash = KDF(newPassword, newSalt, approvedCurrentParams)
~~~

Phép KDF là **một chiều**, không dùng thuật toán mã hóa có thể giải mã mật khẩu. Token reset không cung cấp mật khẩu gốc và không cần biết mật khẩu cũ để tạo hash mới, vì quyền đặt lại được chứng minh qua quy trình khôi phục.

| Thuật toán | Yêu cầu khi tạo hash sau reset | Lưu ý |
|---|---|---|
| **Argon2id** | Salt mới, m/t/p được phê duyệt và benchmark | Tốn cả CPU/RAM; giới hạn KDF đồng thời |
| **bcrypt** | Salt 128 bit mới theo thư viện, cost hiện hành | Một số triển khai giới hạn 72 byte đầu vào; xử lý Unicode rõ |
| **scrypt** | Salt CSPRNG mới, N/r/p và độ dài đầu ra phù hợp | Theo dõi RAM đỉnh, CPU và tài nguyên cạnh tranh |
| **PBKDF2-HMAC** | Salt mới, PRF/iterations/dkLen theo policy | Dùng API chuẩn, không thay bằng SHA-256 nhanh trực tiếp |

**Không giảm work factor** khi nhiều request reset cùng đến. Giới hạn KDF task đang chạy và hàng đợi hữu hạn, rate limit theo token/tài khoản/nguồn và ngăn brute-force mã khôi phục. Không lưu mật khẩu mới plaintext trong queue để “hash sau” nếu quá tải.

Sau khi mật khẩu đổi thành công, tổ chức cần quyết định **thu hồi phiên, refresh token, remember-me, credential epoch và thông báo bảo mật**. Reset không nên tự động cấp phiên đăng nhập đã vượt qua MFA; nếu sản phẩm cho phép đăng nhập sau reset, đó phải là một thiết kế xác thực được đánh giá riêng.

## 14. Chống lộ sự tồn tại tài khoản và quấy rối bằng reset

Endpoint yêu cầu reset thường có hai trường hợp:

~~~text
Email có tài khoản:  tạo thử thách và có thể gửi email
Email không tồn tại: không tạo thử thách cho account đó
~~~

Nếu API trả `"Email không tồn tại"` cho trường hợp hai nhưng `"Đã gửi email"` cho trường hợp một, kẻ tấn công có thể **liệt kê tài khoản**. Thay vào đó có thể dùng phản hồi:

> Nếu địa chỉ này có tài khoản đủ điều kiện, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu.

Thông điệp trung tính phải kết hợp với **kiểm soát timing, HTTP status, rate limit và email abuse**. Không cần gửi email cho mọi địa chỉ không có tài khoản chỉ để khiến phản hồi giống nhau; việc này dễ biến hệ thống thành công cụ spam và tốn ngân sách.

Các lớp giới hạn nên gồm:

- Rate limit theo IP/nguồn, định danh nhận thư, tài khoản và tổng dịch vụ; không dựa duy nhất vào IP do NAT/botnet.
- Cooldown gửi link và hạn mức resend, tránh quấy rối chủ hộp thư.
- Giới hạn số thử token/OTP sai, chống đoán mã ngắn và DoS.
- Theo dõi tỷ lệ request, email bounce, việc phát quá nhiều token và reset thất bại sát mốc TTL.
- Phản hồi lỗi token **không cần nói chi tiết** “token đúng nhưng đã được dùng bởi tài khoản X”; nội bộ vẫn phân loại lỗi để audit.

Một token hết hạn không được chấp nhận chỉ vì người dùng đã vượt CAPTCHA hoặc có email trong inbox. Ngược lại, user-friendly retry cũng không được cho phép xin vô số token mới trong thời gian ngắn.

## 15. Khi nào cần vô hiệu token trước cả thời điểm hết hạn?

Một token hợp lệ về mặt thời gian vẫn phải bị từ chối khi có thay đổi trạng thái bảo mật. Ví dụ:

| Sự kiện | Xử lý phù hợp |
|---|---|
| Reset thành công bằng token đó | Consume token và từ chối mọi lần dùng lại |
| Reset thành công bằng token khác | Revoke các thử thách còn lại của tài khoản theo policy |
| Người dùng đổi mật khẩu trong phiên đã xác thực | Thường nên thu hồi các link reset còn mở, vì credential đã thay đổi |
| Phát token mới theo chính sách một token active | Revoke token trước ngay khi phát hành/commit token mới |
| Tài khoản bị vô hiệu hóa, xóa hoặc khóa khôi phục | Không dùng reset để vượt điều kiện trạng thái |
| Phát hiện reset token có thể đã bị lộ | Thu hồi thử thách liên quan, yêu cầu luồng khôi phục mới |
| Thay đổi email/kênh khôi phục | Đánh giá thu hồi thử thách gửi tới kênh cũ |
| Lỗi hệ thống khi cấp hash mới hoặc commit | Không đánh dấu reset thành công; giao dịch phải rollback nhất quán |

Quyết định **hủy tất cả token đang hoạt động sau sự kiện nhạy cảm** giúp tránh việc một link cũ được người khác dùng ngay sau khi chủ tài khoản vừa khôi phục. Nhưng quyền thu hồi cũng cần audit và chính sách tránh bị lợi dụng để khóa tài khoản liên tục.

## 16. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Token không có `expires_at` | Link có thể còn tác dụng vô thời hạn | Ghi TTL và kiểm tra server-side khi hoàn tất |
| Dùng đồng hồ client để quyết định hết hạn | Người dùng/đối thủ có thể sửa clock | Server/DB là nguồn kiểm tra có thẩm quyền |
| Chỉ kiểm tra ở GET khi mở trang | Token có thể hết hạn trước POST đặt mật khẩu | Kiểm tra **lại** ngay tại cập nhật credential |
| Dùng điều kiện `now <= expires_at` sai biên | Chấp nhận đúng mốc phải hết hạn | Định nghĩa rõ `now < expires_at` |
| Chỉ đợi cron dọn bản ghi hết hạn | Token quá hạn có thể dùng trước khi cron chạy | Kiểm tra thời gian khi redeem, cleanup chỉ phục vụ lưu trữ |
| Dùng timestamp cố định từ đầu transaction rất dài | Có thể chấp nhận token sau hạn | Transaction ngắn, nguồn thời gian ở final check |
| Token chỉ có 6 chữ số nhưng không giới hạn thử | Có thể bị brute-force trực tuyến | Rate limit và số lượt thử tối đa, cân nhắc token entropy cao |
| Token có TTL nhưng dùng được nhiều lần | Replay sau reset thành công | Claim/consume nguyên tử và revoke token liên quan |
| Lưu plaintext reset token vào database/log | Lộ DB/log có thể cấp quyền reset | Lưu digest/HMAC, redaction URL, phân quyền |
| Mở link bằng GET tự tiêu thụ token | Email scanner làm link mất tác dụng hoặc kích hoạt ngoài ý muốn | GET không có side effect; POST hoàn tất có chủ ý |
| Resend chỉ kéo dài token cũ mãi | Quyền reset bị duy trì vô hạn | Tạo thử thách mới và chính sách revoke/token count |
| Mật khẩu mới được hash bằng SHA-256 trực tiếp | Dễ bị dò đoán ngoại tuyến nếu database lộ | Password KDF có salt mới và work factor phù hợp |
| Không thu hồi phiên/token cũ sau reset nguy cơ cao | Đối thủ có thể giữ quyền qua session/refresh token | Session revocation/epoch theo chính sách |
| Đồng hồ UI đếm ngược 0 nhưng backend vẫn chấp nhận | Sai kỳ vọng và có thể sai chính sách bảo mật | Server enforce TTL, UI chỉ hiển thị tham khảo |

## 17. Tình huống thực hành

### Tình huống A — Trang reset được mở trước lúc hết hạn

Token được phát lúc 09:00, TTL 20 phút. Người dùng mở trang lúc 09:19 và gửi mật khẩu mới lúc 09:22.

**Đánh giá:** Nếu không có một cơ chế chuyển đổi quyền có hạn và được thiết kế riêng, yêu cầu hoàn tất lúc 09:22 phải bị từ chối. Việc mở trang trước hạn không kéo dài TTL; kiểm tra lại ở bước commit. Giao diện hướng dẫn xin token mới theo hạn mức.

### Tình huống B — Email bị trễ 18 phút

Link có TTL 20 phút nhưng email tới người dùng sau 18 phút. Tỷ lệ reset thất bại cao vì nhiều người dùng mở email quá muộn.

**Đánh giá:** Không bỏ kiểm tra thời gian hay dùng ngày đọc email để tính TTL. Theo dõi độ trễ email, xử lý backlog, cân nhắc TTL thực tế hơn theo rủi ro và tạo đường xin link mới có quota. Khi phát link mới, xác định chính sách token cũ rõ ràng.

### Tình huống C — Hai tab gửi reset cùng token

Người dùng mở hai tab reset, mỗi tab đặt một mật khẩu khác nhau. Cả hai request cùng đọc trạng thái token `unused`.

**Đánh giá:** Chỉ một request được claim token và cập nhật credential. Thao tác transaction nguyên tử với điều kiện `consumed_at IS NULL`, `revoked_at IS NULL` và `expires_at > now` phải đảm bảo request còn lại thất bại. Không để cả hai commit rồi báo thành công.

### Tình huống D — Mã OTP 6 chữ số với TTL 2 phút

Đội phát triển cho rằng mã chỉ sống 2 phút nên không cần giới hạn số lần nhập.

**Đánh giá:** Sai. OTP 6 chữ số có số ứng viên giới hạn; nếu endpoint nhận rất nhiều request/giây, đối thủ có thể thử lượng lớn trong cửa sổ ngắn. Cần rate limit và số lần thử tối đa theo thử thách/định danh/nguồn, đồng thời cân nhắc cơ chế tăng bảo vệ khi liên tục thất bại.

### Tình huống E — Resend email làm link cũ tiếp tục sống

Mỗi lần người dùng bấm “gửi lại”, hệ thống cập nhật `expires_at` của cùng token thành `now+30 phút` mà không giới hạn resend.

**Đánh giá:** Token bị duy trì không có điểm kết thúc nếu có thể xin gia hạn liên tục. Nên phát token mới từ CSPRNG, có TTL mới, hạn mức gửi và chính sách thu hồi. Nếu một token cũ còn hiệu lực theo mô hình nhiều token active, nó cũng phải giữ **hạn cuối gốc**, không được tự động kéo dài.

### Tình huống F — Token đã hết hạn nhưng vẫn tạo password hash

Endpoint nhận token đã quá hạn, vẫn chạy Argon2id trước khi kiểm tra database.

**Đánh giá:** Đây là chi phí CPU/RAM vô ích và có thể bị dùng để gây DoS. Kiểm tra sơ bộ token/TTL trước KDF, dùng rate limit và pool hữu hạn. Nhưng dù kiểm tra sớm đúng, vẫn phải kiểm tra lại hạn dùng **tại transaction cuối** sau khi hash.

### Tình huống G — Reset thành công nhưng token khác còn dùng được

Tài khoản có ba link reset chưa hết hạn. Người dùng hoàn tất reset với link A, link B và C vẫn hoạt động.

**Đánh giá:** Một người giữ link B cũ có thể đặt lại mật khẩu lần nữa. Chính sách an toàn thường vô hiệu các thử thách reset còn lại của tài khoản khi một lần reset thành công. Đồng thời xem xét session/refresh token và thông báo bảo mật.

### Tình huống H — Reset token và hash mật khẩu bị nhầm lẫn

Đội phát triển nghĩ token reset là “mật khẩu mới đã mã hóa”, nên ghi nó vào cột `password_hash` để tiết kiệm một lần KDF.

**Đánh giá:** Thiết kế sai mục đích. Reset token chỉ chứng minh quyền **thực hiện một thao tác** trong thời gian ngắn. Mật khẩu người dùng mới nhập phải được dẫn xuất qua Argon2id/bcrypt/scrypt/PBKDF2 với **salt mới** và policy hiện hành, không lưu token làm credential lâu dài.

## 18. Bộ kiểm thử nghiệm thu thời hạn reset

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Token vừa phát hành, đúng purpose, account hợp lệ | Cho phép đặt mật khẩu mới trong thời hạn nếu các điều kiện khác đạt |
| `now = expires_at - 1 ms` | Chưa hết hạn nếu chưa dùng/bị revoke |
| `now = expires_at` | **Từ chối** |
| `now = expires_at + 1 ms` | **Từ chối** |
| Client tự chỉnh giờ đồng hồ | Không kéo dài được quyền sử dụng token |
| Trang mở trước hạn, POST sau hạn | Từ chối tại bước hoàn tất, không đổi credential |
| Transaction bắt đầu trước hạn và kéo dài qua hạn | Kiểm tra final time không chấp nhận token đã hết hạn |
| Cleanup job chưa xóa token quá hạn | Token vẫn bị từ chối |
| Token đã consumed nhưng TTL chưa hết | Từ chối lần dùng tiếp theo |
| Hai request dùng cùng token đồng thời | Tối đa một commit đổi credential thành công |
| Resend theo chính sách một token active | Token mới có TTL mới; token cũ bị revoke ngay |
| Email đến sai thứ tự | Hành vi đúng chính sách, thông báo hữu ích và không chấp nhận link bị revoke |
| Tạo token có entropy cao và mã hóa URL-safe | Token dùng được khi còn hạn, không lộ token qua log hoặc database plaintext |
| Mã OTP ngắn nhập sai liên tục | Rate limit/số lần thử được áp dụng dù TTL ngắn |
| Đổi mật khẩu qua đường khác | Token reset cũ bị thu hồi theo chính sách |
| Token bị sửa, sai mục đích hoặc thuộc account khác | Từ chối, không làm lộ nội dung account |
| GET link do email scanner | Không consume token/đổi credential/cấp phiên |
| POST khi token hợp lệ, DB cập nhật thất bại | Transaction rollback, không consume token như reset thành công |
| Token hết hạn trong lúc password KDF chạy | Không commit reset, không ghi hash thay thế |
| Hash mới sau reset | Salt CSPRNG mới, work factor hiện hành, verify mật khẩu mới đúng |
| Reset sau sự cố chiếm quyền | Chính sách revocation phiên/token hoạt động, có audit và thông báo |
| Email không tồn tại và email có account | Client không dễ liệt kê tài khoản qua phản hồi, trạng thái HTTP hoặc timing |
| Tải request reset tăng mạnh | Rate limit, quota email, queue/KDF pool giữ tài nguyên trong ngân sách |
| Kiểm tra log/analytics/backup | Không có plaintext password, raw reset token hoặc pepper |

Khi thử thời hạn, **không nên dùng test ngủ thật 20 phút** rồi kiểm tra một lần. Dùng **đồng hồ có thể điều khiển trong test** hoặc nguồn thời gian giả lập đáng tin để tạo các ca trước/đúng/sau mốc hết hạn, đồng thời kiểm thử race ở database. Trong integration test, bảo đảm logic thời gian của cả app và DB dùng cùng chính sách.

## 19. Checklist thiết kế trước khi đưa vào production

- [ ] Reset token có `issued_at`, `expires_at`, purpose/account binding và trạng thái consumed/revoked được kiểm soát.
- [ ] TTL được chọn theo rủi ro và độ trễ kênh gửi, không lấy một con số minh họa làm chuẩn chung.
- [ ] Thời hạn được kiểm tra bởi **server** ở POST hoàn tất và trong bước cập nhật credential nguyên tử, không chỉ ở GET/UI.
- [ ] Điều kiện biên `now >= expires_at` được xem là hết hạn, có test trước/đúng/sau mốc.
- [ ] Không dựa vào client clock, cron cleanup hoặc một timestamp transaction đã lỗi thời để quyết định quyền.
- [ ] Token ngẫu nhiên đủ entropy từ CSPRNG; nếu dùng OTP ngắn, có hạn mức thử đoán chặt.
- [ ] Token có thể sử dụng **tối đa một lần**, chống replay và xử lý request cạnh tranh bằng transaction.
- [ ] Token lưu trong database ở dạng digest/HMAC thích hợp, raw token không được ghi vào log/analytics/backups.
- [ ] GET link không tự consume token hoặc đổi mật khẩu; trang reset có HTTPS, bảo vệ referrer/cache/third-party script.
- [ ] Resend có quota, phát token mới và chiến lược revoke token cũ hoặc đa token active được mô tả rõ.
- [ ] Token hết hạn/bị dùng/bị thu hồi đều từ chối; phản hồi bên ngoài không lộ account hay trạng thái nhạy cảm.
- [ ] Email delivery latency, tỷ lệ reset hết hạn, queue và lỗi gửi được giám sát để hỗ trợ trải nghiệm người dùng.
- [ ] Mật khẩu mới được hash bằng Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt với **salt mới**, không có plaintext trong lưu trữ bền vững.
- [ ] Có hạn mức CPU/RAM cho password KDF và rate limit, không giảm work factor vì quá tải.
- [ ] Reset thành công thu hồi token khác/phiên/token đăng nhập theo chính sách, không tự bỏ qua MFA.
- [ ] Có audit/outbox và cơ chế xử lý lỗi nhất quán, không báo thành công khi chưa commit.
- [ ] Đã kiểm thử clock skew, email chậm, gửi lại, race, GET scanner, token replay, KMS/DB lỗi và account enumeration.

**Kết luận:** **Thời hạn reset** là giới hạn quyền sử dụng của một thử thách khôi phục, không phải chỉ là đồng hồ đếm ngược trên trang web. Một link reset an toàn phải có TTL được tính từ nguồn thời gian máy chủ tin cậy, **hết hạn đúng mốc**, được kiểm tra lại ngay lúc commit và **không thể dùng lần thứ hai**. Việc gửi lại nên tạo thử thách mới theo hạn mức, và việc đặt mật khẩu mới vẫn phải dùng password KDF có **salt ngẫu nhiên riêng cùng work factor được phê duyệt**. Kết hợp token đủ entropy, giới hạn thử, bảo vệ URL/email, transaction nguyên tử và quản lý phiên sau khôi phục giúp quy trình đặt lại mật khẩu an toàn mà vẫn vận hành được cho người dùng hợp lệ.
